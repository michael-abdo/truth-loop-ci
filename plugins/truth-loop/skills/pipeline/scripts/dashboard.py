#!/usr/bin/env python3
"""dashboard.py — renders the build dashboard's data block from the ledger record and rewrites only that region
of a committed page.

  python3 -I skills/pipeline/scripts/dashboard.py --repo <dir> --page <path> [--slug <slug> ...]
                                                  [--check | --lint | --emit-stripped]

Write mode (no mode flag) replays <repo>/.truth/ledger.jsonl in memory, renders the data block and replaces the
data region of the page, the bytes between the one pair of marker comments. --check proves the page is current,
--lint checks the page's shapes against the design docs, --emit-stripped writes the strip of the page (the page
with its data region replaced by one newline) to <repo>/.truth/dashboard-lint/page-stripped.html.

Spec: docs/specs/build-dashboard-spec.md (R-DASH-01 to R-DASH-14). Claims: docs/specs/build-dashboard-claims.md.
Stdout holds one JSON line on exit 0 and exit 1. Exit 2 = a refusal or a fault: stdout empty, one stderr line,
nothing created, changed or removed (one exception: an I/O error inside --emit-stripped after its checks passed
may leave the ignore line it wrote). The script reads the ledger lines, the project config and the files the rows
name, and nothing else: no ledger.db, no clock, no environment variable, no network.
"""
import sys

sys.dont_write_bytecode = True
import datetime
import hashlib
import json
import os
import re
import stat
import tempfile
import tomllib
from html.parser import HTMLParser

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import pipeline_config  # noqa: E402

SCHEMA = "truth-build-dashboard/1"
BEGIN = b"<!-- build-dashboard:data:begin -->"
END = b"<!-- build-dashboard:data:end -->"
REGION_OPEN = b'\n<script type="application/json" id="build-data">'
REGION_CLOSE = b"</script>\n"
COPY = ".truth/dashboard-lint/page-stripped.html"
USAGE = ("usage: dashboard.py --repo <dir> --page <path> [--slug <slug> ...] [--check | --lint | --emit-stripped]"
         " (help is on stderr and nothing was checked)")
INT64 = 2 ** 63
MAX_AGE_SECONDS = 86400
TIME_FORMAT = "%Y-%m-%dT%H:%M:%S"

PHASES = ("design-signoff", "spec", "spec-inspection", "dashboard-match", "claim", "test", "review", "handoff",
          "build", "infra-proof", "codebase", "staging", "mike-test", "demo", "dashboard-lint", "trail")
RING_OF = {"claim": 0, "test": 0, "review": 0, "handoff": 0, "build": 0, "infra-proof": 0, "codebase": 0,
           "spec": 1, "spec-inspection": 1, "dashboard-match": 1, "staging": 1, "dashboard-lint": 1,
           "mike-test": 2, "design-signoff": 3, "demo": 3, "trail": 3}
GATE_PHASES = tuple(p for p in PHASES if p not in ("design-signoff", "infra-proof", "demo"))
RINGS = ("0", "1", "2", "3")
STATE = {"green": "passed", "amber": "stale", "red": "failed", "grey": "not run"}

KINDS = ("artifact", "gate", "link", "item", "signoff")
COLUMNS = {
    "artifact": ("id", "slug", "kind", "path", "sha256", "stage", "commit_sha", "at"),
    "gate": ("id", "slug", "stage", "checker", "status", "input_hash", "inputs", "report", "model", "at"),
    "link": ("id", "slug", "from_kind", "from_id", "to_kind", "to_id", "pin", "at"),
    "item": ("id", "slug", "gate_id", "text", "status", "closed_by", "at"),
    "signoff": ("id", "slug", "element_id", "owner", "decision_id", "verdict", "at"),
}
STRING_FIELDS = {
    "gate": ("slug", "stage", "checker", "status", "input_hash", "at"),
    "signoff": ("slug", "element_id", "decision_id", "verdict", "at"),
    "link": ("slug", "from_kind", "from_id", "at"),
    "item": ("status", "at"),
}


class Refuse(Exception):
    """A usage refusal or a fault: exit 2, one stderr line, nothing changed."""


