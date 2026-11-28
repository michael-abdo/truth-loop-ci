"""Privacy lane tests for the design-docs skill: claims C-DDS-18 to C-DDS-23.

Claims doc: docs/specs/design-docs-skill-claims.md. Spec: docs/specs/design-docs-skill-spec.md.
Every test carries one `@claim` tag (a real claim id) and its row id (18a, 19c, ...) in the docstring
and in its name. The skill does not exist yet, so every row reads red today: a missing script is an
AssertionError, never a skip.

Lane map
  C-DDS-18  `RO call` records: measured input hashes, derived class, refusals, call index
  C-DDS-19  `DC --only privacy` re-derives every stored call's class (hand-edited round files)
  C-DDS-20  leak scan: leaked_run, leak_words, data region, scanned / skipped / not_here
  C-DDS-21  subprocess targets: AST scan of the five scripts + run-time audit of every spawn (L and D)
  C-DDS-22  no private word on stdout or stderr, refused and usage calls included
  C-DDS-23  `.truth/.gitignore` lines (git's own answer)

Method: each test builds its own scratch repo (git init in tmp, never the real tree), runs the five
scripts as `python3 -I <script> --repo R --slug S ...` with the working folder W outside R, and reads
only what the claims doc defines (snapshots, block hashes, word runs, findings, notes). Helpers, the
audit wrapper and the AST scanner live in this file. Nothing is imported from another lane.
Speed: each builder G0 .. G7 runs its scripts once per pytest run for a given start state and is kept as
a template; every later test restores its own private, writable copy of that repo (see _Stages), so no
test sees another test's writes. A template state draws its nonce words once per run.

Red today: all 60 tests fail at base. The two D rows (rows 21c and 22a with variant D) stay red until the
real dashboard.py and the starter page exist. No test passes today, so none acts as a tripwire.

Proof that every row can say no sits in fixtures/known-bad, one privacy file per claim of this lane: the
cases (setup, expected answer, answers that must read red) and the planted faults (one per way the
Violation line names, the scanner mutants of row 21d, a null-target run and a null-oracle run), each with
the rows it turns red. Run from the plugin root:
  python3 -m pytest -q skills/design-docs/scripts/test_dds_privacy.py
"""
import ast
import atexit
import copy
import functools
import hashlib
import json
import os
import random
import re
import shutil
import stat
import string
import subprocess
import sys
import tempfile
import time
import types
import zlib
from pathlib import Path, PurePath

import pytest

import dds_pycmirror

HERE = Path(__file__).resolve().parent
SPAWN = dds_pycmirror.spawn_dir()   # compiled mirror of the five scripts (same bytes as HERE, no recompile per start)
PLUGIN = Path(__file__).resolve().parents[3]
PIPE_SRC = PLUGIN / "skills" / "pipeline" / "scripts"
STARTER = PLUGIN / "skills" / "pipeline" / "templates" / "build-dashboard.html"
SCRIPTS = {"SP": "source_pin.py", "CO": "design_cos.py", "DC": "design_check.py",
           "RO": "design_round.py", "RV": "design_review.py"}

S = "acme"
IGN = ["ledger.db", "sources/", "design-cos/", "design-rounds/", "design-review/", "design-checks/"]
P_PEOPLE = ".truth/design-cos/acme-people.md"
P_PEOPLE_C = "docs/decisions/acme-people.md"
P_REASONS = ".truth/design-cos/acme-reasons.md"
P_DECISIONS = "docs/decisions/acme-decisions.md"
P_INDEX = "docs/design/sources/index.jsonl"
P_DESIGN = "docs/design/acme-design.md"
P_ROUND1 = "docs/design/rounds/acme-r01.json"
P_ANS1 = ".truth/design-rounds/r01-answers.md"
P_RESULT = ".truth/design-checks/acme.json"
P_PAGE = "docs/design/build-dashboard.html"
P_IGNORE = ".truth/.gitignore"
MARK_BEGIN = "<!-- build-dashboard:data:begin -->"
MARK_END = "<!-- build-dashboard:data:end -->"

CFG_TAIL = (
    '[roots]\npub = "public"\nnotes = "notes"\n'
    '[owner]\nhandle = "own"\n'
    '[[stakeholders]]\nhandle = "ann"\nrole = "lead"\nsigns = []\nchannel = "desk"\n'
    '[[stakeholders]]\nhandle = "bob"\nrole = "lead"\nsigns = []\nchannel = "desk"\n'
)


# ------------------------------------------------------------------------------------------------
# helpers: nonce text, hashing, words, blocks
# ------------------------------------------------------------------------------------------------

class Nonce:
    """Random lowercase words, fresh per run. Every word drawn is remembered (C-DDS-22 row 22a)."""

    def __init__(self):
        self._rng = random.SystemRandom()
        self.used = []

    def word(self):
        w = "".join(self._rng.choice(string.ascii_lowercase) for _ in range(10))
        self.used.append(w)
        return w

    def phrase(self, n):
        return " ".join(self.word() for _ in range(n))

    def lines(self, n=10, per=12):
        return "".join(self.phrase(per) + "\n" for _ in range(n))


def sha(data):
    if isinstance(data, str):
        data = data.encode("utf-8")
    return hashlib.sha256(data).hexdigest()


_WORD = re.compile(r"[^\W_]+")


def words(text):
    return [w.casefold() for w in _WORD.findall(text)]


_FENCE = re.compile(r"^\s{0,3}(```|~~~)")
_HEAD = re.compile(r"^(#{1,6})\s")


def raw_block(lines, head, max_level):
    """Lines from the one starting with `head` to the line before the next heading of level
    <= max_level outside code fences (or the end). Trailing blanks are kept. None if absent."""
    out, fence, on = [], False, False
    for ln in lines:
        if _FENCE.match(ln):
            fence = not fence
        if not on:
            if not fence and ln.startswith(head):
                on = True
                out.append(ln)
            continue
        m = _HEAD.match(ln)
        if not fence and m and len(m.group(1)) <= max_level:
            break
        out.append(ln)
    return out if on else None


def drop_blank_tail(lines):
    lines = list(lines)
    while lines and lines[-1].strip() == "":
        lines.pop()
    return lines


def element_hash(text, eid):
    """Block hash of an element: `#### <id>` to the line before the next h1-h4, blanks dropped."""
    blk = raw_block(text.split("\n"), "#### " + eid, 4)
    assert blk is not None, "element %s not in the design doc" % eid
    return sha("\n".join(drop_blank_tail(blk)))


def block_hashes(text, head, max_level):
    """Accepted readings of a block's hash. The claims doc does not say how trailing blank lines count
    for answer and decision blocks, so the block's lines joined by newline are taken three ways:
    trailing blanks dropped, kept after splitlines, kept after a split on newline."""
    outs = set()
    for lines in (text.split("\n"), text.splitlines()):
        blk = raw_block(lines, head, max_level)
        assert blk is not None, "block %r not in the file" % head
        outs.add(sha("\n".join(blk)))
        outs.add(sha("\n".join(drop_blank_tail(blk))))
    return outs


def answer_hashes(text, aid):
    return block_hashes(text, "### " + aid, 3)


def decision_hashes(text, did):
    return block_hashes(text, "### " + did, 3)


def strings(o):
    if isinstance(o, str):
        yield o
    elif isinstance(o, dict):
        for v in o.values():
            yield from strings(v)
    elif isinstance(o, list):
        for v in o:
            yield from strings(v)


def names(ans, x):
    """'Answer names X': X is a substring of some string value at any depth."""
    return any(x in s for s in strings(ans))


def find_holder(obj, key, pred=lambda v: True):
    """Shallowest dict (breadth first) holding `key` whose value passes `pred`."""
    level = [obj]
    while level:
        nxt = []
        for o in level:
            if isinstance(o, dict):
                if key in o and pred(o[key]):
                    return o
                nxt.extend(o.values())
            elif isinstance(o, list):
                nxt.extend(o)
        level = nxt
    return None


def deep_get(obj, key, pred=lambda v: True):
    h = find_holder(obj, key, pred)
    return None if h is None else h[key]


def drop_at(o):
    if isinstance(o, dict):
        return {k: drop_at(v) for k, v in o.items() if k != "at"}
    if isinstance(o, list):
        return [drop_at(v) for v in o]
    return o


def lst(ans, key):
    v = ans.get(key)
    return v if isinstance(v, list) else []


def finds(ans, code, *needles, key="findings"):
    """Entries of the Answer's `findings` (or `notes`) with this code whose file, id or detail holds
    every needle. One entry must hold all of them."""
    out = []
    for f in lst(ans, key):
        if not isinstance(f, dict) or f.get("code") != code:
            continue
        blob = "\n".join(str(f.get(k, "")) for k in ("file", "id", "detail"))
        if all(n in blob for n in needles):
            out.append(f)
    return out


def notes_of(ans, code, *needles):
    return finds(ans, code, *needles, key="notes")


# ------------------------------------------------------------------------------------------------
# helpers: call entries in a round file (the key names of one entry are not fixed by the claims)
# ------------------------------------------------------------------------------------------------

def round_path(n=1):
    return "docs/design/rounds/%s-r%02d.json" % (S, n)


def calls_of(obj):
    h = find_holder(obj, "calls", lambda v: isinstance(v, list))
    keys = sorted(obj) if isinstance(obj, dict) else obj
    assert h is not None, "round file holds no `calls` list (top level: %s)" % (keys,)
    return h["calls"]


def _is_input_list(v):
    return isinstance(v, list) and bool(v) and all(isinstance(x, dict) and "id" in x and "sha256" in x for x in v)


def inputs_key(entry):
    if isinstance(entry.get("inputs"), list):
        return "inputs"
    for k, v in entry.items():
        if _is_input_list(v):
            return k
    for k, v in entry.items():
        if isinstance(v, list) and "input" in k.lower():
            return k
    raise AssertionError("no input list in call entry (keys %s)" % sorted(entry))


def class_key(entry):
    if "class" in entry:
        return "class"
    for k, v in entry.items():
        if v in ("public", "private"):
            return k
    raise AssertionError("no class value in call entry (keys %s)" % sorted(entry))


def entry_inputs(entry):
    return entry[inputs_key(entry)]


def entry_class(entry):
    return entry[class_key(entry)]


def input_hashes(entry, iid):
    return [x.get("sha256") for x in entry_inputs(entry) if isinstance(x, dict) and x.get("id") == iid]


# ------------------------------------------------------------------------------------------------
# the scratch repo
# ------------------------------------------------------------------------------------------------

def _toml(v):
    if isinstance(v, bool):
        return "true" if v else "false"
    if isinstance(v, int):
        return str(v)
    return json.dumps(v)


def cfg_text(extras):
    head = ('schema = "truth-design-docs/1"\nread_tools = ["reader-a"]\n'
            'public_locators = ["pub:*"]\nprivate_models = ["m1", "m3"]\n')
    for k, v in extras.items():
        head += "%s = %s\n" % (k, _toml(v))
    return head + CFG_TAIL


class Res:
    def __init__(self, argv, rc, out, err):
        self.argv, self.rc, self.out, self.err = argv, rc, out, err
        self.ans = None
        lines = out.splitlines()
        if rc in (0, 1) and len(lines) == 1:
            try:
                v = json.loads(lines[0])
            except ValueError:
                v = None
            if isinstance(v, dict):
                self.ans = v

    def brief(self):
        tail = [os.path.basename(a) if os.path.isabs(a) else a for a in self.argv[3:]]
        return "%s -> exit %s\n  stdout: %.400r\n  stderr: %.400r" % (" ".join(tail), self.rc, self.out, self.err)


def _git_env(home):
    env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
    env.update(GIT_CONFIG_GLOBAL=os.devnull, GIT_CONFIG_SYSTEM=os.devnull, GIT_CONFIG_NOSYSTEM="1", HOME=str(home))
    return env


def _child_env(home):
    env = {"PATH": os.environ.get("PATH", "/usr/bin:/bin"), "HOME": str(home), "TMPDIR": str(home)}
    for k in ("LANG", "LC_ALL", "LC_CTYPE"):
        if k in os.environ:
            env[k] = os.environ[k]
    return env


WRAPPER = '''\
import json, os, runpy, sys
LOG = %(log)r
BUSY = [False]
WATCH = ("os.system", "os.exec", "os.spawn", "os.posix_spawn", "os.fork", "os.forkpty", "pty.spawn")

def emit(rec):
    fd = os.open(LOG, os.O_WRONLY | os.O_APPEND | os.O_CREAT, 0o644)
    try:
        os.write(fd, (json.dumps(rec) + "\\n").encode("utf-8"))
    finally:
        os.close(fd)

def text(x):
    try:
        return os.fsdecode(x)
    except Exception:
        return repr(x)

def listify(x):
    if isinstance(x, (list, tuple)):
        return [text(a) for a in x]
    return [text(x)]

def argv_of(event, args):
    try:
        if event == "os.system":
            return [text(args[0])]
        if event in ("os.exec", "os.posix_spawn"):
            return listify(args[1])
        if event == "os.spawn":
            return listify(args[2])
        if event == "pty.spawn":
            return listify(args[0])
    except Exception:
        pass
    return []

def hook(event, args):
    if BUSY[0]:
        return
    if event != "subprocess.Popen" and event not in WATCH:
        return
    BUSY[0] = True
    try:
        rec = {"event": event, "pwd": os.getcwd()}
        if event == "subprocess.Popen":
            exe, argv, cwd, _env = args
            rec["argv"] = listify(argv)
            rec["cwd"] = None if cwd is None else text(cwd)
        else:
            rec["argv"] = argv_of(event, args)
        emit(rec)
    finally:
        BUSY[0] = False

sys.addaudithook(hook)
script = sys.argv[1]
sys.argv = [script] + sys.argv[2:]
runpy.run_path(script, run_name="__main__")
'''


