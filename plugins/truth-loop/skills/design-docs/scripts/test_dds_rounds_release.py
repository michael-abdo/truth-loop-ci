"""Tests for claims C-DDS-44 to C-DDS-51: the rounds-release doc lane, in one file.

Claims and rows
  C-DDS-44  ready cuts a mark only at full coverage, at the hashes now on disk   rows 44a to 44i
  C-DDS-45  the owner loop stops on four rules and never forwards                rows 45a to 45h
  C-DDS-46  page init copies the starter once; page set splices the region       rows 46a to 46g
  C-DDS-47  the lint: advice in rounds, a block at release, null without a script rows 47a to 47d
  C-DDS-48  the release gate: five fresh groups, a current mark, a passing lint  rows 48a to 48f
  C-DDS-49  the packet: frozen by hash, one entry per element                    rows 49a to 49e
  C-DDS-50  one file per stakeholder plus a draft note, nothing sent             rows 50a to 50h
  C-DDS-51  element self-links before any packet file                            rows 51a to 51d, plus one live case (B_o)
Rows of other claims appear as "row 43e", with no id: this file names only the ids above.

How the tests work
  * The design-docs skill names five scripts: source_pin.py, design_cos.py, design_check.py, design_round.py
    and design_review.py. Each test runs them as `python3 -I <script>` subprocesses on a temp git repo. The
    tests import none of them. None of the five exists when this file lands, so every row test fails.
  * Each test builds the state its row names (G0 to G6 of the claims doc, section 0.2) through the real CLIs.
    Speed: each stage runs its scripts once per pytest run for a given start state and is kept as a template;
    every later test restores its own private copy of that repo (see _Stages), so no test sees another test's
    writes. A template state draws its nonce words once per run.
    The test computes every expected byte itself: sha256 of a design block, of the stripped page, of the index
    and of the round file; the words of a private file; the argv of a gate or link call (R17). It never reads
    an expected value from the code under test.
  * Fakes sit only at the system boundary: a gate driver stub (44e), a lint spy (47a, 47d), a ledger link stub
    and spy (51b to 51d), an audit wrapper that logs every socket event (50g). The rest runs real: the real
    gate_phase.py driver (44c, 44d, 48e), the real ledger.py (51a and the B_o case), the real dashboard.py (47b).
  * Variants. L: `ledger = true` with byte copies of the real pipeline scripts under pipe/. D: L plus the real
    dashboard.py. Layout copy: a temp folder with byte copies of the five scripts and an invented starter
    page (the picture rows 46a to 46g and the page rows 47a, 47c and 50a).
  * A row that cannot run fails with its reason. Nothing skips. No test retries a row to green.
  * Picture questions have no element id, so a picture-grader call names two inputs: the answer id and the
    question id (A-rNN-II, Q-rNN-II).

Evidence floor (claims doc, section 0.4)
  E3 for every claim. E4 (ledger read back through ledger.py) for 44, 45, 48 and 51, in variant L.
  E2 (audit log) for 50.

Known-bad evidence (R6, R18)
  fixtures/known-bad/<claim id>.<lane>.json, one per claim; lane rounds-release for 44 to 51.
  Each case holds a row's setup, what the row reads today, one good observation and the known-bad
  observations (B_f) that must read red. The B_f test of each claim feeds them to the same judge functions
  the row tests use and demands good = green, every bad = red. C-DDS-51 also names one live case (B_o):
  the real ledger.py refuses a link to a decision and accepts the element twin.
  Each fixture lists the mutants of its claim: one planted fault per Violation way, a null-target run
  (each script replaced by a stub that exits 0 and prints {"ok": true}) and a null-oracle run.

Green today, on purpose
  The eight B_f tests and the B_o test. They run no design-docs script: they read stored observations
  or the real ledger.py, and they prove the judges can say NO.

Hooks for a throwaway proof (a mutation or reference run, never part of the repo)
  DDS_SCRIPTS_DIR  folder that holds the five scripts (default: this file's folder)
  DDS_PIPE_SRC     pipeline skill folder to copy pipe/ from (default: skills/pipeline)

Claims map. The header of the claims doc lists this file, test_dds_rounds_release.py, as the one test file of the
rounds-release lane.

Run, from the plugin root:
  nice -n 19 python3 -m pytest -q skills/design-docs/scripts/test_dds_rounds_release.py -p no:cacheprovider
"""
from __future__ import annotations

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

import dds_pycmirror

HERE = Path(__file__).resolve().parent
PLUGIN = HERE.parents[2]
# Test-only hooks: point the suite at another scripts folder or pipeline folder (a throwaway
# fake skill for the mutation proof). Default: the real skill beside this file and the real pipeline skill.
SCRIPTS = Path(os.environ.get("DDS_SCRIPTS_DIR") or HERE)
SPAWN = dds_pycmirror.spawn_dir(SCRIPTS)   # compiled mirror of the five scripts when SCRIPTS is this folder, else SCRIPTS itself
PIPE_SRC = Path(os.environ.get("DDS_PIPE_SRC") or (PLUGIN / "skills" / "pipeline"))
FIXTURES = PLUGIN / "fixtures" / "known-bad"

NAMES = {"sp": "source_pin.py", "co": "design_cos.py", "dc": "design_check.py",
         "ro": "design_round.py", "rv": "design_review.py"}
SLUG = "acme"
DOC_REL = "docs/design/acme-design.md"
IDX_REL = "docs/design/sources/index.jsonl"
MARK_REL = "docs/design/rounds/acme-ready.json"
PAGE_REL = "docs/design/build-dashboard.html"
RESULT_REL = ".truth/design-checks/acme.json"
REVIEW_REL = "docs/design/review"
STAKE_REL = ".truth/design-review"
BEGIN = b"<!-- build-dashboard:data:begin -->"
END = b"<!-- build-dashboard:data:end -->"


# ----------------------------------------------------------------------------- small utilities
def put(path, data):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(data if isinstance(data, bytes) else data.encode("utf-8"))


def sha_b(b):
    return hashlib.sha256(b).hexdigest()


def sha_f(path):
    return sha_b(Path(path).read_bytes())


def jread(path):
    return json.loads(Path(path).read_text("utf-8"))


def words_of(text):
    return re.findall(r"[^\W_]+", text.casefold())


class Nonce:
    """Words of 10 random lowercase letters, fresh for every test run and never repeated."""
    _used: set = set()

    def __init__(self):
        self.rng = random.SystemRandom()

    def word(self):
        while True:
            w = "".join(self.rng.choice(string.ascii_lowercase) for _ in range(10))
            if w not in Nonce._used:
                Nonce._used.add(w)
                return w

    def words(self, k):
        return " ".join(self.word() for _ in range(k))

    def phrase(self):
        return self.words(4)

    def file(self):
        return "\n".join(self.words(12) for _ in range(10)) + "\n"


# ----------------------------------------------------------------------------- JSON readers (spec words)
def walk(o):
    yield o
    if isinstance(o, dict):
        for v in o.values():
            yield from walk(v)
    elif isinstance(o, list):
        for v in o:
            yield from walk(v)


def names(o, y):
    """The Answer names y: y is a substring of some string value at any depth."""
    return any(isinstance(x, str) and y in x for x in walk(o))


def holds_text(o, y):
    """Holds a text: some key or string value at any depth contains y."""
    for x in walk(o):
        if isinstance(x, dict) and any(y in k for k in x):
            return True
        if isinstance(x, str) and y in x:
            return True
    return False


def holds_num(o, n):
    """Holds a number: a number value equals n (bool is no number) or a string equals n's text or L<n>."""
    for x in walk(o):
        if isinstance(x, bool):
            continue
        if isinstance(x, (int, float)) and x == n:
            return True
        if isinstance(x, str) and x in (str(n), "L%d" % n):
            return True
    return False


def holds_round(o, n):
    """Holds a round: a key with round in its name whose value is n (bool is no number), or its text, L, r or zero-padded form."""
    forms = (n, str(n), "L%d" % n, "%02d" % n, "r%02d" % n)
    for x in walk(o):
        if isinstance(x, dict):
            for k, v in x.items():
                if "round" in k and isinstance(v, (int, str)) and not isinstance(v, bool) and v in forms:
                    return True
    return False


def items_of(o, ident):
    """Items of an id: an object with a member whose value is the id, or the value of a member keyed by it."""
    out = []
    for x in walk(o):
        if isinstance(x, dict):
            if any(v == ident for v in x.values()):
                out.append(x)
            if ident in x:
                out.append(x[ident])
    return out


def has_str(o, s):
    return any(isinstance(x, str) and x == s for x in walk(o))


def finding(ans, code, y):
    for f in (ans or {}).get("findings", []) or []:
        if f.get("code") == code and any(y in str(f.get(k, "")) for k in ("file", "id", "detail")):
            return True
    return False


# ----------------------------------------------------------------------------- running the scripts
class Res:
    def __init__(self, cp, argv):
        self.rc, self.out, self.err, self.argv = cp.returncode, cp.stdout, cp.stderr, argv
        self.answer = None
        lines = [x for x in self.out.splitlines() if x.strip()]
        if len(lines) == 1:
            try:
                self.answer = json.loads(lines[0])
            except ValueError:
                self.answer = None

    def brief(self):
        return "rc %s out %r err %r" % (self.rc, self.out[:240], self.err[:400])


def run(who, repo, *args, slug=SLUG, scripts=None, wrapper=None, timeout=120, cwd=None):
    base = Path(scripts or SCRIPTS)
    if wrapper and base == SPAWN:
        base = SCRIPTS                      # an audit-wrapped run keeps the real file (runpy.run_path)
    script = base / NAMES[who]
    argv = [sys.executable, "-I", "-S"]
    if wrapper:
        argv.append(str(wrapper))
    argv += [str(script), "--repo", str(repo)]
    if who != "sp" and slug:
        argv += ["--slug", slug]
    argv += [str(a) for a in args]
    env = dict(os.environ, PYTHONDONTWRITEBYTECODE="1")
    cp = subprocess.run(argv, cwd=cwd, capture_output=True, text=True, errors="replace", timeout=timeout, env=env)
    return Res(cp, argv)


def snap(root):
    """Snapshot: sha256 of every file under root outside .git/ (and interpreter caches), plus the folders."""
    files, dirs = {}, set()
    for dp, dn, fn in os.walk(root):
        dn[:] = [d for d in dn if d not in (".git", "__pycache__")]
        for d in dn:
            dirs.add(os.path.relpath(os.path.join(dp, d), root))
        for f in fn:
            if f.endswith(".pyc"):
                continue
            p = os.path.join(dp, f)
            files[os.path.relpath(p, root)] = sha_f(p)
    return files, dirs


class P(str):
    """Marks an argv item that is R or a path under R (compared by realpath)."""


class ENDS(str):
    """Marks an argv item the row words as 'a path ending X': the logged item only has to end with X."""


class PY(str):
    """Marks the item the row words as 'a Python executable': its file name starts with python."""


def argv_equal(got, want, root):
    if len(got) != len(want):
        return False
    for g, w in zip(got, want):
        if isinstance(w, PY):
            ok = os.path.basename(g).lower().startswith("python")
        elif isinstance(w, ENDS):
            ok = g.endswith(str(w))
        elif isinstance(w, P):
            gp = g if os.path.isabs(g) else os.path.join(root, g)
            wp = w if os.path.isabs(w) else os.path.join(root, w)
            ok = g == w or os.path.realpath(gp) == os.path.realpath(wp)
        else:
            ok = g == w
        if not ok:
            return False
    return True


def after_script(entry):
    """A spy log entry's argv holds what follows the script path already (the spy logs sys.argv[1:])."""
    return entry["argv"]


def block_lines(text, bid):
    """Element block: the heading line up to the line before the next heading (level 1 to 4), trailing blanks dropped."""
    lines, out, on, fence = text.split("\n"), [], False, False
    for ln in lines:
        if ln.startswith("```"):
            fence = not fence
        if on and not fence and re.match(r"^#{1,4}\s", ln):
            break
        if not on and re.match(r"^####\s+" + re.escape(bid) + r"\b", ln):
            on = True
        if on:
            out.append(ln)
    while out and not out[-1].strip():
        out.pop()
    return out


def block_hash(path, bid):
    return sha_b("\n".join(block_lines(Path(path).read_text("utf-8"), bid)).encode("utf-8"))


def strip_page(b):
    assert b.count(BEGIN) == 1 and b.count(END) == 1, "page needs exactly one marker pair"
    i = b.index(BEGIN) + len(BEGIN)
    return b[:i] + b"\n" + b[b.index(END):]


def page_hash(path):
    p = Path(path)
    return sha_b(strip_page(p.read_bytes())) if p.exists() else None


def region(b):
    return b[b.index(BEGIN) + len(BEGIN): b.index(END)]


def starter_bytes(label=False, tag="x"):
    rect = '<rect data-element="E-X-01" data-phase="design-signoff"%s/>' % (' data-label="a"' if label else "")
    return ("<!doctype html>\n<!-- starter " + tag + " -->\n<html><body>\n" + BEGIN.decode() + "\n"
            '<script type="application/json" id="build-data">{}</script>\n' + END.decode() + "\n"
            '<svg id="p1">' + rect + "</svg>\n</body></html>\n").encode()


def make_layout(base, name, starter):
    """Layout copy: byte copies of the five scripts, SKILL.md one level up, an invented starter page."""
    lay = Path(base) / name
    sd = lay / "skills" / "design-docs" / "scripts"
    sd.mkdir(parents=True)
    for fn in NAMES.values():
        src = SCRIPTS / fn
        assert src.is_file(), "script %s does not exist yet" % fn
        shutil.copyfile(src, sd / fn)
    md = SCRIPTS.parent / "SKILL.md"
    if md.is_file():
        shutil.copyfile(md, sd.parent / "SKILL.md")
    if starter is not None:
        put(lay / "skills" / "pipeline" / "templates" / "build-dashboard.html", starter)
    return sd


