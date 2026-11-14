#!/usr/bin/env python3
"""claims_check.py — the claim↔test map, computed from files, never from an agent's report.

Keeps the tension: no claim without a test, no test without a claim, no test without a known-bad.

  claims_check.py --claims docs/specs/x-claims.md --tests tests --fixtures fixtures/known-bad \
                  [--map-out claims-map.json] [--no-fixtures] [--id-pattern 'C-[A-Z0-9]+-[0-9]+']
                  [--spec docs/x-spec.md]

Definitions
  claim id      a line in a claims file that DEFINES a claim: a markdown header or a bold line
                starting with the id (`#### C-PII-01 · …`, `**C-PII-01**`). Mentions elsewhere don't define.
  test file     a file under --tests matching the test globs (test_*.py, *.test.ts/js, *.spec.ts/js).
  test cites    any occurrence of a claim id in a test file (string, comment, `@claim C-PII-01`).
  known-bad     a file `<fixtures>/<id>.*` (the B_f record the test must turn RED on).
  source pin    an optional line in a claims file: `source: <path> sha256:<64 lower-case hex>` — the
                spec/page the claims were written against; drift = the file changed under the claims.
  pin candidate a line that starts like a pin (START below) AND shows a pin sign: a `>` in front of the
                word, or `sha256` (any letter case) on that line or on the next one. A candidate is
                either a well-formed pin or a malformed pin (a finding, never a silent drop).
  byte-order mark  the one U+FEFF that opens a claims file reads as absent; any other U+FEFF stays.

Findings (any non-empty → exit 1)
  orphan_claims     defined, cited by no test
  orphan_tests      test files that cite no claim id
  unknown_ids       ids cited in tests or fixtures that no claims file defines
  missing_known_bad claims with no known-bad fixture (skipped with --no-fixtures, and SAID so)
  duplicate_ids     an id defined more than once
  malformed_ids     near-miss ids in tests (C-CONN-XX, c-pii-01) that the strict pattern would silently skip
  source_drift      a pinned source file missing or hashed differently
  malformed_pins    pin candidates that are not well-formed pins: [{claims_file, line, text}], in
                    --claims order then line order, no cap and no cut of a long line
Exit 2 = bad inputs. Prints one JSON object. --map-out writes the GENERATED map (header + hash).

--spec <path>  (optional, at most once) adds the requirement-to-claim check; without it every output byte
stays as above.
  requirement id  `R-<AREA>-<2+ digits>` at the start of a live markdown header of the spec (a line inside a
                  code fence is inert); read here by a restatement of the spec checker's own rule, never by
                  calling it. An unreadable, binary or id-less spec exits 2 with no findings and no map.
  Covers block    a line of a claim's own section that starts exactly `Covers:` plus each following line up
                  to the first blank, fenced or header line. Every token of the block is read: strict ids
                  (`R-V-01`) and near misses (`R-V-1`, `r-v-01`, `R_V_01`, `REQ-V-01`, `R-V-01a`).
  edge (R, c)     R is a requirement of the spec and a strict token of a Covers block in a section of claim c.
  A claim section runs from its definition line to the next definition line or to a header of the same
  or a higher level (a bold definition: any header), within its own claims file.
Four more findings (any non-empty → exit 1)
  uncovered_requirements  requirements of the spec that no claim covers
  unknown_covers          {token: [claims]} Covers tokens that are no requirement of the spec
  claims_without_covers   {claim: "no_covers_line" | "no_spec_id"} claims with no edge, and why
  unpinned_spec           claims files with no well-formed pin that resolves to the spec file itself
The report gains `spec` {path, sha256, requirement_ids, covered_by}; each map claim gains `covers`.
"""
from __future__ import annotations

import argparse
import fnmatch
import hashlib
import json
import os
import re
import stat
import sys

TEST_GLOBS = ["test_*.py", "*_test.py", "*.test.ts", "*.test.tsx", "*.test.js", "*.test.mjs", "*.spec.ts", "*.spec.js"]
SKIP_DIRS = {"node_modules", ".git", "__pycache__", "dist", ".venv", "venv", "fixtures"}


