#!/usr/bin/env python3
"""Tests for the build dashboard's data block, its --check mode and its import rule.

Lane "block" of docs/specs/build-dashboard-claims.md: claims C-DASH-34 (the block is plain ASCII with the
three characters < > & escaped), C-DASH-35 (exact keys, shapes and closed string set), C-DASH-36 (one ledger,
one byte string, whatever the cwd, spelling or slug order), C-DASH-37 (--check agrees with write mode and
changes nothing), C-DASH-38 (the one stderr line of --check names the first difference) and C-DASH-47 (the
import rule and the bytecode rule of dashboard.py).

The tests derive from the claims document and the spec, never from the script. The script runs as a
`python3 -I` child on temp copies; this file never imports it and never imports another lane's file.

How a claim gets its "can say NO" proof (0.14):
  * B_f: stored known-bad cases under fixtures/known-bad-build-dashboard/<claim id>.block.json. The verdict
    function of each claim must FAIL every stored case on every run (the `*_b_f_*` tests). These need no
    script, so they pass today: each GREEN-TODAY docstring says why.
  * B_o: a live seeded mutant of the script (a wrapper that post-processes its output, or one injected
    line). The whole observation path must catch it (the `*_b_o_*` tests).
  * Every check that cannot run (missing script, template or fixture) FAILS; nothing skips.

Environment overrides for the mutation sweeps (house convention): BUILD_DASHBOARD_SCRIPT names another
script to test, BUILD_DASHBOARD_TEMPLATE another starter page. Stdlib and pytest only.
"""
import ast
import collections
import concurrent.futures
import datetime
import hashlib
import inspect
import json
import os
import pathlib
import random
import re
import shutil
import stat
import subprocess
import sys
import tempfile
import threading
import tomllib

import pytest

HERE = pathlib.Path(__file__).resolve().parent
PLUGIN = HERE.parents[2]
SCRIPT = pathlib.Path(os.environ.get("BUILD_DASHBOARD_SCRIPT") or (HERE / "dashboard.py"))
TEMPLATE = pathlib.Path(os.environ.get("BUILD_DASHBOARD_TEMPLATE")
                        or (PLUGIN / "skills" / "pipeline" / "templates" / "build-dashboard.html"))
FIXTURES = PLUGIN / "fixtures" / "known-bad-build-dashboard"
TIMEOUT = 60
FMT = "%Y-%m-%dT%H:%M:%S"

# The eight scripts the dashboard stands beside, pinned (claims 0.1, pins 5-12).
PINS = {
    "ledger.py": "d5dee7bd2832221545b7805d89aa8faafca46e6cc5607605e9ce5f28426ab985",
    "gate_phase.py": "e086657ba8f0ec78153c706715bc7a3ab794de751f147f034a84113bb5e353d0",
    "truth_gate.py": "7e644d323346693bbe2cef88fa6a6f4edf72056f6d8bf3095da6a3ea9ec6578b",
    "pipeline_config.py": "e807eb6bf08389df997d54611c824ba8400bb6c6357da1b775533a8b3e7adc21",
    "spec_check.py": "4b82c10a02747db79b25c4b7500b5e138a11533db7afc0623ca8618d4c4fb25c",
    "dashboard_match.py": "16924d1593df49b4ac4fe3ba129f837dc76ffb7edf738bb8fd24ccd5c21b0396",
    "pin_pull.py": "d6149190915882e79c36c1dbcc676298bff738a2bccfa5d5d94115c4ddcd8a2f",
    "agnostic_check.py": "2ed5b030e8d1d4ac23c5e290e89afd4cfb30647a4ca3ff9e62626593b9c8e54d",
}

# The vocabulary of the spec, quoted here and never read from the script (T10).
PHASES = ["design-signoff", "spec", "spec-inspection", "dashboard-match", "claim", "test", "review", "handoff",
          "build", "infra-proof", "codebase", "staging", "mike-test", "demo", "dashboard-lint", "trail"]
NOT_GATE = ("design-signoff", "infra-proof", "demo")
GATE13 = [p for p in PHASES if p not in NOT_GATE]
RING_OF = {"claim": "0", "test": "0", "review": "0", "handoff": "0", "build": "0", "infra-proof": "0",
           "codebase": "0", "spec": "1", "spec-inspection": "1", "dashboard-match": "1", "staging": "1",
           "dashboard-lint": "1", "mike-test": "2", "design-signoff": "3", "demo": "3", "trail": "3"}
COLORS = ("green", "amber", "red", "grey")
STATE = {"green": "passed", "amber": "stale", "red": "failed", "grey": "not run"}
SCHEMA = "truth-build-dashboard/1"
TOP_KEYS = {"combined", "ledger_time", "other_rows", "phases", "schema", "slugs"}
CHIP_KEYS = {"color", "state", "reason", "text"}
COLUMNS = {
    "artifact": ("id", "slug", "kind", "path", "sha256", "stage", "commit_sha", "at"),
    "gate": ("id", "slug", "stage", "checker", "status", "input_hash", "inputs", "report", "model", "at"),
    "link": ("id", "slug", "from_kind", "from_id", "to_kind", "to_id", "pin", "at"),
    "item": ("id", "slug", "gate_id", "text", "status", "closed_by", "at"),
    "signoff": ("id", "slug", "element_id", "owner", "decision_id", "verdict", "at"),
}

BEGIN = b"<!-- build-dashboard:data:begin -->"
END = b"<!-- build-dashboard:data:end -->"
OPEN = b'<script type="application/json" id="build-data">'
CLOSE = b"</script>"
P = "docs/design/build-dashboard.html"
P0 = (b"<!doctype html>\n<title>acme</title>\n<p>before</p>\n<!-- build-dashboard:data:begin -->\n"
      b"<!-- build-dashboard:data:end -->\n<p>after</p>\n")
SAFE = re.compile(r"^[A-Za-z0-9_@%+=:,./-]+$")


# ------------------------------------------------------------------------------------------------------------
# 0.4 block helpers
# ------------------------------------------------------------------------------------------------------------
def W(block):
    """The fixed text around a block: W(block) = "\\n" + OPEN + block + CLOSE + "\\n"."""
    return b"\n" + OPEN + block + CLOSE + b"\n"


def region(page):
    """The bytes strictly between the one begin marker and the one end marker; FAILS on any other shape."""
    assert page.count(BEGIN) == 1, "the page must hold exactly one begin marker"
    assert page.count(END) == 1, "the page must hold exactly one end marker"
    i, j = page.index(BEGIN), page.index(END)
    assert i < j, "the begin marker must come first"
    return page[i + len(BEGIN):j]


def strip(page):
    """The page with its data region replaced by one newline."""
    i, j = page.index(BEGIN) + len(BEGIN), page.index(END)
    return page[:i] + b"\n" + page[j:]


def block_of(reg):
    """The block inside a region, or None when the region is not W(block) for a block with no '<'."""
    pre, suf = b"\n" + OPEN, CLOSE + b"\n"
    if len(reg) < len(pre) + len(suf) or not reg.startswith(pre) or not reg.endswith(suf):
        return None
    blk = reg[len(pre):len(reg) - len(suf)]
    return None if b"<" in blk else blk


def read_block(page):
    """0.4 read_block: the parsed block, or a FAILED test when the page does not hold one."""
    blk = block_of(region(page))
    assert blk is not None, "the data region is not the fixed wrapper around one block"
    return json.loads(blk.decode("utf-8"))


def try_read_block(page):
    """read_block without the failure: the parsed block or None (a page the reader rejects)."""
    try:
        blk = block_of(region(page))
        return None if blk is None else json.loads(blk.decode("utf-8"))
    except (AssertionError, ValueError, UnicodeDecodeError):
        return None


def E(obj):
    """The oracle encoding of 0.4: sorted keys, bare separators, ASCII only, < > & as lower-case \\u escapes."""
    text = json.dumps(obj, sort_keys=True, separators=(",", ":"), ensure_ascii=True)
    return text.replace("<", "\\u003c").replace(">", "\\u003e").replace("&", "\\u0026").encode("ascii")


def sha_bytes(data):
    return hashlib.sha256(data).hexdigest()


def input_hash_of(pairs):
    """The ledger's input hash formula over (path, sha256) pairs."""
    return sha_bytes("\n".join(f"{p} {h}" for p, h in sorted(set(pairs))).encode())


def unslash(x):
    """Fixture text keeps path-like strings as fragments: {SL} stands for a slash."""
    if isinstance(x, str):
        return x.replace("{SL}", "/")
    if isinstance(x, list):
        return [unslash(i) for i in x]
    if isinstance(x, dict):
        return {unslash(k): unslash(v) for k, v in x.items()}
    return x


def load_fixture(claim):
    """The stored known-bad cases of one claim; a missing or malformed fixture FAILS (0.14)."""
    path = FIXTURES / f"{claim}.block.json"
    if not path.is_file():
        pytest.fail(f"missing fixture {path.name}: a check that cannot run fails, it never skips")
    data = json.loads(path.read_text(encoding="utf-8"))
    assert data["claim"] == claim, "the fixture names another claim"
    cases = unslash(data["cases"])
    assert cases and all(c["name"][0].isalpha() and c["name"][1] == "_" for c in cases)
    return {c["name"][0]: c for c in cases}


# ------------------------------------------------------------------------------------------------------------
# a ledger, its tree and its config as data (a Plan), and the oracles over it
# ------------------------------------------------------------------------------------------------------------
class Plan:
    """What a test writes into one repo: ledger lines in file order, the files on disk at run time, the
    config, and the --slug values. A gate or artifact row stores the sha256 of its inputs as the files stood
    when the row was added; a later edit or delete of the file makes the row stale. Plans serialize to
    fixtures and back, so a stored case holds its own ledger."""

    def __init__(self, base="2026-11-10T09:00:00"):
        self.lines, self.files, self.modes = [], {}, {}
        self.runners = collections.OrderedDict()
        self.config_raw = None
        self.view = []
        self.cli_rows = set()
        self._ids = collections.Counter()
        self._t0 = datetime.datetime.strptime(base, FMT)
        self._tick = 0

    # -- the clock the rows carry: one second per row, far from the real clock ------------------------------
    def next_at(self):
        self._tick += 1
        return (self._t0 + datetime.timedelta(seconds=self._tick)).strftime(FMT)

    def _row(self, op, at, **cols):
        self._ids[op] += 1
        rec = {"op": op, "id": self._ids[op], **cols}
        rec["at"] = at if at is not None else self.next_at()
        assert set(rec) - {"op"} <= set(COLUMNS[op]), "a plan row holds only the columns of its kind"
        self.lines.append(rec)
        return rec["id"]

    # -- the tree -------------------------------------------------------------------------------------------
    def file(self, path, text):
        self.files[path] = text

    def delete(self, path):
        del self.files[path]

    def edit(self, path, text):
        assert path in self.files and text != self.files[path]
        self.files[path] = text

    def sha_of(self, path):
        return sha_bytes(self.files[path].encode("utf-8"))

    # -- rows -----------------------------------------------------------------------------------------------
    def gate(self, slug, stage, checker, status="pass", inputs=(), at=None, report=None, model=None,
             raw_inputs=None, extra=(), input_hash=None, cli=False):
        rows = [{"path": p, "sha256": self.sha_of(p)} for p in sorted(set(inputs))]
        rows += [{"path": p, "sha256": h} for p, h in extra]
        rows.sort(key=lambda r: r["path"])
        digest = input_hash_of([(r["path"], r["sha256"]) for r in rows])
        gid = self._row("gate", at, slug=slug, stage=stage, checker=checker, status=status,
                        input_hash=input_hash or digest,
                        inputs=raw_inputs if raw_inputs is not None else json.dumps(rows),
                        report=report, model=model)
        if cli:
            self.cli_rows.add(("gate", gid))
        return gid

    def artifact(self, slug, kind, path, stage=None, at=None, cli=False):
        aid = self._row("artifact", at, slug=slug, kind=kind, path=path, sha256=self.sha_of(path), stage=stage,
                        commit_sha=None)
        if cli:
            self.cli_rows.add(("artifact", aid))
        return aid

    def link(self, slug, frm, to, at=None, pin=None):
        fk, fid = frm.split(":", 1)
        tk, tid = to.split(":", 1)
        return self._row("link", at, slug=slug, from_kind=fk, from_id=fid, to_kind=tk, to_id=tid, pin=pin)

    def item(self, slug, gate_id, text="finding", at=None):
        return self._row("item", at, slug=slug, gate_id=gate_id, text=text, status="open", closed_by=None)

    def item_close(self, item_id, by="reviewer", at=None):
        self.lines.append({"op": "item_close", "id": item_id, "closed_by": by,
                           "at": at if at is not None else self.next_at()})

    def signoff(self, slug, element_id, decision_id, verdict, owner="owner", at=None):
        return self._row("signoff", at, slug=slug, element_id=element_id, owner=owner, decision_id=decision_id,
                         verdict=verdict)

    def runner(self, name, proof=("lint",), kind="ci-hosted", proof_raw=None, workflow=None):
        """A runner of the config; its workflow file lands in the tree unless it is named but left out."""
        wf = workflow if workflow is not None else f"ci/{name}.yml"
        if workflow is None and wf not in self.files:
            self.files[wf] = f"name: {name}\n"
        plist = proof_raw if proof_raw is not None else "[" + ", ".join(json.dumps(p) for p in proof) + "]"
        self.runners[name] = (kind, plist, wf)

    @property
    def config(self):
        if self.config_raw is not None:
            return self.config_raw
        if not self.runners:
            return None
        out = ['schema = "truth-pipeline-config/1"', 'project = "acme"', ""]
        for name, (kind, plist, wf) in self.runners.items():
            out += [f"[runners.{name}]", f'kind = "{kind}"', 'data = "synthetic"', f"proof = {plist}"]
            if kind != "local":
                out.append(f'workflow = "{wf}"')
            out.append("")
        return "\n".join(out)

    # -- data in, data out ----------------------------------------------------------------------------------
    def to_data(self):
        return {"lines": self.lines, "files": self.files, "modes": self.modes, "config": self.config,
                "view": self.view}

    @classmethod
    def from_data(cls, d):
        p = cls()
        p.lines, p.files, p.modes = d["lines"], d["files"], d.get("modes", {})
        p.config_raw, p.view = d.get("config"), d.get("view", [])
        return p


def ats_of(lines):
    return [r["at"] for r in lines if isinstance(r.get("at"), str)]


def oracle_view(lines, view=()):
    """The slugs in view: the --slug values (once each), or every distinct row slug; ascending code points."""
    if view:
        return sorted(set(view))
    return sorted({r["slug"] for r in lines if r.get("op") != "item_close" and isinstance(r.get("slug"), str)})


def oracle_other_rows(lines, shown):
    return sorted({g["stage"] for g in lines if g.get("op") == "gate" and g["slug"] in shown
                   and g["stage"] not in GATE13 and not g["stage"].startswith("infra:")})


def oracle_ledger_time(lines):
    """0.7: the greatest string `at` over every replayed line (item_close included), or None."""
    ats = ats_of(lines)
    return max(ats) if ats else None


def stored_paths(lines):
    """Every input path a gate row stores (best effort: a row whose inputs do not parse names none)."""
    out = set()
    for r in lines:
        if r.get("op") != "gate" or not isinstance(r.get("inputs"), str):
            continue
        try:
            for item in json.loads(r["inputs"]):
                out.add(item["path"])
        except (ValueError, TypeError, KeyError):
            continue
    return out


class Info:
    """Everything a judge may know about a ledger: what the test wrote, never what the block says (T13)."""

    def __init__(self, lines, view=(), config=None, paths=()):
        self.lines = lines
        self.view = list(view)
        self.shown = oracle_view(lines, view)
        self.other_rows = oracle_other_rows(lines, self.shown)
        self.ledger_time = oracle_ledger_time(lines)
        self.link_ids = {x for r in lines if r.get("op") == "link" and r["slug"] in self.shown
                         for x in (r["from_id"], r["to_id"])}
        self.element_ids = {r["from_id"] for r in lines if r.get("op") == "link" and r["slug"] in self.shown
                            and r["from_kind"] == "element"}
        self.paths = stored_paths(lines)
        self.runners, self.proofs, self.runner_proofs = set(), set(), {}
        for r in lines:
            if r.get("op") == "gate" and r["stage"].startswith("infra:"):
                self.runners.add(r["stage"].split(":", 1)[1])
        if config:
            try:
                tbl = tomllib.loads(config).get("runners", {})
                for name, body in tbl.items():
                    self.runners.add(name)
                    if isinstance(body, dict) and isinstance(body.get("proof"), list):
                        got = {x for x in body["proof"] if isinstance(x, str)}
                        self.proofs |= got
                        self.runner_proofs[name] = got
            except (ValueError, AttributeError):
                pass
        self.abs_paths = [p for p in paths if p]
        names = [r.get("slug") for r in lines if isinstance(r.get("slug"), str)]
        names += [r["stage"] for r in lines if r.get("op") == "gate"]
        names += [x for r in lines if r.get("op") == "link" for x in (r["from_id"], r["to_id"])]
        names += ats_of(lines)
        self.no_slash = not any("/" in n for n in names)


def info_of_plan(plan, paths=()):
    return Info(plan.lines, plan.view, plan.config, paths)


def read_lines(repo):
    """The ledger file of a repo as records, one per line."""
    text = (pathlib.Path(repo) / ".truth" / "ledger.jsonl").read_text(encoding="utf-8")
    return [json.loads(x) for x in text.split("\n") if x.strip()]


def field_fault(rec):
    """The R-DASH-03 field rules for a hand line (a plan that breaks them is a bug in the test)."""
    op = rec["op"]
    need = {"gate": ("slug", "stage", "checker", "status", "input_hash", "at"),
            "signoff": ("slug", "element_id", "decision_id", "verdict", "at"),
            "link": ("slug", "from_kind", "from_id", "at"), "item": ("status", "at"), "artifact": (),
            "item_close": ("closed_by", "at")}[op]
    for k in need:
        if not isinstance(rec.get(k), str):
            return f"{k} must be a string"
    if op == "item" and (type(rec.get("gate_id")) is not int):
        return "gate_id must be an integer"
    if op == "gate" and rec["status"] not in ("pass", "fail"):
        return "status must be pass or fail"
    if op == "signoff" and rec["verdict"] not in ("yes", "no"):
        return "verdict must be yes or no"
    if op in ("gate", "signoff", "link", "item") and not rec["at"]:
        return "at must not be empty"  # C-DASH-20: an artifact row and an item_close line obey replay_record alone
    return None


# ------------------------------------------------------------------------------------------------------------
# the rig: one fresh temp root T per test (R, S and the working folders), runs, snapshots
# ------------------------------------------------------------------------------------------------------------
Result = collections.namedtuple("Result", "code out err")


def child_env():
    return {"PATH": os.environ.get("PATH", "")}


def pytest_fail_missing(what):
    pytest.fail(f"{what} is missing: a check that cannot run fails, it never skips (0.14)")


def install_scripts(dest, text=None, wrapper=None):
    """S: a temp copy of skills/pipeline/scripts (no tests, no bytecode) with the script under test as
    dashboard.py, and the starter page beside it as ../templates/ when it exists. A mutant swaps in other text
    for the script (text) or puts a wrapper in front of the real one, which then runs as real_dashboard.py."""
    if not SCRIPT.is_file():
        pytest_fail_missing(f"the script under test ({SCRIPT.name})")
    dest.mkdir(parents=True)
    for p in sorted(HERE.iterdir()):
        if p.is_file() and not p.name.startswith("test_") and p.suffix != ".pyc" and p.name != "dashboard.py":
            shutil.copy2(p, dest / p.name)
    real = text.encode("utf-8") if text is not None else SCRIPT.read_bytes()
    if wrapper is None:
        (dest / "dashboard.py").write_bytes(real)
    else:
        (dest / "real_dashboard.py").write_bytes(real)
        (dest / "dashboard.py").write_text(wrapper, encoding="utf-8")
    if TEMPLATE.is_file():
        tpl = dest.parent / "templates"
        tpl.mkdir(exist_ok=True)
        shutil.copy2(TEMPLATE, tpl / "build-dashboard.html")
    assert_pins(dest)


def assert_pins(s):
    """Every test first asserts the eight pinned scripts in S hash to their pins; a mismatch FAILS."""
    for name, want in PINS.items():
        got = sha_bytes((s / name).read_bytes()) if (s / name).is_file() else "missing"
        assert got == want, f"pinned script {name} in S differs from its pin"


def no_bytecode(root):
    """Every __pycache__ folder and .pyc file under root."""
    hits = []
    for dirpath, dirnames, filenames in os.walk(root):
        hits += [os.path.join(dirpath, d) for d in dirnames if d == "__pycache__"]
        hits += [os.path.join(dirpath, f) for f in filenames if f.endswith(".pyc")]
    return hits


class Rig:
    """T holds R (the repo, T/acme), S (the scripts) and the working folders of one test."""

    def __init__(self, text=None, wrapper=None):
        if not SCRIPT.is_file():
            pytest_fail_missing(f"the script under test ({SCRIPT.name})")
        self.T = pathlib.Path(tempfile.mkdtemp(prefix="bdblk-"))
        self.SPY = pathlib.Path(tempfile.mkdtemp(prefix="bdspy-"))
        self.R = self.T / "acme"
        self.S = self.T / "skills" / "pipeline" / "scripts"
        self.lock = threading.Lock()
        self._n = 0
        self.dirty = set()
        try:
            if not SAFE.match(str(self.R)):
                pytest.fail("cannot build a repo path of the safe characters under the temp folder")
            install_scripts(self.S, text, wrapper)
            (self.R / "docs" / "design").mkdir(parents=True)
        except BaseException:
            self.close()
            raise

    def close(self):
        shutil.rmtree(self.T, ignore_errors=True)
        shutil.rmtree(self.SPY, ignore_errors=True)

    # -- folders --------------------------------------------------------------------------------------------
    def fresh(self, sub="work"):
        """A fresh empty folder in T (the cwd of a run, never R or S)."""
        with self.lock:
            self._n += 1
            n = self._n
        d = self.T / sub / str(n)
        d.mkdir(parents=True)
        return d

    def new_repo(self, name="acme", sub="w"):
        """A repo of its own: T/<sub>/<n>/<name> with docs/design."""
        d = self.fresh(sub) / name
        (d / "docs" / "design").mkdir(parents=True)
        return d

    def clone(self, src, name="acme", sub="c"):
        dst = self.fresh(sub) / name
        shutil.copytree(src, dst, symlinks=True)
        return dst

    def starter(self):
        if not TEMPLATE.is_file():
            pytest_fail_missing("the starter page (skills/pipeline/templates/build-dashboard.html)")
        return TEMPLATE.read_bytes()

    def tokens(self, repo):
        return {"{R}": str(repo), "{RR}": os.path.realpath(repo), "{T}": str(self.T), "{S}": str(self.S),
                "{HOME}": os.path.expanduser("~")}

    def abs_names(self, repo):
        """The absolute paths no block may hold (R, realpath(R), T, S, the home folder)."""
        t = self.tokens(repo)
        out = {t["{R}"], t["{RR}"], t["{T}"], t["{S}"], t["{HOME}"], os.path.realpath(self.T),
               os.path.realpath(self.S)}
        return sorted(x for x in out if x and x != "/")

    # -- running --------------------------------------------------------------------------------------------
    def run(self, argv, cwd=None, s=None, env=None):
        s = s or self.S
        cwd = cwd or self.fresh()
        try:
            p = subprocess.run([sys.executable, "-I", str(s / "dashboard.py"), *argv], cwd=str(cwd),
                               env=env if env is not None else child_env(), stdin=subprocess.DEVNULL,
                               stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=TIMEOUT)
        except subprocess.TimeoutExpired:
            pytest.fail("the script ran past the 60 s limit")
        return Result(p.returncode, p.stdout, p.stderr)

    def dash(self, repo, mode=None, slugs=(), page=P, extra=(), cwd=None, s=None):
        """One run with --repo and --page (as typed) and the slugs; mode is None, --check, --lint ..."""
        argv = ["--repo", str(repo), "--page", page]
        for sl in slugs:
            argv += ["--slug", sl]
        if mode:
            argv.append(mode)
        argv += list(extra)
        return self.run(argv, cwd=cwd, s=s)

    def cli(self, repo, *args, slug=None, ok=(0,)):
        """The real ledger CLI, run from S as a script."""
        key = str(repo)
        if key in self.dirty and args and args[0] not in ("rebuild", "init"):
            self.cli(repo, "rebuild")
            self.dirty.discard(key)
        argv = [sys.executable, "-I", str(self.S / "ledger.py"), "--repo", str(repo)]
        if slug:
            argv += ["--slug", slug]
        argv += list(args)
        p = subprocess.run(argv, cwd=str(self.fresh()), env=child_env(), stdin=subprocess.DEVNULL,
                           stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=TIMEOUT)
        assert p.returncode in ok, f"ledger CLI {args[:1]} exited {p.returncode}: {p.stderr[:200]!r}"
        return p

    # -- writing a plan into a repo ---------------------------------------------------------------------------
    def put_page(self, repo, content=P0, rel=P):
        path = pathlib.Path(repo) / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(content)
        return path

    def materialize(self, plan, repo=None, use_cli=False):
        """Write the tree, run `ledger.py init`, write the rows (the first artifact and gate rows through the
        real CLI when use_cli says so and the disk still matches what the row stored; every other row as a
        hand line with the exact bytes of json.dumps(rec, sort_keys=True) + newline), the config, the modes."""
        repo = pathlib.Path(repo or self.R)
        tok = self.tokens(repo)

        def expand(text):
            for k, v in tok.items():
                text = text.replace(k, v)
            return text

        for path, text in plan.files.items():
            full = repo / path
            full.parent.mkdir(parents=True, exist_ok=True)
            full.write_text(text, encoding="utf-8")
        self.cli(repo, "init")
        jsonl = repo / ".truth" / "ledger.jsonl"
        hand = []
        for rec in plan.lines:
            why = field_fault(rec)
            assert why is None, f"the plan breaks a field rule: {why}"
            key = (rec["op"], rec["id"])
            if use_cli and key in plan.cli_rows and self._cli_row(plan, repo, rec):
                continue
            hand.append(json.dumps(rec, sort_keys=True) + "\n")
        if hand:
            with open(jsonl, "a", encoding="utf-8") as f:
                f.write(expand("".join(hand)))
            self.dirty.add(str(repo))
        cfg = plan.config
        if cfg is not None:
            (repo / ".truth").mkdir(exist_ok=True)
            (repo / ".truth" / "pipeline.toml").write_text(cfg, encoding="utf-8")
        for path, mode in plan.modes.items():
            os.chmod(repo / path, mode)
        return repo

    def _cli_row(self, plan, repo, rec):
        """Write one row through the CLI when the disk still holds the bytes the row stored; else False."""
        if rec["id"] != 1:  # the CLI numbers a table from 1: only the first row of a kind can take this route
            return False
        try:
            if rec["op"] == "artifact":
                if rec["sha256"] != plan.sha_of(rec["path"]):
                    return False
                args = ["artifact", "--kind", rec["kind"], "--path", rec["path"]]
                if rec.get("stage"):
                    args += ["--stage", rec["stage"]]
                self.cli(repo, *args, slug=rec["slug"])
                return True
            stored = json.loads(rec["inputs"])
            if not stored or any(plan.files.get(i["path"]) is None or i["sha256"] != plan.sha_of(i["path"])
                                 or plan.modes.get(i["path"]) is not None for i in stored):
                return False
            args = ["gate", "--stage", rec["stage"], "--checker", rec["checker"], "--status", rec["status"]]
            for i in stored:
                args += ["--input", i["path"]]
            if rec.get("model"):
                args += ["--model", rec["model"]]
            self.cli(repo, *args, slug=rec["slug"], ok=(0, 1))
            return True
        except (ValueError, TypeError, KeyError):
            return False

    def append_line(self, repo, rec):
        """One hand line appended to the ledger."""
        assert field_fault(rec) is None
        with open(pathlib.Path(repo) / ".truth" / "ledger.jsonl", "a", encoding="utf-8") as f:
            f.write(json.dumps(rec, sort_keys=True) + "\n")
        self.dirty.add(str(repo))

    def drop_db(self, repo):
        """The db-free run: .truth/ledger.db deleted before the dashboard runs."""
        db = pathlib.Path(repo) / ".truth" / "ledger.db"
        if db.exists():
            db.unlink()
        self.dirty.add(str(repo))

    def prepare(self, plan, repo=None, page=P0, use_cli=False):
        """Materialize a plan, drop the db, put the page: the repo is ready for a dashboard run."""
        repo = self.materialize(plan, repo, use_cli)
        self.drop_db(repo)
        if page is not None:
            self.put_page(repo, page)
        return repo

    def render(self, plan, repo=None, page=P0, use_cli=False, mode=None, cwd=None):
        """Prepare and run once in write mode with the plan's slugs; returns (repo, result)."""
        repo = self.prepare(plan, repo, page, use_cli)
        return repo, self.dash(repo, mode, plan.view, cwd=cwd)


