#!/usr/bin/env python3
"""qa_check.py: the staging and owner-test checker (spec docs/specs/staging-qa-spec.md, R-STAGE-01 to R-STAGE-27).

Run as `python3 -I qa_check.py --repo R --slug S <mode> [options]`. Standard library only (plus the sibling
helpers ledger.py and spec_check.py, found beside this file). One mode per call:
  --lint  --build  --ring 1  --ring 2  --same-set  --verify-evidence  --prune

Gate modes (--lint, --ring 1, --ring 2) exit 0, 1 or 2. Exit 2 prints `no_verdict <reason>` first. Every other
line after the first line of a report is one finding, `<name> <id>`. gate_phase.py runs this script and writes
the row from the exit code; this script never writes a ledger row. It reads the ledger only by replaying a copy
of the log in a temp folder outside the repo. It writes only inside `.truth/qa/<slug>/` and `.truth/.gitignore`.
The output holds no clock value, no random value and no repo path.
"""
import hashlib
import json
import os
import re
import shutil
import sys
import tempfile
import tomllib

sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.realpath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)

SLUG_RX = re.compile(r"[A-Za-z0-9][A-Za-z0-9._-]*")
ID_RX = re.compile(r"QA-[A-Z0-9]+-[0-9]{2,}")
HEX64 = re.compile(r"[0-9a-f]{64}")
AS_RX = re.compile(r"[a-z][a-z0-9_]*")
DRIVER_RX = re.compile(r"[a-z][a-z0-9-]*")
SCHEMA_CHECKS = "truth-qa-checks/1"
SCHEMA_CONFIG = "truth-qa-config/1"
SCHEMA_BUILD = "truth-qa-build/1"
CHECK_KEYS = {"id", "element", "requirement", "spec_line_sha256", "title", "plain", "expect_text", "human_only",
              "steps", "expect"}
VERBS = {"open": {"at"}, "click": {"target"}, "type": {"target", "text"}, "read": {"target", "as"},
         "wait_for": {"target"}}
KINDS = ("equals", "contains", "matches", "visible", "absent", "count")
MODES = ("--lint", "--build", "--same-set", "--verify-evidence", "--prune")
VALUE_FLAGS = ("--repo", "--slug", "--check-file", "--spec", "--config", "--commit", "--build-read", "--adapters",
               "--ring")
EMPTY_REFUSED = ("--check-file", "--spec", "--config", "--build-read", "--adapters")
ONLY = {"--spec": ("lint",), "--commit": ("build",), "--build-read": ("build",), "--adapters": ("build",)}


class Usage(Exception):
    pass


# ---- small helpers ---------------------------------------------------------------------------------------------
def sha(data):
    return hashlib.sha256(data).hexdigest()


def short(h):
    return h[:12]


def canon_table(table):
    return json.dumps(table, sort_keys=True, separators=(",", ":"), ensure_ascii=False)


