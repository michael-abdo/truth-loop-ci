#!/usr/bin/env python3
"""dashboard_match.py: the dashboard-match gate (truth-loop pipeline, build step 6).

    python3 -I dashboard_match.py --spec <spec.md> [--max-age <hours>] [--now <ISO 8601 with offset>]

Reads one markdown spec and the pull record its `> pull: <path> sha256:<hex>` line pins, re-hashes the
record, checks the record's shape and age, evaluates every `Formula:` line of the spec's requirements
over the pulled values and compares each result with the pulled number inside the stated tolerance.

Contract (claims C-DASH-01..08, 11, 12, docs/specs/dashboard-match-claims.md):
  stdout  exactly one JSON object and one newline once the command line parsed; stderr free text only
  exit 0  at least one formula checked and no finding
  exit 1  findings (file, line, requirement, code, detail), sorted by (file rank, line, code, detail)
  exit 2  nothing checked (spec missing, unreadable or binary, zero requirements, no formula, internal
          error) as one JSON object; a refused command line prints usage on stderr and nothing on stdout

Standard library only. The record comes from the spec's pin alone: no flag, environment variable or
config file names another one, loosens a tolerance or changes an age limit. Nothing is written anywhere,
no ledger row included. Example ids are invented (R-ACME-01).
"""
import hashlib
import json
import math
import os
import re
import stat
import sys
from datetime import datetime, timezone

USAGE = "usage: dashboard_match.py --spec SPEC.md [--max-age HOURS] [--now ISO8601_WITH_OFFSET]"

BINARY_PROBE = 8192
SCHEMA = "truth-dashboard-pull/1"
DEFAULT_MAX_AGE = 24.0

HEADER_RX = re.compile(r"^(#{1,6})\s+(.*\S)\s*$")
STRICT_R = re.compile(r"^R-[A-Z0-9]+-[0-9]{2,}(?![A-Za-z0-9_-])")
FORMULA_RX = re.compile(r"^\s*(?:[-*+]\s+|\d+[.)]\s+)?[*_]*formula[*_]*\s*:[*_]*\s*(.*)$", re.I)
PIN_CANDIDATE_RX = re.compile(r"^\s*>\s*pull\s*:")
PIN_RX = re.compile(r"^\s*>\s*pull:\s*(\S+)\s+sha256:([0-9a-f]{64})\s*$")
KEY_RX = re.compile(r"[a-z][a-z0-9_]*")
INSTANT_RX = re.compile(r"^([0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2})(?:\.([0-9]{1,6}))?(Z|[+-][0-9]{2}:[0-9]{2})$")
NAIVE_RX = re.compile(r"^([0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2})(?:\.([0-9]{1,6}))?$")
AGE_ARG_RX = re.compile(r"^(?:[0-9]+(?:\.[0-9]*)?|\.[0-9]+)(?:[eE][+-]?[0-9]+)?$")
TOKEN_RX = re.compile(
    r"\s*(?:(?P<num>[0-9]+(?:\.[0-9]+)?(?:[eE][-+]?[0-9]+)?)"
    r"|(?P<id>[A-Za-z_][A-Za-z0-9_]*)"
    r"|(?P<pm>±|\+-)"
    r"|(?P<op>[-+*/(),=%]))")
DIGITS_RX = re.compile(r"[0-9]+")
FUNCS = ("sum", "min", "max", "abs", "round")

RECORD_FILE = "pull"
SPEC_FILE = "spec"


class UsageError(Exception):
    """The command line the parser refuses (exit 2, usage text, no JSON)."""


class Fail(Exception):
    """Nothing could be checked: exit 2 with a named token."""

    def __init__(self, token, detail):
        Exception.__init__(self, token)
        self.token = token
        self.detail = detail


class Malformed(Exception):
    """A formula body outside the closed grammar."""


class FormulaError(Exception):
    """An evaluation that has no honest value (zero_division, overflow)."""

    def __init__(self, detail):
        Exception.__init__(self, detail)
        self.detail = detail


# ---- command line -------------------------------------------------------------------------------------
def parse_instant(text):
    """('ok', aware datetime) | ('no_offset', None) | ('unparsable', None)."""
    m = INSTANT_RX.match(text)
    if m:
        frac = (m.group(2) or "").ljust(6, "0")
        offset = "+00:00" if m.group(3) == "Z" else m.group(3)
        try:
            return "ok", datetime.fromisoformat(m.group(1) + "." + frac + offset)
        except ValueError:
            return "unparsable", None
    m = NAIVE_RX.match(text)
    if m:
        try:
            datetime.fromisoformat(m.group(1) + "." + (m.group(2) or "").ljust(6, "0"))
        except ValueError:
            return "unparsable", None
        return "no_offset", None
    return "unparsable", None


