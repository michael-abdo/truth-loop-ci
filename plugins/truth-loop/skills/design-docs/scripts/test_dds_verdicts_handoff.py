#!/usr/bin/env python3
"""Tests for the verdicts and handoff lanes of the design-docs skill.

Lane: verdicts-handoff.  Claims: C-DDS-52, C-DDS-53, C-DDS-54, C-DDS-55, C-DDS-56,
C-DDS-57 (verdicts) and C-DDS-58, C-DDS-59, C-DDS-60 (handoff), all from
docs/specs/design-docs-skill-claims.md (the claims doc is the oracle; the rows below
copy its row ids, for example 52a).

What these tests run: the five scripts of the skill, each as its own process
(`python3 -I <script> --repo R [--slug S] ...`) against a scratch repo this file builds
from nothing (G0 .. G7 and the L, D, Two elements, S-05 and Fresh clone variants of the
claims doc, section 0.2).  Fakes sit only where a row names them: a ledger spy, a link
stub, a dashboard spy.  Every hash, count, line number and clock window is computed here
from the bytes on disk, never read back from the script that made it.  Every refusal and
usage row runs its twin (the same call with the bad part made valid).  Nonce text (words
of 10 random lowercase letters, fresh per run) defeats constant output and fixture echo.

Rules this file keeps:
  * Every row that cannot run fails (an absent script gives exit 2 and a red row); nothing
    skips.
  * Each test gets its own repo; no test sees another test's writes.  Speed: each stage
    G0 .. G7 runs its scripts once per pytest run for a given start state and is kept as a
    template; every later test restores its own private copy of that repo (see _Stages).
    A template state draws its nonce words once per run.
  * [D] rows need the real dashboard.py and the starter page; they stay red until both
    exist.
  * No row retries to green.

Run (from the plugin root):
    nice -n 19 python3 -m pytest -q skills/design-docs/scripts/test_dds_verdicts_handoff.py \
        -p no:cacheprovider --basetemp=<a fresh folder>
Environment: DDS_SCRIPT_DIR points the run at another folder holding the five scripts
(used by the mutation sweep); it defaults to the folder of this file.  DDS_PIPE_DIR points
the run at another folder of pipeline scripts (ledger.py, dashboard.py, ...) for the same
purpose; it defaults to skills/pipeline/scripts of the plugin.
"""
import atexit
import copy
import datetime
import functools
import hashlib
import json
import os
import pathlib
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

LANE = "verdicts-handoff"
HERE = pathlib.Path(__file__).resolve().parent
PLUGIN = HERE.parents[2]
DDS_DIR = pathlib.Path(os.environ.get("DDS_SCRIPT_DIR") or HERE).resolve()
SPAWN = dds_pycmirror.spawn_dir(DDS_DIR)   # compiled mirror of the five scripts when DDS_DIR is this folder, else DDS_DIR itself
PIPE_SRC = pathlib.Path(os.environ.get("DDS_PIPE_DIR") or (PLUGIN / "skills" / "pipeline" / "scripts")).resolve()
STARTER = PLUGIN / "skills" / "pipeline" / "templates" / "build-dashboard.html"
PLUGIN_LEDGER = PLUGIN / ".truth" / "ledger.jsonl"
SCRIPT = {"sp": "source_pin", "co": "design_cos", "dc": "design_check", "ro": "design_round", "rv": "design_review"}
SLUG = "acme"
BEGIN = b"<!-- build-dashboard:data:begin -->"
END = b"<!-- build-dashboard:data:end -->"
RNG = random.SystemRandom()
PAGE_REL = "docs/design/build-dashboard.html"
DASH_SPY = """import json, os, sys
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
LOG = os.path.join(ROOT, "logs", "dashboard.log")
SETTINGS = os.path.join(ROOT, "logs", "dashboard.settings.json")
argv = sys.argv[1:]
with open(LOG, "a") as f:
    f.write(json.dumps({"argv": argv, "cwd": os.getcwd(), "isolated": sys.flags.isolated}) + "\\n")
try:
    settings = json.load(open(SETTINGS))
except Exception:
    settings = {}
mode = "lint" if "--lint" in argv else "check" if "--check" in argv else "slug" if "--slug" in argv else None
page = argv[argv.index("--page") + 1] if "--page" in argv else ""
cfg = settings.get(mode, {}) if mode else {}
code = int(cfg.get("exit", 0))
if mode == "lint":
    n = int(cfg.get("faults", code))
    print(json.dumps({"ok": code == 0, "page": page, "faults": n}))
    for i in range(n):
        sys.stderr.write("fault " + str(i + 1) + "\\n")
else:
    print(json.dumps({"ok": code == 0, "out": page, "changed": False}))
sys.exit(code)
"""


# ---------------------------------------------------------------------------------------------
# small pure helpers (everything here computes from bytes; nothing reads a script's output)
# ---------------------------------------------------------------------------------------------
def sha(b):
    return hashlib.sha256(b).hexdigest()


def shaf(p):
    return sha(pathlib.Path(p).read_bytes())


class Nonce:
    """Words of 10 random lowercase letters, never repeated inside one world."""

    def __init__(self):
        self.used = set()

    def word(self):
        while True:
            w = "".join(RNG.choice(string.ascii_lowercase) for _ in range(10))
            if w not in self.used:
                self.used.add(w)
                return w

    def phrase(self, n=4):
        return " ".join(self.word() for _ in range(n))

    def file_text(self):
        return "".join(self.phrase(12) + "\n" for _ in range(10))


def _fence_flags(lines):
    flags, fence = [], False
    for ln in lines:
        mark = ln.lstrip().startswith(("```", "~~~"))
        flags.append(fence or mark)
        if mark:
            fence = not fence
    return flags


def _level(line):
    m = re.match(r"^(#{1,6})\s", line)
    return len(m.group(1)) if m else 0


def block_lines(text, start_re, max_level):
    """Lines of the first block whose heading matches start_re, to the line before the next
    heading of level 1..max_level outside a code fence (or EOF); trailing blank lines dropped."""
    lines = text.split("\n")
    flags = _fence_flags(lines)
    start = next((i for i, ln in enumerate(lines) if not flags[i] and re.match(start_re, ln)), None)
    if start is None:
        return None
    end = len(lines)
    for j in range(start + 1, len(lines)):
        if not flags[j] and 1 <= _level(lines[j]) <= max_level:
            end = j
            break
    blk = lines[start:end]
    while blk and blk[-1].strip() == "":
        blk.pop()
    return blk


def element_hash(text, eid):
    blk = block_lines(text, r"^#### " + re.escape(eid) + r" · ", 4)
    return None if blk is None else sha("\n".join(blk).encode())


def element_ids(text):
    lines = text.split("\n")
    flags = _fence_flags(lines)
    return [m.group(1) for i, ln in enumerate(lines) if not flags[i] for m in [re.match(r"^#### (E-[A-Z0-9]+-\d+) · ", ln)] if m]


def reason_hashes(text, rsn):
    """The two readings of a reason block hash (blank lines kept or dropped at its end)."""
    lines = text.split("\n")
    flags = _fence_flags(lines)
    start = next((i for i, ln in enumerate(lines) if not flags[i] and ln.startswith("### " + rsn)), None)
    if start is None:
        return set()
    end = len(lines)
    for j in range(start + 1, len(lines)):
        if not flags[j] and 1 <= _level(lines[j]) <= 3:
            end = j
            break
    blk = lines[start:end]
    kept = sha("\n".join(blk).encode())
    while blk and blk[-1].strip() == "":
        blk.pop()
    return {kept, sha("\n".join(blk).encode())}


def stripped_page_hash(page):
    if page.count(BEGIN) != 1 or page.count(END) != 1:
        return None
    i = page.index(BEGIN) + len(BEGIN)
    j = page.index(END)
    if j < i:
        return None
    return sha(page[:i] + b"\n" + page[j:])


def page_picture_ids(page):
    """Picture ids of the page bytes, in page order: the id attribute of each <svg ...> opening tag, else svg-N by 1-based position among all svg elements."""
    out = []
    for k, m in enumerate(re.finditer(rb"<svg\b.*?</svg>", page, re.S | re.I), 1):
        head = re.match(rb"<svg\b[^>]*>", m.group(0), re.I).group(0)
        idm = re.search(rb"(?<![A-Za-z0-9-])id\s*=\s*[\"']([^\"']+)[\"']", head)
        out.append(idm.group(1).decode() if idm else "svg-%d" % k)
    return out


def iter_nodes(v):
    yield v
    if isinstance(v, dict):
        for x in v.values():
            yield from iter_nodes(x)
    elif isinstance(v, list):
        for x in v:
            yield from iter_nodes(x)


def holds(v, y):
    """JSON 'holds': text = a key or string value containing it; number = a number equal to it,
    or a string equal to its decimal text or L<n> (a JSON bool is not a number)."""
    for n in iter_nodes(v):
        if isinstance(y, str):
            if isinstance(n, str) and y in n:
                return True
            if isinstance(n, dict) and any(y in k for k in n):
                return True
        else:
            if isinstance(n, (int, float)) and not isinstance(n, bool) and n == y:
                return True
            if isinstance(n, str) and n in (str(y), "L%d" % y):
                return True
    return False


def items_of(v, x):
    """Items of id x: objects with a member whose value is x, and the value of a member keyed x."""
    out = []
    for n in iter_nodes(v):
        if isinstance(n, dict):
            if any(isinstance(val, str) and val == x for val in n.values()):
                out.append(n)
            if x in n:
                out.append(n[x])
    return out


def element_items(v, eid, h):
    return [it for it in items_of(v, eid) if holds(it, h)]


def states_of(elem_item, handle, packet_id):
    return [it for it in items_of(elem_item, handle) if holds(it, packet_id)]


def strings_of(v):
    return [n for n in iter_nodes(v) if isinstance(n, str)]


def names(ans, text):
    """The Answer names text: a substring of some string value at any depth."""
    return ans is not None and any(text in s for s in strings_of(ans))


def finding(ans, code, y, key="findings"):
    """An entry of ans[key] with that code whose file, id or detail holds y."""
    if not ans:
        return False
    for f in ans.get(key) or []:
        if isinstance(f, dict) and f.get("code") == code and any(y in str(f.get(k, "")) for k in ("file", "id", "detail")):
            return True
    return False


def codes_naming(ans, y, key="findings"):
    out = set()
    for f in (ans or {}).get(key) or []:
        if isinstance(f, dict) and any(y in str(f.get(k, "")) for k in ("file", "id", "detail")):
            out.add(f.get("code"))
    return out


def names_log_line(ans, n, log_rel, key="findings"):
    """A finding names LOG line n: file holds the LOG path and id is n, "n" or "L<n>", or detail holds L<n> / line <n>."""
    for f in (ans or {}).get(key) or []:
        if not isinstance(f, dict):
            continue
        if log_rel in str(f.get("file", "")) and f.get("id") in (n, str(n), "L%d" % n):
            return True
        d = str(f.get("detail", ""))
        if re.search(r"L%d(?!\d)" % n, d) or re.search(r"line %d(?!\d)" % n, d):
            return True
    return False


def argv_equal(logged, wanted, repo):
    """Argv compare: same length, items equal as text; a pathlib.Path item also matches by realpath."""
    if len(logged) != len(wanted):
        return False
    for a, b in zip(logged, wanted):
        if isinstance(b, pathlib.Path):
            if os.path.realpath(os.path.join(str(repo), a)) != os.path.realpath(str(b)):
                return False
        elif a != b:
            return False
    return True


AT_RE = re.compile(r"^\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d[+-]\d\d:\d\d$")


def at_epoch(at):
    assert isinstance(at, str) and AT_RE.match(at), "at value %r is not YYYY-MM-DDTHH:MM:SS+HH:MM" % (at,)
    return int(datetime.datetime.fromisoformat(at).timestamp())


def _scratch_dir():
    for base in (None, "/tmp", "/var/tmp"):
        d = pathlib.Path(tempfile.mkdtemp(prefix="dds-vh-", dir=base)).resolve()
        if not any((p / ".git").exists() for p in [d, *d.parents]):
            return d
        shutil.rmtree(d, ignore_errors=True)
    raise RuntimeError("no scratch folder outside a git repo")


class Res:
    """One finished call: exit code, raw stdout and stderr bytes, and the parsed Answer when it holds one line of JSON."""

    def __init__(self, argv, rc, out, err):
        self.argv, self.rc, self.out, self.err = argv, rc, out, err

    @property
    def ans(self):
        lines = self.out.decode("utf-8", "replace").splitlines()
        if len(lines) != 1:
            return None
        try:
            v = json.loads(lines[0])
        except ValueError:
            return None
        return v if isinstance(v, dict) else None

    def brief(self):
        return "argv=%s rc=%s stdout=%r stderr=%r" % (" ".join(map(str, self.argv[3:]))[:240], self.rc, self.out[:240], self.err[:240])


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


_stage = _Stages(base=lambda w: w.root, root=lambda w: w.repo, grow=("nonce.used",))


