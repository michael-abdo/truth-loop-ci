#!/usr/bin/env python3
"""gate_phase.py - the phase driver: run one checker, write one gate row, answer in one JSON object.

  gate_phase.py --repo R --slug S --stage ST --input P [--input P ...] [--pin-input SPEC ...] [--timeout N] [--force]
                [--model M] -- CHECKER [ARGS ...]
  gate_phase.py --repo R --slug S --stage ST-inspection --input P [--input P ...]
                --inspection --model M --independent-of A --status pass|fail --report-file F
                --expect-input-hash H --expect-input-stamp S
  gate_phase.py --repo R --slug S --stage ST --input P [--input P ...] --resume-only

Checker mode: the driver asks the ledger whether the stage may be skipped (latest gate passed on exactly
these input bytes). If so it prints the skip answer and starts nothing. Otherwise it runs the checker once,
with no shell, in the repo, under --timeout (default 600 seconds), and records ONE row through ledger.py.
The row status follows the checker's exit code and nothing else: 0 = pass, anything else = fail.
--model M records the model that ran the checker's phase on the row (stripped; one line; never changes the
status); without it the row's model stays blank.
--pin-input reads a spec's pull pin itself and adds the pinned pull record to the input set.

Inspection mode (stages that end in -inspection): no checker runs and resume is never consulted. A reader
that did not author the artifact states its verdict with --status and a report file whose first line reads
"verdict: pass" or "verdict: fail"; the row records that model, and a reader of the same model as the
author is refused (no row). The inputs must still read as the --resume-only probe saw them (hash and
change times).

Resume-only mode: answers the resume question in the one JSON shape and writes nothing.

Before any checker and before any row the driver replays the record (.truth/ledger.jsonl) the way
"ledger.py rebuild" does, in memory, and compares it with the index (.truth/ledger.db), opened read-only.
Stores that differ refuse the run as ledger_stale. The driver never writes a ledger file itself; every
write goes through ledger.py.

Exit: 0 for a pass, a skip or a resume answer; 1 for a fail row (a failing checker, a signal death, a
timeout, a failure to start, a failing inspection); 2 for a usage refusal or a driver error. The checker's
own exit code lives in checker.exit alone. Stdout is one JSON object:
  ok exit slug stage mode skipped status row_id input_hash inputs checker resume report_bytes
  (+ pin under --pin-input, + input_stamp in resume-only and inspection mode, + error on exit 2)
A usage refusal prints usage and one reason line on stderr, prints nothing on stdout and creates nothing.
"""
from __future__ import annotations

import sys

sys.dont_write_bytecode = True

import argparse
import hashlib
import json
import math
import os
import posixpath
import re
import sqlite3
import stat
import subprocess
import time
from urllib.parse import quote

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from ledger import Ledger  # noqa: E402

STAGE_RE = re.compile(r"[a-z][a-z0-9-]*(:[a-z0-9][a-z0-9._-]*)?")
SLUG_RE = re.compile(r"[A-Za-z0-9][A-Za-z0-9._-]*")
NAME_RE = re.compile(r"[a-z0-9][a-z0-9._-]*")
INFRA_STAGE_RE = re.compile(r"infra:[a-z0-9][a-z0-9._-]*")
SECONDS_RE = re.compile(r"([0-9]+\.?[0-9]*|\.[0-9]+)([eE][+-]?[0-9]+)?")
HEX_RE = re.compile(r"[0-9a-f]{64}")
INTERPRETER_RE = re.compile(r"python(3(\.[0-9]+)?)?(\.exe)?")
PIN_CANDIDATE_RX = re.compile(r"^\s*>\s*pull\s*:")
PIN_RX = re.compile(r"^\s*>\s*pull:\s*(\S+)\s+sha256:([0-9a-f]{64})\s*$")
STDOUT_CAP = 65536
STDERR_CAP = 4096
DEFAULT_TIMEOUT = 600
TIMEOUT_CEILING = 1000000
INSPECTION_SUFFIX = "-inspection"
INT64 = 2 ** 63
USAGE = (
    "usage: gate_phase.py --repo R --slug S --stage ST --input P [--input P ...] [--pin-input SPEC ...]\n"
    "         [--timeout N] [--force] [--model M] -- CHECKER [ARGS ...]\n"
    "       gate_phase.py --repo R --slug S --stage ST-inspection --input P [--input P ...]\n"
    "         --inspection --model M --independent-of A --status pass|fail --report-file F\n"
    "         --expect-input-hash H --expect-input-stamp S\n"
    "       gate_phase.py --repo R --slug S --stage ST --input P [--input P ...] --resume-only\n"
)
HELP = USAGE + (
    "\n"
    "  --repo R              repo root (a directory); the ledger lives under R/.truth\n"
    "  --slug S              the pipeline run's name\n"
    "  --stage ST            phase name: lower case letters, digits and dashes, then an optional :suffix\n"
    "  --input P             a file inside the repo the phase reads (repeat; at least one)\n"
    "  --pin-input SPEC      checker mode: read SPEC's pull pin and add the pinned pull record to the inputs\n"
    f"  --timeout N           checker timeout in seconds, greater than 0 (default {DEFAULT_TIMEOUT})\n"
    "  --force               run again although the ledger says the stage already passed\n"
    "  --inspection          record a reader's verdict instead of running a checker\n"
    "  --model M             the reader's model (inspection), or the model recorded on a checker row\n"
    "  --independent-of A    the artifact author's model (inspection)\n"
    "  --status pass|fail    the reader's verdict (inspection)\n"
    "  --report-file F       the reader's written report (inspection)\n"
    "  --expect-input-hash H   the input_hash a --resume-only probe printed (inspection)\n"
    "  --expect-input-stamp S  the input_stamp that probe printed (inspection)\n"
    "  --resume-only         answer the resume question; write nothing\n"
    "  -- CHECKER ...        everything after the first -- is the checker's argv\n"
)
KEYS = ("ok", "exit", "slug", "stage", "mode", "skipped", "status", "row_id", "input_hash", "inputs", "checker",
        "resume", "report_bytes")