# ---- command line ---------------------------------------------------------------------------------------
KNOWN_FLAGS = ("--repo", "--page", "--slug", "--check", "--lint", "--emit-stripped", "-h", "--help")


def parse_args(argv):
    if any(a in ("-h", "--help") for a in argv):
        raise Refuse(USAGE)
    got = {"--repo": None, "--page": None}
    slugs = []
    mode = None
    i = 0
    while i < len(argv):
        a = argv[i]
        if a in ("--repo", "--page", "--slug"):
            if i + 1 >= len(argv) or argv[i + 1] in KNOWN_FLAGS:
                raise Refuse(f"dashboard.py: {a} needs a value")
            v = argv[i + 1]
            i += 2
            if a == "--slug":
                if re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._-]*", v) is None:
                    raise Refuse("dashboard.py: --slug must match [A-Za-z0-9][A-Za-z0-9._-]*")
                if v not in slugs:
                    slugs.append(v)
            else:
                if got[a] is not None:
                    raise Refuse(f"dashboard.py: {a} given twice")
                got[a] = v
        elif a in ("--check", "--lint", "--emit-stripped"):
            if mode is not None:
                raise Refuse("dashboard.py: at most one mode flag, given once")
            mode = a
            i += 1
        elif a.startswith("-"):
            raise Refuse("dashboard.py: unknown flag")
        else:
            raise Refuse("dashboard.py: unexpected bare argument")
    if got["--repo"] is None or got["--page"] is None:
        raise Refuse("dashboard.py: --repo and --page are required")
    if slugs and mode in ("--lint", "--emit-stripped"):
        raise Refuse("dashboard.py: --slug belongs to write mode and --check only")
    return {"repo": got["--repo"], "page": got["--page"], "slugs": slugs, "mode": mode}


def inside(path, folder):
    prefix = folder if folder.endswith(os.sep) else folder + os.sep
    return path == folder or path.startswith(prefix)


def resolve_page(repo_arg, page_arg):
    """(realpath of the repo, realpath of the page), or a usage refusal."""
    if not os.path.isdir(repo_arg):
        raise Refuse("dashboard.py: --repo is not an existing directory")
    try:
        root = os.path.realpath(repo_arg)
        page = os.path.realpath(os.path.join(root, page_arg))
    except (OSError, ValueError):
        raise Refuse("dashboard.py: --page cannot be resolved")
    if not inside(page, root) or page == root:
        raise Refuse("dashboard.py: --page must lie inside the repo")
    if inside(page, os.path.join(root, ".truth")):
        raise Refuse("dashboard.py: --page must not lie inside .truth")
    if os.path.isdir(page):
        raise Refuse("dashboard.py: --page names a directory")
    return root, page


# ---- the page: marker pair, region, strip ---------------------------------------------------------------
def read_page(path):
    try:
        st = os.stat(path)
    except OSError:
        raise Refuse("dashboard.py: the page does not exist or cannot be read")
    if not stat.S_ISREG(st.st_mode):
        raise Refuse("dashboard.py: the page is not a regular file")
    try:
        with open(path, "rb") as f:
            return f.read()
    except OSError:
        raise Refuse("dashboard.py: the page cannot be read")


def marker_span(data):
    """(end of the begin marker, start of the end marker) when the page holds exactly one pair in order, else None."""
    if data.count(BEGIN) != 1 or data.count(END) != 1:
        return None
    b = data.index(BEGIN) + len(BEGIN)
    e = data.index(END)
    if e < b:
        return None
    return b, e


def need_span(data):
    span = marker_span(data)
    if span is None:
        raise Refuse("dashboard.py: the page needs exactly one begin marker and one end marker, in order")
    return span


def strip_of(data, span):
    return data[:span[0]] + b"\n" + data[span[1]:]


