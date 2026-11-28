"""Tests for claims C-DDS-05 to C-DDS-10, the config lane of the design-docs skill.

Claims doc: docs/specs/design-docs-skill-claims.md (section 1.2).  Spec: design-docs-skill-spec.md.
The claims, in words:
  05  config check: every script gives the usage triple for a bad design-docs.toml, takes
      the boundary values, and applies the defaults
  06  the skill never reads .truth/pipeline.toml and never imports pipeline_config
  07  the five scripts hold stdlib-only code: no network, no dynamic import, subprocess only
      in the check, round and review scripts
  08  the skill writes no pipeline file, never opens the ledger db itself, refuses DEMO- ids
  09  every command changes only the files in its allowed set, and never another slug's files
  10  no ledger: LOG holds the record; ledger later on: the next record backfills once

The skill does not exist yet.  Each call of its scripts fails: exit 2 with "can't open file", or
exit 1 with a FileNotFoundError when it runs wrapped, so every row that runs a script FAILS today
(a row that cannot run fails, it never skips).  Run 2026-11-24: 29 tests fail, 10 pass.
Green today: 06c, the 06 and 08 live known-bad checks (B_o), the 07f scanner checks and the
known-bad self-checks of the oracles.

Method: scripts run as `python3 -I <script> --repo R [--slug S] ...` on scratch repos built
under a temp folder, from a working folder outside R.  No network, no model call.  Names are
invented.  Nonce words are fresh per run (seed printed on stderr, DDS_SEED replays a run).
Every test carries an @claim tag with its claim id and names its row (05a, 06b, ...).
"""
import ast
import atexit
import fnmatch
import hashlib
import json
import os
import random
import re
import secrets
import shutil
import stat
import string
import subprocess
import sys
import tempfile
from pathlib import Path

import pytest

import dds_pycmirror

HERE = Path(__file__).resolve().parent
SPAWN = dds_pycmirror.spawn_dir()   # compiled mirror of the five scripts (same bytes as HERE, no recompile per start)
PLUGIN = HERE.parents[2]
PIPE = PLUGIN / "skills" / "pipeline" / "scripts"
FIXDIR = PLUGIN / "fixtures" / "known-bad"
SCRIPT_FILES = {"SP": "source_pin.py", "CO": "design_cos.py", "DC": "design_check.py",
                "RO": "design_round.py", "RV": "design_review.py"}
SLUG, TSLUG = "acme", "beta"
SEED = os.environ.get("DDS_SEED") or secrets.token_hex(4)
print("dds-config seed:", SEED, file=sys.stderr)
WORK = Path(tempfile.mkdtemp(prefix="dds-cfg-")).resolve()
atexit.register(shutil.rmtree, str(WORK), True)
OUTSIDE = WORK / "cwd"
OUTSIDE.mkdir()
AUDIT_ROOT = WORK / "audit"
AUDIT_ROOT.mkdir()


def _git_blob_sha(rel):
    r = subprocess.run(["git", "-C", str(PIPE), "cat-file", "blob", "HEAD:./" + rel],
                       capture_output=True)
    return hashlib.sha256(r.stdout).hexdigest() if r.returncode == 0 else None


# Fixed before any skill call (row 06c): the committed blob and the bytes on disk now.
PC_COMMITTED = _git_blob_sha("pipeline_config.py")
PC_DISK0 = hashlib.sha256((PIPE / "pipeline_config.py").read_bytes()).hexdigest()


def fixture(cid):
    p = FIXDIR / f"{cid}.config.json"
    assert p.is_file(), f"known-bad fixture missing: {p.name}"
    return json.loads(p.read_text())


# ----------------------------------------------------------------- nonce text
def _rng(key):
    return random.Random(f"{SEED}:{key}")


def words(key, n):
    r = _rng(key)
    return " ".join("".join(r.choice(string.ascii_lowercase) for _ in range(10)) for _ in range(n))


def word(key):
    return words(key, 1)


def phrase(key):
    return words(key, 3)


def sentence(key):
    return words(key, 14)


def nonce_file(key):
    return "\n".join(words(f"{key}:{i}", 12) for i in range(10)) + "\n"


# ------------------------------------------------------------------ file helpers
def put(path, text):
    p = Path(path)
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(text, encoding="utf-8")
    return p


def putb(path, data):
    p = Path(path)
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_bytes(data)
    return p


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def fstate(path):
    st = os.stat(path)
    return (sha(path), stat.S_IMODE(st.st_mode), st.st_mtime_ns)


def git(R, *a):
    subprocess.run(["git", "-C", str(R), *a], check=True, capture_output=True)


def pipe_copy(dest, names=None):
    dest = Path(dest)
    dest.mkdir(parents=True, exist_ok=True)
    for p in sorted(PIPE.glob("*.py")):
        if p.name.startswith("test_") or p.name == "dashboard.py":
            continue
        if names is not None and p.name not in names:
            continue
        shutil.copy2(p, dest / p.name)


_N = [0]


def work_copy(src):
    _N[0] += 1
    dst = WORK / f"w{_N[0]}"
    shutil.copytree(src, dst / "r", symlinks=True)
    return dst / "r"


def drop(repo):
    shutil.rmtree(Path(repo).parent, ignore_errors=True)


def snap(root):
    root = str(root)
    files, dirs = {}, set()
    for dp, dn, fn in os.walk(root):
        dn[:] = [d for d in dn if d not in (".git", "__pycache__")]
        rel = os.path.relpath(dp, root)
        if rel != ".":
            dirs.add(rel)
        for d in dn:
            p = os.path.join(dp, d)
            if os.path.islink(p):
                files[os.path.relpath(p, root)] = "link:" + os.readlink(p)
        for f in fn:
            p = os.path.join(dp, f)
            r = os.path.relpath(p, root)
            if os.path.islink(p):
                files[r] = "link:" + os.readlink(p)
            else:
                with open(p, "rb") as fh:
                    files[r] = hashlib.sha256(fh.read()).hexdigest()
    return {"files": files, "dirs": dirs}


def changed_paths(a, b):
    out = []
    for k in sorted(set(a["files"]) | set(b["files"])):
        if a["files"].get(k) != b["files"].get(k):
            out.append(k)
    for k in sorted(a["dirs"] ^ b["dirs"]):
        out.append("dir:" + k)
    return out


def diff_snap(a, b):
    d = {"added": [], "modified": [], "removed": []}
    for k in sorted(set(a["files"]) | set(b["files"])):
        x, y = a["files"].get(k), b["files"].get(k)
        if x is None:
            d["added"].append(k)
        elif y is None:
            d["removed"].append(k)
        elif x != y:
            d["modified"].append(k)
    d["added_dirs"] = sorted(b["dirs"] - a["dirs"])
    d["removed_dirs"] = sorted(a["dirs"] - b["dirs"])
    return d


# ------------------------------------------------------------------ calling scripts
class Out:
    def __init__(self, argv=None, code=None, out="", err="", timed_out=False):
        self.argv, self.code, self.out, self.err, self.timed_out = argv or [], code, out, err, timed_out
        self.ans = None
        lines = [x for x in out.split("\n") if x.strip()]
        if len(lines) == 1:
            try:
                v = json.loads(lines[0])
                if isinstance(v, dict):
                    self.ans = v
            except ValueError:
                pass

    def one_json(self):
        return self.ans is not None

    def brief(self):
        return f"exit={self.code} out={self.out[-300:]!r} err={self.err[-300:]!r}"


def call(which, repo, *args, slug=SLUG, scripts=None, wrapper=None, log=None, timeout=120):
    # the default spawn (no layout copy, no mutant folder, no audit wrapper) runs the compiled mirror; every other one the files it names
    script = Path(scripts or (HERE if wrapper else SPAWN)) / SCRIPT_FILES[which]
    cmd = [sys.executable, "-I", "-S"] + ([str(wrapper)] if wrapper else []) + [str(script), "--repo", str(repo)]
    if which != "SP":
        cmd += ["--slug", slug]
    cmd += [str(a) for a in args]
    env = dict(os.environ)
    if log is not None:
        env["DDS_AUDIT_LOG"] = str(log)
    try:
        p = subprocess.run(cmd, cwd=str(OUTSIDE), env=env, capture_output=True, text=True,
                           errors="replace", timeout=timeout)
        return Out(cmd, p.returncode, p.stdout, p.stderr)
    except subprocess.TimeoutExpired:
        return Out(cmd, None, "", f"timeout after {timeout}s", True)


def text_values(x):
    if isinstance(x, str):
        yield x
    elif isinstance(x, dict):
        for v in x.values():
            yield from text_values(v)
    elif isinstance(x, list):
        for v in x:
            yield from text_values(v)


def names(ans, needle):
    return ans is not None and any(needle in s for s in text_values(ans))


def has_finding(ans, code, where=None):
    if not isinstance(ans, dict):
        return False
    for key in ("findings", "notes"):
        for e in ans.get(key) or []:
            if isinstance(e, dict) and e.get("code") == code:
                if where is None or any(where in str(e.get(k, "")) for k in ("file", "id", "detail")):
                    return True
    return False


# ------------------------------------------------------------------ oracles (pure)
def usage_faults(o, changed=False, names_cfg=True):
    """Usage triple: exit 2, empty stdout, one clean stderr line naming the config, snapshot kept."""
    if o.timed_out:
        return ["timeout"]
    f = []
    if o.code != 2:
        f.append(f"exit {o.code}, want 2")
    if o.out != "":
        f.append("stdout not empty")
    err = o.err.rstrip("\n")
    if not err:
        f.append("stderr empty")
    elif "\n" in err:
        f.append("stderr holds more than one line")
    if "Traceback" in o.err:
        f.append("stderr holds a Traceback")
    if "can't open file" in o.err:
        f.append("stderr says can't open file (script absent)")
    if names_cfg and "design-docs.toml" not in o.err:
        f.append("stderr does not name design-docs.toml")
    if changed:
        f.append("snapshot changed")
    return f


def twin_faults(o):
    f = []
    if o.timed_out or o.code in (None, 2):
        f.append(f"twin exit {o.code}, want other than 2")
    if not o.one_json():
        f.append("twin prints no single JSON line")
    return f


def refusal_faults(o, changed=False, names_=(), absent=()):
    """Refusal triple: exit 1, ok false, exit 1 in the Answer, snapshot kept."""
    if o.timed_out:
        return ["timeout"]
    f = []
    a = o.ans
    if o.code != 1:
        f.append(f"exit {o.code}, want 1")
    if a is None:
        f.append("no single JSON line")
    else:
        if a.get("ok") is not False:
            f.append("Answer ok is not false")
        if a.get("exit") != 1:
            f.append("Answer exit is not 1")
    if changed:
        f.append("snapshot changed")
    for n in names_:
        if not names(a, n):
            f.append(f"Answer does not name {n}")
    for n in absent:
        if names(a, n):
            f.append(f"Answer names {n}")
    return f


def ok_faults(o):
    f = []
    if o.code != 0:
        f.append(f"exit {o.code}, want 0")
    if o.ans is None:
        f.append("no single JSON line")
    elif o.ans.get("ok") is not True or o.ans.get("exit") != 0:
        f.append("Answer is not ok/exit 0")
    return f


def dim_faults(o, n):
    """Row 05i, the default dim_trigger of 3: n = 3 concerns raise no dimensions_missing, n = 4 raise it."""
    if n == 3:
        f = [f"3 concerns: {x}" for x in ok_faults(o)]
        if has_finding(o.ans, "dimensions_missing"):
            f.append("3 concerns raise dimensions_missing (default dim_trigger is 3)")
    else:
        f = [f"4 concerns: {x}" for x in refusal_faults(o)]
        if not has_finding(o.ans, "dimensions_missing"):
            f.append("4 concerns raise no dimensions_missing (default dim_trigger is 3)")
    return f


# ------------------------------------------------------------------ config text
def _tv(v):
    if isinstance(v, bool):
        return "true" if v else "false"
    if isinstance(v, int):
        return str(v)
    if isinstance(v, float):
        return repr(v)
    if isinstance(v, str):
        return json.dumps(v)
    if isinstance(v, list):
        return "[" + ", ".join(_tv(x) for x in v) + "]"
    raise TypeError(v)


def dump_toml(d):
    out = []
    aot = lambda v: isinstance(v, list) and v and isinstance(v[0], dict)
    for k, v in d.items():
        if not isinstance(v, dict) and not aot(v):
            out.append(f"{k} = {_tv(v)}")
    for k, v in d.items():
        if isinstance(v, dict):
            out += ["", f"[{k}]"] + [f"{a} = {_tv(b)}" for a, b in v.items()]
    for k, v in d.items():
        if aot(v):
            for item in v:
                out += ["", f"[[{k}]]"] + [f"{a} = {_tv(b)}" for a, b in item.items()]
    return "\n".join(out) + "\n"


VARIANT_CFG = {"plain": {}, "L": {"ledger": True, "pipeline_scripts": "pipe"}, "LD": {"ledger": True},
               "off": {"ledger": False, "pipeline_scripts": "pipe"}}


