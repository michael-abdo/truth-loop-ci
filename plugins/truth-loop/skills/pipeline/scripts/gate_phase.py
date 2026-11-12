#!/usr/bin/env python3
"""gate_phase.py - the phase driver: run one checker, write one gate row, answer in one JSON object.

  gate_phase.py --repo R --slug S --stage ST --input P [--input P ...] [--pin-input SPEC ...] [--timeout N] [--force]
                -- CHECKER [ARGS ...]
  gate_phase.py --repo R --slug S --stage ST --input P [--input P ...]
                --inspection --model M --independent-of A --status pass|fail --report-file F
  gate_phase.py --repo R --slug S --stage ST --input P [--input P ...] --resume-only

Checker mode: the driver asks the ledger whether the stage may be skipped (latest gate passed on exactly
these input bytes). If so it prints the skip answer and starts nothing. Otherwise it runs the checker once,
with no shell, in the repo, under --timeout (default 600 seconds), and records ONE row through ledger.py.
The row status follows the checker's exit code and nothing else: 0 = pass, anything else = fail.
--pin-input reads a spec's pull pin itself and adds the pinned pull record to the input set.

Inspection mode: no checker runs and resume is never consulted. A reader that did not author the artifact
states its verdict with --status and a report file; the row records that model, and a reader of the same
model as the author is refused (no row).

Resume-only mode: answers the resume question in the one JSON shape and writes nothing.

The driver never touches the ledger files itself; every write goes through ledger.py.

Exit: 0 for a pass, a skip or a resume answer; 1 for a fail row (a failing checker, a signal death, a
timeout, a failure to start, a failing inspection); 2 for a usage refusal or a driver error. The checker's
own exit code lives in checker.exit alone. Stdout is one JSON object:
  ok exit slug stage mode skipped status row_id input_hash inputs checker resume report_bytes
  (+ pin under --pin-input, + error on exit 2)
A usage refusal prints usage and one reason line on stderr, prints nothing on stdout and creates nothing.
"""
from __future__ import annotations

import sys

sys.dont_write_bytecode = True

import argparse
import json
import math
import os
import posixpath
import re
import sqlite3
import subprocess
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from ledger import Ledger, input_hash  # noqa: E402

STAGE_RE = re.compile(r"[a-z][a-z0-9-]*(:[a-z0-9][a-z0-9._-]*)?")
INTERPRETER_RE = re.compile(r"python(3(\.[0-9]+)?)?(\.exe)?")
PIN_CANDIDATE_RX = re.compile(r"^\s*>\s*pull\s*:")
PIN_RX = re.compile(r"^\s*>\s*pull:\s*(\S+)\s+sha256:([0-9a-f]{64})\s*$")
STDOUT_CAP = 65536
STDERR_CAP = 4096
DEFAULT_TIMEOUT = 600
USAGE = (
    "usage: gate_phase.py --repo R --slug S --stage ST --input P [--input P ...] [--pin-input SPEC ...]\n"
    "         [--timeout N] [--force] -- CHECKER [ARGS ...]\n"
    "       gate_phase.py --repo R --slug S --stage ST --input P [--input P ...]\n"
    "         --inspection --model M --independent-of A --status pass|fail --report-file F\n"
    "       gate_phase.py --repo R --slug S --stage ST --input P [--input P ...] --resume-only\n"
)
HELP = USAGE + (
    "\n"
    "  --repo R            repo root (a directory); the ledger lives under R/.truth\n"
    "  --slug S            the pipeline run's name\n"
    "  --stage ST          phase name: lower case letters, digits and dashes, then an optional :suffix\n"
    "  --input P           a file inside the repo the phase reads (repeat; at least one)\n"
    "  --pin-input SPEC    checker mode: read SPEC's pull pin and add the pinned pull record to the inputs\n"
    f"  --timeout N         checker timeout in seconds, greater than 0 (default {DEFAULT_TIMEOUT})\n"
    "  --force             run again although the ledger says the stage already passed\n"
    "  --inspection        record a reader's verdict instead of running a checker\n"
    "  --model M           the reader's model (inspection)\n"
    "  --independent-of A  the artifact author's model (inspection)\n"
    "  --status pass|fail  the reader's verdict (inspection)\n"
    "  --report-file F     the reader's written report (inspection)\n"
    "  --resume-only       answer the resume question; write nothing\n"
    "  -- CHECKER ...      everything after the first -- is the checker's argv\n"
)
KEYS = ("ok", "exit", "slug", "stage", "mode", "skipped", "status", "row_id", "input_hash", "inputs", "checker",
        "resume", "report_bytes")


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
    try:
        value = Seconds(text)
    except ValueError:
        raise argparse.ArgumentTypeError(f"not a number: {text}")
    if not math.isfinite(value) or value <= 0:
        raise argparse.ArgumentTypeError(f"must be a finite number greater than 0: {text}")
    value.text = text
    return value