KINDS = ("artifact", "gate", "link", "item", "signoff")
COLUMNS = {
    "artifact": ("id", "slug", "kind", "path", "sha256", "stage", "commit_sha", "at"),
    "gate": ("id", "slug", "stage", "checker", "status", "input_hash", "inputs", "report", "model", "at"),
    "link": ("id", "slug", "from_kind", "from_id", "to_kind", "to_id", "pin", "at"),
    "item": ("id", "slug", "gate_id", "text", "status", "closed_by", "at"),
    "signoff": ("id", "slug", "element_id", "owner", "decision_id", "verdict", "at"),
}


class Usage(Exception):
    pass


class Parser(argparse.ArgumentParser):
    def error(self, message):
        raise Usage(message)


def refuse(message):
    sys.stderr.write(USAGE)
    sys.stderr.write(f"gate_phase.py: error: {message}\n")
    sys.exit(2)


class Seconds(float):
    """A timeout that keeps the text it was typed as, so a report can print it as given."""
    text = ""


def positive_number(text):
    if not SECONDS_RE.fullmatch(text):
        raise argparse.ArgumentTypeError(f"not a number: {text}")
    value = Seconds(text)
    if not math.isfinite(value) or value <= 0:
        raise argparse.ArgumentTypeError(f"must be a finite number greater than 0: {text}")
    value.text = text
    return value


def hex_digest(text):
    if not HEX_RE.fullmatch(text):
        raise argparse.ArgumentTypeError(f"must be 64 lower-case hex digits: {text}")
    return text


class Once(argparse.Action):
    """A flag that may appear once: a second use is a usage refusal."""

    def __call__(self, parser, namespace, values, option_string=None):
        if getattr(namespace, "seen_" + self.dest, False):
            raise Usage(f"{option_string} given more than once")
        setattr(namespace, "seen_" + self.dest, True)
        setattr(namespace, self.dest, self.const if self.nargs == 0 else values)


def build_parser():
    p = Parser(prog="gate_phase.py", add_help=False, allow_abbrev=False)
    p.add_argument("--repo", required=True, action=Once)
    p.add_argument("--slug", required=True, action=Once)
    p.add_argument("--stage", required=True, action=Once)
    p.add_argument("--input", action="append", required=True, dest="inputs")
    p.add_argument("--pin-input", action="append", dest="pin_inputs")
    p.add_argument("--timeout", type=positive_number, default=None, action=Once)
    p.add_argument("--force", nargs=0, const=True, default=False, action=Once)
    p.add_argument("--inspection", nargs=0, const=True, default=False, action=Once)
    p.add_argument("--resume-only", nargs=0, const=True, default=False, action=Once, dest="resume_only")
    p.add_argument("--model", action=Once)
    p.add_argument("--checker-name", dest="checker_name", action=Once)
    p.add_argument("--independent-of", dest="independent_of", action=Once)
    p.add_argument("--status", choices=("pass", "fail"), action=Once)
    p.add_argument("--report-file", dest="report_file", action=Once)
    p.add_argument("--expect-input-hash", dest="expect_hash", type=hex_digest, action=Once)
    p.add_argument("--expect-input-stamp", dest="expect_stamp", type=hex_digest, action=Once)
    return p