def cfg_dict(variant="plain"):
    d = {"schema": "truth-design-docs/1"}
    d.update(VARIANT_CFG[variant])
    d.update({"read_tools": ["reader-a"], "public_locators": ["pub:*"], "private_models": ["m1", "m3"],
              "roots": {"pub": "public", "notes": "notes"}, "owner": {"handle": "own"},
              "stakeholders": [dict(handle="ann", role="lead", signs=[], channel="desk"),
                               dict(handle="bob", role="lead", signs=[], channel="desk")]})
    return d


def cfg_text(variant="plain", mut=None):
    d = cfg_dict(variant)
    if mut:
        mut(d)
    return dump_toml(d)


def write_cfg(R, text):
    return put(Path(R) / ".truth" / "design-docs.toml", text)


# ------------------------------------------------------------------ audit wrapper
WRAPPER_SRC = r'''
import json, os, sys, runpy
_buf = []
_busy = [False]
def _hook(event, args):
    if _busy[0]:
        return
    _busy[0] = True
    try:
        if event == "open":
            p = args[0]
            if isinstance(p, int):
                return
            _buf.append({"t": "open", "p": os.fsdecode(p), "m": str(args[1])})
        elif event == "import":
            f = sys._getframe(1)
            by = None
            while f is not None:
                n = f.f_globals.get("__name__")
                if n and not n.startswith("importlib") and not n.startswith("_frozen"):
                    by = n
                    break
                f = f.f_back
            _buf.append({"t": "import", "m": str(args[0]), "by": by})
        elif event.startswith("socket."):
            _buf.append({"t": "socket", "e": event})
        elif event == "subprocess.Popen":
            a = args[1]
            argv = [os.fsdecode(x) for x in a] if isinstance(a, (list, tuple)) else [str(a)]
            cwd = args[2]
            _buf.append({"t": "popen", "argv": argv, "cwd": None if cwd is None else os.fsdecode(cwd)})
        elif event == "sqlite3.connect":
            _buf.append({"t": "open", "p": os.fsdecode(args[0]), "m": "sqlite3"})
        elif event in ("os.system", "os.exec", "os.posix_spawn", "os.spawn", "os.fork"):
            _buf.append({"t": "proc", "e": event})
    except Exception:
        pass
    finally:
        _busy[0] = False
sys.addaudithook(_hook)
script = sys.argv[1]
sys.argv = sys.argv[1:]
code = 0
try:
    runpy.run_path(script, run_name="__main__")
except SystemExit as e:
    c = e.code
    if c is None:
        code = 0
    elif isinstance(c, int):
        code = c
    else:
        sys.stderr.write(str(c) + "\n")
        code = 1
finally:
    _busy[0] = True
    lg = os.environ.get("DDS_AUDIT_LOG")
    if lg:
        with open(lg, "w") as fh:
            fh.write(json.dumps({"t": "call", "argv": sys.argv}) + "\n")
            for ev in _buf:
                fh.write(json.dumps(ev) + "\n")
sys.stdout.flush()
sys.stderr.flush()
sys.exit(code)
'''
_WRAPPER = []


def wrapper_path():
    if not _WRAPPER:
        _WRAPPER.append(put(WORK / "audit_wrap.py", WRAPPER_SRC))
    return _WRAPPER[0]


def read_audit(path):
    try:
        lines = Path(path).read_text().splitlines()
    except OSError:
        return None
    ev = []
    for x in lines:
        try:
            ev.append(json.loads(x))
        except ValueError:
            pass
    return ev


# ------------------------------------------------------------------ dashboard spy and layout copy
SPY_SRC = '''import json, os, sys
LOG = %r
argv = sys.argv[1:]
mode = "lint" if "--lint" in argv else "check" if "--check" in argv else "slug"
page = argv[argv.index("--page") + 1] if "--page" in argv else ""
with open(LOG, "a") as f:
    f.write(json.dumps({"argv": argv, "cwd": os.getcwd(), "mode": mode}) + "\\n")
if mode == "lint":
    print(json.dumps({"ok": True, "page": page, "faults": 0}))
else:
    print(json.dumps({"ok": True, "out": page, "changed": False}))
sys.exit(0)
'''
# The starter holds no picture rectangles on purpose: `ready` then needs no picture coverage,
# which another lane tests.  Only the marker pair and the region between them matter here.
STARTER = """<!doctype html>
<html><head><meta charset="utf-8"><title>build dashboard</title></head>
<body>
<h1>start</h1>
<!-- build-dashboard:data:begin -->
<script type="application/json" id="build-data">{}</script>
<!-- build-dashboard:data:end -->
</body></html>
"""
BEGIN, END = b"<!-- build-dashboard:data:begin -->", b"<!-- build-dashboard:data:end -->"
_LAY = []


def layout_copy():
    """Temp plugin layout: byte copies of the five scripts plus an invented rect-free starter."""
    if not _LAY:
        L = WORK / "lay"
        sd = L / "skills" / "design-docs" / "scripts"
        sd.mkdir(parents=True)
        for f in SCRIPT_FILES.values():
            if (HERE / f).is_file():
                shutil.copy2(HERE / f, sd / f)
        put(L / "skills" / "pipeline" / "templates" / "build-dashboard.html", STARTER)
        _LAY.append(L)
    return _LAY[0]


def region(path):
    b = Path(path).read_bytes()
    i, j = b.find(BEGIN), b.find(END)
    assert i >= 0 and j > i, f"marker pair missing in {path}"
    return b[i + len(BEGIN):j]


def design_doc(intent_key, tag, area="X"):
    p = lambda k: phrase(f"{tag}-{k}")
    return (f"#### E-{area}-01 · t\nCites: D-{area}-01\nIntent: every " + phrase(intent_key) + "\nDecision: " + p("dec")
            + " (S-04#L1-2)\nWhy this one: " + p("why") + "\nWhat the other costs: " + p("oth")
            + "\nWhat this one costs: " + p("cost") + "\nConfirms (draft): ann, bob\n")


# ------------------------------------------------------------------ the G0..G7 chain
class StepFail(AssertionError):
    pass


PINS = [("S-01", "session", "session:own-01", ".md", None, "m1"),
        ("S-02", "transcript", "notes:ann.txt", ".txt", None, "m1"),
        ("S-03", "transcript", "notes:bob.txt", ".txt", None, "m1"),
        ("S-04", "system", "pub:a.txt", ".txt", "reader-a", "m2")]
CHAINS = {}


class Chain:
    """One scratch repo walked from G0 to G7 under one config; saves a template per state."""
    ORDER = ["g0", "g1", "g1o", "g2a", "g2", "g3", "g4g", "g4", "g5", "g6", "g7"]

    def __init__(self, variant="plain", wrapped=False, lay=False, pt=False, page=False):
        self.variant, self.wrapped, self.lay, self.pt, self.page = variant, wrapped, lay, pt, page
        self.tag = (variant + ("-w" if wrapped else "") + ("-lay" if lay else "") + ("-pt" if pt else "")
                    + ("-pg" if page else ""))
        self.dir = WORK / ("chain-" + self.tag)
        self.dir.mkdir()
        self.root = self.dir / "r"
        self.scripts = (layout_copy() / "skills" / "design-docs" / "scripts") if lay else None
        self.saved, self.logs, self.log, self.meta = {}, {}, [], {}
        self.pos, self.err, self.n = -1, None, 0

    def run(self, which, *args, slug=SLUG, expect=0):
        self.n += 1
        lg = None
        if self.wrapped:
            d = AUDIT_ROOT / self.tag
            d.mkdir(exist_ok=True)
            lg = d / f"{self.n:03d}.log"
        before = snap(self.root)
        o = call(which, self.root, *args, slug=slug, scripts=self.scripts,
                 wrapper=wrapper_path() if self.wrapped else None, log=lg)
        diff = diff_snap(before, snap(self.root))
        lab = f"{which} " + " ".join(str(a) for a in args)
        self.log.append({"label": lab, "code": o.code, "ans": o.ans, "log": lg, "which": which,
                         "args": [str(a) for a in args], "slug": slug, "diff": diff})
        if expect is not None and not (o.code == expect and o.one_json()):
            raise StepFail(f"[chain {self.tag}, seed {SEED}] step '{lab[:90]}' wanted exit {expect} and one "
                           f"JSON line; got {o.brief()}")
        return o

    def at(self, state):
        if state in self.saved:
            return self.saved[state]
        want = self.ORDER.index(state)
        if self.err is not None:
            raise self.err
        for s in self.ORDER[self.pos + 1:want + 1]:
            try:
                getattr(self, "s_" + s)()
            except StepFail as e:
                self.err = e
                raise
            except Exception as e:  # a setup fault counts as red, never as a skip
                self.err = StepFail(f"[chain {self.tag}, seed {SEED}] setup of {s} broke: {e!r}")
                raise self.err
            self.pos += 1
            dest = self.dir / f"t-{s}"
            shutil.copytree(self.root, dest, symlinks=True)
            self.saved[s] = dest
            self.logs[s] = len(self.log)
        return self.saved[state]

    def fresh(self, state):
        return work_copy(self.at(state))

    def log_to(self, state):
        self.at(state)
        return self.log[:self.logs[state]]

    # -- steps -------------------------------------------------------------
    def s_g0(self):
        R = self.root
        R.mkdir(parents=True)
        git(R, "init", "-q")
        git(R, "config", "user.name", "dds test")
        git(R, "config", "user.email", "dds@example.invalid")
        for rel, key in (("notes/ann.txt", "ann"), ("notes/bob.txt", "bob"), ("public/a.txt", "pub")):
            put(R / rel, nonce_file(key))
        write_cfg(R, cfg_text(self.variant))
        if self.variant == "L":
            pipe_copy(R / "pipe")
        elif self.variant == "LD":
            pipe_copy(R / "skills" / "pipeline" / "scripts")
        elif self.variant == "off":
            pipe_copy(R / "pipe", {"ledger.py", "gate_phase.py", "pipeline_config.py"})
            db = putb(R / ".truth" / "ledger.db", nonce_file("db").encode())
            os.chmod(db, 0o444)
            self.meta["prot_before"] = self.prot_state()
        if self.pt:
            putb(R / ".truth" / "pipeline.toml", b"{{{ not toml")

    def prot_state(self):
        R = self.root
        paths = [R / "pipe" / n for n in ("ledger.py", "gate_phase.py", "pipeline_config.py")]
        paths += [R / ".truth" / "ledger.db"] + [PIPE / n for n in ("ledger.py", "gate_phase.py",
                                                                      "pipeline_config.py", "dashboard.py")]
        return {str(p): fstate(p) for p in paths if p.exists()}

    def s_g1(self):
        R = self.root
        for sid, kind, loc, ext, tool, model in PINS:
            o = self.run("SP", "next-id")
            if (o.ans or {}).get("id") != sid:
                raise StepFail(f"[chain {self.tag}] next-id gave {o.ans}, want id {sid}")
            rel = f".truth/sources/{sid}{ext}"
            src = {"S-01": None, "S-02": "notes/ann.txt", "S-03": "notes/bob.txt", "S-04": "public/a.txt"}[sid]
            putb(R / rel, (R / src).read_bytes() if src else nonce_file("s01").encode())
            a = ["add", "--id", sid, "--kind", kind, "--locator", loc, "--file", rel, "--model", model]
            self.run("SP", *(a + (["--tool", tool] if tool else [])))
        self.run("DC", "--only", "sources")

    def s_g1o(self):
        self.run("CO", "open")

    def s_g2a(self):
        r = self.run
        r("CO", "value", "add", "--handle", "own", "--text", phrase("v-own"), "--cite", "S-01#L1-2",
          "--status", "confirmed")
        r("CO", "value", "add", "--handle", "ann", "--text", phrase("v-ann"), "--cite", "S-02#L1-2")
        r("CO", "value", "add", "--handle", "bob", "--text", phrase("v-bob"), "--cite", "S-03#L1-2")
        r("CO", "concern", "add", "--handle", "ann", "--value", "VAL-ann-01", "--cite", "S-02#L3-4",
          "--text", "What if " + phrase("c-ann"))
        r("CO", "concern", "add", "--handle", "bob", "--value", "VAL-bob-01", "--cite", "S-03#L3-4",
          "--text", "What if " + phrase("c-bob"))

    def s_g2(self):
        r = self.run
        r("CO", "decision", "add", "--area", "X", "--title", "t", "--intent", "every " + phrase("intent"),
          "--concern", "CON-ann-01", "--concern", "CON-bob-01")
        r("CO", "decision", "confirm", "--id", "D-X-01", "--cite", "S-01#L5-6")
        if self.variant in ("dt0", "dtoff", "dt1"):
            # the dimension gate: trigger 0 or "off" needs a valid waiver, and trigger 1 is on at two concerns
            r("CO", "dim", "waive", "--reason-text", phrase("waive-dt"), "--cite", "S-01#L7-8")
        r("DC", "--only", "sources")
        r("DC", "--only", "register")

    def s_g3(self):
        put(self.root / "docs" / "design" / f"{SLUG}-design.md", design_doc("intent", "g3"))
        for g in ("sources", "register", "elements"):
            self.run("DC", "--only", g)

    def s_g4g(self):
        r = self.run
        r("RO", "start", "--drafter-model", "m1", "--cause", "S-04#L1-2")
        if self.page:
            self.page_init()
        r("RO", "question", "add", "--round", "1", "--element", "E-X-01", "--kind", "restate",
          "--text", phrase("q1"))
        r("RO", "answer", "--round", "1", "--question", "Q-r01-01", "--kind", "answer", "--text", sentence("a1"))
        o = r("RO", "call", "--round", "1", "--role", "grader", "--model", "m3", "--input", "A-r01-01",
              "--input", "E-X-01")
        if o.ans.get("call") != "1:1":
            raise StepFail(f"[chain {self.tag}] first call gave {o.ans}, want call 1:1")
        r("RO", "grade", "--round", "1", "--question", "Q-r01-01", "--answer", "A-r01-01", "--grade", "match",
          "--call", "1:1", "--support", "L1-2")
        if self.page:
            self.page_set()

    PAGE = "docs/design/build-dashboard.html"

    def page_init(self):
        self.run("RO", "page", "init")
        pg = self.root / self.PAGE
        if not pg.is_file():
            raise StepFail(f"[chain {self.tag}] page init wrote no page at {self.PAGE}")
        self.meta["region0"] = region(pg)

    def page_set(self):
        pg = self.root / self.PAGE
        text = pg.read_text()
        edit = "<h1>" + word("h1") + "</h1>"
        other = text.replace("<h1>start</h1>", edit).replace(
            '<script type="application/json" id="build-data">{}</script>',
            '<script type="application/json" id="build-data">{"x": "' + word("rg") + '"}</script>')
        f = put(WORK / f"page-{self.tag}.html", other)
        if edit not in other or region(f) == self.meta["region0"]:
            raise StepFail(f"[chain {self.tag}] the page bytes are not the starter's: F's edit or decoy did not land")
        self.meta["F_region"] = region(f)
        self.meta["F_edit"] = edit
        self.run("RO", "page", "set", "--from", str(f))
        self.meta["region1"] = region(pg)
        self.meta["page_text"] = pg.read_text()

    def s_g4(self):
        self.run("DC")
        self.run("RO", "ready", "--round", "1")
        self.run("DC")

    def s_g5(self):
        self.run("RV", "release")

    def s_g6(self):
        for h, c in (("ann", "S-02#L5-6"), ("bob", "S-03#L5-6")):
            self.run("RV", "record", "--packet", "P-acme-01", "--element", "E-X-01", "--handle", h,
                     "--verdict", "yes", "--cite", c)
        self.run("DC", "--signoff")

    def s_g7(self):
        self.run("DC", "--handoff")
        self.run("DC", "--handoff", "--check")
        if self.variant == "off":
            self.meta["prot_after"] = self.prot_state()


