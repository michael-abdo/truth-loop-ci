"""Build dashboard, lane "rings": tests for C-DASH-29 to C-DASH-33.

Claims (docs/specs/build-dashboard-claims.md, section 1; spec R-DASH-07 and R-DASH-08):
  C-DASH-29  infra-proof reads the config as the spec defines it and calls pipeline_config.evaluate_runner
             once per (non-local runner, slug with an infra: row), with the full replayed rows
  C-DASH-30  each required proof's verdict maps to one color and reason; the first reason in
             (runner, proof) code point order names the chip
  C-DASH-31  a checker the config does not list, a stage whose runner the config does not name, a local
             runner, and a missing config each read as the spec says
  C-DASH-32  every ring is the worst of its phases' chip colors (seeded walk with a floor)
  C-DASH-33  the combined fold (phases, rings, elements) over the slugs in view

How these tests work (every word below comes from the claims doc, section 0):
  * dashboard.py is never imported. It runs as `python3 -I dashboard.py ...` from a temp copy of the scripts
    folder (S), on a scratch repo (R) whose rows the real ledger.py CLI wrote (hand lines only where a claim
    needs a fixed field), db-free (the ledger.db is deleted before each run).
  * The oracles are this file's own: sha256, the input_hash formula of ledger.py, tomllib for the config,
    gate_phase.replay_record for the rows (imported from the pinned scripts folder), worst(), and a model of
    the infra-proof chip that follows R-DASH-07 word for word.
  * Claim 29 to 31 runs go through S_spy: a second copy of S whose pipeline_config.py ends with a block that
    rebinds evaluate_runner to a wrapper writing one JSON line per call to a spy file in a second temp folder
    (arguments bound to the original's parameter names, rows in full, the collector's type, emptiness and
    whether an earlier call saw it, the returned info). Part (b) of S_spy (the Ledger.__init__ wrapper)
    belongs to other lanes and is not built here.
  * Each claim has a verdict function over a "case" (exit, stderr, config, replayed rows, spy lines, block).
    The same function judges the live runs and the stored known-bad cases (B_f, one json file per claim,
    fixtures/known-bad-build-dashboard/<claim>.rings.json); each stored case must be flagged with the named
    violation and the stored good case must pass.
  * The slugs judged are the view R-DASH-03 defines, taken from the run (its --slug args, or every string slug
    of a replayed row of any of the five kinds), never from the block's own list (T13): a block that leaves
    out a slug in view is flagged, and a case that records no view FAILS.
  * B_o variants are seeded faults checked baseline first: a boundary mutator inside S_spy (it narrows the
    arguments the pinned function receives, or changes the info the dashboard sees) or a fault applied to the
    block a real run wrote. Each must raise its named violation and carries a canary proving the injection.
    Source mutants of the build itself are a mutation-sweep matter (R18) once dashboard.py exists.

Departures from section 0, all forced by what the worktree holds today:
  * S copies the non-test files of the scripts folder only (the test files take part in no run).
  * The starter page (skills/pipeline/templates/build-dashboard.html) does not exist, so every run uses P0.
  * Every check that needs dashboard.py FAILS while it is absent (0.14); nothing here skips.
"""
from __future__ import annotations

import copy
import hashlib
import json
import os
import random
import re
import shutil
import subprocess
import sys
import tomllib
from collections import Counter
from pathlib import Path

import pytest

sys.dont_write_bytecode = True
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import gate_phase  # noqa: E402  (the replay oracle; its bytes are pinned below)

PLUGIN = HERE.parents[2]
FIXDIR = PLUGIN / "fixtures" / "known-bad-build-dashboard"

# ---- constants of the claims doc ----------------------------------------------------------------------
P_REL = "docs/design/build-dashboard.html"
BEGIN = b"<!-- build-dashboard:data:begin -->"
END = b"<!-- build-dashboard:data:end -->"
P0 = b"<!doctype html>\n<title>acme</title>\n<p>before</p>\n" + BEGIN + b"\n" + END + b"\n<p>after</p>\n"

PINS = {  # pins 5 to 12 of the claims doc: the eight scripts the build must leave untouched
    "ledger.py": "d5dee7bd2832221545b7805d89aa8faafca46e6cc5607605e9ce5f28426ab985",
    "gate_phase.py": "e086657ba8f0ec78153c706715bc7a3ab794de751f147f034a84113bb5e353d0",
    "truth_gate.py": "7e644d323346693bbe2cef88fa6a6f4edf72056f6d8bf3095da6a3ea9ec6578b",
    "pipeline_config.py": "e807eb6bf08389df997d54611c824ba8400bb6c6357da1b775533a8b3e7adc21",
    "spec_check.py": "4b82c10a02747db79b25c4b7500b5e138a11533db7afc0623ca8618d4c4fb25c",
    "dashboard_match.py": "16924d1593df49b4ac4fe3ba129f837dc76ffb7edf738bb8fd24ccd5c21b0396",
    "pin_pull.py": "d6149190915882e79c36c1dbcc676298bff738a2bccfa5d5d94115c4ddcd8a2f",
    "agnostic_check.py": "2ed5b030e8d1d4ac23c5e290e89afd4cfb30647a4ca3ff9e62626593b9c8e54d",
}

PHASES = ["design-signoff", "spec", "spec-inspection", "dashboard-match", "claim", "test", "review", "handoff",
          "build", "infra-proof", "codebase", "staging", "mike-test", "demo", "dashboard-lint", "trail"]
RINGS = {"0": ["claim", "test", "review", "handoff", "build", "infra-proof", "codebase"],
         "1": ["spec", "spec-inspection", "dashboard-match", "staging", "dashboard-lint"],
         "2": ["mike-test"],
         "3": ["design-signoff", "demo", "trail"]}
COLORS = ("green", "amber", "red", "grey")
STATE = {"green": "passed", "amber": "stale", "red": "failed", "grey": "not run"}
COLS = {
    "gate": ("id", "slug", "stage", "checker", "status", "input_hash", "inputs", "report", "model", "at"),
    "item": ("id", "slug", "gate_id", "text", "status", "closed_by", "at"),
    "link": ("id", "slug", "from_kind", "from_id", "to_kind", "to_id", "pin", "at"),
    "signoff": ("id", "slug", "element_id", "owner", "decision_id", "verdict", "at"),
}
VERDICT_REASON = {"missing": "proof missing", "stale": "proof stale", "open": "proof has open findings",
                  "unknown": "proof unread"}
ABS_PATH = re.compile(r"(?<![\w.\-])/(?:Users|private|var|tmp|home|Volumes|opt|etc)(?![\w])")


def load_fixture(claim):
    """The stored known-bad cases of one claim; a missing or unreadable fixture FAILS (0.14)."""
    path = FIXDIR / f"{claim}.rings.json"
    assert path.is_file(), f"fixture {path.name} is missing: the check cannot run, so it FAILS (0.14)"
    text = path.read_text(encoding="utf-8")
    assert not ABS_PATH.search(text), f"{path.name} holds an absolute machine path"
    data = json.loads(text)
    assert data.get("claim") == claim, f"{path.name} names claim {data.get('claim')!r}"
    return data


# ---- block helpers (0.4) -------------------------------------------------------------------------------
def region(b):
    assert b.count(BEGIN) == 1 and b.count(END) == 1, "the page must hold exactly one marker pair"
    i, j = b.index(BEGIN), b.index(END)
    assert i < j, "BEGIN must come before END"
    return b[i + len(BEGIN):j]


def W(block):
    return b'\n<script type="application/json" id="build-data">' + block + b"</script>\n"


def read_block(b):
    """region(b) == W(block) for a block holding no '<'; then the parsed block (anything else FAILS)."""
    r = region(b)
    head, tail = b'\n<script type="application/json" id="build-data">', b"</script>\n"
    assert r.startswith(head) and r.endswith(tail), "the data region is not one build-data script element"
    block = r[len(head):-len(tail)]
    assert b"<" not in block, "the block holds a raw '<'"
    assert r == W(block)
    return json.loads(block.decode("utf-8"))


def worst(colors):
    """0.6: red if any red; amber if any amber, or green and grey both occur; green if all green; else grey, so
    a list of no colors reads grey."""
    cs = list(colors)
    if "red" in cs:
        return "red"
    if "amber" in cs or ("green" in cs and "grey" in cs):
        return "amber"
    if cs and all(c == "green" for c in cs):
        return "green"
    return "grey"


def mk_chip(color, reason=None, suffix=""):
    """A chip as 0.5 defines it; an amber chip's text is 'stale: ' + reason (+ the runner suffix)."""
    if color == "amber":
        assert reason
        return {"color": "amber", "state": "stale", "reason": reason, "text": "stale: " + reason + suffix}
    return {"color": color, "state": STATE[color], "reason": None, "text": STATE[color]}


# ---- oracles (0.10) -------------------------------------------------------------------------------------
def sha256_hex(b):
    return hashlib.sha256(b).hexdigest()


def input_hash_of(pairs):
    """The formula of input_hash in ledger.py: sorted pairs, '<path> <sha256>' joined by newlines."""
    return sha256_hex("\n".join(f"{p} {s}" for p, s in sorted(set(pairs))).encode())


def strip_of(page):
    """R-DASH-02: the page with its data region replaced by one newline."""
    region(page)
    i, j = page.index(BEGIN), page.index(END)
    return page[:i + len(BEGIN)] + b"\n" + page[j:]


def replayed(R):
    """The replayed rows of R as dictionaries with the columns of the tables (no 'op' key), by kind."""
    fault, rows, _free = gate_phase.replay_record(str(Path(R) / ".truth" / "ledger.jsonl"))
    assert fault is None, f"the ledger does not replay: {fault}"
    return {k: [{c: r[c] for c in COLS[k]} for r in rows[k]] for k in COLS}


def view_of(R, args):
    """R-DASH-03 (C-DASH-21): the slugs in view are the --slug values of the run, each once, or with none given
    every distinct string slug of a replayed row of any of the five tables; ascending code point order."""
    given = [args[i + 1] for i, a in enumerate(args[:-1]) if a == "--slug"]
    if given:
        return sorted(set(given))
    fault, rows, _free = gate_phase.replay_record(str(Path(R) / ".truth" / "ledger.jsonl"))
    assert fault is None, f"the ledger does not replay: {fault}"
    return sorted({r["slug"] for kind in rows.values() for r in kind if isinstance(r["slug"], str)})


def is_str_list(v):
    return isinstance(v, list) and all(isinstance(x, str) for x in v)


def config_oracle(R):
    """C-DASH-29 (1): readable exactly when pipeline.toml is a regular file tomllib parses and whose top
    level holds a table 'runners'."""
    p = Path(R) / ".truth" / "pipeline.toml"
    try:
        if not p.is_file():
            return {"readable": False, "runners": {}}
        data = tomllib.loads(p.read_bytes().decode("utf-8"))
    except (OSError, ValueError):
        return {"readable": False, "runners": {}}
    runners = data.get("runners")
    if not isinstance(runners, dict):
        return {"readable": False, "runners": {}}
    return {"readable": True, "runners": runners}


def same_path(a, b):
    return a == b or os.path.realpath(a) == os.path.realpath(b)


# ---- harness (0.13) -------------------------------------------------------------------------------------
SAFE_PATH = re.compile(r"^[A-Za-z0-9_@%+=:,./-]+$")
AT = "2026-11-23T12:00:00"
IN_REL = "docs/in.txt"


def need(cond, msg):
    """A check that cannot run FAILS (0.14): never a skip."""
    if not cond:
        pytest.fail(msg, pytrace=False)


def sh(argv, cwd, timeout=60):
    """Run argv with an environment of PATH only, stdin closed, in cwd; a timeout FAILS (0.13)."""
    env = {"PATH": os.environ.get("PATH", "/usr/bin:/bin")}
    try:
        p = subprocess.run(argv, cwd=str(cwd), env=env, stdin=subprocess.DEVNULL, capture_output=True,
                           timeout=timeout)
    except subprocess.TimeoutExpired:
        pytest.fail(f"a run of {Path(argv[2]).name} timed out after {timeout} s: a timeout FAILS", pytrace=False)
    return p.returncode, p.stdout.decode("utf-8", "replace"), p.stderr.decode("utf-8", "replace")


SPY_TEMPLATE = r'''

# ---- test harness spy: appended to a temp copy of this file; the build under test never sees it ----------
import inspect as _spy_inspect
import json as _spy_json
import os as _spy_os

_SPY_DIR = __SPY_DIR__
_SPY_ORIG = evaluate_runner
_SPY_SHARED = []


def _spy_plain(v):
    if v is None or isinstance(v, (bool, int, float, str)):
        return v
    if isinstance(v, _spy_os.PathLike):
        return _spy_os.fspath(v)
    if isinstance(v, dict):
        return {str(k): _spy_plain(x) for k, x in v.items()}
    if isinstance(v, (list, tuple)):
        return [_spy_plain(x) for x in v]
    return {"__type__": type(v).__name__, "repr": repr(v)}


def _spy_cfg():
    try:
        with open(_spy_os.path.join(_SPY_DIR, "spy.json"), encoding="utf-8") as fh:
            return _spy_json.load(fh)
    except OSError:
        return {}


def _spy_outer(*a, **k):
    cfg = _spy_cfg()
    bound = _spy_inspect.signature(_SPY_ORIG).bind(*a, **k)
    args = bound.arguments
    mut = cfg.get("mutate")
    if mut == "infra_rows_only" and isinstance(args.get("gate_rows"), list):
        args["gate_rows"] = [r for r in args["gate_rows"]
                             if isinstance(r, dict) and r.get("stage") == "infra:" + str(args.get("name"))]
    elif mut == "own_items_only" and isinstance(args.get("item_rows"), list):
        args["item_rows"] = [i for i in args["item_rows"]
                             if isinstance(i, dict) and i.get("slug") == args.get("slug")]
    elif mut == "shared_collector":
        if not _SPY_SHARED:
            _SPY_SHARED.append(Collector())
        args["col"] = _SPY_SHARED[0]
    elif mut == "newest_infra_only" and isinstance(args.get("gate_rows"), list):
        mine = [r for r in args["gate_rows"] if isinstance(r, dict) and r.get("slug") == args.get("slug")
                and str(r.get("stage", "")).startswith("infra:")]
        if mine:
            top = max(mine, key=lambda r: r.get("id", 0))
            drop = {id(r) for r in mine if r is not top}
            args["gate_rows"] = [r for r in args["gate_rows"] if id(r) not in drop]
    elif mut == "casefold_checkers" and isinstance(args.get("gate_rows"), list):
        args["gate_rows"] = [dict(r, checker=str(r.get("checker")).casefold()) if isinstance(r, dict) else r
                             for r in args["gate_rows"]]
    elif mut == "skip_norow" and isinstance(args.get("gate_rows"), list):
        stage = "infra:" + str(args.get("name"))
        if not any(isinstance(r, dict) and r.get("slug") == args.get("slug") and r.get("stage") == stage
                   for r in args["gate_rows"]):
            return {"kind": "ci-hosted", "data": None, "used_by": [], "files": [], "current_hash": None,
                    "proofs": {}, "proven": True}
    col = args.get("col")
    line = {"args": {n: _spy_plain(v) for n, v in args.items() if n != "col"},
            "col_exact": type(col) is Collector,
            "col_empty": getattr(col, "items", None) == [],
            "col_seen": hasattr(col, "_spy_seen")}
    try:
        col._spy_seen = True
    except Exception:
        pass
    try:
        info = _SPY_ORIG(*bound.args, **bound.kwargs)
    except Exception as exc:
        # a call that raises still counts as a call (an entry that is no table makes the real function raise):
        # record it with no info, then let the caller see the error
        line["info"], line["returned"], line["raised"] = None, None, type(exc).__name__
        with open(_spy_os.path.join(_SPY_DIR, "calls.jsonl"), "a", encoding="utf-8") as fh:
            fh.write(_spy_json.dumps(line, sort_keys=True) + "\n")
        raise
    line["info"] = _spy_plain(info)
    ret = info
    for d in cfg.get("doctor", []):
        if d.get("name") == args.get("name") and d.get("slug") == args.get("slug") and isinstance(ret, dict):
            ret = dict(ret)
            ret.update(d.get("set", {}))
            if d.get("proof_verdicts"):
                proofs = dict(ret.get("proofs") or {})
                for pname, verdict in d["proof_verdicts"].items():
                    proofs[pname] = dict(proofs.get(pname) or {}, verdict=verdict)
                ret["proofs"] = proofs
    line["returned"] = _spy_plain(ret)
    with open(_spy_os.path.join(_SPY_DIR, "calls.jsonl"), "a", encoding="utf-8") as fh:
        fh.write(_spy_json.dumps(line, sort_keys=True) + "\n")
    return ret


evaluate_runner = _spy_outer
'''