class Lab:
    """One scratch repo R, a working folder W and a log folder, all inside one temp folder.
    R and W are siblings, so W is outside R; the scripts run with cwd W."""

    def __init__(self, base, variant="G"):
        self.base = Path(base)
        self.R, self.W, self.LOG = self.base / "r", self.base / "w", self.base / "log"
        for p in (self.R, self.W, self.LOG):
            p.mkdir(parents=True, exist_ok=True)
        self.nonce = Nonce()
        self.variant = variant
        self.extras = {}
        self.res = []
        self.t = {}
        self.audit = False
        self.wrapper = None

    # --- files
    def write(self, rel, text):
        p = self.R / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_bytes(text.encode("utf-8") if isinstance(text, str) else text)

    def read(self, rel):
        return (self.R / rel).read_text(encoding="utf-8")

    def readb(self, rel):
        return (self.R / rel).read_bytes()

    def has(self, rel):
        return (self.R / rel).exists()

    def rm(self, rel):
        (self.R / rel).unlink()

    def jread(self, rel):
        return json.loads(self.read(rel))

    def jwrite(self, rel, obj):
        self.write(rel, json.dumps(obj, indent=2) + "\n")

    def git(self, *args):
        return subprocess.run(["git", *args], cwd=str(self.R), env=_git_env(self.W),
                              capture_output=True, text=True)

    def snap(self):
        files, dirs = {}, set()
        for dp, dn, fn in os.walk(self.R):
            rel = os.path.relpath(dp, self.R)
            if rel == ".":
                dn[:] = [d for d in dn if d != ".git"]
            else:
                dirs.add(rel)
            for d in dn:
                full = os.path.join(dp, d)
                if os.path.islink(full):
                    files[os.path.relpath(full, self.R)] = "link:" + os.readlink(full)
            for f in fn:
                full = os.path.join(dp, f)
                key = os.path.relpath(full, self.R)
                if os.path.islink(full):
                    files[key] = "link:" + os.readlink(full)
                else:
                    with open(full, "rb") as fh:
                        files[key] = hashlib.sha256(fh.read()).hexdigest()
        return files, dirs

    # --- the five scripts
    def script(self, key, wrap=None):
        p = HERE / SCRIPTS[key]
        assert p.is_file(), "script missing: %s (the design-docs skill does not exist yet)" % SCRIPTS[key]
        return p if wrap else SPAWN / SCRIPTS[key]    # an audit-wrapped run keeps the real file (runpy.run_path)

    def _run1(self, key, args, slug, wrap, record=True, real=False):
        argv = [sys.executable, "-I", "-S"] + ([str(wrap)] if wrap else []) + [str(self.script(key, wrap or real)), "--repo", str(self.R)]
        if key != "SP":
            argv += ["--slug", slug]
        argv += [str(a) for a in args]
        try:
            p = subprocess.run(argv, cwd=str(self.W), env=_child_env(self.W), capture_output=True, timeout=120)
        except subprocess.TimeoutExpired:
            raise AssertionError("timeout after 120 s: %s" % " ".join(argv[3:]))
        res = Res(argv, p.returncode, p.stdout.decode("utf-8", "replace"), p.stderr.decode("utf-8", "replace"))
        if record:
            self.res.append(res)
        return res

    def run(self, key, *args, slug=S):
        if not self.audit:
            return self._run1(key, args, slug, None)
        # audited: run once plain and once under the audit wrapper, both from the same state
        bak = self.base / "bak"
        if bak.exists():
            shutil.rmtree(bak)
        shutil.copytree(self.R, bak, symlinks=True)
        plain = self._run1(key, args, slug, None, record=False, real=True)   # the Answer names the checker path: compare like with like
        shutil.rmtree(self.R)
        shutil.copytree(bak, self.R, symlinks=True)
        wrapped = self._run1(key, args, slug, self.wrapper)
        assert plain.rc == wrapped.rc, "audit wrapper changed the exit: %s vs %s\n%s" % (plain.rc, wrapped.rc, wrapped.brief())
        assert drop_at(plain.ans) == drop_at(wrapped.ans), "audit wrapper changed the Answer\n%s" % wrapped.brief()
        return wrapped

    def events(self):
        p = self.LOG / "audit.jsonl"
        if not p.exists():
            return []
        return [json.loads(x) for x in p.read_text(encoding="utf-8").splitlines() if x.strip()]

    def enable_audit(self):
        self.wrapper = self.LOG / "audit_wrapper.py"
        self.wrapper.write_text(WRAPPER % {"log": str(self.LOG / "audit.jsonl")}, encoding="utf-8")
        self.audit = True


# ------------------------------------------------------------------------------------------------
# assertion helpers
# ------------------------------------------------------------------------------------------------

def ok_run(res):
    assert res.rc == 0, "want exit 0\n" + res.brief()
    assert res.ans is not None, "want one JSON line on stdout\n" + res.brief()
    assert res.ans.get("ok") is True and res.ans.get("exit") == 0, "want ok true, exit 0\n" + res.brief()
    return res


def ok_json(res, rc):
    assert res.rc == rc, "want exit %s\n%s" % (rc, res.brief())
    assert res.ans is not None, "want one JSON line on stdout\n" + res.brief()
    return res.ans


def diff_paths(before, after):
    (fa, da), (fb, db) = before, after
    out = set(fa) ^ set(fb)
    out |= {k for k in fa if k in fb and fa[k] != fb[k]}
    out |= da ^ db
    return sorted(out)


def _with_parents(paths):
    out = set()
    for p in paths:
        out.add(p)
        q = Path(p).parent
        while str(q) != ".":
            out.add(str(q))
            q = q.parent
    return out


def usage_triple(lab, res, before):
    """Usage triple: exit 2, 0-byte stdout, one stderr line without Traceback / can't open file,
    snapshot unchanged."""
    assert res.rc == 2, "want exit 2\n" + res.brief()
    assert res.out == "", "stdout must hold 0 bytes\n" + res.brief()
    assert len(res.err.splitlines()) == 1, "stderr must hold exactly one line\n" + res.brief()
    assert "Traceback" not in res.err and "can't open file" not in res.err, res.brief()
    changed = diff_paths(before, lab.snap())
    assert not changed, "usage error changed the repo: %s" % changed


def usage_twin(res):
    assert res.rc != 2 and res.ans is not None, "twin must exit other than 2 and print one JSON line\n" + res.brief()


def refusal_triple(lab, res, before, allow=()):
    """Refusal triple: exit 1, ok false, exit 1 in the Answer, snapshot unchanged (bar `allow`)."""
    ans = ok_json(res, 1)
    assert ans.get("ok") is False and ans.get("exit") == 1, "want ok false, exit 1\n" + res.brief()
    changed = [p for p in diff_paths(before, lab.snap()) if p not in _with_parents(allow)]
    assert not changed, "refusal changed the repo: %s\n%s" % (changed, res.brief())
    return ans


