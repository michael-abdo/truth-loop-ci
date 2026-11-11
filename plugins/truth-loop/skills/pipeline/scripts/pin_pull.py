#!/usr/bin/env python3
"""pin_pull.py: the pin writer for dashboard_match.py (truth-loop pipeline, build step 6).

    python3 -I pin_pull.py --spec <spec.md> --pull <record.json> [--check]

Hashes the pull record's bytes and writes one line, `> pull: <path from the spec's folder> sha256:<hex>`,
into the spec: it replaces the one existing pin line in place, or inserts the line after the first
header when none exists. It refuses (exit 1, no write) when two or more pin lines exist, when the record
fails the format check, when the path from the spec's folder cannot sit in a pin line the checker
accepts (for example whitespace in it), or when the spec would change in any byte besides that one line. `--check` runs
the same computation and writes nothing.

Contract (claims C-DASH-09, 10):
  stdout  exactly one JSON object and one newline once the command line parsed; stderr free text only
  exit 0  the spec ends up (or already stays) pinned to the record's current bytes
  exit 1  a refusal, or under --check a spec not pinned to the current bytes (reason names which)
  exit 2  nothing could be done (spec or record missing or unreadable, spec binary, internal error)

There is no hash flag: the writer computes the hash, so a caller cannot seal a wrong one. Standard
library only; the format check duplicates the checker's stage V on purpose, since a script run with -I
imports no sibling. Freshness belongs to the checker: a stale record still gets pinned.
"""
import hashlib
import json
import math
import os
import re
import stat
import sys

USAGE = "usage: pin_pull.py --spec SPEC.md --pull RECORD.json [--check]"

BINARY_PROBE = 8192
SCHEMA = "truth-dashboard-pull/1"

HEADER_RX = re.compile(r"^(#{1,6})\s+(.*\S)\s*$")
PIN_CANDIDATE_RX = re.compile(r"^\s*>\s*pull\s*:")
KEY_RX = re.compile(r"[a-z][a-z0-9_]*")
# the checker's well-formed pin (its PIN_RX); the writer never writes a line this rejects
PIN_RX = re.compile(r"\s*>\s*pull:\s*(\S+)\s+sha256:([0-9a-f]{64})\s*")


class UsageError(Exception):
    """The command line the parser refuses (exit 2, usage text, no JSON)."""


class Fail(Exception):
    """Nothing could be done: exit 2 with a named token."""

    def __init__(self, token, detail):
        Exception.__init__(self, token)
        self.token = token
        self.detail = detail


class Refuse(Exception):
    """A refusal: exit 1, nothing written."""

    def __init__(self, reason):
        Exception.__init__(self, reason)
        self.reason = reason


def parse_args(argv):
    spec = None
    pull = None
    check = False
    i = 0
    while i < len(argv):
        arg = argv[i]
        if arg in ("-h", "--help"):
            raise UsageError("help requested; a help run writes nothing")
        if arg == "--check":
            if check:
                raise UsageError("--check given more than once")
            check = True
            i += 1
            continue
        name, value = arg, None
        if arg.startswith("--") and "=" in arg:
            name, value = arg.split("=", 1)
        if name not in ("--spec", "--pull"):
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
        else:
            if pull is not None:
                raise UsageError("--pull given more than once")
            pull = value
        i += 1
    if spec is None or pull is None:
        raise UsageError("--spec and --pull are both required")
    return spec, pull, check


def read_input(path, kind, probe_binary):
    """Raw bytes of a regular file; Fail(<kind>_missing|unreadable|binary) otherwise."""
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
    if probe_binary and b"\0" in data[:BINARY_PROBE]:
        raise Fail(kind + "_binary", path)
    return data


# ---- the record's format (stage V of the checker) -----------------------------------------------------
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
    if isinstance(v, bool) or not isinstance(v, (int, float)):
        return None
    try:
        x = float(v)
    except OverflowError:
        return None
    return x if math.isfinite(x) else None


def record_findings(data):
    """[(code, detail)] for every way the record breaks the format; [] when it holds."""
    try:
        text = data.decode("utf-8")
    except UnicodeDecodeError:
        return [("PULL_INVALID", "not_utf8")]
    try:
        obj = json.loads(text, object_pairs_hook=pairs_hook)
    except (ValueError, RecursionError):
        return [("PULL_INVALID", "not_json")]
    if not isinstance(obj, dict):
        return [("PULL_INVALID", "not_object")]
    found = []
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
    values = obj.get("values")
    if not isinstance(values, dict):
        found.append(("PULL_INVALID", "values"))
    else:
        for key in getattr(values, "dups", ()):
            found.append(("PULL_INVALID", "duplicate_key:" + key))
        for key, val in values.items():
            if not KEY_RX.fullmatch(key):
                found.append(("PULL_INVALID", "key_malformed:" + key))
            if as_number(val) is None:
                found.append(("VALUE_NOT_NUMBER", key))
    return sorted(found, key=lambda f: (f[0], str(f[1])))


# ---- the spec's lines ---------------------------------------------------------------------------------
def split_raw(data):
    """[(start, content_end, line_end)] by byte offset; a trailing CR belongs to the terminator."""
    spans = []
    pos = 0
    total = len(data)
    while True:
        nl = data.find(b"\n", pos)
        if nl < 0:
            end = total
            line_end = total
        else:
            end = nl
            line_end = nl + 1
        content_end = end
        if nl >= 0 and content_end > pos and data[content_end - 1:content_end] == b"\r":
            content_end -= 1
        spans.append((pos, content_end, line_end))
        if nl < 0:
            return spans
        pos = line_end


