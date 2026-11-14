#!/usr/bin/env python3
"""Write docs/specs/<slug>-handoff.json: the contract the `execute` skill runs against.

Hashes are computed here, from the files on disk, never taken from an agent's report.
Run from (or pass --root as) the worktree that holds the FINAL reviewed tests.
"""
import argparse, hashlib, json, os, posixpath, re, subprocess, sys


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


class _Once(argparse.Action):
    """Store the value; a second occurrence of the flag is an argparse error (exit 2)."""

    def __call__(self, parser, namespace, values, option_string=None):
        if getattr(namespace, self.dest, None) is not None:
            parser.error("--fixtures given more than once")
        setattr(namespace, self.dest, values)


def refuse(text):
    """A refusal of the fixture lock: exit 2, empty stdout, the text on stderr, no file written."""
    sys.stderr.write(text + "\n")
    sys.exit(2)


def assigned(name, pattern):
    """The claim id a fixture file name belongs to (the rule claims_check's known_bad() applies), or None."""
    m = pattern.match(name)
    if m and (m.end() == len(name) or name[m.end()] in "._-"):
        return m.group(0)
    return None


def lock_fixtures(root, folder, claims_map_arg, m):
    """Build the version-2 `fixtures` block: every top-level file of `folder` owned by a claim id of the map."""
    if not folder or os.path.isabs(folder) or folder.startswith("/"):
        refuse(f"fixtures folder must be relative and inside --root: {folder}")
    d = posixpath.normpath(folder)
    if d == ".." or d.startswith("../"):
        refuse(f"fixtures folder must be relative and inside --root: {folder}")
    full_dir = os.path.join(root, d)
    if not os.path.isdir(full_dir):
        refuse(f"fixtures folder missing: {folder}")
    try:
        names = os.listdir(full_dir)
    except OSError:
        refuse(f"fixtures folder unreadable: {folder}")
    no_rule = f"claims map gives no fixture rule: {claims_map_arg}"
    pat_text = m.get("id_pattern") if isinstance(m, dict) else None
    claims = m.get("claims") if isinstance(m, dict) else None
    report = m.get("report") if isinstance(m, dict) else None
    if not isinstance(pat_text, str):
        refuse(no_rule)
    try:
        pattern = re.compile(pat_text)
    except re.error:
        refuse(no_rule)
    if not isinstance(claims, dict) or not claims or not isinstance(report, dict) or report.get("fixtures_checked") is not True:
        refuse(no_rule)
    for v in claims.values():
        if not isinstance(v, dict) or not (v.get("known_bad") is None or isinstance(v.get("known_bad"), str)):
            refuse(no_rule)
    ids = sorted(claims)
    owner = {}
    for n in names:
        c = assigned(n, pattern)
        if c in claims:
            owner[posixpath.normpath(d + "/" + n)] = c
    locked = sorted(owner)
    files = []
    for p in locked:
        full = os.path.join(root, p)
        digest = None
        if os.path.isfile(full):
            try:
                digest = sha256(full)
            except OSError:
                digest = None
        if digest is None:
            refuse(f"known-bad fixture not a readable file: {p}")
        files.append({"path": p, "sha256": digest})
    for c in ids:
        kb = claims[c].get("known_bad")
        if isinstance(kb, str) and posixpath.normpath(kb) not in owner:
            refuse(f"known-bad fixture missing: {kb}")
    owned = set(owner.values())
    bare = [c for c in ids if c not in owned]
    if bare:
        refuse("claims without a known-bad fixture: " + json.dumps(bare))
    return {"dir": d, "id_pattern": pat_text, "claim_ids": ids, "files": files}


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
    a.add_argument("--fixtures", action=_Once, help="folder of known-bad fixtures (relative to --root); writes a version-2 handoff that locks every fixture file the map's claim ids own; needs --claims-map")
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
    fixtures = None
    if n.fixtures is not None:
        if not n.claims_map:
            refuse("--fixtures needs --claims-map")
        fixtures = lock_fixtures(root, n.fixtures, n.claims_map, m)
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
    if fixtures is not None:
        doc["version"] = 2
        doc["fixtures"] = fixtures
    out = n.out or os.path.join(root, "docs", "specs", f"{n.slug}-handoff.json")
    if os.path.dirname(out):
        os.makedirs(os.path.dirname(out), exist_ok=True)
    with open(out, "w") as f:
        json.dump(doc, f, indent=2)
        f.write("\n")
    print(out)


if __name__ == "__main__":
    main()
