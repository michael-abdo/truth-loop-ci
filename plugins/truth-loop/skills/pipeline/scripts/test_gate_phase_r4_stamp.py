"""Round-4 tests for gate_phase.py, the stamp lane (truth-loop v2, build step 7; gate-phase spec revision 7).

Claims (docs/specs/gate-phase-claims.md): C-GATE-30 (`input_stamp` names the inputs' change times, and an inspection
row lands only on the probe's bytes and stamp), C-GATE-16 round 4 (INSPECT: six flags, the report rules, J-4, H-8),
C-GATE-17 round 4 (J-6: a name that contains the other is the same model), C-GATE-27 round 4 (the resume answer
carries the stamp; stores out of step refuse). Requirements: R-GATE-01 (the six inspection flags), R-GATE-02 (the
stamp rule, B-1, J-1), R-GATE-05 (tokens 1 to 7 in order; the key set KS), R-GATE-07, R-GATE-13. Every test names its
claim in its name and carries an `@claim` tag; claims_check maps a fixture to the id its file name starts with.

Known-bad fixtures (key `round4_cases`, claims 5 round-4 notes): fixtures/known-bad/C-GATE-30.json (the new claim),
C-GATE-16.stamp.json, C-GATE-17.stamp.json, C-GATE-27.stamp.json. Every case carries `today` (RED or GREEN), a `why`
and, when RED, the `red_reason` measured or derived against the revision-2 driver.

The carry rule (claims 0.7): the locked cases of these three claims that run `--inspection` or `--resume-only`
re-run here in the round-4 shape and keep their other assertions: an inspection runs on spec-inspection with the two
`--expect-*` values of a PROBE, and every key-set assert reads KS. Their descriptors are read as they are (never
edited); the three locked cases that revision 7 replaces stay out of the carry and are named in R4_SUPERSEDED (a
round-4 case of this file carries each claim instead). The locked tests themselves stay untouched and read red on a
revision-7 build by design until the retire commit (claims Q18, Q25).

Shared helpers come from test_gate_phase.py by explicit import, never copied: the Site world under tmp_path (G, the
empty launch cwd, HOME, XDG_CACHE_HOME), the driver command line and runner, the 0.1 digest, the two ledger stores
read back by the test, ledger.py as its own `python3 -I` subprocess (the resume oracle on a copy of G), the 0.3 value
rules (assert_k12). What round 4 adds lives here: KS / assert_ks, the STAMP oracle, TRUTHSNAP, PROBE, INSPECT, the
planted change verbs and the report shapes.

Evidence floor (claims 0.6): every driver run is its own `[sys.executable, "-I", SCRIPT, ...]` process in a fresh
repo under tmp_path, from an empty cwd (H-8: the repo's parent), with HOME and XDG_CACHE_HOME pointed at empty
directories; every case reads the exit code AND stdout parsed whole AND both ledger stores read back by the test.
Expected digests and stamps come from the bytes and the change times on disk, computed in this process right after
the run and before the test touches any input (R17); a change case asserts in this process that its planted change
moved the change time it names, else it skips and never passes (claims 0.7, C-GATE-30 scope). A case that plants a
mode with chmod skips as root, asserts the mode took hold, and restores it in the fixture's finally.

Red today: the driver at this tree implements revision 2. A PROBE answer carries no `input_stamp` and the parser knows
neither `--expect-input-hash` nor `--expect-input-stamp`, so every driver case reads red (each case's `red_reason`
names where). Green today: the two self-check tests (the STAMP oracle; assert_ks and TRUTHSNAP), which run no driver.

Override, for the mutation sweep only: GATE_PHASE_SCRIPT=<a copy named gate_phase.py with ledger.py beside it>;
test_gate_phase reads it at import, so this file runs the same driver. ledger.py as the oracle always runs from this
folder.
"""
import hashlib
import json
import os
import shutil
import sqlite3
import pathlib
import stat
import subprocess
import sys
import time

import pytest

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)

from test_gate_phase import (  # noqa: E402  the locked module stays the single copy of every shared helper
    DEFAULT_INPUTS, HEX64, K13, OK, ROW_KEYS, SCRIPT, SENTINEL_TOP, Site, assert_k12, assert_stores_agree, case_ids,
    db_path, fixture, flag_inputs, flag_value, gate_records, input_mtimes, jsonl_bytes, jsonl_path, ledger_cli,
    mkdir, oracle_inputs, parse_one_object, plugin_ledger_untouched, resume_on, run_setup_and_pre_runs, sha256_path,
    sqlite_gate_count, sqlite_gate_rows, stderr_text, take_copy, tree, write_file)

__all__ = ["plugin_ledger_untouched"]  # session guard from test_gate_phase.py: the plugin's own ledger never changes

STAGE_I = "spec-inspection"  # claims 0.7
HASH0 = "0" * 64  # claims 0.7
RO, INSP = "resume-only", "inspection"
FIFO_LIMIT = 2.5  # seconds: under the claim's 20 s limit and the 3 s each timeout case may take
COLOURS = ("RED", "GREEN")
NO_FILE = "<no such path>"
SKIP_REASON = "latest gate passed on these inputs"  # claims 0.4: the only reason that carries skip: true
LEDGER_NAMES = frozenset({"ledger.jsonl", "ledger.db", ".gitignore"})  # what ledger.py's own open may create
LEDGER_KINDS = ("artifact", "gate", "link", "item", "signoff")


# ---- KS (claims 0.7): K13, + pin under --pin-input, + error on exit 2, + input_stamp in resume-only and inspection --
def ks(mode, error, pinned=False):
    keys = set(K13)
    if pinned:
        keys.add("pin")
    if error:
        keys.add("error")
    if mode in (RO, INSP):
        keys.add("input_stamp")
    return frozenset(keys)


def assert_ks(obj, mode, error, pinned=False):
    """`set(obj) == KS` for the mode the test chose and the outcome it expects (never read from the object), `mode`
    as selected, `exit` 2 / 1 / 0, the 0.3 value rules of the twelve round-1 keys (the shared assert_k12), and the
    stamp rule: `input_stamp` a sha256 hex or null, null exactly when `input_hash` is (C-GATE-30)."""
    want = ks(mode, error, pinned)
    got = set(obj)
    assert got == want, ("key set KS (claims 0.7)", "missing", sorted(want - got), "extra", sorted(got - want))
    assert obj["mode"] == mode, (obj["mode"], mode)
    want_exit = 2 if error else (1 if obj["status"] == "fail" else 0)
    assert obj["exit"] == want_exit, (obj["exit"], want_exit, obj)
    assert_k12({k: v for k, v in obj.items() if k not in ("mode", "pin", "input_stamp")}, error)
    if "input_stamp" in want:
        st = obj["input_stamp"]
        assert st is None or (isinstance(st, str) and HEX64.fullmatch(st) is not None), ("input_stamp", st)
        assert (st is None) is (obj["input_hash"] is None), ("input_stamp null exactly when input_hash is", st,
                                                             obj["input_hash"])


# ---- the STAMP oracle (claims 0.7), computed here from os.lstat / os.stat, never read back from a driver run ------
def stamp_of(repo, names):
    """STAMP(R, names): sha256 hex of, per name in order, the decimal st_ctime_ns of the name itself (os.lstat), a
    newline, of the file the name reaches (os.stat), a newline."""
    root = os.path.abspath(repo)
    text = ""
    for n in names:
        full = os.path.join(root, n)
        text += f"{os.lstat(full).st_ctime_ns}\n{os.stat(full).st_ctime_ns}\n"
    return hashlib.sha256(text.encode("ascii")).hexdigest()


def disk_values(repo, inputs):
    """(digest, rows, stamp) of the inputs as they sit on disk now: the 0.1 digest and rows from the bytes (the shared
    oracle_inputs) and STAMP over the rows' names in their (sorted) order."""
    digest, rows = oracle_inputs(repo, inputs)
    assert digest is not None, ("an input is not a regular file; this case names no such input", inputs)
    return digest, rows, stamp_of(repo, [r["path"] for r in rows])


# ---- TRUTHSNAP (claims 0.7) and the state of a file the driver must leave alone ------------------------------------
def entry_state(path):
    st = os.lstat(path)
    if stat.S_ISREG(st.st_mode):
        try:
            with open(path, "rb") as f:
                body = f.read()
        except PermissionError:
            body = "<unreadable>"
    elif stat.S_ISDIR(st.st_mode):
        body = sorted(os.listdir(path))
    elif stat.S_ISLNK(st.st_mode):
        body = ("link", os.readlink(path))
    else:
        body = None
    return {"bytes": body, "mode": st.st_mode, "ino": st.st_ino, "mtime_ns": st.st_mtime_ns}


def truthsnap(repo):
    """TRUTHSNAP(G): whether G/.truth exists, the sorted names in it, and per name its bytes, st_mode, st_ino and
    st_mtime_ns (a .truth that is no folder: its own entry)."""
    d = os.path.join(repo, ".truth")
    if not os.path.lexists(d):
        return {"exists": False}
    if not stat.S_ISDIR(os.lstat(d).st_mode):
        return {"exists": True, "self": entry_state(d)}
    names = sorted(os.listdir(d))
    return {"exists": True, "names": names, "entries": {n: entry_state(os.path.join(d, n)) for n in names}}


def file_state(path):
    """What the test sees of a path (lstat: type and mode, size, mtime, ctime, inode; the sha256 of a regular file it
    can read; the names in a folder; a link's text). Never opens anything but a regular file, so a FIFO never blocks
    the test. NO_FILE where nothing exists."""
    try:
        st = os.lstat(path)
    except FileNotFoundError:
        return NO_FILE
    out = {"mode": st.st_mode, "size": st.st_size, "mtime_ns": st.st_mtime_ns, "ctime_ns": st.st_ctime_ns,
           "ino": st.st_ino}
    if stat.S_ISREG(st.st_mode):
        try:
            out["sha256"] = sha256_path(path)
        except PermissionError:
            out["sha256"] = "<unreadable>"
    elif stat.S_ISDIR(st.st_mode):
        out["names"] = sorted(os.listdir(path))
    elif stat.S_ISLNK(st.st_mode):
        out["link"] = os.readlink(path)
    return out


