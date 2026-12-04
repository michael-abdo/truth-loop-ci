#!/usr/bin/env python3
"""trail_gate.py - the trail phase: derive the trace from element to commit, report it, and record it in the ledger.

  trail_gate.py derive --repo ABS --slug S --spec P [--design P ...] --claims P --map P --handoff P
  trail_gate.py drive  --repo ABS --slug S --spec P [--design P ...] --claims P --map P --handoff P [--model M]

derive reads the files and the ledger, writes nothing, and prints ONE JSON object plus a newline:
  schema token detail nodes edges orphans elements commit
It exits 0 only for the word TRAIL_OK with an empty detail, and 1 for any other word.

drive runs derive through gate_phase.py (stage `trail`, always forced), so one gate row holds the report.
After a green run only, it appends one ledger link row per derived edge, each pinned to the digest recorded
by the downstream stage. A red run writes the gate row and no link row. Its stdout is the answer of
gate_phase.py plus `token` and `links_written`; its exit code equals the answer's `exit`.

A bad call exits 2 and prints one refusal object: ok exit phase error ("<token>: <detail>"); tokens:
usage, bad_slug, bad_path, bad_repo, input_missing, driver_void, plus the error text of gate_phase.py.

Words, lowest rank first (the first record of the report names the word):
  TRAIL_OK, UPSTREAM_NOT_GREEN, EDGE_SOURCE_UNREADABLE, PIN_MALFORMED, PIN_UPSTREAM_MISSING, PIN_STALE,
  LINK_HAND_WRITTEN, ORPHAN, TRAIL_EMPTY
Stages: i upstream rows, ii edge sources, iii empty element set (these three stop the run), iv pins, link
rows and the walk (these may co-occur).

No flag, variable or file changes the answer: every child process (git, python3) runs with a copy of the
environment that has no GIT_* name (PATH and the rest stay). The sibling scripts (gate_phase.py, ledger.py, spec_check.py)
are found beside this file.
"""
from __future__ import annotations

import sys

sys.dont_write_bytecode = True

import hashlib
import json
import os
import re
import subprocess

HERE = os.path.dirname(os.path.abspath(__file__))
SCHEMA = "truth-trail-report/1"
PREFIX = "trail/1:"
SEVEN = ["spec", "spec-inspection", "claim", "test", "review", "handoff", "codebase"]
RANK = ["TRAIL_OK", "UPSTREAM_NOT_GREEN", "EDGE_SOURCE_UNREADABLE", "PIN_MALFORMED", "PIN_UPSTREAM_MISSING",
        "PIN_STALE", "LINK_HAND_WRITTEN", "ORPHAN", "TRAIL_EMPTY"]
KINDS = ["element", "requirement", "claim", "test", "commit"]
HEX64 = re.compile(r"[0-9a-f]{64}")
HEX40 = re.compile(r"[0-9a-f]{40}")
SLUG_RE = re.compile(r"[A-Za-z0-9][A-Za-z0-9._-]*")
REPORT_KEYS = ["ok", "exit", "slug", "stage", "mode", "skipped", "status", "row_id", "input_hash", "inputs", "checker",
               "resume", "report_bytes"]
ZERO = "0" * 64
SINGLE = ["--repo", "--slug", "--spec", "--claims", "--map", "--handoff"]


class Refuse(Exception):
    """A bad call: (token, detail, phase)."""


# ---- the call --------------------------------------------------------------------------------------------------
def sha(data):
    return hashlib.sha256(data).hexdigest()


def good_path(p):
    """A repo-relative path: not blank, no leading slash, no `..` segment, no line break."""
    if not isinstance(p, str) or p.strip() == "":
        return False
    if p.startswith("/") or ".." in p.split("/"):
        return False
    return "".join(p.splitlines()) == p


