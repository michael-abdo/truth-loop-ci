#!/usr/bin/env python3
"""agnostic_check.py — the plugin names no project (claims C-AGN-01..03, docs/specs/agnostic-claims.md).

  agnostic_check.py --root <plugin dir> --deny <deny list kept OUTSIDE the root>

Deny list: one entry per line; blank lines and `#` comments skipped; entries match case-insensitively,
bounded by non-alphanumerics on either side (`REDACTED` hits `REDACTED`, `REDACTED/`, `(REDACTED)`, never `tpos`).
The list names the words the plugin may not hold, so it lives outside the plugin; a list under --root = exit 2.

Exit 0  no hit; prints files_scanned and entries.
Exit 1  hits: [{file, line, entry, text}]
Exit 2  nothing checked: deny file missing or empty, deny file inside root, root missing, zero text files.
Prints one JSON object.
"""
from __future__ import annotations

import argparse
import json
import os
import re
import sys

SKIP_DIRS = {".git", "__pycache__", "node_modules"}


def read_deny(path: str) -> list[str]:
    out: list[str] = []
    with open(path, encoding="utf-8", errors="replace") as f:
        for raw in f:
            s = raw.strip()
            if s and not s.startswith("#"):
                out.append(s)
    return out


def pattern(entries: list[str]) -> re.Pattern:
    parts = []
    for e in entries:
        p = re.escape(e)
        if e[0].isalnum():
            p = r"(?<![A-Za-z0-9])" + p
        if e[-1].isalnum():
            p = p + r"(?![A-Za-z0-9])"
        parts.append(p)
    return re.compile("|".join(parts), re.IGNORECASE)


def is_binary(path: str) -> bool:
    with open(path, "rb") as f:
        return b"\0" in f.read(8192)


def text_files(root: str) -> list[str]:
    out = []
    for d, dirs, files in os.walk(root):
        dirs[:] = sorted(x for x in dirs if x not in SKIP_DIRS)
        for fn in sorted(files):
            p = os.path.join(d, fn)
            if os.path.islink(p) or not os.path.isfile(p):
                continue
            try:
                if is_binary(p):
                    continue
            except OSError:
                continue
            out.append(p)
    return out


def run(root: str, deny: str) -> dict:
    root_r = os.path.realpath(root)
    deny_r = os.path.realpath(deny)
    if not os.path.isdir(root_r):
        return {"ok": False, "exit": 2, "error": f"root missing: {root}"}
    if not os.path.isfile(deny_r):
        return {"ok": False, "exit": 2, "error": f"deny file missing: {deny}"}
    if deny_r == root_r or deny_r.startswith(root_r + os.sep):
        return {"ok": False, "exit": 2, "error": "deny file sits inside root; keep it outside the scanned tree"}
    entries = read_deny(deny_r)
    if not entries:
        return {"ok": False, "exit": 2, "error": "deny file holds zero entries; nothing checked"}
    files = text_files(root_r)
    if not files:
        return {"ok": False, "exit": 2, "error": "zero text files under root; nothing checked"}
    rx = pattern(entries)
    lowered = {e.lower(): e for e in entries}
    hits = []
    seen = set()
    for p in files:
        rel = os.path.relpath(p, root_r)
        with open(p, encoding="utf-8", errors="replace") as f:
            for n, line in enumerate(f, 1):
                for m in rx.finditer(line):
                    entry = lowered.get(m.group(0).lower(), m.group(0))
                    if (rel, n, entry) in seen:
                        continue  # one hit per (file, line, entry)
                    seen.add((rel, n, entry))
                    hits.append({"file": rel, "line": n, "entry": entry, "text": line.rstrip("\n")[:200]})
    ok = not hits
    return {"ok": ok, "exit": 0 if ok else 1, "files_scanned": len(files), "entries": len(entries), "hits": hits}


def main(argv=None) -> int:
    a = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    a.add_argument("--root", required=True, help="the plugin folder to scan")
    a.add_argument("--deny", required=True, help="deny list file, kept outside --root")
    n = a.parse_args(argv)
    res = run(n.root, n.deny)
    print(json.dumps(res, indent=2))
    return res["exit"]


if __name__ == "__main__":
    sys.exit(main())