def world_tree(repo):
    """TREE(G) as the shared `tree` builds it; when a file under G cannot be read (an input planted at mode 000 on
    purpose), the same walk records that file by its mode, size and mtime instead of its sha256."""
    try:
        return tree(repo)
    except PermissionError:
        pass
    files, dirs = {}, []
    for d, subdirs, names in os.walk(repo):
        rel_d = os.path.relpath(d, repo)
        if rel_d == ".":
            subdirs[:] = [x for x in subdirs if x != ".truth"]
            names = [n for n in names if n not in SENTINEL_TOP and n != ".truth"]
        subdirs.sort()
        dirs += [os.path.normpath(os.path.join(rel_d, x)) for x in subdirs]
        for n in names:
            full = os.path.join(d, n)
            rel = os.path.normpath(os.path.join(rel_d, n))
            st = os.lstat(full)
            if stat.S_ISLNK(st.st_mode):
                files[rel] = ("link", os.readlink(full))
            elif stat.S_ISREG(st.st_mode):
                try:
                    files[rel] = (sha256_path(full), stat.S_IMODE(st.st_mode))
                except PermissionError:
                    files[rel] = ("unreadable", stat.S_IMODE(st.st_mode), st.st_size, st.st_mtime_ns)
            else:
                files[rel] = ("other", st.st_mode)
    return files, sorted(dirs)


class World:
    """Everything one row call must leave alone or change by exactly one row, read by the test (E2)."""

    def __init__(self, site, watch=()):
        self.truth = truthsnap(site.repo)
        self.tree = world_tree(site.repo)
        self.mtimes = input_mtimes(site.repo)
        self.jsonl = jsonl_bytes(site.repo)
        self.gates = len(gate_records(site.repo))
        self.count = sqlite_gate_count(site.repo)
        self.lists = site.listings()
        self.watch = {p: file_state(p) for p in watch}


class Run:
    def __init__(self, proc, obj, before, after, wall):
        self.proc, self.obj, self.before, self.after, self.wall = proc, obj, before, after, wall


# ---- the world under tmp_path: the shared Site plus the round-4 verbs ------------------------------------------------
class StampSite(Site):
    def __init__(self, base):
        super().__init__(base)
        self._modes = []  # (path, mode) to restore in the fixture's finally

    def plant_mode(self, path, mode_text):
        """chmod a path to `mode_text` (octal) and assert the mode took hold; the fixture restores it."""
        if os.geteuid() == 0:
            pytest.skip("running as root: a mode-000 file stays readable, so the planted fault does not hold")
        self._modes.append((path, stat.S_IMODE(os.stat(path).st_mode)))
        os.chmod(path, int(mode_text, 8))
        assert stat.S_IMODE(os.stat(path).st_mode) == int(mode_text, 8), ("the planted mode did not take hold", path)

    def restore_modes(self):
        for path, mode in reversed(self._modes):
            if os.path.lexists(path):
                os.chmod(path, mode)
        self._modes = []


@pytest.fixture
def site(tmp_path):
    s = StampSite(tmp_path)
    try:
        yield s
    finally:
        s.restore_modes()


def common(stage, inputs):
    out = ["--stage", stage]
    for p in inputs:
        out += ["--input", p]
    return out


def inspect_line(model, indep, status, report, h, s, inputs=DEFAULT_INPUTS, stage=STAGE_I):
    """INSPECT(M, A, st, F, h, s) of claims 0.7: the common flags on spec-inspection, then the six inspection flags."""
    return common(stage, inputs) + ["--inspection", "--model", model, "--independent-of", indep, "--status", status,
                                    "--report-file", report, "--expect-input-hash", h, "--expect-input-stamp", s]


def parse_run(p):
    try:
        return parse_one_object(p.stdout)
    except AssertionError as e:
        raise AssertionError(f"{e}; exit {p.returncode}; stderr tail {stderr_text(p)[-300:]!r}") from None


def run_limited(site, cmd, cwd, limit):
    """The shared Site.run_driver's default environment (PATH, HOME, XDG_CACHE_HOME), under a wall-clock limit: a
    driver that blocks (a FIFO opened with no writer) reads red by time-out instead of hanging the suite."""
    assert os.path.isfile(SCRIPT), f"driver missing at {SCRIPT}"
    env = {"PATH": os.environ.get("PATH", "/usr/bin:/bin"), "XDG_CACHE_HOME": site.xdg, "HOME": site.home}
    t0 = time.monotonic()
    try:
        p = subprocess.run(cmd, cwd=cwd or site.cwd, env=env, capture_output=True, timeout=limit)
    except subprocess.TimeoutExpired:
        pytest.fail(f"the driver did not end within {limit} s: it blocked on the report (opened a FIFO?)")
    return p, time.monotonic() - t0


def observed(site, flags, watch=(), slug="acme", repo=None, cwd=None, limit=None):
    """One driver run between two World snapshots; stdout parsed whole (one JSON object)."""
    before = World(site, watch)
    cmd = site.driver_cmd(flags, slug=slug, repo=repo)
    if limit is None:
        p, wall = site.run_driver(cmd, cwd=cwd)
    else:
        p, wall = run_limited(site, cmd, cwd, limit)
    after = World(site, watch)
    return Run(p, parse_run(p), before, after, wall)


def probe(site, inputs=DEFAULT_INPUTS, stage=STAGE_I, slug="acme", repo=None, cwd=None):
    """PROBE (claims 0.7): one --resume-only run on `stage`; returns its (input_hash, input_stamp) = (h, s). The answer
    must be one object with exit 0 and carry input_stamp equal to STAMP, computed here right after the run, and
    input_hash equal to the 0.1 digest (C-GATE-30's predicate on a resume-only object, C-GATE-27 (4a))."""
    p, _ = site.run_driver(site.driver_cmd(common(stage, inputs) + ["--resume-only"], slug=slug, repo=repo), cwd=cwd)
    obj = parse_run(p)
    assert p.returncode == 0 == obj.get("exit"), ("PROBE: the --resume-only run did not answer", p.returncode, obj)
    assert "input_stamp" in obj, ("PROBE: the resume answer carries no input_stamp (R-GATE-02, revision 7)",
                                  sorted(obj))
    digest, rows, stamp = disk_values(site.repo, inputs)
    assert (obj["input_hash"], obj["inputs"], obj["input_stamp"]) == (digest, rows, stamp), (
        "PROBE: input_hash / inputs / input_stamp differ from the test's own digest and STAMP",
        obj["input_hash"], digest, obj["input_stamp"], stamp)
    return obj["input_hash"], obj["input_stamp"]


def start_values(site, case, repo=None, cwd=None):
    """The two values an INSPECT line carries: a PROBE's, or, for a case with `fresh: true`, the digest and STAMP the
    test computes from the disk with no PROBE run. A PROBE makes `.truth/` on a repo that has none, so after a PROBE a
    refusal that opens the ledger leaves no trace in TRUTHSNAP; a fresh case starts with no `.truth/` (asserted), so
    a refusal that makes one reads red (claims 0.7: an absent folder staying absent)."""
    if case.get("fresh"):
        assert not case.get("between"), ("a fresh case has no steps between: they would need a store", case["name"])
        assert not os.path.lexists(site.path(".truth")), "a fresh world holds no .truth/ before the call"
        digest, _, stamp = disk_values(site.repo, DEFAULT_INPUTS)
        return digest, stamp
    return probe(site, repo=repo, cwd=cwd)


def passrow(site):
    """PASSROW(G) of claims 0.7: one pass row on slug acme, stage spec, recorded by the driver itself (checker OK)."""
    p, _ = site.run_driver(site.driver_cmd(common("spec", DEFAULT_INPUTS), checker=OK))
    obj = parse_run(p)
    assert p.returncode == 0 and obj["status"] == "pass" and obj["row_id"] == 1, ("PASSROW did not land", obj)


def inspect_passrow(site, stage=STAGE_I):
    """A pass row on spec-inspection recorded through INSPECT, after a PROBE (C-GATE-27 (4b))."""
    h, s = probe(site, stage=stage)
    path = os.path.join(site.insp, "passrow-report.md")
    write_file(path, "verdict: pass\nreasons: fine\n")
    p, _ = site.run_driver(site.driver_cmd(inspect_line("opus", "fable", "pass", path, h, s, stage=stage)))
    obj = parse_run(p)
    assert p.returncode == 0 and obj["status"] == "pass" and obj["row_id"] is not None, ("INSPECT PASSROW", obj)


# ---- planted changes between a probe and a row call (C-GATE-30 B_f verbs; claims 5 round-4 setup verbs) --------------
def plant(site, step):
    (verb, arg), = step.items()
    if verb == "chmod":
        rel, mode = arg
        site.plant_mode(site.path(rel), mode)
        return
    if verb == "passrow":  # a pass row on spec by the driver itself; with `rm .truth/ledger.db` after it: a stale store
        assert arg is True, step
        passrow(site)
        return
    path = site.path(arg)
    if verb == "append_byte":
        with open(path, "ab") as f:
            f.write(b"!")
    elif verb == "rewrite_same":
        with open(path, "rb") as f:
            data = f.read()
        with open(path, "wb") as f:
            f.write(data)
    elif verb == "utime_restore":
        st = os.stat(path)
        with open(path, "rb") as f:
            data = f.read()
        with open(path, "wb") as f:
            f.write(data)
        os.utime(path, ns=(st.st_atime_ns, st.st_mtime_ns))
    elif verb == "chmod_same":
        os.chmod(path, stat.S_IMODE(os.stat(path).st_mode))
    elif verb == "relink":
        text = os.readlink(path)
        os.unlink(path)
        os.symlink(text, path)
    elif verb == "copy_out_and_back":
        outside = os.path.join(site.base, "outside-" + os.path.basename(arg))
        shutil.copy2(path, outside)  # like `cp -p` (Q19): the modification time travels along
        shutil.copy2(outside, path)
    elif verb == "rm":
        os.remove(path)
    elif verb == "mkdir":
        os.makedirs(path)
    else:
        raise AssertionError(f"unknown planted change: {step}")