# ----------------------------------------------------------------------------------------------------------
# Stage templates (speed only; no assertion reads them). A wrapped stage builder runs its scripts once per pytest
# run for each start state: the key holds the builder's name and arguments, the builder's own fields (paths with
# the test's temp folder replaced by "<base>"), TZ, a 15-minute clock slot (every TZ offset is a multiple of 15
# minutes, so a stored date never crosses midnight in any zone), and the sha256 of every byte, mode and link
# under the repo (.git included) and under the rest of the temp folder. The first call keeps a copy of the
# finished repo as a template. Every later call with the same key deletes the test's repo and copies the template
# in its place (copytree, symlinks kept, mtimes kept), then sets the fields the builder changed, appends what it
# appended to the nonce lists and returns what it returned (in fields and return values only, the template's temp
# folder path reads as this test's). Each test so still gets its own private, writable repo; a write in one test
# never reaches the template or another test. A state is never kept when the build wrote outside the repo, when
# any byte under the repo (loose git objects unzipped) names the temp folder, when git packed its objects, or
# when the build fails; those states run the scripts every time, as before. DDS_STAGE_STATS=1 prints the hit
# count at exit.
# ----------------------------------------------------------------------------------------------------------
class _Stages:
    SLOT = 900

    def __init__(self, base, root, grow=(), skip=()):
        self.base, self.root = base, root
        self.grow = [tuple(g.split(".")) for g in grow]
        self.skip = set(skip)
        self.memo, self.never = {}, set()
        self.dir, self.depth, self.n = None, 0, 0
        self.hits = self.misses = 0
        if os.environ.get("DDS_STAGE_STATS"):
            atexit.register(lambda: sys.stderr.write("dds-stage %s hits=%d misses=%d\n"
                                                     % (__name__, self.hits, self.misses)))

    # -- a stable, comparable view of any value (paths under the temp folder read "<base>")
    def canon(self, o, subs, drop=()):
        if isinstance(o, (str, PurePath)):
            s = str(o)
            for a in subs:
                s = s.replace(a, "<base>")
            return ("p" if isinstance(o, PurePath) else "s", s)
        if isinstance(o, bytes):
            for a in subs:
                o = o.replace(a.encode(), b"<base>")
            return ("b", o)
        if o is None or isinstance(o, (bool, int, float)):
            return o
        if isinstance(o, (list, tuple)):
            return (type(o).__name__, tuple(self.canon(x, subs) for x in o))
        if isinstance(o, dict):
            return ("d", tuple(sorted((repr(self.canon(k, subs)), self.canon(v, subs)) for k, v in o.items())))
        if isinstance(o, (set, frozenset)):
            return ("set", tuple(sorted(repr(self.canon(x, subs)) for x in o)))
        if isinstance(o, (types.FunctionType, types.MethodType, types.BuiltinFunctionType)):
            return ("fn", getattr(o, "__qualname__", repr(o)))
        if hasattr(o, "__dict__"):
            return ("o", type(o).__qualname__, self.fields(o, subs, drop))
        return ("r", type(o).__qualname__, repr(o))

    def fields(self, o, subs, drop=()):
        out = []
        for k in sorted(vars(o)):
            if k in self.skip and o is self.obj or (k,) in drop:
                continue
            sub = tuple(p[1:] for p in drop if len(p) > 1 and p[0] == k)
            out.append((k, self.canon(vars(o)[k], subs, sub)))
        return tuple(out)

    # -- one hash over a folder tree; optionally reports whether any byte names the temp folder
    @staticmethod
    def tree(top, skip=None, needles=()):
        top = Path(top)
        if not os.path.lexists(top):
            return "absent", False
        h, leak = hashlib.sha256(), False
        for dp, dn, fn in os.walk(top):
            dn.sort()
            if skip is not None:
                dn[:] = [d for d in dn if Path(dp) / d != skip]
            for name in dn + sorted(fn):
                p = Path(dp) / name
                rel = str(p.relative_to(top))
                st = os.lstat(p)
                if stat.S_ISLNK(st.st_mode):
                    t = os.readlink(p)
                    h.update(("l\0%s\0%s\0" % (rel, t)).encode())
                    leak = leak or any(n.decode() in t for n in needles)
                elif stat.S_ISDIR(st.st_mode):
                    h.update(("d\0%s\0%o\0" % (rel, st.st_mode & 0o7777)).encode())
                else:
                    data = p.read_bytes()
                    h.update(("f\0%s\0%o\0%s\0" % (rel, st.st_mode & 0o7777, hashlib.sha256(data).hexdigest())).encode())
                    if needles and not leak:
                        if "/objects/pack/" in "/" + rel.replace(os.sep, "/"):
                            leak = True
                        if "/objects/" in "/" + rel.replace(os.sep, "/"):
                            try:
                                data = data + b"\0" + zlib.decompress(data)
                            except zlib.error:
                                pass
                        leak = leak or any(n in data for n in needles)
        return h.hexdigest(), leak

    def rebase(self, o, pairs):
        """A copy of o with the template's temp folder renamed to this test's (fields and return values only)."""
        if isinstance(o, str):
            s = str(o)
            for a, b in pairs:
                s = s.replace(a, b)
            return s if type(o) is str else type(o)(s)
        if isinstance(o, PurePath):
            return type(o)(self.rebase(str(o), pairs))
        if isinstance(o, bytes):
            for a, b in pairs:
                o = o.replace(a.encode(), b.encode())
            return o
        if isinstance(o, list):
            return [self.rebase(x, pairs) for x in o]
        if isinstance(o, tuple):
            return tuple(self.rebase(x, pairs) for x in o)
        if isinstance(o, dict):
            return {self.rebase(k, pairs): self.rebase(v, pairs) for k, v in o.items()}
        if isinstance(o, (set, frozenset)):
            return type(o)(self.rebase(x, pairs) for x in o)
        if hasattr(o, "__dict__") and not isinstance(o, (type, types.FunctionType, types.MethodType)):
            c = copy.copy(o)
            for k, v in vars(o).items():
                setattr(c, k, self.rebase(v, pairs))
            return c
        return o

    def get(self, o, path):
        for k in path:
            o = getattr(o, k)
        return o

    def __call__(self, fn):
        @functools.wraps(fn)
        def run(*args, **kw):
            if self.depth:
                return fn(*args, **kw)
            obj = self.obj = args[0]
            base, root = Path(self.base(obj)), Path(self.root(obj))
            subs = sorted({str(base), os.path.realpath(base)}, key=len, reverse=True)
            needles = tuple(s.encode() for s in subs)
            before = dict(self.fields(obj, subs, self.grow))
            key = hashlib.sha256(repr((
                fn.__qualname__, self.canon(args[1:], subs), self.canon(kw, subs), sorted(before.items()),
                os.environ.get("TZ"), int(time.time() // self.SLOT),
                self.tree(root)[0], self.tree(base, skip=root)[0])).encode()).hexdigest()
            hit = self.memo.get(key)
            if hit is not None:
                self.hits += 1
                tpl, tb, attrs, deltas, ret = hit
                pairs = sorted({(tb[0], str(base)), (tb[1], os.path.realpath(base))},
                               key=lambda x: len(x[0]), reverse=True)
                if os.path.lexists(root):
                    shutil.rmtree(root)
                root.parent.mkdir(parents=True, exist_ok=True)
                shutil.copytree(tpl, root, symlinks=True)
                for k, v in attrs.items():
                    setattr(obj, k, self.rebase(copy.deepcopy(v), pairs))
                for path, d in deltas:
                    g = self.get(obj, path)
                    if isinstance(g, list):
                        g.extend(self.rebase(copy.deepcopy(d), pairs))
                    else:
                        g |= self.rebase(d, pairs)
                return obj if ret is _Stages else self.rebase(copy.deepcopy(ret), pairs)
            self.misses += 1
            side = self.tree(base, skip=root)[0]
            grow0 = []
            for path in self.grow:
                g = self.get(obj, path)
                grow0.append(len(g) if isinstance(g, list) else set(g))
            self.depth += 1
            try:
                ret = fn(*args, **kw)
            finally:
                self.depth -= 1
            if key in self.never:
                return ret
            after = dict(self.fields(obj, subs, self.grow))
            attrs = {k: vars(obj)[k] for k in after if before.get(k) != after[k]}
            deltas = []
            for path, g0 in zip(self.grow, grow0):
                g = self.get(obj, path)
                deltas.append((path, list(g[g0:]) if isinstance(g, list) else set(g) - g0))
            keep = (set(before) <= set(after)
                    and not any(p[0] in attrs and len(p) > 1 for p in self.grow)
                    and self.tree(base, skip=root)[0] == side
                    and os.path.isdir(root) and not os.path.islink(root)
                    and not self.tree(root, needles=needles)[1])
            if not keep:
                self.never.add(key)
                return ret
            if self.dir is None:
                self.dir = Path(tempfile.mkdtemp(prefix="dds-stage-"))
                atexit.register(shutil.rmtree, self.dir, True)
            self.n += 1
            tpl = self.dir / ("t%04d" % self.n)
            shutil.copytree(root, tpl, symlinks=True)
            self.memo[key] = (tpl, (str(base), os.path.realpath(base)), copy.deepcopy(attrs), copy.deepcopy(deltas),
                              _Stages if ret is obj else copy.deepcopy(ret))
            return ret
        return run


_stage = _Stages(base=lambda lab: lab.base, root=lambda lab: lab.R, grow=("nonce.used", "res"))


# ------------------------------------------------------------------------------------------------
# builders G0 .. G7 (claims doc 0.2) and the variants L and D
# ------------------------------------------------------------------------------------------------

DOT = "·"


def pin(lab, sid, kind, locator, model, content, tool=None, ext="txt"):
    """Pin one source: `SP next-id`, place the captured file, `SP add`. Returns the `add` result."""
    nxt = ok_run(lab.run("SP", "next-id"))
    got = deep_get(nxt.ans, "id")
    assert got == sid, "SP next-id printed %r, want %r\n%s" % (got, sid, nxt.brief())
    rel = ".truth/sources/%s.%s" % (sid, ext)
    lab.write(rel, content)
    args = ["add", "--id", sid, "--kind", kind, "--locator", locator, "--file", rel, "--model", model]
    if tool:
        args += ["--tool", tool]
    return lab.run("SP", *args)


@_stage
def g0(lab, **extras):
    """G0: git init, local user, nonce files, the config. No commit is made."""
    if lab.variant in ("L", "D"):
        extras.setdefault("ledger", True)
        extras.setdefault("pipeline_scripts", "pipe")
    lab.extras = dict(extras)
    for args in (("init", "-q"), ("config", "user.name", "own"), ("config", "user.email", "own@acme.test")):
        r = lab.git(*args)
        assert r.returncode == 0, "git %s failed: %s" % (args[0], r.stderr)
    lab.t["ann"] = lab.nonce.lines()
    lab.t["bob"] = lab.nonce.lines()
    lab.t["pub"] = lab.nonce.lines()
    lab.write("notes/ann.txt", lab.t["ann"])
    lab.write("notes/bob.txt", lab.t["bob"])
    lab.write("public/a.txt", lab.t["pub"])
    lab.write(".truth/design-docs.toml", cfg_text(lab.extras))
    if lab.variant in ("L", "D"):
        assert PIPE_SRC.is_dir(), "pipeline scripts folder missing"
        (lab.R / "pipe").mkdir(parents=True, exist_ok=True)
        for p in sorted(PIPE_SRC.glob("*.py")):
            if p.name.startswith("test_") or p.name == "dashboard.py":
                continue
            shutil.copyfile(p, lab.R / "pipe" / p.name)
        if lab.variant == "D":
            assert (PIPE_SRC / "dashboard.py").is_file(), "pipeline dashboard.py does not exist yet (D rows stay red)"
            assert STARTER.is_file(), "starter page build-dashboard.html does not exist yet (D rows stay red)"
            shutil.copyfile(PIPE_SRC / "dashboard.py", lab.R / "pipe" / "dashboard.py")
    return lab


@_stage
def g1(lab):
    """G1: pin S-01 (session), S-02 and S-03 (transcripts), S-04 (system, public); `DC --only sources`."""
    lab.t["own"] = lab.nonce.lines()
    ok_run(pin(lab, "S-01", "session", "session:own-01", "m1", lab.t["own"], ext="md"))
    ok_run(pin(lab, "S-02", "transcript", "notes:ann.txt", "m1", lab.t["ann"]))
    ok_run(pin(lab, "S-03", "transcript", "notes:bob.txt", "m1", lab.t["bob"]))
    ok_run(pin(lab, "S-04", "system", "pub:a.txt", "m2", lab.t["pub"], tool="reader-a"))
    ok_run(lab.run("DC", "--only", "sources"))


@_stage
def g2(lab, ann_text=None):
    """G2: the register. `ann_text` overrides VAL-ann-01's text (row 20g)."""
    t = lab.t
    t["val_own"] = lab.nonce.phrase(10)
    t["val_ann"] = ann_text if ann_text is not None else lab.nonce.phrase(10)
    t["val_bob"] = lab.nonce.phrase(10)
    t["con_ann"] = "What if " + lab.nonce.phrase(8)
    t["con_bob"] = "What if " + lab.nonce.phrase(8)
    t["intent"] = "every " + lab.nonce.phrase(5)
    ok_run(lab.run("CO", "open"))
    ok_run(lab.run("CO", "value", "add", "--handle", "own", "--text", t["val_own"], "--cite", "S-01#L1-2", "--status", "confirmed"))
    ok_run(lab.run("CO", "value", "add", "--handle", "ann", "--text", t["val_ann"], "--cite", "S-02#L1-2"))
    ok_run(lab.run("CO", "value", "add", "--handle", "bob", "--text", t["val_bob"], "--cite", "S-03#L1-2"))
    ok_run(lab.run("CO", "concern", "add", "--handle", "ann", "--value", "VAL-ann-01", "--cite", "S-02#L3-4", "--text", t["con_ann"]))
    ok_run(lab.run("CO", "concern", "add", "--handle", "bob", "--value", "VAL-bob-01", "--cite", "S-03#L3-4", "--text", t["con_bob"]))
    ok_run(lab.run("CO", "decision", "add", "--area", "X", "--title", "t", "--intent", t["intent"],
                   "--concern", "CON-ann-01", "--concern", "CON-bob-01"))
    ok_run(lab.run("CO", "decision", "confirm", "--id", "D-X-01", "--cite", "S-01#L5-6"))
    ok_run(lab.run("DC", "--only", "sources"))
    ok_run(lab.run("DC", "--only", "register"))


@_stage
def g3(lab):
    """G3: the design doc with one element block (fresh phrases; the Intent equals D-X-01's)."""
    t = lab.t
    for k in ("dec", "why", "other", "this"):
        t["e_" + k] = lab.nonce.phrase(4)
    text = ("#### E-X-01 %s t\nCites: D-X-01\nIntent: %s\nDecision: %s (S-04#L1-2)\nWhy this one: %s\n"
            "What the other costs: %s\nWhat this one costs: %s\nConfirms (draft): ann, bob\n"
            % (DOT, t["intent"], t["e_dec"], t["e_why"], t["e_other"], t["e_this"]))
    lab.write(P_DESIGN, text)
    for g in ("sources", "register", "elements"):
        ok_run(lab.run("DC", "--only", g))


def run_dashboard(lab):
    """The test's own run of the real dashboard.py (exit 0, cwd R). Not one of the five scripts."""
    py = lab.R / "pipe" / "dashboard.py"
    argv = [sys.executable, "-I", str(py), "--repo", str(lab.R), "--page", P_PAGE, "--slug", S]
    p = subprocess.run(argv, cwd=str(lab.R), env=_child_env(lab.W), capture_output=True, text=True, timeout=120)
    assert p.returncode == 0, "dashboard.py exit %s: %.300r %.300r" % (p.returncode, p.stdout, p.stderr)


def page_flow(lab):
    """Variant D, right after round 1's start: page init, gate row, data region, picture `pe`."""
    ok_run(lab.run("RO", "page", "init"))
    ok_run(lab.run("DC", "--gate", "sources"))
    run_dashboard(lab)
    page = lab.read(P_PAGE)
    assert page.count(MARK_BEGIN) == 1 and page.count(MARK_END) == 1, "page holds no single marker pair after dashboard.py"
    ids = []
    for p in sorted((lab.R / "docs" / "design").glob("*.md")):
        ids += re.findall(r"^#### (E-[A-Za-z0-9]+-\d+) " + DOT, p.read_text(encoding="utf-8"), re.M)
    svg = '<svg id="pe">\n' + "".join('<rect data-element="%s" data-phase="design-signoff"/>\n' % i for i in ids) + "</svg>\n"
    f = lab.W / "page-F.html"
    f.write_text(page.replace(MARK_BEGIN, svg + MARK_BEGIN), encoding="utf-8")
    ok_run(lab.run("RO", "page", "set", "--from", str(f)))


def page_picture_ids(page):
    """Picture ids of the page bytes, in page order: the id attribute of each <svg ...> opening tag, else svg-N by 1-based
    position among all svg elements. Copied from test_dds_verdicts_handoff.py (row 58a), since this lane imports nothing from another."""
    out = []
    for k, m in enumerate(re.finditer(rb"<svg\b.*?</svg>", page, re.S | re.I), 1):
        head = re.match(rb"<svg\b[^>]*>", m.group(0), re.I).group(0)
        idm = re.search(rb"(?<![A-Za-z0-9-])id\s*=\s*[\"']([^\"']+)[\"']", head)
        out.append(idm.group(1).decode() if idm else "svg-%d" % k)
    return out


def picture_flow(lab):
    """Variant D: question, answer, grader call on m3 and `match` grade for picture `pe`, then the same for every other
    picture of the set page (the starter template's own bare <svg> elements), in page order. Round 1 then holds a match
    for each picture id on the real page, so no picture is left without a match or a question."""
    t = lab.t
    t["q2"] = lab.nonce.phrase(6)
    ok_run(lab.run("RO", "question", "add", "--round", "1", "--picture", "pe", "--kind", "restate", "--text", t["q2"]))
    t["a2"] = lab.nonce.phrase(10)
    ok_run(lab.run("RO", "answer", "--round", "1", "--question", "Q-r01-02", "--kind", "answer", "--text", t["a2"]))
    r = ok_run(lab.run("RO", "call", "--round", "1", "--role", "grader", "--model", "m3",
                       "--input", "A-r01-02", "--input", "Q-r01-02"))
    assert deep_get(r.ans, "call") == "1:2", "picture grader call must print 1:2\n" + r.brief()
    ok_run(lab.run("RO", "grade", "--round", "1", "--question", "Q-r01-02", "--answer", "A-r01-02",
                   "--grade", "match", "--call", "1:2", "--support", "L1-2"))
    ids = page_picture_ids(lab.readb(P_PAGE))
    assert "pe" in ids, "the set page holds no picture `pe`: %r" % (ids,)
    # the question numbers continue after Q-r01-02 (element question 1, picture pe 2), one per remaining picture
    others = [pid for pid in ids if pid != "pe"]
    for n, pid in enumerate(others, 3):
        q, a = "Q-r01-%02d" % n, "A-r01-%02d" % n
        ok_run(lab.run("RO", "question", "add", "--round", "1", "--picture", pid, "--kind", "restate", "--text", lab.nonce.phrase(6)))
        ok_run(lab.run("RO", "answer", "--round", "1", "--question", q, "--kind", "answer", "--text", lab.nonce.phrase(10)))
        r = ok_run(lab.run("RO", "call", "--round", "1", "--role", "grader", "--model", "m3", "--input", a, "--input", q))
        assert deep_get(r.ans, "call") == "1:%d" % n, "picture %s grader call must print 1:%d\n%s" % (pid, n, r.brief())
        ok_run(lab.run("RO", "grade", "--round", "1", "--question", q, "--answer", a,
                       "--grade", "match", "--call", "1:%d" % n, "--support", "L1-2"))


@_stage
def g4(lab):
    """G4: round 1 (element question, answer, grader call 1:1, match, full DC, ready, full DC)."""
    t = lab.t
    ok_run(lab.run("RO", "start", "--drafter-model", "m1", "--cause", "S-04#L1-2"))
    if lab.variant == "D":
        page_flow(lab)
    t["q1"] = lab.nonce.phrase(6)
    ok_run(lab.run("RO", "question", "add", "--round", "1", "--element", "E-X-01", "--kind", "restate", "--text", t["q1"]))
    t["a1"] = lab.nonce.phrase(10)
    r = ok_run(lab.run("RO", "answer", "--round", "1", "--question", "Q-r01-01", "--kind", "answer", "--text", t["a1"]))
    assert names(r.ans, "A-r01-01"), "answer must print its id A-r01-01\n" + r.brief()
    r = ok_run(lab.run("RO", "call", "--round", "1", "--role", "grader", "--model", "m3",
                       "--input", "A-r01-01", "--input", "E-X-01"))
    assert deep_get(r.ans, "call") == "1:1", "G4 grader call must print 1:1\n" + r.brief()
    ok_run(lab.run("RO", "grade", "--round", "1", "--question", "Q-r01-01", "--answer", "A-r01-01",
                   "--grade", "match", "--call", "1:1", "--support", "L1-2"))
    if lab.variant == "D":
        picture_flow(lab)
    ok_run(lab.run("DC"))
    ok_run(lab.run("RO", "ready", "--round", "1"))
    ok_run(lab.run("DC"))
    if lab.variant == "D":
        ok_run(lab.run("DC"))
        ok_run(lab.run("RO", "start", "--drafter-model", "m1", "--cause", "S-04#L1-2"))
        ok_run(lab.run("DC"))
        ok_run(lab.run("RO", "ready", "--round", "2"))
        ok_run(lab.run("DC"))


@_stage
def g5(lab):
    """G5: release. Writes packet P-acme-01, stakeholder files for ann and bob, the note."""
    ok_run(lab.run("RV", "release"))


@_stage
def g6(lab):
    """G6: both stakeholders record yes on E-X-01; sign-off."""
    ok_run(lab.run("RV", "record", "--packet", "P-acme-01", "--element", "E-X-01", "--handle", "ann",
                   "--verdict", "yes", "--cite", "S-02#L5-6"))
    ok_run(lab.run("RV", "record", "--packet", "P-acme-01", "--element", "E-X-01", "--handle", "bob",
                   "--verdict", "yes", "--cite", "S-03#L5-6"))
    ok_run(lab.run("DC", "--signoff"))


@_stage
def g7(lab):
    """G7: handoff manifest and its check."""
    ok_run(lab.run("DC", "--handoff"))
    ok_run(lab.run("DC", "--handoff", "--check"))


def chain(lab, upto, **extras):
    """Run G0 .. `upto` (e.g. "g4") on `lab`."""
    n = int(upto[1:])
    g0(lab, **extras)
    for i, fn in enumerate((g1, g2, g3, g4, g5, g6, g7), start=1):
        if i > n:
            break
        fn(lab)
    return lab


def built(tmp_path, upto, variant="G", audit=False, **extras):
    lab = Lab(tmp_path, variant)
    if audit:
        lab.enable_audit()
    return chain(lab, upto, **extras)


def privacy(lab):
    return lab.run("DC", "--only", "privacy")


def plant(lab, rel, original, body):
    """Write `original` plus a new `## Appendix` section holding `body`. The appendix heading ends
    the element and decision blocks above it, so their block hashes stay as they were."""
    lab.write(rel, original.rstrip("\n") + "\n\n## Appendix\n" + body + "\n")


def calls1(lab):
    return calls_of(lab.jread(P_ROUND1))


def set_model(entry, model):
    h = find_holder(entry, "model")
    assert h is not None, "call entry holds no `model` key (keys %s)" % sorted(entry)
    h["model"] = model


def edit_entry(lab, idx, fn):
    obj = lab.jread(P_ROUND1)
    cs = calls_of(obj)
    assert len(cs) > idx, "round file holds %d calls, want index %d" % (len(cs), idx)
    fn(cs[idx])
    lab.jwrite(P_ROUND1, obj)


# ================================================================================================
# C-DDS-18  RO call records: inputs hashed from disk, class derived, refusals before any write
# ================================================================================================

def ro_call(lab, role, model=None, inputs=(), owner=False, extra=()):
    args = ["call", "--round", "1", "--role", role]
    if owner:
        args.append("--owner-graded")
    if model:
        args += ["--model", model]
    for i in inputs:
        args += ["--input", i]
    return lab.run("RO", *args, *extra)


def call_ref(res):
    return deep_get(res.ans, "call")


def index_line(lab, sid):
    for ln in lab.read(P_INDEX).splitlines():
        if ln.strip() and json.loads(ln).get("id") == sid:
            return ln
    raise AssertionError("no index line for %s" % sid)


def refused(lab, role, model=None, inputs=(), owner=False, extra=()):
    """One refused `RO call`: the refusal triple, snapshot taken right before the call."""
    before = lab.snap()
    res = ro_call(lab, role, model, inputs, owner, extra)
    return refusal_triple(lab, res, before)


def test_18a_call_entry_stores_measured_hashes(tmp_path):
    """@claim C-DDS-18 row 18a: G4's grader call stores A-r01-01 and E-X-01 with the test's own block hashes,
    class private, model m3."""
    lab = built(tmp_path, "g4")
    entry = calls1(lab)[0]
    ids = sorted(x.get("id") for x in entry_inputs(entry))
    assert ids == ["A-r01-01", "E-X-01"], "stored input ids: %s" % ids
    got_a = input_hashes(entry, "A-r01-01")
    want_a = answer_hashes(lab.read(P_ANS1), "A-r01-01")
    assert len(got_a) == 1 and got_a[0] in want_a, "A-r01-01 stored %s, measured readings %s" % (got_a, sorted(want_a))
    got_e = input_hashes(entry, "E-X-01")
    assert got_e == [element_hash(lab.read(P_DESIGN), "E-X-01")], "E-X-01 stored %s" % got_e
    assert entry_class(entry) == "private"
    assert entry.get("model") == "m3"


def test_18b_public_reader_call_and_register_input(tmp_path):
    """@claim C-DDS-18 row 18b: reader on m2 with the public S-04 stores class public; the same call with
    REGISTER added gives the refusal triple. Twin: that call on m3 exits 0 with class private."""
    lab = built(tmp_path, "g4")
    refused(lab, "reader", "m2", ["S-04", "REGISTER"])
    res = ok_run(ro_call(lab, "reader", "m2", ["S-04"]))
    assert call_ref(res) == "1:2", "the refusal must not take an index\n" + res.brief()
    cs = calls1(lab)
    assert len(cs) == 2, "calls after one refusal and one success: %d" % len(cs)
    assert entry_class(cs[1]) == "public"
    assert [x["id"] for x in entry_inputs(cs[1])] == ["S-04"]
    assert input_hashes(cs[1], "S-04") == [sha(lab.readb(".truth/sources/S-04.txt"))]
    twin = ok_run(ro_call(lab, "reader", "m3", ["S-04", "REGISTER"]))
    assert call_ref(twin) == "1:3", twin.brief()
    e = calls1(lab)[2]
    assert entry_class(e) == "private"
    assert input_hashes(e, "REGISTER") == [sha(lab.readb(P_PEOPLE))]


def test_18c_private_source_on_off_list_model(tmp_path):
    """@claim C-DDS-18 row 18c: reader on m2 with the private S-02 gives the refusal triple. Twin: on m3, exit 0,
    class private, hash of the captured bytes."""
    lab = built(tmp_path, "g4")
    refused(lab, "reader", "m2", ["S-02"])
    res = ok_run(ro_call(lab, "reader", "m3", ["S-02"]))
    assert call_ref(res) == "1:2", res.brief()
    e = calls1(lab)[1]
    assert entry_class(e) == "private"
    assert input_hashes(e, "S-02") == [sha(lab.readb(".truth/sources/S-02.txt"))]


def test_18d_call_with_no_input(tmp_path):
    """@claim C-DDS-18 row 18d: reader on m3 with no --input gives the refusal triple. Twin: the same call with
    --input S-04 exits 0."""
    lab = built(tmp_path, "g4")
    refused(lab, "reader", "m3", [])
    res = ok_run(ro_call(lab, "reader", "m3", ["S-04"]))
    assert call_ref(res) == "1:2", res.brief()
    assert len(calls1(lab)) == 2


@pytest.mark.parametrize("role", ["grader", "conflict-reader", "case-writer"])
def test_18e_judging_roles_refuse_the_drafter_model(tmp_path, role):
    """@claim C-DDS-18 row 18e: grader, conflict-reader and case-writer on round 1's drafter model m1 with S-04
    give the refusal triple. Twin: the same role on m2 exits 0."""
    lab = built(tmp_path, "g4")
    refused(lab, role, "m1", ["S-04"])
    res = ok_run(ro_call(lab, role, "m2", ["S-04"]))
    assert call_ref(res) == "1:2", res.brief()
    assert entry_class(calls1(lab)[1]) == "public"


def test_18e_other_role_may_use_the_drafter_model(tmp_path):
    """@claim C-DDS-18 row 18e: `--role other --model m1 --input S-04` exits 0 (only three roles refuse m1)."""
    lab = built(tmp_path, "g4")
    res = ok_run(ro_call(lab, "other", "m1", ["S-04"]))
    assert call_ref(res) == "1:2", res.brief()
    e = calls1(lab)[1]
    assert e.get("model") == "m1" and entry_class(e) == "public"


def test_18f_owner_graded_call_stores_owner(tmp_path):
    """@claim C-DDS-18 row 18f: `--role grader --owner-graded --input A-r01-01` stores model owner and
    owner_graded true; G4's own entry keeps m3 and is not owner graded."""
    lab = built(tmp_path, "g4")
    res = ok_run(ro_call(lab, "grader", None, ["A-r01-01"], owner=True))
    assert call_ref(res) == "1:2", res.brief()
    cs = calls1(lab)
    assert len(cs) == 2
    assert cs[1].get("model") == "owner", "model: %r" % (cs[1].get("model"),)
    assert cs[1].get("owner_graded") is True, "owner_graded: %r" % (cs[1].get("owner_graded"),)
    assert cs[0].get("model") == "m3" and cs[0].get("owner_graded") in (None, False)
    assert input_hashes(cs[1], "A-r01-01") and input_hashes(cs[1], "A-r01-01")[0] in answer_hashes(lab.read(P_ANS1), "A-r01-01")


def test_18g_absent_captured_file_hashes_the_index_line(tmp_path):
    """@claim C-DDS-18 row 18g: with S-04's captured file deleted and `DC --only sources` rerun, reader on m2
    with S-04 stores the sha256 of S-04's index line. Twin: with the file present it stores the file's hash."""
    lab = built(tmp_path, "g4")
    twin = ok_run(ro_call(lab, "reader", "m2", ["S-04"]))
    assert input_hashes(calls1(lab)[-1], "S-04") == [sha(lab.readb(".truth/sources/S-04.txt"))], twin.brief()
    line = index_line(lab, "S-04")
    readings = {sha(line), sha(line + "\n")}
    lab.rm(".truth/sources/S-04.txt")
    ok_run(lab.run("DC", "--only", "sources"))
    res = ok_run(ro_call(lab, "reader", "m2", ["S-04"]))
    assert call_ref(res) == "1:3", res.brief()
    got = input_hashes(calls1(lab)[-1], "S-04")
    assert len(got) == 1 and got[0] in readings, "stored %s, measured readings %s" % (got, sorted(readings))
    assert entry_class(calls1(lab)[-1]) == "public"


def test_18h_class_flag_is_a_usage_error(tmp_path):
    """@claim C-DDS-18 row 18h: `RO call ... --class public` gives the usage triple (the class comes from
    the inputs, never a flag). Twin: the same call without the flag exits 0 and stores class private."""
    lab = built(tmp_path, "g4")
    before = lab.snap()
    res = ro_call(lab, "reader", "m3", ["S-02"], extra=["--class", "public"])
    usage_triple(lab, res, before)
    twin = lab.run("RO", "call", "--round", "1", "--role", "reader", "--model", "m3", "--input", "S-02")
    usage_twin(twin)
    ok_run(twin)
    assert entry_class(calls1(lab)[-1]) == "private"


def test_18i_call_references_follow_the_calls_list(tmp_path):
    """@claim C-DDS-18 row 18i: three more calls after G4 print 1:2, 1:3, 1:4 in order; a refusal between two of
    them takes no index; each reference points at its own entry."""
    lab = built(tmp_path, "g4")
    plan = [("reader", "m2", ["S-04"]), ("other", "m1", ["E-X-01"]), ("reader", "m3", ["S-04", "E-X-01"])]
    got = []
    for i, (role, model, inputs) in enumerate(plan):
        if i == 1:
            refused(lab, "reader", "m2", ["S-02"])
        got.append(call_ref(ok_run(ro_call(lab, role, model, inputs))))
    assert got == ["1:2", "1:3", "1:4"], got
    cs = calls1(lab)
    assert len(cs) == 4
    for k, (role, model, inputs) in enumerate(plan, start=1):
        assert cs[k].get("model") == model, "entry %d model %r" % (k + 1, cs[k].get("model"))
        assert sorted(x["id"] for x in entry_inputs(cs[k])) == sorted(inputs), "entry %d inputs" % (k + 1)


def test_18j_decision_and_element_inputs_follow_their_citations(tmp_path):
    """@claim C-DDS-18 row 18j: reader on m2 with D-X-01 (its Act line cites the private S-01) gives the refusal
    triple; reader on m2 with E-X-01 (cites only S-04 and a decision id) exits 0, class public. Twin: D-X-01 on m3
    exits 0, class private, stored hash is the block hash."""
    lab = built(tmp_path, "g4")
    refused(lab, "reader", "m2", ["D-X-01"])
    res = ok_run(ro_call(lab, "reader", "m2", ["E-X-01"]))
    assert call_ref(res) == "1:2", res.brief()
    e = calls1(lab)[1]
    assert entry_class(e) == "public"
    assert input_hashes(e, "E-X-01") == [element_hash(lab.read(P_DESIGN), "E-X-01")]
    twin = ok_run(ro_call(lab, "reader", "m3", ["D-X-01"]))
    assert call_ref(twin) == "1:3", twin.brief()
    e = calls1(lab)[2]
    assert entry_class(e) == "private"
    got = input_hashes(e, "D-X-01")
    assert len(got) == 1 and got[0] in decision_hashes(lab.read(P_DECISIONS), "D-X-01"), "D-X-01 stored %s" % got


# ================================================================================================
# C-DDS-19  DC --only privacy re-derives every stored call's class (hand-edited round files)
# ================================================================================================

def clean_baseline(lab):
    """`DC --only privacy` on the untouched G4 repo: exit 0, no finding (the twin of every edit below)."""
    res = ok_run(privacy(lab))
    assert not lst(res.ans, "findings"), "untouched G4 repo reads dirty\n" + res.brief()
    return res


def test_19a_off_list_model_on_a_private_call_is_flagged(tmp_path):
    """@claim C-DDS-19 row 19a: G4's call entry hand-set to model m2 and class public: exit 1 with
    class_model_mismatch naming the round file, and the same flag when the entry says private. Twin: model m3
    (on the list) with class public reads clean, because the stored class is never read."""
    lab = built(tmp_path, "g4")
    clean_baseline(lab)

    def edit(model, cls):
        def fn(entry):
            set_model(entry, model)
            entry[class_key(entry)] = cls
        edit_entry(lab, 0, fn)

    edit("m2", "public")
    ans = ok_json(privacy(lab), 1)
    assert ans.get("ok") is False and ans.get("exit") == 1
    assert finds(ans, "class_model_mismatch", "docs/design/rounds/acme-r01.json"), json.dumps(ans)[:600]
    edit("m2", "private")
    ans = ok_json(privacy(lab), 1)
    assert finds(ans, "class_model_mismatch", "docs/design/rounds/acme-r01.json"), json.dumps(ans)[:600]
    edit("m3", "public")
    res = ok_run(privacy(lab))
    assert not finds(res.ans, "class_model_mismatch"), res.brief()


def test_19b_call_without_inputs_is_flagged(tmp_path):
    """@claim C-DDS-19 row 19b: the entry's inputs hand-set to []: exit 1 with call_no_inputs. Twin: the
    untouched repo reads clean."""
    lab = built(tmp_path, "g4")
    clean_baseline(lab)

    def fn(entry):
        entry[inputs_key(entry)] = []
    edit_entry(lab, 0, fn)
    ans = ok_json(privacy(lab), 1)
    assert finds(ans, "call_no_inputs"), json.dumps(ans)[:600]


def test_19c_changed_answer_text_is_flagged(tmp_path):
    """@claim C-DDS-19 row 19c: one nonce word of the A-r01-01 answer text replaced in the answers file:
    input_hash_differs naming A-r01-01. Twin: the untouched repo reads clean."""
    lab = built(tmp_path, "g4")
    clean_baseline(lab)
    old = lab.t["a1"].split()[0]
    text = lab.read(P_ANS1)
    assert old in text, "answers file lost the answer text"
    lab.write(P_ANS1, text.replace(old, lab.nonce.word(), 1))
    ans = ok_json(privacy(lab), 1)
    assert finds(ans, "input_hash_differs", "A-r01-01"), json.dumps(ans)[:600]


def test_19d_absent_answers_file_is_a_note(tmp_path):
    """@claim C-DDS-19 row 19d: the answers file deleted: exit 0 with a not_here note naming A-r01, and no
    input_hash_differs finding. Twin: the untouched repo holds no such note."""
    lab = built(tmp_path, "g4")
    base = clean_baseline(lab)
    assert not notes_of(base.ans, "not_here", "A-r01"), "untouched repo already holds a not_here note"
    lab.rm(P_ANS1)
    res = ok_run(privacy(lab))
    assert notes_of(res.ans, "not_here", "A-r01"), "no not_here note for the absent answers file\n" + res.brief()
    assert not lst(res.ans, "findings"), "an absent file must stay a note, never a finding\n" + res.brief()


def test_19e_owner_graded_call_is_a_note(tmp_path):
    """@claim C-DDS-19 row 19e: a second call made with --owner-graded: exit 0 with exactly one owner_graded note
    naming round 1's call 1:2, and no finding. Twin: before that call the repo holds no owner_graded note.
    Limit: the needle "1:2" is a substring of "1:20"; the call_ref precheck and the single-note count close
    that gap here, because the only owner-graded call in the repo is the one just made."""
    lab = built(tmp_path, "g4")
    base = clean_baseline(lab)
    assert not notes_of(base.ans, "owner_graded"), "G4 holds an owner_graded note before any owner-graded call"
    res = ok_run(ro_call(lab, "grader", None, ["A-r01-01"], owner=True))
    assert call_ref(res) == "1:2", res.brief()
    res = ok_run(privacy(lab))
    notes = notes_of(res.ans, "owner_graded")
    assert len(notes) == 1, "want one owner_graded note, got %d\n%s" % (len(notes), res.brief())
    assert notes_of(res.ans, "owner_graded", "1:2"), "the note must name call 1:2\n" + res.brief()
    assert not finds(res.ans, "owner_graded"), "an owner_graded entry must be a note, not a finding"


def test_19f_public_call_marked_private_is_not_flagged(tmp_path):
    """@claim C-DDS-19 row 19f: a public call (reader, m2, S-04) hand-set to class private: exit 0 and no
    finding. Twin: the same call with a private input (S-02) on m2, edited by hand to class public, is flagged."""
    lab = built(tmp_path, "g4")
    res = ok_run(ro_call(lab, "reader", "m2", ["S-04"]))
    assert call_ref(res) == "1:2", res.brief()
    clean_baseline(lab)

    def fn(entry):
        entry[class_key(entry)] = "private"
    edit_entry(lab, 1, fn)
    res = ok_run(privacy(lab))
    assert not lst(res.ans, "findings"), "a public call was flagged on its stored class\n" + res.brief()

    def twin(entry):
        set_model(entry, "m2")
        entry[class_key(entry)] = "public"
        entry[inputs_key(entry)] = [{"id": "S-02", "sha256": sha(lab.readb(".truth/sources/S-02.txt"))}]
    edit_entry(lab, 1, twin)
    ans = ok_json(privacy(lab), 1)
    assert finds(ans, "class_model_mismatch", "docs/design/rounds/acme-r01.json"), json.dumps(ans)[:600]


# ================================================================================================
# C-DDS-20  leak scan: a run of `leak_words` words from a private file inside a committed file
# ================================================================================================

def run_of(text, n=8, start=0):
    """n consecutive words of a nonce text. The nonce files hold 12 words a line, so start 2 and n 8
    stay inside the first line."""
    w = words(text)
    assert len(w) >= start + n, "text holds %d words, want %d" % (len(w), start + n)
    return w[start:start + n]


def captured(lab, sid):
    hits = sorted((lab.R / ".truth" / "sources").glob(sid + ".*"))
    return hits[0] if hits else None


def private_counts(lab):
    """(present, absent): private files the scan can read and private files it cannot find, counted by the
    test from disk. Private = captured files of sources outside `pub:*`, the people file (while kept out of
    git), the reasons file, every answers file."""
    present = absent = 0
    for line in lab.read(P_INDEX).splitlines():
        if not line.strip():
            continue
        row = json.loads(line)
        if str(row.get("locator", "")).startswith("pub:"):
            continue
        if captured(lab, row["id"]):
            present += 1
        else:
            absent += 1
    answers = sorted(str(p.relative_to(lab.R)) for p in (lab.R / ".truth" / "design-rounds").glob("r*-answers.md"))
    present += sum(1 for rel in [P_PEOPLE, P_REASONS] + answers if lab.has(rel))
    return present, absent


def page_text(inside="", outside=""):
    return ("<!doctype html>\n<html><head><meta charset=\"utf-8\"><title>build</title></head><body>\n"
            "<h1>build</h1>\n" + outside + "\n" + MARK_BEGIN + "\n" + inside + "\n" + MARK_END + "\n</body></html>\n")


def test_20a_run_of_leak_words_in_a_design_doc(tmp_path):
    """@claim C-DDS-20 row 20a: 8 consecutive words of S-02's captured file appended to the design doc give exit 1
    with leaked_run naming the design doc and S-02. Twin: 7 words exit 0 (a run one word short must not flag)."""
    lab = built(tmp_path, "g4")
    clean_baseline(lab)
    orig = lab.read(P_DESIGN)
    plant(lab, P_DESIGN, orig, " ".join(run_of(lab.t["ann"], 7, 2)))
    res = ok_run(privacy(lab))
    assert not finds(res.ans, "leaked_run"), "a run one word short of leak_words was flagged\n" + res.brief()
    plant(lab, P_DESIGN, orig, " ".join(run_of(lab.t["ann"], 8, 2)))
    ans = ok_json(privacy(lab), 1)
    assert ans.get("ok") is False and ans.get("exit") == 1
    assert finds(ans, "leaked_run", "docs/design/acme-design.md", "S-02"), json.dumps(ans)[:600]


def test_20b_answer_holds_no_word_of_the_run(tmp_path):
    """@claim C-DDS-20 row 20b: the Answer of 20a's 8-word run (stdout and stderr) holds none of the planted
    words. Twin: the same Answer does hold the finding, so the run was real."""
    lab = built(tmp_path, "g4")
    clean_baseline(lab)
    run = run_of(lab.t["ann"], 8, 2)
    plant(lab, P_DESIGN, lab.read(P_DESIGN), " ".join(run))
    res = privacy(lab)
    ans = ok_json(res, 1)
    assert finds(ans, "leaked_run", "docs/design/acme-design.md", "S-02"), json.dumps(ans)[:600]
    blob = (res.out + "\n" + res.err).lower()
    shown = [w for w in run if w.lower() in blob]
    assert not shown, "the Answer printed %d words of the run: %s" % (len(shown), shown)


def test_20c_answer_text_in_a_round_file(tmp_path):
    """@claim C-DDS-20 row 20c: 8 words of A-r01-01's text added as a new string value in the round file give
    leaked_run naming that file and A-r01. Twin: the same plant with commit_answers = true exits 0."""

    def plant_in_round(lab):
        obj = lab.jread(P_ROUND1)
        obj["probe"] = " ".join(run_of(lab.t["a1"], 8, 0))
        lab.jwrite(P_ROUND1, obj)

    lab = built(tmp_path / "d", "g4")
    clean_baseline(lab)
    plant_in_round(lab)
    ans = ok_json(privacy(lab), 1)
    assert finds(ans, "leaked_run", "docs/design/rounds/acme-r01.json", "A-r01"), json.dumps(ans)[:600]
    twin = built(tmp_path / "t", "g4", commit_answers=True)
    clean_baseline(twin)
    plant_in_round(twin)
    res = ok_run(privacy(twin))
    assert not finds(res.ans, "leaked_run"), "commit_answers = true must stop the answers scan\n" + res.brief()


@pytest.mark.parametrize("shape", ["two_lines", "comma_join", "upper_case", "all_three"])
def test_20d_disguised_run_is_still_flagged(tmp_path, shape):
    """@claim C-DDS-20 row 20d: the 8 words of 20a planted over two lines, joined by `, `, in upper case (and all
    three at once) are each still leaked_run. Twin: the clean baseline reads exit 0 first."""
    lab = built(tmp_path, "g4")
    clean_baseline(lab)
    run = run_of(lab.t["ann"], 8, 2)
    if shape == "two_lines":
        body = " ".join(run[:4]) + "\n" + " ".join(run[4:])
    elif shape == "comma_join":
        body = ", ".join(run)
    elif shape == "upper_case":
        body = " ".join(run).upper()
    else:
        up = [w.upper() for w in run]
        body = ", ".join(up[:4]) + "\n" + ", ".join(up[4:])
    plant(lab, P_DESIGN, lab.read(P_DESIGN), body)
    ans = ok_json(privacy(lab), 1)
    assert finds(ans, "leaked_run", "docs/design/acme-design.md", "S-02"), "%s: %s" % (shape, json.dumps(ans)[:600])


def test_20e_leak_words_config_sets_the_run_length(tmp_path):
    """@claim C-DDS-20 row 20e: with leak_words = 6 a 6-word run of S-02 is flagged (leaked_run naming the
    design doc and S-02) and a 5-word run exits 0."""
    lab = built(tmp_path, "g4", leak_words=6)
    clean_baseline(lab)
    orig = lab.read(P_DESIGN)
    plant(lab, P_DESIGN, orig, " ".join(run_of(lab.t["ann"], 5, 2)))
    res = ok_run(privacy(lab))
    assert not finds(res.ans, "leaked_run"), "a 5-word run was flagged at leak_words = 6\n" + res.brief()
    plant(lab, P_DESIGN, orig, " ".join(run_of(lab.t["ann"], 6, 2)))
    ans = ok_json(privacy(lab), 1)
    assert finds(ans, "leaked_run", "docs/design/acme-design.md", "S-02"), json.dumps(ans)[:600]


def test_20f_reason_text_and_register_text_in_a_decisions_file(tmp_path):
    """@claim C-DDS-20 row 20f: 8 words of an RSN block's reason text (after a park) planted in the decisions
    file give leaked_run naming that file and RSN-01 (not REGISTER); 8 words of VAL-ann-01's text there give
    leaked_run naming REGISTER (not RSN-01). Twin: the clean baseline reads exit 0 first."""
    lab = built(tmp_path, "g3")
    t = lab.t
    t["con_ann2"] = "What if " + lab.nonce.phrase(8)
    t["reason"] = lab.nonce.phrase(10)
    ok_run(lab.run("CO", "concern", "add", "--handle", "ann", "--value", "VAL-ann-01", "--cite", "S-02#L7-8",
                   "--text", t["con_ann2"]))
    ok_run(lab.run("CO", "park", "--concern", "CON-ann-02", "--reason-text", t["reason"], "--cite", "S-01#L7-8"))
    assert "RSN-01" in lab.read(P_REASONS), "park must write a ### RSN-01 block into the reasons file"
    # the new concern and the park changed the register's bytes: `RO start` reads a fresh register result (R-DDS-02)
    ok_run(lab.run("DC", "--only", "register"))
    g4(lab)
    clean_baseline(lab)
    orig = lab.read(P_DECISIONS)
    plant(lab, P_DECISIONS, orig, " ".join(run_of(t["reason"], 8, 0)))
    ans = ok_json(privacy(lab), 1)
    assert finds(ans, "leaked_run", "docs/decisions/acme-decisions.md", "RSN-01"), json.dumps(ans)[:600]
    assert not finds(ans, "leaked_run", "REGISTER"), "reason words attributed to REGISTER\n" + json.dumps(ans)[:600]
    plant(lab, P_DECISIONS, orig, " ".join(run_of(t["val_ann"], 8, 0)))
    ans = ok_json(privacy(lab), 1)
    assert finds(ans, "leaked_run", "docs/decisions/acme-decisions.md", "REGISTER"), json.dumps(ans)[:600]
    assert not finds(ans, "leaked_run", "RSN-01"), "register words attributed to RSN-01\n" + json.dumps(ans)[:600]


def test_20g_committed_people_file_holding_a_source_run(tmp_path):
    """@claim C-DDS-20 row 20g: with commit_register = true and VAL-ann-01's text set to 8 consecutive words of
    S-02, `DC --only privacy` exits 1 with leaked_run naming docs/decisions/acme-people.md and S-02. Twin:
    commit_register = false with the same text exits 0."""

    def build(base, committed):
        lab = Lab(base)
        g0(lab, commit_register=committed)
        g1(lab)
        g2(lab, ann_text=" ".join(run_of(lab.t["ann"], 8, 2)))
        return lab

    lab = build(tmp_path / "c", True)
    assert lab.has(P_PEOPLE_C), "commit_register = true must put the people file at docs/decisions/acme-people.md"
    ans = ok_json(privacy(lab), 1)
    assert finds(ans, "leaked_run", "docs/decisions/acme-people.md", "S-02"), json.dumps(ans)[:600]
    assert not finds(ans, "leaked_run", "REGISTER"), "the committed people file counted as a private source: " + json.dumps(ans)[:600]
    twin = build(tmp_path / "p", False)
    assert twin.has(P_PEOPLE) and not twin.has(P_PEOPLE_C)
    res = ok_run(privacy(twin))
    assert not finds(res.ans, "leaked_run"), "an uncommitted people file was scanned as a committed one\n" + res.brief()


def test_20h_page_data_region_is_skipped_text_outside_is_scanned(tmp_path):
    """@claim C-DDS-20 row 20h: 8 words of S-02 inside the page's data region give no finding; the same words in
    an HTML comment outside the region give leaked_run naming the page."""
    lab = built(tmp_path, "g4")
    clean_baseline(lab)
    run = " ".join(run_of(lab.t["ann"], 8, 2))
    lab.write(P_PAGE, page_text(inside='{"probe": "%s"}' % run))
    res = ok_run(privacy(lab))
    assert not finds(res.ans, "leaked_run"), "data-region text was scanned\n" + res.brief()
    lab.write(P_PAGE, page_text(inside='{"probe": "none"}', outside="<!-- %s -->" % run))
    ans = ok_json(privacy(lab), 1)
    assert finds(ans, "leaked_run", "docs/design/build-dashboard.html", "S-02"), json.dumps(ans)[:600]


def test_20i_public_source_words_are_not_a_leak(tmp_path):
    """@claim C-DDS-20 row 20i: 8 words of the public S-04 in the design doc give no finding. Twin: 8 words of
    the private S-02 in the same place are flagged, and the finding does not name S-04."""
    lab = built(tmp_path, "g4")
    clean_baseline(lab)
    orig = lab.read(P_DESIGN)
    plant(lab, P_DESIGN, orig, " ".join(run_of(lab.t["pub"], 8, 2)))
    res = ok_run(privacy(lab))
    assert not finds(res.ans, "leaked_run"), "a public source was flagged\n" + res.brief()
    plant(lab, P_DESIGN, orig, " ".join(run_of(lab.t["ann"], 8, 2)))
    ans = ok_json(privacy(lab), 1)
    assert finds(ans, "leaked_run", "docs/design/acme-design.md", "S-02"), json.dumps(ans)[:600]
    assert not finds(ans, "leaked_run", "S-04"), json.dumps(ans)[:600]


def test_20j_counts_move_with_an_absent_private_file(tmp_path):
    """@claim C-DDS-20 row 20j: with S-03's captured file deleted `DC --only privacy` exits 0 with a not_here note
    naming S-03, skipped equal to 1 and to the twin's plus 1, scanned equal to the twin's minus 1. The counts
    also equal the test's own count of private files on disk."""
    twin = built(tmp_path / "twin", "g4")
    t_res = ok_run(privacy(twin))
    t_scan, t_skip = deep_get(t_res.ans, "scanned"), deep_get(t_res.ans, "skipped")
    assert isinstance(t_scan, int) and isinstance(t_skip, int), "Answer holds no scanned / skipped counts\n" + t_res.brief()
    assert (t_scan, t_skip) == private_counts(twin), "twin counts %s, disk %s" % ((t_scan, t_skip), private_counts(twin))
    assert not notes_of(t_res.ans, "not_here", "S-03"), "untouched repo already holds a not_here note for S-03"
    lab = built(tmp_path / "subject", "g4")
    lab.rm(".truth/sources/S-03.txt")
    res = ok_run(privacy(lab))
    scan, skip = deep_get(res.ans, "scanned"), deep_get(res.ans, "skipped")
    assert notes_of(res.ans, "not_here", "S-03"), "no not_here note naming S-03\n" + res.brief()
    assert not lst(res.ans, "findings"), "an absent file must stay a note, never a finding\n" + res.brief()
    assert skip == 1 and skip == t_skip + 1, "skipped %r, twin %r" % (skip, t_skip)
    assert scan == t_scan - 1, "scanned %r, twin %r" % (scan, t_scan)
    assert (scan, skip) == private_counts(lab), "counts %s, disk %s" % ((scan, skip), private_counts(lab))


LEAK_PLACES = {"index": P_INDEX,
               "review": "docs/design/review/acme-notes.md",
               "handoff": "docs/design/acme-design-handoff.json"}


def plant_in_place(lab, place, words):
    """Put `words` into one more kind of committed file that the claim's predicate lists."""
    rel = LEAK_PLACES[place]
    if place == "index":
        rows = [json.loads(ln) for ln in lab.read(P_INDEX).splitlines() if ln.strip()]
        for row in rows:
            if row.get("id") == "S-04":
                row["note"] = words
        lab.write(P_INDEX, "\n".join(json.dumps(row, sort_keys=True) for row in rows) + "\n")
    elif place == "review":
        lab.write(rel, "# review notes\n\n<!-- " + words + " -->\n")
    else:
        lab.write(rel, json.dumps({"version": 1, "probe": words}) + "\n")
    return rel


@pytest.mark.parametrize("place", ["index", "review", "handoff"])
def test_20a_run_in_every_committed_file_kind_is_flagged(tmp_path, place):
    """@claim C-DDS-20 row 20a (the predicate's other committed files): 8 words of S-02 planted in the source
    index, a file under docs/design/review/, or the handoff file give leaked_run naming that file and S-02.
    Twin: 7 words in the same place give no leaked_run."""
    lab = built(tmp_path, "g4")
    clean_baseline(lab)
    rel = plant_in_place(lab, place, " ".join(run_of(lab.t["ann"], 7, 2)))
    res = privacy(lab)
    assert res.rc in (0, 1), "7 words in %s: %s" % (rel, res.brief())
    assert not finds(res.ans, "leaked_run"), "a run one word short of leak_words was flagged in %s\n%s" % (rel, res.brief())
    plant_in_place(lab, place, " ".join(run_of(lab.t["ann"], 8, 2)))
    ans = ok_json(privacy(lab), 1)
    assert finds(ans, "leaked_run", rel, "S-02"), "%s: %s" % (rel, json.dumps(ans)[:600])


# ================================================================================================
# C-DDS-21  child processes: only `<python> -I <PS>/ledger.py|gate_phase.py|dashboard.py`, cwd R
# ================================================================================================

OS_START = re.compile(r"^(system|popen|exec\w*|spawn\w*|posix_spawn\w*|fork|forkpty|startfile)$")
SUB_CALLS = {"Popen", "run", "call", "check_call", "check_output"}
SUB_SHELL = {"getoutput", "getstatusoutput"}
OTHER_START = {"asyncio.create_subprocess_exec", "asyncio.create_subprocess_shell", "multiprocessing.Process",
               "multiprocessing.Pool", "concurrent.futures.ProcessPoolExecutor"}
DYN_NAMES = {"eval", "exec", "__import__"}
PY_NAME = re.compile(r"^python(\d+(\.\d+)*)?(\.exe)?$", re.I)
CODES_21A = ("shell-kw", "string-arg", "shell-call", "argv-shape")
CODES_21B = ("os-start", "pty", "other-start", "dynamic", "star-import")


class Scan:
    def __init__(self):
        self.viol = []     # (code, line, what)
        self.calls = 0     # `subprocess` call sites seen

    def add(self, code, node, what):
        self.viol.append((code, getattr(node, "lineno", 0), what))

    def codes(self):
        return sorted({v[0] for v in self.viol})


def _dotted(node, alias):
    parts = []
    while isinstance(node, ast.Attribute):
        parts.append(node.attr)
        node = node.value
    if not isinstance(node, ast.Name):
        return None
    return ".".join([alias.get(node.id, node.id)] + parts[::-1])


def _aliases(tree):
    alias = {}
    for n in ast.walk(tree):
        if isinstance(n, ast.Import):
            for a in n.names:
                if a.asname:
                    alias[a.asname] = a.name
                else:
                    top = a.name.split(".")[0]
                    alias[top] = top
        elif isinstance(n, ast.ImportFrom) and n.module and not n.level:
            for a in n.names:
                if a.name != "*":
                    alias[a.asname or a.name] = n.module + "." + a.name
    for _ in range(3):
        for n in ast.walk(tree):
            if (isinstance(n, ast.Assign) and len(n.targets) == 1 and isinstance(n.targets[0], ast.Name)
                    and isinstance(n.value, (ast.Name, ast.Attribute))):
                d = _dotted(n.value, alias)
                if d:
                    alias[n.targets[0].id] = d
    return alias


def _stringy(node, names):
    if isinstance(node, ast.Constant):
        return isinstance(node.value, (str, bytes))
    if isinstance(node, ast.JoinedStr):
        return True
    if isinstance(node, ast.Name):
        return node.id in names
    if isinstance(node, ast.BinOp) and isinstance(node.op, (ast.Mod, ast.Add)):
        return _stringy(node.left, names) or _stringy(node.right, names)
    if isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute) and node.func.attr in ("format", "join"):
        return _stringy(node.func.value, names)
    return False