def put(path, data):
    """Write the file by a temporary file in its folder and a rename; keep the old permission bits."""
    folder = os.path.dirname(path)
    try:
        old = os.stat(path)
    except FileNotFoundError:
        old = None
    fd, tmp = tempfile.mkstemp(dir=folder, prefix=".dashboard-", suffix=".tmp")
    try:
        if old is not None:
            os.chmod(tmp, stat.S_IMODE(old.st_mode))
        else:
            os.close(fd)
            os.unlink(tmp)
            fd = os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o666)
        with os.fdopen(fd, "wb") as f:
            f.write(data)
            f.flush()
            os.fsync(f.fileno())
        os.replace(tmp, path)
    except OSError:
        try:
            os.unlink(tmp)
        except OSError:
            pass
        raise Refuse("dashboard.py: a file could not be written")


# ---- the ledger replay (pure Python; mirrors gate_phase.line_fault and replay_record) -------------------
def plain(v):
    return not isinstance(v, (list, dict))


def line_fault(rec):
    if not isinstance(rec, dict):
        return "not a JSON object"
    if "op" not in rec:
        return "no op"
    op = rec["op"]
    if not isinstance(op, str) or (op not in KINDS and op != "item_close"):
        return "op is neither a row kind nor item_close"
    if "id" not in rec:
        return "no id"
    ident = rec["id"]
    if type(ident) is not int:
        return "id is not an integer"
    if not -INT64 <= ident < INT64:
        return "id is outside the signed 64-bit range"
    if not all(plain(v) for v in rec.values()):
        return "a value is a list or an object"
    if op == "item_close":
        if "closed_by" not in rec:
            return "item_close has no closed_by"
        return None
    unknown = [k for k in rec if k != "op" and k not in COLUMNS[op]]
    if unknown:
        return f"{unknown[0]} is no column of {op}"
    return None


def bindable(v):
    if type(v) is int:
        return -INT64 <= v < INT64
    if isinstance(v, str):
        try:
            v.encode("utf-8")
        except UnicodeError:
            return False
    return True


def field_fault(op, rec):
    for name in STRING_FIELDS.get(op, ()):
        if name not in rec or rec[name] is None:
            return f"{op} row has no {name}"
        if not isinstance(rec[name], str):
            return f"{op} {name} is not a string"
    if op in STRING_FIELDS and rec.get("at") == "":
        return f"{op} row has an empty at"
    if op == "gate" and rec["status"] not in ("pass", "fail"):
        return "gate status is neither pass nor fail"
    if op == "signoff" and rec["verdict"] not in ("yes", "no"):
        return "signoff verdict is neither yes nor no"
    if op == "item":
        g = rec.get("gate_id")
        if g is None:
            return "item row has no gate_id"
        if type(g) is not int:
            return "item gate_id is not an integer"
    return None


def replay(path):
    """Replay the record in memory. Returns (rows by kind in file order, ledger_time or None)."""
    try:
        with open(path, "rb") as f:
            data = f.read()
    except OSError:
        raise Refuse("dashboard.py: .truth/ledger.jsonl is missing or cannot be read")
    lines = data.split(b"\n")
    unfinished = bool(data) and not data.endswith(b"\n")
    if not unfinished:
        lines.pop()
    rows = {k: [] for k in KINDS}
    seen = {k: set() for k in KINDS}
    items = {}
    times = []
    for n, raw in enumerate(lines, 1):
        try:
            text = raw.decode("utf-8")
        except UnicodeDecodeError:
            raise Refuse(f"dashboard.py: ledger line {n}: not valid UTF-8")
        if not text.strip():
            continue
        try:
            rec = json.loads(text)
        except (ValueError, RecursionError):
            raise Refuse(f"dashboard.py: ledger line {n}: not JSON")
        why = line_fault(rec)
        if why:
            raise Refuse(f"dashboard.py: ledger line {n}: {why}")
        op, ident = rec["op"], rec["id"]
        if op != "item_close":
            if ident in seen[op]:
                raise Refuse(f"dashboard.py: ledger line {n}: duplicate {op} id {ident}")
            seen[op].add(ident)
            row = {c: rec.get(c) for c in COLUMNS[op]}
            if not all(bindable(v) for v in row.values()):
                raise Refuse(f"dashboard.py: ledger line {n}: a value cannot be stored")
            why = field_fault(op, row)
            if why:
                raise Refuse(f"dashboard.py: ledger line {n}: {why}")
            rows[op].append(row)
            if op == "item":
                items[ident] = row
        else:
            if not bindable(rec["closed_by"]):
                raise Refuse(f"dashboard.py: ledger line {n}: a value cannot be stored")
            if ident in items:
                items[ident]["status"] = "closed"
                items[ident]["closed_by"] = rec["closed_by"]
        at = rec.get("at")
        if isinstance(at, str):
            times.append(at)
    if unfinished:
        raise Refuse(f"dashboard.py: ledger line {len(lines)}: no final newline")
    return rows, (max(times) if times else None)