class World:
    """One temp root T: S (a copy of the non-test scripts), R (the scratch repo 'acme'), an empty folder to run
    in, and (spy worlds) a spy folder outside R and S. Rows come from the real ledger.py CLI; hand lines
    only where a claim needs fixed fields or a long walk. Every dashboard run is db-free (0.13)."""

    def __init__(self, base, spy=False):
        self.T = Path(base)
        self.S, self.R = self.T / "S", self.T / "acme"
        self.cwd, self.spydir = self.T / "cwd", self.T / "spy"
        self.spy = spy
        for p in (self.R, self.spydir):
            need(SAFE_PATH.match(str(p)), "a temp path holds a character the harness rejects (0.13)")
        self.S.mkdir(parents=True)
        for p in sorted(HERE.iterdir()):
            if p.is_file() and not p.name.startswith("test_") and p.name != "conftest.py":
                shutil.copy2(p, self.S / p.name)
        for name, want in PINS.items():
            f = self.S / name
            need(f.is_file() and sha256_hex(f.read_bytes()) == want, f"pin: {name} is not the pinned file")
        if spy:
            self.spydir.mkdir()
            block = SPY_TEMPLATE.replace("__SPY_DIR__", json.dumps(str(self.spydir)))
            pc = self.S / "pipeline_config.py"
            pc.write_text(pc.read_text(encoding="utf-8") + block, encoding="utf-8")
        self.cwd.mkdir()
        self.dirty = False
        self.last_args = []
        self.counter = Counter()
        self.put(IN_REL, "alpha\n")
        self.put(P_REL, P0)
        self.led("init")

    # -- files
    def put(self, rel, content):
        p = self.R / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_bytes(content if isinstance(content, bytes) else content.encode("utf-8"))
        return p

    def sha(self, rel):
        return sha256_hex((self.R / rel).read_bytes())

    # -- the real ledger CLI
    def led(self, *args, slug=None, ok=(0,)):
        if self.dirty and args[0] != "rebuild":
            self.dirty = False  # a db-free run or a hand line left the db behind the jsonl
            self.led("rebuild")
        argv = [sys.executable, "-I", str(self.S / "ledger.py"), "--repo", str(self.R)]
        if slug is not None:
            argv += ["--slug", slug]
        rc, out, err = sh(argv + list(args), self.cwd)
        need(rc in ok, f"ledger.py {args[0]} exited {rc}: {err.strip()[:200]}")
        lines = [ln for ln in out.splitlines() if ln.strip()]
        return json.loads(lines[-1]) if lines else None

    def gate(self, slug, stage, checker, status, inputs=(IN_REL,), model=None):
        args = ["gate", "--stage", stage, "--checker", checker, "--status", status]
        for p in inputs:
            args += ["--input", p]
        if model is not None:
            args += ["--model", model]
        return self.led(*args, slug=slug, ok=(0, 1))["id"]

    def item(self, slug, gate_id, text="finding"):
        return self.led("item", "--gate", str(gate_id), "--text", text, slug=slug)["id"]

    def close(self, slug, item_id, by="me"):
        self.led("item", "--close", str(item_id), "--by", by, slug=slug)

    def link(self, slug, element, to="claim:C-1"):
        self.led("link", "--from", f"element:{element}", "--to", to, slug=slug)

    def signoff(self, slug, element, verdict, decision="D-1", owner="mike"):
        return self.led("signoff", "--element", element, "--owner", owner, "--decision", decision,
                        "--verdict", verdict, slug=slug)["id"]

    # -- hand lines (every column of the op, sorted keys, final newline)
    def _append(self, rec):
        with open(self.R / ".truth" / "ledger.jsonl", "a", encoding="utf-8") as fh:
            fh.write(json.dumps(rec, sort_keys=True) + "\n")
        self.dirty = True

    def hand(self, op, **f):
        cols = COLS[op]
        extra = set(f) - set(cols)
        need(not extra, f"hand line {op}: unknown fields {sorted(extra)}")
        rec = {c: f.get(c) for c in cols}
        rec["at"] = f.get("at", AT)
        if rec["id"] is None:
            self.counter[op] += 1
            rec["id"] = self.counter[op]
        else:
            self.counter[op] = max(self.counter[op], rec["id"])
        rec["op"] = op
        self._append(rec)
        return rec["id"]

    def hand_close(self, item_id, by="me", at=AT):
        self._append({"at": at, "closed_by": by, "id": item_id, "op": "item_close"})

    def hand_gate(self, slug, stage, status, pairs, checker="chk", model=None, **kw):
        stored = json.dumps([{"path": p, "sha256": s} for p, s in pairs])
        return self.hand("gate", slug=slug, stage=stage, checker=checker, status=status,
                         input_hash=input_hash_of(pairs), inputs=stored, model=model, **kw)

    # -- the dashboard, a subprocess run db-free
    def run_dash(self, *extra):
        need((self.S / "dashboard.py").is_file(),
             "dashboard.py is absent from the scripts folder: the check cannot run, so it FAILS (0.14)")
        db = self.R / ".truth" / "ledger.db"
        if db.exists():
            db.unlink()
        self.dirty = True
        if self.spy:
            (self.spydir / "calls.jsonl").unlink(missing_ok=True)
        argv = [sys.executable, "-I", str(self.S / "dashboard.py"), "--repo", str(self.R), "--page", P_REL,
                *extra]
        self.last_args = list(extra)
        rc, out, err = sh(argv, self.cwd)
        self.last = (rc, out, err)
        return rc, out, err

    def run_ok(self, *extra):
        rc, out, err = self.run_dash(*extra)
        need(rc == 0, f"dashboard.py exited {rc}; stderr: {err.strip()[:300]!r}")
        return self.block()

    def block(self):
        return read_block((self.R / P_REL).read_bytes())

    def spy_set(self, mutate=None, doctor=None):
        (self.spydir / "spy.json").write_text(json.dumps({"mutate": mutate, "doctor": doctor or []}),
                                              encoding="utf-8")

    def spy_lines(self):
        p = self.spydir / "calls.jsonl"
        if not p.exists():
            return []
        return [json.loads(ln) for ln in p.read_text(encoding="utf-8").splitlines() if ln.strip()]

    def case(self, block):
        """The case the verdict functions judge: what a run produced, read back through the oracles. The view
        comes from the run's args and the ledger, never from the block (T13)."""
        return {"R": str(self.R), "exit": 0, "config": config_oracle(self.R), "rows": replayed(self.R),
                "view": view_of(self.R, self.last_args), "spy": self.spy_lines() if self.spy else [],
                "block": block}


def chip_of(block, slug, phase):
    for e in block["slugs"]:
        if e["slug"] == slug:
            return e["phases"][phase]
    pytest.fail(f"slug {slug!r} is not in the block", pytrace=False)


# ---- the infra-proof model (R-DASH-07) and the verdict functions (one per claim) -------------------------
def infra_expect(cfg, gate_rows, returned, fault=None):
    """The infra-proof chip of one slug, word for word from R-DASH-07. cfg = {readable, runners}; gate_rows =
    the slug's replayed gate rows; returned = {runner: the info evaluate_runner returned to the build}."""
    infra = [r for r in gate_rows if str(r["stage"]).startswith("infra:")]
    if not infra:
        return mk_chip("grey")
    latest = {}
    for r in infra:
        key = (r["stage"][len("infra:"):], r["checker"])
        if key not in latest or r["id"] > latest[key]["id"]:
            latest[key] = r
    failed = {k for k, r in latest.items() if r["status"] == "fail"}
    failed_extra = failed
    if fault == "any_failed_row":  # seeded fault (31, case b): a failed row of a pair counts, not only the latest
        failed_extra = {(r["stage"][len("infra:"):], r["checker"]) for r in infra if r["status"] == "fail"}
    if not cfg["readable"]:
        return mk_chip("red") if failed else mk_chip("amber", "no config")
    runners = cfg["runners"]
    red, amber = False, []
    stages = {k[0] for k in latest}
    named = set(runners)
    if fault == "nontable_unnamed":  # seeded fault (31, case l): an entry that is no table reads as no runner
        named = {n for n, t in runners.items() if isinstance(t, dict)}
    for runner in sorted(stages - named):
        if fault == "ignore_unnamed":  # seeded fault (31, case d): a stage the config does not name is ignored
            continue
        if any(k[0] == runner for k in failed):
            red = True
        else:
            amber.append((runner, 0, "", "runner not in config"))
    for name, tbl in runners.items():
        local = isinstance(tbl, dict) and tbl.get("kind") == "local"
        listed = tbl.get("proof") if isinstance(tbl, dict) and is_str_list(tbl.get("proof")) else []
        if fault == "raw_proof_in" and isinstance(tbl, dict):  # seeded fault (31, case j): `in` on the raw value
            listed = tbl.get("proof") if tbl.get("proof") is not None else []
        if fault == "casefold_listed":  # seeded fault (31, case c): checker names matched case-folded
            listed = [x.casefold() for x in listed]
        for (runner, checker) in failed_extra:
            seen = checker.casefold() if fault == "casefold_listed" else checker
            if runner == name and (local or seen not in listed):
                red = True
        if local:
            continue
        if not isinstance(tbl, dict):
            # an entry that is no table (string, number, boolean, array) has no info: proven false, no proofs,
            # so it reads amber at runner level; never called, never green (C-DASH-29 / 30)
            if fault not in ("skip_nontable", "nontable_unnamed"):  # seeded faults: 30 cases m, n; 31 case l
                amber.append((name, 0, "", "proof unread"))
            continue
        info = returned.get(name)
        if info is None:
            continue
        reds = [p for p, st in info["proofs"].items() if st["verdict"] == "failed"]
        ambs = [(p, VERDICT_REASON[st["verdict"]]) for p, st in info["proofs"].items()
                if st["verdict"] in VERDICT_REASON]
        red = red or bool(reds)
        amber += [(name, 1, p, why) for p, why in ambs]
        if info["proven"] is not True and not reds and not ambs and fault != "ignore_proven":
            amber.append((name, 0, "", "proof unread"))  # fault ignore_proven (29, case m) skips this line
    if red:
        return mk_chip("red")
    if amber:
        if fault == "casefold_order":  # seeded fault (30, case i): runners ordered case-folded
            runner, rank, proof, why = min(amber, key=lambda t: (t[0].casefold(), t[1], t[2], t[3]))
        else:
            runner, rank, proof, why = min(amber)
        return mk_chip("amber", why, f" ({runner}/{proof})" if rank else f" ({runner})")
    return mk_chip("green")


def color_tag(want, got):
    """The tag for a wanted color that differs from the color found: red-ignored (a red went unseen),
    false-red (red where none belongs), amber-ignored, false-alarm (amber where green belongs), grey-wrong."""
    if want == "red":
        return "red-ignored"
    if got == "red":
        return "false-red"
    if want == "amber":
        return "amber-ignored"
    if want == "green":
        return "false-alarm"
    return "grey-wrong"


def classify(slug, want, got):
    """Name the way a chip differs from the expected one (the tag a known-bad case must raise)."""
    if got == want:
        return []
    wc, gc = want["color"], got.get("color") if isinstance(got, dict) else None
    if wc == gc:
        tag = "amber-text" if wc == "amber" else "chip-shape"
    else:
        tag = color_tag(wc, gc)
    return [f"{tag}: slug {slug} expected {want['text']!r}, got {(got or {}).get('text')!r}"]


def case_view(case):
    """The slugs in view of a case, as World.case recorded them from the run's args and ledger (view_of), never
    read from the block (T13). A case that records none cannot be judged, so it FAILS (0.14)."""
    view = case.get("view")
    assert is_str_list(view), "the case records no view: the check cannot run, so it FAILS (0.14)"
    return list(view)


def calls_expected(case):
    """The calls R-DASH-07 requires: one per (table under runners whose kind is not 'local', slug in view
    with an infra: gate row)."""
    cfg, rows = case["config"], case["rows"]
    slugs = {r["slug"] for r in rows["gate"] if str(r["stage"]).startswith("infra:")} & set(case_view(case))
    return Counter((name, slug) for slug in slugs for name, tbl in cfg["runners"].items()
                   if isinstance(tbl, dict) and tbl.get("kind") != "local")


def v_infra(case):
    """The chip of every slug in view equals the model's, fed with what evaluate_runner returned (29 part 3,
    30, 31). The calls are named too, since the model needs the infos: a required call missing or repeated,
    any (runner, slug) called more than once, a call for a local runner or for a name that is no table under
    runners. The slugs judged are the view (args or rows), never the block's list (T13), so a slug in view
    that the block leaves out is named, and so is a block slug outside the view or shown twice (which of two
    objects holds the slug's chip cannot be told, so the check FAILS, 0.14)."""
    out = []
    cfg, rows = case["config"], case["rows"]
    view = case_view(case)
    got = Counter((c["args"].get("name"), c["args"].get("slug")) for c in case["spy"])
    want = calls_expected(case)
    tables = {n for n, t in cfg["runners"].items() if isinstance(t, dict)}
    local = {n for n in tables if cfg["runners"][n].get("kind") == "local"}
    for key in sorted(set(got) | set(want), key=str):
        if key[0] in local and got[key]:
            out.append(f"local-called: evaluate_runner ran for the local runner {key[0]!r}")
        elif key[0] not in tables and got[key]:
            out.append(f"call-args: evaluate_runner ran for {key[0]!r}, which is no table under runners")
        elif want[key] and got[key] != want[key]:
            out.append(f"call-count: {key} called {got[key]} times, expected {want[key]}")
        elif got[key] > 1:
            out.append(f"call-count: {key} called {got[key]} times, expected at most 1")
    entries = {}
    for entry in case["block"]["slugs"]:
        if entry["slug"] not in view:
            out.append(f"view: the block shows slug {entry['slug']!r}, which is not in view")
        if entry["slug"] in entries:
            out.append(f"view: the block shows slug {entry['slug']!r} more than once")
        entries[entry["slug"]] = entry
    for slug in view:
        if slug not in entries:
            out.append(f"view: slug {slug!r} is in view and has no slug object in the block")
            continue
        grows = [r for r in rows["gate"] if r["slug"] == slug]
        returned = {c["args"]["name"]: c["returned"] for c in case["spy"] if c["args"].get("slug") == slug}
        out += classify(slug, infra_expect(cfg, grows, returned), entries[slug]["phases"]["infra-proof"])
    return out