def scan(data, spans):
    """(inert flags, first non-inert header index or None, [indexes of pin candidates])."""
    inert = []
    first_header = None
    pins = []
    fenced = False
    comment = False
    for idx, (start, content_end, _line_end) in enumerate(spans):
        line = data[start:content_end].decode("utf-8", errors="replace")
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
        cstart = line.rfind("<!--")
        comment = cstart >= 0 and "-->" not in line[cstart + 4:]
        if comment:
            inert.append(True)
            continue
        inert.append(False)
        if first_header is None and HEADER_RX.match(line):
            first_header = idx
        if PIN_CANDIDATE_RX.match(line):
            pins.append(idx)
    return inert, first_header, pins


def relative_path(spec_path, pull_path):
    base = os.path.dirname(spec_path) or "."
    return os.path.relpath(pull_path, base).replace(os.sep, "/")


def pinnable(path, digest):
    """True when the pin line for this path reads back as the pin of that path under the writer's own
    rules: one line, not inert once scan() has read it (so an open `<!--` in the path fails), and a full
    PIN_RX match whose group 1 is the path itself (so whitespace anywhere, even at either end where the
    line's own padding would absorb it, fails)."""
    if any(ch.isspace() for ch in path):
        return False
    line = ("> pull: %s sha256:%s" % (path, digest)).encode("utf-8")
    spans = split_raw(line)
    inert, _header, pins = scan(line, spans)
    match = PIN_RX.fullmatch(line.decode("utf-8"))
    return len(spans) == 1 and inert == [False] and pins == [0] and match is not None and match.group(1) == path


# ---- the writer ---------------------------------------------------------------------------------------
def plan(old, spans, first_header, pins, pin):
    """(action, new bytes or None, reason when the answer under --check differs from the write)."""
    pin_bytes = pin.encode("utf-8")
    if pins:
        start, content_end, _ = spans[pins[0]]
        if old[start:content_end] == pin_bytes:
            return "unchanged", None
        new = old[:start] + pin_bytes + old[content_end:]
        if new != old[:start] + pin_bytes + old[content_end:]:
            raise Refuse("other_bytes_would_change")
        return "replaced", new
    start, content_end, line_end = spans[first_header]
    terminator = old[content_end:line_end]
    if terminator == b"":
        new = old + b"\n" + pin_bytes + b"\n"
        if new[:len(old)] != old:
            raise Refuse("other_bytes_would_change")
        return "inserted", new
    added = pin_bytes + terminator
    new = old[:line_end] + added + old[line_end:]
    if new != old[:line_end] + added + old[line_end:] or len(new) != len(old) + len(added):
        raise Refuse("other_bytes_would_change")
    return "inserted", new


def run(spec_path, pull_path, check):
    old = read_input(spec_path, "spec", True)
    record = read_input(pull_path, "pull", False)
    digest = hashlib.sha256(record).hexdigest()
    rel = relative_path(spec_path, pull_path)
    pin = "> pull: %s sha256:%s" % (rel, digest)

    spans = split_raw(old)
    _inert, first_header, pins = scan(old, spans)
    result = {"ok": True, "exit": 0, "spec": spec_path, "pull": pull_path, "sha256": digest, "action": "none"}

    def refusal(reason):
        out = dict(result)
        out.update({"ok": False, "exit": 1, "action": "none", "reason": reason})
        return out

    if len(pins) > 1:
        return refusal("pin_duplicate")
    found = record_findings(record)
    if found:
        return refusal("record_invalid: " + "; ".join("%s %s" % f for f in found))
    if first_header is None:
        return refusal("no_header")
    if not pinnable(rel, digest):
        return refusal("path_not_pinnable")
    try:
        action, new = plan(old, spans, first_header, pins, pin)
    except Refuse as exc:
        return refusal(exc.reason)
    if action == "unchanged":
        result["action"] = "unchanged"
        return result
    if b"\0" in new[:BINARY_PROBE]:
        raise Fail("spec_binary", spec_path + " (the bytes the writer would write)")
    if check:
        return refusal("pin_drift" if pins else "not_pinned")
    try:
        with open(spec_path, "wb") as handle:
            handle.write(new)
    except OSError as exc:
        raise Fail("spec_unreadable", spec_path + " (write: " + type(exc).__name__ + ")")
    result["action"] = action
    return result


def main(argv):
    try:
        spec_path, pull_path, check = parse_args(argv)
    except UsageError as exc:
        sys.stderr.write(USAGE + "\n")
        sys.stderr.write("pin_pull.py: " + str(exc) + "\n")
        return 2
    try:
        result = run(spec_path, pull_path, check)
    except Fail as exc:
        result = {"ok": False, "exit": 2, "error": exc.token + ": " + exc.detail}
    except Exception as exc:
        result = {"ok": False, "exit": 2, "error": "internal_error: " + type(exc).__name__}
    if result["exit"] != 0:
        sys.stderr.write("pin_pull.py: exit %d\n" % result["exit"])
    sys.stdout.write(json.dumps(result) + "\n")
    sys.stdout.flush()
    return result["exit"]


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
