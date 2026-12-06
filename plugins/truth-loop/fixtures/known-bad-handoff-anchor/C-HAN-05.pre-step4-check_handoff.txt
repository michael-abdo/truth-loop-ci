#!/usr/bin/env python3
"""Re-hash the locked test files and compare them with the handoff file.

Exit 0 = every file present and unchanged. Exit 1 = a file edited or missing.
Exit 2 = handoff unreadable or malformed. Prints one JSON object.
Usage: check_handoff.py <handoff.json> [--root <repo root>]
"""
import argparse, hashlib, json, os, sys


def sha256(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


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
    ok = not edited and not missing
    return (0 if ok else 1), {"ok": ok, "edited": edited, "missing": missing, "checked": len(entries), "claims_map": map_status}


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