def parse_args(argv):
    spec = None
    max_age = None
    now = None
    i = 0
    while i < len(argv):
        arg = argv[i]
        if arg in ("-h", "--help"):
            raise UsageError("help requested; a help run checks nothing")
        name, value = arg, None
        if arg.startswith("--") and "=" in arg:
            name, value = arg.split("=", 1)
        if name not in ("--spec", "--max-age", "--now"):
            raise UsageError("unrecognized argument: " + arg)
        if value is None:
            i += 1
            if i >= len(argv):
                raise UsageError("expected one value after " + name)
            value = argv[i]
        if value.startswith("-") or value == "":
            raise UsageError("expected a value after " + name + ", got " + repr(value))
        if name == "--spec":
            if spec is not None:
                raise UsageError("--spec given more than once")
            spec = value
        elif name == "--max-age":
            if max_age is not None:
                raise UsageError("--max-age given more than once")
            if not AGE_ARG_RX.match(value):
                raise UsageError("--max-age takes a non-negative number of hours, got " + repr(value))
            max_age = float(value)
            if not math.isfinite(max_age):
                raise UsageError("--max-age takes a finite number of hours, got " + repr(value))
        else:
            if now is not None:
                raise UsageError("--now given more than once")
            state, moment = parse_instant(value)
            if state != "ok":
                raise UsageError("--now takes an ISO 8601 time with a UTC offset, got " + repr(value))
            now = moment
        i += 1
    if spec is None:
        raise UsageError("--spec is required")
    return spec, (DEFAULT_MAX_AGE if max_age is None else max_age), now


# ---- reading files ------------------------------------------------------------------------------------
def read_input(path, kind):
    """Raw bytes of a regular, non-binary file; Fail(<kind>_missing|unreadable|binary) otherwise.
    The regular-file test runs before open(), so a FIFO never blocks."""
    try:
        info = os.stat(path)
    except (FileNotFoundError, NotADirectoryError, ValueError):
        raise Fail(kind + "_missing", path)
    except OSError as exc:
        raise Fail(kind + "_unreadable", path + " (" + type(exc).__name__ + ")")
    if not stat.S_ISREG(info.st_mode):
        raise Fail(kind + "_unreadable", path + " (not a regular file)")
    try:
        with open(path, "rb") as handle:
            data = handle.read()
    except OSError as exc:
        raise Fail(kind + "_unreadable", path + " (" + type(exc).__name__ + ")")
    if b"\0" in data[:BINARY_PROBE]:
        raise Fail(kind + "_binary", path)
    return data


def split_lines(data):
    text = data.decode("utf-8", errors="replace")
    lines = text.split("\n")
    return [ln[:-1] if ln.endswith("\r") else ln for ln in lines]


def scan(lines):
    """(inert flag per line, [(line_no, level, text)] for every non-inert header)."""
    inert = []
    headers = []
    fenced = False
    comment = False
    for n, line in enumerate(lines, 1):
        if comment:
            inert.append(True)
            comment = "-->" not in line
            continue
        if line.lstrip().startswith(("```", "~~~")):
            fenced = not fenced
            inert.append(True)
            continue
        if fenced:
            inert.append(True)
            continue
        start = line.rfind("<!--")
        comment = start >= 0 and "-->" not in line[start + 4:]
        if comment:
            inert.append(True)
            continue
        inert.append(False)
        m = HEADER_RX.match(line)
        if m:
            headers.append((n, len(m.group(1)), m.group(2).lstrip("*_`")))
    return inert, headers


def blocks_of(headers, total):
    """([requirement ids in document order, distinct], block id per line number 1..total (None outside))."""
    block = [None] * (total + 2)
    ids = []
    for i, (line, level, text) in enumerate(headers):
        m = STRICT_R.match(text)
        if not m:
            continue
        req = m.group(0)
        if req not in ids:
            ids.append(req)
        end = total + 1
        for other_line, other_level, other_text in headers[i + 1:]:
            if other_level <= level or STRICT_R.match(other_text):
                end = other_line
                break
        for n in range(line, end):
            block[n] = req
    return ids, block


# ---- the closed formula grammar -----------------------------------------------------------------------
def tokenize(body):
    tokens = []
    pos = 0
    while True:
        m = TOKEN_RX.match(body, pos)
        if not m:
            if body[pos:].strip():
                raise Malformed("token")
            return tokens
        kind = m.lastgroup
        tokens.append((kind, m.group(kind)))
        pos = m.end()