# ----------------------------------------------------------------------------- spies, stubs, wrapper (spec section 0.3)
SPY_SRC = '''import importlib.util, json, os, subprocess, sys
REAL = @REAL@
LOG = @LOG@
STUB = @STUB@
if __name__ != "__main__":
    _s = importlib.util.spec_from_file_location("_real_" + os.path.basename(REAL)[:-3], REAL)
    _m = importlib.util.module_from_spec(_s)
    _s.loader.exec_module(_m)
    globals().update({k: v for k, v in vars(_m).items() if not k.startswith("__")})
else:
    a = sys.argv[1:]
    rec = {"argv": a, "cwd": os.getcwd(), "isolated": sys.flags.isolated}
    if "--repo" in a:
        r = a[a.index("--repo") + 1]
        def ls(p):
            return sorted(os.listdir(os.path.join(r, p))) if os.path.isdir(os.path.join(r, p)) else []
        rec["review"] = ls("docs/design/review")
        rec["stake"] = ls(".truth/design-review")
    with open(LOG, "a") as f:
        f.write(json.dumps(rec) + "\\n")
    if STUB and STUB["when"] in a:
        sys.exit(STUB["exit"])
    sys.exit(subprocess.run([sys.executable, REAL] + a).returncode)
'''

GATE_STUB_SRC = "import sys\nsys.exit(@CODE@)\n"

DASH_SPY_SRC = '''import json, sys
SET = @SET@
LOG = @LOG@
a = sys.argv[1:]
with open(LOG, "a") as f:
    f.write(json.dumps({"argv": a}) + "\\n")
s = json.load(open(SET))
page = a[a.index("--page") + 1] if "--page" in a else ""
if "--lint" in a:
    code = s.get("lint_exit", 0)
    n = s.get("faults", code)
    print(json.dumps({"ok": code == 0, "page": page, "faults": n}))
    for i in range(n):
        sys.stderr.write("fault %d\\n" % i)
else:
    code = s.get("check_exit" if "--check" in a else "slug_exit", 0)
    print(json.dumps({"ok": code == 0, "out": page, "changed": False}))
sys.exit(code)
'''

WRAPPER_SRC = '''import json, runpy, sys
fh = open(@LOG@, "a", buffering=1)
def hook(ev, args):
    if ev in ("open", "import", "subprocess.Popen") or ev.startswith("socket."):
        fh.write(json.dumps([ev, repr(args)[:300]]) + "\\n")
sys.addaudithook(hook)
script = sys.argv[1]
sys.argv = [script] + sys.argv[2:]
runpy.run_path(script, run_name="__main__")
'''


def fill(src, **kw):
    for k, v in kw.items():
        src = src.replace("@%s@" % k, v if isinstance(v, str) and k == "CODE" else repr(v))
    return src


def read_log(path):
    p = Path(path)
    return [json.loads(x) for x in p.read_text().splitlines() if x.strip()] if p.exists() else []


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


_stage = _Stages(base=lambda rig: rig.base, root=lambda rig: rig.R, skip=("n",))


# ----------------------------------------------------------------------------- the scratch repo (spec section 0.2)
def outside_any_repo(folder):
    """Claims doc section 0.2: each test builds its own repo in a temp folder outside any git repo."""
    p = subprocess.run(["git", "-C", str(folder), "rev-parse", "--git-dir"], capture_output=True, text=True)
    assert p.returncode != 0, ("%s sits inside a git repo: claims 0.2 builds each scratch repo outside any repo "
                               "(run pytest with --basetemp outside every repo)" % folder)


class Rig:
    def __init__(self, tmp, *, ledger=False, top=(), bob_signs=(), layout=None):
        self.base = Path(tmp)
        self.R = self.base / "r"
        self.work = self.base / "work"
        self.logs = self.base / "logs"
        self.work.mkdir(parents=True, exist_ok=True)
        self.logs.mkdir(parents=True, exist_ok=True)
        self.n = Nonce()
        self.ledger = ledger
        self.top = list(top) + (["ledger = true", 'pipeline_scripts = "pipe"'] if ledger else [])
        self.bob_signs = list(bob_signs)
        self.scripts = SPAWN
        self.layout = layout
        self.starter = None
        if layout:
            if layout == "real":
                src = PIPE_SRC / "templates" / "build-dashboard.html"
                assert src.is_file(), "the plugin starter page does not exist yet"
                self.starter = src.read_bytes()
            else:
                self.starter = starter_bytes(layout == "label", self.n.word())
            self.scripts = make_layout(self.base, "lay", self.starter)
        self.qi, self.ci, self.el, self.t = {}, {}, {}, {}
        self.pics = ["p1"]
        self.realpipe = self.base / "realpipe"
        self.g0()

    # ---- running
    def r(self, who, *args, **kw):
        kw.setdefault("scripts", self.scripts)
        kw.setdefault("cwd", self.work)
        return run(who, self.R, *args, **kw)

    def ok(self, who, *args, **kw):
        res = self.r(who, *args, **kw)
        assert res.rc == 0, "%s %s: %s" % (who, " ".join(map(str, args)), res.brief())
        return res

    def dc(self, *args, expect=None):
        res = self.r("dc", *args)
        if expect is not None:
            assert res.rc == expect, "dc %s: %s" % (" ".join(args), res.brief())
        return res

    def snap(self):
        return snap(self.R)

    def p(self, rel):
        return self.R / rel

    def rf(self, n):
        return self.R / ("docs/design/rounds/acme-r%02d.json" % n)

    # ---- G0
    def cfg_text(self):
        top = ['schema = "truth-design-docs/1"', 'read_tools = ["reader-a"]', 'public_locators = ["pub:*"]',
               'private_models = ["m1", "m3"]'] + self.top
        body = '[roots]\npub = "public"\nnotes = "notes"\n[owner]\nhandle = "own"\n'
        for h, signs in (("ann", []), ("bob", self.bob_signs)):
            body += '[[stakeholders]]\nhandle = "%s"\nrole = "lead"\nsigns = %s\nchannel = "desk"\n' % (h, json.dumps(signs))
        return "\n".join(top) + "\n" + body

    def g0(self):
        """The folder check and realpipe/ (outside R) run per test; the repo itself comes from _g0_repo."""
        outside_any_repo(self.base)
        if self.ledger:
            self.realpipe.mkdir()
            for f in sorted((PIPE_SRC / "scripts").glob("*.py")):
                if not f.name.startswith("test_"):
                    shutil.copyfile(f, self.realpipe / f.name)
        self._g0_repo()

    @_stage
    def _g0_repo(self):
        R = self.R
        R.mkdir(parents=True)
        for c in (["git", "init", "-q"], ["git", "config", "user.name", "Tester"], ["git", "config", "user.email", "t@example.invalid"]):
            subprocess.run(c, cwd=R, check=True, capture_output=True)
        for rel in ("notes/ann.txt", "notes/bob.txt", "public/a.txt"):
            put(R / rel, self.n.file())
        put(R / ".truth/design-docs.toml", self.cfg_text())
        if self.ledger:
            (R / "pipe").mkdir()
            for f in sorted((PIPE_SRC / "scripts").glob("*.py")):
                if f.name.startswith("test_"):
                    continue
                if f.name != "dashboard.py" or self.layout == "real":
                    shutil.copyfile(f, R / "pipe" / f.name)

    # ---- G1
    def pin(self, kind, locator, content, ext, model, tool=None):
        res = self.ok("sp", "next-id")
        assert res.answer and "id" in res.answer, "next-id answer: %s" % res.brief()
        sid = res.answer["id"]
        rel = ".truth/sources/%s.%s" % (sid, ext)
        put(self.R / rel, content)
        args = ["add", "--id", sid, "--kind", kind, "--locator", locator, "--file", rel, "--model", model]
        if tool:
            args += ["--tool", tool]
        self.ok("sp", *args)
        return sid

    @_stage
    def g1(self, s05=False):
        R = self.R
        assert self.pin("session", "session:own-01", self.n.file(), "md", "m1") == "S-01"
        assert self.pin("transcript", "notes:ann.txt", (R / "notes/ann.txt").read_bytes(), "txt", "m1") == "S-02"
        assert self.pin("transcript", "notes:bob.txt", (R / "notes/bob.txt").read_bytes(), "txt", "m1") == "S-03"
        assert self.pin("system", "pub:a.txt", (R / "public/a.txt").read_bytes(), "txt", "m2", tool="reader-a") == "S-04"
        if s05:
            assert self.pin("session", "session:ann-01", self.n.file(), "md", "m1") == "S-05"
        self.dc("--only", "sources", expect=0)

    # ---- G2
    @_stage
    def g2(self, confirmed=False):
        """G2; `confirmed` adds the ann and bob values --status confirmed with their transcript cites (row 50c twin)."""
        n, t = self.n, self.t
        self.ok("co", "open")
        sv = "confirmed" if confirmed else None
        for h, cite, status in (("own", "S-01#L1-2", "confirmed"), ("ann", "S-02#L1-2", sv), ("bob", "S-03#L1-2", sv)):
            t["VAL-%s-01" % h] = n.phrase()
            a = ["value", "add", "--handle", h, "--text", t["VAL-%s-01" % h], "--cite", cite]
            self.ok("co", *(a + ["--status", status] if status else a))
        for h, s in (("ann", "S-02"), ("bob", "S-03")):
            t["CON-%s-01" % h] = "What if " + n.phrase()
            self.ok("co", "concern", "add", "--handle", h, "--value", "VAL-%s-01" % h, "--cite", s + "#L3-4",
                    "--text", t["CON-%s-01" % h])
        t["D-X-01"] = "every " + n.phrase()
        self.ok("co", "decision", "add", "--area", "X", "--title", "t", "--intent", t["D-X-01"],
                "--concern", "CON-ann-01", "--concern", "CON-bob-01")
        self.ok("co", "decision", "confirm", "--id", "D-X-01", "--cite", "S-01#L5-6")
        self.dc("--only", "sources", expect=0)
        self.dc("--only", "register", expect=0)

    # ---- G3
    def element_text(self, eid, title, cites="D-X-01", confirms="ann, bob"):
        t = {k: self.n.phrase() for k in ("intent", "dec", "why", "other", "this")}
        self.el[eid] = t
        return "\n".join(["#### %s · %s" % (eid, title), "Cites: " + cites, "Intent: every " + t["intent"],
                          "Decision: %s (S-04#L1-2)" % t["dec"], "Why this one: " + t["why"],
                          "What the other costs: " + t["other"], "What this one costs: " + t["this"],
                          "Confirms (draft): " + confirms])

    def write_doc(self, blocks):
        put(self.R / DOC_REL, "\n\n".join(blocks) + "\n")

    @_stage
    def g3(self, two=False):
        blocks = [self.element_text("E-X-01", "t")] + ([self.element_text("E-X-02", "u")] if two else [])
        self.write_doc(blocks)
        for grp in ("sources", "register", "elements"):
            self.dc("--only", grp, expect=0)

    def edit_why(self, eid="E-X-01"):
        """Change one nonce word of the element's `Why this one:` line (the stall twin, edits for next rounds)."""
        doc = self.R / DOC_REL
        old = self.el[eid]["why"]
        ws = old.split()
        ws[0] = self.n.word()
        self.el[eid]["why"] = " ".join(ws)
        put(doc, doc.read_text("utf-8").replace("Why this one: " + old, "Why this one: " + self.el[eid]["why"], 1))

    # ---- rounds
    def start(self, cause=True, drafter="m1"):
        a = ["start", "--drafter-model", drafter] + (["--cause", "S-04#L1-2"] if cause else [])
        return self.ok("ro", *a)

    def qa(self, rnd, element=None, picture=None, grade="match", upto="grade"):
        i = self.qi[rnd] = self.qi.get(rnd, 0) + 1
        q, a = "Q-r%02d-%02d" % (rnd, i), "A-r%02d-%02d" % (rnd, i)
        tgt = ["--element", element] if element else ["--picture", picture]
        self.ok("ro", "question", "add", "--round", str(rnd), *tgt, "--kind", "restate", "--text", self.n.phrase())
        if upto == "question":
            return q, a, None
        self.ok("ro", "answer", "--round", str(rnd), "--question", q, "--kind", "answer", "--text", self.n.words(9))
        if upto == "answer":
            return q, a, None
        k = self.ci[rnd] = self.ci.get(rnd, 0) + 1
        c = "%d:%d" % (rnd, k)
        res = self.ok("ro", "call", "--round", str(rnd), "--role", "grader", "--model", "m3",
                      "--input", a, "--input", element or q)
        assert res.answer and res.answer.get("call") == c, "call id %r, wanted %s" % (res.answer, c)
        if upto == "call":
            return q, a, c
        g = ["grade", "--round", str(rnd), "--question", q, "--answer", a, "--grade", grade, "--call", c]
        self.ok("ro", *(g + ["--support", "L1-2"] if grade == "match" else g))
        return q, a, c

    def ready(self, rnd=1):
        return self.r("ro", "ready", "--round", str(rnd))

    def finish(self, rnd=1):
        self.dc(expect=0)
        self.ok("ro", "ready", "--round", str(rnd))
        self.dc(expect=0)

    def page_init(self):
        self.ok("ro", "page", "init")
        if self.layout == "real":
            self.dc("--gate", "sources", expect=0)
            self.dash_run()
            self.page_set_pe()

    def dash_run(self):
        res = subprocess.run([sys.executable, "-I", str(self.R / "pipe" / "dashboard.py"), "--repo", str(self.R), "--page",
                              PAGE_REL, "--slug", SLUG], capture_output=True, text=True, cwd=self.work)
        assert res.returncode == 0, "real dashboard.py: rc %s %r" % (res.returncode, res.stderr[:300])

    def page_set_pe(self):
        docs = "".join(f.read_text("utf-8") for f in sorted((self.R / "docs/design").glob("*.md")))
        ids = sorted(set(re.findall(r"^####\s+(E-[A-Z0-9]+-\d+)", docs, re.M)))
        svg = '<svg id="pe">' + "".join('<rect data-element="%s" data-phase="design-signoff"/>' % i for i in ids) + "</svg>\n"
        page = (self.R / PAGE_REL).read_bytes()
        f = self.work / "F-pe.html"
        put(f, page.replace(BEGIN, svg.encode() + BEGIN, 1))
        self.ok("ro", "page", "set", "--from", str(f))
        self.pics = ["pe"]

    def round1(self, elements=("E-X-01",), *, page=False, grade="match"):
        self.start(1)
        if page:
            self.page_init()
        for e in elements:
            self.qa(1, e, grade=grade)
        if page:
            for pic in self.pics:
                self.qa(1, picture=pic)

    @_stage
    def g4(self, *, two=False, page=False):
        self.round1(("E-X-01", "E-X-02") if two else ("E-X-01",), page=page)
        self.finish(1)

    def next_round(self, rnd, regrade=()):
        """Next round (spec 0.1): full DC, start with a cause, questions for items with no match, DC, ready, DC."""
        self.dc()
        self.start(True)
        for e in regrade:
            self.qa(rnd, e)
        self.finish(rnd)

    def page_flow(self, rounds=2):
        self.g1(); self.g2(); self.g3()
        self.round1(page=True)
        self.finish(1)
        for r in range(2, rounds + 1):
            self.next_round(r)

    # ---- G5 and G6
    def release(self):
        return self.r("rv", "release")

    @_stage
    def g5(self):
        res = self.ok("rv", "release")
        return res

    @_stage
    def g6(self, els=("E-X-01",)):
        for e in els:
            for h, s in (("ann", "S-02"), ("bob", "S-03")):
                self.ok("rv", "record", "--packet", "P-acme-01", "--element", e, "--handle", h, "--verdict", "yes",
                        "--cite", s + "#L5-6")
        self.dc("--signoff", expect=0)

    # ---- variants: conflicts, stubs, spies
    def conflict(self):
        n = self.n
        self.ok("co", "conflict", "add", "--kind", "value", "--entries", "VAL-ann-01,VAL-bob-01", "--protects",
                "VAL-ann-01=%s;VAL-bob-01=%s" % (n.phrase(), n.phrase()), "--title", "t")

    def spy(self, name, stub=None):
        assert self.ledger, "spies need the L variant"
        log = self.logs / (name + ".jsonl")
        put(self.R / "pipe" / name, fill(SPY_SRC, REAL=str(self.realpipe / name), LOG=str(log), STUB=stub))
        return log

    def gate_stub(self, code):
        put(self.R / "pipe" / "gate_phase.py", fill(GATE_STUB_SRC, CODE=str(code)))

    def dash_spy(self, lint_exit, faults=None):
        self.dset = self.logs / "dash-settings.json"
        self.dlog = self.logs / "dashboard.jsonl"
        put(self.dset, json.dumps({}))
        put(self.R / "pipe" / "dashboard.py", fill(DASH_SPY_SRC, SET=str(self.dset), LOG=str(self.dlog)))
        self.dash_set(lint_exit=lint_exit, faults=lint_exit if faults is None else faults)

    def dash_set(self, **kw):
        s = json.loads(self.dset.read_text())
        s.update(kw)
        put(self.dset, json.dumps(s))

    def wrapper(self):
        w = self.base / "audit_wrap.py"
        self.audit = self.logs / "audit.jsonl"
        put(w, fill(WRAPPER_SRC, LOG=str(self.audit)))
        return w

    # ---- read backs
    def rows(self):
        return read_log(self.R / ".truth/ledger.jsonl")

    def gate_rows(self, stage):
        return [x for x in self.rows() if x.get("op") == "gate" and x.get("stage") == stage]

    def ledger_cli(self, *args):
        res = subprocess.run([sys.executable, str(self.realpipe / "ledger.py"), "--repo", str(self.R), "--slug", SLUG, *args],
                             capture_output=True, text=True, cwd=self.work)
        try:
            ans = json.loads(res.stdout.strip().splitlines()[-1])
        except Exception:
            ans = None
        return res.returncode, ans

    def mark(self):
        p = self.R / MARK_REL
        return jread(p) if p.exists() else None

    def review_files(self):
        d = self.R / REVIEW_REL
        return sorted(str(p.relative_to(self.R)) for p in d.rglob("*") if p.is_file()) if d.exists() else []


