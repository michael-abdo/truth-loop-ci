#!/usr/bin/env python3
"""spec_check.py: the Spec-box gate (truth-loop pipeline, build step 2).

    python3 -I spec_check.py --spec <markdown spec file> [--design <design doc> ...]

Reads one markdown spec and zero or more design documents, and checks the spec against its own
rules: requirement ids `R-<AREA>-NN` defined by headers (once each), a Non-goals section with a real
entry, an Open-questions section whose questions carry a real default, at least one cited element
`E-<AREA>-NN` per requirement, every cited element defined by a design document, every design element
cited by a requirement, and exactly one real `Pass/fail:` line per requirement.

Contract (claims C-SPEC-01..16, docs/specs/spec-check-claims.md):
  stdout  exactly one JSON object; stderr free text only
  exit 0  every check ran clean on at least one requirement, with design documents given
  exit 1  findings (file, line, requirement, code, detail), sorted deterministically
  exit 2  nothing checked (missing, unreadable or binary input, zero requirements, bad command
          line, internal error); never a pass

Standard library only. The scope comes from the documents alone: no environment variable, config
file or extra flag can lower a finding. Nothing is written anywhere. Example ids are invented
(R-ACME-01, E-ACME-01).
"""
import hashlib
import json
import os
import re
import stat
import sys

USAGE = "usage: spec_check.py --spec SPEC.md [--design DESIGN.md [--design DESIGN.md ...]]"

BINARY_PROBE = 8192
EDGES = False  # set by parse_args when --edges is given

HEADER_RX = re.compile(r"^(#{1,6})\s+(.*\S)\s*$")
STRICT_R = re.compile(r"^R-[A-Z0-9]+-[0-9]{2,}(?![A-Za-z0-9_-])")
LOOSE_R = re.compile(r"^(?:r|req)[-_][A-Za-z0-9_]+[-_][0-9]+", re.I)
EMBED_R = re.compile(r"(?<![A-Za-z0-9_-])R-[A-Z0-9]+-[0-9]{2,}(?![A-Za-z0-9_-])")
STRICT_E = re.compile(r"^E-[A-Z0-9]+-[0-9]{2,}(?![A-Za-z0-9_-])")
LOOSE_E = re.compile(r"^(?:e|el|elem|element)[-_][A-Za-z0-9_]+[-_][0-9]+", re.I)
CITE_E = re.compile(r"(?<![A-Za-z0-9_-])E-[A-Z0-9]+-[0-9]{2,}(?![A-Za-z0-9_-])")
NON_GOALS_HEADER = re.compile(r"^non[- ]?goals\b", re.I)
OPEN_QUESTIONS_HEADER = re.compile(r"^open[- ]?questions\b", re.I)
LIST_ITEM = re.compile(r"^(\s*)(?:[-*+]|\d+[.)])\s+(\S.*)$")
NONE_RX = re.compile(r"^\W*(?:none|n/?a)\b", re.I)
PLACEHOLDER_RX = re.compile(r"^\W*(?:(?:tbd|tba|todo)\b|(?:\?+|…|\.{3})\W*$)", re.I)
DEFAULT_RX = re.compile(r"\bdefault\b\s*[:=—–-]\s*(.*\S)", re.I)
PASS_FAIL_RX = re.compile(
    r"^\s*(?:[-*+]\s+|\d+[.)]\s+)?[*_]*pass\s*/\s*fail[*_]*\s*:[*_]*\s*(.*)$", re.I)

NON_GOALS = "Non-goals"
OPEN_QUESTIONS = "Open questions"


class UsageError(Exception):
    """The command line the parser refuses (exit 2, usage text, no JSON)."""


class Fail(Exception):
    """Nothing could be checked: exit 2 with a named token."""

    def __init__(self, token, detail):
        Exception.__init__(self, token)
        self.token = token
        self.detail = detail


# ---- command line -------------------------------------------------------------------------------------
def parse_args(argv):
    global EDGES
    EDGES = False
    spec = None
    designs = []
    i = 0
    while i < len(argv):
        arg = argv[i]
        if arg in ("-h", "--help"):
            raise UsageError("help requested; a help run checks nothing")
        if arg == "--edges":  # optional: adds `elements` and `cites` to the report; absent, the bytes stay as they were
            if EDGES:
                raise UsageError("--edges given more than once")
            EDGES = True
            i += 1
            continue
        name, value = arg, None
        if arg.startswith("--") and "=" in arg:
            name, value = arg.split("=", 1)
        if name not in ("--spec", "--design"):
            raise UsageError("unrecognized argument: " + arg)
        if value is None:
            i += 1
            if i >= len(argv):
                raise UsageError("expected one value after " + name)
            value = argv[i]
        if value.startswith("-") and value != "":
            raise UsageError("expected a file path after " + name + ", got " + value)
        if name == "--spec":
            if spec is not None:
                raise UsageError("--spec given more than once")
            spec = value
        else:
            designs.append(value)
        i += 1
    if spec is None:
        raise UsageError("--spec is required")
    return spec, designs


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
        raise Fail(kind + "_missing", path + " (not a regular file)")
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
    """(inert flags per line, [(line_no, level, T)] for every non-inert header)."""
    inert = []
    headers = []
    fenced = False
    for n, line in enumerate(lines, 1):
        probe = line.lstrip()
        if probe.startswith("```") or probe.startswith("~~~"):
            fenced = not fenced
            inert.append(True)
            continue
        inert.append(fenced)
        if fenced:
            continue
        m = HEADER_RX.match(line)
        if m:
            headers.append((n, len(m.group(1)), m.group(2).lstrip("*_`")))
    return inert, headers