class Parser:
    def __init__(self, tokens):
        self.tokens = tokens
        self.pos = 0

    def peek(self):
        return self.tokens[self.pos] if self.pos < len(self.tokens) else (None, None)

    def take(self):
        tok = self.peek()
        if tok[0] is None:
            raise Malformed("end")
        self.pos += 1
        return tok

    def accept_op(self, symbol):
        if self.peek() == ("op", symbol):
            self.pos += 1
            return True
        return False

    def expect_op(self, symbol):
        if not self.accept_op(symbol):
            raise Malformed("expected " + symbol)

    def formula(self):
        kind, text = self.take()
        if kind != "id" or not KEY_RX.fullmatch(text) or text in FUNCS:
            raise Malformed("lhs")
        self.expect_op("=")
        expr = self.expr()
        tol = None
        if self.peek()[0] == "pm":
            self.pos += 1
            kind, number = self.take()
            if kind != "num":
                raise Malformed("tolerance")
            relative = self.accept_op("%")
            tol = (float(number), number + ("%" if relative else ""), relative)
        if self.peek()[0] is not None:
            raise Malformed("leftover")
        return text, expr, tol

    def expr(self):
        node = self.term()
        while self.peek() in (("op", "+"), ("op", "-")):
            op = self.take()[1]
            node = ("bin", op, node, self.term())
        return node

    def term(self):
        node = self.unary()
        while self.peek() in (("op", "*"), ("op", "/")):
            op = self.take()[1]
            node = ("bin", op, node, self.unary())
        return node

    def unary(self):
        if self.accept_op("-"):
            return ("neg", self.unary())
        return self.atom()

    def atom(self):
        kind, text = self.take()
        if kind == "num":
            return ("num", text)
        if kind == "op" and text == "(":
            node = self.expr()
            self.expect_op(")")
            return node
        if kind == "id":
            if text in FUNCS:
                return self.call(text)
            if not KEY_RX.fullmatch(text):
                raise Malformed("key")
            return ("key", text)
        raise Malformed("atom")

    def call(self, name):
        self.expect_op("(")
        args = [self.expr()]
        digits = None
        if name == "round":
            if self.accept_op(","):
                kind, text = self.take()
                if kind != "num" or not DIGITS_RX.fullmatch(text):
                    raise Malformed("digits")
                digits = int(text)
        elif name in ("sum", "min", "max"):
            while self.accept_op(","):
                args.append(self.expr())
        self.expect_op(")")
        return ("call", name, args, digits)


def parse_formula(body):
    """(lhs, expression tree, tolerance or None) or Malformed."""
    try:
        return Parser(tokenize(body)).formula()
    except RecursionError:
        raise Malformed("depth")


def keys_in(node, out):
    kind = node[0]
    if kind == "key":
        out.append(node[1])
    elif kind == "neg":
        keys_in(node[1], out)
    elif kind == "bin":
        keys_in(node[2], out)
        keys_in(node[3], out)
    elif kind == "call":
        for arg in node[2]:
            keys_in(arg, out)
    return out


def finite(x):
    if not math.isfinite(x):
        raise FormulaError("overflow")
    return x


def evaluate(node, values):
    kind = node[0]
    if kind == "num":
        return finite(float(node[1]))
    if kind == "key":
        return values[node[1]]
    if kind == "neg":
        return -evaluate(node[1], values)
    if kind == "bin":
        a = evaluate(node[2], values)
        b = evaluate(node[3], values)
        if node[1] == "+":
            return finite(a + b)
        if node[1] == "-":
            return finite(a - b)
        if node[1] == "*":
            return finite(a * b)
        if b == 0.0:
            raise FormulaError("zero_division")
        return finite(a / b)
    name, args, digits = node[1], [evaluate(a, values) for a in node[2]], node[3]
    if name == "sum":
        total = args[0]
        for x in args[1:]:
            total = finite(total + x)
        return total
    if name == "min":
        return min(args)
    if name == "max":
        return max(args)
    if name == "abs":
        return math.fabs(args[0])
    if digits is None:
        return finite(float(round(args[0])))
    return finite(round(args[0], digits))