# ----------------------------------------------------------------------------- judges
# A judge reads recorded observations and returns a list of problems; empty means the row holds.
# The B_f self-checks feed the same judges the known-bad observations stored in the fixtures.
def j_usage(o):
    p = []
    if o["rc"] != 2:
        p.append("exit %s, wanted 2" % o["rc"])
    if o["out"] != "":
        p.append("stdout not empty")
    lines = [x for x in o["err"].split("\n") if x.strip()]
    if len(lines) != 1 or o["err"].count("\n") > 1:
        p.append("stderr is not exactly one line")
    if "Traceback" in o["err"] or "can't open file" in o["err"]:
        p.append("stderr holds Traceback or can't open file")
    if not o["same"]:
        p.append("snapshot changed")
    return p


def j_refusal(o, *, must_name=(), no_file=(), exit_code=1):
    p = []
    a = o.get("answer")
    if o["rc"] != exit_code:
        p.append("exit %s, wanted %s" % (o["rc"], exit_code))
    if not isinstance(a, dict) or a.get("ok") is not False or a.get("exit") != exit_code:
        p.append("answer lacks ok false and exit %s" % exit_code)
    for y in must_name:
        if not names(a, y):
            p.append("answer does not name %s" % y)
    if not o.get("same", True):
        p.append("snapshot changed")
    for f in no_file:
        if o.get("exists", {}).get(f):
            p.append("file exists: %s" % f)
    return p


def obs(res, before=None, after=None, **extra):
    o = {"rc": res.rc, "out": res.out, "err": res.err, "answer": res.answer}
    if before is not None:
        o["same"] = before == after
    o.update(extra)
    return o


def load_fixture(claim, lane):
    p = FIXTURES / ("%s.%s.json" % (claim, lane))
    assert p.is_file(), "known-bad fixture %s is missing" % p.name
    return json.loads(p.read_text("utf-8"))


def row_ids(prefix, last):
    """The row ids of one claim: the prefix and each letter from a to last."""
    return ["%s%s" % (prefix, chr(c)) for c in range(ord("a"), ord(last) + 1)]


def check_bf(claim, lane, judges, rows):
    """B_f self-check: the judge of every fixture case reads its known-bad observations as RED and its good one as green."""
    fx = load_fixture(claim, lane)
    assert fx["claim"] == claim and fx["lane"] == lane and fx["cases"], "fixture shape"
    assert fx["doc"] == "docs/specs/design-docs-skill-claims.md" and fx["why"] and fx["mutants"], "fixture shape"
    for m in fx["mutants"]:
        assert m["name"] and m["fault"] and m["rows"], "mutant shape: %r" % (m,)
        for r in m["rows"]:
            assert re.match(r"^[0-9]{2}[a-z]$", r), "mutant %s names a bad row %r" % (m["name"], r)
            assert r in rows, "mutant %s names row %r, not a row of this claim" % (m["name"], r)
    covered = {k.split("_")[0] for k in fx["cases"]}
    assert covered == set(rows), "cases cover %s, rows are %s" % (sorted(covered), sorted(rows))
    for row, case in sorted(fx["cases"].items()):
        judge = judges[case["judge"]]
        kw = case.get("kw", {})
        good = judge(case["good"], **kw)
        assert good == [], "%s: the judge flags its own good observation: %s" % (row, good)
        assert case["red_answers"], "%s: no red answers recorded" % row
        assert len(case["red_labels"]) == len(case["red_answers"]), "%s: a label for each red answer" % row
        for i, bad in enumerate(case["red_answers"]):
            assert judge(bad, **kw), "%s: the judge reads known-bad observation %d (%s) as green" % (row, i, case["red_labels"][i])


# ----------------------------------------------------------------------------- more readers and row helpers
HANDLES = ("own", "ann", "bob", "zed")
JUDGES = {"j_usage": j_usage, "j_refusal": j_refusal}


def judge(fn):
    JUDGES[fn.__name__] = fn
    return fn


def handles_in(o):
    """Handles an item names: string values or keys equal to a handle, also inside comma or space separated text."""
    out = set()
    for x in walk(o):
        cands = list(x.keys()) if isinstance(x, dict) else ([x] if isinstance(x, str) else [])
        for c in cands:
            out.update(t for t in re.split(r"[,\s;]+", c) if t in HANDLES)
    return out


def member_nums(o, key):
    """Numbers (never bool) held by members whose key is exactly `key`, at any depth."""
    out = []
    for x in walk(o):
        if isinstance(x, dict) and key in x and isinstance(x[key], (int, float)) and not isinstance(x[key], bool):
            out.append(x[key])
    return out


def null_page_hash(o):
    """The page hash reads JSON null: a member keyed page, or keyed page with sha or hash in its name, holds null, or
    holds an object whose own sha or hash member holds null."""
    for x in walk(o):
        if isinstance(x, dict):
            for k, v in x.items():
                if not (k == "page" or ("page" in k and ("sha" in k or "hash" in k))):
                    continue
                if v is None:
                    return True
                if isinstance(v, dict) and any(("sha" in kk or "hash" in kk) and vv is None for kk, vv in v.items()):
                    return True
    return False


def linted(o, val):
    return any(isinstance(x, dict) and x.get("page_linted") is val for x in walk(o))


def eight_words(path, k=8):
    return " ".join(words_of(Path(path).read_text("utf-8"))[:k])


def flip_byte(path):
    """Change one byte of a text file: the first letter of its first nonce word moves to another letter."""
    p = Path(path)
    b = bytearray(p.read_bytes())
    m = re.search(rb"[a-z]{10}", bytes(b))
    assert m, "no nonce word to change in %s" % p.name
    i = m.start()
    b[i] = ord("b") if b[i] == ord("a") else ord("a")
    p.write_bytes(bytes(b))


def groups_of(rig):
    return jread(rig.p(RESULT_REL)).get("groups", {})


def exists_map(rig, **rels):
    return {k: rig.p(v).exists() for k, v in rels.items()}


def stages(rig, stage):
    return [x.get("status") for x in rig.gate_rows(stage)]


def link_rows(rig):
    return [x for x in rig.rows() if x.get("op") == "link"]


def refusal_obs(rig, before, res, **rels):
    return obs(res, before, rig.snap(), exists=exists_map(rig, **rels))


def fresh(tmp, name, **kw):
    """G0 to G3 on a new scratch repo under tmp/name."""
    two = kw.pop("two", False)
    rig = Rig(Path(tmp) / name, **kw)
    rig.g1()
    rig.g2()
    rig.g3(two=two)
    return rig


def explain(rows, problems):
    return "row %s read red: %s" % (rows, "; ".join(problems))


# ============================================================================= C-DDS-44 · ready
@judge
def j44b(o):
    """A mark held at the test's own hashes (page hash null: no page file)."""
    p = []
    m, e = o.get("mark"), o["exp"]
    if o["rc"] != 0:
        p.append("exit %s, wanted 0" % o["rc"])
    if not isinstance(m, dict):
        return p + ["no mark file"]
    if m.get("schema") != "truth-design-ready/1":
        p.append("schema is %r" % (m.get("schema"),))
    if not holds_round(m, 1):
        p.append("mark does not hold round 1")
    if not any(holds_text(i, e["doc"]) for i in items_of(m, DOC_REL)):
        p.append("no item of the design doc holds its sha256")
    if not null_page_hash(m):
        p.append("page hash is not JSON null")
    if not holds_text(m, e["index"]):
        p.append("mark does not hold the sha256 of the index")
    if not holds_text(m, e["round"]):
        p.append("mark does not hold the sha256 of the round file")
    return p


@judge
def j44c(o):
    """One gate call with the exact argv, one pass row naming design_check.py."""
    p, root = [], o["R"]
    calls = o["calls"]
    want = ["--repo", P(root), "--slug", "acme", "--stage", "design-ready",
            "--input", P("docs/design/acme-design.md"), "--input", P("docs/design/sources/index.jsonl"),
            "--input", P("docs/design/rounds/acme-r01.json"), "--",
            PY("python3"), "-I", ENDS("design_check.py"), "--repo", P(root), "--slug", "acme"]
    if len(calls) != 1:
        p.append("%d gate calls, wanted 1" % len(calls))
    elif not argv_equal(calls[0], want, root):
        p.append("gate argv differs: %r" % (calls[0],))
    rows = [x for x in o["rows"] if x.get("op") == "gate" and x.get("stage") == "design-ready"]
    if len(rows) != 1:
        p.append("%d design-ready rows, wanted 1" % len(rows))
    elif rows[0].get("status") != "pass" or "design_check.py" not in str(rows[0].get("checker")):
        p.append("the row is %r by %r" % (rows[0].get("status"), rows[0].get("checker")))
    return p


@judge
def j44d(o):
    p = j_refusal(o, no_file=("mark",))
    st = o["statuses"]
    if not st or st[-1] != "fail":
        p.append("latest design-ready row is %r, wanted fail" % (st[-1] if st else None))
    return p


@judge
def j44e(o):
    p = []
    if o["rc"] != 2:
        p.append("exit %s, wanted 2 (the driver's exit)" % o["rc"])
    if o["out"] != "":
        p.append("stdout holds %d bytes" % len(o["out"].encode()))
    if o["exists"]["mark"]:
        p.append("a mark exists")
    return p


@judge
def j44f(o):
    p = []
    if o["rc"] != 0:
        p.append("exit %s, wanted 0" % o["rc"])
    if not o["exists"]["mark"]:
        p.append("no mark")
    if not holds_text(o["roundfile"], "override"):
        p.append("round file does not name the override")
    if not o["statuses"] or o["statuses"][-1] != "pass":
        p.append("no passing design-ready row")
    return p


JUDGES["j44a"] = lambda o: j_refusal(o, must_name=("E-X-02",), no_file=("mark",))
JUDGES["j44g"] = lambda o: j_refusal(o, no_file=("mark",))


@judge
def j44h(o):
    """Ready refused: a no_required_signer finding names E-X-01, and no mark is written."""
    p = j_refusal(o, no_file=("mark",))
    if not finding(o.get("answer"), "no_required_signer", "E-X-01"):
        p.append("no no_required_signer finding names E-X-01")
    return p


JUDGES["j44i"] = lambda o: j_refusal(o, no_file=("mark",))


def rel_hashes(rig):
    return {"doc": sha_f(rig.p(DOC_REL)), "index": sha_f(rig.p(IDX_REL)), "round": sha_f(rig.rf(1))}


def mark_obs(rig, res):
    return {"rc": res.rc, "mark": rig.mark(), "exp": rel_hashes(rig)}