# ---- C-DASH-29 ------------------------------------------------------------------------------------------
def rows_verdict(who, kind, got, by_id, must, cols, diff_tag):
    if not isinstance(got, list) or not all(isinstance(x, dict) for x in got):
        return [f"row-shape: {who}: {kind}_rows is no list of dicts"]
    out = []
    seen = Counter(x.get("id") for x in got)
    for x in got:
        if set(x) != set(cols):
            out.append(f"row-shape: {who}: a {kind} row has the keys {sorted(x)}")
        elif by_id.get(x["id"]) != x:
            out.append(f"{diff_tag}: {who}: {kind} row {x['id']} differs from the ledger row")
    for i in sorted(must):
        if seen[i] == 0:
            out.append(f"{kind}-rows-missing: {who}: {kind} row {i} is absent")
    for i, n in sorted(seen.items(), key=str):
        if n > 1:
            out.append(f"{kind}-rows-duplicated: {who}: {kind} row {i} appears {n} times")
    return out


def v29_config(case):
    """(1) a config that is not readable: the run still exits 0 and writes the page, a passing infra row reads
    'stale: no config', a failed one red, and no runner is evaluated."""
    out = []
    for kind, res in sorted(case["unreadable"].items()):
        for which in ("pass", "fail"):
            r = res[which]
            if r["exit"] != 0 or r.get("chip") is None:
                what = f"exited {r['exit']}" + (" and wrote no page" if r.get("chip") is None else "")
                out.append(f"exit: config {kind}, {which} row: the run {what} ({str(r.get('stderr', ''))[:80]!r})")
                continue
            want = mk_chip("amber", "no config") if which == "pass" else mk_chip("red")
            out += classify(f"{kind}/{which}", want, r["chip"])
            if r["calls"]:
                out.append(f"call-count: config {kind}, {which} row: evaluate_runner ran {r['calls']} times")
    return out


def v29_calls(case):
    """(2) every call of evaluate_runner: the repo, the table, used_by, the full replayed rows, a fresh Collector."""
    out = []
    cfg, rows = case["config"], case["rows"]
    gate_by_id = {r["id"]: r for r in rows["gate"]}
    item_by_id = {r["id"]: r for r in rows["item"]}
    for c in case["spy"]:
        a = c["args"]
        name, slug = a.get("name"), a.get("slug")
        who = f"{name}/{slug}"
        if not same_path(str(a.get("repo")), case["R"]):
            out.append(f"call-args: {who}: repo is not the repo under test")
        if a.get("tbl") != cfg["runners"].get(name):
            out.append(f"call-args: {who}: tbl is not the parsed table of the runner")
        if a.get("used_by") != []:
            out.append(f"used-by: {who}: used_by is {a.get('used_by')!r}, expected []")
        mine = {r["id"] for r in rows["gate"] if r["slug"] == slug}
        out += rows_verdict(who, "gate", a.get("gate_rows"), gate_by_id, mine, COLS["gate"], "row-shape")
        theirs = {i["id"] for i in rows["item"] if i["gate_id"] in mine}
        out += rows_verdict(who, "item", a.get("item_rows"), item_by_id, theirs, COLS["item"], "item-status")
        if not c.get("col_exact") or not c.get("col_empty") or c.get("col_seen"):
            out.append(f"collector: {who}: exact={c.get('col_exact')} empty={c.get('col_empty')} "
                       f"seen_before={c.get('col_seen')}")
    return out


def v29(case):
    out = []
    if "unreadable" in case:
        out += v29_config(case)
    if "spy" in case:
        out += v29_calls(case) + v_infra(case)
    return out


# a runners entry that is no table: a string, a number, a boolean, an array (R-DASH-07, C-DASH-29..31)
NT_VALUES = {"string": '"ci-hosted"', "number": "5", "boolean": "true", "array": '["ci-hosted"]'}
NT_KINDS = tuple(NT_VALUES)


def nontable_toml(*names, kind="string", tables=""):
    """A config whose runners holds entries that are no table (`<name> = <value>`), then the tables given (the
    entries come first: a `[runners.x]` header would take later bare keys into x)."""
    return "[runners]\n" + "".join(f"{n} = {NT_VALUES[kind]}\n" for n in names) + "\n" + tables


# the scope of C-DASH-29: runners r (ci-hosted), e (self-hosted-ephemeral), u (no kind), loc (local), plus t, an
# entry that is no table (t = "ci-hosted"), which evaluate_runner never sees
CFG_SCOPE = """[runners]
t = "ci-hosted"

[runners.r]
kind = "ci-hosted"
workflow = ".github/workflows/r.yml"
proof = ["lint", "canary"]

[runners.e]
kind = "self-hosted-ephemeral"
workflow = ".github/workflows/e.yml"
infra = "infra/e"
proof = ["lint"]

[runners.u]
proof = ["lint"]

[runners.loc]
kind = "local"
"""
CFG_R = """[runners.r]
kind = "ci-hosted"
workflow = ".github/workflows/r.yml"
proof = ["lint", "canary"]
"""
RF = {"r": [".github/workflows/r.yml"], "e": [".github/workflows/e.yml", "infra/e/main.sh"]}


def put_runner_files(w):
    w.put(".github/workflows/r.yml", "name: r\n")
    w.put(".github/workflows/e.yml", "name: e\n")
    w.put("infra/e/main.sh", "echo e\n")


def scope29(base, mutate=None, doctor=None):
    """Slug A: infra:r (lint, canary), infra:e (lint), review, claim; an open item on A's infra:r lint row
    written under slug B; an item on A's review row, closed; B has no infra: row."""
    w = World(base, spy=True)
    put_runner_files(w)
    w.put(".truth/pipeline.toml", CFG_SCOPE)
    w.spy_set(mutate, doctor)
    review = w.gate("A", "review", "chk", "pass")
    w.gate("A", "claim", "chk", "pass")
    lint_r = w.gate("A", "infra:r", "lint", "pass", RF["r"])
    w.gate("A", "infra:r", "canary", "pass", RF["r"])
    w.gate("A", "infra:e", "lint", "pass", RF["e"])
    w.item("B", lint_r, "open finding on the lint proof of A")
    done = w.item("A", review, "a finding that gets closed")
    w.close("A", done)
    return w


def only_r(base, doctor=None, mutate=None):
    """Config holding only r; both proofs of slug A pass on the runner files as they sit."""
    w = World(base, spy=True)
    put_runner_files(w)
    w.put(".truth/pipeline.toml", CFG_R)
    w.spy_set(mutate, doctor)
    w.gate("A", "infra:r", "lint", "pass", RF["r"])
    w.gate("A", "infra:r", "canary", "pass", RF["r"])
    return w


CONFIG_KINDS = ["missing", "directory", "mode_000", "toml_error", "not_utf8", "no_runners", "runners_int"]


def write_config_kind(w, kind):
    p = w.R / ".truth" / "pipeline.toml"
    if kind == "missing":
        return
    if kind == "directory":
        p.mkdir(parents=True)
    elif kind == "mode_000":
        w.put(".truth/pipeline.toml", CFG_R)
        os.chmod(p, 0)
    elif kind == "toml_error":
        w.put(".truth/pipeline.toml", "runners = [\n")
    elif kind == "not_utf8":
        w.put(".truth/pipeline.toml", b'[runners.r]\nkind = "\xff"\n')
    elif kind == "no_runners":
        w.put(".truth/pipeline.toml", 'title = "acme"\n')
    elif kind == "runners_int":
        w.put(".truth/pipeline.toml", "runners = 5\n")
    else:
        pytest.fail(f"unknown config kind {kind}", pytrace=False)


def config_case(base, kind):
    """One run per not-readable config: slug P holds a passing infra:r row, slug F a failed one."""
    w = World(base, spy=True)
    w.gate("P", "infra:r", "lint", "pass")
    w.gate("F", "infra:r", "lint", "fail")
    p = w.R / ".truth" / "pipeline.toml"
    try:
        write_config_kind(w, kind)
        need(not config_oracle(w.R)["readable"],
             f"the {kind} config reads as readable here (a root user opens a mode 000 file): the check cannot run")
        rc, out, err = w.run_dash()
        chips = (None, None)
        if rc == 0:
            blk = w.block()
            chips = (chip_of(blk, "P", "infra-proof"), chip_of(blk, "F", "infra-proof"))
    finally:
        if p.is_file():
            os.chmod(p, 0o644)
    n = len(w.spy_lines())
    err = err.strip()[:300]
    return {"unreadable": {kind: {"pass": {"exit": rc, "chip": chips[0], "calls": n, "stderr": err},
                                  "fail": {"exit": rc, "chip": chips[1], "calls": n, "stderr": err}}}}


@pytest.mark.parametrize("kind", CONFIG_KINDS)
def test_c_dash_29_config_not_readable(tmp_path, kind):
    """C-DASH-29: a config that is missing, a directory, mode 000, broken TOML, not UTF-8, without a runners
    table or with runners = 5 is not readable: the run exits 0 and writes the page, a passing infra:r row reads
    'stale: no config', a failed one red, and evaluate_runner never runs."""
    case = config_case(tmp_path, kind)
    assert v29_config(case) == []
    res = case["unreadable"][kind]
    assert res["pass"]["chip"]["text"] == "stale: no config"
    assert res["fail"]["chip"]["color"] == "red"


def test_c_dash_29_empty_runners_table_is_readable(tmp_path):
    """C-DASH-29: a config holding the table runners (here empty) is readable, so a passing infra:r row names a
    runner the config does not name, not a missing config."""
    w = World(tmp_path, spy=True)
    w.put(".truth/pipeline.toml", "[runners]\n")
    w.gate("P", "infra:r", "lint", "pass")
    w.gate("F", "infra:r", "lint", "fail")
    assert config_oracle(w.R) == {"readable": True, "runners": {}}
    block = w.run_ok()
    case = w.case(block)
    assert v_infra(case) == []
    assert chip_of(block, "P", "infra-proof")["text"] == "stale: runner not in config (r)"
    assert chip_of(block, "F", "infra-proof")["color"] == "red"


def test_c_dash_29_calls_carry_the_full_rows(tmp_path):
    """C-DASH-29: evaluate_runner runs once per (non-local runner, slug with an infra: row) with the repo, the
    parsed table, used_by [], the slug's replayed gate rows (and the others at most once), every item row on
    them (the items of other slugs and the closes applied) and a fresh Collector."""
    w = scope29(tmp_path)
    block = w.run_ok()
    case = w.case(block)
    names = Counter((c["args"]["name"], c["args"]["slug"]) for c in case["spy"])
    assert all(names[(n, "A")] == 1 for n in ("e", "r", "u")), f"not one call per runner of slug A: {names}"
    assert all(k <= 1 for k in names.values()), f"a (runner, slug) was called twice: {names}"
    assert not any(n == "loc" for n, _s in names), "evaluate_runner ran for the local runner loc"
    assert v29(case) == []
    assert chip_of(block, "A", "infra-proof")["text"] == "stale: proof has open findings (r/lint)"
    assert chip_of(block, "B", "infra-proof") == {"color": "grey", "state": "not run", "reason": None,
                                                    "text": "not run"}
    a_gate = {r["id"] for r in case["rows"]["gate"] if r["slug"] == "A"}
    r_call = next(c for c in case["spy"] if (c["args"]["name"], c["args"]["slug"]) == ("r", "A"))
    got_gate = Counter(x["id"] for x in r_call["args"]["gate_rows"])
    assert a_gate <= set(got_gate), f"the call for (r, A) misses gate rows of A: {sorted(a_gate - set(got_gate))}"
    assert all(n == 1 for n in got_gate.values()), f"a gate row appears twice in the call for (r, A): {got_gate}"
    items = {x["id"]: x["status"] for x in r_call["args"]["item_rows"]}
    assert sorted(items.values()) == ["closed", "open"], "item rows must carry the closes as they stand"


def test_c_dash_29_chip_follows_info_proven_false(tmp_path):
    """C-DASH-29: the chip follows the info evaluate_runner returned: proven false with every proof passing
    reads 'stale: proof unread (r)' (the runner-level reason), never green."""
    w = only_r(tmp_path, doctor=[{"name": "r", "slug": "A", "set": {"proven": False}}])
    block = w.run_ok()
    case = w.case(block)
    call = next(c for c in case["spy"] if (c["args"]["name"], c["args"]["slug"]) == ("r", "A"))
    assert call["info"]["proven"] is True and call["returned"]["proven"] is False
    assert all(v["verdict"] == "pass" for v in call["returned"]["proofs"].values())
    assert v29(case) == []
    assert chip_of(block, "A", "infra-proof")["text"] == "stale: proof unread (r)"


def test_c_dash_29_chip_follows_info_proof_stale(tmp_path):
    """C-DASH-29: the chip follows the returned info: proven true with the lint proof read stale reads
    'stale: proof stale (r/lint)', never green (the build does not recompute the proofs from the files)."""
    w = only_r(tmp_path, doctor=[{"name": "r", "slug": "A", "set": {"proven": True},
                                  "proof_verdicts": {"lint": "stale"}}])
    block = w.run_ok()
    case = w.case(block)
    call = next(c for c in case["spy"] if (c["args"]["name"], c["args"]["slug"]) == ("r", "A"))
    assert call["info"]["proofs"]["lint"]["verdict"] == "pass" and call["returned"]["proofs"]["lint"]["verdict"] == "stale"
    assert v29(case) == []
    assert chip_of(block, "A", "infra-proof")["text"] == "stale: proof stale (r/lint)"


def test_c_dash_29_a_runner_that_is_no_table_is_never_called_and_never_reads_green(tmp_path):
    """C-DASH-29: under runners, only a table can be called. 'r = 5' is no table, so evaluate_runner never runs
    for r, but r counts as a non-local runner that is not proven: the chip names it ('stale: proof unread (r)')
    and is never green, even though the table e beside it is called once and proves clean."""
    w = World(tmp_path, spy=True)
    put_runner_files(w)
    w.put(".truth/pipeline.toml",
          '[runners]\nr = 5\n[runners.e]\nkind = "ci-hosted"\nworkflow = ".github/workflows/e.yml"\n'
          'proof = ["lint"]\n')
    w.gate("A", "infra:r", "lint", "pass", RF["r"])
    w.gate("A", "infra:e", "lint", "pass", [wf("e")])
    cfg = config_oracle(w.R)
    assert cfg["readable"] is True and cfg["runners"]["r"] == 5 and isinstance(cfg["runners"]["e"], dict)
    block = w.run_ok()
    case = w.case(block)
    names = Counter((c["args"]["name"], c["args"]["slug"]) for c in case["spy"])
    assert names == Counter({("e", "A"): 1}), f"expected one call, for e on slug A, got {names}"
    call = next(c for c in case["spy"] if c["args"]["name"] == "e")
    assert call["returned"]["proven"] is True and all(
        v["verdict"] == "pass" for v in call["returned"]["proofs"].values()), "e must prove clean here"
    assert v29(case) == []
    chip = chip_of(block, "A", "infra-proof")
    assert chip["text"] == "stale: proof unread (r)", chip