# ---- chips ----------------------------------------------------------------------------------------------
def worst(colors):
    cs = set(colors)
    if "red" in cs:
        return "red"
    if "amber" in cs:
        return "amber"
    if "green" in cs and "grey" in cs:
        return "amber"
    if "green" in cs:
        return "green"
    return "grey"


def chip(color, reason=None, text=None):
    if text is None:
        text = STATE[color] if reason is None else f"{STATE[color]}: {reason}"
    return {"color": color, "state": STATE[color], "reason": reason, "text": text}


def digest_hex(data):
    return hashlib.sha256(data).hexdigest()


class Context:
    def __init__(self, root, rows, ledger_time, strip_sha):
        self.root = root
        self.rows = rows
        self.ledger_time = ledger_time
        self.strip_sha = strip_sha
        self.gates = {}
        for g in rows["gate"]:
            self.gates.setdefault((g["slug"], g["stage"]), []).append(g)
        self.signoffs = {}
        for s in rows["signoff"]:
            self.signoffs.setdefault(s["element_id"], []).append(s)
        self.file_cache = {}
        self.config = False

    def latest(self, slug, stage):
        c = self.gates.get((slug, stage))
        return max(c, key=lambda g: g["id"]) if c else None

    def runners(self):
        """The config's runners table, or None when the config is not readable."""
        if self.config is False:
            self.config = load_runners(self.root)
        return self.config


def load_runners(root):
    path = os.path.join(root, ".truth", "pipeline.toml")
    try:
        st = os.stat(path)
        if not stat.S_ISREG(st.st_mode):
            return None
        with open(path, "rb") as f:
            cfg = tomllib.loads(f.read().decode("utf-8"))
    except (OSError, ValueError, RecursionError):
        return None
    runners = cfg.get("runners")
    return runners if isinstance(runners, dict) else None


def parse_inputs(raw):
    """The stored inputs as a list of (path, sha256), or None when they do not parse."""
    if not isinstance(raw, str):
        return None
    try:
        val = json.loads(raw)
    except (ValueError, RecursionError):
        return None
    if not isinstance(val, list) or not val:
        return None
    out = []
    for e in val:
        if not isinstance(e, dict) or not isinstance(e.get("path"), str) or not isinstance(e.get("sha256"), str):
            return None
        out.append((e["path"], e["sha256"]))
    return out


def input_reason(ctx, stage, row):
    """The first of reasons 1 to 6 of R-DASH-04 for a passing row, or None."""
    stored = parse_inputs(row["inputs"])
    if stored is None:
        return "inputs not parsed"
    lint = stage == "dashboard-lint"
    if lint and COPY not in {p for p, _ in stored}:
        return "inputs not parsed"
    by_path = {}
    for p, sha in stored:
        by_path.setdefault(p, []).append(sha)
    current = {}
    for p in sorted(by_path):
        if lint and p == COPY:
            if ctx.strip_sha is None:
                return f"input unreadable {p}"
            sha = ctx.strip_sha
        else:
            if p.startswith("/") or os.path.isabs(p) or ".." in p.split("/"):
                return "input outside repo"
            full = os.path.join(ctx.root, p)
            try:
                real = os.path.realpath(full)
            except (OSError, ValueError):
                real = full
            if not inside(real, ctx.root):
                return "input outside repo"
            if not os.path.isfile(full):
                return f"input missing {p}"
            if full in ctx.file_cache:
                sha = ctx.file_cache[full]
            else:
                try:
                    with open(full, "rb") as f:
                        sha = digest_hex(f.read())
                except OSError:
                    sha = None
                ctx.file_cache[full] = sha
            if sha is None:
                return f"input unreadable {p}"
        current[p] = sha
        if any(s != sha for s in by_path[p]):
            return f"input changed {p}"
    joined = "\n".join(f"{p} {current[p]}" for p in sorted(current))
    if digest_hex(joined.encode("utf-8", "surrogatepass")) != row["input_hash"]:
        return "input hash differs"
    return None