def plant_pre(site, step):
    if step.get("passrow"):
        passrow(site)
    else:
        site.apply_setup(step)  # the shared verbs (symlink, ...)


def change_times(site, specs):
    return [(kind, rel, (os.lstat if kind == "lstat" else os.stat)(site.path(rel)).st_ctime_ns) for kind, rel in specs]


class PlantGuard:
    """Change times and modification times right after the probe; `require` after the planted change: a change time
    that should move and did not, or one that should hold and moved, skips the case (it never passes), and a restore
    that did not keep the modification time skips it too (the world is not the one the case names)."""

    def __init__(self, site, case):
        self.site, self.case = site, case
        self.moves = change_times(site, case.get("ctime_moves", []))
        self.holds = change_times(site, case.get("ctime_holds", []))
        self.mtimes = {rel: os.stat(site.path(rel)).st_mtime_ns for rel in case.get("mtime_holds", [])}

    def require(self):
        for (kind, rel, was), (_, _, now) in zip(self.moves, change_times(self.site, [(k, r) for k, r, _ in self.moves])):
            if now == was:
                pytest.skip(f"the planted change did not move st_ctime_ns of {rel} ({kind}) on this file system")
        for (kind, rel, was), (_, _, now) in zip(self.holds, change_times(self.site, [(k, r) for k, r, _ in self.holds])):
            if now != was:
                pytest.skip(f"the planted change also moved st_ctime_ns of {rel} ({kind}): not the world the case names")
        for rel, was in self.mtimes.items():
            if os.stat(self.site.path(rel)).st_mtime_ns != was:
                pytest.skip(f"the planted restore did not keep the modification time of {rel}")


def report_file(site, text, name=None):
    site._n += 1
    path = os.path.join(site.insp, name or f"r4-report{site._n}.md")
    write_file(path, text)
    return path


def missing_report(site):
    site._n += 1
    path = os.path.join(site.insp, f"r4-never-written{site._n}.md")
    assert not os.path.lexists(path)
    return path


# ---- what a run must show ------------------------------------------------------------------------------------------
def nothing_written(site, run, cwd_used=None):
    """A refusal changed nothing: TRUTHSNAP equal (claims 0.7), the record's bytes and the index's gate count equal,
    TREE(G), the input mtimes and the empty folders unchanged, every watched file as it was."""
    b, a = run.before, run.after
    assert a.truth == b.truth, ("TRUTHSNAP changed on a refusal", b.truth, a.truth)
    assert a.jsonl == b.jsonl and a.count == b.count and a.gates == b.gates, ("a refusal wrote the ledger",
                                                                              b.count, a.count)
    assert a.tree == b.tree and a.mtimes == b.mtimes, ("TREE(G) or an input mtime changed", b.tree, a.tree)
    assert a.lists == b.lists, ("a folder outside G changed", b.lists, a.lists)
    assert a.watch == b.watch, ("the driver touched a file it may only read", b.watch, a.watch)
    for d in (site.home, site.xdg) + ((site.cwd,) if cwd_used is None else ()):
        assert os.listdir(d) == [], (d, os.listdir(d))


def expect_refusal(site, run, mode, prefix, inputs, hashed, cwd_used=None):
    """An error object (claims 0.2, 0.7): KS with error, the token, exit 2, no row, nothing written; after token 1 or
    2 `inputs: []` with input_hash and input_stamp null, after tokens 3 to 7 the values found on disk now."""
    obj, p = run.obj, run.proc
    assert p.returncode == 2 == obj["exit"], (p.returncode, obj, stderr_text(p)[-300:])
    assert_ks(obj, mode, error=True)
    assert obj["error"].startswith(prefix), (obj["error"], prefix)
    assert (obj["ok"], obj["skipped"], obj["status"], obj["row_id"], obj["checker"], obj["resume"],
            obj["report_bytes"]) == (False, False, None, None, None, None, None), obj
    if hashed:
        digest, rows, stamp = disk_values(site.repo, inputs)
        assert (obj["input_hash"], obj["inputs"], obj["input_stamp"]) == (digest, rows, stamp), (
            "the object must hold the values found on disk", obj["input_hash"], digest, obj["input_stamp"], stamp)
    else:
        assert (obj["input_hash"], obj["inputs"], obj["input_stamp"]) == (None, [], None), obj
    nothing_written(site, run, cwd_used)


def expect_inspection_row(site, run, status, model, indep, report_text, inputs, h, s, cwd_used=None):
    """One inspection row (C-GATE-16): exit 0 / 1, KS, the probe's hash and stamp (equal to the disk's now), one new
    line in the record and one row in the index, the row the claim names, nothing else touched."""
    obj, p = run.obj, run.proc
    code = 0 if status == "pass" else 1
    assert p.returncode == code == obj["exit"], (p.returncode, code, obj, stderr_text(p)[-300:])
    assert_ks(obj, INSP, error=False)
    digest, rows, stamp = disk_values(site.repo, inputs)
    assert (obj["input_hash"], obj["inputs"], obj["input_stamp"]) == (digest, rows, stamp), (
        obj["input_hash"], digest, obj["input_stamp"], stamp)
    assert (obj["input_hash"], obj["input_stamp"]) == (h, s), ("the row's inputs are not the probe's", h, s)
    assert (obj["mode"], obj["skipped"], obj["status"], obj["ok"], obj["checker"], obj["resume"], obj["slug"],
            obj["stage"]) == (INSP, False, status, status == "pass", None, None, "acme", STAGE_I), obj
    b, a = run.before, run.after
    n_before = b.count or 0
    assert b.gates == n_before, ("the stores disagreed before the run", b.gates, n_before)
    assert (a.gates - b.gates, (a.count or 0) - n_before) == (1, 1), ("rows added (record, index)", a.gates, a.count)
    assert (a.jsonl or b"").count(b"\n") - (b.jsonl or b"").count(b"\n") == 1, "one line per row, of any op"
    assert (a.jsonl or b"").startswith(b.jsonl or b""), "old record bytes rewritten"
    assert_stores_agree(site.repo)
    rec = gate_records(site.repo)[-1][1]
    want_report = "independent_of: " + indep.strip() + "\n" + report_text
    want = {"op": "gate", "id": n_before + 1, "slug": "acme", "stage": STAGE_I, "checker": "inspection",
            "status": status, "input_hash": digest, "model": model.strip(), "report": want_report}
    assert set(rec) == ROW_KEYS, rec
    got = {k: rec[k] for k in want}
    assert got == want, {k: (got[k], want[k]) for k in want if got[k] != want[k]}
    assert json.loads(rec["inputs"]) == rows, rec["inputs"]
    assert obj["row_id"] == rec["id"] == sqlite_gate_rows(site.repo)[-1]["id"], (obj["row_id"], rec["id"])
    assert obj["report_bytes"] == len(want_report.encode("utf-8")), (obj["report_bytes"], len(want_report))
    assert a.tree == b.tree and a.mtimes == b.mtimes and a.lists == b.lists, "TREE(G) or a folder outside G changed"
    assert a.watch == b.watch, ("the driver touched the report file", b.watch, a.watch)
    for d in (site.home, site.xdg) + ((site.cwd,) if cwd_used is None else ()):
        assert os.listdir(d) == [], (d, os.listdir(d))
    return rec


def db_rows_everywhere(path):
    """Rows per ledger kind in an index, read-only; None when no database can be opened there."""
    try:
        con = sqlite3.connect(f"{pathlib.Path(path).as_uri()}?mode=ro", uri=True)
    except sqlite3.Error:
        return None
    try:
        out = {}
        for kind in LEDGER_KINDS:
            try:
                out[kind] = con.execute(f"SELECT COUNT(*) FROM {kind}").fetchone()[0]
            except sqlite3.Error:
                out[kind] = 0
        return out
    except sqlite3.Error:
        return None
    finally:
        con.close()


def expect_answer_wrote_nothing(site, run):
    """A resume answer (C-GATE-27): every .truth/ entry that existed is byte-identical, mode included, none removed; a
    new entry only where .truth/ was absent, and only what ledger.py's own open makes (an index with no row in any
    kind, an empty record, its .gitignore)."""
    b, a = run.before, run.after
    # claims 0.2: an absent ledger.db, or one with no gate table, counts as zero gate rows (ledger.py's own open may
    # make an empty index on a fresh repo; the .truth/ rule below pins what it may hold)
    assert (a.jsonl or b"") == (b.jsonl or b"") and (a.count or 0) == (b.count or 0) and a.gates == b.gates, (
        "an answer wrote the ledger", b.count, a.count)
    if b.truth["exists"]:
        assert a.truth["exists"] and set(b.truth.get("names", [])) <= set(a.truth.get("names", [])), (b.truth, a.truth)
        for n in b.truth.get("names", []):
            bb, aa = b.truth["entries"][n], a.truth["entries"][n]
            assert (aa["bytes"], aa["mode"]) == (bb["bytes"], bb["mode"]), ("an existing .truth entry changed", n)
        if "self" in b.truth:
            assert a.truth == b.truth
        new = set(a.truth.get("names", [])) - set(b.truth.get("names", []))
        assert not new, ("an answer added to an existing .truth/", sorted(new))
    elif a.truth["exists"]:
        names = set(a.truth.get("names", []))
        assert names <= LEDGER_NAMES, ("an answer made more than ledger.py's own open", sorted(names))
        if "ledger.jsonl" in names:
            assert a.truth["entries"]["ledger.jsonl"]["bytes"] == b"", "an answer wrote a record line"
        if "ledger.db" in names:
            counts = db_rows_everywhere(db_path(site.repo))
            assert counts is not None and not any(counts.values()), ("an answer filled the index", counts)
    assert a.tree == b.tree and a.mtimes == b.mtimes and a.lists == b.lists, "TREE(G) or a folder outside G changed"
    for d in (site.cwd, site.home, site.xdg):
        assert os.listdir(d) == [], (d, os.listdir(d))