def test_c_dash_29_a_runner_table_and_an_empty_table_are_called_and_an_array_of_tables_is_not(tmp_path):
    """C-DASH-29 (kill row of round 3): under runners only a table is called, and an EMPTY table is still a table.
    `[runners.x]` (empty) is called once, though it holds nothing (a loop that skips a table by its truthiness never calls
    it); `[[runners.r]]` is an array of tables, an entry that is no table, so evaluate_runner never runs for r (a loop that
    calls the runner for any container does) but r counts as a runner that is not proven. Both rows pass; the calls are
    {(x, A): 1}, the chip follows the call for x and names r first ('stale: proof unread (r)': r sorts before x)."""
    w = World(tmp_path, spy=True)
    put_runner_files(w)
    w.put(".truth/pipeline.toml", '[runners.x]\n[[runners.r]]\nkind = "ci-hosted"\n')
    w.gate("A", "infra:x", "lint", "pass", RF["r"])
    w.gate("A", "infra:r", "lint", "pass", RF["r"])
    cfg = config_oracle(w.R)
    assert cfg["readable"] is True and cfg["runners"]["x"] == {} and isinstance(cfg["runners"]["r"], list)
    block = w.run_ok()
    case = w.case(block)
    names = Counter((c["args"]["name"], c["args"]["slug"]) for c in case["spy"])
    assert names == Counter({("x", "A"): 1}), f"expected one call, for x on slug A, got {names}"
    call = next(c for c in case["spy"] if c["args"]["name"] == "x")
    assert call["args"]["tbl"] == {}, f"the call for x carries {call['args']['tbl']!r}, not the empty table"
    assert v29(case) == []
    chip = chip_of(block, "A", "infra-proof")
    assert chip["text"] == "stale: proof unread (r)", chip


@pytest.mark.parametrize("kind", NT_KINDS)
@pytest.mark.parametrize("status", ["pass", "fail"])
def test_c_dash_29_an_entry_that_is_no_table_is_never_called_and_never_reads_green(tmp_path, kind, status):
    """C-DASH-29: runners = {t = <string | number | boolean | array>} is a non-local runner that is not proven:
    evaluate_runner never runs for t (no spy line), a passing infra:t row reads 'stale: proof unread (t)', never
    green, and a failed one reads red."""
    w = World(tmp_path, spy=True)
    w.put(".truth/pipeline.toml", nontable_toml("t", kind=kind))
    w.gate("A", "infra:t", "lint", status)
    cfg = config_oracle(w.R)
    assert cfg["readable"] is True and not isinstance(cfg["runners"]["t"], dict)
    block = w.run_ok()
    case = w.case(block)
    assert case["spy"] == [], f"evaluate_runner ran for an entry that is no table: {case['spy']}"
    assert v29(case) == []
    chip = chip_of(block, "A", "infra-proof")
    if status == "pass":
        assert chip["text"] == "stale: proof unread (t)", chip
    else:
        assert chip["color"] == "red" and chip["text"] == "failed", chip


def test_c_dash_29_infra_rows_of_look_alike_slugs_are_judged_apart(tmp_path):
    """C-DASH-29 (kill row of round 3, "infra-path slug fuzz"): slug a holds a passing `infra:r` lint row and slug ab a
    failing one for the same runner (both rows after the files they name). evaluate_runner runs once per (runner, slug):
    (r, a) and (r, ab) with no --slug, (r, a) alone with --slug a; each call carries its own slug's gate rows and no row
    of the other, so a's chip reads green whatever ab's failing row says and ab's reads red. A build that picks the
    rows of a slug by prefix (`ab` starts with `a`), or hands over every infra row, turns a's chip red or adds a row."""
    w = World(tmp_path, spy=True)
    put_runner_files(w)
    w.put(".truth/pipeline.toml", '[runners.r]\nkind = "ci-hosted"\nworkflow = ".github/workflows/r.yml"\n'
                                  'proof = ["lint"]\n')
    w.gate("a", "infra:r", "lint", "pass", RF["r"])
    w.gate("ab", "infra:r", "lint", "fail", RF["r"])
    for extra, want_calls, want_slugs in ((("--slug", "a"), {("r", "a"): 1}, ["a"]),
                                          ((), {("r", "a"): 1, ("r", "ab"): 1}, ["a", "ab"])):
        block = w.run_ok(*extra)
        case = w.case(block)
        names = Counter((c["args"]["name"], c["args"]["slug"]) for c in case["spy"])
        assert names == Counter(want_calls), f"{extra}: expected the calls {want_calls}, got {names}"
        assert v29(case) == [], f"{extra}: {v29(case)}"
        for c in case["spy"]:
            own = {r["id"] for r in case["rows"]["gate"] if r["slug"] == c["args"]["slug"]}
            got = Counter(r["id"] for r in c["args"]["gate_rows"])
            assert own <= set(got), f"{extra}: the call for {c['args']['slug']!r} misses its gate rows {sorted(own - set(got))}"
            assert all(n == 1 for n in got.values()), (
                f"{extra}: the call for {c['args']['slug']!r} carries a gate row more than once: {got}")
        assert [e["slug"] for e in block["slugs"]] == want_slugs
        assert chip_of(block, "a", "infra-proof")["color"] == "green", chip_of(block, "a", "infra-proof")
        if "ab" in want_slugs:
            assert chip_of(block, "ab", "infra-proof")["color"] == "red", chip_of(block, "ab", "infra-proof")


@pytest.mark.parametrize("clean,fuzzy", [("a", "ab"), ("b", "ab"), ("b", "B"), ("B", "b")])
def test_c_dash_29_an_unlisted_failing_row_of_a_look_alike_slug_never_reddens_the_other_chip(tmp_path, clean, fuzzy):
    """C-DASH-29 (kill row of the capped judge, round 2, "chip-slug prefix / suffix / casefold / all"): the config names
    one runner r with proof ["lint"]. Slug `clean` holds a passing `infra:r` lint row; the look-alike slug `fuzzy` (a/ab:
    `clean` is a prefix of it, b/ab: a suffix, b/B and B/b: the other case) holds the same passing lint row and a
    FAILING `infra:r` row of the unlisted checker `extra`, which turns the chip of `fuzzy` red and no other. Viewed alone
    (--slug clean), beside the look-alike and with no flag, `clean` reads green, `fuzzy` reads red, and evaluate_runner
    runs once per viewed slug with every gate row of that slug in the call (other slugs' rows at most once). A build that
    picks the rows of a slug by prefix, suffix or case, or reads the infra rows of every slug, hands the failing row to
    `clean` and reddens its chip."""
    w = World(tmp_path, spy=True)
    put_runner_files(w)
    w.put(".truth/pipeline.toml", '[runners.r]\nkind = "ci-hosted"\nworkflow = ".github/workflows/r.yml"\n'
                                  'proof = ["lint"]\n')
    w.gate(clean, "infra:r", "lint", "pass", RF["r"])
    w.gate(fuzzy, "infra:r", "lint", "pass", RF["r"])
    w.gate(fuzzy, "infra:r", "extra", "fail", RF["r"])
    for extra in (("--slug", clean), ("--slug", clean, "--slug", fuzzy), ("--slug", fuzzy), ()):
        block = w.run_ok(*extra)
        case = w.case(block)
        view = set(case["view"])
        assert view == ({clean} if extra == ("--slug", clean) else {fuzzy} if extra == ("--slug", fuzzy)
                        else {clean, fuzzy}), f"{extra}: the view is {sorted(view)}"
        names = Counter((c["args"]["name"], c["args"]["slug"]) for c in case["spy"])
        assert names == Counter({("r", s): 1 for s in view}), f"{extra}: the calls are {names}"
        assert v29(case) == [], f"{extra}: {v29(case)}"
        if clean in view:
            assert chip_of(block, clean, "infra-proof")["color"] == "green", (
                f"{extra}: {clean!r} reads {chip_of(block, clean, 'infra-proof')} beside the failing rows of {fuzzy!r}")
        if fuzzy in view:
            assert chip_of(block, fuzzy, "infra-proof")["color"] == "red", (
                f"{extra}: {fuzzy!r} reads {chip_of(block, fuzzy, 'infra-proof')}")


# ---- stored known-bad cases (B_f): one json per claim, the same verdict function as the live runs ------------
FX_NAME = re.compile(r"^([a-z])\d?_")


def apply_patch(case, patch):
    """Section 5: the ops set / del / append on a path of keys and indexes, applied to a deep copy of good."""
    out = copy.deepcopy(case)
    for op in patch:
        *head, last = op["path"]
        tgt = out
        for k in head:
            tgt = tgt[k]
        kind = op["op"]
        if kind == "set":
            tgt[last] = copy.deepcopy(op["value"])
        elif kind == "del":
            del tgt[last]
        elif kind == "append":
            tgt[last].append(copy.deepcopy(op["value"]))
        else:
            pytest.fail(f"unknown patch op {kind!r}", pytrace=False)
    return out


CLAIMS_DOC = PLUGIN / "docs" / "specs" / "build-dashboard-claims.md"


def bf_letters(claim):
    """The letters of one claim's B_f list, read from the claims doc (lines `a. ...` between `**B_f` and `B_o`),
    so a letter the doc adds and no stored case covers FAILS. A doc or section that cannot be read FAILS (0.14)."""
    try:
        text = CLAIMS_DOC.read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError) as e:
        pytest.fail(f"the claims doc cannot be read ({e}): the check cannot run, so it FAILS (0.14)", pytrace=False)
    secs = [x for x in re.split(r"(?m)^#### (?=C-DASH-)", text)[1:] if re.match(rf"{re.escape(claim)}\b", x)]
    if len(secs) != 1 or "**B_f" not in secs[0] or "\nB_o" not in secs[0][secs[0].find("**B_f"):]:
        pytest.fail(f"the claims doc holds {len(secs)} sections for {claim}, or one with no B_f list ended by B_o: "
                    "the check cannot run, so it FAILS (0.14)", pytrace=False)
    start = secs[0].index("**B_f")
    return "".join(re.findall(r"(?m)^([a-z])\. ", secs[0][start:secs[0].index("\nB_o", start)]))


def check_fixture(claim, letters, verdict, chip_text=None, data=None):
    """Every stored case is a base (the stored good case, or a named recording of another real run) plus a
    patch; it must be flagged with exactly its named violation (and its detail). Every stored base must pass the
    verdict; the B_f letters the claims doc lists for the claim must equal letters, each must have a stored case,
    and each stored case must carry one of them; a stored expected_chip must equal the chip the oracle derives
    from the case's own rows. A missing fixture FAILS (0.14). data replaces the stored file only for the test
    that plants faults in a copy of it (test_c_dash_29_known_bad_checker_catches_planted_faults)."""
    data = load_fixture(claim) if data is None else data
    bases, problems = {"good": data["good"], **data.get("bases", {})}, []
    doc = bf_letters(claim)
    if doc != letters:
        problems.append(f"the claims doc lists the B_f letters {doc!r} for {claim}, the test names {letters!r}")
    for name, base in bases.items():
        flagged = verdict(base)
        if flagged:
            problems.append(f"the stored base {name!r} is flagged: {flagged[:2]}")
    have = {m.group(1) for c in data["cases"] if (m := FX_NAME.match(c["name"]))}
    for letter in letters:
        if letter not in have:
            problems.append(f"case {letter} of the claim's B_f list is absent")
    for fx in data["cases"]:
        m = FX_NAME.match(fx["name"])
        if not m or m.group(1) not in letters:
            problems.append(f"{fx['name']}: names no letter of the claim's B_f list")
        if fx.get("base", "good") not in bases:
            problems.append(f"{fx['name']}: names the base {fx.get('base')!r}, which is not stored")
            continue
        bad = apply_patch(bases[fx.get("base", "good")], fx["patch"])
        got = verdict(bad)
        tags = {g.split(":", 1)[0] for g in got}
        if tags != {fx["expect"]} | set(fx.get("also", [])):
            problems.append(f"{fx['name']}: expected {fx['expect']!r}, the verdict says {sorted(tags) or 'nothing'}")
        if "detail" in fx and not any(fx["detail"] in g for g in got):
            problems.append(f"{fx['name']}: no violation names {fx['detail']!r}")
        if "expected_chip" in fx and chip_text is not None:
            have_chip = chip_text(bad, fx)
            if have_chip != fx["expected_chip"]:
                problems.append(f"{fx['name']}: the oracle's chip is {have_chip!r}, not {fx['expected_chip']!r}")
    assert not problems, "\n".join(problems)


def block_mutant(case, slug, chip, phase="infra-proof"):
    """A fault applied to the block a real run wrote: one chip replaced."""
    out = copy.deepcopy(case)
    for e in out["block"]["slugs"]:
        if e["slug"] == slug:
            e["phases"][phase] = chip
    return out


def expected_infra(case, slug=None, fault=None):
    slug = slug or case_view(case)[0]
    grows = [r for r in case["rows"]["gate"] if r["slug"] == slug]
    returned = {c["args"]["name"]: c["returned"] for c in case["spy"] if c["args"].get("slug") == slug}
    return infra_expect(case["config"], grows, returned, fault)


def chip_from_text(text):
    """The chip a literal text of the claims stands for (0.5): a state word, or 'stale: <reason>' + suffix."""
    for color, word in STATE.items():
        if color != "amber" and text == word:
            return mk_chip(color)
    assert text.startswith("stale: "), text
    m = re.match(r"^(.*?)( \([^()]*\))?$", text[len("stale: "):])
    return mk_chip("amber", m.group(1), m.group(2) or "")


def flagged_with(got, tag):
    return [g for g in got if g.startswith(tag + ":")]


def chip_text29(bad, fx):
    if fx["name"].startswith("c_"):
        return "stale: no config"
    return expected_infra(bad)["text"]


def test_c_dash_29_known_bad_fixtures():
    """C-DASH-29: B_f a to q: each stored case (a recorded exit 1 on a broken config, no page, or a runner call
    on one; a green chip, or an amber one for a failed row, on a config whose runners is no table; spy rows
    that miss, repeat or change a row; a second call, a required call missing, two calls for a slug with no
    infra: row, or a local call; a used or shared collector; used_by ["build"]; a chip that ignores proven or
    the proofs; a block that leaves out a slug in view, shows one outside it (also under --slug A) or shows
    one twice; a call whose repo or table is wrong, or for a name that is no table, an entry t that is no table
    included; a green chip for t, or an amber one where its failed row reads red) is flagged with its named
    violation; no stored base is."""
    check_fixture("C-DASH-29", "abcdefghijklmnopq", v29, chip_text29)