@pytest.fixture
def mkrig():
    """A factory for rigs, so a missing script FAILS inside the test body (a fixture error would not)."""
    made = []

    def make(text=None, wrapper=None):
        r = Rig(text, wrapper)
        made.append(r)
        return r

    try:
        yield make
    finally:
        for r in made:
            r.close()


# ------------------------------------------------------------------------------------------------------------
# snapshots, replay oracle, result checkers
# ------------------------------------------------------------------------------------------------------------
def snapshot(root):
    """0.2: for every path under root (folders included, links not followed): type, sha256 or link target,
    mode bits, st_mtime_ns; the path set is the key set."""
    snap = {}
    root = str(root)
    for dirpath, dirnames, filenames in os.walk(root, followlinks=False):
        for name in dirnames + filenames:
            full = os.path.join(dirpath, name)
            st = os.lstat(full)
            rel = os.path.relpath(full, root)
            mode = stat.S_IMODE(st.st_mode)
            if stat.S_ISLNK(st.st_mode):
                entry = ("link", os.readlink(full), mode, st.st_mtime_ns)
            elif stat.S_ISDIR(st.st_mode):
                entry = ("dir", "", mode, st.st_mtime_ns)
            elif stat.S_ISREG(st.st_mode):
                try:
                    with open(full, "rb") as f:
                        digest = sha_bytes(f.read())
                except OSError:
                    digest = "unreadable"
                entry = ("file", digest, mode, st.st_mtime_ns)
            else:
                entry = ("special", "", mode, st.st_mtime_ns)
            snap[rel] = entry
    return snap


def delta(before, after):
    """Δ: the paths whose entries differ, appear or vanish, leaving out each folder whose entry differs only
    in st_mtime_ns while a path directly inside it is in Δ."""
    changed = {k for k in set(before) | set(after) if before.get(k) != after.get(k)}
    out = set()
    for k in changed:
        b, a = before.get(k), after.get(k)
        if b and a and b[0] == "dir" and a[0] == "dir" and b[:3] == a[:3]:
            if any(os.path.dirname(x) == k for x in changed):
                continue
        out.add(k)
    return out


REPLAY_CHILD = (
    "import json, sys\n"
    "sys.dont_write_bytecode = True\n"
    "sys.path.insert(0, sys.argv[1])\n"
    "import gate_phase\n"
    "fault, rows, free = gate_phase.replay_record(sys.argv[2])\n"
    "print(json.dumps({'fault': fault, 'rows': rows}))\n"
)


def replay_oracle(rig, repo):
    """0.10: gate_phase.replay_record(path) imported from S in a child, so this process imports nothing."""
    p = subprocess.run([sys.executable, "-I", "-c", REPLAY_CHILD, str(rig.S),
                        str(pathlib.Path(repo) / ".truth" / "ledger.jsonl")], env=child_env(),
                       stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=TIMEOUT)
    assert p.returncode == 0, f"the replay oracle failed: {p.stderr[:200]!r}"
    return json.loads(p.stdout)


def good_ledger(rig, repo):
    """A good ledger replays with no fault and names at least one slug."""
    got = replay_oracle(rig, repo)
    assert got["fault"] is None, f"the test wrote a ledger that does not replay: {got['fault']}"
    rows = got["rows"]
    assert any(r.get("slug") for kind in rows.values() for r in kind), "a good ledger names a slug"
    return got["rows"]


def one_line(err):
    """'one stderr line': strict UTF-8; after at most one trailing newline it is non-empty with no other one."""
    text = err.decode("utf-8")
    if text.endswith("\n"):
        text = text[:-1]
    assert text and "\n" not in text, f"stderr is not one line: {err!r}"
    return text


def json_line(out, keys):
    """'JSON line': strict UTF-8, no newline but a last one, keys exactly the named keys in order."""
    text = out.decode("utf-8")
    assert "\n" not in text[:-1], "stdout is more than one line"
    pairs = json.loads(text, object_pairs_hook=list)
    assert [k for k, _ in pairs] == list(keys), f"stdout keys are {[k for k, _ in pairs]}, not {list(keys)}"
    return dict(pairs)


def written(res):
    """The JSON line of a write, --check or --emit-stripped run: ok (bool), out (str), changed (bool)."""
    d = json_line(res.out, ["ok", "out", "changed"])
    assert type(d["ok"]) is bool and type(d["changed"]) is bool and isinstance(d["out"], str)
    return d


def exits_two(res):
    """Exit 2: empty stdout and exactly one stderr line."""
    assert res.code == 2, f"expected exit 2, got {res.code} (stderr {res.err[:120]!r})"
    assert res.out == b"", "an exit 2 prints nothing on stdout"
    return one_line(res.err)


# ------------------------------------------------------------------------------------------------------------
# seeded mutants (B_o) that post-process the output of the real script: the wrapper runs it as real_dashboard.py
# ------------------------------------------------------------------------------------------------------------
WRAP_HEAD = r'''
import json, os, shutil, subprocess, sys, tempfile
HERE = os.path.dirname(os.path.realpath(__file__))
BEGIN = b"<!-- build-dashboard:data:begin -->"
END = b"<!-- build-dashboard:data:end -->"
PRE = b'\n<script type="application/json" id="build-data">'
SUF = b"</script>\n"
MODES = ("--check", "--lint", "--emit-stripped", "-h", "--help")


def real(argv, cwd=None):
    return subprocess.run([sys.executable, "-I", os.path.join(HERE, "real_dashboard.py")] + list(argv),
                          stdin=subprocess.DEVNULL, capture_output=True, cwd=cwd)


def val(argv, name):
    return argv[argv.index(name) + 1] if name in argv else None


def page_path(argv):
    repo, page = val(argv, "--repo"), val(argv, "--page")
    return page if os.path.isabs(page) else os.path.join(repo, page)


def split(data):
    i = data.index(BEGIN) + len(BEGIN)
    j = data.index(END)
    return data[:i], data[i:j], data[j:]


def block_of(data):
    head, reg, tail = split(data)
    return json.loads(reg[len(PRE):len(reg) - len(SUF)].decode("utf-8"))


def enc(obj):
    text = json.dumps(obj, sort_keys=True, separators=(",", ":"), ensure_ascii=True)
    return text.replace("<", "\\u003c").replace(">", "\\u003e").replace("&", "\\u0026").encode("ascii")


def put_block(data, text):
    head, reg, tail = split(data)
    return head + PRE + text + SUF + tail


def finish(p):
    sys.stdout.buffer.write(p.stdout)
    sys.stderr.buffer.write(p.stderr)
    sys.exit(p.returncode)


def is_write(argv):
    return not any(m in argv for m in MODES)


def shadow_page(argv):
    """The page a write run would make: the repo is copied, the real script runs in write mode there."""
    repo = val(argv, "--repo")
    tmp = tempfile.mkdtemp(prefix="bdshadow-")
    try:
        dst = os.path.join(tmp, "r")
        shutil.copytree(repo, dst, symlinks=True)
        page = val(argv, "--page")
        rel = os.path.relpath(page, repo) if os.path.isabs(page) else page
        argv2 = ["--repo", dst, "--page", rel]
        for i, a in enumerate(argv):
            if a == "--slug":
                argv2 += ["--slug", argv[i + 1]]
        real(argv2)
        return open(os.path.join(dst, rel), "rb").read()
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
'''


def wrapped(main):
    """A wrapper script: the shared head plus the mutant's own main part."""
    return WRAP_HEAD + "\nargv = sys.argv[1:]\n" + main


MUT_34 = {
    "1": ("a", "the <>& replacement left out", r'''
p = real(argv)
if p.returncode == 0 and is_write(argv):
    path = page_path(argv)
    data = open(path, "rb").read()
    text = json.dumps(block_of(data), sort_keys=True, separators=(",", ":")).encode("ascii")
    open(path, "wb").write(put_block(data, text))
finish(p)
'''),
    "2": ("d", "ensure_ascii off", r'''
p = real(argv)
if p.returncode == 0 and is_write(argv):
    path = page_path(argv)
    data = open(path, "rb").read()
    text = json.dumps(block_of(data), sort_keys=True, separators=(",", ":"), ensure_ascii=False)
    text = text.replace("<", "\\u003c").replace(">", "\\u003e").replace("&", "\\u0026").encode("utf-8")
    open(path, "wb").write(put_block(data, text))
finish(p)
'''),
    "3": ("h", "spaced separators whenever a string holds a control character", r'''
p = real(argv)
if p.returncode == 0 and is_write(argv):
    path = page_path(argv)
    data = open(path, "rb").read()
    obj = block_of(data)
    if "\\t" in json.dumps(obj) or "\\u007f" in json.dumps(obj):
        text = json.dumps(obj, sort_keys=True, separators=(", ", ": "))
        text = text.replace("<", "\\u003c").replace(">", "\\u003e").replace("&", "\\u0026").encode("ascii")
        open(path, "wb").write(put_block(data, text))
finish(p)
'''),
}


# ============================================================================================================
# C-DASH-34  the block is one line of plain ASCII; < > & never appear raw; the strings round-trip
# ============================================================================================================
CTRL_SHORT_34 = {"b": 0x08, "f": 0x0C, "n": 0x0A, "r": 0x0D, "t": 0x09}
HEX4_34 = re.compile(r"[0-9A-Fa-f]{4}")


def norm_ctrl_34(text):
    """JSON text (one that parsed) with every control character (below U+0020) and U+007F inside a string
    written one way, `\\u00xx` in lower-case hex. The spec leaves only that one form free (JSON's short
    escapes, either hex case, a raw U+007F), so the byte compare of the claim checks everything else."""
    out, i, n, in_str = [], 0, len(text), False
    while i < n:
        c = text[i]
        if c == '"':
            in_str = not in_str
            out.append(c)
            i += 1
        elif in_str and c == "\\":
            e, h = text[i + 1:i + 2], text[i + 2:i + 6]
            if e in CTRL_SHORT_34:
                out.append("\\u%04x" % CTRL_SHORT_34[e])
                i += 2
            elif e == "u" and HEX4_34.fullmatch(h) and (int(h, 16) < 0x20 or int(h, 16) == 0x7F):
                out.append("\\u%04x" % int(h, 16))
                i += 6
            else:
                out.append(text[i:i + 2])
                i += 2
        elif in_str and c == "\x7f":
            out.append("\\u007f")
            i += 1
        else:
            out.append(c)
            i += 1
    return "".join(out)


def judge_34(reg, expect):
    """C-DASH-34 verdict over one data region (bytes): the list of fault codes, empty when every part holds.
    expect (from the ledger and the tree the test wrote, T13) may hold: slugs (the slug of each entry in
    order), other_rows, elements (ids that must key combined.elements), reasons (chip reasons that must occur).
    The byte compare with E always runs; only the escape form of a control character and U+007F stays free."""
    pre, suf = b"\n" + OPEN, CLOSE + b"\n"
    if len(reg) < len(pre) + len(suf) or not reg.startswith(pre) or not reg.endswith(suf):
        return ["wrapper"]
    blk = reg[len(pre):len(reg) - len(suf)]
    faults = []
    if reg.count(CLOSE) != 1:
        faults.append("script-count")
    if any(c < 0x20 or c > 0x7F for c in blk):
        faults.append("byte-range")
    if any(ch in blk for ch in (b"<", b">", b"&")):
        faults.append("raw-char")
    try:
        obj = json.loads(blk.decode("utf-8"))
    except ValueError:
        return faults + ["not-json"]
    try:
        bad = False
        if "slugs" in expect:
            bad |= [s["slug"] for s in obj["slugs"]] != expect["slugs"]
        if "other_rows" in expect:
            bad |= obj["other_rows"] != expect["other_rows"]
        if "elements" in expect:
            bad |= not set(expect["elements"]) <= set(obj["combined"]["elements"])
        if "reasons" in expect:
            have = {c["reason"] for s in obj["slugs"] for c in s["phases"].values()}
            bad |= not set(expect["reasons"]) <= have
    except (KeyError, TypeError, AttributeError):
        bad = True
    if bad:
        faults.append("string-mismatch")
    if norm_ctrl_34(blk.decode("utf-8")) != norm_ctrl_34(E(obj).decode("ascii")):
        faults.append("not-canonical")
    return faults


def plan_34(letter):
    """The eight cases of the claim's scope, each a small hand ledger with no --slug."""
    p = Plan()
    if letter == "a":  # a slug that closes the script element
        slug = "a</script><b>&"
        p.gate(slug, "review", "rev")
        return p, {"slugs": [slug]}
    if letter == "b":  # a stage holding <
        p.gate("s1", "x<y", "chk")
        return p, {"slugs": ["s1"], "other_rows": ["x<y"]}
    if letter == "c":  # an element id holding &
        gid = p.gate("s1", "review", "rev")
        p.link("s1", "element:e&f", f"gate:{gid}")
        return p, {"slugs": ["s1"], "elements": ["e&f"]}
    if letter == "d":  # a stored input path holding a-umlaut, edited after the row
        name = "docs/ä.md"
        p.file(name, "one\n")
        p.gate("s1", "review", "rev", inputs=[name])
        p.edit(name, "two\n")
        return p, {"slugs": ["s1"], "reasons": ["input changed " + name]}
    if letter == "e":  # a stage holding U+2028
        stage = "x y"
        p.gate("s1", stage, "chk")
        return p, {"slugs": ["s1"], "other_rows": [stage]}
    if letter == "f":  # an element id outside the BMP
        el = "e\U0001F600"
        gid = p.gate("s1", "review", "rev")
        p.link("s1", f"element:{el}", f"gate:{gid}")
        return p, {"slugs": ["s1"], "elements": [el]}
    if letter == "g":  # a slug holding a quote and a backslash
        slug = 'a"b\\c'
        p.gate(slug, "review", "rev")
        return p, {"slugs": [slug]}
    if letter == "h":  # a stage holding a tab and U+007F: the byte compare still runs on the rest
        stage = "x\ty\x7f"
        p.gate("s1", stage, "chk")
        return p, {"slugs": ["s1"], "other_rows": [stage]}
    raise AssertionError(letter)


def run_34(rig, letter):
    """Render one scope case from its fresh hand ledger and judge the region re-read from the page on disk."""
    plan, expect = plan_34(letter)
    repo, res = rig.render(plan)
    assert res.code == 0, f"write mode exited {res.code}: {res.err[:200]!r}"
    return judge_34(region((repo / P).read_bytes()), expect)


@pytest.mark.parametrize("letter", list("abcdefgh"))
def test_c_dash_34_scope(mkrig, letter):
    """C-DASH-34 scope case: the block of a ledger holding a hostile string is ASCII with < > & escaped, holds
    the ledger's text exactly after json.loads, equals the oracle encoding byte for byte, and the region holds
    one closing script tag."""
    assert run_34(mkrig(), letter) == []


def test_c_dash_34_judge_says_yes_to_the_scope_strings():
    """C-DASH-34 verdict function, good input: a region built by the oracle encoder from the hostile strings
    gets no fault (the judge can say yes). GREEN-TODAY: a pure function, no script runs."""
    obj = {"slugs": [{"slug": 'a</script><b>&'}, {"slug": 'a"b\\c'}], "other_rows": ["x<y", "x y"],
           "combined": {"elements": {"e&f": "grey", "e\U0001F600": "grey"}},
           "z": "docs/ä.md", "w": "tab\there", "v": "del\x7fhere"}
    reg = W(E(obj))
    assert b"</script>" not in E(obj) and reg.count(b"</script>") == 1
    expect = {"slugs": ['a</script><b>&', 'a"b\\c'], "other_rows": ["x<y", "x y"],
              "elements": ["e&f", "e\U0001F600"]}
    assert judge_34(reg, expect) == []
    # the one form the spec leaves free: a control character in another JSON escape, U+007F raw
    loose = E(obj).replace(b"\\t", b"\\u0009").replace(b"\\u007f", b"\x7f")
    assert loose != E(obj) and judge_34(W(loose), expect) == []
    # and that freedom never reaches the other escapes
    assert judge_34(W(loose.replace(b"\\u00e4", b"\\u00E4")), expect) == ["not-canonical"]


@pytest.mark.parametrize("letter", list("abcdefghijkl"))
def test_c_dash_34_b_f(letter):
    """C-DASH-34 B_f: every stored known-bad block fails the verdict function with the recorded fault.
    GREEN-TODAY: the stored bytes are the input, so no script runs and the judge must say no."""
    case = load_fixture("C-DASH-34")[letter]
    got = judge_34(W(case["block"].encode("utf-8")), case["expect"])
    assert got, f"the judge accepted known-bad case {case['name']}"
    assert set(case["faults"]) <= set(got), f"{case['name']}: wanted {case['faults']}, judge said {got}"


@pytest.mark.parametrize("mut", sorted(MUT_34))
def test_c_dash_34_b_o(mkrig, mut):
    """C-DASH-34 B_o: a live mutant of the script (escape step left out, ensure_ascii off, or spaced
    separators beside a control character) turns the check red on the scope case the claim names."""
    letter, _why, main = MUT_34[mut]
    assert run_34(mkrig(wrapper=wrapped(main)), letter), "the check let a seeded mutant through"


# ============================================================================================================
# C-DASH-35  exactly six keys, fixed shapes, a closed set of strings, ledger_time and other_rows per the oracle
# ============================================================================================================
INFRA_REASONS = ("proof missing", "proof stale", "proof has open findings", "proof unread",
                 "runner not in config", "no config")
GATE_FIXED = ("inputs not parsed", "input outside repo", "input hash differs")
REASON_KINDS = ["inputs not parsed", "input outside repo", "input missing", "input unreadable", "input changed",
                "input hash differs", "open findings", "not an inspection row", "older than 24 h", "age unknown",
                *INFRA_REASONS]
STRUCT_WORDS = {"combined", "elements", "ledger_time", "other_rows", "phases", "rings", "schema", "slug", "slugs",
                "color", "state", "reason", "text"}


def reason_kind(reason):
    """A reason with its slot taken out: 'input changed docs/a.md' -> 'input changed'."""
    reason = re.sub(r"^(input (?:missing|unreadable|changed)) .+$", r"\1", reason, flags=re.S)
    return re.sub(r"^open findings [0-9]+$", "open findings", reason)


def reason_ok(phase, reason, text, info):
    """The closed list of reasons (spec R-DASH-04, -05, -07), the slots, and the text that goes with each."""
    if phase == "infra-proof":
        if reason not in INFRA_REASONS:
            return False
        if reason == "no config":
            return text == "stale: no config"
        m = re.fullmatch(re.escape("stale: " + reason) + r" \(([^/()]+)(?:/([^()]+))?\)", text)
        if not m or m.group(1) not in info.runners:
            return False
        return m.group(2) is None or m.group(2) in info.runner_proofs.get(m.group(1), info.proofs)
    if text != "stale: " + reason:
        return False
    if reason in GATE_FIXED or re.fullmatch(r"open findings [0-9]+", reason):
        return True
    m = re.fullmatch(r"input (?:missing|unreadable|changed) (.+)", reason, flags=re.S)
    if m:
        return m.group(1) in info.paths
    if reason == "not an inspection row":
        return phase == "spec-inspection"
    return reason in ("older than 24 h", "age unknown") and phase == "dashboard-match"


def chip_faults(phase, chip, info):
    """The fault codes of one chip: exactly four keys, colour and state in step, reason and text per 0.5."""
    if not isinstance(chip, dict) or set(chip) != CHIP_KEYS:
        return ["chip-keys"]
    color, state, reason, text = chip["color"], chip["state"], chip["reason"], chip["text"]
    if color not in COLORS:
        return ["chip-color"]
    if state != STATE[color]:
        return ["chip-state"]
    if not isinstance(text, str) or not (reason is None or isinstance(reason, str)):
        return ["chip-text"]
    if phase in ("design-signoff", "demo"):
        return [] if color != "amber" and reason is None and text == state else ["chip-text"]
    if color == "amber":
        return [] if reason and reason_ok(phase, reason, text, info) else ["chip-reason"]
    if reason is not None:
        return ["chip-reason"]
    if phase == "dashboard-match" and color == "green":
        ok = re.fullmatch(r"passed, [0-9]+ h old", text)
    elif phase == "dashboard-match" and color == "grey":
        ok = text == "skipped or not run"
    else:
        ok = text == state
    return [] if ok else ["chip-text"]


def strings_of(x, skip_chips=True):
    """Every string of a parsed block, keys included; a chip's reason and text are left to chip_faults."""
    if isinstance(x, str):
        yield x
    elif isinstance(x, list):
        for i in x:
            yield from strings_of(i, skip_chips)
    elif isinstance(x, dict):
        chip = skip_chips and set(x) == CHIP_KEYS
        for k, v in x.items():
            yield k
            if not (chip and k in ("reason", "text")):
                yield from strings_of(v, skip_chips)


def judge_35(blk, info, base=None):
    """C-DASH-35 verdict over one parsed block and what the test knows of the ledger (T13): the list of fault
    codes, empty when the keys, shapes, strings, other_rows and ledger_time all hold. With base (the block of
    the same ledger before one failing gate row of an other-row stage), the two blocks must differ in
    other_rows and ledger_time only."""
    faults = []
    if not isinstance(blk, dict) or set(blk) != TOP_KEYS:
        return ["keys"]
    try:
        if blk["schema"] != SCHEMA:
            faults.append("schema")
        if blk["phases"] != PHASES:
            faults.append("phases-list")
        if not isinstance(blk["slugs"], list) or [s["slug"] for s in blk["slugs"]] != info.shown:
            faults.append("slugs-list")
        for s in blk["slugs"]:
            if set(s) != {"phases", "rings", "slug"}:
                faults.append("slug-keys")
                continue
            if set(s["phases"]) != set(PHASES):
                faults.append("slug-phases")
            else:
                for ph in PHASES:
                    faults += chip_faults(ph, s["phases"][ph], info)
            if not isinstance(s["rings"], dict) or set(s["rings"]) != {"0", "1", "2", "3"} \
                    or not all(v in COLORS for v in s["rings"].values()):
                faults.append("slug-rings")
        c = blk["combined"]
        if not isinstance(c, dict) or set(c) != {"elements", "phases", "rings"}:
            faults.append("combined")
        else:
            if not isinstance(c["phases"], dict) or set(c["phases"]) != set(PHASES) \
                    or not all(v in COLORS for v in c["phases"].values()):
                faults.append("combined")
            if not isinstance(c["rings"], dict) or set(c["rings"]) != {"0", "1", "2", "3"} \
                    or not all(v in COLORS for v in c["rings"].values()):
                faults.append("combined")
            el = c["elements"]
            if not isinstance(el, dict) or not (info.element_ids <= set(el) <= info.link_ids) \
                    or not all(v in COLORS for v in el.values()):
                faults.append("combined")
    except (KeyError, TypeError, AttributeError):
        faults.append("shape")
    if blk["other_rows"] != info.other_rows:
        faults.append("other-rows")
    if blk["ledger_time"] != info.ledger_time:
        faults.append("ledger-time")
    allowed = (STRUCT_WORDS | {SCHEMA} | set(COLORS) | set(STATE.values()) | set(PHASES) | {"0", "1", "2", "3"}
               | set(info.shown) | set(info.other_rows) | info.link_ids)
    if info.ledger_time is not None:
        allowed.add(info.ledger_time)
    if any(x not in allowed for x in strings_of(blk)):
        faults.append("closure")
    if info.no_slash:
        every = list(strings_of(blk, skip_chips=False))
        if any(x.startswith("/") or any(a in x for a in info.abs_paths) for x in every):
            faults.append("abs-path")
    if base is not None:
        rest = lambda b: {k: v for k, v in b.items() if k not in ("other_rows", "ledger_time")}
        if rest(base) != rest(blk):
            faults.append("diff")
    return sorted(set(faults))


def grey_block(slugs, other_rows, ledger_time):
    """The block of a ledger that holds artifact rows only: every chip, ring and combined colour grey."""
    def chip(ph):
        return {"color": "grey", "reason": None, "state": "not run",
                "text": "skipped or not run" if ph == "dashboard-match" else "not run"}
    rings = {k: "grey" for k in "0123"}
    return {"combined": {"elements": {}, "phases": {p: "grey" for p in PHASES}, "rings": dict(rings)},
            "ledger_time": ledger_time, "other_rows": list(other_rows), "phases": list(PHASES), "schema": SCHEMA,
            "slugs": [{"phases": {p: chip(p) for p in PHASES}, "rings": dict(rings), "slug": s} for s in slugs]}


def cfg_text(repo):
    path = pathlib.Path(repo) / ".truth" / "pipeline.toml"
    return path.read_text(encoding="utf-8") if path.is_file() else None


def next_at_after(lines):
    """One second after the newest `at` of the ledger (the newest itself when that string is no time)."""
    ats = ats_of(lines)
    top = max(ats) if ats else None
    try:
        return (datetime.datetime.strptime(top, FMT) + datetime.timedelta(seconds=1)).strftime(FMT)
    except (TypeError, ValueError):
        return top or "2099-01-01T00:00:00"


def failing_row(repo, slug, stage):
    """One more failing gate row, a hand line numbered after the last one and stamped one second after the
    newest line, so no age of a dashboard-match row moves by a whole hour."""
    lines = read_lines(repo)
    last = max([r["id"] for r in lines if r["op"] == "gate"] or [0])
    return {"op": "gate", "id": last + 1, "slug": slug, "stage": stage, "checker": "xchk", "status": "fail",
            "input_hash": "0" * 64, "inputs": "[]", "report": None, "model": None, "at": next_at_after(lines)}


def check_35_ledger(rig, plan, stage=None, use_cli=False, repo=None):
    """Render a plan in write mode, judge the block re-read from the page against the oracle read from the
    ledger file on disk (E3); with a stage, add one failing gate row of that stage for a slug in view, render
    again and judge the change. Returns (faults, block, info)."""
    repo = rig.prepare(plan, repo or rig.new_repo("acme", "ck"), use_cli=use_cli)
    good_ledger(rig, repo)
    res = rig.dash(repo, None, plan.view)
    assert res.code == 0, f"write mode exited {res.code}: {res.err[:200]!r}"
    blk = read_block((repo / P).read_bytes())
    info = Info(read_lines(repo), plan.view, cfg_text(repo), rig.abs_names(repo))
    faults = judge_35(blk, info)
    if stage:
        rig.append_line(repo, failing_row(repo, info.shown[0], stage))
        res = rig.dash(repo, None, plan.view)
        assert res.code == 0, f"write mode exited {res.code}: {res.err[:200]!r}"
        blk2 = read_block((repo / P).read_bytes())
        info2 = Info(read_lines(repo), plan.view, cfg_text(repo), rig.abs_names(repo))
        faults = sorted(set(faults) | set(judge_35(blk2, info2, base=blk)))
        blk, info = blk2, info2
    return faults, blk, info


# -- the seeded walk -------------------------------------------------------------------------------------------
OTHER_STAGES = ["staging-x", "Spec", "notes-2", "infra", "design-signoff", "demo", "infra-proof"]
DIFF_STAGES = ["design-signoff", "demo", "infra-proof", "staging-x"]
WALK_N = 216


def fpath(k):
    return f"docs/f{k}.md"