def expect_answer(site, run, stage, oracle, inputs=DEFAULT_INPUTS, slug="acme"):
    """A resume answer (C-GATE-27 round 4): KS + input_stamp == STAMP, exit 0 hit or miss, `resume` equal key for key
    to ledger.py's answer on a copy taken right before the run (R17), `skipped` = its skip, `ok` = `skipped`."""
    obj, p = run.obj, run.proc
    assert oracle is not None, "ledger.py resume gave no answer on the copy"
    assert p.returncode == 0 == obj["exit"], (p.returncode, obj, stderr_text(p)[-300:])
    assert_ks(obj, RO, error=False)
    digest, rows, stamp = disk_values(site.repo, inputs)
    assert (obj["input_hash"], obj["inputs"], obj["input_stamp"]) == (digest, rows, stamp), (
        obj["input_hash"], digest, obj["input_stamp"], stamp)
    assert obj["resume"] == oracle, (obj["resume"], oracle)
    assert obj["skipped"] is oracle["skip"] and obj["ok"] is obj["skipped"], (obj["skipped"], obj["ok"], oracle)
    assert (obj["status"], obj["row_id"], obj["checker"], obj["report_bytes"]) == (None, None, None, None), obj
    assert (obj["slug"], obj["stage"], obj["mode"]) == (slug, stage, RO), obj
    expect_answer_wrote_nothing(site, run)


# ---- the lane's descriptors ------------------------------------------------------------------------------------------
CASE_KEYS = {
    "C-GATE-30": {"name", "why", "today", "red_reason", "pre", "inputs", "probe_inputs", "between", "ctime_moves",
                  "ctime_holds", "mtime_holds", "row", "expect", "mode", "probe", "skip_if_root"},
    "C-GATE-16": {"name", "why", "today", "red_reason", "model", "independent_of", "status", "report", "expect",
                  "skip_if_root", "fresh", "between"},
    "C-GATE-17": {"name", "why", "today", "red_reason", "model", "independent_of", "status", "expect", "report",
                  "between", "skip_if_root", "fresh"},
    "C-GATE-27": {"name", "why", "today", "red_reason", "stage", "setup", "expect", "skip_if_root"},
}
EXPECT_KEYS = {
    "C-GATE-30": {"outcome", "exit", "error_prefix", "hashed", "hash_vs_probe", "stamp_vs_probe", "resume_after_skipped",
                  "no_index_after"},
    "C-GATE-16": {"outcome", "exit", "error_prefix", "detail_is_report_path", "detail_non_empty", "report_first_line",
                  "report_equals", "report_bytes"},
    "C-GATE-27": {"outcome", "exit", "skipped", "ok", "resume_reason", "error_prefix", "hashed", "detail_holds",
                  "no_index_after", "record_holds_pass_line"},
}
ROW_RECIPE_KEYS = {"model", "independent_of", "status", "report", "body", "expect_hash", "expect_stamp"}
REPORT_RECIPE_KEYS = {"first_line", "body", "text", "dir", "link_to_dir", "fifo", "missing", "chmod", "link_to_file",
                      "relative", "decoy"}


# How many cases each descriptor holds, as the claim's Check lists them. An empty `parametrize` list SKIPS the test
# without a word, so a descriptor that lost its cases (or one of them) must read red here, never skip.
R4_COUNT = {"C-GATE-30": 21, "C-GATE-16": 19, "C-GATE-17": 14, "C-GATE-27": 10}


def r4_cases(cid):
    """`round4_cases` of the lane's descriptor for `cid`, each checked for the keys a reader here reads (a key nobody
    reads would pass for nothing), a non-empty `why`, and a colour (RED carries its `red_reason`)."""
    doc = fixture(cid if cid == "C-GATE-30" else f"{cid}.stamp")
    assert doc["claim"] == cid and doc.get("why"), (cid, doc.get("claim"))
    cases = doc["round4_cases"]
    names = [c["name"] for c in cases]
    assert len(names) == len(set(names)), names
    assert len(cases) == R4_COUNT[cid], (cid, len(cases), "a case lost or added: change R4_COUNT and the claim's Check together")
    for c in cases:
        assert set(c) <= CASE_KEYS[cid], (cid, c["name"], sorted(set(c) - CASE_KEYS[cid]))
        assert c.get("why"), (cid, c["name"], "every case carries a non-empty why")
        assert c.get("today") in COLOURS and (c["today"] == "RED") is bool(c.get("red_reason")), (cid, c["name"])
        if cid in EXPECT_KEYS:
            assert set(c["expect"]) <= EXPECT_KEYS[cid], (cid, c["name"], sorted(set(c["expect"]) - EXPECT_KEYS[cid]))
        if cid == "C-GATE-30":
            # the C-GATE-30 test reads `hash_vs_probe` and `stamp_vs_probe` only when a case carries them, so a case
            # that names a hashed answer (a row, or a refusal after the hash) must carry both: a key left out would
            # pass for nothing, and a pair on a null answer would pin a value that does not exist
            hashed_answer = c["expect"]["outcome"] == "row" or bool(c["expect"].get("hashed"))
            both = {"hash_vs_probe", "stamp_vs_probe"} <= set(c["expect"])
            assert hashed_answer == both, (c["name"], "a hashed answer pins both values against the probe's", sorted(c["expect"]))
        if "row" in c:
            assert set(c["row"]) <= ROW_RECIPE_KEYS, (c["name"], sorted(set(c["row"]) - ROW_RECIPE_KEYS))
        if cid == "C-GATE-16":
            assert set(c["report"]) <= REPORT_RECIPE_KEYS, (c["name"], sorted(set(c["report"]) - REPORT_RECIPE_KEYS))
        if c.get("fresh"):  # a world with no `.truth/` shows a refusal that makes one: a refusal case, and no steps
            want = c["expect"]["outcome"] == "error" if cid == "C-GATE-16" else c["expect"] == "same_model"
            assert cid in ("C-GATE-16", "C-GATE-17") and want and not c.get("between"), (cid, c["name"])
    return cases


def skip_as_root(case):
    if case.get("skip_if_root") and os.geteuid() == 0:
        pytest.skip("running as root: a mode-000 file stays readable, so the planted fault does not hold")


# ==== self-checks of the oracles and helpers (no driver run) ===========================================================
def test_C_GATE_30_stamp_oracle_self_check_tells_each_planted_world_apart(tmp_path):
    """@claim C-GATE-30 — GREEN-TODAY: oracle self-check only (no driver run); it sits beside the driver cases below.

    On a fresh G each planted change of the fixture moves STAMP while the bytes stay (or change, for append_byte), so
    every change case can say NO; and each change defeats the fault its case names: a stamp built from st_mtime_ns
    (M68) stays equal after utime_restore, chmod_same and copy_out_and_back, a stamp that reads os.stat twice (M69)
    stays equal after relink, one that reads os.lstat twice stays equal after a chmod of a link's target, and a stamp
    text without the final newline or with one value per entry (M70b) differs from STAMP itself (null-oracle)."""
    def fresh(name):
        s = StampSite(tmp_path / name)
        s.apply_setup({"symlink": "docs/link.md", "target": "acme-spec.md"})
        return s

    def variants(repo, names):
        root = os.path.abspath(repo)
        out = {}
        for label, pick in (("mtime", lambda n: (os.lstat(n).st_mtime_ns, os.stat(n).st_mtime_ns)),
                            ("stat_twice", lambda n: (os.stat(n).st_ctime_ns, os.stat(n).st_ctime_ns)),
                            ("lstat_twice", lambda n: (os.lstat(n).st_ctime_ns, os.lstat(n).st_ctime_ns))):
            text = "".join(f"{a}\n{b}\n" for a, b in (pick(os.path.join(root, n)) for n in names))
            out[label] = hashlib.sha256(text.encode()).hexdigest()
        return out

    worlds = [("append_byte", "docs/acme-spec.md", ["docs/acme-spec.md", "docs/acme-design.md"], False, None),
              ("rewrite_same", "docs/acme-spec.md", ["docs/acme-spec.md", "docs/acme-design.md"], True, None),
              ("utime_restore", "docs/acme-spec.md", ["docs/acme-spec.md", "docs/acme-design.md"], True, "mtime"),
              ("chmod_same", "docs/acme-spec.md", ["docs/acme-spec.md", "docs/acme-design.md"], True, "mtime"),
              ("copy_out_and_back", "docs/acme-spec.md", ["docs/acme-spec.md", "docs/acme-design.md"], True, "mtime"),
              ("relink", "docs/link.md", ["docs/link.md", "docs/acme-design.md"], True, "stat_twice"),
              ("chmod_same", "docs/acme-spec.md", ["docs/link.md", "docs/acme-design.md"], True, "lstat_twice")]
    for i, (verb, rel, inputs, same_bytes, fooled) in enumerate(worlds):
        s = fresh(f"w{i}")
        digest0, rows0, stamp0 = disk_values(s.repo, inputs)
        fake0 = variants(s.repo, [r["path"] for r in rows0])
        plant(s, {verb: rel})
        digest1, rows1, stamp1 = disk_values(s.repo, inputs)
        fake1 = variants(s.repo, [r["path"] for r in rows1])
        if stamp1 == stamp0:
            pytest.skip(f"{verb}: this file system did not move a change time (the driver cases skip the same way)")
        assert (digest1 == digest0) is same_bytes, (verb, digest0, digest1)
        if fooled is not None:
            assert fake1[fooled] == fake0[fooled], (verb, fooled, "the case could not tell this fault from the truth")
    # null-oracle (M70b): the stamp's text without the final newline, or with one value per entry, is another digest
    s = fresh("text")
    names = ["docs/acme-design.md", "docs/acme-spec.md"]
    full = [os.path.join(s.repo, n) for n in names]
    pairs = [(os.lstat(f).st_ctime_ns, os.stat(f).st_ctime_ns) for f in full]
    exact = "".join(f"{a}\n{b}\n" for a, b in pairs)
    assert hashlib.sha256(exact.encode()).hexdigest() == stamp_of(s.repo, names)
    for wrong in (exact[:-1], "".join(f"{a}\n" for a, _ in pairs), "".join(f"{a}{b}\n" for a, b in pairs)):
        assert hashlib.sha256(wrong.encode()).hexdigest() != stamp_of(s.repo, names), wrong


