#!/usr/bin/env python3
"""Helper for .github/workflows/verify-shards.yml. Standard library only, no network.

Three commands:

  expected-from  read the shard junit files of one run and write the expected-red list: every
          failed or errored test whose failure message starts with the marker the test author
          writes ("red today by design"), one pytest node id per line. Never lists a V-trace or
          trail id (those belong to the current units and must stay real failures).

  split   print the units of one shard, one per line: a test file path (relative to --root), or
          "path@J/K" = chunk J of K of a big file (the shard runs only its chunks, see .github/scripts/shard_select.py).
          --group rest (default): every skills/**/test_*.py except the trail, vtrace and loop_glue files.
          --group trail: the test_trail_*.py and test_vtrace_*.py files (VTRACE_POOL; the report still prints a vtrace line).   --group glue: the test_loop_glue*.py files.
          Balanced into --n shards, biggest unit to the lightest shard. Weight = the static count of test
          functions, or with --durations FILE the measured seconds (unknown files get the median). A file
          above SPLIT_ABOVE seconds that has per-test seconds in the durations file ("items") splits into
          chunks by test item, the way pytest-split does (https://github.com/posthog/pytest-split).
          Same input gives the same output in every job.

  durations-from  write the durations file from the shard junit files of one run: seconds per file, and
          per-test seconds for every file above SPLIT_ABOVE. Cut-off tests that never ran come in through
          --estimated FILE (one "node id" or "node id=seconds" per line; no seconds = the file's mean).

  report  read the junit and meta files the shard jobs uploaded and write report.txt in the
          REPORT shape the fast-forward gate reads (a "## REPORT" line, the tip SHA, and one
          "trail:|vtrace:|glue:|rest: PASS|FAIL ..." line each).

Files in --results (merged from the shard artifacts):
  <shard>.xml         pytest junit file        <shard>.meta      exit=N secs=N
  <shard>.versions    key=value lines          claims-<name>.json / .exit / .skip
A shard is "<group>" or "<group>-<number>"; all "rest-N" shards roll up into one "rest:" line. With no "vtrace" shard
the vtrace: line counts the junit cases whose classname holds test_vtrace_ (they run inside the trail shards).
"""
import argparse
import json
import math
import os
import re
import sys
import xml.etree.ElementTree as ET

GROUPS = ("trail", "vtrace", "glue", "rest")
SPLIT_ABOVE = 100.0  # test-seconds: a file above this splits into ceil(secs / this) chunks of tests
ALL_SHARDS = 20  # trail 7 + glue 2 + rest 11; keep in step with .github/scripts/plan_shards.py
FINDING_KEYS = (
    "orphan_claims", "orphan_tests", "unknown_ids", "missing_known_bad",
    "duplicate_ids", "malformed_ids", "source_drift", "malformed_pins",
)
MSG_MAX = 200
# pytest exit 0 = all passed, 1 = some tests failed. Anything else (2 interrupted, 3 internal,
# 4 usage or missing file, 5 nothing collected, 124 timeout) never counts as PASS.
OK_EXITS = (0, 1)


# ---------------------------------------------------------------- split

# The V-trace test files run inside this pool's shards (no shard of their own: GitHub Free runs 20 jobs at once).
# The report still prints a vtrace line, computed from the test file names (see build_report).
VTRACE_POOL = "trail"


def _group_of(rel):
    base = os.path.basename(rel)
    if base.startswith("test_trail_"):
        return "trail"
    if base.startswith("test_vtrace_"):
        return "vtrace"
    if base.startswith("test_loop_glue"):
        return "glue"
    return "rest"


