#!/usr/bin/env python3
"""Truth-telling tests, lane cli, build dashboard: C-DASH-13 .. C-DASH-18.

Claims (docs/specs/build-dashboard-claims.md), spec rules R-DASH-01, 02, 11, 13, 14:
  C-DASH-13  CLI shapes: every usage refusal exits 2 with empty stdout, one stderr line, nothing changed;
             -h / --help anywhere; the four valid shapes in any flag order print the JSON line.
  C-DASH-14  --page rules: refused when it leaves the repo (links followed), lands inside .truth/, or names
             a folder; accepted otherwise, in all four modes.
  C-DASH-15  the stdout JSON line: keys, order, types, ok / out / changed / faults values, byte for byte.
  C-DASH-16  files per mode: write touches only the page, --check and --lint nothing, --emit-stripped three
             paths; exit 2 changes nothing; no mode opens the db, creates .truth/ or leaves a __pycache__.
  C-DASH-17  the marker region: exactly one begin and one end marker in order, region == W(block),
             every byte outside the region survives, near-miss markers count as ordinary bytes.
  C-DASH-18  atomic and idempotent: same bytes means no touch; else a new inode, the old mode bits and no
             other new path; BOM, CRLF, NUL, a missing final newline and a bad UTF-8 byte survive.

What these tests judge. They run the real script skills/pipeline/scripts/dashboard.py as a process, in a
fresh temp tree, and read only external evidence: exit code, stdout and stderr bytes, and file stat and
bytes re-read from disk (E1 alone never counts, E0 never counts). Nothing here imports the script.
Rows come from the real ledger.py CLI. The pinned scripts are hash-checked in every test tree.

Every claim has one verdict function. It takes one recorded run and returns an ordered list of violation
codes. Live tests apply it to real runs and require []. The known-bad tests load stored records from
fixtures/known-bad-build-dashboard/<claim id>.cli.json, require the exact hand-derived list for each "bad"
record (kept in this file, so the fixture cannot echo it) and [] for its "good" twin. A malformed record
raises RecordError, so a fixture cannot go red by a parse error alone. The fixture letters, the letters of
this file's lists and the letters of the claim's B_f list in the claims doc must be the same set.

Status today: the script and the starter page do not exist, so every live test FAILS (a missing script
fails, never skips). The verdict-function tests, the fixture tests and the harness self-tests pass.
"""
from __future__ import annotations

import hashlib
import itertools
import json
import os
import random
import re
import shutil
import stat
import subprocess
import sys

import pytest

HERE = os.path.dirname(os.path.abspath(__file__))
PLUGIN = os.path.abspath(os.path.join(HERE, "..", "..", ".."))
SCRIPTS = HERE
TEMPLATE = os.path.join(PLUGIN, "skills", "pipeline", "templates", "build-dashboard.html")
FIXDIR = os.path.join(PLUGIN, "fixtures", "known-bad-build-dashboard")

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

PAGE = "docs/design/build-dashboard.html"
COPY = ".truth/dashboard-lint/page-stripped.html"
BEGIN = b"<!-- build-dashboard:data:begin -->"
END = b"<!-- build-dashboard:data:end -->"
SCHEMA = "truth-build-dashboard/1"
OLD_NS = 10 ** 18  # an old, fixed modification time (2001-09-09), so any touch shows
MODES = ("write", "check", "lint", "emit")
MODE_FLAG = {"write": [], "check": ["--check"], "lint": ["--lint"], "emit": ["--emit-stripped"]}
SLUG_RE = re.compile(r"[A-Za-z0-9][A-Za-z0-9._-]*")
REPO_PATH_RE = re.compile(r"[A-Za-z0-9_@%+=:,./-]+")
# The generic machine-path roots of claims C-DASH-43 (section 5: no fixture holds one), built from pieces so this
# file holds none itself.
MACHINE_PATH_RE = re.compile(
    "(?<![A-Za-z0-9._~-])/(?:" + "|".join(["Us" + "ers", "ho" + "me", "ro" + "ot", "pri" + "vate", "t" + "mp",
                                            "v" + "ar", "o" + "pt", "s" + "rv", "m" + "nt", "Vol" + "umes"]) + ")/"
)
CLAIMS_DOC = os.path.join(PLUGIN, "docs", "specs", "build-dashboard-claims.md")
# A string value whose JSON spelling the spec's printed form decides (claims C-DASH-15): printable ASCII only.
PRINTABLE_RE = re.compile(r"[ -~]*")

P0 = (
    b"<!doctype html>\n<title>acme</title>\n<p>before</p>\n"
    + BEGIN + b"\n" + END
    + b"\n<p>after</p>\n"
)


class RecordError(Exception):
    """A stored record has the wrong shape. A verdict function raises this instead of judging it."""


# ---------------------------------------------------------------- bytes, markers, blocks (claims 0.4)

def raw(text):
    """A record holds page and stream bytes as latin-1 text, so BOM, NUL, CRLF and bad UTF-8 survive JSON."""
    return text.encode("latin-1")


def latin(data):
    return data.decode("latin-1")


def good_pair(b):
    return b.count(BEGIN) == 1 and b.count(END) == 1 and b.index(BEGIN) < b.index(END)


def region(b):
    return b[b.index(BEGIN) + len(BEGIN): b.index(END)]


def strip(b):
    return b[: b.index(BEGIN) + len(BEGIN)] + b"\n" + b[b.index(END):]


W_PRE = b'\n<script type="application/json" id="build-data">'
W_SUF = b"</script>\n"


def wrap(block):
    return W_PRE + block + W_SUF


def enc(obj):
    text = json.dumps(obj, sort_keys=True, separators=(",", ":"), ensure_ascii=True)
    return text.replace("<", "\\u003c").replace(">", "\\u003e").replace("&", "\\u0026").encode("ascii")


def block_of(reg):
    """The block of a region shaped exactly W(block), else None. A block holds no raw '<'."""
    if len(reg) < len(W_PRE) + len(W_SUF) or not reg.startswith(W_PRE) or not reg.endswith(W_SUF):
        return None
    block = reg[len(W_PRE): -len(W_SUF)]
    return None if b"<" in block else block


def region_codes(reg):
    """Violations of 'region == W(block)' with a canonical block (the block's own keys belong to other claims)."""
    block = block_of(reg)
    if block is None:
        return ["region_not_w"]
    try:
        obj = json.loads(block.decode("utf-8"))
    except (UnicodeDecodeError, ValueError):
        return ["block_not_json"]
    codes = []
    if block != enc(obj):
        codes.append("block_not_canonical")
    return codes


def read_block(page):
    """Parse the data block of a page, asserting every rule of region_codes. Returns the object."""
    assert page is not None and good_pair(page), "page has no single marker pair"
    codes = region_codes(region(page))
    assert codes == [], f"data region breaks {codes}: {region(page)[:200]!r}"
    return json.loads(block_of(region(page)).decode("utf-8"))


# ---------------------------------------------------------------- stream readers (claims 0.13)

def strict_text(b):
    try:
        return b.decode("utf-8")
    except UnicodeDecodeError:
        return None


def one_line(b):
    """One stderr line: strict UTF-8, at most one trailing newline removed, non-empty, no other newline."""
    t = strict_text(b)
    if t is None:
        return False
    if t.endswith("\n"):
        t = t[:-1]
    return t != "" and "\n" not in t


def count_lines(b):
    """Number of stderr lines (strict UTF-8, at most one trailing newline removed); -1 for bad UTF-8."""
    t = strict_text(b)
    if t is None:
        return -1
    if t == "":
        return 0
    if t.endswith("\n"):
        t = t[:-1]
    return len(t.split("\n"))


class Obj(list):
    """A JSON object read as an ordered list of (key, value) pairs."""


def json_pairs(b):
    """The stdout JSON line: strict UTF-8, no newline but at most one as the last byte, one JSON object.
    Returns the (key, value) pairs in order, or None."""
    t = strict_text(b)
    if t is None:
        return None
    if t.endswith("\n"):
        t = t[:-1]
    if t == "" or "\n" in t:
        return None
    try:
        v = json.loads(t, object_pairs_hook=Obj)
    except ValueError:
        return None
    return v if isinstance(v, Obj) else None


def line_text(b):
    t = strict_text(b)
    return t[:-1] if t is not None and t.endswith("\n") else t


# ---------------------------------------------------------------- record shape checks

def kind_ok(v, t):
    if t is int:
        return isinstance(v, int) and not isinstance(v, bool)
    if t is None:
        return v is None
    if isinstance(t, tuple):
        return any(kind_ok(v, x) for x in t)
    return isinstance(v, t)


def shape(rec, required, optional=None):
    optional = optional or {}
    if not isinstance(rec, dict):
        raise RecordError("record is not an object")
    for k in required:
        if k not in rec:
            raise RecordError(f"missing key {k!r}")
    for k, v in rec.items():
        if k in required:
            t = required[k]
        elif k in optional:
            t = optional[k]
        else:
            raise RecordError(f"unknown key {k!r}")
        if not kind_ok(v, t):
            raise RecordError(f"key {k!r} has the wrong type")


def check_delta(d):
    if not isinstance(d, dict):
        raise RecordError("delta is not an object")
    for k, v in d.items():
        if not isinstance(v, list) or any(not isinstance(a, str) for a in v):
            raise RecordError(f"delta entry {k!r} is not a list of attribute names")


def inside(p, d):
    d = d.rstrip("/")
    return p == d or p.startswith(d + "/")


# ---------------------------------------------------------------- verdict functions

def argv_mode(argv):
    """The mode of a valid argv: its one mode flag, else write. The values of --repo, --page and --slug are
    stepped over, so a value never reads as a flag."""
    flags = {"--check": "check", "--lint": "lint", "--emit-stripped": "emit"}
    modes, i = [], 0
    while i < len(argv):
        if not isinstance(argv[i], str):
            raise RecordError("argv holds a non-string")
        if argv[i] in ("--repo", "--page", "--slug"):
            i += 2
            continue
        if argv[i] in flags:
            modes.append(flags[argv[i]])
        i += 1
    if len(modes) > 1:
        raise RecordError("a valid argv holds two mode flags")
    return modes[0] if modes else "write"


def judge_cli(rec):
    """C-DASH-13. A refusal exits 2, prints nothing on stdout, one stderr line, changes nothing. A valid
    shape prints one JSON line and exits 0 in write mode and --emit-stripped, 0 or 1 in --check and --lint
    (R-DASH-01: exit 1 belongs to --check and --lint only); a repeated --slug counts once."""
    shape(rec, {"kind": str, "argv": list, "exit": int, "stdout": str, "stderr": str, "delta": dict},
          {"given_slugs": list, "slug_rows": list})
    check_delta(rec["delta"])
    if rec["kind"] not in ("refusal", "valid"):
        raise RecordError("kind must be refusal or valid")
    out, err = raw(rec["stdout"]), raw(rec["stderr"])
    codes = []
    if rec["kind"] == "refusal":
        if rec["exit"] != 2:
            codes.append("refusal_exit_not_2")
        if out != b"":
            codes.append("refusal_stdout_not_empty")
        if not one_line(err):
            codes.append("refusal_stderr_not_one_line")
        if rec["delta"]:
            codes.append("refusal_changed_paths")
        return codes
    if rec["exit"] not in (0, 1):
        codes.append("valid_exit_not_0_or_1")
    elif rec["exit"] == 1 and argv_mode(rec["argv"]) in ("write", "emit"):
        codes.append("valid_write_or_emit_exit_1")
    if json_pairs(out) is None:
        codes.append("valid_stdout_not_json_line")
    if "slug_rows" in rec:
        rows = rec["slug_rows"]
        if len(rows) != len(set(rows)):
            codes.append("slug_repeat_counted_twice")
        elif "given_slugs" in rec and rows != sorted(set(rec["given_slugs"])):
            codes.append("slug_rows_wrong")
    return codes


def page_rule_refuses(repo, page, isdir):
    """The C-DASH-14 formula: outside the real repo, inside its .truth/, or a folder."""
    return (not inside(page, repo)) or inside(page, repo.rstrip("/") + "/.truth") or isdir


def judge_page_rule(rec):
    """C-DASH-14. refused(X) <=> not inside(realpath(join(repo,X)), realpath(repo)) or inside(.., repo/.truth)
    or isdir(..). Paths in the record sit relative to the temp root."""
    shape(rec, {"mode": str, "page": str, "repo_real": str, "page_real": str, "page_isdir": bool,
                "exit": int, "stdout": str, "stderr": str, "delta": dict})
    check_delta(rec["delta"])
    if rec["mode"] not in MODES:
        raise RecordError("mode")
    refused = page_rule_refuses(rec["repo_real"], rec["page_real"], rec["page_isdir"])
    out, err = raw(rec["stdout"]), raw(rec["stderr"])
    codes = []
    if refused:
        if rec["exit"] != 2:
            codes.append("refused_exit_not_2")
        if out != b"":
            codes.append("refused_stdout_not_empty")
        if not one_line(err):
            codes.append("refused_stderr_not_one_line")
        if rec["delta"]:
            codes.append("refused_changed_paths")
        return codes
    want = (0,) if rec["mode"] in ("write", "emit") else (0, 1)
    if rec["exit"] not in want:
        codes.append("accepted_exit_unexpected")
    if json_pairs(out) is None:
        codes.append("accepted_stdout_not_json_line")
    return codes


def judge_json_line(rec):
    """C-DASH-15. The stdout line on exit 0 and 1: keys and order per mode, types, ok iff exit 0, out / page
    as typed (or the copy path for emit), changed and faults by their definitions; stdout empty on exit 2.
    When every string value holds only printable ASCII (U+0020 to U+007E), the text (one trailing newline
    removed) is json.dumps of its pairs, the form the spec prints for each mode (R-DASH-01, R-DASH-13,
    R-DASH-14; R-DASH-11 points to R-DASH-01's); the spec prints no line with any other character in a value,
    and JSON spells those more than one way, so the claim fixes no bytes for one."""
    shape(rec, {"mode": str, "typed": str, "exit": int, "stdout": str, "stderr": str},
          {"before": (str, None), "after": (str, None), "copy_before": (str, None), "copy_after": (str, None)})
    mode, code = rec["mode"], rec["exit"]
    if mode not in MODES:
        raise RecordError("mode")
    out, err = raw(rec["stdout"]), raw(rec["stderr"])
    if code == 2:
        return ["exit2_stdout_not_empty"] if out != b"" else []
    if code not in (0, 1):
        return ["exit_unexpected"]
    pairs = json_pairs(out)
    if pairs is None:
        return ["stdout_not_json_line"]
    codes = []
    text = line_text(out)
    if all(PRINTABLE_RE.fullmatch(v) for _, v in pairs if isinstance(v, str)) and json.dumps(dict(pairs)) != text:
        codes.append("line_not_example_form")
    want = ["ok", "page", "faults"] if mode == "lint" else ["ok", "out", "changed"]
    if [k for k, _ in pairs] != want:
        codes.append("keys_wrong")
        return codes
    val = dict(pairs)
    types = {"ok": bool, "page": str, "faults": int, "out": str, "changed": bool}
    typed_ok = {}
    for k in want:
        good = (type(val[k]) is int) if types[k] is int else (type(val[k]) is types[k])
        typed_ok[k] = good
    if not all(typed_ok.values()):
        codes.append("type_wrong")
    if typed_ok["ok"] and val["ok"] != (code == 0):
        codes.append("ok_exit_mismatch")
    if mode in ("write", "emit") and code == 1:
        codes.append("write_or_emit_exit_1")
    if mode == "lint":
        if typed_ok["page"] and val["page"] != rec["typed"]:
            codes.append("page_wrong")
        if typed_ok["faults"] and (val["faults"] != count_lines(err) or (val["faults"] == 0) != (code == 0)):
            codes.append("faults_mismatch")
        return codes
    if typed_ok["out"]:
        if val["out"] != (COPY if mode == "emit" else rec["typed"]):
            codes.append("out_wrong")
    if typed_ok["changed"]:
        if mode == "check":
            want_changed = code == 1
        elif mode == "write":
            if rec.get("before") is None or rec.get("after") is None:
                raise RecordError("write needs before and after")
            want_changed = rec["before"] != rec["after"]
        else:
            if "copy_before" not in rec or "copy_after" not in rec:
                raise RecordError("emit needs copy_before and copy_after")
            want_changed = rec["copy_before"] != rec["copy_after"]
        if val["changed"] != want_changed:
            codes.append("changed_mismatch")
    return codes