INSPECTION_FLAGS = ("model", "independent_of", "status", "report_file", "expect_hash", "expect_stamp")
INSPECTION_NAMES = "--model, --independent-of, --status, --report-file, --expect-input-hash and --expect-input-stamp"


INSPECTION_NAMES_OTHER = "--independent-of, --status, --report-file, --expect-input-hash and --expect-input-stamp"


def one_line(name):
    """True when a trimmed name holds a line break (any character str.splitlines() splits at)."""
    return "".join(name.splitlines()) != name


def parse(argv):
    if "--" in argv:
        cut = argv.index("--")
        head, tail, dashed = argv[:cut], argv[cut + 1:], True
    else:
        head, tail, dashed = argv, [], False
    if "-h" in head or "--help" in head:
        sys.stderr.write(HELP)
        sys.exit(2)
    try:
        a = build_parser().parse_args(head)
    except Usage as e:
        refuse(str(e))
    if not STAGE_RE.fullmatch(a.stage):
        refuse(f"bad --stage: {a.stage!r}")
    if not SLUG_RE.fullmatch(a.slug):
        refuse(f"bad --slug: {a.slug!r}")
    modes = [name for name, on in (("a checker (--)", dashed), ("--inspection", a.inspection),
                                   ("--resume-only", a.resume_only)) if on]
    if not modes:
        refuse("no mode: give -- followed by the checker command, --inspection or --resume-only")
    if len(modes) > 1:
        refuse("two modes on one command line: " + " and ".join(modes))
    inspection_given = [n for n in INSPECTION_FLAGS if getattr(a, n) is not None]
    if a.inspection:
        if len(inspection_given) != len(INSPECTION_FLAGS):
            refuse(f"--inspection needs {INSPECTION_NAMES}")
        if a.timeout is not None:
            refuse("an inspection runs no checker; --timeout does not apply")
        if a.force:
            refuse("an inspection never resumes; --force does not apply")
        if a.pin_inputs:
            refuse("--pin-input belongs to a checker run")
        if not a.stage.endswith(INSPECTION_SUFFIX):
            refuse(f"an inspection row belongs to a stage that ends in {INSPECTION_SUFFIX}: {a.stage}")
        a.model, a.independent_of = a.model.strip(), a.independent_of.strip()
        for flag, name in (("--model", a.model), ("--independent-of", a.independent_of)):
            if not name or one_line(name):
                refuse(f"{flag} must name one model: not empty, no line break")
        if a.checker_name is not None:
            refuse("--checker-name belongs to a checker run")
        a.mode = "inspection"
    elif a.resume_only:
        for flag, given in (("--timeout", a.timeout is not None), ("--force", a.force),
                            ("--pin-input", bool(a.pin_inputs)), (INSPECTION_NAMES, bool(inspection_given)),
                            ("--checker-name", a.checker_name is not None)):
            if given:
                refuse(f"--resume-only takes only --repo, --slug, --stage and --input; not {flag}")
        a.mode = "resume-only"
    else:
        if not tail:
            refuse("a checker run needs -- followed by the checker command")
        other = [n for n in inspection_given if n != "model"]
        if other:
            refuse(f"{INSPECTION_NAMES_OTHER} belong to --inspection")
        if a.model is not None:
            a.model = a.model.strip()
            if not a.model or one_line(a.model):
                refuse("--model must name one model: not empty, no line break")
        if a.stage.endswith(INSPECTION_SUFFIX):
            refuse(f"a checker run never writes a stage that ends in {INSPECTION_SUFFIX}: {a.stage}")
        if a.checker_name is not None:
            if not INFRA_STAGE_RE.fullmatch(a.stage):
                refuse(f"--checker-name belongs to a stage of the form infra:<runner>: {a.stage}")
            if not NAME_RE.fullmatch(a.checker_name):
                refuse(f"bad --checker-name: {a.checker_name!r}")
        if a.timeout is None:
            a.timeout = positive_number(str(DEFAULT_TIMEOUT))
        a.mode = "checker"
    a.pin_inputs = a.pin_inputs or []
    return a, tail


