"""Tests for the build dashboard chips (truth-loop v2, build dashboard, lane "chips").

Claims: docs/specs/build-dashboard-claims.md, C-DASH-23 ... C-DASH-28 (the latest gate row of a slug and stage
decides a chip; a failed latest row is red, no row is grey; the five stale reasons of a stored input list; the
open findings reason; the inspection rule of spec-inspection; the age rule of dashboard-match and the
ledger_time that feeds it; the sign-off phases). Each test names its claim in its name (`test_c_dash_NN_*`) and
its docstring starts with the literal claim id.

Evidence floor (claims 0.1 to 0.14): every run is a separate `python3 -I` subprocess started in a fresh empty
cwd inside the temp root T, with an environment holding only PATH, stdin closed and a 60 s timeout (a timeout
FAILS). Rows come from the real `ledger.py` CLI; a hand line is `json.dumps(rec, sort_keys=True)` appended to
`.truth/ledger.jsonl`, and `ledger.py rebuild` runs before the next CLI write. Every test first asserts that
the eight pinned scripts of S (the temp copy of this folder, test modules left out) hash to their pins. The
oracle reads the ledger through `gate_phase.replay_record` (run in a child interpreter on S, so this process
imports no script) and its own sha256, strptime and sorting over the bytes it wrote; it never reads
`dashboard.py`.

Known-bad fixtures (claims section 5): `fixtures/known-bad-build-dashboard/<claim id>.chips.json`, one per
claim, shaped `{"claim": "<claim id>", "cases": [{"name": "a_...", ...}]}` with the case letters of the claim's
B_f list. A case stores the tree (`fs`), the ledger lines in file order (`ledger`), the chips a correct build
renders (`good`) and the chips the wrong build rendered (`bad`, plus `bad_ledger_time` or `bad_outcome` where
the wrong build got the ledger_time or the exit wrong). The verdict function must FAIL every stored `bad`
record, and only on the cells that differ. The `.chips.json` suffix and the file name of this module follow the
lane block of the task; the claim sections C-DASH-23 to C-DASH-28 name both, the Tests line of the claims names
this module, and only that line's fixture sentence and section 5 still name `<claim id>.json`. A test never
rewrites a fixture: `python3 test_build_dashboard_chips.py --regen <folder>` writes a fresh set from the scenario
functions below, and `test_c_dash_NN_fixture_current` compares that set with the stored files.

Starter copy (claims 0.3, the spec's preamble): each case a spec Pass/fail line names (`STARTER_CASES`) runs once
more in `test_c_dash_NN_starter` on a page copied from the starter, `skills/pipeline/templates/build-dashboard.html`
(the templates folder copied beside S, claims 0.1). A missing starter FAILS.

B_o (the seeded code variants of the claims) need a built `dashboard.py`; the mutation sweep plants them in a
temp copy of S and runs these same tests, which must turn red: C-DASH-23 takes the last line in file order
(case c) or reads red when any row of the stage failed (case b); C-DASH-24 sorts paths case-folded (case f),
hashes sorted lines (case j), accepts any list for reason 1 (the `"[1]"` case), tests reason 6 before the paths
(the two wrong-hash order cases), names the path normalized (the `./a.md` cases) or compares the hex case-folded
(the two upper-case cases); C-DASH-25 applies every close before any item (case d) or counts only the items of
the row's slug (case g); C-DASH-26 tests the model for truthiness only (case c) or strips spaces alone (case d);
C-DASH-27 rounds the hours (case c), parses with `datetime.fromisoformat` (case d), takes ledger_time from the
highest-id line (case h), reads only a two-digit hour (the one-digit-hour cases), or truncates toward zero, clamps
a negative age to 0 or takes its absolute value (the negative-age case); C-DASH-28 filters sign-offs by slug
(case h), makes design-signoff admit every row (case f) or folds the elements with worst() (case k).

Status today: `dashboard.py` does not exist (build step pending). Every test that runs it (`_scope`, `_starter`,
`_floor`, `_fixture_live`, `_age_table`) reads RED through the missing-script check (a missing script FAILS, never
skips); the `_starter` tests also lack the starter page, which the same build step writes.
The tests green today run no `dashboard.py`: the known-bad tests (`test_c_dash_NN_known_bad`) prove that the
verdict function says NO to every stored wrong block and YES to the correct one; the fixture-current tests
(`test_c_dash_NN_fixture_current`) run the real `ledger.py` only; `test_c_dash_23_verdict_checks_four_keys`,
`test_c_dash_27_oracle_age_table` and the two `_oracle_literal_cases` tests check the verdict function and the
oracle against the claims' literal chips.
"""
import copy
import hashlib
import json
import os
import re
import shutil
import stat
import subprocess
import sys
import tempfile
import time
from datetime import datetime, timedelta

import pytest

HERE = os.path.dirname(os.path.abspath(__file__))
PLUGIN = os.path.abspath(os.path.join(HERE, "..", "..", ".."))
FIX = os.path.join(PLUGIN, "fixtures", "known-bad-build-dashboard")
TIMEOUT = 60  # claims 0.1: a timeout FAILS
BASE_ENV = {"PATH": os.environ.get("PATH", "/usr/bin:/bin")}
PATH_RE = re.compile(r"^[A-Za-z0-9_@%+=:,./-]+$")
PAGE = "docs/design/build-dashboard.html"
STRIPPED = ".truth/dashboard-lint/page-stripped.html"
AT_FMT = "%Y-%m-%dT%H:%M:%S"

# claims 0.4 helpers: raw byte substrings, never imported from dashboard.py
BEGIN = b"<!-- build-dashboard:data:begin -->"
END = b"<!-- build-dashboard:data:end -->"
P0 = b"<!doctype html>\n<title>acme</title>\n<p>before</p>\n" + BEGIN + b"\n" + END + b"\n<p>after</p>\n"
# claims 0.3: the starter copy, the bytes of the plugin's starter page (R-DASH-15; the build step writes it)
TEMPLATES = os.path.join(PLUGIN, "skills", "pipeline", "templates")
TEMPLATE = os.path.join(TEMPLATES, "build-dashboard.html")

# claims 0.6
PHASES = ["design-signoff", "spec", "spec-inspection", "dashboard-match", "claim", "test", "review", "handoff",
          "build", "infra-proof", "codebase", "staging", "mike-test", "demo", "dashboard-lint", "trail"]
SIGNOFF_PHASES = ("design-signoff", "demo")
GATE13 = [p for p in PHASES if p not in ("design-signoff", "infra-proof", "demo")]
NONLINT12 = [p for p in GATE13 if p != "dashboard-lint"]

# pins 5 to 12 of the claims (section 0.1: the eight scripts S must hold, byte for byte)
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

A, B = "acme-a", "acme-b"  # the two slugs of every scenario (invented names)
BASE_AT = datetime(2026, 11, 20, 10, 0, 0)  # the `at` a fixture gives to every line the test did not date itself

KEEP = object()    # a hand-line field left to its default
ABSENT = object()  # a hand-line field left out of the line


def sha256_bytes(b):
    return hashlib.sha256(b).hexdigest()


def sha256_file(path):
    with open(path, "rb") as f:
        return sha256_bytes(f.read())


def assert_pins(folder):
    """Claims 0.1: the eight scripts of the folder hash to their pins (a missing or changed script FAILS)."""
    for name, pin in PINS.items():
        path = os.path.join(folder, name)
        if not os.path.isfile(path):
            raise AssertionError(f"the pinned script {name} is missing from the scripts folder")
        got = sha256_file(path)
        if got != pin:
            raise AssertionError(f"pin mismatch for {name}: {got}")


def need_dashboard():
    """A live test needs the build step's dashboard.py. A missing script FAILS here, before any world is built
    (claims 0.14: a check that cannot run FAILS, it never skips)."""
    assert_pins(HERE)
    if not os.path.isfile(os.path.join(HERE, "dashboard.py")):
        raise AssertionError("dashboard.py does not exist in the scripts folder (build step pending); "
                             "a check that cannot run FAILS, it never skips (claims 0.14)")


def starter_page():
    """Claims 0.3: the bytes of skills/pipeline/templates/build-dashboard.html. A missing starter FAILS (claims 0.14)."""
    if not os.path.isfile(TEMPLATE):
        raise AssertionError("the starter page skills/pipeline/templates/build-dashboard.html does not exist (build step "
                             "pending); a check that cannot run FAILS, it never skips (claims 0.14)")
    with open(TEMPLATE, "rb") as f:
        return f.read()


# ---- block helpers (claims 0.4) -------------------------------------------------------------------------------
def region(b):
    return b[b.index(BEGIN) + len(BEGIN):b.index(END)]


def strip(b):
    return b[:b.index(BEGIN) + len(BEGIN)] + b"\n" + b[b.index(END):]


def W(block):
    return b'\n<script type="application/json" id="build-data">' + block + b"</script>\n"


def read_block(b):
    assert b.count(BEGIN) == 1 and b.count(END) == 1, "the page must hold exactly one marker pair"
    assert b.index(BEGIN) < b.index(END), "BEGIN must come before END"
    reg = region(b)
    head, tail = W(b"")[:-len(b"</script>\n")], b"</script>\n"
    assert reg.startswith(head) and reg.endswith(tail), f"the data region is not W(block): {reg[:120]!r}"
    block = reg[len(head):-len(tail)]
    assert b"<" not in block, "the block holds a raw '<'"
    assert reg == W(block)
    return json.loads(block.decode("utf-8"))


def E(obj):
    s = json.dumps(obj, sort_keys=True, separators=(",", ":"), ensure_ascii=True)
    return s.replace("<", "\\u003c").replace(">", "\\u003e").replace("&", "\\u0026")


# ---- chips (claims 0.5) ---------------------------------------------------------------------------------------
STATE_OF = {"green": "passed", "amber": "stale", "red": "failed", "grey": "not run"}


def chip(color, reason=None, text=None):
    state = STATE_OF[color]
    if text is None:
        text = state if reason is None else f"stale: {reason}"
    return {"color": color, "state": state, "reason": reason, "text": text}


GREEN, RED, GREY = chip("green"), chip("red"), chip("grey")
GREY_MATCH = chip("grey", text="skipped or not run")


def amber(reason):
    return chip("amber", reason)


def aged(hours):
    return chip("green", text=f"passed, {hours} h old")