# ---------------------------------------------------------------------------------------------
# the world: one scratch repo and the calls against it
# ---------------------------------------------------------------------------------------------
class World:
    def __init__(self, slug=SLUG, layout=False):
        self.slug = slug
        self.nonce = Nonce()
        self.root = _scratch_dir()
        self.repo = self.root / "r"
        self.work = self.root / "work"
        self.logs = self.root / "logs"
        self.home = self.root / "home"
        for d in (self.repo, self.work, self.logs, self.home):
            d.mkdir()
        self.scripts_dir = SPAWN
        self.ledger = False
        self.cfg_top = []
        self.owner_signs = False
        self.stake = ["ann", "bob"]
        self.extra_docs = {}
        self.dreal = False
        if layout:
            self.make_layout()

    # -- plumbing --------------------------------------------------------------------------
    def close(self):
        shutil.rmtree(self.root, ignore_errors=True)

    def env(self):
        e = {"PATH": os.environ.get("PATH", "/usr/bin:/bin"), "HOME": str(self.home), "GIT_CONFIG_GLOBAL": "/dev/null", "GIT_CONFIG_NOSYSTEM": "1", "PYTHONDONTWRITEBYTECODE": "1"}
        if os.environ.get("TZ"):
            e["TZ"] = os.environ["TZ"]
        return e

    def run(self, key, args):
        script = self.scripts_dir / (SCRIPT[key] + ".py")
        argv = [sys.executable, "-I", "-S", str(script)] + [str(a) for a in args]
        try:
            p = subprocess.run(argv, cwd=str(self.work), capture_output=True, timeout=120, env=self.env())
        except subprocess.TimeoutExpired:
            pytest.fail("timeout (120 s): " + " ".join(argv[3:]))
        return Res(argv, p.returncode, p.stdout, p.stderr)

    def sp(self, *a):
        return self.run("sp", ["--repo", self.repo, *a])

    def co(self, *a, slug=None):
        return self.run("co", ["--repo", self.repo, "--slug", slug or self.slug, *a])

    def dc(self, *a, slug=None):
        return self.run("dc", ["--repo", self.repo, "--slug", slug or self.slug, *a])

    def ro(self, *a, slug=None):
        return self.run("ro", ["--repo", self.repo, "--slug", slug or self.slug, *a])

    def rv(self, *a, slug=None):
        return self.run("rv", ["--repo", self.repo, "--slug", slug or self.slug, *a])

    def git(self, *a, cwd=None):
        p = subprocess.run(["git", *a], cwd=str(cwd or self.repo), capture_output=True, env=self.env(), timeout=120)
        assert p.returncode == 0, "git %s failed: %r" % (" ".join(a), p.stderr[:200])
        return p.stdout

    # -- files -----------------------------------------------------------------------------
    def path(self, rel):
        return self.repo / rel

    def read(self, rel):
        return (self.repo / rel).read_bytes()

    def text(self, rel):
        return (self.repo / rel).read_text(encoding="utf-8")

    def write(self, rel, data):
        p = self.repo / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_bytes(data if isinstance(data, bytes) else data.encode("utf-8"))

    def exists(self, rel):
        return (self.repo / rel).exists()

    def snap(self):
        files, dirs = {}, set()
        root = str(self.repo)
        for dp, dn, fn in os.walk(root):
            rel = os.path.relpath(dp, root)
            if rel == ".":
                dn[:] = [d for d in dn if d != ".git"]
            else:
                dirs.add(rel)
            for f in fn:
                fp = os.path.join(dp, f)
                key = os.path.normpath(os.path.join(rel, f))
                files[key] = os.readlink(fp) if os.path.islink(fp) else sha(open(fp, "rb").read())
        return files, dirs

    def same_snap(self, before):
        now = self.snap()
        if now == before:
            return True, ""
        bf, bd = before
        nf, nd = now
        diff = sorted(k for k in set(bf) | set(nf) if bf.get(k) != nf.get(k))[:6]
        return False, "snapshot changed: files %s, folders +%s -%s" % (diff, sorted(nd - bd)[:4], sorted(bd - nd)[:4])

    # -- answers ---------------------------------------------------------------------------
    def ok(self, res, what):
        assert res.rc == 0, "%s: wanted exit 0: %s" % (what, res.brief())
        a = res.ans
        assert a is not None and a.get("ok") is True and a.get("exit") == 0, "%s: exit 0 but no ok Answer: %s" % (what, res.brief())
        return a

    def usage_triple(self, res, before, what):
        assert res.rc == 2, "%s: wanted the usage triple (exit 2): %s" % (what, res.brief())
        assert res.out == b"", "%s: stdout not empty: %s" % (what, res.brief())
        lines = res.err.decode("utf-8", "replace").splitlines()
        assert len(lines) == 1, "%s: stderr not exactly one line: %s" % (what, res.brief())
        assert "Traceback" not in lines[0] and "can't open file" not in lines[0], "%s: bad stderr line: %s" % (what, res.brief())
        same, why = self.same_snap(before)
        assert same, "%s: %s" % (what, why)

    def refusal_triple(self, res, before, what, wrote_ok=False):
        assert res.rc == 1, "%s: wanted the refusal triple (exit 1): %s" % (what, res.brief())
        a = res.ans
        assert a is not None and a.get("ok") is False and a.get("exit") == 1, "%s: exit 1 without an ok:false Answer: %s" % (what, res.brief())
        if before is not None and not wrote_ok:
            same, why = self.same_snap(before)
            assert same, "%s: %s" % (what, why)
        return a

    # -- nonce text ------------------------------------------------------------------------
    def phrase(self, n=4):
        return self.nonce.phrase(n)

    # -- config ----------------------------------------------------------------------------
    def config_text(self):
        top = ['schema = "truth-design-docs/1"', 'read_tools = ["reader-a"]', 'public_locators = ["pub:*"]', 'private_models = ["m1", "m3"]']
        if self.ledger:
            top += ["ledger = true", 'pipeline_scripts = "pipe"']
        top += list(self.cfg_top)
        body = "\n".join(top) + '\n[roots]\npub = "public"\nnotes = "notes"\n[owner]\nhandle = "own"\n'
        for h in self.stake:
            body += '[[stakeholders]]\nhandle = "%s"\nrole = "lead"\nsigns = []\nchannel = "desk"\n' % h
        return body

    def write_config(self):
        self.write(".truth/design-docs.toml", self.config_text())

    def copy_pipe(self, dashboard=False):
        """R/pipe/ holds byte-equal copies of the plugin's non-test pipeline scripts (dashboard.py only when asked)."""
        dst = self.repo / "pipe"
        dst.mkdir(exist_ok=True)
        for p in sorted(PIPE_SRC.glob("*.py")):
            if p.name.startswith("test_") or (p.name == "dashboard.py" and not dashboard):
                continue
            shutil.copyfile(p, dst / p.name)
        if dashboard:
            src = PIPE_SRC / "dashboard.py"
            assert src.exists(), "the plugin has no skills/pipeline/scripts/dashboard.py yet (a [D] row stays red until it exists)"
            shutil.copyfile(src, dst / "dashboard.py")

    def make_layout(self):
        """A layout copy: byte copies of the five scripts, and an invented starter page."""
        lay = self.root / "layout"
        sd = lay / "skills" / "design-docs" / "scripts"
        sd.mkdir(parents=True)
        for name in SCRIPT.values():
            src = DDS_DIR / (name + ".py")
            if src.exists():
                shutil.copyfile(src, sd / (name + ".py"))
        skill = DDS_DIR.parent / "SKILL.md"
        if skill.exists():
            shutil.copyfile(skill, sd.parent / "SKILL.md")
        td = lay / "skills" / "pipeline" / "templates"
        td.mkdir(parents=True)
        (td / "build-dashboard.html").write_bytes(
            (b"<!doctype html>\n<html><body>\n" + BEGIN + b"\n<script type=\"application/json\" id=\"build-data\">{}</script>\n" + END
             + b"\n<svg id=\"p1\"><rect data-element=\"E-X-01\" data-phase=\"design-signoff\"/></svg>\n</body></html>\n"))
        self.scripts_dir = sd

    def use_ledger(self, spy=False):
        """The L variant: config adds ledger = true and pipeline_scripts = "pipe"; R/pipe/ holds the copies."""
        self.ledger = True
        self.write_config()
        self.copy_pipe()
        if spy:
            self.spy("ledger")

    def spy(self, name):
        """Put a spy at R/pipe/<name>.py that logs one JSON line per call, then runs the real script."""
        real = PIPE_SRC / (name + ".py")
        log = self.logs / (name + ".log")
        # LOG comes from the spy's own location (<root>/r/pipe/<name>.py -> <root>/logs/<name>.log) at run time, so
        # the repo bytes never name the temp folder and the stage cache can keep spy-world stages; REAL lies outside it.
        src = (
            "import json, os, subprocess, sys\n"
            "ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))\n"
            "LOG = os.path.join(ROOT, 'logs', %r)\nREAL = %r\n"
            "with open(LOG, 'a') as f:\n"
            "    f.write(json.dumps({'argv': sys.argv[1:], 'cwd': os.getcwd(), 'isolated': sys.flags.isolated}) + '\\n')\n"
            "sys.exit(subprocess.run([sys.executable, '-I', REAL] + sys.argv[1:]).returncode)\n"
        ) % (name + ".log", str(real))
        (self.repo / "pipe").mkdir(exist_ok=True)
        (self.repo / "pipe" / (name + ".py")).write_text(src)
        return log

    def spy_calls(self, name):
        log = self.logs / (name + ".log")
        if not log.exists():
            return []
        return [json.loads(ln) for ln in log.read_text().splitlines() if ln.strip()]

    # -- builders (G0 .. G7) -------------------------------------------------------------------
    @_stage
    def g0(self):
        self.git("init", "-q")
        self.git("config", "user.name", "tester")
        self.git("config", "user.email", "tester@example.invalid")
        for rel in ("notes/ann.txt", "notes/bob.txt", "public/a.txt"):
            self.write(rel, self.nonce.file_text())
        self.write_config()

    def pin(self, sid, kind, locator, ext, content, model, tool=None):
        a = self.ok(self.sp("next-id"), "SP next-id before " + sid)
        assert a.get("id") == sid, "SP next-id printed %r, wanted %s" % (a.get("id"), sid)
        rel = ".truth/sources/%s.%s" % (sid, ext)
        self.write(rel, content)
        args = ["add", "--id", sid, "--kind", kind, "--locator", locator, "--file", rel, "--model", model]
        if tool:
            args += ["--tool", tool]
        self.ok(self.sp(*args), "SP add " + sid)

    @_stage
    def g1(self, s05=False):
        self.pin("S-01", "session", "session:own-01", "md", self.nonce.file_text().encode(), "m1")
        self.pin("S-02", "transcript", "notes:ann.txt", "txt", self.read("notes/ann.txt"), "m1")
        self.pin("S-03", "transcript", "notes:bob.txt", "txt", self.read("notes/bob.txt"), "m1")
        self.pin("S-04", "system", "pub:a.txt", "txt", self.read("public/a.txt"), "m2", tool="reader-a")
        if s05:
            self.pin("S-05", "session", "session:ann-01", "md", self.nonce.file_text().encode(), "m1")
        self.ok(self.dc("--only", "sources"), "DC --only sources (G1)")

    @_stage
    def g2(self, d2=False):
        n = self.phrase
        self.ok(self.co("open"), "CO open")
        self.ok(self.co("value", "add", "--handle", "own", "--text", n(), "--cite", "S-01#L1-2", "--status", "confirmed"), "CO value own")
        self.ok(self.co("value", "add", "--handle", "ann", "--text", n(), "--cite", "S-02#L1-2"), "CO value ann")
        self.ok(self.co("value", "add", "--handle", "bob", "--text", n(), "--cite", "S-03#L1-2"), "CO value bob")
        self.ok(self.co("concern", "add", "--handle", "ann", "--value", "VAL-ann-01", "--cite", "S-02#L3-4", "--text", "What if " + n()), "CO concern ann")
        self.ok(self.co("concern", "add", "--handle", "bob", "--value", "VAL-bob-01", "--cite", "S-03#L3-4", "--text", "What if " + n()), "CO concern bob")
        self.ok(self.co("decision", "add", "--area", "X", "--title", "t", "--intent", "every " + n(), "--concern", "CON-ann-01", "--concern", "CON-bob-01"), "CO decision add")
        self.ok(self.co("decision", "confirm", "--id", "D-X-01", "--cite", "S-01#L5-6"), "CO decision confirm")
        if d2:
            self.ok(self.co("decision", "add", "--area", "X", "--title", "u", "--intent", "every " + n(), "--concern", "CON-ann-01"), "CO decision add D-X-02")
            self.ok(self.co("decision", "confirm", "--id", "D-X-02", "--cite", "S-01#L7-8"), "CO decision confirm D-X-02")
        self.ok(self.dc("--only", "sources"), "DC --only sources (G2)")
        self.ok(self.dc("--only", "register"), "DC --only register (G2)")

    def element_block(self, eid="E-X-01", title="t", cites="D-X-01", confirms="ann, bob"):
        n = self.phrase
        return "\n".join([
            "#### %s · %s" % (eid, title), "Cites: " + cites, "Intent: every " + n(), "Decision: %s (S-04#L1-2)" % n(),
            "Why this one: " + n(), "What the other costs: " + n(), "What this one costs: " + n(), "Confirms (draft): " + confirms]) + "\n"

    @_stage
    def g3(self, two=False, cites="D-X-01", confirms="ann, bob"):
        doc = self.element_block("E-X-01", "t", cites, confirms)
        if two:
            doc += "\n" + self.element_block("E-X-02", "u", "D-X-01", confirms)
        self.write("docs/design/%s-design.md" % self.slug, doc)
        for rel, data in self.extra_docs.items():
            self.write(rel, data)
        self.elements = ["E-X-01", "E-X-02"] if two else ["E-X-01"]
        for mode in ("sources", "register", "elements"):
            self.ok(self.dc("--only", mode), "DC --only %s (G3)" % mode)

    @_stage
    def g4(self, page=False):
        """G4; with page=True the page flow of the claims doc (section 0.1): page init after round 1's start, a question per picture, then round 2."""
        self.ok(self.ro("start", "--drafter-model", "m1", "--cause", "S-04#L1-2"), "RO start round 1")
        pics = self.page_init() if page else []
        self.round_questions(1, list(self.elements), pics)
        self.ok(self.dc(), "full DC before ready")
        self.ok(self.ro("ready", "--round", "1"), "RO ready round 1")
        self.ok(self.dc(), "full DC after ready")
        if page:
            self.next_round(2, only=[])

    def page_init(self):
        """RO page init; in D the three steps that follow it at once.  Returns the picture ids round 1 must ask about."""
        self.ok(self.ro("page", "init"), "RO page init")
        if not self.dreal:
            return ["p1"]
        self.ok(self.dc("--gate", "sources"), "DC --gate sources (D)")
        r = self.run_dashboard("--slug", self.slug)
        assert r.rc == 0, "the real dashboard.py --slug wanted exit 0: " + r.brief()
        page = self.read(PAGE_REL)
        ids = []
        for dp in sorted((self.repo / "docs" / "design").glob("*.md")):
            ids += element_ids(dp.read_text())
        rects = "".join('<rect data-element="%s" data-phase="design-signoff"/>' % e for e in ids).encode()
        assert page.count(BEGIN) == 1, "the starter page holds %d begin markers" % page.count(BEGIN)
        f = self.work / "F-page.html"
        f.write_bytes(page.replace(BEGIN, b'<svg id="pe">' + rects + b"</svg>" + BEGIN, 1))
        self.ok(self.ro("page", "set", "--from", f), "RO page set (D)")
        # The starter template holds svg elements of its own (two bare <svg> tags, so ids svg-N by position);
        # every picture of the set page needs a question in round 1, so ask about all of them, in page order.
        return page_picture_ids(self.read(PAGE_REL))

    def run_dashboard(self, *a):
        """The test's own run of R/pipe/dashboard.py --repo R --page <page> <a...>."""
        argv = [sys.executable, str(self.repo / "pipe" / "dashboard.py"), "--repo", str(self.repo), "--page", PAGE_REL, *a]
        p = subprocess.run(argv, cwd=str(self.work), capture_output=True, timeout=120, env=self.env())
        return Res(argv, p.returncode, p.stdout, p.stderr)

    def dash_spy(self):
        """The dashboard spy of the claims doc (section 0.3) at R/pipe/dashboard.py; its exit codes come from a settings file outside R."""
        cfg = self.logs / "dashboard.settings.json"
        cfg.write_text("{}")
        (self.repo / "pipe").mkdir(exist_ok=True)
        (self.repo / "pipe" / "dashboard.py").write_text(DASH_SPY)

    def dash_set(self, mode, code, faults=None):
        cfg = self.logs / "dashboard.settings.json"
        d = json.loads(cfg.read_text())
        d[mode] = {"exit": code}
        if faults is not None:
            d[mode]["faults"] = faults
        cfg.write_text(json.dumps(d))

    def next_round(self, rnd, only=None):
        """The claims doc 'Next round': full DC, RO start, one question/answer/call/grade per element needing one, full DC, ready, full DC."""
        self.dc()  # after an edit the exit stays unread
        self.ok(self.ro("start", "--drafter-model", "m1", "--cause", "S-04#L1-2"), "RO start round %d" % rnd)
        self.round_questions(rnd, only)
        self.ok(self.dc(), "full DC before ready round %d" % rnd)
        self.ok(self.ro("ready", "--round", str(rnd)), "RO ready round %d" % rnd)
        self.ok(self.dc(), "full DC after ready round %d" % rnd)

    def round_questions(self, rnd, only, pictures=()):
        only = list(self.elements) if only is None else list(only)
        targets = [("element", e) for e in only] + [("picture", pid) for pid in pictures]
        for i, (kind, tid) in enumerate(targets, 1):
            q, a = "Q-r%02d-%02d" % (rnd, i), "A-r%02d-%02d" % (rnd, i)
            self.ok(self.ro("question", "add", "--round", str(rnd), "--" + kind, tid, "--kind", "restate", "--text", self.phrase()), "RO question " + q)
            self.ok(self.ro("answer", "--round", str(rnd), "--question", q, "--kind", "answer", "--text", self.phrase(8)), "RO answer " + a)
            second = tid if kind == "element" else q
            c = self.ok(self.ro("call", "--round", str(rnd), "--role", "grader", "--model", "m3", "--input", a, "--input", second), "RO call " + tid)
            assert c.get("call") == "%d:%d" % (rnd, i), "RO call printed %r, wanted %d:%d" % (c.get("call"), rnd, i)
            self.ok(self.ro("grade", "--round", str(rnd), "--question", q, "--answer", a, "--grade", "match", "--call", "%d:%d" % (rnd, i), "--support", "L1-2"), "RO grade " + q)

    @_stage
    def g5(self):
        a = self.ok(self.rv("release"), "RV release (G5)")
        pk = self.packet_path(1)
        assert pk.exists(), "RV release wrote no packet file %s" % pk
        self.packet = json.loads(pk.read_text())
        assert holds(self.packet, "P-%s-01" % self.slug), "packet holds no id P-%s-01" % self.slug
        return a

    @_stage
    def g6(self, packet=1):
        pid = "P-%s-%02d" % (self.slug, packet)
        for e in self.elements:
            for h, c in (("ann", "S-02#L5-6"), ("bob", "S-03#L5-6")):
                self.ok(self.rec(h, "yes", c, element=e, packet=pid), "RV record %s %s" % (h, e))
        self.ok(self.dc("--signoff"), "DC --signoff (G6)")

    @_stage
    def g7(self):
        self.ok(self.dc("--handoff"), "DC --handoff (G7)")
        self.ok(self.dc("--handoff", "--check"), "DC --handoff --check (G7)")

    def build(self, upto="g5", *, ledger=False, spy=False, s05=False, d2=False, two=False, cites="D-X-01", confirms="ann, bob", top=(), dash=None, page=False, docs=None):
        """dash: None, "spy" (the dashboard spy) or "real" (D: the plugin's dashboard.py); page: run the page flow; docs: extra files written before G3."""
        self.cfg_top = list(top)
        self.ledger = ledger
        self.dreal = dash == "real"
        self.extra_docs = dict(docs or {})
        self.g0()
        if ledger:
            self.copy_pipe(dashboard=self.dreal)
            if spy:
                self.spy("ledger")
            if dash == "spy":
                self.dash_spy()
        self.g1(s05=s05)
        self.g2(d2=d2)
        self.g3(two=two, cites=cites, confirms=confirms)
        steps = ["g4", "g5", "g6", "g7"]
        if upto in steps:
            for step in steps[: steps.index(upto) + 1]:
                if step == "g4":
                    self.g4(page=page)
                else:
                    getattr(self, step)()
        return self

    # -- review helpers ----------------------------------------------------------------------
    CITES = {"ann": "S-02#L5-6", "bob": "S-03#L5-6", "own": "S-01#L9-10"}

    def rec(self, handle, verdict, cite=None, element="E-X-01", packet=None, decision=None):
        args = ["record", "--packet", packet or "P-%s-01" % self.slug, "--element", element, "--handle", handle, "--verdict", verdict, "--cite", cite or self.CITES[handle]]
        if decision:
            args += ["--decision", decision]
        return self.rv(*args)

    def decide(self, element, act, cite="S-01#L9-10", reason=True):
        args = ["decide", "--element", element, "--act", act]
        if reason:
            args += ["--reason-text", self.phrase(), "--cite", cite]
        return self.rv(*args)

    def packet_path(self, n):
        return self.repo / "docs" / "design" / "review" / ("%s-p%02d.json" % (self.slug, n))

    def packet_json(self, n):
        return json.loads(self.packet_path(n).read_text())

    @property
    def log_rel(self):
        return "docs/design/review/%s-reviews.jsonl" % self.slug

    def log_lines(self):
        p = self.repo / self.log_rel
        if not p.exists():
            return []
        return [json.loads(ln) for ln in p.read_text().splitlines() if ln.strip()]

    def log_raw(self):
        p = self.repo / self.log_rel
        return p.read_text().splitlines() if p.exists() else []

    def replies(self, element=None, handle=None):
        return [ln for ln in self.log_lines() if ln.get("kind") == "reply" and (element is None or ln.get("element") == element) and (handle is None or ln.get("handle") == handle)]

    def ledger_rows(self, op=None):
        p = self.repo / ".truth" / "ledger.jsonl"
        if not p.exists():
            return []
        rows = [json.loads(ln) for ln in p.read_text().splitlines() if ln.strip()]
        return [r for r in rows if op is None or r.get("op") == op]

    def signoffs(self, element="E-X-01"):
        return [r for r in self.ledger_rows("signoff") if r.get("element_id") == element]

    def pills(self, element):
        script = self.repo / "pipe" / "ledger.py"
        p = subprocess.run([sys.executable, "-I", str(PIPE_SRC / "ledger.py"), "--repo", str(self.repo), "--slug", self.slug, "pills", "--element", element],
                           cwd=str(self.work), capture_output=True, env=self.env(), timeout=120)
        assert p.returncode == 0, "ledger.py pills failed: %r" % p.stderr[:200]
        return json.loads(p.stdout.decode())["pills"]

    def edit_doc(self, eid="E-X-01", label="Why this one"):
        """Change one nonce word on the element's `label:` line; return (old_bytes, new_bytes)."""
        rel = "docs/design/%s-design.md" % self.slug
        old = self.read(rel)
        lines = old.decode().split("\n")
        start = next(i for i, ln in enumerate(lines) if ln.startswith("#### %s · " % eid))
        for i in range(start + 1, len(lines)):
            if lines[i].startswith(label + ":"):
                words = lines[i].split(" ")
                words[-1] = self.nonce.word()
                lines[i] = " ".join(words)
                break
        else:
            raise AssertionError("no %s line under %s" % (label, eid))
        new = "\n".join(lines).encode()
        self.write(rel, new)
        return old, new

    def doc_hash(self, eid):
        return element_hash(self.text("docs/design/%s-design.md" % self.slug), eid)


@pytest.fixture
def world():
    made = []

    def make(**kw):
        w = World(**kw)
        made.append(w)
        return w

    yield make
    for w in made:
        w.close()


@pytest.fixture(scope="module", autouse=True)
def plugin_ledger_untouched():
    """The plugin's own .truth/ledger.jsonl must not change while these tests run."""
    before = shaf(PLUGIN_LEDGER) if PLUGIN_LEDGER.exists() else None
    yield
    after = shaf(PLUGIN_LEDGER) if PLUGIN_LEDGER.exists() else None
    assert before == after, "the plugin's own .truth/ledger.jsonl changed during the run"


# ---------------------------------------------------------------------------------------------
# oracles the tests compute themselves (LOG, packets and the doc bytes: never the skill's Answer)
# ---------------------------------------------------------------------------------------------
REPLY_KEYS = {"kind", "packet", "element", "handle", "verdict", "cite", "ledger_row"}


def aggregate_yes(w, element, required):
    """True when every required handle's latest reply, among the replies on the latest packet that holds the
    element at its current block hash, says yes.  Computed from the doc bytes, the packet files and LOG."""
    cur = w.doc_hash(element)
    held = []
    n = 1
    while w.packet_path(n).exists():
        if element_items(w.packet_json(n), element, cur):
            held.append("P-%s-%02d" % (w.slug, n))
        n += 1
    if not held:
        return False
    for h in required:
        mine = [ln for ln in w.replies(element, h) if ln.get("packet") == held[-1]]
        if not mine or mine[-1].get("verdict") != "yes":
            return False
    return True


def check_latest_row(w, element="E-X-01", required=("ann", "bob")):
    """C-DDS-53: the latest signoff row reads yes exactly when the aggregate, computed here, holds."""
    rows = w.signoffs(element)
    agg = aggregate_yes(w, element, required)
    if agg:
        assert rows and rows[-1].get("verdict") == "yes", "every required stakeholder holds a yes on the latest packet, but the latest signoff row is %r" % (rows[-1:],)
    elif rows:
        assert rows[-1].get("verdict") != "yes", "the latest signoff row says yes (owner %s) while the aggregate does not hold" % rows[-1].get("owner")


def row_pairs(w, element="E-X-01"):
    return [(r.get("owner"), r.get("verdict")) for r in w.signoffs(element)]


# =============================================================================================
# C-DDS-52  record: a verdict lands only on the stakeholder's pinned words and the current bytes
# =============================================================================================
def test_c_dds_52a_cite_past_the_end_is_refused(world):
    """@claim C-DDS-52  row 52a: a cite past the end of the pinned reply gives the refusal triple; the in-range twin lands."""
    w = world().build("g5")
    before = w.snap()
    w.refusal_triple(w.rec("ann", "yes", "S-02#L5-60"), before, "52a (cite S-02#L5-60 past the end)")
    assert w.replies() == [], "52a: the refused record left a reply line"
    w.ok(w.rec("ann", "yes", "S-02#L5-6"), "52a twin (cite S-02#L5-6 inside the file)")
    got = w.replies()
    assert len(got) == 1 and got[0].get("cite") == "S-02#L5-6" and got[0].get("handle") == "ann", "52a twin: LOG holds %r" % (got,)


def test_c_dds_52b_session_cite_for_a_stakeholder_is_refused(world):
    """@claim C-DDS-52  row 52b: a session source is no reply from a stakeholder; the transcript twin lands."""
    w = world().build("g5", s05=True)
    before = w.snap()
    w.refusal_triple(w.rec("ann", "yes", "S-05#L1-2"), before, "52b (session cite S-05#L1-2)")
    assert w.replies() == [], "52b: the refused record left a reply line"
    w.ok(w.rec("ann", "yes", "S-02#L5-6"), "52b twin (transcript cite)")
    assert len(w.replies()) == 1


def test_c_dds_52c_handles_that_cannot_sign_are_refused(world):
    """@claim C-DDS-52  row 52c: --handle own (the owner), --handle zed (an unknown handle) and --handle yan (configured with
    signs = [] and not on E-X-01's Confirms line) each give the refusal triple (none signs E-X-01); the ann twin lands."""
    w = world()
    w.stake = ["ann", "bob", "yan"]  # yan holds no value, concern or Confirms entry: nothing reaches him, so he signs nothing
    w.build("g5")
    for handle, cite in (("own", "S-01#L9-10"), ("own", "S-02#L9-10"), ("zed", "S-02#L9-10"), ("yan", "S-02#L9-10")):
        before = w.snap()
        w.refusal_triple(w.rec(handle, "yes", cite), before, "52c (--handle %s --cite %s)" % (handle, cite))
    assert w.replies() == [], "52c: a refused record left a reply line"
    w.ok(w.rec("ann", "yes", "S-02#L9-10"), "52c twin (--handle ann)")
    assert len(w.replies()) == 1


def test_c_dds_52d_changed_element_is_refused_by_its_block_hash(world):
    """@claim C-DDS-52  row 52d: one nonce word of E-X-01 changed after G5 gives the refusal triple naming E-X-01;
    restoring the bytes lets it land; a line before the first heading moves the file hash but no block hash."""
    w = world().build("g5")
    old, new = w.edit_doc("E-X-01", "Why this one")
    assert element_hash(new.decode(), "E-X-01") != element_hash(old.decode(), "E-X-01"), "test bug: the edit left the block hash alone"
    before = w.snap()
    a = w.refusal_triple(w.rec("ann", "yes", "S-02#L5-6"), before, "52d (E-X-01 changed after the release)")
    assert names(a, "E-X-01"), "52d: the refusal does not name E-X-01: %r" % (a,)
    assert w.replies() == []
    rel = "docs/design/%s-design.md" % w.slug
    w.write(rel, old)
    w.ok(w.rec("ann", "yes", "S-02#L5-6"), "52d twin (old bytes restored)")
    # the whole file changes, the element's block does not: the record must still land
    w.write(rel, ("Note %s\n\n" % w.nonce.phrase(3)).encode() + old)
    assert sha(w.read(rel)) != sha(old) and w.doc_hash("E-X-01") == element_hash(old.decode(), "E-X-01")
    w.ok(w.rec("bob", "yes", "S-03#L5-6"), "52d (a line before the first heading, block hash unchanged)")
    assert len(w.replies()) == 2


def test_c_dds_52e_demo_decision_is_refused(world):
    """@claim C-DDS-52  row 52e: --decision DEMO-1 gives the refusal triple; --decision D-X-01 exits 0."""
    w = world().build("g5")
    before = w.snap()
    w.refusal_triple(w.rec("ann", "yes", decision="DEMO-1"), before, "52e (--decision DEMO-1)")
    assert w.replies() == []
    w.ok(w.rec("ann", "yes", decision="D-X-01"), "52e twin (--decision D-X-01)")
    assert len(w.replies()) == 1


def test_c_dds_52e_only_the_first_cited_decision_is_accepted(world):
    """@claim C-DDS-52  row 52e (second decision): Cites: D-X-01, D-X-02 and --decision D-X-02 gives the refusal triple; D-X-01 lands."""
    w = world().build("g5", d2=True, cites="D-X-01, D-X-02")
    before = w.snap()
    w.refusal_triple(w.rec("ann", "yes", decision="D-X-02"), before, "52e (--decision D-X-02, the second D- id)")
    assert w.replies() == []
    w.ok(w.rec("ann", "yes", decision="D-X-01"), "52e twin (--decision D-X-01, the first D- id)")
    assert len(w.replies()) == 1


def test_c_dds_52f_reply_lines_hold_exactly_the_seven_keys(world):
    """@claim C-DDS-52  row 52f: G6's LOG holds two lines with exactly the keys kind, packet, element, handle, verdict, cite, ledger_row."""
    w = world().build("g6")
    raw = w.log_raw()
    assert len(raw) == 2, "52f: LOG holds %d lines after G6, wanted 2: %r" % (len(raw), raw)
    objs = [json.loads(x) for x in raw]
    by = {o.get("handle"): o for o in objs}
    assert set(by) == {"ann", "bob"}, "52f: handles in LOG: %r" % sorted(by, key=str)
    for h, cite in (("ann", "S-02#L5-6"), ("bob", "S-03#L5-6")):
        o = by[h]
        assert set(o) == REPLY_KEYS, "52f: key set of %s's line is %r" % (h, sorted(o))
        assert (o["kind"], o["packet"], o["element"], o["verdict"], o["cite"]) == ("reply", "P-acme-01", "E-X-01", "yes", cite), "52f: %s's line is %r" % (h, o)
        assert o["ledger_row"] is None, "52f: with no ledger the reply line holds ledger_row %r" % (o["ledger_row"],)