def compare(key, values, expr, tol):
    """None when the formula holds, else the MISMATCH detail; FormulaError when it has no value."""
    result = evaluate(expr, values)
    lhs = values[key]
    diff = abs(lhs - result)
    if tol is None:
        ok = math.isclose(lhs, result, rel_tol=1e-9, abs_tol=0)
        label = "exact"
    else:
        limit = finite(tol[0])
        ok = diff <= (limit / 100 * abs(lhs) if tol[2] else limit)
        label = tol[1]
    if ok:
        return None
    return "lhs=%s expected=%r actual=%r difference=%r tolerance=%s" % (key, lhs, result, diff, label)


# ---- the pull record ----------------------------------------------------------------------------------
class Pairs(dict):
    dups = ()


def pairs_hook(pairs):
    out = Pairs()
    dups = []
    for k, v in pairs:
        if k in out and k not in dups:
            dups.append(k)
        out[k] = v
    out.dups = dups
    return out


def as_number(v):
    """The value as a finite float, or None for a bool, string, null, object, list, NaN or infinity."""
    if isinstance(v, bool) or not isinstance(v, (int, float)):
        return None
    try:
        x = float(v)
    except OverflowError:
        return None
    return x if math.isfinite(x) else None


def read_record(data):
    """(findings [(code, detail)], parsed object or None, source names, numbers {key: float})."""
    try:
        text = data.decode("utf-8")
    except UnicodeDecodeError:
        return [("PULL_INVALID", "not_utf8")], None, [], {}
    try:
        obj = json.loads(text, object_pairs_hook=pairs_hook)
    except (ValueError, RecursionError):
        return [("PULL_INVALID", "not_json")], None, [], {}
    if not isinstance(obj, dict):
        return [("PULL_INVALID", "not_object")], None, [], {}
    found = []
    names = []
    numbers = {}
    if obj.get("schema") != SCHEMA:
        found.append(("PULL_INVALID", "schema"))
    if not isinstance(obj.get("pulled_at"), str):
        found.append(("PULL_INVALID", "pulled_at"))
    sources = obj.get("sources")
    if not isinstance(sources, list) or not sources:
        found.append(("PULL_INVALID", "sources"))
    else:
        for i, src in enumerate(sources):
            if not isinstance(src, dict):
                found.append(("PULL_INVALID", "sources[%d]" % i))
                continue
            for field in ("name", "tool"):
                val = src.get(field)
                if not isinstance(val, str) or val == "":
                    found.append(("SOURCES_UNNAMED", "sources[%d]: %s" % (i, field)))
            if src.get("read_only") is not True:
                found.append(("PULL_NOT_READONLY", "sources[%d]" % i))
            if isinstance(src.get("name"), str) and src["name"] != "":
                names.append(src["name"])
    values = obj.get("values")
    if not isinstance(values, dict):
        found.append(("PULL_INVALID", "values"))
    else:
        for key in getattr(values, "dups", ()):
            found.append(("PULL_INVALID", "duplicate_key:" + key))
        for key, val in values.items():
            if not KEY_RX.fullmatch(key):
                found.append(("PULL_INVALID", "key_malformed:" + key))
            number = as_number(val)
            if number is None:
                found.append(("VALUE_NOT_NUMBER", key))
            else:
                numbers[key] = number
    return found, obj, names, numbers


# ---- the checker --------------------------------------------------------------------------------------
class Finder:
    def __init__(self):
        self.rows = []

    def add(self, file, line, requirement, code, detail):
        self.rows.append({"file": file, "line": line, "requirement": requirement, "code": code, "detail": detail})

    def sorted(self, spec_path):
        return sorted(self.rows, key=lambda f: (0 if f["file"] == spec_path else 1, f["line"] or 0, f["code"], str(f["detail"])))


def record_stage(data, pull_path, now, max_age, finder):
    """Stages V and F: (pulled_at, source names, numbers or None when M may not run)."""
    found, obj, names, numbers = read_record(data)
    for code, detail in found:
        finder.add(pull_path, None, None, code, detail)
    pulled_at = None
    if obj is not None and isinstance(obj.get("pulled_at"), str):
        pulled_at = obj["pulled_at"]
        state, moment = parse_instant(pulled_at)
        if state != "ok":
            finder.add(pull_path, None, None, "PULL_TIME_INVALID", state)
        else:
            age = (now - moment).total_seconds() / 3600.0
            if age < 0:
                finder.add(pull_path, None, None, "PULL_TIME_INVALID", "future")
            elif age > max_age:
                finder.add(pull_path, None, None, "PULL_STALE", "age_hours=%r max_age_hours=%r" % (age, max_age))
    return pulled_at, names, (None if found else numbers)