# ---- the world: T, R, S, the real ledger CLI, hand lines, the tree ----------------------------------------------
class World:
    """One fresh temp root T holding R (the scratch repo acme), S (a copy of the scripts folder) and the run folders."""

    def __init__(self, base, name="w"):
        self.T = os.path.realpath(os.path.join(str(base), name))
        os.makedirs(self.T)
        self.S = os.path.join(self.T, "S")
        shutil.copytree(HERE, self.S, ignore=shutil.ignore_patterns("__pycache__", "*.pyc", "test_*.py"))
        self.R = os.path.join(self.T, "acme")
        if not PATH_RE.match(self.R):
            raise AssertionError(f"R cannot be one unquoted shell word: {self.R}")  # claims 0.2: FAIL
        os.makedirs(os.path.join(self.R, "docs", "design"))
        self.runs = 0
        self.dirty = False
        self.auto_idx = set()  # 0-based lines whose `at` is the clock's (CLI lines and undated hand lines)
        self.view = [A]        # the --slug values of the run
        self.page = P0         # the page bytes each run writes to R/P (use_starter: the starter copy, claims 0.3)
        self.fixture = False   # True while a stored case is built: the lines may carry the ids the claim names
        self.state = {}        # tree facts a fixture stores: path -> spec
        self.jsonl = os.path.join(self.R, ".truth", "ledger.jsonl")
        self.check_pins()
        self.ledger(["init"], write=False)

    # -- pins and processes --
    def check_pins(self):
        assert_pins(self.S)

    def py(self, script, argv):
        """Run one script of S the way claims 0.1 say: python3 -I, fresh empty cwd, PATH-only env, no stdin."""
        self.runs += 1
        cwd = os.path.join(self.T, f"cwd{self.runs}")
        os.mkdir(cwd)
        try:
            p = subprocess.run([sys.executable, "-I", os.path.join(self.S, script), *argv], cwd=cwd,
                               env=dict(BASE_ENV), stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
                               stderr=subprocess.PIPE, timeout=TIMEOUT)
        except subprocess.TimeoutExpired:
            return {"rc": None, "timeout": True, "out": b"", "err": b""}
        return {"rc": p.returncode, "timeout": False, "out": p.stdout, "err": p.stderr}

    def nlines(self):
        if not os.path.exists(self.jsonl):
            return 0
        with open(self.jsonl, "rb") as f:
            return f.read().count(b"\n")

    def ledger(self, argv, slug=None, expect=(0,), write=True):
        """The real ledger.py CLI. A CLI write after a hand line or a deleted db runs `rebuild` first (claims 0.2)."""
        if write and self.dirty:
            self.dirty = False
            self.ledger(["rebuild"], write=False)
        before = self.nlines()
        a = ["--repo", self.R] + (["--slug", slug] if slug is not None else []) + list(argv)
        r = self.py("ledger.py", a)
        assert not r["timeout"], f"ledger.py {argv} timed out"
        assert r["rc"] in expect, f"ledger.py {argv} exit {r['rc']}: {r['out'][-300:]!r} {r['err'][-300:]!r}"
        if write:
            self.auto_idx.update(range(before, self.nlines()))
        return r

    def wrote(self, r):
        return json.loads(r["out"].decode("utf-8"))["id"]

    # -- rows through the real CLI --
    def gate(self, slug, stage, status, inputs, checker="inspection", model="opus", report=None):
        argv = ["gate", "--stage", stage, "--checker", checker, "--status", status]
        for i in inputs:
            argv += ["--input", i]
        if report is not None:
            argv += ["--report", report]
        if model is not None:
            argv += ["--model", model]
        # a failing status exits 1 and still writes the row (claims 23, Check)
        return self.wrote(self.ledger(argv, slug=slug, expect=(1,) if status == "fail" else (0,)))

    def artifact(self, slug, path="a.md", kind="spec"):
        return self.wrote(self.ledger(["artifact", "--kind", kind, "--path", path], slug=slug))

    def item(self, slug, gate_id, text="finding"):
        return self.wrote(self.ledger(["item", "--gate", str(gate_id), "--text", text], slug=slug))

    def close(self, slug, item_id, by="mike", expect=(0,)):
        self.ledger(["item", "--close", str(item_id), "--by", by], slug=slug, expect=expect)

    def link(self, slug, frm, to="requirement:R-1"):
        return self.wrote(self.ledger(["link", "--from", frm, "--to", to], slug=slug))

    def signoff(self, slug, element, decision, verdict, owner="mike"):
        return self.wrote(self.ledger(["signoff", "--element", element, "--owner", owner, "--decision", decision,
                                       "--verdict", verdict], slug=slug))

    # -- hand lines --
    def raw_records(self):
        if not os.path.exists(self.jsonl):
            return []
        with open(self.jsonl, "rb") as f:
            text = f.read().decode("utf-8")
        return [json.loads(x) for x in text.split("\n") if x.strip()]

    def next_id(self, op):
        ids = [r["id"] for r in self.raw_records() if r.get("op") == op and type(r.get("id")) is int]
        return max(ids, default=0) + 1

    def hand(self, rec, auto=False):
        if auto:
            self.auto_idx.add(self.nlines())
        with open(self.jsonl, "ab") as f:
            f.write((json.dumps(rec, sort_keys=True) + "\n").encode("utf-8"))
        self.dirty = True

    @staticmethod
    def now():
        return time.strftime(AT_FMT)

    def pairs(self, paths):
        """The `inputs` string and the input_hash the CLI would store (the formula of input_hash in ledger.py).
        An item of `paths` is a path (its sha256 read from the tree now) or a (path, sha256) tuple."""
        shas = {}
        for item in paths:
            p, sha = (item, None) if isinstance(item, str) else item
            shas[p] = sha if sha is not None else sha256_file(self.abs(p))
        rows = [{"path": p, "sha256": shas[p]} for p in sorted(shas)]
        digest = sha256_bytes("\n".join(f"{r['path']} {r['sha256']}" for r in rows).encode())
        return json.dumps(rows), digest

    def hgate(self, slug, stage, status="pass", paths=("a.md",), inputs=KEEP, input_hash=KEEP, id=None, at=None,
              checker="inspection", model="opus", report=None):
        """A gate line the CLI cannot write (a chosen id, a doctored at, a bad inputs field)."""
        text, digest = self.pairs(list(paths)) if (inputs is KEEP or input_hash is KEEP) else (None, None)
        rec = {"op": "gate", "id": id if id is not None else self.next_id("gate"), "slug": slug, "stage": stage,
               "status": status, "at": at if at is not None else self.now(), "report": report}
        auto = at is None
        for key, val in (("checker", checker), ("model", model)):
            if val is not ABSENT:
                rec[key] = val
        if inputs is KEEP:
            rec["inputs"] = text
        elif inputs is not ABSENT:
            rec["inputs"] = inputs
        rec["input_hash"] = digest if input_hash is KEEP else input_hash
        self.hand(rec, auto)
        return rec["id"]

    def hitem(self, slug, gate_id, status="open", id=None, at=None, text="finding"):
        rec = {"op": "item", "id": id if id is not None else self.next_id("item"), "slug": slug, "gate_id": gate_id,
               "text": text, "status": status, "closed_by": None, "at": at or self.now()}
        self.hand(rec, at is None)
        return rec["id"]

    def hclose(self, item_id, at=None, by="mike"):
        self.hand({"op": "item_close", "id": item_id, "closed_by": by, "at": at or self.now()}, at is None)

    def hartifact(self, slug, path="a.md", at=None, id=None):
        self.hand({"op": "artifact", "id": id if id is not None else self.next_id("artifact"), "slug": slug,
                   "kind": "spec", "path": path, "sha256": sha256_bytes(b"x"), "stage": None, "commit_sha": None,
                   "at": at or self.now()}, at is None)

    def hlink(self, slug, from_kind, from_id, to_kind="requirement", to_id="R-1", id=None, at=None):
        self.hand({"op": "link", "id": id if id is not None else self.next_id("link"), "slug": slug,
                   "from_kind": from_kind, "from_id": from_id, "to_kind": to_kind, "to_id": to_id, "pin": None,
                   "at": at or self.now()}, at is None)

    def hsignoff(self, slug, element, decision, verdict, id=None, at=None, owner="mike"):
        self.hand({"op": "signoff", "id": id if id is not None else self.next_id("signoff"), "slug": slug,
                   "element_id": element, "owner": owner, "decision_id": decision, "verdict": verdict,
                   "at": at or self.now()}, at is None)

    # -- the tree (R-relative paths; a "T:" prefix names a path beside R, inside T) --
    def abs(self, p):
        return os.path.join(self.T, p[2:]) if p.startswith("T:") else os.path.join(self.R, p)

    def write(self, p, text):
        a = self.abs(p)
        os.makedirs(os.path.dirname(a), exist_ok=True)
        with open(a, "wb") as f:
            f.write(text.encode("utf-8"))
        self.state[p] = {"file": text}

    def rm(self, p):
        a = self.abs(p)
        if os.path.isdir(a) and not os.path.islink(a):
            os.rmdir(a)
        else:
            os.remove(a)
        self.state.pop(p, None)

    def mkdir(self, p):
        os.makedirs(self.abs(p))
        self.state[p] = {"dir": True}

    def fifo(self, p):
        os.mkfifo(self.abs(p))
        self.state[p] = {"fifo": True}

    def symlink(self, p, target):
        a = self.abs(p)
        os.makedirs(os.path.dirname(a), exist_ok=True)
        os.symlink(target, a)
        self.state[p] = {"link": target}

    def chmod(self, p, mode):
        os.chmod(self.abs(p), int(mode, 8))
        self.state[p]["mode"] = mode

    def apply(self, p, spec):
        if "file" in spec:
            self.write(p, spec["file"])
        elif "dir" in spec:
            self.mkdir(p)
        elif "fifo" in spec:
            self.fifo(p)
        elif "link" in spec:
            self.symlink(p, spec["link"])
        else:
            raise AssertionError(f"unknown tree spec {spec!r}")
        if "mode" in spec:
            self.chmod(p, spec["mode"])

    # -- the dashboard --
    def use_starter(self):
        """Claims 0.3: a case the spec's Pass/fail line names runs on the starter copy; claims 0.1: the templates folder
        goes beside S as T/templates. Call it before the scenario writes its rows (the page strip hashes this page)."""
        self.page = starter_page()
        shutil.copytree(TEMPLATES, os.path.join(self.T, "templates"),
                        ignore=shutil.ignore_patterns("__pycache__", "*.pyc"))

    def dash(self, view, page=None, extra=(), delete_db=True):
        """One write-mode run: a fresh page (the world's page unless one is given), a db-free ledger (claims 0.2), the
        script of S."""
        page = self.page if page is None else page
        with open(os.path.join(self.R, PAGE), "wb") as f:
            f.write(page)
        db = os.path.join(self.R, ".truth", "ledger.db")
        if delete_db and os.path.exists(db):
            os.remove(db)
            self.dirty = True
        argv = ["--repo", self.R, "--page", PAGE] + [x for s in view for x in ("--slug", s)] + list(extra)
        return self.py("dashboard.py", argv)

    def observe(self, view):
        """Run dashboard.py and read the block back from the page on disk (E3). A missing script FAILS."""
        if not os.path.isfile(os.path.join(self.S, "dashboard.py")):
            raise AssertionError("dashboard.py does not exist in the scripts folder (build step pending); "
                                 "a check that cannot run FAILS, it never skips (claims 0.14)")
        r = self.dash(view)
        obs = {"rc": r["rc"], "timeout": r["timeout"], "cells": {}, "ledger_time": None, "slugs": None,
               "err": r["err"].decode("utf-8", "replace")[:300]}
        if r["timeout"] or r["rc"] != 0:
            return obs
        with open(os.path.join(self.R, PAGE), "rb") as f:
            block = read_block(f.read())
        obs["ledger_time"] = block["ledger_time"]
        obs["slugs"] = [s["slug"] for s in block["slugs"]]
        for s in block["slugs"]:
            for phase, c in s["phases"].items():
                obs["cells"][f"{s['slug']}/{phase}"] = c
        return obs


# ---- the oracle: the spec's rules over the bytes the test wrote (claims 0.10) ----------------------------------
# It never imports or reads dashboard.py. The ledger is read by gate_phase.replay_record in a child interpreter.
def replay(w):
    code = ("import sys, json\n"
            "sys.dont_write_bytecode = True\n"
            "sys.path.insert(0, sys.argv[1])\n"
            "import gate_phase\n"
            "fault, rows, free = gate_phase.replay_record(sys.argv[2])\n"
            "print(json.dumps({'fault': fault, 'rows': rows}))\n")
    cwd = os.path.join(w.T, "oracle")
    os.makedirs(cwd, exist_ok=True)
    p = subprocess.run([sys.executable, "-I", "-c", code, w.S, w.jsonl], cwd=cwd, env=dict(BASE_ENV),
                       stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=TIMEOUT)
    assert p.returncode == 0, p.stderr.decode("utf-8", "replace")[-400:]
    out = json.loads(p.stdout.decode("utf-8"))
    assert out["fault"] is None, f"the test wrote a ledger that does not replay: {out['fault']}"
    return out["rows"]


def ledger_time_of(w):
    """The greatest string `at` over every line, an item_close line included (claims 0.7)."""
    best = None
    for rec in w.raw_records():
        at = rec.get("at")
        if isinstance(at, str) and (best is None or at > best):
            best = at
    return best


def parse_pairs(inputs):
    """Reason 1 (claims 24, Formal): None when `inputs` is not a JSON string of a non-empty list of path/sha256 objects."""
    if type(inputs) is not str:
        return None
    try:
        v = json.loads(inputs)
    except ValueError:
        return None
    if type(v) is not list or not v:
        return None
    out = {}
    for e in v:
        if type(e) is not dict or type(e.get("path")) is not str or type(e.get("sha256")) is not str:
            return None
        out[e["path"]] = e["sha256"]
    return out


def path_reason(R, path, sha):
    """Reasons 2 to 5 for one stored path: outside, missing, unreadable, changed, in that order."""
    if path.startswith("/") or ".." in path.split("/"):
        return "input outside repo"
    full = os.path.join(R, path)
    root = os.path.realpath(R)
    real = os.path.realpath(full)
    if real != root and not real.startswith(root + os.sep):
        return "input outside repo"
    if not os.path.isfile(full):  # follows links; a directory, a dangling link and a FIFO read as no regular file
        return f"input missing {path}"
    try:
        with open(full, "rb") as f:
            data = f.read()
    except OSError:
        return f"input unreadable {path}"
    if sha256_bytes(data) != sha:
        return f"input changed {path}"
    return None


def raw_model(w, gate_id):
    """The `model` as the JSON value on the gate line itself. The replay's in-memory table has TEXT affinity and turns the
    number 5 into the text "5", so a type test on a replayed row passes falsely (claims 20, T4)."""
    for rec in w.raw_records():
        if rec.get("op") == "gate" and type(rec.get("id")) is int and rec["id"] == gate_id:
            return rec.get("model")
    raise AssertionError(f"the replayed gate row {gate_id} has no line in the ledger file")