def chain(variant="plain", wrapped=False, lay=False, pt=False, page=False):
    k = (variant, wrapped, lay, pt, page)
    if k not in CHAINS:
        CHAINS[k] = Chain(*k)
    return CHAINS[k]


def norm(ans, *roots):
    s = json.dumps(ans, sort_keys=True)
    for r in roots:
        for form in {str(r), str(Path(r).resolve())}:
            s = s.replace(json.dumps(form)[1:-1], "<R>")

    def strip(x):
        if isinstance(x, dict):
            return {k: strip(v) for k, v in x.items() if k != "at"}
        if isinstance(x, list):
            return [strip(v) for v in x]
        return x
    return strip(json.loads(s))


# ================================================================== part 2: oracles, scanners, flows
# ------------------------------------------------------------------ static scan (row 07)
NET_MODS = {"socket", "http", "urllib", "ssl", "ftplib", "smtplib"}
DYN_MODS = {"importlib", "runpy", "ctypes"}
DYN_CALLS = {"__import__", "exec", "eval"}
SCRIPT_STEMS = {Path(v).stem for v in SCRIPT_FILES.values()}
SUBPROCESS_OK = ("DC", "RO", "RV")


def top(m):
    return str(m).lstrip(".").split(".")[0]


def imports_of(tree):
    """(module, line) for every Import and ImportFrom at any depth; relative imports keep their dots."""
    out = []
    for n in ast.walk(tree):
        if isinstance(n, ast.Import):
            out += [(a.name, n.lineno) for a in n.names]
        elif isinstance(n, ast.ImportFrom):
            out.append(("." * n.level + (n.module or ""), n.lineno))
            if n.level and not n.module:
                out += [("." * n.level + a.name, n.lineno) for a in n.names]
    return out


def dyn_calls_of(tree):
    out = []
    for n in ast.walk(tree):
        if isinstance(n, ast.Call):
            f = n.func
            if isinstance(f, ast.Name) and f.id in DYN_CALLS:
                out.append((f.id, n.lineno))
            elif (isinstance(f, ast.Attribute) and f.attr in DYN_CALLS and isinstance(f.value, ast.Name)
                  and f.value.id == "builtins"):
                out.append(("builtins." + f.attr, n.lineno))
    return out


def scan_text(src, which):
    """Rows 07a to 07d on one script's text: {row: [fault, ...]}."""
    r = {"07a": [], "07b": [], "07c": [], "07d": []}
    try:
        tree = ast.parse(src)
    except SyntaxError as e:
        return {k: [f"does not parse: {e.msg}"] for k in r}
    for m, ln in imports_of(tree):
        t = top(m)
        if t in NET_MODS:
            r["07a"].append(f"line {ln}: imports {m}")
        if t == "subprocess" and which not in SUBPROCESS_OK:
            r["07b"].append(f"line {ln}: {which} imports subprocess")
        if m.startswith(".") or t not in sys.stdlib_module_names or t in SCRIPT_STEMS:
            r["07c"].append(f"line {ln}: imports {m}")
        if t in DYN_MODS:
            r["07d"].append(f"line {ln}: imports {m}")
    for name, ln in dyn_calls_of(tree):
        r["07d"].append(f"line {ln}: calls {name}")
    return r


def scan_file(which):
    p = HERE / SCRIPT_FILES[which]
    assert p.is_file(), f"{SCRIPT_FILES[which]} does not exist: nothing to scan"
    src = p.read_text(encoding="utf-8")
    r = scan_text(src, which)
    try:
        n = sum(isinstance(x, (ast.FunctionDef, ast.AsyncFunctionDef)) for x in ast.walk(ast.parse(src)))
    except SyntaxError:
        n = 0
    if n < 3:                      # a negative property proves nothing about a stub with no code in it
        for k in r:
            r[k].append(f"vacuous: the file defines {n} function(s); a stub proves nothing")
    return r


# ------------------------------------------------------------------ event-log oracles (rows 06b, 07e, 08b, 10a)
def net_faults(evs):
    f = []
    for e in evs or []:
        if e.get("t") == "socket":
            f.append("socket event " + str(e.get("e")))
        elif e.get("t") == "import" and e.get("by") == "__main__" and top(e.get("m")) in (NET_MODS | DYN_MODS):
            f.append("import of " + str(e.get("m")))
    return f


def popen_faults(evs, ps, root):
    """Every Popen takes the claim-21 form: a Python, -I, one of the three PS scripts, cwd R."""
    f = []
    ps_real, r_real = os.path.realpath(ps), os.path.realpath(root)
    targets = {os.path.join(ps_real, n) for n in ("ledger.py", "gate_phase.py", "dashboard.py")}
    for e in evs or []:
        if e.get("t") != "popen":
            continue
        a = e.get("argv") or []
        ok = (len(a) >= 3 and os.path.basename(a[0]).lower().startswith("python") and a[1] == "-I"
              and os.path.realpath(a[2]) in targets and e.get("cwd") is not None
              and os.path.realpath(e["cwd"]) == r_real)
        if not ok:
            f.append("popen off the claim-21 form: " + " ".join(a[:3]) + f" cwd={e.get('cwd')}")
    return f


def any_popen(evs, name=None):
    return [e for e in evs or [] if e.get("t") == "popen"
            and (name is None or any(os.path.basename(x) == name for x in (e.get("argv") or [])[:3]))]


def db_open_faults(evs):
    return ["open of " + str(e.get("p")) for e in evs or []
            if e.get("t") == "open" and os.path.basename(str(e.get("p"))).startswith("ledger.db")]


def pt_faults(evs):
    f = []
    for e in evs or []:
        if e.get("t") == "open":
            p = str(e.get("p"))
            if p.endswith("pipeline.toml") or os.path.basename(p) == "pipeline_config.py":
                f.append("open of " + p)
        elif e.get("t") == "import" and top(e.get("m")) == "pipeline_config":
            f.append("import of " + str(e.get("m")))
    return f


def cfg_seen_faults(evs):
    """Vacuity guard: the wrapper must have seen the script read its own config."""
    if evs is None:
        return ["no audit log written"]
    if not any(e.get("t") == "open" and str(e.get("p")).endswith("design-docs.toml") for e in evs):
        return ["audit log holds no open of design-docs.toml (wrapper blind, or the script never read it)"]
    return []


def nopopen_faults(evs):
    """Standalone (no ledger, no dashboard): the skill spawns nothing."""
    return ["subprocess.Popen " + " ".join((e.get("argv") or [])[:3]) for e in any_popen(evs)]


def audit_of(entry):
    lg = entry.get("log")
    return read_audit(lg) if lg is not None else None


# ------------------------------------------------------------------ row 08 and 10 oracles
def prot_faults(before, after):
    f = []
    if not before:
        f.append("no protected file recorded (vacuous)")
    for k in sorted(set(before or {}) | set(after or {})):
        if list((before or {}).get(k) or []) != list((after or {}).get(k) or []):
            f.append("changed " + os.path.basename(k))
    return f


def rows10_faults(log, signoffs, want_replies):
    f = []
    rows = [r for r in signoffs or [] if r.get("element_id") == "E-X-01"]
    if [r.get("owner") for r in rows] != ["ann", "bob"]:
        f.append(f"ledger owners {[r.get('owner') for r in rows]}, want ['ann', 'bob']")
    if any(r.get("verdict") != "yes" for r in rows):
        f.append("a ledger verdict is not yes")
    replies = [x for x in log or [] if x.get("kind") == "reply"]
    ledg = [x for x in log or [] if x.get("kind") == "ledger"]
    if len(replies) != want_replies:
        f.append(f"{len(replies)} reply lines, want {want_replies}")
    if len(ledg) != 2 or [x.get("ledger_row") for x in ledg] != [r.get("id") for r in rows]:
        f.append(f"ledger lines name {[x.get('ledger_row') for x in ledg]}, ledger rows are "
                 f"{[r.get('id') for r in rows]}")
    return f


def plain10_faults(log, ledger_files):
    f = []
    replies = [x for x in log or [] if x.get("kind") == "reply"]
    if len(replies) != 2:
        f.append(f"{len(replies)} reply lines, want 2")
    if any("ledger_row" not in x or x["ledger_row"] is not None for x in replies):
        f.append("a reply line lacks the key ledger_row or holds a value in it (want the key present and null)")
    if any(x.get("kind") == "ledger" for x in log or []):
        f.append("a ledger line exists while standalone")
    if ledger_files:
        f.append("ledger files exist: " + ", ".join(ledger_files))
    return f


def repeat10_faults(a, b):
    f = []
    rows_a = [r for r in a.get("signoffs") or [] if r.get("element_id") == "E-X-01"]
    rows_b = [r for r in b.get("signoffs") or [] if r.get("element_id") == "E-X-01"]
    if rows_b != rows_a:
        f.append(f"E-X-01 signoff rows changed: {len(rows_a)} became {len(rows_b)}")
    led_a = [x for x in a.get("log") or [] if x.get("kind") == "ledger"]
    led_b = [x for x in b.get("log") or [] if x.get("kind") == "ledger"]
    if led_b != led_a:
        f.append(f"ledger lines changed: {len(led_a)} became {len(led_b)}")
    rep_a = [x for x in a.get("log") or [] if x.get("kind") == "reply"]
    rep_b = [x for x in b.get("log") or [] if x.get("kind") == "reply"]
    if len(rep_b) != len(rep_a) + 1:
        f.append(f"reply lines {len(rep_a)} became {len(rep_b)}, want one more")
    return f


def log_lines(R, slug=SLUG):
    p = Path(R) / "docs" / "design" / "review" / f"{slug}-reviews.jsonl"
    if not p.is_file():
        return None
    out = []
    for x in p.read_text().splitlines():
        if x.strip():
            try:
                out.append(json.loads(x))
            except ValueError:
                out.append({"_bad": x})
    return out


def ledger_view(R):
    """Read the ledger through the real ledger.py, never through the skill's Answer."""
    p = subprocess.run([sys.executable, "-I", str(PIPE / "ledger.py"), "--repo", str(R), "--slug", SLUG, "log"],
                       capture_output=True, text=True, cwd=str(OUTSIDE), timeout=60)
    assert p.returncode == 0, f"ledger.py log failed: {p.stderr[-200:]}"
    return json.loads(p.stdout)


def ledger_files(R):
    return sorted(str(p.relative_to(R)) for p in (Path(R) / ".truth").glob("ledger.*")) \
        if (Path(R) / ".truth").is_dir() else []