def inside(root, path):
    return path != root and os.path.commonpath([root, path]) == root


def resolve_one(repo, real_repo, item, flag):
    """One input as its normalized repo-relative POSIX name. A name that leaves the repo, or a symlink whose
    target does, is a usage refusal; the driver never rewrites an outside name into an inside one."""
    joined = os.path.abspath(os.path.join(repo, item))
    if not inside(repo, joined):
        refuse(f"{flag} outside the repo: {item}")
    if not inside(real_repo, os.path.realpath(joined)):
        refuse(f"{flag} resolves outside the repo: {item}")
    return os.path.relpath(joined, repo).replace(os.sep, "/")


def emit(obj):
    sys.stdout.write(json.dumps(obj) + "\n")
    sys.stdout.flush()


def answer(a, **kw):
    obj = {k: None for k in KEYS}
    obj.update({"slug": a.slug, "stage": a.stage, "mode": a.mode, "skipped": False, "inputs": [], "ok": False,
                "exit": 2})
    if a.mode != "checker":
        obj["input_stamp"] = None
    if a.pin_inputs:
        obj["pin"] = None
    obj.update(kw)
    return obj


def fail_out(a, token, detail, **kw):
    obj = answer(a, **kw)
    obj["error"] = f"{token}: {detail}"
    emit(obj)
    sys.exit(2)


def clip(raw, cap):
    return raw[:cap].decode("utf-8", "replace")


def as_bytes(value):
    if value is None:
        return b""
    if isinstance(value, str):
        return value.encode("utf-8", "replace")
    return value


def stdout_part(raw):
    text = clip(raw, STDOUT_CAP)
    if len(raw) > STDOUT_CAP:
        text += f"…[truncated {len(raw) - STDOUT_CAP} bytes]"
    return text


def stderr_part(raw):
    if not raw:
        return ""
    return "\n--- stderr ---\n" + clip(raw, STDERR_CAP)


def seconds_text(n):
    typed = getattr(n, "text", "")
    if typed:
        return typed
    value = float(n)
    return str(int(value)) if value == int(value) else repr(value)


def checker_name(argv):
    """R-GATE-11: the basename of argv[0], unless that is a Python interpreter; then the first later element
    that names (-c: the interpreter; -m: the module; -W, -X and --check-hash-based-pycs skip their value; any
    other dash element is skipped; any other element: its basename)."""
    base = os.path.basename(argv[0])
    if not INTERPRETER_RE.fullmatch(base):
        return base
    rest = argv[1:]
    i = 0
    while i < len(rest):
        element = rest[i]
        if element == "-c":
            return base
        if element == "-m":
            return rest[i + 1] if i + 1 < len(rest) else base
        if element in ("-W", "-X", "--check-hash-based-pycs"):
            i += 2
            continue
        if element.startswith("-"):
            i += 1
            continue
        return os.path.basename(element)
    return base


def run_checker(argv, repo, timeout):
    """One subprocess call. Returns (exit or None, stdout bytes, stderr bytes, seconds, report)."""
    started = time.monotonic()
    try:
        done = subprocess.run(argv, cwd=repo, capture_output=True, timeout=min(float(timeout), TIMEOUT_CEILING))
    except subprocess.TimeoutExpired as e:
        out, err = as_bytes(e.stdout), as_bytes(e.stderr)
        body = stdout_part(out) + stderr_part(err)
        report = f"TIMEOUT after {seconds_text(timeout)}s" + ("\n" + body if body else "")
        return None, len(out), len(err), time.monotonic() - started, report
    except (OSError, ValueError) as e:
        return None, 0, 0, time.monotonic() - started, f"CANNOT START: {e}"
    out, err = done.stdout or b"", done.stderr or b""
    report = stdout_part(out) + stderr_part(err)
    return done.returncode, len(out), len(err), time.monotonic() - started, report


# ---- the inputs: bytes and change times in one pass ---------------------------------------------------------
def read_inputs(repo, rels):
    """(rows, input_hash, input_stamp) for the sorted, unique names. Per name: the change time of the name by
    lstat, the change time of the file it reaches by stat, then its bytes. On a fault: (None, token, name)."""
    rows, stamp = [], hashlib.sha256()
    for rel in rels:
        path = os.path.join(repo, rel)
        try:
            by_name = os.lstat(path).st_ctime_ns
            by_file = os.stat(path).st_ctime_ns
            h = hashlib.sha256()
            with open(path, "rb") as f:
                for chunk in iter(lambda: f.read(65536), b""):
                    h.update(chunk)
        except FileNotFoundError:
            return None, "input_missing", rel
        except OSError:
            return None, "input_unreadable", rel
        stamp.update(f"{by_name}\n{by_file}\n".encode())
        rows.append({"path": rel, "sha256": h.hexdigest()})
    digest = hashlib.sha256("\n".join(f"{r['path']} {r['sha256']}" for r in rows).encode()).hexdigest()
    return rows, digest, stamp.hexdigest()