def test_C_GATE_30_assert_ks_and_truthsnap_self_check_say_no():
    """@claim C-GATE-30 — GREEN-TODAY: helper self-check only (no driver run); it sits beside the driver cases below.

    assert_ks passes a well-formed inspection row, resume answer and error object, and raises on each violation the
    claims name: input_stamp missing from a resume-only or inspection object, input_stamp present in checker mode,
    a stamp that is no 64-hex text, a stamp beside a null hash or a null stamp beside a hash, an extra key, an error
    object without `error`. TRUTHSNAP reads a new inode with the same bytes, a moved mtime, a new name and a chmod as
    a change, so `TRUTHSNAP equal` can say no."""
    stamp = "c" * 64
    row = {"ok": True, "exit": 0, "slug": "acme", "stage": STAGE_I, "mode": INSP, "skipped": False, "status": "pass",
           "row_id": 1, "input_hash": "a" * 64, "inputs": [{"path": "docs/a.md", "sha256": "b" * 64}], "checker": None,
           "resume": None, "report_bytes": 22, "input_stamp": stamp}
    answer = dict(row, mode=RO, ok=False, status=None, row_id=None, report_bytes=None,
                  resume={"skip": False, "reason": "no gate yet", "input_hash": "a" * 64})
    error = dict(row, ok=False, exit=2, status=None, row_id=None, report_bytes=None, error="inputs_changed: docs/a.md")
    checker = {k: v for k, v in dict(row, mode="checker", checker=None, resume=None).items() if k != "input_stamp"}
    assert_ks(row, INSP, error=False)
    assert_ks(answer, RO, error=False)
    assert_ks(error, INSP, error=True)
    assert_ks(checker, "checker", error=False)
    bad = [(dict((k, v) for k, v in row.items() if k != "input_stamp"), INSP, False),
           (dict((k, v) for k, v in answer.items() if k != "input_stamp"), RO, False),
           (dict(checker, input_stamp=stamp), "checker", False),
           (dict(row, input_stamp="C" * 64), INSP, False),
           (dict(row, input_stamp=stamp[:-1]), INSP, False),
           (dict(row, input_hash=None, inputs=[]), INSP, False),
           (dict(error, input_stamp=None), INSP, True),
           (dict(row, extra=1), INSP, False),
           (dict((k, v) for k, v in error.items() if k != "error"), INSP, True),
           (dict(row, mode=RO), INSP, False)]
    for obj, mode, err in bad:
        with pytest.raises(AssertionError):
            assert_ks(obj, mode, err)

    import tempfile
    with tempfile.TemporaryDirectory() as d:
        t = os.path.join(d, ".truth")
        os.makedirs(t)
        write_file(os.path.join(t, "ledger.jsonl"), "{}\n")
        snap = truthsnap(d)
        assert truthsnap(d) == snap
        p = os.path.join(t, "ledger.jsonl")
        for change in (lambda: os.utime(p, ns=(1, 1)),
                       lambda: (os.remove(p), write_file(p, "{}\n")),
                       lambda: write_file(os.path.join(t, "ledger.db"), ""),
                       lambda: os.chmod(p, 0o600)):
            before = truthsnap(d)
            change()
            assert truthsnap(d) != before, "TRUTHSNAP did not see a planted change"
    with tempfile.TemporaryDirectory() as d:
        assert truthsnap(d) == {"exists": False}


# ==== C-GATE-30 ========================================================================================================
@pytest.mark.parametrize("case", r4_cases("C-GATE-30"), ids=case_ids)
def test_C_GATE_30_inspection_row_lands_only_on_the_probe_bytes_and_stamp(site, case):
    """@claim C-GATE-30 — every resume-only and inspection object carries input_stamp = STAMP (null exactly when
    input_hash is); an inspection row lands only when the inputs on disk give the probe's input_hash AND input_stamp;
    otherwise token 7 `inputs_changed` (after tokens 1 to 6): exit 2, no row, TRUTHSNAP equal, key set K13 + error +
    input_stamp, the object holding the values found on disk, never the values sent. Equal bytes never excuse a moved
    stamp (J-1). The probe and the planted change follow the case; the expected digest and STAMP are computed here
    from the disk after the run (R17), and a planted change that moved no change time skips the case."""
    skip_as_root(case)
    exp, inputs, mode = case["expect"], case.get("inputs", DEFAULT_INPUTS), case.get("mode", INSP)
    for step in case["pre"]:
        plant_pre(site, step)
    h = s = None
    if case.get("probe", True):
        h, s = probe(site, case.get("probe_inputs", inputs))
    guard = PlantGuard(site, case)
    for step in case["between"]:
        plant(site, step)
    guard.require()
    if mode == RO:
        run = observed(site, common(STAGE_I, inputs) + ["--resume-only"])
    else:
        row = case["row"]
        if row["report"] == "missing":
            report, text = missing_report(site), None
        else:
            text = f"verdict: {row['status']}\n" + row["body"]  # REPORT(st, body)
            report = report_file(site, text)
        sent_h = HASH0 if row["expect_hash"] == "HASH0" else h
        sent_s = HASH0 if row["expect_stamp"] == "HASH0" else s
        flags = inspect_line(row["model"], row["independent_of"], row["status"], report, sent_h, sent_s, inputs)
        run = observed(site, flags, watch=[report])
    if exp["outcome"] == "row":
        assert exp["exit"] == (0 if row["status"] == "pass" else 1), "fixture exit disagrees with the status"
        expect_inspection_row(site, run, row["status"], row["model"], row["independent_of"], text, inputs, h, s)
    else:
        assert exp["outcome"] == "error" and exp["exit"] == 2, exp
        expect_refusal(site, run, mode, exp["error_prefix"], inputs, exp["hashed"])
        if exp.get("no_index_after"):
            assert not os.path.lexists(db_path(site.repo)), "a refusal created .truth/ledger.db"
    if "hash_vs_probe" in exp:
        assert (run.obj["input_hash"] == h) is (exp["hash_vs_probe"] == "equal"), (run.obj["input_hash"], h)
    if "stamp_vs_probe" in exp:
        assert (run.obj["input_stamp"] == s) is (exp["stamp_vs_probe"] == "equal"), (run.obj["input_stamp"], s)
    if "resume_after_skipped" in exp:
        oracle = resume_on(take_copy(site), "acme", STAGE_I, inputs, site.repo)
        after = observed(site, common(STAGE_I, inputs) + ["--resume-only"])
        expect_answer(site, after, STAGE_I, oracle, inputs)
        assert after.obj["skipped"] is exp["resume_after_skipped"], after.obj


# ==== C-GATE-16 round 4 ================================================================================================
def build_report16(site, recipe):
    """The report F of a C-GATE-16 round-4 case: (the --report-file value passed, F's text as the claim reads it or
    None, the paths whose state must read the same after the run)."""
    site._n += 1
    base = os.path.join(site.insp, f"r4-report{site._n}")
    if recipe.get("missing"):
        assert not os.path.lexists(base + ".md")
        return base + ".md", None, [base + ".md"]
    if recipe.get("dir"):
        return mkdir(base + ".d"), None, [base + ".d"]
    if recipe.get("link_to_dir"):
        d = mkdir(base + ".d")
        os.symlink(d, base + ".link")
        return base + ".link", None, [base + ".link", d]
    if recipe.get("fifo"):
        os.mkfifo(base + ".fifo")
        assert stat.S_ISFIFO(os.lstat(base + ".fifo").st_mode), "the planted FIFO is not a FIFO"
        return base + ".fifo", None, [base + ".fifo"]
    text = recipe["text"] if "text" in recipe else recipe["first_line"] + "\n" + recipe["body"]
    if "relative" in recipe:  # H-8: one file in the working folder (the repo's parent), a decoy in the repo
        rel = recipe["relative"]
        here, decoy = os.path.join(site.base, rel), os.path.join(site.repo, rel)
        write_file(here, text)
        write_file(decoy, recipe["decoy"])
        assert recipe["decoy"] != text
        return rel, text, [here, decoy]
    path = base + ".md"
    write_file(path, text)
    if recipe.get("link_to_file"):
        os.symlink(path, base + ".link")
        return base + ".link", text, [base + ".link", path]
    if "chmod" in recipe:
        site.plant_mode(path, recipe["chmod"])
    return path, text, [path]