# ------------------------------------------------------------------ row 09: allowed sets
def allowed(which, args, slug=SLUG, ledger=False):
    """Allowed paths (fnmatch patterns) for one command, from the table of the claim."""
    s = slug
    idx = "docs/design/sources/index.jsonl"
    people, cosidx = f".truth/design-cos/{s}-people.md", f"docs/decisions/{s}-cos-index.jsonl"
    reasons = f".truth/design-cos/{s}-reasons.md"
    decisions, conflicts = f"docs/decisions/{s}-decisions.md", f"docs/decisions/{s}-conflicts.md"
    dims, result = f"docs/decisions/{s}-dimensions.jsonl", f".truth/design-checks/{s}.json"
    rfile, rpage = f"docs/design/rounds/{s}-r[0-9]*.json", ".truth/design-rounds/r*-page.md"
    ranswers, ready = ".truth/design-rounds/r*-answers.md", f"docs/design/rounds/{s}-ready.json"
    packet, stk = f"docs/design/review/{s}-p[0-9]*.json", f".truth/design-review/{s}-p*-*.md"
    log, manifest = f"docs/design/review/{s}-reviews.jsonl", f"docs/design/{s}-design-handoff.json"
    page, ask = "docs/design/build-dashboard.html", f".truth/design-cos/{s}-ask-*.md"
    a = [str(x) for x in args]
    sub = a[0] if a else ""
    sub2 = a[1] if len(a) > 1 else ""
    pats = []
    if which == "SP":
        pats = [] if sub == "next-id" else [idx]
    elif which == "CO":
        if sub == "open" or (sub in ("value", "concern") and sub2 in ("add", "confirm")):
            pats = [people, cosidx]
        elif sub == "decision":
            pats = [decisions]
        elif sub == "park":
            pats = [reasons, cosidx]
        elif sub == "dim":
            pats = [dims, reasons] if sub2 == "waive" else [dims]
        elif sub == "conflict":
            pats = {"add": [conflicts], "agree": [conflicts], "act": [conflicts, reasons],
                    "reader-result": [conflicts, cosidx]}.get(sub2, [])
        elif sub == "ask-draft":
            pats = [ask]
    elif which == "DC":
        if "--signoff" in a:
            pats = [log]
        elif "--handoff-dashboard" in a:
            pats = [page]
        elif "--handoff" in a:
            pats = [] if "--check" in a else [manifest]
        else:                       # group modes, the full run and the gate: the checker may write the result file
            pats = [result]
    elif which == "RO":
        if sub == "start" or (sub == "question" and sub2 == "add"):
            pats = [rfile, rpage]
        elif sub == "answer":
            pats = [ranswers, rfile]
        elif sub == "call":
            pats = [rfile]
        elif sub == "grade":
            pats = [rfile, reasons]
        elif sub == "page":
            pats = [page]
        elif sub == "ready":
            pats = [ready, result]
    elif which == "RV":
        if sub == "release":
            pats = [packet, stk, log]
        elif sub in ("record", "reopen-scan"):
            pats = [log]
        elif sub == "decide":
            pats = [log, reasons]
    pats = pats + [".truth/.gitignore"]
    if ledger and which in SUBPROCESS_OK:   # only a child process may write the ledger; SP and CO spawn none (07b)
        pats += [".truth/ledger.db", ".truth/ledger.jsonl"]
    return pats


def allowed_faults(diff, pats):
    f = []
    for kind in ("added", "modified", "removed"):
        for p in diff.get(kind, []):
            if not any(fnmatch.fnmatchcase(p, g) for g in pats):
                f.append(f"{kind} {p}")
    for d in list(diff.get("added_dirs", [])) + list(diff.get("removed_dirs", [])):
        parts = d.split("/")
        if not any(len(parts) < len(g.split("/")) and all(fnmatch.fnmatchcase(x, y)
                                                          for x, y in zip(parts, g.split("/"))) for g in pats):
            f.append(f"dir {d}")
    return f


def writes_something(diff):
    return bool(diff.get("added") or diff.get("modified"))


# ------------------------------------------------------------------ slug T flow (rows 09b, 09c)
def t_flow(R):
    """Slug T's intake, register and element checks on a repo that already holds slug S's G7 state.
    Returns [(label, out, diff, which, args)]; each call must exit 0 with one JSON line."""
    res = []

    def step(which, *args):
        args = [str(a) for a in args]
        before = snap(R)
        o = call(which, R, *args, slug=TSLUG)
        res.append((f"{which} {' '.join(args)}"[:70], o, diff_snap(before, snap(R)), which, args))
        if o.code != 0 or not o.one_json():
            raise StepFail(f"[slug {TSLUG}, seed {SEED}] '{which} {' '.join(args)[:60]}' wanted exit 0 and one "
                           f"JSON line; got {o.brief()}")

    step("DC", "--only", "sources")
    step("CO", "open")
    step("CO", "value", "add", "--handle", "own", "--text", phrase("tv-own"), "--cite", "S-01#L1-2",
         "--status", "confirmed")
    step("CO", "value", "add", "--handle", "ann", "--text", phrase("tv-ann"), "--cite", "S-02#L1-2")
    step("CO", "value", "add", "--handle", "bob", "--text", phrase("tv-bob"), "--cite", "S-03#L1-2")
    step("CO", "concern", "add", "--handle", "ann", "--value", "VAL-ann-01", "--cite", "S-02#L3-4",
         "--text", "What if " + phrase("tc-ann"))
    step("CO", "concern", "add", "--handle", "bob", "--value", "VAL-bob-01", "--cite", "S-03#L3-4",
         "--text", "What if " + phrase("tc-bob"))
    step("CO", "decision", "add", "--area", "Z", "--title", "t", "--intent", "every " + phrase("tintent"),
         "--concern", "CON-ann-01", "--concern", "CON-bob-01")
    step("CO", "decision", "confirm", "--id", "D-Z-01", "--cite", "S-01#L5-6")
    step("DC", "--only", "register")
    put(Path(R) / "docs" / "design" / f"{TSLUG}-design.md", design_doc("tintent", "tg3", area="Z"))
    for g in ("sources", "register", "elements"):
        step("DC", "--only", g)
    return res


# ------------------------------------------------------------------ known-bad sample oracles (B_f self-checks)
def mk_out(s):
    return Out(["fixture"], s.get("exit"), s.get("stdout", ""), s.get("stderr", ""))


def _flat(d):
    return [x for v in d.values() for x in v]


ORACLES = {
    "usage": lambda s: usage_faults(mk_out(s), bool(s.get("changed"))),
    "twin": lambda s: twin_faults(mk_out(s)),
    "refusal": lambda s: refusal_faults(mk_out(s), bool(s.get("changed")), tuple(s.get("names", ())),
                                        tuple(s.get("absent", ()))),
    "ok": lambda s: ok_faults(mk_out(s)),
    "scan": lambda s: _flat({k: v for k, v in scan_text(s["src"], s["which"]).items()
                             if k in s.get("rows", ["07a", "07b", "07c", "07d"])}),
    "net": lambda s: net_faults(s["events"]),
    "popen": lambda s: popen_faults(s["events"], s["ps"], s["root"]),
    "db": lambda s: db_open_faults(s["events"]),
    "pt": lambda s: pt_faults(s["events"]),
    "cfgseen": lambda s: cfg_seen_faults(s["events"]),
    "nopopen": lambda s: nopopen_faults(s["events"]),
    "dim3": lambda s: dim_faults(mk_out(s), 3),
    "dim4": lambda s: dim_faults(mk_out(s), 4),
    "protected": lambda s: prot_faults(s["before"], s["after"]),
    "allowed": lambda s: allowed_faults(s["diff"], allowed(s["which"], s["args"], s.get("slug", SLUG),
                                                           bool(s.get("ledger")))),
    "rows10": lambda s: rows10_faults(s["log"], s["signoffs"], s["want"]),
    "plain10": lambda s: plain10_faults(s["log"], s["files"]),
    "repeat10": lambda s: repeat10_faults(s["a"], s["b"]),
    "token": lambda s: ["a token starting DEMO- is in the text"] if DEMO_TOKEN.search(s["text"].encode("utf-8")) else [],
    "same": lambda s: [] if s["a"] == s["b"] else ["the two sides differ"],
    "nonempty": lambda s: [] if s["items"] else ["empty list"],
}


# ================================================================== part 3: tables, helpers, tests
def fail_if(faults, head, n=10):
    assert not faults, f"{head}: {len(faults)} fault(s) [seed {SEED}]\n  " + "\n  ".join(str(x)[:300] for x in faults[:n])


def reach(ch, state, faults):
    """A fresh scratch copy of the chain at `state`; a chain that cannot get there is a fault, never a skip."""
    try:
        return ch.fresh(state)
    except StepFail as e:
        m = f"state {state} unreachable: {str(e)[:260]}"
        if m not in faults:
            faults.append(m)
        return None


def must(R, which, *args, scripts=None, slug=SLUG):
    o = call(which, R, *args, slug=slug, scripts=scripts)
    if o.code != 0 or not o.one_json():
        raise StepFail(f"[seed {SEED}] {which} {' '.join(str(a) for a in args)[:70]} wanted exit 0 and one "
                       f"JSON line; got {o.brief()}")
    return o


VARIANT_CFG.update({"dt0": {"dim_trigger": 0}, "dtoff": {"dim_trigger": "off"}, "dt1": {"dim_trigger": 1},
                    "mr1": {"max_rounds": 1}, "mn1": {"max_no": 1}, "lw6": {"leak_words": 6}})


# ---- config breakers: each takes the config dict and changes it in place
def m_set(k, v):
    return lambda d: d.__setitem__(k, v)


def m_drop(k):
    return lambda d: d.pop(k)


def m_stk(k, v, i=0):
    return lambda d: d["stakeholders"][i].__setitem__(k, v)


def m_own(h):
    return lambda d: d["owner"].__setitem__("handle", h)


def m_root(k, v):
    return lambda d: d["roots"].__setitem__(k, v)


# ---- appliers: break a scratch repo; return a restore function, or None to rewrite the exact good config
def ap_cfg(mut):
    def ap(R, ch):
        write_cfg(R, cfg_text(ch.variant, mut))
    return ap


def ap_text(text):
    def ap(R, ch):
        write_cfg(R, text)
    return ap


def ap_link(R, ch):
    out = WORK / "outside-sources"
    out.mkdir(exist_ok=True)
    (Path(R) / "linked").symlink_to(out)
    write_cfg(R, cfg_text(ch.variant, m_set("sources_dir", "linked")))


def ap_absent(R, ch):
    (Path(R) / ".truth" / "design-docs.toml").unlink()


def ap_ps_lacks(name):
    def ap(R, ch):
        (Path(R) / "pipe" / name).unlink()
        return lambda R2: shutil.copy2(PIPE / name, Path(R2) / "pipe" / name)
    return ap


def ap_ps_default_gone(R, ch):
    shutil.rmtree(Path(R) / "skills" / "pipeline")
    return lambda R2: pipe_copy(Path(R2) / "skills" / "pipeline" / "scripts")


# One call per script, with the chain state where that call works under a good config.
CALL05 = {"SP": ("g0", ["next-id"]),
          "CO": ("g1o", ["value", "add", "--handle", "own", "--text", phrase("v-own"), "--cite", "S-01#L1-2",
                         "--status", "confirmed"]),
          "DC": ("g1", ["--only", "sources"]),
          "RO": ("g3", ["start", "--drafter-model", "m1", "--cause", "S-04#L1-2"]),
          "RV": ("g4", ["release"])}

BAD05 = {
    "05a": [("unknown top-level key color", ap_cfg(m_set("color", "x"))),
            ("unknown stakeholder key email", ap_cfg(m_stk("email", "x"))),
            ("schema missing", ap_cfg(m_drop("schema"))),
            ("schema truth-design-docs/2", ap_cfg(m_set("schema", "truth-design-docs/2")))],
    "05b": [("ledger = 1", ap_cfg(m_set("ledger", 1))),
            ("max_rounds = 2.0", ap_cfg(m_set("max_rounds", 2.0))),
            ("read_tools is a string", ap_cfg(m_set("read_tools", "reader-a"))),
            ("commit_register = yes", ap_cfg(m_set("commit_register", "yes"))),
            ("commit_answers = 1", ap_cfg(m_set("commit_answers", 1)))],
    "05c": [("leak_words = 5", ap_cfg(m_set("leak_words", 5))),
            ("max_rounds = 0", ap_cfg(m_set("max_rounds", 0))),
            ("max_no = 0", ap_cfg(m_set("max_no", 0))),
            ("dim_trigger = -1", ap_cfg(m_set("dim_trigger", -1))),
            ("dim_trigger = never", ap_cfg(m_set("dim_trigger", "never"))),
            ("signs = some", ap_cfg(m_stk("signs", "some"))),
            ("signs = [all]", ap_cfg(m_stk("signs", ["all"])))],
    "05d": [("stakeholder adv", ap_cfg(m_stk("handle", "adv"))),
            ("owner adv", ap_cfg(m_own("adv"))),
            ("two stakeholders ann", ap_cfg(m_stk("handle", "ann", 1))),
            ("owner and stakeholder ann", ap_cfg(m_own("ann"))),
            ("handle Ann", ap_cfg(m_stk("handle", "Ann"))),
            ("handle a-b", ap_cfg(m_stk("handle", "a-b")))],
    "05e": [("sources_dir /abs", ap_cfg(m_set("sources_dir", "/abs"))),
            ("sources_dir ../x", ap_cfg(m_set("sources_dir", "../x"))),
            ("sources_dir link out of the repo", ap_link),
            ("page /abs.html", ap_cfg(m_set("page", "/abs.html"))),
            ("root up ../up", ap_cfg(m_root("up", "../up"))),
            ("pipeline_scripts /abs", ap_cfg(m_set("pipeline_scripts", "/abs")))],
    "05f": [("pipeline_scripts lacks ledger.py", ap_ps_lacks("ledger.py")),
            ("pipeline_scripts lacks gate_phase.py", ap_ps_lacks("gate_phase.py"))],
    "05g": [("config file absent", ap_absent),
            ("config is invalid TOML", ap_text("schema = \n"))],
}
ACCEPT05 = [("dim_trigger = 0", "dt0", "g5"), ('dim_trigger = "off"', "dtoff", "g5"),
            ("dim_trigger = 1", "dt1", "g5"), ("max_rounds = 1", "mr1", "g5"),
            ("max_no = 1", "mn1", "g5"), ("leak_words = 6", "lw6", "g5")]