def sha256_file(path: str) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def sha256_text(text: str) -> str:
    return hashlib.sha256(text.encode()).hexdigest()


# A line STARTS like a pin when this matches; it is a pin CANDIDATE when it also shows a pin sign
# (a `>` in front of the word, or HASH on the line or on the next line).
START_RE = re.compile(r"^\s*(?:>\s*)?(?:\*\*)?source(?:\*\*)?:", re.I)
GT_RE = re.compile(r"^\s*>")
HASH_RE = re.compile(r"sha256", re.I)
LOWER_HEX = re.compile(r"[0-9a-f]{64}")


PIN_RE = re.compile(r"^\s*(?:>\s*)?(?:\*\*)?source(?:\*\*)?:\s*(\S+)\s+sha256:([0-9a-f]{64})", re.I)


def strong_def_re(id_re: re.Pattern) -> re.Pattern:
    """The strong definition line: a header or a bold lead that starts with a claim id (group 1)."""
    return re.compile(r"^\s*(?:#{1,6}\s+|\*\*|-\s+\*\*|\|\s*\*\*)\s*(" + id_re.pattern + r")\b(.*)$")


def claim_definitions(path: str, id_re: re.Pattern):
    """({id: title}, duplicate ids, source pins, weak table-row ids, malformed pin lines [(line no, text)])."""
    defs: dict[str, str] = {}
    dups: list[str] = []
    pins: list[dict] = []
    malformed_pins: list[tuple[int, str]] = []
    # STRONG definition = a header or a bold lead (`#### C-PII-01 · …`, `**C-PII-01**`); duplicates flag.
    # WEAK definition = the plain first cell of a table row (`| T-VAULT-1 | asserts … |`, the style some
    # projects' design specs use). Weak counts only for an id no strong line defines (a review-log table that lists
    # C-MOCK-10 in its first cell refers to it, it doesn't redefine it); weak repeats never flag.
    strong_re = strong_def_re(id_re)
    # a weak cell may hold a numeric range: `| T-HARD-1..10 |` defines T-HARD-1 … T-HARD-10
    weak_re = re.compile(r"^\s*\|\s*`?(" + id_re.pattern + r")(?:\s*(?:\.\.|–|—)\s*(\d+))?`?\s*\|(.*)$")
    pin_re = PIN_RE
    weak: dict[str, str] = {}
    with open(path, encoding="utf-8", errors="replace") as f:
        lines = list(f)  # universal newlines: a line ends at \n, \r\n or a lone \r, nothing else
    if lines and lines[0].startswith("\ufeff"):
        lines[0] = lines[0][1:]  # the one leading byte-order mark reads as absent
    for idx, line in enumerate(lines):
        m = pin_re.match(line)
        if m and LOWER_HEX.fullmatch(m.group(2)):
            pins.append({"path": m.group(1), "sha256": m.group(2), "claims_file": path})
            continue
        if START_RE.match(line):
            nxt = lines[idx + 1] if idx + 1 < len(lines) else ""
            if GT_RE.match(line) or HASH_RE.search(line) or HASH_RE.search(nxt):
                malformed_pins.append((idx + 1, line.strip()))
                continue
        m = strong_re.match(line)
        if m:
            cid, title = m.group(1), m.group(2).strip(" ·*:|-").strip()
            if cid in defs:
                dups.append(cid)
            else:
                defs[cid] = title
            continue
        m = weak_re.match(line)
        if m:
            first, end, rest = m.group(1), m.group(2), m.group(3).split("|")[0].strip()
            head = re.match(r"^(.*?)(\d+)$", first)
            if end and head and int(end) > int(head.group(2)) and int(end) - int(head.group(2)) <= 200:
                for n in range(int(head.group(2)), int(end) + 1):
                    weak.setdefault(f"{head.group(1)}{n}", rest)
            else:
                weak.setdefault(first, rest)
    return defs, dups, pins, weak, malformed_pins


