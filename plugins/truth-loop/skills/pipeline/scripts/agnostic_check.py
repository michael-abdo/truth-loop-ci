#!/usr/bin/env python3
"""agnostic_check.py — the plugin names no project (claims C-AGN-01..03, docs/specs/agnostic-claims.md).

  agnostic_check.py --root <plugin dir> --deny <deny list kept OUTSIDE the root>

Deny list: one entry per line; blank lines and `#` comments skipped; entries match case-insensitively,
bounded by non-alphanumerics on either side (`acme` hits `ACME`, `acme/`, `(acme)`, never `acmes`).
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


class Prefilter:
    """Cheap file-level screen: `may_match(data)` False means no line of the file can hit.

    It only skips files. A file it keeps goes through the regex line by line, so the regex stays the sole
    judge of a hit. The screen may keep files the regex later clears (it ignores the word-boundary
    lookarounds); it must never drop a file the regex would hit.

    How: the regex runs IGNORECASE with Unicode rules, so a deny char also matches other code points
    (for example some ASCII letters match a few non-ASCII chars). Those classes get enumerated from `re`
    itself, over every code point, never guessed. Text bytes and deny entries both map to one canonical
    char per class (ASCII via a 256-byte table, non-ASCII via UTF-8 byte-sequence replace), then each
    entry becomes a plain bytes substring test. Entries hold no \\n or \\r, so a match never spans a
    line break, so a file-level test on the raw bytes (no newline translation) gives the same answer.
    Any case where the mapping would not hold exactly makes `build` return None: no screen, full scan.
    """

    def __init__(self, table: bytes, repl: list, needles: list):
        self.table = table
        self.repl = repl
        self.needles = needles

    @classmethod
    def build(cls, entries: list[str]):
        chars = sorted(set("".join(entries)))
        if not chars or "�" in chars:  # invalid bytes decode to U+FFFD, bytes cannot mirror that
            return None
        if any(0xD800 <= ord(c) <= 0xDFFF for c in chars):
            return None
        universe = "".join(chr(i) for i in range(0x110000) if not 0xD800 <= i <= 0xDFFF)
        anyc = re.compile("|".join(re.escape(c) for c in chars), re.IGNORECASE)
        cand = anyc.findall(universe)
        members: dict[str, frozenset] = {}
        for c in chars:
            one = re.compile(re.escape(c), re.IGNORECASE)
            members[c] = frozenset(u for u in cand if one.fullmatch(u)) | {c}
        classes = set(members.values())
        seen: set = set()
        for m in classes:  # classes must partition: equal or disjoint, else the canon map would lie
            if seen & m:
                return None
            seen |= m
        cmap: dict[str, str] = {}
        for m in classes:
            canon = chr(min(ord(u) for u in m))
            for u in m:
                cmap[u] = canon
        table = bytearray(range(256))
        repl = []
        for u, canon in cmap.items():
            if ord(u) < 128:
                if ord(canon) >= 128:
                    return None
                table[ord(u)] = ord(canon)
            elif u != canon:
                repl.append((u.encode("utf-8"), canon.encode("utf-8")))
        needles = sorted({"".join(cmap[ch] for ch in e).encode("utf-8") for e in entries}, key=len)
        return cls(bytes(table), repl, needles)

    def may_match(self, data: bytes) -> bool:
        ascii_only = data.isascii()
        d = data.translate(self.table)
        if not ascii_only:
            for a, b in self.repl:
                if a in d:
                    d = d.replace(a, b)
        for n in self.needles:
            if n in d:
                return True
        return False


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
    pf = Prefilter.build(entries)
    for p in files:
        if pf is not None:
            with open(p, "rb") as fb:
                if not pf.may_match(fb.read()):
                    continue  # no entry can match anywhere in this file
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