def apply_scenario(p, scn, sl):
    """Rows that make one reason of the closed list appear on slug sl; returns (phase, chip text) to expect.
    The rows come last (highest ids), so no noise row outranks them as the latest row of a phase."""
    f = fpath
    if scn == 0:
        p.gate(sl, "review", "rev", inputs=[f(0)], raw_inputs="[]")
        return "review", "stale: inputs not parsed"
    if scn == 1:
        p.gate(sl, "build", "bld", extra=[("../x.md", "0" * 64), ("{R}/docs/f0.md", p.sha_of(f(0)))])
        return "build", "stale: input outside repo"
    if scn == 2:
        p.gate(sl, "claim", "clm", inputs=[f(1)])
        p.delete(f(1))
        return "claim", f"stale: input missing {f(1)}"
    if scn == 3:
        p.gate(sl, "test", "tst", inputs=[f(2)])
        p.modes[f(2)] = 0
        return "test", f"stale: input unreadable {f(2)}"
    if scn == 4:
        p.gate(sl, "review", "rev", inputs=[f(0), f(3)])
        p.edit(f(3), f"edited by scenario {len(p.lines)}\n")
        return "review", f"stale: input changed {f(3)}"
    if scn == 5:
        p.gate(sl, "handoff", "hnd", inputs=[f(0)], input_hash="0" * 64)
        return "handoff", "stale: input hash differs"
    if scn == 6:
        gid = p.gate(sl, "codebase", "cdb", inputs=[f(0)])
        p.item(sl, gid)
        p.item(sl, gid, text="second finding")
        return "codebase", "stale: open findings 2"
    if scn == 7:
        p.gate(sl, "spec-inspection", "other", inputs=[f(0)], model="m1")
        return "spec-inspection", "stale: not an inspection row"
    if scn == 8:
        p.gate(sl, "dashboard-match", "dm", inputs=[f(0)], at="2099-05-01T00:00:00")
        return "dashboard-match", "stale: older than 24 h"
    if scn == 9:
        p.gate(sl, "dashboard-match", "dm", inputs=[f(0)], at="not-a-time")
        return "dashboard-match", "stale: age unknown"
    if scn == 10:
        p.runner("r", proof=("lint", "canary"))
        p.gate(sl, "infra:r", "canary", inputs=["ci/r.yml"])
        return "infra-proof", "stale: proof missing (r/lint)"
    if scn == 11:
        p.runner("r", proof=("lint", "canary"))
        p.gate(sl, "infra:r", "lint", inputs=["ci/r.yml"])
        p.gate(sl, "infra:r", "canary", inputs=["ci/r.yml"])
        p.edit("ci/r.yml", "name: r edited\n")
        return "infra-proof", "stale: proof stale (r/canary)"
    if scn == 12:
        p.runner("r", proof=("lint", "canary"))
        lint = p.gate(sl, "infra:r", "lint", inputs=["ci/r.yml"])
        p.gate(sl, "infra:r", "canary", inputs=["ci/r.yml"])
        p.item(sl, lint)
        return "infra-proof", "stale: proof has open findings (r/lint)"
    if scn == 13:
        p.runner("e", proof=())
        p.gate(sl, "infra:e", "lint", inputs=["ci/e.yml"])
        return "infra-proof", "stale: proof unread (e)"
    if scn == 14:
        p.runner("loc", kind="local")
        p.gate(sl, "infra:gone", "lint")
        return "infra-proof", "stale: runner not in config (gone)"
    p.gate(sl, "infra:r", "lint")
    return "infra-proof", "stale: no config"


def walk_plan(i):
    """Ledger number i of the walk: 1 to 3 slugs, noise rows, one scenario (i mod 16) on the first slug, at
    least one other-row stage and one artifact row for every slug, a strict-subset --slug view for some."""
    rng = random.Random(35000 + i)
    scn = i % 16
    n = 1 + i % 3
    slugs = [f"s{k}" for k in range(n)]
    p = Plan(base="2099-06-01T00:00:00")
    for k in range(4):
        p.file(fpath(k), f"text {k}\n")
    for k, sl in enumerate(slugs):
        p.artifact(sl, "spec", fpath(0), stage=rng.choice([None, "notes", "draft-x"]), cli=(k == 0))
        p.gate(sl, rng.choice(OTHER_STAGES), "xchk", rng.choice(["pass", "fail"]), inputs=[fpath(0)], cli=(k == 0))
        for _ in range(rng.randint(2, 4)):
            ins = sorted(rng.sample([fpath(j) for j in range(4)], rng.randint(1, 3)))
            p.gate(sl, rng.choice(GATE13), "chk", rng.choice(["pass"] * 4 + ["fail"]), inputs=ins)
    if scn < 10 and rng.random() < 0.4:
        p.runner("r", proof=("lint",))
        p.gate(slugs[0], "infra:r", "lint", inputs=["ci/r.yml"])
        if rng.random() < 0.5:
            p.edit("ci/r.yml", "name: r noise edit\n")
    if rng.random() < 0.5:
        p.edit(fpath(rng.randrange(4)), f"noise edit {i}\n")
    gid = p.gate(slugs[0], "claim", "clm", inputs=[fpath(0)])
    p.link(slugs[0], f"element:el-{i % 5}", f"gate:{gid}")
    if i % 3:
        p.signoff(slugs[0], f"el-{i % 5}", rng.choice(["D-1", "DEMO-1"]), rng.choice(["yes", "no"]))
    want = apply_scenario(p, scn, slugs[0])
    if i % 4 == 1:
        iid = p.item(slugs[0], gid, text="closed finding")
        p.item_close(iid)
    if n >= 2 and i % 4 == 2:
        p.view = slugs[:-1] if i % 8 == 2 else [slugs[0]]
        if i % 7 == 3 or i % 8 == 2:
            p.gate("zz", "oov-stage", "chk", "fail", inputs=[fpath(0)] if fpath(0) in p.files else ())
    return p, want


def walk_one(rig, i):
    plan, want = walk_plan(i)
    faults, blk, info = check_35_ledger(rig, plan, DIFF_STAGES[i % 4], use_cli=(i % 4 == 0),
                                        repo=rig.new_repo("acme", "walk"))
    got = None
    for s in blk["slugs"]:
        if s["slug"] == "s0":
            got = s["phases"][want[0]]["text"]
    kinds = {reason_kind(c["reason"]) for s in blk["slugs"] for c in s["phases"].values() if c["reason"]}
    return {"i": i, "faults": faults, "want": want, "got": got, "kinds": kinds, "subset": bool(plan.view),
            "other": len(info.other_rows)}


def test_c_dash_35_walk(mkrig):
    """C-DASH-35 seeded walk of 216 ledgers: every block has exactly the six keys with the fixed shapes, every
    string comes from the closed set (no absolute path ever), other_rows and ledger_time equal the oracle read
    from the ledger file, one failing gate row of an other-row stage changes only those two, and the floors hold:
    all 16 reasons of the closed list occur, at least 20 ledgers render with a strict-subset --slug, every
    ledger holds an other-row stage and an artifact row, and each scenario's chip says what the spec says."""
    rig = mkrig()
    with concurrent.futures.ThreadPoolExecutor(max_workers=8) as pool:
        got = list(pool.map(lambda i: walk_one(rig, i), range(WALK_N)))
    bad = [(g["i"], g["faults"]) for g in got if g["faults"]]
    assert not bad, f"{len(bad)} ledgers judged bad, first {bad[:3]}"
    off = [(g["i"], g["want"], g["got"]) for g in got if g["got"] != g["want"][1]]
    assert not off, f"{len(off)} scenario chips differ, first {off[:3]}"
    seen = set().union(*(g["kinds"] for g in got))
    assert seen >= set(REASON_KINDS), f"reasons of the closed list never seen: {sorted(set(REASON_KINDS) - seen)}"
    assert sum(g["subset"] for g in got) >= 20, "floor: 20 ledgers rendered with a strict-subset --slug"
    assert all(g["other"] >= 1 for g in got), "floor: every ledger holds an other-row stage in view"


def rich_plan():
    """One slug with rows in most phases, a signoff and a link: a base for the other-row differential."""
    p = Plan()
    for k in range(3):
        p.file(fpath(k), f"rich {k}\n")
    for ph in ("spec", "claim", "test", "review", "build", "staging", "trail", "dashboard-lint"):
        p.gate("s1", ph, "chk", inputs=[fpath(0), fpath(1)])
    gid = p.gate("s1", "handoff", "hnd", status="fail", inputs=[fpath(2)])
    p.link("s1", "element:E-1", f"gate:{gid}")
    p.signoff("s1", "E-1", "D-1", "yes")
    p.artifact("s1", "spec", fpath(0), stage="notes")
    return p


@pytest.mark.parametrize("stage", DIFF_STAGES)
def test_c_dash_35_failing_other_stage_changes_only_other_rows_and_time(mkrig, stage):
    """C-DASH-35 differential: one more failing gate row with the stage design-signoff, demo, infra-proof or
    staging-x changes other_rows and ledger_time and nothing else (no chip, ring or combined colour)."""
    faults, blk, info = check_35_ledger(mkrig(), rich_plan(), stage)
    assert faults == [], faults
    assert stage in info.other_rows and stage in blk["other_rows"]


def test_c_dash_35_judge_says_yes():
    """C-DASH-35 verdict function, good input: the all-grey block of an artifact-only ledger, and the same
    block with chips from the closed list, get no fault. GREEN-TODAY: a pure function, no script runs."""
    p = Plan()
    p.file("docs/a.md", "a\n")
    p.artifact("s1", "spec", "docs/a.md", stage="notes")
    info = info_of_plan(p)
    blk = grey_block(["s1"], [], p.lines[-1]["at"])
    assert judge_35(blk, info) == []
    ch = blk["slugs"][0]["phases"]
    ch["review"] = {"color": "amber", "reason": "open findings 3", "state": "stale", "text": "stale: open findings 3"}
    ch["dashboard-match"] = {"color": "green", "reason": None, "state": "passed", "text": "passed, 5 h old"}
    ch["trail"] = {"color": "red", "reason": None, "state": "failed", "text": "failed"}
    ch["infra-proof"] = {"color": "amber", "reason": "no config", "state": "stale", "text": "stale: no config"}
    info.runners.add("r")
    ch["demo"] = {"color": "green", "reason": None, "state": "passed", "text": "passed"}
    assert judge_35(blk, info) == []
    ch["review"]["text"] = "stale: open findings"  # an amber text that is not `stale: <reason>`
    assert judge_35(blk, info) == ["chip-reason"]
    ch["review"]["text"] = "stale: open findings 3"
    assert judge_35(blk, info) == []


def empty_at_plan(artifact_at, close_at, gate_at=None, drop_artifact_at=None):
    """One slug, one artifact row whose `at` is `artifact_at` (or no `at` key, or null), an optional `item_close`
    line whose `at` is `close_at`, and an optional gate row stamped `gate_at`. Rows the field rules of C-DASH-20
    let an empty `at` through: an artifact row and an item_close line obey replay_record alone."""
    p = Plan()
    p.file("docs/a.md", "a\n")
    p.artifact("s1", "spec", "docs/a.md", at=artifact_at)
    if drop_artifact_at == "absent":
        del p.lines[-1]["at"]
    elif drop_artifact_at == "null":
        p.lines[-1]["at"] = None
    if close_at is not None:
        p.item_close(1, at=close_at)
    if gate_at is not None:
        p.gate("s1", "review", "chk", inputs=["docs/a.md"], at=gate_at)
    return p


EMPTY_AT_35 = [
    # (name, plan builder args, the ledger_time 0.7 gives)
    ("artifact-empty", dict(artifact_at="", close_at=None), ""),
    ("close-empty-artifact-absent", dict(artifact_at="", close_at="", drop_artifact_at="absent"), ""),
    ("close-empty-artifact-null", dict(artifact_at="", close_at="", drop_artifact_at="null"), ""),
    ("both-empty", dict(artifact_at="", close_at=""), ""),
    ("no-string-at", dict(artifact_at="", close_at=None, drop_artifact_at="null"), None),
    ("empty-below-a-real-stamp", dict(artifact_at="", close_at="", gate_at="2026-11-10T09:00:01"),
     "2026-11-10T09:00:01"),
]


@pytest.mark.parametrize("name,args,want", EMPTY_AT_35, ids=[e[0] for e in EMPTY_AT_35])
def test_c_dash_35_ledger_time_reads_an_empty_string_at(mkrig, name, args, want):
    """C-DASH-35 / 0.7: ledger_time is the greatest string `at` over every replayed line, item_close lines
    included, so an `at` of "" on an artifact row or on an item_close line, when no other string `at` exists,
    gives "" and never null; null belongs to a ledger with no string `at` at all; a real stamp outranks "". The
    page is rendered live and the value is judged against the oracle read from the ledger file."""
    plan = empty_at_plan(**args)
    assert oracle_ledger_time(plan.lines) == want, "the case itself: the oracle must give the value the claim names"
    faults, blk, info = check_35_ledger(mkrig(), plan)
    assert faults == [], faults
    assert blk["ledger_time"] == want, f"ledger_time is {blk['ledger_time']!r}, 0.7 gives {want!r}"
    assert (blk["ledger_time"] is None) == (want is None)


@pytest.mark.parametrize("letter", list("abcdefghijklmnopq"))
def test_c_dash_35_b_f(letter):
    """C-DASH-35 B_f: every stored known-bad block fails the verdict function with the recorded fault.
    GREEN-TODAY: the stored block and the stored ledger are the input, so no script runs and the judge must
    say no."""
    case = load_fixture("C-DASH-35")[letter]
    plan = Plan.from_data(case["plan"])
    info = Info(plan.lines, plan.view, plan.config, case.get("repo_paths", []))
    base = json.loads(case["base_block"]) if case.get("base_block") else None
    got = judge_35(json.loads(case["block"]), info, base=base)
    assert got, f"the judge accepted known-bad case {case['name']}"
    assert set(case["faults"]) <= set(got), f"{case['name']}: wanted {case['faults']}, judge said {got}"


@pytest.mark.parametrize("letter", list("abcdefghijklmnopq"))
def test_c_dash_35_b_f_ledgers_render_clean(mkrig, letter):
    """C-DASH-35 T12: the ledger of every known-bad case, rendered live by the real script, gets no fault, so
    each stored case is a defect of the output, not of the ledger."""
    plan = Plan.from_data(load_fixture("C-DASH-35")[letter]["plan"])
    faults, _, _ = check_35_ledger(mkrig(), plan)
    assert faults == [], faults


MUT_35 = {
    "1": ("j", "other_rows from artifact rows as well", r'''
p = real(argv)
if p.returncode == 0 and is_write(argv):
    path = page_path(argv)
    data = open(path, "rb").read()
    obj = block_of(data)
    lines = [json.loads(x) for x in open(os.path.join(val(argv, "--repo"), ".truth", "ledger.jsonl"), encoding="utf-8")
             if x.strip()]
    shown = [s["slug"] for s in obj["slugs"]]
    more = {a["stage"] for a in lines if a.get("op") == "artifact" and a.get("stage") and a["slug"] in shown
            and not a["stage"].startswith("infra:")}
    obj["other_rows"] = sorted(set(obj["other_rows"]) | more)
    text = json.dumps(obj, sort_keys=True, separators=(",", ":")).replace("<", "\\u003c").replace(">", "\\u003e")
    open(path, "wb").write(put_block(data, text.replace("&", "\\u0026").encode("ascii")))
finish(p)
'''),
    "2": ("m", "a gate phase matched by stage prefix", r'''
p = real(argv)
if p.returncode == 0 and is_write(argv):
    path = page_path(argv)
    data = open(path, "rb").read()
    obj = block_of(data)
    lines = [json.loads(x) for x in open(os.path.join(val(argv, "--repo"), ".truth", "ledger.jsonl"), encoding="utf-8")
             if x.strip()]
    for s in obj["slugs"]:
        for ph in list(s["phases"]):
            rows = [g for g in lines if g.get("op") == "gate" and g["slug"] == s["slug"] and g["stage"].startswith(ph)]
            if ph not in ("design-signoff", "infra-proof", "demo") and rows and max(rows, key=lambda g: g["id"])["status"] == "fail":
                s["phases"][ph] = {"color": "red", "reason": None, "state": "failed", "text": "failed"}
    text = json.dumps(obj, sort_keys=True, separators=(",", ":")).replace("<", "\\u003c").replace(">", "\\u003e")
    open(path, "wb").write(put_block(data, text.replace("&", "\\u0026").encode("ascii")))
finish(p)
'''),
    "3": ("k", "ledger_time from gate rows only", r'''
p = real(argv)
if p.returncode == 0 and is_write(argv):
    path = page_path(argv)
    data = open(path, "rb").read()
    obj = block_of(data)
    lines = [json.loads(x) for x in open(os.path.join(val(argv, "--repo"), ".truth", "ledger.jsonl"), encoding="utf-8")
             if x.strip()]
    ats = [g["at"] for g in lines if g.get("op") == "gate"]
    obj["ledger_time"] = max(ats) if ats else None
    text = json.dumps(obj, sort_keys=True, separators=(",", ":")).replace("<", "\\u003c").replace(">", "\\u003e")
    open(path, "wb").write(put_block(data, text.replace("&", "\\u0026").encode("ascii")))
finish(p)
'''),
}


def plan_35_mut(letter):
    """The ledger a seeded mutant must fail on: the stored case's own ledger, built here from its words."""
    p = Plan()
    p.file("docs/a.md", "a\n")
    gid = p.gate("s1", "review", "rev", inputs=["docs/a.md"])
    if letter == "j":  # a stage only an artifact row holds
        p.gate("s1", "staging-x", "xchk")
        p.artifact("s1", "spec", "docs/a.md", stage="notes")
    elif letter == "m":  # a failing staging-x row after a passing staging row
        p.gate("s1", "staging", "stg", inputs=["docs/a.md"])
    elif letter == "k":  # the newest line is an item_close
        p.gate("s1", "staging-x", "xchk")
        p.item_close(p.item("s1", gid))
    return p


@pytest.mark.parametrize("mut", sorted(MUT_35))
def test_c_dash_35_b_o(mkrig, mut):
    """C-DASH-35 B_o: a live mutant (other_rows from artifact rows, a gate phase matched by stage prefix, or
    ledger_time from gate rows only) turns the check red on the case the claim names."""
    letter, _why, main = MUT_35[mut]
    rig = mkrig(wrapper=wrapped(main))
    faults, _, _ = check_35_ledger(rig, plan_35_mut(letter), "staging-x" if letter == "m" else None)
    assert faults, "the check let a seeded mutant through"


def test_c_dash_35_slug_names_that_are_prefixes_of_each_other_stay_apart(mkrig):
    """C-DASH-35 (slug scope of C-DASH-21; kill row for the equivalents-judge survivor "slug prefix a/ab"): a ledger
    of the two slugs a and ab, one gate row each (a passes `spec`, ab fails `spec`, and each holds one other-row
    stage of its own), holds exactly one slug object for a and exactly one for ab, whether the view is both, a alone
    or ab alone. A build that matches slugs by prefix (`ab` starts with `a`) lets a's view show ab's failing chip,
    ab's other-row stage or a second slug object."""
    rig = mkrig()
    p = Plan()
    p.file("docs/a.md", "a\n")
    p.gate("a", "spec", "chk", status="pass", inputs=["docs/a.md"])
    p.gate("ab", "spec", "chk", status="fail", inputs=["docs/a.md"])
    p.gate("a", "other-of-a", "xchk", status="pass", inputs=["docs/a.md"])
    p.gate("ab", "other-of-ab", "xchk", status="pass", inputs=["docs/a.md"])
    repo = rig.prepare(p, rig.new_repo("acme", "pfx"))

    def view(slugs):
        res = rig.dash(repo, None, slugs)
        assert res.code == 0, f"write mode exited {res.code}: {res.err[:200]!r}"
        return read_block((repo / P).read_bytes())

    both, only_a, only_ab = view([]), view(["a"]), view(["ab"])
    got = {"both": [s["slug"] for s in both["slugs"]], "a": [s["slug"] for s in only_a["slugs"]],
           "ab": [s["slug"] for s in only_ab["slugs"]]}
    assert got == {"both": ["a", "ab"], "a": ["a"], "ab": ["ab"]}, f"the slugs in view are {got}"
    for name, blk in (("both", both), ("a", only_a), ("ab", only_ab)):
        count_a = sum(1 for s in blk["slugs"] if s["slug"] == "a")
        count_ab = sum(1 for s in blk["slugs"] if s["slug"] == "ab")
        want_a, want_ab = (1 if name in ("both", "a") else 0), (1 if name in ("both", "ab") else 0)
        assert (count_a, count_ab) == (want_a, want_ab), (
            f"view {name}: {count_a} object(s) for a and {count_ab} for ab, want {want_a} and {want_ab}")
    chip = lambda blk, slug: next(s for s in blk["slugs"] if s["slug"] == slug)["phases"]["spec"]["color"]  # noqa: E731
    assert chip(both, "a") == chip(only_a, "a") == "green", "slug a reads another slug's row for its spec chip"
    assert chip(both, "ab") == chip(only_ab, "ab") == "red", "slug ab reads another slug's row for its spec chip"
    assert only_a["other_rows"] == ["other-of-a"], f"the view a lists the other rows {only_a['other_rows']}"
    assert only_ab["other_rows"] == ["other-of-ab"], f"the view ab lists the other rows {only_ab['other_rows']}"
    assert both["other_rows"] == ["other-of-a", "other-of-ab"], f"the view of both lists {both['other_rows']}"


def check_slug_scope_35(rig, repo_name, rows):
    """C-DASH-35 / C-DASH-21 slug scope, shared by the kill rows below. `rows` = [(slug, spec status, other-row stage)],
    two slugs, each with one `spec` gate row of its own status and one gate row of an other-row stage of its own. Writes
    the page for each slug alone and for no --slug flag, then holds each view to the slugs it names: exactly one slug
    object per slug in view, each spec chip the colour its own row gives, the other_rows of the slugs in view only and
    the combined phases and rings the fold of the slug objects in view (so a view of one slug folds that slug alone)."""
    p = Plan()
    p.file("docs/a.md", "a\n")
    for slug, status, other in rows:
        p.gate(slug, "spec", "chk", status=status, inputs=["docs/a.md"])
        p.gate(slug, other, "xchk", status="pass", inputs=["docs/a.md"])
    repo = rig.prepare(p, rig.new_repo("acme", repo_name))
    color = {"pass": "green", "fail": "red"}
    names = sorted(slug for slug, _st, _ot in rows)
    own = {slug: (color[status], other) for slug, status, other in rows}

    def view(slugs):
        res = rig.dash(repo, None, slugs)
        assert res.code == 0, f"write mode exited {res.code}: {res.err[:200]!r}"
        return read_block((repo / P).read_bytes())

    for label, slugs, want in [("both", [], names)] + [(f"--slug {n}", [n], [n]) for n in names]:
        blk = view(slugs)
        got = [s_["slug"] for s_ in blk["slugs"]]
        assert got == want, f"view {label}: the slugs in view are {got}, want {want}"
        for s_ in blk["slugs"]:
            assert s_["phases"]["spec"]["color"] == own[s_["slug"]][0], (
                f"view {label}: slug {s_['slug']!r} reads the spec chip {s_['phases']['spec']['color']}, "
                f"its own row gives {own[s_['slug']][0]}")
        want_other = sorted(own[n][1] for n in want)
        assert blk["other_rows"] == want_other, f"view {label}: other_rows read {blk['other_rows']}, want {want_other}"
        worst = next(c for c in WORST_38 if c in [own[n][0] for n in want])
        assert blk["combined"]["phases"]["spec"] == worst, (
            f"view {label}: combined spec reads {blk['combined']['phases']['spec']}, the fold of its slugs is {worst}")
        rings = {s_["slug"]: s_["rings"] for s_ in blk["slugs"]}
        want_rings = {k: next(c for c in WORST_38 if c in [r[k] for r in rings.values()]) for k in "0123"}
        assert blk["combined"]["rings"] == want_rings, (
            f"view {label}: combined rings read {blk['combined']['rings']}, the fold of its slugs is {want_rings}")


def test_c_dash_35_a_slug_name_that_ends_another_slug_name_stays_apart(mkrig):
    """C-DASH-35 (slug scope of C-DASH-21; kill row for the equivalents-judge survivor "slug suffix b/ab"): a ledger of
    the two slugs b (its `spec` row passes) and ab (its `spec` row fails), each with an other-row stage of its own,
    holds one slug object for b and one for ab; --slug b, --slug ab and no flag each list the chips, other_rows and
    combined colours of the slugs in view only. A build that matches slugs by suffix (`ab` ends with `b`) lets the
    view of b show ab's red chip, ab's other-row stage and a red combined spec."""
    check_slug_scope_35(mkrig(), "sfx", [("b", "pass", "other-of-b"), ("ab", "fail", "other-of-ab")])


def test_c_dash_35_slug_names_that_differ_in_case_stay_apart(mkrig):
    """C-DASH-35 (slug scope of C-DASH-21; kill row for the equivalents-judge survivor "slug case-folding"): a ledger
    of the two slugs B (its `spec` row passes) and b (its `spec` row fails), each with an other-row stage of its own,
    gives two separate views: --slug b shows b's rows only, --slug B shows B's only, and no flag lists B then b (code
    point order), each with its own chips. A build that folds the case of a slug name merges the two or lets one
    view show the other's red chip and other-row stage."""
    check_slug_scope_35(mkrig(), "case", [("B", "pass", "other-of-upper"), ("b", "fail", "other-of-lower")])


def check_link_slug_scope_35(rig, repo_name, link_slug, other_slug):
    """C-DASH-35 / C-DASH-21 slug scope for the LINK rows (kill rows of round 3): `link_slug` holds a gate row, an element
    link of its own (`e-<slug>`) and a `yes` sign-off of that element; `other_slug` holds one failing `spec` gate row and
    no link. The other slug's view lists no element at all and reads a grey design-signoff chip (it has no element), the
    link slug's view holds its element (green) and a green design-signoff chip, and the view of both holds the element once
    beside the two slug objects, each with the chips of its own rows only."""
    el = f"e-{link_slug}"
    p = Plan()
    p.file("docs/a.md", "a\n")
    claim = p.gate(link_slug, "claim", "chk", status="pass", inputs=["docs/a.md"])
    p.link(link_slug, f"element:{el}", f"gate:{claim}")
    p.signoff(link_slug, el, "D-1", "yes")
    p.gate(other_slug, "spec", "chk", status="fail", inputs=["docs/a.md"])
    repo = rig.prepare(p, rig.new_repo("acme", repo_name))

    def view(slugs):
        res = rig.dash(repo, None, slugs)
        assert res.code == 0, f"write mode exited {res.code}: {res.err[:200]!r}"
        return read_block((repo / P).read_bytes())

    only_other, only_link, both = view([other_slug]), view([link_slug]), view([])
    assert only_other["combined"]["elements"] == {}, (
        f"view {other_slug!r} holds the elements {only_other['combined']['elements']} that only {link_slug!r} links")
    assert [s_["slug"] for s_ in only_other["slugs"]] == [other_slug]
    one = only_other["slugs"][0]["phases"]
    assert one["design-signoff"]["color"] == "grey", f"slug {other_slug!r} reads {link_slug!r}'s link: {one['design-signoff']}"
    assert one["spec"]["color"] == "red" and one["claim"]["color"] == "grey", f"view {other_slug!r}: {one['spec']} {one['claim']}"
    assert only_other["combined"]["phases"]["design-signoff"] == "grey"
    assert only_link["combined"]["elements"] == {el: "green"}, f"view {link_slug!r} holds {only_link['combined']['elements']}"
    assert [s_["slug"] for s_ in only_link["slugs"]] == [link_slug]
    mine = only_link["slugs"][0]["phases"]
    assert mine["design-signoff"]["color"] == "green" and mine["spec"]["color"] == "grey" and mine["claim"]["color"] == "green"
    assert both["combined"]["elements"] == {el: "green"}, f"the view of both holds {both['combined']['elements']}"
    by = {s_["slug"]: s_["phases"] for s_ in both["slugs"]}
    assert sorted(by) == sorted([link_slug, other_slug])
    assert by[link_slug] == mine and by[other_slug] == one, "a slug object differs between the view of both and its own view"


@pytest.mark.parametrize("link_slug,other_slug", [("a", "ab"), ("ab", "a"), ("b", "ab"), ("ab", "b"), ("B", "b"),
                                                  ("b", "B")])
def test_c_dash_35_a_link_row_of_one_slug_never_gives_its_element_to_a_look_alike_slug(mkrig, link_slug, other_slug):
    """C-DASH-35 (slug scope of C-DASH-21; kill row for the equivalents-judge survivor "link-row slug fuzz"): one slug
    links the element `e-<slug>` (a `yes` sign-off on it) and the look-alike slug (a prefix, a suffix or the other case
    of the first: a/ab, b/ab, B/b, each way round) holds one failing `spec` row and no link. With `--slug` the look-alike
    alone, combined.elements is {} and its design-signoff chip is grey; with `--slug` the linking slug, the element is
    there and its design-signoff chip green. A build that matches the slug of a link row by prefix, suffix or case-fold
    hands the element (and the green chip) to the other slug."""
    check_link_slug_scope_35(mkrig(), "lnk" + f"{link_slug}/{other_slug}".encode().hex(), link_slug, other_slug)


@pytest.mark.parametrize("link_slug,other_slug", [("a ", "a"), ("a\u00a0", "a"), (" a", "a"), ("a\t", "a")],
                         ids=["trail-space-link", "trail-nbsp-link", "lead-space-link", "trail-tab-link"])
