#!/usr/bin/env python3
"""gate_phase.py - the phase driver: run one checker, write one gate row, answer in one JSON object.

  gate_phase.py --repo R --slug S --stage ST --input P [--input P ...] [--timeout N] [--force] -- CHECKER [ARGS ...]
  gate_phase.py --repo R --slug S --stage ST --input P [--input P ...] [--force]
                --inspection --model M --independent-of A --status pass|fail --report-file F

Checker shape: the driver asks the ledger whether the stage may be skipped (latest gate passed on exactly
these input bytes). If so it prints the skip answer and starts nothing. Otherwise it runs the checker once,
with no shell, in the repo, under --timeout (default 600 seconds), and records ONE row through ledger.py.
The row status follows the checker's exit code and nothing else: 0 = pass, anything else = fail.

Inspection shape: no checker runs. A reader that did not author the artifact states its verdict with
--status and a report file; the row records that model, and a reader of the same model as the author
is refused (no row, even with --force).

The driver never touches the ledger files itself; every write goes through ledger.py.

Exit: the checker's own exit code when it ended normally; 1 for a signal death, a timeout, a failure to
start, or a failing inspection; 2 for a usage refusal or a driver error. Stdout is one JSON object:
  ok exit slug stage skipped status row_id input_hash inputs checker resume report_bytes   (+ error on exit 2)
A usage refusal prints usage on stderr, prints nothing on stdout and creates nothing.
"""
from __future__ import annotations

import sys

sys.dont_write_bytecode = True

import argparse
import json
import math
import os
import re
import sqlite3
import subprocess
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from ledger import Ledger, input_hash  # noqa: E402

STAGE_RE = re.compile(r"^[a-z][a-z0-9-]*$")
STDOUT_CAP = 65536
STDERR_CAP = 4096
DEFAULT_TIMEOUT = 600
USAGE = (
    "usage: gate_phase.py --repo R --slug S --stage ST --input P [--input P ...] [--timeout N] [--force]\n"
    "         -- CHECKER [ARGS ...]\n"
    "       gate_phase.py --repo R --slug S --stage ST --input P [--input P ...] [--force]\n"
    "         --inspection --model M --independent-of A --status pass|fail --report-file F\n"
)
HELP = USAGE + (
    "\n"
    "  --repo R            repo root; the ledger lives under R/.truth\n"
    "  --slug S            the pipeline run's name\n"
    "  --stage ST          phase name, lower case letters, digits and dashes\n"
    "  --input P           a file inside the repo the phase reads (repeat; at least one)\n"
    f"  --timeout N         checker timeout in seconds, greater than 0 (default {DEFAULT_TIMEOUT})\n"
    "  --force             run again although the ledger says the stage already passed\n"
    "  --inspection        record a reader's verdict instead of running a checker\n"
    "  --model M           the reader's model (inspection)\n"
    "  --independent-of A  the artifact author's model (inspection)\n"
    "  --status pass|fail  the reader's verdict (inspection)\n"
    "  --report-file F     the reader's written report (inspection)\n"
    "  -- CHECKER ...      everything after the first -- is the checker's argv\n"
)
KEYS = ("ok", "exit", "slug", "stage", "skipped", "status", "row_id", "input_hash", "inputs", "checker", "resume",
        "report_bytes")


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
    p.add_argument("--timeout", type=positive_number, default=None)
    p.add_argument("--force", action="store_true")
    p.add_argument("--inspection", action="store_true")
    p.add_argument("--model")
    p.add_argument("--independent-of", dest="independent_of")
    p.add_argument("--status", choices=("pass", "fail"))
    p.add_argument("--report-file", dest="report_file")
    return p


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
    if not STAGE_RE.match(a.stage):
        refuse(f"bad --stage: {a.stage!r}")
    if a.inspection:
        if dashed:
            refuse("an inspection runs no checker; drop the --")
        for name in ("model", "independent_of", "status", "report_file"):
            if getattr(a, name) is None:
                refuse("--inspection needs --model, --independent-of, --status and --report-file")
        if a.timeout is not None:
            refuse("an inspection runs no checker; --timeout does not apply")
    else:
        if not dashed or not tail:
            refuse("a checker run needs -- followed by the checker command")
        if any(getattr(a, n) is not None for n in ("model", "independent_of", "status", "report_file")):
            refuse("--model, --independent-of, --status and --report-file belong to --inspection")
        if a.timeout is None:
            a.timeout = positive_number(str(DEFAULT_TIMEOUT))
    return a, tail


def inside(root, path):
    return path != root and os.path.commonpath([root, path]) == root