# ---- the ledger's own paths (token 5) -------------------------------------------------------------------------
def ledger_fault(repo):
    """Why the ledger folder or its files cannot take a read or a write, or None. Looks only; creates nothing."""
    folder = os.path.join(repo, ".truth")
    if os.path.lexists(folder):
        if not os.path.isdir(folder):
            return "cannot use .truth: not a folder"
        if not os.access(folder, os.R_OK | os.W_OK | os.X_OK):
            return "cannot read or write in .truth"
    elif not os.access(repo, os.W_OK | os.X_OK):
        return "cannot create .truth"
    for name in ("ledger.jsonl", "ledger.db"):
        path = os.path.join(folder, name)
        if not os.path.lexists(path):
            continue
        target = os.path.realpath(path)
        if os.path.isdir(target):
            return f"cannot use .truth/{name}: a folder"
        if os.path.exists(target):
            if not os.path.isfile(target):
                return f"cannot use .truth/{name}: not a regular file"
            if not os.access(target, os.R_OK | os.W_OK):
                return f"cannot read or write .truth/{name}"
        else:
            parent = os.path.dirname(target)
            if not os.path.isdir(parent) or not os.access(parent, os.W_OK | os.X_OK):
                return f"cannot create the target of .truth/{name}"
    return None


# ---- the record against the index (token 6) -------------------------------------------------------------------
def rows_of(cursor):
    names = [d[0] for d in cursor.description]
    return [dict(zip(names, r)) for r in cursor.fetchall()]


def plain(value):
    return not isinstance(value, (list, dict))


def line_fault(rec):
    """Why one record line cannot be replayed (free text), or None."""
    if not isinstance(rec, dict):
        return "not a JSON object"
    if "op" not in rec:
        return "no op"
    op = rec["op"]
    if not isinstance(op, str) or (op not in KINDS and op != "item_close"):
        return "op is neither a row kind nor item_close"
    if "id" not in rec:
        return "no id"
    ident = rec["id"]
    if type(ident) is not int:
        return "id is not an integer"
    if not -INT64 <= ident < INT64:
        return "id is outside the signed 64-bit range"
    if not all(plain(v) for v in rec.values()):
        return "a value is a list or an object"
    if op == "item_close":
        if "closed_by" not in rec:
            return "item_close has no closed_by"
        return None
    unknown = [k for k in rec if k != "op" and k not in COLUMNS[op]]
    if unknown:
        return f"{unknown[0]} is no column of {op}"
    return None