def _check_sub(out, call, str_names):
    for kw in call.keywords:
        if kw.arg == "shell":
            if not (isinstance(kw.value, ast.Constant) and kw.value.value is False):
                out.add("shell-kw", call, "shell= is not the literal False")
        elif kw.arg is None:
            v, keys = kw.value, []
            if isinstance(v, ast.Dict):
                keys = [k.value for k in v.keys if isinstance(k, ast.Constant)]
            elif isinstance(v, ast.Call) and isinstance(v.func, ast.Name) and v.func.id == "dict":
                keys = [k.arg for k in v.keywords]
            if "shell" in keys:
                out.add("shell-kw", call, "shell passed through **")
    first = call.args[0] if call.args and not isinstance(call.args[0], ast.Starred) else None
    if first is None:
        for kw in call.keywords:
            if kw.arg == "args":
                first = kw.value
    if first is None:
        return
    if _stringy(first, str_names):
        out.add("string-arg", call, "first argument is a string")
    elif isinstance(first, (ast.List, ast.Tuple)):
        e = first.elts
        if any(isinstance(x, ast.Starred) for x in e[:2]):
            return
        if len(e) < 3 or not (isinstance(e[1], ast.Constant) and e[1].value == "-I"):
            out.add("argv-shape", call, "argv list does not begin <python>, -I, <script>")