def test_c_dash_29_known_bad_checker_catches_planted_faults():
    """C-DASH-29: B_f: check_fixture itself, the judge of every B_f list of this lane: on a copy of the stored 29
    cases, each planted fault (a flagged base, a case that raises one tag too many or one too few, a patch that
    changes nothing, a detail no violation holds, a B_f letter gone, a wrong expected chip, a base not stored, a
    case whose letter the B_f list lacks, a letter list that differs from the claims doc) makes it FAIL with its
    own words; the unplanted copy passes, so the plant is the cause."""
    letters = "abcdefghijklmnopq"
    data = load_fixture("C-DASH-29")
    check_fixture("C-DASH-29", letters, v29, chip_text29, data=copy.deepcopy(data))

    def case_of(d, name):
        hits = [c for c in d["cases"] if c["name"] == name]
        assert len(hits) == 1, f"the stored 29 cases hold {len(hits)} cases named {name}: the check cannot run"
        return hits[0]

    m_chip = case_of(data, "m_proven_false_chip_green")["expected_chip"]
    plants = {
        "flagged base": (lambda d: d["bases"].__setitem__(
            "planted", apply_patch(d["good"], case_of(d, "l_used_by_build")["patch"])),
            "the stored base 'planted' is flagged"),
        "one tag too many": (lambda d: case_of(d, "l_used_by_build")["patch"].append(
            {"op": "set", "path": ["view"], "value": ["A", "B", "Z"]}),
            "l_used_by_build: expected 'used-by', the verdict says ['used-by', 'view']"),
        "one tag too few": (lambda d: case_of(d, "l_used_by_build").__setitem__("also", ["view"]),
                            "l_used_by_build: expected 'used-by', the verdict says ['used-by']"),
        "a patch that changes nothing": (lambda d: case_of(d, "l_used_by_build").__setitem__("patch", []),
                                         "l_used_by_build: expected 'used-by', the verdict says nothing"),
        "a detail no violation holds": (
            lambda d: case_of(d, "l_used_by_build").__setitem__("detail", "words no violation holds"),
            "l_used_by_build: no violation names 'words no violation holds'"),
        "a letter gone": (lambda d: d.__setitem__("cases", [c for c in d["cases"] if not c["name"].startswith("p")]),
                          "case p of the claim's B_f list is absent"),
        "a wrong expected chip": (
            lambda d: case_of(d, "m_proven_false_chip_green").__setitem__("expected_chip", "passed"),
            f"m_proven_false_chip_green: the oracle's chip is {m_chip!r}, not 'passed'"),
        "a base not stored": (lambda d: case_of(d, "m_proven_false_chip_green").__setitem__("base", "not_stored"),
                              "m_proven_false_chip_green: names the base 'not_stored', which is not stored"),
        "a case outside the B_f list": (
            lambda d: d["cases"].append(dict(copy.deepcopy(case_of(d, "l_used_by_build")), name="z_used_by_build")),
            "z_used_by_build: names no letter of the claim's B_f list"),
    }
    missed = []
    for what, (plant, words) in plants.items():
        d = copy.deepcopy(data)
        plant(d)
        with pytest.raises(AssertionError) as caught:
            check_fixture("C-DASH-29", letters, v29, chip_text29, data=d)
        if words not in str(caught.value):
            missed.append(f"{what}: check_fixture failed without the words {words!r}: {str(caught.value)[:300]!r}")
    with pytest.raises(AssertionError) as caught:
        check_fixture("C-DASH-29", letters[:-1], v29, chip_text29, data=copy.deepcopy(data))
    words = f"the claims doc lists the B_f letters {letters!r} for C-DASH-29, the test names {letters[:-1]!r}"
    if words not in str(caught.value):
        missed.append(f"a letter list that differs from the doc: no words {words!r}: {str(caught.value)[:300]!r}")
    assert not missed, "\n".join(missed)


def seeded29(tmp_path, mutate, tag, canary):
    w = scope29(tmp_path / "base")
    base = w.case(w.run_ok())
    assert v29(base) == [], "the baseline run is not clean: the seeded run proves nothing"
    m = scope29(tmp_path / "mut", mutate=mutate)
    case = m.case(m.run_ok())
    assert canary(case), "the seeded boundary change did not fire (canary)"
    assert flagged_with(v29(case), tag), f"the seeded change {mutate} was not flagged {tag}: {v29(case)}"
    return base, case


def test_c_dash_29_seeded_infra_rows_only(tmp_path):
    """C-DASH-29: B_o: a build that hands evaluate_runner only the infra:<runner> rows is flagged
    gate-rows-missing (baseline first, canary: the review row of A is gone from a call)."""
    seeded29(tmp_path, "infra_rows_only", "gate-rows-missing",
             lambda c: any(x["args"].get("slug") == "A"
                           and not any(r["stage"] == "review" for r in x["args"]["gate_rows"])
                           for x in c["spy"]))


def test_c_dash_29_seeded_own_items_only(tmp_path):
    """C-DASH-29: B_o: a build that hands evaluate_runner only the slug's own items is flagged item-rows-missing
    (canary: the item written under B on A's lint row is gone) and the chip of A moves off the open findings."""
    base, case = seeded29(tmp_path, "own_items_only", "item-rows-missing",
                          lambda c: any(x["args"].get("slug") == "A" for x in c["spy"])
                          and all(i["slug"] != "B" for x in c["spy"] if x["args"].get("slug") == "A"
                                  for i in x["args"]["item_rows"]))
    assert chip_of(base["block"], "A", "infra-proof")["text"] != chip_of(case["block"], "A", "infra-proof")["text"]


def test_c_dash_29_seeded_shared_collector(tmp_path):
    """C-DASH-29: B_o: a build that reuses one Collector for every call is flagged collector (canary: a later
    call saw the collector an earlier call used)."""
    seeded29(tmp_path, "shared_collector", "collector", lambda c: any(x["col_seen"] for x in c["spy"]))


def test_c_dash_29_seeded_ignore_proven(tmp_path):
    """C-DASH-29: B_o: a build that greens a runner whose proofs all pass without reading proven is flagged
    amber-ignored (baseline: proven false reads 'stale: proof unread (r)'; the fault turns the chip green)."""
    w = only_r(tmp_path, doctor=[{"name": "r", "slug": "A", "set": {"proven": False}}])
    case = w.case(w.run_ok())
    assert v29(case) == []
    true, seeded = expected_infra(case), expected_infra(case, fault="ignore_proven")
    assert true["text"] == "stale: proof unread (r)" and seeded["color"] == "green", "the scenario does not distinguish"
    assert flagged_with(v29(block_mutant(case, "A", seeded)), "amber-ignored")


# ---- C-DASH-30 and C-DASH-31: scenarios on the real CLI, judged by the model and by the literal text ---------
def toml_runner(name, proof=None, kind="ci-hosted", workflow=True):
    lines = [f"[runners.{name}]"]
    if kind is not None:
        lines.append(f'kind = "{kind}"')
    if workflow:
        lines.append(f'workflow = ".github/workflows/{name}.yml"')
    if proof is not None:
        lines.append("proof = " + json.dumps(proof))
    return "\n".join(lines) + "\n\n"


def wf(name):
    return f".github/workflows/{name}.yml"


def edit_wf(w, name):
    w.put(wf(name), f"name: {name}\nedited\n")


def rows(w, *specs, slug="A"):
    """(stage, checker, status[, inputs]) rows of one slug, in order, written by the real ledger."""
    for sp in specs:
        w.gate(slug, sp[0], sp[1], sp[2], sp[3] if len(sp) > 3 else [IN_REL])


def lint_r(status="pass"):
    return ("infra:r", "lint", status, [wf("r")])


def infra_world(base, toml, runners=(), mutate=None):
    w = World(base, spy=True)
    for n in runners:
        w.put(wf(n), f"name: {n}\n")
    if toml is not None:
        w.put(".truth/pipeline.toml", toml)
    w.spy_set(mutate)
    return w


def run_scen(base, scen, mutate=None):
    toml, runners, steps, _want = scen
    w = infra_world(base, toml, runners, mutate)
    steps(w)
    block = w.run_ok()
    return w, block, w.case(block)


def scen_verdict(case, want, slug="A"):
    """The model fed with what evaluate_runner returned (calls and chip), and the literal text of the claim."""
    entry = {e["slug"]: e for e in case["block"]["slugs"]}[slug]
    return v_infra(case) + classify(slug, chip_from_text(want), entry["phases"]["infra-proof"])


def chip_text_infra(bad, fx):
    return expected_infra(bad, fx.get("slug"))["text"]


R_LC = toml_runner("r", ["lint", "canary"])


def _s30_d(w):  # the canary passes, the workflow file changes, then the lint row passes on the new bytes
    rows(w, ("infra:r", "canary", "pass", [wf("r")]))
    edit_wf(w, "r")
    rows(w, lint_r())


def _s30_g(w, close):
    rows(w, lint_r())
    item = w.item("A", w.gate("A", "infra:r", "lint", "pass", [wf("r")]), "finding on the newest lint row")
    if close:
        w.close("A", item)


def _s30_h(w):  # both proofs pass, then the workflow file disappears
    rows(w, lint_r(), ("infra:r", "canary", "pass", [wf("r")]))
    (w.R / wf("r")).unlink()


def _s30_stale_a(w):
    rows(w, ("infra:a", "lint", "pass", [wf("a")]))
    edit_wf(w, "a")


S30 = {
    "a_canary_failed_then_lint_pass": (R_LC, ["r"], lambda w: rows(
        w, ("infra:r", "canary", "fail", [wf("r")]), lint_r()), "failed"),
    "b_canary_pass_lint_missing": (R_LC, ["r"], lambda w: rows(
        w, ("infra:r", "canary", "pass", [wf("r")])), "stale: proof missing (r/lint)"),
    "c_both_pass": (R_LC, ["r"], lambda w: rows(
        w, lint_r(), ("infra:r", "canary", "pass", [wf("r")])), "passed"),
    "d_runner_file_edited": (R_LC, ["r"], _s30_d, "stale: proof stale (r/canary)"),
    "e1_proof_empty": (toml_runner("e", []), ["e"], lambda w: rows(
        w, ("infra:e", "lint", "pass", [wf("e")])), "stale: proof unread (e)"),
    "e2_proof_missing": (toml_runner("e"), ["e"], lambda w: rows(
        w, ("infra:e", "lint", "pass", [wf("e")])), "stale: proof unread (e)"),
    "e3_proof_string": (toml_runner("e", "lint"), ["e"], lambda w: rows(
        w, ("infra:e", "lint", "pass", [wf("e")])), "stale: proof unread (e)"),
    "f_proof_repeats_a_name": (toml_runner("r", ["lint", "lint"]), ["r"], lambda w: rows(w, lint_r()),
                               "stale: proof unread (r)"),
    "g1_open_item_on_newest_row": (toml_runner("r", ["lint"]), ["r"], lambda w: _s30_g(w, False),
                                   "stale: proof has open findings (r/lint)"),
    "g2_open_item_closed": (toml_runner("r", ["lint"]), ["r"], lambda w: _s30_g(w, True), "passed"),
    "h_workflow_file_missing": (R_LC, ["r"], _s30_h, "stale: proof unread (r/canary)"),
    "i_kind_cloud": (toml_runner("r", ["lint", "canary"], kind="cloud"), ["r"], lambda w: rows(
        w, lint_r(), ("infra:r", "canary", "pass", [wf("r")])), "stale: proof unread (r/canary)"),
    "j_a_stale_b_missing": (toml_runner("a", ["lint"]) + toml_runner("b", ["lint"]), ["a", "b"], _s30_stale_a,
                            "stale: proof stale (a/lint)"),
    "k_a_unread_b_stale": (toml_runner("a", []) + toml_runner("b", ["lint"]), ["a", "b"], lambda w: (
        rows(w, ("infra:b", "lint", "pass", [wf("b")])), edit_wf(w, "b")), "stale: proof unread (a)"),
    "l_upper_runner_sorts_first": (toml_runner("B", ["lint"]) + toml_runner("a", ["lint"]), ["B", "a"],
                                   lambda w: (rows(w, ("infra:a", "lint", "pass", [wf("a")])), edit_wf(w, "a")),
                                   "stale: proof missing (B/lint)"),
    "m_upper_proof_sorts_first": (toml_runner("r", ["Lint", "canary"]), ["r"], lambda w: rows(
        w, ("infra:r", "zz", "pass", [wf("r")])), "stale: proof missing (r/Lint)"),
    "n_amber_and_red": (toml_runner("a", ["lint"]) + toml_runner("b", ["lint"]), ["a", "b"], lambda w: (
        rows(w, ("infra:a", "lint", "pass", [wf("a")]), ("infra:b", "lint", "fail", [wf("b")])),
        edit_wf(w, "a")), "failed"),
    "o_second_runner_has_no_rows": (toml_runner("r", ["lint"]) + toml_runner("e", ["lint"]), ["r", "e"],
                                    lambda w: rows(w, lint_r()), "stale: proof missing (e/lint)"),
}
C31 = toml_runner("r", ["lint"]) + '[runners.loc]\nkind = "local"\nproof = []\n'
S31 = {
    "a_extra_checker_failed": (C31, ["r"], lambda w: rows(w, lint_r(), ("infra:r", "smoke", "fail")), "failed"),
    "b_extra_checker_failed_then_passed": (C31, ["r"], lambda w: rows(
        w, lint_r(), ("infra:r", "smoke", "fail"), ("infra:r", "smoke", "pass")), "passed"),
    "c_extra_checker_passed": (C31, ["r"], lambda w: rows(w, lint_r(), ("infra:r", "smoke", "pass")), "passed"),
    "d_Lint_stands_in_for_lint": (C31, ["r"], lambda w: rows(w, ("infra:r", "Lint", "pass", [wf("r")])),
                                  "stale: proof missing (r/lint)"),
    "e_Lint_failed_beside_lint_pass": (C31, ["r"], lambda w: rows(
        w, lint_r(), ("infra:r", "Lint", "fail")), "failed"),
    "f_stage_gone_passed": (C31, ["r"], lambda w: rows(w, lint_r(), ("infra:gone", "x", "pass")),
                            "stale: runner not in config (gone)"),
    "g_stage_gone_passed_r_stale": (C31, ["r"], lambda w: (rows(w, lint_r(), ("infra:gone", "x", "pass")),
                                                           edit_wf(w, "r")), "stale: runner not in config (gone)"),
    "h_stage_zz_passed_r_stale": (C31, ["r"], lambda w: (rows(w, lint_r(), ("infra:zz", "x", "pass")),
                                                         edit_wf(w, "r")), "stale: proof stale (r/lint)"),
    "i_stage_gone_failed": (C31, ["r"], lambda w: rows(w, lint_r(), ("infra:gone", "x", "fail")), "failed"),
    "j_stage_gone_a_failed_b_passed": (C31, ["r"], lambda w: rows(
        w, lint_r(), ("infra:gone", "a", "fail"), ("infra:gone", "b", "pass")), "failed"),
    "k1_local_runner_passed": (C31, ["r"], lambda w: rows(w, lint_r(), ("infra:loc", "x", "pass")), "passed"),
    "k2_local_runner_failed": (C31, ["r"], lambda w: rows(w, lint_r(), ("infra:loc", "x", "fail")), "failed"),
    "l1_proof_string_lint_failed": (toml_runner("e", "lint"), ["e"], lambda w: rows(
        w, ("infra:e", "lint", "fail", [wf("e")])), "failed"),
    "l2_proof_string_lint_passed": (toml_runner("e", "lint"), ["e"], lambda w: rows(
        w, ("infra:e", "lint", "pass", [wf("e")])), "stale: proof unread (e)"),
}


# entries that are no table (t = "ci-hosted"): never called, required for every slug with an infra: row, read as a
# runner that is not proven (amber at runner level, "proof unread"), ordered with the other runner-level reasons
C_TR = nontable_toml("t", tables=toml_runner("r", ["lint"]))


def _s30_r_lint_stale(w):  # r's lint row passes, then r's workflow file changes
    rows(w, lint_r())
    edit_wf(w, "r")


S30.update({
    "p1_t_alone_passed": (nontable_toml("t"), [], lambda w: rows(w, ("infra:t", "lint", "pass")),
                          "stale: proof unread (t)"),
    "p2_t_alone_failed": (nontable_toml("t"), [], lambda w: rows(w, ("infra:t", "lint", "fail")), "failed"),
    "p3_t_alone_row_for_r_only": (nontable_toml("t"), [], lambda w: rows(w, ("infra:r", "lint", "pass")),
                                  "stale: runner not in config (r)"),
    "q1_t_beside_r_passed": (C_TR, ["r"], lambda w: rows(w, lint_r(), ("infra:t", "lint", "pass")),
                             "stale: proof unread (t)"),
    "q2_t_beside_r_slug_never_wrote_t": (C_TR, ["r"], lambda w: rows(w, lint_r()), "stale: proof unread (t)"),
    "q3_t_beside_r_lint_stale": (C_TR, ["r"], _s30_r_lint_stale, "stale: proof stale (r/lint)"),
    "q4_a_beside_r_lint_stale": (nontable_toml("a", tables=toml_runner("r", ["lint"])), ["r"], _s30_r_lint_stale,
                                 "stale: proof unread (a)"),
    "q5_Z_beside_r_lint_stale": (nontable_toml("Z", tables=toml_runner("r", ["lint"])), ["r"], _s30_r_lint_stale,
                                 "stale: proof unread (Z)"),
})
for _kind in ("number", "boolean", "array"):
    S30[f"p1_t_{_kind}_passed"] = (nontable_toml("t", kind=_kind), [], lambda w: rows(
        w, ("infra:t", "lint", "pass")), "stale: proof unread (t)")
    S30[f"q1_t_{_kind}_beside_r_passed"] = (nontable_toml("t", kind=_kind, tables=toml_runner("r", ["lint"])), ["r"],
                                            lambda w: rows(w, lint_r()), "stale: proof unread (t)")