def replay_record(path):
    """Replay the record the way `ledger.py rebuild` does, in memory. Returns (fault, rows, free): the
    ledger_stale detail or None, the replayed rows by kind, and the (kind, id) pairs whose `at` a rebuild would
    stamp from its own clock."""
    with open(path, "rb") as f:
        data = f.read()
    lines = data.split(b"\n")
    unfinished = bool(data) and not data.endswith(b"\n")
    if not unfinished:
        lines.pop()
    seen, free = {k: {} for k in KINDS}, set()
    mem = sqlite3.connect(":memory:")
    try:
        mem.execute("CREATE TABLE artifact (id INTEGER PRIMARY KEY, slug TEXT, kind TEXT, path TEXT, sha256 TEXT, "
                    "stage TEXT, commit_sha TEXT, at TEXT)")
        mem.execute("CREATE TABLE gate (id INTEGER PRIMARY KEY, slug TEXT, stage TEXT, checker TEXT, status TEXT, "
                    "input_hash TEXT, inputs TEXT, report TEXT, model TEXT, at TEXT)")
        mem.execute("CREATE TABLE link (id INTEGER PRIMARY KEY, slug TEXT, from_kind TEXT, from_id TEXT, "
                    "to_kind TEXT, to_id TEXT, pin TEXT, at TEXT)")
        mem.execute("CREATE TABLE item (id INTEGER PRIMARY KEY, slug TEXT, gate_id INTEGER, text TEXT, "
                    "status TEXT, closed_by TEXT, at TEXT)")
        mem.execute("CREATE TABLE signoff (id INTEGER PRIMARY KEY, slug TEXT, element_id TEXT, owner TEXT, "
                    "decision_id TEXT, verdict TEXT, at TEXT)")
        for n, raw in enumerate(lines, 1):
            try:
                text = raw.decode("utf-8")
            except UnicodeDecodeError:
                return f"unreplayable line {n}: not valid UTF-8", None, None
            if not text.strip():
                continue
            try:
                rec = json.loads(text)
            except ValueError:
                return f"unreplayable line {n}: not JSON", None, None
            why = line_fault(rec)
            if why:
                return f"unreplayable line {n}: {why}", None, None
            op, ident = rec["op"], rec["id"]
            if op != "item_close":
                if ident in seen[op]:
                    return f"duplicate {op} id {ident} at line {n}", None, None
                seen[op][ident] = n
                if not rec.get("at"):
                    free.add((op, ident))
            v = [rec.get(c) for c in COLUMNS.get(op, ())]
            try:
                if op == "artifact":
                    mem.execute("INSERT INTO artifact (id, slug, kind, path, sha256, stage, commit_sha, at) "
                                "VALUES (?, ?, ?, ?, ?, ?, ?, ?)", v)
                elif op == "gate":
                    mem.execute("INSERT INTO gate (id, slug, stage, checker, status, input_hash, inputs, report, "
                                "model, at) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)", v)
                elif op == "link":
                    mem.execute("INSERT INTO link (id, slug, from_kind, from_id, to_kind, to_id, pin, at) "
                                "VALUES (?, ?, ?, ?, ?, ?, ?, ?)", v)
                elif op == "item":
                    mem.execute("INSERT INTO item (id, slug, gate_id, text, status, closed_by, at) "
                                "VALUES (?, ?, ?, ?, ?, ?, ?)", v)
                elif op == "signoff":
                    mem.execute("INSERT INTO signoff (id, slug, element_id, owner, decision_id, verdict, at) "
                                "VALUES (?, ?, ?, ?, ?, ?, ?)", v)
                else:
                    mem.execute("UPDATE item SET status = 'closed', closed_by = ? WHERE id = ?",
                                (rec["closed_by"], ident))
            except (OverflowError, UnicodeError, sqlite3.Error):
                return f"unreplayable line {n}: a value cannot be stored", None, None
        if unfinished:
            return (f"no final newline after line {len(lines)}: append one newline to .truth/ledger.jsonl", None,
                    None)
        rows = {
            "artifact": rows_of(mem.execute("SELECT * FROM artifact ORDER BY id")),
            "gate": rows_of(mem.execute("SELECT * FROM gate ORDER BY id")),
            "link": rows_of(mem.execute("SELECT * FROM link ORDER BY id")),
            "item": rows_of(mem.execute("SELECT * FROM item ORDER BY id")),
            "signoff": rows_of(mem.execute("SELECT * FROM signoff ORDER BY id")),
        }
    finally:
        mem.close()
    return None, rows, free


def index_rows(path):
    """The index's rows by kind, opened read-only. A kind without a table has no rows. Raises sqlite3.Error when
    the file holds no readable database."""
    con = sqlite3.connect("file:" + quote(path) + "?mode=ro", uri=True)
    try:
        tables = {r[0] for r in con.execute("SELECT name FROM sqlite_master WHERE type = 'table'").fetchall()}
        out = {}
        if "artifact" in tables:
            out["artifact"] = rows_of(con.execute("SELECT * FROM artifact ORDER BY id"))
        if "gate" in tables:
            out["gate"] = rows_of(con.execute("SELECT * FROM gate ORDER BY id"))
        if "link" in tables:
            out["link"] = rows_of(con.execute("SELECT * FROM link ORDER BY id"))
        if "item" in tables:
            out["item"] = rows_of(con.execute("SELECT * FROM item ORDER BY id"))
        if "signoff" in tables:
            out["signoff"] = rows_of(con.execute("SELECT * FROM signoff ORDER BY id"))
    finally:
        con.close()
    return out


def kind_differs(kind, want, have, free):
    """True when the index rows of one kind are not the replayed rows: other ids, or any column unequal."""
    left = {row["id"]: row for row in want}
    right = {}
    for row in have:
        if row.get("id") in right:
            return True
        right[row.get("id")] = row
    if set(left) != set(right):
        return True
    for ident, row in left.items():
        other = right[ident]
        if set(other) != set(COLUMNS[kind]):
            return True
        for col in COLUMNS[kind]:
            if col == "at" and (kind, ident) in free:
                continue
            if type(row[col]) is not type(other[col]) or row[col] != other[col]:
                return True
    return False