def usage_case(ch, which, label, bad, faults, calls=None):
    """Break the config with `bad`; the call gives the usage triple; the twin (config restored) gives a
    non-usage exit and one JSON line."""
    state, args = (calls or CALL05)[which]
    R = reach(ch, state, faults)
    if R is None:
        return
    try:
        restore = bad(R, ch)
        pre = snap(R)
        o = call(which, R, *args, scripts=ch.scripts)
        faults += [f"{label} / {which}: {x}" for x in usage_faults(o, snap(R) != pre)]
        if restore is None:
            write_cfg(R, cfg_text(ch.variant))
        else:
            restore(R)
        t = call(which, R, *args, scripts=ch.scripts)
        faults += [f"{label} / {which} twin: {x}" for x in twin_faults(t)]
    finally:
        drop(R)


def usage_row(row, ch):
    faults = []
    for label, bad in BAD05[row]:
        for which in CALL05:
            usage_case(ch, which, f"{row} {label}", bad, faults)
    return faults


def dim_flow(R, n):
    """From the g2a state (two concerns): n concerns in all, one decision that cites them, then the register group."""
    must(R, "CO", "concern", "add", "--handle", "ann", "--value", "VAL-ann-01", "--cite", "S-02#L5-6",
         "--text", "What if " + phrase("dim-c3"))
    ids = ["CON-ann-01", "CON-bob-01", "CON-ann-02"]
    if n >= 4:
        must(R, "CO", "concern", "add", "--handle", "bob", "--value", "VAL-bob-01", "--cite", "S-03#L5-6",
             "--text", "What if " + phrase("dim-c4"))
        ids.append("CON-bob-02")
    a = ["decision", "add", "--area", "X", "--title", "t", "--intent", "every " + phrase("dim-int")]
    for c in ids:
        a += ["--concern", c]
    must(R, "CO", *a)
    must(R, "CO", "decision", "confirm", "--id", "D-X-01", "--cite", "S-01#L5-6")
    must(R, "DC", "--only", "sources")
    return call("DC", R, "--only", "register")


# ---- the tests of claim C-DDS-05 (row 05a to 05i)
def test_05a_unknown_or_missing_keys():
    """@claim C-DDS-05  row 05a: an unknown key, a missing schema or a wrong schema gives the usage triple."""
    fail_if(usage_row("05a", chain("plain")), "05a")


def test_05b_wrong_types():
    """@claim C-DDS-05  row 05b: a value of the wrong type gives the usage triple from every script."""
    fail_if(usage_row("05b", chain("plain")), "05b")


def test_05c_out_of_range_values():
    """@claim C-DDS-05  row 05c: leak_words under 6, a max_* under 1, a bad dim_trigger or a bad signs value (a string other than all, or a list holding all) gives the usage triple."""
    fail_if(usage_row("05c", chain("plain")), "05c")


def test_05d_bad_or_duplicate_handles():
    """@claim C-DDS-05  row 05d: adv, a duplicate or a malformed handle gives the usage triple."""
    fail_if(usage_row("05d", chain("plain")), "05d")


def test_05e_absolute_or_escaping_paths():
    """@claim C-DDS-05  row 05e: an absolute path, a .. path or a link leaving the repo gives the usage triple."""
    fail_if(usage_row("05e", chain("plain")), "05e")


def test_05f_ledger_true_needs_the_pipeline_scripts():
    """@claim C-DDS-05  row 05f: ledger = true with a pipeline_scripts folder lacking a script gives the usage triple."""
    fail_if(usage_row("05f", chain("L", True, True, False, True)), "05f")


def test_05g_config_file_absent_or_invalid():
    """@claim C-DDS-05  row 05g: a missing config file and an invalid TOML file give the usage triple."""
    fail_if(usage_row("05g", chain("plain")), "05g")


MIN05 = [("SP", ["next-id"]), ("DC", ["--only", "sources"])]


class Logged:
    """One logged chain step, shaped like an Out for ok_faults."""
    def __init__(self, e):
        self.code, self.ans = e["code"], e["ans"]


def test_05h_boundary_values_accepted():
    """@claim C-DDS-05  row 05h: boundary values load (exit 0, one JSON line, ok true) through the whole chain to g5, so all five scripts (SP, CO, DC, RO, RV) read dim_trigger 0, "off" and 1; schema plus [owner] runs SP next-id and DC --only sources with exit 0 and ok true."""
    faults = []
    for label, var, state in ACCEPT05:
        ch = chain(var)
        try:
            ch.at(state)          # every step of the chain must exit 0 with one JSON line
        except StepFail as e:
            faults.append(f"{label}: {str(e)[:260]}")
            continue
        faults += [f"{label}: {x}" for e in ch.log_to(state) for x in ok_faults(Logged(e))]
    for which, args in MIN05:
        R = WORK / f"min-{which}" / "r"
        R.mkdir(parents=True)
        git(R, "init", "-q")
        write_cfg(R, 'schema = "truth-design-docs/1"\n\n[owner]\nhandle = "own"\n')
        faults += [f"schema + owner only / {which}: {x}" for x in ok_faults(call(which, R, *args))]
        drop(R)
    fail_if(faults, "05h")


def test_05i_defaults_from_behaviour():
    """@claim C-DDS-05  row 05i: the defaults show in behaviour (index path, people file, dim_trigger 3, scripts folder)."""
    faults = []
    ch = chain("plain")
    R = reach(ch, "g2a", faults)
    if R is not None:
        try:
            idx = R / "docs" / "design" / "sources" / "index.jsonl"
            n = len([x for x in idx.read_text().splitlines() if x.strip()]) if idx.is_file() else None
            if n != 4:
                faults.append(f"default index docs/design/sources/index.jsonl holds {n} lines, want 4")
            if not (R / ".truth" / "design-cos" / "acme-people.md").is_file():
                faults.append("default people file .truth/design-cos/acme-people.md missing")
            if (R / "docs" / "decisions" / "acme-people.md").exists():
                faults.append("people file sits in docs/decisions although commit_register defaults to false")
        finally:
            drop(R)
    for n in (3, 4):
        R = reach(ch, "g2a", faults)
        if R is None:
            break
        try:
            faults += dim_faults(dim_flow(R, n), n)
        except StepFail as e:
            faults.append(str(e)[:300])
        finally:
            drop(R)
    chd = chain("LD")
    for which in CALL05:
        usage_case(chd, which, "05i ledger = true without a pipeline_scripts key", ap_ps_default_gone, faults)
    fail_if(faults, "05i")


# ================================================================== part 4: rows 06 to 10, self-checks
def walk(ch, state, faults):
    """The calls a chain made up to `state`; a chain that cannot get there is a fault, never a skip."""
    try:
        return ch.log_to(state)
    except StepFail as e:
        m = f"state {state} unreachable: {str(e)[:260]}"
        if m not in faults:
            faults.append(m)
        return None


def saved(ch, state, faults):
    """The saved scratch copy of a chain state (read only); None plus a fault when the chain cannot get there."""
    try:
        return ch.at(state)
    except StepFail as e:
        m = f"state {state} unreachable: {str(e)[:260]}"
        if m not in faults:
            faults.append(m)
        return None


def argv_parts(o):
    """(which, slug, args) of a recorded call."""
    a = o.argv
    which = next(k for k, v in SCRIPT_FILES.items() if a[3].endswith(v) or (len(a) > 4 and a[4].endswith(v)))
    i = a.index("--slug") if "--slug" in a else None
    j = a.index("--repo") + 2
    if i is not None:
        return which, a[i + 1], a[i + 2:]
    return which, SLUG, a[j:]


def check_fixture(cid, rows, labels=None):
    """A known-bad fixture reads red where it must and green where it must; the test's tables match it."""
    fx = fixture(cid)
    f = []
    for k, want in (("claim", cid), ("lane", "config"), ("doc", "docs/specs/design-docs-skill-claims.md")):
        if fx.get(k) != want:
            f.append(f"fixture {k} is {fx.get(k)!r}, want {want!r}")
    if not str(fx.get("why", "")).strip():
        f.append("fixture has no why")
    cases = fx.get("cases") or {}
    for row in rows:
        c = cases.get(row)
        if not isinstance(c, dict):
            f.append(f"fixture has no case for row {row}")
            continue
        if labels is not None and c.get("labels") != labels.get(row):
            f.append(f"row {row}: the fixture's labels differ from the test's table")
        for k in ("setup", "expect"):
            if not str(c.get(k, "")).strip():
                f.append(f"row {row}: no {k} text")
        for kind, items in (("red", c.get("red") or []), ("green", c.get("green") or [])):
            if not items:
                f.append(f"row {row}: no {kind} sample")
            for i, s in enumerate(items):
                key = s.get("oracle") or c.get("oracle")
                if key not in ORACLES:
                    f.append(f"row {row} {kind} sample {i}: unknown oracle {key!r}")
                    continue
                try:
                    got = ORACLES[key](s)
                except Exception as e:  # a crash never reads as red
                    f.append(f"row {row} {kind} sample {i} ({s.get('note', '')}): oracle crashed: {e!r}")
                    continue
                if kind == "red" and not got:
                    f.append(f"row {row} red sample {i} ({s.get('note', '')}) reads green under {key}")
                if kind == "green" and got:
                    f.append(f"row {row} green sample {i} ({s.get('note', '')}) reads red under {key}: {got[:2]}")
    muts = fx.get("mutants") or []
    if not muts:
        f.append("fixture lists no mutant")
    named = set()
    for m in muts:
        tr = m.get("turns_red") or []
        if not tr or not m.get("fault") or not m.get("id"):
            f.append(f"mutant {m.get('id')!r} lacks a fault text or names no row")
        for r in tr:
            if r not in cases:
                f.append(f"mutant {m.get('id')} names row {r}, which has no case")
            if not m.get("universal"):
                named.add(r)
    for row in rows:
        if row not in named:
            f.append(f"no planted mutant names row {row}")
    return f


# ---- the tests of claim C-DDS-06 (rows 06a to 06c)
def test_06a_garbage_pipeline_config_changes_no_answer():
    """@claim C-DDS-06  row 06a: with a garbage .truth/pipeline.toml in the repo, every Answer of G0 to G7 stays equal."""
    faults = []
    base, pt = chain("plain"), chain("plain", pt=True)
    a, b = walk(base, "g7", faults), walk(pt, "g7", faults)
    if a is not None and b is not None:
        if len(a) < 20:
            faults.append(f"vacuous: only {len(a)} calls compared")
        if len(a) != len(b):
            faults.append(f"the two flows ran {len(a)} and {len(b)} calls")
        for x, y in zip(a, b):
            if x["label"] != y["label"]:
                faults.append(f"flows diverge at {x['label'][:50]} / {y['label'][:50]}")
                break
            if x["code"] != y["code"] or norm(x["ans"], base.root) != norm(y["ans"], pt.root):
                faults.append(f"{x['label'][:60]}: exit {x['code']} / {y['code']} or the Answers differ")
        if (pt.at("g7") / ".truth" / "pipeline.toml").read_bytes() != b"{{{ not toml":
            faults.append("the skill changed .truth/pipeline.toml")
    fail_if(faults, "06a")


def test_06b_no_open_of_pipeline_toml_and_no_import_of_pipeline_config():
    """@claim C-DDS-06  row 06b: the audit log of the second flow holds no open of pipeline.toml, no import of pipeline_config."""
    faults = []
    ch = chain("plain", True, False, True)
    log = walk(ch, "g7", faults)
    if log is not None:
        if len(log) < 20:
            faults.append(f"vacuous: only {len(log)} audit logs")
        for e in log:
            evs = audit_of(e)
            faults += [f"{e['label'][:50]}: {x}" for x in cfg_seen_faults(evs) + pt_faults(evs)]
    fail_if(faults, "06b")


def test_06_live_pipeline_config_flags_private_models_B_o():
    """@claim C-DDS-06  B_o: the live pipeline_config.py rejects the key private_models, so that key lives in the skill's config alone."""
    bo = fixture("C-DDS-06")["b_o"]
    R = WORK / "bo06" / "r"
    R.mkdir(parents=True)
    git(R, "init", "-q")
    put(R / ".truth" / "pipeline.toml", bo["config"])
    argv = [a.replace("{PY}", sys.executable).replace("{PIPE}", str(PIPE)).replace("{R}", str(R)) for a in bo["argv"]]
    p = subprocess.run(argv, capture_output=True, text=True, cwd=str(OUTSIDE), timeout=60)
    try:
        ans = json.loads(p.stdout)
    except ValueError:
        ans = None
    want = bo["expect_finding"]
    hits = [x for x in (ans or {}).get("findings", []) if isinstance(x, dict)
            and x.get("code") == want["code"] and x.get("key") == want["key"]]
    faults = []
    if p.returncode != bo["expect_exit"]:
        faults.append(f"live pipeline_config.py exit {p.returncode}, want {bo['expect_exit']}")
    if not hits:
        faults.append(f"live pipeline_config.py raised no {want['code']} finding for {want['key']}")
    fail_if(faults, "06 B_o")
    shutil.rmtree(R.parent, ignore_errors=True)