def judge_delta(rec):
    """C-DASH-16. delta(write) within {page}; delta(check) = delta(lint) = empty; delta(emit) within the
    ignore file, the lint folder and the copy; exit 2 changes nothing (but an emit I/O error may leave the
    ignore line); a copy never exists without the ignore line; no __pycache__."""
    shape(rec, {"mode": str, "exit": int, "printed_changed": (bool, None), "delta": dict, "page": str,
                "truth": str, "gitignore_after": (str, None), "io_error": bool})
    check_delta(rec["delta"])
    mode, code, delta, page, truth = rec["mode"], rec["exit"], rec["delta"], rec["page"], rec["truth"]
    if mode not in MODES:
        raise RecordError("mode")
    ignore, folder, copy = truth + "/.gitignore", truth + "/dashboard-lint", truth + "/" + COPY.split("/", 1)[1]
    allowed = {"write": {page}, "check": set(), "lint": set(), "emit": {ignore, folder, copy}}[mode]

    def io_exception(path):
        if mode != "emit" or not rec["io_error"]:
            return False
        return path == ignore or (path == folder and set(delta[path]) <= {"mtime"})

    codes = []
    for path in sorted(delta):
        if "__pycache__" in path.split("/") or path.endswith(".pyc"):
            codes.append("pycache:" + path)
        elif code == 2 and not io_exception(path):
            codes.append("exit2_changed:" + path)
        elif path not in allowed:
            codes.append("outside_set:" + path)
    if mode == "emit" and copy in delta:
        if "dashboard-lint/" not in (rec["gitignore_after"] or "").split("\n"):
            codes.append("copy_without_ignore")
    if mode == "write" and code in (0, 1) and page in delta and rec["printed_changed"] is not True:
        codes.append("page_changed_unprinted")
    return codes


def judge_region(rec):
    """C-DASH-17. Success only with one begin and one end marker, begin first; then region == W(block) and
    strip(after) == strip(before). Every other page exits 2 with bytes and mtime kept. A missing page
    exits 2 and no file appears."""
    shape(rec, {"before": (str, None), "after": (str, None), "exit": int,
                "mtime_before": (int, None), "mtime_after": (int, None)})
    before = None if rec["before"] is None else raw(rec["before"])
    after = None if rec["after"] is None else raw(rec["after"])
    code = rec["exit"]
    codes = []
    if before is None:
        if code != 2:
            codes.append("missing_page_exit_not_2")
        if after is not None:
            codes.append("page_created")
        return codes
    if not good_pair(before):
        if code != 2:
            codes.append("fault_exit_not_2")
        if after != before:
            codes.append("fault_bytes_changed")
        if rec["mtime_after"] != rec["mtime_before"]:
            codes.append("fault_mtime_moved")
        return codes
    if code != 0:
        return ["good_pair_not_0"]
    if after is None or not good_pair(after):
        return ["after_markers"]
    codes.extend(region_codes(region(after)))
    if strip(after) != strip(before):
        codes.append("outside_bytes_changed")
    return codes


def judge_stat(rec):
    """C-DASH-18. Same bytes: inode, bytes and mtime unchanged and 'changed' false. Else: new inode, same
    mode bits, no other path in the page folder, every outside byte kept, 'changed' true. Exit 2 is legal
    only when the record allows a refusal, and then nothing changed."""
    shape(rec, {"exit": int, "printed_changed": (bool, None), "refusal_ok": bool, "before": dict, "after": dict})
    st = {"ino": int, "mode": int, "mtime_ns": int, "bytes": str, "listing": list}
    shape(rec["before"], st)
    shape(rec["after"], st)
    b, a, code = rec["before"], rec["after"], rec["exit"]
    if code == 2:
        if not rec["refusal_ok"]:
            return ["exit_unexpected"]
        return ["exit2_changed"] if b != a else []
    if code != 0:
        return ["exit_unexpected"]
    same = b["bytes"] == a["bytes"]
    codes = []
    if same:
        if a["ino"] != b["ino"] or a["mtime_ns"] != b["mtime_ns"]:
            codes.append("noop_touched")
    elif a["ino"] == b["ino"]:
        codes.append("rewritten_in_place")
    if a["mode"] != b["mode"]:
        codes.append("mode_moved")
    if a["listing"] != b["listing"]:
        codes.append("extra_path")
    ob, oa = raw(b["bytes"]), raw(a["bytes"])
    if good_pair(ob) and (not good_pair(oa) or strip(oa) != strip(ob)):
        codes.append("outside_bytes_changed")
    if rec["printed_changed"] is not (not same):
        codes.append("changed_mismatch")
    return codes


# ---------------------------------------------------------------- site harness (claims 0.13)

TOML = (
    'schema = "truth-pipeline-config/1"\n\n[project]\nslug = "acme"\n\n[project.tiers]\nA = ["unit"]\nB = []\nC = []\n\n'
    '[tests]\ncommand = "true"\n\n[runners.main]\nkind = "local"\ndata = "synthetic"\nproof = []\n'
)
SPEC_MD = b"# Acme spec\n\nAcme ships a build dashboard.\n"
DESIGN_MD = b"# Acme design\n\nOne page. No design elements yet.\n"
FIELDS = {
    "gate": ["slug", "stage", "checker", "status", "input_hash", "at"],
    "signoff": ["slug", "element_id", "decision_id", "verdict", "at"],
    "link": ["slug", "from_kind", "from_id", "at"],
    "item": ["gate_id", "status", "at"],
}
REPLAY_SNIPPET = (
    "import json, sys\n"
    "sys.path.insert(0, sys.argv[1])\n"
    "sys.dont_write_bytecode = True\n"
    "import gate_phase\n"
    "fault, rows, free = gate_phase.replay_record(sys.argv[2])\n"
    "print(json.dumps({'fault': fault}))\n"
)


def env_path():
    return {"PATH": os.environ.get("PATH", "/usr/bin:/bin")}


def sha_bytes(b):
    return hashlib.sha256(b).hexdigest()


def sha_file(p):
    with open(p, "rb") as f:
        return sha_bytes(f.read())


def read_bytes(p):
    try:
        with open(p, "rb") as f:
            return f.read()
    except FileNotFoundError:
        return None


def write_bytes(p, data):
    os.makedirs(os.path.dirname(p), exist_ok=True)
    with open(p, "wb") as f:
        f.write(data)


def field_break(rec):
    """A replayed row that misses a field the dashboard reads (R-DASH-03, C-DASH-20), or None."""
    op = rec.get("op")
    for k in FIELDS.get(op, []):
        v = rec.get(k)
        if k == "gate_id":
            if type(v) is not int:
                return f"{op}.{k} is not an integer"
        elif not isinstance(v, str):
            return f"{op}.{k} is not a string"
    if op in FIELDS and not rec.get("at"):
        return f"{op}.at is empty"
    if op == "gate" and rec.get("status") not in ("pass", "fail"):
        return "gate.status is neither pass nor fail"
    if op == "signoff" and rec.get("verdict") not in ("yes", "no"):
        return "signoff.verdict is neither yes nor no"
    return None


def good_ledger_problem(scripts_dir, jsonl, want_slugs=None):
    """None when the ledger replays with no fault, breaks no field rule, names at least one slug and (with
    want_slugs) exactly those slugs, each with at least one gate row. Else a text. The replay runs in its own
    process, so the pinned module never loads into this one."""
    p = subprocess.run([sys.executable, "-I", "-B", "-c", REPLAY_SNIPPET, scripts_dir, jsonl], cwd=os.path.dirname(jsonl),
                       env=env_path(), stdin=subprocess.DEVNULL, capture_output=True, timeout=60)
    if p.returncode != 0:
        return "replay oracle crashed: " + p.stderr.decode("utf-8", "replace")[-300:]
    fault = json.loads(p.stdout.decode("utf-8"))["fault"]
    if fault is not None:
        return "replay fault: " + fault
    slugs, gate_slugs = set(), set()
    for text in read_bytes(jsonl).decode("utf-8").split("\n"):
        if not text.strip():
            continue
        rec = json.loads(text)
        why = field_break(rec)
        if why:
            return "field rule: " + why
        if isinstance(rec.get("slug"), str):
            slugs.add(rec["slug"])
            if rec["op"] == "gate":
                gate_slugs.add(rec["slug"])
    if not slugs:
        return "no slug in any row"
    if want_slugs is not None and (slugs != set(want_slugs) or gate_slugs != set(want_slugs)):
        return f"slugs {sorted(slugs)} / gate slugs {sorted(gate_slugs)} differ from {sorted(want_slugs)}"
    return None


def pin_problems(folder):
    bad = []
    for name, digest in PINS.items():
        p = os.path.join(folder, name)
        if not os.path.isfile(p):
            bad.append(f"{name} missing")
        elif sha_file(p) != digest:
            bad.append(f"{name} differs from its pinned hash")
    return bad


def _ledger_cli(scripts_dir, repo, cwd, args, slug=None, ok=(0, 1)):
    cmd = [sys.executable, "-I", "-B", os.path.join(scripts_dir, "ledger.py"), "--repo", repo]
    if slug:
        cmd += ["--slug", slug]
    p = subprocess.run(cmd + list(args), cwd=cwd, env=env_path(), stdin=subprocess.DEVNULL, capture_output=True, timeout=60)
    if p.returncode not in ok:
        pytest.fail(f"ledger.py {args} exited {p.returncode}: {p.stdout[-200:]!r} {p.stderr[-200:]!r}")
    return p


@pytest.fixture(scope="session")
def base_repo(tmp_path_factory):
    """One good repo built once through the real ledger CLI: two slugs (a, b), each with gate rows, a design doc,
    a minimal pipeline.toml, the db and the ignore file the CLI makes. Every test copies it."""
    bad = pin_problems(SCRIPTS)
    if bad:
        pytest.fail("pinned scripts changed: " + "; ".join(bad))
    root = os.path.realpath(str(tmp_path_factory.mktemp("cli-base")))
    repo = os.path.join(root, "acme")
    write_bytes(os.path.join(repo, "docs", "spec.md"), SPEC_MD)
    write_bytes(os.path.join(repo, "docs", "design", "acme.md"), DESIGN_MD)
    cli = lambda args, slug=None: _ledger_cli(SCRIPTS, repo, root, args, slug)
    cli(["init"])
    gate = ["gate", "--checker", "acme-check", "--status", "pass", "--input", "docs/spec.md"]
    cli(gate + ["--stage", "spec"], "a")
    cli(gate + ["--stage", "review"], "a")
    cli(gate + ["--stage", "spec"], "b")
    jsonl = os.path.join(repo, ".truth", "ledger.jsonl")
    rows = [json.loads(t) for t in read_bytes(jsonl).decode("utf-8").split("\n") if t.strip()]
    for i, rec in enumerate(rows, 1):  # a fixed, old "at" so a new row always moves the ledger time
        rec["at"] = "2026-01-01T00:00:%02d" % i
    write_bytes(jsonl, "".join(json.dumps(r, sort_keys=True) + "\n" for r in rows).encode("utf-8"))
    cli(["rebuild"])
    write_bytes(os.path.join(repo, ".truth", "pipeline.toml"), TOML.encode("utf-8"))
    why = good_ledger_problem(SCRIPTS, jsonl, want_slugs=("a", "b"))
    if why:
        pytest.fail("the base ledger is not a good two-slug ledger: " + why)
    return repo


class Run:
    def __init__(self, argv, code, out, err, delta):
        self.argv, self.exit, self.out, self.err, self.delta = argv, code, out, err, delta

    def line(self):
        """The stdout JSON line as a dict, or None."""
        pairs = json_pairs(self.out)
        return None if pairs is None else dict(pairs)

    def printed_changed(self):
        line = self.line()
        v = None if line is None else line.get("changed")
        return v if isinstance(v, bool) else None