def canon_bytes(obj):
    return json.dumps(obj, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode("utf-8")


def ch_of(table):
    return sha(canon_table(table).encode("utf-8"))


def emit(lines, code):
    if lines:
        sys.stdout.write("\n".join(lines) + "\n")
    sys.stdout.flush()
    return code


def no_verdict(reason):
    return emit(["no_verdict " + reason], 2)


class Ctx:
    def __init__(self, repo, slug, check_file=None, config=None):
        self.repo = os.path.abspath(repo)
        self.real = os.path.realpath(self.repo)
        self.slug = slug
        self.cf_rel = check_file if check_file else "docs/qa/%s-checks.toml" % slug
        self.cfg_rel = config if config else ".truth/qa.toml"
        self.d = ".truth/qa/%s" % slug
        self.bj_rel = self.d + "/build.json"
        self.rj_rel = self.d + "/staging/results.json"
        self.ej_rel = self.d + "/staging/evidence.json"
        self.mt_rel = self.d + "/mike-test.jsonl"

    def full(self, rel):
        return rel if os.path.isabs(rel) else os.path.join(self.repo, rel)

    def rel_of(self, rel):
        """The path as the gate stores it: relative to the repo when it sits inside."""
        full = os.path.abspath(self.full(rel))
        if full == self.repo or full.startswith(self.repo + os.sep):
            return os.path.relpath(full, self.repo).replace(os.sep, "/")
        return rel

    def inside(self, rel):
        rp = os.path.realpath(self.full(rel))
        return rp == self.real or rp.startswith(self.real + os.sep)

    def read(self, rel):
        """Bytes of a regular file that sits inside the repo (links followed), else None."""
        if not self.inside(rel):
            return None
        full = self.full(rel)
        if not os.path.isfile(full):
            return None
        try:
            with open(full, "rb") as fp:
                return fp.read()
        except OSError:
            return None

    def read_json(self, rel):
        data = self.read(rel)
        if data is None:
            return None
        try:
            return json.loads(data.decode("utf-8"))
        except (ValueError, UnicodeDecodeError):
            return None


def parse_toml(data):
    try:
        return tomllib.loads(data.decode("utf-8")), None
    except (tomllib.TOMLDecodeError, UnicodeDecodeError, ValueError) as e:
        return None, type(e).__name__


# ---- command line ----------------------------------------------------------------------------------------------
def parse_args(argv):
    opts = {}
    modes = []
    i = 0
    while i < len(argv):
        a = argv[i]
        if a in MODES:
            modes.append(a)
            i += 1
        elif a in VALUE_FLAGS:
            if i + 1 >= len(argv) or argv[i + 1].startswith("--"):
                raise Usage("flag %s needs a value" % a)
            if a in EMPTY_REFUSED and argv[i + 1] == "":
                raise Usage("flag %s needs a value" % a)
            if a == "--ring":
                if argv[i + 1] in ("1", "2"):
                    modes.append("--ring " + argv[i + 1])
                else:
                    raise Usage("--ring takes 1 or 2")
                if "--ring" in opts:
                    raise Usage("flag --ring repeated")
                opts["--ring"] = argv[i + 1]
            else:
                if a in opts:
                    raise Usage("flag %s repeated" % a)
                opts[a] = argv[i + 1]
            i += 2
        else:
            raise Usage("unknown argument")
    if len(modes) != 1:
        raise Usage("exactly one mode is needed")
    if len(set(modes)) != len(modes):
        raise Usage("mode repeated")
    mode = modes[0]
    name = mode.replace("--", "").replace(" ", "").replace("-", "")
    for flag, allowed in ONLY.items():
        if flag in opts and name not in allowed:
            raise Usage("%s does not take %s" % (mode, flag))
    if "--slug" not in opts:
        raise Usage("--slug is needed")
    if not SLUG_RX.fullmatch(opts["--slug"]):
        raise Usage("bad slug")
    if "--repo" not in opts:
        raise Usage("--repo is needed")
    if not os.path.isdir(opts["--repo"]):
        raise Usage("repo is not a directory")
    if mode == "--build":
        c = opts.get("--commit")
        if c is None:
            raise Usage("--build needs --commit")
        if not re.fullmatch(r"[0-9a-fA-F]{7,40}", c):
            raise Usage("--commit takes 7 to 40 hex digits")
    return mode, opts


# ---- the check file --------------------------------------------------------------------------------------------
class Checks:
    """The parsed check file and its hashes, computed from the bytes on disk."""

    def __init__(self, data):
        self.data = data
        self.fh = sha(data)
        self.top, self.err = parse_toml(data)
        self.tables = []
        self.ids = []
        self.ch = {}
        if self.top is not None:
            chk = self.top.get("check", [])
            if isinstance(chk, list):
                self.tables = [t for t in chk if isinstance(t, dict)]
            for t in self.tables:
                cid = t.get("id")
                if isinstance(cid, str):
                    self.ids.append(cid)
                    self.ch.setdefault(cid, ch_of(t))


def load_checks(ctx):
    data = ctx.read(ctx.cf_rel)
    return None if data is None else Checks(data)


def gate_load(ctx):
    """(Checks, None) or (None, exit-2 reason) for the ring modes."""
    cf = load_checks(ctx)
    if cf is None:
        return None, "no_check_file"
    if cf.top is None:
        return None, "bad_check_file"
    if not cf.tables:
        return None, "zero_checks"
    return cf, None


# ---- steps and expectations (shared by lint and the config) ---------------------------------------------------
def selector_like(t):
    return t.startswith(("#", ".")) or any(x in t for x in ("[", ">", "::", "//"))


def nonblank(v):
    return isinstance(v, str) and v.strip() != ""


def step_findings(cid, steps):
    """(findings, read names) for a list of steps."""
    out = []
    reads = []
    for s in steps:
        if not isinstance(s, dict):
            out.append(("bad_step", cid))
            continue
        do = s.get("do")
        if not isinstance(do, str):
            out.append(("bad_step", cid))
            continue
        if do not in VERBS:
            out.append(("unknown_verb", cid))
            continue
        keys = VERBS[do] | {"do"}
        if set(s) != keys:
            out.append(("bad_step", cid))
            continue
        bad = False
        if do == "open":
            if not (isinstance(s["at"], str) and s["at"].startswith("/") and s["at"].strip() != ""):
                bad = True
        else:
            if not nonblank(s["target"]):
                bad = True
            elif selector_like(s["target"]):
                out.append(("selector_target", cid))
        if do == "type" and not isinstance(s["text"], str):
            bad = True
        if do == "read":
            a = s["as"]
            if not (isinstance(a, str) and AS_RX.fullmatch(a)):
                bad = True
            elif a in reads:
                bad = True
            else:
                reads.append(a)
        if bad:
            out.append(("bad_step", cid))
    return out, reads


def expect_findings(cid, exp, reads):
    if not isinstance(exp, dict):
        return [("bad_expect", cid)]
    kind = exp.get("kind")
    if not isinstance(kind, str) or kind not in KINDS:
        return [("unknown_kind", cid)]
    keys = {"kind", "read"} if kind in ("visible", "absent") else {"kind", "read", "value"}
    if set(exp) != keys:
        return [("bad_expect", cid)]
    if not (isinstance(exp["read"], str) and exp["read"] in reads):
        return [("bad_expect", cid)]
    if "value" in exp:
        v = exp["value"]
        if not isinstance(v, str):
            return [("bad_expect", cid)]
        if kind == "count" and not re.fullmatch(r"[0-9]+", v):
            return [("bad_expect", cid)]
        if kind == "matches":
            try:
                re.compile(v)
            except re.error:
                return [("bad_expect", cid)]
    return []


def check_shape_ok(t):
    if set(t) != CHECK_KEYS:
        return False
    if not (isinstance(t["id"], str) and ID_RX.fullmatch(t["id"])):
        return False
    for k in ("element", "requirement", "title", "expect_text"):
        if not nonblank(t[k]):
            return False
    if not (isinstance(t["spec_line_sha256"], str) and HEX64.fullmatch(t["spec_line_sha256"])):
        return False
    p = t["plain"]
    if not (isinstance(p, list) and p and all(nonblank(x) for x in p)):
        return False
    if not isinstance(t["human_only"], str):
        return False
    if not (isinstance(t["steps"], list) and t["steps"]):
        return False
    return True


# ---- the spec, read the way spec_check.py reads it -------------------------------------------------------------
ELEMENTS_RX = re.compile(r"^\s*[*_]*elements[*_]*\s*:", re.I)
LABEL_LEAD_RX = re.compile(r"^\s*(?:[-*+]\s+|\d+[.)]\s+)?")  # indent and list marker before the label


def read_spec(data):
    import spec_check
    lines = spec_check.split_lines(data)
    inert, headers = spec_check.scan(lines)
    entries = []
    for n, level, text in headers:
        kind, extra = spec_check.classify_spec_header(text)
        entries.append((n, level, kind, extra, text))
    reqs = {}
    all_elements = set()
    for idx, (n, level, kind, extra, text) in enumerate(entries):
        if kind != "req" or extra in reqs:
            continue
        end = spec_check.span_end(entries, idx, len(lines))
        elements = set()
        pf = None
        for k in range(n + 1, end):
            if inert[k - 1]:
                continue
            ln = lines[k - 1]
            if ELEMENTS_RX.match(ln):
                elements.update(spec_check.CITE_E.findall(ln))
            if pf is None and spec_check.PASS_FAIL_RX.match(ln):
                # R-STAGE-05: from the label's first character to the last before the line break (split_lines
                # already dropped any CR). The indent and list marker stay out; trailing spaces and tabs stay in.
                pf = ln[LABEL_LEAD_RX.match(ln).end():]
        all_elements |= elements
        reqs[extra] = {"elements": elements, "pf": pf}
    return reqs, all_elements


# ---- --lint ----------------------------------------------------------------------------------------------------
def mode_lint(ctx, spec_arg):
    data = ctx.read(ctx.cf_rel)
    if data is None:
        return no_verdict("no_check_file")
    top, err = parse_toml(data)
    if top is None:
        return emit(["qa: lint fail checks=0 findings=1", "bad_file parse"], 1)
    findings = []
    if top.get("schema") != SCHEMA_CHECKS:
        findings.append(("bad_file", "schema"))
    if top.get("slug") != ctx.slug:
        findings.append(("bad_file", "slug"))
    spec_rel = spec_arg if spec_arg else top.get("spec")
    if not nonblank(top.get("spec")):
        findings.append(("bad_file", "spec"))
    for k in sorted(set(top) - {"schema", "slug", "spec", "check", "exempt"}):
        findings.append(("bad_file", "key"))
    checks = top.get("check", [])
    exempts = top.get("exempt", [])
    if not isinstance(checks, list) or not all(isinstance(t, dict) for t in checks):
        findings.append(("bad_file", "check"))
        checks = [t for t in checks if isinstance(t, dict)] if isinstance(checks, list) else []
    if not isinstance(exempts, list) or not all(isinstance(t, dict) for t in exempts):
        findings.append(("bad_file", "exempt"))
        exempts = [t for t in exempts if isinstance(t, dict)] if isinstance(exempts, list) else []
    if not checks:
        return no_verdict("zero_checks")
    reqs = all_elements = None
    if nonblank(spec_rel):
        sdata = ctx.read(spec_rel)
        if sdata is None:
            return no_verdict("no_spec")
        reqs, all_elements = read_spec(sdata)
    seen = set()
    cited = set()
    for i, t in enumerate(checks):
        cid = t.get("id") if isinstance(t.get("id"), str) and t.get("id") else "check-%d" % (i + 1)
        if not check_shape_ok(t):
            findings.append(("bad_check", cid))
        if isinstance(t.get("id"), str):
            if t["id"] in seen:
                findings.append(("duplicate_id", cid))
            seen.add(t["id"])
        steps = t.get("steps")
        reads = []
        if isinstance(steps, list):
            f, reads = step_findings(cid, steps)
            findings += f
        if not reads:
            findings.append(("no_read", cid))
        if "expect" in t:
            findings += expect_findings(cid, t["expect"], reads)
        elif False:
            pass
        req, el = t.get("requirement"), t.get("element")
        if isinstance(req, str):
            cited.add(req)
        if reqs is None:
            continue
        known_req = isinstance(req, str) and req in reqs
        if isinstance(req, str) and not known_req:
            findings.append(("unknown_requirement", cid))
        if isinstance(el, str) and el not in all_elements:
            findings.append(("unknown_element", cid))
        elif isinstance(el, str) and known_req and el not in reqs[req]["elements"]:
            findings.append(("requirement_not_citing", cid))
        if known_req and isinstance(t.get("spec_line_sha256"), str):
            pf = reqs[req]["pf"]
            if pf is None or t["spec_line_sha256"] != sha(pf.encode("utf-8")):
                findings.append(("spec_moved", cid))
    exempt_reqs = set()
    for e in exempts:
        req = e.get("requirement")
        if set(e) - {"requirement", "reason"} or not isinstance(req, str):
            findings.append(("bad_file", "exempt"))
            continue
        if not nonblank(e.get("reason")):
            findings.append(("exempt_no_reason", req))
        if reqs is not None and req not in reqs:
            findings.append(("unknown_requirement", req))
        exempt_reqs.add(req)
    if reqs is not None:
        for req, info in reqs.items():
            if info["pf"] is not None and req not in cited and req not in exempt_reqs:
                findings.append(("uncovered_requirement", req))
    n = len(checks)
    if findings:
        return emit(["qa: lint fail checks=%d findings=%d" % (n, len(findings))] +
                    ["%s %s" % f for f in findings], 1)
    return emit(["qa: lint ok checks=%d" % n], 0)


# ---- the ledger, read by replay in a temp folder ---------------------------------------------------------------
def gate_rows(ctx):
    """The gate rows, [] when the log is missing, None when the replay fails."""
    jl = os.path.join(ctx.repo, ".truth", "ledger.jsonl")
    if not ctx.inside(".truth/ledger.jsonl") or not os.path.isfile(jl):
        return []
    scratch = tempfile.mkdtemp(prefix="qa-check-")
    led = None
    try:
        if os.path.realpath(scratch).startswith(ctx.real + os.sep):
            return None
        import ledger
        os.makedirs(os.path.join(scratch, ".truth"))
        shutil.copyfile(jl, os.path.join(scratch, ".truth", "ledger.jsonl"))
        led = ledger.Ledger(scratch)
        led.rebuild()
        return list(led.dump()["gate"])
    except Exception:
        return None
    finally:
        if led is not None:
            try:
                led.db.close()
            except Exception:
                pass
        shutil.rmtree(scratch, ignore_errors=True)


def latest_row(rows, slug, stage):
    best = None
    for r in rows or []:
        if r.get("slug") == slug and r.get("stage") == stage:
            if best is None or r["id"] > best["id"]:
                best = r
    return best


def row_inputs(row):
    try:
        v = json.loads(row.get("inputs") or "[]")
    except ValueError:
        return []
    return [x for x in v if isinstance(x, dict) and isinstance(x.get("path"), str)]


# ---- --build ---------------------------------------------------------------------------------------------------
def config_findings(cfg):
    """None when the config reads clean, else a short reason."""
    if not isinstance(cfg, dict) or set(cfg) != {"schema", "environments", "staging"}:
        return "keys"
    if cfg["schema"] != SCHEMA_CONFIG:
        return "schema"
    envs, st = cfg["environments"], cfg["staging"]
    if not isinstance(envs, dict) or not isinstance(st, dict):
        return "tables"
    for name, e in envs.items():
        if not isinstance(e, dict) or set(e) != {"url", "data", "profile", "build_read"}:
            return "environment " + name
        if not (isinstance(e["url"], str) and re.match(r"https?://\S", e["url"])):
            return "url"
        if not isinstance(e["data"], str) or not isinstance(e["profile"], str):
            return "environment " + name
        br = e["build_read"]
        if not (isinstance(br, list) and br):
            return "build_read"
        f, reads = step_findings("build_read", br)
        if f or "build" not in reads:
            return "build_read"
    allowed = {"environment", "driver", "timeout_s"}
    if not {"environment", "driver"} <= set(st) or set(st) - allowed:
        return "staging"
    if not isinstance(st["environment"], str) or not isinstance(st["driver"], str):
        return "staging"
    if "timeout_s" in st:
        t = st["timeout_s"]
        if isinstance(t, bool) or not isinstance(t, int) or t <= 0:
            return "timeout_s"
    return None


def driver_version(adapters):
    rows = []
    for d, _dirs, files in os.walk(adapters):
        for f in files:
            full = os.path.join(d, f)
            if os.path.islink(full):
                continue
            rel = os.path.relpath(full, adapters).replace(os.sep, "/")
            with open(full, "rb") as fp:
                rows.append((rel.encode("utf-8"), rel, sha(fp.read())))
    rows.sort(key=lambda r: r[0])
    return sha("".join("%s %s\n" % (rel, h) for _b, rel, h in rows).encode("utf-8"))


def ids_match(a, b):
    if a == b:
        return True
    lo, hi = (a, b) if len(a) <= len(b) else (b, a)
    return len(lo) >= 7 and hi.startswith(lo)


def mode_build(ctx, opts):
    def refuse(line):
        return emit([line], 2)
    if ctx.read(ctx.cf_rel) is None:
        return refuse("no_check_file")
    cdata = ctx.read(ctx.cfg_rel)
    if cdata is None:
        return refuse("no_config")
    cfg, err = parse_toml(cdata)
    if cfg is None or config_findings(cfg) is not None:
        return refuse("bad_config")
    env = cfg["staging"]["environment"]
    if env not in cfg["environments"]:
        return refuse("no_environment")
    e = cfg["environments"][env]
    if e["data"] != "synthetic":
        return refuse("data_not_synthetic")
    driver = cfg["staging"]["driver"]
    adapters = opts.get("--adapters") or os.path.join(os.path.dirname(HERE), "adapters")
    if not DRIVER_RX.fullmatch(driver) or not os.path.isfile(os.path.join(adapters, driver + ".md")):
        return refuse("no_driver")
    rows = gate_rows(ctx)
    cb = latest_row(rows, ctx.slug, "codebase")
    if cb is None:
        return refuse("no_codebase_row")
    if cb.get("status") != "pass":
        return refuse("codebase_not_passed")
    br = ctx.read_json(opts.get("--build-read") or ctx.d + "/build-read.json")
    obs = br.get("observed") if isinstance(br, dict) else None
    built = obs.get("build") if isinstance(obs, dict) else None
    if not (isinstance(br, dict) and br.get("status") == "ran" and nonblank(built)):
        return refuse("build_unreadable")
    commit = opts["--commit"]
    if not ids_match(built, commit):
        return refuse("build_mismatch %s %s" % (built, commit))
    bj = {"build_id": built, "driver": driver, "driver_version": driver_version(adapters),
          "environment": env, "schema": SCHEMA_BUILD, "slug": ctx.slug, "url": e["url"]}
    body = canon_bytes(bj) + b"\n"
    full = ctx.full(ctx.bj_rel)
    os.makedirs(os.path.dirname(full), exist_ok=True)
    cur = None
    if os.path.isfile(full):
        with open(full, "rb") as fp:
            cur = fp.read()
    if cur != body:
        with open(full, "wb") as fp:
            fp.write(body)
    ensure_gitignore(ctx)
    return emit(["build ok %s driver_version=%s" % (built, short(bj["driver_version"])),
                 "timeout_s=%d" % cfg["staging"].get("timeout_s", 900)], 0)


def ensure_gitignore(ctx):
    gi = ctx.full(".truth/.gitignore")
    if not os.path.exists(gi):
        with open(gi, "w") as fp:
            fp.write("ledger.db\nqa/\n")
        return
    with open(gi, "r") as fp:
        text = fp.read()
    if "qa/" not in [ln.strip() for ln in text.split("\n")]:
        with open(gi, "a") as fp:
            fp.write(("" if text == "" or text.endswith("\n") else "\n") + "qa/\n")


# ---- the build file, the picks and the results ------------------------------------------------------------------
def read_bj(ctx):
    bj = ctx.read_json(ctx.bj_rel)
    if not isinstance(bj, dict) or not isinstance(bj.get("build_id"), str):
        return None
    return bj


def read_picks(ctx):
    """(latest line per id as {id: line}, bad line numbers). A missing file reads as no lines."""
    data = ctx.read(ctx.mt_rel)
    latest, bad = {}, []
    if data is None:
        return latest, bad
    text = data.decode("utf-8", errors="replace")
    for n, ln in enumerate(text.split("\n"), 1):
        if ln.strip() == "":
            continue
        try:
            obj = json.loads(ln, object_pairs_hook=_no_repeat)
        except ValueError:
            bad.append(n)
            continue
        if not isinstance(obj, dict) or not isinstance(obj.get("id"), str):
            bad.append(n)
            continue
        latest[obj["id"]] = (n, obj)
    return latest, bad


def _no_repeat(pairs):
    d = {}
    for k, v in pairs:
        if k in d:
            raise ValueError("repeated key")
        d[k] = v
    return d


def false_positive_hit(ctx, cf, bj):
    latest, _bad = read_picks(ctx)
    for cid in cf.ids:
        if cid in latest:
            ln = latest[cid][1]
            if (ln.get("finding") == "false_positive" and ln.get("checks_file_sha256") == cf.fh
                    and ln.get("driver_version") == bj.get("driver_version")):
                return cid
    return None


# ---- --ring 1 --------------------------------------------------------------------------------------------------
def scan_verdict(obj, top=False):
    if isinstance(obj, dict):
        for k, v in obj.items():
            if k == "verdict" or scan_verdict(v):
                return True
        return False
    if isinstance(obj, list):
        return any(scan_verdict(v) for v in obj)
    return False


def ev_read(ctx, path):
    """Bytes of an evidence file named by a repo-relative path; an absolute path or a `..` step reads as absent."""
    if os.path.isabs(path) or ".." in path.replace("\\", "/").split("/"):
        return None
    return ctx.read(path)


def evidence_ok_shape(entry):
    return (isinstance(entry, dict) and entry.get("kind") in ("screenshot", "readback")
            and isinstance(entry.get("path"), str) and isinstance(entry.get("sha256"), str))


def expect_holds(exp, observed):
    if not isinstance(observed, dict):
        return False
    kind, v = exp.get("kind"), observed.get(exp.get("read"))
    val = exp.get("value")
    if kind == "absent":
        return v is None
    if not isinstance(v, str):
        return False
    if kind == "equals":
        return v == val
    if kind == "contains":
        return isinstance(val, str) and val in v
    if kind == "matches":
        try:
            return re.search(val, v) is not None
        except (re.error, TypeError):
            return False
    if kind == "visible":
        return v.strip() != ""
    if kind == "count":
        return bool(re.fullmatch(r"[0-9]+", v)) and isinstance(val, str) and val.isdigit() and int(v) == int(val)
    return False


def results_refusal(cf, bj, rj):
    """The no_verdict reason for the results file, or None. Order: header, build, driver version, verdict
    words, then the three tests of R-STAGE-08."""
    if not isinstance(rj, dict) or not isinstance(rj.get("header"), dict):
        return "no_header"
    hd = rj["header"]
    if hd.get("build_id") != bj.get("build_id"):
        return "build_mismatch"
    if "driver_version" not in hd or hd.get("driver_version") != bj.get("driver_version"):
        return "driver_version"
    lines = rj.get("results")
    if not isinstance(lines, list) or not all(isinstance(x, dict) for x in lines):
        return "bad_results"
    if scan_verdict(rj):
        return "driver_verdict"
    for x in lines:
        if x.get("status") not in ("ran", "blocked") or "pass" in x or "fail" in x:
            return "driver_verdict"
    if hd.get("checks_file_sha256") != cf.fh or any(x.get("checks_file_sha256") != cf.fh for x in lines):
        return "file_hash"
    ids = [x.get("id") for x in lines]
    if sorted(map(str, ids)) != sorted(cf.ids):
        return "id_set"
    for x in lines:
        if x.get("check_sha256") != cf.ch.get(x.get("id")):
            return "check_hash %s" % x.get("id")
    for x in lines:
        if x.get("status") == "blocked" and not nonblank(x.get("reason")):
            return "bad_results"
        if not isinstance(x.get("observed"), dict) or not isinstance(x.get("evidence"), list):
            return "bad_results"
    return None


def ring1_findings(ctx, cf, rj, ej, disk):
    """(findings, pass, fail, blocked). `disk` False skips the reads of single evidence files."""
    manifest = {}
    if isinstance(ej, dict) and isinstance(ej.get("files"), list):
        for m in ej["files"]:
            if isinstance(m, dict) and isinstance(m.get("path"), str):
                manifest[m["path"]] = m
    listed = set()
    table = {t["id"]: t for t in cf.tables if isinstance(t.get("id"), str)}
    out, bad_ids, blocked_ids, seen = [], set(), set(), set()

    def add(name, cid):
        if (name, cid) not in seen:
            seen.add((name, cid))
            out.append((name, cid))
            if name != "blocked":
                bad_ids.add(cid)

    for x in rj["results"]:
        cid = x["id"]
        ev = [e for e in x["evidence"] if evidence_ok_shape(e)]
        kinds = {e["kind"] for e in ev}
        if x["status"] == "blocked":
            add("blocked", cid)
            blocked_ids.add(cid)
        if kinds != {"screenshot", "readback"}:
            add("no_evidence", cid)
        readback = None
        for e in ev:
            listed.add(e["path"])
            data = ev_read(ctx, e["path"]) if disk else None
            if disk and data is None:
                add("no_evidence", cid)
            elif disk and sha(data) != e["sha256"]:
                add("evidence_hash", cid)
            m = manifest.get(e["path"])
            if m is None or m.get("sha256") != e["sha256"] or m.get("id") != cid:
                if m is None or m.get("id") != cid:
                    add("evidence_not_in_manifest", cid)
                else:
                    add("evidence_hash", cid)
            if disk and data is not None and e["kind"] == "readback":
                readback = data.decode("utf-8", errors="replace")
            if disk and data is not None and m is not None and sha(data) != m.get("sha256"):
                add("evidence_hash", cid)
        if disk and readback is not None:
            for v in x["observed"].values():
                if isinstance(v, str) and v not in readback:
                    add("observed_missing", cid)
        if x["status"] == "ran" and cid in table:
            exp = table[cid].get("expect")
            if not isinstance(exp, dict) or not expect_holds(exp, x["observed"]):
                add("expect_failed", cid)
    for path, m in manifest.items():
        if path not in listed:
            add("evidence_not_in_manifest", str(m.get("id")))
    blocked_only = {c for c in blocked_ids if c not in bad_ids}
    n_blocked = len(blocked_only)
    n_fail = len(bad_ids)
    n_pass = len(rj["results"]) - n_blocked - n_fail
    return out, n_pass, n_fail, n_blocked


def mode_ring1(ctx):
    cf, why = gate_load(ctx)
    if why:
        return no_verdict(why)
    bj = read_bj(ctx)
    if bj is None:
        return no_verdict("no_build")
    hit = false_positive_hit(ctx, cf, bj)
    if hit:
        return no_verdict("false_positive_unaddressed " + hit)
    rj = ctx.read_json(ctx.rj_rel)
    bad = results_refusal(cf, bj, rj)
    if bad:
        return no_verdict(bad)
    ej = ctx.read_json(ctx.ej_rel)
    if not isinstance(ej, dict):
        return no_verdict("no_manifest")
    findings, p, f, b = ring1_findings(ctx, cf, rj, ej, True)
    first = "qa: ring=1 checks=%d pass=%d fail=%d blocked=%d sha=%s" % (len(cf.tables), p, f, b, short(cf.fh))
    return emit([first] + ["%s %s" % x for x in findings], 1 if findings else 0)


# ---- staging green: the test prepare and ring 2 share -----------------------------------------------------------
def staging_green(ctx, cf):
    """(True, None) or (False, why) with why in no_row, failed, stale, not_all_pass."""
    rows = gate_rows(ctx)
    row = latest_row(rows, ctx.slug, "staging")
    if row is None:
        return False, "no_row"
    if row.get("status") != "pass":
        return False, "failed"
    stored = row_inputs(row)
    paths = {x["path"]: x.get("sha256") for x in stored}
    # R-STAGE-22: the row stores four input hashes (check file, build.json, results.json, evidence.json); one
    # missing or one that differs from the file now reads stale. A hand-written row with fewer is stale.
    for rel in (ctx.cf_rel, ctx.bj_rel, ctx.rj_rel, ctx.ej_rel):
        if ctx.rel_of(rel) not in paths:
            return False, "stale"
    for p, h in paths.items():
        data = ctx.read(p)
        if data is None or sha(data) != h:
            return False, "stale"
    bj = read_bj(ctx)
    rj = ctx.read_json(ctx.rj_rel)
    if bj is None or not isinstance(rj, dict) or not isinstance(rj.get("header"), dict):
        return False, "stale"
    if rj["header"].get("build_id") != bj.get("build_id"):
        return False, "stale"
    if results_refusal(cf, bj, rj):
        return False, "not_all_pass"
    ej = ctx.read_json(ctx.ej_rel)
    findings, _p, _f, _b = ring1_findings(ctx, cf, rj, ej, False)
    if findings or any(x.get("status") != "ran" for x in rj["results"]):
        return False, "not_all_pass"
    return True, None


# ---- --ring 2 --------------------------------------------------------------------------------------------------
def mode_ring2(ctx):
    cf, why = gate_load(ctx)
    if why:
        return no_verdict(why)
    ok, _why = staging_green(ctx, cf)
    if not ok:
        return no_verdict("staging_not_green")
    bj = read_bj(ctx)
    latest, bad = read_picks(ctx)
    if bad:
        return no_verdict("bad_picks %d" % bad[0])
    lines = {cid: ln for cid, (_n, ln) in latest.items()}
    if any(ln.get("checks_file_sha256") != cf.fh for ln in lines.values()):
        return no_verdict("file_hash")
    if any(cid not in cf.ch for cid in lines):
        return no_verdict("id_set")
    for cid in cf.ids:
        if cid in lines and lines[cid].get("check_sha256") != cf.ch[cid]:
            return no_verdict("check_hash " + cid)
    for cid in cf.ids:
        if cid in lines and lines[cid].get("build_id") != bj["build_id"]:
            return no_verdict("stale_picks " + cid)
    for cid in cf.ids:
        if cid not in lines:
            return no_verdict("missing_pick " + cid)
    p = f = fp = 0
    out = []
    for cid in cf.ids:
        ln = lines[cid]
        if ln.get("finding") == "false_positive":
            fp += 1
            out.append("false_positive " + cid)
        elif ln.get("answer") == "pass" and ("finding" not in ln or ln["finding"] == ""):
            p += 1
        else:
            f += 1
            out.append("owner_fail " + cid)
    first = "qa: ring=2 checks=%d pass=%d fail=%d blocked=0 sha=%s false_positive=%d" % (
        len(cf.ids), p, f, short(cf.fh), fp)
    return emit([first] + out, 1 if out else 0)


# ---- --same-set ------------------------------------------------------------------------------------------------
def mode_same_set(ctx):
    rows = gate_rows(ctx)
    if rows is None:
        return emit(["no_row staging"], 2)
    got = {}
    cf = ctx.rel_of(ctx.cf_rel)
    for stage in ("staging", "mike-test"):
        row = latest_row(rows, ctx.slug, stage)
        h = None
        if row is not None:
            for x in row_inputs(row):
                if x["path"] == cf:
                    h = x.get("sha256")
        if row is None or not isinstance(h, str):
            return emit(["no_row " + stage], 2)
        got[stage] = (row["id"], h)
    (sid, sh), (mid, mh) = got["staging"], got["mike-test"]
    if sh == mh:
        return emit(["same-set ok sha=" + short(sh)], 0)
    return emit(["same-set differ staging_row=%s sha=%s mike_test_row=%s sha=%s" % (sid, short(sh), mid, short(mh))], 1)


# ---- --verify-evidence -----------------------------------------------------------------------------------------
def mode_verify(ctx):
    ej = ctx.read_json(ctx.ej_rel)
    if not isinstance(ej, dict) or not isinstance(ej.get("files"), list) or not ej["files"]:
        return emit(["no_manifest"], 2)
    out = []
    for m in ej["files"]:
        if not isinstance(m, dict) or not isinstance(m.get("path"), str):
            return emit(["no_manifest"], 2)
        cid = str(m.get("id"))
        data = ev_read(ctx, m["path"])
        if data is None:
            out.append("no_evidence " + cid)
        elif sha(data) != m.get("sha256"):
            out.append("evidence_hash " + cid)
    if out:
        return emit(out, 1)
    return emit(["evidence ok files=%d" % len(ej["files"])], 0)


# ---- --prune ---------------------------------------------------------------------------------------------------
def mode_prune(ctx):
    sdir = ctx.full(ctx.d + "/staging")
    runs = {}
    if os.path.isdir(sdir) and ctx.inside(ctx.d + "/staging"):
        for name in os.listdir(sdir):
            m = re.fullmatch(r"run-([0-9]+)", name)
            full = os.path.join(sdir, name)
            if m and os.path.isdir(full) and not os.path.islink(full):
                runs[name] = int(m.group(1))
    protected = set()
    ej = ctx.read_json(ctx.ej_rel)
    if isinstance(ej, dict) and isinstance(ej.get("files"), list):
        for m in ej["files"]:
            if isinstance(m, dict) and isinstance(m.get("path"), str):
                for part in ctx.rel_of(m["path"]).split("/"):
                    if part in runs:
                        protected.add(part)
    best = {}
    for name, n in runs.items():
        rj = ctx.read_json(ctx.d + "/staging/%s/run.json" % name)
        bid = rj.get("build_id") if isinstance(rj, dict) else None
        if not isinstance(bid, str) or bid.strip() == "":
            protected.add(name)
            continue
        if bid not in best or n > runs[best[bid]]:
            best[bid] = name
    keep = protected | set(best.values())
    removed = 0
    for name in sorted(runs):
        if name not in keep:
            shutil.rmtree(os.path.join(sdir, name), ignore_errors=True)
            removed += 1
    return emit(["prune removed=%d kept=%d" % (removed, len(runs) - removed)], 0)


# ---- main ------------------------------------------------------------------------------------------------------
def main(argv=None):
    argv = list(sys.argv[1:] if argv is None else argv)
    try:
        mode, opts = parse_args(argv)
    except Usage as e:
        sys.stderr.write("qa_check.py: %s\n" % str(e).replace("\n", " "))
        return 2
    ctx = Ctx(opts["--repo"], opts["--slug"], opts.get("--check-file"), opts.get("--config"))
    if mode == "--lint":
        return mode_lint(ctx, opts.get("--spec"))
    if mode == "--build":
        return mode_build(ctx, opts)
    if mode == "--ring 1":
        return mode_ring1(ctx)
    if mode == "--ring 2":
        return mode_ring2(ctx)
    if mode == "--same-set":
        return mode_same_set(ctx)
    if mode == "--verify-evidence":
        return mode_verify(ctx)
    return mode_prune(ctx)


if __name__ == "__main__":
    sys.exit(main())