def test_c_dds_52g_signoff_argv_and_ledger_ids_land_in_log(world):
    """@claim C-DDS-52  row 52g (L, spy at pipe/ledger.py): the signoff argv are exact and each printed id is a ledger_row in LOG."""
    # The spy goes in after G5, as in the 51c/51d rows: gate_phase.py imports ledger from its own folder,
    # so a spy at R/pipe/ledger.py during G4 would stand in for that module and break RO ready.
    w = world().build("g5", ledger=True)
    w.spy("ledger")
    assert w.spy_calls("ledger") == [], "52g setup: the spy log holds calls before any record"
    w.ok(w.rec("ann", "yes"), "52g ann yes")
    w.ok(w.rec("bob", "yes"), "52g bob yes")
    calls = [c for c in w.spy_calls("ledger") if "signoff" in c["argv"]]
    assert len(calls) == 2, "52g: the spy logged %d signoff calls, wanted 2: %r" % (len(calls), [c["argv"] for c in calls])
    for c, who in zip(calls, ("ann", "bob")):
        want = ["--repo", w.repo, "--slug", "acme", "signoff", "--element", "E-X-01", "--owner", who, "--decision", "D-X-01", "--verdict", "yes"]
        assert argv_equal(c["argv"], want, w.repo), "52g: signoff argv for %s is %r" % (who, c["argv"])
    rows = w.signoffs()
    assert [r.get("owner") for r in rows] == ["ann", "bob"], "52g: signoff rows in the ledger: %r" % (rows,)
    in_log = {str(ln.get("ledger_row")) for ln in w.log_lines() if ln.get("ledger_row") is not None}
    for r in rows:
        assert str(r["id"]) in in_log, "52g: ledger row id %r is no ledger_row value in LOG (%r)" % (r["id"], sorted(in_log))


def test_c_dds_52h_owner_signs_only_with_a_session_cite(world):
    """@claim C-DDS-52  row 52h: with own a required signer, S-01#L9-10 (a session of own) lands and S-02#L9-10 gives the refusal triple."""
    w = world().build("g5", confirms="ann, bob, own")
    before = w.snap()
    w.refusal_triple(w.rec("own", "yes", "S-02#L9-10"), before, "52h (own with a transcript cite)")
    assert w.replies() == []
    w.ok(w.rec("own", "yes", "S-01#L9-10"), "52h twin (own with the session cite)")
    got = w.replies()
    assert len(got) == 1 and got[0].get("handle") == "own" and got[0].get("cite") == "S-01#L9-10", "52h: LOG holds %r" % (got,)


def test_c_dds_52i_nothing_but_record_writes_a_verdict(world):
    """@claim C-DDS-52  row 52i (L): after G5 a full DC, DC --signoff (exit 1) and a second RV release add no reply line and no signoff row; twin: ann's yes after the same steps writes one reply line and still no signoff row."""
    w = world().build("g5", ledger=True)
    assert w.replies() == [] and w.ledger_rows("signoff") == []
    w.dc()
    r = w.dc("--signoff")
    assert r.rc == 1, "52i: DC --signoff with no verdict wanted exit 1: %s" % r.brief()
    w.rv("release")
    assert w.replies() == [], "52i: a reply line appeared without a record call: %r" % (w.replies(),)
    assert w.ledger_rows("signoff") == [], "52i: a signoff row appeared without a record call: %r" % (w.ledger_rows("signoff"),)
    w.ok(w.rec("ann", "yes", "S-02#L5-6"), "52i twin: ann yes after the same steps")
    assert len(w.replies()) == 1 and w.ledger_rows("signoff") == [], "52i twin: replies %r, signoff rows %r" % (w.replies(), w.ledger_rows("signoff"))


def test_c_dds_52j_record_writes_the_missing_row_first(world):
    """@claim C-DDS-52  row 52j: ann's no lands in a plain repo (ledger_row null); after the switch to L bob's yes first writes ann's missing no row."""
    w = world().build("g5")
    w.ok(w.rec("ann", "no", "S-02#L5-6"), "52j ann no (no ledger)")
    reps = w.replies()
    assert len(reps) == 1 and "ledger_row" in reps[0] and reps[0]["ledger_row"] is None, "52j: ann's line is %r" % (reps,)
    w.use_ledger()
    w.ok(w.rec("bob", "yes", "S-03#L5-6"), "52j bob yes after the switch to L")
    rows = w.signoffs()
    assert len(rows) == 1, "52j: wanted exactly one signoff row for E-X-01, found %r" % (rows,)
    assert (rows[0].get("owner"), rows[0].get("decision_id"), rows[0].get("verdict")) == ("ann", "D-X-01", "no"), "52j: the row is %r" % (rows[0],)
    named = [ln for ln in w.log_lines() if holds(ln, "E-X-01") and ln.get("ledger_row") is not None and str(ln["ledger_row"]) == str(rows[0]["id"])]
    assert named, "52j: no LOG line naming E-X-01 holds ledger_row %r; LOG: %r" % (rows[0]["id"], w.log_lines())


def test_c_dds_10d_an_identical_no_repeated_after_the_switch_adds_no_second_row(world):
    """@claim C-DDS-10  row 10d (G5 plain, then L): ann's no lands with ledger_row null; after the switch to L the identical record, ann no on
    the same cite, appends its reply line and adds no ledger row, so exactly one ann no signoff row stands for the two reply lines."""
    w = world().build("g5")
    w.ok(w.rec("ann", "no", "S-02#L5-6"), "10d ann no (no ledger)")
    assert len(w.replies()) == 1 and w.replies()[0].get("ledger_row") is None, "10d: LOG after the first no %r" % (w.replies(),)
    w.use_ledger()
    w.ok(w.rec("ann", "no", "S-02#L5-6"), "10d ann no again, identical, after the switch to L")
    assert len(w.replies()) == 2, "10d: wanted 2 reply lines, found %r" % (w.replies(),)
    assert row_pairs(w) == [("ann", "no")], "10d: the identical repeat doubled the ledger row; signoff rows %r (exactly one ann no wanted)" % (row_pairs(w),)


def test_c_dds_52k_a_packet_not_released_is_refused(world):
    """@claim C-DDS-52  row 52k: --packet P-acme-02, which is not released (only P-acme-01 exists), gives the refusal triple and no reply line; the twin, ann's yes on P-acme-01, lands."""
    w = world().build("g5")
    before = w.snap()
    w.refusal_triple(w.rec("ann", "yes", "S-02#L5-6", packet="P-acme-02"), before, "52k (--packet P-acme-02, not released)")
    assert w.replies() == [], "52k: a refused record left a reply line"
    w.ok(w.rec("ann", "yes", "S-02#L5-6"), "52k twin (ann yes on P-acme-01)")
    assert len(w.replies()) == 1


def test_c_dds_52l_an_element_the_packet_does_not_hold_is_refused(world):
    """@claim C-DDS-52  row 52l: E-X-02 appended to the design doc and registered by DC --only sources, register and elements; a record of it on P-acme-01 gives the refusal triple naming E-X-02; the twin, the same cite on E-X-01, lands."""
    w = world().build("g5")
    rel = "docs/design/%s-design.md" % w.slug
    w.write(rel, w.read(rel) + ("\n" + w.element_block("E-X-02", "u", "D-X-01", "ann, bob")).encode())
    for mode in ("sources", "register", "elements"):
        w.ok(w.dc("--only", mode), "52l DC --only %s (E-X-02 registered)" % mode)
    before = w.snap()
    a = w.refusal_triple(w.rec("ann", "yes", "S-02#L5-6", element="E-X-02", packet="P-acme-01"), before, "52l (E-X-02 not held by P-acme-01)")
    assert names(a, "E-X-02"), "52l: the refusal does not name E-X-02: %r" % (a,)
    assert w.replies() == [], "52l: a refused record left a reply line"
    w.ok(w.rec("ann", "yes", "S-02#L5-6"), "52l twin (ann yes on E-X-01)")
    assert len(w.replies()) == 1


def test_c_dds_52m_a_reversed_cite_is_refused(world):
    """@claim C-DDS-52  row 52m: --cite S-02#L6-5 (a > b) gives the refusal triple and no reply line; the twin, --cite S-02#L5-6, lands."""
    w = world().build("g5")
    before = w.snap()
    w.refusal_triple(w.rec("ann", "yes", "S-02#L6-5"), before, "52m (--cite S-02#L6-5, a > b)")
    assert w.replies() == [], "52m: a refused record left a reply line"
    w.ok(w.rec("ann", "yes", "S-02#L5-6"), "52m twin (--cite S-02#L5-6)")
    assert len(w.replies()) == 1


# =============================================================================================
# C-DDS-53  Several stakeholders: the latest signoff row always equals the aggregate
# =============================================================================================
def test_c_dds_53ab_a_yes_waits_for_the_aggregate_then_lands_in_handle_order(world):
    """@claim C-DDS-53  rows 53a and 53b (L at G5): ann's yes alone writes no row; bob's yes then writes ann's and bob's, the latest yes."""
    w = world().build("g5", ledger=True)
    w.ok(w.rec("ann", "yes"), "53a ann yes")
    assert w.signoffs() == [], "53a: ann's yes alone wrote %r" % (w.signoffs(),)
    reps = w.replies()
    assert len(reps) == 1 and reps[0].get("ledger_row") is None, "53a: LOG replies %r" % (reps,)
    check_latest_row(w)
    w.ok(w.rec("bob", "yes"), "53b bob yes")
    assert row_pairs(w) == [("ann", "yes"), ("bob", "yes")], "53b: signoff rows %r" % (row_pairs(w),)
    check_latest_row(w)


def test_c_dds_53c_a_no_lands_at_once_and_stays_the_latest_row(world):
    """@claim C-DDS-53  row 53c (L at G5): ann's no writes one row at once; bob's yes then adds none and ann's no stays latest."""
    w = world().build("g5", ledger=True)
    w.ok(w.rec("ann", "no"), "53c ann no")
    assert row_pairs(w) == [("ann", "no")], "53c: after ann's no the rows are %r" % (row_pairs(w),)
    check_latest_row(w)
    w.ok(w.rec("bob", "yes"), "53c bob yes")
    assert row_pairs(w) == [("ann", "no")], "53c: after bob's yes the rows are %r" % (row_pairs(w),)
    check_latest_row(w)


def test_c_dds_53d_a_no_after_a_yes_leaves_no_yes_row(world):
    """@claim C-DDS-53  row 53d (L at G5): ann's yes then bob's no leaves bob's no latest and no yes row at all."""
    w = world().build("g5", ledger=True)
    w.ok(w.rec("ann", "yes"), "53d ann yes")
    w.ok(w.rec("bob", "no"), "53d bob no")
    rows = row_pairs(w)
    assert rows and rows[-1] == ("bob", "no"), "53d: signoff rows %r" % (rows,)
    assert all(v != "yes" for _, v in rows), "53d: a yes row exists while bob holds a no: %r" % (rows,)
    check_latest_row(w)


def test_c_dds_53e_a_yes_never_counts_for_a_later_packet(world):
    """@claim C-DDS-53  row 53e: after both yes, an edit, reopen-scan (C-DDS-55), a next round and release P-acme-02, bob's yes on P-acme-02
    adds no row (the reopened no stays latest); ann's yes then writes ann's and bob's rows, the latest yes."""
    w = world().build("g5", ledger=True)
    w.ok(w.rec("ann", "yes"), "53e ann yes")
    w.ok(w.rec("bob", "yes"), "53e bob yes")
    assert row_pairs(w) == [("ann", "yes"), ("bob", "yes")]
    w.edit_doc("E-X-01", "Why this one")
    w.ok(w.rv("reopen-scan"), "53e reopen-scan")
    rows = w.signoffs()
    assert rows and (rows[-1].get("owner"), rows[-1].get("verdict")) == ("reopened", "no"), "53e: after reopen-scan the rows are %r" % (row_pairs(w),)
    w.next_round(2, only=["E-X-01"])
    w.ok(w.rv("release"), "53e release (P-acme-02)")
    assert w.packet_path(2).exists(), "53e: release wrote no acme-p02.json"
    n = len(w.signoffs())
    w.ok(w.rec("bob", "yes", "S-03#L7-8", packet="P-acme-02"), "53e bob yes on P-acme-02")
    rows = w.signoffs()
    assert len(rows) == n and (rows[-1].get("owner"), rows[-1].get("verdict")) == ("reopened", "no"), "53e: bob's yes alone changed the rows: %r" % (row_pairs(w),)
    check_latest_row(w)
    w.ok(w.rec("ann", "yes", "S-02#L7-8", packet="P-acme-02"), "53e ann yes on P-acme-02")
    new = [(r.get("owner"), r.get("verdict")) for r in w.signoffs()[n:]]
    assert new == [("ann", "yes"), ("bob", "yes")], "53e: rows written by ann's yes: %r" % (new,)
    check_latest_row(w)


def test_c_dds_53f_a_repeat_with_another_cite_writes_its_own_row(world):
    """@claim C-DDS-53  row 53f (L at G5): ann yes on S-02#L5-6, bob yes (two rows), then ann yes on S-02#L9-10 writes exactly one
    new row for ann: a repeat shares its twin's row only when the cite matches too, so the same verdict on another cite is a new reply."""
    w = world().build("g5", ledger=True)
    w.ok(w.rec("ann", "yes", "S-02#L5-6"), "53f ann yes cite A")
    w.ok(w.rec("bob", "yes"), "53f bob yes")
    assert row_pairs(w) == [("ann", "yes"), ("bob", "yes")], "53f: rows before the repeat %r" % (row_pairs(w),)
    n = len(w.signoffs())
    w.ok(w.rec("ann", "yes", "S-02#L9-10"), "53f ann yes cite B")
    new = [(r.get("owner"), r.get("verdict")) for r in w.signoffs()[n:]]
    assert new == [("ann", "yes")], "53f: the repeat on cite B wrote %r (one ann yes row expected)" % (new,)
    check_latest_row(w)


def test_c_dds_53g_a_repeat_after_a_later_no_writes_a_new_row(world):
    """@claim C-DDS-53  row 53g (L at G5): ann yes, bob yes, ann no, then ann yes again on the first cite writes one new ann yes row;
    the twin of the first yes is no longer the latest word, because the handle's latest signoff is the no."""
    w = world().build("g5", ledger=True)
    w.ok(w.rec("ann", "yes"), "53g ann yes")
    w.ok(w.rec("bob", "yes"), "53g bob yes")
    w.ok(w.rec("ann", "no"), "53g ann no")
    assert row_pairs(w)[-1] == ("ann", "no"), "53g: after ann's no the rows are %r" % (row_pairs(w),)
    n = len(w.signoffs())
    w.ok(w.rec("ann", "yes"), "53g ann yes again")
    new = [(r.get("owner"), r.get("verdict")) for r in w.signoffs()[n:]]
    assert new == [("ann", "yes")], "53g: the repeat after the no wrote %r (one ann yes row expected)" % (new,)
    check_latest_row(w)


def test_c_dds_53h_two_yes_replies_from_one_handle_write_one_row_for_that_handle(world):
    """@claim C-DDS-53  row 53h (L at G5): ann yes on S-02#L5-6, ann yes on S-02#L9-10 (a second reply, another cite), then bob yes leaves
    exactly [ann yes, bob yes]: the aggregate writes one row per required handle, never one per row-less yes reply."""
    w = world().build("g5", ledger=True)
    w.ok(w.rec("ann", "yes", "S-02#L5-6"), "53h ann yes cite A")
    w.ok(w.rec("ann", "yes", "S-02#L9-10"), "53h ann yes cite B")
    assert w.signoffs() == [], "53h: ann's yes replies alone wrote %r" % (row_pairs(w),)
    w.ok(w.rec("bob", "yes"), "53h bob yes")
    assert row_pairs(w) == [("ann", "yes"), ("bob", "yes")], "53h: signoff rows %r (one row per stakeholder wanted: [ann yes, bob yes])" % (row_pairs(w),)
    check_latest_row(w)


def test_c_dds_53i_a_stale_yes_before_a_no_writes_one_row_in_log_order(world):
    """@claim C-DDS-53  row 53i (L at G5): ann yes on S-02#L5-6, ann no, bob yes, then ann yes on S-02#L9-10 leaves exactly
    [ann no, ann yes, bob yes] in log order: the first yes is stale behind the no and writes no row of its own."""
    w = world().build("g5", ledger=True)
    w.ok(w.rec("ann", "yes", "S-02#L5-6"), "53i ann yes cite A")
    w.ok(w.rec("ann", "no", "S-02#L5-6"), "53i ann no")
    assert row_pairs(w) == [("ann", "no")], "53i: after ann's no the rows are %r" % (row_pairs(w),)
    w.ok(w.rec("bob", "yes"), "53i bob yes")
    assert row_pairs(w) == [("ann", "no")], "53i: bob's yes alone, with ann's no standing, changed the rows: %r" % (row_pairs(w),)
    w.ok(w.rec("ann", "yes", "S-02#L9-10"), "53i ann yes cite B")
    assert row_pairs(w) == [("ann", "no"), ("ann", "yes"), ("bob", "yes")], "53i: signoff rows %r (wanted [ann no, ann yes, bob yes])" % (row_pairs(w),)
    check_latest_row(w)


# =============================================================================================
# C-DDS-54  A no returns to the loop: revise, defend or withdraw, and max_no
# =============================================================================================
WORDS3 = ("revise", "defend", "withdraw")
EID_RE = re.compile(r"E-[A-Z0-9]+-\d+")


def three(ans):
    """The Answer holds all three of the words revise, defend and withdraw (the owner decision)."""
    return ans is not None and all(holds(ans, x) for x in WORDS3)


def decision_printed(ans, element, cites):
    return names(ans, element) and three(ans) and all(holds(ans, c) for c in cites)


def dc_then_release(w):
    """A full DC (exit unread), then a bare RV release; returns both calls."""
    d = w.dc()
    return d, w.rv("release")


def stakeholder_replies_raw(w):
    return [ln for ln in w.log_raw() if ln.strip() and json.loads(ln).get("kind") == "reply"]


def test_c_dds_54abc_the_max_no_th_no_prints_the_owner_decision_and_stops_release(world):
    """@claim C-DDS-54  rows 54a, 54b and 54c (one run, default max_no = 3): the 1st and 2nd no print no owner decision; the 3rd and 4th
    print it with every cite; a bare release then gives the refusal triple; a fresh decide clears it; decide keeps every earlier reply line."""
    w = world().build("g5")
    h = w.doc_hash("E-X-01")
    a1 = w.ok(w.rec("ann", "no", "S-02#L5-6"), "54a ann no (1st)")
    a2 = w.ok(w.rec("bob", "no", "S-03#L5-6"), "54a bob no (2nd)")
    assert not three(a1), "54a: the 1st no already prints the three words: %r" % (a1,)
    assert not three(a2), "54a: the 2nd no already prints the three words (default max_no is 3): %r" % (a2,)
    mine = stakeholder_replies_raw(w)
    assert len(mine) == 2, "54a: LOG holds %d reply lines after two no" % len(mine)
    w.ok(w.decide("E-X-01", "defend"), "54a decide defend")
    now = w.log_raw()
    at = [now.index(x) if x in now else -1 for x in mine]
    assert -1 not in at and at == sorted(at), "54a: an earlier reply line changed or vanished after decide: before=%r after=%r" % (mine, now)
    assert len(stakeholder_replies_raw(w)) == 2, "54a: decide wrote a reply line"
    d, r = dc_then_release(w)
    w.ok(r, "54a release after defend (full DC said: %s)" % d.brief())
    assert w.packet_path(2).exists(), "54a: no acme-p02.json after the defend release"
    assert element_items(w.packet_json(2), "E-X-01", h), "54a: acme-p02.json holds no E-X-01 item at the unchanged hash"
    a3 = w.ok(w.rec("ann", "no", "S-02#L7-8", packet="P-acme-02"), "54a ann no on P-acme-02 (3rd)")
    assert decision_printed(a3, "E-X-01", ["S-02#L5-6", "S-03#L5-6", "S-02#L7-8"]), "54a: the 3rd no does not print the owner decision with its three cites: %r" % (a3,)
    # 54b: the stop
    w.dc()
    before = w.snap()
    ref = w.refusal_triple(w.rv("release"), before, "54b release after the 3rd no")
    assert names(ref, "E-X-01"), "54b: the refusal does not name E-X-01: %r" % (ref,)
    w.ok(w.decide("E-X-01", "defend"), "54b twin decide (fresh nonce)")
    d, r = dc_then_release(w)
    w.ok(r, "54b twin release (full DC said: %s)" % d.brief())
    assert w.packet_path(3).exists(), "54b twin: no acme-p03.json"
    # 54c: the 4th no prints again and stops again
    a4 = w.ok(w.rec("bob", "no", "S-03#L7-8", packet="P-acme-03"), "54c bob no on P-acme-03 (4th)")
    assert decision_printed(a4, "E-X-01", ["S-02#L5-6", "S-03#L5-6", "S-02#L7-8", "S-03#L7-8"]), "54c: the 4th no does not print the owner decision with all four cites: %r" % (a4,)
    w.dc()
    before = w.snap()
    ref = w.refusal_triple(w.rv("release"), before, "54c release after the 4th no")
    assert names(ref, "E-X-01"), "54c: the refusal does not name E-X-01: %r" % (ref,)
    w.ok(w.decide("E-X-01", "defend"), "54c twin decide (fresh nonce)")
    d, r = dc_then_release(w)
    w.ok(r, "54c twin release (full DC said: %s)" % d.brief())
    assert w.packet_path(4).exists(), "54c twin: no acme-p04.json"


def test_c_dds_54d_a_revise_release_needs_a_new_block_hash(world):
    """@claim C-DDS-54  row 54d: revise at an unchanged hash gives the refusal triple naming E-X-01 and no packet; one edited word plus a
    next round releases acme-p02.json at the new hash, and LOG holds no reopen line."""
    w = world().build("g5")
    w.ok(w.rec("ann", "no", "S-02#L5-6"), "54d ann no")
    w.ok(w.decide("E-X-01", "revise"), "54d decide revise")
    w.dc()
    before = w.snap()
    ref = w.refusal_triple(w.rv("release"), before, "54d release at the unchanged hash")
    assert names(ref, "E-X-01"), "54d: the refusal does not name E-X-01: %r" % (ref,)
    assert not w.packet_path(2).exists(), "54d: a packet was written"
    old, new = w.edit_doc("E-X-01", "Why this one")
    h_new = element_hash(new.decode(), "E-X-01")
    assert h_new != element_hash(old.decode(), "E-X-01")
    w.next_round(2, only=["E-X-01"])
    w.ok(w.rv("release"), "54d twin release at the new hash")
    assert w.packet_path(2).exists(), "54d twin: no acme-p02.json"
    assert element_items(w.packet_json(2), "E-X-01", h_new), "54d twin: acme-p02.json holds no E-X-01 item at the new hash"
    assert not [ln for ln in w.log_lines() if ln.get("kind") == "reopen"], "54d twin: LOG holds a reopen line although the latest verdict is a no: %r" % (w.log_lines(),)