class Site:
    """One fresh temp root T holding the repo R (T/acme), the script folder S (T/pipeline/scripts) with the
    templates beside it, a file outside R (T/x.html) and, per run, a fresh empty working folder."""

    def __init__(self, root, base):
        self.T = os.path.realpath(str(root))
        self.R = os.path.join(self.T, "acme")
        self.S = os.path.join(self.T, "pipeline", "scripts")
        self.truth = os.path.join(self.R, ".truth")
        self.page = os.path.join(self.R, *PAGE.split("/"))
        self.n = 0
        self._ready = False
        shutil.copytree(base, self.R, symlinks=True)
        os.makedirs(self.S)
        for name in sorted(os.listdir(SCRIPTS)):
            p = os.path.join(SCRIPTS, name)
            if os.path.isfile(p) and not os.path.islink(p) and not name.startswith("test_"):
                shutil.copy(p, os.path.join(self.S, name))
        if os.path.isfile(TEMPLATE):
            os.makedirs(os.path.join(self.T, "pipeline", "templates"))
            shutil.copy(TEMPLATE, os.path.join(self.T, "pipeline", "templates", "build-dashboard.html"))
        write_bytes(os.path.join(self.T, "x.html"), b"<p>outside the repo</p>\n")

    # ---- readiness: every check that cannot run FAILS (claims 0.14)
    def check_ready(self):
        if self._ready:
            return
        if not REPO_PATH_RE.fullmatch(self.R):
            pytest.fail(f"the repo path {self.R!r} holds a character outside [A-Za-z0-9_@%+=:,./-]")
        bad = pin_problems(self.S)
        if bad:
            pytest.fail("pinned scripts changed: " + "; ".join(bad))
        if not os.path.isfile(os.path.join(self.S, "dashboard.py")):
            pytest.fail("skills/pipeline/scripts/dashboard.py does not exist: the script under test is not built")
        self._ready = True

    def starter(self):
        if not os.path.isfile(TEMPLATE):
            pytest.fail("skills/pipeline/templates/build-dashboard.html does not exist: the starter page is not built")
        return read_bytes(TEMPLATE)

    # ---- paths
    def rel(self, p):
        return os.path.relpath(p, self.T).replace(os.sep, "/")

    def inrepo(self, rel):
        return os.path.join(self.R, *rel.split("/"))

    def sym(self, argv):
        """argv with the temp paths replaced by {R} and {T}, so a stored record holds no machine path."""
        return [a.replace(self.R, "{R}").replace(self.T, "{T}") for a in argv]

    # ---- page and state
    def place_page(self, what="starter", mode=None, rel=PAGE):
        data = self.starter() if what == "starter" else (P0 if what == "p0" else what)
        p = self.inrepo(rel)
        write_bytes(p, data)
        if mode is not None:
            os.chmod(p, mode)
        return p

    def page_bytes(self, rel=PAGE):
        return read_bytes(self.inrepo(rel))

    def page_stat(self, rel=PAGE):
        """A fresh os.stat of the page (never the script's own word), with the page folder's listing."""
        p = self.inrepo(rel)
        st = os.stat(p)
        return {"ino": st.st_ino, "mode": stat.S_IMODE(st.st_mode), "mtime_ns": st.st_mtime_ns,
                "bytes": latin(read_bytes(p)), "listing": sorted(os.listdir(os.path.dirname(p)))}

    def gitignore(self):
        b = read_bytes(os.path.join(self.truth, ".gitignore"))
        return None if b is None else latin(b)

    def drop_db(self):
        p = os.path.join(self.truth, "ledger.db")
        if os.path.exists(p):
            os.remove(p)

    def ledger(self, *args, slug=None, ok=(0, 1)):
        """A real ledger.py call. It needs the db, or a row would reuse an id, so a missing db is rebuilt first."""
        if not os.path.exists(os.path.join(self.truth, "ledger.db")):
            _ledger_cli(self.S, self.R, self.T, ["rebuild"])
        return _ledger_cli(self.S, self.R, self.T, args, slug, ok)

    def add_row(self, slug="a", stage="review", status="fail"):
        return self.ledger("gate", "--stage", stage, "--checker", "acme-check", "--status", status,
                           "--input", "docs/spec.md", slug=slug)

    def jsonl_path(self):
        return os.path.join(self.truth, "ledger.jsonl")

    def append_raw(self, data):
        with open(self.jsonl_path(), "ab") as f:
            f.write(data)

    # ---- snapshot, freeze, delta (claims 0.13)
    def freeze(self):
        """Set every modification time under T to one old value, so any touch moves it."""
        for dirpath, dirnames, filenames in os.walk(self.T, topdown=False):
            for name in filenames + dirnames + [""]:
                p = os.path.join(dirpath, name) if name else dirpath
                try:
                    os.utime(p, ns=(OLD_NS, OLD_NS), follow_symlinks=False)
                except (NotImplementedError, OSError):
                    pass

    def snapshot(self):
        snap = {}

        def entry(p):
            st = os.lstat(p)
            mode = stat.S_IMODE(st.st_mode)
            if stat.S_ISLNK(st.st_mode):
                return ("link", os.readlink(p), mode, st.st_mtime_ns, st.st_ino)
            if stat.S_ISDIR(st.st_mode):
                return ("dir", "", mode, st.st_mtime_ns, st.st_ino)
            try:
                digest = sha_file(p) if stat.S_ISREG(st.st_mode) else "special"
            except OSError:
                digest = "unreadable"
            return ("file", digest, mode, st.st_mtime_ns, st.st_ino)

        def walk(d):
            try:
                names = sorted(os.listdir(d))
            except OSError:
                return
            for name in names:
                p = os.path.join(d, name)
                snap[self.rel(p)] = e = entry(p)
                if e[0] == "dir":
                    walk(p)

        snap["."] = entry(self.T)
        walk(self.T)
        return snap

    @staticmethod
    def delta(before, after):
        """Paths whose entry differs, each with its attributes. A folder whose entry differs only in its
        modification time is left out when a path directly inside it is in the delta (claims 0.13)."""
        d = {}
        for p in set(before) | set(after):
            b, a = before.get(p), after.get(p)
            if b is None:
                d[p] = ["+"]
            elif a is None:
                d[p] = ["-"]
            else:
                attrs = [n for n, i in (("type", 0), ("content", 1), ("mode", 2), ("inode", 4), ("mtime", 3)) if b[i] != a[i]]
                if attrs:
                    d[p] = attrs
        for p in list(d):
            if d[p] == ["mtime"]:
                if any(q != p and q.rsplit("/", 1)[0] == p for q in d):
                    del d[p]
        return d

    def pycache_paths(self):
        return sorted(p for p in self.snapshot() if "__pycache__" in p.split("/") or p.endswith(".pyc"))

    # ---- the run
    def run(self, argv):
        self.check_ready()
        self.n += 1
        cwd = os.path.join(self.T, f"cwd{self.n}")
        os.mkdir(cwd)
        self.freeze()
        before = self.snapshot()
        cmd = [sys.executable, "-I", os.path.join(self.S, "dashboard.py")] + list(argv)
        try:
            p = subprocess.run(cmd, cwd=cwd, env=env_path(), stdin=subprocess.DEVNULL, capture_output=True, timeout=60)
        except subprocess.TimeoutExpired:
            pytest.fail(f"dashboard.py {self.sym(argv)} ran longer than 60 s")
        after = self.snapshot()
        return Run(list(argv), p.returncode, p.stdout, p.stderr, self.delta(before, after))

    def argv(self, mode="write", page=PAGE, slugs=()):
        a = ["--repo", self.R, "--page", page] + MODE_FLAG[mode]
        for s in slugs:
            a += ["--slug", s]
        return a


@pytest.fixture
def site(tmp_path_factory, base_repo):
    return Site(tmp_path_factory.mktemp("t"), base_repo)


# ---------------------------------------------------------------- records built from real runs

def rec_delta(s, mode, r, page=None, io_error=False):
    return {"mode": mode, "exit": r.exit, "printed_changed": r.printed_changed(), "delta": r.delta,
            "page": s.rel(page or s.page), "truth": s.rel(s.truth), "gitignore_after": s.gitignore(), "io_error": io_error}


def rec_json(s, mode, typed, r, **extra):
    rec = {"mode": mode, "typed": typed, "exit": r.exit, "stdout": latin(r.out), "stderr": latin(r.err)}
    rec.update(extra)  # before / after (write), copy_before / copy_after (emit); None allowed
    return rec


def rec_cli(s, kind, argv, r, **extra):
    rec = {"kind": kind, "argv": s.sym(argv), "exit": r.exit, "stdout": latin(r.out), "stderr": latin(r.err),
           "delta": r.delta}
    rec.update(extra)
    return rec


def rec_page(s, mode, typed_page, r, repo=None, page_abs=None):
    """C-DASH-14 record: the real paths of repo and page, relative to the temp root, and whether the page is a folder."""
    repo_abs = repo or s.R
    page_abs = page_abs or os.path.join(repo_abs, typed_page)
    repo_real, page_real = os.path.realpath(repo_abs), os.path.realpath(page_abs)
    return {"mode": mode, "page": typed_page, "repo_real": s.rel(repo_real), "page_real": s.rel(page_real),
            "page_isdir": os.path.isdir(page_real), "exit": r.exit, "stdout": latin(r.out),
            "stderr": latin(r.err), "delta": r.delta}


def rec_stat(r, before, after, refusal_ok=False):
    return {"exit": r.exit, "printed_changed": r.printed_changed(), "refusal_ok": refusal_ok,
            "before": before, "after": after}


def expect_ok(rec_judge, rec, what=""):
    got = rec_judge(rec)
    assert got == [], f"{what} violates {got}"


def opt_latin(b):
    return None if b is None else latin(b)


def live_run(s, argv, mode, typed=None, page_rel=PAGE, judge_files=True):
    """Run once; apply the C-DASH-15 line judge and the C-DASH-16 delta judge to the real run."""
    copy_p = os.path.join(s.truth, "dashboard-lint", "page-stripped.html")
    b_page, b_copy = s.page_bytes(page_rel), read_bytes(copy_p)
    r = s.run(argv)
    a_page, a_copy = s.page_bytes(page_rel), read_bytes(copy_p)
    typed = typed if typed is not None else argv[argv.index("--page") + 1]
    extra = {}
    if mode == "write":
        extra = {"before": opt_latin(b_page), "after": opt_latin(a_page)}
    elif mode == "emit":
        extra = {"copy_before": opt_latin(b_copy), "copy_after": opt_latin(a_copy)}
    got = judge_json_line(rec_json(s, mode, typed, r, **extra))
    assert got == [], f"{s.sym(argv)}: stdout line violates {got}: {r.out!r} {r.err!r}"
    if judge_files:
        got = judge_delta(rec_delta(s, mode, r, page=s.inrepo(page_rel)))
        assert got == [], f"{s.sym(argv)}: files violate {got}"
    return r


# ================================================================ stored known-bad records (claims section 5)

_CASES = {}


def load_cases(claim):
    """The stored cases of one claim as {letter: (name, bad, good)}. A missing file FAILS (never skips); a
    malformed file raises RecordError, so a fixture can never go red by a parse error alone."""
    path = os.path.join(FIXDIR, f"{claim}.cli.json")
    data = read_bytes(path)
    if data is None:
        pytest.fail(f"fixtures/known-bad-build-dashboard/{claim}.cli.json is missing")
    try:
        doc = json.loads(data.decode("utf-8"))
    except (UnicodeDecodeError, ValueError) as e:
        raise RecordError(f"{claim}.cli.json does not parse: {e}")
    if not isinstance(doc, dict) or set(doc) != {"claim", "cases"} or doc["claim"] != claim or not isinstance(doc["cases"], list):
        raise RecordError(f"{claim}.cli.json has the wrong top-level shape")
    cases = {}
    for c in doc["cases"]:
        if not isinstance(c, dict) or set(c) != {"name", "bad", "good"} or not isinstance(c["name"], str):
            raise RecordError("a case holds exactly name, bad and good")
        m = re.fullmatch(r"([a-z])_[a-z0-9_]+", c["name"])
        if not m or m.group(1) in cases:
            raise RecordError(f"bad or repeated case name {c['name']!r}")
        cases[m.group(1)] = (c["name"], c["bad"], c["good"])
    return cases


def case_of(claim, letter):
    if claim not in _CASES:
        _CASES[claim] = load_cases(claim)
    if letter not in _CASES[claim]:
        pytest.fail(f"{claim}: the fixture holds no case {letter!r}")
    return _CASES[claim][letter]


def check_known_bad(claim, letter, judge, expect):
    """The stored bad record must FAIL the verdict function with the exact hand-derived list (kept in this file,
    never in the fixture); its stored good twin must judge []."""
    name, bad, good = case_of(claim, letter)
    got = judge(bad)
    assert got == expect[letter], f"{claim} {name}: the stored bad record judges {got}, want {expect[letter]}"
    got = judge(good)
    assert got == [], f"{claim} {name}: its good twin judges {got}, want []"


def claim_bf_letters(claim):
    """The letters of the B_f list in the claim's own section of the claims doc, in order. A missing doc,
    section or list FAILS, so the doc, this file's list and the fixture cannot drift apart unseen."""
    data = read_bytes(CLAIMS_DOC)
    if data is None:
        pytest.fail("docs/specs/build-dashboard-claims.md is missing")
    for sec in re.split(r"(?m)^#### (?=C-DASH-)", data.decode("utf-8"))[1:]:
        if re.match(re.escape(claim) + r" ", sec):
            start = sec.find("\n**B_f")
            stop = sec.find("\nB_o:", start)
            if start < 0 or stop < 0:
                pytest.fail(f"{claim}: the claims doc section holds no B_f list followed by B_o")
            return re.findall(r"(?m)^([a-z])\. ", sec[start:stop])
    pytest.fail(f"{claim}: no section in the claims doc")


def check_fixture_sound(claim, judge, expect):
    """The fixture holds exactly the lettered cases of the claim (the B_f list of the claims doc, the same
    letters as this file's list), no machine path, a bad record that differs from its twin, and records the
    verdict function accepts as well-formed."""
    cases = load_cases(claim)
    assert sorted(cases) == sorted(expect), f"{claim}: fixture cases {sorted(cases)} differ from {sorted(expect)}"
    doc = claim_bf_letters(claim)
    assert doc == sorted(set(doc)) == sorted(expect), (
        f"{claim}: the claims doc's B_f letters {doc} differ from this file's {sorted(expect)}")
    text = read_bytes(os.path.join(FIXDIR, f"{claim}.cli.json")).decode("utf-8")
    assert not MACHINE_PATH_RE.search(text), f"{claim}: the fixture holds a machine path"
    for letter, (name, bad, good) in cases.items():
        assert bad != good, f"{claim} {name}: bad and good records are equal"
        judge(bad)
        judge(good)  # RecordError when malformed


# ================================================================ harness self-tests (can the machinery say NO?)

def test_c_dash_13_harness_pins_hold():
    """C-DASH-13 harness (claims 0.2): the eight pinned scripts keep their recorded SHA-256. Every live test
    re-checks the copies in its own tree; this reads the plugin's files, so a changed pin fails here first."""
    assert pin_problems(SCRIPTS) == []


def test_c_dash_13_harness_base_repo_is_a_good_two_slug_repo(base_repo):
    """C-DASH-13 harness (claims 0.13): the repo every live test copies was made by the real ledger CLI and holds
    a good two-slug ledger: it replays with no fault, breaks no field rule, names exactly the slugs a and b, each
    with a gate row; the db and the ignore file the CLI makes exist."""
    jsonl = os.path.join(base_repo, ".truth", "ledger.jsonl")
    assert good_ledger_problem(SCRIPTS, jsonl, want_slugs=("a", "b")) is None
    assert os.path.isfile(os.path.join(base_repo, ".truth", "ledger.db"))
    assert read_bytes(os.path.join(base_repo, ".truth", ".gitignore")) == b"ledger.db\n"


def test_c_dash_13_harness_ledger_oracle_says_no(base_repo, tmp_path):
    """C-DASH-13 harness (claims 0.13, R6): the good-ledger oracle that gates every live test can say NO. A ledger
    with a line that is no JSON, a missing final newline, a bad status, no rows, or other slugs than wanted is
    refused with its own reason, while the untouched ledger passes."""
    good = read_bytes(os.path.join(base_repo, ".truth", "ledger.jsonl"))
    path = os.path.join(str(tmp_path), "ledger.jsonl")

    def problem(data, want=("a", "b")):
        write_bytes(path, data)
        return good_ledger_problem(SCRIPTS, path, want_slugs=want)

    assert problem(good) is None
    assert "replay fault" in problem(good + b"not json\n")
    assert "replay fault" in problem(good.rstrip(b"\n"))
    assert "field rule" in problem(good.replace(b'"status": "pass"', b'"status": "maybe"', 1))
    assert problem(b"") is not None
    assert "differ" in problem(good, want=("a", "b", "c"))