def age_of(ctx, row):
    try:
        then = datetime.datetime.strptime(row["at"], TIME_FORMAT)
        now = datetime.datetime.strptime(ctx.ledger_time, TIME_FORMAT)
    except (ValueError, TypeError):
        return None
    return (now - then).total_seconds()


def gate_chip(ctx, slug, stage):
    row = ctx.latest(slug, stage)
    if row is None:
        if stage == "dashboard-match":
            return chip("grey", text="skipped or not run")
        return chip("grey")
    if row["status"] == "fail":
        return chip("red")
    reason = input_reason(ctx, stage, row)
    if reason is None:
        n = sum(1 for i in ctx.rows["item"] if i["gate_id"] == row["id"] and i["status"] == "open")
        if n:
            reason = f"open findings {n}"
    if reason is None and stage == "spec-inspection":
        model = row["model"]
        if row["checker"] != "inspection" or not (isinstance(model, str) and model.strip()):
            reason = "not an inspection row"
    age = None
    if reason is None and stage == "dashboard-match":
        age = age_of(ctx, row)
        if age is None:
            reason = "age unknown"
        elif age > MAX_AGE_SECONDS:
            reason = "older than 24 h"
    if reason is not None:
        return chip("amber", reason)
    if stage == "dashboard-match":
        return chip("green", text=f"passed, {int(age // 3600)} h old")
    return chip("green")


def element_ids(ctx, slug):
    return sorted({l["from_id"] for l in ctx.rows["link"] if l["slug"] == slug and l["from_kind"] == "element"})


def latest_signoff(ctx, element, demo):
    c = [s for s in ctx.signoffs.get(element, []) if s["decision_id"].startswith("DEMO-") == demo]
    return max(c, key=lambda s: s["id"]) if c else None


def signoff_chip(ctx, slug, demo):
    els = element_ids(ctx, slug)
    if not els:
        return chip("grey")
    verdicts = []
    for e in els:
        s = latest_signoff(ctx, e, demo)
        verdicts.append(None if s is None else s["verdict"])
    if "no" in verdicts:
        return chip("red")
    if None in verdicts:
        return chip("grey")
    return chip("green")


PROOF_REASON = {"missing": "proof missing", "stale": "proof stale", "open": "proof has open findings",
                "unknown": "proof unread"}


def infra_chip(ctx, slug):
    rows = [g for (s, st), c in ctx.gates.items() if s == slug and st.startswith("infra:") for g in c]
    if not rows:
        return chip("grey")
    latest = {}
    for g in rows:
        k = (g["stage"], g["checker"])
        if k not in latest or g["id"] > latest[k]["id"]:
            latest[k] = g
    runners = ctx.runners()
    red = False
    ambers = []  # (runner, rank, proof, reason)
    if runners is None:
        if any(g["status"] == "fail" for g in latest.values()):
            return chip("red")
        return chip("amber", "no config", text="stale: no config")
    gate_rows = [dict(g) for g in ctx.rows["gate"]]
    item_rows = [dict(i) for i in ctx.rows["item"]]
    for name in sorted(runners):
        tbl = runners[name]
        if not isinstance(tbl, dict):
            # an entry that is no table has no kind and no info: never proven, evaluate_runner never called
            # (C-DASH-29, C-DASH-30: runner-level proof unread)
            ambers.append((name, 0, "", "proof unread"))
            continue
        if tbl.get("kind") == "local":
            continue
        try:
            info = pipeline_config.evaluate_runner(ctx.root, name, tbl, [], slug, gate_rows, item_rows,
                                                   pipeline_config.Collector())
            proofs = info["proofs"]
            proven = info["proven"]
            verdicts = [(proof, proofs[proof].get("verdict")) for proof in sorted(proofs)]
        except Exception:
            # fail closed: a runner whose info cannot be evaluated or read reads as unproven, never green
            # (C-DASH-29 (3): proven not true never leaves it green; C-DASH-30: proof unread)
            verdicts, proven = [], False
        flagged = False
        for proof, verdict in verdicts:
            if verdict == "pass":
                continue
            flagged = True
            if verdict == "failed":
                red = True
            else:
                ambers.append((name, 1, proof, PROOF_REASON.get(verdict, "proof unread")))
        if proven is not True and not flagged:
            ambers.append((name, 0, "", "proof unread"))
    stage_runners = {}
    for (stage, checker), g in latest.items():
        stage_runners.setdefault(stage[len("infra:"):], []).append((checker, g))
    for rname, entries in stage_runners.items():
        if rname in runners:
            tbl = runners[rname] if isinstance(runners[rname], dict) else {}
            listed = tbl.get("proof")
            # listed(n) = set(proof(n)) only for a list of strings, else empty (C-DASH-31)
            listed = set(listed) if isinstance(listed, list) and all(isinstance(c, str) for c in listed) else set()
            for checker, g in entries:
                if checker not in listed and g["status"] == "fail":
                    red = True
        elif any(g["status"] == "fail" for _, g in entries):
            red = True
        else:
            ambers.append((rname, 0, "", "runner not in config"))
    if red:
        return chip("red")
    if ambers:
        runner, rank, proof, reason = min(ambers)
        where = f"{runner}/{proof}" if rank else runner
        return chip("amber", reason, text=f"stale: {reason} ({where})")
    return chip("green")