def test_c_dds_54e_the_next_round_page_lists_the_returned_element_first(world):
    """@claim C-DDS-54  row 54e: with two elements and a no on E-X-02, the first line of r02-page.md that names any element id names only
    E-X-02 and holds the no's cite; E-X-01 comes on a later line."""
    w = world().build("g5", two=True)
    w.ok(w.rec("ann", "no", "S-02#L7-8", element="E-X-02"), "54e ann no on E-X-02")
    w.ok(w.decide("E-X-02", "revise"), "54e decide revise")
    w.edit_doc("E-X-01", "Why this one")
    w.edit_doc("E-X-02", "Why this one")
    w.dc()
    w.ok(w.ro("start", "--drafter-model", "m1", "--cause", "S-04#L1-2"), "54e RO start round 2")
    page = w.text(".truth/design-rounds/r02-page.md").split("\n")
    first = next((i for i, ln in enumerate(page) if EID_RE.search(ln)), None)
    assert first is not None, "54e: r02-page.md names no element id"
    ids = set(EID_RE.findall(page[first]))
    assert ids == {"E-X-02"}, "54e: the first line that names an element id names %s, wanted only E-X-02: %r" % (sorted(ids), page[first])
    assert "S-02#L7-8" in page[first], "54e: the first element line lacks the no's cite S-02#L7-8: %r" % (page[first],)
    assert any("E-X-01" in ln for ln in page[first + 1:]), "54e: E-X-01 does not appear on a later line"


def missing_entries(ans):
    m = (ans or {}).get("missing")
    return m if isinstance(m, list) else []


def names_word(entry, word):
    return any(re.search(r"(?<![A-Za-z0-9_-])%s(?![A-Za-z0-9_-])" % re.escape(word), s) for s in strings_of(entry))


def test_c_dds_54f_everyone_reviews_a_revised_element_again(world):
    """@claim C-DDS-54  row 54f: a revised E-X-02 goes into acme-p02.json at its new hash alone; DC --signoff lists ann and bob as missing
    for it and never E-X-01; an old-packet record is refused; the two new yes land and sign-off passes."""
    w = world().build("g5", two=True)
    h1 = w.doc_hash("E-X-01")
    h2_old = w.doc_hash("E-X-02")
    for hd, cite in (("ann", "S-02#L5-6"), ("bob", "S-03#L5-6")):
        w.ok(w.rec(hd, "yes", cite, element="E-X-01"), "54f %s yes on E-X-01" % hd)
    w.ok(w.rec("bob", "yes", "S-03#L7-8", element="E-X-02"), "54f bob yes on E-X-02")
    w.ok(w.rec("ann", "no", "S-02#L7-8", element="E-X-02"), "54f ann no on E-X-02")
    w.ok(w.decide("E-X-02", "revise"), "54f decide revise")
    old, new = w.edit_doc("E-X-02", "Why this one")
    h2_new = element_hash(new.decode(), "E-X-02")
    assert h2_new != h2_old and w.doc_hash("E-X-01") == h1, "test bug: the edit moved the wrong hash"
    w.next_round(2, only=["E-X-02"])
    w.ok(w.rv("release"), "54f release (acme-p02.json)")
    pk = w.packet_json(2)
    its = items_of(pk, "E-X-02")
    assert len(its) == 1 and holds(its[0], h2_new), "54f: acme-p02.json holds %d items of E-X-02, the one is %r" % (len(its), its[:1])
    assert not any(holds(i, h2_old) for i in its), "54f: an E-X-02 item of acme-p02.json holds the old hash"
    assert element_items(pk, "E-X-01", h1), "54f: acme-p02.json holds no E-X-01 item at its unchanged hash"
    r = w.dc("--signoff")
    assert r.rc == 1, "54f: DC --signoff wanted exit 1 (E-X-02 unsigned at the new hash): %s" % r.brief()
    miss = missing_entries(r.ans)
    for hd in ("ann", "bob"):
        assert any(holds(e, "E-X-02") and names_word(e, hd) for e in miss), "54f: no missing entry names E-X-02 with %s: %r" % (hd, miss)
    assert not any(holds(e, "E-X-01") for e in miss), "54f: a missing entry names E-X-01: %r" % (miss,)
    before = w.snap()
    w.refusal_triple(w.rec("bob", "yes", "S-03#L9-10", element="E-X-02", packet="P-acme-01"), before, "54f record on the old packet")
    w.ok(w.rec("bob", "yes", "S-03#L9-10", element="E-X-02", packet="P-acme-02"), "54f twin bob yes on P-acme-02")
    w.ok(w.rec("ann", "yes", "S-02#L9-10", element="E-X-02", packet="P-acme-02"), "54f twin ann yes on P-acme-02")
    w.ok(w.dc("--signoff"), "54f DC --signoff after both new yes")


def test_c_dds_54g_defend_never_overrides_a_stakeholder_in_the_ledger(world):
    """@claim C-DDS-54  row 54g (L): a defend writes no signoff line; the release after the defend writes none; bob's yes alone writes none;
    ann's yes then writes two (ann, bob), the last yes; pills read false then true."""
    w = world().build("g5", ledger=True)
    w.ok(w.rec("ann", "no", "S-02#L5-6"), "54g ann no")
    rows = w.signoffs()
    assert len(rows) == 1 and (rows[0].get("owner"), rows[0].get("decision_id"), rows[0].get("verdict")) == ("ann", "D-X-01", "no"), "54g: signoff lines %r" % (rows,)
    p = w.pills("E-X-01")
    assert p and p[0].get("validated") is False and p[0].get("owner") == "ann", "54g: pills after ann's no: %r" % (p,)
    w.ok(w.decide("E-X-01", "defend"), "54g decide defend")
    assert len(w.signoffs()) == 1, "54g: decide defend added a signoff line: %r" % (w.signoffs(),)
    d, r = dc_then_release(w)
    w.ok(r, "54g release after the defend (full DC said: %s)" % d.brief())
    assert w.packet_path(2).exists(), "54g: no acme-p02.json"
    assert len(w.signoffs()) == 1, "54g: the release after the defend added a signoff line: %r" % (w.signoffs(),)
    w.ok(w.rec("bob", "yes", "S-03#L5-6", packet="P-acme-02"), "54g bob yes on P-acme-02")
    assert len(w.signoffs()) == 1, "54g: bob's yes alone added a signoff line: %r" % (w.signoffs(),)
    mine = [ln for ln in w.replies("E-X-01", "bob") if ln.get("packet") == "P-acme-02"]
    assert len(mine) == 1 and "ledger_row" in mine[0] and mine[0]["ledger_row"] is None, "54g: bob's LOG line is %r" % (mine,)
    w.ok(w.rec("ann", "yes", "S-02#L7-8", packet="P-acme-02"), "54g ann yes on P-acme-02")
    rows = w.signoffs()
    assert [(r.get("owner"), r.get("verdict")) for r in rows[1:]] == [("ann", "yes"), ("bob", "yes")], "54g: signoff lines after ann's yes: %r" % (row_pairs(w),)
    p = w.pills("E-X-01")
    assert p and p[0].get("validated") is True and p[0].get("owner") == "bob", "54g: pills after both yes: %r" % (p,)


def test_c_dds_54h_a_no_that_states_an_unregistered_concern_blocks_release(world):
    """@claim C-DDS-54  row 54h: after a new concern, release says group_stale, then (after a full DC) concern_unplaced and group_not_ok;
    no acme-p02.json either way; parking the concern lets the next release through."""
    w = world().build("g5")
    w.ok(w.rec("ann", "no", "S-02#L7-8"), "54h ann no")
    w.ok(w.decide("E-X-01", "defend"), "54h decide defend")
    w.dc()
    w.ok(w.co("concern", "add", "--handle", "ann", "--value", "VAL-ann-01", "--cite", "S-02#L7-8", "--text", "What if " + w.phrase()), "54h CO concern add (CON-ann-02)")
    before = w.snap()
    a = w.refusal_triple(w.rv("release"), before, "54h release with no DC since (stale register)")
    assert finding(a, "group_stale", "register"), "54h: no group_stale finding naming register: %r" % (a,)
    assert not w.packet_path(2).exists()
    r = w.dc()
    assert r.rc == 1, "54h: the full DC wanted exit 1: %s" % r.brief()
    assert "concern_unplaced" in codes_naming(r.ans, "CON-ann-02"), "54h: no concern_unplaced finding naming CON-ann-02: %r" % (r.ans,)
    before = w.snap()
    a = w.refusal_triple(w.rv("release"), before, "54h release after the red DC")
    assert finding(a, "group_not_ok", "register"), "54h: no group_not_ok finding naming register: %r" % (a,)
    assert not w.packet_path(2).exists()
    w.ok(w.co("park", "--concern", "CON-ann-02", "--reason-text", w.phrase(), "--cite", "S-01#L7-8"), "54h twin CO park")
    w.ok(w.dc(), "54h twin full DC")
    w.ok(w.rv("release"), "54h twin release")
    assert w.packet_path(2).exists(), "54h twin: no acme-p02.json"


def test_c_dds_54i_decide_needs_a_known_element(world):
    """@claim C-DDS-54  row 54i: decide on E-Z-99 gives the refusal triple; the same call on E-X-01 exits 0."""
    w = world().build("g5")
    w.ok(w.rec("ann", "no", "S-02#L5-6"), "54i ann no")
    before = w.snap()
    w.refusal_triple(w.decide("E-Z-99", "defend"), before, "54i decide --element E-Z-99")
    w.ok(w.decide("E-X-01", "defend"), "54i twin decide --element E-X-01")


def test_c_dds_54j_max_no_two_prints_the_owner_decision_at_the_second_no(world):
    """@claim C-DDS-54  row 54j: with max_no = 2 the 2nd no prints the owner decision with both cites; release is refused until a decide."""
    w = world().build("g5", top=("max_no = 2",))
    a1 = w.ok(w.rec("ann", "no", "S-02#L5-6"), "54j ann no (1st)")
    assert not three(a1), "54j: the 1st no already prints the three words: %r" % (a1,)
    a2 = w.ok(w.rec("bob", "no", "S-03#L5-6"), "54j bob no (2nd)")
    assert decision_printed(a2, "E-X-01", ["S-02#L5-6", "S-03#L5-6"]), "54j: the 2nd no does not print the owner decision with both cites: %r" % (a2,)
    w.dc()
    before = w.snap()
    ref = w.refusal_triple(w.rv("release"), before, "54j release after the 2nd no")
    assert names(ref, "E-X-01"), "54j: the refusal does not name E-X-01: %r" % (ref,)
    w.ok(w.decide("E-X-01", "defend"), "54j twin decide")
    d, r = dc_then_release(w)
    w.ok(r, "54j twin release (full DC said: %s)" % d.brief())
    assert w.packet_path(2).exists(), "54j twin: no acme-p02.json"


# =============================================================================================
# C-DDS-55  Reopen fails closed: an edit after a yes writes one reopened row, once
# =============================================================================================
REOPEN_KEYS = {"kind", "element", "old_hash", "new_hash", "ledger_row"}


def reopened_rows(w, element="E-X-01"):
    return [r for r in w.signoffs(element) if r.get("owner") == "reopened"]


def reopen_lines(w):
    return [ln for ln in w.log_lines() if ln.get("kind") == "reopen"]


def edited_g6(world, ledger=True):
    """G6 (L by default), then one nonce word of E-X-01's `Why this one:` line edited.  Returns (world, old hash, new hash)."""
    w = world().build("g6", ledger=ledger)
    old, new = w.edit_doc("E-X-01", "Why this one")
    h_old, h_new = element_hash(old.decode(), "E-X-01"), element_hash(new.decode(), "E-X-01")
    assert h_old != h_new, "test bug: the edit left the block hash alone"
    return w, h_old, h_new


def assert_one_reopen(w, h_old, h_new, n_sign, n_log, what):
    """Exactly one new reopened signoff line and exactly one new LOG reopen line, with the exact shape."""
    rows = w.ledger_rows("signoff")
    new_rows = rows[n_sign:]
    assert len(new_rows) == 1, "%s: %d new signoff lines, wanted 1: %r" % (what, len(new_rows), new_rows)
    r = new_rows[0]
    assert (r.get("element_id"), r.get("owner"), r.get("decision_id"), r.get("verdict")) == ("E-X-01", "reopened", "D-X-01:reopened", "no"), "%s: the new signoff line is %r" % (what, r)
    new_log = [x for x in w.log_lines()[n_log:] if x.get("kind") == "reopen"]
    assert len(new_log) == 1, "%s: %d new reopen LOG lines, wanted exactly 1: %r" % (what, len(new_log), new_log)
    ln = new_log[0]
    assert set(ln) == REOPEN_KEYS, "%s: the reopen line has keys %r" % (what, sorted(ln))
    assert (ln["element"], ln["old_hash"], ln["new_hash"]) == ("E-X-01", h_old, h_new), "%s: the reopen line is %r (wanted old %s new %s)" % (what, ln, h_old, h_new)
    assert str(ln["ledger_row"]) == str(r["id"]), "%s: ledger_row %r differs from the new line's id %r" % (what, ln["ledger_row"], r["id"])


def test_c_dds_55ab_a_scan_after_an_edit_writes_one_reopened_row_and_a_second_scan_nothing(world):
    """@claim C-DDS-55  rows 55a and 55b (L): reopen-scan after an edit writes one reopened signoff line and one reopen LOG line; a second scan changes nothing."""
    w, h_old, h_new = edited_g6(world)
    n_sign, n_log = len(w.ledger_rows("signoff")), len(w.log_lines())
    w.ok(w.rv("reopen-scan"), "55a RV reopen-scan")
    assert_one_reopen(w, h_old, h_new, n_sign, n_log, "55a")
    before = w.snap()
    w.ok(w.rv("reopen-scan"), "55b second RV reopen-scan")
    same, why = w.same_snap(before)
    assert same, "55b: " + why


def test_c_dds_55c_the_reopen_row_comes_before_the_record_it_precedes(world):
    """@claim C-DDS-55  row 55c (L, two elements): E-X-01 signed then edited; a record on E-X-02 writes the reopened row of E-X-01 first, in the ledger and in LOG."""
    w = world().build("g5", ledger=True, two=True)
    w.ok(w.rec("ann", "yes", "S-02#L5-6"), "55c ann yes on E-X-01")
    w.ok(w.rec("bob", "yes", "S-03#L5-6"), "55c bob yes on E-X-01")
    w.edit_doc("E-X-01", "Why this one")
    w.ok(w.rec("ann", "no", "S-02#L7-8", element="E-X-02"), "55c ann no on E-X-02")
    rows = w.ledger_rows("signoff")
    reo = [r for r in rows if r.get("element_id") == "E-X-01" and r.get("owner") == "reopened"]
    nos = [r for r in rows if r.get("element_id") == "E-X-02" and r.get("owner") == "ann" and r.get("verdict") == "no"]
    assert len(reo) == 1 and len(nos) == 1, "55c: reopened lines %r, ann's no lines for E-X-02 %r" % (reo, nos)
    assert reo[0]["id"] < nos[0]["id"], "55c: the reopened line (id %r) does not come before ann's no for E-X-02 (id %r)" % (reo[0]["id"], nos[0]["id"])
    log = w.log_lines()
    ir = [i for i, ln in enumerate(log) if ln.get("kind") == "reopen" and ln.get("element") == "E-X-01"]
    iy = [i for i, ln in enumerate(log) if ln.get("kind") == "reply" and ln.get("element") == "E-X-02"]
    assert len(ir) == 1 and len(iy) == 1 and ir[0] < iy[0], "55c: LOG order: reopen at %r, E-X-02 reply at %r" % (ir, iy)


def test_c_dds_55d_signoff_writes_the_reopen_row_but_fails_and_leaves_the_result_file(world):
    """@claim C-DDS-55  row 55d (L): DC --signoff after an edit exits 1, writes the reopened row, and leaves the result file's bytes and mtime alone (row 15f); twin: a fresh unedited G6 exits 0 with no reopened row."""
    w, h_old, h_new = edited_g6(world)
    res = w.path(".truth/design-checks/%s.json" % w.slug)
    assert res.exists(), "test bug: no result file after G6"
    st0, b0 = res.stat().st_mtime_ns, res.read_bytes()
    n_sign = len(w.ledger_rows("signoff"))
    r = w.dc("--signoff")
    assert r.rc == 1, "55d: DC --signoff after an edit wanted exit 1: %s" % r.brief()
    assert len(reopened_rows(w)) == 1 and len(w.ledger_rows("signoff")) == n_sign + 1, "55d: reopened lines %r" % (reopened_rows(w),)
    assert res.read_bytes() == b0 and res.stat().st_mtime_ns == st0, "55d: DC --signoff rewrote the result file"
    t = world().build("g6", ledger=True)
    t.ok(t.dc("--signoff"), "55d twin: DC --signoff on a fresh unedited G6")
    assert not reopened_rows(t), "55d twin: a reopened row exists with no edit"


def test_c_dds_55e_without_a_ledger_the_reopen_line_holds_a_null_row(world):
    """@claim C-DDS-55  row 55e: plain G6 and an edit: reopen-scan appends one reopen line with ledger_row null; a second scan adds none."""
    w, h_old, h_new = edited_g6(world, ledger=False)
    n_log = len(w.log_lines())
    w.ok(w.rv("reopen-scan"), "55e RV reopen-scan")
    new_log = w.log_lines()[n_log:]
    assert len(new_log) == 1 and new_log[0].get("kind") == "reopen", "55e: new LOG lines %r" % (new_log,)
    assert set(new_log[0]) == REOPEN_KEYS and "ledger_row" in new_log[0] and new_log[0]["ledger_row"] is None, "55e: the reopen line is %r" % (new_log[0],)
    assert (new_log[0]["old_hash"], new_log[0]["new_hash"]) == (h_old, h_new), "55e: hashes in the reopen line: %r" % (new_log[0],)
    w.ok(w.rv("reopen-scan"), "55e second RV reopen-scan")
    assert len(w.log_lines()) == n_log + 1, "55e: a second scan added a LOG line"


@pytest.mark.parametrize("command", ["release", "record", "decide", "reopen-scan", "dc-signoff"])
def test_c_dds_55f_every_command_reopens_first(world, command):
    """@claim C-DDS-55  row 55f (L, one fresh copy of 55a's state per command): release, record, decide, reopen-scan and DC --signoff each
    leave exactly one new reopened line and one new reopen LOG line; release and record must exit 1 (asserted), and the exit codes of decide, reopen-scan and DC --signoff are not checked."""
    w, h_old, h_new = edited_g6(world)
    n_sign, n_log = len(w.ledger_rows("signoff")), len(w.log_lines())
    if command == "release":
        r = w.rv("release")
        assert r.rc == 1, "55f: RV release after an edit wanted exit 1 (stale mark): %s" % r.brief()
    elif command == "record":
        r = w.rec("ann", "yes", "S-02#L9-10", packet="P-acme-01")
        assert r.rc == 1, "55f: RV record at a changed hash wanted exit 1: %s" % r.brief()
    elif command == "decide":
        w.decide("E-X-01", "defend")
    elif command == "reopen-scan":
        w.rv("reopen-scan")
    else:
        w.dc("--signoff")
    assert_one_reopen(w, h_old, h_new, n_sign, n_log, "55f " + command)


def test_c_dds_55f_twin_a_next_round_lets_release_and_record_through(world):
    """@claim C-DDS-55  row 55f (twin, on a fresh copy of 55a's state): RV reopen-scan, the Next round for E-X-01 only (round 2), RV release exits 0 and writes acme-p02.json, and ann's yes on P-acme-02 exits 0."""
    w = edited_g6(world)[0]
    w.ok(w.rv("reopen-scan"), "55f twin RV reopen-scan")
    w.next_round(2, only=["E-X-01"])
    w.ok(w.rv("release"), "55f twin RV release (P-acme-02)")
    assert w.packet_path(2).exists(), "55f twin: no acme-p02.json"
    w.ok(w.rec("ann", "yes", "S-02#L7-8", packet="P-acme-02"), "55f twin ann yes on P-acme-02")


def test_c_dds_55g_handoff_never_reopens_and_refuses_while_a_reopen_is_due(world):
    """@claim C-DDS-55  row 55g: plain G6 and an edit: DC --handoff gives the refusal triple naming E-X-01 (no reopen line, no manifest); with the edit reverted it exits 0."""
    w = world().build("g6")
    old, new = w.edit_doc("E-X-01", "Why this one")
    before = w.snap()
    a = w.refusal_triple(w.dc("--handoff"), before, "55g DC --handoff after an edit")
    assert names(a, "E-X-01"), "55g: the refusal does not name E-X-01: %r" % (a,)
    assert not reopen_lines(w), "55g: DC --handoff wrote a reopen line"
    assert not w.exists("docs/design/%s-design-handoff.json" % w.slug), "55g: DC --handoff wrote a manifest"
    w.write("docs/design/%s-design.md" % w.slug, old)
    w.ok(w.dc("--handoff"), "55g twin DC --handoff with the edit reverted")


def test_c_dds_55h_a_latest_no_never_reopens(world):
    """@claim C-DDS-55  row 55h: plain G5, ann's no, an edit: reopen-scan exits 0 and writes nothing."""
    w = world().build("g5")
    w.ok(w.rec("ann", "no", "S-02#L5-6"), "55h ann no")
    w.edit_doc("E-X-01", "Why this one")
    before = w.snap()
    w.ok(w.rv("reopen-scan"), "55h RV reopen-scan")
    same, why = w.same_snap(before)
    assert same, "55h: " + why
    assert not reopen_lines(w), "55h: a reopen line exists for a latest no"