def test_c_dash_35_a_link_row_of_a_whitespace_look_alike_slug_never_gives_its_element(mkrig, link_slug, other_slug):
    """C-DASH-19 / C-DASH-35 (kill row of the capped judge, round 2, "link strip / nbsp strip"): a link row counts only
    for its exact slug. The ledger lines are written by hand: `link_slug` holds a gate row, an element link of its own and
    a `yes` sign-off of that element (its slug carries the whitespace: the ledger line is written by hand, which the
    replay of C-DASH-19 accepts); `other_slug` (the same word without it, a valid `--slug` of C-DASH-13) holds one
    failing `spec` gate row and no link. With `--slug` the other spelling alone, no element
    is in the block and its design-signoff chip stays grey: the link and the sign-off belong to another slug. A build that
    strips whitespace (str.strip, or only the no-break space) from the slug of a link row hands it the element."""
    el = "e-link"
    p = Plan()
    p.file("docs/a.md", "a\n")
    claim = p.gate(link_slug, "claim", "chk", status="pass", inputs=["docs/a.md"])
    p.link(link_slug, f"element:{el}", f"gate:{claim}")
    p.signoff(link_slug, el, "D-1", "yes")
    p.gate(other_slug, "spec", "chk", status="fail", inputs=["docs/a.md"])
    rig = mkrig()
    repo = rig.prepare(p, rig.new_repo("acme", "lw" + f"{link_slug}/{other_slug}".encode().hex()))
    res = rig.dash(repo, None, [other_slug])
    assert res.code == 0, f"write mode exited {res.code}: {res.err[:200]!r}"
    block = read_block((repo / P).read_bytes())
    assert block["combined"]["elements"] == {}, (
        f"view {other_slug!r} holds the elements {block['combined']['elements']} that only {link_slug!r} links")
    assert [s_["slug"] for s_ in block["slugs"]] == [other_slug]
    one = block["slugs"][0]["phases"]
    assert one["design-signoff"]["color"] == "grey", f"slug {other_slug!r} reads {link_slug!r}'s link: {one['design-signoff']}"
    assert one["spec"]["color"] == "red" and one["claim"]["color"] == "grey", f"{one['spec']} {one['claim']}"
    assert block["combined"]["phases"]["design-signoff"] == "grey"


@pytest.mark.parametrize("bad_slug", ["a ", "a\u00a0"], ids=["trail-space-slug", "trail-nbsp-slug"])
def test_c_dash_35_a_whitespace_slug_on_the_command_line_is_the_usage_refusal_of_c_dash_13(mkrig, bad_slug):
    """C-DASH-35 / C-DASH-13 (the other half of the whitespace look-alike kill row): the slug of the ledger rows `a`
    (a link row and a `yes` sign-off among them) and the same word with a trailing space or no-break space, held by a
    failing `spec` gate row written by hand. `--slug` with the whitespace spelling does not match
    `[A-Za-z0-9][A-Za-z0-9._-]*` in full, so write mode exits 2 with empty stdout and one stderr line, and every path of
    the repo keeps its bytes, mode and st_mtime_ns: no element is read for it and no page is written."""
    el = "e-link"
    p = Plan()
    p.file("docs/a.md", "a\n")
    claim = p.gate("a", "claim", "chk", status="pass", inputs=["docs/a.md"])
    p.link("a", f"element:{el}", f"gate:{claim}")
    p.signoff("a", el, "D-1", "yes")
    p.gate(bad_slug, "spec", "chk", status="fail", inputs=["docs/a.md"])
    rig = mkrig()
    repo = rig.prepare(p, rig.new_repo("acme", "lr" + bad_slug.encode().hex()))
    before = snapshot(repo)
    res = rig.dash(repo, None, [bad_slug])
    exits_two(res)
    assert snapshot(repo) == before, f"a refused --slug {bad_slug!r} changed the repo"


# ------------------------------------------------------------------------------------------------------------
# C-DASH-36: one ledger and one tree give one page, whatever the seed, cwd, spelling, slug order or place
# ------------------------------------------------------------------------------------------------------------
STAGES_36 = ["omega-run", "Beta-x", "kappa-x", "alpha-x", "sigma-x", "delta-x", "zeta-x", "theta-x", "mu-x",
             "gamma-x", "pi-x", "epsilon-x", "rho-x"]
EDITED_36 = [f"{c}.md" for c in "abcdefgh"]
GROUP_ALL, GROUP_AB = "all", "ab"


def plan_36():
    """The scope of C-DASH-36: slugs a, b and c; 13 other-row stages written in an order that is neither
    ascending nor descending; a latest passing review row of slug a that stores a.md to h.md, all edited after
    the row; two non-local runners, alpha and beta (beta first in the file), each with its proof lint missing;
    element links on slugs a and b."""
    p = Plan(base="2099-06-01T00:00:00")
    for name in EDITED_36:
        p.file(name, f"first {name}\n")
    for k in range(3):
        p.file(f"docs/n{k}.md", f"noise {k}\n")
    p.runner("beta", proof=("lint",))
    p.runner("alpha", proof=("lint",))
    p.artifact("a", "spec", "docs/n0.md", stage="notes", cli=True)
    p.artifact("b", "spec", "docs/n1.md")
    for i, stage in enumerate(STAGES_36):
        p.gate("abc"[i % 3], stage, "xchk", "fail" if i % 5 == 4 else "pass", inputs=[f"docs/n{i % 3}.md"],
               cli=(i == 0))
    claim = {}
    for k, sl in enumerate("abc"):
        for ph in ("spec", "claim", "test"):
            gid = p.gate(sl, ph, "chk", inputs=[f"docs/n{k}.md"])
            claim[sl, ph] = gid
    p.gate("b", "review", "rvw", inputs=["docs/n1.md"])
    p.gate("c", "review", "rvw", "fail", inputs=["docs/n2.md"])
    p.gate("a", "infra:alpha", "canary", inputs=["ci/alpha.yml"])
    p.gate("a", "infra:beta", "canary", inputs=["ci/beta.yml"])
    p.link("a", "element:E-1", f"gate:{claim['a', 'claim']}")
    p.link("b", "element:E-2", f"gate:{claim['b', 'claim']}")
    p.signoff("a", "E-1", "D-1", "yes")
    p.signoff("b", "E-2", "D-2", "no")
    p.gate("a", "review", "rvw", inputs=EDITED_36)
    for name in EDITED_36:
        p.edit(name, f"second {name}\n")
    return p


def scope_36(plan):
    """T2: what the claim's scope asks of the ledger, read from the plan; the faults name what falls short."""
    bad = []
    info = Info(plan.lines, plan.view, plan.config)
    if info.shown != ["a", "b", "c"]:
        bad.append("slugs")
    order = []
    for g in plan.lines:
        if g["op"] == "gate" and g["stage"] not in GATE13 and not g["stage"].startswith("infra:") \
                and g["stage"] not in order:
            order.append(g["stage"])
    if len(order) < 12 or order == sorted(order) or order == sorted(order, reverse=True):
        bad.append("stages")
    reviews = [g for g in plan.lines if g["op"] == "gate" and g["slug"] == "a" and g["stage"] == "review"]
    last = max(reviews, key=lambda g: g["id"]) if reviews else None
    stored = json.loads(last["inputs"]) if last else []
    if (not last or last["status"] != "pass" or len(stored) < 8
            or any(plan.files.get(i["path"]) is None or plan.sha_of(i["path"]) == i["sha256"] for i in stored)):
        bad.append("review")
    tbl = tomllib.loads(plan.config or "").get("runners", {})
    if sorted(n for n, t in tbl.items() if t.get("kind") != "local") != ["alpha", "beta"] \
            or any(t.get("proof") != ["lint"] for t in tbl.values()):
        bad.append("runners")
    if any(g["op"] == "gate" and g["checker"] == "lint" for g in plan.lines):
        bad.append("lint-row")
    if len({r["slug"] for r in plan.lines if r["op"] == "link" and r["from_kind"] == "element"}) < 2:
        bad.append("links")
    return bad


def tree_sig(root):
    """A tree as its paths with type, content hash and mode (no times): two fresh copies compare equal."""
    return {k: v[:3] for k, v in snapshot(root).items()}


def spells_36(rig):
    """The ways a run spells its working folder, --repo and --page: each takes the repo copy to run on and
    gives (cwd, --repo as typed, --page as typed)."""
    def fresh_abs(c):
        return rig.fresh(), str(c), P

    def in_root(c):
        return c, ".", P

    def in_docs(c):
        return c / "docs", "..", P

    def rel_repo(c):
        cwd = rig.fresh()
        return cwd, os.path.relpath(c, cwd), P

    def via_link(c):
        lnk = rig.fresh("lnk") / "acme"
        os.symlink(c, lnk)
        return rig.fresh(), str(lnk), P

    def abs_page(c):
        return rig.fresh(), str(c), str(c / P)

    def dotted_page(c):
        return rig.fresh(), str(c), "docs/design/../design/build-dashboard.html"

    return {"abs": fresh_abs, "root": in_root, "docs": in_docs, "rel": rel_repo, "link": via_link,
            "page-abs": abs_page, "page-dot": dotted_page}


# (name, slug set, --slug values, spelling): a = eight processes, b = the working folder, c = the --repo spelling,
# d = the --page spelling, e = the --slug order, f = two places of the tree
VARIANTS_36 = (
    [(f"a{i}", GROUP_ALL, (), "abs") for i in range(1, 9)]
    + [("b-root", GROUP_ALL, (), "root"), ("b-docs", GROUP_ALL, (), "docs"),
       ("c-rel", GROUP_ALL, (), "rel"), ("c-link", GROUP_ALL, (), "link"),
       ("d-abs", GROUP_ALL, (), "page-abs"), ("d-dot", GROUP_ALL, (), "page-dot"),
       ("f-1", GROUP_ALL, (), "abs"), ("f-2", GROUP_ALL, (), "abs"),
       ("e-ab", GROUP_AB, ("a", "b"), "abs"), ("e-ba", GROUP_AB, ("b", "a"), "abs"),
       ("e-aba", GROUP_AB, ("a", "b", "a"), "abs")])
SLUG_SPELLINGS_36 = [("a", "b"), ("b", "a"), ("a", "b", "a")]


def one_variant_36(rig, base, sig, spells, variant):
    """One write on its own fresh copy of the pre-write tree, then --check in every other variant of the same
    slug set on that same copy."""
    name, group, slugs, how = variant
    if name == "f-1":
        shutil.rmtree(rig.R)
        shutil.copytree(base, rig.R, symlinks=True)
        copy = rig.R
    elif name == "f-2":
        (rig.T / "other").mkdir(exist_ok=True)
        copy = rig.T / "other" / "acme2"
        shutil.copytree(base, copy, symlinks=True)
    else:
        copy = rig.clone(base)
    assert tree_sig(copy) == sig, "T8: a variant must start from a fresh copy of the pre-write tree"
    cwd, repo, page = spells[how](copy)
    res = rig.dash(repo, None, slugs, page, cwd=cwd)
    rec = {"name": name, "group": group, "code": res.code, "page": None, "checks": [], "err": res.err[:200],
           "wrote": res.out[:200]}
    if res.code != 0:
        return rec
    rec["page"] = (copy / P).read_bytes()
    if group == GROUP_ALL:
        others = [(h, ()) for h in spells if h != how]
    else:
        others = [("abs", s) for s in SLUG_SPELLINGS_36 if s != tuple(slugs)]
    for h, s in others:
        cwd2, repo2, page2 = spells[h](copy)
        chk = rig.dash(repo2, "--check", s, page2, cwd=cwd2)
        rec["checks"].append(chk.code)
    return rec


def run_36(rig, plan=None):
    """Every variant of the claim on one ledger and one tree: the run records the verdict function reads."""
    plan = plan or plan_36()
    base = rig.prepare(plan, rig.new_repo("acme", "base"), use_cli=True)
    good_ledger(rig, base)
    sig = tree_sig(base)
    spells = spells_36(rig)
    with concurrent.futures.ThreadPoolExecutor(max_workers=8) as pool:
        return list(pool.map(lambda v: one_variant_36(rig, base, sig, spells, v), VARIANTS_36))


def judge_36(runs):
    """The verdict of C-DASH-36 over run records {name, group, code, page, checks}: a variant that exits other
    than 0, two pages of one slug set that differ by one byte, a --check after a write that exits other than 0."""
    faults = set()
    pages = {}
    if not runs:
        faults.add("empty")
    for r in runs:
        if r["code"] != 0 or r["page"] is None:
            faults.add("exit")
            continue
        if any(c != 0 for c in r["checks"]):
            faults.add("check")
        pages.setdefault(r["group"], set()).add(r["page"])
    if any(len(v) > 1 for v in pages.values()):
        faults.add("bytes")
    return sorted(faults)


def floors_36(runs, plan):
    """T2: the scope took effect, so an order bug had room to show: 13 other-row stages, the review chip of slug
    a that names its first edited input, the infra-proof chip that names its first runner."""
    page = {r["group"]: r["page"] for r in runs if r["page"] is not None}
    full = read_block(page[GROUP_ALL])
    assert [s["slug"] for s in full["slugs"]] == ["a", "b", "c"]
    assert len(full["other_rows"]) >= 12 and full["other_rows"] == sorted(STAGES_36)
    a = full["slugs"][0]["phases"]
    assert a["review"]["text"] == "stale: input changed a.md", a["review"]
    assert a["infra-proof"]["color"] == "amber" and a["infra-proof"]["text"] == "stale: proof missing (alpha/lint)"
    two = read_block(page[GROUP_AB])
    assert [s["slug"] for s in two["slugs"]] == ["a", "b"]
    assert two["other_rows"] == Info(plan.lines, ["a", "b"]).other_rows and len(two["other_rows"]) >= 8


def test_c_dash_36_scope_floors():
    """C-DASH-36 T2: the ledger the test builds holds the scope of the claim (three slugs, 13 other-row stages in
    neither order, a review row with 8 stored inputs all edited, two non-local runners with proof lint missing,
    element links on two slugs), and the scope check says no to a ledger without it. GREEN-TODAY: it reads the
    plan the test builds, and no script runs."""
    plan = plan_36()
    assert scope_36(plan) == [], scope_36(plan)
    thin = plan_36()
    thin.lines = [r for r in thin.lines if not (r["op"] == "gate" and r["stage"] in STAGES_36[6:])]
    assert "stages" in scope_36(thin)
    fixed = plan_36()
    fixed.runners.pop("beta")
    assert "runners" in scope_36(fixed)


def test_c_dash_36_variants(mkrig):
    """C-DASH-36: write mode over one ledger and one tree gives byte-equal pages in every variant (eight fresh
    processes; the working folder R, R/docs or a fresh folder; --repo absolute, relative and as a link; --page
    as typed, absolute and dotted; --slug in three orders; two places of the tree), each variant exits 0, and
    --check in every other variant on the same copy exits 0."""
    rig = mkrig()
    plan = plan_36()
    runs = run_36(rig, plan)
    faults = judge_36(runs)
    sick = [(r["name"], r["code"], r["checks"], r["err"]) for r in runs if r["code"] != 0 or any(r["checks"])]
    assert faults == [], f"{faults}, first failing runs {sick[:3]}"
    floors_36(runs, plan)
    assert len(runs) == len(VARIANTS_36) and sum(r["name"].startswith("a") for r in runs) == 8


def test_c_dash_36_judge_says_yes():
    """C-DASH-36 verdict function, good input: equal pages, exit 0 everywhere, every --check 0 give no fault.
    GREEN-TODAY: a pure function over run records."""
    good = page_with(E({"schema": SCHEMA}).decode("ascii"))
    runs = [{"name": "a1", "group": GROUP_ALL, "code": 0, "page": good, "checks": [0, 0]},
            {"name": "a2", "group": GROUP_ALL, "code": 0, "page": good, "checks": [0, 0]},
            {"name": "e-ab", "group": GROUP_AB, "code": 0, "page": good + b"x", "checks": [0]}]
    assert judge_36(runs) == []
    runs[1]["checks"] = [0, 1]
    assert judge_36(runs) == ["check"]


def page_with(block_text):
    """P0 with its data region replaced by the fixed wrapper around the given block text."""
    i = P0.index(BEGIN) + len(BEGIN)
    j = P0.index(END)
    return P0[:i] + W(block_text.encode("utf-8")) + P0[j:]


def runs_of_case_36(case):
    return [{"name": r["name"], "group": r["group"], "code": r["code"], "checks": r["checks"],
             "page": None if r["block"] is None else page_with(r["block"])} for r in case["runs"]]


@pytest.mark.parametrize("letter", list("abcdefg"))
def test_c_dash_36_b_f(letter):
    """C-DASH-36 B_f: every stored known-bad run set fails the verdict function with the recorded fault: two
    blocks whose other_rows differ in order, whose infra-proof chips name beta against alpha, whose review chips
    name f.md against a.md, whose reasons hold the place of the tree, whose slugs follow the typed order, one
    that lists a slug twice, and a run from R/docs that exited 2. GREEN-TODAY: the stored runs are the input, so
    no script runs and the judge must say no."""
    case = load_fixture("C-DASH-36")[letter]
    runs = runs_of_case_36(case)
    for r in runs:
        if r["page"] is not None:
            read_block(r["page"])
    got = judge_36(runs)
    assert got, f"the judge accepted known-bad case {case['name']}"
    assert set(case["faults"]) <= set(got), f"{case['name']}: wanted {case['faults']}, judge said {got}"


MUT_36 = {
    "1": ("a", "other_rows built as list(set(stages))", r'''
p = real(argv)
if p.returncode == 0 and is_write(argv):
    path = page_path(argv)
    data = open(path, "rb").read()
    obj = block_of(data)
    obj["other_rows"] = list(set(obj["other_rows"]))
    open(path, "wb").write(put_block(data, enc(obj)))
finish(p)
'''),
    "2": ("c", "stored paths walked as a set for the reasons 2 to 5", r'''
p = real(argv)
if p.returncode == 0 and is_write(argv):
    path = page_path(argv)
    data = open(path, "rb").read()
    obj = block_of(data)
    pick = next(iter({"a.md", "b.md", "c.md", "d.md", "e.md", "f.md", "g.md", "h.md"}))
    for s in obj["slugs"]:
        for chip in s["phases"].values():
            if chip["reason"] and chip["reason"].startswith("input changed "):
                chip["reason"] = "input changed " + pick
                chip["text"] = "stale: input changed " + pick
    open(path, "wb").write(put_block(data, enc(obj)))
finish(p)
'''),
}


@pytest.mark.parametrize("mut", sorted(MUT_36))
def test_c_dash_36_b_o(mkrig, mut):
    """C-DASH-36 B_o: a live mutant that builds other_rows as list(set(stages)), or that walks the stored paths as
    a set for the reasons 2 to 5, gives pages that differ between the eight processes of variant a (each draws its
    own hash seed), so the check turns red through the real CLI."""
    _letter, _why, main = MUT_36[mut]
    rig = mkrig(wrapper=wrapped(main))
    faults = judge_36(run_36(rig))
    assert "bytes" in faults, f"the check let a seeded mutant through: {faults}"


# ============================================================================================================
# C-DASH-37: --check exits 0 exactly when write mode would change nothing, 1 exactly when it would, 2 on the
# page faults, and changes nothing
# ============================================================================================================
REC_KEYS_37 = {"name", "fault", "page_arg", "slugs", "check", "oracle", "delta", "page"}
PLAIN_37 = ["spec", "claim", "test", "review", "handoff", "build", "codebase", "staging", "mike-test", "trail"]
OLD_AT_37 = "2099-01-01T00:00:00"
WALK_37 = 63
OPS_37 = ["fresh", "blank", "written", "gate-pass", "gate-fail", "gate-old", "artifact", "artifact-old", "link",
          "item", "item-close", "signoff", "edit-input", "delete-input", "edit-other", "title", "outside",
          "pretty", "junk", "slug-narrow", "slug-widen"]
# The oracle of this claim is write mode itself, run on an identical copy (T10): a render bug both modes share
# stays invisible here, and what the block holds belongs to other claims. The walk also fixes the answer of most
# states by construction, so a wrong oracle cannot hide behind a wrong check. A row stamped newer than every other
# moves ledger_time, so the page differs; an artifact row stamped older, or a second passing row of a phase that
# already passes on the same inputs, moves nothing the page shows; a file no row stores feeds no chip; bytes
# outside the region stay; a region the render would not write differs. None = no stated answer, the write
# oracle decides alone.
FIXED_37 = {"fresh": 1, "blank": 1, "written": 0, "gate-pass": 1, "gate-fail": 1, "gate-old": 0, "artifact": 1,
            "artifact-old": 0, "edit-input": 1, "delete-input": 1, "edit-other": 0, "title": 0, "outside": 0,
            "pretty": 1, "junk": 1, "slug-narrow": 1, "slug-widen": 1}
ROUND_37 = ("link", "item", "item-close", "signoff")  # round 1 stamps the row older, rounds 0 and 2 newer


def expect_37(op, rnd):
    """The answer fixed by construction for one state of the walk, or None."""
    if op in FIXED_37:
        return FIXED_37[op]
    return 1 if op in ROUND_37 and rnd != 1 else None


def page_state(repo, rel=P):
    """The page entry as lstat sees it (a FIFO or a folder is never opened): kind, inode, st_mtime_ns, mode bits
    and a content hash; None when no such path exists. The inode lives here because the snapshot of 0.2 holds
    none."""
    path = os.path.join(str(repo), rel)
    if not os.path.lexists(path):
        return None
    st = os.lstat(path)
    sha = None
    if stat.S_ISLNK(st.st_mode):
        kind, sha = "link", os.readlink(path)
    elif stat.S_ISDIR(st.st_mode):
        kind = "dir"
    elif stat.S_ISREG(st.st_mode):
        kind = "file"
        try:
            with open(path, "rb") as f:
                sha = sha_bytes(f.read())
        except OSError:
            sha = "unreadable"
    else:
        kind = "special"
    return {"kind": kind, "ino": st.st_ino, "mtime": st.st_mtime_ns, "mode": stat.S_IMODE(st.st_mode), "sha": sha}


def argv_37(repo, mode=None, slugs=(), page=P, extra=()):
    argv = ["--repo", str(repo), "--page", page]
    for sl in slugs:
        argv += ["--slug", sl]
    if mode:
        argv.append(mode)
    return argv + list(extra)


def run_timed_37(rig, argv, cwd):
    """One run as rig.run makes it, but a run past the 60 s limit comes back as code "timeout": a hang is a fault
    this claim records (a FIFO page with no writer attached), not a reason to abort the walk."""
    try:
        p = subprocess.run([sys.executable, "-I", str(rig.S / "dashboard.py"), *argv], cwd=str(cwd),
                           env=child_env(), stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
                           stderr=subprocess.PIPE, timeout=TIMEOUT)
    except subprocess.TimeoutExpired:
        return Result("timeout", b"", b"")
    return Result(p.returncode, p.stdout, p.stderr)


def text_of(data):
    """Run output for a record: strict UTF-8 where it decodes, lossless escapes where it does not."""
    return data.decode("utf-8", "surrogateescape")


def data_of(text):
    return text.encode("utf-8", "surrogateescape")


# -- the verdict function ----------------------------------------------------------------------------------------
def one_line_ok(data):
    try:
        one_line(data)
    except (AssertionError, UnicodeDecodeError):
        return False
    return True


def stdout_ok_37(code, out, page_arg):
    """Exit 0 and exit 1 print the JSON line of R-DASH-01: ok true exactly on exit 0, changed true exactly on
    exit 1, out the --page value as typed."""
    try:
        d = json_line(out, ["ok", "out", "changed"])
    except (AssertionError, ValueError, TypeError):
        return False
    return d["ok"] is (code == 0) and d["changed"] is (code == 1) and d["out"] == page_arg


def judge_37(rec):
    """The verdict of C-DASH-37 over one record {name, fault, page_arg, slugs, check, oracle, delta, page}; the
    sorted names of what is wrong. timeout: the run hung. oracle: the write run on the identical copy did not
    exit 0, printed no boolean, or printed a `changed` that disagrees with the bytes of its page (T5, E3).
    exit: the exit differs from the oracle's answer (0 for changed false, 1 for changed true). stdout: the JSON
    line of an exit 0 or 1 is not the one R-DASH-01 describes. fault: a page fault that does not exit 2 with
    empty stdout and one stderr line. snapshot: any path of T moved. page: the page lost its bytes, inode,
    mtime, mode or kind."""
    faults = set()
    chk = rec["check"]
    code = chk["code"]
    out, err = data_of(chk["out"]), data_of(chk["err"])
    if rec["fault"] is None:
        orc = rec["oracle"]
        usable = (orc is not None and orc.get("code") == 0 and type(orc.get("changed")) is bool
                  and orc["changed"] != orc["same_bytes"])
        if not usable:
            faults.add("oracle")
        elif code != "timeout" and code != (1 if orc["changed"] else 0):
            faults.add("exit")
        if code in (0, 1) and not stdout_ok_37(code, out, rec["page_arg"]):
            faults.add("stdout")
    elif code != "timeout" and (code != 2 or out != b"" or not one_line_ok(err)):
        faults.add("fault")
    if code == "timeout":
        faults.add("timeout")
    if rec["delta"]:
        faults.add("snapshot")
    if rec["page"]["before"] != rec["page"]["after"]:
        faults.add("page")
    return sorted(faults)


# -- records ------------------------------------------------------------------------------------------------------
def state_rec_37(ino=4101, mtime=1767000000123456789, sha=None):
    return {"kind": "file", "ino": ino, "mtime": mtime, "mode": 420, "sha": sha or sha_bytes(b"page one")}


def walk_rec_37(code, name="x"):
    """A good record of a repo state: the check exit follows the oracle, stdout is the JSON line, nothing moved."""
    changed = code == 1
    out = json.dumps({"ok": not changed, "out": P, "changed": changed}) + "\n"
    return {"name": name, "fault": None, "page_arg": P, "slugs": [],
            "check": {"code": code, "out": out, "err": "page differs\n" if changed else ""},
            "oracle": {"code": 0, "changed": changed, "same_bytes": not changed},
            "delta": [], "page": {"before": state_rec_37(), "after": state_rec_37()}}


def fault_rec_37(fault, err="dashboard.py: the page does not exist or is no regular file\n", name="x"):
    """A good record of a page fault: exit 2, empty stdout, one stderr line, nothing moved."""
    return {"name": name, "fault": fault, "page_arg": P, "slugs": [],
            "check": {"code": 2, "out": "", "err": err}, "oracle": None, "delta": [],
            "page": {"before": state_rec_37(), "after": state_rec_37()}}


# -- one repo state of the seeded walk -----------------------------------------------------------------------------
def plan_37(i):
    """Base ledger number i of the walk: slugs a and b, each with an artifact row and three to five gate rows of
    plain phases (no dashboard-match, spec-inspection, dashboard-lint or infra row, so no age and no config
    enters the page); slug a also holds a review row that stores f1, a claim row, a codebase row with one open
    finding, one element link and one signoff. Returns (plan, ids)."""
    rng = random.Random(3700 + i)
    p = Plan(base="2099-06-01T00:00:00")
    for k in range(5):
        p.file(fpath(k), f"text {k}\n")
    p.file("docs/unrelated.md", "unrelated\n")
    first = True
    for sl in "ab":
        p.artifact(sl, "spec", fpath(0), stage=rng.choice([None, "notes"]), cli=(sl == "a"))
        for _ in range(rng.randint(3, 5)):
            ins = sorted(rng.sample([fpath(k) for k in range(5)], rng.randint(1, 3)))
            p.gate(sl, rng.choice(PLAIN_37), "chk", rng.choice(["pass"] * 4 + ["fail"]), inputs=ins,
                   cli=(sl == "a" and first))
            first = False
    ids = {"review": p.gate("a", "review", "rev", inputs=[fpath(1)]),
           "claim": p.gate("a", "claim", "clm", inputs=[fpath(0)]),
           "codebase": p.gate("a", "codebase", "cdb", inputs=[fpath(2)])}
    p.link("a", "element:E-1", f"gate:{ids['claim']}")
    p.signoff("a", "E-1", "D-1", "yes")
    ids["item"] = p.item("a", ids["codebase"], text="open finding")
    return p, ids


def put_region_37(repo, reg):
    """The page with its data region replaced by the given bytes."""
    path = pathlib.Path(repo) / P
    data = path.read_bytes()
    i, j = data.index(BEGIN) + len(BEGIN), data.index(END)
    path.write_bytes(data[:i] + reg + data[j:])