def test_files(roots: list[str], globs: list[str]) -> list[str]:
    out = []
    for root in roots:
        if os.path.isfile(root):
            out.append(root)
            continue
        for d, dirs, files in os.walk(root):
            dirs[:] = [x for x in dirs if x not in SKIP_DIRS]
            for fn in files:
                if any(fnmatch.fnmatch(fn, g) for g in globs):
                    out.append(os.path.join(d, fn))
    return sorted(set(out))


LOOSE_ID = re.compile(r"\bC-[A-Za-z0-9]+-[A-Za-z0-9]+\b")


def cited_ids(path: str, id_re: re.Pattern) -> tuple[list[str], list[str]]:
    """(well-formed ids, malformed near-misses such as C-CONN-XX or c-pii-01 that the strict pattern skips)."""
    with open(path, encoding="utf-8", errors="replace") as f:
        text = f.read()
    strict = set(id_re.findall(text))
    loose = set(LOOSE_ID.findall(text))
    malformed = sorted(x for x in loose if x not in strict and not id_re.fullmatch(x))
    return sorted(strict), malformed


def known_bad(fixtures_dir: str | None, id_re: re.Pattern) -> dict[str, str]:
    if not fixtures_dir or not os.path.isdir(fixtures_dir):
        return {}
    out: dict[str, str] = {}
    for fn in sorted(os.listdir(fixtures_dir)):
        m = id_re.match(fn)
        if m and (len(fn) == len(m.group(0)) or fn[len(m.group(0))] in "._-"):
            out.setdefault(m.group(0), os.path.join(fixtures_dir, fn))
    return out


# ---- --spec: the spec's requirement ids, and the requirement-to-claim edges ------------------------------------
BINARY_PROBE = 8192
HEADER_RX = re.compile(r"^(#{1,6})\s+(.*\S)\s*$")
STRICT_R = re.compile(r"^R-[A-Z0-9]+-[0-9]{2,}(?![A-Za-z0-9_-])")
STRICT_TOKEN = re.compile(r"R-[A-Z0-9]+-[0-9]{2,}")
NEAR_TOKEN = re.compile(r"(?<![A-Za-z0-9_-])(?:[Rr][Ee][Qq]|[Rr])[-_][A-Za-z0-9_]+[-_][0-9][A-Za-z0-9_-]*")
HEADER_LEVEL_RX = re.compile(r"^\s*(#{1,6})\s+")
COVERS_PREFIX = "Covers:"
NO_LINE = "no_covers_line"
NO_ID = "no_spec_id"


class SpecRefusal(Exception):
    """A spec that cannot be used: the text is the error the run prints."""


def fence_flags(lines: list[str]) -> list[bool]:
    """True for a line inside a code fence and for a fence line itself (``` or ~~~ after any blanks)."""
    out = []
    fenced = False
    for line in lines:
        probe = line.lstrip()
        if probe.startswith("```") or probe.startswith("~~~"):
            fenced = not fenced
            out.append(True)
            continue
        out.append(fenced)
    return out


def read_spec(path: str) -> tuple[bytes, list[str]]:
    """(bytes, requirement ids in order of first appearance) or SpecRefusal."""
    try:
        info = os.stat(path)
    except (FileNotFoundError, NotADirectoryError, ValueError):
        raise SpecRefusal("spec_missing: " + path)
    except OSError as exc:
        raise SpecRefusal("spec_unreadable: " + path + " (" + type(exc).__name__ + ")")
    if not stat.S_ISREG(info.st_mode):
        raise SpecRefusal("spec_missing: " + path + " (not a regular file)")
    try:
        with open(path, "rb") as f:
            data = f.read()
    except OSError as exc:
        raise SpecRefusal("spec_unreadable: " + path + " (" + type(exc).__name__ + ")")
    if b"\0" in data[:BINARY_PROBE]:
        raise SpecRefusal("spec_binary: " + path)
    lines = data.decode("utf-8", errors="replace").split("\n")
    lines = [ln[:-1] if ln.endswith("\r") else ln for ln in lines]
    ids: list[str] = []
    for line, inert in zip(lines, fence_flags(lines)):
        if inert:
            continue
        m = HEADER_RX.match(line)
        if not m:
            continue
        r = STRICT_R.match(m.group(2).lstrip("*_`"))
        if r and r.group(0) not in ids:
            ids.append(r.group(0))
    if not ids:
        raise SpecRefusal("zero_requirements: no requirement id is defined by a header in " + path)
    return data, ids