def build_parser():
    p = Parser(prog="gate_phase.py", add_help=False, allow_abbrev=False)
    p.add_argument("--repo", required=True)
    p.add_argument("--slug", required=True)
    p.add_argument("--stage", required=True)
    p.add_argument("--input", action="append", required=True, dest="inputs")
    p.add_argument("--pin-input", action="append", dest="pin_inputs")
    p.add_argument("--timeout", type=positive_number, default=None)
    p.add_argument("--force", action="store_true")
    p.add_argument("--inspection", action="store_true")
    p.add_argument("--resume-only", action="store_true", dest="resume_only")
    p.add_argument("--model")
    p.add_argument("--independent-of", dest="independent_of")
    p.add_argument("--status", choices=("pass", "fail"))
    p.add_argument("--report-file", dest="report_file")
    return p


INSPECTION_FLAGS = ("model", "independent_of", "status", "report_file")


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
    modes = [name for name, on in (("a checker (--)", dashed), ("--inspection", a.inspection),
                                   ("--resume-only", a.resume_only)) if on]
    if not modes:
        refuse("no mode: give -- followed by the checker command, --inspection or --resume-only")
    if len(modes) > 1:
        refuse("two modes on one command line: " + " and ".join(modes))
    inspection_given = [n for n in INSPECTION_FLAGS if getattr(a, n) is not None]
    if a.inspection:
        if len(inspection_given) != len(INSPECTION_FLAGS):
            refuse("--inspection needs --model, --independent-of, --status and --report-file")
        if a.timeout is not None:
            refuse("an inspection runs no checker; --timeout does not apply")
        if a.force:
            refuse("an inspection never resumes; --force does not apply")
        if a.pin_inputs:
            refuse("--pin-input belongs to a checker run")
        a.mode = "inspection"
    elif a.resume_only:
        for flag, given in (("--timeout", a.timeout is not None), ("--force", a.force),
                            ("--pin-input", bool(a.pin_inputs)), ("--model, --independent-of, --status and "
                                                                  "--report-file", bool(inspection_given))):
            if given:
                refuse(f"--resume-only takes only --repo, --slug, --stage and --input; not {flag}")
        a.mode = "resume-only"
    else:
        if not tail:
            refuse("a checker run needs -- followed by the checker command")
        if inspection_given:
            refuse("--model, --independent-of, --status and --report-file belong to --inspection")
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
    """R-GATE-11: the basename of argv[0], unless that is a Python interpreter; then the basename of the
    first later element that does not start with a dash (a -c program names the interpreter itself)."""
    base = os.path.basename(argv[0])
    if not INTERPRETER_RE.fullmatch(base):
        return base
    for element in argv[1:]:
        if element == "-c":
            return base
        if element.startswith("-"):
            continue
        return os.path.basename(element)
    return base


def run_checker(argv, repo, timeout):
    """One subprocess call. Returns (exit or None, stdout bytes, stderr bytes, seconds, report)."""
    started = time.monotonic()
    try:
        done = subprocess.run(argv, cwd=repo, capture_output=True, timeout=timeout)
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


def ledger_fault(repo):
    """Why the ledger folder or its files cannot take a write, or None. Looks only; creates nothing."""
    folder = os.path.join(repo, ".truth")
    if os.path.lexists(folder):
        if not os.path.isdir(folder):
            return "cannot use .truth: not a folder"
        if not os.access(folder, os.W_OK | os.X_OK):
            return "cannot write in .truth"
    elif not os.access(repo, os.W_OK | os.X_OK):
        return "cannot create .truth"
    try:
        names = sorted(n for n in os.listdir(folder) if n.startswith("ledger"))
    except OSError:
        names = []
    for name in names:
        path = os.path.join(folder, name)
        target = os.path.realpath(path)
        if os.path.isdir(target):
            return f"cannot write .truth/{name}: a folder"
        if os.path.exists(target):
            if not os.access(target, os.W_OK):
                return f"cannot write .truth/{name}"
        else:
            parent = os.path.dirname(target)
            if not os.path.isdir(parent) or not os.access(parent, os.W_OK | os.X_OK):
                return f"cannot create the target of .truth/{name}"
    return None