def parse(argv):
    if not argv or argv[0] not in ("derive", "drive"):
        raise Refuse("usage", "the first argument must be derive or drive", "derive")
    verb = argv[0]
    single = set(SINGLE) | ({"--model"} if verb == "drive" else set())
    got, designs, i = {}, [], 1
    while i < len(argv):
        flag = argv[i]
        if flag != "--design" and flag not in single:
            raise Refuse("usage", "unrecognized argument: " + flag, verb)
        if i + 1 >= len(argv):
            raise Refuse("usage", flag + " needs a value", verb)
        if flag == "--design":
            designs.append(argv[i + 1])
        elif flag in got:
            raise Refuse("usage", flag + " given more than once", verb)
        else:
            got[flag] = argv[i + 1]
        i += 2
    for flag in SINGLE:
        if flag not in got:
            raise Refuse("usage", "missing " + flag, verb)
    if not SLUG_RE.fullmatch(got["--slug"]):
        raise Refuse("bad_slug", repr(got["--slug"]), verb)
    repo = got["--repo"]
    if not os.path.isabs(repo) or not os.path.isdir(repo):
        raise Refuse("bad_repo", "--repo must be an absolute path to a folder: " + repr(repo), verb)
    for p in [got["--spec"], got["--claims"], got["--map"], got["--handoff"], *designs]:
        if not good_path(p):
            raise Refuse("bad_path", repr(p), verb)
    return verb, got, designs


# ---- the ledger and the files ----------------------------------------------------------------------------------
def ledger_rows(repo):
    path = os.path.join(repo, ".truth", "ledger.jsonl")
    out = []
    try:
        with open(path, "rb") as f:
            data = f.read().decode("utf-8", "replace")
    except OSError:
        return out
    for line in data.splitlines():
        if not line.strip():
            continue
        try:
            rec = json.loads(line)
        except ValueError:
            continue
        if isinstance(rec, dict):
            out.append(rec)
    return out


def row_id(rec):
    ident = rec.get("id")
    return ident if type(ident) is int else -1


def gate_rows(repo, slug, stage):
    return sorted((r for r in ledger_rows(repo) if r.get("op") == "gate" and r.get("slug") == slug
                   and r.get("stage") == stage), key=row_id)


def file_sha(repo, rel):
    try:
        with open(os.path.join(repo, rel), "rb") as f:
            return sha(f.read())
    except OSError:
        return None


def decode_inputs(row, strict):
    """The inputs GP stored with a row, or None. strict: a recorded digest must read as 64 lower-case hex."""
    try:
        ins = json.loads(row["inputs"])
    except (ValueError, TypeError, KeyError):
        return None
    if not isinstance(ins, list) or not ins:
        return None
    for x in ins:
        if not (isinstance(x, dict) and isinstance(x.get("path"), str) and isinstance(x.get("sha256"), str)):
            return None
        if strict and not HEX64.fullmatch(x["sha256"]):
            return None
    return ins


def latest_passed(repo, slug, stage):
    passed = [r for r in gate_rows(repo, slug, stage) if r.get("status") == "pass"]
    return passed[-1] if passed else None


def recorded(repo, slug, stage, path):
    """The digest the latest PASSED row of `stage` holds for `path`, or None."""
    row = latest_passed(repo, slug, stage)
    ins = decode_inputs(row, False) if row else None
    for x in ins or []:
        if x["path"] == path:
            return x["sha256"]
    return None


# ---- stage i ---------------------------------------------------------------------------------------------------
def upstream_findings(repo, slug):
    """One record per stage of SEVEN whose latest row does not read green on the bytes now on disk."""
    out = []
    for stage in SEVEN:
        rows = gate_rows(repo, slug, stage)

        def red(reason, path=None, stage=stage):
            rec = {"token": "UPSTREAM_NOT_GREEN", "stage": stage, "reason": reason}
            if path is not None:
                rec["path"] = path
            out.append(rec)

        if not rows:
            red("no_row")
            continue
        row = rows[-1]
        if row.get("status") != "pass":
            red("fail_row")
            continue
        ins = decode_inputs(row, True)
        if ins is None or not all(good_path(x["path"]) for x in ins):
            red("inputs_unreadable")
            continue
        now = [(x["path"], x["sha256"], file_sha(repo, x["path"])) for x in ins]
        missing = [p for p, _, h in now if h is None]
        moved = [p for p, want, h in now if h is not None and h != want]
        if missing:
            red("input_missing", missing[0])
        elif moved:
            red("input_moved", moved[0])
    return out


# ---- stage ii --------------------------------------------------------------------------------------------------
def child_env():
    """A copy of the environment without any GIT_* name, so a git hook's GIT_DIR cannot move the answer."""
    return {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}


def run_py(argv, cwd):
    return subprocess.run(["python3", "-I", *argv], cwd=cwd, capture_output=True, env=child_env())