def hand_edit_37(repo, kind, n=0):
    """A hand edit outside the data region: the <title> text, or a line before and a line after the markers."""
    path = pathlib.Path(repo) / P
    data = path.read_bytes()
    if kind == "title":
        new = re.sub(rb"<title>[^<]*</title>", b"<title>acme, hand edit %d</title>" % (n + 1), data, count=1)
    else:
        i, j = data.index(BEGIN), data.index(END) + len(END)
        new = (data[:i] + b"<p>note before the markers %d</p>\n" % (n + 1) + data[i:j]
               + b"\n<p>note after the markers</p>" + data[j:])
    assert new != data, "the hand edit changed nothing"
    path.write_bytes(new)


JUNK_37 = [b"\nnot json at all\n", W(b"{broken"), W(b'{"schema":"truth-build-dashboard/1"}')]


def apply_op_37(rig, plan, ids, repo, op, rnd):
    """The change that gives the state its name, made on a repo that was written once: a new row (a hand line
    numbered as the plan numbers it), an edit or delete of a stored input, a hand edit of the page, or a data
    region the render would not write."""
    newest = next_at_after(read_lines(repo))
    at = OLD_AT_37 if (op in ROUND_37 and rnd == 1) else newest
    sl = "ab"[rnd % 2]
    row = True
    if op == "gate-pass":
        plan.gate(sl, PLAIN_37[(rnd * 3) % 10], "chk2", "pass", inputs=[fpath(0)], at=newest)
    elif op == "gate-fail":
        plan.gate(sl, PLAIN_37[(rnd * 3 + 1) % 10], "chk2", "fail", inputs=[fpath(0)], at=newest)
    elif op == "gate-old":
        plan.gate("a", "claim", "clm", "pass", inputs=[fpath(0)], at=OLD_AT_37)
    elif op == "artifact":
        plan.artifact(sl, "spec", fpath(0), stage="notes", at=newest)
    elif op == "artifact-old":
        plan.artifact(sl, "spec", fpath(0), stage="notes", at=OLD_AT_37)
    elif op == "link":
        plan.link("a", f"element:E-{rnd + 2}", f"gate:{ids['review']}", at=at)
    elif op == "item":
        plan.item("a", ids["review"], text=f"finding {rnd}", at=at)
    elif op == "item-close":
        plan.item_close(ids["item"], at=at)
    elif op == "signoff":
        plan.signoff("a", ["E-1", "E-1", "E-7"][rnd], "D-2", ["no", "yes", "yes"][rnd], at=at)
    else:
        row = False
    if row:
        rig.append_line(repo, plan.lines[-1])
    elif op == "edit-input":
        (repo / fpath(1)).write_text("edited input\n", encoding="utf-8")
    elif op == "delete-input":
        (repo / fpath(1)).unlink()
    elif op == "edit-other":
        (repo / "docs" / "unrelated.md").write_text("edited unrelated\n", encoding="utf-8")
    elif op in ("title", "outside"):
        hand_edit_37(repo, op, 7)
    elif op == "pretty":
        blk = read_block((repo / P).read_bytes())
        text = json.dumps(blk, indent=[2, 1, 4][rnd], sort_keys=True, ensure_ascii=True)
        text = text.replace("<", "\\u003c").replace(">", "\\u003e").replace("&", "\\u0026")
        put_region_37(repo, W(text.encode("ascii")))
    elif op == "junk":
        put_region_37(repo, JUNK_37[rnd])
    else:
        assert op in ("written", "slug-narrow", "slug-widen"), op


def check_state_37(rig, repo, name, slugs, fault=None, page_arg=P, argv=None, twin=True):
    """One --check run on a repo state, with its evidence. Before the first snapshot: the working folder of the
    run, and (for a repo state) an identical copy of the repo made with the page as it stands. After the second
    snapshot: the write run on that copy, the oracle (T5: never the page --check reads)."""
    cwd = rig.fresh()
    argv = argv if argv is not None else argv_37(repo, "--check", slugs, page_arg)
    copy = rig.clone(repo) if twin else None
    copy_cwd = rig.fresh() if twin else None
    copy_before = (copy / P).read_bytes() if twin else None
    before, state_before = snapshot(rig.T), page_state(repo)
    res = run_timed_37(rig, argv, cwd)
    after, state_after = snapshot(rig.T), page_state(repo)
    oracle = None
    if twin:
        w = rig.run(argv_37(copy, None, slugs, page_arg), cwd=copy_cwd)
        try:
            changed = written(w)["changed"] if w.code == 0 else None
        except (AssertionError, ValueError, TypeError):
            changed = None
        oracle = {"code": w.code, "changed": changed, "same_bytes": (copy / P).read_bytes() == copy_before}
    return {"name": name, "fault": fault, "page_arg": page_arg, "slugs": list(slugs),
            "check": {"code": res.code, "out": text_of(res.out), "err": text_of(res.err)},
            "oracle": oracle, "delta": sorted(delta(before, after)),
            "page": {"before": state_before, "after": state_after}}


def walk_state_37(i, wrapper=None):
    """State number i of the walk: its own temp root, a ledger and tree built from the seed, a page written once
    (not for the fresh starter and the blank page), the change of its op, then one --check run and the oracle."""
    op, rnd = OPS_37[i % len(OPS_37)], i // len(OPS_37)
    rng = random.Random(9100 + i)
    rig = Rig(wrapper=wrapper)
    try:
        plan, ids = plan_37(i)
        view = rng.choice([(), ("a", "b"), ("a",)])
        view_w, view_c = {"slug-narrow": (("a", "b"), ("a",)), "slug-widen": (("a",), ())}.get(op, (view, view))
        repo = rig.prepare(plan, rig.R, page=rig.starter() if op == "fresh" else P0, use_cli=(i % 3 == 0))
        good_ledger(rig, repo)
        if op not in ("fresh", "blank"):
            res = rig.dash(repo, None, view_w)
            assert res.code == 0, f"the setup write exited {res.code}: {res.err[:200]!r}"
            extras = [] if op in ("title", "outside") else rng.sample(["title", "outside"], rng.randint(0, 2))
            for n, kind in enumerate(extras):
                hand_edit_37(repo, kind, n)
            apply_op_37(rig, plan, ids, repo, op, rnd)
        return check_state_37(rig, repo, f"s{i:02d}-{op}-{rnd}", view_c)
    finally:
        rig.close()


def walk_37(indices, wrapper=None):
    with concurrent.futures.ThreadPoolExecutor(max_workers=8) as pool:
        return list(pool.map(lambda i: walk_state_37(i, wrapper), list(indices)))


# -- the exit 2 cases ------------------------------------------------------------------------------------------------
MARKER_PAGES_37 = {
    "no-marker": b"<!doctype html>\n<title>acme</title>\n<p>no markers here</p>\n",
    "two-begins": P0.replace(BEGIN, BEGIN + b"\n" + BEGIN, 1),
    "two-ends": P0.replace(END, END + b"\n" + END, 1),
    "end-first": b"<!doctype html>\n" + END + b"\n<p>between</p>\n" + BEGIN + b"\n<p>after</p>\n",
    "no-end": P0.replace(END, b"<!-- the end marker left out -->", 1),
    "no-begin": P0.replace(BEGIN, b"<!-- the begin marker left out -->", 1),
}
REPLAY_KEYS_37 = ["not-json", "status-maybe", "verdict-maybe", "empty-at", "no-newline"]
USAGE_KEYS_37 = ["unknown-flag", "flag-prefix", "slug-with-space", "slug-with-slash", "slug-trailing-newline",
                 "repeated-mode", "two-modes", "bare-argument", "flag-without-value", "repeated-page",
                 "repo-is-a-file", "page-in-truth", "page-above-repo", "page-link-out", "page-is-a-folder",
                 "repo-flag-missing", "page-flag-missing"]


def fault_names_37():
    return (["missing:page", "fifo:page", "dangling:link", "unreadable:mode-000"]
            + [f"markers:{k}" for k in MARKER_PAGES_37] + [f"replay:{k}" for k in REPLAY_KEYS_37]
            + [f"usage:{k}" for k in USAGE_KEYS_37])


def replay_fault_37(rig, repo, key):
    """Break the ledger of the repo in one way a replay refuses; FAILS when the break replays clean."""
    jsonl = pathlib.Path(repo) / ".truth" / "ledger.jsonl"
    lines = read_lines(repo)
    at = next_at_after(lines)
    gate = {"op": "gate", "id": max(r["id"] for r in lines if r["op"] == "gate") + 1, "slug": "a",
            "stage": "spec", "checker": "chk", "status": "pass", "input_hash": "0" * 64, "inputs": "[]",
            "report": None, "model": None, "at": at}
    sign = {"op": "signoff", "id": max(r["id"] for r in lines if r["op"] == "signoff") + 1, "slug": "a",
            "element_id": "E-1", "owner": "owner", "decision_id": "D-9", "verdict": "yes", "at": at}
    rec = {"status-maybe": {**gate, "status": "maybe"}, "verdict-maybe": {**sign, "verdict": "maybe"},
           "empty-at": {**gate, "at": ""}}.get(key)
    text = jsonl.read_text(encoding="utf-8")
    if key == "not-json":
        text += "this line is not json\n"
    elif key == "no-newline":
        text = text.rstrip("\n")
    else:
        text += json.dumps(rec, sort_keys=True) + "\n"
    jsonl.write_text(text, encoding="utf-8")
    broken = replay_oracle(rig, repo)["fault"] is not None or (rec is not None and field_fault(rec) is not None)
    assert broken, f"the test broke the ledger in a way that replays clean ({key})"


def usage_argv_37(rig, repo, key):
    """The argv of one usage refusal in --check, and the --page value it carries."""
    r = str(repo)
    base = ["--repo", r, "--page", P]
    if key == "page-link-out":  # a page that is a link to a file outside the repo
        outside = rig.fresh("outside") / "x.html"
        outside.write_bytes(P0)
        os.symlink(outside, repo / "docs" / "design" / "escape.html")
        return ["--repo", r, "--page", "docs/design/escape.html", "--check"], "docs/design/escape.html"
    table = {
        "unknown-flag": base + ["--check", "--bogus"],
        "flag-prefix": ["--rep", r, "--page", P, "--check"],
        "slug-with-space": base + ["--check", "--slug", "a b"],
        "slug-with-slash": base + ["--check", "--slug", "a/b"],
        "slug-trailing-newline": base + ["--check", "--slug", "a\n"],
        "repeated-mode": base + ["--check", "--check"],
        "two-modes": base + ["--check", "--lint"],
        "bare-argument": base + ["--check", "stray"],
        "flag-without-value": ["--repo", r, "--check", "--page"],
        "repeated-page": base + ["--check", "--page", P],
        "repo-is-a-file": ["--repo", os.path.join(r, ".truth", "ledger.jsonl"), "--page", P, "--check"],
        "page-in-truth": ["--repo", r, "--page", ".truth/p.html", "--check"],
        "page-above-repo": ["--repo", r, "--page", "../x.html", "--check"],
        "page-is-a-folder": ["--repo", r, "--page", "docs/design", "--check"],
        "repo-flag-missing": ["--page", P, "--check"],
        "page-flag-missing": ["--repo", r, "--check"],
    }
    argv = table[key]
    return argv, argv[argv.index("--page") + 1] if "--page" in argv[:-1] else P


def fault_case_37(name, wrapper=None):
    """One exit 2 case on a repo whose page was written once; only --check runs (no oracle: a FIFO cannot be
    copied, and a fault has no write result to compare)."""
    group, _, key = name.partition(":")
    rig = Rig(wrapper=wrapper)
    try:
        plan, _ids = plan_37(7)
        repo = rig.prepare(plan, rig.R, page=P0)
        good_ledger(rig, repo)
        res = rig.dash(repo, None, ())
        assert res.code == 0, f"the setup write exited {res.code}: {res.err[:200]!r}"
        page, argv, page_arg = repo / P, None, P
        if name == "missing:page":
            os.unlink(page)
        elif group == "fifo":
            os.unlink(page)
            os.mkfifo(page)
        elif group == "dangling":
            os.unlink(page)
            os.symlink("gone.html", page)
        elif group == "unreadable":
            os.chmod(page, 0)
            try:
                with open(page, "rb"):
                    pass
            except OSError:
                pass
            else:
                pytest.fail("cannot build the unreadable page: this process reads a mode 000 file (a superuser)")
        elif group == "markers":
            page.write_bytes(MARKER_PAGES_37[key])
        elif group == "replay":
            replay_fault_37(rig, repo, key)
        elif group == "usage":
            argv, page_arg = usage_argv_37(rig, repo, key)
        else:
            raise AssertionError(f"unknown case {name}")
        return check_state_37(rig, repo, name, (), fault=group, page_arg=page_arg, argv=argv, twin=False)
    finally:
        rig.close()


def faults_37(names=None, wrapper=None):
    with concurrent.futures.ThreadPoolExecutor(max_workers=8) as pool:
        return list(pool.map(lambda n: fault_case_37(n, wrapper), list(names or fault_names_37())))