def slug_phases(ctx, slug):
    out = {}
    for p in PHASES:
        if p == "design-signoff":
            out[p] = signoff_chip(ctx, slug, False)
        elif p == "demo":
            out[p] = signoff_chip(ctx, slug, True)
        elif p == "infra-proof":
            out[p] = infra_chip(ctx, slug)
        else:
            out[p] = gate_chip(ctx, slug, p)
    return out


# ---- the data block -------------------------------------------------------------------------------------
def slugs_in_view(rows, wanted):
    if wanted:
        return sorted(set(wanted))
    seen = set()
    for kind in KINDS:
        for r in rows[kind]:
            if isinstance(r.get("slug"), str):
                seen.add(r["slug"])
    if not seen:
        raise Refuse("dashboard.py: no slug in view: name one with --slug or write a row that holds one")
    return sorted(seen)


def build_block(ctx, view):
    slugs = []
    for s in view:
        phases = slug_phases(ctx, s)
        rings = {k: worst([phases[p]["color"] for p in PHASES if str(RING_OF[p]) == k]) for k in RINGS}
        slugs.append({"slug": s, "phases": phases, "rings": rings})
    combined_phases = {p: worst([e["phases"][p]["color"] for e in slugs]) for p in PHASES}
    combined_rings = {k: worst([e["rings"][k] for e in slugs]) for k in RINGS}
    elements = {}
    for l in ctx.rows["link"]:
        if l["slug"] in view and l["from_kind"] == "element":
            s = latest_signoff(ctx, l["from_id"], False)
            elements[l["from_id"]] = "grey" if s is None else ("green" if s["verdict"] == "yes" else "red")
    other = sorted({g["stage"] for g in ctx.rows["gate"]
                    if g["slug"] in view and g["stage"] not in GATE_PHASES and not g["stage"].startswith("infra:")})
    return {"schema": SCHEMA, "ledger_time": ctx.ledger_time, "phases": list(PHASES), "slugs": slugs,
            "combined": {"phases": combined_phases, "rings": combined_rings, "elements": elements},
            "other_rows": other}


def block_text(block):
    text = json.dumps(block, sort_keys=True, separators=(",", ":"), ensure_ascii=True)
    return (text.replace("<", "\\u003c").replace(">", "\\u003e").replace("&", "\\u0026")
            .replace("\x7f", "\\u007f"))


def region_of(block):
    return REGION_OPEN + block_text(block).encode("ascii") + REGION_CLOSE