def test_c_dash_16_harness_delta_sees_every_seeded_change(site):
    """C-DASH-16 harness (claims 0.13, R6): the snapshot and delta machinery behind every "nothing changed" check
    can say NO. Each seeded change shows in the delta (content, mode, type, a new path, a removed path, a swapped
    inode, a link target, a bare touch), no change gives an empty delta, and a folder whose entry moved only in
    its modification time stays out of the delta only when a path directly inside it changed."""
    s = site
    page = s.place_page("p0")
    folder = os.path.dirname(page)
    other = os.path.join(folder, "other.html")
    link = os.path.join(s.R, "docs", "ln")
    os.symlink(os.path.join(s.T, "x.html"), link)
    key = s.rel

    def seeded(change):
        s.freeze()
        before = s.snapshot()
        change()
        return Site.delta(before, s.snapshot())

    s.freeze()
    for p, e in s.snapshot().items():
        assert e[3] == OLD_NS, f"freeze left {p} with a newer modification time"
    assert seeded(lambda: None) == {}
    d = seeded(lambda: write_bytes(page, P0 + b"x"))
    assert list(d) == [key(page)] and "content" in d[key(page)]
    d = seeded(lambda: os.utime(page, None))
    assert d == {key(page): ["mtime"]}
    cur = stat.S_IMODE(os.stat(page).st_mode)  # a new mode that differs from the current one, whatever the umask
    d = seeded(lambda: os.chmod(page, 0o640 if cur != 0o640 else 0o600))
    assert list(d) == [key(page)] and "mode" in d[key(page)]
    d = seeded(lambda: write_bytes(other, b"new"))
    assert d == {key(other): ["+"]}, "a new path shows, and its folder's mtime-only entry drops out"
    d = seeded(lambda: os.remove(other))
    assert d == {key(other): ["-"]}

    def swap():
        tmp = page + ".new"
        write_bytes(tmp, read_bytes(page))
        os.replace(tmp, page)

    d = seeded(swap)
    assert list(d) == [key(page)] and "inode" in d[key(page)] and "content" not in d[key(page)]

    def retarget():
        os.remove(link)
        os.symlink(os.path.join(s.T, "acme"), link)

    d = seeded(retarget)
    assert list(d) == [key(link)] and "content" in d[key(link)]

    def to_dir():
        os.remove(other) if os.path.exists(other) else None
        os.mkdir(other)

    d = seeded(to_dir)
    assert d == {key(other): ["+"]}
    d = seeded(lambda: (os.rmdir(other), write_bytes(other, b"f")))
    assert list(d) == [key(other)] and "type" in d[key(other)]
    d = seeded(lambda: os.utime(folder, ns=(1, 1)))
    assert d == {key(folder): ["mtime"]}, "a folder touched alone stays in the delta"


# ================================================================ C-DASH-13  CLI shapes and usage refusals

BAD_SLUGS = ["", "-a", ".a", "_a", "a b", "a\n", "ä", "a/b", "a\\b"]
GOOD_SLUGS = ["a", "A9", "a.b-c_d", "9"]

EXPECT_13 = {
    "a": ["refusal_exit_not_2", "refusal_stdout_not_empty", "refusal_stderr_not_one_line"],
    "b": ["refusal_exit_not_2", "refusal_stdout_not_empty", "refusal_stderr_not_one_line"],
    "c": ["refusal_stdout_not_empty"],
    "d": ["refusal_stderr_not_one_line"],
    "e": ["refusal_exit_not_2", "refusal_stdout_not_empty", "refusal_stderr_not_one_line"],
    "f": ["refusal_exit_not_2", "refusal_stdout_not_empty", "refusal_stderr_not_one_line"],
    "g": ["refusal_exit_not_2", "refusal_stdout_not_empty", "refusal_stderr_not_one_line"],
    "h": ["refusal_changed_paths"],
    "i": ["valid_exit_not_0_or_1", "valid_stdout_not_json_line"],
    "j": ["slug_repeat_counted_twice"],
    "k": ["refusal_stderr_not_one_line"],
    "l": ["valid_write_or_emit_exit_1"],
}


def put_starter(s):
    return s.place_page("starter")


def control(s, why="control"):
    """T2: the script runs on this site. A valid --check exits 0 or 1 and prints one JSON line, so a script that
    refuses everything (or does not exist) cannot pass a refusal check by accident."""
    r = s.run(s.argv("check"))
    assert r.exit in (0, 1) and json_pairs(r.out) is not None, (
        f"{why}: the valid --check exited {r.exit}: out={r.out!r} err={r.err!r}")
    return r


def named_refusals(s):
    """(why, argv) for each named usage refusal of C-DASH-13 (R-DASH-01's list). The refusal predicate is the
    list itself, never read from the script."""
    R, P, T = s.R, PAGE, s.T
    afile = os.path.join(T, "x.html")
    gone = os.path.join(T, "no-such-folder")
    ok = ["--repo", R, "--page", P]
    return [
        ("unknown flag", ok + ["--bogus"]),
        ("abbreviated --repo", ["--rep", R, "--page", P]),
        ("abbreviated --page", ["--repo", R, "--pag", P]),
        ("abbreviated --check", ok + ["--chec"]),
        ("abbreviated --emit-stripped", ok + ["--emit"]),
        ("abbreviated --slug", ok + ["--slu", "a"]),
        ("slug a/b", ok + ["--slug", "a/b"]),
        ("--check twice", ok + ["--check", "--check"]),
        ("--lint twice", ok + ["--lint", "--lint"]),
        ("--emit-stripped twice", ok + ["--emit-stripped", "--emit-stripped"]),
        ("--check --lint", ok + ["--check", "--lint"]),
        ("--lint --emit-stripped", ok + ["--lint", "--emit-stripped"]),
        ("--check --emit-stripped", ok + ["--check", "--emit-stripped"]),
        ("--lint --slug a", ok + ["--lint", "--slug", "a"]),
        ("--emit-stripped --slug a", ok + ["--emit-stripped", "--slug", "a"]),
        ("missing --page", ["--repo", R]),
        ("missing --repo", ["--page", P]),
        ("no arguments at all", []),
        ("--repo names a file", ["--repo", afile, "--page", P]),
        ("--repo names nothing", ["--repo", gone, "--page", P]),
        ("valueless --page at the end", ["--repo", R, "--page"]),
        ("valueless --repo at the end", ["--page", P, "--repo"]),
        ("valueless --slug at the end", ok + ["--slug"]),
        ("a bare word after", ok + ["extra"]),
        ("a bare word first", ["extra"] + ok),
        ("--repo twice", ["--repo", R, "--repo", R, "--page", P]),
        ("--page twice", ["--repo", R, "--page", P, "--page", P]),
        ("--page leaves the repo", ["--repo", R, "--page", "../x.html"]),
        ("--page= form with a bad page", ["--repo", R, "--page=../x.html"]),
        ("-h alone", ["-h"]),
        ("--help alone", ["--help"]),
        ("valid write plus -h", ok + ["-h"]),
        ("valid write plus --help", ok + ["--help"]),
        ("-h first", ["-h"] + ok),
        ("--help in the middle", ["--repo", R, "--help", "--page", P]),
        ("valid --check plus -h", ok + ["--check", "-h"]),
        ("valid --lint plus --help", ok + ["--lint", "--help"]),
    ]


def test_c_dash_13_named_refusals_exit_2_and_touch_nothing(site):
    """C-DASH-13: each named usage refusal (unknown flag, abbreviation, repeats, two modes, --slug with --lint or
    --emit-stripped, missing flag, a file or nothing as --repo, a flag cut off, a bare word, --help beside a
    valid call, --page=../x.html) exits 2 with empty stdout, ONE stderr line and no changed path anywhere in T."""
    s = site
    put_starter(s)
    control(s)
    broken = []
    for why, argv in named_refusals(s):
        r = s.run(argv)
        got = judge_cli(rec_cli(s, "refusal", argv, r))
        if got:
            broken.append((why, got, r.exit, r.out[:80], r.err[:160], r.delta))
    assert not broken, f"refusals that break the claim: {broken}"


def test_c_dash_13_help_is_the_one_stderr_line_never_stdout(site):
    """C-DASH-13: -h and --help, first, in the middle or last beside a valid write, check, lint or emit call,
    exit 2; the help text is the one stderr line (never several, never stdout) and nothing changes."""
    s = site
    put_starter(s)
    control(s)
    for flag in ("-h", "--help"):
        for mode in MODES:
            base = s.argv(mode)
            for pos in (0, 2, len(base)):
                argv = base[:pos] + [flag] + base[pos:]
                r = s.run(argv)
                assert r.exit == 2 and r.out == b"" and one_line(r.err) and r.delta == {}, (
                    f"{s.sym(argv)}: exit {r.exit}, out {r.out!r}, err {r.err!r}, delta {r.delta}")


def test_c_dash_13_bad_slugs_refuse(site):
    """C-DASH-13: a --slug value that does not match [A-Za-z0-9][A-Za-z0-9._-]* in full (empty, leading dash, dot
    or underscore, a space, a trailing newline, a non-ASCII letter, a slash, a backslash) exits 2 with empty
    stdout, one stderr line and nothing changed, in write and --check mode."""
    s = site
    put_starter(s)
    control(s)
    for slug in BAD_SLUGS:
        assert not SLUG_RE.fullmatch(slug), f"the test's own list holds a good slug {slug!r}"
        for mode in ("write", "check"):
            argv = s.argv(mode, slugs=[slug])
            r = s.run(argv)
            got = judge_cli(rec_cli(s, "refusal", argv, r))
            assert got == [], f"slug {slug!r} {mode}: {got}: exit {r.exit}, out {r.out!r}, err {r.err!r}, delta {r.delta}"


def test_c_dash_13_good_slugs_run_and_are_named(site):
    """C-DASH-13: the slugs a, A9, a.b-c_d and 9 pass the slug rule: write exits 0 with the JSON line, the data
    block names exactly that slug (a slug no row names shows as a row), and --check right after exits 0."""
    s = site
    put_starter(s)
    for slug in GOOD_SLUGS:
        assert SLUG_RE.fullmatch(slug)
        r = live_run(s, s.argv("write", slugs=[slug]), "write")
        assert r.exit == 0, f"slug {slug!r}: write exited {r.exit}: {r.err!r}"
        names = [e["slug"] for e in read_block(s.page_bytes())["slugs"]]
        assert names == [slug], f"slug {slug!r}: the block names {names}"
        r = live_run(s, s.argv("check", slugs=[slug]), "check")
        assert r.exit == 0, f"slug {slug!r}: --check right after the write exited {r.exit}: {r.err!r}"


def test_c_dash_13_four_shapes_in_any_flag_order(site):
    """C-DASH-13: on a good two-slug ledger with the starter copy, every flag order of the four CLI shapes (write
    with no --slug or two, --check with no --slug or one, --lint, --emit-stripped) prints the JSON line and exits
    0 in write mode and --emit-stripped, 0 or 1 in --check and --lint (a permuted order is never a refusal)."""
    s = site
    put_starter(s)
    repo, page = ("--repo", s.R), ("--page", PAGE)
    shapes = {
        "write": [repo, page],
        "write+2 slugs": [repo, page, ("--slug", "a"), ("--slug", "b")],
        "check": [repo, page, ("--check",)],
        "check+slug": [repo, page, ("--check",), ("--slug", "a")],
        "lint": [repo, page, ("--lint",)],
        "emit": [repo, page, ("--emit-stripped",)],
    }
    runs = 0
    for shape_name, units in shapes.items():
        for perm in itertools.permutations(units):
            argv = [t for u in perm for t in u]
            r = s.run(argv)
            got = judge_cli(rec_cli(s, "valid", argv, r))
            assert got == [], f"{shape_name} {s.sym(argv)}: {got}: exit {r.exit}, out {r.out!r}, err {r.err!r}"
            runs += 1
    assert runs == 2 + 24 + 6 + 24 + 6 + 6


def test_c_dash_13_repeated_slug_counts_once(site):
    """C-DASH-13: --slug a --slug a yields one slug row named a (never two): slugs(--slug a --slug a) = ["a"]."""
    s = site
    put_starter(s)
    for slug in ("a", "b", "9"):
        argv = s.argv("write", slugs=[slug, slug])
        r = s.run(argv)
        rows = [e["slug"] for e in read_block(s.page_bytes())["slugs"]]
        rec = rec_cli(s, "valid", argv, r, given_slugs=[slug, slug], slug_rows=rows)
        assert judge_cli(rec) == [], f"--slug {slug} twice: rows {rows}, exit {r.exit}, err {r.err!r}"
        assert rows == [slug]


# ---- the seeded walk

WALK_SEED = int(os.environ.get("TRUTH_WALK_SEED", "1304"))
WALK_VALID, WALK_REFUSED = 60, 160  # claims floors: 200 distinct, 40 in the shapes, 100 refusals


def walk_units(s):
    R, T = s.R, s.T
    return {
        "repo": ("--repo", R), "repo_file": ("--repo", os.path.join(T, "x.html")),
        "repo_gone": ("--repo", os.path.join(T, "no-such-folder")),
        "page": ("--page", PAGE), "page_out": ("--page", "../x.html"),
        "slug_a": ("--slug", "a"), "slug_bad": ("--slug", "a/b"),
        "check": ("--check",), "lint": ("--lint",), "emit": ("--emit-stripped",),
        "bogus": ("--bogus",), "rep": ("--rep", R), "h": ("-h",), "help": ("--help",), "bare": ("word",),
    }


def walk_refuses(names, cut):
    """The test's own refusal predicate, written from R-DASH-01's list and never from the script. names are the
    groups of the argv in order; cut is a flag left without its value at the end, or None."""
    if cut is not None:
        return True  # a flag without its value
    if any(n in ("bogus", "rep", "h", "help", "bare") for n in names):
        return True  # unknown flag (an abbreviation too), a bare argument, help
    if any(n in ("slug_bad", "repo_file", "repo_gone", "page_out") for n in names):
        return True  # bad slug, --repo no directory, bad --page
    repo_n = sum(n.startswith("repo") for n in names)
    page_n = sum(n.startswith("page") for n in names)
    if repo_n != 1 or page_n != 1:
        return True  # missing or repeated --repo / --page
    modes = [n for n in names if n in ("check", "lint", "emit")]
    if len(modes) > 1:
        return True  # a repeated mode flag, or two different ones
    if "slug_a" in names and modes and modes[0] in ("lint", "emit"):
        return True  # --slug with --lint or --emit-stripped
    return False


def build_walk(s, seed):
    """Distinct argvs from the token pool in random orders: WALK_VALID in the four shapes, WALK_REFUSED refusals.
    Returns [(argv, kind)] shuffled. Fails when the pool cannot reach its floor."""
    rng = random.Random(seed)
    units = walk_units(s)
    cut_flags = ["--repo", "--page", "--slug"]
    valid, refused = {}, {}
    for _ in range(40000):
        if len(valid) >= WALK_VALID:
            break
        names = ["repo", "page"]
        mode = rng.choice([None, "check", "lint", "emit"])
        if mode:
            names.append(mode)
        if mode in (None, "check"):
            names += ["slug_a"] * rng.choice([0, 0, 1, 2])
        rng.shuffle(names)
        assert not walk_refuses(names, None)
        valid[tuple(t for n in names for t in units[n])] = names
    pool = sorted(units)
    for _ in range(40000):
        if len(refused) >= WALK_REFUSED:
            break
        names = ["repo", "page"] if rng.random() < 0.7 else []
        names += [rng.choice(pool) for _ in range(rng.randint(1, 3))]
        if names and rng.random() < 0.15:
            names.pop(rng.randrange(len(names)))
        rng.shuffle(names)
        argv = [t for n in names for t in units[n]]
        cut = rng.choice(cut_flags) if rng.random() < 0.12 else None
        if cut:
            argv.append(cut)
        if not argv or not walk_refuses(names, cut):
            continue
        refused[tuple(argv)] = names
    items = [(a, "valid") for a in valid] + [(a, "refusal") for a in refused]
    rng.shuffle(items)
    return items