def read_spec_edges(repo, spec, designs):
    cmd = [os.path.join(HERE, "spec_check.py"), "--spec", spec]
    for d in designs:
        cmd += ["--design", d]
    try:
        p = run_py(cmd + ["--edges"], repo)
        o = json.loads(p.stdout)
    except (OSError, ValueError):
        return None
    if p.returncode not in (0, 1) or not isinstance(o, dict):
        return None
    elements, cites, reqs = o.get("elements"), o.get("cites"), o.get("requirement_ids")
    if not (isinstance(elements, dict) and isinstance(cites, dict) and isinstance(reqs, list)):
        return None
    if not all(isinstance(k, str) and isinstance(v, str) for k, v in elements.items()):
        return None
    if not all(isinstance(r, str) for r in reqs):
        return None
    for v in cites.values():
        if not (isinstance(v, list) and all(isinstance(x, str) for x in v)):
            return None
    return {"elements": elements, "cites": cites, "reqs": reqs}


def read_map(repo, rel):
    try:
        with open(os.path.join(repo, rel), "rb") as f:
            m = json.loads(f.read())
        claims = m["claims"]
        if not isinstance(claims, dict):
            return None
        out = {}
        for cid, row in claims.items():
            if not isinstance(row, dict):
                return None
            tests, covers = row.get("tests", []), row.get("covers", [])
            if not (isinstance(tests, list) and all(good_path(t) for t in tests)):
                return None
            if not (isinstance(covers, list) and all(isinstance(x, str) for x in covers)):
                return None
            out[cid] = {"tests": tests, "covers": covers}
        return out
    except (OSError, ValueError, KeyError, TypeError):
        return None


def read_handoff(repo, rel):
    try:
        with open(os.path.join(repo, rel), "rb") as f:
            h = json.loads(f.read())
        files = h["test_files"]
        if not isinstance(files, list):
            return None
        paths = []
        for x in files:
            if not isinstance(x, dict) or not good_path(x.get("path")):
                return None
            paths.append(x["path"])
        return paths
    except (OSError, ValueError, KeyError, TypeError):
        return None


def read_commit(repo, slug):
    row = latest_passed(repo, slug, "codebase")
    if row is None:
        return None
    try:
        rep = json.loads(row["report"])
        commit = rep["commit"]
    except (ValueError, TypeError, KeyError):
        return None
    if isinstance(commit, str) and HEX40.fullmatch(commit):
        return commit
    return None


def git_blob(repo, commit, path):
    """The bytes of `git show <commit>:<path>`, or None when git cannot show them."""
    try:
        p = subprocess.run(["git", "show", f"{commit}:{path}"], cwd=repo, capture_output=True,
                           env=child_env())
    except OSError:
        return None
    return p.stdout if p.returncode == 0 else None


def read_sources(repo, a, designs):
    """(data, records): data holds every source that read fine; records name each source that did not."""
    recs, data = [], {}

    def bad(source, path=None):
        rec = {"token": "EDGE_SOURCE_UNREADABLE", "source": source}
        if path is not None:
            rec["path"] = path
        recs.append(rec)

    edges = read_spec_edges(repo, a["--spec"], designs)
    if edges is None:
        bad("spec_edges")
    else:
        data.update(edges)
    claims = read_map(repo, a["--map"])
    if claims is None:
        bad("map")
    else:
        data["claims"] = claims
    tests = read_handoff(repo, a["--handoff"])
    if tests is None:
        bad("handoff")
    else:
        data["tf"] = tests
    commit = read_commit(repo, a["--slug"])
    if commit is None:
        bad("codebase_report")
    else:
        data["commit"] = commit
    if tests is not None and commit is not None:
        seen = set()
        for t in tests:
            if t not in seen and git_blob(repo, commit, t) is None:
                bad("commit_path", t)
            seen.add(t)
    return data, recs


# ---- stage iv --------------------------------------------------------------------------------------------------
def order_key(d):
    t = d["token"]
    base = RANK.index(t)
    if t == "ORPHAN":
        return (base, KINDS.index(d["kind"]), d["id"].encode("utf-8"), 0 if d["missing"] == "down" else 1)
    if t == "LINK_HAND_WRITTEN":
        return (base, d["row_id"])
    if "edge" in d:
        return (base, d["edge"]["from"].encode("utf-8"), d["edge"]["to"].encode("utf-8"), d.get("row_id", 0))
    return (base,)


def make_report(detail, nodes, edges, elements, commit):
    detail = sorted(detail, key=order_key)
    orphans = [{k: v for k, v in d.items() if k != "token"} for d in detail if d["token"] == "ORPHAN"]
    return {"schema": SCHEMA, "token": detail[0]["token"] if detail else "TRAIL_OK", "detail": detail,
            "nodes": nodes, "edges": edges, "orphans": orphans, "elements": elements, "commit": commit}