# Retire commit (round 5), claims round-5 rows `test_C_GATE_16_r4_inspect_report_rules` (case 4e_empty_report_records,
# R-GATE-07 K-7: an empty report refuses as report_unreadable, C-GATE-16 (5e)), `test_C_GATE_16_r4_carry_locked_...` and
# `test_C_GATE_17_r4_carry_locked_...` (K-7: a report that states no verdict lands no row; the round-5 carry re-runs
# each with a stating report, C-GATE-16 (5p), test_gate_phase_r5_report.py). The cases stay in their fixtures, where the
# round-5 lane reads them.
R5_RETIRED = {
    ("C-GATE-16", "round4_cases"): ("4e_empty_report_records",),
    ("C-GATE-16", "cases"): ("a_fail_verdict_recorded_as_given", "b_pass_verdict", "d_report_file_empty",
                             "e_model_stripped", "f_text_never_decides", "i_independent_of_trimmed",
                             "j_case_kept_independent_of_trimmed", "k_spec_r_gate_07_line_on_spec_inspection",
                             "c4_missing_report_behind_a_passing_inspection",
                             "l_report_bytes_verbatim_crlf_and_invalid_utf8", "m_report_over_64k_is_kept_whole",
                             "n_leading_bom_is_kept", "o_report_file_inside_the_repo",
                             "p_tab_and_newline_names_are_trimmed_in_the_row"),
    ("C-GATE-17", "cases"): ("known_good_different_models", "kg2_inner_space_is_another_name"),
}


def kept(cid, key, found):
    """`found` less the round-5 retired names of (cid, key), each of which must be there, so a rename shows."""
    names = {c["name"] for c in found}
    assert set(R5_RETIRED[(cid, key)]) <= names, sorted(set(R5_RETIRED[(cid, key)]) - names)
    return [c for c in found if c["name"] not in R5_RETIRED[(cid, key)]]


@pytest.mark.parametrize("case", kept("C-GATE-16", "round4_cases", r4_cases("C-GATE-16")), ids=case_ids)
def test_C_GATE_16_r4_inspect_report_rules(site, case):
    """@claim C-GATE-16 — round 4: INSPECT(M, A, st, F, h, s) (six flags, spec-inspection, h and s from a PROBE) with
    names that pass token 3 lands one row (checker inspection, model M.strip(), report `independent_of: ` + A.strip()
    + a newline + F's text verbatim) and prints K13 + input_stamp with input_hash == h and input_stamp == s == STAMP;
    token 4 report_unreadable (exit 2, no row, TRUTHSNAP equal, the detail = the path passed) for a missing F, an F
    that is no regular file after following links (a folder, a link to one, a FIFO: refused before any open, under a
    2.5 s limit), an F the driver cannot read, and (J-4) an F whose first line reads `verdict: ` + the other status;
    the other verdict on line 2, an empty F and a link to a regular F record; a relative --report-file resolves
    against the driver's working folder, never --repo (H-8). F reads the same after every run."""
    skip_as_root(case)
    exp, recipe, status = case["expect"], case["report"], case["status"]
    cwd = repo_arg = None
    if "relative" in recipe:
        cwd, repo_arg = site.base, os.path.relpath(site.repo, site.base)
        assert not os.path.isabs(repo_arg) and os.path.join(cwd, repo_arg) == site.repo
    h, s = start_values(site, case, repo_arg, cwd)
    for step in case.get("between", []):
        plant(site, step)
    report, text, watch = build_report16(site, recipe)
    flags = inspect_line(case["model"], case["independent_of"], status, report, h, s)
    run = observed(site, flags, watch=watch, repo=repo_arg, cwd=cwd, limit=FIFO_LIMIT if recipe.get("fifo") else None)
    if case.get("fresh"):
        assert run.before.truth == {"exists": False}, ("a fresh case starts with no .truth/", run.before.truth)
    if exp["outcome"] == "row":
        assert exp["exit"] == (0 if status == "pass" else 1), "fixture exit disagrees with the status"
        rec = expect_inspection_row(site, run, status, case["model"], case["independent_of"], text, DEFAULT_INPUTS, h, s,
                                    cwd_used=cwd)
        if "report_first_line" in exp:
            assert rec["report"].split("\n", 1)[0] == exp["report_first_line"], rec["report"][:120]
        if "report_equals" in exp:
            assert rec["report"] == exp["report_equals"], rec["report"][:120]
        if "report_bytes" in exp:
            assert run.obj["report_bytes"] == exp["report_bytes"], run.obj["report_bytes"]
    else:
        assert exp["outcome"] == "error" and exp["exit"] == 2, exp
        expect_refusal(site, run, INSP, exp["error_prefix"], DEFAULT_INPUTS, hashed=True, cwd_used=cwd)
        assert (run.obj["input_hash"], run.obj["input_stamp"]) == (h, s), "token 4 after the hash: the probe's values"
        detail = run.obj["error"][len(exp["error_prefix"]):]
        # exactly one detail rule per refusal case (a case that names neither would pin no detail at all): the path
        # as passed where the claims pin it (a missing, non-regular or unreadable F, rounds 1 to 3), free non-empty
        # text for the J-4 refusal, whose detail the spec and the claims leave open
        assert bool(exp.get("detail_is_report_path")) != bool(exp.get("detail_non_empty")), exp
        if exp.get("detail_is_report_path"):
            assert detail == report, (run.obj["error"], report)
        else:
            assert detail.strip() != "", ("the J-4 refusal names no detail", run.obj["error"])


# ==== C-GATE-17 round 4 ================================================================================================
@pytest.mark.parametrize("case", r4_cases("C-GATE-17"), ids=case_ids)
def test_C_GATE_17_r4_a_name_inside_the_other_is_the_same_model(site, case):
    """@claim C-GATE-17 — round 4 (J-6): token 3 same_model also refuses when one trimmed, case-folded name contains
    the other, in either direction (an infix included): exit 2, no row, TRUTHSNAP equal, the detail names the model,
    input_hash, inputs and input_stamp filled with the values on disk; names that share letters without containing
    each other (`opal`, `fable`, `op us` against `opus`) each land one row. Order: same_model comes before a missing
    report (token 4) and after an unreadable input (token 2)."""
    skip_as_root(case)
    h, s = start_values(site, case)
    for step in case.get("between", []):
        plant(site, step)
    status = case["status"]
    if case.get("report") == "missing":
        report, text = missing_report(site), None
    else:
        text = f"verdict: {status}\nreasons: the model read the spec\n"
        report = report_file(site, text)
    run = observed(site, inspect_line(case["model"], case["independent_of"], status, report, h, s), watch=[report])
    if case.get("fresh"):
        assert run.before.truth == {"exists": False}, ("a fresh case starts with no .truth/", run.before.truth)
    want = case["expect"]
    if want == "row":
        expect_inspection_row(site, run, status, case["model"], case["independent_of"], text, DEFAULT_INPUTS, h, s)
    elif want == "same_model":
        expect_refusal(site, run, INSP, "same_model: ", DEFAULT_INPUTS, hashed=True)
        detail = run.obj["error"][len("same_model: "):]
        # "the detail names the model": which of the two names a refusal prints when one holds the other is the
        # driver's choice (a pair is two names for one model), so either trimmed name counts; an empty detail never
        names = (case["model"].strip().casefold(), case["independent_of"].strip().casefold())
        assert any(n and n in detail.casefold() for n in names), ("the detail names neither name", detail, names)
        assert (run.obj["input_hash"], run.obj["input_stamp"]) == (h, s), "token 3 after the hash: the probe's values"
    else:
        assert want == "input_unreadable", want
        expect_refusal(site, run, INSP, "input_unreadable", DEFAULT_INPUTS, hashed=False)


# ==== C-GATE-27 round 4 ================================================================================================
def setup27(site, step):
    (verb, arg), = step.items()
    if verb == "inspect_passrow":
        inspect_passrow(site)
    elif verb == "rm":
        os.remove(site.path(arg))
    elif verb == "ledger_rebuild":
        p = ledger_cli(site.repo, ["rebuild"], slug=None)
        assert p.returncode == 0, ("ledger.py rebuild", p.returncode, stderr_text(p)[-300:])
    elif verb == "chmod":
        rel, mode = arg
        site.plant_mode(site.path(rel), mode)
    elif verb == "db_text":
        with open(db_path(site.repo), "w", encoding="utf-8") as f:
            f.write(arg)
    else:
        site.apply_setup(step)  # the shared verbs: ledger_gate, mkdir, append_fake_gate_line


@pytest.mark.parametrize("case", r4_cases("C-GATE-27"), ids=case_ids)
def test_C_GATE_27_r4_resume_answer_carries_the_stamp_and_refuses_stores_out_of_step(site, case):
    """@claim C-GATE-27 — round 4: a resume answer (hit or miss) prints K13 + input_stamp == STAMP, exit 0, `resume`
    equal to ledger.py's own answer on a copy (R17), nothing written; a resume-only run meets tokens 1, 2, 5 and 6
    before it answers: a record and an index out of step (a fresh clone: record present, index absent; a record-only
    line; an index that holds no database) end as ledger_stale, an unreadable input as input_unreadable, each with
    exit 2, KS + error, resume null and TRUTHSNAP equal, so no index is created for the answer's sake; after
    `ledger.py rebuild` the same run answers skipped true."""
    skip_as_root(case)
    for step in case["setup"]:
        setup27(site, step)
    stage, exp = case["stage"], case["expect"]
    if exp.get("record_holds_pass_line"):
        recs = [r for _, r in gate_records(site.repo) if (r["slug"], r["stage"], r["status"]) == ("acme", stage, "pass")]
        assert recs, "setup: the record holds no pass line for this stage before the run"
    listing = sorted(os.listdir(site.path(".truth"))) if os.path.isdir(site.path(".truth")) else None
    if exp["outcome"] == "answer":
        oracle = resume_on(take_copy(site), "acme", stage, DEFAULT_INPUTS, site.repo)
        run = observed(site, common(stage, DEFAULT_INPUTS) + ["--resume-only"])
        expect_answer(site, run, stage, oracle)
        assert (run.obj["skipped"], run.obj["ok"]) == (exp["skipped"], exp["ok"]), run.obj
        assert oracle["reason"] == exp["resume_reason"], oracle
    else:
        run = observed(site, common(stage, DEFAULT_INPUTS) + ["--resume-only"])
        assert exp["outcome"] == "error" and exp["exit"] == 2, exp
        expect_refusal(site, run, RO, exp["error_prefix"], DEFAULT_INPUTS, exp["hashed"])
        for word in exp.get("detail_holds", []):
            assert word in run.obj["error"], (word, run.obj["error"])
        if exp.get("no_index_after"):
            assert not os.path.lexists(db_path(site.repo)), "the refusal created an index"
        now = sorted(os.listdir(site.path(".truth"))) if os.path.isdir(site.path(".truth")) else None
        assert now == listing, (listing, now)