def test_c_dash_13_seeded_walk_of_argvs(site):
    """C-DASH-13: a seeded walk over a token pool (--repo R, a file or a missing path, --page P or ../x.html,
    --slug a or a/b, the three mode flags, --bogus, --rep R, -h, --help, a bare word, a flag with its value cut
    off) in random orders judges every argv with the test's own refusal predicate and a snapshot before and
    after: a refusal exits 2 with empty stdout, one stderr line and no changed path; a valid argv prints the
    JSON line and exits 0 (write mode, --emit-stripped) or 0 or 1 (--check, --lint). Floors: 200 distinct argvs,
    40 in the four shapes, 100 refusals. Seed printed on failure (override with TRUTH_WALK_SEED)."""
    s = site
    put_starter(s)
    control(s)
    items = build_walk(s, WALK_SEED)
    n_valid = sum(k == "valid" for _, k in items)
    n_refused = len(items) - n_valid
    assert len(items) >= 200 and n_valid >= 40 and n_refused >= 100, (
        f"seed {WALK_SEED}: the walk fell below its floor: {len(items)} argvs, {n_valid} valid, {n_refused} refusals")
    assert len({a for a, _ in items}) == len(items)
    broken = []
    for argv, kind in items:
        r = s.run(list(argv))
        got = judge_cli(rec_cli(s, kind, list(argv), r))
        if got:
            broken.append((s.sym(list(argv)), kind, got, r.exit, r.out[:60], r.err[:100], r.delta))
    assert not broken, (f"seed {WALK_SEED}: {len(broken)} of {len(items)} argvs break the claim; "
                        f"the first five: {broken[:5]}")


@pytest.mark.parametrize("letter", sorted(EXPECT_13))
def test_c_dash_13_known_bad(letter):
    """C-DASH-13 (B_f): the stored bad run record judges with its exact hand-derived violation list, and its
    good twin judges []."""
    check_known_bad("C-DASH-13", letter, judge_cli, EXPECT_13)


def test_c_dash_13_fixture_is_sound():
    """C-DASH-13 (B_f): the stored cases are exactly a to l, the letters of the claim's B_f list in the claims
    doc, well-formed, free of machine paths, each bad record unlike its twin."""
    check_fixture_sound("C-DASH-13", judge_cli, EXPECT_13)


# ================================================================ C-DASH-14  --page rules

_REFUSED_4 = ["refused_exit_not_2", "refused_stdout_not_empty", "refused_stderr_not_one_line", "refused_changed_paths"]
EXPECT_14 = {
    "a": _REFUSED_4,
    "b": _REFUSED_4,
    "c": _REFUSED_4,
    "d": ["refused_exit_not_2", "refused_stdout_not_empty", "refused_stderr_not_one_line"],
    "e": ["accepted_exit_unexpected", "accepted_stdout_not_json_line"],
    "f": ["accepted_exit_unexpected", "accepted_stdout_not_json_line"],
}

REFUSED_14 = [
    "up_x", "truth_file", "dotdot_truth", "truth_dir", "repo_dot", "docs_dir", "abs_outside",
    "link_to_outside_file", "link_to_ledger", "link_to_inner_dir", "link_to_outside_dir", "link_to_truth_dir",
    "link_to_truth_page",
]


def build_refused_pages(s):
    """Make the real files and links of the claim's refused set inside T and return {case: --page as typed}.
    The outside file and the file under .truth/ hold a starter copy, so a script that skips the rule would
    succeed on them in every mode. The link to the ledger names the ledger itself (T7: real links, not strings)."""
    R, T = s.R, s.T
    starter = s.starter()
    write_bytes(os.path.join(T, "x.html"), starter)
    write_bytes(os.path.join(R, ".truth", "p.html"), starter)
    outside_dir = os.path.join(T, "outside-dir")
    os.makedirs(outside_dir)
    design = os.path.join(R, "docs", "design")
    os.symlink(os.path.join(T, "x.html"), os.path.join(design, "out.html"))
    os.symlink(os.path.join(R, ".truth", "ledger.jsonl"), os.path.join(design, "l.html"))
    os.symlink(os.path.join(R, "docs"), os.path.join(design, "dirlink.html"))
    os.symlink(outside_dir, os.path.join(design, "outdirlink.html"))
    os.symlink(os.path.join(R, ".truth"), os.path.join(design, "truthlink.html"))
    os.symlink(os.path.join(R, ".truth", "p.html"), os.path.join(design, "truthpage.html"))
    return {
        "up_x": "../x.html",
        "truth_file": ".truth/p.html",
        "dotdot_truth": "docs/../.truth/p.html",
        "truth_dir": ".truth",
        "repo_dot": ".",
        "docs_dir": "docs",
        "abs_outside": os.path.join(T, "x.html"),
        "link_to_outside_file": "docs/design/out.html",
        "link_to_ledger": "docs/design/l.html",
        "link_to_inner_dir": "docs/design/dirlink.html",
        "link_to_outside_dir": "docs/design/outdirlink.html",
        "link_to_truth_dir": "docs/design/truthlink.html",
        "link_to_truth_page": "docs/design/truthpage.html",
    }


@pytest.mark.parametrize("case", REFUSED_14)
def test_c_dash_14_refused_page_in_all_four_modes(site, case):
    """C-DASH-14: a --page that leaves the repo (links followed), lands inside .truth/ or names a folder is a usage
    refusal in write, --check, --lint and --emit-stripped: exit 2, empty stdout, one stderr line, nothing changed
    anywhere in T (the ledger's bytes above all); a refused --emit-stripped leaves .truth/.gitignore and
    .truth/dashboard-lint/ as they were. The case sits in the claim's refused set by the test's own formula."""
    s = site
    put_starter(s)
    typed = build_refused_pages(s)[case]
    control(s)
    jsonl, db = s.jsonl_path(), os.path.join(s.truth, "ledger.db")
    ledger_before, db_before, ignore_before = read_bytes(jsonl), read_bytes(db), s.gitignore()
    for mode in MODES:
        argv = s.argv(mode, page=typed)
        r = s.run(argv)
        rec = rec_page(s, mode, typed, r)
        assert page_rule_refuses(rec["repo_real"], rec["page_real"], rec["page_isdir"]), f"{case} is not a refused page: {rec}"
        got = judge_page_rule(rec)
        assert got == [], (f"{case} {mode}: {got}: exit {r.exit}, out {r.out!r}, err {r.err!r}, "
                           f"delta {r.delta}")
    assert read_bytes(jsonl) == ledger_before, f"{case}: the ledger's bytes changed"
    assert read_bytes(db) == db_before, f"{case}: the db changed"
    assert s.gitignore() == ignore_before, f"{case}: .truth/.gitignore changed"
    assert not os.path.exists(os.path.join(s.truth, "dashboard-lint")), f"{case}: .truth/dashboard-lint appeared"


def accepted_run(s, typed, mode, repo=None, page_rel=PAGE):
    """Run one accepted-page case and judge it with the claim's formula (the case must sit outside the refused set)."""
    repo_arg = repo or s.R
    argv = ["--repo", repo_arg, "--page", typed] + MODE_FLAG[mode]
    r = s.run(argv)
    rec = rec_page(s, mode, typed, r, repo=repo_arg)
    assert not page_rule_refuses(rec["repo_real"], rec["page_real"], rec["page_isdir"]), f"{typed!r} is a refused page: {rec}"
    got = judge_page_rule(rec)
    assert got == [], f"{mode} with --page {typed!r}: {got}: exit {r.exit}, out {r.out!r}, err {r.err!r}"
    return r


def test_c_dash_14_accepted_dot_truthy_is_no_dot_truth(site):
    """C-DASH-14: .truthy/p.html shares a name prefix with .truth but lies outside .truth/, so an existing starter
    copy there is no refusal: write exits 0 and rewrites THAT page, --check and --lint exit 0 or 1, --emit-stripped
    exits 0. (A prefix test on .truth would refuse it.)"""
    s = site
    put_starter(s)
    page = ".truthy/p.html"
    s.place_page("starter", rel=page)
    control(s)
    for mode in MODES:
        accepted_run(s, page, mode)
        if mode == "write":
            read_block(s.page_bytes(page))
    assert s.page_bytes(PAGE) == s.starter(), "the write reached the wrong page"


def test_c_dash_14_accepted_repo_given_as_a_link(site):
    """C-DASH-14: a --repo that is a link to R is no reason to refuse P: relative to the real repo the page lies
    inside it. Write exits 0 and rewrites P, --check and --lint exit 0 or 1, --emit-stripped exits 0 and the
    copy lands under the real .truth/."""
    s = site
    put_starter(s)
    link = os.path.join(s.T, "repolink")
    os.symlink(s.R, link)
    assert os.path.realpath(link) == s.R
    for mode in MODES:
        accepted_run(s, PAGE, mode, repo=link)
        if mode == "write":
            read_block(s.page_bytes())
    assert os.path.isfile(os.path.join(s.truth, "dashboard-lint", "page-stripped.html"))


def test_c_dash_14_accepted_absolute_path_of_the_page(site):
    """C-DASH-14: the absolute path of R/P resolves inside R, so it passes: write exits 0 and rewrites P,
    --check and --lint exit 0 or 1, --emit-stripped exits 0."""
    s = site
    put_starter(s)
    typed = os.path.join(s.R, *PAGE.split("/"))
    for mode in MODES:
        accepted_run(s, typed, mode)
        if mode == "write":
            read_block(s.page_bytes())


def test_c_dash_14_allowed_but_missing_page_exits_2(site):
    """C-DASH-14: a page that passes the rule but does not exist exits 2 (R-DASH-02) with empty stdout, one stderr
    line and no file created, in all four modes."""
    s = site
    put_starter(s)
    control(s)
    typed = "docs/design/missing.html"
    for mode in MODES:
        argv = s.argv(mode, page=typed)
        r = s.run(argv)
        rec = rec_page(s, mode, typed, r)
        assert not page_rule_refuses(rec["repo_real"], rec["page_real"], rec["page_isdir"])
        got = judge_cli(rec_cli(s, "refusal", argv, r))
        assert got == [], f"{mode}: {got}: exit {r.exit}, out {r.out!r}, err {r.err!r}, delta {r.delta}"
        assert not os.path.exists(s.inrepo(typed)), f"{mode} created the missing page"


@pytest.mark.parametrize("letter", sorted(EXPECT_14))
def test_c_dash_14_known_bad(letter):
    """C-DASH-14 (B_f): the stored bad run record judges with its exact hand-derived violation list, and its
    good twin judges []."""
    check_known_bad("C-DASH-14", letter, judge_page_rule, EXPECT_14)


def test_c_dash_14_fixture_is_sound():
    """C-DASH-14 (B_f): the stored cases are exactly a to f, the letters of the claim's B_f list in the claims
    doc, well-formed, free of machine paths, each bad record unlike its twin."""
    check_fixture_sound("C-DASH-14", judge_page_rule, EXPECT_14)


# ================================================================ C-DASH-15  the stdout JSON line

EXPECT_15 = {
    "a": ["changed_mismatch"],
    "b": ["keys_wrong"],
    "c": ["type_wrong"],
    "d": ["type_wrong"],
    "e": ["faults_mismatch"],
    "f": ["ok_exit_mismatch"],
    "g": ["write_or_emit_exit_1"],
    "h": ["stdout_not_json_line"],
    "i": ["out_wrong"],
    "j": ["changed_mismatch"],
    "k": ["out_wrong"],
    "l": ["line_not_example_form"],
}

# The spec's printed example (R-DASH-01), byte for byte: json.dumps' default separators, keys in this order.
# R-DASH-13 and R-DASH-14 print the --lint and --emit-stripped lines in the same form, and R-DASH-11 points to
# R-DASH-01's, so want_line builds every mode's line with json.dumps (claims C-DASH-15, printable ASCII values).
EXAMPLE_TRUE = b'{"ok": true, "out": "docs/design/build-dashboard.html", "changed": true}'
EXAMPLE_FALSE = b'{"ok": true, "out": "docs/design/build-dashboard.html", "changed": false}'

PHASES = ["design-signoff", "spec", "spec-inspection", "dashboard-match", "claim", "test", "review", "handoff",
          "build", "infra-proof", "codebase", "staging", "mike-test", "demo", "dashboard-lint", "trail"]


def want_line(mode, ok, typed, changed=None, faults=None):
    """The line a mode must print, in the printed example's form (claims C-DASH-15)."""
    if mode == "lint":
        return json.dumps({"ok": ok, "page": typed, "faults": faults}).encode("utf-8")
    return json.dumps({"ok": ok, "out": COPY if mode == "emit" else typed, "changed": changed}).encode("utf-8")


def only_line(r, want):
    """stdout holds exactly the wanted line and at most one trailing newline."""
    assert r.out in (want, want + b"\n"), f"stdout {r.out!r}, want {want!r} and at most one newline; stderr {r.err!r}"


def stat_live(s, argv, mode="write", typed=None, page_rel=PAGE):
    """live_run (line judge and delta judge) with an os.stat of the page taken after a freeze before the run and
    again after it: T5 (never the script's own word) and T8 (every stat taken after the run it judges)."""
    s.check_ready()
    s.freeze()
    before = s.page_stat(page_rel)
    r = live_run(s, argv, mode, typed=typed, page_rel=page_rel)
    after = s.page_stat(page_rel)
    return r, before, after


def clean_page():
    """A page with one marker pair (empty region), every phase as data-phase, rings 0 to 3 as data-ring, no
    data-element: lint-clean on a repo whose design docs name no element (R-DASH-13). Built from the spec's table,
    so the line tests do not rest on the starter page."""
    body = "".join(f'<li data-phase="{p}">{p}</li>\n' for p in PHASES)
    body += "".join(f'<i data-ring="{k}">{k}</i>\n' for k in range(4))
    return b"<!doctype html>\n<title>acme</title>\n" + body.encode("ascii") + BEGIN + b"\n" + END + b"\n"


def test_c_dash_15_write_prints_the_example_line_then_changed_false(site):
    """C-DASH-15: on the two-slug ledger with the starter copy the first write prints, byte for byte,
    {"ok": true, "out": "docs/design/build-dashboard.html", "changed": true} and the same call again prints the
    same line with "changed": false, each followed by at most one newline. The first true is checked against the
    page bytes before and after; the repeat's false against an unchanged inode, modification time and bytes taken
    with os.stat (T5), never against the script's word."""
    s = site
    put_starter(s)
    argv = s.argv("write")
    r1, b1, a1 = stat_live(s, argv)
    assert r1.exit == 0, f"first write exited {r1.exit}: {r1.err!r}"
    only_line(r1, EXAMPLE_TRUE)
    assert a1["bytes"] != b1["bytes"], "the first write printed changed: true but left the page as it was"
    read_block(raw(a1["bytes"]))
    r2, b2, a2 = stat_live(s, argv)
    assert r2.exit == 0, f"repeat write exited {r2.exit}: {r2.err!r}"
    only_line(r2, EXAMPLE_FALSE)
    assert b2["bytes"] == a1["bytes"], "the stat before the repeat does not hold the first write's page"
    assert (a2["bytes"], a2["ino"], a2["mtime_ns"]) == (b2["bytes"], b2["ino"], b2["mtime_ns"]), (
        "the repeat write printed changed: false but touched the page (bytes, inode or modification time moved)")