def resolve_inputs(repo, given):
    """Each input as a repo-relative path. A path whose own name leaves the repo, or whose symlink target does,
    is a usage refusal; the driver never rewrites an outside name into an inside one."""
    real_repo = os.path.realpath(repo)
    rels = set()
    for item in given:
        joined = os.path.abspath(os.path.join(repo, item))
        if not inside(repo, joined):
            refuse(f"--input outside the repo: {item}")
        if not inside(real_repo, os.path.realpath(joined)):
            refuse(f"--input resolves outside the repo: {item}")
        rels.add(os.path.relpath(joined, repo))
    return sorted(rels)


def emit(obj):
    sys.stdout.write(json.dumps(obj) + "\n")
    sys.stdout.flush()


def answer(a, **kw):
    obj = {k: None for k in KEYS}
    obj.update({"slug": a.slug, "stage": a.stage, "skipped": False, "inputs": [], "ok": False, "exit": 2})
    obj.update(kw)
    return obj


def fail_out(a, token, detail, **kw):
    obj = answer(a, error=f"{token}: {detail}", **kw)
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
    return n.text or (str(int(n)) if n == int(n) else repr(n))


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
    except OSError as e:
        return None, 0, 0, time.monotonic() - started, f"CANNOT START: {e}"
    out, err = done.stdout or b"", done.stderr or b""
    report = stdout_part(out) + stderr_part(err)
    return done.returncode, len(out), len(err), time.monotonic() - started, report


def open_ledger(a):
    try:
        led = Ledger(a.repo)
        if os.path.isdir(led.jsonl) or (os.path.exists(led.jsonl) and not os.access(led.jsonl, os.W_OK)):
            raise OSError(f"cannot append to {os.path.relpath(led.jsonl, led.repo)}")
        if not os.path.exists(led.jsonl) and not os.access(led.dir, os.W_OK):
            raise OSError(f"cannot create {os.path.relpath(led.jsonl, led.repo)}")
        return led
    except (OSError, sqlite3.Error) as e:
        return e


def record(led, a, rels, checker_name, status, report, model):
    try:
        return led.gate(a.slug, a.stage, checker_name, status, rels, report, model)
    except (OSError, sqlite3.Error) as e:
        return e


def main(argv):
    a, tail = parse(argv)
    repo = os.path.abspath(a.repo)
    a.repo = repo
    if not os.path.isdir(repo):
        refuse(f"--repo is not a directory: {a.repo}")
    rels = resolve_inputs(repo, a.inputs)

    try:
        digest, rows = input_hash(repo, rels)
    except FileNotFoundError as e:
        fail_out(a, "input_missing", str(e))

    if a.inspection and a.model.strip().casefold() == a.independent_of.strip().casefold():
        fail_out(a, "same_model", f"the reader and the author both ran {a.model.strip()}",
                 input_hash=digest, inputs=rows)

    led = open_ledger(a)
    if isinstance(led, Exception):
        fail_out(a, "ledger_unwritable", str(led), input_hash=digest, inputs=rows)

    resume = led.resume(a.slug, a.stage, rels)
    if resume.get("skip") and not a.force:
        emit(answer(a, ok=True, exit=0, skipped=True, input_hash=digest, inputs=rows, resume=resume))
        return 0

    checker = None
    if a.inspection:
        try:
            with open(a.report_file, "rb") as f:
                raw = f.read()
        except OSError:
            fail_out(a, "report_unreadable", a.report_file, input_hash=digest, inputs=rows, resume=resume)
        report = f"independent_of: {a.independent_of.strip()}\n" + raw.decode("utf-8", "replace")
        status, model, name = a.status, a.model.strip(), "inspection"
        code = 0 if status == "pass" else 1
    else:
        code, out_n, err_n, secs, report = run_checker(tail, repo, a.timeout)
        status, model, name = ("pass" if code == 0 else "fail"), None, os.path.basename(tail[0])
        checker = {"argv": tail, "exit": code, "stdout_bytes": out_n, "stderr_bytes": err_n,
                   "seconds": round(secs, 3)}
        if code is None or code < 0:
            code = 1

    row = record(led, a, rels, name, status, report, model)
    if isinstance(row, Exception):
        fail_out(a, "ledger_unwritable", str(row), input_hash=digest, inputs=rows, resume=resume, checker=checker)

    emit(answer(a, ok=(status == "pass"), exit=code, status=status, row_id=row["id"], input_hash=digest,
                inputs=rows, checker=checker, resume=resume, report_bytes=len(report.encode("utf-8"))))
    return code


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