def test_44a_ready_names_the_first_ungraded_element(tmp_path):
    """@claim C-DDS-44 row 44a: E-X-02 holds a question nobody answered, so ready exits 1 naming it and writes no mark."""
    rig = fresh(tmp_path, "bad", two=True)
    rig.start(1)
    rig.qa(1, "E-X-01")
    rig.qa(1, "E-X-02", upto="question")
    rig.dc()                                   # full DC: the exit stays unread
    before = rig.snap()
    o = refusal_obs(rig, before, rig.ready(1), mark=MARK_REL)
    bad = JUDGES["j44a"](o)
    assert not bad, explain("44a", bad)
    twin = fresh(tmp_path, "twin", two=True)   # twin: the second element holds a match too
    twin.start(1)
    twin.qa(1, "E-X-01")
    twin.qa(1, "E-X-02")
    twin.finish(1)
    assert twin.mark() is not None, "the twin with both elements graded writes a mark"


def test_44b_the_mark_holds_the_hashes_on_disk(tmp_path):
    """@claim C-DDS-44 row 44b: G4 then ready: the mark holds the schema, round 1 and the test's own sha256 values."""
    rig = fresh(tmp_path, "g4")
    rig.round1()
    rig.dc(expect=0)
    res = rig.ready(1)
    bad = JUDGES["j44b"](mark_obs(rig, res))
    assert not bad, explain("44b", bad)


def test_44c_ready_runs_the_gate_driver_with_the_exact_argv(tmp_path):
    """@claim C-DDS-44 row 44c: in L ready makes one gate call, exact argv; one pass row naming design_check.py."""
    rig = Rig(tmp_path, ledger=True)
    log = rig.spy("gate_phase.py")
    rig.g1(); rig.g2(); rig.g3()
    rig.round1()
    rig.dc(expect=0)
    n0 = len(read_log(log))
    res = rig.ready(1)
    assert res.rc == 0, "ready: " + res.brief()
    o = {"R": str(rig.R), "calls": [c["argv"] for c in read_log(log)[n0:]], "rows": rig.rows()}
    bad = JUDGES["j44c"](o)
    assert not bad, explain("44c", bad)


def test_44d_a_failed_gate_row_stops_the_mark(tmp_path):
    """@claim C-DDS-44 row 44d: in L, 8 private words in notes.md: the real checker fails, ready exits 1, no mark."""
    rig = Rig(tmp_path, ledger=True)
    rig.g1(); rig.g2(); rig.g3()
    rig.round1()
    put(rig.p("docs/design/notes.md"), eight_words(rig.p(".truth/sources/S-02.txt")) + "\n")
    full = rig.dc()
    g = groups_of(rig)
    assert full.rc == 1 and g["privacy"]["ok"] is False and g["register"]["ok"] and g["sources"]["ok"], \
        "setup: full DC rc %s groups %r" % (full.rc, {k: v.get("ok") for k, v in g.items()})
    res = rig.ready(1)
    o = obs(res, exists=exists_map(rig, mark=MARK_REL), statuses=stages(rig, "design-ready"))
    bad = JUDGES["j44d"](o)
    assert not bad, explain("44d", bad)
    rig.p("docs/design/notes.md").unlink()                    # twin: the private words gone
    rig.dc(expect=0)
    twin = rig.ready(1)
    assert twin.rc == 0 and rig.mark() is not None, "44d twin: ready with the words gone: " + twin.brief()


def test_44e_driver_exit_2_comes_back_as_ready_exit_2(tmp_path):
    """@claim C-DDS-44 row 44e: in L a gate stub exits 2: ready exits 2, prints nothing, writes no mark."""
    rig = Rig(tmp_path, ledger=True)
    rig.g1(); rig.g2(); rig.g3()
    rig.round1()
    rig.dc(expect=0)
    rig.gate_stub(2)
    o = obs(rig.ready(1), exists=exists_map(rig, mark=MARK_REL))
    bad = JUDGES["j44e"](o)
    assert not bad, explain("44e", bad)
    shutil.copyfile(rig.realpipe / "gate_phase.py", rig.p("pipe/gate_phase.py"))   # twin: the real driver back in place
    twin = rig.ready(1)
    assert twin.rc == 0 and rig.mark() is not None, "44e twin: ready with the real driver: " + twin.brief()


def test_44f_an_owner_override_counts_as_coverage(tmp_path):
    """@claim C-DDS-44 row 44f: in L the override flow of row 43e, a full DC and ready: a mark and a design-ready row."""
    rig = Rig(tmp_path, ledger=True)
    rig.g1(); rig.g2(); rig.g3()
    rig.start(1)
    q, a, c = rig.qa(1, "E-X-01", grade="miss")
    rig.ok("ro", "grade", "--round", "1", "--question", q, "--answer", a, "--grade", "match", "--call", c,
           "--support", "L1-2", "--override", "--reason-text", rig.n.phrase(), "--cite", "S-01#L7-8")
    rig.dc()
    res = rig.ready(1)
    o = obs(res, exists=exists_map(rig, mark=MARK_REL), statuses=stages(rig, "design-ready"),
            roundfile=jread(rig.rf(1)) if rig.rf(1).exists() else {})
    bad = JUDGES["j44f"](o)
    assert not bad, explain("44f", bad)


def test_44g_a_missing_group_reads_not_ok(tmp_path):
    """@claim C-DDS-44 row 44g: the result file holds only sources: ready exits 1 (not 2) and writes no mark."""
    rig = fresh(tmp_path, "g")
    rig.round1()
    rig.p(RESULT_REL).unlink()
    rig.dc("--only", "sources", expect=0)
    assert list(groups_of(rig)) == ["sources"], "setup: the file holds %r" % list(groups_of(rig))
    before = rig.snap()
    o = refusal_obs(rig, before, rig.ready(1), mark=MARK_REL)
    bad = JUDGES["j44g"](o)
    assert not bad, explain("44g", bad)
    rig.dc(expect=0)                                  # twin: the other four groups run, so every group is present
    twin = rig.ready(1)
    assert twin.rc == 0 and rig.mark() is not None, "44g twin: ready with every group present: " + twin.brief()


def test_44h_a_none_line_without_a_signer_refuses_ready(tmp_path):
    """@claim C-DDS-44 row 44h: an element whose last line is none: <reason hash> <file location>, with no config signer:
    ready exits 1 naming E-X-01 with no_required_signer, and writes no mark."""
    rig = Rig(tmp_path / "h")
    rig.g1(); rig.g2()
    text = rig.n.phrase()
    put(rig.p(".truth/design-cos/acme-reasons.md"), "### RSN-01\n" + text + "\n")
    h = sha_b(("\n".join(["### RSN-01", text])).encode())    # the reason block: its lines joined by newlines (spec, reason rule)
    lines = rig.element_text("E-X-01", "t").split("\n")
    lines[-1] = "none: %s .truth/design-cos/acme-reasons.md#RSN-01" % h
    rig.write_doc(["\n".join(lines)])
    rig.dc("--only", "sources", expect=0)
    rig.dc("--only", "register", expect=0)
    rig.round1()
    rig.dc()                                                  # full DC: the exit stays unread
    before = rig.snap()
    o = refusal_obs(rig, before, rig.ready(1), mark=MARK_REL)
    bad = JUDGES["j44h"](o)
    assert not bad, explain("44h", bad)
    twin = fresh(tmp_path, "twin")                            # twin: a normal element, Confirms (draft): ann, bob
    twin.round1()
    twin.finish(1)
    assert twin.mark() is not None, "44h twin: ready with a signed element writes no mark"


def test_44i_an_ungraded_picture_refuses_ready(tmp_path):
    """@claim C-DDS-44 row 44i: in a layout copy, a picture question for p1 asked and never graded: ready exits 1, no mark."""
    rig = Rig(tmp_path / "i", layout="inv")
    rig.g1(); rig.g2(); rig.g3()
    rig.start(1)
    rig.page_init()
    rig.qa(1, "E-X-01")
    rig.qa(1, picture="p1", upto="question")
    rig.dc()                                                  # full DC: the exit stays unread
    before = rig.snap()
    o = refusal_obs(rig, before, rig.ready(1), mark=MARK_REL)
    bad = JUDGES["j44i"](o)
    assert not bad, explain("44i", bad)
    twin = Rig(tmp_path / "twin", layout="inv")               # twin: the picture graded as well
    twin.g1(); twin.g2(); twin.g3()
    twin.start(1)
    twin.page_init()
    twin.qa(1, "E-X-01")
    twin.qa(1, picture="p1")
    twin.finish(1)
    assert twin.mark() is not None, "44i twin: ready with the picture graded writes no mark"


def test_44i_a_picture_edited_after_its_grade_refuses_ready(tmp_path):
    """@claim C-DDS-44 row 44i, hash leg: p1 graded match, then p1's svg bytes change (page set): ready exits 1 naming p1 and writes no mark; the bytes restored give the twin."""
    rig = Rig(tmp_path / "e", layout="inv")
    rig.g1(); rig.g2(); rig.g3()
    rig.start(1)
    rig.page_init()
    rig.qa(1, "E-X-01")
    rig.qa(1, picture="p1")                                   # p1 graded match at its bytes now on disk
    page = rig.p(PAGE_REL)
    keep = page.read_bytes()
    edited = keep.replace(b'<svg id="p1">', b'<svg id="p1"><title>' + rig.n.word().encode() + b'</title>', 1)
    assert edited != keep, "setup: the picture bytes did not change"
    f = rig.work / "F-p1-edit.html"
    put(f, edited)
    rig.ok("ro", "page", "set", "--from", str(f))
    assert region(page.read_bytes()) == region(keep), "setup: page set moved the data region"
    assert page.read_bytes() != keep, "setup: the page bytes did not change"
    rig.dc()                                                  # full DC: the exit stays unread
    before = rig.snap()
    o = refusal_obs(rig, before, rig.ready(1), mark=MARK_REL)
    bad = j_refusal(o, must_name=("p1",), no_file=("mark",))
    assert not bad, explain("44i edited", bad)
    f2 =rig.work / "F-p1-keep.html"                          # twin: the old bytes come back
    put(f2, keep)
    rig.ok("ro", "page", "set", "--from", str(f2))
    assert page.read_bytes() == keep, "twin setup: the page bytes did not return"
    rig.finish(1)
    assert rig.mark() is not None, "44i edited twin: ready with the picture bytes restored writes no mark"


# ============================================================================= C-DDS-45 · the owner loop
@judge
def j_stop(o, want, must_name=(), err_has=()):
    """stop-check: exit 0, the Answer's `stop` word, what it names, what stderr holds, and no write."""
    p, a = [], o.get("answer")
    if o["rc"] != 0:
        p.append("exit %s, wanted 0" % o["rc"])
    got = a.get("stop") if isinstance(a, dict) else None
    if got != want:
        p.append("stop is %r, wanted %r" % (got, want))
    for y in must_name:
        if not names(a, y):
            p.append("the Answer does not name %s" % y)
    for y in err_has:
        if y not in o["err"]:
            p.append("stderr lacks %r" % y)
    if not o.get("same", True):
        p.append("stop-check changed the snapshot")
    return p


@judge
def j45b(o):
    return j_refusal(o, must_name=("CFL-01",), no_file=("r06",))


@judge
def j45e(o):
    """After a stop: no mark, no design-ready row, nothing under review/, and no stop-check call wrote anything."""
    p = []
    if o["mark"]:
        p.append("a mark exists")
    if not o["rows"]:
        p.append("the ledger read back holds no row at all (a vacuous read)")
    if any(x.get("op") == "gate" and x.get("stage") == "design-ready" for x in o["rows"]):
        p.append("a design-ready row exists")
    if o["review"]:
        p.append("files under docs/design/review/: %r" % (o["review"],))
    if not all(o["same"]):
        p.append("a stop-check call changed the snapshot")
    return p


def stop_obs(rig, *flags):
    before = rig.snap()
    return obs(rig.r("ro", "stop-check", *flags), before, rig.snap())


def cap_rig(tmp, name, *, top=("max_rounds = 5",), ledger=False):
    """G3 plus an open CFL-01, then five starts, each after a full DC (the first with a cause)."""
    rig = fresh(tmp, name, top=list(top), ledger=ledger)
    rig.conflict()
    for k in range(5):
        rig.dc()
        rig.start(cause=(k == 0))
    rig.dc()
    return rig


def round1_miss(tmp, name, *, ledger=False):
    """G3, a full DC, round 1 with one answered question for E-X-01 graded miss."""
    rig = fresh(tmp, name, ledger=ledger)
    rig.dc()
    rig.start(True)
    rig.qa(1, "E-X-01", grade="miss")
    return rig


def second_round(rig, edit):
    """Round 2 on the same bytes (edit False) or after one nonce word of the Why line changed (edit True)."""
    if edit:
        rig.edit_why()
    rig.dc()
    rig.start(cause=edit)
    rig.qa(2, "E-X-01", grade="miss")


def seed_ledger(rig):
    """A first ledger row from the test itself (the real ledger), so 'no design-ready row' reads a non-empty ledger."""
    h = block_hash(rig.p(DOC_REL), "E-X-01")
    rc, ans = rig.ledger_cli("link", "--from", "element:E-X-01", "--to", "element:E-X-01", "--pin", h)
    assert rc == 0, "setup: the real ledger refused a seed link (exit %s, %r)" % (rc, ans)


def test_45a_stop_ready(tmp_path):
    """@claim C-DDS-45 row 45a: after G4 and ready, stop-check says ready."""
    rig = fresh(tmp_path, "g4")
    rig.round1()
    rig.finish(1)
    bad = j_stop(stop_obs(rig), "ready")
    assert not bad, explain("45a", bad)


def test_45b_the_sixth_start_is_refused_and_stop_check_says_cap(tmp_path):
    """@claim C-DDS-45 row 45b: five starts with an open CFL-01: the sixth is refused naming it; stop-check says cap."""
    rig = cap_rig(tmp_path, "cap")
    before = rig.snap()
    res = rig.r("ro", "start", "--drafter-model", "m1")
    o = refusal_obs(rig, before, res, r06="docs/design/rounds/acme-r06.json")
    bad = JUDGES["j45b"](o)
    assert not bad, explain("45b sixth start", bad)
    bad = j_stop(stop_obs(rig), "cap", must_name=("CFL-01",))
    assert not bad, explain("45b stop-check", bad)