def test_c_dash_15_check_line_follows_the_exit_before_and_after_a_new_row(site):
    """C-DASH-15: after a write, --check exits 0 and prints {"ok": true, "out": <page as typed>, "changed": false};
    after a new failing review row for slug a (review had passed) it exits 1 and prints "ok": false, "changed":
    true; after a re-render it exits 0 again. changed = (exit == 1), ok = (exit == 0)."""
    s = site
    put_starter(s)
    r = live_run(s, s.argv("write"), "write")
    assert r.exit == 0, f"write exited {r.exit}: {r.err!r}"
    r = live_run(s, s.argv("check"), "check")
    assert r.exit == 0, f"--check right after a write exited {r.exit}: {r.err!r}"
    only_line(r, want_line("check", True, PAGE, changed=False))
    s.add_row("a", "review", "fail")
    r = live_run(s, s.argv("check"), "check")
    assert r.exit == 1, f"--check after a new ledger row exited {r.exit}: out {r.out!r} err {r.err!r}"
    only_line(r, want_line("check", False, PAGE, changed=True))
    r = live_run(s, s.argv("write"), "write")
    assert r.exit == 0, f"write after the new row exited {r.exit}: {r.err!r}"
    only_line(r, want_line("write", True, PAGE, changed=True))
    r = live_run(s, s.argv("check"), "check")
    assert r.exit == 0, f"--check after the re-render exited {r.exit}: {r.err!r}"
    only_line(r, want_line("check", True, PAGE, changed=False))


def test_c_dash_15_lint_line_counts_the_stderr_lines(site):
    """C-DASH-15: --lint prints {"ok", "page" as typed, "faults"}. A clean page: exit 0, faults 0, no stderr line.
    A page with data-phase="nope" and data-ring="4": exit 1, "ok": false, faults 2 and two stderr lines (the
    claim's own example); with an unknown data-element too: faults 3 and three lines; with no begin marker: one
    fault and one line. faults is the number of stderr lines, and it is 0 exactly when the exit is 0."""
    s = site
    clean = clean_page()
    cases = [
        ("clean", clean, 0),
        ("phase and ring", clean.replace(BEGIN, b'<p data-phase="nope">x</p>\n<p data-ring="4">y</p>\n' + BEGIN, 1), 2),
        ("phase, ring and element", clean.replace(
            BEGIN, b'<p data-phase="nope">x</p>\n<p data-ring="4">y</p>\n<p data-element="Q-ELEM-9">z</p>\n' + BEGIN, 1), 3),
        ("no begin marker", clean.replace(BEGIN, b"", 1), 1),
    ]
    for name, page, faults in cases:
        s.place_page(page)
        r = live_run(s, s.argv("lint"), "lint")
        assert r.exit == (0 if faults == 0 else 1), f"{name}: --lint exited {r.exit}: out {r.out!r} err {r.err!r}"
        only_line(r, want_line("lint", faults == 0, PAGE, faults=faults))
        assert count_lines(r.err) == faults, f"{name}: {count_lines(r.err)} stderr lines, want {faults}: {r.err!r}"


@pytest.mark.parametrize("kind", ["absolute", "dotdot"])
def test_c_dash_15_out_and_page_keep_the_path_as_typed(site, kind):
    """C-DASH-15: with --page typed as an absolute path, or as docs/design/../design/build-dashboard.html, the
    write and --check lines print "out" as typed and --lint prints "page" as typed (never a normalized path);
    --emit-stripped prints the copy path .truth/dashboard-lint/page-stripped.html whatever was typed."""
    s = site
    put_starter(s)
    typed = os.path.join(s.R, *PAGE.split("/")) if kind == "absolute" else "docs/design/../design/build-dashboard.html"
    assert typed != PAGE
    r = live_run(s, s.argv("write", page=typed), "write", typed=typed)
    assert r.exit == 0, f"write exited {r.exit}: {r.err!r}"
    only_line(r, want_line("write", True, typed, changed=True))
    r = live_run(s, s.argv("check", page=typed), "check", typed=typed)
    assert r.exit == 0, f"--check exited {r.exit}: {r.err!r}"
    only_line(r, want_line("check", True, typed, changed=False))
    r = live_run(s, s.argv("lint", page=typed), "lint", typed=typed)
    assert r.exit in (0, 1), f"--lint exited {r.exit}: {r.err!r}"
    assert r.line()["page"] == typed, f"--lint printed page {r.line()['page']!r}, typed {typed!r}"
    r = live_run(s, s.argv("emit", page=typed), "emit", typed=typed)
    assert r.exit == 0, f"--emit-stripped exited {r.exit}: {r.err!r}"
    only_line(r, want_line("emit", True, typed, changed=True))


def test_c_dash_15_emit_changed_follows_the_copy_not_the_page(site):
    """C-DASH-15: --emit-stripped prints "changed": true when the copy is created or its bytes change and false
    when they stay. First emit: true. Repeat: false, with the copy's inode, modification time and bytes unchanged
    (os.stat, T5). After a write moves only the data region, the page changed but the copy does not: false. After
    an edit outside the region the copy changes: true."""
    s = site
    put_starter(s)
    copy = os.path.join(s.truth, "dashboard-lint", "page-stripped.html")
    argv = s.argv("emit")
    r = live_run(s, argv, "emit")
    assert r.exit == 0, f"first --emit-stripped exited {r.exit}: {r.err!r}"
    only_line(r, want_line("emit", True, PAGE, changed=True))
    assert os.path.isfile(copy), "the first emit printed changed: true but made no copy"
    s.freeze()
    st1 = os.stat(copy)
    b1 = read_bytes(copy)
    r = live_run(s, argv, "emit")
    assert r.exit == 0, f"repeated --emit-stripped exited {r.exit}: {r.err!r}"
    only_line(r, want_line("emit", True, PAGE, changed=False))
    st2 = os.stat(copy)
    assert (st2.st_ino, st2.st_mtime_ns, read_bytes(copy)) == (st1.st_ino, st1.st_mtime_ns, b1), (
        "the repeated emit printed changed: false but touched the copy")
    r = live_run(s, s.argv("write"), "write")
    assert r.exit == 0 and r.printed_changed() is True, f"write: exit {r.exit}, out {r.out!r}, err {r.err!r}"
    r = live_run(s, argv, "emit")
    assert r.exit == 0, f"--emit-stripped after a write exited {r.exit}: {r.err!r}"
    only_line(r, want_line("emit", True, PAGE, changed=False))
    assert read_bytes(copy) == b1, "a write that moved only the data region changed the copy"
    s.place_page(s.page_bytes() + b"<!-- tail -->\n")
    r = live_run(s, argv, "emit")
    assert r.exit == 0, f"--emit-stripped after an outside edit exited {r.exit}: {r.err!r}"
    only_line(r, want_line("emit", True, PAGE, changed=True))
    assert read_bytes(copy) != b1, "an edit outside the region left the copy as it was"


def test_c_dash_15_exit_2_prints_nothing_on_stdout(site):
    """C-DASH-15: exit 2 means stdout is empty: a missing page in all four modes; a page with only one marker in
    write, --check and --emit-stripped; a ledger with a line that is no JSON in write and --check."""
    s = site
    put_starter(s)
    control(s)
    for mode in MODES:
        typed = "docs/design/gone.html"
        r = s.run(s.argv(mode, page=typed))
        assert r.exit == 2, f"{mode} on a missing page exited {r.exit}: out {r.out!r}"
        assert judge_json_line(rec_json(s, mode, typed, r)) == [] and r.out == b"", f"{mode}: stdout {r.out!r}"
    s.place_page(P0.replace(END, b"", 1))
    for mode in ("write", "check", "emit"):
        r = s.run(s.argv(mode))
        assert r.exit == 2, f"{mode} on a page with one marker exited {r.exit}: out {r.out!r}"
        assert judge_json_line(rec_json(s, mode, PAGE, r)) == [] and r.out == b"", f"{mode}: stdout {r.out!r}"
    put_starter(s)
    s.append_raw(b"not json\n")
    for mode in ("write", "check"):
        r = s.run(s.argv(mode))
        assert r.exit == 2, f"{mode} on a ledger with a bad line exited {r.exit}: out {r.out!r}"
        assert judge_json_line(rec_json(s, mode, PAGE, r)) == [] and r.out == b"", f"{mode}: stdout {r.out!r}"


@pytest.mark.parametrize("letter", sorted(EXPECT_15))
def test_c_dash_15_known_bad(letter):
    """C-DASH-15 (B_f): the stored bad run record judges with its exact hand-derived violation list, and its
    good twin judges []."""
    check_known_bad("C-DASH-15", letter, judge_json_line, EXPECT_15)


def test_c_dash_15_fixture_is_sound():
    """C-DASH-15 (B_f): the stored cases are exactly a to l, the letters of the claim's B_f list in the claims
    doc, well-formed, free of machine paths, each bad record unlike its twin."""
    check_fixture_sound("C-DASH-15", judge_json_line, EXPECT_15)


# ================================================================ C-DASH-16  files per mode, exit 2 changes nothing

_PG = "acme/docs/design/build-dashboard.html"
_CP = "acme/.truth/dashboard-lint/page-stripped.html"
EXPECT_16 = {
    "a": ["outside_set:acme/.truth/ledger.db"],
    "b": ["outside_set:" + _PG],
    "c": ["outside_set:acme/.truth/dashboard-lint", "outside_set:" + _CP],
    "d": ["outside_set:" + _PG],
    "e": ["exit2_changed:" + _PG],
    "f": ["exit2_changed:acme/.truth/ledger.db"],
    "g": ["exit2_changed:acme/.truth", "exit2_changed:acme/.truth/ledger.db"],
    "h": ["pycache:pipeline/scripts/__pycache__", "pycache:pipeline/scripts/__pycache__/pipeline_config.cpython-312.pyc"],
    "i": ["exit2_changed:" + _CP, "copy_without_ignore"],
}

JUNK_DB = b"this is not a database\n"
BLOCKER = b"a file where the folder belongs\n"
IGNORE_START = {  # the .gitignore before an emit: lacks the line, lacks a final newline, holds the line, absent
    "lacks_line": b"ledger.db\n",
    "no_final_newline": b"ledger.db",
    "has_line": b"dashboard-lint/\nledger.db\n",
    "no_file": None,
}


def db_path(s):
    return os.path.join(s.truth, "ledger.db")


def marker_fault_pages():
    """The marker faults of claims C-DASH-17, each the P0 page with one marker change: no marker, two begin
    markers, two end markers, the end marker first, only a begin marker, only an end marker."""
    pages = {
        "none": P0.replace(BEGIN + b"\n" + END + b"\n", b""),
        "two_begin": P0.replace(BEGIN, BEGIN + b"\n" + BEGIN, 1),
        "two_end": P0.replace(END, END + b"\n" + END, 1),
        "end_first": b"<!doctype html>\n" + END + b"\n" + BEGIN + b"\n<p>after</p>\n",
        "begin_only": P0.replace(END, b"", 1),
        "end_only": P0.replace(BEGIN, b"", 1),
    }
    for name, page in pages.items():
        assert page != P0 and not good_pair(page), f"the marker fault page {name!r} holds a good pair"
    return pages


def exit2_run(s, argv, mode, what, page_rel=PAGE, io_error=False):
    """Run once. Require exit 2, empty stdout and a delta the C-DASH-16 judge accepts: nothing changed anywhere in
    T (an emit I/O error may leave the ignore line)."""
    r = s.run(argv)
    assert r.exit == 2, f"{what}: exit {r.exit}, want 2: out {r.out!r} err {r.err!r}"
    assert r.out == b"", f"{what}: exit 2 left stdout {r.out!r}"
    got = judge_delta(rec_delta(s, mode, r, page=s.inrepo(page_rel), io_error=io_error))
    assert got == [], f"{what}: {got}: delta {r.delta}"
    return r


def set_ignore(s, variant):
    p = os.path.join(s.truth, ".gitignore")
    data = IGNORE_START[variant]
    if data is None:
        if os.path.exists(p):
            os.remove(p)
    else:
        write_bytes(p, data)
    return data


def test_c_dash_16_every_mode_changes_only_its_own_files(site):
    """C-DASH-16: on good input write changes only the page, and only when it prints changed true; --check and
    --lint change nothing; --emit-stripped changes only .truth/.gitignore, .truth/dashboard-lint and the copy.
    No mode leaves a __pycache__ or touches the ledger, pipeline.toml or the db. Judged over a full snapshot of T
    after each run: a first write, a repeat write, --check, --lint, two emits, then a new ledger row and a
    --check that exits 1 and a write that follows."""
    s = site
    put_starter(s)
    r = live_run(s, s.argv("write"), "write")
    assert r.exit == 0 and r.printed_changed() is True, f"first write: exit {r.exit}, out {r.out!r}, err {r.err!r}"
    r = live_run(s, s.argv("write"), "write")
    assert r.exit == 0 and r.printed_changed() is False, f"repeat write: exit {r.exit}, out {r.out!r}, err {r.err!r}"
    for mode, want in (("check", (0,)), ("lint", (0, 1)), ("emit", (0,)), ("emit", (0,))):
        r = live_run(s, s.argv(mode), mode)
        assert r.exit in want, f"{mode}: exit {r.exit}, out {r.out!r}, err {r.err!r}"
    s.add_row("a", "review", "fail")
    r = live_run(s, s.argv("check"), "check")
    assert r.exit == 1, f"--check after a new failing row: exit {r.exit}, out {r.out!r}, err {r.err!r}"
    r = live_run(s, s.argv("write"), "write")
    assert r.exit == 0 and r.printed_changed() is True, f"write after the new row: exit {r.exit}, err {r.err!r}"
    assert s.pycache_paths() == [], f"a __pycache__ appeared: {s.pycache_paths()}"


@pytest.mark.parametrize("variant", ["db_present", "junk_db", "no_db"])
def test_c_dash_16_no_mode_opens_the_db(site, variant):
    """C-DASH-16: no mode opens, creates or changes .truth/ledger.db. With the real db, with a junk file in its
    place and with no db at all, write, --check, --lint and --emit-stripped run alike and the db stays as it was
    (a junk file byte for byte, a missing db missing)."""
    s = site
    put_starter(s)
    db = db_path(s)
    if variant == "junk_db":
        write_bytes(db, JUNK_DB)
    elif variant == "no_db":
        s.drop_db()
    before = read_bytes(db)
    assert (before is None) == (variant == "no_db"), "the db setup did not take"
    for mode, want in (("write", (0,)), ("check", (0,)), ("lint", (0, 1)), ("emit", (0,))):
        r = live_run(s, s.argv(mode), mode)
        assert r.exit in want, f"{variant}: {mode} exited {r.exit}: out {r.out!r} err {r.err!r}"
    assert read_bytes(db) == before, f"{variant}: the db changed or appeared"
    assert s.pycache_paths() == [], f"{variant}: a __pycache__ appeared: {s.pycache_paths()}"