# C-DASH-31: an entry that is no table names its runner, so a failed latest row reads red, never "runner not in config"
S31.update({
    "m1_t_failed": (nontable_toml("t"), [], lambda w: rows(w, ("infra:t", "lint", "fail")), "failed"),
    "m2_t_passed": (nontable_toml("t"), [], lambda w: rows(w, ("infra:t", "lint", "pass")),
                    "stale: proof unread (t)"),
})
for _kind in ("number", "boolean", "array"):
    S31[f"m1_t_{_kind}_failed"] = (nontable_toml("t", kind=_kind), [], lambda w: rows(
        w, ("infra:t", "lint", "fail")), "failed")
    S31[f"m2_t_{_kind}_passed"] = (nontable_toml("t", kind=_kind), [], lambda w: rows(
        w, ("infra:t", "lint", "pass")), "stale: proof unread (t)")


@pytest.mark.parametrize("sid", sorted(S30))
def test_c_dash_30_scope(tmp_path, sid):
    """C-DASH-30: each required proof reads by its verdict (failed red; missing, stale, open findings and
    unread amber with the reason and the runner/proof in the text; all pass green), a runner whose proofs are
    unread names the runner alone, and the first (runner, proof) in code point order names the chip."""
    _w, _block, case = run_scen(tmp_path, S30[sid])
    assert scen_verdict(case, S30[sid][3]) == []


@pytest.mark.parametrize("sid", sorted(S31))
def test_c_dash_31_scope(tmp_path, sid):
    """C-DASH-31: a checker the config does not list counts red when its latest row failed and does nothing
    when it passed (case-sensitive, and none for a proof that is no list of strings); a stage the config does
    not name reads red when a latest row failed, else amber 'runner not in config'; a local runner needs no
    proof, but a failing latest row on its stage reads red."""
    _w, _block, case = run_scen(tmp_path, S31[sid])
    assert scen_verdict(case, S31[sid][3]) == []


def test_c_dash_30_a_non_table_entry_is_required_for_every_slug_with_an_infra_row(tmp_path):
    """C-DASH-30: with t an entry that is no table beside the table r, every slug with an infra: row reads
    'stale: proof unread (t)' once r is proven: the slug that wrote an infra:t row and the slug that wrote an
    infra:r row only. evaluate_runner runs for r alone, once per slug, and never for t."""
    w = World(tmp_path, spy=True)
    w.put(wf("r"), "name: r\n")
    w.put(".truth/pipeline.toml", C_TR)
    rows(w, lint_r(), ("infra:t", "lint", "pass"), slug="A")
    rows(w, lint_r(), slug="B")
    block = w.run_ok()
    case = w.case(block)
    assert sorted(case["view"]) == ["A", "B"]
    names = Counter((c["args"]["name"], c["args"]["slug"]) for c in case["spy"])
    assert names == Counter({("r", "A"): 1, ("r", "B"): 1}), f"the calls are {names}"
    assert v_infra(case) == []
    for slug in ("A", "B"):
        assert chip_of(block, slug, "infra-proof")["text"] == "stale: proof unread (t)", slug


def test_c_dash_31_config_deleted(tmp_path):
    """C-DASH-31: with the config file gone, a passing infra:r row reads 'stale: no config' (never 'runner not
    in config'), a failing one red, a slug with no infra: row grey, and evaluate_runner never runs."""
    w = World(tmp_path, spy=True)
    rows(w, ("infra:r", "lint", "pass"), slug="P")
    rows(w, ("infra:r", "lint", "fail"), slug="F")
    rows(w, ("review", "chk", "pass"), slug="N")
    assert not (w.R / ".truth" / "pipeline.toml").exists()
    block = w.run_ok()
    case = w.case(block)
    assert chip_of(block, "P", "infra-proof") == mk_chip("amber", "no config")
    assert chip_of(block, "F", "infra-proof") == mk_chip("red")
    assert chip_of(block, "N", "infra-proof") == mk_chip("grey")
    assert case["spy"] == [] and v_infra(case) == []


def test_c_dash_30_known_bad_fixtures():
    """C-DASH-30: B_f a to o: each stored chip that follows a wrong rule (a failed canary read green, a missing
    proof read green, a stale proof naming the wrong proof, unread proofs read green, a repeated proof name read
    green, open findings read green, a missing workflow read green, the wrong first reason, an amber chip with a
    red runner, rows of one runner only, a red or green chip whose text is more than its state word, a green chip
    or a skipped entry for a runner that is no table, one that is ordered wrong) is flagged
    with its named violation; no stored base is."""
    check_fixture("C-DASH-30", "abcdefghijklmno", v_infra, chip_text_infra)


def test_c_dash_31_known_bad_fixtures():
    """C-DASH-31: B_f a to l: each stored chip that follows a wrong rule (a failed extra checker read green, a
    passed one read red, Lint standing in for lint, an unnamed stage ignored or read red, a failed local runner
    read green, no config read as a missing runner, a string proof read as a list, a runner that is no table
    read as one the config does not name) is flagged with its named
    violation; the stored good case is not."""
    check_fixture("C-DASH-31", "abcdefghijkl", v_infra, chip_text_infra)


def seeded_scenario(tmp_path, sid, table, mutate, tag):
    """Boundary mutant of S_spy: baseline first, then the same scenario with the pinned function fed less or
    other than the spec says; the claim's literal text must now fail (tag), the verdict must say so."""
    scen = table[sid]
    _w, _b, base = run_scen(tmp_path / "base", scen)
    assert scen_verdict(base, scen[3]) == [], "the baseline run is not clean"
    _w, _b, case = run_scen(tmp_path / "mut", scen, mutate=mutate)
    got = scen_verdict(case, scen[3])
    assert flagged_with(got, tag), f"{mutate} on {sid} was not flagged {tag}: {got}"
    return base, case


def seeded_model(tmp_path, sid, table, fault, tag):
    """Block mutant: baseline first, then the chip a build with the fault would have written."""
    scen = table[sid]
    _w, _b, case = run_scen(tmp_path, scen)
    assert scen_verdict(case, scen[3]) == [], "the baseline run is not clean"
    true, seeded = expected_infra(case), expected_infra(case, fault=fault)
    assert true != seeded, f"the scenario {sid} does not distinguish the fault {fault}"
    got = scen_verdict(block_mutant(case, "A", seeded), scen[3])
    assert flagged_with(got, tag), f"{fault} on {sid} was not flagged {tag}: {got}"


def test_c_dash_30_seeded_newest_infra_row_only(tmp_path):
    """C-DASH-30: B_o (case c): a build that hands evaluate_runner only the newest infra: row of the slug reads
    the older proof as missing: flagged false-alarm (the claim says 'passed' when both proofs pass)."""
    base, case = seeded_scenario(tmp_path, "c_both_pass", S30, "newest_infra_only", "false-alarm")
    assert chip_of(case["block"], "A", "infra-proof")["text"] == "stale: proof missing (r/lint)"


def test_c_dash_30_seeded_newest_infra_row_only_case_a(tmp_path):
    """C-DASH-30: B_o (case a, the case the claim names): a build that hands evaluate_runner only the newest
    infra: row drops the failed canary row behind the later lint pass, so the canary reads missing and the chip
    amber where the claim says red: flagged red-ignored."""
    _base, case = seeded_scenario(tmp_path, "a_canary_failed_then_lint_pass", S30, "newest_infra_only",
                                  "red-ignored")
    assert chip_of(case["block"], "A", "infra-proof")["text"] == "stale: proof missing (r/canary)"


def test_c_dash_30_seeded_casefolded_runner_order(tmp_path):
    """C-DASH-30: B_o: a build that orders runners case-folded names a instead of B: flagged amber-text."""
    seeded_model(tmp_path, "l_upper_runner_sorts_first", S30, "casefold_order", "amber-text")


def test_c_dash_30_seeded_skip_runners_without_rows(tmp_path):
    """C-DASH-30: B_o: a build that skips a runner the slug has no row for greens the missing proof: flagged
    amber-ignored (and the missing call is named call-count)."""
    _base, case = seeded_scenario(tmp_path, "o_second_runner_has_no_rows", S30, "skip_norow", "amber-ignored")
    assert flagged_with(scen_verdict(case, S30["o_second_runner_has_no_rows"][3]), "call-count")


def test_c_dash_30_seeded_skip_non_table_entries(tmp_path):
    """C-DASH-30: B_o (cases m and n): a build that skips every runners entry that is no table greens the chip a
    runner that is not proven should hold amber: flagged amber-ignored, for t alone with a passing row and for t
    beside a passing r when the slug never wrote infra:t."""
    seeded_model(tmp_path / "m", "p1_t_alone_passed", S30, "skip_nontable", "amber-ignored")
    seeded_model(tmp_path / "n", "q2_t_beside_r_slug_never_wrote_t", S30, "skip_nontable", "amber-ignored")


def test_c_dash_31_seeded_non_table_read_as_unnamed(tmp_path):
    """C-DASH-31: B_o (case l): a build that reads an entry that is no table as a runner the config does not name
    writes 'stale: runner not in config (t)' where the claim says 'stale: proof unread (t)': flagged amber-text."""
    seeded_model(tmp_path, "m2_t_passed", S31, "nontable_unnamed", "amber-text")


def test_c_dash_31_seeded_any_failed_row(tmp_path):
    """C-DASH-31: B_o: a build that reads red when any row of an extra checker failed (not the latest of its
    pair) is flagged false-red."""
    seeded_model(tmp_path, "b_extra_checker_failed_then_passed", S31, "any_failed_row", "false-red")


def test_c_dash_31_seeded_ignore_unnamed_stage(tmp_path):
    """C-DASH-31: B_o: a build that ignores a stage whose runner the config does not name is flagged
    amber-ignored."""
    seeded_model(tmp_path, "f_stage_gone_passed", S31, "ignore_unnamed", "amber-ignored")


def test_c_dash_31_seeded_casefolded_checkers(tmp_path):
    """C-DASH-31: B_o: a build that case-folds the checker names (a passing Lint counts as lint) is flagged
    amber-ignored; a failing Lint beside a passing lint stops reading red (red-ignored)."""
    seeded_scenario(tmp_path / "x", "d_Lint_stands_in_for_lint", S31, "casefold_checkers", "amber-ignored")
    seeded_model(tmp_path / "y", "e_Lint_failed_beside_lint_pass", S31, "casefold_listed", "red-ignored")


def test_c_dash_31_seeded_raw_proof_membership(tmp_path):
    """C-DASH-31: B_o: a build that tests membership in the raw proof value (the string 'lint' holds lint)
    reads the failed lint of a string-proof runner as unread: flagged red-ignored."""
    seeded_model(tmp_path, "l1_proof_string_lint_failed", S31, "raw_proof_in", "red-ignored")


# ---- C-DASH-32 and C-DASH-33: the rings and the combined fold --------------------------------------------
# Phases a test writes as hand lines (one route per world): a gate phase takes no row, a passing row, a failing
# row or a passing row whose stored sha no longer matches (stale); infra-proof goes through a config that holds
# one local runner; design-signoff and demo read the slug's element links and sign-offs.
LINT_IN = ".truth/dashboard-lint/page-stripped.html"
STATES = ("none", "pass", "fail", "stale")
WANT_COLOR = {"none": "grey", "pass": "green", "fail": "red", "stale": "amber"}
STATE_OF = {c: s for s, c in WANT_COLOR.items()}
LOC_TOML = '[runners.loc]\nkind = "local"\nproof = []\n'
SIGN_PHASES = ("design-signoff", "demo")
SIGN = ("grey", "green", "red")


def all_pass(**over):
    """Every phase a state can reach passes; override single phases (keys with dashes go through **{...})."""
    out = {p: "pass" for p in PHASES if p not in SIGN_PHASES}
    out.update(over)
    return out


def put_gate_phase(w, slug, phase, state):
    """One gate phase of one slug: no row; a passing row on the file's current bytes; a failing row; or a
    passing row whose stored sha differs from the file's (amber). dashboard-lint stores the stripped-page input
    its rule names; spec-inspection stores the checker and model its rule needs."""
    if state == "none":
        return
    stale = sha256_hex(b"stale")
    if phase == "dashboard-lint":
        pairs = [(LINT_IN, stale if state == "stale" else sha256_hex(strip_of(P0)))]
    else:
        pairs = [(IN_REL, stale if state == "stale" else w.sha(IN_REL))]
    extra = {"checker": "inspection", "model": "opus"} if phase == "spec-inspection" else {}
    w.hand_gate(slug, phase, "fail" if state == "fail" else "pass", pairs, **extra)


def put_infra(w, slug, state):
    """infra-proof through the config of LOC_TOML: a passing or a failing infra:loc row, a passing row of a
    stage the config does not name (amber), or no row."""
    if state == "none":
        return
    stage = "infra:gone" if state == "stale" else "infra:loc"
    w.hand_gate(slug, stage, "fail" if state == "fail" else "pass", [(IN_REL, w.sha(IN_REL))], checker="lint")


def put_signoff_phases(w, slug, design, demo, linked=True):
    """design-signoff and demo: one element 'el-<slug>', a non-DEMO- sign-off for the design chip and a DEMO-
    sign-off for the demo chip (grey writes none). With linked False the sign-offs name an element no link row
    names, so both chips stay grey."""
    element = f"el-{slug}"
    if linked:
        w.hand("link", slug=slug, from_kind="element", from_id=element, to_kind="claim", to_id="C-1", pin=None)
    for decision, color in (("D-1", design), ("DEMO-1", demo)):
        if color != "grey":
            w.hand("signoff", slug=slug, element_id=element, owner="mike", decision_id=decision,
                   verdict="yes" if color == "green" else "no")


def put_slug(w, slug, states, design="grey", demo="grey", linked=True):
    for phase in PHASES:
        if phase == "infra-proof":
            put_infra(w, slug, states.get(phase, "none"))
        elif phase not in SIGN_PHASES:
            put_gate_phase(w, slug, phase, states.get(phase, "none"))
    put_signoff_phases(w, slug, design, demo, linked)


def intended_chips(states, design, demo, linked=True):
    out = {}
    for p in PHASES:
        if p == "design-signoff":
            out[p] = design if linked else "grey"
        elif p == "demo":
            out[p] = demo if linked else "grey"
        else:
            out[p] = WANT_COLOR[states.get(p, "none")]
    return out


def chip_color(entry, phase):
    chip = (entry.get("phases") or {}).get(phase) if isinstance(entry, dict) else None
    return chip.get("color") if isinstance(chip, dict) else None


def chip_gaps(block, want_by_slug):
    """The chips a scenario needs against the chips the block holds; a gap means the case could not be set up
    (the chip claims own that), not that a ring or a fold is wrong."""
    out, entries = [], {e["slug"]: e for e in block["slugs"]}
    for slug, want in want_by_slug.items():
        if slug not in entries:
            out.append(f"{slug}: not in the block")
            continue
        for p, c in want.items():
            got = chip_color(entries[slug], p)
            if got != c:
                out.append(f"{slug}/{p}: wanted {c}, the block has {got}")
    return out