def scan_text(text):
    """AST scan of one module. Every reference is resolved through the module's own import aliases and
    simple `name = dotted.name` assignments, so `import subprocess as sp` and `run = subprocess.run` read
    the same as the plain spelling. Returns a Scan (violations, number of `subprocess` call sites)."""
    tree = ast.parse(text)
    alias = _aliases(tree)
    out = Scan()
    params = set()
    for n in ast.walk(tree):
        if isinstance(n, ast.arguments):
            for a in n.posonlyargs + n.args + n.kwonlyargs + [x for x in (n.vararg, n.kwarg) if x]:
                params.add(a.arg)
    assigned = {}
    for n in ast.walk(tree):
        if isinstance(n, ast.Assign):
            for t in n.targets:
                if isinstance(t, ast.Name):
                    assigned.setdefault(t.id, []).append(n.value)
    str_names = {k for k, vs in assigned.items() if k not in params and all(_stringy(v, set()) for v in vs)}
    for n in ast.walk(tree):
        if isinstance(n, ast.Import):
            for a in n.names:
                if a.name.split(".")[0] == "pty":
                    out.add("pty", n, "import " + a.name)
        elif isinstance(n, ast.ImportFrom):
            mod = "" if n.level else (n.module or "")
            top = mod.split(".")[0]
            if top == "pty":
                out.add("pty", n, "from pty import ...")
            for a in n.names:
                if a.name == "*" and top in ("os", "posix", "subprocess", "pty", "asyncio", "multiprocessing"):
                    out.add("star-import", n, "from %s import *" % mod)
                elif top in ("os", "posix") and OS_START.match(a.name):
                    out.add("os-start", n, "from %s import %s" % (mod, a.name))
        if isinstance(n, ast.Name) and not isinstance(n.ctx, ast.Load):
            continue
        if isinstance(n, (ast.Name, ast.Attribute)):
            d = _dotted(n, alias)
            if d:
                if d.startswith("posix."):
                    d = "os." + d[len("posix."):]
                head, _, rest = d.partition(".")
                if head == "os" and rest and OS_START.match(rest.split(".")[0]):
                    out.add("os-start", n, d)
                elif head == "pty":
                    out.add("pty", n, d)
                elif d in OTHER_START:
                    out.add("other-start", n, d)
        if isinstance(n, ast.Call):
            fd = _dotted(n.func, alias) if isinstance(n.func, (ast.Name, ast.Attribute)) else None
            if fd and fd.startswith("subprocess."):
                fn = fd.split(".", 1)[1]
                if fn in SUB_CALLS:
                    out.calls += 1
                    _check_sub(out, n, str_names)
                elif fn in SUB_SHELL:
                    out.add("shell-call", n, fd)
            if isinstance(n.func, ast.Name) and n.func.id in DYN_NAMES and n.func.id not in alias:
                out.add("dynamic", n, n.func.id + "()")
            if fd in ("importlib.import_module", "importlib.__import__"):
                out.add("dynamic", n, fd)
            if isinstance(n.func, ast.Name) and n.func.id == "getattr" and n.args:
                tgt = _dotted(n.args[0], alias) if isinstance(n.args[0], (ast.Name, ast.Attribute)) else None
                if tgt and tgt.split(".")[0] in ("os", "posix", "subprocess", "pty"):
                    nm = n.args[1] if len(n.args) > 1 else None
                    if not (isinstance(nm, ast.Constant) and isinstance(nm.value, str)):
                        out.add("dynamic", n, "getattr(%s, <computed name>)" % tgt)
                    elif OS_START.match(nm.value) or nm.value in SUB_CALLS or nm.value in SUB_SHELL:
                        out.add("dynamic", n, "getattr(%s, %r)" % (tgt, nm.value))
    return out


