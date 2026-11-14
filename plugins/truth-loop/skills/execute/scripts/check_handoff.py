#!/usr/bin/env python3
"""Re-hash the locked test files and compare them with the handoff file.

Exit 0 = every file present and unchanged. Exit 1 = a file edited or missing (a version-2 handoff
also locks the known-bad fixtures of its own claim ids: one edited or missing, or one added, exits 1).
Exit 2 = handoff unreadable or malformed. Prints one JSON object.
A legacy handoff (version 1 or no version) locks no fixtures and says so: "fixtures": "unlocked".
Usage: check_handoff.py <handoff.json> [--root <repo root>]
"""
import argparse, hashlib, json, os, posixpath, re, sys


def sha256(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def readable_digest(path):
    """sha256 of a readable regular file (links followed), else None: no file, no regular file, or an OSError on read."""
    if not os.path.isfile(path):
        return None
    try:
        return sha256(path)
    except OSError:
        return None


def assigned(name, pattern):
    """The claim id a fixture file name belongs to (the rule claims_check's known_bad() applies), or None."""
    m = pattern.match(name)
    if m and (m.end() == len(name) or name[m.end()] in "._-"):
        return m.group(0)
    return None


def valid_block(fx):
    """True when the version-2 `fixtures` block has exactly the shape write_handoff writes."""
    try:
        if set(fx) != {"dir", "id_pattern", "claim_ids", "files"}:
            return False
        d, pat_text, ids, files = fx["dir"], fx["id_pattern"], fx["claim_ids"], fx["files"]
        if not isinstance(d, str) or not d or d.startswith("/") or posixpath.normpath(d) != d or d == ".." or d.startswith("../"):
            return False
        if not isinstance(pat_text, str):
            return False
        pattern = re.compile(pat_text)
        if not isinstance(ids, list) or not ids or not all(isinstance(i, str) for i in ids):
            return False
        seen = set()
        for e in files:
            if not isinstance(e, dict) or set(e) != {"path", "sha256"}:
                return False
            p, h = e["path"], e["sha256"]
            if not isinstance(h, str) or not re.fullmatch(r"[0-9a-f]{64}", h):
                return False
            if not isinstance(p, str):
                return False
            base = posixpath.basename(p)
            if p != posixpath.normpath(d + "/" + base) or assigned(base, pattern) not in ids:
                return False
            if p in seen:
                return False
            seen.add(p)
        return True
    except Exception:
        return False


def check(handoff_path, root="."):
    try:
        with open(handoff_path) as f:
            doc = json.load(f)
        files = doc["test_files"]
        if not isinstance(files, list) or not files:
            raise ValueError("test_files empty")
        entries = [(e["path"], e["sha256"]) for e in files]
    except Exception as e:
        return 2, {"ok": False, "error": f"bad handoff: {e}"}
    version = doc.get("version", 1)
    if "version" in doc and not (type(version) is int and version in (1, 2)):
        return 2, {"ok": False, "error": "bad handoff: version must be 1 or 2"}
    locked_fx = None
    if version == 2:
        fx = doc.get("fixtures")
        if not isinstance(fx, dict):
            return 2, {"ok": False, "error": "bad handoff: version 2 needs a fixtures object"}
        if not isinstance(fx.get("files"), list) or not fx["files"]:
            return 2, {"ok": False, "error": "bad handoff: fixtures.files empty"}
        if not valid_block(fx):
            return 2, {"ok": False, "error": "bad handoff: fixtures malformed"}
        locked_fx = fx
    elif "fixtures" in doc:
        return 2, {"ok": False, "error": "bad handoff: fixtures needs version 2"}
    edited, missing = [], []
    for rel, want in entries:
        full = os.path.join(root, rel)
        if not os.path.isfile(full):
            missing.append(rel)
        elif sha256(full) != want:
            edited.append(rel)
    # claims map (optional): the file must sit unchanged AND still report ok — a map that drifted or
    # grew an orphan since the handoff means the claim↔test tension broke after review.
    map_status = None
    cm = doc.get("claims_map")
    if cm:
        full = os.path.join(root, cm["path"])
        if not os.path.isfile(full):
            missing.append(cm["path"])
            map_status = "missing"
        elif sha256(full) != cm["sha256"]:
            edited.append(cm["path"])
            map_status = "edited"
        else:
            with open(full) as f:
                m = json.load(f)
            map_status = "ok" if m.get("report", {}).get("ok") and m.get("hash") == cm.get("map_hash") else "findings"
            if map_status != "ok":
                edited.append(cm["path"])
    if locked_fx is None:
        ok = not edited and not missing
        return (0 if ok else 1), {"ok": ok, "edited": edited, "missing": missing, "checked": len(entries), "claims_map": map_status, "fixtures": "unlocked"}
    # fixture pass (version 2): every locked fixture, then anything added for the handoff's own claim ids.
    pattern = re.compile(locked_fx["id_pattern"])
    changed = False
    locked_paths = set()
    for e in locked_fx["files"]:
        rel = e["path"]
        locked_paths.add(rel)
        digest = readable_digest(os.path.join(root, rel))
        if digest is None or digest != e["sha256"]:
            changed = True
        if rel in edited or rel in missing:
            continue
        if digest is None:
            missing.append(rel)
        elif digest != e["sha256"]:
            edited.append(rel)
    added = []
    try:
        names = os.listdir(os.path.join(root, locked_fx["dir"]))
    except OSError:
        names = None
        changed = True
        missing.append(locked_fx["dir"])
    if names is not None:
        added = sorted(p for p in (posixpath.normpath(locked_fx["dir"] + "/" + n) for n in names
                                   if assigned(n, pattern) in locked_fx["claim_ids"]) if p not in locked_paths)
    if added:
        changed = True
    ok = not edited and not missing and not added
    return (0 if ok else 1), {"ok": ok, "edited": edited, "missing": missing, "checked": len(entries), "claims_map": map_status,
                              "fixtures": "changed" if changed else "ok", "fixtures_locked": len(locked_fx["files"]), "added": added}


def main(argv=None):
    a = argparse.ArgumentParser()
    a.add_argument("handoff")
    a.add_argument("--root", default=".")
    n = a.parse_args(argv)
    code, out = check(n.handoff, n.root)
    print(json.dumps(out))
    return code


if __name__ == "__main__":
    sys.exit(main())
