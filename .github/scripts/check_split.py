#!/usr/bin/env python3
"""Offline proof for the shard split. Standard library only, no pytest, no network.

Runs `verify_report.py split` for every shard the way verify-shards.yml does, applies the shard_select
rule to the tests each shard would collect, and checks:
  1. every test of the junit files of a run (plus the --estimated ids that never ran) lands in exactly one shard;
  2. the same holds when the tests changed since the durations were written (3 new tests, 2 gone, per big file);
  3. every shard's predicted wall (summed seconds / worker_ratio) stays at or under --max-wall.
Exit 0 only when all three hold. Prints one table.

  check_split.py --root TIP/plugins/truth-loop --durations FILE --results JUNIT_DIR --shards trail:5,glue:2,rest:13
                 [--estimated FILE] [--script verify_report.py] [--max-wall 300]

  check_split.py --root TIP/plugins/truth-loop --durations FILE --shards trail:5,glue:2,rest:13 --which FILE[,FILE...]
      prints the shard(s) each named test file (path under the plugin root, e.g. skills/x/test_a.py) lands in, from
      the same split the shard jobs run. A big file split into chunks lists every shard that holds a chunk. Needs no
      --results. Exit 1 when a named file lands in no shard.
"""
import argparse
import glob
import importlib.util
import json
import os
import subprocess
import sys
import xml.etree.ElementTree as ET