# ---- spec structure -----------------------------------------------------------------------------------
def classify_spec_header(text):
    """(kind, extra): req/malformed/section/plain."""
    m = STRICT_R.match(text)
    if m:
        return "req", m.group(0)
    if LOOSE_R.match(text):
        return "malformed", text.split()[0]
    if NON_GOALS_HEADER.match(text):
        return "section", NON_GOALS
    if OPEN_QUESTIONS_HEADER.match(text):
        return "section", OPEN_QUESTIONS
    m = EMBED_R.search(text)
    if m:
        return "malformed", m.group(0)
    return "plain", None


def span_end(entries, index, total_lines):
    """First line after the block or body of entries[index]: the next header of level <= its own, or any
    requirement, malformed-requirement or section header; else the end of the file."""
    line, level, kind = entries[index][0], entries[index][1], entries[index][2]
    for j in range(index + 1, len(entries)):
        other = entries[j]
        if other[1] <= level or other[2] in ("req", "malformed", "section"):
            return other[0]
    return total_lines + 1


def indent_of(prefix):
    return sum(4 if ch == "\t" else 1 for ch in prefix)


def list_items(lines, inert, start, end):
    items = []
    for n in range(start, end):
        if inert[n - 1]:
            continue
        m = LIST_ITEM.match(lines[n - 1])
        if m:
            items.append((n, indent_of(m.group(1)), m.group(2).strip()))
    return items


def top_level_items(lines, inert, start, end):
    """[(line_no, text, continuation_line_numbers)] for the top-level list items of a section body."""
    items = list_items(lines, inert, start, end)
    if not items:
        return []
    top = items[0][1]
    tops = [it for it in items if it[1] <= top]
    out = []
    for k, (n, _, text) in enumerate(tops):
        stop = tops[k + 1][0] if k + 1 < len(tops) else end
        cont = [m for m in range(n + 1, stop) if not inert[m - 1]]
        out.append((n, text, cont))
    return out


def question_default(lines, n, cont):
    """The first same-line `default: ...` capture over the question's text block, or None."""
    for m in [n] + cont:
        found = DEFAULT_RX.search(lines[m - 1])
        if found:
            return found.group(1)
    return None


class Finder:
    """Collects findings; sorting happens once at the end."""

    def __init__(self):
        self.rows = []

    def add(self, rank, path, line, requirement, code, detail):
        entry = {"file": path, "line": line, "requirement": requirement, "code": code, "detail": detail}
        self.rows.append(((rank, line or 0, code, detail), entry))

    def sorted(self):
        return [entry for _, entry in sorted(self.rows, key=lambda row: row[0])]


def check_spec(spec_path, lines, inert, headers, finder):
    """Run every spec-side check. Returns (requirement_ids, definitions, blocks, non_goals, questions)."""
    entries = []
    for n, level, text in headers:
        kind, extra = classify_spec_header(text)
        entries.append((n, level, kind, extra, text))
    total = len(lines)

    ids = []
    definitions = 0
    seen = set()
    blocks = []
    sections = {NON_GOALS: [], OPEN_QUESTIONS: []}
    for idx, (n, level, kind, extra, text) in enumerate(entries):
        if kind == "malformed":
            finder.add(0, spec_path, n, None, "malformed_id", extra)
        elif kind == "req":
            definitions += 1
            if extra in seen:
                finder.add(0, spec_path, n, extra, "duplicate_id", "")
            else:
                seen.add(extra)
                ids.append(extra)
            blocks.append((extra, n, span_end(entries, idx, total)))
        elif kind == "section":
            sections[extra].append((n, span_end(entries, idx, total)))

    # sections: Non-goals and Open questions
    non_goals = 0
    for name, found in sections.items():
        for later in found[1:]:
            finder.add(0, spec_path, later[0], None, "duplicate_section", name)
    if not sections[NON_GOALS]:
        finder.add(0, spec_path, None, None, "missing_non_goals", "")
    else:
        for head, end in sections[NON_GOALS]:
            for _, text, _ in top_level_items(lines, inert, head + 1, end):
                if not NONE_RX.match(text) and not PLACEHOLDER_RX.match(text):
                    non_goals += 1
        if non_goals == 0:
            finder.add(0, spec_path, sections[NON_GOALS][0][0], None, "empty_non_goals", "")

    questions = 0
    if not sections[OPEN_QUESTIONS]:
        finder.add(0, spec_path, None, None, "missing_open_questions", "")
    else:
        marker = False
        for head, end in sections[OPEN_QUESTIONS]:
            for n in range(head + 1, end):
                if not inert[n - 1] and lines[n - 1].strip() and NONE_RX.match(lines[n - 1]):
                    marker = True
            for n, text, cont in top_level_items(lines, inert, head + 1, end):
                if NONE_RX.match(text):
                    continue
                questions += 1
                default = question_default(lines, n, cont)
                if default is None or PLACEHOLDER_RX.match(default):
                    finder.add(0, spec_path, n, None, "question_without_default", text)
        if questions == 0 and not marker:
            finder.add(0, spec_path, sections[OPEN_QUESTIONS][0][0], None, "empty_open_questions", "")

    return ids, definitions, blocks, non_goals, questions