def group_files(root, group="rest"):
    """(static test count, path relative to root) for every skills/**/test_*.py of one group."""
    out = []
    skills = os.path.join(root, "skills")
    for dirpath, dirnames, filenames in os.walk(skills):
        dirnames.sort()
        for fn in sorted(filenames):
            if not (fn.startswith("test_") and fn.endswith(".py")):
                continue
            rel = os.path.relpath(os.path.join(dirpath, fn), root).replace(os.sep, "/")
            g = _group_of(rel)
            if g != group and not (g == "vtrace" and group == VTRACE_POOL):
                continue
            try:
                with open(os.path.join(root, rel), encoding="utf-8", errors="replace") as f:
                    n = len(re.findall(r"^\s*(?:async\s+)?def\s+test_", f.read(), flags=re.M))
            except OSError:
                n = 0
            out.append((max(n, 1), rel))
    return out


def rest_files(root):
    return group_files(root, "rest")


def load_durations(path):
    """{rel path: seconds} from a durations file ({"files": {path: {"secs": N, ...}}})."""
    with open(path, encoding="utf-8") as f:
        data = json.load(f)
    return {rel: float(v["secs"]) for rel, v in data.get("files", {}).items()}


def pack(items, n):
    """Greedy longest-first: items = [(weight, rel)]; returns n sorted lists of rel.
    Deterministic: ties break on path, then on the lowest shard index."""
    loads = [0.0] * n
    buckets = [[] for _ in range(n)]
    for weight, rel in sorted(items, key=lambda t: (-t[0], t[1])):
        i = min(range(n), key=lambda k: (loads[k], k))
        loads[i] += weight
        buckets[i].append(rel)
    return [sorted(b) for b in buckets], loads


def timed_items(root, group, durations):
    """Weight each file of the group by measured seconds; a file with no entry gets the median."""
    files = [rel for _, rel in group_files(root, group)]
    known = sorted(durations[r] for r in files if r in durations)
    if known:
        mid = len(known) // 2
        median = known[mid] if len(known) % 2 else (known[mid - 1] + known[mid]) / 2
    else:
        median = 1.0
    return [(durations.get(r, median), r) for r in files]


def load_item_durations(path):
    """{rel path: {test key: seconds}} from the "items" part of a durations file (may be missing)."""
    with open(path, encoding="utf-8") as f:
        data = json.load(f)
    return {rel: {k: float(v) for k, v in d.items()} for rel, d in data.get("items", {}).items()}


def item_weights(names, known):
    """[(seconds, name)]: a test with no measured time gets the mean of the file's measured tests (1 s if none)."""
    mean = sum(known.values()) / len(known) if known else 1.0
    return [(known.get(n, mean), n) for n in names]


def chunk_buckets(names, known, k):
    """Split the tests of one file into k chunks by measured seconds (longest first into the lightest chunk).
    Returns (k sorted lists of test keys, k loads). Same names and seconds give the same chunks in every job."""
    return pack(item_weights(sorted(names), known), k)


def timed_units(root, group, durations, items):
    """[(weight, unit)]: a whole file, or "rel@J/K" chunks of a file above SPLIT_ABOVE that has per-test seconds."""
    units = []
    for weight, rel in timed_items(root, group, durations):
        known = items.get(rel)
        if known and weight > SPLIT_ABOVE:
            k = math.ceil(weight / SPLIT_ABOVE)
            _, loads = chunk_buckets(list(known), known, k)
            units += [(loads[j], f"{rel}@{j + 1}/{k}") for j in range(k)]
        else:
            units.append((weight, rel))
    return units


def split_files(root, n, index, group="rest", durations=None, items=None):
    if n < 1 or not 1 <= index <= n:
        raise SystemExit("bad --n/--index")
    if durations is None:
        units = group_files(root, group)  # static test count, as before
    else:
        units = timed_units(root, group, durations, items or {})
    buckets, _ = pack(units, n)
    return buckets[index - 1]