def render(root, data, span, wanted):
    """(new page bytes, block) for the page bytes `data`."""
    rows, ledger_time = replay(os.path.join(root, ".truth", "ledger.jsonl"))
    view = slugs_in_view(rows, wanted)
    strip_sha = digest_hex(strip_of(data, span))
    block = build_block(Context(root, rows, ledger_time, strip_sha), view)
    return data[:span[0]] + region_of(block) + data[span[1]:], block


# ---- --check: the first difference --------------------------------------------------------------------
def old_block(data, span):
    try:
        region = data[span[0]:span[1]].decode("utf-8")
        m = re.search(r"<script[^>]*id=\"build-data\"[^>]*>(.*?)</script>", region, re.DOTALL)
        if m is None:
            return None
        val = json.loads(m.group(1))
        return val if isinstance(val, dict) else None
    except (ValueError, RecursionError):
        return None


def first_difference(old_data, new_block):
    span = marker_span(old_data)
    old = old_block(old_data, span) if span else None
    if old is None:
        return "page differs"
    try:
        old_slugs = {e["slug"]: e for e in old["slugs"]}
        new_names = [e["slug"] for e in new_block["slugs"]]
        common = [e for e in new_block["slugs"] if e["slug"] in old_slugs]
        for e in common:
            for p in PHASES:
                a, b = old_slugs[e["slug"]]["phases"][p]["color"], e["phases"][p]["color"]
                if a != b:
                    return f"{e['slug']} {p}: {a} -> {b}"
        if [e["slug"] for e in old["slugs"]] != new_names:
            return "slug list changed"
        for e in common:
            for p in PHASES:
                if old_slugs[e["slug"]]["phases"][p]["text"] != e["phases"][p]["text"]:
                    return "text only"
        a = {k: v for k, v in old.items() if k != "ledger_time"}
        b = {k: v for k, v in new_block.items() if k != "ledger_time"}
        if a == b and old.get("ledger_time") != new_block["ledger_time"]:
            return "time only"
    except (KeyError, TypeError, AttributeError):
        pass
    return "page differs"


