"""ff gate v2: decide the truth-loop/v2 fast-forward from the raw junit files, never from a REPORT's words.

Why: ff_gate.py (v1) read only "trail: PASS" lines that a cloud agent wrote, and that agent also chose which
failures counted as expected. This gate re-reads every shard's junit + meta file (downloaded from the GHA run),
recomputes the verdict itself, and refuses when the report disagrees.

Usage: python3 -I ff_gate_junit.py --results DIR --expected FILE --tip SHA --shards a,b,... [--report FILE]
                                   [--min-tests N]
  DIR holds <shard>.xml + <shard>.meta, flat or one folder per shard (gh run download layout).
  FILE = the expected-red list; its "# tip:" header must name SHA.
Refuse when: a shard lacks junit or meta; a meta exit sits outside {0, 1}; exit 1 with no failure in junit; a
failure or error sits outside the expected list; an expected failure's message does not start with
"red today by design" (red for some other reason); total tests < N; the report misses the tip or its verdict
disagrees with this one.
Exit 0 = ff allowed. Exit 1 = refused (reasons printed). Exit 2 = bad input.
"""
import argparse
import glob
import os
import re
import sys
import xml.etree.ElementTree as ET

MARK = "red today by design"


def find(results, shard, ext):
    hits = glob.glob(os.path.join(results, f"{shard}.{ext}")) + \
        glob.glob(os.path.join(results, "*", f"{shard}.{ext}"))
    return hits[0] if len(hits) == 1 else None


def key_of(node):
    """expected-list node id path/to/test_x.py::Class::test[p] -> (dotted path parts, test name)."""
    path, _, rest = node.partition("::")
    parts = rest.split("::")
    dotted = path[:-3].replace("/", ".") if path.endswith(".py") else path.replace("/", ".")
    return ".".join([dotted] + parts[:-1]), parts[-1]


def matches(exp, classname, name):
    for ecls, ename in exp:
        if ename == name and (ecls == classname or ecls.endswith("." + classname) or classname.endswith("." + ecls)):
            return True
    return False


def main(argv):
    ap = argparse.ArgumentParser()
    ap.add_argument("--results", required=True)
    ap.add_argument("--expected", required=True)
    ap.add_argument("--tip", required=True)
    ap.add_argument("--shards", required=True)
    ap.add_argument("--report")
    ap.add_argument("--min-tests", type=int, default=1)
    a = ap.parse_args(argv)
    if not re.fullmatch(r"[0-9a-f]{40}", a.tip):
        print("bad input: tip must be a full 40-hex sha")
        return 2
    try:
        lines = open(a.expected, encoding="utf-8").read().splitlines()
    except OSError as e:
        print(f"bad input: expected list unreadable ({e.__class__.__name__})")
        return 2
    bad = []
    if f"# tip: {a.tip}" not in lines:
        bad.append("expected list names another tip")
    exp = [key_of(s.strip()) for s in lines if s.strip() and not s.startswith("#")]
    total = seen_red = 0
    passed_instead = []
    for shard in [s for s in a.shards.split(",") if s]:
        xml, meta = find(a.results, shard, "xml"), find(a.results, shard, "meta")
        if not xml or not meta:
            bad.append(f"{shard}: no junit or meta")
            continue
        kv = dict(ln.strip().split("=", 1) for ln in open(meta, encoding="utf-8") if "=" in ln)
        code = kv.get("exit", "?")
        if code not in ("0", "1"):
            bad.append(f"{shard}: exit {code}")
        fails = 0
        for tc in ET.parse(xml).getroot().iter("testcase"):
            cls, name = tc.get("classname") or "", tc.get("name") or ""
            if not cls and not name:
                continue
            total += 1
            red = tc.find("failure") if tc.find("failure") is not None else tc.find("error")
            listed = matches(exp, cls, name)
            if red is None:
                if listed and tc.find("skipped") is None:
                    passed_instead.append(f"{cls}::{name}")
                continue
            fails += 1
            msg = (red.get("message") or "").strip()
            if not listed:
                bad.append(f"{shard}: red outside list {cls}::{name}")
            elif not msg.startswith(MARK) and MARK not in msg[:200]:
                bad.append(f"{shard}: listed but red for another reason {cls}::{name}")
            else:
                seen_red += 1
        if code == "1" and fails == 0:
            bad.append(f"{shard}: exit 1 with no failure in junit")
    if total < a.min_tests:
        bad.append(f"only {total} tests (< {a.min_tests})")
    mine = "FAIL" if bad else "PASS"
    if a.report:
        text = open(a.report, encoding="utf-8").read()
        rv = re.findall(r"^verdict:\s*(\S+)", text, flags=re.M)
        if a.tip not in text:
            bad.append("report does not name the tip")
        if rv != [mine]:
            bad.append(f"report verdict {rv} disagrees with junit verdict {mine}")
    print(f"tests {total} · expected red seen {seen_red} · passed instead {len(passed_instead)} · problems {len(bad)}")
    for b in bad[:60]:
        print("refused: " + b)
    if len(bad) > 60:
        print(f"refused: … {len(bad) - 60} more")
    if bad:
        return 1
    print("ff allowed: junit recomputed, report agrees")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