def parse_chunks(spec):
    """"a.py@1/3,a.py@2/3,b.py@1/2" -> {rel: (k, sorted chunk numbers)}. A bad or mixed spec raises ValueError."""
    out = {}
    for unit in [u for u in re.split(r"[,\s]+", spec or "") if u]:
        m = re.fullmatch(r"(.+)@(\d+)/(\d+)", unit)
        if not m or not 1 <= int(m.group(2)) <= int(m.group(3)):
            raise ValueError(f"bad chunk unit {unit!r}")
        rel, j, k = m.group(1), int(m.group(2)), int(m.group(3))
        if out.get(rel, (k, set()))[0] != k:
            raise ValueError(f"{rel}: chunks of two different sizes")
        out.setdefault(rel, (k, set()))[1].add(j)
    return {rel: (k, sorted(js)) for rel, (k, js) in out.items()}


def select_keys(collected, chunks, items):
    """The pure core of the pytest plugin. collected = [(file rel, test key)] as pytest collected them;
    chunks = parse_chunks(...); items = load_item_durations(...). Returns the set of (rel, key) to deselect.
    A test of a file with no chunk entry always stays. A chunk file that collected nothing raises ValueError."""
    by_file = {}
    for rel, key in collected:
        by_file.setdefault(rel, []).append(key)
    drop = set()
    for rel, (k, js) in chunks.items():
        names = by_file.get(rel)
        if not names:
            raise ValueError(f"{rel}: chunk asked for but no test collected")
        buckets, _ = chunk_buckets(names, items.get(rel, {}), k)
        mine = set().union(*[buckets[j - 1] for j in js])
        drop.update((rel, n) for n in names if n not in mine)
    return drop


# ---------------------------------------------------------------- durations-from

def durations_from(results, run, estimated_lines=(), old=None):
    """Build the durations dict from the junit files under results (see the module docstring)."""
    per_test = {}   # rel -> {key: secs}
    for xml in sorted(glob_xml(results)):
        try:
            tree = ET.parse(xml).getroot()
        except ET.ParseError:
            continue
        for tc in tree.iter("testcase"):
            if not tc.get("classname"):   # the empty stub a killed shard writes on interrupt
                continue
            node = classname_to_node(tc.get("classname"), tc.get("name") or "")
            if node is None:
                raise SystemExit(f"cannot map classname {tc.get('classname')!r} to a skills/ path")
            rel, key = node.split("::", 1)
            per_test.setdefault(rel, {})[key] = per_test.get(rel, {}).get(key, 0.0) + float(tc.get("time") or 0)
    estimated = {}  # rel -> {key: secs}
    for ln in estimated_lines:
        ln = ln.strip()
        if not ln or ln.startswith("#"):
            continue
        node, _, secs = ln.partition("=")
        rel, key = node.split("::", 1)
        if key in per_test.get(rel, {}):
            raise SystemExit(f"estimated id already measured: {node}")
        if secs:
            estimated.setdefault(rel, {})[key] = float(secs)
        else:
            known = per_test.get(rel, {})
            if not known:
                raise SystemExit(f"no measured test in {rel} to take a mean from")
            estimated.setdefault(rel, {})[key] = sum(known.values()) / len(known)
    files, items = {}, {}
    for rel in sorted(set(per_test) | set(estimated)):
        merged = {**per_test.get(rel, {}), **estimated.get(rel, {})}
        total = sum(merged.values())
        files[rel] = {"secs": round(total, 1)}
        if rel in estimated:
            files[rel]["estimated"] = True
            files[rel]["estimated_items"] = len(estimated[rel])
        if total > SPLIT_ABOVE:
            items[rel] = {k: round(v, 3) for k, v in sorted(merged.items())}
    for rel, v in (old or {}).items():   # a file the run never reached keeps its old entry, marked estimated
        if rel not in files:
            files[rel] = {**v, "estimated": True}
    return {"files": files, "items": items}


# ---------------------------------------------------------------- expected-from

BARRED_FILE = re.compile(r"(?:^|/)test_(?:vtrace|trail)_")
BARRED_ID = re.compile(r"C-VTRACE", re.I)