def claim_sections(path: str, id_re: re.Pattern) -> list[tuple[str, bool, list[str]]]:
    """[(claim id, section holds a Covers line, tokens of its Covers blocks)] for each strong definition line."""
    strong_re = strong_def_re(id_re)
    with open(path, encoding="utf-8", errors="replace") as f:
        raw = list(f)
    lines = [ln[:-1] if ln.endswith("\n") else ln for ln in raw]
    if lines and lines[0].startswith("\ufeff"):
        lines[0] = lines[0][1:]
    inert = fence_flags(lines)
    n = len(lines)
    defs: list[tuple[int, str, int]] = []  # (index, claim id, level)
    for idx, line in enumerate(lines):
        m = PIN_RE.match(line)
        if m and LOWER_HEX.fullmatch(m.group(2)):
            continue
        if START_RE.match(line):
            nxt = lines[idx + 1] if idx + 1 < n else ""
            if GT_RE.match(line) or HASH_RE.search(line) or HASH_RE.search(nxt):
                continue
        m = strong_re.match(line)
        if m:
            h = HEADER_LEVEL_RX.match(line)
            defs.append((idx, m.group(1), len(h.group(1)) if h else 7))
    is_def = {d[0] for d in defs}
    header_level = [0] * n  # 0 = no live header line
    for idx, line in enumerate(lines):
        if not inert[idx]:
            m = HEADER_RX.match(line)
            if m:
                header_level[idx] = len(m.group(1))
    out = []
    for idx, cid, level in defs:
        end = idx + 1
        while end < n and end not in is_def and not (header_level[end] and header_level[end] <= level):
            end += 1
        has_line = False
        tokens: list[str] = []
        i = idx + 1
        while i < end:
            if not inert[i] and lines[i].startswith(COVERS_PREFIX):
                has_line = True
                j = i
                while j < end and not inert[j] and lines[j].strip() and not header_level[j]:
                    tokens += NEAR_TOKEN.findall(lines[j])
                    j += 1
                i = j
            else:
                i += 1
        out.append((cid, has_line, tokens))
    return out


def pins_spec(claims_file: str, pins: list[dict], spec_path: str) -> bool:
    """True when a well-formed pin of this claims file resolves to the very file the spec path opens."""
    for p in pins:
        if p["claims_file"] != claims_file:
            continue
        full = p["path"] if os.path.isabs(p["path"]) else os.path.join(os.path.dirname(claims_file), p["path"])
        try:
            if os.path.isfile(full) and os.path.samefile(full, spec_path):
                return True
        except OSError:
            continue
    return False


def spec_edges(claims: list[str], pins: list[dict], defs: dict[str, str], id_re: re.Pattern, spec_path: str,
               spec_ids: list[str], root: str) -> dict:
    """The four new findings, the edges and the spec block."""
    wanted = set(spec_ids)
    covers: dict[str, set[str]] = {c: set() for c in defs}
    has_line: dict[str, bool] = {c: False for c in defs}
    unknown: dict[str, set[str]] = {}
    for c in claims:
        for cid, line_seen, tokens in claim_sections(c, id_re):
            has_line[cid] = has_line[cid] or line_seen
            for t in tokens:
                if STRICT_TOKEN.fullmatch(t) and t in wanted:
                    covers[cid].add(t)
                else:
                    unknown.setdefault(t, set()).add(cid)
    covered_by = {r: sorted(c for c in defs if r in covers[c]) for r in spec_ids}
    return {
        "covers": {c: sorted(covers[c]) for c in defs},
        "covered_by": covered_by,
        "uncovered_requirements": sorted(r for r in spec_ids if not covered_by[r]),
        "unknown_covers": {t: sorted(v) for t, v in sorted(unknown.items())},
        "claims_without_covers": {c: (NO_ID if has_line[c] else NO_LINE) for c in sorted(defs) if not covers[c]},
        "unpinned_spec": [os.path.relpath(c, root) for c in claims if not pins_spec(c, pins, spec_path)],
    }