def check_blocks(spec_path, lines, inert, blocks, finder):
    """Per requirement block: citations and pass/fail lines. Returns [(req_id, {element: first_line})]."""
    cited_by_block = []
    for req_id, start, end in blocks:
        first_line = {}
        for n in range(start, end):
            if inert[n - 1]:
                continue
            for m in CITE_E.finditer(lines[n - 1]):
                first_line.setdefault(m.group(0), n)
        cited_by_block.append((req_id, first_line))
        if not first_line:
            finder.add(0, spec_path, start, req_id, "no_element_cited", "")

        marks = []
        for n in range(start + 1, end):
            if inert[n - 1]:
                continue
            m = PASS_FAIL_RX.match(lines[n - 1])
            if m:
                marks.append((n, m.group(1).strip()))
        if not marks:
            finder.add(0, spec_path, start, req_id, "no_pass_fail", "")
        else:
            for n, content in marks:
                if content == "" or PLACEHOLDER_RX.match(content):
                    finder.add(0, spec_path, n, req_id, "placeholder_pass_fail", "")
            for n, _ in marks[1:]:
                finder.add(0, spec_path, n, req_id, "multiple_pass_fail", "")
    return cited_by_block


def check_design(rank, path, data, finder, defined):
    """Element definitions of one design document; malformed element ids become findings."""
    lines = split_lines(data)
    _, headers = scan(lines)
    for n, _, text in headers:
        if STRICT_E.match(text):
            defined.setdefault(STRICT_E.match(text).group(0), (rank, n))
        elif LOOSE_E.match(text):
            finder.add(rank, path, n, None, "malformed_id", text.split()[0])


# ---- the run ------------------------------------------------------------------------------------------
def digest(data):
    return hashlib.sha256(data).hexdigest()


def run(spec_path, design_paths):
    spec_data = read_input(spec_path, "spec")

    lines = split_lines(spec_data)
    inert, headers = scan(lines)
    finder = Finder()
    ids, definitions, blocks, non_goals, questions = check_spec(spec_path, lines, inert, headers, finder)
    if not ids:
        raise Fail("zero_requirements", "no requirement id is defined by a header in " + spec_path)
    design_data = [read_input(p, "design") for p in design_paths]

    cited_by_block = check_blocks(spec_path, lines, inert, blocks, finder)
    cited_all = set()
    for _, first_line in cited_by_block:
        cited_all.update(first_line)

    defined = {}
    if not design_paths:
        finder.add(0, spec_path, None, None, "no_design_docs", "")
    else:
        for i, (path, data) in enumerate(zip(design_paths, design_data)):
            check_design(1 + i, path, data, finder, defined)
        for req_id, first_line in cited_by_block:
            for element, n in first_line.items():
                if element not in defined:
                    finder.add(0, spec_path, n, req_id, "unknown_element", element)
        for element, (rank, n) in defined.items():
            if element not in cited_all:
                finder.add(rank, design_paths[rank - 1], n, None, "uncited_element", element)

    findings = finder.sorted()
    code = 1 if findings else 0
    result = {
        "ok": code == 0,
        "exit": code,
        "spec": {"path": spec_path, "sha256": digest(spec_data)},
        "design": [{"path": p, "sha256": digest(d)} for p, d in zip(design_paths, design_data)],
        "requirement_ids": ids,
        "counts": {
            "requirements": len(ids),
            "definitions": definitions,
            "non_goals": non_goals,
            "open_questions": questions,
            "elements_defined": len(defined),
            "elements_cited": len(cited_all),
            "findings": len(findings),
        },
        "findings": findings,
    }
    if EDGES:
        result["elements"] = {e: design_paths[rank - 1] for e, (rank, n) in defined.items()}
        result["cites"] = {r: list(fl) for r, fl in cited_by_block}
    return result


def exit2(error):
    return {"ok": False, "exit": 2, "error": error}


def main(argv):
    try:
        spec_path, design_paths = parse_args(argv)
    except UsageError as exc:
        sys.stderr.write(USAGE + "\n")
        sys.stderr.write("spec_check.py: " + str(exc) + "\n")
        return 2
    try:
        result = run(spec_path, design_paths)
    except Fail as exc:
        result = exit2(exc.token + ": " + exc.detail)
    except Exception as exc:
        result = exit2("internal_error: " + type(exc).__name__)
    if result["exit"] != 0:
        sys.stderr.write("spec_check.py: exit %d\n" % result["exit"])
    sys.stdout.write(json.dumps(result) + "\n")
    sys.stdout.flush()
    return result["exit"]


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