def open_ledger(repo):
    fault = ledger_fault(repo)
    if fault:
        return OSError(fault)
    try:
        return Ledger(repo)
    except (OSError, sqlite3.Error) as e:
        return e


def record(led, a, rels, checker_name_, status, report, model):
    try:
        return led.gate(a.slug, a.stage, checker_name_, status, rels, report, model)
    except (OSError, sqlite3.Error) as e:
        return e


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
    return reading(rel, True, None), rel


def main(argv):
    a, tail = parse(argv)
    if not a.repo or not os.path.isdir(a.repo):
        refuse(f"--repo is not a directory: {a.repo}")
    repo = os.path.abspath(a.repo)
    real_repo = os.path.realpath(repo)
    a.repo = repo
    given = sorted({resolve_one(repo, real_repo, item, "--input") for item in a.inputs})
    specs = [resolve_one(repo, real_repo, item, "--pin-input") for item in a.pin_inputs]

    def stop(token, detail, **kw):
        if a.pin_inputs and "pin" not in kw:
            kw["pin"] = None
        fail_out(a, token, detail, **kw)

    for rel in sorted(set(given) | set(specs)):
        if not os.path.isfile(os.path.join(repo, rel)):
            stop("input_missing", rel)

    pin = None
    rels = set(given) | set(specs)
    if a.pin_inputs:
        pin = []
        for spec in specs:
            try:
                reading, added = read_pin(repo, real_repo, spec)
            except OSError:
                stop("input_missing", spec)
            pin.append(reading)
            if added:
                rels.add(added)
        if len(pin) == 1:
            pin = pin[0]
    rels = sorted(rels)
    extra = {"pin": pin} if a.pin_inputs else {}

    try:
        digest, rows = input_hash(repo, rels)
    except FileNotFoundError as e:
        stop("input_missing", str(e))

    seen = dict(input_hash=digest, inputs=rows, **extra)

    if a.mode == "inspection":
        if a.model.strip().casefold() == a.independent_of.strip().casefold():
            fail_out(a, "same_model", f"the reader and the author both ran {a.model.strip()}", **seen)
        try:
            with open(a.report_file, "rb") as f:
                raw = f.read()
        except OSError:
            fail_out(a, "report_unreadable", a.report_file, **seen)

    led = open_ledger(repo)
    if isinstance(led, Exception):
        fail_out(a, "ledger_unwritable", str(led), **seen)

    resume = None
    if a.mode != "inspection":
        resume = led.resume(a.slug, a.stage, rels)
        if a.mode == "resume-only":
            skipped = bool(resume.get("skip"))
            emit(answer(a, ok=skipped, exit=0, skipped=skipped, resume=resume, **seen))
            return 0
        if resume.get("skip") and not a.force:
            emit(answer(a, ok=True, exit=0, skipped=True, resume=resume, **seen))
            return 0

    checker = None
    if a.mode == "inspection":
        report = f"independent_of: {a.independent_of.strip()}\n" + raw.decode("utf-8", "replace")
        status, model, name = a.status, a.model.strip(), "inspection"
    else:
        code, out_n, err_n, secs, report = run_checker(tail, repo, a.timeout)
        name = checker_name(tail)
        status, model = ("pass" if code == 0 else "fail"), None
        checker = {"name": name, "argv": tail, "exit": code, "stdout_bytes": out_n, "stderr_bytes": err_n,
                   "seconds": round(secs, 3)}

    row = record(led, a, rels, name, status, report, model)
    if isinstance(row, Exception):
        fail_out(a, "ledger_unwritable", str(row), **seen)

    code = 0 if status == "pass" else 1
    emit(answer(a, ok=(status == "pass"), exit=code, status=status, row_id=row["id"], checker=checker,
                resume=resume, report_bytes=len(report.encode("utf-8")), **seen))
    return code


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