def classname_to_node(classname, name, root=None):
    """junit (classname, name) -> pytest node id relative to plugins/truth-loop, or None.

    The module is the first dotted part that starts with test_; parts after it are classes.
    A classname that starts with "skills." already holds the full path. A shorter one (a shard
    whose rootdir sits deeper) needs --root to find the single file that ends with that path."""
    parts = classname.split(".")
    idx = next((i for i, p in enumerate(parts) if p.startswith("test_")), None)
    if idx is None:
        return None
    rel = "/".join(parts[: idx + 1]) + ".py"
    if parts[0] != "skills":
        if not root:
            return None
        hits = []
        for dirpath, _dirs, files in os.walk(os.path.join(root, "skills")):
            for fn in files:
                full = os.path.relpath(os.path.join(dirpath, fn), root).replace(os.sep, "/")
                if full == rel or full.endswith("/" + rel):
                    hits.append(full)
        if len(hits) != 1:
            return None
        rel = hits[0]
    return "::".join([rel] + parts[idx + 1:] + [name])


def expected_from(results, pattern, root=None):
    """Return (sorted node ids, dropped barred ids, unmapped count, junit files read)."""
    ids, dropped, unmapped, files = set(), set(), 0, 0
    for xml in sorted(glob_xml(results)):
        try:
            tree = ET.parse(xml).getroot()
        except ET.ParseError:
            continue
        files += 1
        for tc in tree.iter("testcase"):
            red = False
            for child in tc:
                if child.tag in ("failure", "error"):
                    msg = (child.get("message") or "").lstrip()
                    msg = re.sub(r"^[A-Za-z_][\w.]*:\s*", "", msg, count=1)  # drop "AssertionError: "
                    red = msg.startswith(pattern)
                    break
            if not red:
                continue
            node = classname_to_node(tc.get("classname") or "", tc.get("name") or "", root)
            if node is None:
                unmapped += 1
            elif BARRED_FILE.search(node.split("::")[0]) or BARRED_ID.search(node):
                dropped.add(node)
            else:
                ids.add(node)
    return sorted(ids), sorted(dropped), unmapped, files


def glob_xml(results):
    for dirpath, _dirs, files in os.walk(results):
        for fn in files:
            if fn.endswith(".xml"):
                yield os.path.join(dirpath, fn)


def run_expected_from(args):
    ids, dropped, unmapped, files = expected_from(args.results, args.pattern, args.root)
    if dropped:
        print(f"dropped {len(dropped)} V-trace/trail id(s) (they stay real failures)", file=sys.stderr)
    if unmapped:
        print(f"refused: {unmapped} marked test(s) have a classname I cannot map to a file (pass --root)",
              file=sys.stderr)
        return 2
    header = [
        f"# expected-red list: tests whose failure message starts with {args.pattern!r}",
        f"# tip: {args.tip}",
        f"# run: {args.run}",
        f"# junit files read: {files}; ids: {len(ids)}; V-trace/trail ids dropped: {len(dropped)}",
    ]
    header += [f"# {n}" for n in (args.note or [])]
    with open(args.out, "w", encoding="utf-8") as f:
        f.write("\n".join(header) + "\n" + "".join(i + "\n" for i in ids))
    print(f"wrote {len(ids)} ids to {args.out}")
    return 0


# ---------------------------------------------------------------- report

def clean_line(text, limit=MSG_MAX):
    text = "".join(ch if ch.isprintable() else " " for ch in (text or ""))
    text = " ".join(text.split())
    return text[:limit]


def first_line(elem):
    msg = elem.get("message") or ""
    if not msg.strip():
        msg = next((ln for ln in (elem.text or "").splitlines() if ln.strip()), "")
    msg = next((ln for ln in msg.splitlines() if ln.strip()), "")
    return clean_line(msg)