def run(spec_path, max_age, now):
    data = read_input(spec_path, "spec")
    spec_sha = hashlib.sha256(data).hexdigest()
    lines = split_lines(data)
    inert, headers = scan(lines)
    ids, block = blocks_of(headers, len(lines))
    if not ids:
        raise Fail("zero_requirements", "no requirement definition in " + spec_path)
    candidates = []
    pins = []
    for n, line in enumerate(lines, 1):
        if inert[n - 1]:
            continue
        m = FORMULA_RX.match(line)
        if m:
            candidates.append((n, m.group(1).strip()))
        if PIN_CANDIDATE_RX.match(line):
            pins.append((n, line))
    if not candidates:
        raise Fail("no_formulas", "no Formula: line in " + spec_path)

    finder = Finder()
    formulas = []
    seen = set()
    for n, body in candidates:
        req = block[n]
        if req is None:
            finder.add(spec_path, n, None, "FORMULA_OUTSIDE_REQUIREMENT", body)
            continue
        try:
            lhs, expr, tol = parse_formula(body)
        except Malformed:
            finder.add(spec_path, n, req, "FORMULA_MALFORMED", body)
            continue
        if lhs in seen:
            finder.add(spec_path, n, req, "DUPLICATE_FORMULA", lhs)
            continue
        seen.add(lhs)
        formulas.append((n, req, lhs, expr, tol))

    pull_path = None
    pull_sha = None
    pulled_at = None
    names = []
    numbers = None
    if not pins:
        finder.add(spec_path, None, None, "PULL_UNPINNED", "no pin line")
    elif len(pins) > 1:
        for n, line in pins[1:]:
            finder.add(spec_path, n, None, "PULL_PIN_DUPLICATE", line.strip())
    else:
        pin_line, text = pins[0]
        m = PIN_RX.match(text)
        if not m or os.path.isabs(m.group(1)):
            finder.add(spec_path, pin_line, None, "PULL_PIN_MALFORMED", text.strip())
        else:
            pull_path = os.path.normpath(os.path.join(os.path.dirname(spec_path), m.group(1)))
            try:
                record = read_input(pull_path, "pull")
            except Fail:
                record = None
                finder.add(spec_path, pin_line, None, "PULL_MISSING", pull_path)
            if record is not None:
                pull_sha = hashlib.sha256(record).hexdigest()
                if pull_sha != m.group(2):
                    finder.add(spec_path, pin_line, None, "PULL_HASH_DRIFT", "pinned %s actual %s" % (m.group(2), pull_sha))
                else:
                    pulled_at, names, numbers = record_stage(record, pull_path, now, max_age, finder)

    checked = 0
    if numbers is not None:
        for n, req, lhs, expr, tol in formulas:
            checked += 1
            order = [lhs] + keys_in(expr, [])
            absent = next((k for k in order if k not in numbers), None)
            if absent is not None:
                finder.add(spec_path, n, req, "UNKNOWN_KEY", absent)
                continue
            try:
                detail = compare(lhs, numbers, expr, tol)
            except FormulaError as exc:
                finder.add(spec_path, n, req, "FORMULA_ERROR", exc.detail)
                continue
            except OverflowError:
                finder.add(spec_path, n, req, "FORMULA_ERROR", "overflow")
                continue
            if detail is not None:
                finder.add(spec_path, n, req, "MISMATCH", detail)

    findings = finder.sorted(spec_path)
    if not findings and checked == 0:
        raise Fail("no_formulas", "no formula was checked in " + spec_path)
    code = 1 if findings else 0
    return {
        "ok": code == 0,
        "exit": code,
        "spec": spec_path,
        "spec_sha256": spec_sha,
        "pull": pull_path,
        "pull_sha256": pull_sha,
        "pulled_at": pulled_at,
        "sources": names,
        "formulas": checked,
        "requirement_ids": ids,
        "findings": findings,
    }


def exit2(error):
    return {"ok": False, "exit": 2, "error": error}


def main(argv):
    try:
        spec_path, max_age, now = parse_args(argv)
    except UsageError as exc:
        sys.stderr.write(USAGE + "\n")
        sys.stderr.write("dashboard_match.py: " + str(exc) + "\n")
        return 2
    try:
        result = run(spec_path, max_age, now if now is not None else datetime.now(timezone.utc))
    except Fail as exc:
        result = exit2(exc.token + ": " + exc.detail)
    except Exception as exc:
        result = exit2("internal_error: " + type(exc).__name__)
    if result["exit"] != 0:
        sys.stderr.write("dashboard_match.py: exit %d\n" % result["exit"])
    sys.stdout.write(json.dumps(result) + "\n")
    sys.stdout.flush()
    return result["exit"]


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