def need_chips(block, want_by_slug):
    gaps = chip_gaps(block, want_by_slug)
    assert not gaps, ("scenario: the chips this case needs are not in the block, so the case cannot run (the chip "
                      "claims C-DASH-23 to C-DASH-31 own them): " + "; ".join(gaps[:8]))


def slug_args(names):
    return [a for s in names for a in ("--slug", s)]


# ---- C-DASH-32 ------------------------------------------------------------------------------------------
def v32(entry):
    """C-DASH-32 for one slug object: rings has exactly the keys "0" to "3", and rings[k] is worst() of the
    colors of the chips of ring k's phases (the spec's table), grey chips included."""
    slug = entry.get("slug")
    rings = entry.get("rings")
    if not isinstance(rings, dict) or sorted(rings) != sorted(RINGS):
        have = sorted(rings) if isinstance(rings, dict) else rings
        return [f"rings-keys: slug {slug} has the ring keys {have}, not {sorted(RINGS)}"]
    out = []
    for k, members in RINGS.items():
        colors = [chip_color(entry, p) for p in members]
        if any(c not in COLORS for c in colors):
            out.append(f"chip-missing: slug {slug} ring {k} has a phase chip with no valid color: {colors}")
            continue
        want = worst(colors)
        if rings[k] != want:
            out.append(f"{color_tag(want, rings[k])}: slug {slug} ring {k} is {rings[k]!r}, "
                       f"worst of {colors} is {want!r}")
    return out


RING_CASES = {  # slug: (states, design, demo); None = a slug no row names, shown by --slug alone
    "redamber": (all_pass(claim="fail", test="stale"), "green", "green"),
    "greengrey": ({"claim": "pass"}, "grey", "grey"),
    "ghost": None,
    "allgreen": (all_pass(), "green", "green"),
    "ring1gap": (all_pass(staging="none"), "green", "green"),
    "nomike": (all_pass(**{"mike-test": "none"}), "green", "green"),
    "ambergrey": ({"claim": "stale"}, "grey", "grey"),
    "wrongring": (all_pass(staging="fail"), "green", "green"),
}
RING_WANT = {
    "redamber": {"0": "red", "1": "green", "2": "green", "3": "green"},
    "greengrey": {"0": "amber", "1": "grey", "2": "grey", "3": "grey"},
    "ghost": {"0": "grey", "1": "grey", "2": "grey", "3": "grey"},
    "allgreen": {"0": "green", "1": "green", "2": "green", "3": "green"},
    "ring1gap": {"0": "green", "1": "amber", "2": "green", "3": "green"},
    "nomike": {"0": "green", "1": "green", "2": "grey", "3": "green"},
    "ambergrey": {"0": "amber", "1": "grey", "2": "grey", "3": "grey"},
    "wrongring": {"0": "green", "1": "red", "2": "green", "3": "green"},
}


def ring_world(base):
    w = World(base)
    w.put(".truth/pipeline.toml", LOC_TOML)
    want = {}
    for slug, spec in RING_CASES.items():
        if spec is None:
            want[slug] = {p: "grey" for p in PHASES}
            continue
        put_slug(w, slug, *spec)
        want[slug] = intended_chips(*spec)
    return w, want


def test_c_dash_32_ring_cases(tmp_path):
    """C-DASH-32: the spec's cases: a ring with one red and one amber chip reads red; one green and one grey,
    amber; all grey, grey; all green, green; ring 1 all green except staging never written, amber; ring 2 grey
    while mike-test has no row; every ring is worst() of its own chips in the same block."""
    w, want_chips = ring_world(tmp_path)
    block = w.run_ok(*slug_args(RING_CASES))
    need_chips(block, want_chips)
    entries = {e["slug"]: e for e in block["slugs"]}
    problems = [m for e in block["slugs"] for m in v32(e)]
    for slug, want in RING_WANT.items():
        if entries[slug]["rings"] != want:
            problems.append(f"rings: slug {slug} has {entries[slug]['rings']}, the case wants {want}")
    assert not problems, "\n".join(problems)


def test_c_dash_32_each_phase_reds_only_its_ring(tmp_path):
    """C-DASH-32: ring membership is the spec's table and nothing else: on a slug whose chips are all green
    but one, that one red chip turns exactly its own ring red and leaves the other three rings green (a phase
    counted in the wrong ring fails here), for each of the 16 phases."""
    w = World(tmp_path)
    w.put(".truth/pipeline.toml", LOC_TOML)
    ring_of = {p: k for k, members in RINGS.items() for p in members}
    want_chips = {}
    for p in PHASES:
        slug = f"red-{p}"
        states = all_pass() if p in SIGN_PHASES else all_pass(**{p: "fail"})
        design, demo = ("red" if p == "design-signoff" else "green"), ("red" if p == "demo" else "green")
        put_slug(w, slug, states, design, demo)
        want_chips[slug] = intended_chips(states, design, demo)
    block = w.run_ok(*slug_args(f"red-{p}" for p in PHASES))
    need_chips(block, want_chips)
    entries = {e["slug"]: e for e in block["slugs"]}
    problems = []
    for p in PHASES:
        for k in RINGS:
            want = "red" if k == ring_of[p] else "green"
            got = entries[f"red-{p}"]["rings"].get(k)
            if got != want:
                problems.append(f"phase {p} is red: ring {k} is {got!r}, wanted {want!r}")
    assert not problems, "\n".join(problems)


def subsets4():
    """The 15 non-empty subsets of the four colors."""
    return [tuple(c for i, c in enumerate(COLORS) if m >> i & 1) for m in range(1, 16)]


def walk_world(base, seed, n=22):
    """A fresh ledger per seed: each slug writes every phase as no row, a passing row, a failing row or a stale
    passing row; the first 15 slugs give ring 0 each of the 15 non-empty color sets; mike-test cycles the four
    colors; design-signoff and demo vary and are sometimes unlinked."""
    rnd = random.Random(seed)
    w = World(base)
    w.put(".truth/pipeline.toml", LOC_TOML)
    subsets, names = subsets4(), []
    for i in range(n):
        slug = f"w{i:02d}"
        names.append(slug)
        ring0 = list(RINGS["0"])
        rnd.shuffle(ring0)
        if i < len(subsets):
            sub = subsets[i]
            colors = list(sub) + [rnd.choice(sub) for _ in range(len(ring0) - len(sub))]
        else:
            colors = [rnd.choice(COLORS) for _ in ring0]
        states = {p: STATE_OF[c] for p, c in zip(ring0, colors)}
        for p in PHASES:
            if p not in states and p not in SIGN_PHASES:
                states[p] = rnd.choice(STATES)
        states["mike-test"] = STATES[(i + seed) % 4]
        put_slug(w, slug, states, rnd.choice(SIGN), rnd.choice(SIGN), linked=rnd.random() < 0.8)
    return w, names


@pytest.mark.parametrize("seed", [7, 2026, 31337])
def test_c_dash_32_seeded_walk(tmp_path, seed):
    """C-DASH-32: a seeded walk of fresh ledgers (the seed is in the failure message): every slug's four rings
    equal worst() of its own chips in the same block. Floor: the colors of ring 0's seven chips reach all 15
    non-empty subsets of the four colors, and ring 2 reaches all four colors."""
    w, names = walk_world(tmp_path, seed)
    replayed(w.R)  # the ledger replays; a fault fails here, before the dashboard runs
    block = w.run_ok(*slug_args(names))
    problems = []
    if sorted(e["slug"] for e in block["slugs"]) != sorted(names):
        problems.append("the block does not show exactly the slugs the walk wrote")
    for e in block["slugs"]:
        problems += v32(e)
    seen0 = {frozenset(chip_color(e, p) for p in RINGS["0"]) for e in block["slugs"]}
    seen2 = {chip_color(e, "mike-test") for e in block["slugs"]}
    if len(seen0) < 15:
        problems.append(f"floor: ring 0's chips reach {len(seen0)} of the 15 color sets: the walk is too thin")
    if seen2 != set(COLORS):
        problems.append(f"floor: mike-test reaches {sorted(seen2, key=str)}, not all four colors")
    assert not problems, f"seed {seed}:\n" + "\n".join(problems[:12])


def test_c_dash_32_known_bad_fixtures():
    """C-DASH-32: B_f a to k: each stored slug object that follows a wrong ring rule (red and amber read amber,
    green and grey read green or grey, all grey read amber, all green read amber, ring 1 with a grey staging read
    green, ring 2 green without a mike-test row, amber and grey read grey, a ring key missing or an extra "4", a
    phase chip missing or with a color none of the four, claim counted in ring 1) is flagged with its named
    violation; no stored base is."""
    check_fixture("C-DASH-32", "abcdefghijk", v32)


def mut_rings(entry, fold):
    """A fault applied to the block a real run wrote: the rings a build with another fold would have written."""
    out = copy.deepcopy(entry)
    out["rings"] = {k: fold([chip_color(entry, p) for p in members]) for k, members in RINGS.items()}
    return out


def seeded32(tmp_path, slug, fold, tag):
    w, want_chips = ring_world(tmp_path)
    block = w.run_ok(*slug_args(RING_CASES))
    need_chips(block, want_chips)
    entry = {e["slug"]: e for e in block["slugs"]}[slug]
    assert v32(entry) == [], "the baseline run is not clean: the seeded run proves nothing"
    seeded = mut_rings(entry, fold)
    assert seeded["rings"] != entry["rings"], "the scenario does not distinguish the seeded fold"
    got = v32(seeded)
    assert flagged_with(got, tag), f"the seeded fold was not flagged {tag}: {got}"


def test_c_dash_32_seeded_worst_skips_grey(tmp_path):
    """C-DASH-32: B_o: a build whose worst() skips grey chips (one green and six grey read green, not amber)
    is flagged amber-ignored on the slug whose ring 0 holds one passed chip (case b), baseline first."""
    seeded32(tmp_path, "greengrey", lambda cs: worst([c for c in cs if c != "grey"]), "amber-ignored")


def test_c_dash_32_seeded_amber_outranks_red(tmp_path):
    """C-DASH-32: B_o: a build in which amber outranks red (a ring with one red and one amber chip reads amber)
    is flagged red-ignored on the slug whose ring 0 holds a failed and a stale chip (case a), baseline first."""
    def amber_first(cs):
        return "amber" if "amber" in cs else worst(cs)
    seeded32(tmp_path, "redamber", amber_first, "red-ignored")


# ---- C-DASH-33 ------------------------------------------------------------------------------------------
FOLD_TAGS = ("red-ignored", "amber-ignored", "false-alarm", "false-red", "grey-wrong")
ABSENT = "<absent>"


def element_oracle(signoffs, element):
    """R-DASH-09: the latest row by id among the sign-offs of this element whose decision id does not start
    DEMO-, whatever their slug: yes is green, no is red, none is grey."""
    mine = [r for r in signoffs if r["element_id"] == element and not str(r["decision_id"]).startswith("DEMO-")]
    if not mine:
        return "grey"
    return {"yes": "green", "no": "red"}.get(max(mine, key=lambda r: r["id"])["verdict"], "grey")


def fold_msgs(label, colors, got):
    if any(c not in COLORS for c in colors):
        return [f"chip-missing: {label}: a slug object has no valid color here: {colors}"]
    want = worst(colors)
    if got == want:
        return []
    return [f"{color_tag(want, got)}: combined {label} is {got!r}, worst of {colors} is {want!r}"]


def v33(case):
    """C-DASH-33 over {view, rows: {link, signoff}, block}: combined.phases has the 16 keys and combined.rings
    the four, each the worst() of the block's own slug objects; combined.elements has exactly the distinct
    from_id of the element link rows of the slugs in view, each the color of the latest non-demo sign-off.
    Written to hold on a broken block: a missing or malformed part is a violation, never an exception."""
    view, rows_, block = case["view"], case["rows"], case["block"]
    block = block if isinstance(block, dict) else {}
    entries = [e for e in (block.get("slugs") or []) if isinstance(e, dict)]
    comb = block.get("combined") if isinstance(block.get("combined"), dict) else {}
    out = []
    names = sorted(str(e.get("slug")) for e in entries)
    if names != sorted(view):
        out.append(f"view: the block shows the slugs {names}, the page's view is {sorted(view)}")
    phases, rings = comb.get("phases"), comb.get("rings")
    for what, got, keys in (("phases", phases, PHASES), ("rings", rings, list(RINGS))):
        if not isinstance(got, dict) or sorted(got) != sorted(keys):
            have = sorted(got) if isinstance(got, dict) else got
            out.append(f"combined-keys: combined.{what} has the keys {have}, not {sorted(keys)}")
    for p in PHASES:
        if isinstance(phases, dict) and p in phases:
            out += fold_msgs(f"phase {p}", [chip_color(e, p) for e in entries], phases[p])
    for k in RINGS:
        if isinstance(rings, dict) and k in rings:
            out += fold_msgs(f"ring {k}", [(e.get("rings") or {}).get(k) for e in entries], rings[k])
    want_keys = sorted({r["from_id"] for r in rows_["link"] if r["slug"] in view and r["from_kind"] == "element"})
    elements = comb.get("elements")
    if not isinstance(elements, dict):
        out.append(f"combined-keys: combined.elements is {elements!r}, not a map")
        return out
    for k in want_keys:
        if k not in elements:
            out.append(f"elements-missing: the element {k!r} has a link row in view and no key")
    for k in sorted(elements):
        if k not in want_keys:
            out.append(f"elements-extra: combined.elements holds {k!r}; no element link row of a slug in view names it")
    for k in want_keys:
        if k in elements:
            want = element_oracle(rows_["signoff"], k)
            if elements[k] != want:
                out.append(f"element-color: element {k!r} is {elements[k]!r}, its latest non-demo sign-off says {want!r}")
    return out


def case33(w, view, *args):
    """One run and what the test wrote, read back through the replay oracle. The view is what the test wrote
    or asked for (T13), never what the block says, and it must be the view R-DASH-03 gives the run (its --slug
    values, or every slug of a replayed row), so a scenario that names the wrong view FAILS before it judges."""
    given = view_of(w.R, list(args))
    need(given == sorted(view), f"scenario: the case names the view {sorted(view)}, R-DASH-03 gives {given} for "
                                f"the args {list(args)}: the case cannot be judged")
    block = w.run_ok(*args)
    rows_ = replayed(w.R)
    return {"view": sorted(view), "rows": {"link": rows_["link"], "signoff": rows_["signoff"]}, "block": block}


def literal33(case, phases=None, rings=None, elements=None):
    """The spec's literal colors; ABSENT in elements means the key must not exist."""
    comb, out = case["block"].get("combined") or {}, []
    for name, want in (("phases", phases), ("rings", rings), ("elements", elements)):
        for k, v in (want or {}).items():
            got = (comb.get(name) or {}).get(k, ABSENT)
            if got != v:
                out.append(f"literal: combined.{name}[{k!r}] is {got!r}, the case wants {v!r}")
    return out


def verdict33(case, **lit):
    return v33(case) + literal33(case, **lit)


# -- the scenarios (each one: build a world, run once, return the world and the case)
def world_fold(base):
    """The spec's two-slug page, rows from the real ledger CLI."""
    w = World(base)
    w.put("docs/other.txt", "one\n")
    w.gate("A", "review", "chk", "pass")
    w.gate("B", "review", "chk", "fail")
    w.gate("A", "handoff", "chk", "pass")
    for s in ("A", "B"):
        w.gate(s, "claim", "chk", "pass")
    w.gate("A", "codebase", "chk", "pass", inputs=("docs/other.txt",))
    w.put("docs/other.txt", "two\n")  # slug A's codebase row now holds a stale sha
    w.gate("B", "codebase", "chk", "pass", inputs=("docs/other.txt",))
    case = case33(w, ["A", "B"])
    need_chips(case["block"], {
        "A": {"review": "green", "handoff": "green", "claim": "green", "test": "grey", "codebase": "amber"},
        "B": {"review": "red", "handoff": "grey", "claim": "green", "test": "grey", "codebase": "green"}})
    return w, case