def parse_kv(path):
    out = {}
    try:
        with open(path, encoding="utf-8") as f:
            for ln in f:
                if "=" in ln:
                    k, v = ln.strip().split("=", 1)
                    out[k.strip()] = v.strip()
    except OSError:
        pass
    return out


def read_junit(path):
    """Return a list of (classname, name, status, message). status: pass|fail|error|skip."""
    root = ET.parse(path).getroot()
    cases = []
    for tc in root.iter("testcase"):
        status, msg = "pass", ""
        for child in tc:
            if child.tag == "failure":
                status, msg = "fail", first_line(child)
                break
            if child.tag == "error":
                status, msg = "error", first_line(child)
                break
            if child.tag == "skipped":
                status = "skip"
        cases.append((tc.get("classname") or "", tc.get("name") or "", status, msg))
    return cases


def expected_key(node_id):
    """Turn a pytest node id (path::Class::test[param]) into the (classname, name) junit uses."""
    parts = node_id.strip().split("::")
    path = parts[0]
    if path.endswith(".py"):
        path = path[:-3]
    classname = path.replace("/", ".")
    if len(parts) > 1:
        classname += "".join("." + p for p in parts[1:-1])
        return (classname, parts[-1])
    return (classname, "")


def match_expected(by_name, classname, name):
    """Expected keys that name this junit case.

    With no ini file, pytest's rootdir = the common folder of a shard's args, so the junit classname
    differs per shard (test_vtrace_x in the vtrace shard, pipeline.scripts.test_y in a rest shard).
    A key matches when its dotted path equals the classname or one ends the other at a dot.
    Safe while no two test files share a base name (0 of 111 on 2026-12-03)."""
    hits = []
    for ecls in by_name.get(name, ()):
        if ecls == classname or ecls.endswith("." + classname) or classname.endswith("." + ecls):
            hits.append((ecls, name))
    return hits


def load_expected(path):
    keys = {}
    with open(path, encoding="utf-8") as f:
        for ln in f:
            s = ln.strip()
            if s and not s.startswith("#"):
                keys[expected_key(s)] = s
    return keys


def display_id(classname, name):
    return f"{classname}::{name}" if classname else name


def shard_group(name):
    m = re.fullmatch(r"([a-z]+)(?:-\d+)?", name)
    return m.group(1) if m else name