# ==== the carry (claims 0.7): the locked cases of C-GATE-16, C-GATE-17, C-GATE-27 in the round-4 shape =============
R4_SUPERSEDED = {  # header table, round 4: revision 7 refuses what these assert; a round-4 case here carries the claim
    "C-GATE-16": {"g_status_fail_text_says_pass": "J-4: C-GATE-16 4d_fail_status_first_line_verdict_pass",
                  "h_status_pass_text_says_fail": "J-4: C-GATE-16 4d_pass_status_first_line_verdict_fail"},
    "C-GATE-17": {"kg3_longer_name_is_another_name": "J-6: C-GATE-17 4a_opus_against_opus_4"},
}
CARRY_EXPECT = {"exit", "ok", "status", "skipped", "rows_added", "row_id", "checker_null", "row_checker", "row_model",
                "report_equals", "report_bytes", "report_first_line", "error_prefix", "error_detail_is_report_path",
                "error_names_model", "jsonl_absent", "ledger_bytes_unchanged", "oracle_skip_before",
                "jsonl_is_empty_dir", "sentinel", "mode"}
CARRY_REFUSAL_EXPECT = {"exit", "stdout_empty", "rows_added", "truth_dir", "stderr_contains", "sentinel"}
# The locked cases each carry reads (after the retired and the superseded). A descriptor that lost one, or came to
# read as an empty list, must fail here: an empty `parametrize` list skips its test without a word.
CARRY_COUNT = {("C-GATE-16", "cases"): 17, ("C-GATE-17", "cases"): 12, ("C-GATE-17", "refusal_cases"): 2}
CARRY27_COUNT = 17


def carry_cases(cid, key="cases"):
    """The locked inspection cases of `cid` (its round-1/2 descriptor and its round-3 `.inspection` descriptor, read as
    they are), less those a round-3 lane retired and those revision 7 supersedes (R4_SUPERSEDED, whose names must
    exist there, so a rename shows)."""
    docs = [fixture(cid), fixture(f"{cid}.inspection")] if key == "cases" else [fixture(f"{cid}.inspection")]
    out = []
    for doc in docs:
        assert doc["claim"] == cid, doc["claim"]
        out += [c for c in doc.get(key, []) if "superseded" not in c]
    names = {c["name"] for c in out}
    if key == "cases":
        assert set(R4_SUPERSEDED[cid]) <= names, sorted(set(R4_SUPERSEDED[cid]) - names)
    out = [c for c in out if c["name"] not in R4_SUPERSEDED[cid]]
    assert len(out) == CARRY_COUNT[(cid, key)], (cid, key, len(out), "a locked case lost or added: change CARRY_COUNT")
    for c in out:
        assert c["inspection"] is not None and c["checker"] is None, c["name"]
        allowed = CARRY_REFUSAL_EXPECT if key == "refusal_cases" else CARRY_EXPECT
        assert set(c["expect"]) <= allowed, (c["name"], sorted(set(c["expect"]) - allowed))
    return out


def carried_report(site, insp):
    """F of a locked inspection descriptor (the shapes the round-3 lane reads): (path passed, F's text as the claim
    reads it, the paths whose state must hold)."""
    site._n += 1
    base = os.path.join(site.insp, f"carry{site._n}")
    if "report_in_repo" in insp:
        path = site.path(insp["report_in_repo"])
        with open(path, "rb") as f:
            raw = f.read()
        assert raw == insp["report_text"].encode("utf-8"), "the case's setup must write report_in_repo"
        return path, raw.decode("utf-8", "replace"), [path]
    if insp.get("report_dir"):
        return mkdir(base + ".d"), None, [base + ".d"]
    if "report_path" in insp:
        path = site.path(insp["report_path"])
        assert not os.path.lexists(path)
        return path, None, [path]
    if insp.get("report_missing"):
        return base + ".missing", None, [base + ".missing"]
    if "report_hex" in insp:
        raw = bytes.fromhex(insp["report_hex"])
    elif "report_repeat" in insp:
        r = insp["report_repeat"]
        raw = (r["head"] + r["unit"] * r["times"] + r["tail"]).encode("utf-8")
    else:
        raw = (insp.get("report_text") or "").encode("utf-8")
    path = base + ".bin"
    with open(path, "wb") as f:
        f.write(raw)
    if "report_mode" in insp:
        site.plant_mode(path, insp["report_mode"])
    return path, raw.decode("utf-8", "replace"), [path]


def carry_line(site, case):
    """Prepare one locked inspection case in the round-4 shape: a PROBE on spec-inspection first (fresh G; no locked
    setup touches an input, which is asserted below), then the case's setup (a ledger_gate row on the case's own
    stage moves to spec-inspection with it), its inspection pre-runs as INSPECT row calls, and the row call's flags
    (INSPECT plus the case's other flags, such as --force)."""
    flags = case["flags"]
    inputs, old_stage = flag_inputs(flags), flag_value(flags, "--stage")
    extra, i = [], 0
    while i < len(flags):
        if flags[i] in ("--stage", "--input"):
            i += 2
            continue
        extra.append(flags[i])
        i += 1
    h, s = probe(site, inputs)
    for step in case.get("setup", []):
        if "ledger_gate" in step and step["ledger_gate"]["stage"] == old_stage:
            step = {"ledger_gate": dict(step["ledger_gate"], stage=STAGE_I)}
        site.apply_setup(step)
    for pre in case.get("pre_runs", []):
        insp = pre["inspection"]
        path, _, _ = carried_report(site, insp)
        p, _ = site.run_driver(site.driver_cmd(inspect_line(insp["model"], insp["independent_of"], insp["status"],
                                                            path, h, s, inputs)))
        obj = parse_run(p)
        assert p.returncode == (0 if insp["status"] == "pass" else 1) and obj["row_id"] is not None, ("pre-run", obj)
    digest, _, stamp = disk_values(site.repo, inputs)
    assert (digest, stamp) == (h, s), "a setup step touched an input: the probe no longer names the bytes on disk"
    pre_resume = resume_on(take_copy(site), "acme", STAGE_I, inputs, site.repo)
    insp = case["inspection"]
    report, text, watch = carried_report(site, insp)
    line = inspect_line(insp["model"], insp["independent_of"], insp["status"], report, h, s, inputs) + extra
    return line, inputs, h, s, pre_resume, report, text, watch


def check_carried(site, run, case, inputs, h, s, pre_resume, report, text):
    """The locked case's expectations, each read here (claims 0.6 house keys), on the round-4 object: KS, mode
    inspection, resume null, and the stamp rule."""
    exp, obj, p, insp = case["expect"], run.obj, run.proc, case["inspection"]
    with_error = "error_prefix" in exp
    adds = exp["rows_added"]
    assert p.returncode == exp["exit"] == obj["exit"], (p.returncode, exp["exit"], obj, stderr_text(p)[-300:])
    assert_ks(obj, INSP, error=with_error)
    assert (obj["ok"], obj["status"], obj["skipped"], obj["mode"]) == (exp["ok"], exp["status"], exp["skipped"],
                                                                       exp.get("mode", INSP)), obj
    assert obj["checker"] is None and obj["resume"] is None, ("an inspection never asks resume", obj)
    b, a = run.before, run.after
    n_before = b.count or 0
    assert (a.gates - b.gates, (a.count or 0) - n_before) == (adds, adds), ("rows added", a.gates, a.count)
    assert (a.jsonl or b"").count(b"\n") - (b.jsonl or b"").count(b"\n") == adds, "jsonl lines added, of any op"
    assert_stores_agree(site.repo)
    digest, rows, stamp = disk_values(site.repo, inputs)
    assert (obj["input_hash"], obj["inputs"], obj["input_stamp"]) == (digest, rows, stamp) == (h, rows, s), (
        "tokens 3 and 4 and a row all come after the hash: the values on disk, equal to the probe's")
    if with_error:
        assert obj["error"].startswith(exp["error_prefix"]), (obj["error"], exp["error_prefix"])
        detail = obj["error"][len(exp["error_prefix"]):]
        if exp.get("error_detail_is_report_path"):
            assert detail == report, (detail, report)
        if "error_names_model" in exp:
            assert exp["error_names_model"].casefold() in detail.casefold(), (detail, exp["error_names_model"])
        assert obj["row_id"] is None and obj["report_bytes"] is None, obj
        assert a.truth == b.truth, ("TRUTHSNAP changed on a refusal", b.truth, a.truth)
    else:
        rec = gate_records(site.repo)[-1][1]
        want_report = "independent_of: " + insp["independent_of"].strip() + "\n" + text
        for key, want in (("row_checker", "inspection"), ("row_model", insp["model"].strip()),
                          ("report_equals", want_report)):
            if key in exp:
                assert exp[key] == want, ("the locked literal disagrees with the computed oracle", key, exp[key], want)
        want_rec = {"op": "gate", "id": n_before + 1, "slug": "acme", "stage": STAGE_I, "checker": "inspection",
                    "status": exp["status"], "input_hash": digest, "model": insp["model"].strip(),
                    "report": want_report}
        assert set(rec) == ROW_KEYS and {k: rec[k] for k in want_rec} == want_rec, (rec, want_rec)
        assert json.loads(rec["inputs"]) == rows
        assert obj["row_id"] == rec["id"] == sqlite_gate_rows(site.repo)[-1]["id"], (obj["row_id"], rec["id"])
        assert obj["report_bytes"] == len(want_report.encode("utf-8")), obj["report_bytes"]
        assert (a.jsonl or b"").startswith(b.jsonl or b""), "old record bytes rewritten"
        if "row_id" in exp:
            assert obj["row_id"] == exp["row_id"], (obj["row_id"], exp["row_id"])
        if "report_first_line" in exp:
            assert rec["report"].split("\n", 1)[0] == exp["report_first_line"], rec["report"][:120]
        if "report_bytes" in exp:
            assert obj["report_bytes"] == exp["report_bytes"], obj["report_bytes"]
    if exp.get("checker_null"):
        assert obj["checker"] is None
    if exp.get("oracle_skip_before"):
        assert pre_resume is not None and pre_resume["skip"] is True and pre_resume["reason"] == SKIP_REASON, pre_resume
    if exp.get("ledger_bytes_unchanged"):
        assert a.jsonl == b.jsonl and (a.count or 0) == n_before
    if exp.get("jsonl_absent"):
        assert not os.path.lexists(jsonl_path(site.repo)), "the record appeared"
    if exp.get("jsonl_is_empty_dir"):
        assert os.path.isdir(jsonl_path(site.repo)) and os.listdir(jsonl_path(site.repo)) == []
    if "sentinel" in exp:
        assert os.path.exists(site.sentinel) is exp["sentinel"]
    assert a.tree == b.tree and a.mtimes == b.mtimes and a.lists == b.lists, "TREE(G) or a folder outside G changed"
    assert a.watch == b.watch, ("the driver touched the report file", b.watch, a.watch)
    for d in (site.cwd, site.home, site.xdg):
        assert os.listdir(d) == [], (d, os.listdir(d))