def stale_reason(w, rows, phase, row, lt, page):
    """(reason, hours) for a passing latest row: the first of reasons 1 to 7, then the phase's own reason."""
    pm = parse_pairs(row.get("inputs"))
    if pm is None or (phase == "dashboard-lint" and STRIPPED not in pm):
        return "inputs not parsed", None
    for p in sorted(pm):
        if phase == "dashboard-lint" and p == STRIPPED:  # the live page, stripped in memory (R-DASH-12)
            r = None if sha256_bytes(strip(page)) == pm[p] else f"input changed {p}"
        else:
            r = path_reason(w.R, p, pm[p])
        if r:
            return r, None
    digest = sha256_bytes("\n".join(f"{p} {pm[p]}" for p in sorted(pm)).encode())
    if digest != row.get("input_hash"):
        return "input hash differs", None
    n = sum(1 for i in rows["item"] if i["gate_id"] == row["id"] and i["status"] == "open")
    if n:
        return f"open findings {n}", None
    if phase == "spec-inspection":
        m = raw_model(w, row["id"])
        if row.get("checker") != "inspection" or type(m) is not str or m.strip() == "":
            return "not an inspection row", None
    if phase == "dashboard-match":
        try:
            age = (datetime.strptime(lt, AT_FMT) - datetime.strptime(row["at"], AT_FMT)).total_seconds()
        except (ValueError, TypeError):
            return "age unknown", None
        if age > 86400:
            return "older than 24 h", None
        return None, int(age // 3600)
    return None, None


def signoff_chip(rows, slug, phase):
    demo = phase == "demo"
    elements = sorted({l["from_id"] for l in rows["link"] if l["slug"] == slug and l["from_kind"] == "element"})
    if not elements:
        return GREY
    verdicts = []
    for e in elements:
        adm = [s for s in rows["signoff"] if s["element_id"] == e and s["decision_id"].startswith("DEMO-") == demo]
        verdicts.append(max(adm, key=lambda s: s["id"])["verdict"] if adm else None)
    if any(v == "no" for v in verdicts):
        return RED
    if any(v is None for v in verdicts):
        return GREY
    return GREEN


def phase_chip(w, rows, slug, phase, lt, page):
    if phase in SIGNOFF_PHASES:
        return signoff_chip(rows, slug, phase)
    if phase == "infra-proof":  # R-DASH-07 governs a slug that has an infra: row; this lane judges the grey case only
        has = any(g["slug"] == slug and str(g["stage"]).startswith("infra:") for g in rows["gate"])
        return None if has else GREY
    mine = [g for g in rows["gate"] if g["slug"] == slug and g["stage"] == phase]
    if not mine:
        return GREY_MATCH if phase == "dashboard-match" else GREY
    row = max(mine, key=lambda g: g["id"])
    if row["status"] == "fail":
        return RED
    reason, hours = stale_reason(w, rows, phase, row, lt, page)
    if reason:
        return amber(reason)
    return aged(hours) if phase == "dashboard-match" else GREEN


def oracle(w, view=None, page=None):
    view = list(w.view if view is None else view)
    page = w.page if page is None else page
    rows = replay(w)
    lt = ledger_time_of(w)
    cells = {}
    for slug in view:
        for phase in PHASES:
            c = phase_chip(w, rows, slug, phase, lt, page)
            if c is not None:
                cells[f"{slug}/{phase}"] = c
    return {"cells": cells, "ledger_time": lt}


def verdict(exp, obs, want_rc=0):
    """What a block gets wrong, as {key: facts}; empty when it tells the truth. A timeout or a wrong exit decides alone."""
    if obs.get("timeout"):
        return {"outcome": "timeout"}
    if obs.get("rc") != want_rc:
        return {"outcome": f"exit {obs.get('rc')}"}
    faults = {}
    for cell, want in exp["cells"].items():
        got = obs["cells"].get(cell)
        if got != want:
            faults[cell] = {"want": want, "got": got}
    if obs.get("ledger_time") != exp["ledger_time"]:
        faults["ledger_time"] = {"want": exp["ledger_time"], "got": obs.get("ledger_time")}
    return faults


# ---- scenarios: one function builds one case with the real ledger.py CLI (hand lines where the CLI cannot) ------
SCENARIOS = {}  # claim number -> {case name: {"fn", "fix"}}


def scen(claim, name, fix=None):
    """Register a case. `fix` (a dict) makes it a stored B_f case: stage, good, bad | bad_outcome | bad_ledger_time."""
    def deco(fn):
        SCENARIOS.setdefault(claim, {})[name] = {"fn": fn, "fix": fix}
        return fn
    return deco


def inp(stage, base="a.md"):
    """The stored input list of a clean row of this stage: the page strip for dashboard-lint (R-DASH-12)."""
    return [STRIPPED] if stage == "dashboard-lint" else [base]


def setup_inputs(w, stages, names=("a.md",)):
    for n in names:
        w.write(n, f"content of {n}\n")
    if "dashboard-lint" in stages:  # the strip of the page the run writes (P0 or the starter copy; each is its own strip)
        w.write(STRIPPED, strip(w.page).decode("utf-8"))


def rows_for(w, slug, stages, status="pass", inputs=None, **kw):
    """One CLI row per stage, all on the same inputs (the page strip for dashboard-lint). Returns {stage: id}."""
    return {st: w.gate(slug, st, status, inputs if inputs is not None and st != "dashboard-lint" else inp(st), **kw)
            for st in stages}


def snapshot(w):
    """The case as a fixture stores it: lines in file order (`at` of clock-dated lines made fixed), the tree, the view."""
    recs = w.raw_records()
    out = []
    for i, rec in enumerate(recs):
        if i in w.auto_idx:
            rec = dict(rec)
            rec["at"] = (BASE_AT + timedelta(seconds=i)).strftime(AT_FMT)
        out.append(rec)
    return {"view": list(w.view), "fs": copy.deepcopy(w.state), "ledger": out}


def materialize(w, fx):
    """Write a stored case into a fresh world: the lines verbatim, then the tree (a db-free ledger, claims 0.2)."""
    with open(w.jsonl, "wb") as f:
        for rec in fx["ledger"]:
            f.write((json.dumps(rec, sort_keys=True) + "\n").encode("utf-8"))
    w.dirty = True
    for p, spec in fx["fs"].items():
        w.apply(p, spec)
    w.view = list(fx["view"])


def build_fixture_case(base, claim, name, tag="fx"):
    sc = SCENARIOS[claim][name]
    fx = sc["fix"]
    w = World(base, f"{tag}{claim}{name[0]}")
    w.fixture = True
    sc["fn"](w, [fx["stage"]])
    snap = snapshot(w)
    case = {"name": name, "stage": fx["stage"], "view": snap["view"], "cell": f"{A}/{fx['stage']}",
            "fs": snap["fs"], "ledger": snap["ledger"], "good": fx["good"], "bad": fx.get("bad"),
            "bad_outcome": fx.get("bad_outcome"), "bad_ledger_time": fx.get("bad_ledger_time")}
    if case["bad_ledger_time"] == "last-line-at":
        case["bad_ledger_time"] = snap["ledger"][-1]["at"]
    return case


def fixture_path(claim):
    return os.path.join(FIX, f"C-DASH-{claim}.chips.json")


def load_fixture(claim):
    with open(fixture_path(claim), "r", encoding="utf-8") as f:
        data = json.load(f)
    assert data["claim"] == f"C-DASH-{claim}"
    return {c["name"]: c for c in data["cases"]}


def fix_names(claim):
    return sorted(n for n, sc in SCENARIOS.get(claim, {}).items() if sc["fix"])


def block_of(exp, fx, good):
    """The block a build rendered: the right chips, or the stored wrong ones."""
    obs = {"rc": 0, "timeout": False, "cells": dict(exp["cells"]), "ledger_time": exp["ledger_time"]}
    if not good:
        if fx["bad"] is not None:
            obs["cells"][fx["cell"]] = fx["bad"]
        if fx["bad_outcome"] is not None:
            obs["rc"] = fx["bad_outcome"].get("rc")
            obs["timeout"] = bool(fx["bad_outcome"].get("timeout"))
        if fx["bad_ledger_time"] is not None:
            obs["ledger_time"] = fx["bad_ledger_time"]
    return obs


def check_fixture_case(base, claim, name):
    """The B_f test: the oracle agrees with the claim's own chip, and the verdict function FAILS the stored block."""
    fx = load_fixture(claim)[name]
    w = World(base, "kb")
    materialize(w, fx)
    exp = oracle(w)
    assert exp["cells"][fx["cell"]] == fx["good"], "the oracle and the claim's chip disagree"
    assert not verdict(exp, block_of(exp, fx, True)), "the verdict function rejected the correct block"
    flagged = verdict(exp, block_of(exp, fx, False))
    assert flagged, f"the verdict function PASSED the stored known-bad case {name}"
    want = ({fx["cell"]} if fx["bad"] is not None else set()) | ({"outcome"} if fx["bad_outcome"] is not None else set()) \
        | ({"ledger_time"} if fx["bad_ledger_time"] is not None else set())
    assert set(flagged) == want, f"flagged {sorted(flagged)}, expected {sorted(want)}"
    if fx["bad"] is not None:
        assert fx["bad"] != fx["good"] and set(fx["bad"]) == {"color", "state", "reason", "text"}


def check_fixture_live(base, claim, name):
    """T12: the stored case runs live on a fresh tree; the real dashboard.py must render the correct block."""
    need_dashboard()
    fx = load_fixture(claim)[name]
    w = World(base, "fl")
    materialize(w, fx)
    exp = oracle(w)
    obs = w.observe(w.view)
    faults = verdict(exp, obs)
    assert not faults, f"{name}: {json.dumps(faults, sort_keys=True)[:900]}"
    assert obs["cells"][fx["cell"]] == fx["good"]


def build_case(base, claim, name, stages, tag="sc", starter=False):
    """The scenario writes its rows with the real CLI (hand lines where the CLI cannot); the oracle reads them back.
    `starter`: the page is the starter copy (claims 0.3), set before any row is written."""
    sc = SCENARIOS[claim][name]
    w = World(base, tag)
    if starter:
        w.use_starter()
    sc["fn"](w, stages)
    exp = oracle(w)
    if sc["fix"]:  # a lettered case also holds the claim's own chip (the oracle is checked against the claim text)
        assert exp["cells"][f"{A}/{sc['fix']['stage']}"] == sc["fix"]["good"], "the oracle and the claim's chip disagree"
    return w, exp


def check_scope(base, claim, name, stages, starter=False):
    """The live case: the scenario writes the rows with the real CLI, dashboard.py runs, the block is re-read.
    `starter`: the run's page is the starter copy (claims 0.3)."""
    need_dashboard()
    w, exp = build_case(base, claim, name, stages, starter=starter)
    obs = w.observe(w.view)
    faults = verdict(exp, obs)
    assert not faults, f"{name}: {json.dumps(faults, sort_keys=True)[:900]}"
    return w, exp, obs


# ============================================================================================================
# C-DASH-23: the latest row of a slug and stage decides; a failed latest row is red; no row is grey
# ============================================================================================================
FLOOR = ["acme-none", "acme-pass", "acme-fail", "acme-bad", "acme-gone", "acme-pof", "acme-fop"]
# what the latest row of each floor slug is: no row, a passing row, or a failing row (the chip follows from that alone)
FLOOR_KIND = {"acme-none": "none", "acme-pass": "pass", "acme-fail": "fail", "acme-bad": "fail", "acme-gone": "fail",
              "acme-pof": "pass", "acme-fop": "fail"}
STALE_SHA = sha256_bytes(b"older content")  # a recorded sha256 that no file of these cases holds


def two_rows(w, stages, older, newer, ids=(3, 7)):
    """Slug A, every stage: an older and a newer row on clean inputs. A stored case gives them the ids of the claim."""
    setup_inputs(w, stages)
    for k, st in enumerate(stages):
        if w.fixture:
            w.hgate(A, st, older, paths=inp(st), id=ids[0] + 10 * k)
            w.hgate(A, st, newer, paths=inp(st), id=ids[1] + 10 * k)
        else:
            w.gate(A, st, older, inp(st))
            w.gate(A, st, newer, inp(st))


@scen(23, "a_fail_over_pass", fix=dict(stage="review", good=RED, bad=GREEN))
def c23_a(w, stages):
    two_rows(w, stages, "pass", "fail")


@scen(23, "b_pass_over_fail", fix=dict(stage="review", good=GREEN, bad=RED))
def c23_b(w, stages):
    two_rows(w, stages, "fail", "pass")


@scen(23, "c_id_not_file_order", fix=dict(stage="review", good=RED, bad=GREEN))
def c23_c(w, stages):
    setup_inputs(w, stages)
    for k, st in enumerate(stages):  # file order: the failing line (id 9) first, the passing line (id 5) after it
        w.hgate(A, st, "fail", paths=inp(st), id=9 + 10 * k)
        w.hgate(A, st, "pass", paths=inp(st), id=5 + 10 * k)


@scen(23, "d_no_row", fix=dict(stage="claim", good=GREY, bad=amber("no row")))
def c23_d(w, stages):
    keep = [s for s in stages if s != "claim"]
    if not keep:  # the ledger needs one line, and the claim row must stay missing
        keep = ["spec"]
    setup_inputs(w, keep)
    rows_for(w, A, keep)


@scen(23, "e_failed_inputs_nonsense", fix=dict(stage="handoff", good=RED, bad=amber("inputs not parsed")))
def c23_e(w, stages):
    setup_inputs(w, stages)
    for st in stages:
        w.hgate(A, st, "fail", inputs="nonsense", input_hash="0" * 64)


@scen(23, "f_failing_row_of_other_slug", fix=dict(stage="review", good=GREY, bad=RED))
def c23_f(w, stages):
    setup_inputs(w, stages)
    w.view = [A, B]
    rows_for(w, B, stages, status="fail")


@scen(23, "g_demo_gate_row_failed", fix=dict(stage="demo", good=GREEN, bad=RED))
def c23_g(w, stages):
    w.write("a.md", "content of a.md\n")
    for e in ("E-1", "E-2"):
        w.link(A, f"element:{e}")
    for e in ("E-1", "E-2"):
        w.signoff(A, e, "DEMO-1", "yes")
    w.gate(A, "demo", "fail", ["a.md"])


@scen(23, "h_passing_row_not_red", fix=dict(stage="review", good=GREEN,
                                              bad={"color": "red", "state": "passed", "reason": None, "text": "passed"}))
def c23_h(w, stages):
    setup_inputs(w, stages)
    rows_for(w, A, stages)


@scen(23, "i_stage_differs_in_case", fix=dict(stage="review", good=GREY, bad=RED))
def c23_i(w, stages):
    setup_inputs(w, stages)
    for st in stages:
        w.gate(A, st[0].upper() + st[1:], "fail", inp(st))


@scen(23, "x_other_slug_later")
def c23_x_later(w, stages):
    setup_inputs(w, stages)
    w.view = [A, B]
    rows_for(w, A, stages)
    rows_for(w, B, stages, status="fail")


@scen(23, "x_other_slug_earlier")
def c23_x_earlier(w, stages):
    setup_inputs(w, stages)
    w.view = [A, B]
    rows_for(w, B, stages)
    rows_for(w, A, stages, status="fail")


@scen(23, "x_near_miss_stages")
def c23_x_near(w, stages):
    setup_inputs(w, stages)
    for st in stages:
        w.gate(A, st + " ", "pass", inp(st))        # a trailing space
        w.gate(A, " " + st, "fail", inp(st))        # a leading space
        w.gate(A, st.upper(), "fail", inp(st))
        w.gate(A, "infra:" + st, "fail", inp(st))   # the prefix of an infra row (R-DASH-07 decides infra-proof)


@scen(23, "x_signoff_stage_rows_no_element")
def c23_x_so0(w, stages):
    w.write("a.md", "content of a.md\n")
    for st in ("design-signoff", "infra-proof", "demo"):
        for status in ("fail", "pass", "fail"):
            w.gate(A, st, status, ["a.md"])


@scen(23, "x_signoff_stage_rows_with_elements")
def c23_x_so1(w, stages):
    w.write("a.md", "content of a.md\n")
    for e in ("E-1", "E-2"):
        w.link(A, f"element:{e}")
    w.signoff(A, "E-1", "D-1", "yes")
    w.signoff(A, "E-2", "D-2", "no")
    w.signoff(A, "E-1", "DEMO-1", "yes")
    w.signoff(A, "E-2", "DEMO-2", "yes")
    for st in ("design-signoff", "infra-proof", "demo"):
        for status in ("pass", "fail", "pass"):
            w.gate(A, st, status, ["a.md"])


@scen(23, "x_failed_whatever_inputs_say")
def c23_x_failed(w, stages):
    """Failing latest rows whose inputs are outside R, missing, changed or hashed wrong: each reads red. The real CLI
    writes the first three, then the tree changes; a wrong `input_hash` is a hand line (the CLI computes it, 0.2)."""
    setup_inputs(w, stages)
    w.write("T:x", "content of x\n")
    w.write("gone.md", "content of gone.md\n")
    w.write("c.md", "content of c.md\n")
    stale = {"acme-outside": "../x", "acme-missing": "gone.md", "acme-changed": "c.md"}
    w.view = list(stale) + ["acme-hash"]
    for slug, path in stale.items():
        for st in stages:
            w.gate(slug, st, "fail", [path])
    w.rm("gone.md")
    w.write("c.md", "content of c.md, edited\n")
    for st in stages:
        w.hgate("acme-hash", st, "fail", paths=inp(st), input_hash="1" * 64)


@scen(23, "floor")
def c23_floor(w, stages):
    """13 phases x 6 cases of the claim, plus one slug for its sentence on a deleted file: no row, one passing row, one
    failing row, a failing latest row under nonsense inputs and an open item, (extra) a failing latest row whose stored
    file is deleted and which has an open item, a passing row over a failing one, a failing row over a passing one."""
    _none, ok, fail, bad, gone, pof, fop = FLOOR
    setup_inputs(w, stages)
    w.write("gone.md", "content of gone.md\n")
    w.view = list(FLOOR)
    ids = {st: w.hgate(bad, st, "fail", inputs="nonsense", input_hash="0" * 64) for st in stages}
    gone_ids = {st: w.gate(gone, st, "fail", ["gone.md"]) for st in stages}  # the real CLI; then the file goes
    w.rm("gone.md")
    for st in stages:
        w.item(bad, ids[st])
        w.item(gone, gone_ids[st])
    rows_for(w, ok, stages)
    rows_for(w, fail, stages, status="fail")
    rows_for(w, pof, stages, status="fail")
    rows_for(w, pof, stages)
    rows_for(w, fop, stages)
    rows_for(w, fop, stages, status="fail")


# ============================================================================================================
# C-DASH-24: a passing latest row reads amber for the first of reasons 1 to 6, in the spec's order
# ============================================================================================================
NP = amber("inputs not parsed")
OUT = amber("input outside repo")


def rows24(w, stages, names=("a.md",), **kw):
    """Passing CLI rows over the named files (written first)."""
    setup_inputs(w, stages, names)
    return rows_for(w, A, stages, inputs=list(names), **kw)


def hand_inputs(w, stages, inputs, input_hash=None):
    """Passing rows whose `inputs` field no CLI call writes. The stored hash defaults to the sha256 of no bytes, which
    is what a build that reads an unusable list as an empty one would recompute."""
    setup_inputs(w, stages)
    for st in stages:
        w.hgate(A, st, "pass", inputs=inputs, input_hash=input_hash if input_hash is not None else sha256_bytes(b""))


# -- reason 1: inputs not parsed --
@scen(24, "a_inputs_nonsense", fix=dict(stage="handoff", good=NP, bad=GREEN))
def c24_a(w, stages):
    hand_inputs(w, stages, "nonsense")


@scen(24, "b_inputs_empty_list", fix=dict(stage="handoff", good=NP, bad=GREEN))
def c24_b(w, stages):
    hand_inputs(w, stages, "[]")


BAD_INPUTS = {
    "x_inputs_empty_object": "{}",
    "x_inputs_list_of_number": "[1]",
    "x_inputs_path_only": '[{"path": "a.md"}]',
    "x_inputs_sha256_is_5": '[{"path": "a.md", "sha256": 5}]',
    "x_inputs_sha256_is_null": '[{"path": "a.md", "sha256": null}]',
    "x_inputs_path_is_5": '[{"path": 5, "sha256": "ab"}]',
    "x_inputs_json_string": '"a.md"',
    "x_inputs_json_number": "5",
    "x_inputs_is_null": None,
    "x_inputs_is_number": 5,
    "x_inputs_absent": ABSENT,
}
for _name, _val in BAD_INPUTS.items():
    scen(24, _name)(lambda w, stages, v=_val: hand_inputs(w, stages, v))


@scen(24, "x_inputs_mixed_lists")
def c24_x_mixed(w, stages):
    """A good first element does not save a list whose second element is no object, or has a path that is no string."""
    setup_inputs(w, stages)
    w.view = [A, B]
    first = {"path": "a.md", "sha256": sha256_file(w.abs("a.md"))}
    for slug, second in ((A, 5), (B, {"path": 5, "sha256": "ab"})):
        for st in stages:
            w.hgate(slug, st, "pass", inputs=json.dumps([first, second]), input_hash=sha256_bytes(b""))


@scen(24, "x_clean_rows")
def c24_x_clean(w, stages):
    rows24(w, stages)


# -- reasons 2 to 5: one stored path --
@scen(24, "c_dotdot_with_file_there", fix=dict(stage="handoff", good=OUT, bad=amber("input missing ../x")))
def c24_c(w, stages):
    w.write("T:x", "content of x\n")
    rows_for(w, A, stages, inputs=["../x"])


@scen(24, "x_dotdot_inside_path")
def c24_x_mid(w, stages):
    w.mkdir("a")
    w.write("a.md", "content of a.md\n")
    rows_for(w, A, stages, inputs=["a/../a.md"])


@scen(24, "d_invented_absolute_path", fix=dict(stage="handoff", good=OUT, bad=amber("input outside repo /acme-root/a.md")))
def c24_d(w, stages):
    for st in stages:
        w.hgate(A, st, "pass", paths=[("/acme-root/a.md", STALE_SHA)])


@scen(24, "x_absolute_path_inside_repo")
def c24_x_abs(w, stages):
    setup_inputs(w, stages)
    rows_for(w, A, stages, inputs=[os.path.join(w.R, "a.md")])


@scen(24, "l_link_to_file_outside", fix=dict(stage="handoff", good=OUT, bad=GREEN))
def c24_l(w, stages):
    w.write("T:outside.md", "content of outside.md\n")
    w.symlink("L.md", "../outside.md")
    rows_for(w, A, stages, inputs=["L.md"])


@scen(24, "x_link_inside_to_inside")
def c24_x_li(w, stages):
    w.write("a.md", "content of a.md\n")
    w.symlink("L.md", "a.md")
    rows_for(w, A, stages, inputs=["L.md"])


@scen(24, "x_link_inside_target_edited")
def c24_x_le(w, stages):
    w.write("a.md", "content of a.md\n")
    w.symlink("L.md", "a.md")
    rows_for(w, A, stages, inputs=["L.md"])
    w.write("a.md", "edited a.md\n")


@scen(24, "x_dangling_link")
def c24_x_dl(w, stages):
    w.write("a.md", "content of a.md\n")
    w.symlink("D.md", "a.md")
    rows_for(w, A, stages, inputs=["D.md"])
    w.rm("a.md")


@scen(24, "h_directory", fix=dict(stage="handoff", good=amber("input missing d"), bad=amber("input unreadable d")))
def c24_h(w, stages):
    w.write("d", "content of d\n")
    rows_for(w, A, stages, inputs=["d"])
    w.rm("d")
    w.mkdir("d")


@scen(24, "g_fifo", fix=dict(stage="handoff", good=amber("input missing p"), bad_outcome={"timeout": True}))
def c24_g(w, stages):
    w.fifo("p")
    for st in stages:  # a hand row: no CLI call may open the FIFO
        w.hgate(A, st, "pass", paths=[("p", STALE_SHA)])


@scen(24, "x_mode_000_file")
def c24_x_m0(w, stages):
    rows24(w, stages)
    w.chmod("a.md", "000")
    try:
        with open(w.abs("a.md"), "rb"):
            pass
    except OSError:
        return
    raise AssertionError("a mode-000 file stays readable (a superuser run?): the unreadable case cannot be built, "
                         "so the check FAILS and never skips (claims 0.14)")


@scen(24, "x_edited_file")
def c24_x_ed(w, stages):
    rows24(w, stages)
    w.write("a.md", "edited a.md\n")


@scen(24, "x_deleted_file")
def c24_x_del(w, stages):
    """The spec's Pass/fail line (R-DASH-04): a deleted file reads `input missing a.md`."""
    rows24(w, stages)
    w.rm("a.md")


@scen(24, "x_dot_slash_path_edited")
def c24_x_dse(w, stages):
    """`<path>` is the stored string as stored: the real CLI stores `./a.md` as given, so the edit reads
    `input changed ./a.md`, never the path normalized to `a.md`."""
    setup_inputs(w, stages)
    rows_for(w, A, stages, inputs=["./a.md"])
    w.write("a.md", "edited a.md\n")


@scen(24, "x_dot_slash_path_deleted")
def c24_x_dsd(w, stages):
    """The same CLI row with a.md deleted reads `input missing ./a.md`, never `input missing a.md`."""
    setup_inputs(w, stages)
    rows_for(w, A, stages, inputs=["./a.md"])
    w.rm("a.md")


@scen(24, "x_stored_sha_upper_case")
def c24_x_ssu(w, stages):
    """Reason 5 compares strings: a stored sha256 in upper case is not the lower-case hex the file gives (its bytes
    unchanged), so the row reads `input changed a.md`. A hand line (the CLI writes lower case only); its input_hash is
    formed over the stored pairs, so a build that folds case reads it green."""
    setup_inputs(w, stages)
    up = sha256_file(w.abs("a.md")).upper()
    for st in stages:
        w.hgate(A, st, "pass", paths=[("a.md", up)])


# -- the order of the paths: ascending code points, the first hit decides --
@scen(24, "e_edit_a_delete_b", fix=dict(stage="handoff", good=amber("input changed a.md"), bad=amber("input missing b.md")))
def c24_e(w, stages):
    rows24(w, stages, names=("a.md", "b.md"))
    w.write("a.md", "edited a.md\n")
    w.rm("b.md")


@scen(24, "f_edit_B_delete_a", fix=dict(stage="handoff", good=amber("input changed B.md"), bad=amber("input missing a.md")))
def c24_f(w, stages):
    rows24(w, stages, names=("a.md", "B.md"))
    w.write("B.md", "edited B.md\n")
    w.rm("a.md")


@scen(24, "x_delete_a_edit_b")
def c24_x_dab(w, stages):
    rows24(w, stages, names=("a.md", "b.md"))
    w.rm("a.md")
    w.write("b.md", "edited b.md\n")


@scen(24, "x_outside_before_changed")
def c24_x_ocb(w, stages):
    w.write("T:x", "content of x\n")
    w.write("a.md", "content of a.md\n")
    rows_for(w, A, stages, inputs=["../x", "a.md"])
    w.write("a.md", "edited a.md\n")


@scen(24, "x_wrong_hash_and_deleted_file")
def c24_x_whd(w, stages):
    """Reasons 2 to 5 come before reason 6: a wrong stored hash with a.md deleted reads `input missing a.md`."""
    setup_inputs(w, stages)
    for st in stages:
        w.hgate(A, st, "pass", paths=["a.md"], input_hash="2" * 64)
    w.rm("a.md")


@scen(24, "x_wrong_hash_and_edited_file")
def c24_x_whe(w, stages):
    """A wrong stored hash with a.md edited reads `input changed a.md`, never `input hash differs`."""
    setup_inputs(w, stages)
    for st in stages:
        w.hgate(A, st, "pass", paths=["a.md"], input_hash="2" * 64)
    w.write("a.md", "edited a.md\n")


# -- reason 6: the hash --
@scen(24, "i_wrong_stored_hash", fix=dict(stage="handoff", good=amber("input hash differs"), bad=GREEN))
def c24_i(w, stages):
    setup_inputs(w, stages)
    for st in stages:
        w.hgate(A, st, "pass", paths=["a.md"], input_hash="2" * 64)


@scen(24, "x_input_hash_upper_case")
def c24_x_ihu(w, stages):
    """Reason 6 compares strings: the right input_hash in upper case is not the hex ledger.py forms (its own resume test,
    `g["input_hash"] != digest`, is exact), so the row reads `input hash differs`. A hand line: the CLI writes lower case."""
    setup_inputs(w, stages)
    up = w.pairs(["a.md"])[1].upper()
    for st in stages:
        w.hgate(A, st, "pass", paths=["a.md"], input_hash=up)


def prefix_content():
    """Content of `a` whose sha256 starts with one of c to f: the line `a <sha>` then sorts after `a b <sha>`."""
    for i in range(10000):
        text = f"content of a, try {i}\n"
        if sha256_bytes(text.encode())[0] in "cdef":
            return text
    raise AssertionError("no content found for the prefix pair")


@scen(24, "j_prefix_pair", fix=dict(stage="handoff", good=GREEN, bad=amber("input hash differs")))
def c24_j(w, stages):
    text, other = prefix_content(), "content of a b\n"
    w.write("a", text)
    w.write("a b", other)
    la, lb = f"a {sha256_bytes(text.encode())}", f"a b {sha256_bytes(other.encode())}"
    by_path = sha256_bytes("\n".join([la, lb]).encode())
    by_line = sha256_bytes("\n".join(sorted([la, lb])).encode())
    assert by_path != by_line, "T2: the prefix pair must give two different hashes for the two orders"
    rows_for(w, A, stages, inputs=["a", "a b"])
    hashes = {r["input_hash"] for r in w.raw_records() if r["op"] == "gate"}
    assert hashes == {by_path}, "the real ledger.py must hash the pairs in path order"


@scen(24, "k_edit_undone", fix=dict(stage="handoff", good=GREEN, bad=amber("input changed a.md")))
def c24_k(w, stages):
    rows24(w, stages)
    w.write("a.md", "edited a.md\n")
    w.write("a.md", "content of a.md\n")


# ============================================================================================================
# C-DASH-25: reason 7 counts the open items of the latest row only, after the closes in file order
# ============================================================================================================
OPEN1 = amber("open findings 1")
OPEN2 = amber("open findings 2")


def rows25(w, stages, **kw):
    """Passing CLI rows on a clean a.md, one per stage. Returns {stage: gate id}."""
    setup_inputs(w, stages)
    return rows_for(w, A, stages, inputs=["a.md"], **kw)


@scen(25, "a_one_open_item", fix=dict(stage="handoff", good=OPEN1, bad=GREEN))
def c25_a(w, stages):
    ids = rows25(w, stages)
    for st in reversed(stages):  # item ids then differ from gate ids
        w.item(A, ids[st], f"finding on {st}")


@scen(25, "x_three_open_items")
def c25_x_three(w, stages):
    ids = rows25(w, stages)
    for st in stages:
        for k in ("first", "second", "third"):
            w.item(A, ids[st], f"{k} finding on {st}")


@scen(25, "x_open_then_closed")
def c25_x_closed(w, stages):
    ids = rows25(w, stages)
    for st in reversed(stages):
        w.close(A, w.item(A, ids[st], f"finding on {st}"))


@scen(25, "x_one_of_two_closed")
def c25_x_half(w, stages):
    ids = rows25(w, stages)
    for st in reversed(stages):
        first = w.item(A, ids[st], f"first finding on {st}")
        w.item(A, ids[st], f"second finding on {st}")
        w.close(A, first)


@scen(25, "x_close_by_gate_id")
def c25_x_gid(w, stages):
    """One item, on one row; the close names that row's id, which is no item id: nothing closes."""
    ids = rows25(w, stages)
    w.item(A, ids["handoff" if "handoff" in ids else stages[0]], "the only finding")
    w.close(A, ids["handoff" if "handoff" in ids else stages[0]] + 5)


@scen(25, "b_two_open_items", fix=dict(stage="handoff", good=OPEN2, bad=OPEN1))
def c25_b(w, stages):
    ids = rows25(w, stages)
    for st in stages:
        w.item(A, ids[st], f"first finding on {st}")
        w.item(A, ids[st], f"second finding on {st}")


@scen(25, "c_open_item_on_earlier_row_only", fix=dict(stage="handoff", good=GREEN, bad=OPEN1))
def c25_c(w, stages):
    setup_inputs(w, stages)
    older = rows_for(w, A, stages, inputs=["a.md"])
    rows_for(w, A, stages, inputs=["a.md"])
    for st in stages:
        w.item(A, older[st], f"finding on an earlier {st} row")


@scen(25, "x_items_on_earlier_and_latest_row")
def c25_x_both(w, stages):
    older = rows25(w, stages)
    latest = rows_for(w, A, stages, inputs=["a.md"])
    for st in stages:
        w.item(A, older[st], f"first earlier finding on {st}")
        w.item(A, older[st], f"second earlier finding on {st}")
        w.item(A, latest[st], f"finding on the latest {st} row")


@scen(25, "x_item_on_one_stage_only")
def c25_x_one(w, stages):
    ids = rows25(w, stages)
    w.item(A, ids[stages[0]], f"finding on {stages[0]}")


@scen(25, "d_close_before_item", fix=dict(stage="handoff", good=OPEN1, bad=GREEN))
def c25_d(w, stages):
    ids = rows25(w, stages)
    for st in stages:
        iid = w.next_id("item")
        w.hclose(iid)
        w.hitem(A, ids[st], id=iid, text=f"finding on {st}")


@scen(25, "x_close_before_and_after_item")
def c25_x_ba(w, stages):
    ids = rows25(w, stages)
    for st in stages:
        iid = w.next_id("item")
        w.hclose(iid)
        w.hitem(A, ids[st], id=iid, text=f"finding on {st}")
        w.hclose(iid)


@scen(25, "e_hand_item_status_closed", fix=dict(stage="handoff", good=GREEN, bad=OPEN1))
def c25_e(w, stages):
    ids = rows25(w, stages)
    for st in stages:
        w.hitem(A, ids[st], status="closed", text=f"finding on {st}")


@scen(25, "f_hand_item_status_Open", fix=dict(stage="handoff", good=GREEN, bad=OPEN1))
def c25_f(w, stages):
    ids = rows25(w, stages)
    for st in stages:
        w.hitem(A, ids[st], status="Open", text=f"finding on {st}")


for _name, _status in (("x_hand_item_status_OPEN", "OPEN"), ("x_hand_item_status_open_then_space", "open "),
                       ("x_hand_item_status_space_then_open", " open"), ("x_hand_item_status_opened", "opened"),
                       ("x_hand_item_status_empty", "")):  # a null status is a replay fault (R-DASH-03), not a scope case
    def _status_case(w, stages, s=_status):
        ids = rows25(w, stages)
        for st in stages:
            w.hitem(A, ids[st], status=s, text=f"finding on {st}")
    scen(25, _name)(_status_case)


@scen(25, "g_item_of_other_slug", fix=dict(stage="handoff", good=OPEN1, bad=GREEN))
def c25_g(w, stages):
    ids = rows25(w, stages)
    for st in stages:
        w.item(B, ids[st], f"finding of {B} on {st}")


@scen(25, "x_two_slugs_own_items")
def c25_x_two(w, stages):
    setup_inputs(w, stages)
    w.view = [A, B]
    ia = rows_for(w, A, stages, inputs=["a.md"])
    ib = rows_for(w, B, stages, inputs=["a.md"])
    for st in stages:
        w.item(A, ia[st], f"finding of {A} on {st}")
        w.item(B, ib[st], f"first finding of {B} on {st}")
        w.item(A, ib[st], f"second finding of {A} on the {B} row of {st}")


@scen(25, "h_open_item_and_edited_input", fix=dict(stage="handoff", good=amber("input changed a.md"), bad=OPEN1))
def c25_h(w, stages):
    ids = rows25(w, stages)
    for st in stages:
        w.item(A, ids[st], f"finding on {st}")
    w.write("a.md", "edited a.md\n")


@scen(25, "x_open_item_and_wrong_hash")
def c25_x_hash(w, stages):
    setup_inputs(w, stages)
    for st in stages:
        gid = w.hgate(A, st, "pass", paths=["a.md"], input_hash="3" * 64)  # the CLI computes input_hash (0.2)
        w.item(A, gid, f"finding on {st}")  # the real CLI writes the item


@scen(25, "x_open_item_and_unparsed_inputs")
def c25_x_np(w, stages):
    setup_inputs(w, stages)
    for st in stages:
        gid = w.hgate(A, st, "pass", inputs="nonsense", input_hash=sha256_bytes(b""))  # the CLI cannot store it (0.2)
        w.item(A, gid, f"finding on {st}")  # the real CLI writes the item


@scen(25, "i_failing_latest_row_with_open_item", fix=dict(stage="handoff", good=RED, bad=OPEN1))
def c25_i(w, stages):
    ids = rows25(w, stages, status="fail")
    for st in stages:
        w.item(A, ids[st], f"finding on {st}")


@scen(25, "j_double_close", fix=dict(stage="handoff", good=GREEN, bad_outcome={"rc": 2}))
def c25_j(w, stages):
    ids = rows25(w, stages)
    for st in stages:
        iid = w.item(A, ids[st], f"finding on {st}")
        w.close(A, iid)
        w.close(A, iid)


@scen(25, "x_close_of_unknown_id")
def c25_x_unknown(w, stages):
    ids = rows25(w, stages)
    for st in stages:
        w.item(A, ids[st], f"finding on {st}")
    w.close(A, 99)


# ============================================================================================================
# C-DASH-26: the spec-inspection chip adds `not an inspection row` after reason 7, and only there
# ============================================================================================================
NIR = amber("not an inspection row")


def rows26(w, stages, checker="inspection", model="opus", status="pass", hand=False):
    """One row per stage on clean inputs, every row with the same checker and model: the real CLI for every string
    (`--model ''` stores the empty string), a hand line only where the CLI cannot write the row (a model that is no
    string, or no model key; claims 0.2). Every phase gets the odd row: no other phase may read the reason."""
    setup_inputs(w, stages)
    if hand:
        return {st: w.hgate(A, st, status, paths=inp(st), checker=checker, model=model) for st in stages}
    return {st: w.gate(A, st, status, inp(st), checker=checker, model=model) for st in stages}


SI = dict(stage="spec-inspection")


@scen(26, "a_checker_spec_check", fix=dict(SI, good=NIR, bad=GREEN))
def c26_a(w, stages):
    rows26(w, stages, checker="spec_check.py", model="opus")


@scen(26, "b_checker_inspection_no_model", fix=dict(SI, good=NIR, bad=GREEN))
def c26_b(w, stages):
    rows26(w, stages, model=None)


@scen(26, "c_model_spaces", fix=dict(SI, good=NIR, bad=GREEN))
def c26_c(w, stages):
    rows26(w, stages, model="   ")


@scen(26, "d_model_ideographic_space", fix=dict(SI, good=NIR, bad=GREEN))
def c26_d(w, stages):
    rows26(w, stages, model="\u3000")


@scen(26, "e_model_number", fix=dict(SI, good=NIR, bad=GREEN))
def c26_e(w, stages):
    rows26(w, stages, model=5, hand=True)


@scen(26, "f_checker_capital_i", fix=dict(SI, good=NIR, bad=GREEN))
def c26_f(w, stages):
    rows26(w, stages, checker="Inspection")


@scen(26, "g_failed_row_no_model", fix=dict(SI, good=RED, bad=NIR))
def c26_g(w, stages):
    rows26(w, stages, status="fail", model=None)


@scen(26, "h_review_row_wrong_checker", fix=dict(stage="review", good=GREEN, bad=NIR))
def c26_h(w, stages):
    rows26(w, stages, checker="x", model=None)


@scen(26, "i_open_item_and_wrong_checker", fix=dict(SI, good=OPEN1, bad=NIR))
def c26_i(w, stages):
    ids = rows26(w, stages, checker="x", model=None)
    for st in stages:
        w.item(A, ids[st], f"finding on {st}")


@scen(26, "j_model_padded_with_spaces", fix=dict(SI, good=GREEN, bad=NIR))
def c26_j(w, stages):
    rows26(w, stages, model="  opus  ")


@scen(26, "x_valid_row")
def c26_x_valid(w, stages):
    rows26(w, stages)


@scen(26, "x_model_empty")
def c26_x_empty(w, stages):
    rows26(w, stages, model="")  # named by the claim's Scope; the real CLI stores it


@scen(26, "x_model_one_char")
def c26_x_one(w, stages):
    rows26(w, stages, model="x")


@scen(26, "x_model_zero_width_space")
def c26_x_zw(w, stages):
    rows26(w, stages, model="\u200b")  # not white space for str.strip(): the row stays valid


@scen(26, "x_model_tab_newline")
def c26_x_tn(w, stages):
    rows26(w, stages, model="\t\n")


@scen(26, "x_model_no_break_space")
def c26_x_nb(w, stages):
    rows26(w, stages, model="\u00a0")


@scen(26, "x_model_file_separator")
def c26_x_fs(w, stages):
    rows26(w, stages, model="\x1c")  # str.strip() removes it, a strip of ASCII blanks alone does not


@scen(26, "x_model_true")
def c26_x_true(w, stages):
    rows26(w, stages, model=True, hand=True)


@scen(26, "x_model_key_absent")
def c26_x_abs(w, stages):
    rows26(w, stages, model=ABSENT, hand=True)


@scen(26, "x_checker_trailing_space")
def c26_x_ts(w, stages):
    rows26(w, stages, checker="inspection ")


@scen(26, "x_checker_upper_case")
def c26_x_up(w, stages):
    rows26(w, stages, checker="INSPECTION")


@scen(26, "x_failed_row_wrong_checker")
def c26_x_fw(w, stages):
    rows26(w, stages, status="fail", checker="spec_check.py", model="opus")


@scen(26, "x_failed_row_blank_model")
def c26_x_fb(w, stages):
    rows26(w, stages, status="fail", model="   ")


@scen(26, "x_wrong_checker_and_edited_input")
def c26_x_edit(w, stages):
    rows26(w, stages, checker="x", model=None)
    w.write("a.md", "edited a.md\n")


@scen(26, "x_wrong_checker_and_wrong_hash")
def c26_x_hash(w, stages):
    setup_inputs(w, stages)
    for st in stages:
        w.hgate(A, st, "pass", paths=inp(st), input_hash="4" * 64, checker="x", model=None)


# ============================================================================================================
# C-DASH-27: the dashboard-match chip measures ledger time minus the row's `at`, read naively
# ============================================================================================================
DM = "dashboard-match"
OLDER = amber("older than 24 h")
UNKNOWN = amber("age unknown")
OPEN_ONE = amber("open findings 1")


def at_of(dt):
    return dt.strftime(AT_FMT)


def plus(seconds):
    """The `at` of a line `seconds` after the row of the case (BASE_AT)."""
    return at_of(BASE_AT + timedelta(seconds=seconds))


def match_row(w, newest, row_at=None, status="pass", report=None):
    """Slug A: one dashboard-match hand row whose `at` the case names, then an artifact line holding the newest `at` of the
    ledger (None: no later line). Every line carries a literal `at`, so a stored case keeps it. Returns the gate id."""
    w.write("a.md", "content of a.md\n")
    gid = w.hgate(A, DM, status, paths=["a.md"], at=row_at if row_at is not None else plus(0), report=report)
    if newest is not None:
        w.hartifact(A, at=newest)
    return gid


@scen(27, "a_25h_row", fix=dict(stage=DM, good=OLDER, bad=aged(25)))
def c27_a(w, stages):
    match_row(w, plus(25 * 3600))


@scen(27, "b_exactly_86400s", fix=dict(stage=DM, good=aged(24), bad=OLDER))
def c27_b(w, stages):
    match_row(w, plus(86400))


@scen(27, "c_23h_59m_59s", fix=dict(stage=DM, good=aged(23), bad=aged(24)))
def c27_c(w, stages):
    match_row(w, plus(86399))


@scen(27, "d_space_separator", fix=dict(stage=DM, good=UNKNOWN, bad=aged(1)))
def c27_d(w, stages):
    match_row(w, plus(3600), row_at="2026-11-20 10:00:00")


@scen(27, "e_zulu_suffix", fix=dict(stage=DM, good=UNKNOWN, bad=aged(1)))
def c27_e(w, stages):
    match_row(w, plus(3600), row_at="2026-11-20T10:00:00Z")


@scen(27, "f_newest_artifact_zzz", fix=dict(stage=DM, good=UNKNOWN, bad=aged(0)))
def c27_f(w, stages):
    match_row(w, "zzz")


@scen(27, "g_newest_on_item_close", fix=dict(stage=DM, good=OLDER, bad=aged(0)))
def c27_g(w, stages):
    gid = match_row(w, None)
    iid = w.hitem(A, gid, at=plus(1))
    w.hclose(iid, at=plus(25 * 3600))  # the newest `at` of the ledger sits on an item_close line


@scen(27, "h_newest_on_middle_line", fix=dict(stage=DM, good=aged(5), bad_ledger_time="last-line-at"))
def c27_h(w, stages):
    match_row(w, plus(5 * 3600))  # artifact 1: the middle line, the newest `at`
    w.hartifact(A, at=plus(1))    # artifact 2: the last line and the highest id, with an older `at`


@scen(27, "i_max_age_hours_in_config", fix=dict(stage=DM, good=aged(23), bad=OLDER))
def c27_i(w, stages):
    match_row(w, plus(23 * 3600))
    w.write(".truth/pipeline.toml", "max_age_hours = 1\n")


@scen(27, "j_failed_25h_row", fix=dict(stage=DM, good=RED, bad=OLDER))
def c27_j(w, stages):
    match_row(w, plus(25 * 3600), status="fail")


@scen(27, "k_open_item_on_25h_row", fix=dict(stage=DM, good=OPEN_ONE, bad=OLDER))
def c27_k(w, stages):
    gid = match_row(w, plus(25 * 3600))
    w.hitem(A, gid, at=plus(1))


@scen(27, "l_no_row", fix=dict(stage=DM, good=GREY_MATCH, bad=GREY))
def c27_l(w, stages):
    w.write("a.md", "content of a.md\n")
    w.gate(A, "spec", "pass", ["a.md"])  # the ledger holds a line, and slug A holds no dashboard-match row


def _age_case(seconds):
    def fn(w, stages):
        match_row(w, plus(seconds))
    return fn


for _name, _sec in (("x_age_0s", 0), ("x_age_3599s", 3599), ("x_age_3600s", 3600), ("x_age_5400s", 5400),
                    ("x_age_7199s", 7199), ("x_age_23h", 23 * 3600), ("x_age_86401s", 86401), ("x_age_48h", 48 * 3600)):
    scen(27, _name)(_age_case(_sec))


def _at_case(value):
    def fn(w, stages):
        match_row(w, plus(3600), row_at=value)
    return fn


for _name, _val in (("x_at_plus_zero_offset", "2026-11-20T10:00:00+00:00"), ("x_at_fraction", "2026-11-20T10:00:00.5"),
                    ("x_at_date_only", "2026-11-20"), ("x_at_trailing_space", "2026-11-20T10:00:00 ")):
    scen(27, _name)(_at_case(_val))


@scen(27, "x_at_unpadded_hour")
def c27_x_unpadded(w, stages):
    """The time oracle (strptime with %H) reads a one-digit hour: the row at `2026-11-20T9:00:00` and the newest line at
    `2026-11-20T9:30:00` give 1 800 s (`passed, 0 h old`), never `age unknown` from a reader stricter than the oracle."""
    match_row(w, "2026-11-20T9:30:00", row_at="2026-11-20T9:00:00")


@scen(27, "x_negative_age")
def c27_x_negative(w, stages):
    """`ledger_time` is the greatest STRING `at`: `2026-11-20T9:00:00` sorts above the row's `2026-11-20T10:30:00` yet
    reads 1.5 h earlier, so age = -5 400 s and n = floor(-5 400 / 3 600) = -2 (`passed, -2 h old`), never a truncated
    -1, a clamped 0 or the 1 of an absolute value."""
    match_row(w, "2026-11-20T9:00:00", row_at="2026-11-20T10:30:00")


@scen(27, "x_newest_at_on_other_slug")
def c27_x_other(w, stages):
    match_row(w, None)
    w.hartifact(B, at=plus(25 * 3600))  # a line of a slug the run does not show still sets the ledger time


@scen(27, "x_latest_row_decides_age")
def c27_x_latest(w, stages):
    w.write("a.md", "content of a.md\n")
    w.hgate(A, DM, "pass", paths=["a.md"], at=plus(0))
    w.hgate(A, DM, "pass", paths=["a.md"], at=plus(23 * 3600))  # the latest row (highest id): 2 h before the newest line
    w.hartifact(A, at=plus(25 * 3600))


@scen(27, "x_latest_row_has_older_at")
def c27_x_older(w, stages):
    w.write("a.md", "content of a.md\n")
    w.hgate(A, DM, "pass", paths=["a.md"], at=plus(23 * 3600))
    w.hgate(A, DM, "pass", paths=["a.md"], at=plus(0))  # the latest row (highest id) holds the older `at`
    w.hartifact(A, at=plus(25 * 3600))


@scen(27, "x_all_phases_25h")
def c27_x_all(w, stages):
    """Every gate phase holds a passing 25 h old row: only the dashboard-match chip reads the age."""
    setup_inputs(w, stages)
    for st in stages:
        w.hgate(A, st, "pass", paths=inp(st), at=plus(0))
    w.hartifact(A, at=plus(25 * 3600))


@scen(27, "x_max_age_hours_in_dashboard_table")
def c27_x_table(w, stages):
    match_row(w, plus(23 * 3600))
    w.write(".truth/pipeline.toml", "[dashboard]\nmax_age_hours = 1\n")


@scen(27, "x_max_age_hours_in_row_report")
def c27_x_report(w, stages):
    match_row(w, plus(23 * 3600), report='{"max_age_hours": 1}')


@scen(27, "x_old_row_and_edited_input")
def c27_x_edit(w, stages):
    match_row(w, plus(25 * 3600))
    w.write("a.md", "edited a.md\n")  # reasons 1 to 7 come before the age


@scen(27, "x_unparsable_at_and_edited_input")
def c27_x_uedit(w, stages):
    match_row(w, plus(3600), row_at="2026-11-20 10:00:00")
    w.write("a.md", "edited a.md\n")


@scen(27, "x_old_row_and_wrong_hash")
def c27_x_hash(w, stages):
    w.write("a.md", "content of a.md\n")
    w.hgate(A, DM, "pass", paths=["a.md"], at=plus(0), input_hash="5" * 64)
    w.hartifact(A, at=plus(25 * 3600))


@scen(27, "x_newest_at_is_null")
def c27_x_null(w, stages):
    match_row(w, None)
    w.hand({"op": "artifact", "id": 1, "slug": A, "kind": "spec", "path": "a.md", "sha256": sha256_bytes(b"x"),
            "stage": None, "commit_sha": None, "at": None})  # a line with no string `at` never sets the ledger time


@scen(27, "x_newest_on_middle_of_2001_lines")
def c27_x_big(w, stages):
    """2 001 lines: the row, then 2 000 artifact lines. The newest `at` sits on artifact 1000 (line 1001), whose id is lower
    than the last line's, so a build that reads the head, the tail or the highest id shows."""
    w.write("a.md", "content of a.md\n")
    w.hgate(A, DM, "pass", paths=["a.md"], at=plus(0))
    for i in range(1, 2001):
        w.hartifact(A, at=plus(7 * 3600 if i == 1000 else i), id=i)


@scen(27, "x_cli_row_alone")
def c27_x_cli(w, stages):
    w.write("a.md", "content of a.md\n")
    w.gate(A, DM, "pass", ["a.md"])  # the clock's `at`; the row is the only line


@scen(27, "x_cli_row_then_cli_artifact")
def c27_x_cli2(w, stages):
    w.write("a.md", "content of a.md\n")
    w.gate(A, DM, "pass", ["a.md"])
    w.artifact(A)


def _cli_age_case(seconds):
    def fn(w, stages):
        w.write("a.md", "content of a.md\n")
        w.gate(A, DM, "pass", ["a.md"])  # a row the real CLI wrote, with the clock's `at`
        row_at = w.raw_records()[-1]["at"]
        w.hartifact(A, at=at_of(datetime.strptime(row_at, AT_FMT) + timedelta(seconds=seconds)))
    return fn


for _name, _sec in (("x_cli_row_plus_3599s", 3599), ("x_cli_row_plus_23h", 23 * 3600), ("x_cli_row_plus_86399s", 86399),
                    ("x_cli_row_plus_86400s", 86400), ("x_cli_row_plus_86401s", 86401), ("x_cli_row_plus_25h", 25 * 3600)):
    scen(27, _name)(_cli_age_case(_sec))


# the ages of the claim's scope, one slug each over one shared ledger time: the whole hours of a literal table
AGE_TABLE = {0: aged(0), 59: aged(0), 3599: aged(0), 3600: aged(1), 3601: aged(1), 5400: aged(1), 7199: aged(1),
             7200: aged(2), 43200: aged(12), 82800: aged(23), 86399: aged(23), 86400: aged(24), 86401: OLDER,
             90000: OLDER, 172800: OLDER}


def age_slug(seconds):
    return f"acme-age-{seconds}"


@scen(27, "x_age_table")
def c27_x_table_all(w, stages):
    w.write("a.md", "content of a.md\n")
    w.view = [age_slug(s) for s in AGE_TABLE]
    newest = max(AGE_TABLE)
    for s in AGE_TABLE:
        w.hgate(age_slug(s), DM, "pass", paths=["a.md"], at=plus(newest - s))
    w.hartifact(A, at=plus(newest))


# ============================================================================================================
# C-DASH-28: design-signoff and demo read the slug's elements and each one's latest admitted sign-off
# ============================================================================================================
DS, DEMO = "design-signoff", "demo"
E1, E2 = "E-1", "E-2"


def seed(w):
    """One ledger line that is no link and no sign-off (a spec artifact of slug A): write mode needs a ledger file."""
    w.write("a.md", "content of a.md\n")
    w.artifact(A)


def link_elements(w, slug, *names):
    """One real `ledger.py link` per name: the from side is the element, the to side an invented requirement."""
    for n in names:
        w.link(slug, f"element:{n}")


@scen(28, "a_no_element_link", fix=dict(stage=DS, good=GREY, bad=GREEN))
def c28_a(w, stages):
    seed(w)


@scen(28, "b_two_elements_one_unsigned", fix=dict(stage=DS, good=GREY, bad=GREEN))
def c28_b(w, stages):
    link_elements(w, A, E1, E2)
    w.signoff(A, E1, "D-1", "yes")


@scen(28, "c_no_on_one_other_unsigned", fix=dict(stage=DS, good=RED, bad=GREY))
def c28_c(w, stages):
    link_elements(w, A, E1, E2)
    w.signoff(A, E1, "D-1", "no")


@scen(28, "d_no_then_later_yes", fix=dict(stage=DS, good=GREEN, bad=RED))
def c28_d(w, stages):
    link_elements(w, A, E1, E2)
    w.signoff(A, E1, "D-1", "yes")
    w.signoff(A, E2, "D-2", "no")
    w.signoff(A, E2, "D-3", "yes")


@scen(28, "e_hand_ids_9_no_then_5_yes", fix=dict(stage=DS, good=RED, bad=GREEN))
def c28_e(w, stages):
    link_elements(w, A, E1)
    w.hsignoff(A, E1, "D-1", "no", id=9)   # file order: id 9 first, id 5 last; the highest id decides
    w.hsignoff(A, E1, "D-2", "yes", id=5)


@scen(28, "f_only_demo1_yes_design_signoff", fix=dict(stage=DS, good=GREY, bad=GREEN))
def c28_f(w, stages):
    link_elements(w, A, E1)
    w.signoff(A, E1, "DEMO-1", "yes")


@scen(28, "g_only_lowercase_demo1_yes_demo", fix=dict(stage=DEMO, good=GREY, bad=GREEN))
def c28_g(w, stages):
    link_elements(w, A, E1)
    w.signoff(A, E1, "demo-1", "yes")


@scen(28, "h_yes_under_other_slug", fix=dict(stage=DS, good=GREEN, bad=GREY))
def c28_h(w, stages):
    link_elements(w, A, E1)
    w.signoff(B, E1, "D-1", "yes")


@scen(28, "i_other_slug_link_signed", fix=dict(stage=DS, good=GREY, bad=GREEN))
def c28_i(w, stages):
    link_elements(w, B, E1)
    w.signoff(B, E1, "D-1", "yes")


@scen(28, "j_from_kind_requirement", fix=dict(stage=DS, good=GREY, bad=GREEN))
def c28_j(w, stages):
    w.link(A, f"requirement:{E1}", "claim:C-1")
    w.signoff(A, E1, "D-1", "yes")


@scen(28, "k_two_elements_amber_unsigned", fix=dict(stage=DS, good=GREY, bad=amber("unsigned")))
def c28_k(w, stages):
    c28_b(w, stages)


# -- two elements: every pair of latest verdicts (yes, no, no row) --
def _pair_case(v1, v2):
    def fn(w, stages):
        link_elements(w, A, E1, E2)
        for e, v in ((E1, v1), (E2, v2)):
            if v:
                w.signoff(A, e, f"D-{e}", v)
    return fn


for _v1, _v2 in (("yes", "yes"), ("yes", "no"), ("no", "yes"), ("no", "no"), ("yes", None), (None, "yes"),
                 ("no", None), (None, None)):
    scen(28, f"x_pair_{_v1 or 'none'}_{_v2 or 'none'}")(_pair_case(_v1, _v2))


@scen(28, "x_one_element_yes")
def c28_x_one_yes(w, stages):
    link_elements(w, A, E1)
    w.signoff(A, E1, "D-1", "yes")


@scen(28, "x_one_element_no")
def c28_x_one_no(w, stages):
    link_elements(w, A, E1)
    w.signoff(A, E1, "D-1", "no")


@scen(28, "x_one_element_unsigned")
def c28_x_one_none(w, stages):
    link_elements(w, A, E1)


def _many(unsigned=(), no=()):
    def fn(w, stages):
        names = [f"E-{i:02d}" for i in range(1, 13)]
        link_elements(w, A, *names)
        for n in names:
            if n not in unsigned:
                w.signoff(A, n, "D-1", "no" if n in no else "yes")
    return fn


scen(28, "x_twelve_elements_all_yes")(_many())
scen(28, "x_twelve_elements_last_unsigned")(_many(unsigned=("E-12",)))
scen(28, "x_twelve_elements_one_no_in_middle")(_many(no=("E-06",)))
scen(28, "x_twelve_elements_no_and_unsigned")(_many(unsigned=("E-12",), no=("E-03",)))


# -- the rows of one element, in the order the CLI numbered them: the highest id decides --
def _history(*verdicts):
    def fn(w, stages):
        link_elements(w, A, E1)
        for i, v in enumerate(verdicts, 1):
            w.signoff(A, E1, f"D-{i}", v)
    return fn


for _vs in (("yes", "no"), ("no", "yes"), ("no", "yes", "no"), ("yes", "no", "yes")):
    scen(28, "x_history_" + "_".join(_vs))(_history(*_vs))


# -- elements: a link counted once, an exact from_kind, the slug's own links --
@scen(28, "x_element_linked_twice")
def c28_x_twice(w, stages):
    link_elements(w, A, E1, E1)
    w.signoff(A, E1, "D-1", "yes")


@scen(28, "x_element_linked_twice_other_unsigned")
def c28_x_twice2(w, stages):
    link_elements(w, A, E1, E1, E2)
    w.signoff(A, E1, "D-1", "yes")


@scen(28, "x_element_linked_to_two_targets")
def c28_x_twice3(w, stages):
    w.link(A, f"element:{E1}", "requirement:R-1")
    w.link(A, f"element:{E1}", "claim:C-1")
    w.signoff(A, E1, "D-1", "yes")


@scen(28, "x_unlinked_element_signed")
def c28_x_unlinked(w, stages):
    seed(w)
    w.signoff(A, E1, "D-1", "yes")  # sign-off rows name no element of the slug: only its links do


@scen(28, "x_element_only_as_to_kind")
def c28_x_to(w, stages):
    w.link(A, "requirement:R-1", f"element:{E1}")
    w.signoff(A, E1, "D-1", "yes")


@scen(28, "x_from_kind_claim_test_commit")
def c28_x_kinds(w, stages):
    w.link(A, "claim:C-1", "test:T-1")
    w.link(A, "test:T-1", "commit:abc123")
    w.link(A, "commit:abc123", "requirement:R-1")
    for ident in ("C-1", "T-1", "abc123"):
        w.signoff(A, ident, "D-1", "yes")


def _kind_case(kind):
    def fn(w, stages):
        seed(w)
        w.hlink(A, kind, E1)  # the CLI refuses a kind outside its list: a hand line
        w.signoff(A, E1, "D-1", "yes")
    return fn


for _tag, _kind in (("Element", "Element"), ("ELEMENT", "ELEMENT"), ("element_trailing_space", "element "),
                    ("element_leading_space", " element"), ("elements", "elements"), ("empty", "")):
    scen(28, "x_from_kind_" + _tag)(_kind_case(_kind))


@scen(28, "x_other_slug_link_adds_none")
def c28_x_b1(w, stages):
    link_elements(w, A, E1)
    link_elements(w, B, E2)
    w.signoff(A, E1, "D-1", "yes")
    w.signoff(B, E2, "D-1", "no")  # B's element carries a `no`: it is no element of A


@scen(28, "x_other_slug_link_unsigned_adds_none")
def c28_x_b2(w, stages):
    link_elements(w, A, E1)
    link_elements(w, B, E2)
    w.signoff(A, E1, "D-1", "yes")


@scen(28, "x_both_slugs_in_view")
def c28_x_b3(w, stages):
    w.view = [A, B]
    link_elements(w, A, E1)
    link_elements(w, B, E2)
    w.signoff(A, E1, "D-1", "yes")
    w.signoff(B, E2, "D-1", "no")


@scen(28, "x_shared_element_two_slugs")
def c28_x_b4(w, stages):
    w.view = [A, B]
    link_elements(w, A, E1)
    link_elements(w, B, E1)
    w.signoff(A, E1, "D-1", "yes")  # one sign-off row serves both slugs


@scen(28, "x_slug_in_view_without_rows")
def c28_x_b5(w, stages):
    w.view = [A, "acme-none"]
    link_elements(w, A, E1)
    w.signoff(A, E1, "D-1", "yes")


@scen(28, "x_later_no_under_other_slug")
def c28_x_b6(w, stages):
    link_elements(w, A, E1)
    w.signoff(A, E1, "D-1", "yes")
    w.signoff(B, E1, "D-2", "no")  # the latest row of ANY slug decides


@scen(28, "x_later_yes_under_other_slug")
def c28_x_b7(w, stages):
    link_elements(w, A, E1)
    w.signoff(A, E1, "D-1", "no")
    w.signoff(B, E1, "D-2", "yes")


@scen(28, "x_other_slug_link_signed_in_view")
def c28_x_b8(w, stages):
    w.view = [A, B]
    link_elements(w, B, E1)
    w.signoff(B, E1, "D-1", "yes")  # A shows grey, B shows green


# -- decision ids: the five characters DEMO- at the first position, case-sensitive --
def _decision_case(decision):
    def fn(w, stages):
        link_elements(w, A, E1)
        w.signoff(A, E1, decision, "yes")
    return fn


for _tag, _dec in (("space_demo1", " DEMO-1"), ("demo_dash_alone", "DEMO-"), ("lower_demo1", "demo-1"),
                   ("mixed_demo1", "Demo-1"), ("demo1_no_dash", "DEMO1"), ("embedded_demo", "X-DEMO-1"),
                   ("empty", ""), ("demo_underscore", "DEMO_1"), ("demo_date", "DEMO-2026-11-20"),
                   ("demo_trailing_space", "DEMO-1 ")):
    scen(28, "x_decision_" + _tag)(_decision_case(_dec))


# -- the demo phase beside the design phase --
@scen(28, "x_demo1_yes_every_element")
def c28_x_d1(w, stages):
    link_elements(w, A, E1, E2)
    w.signoff(A, E1, "DEMO-1", "yes")
    w.signoff(A, E2, "DEMO-1", "yes")


@scen(28, "x_demo1_yes_one_element_only")
def c28_x_d2(w, stages):
    link_elements(w, A, E1, E2)
    w.signoff(A, E1, "DEMO-1", "yes")


@scen(28, "x_demo2_no_after_demo1_yes")
def c28_x_d3(w, stages):
    c28_x_d1(w, stages)
    w.signoff(A, E2, "DEMO-2", "no")


@scen(28, "x_demo_no_then_later_demo_yes")
def c28_x_d4(w, stages):
    link_elements(w, A, E1)
    w.signoff(A, E1, "DEMO-1", "no")
    w.signoff(A, E1, "DEMO-2", "yes")


@scen(28, "x_design_yes_and_demo_yes")
def c28_x_d5(w, stages):
    link_elements(w, A, E1, E2)
    for e in (E1, E2):
        w.signoff(A, e, "D-1", "yes")
        w.signoff(A, e, "DEMO-1", "yes")


@scen(28, "x_design_yes_demo_no")
def c28_x_d6(w, stages):
    link_elements(w, A, E1, E2)
    for e in (E1, E2):
        w.signoff(A, e, "D-1", "yes")
    w.signoff(A, E1, "DEMO-1", "no")
    w.signoff(A, E2, "DEMO-1", "yes")


@scen(28, "x_design_no_demo_yes")
def c28_x_d7(w, stages):
    link_elements(w, A, E1)
    w.signoff(A, E1, "D-1", "no")
    w.signoff(A, E1, "DEMO-1", "yes")


@scen(28, "x_design_yes_then_demo_no")
def c28_x_d8(w, stages):
    link_elements(w, A, E1)
    w.signoff(A, E1, "D-1", "yes")
    w.signoff(A, E1, "DEMO-1", "no")  # the later row is a demo row: design-signoff keeps its own latest


@scen(28, "x_demo_yes_then_design_no")
def c28_x_d9(w, stages):
    link_elements(w, A, E1)
    w.signoff(A, E1, "DEMO-1", "yes")
    w.signoff(A, E1, "D-1", "no")


# -- hand lines: ids the CLI would not give, in a file order the ids do not follow --
def _hand_case(prefix, *pairs):
    def fn(w, stages):
        link_elements(w, A, E1)
        for sid, v in pairs:
            w.hsignoff(A, E1, f"{prefix}{sid}", v, id=sid)
    return fn


for _prefix, _tag in (("D-", "design"), ("DEMO-", "demo")):
    for _pairs in (((5, "no"), (9, "yes")), ((9, "yes"), (5, "no")), ((9, "no"), (5, "yes")), ((9, "yes"), (10, "no")),
                   ((10, "no"), (9, "yes"))):
        scen(28, f"x_hand_{_tag}_" + "_".join(f"{i}{v}" for i, v in _pairs))(_hand_case(_prefix, *_pairs))


# -- gate rows named like the two phases change nothing (C-DASH-23) --
@scen(28, "x_gate_rows_named_like_the_phases")
def c28_x_g1(w, stages):
    w.write("a.md", "content of a.md\n")
    link_elements(w, A, E1)
    w.gate(A, DS, "pass", ["a.md"])
    w.gate(A, DEMO, "pass", ["a.md"])


@scen(28, "x_failing_gate_rows_named_like_the_phases")
def c28_x_g2(w, stages):
    w.write("a.md", "content of a.md\n")
    link_elements(w, A, E1)
    w.signoff(A, E1, "D-1", "yes")
    w.signoff(A, E1, "DEMO-1", "yes")
    w.gate(A, DS, "fail", ["a.md"])
    w.gate(A, DEMO, "fail", ["a.md"])


# -- an element id is matched whole and exactly --
@scen(28, "x_element_id_prefix_lookalike")
def c28_x_i1(w, stages):
    link_elements(w, A, "E-1", "E-10")
    w.signoff(A, "E-10", "D-1", "yes")


@scen(28, "x_element_id_case_differs")
def c28_x_i2(w, stages):
    link_elements(w, A, "E-1")
    w.signoff(A, "e-1", "D-1", "yes")


@scen(28, "x_element_id_trailing_space")
def c28_x_i3(w, stages):
    link_elements(w, A, "E-1")
    w.signoff(A, "E-1 ", "D-1", "yes")


# ============================================================================================================
# Fixture files: built from the scenarios with the real ledger.py, written only by --regen, compared by the tests
# ============================================================================================================
# The plugin scan flags a machine path in any file under the plugin root: the roots are spelled out at run time.
MACHINE_ROOTS = ("Users", "home", "root", "private", "tmp", "var", "opt", "srv", "mnt", "Volumes")
MACHINE_PATH = re.compile("/(?:" + "|".join(MACHINE_ROOTS) + ")/")
CLAIMS_DOC = os.path.join(PLUGIN, "docs", "specs", "build-dashboard-claims.md")
STAGES = {23: GATE13, 24: NONLINT12, 25: NONLINT12, 26: GATE13, 27: GATE13, 28: []}  # the phases a live case writes rows for

# Claims 0.3 and the spec's preamble: each case a Pass/fail line names runs on the starter copy (the `_starter` tests;
# the `_scope` tests run the same scenarios on P0). The spec line each list follows is named beside it.
STARTER_CASES = {
    23: ["h_passing_row_not_red", "d_no_row", "x_failed_whatever_inputs_say"],                      # R-DASH-04
    24: ["x_clean_rows", "x_edited_file", "x_deleted_file", "k_edit_undone", "a_inputs_nonsense",    # R-DASH-04
         "c_dotdot_with_file_there", "e_edit_a_delete_b", "x_delete_a_edit_b", "i_wrong_stored_hash"],
    25: ["a_one_open_item", "x_open_then_closed"],                                                   # R-DASH-04
    26: ["g_failed_row_no_model", "a_checker_spec_check", "b_checker_inspection_no_model", "x_valid_row"],  # R-DASH-05
    27: ["a_25h_row", "x_age_23h", "b_exactly_86400s", "i_max_age_hours_in_config",                   # R-DASH-05
         "x_max_age_hours_in_dashboard_table", "x_max_age_hours_in_row_report", "l_no_row"],
    28: ["a_no_element_link", "b_two_elements_one_unsigned", "x_pair_yes_no", "d_no_then_later_yes",  # R-DASH-06
         "x_demo1_yes_every_element", "x_demo1_yes_one_element_only", "x_demo2_no_after_demo1_yes"],
}
_unknown = sorted(f"{c}:{n}" for c, names in STARTER_CASES.items() for n in names if n not in SCENARIOS.get(c, {}))
if _unknown:  # a renamed scenario must not drop a Pass/fail case silently: the module fails to load, every test FAILS
    raise AssertionError(f"STARTER_CASES names cases no scenario builds: {_unknown}")


def build_fixture_file(base, claim):
    """The stored B_f cases of one claim, each built by its scenario function (real ledger.py, hand lines where it must)."""
    return {"claim": f"C-DASH-{claim}", "cases": [build_fixture_case(base, claim, n) for n in fix_names(claim)]}


def fixture_text(obj):
    return json.dumps(obj, indent=1, sort_keys=True, ensure_ascii=True) + "\n"


def regen(folder):
    """The only writer of the stored fixtures: a fresh set for every claim of this module."""
    base = tempfile.mkdtemp(prefix="chips-regen-")
    try:
        os.makedirs(folder, exist_ok=True)
        for claim in sorted(SCENARIOS):
            path = os.path.join(folder, f"C-DASH-{claim}.chips.json")
            with open(path, "w", encoding="utf-8") as f:
                f.write(fixture_text(build_fixture_file(base, claim)))
            print(path)
    finally:
        shutil.rmtree(base, ignore_errors=True)


def claim_bf_letters(claim):
    """The letters of the B_f list of one claim, read from the claims doc (a drift in the doc FAILS the test)."""
    with open(CLAIMS_DOC, "r", encoding="utf-8") as f:
        text = f.read()
    for sec in re.split(r"(?m)^#### (?=C-DASH-)", text)[1:]:
        if re.match(rf"C-DASH-{claim}\b", sec):
            start = sec.index("**B_f")
            return "".join(re.findall(r"(?m)^([a-z])\. ", sec[start:sec.index("B_o", start)]))
    raise AssertionError(f"claim {claim} not found in the claims doc")


def check_fixture_current(base, claim):
    with open(fixture_path(claim), "rb") as f:
        raw = f.read().decode("utf-8")
    hit = MACHINE_PATH.search(raw)
    assert hit is None, f"the stored fixture holds a machine path: {hit.group(0)!r}"
    stored = json.loads(raw)
    names = [c["name"] for c in stored["cases"]]
    assert "".join(n[0] for n in names) == claim_bf_letters(claim), \
        f"the stored case letters {names} differ from the B_f list of the claims doc"
    fresh = build_fixture_file(base, claim)
    assert stored["claim"] == fresh["claim"]
    assert names == [c["name"] for c in fresh["cases"]]
    for have, want in zip(stored["cases"], fresh["cases"]):
        assert have == want, f"the stored case {have['name']} differs from the one the scenario builds now (--regen)"
    assert raw == fixture_text(fresh), "the stored file is not byte-for-byte what --regen writes (a hand edit?)"


@pytest.fixture
def base(tmp_path):
    """A fresh temp base per test, removed afterwards (the disk runs low)."""
    yield tmp_path
    shutil.rmtree(tmp_path, ignore_errors=True)


def check_signoff_cells(w, obs):
    """C-DASH-28: both sign-off cells exist for every slug in view and neither is ever amber."""
    for slug in w.view:
        for phase in SIGNOFF_PHASES:
            got = obs["cells"].get(f"{slug}/{phase}")
            assert got is not None, f"no {phase} cell for {slug}"
            assert got["color"] != "amber" and got["reason"] is None, f"{slug}/{phase} reads amber: {got}"


def scope(claim, skip=()):
    return [n for n in sorted(SCENARIOS[claim]) if n not in skip]


# ============================================================================================================
# C-DASH-23 tests
# ============================================================================================================
@pytest.mark.parametrize("case", scope(23, ("floor",)))
def test_c_dash_23_scope(base, case):
    """C-DASH-23: the latest row of the slug and stage decides. Every case of the scope runs live; the block read back
    from the page equals the oracle's chip in all four keys, for every slug in view and every phase (E3)."""
    check_scope(base, 23, case, STAGES[23])


@pytest.mark.parametrize("case", STARTER_CASES[23])
def test_c_dash_23_starter(base, case):
    """C-DASH-23: claims 0.3, the latest row decides on the starter copy: the spec's passing `handoff` row reads green, no
    `claim` row reads grey `not run`, and a failed `review` row reads red whatever its inputs hold. The run writes the
    starter copy (skills/pipeline/templates/build-dashboard.html, copied beside S) to R/P, and the block read back
    equals the oracle's chip in all four keys. A missing starter FAILS."""
    check_scope(base, 23, case, STAGES[23], starter=True)


def test_c_dash_23_floor(base):
    """C-DASH-23: the floor, 13 phases x 6 cases (and a seventh slug for a deleted stored file): the live chips equal the
    chips the claim names (no row grey, passing green, failing red whatever the inputs and items say, the latest row
    decides), and equal the oracle's."""
    need_dashboard()
    w, exp = build_case(base, 23, "floor", STAGES[23])
    obs = w.observe(w.view)
    faults = verdict(exp, obs)
    assert not faults, json.dumps(faults, sort_keys=True)[:900]
    for slug, kind in FLOOR_KIND.items():
        for phase in GATE13:
            if kind == "fail":
                want = RED
            elif kind == "pass":
                want = aged(0) if phase == "dashboard-match" else GREEN
            else:
                want = GREY_MATCH if phase == "dashboard-match" else GREY
            assert obs["cells"].get(f"{slug}/{phase}") == want, f"{slug}/{phase}: want {want}"


@pytest.mark.parametrize("case", fix_names(23))
def test_c_dash_23_known_bad(base, case):
    """C-DASH-23: B_f. The stored case holds a ledger and the block a wrong build rendered from it; the verdict function
    FAILS that block (and only on the wrong cell) and passes the correct one. No dashboard.py runs."""
    check_fixture_case(base, 23, case)


@pytest.mark.parametrize("case", fix_names(23))
def test_c_dash_23_fixture_live(base, case):
    """C-DASH-23: T12. The stored B_f case runs live: the real dashboard.py renders the correct chip from the stored ledger
    and tree."""
    check_fixture_live(base, 23, case)


def test_c_dash_23_fixture_current(base):
    """C-DASH-23: the stored fixture file holds exactly the B_f cases of the claims doc, as the scenarios build them now
    with the real ledger.py, and no machine path."""
    check_fixture_current(base, 23)


def test_c_dash_23_verdict_checks_four_keys():
    """C-DASH-23: Violation, any chip that differs in any of its four keys. The verdict function flags a change in each of
    color, state, reason and text, an extra or a missing key, a missing cell, a wrong ledger_time, a timeout and a wrong
    exit, and flags nothing on the right block. No dashboard.py runs."""
    exp = {"cells": {"acme-a/review": GREEN, "acme-a/claim": amber("input changed a.md")}, "ledger_time": "2026-11-20T10:00:00"}

    def block(**over):
        obs = {"rc": 0, "timeout": False, "cells": copy.deepcopy(exp["cells"]), "ledger_time": exp["ledger_time"]}
        obs.update(over)
        return obs

    assert verdict(exp, block()) == {}, "the right block was flagged"
    for key, other in (("color", "amber"), ("state", "stale"), ("reason", "x"), ("text", "passed ")):
        obs = block()
        obs["cells"]["acme-a/review"][key] = other
        assert set(verdict(exp, obs)) == {"acme-a/review"}, f"a change of {key} went unflagged"
    obs = block()
    obs["cells"]["acme-a/claim"]["reason"] = "input changed b.md"
    assert set(verdict(exp, obs)) == {"acme-a/claim"}, "a change of the reason text went unflagged"
    obs = block()
    obs["cells"]["acme-a/review"]["extra"] = 1
    assert set(verdict(exp, obs)) == {"acme-a/review"}, "an extra key went unflagged"
    obs = block()
    del obs["cells"]["acme-a/review"]["reason"]
    assert set(verdict(exp, obs)) == {"acme-a/review"}, "a missing key went unflagged"
    obs = block()
    del obs["cells"]["acme-a/review"]
    assert set(verdict(exp, obs)) == {"acme-a/review"}, "a missing cell went unflagged"
    assert set(verdict(exp, block(ledger_time="2026-11-20T10:00:01"))) == {"ledger_time"}
    assert set(verdict(exp, block(ledger_time=None))) == {"ledger_time"}
    assert verdict(exp, block(timeout=True)) == {"outcome": "timeout"}
    assert verdict(exp, block(rc=1)) == {"outcome": "exit 1"}
    assert verdict(exp, block(rc=None, timeout=False)) == {"outcome": "exit None"}


# ============================================================================================================
# C-DASH-24 tests
# ============================================================================================================
@pytest.mark.parametrize("case", scope(24))
def test_c_dash_24_scope(base, case):
    """C-DASH-24: a passing latest row reads amber for the first of reasons 1 to 6, in the spec's order (the page strip of
    dashboard-lint left out). Every case runs live; the block read back equals the oracle's chip in all four keys."""
    check_scope(base, 24, case, STAGES[24])


@pytest.mark.parametrize("case", STARTER_CASES[24])
def test_c_dash_24_starter(base, case):
    """C-DASH-24: claims 0.3, the spec's input cases on the starter copy: a clean row green, an edited file `input changed
    a.md`, the deleted file `input missing a.md`, the edit undone green again, `"nonsense"`, `../x`, the two order pairs
    and a wrong stored hash. The run writes the starter copy (skills/pipeline/templates/build-dashboard.html, copied
    beside S) to R/P, and the block read back equals the oracle's chip in all four keys. A missing starter FAILS."""
    check_scope(base, 24, case, STAGES[24], starter=True)


@pytest.mark.parametrize("case", fix_names(24))
def test_c_dash_24_known_bad(base, case):
    """C-DASH-24: B_f. The stored case holds a row, its tree and the chip a wrong build rendered; the verdict function
    FAILS that chip (a timeout counts) and passes the correct one. No dashboard.py runs."""
    check_fixture_case(base, 24, case)


@pytest.mark.parametrize("case", fix_names(24))
def test_c_dash_24_fixture_live(base, case):
    """C-DASH-24: T12. The stored B_f case runs live on a fresh tree: the real dashboard.py renders the correct chip (a FIFO
    is never opened, so the run ends inside the timeout)."""
    check_fixture_live(base, 24, case)


def test_c_dash_24_fixture_current(base):
    """C-DASH-24: the stored fixture file holds exactly the B_f cases of the claims doc, as the scenarios build them now
    with the real ledger.py, and no machine path."""
    check_fixture_current(base, 24)


# the claim's own words for the cases no lettered B_f case pins: the oracle is checked against them, not against itself
LITERAL_24 = {"x_dot_slash_path_edited": amber("input changed ./a.md"),
              "x_dot_slash_path_deleted": amber("input missing ./a.md"),
              "x_stored_sha_upper_case": amber("input changed a.md"),
              "x_input_hash_upper_case": amber("input hash differs"),
              "x_wrong_hash_and_deleted_file": amber("input missing a.md"),
              "x_wrong_hash_and_edited_file": amber("input changed a.md")}


@pytest.mark.parametrize("case", sorted(LITERAL_24))
def test_c_dash_24_oracle_literal_cases(base, case):
    """C-DASH-24: T10. For the stored-string, exact-compare and reason-6-last cases of the scope, the oracle's chip on every
    phase the case writes equals the claim's literal reason, and the real replay takes each ledger without a fault. No
    dashboard.py runs, so a mistake of the oracle shows before any build exists."""
    w, exp = build_case(base, 24, case, STAGES[24])
    for st in STAGES[24]:
        got = exp["cells"][f"{A}/{st}"]
        assert got == LITERAL_24[case], f"{st}: the oracle says {got}, the claim says {LITERAL_24[case]}"


# ============================================================================================================
# C-DASH-25 tests
# ============================================================================================================
@pytest.mark.parametrize("case", scope(25))
def test_c_dash_25_scope(base, case):
    """C-DASH-25: reason 7 counts the open items of the latest row only, after the closes in file order. Every case runs
    live; the block read back equals the oracle's chip in all four keys."""
    check_scope(base, 25, case, STAGES[25])


@pytest.mark.parametrize("case", STARTER_CASES[25])
def test_c_dash_25_starter(base, case):
    """C-DASH-25: claims 0.3, the spec's open item on the starter copy: `open findings 1`, then green after `item --close`.
    The run writes the starter copy (skills/pipeline/templates/build-dashboard.html, copied beside S) to R/P, and the
    block read back equals the oracle's chip in all four keys. A missing starter FAILS."""
    check_scope(base, 25, case, STAGES[25], starter=True)


@pytest.mark.parametrize("case", fix_names(25))
def test_c_dash_25_known_bad(base, case):
    """C-DASH-25: B_f. The stored case holds the ledger lines and the chip a wrong build rendered; the verdict function
    FAILS that chip (a wrong exit counts) and passes the correct one. No dashboard.py runs."""
    check_fixture_case(base, 25, case)


@pytest.mark.parametrize("case", fix_names(25))
def test_c_dash_25_fixture_live(base, case):
    """C-DASH-25: T12. The stored B_f case runs live on a fresh tree: the real dashboard.py renders the correct chip."""
    check_fixture_live(base, 25, case)


def test_c_dash_25_fixture_current(base):
    """C-DASH-25: the stored fixture file holds exactly the B_f cases of the claims doc, as the scenarios build them now
    with the real ledger.py, and no machine path."""
    check_fixture_current(base, 25)


# ============================================================================================================
# C-DASH-26 tests
# ============================================================================================================
@pytest.mark.parametrize("case", scope(26))
def test_c_dash_26_scope(base, case):
    """C-DASH-26: only the spec-inspection chip adds `not an inspection row`, after reason 7. Every case runs live (all 13
    gate phases carry the odd row); the block read back equals the oracle's chip in all four keys."""
    check_scope(base, 26, case, STAGES[26])


@pytest.mark.parametrize("case", STARTER_CASES[26])
def test_c_dash_26_starter(base, case):
    """C-DASH-26: claims 0.3, the spec's four inspection cases on the starter copy, each row written by the real `ledger.py
    gate`. The run writes the starter copy (skills/pipeline/templates/build-dashboard.html, copied beside S) to R/P, and
    the block read back equals the oracle's chip in all four keys. A missing starter FAILS."""
    check_scope(base, 26, case, STAGES[26], starter=True)


@pytest.mark.parametrize("case", fix_names(26))
def test_c_dash_26_known_bad(base, case):
    """C-DASH-26: B_f. The stored case holds the row (checker, model) and the chip a wrong build rendered; the verdict
    function FAILS that chip and passes the correct one. No dashboard.py runs."""
    check_fixture_case(base, 26, case)


@pytest.mark.parametrize("case", fix_names(26))
def test_c_dash_26_fixture_live(base, case):
    """C-DASH-26: T12. The stored B_f case runs live on a fresh tree: the real dashboard.py renders the correct chip."""
    check_fixture_live(base, 26, case)


def test_c_dash_26_fixture_current(base):
    """C-DASH-26: the stored fixture file holds exactly the B_f cases of the claims doc, as the scenarios build them now
    with the real ledger.py, and no machine path."""
    check_fixture_current(base, 26)


# ============================================================================================================
# C-DASH-27 tests
# ============================================================================================================
@pytest.mark.parametrize("case", scope(27, ("x_age_table",)))
def test_c_dash_27_scope(base, case):
    """C-DASH-27: the dashboard-match chip measures ledger time minus the row's `at`, read naively, in whole hours; over
    86 400 s it is amber. Every case runs live; the block read back equals the oracle's chip and ledger_time."""
    check_scope(base, 27, case, STAGES[27])


@pytest.mark.parametrize("case", STARTER_CASES[27])
def test_c_dash_27_starter(base, case):
    """C-DASH-27: claims 0.3, the spec's age cases on the starter copy: 25 h amber, 23 h `passed, 23 h old`, exactly 24 h
    `passed, 24 h old`, whatever `max_age_hours` a config, a table or a row report holds, and no row grey `skipped or
    not run`. The run writes the starter copy (skills/pipeline/templates/build-dashboard.html, copied beside S) to R/P,
    and the block read back equals the oracle's chip in all four keys. A missing starter FAILS."""
    check_scope(base, 27, case, STAGES[27], starter=True)


def test_c_dash_27_age_table(base):
    """C-DASH-27: fifteen slugs over one ledger time: the live dashboard-match chips equal the claim's literal table of
    ages (0 s to 172 800 s) and the live ledger_time equals the newest `at` of the ledger."""
    w, exp, obs = check_scope(base, 27, "x_age_table", STAGES[27])
    for seconds, want in AGE_TABLE.items():
        assert obs["cells"].get(f"{age_slug(seconds)}/{DM}") == want, f"age {seconds} s: want {want}"
    assert obs["ledger_time"] == plus(max(AGE_TABLE))


def test_c_dash_27_oracle_age_table(base):
    """C-DASH-27: T10. The oracle's own age arithmetic equals the claim's literal table of ages (whole hours, floor of
    seconds over 3600; over 86 400 s amber) and its ledger_time the newest `at`. No dashboard.py runs, so a mistake of the
    oracle shows before any build exists."""
    w, exp = build_case(base, 27, "x_age_table", STAGES[27])
    for seconds, want in AGE_TABLE.items():
        got = exp["cells"][f"{age_slug(seconds)}/{DM}"]
        assert got == want, f"age {seconds} s: the oracle says {got}, the table says {want}"
    assert exp["ledger_time"] == plus(max(AGE_TABLE))


# the claim's own words for the one-digit hour and the negative age: (chip, ledger_time)
LITERAL_27 = {"x_at_unpadded_hour": (aged(0), "2026-11-20T9:30:00"),
              "x_negative_age": (aged(-2), "2026-11-20T9:00:00")}


@pytest.mark.parametrize("case", sorted(LITERAL_27))
def test_c_dash_27_oracle_literal_cases(base, case):
    """C-DASH-27: T10. strptime with %H takes a one-digit hour (1 800 s reads `passed, 0 h old`), and the floor of
    -5 400 s over 3 600 is -2 (`passed, -2 h old`); the ledger_time is the greatest string `at`, and the real replay takes
    each ledger without a fault. No dashboard.py runs."""
    w, exp = build_case(base, 27, case, STAGES[27])
    want, lt = LITERAL_27[case]
    got = exp["cells"][f"{A}/{DM}"]
    assert got == want, f"the oracle says {got}, the claim says {want}"
    assert exp["ledger_time"] == lt, f"the oracle's ledger_time is {exp['ledger_time']}, the claim says {lt}"


@pytest.mark.parametrize("case", fix_names(27))
def test_c_dash_27_known_bad(base, case):
    """C-DASH-27: B_f. The stored case holds the ledger lines (a literal `at` on each) and the chip or ledger_time a wrong
    build rendered; the verdict function FAILS it and passes the correct one. No dashboard.py runs."""
    check_fixture_case(base, 27, case)


@pytest.mark.parametrize("case", fix_names(27))
def test_c_dash_27_fixture_live(base, case):
    """C-DASH-27: T12. The stored B_f case runs live on a fresh tree: the real dashboard.py renders the correct chip and
    ledger_time."""
    check_fixture_live(base, 27, case)


def test_c_dash_27_fixture_current(base):
    """C-DASH-27: the stored fixture file holds exactly the B_f cases of the claims doc, as the scenarios build them now
    with the real ledger.py, and no machine path."""
    check_fixture_current(base, 27)


# ============================================================================================================
# C-DASH-28 tests
# ============================================================================================================
@pytest.mark.parametrize("case", scope(28))
def test_c_dash_28_scope(base, case):
    """C-DASH-28: design-signoff and demo read the slug's elements and each one's latest admitted sign-off. Every case runs
    live; the block read back equals the oracle's chip in all four keys, both cells exist for every slug in view and
    neither is ever amber."""
    w, exp, obs = check_scope(base, 28, case, STAGES[28])
    check_signoff_cells(w, obs)


@pytest.mark.parametrize("case", STARTER_CASES[28])
def test_c_dash_28_starter(base, case):
    """C-DASH-28: claims 0.3, the spec's sign-off sequence on the starter copy (no element, one unsigned, a `no`, a later
    `yes`, the `DEMO-1` and `DEMO-2` rows). The run writes the starter copy
    (skills/pipeline/templates/build-dashboard.html, copied beside S) to R/P, and the block read back equals the
    oracle's chip in all four keys. A missing starter FAILS."""
    w, exp, obs = check_scope(base, 28, case, STAGES[28], starter=True)
    check_signoff_cells(w, obs)


@pytest.mark.parametrize("case", fix_names(28))
def test_c_dash_28_known_bad(base, case):
    """C-DASH-28: B_f. The stored case holds the links and sign-offs and the chip a wrong build rendered; the verdict
    function FAILS that chip and passes the correct one. No dashboard.py runs."""
    check_fixture_case(base, 28, case)


@pytest.mark.parametrize("case", fix_names(28))
def test_c_dash_28_fixture_live(base, case):
    """C-DASH-28: T12. The stored B_f case runs live on a fresh tree: the real dashboard.py renders the correct chip."""
    check_fixture_live(base, 28, case)


def test_c_dash_28_fixture_current(base):
    """C-DASH-28: the stored fixture file holds exactly the B_f cases of the claims doc, as the scenarios build them now
    with the real ledger.py, and no machine path."""
    check_fixture_current(base, 28)


if __name__ == "__main__":
    if len(sys.argv) == 3 and sys.argv[1] == "--regen":
        regen(sys.argv[2])
    else:
        raise SystemExit("usage: python3 test_build_dashboard_chips.py --regen <folder>   (the tests run under pytest)")