def load_script(path):
    spec = importlib.util.spec_from_file_location("verify_report_under_test", path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def junit_times(vr, results):
    """{(rel, key): seconds} of every real test case in the junit files under results."""
    out, dup = {}, 0
    for xml in sorted(vr.glob_xml(results)):
        for tc in ET.parse(xml).getroot().iter("testcase"):
            if not tc.get("classname"):
                continue
            rel, key = vr.classname_to_node(tc.get("classname"), tc.get("name") or "").split("::", 1)
            if (rel, key) in out:
                dup += 1
            out[(rel, key)] = float(tc.get("time") or 0)
    return out, dup


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--root", required=True)
    ap.add_argument("--durations", required=True)
    ap.add_argument("--results", help="junit folder (required unless --which is given)")
    ap.add_argument("--shards", required=True, help="group:count list, e.g. trail:5,glue:2,rest:13 (vtrace is added)")
    ap.add_argument("--estimated", help="node ids that never ran (optional =seconds), they count as collected")
    ap.add_argument("--script", default=os.path.join(os.path.dirname(os.path.abspath(__file__)), "verify_report.py"))
    ap.add_argument("--max-wall", type=float, default=300.0)
    ap.add_argument("--which", help="comma list of test files: print the shard(s) each lands in, then stop")
    a = ap.parse_args()
    if not a.which and not a.results:
        ap.error("--results is required unless --which is given")

    vr = load_script(a.script)
    durations = json.load(open(a.durations, encoding="utf-8"))
    ratio = float(durations.get("worker_ratio", 1.9))
    items = vr.load_item_durations(a.durations) if hasattr(vr, "load_item_durations") else {}
    plan = []  # (shard name, [units])
    for spec in a.shards.split(","):
        group, n = spec.split(":")
        for i in range(1, int(n) + 1):
            cmd = [sys.executable, "-I", a.script, "split", "--root", a.root, "--group", group,
                   "--durations", a.durations, "--n", n, "--index", str(i)]
            if group == "glue" and n == "1":   # the old workflow listed glue files itself
                units = sorted(os.path.relpath(p, a.root).replace(os.sep, "/")
                               for p in glob.glob(os.path.join(a.root, "skills", "**", "test_loop_glue*.py"), recursive=True))
            else:
                units = [u for u in subprocess.run(cmd, check=True, capture_output=True, text=True).stdout.splitlines() if u]
            plan.append((f"{group}-{i}" if int(n) > 1 else group, units))

    if a.which:
        want = [w.strip() for w in a.which.split(",") if w.strip()]
        rc = 0
        root = os.path.abspath(a.root)
        for w in want:
            rel = os.path.relpath(w, root).replace(os.sep, "/") if os.path.isabs(w) else w
            hit = [name for name, units in plan if any(u.rsplit("@", 1)[0] == rel for u in units)]
            print(f"{rel}: {','.join(hit) if hit else 'NO SHARD'}")
            rc |= not hit
        return rc

    times, dup = junit_times(vr, a.results)
    for ln in (open(a.estimated, encoding="utf-8").read().splitlines() if a.estimated else []):
        ln = ln.strip()
        if ln and not ln.startswith("#"):
            node, _, secs = ln.partition("=")
            rel, key = node.split("::", 1)
            times[(rel, key)] = float(secs) if secs else sum(
                v for (r, _), v in times.items() if r == rel) / max(1, sum(1 for (r, _) in times if r == rel))
    collected = {}
    for rel, key in times:
        collected.setdefault(rel, []).append(key)

    pass  # V-trace files sit in the VTRACE_POOL shards now

    def run_plan(coll):
        """-> {shard: set of (rel, key)} the shards would run when pytest collects coll."""
        sel = {}
        for name, units in plan:
            files = sorted({u.rsplit("@", 1)[0] if "@" in u else u for u in units})
            chunks = vr.parse_chunks(",".join(u for u in units if "@" in u)) if hasattr(vr, "parse_chunks") else {}
            got = [(rel, k) for rel in files for k in coll.get(rel, [])]
            drop = vr.select_keys(got, chunks, items) if chunks else set()
            sel[name] = {x for x in got if x not in drop}
        return sel

    def partition_problems(sel, coll):
        count = {}
        for name, ids in sel.items():
            for x in ids:
                count[x] = count.get(x, 0) + 1
        want = {(rel, k) for rel, ks in coll.items() for k in ks}
        return sorted(want - set(count)), sorted(x for x, c in count.items() if c > 1), sorted(set(count) - want)

    ok = True
    sel = run_plan(collected)
    missing, twice, extra = partition_problems(sel, collected)
    total = sum(len(v) for v in collected.values())
    print(f"junit test cases read: {total} (empty interrupt stubs skipped; duplicate ids in junit: {dup})")
    print(f"selected by the shards: {sum(len(s) for s in sel.values())} | missing: {len(missing)} | run twice: {len(twice)} | not collected: {len(extra)}")
    ok &= not (missing or twice or extra)

    # the tests changed since the durations were written: 3 new tests and 2 gone in every file that has per-test seconds
    changed = {rel: [k for k in ks[:-2]] + [f"test_new_{i}[x::y]" for i in range(3)] if rel in items else ks
               for rel, ks in collected.items()}
    sel2 = run_plan(changed)
    m2, t2, e2 = partition_problems(sel2, changed)
    print(f"after 3 new + 2 gone tests in {len(items)} big files: missing {len(m2)} | run twice {len(t2)} | not collected {len(e2)}")
    ok &= not (m2 or t2 or e2)

    print()
    print(f"{'shard':10} {'files':>5} {'chunks':>6} {'items':>6} {'test-s':>8} {'pred wall s':>11}")
    worst = 0.0
    for name, units in plan:
        secs = sum(times[x] for x in sel[name])
        wall = secs / ratio
        worst = max(worst, wall)
        flag = "" if wall <= a.max_wall else "  OVER"
        print(f"{name:10} {len({u.rsplit('@', 1)[0] for u in units}):5d} {sum('@' in u for u in units):6d} {len(sel[name]):6d} {secs:8.1f} {wall:11.1f}{flag}")
        ok &= wall <= a.max_wall
    print(f"worst predicted wall: {worst:.1f} s (limit {a.max_wall:g} s, ratio {ratio:g})")
    print("RESULT:", "OK" if ok else "FAIL")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