def test_c_dds_55h_in_a_ledger_the_latest_signoff_row_decides(world):
    """@claim C-DDS-55  row 55h (L half; the predicate reads the latest verdict from the ledger's latest signoff row when there is a ledger): at G5 in L,
    (i) ann's no then bob's yes (ann's no row stays the latest signoff row, row 53c), (ii) ann's yes alone (no signoff row yet) and (iii) no reply
    at all, each followed by an edit: reopen-scan exits 0 and writes nothing, whatever the last LOG reply says."""
    cases = (
        ("ann no then bob yes", (("ann", "no", "S-02#L5-6"), ("bob", "yes", "S-03#L5-6"))),
        ("ann yes alone", (("ann", "yes", "S-02#L5-6"),)),
        ("no reply at all", ()),
    )
    for label, replies in cases:
        w = world().build("g5", ledger=True)
        for handle, verdict, cite in replies:
            w.ok(w.rec(handle, verdict, cite), "55h-L (%s) %s %s" % (label, handle, verdict))
        w.edit_doc("E-X-01", "Why this one")
        before = w.snap()
        w.ok(w.rv("reopen-scan"), "55h-L (%s) RV reopen-scan" % label)
        same, why = w.same_snap(before)
        assert same, "55h-L (%s): %s" % (label, why)
        assert not reopen_lines(w), "55h-L (%s): a reopen line exists although the ledger's latest signoff row is no or absent" % label
        assert not [r for r in w.ledger_rows("signoff") if r.get("owner") == "reopened"], "55h-L (%s): a reopened signoff row exists" % label


def test_c_dds_55i_no_edit_means_no_reopen(world):
    """@claim C-DDS-55  row 55i: plain G6 with no edit: reopen-scan exits 0 and writes nothing; no command that built G6 (the records, DC --signoff)
    wrote a reopen line either, since no block changed."""
    w = world().build("g6")
    assert not reopen_lines(w), "55i: a reopen line exists at G6 although no element changed: %r" % (reopen_lines(w),)
    before = w.snap()
    w.ok(w.rv("reopen-scan"), "55i RV reopen-scan")
    same, why = w.same_snap(before)
    assert same, "55i: " + why
    assert not reopen_lines(w), "55i: a reopen line exists after the scan although no element changed"


def test_c_dds_55j_a_new_signed_packet_clears_the_reopen_row(world):
    """@claim C-DDS-55  row 55j (L): after the reopen, a next round and release P-acme-02, DC --signoff lists ann and bob as missing for E-X-01;
    both yes on P-acme-02 clear it; the latest signoff line is bob's yes, pills read validated, the reopen line names the reopened no row."""
    w, h_old, h_new = edited_g6(world)
    w.ok(w.rv("reopen-scan"), "55j RV reopen-scan")
    w.next_round(2, only=["E-X-01"])
    w.ok(w.rv("release"), "55j release (P-acme-02)")
    assert w.packet_path(2).exists(), "55j: no acme-p02.json"
    r = w.dc("--signoff")
    assert r.rc == 1, "55j: DC --signoff wanted exit 1 before the new yes: %s" % r.brief()
    miss = missing_entries(r.ans)
    for hd in ("ann", "bob"):
        assert any(holds(e, "E-X-01") and names_word(e, hd) for e in miss), "55j: no missing entry names E-X-01 with %s: %r" % (hd, miss)
    w.ok(w.rec("ann", "yes", "S-02#L7-8", packet="P-acme-02"), "55j ann yes on P-acme-02")
    w.ok(w.rec("bob", "yes", "S-03#L7-8", packet="P-acme-02"), "55j bob yes on P-acme-02")
    w.ok(w.dc("--signoff"), "55j DC --signoff after both yes")
    rows = w.signoffs()
    assert (rows[-1].get("owner"), rows[-1].get("verdict")) == ("bob", "yes"), "55j: the latest signoff line is %r" % (rows[-1],)
    p = w.pills("E-X-01")
    assert p and p[0].get("validated") is True, "55j: pills %r" % (p,)
    rl = reopen_lines(w)
    assert len(rl) == 1, "55j: LOG holds %d reopen lines" % len(rl)
    named = [x for x in w.ledger_rows("signoff") if str(x.get("id")) == str(rl[0].get("ledger_row"))]
    assert len(named) == 1 and (named[0].get("element_id"), named[0].get("owner"), named[0].get("verdict")) == ("E-X-01", "reopened", "no"), "55j: the reopen line's ledger_row names %r" % (named,)


# =============================================================================================
# C-DDS-56  Withdraw: a removed element needs the signed yes of every required stakeholder
# =============================================================================================
def drop_block(w, eid):
    """Delete the element's block (and the blank line before it) from the design doc; return (old bytes, new bytes)."""
    rel = "docs/design/%s-design.md" % w.slug
    old = w.read(rel)
    text = old.decode()
    marker = "\n#### %s · " % eid
    at = text.index(marker)
    end = text.find("\n#### ", at + 1)
    new = (text[:at] + (text[end:] if end != -1 else "")).encode()
    assert new != old and eid not in new.decode(), "test bug: the block of %s was not dropped" % eid
    w.write(rel, new)
    return old, new


def withdrawn_rows(w, element):
    return [r for r in w.ledger_rows("signoff") if r.get("element_id") == element and r.get("decision_id") == "D-X-01:withdrawn"]


def withdraw_flow(w):
    """56a's flow up to the release of P-acme-02 (two elements signed by both; E-X-02 withdrawn, its block deleted); returns E-X-02's old hash."""
    h_old = w.doc_hash("E-X-02")
    w.ok(w.decide("E-X-02", "withdraw"), "decide --act withdraw")
    drop_block(w, "E-X-02")
    w.next_round(2, only=[])
    w.ok(w.rv("release"), "release P-acme-02 (withdrawal)")
    assert w.packet_path(2).exists(), "release wrote no acme-p02.json"
    return h_old


def test_c_dds_56a_a_withdrawal_item_is_signed_by_every_required_stakeholder(world):
    """@claim C-DDS-56  row 56a (L, two elements): the release after a withdraw holds one E-X-02 item at the old hash with withdraw true;
    ann's then bob's yes write two D-X-01:withdrawn signoff lines (ann, bob, both yes); DC --signoff then exits 0."""
    w = world().build("g6", ledger=True, two=True)
    h_old = withdraw_flow(w)
    holders = [i for i in items_of(w.packet_json(2), "E-X-02") if holds(i, h_old)]
    assert len(holders) == 1, "56a: %d E-X-02 items hold the old block hash, wanted 1: %r" % (len(holders), items_of(w.packet_json(2), "E-X-02"))
    assert any(isinstance(n, dict) and n.get("withdraw") is True for n in iter_nodes(holders[0])), "56a: the withdrawal item holds no member withdraw equal to true: %r" % (holders[0],)
    w.ok(w.rec("ann", "yes", "S-02#L9-10", element="E-X-02", packet="P-acme-02"), "56a ann yes on the withdrawal")
    w.ok(w.rec("bob", "yes", "S-03#L9-10", element="E-X-02", packet="P-acme-02"), "56a bob yes on the withdrawal")
    rows = withdrawn_rows(w, "E-X-02")
    assert [(r.get("owner"), r.get("verdict")) for r in rows] == [("ann", "yes"), ("bob", "yes")], "56a: D-X-01:withdrawn lines for E-X-02: %r" % (rows,)
    w.ok(w.dc("--signoff"), "56a DC --signoff after both withdrawal yes")


def test_c_dds_56b_without_a_ledger_signoff_waits_for_every_withdrawal_yes(world):
    """@claim C-DDS-56  row 56b (plain G, two elements): after ann's yes alone DC --signoff exits 1 naming unwithdrawn_element and E-X-02; after bob's yes it exits 0."""
    w = world().build("g6", two=True)
    withdraw_flow(w)
    w.ok(w.rec("ann", "yes", "S-02#L9-10", element="E-X-02", packet="P-acme-02"), "56b ann yes on the withdrawal")
    r = w.dc("--signoff")
    assert r.rc == 1, "56b: DC --signoff after ann's yes alone wanted exit 1: %s" % r.brief()
    assert names(r.ans, "unwithdrawn_element") and finding(r.ans, "unwithdrawn_element", "E-X-02"), "56b: no unwithdrawn_element finding naming E-X-02: %r" % (r.ans,)
    w.ok(w.rec("bob", "yes", "S-03#L9-10", element="E-X-02", packet="P-acme-02"), "56b bob yes on the withdrawal")
    w.ok(w.dc("--signoff"), "56b DC --signoff after bob's yes")


def test_c_dds_56c_a_block_deleted_with_no_withdrawal_fails_signoff(world):
    """@claim C-DDS-56  row 56c (plain G, two elements): E-X-02's block deleted with no decide and no release: DC --signoff exits 1 naming unwithdrawn_element and E-X-02; twin: a fresh two-element G6 with E-X-02's block kept exits 0."""
    w = world().build("g6", two=True)
    drop_block(w, "E-X-02")
    r = w.dc("--signoff")
    assert r.rc == 1, "56c: DC --signoff wanted exit 1: %s" % r.brief()
    assert names(r.ans, "unwithdrawn_element") and finding(r.ans, "unwithdrawn_element", "E-X-02"), "56c: no unwithdrawn_element finding naming E-X-02: %r" % (r.ans,)
    t = world().build("g6", two=True)
    t.ok(t.dc("--signoff"), "56c twin: DC --signoff with E-X-02's block kept")


def test_c_dds_56d_an_element_no_packet_ever_held_needs_nothing(world):
    """@claim C-DDS-56  row 56d (plain G): a second block added, a round started and the block deleted again (the doc equals G6's bytes):
    DC --signoff exits 0 and its Answer holds no unwithdrawn_element."""
    w = world().build("g6")
    rel = "docs/design/%s-design.md" % w.slug
    orig = w.read(rel)
    w.write(rel, orig + ("\n" + w.element_block("E-X-02", "u", "D-X-01", "ann, bob")).encode())
    w.dc()
    w.ok(w.ro("start", "--drafter-model", "m1", "--cause", "S-04#L1-2"), "56d RO start round 2")
    w.write(rel, orig)
    assert w.read(rel) == orig
    w.dc()
    r = w.dc("--signoff")
    assert r.rc == 0, "56d: DC --signoff wanted exit 0 (the dropped element sat in no packet): %s" % r.brief()
    assert not holds(r.ans, "unwithdrawn_element"), "56d: the Answer holds unwithdrawn_element: %r" % (r.ans,)


# =============================================================================================
# C-DDS-57  --signoff: exit 0 only when every condition holds, and it names what is missing
# =============================================================================================
RESULT_REL = ".truth/design-checks/%s.json"


def result_state(w):
    p = w.path(RESULT_REL % w.slug)
    assert p.exists(), "test bug: no result file before DC --signoff (a full DC ran in the builder)"
    return p.read_bytes(), p.stat().st_mtime_ns


def signoff_untouched(w, *extra):
    """One DC --signoff call; row 57k: the result file's bytes and mtime must stay as they were."""
    before = result_state(w)
    r = w.dc("--signoff", *extra)
    assert result_state(w) == before, "DC --signoff touched the result file (row 15f)"
    return r


def test_c_dds_57a_signoff_names_the_handle_that_has_not_said_yes(world):
    """@claim C-DDS-57  row 57a (and 57k): G5 with ann's yes alone: exit 1, the four keys, one missing entry for E-X-01 and bob, none for ann;
    twin: bob's yes and the same call exits 0."""
    w = world().build("g5")
    w.ok(w.rec("ann", "yes", "S-02#L5-6"), "57a ann yes")
    r = signoff_untouched(w)
    assert r.rc == 1, "57a: DC --signoff with ann's yes alone wanted exit 1: %s" % r.brief()
    a = r.ans
    assert a is not None and all(k in a for k in ("ok", "exit", "missing", "findings")), "57a: the Answer lacks one of ok, exit, missing, findings: %s" % r.brief()
    assert a["ok"] is False and a["exit"] == 1, "57a: ok/exit read %r/%r" % (a["ok"], a["exit"])
    miss = missing_entries(a)
    assert len(miss) == 1 and holds(miss[0], "E-X-01") and names_word(miss[0], "bob"), "57a: missing must hold exactly one entry, for E-X-01 and bob: %r" % (a.get("missing"),)
    assert not any(names_word(e, "ann") for e in miss), "57a: a missing entry names ann, who said yes: %r" % (miss,)
    w.ok(w.rec("bob", "yes", "S-03#L5-6"), "57a bob yes")
    w.ok(signoff_untouched(w), "57a twin DC --signoff after bob's yes")


def test_c_dds_57b_a_fully_signed_design_exits_0_with_an_empty_missing_list(world):
    """@claim C-DDS-57  row 57b: G6 (no ledger, no dashboard): exit 0, ok true, missing an empty list, findings holding no entry."""
    w = world().build("g6")
    a = w.ok(signoff_untouched(w), "57b DC --signoff")
    assert isinstance(a.get("missing"), list) and a["missing"] == [], "57b: missing is %r" % (a.get("missing"),)
    assert isinstance(a.get("findings"), list) and a["findings"] == [], "57b: findings is %r" % (a.get("findings"),)


def log_reply(w, handle, verdict, packet=None, element="E-X-01"):
    """(line number from 1, raw bytes with its line ending, parsed object) of every LOG reply line that matches by content."""
    p = w.path(w.log_rel)
    out = []
    for i, raw in enumerate(p.read_bytes().splitlines(keepends=True), 1):
        if not raw.strip():
            continue
        d = json.loads(raw)
        if d.get("kind") == "reply" and d.get("element") == element and d.get("handle") == handle and d.get("verdict") == verdict and (packet is None or d.get("packet") == packet):
            out.append((i, raw, d))
    return out


def replace_log_line(w, n, new_obj):
    """Rewrite LOG line n (from 1) with new_obj; return the original file bytes."""
    p = w.path(w.log_rel)
    orig = p.read_bytes()
    lines = orig.splitlines(keepends=True)
    end = b"\n" if lines[n - 1].endswith(b"\n") else b""
    lines[n - 1] = json.dumps(new_obj, sort_keys=True).encode() + end
    p.write_bytes(b"".join(lines))
    return orig


def signed_second_packet(w):
    """57c to 57e state (L): G5, ann's no, decide defend, a full DC, release (P-acme-02), ann's yes, bob's yes."""
    w.ok(w.rec("ann", "no", "S-02#L5-6"), "ann no on P-acme-01")
    w.ok(w.decide("E-X-01", "defend"), "decide defend")
    w.dc()
    w.ok(w.rv("release"), "RV release (P-acme-02)")
    assert w.packet_path(2).exists(), "RV release wrote no acme-p02.json"
    w.ok(w.rec("ann", "yes", "S-02#L7-8", packet="P-acme-02"), "ann yes on P-acme-02")
    w.ok(w.rec("bob", "yes", "S-03#L7-8", packet="P-acme-02"), "bob yes on P-acme-02")


@pytest.mark.parametrize("row", ["57c", "57d", "57e"])
def test_c_dds_57cde_a_ledger_row_that_does_not_match_its_log_line_fails_signoff(world, row):
    """@claim C-DDS-57  rows 57c, 57d, 57e (L): the untouched LOG exits 0 (the twin); then one reply line edited, each exits 1 naming that LOG line:
    57c r3's ledger_row one above the highest ledger id, 57d r1's verdict set to yes (ledger line stays no), 57e r3's ledger_row set to ann's yes line."""
    w = world().build("g5", ledger=True)
    signed_second_packet(w)
    w.ok(signoff_untouched(w), row + " twin DC --signoff on the untouched LOG")
    r1 = log_reply(w, "ann", "no")
    r3 = log_reply(w, "bob", "yes", "P-acme-02")
    assert len(r1) == 1 and len(r3) == 1, "%s: LOG holds %d ann-no lines and %d bob-yes lines for P-acme-02" % (row, len(r1), len(r3))
    (n1, _, d1), (n3, _, d3) = r1[0], r3[0]
    ann_no = [x for x in w.signoffs() if x.get("owner") == "ann" and x.get("verdict") == "no"]
    ann_yes = [x for x in w.signoffs() if x.get("owner") == "ann" and x.get("verdict") == "yes"]
    bob_yes = [x for x in w.signoffs() if x.get("owner") == "bob" and x.get("verdict") == "yes"]
    assert len(ann_no) == 1 and len(ann_yes) == 1 and len(bob_yes) == 1, "%s: ledger holds %d ann-no, %d ann-yes, %d bob-yes lines" % (row, len(ann_no), len(ann_yes), len(bob_yes))
    assert str(d3.get("ledger_row")) == str(bob_yes[0]["id"]), "%s: r3's ledger_row %r differs from bob's yes line id %r" % (row, d3.get("ledger_row"), bob_yes[0]["id"])
    assert str(d1.get("ledger_row")) == str(ann_no[0]["id"]), "%s: r1's ledger_row %r differs from ann's no line id %r" % (row, d1.get("ledger_row"), ann_no[0]["id"])
    if row == "57c":
        n, obj = n3, dict(d3, ledger_row=type(d3["ledger_row"])(max(int(x["id"]) for x in w.ledger_rows()) + 1))
    elif row == "57d":
        n, obj = n1, dict(d1, verdict="yes")
    else:
        n, obj = n3, dict(d3, ledger_row=type(d3["ledger_row"])(ann_yes[0]["id"]))
    orig = replace_log_line(w, n, obj)
    r = signoff_untouched(w)
    assert r.rc == 1, "%s: DC --signoff with LOG line %d edited wanted exit 1: %s" % (row, n, r.brief())
    assert names_log_line(r.ans, n, w.log_rel), "%s: no finding names LOG line %d: %r" % (row, n, r.ans)
    w.path(w.log_rel).write_bytes(orig)
    w.ok(signoff_untouched(w), row + " twin DC --signoff after the edit reverted")


def test_c_dds_57e_a_ledger_row_of_another_element_fails_signoff(world):
    """@claim C-DDS-57  row 57e (second case: element, L, two elements): at G6 bob's yes LOG line of E-X-01 pointed at bob's yes ledger line of E-X-02
    (same owner, same verdict, other element) exits 1 naming that LOG line; the untouched LOG and the restored LOG exit 0."""
    w = world().build("g6", ledger=True, two=True)
    w.ok(signoff_untouched(w), "57e (element) twin DC --signoff on the untouched LOG")
    l1 = log_reply(w, "bob", "yes", "P-acme-01", "E-X-01")
    l2 = log_reply(w, "bob", "yes", "P-acme-01", "E-X-02")
    assert len(l1) == 1 and len(l2) == 1, "57e (element): LOG holds %d and %d bob-yes lines for E-X-01 and E-X-02 on P-acme-01" % (len(l1), len(l2))
    (n1, _, d1), (_, _, d2) = l1[0], l2[0]
    rows = {el: [x for x in w.signoffs(el) if x.get("owner") == "bob" and x.get("verdict") == "yes"] for el in ("E-X-01", "E-X-02")}
    assert len(rows["E-X-01"]) == 1 and len(rows["E-X-02"]) == 1, "57e (element): the ledger holds %r bob-yes lines" % ({k: len(v) for k, v in rows.items()},)
    assert str(d1.get("ledger_row")) == str(rows["E-X-01"][0]["id"]) and str(d2.get("ledger_row")) == str(rows["E-X-02"][0]["id"]), \
        "57e (element): the LOG lines hold ledger_row %r and %r, the ledger lines %r and %r" % (d1.get("ledger_row"), d2.get("ledger_row"), rows["E-X-01"][0]["id"], rows["E-X-02"][0]["id"])
    orig = replace_log_line(w, n1, dict(d1, ledger_row=type(d1["ledger_row"])(rows["E-X-02"][0]["id"])))
    r = signoff_untouched(w)
    assert r.rc == 1, "57e (element): DC --signoff with LOG line %d pointed at another element's ledger line wanted exit 1: %s" % (n1, r.brief())
    assert names_log_line(r.ans, n1, w.log_rel), "57e (element): no finding names LOG line %d: %r" % (n1, r.ans)
    w.path(w.log_rel).write_bytes(orig)
    w.ok(signoff_untouched(w), "57e (element) twin DC --signoff after the edit reverted")


def test_c_dds_57g_an_open_conflict_fails_signoff(world):
    """@claim C-DDS-57  row 57g: G6, an open conflict: exit 1 naming CFL-01; twin: the conflict decided and the call exits 0."""
    w = world().build("g6")
    w.ok(w.co("conflict", "add", "--kind", "value", "--entries", "VAL-ann-01,VAL-bob-01", "--protects", "VAL-ann-01=%s;VAL-bob-01=%s" % (w.nonce.word(), w.nonce.word()), "--title", "t"), "57g CO conflict add")
    r = signoff_untouched(w)
    assert r.rc == 1 and names(r.ans, "CFL-01"), "57g: wanted exit 1 naming CFL-01: %s" % r.brief()
    w.ok(w.co("conflict", "act", "--id", "CFL-01", "--act", "value-wins", "--reason-text", w.phrase(), "--cite", "S-01#L7-8"), "57g CO conflict act")
    w.ok(signoff_untouched(w), "57g twin DC --signoff after the conflict is decided")


def test_c_dds_57h_a_concern_neither_rolled_nor_parked_fails_signoff(world):
    """@claim C-DDS-57  row 57h: G6, CON-ann-02 added (in no decision): exit 1 naming CON-ann-02; twin: it is parked and the call exits 0."""
    w = world().build("g6")
    w.ok(w.co("concern", "add", "--handle", "ann", "--value", "VAL-ann-01", "--cite", "S-02#L7-8", "--text", "What if " + w.phrase()), "57h CO concern add")
    r = signoff_untouched(w)
    assert r.rc == 1 and names(r.ans, "CON-ann-02"), "57h: wanted exit 1 naming CON-ann-02: %s" % r.brief()
    w.ok(w.co("park", "--concern", "CON-ann-02", "--reason-text", w.phrase(), "--cite", "S-01#L7-8"), "57h CO park")
    w.ok(signoff_untouched(w), "57h twin DC --signoff after the park")


def test_c_dds_57i_an_open_decision_fails_signoff(world):
    """@claim C-DDS-57  row 57i: G6, D-X-02 added and left Open: exit 1 naming D-X-02; twin: it is confirmed and the call exits 0."""
    w = world().build("g6")
    w.ok(w.co("decision", "add", "--area", "X", "--title", "u", "--intent", "every " + w.phrase(), "--concern", "CON-ann-01"), "57i CO decision add")
    r = signoff_untouched(w)
    assert r.rc == 1 and names(r.ans, "D-X-02"), "57i: wanted exit 1 naming D-X-02: %s" % r.brief()
    w.ok(w.co("decision", "confirm", "--id", "D-X-02", "--cite", "S-01#L7-8"), "57i CO decision confirm")
    w.ok(signoff_untouched(w), "57i twin DC --signoff after the confirm")