# ---- the tests of claim C-DDS-07 (rows 07a to 07f)
def scan_rows(row):
    faults = []
    for which in SCRIPT_FILES:
        try:
            faults += [f"{SCRIPT_FILES[which]}: {x}" for x in scan_file(which)[row]]
        except AssertionError as e:
            faults.append(str(e))
    return faults


def test_07a_no_network_import_at_any_depth():
    """@claim C-DDS-07  row 07a: no Import or ImportFrom, at any depth, names socket, http, urllib, ssl, ftplib or smtplib."""
    fail_if(scan_rows("07a"), "07a")


def test_07b_subprocess_only_in_check_round_review():
    """@claim C-DDS-07  row 07b: subprocess is imported by the check, round and review scripts only."""
    fail_if(scan_rows("07b"), "07b")


def test_07c_stdlib_only_and_no_sibling_import():
    """@claim C-DDS-07  row 07c: every imported top-level module sits in sys.stdlib_module_names; none names one of the five scripts."""
    fail_if(scan_rows("07c"), "07c")


def test_07d_no_dynamic_import_or_eval():
    """@claim C-DDS-07  row 07d: no call of __import__, exec or eval; no import of importlib, runpy or ctypes."""
    fail_if(scan_rows("07d"), "07d")


def test_07e_audit_log_shows_no_network_and_only_allowed_spawns():
    """@claim C-DDS-07  row 07e: under the audit wrapper G0 to G7 logs no socket event, no banned import, and Popen only in L and D with an allowed target."""
    faults = []
    ch = chain("plain", True)
    log = walk(ch, "g7", faults)
    if log is not None:
        if len(log) < 20:
            faults.append(f"vacuous: only {len(log)} audit logs in the standalone flow")
        for e in log:
            evs = audit_of(e)
            faults += [f"standalone {e['label'][:48]}: {x}" for x in net_faults(evs) + cfg_seen_faults(evs)]
            faults += [f"standalone {e['label'][:48]}: {x}" for x in nopopen_faults(evs)]
    chl = chain("L", True, True, False, True)
    logl = walk(chl, "g7", faults)
    if logl is not None:
        spawns = 0
        for e in logl:
            evs = audit_of(e)
            faults += [f"L {e['label'][:48]}: {x}" for x in
                       net_faults(evs) + cfg_seen_faults(evs) + popen_faults(evs, chl.root / "pipe", chl.root)]
            spawns += len(any_popen(evs, "ledger.py"))
        if not spawns:
            faults.append("vacuous: the L flow logged no ledger.py spawn")
    R = reach(chl, "g7", faults)
    if R is not None:
        try:
            put(R / "pipe" / "dashboard.py", SPY_SRC % str(WORK / "spy-07e.jsonl"))
            lg = AUDIT_ROOT / "d-07e.log"
            o = call("DC", R, "--handoff-dashboard", scripts=chl.scripts, wrapper=wrapper_path(), log=lg)
            evs = read_audit(lg)
            faults += [f"D: {x}" for x in ok_faults(o) + net_faults(evs) + cfg_seen_faults(evs)
                       + popen_faults(evs, R / "pipe", R)]
            if not any_popen(evs, "dashboard.py"):
                faults.append("vacuous: D logged no dashboard.py spawn")
        finally:
            drop(R)
    fail_if(faults, "07e")


CLEAN07 = ("import json\nimport os\n\n\ndef one():\n    return json.dumps({})\n\n\ndef two():\n    return os.getcwd()\n"
           "\n\ndef three():\n    return 3\n")
SCAN_MUTANTS = [
    ("urllib.request imported inside a function", "CO",
     CLEAN07 + "\n\ndef fetch():\n    import urllib.request\n    return urllib.request\n", ["07a"]),
    ("from http import client", "DC", "from http import client\n" + CLEAN07, ["07a"]),
    ("import socket at the top", "RV", "import socket\n" + CLEAN07, ["07a"]),
    ("import ssl inside a method", "RO", CLEAN07 + "\n\nclass K:\n    def m(self):\n        import ssl\n", ["07a"]),
    ("importlib.import_module of socket", "RO",
     "import importlib\n" + CLEAN07 + "\n\ndef dyn():\n    return importlib.import_module(\"socket\")\n", ["07d"]),
    ("subprocess imported in the intake script", "SP", "import subprocess\n" + CLEAN07, ["07b"]),
    ("subprocess imported inside a function of the cos script", "CO",
     CLEAN07 + "\n\ndef run():\n    import subprocess\n    return subprocess\n", ["07b"]),
    ("import requests", "RV", "import requests\n" + CLEAN07, ["07c"]),
    ("import design_cos in the check script", "DC", "import design_cos\n" + CLEAN07, ["07c"]),
    ("relative import of a sibling", "RO", "from . import design_cos\n" + CLEAN07, ["07c"]),
    ("eval call", "SP", CLEAN07 + "\n\ndef e():\n    return eval(\"1\")\n", ["07d"]),
    ("exec call", "CO", CLEAN07 + "\n\ndef e():\n    exec(\"x = 1\")\n", ["07d"]),
    ("__import__ call", "DC", CLEAN07 + "\n\ndef e():\n    return __import__(\"os\")\n", ["07d"]),
    ("ctypes import", "RV", "import ctypes\n" + CLEAN07, ["07d"]),
    ("runpy import", "RO", "import runpy\n" + CLEAN07, ["07d"]),
]
CLEAN_TEXTS = [("clean intake script", "SP", CLEAN07),
               ("subprocess in the check script", "DC", "import subprocess\n" + CLEAN07),
               ("subprocess in the round script", "RO", "import subprocess\n" + CLEAN07),
               ("subprocess in the review script", "RV", "import subprocess\n" + CLEAN07)]


def test_07f_scanner_flags_planted_faults_and_passes_clean_text():
    """@claim C-DDS-07  row 07f: the scanner flags a mutant with a function-level urllib import and one with importlib.import_module; clean text passes."""
    faults = []
    for label, which, src, rows in SCAN_MUTANTS:
        r = scan_text(src, which)
        for row in rows:
            if not r[row]:
                faults.append(f"{label}: row {row} did not flag")
        for row, got in r.items():
            if row not in rows and got:
                faults.append(f"{label}: row {row} flagged by mistake: {got[0]}")
    for label, which, src in CLEAN_TEXTS:
        faults += [f"{label}: flagged {k}: {v[0]}" for k, v in scan_text(src, which).items() if v]
    fail_if(faults, "07f")


# ---- the tests of claim C-DDS-08 (rows 08a to 08f)
def test_08a_protected_files_keep_bytes_mode_and_mtime():
    """@claim C-DDS-08  row 08a: G0 to G7 with ledger = false, copies of the pipeline scripts and a read-only ledger.db leave each file equal in sha256, mode and mtime."""
    faults = []
    ch = chain("off")
    if walk(ch, "g7", faults) is not None:
        before, after = ch.meta.get("prot_before"), ch.meta.get("prot_after")
        if len(before or {}) < 7:
            faults.append(f"vacuous: only {len(before or {})} protected files recorded, want at least 7")
        if not any(k.endswith("ledger.db") for k in before or {}):
            faults.append("vacuous: the planted ledger.db was not recorded")
        faults += prot_faults(before, after)
        if (ch.at("g7") / ".truth" / "ledger.db").stat().st_mode & 0o222:
            faults.append("ledger.db is writable now (mode changed from 0444)")
    fail_if(faults, "08a")


def test_08b_the_skill_process_never_opens_ledger_db():
    """@claim C-DDS-08  row 08b: in L under the audit wrapper no open event names a path ending ledger.db in the skill's own process."""
    faults = []
    ch = chain("L", True, True, False, True)
    log = walk(ch, "g7", faults)
    if log is not None:
        if len(log) < 20:
            faults.append(f"vacuous: only {len(log)} audit logs")
        spawned = 0
        for e in log:
            evs = audit_of(e)
            faults += [f"{e['label'][:48]}: {x}" for x in cfg_seen_faults(evs) + db_open_faults(evs)]
            spawned += len(any_popen(evs, "ledger.py"))
        if not spawned:
            faults.append("vacuous: no call spawned ledger.py, so the ledger never came into play")
        R = saved(ch, "g6", faults)
        if R is not None and not [x for x in ledger_files(R) if x.endswith("ledger.db")]:
            faults.append("vacuous: the L flow left no .truth/ledger.db at G6; nothing stood to be opened")
    fail_if(faults, "08b")


def test_08c_page_data_region_survives_page_set_and_handoff_dashboard():
    """@claim C-DDS-08  row 08c: the page's data region keeps its bytes across RO page set --from F and across DC --handoff-dashboard run with a spy that writes nothing, each call exiting 0."""
    faults = []
    ch = chain("L", True, True, False, True)
    if walk(ch, "g4g", faults) is not None:
        m = ch.meta
        if m.get("region0") is None or m.get("region0") != m.get("region1"):
            faults.append("the data region changed across RO page set --from F")
        if m.get("F_region") == m.get("region0"):
            faults.append("vacuous: F's own region equals the page's region, so a splice of F would not show")
        if m.get("F_edit") is None or m.get("F_edit") not in m.get("page_text", ""):
            faults.append("vacuous: F's edit outside the region did not land, so page set did nothing")
    R = reach(ch, "g7", faults)
    if R is not None:
        try:
            put(R / "pipe" / "dashboard.py", SPY_SRC % str(WORK / "spy-08c.jsonl"))
            pg = R / Chain.PAGE
            try:
                r0 = region(pg)
            except AssertionError as e:
                faults.append(str(e))
                r0 = None
            o = call("DC", R, "--handoff-dashboard", scripts=ch.scripts)
            if o.code != 0 or not o.one_json():
                faults.append(f"DC --handoff-dashboard did not run: {o.brief()}")
            spy = WORK / "spy-08c.jsonl"
            if not spy.is_file() or not spy.read_text().strip():
                faults.append("vacuous: the dashboard spy logged no call")
            try:
                if r0 is not None and region(pg) != r0:
                    faults.append("the data region changed across DC --handoff-dashboard")
            except AssertionError as e:
                faults.append(str(e))
        finally:
            drop(R)
    fail_if(faults, "08c")


def add_decision(R, ch):
    must(R, "CO", "decision", "add", "--area", "X", "--title", "t", "--intent", "every " + phrase("d08-intent"),
         "--concern", "CON-ann-01", "--concern", "CON-bob-01", scripts=ch.scripts)


RECORD08 = ["record", "--packet", "P-acme-01", "--element", "E-X-01", "--handle", "ann", "--verdict", "yes",
            "--cite", "S-02#L5-6"]
CALL08 = ["call", "--round", "1", "--role", "grader", "--model", "m3"]
DEMO08 = [
    ("08d confirm --id DEMO-X-01", "g2a", "CO", ["decision", "confirm", "--id", "DEMO-X-01", "--cite", "S-01#L5-6"],
     ["decision", "confirm", "--id", "D-X-01", "--cite", "S-01#L5-6"], add_decision),
    ("08d record --decision DEMO-1", "g5", "RV", RECORD08 + ["--decision", "DEMO-1"],
     RECORD08 + ["--decision", "D-X-01"], None),
    ("08d call --input DEMO-X-01", "g4g", "RO", CALL08 + ["--input", "DEMO-X-01"],
     CALL08 + ["--input", "E-X-01"], None),
]
LABELS08 = {"08d": [d[0] for d in DEMO08]}


def test_08d_demo_ids_get_the_refusal_triple():
    """@claim C-DDS-08  row 08d: confirm, record and call with a DEMO- id each give the refusal triple (exit 1, never exit 2); the same call with a real id exits 0."""
    faults = []
    ch = chain("plain")
    for label, state, which, bad, good, setup in DEMO08:
        R = reach(ch, state, faults)
        if R is None:
            continue
        try:
            if setup:
                setup(R, ch)
            before = snap(R)
            o = call(which, R, *bad, scripts=ch.scripts)
            faults += [f"{label}: {x}" for x in refusal_faults(o, snap(R) != before)]
            t = call(which, R, *good, scripts=ch.scripts)
            faults += [f"{label} twin: {x}" for x in ok_faults(t)]
        except StepFail as e:
            faults.append(f"{label}: {str(e)[:260]}")
        finally:
            drop(R)
    fail_if(faults, "08d")


DEMO_TOKEN = re.compile(rb"(?<![A-Za-z0-9_-])DEMO-")


def demo_hits(root):
    """(files scanned, files holding a token starting DEMO-) under root, outside .git/."""
    n, hits = 0, []
    for dp, dn, fn in os.walk(root):
        dn[:] = [d for d in dn if d != ".git"]
        for f in fn:
            p = Path(dp) / f
            if p.is_symlink():
                continue
            n += 1
            if DEMO_TOKEN.search(p.read_bytes()):
                hits.append(str(p.relative_to(root)))
    return n, hits