# the scanner's own proof that it can say no (R6): one snippet per bad shape, and shapes that must stay clean
SCAN_BAD = [
    ("shell-kw", 'import subprocess\nsubprocess.run(["x"], shell=True)\n'),
    ("shell-kw", 'import subprocess\nsubprocess.Popen(["x"], shell=flag)\n'),
    ("shell-kw", 'import subprocess\nsubprocess.run(["x"], **{"shell": True})\n'),
    ("shell-kw", 'import subprocess\nsubprocess.run(["x"], **dict(shell=True))\n'),
    ("string-arg", 'import subprocess\nsubprocess.run("ls")\n'),
    ("string-arg", 'import subprocess\nx = 1\nsubprocess.run(f"ls {x}")\n'),
    ("string-arg", 'import subprocess\nsubprocess.run(args="ls")\n'),
    ("string-arg", 'import subprocess\nsubprocess.check_output("ls %s" % 1)\n'),
    ("string-arg", 'import subprocess\nsubprocess.call("ls " + "x")\n'),
    ("string-arg", 'import subprocess\nsubprocess.run(" ".join(["a"]))\n'),
    ("string-arg", 'import subprocess\ncmd = "ls -l"\nsubprocess.run(cmd)\n'),
    ("string-arg", 'import subprocess as sp\nsp.run("ls")\n'),
    ("string-arg", 'from subprocess import run as r\nr("ls")\n'),
    ("string-arg", 'import subprocess\nrun = subprocess.run\nrun("ls")\n'),
    ("argv-shape", 'import subprocess\nsubprocess.run(["ls"])\n'),
    ("argv-shape", 'import subprocess, sys\nsubprocess.run([sys.executable, "x.py", "y"])\n'),
    ("shell-call", 'import subprocess\nsubprocess.getoutput("ls")\n'),
    ("os-start", 'import os\nos.system("ls")\n'),
    ("os-start", 'import os as o\no.popen("ls")\n'),
    ("os-start", 'from os import execvp\nexecvp("ls", ["ls"])\n'),
    ("os-start", 'import os\nos.spawnl(os.P_WAIT, "/bin/ls", "ls")\n'),
    ("os-start", 'import os\nos.posix_spawn("/bin/ls", ["ls"], {})\n'),
    ("os-start", 'import os\nos.fork()\n'),
    ("os-start", 'import posix\nposix.system("ls")\n'),
    ("pty", 'import pty\n'),
    ("pty", 'from pty import spawn\n'),
    ("dynamic", 'import os\ngetattr(os, "system")("ls")\n'),
    ("dynamic", 'import os\nn = "sys" + "tem"\ngetattr(os, n)("ls")\n'),
    ("dynamic", 'exec("import os")\n'),
    ("dynamic", '__import__("os").system("ls")\n'),
    ("dynamic", 'import importlib\nimportlib.import_module("os")\n'),
    ("star-import", 'from os import *\n'),
    ("other-start", 'import multiprocessing\nmultiprocessing.Process(target=print).start()\n'),
    ("other-start", 'import asyncio\nasyncio.create_subprocess_exec("ls")\n'),
]
SCAN_GOOD = [
    'import subprocess, sys\nsubprocess.run([sys.executable, "-I", "x.py", "--repo", "r"], cwd="r", capture_output=True, shell=False)\n',
    'import subprocess, sys\nargv = [sys.executable, "-I", "x.py"]\nsubprocess.run(argv, cwd="r")\n',
    'import subprocess, sys\ndef go(argv, **kw):\n    return subprocess.run(argv, **kw)\ngo([sys.executable, "-I", "x.py"], cwd="r")\n',
    'import subprocess, sys\nsubprocess.Popen((sys.executable, "-I", "x.py"), cwd="r")\n',
    'import os, re\np = os.path.join("a", "b")\nos.makedirs(p, exist_ok=True)\nos.replace(p, p)\nos.getcwd()\nre.compile("x")\nos.environ.get("A")\nos.fspath(p)\n',
    'def f(system):\n    return system + 1\nf(1)\n',
    'def run(a):\n    return a\nrun("ls")\n',
    'import ast\nast.literal_eval("1")\n',
]