# -- the scope of the walk, as data --------------------------------------------------------------------------------
def scope_37(walk_n=WALK_37, ops=OPS_37, cases=None):
    """T2: what the claim's scope asks of the walk, read from the tables the test builds (no script runs); the
    faults name what falls short: at least 60 states, every op at least twice, both answers fixed by construction
    often enough, and every exit 2 case the claim names."""
    cases = fault_names_37() if cases is None else cases
    bad = []
    if walk_n < 60:
        bad.append("states")
    seen = collections.Counter(ops[i % len(ops)] for i in range(walk_n))
    if set(seen) != set(OPS_37) or min(seen.values()) < 2:
        bad.append("ops")
    want = [expect_37(ops[i % len(ops)], i // len(ops)) for i in range(walk_n)]
    if want.count(0) < 12 or want.count(1) < 30:
        bad.append("answers")
    kinds = collections.Counter(c.split(":")[0] for c in cases)
    if not {"missing", "fifo", "dangling", "unreadable", "markers", "replay", "usage"} <= set(kinds):
        bad.append("faults")
    if kinds["markers"] < 4 or kinds["replay"] < 3 or kinds["usage"] < 10:
        bad.append("variants")
    return bad


def test_c_dash_37_scope_floors():
    """C-DASH-37 T2: the walk the test builds holds the scope of the claim (60 states or more over every op of
    a new row, an input edit, a hand edit outside the region, a pretty-printed or junk region, with and without
    --slug, and both answers fixed by construction), the exit 2 cases name every fault the claim lists, and the
    scope check says no to a walk or a case list that falls short. GREEN-TODAY: it reads the tables the test
    builds, and no script runs."""
    assert scope_37() == [], scope_37()
    assert "states" in scope_37(walk_n=42)
    assert "ops" in scope_37(ops=[o for o in OPS_37 if o != "pretty"])
    assert "answers" in scope_37(ops=["written", "title", "outside"] * 7)
    assert "faults" in scope_37(cases=[c for c in fault_names_37() if not c.startswith("fifo")])
    assert "variants" in scope_37(cases=[c for c in fault_names_37() if not c.startswith("usage:")] + ["usage:x"])


def test_c_dash_37_judge_says_yes():
    """C-DASH-37 verdict function, good input: a state that exits 0 for an unchanged page and one that exits 1
    for a changed page, a page fault that exits 2 with empty stdout and one stderr line, all with nothing moved,
    get no fault; and each part of a record that goes wrong gets its own fault (the inode alone, the mtime alone,
    one moved path, a wrong exit, a hang, a stdout that lies, a fault that exits 1). GREEN-TODAY: a pure
    function over records, no script runs."""
    for code in (0, 1):
        assert judge_37(walk_rec_37(code)) == []
    assert judge_37(fault_rec_37("missing")) == []
    rec = walk_rec_37(0)
    rec["page"]["after"]["ino"] += 1
    assert judge_37(rec) == ["page"]
    rec = walk_rec_37(0)
    rec["page"]["after"]["mtime"] += 1
    assert judge_37(rec) == ["page"]
    rec = walk_rec_37(0)
    rec["delta"] = ["acme/docs/design/.build-dashboard.html.tmp"]
    assert judge_37(rec) == ["snapshot"]
    rec = walk_rec_37(0)
    rec["oracle"] = {"code": 0, "changed": True, "same_bytes": False}
    assert judge_37(rec) == ["exit"]
    rec = walk_rec_37(1)
    rec["check"]["out"] = rec["check"]["out"].replace("true", "false")
    assert judge_37(rec) == ["stdout"]
    rec = walk_rec_37(0)
    rec["oracle"]["changed"] = False
    rec["oracle"]["same_bytes"] = False
    assert judge_37(rec) == ["oracle"]
    rec = fault_rec_37("fifo")
    rec["check"] = {"code": "timeout", "out": "", "err": ""}
    assert judge_37(rec) == ["timeout"]
    rec = fault_rec_37("missing")
    rec["check"]["code"] = 1
    assert judge_37(rec) == ["fault"]
    rec = fault_rec_37("missing")
    rec["check"]["err"] = "line one\nline two\n"
    assert judge_37(rec) == ["fault"]


# -- the live tests ----------------------------------------------------------------------------------------------------
def test_c_dash_37_walk():
    """C-DASH-37 seeded walk of 63 repo states (fresh starter copies; pages after a write; after a new row of
    each op; after input edits; after hand edits outside the data region; pretty-printed and junk regions; with
    and without --slug): on each, --check exits 0 exactly when write mode on an identical copy prints changed
    false and 1 exactly when it prints changed true, prints the JSON line of R-DASH-01, and changes nothing (the
    snapshot of T is unchanged, and the page keeps its bytes, inode and st_mtime_ns); the answers fixed by
    construction hold too (a written page 0, a title edit 0, a pretty-printed region 1)."""
    recs = walk_37(range(WALK_37))
    assert len(recs) == WALK_37 >= 60
    bad = [(r["name"], judge_37(r)) for r in recs if judge_37(r)]
    assert not bad, f"{len(bad)} states judged bad, first {bad[:3]}"
    off = []
    for i, r in enumerate(recs):
        want = expect_37(OPS_37[i % len(OPS_37)], i // len(OPS_37))
        if want is not None and r["check"]["code"] != want:
            off.append((r["name"], want, r["check"]["code"]))
    assert not off, f"{len(off)} states answered other than the construction fixes, first {off[:3]}"
    codes = collections.Counter(r["check"]["code"] for r in recs)
    assert codes[0] >= 12 and codes[1] >= 30, f"floor: both answers need states, got {dict(codes)}"


def test_c_dash_37_fault_cases():
    """C-DASH-37 exit 2: the page is missing, a FIFO (the run still ends inside the 60 s limit),
    a link to no file, unreadable (mode 000), holds no single marker pair (six variants), the ledger has a replay
    fault (five variants), or the argv is a usage refusal (seventeen variants): each time --check exits 2 with
    empty stdout and one stderr line, and the snapshot of T and the page are unchanged."""
    recs = faults_37()
    assert [r["name"] for r in recs] == fault_names_37()
    bad = [(r["name"], judge_37(r)) for r in recs if judge_37(r)]
    assert not bad, f"{len(bad)} cases judged bad, first {bad[:3]}"


def test_c_dash_37_named_cases(mkrig):
    """C-DASH-37 the named scenarios, asserted straight with no oracle: after a write --check exits 0 with
    changed false; a hand edit of the <title> after a write leaves it at 0; a region holding the current block
    pretty-printed exits 1 (and 0 after a re-render); on a page written for the slugs a and b, --check --slug a
    exits 1 and --check with both slugs exits 0; a deleted page exits 2. Each run leaves the snapshot of T and
    the page as they were."""
    rig = mkrig()
    plan, _ids = plan_37(5)
    repo = rig.prepare(plan, rig.R, page=P0)
    good_ledger(rig, repo)

    def check(slugs=()):
        cwd = rig.fresh()
        before, state = snapshot(rig.T), page_state(repo)
        res = rig.dash(repo, "--check", slugs, cwd=cwd)
        assert not delta(before, snapshot(rig.T)), "--check changed something under T"
        assert page_state(repo) == state, "--check changed the page"
        return res

    res = rig.dash(repo, None, ("a", "b"))
    assert res.code == 0 and written(res) == {"ok": True, "out": P, "changed": True}
    for slugs in (("a", "b"), ("b", "a")):
        res = check(slugs)
        assert res.code == 0 and written(res) == {"ok": True, "out": P, "changed": False}, res
    hand_edit_37(repo, "title")
    assert check(("a", "b")).code == 0, "a hand edit of the title left the page equal in the region"
    res = check(("a",))
    assert res.code == 1 and written(res) == {"ok": False, "out": P, "changed": True}, "a page written for a and b"
    pretty = json.dumps(read_block((repo / P).read_bytes()), indent=2, sort_keys=True, ensure_ascii=True)
    put_region_37(repo, W(pretty.replace("<", "\\u003c").replace(">", "\\u003e").replace("&", "\\u0026").encode()))
    res = check(("a", "b"))
    assert res.code == 1 and written(res) == {"ok": False, "out": P, "changed": True}, "a pretty-printed region"
    assert rig.dash(repo, None, ("a", "b")).code == 0
    assert check(("a", "b")).code == 0, "after a re-render"
    os.unlink(repo / P)
    assert exits_two(check(("a", "b"))), "a deleted page"


# -- B_f: stored run pairs ----------------------------------------------------------------------------------------------
@pytest.mark.parametrize("letter", list("abcdefghi"))
def test_c_dash_37_b_f(letter):
    """C-DASH-37 B_f: every stored known-bad run pair (the --check run and its write oracle) fails the verdict
    function with the recorded fault, and its repaired twin passes: an exit 0 while the oracle printed changed
    true, an exit 1 for a title edit alone, a FIFO page recorded as a timeout, a deleted page recorded as exit
    1, a page whose mtime moved with equal bytes, a replay fault recorded as exit 1 with `page differs`, two
    begin markers recorded as exit 1, a temp file left in the page's folder, a pretty-printed region recorded
    as exit 0. GREEN-TODAY: the stored records are the input, so no script runs and the judge must say no."""
    case = load_fixture("C-DASH-37")[letter]
    bad, good = case["record"], case["repaired"]
    assert set(bad) == REC_KEYS_37 == set(good), "a stored record holds exactly the record keys"
    assert judge_37(good) == [], f"{case['name']}: the repaired twin must pass, judge said {judge_37(good)}"
    got = judge_37(bad)
    assert got, f"the judge accepted known-bad case {case['name']}"
    assert set(case["faults"]) <= set(got), f"{case['name']}: wanted {case['faults']}, judge said {got}"


# -- B_o: seeded mutants --------------------------------------------------------------------------------------------------
MUT_37 = {
    "1": ("i", "--check compares the parsed blocks, not the bytes", r'''
p = real(argv)
if "--check" in argv and p.returncode == 1:
    try:
        same = block_of(open(page_path(argv), "rb").read()) == block_of(shadow_page(argv))
    except Exception:
        same = False
    if same:
        sys.stdout.write(json.dumps({"ok": True, "out": val(argv, "--page"), "changed": False}) + "\n")
        sys.exit(0)
finish(p)
'''),
    "2": ("-", "--check writes the page as write mode does", r'''
p = real(argv)
if "--check" in argv:
    real([a for a in argv if a != "--check"])
finish(p)
'''),
}
MUT_37_FAULT = {"1": "exit", "2": "snapshot"}


@pytest.mark.parametrize("mut", sorted(MUT_37))
def test_c_dash_37_b_o(mut):
    """C-DASH-37 B_o: a live mutant that compares the parsed blocks instead of the bytes (a pretty-printed region
    then exits 0), and one whose --check writes the page as write mode does (the snapshot shows the page
    replaced), turn the walk red through the real CLI: 21 states, one for each op."""
    _letter, _why, main = MUT_37[mut]
    recs = walk_37(range(len(OPS_37)), wrapped(main))
    faults = set().union(*(judge_37(r) for r in recs))
    assert MUT_37_FAULT[mut] in faults, f"the check let a seeded mutant through: {sorted(faults)}"


# ============================================================================================================
# C-DASH-38: --check names the first difference in the spec's order, on exactly one stderr line
# ============================================================================================================
REC_KEYS_38 = {"name", "old", "new", "check", "oracle"}
FORMS_38 = ("slug list changed", "text only", "time only", "page differs")
WORST_38 = ("red", "amber", "green", "grey")
# Old regions the reader rejects, besides the starter's own: text with no wrapper, non-JSON text inside the
# wrapper, and a region with no script element at all (the three the claim names after the starter).
JUNK_38 = [W(b"not json at all"), W(b"{broken"), b"\n<p>no data here</p>\n"]


def color_diffs_38(old, new):
    """Every (slug, phase, old color, new color) over the slugs both blocks name: slug code point order first,
    then the table order of the 16 phases (R-DASH-11 rule 1; the orders of R-DASH-03)."""
    olds = {s["slug"]: s["phases"] for s in old["slugs"]}
    news = {s["slug"]: s["phases"] for s in new["slugs"]}
    return [(sl, ph, olds[sl][ph]["color"], news[sl][ph]["color"])
            for sl in sorted(set(olds) & set(news)) for ph in PHASES
            if olds[sl][ph]["color"] != news[sl][ph]["color"]]


def line_38(old, new):
    """The one line R-DASH-11 asks for, from the old block (None when read_block rejects the old region) and the
    new block: rule 1 the first colour difference, 2 the slug lists, 3 a chip text, 4 ledger_time alone, 5 the
    rest. Quoted from the spec and the claim, never read from the script (T15); the blocks come from the test's
    own read_block (T10)."""
    if old is None:
        return "page differs"
    diffs = color_diffs_38(old, new)
    if diffs:
        sl, ph, was, now = diffs[0]
        return f"{sl} {ph}: {was} -> {now}"
    if [s["slug"] for s in old["slugs"]] != [s["slug"] for s in new["slugs"]]:
        return "slug list changed"
    olds = {s["slug"]: s["phases"] for s in old["slugs"]}
    news = {s["slug"]: s["phases"] for s in new["slugs"]}
    if any(olds[sl][ph]["text"] != news[sl][ph]["text"] for sl in news for ph in PHASES):
        return "text only"
    if old["ledger_time"] != new["ledger_time"] and {**old, "ledger_time": 0} == {**new, "ledger_time": 0}:
        return "time only"
    return "page differs"


def shape_ok_38(blk):
    """The parts of a block the line function reads: a slugs list whose entries hold the 16 phases with a color
    and a text each, and a ledger_time (whether the block is right belongs to C-DASH-35)."""
    try:
        return (isinstance(blk["slugs"], list) and "ledger_time" in blk
                and all(set(s["phases"]) == set(PHASES)
                        and all({"color", "text"} <= set(c) for c in s["phases"].values()) for s in blk["slugs"]))
    except (KeyError, TypeError, AttributeError):
        return False


def judge_38(rec):
    """The verdict of C-DASH-38 over one record {name, old, new, check, oracle}; the sorted names of what is wrong.
    timeout: the run hung. oracle: the evidence cannot decide (no new block of the shape, an old block of the wrong
    shape, a write run that did not exit 0, printed no boolean, or printed a `changed` that disagrees with the
    bytes of its page). exit: --check exits other than 1 for a changed page or 0 for an unchanged one. lines: on
    exit 1 stderr is not one stderr line (0.1), on exit 0 it is not empty. line: on exit 1 the whole of stderr,
    less one trailing newline, is not the line of the first rule that applies (T3 loose: never a substring)."""
    faults = set()
    chk, orc = rec["check"], rec["oracle"]
    code, err = chk["code"], data_of(chk["err"])
    old, new = rec["old"], rec["new"]
    usable = (new is not None and shape_ok_38(new) and (old is None or shape_ok_38(old))
              and orc["code"] == 0 and type(orc["changed"]) is bool and orc["changed"] != orc["same_bytes"])
    if code == "timeout":
        faults.add("timeout")
    if not usable:
        faults.add("oracle")
    elif code != "timeout" and code != (1 if orc["changed"] else 0):
        faults.add("exit")
    if code == 1:
        if not one_line_ok(err):
            faults.add("lines")
        if usable and orc["changed"] and err.decode("utf-8", "replace").removesuffix("\n") != line_38(old, new):
            faults.add("line")
    elif code == 0 and err:
        faults.add("lines")
    return sorted(faults)


def block_38(slugs, chips=None, time="2026-11-10T09:00:01", other_rows=(), elements=None):
    """A block of the shape C-DASH-35 fixes, built by hand for the line function: every chip grey except the
    (slug, phase) entries of `chips`, whose value is (color, text); rings and combined follow the worst chip
    colour (a stand-in: no claim of this lane reads them from here, they only make blocks that differ in chips
    differ elsewhere too). It says nothing about what the script renders."""
    chips = chips or {}

    def chip(sl, ph):
        if (sl, ph) in chips:
            color, text = chips[(sl, ph)]
            return {"color": color, "reason": text[len("stale: "):] if color == "amber" else None,
                    "state": STATE[color], "text": text}
        return {"color": "grey", "reason": None, "state": "not run",
                "text": "skipped or not run" if ph == "dashboard-match" else "not run"}

    def worst(colors):
        return next((c for c in WORST_38 if c in colors), "grey")

    rows = []
    for sl in slugs:
        ph = {p: chip(sl, p) for p in PHASES}
        rows.append({"phases": ph, "rings": {k: worst([ph[p]["color"] for p in PHASES if RING_OF[p] == k])
                                             for k in "0123"}, "slug": sl})
    comb = {p: worst([r["phases"][p]["color"] for r in rows]) for p in PHASES}
    rings = {k: worst([comb[p] for p in PHASES if RING_OF[p] == k]) for k in "0123"}
    return {"combined": {"elements": dict(elements or {}), "phases": comb, "rings": rings},
            "ledger_time": time, "other_rows": list(other_rows), "phases": list(PHASES), "schema": SCHEMA,
            "slugs": rows}


# -- one --check run with its evidence ------------------------------------------------------------------------------
def check_pair_38(rig, repo, name, slugs):
    """One --check run on a repo whose page was changed from what it holds, with its evidence: the old block
    parsed from the page before the run (E3), the stderr bytes (E2), and the new block parsed from the page of an
    identical copy that write mode rendered, run after --check ended (T5: never the page --check reads)."""
    cwd = rig.fresh()
    argv = argv_37(repo, "--check", slugs)
    copy, copy_cwd = rig.clone(repo), rig.fresh()
    old_page = (repo / P).read_bytes()
    assert (copy / P).read_bytes() == old_page, "the copy must start as the page stands"
    res = run_timed_37(rig, argv, cwd)
    w = rig.run(argv_37(copy, None, slugs), cwd=copy_cwd)
    try:
        changed = written(w)["changed"] if w.code == 0 else None
    except (AssertionError, ValueError, TypeError):
        changed = None
    new_page = (copy / P).read_bytes()
    old = try_read_block(old_page)
    assert old is None or set(old) == TOP_KEYS, "the old region holds something this claim does not cover"
    return {"name": name, "old": old, "new": try_read_block(new_page),
            "check": {"code": res.code, "err": text_of(res.err)},
            "oracle": {"code": w.code, "changed": changed, "same_bytes": new_page == old_page}}


# -- the named scenarios of the claim's scope ------------------------------------------------------------------------
# name -> (the line the claim names, None for exit 0 with no line; the exact colour differences of the slugs both
# blocks name, None when the old region is no block). The first difference is the line of rule 1.
SCN_38 = collections.OrderedDict([
    ("review-red", ("s1 review: green -> red", [("s1", "review", "green", "red")])),
    ("two-amber", ("s0 review: green -> amber", [("s0", "review", "green", "amber"),
                                                 ("s1", "review", "green", "amber")])),
    ("claim-build", ("s1 claim: green -> amber", [("s1", "claim", "green", "amber"),
                                                  ("s1", "build", "green", "amber")])),
    ("case-order", ("B review: green -> amber", [("B", "review", "green", "amber"),
                                                 ("a", "review", "green", "amber")])),
    ("slug-narrow", ("slug list changed", [])),
    ("time-only", ("time only", [])),
    ("text-only", ("text only", [])),
    ("text-and-row", ("text only", [])),
    ("no-line", (None, [])),
    ("staging-x", ("page differs", [])),
    ("element-move", ("page differs", [])),
    ("starter", ("page differs", None)),
    ("pretty", ("page differs", [])),
    ("junk-json", ("page differs", None)),
    ("no-script", ("page differs", None)),
    ("narrow-hidden", ("slug list changed", [])),
    ("narrow-visible", ("a review: green -> amber", [("a", "review", "green", "amber")])),
])
SCOPE_NAMES_38 = ["review-red", "two-amber", "claim-build", "case-order", "slug-narrow", "time-only", "text-only",
                  "text-and-row", "no-line", "staging-x", "element-move", "starter", "pretty"]
OLD_REGIONS_38 = ["starter", "junk-json", "no-script", "pretty"]
SCOPE_LINES_38 = {"s1 review: green -> red", "s0 review: green -> amber", "s1 claim: green -> amber",
                  "B review: green -> amber", "slug list changed", "time only", "text only", "page differs", None}


def chip_38(blk, slug, phase):
    for s in blk["slugs"]:
        if s["slug"] == slug:
            return s["phases"][phase]
    return None


def only_time_38(old, new):
    return old["ledger_time"] != new["ledger_time"] and {**old, "ledger_time": 0} == {**new, "ledger_time": 0}


def text_shift_38(old, new, same_time):
    """The review chip of s1 read `input changed b.md` and reads `input changed a.md` now."""
    return (chip_38(old, "s1", "review")["text"], chip_38(new, "s1", "review")["text"],
            old["ledger_time"] == new["ledger_time"]) == ("stale: input changed b.md", "stale: input changed a.md",
                                                          same_time)


def slugs_of_38(blk):
    return [s["slug"] for s in blk["slugs"]]


# What each scenario means besides its colour differences, read from the blocks the test parsed.
PREMISE_38 = {
    "slug-narrow": lambda o, n: slugs_of_38(o) == ["a", "b"] and slugs_of_38(n) == ["a"],
    "time-only": only_time_38,
    "text-only": lambda o, n: text_shift_38(o, n, True),
    "text-and-row": lambda o, n: text_shift_38(o, n, False),
    "no-line": lambda o, n: o == n and chip_38(o, "s1", "review")["text"] == "stale: input changed a.md",
    "staging-x": lambda o, n: o["other_rows"] == [] and n["other_rows"] == ["staging-x"],
    "element-move": lambda o, n: (chip_38(o, "s1", "design-signoff")["color"] == "red"
                                  == chip_38(n, "s1", "design-signoff")["color"]
                                  and o["combined"]["elements"] != n["combined"]["elements"]),
    "pretty": lambda o, n: o == n,
    "narrow-hidden": lambda o, n: slugs_of_38(o) == ["a", "b"] and slugs_of_38(n) == ["a"],
    "narrow-visible": lambda o, n: slugs_of_38(o) == ["a", "b"] and slugs_of_38(n) == ["a"],
}


def files_38(p):
    p.file("a.md", "a one\n")
    p.file("b.md", "b one\n")


def reviews_38(slugs, stage="review"):
    """Every slug: one artifact row and one passing row of the stage, which stores a.md."""
    p = Plan()
    files_38(p)
    for sl in slugs:
        p.artifact(sl, "spec", "a.md")
        p.gate(sl, stage, "chk", inputs=["a.md"])
    return p


def plan_named_38(name):
    """The plan, the --slug values of the write and of the check, for one named scenario."""
    view_w = view_c = ()
    if name in ("review-red", "two-amber", "time-only", "staging-x", "starter", "pretty", "junk-json", "no-script"):
        p = reviews_38(["s0", "s1"])
    elif name == "case-order":
        p = reviews_38(["B", "a"])
    elif name == "claim-build":
        p = Plan()
        files_38(p)
        p.artifact("s0", "spec", "a.md")
        p.artifact("s1", "spec", "a.md")
        p.gate("s1", "claim", "clm", inputs=["a.md"])
        p.gate("s1", "build", "bld", inputs=["a.md"])
    elif name == "slug-narrow":
        p = Plan()
        files_38(p)
        for sl, stage in (("a", "review"), ("b", "claim")):
            p.artifact(sl, "spec", "a.md")
            p.gate(sl, stage, "chk", inputs=["a.md"])
        view_w, view_c = ("a", "b"), ("a",)
    elif name in ("text-only", "text-and-row", "no-line"):
        # the review chip of s1 stores a.md and b.md; one of them was edited before the first write
        p = Plan()
        files_38(p)
        p.artifact("s1", "spec", "a.md")
        p.gate("s1", "review", "rev", inputs=["a.md", "b.md"])
        edited = "a.md" if name == "no-line" else "b.md"
        p.edit(edited, f"{edited[0]} two\n")
    elif name == "element-move":
        p = Plan()
        files_38(p)
        p.artifact("s1", "spec", "a.md")
        gid = p.gate("s1", "claim", "clm", inputs=["a.md"])
        p.link("s1", "element:Q-ELEM-1", f"gate:{gid}")
        p.link("s1", "element:Q-ELEM-2", f"gate:{gid}")
        p.signoff("s1", "Q-ELEM-1", "D-1", "no")
    elif name == "narrow-hidden":
        p = Plan()
        files_38(p)
        for sl, stage, f in (("a", "claim", "b.md"), ("b", "review", "a.md")):
            p.artifact(sl, "spec", f)
            p.gate(sl, stage, "chk", inputs=[f])
        view_w, view_c = ("a", "b"), ("a",)
    elif name == "narrow-visible":
        p = reviews_38(["a", "b"])
        view_w, view_c = ("a", "b"), ("a",)
    else:
        raise AssertionError(f"unknown scenario {name}")
    return p, view_w, view_c


def change_named_38(rig, plan, repo, name):
    """The change that gives the scenario its name, made on a repo that was written once: a new row stamped one
    second after the newest line (a hand line numbered as the plan numbers it), an edit of a stored input, or
    another data region."""
    newest = next_at_after(read_lines(repo))

    def edit(path, text):
        plan.edit(path, text)
        (repo / path).write_text(text, encoding="utf-8")

    def add_artifact():
        plan.artifact("s1", "spec", "a.md", at=newest)
        rig.append_line(repo, plan.lines[-1])

    if name == "review-red":
        rig.append_line(repo, failing_row(repo, "s1", "review"))
    elif name == "staging-x":
        rig.append_line(repo, failing_row(repo, "s1", "staging-x"))
    elif name in ("two-amber", "claim-build", "case-order", "narrow-hidden", "narrow-visible", "text-only"):
        edit("a.md", "a two\n")
    elif name == "no-line":
        edit("b.md", "b two\n")
    elif name == "text-and-row":
        edit("a.md", "a two\n")
        add_artifact()
    elif name == "time-only":
        add_artifact()
    elif name == "element-move":
        plan.signoff("s1", "Q-ELEM-2", "D-2", "yes", at=newest)
        rig.append_line(repo, plan.lines[-1])
    elif name == "pretty":
        text = json.dumps(read_block((repo / P).read_bytes()), indent=2, sort_keys=True, ensure_ascii=True)
        text = text.replace("<", "\\u003c").replace(">", "\\u003e").replace("&", "\\u0026")
        put_region_37(repo, W(text.encode("ascii")))
    elif name == "junk-json":
        put_region_37(repo, JUNK_38[1])
    elif name == "no-script":
        put_region_37(repo, JUNK_38[2])
    else:
        assert name in ("slug-narrow", "starter"), name


def scenario_38(rig, name):
    """One named scenario on rig.R: the ledger and the tree, one write (the starter copy gets none), then the
    change. Returns the repo and the --slug values of the check."""
    plan, view_w, view_c = plan_named_38(name)
    repo = rig.prepare(plan, rig.R, page=rig.starter() if name == "starter" else P0)
    good_ledger(rig, repo)
    if name != "starter":
        res = rig.dash(repo, None, view_w)
        assert res.code == 0, f"the setup write exited {res.code}: {res.err[:200]!r}"
        change_named_38(rig, plan, repo, name)
    return repo, view_c


def named_state_38(name, wrapper=None):
    rig = Rig(wrapper=wrapper)
    try:
        repo, view_c = scenario_38(rig, name)
        return check_pair_38(rig, repo, name, view_c)
    finally:
        rig.close()


def named_38(names=None, wrapper=None):
    with concurrent.futures.ThreadPoolExecutor(max_workers=8) as pool:
        return list(pool.map(lambda n: named_state_38(n, wrapper), list(names or SCN_38)))


def named_faults_38(rec):
    """judge_38 plus the two checks of a named scenario: its premise holds (the old region, the colour
    differences of the slugs both blocks name, and the stated detail, all read from the blocks the test parsed),
    and the line computed from those blocks is the line the claim names (None: exit 0 and no line)."""
    line, diffs = SCN_38[rec["name"]]
    faults = set(judge_38(rec))
    if "oracle" in faults:
        return sorted(faults)
    old, new = rec["old"], rec["new"]
    if diffs is None:
        premise = old is None
    else:
        premise = old is not None and color_diffs_38(old, new) == diffs
        premise = premise and PREMISE_38.get(rec["name"], lambda o, n: True)(old, new)
    if not premise:
        faults.add("premise")
    if (line_38(old, new) if rec["oracle"]["changed"] else None) != line:
        faults.add("named")
    return sorted(faults)


# -- the seeded walk -------------------------------------------------------------------------------------------------
OPS_38 = ["fail-new", "pass-new", "edit-one", "edit-two", "text-shift", "artifact", "other-stage", "signoff", "item",
          "narrow", "widen", "narrow-edit", "title", "none", "pretty", "junk", "starter"]
WALK_38 = 51
SLUGS_38 = ["B", "a", "s0", "s1", "Z9", "m_2"]
# The line fixed by construction for an op, whatever the render holds (None: exit 0 and no line). A new artifact
# row moves ledger_time alone; a row of an other-row stage moves other_rows and ledger_time; the slug lists differ
# when the view narrows or widens; an edit of a file only the first slug's review chip stores moves that chip's
# text and nothing else (rule 3 beats rule 4 when a new artifact row comes with it).
FIXED_38 = {"artifact": "time only", "other-stage": "page differs", "narrow": "slug list changed",
            "widen": "slug list changed", "text-shift": "text only", "title": None, "none": None,
            "pretty": "page differs", "junk": "page differs", "starter": "page differs"}


def plan_38(i):
    """Base ledger number i of the walk: two or three slugs whose names sort differently by code point and by
    case, each with an artifact row and three to six gate rows of plain phases that store one or two of four files;
    the first slug also holds a review row that stores f4 and f5 (f5 edited before the first write, so its chip
    reads `input changed` that file and the next edit of f4 moves the text), a claim row, one element link and one
    sign-off. No dashboard-match, spec-inspection, dashboard-lint or infra row, so no age and no config enters."""
    rng = random.Random(3800 + i)
    names = sorted(rng.sample(SLUGS_38, rng.choice([2, 3])))
    p = Plan(base="2099-06-01T00:00:00")
    for k in range(6):
        p.file(fpath(k), f"text {k}\n")
    p.file("docs/unrelated.md", "unrelated\n")
    for sl in names:
        p.artifact(sl, "spec", fpath(0), stage=rng.choice([None, "notes"]), cli=(sl == names[0]))
        for n in range(rng.randint(3, 6)):
            ins = sorted(rng.sample([fpath(k) for k in range(4)], rng.randint(1, 2)))
            p.gate(sl, rng.choice(PLAIN_37), "chk", rng.choice(["pass"] * 5 + ["fail"]), inputs=ins,
                   cli=(sl == names[0] and n == 0))
    first = names[0]
    p.gate(first, "review", "rev", inputs=[fpath(4), fpath(5)])
    p.edit(fpath(5), "edited before the first write\n")
    gid = p.gate(first, "claim", "clm", inputs=[fpath(0)])
    p.link(first, "element:E-1", f"gate:{gid}")
    p.signoff(first, "E-1", "D-1", rng.choice(["yes", "no"]))
    return p, names


def apply_op_38(rig, plan, repo, names, op, rnd):
    """The change that gives a state of the walk its name, made on a repo that was written once."""
    newest = next_at_after(read_lines(repo))
    sl = names[rnd % len(names)]
    ph = PLAIN_37[(rnd * 3 + len(names)) % 10]
    gid = next(r["id"] for r in plan.lines if r["op"] == "gate" and r["slug"] == sl)
    edits = {"edit-one": [[0], [2], [1]], "edit-two": [[0, 1], [2, 3], [1, 3]], "narrow-edit": [[0], [1], [2]],
             "text-shift": [[4], [4], [4]]}
    row = True
    if op == "fail-new":
        plan.gate(sl, ph, "chk2", "fail", inputs=[fpath(0)], at=newest)
    elif op == "pass-new":
        plan.gate(sl, ph, "chk2", "pass", inputs=[fpath(1)], at=newest)
    elif op == "artifact" or (op == "text-shift" and rnd == 1):
        plan.artifact(sl, "spec", fpath(0), stage="notes", at=newest)
    elif op == "other-stage":
        plan.gate(sl, "staging-x", "chk2", "fail", inputs=[fpath(0)], at=newest)
    elif op == "signoff":
        plan.signoff(names[0], "E-1", f"D-{rnd + 2}", ["no", "yes", "no"][rnd], at=newest)
    elif op == "item":
        plan.item(sl, gid, text=f"finding {rnd}", at=newest)
    else:
        row = False
    if row:
        rig.append_line(repo, plan.lines[-1])
    for k in edits.get(op, [[], [], []])[rnd]:
        (repo / fpath(k)).write_text(f"edited by {op} {rnd}\n", encoding="utf-8")
    if op == "title":
        hand_edit_37(repo, "title", 3)
    elif op == "pretty":
        text = json.dumps(read_block((repo / P).read_bytes()), indent=[2, 1, 4][rnd], sort_keys=True,
                          ensure_ascii=True)
        text = text.replace("<", "\\u003c").replace(">", "\\u003e").replace("&", "\\u0026")
        put_region_37(repo, W(text.encode("ascii")))
    elif op == "junk":
        put_region_37(repo, JUNK_38[rnd])
    else:
        assert op in set(OPS_38) - {"title", "pretty", "junk", "starter"}, op


def walk_state_38(i):
    """State number i of the walk: its own temp root, a ledger and tree built from the seed, a page written once
    (not for the starter copy), the change of its op, then one --check run and the write oracle on a copy."""
    op, rnd = OPS_38[i % len(OPS_38)], i // len(OPS_38)
    rig = Rig()
    try:
        plan, names = plan_38(i)
        view_w, view_c = (), ()
        if op in ("narrow", "narrow-edit"):
            view_c = (names[0],)
        elif op == "widen":
            view_w = (names[0],)
        repo = rig.prepare(plan, rig.R, page=rig.starter() if op == "starter" else P0, use_cli=(i % 3 == 0))
        good_ledger(rig, repo)
        if op != "starter":
            res = rig.dash(repo, None, view_w)
            assert res.code == 0, f"the setup write exited {res.code}: {res.err[:200]!r}"
            apply_op_38(rig, plan, repo, names, op, rnd)
        return check_pair_38(rig, repo, f"w{i:02d}-{op}-{rnd}", view_c)
    finally:
        rig.close()


def walk_38(indices):
    with concurrent.futures.ThreadPoolExecutor(max_workers=8) as pool:
        return list(pool.map(walk_state_38, list(indices)))


def kind_38(line):
    """The rule a line stands for: exit0 (no line), one of the four fixed forms, or colors (rule 1)."""
    if line is None:
        return "exit0"
    return line if line in FORMS_38 else "colors"


def scope_38(table=None, walk_n=WALK_38, ops=OPS_38):
    """T2: what the claim's scope asks of the tests, read from the tables they build (no script runs); the faults
    name what falls short: every case of the scope and the four old regions, every line the claim names, a walk of
    at least 48 states with every op at least twice, and every fixed form (and the exit 0) reached by construction."""
    table = SCN_38 if table is None else table
    bad = []
    if not set(SCOPE_NAMES_38) <= set(table):
        bad.append("scope")
    if not set(OLD_REGIONS_38) <= set(table):
        bad.append("regions")
    if not SCOPE_LINES_38 <= {v[0] for v in table.values()}:
        bad.append("lines")
    if walk_n < 48:
        bad.append("states")
    seen = collections.Counter(ops[i % len(ops)] for i in range(walk_n))
    if set(seen) != set(OPS_38) or min(seen.values()) < 2:
        bad.append("ops")
    forms = collections.Counter(FIXED_38.get(ops[i % len(ops)], "?") for i in range(walk_n))
    if any(forms[f] < 3 for f in FORMS_38) or forms[None] < 6:
        bad.append("forms")
    return bad


def test_c_dash_38_scope_floors():
    """C-DASH-38 T2: the scenarios the test builds hold the claim's scope (the review that fails, two slugs that
    both change, two phases that both change, B before a, the narrowed view, a new artifact row, a text change
    alone and with a new row, the edit under a chip that reads the same, a staging-x row, the element that moves,
    the starter copy, the pretty-printed region), the three other old regions, every line the claim names, and a
    walk of at least 48 states over every op with each fixed form reached by construction; and the scope check says
    no to a table or a walk that falls short. GREEN-TODAY: it reads the tables the test builds, no script runs."""
    assert scope_38() == [], scope_38()
    assert "scope" in scope_38({k: v for k, v in SCN_38.items() if k != "claim-build"})
    assert "regions" in scope_38({k: v for k, v in SCN_38.items() if k != "junk-json"})
    assert "lines" in scope_38({k: (("page differs", v[1]) if v[0] == "text only" else v)
                                for k, v in SCN_38.items()})
    assert "states" in scope_38(walk_n=30)
    assert "ops" in scope_38(ops=[o for o in OPS_38 if o != "text-shift"])
    assert "forms" in scope_38(ops=["none", "title", "pretty"] * 6)


def test_c_dash_38_line_function():
    """C-DASH-38 T15: the line function the tests judge by follows R-DASH-11 as the claim quotes it: the first
    colour difference in slug code point order and then table order (B before a, claim before build, only the
    slugs both blocks name), else `slug list changed`, else `text only`, else `time only` (ledger_time alone),
    else `page differs` (also for an old region the reader rejects, for equal blocks, for a moved other_rows or
    combined.elements). GREEN-TODAY: a pure function over blocks the test builds by hand, no script runs."""
    G, R_ = ("green", "passed"), ("red", "failed")
    A, B = ("amber", "stale: input changed a.md"), ("amber", "stale: input changed b.md")
    t1, t2 = "2026-11-10T09:00:01", "2026-11-10T09:00:02"
    both = {("s0", "review"): G, ("s1", "review"): G, ("s1", "claim"): G, ("s1", "build"): G}
    old = block_38(["s0", "s1"], both, t1)
    # rule 1: slug order first, then table order
    new = block_38(["s0", "s1"], {**both, ("s0", "review"): A, ("s1", "review"): A}, t2)
    assert line_38(old, new) == "s0 review: green -> amber"
    new = block_38(["s0", "s1"], {**both, ("s1", "claim"): A, ("s1", "build"): A}, t2)
    assert line_38(old, new) == "s1 claim: green -> amber"
    cased = {("B", "review"): G, ("a", "review"): G}
    new = block_38(["B", "a"], {("B", "review"): A, ("a", "review"): A}, t2)
    assert line_38(block_38(["B", "a"], cased, t1), new) == "B review: green -> amber"
    # colors, not state words, in the order old -> new
    new = block_38(["s0", "s1"], {**both, ("s1", "review"): R_}, t2)
    assert line_38(old, new) == "s1 review: green -> red"
    assert line_38(new, old) == "s1 review: red -> green"
    # rule 1 reads the slugs both blocks name and beats rule 2; rule 2 beats rule 3
    wide = block_38(["a", "b"], {("a", "review"): G, ("b", "review"): G}, t1)
    assert line_38(wide, block_38(["a"], {("a", "review"): A}, t2)) == "a review: green -> amber"
    assert line_38(wide, block_38(["a"], {("a", "review"): G}, t2)) == "slug list changed"
    assert line_38(wide, block_38(["a", "b"], {("a", "review"): G, ("b", "review"): G}, t2)) == "time only"
    hidden = block_38(["a"], {("a", "review"): G}, t2)
    assert line_38(block_38(["a", "b"], {("a", "review"): G, ("b", "review"): B}, t1), hidden) == "slug list changed"
    # rule 3 beats rule 4; rule 4 needs ledger_time alone
    s1 = {("s1", "review"): B}
    assert line_38(block_38(["s1"], s1, t1), block_38(["s1"], {("s1", "review"): A}, t1)) == "text only"
    assert line_38(block_38(["s1"], s1, t1), block_38(["s1"], {("s1", "review"): A}, t2)) == "text only"
    assert line_38(block_38(["s1"], s1, t1), block_38(["s1"], s1, t2)) == "time only"
    # rule 5
    assert line_38(block_38(["s1"], s1, t1), block_38(["s1"], s1, t2, other_rows=["staging-x"])) == "page differs"
    assert line_38(block_38(["s1"], s1, t1, elements={"E": "red"}),
                   block_38(["s1"], s1, t2, elements={"E": "green"})) == "page differs"
    assert line_38(block_38(["s1"], s1, t1), block_38(["s1"], s1, t1)) == "page differs"
    assert line_38(None, block_38(["s1"], s1, t1)) == "page differs"


def test_c_dash_38_judge_says_yes():
    """C-DASH-38 verdict function, good input: a changed page whose --check exits 1 with the one line of the first
    rule, and an unchanged page whose --check exits 0 with an empty stderr, get no fault (a missing trailing
    newline is fine); and each part of a record that goes wrong gets its own fault (a wrong line, two lines, no
    line, a line on exit 0, a wrong exit, a hang, evidence that cannot decide). GREEN-TODAY: a pure function over
    records, no script runs."""
    G, R_ = ("green", "passed"), ("red", "failed")
    old = block_38(["s0", "s1"], {("s0", "review"): G, ("s1", "review"): G}, "2026-11-10T09:00:01")
    new = block_38(["s0", "s1"], {("s0", "review"): G, ("s1", "review"): R_}, "2026-11-10T09:00:02")

    def rec(err, code=1, changed=True, o=old, n=new):
        return {"name": "x", "old": o, "new": n, "check": {"code": code, "err": err},
                "oracle": {"code": 0, "changed": changed, "same_bytes": not changed}}

    assert judge_38(rec("s1 review: green -> red\n")) == []
    assert judge_38(rec("s1 review: green -> red")) == []
    assert judge_38(rec("", 0, False, old, old)) == []
    assert judge_38(rec("text only\n", 0, False, old, old)) == ["lines"]
    assert judge_38(rec("\n", 0, False, old, old)) == ["lines"]
    assert judge_38(rec("page differs\n", 1, True, None, new)) == []
    assert judge_38(rec("slug list changed\n", 1, True, None, new)) == ["line"]
    assert judge_38(rec("s1 review: passed -> failed\n")) == ["line"]
    assert judge_38(rec("s1 review: red -> green\n")) == ["line"]
    assert judge_38(rec("s1 review\n")) == ["line"]
    assert judge_38(rec("s1 review: green -> red\ns1 review: green -> red\n")) == ["line", "lines"]
    assert judge_38(rec("")) == ["line", "lines"]
    assert judge_38(rec("s1 review: green -> red\n", 0)) == ["exit", "lines"]
    assert judge_38(rec("", 0)) == ["exit"]
    assert judge_38(rec("page differs\n", 1, False, old, old)) == ["exit"]
    assert judge_38(rec("", "timeout")) == ["timeout"]
    assert judge_38(rec("s1 review: green -> red\n", 1, True, old, None)) == ["oracle"]
    broken = rec("s1 review: green -> red\n")
    broken["oracle"]["changed"] = None
    assert judge_38(broken) == ["oracle"]
    broken = rec("s1 review: green -> red\n")
    broken["oracle"]["code"] = 2
    assert judge_38(broken) == ["oracle"]
    broken = rec("s1 review: green -> red\n")
    broken["oracle"]["same_bytes"] = True
    assert judge_38(broken) == ["oracle"]
    broken = rec("s1 review: green -> red\n", n={"slugs": [], "combined": {}})
    assert judge_38(broken) == ["oracle"]


# -- the live tests --------------------------------------------------------------------------------------------------
def test_c_dash_38_named():
    """C-DASH-38 the named scenarios of the scope, each after a write on the same repo: a new failing review row
    for s1 (`s1 review: green -> red`), s0 and s1 whose review rows store one input that gets edited
    (`s0 review: green -> amber`), a claim and a build row that store one input that gets edited
    (`s1 claim: green -> amber`), the slugs B and a that both change (`B review: green -> amber`), a page written
    for a and b checked with --slug a (`slug list changed`, also when only b changed), a new artifact row
    (`time only`), an edit to a.md under a chip that reads `stale: input changed b.md` (`text only`, alone and
    with a new artifact row), an edit to b.md under a chip that reads `stale: input changed a.md` (exit 0, no
    line), a staging-x row and a sign-off that moves combined.elements while design-signoff stays red
    (`page differs`), and four old regions the reader rejects or that hold the current block pretty-printed
    (`page differs`). Each time stderr is the one line, compared whole, that the test computes from the old block
    in the page and the new block in the copy that write mode rendered; the premise of each scenario and the line
    the claim names hold too."""
    recs = named_38()
    assert [r["name"] for r in recs] == list(SCN_38)
    bad = {}
    for r in recs:
        faults = named_faults_38(r)
        if faults:
            want = line_38(r["old"], r["new"]) if r["new"] else None
            bad[r["name"]] = {"faults": faults, "stderr": r["check"]["err"], "computed": want}
    assert not bad, f"{len(bad)} scenarios judged bad: {bad}"


# Characters Python's str.splitlines() and str.strip() treat as line ends or white space, which a ledger line
# never holds raw (JSON escapes them) and which 0.7 therefore never splits on: a line is what lies between `\n`s.
CTL_CHARS_38 = ["\r", "\x0b", "\x0c", "\x1c", "\x85", " ", " "]


def ctl_plan_38(ctl):
    """Slug `s0` (its review row stores b.md) and slug `a<ctl>1` (stores a.md): editing a.md moves only the
    second slug's review chip, and editing b.md moves the first slug's too. `a<ctl>1` sorts before `s0` by code
    point whatever the character, so it comes first in every case."""
    p = Plan()
    files_38(p)
    for sl, f in (("s0", "b.md"), (f"a{ctl}1", "a.md")):
        p.artifact(sl, "spec", f)
        p.gate(sl, "review", "chk", inputs=[f])
    return p


@pytest.mark.parametrize("ctl", CTL_CHARS_38, ids=[f"U+{ord(c):04X}" for c in CTL_CHARS_38])
@pytest.mark.parametrize("both", [False, True], ids=["one-slug-moves", "both-move"])
def test_c_dash_38_a_slug_holding_a_line_end_character_is_named_whole(mkrig, ctl, both):
    """C-DASH-38 / 0.1 / R-DASH-11: a slug that holds a carriage return, a vertical tab, a form feed, U+001C,
    U+0085, U+2028 or U+2029 (never a line feed) is named exactly as the ledger spells it: after an edit of the
    input its review row stores, `--check` exits 1 and stderr is the one line `<slug> review: green -> amber`
    with that slug whole, compared against the line the test computes from the old block in the page and the new
    block in the copy that write mode rendered; with `both` the first slug in code point order is named, which
    is the control-character slug here (`a<ctl>1` sorts before `s0`)."""
    rig = mkrig()
    plan = ctl_plan_38(ctl)
    repo = rig.prepare(plan, rig.R, page=P0)
    good_ledger(rig, repo)
    res = rig.dash(repo, None, ())
    assert res.code == 0, f"the setup write exited {res.code}: {res.err[:200]!r}"
    edits = {"a.md": "a two\n"}
    if both:
        edits["b.md"] = "b two\n"
    for path, text in edits.items():
        plan.edit(path, text)
        (repo / path).write_text(text, encoding="utf-8")
    rec = check_pair_38(rig, repo, "ctl-slug", ())
    assert judge_38(rec) == [], judge_38(rec)
    want = f"a{ctl}1 review: green -> amber"
    assert line_38(rec["old"], rec["new"]) == want, "the case itself: the line the claim's rule 1 names"
    assert rec["check"]["code"] == 1, f"--check exited {rec['check']['code']}, the page changed"
    assert rec["check"]["err"].removesuffix("\n") == want, \
        f"stderr is {rec['check']['err']!r}, the line is {want!r}"


def test_c_dash_38_walk():
    """C-DASH-38 seeded walk of 51 repo states (a new failing or passing row, one or two edited inputs, a text
    that shifts, a new artifact row, a row of another stage, a sign-off, an open finding, a narrowed or widened
    --slug view, a title edit and no change, a pretty-printed or junk region, the starter copy; slug names that
    sort differently by code point and by case): on each, stderr is exactly the line the test computes from the
    old block in the page and the new block in an identical copy that write mode rendered (or empty on exit 0),
    and the lines fixed by construction hold too (a new artifact row `time only`, a row of another stage
    `page differs`, a view change `slug list changed`, a shifted text `text only`, a title edit exit 0)."""
    recs = walk_38(range(WALK_38))
    assert len(recs) == WALK_38 >= 48
    bad = [(r["name"], judge_38(r), r["check"]["err"]) for r in recs if judge_38(r)]
    assert not bad, f"{len(bad)} states judged bad, first {bad[:3]}"
    off, kinds = [], collections.Counter()
    for i, r in enumerate(recs):
        got = line_38(r["old"], r["new"]) if r["oracle"]["changed"] else None
        kinds[kind_38(got)] += 1
        op = OPS_38[i % len(OPS_38)]
        if op in FIXED_38 and got != FIXED_38[op]:
            off.append((r["name"], FIXED_38[op], got))
    assert not off, f"{len(off)} states answered other than the construction fixes, first {off[:3]}"
    floors = {"exit0": 6, "time only": 3, "slug list changed": 6, "text only": 3, "page differs": 12, "colors": 8}
    low = {k: kinds[k] for k, n in floors.items() if kinds[k] < n}
    assert not low, f"floor: too few states for {low} (got {dict(kinds)})"


# -- B_f: stored (old block, new block, stderr) triples ----------------------------------------------------------------
@pytest.mark.parametrize("letter", list("abcdefghijklm"))
def test_c_dash_38_b_f(letter):
    """C-DASH-38 B_f: every stored known-bad triple (old block, new block, stderr) fails the verdict function
    with the recorded fault, and its repaired twin passes: the state words for the colors, the later of two
    changed slugs, the later of two changed phases, `a` named before `B`, `text only` for a new artifact row,
    `time only` for a staging-x row, for an element-only run, for the new artifact row with the a.md edit and for
    the pretty-printed region, `slug list changed` for a fresh starter copy, two stderr lines, the swapped
    color pair, and a line on exit 0 for the b.md edit whose page is current. GREEN-TODAY: the stored triples
    are the input, so no script runs and the judge must say no."""
    case = load_fixture("C-DASH-38")[letter]
    bad = case["record"]
    good = {**bad, "check": case["repaired_check"]}
    assert set(bad) == REC_KEYS_38, "a stored record holds exactly the record keys"
    assert judge_38(good) == [], f"{case['name']}: the repaired twin must pass, judge said {judge_38(good)}"
    got = judge_38(bad)
    assert got, f"the judge accepted known-bad case {case['name']}"
    assert set(case["faults"]) <= set(got), f"{case['name']}: wanted {case['faults']}, judge said {got}"


# -- B_o: seeded mutants ---------------------------------------------------------------------------------------------------
# Each wrapper runs the real script and, when --check exits 1, swaps the stderr line for one a bugged rule order
# would print, computed from the old page and the block a write on a copy renders.
MUT_38_HEAD = "PH = " + repr(PHASES) + r'''


def mut_line(old, new, last=False, time_first=False, sort_phases=False):
    if old is None:
        return "page differs"
    olds = {s["slug"]: s["phases"] for s in old["slugs"]}
    news = {s["slug"]: s["phases"] for s in new["slugs"]}
    hits = []
    for sl in sorted(set(olds) & set(news)):
        for ph in (sorted(PH) if sort_phases else PH):
            if olds[sl][ph]["color"] != news[sl][ph]["color"]:
                hits.append("%s %s: %s -> %s" % (sl, ph, olds[sl][ph]["color"], news[sl][ph]["color"]))
    if hits:
        return hits[-1] if last else hits[0]
    if [s["slug"] for s in old["slugs"]] != [s["slug"] for s in new["slugs"]]:
        return "slug list changed"
    if time_first and old["ledger_time"] != new["ledger_time"]:
        return "time only"
    if any(olds[s][p]["text"] != news[s][p]["text"] for s in news for p in PH):
        return "text only"
    if old["ledger_time"] != new["ledger_time"] and dict(old, ledger_time=0) == dict(new, ledger_time=0):
        return "time only"
    return "page differs"


def mutate(**flags):
    p = real(argv)
    if "--check" in argv and p.returncode == 1:
        try:
            old = block_of(open(page_path(argv), "rb").read())
        except Exception:
            old = None
        new = block_of(shadow_page(argv))
        sys.stdout.buffer.write(p.stdout)
        sys.stderr.write(mut_line(old, new, **flags) + "\n")
        sys.exit(1)
    finish(p)


'''
MUT_38 = {
    "1": ("b", "the last difference instead of the first", "mutate(last=True)\n", "two-amber"),
    "2": ("j", "ledger_time asked before the chip texts", "mutate(time_first=True)\n", "text-and-row"),
    "3": ("c", "the phases walked in sorted order", "mutate(sort_phases=True)\n", "claim-build"),
}


@pytest.mark.parametrize("mut", sorted(MUT_38))
def test_c_dash_38_b_o(mut):
    """C-DASH-38 B_o: a live mutant that reports the last difference instead of the first (two slugs that both
    change), one that asks whether ledger_time differs before it compares the chip texts (a text change together
    with a new artifact row), and one that walks the phases in sorted order (a claim and a build chip that both
    change), each turn the named scenarios red through the real CLI, on the scenario that holds the case."""
    _letter, _why, main, target = MUT_38[mut]
    recs = named_38(wrapper=wrapped(MUT_38_HEAD + main))
    bad = {r["name"]: named_faults_38(r) for r in recs if named_faults_38(r)}
    assert target in bad and "line" in bad[target], f"the check let a seeded mutant through: {bad}"


# ============================================================================================================
# C-DASH-47: dashboard.py imports only the standard library and pipeline_config, from its own folder at the
# front of sys.path, after turning bytecode writing off
# ============================================================================================================
# The claim reads the script twice. As source: an ast parse says what it imports and which names it reads from
# pipeline_config. As a process: after every run no bytecode sits anywhere in T, and a probe (a block that the
# copy of pipeline_config.py in S_probe starts with) writes which folder leads sys.path, the bytecode flag, which
# file it came from and which plugin modules sat loaded before it, then which plugin modules sit loaded at exit.
# Every other plugin module of S_probe but ledger begins with a sentinel line that leaves a file in the second temp
# folder when its code runs, so a module loaded and then dropped from sys.modules still shows (T9: sys.modules at exit
# is the script's own state). The flag is never proven by finding the assignment in the source (T5): absent
# bytecode and the probe prove it. The source predicate reads names, never computed strings (getattr(x, s) over
# another object, globals()[s]); the sentinels catch such a route when it runs another plugin module.
BANNED_NAMES_47 = ("__import__", "__builtins__", "__loader__", "exec", "eval", "compile", "breakpoint")
BANNED_MODULES_47 = ("importlib", "runpy", "pkgutil", "zipimport", "builtins")
DUNDER_47 = ("__builtins__", "__globals__", "__import__", "__loader__", "__self__", "__spec__", "__subclasses__")
SYS_STATE_47 = ("meta_path", "modules", "path_hooks", "path_importer_cache")
SYS_DUNDER_47 = ("__dict__", "__getattribute__")
REFLECT_47 = ("getattr", "setattr", "delattr", "vars")
EXIT_OK_47 = ("ledger", "pipeline_config")
RUN_KINDS_47 = ("write", "check", "lint", "emit", "usage")
REC_KEYS_47 = {"probe", "need", "import", "exit", "ran", "listing"}


def plugin_modules_47():
    """The stems of the *.py files under the plugin's skills/*/scripts folders, other than dashboard and the test_
    files, read from the checkout's folders and never from the script under test (T13)."""
    return sorted({p.stem for p in PLUGIN.glob("skills/*/scripts/*.py")
                   if p.stem != "dashboard" and not p.stem.startswith("test_")})


def target_names_47(node):
    """The names one assignment target binds (a tuple or list binds each of its members)."""
    if isinstance(node, ast.Name):
        return {node.id}
    if isinstance(node, (ast.Tuple, ast.List)):
        return set().union(*[target_names_47(e) for e in node.elts])
    if isinstance(node, ast.Starred):
        return target_names_47(node.value)
    return set()


def pc_defs_47(source):
    """The names a module defines at its top level: functions, classes and assignment targets, never a name it
    only imports (so `ledger`, `os` and `sys` stay out of pipeline_config's list)."""
    out = set()
    for node in ast.parse(source).body:
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
            out.add(node.name)
        elif isinstance(node, ast.Assign):
            for target in node.targets:
                out |= target_names_47(target)
        elif isinstance(node, ast.AnnAssign):
            out |= target_names_47(node.target)
    return out


def pinned_defs_47():
    """The names of the pinned pipeline_config.py (pin 8), by an ast parse of the file once its hash matched."""
    path = HERE / "pipeline_config.py"
    if not path.is_file():
        pytest_fail_missing("the pinned pipeline_config.py")
    data = path.read_bytes()
    assert sha_bytes(data) == PINS["pipeline_config.py"], "pipeline_config.py differs from its pin"
    return pc_defs_47(data.decode("utf-8"))


def rule_hits_47(source, defs):
    """The claim's source predicate over one script's text: [(fault, line, text)]. Faults: syntax; import (a module
    outside the standard library and pipeline_config); relative (a level above 0); star (`from pipeline_config
    import *`); banned-module (importlib, runpy, pkgutil, zipimport, builtins); banned-name (a bare __import__,
    __builtins__, __loader__, exec, eval, compile or breakpoint; `re.compile` is an attribute and stays allowed);
    dunder (an attribute __builtins__, __globals__, __import__, __loader__, __self__, __spec__ or __subclasses__ of
    any object); sys-modules (an attribute modules, meta_path, path_hooks, path_importer_cache, __dict__ or
    __getattribute__ read from sys or from any `x.sys`, or `from sys import` of the first four); reflect (getattr,
    setattr, delattr or vars over a bound name); alias (any other read of a bound name than as the object of an
    attribute read or the right side of a plain `y = x`: the module passed on, put in a container or bound by :=);
    attr (a name read through pipeline_config that the pinned file does not define, or only imports). A bound name is
    pipeline_config as `import pipeline_config [as x]` binds it, sys as `import sys [as x]` or `from ... import sys
    [as x]` binds it, and any name a plain `y = x` of a bound name binds. Computed strings (getattr(x, s) over
    another object, globals()[s]) stay outside this predicate; the sentinels catch them at run time."""
    try:
        tree = ast.parse(source)
    except (SyntaxError, ValueError) as err:
        return [("syntax", getattr(err, "lineno", 0) or 0, str(err))]
    allowed = set(sys.stdlib_module_names) | {"pipeline_config"}
    pc, sysn = set(), {"sys"}
    for node in ast.walk(tree):  # the names the imports bind
        if isinstance(node, ast.Import):
            for a in node.names:
                if a.name == "pipeline_config":
                    pc.add(a.asname or "pipeline_config")
                if a.name == "sys" and a.asname:
                    sysn.add(a.asname)
        elif isinstance(node, ast.ImportFrom):
            sysn |= {a.asname or "sys" for a in node.names if a.name == "sys"}
    plain = [n for n in ast.walk(tree) if isinstance(n, ast.Assign) and len(n.targets) == 1
             and isinstance(n.targets[0], ast.Name) and isinstance(n.value, ast.Name)]
    grew = True
    while grew:  # a plain `y = x` of a bound name binds y as well
        grew = False
        for n in plain:
            for names in (pc, sysn):
                if n.value.id in names and n.targets[0].id not in names:
                    names.add(n.targets[0].id)
                    grew = True
    bound = pc | sysn
    fine = {id(n.value) for n in plain if n.value.id in bound}  # the reads of a bound name that stay allowed
    for node in ast.walk(tree):
        if isinstance(node, ast.Attribute) and isinstance(node.value, ast.Name):
            fine.add(id(node.value))
        elif (isinstance(node, ast.Call) and isinstance(node.func, ast.Name) and node.func.id in REFLECT_47
              and node.args and isinstance(node.args[0], ast.Name)):
            fine.add(id(node.args[0]))  # judged as reflect below
    hits = []
    for node in ast.walk(tree):
        line = getattr(node, "lineno", 0)
        if isinstance(node, ast.Import):
            for a in node.names:
                top = a.name.split(".")[0]
                if top in BANNED_MODULES_47:
                    hits.append(("banned-module", line, a.name))
                elif top not in allowed:
                    hits.append(("import", line, a.name))
        elif isinstance(node, ast.ImportFrom):
            if node.level:
                hits.append(("relative", line, "." * node.level + (node.module or "")))
                continue
            top = (node.module or "").split(".")[0]
            if top in BANNED_MODULES_47:
                hits.append(("banned-module", line, node.module))
            elif top not in allowed:
                hits.append(("import", line, node.module))
            if top == "sys":
                for a in node.names:
                    if a.name in SYS_STATE_47:
                        hits.append(("sys-modules", line, "from sys import " + a.name))
            if node.module == "pipeline_config":
                for a in node.names:
                    if a.name == "*":
                        hits.append(("star", line, "from pipeline_config import *"))
                    elif a.name not in defs:
                        hits.append(("attr", line, "from pipeline_config import " + a.name))
        elif isinstance(node, ast.Name):
            if node.id in BANNED_NAMES_47:
                hits.append(("banned-name", line, node.id))
            if isinstance(node.ctx, ast.Load) and node.id in bound and id(node) not in fine:
                hits.append(("alias", line, node.id))
        elif isinstance(node, ast.Attribute):
            if node.attr in DUNDER_47:
                hits.append(("dunder", line, "." + node.attr))
            obj = node.value
            if isinstance(obj, ast.Name) and obj.id in pc and node.attr not in defs:
                hits.append(("attr", line, obj.id + "." + node.attr))
            via_sys = ((isinstance(obj, ast.Name) and obj.id in sysn)
                       or (isinstance(obj, ast.Attribute) and obj.attr == "sys"))
            if via_sys and node.attr in SYS_STATE_47 + SYS_DUNDER_47:
                hits.append(("sys-modules", line, "sys." + node.attr))
        elif (isinstance(node, ast.Call) and isinstance(node.func, ast.Name) and node.func.id in REFLECT_47
              and node.args and isinstance(node.args[0], ast.Name) and node.args[0].id in bound):
            hits.append(("reflect", line, node.func.id))
    return sorted(hits, key=lambda h: (h[1], h[0], h[2]))


def rule_47(source, defs):
    """The distinct fault names of the source predicate, sorted."""
    return sorted({h[0] for h in rule_hits_47(source, defs)})


def run_faults_47(rec):
    """The verdict over what one run left behind. rec holds `probe` (realpath of S_probe, or None for a run from
    S), `need` (the run must leave both records), `import` and `exit` (the probe's records, or None), `ran` (the
    stems whose sentinel left a file in the second temp folder) and `listing` (every __pycache__ folder and .pyc
    file under T after the run, relative to T). Faults: bytecode; no-import; no-exit; path0 (sys.path[0] is not
    S_probe); flag (dont_write_bytecode not true); file (another pipeline_config.py came in); loaded (another
    plugin module sat loaded before it); exit-loaded (the exit record names a plugin module other than
    pipeline_config and ledger); ran (the code of another plugin module ran, even one dropped from sys.modules
    before the exit record was written)."""
    faults = set()
    imp, ext, probe = rec["import"], rec["exit"], rec["probe"]
    if rec["listing"]:
        faults.add("bytecode")
    if rec["ran"] != []:
        faults.add("ran")
    if rec["need"] and imp is None:
        faults.add("no-import")
    if (rec["need"] or imp is not None) and ext is None:
        faults.add("no-exit")
    if imp is not None:
        if probe is None or imp.get("path0") != probe:
            faults.add("path0")
        if imp.get("flag") is not True:
            faults.add("flag")
        if probe is None or imp.get("file") != os.path.join(probe, "pipeline_config.py"):
            faults.add("file")
        if imp.get("loaded") != []:
            faults.add("loaded")
    if ext is not None:
        loaded = ext.get("loaded")
        if not isinstance(loaded, list) or not set(loaded) <= set(EXIT_OK_47):
            faults.add("exit-loaded")
    return sorted(faults)


# -- the probe: a block that S_probe's pipeline_config.py begins with ----------------------------------------------------
PROBE_BLOCK_47 = '''\
import atexit as _bd_atexit, json as _bd_json, os as _bd_os, sys as _bd_sys

_BD_SPY = __SPY__
_BD_PLUGIN = __PLUGIN__


def _bd_put(name, data):
    with open(_bd_os.path.join(_BD_SPY, name), "w", encoding="utf-8") as _bd_f:
        _bd_json.dump(data, _bd_f)


_bd_put("import.json", {
    "path0": _bd_os.path.realpath(_bd_sys.path[0]) if _bd_sys.path else None,
    "flag": _bd_sys.dont_write_bytecode,
    "file": _bd_os.path.realpath(__file__),
    "loaded": sorted(m for m in _BD_PLUGIN if m != "pipeline_config" and m in _bd_sys.modules),
})
_bd_atexit.register(lambda: _bd_put("exit.json", {"loaded": sorted(m for m in _BD_PLUGIN if m in _bd_sys.modules)}))
'''


def probe_block_47(spy, plugin):
    return PROBE_BLOCK_47.replace("__SPY__", repr(str(spy))).replace("__PLUGIN__", repr(list(plugin)))


# -- the sentinel: the first line of code of every other plugin module of S_probe but ledger -------------------------------
SENTINEL_47 = '''\
import os as _bd_os_ran
open(_bd_os_ran.path.join(__SPY__, "ran-" + __STEM__), "w", encoding="utf-8").close()
'''


def with_sentinel_47(source, spy, stem):
    """A module's text with the sentinel spliced in as its first code: after the leading docstring and the
    `from __future__` imports (which must stay first), before any other statement. Every other byte stays. A text
    the splice breaks FAILS."""
    body = ast.parse(source).body
    head = 0
    for i, node in enumerate(body):
        doc = (i == 0 and isinstance(node, ast.Expr) and isinstance(node.value, ast.Constant)
               and isinstance(node.value.value, str))
        if doc or (isinstance(node, ast.ImportFrom) and node.module == "__future__" and node.level == 0):
            head = node.end_lineno
        else:
            break
    block = SENTINEL_47.replace("__SPY__", repr(str(spy))).replace("__STEM__", repr(stem))
    rows = source.split("\n")
    rows[head:head] = block.rstrip("\n").split("\n")
    text = "\n".join(rows)
    try:
        ast.parse(text)
    except SyntaxError as err:
        pytest.fail(f"the sentinel cannot go into {stem}.py: the spliced text does not parse ({err})")
    assert text != source and text.replace(block, "", 1) == source, f"the sentinel splice changed {stem}.py"
    return text


def probe_scripts_47(rig):
    """S_probe: a second copy of S inside T (the scripts and the starter beside them, copied from a clean S) whose
    pipeline_config.py begins with the probe block, and whose other plugin modules but ledger (the one module
    pipeline_config imports) begin with the sentinel. The eight pins are asserted on S, never on S_probe."""
    left = no_bytecode(rig.S.parent)
    assert not left, f"S holds bytecode before the copy: {left[:3]}"
    dest = rig.T / "probe" / "skills" / "pipeline"
    shutil.copytree(rig.S.parent, dest, symlinks=True)
    probe = dest / "scripts"
    cfg = probe / "pipeline_config.py"
    body = cfg.read_text(encoding="utf-8")
    cfg.write_text(probe_block_47(rig.SPY, plugin_modules_47()) + "\n" + body, encoding="utf-8")
    assert cfg.read_text(encoding="utf-8").endswith(body)
    watched = set(plugin_modules_47()) - set(EXIT_OK_47)
    marked = []
    for path in sorted(probe.glob("*.py")):
        if path.stem in watched:
            text = with_sentinel_47(path.read_text(encoding="utf-8"), rig.SPY, path.stem)
            path.unlink()  # a symlink is replaced by a file, never written through
            path.write_text(text, encoding="utf-8")
            marked.append(path.stem)
    if "gate_phase" not in marked:
        pytest.fail(f"S_probe holds no gate_phase.py to watch (marked {marked}): a check that cannot run fails")
    return probe


def clear_spy_47(rig):
    for name in ("import.json", "exit.json"):
        path = rig.SPY / name
        if path.exists():
            path.unlink()
    for path in rig.SPY.glob("ran-*"):
        path.unlink()


def ran_47(spy):
    """The stems whose sentinel left a file in the second temp folder."""
    return sorted(p.name[len("ran-"):] for p in pathlib.Path(spy).glob("ran-*"))


def read_spy_47(rig, name):
    path = rig.SPY / name
    if not path.exists():
        return None
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except ValueError:
        pytest.fail(f"the probe record {name} is no JSON")


def imported_from_47(root):
    """The modules the test process holds that came from under root (the claim: it imports nothing from S or T)."""
    base = str(root)
    real = os.path.realpath(root)
    hits = []
    for name, mod in list(sys.modules.items()):
        where = getattr(mod, "__file__", None)
        if isinstance(where, str) and (where.startswith(base + os.sep) or where.startswith(real + os.sep)):
            hits.append(name)
    return sorted(hits)


def ready_47(rig, folders):
    """Right before a run: no bytecode anywhere in T (S and S_probe included), each folder of scripts writable,
    nothing of T imported into the test process. A setup that breaks one of these FAILS the test."""
    left = no_bytecode(rig.T)
    assert not left, f"the setup left bytecode behind before the run: {left[:3]}"
    for folder in folders:
        mark = folder / ".bd-writable"
        try:
            mark.write_text("x", encoding="utf-8")
            mark.unlink()
        except OSError as err:
            pytest.fail(f"{folder} cannot be written to ({err}): a check that cannot run fails, it never skips")
    mine = imported_from_47(rig.T)
    assert not mine, f"the test process imported {mine} from the temp folder"


def observe_47(rig, s, probe, argv, need):
    """One run of the script from s (S or S_probe): returns (record, result). The record holds what the claim
    reads: the realpath of S_probe, the two probe records and the sentinel files re-read from the second temp
    folder, and the listing of every __pycache__ folder and .pyc file left under T."""
    ready_47(rig, [rig.S] + ([probe] if probe else []))
    clear_spy_47(rig)
    res = rig.run(argv, s=s)
    listing = sorted(os.path.relpath(p, rig.T).replace(os.sep, "/") for p in no_bytecode(rig.T))
    rec = {"probe": os.path.realpath(probe) if probe else None, "need": bool(probe) and need,
           "import": read_spy_47(rig, "import.json") if probe else None,
           "exit": read_spy_47(rig, "exit.json") if probe else None,
           "ran": ran_47(rig.SPY), "listing": listing}
    return rec, res


def plan_47():
    """One slug with an artifact row, a claim row and a proof row of a hosted runner, so a write run reaches
    evaluate_runner (the runner is not local and the view holds the slug that has the `infra:` row)."""
    p = Plan()
    p.file(fpath(0), "text 0\n")
    p.artifact("s0", "spec", fpath(0))
    p.gate("s0", "claim", "clm", inputs=[fpath(0)])
    p.runner("r", proof=("lint",))
    p.gate("s0", "infra:r", "lint", inputs=["ci/r.yml"])
    p.view = ["s0"]
    return p


def argv_47(kind, repo, view):
    base = ["--repo", str(repo), "--page", P]
    slugs = [x for sl in view for x in ("--slug", sl)]
    return {"write": base + slugs, "check": base + slugs + ["--check"], "lint": base + ["--lint"],
            "emit": base + ["--emit-stripped"], "usage": ["--repo", str(repo)]}[kind]


def runs_47(rig, kind, where):
    """The runs of one kind from a fresh S (where "fresh") or from S_probe (where "probe"); a --check run follows a
    write run on the same repo. Returns [(label, record, result, wanted exit code or None)]."""
    plan = plan_47()
    repo = rig.prepare(plan)
    probe = probe_scripts_47(rig) if where == "probe" else None
    s = probe or rig.S
    out = []
    if kind == "check":
        rec, res = observe_47(rig, s, probe, argv_47("write", repo, plan.view), True)
        out.append(("write before the check", rec, res, 0))
        if rec["listing"]:  # the fault already stands in this record; a second run would only mask it
            return out
    rec, res = observe_47(rig, s, probe, argv_47(kind, repo, plan.view), kind == "write")
    out.append((kind, rec, res, 0 if kind in ("write", "check") else None))
    return out


# -- the seeded variants (B_o): the real text with a few lines spliced in at the pipeline_config import -------------------
def imports_pc_47(stmt):
    if isinstance(stmt, ast.Import):
        return any(a.name.split(".")[0] == "pipeline_config" for a in stmt.names)
    return isinstance(stmt, ast.ImportFrom) and stmt.level == 0 and (stmt.module or "").split(".")[0] == "pipeline_config"


def mutate_47(source, where, lines):
    """The script's text with `lines` spliced in on their own lines right before (where "before") or after the first
    statement that imports pipeline_config, at the indentation of its line. Every other byte stays. A variant that
    cannot apply (no such import, or a splice that no longer parses) FAILS."""
    found = [n for n in ast.walk(ast.parse(source)) if imports_pc_47(n)]
    if not found:
        pytest.fail("a seeded variant cannot apply: the script under test has no import of pipeline_config")
    node = min(found, key=lambda n: (n.lineno, n.col_offset))
    rows = source.split("\n")
    line = rows[node.lineno - 1]
    pad = line[:len(line) - len(line.lstrip())]
    at = node.lineno - 1 if where == "before" else node.end_lineno
    rows[at:at] = [pad + ln for ln in lines]
    text = "\n".join(rows)
    try:
        ast.parse(text)
    except SyntaxError as err:
        pytest.fail(f"a seeded variant cannot apply: the spliced text does not parse ({err})")
    assert text != source, "the variant changed nothing"
    return text


# letters of the stored cases the variant matches, what it does, where the lines go, the lines, the faults the
# live run must name per place, the faults the source predicate must name
MUT_47 = {
    "1": ("m", "pipeline_config imported while bytecode writing still runs", "before",
          ["import sys as _bd_sys", "_bd_sys.dont_write_bytecode = False"],
          {"fresh": {"bytecode"}, "probe": {"bytecode", "flag"}}, set()),
    "2": ("k", "the script's folder reached with sys.path.append", "before",
          ["import os as _bd_os, sys as _bd_sys",
           "_bd_here = _bd_os.path.dirname(_bd_os.path.realpath(__file__))",
           "_bd_sys.path[:] = [_bd_p for _bd_p in _bd_sys.path if _bd_os.path.realpath(_bd_p) != _bd_here]",
           "_bd_sys.path.append(_bd_here)"],
          {"probe": {"path0"}}, set()),
    "3": ("a, l and r", "an import of another plugin module", "after",
          ["import gate_phase"],
          {"probe": {"exit-loaded", "ran"}}, {"import"}),
    "4": ("c, l and r", "importlib.import_module of another plugin module", "after",
          ["import importlib as _bd_il", "_bd_il.import_module('gate_phase')"],
          {"probe": {"exit-loaded", "ran"}}, {"banned-module"}),
    "5": ("r", "gate_phase loaded through a computed name, then dropped from sys.modules", "after",
          ['_bd_imp = getattr(globals()["__builtins__"], "__import__")', '_bd_imp("gate_phase")',
           'getattr(_bd_imp("sys"), "modules").pop("gate_phase")'],
          {"probe": {"ran"}}, set()),
}


# -- the tests that need no script (they run today) ----------------------------------------------------------------------
def test_c_dash_47_scope_floors():
    """C-DASH-47 scope: the plugin modules read from the checkout's folders hold the eight pinned scripts and no
    dashboard or test_ file; the pinned pipeline_config.py defines the names the script may read and holds none of
    the names it only imports; the standard-library list is there and does not hold the plugin's modules; the plan
    holds a proof row of a hosted runner that the config declares, a one-slug view and the five kinds of run (the
    --lint and --emit-stripped runs carry no --slug, the usage run lacks --page); the probe block compiles.
    GREEN-TODAY: these read tables, the checkout and the pinned file, and run no script."""
    mods = plugin_modules_47()
    assert len(mods) >= 12, f"the checkout lists too few plugin modules: {mods}"
    assert {name[:-3] for name in PINS} <= set(mods)
    assert "dashboard" not in mods and not [m for m in mods if m.startswith("test_")]
    defs = pinned_defs_47()
    assert {"evaluate_runner", "Collector", "UsageError", "REPORT_SCHEMA", "KINDS", "main", "check"} <= defs
    leaked = {"ledger", "os", "sys", "json", "argparse", "shutil", "tempfile", "tomllib", "math"} & defs
    assert not leaked, f"names that pipeline_config only imports count as definitions: {leaked}"
    std = set(sys.stdlib_module_names)
    assert {"os", "sys", "re", "json", "ast", "hashlib", "tomllib"} <= std
    assert not ({"yaml", "ledger", "pipeline_config", "gate_phase"} & std)
    plan = plan_47()
    cfg = tomllib.loads(plan.config)
    assert cfg["runners"]["r"]["kind"] != "local" and plan.view == ["s0"]
    assert [r for r in plan.lines if r["op"] == "gate" and r["slug"] == "s0" and r["stage"] == "infra:r"]
    fake = pathlib.Path("t") / "acme"
    argv = {k: argv_47(k, fake, plan.view) for k in RUN_KINDS_47}
    assert "--slug" in argv["write"] and "--slug" in argv["check"] and "--check" in argv["check"]
    assert "--lint" in argv["lint"] and "--slug" not in argv["lint"]
    assert "--emit-stripped" in argv["emit"] and "--slug" not in argv["emit"]
    assert "--page" not in argv["usage"] and "--repo" in argv["usage"]
    compile(probe_block_47("spy", mods), "<probe>", "exec")


def child_47(src, cwd):
    p = subprocess.run([sys.executable, "-I", "-c", src], cwd=str(cwd), env=child_env(), stdin=subprocess.DEVNULL,
                       stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=TIMEOUT)
    assert p.returncode == 0, f"the control child failed: {p.stderr[:300]!r}"
    return p.stdout.decode("utf-8")


def test_c_dash_47_control():
    """C-DASH-47 control: absent bytecode proves the flag only when this Python would write bytecode otherwise. In
    a throwaway folder, a `python3 -I` child that imports a module of that folder with the flag as it starts (off)
    leaves __pycache__/<module>.<tag>.pyc, and a child that sets sys.dont_write_bytecode first leaves none; a
    machine that never writes bytecode FAILS here instead of turning every later no-bytecode check into a
    tautology (T5). GREEN-TODAY: no script of the plugin runs."""
    work = pathlib.Path(tempfile.mkdtemp(prefix="bdctl-"))
    try:
        (work / "ctl_on.py").write_text("VALUE = 1\n", encoding="utf-8")
        (work / "ctl_off.py").write_text("VALUE = 2\n", encoding="utf-8")
        start = child_47("import json, sys\nprint(json.dumps(sys.dont_write_bytecode))\n"
                         f"sys.path.insert(0, {str(work)!r})\nimport ctl_on\n", work)
        assert start.strip() == "false", "isolated mode must start with bytecode writing on"
        assert list((work / "__pycache__").glob("ctl_on.*.pyc")), "the control wrote no bytecode"
        child_47("import sys\nsys.dont_write_bytecode = True\n"
                 f"sys.path.insert(0, {str(work)!r})\nimport ctl_off\n", work)
        assert not list((work / "__pycache__").glob("ctl_off.*.pyc")), "the flag did not stop the bytecode"
    finally:
        shutil.rmtree(work, ignore_errors=True)


def test_c_dash_47_probe_block():
    """C-DASH-47 probe: the recording block and the sentinel say yes and no in real children before they judge the
    script. In a throwaway folder holding stub plugin modules (gate_phase's begins with the sentinel, spliced in
    after its docstring and `from __future__` import) and a pipeline_config.py that begins with the block, a child
    that sets the flag, puts the folder first on sys.path, imports the stub and then the stub of ledger leaves the
    records (i) the folder, (ii) true, (iii) the stub's file, (iv) empty, exit {ledger, pipeline_config}, no
    sentinel file and no bytecode: no fault. A child that appends the folder, leaves the flag off, loads ledger
    first and then gate_phase leaves bytecode, a foreign sys.path[0], a false flag, a loaded module at import, a
    loaded module at exit and gate_phase's sentinel file. A child that runs right but then imports gate_phase and
    drops it from sys.modules leaves a clean exit record, so only the sentinel names it (T9). GREEN-TODAY: the stubs
    stand in for the script, and the child never runs it."""
    work = pathlib.Path(tempfile.mkdtemp(prefix="bdctl-"))
    try:
        mod, rec_dir = work / "mod", work / "rec"
        mod.mkdir()
        rec_dir.mkdir()
        (mod / "pipeline_config.py").write_text(
            probe_block_47(rec_dir, ["gate_phase", "ledger", "pipeline_config"]) + "\nVALUE = 1\n", encoding="utf-8")
        (mod / "ledger.py").write_text("VALUE = 2\n", encoding="utf-8")
        stub = '"""The gate_phase stub."""\nfrom __future__ import annotations\n\nVALUE = 2\n'
        marked = with_sentinel_47(stub, rec_dir, "gate_phase")
        assert marked.startswith('"""The gate_phase stub."""\nfrom __future__ import annotations\nimport os as')
        (mod / "gate_phase.py").write_text(marked, encoding="utf-8")

        class Box:  # the same names the rig gives the observation helpers
            SPY, T = rec_dir, mod

        def seen(src):
            clear_spy_47(Box)
            shutil.rmtree(mod / "__pycache__", ignore_errors=True)  # each child starts with no bytecode
            assert not no_bytecode(mod)
            child_47(src, work)
            return {"probe": os.path.realpath(mod), "need": True,
                    "import": read_spy_47(Box, "import.json"), "exit": read_spy_47(Box, "exit.json"),
                    "ran": ran_47(rec_dir),
                    "listing": sorted(os.path.relpath(p, mod).replace(os.sep, "/") for p in no_bytecode(mod))}

        head = f"import sys\nsys.dont_write_bytecode = True\nsys.path.insert(0, {str(mod)!r})\n"
        good = seen(head + "import pipeline_config\nimport ledger\n")
        assert good["import"] == {"path0": os.path.realpath(mod), "flag": True,
                                  "file": os.path.join(os.path.realpath(mod), "pipeline_config.py"), "loaded": []}
        assert good["exit"] == {"loaded": ["ledger", "pipeline_config"]} and good["listing"] == []
        assert good["ran"] == [] and run_faults_47(good) == []
        bad = seen(f"import sys\nsys.path.append({str(mod)!r})\nimport ledger\nimport pipeline_config\n"
                   "import gate_phase\n")
        assert bad["import"]["loaded"] == ["ledger"] and bad["import"]["flag"] is False
        assert bad["exit"] == {"loaded": ["gate_phase", "ledger", "pipeline_config"]} and bad["ran"] == ["gate_phase"]
        assert run_faults_47(bad) == ["bytecode", "exit-loaded", "flag", "loaded", "path0", "ran"]
        drop = seen(head + "import pipeline_config\nimport ledger\nimport gate_phase\ndel sys.modules['gate_phase']\n")
        assert drop["exit"] == {"loaded": ["ledger", "pipeline_config"]} and drop["listing"] == []
        assert drop["ran"] == ["gate_phase"] and run_faults_47(drop) == ["ran"]
        assert run_faults_47(seen(head + "import pipeline_config\nimport ledger\n")) == [], "a stale sentinel file"
    finally:
        shutil.rmtree(work, ignore_errors=True)


def test_c_dash_47_rule_units():
    """C-DASH-47 the source predicate over inline snippets, each judged against the pinned pipeline_config.py's
    names: allowed forms stay clean (`import os.path`, `from os import path`, `re.compile`, `from __future__`,
    `import xml.etree.ElementTree as ET`, `pipeline_config.evaluate_runner`, an alias of pipeline_config by
    `import ... as` or by a plain `y = x`, `from pipeline_config import Collector`, `sys.path.insert`, sys.argv,
    sys.stderr and sys.exit, `getattr` over another object, `__name__`, `__dict__` and `__doc__` of other objects,
    a dict key "modules"), and every forbidden form names its fault: a plugin or third-party import, a relative
    import at any level, a star import, importlib, runpy, pkgutil, zipimport and builtins (also as `from ...
    import`), a bare __import__, __builtins__, __loader__, exec, eval, compile and breakpoint, an attribute
    __builtins__, __globals__, __import__, __loader__, __self__, __spec__ or __subclasses__ of any object,
    sys.modules, sys.meta_path, sys.__dict__ and sys.__getattribute__ (also through `import sys as`, `from os import
    sys as`, a plain `y = sys` and any `x.sys`, and `from sys import modules` or `meta_path`), getattr, setattr,
    delattr and vars over pipeline_config, sys or an alias of either, a name that pipeline_config only imports
    (`ledger`, `os`) read as an attribute of it or of an alias, or taken by `from ... import`, the module object of
    pipeline_config or sys passed on, put in a container, returned or bound by `:=`, and a text that does not parse.
    GREEN-TODAY: pure functions over strings and the pinned file."""
    defs = pinned_defs_47()
    clean = [
        "import os.path\n", "from os import path\n", "import re\nPAT = re.compile('a')\n",
        "from __future__ import division\nimport json\n", "import xml.etree.ElementTree as ET\n",
        "import pipeline_config\npipeline_config.evaluate_runner(1)\n",
        "import pipeline_config as pc\npc.Collector()\npc.UNREAD\n",
        "from pipeline_config import Collector, evaluate_runner as er\n",
        "import sys\nsys.path.insert(0, '.')\nsys.dont_write_bytecode = True\n",
        "import os\ngetattr(os, 'sep')\nvars(os)\n",
        "import pipeline_config\npipeline_config.evaluate_runner.__name__\n",
        "def f(eval=1, compile=2):\n    return 0\n",
        "class A:\n    pass\n\n\nA.__name__, A.__dict__, A.__doc__\n",
        "import sys\nprint(sys.argv, file=sys.stderr)\nsys.exit(0)\n",
        "x = {'modules': 1}\nx['modules']\n",
        "import pipeline_config\nPC = pipeline_config\nPC.evaluate_runner(1)\n",
        "import json\njson.loads.__name__\n",
        "import os\nos.sys.path\n",
    ]
    for text in clean:
        assert rule_47(text, defs) == [], f"a clean form was flagged: {text!r} -> {rule_hits_47(text, defs)}"
    forbidden = [
        ("import gate_phase\n", ["import"]), ("import os, gate_phase\n", ["import"]),
        ("from gate_phase import main\n", ["import"]), ("import yaml\n", ["import"]),
        ("import yaml.nodes\n", ["import"]), ("from yaml import load\n", ["import"]),
        ("from . import pipeline_config\n", ["relative"]), ("from .x import y\n", ["relative"]),
        ("from .. import z\n", ["relative"]),
        ("import importlib\n", ["banned-module"]), ("import importlib.util\n", ["banned-module"]),
        ("from importlib import import_module\n", ["banned-module"]), ("import runpy\n", ["banned-module"]),
        ("import pkgutil\n", ["banned-module"]), ("import zipimport\n", ["banned-module"]),
        ("__import__('ledger')\n", ["banned-name"]), ("exec('1')\n", ["banned-name"]),
        ("eval('1')\n", ["banned-name"]), ("compile('1', 'x', 'exec')\n", ["banned-name"]),
        ("breakpoint()\n", ["banned-name"]),
        ("import sys\nsys.modules['ledger']\n", ["sys-modules"]), ("import sys as s\ns.modules\n", ["sys-modules"]),
        ("from sys import modules\n", ["sys-modules"]),
        ("from pipeline_config import *\n", ["star"]),
        ("import pipeline_config\npipeline_config.ledger\n", ["attr"]),
        ("import pipeline_config\npipeline_config.ledger.Ledger(1)\n", ["attr"]),
        ("import pipeline_config as pc\npc.os\n", ["attr"]), ("import pipeline_config as pc\npc.sys\n", ["attr"]),
        ("from pipeline_config import ledger\n", ["attr"]), ("from pipeline_config import os\n", ["attr"]),
        ("import pipeline_config\ngetattr(pipeline_config, 'ledger')\n", ["reflect"]),
        ("import pipeline_config as pc\nsetattr(pc, 'x', 1)\n", ["reflect"]),
        ("import pipeline_config as pc\nvars(pc)\n", ["reflect"]),
        ("import gate_phase\nimport importlib\n", ["banned-module", "import"]),
        ("def f(:\n", ["syntax"]),
        ("import builtins\nbuiltins.__import__('gate_phase')\n", ["banned-module", "dunder"]),
        ("from builtins import __import__\n", ["banned-module"]),
        ("__builtins__.__import__('gate_phase')\n", ["banned-name", "dunder"]),
        ("type(__loader__)\n", ["banned-name"]),
        ("import pipeline_config\npipeline_config.evaluate_runner.__globals__['ledger']\n", ["dunder"]),
        ("import os\ntype(os.__loader__)\n", ["dunder"]), ("import os\nos.__spec__.loader\n", ["dunder"]),
        ("().__class__.__base__.__subclasses__()\n", ["dunder"]),
        ("import pipeline_config\npipeline_config.main.__self__\n", ["dunder"]),
        ("import sys\ngetattr(sys, 'modules')\n", ["reflect"]), ("import sys\nvars(sys)\n", ["reflect"]),
        ("import pipeline_config as pc\ndelattr(pc, 'x')\n", ["reflect"]),
        ("import sys\ns = sys\ngetattr(s, 'mod' + 'ules')\n", ["reflect"]),
        ("import sys\nsys.__dict__['modules']\n", ["sys-modules"]),
        ("import sys\nsys.__getattribute__('modules')\n", ["sys-modules"]),
        ("import sys\nsys.meta_path\n", ["sys-modules"]), ("import sys\nsys.path_hooks\n", ["sys-modules"]),
        ("import sys\nsys.path_importer_cache\n", ["sys-modules"]),
        ("import os\nos.sys.modules\n", ["sys-modules"]), ("from os import sys as s\ns.modules\n", ["sys-modules"]),
        ("import sys\ns = sys\ns.modules\n", ["sys-modules"]), ("from sys import meta_path\n", ["sys-modules"]),
        ("from sys import modules as m\n", ["sys-modules"]),
        ("import pipeline_config\nx = pipeline_config\nx.ledger\n", ["attr"]),
        ("import pipeline_config\nx = pipeline_config\ny = x\ny.os\n", ["attr"]),
        ("import pipeline_config\nf(pipeline_config)\n", ["alias"]),
        ("import pipeline_config\nm = [pipeline_config][0]\n", ["alias"]),
        ("import pipeline_config\nx = y = pipeline_config\n", ["alias"]),
        ("import pipeline_config\ndef f():\n    return pipeline_config\n", ["alias"]),
        ("import pipeline_config\nif (m := pipeline_config):\n    pass\n", ["alias"]),
        ("import sys\nf(sys)\n", ["alias"]), ("import sys\nobject.__getattribute__(sys, 'modules')\n", ["alias"]),
    ]
    for text, want in forbidden:
        got = rule_47(text, defs)
        assert got == want, f"{text!r}: wanted {want}, the rule said {got}"


def test_c_dash_47_judge_units():
    """C-DASH-47 the verdict over inline run records: a record that meets the claim has no fault (an exit record
    holding only pipeline_config, or nothing, also meets it); each rule has a record that breaks only it: bytecode
    left under T, a missing import or exit record (a write run must leave both; an import record alone is a fault
    too: the process ended through os._exit or a signal), another sys.path[0], a flag that reads false, missing or
    a string, another pipeline_config.py, a plugin module loaded before it, a plugin module at exit, a sentinel file
    of another plugin module (with a clean exit record too, and in a run from S); and a run from S (no probe) judges
    only the bytecode and the sentinels. GREEN-TODAY: pure function over inline records."""
    sl = "/".join

    def rec(**kw):
        base = {"probe": sl(["t", "p"]), "need": True,
                "import": {"path0": sl(["t", "p"]), "flag": True, "file": sl(["t", "p", "pipeline_config.py"]),
                           "loaded": []},
                "exit": {"loaded": ["ledger", "pipeline_config"]}, "ran": [], "listing": []}
        for key, value in kw.items():
            base[key] = {**base[key], **value} if key == "import" and isinstance(value, dict) else value
        return base

    assert run_faults_47(rec()) == []
    assert run_faults_47(rec(exit={"loaded": ["pipeline_config"]})) == []
    assert run_faults_47(rec(exit={"loaded": []})) == []
    assert run_faults_47(rec(need=False, **{"import": None, "exit": None})) == []
    assert run_faults_47(rec(**{"import": None, "exit": None})) == ["no-exit", "no-import"]
    assert run_faults_47(rec(exit=None)) == ["no-exit"]
    assert run_faults_47(rec(need=False, exit=None)) == ["no-exit"]
    assert run_faults_47(rec(**{"import": {"path0": sl(["lib", "python314.zip"])}})) == ["path0"]
    assert run_faults_47(rec(**{"import": {"flag": False}})) == ["flag"]
    assert run_faults_47(rec(**{"import": {"flag": "true"}})) == ["flag"]
    assert run_faults_47(rec(**{"import": {"flag": None}})) == ["flag"]
    assert run_faults_47(rec(**{"import": {"file": sl(["t", "other", "pipeline_config.py"])}})) == ["file"]
    assert run_faults_47(rec(**{"import": {"loaded": ["ledger"]}})) == ["loaded"]
    assert run_faults_47(rec(exit={"loaded": ["gate_phase", "ledger", "pipeline_config"]})) == ["exit-loaded"]
    assert run_faults_47(rec(exit={"loaded": "ledger"})) == ["exit-loaded"]
    assert run_faults_47(rec(listing=[sl(["skills", "pipeline", "scripts", "__pycache__"])])) == ["bytecode"]
    assert run_faults_47(rec(probe=None, need=False, **{"import": None, "exit": None})) == []
    assert run_faults_47(rec(probe=None, need=False, listing=["x.pyc"], **{"import": None, "exit": None})) == ["bytecode"]
    assert run_faults_47(rec(ran=["gate_phase"])) == ["ran"]
    assert run_faults_47(rec(ran=None)) == ["ran"]
    assert run_faults_47(rec(probe=None, need=False, ran=["spec_check"], **{"import": None, "exit": None})) == ["ran"]
    many = rec(listing=["x.pyc"], exit={"loaded": ["gate_phase"]}, ran=["gate_phase"],
               **{"import": {"path0": "x", "flag": False, "file": "y", "loaded": ["ledger"]}})
    assert run_faults_47(many) == ["bytecode", "exit-loaded", "file", "flag", "loaded", "path0", "ran"]


# -- the live tests --------------------------------------------------------------------------------------------------------
def test_c_dash_47_source():
    """C-DASH-47 the source predicate over the real dashboard.py: every import names a standard-library module or
    pipeline_config (level 0 only), no star import of pipeline_config, no bare __import__, __builtins__,
    __loader__, exec, eval, compile or breakpoint, no importlib, runpy, pkgutil, zipimport or builtins, no attribute
    __builtins__, __globals__, __import__, __loader__, __self__, __spec__ or __subclasses__, no import state
    (modules, meta_path, path_hooks, path_importer_cache, __dict__, __getattribute__) read from sys, no getattr,
    setattr, delattr or vars over pipeline_config or sys, neither module object passed on, and every name read
    through pipeline_config or taken from it is a function, a class or a top-level assignment target of the pinned
    file and never a name that file imports."""
    if not SCRIPT.is_file():
        pytest_fail_missing(f"the script under test ({SCRIPT.name})")
    hits = rule_hits_47(SCRIPT.read_text(encoding="utf-8"), pinned_defs_47())
    assert not hits, f"the script breaks the import rule ({len(hits)} hits, first {hits[:4]})"


@pytest.mark.parametrize("kind,where", [(k, w) for k in RUN_KINDS_47 for w in ("fresh", "probe")],
                         ids=[f"{k}-{w}" for k in RUN_KINDS_47 for w in ("fresh", "probe")])
def test_c_dash_47_runs(mkrig, kind, where):
    """C-DASH-47 one kind of run (write over a ledger and config with a hosted runner, --check after a write,
    --lint, --emit-stripped, a usage refusal that lacks --page) from a fresh S or from S_probe: S holds no
    bytecode before the run and is writable, the test process imported nothing from T, and after the run no
    __pycache__ folder and no .pyc file sits anywhere under T. From S_probe the write run leaves both probe records,
    every run that leaves an import record has (i) sys.path[0] = S_probe, (ii) the flag true, (iii) S_probe's
    pipeline_config.py, (iv) no plugin module loaded, with an exit record that holds only pipeline_config and
    ledger, and (v) no run leaves a sentinel file (the code of no other plugin module ran). The write and the check
    runs exit 0 so the full path ran (the exit codes of the other kinds stay with their own claims)."""
    rig = mkrig()
    bad = {}
    for label, rec, res, want in runs_47(rig, kind, where):
        if want is not None:
            assert res.code == want, f"{label} exited {res.code}: {res.err[:300]!r}"
        faults = run_faults_47(rec)
        if faults:
            bad[label] = {"faults": faults, "record": rec}
    assert not bad, f"the {kind} run from {where} S broke the import or bytecode rule: {bad}"


# -- B_f: stored sources and stored run records ----------------------------------------------------------------------------
@pytest.mark.parametrize("letter", list("abcdefghijklmnopqrs"))
def test_c_dash_47_b_f(letter):
    """C-DASH-47 B_f: every stored known-bad case fails its verdict function with the recorded fault, and its
    repaired twin passes. Sources: `import gate_phase`, `from . import pipeline_config`, `import importlib` with
    importlib.import_module, `__import__("ledger")`, `pipeline_config.ledger.Ledger(repo)`, `getattr(pipeline_config,
    "ledger")`, `sys.modules["ledger"]`, `from pipeline_config import *`, `import yaml`, `builtins.__import__(
    "gate_phase")`, `pipeline_config.read_ledger.__globals__["ledger"]`, `getattr(sys, "modules")`, ledger read
    through a plain alias of pipeline_config, the module object of pipeline_config put in a list. Run records: a
    probe record with a false flag, a probe record whose sys.path[0] is a standard-library path, an exit record that
    lists gate_phase, a post-run listing that holds __pycache__/pipeline_config.<tag>.pyc under S, and clean records
    with gate_phase's sentinel file. GREEN-TODAY: the stored sources and records are the input, so no script runs
    and the verdict must say no."""
    case = load_fixture("C-DASH-47")[letter]
    if "source" in case:
        defs = pinned_defs_47()
        good = rule_47("\n".join(case["repaired"]) + "\n", defs)
        got = rule_47("\n".join(case["source"]) + "\n", defs)
    else:
        assert set(case["run"]) == REC_KEYS_47 == set(case["repaired"]), "a stored record holds exactly the record keys"
        good, got = run_faults_47(case["repaired"]), run_faults_47(case["run"])
    assert good == [], f"{case['name']}: the repaired twin must pass, the verdict said {good}"
    assert got, f"the verdict accepted known-bad case {case['name']}"
    assert set(case["faults"]) <= set(got), f"{case['name']}: wanted {case['faults']}, the verdict said {got}"


# -- B_o: seeded variants of the real script, through the real CLI and S_probe ----------------------------------------------
@pytest.mark.parametrize("mut", sorted(MUT_47))
def test_c_dash_47_b_o(mkrig, mut):
    """C-DASH-47 B_o: five seeded variants of the real dashboard.py (the text with a few lines spliced in at its
    pipeline_config import) each fail the whole observation path through the real CLI: one imports pipeline_config
    with bytecode writing still on (a .pyc under S and under S_probe, and a false flag in the probe record), one
    reaches its folder with sys.path.append (the probe's sys.path[0] is another folder), one adds `import gate_phase`
    (the exit record names gate_phase, its sentinel file stands, and the source predicate names the import), one
    calls importlib.import_module("gate_phase") (the same two records, and the source predicate names importlib),
    and one loads gate_phase through `getattr(globals()["__builtins__"], "__import__")` and pops it from
    sys.modules (the source predicate cannot see a computed name and the exit record is clean, so only the sentinel
    names it). A variant that stops rendering proves nothing, so each run still exits 0."""
    letters, why, where_to, lines, want, src_want = MUT_47[mut]
    if not SCRIPT.is_file():
        pytest_fail_missing(f"the script under test ({SCRIPT.name})")
    text = mutate_47(SCRIPT.read_text(encoding="utf-8"), where_to, lines)
    got_src = set(rule_47(text, pinned_defs_47()))
    assert src_want <= got_src, f"variant {mut} ({why}): the source predicate said {sorted(got_src)}"
    for place, need in want.items():
        rig = mkrig(text)
        label, rec, res, _want = runs_47(rig, "write", place)[-1]
        assert res.code == 0, f"variant {mut} ({why}) stopped rendering from {place} S: {res.err[:300]!r}"
        got = set(run_faults_47(rec))
        assert need <= got, f"the check let variant {mut} ({why}) through from {place} S: wanted {sorted(need)}, got {sorted(got)}"