def run(claims: list[str], tests: list[str], fixtures: str | None, id_pattern: str, globs: list[str],
        no_fixtures: bool, root: str, spec: str | None = None) -> dict:
    id_re = re.compile(id_pattern)
    spec_data = spec_ids = None
    if spec is not None:
        for c in claims:
            if not os.path.isfile(c):
                return {"ok": False, "error": f"claims file missing: {c}", "exit": 2}
        try:
            spec_data, spec_ids = read_spec(spec)
        except SpecRefusal as refusal:
            return {"ok": False, "error": str(refusal), "exit": 2}
    defs: dict[str, str] = {}
    dups: list[str] = []
    pins: list[dict] = []
    weak_all: dict[str, str] = {}
    malformed_pins: list[dict] = []
    sources = []
    for c in claims:
        if not os.path.isfile(c):
            return {"ok": False, "error": f"claims file missing: {c}", "exit": 2}
        d, du, p, w, mp = claim_definitions(c, id_re)
        for k in d:
            if k in defs:
                dups.append(k)
        dups += du
        defs.update({k: v for k, v in d.items() if k not in defs})
        for k, v in w.items():
            weak_all.setdefault(k, v)
        pins += p
        malformed_pins += [{"claims_file": os.path.relpath(c, root), "line": n, "text": t} for n, t in mp]
        sources.append({"path": os.path.relpath(c, root), "sha256": sha256_file(c)})
    weak_used = sorted(k for k in weak_all if k not in defs)
    defs.update({k: weak_all[k] for k in weak_used})

    # a near-miss counts as malformed only inside a DEFINED area (C-CONN-XX when CONN exists);
    # C-TT-VAC in an undefined area is a test double, not a typo (seen in a sibling project's vacuity test)
    areas = {k.split("-")[1] for k in defs if k.count("-") >= 2}
    files = test_files(tests, globs)
    by_test: dict[str, list[str]] = {}
    malformed: dict[str, list[str]] = {}
    for f in files:
        rel = os.path.relpath(f, root)
        ids, bad = cited_ids(f, id_re)
        by_test[rel] = ids
        for b in bad:
            if b.split("-")[1].upper() in areas:
                malformed.setdefault(b, []).append(rel)
    by_claim: dict[str, list[str]] = {k: [] for k in defs}
    unknown: dict[str, list[str]] = {}
    for f, ids in by_test.items():
        for i in ids:
            if i in by_claim:
                by_claim[i].append(f)
            else:
                unknown.setdefault(i, []).append(f)

    kb = known_bad(fixtures, id_re)
    for i, p in kb.items():
        if i not in defs:
            unknown.setdefault(i, []).append(os.path.relpath(p, root))

    drift = []
    for p in pins:
        full = p["path"] if os.path.isabs(p["path"]) else os.path.join(os.path.dirname(p["claims_file"]), p["path"])
        if not os.path.isfile(full):
            drift.append({"path": p["path"], "problem": "missing"})
        elif sha256_file(full) != p["sha256"]:
            drift.append({"path": p["path"], "problem": "changed", "now": sha256_file(full)[:12], "pinned": p["sha256"][:12]})

    orphan_claims = sorted(k for k, v in by_claim.items() if not v)
    orphan_tests = sorted(f for f, ids in by_test.items() if not ids)
    missing_kb = [] if no_fixtures else sorted(k for k in defs if k not in kb)
    findings = {
        "orphan_claims": orphan_claims,
        "orphan_tests": orphan_tests,
        "unknown_ids": {k: sorted(set(v)) for k, v in sorted(unknown.items())},
        "missing_known_bad": missing_kb,
        "duplicate_ids": sorted(set(dups)),
        "malformed_ids": {k: sorted(set(v)) for k, v in sorted(malformed.items())},
        "source_drift": drift,
        "malformed_pins": malformed_pins,
    }
    edges = None
    if spec_ids is not None:
        edges = spec_edges(claims, pins, defs, id_re, spec, spec_ids, root)
        for k in ("uncovered_requirements", "unknown_covers", "claims_without_covers", "unpinned_spec"):
            findings[k] = edges[k]
    ok = not any(findings.values())
    report = {
        "ok": ok,
        "exit": 0 if ok else 1,
        "counts": {
            "claims": len(defs), "test_files": len(by_test),
            "claims_with_tests": sum(1 for v in by_claim.values() if v),
            "known_bad": sum(1 for k in defs if k in kb),
            "source_pins": len(pins),
            "table_row_definitions": len(weak_used),
        },
        "fixtures_checked": not no_fixtures,
        "findings": findings,
    }
    if edges is not None:
        report["spec"] = {
            "path": os.path.relpath(spec, root),
            "sha256": hashlib.sha256(spec_data).hexdigest(),
            "requirement_ids": spec_ids,
            "covered_by": edges["covered_by"],
        }
    body = {
        "header": "GENERATED by claims_check.py — do not edit; a wrong map gets a generator fix",
        "id_pattern": id_pattern,
        "sources": sources,
        "claims": {k: {"title": defs[k], "tests": sorted(set(by_claim[k])), "known_bad": (os.path.relpath(kb[k], root) if k in kb else None)} for k in sorted(defs)},
        "tests": {f: ids for f, ids in sorted(by_test.items())},
        "report": report,
    }
    if edges is not None:
        for k in body["claims"]:
            body["claims"][k]["covers"] = edges["covers"][k]
        body["spec"] = report["spec"]
    body["hash"] = sha256_text(json.dumps({k: v for k, v in body.items() if k != "hash"}, sort_keys=True))
    report["map_hash"] = body["hash"]
    return {"report": report, "map": body}