# ---- --lint ---------------------------------------------------------------------------------------------
class Shapes(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.found = {"data-phase": set(), "data-ring": set(), "data-element": set()}

    def handle_starttag(self, tag, attrs):
        for name, value in attrs:
            if name in self.found:
                self.found[name].add("" if value is None else value)


def design_ids(root):
    folder = os.path.join(root, "docs", "design")
    try:
        names = sorted(n for n in os.listdir(folder) if n.endswith(".md") and os.path.isfile(os.path.join(folder, n)))
    except OSError:
        names = []
    ids = set()
    for n in names:
        try:
            with open(os.path.join(folder, n), "rb") as f:
                text = f.read().decode("utf-8")
        except (OSError, UnicodeDecodeError):
            raise Refuse("dashboard.py: a design doc cannot be read as UTF-8")
        fenced = False
        for line in text.split("\n"):
            head = line.lstrip()
            if head.startswith("```") or head.startswith("~~~"):
                fenced = not fenced
                continue
            if fenced or not line.startswith("#### "):
                continue
            m = re.match(r"([A-Z][A-Z0-9]*(?:-[A-Z0-9]+)+) · ", line[5:])
            if m:
                ids.add(m.group(1))
    return names, ids


def lint_faults(root, data):
    try:
        text = data.decode("utf-8")
    except UnicodeDecodeError:
        raise Refuse("dashboard.py: the page is not valid UTF-8")
    names, ids = design_ids(root)
    parser = Shapes()
    try:
        parser.feed(text)
        parser.close()
    except Exception:
        raise Refuse("dashboard.py: the page cannot be parsed")
    found = parser.found
    faults = []
    if marker_span(data) is None:
        faults.append("dashboard-lint: markers: need exactly one begin and one end marker, in order")
    if not found["data-phase"]:
        faults.append("dashboard-lint: no data-phase shape")
    for v in sorted(found["data-phase"]):
        if v not in PHASES:
            faults.append(f'dashboard-lint: data-phase "{v}" names no phase')
    for v in sorted(found["data-ring"]):
        if v not in RINGS:
            faults.append(f'dashboard-lint: data-ring "{v}" is not 0, 1, 2 or 3')
    for v in sorted(found["data-element"]):
        if v not in ids:
            faults.append(f'dashboard-lint: data-element "{v}" names no design element')
    for i in sorted(ids):
        if i not in found["data-element"]:
            faults.append(f"dashboard-lint: element {i} has no shape")
    if not names:
        faults.append("dashboard-lint: no design docs under docs/design")
    return faults


# ---- --emit-stripped ------------------------------------------------------------------------------------
def read_regular(path, what):
    """The bytes of a regular file, None when absent; a folder, pipe or other kind never blocks and gives Refuse."""
    try:
        fd = os.open(path, os.O_RDONLY | getattr(os, "O_NONBLOCK", 0))
    except FileNotFoundError:
        return None
    except OSError:
        raise Refuse(f"dashboard.py: {what} cannot be read")
    try:
        if not stat.S_ISREG(os.fstat(fd).st_mode):
            raise Refuse(f"dashboard.py: {what} is not a regular file")
        with os.fdopen(fd, "rb", closefd=False) as f:
            return f.read()
    except OSError:
        raise Refuse(f"dashboard.py: {what} cannot be read")
    finally:
        os.close(fd)


def real_folder(path):
    """True when the path itself is a folder, not a link to one (nothing gets written through a link)."""
    try:
        return stat.S_ISDIR(os.lstat(path).st_mode)
    except OSError:
        return False


def emit_stripped(root, strip):
    truth = os.path.join(root, ".truth")
    if not real_folder(truth):
        raise Refuse("dashboard.py: .truth is not a directory")
    ignore = os.path.join(truth, ".gitignore")
    old = read_regular(ignore, ".truth/.gitignore")
    if old is None:
        put(ignore, b"ledger.db\ndashboard-lint/\n")
    elif b"dashboard-lint/" not in old.split(b"\n"):
        sep = b"" if (not old or old.endswith(b"\n")) else b"\n"
        put(ignore, old + sep + b"dashboard-lint/\n")
    folder = os.path.join(truth, "dashboard-lint")
    try:
        os.makedirs(folder, exist_ok=True)
    except OSError:
        raise Refuse("dashboard.py: .truth/dashboard-lint cannot be made")
    if not real_folder(folder):
        raise Refuse("dashboard.py: .truth/dashboard-lint is not a directory")
    copy = os.path.join(folder, "page-stripped.html")
    have = read_regular(copy, "the copy")
    if have == strip:
        return False
    put(copy, strip)
    return True


# ---- main -----------------------------------------------------------------------------------------------
def say(obj):
    sys.stdout.write(json.dumps(obj) + "\n")
    sys.stdout.flush()


def err(msg):
    line = str(msg).replace("\n", " ")
    sys.stderr.buffer.write((line + "\n").encode("utf-8", "replace"))
    sys.stderr.buffer.flush()


def run(argv):
    opts = parse_args(argv)
    root, page = resolve_page(opts["repo"], opts["page"])
    typed = opts["page"]
    mode = opts["mode"]
    if mode == "--lint":
        data = read_page(page)
        faults = lint_faults(root, data)
        if faults:
            sys.stderr.buffer.write(("\n".join(faults) + "\n").encode("utf-8", "replace"))
            sys.stderr.buffer.flush()
        say({"ok": not faults, "page": typed, "faults": len(faults)})
        return 1 if faults else 0
    if mode == "--emit-stripped":
        data = read_page(page)
        span = need_span(data)
        changed = emit_stripped(root, strip_of(data, span))
        say({"ok": True, "out": COPY, "changed": changed})
        return 0
    data = read_page(page)
    span = need_span(data)
    new, block = render(root, data, span, opts["slugs"])
    if mode == "--check":
        if new == data:
            say({"ok": True, "out": typed, "changed": False})
            return 0
        err(first_difference(data, block))
        say({"ok": False, "out": typed, "changed": True})
        return 1
    if new == data:
        say({"ok": True, "out": typed, "changed": False})
        return 0
    put(page, new)
    say({"ok": True, "out": typed, "changed": True})
    return 0


def main(argv):
    try:
        return run(argv)
    except Refuse as e:
        err(e)
        return 2
    except Exception as e:
        err(f"dashboard.py: unexpected fault: {type(e).__name__}")
        return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
