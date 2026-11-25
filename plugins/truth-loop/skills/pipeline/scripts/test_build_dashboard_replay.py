"""Tests for the build dashboard's ledger replay (lane: replay) -- claims C-DASH-19, C-DASH-20, C-DASH-21 and
C-DASH-22 of docs/specs/build-dashboard-claims.md (truth-loop v2, the build dashboard; step 1 of its build).

What the four claims say, in one line each:
  C-DASH-19  `dashboard.py` exits 2 exactly where `gate_phase.replay_record` or a field rule faults, names a
             faulty line, and leaves the page's bytes and `st_mtime_ns` alone.
  C-DASH-20  the field rules (R-DASH-03): which missing, null or wrong-typed fields fault a line, and which
             free fields never do.
  C-DASH-21  the slugs in view (`--slug` values, or every distinct string `slug`), their order, and the
             isolation of one slug's chips and element colors from another slug's rows.
  C-DASH-22  the block reads only `.truth/ledger.jsonl`, `.truth/pipeline.toml` and the files the rows name
             (plus the page for the lint chip): never `ledger.db`, never a clock, never the environment.

Evidence (claims section 0): every run is one `python3 -I` subprocess of `S/dashboard.py` with a PATH-only
environment, closed stdin, a fresh empty cwd and a 60 s timeout; S is a temp copy of skills/pipeline/scripts/
whose eight pinned scripts are hash-checked on every copy. The expectations come from the test's own code:
the pinned `gate_phase.replay_record` (run in a separate interpreter, never imported here), the test's own
field-rule function, and plain Python over the bytes the test wrote. Nothing here imports `dashboard.py`.
Known-bad fixtures sit at fixtures/known-bad-build-dashboard/C-DASH-<nn>.replay.json: each case holds a
recorded wrong outcome the verdict function must FAIL and the right outcome it must accept.

Status today: `dashboard.py` and the starter page do not exist. Every test that runs the script reads RED
through the missing-script trap (the script file must exist before any run, or the test fails with that
message; an interpreter exit 2 never counts as a replay fault). Tests that never run the script (the pins,
the fixtures through the verdict functions, the oracle and the helper self-checks) read GREEN today. P0, the
page text of claims section 0, stands in for the starter template, which no step has built yet.
"""
from __future__ import annotations

import ast
import concurrent.futures
import contextlib
import datetime
import hashlib
import json
import os
import queue
import random
import re
import shutil
import sqlite3
import stat
import subprocess
import sys
import tempfile
import threading
import time
from pathlib import Path

import pytest

HERE = Path(__file__).resolve().parent                      # skills/pipeline/scripts
PLUGIN = HERE.parents[2]                                    # the plugin folder
FIXDIR = PLUGIN / "fixtures" / "known-bad-build-dashboard"
TIMEOUT = 60
BASE_ENV = {"PATH": os.environ.get("PATH", "/usr/bin:/bin")}

# The eight pinned scripts (claims section 0.2): a copy in S that differs from these FAILS the run.
PINNED = {
    "ledger.py": "d5dee7bd2832221545b7805d89aa8faafca46e6cc5607605e9ce5f28426ab985",
    "gate_phase.py": "e086657ba8f0ec78153c706715bc7a3ab794de751f147f034a84113bb5e353d0",
    "truth_gate.py": "7e644d323346693bbe2cef88fa6a6f4edf72056f6d8bf3095da6a3ea9ec6578b",
    "pipeline_config.py": "e807eb6bf08389df997d54611c824ba8400bb6c6357da1b775533a8b3e7adc21",
    "spec_check.py": "4b82c10a02747db79b25c4b7500b5e138a11533db7afc0623ca8618d4c4fb25c",
    "dashboard_match.py": "16924d1593df49b4ac4fe3ba129f837dc76ffb7edf738bb8fd24ccd5c21b0396",
    "pin_pull.py": "d6149190915882e79c36c1dbcc676298bff738a2bccfa5d5d94115c4ddcd8a2f",
    "agnostic_check.py": "eac362661a05d2c9ad0c0de48061d79fab418e99a48ea538ae6e630578a58835",
}

PAGE = "docs/design/build-dashboard.html"
BEGIN = b"<!-- build-dashboard:data:begin -->"
END = b"<!-- build-dashboard:data:end -->"
P0 = (b"<!doctype html>\n<title>acme</title>\n<p>before</p>\n" + BEGIN + b"\n" + END + b"\n<p>after</p>\n")
OLD_NS = 978307200 * 10 ** 9                                # 2001-01-01: a rewrite moves the page's mtime

PHASES = ["design-signoff", "spec", "spec-inspection", "dashboard-match", "claim", "test", "review", "handoff",
          "build", "infra-proof", "codebase", "staging", "mike-test", "demo", "dashboard-lint", "trail"]
GATE_PHASES = [p for p in PHASES if p not in ("design-signoff", "infra-proof", "demo")]
RINGS = {"0": ["claim", "test", "review", "handoff", "build", "infra-proof", "codebase"],
         "1": ["spec", "spec-inspection", "dashboard-match", "staging", "dashboard-lint"],
         "2": ["mike-test"], "3": ["design-signoff", "demo", "trail"]}
GREY = {"color": "grey", "state": "not run", "reason": None, "text": "not run"}
GREY_DM = {"color": "grey", "state": "not run", "reason": None, "text": "skipped or not run"}
STATES = {"green": "passed", "amber": "stale", "red": "failed", "grey": "not run"}

BASE_FILES = {"docs/spec.md": b"# spec\n", "docs/claims.md": b"# claims\n"}
SAFE_PATH = re.compile(r"[A-Za-z0-9_@%+=:,./-]+")


# ---------------------------------------------------------------- the run, the snapshot, the delta (0.3, 0.8, 0.13)
def rmtree_force(path):
    path = Path(path)
    if not path.exists() and not path.is_symlink():
        return
    for dirpath, dirnames, filenames in os.walk(path):
        for name in dirnames + filenames:
            p = Path(dirpath, name)
            if not p.is_symlink():
                try:
                    os.chmod(p, 0o755 if p.is_dir() else 0o644)
                except OSError:
                    pass
    shutil.rmtree(path, ignore_errors=True)