def main(argv=None) -> int:
    a = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    a.add_argument("--claims", action="append", required=True, help="claims registry file; repeatable")
    a.add_argument("--tests", action="append", required=True, help="test dir or file; repeatable")
    a.add_argument("--fixtures", help="known-bad fixtures dir (<id>.*)")
    a.add_argument("--no-fixtures", action="store_true", help="skip the known-bad rule (reported as fixtures_checked=false)")
    a.add_argument("--id-pattern", default=r"C-[A-Z0-9]+-[0-9]+")
    a.add_argument("--test-glob", action="append", help="override test file globs; repeatable")
    a.add_argument("--map-out", help="write the GENERATED claims map here")
    a.add_argument("--root", default=".", help="paths in the map are relative to this")
    a.add_argument("--spec", action="append", help="spec file: check every requirement id against the claims' Covers blocks; at most once")
    n = a.parse_args(argv)
    if n.spec is not None and len(n.spec) > 1:
        a.error("--spec given more than once")
    res = run(n.claims, n.tests, n.fixtures, n.id_pattern, n.test_glob or TEST_GLOBS, n.no_fixtures, os.path.abspath(n.root),
              n.spec[0] if n.spec else None)
    if "error" in res:
        print(json.dumps(res))
        return 2
    if n.map_out:
        with open(n.map_out, "w") as f:
            json.dump(res["map"], f, indent=2, sort_keys=True)
            f.write("\n")
    print(json.dumps(res["report"], indent=2))
    return res["report"]["exit"]


if __name__ == "__main__":
    sys.exit(main())