def pin_source(kind, ident, a, elements):
    """(downstream stage, upstream path) of an edge that starts at (kind, ident)."""
    if kind == "element":
        return "spec", elements[ident]
    if kind == "requirement":
        return "claim", a["--spec"]
    if kind == "claim":
        return "test", a["--claims"]
    return "handoff", ident


def analyse(repo, a, designs):
    """The whole derivation. Returns (report, pins): pins lists (from, to, pin) per derived edge, in order."""
    slug = a["--slug"]
    up = upstream_findings(repo, slug)
    if up:
        return make_report(up, 0, 0, {}, None), []
    data, recs = read_sources(repo, a, designs)
    if recs:
        return make_report(recs, 0, 0, {}, None), []
    commit = data["commit"]
    elements, cites, reqs, claims, tf = data["elements"], data["cites"], data["reqs"], data["claims"], data["tf"]
    if not elements:
        return make_report([{"token": "TRAIL_EMPTY"}], 0, 0, {}, commit), []

    nodes = {("element", e) for e in elements} | {("requirement", r) for r in reqs} | {("claim", c) for c in claims}
    nodes |= {("test", t) for t in tf} | {("commit", commit)}
    edges = set()
    for r in reqs:
        for e in cites.get(r, []):
            if e in elements:
                edges.add((("element", e), ("requirement", r)))
    reqset = set(reqs)
    for c, row in claims.items():
        for r in row["covers"]:
            if r in reqset:
                edges.add((("requirement", r), ("claim", c)))
        for t in row["tests"]:
            nodes.add(("test", t))
            edges.add((("claim", c), ("test", t)))
    for t in tf:
        edges.add((("test", t), ("commit", commit)))

    detail = []
    for r in ledger_rows(repo):
        if r.get("op") != "link" or r.get("slug") != slug:
            continue
        pin = r.get("pin")
        if not (isinstance(pin, str) and pin.startswith(PREFIX)):
            detail.append({"token": "LINK_HAND_WRITTEN", "row_id": row_id(r), "pin": pin})
        elif not HEX64.fullmatch(pin[len(PREFIX):]):
            detail.append({"token": "PIN_MALFORMED",
                           "edge": {"from": f"{r.get('from_kind')}:{r.get('from_id')}",
                                    "to": f"{r.get('to_kind')}:{r.get('to_id')}"},
                           "pin": pin, "row_id": row_id(r)})

    pins = []
    for (fk, fi), (tk, ti) in sorted(edges):
        edge = {"from": f"{fk}:{fi}", "to": f"{tk}:{ti}"}
        stage, path = pin_source(fk, fi, a, elements)
        rec = recorded(repo, slug, stage, path)
        if rec is None:
            detail.append({"token": "PIN_UPSTREAM_MISSING", "edge": edge, "stage": stage, "path": path})
            continue
        if not HEX64.fullmatch(rec):
            detail.append({"token": "PIN_MALFORMED", "edge": edge, "pin": PREFIX + rec})
            continue
        pins.append(((fk, fi), (tk, ti), PREFIX + rec))
        disk = file_sha(repo, path)
        if disk != rec:
            detail.append({"token": "PIN_STALE", "edge": edge, "pinned": rec, "now": disk or ZERO})
        elif fk == "test":
            blob = git_blob(repo, commit, fi)
            at_commit = sha(blob) if blob is not None else ZERO
            if at_commit != rec:
                detail.append({"token": "PIN_STALE", "edge": edge, "pinned": rec, "now": at_commit})

    has_down = {e[0] for e in edges}
    has_up = {e[1] for e in edges}
    for k, i in nodes:
        rank = KINDS.index(k)
        if rank < len(KINDS) - 1 and (k, i) not in has_down:
            detail.append({"token": "ORPHAN", "kind": k, "id": i, "missing": "down", "neighbour": KINDS[rank + 1]})
        if rank > 0 and (k, i) not in has_up:
            detail.append({"token": "ORPHAN", "kind": k, "id": i, "missing": "up", "neighbour": KINDS[rank - 1]})

    below = {}
    for f, t in edges:
        below.setdefault(f, []).append(t)

    def reach(start):
        seen, todo = {start}, [start]
        while todo:
            for nxt in below.get(todo.pop(), []):
                if nxt not in seen:
                    seen.add(nxt)
                    todo.append(nxt)
        return seen

    words = {}
    for e in sorted(elements):
        under = reach(("element", e))
        broken = False
        for d in detail:
            if d["token"] == "ORPHAN" and (d["kind"], d["id"]) in under:
                broken = True
            elif d["token"].startswith("PIN_") and "edge" in d:
                fk, fi = d["edge"]["from"].split(":", 1)
                if (fk, fi) in under:
                    broken = True
        words[e] = "broken" if broken else "traced"
    return make_report(detail, len(nodes), len(edges), words, commit), pins