def sha256_of(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def snapshot(root, skip=()):
    """Every path under root, folders included, links not followed: (type, sha256 or link target, mode, mtime)."""
    root = Path(root)
    snap = {}
    for dirpath, dirnames, filenames in os.walk(root, followlinks=False):
        for name in sorted(dirnames + filenames):
            p = Path(dirpath, name)
            rel = p.relative_to(root).as_posix()
            if any(rel == s or rel.startswith(s + "/") for s in skip):
                continue
            st = os.lstat(p)
            if stat.S_ISLNK(st.st_mode):
                snap[rel] = ("link", os.readlink(p), st.st_mode, st.st_mtime_ns)
            elif stat.S_ISDIR(st.st_mode):
                snap[rel] = ("dir", None, st.st_mode, st.st_mtime_ns)
            else:
                try:
                    digest = sha256_of(p)
                except OSError:
                    digest = "unreadable:%d" % st.st_size
                snap[rel] = ("file", digest, st.st_mode, st.st_mtime_ns)
    return snap


def delta(before, after):
    """The changed paths: entries that differ, appear or vanish, minus folders whose only diff is mtime while a
    direct child is in the delta (claims section 0)."""
    changed = {p for p in set(before) | set(after) if before.get(p) != after.get(p)}
    parents = {p.rsplit("/", 1)[0] if "/" in p else "" for p in changed}
    out = set()
    for p in changed:
        b, a = before.get(p), after.get(p)
        if b and a and b[0] == "dir" and a[0] == "dir" and b[:3] == a[:3] and p in parents:
            continue
        out.add(p)
    return out


class Res:
    def __init__(self, rc, out, err, changed):
        self.rc, self.out, self.err, self.changed = rc, out, err, changed


class Rig:
    """One fresh temp root T with S (the script copy, pins checked), R = T/acme and a fresh empty cwd per run."""

    def __init__(self):
        self.T = Path(tempfile.mkdtemp(prefix="bdr_")).resolve()
        self.S = self.T / "S"
        self.R = self.T / "acme"
        self.cwd = self.T / "cwd"
        assert SAFE_PATH.fullmatch(str(self.R)), "R's absolute path leaves [A-Za-z0-9_@%+=:,./-]: %s" % self.R
        shutil.copytree(HERE, self.S, ignore=shutil.ignore_patterns("__pycache__", "test_*.py"))
        self.skip = ()
        self.check_pins()

    def check_pins(self):
        bad = [n for n, want in PINNED.items() if sha256_of(self.S / n) != want]
        assert not bad, "pinned scripts differ from the pins in S: %s" % bad

    def close(self):
        rmtree_force(self.T)

    def fresh_cwd(self):
        rmtree_force(self.cwd)
        self.cwd.mkdir()
        return self.cwd

    def reset_repo(self, ledger=b"", page=P0, files=None, toml=None, db=None):
        """R from scratch: the page (an old mtime), the files the rows name, .truth/ledger.jsonl (None: no
        .truth at all), an optional pipeline.toml and an optional ledger.db (db-free unless a case says so)."""
        rmtree_force(self.R)
        (self.R / "docs" / "design").mkdir(parents=True)
        if page is not None:
            (self.R / PAGE).write_bytes(page)
            os.utime(self.R / PAGE, ns=(OLD_NS, OLD_NS))
        for rel, data in (BASE_FILES if files is None else files).items():
            (self.R / rel).parent.mkdir(parents=True, exist_ok=True)
            (self.R / rel).write_bytes(data)
        if ledger is not None:
            (self.R / ".truth").mkdir()
            (self.R / ".truth" / "ledger.jsonl").write_bytes(ledger)
            if toml is not None:
                (self.R / ".truth" / "pipeline.toml").write_text(toml)
            if db is not None:
                (self.R / ".truth" / "ledger.db").write_bytes(db)

    def args(self, slugs=(), check=False, page=PAGE):
        a = ["--repo", str(self.R), "--page", page]
        for s in slugs:
            a += ["--slug", s]
        return a + (["--check"] if check else [])

    def run(self, argv, env=None, script="dashboard.py", base=None):
        """One run of S/<script>: python3 -I, PATH-only env (plus env), closed stdin, 60 s. The script file
        must exist, or the test FAILS here (a missing script makes the interpreter exit 2: never a pass)."""
        path = (base or self.S) / script
        assert path.is_file(), ("%s is not built yet: no run of it can pass (the missing-script trap, a check that "
                                "cannot run FAILS)" % script)
        e = dict(BASE_ENV)
        e.update(env or {})
        try:
            p = subprocess.run([sys.executable, "-I", str(path)] + list(argv), cwd=self.fresh_cwd(), env=e,
                               stdin=subprocess.DEVNULL, capture_output=True, timeout=TIMEOUT)
        except subprocess.TimeoutExpired:
            pytest.fail("%s ran longer than %d s" % (script, TIMEOUT))
        return p.returncode, p.stdout, p.stderr

    def observe(self, argv, env=None, snap="R", base=None):
        """run() between two snapshots of R (or of T); the delta over the same root."""
        root = self.R if snap == "R" else self.T
        self.fresh_cwd()
        before = snapshot(root, self.skip)
        rc, out, err = self.run(argv, env, base=base)
        after = snapshot(root, self.skip)
        return Res(rc, out, err, sorted(delta(before, after)))


# ---------------------------------------------------------------- block helpers (0.4)
OPEN = b'\n<script type="application/json" id="build-data">'
CLOSE = b"</script>\n"


def region(b):
    return b[b.index(BEGIN) + len(BEGIN):b.index(END)]


def strip(b):
    i, j = b.index(BEGIN) + len(BEGIN), b.index(END)
    return b[:i] + b"\n" + b[j:]


def W(block):
    return OPEN + block + CLOSE


def read_block(b):
    """One BEGIN, one END, BEGIN first, region == W(block) for a block with no '<'; the parsed block."""
    assert b.count(BEGIN) == 1 and b.count(END) == 1 and b.index(BEGIN) < b.index(END), "markers broken"
    r = region(b)
    assert r.startswith(OPEN) and r.endswith(CLOSE) and len(r) >= len(OPEN) + len(CLOSE), "region is no W(block)"
    block = r[len(OPEN):len(r) - len(CLOSE)]
    assert b"<" not in block, "block holds a '<'"
    assert r == W(block)
    return json.loads(block.decode("utf-8"))


def E(obj):
    """The block's canonical text: sorted keys, compact, ASCII, and <, > and & as \\u escapes."""
    s = json.dumps(obj, sort_keys=True, separators=(",", ":"), ensure_ascii=True)
    return s.replace("<", "\\u003c").replace(">", "\\u003e").replace("&", "\\u0026")


def strict_text(b):
    try:
        return b.decode("utf-8")
    except UnicodeDecodeError:
        return None


def one_line(b):
    """One stderr or stdout line: strict UTF-8, at most one trailing newline, no other newline; else None."""
    s = strict_text(b)
    if s is None:
        return None
    if s.endswith("\n"):
        s = s[:-1]
    return None if "\n" in s else s


def json_line(b):
    """The exit 0/1 JSON line: ([key, value] pairs, None) or (None, why). Keys must read ok, out, changed."""
    s = one_line(b)
    if s is None or s == "":
        return None, "stdout is not one strict UTF-8 line"
    try:
        pairs = json.loads(s, object_pairs_hook=list)
    except ValueError:
        return None, "stdout is not JSON"
    if not isinstance(pairs, list) or [k for k, _ in pairs] != ["ok", "out", "changed"]:
        return None, "stdout keys are not ok, out, changed in order"
    return pairs, None


def hand_line(rec):
    return (json.dumps(rec, sort_keys=True) + "\n").encode("utf-8")


# ---------------------------------------------------------------- the replay oracle (0.10): pinned gate_phase
_ORACLE_SRC = r'''
import json, os, sys, tempfile
sys.dont_write_bytecode = True
sys.path.insert(0, sys.argv[1])
import gate_phase
blobs = json.loads(sys.stdin.read())
out = []
with tempfile.TemporaryDirectory() as d:
    p = os.path.join(d, "ledger.jsonl")
    for h in blobs:
        with open(p, "wb") as f:
            f.write(bytes.fromhex(h))
        out.append(gate_phase.replay_record(p)[0])
sys.stdout.write(json.dumps(out))
'''
_oracle_lock = threading.Lock()
_oracle_cache = {}
_oracle_dir = []


def _oracle_home():
    if not _oracle_dir:
        d = Path(tempfile.mkdtemp(prefix="bdo_")).resolve()
        for n in PINNED:
            shutil.copy(HERE / n, d / n)
            assert sha256_of(d / n) == PINNED[n], "pinned %s differs from its pin" % n
        _oracle_dir.append(d)
    return _oracle_dir[0]


def oracle(blobs):
    """replay_record's fault text (or None) for each file in blobs, from the pinned gate_phase run in its own
    interpreter. Results are cached by file bytes; one subprocess serves every uncached file at once."""
    with _oracle_lock:
        todo = sorted({b for b in blobs if b not in _oracle_cache})
        if todo:
            home = _oracle_home()
            p = subprocess.run([sys.executable, "-I", "-B", "-c", _ORACLE_SRC, str(home)], cwd=str(home),
                               input=json.dumps([b.hex() for b in todo]).encode(), capture_output=True,
                               env=dict(BASE_ENV), timeout=TIMEOUT * 4)
            assert p.returncode == 0, "oracle failed: %s" % p.stderr.decode("utf-8", "replace")[-400:]
            for b, fault in zip(todo, json.loads(p.stdout)):
                _oracle_cache[b] = fault
        return [_oracle_cache[b] for b in blobs]


def oracle_line_no(fault):
    """The line number inside a replay_record fault text, or None."""
    for pat in (r"unreplayable line (\d+):", r"duplicate \w+ id -?\d+ at line (\d+)",
                r"no final newline after line (\d+):"):
        m = re.match(pat, fault or "")
        if m:
            return int(m.group(1))
    return None


# ---------------------------------------------------------------- the field rules (R-DASH-03, C-DASH-20)
REQUIRED = {"gate": ("slug", "stage", "checker", "status", "input_hash", "at"),
            "signoff": ("slug", "element_id", "decision_id", "verdict", "at"),
            "link": ("slug", "from_kind", "from_id", "at")}
FREE = {"gate": ("inputs", "report", "model"), "link": ("to_kind", "to_id", "pin"),
        "item": ("slug", "text", "closed_by"), "signoff": ("owner",)}


def field_fault(rec):
    """The test's own field-rule function: why a replayable line breaks a field rule, or None. It reads the
    parsed JSON line itself, so `true` never passes for an integer and `"3"` never for a number (T4)."""
    op = rec.get("op")
    if op in REQUIRED:
        for k in REQUIRED[op]:
            if type(rec.get(k)) is not str:
                return "%s.%s is missing or not a string" % (op, k)
        if rec["at"] == "":
            return "%s.at is empty" % op
        if op == "gate" and rec["status"] not in ("pass", "fail"):
            return "gate.status is neither pass nor fail"
        if op == "signoff" and rec["verdict"] not in ("yes", "no"):
            return "signoff.verdict is neither yes nor no"
    elif op == "item":
        if type(rec.get("gate_id")) is not int:
            return "item.gate_id is missing or not an integer"
        for k in ("status", "at"):
            if type(rec.get(k)) is not str:
                return "item.%s is missing or not a string" % k
        if rec["at"] == "":
            return "item.at is empty"
    return None


def analyze(f):
    """faulty(f) and slugs(f) for the file bytes f, by the claim's own formula: alone(f) from the oracle run on
    each line alone, field(f) from field_fault, repeats of an earlier (op, id) except item_close, and the last
    line when the final newline is missing."""
    pieces = f.split(b"\n")
    unfinished = bool(f) and not f.endswith(b"\n")
    lines = pieces if unfinished else pieces[:-1]
    alone_faults = oracle([p + b"\n" for p in lines])
    alone = {n for n, fault in enumerate(alone_faults, 1) if fault}
    field, dup, seen, slugs = set(), set(), set(), set()
    blank = True
    for n, piece in enumerate(lines, 1):
        text = strict_text(piece)
        if text is not None and text.strip():
            blank = False
        elif text is None:
            blank = False
        rec = None
        if text is not None and text.strip():
            try:
                rec = json.loads(text)
            except ValueError:
                rec = None
        if isinstance(rec, dict) and isinstance(rec.get("op"), str) and "id" in rec:
            key = (rec["op"], json.dumps(rec["id"]))
            if key in seen and rec["op"] != "item_close":
                dup.add(n)
            seen.add(key)
        if n not in alone and isinstance(rec, dict):
            if field_fault(rec):
                field.add(n)
            elif rec.get("op") != "item_close" and isinstance(rec.get("slug"), str):
                slugs.add(rec["slug"])
    last = {len(lines)} if unfinished else set()
    return {"faulty": alone | field | dup | last, "alone": alone, "field": field, "dup": dup, "last": last,
            "slugs": sorted(slugs), "blank_only": blank, "oracle": oracle([f])[0]}


# ---------------------------------------------------------------- a good ledger (0.9) and the rows the cases edit
def ihash(files):
    """The test's own input_hash: sha256 over the sorted unique `path sha256` lines joined by a newline, with the
    stored `inputs` text. It agrees with the pinned ledger.input_hash (checked once, by hand, at write time)."""
    pairs = sorted({(p, hashlib.sha256(d).hexdigest()) for p, d in files.items()})
    return (hashlib.sha256("\n".join("%s %s" % x for x in pairs).encode("utf-8")).hexdigest(),
            json.dumps([{"path": p, "sha256": s} for p, s in pairs]))


IH, INPUTS = ihash(BASE_FILES)
SPEC_SHA = hashlib.sha256(BASE_FILES["docs/spec.md"]).hexdigest()
FIRST_LINE = {"artifact": 1, "gate": 2, "link": 4, "item": 5, "signoff": 6, "item_close": 11}


def good_rows():
    """The twelve-line good ledger every case edits: all five row kinds and item_close, two slugs (a, b), ids per
    op (artifact 1 and gate 1 share an id, as they do in a real ledger), item 1 closed on line 11."""
    return [
        {"op": "artifact", "id": 1, "slug": "a", "kind": "spec", "path": "docs/spec.md", "sha256": SPEC_SHA,
         "stage": "spec", "commit_sha": "c0ffee1", "at": "2026-03-01T09:00:00"},
        {"op": "gate", "id": 1, "slug": "a", "stage": "spec", "checker": "spec_check", "status": "pass",
         "input_hash": IH, "inputs": INPUTS, "report": "", "model": "", "at": "2026-03-01T09:05:00"},
        {"op": "gate", "id": 2, "slug": "a", "stage": "claim", "checker": "claims_check", "status": "pass",
         "input_hash": IH, "inputs": INPUTS, "report": "", "model": "", "at": "2026-03-01T09:10:00"},
        {"op": "link", "id": 1, "slug": "a", "from_kind": "element", "from_id": "E-ACME-01", "to_kind": "test",
         "to_id": "T-1", "pin": "", "at": "2026-03-01T09:11:00"},
        {"op": "item", "id": 1, "slug": "a", "gate_id": 1, "text": "an open question", "status": "open",
         "closed_by": None, "at": "2026-03-01T09:12:00"},
        {"op": "signoff", "id": 1, "slug": "a", "element_id": "E-ACME-01", "owner": "pat", "decision_id": "D-1",
         "verdict": "yes", "at": "2026-03-01T09:13:00"},
        {"op": "artifact", "id": 2, "slug": "b", "kind": "spec", "path": "docs/spec.md", "sha256": SPEC_SHA,
         "stage": "spec", "commit_sha": "c0ffee2", "at": "2026-03-02T09:00:00"},
        {"op": "gate", "id": 3, "slug": "b", "stage": "spec", "checker": "spec_check", "status": "pass",
         "input_hash": IH, "inputs": INPUTS, "report": "", "model": "", "at": "2026-03-02T09:05:00"},
        {"op": "gate", "id": 4, "slug": "b", "stage": "review", "checker": "review", "status": "fail",
         "input_hash": IH, "inputs": INPUTS, "report": "", "model": "model-x", "at": "2026-03-02T09:10:00"},
        {"op": "link", "id": 2, "slug": "b", "from_kind": "element", "from_id": "E-ACME-02", "to_kind": "test",
         "to_id": "T-2", "pin": "", "at": "2026-03-02T09:11:00"},
        {"op": "item_close", "id": 1, "closed_by": "pat", "at": "2026-03-02T09:12:00"},
        {"op": "signoff", "id": 2, "slug": "b", "element_id": "E-ACME-02", "owner": "pat", "decision_id": "D-2",
         "verdict": "no", "at": "2026-03-02T09:13:00"},
    ]


def ledger_bytes(rows):
    return b"".join(hand_line(r) for r in rows)


BASE = ledger_bytes(good_rows())


# ---------------------------------------------------------------- one run's outcome, and the verdict on it
@contextlib.contextmanager
def rigged():
    """A fresh Rig per test (a failure inside the body FAILS; a fixture error would only ERROR)."""
    rig = Rig()
    try:
        yield rig
    finally:
        rig.close()


def outcome_of(rig, res, page_before, ns_before):
    """The outcome dict the verdict functions read: exit, stdout and stderr as strict UTF-8 text (None when they
    are not), whether the page kept its bytes and its st_mtime_ns, the delta over R, and the page's parsed block."""
    page = rig.R / PAGE
    try:
        now, ns = page.read_bytes(), os.stat(page).st_mtime_ns
    except OSError:
        now, ns = None, None
    try:
        block = read_block(now)
    except (AssertionError, ValueError, TypeError):
        block = None
    return {"exit": res.rc, "stdout": strict_text(res.out), "stderr": strict_text(res.err),
            "page_kept": now == page_before, "mtime_kept": ns == ns_before, "delta": list(res.changed),
            "block": block}


def run_case(rig, f, slugs, mode, toml=None, files=None, page=P0):
    """R from scratch with the ledger bytes f; one run in `mode` ('write' or 'check') with --slug values slugs."""
    rig.reset_repo(ledger=f, page=page, files=files, toml=toml)
    before = (rig.R / PAGE).read_bytes()
    ns = os.stat(rig.R / PAGE).st_mtime_ns
    res = rig.observe(rig.args(slugs, check=(mode == "check")))
    return outcome_of(rig, res, before, ns)


def text_line(s):
    """One line of text: at most one trailing newline and no other newline; else None."""
    if s.endswith("\n"):
        s = s[:-1]
    return None if "\n" in s else s


FAULT_RX = re.compile(r"dashboard\.py: ledger line ([0-9]+): .+")


def verdict_file(f, slugs, mode, o, expect=()):
    """Every violation of C-DASH-19 (the replay rule; the field rules of C-DASH-20 ride in the same analysis) for
    one run of the ledger bytes f with --slug values `slugs` in `mode`, outcome o. An empty list = the run is right."""
    a = analyze(f)
    faulty = a["faulty"]
    view = sorted(set(slugs)) if slugs else a["slugs"]
    rc, out, err = o["exit"], o["stdout"], o["stderr"]
    if out is None or err is None:
        return ["stdout or stderr is not strict UTF-8"]
    v = []
    if faulty or not view:
        why = "faulty lines %s" % sorted(faulty) if faulty else "no slug in view"
        if rc != 2:
            v.append("exit %r, want 2 (%s)" % (rc, why))
        if rc == 2 and out != "":
            v.append("stdout is not empty on exit 2: %r" % out[:120])
        if rc == 2:
            line = text_line(err)
            if line is None or not line.startswith("dashboard.py: ") or not line[len("dashboard.py: "):].strip():
                v.append("stderr is not one line starting 'dashboard.py: ' with a reason after it: %r" % err[:200])
            elif faulty:
                m = FAULT_RX.fullmatch(line)
                if not m:
                    v.append("stderr is not 'dashboard.py: ledger line <n>: <why>': %r" % line[:200])
                elif int(m.group(1)) not in faulty:
                    v.append("line %s is not faulty (faulty lines %s)" % (m.group(1), sorted(faulty)))
            elif re.search(r"ledger line", line):
                v.append("a clean file with no slug in view names a ledger line: %r" % line[:200])
        if not (o["page_kept"] and o["mtime_kept"]):
            v.append("the page's bytes or st_mtime_ns changed (a rejected run renders no page)")
        if o["delta"]:
            v.append("paths changed although the run is rejected: %s" % o["delta"][:5])
        return v
    want = (0,) if mode == "write" else (0, 1)
    if rc not in want:
        return ["exit %r on a clean file with slugs %s, want %s" % (rc, view, want)]
    pairs, bad = json_line(out.encode("utf-8"))
    if bad:
        return [bad]
    d = dict((k, x) for k, x in pairs)
    if d["ok"] is not (rc == 0):
        v.append("ok does not read true exactly when the exit is 0: %r" % d["ok"])
    if d["out"] != PAGE:
        v.append("out is not the --page value as typed: %r" % d["out"])
    if type(d["changed"]) is not bool:
        return v + ["changed is no boolean: %r" % d["changed"]]
    if mode == "check":
        if not (o["page_kept"] and o["mtime_kept"] and not o["delta"]):
            v.append("--check wrote something")
        if d["changed"] is not (rc == 1):
            v.append("--check: changed %r with exit %r" % (d["changed"], rc))
        if rc == 1 and not text_line(err):
            v.append("--check exit 1 without one stderr line")
        return v
    if d["changed"] is o["page_kept"]:
        v.append("changed %r although the page's bytes %s" % (d["changed"], "stayed" if o["page_kept"] else "moved"))
    if o["delta"] != ([PAGE] if not o["page_kept"] else []):
        v.append("write mode changed %s, want only the page" % o["delta"][:5])
    blk = o["block"]
    if blk is None:
        return v + ["the page holds no readable data block after a clean write"]
    if blk.get("schema") != "truth-build-dashboard/1":
        v.append("schema is %r" % blk.get("schema"))
    names = [s.get("slug") for s in blk.get("slugs", [])]
    if names != view:
        v.append("slugs in the block are %s, want %s" % (names, view))
    if a["blank_only"] and slugs:
        if blk.get("ledger_time") is not None:
            v.append("ledger_time is %r for a file with no row" % blk.get("ledger_time"))
        for s in blk.get("slugs", []):
            want_ph = {p: (GREY_DM if p == "dashboard-match" else GREY) for p in PHASES}
            if s.get("phases") != want_ph:
                v.append("slug %r is not 16 grey chips" % s.get("slug"))
    for slug, phase, chip in expect:
        got = [s["phases"].get(phase) for s in blk.get("slugs", []) if s.get("slug") == slug]
        if got != [chip]:
            v.append("%s %s chip is %r, want %r" % (slug, phase, got, chip))
    return v


def fixture_cases(claim, names):
    """The known-bad fixture of one claim: the file must exist, name the claim, and hold exactly the expected cases
    in order (a missing fixture FAILS; the case list is never parametrized, so it can never be empty and skip)."""
    path = FIXDIR / ("%s.replay.json" % claim)
    assert path.is_file(), "the known-bad fixture %s is missing (a check that cannot run FAILS)" % path.name
    data = json.loads(path.read_text(encoding="utf-8"))
    assert data.get("claim") == claim, "fixture %s names claim %r" % (path.name, data.get("claim"))
    got = [c.get("name") for c in data.get("cases", [])]
    assert got == list(names), "fixture %s holds cases %s, want %s" % (path.name, got, list(names))
    return data["cases"]


# ---------------------------------------------------------------- shared machinery: the pool and the oracle prefetch
class RigPool:
    """N Rigs (each its own temp root and script copy) behind a queue: tasks take a Rig, run, and give it back."""

    def __init__(self, n=None):
        n = n or min(8, os.cpu_count() or 2)
        self.rigs = [Rig() for _ in range(n)]
        self.q = queue.Queue()
        for r in self.rigs:
            self.q.put(r)

    def map(self, fn, items):
        def task(it):
            rig = self.q.get()
            try:
                return fn(rig, it)
            finally:
                self.q.put(rig)
        with concurrent.futures.ThreadPoolExecutor(max_workers=len(self.rigs)) as ex:
            return list(ex.map(task, list(items)))

    def close(self):
        for r in self.rigs:
            r.close()


@contextlib.contextmanager
def pooled(n=None):
    pool = RigPool(n)
    try:
        yield pool
    finally:
        pool.close()


def prefetch(files):
    """Warm the oracle cache for many files with one subprocess: every line alone (plus its newline) and the file."""
    blobs = []
    for f in files:
        pieces = f.split(b"\n")
        lines = pieces if (f and not f.endswith(b"\n")) else pieces[:-1]
        blobs += [p + b"\n" for p in lines] + [f]
    oracle(blobs)


def violations_of(rig, job):
    """One job (label, ledger bytes, --slug values, mode, expected chips) run once; its violations, labelled."""
    label, f, slugs, mode, expect = job
    o = run_case(rig, f, slugs, mode)
    return ["%s [%s %s]: %s" % (label, mode, list(slugs) or "no --slug", v) for v in verdict_file(f, slugs, mode, o, expect)]


def sweep(files, combos, expect_for=lambda label, slugs, mode: ()):
    """Every (label, bytes) in every (slugs, mode) combo through the real CLI; the violations of all runs."""
    prefetch([f for _, f in files])
    jobs = [(label, f, slugs, mode, expect_for(label, slugs, mode)) for label, f in files for slugs, mode in combos]
    with pooled() as pool:
        return [v for vs in pool.map(violations_of, jobs) for v in vs]


def report(bad, what):
    assert not bad, "%d violation(s) in %s; first: %s" % (len(bad), what, " | ".join(bad[:6]))


COMBOS = [((), "write"), (("s",), "write"), ((), "check"), (("s",), "check")]


# ---------------------------------------------------------------- C-DASH-19: hand rows and the named corpus (B_f a-r)
GONE = object()
GREEN = {"color": "green", "state": "passed", "reason": None, "text": "passed"}
_G = good_rows()
DEFAULTS = {"artifact": _G[0], "gate": _G[1], "link": _G[3], "item": _G[4], "signoff": _G[5], "item_close": _G[10]}


def mk(kind, id=None, **kw):
    """A hand row of the op `kind`: the good defaults, then id and kw; a GONE value removes that key."""
    r = dict(DEFAULTS[kind])
    if id is not None:
        r["id"] = id
    r.update(kw)
    return {k: v for k, v in r.items() if v is not GONE}


NJ = b"not json\n"


def corpus19():
    """The named ledger files of C-DASH-19's B_f list (a to r), each with the --slug values and mode of its
    recorded run and the chips a right run must show. Letters follow the claim; i and k hold three files each."""
    one = hand_line
    c = []

    def add(name, f, slugs=(), mode="write", expect=()):
        c.append({"name": name, "file": f, "slugs": tuple(slugs), "mode": mode, "expect": tuple(expect)})

    add("a_not_json", NJ)
    add("b_gate_without_input_hash", one(mk("gate", 1, input_hash=GONE)))
    add("c_gate_id_repeated", one(mk("gate", 7)) + one(mk("artifact", 1)) + one(mk("gate", 7, stage="claim")))
    add("d_item_close_twice", one(mk("gate", 1)) + one(mk("item", 2, gate_id=1)) + one(mk("item_close", 2))
        + one(mk("item_close", 2)), expect=(("a", "spec", GREEN),))
    add("e_final_newline_cut", BASE[:-1])
    add("f_gate_unknown_key", one(mk("gate", 1, colour="red")))
    add("g_blank_line_counts", one(mk("gate", 1)) + b"\n" + NJ)
    add("h_invalid_utf8", one(mk("artifact", 1))
        + b'{"at": "2026-03-01T09:00:00", "id": 2, "op": "artifact", "slug": "\xff\xfe"}\n')
    add("i1_id_is_a_string", one(mk("gate", "3")))
    add("i2_id_is_true", one(mk("gate", True)))
    add("i3_id_is_2_63", one(mk("gate", 2 ** 63)))
    add("j_report_is_a_list", one(mk("gate", 1, report=["x"])))
    add("k1_op_banana", one(mk("gate", 1, op="banana")))
    add("k2_no_op", one(mk("gate", 1, op=GONE)))
    add("k3_item_close_without_closed_by", one(mk("item_close", 1, closed_by=GONE)))
    add("l_id_shared_across_ops", one(mk("artifact", 1)) + one(mk("gate", 1)), expect=(("a", "spec", GREEN),))
    add("m_blank_lines_with_slug", b"\n\n\n", slugs=("s",))
    add("n_empty_file_with_slug", b"", slugs=("s",))
    add("o_faults_on_2_and_4_no_final_newline", one(mk("gate", 1)) + NJ + one(mk("gate", 2, stage="claim"))
        + b"still not json")
    add("p_item_gate_id_2_64", one(mk("item", 1, gate_id=2 ** 64)))
    add("q_fault_prefix_missing", NJ)
    add("r_fault_page_mtime_moved", NJ)
    return c


CASES19 = corpus19()
NAMES19 = [c["name"] for c in CASES19]
FAULTY19 = {"a_not_json": {1}, "b_gate_without_input_hash": {1}, "c_gate_id_repeated": {3}, "d_item_close_twice": set(),
            "e_final_newline_cut": {12}, "f_gate_unknown_key": {1}, "g_blank_line_counts": {3},
            "h_invalid_utf8": {2}, "i1_id_is_a_string": {1}, "i2_id_is_true": {1}, "i3_id_is_2_63": {1},
            "j_report_is_a_list": {1}, "k1_op_banana": {1}, "k2_no_op": {1}, "k3_item_close_without_closed_by": {1},
            "l_id_shared_across_ops": set(), "m_blank_lines_with_slug": set(), "n_empty_file_with_slug": set(),
            "o_faults_on_2_and_4_no_final_newline": {2, 4}, "p_item_gate_id_2_64": {1}, "q_fault_prefix_missing": {1},
            "r_fault_page_mtime_moved": {1}}


# ---------------------------------------------------------------- C-DASH-19: the seeded mutation walk
def _live(st):
    out = []
    for i, b in enumerate(st["ls"]):
        try:
            r = json.loads(b.decode("utf-8"))
        except ValueError:
            continue
        if isinstance(r, dict) and r:
            out.append(i)
    return out


def _edit(rnd, st, fn):
    """Parse a random parseable line, let fn change the record, write it back; the label fn returns (or None)."""
    live = _live(st)
    if not live:
        return None
    i = rnd.choice(live)
    rec = json.loads(st["ls"][i].decode("utf-8"))
    label = fn(rec)
    if label is None:
        return None
    st["ls"][i] = json.dumps(rec, sort_keys=True, ensure_ascii=label != "u2028").encode("utf-8")
    return label


ODD = [None, 7, True, 3.5, "", "x", [], {}, [1], "3", -1, 2.0, float("nan"), float("inf"), float("-inf")]
OPS = ["gate", "artifact", "link", "item", "signoff", "item_close", "banana", "", None, 5, "GATE"]


def mu_drop(rnd, st):
    def f(r):
        del r[rnd.choice(sorted(r))]
        return "drop"
    return _edit(rnd, st, f)


def mu_type(rnd, st):
    def f(r):
        r[rnd.choice(sorted(r))] = rnd.choice(ODD)
        return "type"
    return _edit(rnd, st, f)


def mu_unknown(rnd, st):
    def f(r):
        r["colour"] = rnd.choice(["red", 1])
        return "unknown"
    return _edit(rnd, st, f)


def mu_op(rnd, st):
    def f(r):
        r["op"] = rnd.choice(OPS)
        return "op"
    return _edit(rnd, st, f)


def mu_huge(rnd, st):
    def f(r):
        keys = [k for k in ("id", "gate_id") if k in r]
        if not keys:
            return None
        r[rnd.choice(keys)] = rnd.choice([2 ** 63, 2 ** 64, -2 ** 63 - 1, 10 ** 30])
        return "huge"
    return _edit(rnd, st, f)


def mu_edge(rnd, st):
    def f(r):
        keys = [k for k in ("id", "gate_id") if k in r]
        if not keys:
            return None
        r[rnd.choice(keys)] = rnd.choice([2 ** 63 - 1, -2 ** 63, 0, -1])
        return "edge"
    return _edit(rnd, st, f)


def mu_surrogate(rnd, st):
    def f(r):
        keys = [k for k, v in sorted(r.items()) if isinstance(v, str)]
        if not keys:
            return None
        r[rnd.choice(keys)] = rnd.choice(["\ud800", "a\udfffb", "\ud83d"])
        return "surrogate"
    return _edit(rnd, st, f)


def mu_free(rnd, st):
    def f(r):
        free = FREE.get(r.get("op"))
        if not free:
            return None
        k = rnd.choice(free)
        v = rnd.choice([None, 5, "x", float("nan"), float("inf"), GONE])
        if v is GONE:
            r.pop(k, None)
        else:
            r[k] = v
        return "free"
    return _edit(rnd, st, f)


def mu_ws(rnd, st):
    live = _live(st)
    if not live:
        return None
    i = rnd.choice(live)
    rec = json.loads(st["ls"][i].decode("utf-8"))
    pad = rnd.choice([b" ", b"  ", b"\t", b"\r"])
    st["ls"][i] = pad + json.dumps(rec, separators=(", ", ": ")).encode("utf-8") + rnd.choice([b"", b" ", b"\r"])
    return "ws"


def mu_u2028(rnd, st):
    def f(r):
        keys = [k for k in ("text", "report", "model", "pin", "owner", "commit_sha", "to_id") if isinstance(r.get(k), str)]
        if not keys:
            return None
        r[rnd.choice(keys)] = rnd.choice(["a b", "a b", "a\u0085b", " "])
        return "u2028"
    return _edit(rnd, st, f)


def mu_dup(rnd, st):
    groups = {}
    for i in _live(st):
        r = json.loads(st["ls"][i].decode("utf-8"))
        if r.get("op") in ("artifact", "gate", "link", "item", "signoff") and type(r.get("id")) is int:
            groups.setdefault(r["op"], []).append(i)
    ops = sorted(o for o, g in groups.items() if len(g) >= 2)
    if not ops:
        return None
    a, b = sorted(rnd.sample(groups[rnd.choice(ops)], 2))
    ra, rb = json.loads(st["ls"][a].decode("utf-8")), json.loads(st["ls"][b].decode("utf-8"))
    rb["id"] = ra["id"]
    st["ls"][b] = json.dumps(rb, sort_keys=True).encode("utf-8")
    return "dup"


def mu_dupline(rnd, st):
    i = rnd.randrange(len(st["ls"]))
    st["ls"].insert(rnd.randrange(i, len(st["ls"]) + 1), st["ls"][i])
    return "dupline"


def mu_blank(rnd, st):
    st["ls"].insert(rnd.randrange(len(st["ls"]) + 1), rnd.choice([b"", b"   ", b"\t", b"\r", b" \r"]))
    return "blank"


def mu_cut(rnd, st):
    st["cut"] = True
    return "cut"


def mu_utf8(rnd, st):
    i = rnd.randrange(len(st["ls"]))
    b = st["ls"][i]
    k = rnd.randrange(len(b) + 1)
    st["ls"][i] = b[:k] + rnd.choice([b"\xff", b"\xc3\x28", b"\x80", b"\xc0\x80", b"\xed\xa0\x80"]) + b[k:]
    return "utf8"


def mu_bom(rnd, st):
    st["ls"][0] = b"\xef\xbb\xbf" + st["ls"][0]
    return "bom"


def mu_swap(rnd, st):
    i, j = rnd.sample(range(len(st["ls"])), 2)
    st["ls"][i], st["ls"][j] = st["ls"][j], st["ls"][i]
    return "swap"


def mu_delline(rnd, st):
    del st["ls"][rnd.randrange(len(st["ls"]))]
    return "delline"


def mu_noslug(rnd, st):
    """Keep only the rows that need no slug (artifact, item, item_close) and strip their slugs: no slug in view."""
    keep = []
    for b in st["ls"]:
        try:
            r = json.loads(b.decode("utf-8"))
        except ValueError:
            continue
        if isinstance(r, dict) and r.get("op") in ("artifact", "item", "item_close"):
            r.pop("slug", None)
            keep.append(json.dumps(r, sort_keys=True).encode("utf-8"))
    if not keep:
        return None
    st["ls"] = keep
    return "noslug"


def mu_crlf(rnd, st):
    st["ls"] = [b + b"\r" for b in st["ls"]]
    return "crlf"


# whitespace to str.strip() (so replay_record skips a line made of it) that JSON never takes as whitespace
UWS = [" ", "　", " ", " ", "\x0b", "\x0c", "\x1c", "\x1d", "\x1e", "\x1f", "\x85", " ",
       " ", " "]
NOTOBJ = [b"[]", b"{}", b"null", b"5", b'"gate"', b"true", b"3.5", b"[1, 2]", b'[{"op": "gate", "id": 1}]',
          b"1e400"]
CTRL = ["\t", "\x00", "\x01", "\x1b", "\x1f", "\r"]
MARK = ""                                   # a private-use stand-in, swapped for a raw control character


def mu_notobj(rnd, st):
    """A line that parses as JSON but holds no record (a list, a scalar, null, an empty object) in place of a line."""
    st["ls"][rnd.randrange(len(st["ls"]))] = rnd.choice(NOTOBJ)
    return "notobj"


def mu_nearjson(rnd, st):
    """A live line turned into near-JSON a lenient reader takes: a trailing comma, single quotes, a comment after
    the record, two records on one line, a comma after the record, or the record cut before its closing brace."""
    live = _live(st)
    if not live:
        return None
    i = rnd.choice(live)
    t = st["ls"][i].decode("utf-8")
    end = t.rstrip().rfind("}")
    form = rnd.randrange(6)
    if form == 0:
        t = t[:end] + "," + t[end:]
    elif form == 1:
        t = t.replace('"', "'")
    elif form == 2:
        t = t + " // note"
    elif form == 3:
        t = t + " " + t
    elif form == 4:
        t = t + ","
    else:
        t = t[:rnd.randrange(t.index("{") + 1, end + 1)]
    st["ls"][i] = t.encode("utf-8")
    return "nearjson"


def mu_uws(rnd, st):
    """A live line padded with one or two UWS characters: str.strip() would drop them, JSON does not, so the line
    no longer parses (a reader that strips before it parses misses the fault)."""
    live = _live(st)
    if not live:
        return None
    i = rnd.choice(live)
    pad = "".join(rnd.choice(UWS) for _ in range(rnd.randint(1, 2))).encode("utf-8")
    b = st["ls"][i]
    st["ls"][i] = rnd.choice([pad + b, b + pad, pad + b + pad])
    return "uws"


def mu_ublank(rnd, st):
    """A line of one to three UWS characters: blank to str.strip(), so replay_record skips it (a reader that tests
    blankness on the bytes, or with JSON's four whitespace characters, faults a clean file)."""
    pad = "".join(rnd.choice(UWS) for _ in range(rnd.randint(1, 3))).encode("utf-8")
    st["ls"].insert(rnd.randrange(len(st["ls"]) + 1), pad)
    return "ublank"


def mu_hugeany(rnd, st):
    """An integer outside the signed 64-bit range in a value other than op, id and gate_id: sqlite cannot store it
    in a column (item_close binds only closed_by, so a huge `at` there stays clean; the oracle says which)."""
    def f(r):
        keys = [k for k in sorted(r) if k not in ("op", "id", "gate_id")]
        if not keys:
            return None
        r[rnd.choice(keys)] = rnd.choice([2 ** 63, 2 ** 64, -2 ** 63 - 1, 10 ** 30])
        return "hugeany"
    return _edit(rnd, st, f)


def mu_dupkey(rnd, st):
    """A live line written with one key twice: json.loads keeps the last value, and so must the reader. The odd
    value comes first 7 times in 10 (the line stays as it was), else last (it wins, and a field rule may break)."""
    live = _live(st)
    if not live:
        return None
    i = rnd.choice(live)
    rec = json.loads(st["ls"][i].decode("utf-8"))
    pairs = sorted(rec.items())
    j = rnd.randrange(len(pairs))
    odd = (pairs[j][0], rnd.choice(ODD))
    pairs.insert(j if rnd.random() < 0.7 else j + 1, odd)
    st["ls"][i] = ("{" + ", ".join("%s: %s" % (json.dumps(k), json.dumps(v)) for k, v in pairs) + "}").encode("utf-8")
    return "dupkey"


def mu_ctrl(rnd, st):
    """A raw control character (U+0000 to U+001F) inside a string value: strict JSON rejects it, so the line faults
    (json.loads(strict=False) would take it). Half the time a raw U+007F, which JSON allows, rides in another value."""
    live = _live(st)
    if not live:
        return None
    i = rnd.choice(live)
    rec = json.loads(st["ls"][i].decode("utf-8"))
    keys = [k for k, v in sorted(rec.items()) if isinstance(v, str)]
    if not keys:
        return None
    k = rnd.choice(keys)
    rec[k] = rec[k] + MARK
    others = [x for x in keys if x != k]
    if others and rnd.random() < 0.5:
        x = rnd.choice(others)
        rec[x] = rec[x] + "\x7f"
    t = json.dumps(rec, sort_keys=True, ensure_ascii=False)
    st["ls"][i] = t.replace(MARK, rnd.choice(CTRL)).encode("utf-8")
    return "ctrl"


MUT = {"drop": mu_drop, "type": mu_type, "dup": mu_dup, "blank": mu_blank, "unknown": mu_unknown, "op": mu_op,
       "cut": mu_cut, "utf8": mu_utf8, "huge": mu_huge, "surrogate": mu_surrogate, "dupline": mu_dupline,
       "bom": mu_bom, "free": mu_free, "edge": mu_edge, "ws": mu_ws, "u2028": mu_u2028, "swap": mu_swap,
       "delline": mu_delline, "crlf": mu_crlf, "noslug": mu_noslug, "notobj": mu_notobj, "nearjson": mu_nearjson,
       "uws": mu_uws, "ublank": mu_ublank, "hugeany": mu_hugeany, "dupkey": mu_dupkey, "ctrl": mu_ctrl}
CLAIM_KINDS = ("drop", "type", "dup", "blank", "unknown", "op", "cut", "utf8", "huge", "surrogate", "hugeany", "notobj",
               "nearjson", "uws", "ublank", "dupkey", "ctrl")
FAULTY_KINDS = ["drop", "type", "dup", "unknown", "op", "cut", "utf8", "huge", "surrogate", "dupline", "bom", "notobj",
                "nearjson", "uws", "hugeany", "ctrl"]
CLEAN_KINDS = ["blank", "free", "edge", "ws", "u2028", "swap", "delline", "crlf", "noslug", "ublank", "dupkey"]


def walk19(seed=2026, want=460):
    """The seeded walk: (labels, bytes) for `want` distinct files, each the 12-line good ledger with one to three
    mutations. 45% of the files draw from the kinds that keep a file clean, the rest start with a kind that
    usually breaks one; the oracle, never the label, says which is which."""
    rnd = random.Random(seed)
    out, seen = [], {BASE}
    for _ in range(40 * want):
        if len(out) == want:
            break
        n = rnd.choice([1, 1, 1, 2, 2, 3])
        if rnd.random() < 0.45:
            kinds = [rnd.choice(CLEAN_KINDS) for _ in range(n)]
        else:
            kinds = [rnd.choice(FAULTY_KINDS)] + [rnd.choice(FAULTY_KINDS + CLEAN_KINDS) for _ in range(n - 1)]
        st = {"ls": BASE.split(b"\n")[:-1], "cut": False}
        labels = [lab for lab in (MUT[k](rnd, st) for k in kinds) if lab]
        f = b"\n".join(st["ls"]) + (b"" if st["cut"] else b"\n")
        if labels and f not in seen:
            seen.add(f)
            out.append(("+".join(labels), f))
    return out


# ---------------------------------------------------------------- C-DASH-19: the tests
def test_c_dash_19_corpus_files_in_write_and_check_mode_with_and_without_slug():
    """C-DASH-19: every named ledger file of the B_f list, in write mode and --check, with and without --slug,
    through the real CLI: exit 2 exactly where the oracle (the pinned replay_record plus the test's field rules)
    faults, one stderr line naming a faulty line, the page's bytes and st_mtime_ns kept; clean files exit 0
    (write) or 0/1 (--check), and the empty and blank-only files render 16 grey chips under --slug."""
    seen, files = set(), []
    for c in CASES19:
        if c["file"] not in seen:
            seen.add(c["file"])
            files.append((c["name"], c["file"]))
    own = {c["name"]: c for c in CASES19}

    def expect_for(label, slugs, mode):
        c = own[label]
        return c["expect"] if (slugs == c["slugs"] and mode == c["mode"]) else ()

    own_combos = [(c["slugs"], c["mode"]) for c in CASES19]
    combos = COMBOS + [x for x in dict.fromkeys(own_combos) if x not in COMBOS]
    report(sweep(files, combos, expect_for), "the named corpus")


def test_c_dash_19_mutation_walk_in_write_and_check_mode_with_and_without_slug():
    """C-DASH-19: the seeded walk over the 12-line good ledger (a key dropped, a type changed with NaN, Infinity
    and 2.0 among the values, an id repeated, a blank line inserted, an unknown key, an op changed, the final
    newline cut, invalid UTF-8, a huge integer in an id or in any other value, a lone surrogate, a line that parses
    to no object, near-JSON, a line padded with whitespace JSON does not take, a blank line of such whitespace, a
    key written twice, a raw control character in a string, and nine more), every file in the four combinations,
    through the real CLI. A file the oracle rejects must exit 2 with a faulty line and an unchanged page; a clean
    file must not exit 2."""
    report(sweep(walk19(), COMBOS), "the mutation walk")


def test_c_dash_19_the_walk_keeps_its_floors():
    """C-DASH-19 (floors, T2): the walk holds at least 300 mutated files, at least 100 the oracle rejects and at
    least 100 it accepts, each of the seventeen mutation kinds the claim names shows up in at least 10 files, and
    at least 10 files hold NaN or Infinity; no walk file equals the good ledger, and every UWS character is
    whitespace to str.strip() but not to JSON. Never runs dashboard.py: it guards the corpus against shrinking."""
    assert all(ch.isspace() and ch not in " \t\n\r" for ch in UWS) and len(UWS) == 14
    assert len(CLAIM_KINDS) == 17 and set(CLAIM_KINDS) <= set(MUT)
    files = walk19()
    prefetch([f for _, f in files])
    faulty = sum(1 for _, f in files if analyze(f)["faulty"])
    assert len(files) >= 300, "the walk holds %d files" % len(files)
    assert faulty >= 100 and len(files) - faulty >= 100, "faulty %d, clean %d" % (faulty, len(files) - faulty)
    assert BASE not in [f for _, f in files] and not analyze(BASE)["faulty"]
    for kind in CLAIM_KINDS:
        n = sum(1 for lab, _ in files if kind in lab.split("+"))
        assert n >= 10, "mutation kind %r appears in %d files" % (kind, n)
    nan = sum(1 for _, f in files if b"NaN" in f or b"Infinity" in f)
    assert nan >= 10, "%d walk files hold NaN or Infinity" % nan


def test_c_dash_19_the_oracle_names_the_faulty_lines_of_every_corpus_file():
    """C-DASH-19 (the oracle itself, T7): faulty(f) of each named file is the set the claim's formula gives: the
    one fault line, line 3 for the repeated gate id and for the bad line after a blank, both fault lines of the
    four-line file, the last line for a missing final newline, and no line for the clean files."""
    prefetch([c["file"] for c in CASES19])
    got = {c["name"]: analyze(c["file"])["faulty"] for c in CASES19}
    assert got == FAULTY19


def test_c_dash_19_known_bad_fixtures_fail_the_verdict_and_right_outcomes_pass():
    """C-DASH-19 (B_f a to r): every stored wrong outcome is a violation of the verdict function, every stored right
    outcome is accepted, and the stored files are the corpus files this test runs live."""
    cases = fixture_cases("C-DASH-19", NAMES19)
    prefetch([bytes.fromhex(c["file_hex"]) for c in cases])
    wrong = []
    for c, mine in zip(cases, CASES19):
        f, slugs, mode = bytes.fromhex(c["file_hex"]), tuple(c["slugs"]), c["mode"]
        expect = tuple((s, p, chip) for s, p, chip in c.get("expect", []))
        if (f, slugs, mode, expect) != (mine["file"], mine["slugs"], mine["mode"], mine["expect"]):
            wrong.append("%s: the stored file, --slug values, mode or expected chips differ from the corpus case" % c["name"])
        if not verdict_file(f, slugs, mode, c["recorded"], expect):
            wrong.append("%s: the recorded wrong outcome passed the verdict" % c["name"])
        for v in verdict_file(f, slugs, mode, c["right"], expect):
            wrong.append("%s: the right outcome failed: %s" % (c["name"], v))
    assert not wrong, " | ".join(wrong)


# ---------------------------------------------------------------- C-DASH-19: an item_close id outside signed 64-bit
def range_cases19():
    """Named ledger files whose ONLY fault is one `item_close` line with an id outside signed 64-bit (2**63,
    -2**63-1, 2**64): each value once in place of line 11 of the good ledger (fault line 11) and once appended as
    a thirteenth line (fault line 13). Returns (name, bytes, the one faulty line)."""
    out = []
    for tag, big in (("2_63", 2 ** 63), ("minus_2_63_minus_1", -2 ** 63 - 1), ("2_64", 2 ** 64)):
        rows = good_rows()
        rows[10] = mk("item_close", big)
        out.append(("item_close_id_%s_replaces_line_11" % tag, ledger_bytes(rows), 11))
        out.append(("item_close_id_%s_appended_as_line_13" % tag, BASE + hand_line(mk("item_close", big)), 13))
    return out


RANGE19 = range_cases19()


def test_c_dash_19_item_close_id_outside_signed_64_bit_in_write_and_check_mode_with_and_without_slug():
    """C-DASH-19: a ledger whose only fault is an `item_close` line with an id of 2**63, -2**63-1 or 2**64 (a value
    replay_record cannot store), in write mode and --check, with and without --slug, through the real CLI: exit 2,
    one stderr line `dashboard.py: ledger line <n>: <why>` with n the faulty line, the page's bytes and
    st_mtime_ns kept; judged by the pinned replay_record plus the test's field rules."""
    files = [(name, f) for name, f, _ in RANGE19]
    report(sweep(files, COMBOS), "the item_close range corpus")


def test_c_dash_19_item_close_range_oracle_names_the_one_faulty_line_and_nothing_else_faults():
    """C-DASH-19 (the oracle itself, T7): in each item_close range file the pinned replay_record faults, and
    faulty(f) holds exactly the one item_close line; the good ledger without that line is clean, so the id is the
    only fault."""
    prefetch([f for _, f, _ in RANGE19] + [BASE])
    for name, f, n in RANGE19:
        a = analyze(f)
        assert a["oracle"], "%s: replay_record does not fault" % name
        assert a["faulty"] == {n}, "%s: faulty lines %s, want {%d}" % (name, sorted(a["faulty"]), n)
        assert json.loads(f.split(b"\n")[n - 1].decode("utf-8"))["op"] == "item_close", name
    assert not analyze(BASE)["faulty"] and analyze(BASE)["oracle"] is None


def test_c_dash_19_item_close_range_verdict_says_no_to_exit_0_and_a_moved_page_and_yes_to_the_right_run():
    """C-DASH-19 (verdict self-check, T7): for each item_close range file, a run recorded as exit 0 that rewrote
    the page, a run that exits 2 with the page's st_mtime_ns moved, and a run naming the wrong line each FAIL the
    verdict function; the right run (exit 2, one stderr line naming the faulty line, page kept) passes."""
    prefetch([f for _, f, _ in RANGE19])
    wrong = []
    for name, f, n in RANGE19:
        right = {"exit": 2, "stdout": "", "stderr": "dashboard.py: ledger line %d: id is outside the range\n" % n,
                 "page_kept": True, "mtime_kept": True, "delta": [], "block": None}
        wrote = dict(right, exit=0, stderr="", stdout='{"ok": true, "out": "%s", "changed": true}\n' % PAGE,
                     page_kept=False, mtime_kept=False, delta=[PAGE])
        moved = dict(right, mtime_kept=False)
        other = dict(right, stderr="dashboard.py: ledger line %d: id is outside the range\n" % (n - 1))
        for label, o in (("exit 0", wrote), ("mtime moved", moved), ("wrong line", other)):
            if not verdict_file(f, (), "write", o):
                wrong.append("%s: the %s outcome passed the verdict" % (name, label))
        for slugs, mode in COMBOS:
            for v in verdict_file(f, slugs, mode, right):
                wrong.append("%s [%s %s]: the right outcome failed: %s" % (name, mode, list(slugs), v))
    assert not wrong, " | ".join(wrong[:6])


KEYLF19 = [("s1_gate_unknown_key_holding_a_line_feed", hand_line(mk("gate", 1, **{"col\nour": "red"}))),
           ("s2_artifact_unknown_key_ending_in_a_line_feed", hand_line(mk("artifact", 1, **{"hue\n": "red"})))]


def test_c_dash_19_a_fault_that_quotes_a_key_with_a_line_feed_still_prints_one_stderr_line():
    """C-DASH-19: an unknown column whose name holds a line feed (a ledger key is any JSON string) makes the fault text
    quote that key, yet in write mode and --check, with and without --slug, through the real CLI, stderr stays one line
    `dashboard.py: ledger line <n>: <why>` with n the faulty line, empty stdout, the page's bytes and st_mtime_ns kept.
    The verdict's one-line rule reads the decoded bytes, so a fault text that breaks the line fails the run."""
    files = list(KEYLF19)
    prefetch([f for _, f in files])
    for name, f in files:
        a = analyze(f)
        assert a["oracle"], "%s: replay_record does not fault" % name
        assert a["faulty"] == {1}, "%s: faulty lines %s" % (name, sorted(a["faulty"]))
    report(sweep(files, COMBOS), "the unknown keys that hold a line feed")


# ---------------------------------------------------------------- C-DASH-20: the field rules, case by case
LISTED = dict(REQUIRED, item=("gate_id", "status", "at"))                 # the lists of R-DASH-03
LINE20 = {"artifact": 1, "gate": 2, "link": 4, "item": 5, "signoff": 6, "item_close": 11}   # the line each case replaces
AMBER_INPUTS = {"color": "amber", "state": "stale", "reason": "inputs not parsed", "text": "stale: inputs not parsed"}


def cases20():
    """Every field case of C-DASH-20 as one hand line in place of the first line of its op in the 12-line good
    ledger. `fault` is the intent of the table; test_c_dash_20_labels_agree... holds it against field_fault."""
    rows = good_rows()
    out = []

    def add(op, field, variant, row, fault, expect=()):
        n = LINE20[op]
        ls = [hand_line(r) for r in rows]
        ls[n - 1] = hand_line(row)
        out.append({"name": "%s.%s.%s" % (op, field, variant), "op": op, "field": field, "variant": variant,
                    "line": n, "fault": fault, "file": b"".join(ls), "expect": tuple(expect)})

    def edit(op, field, value):
        r = dict(rows[LINE20[op] - 1])
        if value is GONE:
            r.pop(field, None)
        else:
            r[field] = value
        return r

    for op, fields in LISTED.items():
        for f in fields:
            for label, v in (("removed", GONE), ("null", None)):
                add(op, f, label, edit(op, f, v), True)
            if f == "gate_id":
                for label, v in (('"3"', "3"), ("3.0", 3.0), ("true", True), ("false", False)):
                    add(op, f, label, edit(op, f, v), True)
                add(op, f, "7", edit(op, f, 7), False)
            else:
                for label, v in (("7", 7), ("true", True), ("3.5", 3.5)):
                    add(op, f, label, edit(op, f, v), True)
            if f == "at":
                add(op, f, "empty", edit(op, f, ""), True)
            elif f == "status" and op == "gate":
                for label, v in (("PASS", "PASS"), ("ok", "ok"), ("empty", "")):
                    add(op, f, label, edit(op, f, v), True)
                add(op, f, "fail", edit(op, f, "fail"), False)
            elif f == "verdict":
                for label, v in (("maybe", "maybe"), ("Yes", "Yes"), ("empty", "")):
                    add(op, f, label, edit(op, f, v), True)
                add(op, f, "no", edit(op, f, "no"), False)
            elif f not in ("slug", "gate_id"):
                add(op, f, "empty", edit(op, f, ""), False)             # an empty string is a string: no rule

    free = {"gate": {"model": (5, None, GONE), "report": (None, GONE), "inputs": (GONE,)},
            "link": {"to_kind": (None, GONE), "to_id": (5, GONE), "pin": (None, GONE)},
            "item": {"slug": (None, 5, GONE), "text": (None, GONE), "closed_by": ("pat", 5, GONE)},
            "signoff": {"owner": (None, 5, GONE)}}
    for op, fields in free.items():
        for f, values in fields.items():
            for v in values:
                label = "absent" if v is GONE else "null" if v is None else repr(v).replace("'", "")
                chip = ((("a", "spec", AMBER_INPUTS),) if (op, f, v) == ("gate", "inputs", GONE) else ())
                add(op, f, label, edit(op, f, v), False, chip)
    for field, v in (("at", GONE), ("path", GONE), ("at", ""), ("sha256", 5), ("commit_sha", None), ("kind", None)):
        add("artifact", field, "absent" if v is GONE else "empty" if v == "" else "odd", edit("artifact", field, v), False)
    r = edit("artifact", "at", GONE)
    r.pop("path")
    add("artifact", "at+path", "absent", r, False)
    add("item_close", "slug", "extra key", dict(rows[10], slug="ghost"), False)
    add("item_close", "at", "absent", edit("item_close", "at", GONE), False)
    add("item_close", "at", "empty", edit("item_close", "at", ""), False)
    return out


CASES20 = cases20()

# B_f a-m of C-DASH-20: a case name of the table above per letter.
NAMED20 = [("a_gate_without_checker", "gate.checker.removed"), ("b_signoff_verdict_maybe", "signoff.verdict.maybe"),
           ("c_item_gate_id_string", "item.gate_id.\"3\""), ("d_item_gate_id_true", "item.gate_id.true"),
           ("e_item_gate_id_float", "item.gate_id.3.0"), ("f_gate_empty_at", "gate.at.empty"),
           ("g_gate_status_PASS", "gate.status.PASS"), ("h_link_from_kind_null", "link.from_kind.null"),
           ("i_gate_stage_7", "gate.stage.7"), ("j_artifact_without_at_and_path", "artifact.at+path.absent"),
           ("k_gate_model_5", "gate.model.5"), ("l_item_close_extra_slug", "item_close.slug.extra key"),
           ("m_passing_gate_without_inputs", "gate.inputs.absent")]
BY20 = {c["name"]: c for c in CASES20}


def test_c_dash_20_every_field_case_through_the_real_cli():
    """C-DASH-20: each case as one hand line inside an otherwise good ledger (the starter page stands in as P0),
    write mode, through the real CLI: a missing, null or wrong-typed listed field, an empty at, a gate status
    other than pass or fail and a signoff verdict other than yes or no exit 2 naming that very line with the page
    untouched; every free-field oddity (model 5, report null, inputs absent, an artifact without at or path, an
    item_close with a slug key) exits 0 and renders, and a passing gate with no inputs reads amber 'inputs not
    parsed'."""
    files = [(c["name"], c["file"]) for c in CASES20]
    by = {c["name"]: c for c in CASES20}
    bad = sweep(files, [((), "write")], lambda label, slugs, mode: by[label]["expect"])
    report(bad, "the field cases")


def test_c_dash_20_the_case_table_keeps_its_floors_and_agrees_with_the_field_rule():
    """C-DASH-20 (floors, T2, T4): the intent of every case in the table (fault or no fault) agrees with the
    test's own field rule and with the pinned replay_record; each (op, listed field) pair has a faulty case for
    removed, null and a wrong type; the claim's named variants all appear; the line a case replaces is the one a
    fault must name. Never runs dashboard.py."""
    prefetch([c["file"] for c in CASES20])
    wrong = []
    for c in CASES20:
        a = analyze(c["file"])
        if bool(a["faulty"]) != c["fault"] or (c["fault"] and a["faulty"] != {c["line"]}):
            wrong.append("%s: intent fault=%s, oracle says lines %s" % (c["name"], c["fault"], sorted(a["faulty"])))
    assert not wrong, " | ".join(wrong[:8])
    have = {(c["op"], c["field"], c["variant"]) for c in CASES20 if c["fault"]}
    for op, fields in LISTED.items():
        for f in fields:
            for variant in ("removed", "null") + (('"3"', "3.0", "true") if f == "gate_id" else ("7",)):
                assert (op, f, variant) in have, "no faulty case for %s.%s as %s" % (op, f, variant)
    for op in LISTED:
        assert (op, "at", "empty") in have
    for v in ("PASS", "ok", "empty"):
        assert ("gate", "status", v) in have
    for v in ("maybe", "Yes"):
        assert ("signoff", "verdict", v) in have
    clean = {(c["op"], c["field"], c["variant"]) for c in CASES20 if not c["fault"]}
    for want in (("gate", "model", "5"), ("gate", "report", "null"), ("gate", "inputs", "absent"),
                 ("artifact", "at+path", "absent"), ("artifact", "at", "empty"), ("item_close", "slug", "extra key")):
        assert want in clean, "no clean case for %s.%s as %s" % want


def test_c_dash_20_the_field_rule_reads_the_json_line_itself():
    """C-DASH-20 (T4): the test's own field rule takes the type from the JSON value on the line: true, 3.0 and
    "3" are no integer for gate_id, the number 7 is no string, null is a wrong type and an empty string is a
    string; an artifact and an item_close never fault by this rule."""
    item = mk("item", 1, gate_id=3)
    assert field_fault(item) is None
    for bad in (True, False, 3.0, "3", None):
        assert field_fault(dict(item, gate_id=bad)), "gate_id %r must fault" % (bad,)
    gate = mk("gate", 1)
    assert field_fault(gate) is None and field_fault(dict(gate, checker="")) is None
    for key, bad in (("stage", 7), ("checker", None), ("input_hash", 7.5), ("slug", True), ("at", ""), ("status", "PASS")):
        assert field_fault(dict(gate, **{key: bad})), "gate %s %r must fault" % (key, bad)
    assert field_fault(mk("signoff", 1, verdict="maybe")) and field_fault(mk("signoff", 1, verdict="Yes"))
    assert field_fault(mk("link", 1, from_kind=None))
    assert field_fault(mk("artifact", 1, at=GONE, path=GONE)) is None and field_fault(mk("item_close", 1, slug="x")) is None


def test_c_dash_20_known_bad_fixtures_fail_the_verdict_and_right_outcomes_pass():
    """C-DASH-20 (B_f a to m): every stored wrong outcome is a violation of the verdict function (a field fault
    accepted, a free-field oddity rejected, the amber chip missing), every stored right outcome is accepted, and
    the stored files are the table's own."""
    cases = fixture_cases("C-DASH-20", [n for n, _ in NAMED20])
    prefetch([bytes.fromhex(c["file_hex"]) for c in cases])
    wrong = []
    for c, (name, key) in zip(cases, NAMED20):
        f, slugs, mode = bytes.fromhex(c["file_hex"]), tuple(c["slugs"]), c["mode"]
        expect = tuple((s, p, chip) for s, p, chip in c.get("expect", []))
        mine = BY20[key]
        if (f, slugs, mode, expect) != (mine["file"], (), "write", mine["expect"]):
            wrong.append("%s: the stored file differs from the table's case %s" % (name, key))
        if not verdict_file(f, slugs, mode, c["recorded"], expect):
            wrong.append("%s: the recorded wrong outcome passed the verdict" % name)
        for v in verdict_file(f, slugs, mode, c["right"], expect):
            wrong.append("%s: the right outcome failed: %s" % (name, v))
    assert not wrong, " | ".join(wrong)


# ---------------------------------------------------------------- C-DASH-21: the slugs in view, their order, their isolation
RED = {"color": "red", "state": "failed", "reason": None, "text": "failed"}
CLAIMS_SHA = hashlib.sha256(BASE_FILES["docs/claims.md"]).hexdigest()
WF_PATH = ".github/workflows/ci.yml"
WF_BYTES = b"name: acme-ci\n"
ISO_FILES = {**BASE_FILES, WF_PATH: WF_BYTES}
ISO_TOML = ('[runners.runner-a]\nkind = "ci-hosted"\ndata = "synthetic"\nproof = ["lint"]\nworkflow = "%s"\n' % WF_PATH)
LT_A = "2026-03-01T10:30:00"                    # the old ledger_time: the newest line of the A-only ledger
B_OTHER = ["demo", "design-signoff", "infra-proof", "staging-x", "staging-y"]    # the other rows of slug b


def rows_of(f):
    """The rows of a clean ledger file: every non-blank line parsed as JSON (the ledgers of C-DASH-21 hold no fault)."""
    return [json.loads(p.decode("utf-8")) for p in f.split(b"\n") if p.strip()]


def string_slugs(rows):
    """The distinct string slugs of the rows of any table; an item_close line adds none, a non-string slug adds none."""
    return {r["slug"] for r in rows if r.get("op") != "item_close" and type(r.get("slug")) is str}


def worst(colors):
    """The worst-colour rule: any red gives red; else any amber, or green mixed with grey, gives amber; all green
    gives green; all grey (or an empty list) gives grey."""
    cs = set(colors)
    if "red" in cs:
        return "red"
    if "amber" in cs or ("green" in cs and "grey" in cs):
        return "amber"
    return "green" if cs == {"green"} else "grey"


def grey_obj(name):
    """A slug object whose 16 chips read 'not run' (dashboard-match 'skipped or not run') and whose four rings read grey."""
    return {"slug": name, "phases": {p: dict(GREY_DM if p == "dashboard-match" else GREY) for p in PHASES},
            "rings": {k: "grey" for k in RINGS}}


def _bad_chip(c, want):
    return not (isinstance(c, dict) and c == want)


def judge21(f, slugs, block):
    """Every violation of C-DASH-21 in `block` (the parsed data block of one run) for the ledger bytes f and the --slug
    values `slugs`; [] = the block is right. The slugs in view come from the rows the test wrote and the --slug values
    (T13), never from the block. A chip is judged by its colour class from that slug's OWN rows only: grey when the
    slug has no row of the stage, red when its latest row failed, green or amber when its latest row passed (so a
    row of another slug can never explain a chip). Slugs no row names read 16 grey chips and four grey rings; element
    keys and other rows come from the slugs in view; with a single slug in view `combined` repeats that slug."""
    rows = rows_of(f)
    named = string_slugs(rows)
    view = sorted(set(slugs)) if slugs else sorted(named)
    gates = [r for r in rows if r.get("op") == "gate" and type(r.get("slug")) is str]
    links = [r for r in rows if r.get("op") == "link" and r.get("from_kind") == "element" and type(r.get("slug")) is str]
    if not isinstance(block, dict) or not isinstance(block.get("slugs"), list):
        return ["the block holds no slugs list"]
    objs = block["slugs"]
    v = []
    names = [o.get("slug") if isinstance(o, dict) else None for o in objs]
    if names != view:
        v.append("slugs in the block are %r, want %r (the --slug values %s, each once, in code point order)"
                 % (names, view, list(slugs) if slugs else "absent: every distinct string slug of a row"))
    for o in objs:
        if not isinstance(o, dict) or type(o.get("slug")) is not str:
            continue
        name, ph, rg = o["slug"], o.get("phases"), o.get("rings")
        if not isinstance(ph, dict) or sorted(ph) != sorted(PHASES):
            v.append("slug %r: its phases are not the 16 phase names" % name)
            continue
        grey = {p: (GREY_DM if p == "dashboard-match" else GREY) for p in PHASES}
        if name not in named:
            off = [p for p in PHASES if _bad_chip(ph[p], grey[p])]
            if off:
                v.append("slug %r names no row, so all 16 chips must read grey 'not run'; off: %s" % (name, [(p, ph[p]) for p in off][:3]))
            if rg != {"0": "grey", "1": "grey", "2": "grey", "3": "grey"}:
                v.append("slug %r names no row, so its four rings must read grey, not %r" % (name, rg))
            continue
        mine = [g for g in gates if g["slug"] == name]
        for p in GATE_PHASES:
            rs = [g for g in mine if g["stage"] == p]
            c = ph[p]
            color = c.get("color") if isinstance(c, dict) else None
            if not rs:
                if _bad_chip(c, grey[p]):
                    v.append("slug %r: the %s chip reads %r although the slug has no %s row" % (name, p, c, p))
            elif max(rs, key=lambda g: g["id"])["status"] == "fail":
                if color != "red":
                    v.append("slug %r: the %s chip reads %r although its latest %s row failed" % (name, p, c, p))
            elif color not in ("green", "amber"):
                v.append("slug %r: the %s chip reads %r although its latest %s row passed" % (name, p, c, p))
        own_links = [l for l in links if l["slug"] == name]
        for p in ("design-signoff", "demo"):
            if not own_links and _bad_chip(ph[p], grey[p]):
                v.append("slug %r: the %s chip reads %r although the slug links no element" % (name, p, ph[p]))
        if not any(g["stage"].startswith("infra:") for g in mine) and _bad_chip(ph["infra-proof"], grey["infra-proof"]):
            v.append("slug %r: the infra-proof chip reads %r although the slug has no infra: row" % (name, ph["infra-proof"]))
    comb = block.get("combined")
    if not isinstance(comb, dict):
        return v + ["the block holds no combined object"]
    want_el = sorted({l["from_id"] for l in links if l["slug"] in view})
    el = comb.get("elements")
    if not isinstance(el, dict) or sorted(el) != want_el:
        v.append("combined.elements names %r, want %r (only the element ids that a link row of a slug in view names)"
                 % (sorted(el) if isinstance(el, dict) else el, want_el))
    want_other = sorted({g["stage"] for g in gates if g["slug"] in view and g["stage"] not in GATE_PHASES
                         and not g["stage"].startswith("infra:")})
    if block.get("other_rows") != want_other:
        v.append("other_rows are %r, want %r (the stages of the slugs in view only)" % (block.get("other_rows"), want_other))
    if len(view) == 1 and len(objs) == 1 and isinstance(objs[0], dict) and isinstance(objs[0].get("phases"), dict):
        only = objs[0]
        colors = {p: c.get("color") for p, c in only["phases"].items() if isinstance(c, dict)}
        if comb.get("phases") != colors:
            v.append("combined.phases %r differ from the colours of the only slug in view" % (comb.get("phases"),))
        if comb.get("rings") != only.get("rings"):
            v.append("combined.rings %r differ from the rings of the only slug in view" % (comb.get("rings"),))
    return v


def render21(rig, f, slugs=(), toml=None, files=None):
    """One write-mode run on the ledger bytes f with the --slug values `slugs`: the outcome, and the violations (the
    replay verdict's own plus C-DASH-21's) read from the page re-read from disk."""
    o = run_case(rig, f, slugs, "write", toml=toml, files=files)
    bad = verdict_file(f, slugs, "write", o)
    if o["block"] is not None:
        bad += judge21(f, slugs, o["block"])
    return o, bad


def slug_obj(block, name):
    got = [s for s in block["slugs"] if s["slug"] == name]
    assert len(got) == 1, "the block holds %d objects for slug %r" % (len(got), name)
    return got[0]


# ---------------------------------------------------------------- C-DASH-21: the ledgers of the slug-view cases
S21 = ["B", "a", "a-b", "a.b", "a1", "a_b", "", "z", "~", "é", "～", "\U0001F600"]
EDGE_ORDER = ["", "B", "a", "a-b", "a.b", "a1", "a_b", "z", "~", "é", "～", "\U0001F600"]
TABLE21 = {"B": "gate", "a": "link", "a-b": "artifact", "a.b": "item", "a1": "signoff", "a_b": "gate", "": "artifact",
           "z": "link", "~": "item", "é": "signoff", "～": "gate", "\U0001F600": "link"}


def edge_ledger():
    """Twelve slugs over all five tables (gate, link, artifact, item, signoff), in a shuffled file order: upper case
    before lower case, punctuation, the empty string, a letter with a diacritic, a full-width tilde and an emoji outside
    the BMP (a UTF-16 sort would put the emoji before the tilde)."""
    count, rows = {}, []
    for s in S21:
        kind = TABLE21[s]
        count[kind] = count.get(kind, 0) + 1
        extra = {"gate_id": 1} if kind == "item" else {}
        rows.append(mk(kind, count[kind], slug=s, **extra))
    random.Random(21).shuffle(rows)
    return ledger_bytes(rows)


def order_cases21():
    """(label, ledger bytes, the slugs a right run lists): the claim's case B, a, b and the edge set above."""
    bab = ledger_bytes([mk("gate", 1, slug="a"), mk("gate", 2, slug="b"), mk("gate", 3, slug="B"),
                        mk("gate", 4, slug="a", stage="claim")])
    return [("B_a_b", bab, ["B", "a", "b"]), ("edge_set", edge_ledger(), EDGE_ORDER)]


def nonstring_ledger():
    """The good ledger plus artifact rows with slug 5, null, true and no slug, item rows with slug 7.5, null and no
    slug, and two item_close lines carrying a slug key ('ghost', 'ghost2')."""
    rows = good_rows() + [
        mk("artifact", 3, slug=5), mk("artifact", 4, slug=None), mk("artifact", 5, slug=True), mk("artifact", 6, slug=GONE),
        mk("item", 2, slug=7.5, gate_id=1), mk("item", 3, slug=None, gate_id=1), mk("item", 4, slug=GONE, gate_id=1),
        mk("item_close", 2, slug="ghost"), mk("item_close", 3, slug="ghost2")]
    return ledger_bytes(rows)


# ---------------------------------------------------------------- C-DASH-21: the slugs in view
def test_c_dash_21_slugs_list_in_code_point_order_whatever_table_names_them():
    """C-DASH-21: with no --slug the slugs in view are every distinct string slug of a row in any of the five tables,
    each once, in ascending code point order: the claim's case B, a, b (upper case first), then twelve slugs spread
    over gate, link, artifact, item and signoff rows (punctuation, the empty string, a diacritic, a full-width tilde, an
    emoji beyond the BMP). The expected list comes from the rows the test wrote, never from the block."""
    assert sorted(S21) == EDGE_ORDER, "the test's own expected order is not code point order"
    problems = []
    with rigged() as rig:
        for label, f, want in order_cases21():
            a = analyze(f)
            if a["faulty"] or a["slugs"] != want:
                problems.append("%s: the test's own ledger is not clean or its slugs %r differ from %r" % (label, a["slugs"], want))
            o, bad = render21(rig, f)
            problems += ["%s: %s" % (label, b) for b in bad]
            if o["block"] is not None and [s.get("slug") for s in o["block"]["slugs"]] != want:
                problems.append("%s: slugs %r, want %r" % (label, [s.get("slug") for s in o["block"]["slugs"]], want))
    report(problems, "the slug order")


ARGS21 = [(("b", "a", "b"), ["a", "b"]), (("a", "a"), ["a"]), (("zz", "a"), ["a", "zz"]), (("b", "B"), ["B", "b"]),
          (("a",), ["a"])]


def test_c_dash_21_the_slug_args_set_the_view_each_slug_once_in_order():
    """C-DASH-21: with --slug values the view is exactly those values, each once, ascending: --slug b --slug a --slug b
    lists a and b (two slug objects, not three) although a ledger slug B exists; --slug a --slug a lists a once; an
    unknown --slug sorts in with the known ones; B and b stay two slugs (no case folding); --slug a alone leaves b out."""
    f = ledger_bytes(good_rows() + [mk("gate", 5, slug="B", stage="claim")])
    problems = []
    with rigged() as rig:
        for slugs, want in ARGS21:
            o, bad = render21(rig, f, slugs)
            problems += ["--slug %s: %s" % (" --slug ".join(slugs), b) for b in bad]
            got = [s.get("slug") for s in o["block"]["slugs"]] if o["block"] is not None else None
            if got != want:
                problems.append("--slug %s: slugs %r, want %r" % (" --slug ".join(slugs), got, want))
    report(problems, "the --slug view")


def test_c_dash_21_non_string_slugs_and_item_close_lines_add_no_slug():
    """C-DASH-21: an artifact row with slug 5, null or true or none, an item row with slug 7.5, null or none, and
    an item_close line carrying "slug": "ghost" add no slug to the view (the good ledger still lists a and b); an
    explicit --slug ghost does list it, as an unknown slug (16 grey chips); the test's own replay oracle agrees the
    file is clean and holds only a and b."""
    f = nonstring_ledger()
    a = analyze(f)
    assert not a["faulty"] and a["slugs"] == ["a", "b"], "the test's own ledger is not the clean a, b file it claims: %s" % a
    problems = []
    with rigged() as rig:
        for slugs, want in (((), ["a", "b"]), (("ghost",), ["ghost"]), (("ghost", "ghost2", "a"), ["a", "ghost", "ghost2"])):
            o, bad = render21(rig, f, slugs)
            problems += ["%s: %s" % (list(slugs) or "no --slug", b) for b in bad]
            got = [s.get("slug") for s in o["block"]["slugs"]] if o["block"] is not None else None
            if got != want:
                problems.append("%s: slugs %r, want %r" % (list(slugs) or "no --slug", got, want))
    report(problems, "the non-string slugs and item_close lines")


def test_c_dash_21_an_unknown_slug_reads_sixteen_grey_chips_and_four_grey_rings():
    """C-DASH-21: a --slug that no row names (zz) shows a slug object whose 16 chips each read grey 'not run' with
    reason null (dashboard-match: 'skipped or not run') and whose four rings read grey; with zz alone in view,
    combined.phases and combined.rings read all grey, combined.elements is empty and other_rows is empty; ledger_time
    still reads the greatest at over every line (a cross-slug read). Run on the good ledger and on the rich
    two-slug ledger of the isolation pair, where a slug that leaked rows would show a colour."""
    problems = []
    with rigged() as rig:
        for label, f, toml, files in (("good", BASE, None, None), ("rich", L_AB, ISO_TOML, ISO_FILES)):
            o, bad = render21(rig, f, ("zz",), toml=toml, files=files)
            problems += ["%s: %s" % (label, b) for b in bad]
            blk = o["block"]
            if blk is None:
                continue
            want = grey_obj("zz")
            if E(blk["slugs"]) != E([want]):
                problems.append("%s: the zz object is %s, want %s" % (label, E(blk["slugs"])[:200], E([want])[:200]))
            comb = blk["combined"]
            if comb["phases"] != {p: "grey" for p in PHASES} or comb["rings"] != {k: "grey" for k in RINGS}:
                problems.append("%s: combined is not all grey: %s" % (label, E(comb)[:200]))
            if comb["elements"] != {} or blk["other_rows"] != []:
                problems.append("%s: elements %r / other_rows %r, want none" % (label, comb["elements"], blk["other_rows"]))
            times = [r["at"] for r in rows_of(f) if type(r.get("at")) is str]
            if blk["ledger_time"] != max(times):
                problems.append("%s: ledger_time %r, want the greatest at %r" % (label, blk["ledger_time"], max(times)))
        o, bad = render21(rig, BASE, ("zz", "a"))
        problems += ["zz with a: %s" % b for b in bad]
        if o["block"] is not None:
            zz, a = slug_obj(o["block"], "zz"), slug_obj(o["block"], "a")
            if E(zz) != E(grey_obj("zz")):
                problems.append("zz beside a: the zz object is not all grey: %s" % E(zz)[:200])
            if all(c["color"] == "grey" for c in a["phases"].values()):
                problems.append("zz beside a: the a object is all grey, so the pair proves nothing")
    report(problems, "the unknown slug")


# ---------------------------------------------------------------- C-DASH-21: the isolation pair (slug a alone, slug a with noise of b)
def stored_inputs(files, stale=()):
    """(input_hash, inputs text) by the claims' own formula; a path in `stale` stores a wrong sha256 (the row then
    reads 'input changed <path>' with every other stored value consistent)."""
    pairs = sorted((p, "0" * 64 if p in stale else hashlib.sha256(d).hexdigest()) for p, d in files.items())
    return (hashlib.sha256("\n".join("%s %s" % x for x in pairs).encode("utf-8")).hexdigest(),
            json.dumps([{"path": p, "sha256": s} for p, s in pairs]))


def gate_spec(slug, stage, status, at, files=None, stale=(), checker=None, **extra):
    """A gate row without its id: inputs and input_hash for `files` (BASE_FILES unless given), the checker and model a
    stage needs to read green (inspection and a model for spec-inspection)."""
    ih, inputs = stored_inputs(BASE_FILES if files is None else files, stale)
    r = {"op": "gate", "slug": slug, "stage": stage, "checker": checker or ("inspection" if stage == "spec-inspection" else "check-" + stage),
         "status": status, "input_hash": ih, "inputs": inputs, "report": "",
         "model": "model-y" if stage == "spec-inspection" else "", "at": at}
    r.update(extra)
    return r


def assemble(specs):
    """Specs in file order -> rows with ids per op (1, 2, 3 ... in file order). A spec's `ref` names its row, `ref_gate`
    on an item names the gate row it hangs on, `ref_item` on an item_close names the item; `_after` is dropped."""
    count, refs, out = {}, {}, []
    for s in specs:
        r = {k: v for k, v in s.items() if k not in ("ref", "ref_gate", "ref_item", "_after")}
        if r["op"] == "item_close":
            r["id"] = refs[s["ref_item"]]
        else:
            count[r["op"]] = count.get(r["op"], 0) + 1
            r["id"] = count[r["op"]]
            if "ref" in s:
                refs[s["ref"]] = r["id"]
        if "ref_gate" in s:
            r["gate_id"] = refs[s["ref_gate"]]
        out.append(r)
    return out


def a_specs():
    """Slug a alone: green, amber (a stale stored input, an open finding) and red chips, a dashboard-match pass an hour
    old, a passing infra:runner-a lint row for the current workflow hash, an element with a link and a yes signoff, a
    stage the phase table does not name, an element only a links and a stage only a has (staging-z: the converse pair
    needs a row of a that b's chips, elements and other rows could show), and a newest line at LT_A."""
    wf = {WF_PATH: WF_BYTES}
    return [
        {"op": "artifact", "slug": "a", "kind": "spec", "path": "docs/spec.md", "sha256": SPEC_SHA, "stage": "spec",
         "commit_sha": "c0ffee1", "at": "2026-03-01T09:00:00"},                                              # 0
        gate_spec("a", "spec", "pass", "2026-03-01T09:05:00"),                                                # 1
        gate_spec("a", "spec-inspection", "pass", "2026-03-01T09:07:00"),                                     # 2
        gate_spec("a", "dashboard-match", "pass", "2026-03-01T09:20:00"),                                     # 3
        gate_spec("a", "claim", "pass", "2026-03-01T09:10:00", stale=("docs/claims.md",)),                    # 4
        {"op": "link", "slug": "a", "from_kind": "element", "from_id": "E-ACME-01", "to_kind": "test",
         "to_id": "T-1", "pin": "", "at": "2026-03-01T09:11:00"},                                            # 5
        gate_spec("a", "review", "fail", "2026-03-01T09:12:00"),                                              # 6
        dict(gate_spec("a", "build", "pass", "2026-03-01T09:13:00"), ref="g-build"),                          # 7
        {"op": "item", "slug": "a", "text": "an open question", "status": "open", "closed_by": None,
         "at": "2026-03-01T09:14:00", "ref": "i-build", "ref_gate": "g-build"},                              # 8
        gate_spec("a", "handoff", "pass", "2026-03-01T09:15:00"),                                             # 9
        gate_spec("a", "staging-x", "pass", "2026-03-01T09:16:00"),                                           # 10
        gate_spec("a", "infra:runner-a", "pass", "2026-03-01T09:17:00", files=wf, checker="lint"),            # 11
        {"op": "signoff", "slug": "a", "element_id": "E-ACME-01", "owner": "pat", "decision_id": "D-1",
         "verdict": "yes", "at": "2026-03-01T09:18:00"},                                                      # 12
        {"op": "link", "slug": "a", "from_kind": "element", "from_id": "E-ACME-A-ONLY", "to_kind": "test",
         "to_id": "T-3", "pin": "", "at": "2026-03-01T09:19:00"},                                            # 13
        gate_spec("a", "staging-z", "pass", "2026-03-01T09:19:30"),                                           # 14
        {"op": "artifact", "slug": "a", "kind": "test", "path": "docs/claims.md", "sha256": CLAIMS_SHA, "stage": "test",
         "commit_sha": "c0ffee3", "at": LT_A},                                                                # 15
    ]


def noise_specs(a):
    """Slug b's noise around the A rows `a`: for each of the 13 gate stages a pass and a fail row (the last one opposite
    to a's latest, so a leak must show), infra rows of a configured runner (pass, then fail) and of one the config does
    not list, two other stages (one a also has), a gate row for each of design-signoff, infra-proof and demo (no gate stages), three element links (one a also links, one only b links, one only b
    links with no signoff) and three artifacts. No signoff or item row. Every at is no later than LT_A (one equals it).
    Each row carries `_after`, the index of the a row it follows (-1: before them all)."""
    last_a, status_a = {}, {}
    for i, s in enumerate(a):
        if s["op"] == "gate":
            last_a[s["stage"]], status_a[s["stage"]] = i, s["status"]
    spread = {"test": 3, "codebase": 6, "staging": 9, "mike-test": 10, "dashboard-lint": 11, "trail": 12}
    out, tick = [], [0]

    def at():
        tick[0] += 1
        return "2026-03-01T08:%02d:00" % tick[0]

    def put(after, row):
        out.append(dict(row, _after=after))

    for stage in GATE_PHASES:
        order = ("pass", "fail") if status_a.get(stage) == "pass" else ("fail", "pass")
        for status in order:
            put(last_a.get(stage, spread.get(stage)), gate_spec("b", stage, status, at()))
    wf = {WF_PATH: WF_BYTES}
    put(last_a["infra:runner-a"], gate_spec("b", "infra:runner-a", "pass", at(), files=wf, checker="lint"))
    put(last_a["infra:runner-a"], gate_spec("b", "infra:runner-a", "fail", at(), files=wf, checker="lint"))
    put(last_a["infra:runner-a"], gate_spec("b", "infra:runner-b", "pass", at(), files=wf, checker="lint"))
    put(last_a["staging-x"], gate_spec("b", "staging-x", "fail", at()))
    put(last_a["staging-x"], gate_spec("b", "staging-y", "pass", at()))
    for stage in ("design-signoff", "infra-proof", "demo"):          # no gate stage: each reads as an other row
        put(last_a["staging-x"], gate_spec("b", stage, "pass", at()))
    for after, eid in ((5, "E-ACME-01"), (8, "E-ACME-B-ONLY"), (9, "E-ACME-02")):
        put(after, {"op": "link", "slug": "b", "from_kind": "element", "from_id": eid, "to_kind": "test", "to_id": "T-9",
                    "pin": "", "at": at()})
    put(-1, {"op": "artifact", "slug": "b", "kind": "spec", "path": "docs/spec.md", "sha256": SPEC_SHA, "stage": "spec",
             "commit_sha": "c0ffee9", "at": at()})
    put(5, {"op": "artifact", "slug": "b", "kind": "test", "path": "docs/claims.md", "sha256": CLAIMS_SHA, "stage": "test",
            "commit_sha": "c0ffeea", "at": at()})
    put(len(a) - 1, {"op": "artifact", "slug": "b", "kind": "handoff", "path": "docs/spec.md", "sha256": SPEC_SHA,
                     "stage": "handoff", "commit_sha": "c0ffeeb", "at": LT_A})
    return out


def merge_specs(a, noise):
    out = [n for n in noise if n["_after"] < 0]
    for i, s in enumerate(a):
        out.append(s)
        out.extend(n for n in noise if n["_after"] == i)
    return out


A_SPECS = a_specs()
MERGED = merge_specs(A_SPECS, noise_specs(A_SPECS))
L_A = ledger_bytes(assemble(A_SPECS))
L_AB = ledger_bytes(assemble(MERGED))
# The converse pair (A = b, B = a): b's rows alone, kept with the signoff rows (read across slugs, so both ledgers hold
# the same ones), and the same rows followed by a's gate, link and artifact rows: noise(a) of the formal, every at no
# later than LT_A, an element and a stage only a has, a's latest status opposite to b's at every stage both hold.
B_SPECS = [s for s in MERGED if s.get("slug") == "b" or s["op"] == "signoff"]
A_NOISE = [s for s in A_SPECS if s["op"] in ("gate", "link", "artifact")]
L_B = ledger_bytes(assemble(B_SPECS))
L_BA = ledger_bytes(assemble(B_SPECS + A_NOISE))
AB_OTHER = sorted(B_OTHER + ["staging-z"])                # the other rows of a and b together


def no_ids(r):
    return {k: v for k, v in r.items() if k not in ("id", "gate_id")}


def iso_renders(rig, extra=()):
    """The five renders of the pair (config and workflow file in place): R0 = a alone, no --slug; R1 = a alone,
    --slug a; R2 = a with b's noise, --slug a; R3 = a with b's noise, no --slug; R4 = a with b's noise, --slug b;
    plus the (name, ledger, slugs) renders in `extra`. Returns ({name: block}, violations)."""
    plan = [("R0", L_A, ()), ("R1", L_A, ("a",)), ("R2", L_AB, ("a",)), ("R3", L_AB, ()), ("R4", L_AB, ("b",))]
    plan += list(extra)
    blocks, bad = {}, []
    for name, f, slugs in plan:
        o, vs = render21(rig, f, slugs, toml=ISO_TOML, files=ISO_FILES)
        bad += ["%s: %s" % (name, x) for x in vs]
        blocks[name] = o["block"]
    return blocks, bad


def test_c_dash_21_noise_of_slug_b_leaves_the_slug_a_object_byte_for_byte_alone():
    """C-DASH-21 (isolation pair): the object of slug a read from the page is byte for byte the same (E(slug_obj)) in the
    render of a's rows alone (with and without --slug a), in the render of the same rows interleaved with slug b's
    noise (every gate stage pass and fail, infra: rows, element links, artifacts, all dated no later than the old
    ledger_time) with --slug a, and as the first object of the render with no --slug; every render also passes the
    colour-class verdict that reads a slug's own rows only. Non-vacuity: a's object holds green, amber and red chips
    and a non-grey infra-proof chip, and b's object differs from it."""
    with rigged() as rig:
        r, bad = iso_renders(rig)
    report(bad, "the five renders")
    texts = {n: E(slug_obj(r[n], "a")) for n in ("R0", "R1", "R2", "R3")}
    off = [n for n in texts if texts[n] != texts["R0"]]
    assert not off, "slug a's object changed in %s: %s vs %s" % (off, texts["R0"][:240], texts[off[0]][:240] if off else "")
    assert E(r["R0"]) == E(r["R1"]), "the a-only ledger renders differently with and without --slug a"
    a_obj = slug_obj(r["R0"], "a")
    colors = {c["color"] for c in a_obj["phases"].values()}
    assert {"green", "amber", "red"} <= colors, "a's object holds only %s: the pair could pass on nothing" % sorted(colors)
    assert a_obj["phases"]["infra-proof"]["color"] != "grey", "a has an infra: row, so its infra-proof chip is not grey"
    b_obj = slug_obj(r["R3"], "b")
    assert E(b_obj) != texts["R0"] and any(c["color"] != "grey" for c in b_obj["phases"].values()), "b's object is a's or is all grey"


def test_c_dash_21_with_slug_a_combined_other_rows_and_elements_read_only_slug_a():
    """C-DASH-21: with --slug a, the render of a's rows interleaved with b's noise has the same combined (phases,
    rings, element keys and colours), other_rows and ledger_time as the render of a's rows alone: no element, no
    other row and no combined colour that only b's rows explain. With b in view (no --slug) the same noise does
    feed them, so the equality cannot hold for lack of anything to read: four element ids (two only b links) and six
    other stages (five of them b's)."""
    with rigged() as rig:
        r, bad = iso_renders(rig)
    report(bad, "the five renders")
    x, y = r["R1"], r["R2"]
    problems = []
    for label, p, q in (("ledger_time", x["ledger_time"], y["ledger_time"]), ("combined.phases", x["combined"]["phases"], y["combined"]["phases"]),
                        ("combined.rings", x["combined"]["rings"], y["combined"]["rings"]),
                        ("combined.elements", x["combined"]["elements"], y["combined"]["elements"]),
                        ("other_rows", x["other_rows"], y["other_rows"])):
        if E(p) != E(q):
            problems.append("%s differs: a alone %s, a with b's noise %s" % (label, E(p)[:160], E(q)[:160]))
    assert not problems, " | ".join(problems)
    assert sorted(y["combined"]["elements"]) == ["E-ACME-01", "E-ACME-A-ONLY"], y["combined"]["elements"]
    assert y["other_rows"] == ["staging-x", "staging-z"] and y["ledger_time"] == LT_A, (y["other_rows"], y["ledger_time"])
    both = r["R3"]
    assert sorted(both["combined"]["elements"]) == ["E-ACME-01", "E-ACME-02", "E-ACME-A-ONLY", "E-ACME-B-ONLY"], both["combined"]["elements"]
    assert both["other_rows"] == AB_OTHER and both["ledger_time"] == LT_A, (both["other_rows"], both["ledger_time"])


def test_c_dash_21_slug_a_rows_never_color_slug_b_chips_either():
    """C-DASH-21 (the converse pair, A = b and B = a in the formal): slug b's object is byte for byte the same in the
    render of b's rows alone (R5, --slug b) and in the render of the same rows followed by a's gate, link and artifact
    rows (R6, --slug b), whose latest status at every stage both hold is the opposite of b's and which add an element
    and a stage only a has; R6's ledger_time, combined and other_rows equal R5's, which hold b's own three element ids
    and other rows. Also b's object reads the same with a in view (no --slug) and with --slug b on the pair's ledger:
    one slug's rows color only that slug's chips in both directions."""
    with rigged() as rig:
        r, bad = iso_renders(rig, extra=(("R5", L_B, ("b",)), ("R6", L_BA, ("b",))))
    report(bad, "the seven renders")
    alone, noisy = E(slug_obj(r["R5"], "b")), E(slug_obj(r["R6"], "b"))
    assert alone == noisy, "a's rows changed b's object: %s vs %s" % (alone[:240], noisy[:240])
    problems = []
    for label in ("ledger_time", "combined", "other_rows"):
        if E(r["R5"][label]) != E(r["R6"][label]):
            problems.append("%s differs: b alone %s, b with a's rows %s" % (label, E(r["R5"][label])[:160], E(r["R6"][label])[:160]))
    assert not problems, " | ".join(problems)
    assert sorted(r["R5"]["combined"]["elements"]) == ["E-ACME-01", "E-ACME-02", "E-ACME-B-ONLY"], r["R5"]["combined"]["elements"]
    assert r["R5"]["other_rows"] == B_OTHER and r["R5"]["ledger_time"] == LT_A, (r["R5"]["other_rows"], r["R5"]["ledger_time"])
    b_obj = slug_obj(r["R5"], "b")
    assert {"green", "red"} <= {c["color"] for c in b_obj["phases"].values()}, "b's object lacks a green or a red chip"
    both, view = E(slug_obj(r["R3"], "b")), E(slug_obj(r["R4"], "b"))
    assert both == view, "b's object depends on which slugs are in view: %s vs %s" % (both[:240], view[:240])
    assert sorted(r["R4"]["combined"]["elements"]) == ["E-ACME-01", "E-ACME-02", "E-ACME-B-ONLY"], r["R4"]["combined"]["elements"]
    assert r["R4"]["other_rows"] == B_OTHER, r["R4"]["other_rows"]


def test_c_dash_21_the_isolation_pair_is_a_real_pair_and_b_s_noise_covers_every_stage():
    """C-DASH-21 (T2: the noise must touch something): from the bytes the test wrote, the ledger with noise holds a's
    rows unchanged (ids aside), slug b's rows are only gate, link and artifact rows dated no later than the old
    ledger_time (one dated exactly then) so ledger_time cannot move, b has a pass row and a fail row at each of the 13
    gate stages with its latest row opposite to a's latest where a has one, infra: rows of a configured and an
    unconfigured runner, a stage only b has, an element a links and one only b links, and an artifact; ids ascend in
    file order and the item hangs on the right gate. The converse pair: b's ledger holds b's rows and the signoff rows,
    the other holds the same lines followed by a's gate, link and artifact rows only (all dated no later than the old
    ledger_time), a links an element and holds a stage that b lacks, and a's latest status at every gate stage both
    hold is the opposite of b's. Never runs dashboard.py."""
    ra, rab = rows_of(L_A), rows_of(L_AB)
    assert [no_ids(r) for r in rab if r.get("slug") != "b"] == [no_ids(r) for r in ra], "the A rows differ between the two ledgers"
    b = [r for r in rab if r.get("slug") == "b"]
    assert {r["op"] for r in b} == {"gate", "link", "artifact"}, "b's noise holds other row kinds"
    late = [r["at"] for r in b if r["at"] > LT_A]
    assert not late, "noise dated after the old ledger_time: %s" % late
    assert any(r["at"] == LT_A for r in b), "no noise row sits exactly at the old ledger_time"
    assert max(r["at"] for r in ra) == LT_A == max(r["at"] for r in rab), "ledger_time moves between the ledgers"
    for ledger in (ra, rab):
        for op in ("artifact", "gate", "link", "item", "signoff"):
            ids = [r["id"] for r in ledger if r["op"] == op]
            assert ids == list(range(1, len(ids) + 1)), "%s ids do not ascend in file order: %s" % (op, ids)
    gates_a = [r for r in rab if r["op"] == "gate" and r["slug"] == "a"]
    gates_b = [r for r in b if r["op"] == "gate"]
    for stage in GATE_PHASES:
        mine = [g for g in gates_b if g["stage"] == stage]
        assert {g["status"] for g in mine} == {"pass", "fail"}, "b lacks a pass and a fail row at %s" % stage
        theirs = [g for g in gates_a if g["stage"] == stage]
        if theirs:
            assert max(mine, key=lambda g: g["id"])["status"] != max(theirs, key=lambda g: g["id"])["status"], \
                "b's latest %s row has the status of a's" % stage
    assert {"infra:runner-a", "infra:runner-b"} <= {g["stage"] for g in gates_b}
    assert {g["status"] for g in gates_b if g["stage"] == "infra:runner-a"} == {"pass", "fail"}
    assert "staging-y" in {g["stage"] for g in gates_b} and "staging-y" not in {g["stage"] for g in gates_a}
    assert {"design-signoff", "infra-proof", "demo"} <= {g["stage"] for g in gates_b}, "b lacks a row of a phase that is no gate stage"
    assert sorted({g["stage"] for g in gates_a + gates_b if g["stage"] not in GATE_PHASES and not g["stage"].startswith("infra:")}) == AB_OTHER
    assert sorted({g["stage"] for g in gates_b if g["stage"] not in GATE_PHASES and not g["stage"].startswith("infra:")}) == B_OTHER
    links_b = {r["from_id"] for r in b if r["op"] == "link"}
    links_a = {r["from_id"] for r in rab if r["op"] == "link" and r["slug"] == "a"}
    assert links_a & links_b and links_b - links_a, "b's links must share one element with a and add one only b links"
    assert links_a - links_b, "a must link an element b does not, or the converse pair proves nothing on elements"
    assert "staging-z" in {g["stage"] for g in gates_a} and "staging-z" not in {g["stage"] for g in gates_b}
    rb, rba = rows_of(L_B), rows_of(L_BA)
    assert rba[:len(rb)] == rb, "the converse ledger does not start with b's own lines"
    tail = rba[len(rb):]
    assert tail and {r["slug"] for r in tail} == {"a"} and {r["op"] for r in tail} == {"gate", "link", "artifact"}, \
        "the converse noise holds rows other than a's gate, link and artifact rows"
    assert [no_ids(r) for r in tail] == [no_ids(r) for r in ra if r["op"] in ("gate", "link", "artifact")]
    assert {r["slug"] for r in rb if r["op"] != "signoff"} == {"b"} and [no_ids(r) for r in rb if r["op"] == "signoff"] \
        == [no_ids(r) for r in ra if r["op"] == "signoff"], "b's ledger holds a row of a other than the signoff rows"
    assert max(r["at"] for r in tail) <= LT_A and max(r["at"] for r in rb) == LT_A == max(r["at"] for r in rba)
    for stage in GATE_PHASES:
        mine = [g for g in rb if g["op"] == "gate" and g["stage"] == stage]
        theirs = [g for g in tail if g["op"] == "gate" and g["stage"] == stage]
        if mine and theirs:
            assert max(theirs, key=lambda g: g["id"])["status"] != max(mine, key=lambda g: g["id"])["status"], \
                "a's latest %s row has the status of b's" % stage
    shared = {s for s in GATE_PHASES if any(g["op"] == "gate" and g["stage"] == s for g in tail)}
    assert shared == {"spec", "spec-inspection", "dashboard-match", "claim", "review", "build", "handoff"}, \
        "a's rows touch the gate stages %s of b's, want the seven a holds" % sorted(shared)
    for ledger in (rb, rba):
        for op in ("artifact", "gate", "link", "signoff"):
            ids = [r["id"] for r in ledger if r["op"] == op]
            assert ids == list(range(1, len(ids) + 1)), "%s ids do not ascend in file order: %s" % (op, ids)
    assert any(r["op"] == "artifact" for r in b)
    item = [r for r in rab if r["op"] == "item"][0]
    host = [g for g in rab if g["op"] == "gate" and g["id"] == item["gate_id"]][0]
    assert host["slug"] == "a" and host["stage"] == "build", "the item hangs on the wrong gate row"
    for f in (L_A, L_AB, L_B, L_BA):
        a = analyze(f)
        assert not a["faulty"], "the pair's own ledger is not clean: %s" % sorted(a["faulty"])
    assert analyze(L_A)["slugs"] == ["a"] and analyze(L_AB)["slugs"] == ["a", "b"]
    assert analyze(L_B)["slugs"] == ["a", "b"] and analyze(L_BA)["slugs"] == ["a", "b"], "the signoff rows name slug a"
    assert stored_inputs(BASE_FILES) == (IH, INPUTS), "the test's two input_hash helpers disagree"


# ---------------------------------------------------------------- C-DASH-21: stored wrong blocks (B_f a to i) and the verdict's own self-check
NAMES21 = ["a_order_a_B_b", "b_ghost_from_item_close", "c_slug_5_from_artifact", "d_unknown_slug_claim_amber",
           "e_review_red_from_other_slug", "f_elements_of_other_slug", "g_other_rows_of_other_slug",
           "h_three_slug_objects", "i_unknown_slug_dashboard_match_not_run"]


def cases21():
    """The ledgers and --slug values of B_f a to i of C-DASH-21 (small ledgers: gate, link and artifact rows)."""
    one = hand_line
    c = []

    def add(name, f, slugs=()):
        c.append({"name": name, "file": f, "slugs": tuple(slugs)})

    add(NAMES21[0], one(mk("gate", 1, slug="a")) + one(mk("gate", 2, slug="B")) + one(mk("gate", 3, slug="b")))
    add(NAMES21[1], one(mk("gate", 1, slug="a")) + one(mk("item", 1, slug="a", gate_id=1)) + one(mk("item_close", 1, slug="ghost")))
    add(NAMES21[2], one(mk("gate", 1, slug="a")) + one(mk("artifact", 1, slug=5)))
    add(NAMES21[3], one(mk("gate", 1, slug="a")) + one(mk("gate", 2, slug="a", stage="claim")), ("zz",))
    add(NAMES21[4], one(mk("gate", 1, slug="a")) + one(mk("gate", 2, slug="b", stage="review", status="fail")))
    add(NAMES21[5], one(mk("gate", 1, slug="a")) + one(mk("link", 1, slug="a", from_id="E-ACME-01")) + one(mk("gate", 2, slug="b"))
        + one(mk("link", 2, slug="b", from_id="E-ACME-02")), ("a",))
    add(NAMES21[6], one(mk("gate", 1, slug="a")) + one(mk("gate", 2, slug="b", stage="staging-x")), ("a",))
    add(NAMES21[7], one(mk("gate", 1, slug="a")) + one(mk("gate", 2, slug="b")), ("b", "a", "b"))
    add(NAMES21[8], one(mk("gate", 1, slug="a")), ("zz",))
    return c


CASES21 = cases21()
BY21 = {c["name"]: c for c in CASES21}


def mini_block(f, slugs):
    """The right block of one small clean ledger (gate, link and artifact rows with current inputs; no signoff, infra:,
    dashboard-match, spec-inspection or dashboard-lint row): a passing row reads green, a failing one red, a stage
    with no row grey, elements grey (no signoff), rings and combined by the worst-colour rule. Plain Python from the rows,
    used by the self-check below and by the generator of the stored fixtures."""
    rows = rows_of(f)
    for r in rows:
        assert r["op"] != "signoff" and r.get("stage") not in ("dashboard-match", "spec-inspection", "dashboard-lint") \
            and not str(r.get("stage", "")).startswith("infra:"), "mini_block does not model this row: %r" % r
    named = string_slugs(rows)
    view = sorted(set(slugs)) if slugs else sorted(named)
    gates = [r for r in rows if r["op"] == "gate"]
    objs = []
    for name in view:
        mine = [g for g in gates if g["slug"] == name]
        ph = {}
        for p in PHASES:
            rs = [g for g in mine if g["stage"] == p]
            if p in GATE_PHASES and rs:
                ph[p] = dict(GREEN if max(rs, key=lambda g: g["id"])["status"] == "pass" else RED)
            else:
                ph[p] = dict(GREY_DM if p == "dashboard-match" else GREY)
        objs.append({"slug": name, "phases": ph, "rings": {k: worst([ph[p]["color"] for p in m]) for k, m in RINGS.items()}})
    times = [r["at"] for r in rows if type(r.get("at")) is str]
    return {"schema": "truth-build-dashboard/1", "ledger_time": max(times) if times else None, "phases": list(PHASES),
            "slugs": objs,
            "combined": {"phases": {p: worst([o["phases"][p]["color"] for o in objs]) for p in PHASES},
                         "rings": {k: worst([o["rings"][k] for o in objs]) for k in RINGS},
                         "elements": {r["from_id"]: "grey" for r in rows if r["op"] == "link" and r["slug"] in view}},
            "other_rows": sorted({g["stage"] for g in gates if g["slug"] in view and g["stage"] not in GATE_PHASES})}


def _pick(block, name):
    return [s for s in block["slugs"] if s["slug"] == name][0]


def _copy(x):
    return json.loads(json.dumps(x))


def tamper_a(b):                                    # slugs in the order a, B, b (case-folded)
    b["slugs"] = [_pick(b, n) for n in ("a", "B", "b")]
    return b


def tamper_b(b):                                    # ghost, from an item_close line
    b["slugs"].append(grey_obj("ghost"))
    return b


def tamper_c(b):                                    # 5, from a non-string slug
    b["slugs"].insert(0, grey_obj(5))
    return b


def tamper_d(b):                                    # unknown --slug zz with an amber claim chip
    o = _pick(b, "zz")
    o["phases"]["claim"] = {"color": "amber", "state": "stale", "reason": "no data", "text": "stale: no data"}
    o["rings"]["0"] = b["combined"]["phases"]["claim"] = b["combined"]["rings"]["0"] = "amber"
    return b


def tamper_e(b):                                    # a's review chip red only because b's review row failed
    o = _pick(b, "a")
    o["phases"]["review"] = dict(RED)
    o["rings"]["0"] = "red"
    return b


def tamper_f(b):                                    # an element only b links
    b["combined"]["elements"]["E-ACME-02"] = "grey"
    return b


def tamper_g(b):                                    # b's stage staging-x
    b["other_rows"] = ["staging-x"]
    return b


def tamper_h(b):                                    # --slug b --slug a --slug b: three objects
    b["slugs"] = [_pick(b, "b"), _pick(b, "a"), _copy(_pick(b, "b"))]
    return b


def tamper_i(b):                                    # dashboard-match text 'not run'
    _pick(b, "zz")["phases"]["dashboard-match"] = dict(GREY)
    return b


TAMPER21 = dict(zip(NAMES21, (tamper_a, tamper_b, tamper_c, tamper_d, tamper_e, tamper_f, tamper_g, tamper_h, tamper_i)))


def outcome21(block):
    """A clean write-mode outcome around a block: exit 0, the one JSON line, the page rewritten (synthetic, for the
    stored fixtures and the self-check)."""
    return {"exit": 0, "stdout": json.dumps({"ok": True, "out": PAGE, "changed": True}) + "\n", "stderr": "",
            "page_kept": False, "mtime_kept": False, "delta": [PAGE], "block": block}


def verdict21(f, slugs, o):
    return verdict_file(f, slugs, "write", o) + (judge21(f, slugs, o["block"]) if o["block"] is not None else ["no block"])


def test_c_dash_21_the_verdict_says_no_to_each_wrong_block_and_yes_to_the_right_one():
    """C-DASH-21 (T3, T10: the verdict can say NO): for each of the nine small ledgers of B_f, the right block built in plain
    Python from the rows is accepted and its tampered twin (the wrong block of that case) is refused; a right block of
    the rich pair's own slug a read as a single slug in view is refused when one element only b links is added. Never runs
    dashboard.py."""
    prefetch([c["file"] for c in CASES21])
    problems = []
    for c in CASES21:
        right = mini_block(c["file"], c["slugs"])
        for v in verdict21(c["file"], c["slugs"], outcome21(_copy(right))):
            problems.append("%s: the right block was refused: %s" % (c["name"], v))
        wrong = TAMPER21[c["name"]](_copy(right))
        if not verdict21(c["file"], c["slugs"], outcome21(wrong)):
            problems.append("%s: the tampered block passed the verdict" % c["name"])
    report(problems, "the verdict's self-check")
    f = ledger_bytes([mk("gate", 1, slug="a"), mk("link", 1, slug="a", from_id="E-ACME-01"), mk("gate", 2, slug="b"),
                      mk("link", 2, slug="b", from_id="E-ACME-02")])
    prefetch([f])
    right = mini_block(f, ("a",))
    assert not verdict21(f, ("a",), outcome21(_copy(right)))
    wrong = _copy(right)
    wrong["combined"]["elements"]["E-ACME-02"] = "grey"
    assert verdict21(f, ("a",), outcome21(wrong))


def test_c_dash_21_known_bad_fixtures_fail_the_verdict_and_right_blocks_pass():
    """C-DASH-21 (B_f a to i): every stored wrong block (an order a, B, b; ghost from an item_close; 5 from a non-string
    slug; an amber chip on an unknown slug; a review chip red from another slug's row; an element only b links and a stage
    only b has under --slug a; three objects for --slug b --slug a --slug b; the text 'not run' on an unknown
    slug's dashboard-match chip) is refused by the verdict, every stored right block is accepted, and the stored ledger
    bytes and --slug values are the test's own."""
    cases = fixture_cases("C-DASH-21", NAMES21)
    prefetch([bytes.fromhex(c["file_hex"]) for c in cases])
    wrong = []
    for c in cases:
        f, slugs = bytes.fromhex(c["file_hex"]), tuple(c["slugs"])
        mine = BY21[c["name"]]
        if (f, slugs, c["mode"]) != (mine["file"], mine["slugs"], "write"):
            wrong.append("%s: the stored ledger or --slug values differ from the test's own case" % c["name"])
        if not verdict21(f, slugs, c["recorded"]):
            wrong.append("%s: the recorded wrong block passed the verdict" % c["name"])
        for v in verdict21(f, slugs, c["right"]):
            wrong.append("%s: the right block failed: %s" % (c["name"], v))
    assert not wrong, " | ".join(wrong)


# ---------------------------------------------------------------- C-DASH-22: no database, no clock, no environment
ENV22 = {"TZ": "XST5XDT,M3.2.0/2,M11.1.0/2", "SOURCE_DATE_EPOCH": "0", "NO_COLOR": "1", "FORCE_COLOR": "1",
         "LC_ALL": "C", "BUILD_DASHBOARD_COLOR": "green", "DASH_GREEN": "red"}
ENV22_MORE = {"USER": "nobody22", "LOGNAME": "nobody22", "COLUMNS": "7", "LINES": "3", "TERM": "dumb"}
ENV_NAME = re.compile(r"[A-Za-z_][A-Za-z0-9_]{0,254}")     # a literal shaped like a variable name
ENV_SKIP = ("PYTHON", "DYLD_", "LD_", "MALLOC", "Malloc", "__")  # the interpreter's own names: run d never sets them
TZ22 = ENV22["TZ"]                                        # jumps forward one hour on 2026-03-08 at 02:00
STALE_DM = {"color": "amber", "state": "stale", "reason": "older than 24 h", "text": "stale: older than 24 h"}
PASSED_24 = {"color": "green", "state": "passed", "reason": None, "text": "passed, 24 h old"}
PASSED_1H = {"color": "green", "state": "passed", "reason": None, "text": "passed, 1 h old"}
JUNK_DB = bytes(random.Random(22).getrandbits(8) for _ in range(64))
DM_AT = "2026-03-08T01:30:00"                             # the dashboard-match row of the DST ledger
NEWEST_AT = "2026-03-09T02:30:00"                         # its newest line: 25 h later as read, 24 real hours in TZ22

L22_ROWS = assemble(merge_specs(A_SPECS, noise_specs(A_SPECS)))
L22 = ledger_bytes(L22_ROWS)                              # two slugs; pass, fail and stale chips; an infra row; a dm row

L_DST = ledger_bytes(assemble([
    {"op": "artifact", "slug": "a", "kind": "spec", "path": "docs/spec.md", "sha256": SPEC_SHA, "stage": "spec",
     "commit_sha": "c0ffee1", "at": "2026-03-08T01:00:00"},
    gate_spec("a", "spec", "pass", "2026-03-08T01:10:00"),
    gate_spec("a", "dashboard-match", "pass", DM_AT),
    {"op": "artifact", "slug": "a", "kind": "test", "path": "docs/claims.md", "sha256": CLAIMS_SHA, "stage": "test",
     "commit_sha": "c0ffee3", "at": NEWEST_AT},
]))
L_NOAT = ledger_bytes([mk("artifact", 1, slug="a", at=GONE), mk("artifact", 2, slug="b", at=GONE)])   # no clock stand-in


def ptext(b):
    return b.decode("utf-8", "surrogateescape")


def dbstate(path):
    """None for a missing file, else the sha256 and st_mtime_ns of the file at `path` (a database this test planted)."""
    try:
        st = os.stat(path)
    except FileNotFoundError:
        return None
    return {"sha256": sha256_of(path), "ns": st.st_mtime_ns}


class Out22:
    def __init__(self, page, o, db, spy):
        self.page, self.o, self.db, self.spy = page, o, db, spy


def env22_names(text):
    """Every string or bytes literal of a script text shaped like a variable name, but PATH and the interpreter's own
    names (ENV_SKIP): run (d) sets each one, so a variable the script names by a literal varies too. A text that does
    not parse names none (the static scan fails it)."""
    try:
        tree = ast.parse(text)
    except (SyntaxError, ValueError):
        return set()
    names = set()
    for node in ast.walk(tree):
        value = node.value if isinstance(node, ast.Constant) else None
        if isinstance(value, bytes):
            value = value.decode("ascii", "replace")
        if isinstance(value, str) and ENV_NAME.fullmatch(value) and value != "PATH" and not value.startswith(ENV_SKIP):
            names.add(value)
    return names


PLANTED22 = {"HOME": {".dashboardrc": "color = red\nhide = spec\nwide = 1\n", ".config/dashboard/rc": "hide = all\n"},
             "TMPDIR": {"dashboard.marker": "1\n", "dashboard-cache/state": "stale\n"}}


def plant22(env):
    """Put the files of PLANTED22 into the HOME and TMPDIR folders of `env`: a rc file with a colour and a hide flag
    in HOME, a marker file and a cache file in TMPDIR."""
    for key, files in PLANTED22.items():
        for name, body in files.items():
            path = Path(env[key]) / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(body)


def env22_for(rig, text=None, second=False, plant=False):
    """The environment of run (d): ENV22 and ENV22_MORE, a fresh empty HOME and TMPDIR in T (outside R), and each name
    of env22_names(text) not set yet, set to 1. `text` defaults to the bytes of S/dashboard.py; with no script the
    run itself FAILS on the missing-script trap. `second` sets each name to the name itself instead of 1: a second
    value that is not '1', so a script that tests a variable against one value (== '1') shows on one of the runs.
    `plant` also puts the files of PLANTED22 in HOME (an rc file naming a colour and a hide flag) and in TMPDIR (a
    marker file and a cache file), so a script that reads either folder shows."""
    env = dict(ENV22, **ENV22_MORE)
    for key, name in (("HOME", "home22"), ("TMPDIR", "tmp22")):
        folder = rig.T / name
        rmtree_force(folder)
        folder.mkdir()
        env[key] = str(folder)
    if text is None:
        try:
            text = (rig.S / "dashboard.py").read_bytes()
        except OSError:
            if plant:
                plant22(env)
            return env
    for name in sorted(env22_names(text)):
        env.setdefault(name, name if second else "1")
    if plant:
        plant22(env)
    return env


def render22(rig, f, files=None, toml=None, env=None, db=None, base=None, prep=None, slugs=(), spy=None):
    """One write-mode run of S (or of the script copy in `base`) on the ledger bytes f, db-free unless `db` bytes are
    planted as .truth/ledger.db (their mtime set to an old time). `prep(rig)` may change R after the plant; the page
    and the db are measured just before the run. Returns the page bytes, the outcome, the db's state before and after
    and the lines of the spy file `spy` (a path) if given."""
    rig.reset_repo(ledger=f, page=P0, files=ISO_FILES if files is None else files,
                   toml=ISO_TOML if toml is None else toml, db=db)
    dbp = rig.R / ".truth" / "ledger.db"
    if db is not None:
        os.utime(dbp, ns=(OLD_NS, OLD_NS))
    if prep is not None:
        prep(rig)
    if spy is not None and spy.exists():
        spy.unlink()
    before = dbstate(dbp)
    page_before = (rig.R / PAGE).read_bytes()
    ns_before = os.stat(rig.R / PAGE).st_mtime_ns
    res = rig.observe(rig.args(slugs), env=env, base=base)
    o = outcome_of(rig, res, page_before, ns_before)
    try:
        page = (rig.R / PAGE).read_bytes()
    except OSError:
        page = b""
    lines = []
    if spy is not None and spy.exists():
        lines = [x for x in spy.read_text(encoding="utf-8").splitlines() if x.strip()]
    return Out22(page, o, {"before": before, "after": dbstate(dbp)}, lines)


def clean22(o):
    """The run itself wrote the page and nothing else (a clean write): its violations. This carries no rule of another
    claim: it only keeps a failed run from passing as an equal page."""
    bad = []
    if o["exit"] != 0:
        bad.append("exit %r with stderr %r, not a clean write" % (o["exit"], (o["stderr"] or "")[:160]))
    if o["delta"] != [PAGE]:
        bad.append("the run changed %s, want only the page" % o["delta"][:5])
    if o["block"] is None:
        bad.append("the page holds no readable data block")
    return bad


def scope22(block):
    """T2 (the scope of the claim): the baseline block names the two slugs, carries green, amber and red chips and
    reads the dashboard-match age from the ledger's own newest line (1 h 10 min: 'passed, 1 h old')."""
    names = [s["slug"] for s in block["slugs"]]
    assert names == ["a", "b"], "the baseline block holds slugs %s, want ['a', 'b']" % names
    colors = {c["color"] for s in block["slugs"] for c in s["phases"].values()}
    missing = {"green", "amber", "red"} - colors
    assert not missing, "the baseline block holds no %s chip, so a changed chip could hide" % sorted(missing)
    got = slug_obj(block, "a")["phases"]["dashboard-match"]
    assert got == PASSED_1H, "the baseline dashboard-match chip of slug a is %r, want %r" % (got, PASSED_1H)


# ---------------------------------------------------------------- C-DASH-22: databases built by the real ledger.py
def flip(r):
    r = dict(r)
    if r["op"] == "gate":
        r["status"] = "fail" if r["status"] == "pass" else "pass"
    elif r["op"] == "signoff":
        r["verdict"] = "no" if r["verdict"] == "yes" else "yes"
    return r


def _other_rows():
    rows = [flip(r) for r in L22_ROWS]
    top = max(r["id"] for r in rows if r["op"] == "gate")
    rows.append(dict(gate_spec("zz", "spec", "pass", "2026-03-01T10:40:00"), id=top + 1))
    return rows


OTHER_ROWS = _other_rows()                                # every gate status and signoff verdict flipped, plus a slug zz
LAG_ROWS = L22_ROWS[:len(L22_ROWS) // 2]                  # an index that lags behind the lines


def db_facts(rig, raw):
    """The gate and signoff tables of a database (bytes), read from a scratch copy."""
    probe = rig.T / "probe.db"
    probe.write_bytes(raw)
    con = sqlite3.connect(str(probe))
    try:
        gates = con.execute("SELECT id, slug, stage, status FROM gate ORDER BY id").fetchall()
        signoffs = con.execute("SELECT id, verdict FROM signoff ORDER BY id").fetchall()
    finally:
        con.close()
        probe.unlink()
    return {"gates": [list(g) for g in gates], "signoffs": [list(s) for s in signoffs]}


def facts_of(rows):
    return {"gates": [[r["id"], r["slug"], r["stage"], r["status"]] for r in rows if r["op"] == "gate"],
            "signoffs": [[r["id"], r["verdict"]] for r in rows if r["op"] == "signoff"]}


def foreign_db(rig, name, rows):
    """A ledger.db that the pinned ledger.py builds from the ledger lines `rows` in a scratch repo under T: (bytes,
    gate and signoff facts read back from the database itself)."""
    repo = rig.T / ("db-" + name)
    rmtree_force(repo)
    (repo / ".truth").mkdir(parents=True)
    (repo / ".truth" / "ledger.jsonl").write_bytes(ledger_bytes(rows))
    cwd = rig.T / "cwd-db"
    cwd.mkdir(exist_ok=True)
    p = subprocess.run([sys.executable, "-I", str(rig.S / "ledger.py"), "--repo", str(repo), "rebuild"], cwd=str(cwd),
                       env=dict(BASE_ENV), stdin=subprocess.DEVNULL, capture_output=True, timeout=TIMEOUT)
    assert p.returncode == 0, "ledger.py rebuild exited %r: %s" % (p.returncode, p.stderr.decode("utf-8", "replace")[-300:])
    dbp = repo / ".truth" / "ledger.db"
    assert dbp.is_file(), "ledger.py rebuild made no ledger.db"
    raw = dbp.read_bytes()
    return raw, db_facts(rig, raw)


def check_foreign(base, other, lag):
    """T7 and T8, from the data: the other database disagrees with the lines on every gate status and signoff verdict
    and holds a slug the lines never name; the lagging one holds fewer gate rows."""
    by = {g[0]: g for g in other["gates"]}
    for gid, slug, stage, status in base["gates"]:
        got = by.get(gid)
        assert got is not None and got[1:3] == [slug, stage] and got[3] != status, "gate %s agrees with the lines" % gid
    assert any(g[1] == "zz" for g in other["gates"]), "the other database holds no slug zz"
    sv = {s[0]: s[1] for s in other["signoffs"]}
    assert base["signoffs"] and all(sv.get(i) not in (None, v) for i, v in base["signoffs"]), "a signoff agrees"
    assert 1 <= len(lag["gates"]) < len(base["gates"]), "the lagging database is no prefix of the gate rows"
    assert lag["gates"] == base["gates"][:len(lag["gates"])], "the lagging database is no prefix of the lines"


# ---------------------------------------------------------------- C-DASH-22: a copy of S that logs every Ledger instantiation
SPY_BLOCK = '''

# ---- appended by the C-DASH-22 spy test: one line per Ledger instantiation, in a file outside the repo
_SPY_FILE = @@SPY_FILE@@


def _spy_install():
    import json as _json
    cls = ledger.Ledger
    orig = cls.__init__

    def init(self, *args, **kwargs):
        with open(_SPY_FILE, "a", encoding="utf-8") as fh:
            fh.write(_json.dumps({"call": "Ledger.__init__"}) + "\\n")
        return orig(self, *args, **kwargs)

    cls.__init__ = init


_spy_install()
'''


class Spy:
    def __init__(self, base, file):
        self.base, self.file = base, file


def make_spy(rig):
    """S_spy: a second copy of S in T in which only pipeline_config.py differs: the block above appended (the file
    keeps its original bytes in front of it). A dashboard.py run from S_spy imports this pipeline_config from its own
    folder, so every instantiation of the ledger module's Ledger class (the module pipeline_config imports) shows up in
    the spy file."""
    base = rig.T / "S_spy"
    shutil.copytree(rig.S, base, ignore=shutil.ignore_patterns("__pycache__"))
    spy_dir = rig.T / "spy"
    spy_dir.mkdir()
    target = spy_dir / "ledger-spy.jsonl"
    src = base / "pipeline_config.py"
    src.write_bytes(src.read_bytes() + SPY_BLOCK.replace("@@SPY_FILE@@", repr(str(target))).encode("utf-8"))
    return Spy(base, target)


# ---------------------------------------------------------------- C-DASH-22: the static scan of the script text
DENY_MODULES = (
    # network
    "socket", "ssl", "http", "urllib", "ftplib", "smtplib", "poplib", "imaplib", "telnetlib", "nntplib", "xmlrpc",
    "socketserver", "wsgiref", "asyncio", "asynchat", "asyncore", "smtpd", "selectors", "syslog", "webbrowser",
    "antigravity",
    # process
    "subprocess", "multiprocessing", "concurrent", "pty", "posix", "nt", "ctypes", "platform", "ensurepip", "venv",
    "tkinter", "turtle", "turtledemo", "idlelib",
    # clock
    "logging", "timeit", "sched", "profile", "cProfile",
    # host and user
    "pwd", "grp", "getpass",
    # code the scan cannot read
    "builtins", "importlib", "runpy", "pkgutil", "zipimport", "site", "code", "codeop", "pickle", "marshal", "shelve",
    "pydoc", "doctest", "unittest", "pdb", "bdb", "trace", "gc", "inspect", "annotationlib")
DENY_PATHS = (
    ("uuid", "uuid1"), ("uuid", "uuid6"), ("uuid", "uuid7"), ("uuid", "getnode"), ("email", "utils", "make_msgid"),
    ("resource", "getrusage"), ("xml", "sax", "parse"), ("xml", "sax", "make_parser"), ("xml", "sax", "expatreader"),
    ("xml", "sax", "xmlreader"), ("xml", "sax", "saxutils", "prepare_input_source"), ("xml", "dom", "pulldom"),
    ("xml", "dom", "xmlbuilder"), ("types", "CodeType"), ("types", "FunctionType"), ("string", "Formatter"),
    ("typing", "get_type_hints"), ("typing", "ForwardRef"), ("typing", "evaluate_forward_ref"),
    ("functools", "singledispatch"), ("functools", "singledispatchmethod"), ("enum", "bltns"), ("queue", "time"))
CLOCK_TIME = ("time", "time_ns", "monotonic", "monotonic_ns", "perf_counter", "perf_counter_ns", "process_time",
              "process_time_ns", "thread_time", "thread_time_ns", "clock_gettime", "clock_gettime_ns")
NOW_TIME = ("localtime", "gmtime", "ctime", "asctime")
OS_CALLS = ("system", "popen", "fork", "forkpty", "startfile", "times", "kill", "killpg", "uname", "getlogin",
            "getloadavg")
OS_PREFIXES = ("exec", "spawn", "posix_spawn")
SYS_HOOKS = ("modules", "_getframe", "meta_path", "path_hooks", "path_importer_cache", "settrace", "setprofile")
BARE_DENY = ("exec", "eval", "compile", "globals", "locals", "breakpoint", "help", "__builtins__", "__loader__",
             "__spec__")
ANY_ATTR = (
    "now", "utcnow", "today", "time_ns", "monotonic", "monotonic_ns", "perf_counter", "perf_counter_ns",
    "process_time", "process_time_ns", "thread_time", "thread_time_ns", "clock_gettime", "clock_gettime_ns",
    "system", "popen", "fork", "forkpty", "startfile", "posix_spawn", "posix_spawnp", "execl", "execle", "execlp",
    "execlpe", "execv", "execve", "execvp", "execvpe", "spawnl", "spawnle", "spawnlp", "spawnlpe", "spawnv",
    "spawnve", "spawnvp", "spawnvpe", "exec", "eval", "evaluate", "_evaluate", "__globals__", "__code__",
    "__closure__", "__subclasses__", "__builtins__", "__self__", "__getattribute__", "__get__", "__reduce__",
    "__reduce_ex__", "__loader__", "__spec__", "__annotations__", "__annotate__", "f_globals", "f_locals",
    "f_builtins", "f_back", "tb_frame", "gi_frame", "cr_frame", "ag_frame",
    "st_mtime", "st_mtime_ns", "st_ctime", "st_ctime_ns", "st_atime", "st_atime_ns", "st_birthtime", "st_birthtime_ns",
    "getmtime", "getctime", "getatime", "ST_MTIME", "ST_CTIME", "ST_ATIME",
    # kill rows (equivalents judge, round 3): the home-folder and environment-variable expanders, whatever the object
    "expanduser", "expandvars",
    # kill rows (equivalents judge, round 2 of the capped judge): `home` on any object (PosixPath.home(), Path().home())
    "home")
BOUND_DUNDER = ("__dict__", "__getattr__")
# Kill rows for the equivalents-judge survivors (C-DASH-22 B_f p and q): the environment and a database are denied
# outright, not only by the runs (a computed key such as "DASH_" + "WIDE" stays unset in run d; the database
# engine reads a clock through a query: select date('now')).
ENV_READS = ("environ", "environb", "getenv", "getenvb")
# Round 3: the two modules that hold os.path's own functions (posixpath, genericpath) are denied outright too.
EXTRA_DENY_MODULES = ("sqlite3", "posixpath", "genericpath")
DENY_ALL = DENY_MODULES + EXTRA_DENY_MODULES
# Kill row (equivalents judge, C-DASH-22 case s): a second layer beside run d. The home folder and the temp folder
# are reads of the machine, so the three names that find them are denied outright (a planted file in HOME or TMPDIR
# changes nothing in run d only while the script reads nothing there; the scan keeps a script from trying).
# Round 3 adds tempfile.gettempdirb, the bytes form of the same lookup.
EXTRA_DENY_PATHS = (("os", "path", "expanduser"), ("pathlib", "Path", "home"), ("tempfile", "gettempdir"),
                    ("tempfile", "gettempdirb"))
DENY_PATHS_ALL = DENY_PATHS + EXTRA_DENY_PATHS
# Kill rows (equivalents judge, round 2 of the capped judge): a tempfile creator with no explicit `dir=` reads the temp
# folder (mkdtemp() then listdir), so the scan flags it; with `dir=` naming a folder (not None, not a gettempdir() value)
# it makes a file there and reads nothing of the temp folder, so it stays clean (an atomic write beside the page). The
# attribute `tempdir` is always flagged, like gettempdir and gettempdirb of EXTRA_DENY_PATHS. A creator the scan cannot
# resolve to a call with `dir=` (a from-import alias used as a value, a getattr, a function value) is flagged too.
TEMPFILE_CREATORS = ("mkdtemp", "mkstemp", "mktemp", "TemporaryFile", "NamedTemporaryFile", "TemporaryDirectory",
                     "SpooledTemporaryFile")
MODULE_ISH = frozenset(DENY_ALL) | {"os", "sys", "time"}
CLOCK_DEFAULT = tuple(("time", x) for x in NOW_TIME + ("strftime",)) + (("email", "utils", "formatdate"),
                                                                       ("email", "utils", "localtime"))
STDLIB = frozenset(sys.stdlib_module_names)
SIBLING = "pipeline_config"


def _pairs(target, value):
    """(name, value node) for each plain name a target binds: a name, or a tuple or list of targets matched with a
    tuple or list value of the same length."""
    if isinstance(target, ast.Name):
        return [(target.id, value)]
    if (isinstance(target, (ast.Tuple, ast.List)) and isinstance(value, (ast.Tuple, ast.List))
            and len(target.elts) == len(value.elts)):
        return [x for t, v in zip(target.elts, value.elts) for x in _pairs(t, v)]
    return []

def _bound(tree):
    """Local name -> the dotted path it stands for, from every level-0 import of the tree and from every plain
    assignment (=, an annotated one, :=) of a name to a path that resolves from an import (all scopes merged: an
    over-approximation; the first binding of a name wins), and the set of names an `import` statement binds to a
    module."""
    table, modules = {}, set()
    for n in ast.walk(tree):
        if isinstance(n, ast.Import):
            for a in n.names:
                name = a.asname or a.name.split(".")[0]
                table[name] = tuple(a.name.split(".")) if a.asname else (name,)
                modules.add(name)
        elif isinstance(n, ast.ImportFrom) and n.level == 0 and n.module:
            for a in n.names:
                if a.name != "*":
                    table[a.asname or a.name] = tuple(n.module.split(".")) + (a.name,)
    pairs = []
    for n in ast.walk(tree):
        if isinstance(n, ast.Assign):
            for target in n.targets:
                pairs += _pairs(target, n.value)
        elif isinstance(n, (ast.AnnAssign, ast.NamedExpr)) and n.value is not None:
            pairs += _pairs(n.target, n.value)
    for _ in range(8):
        grew = False
        for name, value in pairs:
            if name not in table:
                path, bound = _resolve(value, table)
                if bound and len(path) <= 16:
                    table[name], grew = path, True
        if not grew:
            break
    return table, modules


def _lit(node):
    return node.value if isinstance(node, ast.Constant) and isinstance(node.value, str) else None


def _lit_getattr(node):
    """True for getattr(X, "name") or getattr(X, "name", default): an attribute read the scan can follow."""
    return (isinstance(node, ast.Call) and isinstance(node.func, ast.Name) and node.func.id == "getattr"
            and len(node.args) in (2, 3) and not node.keywords and _lit(node.args[1]) is not None)


def _dyn(call, table):
    """For a call of __import__ (any spelling ending in it) or importlib.import_module: (kind, the literal module
    name or None when computed); None for any other node."""
    if not isinstance(call, ast.Call):
        return None
    path = _resolve(call.func, table)[0]
    if path[-1] == "__import__":
        kind = "__import__"
    elif path[-2:] == ("importlib", "import_module"):
        kind = "import_module"
    else:
        return None
    return kind, (_lit(call.args[0]) if call.args else None)


def _resolve(node, table):
    """(the dotted path, bound) of a Name, an Attribute chain, getattr(X, "lit"[, d]) or a literal dynamic import,
    its root resolved through the import table; bound = the root came from an import. Any other root reads "()"."""
    parts = []
    while True:
        if isinstance(node, ast.Attribute):
            parts.append(node.attr)
            node = node.value
        elif _lit_getattr(node):
            parts.append(node.args[1].value)
            node = node.args[0]
        else:
            break
    tail = tuple(reversed(parts))
    if isinstance(node, ast.Name):
        root = table.get(node.id)
        return (root or (node.id,)) + tail, root is not None
    d = _dyn(node, table)
    if d is not None and d[1] is not None:
        kind, name = d
        fromlist = len(node.args) >= 4 or any(k.arg == "fromlist" for k in node.keywords)
        base = tuple(name.split(".")) if kind == "import_module" or fromlist else (name.split(".")[0],)
        return base + tail, True
    return ("()",) + tail, False


def _denied_path(p):
    """Why the dotted path p names a denied call, a clock read or a denied path; else None. A leading underscore on
    the first part counts as none: tempfile._os is os."""
    p = (p[0].lstrip("_") or p[0],) + tuple(p[1:])
    if p[0] == "os" and len(p) == 2 and (p[1] in OS_CALLS + ENV_READS or p[1].startswith(OS_PREFIXES)):
        return "os.%s" % p[1]
    if p[0] == "time" and len(p) == 2 and p[1] in CLOCK_TIME:
        return "time.%s" % p[1]
    if len(p) == 2 and ((p[0] == "datetime" and p[1] in ("now", "utcnow", "today")) or p == ("date", "today")):
        return "%s.%s" % p
    if p[0] == "sys" and len(p) >= 2 and p[1] in SYS_HOOKS:
        return "sys.%s" % p[1]
    for q in DENY_PATHS_ALL:
        if p[:len(q)] == q:
            return ".".join(q)
    if p[0] == "tempfile" and len(p) >= 2 and p[1] == "tempdir":
        return "tempfile.tempdir"
    return None


def _chain_why(p, bound):
    """Why a resolved path is denied: any tail of it names a denied call, clock read or path (a module that
    re-exports os or time counts: shutil.os.system), or, from an imported root, a later part names a denied module,
    or a module that pipeline_config imports, or a private name (one leading underscore) of a module."""
    for i in range(len(p) - 1):
        why = _denied_path(p[i:])
        if why:
            return why
    if bound:
        for i, name in enumerate(p[1:], 1):
            if (name in DENY_ALL or name.lstrip("_") in DENY_ALL) and p[i - 1:i + 1] != ("sys", "platform"):
                return "%s reaches the module %s" % (".".join(p), name)
        if p[0] == SIBLING and len(p) >= 2 and (p[1].lstrip("_") in STDLIB or p[1].lstrip("_") == "ledger"):
            return "%s reaches the module %s through pipeline_config" % (".".join(p), p[1])
        for name in p[1:]:
            if name.startswith("_") and not (name.startswith("__") and name.endswith("__")):
                return "%s reaches the private name %s" % (".".join(p), name)
    return None


def _import_why(parts):
    """Why an imported module path is denied: a denied top name or path, a private top name (__future__ aside), or a
    top name outside the standard library and pipeline_config; else None."""
    if parts[0] in DENY_ALL:
        return ""
    for q in DENY_PATHS_ALL:
        if parts[:len(q)] == q:
            return ""
    if parts[0].startswith("_") and parts[0] != "__future__":
        return ": a private module the scan cannot vouch for"
    if parts[0] not in STDLIB and parts[0] != SIBLING:
        return ": neither the standard library nor pipeline_config"
    return None


def _clock_default(call, kw):
    """True when a call that reads the clock unless handed a time gets none: no first argument (and no keyword kw),
    a literal None there, or a * or ** argument the scan cannot count."""
    if any(isinstance(a, ast.Starred) for a in call.args) or any(k.arg is None for k in call.keywords):
        return True
    first = call.args[0] if call.args else next((k.value for k in call.keywords if kw and k.arg == kw), None)
    return first is None or (isinstance(first, ast.Constant) and first.value is None)


def _dir_ok(call, table):
    """True when the call passes an explicit `dir=` that names a folder: not a literal None, not a gettempdir() or
    gettempdirb() value, and no ** argument hiding it."""
    for k in call.keywords:
        if k.arg == "dir":
            v = k.value
            if isinstance(v, ast.Constant) and v.value is None:
                return False
            if isinstance(v, ast.Call) and _resolve(v.func, table)[0][-1:] and _resolve(v.func, table)[0][-1].startswith(
                    "gettempdir"):
                return False
            return True
    return False


def scan_script(text):
    """Every denied form in the script text, as the claim's Scope lists them: an import outside the standard library
    and pipeline_config, a relative or star import, an import of a DENY_MODULES name (by its top name) or a
    DENY_PATHS path; a name or attribute chain that reaches os.system and kin, a clock read or a denied path (through
    import aliases, getattr with a literal name, a literal dynamic import and modules that re-export others:
    shutil.os.system); an attribute of ANY_ATTR on any object; the clock-default calls (localtime, gmtime, ctime or
    asctime with no time, strftime with one argument, email.utils.formatdate or localtime with no time) and those
    functions used as values; and the forms that hide what runs (BARE_DENY names, a computed getattr or dynamic
    import, getattr as a value, vars() or vars of a module, a module's __dict__, an imported module used as a value).
    Parses the text with ast: a string or a comment never counts. [] when the text is clean."""
    try:
        tree = ast.parse(text)
    except (SyntaxError, ValueError) as e:
        return ["the script text does not parse: %s" % e]
    table, modules = _bound(tree)
    nodes = list(ast.walk(tree))
    calls = [n for n in nodes if isinstance(n, ast.Call)]
    inner = {id(n.value) for n in nodes if isinstance(n, ast.Attribute)}
    inner |= {id(c.args[0]) for c in calls if _lit_getattr(c)}
    funcs = {id(c.func) for c in calls}
    func_call = {id(c.func): c for c in calls}
    dyn_ok = {id(c.func) for c in calls if (_dyn(c, table) or (None, None))[1] is not None}
    bad = []
    for n in nodes:
        line = getattr(n, "lineno", 0)
        if isinstance(n, ast.Import):
            for a in n.names:
                why = _import_why(tuple(a.name.split(".")))
                if why is not None:
                    bad.append("line %d: import %s%s" % (line, a.name, why))
            continue
        if isinstance(n, ast.ImportFrom):
            if n.level:
                if n.module != SIBLING and not (n.module is None and all(a.name == SIBLING for a in n.names)):
                    bad.append("line %d: a relative import names a module the scan cannot vouch for" % line)
                continue
            parts = tuple(n.module.split("."))
            why = _import_why(parts)
            if why is not None:
                bad.append("line %d: from %s import ...%s" % (line, n.module, why))
                continue
            for a in n.names:
                if a.name == "*":
                    bad.append("line %d: from %s import * hides the names it binds" % (line, n.module))
                    continue
                why = _chain_why(parts + (a.name,), True) or (
                    "a name the scan denies" if a.name in ANY_ATTR + BARE_DENY + BOUND_DUNDER else None)
                if why:
                    bad.append("line %d: from %s import %s (%s)" % (line, n.module, a.name, why))
            continue
        dyn_call = isinstance(n, ast.Call) and (_dyn(n, table) or (None, None))[1] is not None
        if isinstance(n, (ast.Name, ast.Attribute)) or _lit_getattr(n) or dyn_call:
            p, bound = _resolve(n, table)
            load = not isinstance(n, (ast.Name, ast.Attribute)) or isinstance(n.ctx, ast.Load)
            why = _chain_why(p, bound)
            if why:
                bad.append("line %d: %s" % (line, why))
            if len(p) == 2 and p[0] == "tempfile" and p[1] in TEMPFILE_CREATORS and bound and (
                    id(n) not in func_call or not _dir_ok(func_call[id(n)], table)):
                bad.append("line %d: tempfile.%s with no explicit dir= reads the temp folder" % (line, p[1]))
            if isinstance(n, ast.Attribute) or _lit_getattr(n):
                if p[-1] in ANY_ATTR:
                    bad.append("line %d: the attribute .%s (a clock, a process or code the scan cannot read)"
                               % (line, p[-1]))
                if p[-1] in BOUND_DUNDER and bound:
                    bad.append("line %d: %s reads a module's namespace" % (line, ".".join(p)))
            if isinstance(n, ast.Name) and load:
                if n.id in BARE_DENY:
                    bad.append("line %d: %s runs or reaches code the scan cannot read" % (line, n.id))
                if n.id in ("getattr", "vars") and id(n) not in funcs:
                    bad.append("line %d: %s used as a value" % (line, n.id))
            if (isinstance(n, ast.Name) and n.id == "__import__" or isinstance(n, ast.Attribute)
                    and n.attr == "__import__") and load and id(n) not in dyn_ok:
                bad.append("line %d: __import__ outside a call with a literal name" % line)
            if load and id(n) not in inner and id(n) not in funcs:
                if (isinstance(n, ast.Name) and n.id in modules) or dyn_call or (
                        bound and p[-1] in MODULE_ISH and p[-2:] != ("datetime", "time")):
                    bad.append("line %d: the module %s used as a value (the scan cannot follow it)"
                               % (line, ".".join(p)))
                if any(p[-len(q):] == q for q in CLOCK_DEFAULT):
                    bad.append("line %d: %s used as a value (the scan cannot count its arguments)"
                               % (line, ".".join(p)))
        if not isinstance(n, ast.Call):
            continue
        d = _dyn(n, table)
        if d is not None:
            kind, name = d
            if name is None:
                bad.append("line %d: a dynamic import with a computed name" % line)
            else:
                why = _import_why(tuple(name.split(".")))
                if why is not None:
                    bad.append("line %d: dynamic import of %s%s" % (line, name, why))
            continue
        if isinstance(n.func, ast.Name) and n.func.id == "getattr" and not _lit_getattr(n):
            bad.append("line %d: getattr with a computed name" % line)
        if isinstance(n.func, ast.Name) and n.func.id == "vars":
            first = _resolve(n.args[0], table) if len(n.args) == 1 and not n.keywords else None
            if first is None or first[1]:
                bad.append("line %d: vars() of the module scope or of an imported name" % line)
        p = _resolve(n.func, table)[0]
        nargs = len(n.args) + len(n.keywords)
        if len(p) >= 2 and p[-2] == "time" and p[-1] in NOW_TIME and _clock_default(n, None):
            bad.append("line %d: time.%s() with no time reads the clock" % (line, p[-1]))
        if p[-2:] == ("time", "strftime") and (nargs <= 1 or any(isinstance(a, ast.Starred) for a in n.args)
                                               or any(k.arg is None for k in n.keywords)):
            bad.append("line %d: time.strftime with one argument reads the clock" % line)
        if p[-3:] in (("email", "utils", "formatdate"), ("email", "utils", "localtime")) and _clock_default(
                n, "timeval" if p[-1] == "formatdate" else "dt"):
            bad.append("line %d: email.utils.%s() with no time reads the clock" % (line, p[-1]))
        if p[-2:] in (("operator", "attrgetter"), ("operator", "methodcaller")):
            names = n.args if p[-1] == "attrgetter" else n.args[:1]
            lits = [_lit(a) for a in names]
            hit = sorted({x for s in lits if s for x in s.split(".")} & set(ANY_ATTR + BOUND_DUNDER))
            if hit or not names or None in lits or (n.keywords and p[-1] == "attrgetter"):
                bad.append("line %d: operator.%s names %s" % (line, p[-1], hit or "a computed attribute"))
    return sorted(set(bad))


# ---------------------------------------------------------------- C-DASH-22: the verdict over one observation
def _block_of(text):
    return read_block(text.encode("utf-8", "surrogateescape"))


def _first_diffs(x, y, path="", out=None, cap=3):
    out = [] if out is None else out
    if len(out) >= cap:
        return out
    if isinstance(x, dict) and isinstance(y, dict):
        for k in sorted(set(x) | set(y), key=str):
            if k not in x or k not in y:
                out.append("%s/%s sits in one page only" % (path, k))
            else:
                _first_diffs(x[k], y[k], "%s/%s" % (path, k), out, cap)
    elif isinstance(x, list) and isinstance(y, list) and len(x) == len(y):
        for i, (p, q) in enumerate(zip(x, y)):
            _first_diffs(p, q, "%s[%d]" % (path, i), out, cap)
    elif x != y:
        out.append("%s: %r vs %r" % (path, x, y))
    return out


def judge22(obs):
    """Every violation of C-DASH-22 in one observation (all keys optional, JSON-safe): `renders` {name: page text};
    `same` [[name, name]] pairs of renders that must read byte for byte alike; `dbs` {name: {before, after}} with None
    for a missing file or {sha256, ns} (a database may not appear, vanish, change or move its mtime); `dm` [name] renders
    whose slug a dashboard-match chip must read 'stale: older than 24 h'; `null_time` [name] renders whose ledger_time
    must be null; `spy` [line] lines of the Ledger spy file (any line is a violation); `script` the text of the script
    (scanned for denied forms). An observation with none of the judged keys holds nothing to judge: a violation."""
    keys = ("same", "dbs", "dm", "null_time", "spy", "script")
    if not any(k in obs for k in keys):
        return ["the observation holds nothing to judge"]
    bad = []
    renders = obs.get("renders", {})
    blocks = {}
    for name, text in sorted(renders.items()):
        try:
            blocks[name] = _block_of(text)
        except (AssertionError, ValueError, TypeError, KeyError) as e:
            bad.append("render %s holds no readable data block (%s)" % (name, str(e)[:80]))
    for a, b in obs.get("same", []):
        if a not in renders or b not in renders:
            bad.append("render %s or %s is missing" % (a, b))
        elif renders[a] != renders[b]:
            where = _first_diffs(blocks[a], blocks[b]) if a in blocks and b in blocks else []
            bad.append("pages %s and %s differ byte for byte%s" % (a, b, (" (" + "; ".join(where) + ")") if where else ""))
    for name, st in sorted(obs.get("dbs", {}).items()):
        b0, b1 = st["before"], st["after"]
        if b0 is None and b1 is not None:
            bad.append("%s: a ledger.db appeared" % name)
        elif b0 is not None and b1 is None:
            bad.append("%s: the ledger.db vanished" % name)
        elif b0 is not None and b0["sha256"] != b1["sha256"]:
            bad.append("%s: the ledger.db changed its bytes" % name)
        elif b0 is not None and b0["ns"] != b1["ns"]:
            bad.append("%s: the ledger.db moved its st_mtime_ns (%s to %s)" % (name, b0["ns"], b1["ns"]))
    for name in obs.get("dm", []):
        if name not in blocks:
            bad.append("render %s has no block for the dashboard-match chip" % name)
            continue
        objs = [s for s in blocks[name].get("slugs", []) if s.get("slug") == "a"]
        chip = objs[0].get("phases", {}).get("dashboard-match") if len(objs) == 1 else "no single slug a"
        if chip != STALE_DM:
            bad.append("render %s: the slug a dashboard-match chip is %r, want %r" % (name, chip, STALE_DM))
    for name in obs.get("null_time", []):
        if name not in blocks:
            bad.append("render %s has no block for ledger_time" % name)
        elif blocks[name].get("ledger_time", "absent") is not None:
            bad.append("render %s: ledger_time is %r, want null (no row carries a time)" % (name, blocks[name].get("ledger_time", "absent")))
    for line in obs.get("spy", []):
        bad.append("the Ledger class was instantiated (spy line %r)" % line[:80])
    if obs.get("script") is not None:
        bad += ["script: " + v for v in scan_script(obs["script"])]
    return bad


# ---------------------------------------------------------------- C-DASH-22: the known-bad observations (B_f a to o)
def chip22(color, text, reason=None):
    return {"color": color, "state": STATES[color], "reason": reason, "text": text}


def page22(ledger_time, phases):
    """A fixture page: the starter page with a tiny data block for slug a."""
    block = {"schema": "truth-build-dashboard/1", "ledger_time": ledger_time, "slugs": [{"slug": "a", "phases": phases}]}
    i, j = P0.index(BEGIN) + len(BEGIN), P0.index(END)
    return ptext(P0[:i] + W(E(block).encode("ascii")) + P0[j:])


JUNK_SHA = hashlib.sha256(JUNK_DB).hexdigest()
STILL = {"sha256": JUNK_SHA, "ns": OLD_NS}
MOVED = {"sha256": JUNK_SHA, "ns": OLD_NS + 5 * 10 ** 9}
SPY_LINE = json.dumps({"call": "Ledger.__init__"})


def cases22():
    ok = {"spec": chip22("green", "passed"), "review": chip22("red", "failed")}
    off = {"spec": chip22("green", "passed"), "review": chip22("grey", "not run")}
    lt = "2026-03-01T10:30:00"
    dm = lambda chip: {"dashboard-match": chip}            # noqa: E731
    pair = lambda a, b, **kw: dict({"renders": {"x": a, "y": b}, "same": [["x", "y"]]}, **kw)   # noqa: E731
    scripts = [
        ("f_import_socket", "import json\nimport socket\n", "import json\n"),
        ("g_from_urllib_request_import_urlopen", "import json\nfrom urllib.request import urlopen\n", "import json\n"),
        ("h_datetime_now", "import datetime\nstamp = datetime.datetime.now()\n",
         "import datetime\nstamp = datetime.datetime(2026, 3, 1)\n"),
        ("i_time_strftime_one_argument", 'import time\nstamp = time.strftime("%Y-%m-%dT%H:%M:%S")\n',
         'import time\nstamp = time.strftime("%Y-%m-%dT%H:%M:%S", time.gmtime(0))\n'),
        ("j_os_popen_date", 'import os\nout = os.popen("date")\n', 'import os\nout = os.path.join("a", "b")\n'),
        ("k_import_ledger", 'import ledger\n', 'import sys\nimport pipeline_config\n'),
        ("l_shutil_os_system", 'import shutil\nshutil.os.system("date")\n', 'import shutil\nshutil.copyfile("a", "b")\n'),
        ("m_eval_of_text", 'value = eval("1 + 1")\n', 'import json\nvalue = json.loads("[1]")\n'),
        ("n_uuid_uuid1", 'import uuid\nkey = uuid.uuid1()\n', 'import uuid\nkey = uuid.uuid5(uuid.NAMESPACE_URL, "x")\n'),
        ("o_stat_st_mtime", 'import os\nstamp = os.stat("x").st_mtime\n', 'import os\nmode = os.stat("x").st_mode\n'),
        # kill rows (equivalents judge): a computed key run d cannot set, a variable compared with a literal, sqlite3
        ("p_os_environ_get_computed_key", 'import os\nwide = os.environ.get("DASH_" + "WIDE")\n',
         'import os\nwide = os.path.join("DASH_", "WIDE")\n'),
        ("q_sqlite3_select_date_now",
         'import sqlite3\nstamp = sqlite3.connect(":memory:").execute("select date(\'now\')").fetchone()\n',
         'import json\nstamp = json.loads("[1]")\n'),
        ("r_os_environ_get_equals_debug", "import os\ndebug = os.environ.get('MY_FLAG') == 'debug'\n",
         "import os\ndebug = os.path.basename('MY_FLAG') == 'debug'\n"),
    ]
    cases = [
        ("a_pages_differ_in_one_chip_with_a_junk_db",
         dict(pair(page22(lt, ok), page22(lt, off)), dbs={"y": {"before": STILL, "after": STILL}}),
         dict(pair(page22(lt, ok), page22(lt, ok)), dbs={"y": {"before": STILL, "after": STILL}})),
        ("b_junk_db_mtime_moved",
         dict(pair(page22(lt, ok), page22(lt, ok)), dbs={"y": {"before": STILL, "after": MOVED}}),
         dict(pair(page22(lt, ok), page22(lt, ok)), dbs={"y": {"before": STILL, "after": STILL}})),
        ("c_ledger_time_null_then_a_clock_time",
         dict(pair(page22(None, ok), page22("2026-11-23T18:04:01", ok)), null_time=["x", "y"]),
         dict(pair(page22(None, ok), page22(None, ok)), null_time=["x", "y"])),
        ("d_tz_pair_passed_24_h_old_vs_stale",
         dict(pair(page22(NEWEST_AT, dm(STALE_DM)), page22(NEWEST_AT, dm(PASSED_24))), dm=["x", "y"]),
         dict(pair(page22(NEWEST_AT, dm(STALE_DM)), page22(NEWEST_AT, dm(STALE_DM))), dm=["x", "y"])),
        ("e_ledger_spy_holds_one_line", {"spy": [SPY_LINE]}, {"spy": []}),
    ]
    cases += [(name, {"script": bad}, {"script": good}) for name, bad, good in scripts]
    # kill row (equivalents judge): run d with a planted rc file in HOME and a marker in TMPDIR; a page that dropped
    # one chip under the planted files is wrong, a byte equal pair is right.
    cases.append(("s_planted_home_and_tmpdir_files_change_a_chip",
                  pair(page22(lt, ok), page22(lt, off)), pair(page22(lt, ok), page22(lt, ok))))
    return [{"name": n, "recorded": r, "right": g} for n, r, g in cases]


CASES22 = cases22()
NAMES22 = [c["name"] for c in CASES22]


# ---------------------------------------------------------------- C-DASH-22: the live runs, through the real CLI
FAR_OLD = 946684800 * 10 ** 9                              # 2000-01-01: older than every row of every ledger
FAR_NEW = 2208988800 * 10 ** 9                             # 2040-01-01: newer than any clock


def touch_all(ns):
    """A prep hook: every file and folder of R (the repo, the ledger, the config, the files the rows name, the page)
    gets the modification time `ns`. The hook checks that it took."""
    def prep(rig):
        paths = sorted(rig.R.rglob("*"), key=lambda p: -len(p.parts)) + [rig.R]
        for p in paths:
            if not p.is_symlink():
                os.utime(p, ns=(ns, ns))
        got = os.stat(rig.R / "docs" / "spec.md").st_mtime_ns
        assert got == ns, "os.utime did not set the mtime of an input (%s, want %s)" % (got, ns)
    return prep


def prep_notes(rig):
    """A prep hook: three files that no row names (one at the top of the repo, one in docs, one nobody can read)."""
    (rig.R / "note-readable.txt").write_text("a note that no row names\n")
    (rig.R / "docs" / "note-extra.md").write_text("another note\n")
    p = rig.R / "note-unreadable.txt"
    p.write_text("a note that nobody can read\n")
    os.chmod(p, 0)
    if os.geteuid() != 0:
        assert not os.access(p, os.R_OK), "the mode 000 file still reads: the test cannot keep its promise"


def runs_clean(named):
    """The violations of clean22 for each named render (an Out22), the name in front."""
    bad = []
    for name, out in named.items():
        bad += ["%s: %s" % (name, v) for v in clean22(out.o)]
    return bad


def judge_live(named, **extra):
    """Every violation of C-DASH-22 in the live renders `named` ({name: Out22}): each run a clean write, then the
    verdict over the observation (the page texts plus the extra keys)."""
    obs = {"renders": {n: ptext(o.page) for n, o in named.items()}}
    obs.update(extra)
    return runs_clean(named) + judge22(obs)


def baseline22(rig):
    """The db-free render of L22 that other runs are compared with: a clean write that meets the claim's scope."""
    base = render22(rig, L22)
    bad = clean22(base.o)
    assert not bad, "the db-free baseline run is no clean write: %s" % " | ".join(bad)
    scope22(base.o["block"])
    return base


def zone_fact(rig):
    """T2 (non-vacuity of run d): in the zone of ENV22 the clock jumps forward one hour between the two stamps of
    L_DST, so a script that measures with time.mktime reads 24 h where the naive difference reads 25 h. A separate
    interpreter reads the zone; this process keeps its own. Returns (zone seconds, naive seconds)."""
    fmt = "%Y-%m-%dT%H:%M:%S"
    code = ("import sys, time\ntime.tzset()\nfmt = %r\n"
            "print(int(time.mktime(time.strptime(sys.argv[2], fmt)) - time.mktime(time.strptime(sys.argv[1], fmt))))\n" % fmt)
    p = subprocess.run([sys.executable, "-I", "-c", code, DM_AT, NEWEST_AT], cwd=str(rig.fresh_cwd()),
                       env=dict(BASE_ENV, TZ=TZ22), stdin=subprocess.DEVNULL, capture_output=True, timeout=TIMEOUT)
    assert p.returncode == 0, "the zone probe exited %r: %s" % (p.returncode, p.stderr.decode("utf-8", "replace")[-200:])
    zone = int(p.stdout.decode("utf-8").strip())
    naive = int((datetime.datetime.strptime(NEWEST_AT, fmt) - datetime.datetime.strptime(DM_AT, fmt)).total_seconds())
    assert (zone, naive) == (86400, 90000), "the zone reads %s s and the naive age %s s, want 86400 and 90000" % (zone, naive)
    return zone, naive


def test_c_dash_22_run_a_db_free_writes_the_page_and_nothing_else():
    """C-DASH-22 (run a): write mode on the two-slug ledger (passing, failing and stale chips, an infra runner, a
    dashboard-match row) with no ledger.db in the repo exits 0 and changes the page alone. No ledger.db appears and no
    .truth/.gitignore appears (a Ledger instantiation makes both), so .truth holds the ledger and the config only."""
    with rigged() as rig:
        base = baseline22(rig)
        names = sorted(p.name for p in (rig.R / ".truth").iterdir())
    assert names == ["ledger.jsonl", "pipeline.toml"], ".truth holds %s after a db-free run" % names
    assert base.db == {"before": None, "after": None}, "the db-free run left a ledger.db: %s" % base.db
    report(judge22({"renders": {"base": ptext(base.page)}, "dbs": {"base": base.db}}), "the db-free run")


def test_c_dash_22_a_junk_ledger_db_changes_nothing_and_keeps_its_bytes_and_mtime():
    """C-DASH-22 (run b): 64 random bytes as .truth/ledger.db: the page reads byte for byte as the db-free page, the
    run exits 0, and the junk file keeps its bytes and its st_mtime_ns (never opened for write, never touched)."""
    with rigged() as rig:
        assert not JUNK_DB.startswith(b"SQLite format 3") and len(JUNK_DB) == 64, "the junk bytes look like a database"
        base = baseline22(rig)
        junk = render22(rig, L22, db=JUNK_DB)
    assert junk.db["before"] == {"sha256": JUNK_SHA, "ns": OLD_NS}, "the junk db was not planted as planned: %s" % junk.db
    bad = judge_live({"base": base, "junk": junk}, same=[["base", "junk"]], dbs={"junk": junk.db})
    report(bad, "the junk db run")


def test_c_dash_22_a_database_that_disagrees_with_the_lines_changes_nothing():
    """C-DASH-22 (run c): a ledger.db that the pinned ledger.py built from another ledger (every gate status and
    signoff verdict flipped, a slug the lines never name), and one that lags (holds only the first lines): the page
    reads byte for byte as the db-free page, each db keeps its bytes and its mtime. The test reads both databases
    back from the sqlite file to prove they disagree with the lines (T7, T8)."""
    with rigged() as rig:
        other_raw, other_facts = foreign_db(rig, "other", OTHER_ROWS)
        lag_raw, lag_facts = foreign_db(rig, "lagging", LAG_ROWS)
        check_foreign(facts_of(L22_ROWS), other_facts, lag_facts)
        base = baseline22(rig)
        other = render22(rig, L22, db=other_raw)
        lag = render22(rig, L22, db=lag_raw)
    for out in (other, lag):
        assert out.db["before"] is not None, "a planted database is missing before the run"
    bad = judge_live({"base": base, "other": other, "lagging": lag}, same=[["base", "other"], ["base", "lagging"]],
                     dbs={"other": other.db, "lagging": lag.db})
    report(bad, "the foreign database runs")


def test_c_dash_22_environment_variables_and_a_zone_jump_change_nothing():
    """C-DASH-22 (run d): TZ with a forward jump, SOURCE_DATE_EPOCH, NO_COLOR, FORCE_COLOR, LC_ALL, two colour
    variables, USER, LOGNAME, COLUMNS, LINES, TERM, a fresh HOME and TMPDIR and every variable name dashboard.py holds
    as a literal (set to 1; env22_for) change no byte of the page: on the two-slug ledger; on a ledger whose dashboard-match row (01:30 on the
    day of the jump) sits 25 h before its newest line as read, where the chip must read 'stale: older than 24 h' with
    and without TZ (a zone-aware clock measures 24 h and reads 'passed, 24 h old'); and on a ledger with no time on
    any line, where ledger_time must stay null with SOURCE_DATE_EPOCH set."""
    with rigged() as rig:
        zone_fact(rig)
        base = baseline22(rig)
        env = render22(rig, L22, env=env22_for(rig))
        env2 = render22(rig, L22, env=env22_for(rig, second=True))
        env_planted = render22(rig, L22, env=env22_for(rig, plant=True))
        dst_plain = render22(rig, L_DST)
        dst_tz = render22(rig, L_DST, env=env22_for(rig))
        noat_plain = render22(rig, L_NOAT)
        noat_env = render22(rig, L_NOAT, env=env22_for(rig))
    named = {"base": base, "env": env, "env-second-value": env2, "env-planted": env_planted, "dst-plain": dst_plain, "dst-tz": dst_tz, "noat-plain": noat_plain, "noat-env": noat_env}
    bad = judge_live(named, same=[["base", "env"], ["base", "env-second-value"], ["base", "env-planted"], ["dst-plain", "dst-tz"], ["noat-plain", "noat-env"]],
                     dm=["dst-plain", "dst-tz"], null_time=["noat-plain", "noat-env"])
    report(bad, "the environment runs")


def test_c_dash_22_the_clock_fills_no_time_between_two_runs():
    """C-DASH-22 (run e): two runs 1.1 s apart on the two-slug ledger give byte for byte equal pages, and two runs
    on a ledger with no time on any line (no row can stand in for a clock) give equal pages whose ledger_time stays
    null: a clock read would put a time of the run there."""
    with rigged() as rig:
        first = render22(rig, L22)
        noat = render22(rig, L_NOAT)
        time.sleep(1.1)
        later = render22(rig, L22)
        noat_later = render22(rig, L_NOAT)
    assert not clean22(first.o), "the first run is no clean write: %s" % clean22(first.o)
    scope22(first.o["block"])
    named = {"first": first, "later": later, "noat": noat, "noat-later": noat_later}
    bad = judge_live(named, same=[["first", "later"], ["noat", "noat-later"]], null_time=["noat", "noat-later"])
    report(bad, "the runs 1.1 s apart")


def test_c_dash_22_touching_every_input_file_changes_nothing():
    """C-DASH-22 (run f): os.utime on every file and folder of the repo (the ledger, the config, the file a row
    names, the page) to 2000-01-01 and again to 2040-01-01 leaves the page byte for byte as before, on the two-slug
    ledger and on the ledger with no time on any line: no modification time of an input reaches the page."""
    with rigged() as rig:
        base = baseline22(rig)
        old = render22(rig, L22, prep=touch_all(FAR_OLD))
        new = render22(rig, L22, prep=touch_all(FAR_NEW))
        noat = render22(rig, L_NOAT)
        noat_old = render22(rig, L_NOAT, prep=touch_all(FAR_OLD))
        noat_new = render22(rig, L_NOAT, prep=touch_all(FAR_NEW))
    named = {"base": base, "old": old, "new": new, "noat": noat, "noat-old": noat_old, "noat-new": noat_new}
    bad = judge_live(named, same=[["base", "old"], ["base", "new"], ["noat", "noat-old"], ["noat", "noat-new"]],
                     null_time=["noat", "noat-old", "noat-new"])
    report(bad, "the touched-input runs")


def test_c_dash_22_a_file_no_row_names_changes_nothing_even_unreadable():
    """C-DASH-22 (run g): three extra files that no row names (one at the top of the repo, one in docs, one with mode
    000) leave the page byte for byte as before: the run exits 0 and changes only the page."""
    with rigged() as rig:
        base = baseline22(rig)
        notes = render22(rig, L22, prep=prep_notes)
    bad = judge_live({"base": base, "notes": notes}, same=[["base", "notes"]])
    report(bad, "the run beside unnamed files")


def test_c_dash_22_no_run_instantiates_the_ledger_class():
    """C-DASH-22 (the Ledger spy): dashboard.py run from a copy of the scripts in which only pipeline_config.py differs
    (it logs every instantiation of the Ledger class to a file outside the repo) leaves that log empty in a db-free
    run, beside a junk db, beside a db that disagrees with the lines, under the environment of run d and on the ledger
    with no time; each page reads byte for byte as the page of the plain copy."""
    with rigged() as rig:
        spy = make_spy(rig)
        other_raw, _ = foreign_db(rig, "other", OTHER_ROWS)
        base = baseline22(rig)
        noat_base = render22(rig, L_NOAT)
        runs = {
            "free": render22(rig, L22, base=spy.base, spy=spy.file),
            "junk": render22(rig, L22, db=JUNK_DB, base=spy.base, spy=spy.file),
            "other": render22(rig, L22, db=other_raw, base=spy.base, spy=spy.file),
            "env": render22(rig, L22, env=env22_for(rig), base=spy.base, spy=spy.file),
            "noat": render22(rig, L_NOAT, base=spy.base, spy=spy.file),
        }
    lines = [x for out in runs.values() for x in out.spy]
    named = dict(runs, base=base, **{"noat-base": noat_base})
    bad = judge_live(named, same=[["base", "free"], ["base", "junk"], ["base", "other"], ["base", "env"],
                                  ["noat-base", "noat"]],
                     dbs={"junk": runs["junk"].db, "other": runs["other"].db}, spy=lines)
    report(bad, "the runs from the spy copy")


def test_c_dash_22_the_script_text_holds_no_network_process_module_and_no_clock_read():
    """C-DASH-22 (static scan): the text of dashboard.py, parsed with ast, holds no import outside the standard library
    and pipeline_config, no relative, star or private import, no denied module (DENY_MODULES: network, process,
    clock, host and code the scan cannot read) or denied path (DENY_PATHS), no name, attribute, alias or literal
    getattr chain that reaches a denied os call, a clock read, a sys hook or a private name (through any alias or
    module re-export), no attribute of ANY_ATTR on any object (clock, process, frame and file-time names), no
    clock-default call, and no form that hides what runs (eval, exec, compile, globals, a computed getattr or
    import, vars of a module, a module used as a value): scan_script with the lists the claim's Scope names."""
    with rigged() as rig:
        path = rig.S / "dashboard.py"
        assert path.is_file(), ("dashboard.py is not built yet: the static scan cannot run "
                                "(a check that cannot run FAILS)")
        text = path.read_text(encoding="utf-8")
    assert text.strip(), "dashboard.py is empty"
    report(judge22({"script": text}), "the script text")


# ---------------------------------------------------------------- C-DASH-22: checks that never run dashboard.py
SCAN_BAD = [
    ("import socket\n", "import socket"),
    ("import urllib.parse\n", "import urllib.parse"),
    ("from http.client import HTTPSConnection\n", "from http.client"),
    ("import subprocess as sp\n", "import subprocess"),
    ("import multiprocessing\n", "import multiprocessing"),
    ("import ctypes\n", "import ctypes"),
    ("from os import system\n", "from os import system"),
    ("import os\nos.popen('date')\n", "os.popen"),
    ("import os as o\no.execv('/bin/ls', ['ls'])\n", "os.execv"),
    ("import os\nos.spawnl(0, 'x')\n", "os.spawnl"),
    ("import os\nos.fork()\n", "os.fork"),
    ("import time\nstamp = time.time()\n", "time.time"),
    ("import time\nstamp = time.perf_counter_ns()\n", "time.perf_counter_ns"),
    ("from time import monotonic as tick\nstamp = tick()\n", "time.monotonic"),
    ("import datetime\nstamp = datetime.datetime.now()\n", "datetime.now"),
    ("import datetime as dt\nstamp = dt.datetime.utcnow()\n", "datetime.utcnow"),
    ("from datetime import datetime\nstamp = datetime.today()\n", "datetime.today"),
    ("import datetime\nstamp = datetime.date.today()\n", "date.today"),
    ("import time\nstamp = time.localtime()\n", "time.localtime()"),
    ("import time\nstamp = time.gmtime(None)\n", "time.gmtime()"),
    ("import time\nstamp = time.ctime()\n", "time.ctime()"),
    ("import time\nstamp = time.strftime('%Y')\n", "time.strftime"),
    ("stamp = __import__('socket')\n", "dynamic import of socket"),
    ("import importlib\nimportlib.import_module('urllib.request')\n", "dynamic import of urllib.request"),
    ("def f(:\n", "does not parse"),
    # imports outside the standard library and pipeline_config (C-DASH-47 holds the full provenance rule)
    ("import requests\n", "neither the standard library"),
    ("import ledger\n", "neither the standard library"),
    ("from ledger import Ledger\n", "neither the standard library"),
    ("stamp = __import__('ledger')\n", "neither the standard library"),
    ("from . import sibling\n", "relative import"),
    # a module that re-exports another, a getattr with a literal name, a literal dynamic import
    ("import shutil\nshutil.os.system('x')\n", "os.system"),
    ("import tempfile\nstamp = tempfile._os.times()\n", "os.times"),
    ("import pipeline_config\npipeline_config.subprocess.run(['x'])\n", "subprocess"),
    ("import pipeline_config\nlog = pipeline_config.ledger.Ledger('x')\n", "pipeline_config.ledger"),
    ("from pipeline_config import ledger\n", "from pipeline_config import ledger"),
    ("import os\ngetattr(os, 'system')('x')\n", "os.system"),
    ("__import__('os').system('x')\n", "os.system"),
    ("import os\nfn = getattr(os, 'popen', None)\n", "os.popen"),
    ("import email.utils\nx = email.utils\ny = x.time\nstamp = y.time()\n", "time.time"),
    ("import os\nx = os.path\ny = x.os\nused = y.times()\n", "os.times"),
    ("import shutil\nx, y = shutil.fnmatch, 0\nz = x.os\nz.kill(1, 0)\n", "os.kill"),
    ("import enum\nb = enum.bltns\n", "enum.bltns"),
    ("import queue\nstamp = queue.time()\n", "queue.time"),
    # private modules and names
    ("import _socket\n", "private module"),
    ("import _posixsubprocess\n", "private module"),
    ("stamp = __import__('_winapi')\n", "private module"),
    ("import typing\nev = typing._eval_type\n", "private name"),
    ("import os\nos._exit(0)\n", "private name"),
    # forms that hide what runs
    ("import os\ngetattr(os, 'sys' + 'tem')\n", "computed"),
    ("value = getattr(args, name)\n", "computed"),
    ("__import__('o' + 's')\n", "computed"),
    ("fetch = getattr\n", "getattr used as a value"),
    ("eval('1')\n", "eval"),
    ("exec('x = 1')\n", "exec"),
    ("compile('1', 'f', 'eval')\n", "compile"),
    ("breakpoint()\n", "breakpoint"),
    ("help('socket')\n", "help"),
    ("import builtins\nbuiltins.exec('x')\n", "import builtins"),
    ("run = __builtins__.exec\n", "__builtins__"),
    ("import sys\nmods = sys.modules['os']\n", "sys.modules"),
    ("import sys\nframe = sys._getframe()\n", "sys._getframe"),
    ("names = globals()\n", "globals"),
    ("names = locals()\n", "locals"),
    ("import os\nnames = vars(os)\n", "vars"),
    ("names = vars()\n", "vars"),
    ("import os\nnames = os.__dict__\n", "__dict__"),
    ("f = lambda: 0\ng = f.__globals__\n", "__globals__"),
    ("got = type(x).__dict__['f_globals'].__get__(x)\n", "__get__"),
    ("import operator\nget = operator.attrgetter('system')\n", "operator.attrgetter"),
    ("import operator\nget = operator.methodcaller(name)\n", "operator.methodcaller"),
    ("import string\nfield = string.Formatter().get_field('0.x', [x], {})\n", "string.Formatter"),
    ("import typing\nhints = typing.get_type_hints(f)\n", "typing.get_type_hints"),
    ("import os\nalias = os\n", "used as a value"),
    ("import time\nalias = time\n", "used as a value"),
    ("import shutil\nalias = shutil.os\n", "used as a value"),
    ("from json import *\n", "import *"),
    # denied modules beyond the claim's first list
    ("import concurrent.futures\n", "import concurrent"),
    ("import socketserver\n", "import socketserver"),
    ("import logging\nlogging.warning('x')\n", "import logging"),
    ("import logging.handlers\n", "logging.handlers"),
    ("import platform\nname = platform.platform()\n", "import platform"),
    ("import importlib.util\nspec = importlib.util.spec_from_file_location('m', 'x.py')\n", "import importlib.util"),
    ("import pickle\n", "import pickle"),
    ("import inspect\n", "import inspect"),
    ("import unittest.mock\n", "import unittest.mock"),
    ("import antigravity\n", "import antigravity"),
    ("import xml.sax\nxml.sax.parse('http://x/y.xml', handler)\n", "xml.sax.parse"),
    # clock and process reads beyond the claim's first list
    ("import uuid\nkey = uuid.uuid1()\n", "uuid.uuid1"),
    ("import uuid\nnode = uuid.getnode()\n", "uuid.getnode"),
    ("import os\nused = os.times()\n", "os.times"),
    ("import os\nos.posix_spawn('/bin/ls', ['ls'], {})\n", "os.posix_spawn"),
    ("import os\nos.forkpty()\n", "os.forkpty"),
    ("import os\nos.kill(1, 0)\n", "os.kill"),
    ("import time\nstamp = time.asctime()\n", "time.asctime()"),
    ("import time\nstamp = time.strftime(*parts)\n", "time.strftime"),
    ("import time\nclock = time.gmtime\nstamp = clock()\n", "used as a value"),
    ("import email.utils\nstamp = email.utils.formatdate()\n", "formatdate"),
    ("from email.utils import localtime\nstamp = localtime()\n", "email.utils.localtime()"),
    ("import datetime\nstamp = datetime.datetime(2026, 3, 1).now()\n", ".now"),
    # file times and host facts
    ("import os\nstamp = os.stat('x').st_mtime\n", ".st_mtime"),
    ("import os\nstamp = os.path.getmtime('x')\n", ".getmtime"),
    ("import pathlib\nstamp = pathlib.Path('x').stat().st_ctime_ns\n", ".st_ctime_ns"),
    ("import os, stat\nstamp = os.stat('x')[stat.ST_MTIME]\n", ".ST_MTIME"),
    ("import os\nhost = os.uname().nodename\n", "os.uname"),
    ("import os\nwho = os.getlogin()\n", "os.getlogin"),
    ("import getpass\nwho = getpass.getuser()\n", "import getpass"),
    ("import pwd\n", "import pwd"),
    # kill rows (equivalents judge): the environment and sqlite3 are denied outright (B_f p, q, run d value row)
    ("import os\nhome = os.environ.get('HOME')\n", "os.environ"),
    ('import os\nwide = os.environ.get("DASH_" + "WIDE")\n', "os.environ"),
    ("import os\ndebug = os.environ.get('MY_FLAG') == 'debug'\n", "os.environ"),
    ("import os\nraw = os.environb[b'RAW']\n", "os.environb"),
    ("import os\nflag = os.getenv('FLAG')\n", "os.getenv"),
    ("from os import environ\n", "os.environ"),
    ("import sqlite3\ncon = sqlite3.connect(':memory:')\nstamp = con.execute(\"select date('now')\").fetchone()\n",
     "import sqlite3"),
    # kill rows (equivalents judge, case s): the home and temp folder lookups are denied outright, a second layer
    # beside the planted-file run d
    ("import os\nhome = os.path.expanduser('~')\n", "os.path.expanduser"),
    ("from os.path import expanduser\nrc = expanduser('~/.dashboardrc')\n", "os.path.expanduser"),
    ("import os.path as op\nrc = op.expanduser('~/.dashboardrc')\n", "os.path.expanduser"),
    ("from pathlib import Path\nrc = Path.home() / '.dashboardrc'\n", "pathlib.Path.home"),
    ("import pathlib\nrc = pathlib.Path.home()\n", "pathlib.Path.home"),
    ("import tempfile\nroot = tempfile.gettempdir()\n", "tempfile.gettempdir"),
    ("from tempfile import gettempdir\nroot = gettempdir()\n", "tempfile.gettempdir"),
    # kill rows (equivalents judge, round 3): the expanders on any object, the modules that hold os.path's functions,
    # and the bytes form of the temp folder lookup
    ("from pathlib import Path\nrc = Path('~/.truthrc').expanduser()\n", "expanduser"),
    ("import os\nrc = os.path.expandvars('$HOME/.truthrc')\n", "expandvars"),
    ("import posixpath\nrc = posixpath.expanduser('~')\n", "import posixpath"),
    ("import posixpath\nrc = posixpath.expanduser('~')\n", "expanduser"),
    ("import genericpath\nok = genericpath.exists('x')\n", "import genericpath"),
    ("import tempfile\nroot = tempfile.gettempdirb()\n", "tempfile.gettempdirb"),
    ("from tempfile import gettempdirb\nroot = gettempdirb()\n", "tempfile.gettempdirb"),
    # kill rows (equivalents judge, round 2 of the capped judge): `home` on any object, and every attribute of tempfile
    ("from pathlib import PosixPath\nrc = PosixPath.home()\n", "home"),
    ("from pathlib import Path\nrc = Path().home()\n", "home"),
    ("import pathlib\nrc = pathlib.PurePosixPath.home\n", "home"),
    ("import tempfile\nroot = tempfile.mkdtemp()\n", "tempfile.mkdtemp"),
    ("import os, tempfile\nnames = os.listdir(tempfile.mkdtemp())\n", "tempfile.mkdtemp"),
    ("from tempfile import mkdtemp\nroot = mkdtemp()\n", "tempfile.mkdtemp"),
    ("import tempfile\nfd, tmp = tempfile.mkstemp()\n", "tempfile.mkstemp"),
    ("import tempfile\nfh = tempfile.TemporaryFile()\n", "tempfile.TemporaryFile"),
    ("from tempfile import TemporaryFile\nfh = TemporaryFile()\n", "tempfile.TemporaryFile"),
    ("import tempfile\nfh = tempfile.NamedTemporaryFile()\n", "tempfile.NamedTemporaryFile"),
    ("import tempfile\nwith tempfile.TemporaryDirectory() as d:\n    pass\n", "tempfile.TemporaryDirectory"),
    ("import tempfile\nroot = tempfile.tempdir\n", "tempfile.tempdir"),
    ("import tempfile as tf\nroot = tf.tempdir\n", "tempfile.tempdir"),
    ("import tempfile\nname = tempfile.mktemp()\n", "tempfile.mktemp"),
    ("import tempfile\nfh = tempfile.SpooledTemporaryFile()\n", "tempfile.SpooledTemporaryFile"),
    # the creators are clean only with an explicit dir= that names a folder
    ("import tempfile\nroot = tempfile.mkdtemp(dir=None)\n", "tempfile.mkdtemp"),
    ("import tempfile\nfd, tmp = tempfile.mkstemp(dir=tempfile.gettempdir())\n", "tempfile.gettempdir"),
    ("import tempfile\nfd, tmp = tempfile.mkstemp(suffix='.html')\n", "tempfile.mkstemp"),
    ("import tempfile\nfd, tmp = tempfile.mkstemp(**opts)\n", "tempfile.mkstemp"),
    ("from tempfile import mkstemp as make\nfd, tmp = make()\n", "tempfile.mkstemp"),
    ("from tempfile import mkstemp\nmake = mkstemp\nfd, tmp = make(dir='.')\n", "tempfile.mkstemp"),
    ("import tempfile\nfn = getattr(tempfile, 'mkdtemp')\nroot = fn(dir='.')\n", "tempfile.mkdtemp"),
    ("import tempfile\nmake = tempfile.TemporaryFile\n", "tempfile.TemporaryFile"),
]
SCAN_OK = [
    "import json\nimport hashlib\nimport re\nimport tomllib\nimport datetime\nimport os\nimport sys\n",
    "import time\nstamp = time.strftime('%Y', time.gmtime(0))\n",
    "import time\nstamp = time.mktime(time.strptime('2026-03-01T10:30:00', '%Y-%m-%dT%H:%M:%S'))\n",
    "import datetime\nstamp = datetime.datetime.strptime('2026-03-01T10:30:00', '%Y-%m-%dT%H:%M:%S')\n",
    "import datetime\nstamp = datetime.datetime.fromtimestamp(0)\nother = datetime.datetime(2026, 3, 1)\n",
    "import os\npath = os.path.join('a', 'b')\n",
    "# import socket\ntext = 'import socket; time.time(); os.popen(\"date\")'\n",
    '"""import urllib\nsubprocess.run(x)"""\n',
    "from __future__ import annotations\nfrom pipeline_config import evaluate_runner\n",
    "import sys, os\nsys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))\nsys.dont_write_bytecode = True\n"
    "import pipeline_config\nrun = pipeline_config.evaluate_runner\n",
    "import re\npattern = re.compile('x')\n",
    "import os\nfn = getattr(os.path, 'join')\n",
    "import argparse\nparser = argparse.ArgumentParser()\nargs = vars(parser.parse_args())\n",
    "try:\n    pass\nexcept SystemExit as e:\n    code = e.code\n",
    "import uuid\nkey = uuid.uuid5(uuid.NAMESPACE_URL, 'x')\n",
    "import email.utils\nstamp = email.utils.formatdate(0)\n",
    "import datetime\nok = isinstance(x, datetime.time)\nday = datetime.datetime(2026, 3, 1).strftime('%Y')\n",
    "from datetime import datetime, time, timezone\nstamp = datetime.strptime('2026', '%Y').replace(tzinfo=timezone.utc)\n"
    "noon = time(12, 0)\n",
    "import ast\nvalue = ast.literal_eval('1')\n",
    "import html, json, sys\njson.dump({}, sys.stdout)\nprint(html.escape('<'), file=sys.stderr)\n",
    "import xml.sax.saxutils\nsafe = xml.sax.saxutils.escape('<')\n",
    "import os\nmode = os.stat('x').st_mode\n",
    "import os\nos.replace('page.html.part', 'page.html')\nos.chmod('page.html', 0o644)\n",
    "import os, tempfile\nfd, tmp = tempfile.mkstemp(dir='.')\nos.replace(tmp, 'page.html')\n"
    "os.chmod('page.html', 0o644)\n",
    "from tempfile import mkstemp\nfd, tmp = mkstemp(dir='.', prefix='page-')\n",
    "import tempfile\nwith tempfile.TemporaryDirectory(dir='.') as d:\n    pass\n",
    "import tempfile\nfh = tempfile.NamedTemporaryFile(dir=out, delete=False)\n",
    "import sys\nwin = sys.platform.startswith('win')\n",
]


def test_c_dash_22_the_scanner_flags_each_denied_form_and_spares_the_clean_ones():
    """C-DASH-22 (T4, T10; the scan's own check, never runs dashboard.py): scan_script flags every entry of the claim's
    deny lists (each module by its top name as an import, a from-import and a dynamic import; each denied path; each
    os call; each clock read; each attribute on any object; each bare name), the hiding forms of SCAN_BAD (an import
    outside the standard library, a private module or name, a module re-export, a two-step alias, a computed getattr
    or import, a module used as a value) and a text that does not parse, and flags nothing in a clean text (mktime,
    strptime, strftime with a time, re.compile, vars of a parsed namespace, uuid5, st_mode, sys.platform, a denied
    name inside a string or a comment)."""
    assert (len(DENY_MODULES), len(DENY_PATHS), len(CLOCK_TIME), len(NOW_TIME), len(OS_CALLS), len(BARE_DENY),
            len(ANY_ATTR)) == (63, 23, 12, 4, 11, 10, 80), "the deny lists differ from the claim's"
    missed = [(text, want) for text, want in SCAN_BAD if not any(want in v for v in scan_script(text))]
    probes = []
    for m in DENY_MODULES:
        probes += [("import %s\n" % m, "import " + m), ("from %s import x\n" % m, "from " + m),
                   ("x = __import__(%r)\n" % m, "dynamic import of " + m)]
    for p in DENY_PATHS:
        dotted = ".".join(p)
        probes += [("import %s\nx = %s\n" % (".".join(p[:-1]), dotted), dotted),
                   ("from %s import %s\n" % (".".join(p[:-1]), p[-1]), dotted)]
    for p in EXTRA_DENY_PATHS:
        dotted = ".".join(p)
        probes += [("import %s\nx = %s\n" % (".".join(p[:-1]), dotted), dotted),
                   ("from %s import %s\n" % (".".join(p[:-1]), p[-1]), dotted)]
    for name in CLOCK_TIME:
        probes += [("import time\nstamp = time.%s()\n" % name, "time." + name),
                   ("from time import %s\nstamp = %s()\n" % (name, name), "time." + name)]
    for name in NOW_TIME:
        probes += [("import time\nstamp = time.%s()\n" % name, "time.%s()" % name)]
    for name in OS_CALLS + tuple(x + "v" for x in OS_PREFIXES):
        probes += [("import os\nos.%s()\n" % name, "os." + name), ("from os import %s\n" % name, "os." + name),
                   ("import os\nfn = getattr(os, %r)\n" % name, "os." + name)]
    for name in ENV_READS:
        probes += [("import os\nx = os.%s\n" % name, "os." + name), ("from os import %s\n" % name, "os." + name),
                   ("import os\nfn = getattr(os, %r)\n" % name, "os." + name)]
    for m in EXTRA_DENY_MODULES:
        probes += [("import %s\n" % m, "import " + m), ("from %s import x\n" % m, "from " + m),
                   ("x = __import__(%r)\n" % m, "dynamic import of " + m)]
    for t in TEMPFILE_CREATORS:
        probes += [("import tempfile\nx = tempfile.%s()\n" % t, "tempfile." + t),
                   ("import tempfile\nx = tempfile.%s(dir=None)\n" % t, "tempfile." + t),
                   ("from tempfile import %s\nx = %s()\n" % (t, t), "tempfile." + t),
                   ("from tempfile import %s as m\nx = m()\n" % t, "tempfile." + t),
                   ("import tempfile\nfn = getattr(tempfile, %r)\n" % t, "tempfile." + t),
                   ("import tempfile\nfn = tempfile.%s\n" % t, "tempfile." + t)]
    probes += [("import tempfile\nx = tempfile.tempdir\n", "tempfile.tempdir"),
               ("from tempfile import tempdir\n", "tempfile.tempdir")]
    for a in ANY_ATTR:
        probes += [("x = obj.%s\n" % a, "." + a), ("x = getattr(obj, %r)\n" % a, "." + a)]
    for b in BARE_DENY:
        probes += [("x = %s\n" % b, b)]
    missed += [(text, want) for text, want in probes if not any(want in v for v in scan_script(text))]
    assert not missed, "the scanner misses %s" % missed[:6]
    clean = list(SCAN_OK) + ["import time\nstamp = time.%s(0)\n" % n for n in NOW_TIME]
    clean += ["import tempfile\nx = tempfile.%s(dir='.')\n" % t for t in TEMPFILE_CREATORS]
    flagged = [(text, scan_script(text)) for text in clean if scan_script(text)]
    assert not flagged, "the scanner flags a clean text: %s" % flagged[:2]
    assert (ENV_READS, EXTRA_DENY_MODULES) == (("environ", "environb", "getenv", "getenvb"), ("sqlite3", "posixpath", "genericpath")), \
        "the environment and database denials differ from the kill rows' list"
    assert EXTRA_DENY_PATHS == (("os", "path", "expanduser"), ("pathlib", "Path", "home"), ("tempfile", "gettempdir"),
                                ("tempfile", "gettempdirb")), \
        "the home and temp folder denials differ from the kill rows' list"
    assert len(SCAN_BAD) >= 151 and len(SCAN_OK) >= 28 and len(probes) >= 502


def test_c_dash_22_the_foreign_databases_disagree_with_the_lines_and_the_junk_is_no_database():
    """C-DASH-22 (T7, T8; never runs dashboard.py): the pinned ledger.py builds a database from other lines whose every
    gate and signoff row disagrees with the two-slug ledger and that holds a slug the lines never name, and a
    database from the first lines only (fewer gate rows). The facts come from the sqlite files themselves. The 64
    junk bytes are no sqlite file (sqlite refuses to read them)."""
    with rigged() as rig:
        other_raw, other_facts = foreign_db(rig, "other", OTHER_ROWS)
        lag_raw, lag_facts = foreign_db(rig, "lagging", LAG_ROWS)
        base = facts_of(L22_ROWS)
        check_foreign(base, other_facts, lag_facts)
        probe = rig.T / "junk.db"
        probe.write_bytes(JUNK_DB)
        con = sqlite3.connect(str(probe))
        try:
            with pytest.raises(sqlite3.DatabaseError):
                con.execute("SELECT id FROM gate").fetchall()
        finally:
            con.close()
    assert other_raw != lag_raw and other_raw[:15] == b"SQLite format 3" and lag_raw[:15] == b"SQLite format 3"
    assert len(other_facts["gates"]) == len(base["gates"]) + 1, "the other database holds the lines' gates plus one"


def test_c_dash_22_the_zone_of_run_d_jumps_between_the_two_stamps():
    """C-DASH-22 (T2; never runs dashboard.py): in the zone of run d the two stamps of the dashboard-match ledger sit
    86400 s apart on a real clock and 90000 s apart as read, so a script that measures with a zone-aware clock reads
    'passed, 24 h old' where the right chip reads 'stale: older than 24 h'."""
    with rigged() as rig:
        zone, naive = zone_fact(rig)
    assert naive > 86400 >= zone, "the zone fact no longer separates the two readings (%s, %s)" % (zone, naive)
    assert STALE_DM["text"] != PASSED_24["text"] and PASSED_24["text"] == "passed, %d h old" % (zone // 3600)


def test_c_dash_22_the_spy_logs_every_instantiation_of_the_ledger_class():
    """C-DASH-22 (T3; never runs dashboard.py): the spy copy keeps every byte of the pinned scripts in front of its
    appended block and differs from S in pipeline_config.py alone, and instantiating pipeline_config's Ledger class
    writes exactly one line to the spy file (so an empty log means no instantiation)."""
    with rigged() as rig:
        spy = make_spy(rig)
        mine = sorted(p.relative_to(rig.S).as_posix() for p in rig.S.rglob("*") if p.is_file())
        copy = sorted(p.relative_to(spy.base).as_posix() for p in spy.base.rglob("*") if p.is_file())
        assert copy == mine, "the spy copy holds other files than S: %s vs %s" % (copy, mine)
        differ = [n for n in mine if (rig.S / n).read_bytes() != (spy.base / n).read_bytes()]
        assert differ == ["pipeline_config.py"], "the spy copy differs from S in %s" % differ
        orig, got = (rig.S / "pipeline_config.py").read_bytes(), (spy.base / "pipeline_config.py").read_bytes()
        assert got.startswith(orig) and len(got) > len(orig), "the spy block does not follow the original bytes"
        rig.check_pins()
        scratch = rig.T / "spy-scratch"
        scratch.mkdir()
        code = ("import sys\nsys.path.insert(0, sys.argv[1])\nimport pipeline_config\n"
                "pipeline_config.ledger.Ledger(sys.argv[2])\n")
        p = subprocess.run([sys.executable, "-I", "-c", code, str(spy.base), str(scratch)], cwd=str(rig.fresh_cwd()),
                           env=dict(BASE_ENV), stdin=subprocess.DEVNULL, capture_output=True, timeout=TIMEOUT)
        assert p.returncode == 0, "the spy probe exited %r: %s" % (p.returncode, p.stderr.decode("utf-8", "replace")[-300:])
        assert spy.file.is_file(), "the spy wrote no file when a Ledger was instantiated"
        lines = spy.file.read_text(encoding="utf-8").splitlines()
    assert lines == [SPY_LINE], "the spy file holds %s, want exactly one Ledger.__init__ line" % lines


def test_c_dash_22_the_ledgers_hold_what_the_runs_need():
    """C-DASH-22 (T2, T10; never runs dashboard.py): the two-slug ledger holds slugs a and b, passing and failing gate
    rows, a stored input that no longer matches, an infra row and a dashboard-match row of slug a one hour ten
    minutes before its newest line; the zone ledger holds a dashboard-match row at 01:30 and a newest line 25 h later
    as read; the no-time ledger holds no time on any line; the planted junk holds 64 bytes."""
    rows = L22_ROWS
    gates = [r for r in rows if r["op"] == "gate"]
    assert {r["slug"] for r in rows if "slug" in r} == {"a", "b"}
    assert {"pass", "fail"} <= {g["status"] for g in gates}
    assert any(g["stage"].startswith("infra:") for g in gates), "no infra row in the two-slug ledger"
    assert any(g["slug"] == "a" and "0" * 64 in g["inputs"] for g in gates), "no stale stored input for slug a"
    dm = [g for g in gates if g["slug"] == "a" and g["stage"] == "dashboard-match"]
    assert len(dm) == 1 and dm[0]["status"] == "pass", "slug a needs one passing dashboard-match row"
    fmt = "%Y-%m-%dT%H:%M:%S"
    newest = max(r["at"] for r in rows if isinstance(r.get("at"), str))
    age = (datetime.datetime.strptime(newest, fmt) - datetime.datetime.strptime(dm[0]["at"], fmt)).total_seconds()
    assert int(age // 3600) == 1, "the baseline dashboard-match age reads %s s, want one hour and some minutes" % age
    dst = rows_of(L_DST)
    dst_dm = [r for r in dst if r["op"] == "gate" and r["stage"] == "dashboard-match"]
    assert len(dst_dm) == 1 and dst_dm[0]["at"] == DM_AT and dst_dm[0]["status"] == "pass"
    assert max(r["at"] for r in dst) == NEWEST_AT and {r["slug"] for r in dst} == {"a"}
    noat = rows_of(L_NOAT)
    assert len(noat) == 2 and not any("at" in r for r in noat), "the no-time ledger holds a time"
    assert len(JUNK_DB) == 64 and JUNK_SHA == hashlib.sha256(JUNK_DB).hexdigest()
    assert set(ENV22) == {"TZ", "SOURCE_DATE_EPOCH", "NO_COLOR", "FORCE_COLOR", "LC_ALL", "BUILD_DASHBOARD_COLOR", "DASH_GREEN"}
    assert set(ENV22_MORE) == {"USER", "LOGNAME", "COLUMNS", "LINES", "TERM"} and not set(ENV22) & set(ENV22_MORE)


class _Root:
    """A stand-in rig for env22_for: a temp root T and an S that holds no script."""

    def __init__(self, root):
        self.T, self.S = Path(root), Path(root) / "S"


def test_c_dash_22_run_d_sets_every_variable_a_script_literal_names():
    """C-DASH-22 (T2 of run d; never runs dashboard.py): env22_names finds each string or bytes literal shaped like a
    variable name (a call argument, a bytes key, an f-string part, a dict key, a default) and skips PATH, the
    interpreter's own names and text that is no name; env22_for sets each name found to 1 beside ENV22 and
    ENV22_MORE, keeps every value they set, and points HOME and TMPDIR at fresh empty folders in T."""
    text = ('import os\nflag = os.environ.get("DASH_DEBUG", "off")\nraw = os.environb[b"RAW_FLAG"]\n'
            'tag = f"{flag}PAGE_STYLE"\nlimits = {"MAX_ROWS": 1}\nzone = os.getenv("TZ")\n'
            'skip = ["PATH", "PYTHONPATH", "DYLD_LIBRARY_PATH", "LD_PRELOAD", "MallocNanoZone", "MALLOC_CHECK_",\n'
            '        "__CF_USER_TEXT_ENCODING", "not a name", "9LIVES", "a-b", ""]\n')
    want = {"DASH_DEBUG", "off", "RAW_FLAG", "PAGE_STYLE", "MAX_ROWS", "TZ"}
    assert env22_names(text) == want, "env22_names reads %s, want %s" % (sorted(env22_names(text)), sorted(want))
    assert env22_names(text.encode("utf-8")) == want, "env22_names reads the bytes of a script otherwise"
    assert env22_names("def f(:\n") == set(), "a text that does not parse names a variable"
    with tempfile.TemporaryDirectory() as tmp:
        root = _Root(Path(tmp).resolve())
        (root.T / "home22").mkdir()
        (root.T / "home22" / ".dashboardrc").write_text("wide = 1\n")
        env = env22_for(root, text)
        env_second = env22_for(root, text, second=True)
        env_planted = env22_for(root, text, plant=True)
        planted = {key: sorted(p.relative_to(env_planted[key]).as_posix() for p in Path(env_planted[key]).rglob("*")
                               if p.is_file()) for key in ("HOME", "TMPDIR")}
        env_clean_again = env22_for(root, text)
        clean_again = {key: sorted(os.listdir(env_clean_again[key])) for key in ("HOME", "TMPDIR")}
        fresh = {key: sorted(os.listdir(env[key])) for key in ("HOME", "TMPDIR")}
        homes = {key: Path(env[key]).parent for key in ("HOME", "TMPDIR")}
    for key, value in list(ENV22.items()) + list(ENV22_MORE.items()):
        assert env.get(key) == value, "env22_for sets %s to %r, want %r" % (key, env.get(key), value)
    for name in want - set(ENV22):
        assert env.get(name) == "1", "env22_for leaves %s at %r, want 1" % (name, env.get(name))
    assert set(env) == set(ENV22) | set(ENV22_MORE) | {"HOME", "TMPDIR"} | want, "env22_for sets %s" % sorted(env)
    for name in want - set(ENV22):
        assert env_second.get(name) == name != "1", "env22_for(second=True) leaves %s at %r, want its own name" % (
            name, env_second.get(name))
    for key, value in list(ENV22.items()) + list(ENV22_MORE.items()):
        assert env_second.get(key) == value, "env22_for(second=True) changes %s to %r" % (key, env_second.get(key))
    assert fresh == {"HOME": [], "TMPDIR": []}, "HOME or TMPDIR is not fresh and empty: %s" % fresh
    assert planted == {key: sorted(files) for key, files in PLANTED22.items()}, "plant=True leaves %s" % planted
    assert clean_again == {"HOME": [], "TMPDIR": []}, "a run after a planted one leaves files behind: %s" % clean_again
    assert ".dashboardrc" in PLANTED22["HOME"] and "color" in PLANTED22["HOME"][".dashboardrc"] \
        and "hide" in PLANTED22["HOME"][".dashboardrc"] and "dashboard.marker" in PLANTED22["TMPDIR"]
    assert homes == {"HOME": root.T, "TMPDIR": root.T}, "HOME or TMPDIR lies outside T: %s" % homes


WHY22 = {
    "a_pages_differ_in_one_chip_with_a_junk_db": "differ byte for byte",
    "b_junk_db_mtime_moved": "st_mtime_ns",
    "c_ledger_time_null_then_a_clock_time": "ledger_time",
    "d_tz_pair_passed_24_h_old_vs_stale": "dashboard-match chip",
    "e_ledger_spy_holds_one_line": "instantiated",
    "f_import_socket": "import socket",
    "g_from_urllib_request_import_urlopen": "urllib",
    "h_datetime_now": "datetime.now",
    "i_time_strftime_one_argument": "strftime",
    "j_os_popen_date": "os.popen",
    "k_import_ledger": "neither the standard library",
    "l_shutil_os_system": "os.system",
    "m_eval_of_text": "eval",
    "n_uuid_uuid1": "uuid.uuid1",
    "o_stat_st_mtime": ".st_mtime",
    "p_os_environ_get_computed_key": "os.environ",
    "q_sqlite3_select_date_now": "import sqlite3",
    "r_os_environ_get_equals_debug": "os.environ",
    "s_planted_home_and_tmpdir_files_change_a_chip": "differ byte for byte",
}


def test_c_dash_22_the_verdict_fails_each_recorded_wrong_observation_and_passes_the_right_one():
    """C-DASH-22 (T4; never runs dashboard.py): judge22 fails each recorded wrong observation of the table for the
    reason its name gives and accepts the right one; an observation with nothing to judge and a page with no data
    block fail too."""
    assert [c["name"] for c in CASES22] == NAMES22 == list(WHY22), "the case table and the reasons disagree"
    wrong = []
    for c in CASES22:
        got = judge22(c["recorded"])
        if not got or not any(WHY22[c["name"]] in v for v in got):
            wrong.append("%s: the wrong observation fails for another reason or not at all: %s" % (c["name"], got[:2]))
        for v in judge22(c["right"]):
            wrong.append("%s: the right observation fails: %s" % (c["name"], v))
    assert not wrong, " | ".join(wrong)
    assert judge22({}), "an observation with nothing to judge passes"
    assert judge22({"renders": {"x": "no block here", "y": "no block here"}, "same": [["x", "y"]]}), "a page with no block passes"
    assert judge22({"renders": {"x": page22(None, {})}, "same": [["x", "gone"]]}), "a missing render passes"


def test_c_dash_22_known_bad_fixtures_fail_the_verdict_and_right_observations_pass():
    """C-DASH-22 (B_f a to o): every stored wrong observation (pages that differ in one chip beside a junk db, a junk
    db with a moved mtime, a ledger_time that a clock filled, the zone pair, a Ledger spy line, a script that
    imports socket, urlopen or ledger, reads datetime.now, or calls time.strftime with one argument, os.popen,
    shutil.os.system, eval or uuid.uuid1, or reads a file's st_mtime) is a violation of the verdict function, every
    stored right observation passes, and the stored observations are the table's own."""
    cases = fixture_cases("C-DASH-22", NAMES22)
    wrong = []
    for stored, mine in zip(cases, CASES22):
        for key in ("recorded", "right"):
            if stored.get(key) != json.loads(json.dumps(mine[key])):
                wrong.append("%s: the stored %s observation differs from the table's" % (mine["name"], key))
        if not judge22(stored["recorded"]):
            wrong.append("%s: the recorded wrong observation passed the verdict" % mine["name"])
        for v in judge22(stored["right"]):
            wrong.append("%s: the right observation failed: %s" % (mine["name"], v))
    assert not wrong, " | ".join(wrong)