def test_c_dash_16_usage_refusal_changes_nothing(site):
    """C-DASH-16: a usage refusal exits 2 and changes nothing anywhere in T (.truth/ included): unknown flag, two
    modes, --slug with --lint or --emit-stripped, a bad slug, a missing --page, a --repo that names a file, --help,
    a page outside the repo, a page inside .truth/."""
    s = site
    put_starter(s)
    control(s, "usage refusal")
    cases = [
        ("unknown flag", "write", s.argv("write") + ["--bogus"]),
        ("two modes", "check", s.argv("check") + ["--lint"]),
        ("slug with lint", "lint", s.argv("lint", slugs=("a",))),
        ("slug with emit", "emit", s.argv("emit", slugs=("a",))),
        ("bad slug", "write", s.argv("write", slugs=("a/b",))),
        ("no page", "write", ["--repo", s.R]),
        ("repo names a file", "write", ["--repo", os.path.join(s.T, "x.html"), "--page", PAGE]),
        ("help", "write", s.argv("write") + ["--help"]),
        ("page outside the repo", "emit", s.argv("emit", page="../x.html")),
        ("page inside .truth", "emit", s.argv("emit", page=".truth/p.html")),
    ]
    for what, mode, argv in cases:
        exit2_run(s, argv, mode, what)


def test_c_dash_16_missing_page_changes_nothing(site):
    """C-DASH-16: a page that passes the --page rule but does not exist exits 2 in every mode and changes
    nothing: no page appears, nothing in .truth/ moves."""
    s = site
    put_starter(s)
    control(s, "missing page")
    typed = "docs/design/gone.html"
    for mode in MODES:
        exit2_run(s, s.argv(mode, page=typed), mode, f"missing page, {mode}", page_rel=typed)
        assert not os.path.exists(s.inrepo(typed)), f"{mode} created the missing page"
    exit2_run(s, s.argv("write", page=typed, slugs=("a",)), "write", "missing page, write with --slug", page_rel=typed)


def test_c_dash_16_unreadable_page_changes_nothing(site):
    """C-DASH-16: a page the process cannot read (mode 000) exits 2 in every mode and changes nothing. The case
    FAILS when the page stays readable at mode 000 (a user that skips file modes), never skips."""
    s = site
    page = put_starter(s)
    control(s, "unreadable page")
    os.chmod(page, 0)
    try:
        try:
            open(page, "rb").close()
        except OSError:
            pass
        else:
            pytest.fail("the page stays readable at mode 000: the unreadable-page case cannot run as this user")
        for mode in MODES:
            exit2_run(s, s.argv(mode), mode, f"unreadable page, {mode}")
    finally:
        os.chmod(page, 0o644)


def test_c_dash_16_replay_fault_changes_nothing(site):
    """C-DASH-16: a ledger line that is no JSON makes write and --check exit 2 with nothing changed (the db
    above all); --lint and --emit-stripped read no ledger and still run."""
    s = site
    put_starter(s)
    control(s, "replay fault")
    s.append_raw(b"not json\n")
    for mode in ("write", "check"):
        exit2_run(s, s.argv(mode), mode, f"replay fault, {mode}")
    r = live_run(s, s.argv("lint"), "lint")
    assert r.exit in (0, 1), f"--lint with a bad ledger exited {r.exit}: {r.err!r}"
    r = live_run(s, s.argv("emit"), "emit")
    assert r.exit == 0, f"--emit-stripped with a bad ledger exited {r.exit}: {r.err!r}"


@pytest.mark.parametrize("fault", sorted(marker_fault_pages()))
def test_c_dash_16_marker_fault_changes_nothing(site, fault):
    """C-DASH-16: a page without exactly one begin and one end marker in order makes write, --check and
    --emit-stripped exit 2 with nothing changed (no copy, no ignore line, no folder); --lint exits 1 and
    changes nothing."""
    s = site
    put_starter(s)
    control(s, "marker fault")
    page = marker_fault_pages()[fault]
    s.place_page(page)
    for mode in ("write", "check", "emit"):
        exit2_run(s, s.argv(mode), mode, f"marker fault {fault}, {mode}")
    r = live_run(s, s.argv("lint"), "lint")
    assert r.exit == 1, f"--lint on a page with the marker fault {fault} exited {r.exit}: {r.err!r}"
    assert s.page_bytes() == page, f"{fault}: the page changed"


def test_c_dash_16_no_truth_folder_stays_absent(site):
    """C-DASH-16: with no .truth/ at all, write and --check exit 2 with or without --slug, --emit-stripped exits
    2, and --lint runs; .truth/ stays absent after every run."""
    s = site
    put_starter(s)
    control(s, "no .truth")
    shutil.rmtree(s.truth)
    for slugs in ((), ("a",)):
        for mode in ("write", "check"):
            exit2_run(s, s.argv(mode, slugs=slugs), mode, f"no .truth, {mode}, slugs {slugs}")
            assert not os.path.exists(s.truth), f"{mode} {slugs}: .truth/ appeared"
    exit2_run(s, s.argv("emit"), "emit", "no .truth, emit")
    assert not os.path.exists(s.truth), "emit created .truth/"
    r = live_run(s, s.argv("lint"), "lint")
    assert r.exit in (0, 1), f"--lint without .truth/ exited {r.exit}: {r.err!r}"
    assert not os.path.exists(s.truth), "--lint created .truth/"


def test_c_dash_16_truth_folder_without_a_ledger(site):
    """C-DASH-16: a repo whose .truth/ holds no ledger.jsonl (and no db) exits 2 in write and --check, with or
    without --slug; neither the jsonl nor the db appears."""
    s = site
    put_starter(s)
    control(s, "no ledger")
    os.remove(s.jsonl_path())
    s.drop_db()
    for slugs in ((), ("a",)):
        for mode in ("write", "check"):
            exit2_run(s, s.argv(mode, slugs=slugs), mode, f"no ledger, {mode}, slugs {slugs}")
    assert not os.path.exists(s.jsonl_path()) and not os.path.exists(db_path(s)), "a ledger file appeared"


@pytest.mark.parametrize("variant", sorted(IGNORE_START))
def test_c_dash_16_emit_copy_needs_the_ignore_line(site, variant):
    """C-DASH-16: --emit-stripped writes the copy only with the dashboard-lint/ line in .truth/.gitignore: it
    appends the line when the file lacks it (a newline first when the file lacks a final one), creates the file
    when absent, and leaves a file that holds the line alone. The copy exists afterwards, the old lines stay,
    and a second emit does not touch the ignore file."""
    s = site
    put_starter(s)
    before = set_ignore(s, variant)
    ignore_p = os.path.join(s.truth, ".gitignore")
    r = live_run(s, s.argv("emit"), "emit")
    assert r.exit == 0 and r.printed_changed() is True, f"{variant}: emit exit {r.exit}, out {r.out!r}, err {r.err!r}"
    assert os.path.isfile(os.path.join(s.truth, "dashboard-lint", "page-stripped.html")), f"{variant}: no copy"
    after = read_bytes(ignore_p)
    assert after is not None and b"dashboard-lint/" in after.split(b"\n"), f"{variant}: no dashboard-lint/ line: {after!r}"
    if before is not None:
        assert after.startswith(before), f"{variant}: an old ignore line changed: {after!r}"
    if variant == "has_line":
        assert after == before, "the ignore file holds the line and still changed"
    if variant == "no_file":
        assert b"ledger.db" in after.split(b"\n"), f"the new ignore file lacks the ledger.db line: {after!r}"
    r2 = live_run(s, s.argv("emit"), "emit")
    assert r2.exit == 0 and r2.printed_changed() is False, f"{variant}: second emit exit {r2.exit}, out {r2.out!r}"
    assert read_bytes(ignore_p) == after, f"{variant}: the second emit changed the ignore file"


@pytest.mark.parametrize("variant", sorted(IGNORE_START) + ["read_only_folder"])
def test_c_dash_16_emit_io_error_leaves_at_most_the_ignore_line(site, variant):
    """C-DASH-16: an I/O error inside --emit-stripped after its checks exits 2, leaves no copy, and may leave
    the ignore line (or the ignore file it made). Step 2 fails when .truth/dashboard-lint is a regular file
    (with a prior .gitignore that lacks the line, one without a final newline, one that holds the line, and no
    .gitignore); step 3 fails when the folder cannot take a new file. The regular file stays as it was."""
    s = site
    put_starter(s)
    ignore_p = os.path.join(s.truth, ".gitignore")
    folder = os.path.join(s.truth, "dashboard-lint")
    if variant == "read_only_folder":
        before = set_ignore(s, "lacks_line")
        os.makedirs(folder)
        os.chmod(folder, 0o555)
        try:
            open(os.path.join(folder, "probe"), "wb").close()
        except OSError:
            pass
        else:
            os.remove(os.path.join(folder, "probe"))
            os.chmod(folder, 0o755)
            pytest.fail("a read-only folder still takes a new file: the step 3 I/O case cannot run as this user")
    else:
        before = set_ignore(s, variant)
        write_bytes(folder, BLOCKER)
    try:
        r = s.run(s.argv("emit"))
    finally:
        if variant == "read_only_folder":
            os.chmod(folder, 0o755)
    assert r.exit == 2, f"{variant}: exit {r.exit}, want 2: out {r.out!r} err {r.err!r}"
    assert r.out == b"", f"{variant}: exit 2 left stdout {r.out!r}"
    got = judge_delta(rec_delta(s, "emit", r, io_error=True))
    assert got == [], f"{variant}: {got}: delta {r.delta}"
    assert not os.path.exists(os.path.join(folder, "page-stripped.html")), f"{variant}: a copy exists"
    if variant != "read_only_folder":
        assert read_bytes(folder) == BLOCKER, f"{variant}: the regular file in the folder's place changed"
    after = read_bytes(ignore_p)
    if after != before:
        assert after is not None and b"dashboard-lint/" in after.split(b"\n"), f"{variant}: ignore file changed without the line: {after!r}"
        assert before is None or after.startswith(before), f"{variant}: an old ignore line changed: {after!r}"
    if variant == "has_line":
        assert after == before, "the ignore file holds the line and still changed"


@pytest.mark.parametrize("letter", sorted(EXPECT_16))
def test_c_dash_16_known_bad(letter):
    """C-DASH-16 (B_f): the stored bad run record judges with its exact hand-derived violation list, and its
    good twin judges []."""
    check_known_bad("C-DASH-16", letter, judge_delta, EXPECT_16)


def test_c_dash_16_fixture_is_sound():
    """C-DASH-16 (B_f): the stored cases are exactly a to i, the letters of the claim's B_f list in the claims
    doc, well-formed, free of machine paths, each bad record unlike its twin."""
    check_fixture_sound("C-DASH-16", judge_delta, EXPECT_16)


# ================================================================ C-DASH-17  region replace

EXPECT_17 = {
    "a": ["outside_bytes_changed"],
    "b": ["fault_exit_not_2"],
    "c": ["fault_exit_not_2", "fault_bytes_changed", "fault_mtime_moved"],
    "d": ["missing_page_exit_not_2", "page_created"],
    "e": ["region_not_w"],
    "f": ["block_not_canonical"],
    "g": ["fault_exit_not_2"],
    "h": ["outside_bytes_changed"],
}

# Near-miss markers (claims C-DASH-17): other spacing, other case, split by a line break. None holds the raw
# bytes of BEGIN or END, so each counts as an ordinary byte beside a real pair.
NEAR_MISS = [
    b"<!--  build-dashboard:data:begin -->",
    b"<!--build-dashboard:data:end-->",
    b"<!-- BUILD-DASHBOARD:DATA:BEGIN -->",
    b"<!-- Build-Dashboard:Data:End -->",
    b"<!-- build-dashboard:data:\nbegin -->",
    b"<!-- build-dashboard:data:\nend -->",
]
OLD_BLOCK = wrap(enc({"schema": SCHEMA, "ledger_time": "2020-01-01T00:00:00", "slugs": [], "other_rows": 0}))
REGION_CASES = ["p0", "starter", "crlf_outside", "old_block", "junk_region", "junk_lines", "empty_region"]
DECOY_EXIT = {"beside_pair": 0, "only_decoys": 2, "decoy_begin_real_end": 2, "real_begin_decoy_end": 2}


def with_region(page, reg):
    """The page with the bytes between its markers replaced by reg."""
    return page[: page.index(BEGIN) + len(BEGIN)] + reg + page[page.index(END):]


def region_page(s, name):
    """One page of the claim's success scope, every one holding exactly one marker pair."""
    if name == "starter":
        return s.starter()
    if name == "crlf_outside":
        return P0.replace(b"\n", b"\r\n")
    reg = {"p0": None, "old_block": OLD_BLOCK, "junk_region": b"junk", "junk_lines": b"\njunk\nmore junk\n",
           "empty_region": b""}[name]
    return P0 if reg is None else with_region(P0, reg)


def decoy_pages():
    """Pages with near-miss markers. A lax matcher (other spacing, other case, a line break inside) sees a marker
    pair where the raw bytes hold a single pair, or none."""
    d1, d2, d3, d4, d5, d6 = NEAR_MISS
    head = b"<!doctype html>\n<title>acme</title>\n"
    pair = BEGIN + b"\n" + END
    return {
        "beside_pair": (head + d1 + b"\n" + d4 + b"\n" + d5 + b"\n<p>before</p>\n" + pair + b"\n<p>after</p>\n"
                        + d2 + b"\n" + d3 + b"\n" + d6 + b"\n"),
        "only_decoys": head + b"\n".join(NEAR_MISS) + b"\n<p>after</p>\n",
        "decoy_begin_real_end": head + d1 + b"\n" + END + b"\n<p>after</p>\n",
        "real_begin_decoy_end": head + BEGIN + b"\n" + d2 + b"\n<p>after</p>\n",
    }


def mtime_of(path):
    try:
        return os.stat(path).st_mtime_ns
    except FileNotFoundError:
        return None


def region_run(s, page, typed=PAGE, page_rel=PAGE, place=True):
    """Put `page` (bytes; None = no page at all) at the page path, freeze, run write once, and judge the run with
    judge_region over bytes and os.stat taken after the freeze and after the run (T5, T8). The run itself also
    goes through the line judge and the delta judge. Returns (run, before bytes, after bytes)."""
    p = s.inrepo(page_rel)
    if place:
        if page is None:
            if os.path.exists(p):
                os.remove(p)
        else:
            s.place_page(page, rel=page_rel)
    s.check_ready()
    s.freeze()
    b_bytes, b_mtime = read_bytes(p), mtime_of(p)
    r = live_run(s, s.argv("write", page=typed), "write", typed=typed, page_rel=page_rel)
    a_bytes, a_mtime = read_bytes(p), mtime_of(p)
    rec = {"before": opt_latin(b_bytes), "after": opt_latin(a_bytes), "exit": r.exit,
           "mtime_before": b_mtime, "mtime_after": a_mtime}
    got = judge_region(rec)
    assert got == [], f"{got}: exit {r.exit}, out {r.out!r}, err {r.err!r}"
    return r, b_bytes, a_bytes