def test_c_dds_57j_a_changed_source_byte_fails_signoff(world):
    """@claim C-DDS-57  row 57j: G6, one byte of .truth/sources/S-01.md changed: exit 1 naming S-01; restoring the byte is the twin."""
    w = world().build("g6")
    src = w.path(".truth/sources/S-01.md")
    orig = src.read_bytes()
    src.write_bytes(bytes([orig[0] ^ 1]) + orig[1:])
    r = signoff_untouched(w)
    assert r.rc == 1 and names(r.ans, "S-01"), "57j: wanted exit 1 naming S-01: %s" % r.brief()
    src.write_bytes(orig)
    w.ok(signoff_untouched(w), "57j twin DC --signoff after the byte is restored")


def test_c_dds_57l_an_edited_element_has_no_yes_from_anyone(world):
    """@claim C-DDS-57  row 57l (plain G): G6, then E-X-01 edited: exit 1 and missing names E-X-01 with ann and with bob; twin: a fresh unedited G6 exits 0."""
    w = world().build("g6")
    w.edit_doc("E-X-01", "Why this one")
    r = signoff_untouched(w)
    assert r.rc == 1, "57l: DC --signoff after an edit wanted exit 1: %s" % r.brief()
    miss = missing_entries(r.ans)
    for hd in ("ann", "bob"):
        assert any(holds(e, "E-X-01") and names_word(e, hd) for e in miss), "57l: no missing entry names E-X-01 with %s: %r" % (hd, miss)
    t = world().build("g6")
    t.ok(signoff_untouched(t), "57l twin: DC --signoff on a fresh unedited G6")


def test_c_dds_57l_two_edited_elements_are_both_named_with_both_handles(world):
    """@claim C-DDS-57  row 57l (second case: two elements, plain G): G6 with two elements, then both edited: exit 1 and missing names
    E-X-01 with ann and with bob and E-X-02 with ann and with bob; twin: a fresh unedited two-element G6 exits 0."""
    w = world().build("g6", two=True)
    w.edit_doc("E-X-01", "Why this one")
    w.edit_doc("E-X-02", "Why this one")
    r = signoff_untouched(w)
    assert r.rc == 1, "57l (two): DC --signoff after two edits wanted exit 1: %s" % r.brief()
    miss = missing_entries(r.ans)
    for el in ("E-X-01", "E-X-02"):
        for hd in ("ann", "bob"):
            assert any(holds(e, el) and names_word(e, hd) for e in miss), "57l (two): no missing entry names %s with %s: %r" % (el, hd, miss)
    t = world().build("g6", two=True)
    t.ok(signoff_untouched(t), "57l (two) twin: DC --signoff on a fresh unedited two-element G6")


def test_c_dds_57m_one_flipped_verdict_names_only_that_handle(world):
    """@claim C-DDS-57  row 57m: G6, then ann's no on P-acme-01: exit 1; missing names ann and does not name bob; twin, same world: ann's yes on P-acme-01 (S-02#L5-6), then exit 0."""
    w = world().build("g6")
    w.ok(w.rec("ann", "no", "S-02#L7-8"), "57m ann no on P-acme-01")
    r = signoff_untouched(w)
    assert r.rc == 1, "57m: DC --signoff after ann's no wanted exit 1: %s" % r.brief()
    miss = missing_entries(r.ans)
    assert any(holds(e, "E-X-01") and names_word(e, "ann") for e in miss), "57m: no missing entry names E-X-01 with ann: %r" % (miss,)
    assert not any(names_word(e, "bob") for e in miss), "57m: a missing entry names bob, whose yes still stands: %r" % (miss,)
    w.ok(w.rec("ann", "yes", "S-02#L5-6"), "57m twin ann yes after the no")
    w.ok(signoff_untouched(w), "57m twin DC --signoff after ann's yes")


def test_c_dds_57n_an_empty_element_set_gives_no_elements_and_an_absent_packet_gives_the_step_gate(world):
    """@claim C-DDS-57  row 57n (new): (empty set) G5, then the design doc replaced by one heading line with no element block and a full DC: DC --signoff exits 1 with
    Answer ok false, names no_elements, writes no handoff file and no second packet, and leaves the result file's bytes and mtime; twin: a fresh G6 exits 0.
    (absent packet) G4, no RV release: DC --signoff gives the usage triple (exit 2, empty stdout, one stderr line, snapshot unchanged), never exit 0; twin: the same world
    released, both yes replies recorded: the call exits 0."""
    w = world().build("g5")
    w.write("docs/design/%s-design.md" % w.slug, "# %s design\n" % w.slug)
    w.dc()  # a full DC; its exit stays unread
    r = signoff_untouched(w)
    assert r.rc == 1, "57n (empty set): DC --signoff with no element block wanted exit 1: %s" % r.brief()
    assert r.ans is not None and r.ans.get("ok") is False and r.ans.get("exit") == 1, "57n (empty set): exit 1 without an ok:false Answer: %s" % r.brief()
    assert names(r.ans, "no_elements"), "57n (empty set): the Answer does not name no_elements: %s" % r.brief()
    assert not w.exists(MANIFEST_REL % w.slug), "57n (empty set): the refused call wrote a handoff file"
    assert not w.packet_path(2).exists(), "57n (empty set): the refused call wrote a second packet"
    t = world().build("g6")
    t.ok(signoff_untouched(t), "57n (empty set) twin: DC --signoff on a fresh G6")
    u = world().build("g4")
    assert not u.packet_path(1).exists(), "57n: test bug: a packet exists before release"
    before = u.snap()
    u.usage_triple(u.dc("--signoff"), before, "57n (absent packet): DC --signoff with no packet released")
    u.g5()
    u.g6()  # records both yes replies, then runs DC --signoff and reads exit 0


# =============================================================================================
# C-DDS-58  --handoff-dashboard: sign-off, lint, one write, one check, and nothing else
# =============================================================================================
LEDGER_REL = ".truth/ledger.jsonl"
MANIFEST_REL = "docs/design/%s-design-handoff.json"
WANT_ARG_LINE = "build_page = " + PAGE_REL


def has_key(v, key):
    """Some object at any depth has a member named key."""
    return any(isinstance(n, dict) and key in n for n in iter_nodes(v))


def arg_line_present(ans):
    """The Answer carries an arg_line: a key of that name at any depth, or any string value starting `build_page =`."""
    if ans is None:
        return False
    return has_key(ans, "arg_line") or any(s.startswith("build_page =") for s in strings_of(ans))


def dash_calls(w):
    """Every call the dashboard spy has logged so far (argv after the script path, cwd, isolated flag)."""
    p = w.logs / "dashboard.log"
    if not p.exists():
        return []
    return [json.loads(ln) for ln in p.read_text().splitlines() if ln.strip()]


def call_mode(call):
    argv = call["argv"]
    return "lint" if "--lint" in argv else "check" if "--check" in argv else "slug" if "--slug" in argv else "other"


def spy_world(world, upto="g6", **kw):
    """L with the dashboard spy (every mode exits 0) and the page flow, in a layout copy, built up to `upto`."""
    return world(layout=True).build(upto, ledger=True, dash="spy", page=True, **kw)


def outside_markers(page):
    """The page's bytes outside its data region: up to the end of the begin marker, and from the end marker on."""
    assert page.count(BEGIN) == 1 and page.count(END) == 1, "test bug: the page holds %d begin and %d end markers" % (page.count(BEGIN), page.count(END))
    i = page.index(BEGIN) + len(BEGIN)
    j = page.index(END)
    assert i <= j, "test bug: the end marker sits before the begin marker"
    return page[:i], page[j:]


def test_c_dds_58a_real_dashboard_writes_once_and_its_own_check_agrees(world):
    """@claim C-DDS-58  row 58a [D] (D variant, page flow, G6): DC --handoff-dashboard exits 0, arg_line equals `build_page = docs/design/build-dashboard.html`,
    stderr holds that line, the test's own real `dashboard.py --check` exits 0 afterwards, the page's bytes outside the two markers equal what they were,
    and .truth/ledger.jsonl stays byte-equal (row 58h, D half).  Red until the real dashboard.py and the starter page exist."""
    w = world().build("g6", ledger=True, dash="real", page=True)
    page_before = w.read(PAGE_REL)
    ledger_before = w.read(LEDGER_REL)
    assert ledger_before, "58a: test bug: the ledger file is empty before the call"
    r = w.dc("--handoff-dashboard")
    a = w.ok(r, "58a DC --handoff-dashboard")
    assert a.get("arg_line") == WANT_ARG_LINE, "58a: arg_line is %r, wanted %r" % (a.get("arg_line"), WANT_ARG_LINE)
    assert WANT_ARG_LINE in r.err.decode("utf-8", "replace"), "58a: stderr does not hold %r: %s" % (WANT_ARG_LINE, r.brief())
    chk = w.run_dashboard("--check")
    assert chk.rc == 0, "58a: the real dashboard.py --check wanted exit 0 after the call: %s" % chk.brief()
    assert outside_markers(w.read(PAGE_REL)) == outside_markers(page_before), "58a: the page changed outside its two markers"
    assert w.read(LEDGER_REL) == ledger_before, "58a/58h: .truth/ledger.jsonl changed during DC --handoff-dashboard"


def test_c_dds_58b_lint_then_write_then_check_each_once_with_the_exact_argv(world):
    """@claim C-DDS-58  row 58b (L, dashboard spy, every mode exits 0, G6 after the page flow): exit 0, exactly three new spy-log lines whose argv are,
    in order, `--repo R --page <page> --lint`, then those four items and `--slug acme`, then those four items and `--check`; arg_line and stderr hold the line."""
    w = spy_world(world)
    n0 = len(dash_calls(w))
    r = w.dc("--handoff-dashboard")
    a = w.ok(r, "58b DC --handoff-dashboard")
    calls = dash_calls(w)[n0:]
    assert len(calls) == 3, "58b: the spy log gained %d lines, wanted exactly 3: %r" % (len(calls), [c["argv"] for c in calls])
    base = ["--repo", pathlib.Path(w.repo), "--page", PAGE_REL]
    wanted = [base + ["--lint"], base + ["--slug", SLUG], base + ["--check"]]
    for i, (c, want) in enumerate(zip(calls, wanted), 1):
        assert argv_equal(c["argv"], want, w.repo), "58b: call %d argv is %r, wanted %r after the script path" % (i, c["argv"], [str(x) for x in want])
    assert a.get("arg_line") == WANT_ARG_LINE, "58b: arg_line is %r, wanted %r" % (a.get("arg_line"), WANT_ARG_LINE)
    assert WANT_ARG_LINE in r.err.decode("utf-8", "replace"), "58b: stderr does not hold %r: %s" % (WANT_ARG_LINE, r.brief())


def test_c_dds_58c_a_lint_that_exits_1_ends_the_run_after_one_call(world):
    """@claim C-DDS-58  row 58c (L, spy): the spy's --lint exits 1: the refusal triple, no arg_line, and only the --lint call in the spy log; the exit-0 twin makes three calls."""
    w = spy_world(world)
    w.dash_set("lint", 1)
    n0 = len(dash_calls(w))
    before = w.snap()
    a = w.refusal_triple(w.dc("--handoff-dashboard"), before, "58c (spy --lint exits 1)")
    assert not arg_line_present(a), "58c: the Answer carries an arg_line: %r" % (a,)
    calls = dash_calls(w)[n0:]
    assert [call_mode(c) for c in calls] == ["lint"], "58c: the spy log gained calls %r, wanted only the --lint call" % ([c["argv"] for c in calls],)
    w.dash_set("lint", 0)
    n1 = len(dash_calls(w))
    w.ok(w.dc("--handoff-dashboard"), "58c twin (the same call with --lint exiting 0)")
    assert len(dash_calls(w)) - n1 == 3, "58c twin: wanted three spy calls"


@pytest.mark.parametrize("mode,wanted", [("slug", ["lint", "slug"]), ("check", ["lint", "slug", "check"])])
def test_c_dds_58d_a_failing_write_or_check_ends_the_run_there(world, mode, wanted):
    """@claim C-DDS-58  row 58d (L, spy): the spy's --slug exits 1 (two calls in the log) or its --check exits 1 (three calls): the refusal triple, no arg_line; the exit-0 twin makes three calls."""
    w = spy_world(world)
    w.dash_set(mode, 1)
    n0 = len(dash_calls(w))
    before = w.snap()
    a = w.refusal_triple(w.dc("--handoff-dashboard"), before, "58d (spy --%s exits 1)" % mode)
    assert not arg_line_present(a), "58d: the Answer carries an arg_line: %r" % (a,)
    calls = dash_calls(w)[n0:]
    assert [call_mode(c) for c in calls] == wanted, "58d (--%s exits 1): the spy log gained %r, wanted the modes %r" % (mode, [c["argv"] for c in calls], wanted)
    w.dash_set(mode, 0)
    n1 = len(dash_calls(w))
    w.ok(w.dc("--handoff-dashboard"), "58d twin (--%s exiting 0)" % mode)
    assert len(dash_calls(w)) - n1 == 3, "58d twin: wanted three spy calls"


def test_c_dds_58e_a_page_that_fails_the_marker_check_is_never_written(world):
    """@claim C-DDS-58  row 58e (L, spy, 58b's state): the page edited by hand, each edit reverted before the next: (i) begin marker removed, (ii) a second begin marker
    inserted, (iii) the build-data script element removed.  Each gives the refusal triple and no arg_line; the spy log gains no call that lacks --lint; the reverted page is the twin and exits 0."""
    w = spy_world(world)
    good = w.read(PAGE_REL)
    assert good.count(BEGIN) == 1 and good.count(END) == 1 and b'id="build-data"' in good, "58e: test bug: the starter page lacks one marker pair or the build-data element"
    edits = [
        ("(i) begin marker removed", good.replace(BEGIN, b"", 1)),
        ("(ii) a second begin marker inserted", good.replace(BEGIN, BEGIN + b"\n" + BEGIN, 1)),
        ("(iii) build-data element removed", re.sub(rb'<script type="application/json" id="build-data">.*?</script>', b"", good, count=1, flags=re.S)),
    ]
    n0 = len(dash_calls(w))
    for name, bad in edits:
        assert bad != good, "58e: test bug: edit %s changed nothing" % name
        w.write(PAGE_REL, bad)
        before = w.snap()
        a = w.refusal_triple(w.dc("--handoff-dashboard"), before, "58e " + name)
        assert not arg_line_present(a), "58e %s: the Answer carries an arg_line: %r" % (name, a)
        w.write(PAGE_REL, good)
    calls = dash_calls(w)[n0:]
    assert all(call_mode(c) == "lint" for c in calls), "58e: the three bad pages caused calls without --lint: %r" % ([c["argv"] for c in calls],)
    w.ok(w.dc("--handoff-dashboard"), "58e twin (the reverted page)")


def test_c_dds_58f_an_edited_element_stops_before_any_dashboard_call(world):
    """@claim C-DDS-58  row 58f (L, spy): G6, then an element edited: exit 1, no arg_line and no new spy-log line (no snapshot clause: a due reopen row may get written);
    the call on G6's own state is the twin and exits 0."""
    w = spy_world(world)
    w.ok(w.dc("--handoff-dashboard"), "58f twin (G6, nothing edited)")
    w.edit_doc("E-X-01", "Why this one")
    n0 = len(dash_calls(w))
    r = w.dc("--handoff-dashboard")
    w.refusal_triple(r, None, "58f (E-X-01 edited after G6)")
    assert not arg_line_present(r.ans), "58f: the Answer carries an arg_line: %r" % (r.ans,)
    assert len(dash_calls(w)) == n0, "58f: the spy log gained %d call(s) after the edit: %r" % (len(dash_calls(w)) - n0, [c["argv"] for c in dash_calls(w)[n0:]])


def test_c_dds_58g_no_dashboard_script_means_exit_1(world):
    """@claim C-DDS-58  row 58g (L): with no dashboard.py in R/pipe/: the refusal triple and no arg_line; the same state with the script back is the twin and exits 0."""
    w = spy_world(world)
    (w.repo / "pipe" / "dashboard.py").unlink()
    assert not (w.repo / "pipe" / "dashboard.py").exists()
    before = w.snap()
    a = w.refusal_triple(w.dc("--handoff-dashboard"), before, "58g (no dashboard.py in R/pipe)")
    assert not arg_line_present(a), "58g: the Answer carries an arg_line: %r" % (a,)
    w.dash_spy()
    w.ok(w.dc("--handoff-dashboard"), "58g twin (dashboard.py back in R/pipe)")


def test_c_dds_58h_a_successful_call_writes_no_ledger_line(world):
    """@claim C-DDS-58  row 58h (L, spy; the [D] half sits in row 58a): after a successful DC --handoff-dashboard .truth/ledger.jsonl stays byte-equal
    (no dashboard-lint line, no phase line, no status line)."""
    w = spy_world(world)
    before = w.read(LEDGER_REL)
    assert before, "58h: test bug: the ledger file is empty before the call"
    w.ok(w.dc("--handoff-dashboard"), "58h DC --handoff-dashboard")
    assert w.read(LEDGER_REL) == before, "58h: .truth/ledger.jsonl changed during DC --handoff-dashboard"


def test_c_dds_58i_a_page_without_its_begin_marker_is_refused_and_left_alone(world):
    """@claim C-DDS-58  row 58i [D] (D variant): with the page's begin marker removed the test's own real dashboard.py --lint exits 1 and DC --handoff-dashboard exits 1
    with no arg_line and the page file byte-equal; the restored page is the twin and exits 0.  Red until the real dashboard.py and the starter page exist."""
    w = world().build("g6", ledger=True, dash="real", page=True)
    good = w.read(PAGE_REL)
    bad = good.replace(BEGIN, b"", 1)
    assert bad != good, "58i: test bug: the page held no begin marker"
    w.write(PAGE_REL, bad)
    lint = w.run_dashboard("--lint")
    assert lint.rc == 1, "58i: the real dashboard.py --lint on a page without its begin marker wanted exit 1: %s" % lint.brief()
    r = w.dc("--handoff-dashboard")
    w.refusal_triple(r, None, "58i (page without its begin marker)")
    assert not arg_line_present(r.ans), "58i: the Answer carries an arg_line: %r" % (r.ans,)
    assert w.read(PAGE_REL) == bad, "58i: the page file changed"
    w.write(PAGE_REL, good)
    w.ok(w.dc("--handoff-dashboard"), "58i twin (the restored page)")


# =============================================================================================
# C-DDS-59  the handoff file: ids, handles, hashes and locations only, once per element
# =============================================================================================
REASONS_REL = ".truth/design-cos/%s-reasons.md"
PEOPLE_REL = ".truth/design-cos/%s-people.md"
INDEX_REL = "docs/design/sources/index.jsonl"
WAIVED_RE = re.compile(r"waived: [0-9a-f]{64} \S+#RSN-[0-9]{2,}")


def manifest_of(w):
    """The parsed handoff file (a JSON object), read from disk."""
    m = json.loads(w.read(MANIFEST_REL % w.slug).decode("utf-8"))
    assert isinstance(m, dict), "the handoff file holds a JSON %s, wanted an object" % type(m).__name__
    return m


def manifest_raw(w):
    return w.read(MANIFEST_REL % w.slug).decode("utf-8")


def tokens(text):
    return re.findall(r"[a-z0-9]+", text.lower())


def eight_grams(text):
    t = tokens(text)
    return {tuple(t[i:i + 8]) for i in range(len(t) - 7)}


def private_texts(w):
    """Files the handoff file must never copy from: every captured source, the people file and the reasons file."""
    out = {}
    src = w.repo / ".truth" / "sources"
    for p in sorted(src.glob("*")) if src.exists() else []:
        if p.is_file():
            out[str(p.relative_to(w.repo))] = p.read_text(encoding="utf-8", errors="replace")
    for rel in (PEOPLE_REL % w.slug, REASONS_REL % w.slug):
        if w.exists(rel):
            out[rel] = w.text(rel)
    return out


def copied_run(raw, w):
    """The first 8-word run of a private file found in raw, as (file, words); None when there is none."""
    mine = eight_grams(raw)
    for rel, txt in private_texts(w).items():
        hit = mine & eight_grams(txt)
        if hit:
            return rel, " ".join(sorted(hit)[0])
    return None


def nonce_hits(text, words):
    """Nonce words found in text.  A word made only of hex letters counts only as a whole token (a hash can hold one by chance)."""
    toks, low, hits = set(tokens(text)), text.lower(), []
    for x in sorted(set(words)):
        if set(x) <= set("abcdef"):
            if x in toks:
                hits.append(x)
        elif x in low:
            hits.append(x)
    return hits


def rsn_of(text, needle):
    """The id of the `### RSN-NN` block that holds needle."""
    cur = None
    for ln in text.split("\n"):
        m = re.match(r"^### (RSN-\d+)", ln)
        if m:
            cur = m.group(1)
        if cur and needle in ln:
            return cur
    return None


def ref_strings(w, text, rsn):
    """The reason references the test accepts for one block: block hash, one space, location (either blank-line reading)."""
    return {"%s %s#%s" % (h, REASONS_REL % w.slug, rsn) for h in reason_hashes(text, rsn)}


def has_string(v, wanted):
    """Some string value (not a key) at any depth equals one of the wanted strings."""
    return any(isinstance(n, str) and n in wanted for n in iter_nodes(v))


def null_member_with_key(v, part):
    """Some object has a member whose key holds `part` and whose value is JSON null."""
    return any(isinstance(n, dict) and any(part in k and x is None for k, x in n.items()) for n in iter_nodes(v))


ELEMENT_ID_RE = re.compile(r"(?<![A-Za-z0-9])E-[A-Z0-9]+-[0-9]+")


def test_c_dds_59a_no_manifest_while_a_sign_off_is_missing(world):
    """@claim C-DDS-59  row 59a (G5): ann's yes alone: DC --handoff gives the refusal triple and no manifest file exists;
    twin: bob's yes and the same call exits 0 and writes the file."""
    w = world().build("g5")
    w.ok(w.rec("ann", "yes", "S-02#L5-6"), "59a ann yes")
    assert not w.exists(MANIFEST_REL % w.slug), "59a: test bug: a manifest exists before the call"
    before = w.snap()
    w.refusal_triple(w.dc("--handoff"), before, "59a DC --handoff with ann's yes alone")
    assert not w.exists(MANIFEST_REL % w.slug), "59a: the refused call wrote the manifest"
    w.ok(w.rec("bob", "yes", "S-03#L5-6"), "59a bob yes")
    w.ok(w.dc("--handoff"), "59a twin DC --handoff after bob's yes")
    assert w.exists(MANIFEST_REL % w.slug), "59a twin: the call exited 0 and wrote no manifest"