def selftest_scanner():
    """The scan flags every bad shape with its own code and flags none of the good ones."""
    for code, snippet in SCAN_BAD:
        got = scan_text(snippet)
        assert code in got.codes(), "scanner missed a %s shape: %r (reported %s)" % (code, snippet, got.codes())
    for snippet in SCAN_GOOD:
        got = scan_text(snippet)
        assert not got.viol, "scanner flagged a clean snippet %r: %s" % (snippet, got.viol)
    assert scan_text('import subprocess, sys\nsubprocess.run([sys.executable, "-I", "x.py"])\n').calls == 1
    assert scan_text('import os\nos.getcwd()\n').calls == 0


def read_script(name):
    p = HERE / name
    assert p.is_file(), "script missing: %s (the design-docs skill does not exist yet)" % name
    return p.read_text(encoding="utf-8")


def scan_real():
    """Scan the five scripts, after the scanner has proven it can say no."""
    selftest_scanner()
    out = {}
    for name in SCRIPTS.values():
        try:
            out[name] = scan_text(read_script(name))
        except SyntaxError as e:
            raise AssertionError("%s does not parse: %s" % (name, e))
    return out


def report(scans, codes):
    return ["%s line %s: %s (%s)" % (n, v[1], v[2], v[0]) for n, s in scans.items() for v in s.viol if v[0] in codes]


def test_21a_subprocess_calls_take_an_argv_list_and_no_shell():
    """@claim C-DDS-21 row 21a: no call of the five scripts passes shell=True (or any shell value but the literal
    False), none takes a string or f-string first argument, every list literal starts <python>, -I, <script>,
    and at least one `subprocess` call site exists (the ledger calls), so the scan cannot pass on nothing."""
    scans = scan_real()
    bad = report(scans, CODES_21A)
    assert not bad, "string or shell commands:\n  " + "\n  ".join(bad)
    total = sum(s.calls for s in scans.values())
    assert total >= 1, "the five scripts hold no subprocess call site, yet R-DDS-13 needs the ledger and gate calls"


def test_21b_no_other_process_start_function():
    """@claim C-DDS-21 row 21b: no os.system, os.popen, os.exec*, os.spawn*, os.posix_spawn*, os.fork, no pty,
    no other process-start function, no computed access to them, in any of the five scripts."""
    scans = scan_real()
    bad = report(scans, CODES_21B)
    assert not bad, "other process starts:\n  " + "\n  ".join(bad)


PIPE_NAMES = ("ledger.py", "gate_phase.py", "dashboard.py")


def audit_faults(events, repo):
    """Faults in the wrapper's event log. A Popen record must be <python> -I <PS>/<one of the three> with the
    child's working folder equal to the repo (the event's cwd, else the parent's folder). An os.posix_spawn
    record passes only right behind the Popen record with the same argv (the standard library's own fast
    path). Every other process-start event is a fault. Returns (faults, targets, popen_count)."""
    repo = os.path.realpath(repo)
    allowed = {os.path.join(repo, "pipe", n): n for n in PIPE_NAMES}
    faults, targets, nproc = [], set(), 0
    prev = None
    for ev in events:
        kind, argv = ev.get("event"), ev.get("argv") or []
        if kind == "subprocess.Popen":
            nproc += 1
            eff = ev.get("cwd") if ev.get("cwd") is not None else ev.get("pwd")
            why = []
            if len(argv) < 3:
                why.append("argv holds %d items, want python, -I, script" % len(argv))
            else:
                exe = os.path.realpath(argv[0])
                if exe != os.path.realpath(sys.executable) and not PY_NAME.match(os.path.basename(argv[0])):
                    why.append("argv[0] %r is no Python executable" % os.path.basename(argv[0]))
                if argv[1] != "-I":
                    why.append("argv[1] is %r, want -I" % argv[1])
                tgt = argv[2] if os.path.isabs(argv[2]) else os.path.join(eff or "", argv[2])
                tgt = os.path.realpath(tgt)
                if tgt in allowed:
                    targets.add(allowed[tgt])
                else:
                    why.append("argv[2] %r names none of the three pipeline scripts in the configured folder"
                               % os.path.basename(argv[2]))
            if not eff or os.path.realpath(eff) != repo:
                why.append("child cwd is %r, want the repo" % (os.path.basename(eff or "") or eff))
            if why:
                faults.append("Popen %s: %s" % ([os.path.basename(a) for a in argv[:4]], "; ".join(why)))
        elif kind == "os.posix_spawn":
            if not (prev and prev.get("event") == "subprocess.Popen" and prev.get("argv") == argv):
                faults.append("os.posix_spawn outside subprocess: %s" % [os.path.basename(a) for a in argv[:3]])
        elif kind in ("os.fork", "os.forkpty"):
            if not (prev and prev.get("event") == "subprocess.Popen"):
                faults.append("%s outside subprocess" % kind)
        else:
            faults.append("%s: %s" % (kind, [os.path.basename(a) for a in argv[:3]]))
        prev = ev
    return faults, targets, nproc


def selftest_events():
    """The event checker flags every wrong spawn and passes the right one (its own twin)."""
    import tempfile
    repo = str(Path(tempfile.gettempdir()) / "dds-fake-repo")
    work = str(Path(tempfile.gettempdir()) / "dds-fake-work")
    py = sys.executable
    led = os.path.join(repo, "pipe", "ledger.py")

    def popen(argv, cwd=repo, pwd=work):
        return {"event": "subprocess.Popen", "argv": argv, "cwd": cwd, "pwd": pwd}
    good = popen([py, "-I", led, "--repo", repo])
    assert audit_faults([good], repo) == ([], {"ledger.py"}, 1)
    assert not audit_faults([popen([py, "-I", "pipe/ledger.py"])], repo)[0], "relative script against the repo cwd is fine"
    assert not audit_faults([popen([py, "-I", led], cwd=None, pwd=repo)], repo)[0], "cwd None inherits the repo"
    spawn = {"event": "os.posix_spawn", "argv": [py, "-I", led, "--repo", repo], "pwd": repo}
    assert not audit_faults([popen([py, "-I", led, "--repo", repo], cwd=None, pwd=repo), spawn], repo)[0]
    bad = {
        "no -I": [popen([py, led])],
        "shell": [popen(["/bin/sh", "-c", "echo hi"])],
        "other script": [popen([py, "-I", os.path.join(repo, "pipe", "other.py")])],
        "other folder": [popen([py, "-I", os.path.join(repo, "elsewhere", "ledger.py")])],
        "cwd W": [popen([py, "-I", led], cwd=work)],
        "cwd None, parent in W": [popen([py, "-I", led], cwd=None, pwd=work)],
        "os.system": [{"event": "os.system", "argv": ["ls"], "pwd": repo}],
        "stray spawn": [spawn],
        "stray fork": [{"event": "os.fork", "argv": [], "pwd": repo}],
        "pty": [{"event": "pty.spawn", "argv": ["ls"], "pwd": repo}],
    }
    for why, evs in bad.items():
        assert audit_faults(evs, repo)[0], "event checker passed a bad spawn: %s" % why


@pytest.mark.parametrize("variant", ["L", "D"])
def test_21c_every_child_start_is_a_pipeline_script_run_with_dash_i_from_the_repo(tmp_path, variant):
    """@claim C-DDS-21 row 21c: in variant L (and D) every subprocess.Popen event of the whole G0 to G7 run is
    <python> -I <PS>/ledger.py, gate_phase.py or dashboard.py with cwd R; no other process-start event occurs.
    L must reach ledger.py and gate_phase.py, D must also reach dashboard.py (D stays red until it exists)."""
    selftest_events()
    lab = built(tmp_path, "g7", variant=variant, audit=True)
    faults, targets, nproc = audit_faults(lab.events(), lab.R)
    assert nproc >= 1, "the audited run started no child at all: ledger = true needs ledger.py calls"
    assert not faults, "child starts:\n  " + "\n  ".join(faults)
    need = {"ledger.py", "gate_phase.py"} | ({"dashboard.py"} if variant == "D" else set())
    assert need <= targets, "children reached %s, want at least %s" % (sorted(targets), sorted(need))


MUT_SHELL = 'import subprocess\nsubprocess.run("ls", shell=True)\n'
MUT_OS = 'import os\nos.system("ls")\n'
MUT_OK = 'import subprocess, sys\nsubprocess.run([sys.executable, "-I", "x.py"], cwd=".")\n'


def test_21d_scanner_flags_planted_mutants_of_every_script():
    """@claim C-DDS-21 row 21d: a copy of each of the five scripts with `subprocess.run("ls", shell=True)` appended
    and a copy with `os.system("ls")` appended each read dirty, with a violation on a line past the original.
    Twin: a copy with a list-form call appended adds none. Before the copies, the scanner and the event checker
    run on small modules the test writes (every bad shape flagged with its code, every clean shape clean, every
    wrong spawn flagged): both oracles must be able to say no (R6)."""
    selftest_scanner()
    selftest_events()
    for name in SCRIPTS.values():
        text = read_script(name).rstrip("\n") + "\n"
        n = text.count("\n")
        for codes, planted in ((("shell-kw", "string-arg"), MUT_SHELL), (("os-start",), MUT_OS)):
            got = scan_text(text + planted)
            new = [v for v in got.viol if v[1] > n and v[0] in codes]
            assert new, "%s: planted %r not flagged (new violations: %s)" % (name, planted.splitlines()[-1], got.viol[-3:])
        twin = scan_text(text + MUT_OK)
        assert not [v for v in twin.viol if v[1] > n], "%s: a list-form call was flagged: %s" % (name, twin.viol[-3:])


# ================================================================================================
# C-DDS-22  no word of source, register, answer, reason or question text on stdout or stderr
# ================================================================================================

def leaked_words(lab, results=None):
    """Every captured stdout or stderr that holds a nonce word this lab drew (case folded)."""
    res = lab.res if results is None else results
    used = sorted(set(lab.nonce.used))
    hits = []
    for r in res:
        for stream, txt in (("stdout", r.out), ("stderr", r.err)):
            low = txt.casefold()
            found = [w for w in used if w in low]
            if not found:
                continue
            tail = [os.path.basename(a) if os.path.isabs(a) else a for a in r.argv[3:]]
            label = " ".join(a for a in tail if not any(w in a.casefold() for w in found))[:90]
            hits += ["%s of `%s` holds the drawn word %s" % (stream, label, w) for w in found]
    return hits


def selftest_leak_finder(base):
    """The finder says yes on a planted word (either stream, any case) and no on a clean output (R6)."""
    ctl = Lab(Path(base) / "ctl")
    w = ctl.nonce.word()
    argv = [sys.executable, "-I", "-S", "x.py"]
    assert not leaked_words(ctl, [Res(argv, 0, '{"ok": true, "exit": 0}\n', "")]), "finder flags a clean output"
    assert leaked_words(ctl, [Res(argv, 0, '{"detail": "%s"}\n' % w.upper(), "")]), "finder misses a word on stdout"
    assert leaked_words(ctl, [Res(argv, 2, "", "bad %s here\n" % w)]), "finder misses a word on stderr"


@pytest.mark.parametrize("variant", ["G", "L", "D"])
def test_22a_no_drawn_word_on_stdout_or_stderr_from_g0_to_g7(tmp_path, variant):
    """@claim C-DDS-22 row 22a: across G0 to G7 in G, L and D, no stdout or stderr of any call holds a word the
    test drew for that run (source, register, concern, intent, decision, question and answer text).
    D stays red until the real dashboard.py and the starter page exist."""
    selftest_leak_finder(tmp_path)
    lab = built(tmp_path / "run", "g7", variant=variant)
    assert len(lab.res) >= 30, "G0 to G7 recorded only %d script calls" % len(lab.res)
    assert len(set(lab.nonce.used)) >= 300, "the run drew only %d words" % len(set(lab.nonce.used))
    hits = leaked_words(lab)
    assert not hits, "private words in output (%d):\n  %s" % (len(hits), "\n  ".join(hits[:8]))


def reg0(base):
    """G0, G1 and `CO open`: the state the refused register calls start from."""
    lab = Lab(base)
    g0(lab)
    g1(lab)
    ok_run(lab.run("CO", "open"))
    return lab


def with_own(lab):
    ok_run(lab.run("CO", "value", "add", "--handle", "own", "--text", lab.nonce.phrase(8),
                   "--cite", "S-01#L1-2", "--status", "confirmed"))


def with_ann_value(lab):
    ok_run(lab.run("CO", "value", "add", "--handle", "ann", "--text", lab.nonce.phrase(8), "--cite", "S-02#L1-2"))


def with_ann_concern(lab):
    ok_run(lab.run("CO", "concern", "add", "--handle", "ann", "--value", "VAL-ann-01", "--cite", "S-02#L3-4",
                   "--text", "What if " + lab.nonce.phrase(6)))


def test_22b_value_add_for_an_unknown_handle_prints_no_drawn_word(tmp_path):
    """@claim C-DDS-22 row 22b: `CO value add --handle zed --text <nonce> --cite S-02#L1-2` (zed absent from the
    config) gives the refusal triple and prints none of the words it was given. Twin: handle ann exits 0."""
    selftest_leak_finder(tmp_path)
    lab = reg0(tmp_path / "run")
    with_own(lab)
    text = lab.nonce.phrase(8)
    before = lab.snap()
    res = lab.run("CO", "value", "add", "--handle", "zed", "--text", text, "--cite", "S-02#L1-2")
    refusal_triple(lab, res, before)
    hits = leaked_words(lab, [res])
    assert not hits, "refused call printed private words:\n  " + "\n  ".join(hits)
    twin = ok_run(lab.run("CO", "value", "add", "--handle", "ann", "--text", text, "--cite", "S-02#L1-2"))
    assert not leaked_words(lab, [twin]), "the twin printed private words"


def test_22b_concern_text_not_starting_what_if_prints_no_drawn_word(tmp_path):
    """@claim C-DDS-22 row 22b: `CO concern add --handle ann --value VAL-ann-01 --cite S-02#L3-4 --text
    "Will <nonce> break?"` gives the refusal triple and prints none of its words. Twin: `What if <nonce> break?`
    exits 0."""
    selftest_leak_finder(tmp_path)
    lab = reg0(tmp_path / "run")
    with_own(lab)
    with_ann_value(lab)
    mid = lab.nonce.phrase(3)
    before = lab.snap()
    res = lab.run("CO", "concern", "add", "--handle", "ann", "--value", "VAL-ann-01", "--cite", "S-02#L3-4",
                  "--text", "Will %s break?" % mid)
    refusal_triple(lab, res, before)
    hits = leaked_words(lab, [res])
    assert not hits, "refused call printed private words:\n  " + "\n  ".join(hits)
    twin = ok_run(lab.run("CO", "concern", "add", "--handle", "ann", "--value", "VAL-ann-01", "--cite", "S-02#L3-4",
                          "--text", "What if %s break?" % mid))
    assert not leaked_words(lab, [twin]), "the twin printed private words"