def test_08e_no_file_holds_a_demo_id_after_g7():
    """@claim C-DDS-08  row 08e: after G7 no file under R outside .git/ holds a token starting DEMO- (a D-DEMO- id does not count)."""
    faults = []
    R = saved(chain("plain"), "g7", faults)
    if R is not None:
        n, hits = demo_hits(R)
        if n < 10:
            faults.append(f"vacuous: only {n} files scanned")
        if not (R / "docs" / "design" / f"{SLUG}-design-handoff.json").is_file():
            faults.append("vacuous: the handoff manifest is missing at G7")
        faults += [f"{h} holds a DEMO- token" for h in hits]
    fail_if(faults, "08e")


def test_08f_a_decision_area_named_demo_stays_legal():
    """@claim C-DDS-08  row 08f: CO decision add --area DEMO exits 0 and writes the heading ### D-DEMO-01 . t."""
    faults = []
    R = reach(chain("plain"), "g2a", faults)
    if R is not None:
        try:
            o = call("CO", R, "decision", "add", "--area", "DEMO", "--title", "t", "--intent",
                     "every " + phrase("d08f-intent"), "--concern", "CON-ann-01")
            faults += ok_faults(o)
            p = R / "docs" / "decisions" / f"{SLUG}-decisions.md"
            if "### D-DEMO-01 · t" not in (p.read_text(encoding="utf-8") if p.is_file() else ""):
                faults.append("the decisions file lacks the heading '### D-DEMO-01 · t'")
        finally:
            drop(R)
    fail_if(faults, "08f")


def test_08_live_ledger_accepts_a_demo_id_B_o():
    """@claim C-DDS-08  B_o: the live ledger.py takes a DEMO- decision id and stores the row, so only the skill stands between that id and the ledger."""
    bo = fixture("C-DDS-08")["b_o"]
    R = WORK / "bo08" / "r"
    R.mkdir(parents=True)
    git(R, "init", "-q")
    argv = [a.replace("{PY}", sys.executable).replace("{PIPE}", str(PIPE)).replace("{R}", str(R)) for a in bo["argv"]]
    p = subprocess.run(argv, capture_output=True, text=True, cwd=str(OUTSIDE), timeout=60)
    faults = []
    if p.returncode != bo["expect_exit"]:
        faults.append(f"live ledger.py exit {p.returncode}, want {bo['expect_exit']}: {p.stderr[-160:]!r}")
    else:
        want = bo["expect_row"]
        rows = ledger_view(R)["signoff"]
        if not any(all(r.get(k) == v for k, v in want.items()) for r in rows):
            faults.append(f"live ledger.py stored no signoff row matching {want}")
    fail_if(faults, "08 B_o")
    shutil.rmtree(R.parent, ignore_errors=True)


# ---- the tests of claim C-DDS-09 (rows 09a to 09c)
PAGE_KEYS = {"RO page init", "RO page set"}
WRITERS = {"SP add", "CO open", "CO value add", "CO concern add", "CO decision add", "CO decision confirm",
           "RO start", "RO question add", "RO answer", "RO call", "RO grade", "RO page init", "RO page set",
           "RO ready", "RV release", "RV record", "DC --handoff"}


def cmd_key(which, args):
    """A short key for the command one call ran; the vacuity guards of row 09a group calls by it."""
    a = [str(x) for x in args]
    if which == "DC":
        for k in ("--handoff-dashboard", "--signoff", "--gate"):
            if k in a:
                return "DC " + k
        if "--handoff" in a:
            return "DC --handoff --check" if "--check" in a else "DC --handoff"
        return "DC group"
    two = {"CO": ("value", "concern", "decision", "dim", "conflict"), "RO": ("question", "page")}.get(which, ())
    if len(a) > 1 and a[0] in two:
        return f"{which} {a[0]} {a[1]}"
    return f"{which} {a[0] if a else ''}".strip()


def core09(ch, ledger, tag, faults):
    """Row 09a, the walk: each call of G0 to G7 changes a subset of the paths its command may write."""
    log = walk(ch, "g7", faults)
    if log is None:
        return
    if len(log) < 30:
        faults.append(f"{tag}: vacuous: only {len(log)} calls in the flow")
    seen = {}
    for e in log:
        seen.setdefault(cmd_key(e["which"], e["args"]), []).append(e)
        faults += [f"{tag} {e['label'][:56]}: {x}" for x in
                   allowed_faults(e["diff"], allowed(e["which"], e["args"], e["slug"], ledger))]
    for k in sorted(WRITERS if ch.page else WRITERS - PAGE_KEYS):
        inst = seen.get(k, [])
        if not inst:
            faults.append(f"{tag}: vacuous: the flow never ran {k}")
        elif not any(writes_something(x["diff"]) for x in inst):
            faults.append(f"{tag}: vacuous: {k} never changed a file, so its allowed set went untested")


def test_09a_each_flow_call_changes_only_the_paths_its_command_may_write():
    """@claim C-DDS-09  row 09a: every call of G0 to G7, standalone and in L, changes a subset of its command's allowed set."""
    faults = []
    core09(chain("plain"), False, "G", faults)
    core09(chain("L", True, True, False, True), True, "L", faults)
    fail_if(faults, "09a flow")


def edit_why(R):
    """Change one word of E-X-01's 'Why this one:' line in the design doc."""
    p = Path(R) / "docs" / "design" / f"{SLUG}-design.md"
    old = phrase("g3-why")
    new = old.replace(old.split()[0], word("why-edit"), 1)
    text = p.read_text(encoding="utf-8")
    if old not in text or new == old:
        raise StepFail(f"[seed {SEED}] the 'Why this one:' line is not in the design doc as the chain wrote it")
    p.write_text(text.replace(old, new, 1), encoding="utf-8")


def side09():
    """The commands the G0 to G7 flow never runs: each with its G state, its set-up calls and the call under test."""
    t = lambda k: phrase("s09-" + k)
    adv = ("CO", ["concern", "add", "--adversarial", "--text", "What if " + t("adv"), "--cite", "S-01#L7-8"])
    cadd = ("CO", ["conflict", "add", "--kind", "value", "--entries", "VAL-ann-01,VAL-bob-01", "--protects",
                   f"VAL-ann-01={word('s09-pa')};VAL-bob-01={word('s09-pb')}", "--title", "t"])
    csend = ("CO", ["conflict", "act", "--id", "CFL-01", "--act", "send", "--reason-text", t("act"),
                    "--cite", "S-01#L7-8"])
    case = ("RO", ["call", "--round", "1", "--role", "case-writer", "--model", "m3", "--input", "REGISTER"])
    reader = ("RO", ["call", "--round", "1", "--role", "conflict-reader", "--model", "m3", "--input", "REGISTER",
                     "--input", "D-X-01"])
    ann_no = ("RV", ["record", "--packet", "P-acme-01", "--element", "E-X-01", "--handle", "ann", "--verdict", "no",
                     "--cite", "S-02#L5-6"])
    park_c = ("CO", ["concern", "add", "--handle", "ann", "--value", "VAL-ann-01", "--cite", "S-02#L7-8",
                     "--text", "What if " + t("park-c")])
    return [
        dict(label="concern add --adversarial", state="g2a", pre=[], do=adv, write=True),
        dict(label="concern confirm", state="g2a", pre=[adv],
             do=("CO", ["concern", "confirm", "--id", "CON-ADV-01", "--cite", "S-01#L7-8"]), write=True),
        dict(label="conflict add", state="g2", pre=[], do=cadd, write=True),
        dict(label="conflict act", state="g2", pre=[cadd], do=csend, write=True),
        dict(label="conflict agree", state="g2", pre=[cadd, csend],
             do=("CO", ["conflict", "agree", "--id", "CFL-01", "--cite", "S-02#L5-6", "--cite", "S-03#L5-6"]),
             write=True),
        dict(label="ask-draft", state="g2", pre=[], do=("CO", ["ask-draft", "--handle", "ann"]), write=True),
        dict(label="dim add", state="g2", pre=[], do=("CO", ["dim", "add", "--object", "o", "--property", "p"]),
             write=True),
        dict(label="dim require", state="g2", pre=[], do=("CO", ["dim", "require"]), write=False),
        dict(label="dim waive", state="g2", pre=[("CO", ["dim", "require"])],
             do=("CO", ["dim", "waive", "--reason-text", t("waive"), "--cite", "S-01#L7-8"]), write=True),
        dict(label="park", state="g3", pre=[park_c],
             do=("CO", ["park", "--concern", "CON-ann-02", "--reason-text", t("park"), "--cite", "S-01#L7-8"]),
             write=True),
        dict(label="stop-check", state="g4g", pre=[], do=("RO", ["stop-check"]), write=False),
        dict(label="stop-check --owner-stop", state="g4g", pre=[], do=("RO", ["stop-check", "--owner-stop"]),
             write=False),
        dict(label="call case-writer", state="g4g", pre=[], do=case, write=True),
        dict(label="dim round", state="g4g", pre=[case],
             do=("CO", ["dim", "round", "--n", "1", "--cases", "20", "--escapes", "0", "--case-writer-call",
                        "{call}"]), write=True),
        dict(label="conflict reader-result", state="g4g", pre=[reader],
             do=("CO", ["conflict", "reader-result", "--call", "{call}", "--pair", "VAL-ann-01,VAL-bob-01"]),
             write=True),
        dict(label="decide", state="g5", pre=[ann_no],
             do=("RV", ["decide", "--element", "E-X-01", "--act", "defend", "--reason-text", t("decide"),
                        "--cite", "S-01#L9-10"]), write=True),
        dict(label="reopen-scan idle", state="g6", pre=[], do=("RV", ["reopen-scan"]), write=False),
        dict(label="reopen-scan after an edit", state="g6", pre=[], edit=edit_why, do=("RV", ["reopen-scan"]),
             write=True),
        dict(label="--gate sources", state="g3", pre=[], do=("DC", ["--gate", "sources"]), write=False,
             codes=(0, 1), only="L"),
        dict(label="--handoff-dashboard", state="g6", pre=[], spy=True, do=("DC", ["--handoff-dashboard"]),
             write=False, codes=(0, 1), only="L"),
    ]


def side_fill(args, last):
    out = []
    for a in args:
        if a == "{call}":
            if "call" not in last:
                raise StepFail(f"[seed {SEED}] an earlier set-up call printed no call id")
            a = last["call"]
        out.append(a)
    return out


def side_run(ch, ledger, st, faults, tag):
    """One side step on a fresh copy of its G state. Returns the diff of the call under test, or None."""
    R = reach(ch, st["state"], faults)
    if R is None:
        return None
    label = f"{tag} {st['label']}"
    try:
        last = {}
        for which, args in st["pre"]:
            o = must(R, which, *side_fill(args, last), scripts=ch.scripts)
            if isinstance((o.ans or {}).get("call"), str):
                last["call"] = o.ans["call"]
        if st.get("edit"):
            st["edit"](R)
        if st.get("spy"):
            put(R / "pipe" / "dashboard.py", SPY_SRC % str(WORK / f"spy-09a-{tag}.jsonl"))
        which, args = st["do"]
        args = side_fill(args, last)
        before = snap(R)
        o = call(which, R, *args, scripts=ch.scripts)
        diff = diff_snap(before, snap(R))
        codes = st.get("codes", (0,))
        if o.code not in codes or not o.one_json():
            faults.append(f"{label}: wanted exit {codes} and one JSON line; got {o.brief()}")
        faults += [f"{label}: {x}" for x in allowed_faults(diff, allowed(which, args, SLUG, ledger))]
        if st["write"] and not writes_something(diff):
            faults.append(f"vacuous: {label} changed no file, so its allowed set went untested")
        return diff
    except StepFail as e:
        faults.append(f"{label}: {str(e)[:260]}")
        return None
    finally:
        drop(R)


def test_09a_each_side_call_changes_only_the_paths_its_command_may_write():
    """@claim C-DDS-09  row 09a: the commands the G0 to G7 flow never runs (adversarial concern, conflict, dim, park, ask-draft, stop-check, decide, reopen-scan, gate, dashboard) stay in their allowed sets."""
    faults, ran, want = [], 0, 0
    for ch, ledger, tag in ((chain("plain"), False, "G"), (chain("L", True, True, False, True), True, "L")):
        for st in side09():
            if st.get("only") == "L" and tag != "L":
                continue
            want += 1
            if side_run(ch, ledger, st, faults, tag) is not None:
                ran += 1
    if ran != want:
        faults.append(f"vacuous: {ran} of {want} side steps ran to the end")
    fail_if(faults, "09a side")