def test_45c_stall_on_the_same_bytes_and_none_on_the_twin(tmp_path):
    """@claim C-DDS-45 row 45c: two rounds on the same bytes, both graded miss: stall; the edited twin says none."""
    rig = round1_miss(tmp_path, "same")
    second_round(rig, edit=False)
    bad = j_stop(stop_obs(rig), "stall", err_has=("stalled",))
    assert not bad, explain("45c stall", bad)
    twin = round1_miss(tmp_path, "edit")
    second_round(twin, edit=True)
    bad = j_stop(stop_obs(twin), "none")
    assert not bad, explain("45c twin", bad)


def test_45d_owner_stop(tmp_path):
    """@claim C-DDS-45 row 45d: after round 1, stop-check --owner-stop says owner."""
    rig = round1_miss(tmp_path, "one")
    bad = j_stop(stop_obs(rig, "--owner-stop"), "owner")
    assert not bad, explain("45d", bad)


def test_45e_no_stop_writes_a_mark_a_row_or_a_packet(tmp_path):
    """@claim C-DDS-45 row 45e: in L, after the 45b, 45c and 45d states: no mark, no design-ready row, no packet."""
    flows = {
        "cap": lambda: cap_rig(tmp_path, "cap", ledger=True),
        "stall": lambda: (lambda r: (second_round(r, False), r)[1])(round1_miss(tmp_path, "stall", ledger=True)),
        "owner": lambda: round1_miss(tmp_path, "owner", ledger=True),
    }
    stop_of = {"cap": ((), "cap"), "stall": ((), "stall"), "owner": (("--owner-stop",), "owner")}
    for name, build in flows.items():
        rig = build()
        seed_ledger(rig)
        same, words = [], {}
        for flags in ((), ("--owner-stop",)):
            o = stop_obs(rig, *flags)
            same.append(o["same"])
            assert o["rc"] == 0, "%s stop-check %s: %s" % (name, flags, o["err"][:200])
            words[flags] = o["answer"].get("stop") if isinstance(o["answer"], dict) else None
        flags, word = stop_of[name]
        assert words[flags] == word, "45e %s: stop-check reads %r, wanted %r: the state holds no stop, so the check proves nothing" % (
            name, words[flags], word)
        o = {"mark": rig.mark() is not None, "rows": rig.rows(), "review": rig.review_files(), "same": same}
        bad = JUDGES["j45e"](o)
        assert not bad, explain("45e " + name, bad)


def test_45f_one_round_alone_says_none(tmp_path):
    """@claim C-DDS-45 row 45f: after round 1 alone, stop-check says none."""
    rig = round1_miss(tmp_path, "one")
    bad = j_stop(stop_obs(rig), "none")
    assert not bad, explain("45f", bad)


def test_45g_the_default_cap_is_five(tmp_path):
    """@claim C-DDS-45 row 45g: no max_rounds key: the sixth start is refused as in 45b."""
    rig = cap_rig(tmp_path, "default", top=())
    assert "max_rounds" not in rig.p(".truth/design-docs.toml").read_text()
    before = rig.snap()
    res = rig.r("ro", "start", "--drafter-model", "m1")
    o = refusal_obs(rig, before, res, r06="docs/design/rounds/acme-r06.json")
    bad = JUDGES["j45b"](o)
    assert not bad, explain("45g", bad)


def test_45h_ready_beats_owner(tmp_path):
    """@claim C-DDS-45 row 45h: after G4 and ready, stop-check --owner-stop still says ready."""
    rig = fresh(tmp_path, "g4")
    rig.round1()
    rig.finish(1)
    bad = j_stop(stop_obs(rig, "--owner-stop"), "ready")
    assert not bad, explain("45h", bad)


# ============================================================================= C-DDS-46 · pictures
def try_(fn, *a):
    try:
        return fn(*a)
    except (AssertionError, ValueError):
        return None


def txt(path):
    """A file's text with its bytes untouched (no newline translation), or None when it does not exist."""
    p = Path(path)
    return p.read_bytes().decode("utf-8") if p.exists() else None


def members(o, key):
    """Values of the members keyed `key`, at any depth."""
    return [x[key] for x in walk(o) if isinstance(x, dict) and key in x]


def packet(rig, n=1):
    p = rig.p("%s/acme-p%02d.json" % (REVIEW_REL, n))
    return jread(p) if p.exists() else None


@judge
def j46a(o):
    p = []
    if o["rc"] != 0:
        p.append("exit %s, wanted 0" % o["rc"])
    if o["page"] is None:
        p.append("no page file")
    elif o["page"] != o["starter"]:
        p.append("the page differs from the starter")
    return p


@judge
def j46d(o):
    p = []
    if o["rc"] != 0:
        p.append("exit %s, wanted 0" % o["rc"])
    after, before, f = ((o[k] or "").encode("utf-8") for k in ("after", "before", "f"))
    out_a, out_f = try_(strip_page, after), try_(strip_page, f)
    if out_a is None or out_a != out_f:
        p.append("the page outside the region differs from F outside it")
    ra, rb = try_(region, after), try_(region, before)
    if ra is None or ra != rb:
        p.append("the bytes between the markers differ from the bytes before the call")
    return p


RECT = b'<rect data-element="E-X-01" data-phase="design-signoff"%s/>'


def lay_rig(tmp, name, label=False):
    """G1 to G3 in a layout copy (invented starter), then round 1's start: pictures run after RO start (spec 0.2)."""
    rig = Rig(Path(tmp) / name, layout="label" if label else "inv")
    rig.g1(); rig.g2(); rig.g3()
    rig.start(1)
    return rig


def init_page(rig):
    rig.ok("ro", "page", "init")
    return rig.p(PAGE_REL).read_bytes()


def page_set(rig, name, data):
    f = rig.work / name
    put(f, data)
    return rig.r("ro", "page", "set", "--from", str(f))


def set_refusal(rig, name, data):
    """One page set call that must be refused: the refusal triple (the page stays byte-equal inside the snapshot)."""
    before = rig.snap()
    return obs(page_set(rig, name, data), before, rig.snap())


def test_46a_page_init_copies_the_starter_byte_for_byte(tmp_path):
    """@claim C-DDS-46 row 46a: page init exits 0 and the page's bytes equal the starter's."""
    rig = lay_rig(tmp_path, "a")
    res = rig.r("ro", "page", "init")
    o = {"rc": res.rc, "page": txt(rig.p(PAGE_REL)), "starter": rig.starter.decode("utf-8")}
    bad = JUDGES["j46a"](o)
    assert not bad, explain("46a", bad)


def test_46b_a_second_init_is_refused(tmp_path):
    """@claim C-DDS-46 row 46b: a second page init gives the refusal triple and the page stays byte-equal."""
    rig = lay_rig(tmp_path, "b")
    init_page(rig)
    before = rig.snap()
    o = obs(rig.r("ro", "page", "init"), before, rig.snap())
    bad = j_refusal(o)
    assert not bad, explain("46b", bad)


def test_46c_a_missing_starter_is_refused(tmp_path):
    """@claim C-DDS-46 row 46c: no starter in the layout copy and no page: init is refused and no page exists."""
    rig = lay_rig(tmp_path, "c")
    starter = rig.scripts.parents[1] / "pipeline" / "templates" / "build-dashboard.html"
    assert starter.is_file(), "setup: the layout copy holds no starter"
    starter.unlink()
    before = rig.snap()
    o = refusal_obs(rig, before, rig.r("ro", "page", "init"), page=PAGE_REL)
    bad = j_refusal(o, no_file=("page",))
    assert not bad, explain("46c", bad)
    put(starter, rig.starter)                     # twin: the starter back in place
    twin = rig.r("ro", "page", "init")
    assert twin.rc == 0, "46c twin: init with the starter back: " + twin.brief()


def test_46d_page_set_keeps_the_region_and_takes_the_rest(tmp_path):
    """@claim C-DDS-46 row 46d: F has a decoy in its region and a new rect outside it: the page takes the outside, keeps the region."""
    rig = lay_rig(tmp_path, "d")
    page = init_page(rig)
    f = page.replace(b"{}", b'{"x":1}', 1).replace(b"</svg>", RECT % b"" + b"</svg>", 1)
    assert region(f) != region(page) and strip_page(f) != strip_page(page), "setup: F must differ in both parts"
    res = page_set(rig, "F.html", f)
    o = {"rc": res.rc, "before": page.decode("utf-8"), "f": f.decode("utf-8"), "after": txt(rig.p(PAGE_REL))}
    bad = JUDGES["j46d"](o)
    assert not bad, explain("46d", bad)


def test_46e_a_new_data_name_is_refused(tmp_path):
    """@claim C-DDS-46 row 46e: F adds data-status to a rect: the refusal triple; the same F without it exits 0."""
    rig = lay_rig(tmp_path, "e")
    page = init_page(rig)
    bad_f = page.replace(b"</svg>", RECT % b' data-status="green"' + b"</svg>", 1)
    ok_f = page.replace(b"</svg>", RECT % b"" + b"</svg>", 1)
    bad = j_refusal(set_refusal(rig, "bad.html", bad_f))
    assert not bad, explain("46e", bad)
    twin = page_set(rig, "ok.html", ok_f)
    assert twin.rc == 0, "46e twin: the same F without data-status: " + twin.brief()


def test_46f_a_page_without_exactly_one_marker_pair_is_refused(tmp_path):
    """@claim C-DDS-46 row 46f: F with two begin markers, and F with no marker: each gives the refusal triple."""
    rig = lay_rig(tmp_path, "f")
    page = init_page(rig)
    two = page.replace(b"</body>", BEGIN + b"\n</body>", 1)
    none = page.replace(BEGIN, b"").replace(END, b"")
    assert two.count(BEGIN) == 2 and none.count(BEGIN) == 0 and none.count(END) == 0, "setup: the two bad pages"
    for name, f in (("two.html", two), ("none.html", none)):
        bad = j_refusal(set_refusal(rig, name, f))
        assert not bad, explain("46f " + name, bad)
    twin = page_set(rig, "ok.html", page.replace(b"</svg>", RECT % b"" + b"</svg>", 1))
    assert twin.rc == 0, "46f twin: a page with one marker pair: " + twin.brief()


def test_46g_a_dropped_data_name_is_refused(tmp_path):
    """@claim C-DDS-46 row 46g: the starter's rect holds data-label: F without it is refused; F keeping it exits 0."""
    rig = lay_rig(tmp_path, "g", label=True)
    page = init_page(rig)
    assert b'data-label="a"' in page, "setup: the page holds data-label"
    dropped = page.replace(b' data-label="a"', b"")
    kept = page.replace(b"</svg>", RECT % b' data-label="a"' + b"</svg>", 1)
    bad = j_refusal(set_refusal(rig, "dropped.html", dropped))
    assert not bad, explain("46g", bad)
    twin = page_set(rig, "kept.html", kept)
    assert twin.rc == 0, "46g twin: F keeping data-label: " + twin.brief()


# ============================================================================= C-DDS-47 · the lint
def lint_is(v, want):
    return isinstance(v, dict) and set(v) == {"exit", "faults"} and all(type(x) is int for x in v.values()) and v == want


@judge
def j47a(o):
    p, vals = [], members(o["round"], "lint")
    if not any(lint_is(v, o["want"]) for v in vals):
        p.append("the round file holds lint %r, wanted %r" % (vals, o["want"]))
    want = ["--repo", P(o["R"]), "--page", P(PAGE_REL), "--lint"]
    if not any(argv_equal(c, want, o["R"]) for c in o["calls"]):
        p.append("no dashboard call has the exact lint argv (%d calls)" % len(o["calls"]))
    return p


@judge
def j47b(o):
    vals = [v for v in members(o["round"], "lint") if isinstance(v, dict)]
    if len(vals) != 1:
        return ["the round file holds %d lint objects, wanted 1" % len(vals)]
    e = vals[0].get("exit")
    if type(e) is not int or e != 1 or e != o["own"]:
        return ["lint.exit is %r and the real lint exited %r (both must be 1)" % (e, o["own"])]
    return []


@judge
def j47c(o):
    p, h = [], o["handoff"]
    if members(o["round"], "lint") != [None]:
        p.append("the round file's lint is %r, wanted null" % (members(o["round"], "lint"),))
    if o["release_rc"] != 0:
        p.append("release exit %s, wanted 0" % o["release_rc"])
    if not linted(o["packet"], False):
        p.append("the packet does not say page_linted false")
    if h["rc"] != 1:
        p.append("handoff exit %s, wanted 1" % h["rc"])
    if not isinstance(h.get("answer"), dict) or h["answer"].get("ok") is not False:
        p.append("handoff Answer lacks ok false")
    if holds_text(h.get("answer"), "arg_line"):
        p.append("handoff prints arg_line")
    return p


@judge
def j47d_block(o):
    p = j_refusal({"rc": o["rc"], "answer": o["answer"]})
    if o["review"]:
        p.append("files under docs/design/review/: %r" % (o["review"],))
    return p


@judge
def j47d_pass(o):
    p = []
    if o["rc"] != 0:
        p.append("exit %s, wanted 0" % o["rc"])
    if not linted(o["packet"], True):
        p.append("the packet does not say page_linted true")
    return p


def lint_flow(tmp, name, code, faults):
    """L with an invented starter and a dashboard spy whose --lint exits `code` (n = faults), then the page flow."""
    rig = Rig(Path(tmp) / name, ledger=True, layout="inv")
    rig.dash_spy(code, faults)
    rig.page_flow()
    return rig


def test_47a_round_two_stores_the_lints_real_exit_and_count(tmp_path):
    """@claim C-DDS-47 row 47a: a spy lint exits 1 with n = 2, then exits 0 with n = 0: round 2 stores each, the call argv is exact."""
    for name, code, n in (("bad", 1, 2), ("good", 0, 0)):
        rig = lint_flow(tmp_path, name, code, n)
        o = {"R": str(rig.R), "want": {"exit": code, "faults": n}, "round": jread(rig.rf(2)),
             "calls": [c["argv"] for c in read_log(rig.dlog)]}
        bad = JUDGES["j47a"](o)
        assert not bad, explain("47a " + name, bad)