def test_c_dds_59b_one_element_item_holds_its_ids_handles_sources_and_sign_off_states(world):
    """@claim C-DDS-59  row 59b (G7): version equals 1; the one item of E-X-01 that holds the test's block hash also holds D-X-01, CON-ann-01, CON-bob-01, ann, bob and S-04;
    ann's state holds P-acme-01, yes and the number 1 and not 2; bob's state holds P-acme-01, yes and the number 2 and not 1 (LOG line numbers found by content);
    the call did not refuse on the packet's page_linted false."""
    w = world().build("g7")
    m = manifest_of(w)
    assert type(m.get("version")) is int and m["version"] == 1, "59b: version is %r, wanted the number 1" % (m.get("version"),)
    h = w.doc_hash("E-X-01")
    items = element_items(m, "E-X-01", h)
    assert len(items) == 1, "59b: %d item(s) of E-X-01 hold the block hash %s, wanted exactly 1" % (len(items), h)
    item = items[0]
    for y in ("D-X-01", "CON-ann-01", "CON-bob-01", "ann", "bob", "S-04"):
        assert holds(item, y), "59b: the item of E-X-01 does not hold %s: %r" % (y, item)
    na = log_reply(w, "ann", "yes", "P-acme-01")
    nb = log_reply(w, "bob", "yes", "P-acme-01")
    assert len(na) == 1 and len(nb) == 1, "59b: test bug: LOG holds %d ann-yes and %d bob-yes reply lines for P-acme-01" % (len(na), len(nb))
    n_ann, n_bob = na[0][0], nb[0][0]
    assert (n_ann, n_bob) == (1, 2), "59b: test bug: the reply lines sit at LOG lines %d and %d, the row wants 1 and 2" % (n_ann, n_bob)
    for handle, mine, other in (("ann", n_ann, n_bob), ("bob", n_bob, n_ann)):
        states = states_of(item, handle, "P-acme-01")
        assert states, "59b: the item of E-X-01 holds no state of %s with the packet id P-acme-01: %r" % (handle, item)
        for st in states:
            assert holds(st, "yes"), "59b: %s's state does not hold yes: %r" % (handle, st)
            assert holds(st, mine), "59b: %s's state does not hold the LOG line number %d: %r" % (handle, mine, st)
            assert not holds(st, other), "59b: %s's state holds %d, the other handle's LOG line: %r" % (handle, other, st)


def test_c_dds_59c_the_manifest_copies_no_private_text_and_passes_the_privacy_check(world):
    """@claim C-DDS-59  row 59c (G7): DC --only privacy exits 0; the test's own scan finds no 8-word run from a captured source, the people file or the reasons file in the manifest;
    no nonce word of the register, the design docs, the sources or the reasons appears in it."""
    w = world().build("g7")
    w.ok(w.dc("--only", "privacy"), "59c DC --only privacy")
    raw = manifest_raw(w)
    assert json.loads(raw), "59c: test bug: the manifest is empty"
    hit = copied_run(raw, w)
    assert hit is None, "59c: the manifest holds an 8-word run from %s: %r" % hit if hit else "unreachable"
    leaked = nonce_hits(raw, w.nonce.used)
    assert not leaked, "59c: the manifest holds nonce words from the register, docs or sources: %r" % (leaked[:5],)


def test_c_dds_59d_reasons_reach_the_manifest_only_as_block_hash_plus_location(world):
    """@claim C-DDS-59  row 59d (G6, then CON-ann-02 added and parked, an owner-decided conflict CFL-01 and a dimension waiver, then a full DC): DC --handoff exits 0;
    the parked concern's, the conflict's and the dimension's reason references each equal <block hash of its ### RSN-NN block> .truth/design-cos/acme-reasons.md#RSN-NN
    (the dimension's waived: string holds that reference); no reason nonce appears anywhere in the file."""
    w = world().build("g6")
    r_park, r_cfl, r_dim = w.phrase(), w.phrase(), w.phrase()
    w.ok(w.co("concern", "add", "--handle", "ann", "--value", "VAL-ann-01", "--cite", "S-02#L7-8", "--text", "What if " + w.phrase()), "59d CO concern add (CON-ann-02)")
    w.ok(w.co("park", "--concern", "CON-ann-02", "--reason-text", r_park, "--cite", "S-01#L7-8"), "59d CO park CON-ann-02")
    w.ok(w.co("conflict", "add", "--kind", "value", "--entries", "VAL-ann-01,VAL-bob-01", "--protects", "VAL-ann-01=%s;VAL-bob-01=%s" % (w.phrase(), w.phrase()), "--title", "t"), "59d CO conflict add (CFL-01)")
    w.ok(w.co("conflict", "act", "--id", "CFL-01", "--act", "value-wins", "--reason-text", r_cfl, "--cite", "S-01#L7-8"), "59d CO conflict act value-wins")
    w.ok(w.co("dim", "waive", "--reason-text", r_dim, "--cite", "S-01#L7-8"), "59d CO dim waive")
    full = w.dc()
    w.ok(w.dc("--handoff"), "59d DC --handoff (the full DC before it gave: %s)" % full.brief())
    m = manifest_of(w)
    reasons = w.text(REASONS_REL % w.slug)
    for what, ident, needle in (("parked concern", "CON-ann-02", r_park), ("conflict", "CFL-01", r_cfl)):
        rsn = rsn_of(reasons, needle)
        assert rsn, "59d: the reasons file holds no block with the %s reason text" % what
        refs = ref_strings(w, reasons, rsn)
        its = items_of(m, ident)
        assert its, "59d: the manifest holds no item of %s" % ident
        assert any(has_string(it, refs) for it in its), "59d: no item of %s holds a string equal to one of %s; items: %r" % (ident, sorted(refs), its)
    rsn = rsn_of(reasons, r_dim)
    assert rsn, "59d: the reasons file holds no block with the dimension reason text"
    waived = {"waived: " + x for x in ref_strings(w, reasons, rsn)}
    assert has_string(m, waived), "59d: no string of the manifest equals one of %s" % sorted(waived)
    assert any(isinstance(s, str) and s in waived and WAIVED_RE.fullmatch(s) for s in strings_of(m)), "59d: the waived string does not fit the waived: <sha256> <location>#RSN-NN form"
    leaked = nonce_hits(manifest_raw(w), [x for t in (r_park, r_cfl, r_dim) for x in t.split()])
    assert not leaked, "59d: the manifest holds reason text words: %r" % (leaked[:5],)


# 59e: no test here: the forbidden-key scan of the manifest (no key l4, l5, test or pass_fail) is C-DDS-33 row 33b.


def test_c_dds_59f_every_design_doc_is_listed_with_its_path_and_sha256(world):
    """@claim C-DDS-59  row 59f (G7 with a second design doc docs/design/notes.md, one nonce line, no element heading, written before G3):
    the manifest holds that doc's path and sha256 and those of acme-design.md."""
    w0 = world()
    note = w0.phrase(6) + "\n"
    w = w0.build("g7", docs={"docs/design/notes.md": note})
    assert w.read("docs/design/notes.md") == note.encode(), "59f: test bug: notes.md changed after it was written"
    m = manifest_of(w)
    for rel in ("docs/design/notes.md", "docs/design/%s-design.md" % w.slug):
        assert holds(m, rel), "59f: the manifest does not hold the path %s" % rel
        assert holds(m, shaf(w.path(rel))), "59f: the manifest does not hold the sha256 of %s" % rel
    assert not nonce_hits(manifest_raw(w), note.split()), "59f: the manifest holds the words of notes.md"


def test_c_dds_59g_two_elements_each_appear_once_and_no_other_element_does(world):
    """@claim C-DDS-59  row 59g (Two elements, G7): exactly one item of E-X-01 holds the test's hash for it, exactly one item of E-X-02 holds its hash,
    and no other element id appears in the file."""
    w = world().build("g7", two=True)
    m = manifest_of(w)
    for eid in ("E-X-01", "E-X-02"):
        h = w.doc_hash(eid)
        items = element_items(m, eid, h)
        assert len(items) == 1, "59g: %d item(s) of %s hold its block hash %s, wanted exactly 1" % (len(items), eid, h)
    seen = set(ELEMENT_ID_RE.findall(manifest_raw(w)))
    assert seen == {"E-X-01", "E-X-02"}, "59g: the manifest holds the element ids %s, wanted exactly E-X-01 and E-X-02" % sorted(seen)


def test_c_dds_59h_no_page_file_gives_a_null_page_and_the_index_is_listed(world):
    """@claim C-DDS-59  row 59h (G7, no page file): the manifest holds docs/design/sources/index.jsonl and its sha256, and a member whose key holds `page` carries JSON null."""
    w = world().build("g7")
    assert not w.exists(PAGE_REL), "59h: test bug: a page file exists"
    m = manifest_of(w)
    assert holds(m, INDEX_REL), "59h: the manifest does not hold the source index path %s" % INDEX_REL
    assert holds(m, shaf(w.path(INDEX_REL))), "59h: the manifest does not hold the sha256 of the source index"
    assert null_member_with_key(m, "page"), "59h: no member whose key holds `page` carries null: %r" % (m,)


def test_c_dds_59h_a_page_file_gives_its_path_and_the_hash_of_the_stripped_page(world):
    """@claim C-DDS-59  row 59h (layout copy, plain G, page flow, G6 then DC --handoff): the manifest holds docs/design/build-dashboard.html
    and the sha256 of the test's stripped page (the bytes between the two markers replaced by one newline); not [D]: the layout copy's invented starter stands in, and the real dashboard.py and starter are not used."""
    w = world(layout=True).build("g6", page=True)
    w.ok(w.dc("--handoff"), "59h DC --handoff in the page flow")
    page = w.read(PAGE_REL)
    ph = stripped_page_hash(page)
    assert ph is not None and ph != sha(page), "59h: test bug: the page holds no single marker pair, or its stripped hash equals its whole hash"
    m = manifest_of(w)
    assert holds(m, PAGE_REL), "59h: the manifest does not hold the page path %s" % PAGE_REL
    assert holds(m, ph), "59h: the manifest does not hold the sha256 of the stripped page %s" % ph
    assert not holds(m, sha(page)), "59h: the manifest holds the hash of the whole page, not the stripped one"


def test_c_dds_59i_a_withdrawn_element_is_gone_from_the_manifest_and_the_check_agrees(world):
    """@claim C-DDS-59  row 59i (plain G, two elements, after 56b's flow: bob's yes on the withdrawal): DC --handoff exits 0, no string or key of the manifest holds E-X-02,
    and DC --handoff --check exits 0."""
    w = world().build("g6", two=True)
    withdraw_flow(w)
    w.ok(w.rec("ann", "yes", "S-02#L9-10", element="E-X-02", packet="P-acme-02"), "59i ann yes on the withdrawal")
    w.ok(w.rec("bob", "yes", "S-03#L9-10", element="E-X-02", packet="P-acme-02"), "59i bob yes on the withdrawal")
    w.ok(w.dc("--signoff"), "59i DC --signoff after the withdrawal")
    w.ok(w.dc("--handoff"), "59i DC --handoff")
    m = manifest_of(w)
    assert not holds(m, "E-X-02"), "59i: the manifest still holds E-X-02 after its signed withdrawal"
    assert type(m.get("version")) is int and m["version"] == 1, "59i: version is %r" % (m.get("version"),)
    assert len(element_items(m, "E-X-01", w.doc_hash("E-X-01"))) == 1, "59i: E-X-01 does not appear exactly once"
    w.ok(w.dc("--handoff", "--check"), "59i DC --handoff --check")


def confirm_members(v):
    """The value of every member, at any depth, whose key holds `confirm` (any case)."""
    return [x for n in iter_nodes(v) if isinstance(n, dict) for k, x in n.items() if isinstance(k, str) and "confirm" in k.lower()]


def without_confirm_members(v):
    """A deep copy of v with every member whose key holds `confirm` (any case) removed."""
    if isinstance(v, dict):
        return {k: without_confirm_members(x) for k, x in v.items() if not (isinstance(k, str) and "confirm" in k.lower())}
    if isinstance(v, list):
        return [without_confirm_members(x) for x in v]
    return v


def confirm_world(world, confirms2="ann"):
    """Plain G with two elements whose Confirms lines differ: E-X-01 cites D-X-01 (ann and bob) with `Confirms (draft): ann, bob`;
    E-X-02 cites D-X-02 (ann only) with `Confirms (draft): <confirms2>` (default ann), and bob signs for E-X-02 (`signs = ["E-X-02"]`), so bob holds a sign-off
    state on E-X-02 and no Confirms entry there.  Every required yes recorded on P-acme-01, then DC --signoff and DC --handoff."""
    w = world()
    w.g0()
    cfg = w.text(".truth/design-docs.toml")
    old = 'handle = "bob"\nrole = "lead"\nsigns = []'
    assert old in cfg, "test bug: the config holds no bob stakeholder block"
    w.write(".truth/design-docs.toml", cfg.replace(old, 'handle = "bob"\nrole = "lead"\nsigns = ["E-X-02"]'))
    w.g1()
    w.g2(d2=True)
    doc = w.element_block("E-X-01", "t", "D-X-01", "ann, bob") + "\n" + w.element_block("E-X-02", "u", "D-X-02", confirms2)
    w.write("docs/design/%s-design.md" % w.slug, doc)
    w.elements = ["E-X-01", "E-X-02"]
    for mode in ("sources", "register", "elements"):
        w.ok(w.dc("--only", mode), "DC --only %s (confirm world)" % mode)
    w.g4()
    w.g5()
    pid = "P-%s-01" % w.slug
    for el in w.elements:
        for h in ("ann", "bob"):
            w.ok(w.rec(h, "yes", element=el, packet=pid), "RV record %s %s (confirm world)" % (h, el))
    w.ok(w.dc("--signoff"), "DC --signoff (confirm world)")
    w.ok(w.dc("--handoff"), "DC --handoff (confirm world)")
    return w


def test_c_dds_59j_confirms_handles_and_sign_off_states_each_sit_at_their_own_key(world):
    """@claim C-DDS-59  row 59j (new; plain G, two elements, bob signs for E-X-02 only through `signs`): in the item of each element the members whose key holds `confirm`
    name exactly the handles of that element's draft Confirms line (E-X-01: ann and bob; E-X-02: ann and not bob), and outside those members the item holds, for each
    stakeholder that said yes, one state holding P-acme-01, yes and that reply's LOG line number and not the other handle's line number (E-X-02 holds a state for bob,
    who has no Confirms entry there).  A manifest with no Confirms member, or with a Confirms member that copies the sign-off list, fails."""
    w = confirm_world(world)
    m = manifest_of(w)
    pid = "P-%s-01" % w.slug
    want_confirms = {"E-X-01": {"ann", "bob"}, "E-X-02": {"ann"}}
    for el, want in want_confirms.items():
        item = element_item(m, el, w.doc_hash(el))
        members = confirm_members(item)
        assert members, "59j: the item of %s holds no member whose key holds confirm: %r" % (el, item)
        got = {h for h in ("ann", "bob", "own") if any(names_word(x, h) for x in members)}
        assert got == want, "59j: the Confirms members of %s name %s, the doc's Confirms line names %s: %r" % (el, sorted(got), sorted(want), members)
        pruned = without_confirm_members(item)
        lines = {}
        for h in ("ann", "bob"):
            hits = log_reply(w, h, "yes", pid, element=el)
            assert len(hits) == 1, "59j: test bug: LOG holds %d %s-yes reply lines for %s on %s" % (len(hits), h, el, pid)
            lines[h] = hits[0][0]
        assert lines["ann"] != lines["bob"], "59j: test bug: both replies sit at LOG line %d" % lines["ann"]
        for h, other in (("ann", "bob"), ("bob", "ann")):
            states = states_of(pruned, h, pid)
            assert states, "59j: outside its Confirms members the item of %s holds no state of %s with the packet id %s: %r" % (el, h, pid, pruned)
            for st in states:
                assert holds(st, "yes"), "59j: %s's state on %s does not hold yes: %r" % (h, el, st)
                assert holds(st, lines[h]), "59j: %s's state on %s does not hold its LOG line number %d: %r" % (h, el, lines[h], st)
                assert not holds(st, lines[other]), "59j: %s's state on %s holds %d, the other handle's LOG line: %r" % (h, el, lines[other], st)


def cut_ids(v, ids):
    """A deep copy of v without the members and list entries whose value is one of the objects in ids (found by identity)."""
    if isinstance(v, dict):
        return {k: cut_ids(x, ids) for k, x in v.items() if id(x) not in ids}
    if isinstance(v, list):
        return [cut_ids(x, ids) for x in v if id(x) not in ids]
    return v


def standing_handles(item, packet_id, handles=("ann", "bob", "own")):
    """The handles that stand alone (a string value, or a member key, equal to the handle) in an element item once every member whose key holds `confirm`
    and every sign-off state (an object holding the handle and the packet id) is cut away.  No key name of the people list is assumed."""
    pruned = without_confirm_members(item)
    cut = {id(st) for h in handles for st in states_of(pruned, h, packet_id)}
    pruned = cut_ids(pruned, cut)
    found = set()
    for n in iter_nodes(pruned):
        if isinstance(n, str) and n in handles:
            found.add(n)
        elif isinstance(n, dict):
            found |= {k for k in n if k in handles}
    return found


@pytest.mark.parametrize("confirms2,case", [("ann, bob", "subset"), ("ann", "equal")], ids=["subset", "equal"])
def test_c_dds_59k_the_people_of_an_element_are_exactly_its_concern_owners(world, confirms2, case):
    """@claim C-DDS-59  row 59k (new; plain G, two elements, as 59j): E-X-02 cites D-X-02, whose one concern CON-ann-01 belongs to ann.  With E-X-02's draft
    `Confirms (draft): ann, bob` (the concern owners are a strict subset of the Confirms handles) and, as the twin, `Confirms (draft): ann` (equal to the owners),
    the handles that stand alone in E-X-02's item (a string value or a member key equal to the handle), once every member whose key holds `confirm` and every
    sign-off state is cut away, are exactly the concern owners, ann: bob never stands there, and an item with no such handles fails.  E-X-01 (owners ann and bob)
    holds both.  The claim's `concern ids and handles` names no key, so the oracle reads no key name."""
    w = confirm_world(world, confirms2)
    m = manifest_of(w)
    pid = "P-%s-01" % w.slug
    item2 = element_item(m, "E-X-02", w.doc_hash("E-X-02"))
    members = confirm_members(item2)
    want_confirms = {"ann", "bob"} if case == "subset" else {"ann"}
    got_confirms = {h for h in ("ann", "bob", "own") if any(names_word(x, h) for x in members)}
    assert got_confirms == want_confirms, "59k: test bug: the Confirms members of E-X-02 name %s, wanted %s" % (sorted(got_confirms), sorted(want_confirms))
    assert holds(item2, "CON-ann-01") and not holds(item2, "CON-bob-01"), "59k: the item of E-X-02 does not hold exactly its concern CON-ann-01: %r" % (item2,)
    got = standing_handles(item2, pid)
    assert got == {"ann"}, "59k (%s): the handles standing in E-X-02's item outside its Confirms members and sign-off states are %s, the concern owners are ['ann']: %r" % (case, sorted(got), item2)
    item1 = element_item(m, "E-X-01", w.doc_hash("E-X-01"))
    got1 = standing_handles(item1, pid)
    assert got1 == {"ann", "bob"}, "59k: the handles standing in E-X-01's item are %s, the concern owners are ['ann', 'bob']: %r" % (sorted(got1), item1)


# =============================================================================================
# C-DDS-60  --handoff --check compares entry by entry and writes nothing; a second --handoff changes nothing
# =============================================================================================
def locate(root, target):
    """(container, key) with container[key] is target, found by identity; (None, None) when absent."""
    for n in iter_nodes(root):
        if isinstance(n, dict):
            for k, v in n.items():
                if v is target:
                    return n, k
        elif isinstance(n, list):
            for i, v in enumerate(n):
                if v is target:
                    return n, i
    return None, None


def swap_text(v, old, new):
    """A deep copy of v with old replaced by new in every string value and every key."""
    if isinstance(v, dict):
        return {(k.replace(old, new) if isinstance(k, str) else k): swap_text(x, old, new) for k, x in v.items()}
    if isinstance(v, list):
        return [swap_text(x, old, new) for x in v]
    if isinstance(v, str):
        return v.replace(old, new)
    return v


def element_item(m, eid, h):
    items = element_items(m, eid, h)
    assert len(items) == 1, "test bug: %d item(s) of %s hold %s" % (len(items), eid, h)
    return items[0]


def put_manifest(w, m):
    w.write(MANIFEST_REL % w.slug, json.dumps(m, indent=2) + "\n")


def failing_check(w, what, code, name):
    """Run DC --handoff --check on the edited state; the refusal triple, the finding `code` naming `name`, and the snapshot taken after the edit unchanged (row 60h)."""
    before = w.snap()
    r = w.dc("--handoff", "--check")
    a = w.refusal_triple(r, before, what)
    assert finding(a, code, name), "%s: no finding %s naming %s: %r" % (what, code, name, a)
    return a


def test_c_dds_60a_an_unchanged_g7_checks_clean_and_writes_nothing(world):
    """@claim C-DDS-60  row 60a (G7, nothing changed): DC --handoff --check exits 0 and the snapshot stays unchanged; "writes nothing" also covers a rewrite of the
    same bytes, so the manifest's modification time (set three seconds into the past before the call) must stay."""
    w = world().build("g7")
    mf = w.path(MANIFEST_REL % w.slug)
    past_ns = time.time_ns() - 3 * 10**9
    os.utime(mf, ns=(past_ns, past_ns))
    assert mf.stat().st_mtime_ns == past_ns, "test bug: the manifest's mtime did not take the past value"
    before = w.snap()
    w.ok(w.dc("--handoff", "--check"), "60a DC --handoff --check")
    same, why = w.same_snap(before)
    assert same, "60a: " + why
    assert mf.stat().st_mtime_ns == past_ns, "60a: the manifest's modification time moved, so DC --handoff --check rewrote the file"


def test_c_dds_60b_a_changed_design_doc_is_doc_changed_naming_the_doc(world):
    """@claim C-DDS-60  row 60b (G7): one line inserted before the first #### line of acme-design.md (outside every element block): exit 1 with doc_changed naming acme-design.md,
    the snapshot unchanged (row 60h); restoring the line is the twin and exits 0."""
    w = world().build("g7")
    rel = "docs/design/%s-design.md" % w.slug
    old = w.read(rel)
    h_before = w.doc_hash("E-X-01")
    line = w.phrase()
    new = (line + "\n").encode() + old
    w.write(rel, new)
    lines = new.decode().split("\n")
    assert lines[0] == line and next(i for i, ln in enumerate(lines) if ln.startswith("#### ")) == 1, "60b: test bug: the line is not the one before the first #### line"
    assert w.doc_hash("E-X-01") == h_before, "60b: test bug: the inserted line changed the block hash of E-X-01"
    failing_check(w, "60b (a line inserted before the first element)", "doc_changed", "%s-design.md" % w.slug)
    w.write(rel, old)
    w.ok(w.dc("--handoff", "--check"), "60b twin (the line removed)")