def store_fault(repo):
    """The ledger_stale detail when the record and the index are not in step, else None. Changes nothing."""
    folder = os.path.join(repo, ".truth")
    record = os.path.join(folder, "ledger.jsonl")
    index = os.path.join(folder, "ledger.db")
    has_record = os.path.isfile(record)
    if has_record:
        fault, want, free = replay_record(record)
        if fault:
            return fault
    else:
        want, free = {k: [] for k in KINDS}, set()
    have = {}
    if os.path.exists(index):
        try:
            have = index_rows(index)
        except sqlite3.Error:
            return ("the index .truth/ledger.db holds no readable database: remove .truth/ledger.db, "
                    "then run ledger.py rebuild")
    if not has_record and any(have.get(k) for k in KINDS):
        return "the record .truth/ledger.jsonl is missing while the index holds rows: restore .truth/ledger.jsonl"
    for kind in KINDS:
        if kind_differs(kind, want[kind], have.get(kind, []), free):
            return f"the record and the index differ in {kind} rows: run ledger.py rebuild"
    return None


# ---- the resume question without a write ----------------------------------------------------------------------
def ask_resume(repo, slug, stage, rels, digest):
    """What `ledger.py resume` answers, from the index read-only; no index file counts as no gate yet.
    Returns (answer, the latest gate row's checker and model or None)."""
    miss = {"skip": False, "reason": "no gate yet", "input_hash": digest}
    index = os.path.join(repo, ".truth", "ledger.db")
    if not os.path.exists(index):
        return miss, None
    con = sqlite3.connect("file:" + quote(index) + "?mode=ro", uri=True)
    try:
        con.row_factory = sqlite3.Row
        led = Ledger.__new__(Ledger)
        led.repo, led.db = repo, con
        try:
            reply = led.resume(slug, stage, rels)
            gate = led.latest_gate(slug, stage) if reply.get("gate_id") is not None else None
        except sqlite3.OperationalError:
            return miss, None
        row = {"checker": gate["checker"], "model": gate["model"]} if gate is not None else None
    finally:
        con.close()
    return reply, row


def pin_candidates(data):
    """The live lines of a spec that start a pull pin: the line rule dashboard_match.py applies."""
    lines = data.decode("utf-8", errors="replace").split("\n")
    lines = [ln[:-1] if ln.endswith("\r") else ln for ln in lines]
    found = []
    fenced = False
    comment = False
    for line in lines:
        if comment:
            comment = "-->" not in line
            continue
        if line.lstrip().startswith(("```", "~~~")):
            fenced = not fenced
            continue
        if fenced:
            continue
        start = line.rfind("<!--")
        comment = start >= 0 and "-->" not in line[start + 4:]
        if comment:
            continue
        if PIN_CANDIDATE_RX.match(line):
            found.append(line)
    return found


def readable(path):
    try:
        with open(path, "rb") as f:
            while f.read(65536):
                pass
    except OSError:
        return False
    return True


def read_pin(repo, real_repo, spec_rel):
    """R-GATE-12: (reading, added file name or None). The driver never fails a gate on its own reading."""
    with open(os.path.join(repo, spec_rel), "rb") as f:
        data = f.read()

    def reading(path, added, reason):
        return {"spec": spec_rel, "path": path, "added": added, "reason": reason}

    found = pin_candidates(data)
    if not found:
        return reading(None, False, "unpinned"), None
    if len(found) > 1:
        return reading(None, False, "multiple"), None
    m = PIN_RX.match(found[0])
    if not m or os.path.isabs(m.group(1)):
        return reading(None, False, "malformed"), None
    written = m.group(1)
    name = posixpath.normpath(posixpath.join(posixpath.dirname(spec_rel), written))
    target = os.path.abspath(os.path.join(repo, name))
    if not inside(repo, target) or not inside(real_repo, os.path.realpath(target)):
        return reading(written, False, "outside"), None
    rel = os.path.relpath(target, repo).replace(os.sep, "/")
    if not os.path.isfile(target):
        return reading(rel, False, "missing"), None
    if not readable(target):
        return reading(rel, False, "unreadable"), None
    return reading(rel, True, None), rel


