#!/usr/bin/env python3
"""claims_check.py — the claim↔test map, computed from files, never from an agent's report.

Keeps the tension: no claim without a test, no test without a claim, no test without a known-bad.

  claims_check.py --claims docs/specs/x-claims.md --tests tests --fixtures fixtures/known-bad \
                  [--map-out claims-map.json] [--no-fixtures] [--id-pattern 'C-[A-Z0-9]+-[0-9]+']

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
"""
from __future__ import annotations

import argparse
import fnmatch
import hashlib
import json
import os
import re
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
    strong_re = re.compile(r"^\s*(?:#{1,6}\s+|\*\*|-\s+\*\*|\|\s*\*\*)\s*(" + id_re.pattern + r")\b(.*)$")
    # a weak cell may hold a numeric range: `| T-HARD-1..10 |` defines T-HARD-1 … T-HARD-10
    weak_re = re.compile(r"^\s*\|\s*`?(" + id_re.pattern + r")(?:\s*(?:\.\.|–|—)\s*(\d+))?`?\s*\|(.*)$")
    pin_re = re.compile(r"^\s*(?:>\s*)?(?:\*\*)?source(?:\*\*)?:\s*(\S+)\s+sha256:([0-9a-f]{64})", re.I)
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


def run(claims: list[str], tests: list[str], fixtures: str | None, id_pattern: str, globs: list[str],
        no_fixtures: bool, root: str) -> dict:
    id_re = re.compile(id_pattern)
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
    body = {
        "header": "GENERATED by claims_check.py — do not edit; a wrong map gets a generator fix",
        "id_pattern": id_pattern,
        "sources": sources,
        "claims": {k: {"title": defs[k], "tests": sorted(set(by_claim[k])), "known_bad": (os.path.relpath(kb[k], root) if k in kb else None)} for k in sorted(defs)},
        "tests": {f: ids for f, ids in sorted(by_test.items())},
        "report": report,
    }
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
    n = a.parse_args(argv)
    res = run(n.claims, n.tests, n.fixtures, n.id_pattern, n.test_glob or TEST_GLOBS, n.no_fixtures, os.path.abspath(n.root))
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