def test_c_dds_60c_an_element_item_the_docs_lack_is_element_unknown(world):
    """@claim C-DDS-60  row 60c (G7): an item for E-Z-99 added by hand to the manifest: exit 1 with element_unknown naming E-Z-99, the snapshot unchanged; the untouched file is the twin."""
    w = world().build("g7")
    good = w.read(MANIFEST_REL % w.slug)
    m = json.loads(good)
    item = element_item(m, "E-X-01", w.doc_hash("E-X-01"))
    container, key = locate(m, item)
    assert container is not None, "60c: test bug: no container found for the item of E-X-01"
    extra = swap_text(item, "E-X-01", "E-Z-99")
    if isinstance(container, list):
        container.append(extra)
    else:
        container["E-Z-99"] = extra
    assert holds(m, "E-Z-99"), "60c: test bug: the edit did not add E-Z-99"
    put_manifest(w, m)
    failing_check(w, "60c (E-Z-99 added by hand)", "element_unknown", "E-Z-99")
    w.write(MANIFEST_REL % w.slug, good)
    w.ok(w.dc("--handoff", "--check"), "60c twin (the untouched manifest)")


def test_c_dds_60d_a_deleted_element_item_is_element_missing(world):
    """@claim C-DDS-60  row 60d (Two elements, G7): E-X-02's item deleted from the manifest: exit 1 with element_missing naming E-X-02, the snapshot unchanged; the untouched file is the twin."""
    w = world().build("g7", two=True)
    good = w.read(MANIFEST_REL % w.slug)
    m = json.loads(good)
    item = element_item(m, "E-X-02", w.doc_hash("E-X-02"))
    container, key = locate(m, item)
    assert container is not None, "60d: test bug: no container found for the item of E-X-02"
    del container[key]
    assert not element_items(m, "E-X-02", w.doc_hash("E-X-02")), "60d: test bug: the item of E-X-02 is still there"
    put_manifest(w, m)
    failing_check(w, "60d (E-X-02's item deleted)", "element_missing", "E-X-02")
    w.write(MANIFEST_REL % w.slug, good)
    w.ok(w.dc("--handoff", "--check"), "60d twin (the untouched manifest)")


def test_c_dds_60e_a_changed_block_hash_is_field_differs(world):
    """@claim C-DDS-60  row 60e (G7): E-X-01's block hash in the manifest replaced by 64 zeros: exit 1 with field_differs naming E-X-01, the snapshot unchanged; the untouched file is the twin."""
    w = world().build("g7")
    good = w.read(MANIFEST_REL % w.slug)
    m = json.loads(good)
    h = w.doc_hash("E-X-01")
    item = element_item(m, "E-X-01", h)
    container, key = locate(m, item)
    assert container is not None, "60e: test bug: no container found for the item of E-X-01"
    container[key] = swap_text(item, h, "0" * 64)
    assert not holds(container[key], h) and holds(container[key], "0" * 64), "60e: test bug: the hash was not replaced"
    put_manifest(w, m)
    failing_check(w, "60e (E-X-01's block hash zeroed)", "field_differs", "E-X-01")
    w.write(MANIFEST_REL % w.slug, good)
    w.ok(w.dc("--handoff", "--check"), "60e twin (the untouched manifest)")


def test_c_dds_60f_an_absent_or_version_2_manifest_gets_the_usage_triple(world):
    """@claim C-DDS-60  row 60f (G7): the manifest file absent, and again with version 2: the usage triple each time, the snapshot unchanged; the untouched version-1 file is the twin and exits 0."""
    w = world().build("g7")
    rel = MANIFEST_REL % w.slug
    good = w.read(rel)
    w.ok(w.dc("--handoff", "--check"), "60f twin (the untouched version-1 file)")
    w.path(rel).unlink()
    before = w.snap()
    w.usage_triple(w.dc("--handoff", "--check"), before, "60f (manifest absent)")
    w.write(rel, good)
    w.ok(w.dc("--handoff", "--check"), "60f twin (the file restored)")
    m = json.loads(good)
    m["version"] = 2
    put_manifest(w, m)
    before = w.snap()
    w.usage_triple(w.dc("--handoff", "--check"), before, "60f (version 2)")
    w.write(rel, good)
    w.ok(w.dc("--handoff", "--check"), "60f twin (version 1 restored)")


def test_c_dds_60g_a_second_handoff_changes_not_one_byte(world):
    """@claim C-DDS-60  row 60g (G7): a second DC --handoff on unchanged inputs exits 0 and the manifest's bytes equal what they were (compared as bytes, not by the Answer)."""
    w = world().build("g7")
    rel = MANIFEST_REL % w.slug
    first = w.read(rel)
    assert first, "60g: test bug: the manifest is empty after G7"
    w.ok(w.dc("--handoff"), "60g second DC --handoff")
    assert w.read(rel) == first, "60g: the second DC --handoff changed the manifest's bytes"


# 60h: no test here: the snapshot checks sit inside failing_check and the usage triple calls above.


def test_c_dds_60i_a_page_byte_outside_the_markers_is_field_differs(world):
    """@claim C-DDS-60  row 60i (layout copy, page flow: G6 with page=True, then DC --handoff): one space appended after the page's last byte (outside both markers)
    gives exit 1 with field_differs naming docs/design/build-dashboard.html and the snapshot unchanged; restoring the page is the twin and exits 0.  Not [D]."""
    w = world(layout=True).build("g6", page=True)
    w.ok(w.dc("--handoff"), "60i DC --handoff in the page flow")
    good = w.read(PAGE_REL)
    bad = good + b" "
    assert outside_markers(bad) != outside_markers(good), "60i: test bug: the edit fell inside the markers"
    w.write(PAGE_REL, bad)
    failing_check(w, "60i (one byte appended outside the markers)", "field_differs", PAGE_REL)
    w.write(PAGE_REL, good)
    w.ok(w.dc("--handoff", "--check"), "60i twin (the page restored)")


def test_c_dds_60j_a_changed_source_index_is_field_differs_naming_the_index(world):
    """@claim C-DDS-60  row 60j (plain G7): one space inserted before the first newline of docs/design/sources/index.jsonl gives exit 1 with field_differs
    naming that path and the snapshot unchanged; restoring the bytes is the twin and exits 0.  Not [D]."""
    w = world().build("g7")
    good = w.read(INDEX_REL)
    assert b"\n" in good, "60j: test bug: the source index holds no line"
    nl = good.index(b"\n")
    w.write(INDEX_REL, good[:nl] + b" " + good[nl:])
    failing_check(w, "60j (a space before the first newline of the source index)", "field_differs", INDEX_REL)
    w.write(INDEX_REL, good)
    w.ok(w.dc("--handoff", "--check"), "60j twin (the index restored)")


def test_c_dds_60k_a_changed_dimension_record_file_or_sha256_is_field_differs(world):
    """@claim C-DDS-60  row 60k (new; plain G6 plus `CO dim require` and one `CO dim add`, a full DC, then DC --handoff): the manifest holds the dimensions file's path and
    its sha256; the sha256 in the manifest replaced by 64 zeros gives exit 1 with field_differs naming docs/decisions/acme-dimensions.jsonl and the snapshot unchanged,
    and the manifest restored is the twin and exits 0; then the dimension file's path in the manifest changed (a suffix appended) gives the same, and restoring is the twin.
    The slug part of the claim is not tested here."""
    w = world().build("g6")
    w.ok(w.co("dim", "require"), "60k CO dim require")
    w.ok(w.co("dim", "add", "--object", w.nonce.word(), "--property", w.nonce.word()), "60k CO dim add")
    w.dc()  # a full DC; its exit stays unread
    w.ok(w.dc("--handoff"), "60k DC --handoff")
    rel = MANIFEST_REL % w.slug
    dims = "docs/decisions/%s-dimensions.jsonl" % w.slug
    assert w.exists(dims), "60k: test bug: no dimensions file after CO dim add"
    dh = shaf(w.path(dims))
    good = w.read(rel)
    m = json.loads(good)
    assert holds(m, dims) and holds(m, dh), "60k: the manifest does not hold the dimension file %s with its sha256 %s" % (dims, dh)
    w.ok(w.dc("--handoff", "--check"), "60k twin (the untouched manifest)")
    put_manifest(w, swap_text(m, dh, "0" * 64))
    assert not holds(json.loads(w.read(rel)), dh), "60k: test bug: the sha256 was not replaced"
    failing_check(w, "60k (dimension record sha256 zeroed)", "field_differs", dims)
    w.write(rel, good)
    w.ok(w.dc("--handoff", "--check"), "60k twin (the manifest restored after the sha256 edit)")
    put_manifest(w, swap_text(m, dims, dims + ".x"))
    assert holds(json.loads(w.read(rel)), dims + ".x"), "60k: test bug: the file path was not changed"
    failing_check(w, "60k (dimension record file path changed)", "field_differs", dims)
    w.write(rel, good)
    w.ok(w.dc("--handoff", "--check"), "60k twin (the manifest restored after the file edit)")


HANDOFF_FINDINGS = ("doc_changed", "element_unknown", "element_missing", "field_differs")


def leaf_paths(v, path=()):
    """(path, value) of every JSON leaf (not a dict or list) in v; a path is a tuple of keys and list indexes."""
    if isinstance(v, dict):
        for k, x in v.items():
            yield from leaf_paths(x, path + (k,))
    elif isinstance(v, list):
        for i, x in enumerate(v):
            yield from leaf_paths(x, path + (i,))
    else:
        yield path, v


def leaf_changed(x):
    """A different leaf of the same kind where there is one: a flipped bool, a number plus one, a string with a suffix; null becomes a string."""
    if isinstance(x, bool):
        return not x
    if isinstance(x, (int, float)):
        return x + 1
    if isinstance(x, str):
        return x + "x"
    return "x"


def with_leaf(m, path, new):
    """A deep copy of m with the leaf at path replaced by new."""
    c = json.loads(json.dumps(m))
    node = c
    for k in path[:-1]:
        node = node[k]
    node[path[-1]] = new
    return c


def test_c_dds_60l_every_changed_manifest_leaf_except_version_is_a_finding(world):
    """@claim C-DDS-60  row 60l (new; plain G7; the list of fields is not closed, the check compares entry by entry): each leaf of the manifest changed one at a time
    except top-level `version` (that one gives the usage triple, row 60f) gives exit 1 with one of doc_changed, element_unknown, element_missing or field_differs and the
    snapshot unchanged; an unknown top-level field added by hand gives exit 1 with field_differs; the untouched file is the twin and exits 0 (before, after and between)."""
    w = world().build("g7")
    rel = MANIFEST_REL % w.slug
    good = w.read(rel)
    m = json.loads(good)
    w.ok(w.dc("--handoff", "--check"), "60l twin (the untouched manifest)")
    leaves = [(p, x) for p, x in leaf_paths(m) if p != ("version",)]
    assert len(leaves) >= 10, "60l: test bug: only %d leaves besides version in the manifest: %r" % (len(leaves), m)
    cases = [("an unknown top-level field", dict(m, zz_unlisted_field="x"), ("field_differs",))]
    cases += [("the leaf at %s (%r)" % ("/".join(map(str, p)), x), with_leaf(m, p, leaf_changed(x)), HANDOFF_FINDINGS) for p, x in leaves]
    faults = []
    for what, bad, codes in cases:
        assert bad != m, "60l: test bug: %s did not change the manifest" % what
        put_manifest(w, bad)
        before = w.snap()
        r = w.dc("--handoff", "--check")
        a = r.ans
        if r.rc != 1 or a is None or a.get("ok") is not False or a.get("exit") != 1:
            faults.append("%s: wanted exit 1 with an ok:false Answer: %s" % (what, r.brief()))
        elif not any(isinstance(f, dict) and f.get("code") in codes for f in a.get("findings") or []):
            faults.append("%s: no finding among %s: %r" % (what, list(codes), a.get("findings")))
        same, why = w.same_snap(before)
        if not same:
            faults.append("%s: %s" % (what, why))
        w.write(rel, good)
    assert not faults, "60l: %d of %d changes were not found:\n  %s" % (len(faults), len(cases), "\n  ".join(faults[:8]))
    w.ok(w.dc("--handoff", "--check"), "60l twin (the manifest restored)")


def rich_g7(world):
    """The state of row 59d: G6, then CON-ann-02 added and parked, an owner-decided conflict CFL-01 and a dimension waiver, a full DC, then DC --handoff.
    Returns the world; the conflict, the parked concern and the dimension each hold a reason reference in the manifest."""
    w = world().build("g6")
    w.ok(w.co("concern", "add", "--handle", "ann", "--value", "VAL-ann-01", "--cite", "S-02#L7-8", "--text", "What if " + w.phrase()), "rich G7 CO concern add (CON-ann-02)")
    w.ok(w.co("park", "--concern", "CON-ann-02", "--reason-text", w.phrase(), "--cite", "S-01#L7-8"), "rich G7 CO park CON-ann-02")
    w.ok(w.co("conflict", "add", "--kind", "value", "--entries", "VAL-ann-01,VAL-bob-01", "--protects", "VAL-ann-01=%s;VAL-bob-01=%s" % (w.phrase(), w.phrase()), "--title", "t"), "rich G7 CO conflict add (CFL-01)")
    w.ok(w.co("conflict", "act", "--id", "CFL-01", "--act", "value-wins", "--reason-text", w.phrase(), "--cite", "S-01#L7-8"), "rich G7 CO conflict act value-wins")
    w.ok(w.co("dim", "waive", "--reason-text", w.phrase(), "--cite", "S-01#L7-8"), "rich G7 CO dim waive")
    full = w.dc()
    w.ok(w.dc("--handoff"), "rich G7 DC --handoff (the full DC before it gave: %s)" % full.brief())
    return w


def test_c_dds_59l_an_unreadable_reason_reaches_the_manifest_as_null_never_as_raw_text(world):
    """@claim C-DDS-59  row 59l (new; the rich G7 of row 59d): a reason reference the docs cannot back is written to the manifest as JSON null, never as the raw text.
    The conflict's `reason:` line in the conflicts file replaced by the text `stale <nonce>` (no hash, no location), and the parked concern's `park` value in the
    cos-index file the same way; the manifest edited by hand to null for both reasons; DC --handoff --check then exits 0 (the docs read null for both).  The unedited
    manifest, still holding the two good references, is the red twin: exit 1 with field_differs naming the member.  The test goes through --check because the sign-off
    gate refuses to write a manifest over a bad reason (row 59d writes the good references)."""
    w = rich_g7(world)
    rel = MANIFEST_REL % w.slug
    good = w.read(rel)
    m = json.loads(good)
    w.ok(w.dc("--handoff", "--check"), "59l twin (the rich manifest, untouched docs)")
    cfl_rel = "docs/decisions/%s-conflicts.md" % w.slug
    idx_rel = "docs/decisions/%s-cos-index.jsonl" % w.slug
    cfl_old = w.text(cfl_rel)
    idx_old = w.text(idx_rel)
    raw_cfl, raw_park = "stale " + w.nonce.word(), "stale " + w.nonce.word()
    # the conflicts file: the reason line of CFL-01 swapped for raw text
    lines = cfl_old.split("\n")
    at = [i for i, ln in enumerate(lines) if ln.startswith("reason:")]
    assert len(at) == 1, "59l: test bug: %d reason: line(s) in the conflicts file: %r" % (len(at), cfl_old)
    lines[at[0]] = "reason: " + raw_cfl
    w.write(cfl_rel, "\n".join(lines))
    # the cos-index file: the park value of CON-ann-02 swapped for raw text
    out, hit = [], 0
    for ln in idx_old.split("\n"):
        o = json.loads(ln) if ln.strip() else None
        if isinstance(o, dict) and o.get("id") == "CON-ann-02" and "park" in o:
            o["park"] = raw_park
            hit += 1
            ln = json.dumps(o)
        out.append(ln)
    assert hit == 1, "59l: test bug: %d park line(s) of CON-ann-02 in the cos-index file: %r" % (hit, idx_old)
    w.write(idx_rel, "\n".join(out))
    # the red twin: the manifest still holds the good references
    before = w.snap()
    r = w.dc("--handoff", "--check")
    a = w.refusal_triple(r, before, "59l red twin (good references in the manifest, raw text in the docs)")
    assert finding(a, "field_differs", "conflicts") and finding(a, "field_differs", "parked"), "59l red twin: no field_differs naming conflicts and parked: %r" % (a,)
    # the manifest the docs now read: null for both reasons
    n = json.loads(good)
    cs = [c for c in n["conflicts"] if isinstance(c, dict) and c.get("id") == "CFL-01"]
    ps = [p for p in n["parked"] if isinstance(p, dict) and p.get("id") == "CON-ann-02"]
    assert len(cs) == 1 and len(ps) == 1 and cs[0].get("reason") and ps[0].get("reason"), "59l: test bug: the rich manifest holds no reason for CFL-01 and CON-ann-02: %r" % (m,)
    cs[0]["reason"], ps[0]["reason"] = None, None
    put_manifest(w, n)
    assert raw_cfl not in w.text(rel) and raw_park not in w.text(rel), "59l: test bug: the edited manifest holds the raw text"
    w.ok(w.dc("--handoff", "--check"), "59l DC --handoff --check (the docs hold raw reasons, the manifest holds null for both)")
    # and a manifest that copies the raw text is not the docs' reading
    c = json.loads(json.dumps(n))
    [x for x in c["conflicts"] if x.get("id") == "CFL-01"][0]["reason"] = raw_cfl
    put_manifest(w, c)
    failing_check(w, "59l (the manifest copies the raw conflict reason)", "field_differs", "conflicts")
    w.write(rel, good)
    w.write(cfl_rel, cfl_old)
    w.write(idx_rel, idx_old)
    w.ok(w.dc("--handoff", "--check"), "59l twin (docs and manifest restored)")


def test_c_dds_60m_every_changed_conflict_parked_and_dimension_leaf_is_a_finding(world):
    """@claim C-DDS-60  row 60m (new; the rich G7 of row 59d, so the conflicts, parked and dimensions members hold entries): each leaf under the manifest's
    `conflicts`, `parked`, `dimensions` and `decisions` members changed one at a time gives exit 1 with field_differs naming that member and the snapshot unchanged;
    the untouched file is the twin and exits 0 (before and after).  Row 60l runs a plain G7, where conflicts and parked are empty lists and dimensions is null,
    so it cannot see a check that skips one of them."""
    w = rich_g7(world)
    rel = MANIFEST_REL % w.slug
    good = w.read(rel)
    m = json.loads(good)
    w.ok(w.dc("--handoff", "--check"), "60m twin (the untouched rich manifest)")
    members = ("conflicts", "parked", "dimensions", "decisions")
    cases = []
    for member in members:
        mine = [(p, x) for p, x in leaf_paths(m) if p and p[0] == member]
        floor = 3 if member == "dimensions" else 2
        assert len(mine) >= floor, "60m: test bug: only %d leaf(s) under %s in the rich manifest: %r" % (len(mine), member, m.get(member))
        cases += [(member, "the leaf at %s (%r)" % ("/".join(map(str, p)), x), with_leaf(m, p, leaf_changed(x))) for p, x in mine]
    faults = []
    for member, what, bad in cases:
        assert bad != m, "60m: test bug: %s did not change the manifest" % what
        put_manifest(w, bad)
        before = w.snap()
        r = w.dc("--handoff", "--check")
        a = r.ans
        if r.rc != 1 or a is None or a.get("ok") is not False or a.get("exit") != 1:
            faults.append("%s: wanted exit 1 with an ok:false Answer: %s" % (what, r.brief()))
        elif not finding(a, "field_differs", member):
            faults.append("%s: no field_differs naming %s: %r" % (what, member, a.get("findings")))
        same, why = w.same_snap(before)
        if not same:
            faults.append("%s: %s" % (what, why))
        w.write(rel, good)
    assert not faults, "60m: %d of %d changes were not found:\n  %s" % (len(faults), len(cases), "\n  ".join(faults[:8]))
    w.ok(w.dc("--handoff", "--check"), "60m twin (the manifest restored)")


@pytest.mark.parametrize("command", ["reopen-scan", "dc-signoff"])
def test_c_dds_55k_a_reopen_names_the_latest_packet_that_held_the_element(world, command):
    """@claim C-DDS-55  row 55k (new; L, one fresh world per command): the block changes against the LATEST packet that held it, not the first.
    Both yes on P-acme-01, an edit, a reopen-scan, round 2 and P-acme-02 (it holds the edited block), both yes on P-acme-02, then a second edit: the one new
    reopen LOG line (written by RV reopen-scan, or by DC --signoff in the other run) holds old_hash equal to the hash P-acme-02 carries (the first edit's block),
    not the hash P-acme-01 carries, and new_hash equal to the second edit's block."""
    w, h_old, h_new = edited_g6(world)
    w.ok(w.rv("reopen-scan"), "55k first RV reopen-scan")
    w.next_round(2, only=["E-X-01"])
    w.ok(w.rv("release"), "55k release (P-acme-02)")
    assert w.packet_path(2).exists(), "55k: no acme-p02.json"
    w.ok(w.rec("ann", "yes", "S-02#L7-8", packet="P-acme-02"), "55k ann yes on P-acme-02")
    w.ok(w.rec("bob", "yes", "S-03#L7-8", packet="P-acme-02"), "55k bob yes on P-acme-02")
    w.ok(w.dc("--signoff"), "55k DC --signoff after both yes on P-acme-02")
    assert h_old != h_new, "55k: test bug: the first edit left the hash alone"
    n_sign, n_log = len(w.ledger_rows("signoff")), len(w.log_lines())
    old2, new2 = w.edit_doc("E-X-01", "Why this one")
    h_new2 = element_hash(new2.decode(), "E-X-01")
    assert len({h_old, h_new, h_new2}) == 3, "55k: test bug: the three block hashes are not three different values"
    if command == "reopen-scan":
        w.ok(w.rv("reopen-scan"), "55k second RV reopen-scan")
    else:
        r = w.dc("--signoff")
        assert r.rc == 1, "55k: DC --signoff after the second edit wanted exit 1: %s" % r.brief()
    assert_one_reopen(w, h_new, h_new2, n_sign, n_log, "55k " + command)