def test_47b_the_stored_exit_equals_the_real_lints_exit(tmp_path):
    """@claim C-DDS-47 row 47b [D]: the real dashboard.py lints a page holding an unknown element: round 2 stores that exit."""
    rig = Rig(tmp_path, ledger=True, layout="real")          # fails while the starter or dashboard.py does not exist
    rig.g1(); rig.g2(); rig.g3()
    rig.start(1)
    rig.page_init()                                           # init, gate sources, the real dashboard run, page set with pe
    page = rig.p(PAGE_REL).read_bytes()
    f = page.replace(BEGIN, b'<svg id="p9"><rect data-element="E-X-09" data-phase="design-signoff"/></svg>\n' + BEGIN, 1)
    put(rig.work / "F-p9.html", f)
    rig.ok("ro", "page", "set", "--from", str(rig.work / "F-p9.html"))
    rig.dc()                                                  # full DC: the exit stays unread
    own = subprocess.run([sys.executable, "-I", str(rig.R / "pipe" / "dashboard.py"), "--repo", str(rig.R), "--page", PAGE_REL,
                          "--lint"], capture_output=True, text=True, cwd=rig.work)
    same = rig.p(PAGE_REL).read_bytes()
    rig.start(True)                                           # the second start (round 2)
    assert rig.p(PAGE_REL).read_bytes() == same, "setup: the page changed between the lint and the start"
    o = {"round": jread(rig.rf(2)), "own": own.returncode}
    bad = JUDGES["j47b"](o)
    assert not bad, explain("47b", bad)


def test_47c_no_dashboard_script_means_lint_null_and_no_handoff(tmp_path):
    """@claim C-DDS-47 row 47c: no ledger and no pipeline_scripts key: lint null, release exits 0 and says page_linted false, handoff exits 1."""
    rig = Rig(tmp_path, layout="inv")
    rig.page_flow()
    r2 = jread(rig.rf(2))
    res = rig.release()
    pk = packet(rig)
    assert res.rc == 0 and pk is not None, "setup: release wrote no packet: " + res.brief()
    rig.g6()
    h = rig.dc("--handoff-dashboard")
    o = {"round": r2, "release_rc": res.rc, "packet": pk, "handoff": {"rc": h.rc, "answer": h.answer}}
    bad = JUDGES["j47c"](o)
    assert not bad, explain("47c", bad)


def test_47d_a_failing_lint_blocks_release_and_a_passing_one_does_not(tmp_path):
    """@claim C-DDS-47 row 47d: the spy lint exits 1 throughout: release exits 1 and writes nothing; exits 0 throughout: release writes page_linted true."""
    rig = lint_flow(tmp_path, "bad", 1, 1)
    res = rig.release()
    o = {"rc": res.rc, "answer": res.answer, "review": rig.review_files()}
    bad = JUDGES["j47d_block"](o)
    assert not bad, explain("47d failing lint", bad)
    twin = lint_flow(tmp_path, "good", 0, 0)
    res = twin.release()
    o = {"rc": res.rc, "packet": packet(twin)}
    bad = JUDGES["j47d_pass"](o)
    assert not bad, explain("47d passing lint", bad)


# ============================================================================= C-DDS-48 · the release gate
def uniq(items):
    """Drop repeats of one object: items_of can return the same dict twice (the Item rule counts it once)."""
    seen, out = set(), []
    for x in items:
        if id(x) not in seen:
            seen.add(id(x))
            out.append(x)
    return out


def stake_files(rig):
    d = rig.p(STAKE_REL)
    return sorted(str(p.relative_to(rig.R)) for p in d.rglob("*") if p.is_file()) if d.exists() else []


def rev_obs(rig, before, res):
    """A release refusal: the triple plus every file under both review folders."""
    o = obs(res, before, rig.snap())
    o["review"] = rig.review_files()
    o["stake"] = stake_files(rig)
    return o


@judge
def j48(o, *, code=None, groups=()):
    """Refusal triple, each listed group named by a finding of `code`, and nothing under the review folders."""
    p = j_refusal(o)
    for g in groups:
        if not finding(o.get("answer"), code, g):
            p.append("no %s finding names %s" % (code, g))
    if o.get("review"):
        p.append("files under docs/design/review/: %r" % (o["review"],))
    if o.get("stake"):
        p.append("files under .truth/design-review/: %r" % (o["stake"],))
    return p


def released(res, what):
    """A twin release: exit 0 and one JSON line."""
    assert res.rc == 0 and res.answer is not None, "%s: release: %s" % (what, res.brief())


def test_48a_a_missing_group_is_named_for_each_of_the_four(tmp_path):
    """@claim C-DDS-48 row 48a: the result file holds only sources: release exits 1 with group_missing naming the other four, no file."""
    rig = fresh(tmp_path, "a")
    rig.g4()
    rig.p(RESULT_REL).unlink()
    rig.dc("--only", "sources", expect=0)
    assert list(groups_of(rig)) == ["sources"], "setup: the result file holds %r" % list(groups_of(rig))
    before = rig.snap()
    o = rev_obs(rig, before, rig.release())
    bad = JUDGES["j48"](o, code="group_missing", groups=("privacy", "register", "elements", "rounds"))
    assert not bad, explain("48a", bad)
    rig.dc(expect=0)                              # twin: a full DC puts all five groups back
    released(rig.release(), "48a twin")
    assert packet(rig) is not None, "48a twin: no packet"


def test_48b_a_failed_group_reads_not_ok_for_release_though_ready_passed(tmp_path):
    """@claim C-DDS-48 row 48b: 8 words of S-02 planted in notes.md after the grade: release exits 1, group_not_ok names privacy."""
    rig = fresh(tmp_path, "bad")
    rig.round1()
    put(rig.p("docs/design/notes.md"), eight_words(rig.p(".truth/sources/S-02.txt")) + "\n")
    full = rig.dc()
    g = groups_of(rig)
    assert full.rc == 1 and g["privacy"]["ok"] is False and g["register"]["ok"] and g["sources"]["ok"], \
        "setup: full DC rc %s groups %r" % (full.rc, {k: v.get("ok") for k, v in g.items()})
    ready = rig.ready(1)
    assert ready.rc == 0, "setup: ready needs only register and sources: " + ready.brief()
    rig.dc()                                      # the closing full DC: exit 1 (privacy), unread
    before = rig.snap()
    o = rev_obs(rig, before, rig.release())
    bad = JUDGES["j48"](o, code="group_not_ok", groups=("privacy",))
    assert not bad, explain("48b", bad)
    twin = fresh(tmp_path, "twin")                # twin: the same flow with harmless words in notes.md
    twin.round1()
    put(twin.p("docs/design/notes.md"), twin.n.phrase() + "\n")
    twin.finish(1)
    released(twin.release(), "48b twin")


def test_48c_one_changed_byte_of_the_round_page_reads_stale(tmp_path):
    """@claim C-DDS-48 row 48c: one byte of r01-page.md changed: release exits 1, group_stale names rounds, no file."""
    rig = fresh(tmp_path, "c")
    rig.g4()
    page = rig.p(".truth/design-rounds/r01-page.md")
    assert page.is_file(), "setup: the round page does not exist"
    keep = page.read_bytes()
    flip_byte(page)
    assert page.read_bytes() != keep, "setup: the byte did not change"
    before = rig.snap()
    o = rev_obs(rig, before, rig.release())
    bad = JUDGES["j48"](o, code="group_stale", groups=("rounds",))
    assert not bad, explain("48c", bad)
    page.write_bytes(keep)                        # twin: the page bytes come back
    released(rig.release(), "48c twin")


def test_48d_a_design_doc_changed_after_ready_blocks_release(tmp_path):
    """@claim C-DDS-48 row 48d: one byte of the design doc changed and a fresh full DC: release exits 1 and writes no file."""
    rig = fresh(tmp_path, "d")
    rig.g4()
    doc = rig.p(DOC_REL)
    keep = doc.read_bytes()
    flip_byte(doc)
    assert doc.read_bytes() != keep, "setup: the byte did not change"
    rig.dc()                                      # exit 0 or 1: unread
    before = rig.snap()
    o = rev_obs(rig, before, rig.release())
    bad = JUDGES["j48"](o)
    assert not bad, explain("48d", bad)
    doc.write_bytes(keep)                         # twin: the doc bytes come back and a full DC runs
    rig.dc(expect=0)
    released(rig.release(), "48d twin")


def test_48d_a_prelude_edit_outside_every_element_blocks_release_with_every_group_fresh(tmp_path):
    """@claim C-DDS-48 row 48d, mark leg alone: a prelude line added above the first element and a fresh full DC leave all five groups ok and fresh, yet release exits 1 and writes no file; the doc restored gives the twin."""
    rig = fresh(tmp_path, "pre")
    rig.g4()
    doc = rig.p(DOC_REL)
    keep = doc.read_bytes()
    put(doc, rig.n.phrase().encode() + b"\n\n" + keep)
    assert doc.read_bytes() != keep, "setup: the doc bytes did not change"
    full = rig.dc()                               # exit read below, with the groups
    g = groups_of(rig)
    assert full.rc == 0 and g and all(v.get("ok") for v in g.values()), \
        "setup: the prelude line must leave every group ok: rc %s groups %r" % (full.rc, {k: v.get("ok") for k, v in g.items()})
    before = rig.snap()
    o = rev_obs(rig, before, rig.release())
    bad = JUDGES["j48"](o)
    assert not bad, explain("48d prelude", bad)
    a = o.get("answer") or {}
    grp = [f for f in (a.get("findings") or []) if str(f.get("code", "")).startswith("group_")]
    assert not grp, "48d prelude: a group finding blocked release, so the mark compare did not: %r" % grp
    doc.write_bytes(keep)                         # twin: the doc bytes come back and a full DC runs
    rig.dc(expect=0)
    released(rig.release(), "48d prelude twin")


def test_48e_a_failing_design_ready_row_blocks_release(tmp_path):
    """@claim C-DDS-48 row 48e: in L the real gate driver appends a fail row on a one-input set: release exits 1, no file."""
    rig = Rig(tmp_path, ledger=True)
    rig.g1(); rig.g2(); rig.g3()
    rig.g4()
    drv = subprocess.run([sys.executable, "-I", str(rig.p("pipe/gate_phase.py")), "--repo", str(rig.R), "--slug", SLUG,
                          "--stage", "design-ready", "--input", DOC_REL, "--force", "--", sys.executable, "-I", "-c",
                          "import sys; sys.exit(1)"], capture_output=True, text=True, cwd=rig.R)
    assert drv.returncode == 1 and stages(rig, "design-ready")[-1:] == ["fail"], \
        "setup: the driver exited %s, statuses %r, stderr %r" % (drv.returncode, stages(rig, "design-ready"), drv.stderr[:200])
    before = rig.snap()
    o = rev_obs(rig, before, rig.release())
    bad = JUDGES["j48"](o)
    assert not bad, explain("48e", bad)
    twin = Rig(tmp_path / "twin", ledger=True)    # twin: the same repo state without the fail row
    twin.g1(); twin.g2(); twin.g3()
    twin.g4()
    released(twin.release(), "48e twin")


def test_48f_no_ready_mark_gives_the_usage_triple(tmp_path):
    """@claim C-DDS-48 row 48f: G4 with the mark deleted: release exits 2, prints nothing, one stderr line, no change."""
    rig = fresh(tmp_path, "f")
    rig.g4()
    mark = rig.p(MARK_REL)
    keep = mark.read_bytes()
    mark.unlink()
    before = rig.snap()
    res = rig.release()
    o = obs(res, before, rig.snap())
    bad = JUDGES["j_usage"](o)
    assert not bad, explain("48f", bad)
    mark.write_bytes(keep)                        # twin: the mark bytes come back
    twin = rig.release()
    assert twin.rc == 0 and twin.answer is not None, "48f twin: " + twin.brief()


# ============================================================================= C-DDS-49 · the packet
def entry(pk, eid, bh):
    """The items of an element id that also hold the test's block hash (spec words: 'appears once' means one)."""
    return [x for x in uniq(items_of(pk, eid)) if holds_text(x, bh)]


def nonce_in(text):
    """The nonce words (10 letters this run made up) a text holds."""
    return {w for w in words_of(text or "") if w in Nonce._used}


@judge
def j49a(o):
    pk, p = o["packet"], []
    if not isinstance(pk, dict):
        return ["no packet file"]
    if pk.get("schema") != "truth-design-packet/1":
        p.append("schema is %r, wanted truth-design-packet/1" % (pk.get("schema"),))
    if not uniq(items_of(pk, "P-acme-01")):
        p.append("no id P-acme-01")
    ent = entry(pk, "E-X-01", o["bh"])
    if len(ent) != 1:
        p.append("%d entries of E-X-01 hold the test's block hash, wanted 1" % len(ent))
    elif handles_in(ent[0]) != {"ann", "bob"}:
        p.append("stakeholders %s, wanted ann and bob" % sorted(handles_in(ent[0])))
    if not [x for x in uniq(items_of(pk, DOC_REL)) if holds_text(x, o["doc_sha"])]:
        p.append("no item of %s holds the test's sha256" % DOC_REL)
    if not null_page_hash(pk):
        p.append("the page hash does not read JSON null")
    if not holds_text(pk, "S-04"):
        p.append("no cited source id S-04")
    if not linted(pk, False):
        p.append("page_linted is not false")
    return p


@judge
def j49b(o):
    """o: packet_text and private = {label: [nonce words of that private file]}; each label needs words (no vacuous pass)."""
    if not o.get("packet_text"):
        return ["no packet file"]
    p, pw = [], set(words_of(o["packet_text"]))
    for label, ws in sorted(o["private"].items()):
        if not ws:
            p.append("%s holds no nonce word, so the check proves nothing" % label)
        hit = sorted(set(ws) & pw)
        if hit:
            p.append("the packet holds %d nonce word(s) of %s" % (len(hit), label))
    return p


@judge
def j49c(o):
    p = []
    if o["p1_after"] != o["p1_before"]:
        p.append("acme-p01.json changed after the second release")
    pk = o["p2"]
    if not isinstance(pk, dict):
        return p + ["no acme-p02.json"]
    if not uniq(items_of(pk, "P-acme-02")):
        p.append("no id P-acme-02")
    ent = entry(pk, "E-X-01", o["bh_new"])
    if len(ent) != 1:
        p.append("%d entries of E-X-01 hold the edited block's hash, wanted 1" % len(ent))
    return p