def run_carried(site, case):
    case = site.expand(case)
    skip_as_root(case)
    line, inputs, h, s, pre_resume, report, text, watch = carry_line(site, case)
    run = observed(site, line, watch=watch)
    check_carried(site, run, case, inputs, h, s, pre_resume, report, text)


@pytest.mark.parametrize("case", kept("C-GATE-16", "cases", carry_cases("C-GATE-16")), ids=case_ids)
def test_C_GATE_16_r4_carry_locked_inspection_case(site, case):
    """@claim C-GATE-16 — the carry (claims 0.7): each locked C-GATE-16 inspection case (rounds 1 to 3, read from its
    descriptor as it is) re-runs as INSPECT on spec-inspection with a PROBE's two values and keeps its assertions:
    the exit code, ok, status, skipped, the row in both stores (checker inspection, model M.strip(), the
    `independent_of:` line + F verbatim, no cap, BOM and CRLF kept), the error token and detail, F untouched,
    TREE(G); on the round-4 object: KS, resume null, input_hash / input_stamp the probe's (= the disk's)."""
    run_carried(site, case)


@pytest.mark.parametrize("case", kept("C-GATE-17", "cases", carry_cases("C-GATE-17")), ids=case_ids)
def test_C_GATE_17_r4_carry_locked_inspection_case(site, case):
    """@claim C-GATE-17 — the carry (claims 0.7): each locked C-GATE-17 case (equal names after strip and casefold on
    either side, before the report read and the ledger probe, over a passing history; the near misses that record)
    re-runs as INSPECT on spec-inspection with a PROBE's values and keeps its assertions on the round-4 object."""
    run_carried(site, case)


@pytest.mark.parametrize("case", carry_cases("C-GATE-17", "refusal_cases"), ids=case_ids)
def test_C_GATE_17_r4_carry_force_beside_inspect_is_refused_and_its_twin_answers(site, tmp_path, case):
    """@claim C-GATE-17 — the carry of the two locked --force refusals: INSPECT with --force is a usage refusal
    (stderr names gate_phase.py's usage, stdout empty, exit 2, no row, TRUTHSNAP and the record unchanged); the twin
    (claims 0.7 twin rule), the same line without --force on a second fresh repo, must end in one JSON object, the
    same_model object the locked control names, so the refusal is owed to --force and not to unknown flags."""
    exp = case["expect"]
    expanded = site.expand(case)
    line, *_ = carry_line(site, expanded)
    assert "--force" in line
    before = World(site)
    p, _ = site.run_driver(site.driver_cmd(line))
    after = World(site)
    err = stderr_text(p)
    assert os.path.isfile(SCRIPT)
    assert p.returncode == 2 == exp["exit"] and p.stdout == b"", (p.returncode, p.stdout[:200], err[-300:])
    assert "usage" in err.lower() and "gate_phase.py" in err and exp["stderr_contains"] in err.lower(), err[-400:]
    assert after.truth == before.truth and after.jsonl == before.jsonl and after.count == before.count
    assert after.tree == before.tree and after.lists == before.lists
    assert os.path.exists(site.sentinel) is exp["sentinel"] is False
    ctl = case["control"]
    twin = dict(case, name=case["name"] + " twin", expect=ctl["expect"],
                flags=[f for f in case["flags"] if f not in ctl["drop_flags"]])
    run_carried(StampSite(tmp_path / "twin"), twin)


# ---- the C-GATE-27 carry: the locked run cases of the round-3 descriptor --------------------------------------------
CARRY27_EXPECT = {"exit", "mode", "ok", "skipped", "status", "row_id", "report_bytes", "checker_null", "rows_added",
                  "ledger_bytes_unchanged", "resume_oracle", "resume_skip", "resume_reason", "resume_keys",
                  "resume_gate_id", "resume_changed", "inputs_oracle", "sentinel", "tree_equal", "cwd_home_empty",
                  "stdout_equal_to_previous", "error_prefix", "resume_null", "inputs_hashed"}


def carry27_cases():
    doc = fixture("C-GATE-27.resume-only")
    assert doc["claim"] == "C-GATE-27"
    out = [c for c in doc["cases"] if not c["expect"].get("stdout_empty")]
    assert len(out) == CARRY27_COUNT, (len(out), "a locked case lost or added: change CARRY27_COUNT")
    for c in out:
        assert c["flags"][-1] == "--resume-only" and c["checker"] is None and c["inspection"] is None, c["name"]
        assert set(c["expect"]) <= CARRY27_EXPECT, (c["name"], sorted(set(c["expect"]) - CARRY27_EXPECT))
    return out


@pytest.mark.parametrize("case", carry27_cases(), ids=case_ids)
def test_C_GATE_27_r4_carry_locked_run_case(site, case):
    """@claim C-GATE-27 — the carry (claims 0.7): each locked C-GATE-27 run case (round 3, read from its descriptor as
    it is: answers on fresh, passed, failed, changed, open-finding, other-stage and other-slug ledgers; the two error
    tokens in order) re-runs and keeps its assertions, with KS in place of K13: input_stamp == STAMP on every answer
    and on ledger_unwritable, null beside input_missing; an answer writes nothing, an error leaves TRUTHSNAP equal."""
    case = site.expand(case)
    run_setup_and_pre_runs(site, case)
    for step in case.get("setup_after_pre_runs", []):
        site.apply_setup(step)
    exp, flags = case["expect"], case["flags"]
    slug = case.get("slug") or "acme"
    stage, inputs = flag_value(flags, "--stage"), flag_inputs(flags)
    with_error = "error_prefix" in exp
    oracle = None if with_error else resume_on(take_copy(site), slug, stage, inputs, site.repo)
    run = observed(site, flags, slug=slug)
    obj, p = run.obj, run.proc
    assert p.returncode == exp["exit"] == obj["exit"], (p.returncode, obj, stderr_text(p)[-300:])
    assert_ks(obj, RO, error=with_error)
    assert (obj["mode"], obj["ok"], obj["skipped"], obj["status"], obj["row_id"], obj["report_bytes"]) == (
        exp["mode"], exp["ok"], exp["skipped"], exp["status"], exp["row_id"], exp["report_bytes"]), obj
    assert obj["checker"] is None and exp["checker_null"]
    assert (obj["slug"], obj["stage"]) == (slug, stage), obj
    if with_error:
        assert obj["error"].startswith(exp["error_prefix"]), (obj["error"], exp["error_prefix"])
        assert obj["resume"] is None and exp["resume_null"], obj["resume"]
        if exp["inputs_hashed"]:
            digest, rows, stamp = disk_values(site.repo, inputs)
            assert (obj["input_hash"], obj["inputs"], obj["input_stamp"]) == (digest, rows, stamp), obj
        else:
            assert (obj["input_hash"], obj["inputs"], obj["input_stamp"]) == (None, [], None), obj
        nothing_written(site, run)
    else:
        expect_answer(site, run, stage, oracle, inputs, slug)
        r = obj["resume"]
        assert exp["resume_oracle"] and r["skip"] is exp["resume_skip"] and r["reason"] == exp["resume_reason"], r
        assert sorted(r) == sorted(exp["resume_keys"]), r
        if "resume_gate_id" in exp:
            assert r["gate_id"] == exp["resume_gate_id"], r
        if "resume_changed" in exp:
            assert r["changed"] == exp["resume_changed"], r
        assert exp["inputs_oracle"] and exp["rows_added"] == 0 and exp["ledger_bytes_unchanged"]
        if exp.get("stdout_equal_to_previous"):
            again = observed(site, flags, slug=slug)
            assert again.proc.stdout == p.stdout, (p.stdout, again.proc.stdout)
            expect_answer_wrote_nothing(site, again)
    assert os.path.exists(site.sentinel) is exp["sentinel"]
    assert exp["tree_equal"] and exp["cwd_home_empty"]