# ---- the verbs -------------------------------------------------------------------------------------------------
def emit(obj):
    sys.stdout.write(json.dumps(obj) + "\n")
    sys.stdout.flush()


def refusal(phase, error):
    return {"ok": False, "exit": 2, "phase": phase, "error": error}


def do_drive(repo, a, designs):
    slug = a["--slug"]
    inputs = [a["--spec"], *designs, a["--claims"], a["--map"], a["--handoff"]]
    for p in inputs:
        if not os.path.isfile(os.path.join(repo, p)):
            return refusal("drive", "input_missing: " + p)
    # gate rows and link rows count their ids apart, so the mark reads gate rows only
    before = max([row_id(r) for r in ledger_rows(repo) if r.get("op") == "gate"] or [0])
    gp = os.path.join(HERE, "gate_phase.py")
    cmd = [gp, "--repo", repo, "--slug", slug, "--stage", "trail"]
    for p in inputs:
        cmd += ["--input", p]
    cmd += ["--force"]
    if "--model" in a:
        cmd += ["--model", a["--model"]]
    checker = ["python3", "-I", os.path.abspath(__file__), "derive", "--repo", repo, "--slug", slug,
               "--spec", a["--spec"]]
    for d in designs:
        checker += ["--design", d]
    checker += ["--claims", a["--claims"], "--map", a["--map"], "--handoff", a["--handoff"]]
    try:
        p = run_py([*cmd, "--", *checker], repo)
        ans = json.loads(p.stdout)
    except (OSError, ValueError):
        return refusal("drive", "driver_void: gate_phase.py gave no usable answer")
    if not isinstance(ans, dict) or ans.get("exit") != p.returncode or p.returncode not in (0, 1, 2):
        return refusal("drive", "driver_void: gate_phase.py gave no usable answer")
    if p.returncode == 2:
        return refusal("drive", str(ans.get("error", "gate_phase.py refused the call")))
    new = [r for r in ledger_rows(repo) if r.get("op") == "gate" and r.get("slug") == slug
           and r.get("stage") == "trail" and row_id(r) > before]
    if len(new) != 1 or row_id(new[0]) != ans.get("row_id") or new[0].get("status") != ans.get("status") \
            or ans.get("status") != ("pass" if p.returncode == 0 else "fail"):
        return refusal("drive", "driver_void: the answer names no new gate row")
    try:
        token = json.loads(new[0]["report"])["token"]
    except (ValueError, TypeError, KeyError):
        token = None
    written = 0
    if p.returncode == 0:
        report, pins = analyse(repo, a, designs)
        token = token or report["token"]
        if report["token"] == "TRAIL_OK":
            have = {(r.get("slug"), r.get("from_kind"), r.get("from_id"), r.get("to_kind"), r.get("to_id"),
                     r.get("pin")) for r in ledger_rows(repo) if r.get("op") == "link"}
            ledger = os.path.join(HERE, "ledger.py")
            for (fk, fi), (tk, ti), pin in pins:
                if (slug, fk, fi, tk, ti, pin) in have:
                    continue
                q = run_py([ledger, "--repo", repo, "--slug", slug, "link", "--from", f"{fk}:{fi}",
                            "--to", f"{tk}:{ti}", "--pin", pin], repo)
                if q.returncode == 0:
                    written += 1
    out = {k: ans.get(k) for k in REPORT_KEYS}
    out["token"] = token
    out["links_written"] = written
    return out


def main(argv):
    try:
        verb, a, designs = parse(argv)
    except Refuse as e:
        token, detail, phase = e.args
        emit(refusal(phase, f"{token}: {detail}"))
        return 2
    repo = a["--repo"]
    if verb == "derive":
        report = analyse(repo, a, designs)[0]
        emit(report)
        return 0 if report["token"] == "TRAIL_OK" and not report["detail"] else 1
    out = do_drive(repo, a, designs)
    emit(out)
    return out["exit"] if out.get("exit") in (0, 1, 2) else 2


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
