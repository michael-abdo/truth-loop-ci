#!/usr/bin/env python3
"""Write docs/specs/<slug>-handoff.json: the contract the `execute` skill runs against.

Hashes are computed here, from the files on disk, never taken from an agent's report.
Run from (or pass --root as) the worktree that holds the FINAL reviewed tests.
"""
import argparse, hashlib, json, os, subprocess, sys


def sha256(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def well_formed_id(test_id):
    """A runner id: `<path>::<name>` with a non-empty name, no whitespace, balanced [] (parametrized ids)."""
    if "::" not in test_id or not test_id.rsplit("::", 1)[1].strip():
        return False
    if any(c.isspace() for c in test_id):
        return False
    return test_id.count("[") == test_id.count("]")


def main(argv=None):
    a = argparse.ArgumentParser()
    a.add_argument("--root", default=".")
    a.add_argument("--slug", required=True)
    a.add_argument("--claims-path", required=True)
    a.add_argument("--claims-commit", required=True)
    a.add_argument("--test-command", required=True)
    a.add_argument("--test-file", action="append", required=True, help="repo-relative; repeatable")
    a.add_argument("--test-id", action="append", required=True, help="repeatable")
    a.add_argument("--failing", action="append", default=[], help="test ids that FAIL today; repeatable")
    a.add_argument("--authored-by", required=True, help='JSON, e.g. {"claims":"fable","tests":"fable","review":"opus"}')
    a.add_argument("--claims-map", help="claims-map.json written by claims_check.py --map-out (repo-relative); its hash and report get embedded")
    a.add_argument("--out", help="default docs/specs/<slug>-handoff.json under root")
    a.add_argument("--expect-count", type=int, help="refuse unless exactly this many distinct test ids arrived (catches a shell that dropped or split ids)")
    n = a.parse_args(argv)

    bad = [i for i in n.test_id if not well_formed_id(i)]
    if bad:
        sys.exit(f"malformed test ids (blank name, whitespace, or unbalanced []): {bad[:5]}")
    distinct = list(dict.fromkeys(n.test_id))
    if n.expect_count is not None and len(distinct) != n.expect_count:
        sys.exit(f"expected {n.expect_count} distinct test ids, got {len(distinct)}; the shell dropped or split ids (zsh globs unquoted [...])")

    root = os.path.abspath(n.root)
    claims_map = None
    if n.claims_map:
        full = os.path.join(root, n.claims_map)
        if not os.path.isfile(full):
            sys.exit(f"claims map missing: {n.claims_map}")
        with open(full) as f:
            m = json.load(f)
        if not m.get("report", {}).get("ok"):
            sys.exit(f"claims map reports findings; fix them before the handoff: {json.dumps(m.get('report', {}).get('findings'))}")
        claims_map = {"path": n.claims_map, "sha256": sha256(full), "map_hash": m.get("hash"), "counts": m["report"].get("counts")}
    files = []
    for rel in n.test_file:
        full = os.path.join(root, rel)
        if not os.path.isfile(full):
            sys.exit(f"test file missing: {rel}")
        files.append({"path": rel, "sha256": sha256(full)})
    ids = list(dict.fromkeys(n.test_id))
    stray = [i for i in n.failing if i not in ids]
    if stray:
        sys.exit(f"failing ids not in test_ids: {stray}")
    try:
        head = subprocess.run(["git", "-C", root, "rev-parse", "HEAD"], capture_output=True, text=True, check=True).stdout.strip()
    except Exception:
        head = None
    doc = {
        "version": 1,
        "slug": n.slug,
        "claims_path": n.claims_path,
        "claims_commit_sha": n.claims_commit,
        "test_command": n.test_command,
        "test_files": files,
        "test_ids": ids,
        "baseline": {"failing": sorted(set(n.failing)), "passing": [i for i in ids if i not in n.failing]},
        "authored_by": json.loads(n.authored_by),
        "tests_worktree_head": head,
        "claims_map": claims_map,
    }
    out = n.out or os.path.join(root, "docs", "specs", f"{n.slug}-handoff.json")
    if os.path.dirname(out):
        os.makedirs(os.path.dirname(out), exist_ok=True)
    with open(out, "w") as f:
        json.dump(doc, f, indent=2)
        f.write("\n")
    print(out)


if __name__ == "__main__":
    main()