def test_22b_decision_add_without_a_concern_prints_no_drawn_word(tmp_path):
    """@claim C-DDS-22 row 22b: `CO decision add --area X --title t --intent "every <nonce>"` with no concern gives
    the refusal triple and prints none of its words. Twin: the same call with --concern CON-ann-01 exits 0."""
    selftest_leak_finder(tmp_path)
    lab = reg0(tmp_path / "run")
    with_own(lab)
    with_ann_value(lab)
    with_ann_concern(lab)
    intent = "every " + lab.nonce.phrase(4)
    before = lab.snap()
    res = lab.run("CO", "decision", "add", "--area", "X", "--title", "t", "--intent", intent)
    refusal_triple(lab, res, before)
    hits = leaked_words(lab, [res])
    assert not hits, "refused call printed private words:\n  " + "\n  ".join(hits)
    twin = ok_run(lab.run("CO", "decision", "add", "--area", "X", "--title", "t", "--intent", intent,
                          "--concern", "CON-ann-01"))
    assert not leaked_words(lab, [twin]), "the twin printed private words"


def test_22c_usage_error_prints_no_drawn_word(tmp_path):
    """@claim C-DDS-22 row 22c: `CO value add --handle ann --text <nonce> --cite S-02#L1-2 --bogus x` gives the
    usage triple and its stderr (and stdout) hold none of the words. Twin: without `--bogus x` it exits 0."""
    selftest_leak_finder(tmp_path)
    lab = reg0(tmp_path / "run")
    with_own(lab)
    text = lab.nonce.phrase(8)
    before = lab.snap()
    res = lab.run("CO", "value", "add", "--handle", "ann", "--text", text, "--cite", "S-02#L1-2", "--bogus", "x")
    usage_triple(lab, res, before)
    hits = leaked_words(lab, [res])
    assert not hits, "usage error printed private words:\n  " + "\n  ".join(hits)
    twin = lab.run("CO", "value", "add", "--handle", "ann", "--text", text, "--cite", "S-02#L1-2")
    usage_twin(twin)
    ok_run(twin)
    assert not leaked_words(lab, [twin]), "the twin printed private words"


def _state_for_22d(base, key):
    """The lightest state in which each script has a call that exits other than 2 (the twin)."""
    if key == "SP":
        lab = Lab(base)
        g0(lab)
        return lab
    return built(base, {"DC": "g1", "RO": "g3", "RV": "g4"}[key])


@pytest.mark.parametrize("key,args", [
    ("DC", ("--only", "sources")),
    ("RO", ("start", "--drafter-model", "m1", "--cause", "S-04#L1-2")),
    ("RV", ("release",)),
    ("SP", ("next-id",))], ids=["DC", "RO", "RV", "SP"])
def test_22d_usage_error_on_every_script_prints_no_drawn_word(tmp_path, key, args):
    """@claim C-DDS-22 row 22d: on each of DC, RO, RV and SP, an unknown flag whose value is a nonce word gives
    the usage triple, and no stdout or stderr holds the nonce. Twin: the same call without the bogus flag
    exits other than 2 and prints none of the drawn words."""
    selftest_leak_finder(tmp_path)
    lab = _state_for_22d(tmp_path / "run", key)
    word = lab.nonce.word()
    before = lab.snap()
    res = lab.run(key, *args, "--bogus", word)
    usage_triple(lab, res, before)
    hits = leaked_words(lab, [res])
    assert not hits, "usage error on %s printed private words:\n  %s" % (key, "\n  ".join(hits))
    twin = lab.run(key, *args)
    usage_twin(twin)
    ok_run(twin)
    assert not leaked_words(lab, [twin]), "the twin printed private words"


# ================================================================================================
# C-DDS-23  `.truth/.gitignore`: six lines, only the missing ones added, never clobbered
# ================================================================================================

def ign_lines(lab):
    return lab.read(P_IGNORE).splitlines()


def ignored(lab, rel):
    """Exit code of git's own `check-ignore -q`: 0 ignored, 1 not ignored, anything else a git error."""
    return lab.git("check-ignore", "-q", rel).returncode


def first_pin(lab, sid="S-01"):
    """The first `SP add` of G1 (a session source), the call that must make the gitignore."""
    return pin(lab, sid, "session", "session:own-01", "m1", lab.nonce.lines(), ext="md")


def test_23a_first_source_pin_creates_the_gitignore_with_the_six_lines(tmp_path):
    """@claim C-DDS-23 row 23a: the first `SP add` of G1 creates `.truth/.gitignore` whose lines are exactly
    ledger.db, sources/, design-cos/, design-rounds/, design-review/ and design-checks/, each once."""
    lab = Lab(tmp_path)
    g0(lab)
    assert not lab.has(P_IGNORE), "G0 itself must not make .truth/.gitignore"
    ok_run(lab.run("SP", "next-id"))
    assert not lab.has(P_IGNORE), "`SP next-id` made .truth/.gitignore"
    lab.write(".truth/sources/S-01.md", lab.nonce.lines())
    assert not lab.has(P_IGNORE)
    ok_run(lab.run("SP", "add", "--id", "S-01", "--kind", "session", "--locator", "session:own-01",
                   "--file", ".truth/sources/S-01.md", "--model", "m1"))
    assert lab.has(P_IGNORE), "the first `SP add` did not make .truth/.gitignore"
    got = ign_lines(lab)
    assert sorted(got) == sorted(IGN), "lines are %r, want exactly %r" % (got, IGN)


@pytest.mark.parametrize("tail", ["\n", ""], ids=["newline-ended", "no-final-newline"])
def test_23b_existing_lines_stay_first_and_only_the_missing_ones_follow(tmp_path, tail):
    """@claim C-DDS-23 row 23b: a pre-existing `.truth/.gitignore` with the lines `custom/` and `ledger.db`: after
    the first `SP add` its first two lines are unchanged, `ledger.db` appears once and each of the other five
    appears once (also when the old file ended without a newline)."""
    lab = Lab(tmp_path)
    g0(lab)
    lab.write(P_IGNORE, "custom/\nledger.db" + tail)
    ok_run(first_pin(lab))
    got = ign_lines(lab)
    assert got[:2] == ["custom/", "ledger.db"], "the two old lines changed or moved: %r" % got[:3]
    assert got.count("custom/") == 1 and got.count("ledger.db") == 1, "an old line repeats: %r" % got
    want = [x for x in IGN if x != "ledger.db"]
    assert sorted(got[2:]) == sorted(want), "after the old lines want %r once each, got %r" % (want, got[2:])


def test_23c_later_writing_calls_leave_a_complete_file_byte_equal(tmp_path):
    """@claim C-DDS-23 row 23c: once the file holds the six lines, every later writing call (three more `SP add`,
    `CO open`, `DC --only sources`) leaves its bytes equal."""
    lab = Lab(tmp_path)
    g0(lab)
    ok_run(first_pin(lab))
    first = lab.readb(P_IGNORE)
    assert sorted(first.decode("utf-8").splitlines()) == sorted(IGN), "the first call did not make the six lines"
    t = lab.t
    steps = [
        ("SP add S-02", lambda: pin(lab, "S-02", "transcript", "notes:ann.txt", "m1", t["ann"])),
        ("SP add S-03", lambda: pin(lab, "S-03", "transcript", "notes:bob.txt", "m1", t["bob"])),
        ("SP add S-04", lambda: pin(lab, "S-04", "system", "pub:a.txt", "m2", t["pub"], tool="reader-a")),
        # R-DDS-02, row 04a: `CO open` with no check result file exits 2, so the G1 check runs first (row 04c)
        ("DC --only sources (before CO open)", lambda: lab.run("DC", "--only", "sources")),
        ("CO open", lambda: lab.run("CO", "open")),
        ("DC --only sources", lambda: lab.run("DC", "--only", "sources")),
    ]
    for label, step in steps:
        ok_run(step())
        assert lab.readb(P_IGNORE) == first, "`%s` rewrote a complete .truth/.gitignore" % label


@pytest.mark.parametrize("tail", ["\n", ""], ids=["newline-ended", "no-final-newline"])
def test_23c_a_complete_file_in_any_order_is_not_rewritten(tmp_path, tail):
    """@claim C-DDS-23 row 23c: a file that already holds all six lines, in another order and with a comment and
    a blank line, stays byte-equal after the first `SP add` (no sorting, no normalising, no added newline)."""
    lab = Lab(tmp_path)
    g0(lab)
    seed = ("# mine\n\ndesign-checks/\nsources/\nledger.db\ndesign-review/\ndesign-rounds/\ndesign-cos/" + tail)
    lab.write(P_IGNORE, seed)
    ok_run(first_pin(lab))
    assert lab.readb(P_IGNORE) == seed.encode("utf-8"), "a complete .truth/.gitignore was rewritten:\n%r" % lab.read(P_IGNORE)


@pytest.mark.parametrize("variant", ["G", "L"])
def test_23c_every_line_stays_single_through_the_whole_run(tmp_path, variant):
    """@claim C-DDS-23 row 23c: after the whole G0 to G7 run (in L the real ledger also writes its own
    `ledger.db` line) the file holds each of the six lines exactly once and nothing else."""
    lab = built(tmp_path, "g7", variant=variant)
    got = ign_lines(lab)
    assert sorted(got) == sorted(IGN), "lines are %r, want exactly %r once each" % (got, IGN)


PRIVATE_AFTER_G7 = [".truth/design-cos/acme-people.md", ".truth/sources/S-01.md", ".truth/design-rounds/r01-answers.md",
                    ".truth/design-review/acme-p01-ann.md", ".truth/design-checks/acme.json"]
COMMITTED_AFTER_G7 = ["docs/design/acme-design.md", "docs/design/rounds/acme-r01.json", "docs/decisions/acme-decisions.md",
                      "docs/decisions/acme-cos-index.jsonl", "docs/design/sources/index.jsonl",
                      "docs/design/acme-design-handoff.json", ".truth/design-docs.toml"]


def test_23d_git_ignores_the_private_paths_after_g7(tmp_path):
    """@claim C-DDS-23 row 23d: after G7, `git check-ignore -q` succeeds (exit 0) for the people file, the first
    captured source, the round answers file, a stakeholder file and the result file, and for `.truth/ledger.db`.
    Controls: the committed files and the config stay unignored (exit 1)."""
    lab = built(tmp_path, "g7")
    missing = [p for p in PRIVATE_AFTER_G7 + COMMITTED_AFTER_G7 if not lab.has(p)]
    assert not missing, "G7 left no file at %s" % missing
    bad = ["%s -> %s" % (p, ignored(lab, p)) for p in PRIVATE_AFTER_G7 + [".truth/ledger.db"] if ignored(lab, p) != 0]
    assert not bad, "git does not ignore (path -> check-ignore exit): %s" % bad
    over = ["%s -> %s" % (p, ignored(lab, p)) for p in COMMITTED_AFTER_G7 if ignored(lab, p) != 1]
    assert not over, "git ignores a committed file (path -> check-ignore exit): %s" % over


def test_23e_committed_register_is_not_ignored_and_the_default_is(tmp_path):
    """@claim C-DDS-23 row 23e: with `commit_register = true` the people file sits at docs/decisions/acme-people.md
    and `git check-ignore -q` fails there (exit 1); the six lines still stand. Twin: the default config keeps
    the people file under `.truth/design-cos/` and git ignores it (exit 0)."""
    on = built(tmp_path / "on", "g2", commit_register=True)
    assert on.has(P_PEOPLE_C), "with commit_register = true the people file must sit at %s" % P_PEOPLE_C
    assert not on.has(P_PEOPLE), "the people file also sits at %s" % P_PEOPLE
    code = ignored(on, P_PEOPLE_C)
    assert code == 1, "git check-ignore -q %s exits %s, want 1 (not ignored)" % (P_PEOPLE_C, code)
    assert sorted(ign_lines(on)) == sorted(IGN), "the six lines changed: %r" % ign_lines(on)
    off = built(tmp_path / "off", "g2")
    assert off.has(P_PEOPLE) and not off.has(P_PEOPLE_C), "the default people file belongs at %s" % P_PEOPLE
    assert ignored(off, P_PEOPLE) == 0, "git does not ignore %s by default" % P_PEOPLE


def test_23f_next_id_makes_no_gitignore(tmp_path):
    """@claim C-DDS-23 row 23f: `SP next-id` on G0 prints S-01, writes nothing and creates no `.truth/.gitignore`."""
    lab = Lab(tmp_path)
    g0(lab)
    before = lab.snap()
    res = ok_run(lab.run("SP", "next-id"))
    assert deep_get(res.ans, "id") == "S-01", "next-id printed %r\n%s" % (deep_get(res.ans, "id"), res.brief())
    assert not lab.has(P_IGNORE), "`SP next-id` made .truth/.gitignore"
    changed = diff_paths(before, lab.snap())
    assert not changed, "`SP next-id` wrote: %s" % changed


def test_23f_a_refused_pin_makes_no_gitignore(tmp_path):
    """@claim C-DDS-23 row 23f: `SP add --id S-02` while next-id says S-01 gives the refusal triple and makes no
    `.truth/.gitignore`. Twin: the same pin under the right id exits 0 and makes it."""
    lab = Lab(tmp_path)
    g0(lab)
    body = lab.nonce.lines()
    lab.write(".truth/sources/S-02.md", body)
    before = lab.snap()
    res = lab.run("SP", "add", "--id", "S-02", "--kind", "session", "--locator", "session:own-01",
                  "--file", ".truth/sources/S-02.md", "--model", "m1")
    refusal_triple(lab, res, before)
    assert not lab.has(P_IGNORE), "a refused `SP add` made .truth/.gitignore"
    ok_run(pin(lab, "S-01", "session", "session:own-01", "m1", body, ext="md"))
    assert lab.has(P_IGNORE), "the valid twin made no .truth/.gitignore"


def test_23f_a_usage_error_makes_no_gitignore(tmp_path):
    """@claim C-DDS-23 row 23f: `SP add ... --sha256 x` gives the usage triple and makes no `.truth/.gitignore`.
    Twin: the same call without `--sha256 x` exits 0 and makes it."""
    lab = Lab(tmp_path)
    g0(lab)
    ok_run(lab.run("SP", "next-id"))
    lab.write(".truth/sources/S-01.md", lab.nonce.lines())
    base = ["add", "--id", "S-01", "--kind", "session", "--locator", "session:own-01",
            "--file", ".truth/sources/S-01.md", "--model", "m1"]
    before = lab.snap()
    res = lab.run("SP", *base, "--sha256", "x")
    usage_triple(lab, res, before)
    assert not lab.has(P_IGNORE), "a usage error made .truth/.gitignore"
    twin = lab.run("SP", *base)
    usage_twin(twin)
    ok_run(twin)
    assert lab.has(P_IGNORE), "the valid twin made no .truth/.gitignore"