def build_report(args):
    expected = load_expected(args.expected) if args.expected else {}
    exp_by_name = {}
    for ecls, ename in expected:
        exp_by_name.setdefault(ename, []).append(ecls)
    shards = [s for s in args.shards.split(",") if s]
    by_group = {}
    for s in shards:
        by_group.setdefault(shard_group(s), []).append(s)

    versions = []
    for s in shards:
        for k, v in parse_kv(os.path.join(args.results, s + ".versions")).items():
            item = f"{k}={v}"
            if item not in versions:
                versions.append(item)

    lines = []
    failures = []          # (id, msg) outside expected
    seen_red = []          # expected reds that failed
    passed_instead = []    # expected reds that passed
    seen_keys = set()
    totals = dict(total=0, passed=0, failed=0, errors=0, skipped=0)
    group_lines = {}
    part_lines = []
    all_ok = True
    # V-trace tests run inside the VTRACE_POOL shards, so the vtrace line comes from the test file names in the
    # junit classnames. A run that still has its own vtrace shard keeps the old shard-name line.
    pooled = "vtrace" not in by_group
    vt = dict(passed=0, failed=0, errors=0, skipped=0, secs=0, bad=0)

    for group in [g for g in GROUPS if g in by_group] + [g for g in by_group if g not in GROUPS]:
        agg = dict(passed=0, failed=0, errors=0, skipped=0, secs=0)
        problems = []
        for s in by_group[group]:
            xml = os.path.join(args.results, s + ".xml")
            meta = parse_kv(os.path.join(args.results, s + ".meta"))
            try:
                code = int(meta.get("exit", ""))
            except ValueError:
                code = None
            try:
                secs = int(meta.get("secs", "0"))
            except ValueError:
                secs = 0
            agg["secs"] = max(agg["secs"], secs)
            if not os.path.isfile(xml):
                problems.append(f"missing={s}")
                part_lines.append(f"  part {s}: MISSING junit (exit={code})")
                continue
            try:
                cases = read_junit(xml)
            except ET.ParseError:
                problems.append(f"unreadable={s}")
                part_lines.append(f"  part {s}: UNREADABLE junit (exit={code})")
                continue
            p = f = e = k = bad = 0
            vt_red = 0  # V-trace reds in this shard: counted on the vtrace line, but they still explain the shard's exit 1
            vt_here = False
            for classname, name, status, msg in cases:
                if pooled and "test_vtrace_" in classname:
                    vt_here = True
                    hits = match_expected(exp_by_name, classname, name)
                    seen_keys.update(hits)
                    if status == "pass":
                        vt["passed"] += 1
                        if hits:
                            passed_instead.append(display_id(classname, name))
                    elif status == "skip":
                        vt["skipped"] += 1
                    else:
                        vt["failed" if status == "fail" else "errors"] += 1
                        vt_red += 1
                        if hits:
                            seen_red.append(display_id(classname, name))
                        else:
                            vt["bad"] += 1
                            failures.append((display_id(classname, name), msg))
                    continue
                hits = match_expected(exp_by_name, classname, name)
                seen_keys.update(hits)
                is_exp = bool(hits)
                if status == "pass":
                    p += 1
                    if is_exp:
                        passed_instead.append(display_id(classname, name))
                elif status == "skip":
                    k += 1
                else:
                    if status == "fail":
                        f += 1
                    else:
                        e += 1
                    if is_exp:
                        seen_red.append(display_id(classname, name))
                    else:
                        bad += 1
                        failures.append((display_id(classname, name), msg))
            if vt_here:
                vt["secs"] = max(vt["secs"], secs)
            agg["passed"] += p
            agg["failed"] += f
            agg["errors"] += e
            agg["skipped"] += k
            if code is None:
                problems.append(f"noexit={s}")
            elif code not in OK_EXITS:
                problems.append(f"exit{code}={s}" + (" (timeout)" if code == 124 else ""))
            elif code == 1 and f + e + vt_red == 0:
                problems.append(f"exit1-without-failures={s}")
            elif code == 0 and f + e + vt_red > 0:
                problems.append(f"exit0-with-failures={s}")
            if bad:
                problems.append(f"unexpected={bad}@{s}")
            part_lines.append(
                f"  part {s}: passed={p} failed={f} errors={e} skipped={k} secs={secs} exit={code}"
            )
        ok = not problems
        all_ok = all_ok and ok
        for key in ("passed", "failed", "errors", "skipped"):
            totals[key] += agg[key]
        group_lines[group] = (
            f"{group}: {'PASS' if ok else 'FAIL'} passed={agg['passed']} failed={agg['failed']} "
            f"errors={agg['errors']} skipped={agg['skipped']} secs={agg['secs']}"
            + (f" parts={len(by_group[group])}" if len(by_group[group]) > 1 else "")
            + ("".join(" " + x for x in problems) if problems else "")
        )
    if pooled and vt["passed"] + vt["failed"] + vt["errors"] + vt["skipped"] > 0:
        vproblems = [f"unexpected={vt['bad']}@vtrace"] if vt["bad"] else []
        vok = not vproblems
        all_ok = all_ok and vok
        for key in ("passed", "failed", "errors", "skipped"):
            totals[key] += vt[key]
        group_lines["vtrace"] = (
            f"vtrace: {'PASS' if vok else 'FAIL'} passed={vt['passed']} failed={vt['failed']} "
            f"errors={vt['errors']} skipped={vt['skipped']} secs={vt['secs']} (inside the {VTRACE_POOL} shards)"
            + "".join(" " + x for x in vproblems)
        )
    partial = bool(getattr(args, "partial", False))
    for g in GROUPS:  # the gate needs all four lines; a group nobody ran counts as FAIL (a partial run says NOT RUN)
        if g not in group_lines:
            if partial:
                group_lines[g] = f"{g}: NOT RUN (partial run)"
                continue
            group_lines[g] = f"{g}: FAIL passed=0 failed=0 errors=0 skipped=0 secs=0 missing=group"
            all_ok = False
    totals["total"] = totals["passed"] + totals["failed"] + totals["errors"] + totals["skipped"]

    never_ran = sorted(expected[k] for k in expected if k not in seen_keys)

    lines.append("## REPORT")
    lines.append(f"tip: {args.tip}")
    if partial:
        # never the word PASS or FAIL: a partial run proves only the shards it names and can never open the gate
        lines.append(f"verdict: {'PARTIAL-PASS' if all_ok else 'PARTIAL-FAIL'}")
        lines.append(f"scope: partial {len(shards)} of {ALL_SHARDS} shards: {', '.join(shards)}")
    else:
        lines.append(f"verdict: {'PASS' if all_ok else 'FAIL'}")
    lines.append("versions: " + (" ".join(versions) if versions else "unknown"))
    lines.append(
        f"total: {totals['total']} tests (passed={totals['passed']} failed={totals['failed']} "
        f"errors={totals['errors']} skipped={totals['skipped']})"
    )
    for g in [g for g in GROUPS if g in group_lines] + [g for g in group_lines if g not in GROUPS]:
        lines.append(group_lines[g])
    lines.extend(part_lines)
    lines.append("")
    lines.append(f"FAILURES outside expected ({len(failures)}):")
    lines.extend(f"- {i} · {m}" for i, m in sorted(failures)) if failures else lines.append("- none")
    lines.append("")
    lines.append("EXPECTED:")
    if not expected:
        lines.append("- no expected list given")
    else:
        lines.append(f"- list used: {getattr(args, 'expected_label', None) or args.expected}")
        lines.extend(f"- red seen: {i}" for i in sorted(seen_red))
        lines.extend(f"- PASSED INSTEAD of red: {i}" for i in sorted(passed_instead))
        lines.extend(f"- not run (no junit entry): {i}" for i in never_ran)
        if not (seen_red or passed_instead or never_ran):
            lines.append("- none matched")
    lines.append("")
    lines.append("CLAIMS (informational; counts per finding key):")
    for name in args.claims.split(",") if args.claims else []:
        base = os.path.join(args.results, f"claims-{name}")
        if os.path.isfile(base + ".skip"):
            lines.append(f"claims-{name}: SKIPPED (claims file not in this checkout)")
            continue
        code = parse_kv(base + ".exit").get("exit", "?")
        try:
            with open(base + ".json", encoding="utf-8") as f:
                findings = json.load(f).get("findings", {})
            counts = " ".join(f"{k}={len(findings.get(k) or [])}" for k in FINDING_KEYS)
            state = "OK" if code == "0" else "FINDINGS"
            lines.append(f"claims-{name}: {state} exit={code} {counts}")
        except (OSError, ValueError, AttributeError):
            lines.append(f"claims-{name}: NO RESULT exit={code}")
    lines.append("")
    lines.append(
        "note: secs = wall time of the slowest part; the shards ran in parallel. "
        "PASS = 0 failed and 0 errors outside EXPECTED, a pytest exit of 0 or 1, and a junit file."
    )
    return "\n".join(lines) + "\n", all_ok


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    sp = sub.add_parser("split")
    sp.add_argument("--root", required=True, help="plugins/truth-loop directory")
    sp.add_argument("--n", type=int, required=True)
    sp.add_argument("--index", type=int, required=True, help="1-based")
    sp.add_argument("--group", choices=("rest", "trail", "glue"), default="rest", help="which test files to split")
    sp.add_argument("--durations", help="JSON of measured seconds per file; pack by seconds instead of test count")
    dp = sub.add_parser("durations-from")
    dp.add_argument("--results", required=True, help="folder holding the shard junit files")
    dp.add_argument("--run", required=True, help="run id the junit files came from (goes into the file)")
    dp.add_argument("--estimated", help="file of node ids that never ran, one per line, optional =seconds")
    dp.add_argument("--old", help="old durations file: its entries for files the run never reached carry over")
    dp.add_argument("--out", required=True)
    ep = sub.add_parser("expected-from")
    ep.add_argument("--results", required=True, help="folder holding the shard junit files")
    ep.add_argument("--pattern", default="red today by design")
    ep.add_argument("--tip", required=True)
    ep.add_argument("--run", required=True, help="run id the junit files came from")
    ep.add_argument("--root", help="plugins/truth-loop checkout, to map short classnames")
    ep.add_argument("--note", action="append", help="extra header line (repeatable)")
    ep.add_argument("--out", required=True)
    rp = sub.add_parser("report")
    rp.add_argument("--results", required=True)
    rp.add_argument("--tip", required=True)
    rp.add_argument("--shards", required=True, help="comma list, e.g. trail,vtrace,glue,rest-1,rest-2")
    rp.add_argument("--expected", help="file of expected-red node ids")
    rp.add_argument("--expected-label", help="name to print for the list used")
    rp.add_argument("--claims", default="trail,vtrace", help="comma list of claims check names")
    rp.add_argument("--partial", action="store_true",
                    help="only some shards ran (workflow input `only`): verdict PARTIAL-PASS / PARTIAL-FAIL, never PASS")
    rp.add_argument("--out", required=True)
    args = ap.parse_args(argv)

    if args.cmd == "expected-from":
        return run_expected_from(args)
    if args.cmd == "split":
        durations = load_durations(args.durations) if args.durations else None
        items = load_item_durations(args.durations) if args.durations else None
        print("\n".join(split_files(args.root, args.n, args.index, args.group, durations, items)))
        return 0
    if args.cmd == "durations-from":
        est = open(args.estimated, encoding="utf-8").read().splitlines() if args.estimated else []
        old = None
        keep = {}
        if args.old:
            with open(args.old, encoding="utf-8") as f:
                prev = json.load(f)
            old = prev.get("files", {})
            keep = {k: prev[k] for k in ("worker_ratio", "worker_ratio_note") if k in prev}
        out = durations_from(args.results, args.run, est, old)
        about = (
            f"Seconds of pytest time per test file (sum of junit testcase times) and, for each file above {SPLIT_ABOVE:g} s, "
            f"per test ('items'), from verify-shards run {args.run}. Paths are relative to plugins/truth-loop. "
            "estimated=true: the file has tests that never ran in that run (their shard hit the 540 s kill, no junit), "
            "so those tests carry the mean of the file's measured tests (estimated_items counts them; a test whose same-named "
            "siblings in other files measured ~0.001 s keeps that), or the file collects no test (1 s). "
            "Refresh with: verify_report.py durations-from.")
        doc = {"about": about, **keep, **out}
        with open(args.out, "w", encoding="utf-8") as f:
            json.dump(doc, f, indent=1)
            f.write("\n")
        print(f"wrote {len(out['files'])} files, {sum(len(v) for v in out['items'].values())} per-test entries to {args.out}")
        return 0
    if not re.fullmatch(r"[0-9a-f]{40}", args.tip):
        print("bad tip: need a full 40-char lowercase SHA", file=sys.stderr)
        return 2
    if args.expected and not os.path.isfile(args.expected):
        print("expected file not found", file=sys.stderr)
        return 2
    text, ok = build_report(args)
    with open(args.out, "w", encoding="utf-8") as f:
        f.write(text)
    sys.stdout.write(text)
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