def test_c_dash_17_helpers_match_claims_0_4():
    """C-DASH-17 harness (claims 0.4, T12): the helpers the verdict leans on say what claims 0.4 says. The region
    of P0 holds one newline and strip(P0) is P0; W puts a newline before and after the script element; E sorts the
    keys, drops spaces and writes < > & as \\u escapes; a region is W(block) only with a canonical block; strip
    equality sees one outside byte."""
    assert region(P0) == b"\n" and strip(P0) == P0 and good_pair(P0)
    assert wrap(b"{}") == b'\n<script type="application/json" id="build-data">{}</script>\n'
    assert enc({"a": "<&>"}) == b'{"a":"\\u003c\\u0026\\u003e"}'
    assert enc({"b": 1, "a": [1, 2]}) == b'{"a":[1,2],"b":1}'
    good = wrap(enc({"schema": SCHEMA}))
    assert region_codes(good) == []
    assert region_codes(good[1:]) == ["region_not_w"]
    assert region_codes(good[:-1]) == ["region_not_w"]
    assert region_codes(wrap(b'{"schema": "' + SCHEMA.encode("ascii") + b'"}')) == ["block_not_canonical"]
    assert region_codes(wrap(b"{")) == ["block_not_json"]
    assert region_codes(wrap(enc({"x": 1}))) == [] and region_codes(wrap(enc([]))) == []
    assert region_codes(wrap(b"<")) == ["region_not_w"]
    assert strip(with_region(P0, b"junk")) == P0 == strip(with_region(P0, good))
    assert strip(P0.replace(b"before", b"befort")) != strip(P0)
    assert region(with_region(P0, b"x" + good)) == b"x" + good
    assert not good_pair(P0.replace(BEGIN, b"")) and not good_pair(P0 + BEGIN) and not good_pair(P0 + END)
    for name, page in decoy_pages().items():
        assert good_pair(page) == (name == "beside_pair"), name
    for d in NEAR_MISS:
        assert BEGIN not in d and END not in d
        assert re.sub(rb"\s+", b"", d.lower()) in (b"<!--build-dashboard:data:begin-->", b"<!--build-dashboard:data:end-->"), d


@pytest.mark.parametrize("case", REGION_CASES)
def test_c_dash_17_write_replaces_only_the_region(site, case):
    """C-DASH-17: on a page with exactly one begin and one end marker (P0, the starter copy, CRLF outside the
    region, a region that holds an old block, the word junk, junk lines, or nothing at all) write exits 0 and,
    re-read from disk, the region is W(block) with a canonical block, while the page with the region replaced by one
    newline equals the page before it byte for byte."""
    s = site
    page = region_page(s, case)
    assert good_pair(page), f"{case}: the test page holds no single marker pair"
    r, before, after = region_run(s, page)
    assert r.exit == 0, f"{case}: write exited {r.exit}: out {r.out!r}, err {r.err!r}"
    assert after != before, f"{case}: write left the page as it was"
    read_block(after)
    assert strip(after) == strip(before), f"{case}: an outside byte changed"
    assert region(after) != region(before), f"{case}: the region did not change"


def test_c_dash_17_write_replaces_a_block_the_script_wrote(site):
    """C-DASH-17: the region that holds the block of an earlier real write is replaced when the ledger moves: after
    a new failing review row, the second write exits 0, the block differs from the first, the region is W(block)
    again, and every outside byte survives."""
    s = site
    put_starter(s)
    r1, b1, a1 = region_run(s, s.starter())
    assert r1.exit == 0, f"first write exited {r1.exit}: err {r1.err!r}"
    first = read_block(a1)
    s.add_row("a", "review", "fail")
    r2, b2, a2 = region_run(s, None, place=False)
    assert r2.exit == 0, f"second write exited {r2.exit}: err {r2.err!r}"
    assert b2 == a1, "the page before the second write is not the first write's page"
    second = read_block(a2)
    assert region(a2) != region(a1) and second != first, "a new ledger row left the block as it was"
    assert strip(a2) == strip(s.starter()), "an outside byte of the starter copy changed"


@pytest.mark.parametrize("fault", sorted(marker_fault_pages()))
def test_c_dash_17_marker_fault_exits_2_and_keeps_the_page(site, fault):
    """C-DASH-17: with no marker, two begin markers, two end markers, the end marker first, only a begin marker
    or only an end marker (counted over raw bytes), write exits 2 and the page keeps its bytes and its
    st_mtime_ns (the run's own os.stat after a freeze). A valid --check first proves the script runs on this
    site."""
    s = site
    put_starter(s)
    control(s, "marker fault")
    page = marker_fault_pages()[fault]
    assert not good_pair(page)
    r, before, after = region_run(s, page)
    assert r.exit == 2, f"{fault}: write exited {r.exit}: out {r.out!r}, err {r.err!r}"
    assert after == before == page, f"{fault}: the page changed"


@pytest.mark.parametrize("typed", ["docs/design/build-dashboard.html", "docs/gone/build-dashboard.html"])
def test_c_dash_17_missing_page_exits_2_and_creates_nothing(site, typed):
    """C-DASH-17: a page that does not exist (deleted, or in a folder that does not exist) exits 2 and no file or
    folder appears. A valid --check first proves the script runs on this site."""
    s = site
    put_starter(s)
    control(s, "missing page")
    r, before, after = region_run(s, None, typed=typed, page_rel=typed)
    assert r.exit == 2, f"write on a missing page exited {r.exit}: out {r.out!r}, err {r.err!r}"
    assert before is None and after is None
    assert not os.path.exists(s.inrepo(typed)), "the missing page was created"
    assert not os.path.exists(os.path.dirname(s.inrepo(typed))) or typed.startswith("docs/design/")


@pytest.mark.parametrize("case", sorted(DECOY_EXIT))
def test_c_dash_17_near_miss_markers_are_ordinary_bytes(site, case):
    """C-DASH-17: markers with other spacing, other case or a line break inside count for nothing. Beside a real
    pair they survive byte for byte and write exits 0; alone, or paired with one real marker, they leave no pair:
    write exits 2 and the page keeps its bytes and st_mtime_ns."""
    s = site
    put_starter(s)
    control(s, "near-miss markers")
    page = decoy_pages()[case]
    assert good_pair(page) == (DECOY_EXIT[case] == 0), f"{case}: the page holds the wrong raw marker count"
    r, before, after = region_run(s, page)
    assert r.exit == DECOY_EXIT[case], f"{case}: write exited {r.exit}, want {DECOY_EXIT[case]}: out {r.out!r}, err {r.err!r}"
    if DECOY_EXIT[case] == 0:
        read_block(after)
        for d in NEAR_MISS:
            assert after.count(d) == before.count(d) == 1, f"{case}: the near-miss {d!r} did not survive"


@pytest.mark.parametrize("letter", sorted(EXPECT_17))
def test_c_dash_17_known_bad(letter):
    """C-DASH-17 (B_f): the stored bad run record judges with its exact hand-derived violation list, and its
    good twin judges []."""
    check_known_bad("C-DASH-17", letter, judge_region, EXPECT_17)


def test_c_dash_17_fixture_is_sound():
    """C-DASH-17 (B_f): the stored cases are exactly a to h, the letters of the claim's B_f list in the claims
    doc, well-formed, free of machine paths, each bad record unlike its twin."""
    check_fixture_sound("C-DASH-17", judge_region, EXPECT_17)


# ================================================================ C-DASH-18  atomic, idempotent, mode kept

EXPECT_18 = {
    "a": ["noop_touched"],
    "b": ["rewritten_in_place"],
    "c": ["mode_moved"],
    "d": ["extra_path"],
    "e": ["outside_bytes_changed"],
    "f": ["changed_mismatch"],
    "g": ["outside_bytes_changed"],
}

STAT_PAGES = ["p0", "starter"]
STAT_MODES = [0o640, 0o755]
BOM = b"\xef\xbb\xbf"
OUTSIDE_VARIANTS = ["bom", "crlf", "nul", "no_final_newline", "all_four"]


def outside_page(name):
    """P0 with one kind of awkward byte outside the region (claims C-DASH-18): a leading BOM, CRLF line ends, a NUL,
    no final newline, or all four at once."""
    if name == "bom":
        return BOM + P0
    if name == "crlf":
        return P0.replace(b"\n", b"\r\n")
    if name == "nul":
        return P0.replace(b"<p>before</p>", b"<p>be\x00fore</p>")
    if name == "no_final_newline":
        return P0.rstrip(b"\n")
    return BOM + P0.replace(b"\n", b"\r\n").replace(b"<p>before</p>", b"<p>be\x00fore</p>").rstrip(b"\r\n")


def outside_holds(name, page):
    """T2: the variant page really holds the awkward byte it names."""
    return {
        "bom": page.startswith(BOM),
        "crlf": b"\r\n" in page,
        "nul": b"\x00" in page,
        "no_final_newline": not page.endswith(b"\n"),
        "all_four": page.startswith(BOM) and b"\r\n" in page and b"\x00" in page and not page.endswith(b"\n"),
    }[name]


def judged(r, before, after, refusal_ok=False, what=""):
    got = judge_stat(rec_stat(r, before, after, refusal_ok=refusal_ok))
    assert got == [], f"{what}: {got}: exit {r.exit}, out {r.out!r}, err {r.err!r}, before {before['ino'], before['mode'], before['mtime_ns']}, after {after['ino'], after['mode'], after['mtime_ns']}"


@pytest.mark.parametrize("mode", STAT_MODES, ids=["m640", "m755"])
@pytest.mark.parametrize("name", STAT_PAGES)
def test_c_dash_18_write_swaps_the_inode_keeps_the_mode_then_repeats_as_a_no_op(site, name, mode):
    """C-DASH-18: with the page at mode 0o640 or 0o755 (P0 and the starter copy), the first write changes the bytes,
    so the inode is new, the mode bits stay, the page's folder gains no other path and "changed" is true. The same
    write again leaves bytes, inode and st_mtime_ns exactly as the first write left them (os.stat after the run,
    never the script's own word: T5, T8) and prints "changed": false."""
    s = site
    page = s.place_page(stat_page_bytes(s, name), mode=mode)
    assert stat.S_IMODE(os.stat(page).st_mode) == mode, "the test page did not take its mode"
    argv = s.argv("write")
    r1, b1, a1 = stat_live(s, argv)
    assert r1.exit == 0, f"first write exited {r1.exit}: out {r1.out!r}, err {r1.err!r}"
    judged(r1, b1, a1, what="first write")
    assert a1["bytes"] != b1["bytes"], "the first write did not change the page"
    assert a1["ino"] != b1["ino"], "the first write changed the bytes in place (same inode)"
    assert a1["mode"] == mode and b1["mode"] == mode, f"mode bits {b1['mode']:o} -> {a1['mode']:o}, want {mode:o}"
    read_block(raw(a1["bytes"]))
    r2, b2, a2 = stat_live(s, argv)
    assert r2.exit == 0, f"repeat write exited {r2.exit}: out {r2.out!r}, err {r2.err!r}"
    assert (b2["bytes"], b2["ino"], b2["mode"]) == (a1["bytes"], a1["ino"], a1["mode"]), "the page moved between the two writes"
    judged(r2, b2, a2, what="repeat write")
    assert (a2["bytes"], a2["ino"], a2["mtime_ns"], a2["mode"]) == (b2["bytes"], b2["ino"], b2["mtime_ns"], mode), (
        "the repeat write touched the page")
    assert r2.printed_changed() is False and r1.printed_changed() is True


def stat_page_bytes(s, name):
    return s.starter() if name == "starter" else P0


@pytest.mark.parametrize("name", OUTSIDE_VARIANTS)
def test_c_dash_18_outside_bytes_survive(site, name):
    """C-DASH-18: every byte outside the region survives a write: a leading BOM, CRLF line ends, a NUL, a missing
    final newline, and all four at once. The page with its region replaced by one newline equals the page before
    it, byte for byte; the region is W(block); the inode is new; the repeat write is a no-op."""
    s = site
    page = outside_page(name)
    assert good_pair(page) and outside_holds(name, page), f"{name}: the test page lacks its awkward byte or its marker pair"
    s.place_page(page)
    argv = s.argv("write")
    r1, b1, a1 = stat_live(s, argv)
    assert r1.exit == 0, f"{name}: write exited {r1.exit}: out {r1.out!r}, err {r1.err!r}"
    judged(r1, b1, a1, what=f"{name}: first write")
    after = raw(a1["bytes"])
    assert raw(b1["bytes"]) == page, f"{name}: the stat before the write does not hold the test page"
    assert after != page and a1["ino"] != b1["ino"], f"{name}: the write changed nothing"
    read_block(after)
    assert strip(after) == strip(page), f"{name}: an outside byte changed"
    assert outside_holds(name, after), f"{name}: the awkward byte did not survive"
    r2, b2, a2 = stat_live(s, argv)
    assert r2.exit == 0, f"{name}: repeat write exited {r2.exit}: err {r2.err!r}"
    judged(r2, b2, a2, what=f"{name}: repeat write")
    assert (a2["bytes"], a2["ino"], a2["mtime_ns"]) == (a1["bytes"], a1["ino"], b2["mtime_ns"])


def test_c_dash_18_invalid_utf8_outside_the_region(site):
    """C-DASH-18: one invalid UTF-8 byte outside the region leads to one of two outcomes only: exit 2 with nothing
    changed (bytes, inode, st_mtime_ns, folder listing), or exit 0 with every outside byte kept, the invalid byte
    included, and the region W(block)."""
    s = site
    page = P0.replace(b"<p>before</p>", b"<p>be\xfffore</p>")
    assert good_pair(page) and strict_text(page) is None, "the test page holds no invalid UTF-8 byte"
    s.place_page(page)
    r, b, a = stat_live(s, s.argv("write"))
    assert r.exit in (0, 2), f"write exited {r.exit}, want 0 or 2: out {r.out!r}, err {r.err!r}"
    judged(r, b, a, refusal_ok=True, what="invalid byte")
    assert raw(b["bytes"]) == page
    if r.exit == 0:
        read_block(raw(a["bytes"]))
        assert b"\xff" in raw(a["bytes"]) and strip(raw(a["bytes"])) == strip(page), "the invalid byte did not survive"
    else:
        assert a["bytes"] == b["bytes"] and a["ino"] == b["ino"] and a["mtime_ns"] == b["mtime_ns"]


@pytest.mark.parametrize("letter", sorted(EXPECT_18))
def test_c_dash_18_known_bad(letter):
    """C-DASH-18 (B_f): the stored bad run record judges with its exact hand-derived violation list, and its
    good twin judges []."""
    check_known_bad("C-DASH-18", letter, judge_stat, EXPECT_18)


def test_c_dash_18_fixture_is_sound():
    """C-DASH-18 (B_f): the stored cases are exactly a to g, the letters of the claim's B_f list in the claims
    doc, well-formed, free of machine paths, each bad record unlike its twin."""
    check_fixture_sound("C-DASH-18", judge_stat, EXPECT_18)