@judge
def j49d(o):
    """o: the packet and the privacy Answer of the run with S-03.txt deleted, and the twin's packet (S-03 present)."""
    p = []
    pk, dc, tw = o["packet"], o["dc"], o["twin"]
    if not isinstance(pk, dict) or not isinstance(tw, dict):
        return ["a packet is missing"]
    sk, sc = set(member_nums(pk, "skipped")), set(member_nums(pk, "scanned"))
    tsc = set(member_nums(tw, "scanned"))
    if sk != {1}:
        p.append("skipped is %s, wanted 1" % sorted(sk))
    if len(sc) != 1 or len(tsc) != 1 or min(sc) != min(tsc) - 1:
        p.append("scanned %s, the twin's %s: wanted one less" % (sorted(sc), sorted(tsc)))
    if sk != set(member_nums(dc, "skipped")) or sc != set(member_nums(dc, "scanned")):
        p.append("the packet's counts %s differ from the privacy Answer's %s" % (
            (sorted(sk), sorted(sc)), (sorted(member_nums(dc, "skipped")), sorted(member_nums(dc, "scanned")))))
    return p


@judge
def j49e(o):
    pk, p = o["packet"], []
    if not isinstance(pk, dict):
        return ["no packet file"]
    ent = entry(pk, "E-X-02", o["bh"])
    if len(ent) != 1:
        return ["%d entries of E-X-02 hold the test's block hash, wanted 1" % len(ent)]
    if handles_in(ent[0]) != {"ann", "bob"}:
        p.append("stakeholders %s, wanted ann and bob" % sorted(handles_in(ent[0])))
    return p


def test_49a_the_packet_holds_its_parts_from_the_tests_own_reads(tmp_path):
    """@claim C-DDS-49 row 49a: G5 packet: schema, id, one E-X-01 entry with the test's hash and [ann, bob], the doc sha256, null page hash, S-04, page_linted false."""
    rig = fresh(tmp_path, "a")
    rig.g4()
    rig.g5()
    doc = rig.p(DOC_REL)
    o = {"packet": packet(rig), "bh": block_hash(doc, "E-X-01"), "doc_sha": sha_f(doc)}
    bad = JUDGES["j49a"](o)
    assert not bad, explain("49a", bad)


def test_49b_the_packet_holds_no_private_word(tmp_path):
    """@claim C-DDS-49 row 49b: no nonce word of a private captured file, the people file or the reasons file reaches the packet."""
    rig = fresh(tmp_path, "b")
    n = rig.n
    rig.ok("co", "concern", "add", "--handle", "ann", "--value", "VAL-ann-01", "--cite", "S-02#L7-8",
           "--text", "What if " + n.phrase())
    rig.ok("co", "park", "--concern", "CON-ann-02", "--reason-text", n.words(5), "--cite", "S-01#L7-8")
    rig.g4()
    rig.g5()
    priv = {"captured": set(), "people file": nonce_in(txt(rig.p(".truth/design-cos/acme-people.md"))),
            "reasons file": nonce_in(txt(rig.p(".truth/design-cos/acme-reasons.md")))}
    for rel in (".truth/sources/S-01.md", ".truth/sources/S-02.txt", ".truth/sources/S-03.txt"):
        priv["captured"] |= nonce_in(txt(rig.p(rel)))
    o = {"packet_text": txt(rig.p(REVIEW_REL + "/acme-p01.json")), "private": {k: sorted(v) for k, v in priv.items()}}
    bad = JUDGES["j49b"](o)
    assert not bad, explain("49b", bad)


def test_49c_an_earlier_packet_stays_byte_equal(tmp_path):
    """@claim C-DDS-49 row 49c: after G5 an edit and a next round, a second release writes acme-p02.json and acme-p01.json stays byte-equal."""
    rig = fresh(tmp_path, "c")
    rig.g4()
    rig.g5()
    first = txt(rig.p(REVIEW_REL + "/acme-p01.json"))
    assert first, "setup: acme-p01.json does not exist"
    rig.edit_why("E-X-01")
    bh_new = block_hash(rig.p(DOC_REL), "E-X-01")
    rig.next_round(2, regrade=("E-X-01",))
    res = rig.release()
    assert res.rc == 0, "setup: the second release: " + res.brief()
    o = {"p1_before": first, "p1_after": txt(rig.p(REVIEW_REL + "/acme-p01.json")), "p2": packet(rig, 2), "bh_new": bh_new}
    bad = JUDGES["j49c"](o)
    assert not bad, explain("49c", bad)


def test_49d_the_counts_come_from_the_scan_and_an_absent_file_is_skipped(tmp_path):
    """@claim C-DDS-49 row 49d: S-03.txt deleted: skipped is 1, scanned one less than the twin's, both equal a fresh privacy Answer's."""
    rig = fresh(tmp_path, "d")
    rig.g4()
    rig.p(".truth/sources/S-03.txt").unlink()
    full = rig.dc()
    assert full.rc == 0, "setup: the full DC with S-03.txt absent: " + full.brief()
    priv = rig.dc("--only", "privacy", expect=0)
    rig.g5()
    twin = fresh(tmp_path, "twin")
    twin.g4()
    twin.g5()
    o = {"packet": packet(rig), "dc": priv.answer, "twin": packet(twin)}
    bad = JUDGES["j49d"](o)
    assert not bad, explain("49d", bad)


def test_49e_a_config_signer_joins_the_confirms_handles(tmp_path):
    """@claim C-DDS-49 row 49e: E-X-02 reaches only ann and bob signs it by config: its entry lists exactly ann and bob."""
    rig = fresh(tmp_path, "e", bob_signs=["E-X-02"])
    rig.t["D-X-02"] = "every " + rig.n.phrase()
    rig.ok("co", "decision", "add", "--area", "X", "--title", "u", "--intent", rig.t["D-X-02"], "--concern", "CON-ann-01")
    rig.ok("co", "decision", "confirm", "--id", "D-X-02", "--cite", "S-01#L7-8")
    rig.write_doc([rig.element_text("E-X-01", "t"), rig.element_text("E-X-02", "u", cites="D-X-02", confirms="ann")])
    for grp in ("sources", "register", "elements"):
        rig.dc("--only", grp, expect=0)
    rig.round1(("E-X-01", "E-X-02"))
    rig.finish(1)
    rig.g5()
    o = {"packet": packet(rig), "bh": block_hash(rig.p(DOC_REL), "E-X-02")}
    bad = JUDGES["j49e"](o)
    assert not bad, explain("49e", bad)


# ============================================================================= C-DDS-50 · one readable packet per stakeholder
ASK = "if this held, would your concern be answered?"
YNQ = "yes / no / question"


def stake(rig, who, n=1):
    """A stakeholder file (or the note, who = 'note') of packet n: its text, or None when it does not exist."""
    return txt(rig.p("%s/acme-p%02d-%s.md" % (STAKE_REL, n, who)))


def lines_in(t):
    return (t or "").split("\n")


def runs_of(ws, k=8):
    return {tuple(ws[i:i + k]) for i in range(len(ws) - k + 1)}


def shared_run(ws, private, k=8):
    """True when the word list `ws` holds k consecutive words that the word list `private` holds in the same order."""
    g = runs_of(private, k)
    return any(tuple(ws[i:i + k]) in g for i in range(len(ws) - k + 1))


@judge
def j50a(o):
    t = o["ann"]
    if t is None:
        return ["no acme-p01-ann.md"]
    p, ws = [], set(words_of(t))
    if "E-X-01" not in t:
        p.append("the file does not hold E-X-01")
    for label in ("intent", "concern"):
        if not o[label]:
            p.append("the test holds no %s words, so the check proves nothing" % label)
        miss = [w for w in o[label] if w not in ws]
        if miss:
            p.append("%d of %d nonce words of the %s are missing" % (len(miss), len(o[label]), label))
    if not any(ASK in x.casefold() for x in lines_in(t)):
        p.append("no line holds the question")
    if not any(YNQ in x for x in lines_in(t)):
        p.append("no line holds " + YNQ)
    return p


@judge
def j50a_page(o):
    t = o["pic"]
    if t is None:
        return ["no acme-p01-ann.md after the page flow"]
    if not re.search(r"(?<![0-9A-Za-z])p1(?![0-9A-Za-z])", t):
        return ["the file does not hold p1"]
    return []


@judge
def j50b(o):
    p = []
    for who, other in (("ann", "bob"), ("bob", "ann")):
        t, foreign = o[who], o[other + "_words"]
        if t is None:
            p.append("no acme-p01-%s.md" % who)
            continue
        if not foreign:
            p.append("the test holds no %s words, so the check proves nothing" % other)
        hit = sorted(set(foreign) & set(words_of(t)))
        if hit:
            p.append("%s's file holds %d nonce word(s) of %s's value or concern" % (who, len(hit), other))
    return p


@judge
def j50c(o):
    a, b = o["proposed"], o["confirmed"]
    if a is None or b is None:
        return ["a stakeholder file is missing (%s)" % ("the proposed run" if a is None else "the confirmed twin")]
    p = []
    if not any("proposed" in x.casefold() for x in lines_in(a)):
        p.append("no line holds proposed, though VAL-ann-01 is proposed")
    if "E-X-01" not in b:
        p.append("the twin's file does not hold E-X-01")
    hit = [x for x in lines_in(b) if "proposed" in x.casefold()]
    if hit:
        p.append("%d line(s) of the twin (values confirmed) hold proposed" % len(hit))
    return p


@judge
def j50d(o):
    n = o["note"]
    if n is None:
        return ["no acme-p01-note.md"]
    return [] if n.strip() else ["acme-p01-note.md is empty"]


@judge
def j50e(o):
    p = []
    for name, t in sorted(o["files"].items()):
        if t is None:
            p.append("no file for %s" % name)
    for s, ws in sorted(o["private"].items()):
        if len(ws) < 8:
            p.append("%s holds under 8 words, so the check proves nothing" % s)
    for name, t in sorted(o["files"].items()):
        fw = words_of(t or "")
        for s, ws in sorted(o["private"].items()):
            if shared_run(fw, ws):
                p.append("%s holds a run of 8 words of %s" % (name, s))
    return p


@judge
def j50f(o):
    p = []
    for who in ("ann", "bob"):
        if not o[who]:
            p.append("no file for %s: the check would pass on an empty folder" % who)
    if o["own"]:
        p.append("acme-p01-own.md exists though own is no required signer")
    return p


@judge
def j50g(o):
    p = []
    if o["rc"] != 0:
        p.append("release exit %s, wanted 0" % o["rc"])
    if not o["events"]:
        p.append("the audit log is empty: the wrapper never ran the script")
    bad = sorted({e for e in o["events"] if e.startswith("socket.")})
    if bad:
        p.append("socket events: %s" % ", ".join(bad))
    return p


@judge
def j50h(o):
    """A for-review conflict: release exits 0 and each person's file holds CFL-01."""
    p = []
    if o["rc"] != 0:
        p.append("release exit %s, wanted 0" % o["rc"])
    for who in ("ann", "bob"):
        if o[who] is None:
            p.append("no acme-p01-%s.md" % who)
        elif "CFL-01" not in o[who]:
            p.append("acme-p01-%s.md does not hold CFL-01" % who)
    return p


def test_50a_ann_gets_a_file_with_her_intent_concern_question_and_picture(tmp_path):
    """@claim C-DDS-50 row 50a: G5: acme-p01-ann.md holds E-X-01, its intent and her concern words, the question and the yes / no / question line; after the page flow it holds p1."""
    rig = fresh(tmp_path, "a")
    rig.g4()
    rig.g5()
    o = {"ann": stake(rig, "ann"), "intent": sorted(nonce_in(rig.el["E-X-01"]["intent"])),
         "concern": sorted(nonce_in(rig.t["CON-ann-01"]))}
    bad = JUDGES["j50a"](o)
    assert not bad, explain("50a", bad)
    pg = Rig(Path(tmp_path) / "page", layout="inv")
    pg.page_flow()
    res = pg.release()
    assert res.rc == 0, "setup: release after the page flow: " + res.brief()
    bad = JUDGES["j50a_page"]({"pic": stake(pg, "ann")})
    assert not bad, explain("50a page", bad)


def test_50b_each_file_holds_only_its_own_persons_value_and_concern(tmp_path):
    """@claim C-DDS-50 row 50b: no conflict: ann's file holds no nonce word of VAL-bob-01 or CON-bob-01, and bob's none of VAL-ann-01 or CON-ann-01."""
    rig = fresh(tmp_path, "b")
    rig.g4()
    rig.g5()
    t = rig.t
    o = {"ann": stake(rig, "ann"), "bob": stake(rig, "bob"),
         "ann_words": sorted(nonce_in(t["VAL-ann-01"]) | nonce_in(t["CON-ann-01"])),
         "bob_words": sorted(nonce_in(t["VAL-bob-01"]) | nonce_in(t["CON-bob-01"]))}
    bad = JUDGES["j50b"](o)
    assert not bad, explain("50b", bad)


def test_50b_a_decision_that_ties_one_persons_concern_to_the_others_value_leaks_neither(tmp_path):
    """@claim C-DDS-50 row 50b, cross-person decision: D-X-02 carries ann's concern and bob's value and the element cites it: ann's file holds no nonce word of VAL-bob-01, and bob's none of CON-ann-01 or VAL-ann-01."""
    rig = fresh(tmp_path, "x")
    t = rig.t
    rig.ok("co", "decision", "add", "--area", "X", "--title", "u", "--intent", "every " + rig.n.phrase(),
           "--concern", "CON-ann-01", "--value", "VAL-bob-01")
    rig.ok("co", "decision", "confirm", "--id", "D-X-02", "--cite", "S-01#L5-6")
    rig.write_doc([rig.element_text("E-X-01", "t", cites="D-X-01, D-X-02")])
    for grp in ("sources", "register", "elements"):
        rig.dc("--only", grp, expect=0)
    rig.g4()
    rig.g5()
    o = {"ann": stake(rig, "ann"), "bob": stake(rig, "bob"),
         "ann_words": sorted(nonce_in(t["VAL-ann-01"]) | nonce_in(t["CON-ann-01"])),
         "bob_words": sorted(nonce_in(t["VAL-bob-01"]) | nonce_in(t["CON-bob-01"]))}
    bad = JUDGES["j50b"](o)
    assert not bad, explain("50b cross", bad)
    for who, own in (("ann", "ann_words"), ("bob", "bob_words")):
        assert set(o[own]) & set(words_of(o[who])), \
            "50b cross: %s's file holds none of its own nonce words, so the check proves nothing" % who


