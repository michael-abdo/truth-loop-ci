#!/usr/bin/env python3
"""Plan job of verify-shards.yml: turn the `only` input into the shard matrix. Standard library only, offline.

  plan_shards.py --only ""                 all 20 shards (the full run)
  plan_shards.py --only "trail-2,glue-1"   just those shards
Prints one JSON line {"matrix": [{"name": ...}, ...], "shards": "a,b,...", "partial": bool, "count": N, "of": 20}.
  matrix  the shard job's include list, in the order the workflow always used (trail, rest, glue)
  shards  the report job's --shards list, in the report order it always used (trail, glue, rest)
Exit 1 with a message on stderr for an unknown shard name or an empty result. Never filters by `if:` (a job-level
`if:` cannot read the matrix context), so the job simply never starts for a shard that is not named.
"""
import argparse
import json
import sys

COUNTS = (("trail", 5), ("glue", 2), ("rest", 13))  # report order; keep in step with TRAIL/GLUE/REST_SHARDS in the workflow
REPORT_ORDER = [f"{g}-{i}" for g, n in COUNTS for i in range(1, n + 1)]
MATRIX_ORDER = [n for n in REPORT_ORDER if n.startswith("trail-")] + \
               [n for n in REPORT_ORDER if n.startswith("rest-")] + \
               [n for n in REPORT_ORDER if n.startswith("glue-")]


def plan(only):
    """-> dict. Raises ValueError (message for the user) on an unknown name or an empty result."""
    named = [t.strip() for t in (only or "").split(",") if t.strip()]
    if (only or "").strip() == "":
        chosen = set(REPORT_ORDER)
    else:
        bad = sorted({t for t in named if t not in REPORT_ORDER})
        if bad:
            raise ValueError("unknown shard name(s): " + ", ".join(bad) + ". Valid: " + ", ".join(REPORT_ORDER))
        chosen = set(named)
        if not chosen:
            raise ValueError("`only` names no shard. Leave it empty for all 20, or list names like trail-2,glue-1")
    return {
        "matrix": [{"name": n} for n in MATRIX_ORDER if n in chosen],
        "shards": ",".join(n for n in REPORT_ORDER if n in chosen),
        "partial": bool((only or "").strip()),
        "count": len(chosen),
        "of": len(REPORT_ORDER),
    }


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--only", default="")
    a = ap.parse_args(argv)
    try:
        out = plan(a.only)
    except ValueError as e:
        print(f"plan refused: {e}", file=sys.stderr)
        return 1
    print(json.dumps(out))
    return 0


if __name__ == "__main__":
    sys.exit(main())