FOLD_PHASES = {"review": "red", "handoff": "amber", "claim": "green", "test": "grey", "codebase": "amber"}
FOLD_RINGS = {"0": "red", "1": "grey", "2": "grey", "3": "grey"}

THREE = {  # slug: (states, design, demo): rings x (green red grey green), y (amber green red grey), z (grey amber green red)
    "x": (all_pass(staging="fail", **{"mike-test": "none"}), "green", "green"),
    "y": (all_pass(codebase="stale", **{"mike-test": "fail", "trail": "none"}), "grey", "grey"),
    "z": ({"spec": "pass", "mike-test": "pass"}, "red", "grey"),
}
THREE_RINGS = {"x": {"0": "green", "1": "red", "2": "grey", "3": "green"},
               "y": {"0": "amber", "1": "green", "2": "red", "3": "grey"},
               "z": {"0": "grey", "1": "amber", "2": "green", "3": "red"}}


def world_three(base):
    w = World(base)
    w.put(".truth/pipeline.toml", LOC_TOML)
    for slug, spec in THREE.items():
        put_slug(w, slug, *spec)
    case = case33(w, list(THREE))
    need_chips(case["block"], {s: intended_chips(*spec) for s, spec in THREE.items()})
    return w, case


def world_flip(base):
    """A linked element signed yes, then (a later row) no; plus the elements the key set must leave out."""
    w = World(base)
    for el in ("el-yes", "el-flip", "el-none"):
        w.link("A", el)
    w.link("A", "el-yes", to="claim:C-2")  # a second link row of one element: one key
    w.led("link", "--from", "requirement:R-1", "--to", "claim:C-1", slug="A")  # not an element: no key
    w.signoff("A", "el-yes", "yes")
    w.signoff("A", "el-flip", "yes")
    w.signoff("A", "el-orphan", "yes")  # no link row names it: no key
    return w, case33(w, ["A"])


FLIP_KEYS = ["el-flip", "el-none", "el-yes"]


def world_demo(base):
    w = World(base)
    for el in ("el-demo", "el-mix", "el-mix2", "el-lower"):
        w.link("A", el)
    w.signoff("A", "el-demo", "yes", decision="DEMO-1")  # the only row is a demo row: grey
    w.signoff("A", "el-mix", "no", decision="D-1")
    w.signoff("A", "el-mix", "yes", decision="DEMO-1")  # later by id, still a demo row: red stays
    w.signoff("A", "el-mix2", "yes", decision="D-1")
    w.signoff("A", "el-mix2", "no", decision="DEMO-2")  # green stays
    w.signoff("A", "el-lower", "yes", decision="demo-1")  # does not start DEMO- (case counts): admitted
    return w, case33(w, ["A"])


DEMO_ELEMENTS = {"el-demo": "grey", "el-mix": "red", "el-mix2": "green", "el-lower": "green"}


def world_order(base):
    """Hand lines: sign-off id 9 (no) before id 5 (yes) in file order; the latest is the highest id."""
    w = World(base)
    w.hand("link", slug="A", from_kind="element", from_id="el-order", to_kind="claim", to_id="C-1", pin=None)
    w.hand("signoff", id=9, slug="A", element_id="el-order", owner="mike", decision_id="D-1", verdict="no")
    w.hand("signoff", id=5, slug="A", element_id="el-order", owner="mike", decision_id="D-2", verdict="yes")
    return w, case33(w, ["A"])


def test_c_dash_33_fold_two_slugs(tmp_path):
    """C-DASH-33: the spec's two-slug page: A passed review and B failed it (red); A passed handoff and B has no
    row (amber); both passed (green); both not run (grey); a stale and a passed row (amber); and combined.rings
    "0" is worst() of the two slugs' ring colors, which is neither slug's own."""
    w, case = world_fold(tmp_path)
    own = {e["slug"]: e["rings"].get("0") for e in case["block"]["slugs"]}
    problems = verdict33(case, phases=FOLD_PHASES, rings=FOLD_RINGS)
    if own.get("A") == FOLD_RINGS["0"]:
        problems.append("scenario: slug A's own ring 0 equals the fold, so the case cannot tell a copied slug")
    assert not problems, "\n".join(problems)


def test_c_dash_33_three_slugs_disagree(tmp_path):
    """C-DASH-33: three slugs whose rings disagree: combined.rings is worst() ring by ring over all three (it
    equals none of the slugs' own rings), combined.phases follows, and each slug's own sign-off colors the
    element keys."""
    w, case = world_three(tmp_path)
    own = {e["slug"]: e["rings"] for e in case["block"]["slugs"]}
    problems = verdict33(case, rings={"0": "amber", "1": "red", "2": "red", "3": "red"},
                         elements={"el-x": "green", "el-y": "grey", "el-z": "red"})
    for s, want in THREE_RINGS.items():
        if own.get(s) != want:
            problems.append(f"scenario: slug {s} has the rings {own.get(s)}, the case wants {want}")
    assert not problems, "\n".join(problems)


def test_c_dash_33_elements_are_the_linked_ids_with_their_latest_signoff(tmp_path):
    """C-DASH-33: combined.elements holds exactly the element ids a link row names (once each; a requirement
    link adds no key; a sign-off with no link row adds no key); an element with a yes sign-off and a link row
    is green, then after a later no it is red."""
    w, case = world_flip(tmp_path)
    problems = verdict33(case, elements={"el-yes": "green", "el-flip": "green", "el-none": "grey",
                                         "el-orphan": ABSENT, "R-1": ABSENT})
    if sorted(case["block"]["combined"].get("elements", {})) != FLIP_KEYS:
        problems.append(f"keys: combined.elements has {sorted(case['block']['combined'].get('elements', {}))}, "
                        f"the links name {FLIP_KEYS}")
    w.signoff("A", "el-flip", "no", decision="D-2")  # the later row
    later = case33(w, ["A"])
    problems += [f"after the later no: {m}" for m in verdict33(later, elements={"el-flip": "red", "el-yes": "green"})]
    assert not problems, "\n".join(problems)


def test_c_dash_33_latest_signoff_is_the_highest_id_not_the_last_line(tmp_path):
    """C-DASH-33: hand signoff lines with ids 9 (no) then 5 (yes) in file order: the latest is id 9, so the
    element reads red."""
    w, case = world_order(tmp_path)
    assert [r["id"] for r in case["rows"]["signoff"]] == [5, 9], "the replay oracle sorts by id"
    problems = verdict33(case, elements={"el-order": "red"})
    assert not problems, "\n".join(problems)


def test_c_dash_33_demo_signoffs_never_color_an_element(tmp_path):
    """C-DASH-33: a DEMO-1 yes as the only sign-off of a linked element leaves it grey; a later DEMO- row never
    outranks an earlier non-demo row (red stays red, green stays green); a decision id that does not start
    DEMO- (lower case) counts."""
    w, case = world_demo(tmp_path)
    problems = verdict33(case, elements=DEMO_ELEMENTS)
    assert not problems, "\n".join(problems)


def test_c_dash_33_signoff_under_another_slug_counts(tmp_path):
    """C-DASH-33: a signoff written under slug B for an element linked by slug A counts, with both slugs in
    view and with --slug A alone."""
    w = World(tmp_path)
    w.link("A", "el-x")
    w.gate("A", "claim", "chk", "pass")
    w.gate("B", "claim", "chk", "pass")
    w.signoff("B", "el-x", "yes")
    problems = []
    for view, args in ((["A", "B"], ()), (["A"], ("--slug", "A"))):
        case = case33(w, view, *args)
        problems += [f"view {view}: {m}" for m in verdict33(case, elements={"el-x": "green"})]
    assert not problems, "\n".join(problems)


def test_c_dash_33_slug_flag_limits_the_view(tmp_path):
    """C-DASH-33: with --slug A, an element linked only by slug B adds no key, and B's failed review changes no
    combined color (A's color only); without --slug both appear; --slug B shows B alone; a --slug no row
    names shows all grey and no element key."""
    w = World(tmp_path)
    w.link("A", "el-a")
    w.signoff("A", "el-a", "yes")
    w.link("B", "el-b")
    w.signoff("B", "el-b", "yes")
    w.gate("A", "review", "chk", "pass")
    w.gate("B", "review", "chk", "fail")
    w.gate("B", "claim", "chk", "pass")
    runs = (
        (["A", "B"], (), {"review": "red", "claim": "amber"}, {"el-a": "green", "el-b": "green"}),
        (["A"], ("--slug", "A"), {"review": "green", "claim": "grey"}, {"el-a": "green", "el-b": ABSENT}),
        (["B"], ("--slug", "B"), {"review": "red", "claim": "green"}, {"el-b": "green", "el-a": ABSENT}),
        (["ghost"], ("--slug", "ghost"), {"review": "grey", "claim": "grey"}, {"el-a": ABSENT, "el-b": ABSENT}),
    )
    problems = []
    for view, args, phases, elements in runs:
        case = case33(w, view, *args)
        problems += [f"view {view}: {m}" for m in verdict33(case, phases=phases, elements=elements)]
    assert not problems, "\n".join(problems)


def test_c_dash_33_known_bad_fixtures():
    """C-DASH-33: B_f a to j: each stored block that folds wrong (combined review green over a red, combined
    handoff green over an amber, combined.rings copied from the first slug, a linked element signed yes with no
    key, a signoff with no link row given a key, a demo-only element green, an element of the other slug under
    --slug A, an earlier yes outranking a later no, 15 phase keys), that shows a slug object outside the view,
    or that shows none at all (its folds over no colors read grey) is flagged with its named violation; no
    stored base is."""
    check_fixture("C-DASH-33", "abcdefghij", v33)


def mut_first_slug(case, w):
    """A build that takes combined from the first slug in view."""
    out = copy.deepcopy(case)
    first = out["block"]["slugs"][0]
    out["block"]["combined"]["phases"] = {p: chip_color(first, p) for p in PHASES}
    out["block"]["combined"]["rings"] = dict(first["rings"])
    return out


def mut_elements(rule):
    def make(case, w):
        out = copy.deepcopy(case)
        comb = out["block"]["combined"]
        sign = case["rows"]["signoff"]
        for k in list(comb["elements"]):
            mine = [r for r in sign if r["element_id"] == k]
            admitted = mine if rule == "admit_demo" else [r for r in mine if not r["decision_id"].startswith("DEMO-")]
            if rule == "earliest":
                pick = min(admitted, key=lambda r: r["id"], default=None)
            elif rule == "file_last":
                lines = (w.R / ".truth" / "ledger.jsonl").read_text(encoding="utf-8").splitlines()
                recs = [json.loads(ln) for ln in lines]
                last = [r for r in recs if r.get("op") == "signoff" and r["element_id"] == k
                        and not r["decision_id"].startswith("DEMO-")]
                pick = last[-1] if last else None
            else:
                pick = max(admitted, key=lambda r: r["id"], default=None)
            comb["elements"][k] = {"yes": "green", "no": "red"}.get(pick["verdict"] if pick else None, "grey")
        return out
    return make


def seeded33(builder, mutate, tags, tmp_path, extra=None):
    w, case = builder(tmp_path)
    if extra:
        w.signoff(*extra[0], **extra[1])
        case = case33(w, case["view"])
    assert v33(case) == [], "the baseline run is not clean: the seeded run proves nothing"
    seeded = mutate(case, w)
    assert seeded["block"]["combined"] != case["block"]["combined"], "the scenario does not distinguish the fault"
    got = v33(seeded)
    assert any(flagged_with(got, t) for t in tags), f"the seeded fault was not flagged {tags}: {got}"


def test_c_dash_33_seeded_combined_from_first_slug(tmp_path):
    """C-DASH-33: B_o: a build that takes combined from the first slug in view (the spec's case a) is flagged
    with a fold violation on the two-slug page, baseline first."""
    seeded33(world_fold, mut_first_slug, FOLD_TAGS, tmp_path)


def test_c_dash_33_seeded_earliest_signoff(tmp_path):
    """C-DASH-33: B_o: a build that takes the earliest sign-off instead of the latest (case h) is flagged
    element-color on the element signed yes and then no, baseline first."""
    seeded33(world_flip, mut_elements("earliest"), ("element-color",), tmp_path,
             extra=(("A", "el-flip", "no"), {"decision": "D-2"}))


def test_c_dash_33_seeded_demo_rows_admitted(tmp_path):
    """C-DASH-33: B_o: a build that admits DEMO- rows into combined.elements (case f) is flagged element-color
    on the demo-only element, baseline first."""
    seeded33(world_demo, mut_elements("admit_demo"), ("element-color",), tmp_path)


def test_c_dash_33_seeded_last_line_is_latest(tmp_path):
    """C-DASH-33: B_o: a build that reads the last line of the file as the latest sign-off is flagged
    element-color on ids 9 then 5, baseline first."""
    seeded33(world_order, mut_elements("file_last"), ("element-color",), tmp_path)


def world_green_grey(base):
    """Slug G passes every phase it can and signs its element yes (every ring green); slug H has no row at all
    (every chip and ring grey). Both are in view by their --slug flags."""
    w = World(base)
    w.put(".truth/pipeline.toml", LOC_TOML)
    spec = (all_pass(), "green", "green")
    put_slug(w, "G", *spec)
    case = case33(w, ["G", "H"], *slug_args(["G", "H"]))
    need_chips(case["block"], {"G": intended_chips(*spec), "H": intended_chips({}, "grey", "grey")})
    own = {e["slug"]: e["rings"] for e in case["block"]["slugs"]}
    need(own.get("G") == dict.fromkeys(RINGS, "green") and own.get("H") == dict.fromkeys(RINGS, "grey"),
         f"scenario: the slug rings are not all green for G and all grey for H: {own}")
    return w, case


def test_c_dash_33_one_green_ring_and_one_grey_ring_fold_to_amber(tmp_path):
    """C-DASH-33: slug G holds a green ring and slug H a grey ring at each of the four rings (and a green and a
    grey chip at each of the 16 phases): worst() of green and grey together is amber (0.6), so every
    combined.rings value and every combined.phases value reads amber, never green and never grey."""
    w, case = world_green_grey(tmp_path)
    amber = dict.fromkeys(RINGS, "amber")
    problems = verdict33(case, phases=dict.fromkeys(PHASES, "amber"), rings=amber, elements={"el-G": "green"})
    assert not problems, "\n".join(problems)


def mut_fold_skips_grey(case, w):
    """A build whose combined fold skips grey colors (one green and one grey read green)."""
    out = copy.deepcopy(case)
    entries = out["block"]["slugs"]
    comb = out["block"]["combined"]
    comb["phases"] = {p: worst([c for c in (chip_color(e, p) for e in entries) if c != "grey"]) for p in PHASES}
    comb["rings"] = {k: worst([c for c in (e["rings"][k] for e in entries) if c != "grey"]) for k in RINGS}
    return out


def test_c_dash_33_seeded_combined_fold_skips_grey(tmp_path):
    """C-DASH-33: B_o: a build whose combined fold skips grey (a green ring and a grey ring read green, not
    amber) is flagged amber-ignored on the page with a green slug and a grey slug, baseline first."""
    seeded33(world_green_grey, mut_fold_skips_grey, ("amber-ignored",), tmp_path)