def run(a, tail, repo, real_repo, st):
    """The whole flow past argument parsing. `st` collects what an answer or an error object may carry."""
    given = sorted({resolve_one(repo, real_repo, item, "--input") for item in a.inputs})
    specs = [resolve_one(repo, real_repo, item, "--pin-input") for item in a.pin_inputs]

    for rel in sorted(set(given) | set(specs)):
        if not os.path.isfile(os.path.join(repo, rel)):
            fail_out(a, "input_missing", rel)

    pin = None
    rels = set(given) | set(specs)
    if a.pin_inputs:
        pin = []
        for spec in specs:
            try:
                reading, added = read_pin(repo, real_repo, spec)
            except OSError:
                fail_out(a, "input_unreadable", spec)
            pin.append(reading)
            if added:
                rels.add(added)
        if len(pin) == 1:
            pin = pin[0]
    rels = sorted(rels)

    rows, digest, stamp = read_inputs(repo, rels)
    if rows is None:
        fail_out(a, digest, stamp)
    st["inputs"], st["input_hash"] = rows, digest
    if a.mode != "checker":
        st["input_stamp"] = stamp
    if a.pin_inputs:
        st["pin"] = pin

    report = None
    if a.mode == "inspection":
        reader, author = a.model.casefold(), a.independent_of.casefold()
        if reader == author or reader in author or author in reader:
            fail_out(a, "same_model", f"the reader and the author share one name: {a.model} and {a.independent_of}", **st)
        try:
            if not stat.S_ISREG(os.stat(a.report_file).st_mode):
                raise OSError("not a regular file")
            with open(a.report_file, "rb") as f:
                raw = f.read()
        except OSError:
            fail_out(a, "report_unreadable", a.report_file, **st)
        report = raw.decode("utf-8", "replace")
        if report.split("\n", 1)[0].strip() != f"verdict: {a.status}":
            fail_out(a, "report_unreadable", f"the first line of {a.report_file} must read verdict: {a.status}", **st)

    fault = ledger_fault(repo)
    if fault:
        fail_out(a, "ledger_unwritable", fault, **st)
    fault = store_fault(repo)
    if fault:
        fail_out(a, "ledger_stale", fault, **st)

    if a.mode == "inspection" and (digest != a.expect_hash or stamp != a.expect_stamp):
        fail_out(a, "inputs_changed", "the inputs differ from the --resume-only probe", **st)

    if a.mode != "inspection":
        reply, latest = ask_resume(repo, a.slug, a.stage, rels, digest)
        st["resume"] = reply
        if a.mode == "resume-only":
            hit = bool(reply.get("skip"))
            if hit and a.stage.endswith(INSPECTION_SUFFIX) and not (
                    latest is not None and latest["checker"] == "inspection" and (latest["model"] or "").strip()):
                hit = False
                st["resume"] = {"skip": False, "reason": "the latest pass row is no inspection row with a model",
                                "input_hash": reply.get("input_hash"), "gate_id": reply.get("gate_id")}
            emit(answer(a, ok=hit, exit=0, skipped=hit, **st))
            return 0
        if reply.get("skip") and not a.force:
            emit(answer(a, ok=True, exit=0, skipped=True, **st))
            return 0

    if a.mode == "inspection":
        report = f"independent_of: {a.independent_of}\n" + report
        status, model, name = a.status, a.model, "inspection"
    else:
        code, out_n, err_n, secs, report = run_checker(tail, repo, a.timeout)
        name = a.checker_name if a.checker_name is not None else checker_name(tail)
        status, model = ("pass" if code == 0 else "fail"), a.model
        st["checker"] = {"name": name, "argv": tail, "exit": code, "stdout_bytes": out_n, "stderr_bytes": err_n,
                         "seconds": round(secs, 3)}

    row = Ledger(repo).gate(a.slug, a.stage, name, status, rels, report, model)

    code = 0 if status == "pass" else 1
    emit(answer(a, ok=(status == "pass"), exit=code, status=status, row_id=row["id"],
                report_bytes=len(report.encode("utf-8")), **st))
    return code


def main(argv):
    a, tail = parse(argv)
    if not a.repo or not os.path.isdir(a.repo):
        refuse(f"--repo is not a directory: {a.repo}")
    repo = os.path.abspath(a.repo)
    real_repo = os.path.realpath(repo)
    a.repo = repo
    st = {}
    try:
        return run(a, tail, repo, real_repo, st)
    except Exception as e:  # the catch-all of R-GATE-05, token 8: one object, never a traceback
        fail_out(a, "internal_error", type(e).__name__, **st)


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