def test_09b_slug_t_commands_leave_every_slug_s_file_byte_equal():
    """@claim C-DDS-09  row 09b: at G7 slug beta's intake, register and group checks leave every file that slug acme (or the repo) held byte-equal."""
    faults = []
    R = reach(chain("plain"), "g7", faults)
    if R is not None:
        try:
            before = snap(R)
            have = [f".truth/design-cos/{SLUG}-people.md", f"docs/decisions/{SLUG}-decisions.md",
                    f".truth/design-checks/{SLUG}.json", f"docs/design/{SLUG}-design.md",
                    f"docs/design/review/{SLUG}-reviews.jsonl", f"docs/design/{SLUG}-design-handoff.json"]
            faults += [f"vacuous: G7 holds no {p}" for p in have if p not in before["files"]]
            keep = [k for k in before["files"] if k != ".truth/.gitignore"]
            if len(keep) < 20:
                faults.append(f"vacuous: only {len(keep)} files at G7")
            res = t_flow(R)
            after = snap(R)
            for k in keep:
                if after["files"].get(k) != before["files"][k]:
                    faults.append(f"{k} {'was removed' if k not in after['files'] else 'changed'} under slug {TSLUG}")
            for p in (f".truth/design-cos/{TSLUG}-people.md", f"docs/decisions/{TSLUG}-decisions.md",
                      f".truth/design-checks/{TSLUG}.json", f"docs/design/{TSLUG}-design.md"):
                if p not in after["files"]:
                    faults.append(f"vacuous: slug {TSLUG} left no {p}")
            for label, o, diff, which, args in res:
                faults += [f"{label[:50]}: {x}" for x in allowed_faults(diff, allowed(which, args, TSLUG, False))]
        except StepFail as e:
            faults.append(str(e)[:300])
        finally:
            drop(R)
    fail_if(faults, "09b")


def test_09c_slug_t_check_writes_its_own_result_file_and_slug_s_answers_ignore_it():
    """@claim C-DDS-09  row 09c: slug beta's check writes .truth/design-checks/beta.json and leaves acme.json byte-equal; deleting beta.json changes no slug acme Answer."""
    faults = []
    R = reach(chain("plain"), "g7", faults)
    if R is not None:
        try:
            acme = R / ".truth" / "design-checks" / f"{SLUG}.json"
            beta = R / ".truth" / "design-checks" / f"{TSLUG}.json"
            a0 = acme.read_bytes() if acme.is_file() else None
            if a0 is None:
                faults.append(f"vacuous: G7 holds no result file of slug {SLUG}")
            t_flow(R)
            if not beta.is_file():
                faults.append(f"slug {TSLUG}'s checks wrote no .truth/design-checks/{TSLUG}.json")
            if a0 is not None and (not acme.is_file() or acme.read_bytes() != a0):
                faults.append(f"the {SLUG} result file changed under slug {TSLUG}'s checks")
            b0 = beta.read_bytes() if beta.is_file() else None
            o1 = call("DC", R)
            if b0 is not None and (not beta.is_file() or beta.read_bytes() != b0):
                faults.append(f"slug {SLUG}'s check changed {TSLUG}.json")
            if b0 is not None and beta.is_file():
                beta.unlink()
            o2 = call("DC", R)
            for o in (o1, o2):
                if o.code not in (0, 1) or not o.one_json():
                    faults.append(f"the slug {SLUG} check did not answer: {o.brief()}")
            if o1.ans is not None and o2.ans is not None and (o1.code, norm(o1.ans, R)) != (o2.code, norm(o2.ans, R)):
                faults.append(f"the slug {SLUG} Answer changed when {TSLUG}.json was deleted")
            if beta.exists():
                faults.append(f"slug {SLUG}'s check re-created {TSLUG}.json")
        except StepFail as e:
            faults.append(str(e)[:300])
        finally:
            drop(R)
    fail_if(faults, "09c")


# ---- the tests of claim C-DDS-10 (rows 10a to 10c)
VARIANT_CFG["nl"] = {"ledger": False}
PS_NAMES = {"ledger.py", "gate_phase.py", "dashboard.py", "pipeline_config.py"}
REPEAT10 = ["record", "--packet", "P-acme-01", "--element", "E-X-01", "--handle", "ann", "--verdict", "yes",
            "--cite", "S-02#L5-6"]


def ps_files(root):
    """Pipeline scripts, by file name, anywhere under root outside .git. None may exist while the ledger stays off."""
    out = []
    for dp, dn, fn in os.walk(str(root)):
        dn[:] = [d for d in dn if d != ".git"]
        out += [os.path.relpath(os.path.join(dp, f), str(root)) for f in fn if f in PS_NAMES]
    return sorted(out)


def to_ledger(R):
    """Turn the ledger on in a scratch repo: real copies of the pipeline scripts and the L config."""
    pipe_copy(Path(R) / "pipe")
    write_cfg(R, cfg_text("L"))


def test_10a_without_a_ledger_steps_1_to_6_run_and_log_holds_the_replies():
    """@claim C-DDS-10  row 10a: ledger = false and no pipeline script under the repo: G1 to G6 exit 0, LOG holds two reply lines with ledger_row null, no ledger file, no subprocess."""
    faults = []
    ch = chain("nl", True)
    log = walk(ch, "g6", faults)
    r0, r6 = saved(ch, "g0", faults), saved(ch, "g6", faults)
    if log is not None and r0 is not None and r6 is not None:
        for tag, R in (("G0", r0), ("G6", r6)):
            if ps_files(R):
                faults.append(f"vacuous: {tag} holds pipeline scripts {ps_files(R)}")
        if len(log) < 20:
            faults.append(f"vacuous: only {len(log)} calls")
        for e in log:
            evs = audit_of(e)
            if e["code"] != 0:
                faults.append(f"{e['label'][:60]}: exit {e['code']}, want 0")
            faults += [f"{e['label'][:50]}: {x}" for x in cfg_seen_faults(evs)]
            if any_popen(evs):
                faults.append(f"{e['label'][:50]}: a subprocess.Popen although no ledger runs")
        faults += plain10_faults(log_lines(r6), ledger_files(r6))
    fail_if(faults, "10a")


def test_10b_turning_the_ledger_on_backfills_each_logged_reply_once_in_log_order():
    """@claim C-DDS-10  row 10b: after ledger = true, a repeat of ann's record leaves two E-X-01 rows (ann, bob), two ledger lines naming them, and one further reply line (three in all)."""
    faults = []
    ch = chain("nl")
    R = reach(ch, "g6", faults)
    if R is not None:
        try:
            base = plain10_faults(log_lines(R), ledger_files(R))
            if base:
                faults.append("vacuous: the base state fails its own row: " + "; ".join(base[:2]))
            to_ledger(R)
            faults += ok_faults(must(R, "RV", *REPEAT10, scripts=ch.scripts))
            faults += rows10_faults(log_lines(R), ledger_view(R)["signoff"], want_replies=3)
        except AssertionError as e:      # StepFail is one; a ledger.py read that fails is another
            faults.append(str(e)[:300])
        finally:
            drop(R)
    fail_if(faults, "10b")


def test_10c_a_second_repeat_appends_one_reply_line_and_no_ledger_row():
    """@claim C-DDS-10  row 10c: a second identical record appends one more reply line and leaves the ledger row count and the ledger lines unchanged."""
    faults = []
    ch = chain("nl")
    R = reach(ch, "g6", faults)
    if R is not None:
        try:
            to_ledger(R)
            faults += ok_faults(must(R, "RV", *REPEAT10, scripts=ch.scripts))
            v1, log1 = ledger_view(R), log_lines(R)
            rows = [r for r in v1["signoff"] if r.get("element_id") == "E-X-01"]
            ledg = [x for x in (log1 or []) if x.get("kind") == "ledger"]
            if len(rows) != 2 or len(ledg) != 2:
                faults.append(f"vacuous: the first repeat left {len(rows)} E-X-01 row(s) and {len(ledg)} ledger "
                              f"line(s), want 2 and 2")
            faults += ok_faults(must(R, "RV", *REPEAT10, scripts=ch.scripts))
            v2, log2 = ledger_view(R), log_lines(R)
            if v2 != v1:
                faults.append("the second repeat changed the ledger view")
            faults += repeat10_faults({"log": log1, "signoffs": v1["signoff"]},
                                      {"log": log2, "signoffs": v2["signoff"]})
        except AssertionError as e:
            faults.append(str(e)[:300])
        finally:
            drop(R)
    fail_if(faults, "10c")


# ---- the known-bad self-checks: each fixture reads red where it must, green where it must
LABELS05 = {row: [label for label, _ in BAD05[row]] for row in BAD05}
LABELS05["05h"] = [a[0] for a in ACCEPT05] + [f"schema + owner only / {w}" for w, _ in MIN05]
LABELS07 = {"07f": [m[0] for m in SCAN_MUTANTS] + ["clean: " + c[0] for c in CLEAN_TEXTS]}


def bo_faults(cid, keys):
    """The live known-bad of another tool: the fixture names its call and its expected answer."""
    bo = fixture(cid).get("b_o")
    if not isinstance(bo, dict):
        return [f"fixture {cid} holds no b_o"]
    f = [f"b_o lacks {k}" for k in keys if k not in bo]
    if not str(bo.get("why", "")).strip():
        f.append("b_o has no why")
    return f


def test_05_known_bad_fixture_reads_red_and_green_where_it_must():
    """@claim C-DDS-05  B_f: the fixture's bad answers read red, its good answers read green, and its mutants name every row."""
    fail_if(check_fixture("C-DDS-05", ["05a", "05b", "05c", "05d", "05e", "05f", "05g", "05h", "05i"], LABELS05),
            "05 B_f")


def test_06_known_bad_fixture_reads_red_and_green_where_it_must():
    """@claim C-DDS-06  B_f: the fixture's bad answers read red, its good answers read green, and its mutants name every row."""
    fail_if(check_fixture("C-DDS-06", ["06a", "06b", "06c"]) + bo_faults(
        "C-DDS-06", ["config", "argv", "expect_exit", "expect_finding"]), "06 B_f")


def test_07_known_bad_fixture_reads_red_and_green_where_it_must():
    """@claim C-DDS-07  B_f: the fixture's bad scripts read red under the scanners, its clean text reads green, and its mutants name every row."""
    fail_if(check_fixture("C-DDS-07", ["07a", "07b", "07c", "07d", "07e", "07f"], LABELS07), "07 B_f")


def test_08_known_bad_fixture_reads_red_and_green_where_it_must():
    """@claim C-DDS-08  B_f: the fixture's bad answers read red, its good answers read green, and its mutants name every row."""
    fail_if(check_fixture("C-DDS-08", ["08a", "08b", "08c", "08d", "08e", "08f"], LABELS08) + bo_faults(
        "C-DDS-08", ["argv", "expect_exit", "expect_row"]), "08 B_f")


def test_09_known_bad_fixture_reads_red_and_green_where_it_must():
    """@claim C-DDS-09  B_f: the fixture's bad diffs read red, its good diffs read green, and its mutants name every row."""
    fail_if(check_fixture("C-DDS-09", ["09a", "09b", "09c"]), "09 B_f")


def test_10_known_bad_fixture_reads_red_and_green_where_it_must():
    """@claim C-DDS-10  B_f: the fixture's bad LOG and ledger states read red, its good states read green, and its mutants name every row."""
    fail_if(check_fixture("C-DDS-10", ["10a", "10b", "10c"]), "10 B_f")


# Row 06d: the sha256 of skills/pipeline/scripts/pipeline_config.py as it stood at the base commit e4fb4bf (the blob of the last commit that touched it,
# 736a814, is the same bytes).  A constant, never HEAD, so a build that edits and commits the file cannot move the baseline.
PC_BASE_SHA256 = "ed84a37e45616b5fdc9557c41e85f29cc6cbf42ac86ef211cf533e1b0c3791b6"
# The dds build itself never edits the file.  truth-loop/v2 commit fba860c (2026-11-21, infra-codebase config-adapter) did, so a tree that holds the
# dds build merged into v2 carries that blob.  Exactly these two blobs pass, each named by its commit; any third blob stays red.
PC_V2_SHA256 = "e807eb6bf08389df997d54611c824ba8400bb6c6357da1b775533a8b3e7adc21"
PC_KNOWN_SHA256 = (PC_BASE_SHA256, PC_V2_SHA256)


# ---- row 06c runs last: the hash was fixed at import, before any skill call of this file
def test_06c_pipeline_config_py_keeps_its_bytes():
    """@claim C-DDS-06  row 06c: skills/pipeline/scripts/pipeline_config.py keeps the bytes of its committed blob after every call this file made."""
    faults = []
    now = sha(PIPE / "pipeline_config.py")
    if PC_COMMITTED is None:
        faults.append("the committed blob of pipeline_config.py could not be read through git")
    elif now != PC_COMMITTED:
        faults.append("pipeline_config.py differs from its committed blob")
    if now != PC_DISK0:
        faults.append("pipeline_config.py changed while this file ran")
    fail_if(faults, "06c")


def test_06d_pipeline_config_py_keeps_the_bytes_of_the_base_commit():
    """@claim C-DDS-06  row 06d (new): skills/pipeline/scripts/pipeline_config.py keeps its bytes: its sha256 equals the constant fixed in this file from the base
    commit's blob (a committed edit changes the working file, so it reads as a mismatch here though it would pass the HEAD comparison of 06c)."""
    faults = []
    now = sha(PIPE / "pipeline_config.py")
    if now not in PC_KNOWN_SHA256:
        faults.append("pipeline_config.py has sha256 %s, the base commit's blob has %s (or truth-loop/v2 fba860c's blob %s)" % (now, PC_BASE_SHA256, PC_V2_SHA256))
    if PC_DISK0 not in PC_KNOWN_SHA256:
        faults.append("pipeline_config.py already differed from the base blob before this file ran a call")
    fail_if(faults, "06d")