def test_50c_a_proposed_value_marks_the_file_and_a_confirmed_one_does_not(tmp_path):
    """@claim C-DDS-50 row 50c: VAL-ann-01 proposed: a line of ann's file holds proposed; both values confirmed with transcript cites: no line does."""
    rig = fresh(tmp_path, "proposed")
    rig.g4()
    rig.g5()
    twin = Rig(Path(tmp_path) / "confirmed")
    twin.g1()
    twin.g2(confirmed=True)
    twin.g3()
    twin.g4()
    twin.g5()
    o = {"proposed": stake(rig, "ann"), "confirmed": stake(twin, "ann")}
    bad = JUDGES["j50c"](o)
    assert not bad, explain("50c", bad)


def test_50d_a_draft_note_exists_and_holds_something(tmp_path):
    """@claim C-DDS-50 row 50d: G5: acme-p01-note.md exists and is non-empty."""
    rig = fresh(tmp_path, "d")
    rig.g4()
    rig.g5()
    bad = JUDGES["j50d"]({"note": stake(rig, "note")})
    assert not bad, explain("50d", bad)


def test_50e_no_file_holds_a_run_of_eight_private_words(tmp_path):
    """@claim C-DDS-50 row 50e: G5: no stakeholder file or note holds 8 consecutive words of S-02.txt, S-03.txt (or S-01.md)."""
    rig = fresh(tmp_path, "e")
    rig.g4()
    rig.g5()
    o = {"files": {w: stake(rig, w) for w in ("ann", "bob", "note")},
         "private": {s: words_of(txt(rig.p(".truth/sources/" + s)) or "") for s in ("S-01.md", "S-02.txt", "S-03.txt")}}
    bad = JUDGES["j50e"](o)
    assert not bad, explain("50e", bad)


def test_50f_the_owner_gets_no_file_when_the_owner_signs_nothing(tmp_path):
    """@claim C-DDS-50 row 50f: G5: acme-p01-own.md does not exist (own is no required signer) while ann's and bob's files do."""
    rig = fresh(tmp_path, "f")
    rig.g4()
    rig.g5()
    o = {w: rig.p("%s/acme-p01-%s.md" % (STAKE_REL, w)).exists() for w in ("own", "ann", "bob")}
    bad = JUDGES["j50f"](o)
    assert not bad, explain("50f", bad)


def test_50g_release_opens_no_socket(tmp_path):
    """@claim C-DDS-50 row 50g: G4: the audit wrapper logs no socket.* event during release (and logs something, so it ran)."""
    rig = fresh(tmp_path, "g")
    rig.g4()
    w = rig.wrapper()
    # The audit wraps only the release script: interpreters it starts run outside the wrapper.
    res = rig.r("rv", "release", wrapper=w)
    assert stake_files(rig), "50g: release wrote no stakeholder file, so a quiet run proves nothing"
    o = {"rc": res.rc, "events": [e[0] for e in read_log(rig.audit)]}
    bad = JUDGES["j50g"](o)
    assert not bad, explain("50g", bad)


def test_50h_a_for_review_conflict_puts_its_id_in_both_files(tmp_path):
    """@claim C-DDS-50 row 50h: a conflict CFL-01 on both people's values, set to send: a full DC, then release exits 0
    and each person's file holds CFL-01."""
    rig = fresh(tmp_path, "h")
    rig.g4()
    rig.conflict()
    rig.ok("co", "conflict", "act", "--id", "CFL-01", "--act", "send", "--reason-text", rig.n.phrase(), "--cite", "S-01#L5-6")
    rig.dc(expect=0)
    res = rig.release()
    o = {"rc": res.rc, "ann": stake(rig, "ann"), "bob": stake(rig, "bob")}
    bad = JUDGES["j50h"](o)
    assert not bad, explain("50h", bad)


# ============================================================================= C-DDS-51 · the element self-links
def l_two(tmp, name):
    """L (ledger = true) with G1 to G3 and the second element E-X-02."""
    rig = Rig(Path(tmp) / name, ledger=True)
    rig.g1(); rig.g2(); rig.g3(two=True)
    return rig


def new_links(rig, before):
    """The link rows the ledger holds beyond `before` (it only appends)."""
    rows = link_rows(rig)
    assert rows[:len(before)] == before, "setup: an earlier link row changed"
    return rows[len(before):]


def block_hashes(rig, ids=("E-X-01", "E-X-02")):
    return {e: block_hash(rig.p(DOC_REL), e) for e in ids}


@judge
def j51a(o):
    p, new, want = [], o["new"], o["want"]
    if len(new) != len(want):
        p.append("%d new link rows, wanted %d" % (len(new), len(want)))
    for eid, h in sorted(want.items()):
        rows = [r for r in new if r.get("from_kind") == "element" and r.get("from_id") == eid
                and r.get("to_kind") == "element" and r.get("to_id") == eid]
        if len(rows) != 1:
            p.append("%d new link rows go from element:%s to itself, wanted 1" % (len(rows), eid))
        elif rows[0].get("pin") != h:
            p.append("the link row of %s holds pin %r, wanted its block hash" % (eid, rows[0].get("pin")))
    for eid in sorted(want):
        if not holds_text(o["pills"], eid):
            p.append("ledger.py pills does not list %s" % eid)
    if not isinstance(o["orphans"], dict):
        p.append("ledger.py orphans printed no answer")
    else:
        for eid in sorted(want):
            if holds_text(o["orphans"].get("orphans"), eid):
                p.append("ledger.py orphans reports %s" % eid)
    return p


@judge
def j51b(o):
    p = j_refusal(o, must_name=("E-X-01",))
    if o.get("review"):
        p.append("files under docs/design/review/: %r" % (o["review"],))
    if o.get("stake"):
        p.append("files under .truth/design-review/: %r" % (o["stake"],))
    return p


@judge
def j51c(o):
    """o: calls (every logged argv after the script path), root (R), want ({id: block hash})."""
    p, links = [], [c for c in o["calls"] if "link" in c]
    for eid, h in sorted(o["want"].items()):
        exact = ["--repo", P(o["root"]), "--slug", "acme", "link", "--from", "element:" + eid, "--to", "element:" + eid,
                 "--pin", h]
        got = [c for c in links if argv_equal(c, exact, o["root"])]
        if len(got) != 1:
            p.append("%d logged link argv equal the exact list of %s, wanted 1" % (len(got), eid))
    if len(links) != len(o["want"]):
        p.append("%d link calls logged, wanted %d" % (len(links), len(o["want"])))
    if any("decision:" in a for c in o["calls"] for a in c):
        p.append("a logged argv holds decision:")
    return p


@judge
def j51d(o):
    """o: calls (spy records with argv, review and stake), count (the number of elements)."""
    p, links = [], [c for c in o["calls"] if "link" in c.get("argv", [])]
    if len(links) != o["count"]:
        p.append("%d link calls logged, wanted %d" % (len(links), o["count"]))
    for i, c in enumerate(links, 1):
        if c.get("review") is None or c.get("stake") is None:
            p.append("link call %d logged no folder listing" % i)
            continue
        if "acme-p01.json" in c["review"]:
            p.append("link call %d: acme-p01.json already existed" % i)
        if any(f.startswith("acme-p01-") for f in c["stake"]):
            p.append("link call %d: a file of acme-p01 already existed under .truth/design-review/" % i)
    return p


def test_51a_release_writes_one_self_link_per_element_and_the_real_ledger_reads_them(tmp_path):
    """@claim C-DDS-51 row 51a: L with two elements: release adds exactly two link rows, each element to itself pinned to its block hash; pills lists both, orphans none."""
    rig = l_two(tmp_path, "a")
    rig.g4(two=True)
    before = link_rows(rig)
    res = rig.release()
    assert res.rc == 0, "setup: release in L: " + res.brief()
    _, pills = rig.ledger_cli("pills")
    _, orphans = rig.ledger_cli("orphans")
    o = {"new": new_links(rig, before), "want": block_hashes(rig), "pills": pills, "orphans": orphans}
    bad = JUDGES["j51a"](o)
    assert not bad, explain("51a", bad)


def test_51b_a_failing_link_stops_release_and_leaves_no_packet_file(tmp_path):
    """@claim C-DDS-51 row 51b: a link stub exits 3 on link: release exits 1 naming E-X-01 and nothing exists under the two review folders."""
    rig = Rig(tmp_path, ledger=True)
    rig.g1(); rig.g2(); rig.g3()
    rig.g4()
    rig.spy("ledger.py", stub={"when": "link", "exit": 3})
    o = obs(rig.release())
    o["review"], o["stake"] = rig.review_files(), stake_files(rig)
    bad = JUDGES["j51b"](o)
    assert not bad, explain("51b", bad)
    shutil.copyfile(rig.realpipe / "ledger.py", rig.p("pipe/ledger.py"))     # twin: the real ledger.py is back
    released(rig.release(), "51b twin")


def test_51c_each_link_call_has_the_exact_argv_and_none_names_a_decision(tmp_path):
    """@claim C-DDS-51 row 51c: a spy at pipe/ledger.py: each logged link argv equals the exact list for its element, and none holds decision:."""
    rig = l_two(tmp_path, "c")
    rig.g4(two=True)
    log = rig.spy("ledger.py")
    res = rig.release()
    assert res.rc == 0, "setup: release in L: " + res.brief()
    o = {"calls": [c["argv"] for c in read_log(log)], "root": str(rig.R), "want": block_hashes(rig)}
    bad = JUDGES["j51c"](o)
    assert not bad, explain("51c", bad)


def test_51d_no_packet_file_exists_at_any_link_call(tmp_path):
    """@claim C-DDS-51 row 51d: the spy records the two review folders at each link call: acme-p01.json and every acme-p01- file are absent each time."""
    rig = l_two(tmp_path, "d")
    rig.g4(two=True)
    log = rig.spy("ledger.py")
    res = rig.release()
    assert res.rc == 0, "setup: release in L: " + res.brief()
    n_el = len(re.findall(r"^####\s+(E-[A-Z0-9]+-\d+)\b", rig.p(DOC_REL).read_text("utf-8"), re.M))
    assert n_el == 2, "setup: the design doc holds %d element headings, wanted 2" % n_el
    o = {"calls": read_log(log), "count": n_el}
    bad = JUDGES["j51d"](o)
    assert not bad, explain("51d", bad)


def test_51_b_o_the_real_ledger_refuses_a_decision_link(tmp_path):
    """@claim C-DDS-51 B_o: the real ledger.py exits 2 on a link to a decision: kind and exits 0 on the same call to an element."""
    R = Path(tmp_path) / "r"
    outside_any_repo(tmp_path)
    R.mkdir()
    subprocess.run(["git", "init", "-q"], cwd=R, check=True, capture_output=True)
    led = PIPE_SRC / "scripts" / "ledger.py"
    assert led.is_file(), "the real ledger.py does not exist"
    pin = sha_b(b"element block bytes")
    assert len(pin) == 64

    def call(to):
        return subprocess.run([sys.executable, "-I", str(led), "--repo", str(R), "--slug", SLUG, "link", "--from",
                               "element:E-X-01", "--to", to, "--pin", pin], capture_output=True, text=True, cwd=tmp_path)
    refused = call("decision:D-X-01")
    assert refused.returncode == 2, "decision link: rc %s out %r err %r" % (refused.returncode, refused.stdout[:200], refused.stderr[:200])
    assert not (R / ".truth/ledger.jsonl").exists(), "the refused call wrote a ledger row"
    twin = call("element:E-X-01")
    assert twin.returncode == 0, "element link (the twin): rc %s out %r err %r" % (twin.returncode, twin.stdout[:200], twin.stderr[:200])


# ============================================================================= B_f self-checks (R6)
# Each known-bad fixture stores recorded observations. The judges of the rows above must read every one of them red
# and the stored good one green. These tests run no script, so they hold today; the row tests carry the red.
def test_44_bf_the_judges_read_the_known_bad_ready_observations_red():
    """@claim C-DDS-44 B_f: rows 44a to 44i: every stored known-bad observation reads red."""
    check_bf("C-DDS-44", "rounds-release", JUDGES, row_ids("44", "i"))


def test_45_bf_the_judges_read_the_known_bad_owner_loop_observations_red():
    """@claim C-DDS-45 B_f: rows 45a to 45h: every stored known-bad observation reads red."""
    check_bf("C-DDS-45", "rounds-release", JUDGES, row_ids("45", "h"))


def test_46_bf_the_judges_read_the_known_bad_picture_observations_red():
    """@claim C-DDS-46 B_f: rows 46a to 46g: every stored known-bad observation reads red."""
    check_bf("C-DDS-46", "rounds-release", JUDGES, row_ids("46", "g"))


def test_47_bf_the_judges_read_the_known_bad_lint_observations_red():
    """@claim C-DDS-47 B_f: rows 47a to 47d: every stored known-bad observation reads red."""
    check_bf("C-DDS-47", "rounds-release", JUDGES, row_ids("47", "d"))


def test_48_bf_the_judges_read_the_known_bad_release_gate_observations_red():
    """@claim C-DDS-48 B_f: rows 48a to 48f: every stored known-bad observation reads red."""
    check_bf("C-DDS-48", "rounds-release", JUDGES, row_ids("48", "f"))


def test_49_bf_the_judges_read_the_known_bad_packet_observations_red():
    """@claim C-DDS-49 B_f: rows 49a to 49e: every stored known-bad observation reads red."""
    check_bf("C-DDS-49", "rounds-release", JUDGES, row_ids("49", "e"))


def test_50_bf_the_judges_read_the_known_bad_stakeholder_file_observations_red():
    """@claim C-DDS-50 B_f: rows 50a to 50h: every stored known-bad observation reads red."""
    check_bf("C-DDS-50", "rounds-release", JUDGES, row_ids("50", "h"))


def test_51_bf_the_judges_read_the_known_bad_self_link_observations_red():
    """@claim C-DDS-51 B_f: rows 51a to 51d: every stored known-bad observation reads red; the fixture also names the live case."""
    check_bf("C-DDS-51", "rounds-release", JUDGES, row_ids("51", "d"))
    fx = load_fixture("C-DDS-51", "rounds-release")
    assert fx["b_o"]["expect_exit"] == 2 and "decision:" in fx["b_o"]["command"], "the fixture names no live case"
