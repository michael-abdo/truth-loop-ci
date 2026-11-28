"""Truth tests for the design-docs skill, lane "register": claims C-DDS-24 .. C-DDS-33.

Claims: 24 the register opens with its two files and writes entry blocks with their labels (five for a value, six
for a concern), 25 values (numbered per handle, proposed by default, confirmed only on the right source), 26 ask-draft writes a local draft and sends
nothing, 27 concerns (What if, the person's own value, never merged, adversarial ones wait for the owner), 28 the
dimension gate (count, trigger, 20-case rounds from another model, waives that hold a reference), 29 decisions
(three-hash headings, concerns required, the owner's Act line, the quantifier note), 30 every owner act needs the
owner's own session cite, 31 every concern rolled or parked and a park gets no ledger row, 32 reason references
(hash + location) and the ignored reasons file, 33 no L4, L5, Pass/fail or Test label or key in anything written.
Spec: docs/specs/design-docs-skill-spec.md. Claims: docs/specs/design-docs-skill-claims.md (sections 0 and 24-33).
Known-bad fixtures: fixtures/known-bad/C-DDS-24.register.json .. C-DDS-33.register.json. Each holds the claim's
setup and expected answer per row, the answers that must read red, and the planted faults (one per Violation item,
a null target and a null oracle) with the rows each must turn red.

How it runs. Each test builds its own repo and working folder under a temp folder (stages G0 to G7 and the ledger
mode L of section 0), runs the five scripts of the skill as `python3 -I <script> --repo R --slug acme ...` from a
folder outside R with a 120 s timeout and PATH as the only environment (plus TZ where a row needs it), and reads the
files back from disk. No test calls a function of the skill, mocks a script or skips: a script that cannot start
fails the row. Speed: each stage G0 .. G7 runs its scripts once per pytest run for a given start state and is kept
as a template; every later test restores its own private copy of that repo (see _Stages), so no test sees another
test's writes. Nonce words are drawn once per run for a template state and fresh for every step a test runs itself.

Own oracles (R17). Every expected value comes from the claims text or from bytes this file computes itself: the
block hash is the sha256 of the block's lines joined by a newline (hashed here, never read from a script); the
waived, reason-reference, label-line and forbidden-key patterns are written from the claims text; the confirm
date comes from the local clock and from the TZ the row sets; ids, counts and nonce words are built here. A
refusal reads as the claims doc's triple: exit 1, an Answer with ok false and exit 1, and a snapshot of the repo
equal before and after. A twin (the same call with the fault removed) stands beside each refusal row so a script
that refuses everything fails too.

Status today. The skill does not exist yet: skills/design-docs/scripts/ holds no script, so every item of this
file fails when it starts a script (`can't open file ...`). The red is real and by design; nothing here skips,
xfails or passes by default. The reasons stay in the rows' own messages, so the first fix shows the next failure.
"""
import ast
import atexit
import copy
import datetime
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

# ----------------------------------------------------------------------------------------------------------
# Paths. The plugin root comes from this file's own place: <plugin>/skills/design-docs/scripts/<this file>.
# ----------------------------------------------------------------------------------------------------------
HERE = Path(__file__).resolve().parent
SPAWN = dds_pycmirror.spawn_dir()   # compiled mirror of the five scripts (same bytes as HERE, no recompile per start)
PLUGIN = Path(__file__).resolve().parents[3]
PIPE_SRC = PLUGIN / "skills" / "pipeline" / "scripts"
SCRIPT_FILES = {
    "SP": "source_pin.py",
    "CO": "design_cos.py",
    "DC": "design_check.py",
    "RO": "design_round.py",
    "RV": "design_review.py",
}
SLUG = "acme"
PEOPLE = ".truth/design-cos/acme-people.md"
REASONS = ".truth/design-cos/acme-reasons.md"
COS_INDEX = "docs/decisions/acme-cos-index.jsonl"
DECISIONS = "docs/decisions/acme-decisions.md"
CONFLICTS = "docs/decisions/acme-conflicts.md"
DIMENSIONS = "docs/decisions/acme-dimensions.jsonl"
DESIGN = "docs/design/acme-design.md"
RESULT = ".truth/design-checks/acme.json"
READY = "docs/design/rounds/acme-ready.json"
ROUND1 = "docs/design/rounds/acme-r01.json"
PACKET1 = "docs/design/review/acme-p01.json"
LOG = "docs/design/review/acme-reviews.jsonl"
MANIFEST = "docs/design/acme-design-handoff.json"
LEDGER = ".truth/ledger.jsonl"
WAIVED = re.compile(r"^waived: [0-9a-f]{64} \S+#RSN-[0-9]{2,}$")
LABEL_LINE = re.compile(r"^\s*(?:(?:[-*+]|#{1,6})\s+)?(?:\*\*|__)?(?:Pass/fail|Failure|L4|L5|Test)(?:\*\*|__)?\s*:", re.I)
FORBIDDEN_KEYS = {"l4", "l5", "test", "pass_fail"}

CONFIG = """schema = "truth-design-docs/1"
{top}read_tools = ["reader-a"]
public_locators = ["pub:*"]
private_models = ["m1", "m3"]
[roots]
pub = "public"
notes = "notes"
[owner]
handle = "own"
[[stakeholders]]
handle = "ann"
role = "lead"
signs = []
channel = "desk"
[[stakeholders]]
handle = "bob"
role = "lead"
signs = []
channel = "desk"
"""

_rng = random.SystemRandom()


# ----------------------------------------------------------------------------------------------------------
# Small helpers: nonce text, hashes, JSON walks, blocks.
# ----------------------------------------------------------------------------------------------------------
def nword():
    """One nonce word: 10 random lowercase letters, fresh each run."""
    return "".join(_rng.choice(string.ascii_lowercase) for _ in range(10))


def sha(text):
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def strings(o):
    """Every string value (not key) at any depth."""
    if isinstance(o, str):
        yield o
    elif isinstance(o, dict):
        for v in o.values():
            yield from strings(v)
    elif isinstance(o, (list, tuple)):
        for v in o:
            yield from strings(v)


def keys_of(o):
    """Every dict key at any depth."""
    if isinstance(o, dict):
        for k, v in o.items():
            yield k
            yield from keys_of(v)
    elif isinstance(o, (list, tuple)):
        for v in o:
            yield from keys_of(v)


def names(ans, text):
    """'The Answer names X': X is a substring of some string value at any depth."""
    return any(text in s for s in strings(ans))


def item_of(ans, key, code, naming=None):
    """A finding (key 'findings') or a note (key 'notes') with this code whose file, id or detail holds naming."""
    got = ans.get(key) if isinstance(ans, dict) else None
    for e in got if isinstance(got, list) else []:
        if isinstance(e, dict) and e.get("code") == code:
            if naming is None or any(naming in str(e.get(k, "")) for k in ("file", "id", "detail")):
                return True
    return False


def has_finding(res, code, naming=None):
    return res.ans is not None and item_of(res.ans, "findings", code, naming)


def has_note(res, code, naming=None):
    return res.ans is not None and item_of(res.ans, "notes", code, naming)


def read(R, rel):
    p = Path(R) / rel
    assert p.is_file(), "expected file is missing: " + rel
    return p.read_text(encoding="utf-8")


def jsonl(R, rel):
    out = []
    for n, line in enumerate(read(R, rel).splitlines(), 1):
        if line.strip():
            try:
                out.append(json.loads(line))
            except ValueError:
                raise AssertionError("%s line %d is not JSON: %r" % (rel, n, line[:80]))
    return out


def block_lines(text, ident, level):
    """The lines of the block that starts at the heading `<level #> <ident>` (spec block rules), or None.
    An element block (level 4) ends before the next heading of level 1-4, any other block (level 3) before the
    next heading of level 1-3."""
    lines = text.splitlines()
    top = 4 if level == 4 else 3
    start = None
    for i, line in enumerate(lines):
        if re.match(r"^#{%d} %s(\s|$)" % (level, re.escape(ident)), line):
            start = i
            break
    if start is None:
        return None
    end = len(lines)
    for j in range(start + 1, len(lines)):
        if re.match(r"^#{1,%d}\s" % top, lines[j]):
            end = j
            break
    return lines[start:end]


def block_hashes(lines, element=False):
    """The acceptable block hashes. Trailing blank lines are dropped for an element block (spec). For a '###'
    block the spec is silent on them (claims doc, open question), so the hash with the blank lines dropped and
    the hash with them kept are both accepted."""
    dropped = list(lines)
    while dropped and not dropped[-1].strip():
        dropped.pop()
    out = {sha("\n".join(dropped))}
    if not element:
        out.add(sha("\n".join(lines)))
    return out


def label(lines, name):
    """The text after the first line that starts with `name:`; None when no line does."""
    for line in lines:
        if line.startswith(name + ":"):
            return line.split(":", 1)[1].strip()
    return None


def reg_block(R, ident, rel=PEOPLE, level=3):
    lines = block_lines(read(R, rel), ident, level)
    assert lines is not None, "no block for %s in %s" % (ident, rel)
    return lines


def reason_refs(R, n):
    """Every acceptable reference string for the RSN-<n> block."""
    lines = reg_block(R, "RSN-%02d" % n, REASONS)
    return {"%s %s#RSN-%02d" % (h, REASONS, n) for h in block_hashes(lines)}


# ----------------------------------------------------------------------------------------------------------
# Running the five scripts and the git helper.
# ----------------------------------------------------------------------------------------------------------
class Res:
    def __init__(self, argv, rc, out, err):
        self.argv, self.rc, self.out, self.err = argv, rc, out, err
        self.ans = None
        lines = [x for x in out.split("\n") if x.strip()]
        if len(lines) == 1:
            try:
                got = json.loads(lines[0])
                self.ans = got if isinstance(got, dict) else None
            except ValueError:
                self.ans = None

    def __str__(self):
        return "rc=%s args=%s stdout=%r stderr=%r" % (self.rc, self.argv[5:], self.out[:500], self.err[:500])


def script_env(tz=None):
    env = {"PATH": os.environ.get("PATH", "/usr/bin:/bin")}
    if tz is not None:
        env["TZ"] = tz
    elif "TZ" in os.environ:
        env["TZ"] = os.environ["TZ"]
    return env


def run_script(script, key, R, args, cwd, tz=None):
    argv = [sys.executable, "-I", "-S", str(script), "--repo", str(R)]
    if key != "SP":
        argv += ["--slug", SLUG]
    argv += [str(a) for a in args]
    try:
        cp = subprocess.run(argv, cwd=str(cwd), env=script_env(tz), capture_output=True, text=True,
                            encoding="utf-8", errors="replace", timeout=120)
    except subprocess.TimeoutExpired:
        return Res(argv, -9, "", "timeout after 120 s")
    return Res(argv, cp.returncode, cp.stdout, cp.stderr)


def git(R, *args):
    env = {"PATH": os.environ.get("PATH", "/usr/bin:/bin"), "HOME": str(Path(R).parent),
           "GIT_CONFIG_NOSYSTEM": "1", "GIT_CONFIG_GLOBAL": os.devnull}
    return subprocess.run(["git", "-C", str(R), *args], env=env, capture_output=True, text=True,
                          encoding="utf-8", errors="replace", timeout=120)


def ignored(R, rel):
    return git(R, "check-ignore", "-q", rel).returncode == 0


def committed_files(R):
    """The files a plain `git add -A` would commit: tracked or untracked, minus ignored."""
    cp = git(R, "ls-files", "-co", "--exclude-standard")
    return sorted(x for x in cp.stdout.split("\n") if x and (Path(R) / x).is_file())


def snap(R):
    """sha256 of every file under R outside .git, plus the folder set."""
    R = Path(R)
    files, dirs = {}, set()
    for dp, dn, fn in os.walk(R):
        if Path(dp) == R and ".git" in dn:
            dn.remove(".git")
        for d in dn:
            dirs.add(str((Path(dp) / d).relative_to(R)))
        for f in fn:
            p = Path(dp) / f
            rel = str(p.relative_to(R))
            files[rel] = "link:" + os.readlink(p) if p.is_symlink() else hashlib.sha256(p.read_bytes()).hexdigest()
    return files, dirs


def changed_paths(before, after):
    fb, db = before
    fa, da = after
    out = {p for p in set(fb) | set(fa) if fb.get(p) != fa.get(p)}
    out |= {"dir:" + d for d in db ^ da}
    return out


def assert_same(before, after, allow=(), what=""):
    bad = sorted(p for p in changed_paths(before, after) if not any(p.startswith(a) for a in allow))
    assert not bad, "%s: the repo changed although nothing may change: %s" % (what, bad[:6])


def assert_ok(res, what=""):
    assert res.rc == 0, "%s: expected exit 0 -- %s" % (what, res)
    assert res.ans is not None, "%s: stdout must hold one JSON line -- %s" % (what, res)
    assert res.ans.get("ok") is True and res.ans.get("exit") == 0, "%s: Answer must read ok true, exit 0 -- %s" % (what, res)
    assert res.out.count("\n") == 1 and res.out.endswith("\n"), "%s: stdout must hold exactly one line -- %s" % (what, res)
    return res.ans


def assert_refusal(res, before, after, allow=(), what=""):
    """Refusal triple: exit 1, an Answer with ok false and exit 1, the snapshot unchanged."""
    assert res.rc == 1, "%s: expected exit 1 -- %s" % (what, res)
    assert res.ans is not None, "%s: stdout must hold one JSON line -- %s" % (what, res)
    assert res.ans.get("ok") is False and res.ans.get("exit") == 1, "%s: Answer must read ok false, exit 1 -- %s" % (what, res)
    assert_same(before, after, allow, what)


def assert_usage(res, before, after, what=""):
    """Usage triple: exit 2, 0-byte stdout, exactly one stderr line without a traceback, snapshot unchanged."""
    assert res.rc == 2, "%s: expected exit 2 -- %s" % (what, res)
    assert res.out == "", "%s: stdout must hold 0 bytes -- %s" % (what, res)
    err = res.err.split("\n")
    if err and err[-1] == "":
        err.pop()
    assert len(err) == 1 and err[0].strip(), "%s: stderr must hold exactly one line -- %s" % (what, res)
    assert "Traceback" not in res.err and "can't open file" not in res.err, "%s: stderr names a crash -- %s" % (what, res)
    assert_same(before, after, (), what)


def local_today():
    return datetime.datetime.now().astimezone().date().isoformat()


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


_stage = _Stages(base=lambda w: w.tmp, root=lambda w: w.R, grow=("words", "reasons", "texts"))


# ----------------------------------------------------------------------------------------------------------
# The scratch repo builder (claims doc 0.2): G0 .. G7 and the variants L and S-05.
# ----------------------------------------------------------------------------------------------------------
class W:
    """One scratch repo R plus a working folder outside it. Builders run inside a test body, never as fixtures,
    so a missing script turns the row red with the failing step named."""

    def __init__(self, tmp_path):
        self.tmp = Path(tmp_path)
        self.R = self.tmp / "repo"
        self.cwd = self.tmp / "work"
        self.cwd.mkdir(parents=True, exist_ok=True)
        self.scripts = SPAWN
        self.words = []
        self.reasons = []
        self.texts = []
        self.tz = None

    # -- nonce text, every word kept so a row can look for it later
    def nw(self, n=1):
        ws = [nword() for _ in range(n)]
        self.words += ws
        return " ".join(ws)

    def nonce_file(self):
        return "".join(self.nw(12) + "\n" for _ in range(10))

    def reason(self):
        text = self.nw(3)
        self.reasons.append(text)
        return text

    # -- running
    def run(self, key, *args):
        return run_script(self.scripts / SCRIPT_FILES[key], key, self.R, args, self.cwd, self.tz)

    def sp(self, *a):
        return self.run("SP", *a)

    def co(self, *a):
        return self.run("CO", *a)

    def dc(self, *a):
        return self.run("DC", *a)

    def ro(self, *a):
        return self.run("RO", *a)

    def rv(self, *a):
        return self.run("RV", *a)

    def must(self, key, *args):
        r = self.run(key, *args)
        assert_ok(r, "%s %s" % (key, " ".join(map(str, args[:4]))))
        return r

    def refused(self, key, *args, allow=()):
        before = snap(self.R)
        r = self.run(key, *args)
        assert_refusal(r, before, snap(self.R), allow, "%s %s" % (key, " ".join(map(str, args[:4]))))
        return r

    def usage(self, key, *args):
        before = snap(self.R)
        r = self.run(key, *args)
        assert_usage(r, before, snap(self.R), "%s %s" % (key, " ".join(map(str, args[:4]))))
        return r

    # -- G0
    @_stage
    def g0(self, top="", ledger=False):
        R = self.R
        R.mkdir(parents=True, exist_ok=True)
        assert git(R, "init", "-q").returncode == 0
        git(R, "config", "user.email", "tester@example.invalid")
        git(R, "config", "user.name", "tester")
        for rel in ("notes/ann.txt", "notes/bob.txt", "public/a.txt"):
            (R / rel).parent.mkdir(parents=True, exist_ok=True)
            (R / rel).write_text(self.nonce_file(), encoding="utf-8")
        if ledger:
            top += 'ledger = true\npipeline_scripts = "pipe"\n'
            (R / "pipe").mkdir()
            for p in sorted(PIPE_SRC.glob("*.py")):
                if not p.name.startswith("test_") and p.name != "dashboard.py":
                    shutil.copyfile(p, R / "pipe" / p.name)
        (R / ".truth").mkdir(exist_ok=True)
        (R / ".truth" / "design-docs.toml").write_text(CONFIG.format(top=top), encoding="utf-8")
        return self

    # -- G1
    def pin(self, kind, locator, ext, data, model, tool=None):
        sid = self.must("SP", "next-id").ans["id"]
        (self.R / ".truth" / "sources").mkdir(parents=True, exist_ok=True)
        rel = ".truth/sources/%s.%s" % (sid, ext)
        (self.R / rel).write_bytes(data)
        args = ["add", "--id", sid, "--kind", kind, "--locator", locator, "--file", rel, "--model", model]
        if tool:
            args += ["--tool", tool]
        self.must("SP", *args)
        return sid

    @_stage
    def g1(self, extra_sessions=()):
        """S-01 session own-01, S-02/S-03 transcripts, S-04 system; then the pins named in extra_sessions
        (S-05: session:ann-01; S-06: session:owner-01), then DC --only sources exits 0."""
        R = self.R
        self.pin("session", "session:own-01", "md", self.nonce_file().encode(), "m1")
        self.pin("transcript", "notes:ann.txt", "txt", (R / "notes/ann.txt").read_bytes(), "m1")
        self.pin("transcript", "notes:bob.txt", "txt", (R / "notes/bob.txt").read_bytes(), "m1")
        self.pin("system", "pub:a.txt", "txt", (R / "public/a.txt").read_bytes(), "m2", tool="reader-a")
        for loc in extra_sessions:
            self.pin("session", loc, "md", self.nonce_file().encode(), "m1")
        self.must("DC", "--only", "sources")
        return self

    # -- G2
    def value(self, handle, cite, status=None, text=None):
        text = text or self.nw(4)
        self.texts.append(text)
        args = ["value", "add", "--handle", handle, "--text", text, "--cite", cite]
        if status:
            args += ["--status", status]
        return self.must("CO", *args)

    def concern(self, handle, val, cite, text=None):
        text = text or "What if " + self.nw(4)
        self.texts.append(text)
        return self.must("CO", "concern", "add", "--handle", handle, "--value", val, "--cite", cite, "--text", text)

    @_stage
    def g2(self, extra=0, decide=True, confirm=True, check=True, stakeholder_status=None, opened=False):
        """The register. extra adds that many more concerns (ann-02, bob-02, ann-03 ...) to D-X-01 so the
        decision holds 2 + extra concerns. decide=False stops before `decision add`."""
        if not opened:
            self.must("CO", "open")
        self.value("own", "S-01#L1-2", "confirmed")
        self.value("ann", "S-02#L1-2", stakeholder_status)
        self.value("bob", "S-03#L1-2", stakeholder_status)
        cons = ["CON-ann-01", "CON-bob-01"]
        self.concern("ann", "VAL-ann-01", "S-02#L3-4")
        self.concern("bob", "VAL-bob-01", "S-03#L3-4")
        for i in range(extra):
            h = ("ann", "bob")[i % 2]
            n = i // 2 + 2
            self.concern(h, "VAL-%s-01" % h, "S-0%d#L3-4" % (2 if h == "ann" else 3))
            cons.append("CON-%s-%02d" % (h, n))
        if decide:
            args = ["decision", "add", "--area", "X", "--title", "t", "--intent", "every " + self.nw(4)]
            for c in cons:
                args += ["--concern", c]
            self.must("CO", *args)
            if confirm:
                self.must("CO", "decision", "confirm", "--id", "D-X-01", "--cite", "S-01#L5-6")
        if check:
            self.must("DC", "--only", "sources")
            self.must("DC", "--only", "register")
        return self

    # -- G3
    def element_text(self, ident="E-X-01", title="t", cites="D-X-01"):
        return ("#### %s · %s\nCites: %s\nIntent: every %s\nDecision: %s (S-04#L1-2)\nWhy this one: %s\n"
                "What the other costs: %s\nWhat this one costs: %s\nConfirms (draft): ann, bob\n"
                % (ident, title, cites, self.nw(4), self.nw(4), self.nw(4), self.nw(4), self.nw(4)))

    @_stage
    def g3(self, check=True):
        (self.R / "docs/design").mkdir(parents=True, exist_ok=True)
        (self.R / DESIGN).write_text(self.element_text(), encoding="utf-8")
        if check:
            for grp in ("sources", "register", "elements"):
                self.must("DC", "--only", grp)
        return self

    # -- G4
    def open_round(self):
        """A full DC (exit unread), then RO start for round 1 (the step gate needs the groups closed)."""
        self.dc()
        return self.must("RO", "start", "--drafter-model", "m1", "--cause", "S-04#L1-2")

    @_stage
    def g4(self, ready=True, grade_extra=()):
        self.open_round()
        self.must("RO", "question", "add", "--round", "1", "--element", "E-X-01", "--kind", "restate", "--text", self.nw(5))
        self.must("RO", "answer", "--round", "1", "--question", "Q-r01-01", "--kind", "answer", "--text", self.nw(12))
        call = self.must("RO", "call", "--round", "1", "--role", "grader", "--model", "m3",
                         "--input", "A-r01-01", "--input", "E-X-01").ans["call"]
        self.must("RO", "grade", "--round", "1", "--question", "Q-r01-01", "--answer", "A-r01-01",
                  "--grade", "match", "--call", call, "--support", "L1-2", *grade_extra)
        if ready:
            self.must("DC")
            self.must("RO", "ready", "--round", "1")
            self.must("DC")
        return self

    # -- G5, G6, G7
    @_stage
    def g5(self):
        self.must("RV", "release")
        return self

    @_stage
    def g6(self):
        self.must("RV", "record", "--packet", "P-acme-01", "--element", "E-X-01", "--handle", "ann",
                  "--verdict", "yes", "--cite", "S-02#L5-6")
        self.must("RV", "record", "--packet", "P-acme-01", "--element", "E-X-01", "--handle", "bob",
                  "--verdict", "yes", "--cite", "S-03#L5-6")
        self.must("DC", "--signoff")
        return self

    @_stage
    def g7(self):
        self.must("DC", "--handoff")
        self.must("DC", "--handoff", "--check")
        return self

    def through(self, stage, **kw):
        """Build G0 .. stage (an int 0-7). kw: top, ledger, extra_sessions."""
        self.g0(kw.get("top", ""), kw.get("ledger", False))
        if stage >= 1:
            self.g1(kw.get("extra_sessions", ()))
        if stage >= 2:
            self.g2(extra=kw.get("extra", 0))
        if stage >= 3:
            self.g3()
        if stage >= 4:
            self.g4()
        if stage >= 5:
            self.g5()
        if stage >= 6:
            self.g6()
        if stage >= 7:
            self.g7()
        return self


@pytest.fixture
def w(tmp_path):
    return W(tmp_path)


# ======================================================================================================
# C-DDS-24  Register: open, owner first, entry blocks, an index with no text            (R-DDS-14)
# ======================================================================================================
G2_ENTRIES = ["VAL-own-01", "VAL-ann-01", "VAL-bob-01", "CON-ann-01", "CON-bob-01"]


def test_c_dds_24a_open_creates_people_file_and_cos_index(w):
    """@claim C-DDS-24 -- 24a: `CO open` at G1 creates the people file and the cos index (neither existed before)."""
    w.g0().g1()
    assert not (w.R / PEOPLE).exists() and not (w.R / COS_INDEX).exists()
    w.must("CO", "open")
    assert (w.R / PEOPLE).is_file(), "CO open wrote no people file at " + PEOPLE
    assert (w.R / COS_INDEX).is_file(), "CO open wrote no cos index at " + COS_INDEX


def test_c_dds_24b_blocks_hold_their_labels_and_index_lines_match_block_hashes(w):
    """@claim C-DDS-24 -- 24b: after G2 each VAL block holds five labels (person, layer, status, cite, text) and each
    CON block those five plus value, each cos index line has exactly the six keys, and block_sha256 equals the test's
    own block hash. For a '###' block the spec is silent on trailing blank lines, so the hash with them dropped and
    with them kept both pass."""
    w.g0().g1().g2()
    index = jsonl(w.R, COS_INDEX)
    assert sorted(e.get("id") for e in index) == sorted(G2_ENTRIES), "index ids: %s" % [e.get("id") for e in index]
    for ent in index:
        assert set(ent) == {"id", "handle", "layer", "status", "cite", "block_sha256"}, "index keys: %s" % sorted(ent)
        lines = reg_block(w.R, ent["id"])
        need = ("person", "layer", "status", "cite", "text") + (("value",) if ent["id"].startswith("CON-") else ())
        for lab in need:
            assert label(lines, lab) is not None, "%s block lacks a `%s:` line" % (ent["id"], lab)
        assert label(lines, "layer") == ("L1" if ent["id"].startswith("VAL-") else "L2"), ent["id"]
        assert label(lines, "status") in ("proposed", "confirmed"), ent["id"]
        assert ent["block_sha256"] in block_hashes(lines), "block_sha256 of %s differs from the block bytes" % ent["id"]


def test_c_dds_24c_unknown_handle_is_refused(w):
    """@claim C-DDS-24 -- 24c: `value add --handle zed` (unknown) gives the refusal triple; twin: the same call
    with handle ann exits 0."""
    w.g0().g1()
    w.must("CO", "open")
    w.value("own", "S-01#L1-2")
    text = w.nw(4)
    w.refused("CO", "value", "add", "--handle", "zed", "--text", text, "--cite", "S-02#L1-2")
    w.must("CO", "value", "add", "--handle", "ann", "--text", text, "--cite", "S-02#L1-2")


def test_c_dds_24d_stakeholder_before_owner_is_refused(w):
    """@claim C-DDS-24 -- 24d: on G1 plus `CO open`, ann's first value gives the refusal triple; after the owner's
    VAL-own-01 the same call exits 0 (a script that refuses every stakeholder entry fails the twin)."""
    w.g0().g1()
    w.must("CO", "open")
    text = w.nw(4)
    w.refused("CO", "value", "add", "--handle", "ann", "--text", text, "--cite", "S-02#L1-2")
    # The index no longer sits empty, but it holds no entry of the owner: an adversarial concern has no person,
    # so it never counts as the owner's first entry and ann's value stays refused.
    w.must("CO", "concern", "add", "--adversarial", "--text", "What if " + w.nw(3), "--cite", "S-01#L7-8")
    w.refused("CO", "value", "add", "--handle", "ann", "--text", text, "--cite", "S-02#L1-2")
    w.value("own", "S-01#L1-2")
    w.must("CO", "value", "add", "--handle", "ann", "--text", text, "--cite", "S-02#L1-2")


def test_c_dds_24e_missing_or_unknown_cite_is_refused(w):
    """@claim C-DDS-24 -- 24e: `value add` with no `--cite`, and with `--cite S-99#L1-2`, each give the refusal
    triple; twin: a known cite exits 0."""
    w.g0().g1()
    w.must("CO", "open")
    text = w.nw(4)
    w.refused("CO", "value", "add", "--handle", "own", "--text", text)
    w.refused("CO", "value", "add", "--handle", "own", "--text", text, "--cite", "S-99#L1-2")
    w.must("CO", "value", "add", "--handle", "own", "--text", text, "--cite", "S-01#L1-2")


def test_c_dds_24f_index_holds_no_entry_text_and_people_file_is_ignored(w):
    """@claim C-DDS-24 -- 24f: after G2 the cos index holds no nonce word of any entry text (the words sit in the
    people file, so the absence is not vacuous), and `git check-ignore -q` succeeds for the people file."""
    w.g0().g1().g2()
    people = read(w.R, PEOPLE)
    mine = [x for t in w.texts for x in re.findall(r"[a-z]{10}", t)]
    assert len(mine) >= 20
    for word in mine:
        assert word in people, "entry text %s is not in the people file" % word
    index = read(w.R, COS_INDEX)
    leaked = [x for x in w.words if x in index]
    assert not leaked, "the cos index holds %d nonce word(s), e.g. %s" % (len(leaked), leaked[0])
    assert ignored(w.R, PEOPLE), "git does not ignore " + PEOPLE


def test_c_dds_24g_commit_register_moves_people_file_into_docs(w):
    """@claim C-DDS-24 -- 24g: with `commit_register = true`, `CO open` writes docs/decisions/acme-people.md, git
    does not ignore it, and after G2 `DC --only privacy` exits 0."""
    w.g0("commit_register = true\n").g1()
    w.must("CO", "open")
    rel = "docs/decisions/acme-people.md"
    assert (w.R / rel).is_file(), "no people file at " + rel
    assert not ignored(w.R, rel), "git ignores " + rel
    w.g2(opened=True)
    w.must("DC", "--only", "privacy")


def test_c_dds_24h_register_input_needs_a_private_model_even_when_committed(w):
    """@claim C-DDS-24 -- 24h: with `commit_register = true`, `RO call --role reader --model m2 --input REGISTER`
    (m2 is off private_models) gives the refusal triple; twin: --model m3 exits 0."""
    w.g0("commit_register = true\n").g1().g2()
    w.open_round()
    w.refused("RO", "call", "--round", "1", "--role", "reader", "--model", "m2", "--input", "REGISTER")
    w.must("RO", "call", "--round", "1", "--role", "reader", "--model", "m3", "--input", "REGISTER")


# ======================================================================================================
# C-DDS-25  Values: numbered per handle, proposed by default, confirmed only on the right source (R-DDS-15)
# ======================================================================================================
def test_c_dds_25a_values_number_per_handle(w):
    """@claim C-DDS-25 -- 25a: after G2 a second ann value prints VAL-ann-02, a second bob value VAL-bob-02 and
    the owner's next VAL-own-02 (numbering never shared across handles); each block exists."""
    w.g0().g1().g2()
    for handle, cite, want in (("ann", "S-02#L5-6", "VAL-ann-02"), ("bob", "S-03#L5-6", "VAL-bob-02"),
                               ("own", "S-01#L5-6", "VAL-own-02")):
        r = w.value(handle, cite)
        assert names(r.ans, want), "the Answer does not name %s: %s" % (want, r)
        assert block_lines(read(w.R, PEOPLE), want, 3) is not None, "no block for " + want


def test_c_dds_25b_default_status_is_proposed(w):
    """@claim C-DDS-25 -- 25b: G2's VAL-ann-01 block holds `status: proposed` (and so does bob's, added the same
    way); the owner's, added with --status confirmed, reads confirmed."""
    w.g0().g1().g2()
    assert label(reg_block(w.R, "VAL-ann-01"), "status") == "proposed"
    assert label(reg_block(w.R, "VAL-bob-01"), "status") == "proposed"
    assert label(reg_block(w.R, "VAL-own-01"), "status") == "confirmed"


def test_c_dds_25c_stakeholder_confirmed_needs_a_transcript(w):
    """@claim C-DDS-25 -- 25c: `--handle ann --status confirmed --cite S-05#L1-2` (S-05 = session:ann-01) gives
    the refusal triple; `--cite S-02#L5-6` (ann's transcript) exits 0 with `status: confirmed`."""
    w.g0().g1(extra_sessions=("session:ann-01",)).g2()
    text = w.nw(4)
    w.refused("CO", "value", "add", "--handle", "ann", "--text", text, "--cite", "S-05#L1-2", "--status", "confirmed")
    # S-05 is a session and fails earlier, at the session rule. These two cites are no session: a system source
    # (S-04) and an mcp source, so the transcript rule itself decides a confirmed stakeholder value.
    mcp = w.pin("mcp", '{"args":{"q":1},"tool":"reader-a"}', "txt", w.nonce_file().encode(), "m1", tool="reader-a")
    w.must("DC", "--only", "sources")
    for sid in ("S-04", mcp):
        w.refused("CO", "value", "add", "--handle", "ann", "--text", text, "--cite", sid + "#L1-2", "--status", "confirmed")
    w.must("CO", "value", "add", "--handle", "ann", "--text", text, "--cite", "S-02#L5-6", "--status", "confirmed")
    assert label(reg_block(w.R, "VAL-ann-02"), "status") == "confirmed"


def test_c_dds_25d_stakeholder_value_on_a_session_is_refused_at_any_status(w):
    """@claim C-DDS-25 -- 25d: `--handle ann --cite S-05#L1-2` with no status gives the refusal triple; twin: the
    same call cited to ann's transcript S-02 exits 0 as proposed."""
    w.g0().g1(extra_sessions=("session:ann-01",)).g2()
    text = w.nw(4)
    w.refused("CO", "value", "add", "--handle", "ann", "--text", text, "--cite", "S-05#L1-2")
    w.must("CO", "value", "add", "--handle", "ann", "--text", text, "--cite", "S-02#L1-2")
    assert label(reg_block(w.R, "VAL-ann-02"), "status") == "proposed"


def test_c_dds_25e_owner_confirmed_needs_the_owners_own_session(w):
    """@claim C-DDS-25 -- 25e: `--handle own --status confirmed` gives the refusal triple with `--cite S-05#L1-2`
    (another handle's session) and with `--cite S-02#L1-2` (a transcript), and exits 0 with `--cite S-01#L1-2`."""
    w.g0().g1(extra_sessions=("session:ann-01",)).g2()
    text = w.nw(4)
    w.refused("CO", "value", "add", "--handle", "own", "--text", text, "--cite", "S-05#L1-2", "--status", "confirmed")
    w.refused("CO", "value", "add", "--handle", "own", "--text", text, "--cite", "S-02#L1-2", "--status", "confirmed")
    w.must("CO", "value", "add", "--handle", "own", "--text", text, "--cite", "S-01#L1-2", "--status", "confirmed")
    assert label(reg_block(w.R, "VAL-own-02"), "status") == "confirmed"


def test_c_dds_25f_proposed_value_gives_a_note_never_a_finding(w):
    """@claim C-DDS-25 -- 25f: the full DC after G4 exits 0 with a note `built_on_proposed` naming E-X-01 and no
    such finding; the twin flow (VAL-ann-01 and VAL-bob-01 added `--status confirmed` on transcript cites)
    carries no such note, so a constant note fails."""
    w.through(4)
    r = w.dc()
    assert_ok(r, "full DC after G4")
    assert has_note(r, "built_on_proposed", "E-X-01"), "no built_on_proposed note naming E-X-01: %s" % r
    assert not has_finding(r, "built_on_proposed"), "built_on_proposed reported as a finding"
    twin = W(w.tmp / "twin")
    twin.g0().g1().g2(stakeholder_status="confirmed").g3().g4()
    r2 = twin.dc()
    assert_ok(r2, "twin full DC after G4")
    assert not has_note(r2, "built_on_proposed"), "the twin flow still carries built_on_proposed: %s" % r2


# ======================================================================================================
# C-DDS-26  ask-draft writes a local draft and sends nothing                                   (R-DDS-16)
# ======================================================================================================
ASK_ANN = ".truth/design-cos/acme-ask-ann.md"

# The audit wrapper of claims 0.3: `python3 -I <wrapper> <script> <args...>`. It installs sys.addaudithook, logs
# every open, import, socket.* and subprocess.Popen event to a file outside R, then runs the script as __main__.
AUDIT_WRAPPER = '''import json, runpy, sys
_log = open(%r, "a", buffering=1)
def _hook(event, args):
    if event in ("open", "import", "subprocess.Popen") or event.startswith("socket."):
        try:
            _log.write(json.dumps([event, [repr(a)[:300] for a in args]]) + "\\n")
        except Exception:
            pass
sys.addaudithook(_hook)
_script = sys.argv[1]
sys.argv = sys.argv[1:]
runpy.run_path(_script, run_name="__main__")
'''


def drop_at(ans):
    return {k: v for k, v in ans.items() if k != "at"}


def test_c_dds_26a_ask_draft_writes_the_file_and_answers_with_its_path(w):
    """@claim C-DDS-26 -- 26a: at G2 `CO ask-draft --handle ann` writes .truth/design-cos/acme-ask-ann.md; the
    Answer's keys include ok, exit and path (the standard Answer may also carry at), path names that file, and the
    Answer holds no nonce word."""
    w.through(2)
    assert not (w.R / ASK_ANN).exists()
    r = w.must("CO", "ask-draft", "--handle", "ann")
    assert (w.R / ASK_ANN).is_file(), "no draft file at " + ASK_ANN
    assert (w.R / ASK_ANN).stat().st_size > 0, "the draft file is empty"
    assert {"ok", "exit", "path"} <= set(r.ans), "Answer keys: %s" % sorted(r.ans)
    assert isinstance(r.ans["path"], str) and ASK_ANN in r.ans["path"], "path does not name the draft: %r" % r.ans["path"]
    leaked = [x for x in w.words if names(r.ans, x)]
    assert not leaked, "the Answer holds nonce text: %s" % leaked[:1]


def test_c_dds_26b_ask_draft_unknown_handle_is_refused(w):
    """@claim C-DDS-26 -- 26b: `--handle zed` gives the refusal triple; twin: `--handle ann` exits 0."""
    w.through(2)
    w.refused("CO", "ask-draft", "--handle", "zed")
    w.must("CO", "ask-draft", "--handle", "ann")


def test_c_dds_26c_ask_draft_opens_no_socket(w):
    """@claim C-DDS-26 -- 26c: the audit wrapper logs no `socket.*` event during the 26a call, and the wrapped
    Answer equals an unwrapped run's Answer apart from `at`. The wrapper log must show the run was watched."""
    w.through(2)
    plain = w.must("CO", "ask-draft", "--handle", "ann")
    (w.R / ASK_ANN).unlink()
    log = w.tmp / "audit.log"
    wrapper = w.tmp / "audit_wrapper.py"
    wrapper.write_text(AUDIT_WRAPPER % str(log), encoding="utf-8")
    argv = [sys.executable, "-I", "-S", str(wrapper), str(HERE / SCRIPT_FILES["CO"]), "--repo", str(w.R), "--slug", SLUG,
            "ask-draft", "--handle", "ann"]
    cp = subprocess.run(argv, cwd=str(w.cwd), env=script_env(), capture_output=True, text=True, encoding="utf-8",
                        errors="replace", timeout=120)
    res = Res(argv, cp.returncode, cp.stdout, cp.stderr)
    assert_ok(res, "wrapped ask-draft")
    assert log.is_file(), "the audit wrapper wrote no log"
    events = [json.loads(x) for x in log.read_text(encoding="utf-8").splitlines() if x.strip()]
    assert any(e[0] == "import" for e in events), "the wrapper saw no import event: the run was not watched"
    assert any(e[0] == "open" and "acme-ask-ann.md" in e[1][0] for e in events), "the run never opened the draft"
    socks = [e[0] for e in events if e[0].startswith("socket.")]
    assert not socks, "ask-draft raised socket events: %s" % socks[:3]
    assert drop_at(res.ans) == drop_at(plain.ans), "wrapped Answer differs from the unwrapped one"


SEND_ROOTS = {"smtplib", "socket", "http", "urllib", "ssl", "ftplib"}
SEND_NAMES = {"send", "sendmail", "send_message", "post", "urlopen"}
BARE_SEND_NAMES = {"sendmail", "send_message", "urlopen"}  # send and post match as attributes only
DYNAMIC_CALLS = {"getattr", "__import__", "import_module"}


def send_sites(src, name="<src>"):
    """(file, line, what) for every site in the source text src that can reach send machinery."""
    tree = ast.parse(src, filename=name)
    hits = []
    for n in ast.walk(tree):
        if isinstance(n, ast.Import):
            hits += [(name, n.lineno, a.name) for a in n.names if a.name.split(".")[0] in SEND_ROOTS]
        elif isinstance(n, ast.ImportFrom):
            if (n.module or "").split(".")[0] in SEND_ROOTS:
                hits.append((name, n.lineno, n.module))
        elif isinstance(n, ast.Attribute) and n.attr in SEND_NAMES:
            hits.append((name, n.lineno, "." + n.attr))
        elif isinstance(n, ast.Name) and isinstance(n.ctx, ast.Load) and (
                n.id in BARE_SEND_NAMES or n.id in SEND_ROOTS):
            hits.append((name, n.lineno, n.id))
        elif isinstance(n, ast.Call):
            f = n.func
            fn = f.id if isinstance(f, ast.Name) else (f.attr if isinstance(f, ast.Attribute) else None)
            if fn in DYNAMIC_CALLS:
                for a in n.args:
                    if isinstance(a, ast.Constant) and isinstance(a.value, str) and (
                            a.value in SEND_NAMES or a.value.split(".")[0] in SEND_ROOTS):
                        hits.append((name, n.lineno, "%s(%r)" % (fn, a.value)))
    return hits


def test_c_dds_26d_no_script_imports_smtplib_or_calls_a_send_attribute(w):
    """@claim C-DDS-26 -- 26d: an AST walk of the five scripts finds no send machinery: no import, or from-import,
    of a root in smtplib, socket, http, urllib, ssl or ftplib; no attribute named send, sendmail, send_message, post
    or urlopen; no bare name sendmail, send_message or urlopen, and no bare use of a root name; and no getattr,
    __import__ or import_module call that names one of those. A positive control (seven planted sites, each flagged)
    and a clean control (none flagged) check the walk itself. A missing, unparsable or function-less script fails the
    row. Calls built from a variable name are outside this walk; subprocess stays with R-DDS-13."""
    pos = ("import smtplib\nfrom urllib.request import urlopen\nurlopen(x)\nobj.send(1)\n"
           "socket.socket()\ngetattr(obj, 'send')\n__import__('smtplib')\n")
    neg = "# smtplib send\nnote = 'send smtplib later'\nproc.send_signal(2)\nlen(my_post_count)\n"
    assert {h[1] for h in send_sites(pos, "control")} == {1, 2, 3, 4, 5, 6, 7}, "the walk misses a planted send site"
    assert send_sites(neg, "control") == [], "the walk flags a harmless line"
    hits = []
    for name in SCRIPT_FILES.values():
        path = HERE / name
        assert path.is_file(), "script file is missing: " + name
        src = path.read_text(encoding="utf-8")
        tree = ast.parse(src, filename=name)
        assert any(isinstance(n, ast.FunctionDef) for n in ast.walk(tree)), name + " holds no function"
        hits += send_sites(src, name)
    assert not hits, "send machinery found: %s" % hits[:4]


def test_c_dds_26e_a_stakeholder_email_key_is_a_usage_error(w):
    """@claim C-DDS-26 -- 26e: a stakeholder key `email = "x"` in the config gives the usage triple; twin: the
    config as it was gives exit 0 and one JSON line."""
    w.through(2)
    cfg = w.R / ".truth" / "design-docs.toml"
    good = cfg.read_text(encoding="utf-8")
    bad = good.replace('channel = "desk"\n', 'channel = "desk"\nemail = "x"\n', 1)
    assert bad != good
    cfg.write_text(bad, encoding="utf-8")
    # The edit alone breaks the sources fingerprint, so the step gate ("intake is not finished") would answer
    # first. Re-run the sources group on the edited config (exit unread: it may stamp or refuse) so the gate
    # holds whatever the config rule does, then ask: the answer must name the stakeholder table.
    w.dc("--only", "sources")
    r = w.usage("CO", "ask-draft", "--handle", "ann")
    assert "stakeholder" in r.err.lower(), "the usage line does not name the stakeholder table: %s" % r
    assert "intake" not in r.err.lower(), "the step gate answered, not the config rule: %s" % r
    cfg.write_text(good, encoding="utf-8")
    w.must("DC", "--only", "sources")
    twin = w.co("ask-draft", "--handle", "ann")
    assert twin.rc == 0 and twin.ans is not None and twin.out.count("\n") == 1, "twin: %s" % twin


# ======================================================================================================
# C-DDS-27  Concerns: "What if", the person's own value, never merged; adversarial wait    (R-DDS-17)
# ======================================================================================================
def vals(w):
    """G1 plus `CO open`, VAL-own-01, VAL-ann-01 and VAL-bob-01 (no concerns yet)."""
    w.must("CO", "open")
    w.value("own", "S-01#L1-2", "confirmed")
    w.value("ann", "S-02#L1-2")
    w.value("bob", "S-03#L1-2")


def con(w, handle, val, cite, text):
    return ["concern", "add", "--handle", handle, "--value", val, "--cite", cite, "--text", text]


def test_c_dds_27a_concern_for_an_unknown_handle_and_value_is_refused(w):
    """@claim C-DDS-27 -- 27a: `--handle zed --value VAL-zed-01` gives the refusal triple; so does a known handle
    with a value that does not exist (`--handle ann --value VAL-ann-09`), so one check cannot hide behind the
    other; twin: ann with her own VAL-ann-01 exits 0."""
    w.g0().g1()
    vals(w)
    text = "What if " + w.nw(3)
    w.refused("CO", *con(w, "zed", "VAL-zed-01", "S-02#L3-4", text))
    w.refused("CO", *con(w, "ann", "VAL-ann-09", "S-02#L3-4", text))
    w.must("CO", *con(w, "ann", "VAL-ann-01", "S-02#L3-4", text))


def test_c_dds_27b_concern_on_another_handles_value_is_refused(w):
    """@claim C-DDS-27 -- 27b: `--handle ann --value VAL-bob-01` gives the refusal triple; twin: `--value
    VAL-ann-01` exits 0."""
    w.g0().g1()
    vals(w)
    text = "What if " + w.nw(3)
    w.refused("CO", *con(w, "ann", "VAL-bob-01", "S-02#L3-4", text))
    w.must("CO", *con(w, "ann", "VAL-ann-01", "S-02#L3-4", text))


def test_c_dds_27c_text_must_start_with_what_if_and_a_space(w):
    """@claim C-DDS-27 -- 27c: the texts `Will <nonce> break?`, `what if <nonce>` and `What if<nonce>` (a near
    miss on each side of the prefix) each give the refusal triple; `What if <nonce>` exits 0."""
    w.g0().g1()
    vals(w)
    n = w.nw(1)
    for bad in ("Will %s break?" % n, "what if %s" % n, "What if%s" % n):
        w.refused("CO", *con(w, "ann", "VAL-ann-01", "S-02#L3-4", bad))
    w.must("CO", *con(w, "ann", "VAL-ann-01", "S-02#L3-4", "What if %s" % n))


def test_c_dds_27d_concern_needs_a_resolving_cite(w):
    """@claim C-DDS-27 -- 27d: no `--cite`, and `--cite S-99#L1-2`, each give the refusal triple; twin: a known
    cite exits 0."""
    w.g0().g1()
    vals(w)
    text = "What if " + w.nw(3)
    w.refused("CO", "concern", "add", "--handle", "ann", "--value", "VAL-ann-01", "--text", text)
    w.refused("CO", *con(w, "ann", "VAL-ann-01", "S-99#L1-2", text))
    w.must("CO", *con(w, "ann", "VAL-ann-01", "S-02#L3-4", text))


def test_c_dds_27e_two_handles_with_one_text_stay_two_concerns(w):
    """@claim C-DDS-27 -- 27e: ann and bob add concerns with one identical text; the printed ids are CON-ann-01
    and CON-bob-01, each with its own block and its own cos index line (one identical text, so a merge cannot
    hide)."""
    w.g0().g1()
    vals(w)
    text = "What if " + w.nw(3)
    a = w.must("CO", *con(w, "ann", "VAL-ann-01", "S-02#L3-4", text))
    b = w.must("CO", *con(w, "bob", "VAL-bob-01", "S-03#L3-4", text))
    assert names(a.ans, "CON-ann-01") and names(b.ans, "CON-bob-01"), "printed ids: %s / %s" % (a.out, b.out)
    people = read(w.R, PEOPLE)
    index = jsonl(w.R, COS_INDEX)
    for ident in ("CON-ann-01", "CON-bob-01"):
        assert block_lines(people, ident, 3) is not None, "no block for " + ident
        assert sum(1 for e in index if e.get("id") == ident) == 1, "cos index lines for %s" % ident


def test_c_dds_27f_adversarial_concern_has_no_person_and_waits_in_a_note(w):
    """@claim C-DDS-27 -- 27f: `concern add --adversarial --text "What if <nonce>" --cite S-01#L7-8` writes
    `### CON-ADV-01` with `person:` and `value:` empty or absent and status proposed; `DC --only register` exits
    0 with a note naming CON-ADV-01 and no finding naming it."""
    w.through(2)
    r = w.must("CO", "concern", "add", "--adversarial", "--text", "What if " + w.nw(3), "--cite", "S-01#L7-8")
    assert names(r.ans, "CON-ADV-01"), "the Answer does not name CON-ADV-01: %s" % r
    lines = reg_block(w.R, "CON-ADV-01")
    assert not label(lines, "person"), "person: line holds %r" % label(lines, "person")
    assert not label(lines, "value"), "value: line holds %r" % label(lines, "value")
    assert label(lines, "status") == "proposed"
    d = w.dc("--only", "register")
    assert d.rc == 0 and d.ans is not None, "DC --only register: %s" % d
    assert any(names(e, "CON-ADV-01") for e in d.ans.get("notes", []) if isinstance(e, dict)), "no note names CON-ADV-01: %s" % d
    assert not any(names(e, "CON-ADV-01") for e in d.ans.get("findings", []) if isinstance(e, dict)), \
        "a finding names CON-ADV-01: %s" % d


def test_c_dds_27h_an_adversarial_call_never_plants_a_person_or_a_value(w):
    """@claim C-DDS-27 -- 27h (flags): `concern add --adversarial` with `--handle ann`, with `--value VAL-ann-01` and
    with both gives the refusal or usage triple, or exits 0 with a CON-ADV-NN block whose `person:` and `value:`
    stay empty; no `CON-ann-NN` appears."""
    w.through(2)
    heads = re.compile(r"^### (CON-\S+)", re.M)
    for extra in (("--handle", "ann"), ("--value", "VAL-ann-01"), ("--handle", "ann", "--value", "VAL-ann-01")):
        what = "concern add --adversarial " + " ".join(extra)
        ids_before = heads.findall(read(w.R, PEOPLE))
        before = snap(w.R)
        r = w.run("CO", "concern", "add", "--adversarial", *extra, "--text", "What if " + w.nw(3), "--cite", "S-01#L7-8")
        if r.rc == 1:
            assert_refusal(r, before, snap(w.R), what=what)
            continue
        if r.rc == 2:
            assert_usage(r, before, snap(w.R), what=what)
            continue
        assert_ok(r, what)
        new = [i for i in heads.findall(read(w.R, PEOPLE)) if i not in ids_before]
        assert new, "%s: exit 0 but no concern block was written" % what
        for ident in new:
            assert ident.startswith("CON-ADV-"), "%s: wrote %s, not a CON-ADV-NN" % (what, ident)
            lines = reg_block(w.R, ident)
            assert not label(lines, "person"), "%s: %s carries person %r" % (what, ident, label(lines, "person"))
            assert not label(lines, "value"), "%s: %s carries value %r" % (what, ident, label(lines, "value"))


def test_c_dds_27g_only_the_owners_session_confirms_an_adversarial_concern(w):
    """@claim C-DDS-27 -- 27g: `concern confirm --id CON-ADV-01 --cite S-01#L7-8` sets `status: confirmed` and the
    note is gone, while `--cite S-05#L1-2` (another handle's session) gives the refusal triple."""
    w.g0().g1(extra_sessions=("session:ann-01",)).g2()
    w.must("CO", "concern", "add", "--adversarial", "--text", "What if " + w.nw(3), "--cite", "S-01#L7-8")
    before = w.dc("--only", "register")
    assert any(names(e, "CON-ADV-01") for e in before.ans.get("notes", []) if isinstance(e, dict)), \
        "setup: no note names CON-ADV-01 before the confirm: %s" % before
    w.refused("CO", "concern", "confirm", "--id", "CON-ADV-01", "--cite", "S-05#L1-2")
    w.must("CO", "concern", "confirm", "--id", "CON-ADV-01", "--cite", "S-01#L7-8")
    assert label(reg_block(w.R, "CON-ADV-01"), "status") == "confirmed"
    after = w.dc("--only", "register")
    assert after.rc == 0 and after.ans is not None, "DC --only register after the confirm: %s" % after
    assert not any(names(e, "CON-ADV-01") for e in after.ans.get("notes", []) if isinstance(e, dict)), \
        "the note for CON-ADV-01 is still there: %s" % after


# ======================================================================================================
# C-DDS-28  Dimensions: the gate counts concerns, rounds need 20 cases from another model,
#           waives carry a reference                                                      (R-DDS-18)
# ======================================================================================================
def lines_of(R, rel):
    p = Path(R) / rel
    return p.read_text(encoding="utf-8").splitlines() if p.is_file() else []


def leaves(o):
    if isinstance(o, dict):
        for v in o.values():
            yield from leaves(v)
    elif isinstance(o, (list, tuple)):
        for v in o:
            yield from leaves(v)
    else:
        yield o


def has_number(o, n):
    """True when some leaf of o is the integer n (or its decimal text); a bool never counts."""
    return any(type(v) in (int, str) and str(v) == str(n) for v in leaves(o))


def waived_strings(R):
    """Every string in the dimensions file that matches the waived regex: a raw line, or a JSON string value."""
    out = []
    for line in lines_of(R, DIMENSIONS):
        s = line.strip()
        if WAIVED.match(s):
            out.append(s)
            continue
        try:
            obj = json.loads(s)
        except ValueError:
            continue
        out += [x for x in strings(obj) if WAIVED.match(x)]
    return out


def committed_holding(R, needles):
    """(file, needle) for every needle found in any file `git add -A` would commit."""
    hits = []
    for rel in committed_files(R):
        data = (Path(R) / rel).read_bytes()
        hits += [(rel, n) for n in needles if n.encode("utf-8") in data]
    return hits


def case_writer_entries(obj):
    """Every dict that holds a `model` key and a string value `case-writer` (the shape of a recorded call)."""
    out = []

    def walk(o):
        if isinstance(o, dict):
            if "model" in o and any(v == "case-writer" for v in o.values() if isinstance(v, str)):
                out.append(o)
            for v in o.values():
                walk(v)
        elif isinstance(o, list):
            for v in o:
                walk(v)
    walk(obj)
    return out


def assert_red(r, code, naming=None):
    """A group check that finds: exit 1, Answer ok false and exit 1, a finding with this code (naming it)."""
    assert r.rc == 1 and r.ans is not None, "expected exit 1 and one JSON line -- %s" % r
    assert r.ans.get("ok") is False and r.ans.get("exit") == 1, "Answer must read ok false, exit 1 -- %s" % r
    assert has_finding(r, code, naming), "no finding with code %s%s -- %s" % (code, " naming " + naming if naming else "", r)


def assert_clear(r, code):
    """A group check without the finding: exit 0, Answer ok true, no finding with this code."""
    assert r.rc == 0 and r.ans is not None and r.ans.get("ok") is True, "expected a clean check -- %s" % r
    assert not has_finding(r, code), "unexpected finding %s -- %s" % (code, r)


def dim_ready(w, **kw):
    """G2, then round 1 opened on drafter model m1 (the step gate needs sources and register closed)."""
    w.g0(**kw).g1().g2()
    w.must("RO", "start", "--drafter-model", "m1", "--cause", "S-04#L1-2")
    return w


def cw_call(w, model="m3"):
    r = w.must("RO", "call", "--round", "1", "--role", "case-writer", "--model", model, "--input", "REGISTER")
    ref = r.ans.get("call")
    assert isinstance(ref, str) and re.fullmatch(r"1:[0-9]+", ref), "the call reference must read 1:<i> -- %s" % r
    return ref


def dim_round(n, cases, escapes, call):
    return ["dim", "round", "--n", str(n), "--cases", str(cases), "--escapes", str(escapes),
            "--case-writer-call", call]


def test_c_dds_28a_four_concerns_trip_the_gate_three_do_not(w):
    """@claim C-DDS-28 -- 28a: a G2 with four concerns (two per stakeholder, all on D-X-01) gives
    dimensions_missing; the same with three concerns gives none (the count pinned from both sides)."""
    w.g0().g1().g2(extra=2, check=False)
    assert_red(w.dc("--only", "register"), "dimensions_missing")
    three = W(w.tmp / "three")
    three.g0().g1().g2(extra=1, check=False)
    assert_clear(three.dc("--only", "register"), "dimensions_missing")


def test_c_dds_28b_a_lower_trigger_trips_the_gate_sooner(w):
    """@claim C-DDS-28 -- 28b: `dim_trigger = 2` with three concerns gives dimensions_missing; twin: two concerns
    under the same key give none."""
    w.g0(top="dim_trigger = 2\n").g1().g2(extra=1, check=False)
    assert_red(w.dc("--only", "register"), "dimensions_missing")
    two = W(w.tmp / "two")
    two.g0(top="dim_trigger = 2\n").g1().g2(check=False)
    assert_clear(two.dc("--only", "register"), "dimensions_missing")


def test_c_dds_28c_dim_require_forces_the_gate(w):
    """@claim C-DDS-28 -- 28c: `CO dim require` on G2 (two concerns) gives dimensions_missing; before it the
    same register reads clean."""
    w.through(2)
    assert_clear(w.dc("--only", "register"), "dimensions_missing")
    w.must("CO", "dim", "require")
    assert_red(w.dc("--only", "register"), "dimensions_missing")


def test_c_dds_28d_dim_add_writes_one_line_and_clears_the_finding(w):
    """@claim C-DDS-28 -- 28d: `CO dim add --object o --property p` writes one line naming DIM-01 to the
    dimensions file and clears dimensions_missing."""
    w.g0().g1().g2(extra=2, check=False)
    assert_red(w.dc("--only", "register"), "dimensions_missing")
    before = lines_of(w.R, DIMENSIONS)
    obj, prop = w.nw(1), w.nw(1)
    w.must("CO", "dim", "add", "--object", obj, "--property", prop)
    after = lines_of(w.R, DIMENSIONS)
    assert len(after) == len(before) + 1 and after[:len(before)] == before, \
        "dim add must append exactly one line: %d -> %d lines" % (len(before), len(after))
    try:
        rec = json.loads(after[-1])
    except ValueError:
        raise AssertionError("the new dimensions line is not JSON: %r" % after[-1])
    assert names(rec, "DIM-01"), "the new line does not name DIM-01: %r" % after[-1]
    assert obj in set(strings(rec)) and prop in set(strings(rec)), "the new line does not hold the object and the property"
    assert_clear(w.dc("--only", "register"), "dimensions_missing")


def test_c_dds_28e_a_round_under_20_cases_with_no_escape_is_refused(w):
    """@claim C-DDS-28 -- 28e: with a case-writer call printed as 1:<i>, `CO dim round --n 1 --cases 12 --escapes 0
    --case-writer-call 1:<i>` gives the refusal triple (so does 19, the last count under the floor) and
    `--cases 20` exits 0 and writes one record."""
    dim_ready(w)
    ref = cw_call(w)
    w.refused("CO", *dim_round(1, 12, 0, ref))
    w.refused("CO", *dim_round(1, 19, 0, ref))
    before = lines_of(w.R, DIMENSIONS)
    w.must("CO", *dim_round(1, 20, 0, ref))
    after = lines_of(w.R, DIMENSIONS)
    assert len(after) == len(before) + 1 and after[:len(before)] == before, "dim round must append one line"
    try:
        rec = json.loads(after[-1])
    except ValueError:
        raise AssertionError("the round line is not JSON: %r" % after[-1])
    assert has_number(rec, 20), "the round record does not hold the case count 20: %r" % after[-1]


def test_c_dds_28k_a_short_round_that_found_escapes_is_accepted(w):
    """@claim C-DDS-28 -- 28k (twin of 28e): the refusal needs both halves of `C < 20 with E = 0`; `--cases 12 --escapes 2`
    exits 0 and appends one record that holds 12 and 2."""
    dim_ready(w)
    ref = cw_call(w)
    before = lines_of(w.R, DIMENSIONS)
    w.must("CO", *dim_round(1, 12, 2, ref))
    after = lines_of(w.R, DIMENSIONS)
    assert len(after) == len(before) + 1 and after[:len(before)] == before, "dim round must append one line"
    try:
        rec = json.loads(after[-1])
    except ValueError:
        raise AssertionError("the round line is not JSON: %r" % after[-1])
    assert has_number(rec, 12) and has_number(rec, 2), "the record does not hold 12 cases and 2 escapes: %r" % after[-1]


def test_c_dds_28f_the_case_writer_call_needs_another_model_and_a_known_call(w):
    """@claim C-DDS-28 -- 28f: `RO call --role case-writer --model m1 --input REGISTER` (the drafter) and
    `--model m2 --input REGISTER` (off private_models) each give the refusal triple; `--case-writer-call 9:9`
    gives the refusal triple, and so does `1:99` (round 1 exists, call 99 does not); a reader call (model m3, on
    private_models) named as the case-writer call gives the refusal triple; a case-writer entry hand-set to model m1,
    or to m2, makes a `dim round` that names it give the refusal triple (restored to m3 it exits 0)."""
    dim_ready(w)
    w.refused("RO", "call", "--round", "1", "--role", "case-writer", "--model", "m1", "--input", "REGISTER")
    w.refused("RO", "call", "--round", "1", "--role", "case-writer", "--model", "m2", "--input", "REGISTER")
    ref = cw_call(w)
    w.refused("CO", *dim_round(1, 20, 0, "9:9"))
    w.refused("CO", *dim_round(1, 20, 0, "1:99"))
    other = w.must("RO", "call", "--round", "1", "--role", "reader", "--model", "m3", "--input",
                   "REGISTER").ans.get("call")
    assert isinstance(other, str) and other != ref, "setup: the reader call needs its own reference: %r" % other
    w.refused("CO", *dim_round(1, 20, 0, other))
    path = w.R / ROUND1
    good = path.read_bytes()  # taken after the reader call, so the restore keeps it
    data = json.loads(good)
    entries = case_writer_entries(data)
    assert len(entries) == 1, "setup: the round file must hold exactly one case-writer call, found %d" % len(entries)
    for model in ("m1", "m2"):
        entries[0]["model"] = model
        path.write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")
        w.refused("CO", *dim_round(1, 20, 0, ref))
    path.write_bytes(good)
    w.must("CO", *dim_round(1, 20, 0, ref))


def test_c_dds_28l_a_case_writer_call_on_a_model_off_private_models_is_refused_at_the_call(w):
    """@claim C-DDS-28 -- 28l: `RO call --round 1 --role case-writer --model <M> --input REGISTER` with M off
    `private_models` (m2 and m9; the list holds m1 and m3) gives the refusal triple and writes no entry: the round
    file holds no case-writer call and no byte of R changes. Twin: `--model m3` (on the list) exits 0 and the round
    file then holds exactly one case-writer call."""
    dim_ready(w)
    path = w.R / ROUND1
    assert not case_writer_entries(json.loads(path.read_bytes())), "setup: the round holds a case-writer call already"
    for off in ("m2", "m9"):
        before = path.read_bytes()
        w.refused("RO", "call", "--round", "1", "--role", "case-writer", "--model", off, "--input", "REGISTER")
        assert path.read_bytes() == before, "the refused call (model %s) changed the round file" % off
        assert not case_writer_entries(json.loads(path.read_bytes())), "the refused call (model %s) wrote an entry" % off
    ref = cw_call(w, "m3")
    entries = case_writer_entries(json.loads(path.read_bytes()))
    assert len(entries) == 1, "the twin must leave exactly one case-writer call, found %d (reference %s)" % (len(entries), ref)


@pytest.mark.parametrize("record", ["dim", "con-adv"])
def test_c_dds_28g_escapes_without_new_records_give_escape_unrecorded(w, record):
    """@claim C-DDS-28 -- 28g (per kind, dim and con-adv): after round 1 with 0 escapes, one new record of the kind
    (a DIM line, or a CON-ADV concern), then round 2 with `--escapes 2`: only one record came since the previous
    `dim round`, so DC --only register gives escape_unrecorded; twin: two came, so it gives none. Round 2 names the
    round-1 case-writer call, which reads 1:<i>."""
    def flow(name, new_dims, new_adv):
        x = W(w.tmp / name)
        x.g0().g1().g2(extra=2, check=False)
        x.must("CO", "dim", "add", "--object", x.nw(1), "--property", x.nw(1))
        x.must("DC", "--only", "sources")
        x.must("DC", "--only", "register")
        x.must("RO", "start", "--drafter-model", "m1", "--cause", "S-04#L1-2")
        x.must("CO", *dim_round(1, 20, 0, cw_call(x)))
        assert_clear(x.dc("--only", "register"), "escape_unrecorded")
        for _ in range(new_dims):
            x.must("CO", "dim", "add", "--object", x.nw(1), "--property", x.nw(1))
        for _ in range(new_adv):
            x.must("CO", "concern", "add", "--adversarial", "--text", "What if " + x.nw(3), "--cite", "S-01#L7-8")
        x.must("CO", *dim_round(2, 20, 2, cw_call(x)))
        return x.dc("--only", "register")
    if record == "dim":
        assert_red(flow("one", 1, 0), "escape_unrecorded")
        assert_clear(flow("two", 2, 0), "escape_unrecorded")
    else:
        assert_red(flow("one", 0, 1), "escape_unrecorded")
        assert_clear(flow("two", 0, 2), "escape_unrecorded")


def test_c_dds_28h_dim_waive_writes_one_reference_and_never_the_text(w):
    """@claim C-DDS-28 -- 28h: `CO dim waive --reason-text <nonce> --cite S-01#L7-8` writes exactly one string
    matching the waived regex, whose location is the reasons file and whose hash equals the test's block hash of
    that RSN block; no committed file holds the nonce; a hand-written `waived: too busy` makes DC --only
    register exit 1."""
    w.g0().g1().g2(extra=2, check=False)
    assert_red(w.dc("--only", "register"), "dimensions_missing")
    nonce = w.reason()
    w.must("CO", "dim", "waive", "--reason-text", nonce, "--cite", "S-01#L7-8")
    found = waived_strings(w.R)
    assert len(found) == 1, "expected exactly one waived string in the dimensions file, found %d" % len(found)
    m = re.fullmatch(r"waived: ([0-9a-f]{64}) (\S+)#(RSN-[0-9]{2,})", found[0])
    assert m, "waived string does not read hash + location: %r" % found[0]
    assert m.group(2) == REASONS, "location must be %s, got %s" % (REASONS, m.group(2))
    block = reg_block(w.R, m.group(3), REASONS)
    assert m.group(1) in block_hashes(block), "the hash is not the sha256 of the %s block" % m.group(3)
    assert all(x in "\n".join(block) for x in nonce.split()), "the reasons block does not hold the reason text"
    hits = committed_holding(w.R, nonce.split())
    assert not hits, "a committed file holds the reason text: %s" % hits[:2]
    assert_clear(w.dc("--only", "register"), "dimensions_missing")
    path = w.R / DIMENSIONS
    text = path.read_text(encoding="utf-8")
    assert text.count(found[0]) == 1
    path.write_text(text.replace(found[0], "waived: too busy"), encoding="utf-8")
    r = w.dc("--only", "register")
    assert r.rc == 1 and r.ans is not None and r.ans.get("ok") is False, "free-text waive must fail the check -- %s" % r
    assert isinstance(r.ans.get("findings"), list) and r.ans["findings"], "no finding for the free-text waive -- %s" % r


@pytest.mark.parametrize("top", ["dim_trigger = 0\n", 'dim_trigger = "off"\n'], ids=["zero", "off"])
def test_c_dds_28i_an_off_switch_needs_a_valid_waive(w, top):
    """@claim C-DDS-28 -- 28i: `dim_trigger = 0`, and `dim_trigger = "off"`, each with no waive give
    trigger_off_unwaived; with a valid waive: none."""
    w.g0(top=top).g1().g2(check=False)
    assert_red(w.dc("--only", "register"), "trigger_off_unwaived")
    w.must("CO", "dim", "waive", "--reason-text", w.reason(), "--cite", "S-01#L7-8")
    assert_clear(w.dc("--only", "register"), "trigger_off_unwaived")


@pytest.mark.parametrize("top", ["dim_trigger = 0\n", 'dim_trigger = "off"\n'], ids=["zero", "off"])
@pytest.mark.parametrize("fault", ["wrong-hash", "absent-block"])
def test_c_dds_28m_a_waived_line_whose_reference_does_not_resolve_is_no_waive(w, top, fault):
    """@claim C-DDS-28 -- 28m (new; reads 28 with C-DDS-32's definition, "a reference is valid when that block exists and
    its block hash equals the stated hash"): with `dim_trigger = 0`, and with `"off"`, a hand-written waived line of the
    right shape that holds a hash that is no hash of its RSN block, and one that names an RSN id the reasons file lacks,
    each make DC --only register exit 1 with trigger_off_unwaived; twin: the real `dim waive` line (and the same line
    restored) gives no such finding."""
    w.g0(top=top).g1().g2(check=False)
    w.must("CO", "dim", "waive", "--reason-text", w.reason(), "--cite", "S-01#L7-8")
    found = waived_strings(w.R)
    assert len(found) == 1, "expected exactly one waived string in the dimensions file, found %d" % len(found)
    good = found[0]
    m = re.fullmatch(r"waived: ([0-9a-f]{64}) (\S+)#(RSN-[0-9]{2,})", good)
    assert m, "test bug: the real waived string does not read hash + location: %r" % good
    assert_clear(w.dc("--only", "register"), "trigger_off_unwaived")  # twin: the real waive clears the off switch
    if fault == "wrong-hash":
        block = reg_block(w.R, m.group(3), REASONS)
        wrong = sha("not the hash of the block " + w.nw(3))
        assert wrong not in block_hashes(block), "test bug: the made-up hash equals a block hash"
        bad = "waived: %s %s#%s" % (wrong, m.group(2), m.group(3))
    else:
        absent = "RSN-77"
        assert block_lines(read(w.R, REASONS), absent, 3) is None, "test bug: the reasons file holds %s" % absent
        bad = "waived: %s %s#%s" % (m.group(1), m.group(2), absent)
    assert re.fullmatch(r"waived: [0-9a-f]{64} \S+#RSN-[0-9]{2,}", bad), "test bug: the forged line has the wrong shape: %r" % bad
    path = w.R / DIMENSIONS
    text = path.read_text(encoding="utf-8")
    assert text.count(good) == 1
    path.write_text(text.replace(good, bad), encoding="utf-8")
    assert waived_strings(w.R) == [bad], "test bug: the forged line is not the only waived string"
    assert_red(w.dc("--only", "register"), "trigger_off_unwaived")
    path.write_text(text, encoding="utf-8")
    assert_clear(w.dc("--only", "register"), "trigger_off_unwaived")  # twin: the real line restored


@pytest.mark.parametrize("gate", ["count", "require"])
@pytest.mark.parametrize("fault", ["wrong-hash", "absent-block", "wrong-location"])
def test_c_dds_28n_a_forged_waiver_does_not_clear_the_count_or_require_gate(w, gate, fault):
    """@claim C-DDS-28 -- 28n (new; reads 28 with C-DDS-32's definition, "a reference is valid when that block exists and
    its block hash equals the stated hash"): on a G2 with four concerns, and on a G2 with two concerns after
    `CO dim require`, a hand-written waived line of the right shape that holds a hash that is no hash of its RSN block,
    one that names an RSN id the reasons file lacks (RSN-77), and one whose location is `other/path.md#RSN-01` (a real
    block id and hash, the wrong file) each leave DC --only register at exit 1 with dimensions_missing; twin: the real
    `dim waive` line (and the same line restored) clears the finding and exits 0."""
    w.g0().g1()
    if gate == "count":
        w.g2(extra=2, check=False)
    else:
        w.g2(check=False)
        w.must("CO", "dim", "require")
    assert_red(w.dc("--only", "register"), "dimensions_missing")  # the gate applies before any waive
    w.must("CO", "dim", "waive", "--reason-text", w.reason(), "--cite", "S-01#L7-8")
    found = waived_strings(w.R)
    assert len(found) == 1, "expected exactly one waived string in the dimensions file, found %d" % len(found)
    good = found[0]
    m = re.fullmatch(r"waived: ([0-9a-f]{64}) (\S+)#(RSN-[0-9]{2,})", good)
    assert m, "test bug: the real waived string does not read hash + location: %r" % good
    assert_clear(w.dc("--only", "register"), "dimensions_missing")  # twin: the real waive clears the gate
    if fault == "wrong-hash":
        block = reg_block(w.R, m.group(3), REASONS)
        wrong = sha("not the hash of the block " + w.nw(3))
        assert wrong not in block_hashes(block), "test bug: the made-up hash equals a block hash"
        bad = "waived: %s %s#%s" % (wrong, m.group(2), m.group(3))
    elif fault == "absent-block":
        absent = "RSN-77"
        assert block_lines(read(w.R, REASONS), absent, 3) is None, "test bug: the reasons file holds %s" % absent
        bad = "waived: %s %s#%s" % (m.group(1), m.group(2), absent)
    else:
        other = "other/path.md"
        assert other != m.group(2), "test bug: the made-up location is the real one"
        bad = "waived: %s %s#%s" % (m.group(1), other, m.group(3))
    assert re.fullmatch(r"waived: [0-9a-f]{64} \S+#RSN-[0-9]{2,}", bad), "test bug: the forged line has the wrong shape: %r" % bad
    path = w.R / DIMENSIONS
    text = path.read_text(encoding="utf-8")
    assert text.count(good) == 1
    path.write_text(text.replace(good, bad), encoding="utf-8")
    assert waived_strings(w.R) == [bad], "test bug: the forged line is not the only waived string"
    assert_red(w.dc("--only", "register"), "dimensions_missing")
    path.write_text(text, encoding="utf-8")
    assert_clear(w.dc("--only", "register"), "dimensions_missing")  # twin: the real line restored


def test_c_dds_28j_waive_is_the_owners_act(w):
    """@claim C-DDS-28 -- 28j: `dim waive ... --cite S-05#L1-2` (a session of another handle) gives the refusal
    triple; twin: the owner's S-01 exits 0."""
    w.g0().g1(extra_sessions=("session:ann-01",)).g2(extra=2, check=False)
    w.refused("CO", "dim", "waive", "--reason-text", w.reason(), "--cite", "S-05#L1-2")
    w.must("CO", "dim", "waive", "--reason-text", w.reason(), "--cite", "S-01#L7-8")


# ======================================================================================================
# C-DDS-29  Decisions: three-hash headings, concerns required, the owner confirms with an Act line
#                                                                                       (R-DDS-19)
# ======================================================================================================
def dec_add(area, title, intent, concerns, values=()):
    args = ["decision", "add", "--area", area, "--title", title, "--intent", intent]
    for c in concerns:
        args += ["--concern", c]
    for v in values:
        args += ["--value", v]
    return args


def test_c_dds_29a_a_decision_needs_a_concern(w):
    """@claim C-DDS-29 -- 29a: `decision add` with no `--concern` gives the refusal triple; twin: with a concern
    it exits 0."""
    w.through(2)
    w.refused("CO", *dec_add("Y", "t", "every " + w.nw(3), []))
    w.must("CO", *dec_add("Y", "t", "every " + w.nw(3), ["CON-ann-01"]))


def test_c_dds_29b_an_unknown_concern_is_refused(w):
    """@claim C-DDS-29 -- 29b: `--concern CON-zed-09` gives the refusal triple; twin: CON-bob-01 exits 0."""
    w.through(2)
    w.refused("CO", *dec_add("Y", "t", "every " + w.nw(3), ["CON-zed-09"]))
    w.must("CO", *dec_add("Y", "t", "every " + w.nw(3), ["CON-bob-01"]))


def test_c_dds_29c_the_block_has_a_three_hash_heading_and_the_four_lines(w):
    """@claim C-DDS-29 -- 29c: after the add and before the confirm the block's first line is exactly
    `### D-X-01 · t`, followed by lines starting `Intent:`, `Concerns:` (holding CON-ann-01 and CON-bob-01) and
    `Values:`, and a line `Open`."""
    w.g0().g1().g2(decide=False, check=False)
    intent = "every " + w.nw(4)
    w.must("CO", *dec_add("X", "t", intent, ["CON-ann-01", "CON-bob-01"], ["VAL-ann-01", "VAL-bob-01"]))
    lines = block_lines(read(w.R, DECISIONS), "D-X-01", 3)
    assert lines is not None, "no ### D-X-01 block in the decisions file"
    assert lines[0] == "### D-X-01 · t", "heading reads %r" % lines[0]
    assert intent in (label(lines, "Intent") or ""), "Intent: line holds %r" % label(lines, "Intent")
    assert set(re.findall(r"CON-[a-z]+-[0-9]+", label(lines, "Concerns") or "")) == {"CON-ann-01", "CON-bob-01"}
    assert set(re.findall(r"VAL-[a-z]+-[0-9]+", label(lines, "Values") or "")) == {"VAL-ann-01", "VAL-bob-01"}
    assert "Open" in [x.strip() for x in lines], "the block holds no line `Open`: %s" % lines


def test_c_dds_29d_ids_count_per_area(w):
    """@claim C-DDS-29 -- 29d: further adds in area X and then in area Y print D-X-02 and D-Y-01."""
    w.through(2)
    a = w.must("CO", *dec_add("X", "u", "every " + w.nw(3), ["CON-ann-01"]))
    b = w.must("CO", *dec_add("Y", "v", "every " + w.nw(3), ["CON-bob-01"]))
    assert names(a.ans, "D-X-02"), "the second X decision printed %s" % a.out
    assert names(b.ans, "D-Y-01"), "the first Y decision printed %s" % b.out
    text = read(w.R, DECISIONS)
    assert block_lines(text, "D-X-02", 3) is not None and block_lines(text, "D-Y-01", 3) is not None


def test_c_dds_29e_confirm_replaces_open_with_the_owners_act(w):
    """@claim C-DDS-29 -- 29e: after the confirm the block holds `Confirmed by owner: <today>`, a line starting
    `Act:` that holds S-01#L5-6, and no line `Open`. The date reads the local clock: under TZ=UTC-14 and under
    TZ=UTC+11 (two zones whose dates always differ) each decision shows its own zone's date."""
    w.g0().g1().g2(decide=False, check=False)
    for area, concern in (("X", "CON-ann-01"), ("Y", "CON-bob-01"), ("Z", "CON-ann-01")):
        w.must("CO", *dec_add(area, "t", "every " + w.nw(3), [concern]))
    def stamp(did, tz):
        w.tz = tz
        try:
            d0 = datetime.datetime.now(datetime.timezone.utc)
            w.must("CO", "decision", "confirm", "--id", did, "--cite", "S-01#L5-6")
            d1 = datetime.datetime.now(datetime.timezone.utc)
        finally:
            w.tz = None
        return d0, d1
    d0, d1 = stamp("D-X-01", None)
    local = {d0.astimezone().date().isoformat(), d1.astimezone().date().isoformat()}
    east = stamp("D-Y-01", "UTC-14")
    west = stamp("D-Z-01", "UTC+11")
    cases = {
        "D-X-01": local,
        "D-Y-01": {(t + datetime.timedelta(hours=14)).date().isoformat() for t in east},
        "D-Z-01": {(t - datetime.timedelta(hours=11)).date().isoformat() for t in west},
    }
    for did, dates in cases.items():
        lines = block_lines(read(w.R, DECISIONS), did, 3)
        assert lines is not None, "no block for " + did
        stripped = [x.strip() for x in lines]
        assert "Open" not in stripped, "%s still holds a line `Open`" % did
        got = [x for x in stripped if x.startswith("Confirmed by owner: ")]
        assert len(got) == 1 and got[0].split(": ", 1)[1].strip() in dates, \
            "%s: line %s, expected one of %s" % (did, got, sorted(dates))
        act = [x for x in lines if x.startswith("Act:")]
        assert len(act) == 1 and "S-01#L5-6" in act[0], "%s: Act line %s" % (did, act)


def test_c_dds_29f_confirm_needs_the_owners_cite(w):
    """@claim C-DDS-29 -- 29f: confirm with no `--cite`, and with `--cite S-05#L1-2`, each give the refusal
    triple; twin: `--cite S-01#L5-6` exits 0."""
    w.g0().g1(extra_sessions=("session:ann-01",)).g2(confirm=False)
    w.refused("CO", "decision", "confirm", "--id", "D-X-01")
    w.refused("CO", "decision", "confirm", "--id", "D-X-01", "--cite", "S-05#L1-2")
    w.must("CO", "decision", "confirm", "--id", "D-X-01", "--cite", "S-01#L5-6")


def two_decisions(w, first, second):
    """G2 without a decision, then D-X-01 (CON-ann-01) and D-X-02 (CON-bob-01) with these two intents."""
    w.g0().g1().g2(decide=False, check=False)
    w.must("CO", *dec_add("X", "t", first, ["CON-ann-01"]))
    w.must("CO", *dec_add("X", "u", second, ["CON-bob-01"]))
    return w.dc("--only", "register")


def test_c_dds_29g_the_quantifier_note_reads_whole_words_only(w):
    """@claim C-DDS-29 -- 29g: the intents `It works well` and `nobody <nonce>` each give the note
    advice_no_quantifier with exit 0; `No <nonce>` and `every <nonce>` give no such note (a substring trap
    `nobody` sits next to whole-word hits). Beyond the claim's four intents, each of the five listed words
    (every, all, always, never, no) clears the note in any case, and `each <nonce>` and `none <nonce>`, which
    hold none of the five whole words, draw it, as does a wide net of twenty more words that hold none of the five
    (any, some, many, most, nothing, everyone, allow, know, now, another and ten others), so a list with an
    extra word or a substring match fails."""
    r = two_decisions(w, "It works well", "nobody " + w.nw(1))
    assert r.rc == 0 and r.ans is not None and r.ans.get("ok") is True, "a note must not fail the check -- %s" % r
    assert has_note(r, "advice_no_quantifier", "D-X-01"), "no note names D-X-01 -- %s" % r
    assert has_note(r, "advice_no_quantifier", "D-X-02"), "no note names D-X-02 -- %s" % r
    other = W(w.tmp / "whole")
    r2 = two_decisions(other, "No " + other.nw(1), "every " + other.nw(1))
    assert r2.rc == 0 and r2.ans is not None and r2.ans.get("ok") is True, "-- %s" % r2
    assert not has_note(r2, "advice_no_quantifier"), "a whole-word intent drew the note -- %s" % r2
    for name, pair in (("more", ("all", "always")), ("last", ("never", "EVERY"))):
        x = W(w.tmp / name)
        rx = two_decisions(x, pair[0] + " " + x.nw(1), pair[1] + " " + x.nw(1))
        assert rx.rc == 0 and rx.ans is not None and rx.ans.get("ok") is True, "-- %s" % rx
        assert not has_note(rx, "advice_no_quantifier"), "the word %r or %r drew the note -- %s" % (pair[0], pair[1], rx)
    near = W(w.tmp / "near")
    rn = two_decisions(near, "each " + near.nw(1), "none " + near.nw(1))
    assert rn.rc == 0 and rn.ans is not None and rn.ans.get("ok") is True, "-- %s" % rn
    assert has_note(rn, "advice_no_quantifier", "D-X-01"), "`each` is no listed word, yet D-X-01 drew no note -- %s" % rn
    assert has_note(rn, "advice_no_quantifier", "D-X-02"), "`none` is no listed word, yet D-X-02 drew no note -- %s" % rn
    wide = W(w.tmp / "wide")
    wide.g0().g1().g2(decide=False, check=False)
    words = ("any", "some", "many", "most", "only", "either", "neither", "nothing", "everyone", "everything",
             "anything", "sometimes", "often", "both", "several", "allow", "nevertheless", "know", "now", "another")
    for i, word in enumerate(words):
        wide.must("CO", *dec_add("X", "t%d" % i, word + " " + wide.nw(1), ["CON-ann-01" if i % 2 == 0 else "CON-bob-01"]))
    rw = wide.dc("--only", "register")
    assert rw.rc == 0 and rw.ans is not None and rw.ans.get("ok") is True, "-- %s" % rw
    for i, word in enumerate(words):
        ident = "D-X-%02d" % (i + 1)
        assert has_note(rw, "advice_no_quantifier", ident), "`%s` is no listed word, yet %s drew no note -- %s" % (word, ident, rw)


def test_c_dds_29h_an_element_citing_an_open_decision_fails_the_check(w):
    """@claim C-DDS-29 -- 29h: an element whose Cites line names an Open D-X-02: a full DC exits 1 with
    decision_open_cited naming D-X-02; twin: once D-X-02 holds the owner's confirm the finding is gone."""
    w.through(2)
    w.concern("ann", "VAL-ann-01", "S-02#L3-4")
    w.must("CO", *dec_add("X", "u", "every " + w.nw(3), ["CON-ann-02"]))
    (w.R / "docs/design").mkdir(parents=True, exist_ok=True)
    (w.R / DESIGN).write_text(w.element_text(cites="D-X-02"), encoding="utf-8")
    assert_red(w.dc(), "decision_open_cited", "D-X-02")
    w.must("CO", "decision", "confirm", "--id", "D-X-02", "--cite", "S-01#L5-6")
    r = w.dc()
    assert r.ans is not None, "-- %s" % r
    assert not has_finding(r, "decision_open_cited"), "the confirmed decision still draws the finding -- %s" % r


# ======================================================================================================
# C-DDS-30  Every owner act needs the owner's own session cite      (R-DDS-15, 17, 18, 19, 20, 23)
# ======================================================================================================
OWNER_ACTS = ("decision confirm", "park", "concern confirm", "dim waive", "conflict act", "owner value confirmed")
ACT_LINES = {"decision confirm": "L5-6", "park": "L7-8", "concern confirm": "L7-8", "dim waive": "L7-8",
             "conflict act": "L7-8", "owner value confirmed": "L1-2"}


def act_state(w, g0=True):
    """G2 with the pins S-05 (session:ann-01) and S-06 (session:owner-01), the dimension gate forced on, and the
    four targets of the six owner acts: an Open D-X-02 on CON-ann-01, CON-ann-02 in no decision, an unconfirmed
    CON-ADV-01 and an open CFL-01 between VAL-ann-01 and VAL-bob-01. g0=False: the caller built G0 already."""
    if g0:
        w.g0()
    w.g1(extra_sessions=("session:ann-01", "session:owner-01")).g2(check=False)
    w.must("CO", "dim", "require")
    w.must("CO", *dec_add("X", "u", "every " + w.nw(3), ["CON-ann-01"]))
    w.concern("ann", "VAL-ann-01", "S-02#L7-8")
    w.must("CO", "concern", "add", "--adversarial", "--text", "What if " + w.nw(3), "--cite", "S-01#L7-8")
    w.must("CO", "conflict", "add", "--kind", "value", "--entries", "VAL-ann-01,VAL-bob-01", "--protects",
           "VAL-ann-01=%s;VAL-bob-01=%s" % (w.nw(2), w.nw(2)), "--title", "t")
    return w


def act_args(w, act, source):
    """The argv of one owner act, citing `source` (an id such as S-01, at the act's usual lines) or no source."""
    cite = ["--cite", "%s#%s" % (source, ACT_LINES[act])] if source else []
    if act == "decision confirm":
        return ["decision", "confirm", "--id", "D-X-02"] + cite
    if act == "park":
        return ["park", "--concern", "CON-ann-02", "--reason-text", w.reason()] + cite
    if act == "concern confirm":
        return ["concern", "confirm", "--id", "CON-ADV-01"] + cite
    if act == "dim waive":
        return ["dim", "waive", "--reason-text", w.reason()] + cite
    if act == "conflict act":
        return ["conflict", "act", "--id", "CFL-01", "--act", "park", "--reason-text", w.reason()] + cite
    return ["value", "add", "--handle", "own", "--text", w.nw(4), "--status", "confirmed"] + cite


def refuse_every_act(w, source):
    for act in OWNER_ACTS:
        w.refused("CO", *act_args(w, act, source))


def run_every_act(w):
    for act in OWNER_ACTS:
        w.must("CO", *act_args(w, act, "S-01"))


def test_c_dds_30a_the_owners_own_session_lets_every_act_through(w):
    """@claim C-DDS-30 -- 30a: each of the six acts with a cite to S-01 exits 0, and each leaves its mark: D-X-02
    reads Confirmed by owner, the park and the conflict act and the waive each put their reason text in the reasons
    file, CON-ADV-01 reads confirmed, CFL-01 reads owner-decided, and VAL-own-02 reads confirmed."""
    act_state(w)
    run_every_act(w)
    dec = block_lines(read(w.R, DECISIONS), "D-X-02", 3)
    assert dec is not None and any(x.startswith("Confirmed by owner:") for x in dec), "D-X-02 was not confirmed"
    assert label(reg_block(w.R, "CON-ADV-01"), "status") == "confirmed"
    assert label(reg_block(w.R, "VAL-own-02"), "status") == "confirmed"
    cfl = block_lines(read(w.R, CONFLICTS), "CFL-01", 3)
    assert cfl is not None and "owner-decided" in "\n".join(cfl), "CFL-01 does not read owner-decided: %s" % cfl
    assert len(waived_strings(w.R)) == 1, "the waive wrote %d waived strings" % len(waived_strings(w.R))
    reasons = read(w.R, REASONS)
    assert len(w.reasons) == 3
    for text in w.reasons:
        assert all(word in reasons for word in text.split()), "the reasons file lacks the reason text %r" % text


def test_c_dds_30b_another_handles_session_is_refused_for_every_act(w):
    """@claim C-DDS-30 -- 30b: each of the six acts with a cite to S-05 (session:ann-01, a stakeholder's session)
    gives the refusal triple; twin: the same six acts at S-01 exit 0."""
    act_state(w)
    refuse_every_act(w, "S-05")
    run_every_act(w)


def session_alias_transcript(w):
    """act_state in a repo whose [roots] also maps an alias named `session` (to the notes folder), plus one more
    pin: a transcript whose locator reads `session:own-01`, the owner's session locator spelled through that
    alias, then `DC --only sources` again so the intake gate covers it. Returns the new pin's id (S-07)."""
    w.g0()
    cfg = w.R / ".truth" / "design-docs.toml"
    text = cfg.read_text(encoding="utf-8")
    assert '[roots]\n' in text, "the config holds no [roots] table"
    cfg.write_text(text.replace('[roots]\n', '[roots]\nsession = "notes"\n', 1), encoding="utf-8")
    act_state(w, g0=False)
    data = w.nonce_file().encode()
    (w.R / "notes" / "own-01").write_bytes(data)
    sid = w.pin("transcript", "session:own-01", "txt", data, "m1")
    assert sid == "S-07", "the transcript pin got %s, not S-07" % sid
    w.must("DC", "--only", "sources")
    return sid


def test_c_dds_30c_a_transcript_is_refused_for_every_act(w):
    """@claim C-DDS-30 -- 30c: each of the six acts with a cite to the transcript S-02 gives the refusal triple;
    twin: the same six acts at S-01 exit 0. Second leg, in its own repo: [roots] maps an alias named `session`, and
    S-07 pins a transcript whose locator reads `session:own-01`; the predicate asks for a session source, so each of
    the six acts at S-07 gives the refusal triple too, and the twin at S-01 exits 0. A check that reads only the
    locator's handle passes this transcript and fails here."""
    act_state(w)
    refuse_every_act(w, "S-02")
    run_every_act(w)
    alias = W(w.tmp / "session-alias")
    sid = session_alias_transcript(alias)
    refuse_every_act(alias, sid)
    run_every_act(alias)


def test_c_dds_30d_a_system_source_is_refused_for_every_act(w):
    """@claim C-DDS-30 -- 30d: each of the six acts with a cite to the system source S-04 gives the refusal
    triple; twin: the same six acts at S-01 exit 0."""
    act_state(w)
    refuse_every_act(w, "S-04")
    run_every_act(w)


def test_c_dds_30e_no_cite_is_refused_for_every_act(w):
    """@claim C-DDS-30 -- 30e: each of the six acts with no `--cite` gives the refusal triple; twin: the same six
    acts at S-01 exit 0."""
    act_state(w)
    refuse_every_act(w, None)
    run_every_act(w)


def test_c_dds_30f_a_handle_that_only_starts_like_the_owners_is_refused(w):
    """@claim C-DDS-30 -- 30f: each of the six acts with a cite to S-06 (session:owner-01, handle `owner`, which
    starts with the owner's handle `own`) gives the refusal triple; twin: the same six acts at S-01 exit 0. A
    prefix match on the handle passes the first and fails here (T3)."""
    act_state(w)
    refuse_every_act(w, "S-06")
    run_every_act(w)


# ======================================================================================================
# C-DDS-31  Every concern rolled or parked; a park carries a reason reference and gets no ledger row
#                                                                                         (R-DDS-20)
# ======================================================================================================
def unplaced(w):
    """CON-ann-02: a second concern of ann, named by no decision."""
    r = w.concern("ann", "VAL-ann-01", "S-02#L7-8")
    assert names(r.ans, "CON-ann-02"), "setup: the new concern is not CON-ann-02 -- %s" % r
    return r


def park_args(reason, cite="S-01#L7-8"):
    return ["park", "--concern", "CON-ann-02", "--reason-text", reason, "--cite", cite]


def test_c_dds_31a_an_unplaced_concern_fails_the_check_and_blocks_ready(w):
    """@claim C-DDS-31 -- 31a: G3 plus CON-ann-02 in no decision, then G4's steps through `RO grade`: a full DC
    exits 1 with concern_unplaced naming CON-ann-02, and `RO ready --round 1` gives the refusal triple with no
    ready mark. Twin: the same flow with CON-ann-02 parked first reaches the mark."""
    w.through(3)
    unplaced(w)
    w.g4(ready=False)
    assert_red(w.dc(), "concern_unplaced", "CON-ann-02")
    w.refused("RO", "ready", "--round", "1")
    assert not (w.R / READY).exists(), "a ready mark exists although CON-ann-02 sits unplaced"
    twin = W(w.tmp / "parked")
    twin.through(3)
    unplaced(twin)
    twin.must("CO", *park_args(twin.reason()))
    twin.g4()
    assert (twin.R / READY).is_file(), "the twin with CON-ann-02 parked wrote no ready mark"


def test_c_dds_31b_a_park_needs_a_reason(w):
    """@claim C-DDS-31 -- 31b: `CO park --concern CON-ann-02 --reason-text "" --cite S-01#L7-8` gives the refusal
    triple; twin: a nonce reason exits 0."""
    w.through(3)
    unplaced(w)
    w.refused("CO", *park_args(""))
    w.must("CO", *park_args(w.reason()))


def test_c_dds_31c_a_park_writes_its_text_to_the_reasons_file_and_a_reference_to_the_index(w):
    """@claim C-DDS-31 -- 31c: the park exits 0; the reasons file gains a `### RSN-01` block holding the nonce; the
    cos index gains a string equal to the valid reason reference to that block; the next full DC reports no
    concern_unplaced."""
    w.through(3)
    unplaced(w)
    assert_red(w.dc("--only", "register"), "concern_unplaced", "CON-ann-02")
    nonce = w.reason()
    w.must("CO", *park_args(nonce))
    block = reg_block(w.R, "RSN-01", REASONS)
    assert all(x in "\n".join(block) for x in nonce.split()), "the RSN-01 block does not hold the reason text"
    refs = reason_refs(w.R, 1)
    held = [x for e in jsonl(w.R, COS_INDEX) for x in strings(e) if x in refs]
    assert held, "the cos index holds no string equal to the reference of RSN-01 (%s)" % sorted(refs)[0]
    r = w.dc()
    assert r.ans is not None, "-- %s" % r
    assert not has_finding(r, "concern_unplaced"), "the parked concern still reads unplaced -- %s" % r


def test_c_dds_31d_a_park_whose_reference_is_gone_fails_the_check(w):
    """@claim C-DDS-31 -- 31d: the reference string replaced by "" in the cos index (the rest of its line kept):
    `DC --only register` exits 1 with park_no_reason naming CON-ann-02; restored, it reads clean."""
    w.through(3)
    unplaced(w)
    w.must("CO", *park_args(w.reason()))
    assert_clear(w.dc("--only", "register"), "park_no_reason")
    refs = reason_refs(w.R, 1)
    path = w.R / COS_INDEX
    good = path.read_text(encoding="utf-8")
    ref = next(x for e in jsonl(w.R, COS_INDEX) for x in strings(e) if x in refs)
    needle = json.dumps(ref)
    assert good.count(needle) >= 1, "setup: the quoted reference is not in the index text"
    path.write_text(good.replace(needle, '""'), encoding="utf-8")
    assert_red(w.dc("--only", "register"), "park_no_reason", "CON-ann-02")
    path.write_text(good, encoding="utf-8")
    assert_clear(w.dc("--only", "register"), "park_no_reason")


def test_c_dds_31e_a_decision_without_a_valid_concern_fails_the_check(w):
    """@claim C-DDS-31 -- 31e: D-X-01's `Concerns:` line hand-emptied, and in a second run hand-set to
    `Concerns: CON-zed-09`: each gives decision_no_concern naming D-X-01; restored, it reads clean."""
    w.through(2)
    path = w.R / DECISIONS
    good = path.read_text(encoding="utf-8")
    lines = good.split("\n")
    start = next(i for i, x in enumerate(lines) if re.match(r"^### D-X-01(\s|$)", x))
    hits = []
    for i in range(start + 1, len(lines)):
        if re.match(r"^#{1,3}\s", lines[i]):
            break
        if lines[i].startswith("Concerns:"):
            hits.append(i)
    assert len(hits) == 1, "setup: D-X-01 holds %d `Concerns:` lines" % len(hits)
    assert_clear(w.dc("--only", "register"), "decision_no_concern")
    for new in ("Concerns:", "Concerns: CON-zed-09"):
        edited = list(lines)
        edited[hits[0]] = new
        path.write_text("\n".join(edited), encoding="utf-8")
        assert_red(w.dc("--only", "register"), "decision_no_concern", "D-X-01")
        path.write_text(good, encoding="utf-8")
        assert_clear(w.dc("--only", "register"), "decision_no_concern")


def test_c_dds_31f_a_park_gets_no_ledger_row(w):
    """@claim C-DDS-31 -- 31f: L run through G7 with CON-ann-02 parked as in 31c: no line of `.truth/ledger.jsonl`
    holds `CON-`, and every signoff row's element is E-X-01 (the ledger is read from disk, not from an Answer; a
    ledger with no signoff row would pass for nothing, so one must exist)."""
    w.through(3, ledger=True)
    unplaced(w)
    w.must("CO", *park_args(w.reason()))
    w.g4().g5().g6().g7()
    path = w.R / LEDGER
    assert path.is_file() and path.stat().st_size > 0, "setup: the ledger holds nothing"
    lines = [x for x in path.read_text(encoding="utf-8").splitlines() if x.strip()]
    assert not [x for x in lines if "CON-" in x], "a ledger line holds a CON- id: %s" % [x for x in lines if "CON-" in x][:1]
    rows = [json.loads(x) for x in lines]
    signoffs = [x for x in rows if x.get("op") == "signoff"]
    assert signoffs, "setup: the ledger holds no signoff row"
    assert all(x.get("element_id") == "E-X-01" for x in signoffs), "signoff rows: %s" % signoffs


# ======================================================================================================
# C-DDS-32  Reason references are hashes and locations; reason text stays in the ignored reasons file
#                                                          (R-DDS-18, R-DDS-20, R-DDS-23, R-DDS-28, R-DDS-38)
# ======================================================================================================
REF_RE = re.compile(r"([0-9a-f]{64}) (\.truth/design-cos/acme-reasons\.md)#(RSN-[0-9]{2,})")
ACT_FILES = [COS_INDEX, DIMENSIONS, CONFLICTS, ROUND1, LOG]
ACT_NAMES = ["CO park", "CO dim waive", "CO conflict act", "RO grade --override", "RV decide"]


def reason_flow(w):
    """Row 32a's run: G3, CON-ann-02 in no decision, an open CFL-01 for VAL-ann-01 and VAL-bob-01, then G4 with the
    five reason acts in claim order, each with its own nonce text: park, dim waive, conflict act, an override
    grade (first grade `miss`, as in row 43e), and, after G5 and a `no` from ann, decide. The `dim require` act (no
    reason text) runs before dim waive, since three concerns sit below the default trigger of more than 3. Returns
    the five texts."""
    texts = []

    def fresh():
        texts.append(w.reason())
        return texts[-1]

    w.through(3)
    unplaced(w)
    w.must("CO", "conflict", "add", "--kind", "value", "--entries", "VAL-ann-01,VAL-bob-01",
           "--protects", "VAL-ann-01=%s;VAL-bob-01=%s" % (w.nw(2), w.nw(2)), "--title", "t")
    w.must("CO", *park_args(fresh()))
    w.must("CO", "dim", "require")
    w.must("CO", "dim", "waive", "--reason-text", fresh(), "--cite", "S-01#L7-8")
    w.must("CO", "conflict", "act", "--id", "CFL-01", "--act", "value-wins", "--reason-text", fresh(),
           "--cite", "S-01#L7-8")
    w.open_round()
    w.must("RO", "question", "add", "--round", "1", "--element", "E-X-01", "--kind", "restate", "--text", w.nw(5))
    w.must("RO", "answer", "--round", "1", "--question", "Q-r01-01", "--kind", "answer", "--text", w.nw(12))
    call = w.must("RO", "call", "--round", "1", "--role", "grader", "--model", "m3",
                  "--input", "A-r01-01", "--input", "E-X-01").ans["call"]
    w.must("RO", "grade", "--round", "1", "--question", "Q-r01-01", "--answer", "A-r01-01",
           "--grade", "miss", "--call", call)
    w.must("RO", "grade", "--round", "1", "--question", "Q-r01-01", "--answer", "A-r01-01",
           "--grade", "match", "--call", call, "--support", "L1-2", "--override", "--reason-text", fresh(),
           "--cite", "S-01#L7-8")
    w.must("DC")
    w.must("RO", "ready", "--round", "1")
    w.must("DC")
    w.g5()
    w.must("RV", "record", "--packet", "P-acme-01", "--element", "E-X-01", "--handle", "ann",
           "--verdict", "no", "--cite", "S-02#L5-6")
    w.must("RV", "decide", "--element", "E-X-01", "--act", "defend", "--reason-text", fresh(),
           "--cite", "S-01#L9-10")
    assert len(texts) == 5 and len({x for t in texts for x in t.split()}) == 15, "setup: five reasons of three words"
    return texts


def holds_ref(R, rel, refs):
    """True when the file's raw text (JSON slash escapes undone) or one decoded JSON string value holds a reference."""
    text = read(R, rel)
    if any(x in text or x in text.replace("\\/", "/") for x in refs):
        return True
    for chunk in [text] + text.splitlines():
        try:
            obj = json.loads(chunk)
        except ValueError:
            continue
        if any(x in s for s in strings(obj) for x in refs):
            return True
    return False


def test_c_dds_32a_five_acts_append_five_blocks_in_order_each_holding_its_text(w):
    """@claim C-DDS-32 -- 32a: a G4 that also runs CO park, CO dim waive, CO conflict act, a second grade with
    --override and, after G5 and a `no` from ann, RV decide, each with its own nonce reason text: the reasons file
    holds exactly the blocks RSN-01 .. RSN-05 in act order, each holding the words of its own reason and no word
    of another reason."""
    texts = reason_flow(w)
    text = read(w.R, REASONS)
    heads = re.findall(r"^### (RSN-[0-9]{2,})(?:\s|$)", text, re.M)
    assert heads == ["RSN-%02d" % n for n in range(1, 6)], "the reasons file must hold RSN-01 .. RSN-05 once each, in act order: %s" % heads
    for n in range(1, 6):
        block = "\n".join(reg_block(w.R, "RSN-%02d" % n, REASONS))
        for m, reason in enumerate(texts, 1):
            for word in reason.split():
                if m == n:
                    assert word in block, "RSN-%02d (%s) does not hold the word of its own reason" % (n, ACT_NAMES[n - 1])
                else:
                    assert word not in block, "RSN-%02d (%s) holds a word of the reason of RSN-%02d (%s)" % (
                        n, ACT_NAMES[n - 1], m, ACT_NAMES[m - 1])


def test_c_dds_32b_each_acts_committed_file_holds_the_reference_to_its_own_block(w):
    """@claim C-DDS-32 -- 32b: after the 32a run, the cos index, the dimensions file, the conflicts file, the round
    file and LOG are committed files, and each holds the string `<block hash of RSN-NN>
    .truth/design-cos/acme-reasons.md#RSN-NN` for the block of its own act, with the hash computed by the test."""
    reason_flow(w)
    committed = committed_files(w.R)
    for n in range(1, 6):
        rel = ACT_FILES[n - 1]
        assert rel in committed, "%s (the file of %s) is not a committed file" % (rel, ACT_NAMES[n - 1])
        refs = reason_refs(w.R, n)
        assert holds_ref(w.R, rel, refs), "%s holds no `<block hash> %s#RSN-%02d` for the block of %s" % (
            rel, REASONS, n, ACT_NAMES[n - 1])


def test_c_dds_32c_no_committed_file_holds_a_reason_text(w):
    """@claim C-DDS-32 -- 32c: after the 32a run, no file `git add -A` would commit holds any word of the five reason
    texts (the reasons file is ignored and does hold them all, so the scan looks at something)."""
    texts = reason_flow(w)
    words = [x for t in texts for x in t.split()]
    assert ignored(w.R, REASONS), "setup: the reasons file is not ignored by git"
    assert all(x in read(w.R, REASONS) for x in words), "setup: the reasons file lacks a reason word"
    hits = committed_holding(w.R, words)
    assert not hits, "a committed file holds reason text: %s" % hits[:3]


def test_c_dds_32d_every_rsn_id_in_a_committed_file_sits_inside_a_full_valid_reference(w):
    """@claim C-DDS-32 -- 32d: after the 32a run, every occurrence of `RSN-` in a committed file (raw text, and every
    decoded string of a JSON or JSONL file) sits inside a full reference `<hash> <location>#RSN-NN` that the test
    resolves to an existing block with an equal hash; the five numbers each appear in at least one reference."""
    reason_flow(w)
    reasons_text = read(w.R, REASONS)
    full, seen = 0, set()

    def check(rel, where, text):
        nonlocal full
        spans = [(m.start(), m.end()) for m in REF_RE.finditer(text)]
        for m in re.finditer("RSN-", text):
            assert any(s <= m.start() and m.end() <= e for s, e in spans), \
                "%s (%s) holds an RSN- id outside a full reference at offset %d: %r" % (
                    rel, where, m.start(), text[max(0, m.start() - 20):m.start() + 20])
        for m in REF_RE.finditer(text):
            block = block_lines(reasons_text, m.group(3), 3)
            assert block is not None, "%s holds a reference to the missing block %s" % (rel, m.group(3))
            assert m.group(1) in block_hashes(block), "%s holds a stale hash for %s" % (rel, m.group(3))
            seen.add(m.group(3))
            full += 1

    for rel in committed_files(w.R):
        data = (w.R / rel).read_bytes()
        try:
            text = data.decode("utf-8")
        except UnicodeDecodeError:
            assert b"RSN-" not in data, "%s is binary and holds an RSN- id" % rel
            continue
        check(rel, "raw", text.replace("\\/", "/"))
        if rel.endswith((".json", ".jsonl")):
            for chunk in [text] + text.splitlines():
                try:
                    obj = json.loads(chunk)
                except ValueError:
                    continue
                for s in strings(obj):
                    check(rel, "decoded", s)
    assert full >= 5, "expected at least five full references in committed files, found %d" % full
    assert seen >= {"RSN-%02d" % n for n in range(1, 6)}, "references found only for %s" % sorted(seen)


# ======================================================================================================
# C-DDS-33  No L4, L5, Pass/fail or Test label or key in anything the skill writes        (R-DDS-20, R-DDS-43)
# ======================================================================================================
SRC_INDEX = "docs/design/sources/index.jsonl"
ROUND1_PAGE = ".truth/design-rounds/r01-page.md"
ROUND1_ANSWERS = ".truth/design-rounds/r01-answers.md"
STAKE_ANN = ".truth/design-review/acme-p01-ann.md"
STAKE_BOB = ".truth/design-review/acme-p01-bob.md"
NAMED_JSON = [SRC_INDEX, COS_INDEX, RESULT, ROUND1, READY, PACKET1, LOG, MANIFEST]
# Files a G7 run must have written; a run that wrote none of them gives the scan nothing to look at (T2).
NAMED_FILES = NAMED_JSON + [PEOPLE, DECISIONS, ROUND1_PAGE, ROUND1_ANSWERS, STAKE_ANN, STAKE_BOB, ".truth/.gitignore"]


def label_hits(text):
    """(line number, line) for every line that matches the label pattern of the claim."""
    return [(n, line) for n, line in enumerate(text.split("\n"), 1) if LABEL_LINE.match(line)]


def bad_keys(obj):
    """The keys, at any depth, whose casefold is one of the four forbidden words."""
    return sorted({k for k in keys_of(obj) if isinstance(k, str) and k.casefold() in FORBIDDEN_KEYS})


def json_values(rel, text):
    """The decoded values of a .json file (one) or a .jsonl file (one per non-blank line); invalid JSON is red."""
    if rel.endswith(".jsonl"):
        out = []
        for n, line in enumerate(text.split("\n"), 1):
            if line.strip():
                try:
                    out.append(json.loads(line))
                except ValueError:
                    raise AssertionError("%s line %d is not JSON: %r" % (rel, n, line[:80]))
        return out
    try:
        return [json.loads(text)]
    except ValueError:
        raise AssertionError("%s is not JSON" % rel)


def run_to_g7(w, ledger=False):
    """G0, a snapshot (what the test itself wrote: config, nonce files, and in L the pipeline copies), then G1 .. G7.
    Returns that snapshot."""
    w.g0(ledger=ledger)
    before = snap(w.R)
    w.g1().g2().g3().g4().g5().g6().g7()
    return before


def written_files(w, before):
    """The files in the snapshot difference from G0 that the test did not write itself: not the captured files
    under `.truth/sources/`, not the design doc, not an interpreter cache."""
    out = []
    for rel in sorted(changed_paths(before, snap(w.R))):
        if rel.startswith("dir:") or rel.startswith(".truth/sources/") or rel == DESIGN:
            continue
        if "__pycache__" in rel.split("/") or rel.endswith(".pyc"):
            continue
        out.append(rel)
    return out


def tree_label_hits(R):
    """(file, line number, line) for every label line in any text file under R outside .git (`.db` is binary)."""
    R = Path(R)
    out = []
    for dp, dn, fn in os.walk(R):
        if Path(dp) == R and ".git" in dn:
            dn.remove(".git")
        for f in fn:
            p = Path(dp) / f
            if p.is_symlink() or p.suffix in (".db", ".pyc"):
                continue
            out += [(str(p.relative_to(R)), n, line)
                    for n, line in label_hits(p.read_text(encoding="utf-8", errors="replace"))]
    return out


@pytest.mark.parametrize("ledger", [False, True], ids=["G7", "L"])
def test_c_dds_33a_no_file_the_skill_wrote_holds_a_label_line(w, ledger):
    """@claim C-DDS-33 -- 33a: after G7, and after L run to G7, every file in the snapshot difference from G0 that
    the test did not write itself exists, is non-empty and has no line matching the label pattern; the run must
    have written the named files, so a run that writes nothing cannot pass (T2)."""
    before = run_to_g7(w, ledger)
    files = written_files(w, before)
    named = NAMED_FILES + ([LEDGER, ".truth/ledger.db"] if ledger else [])
    missing = [x for x in named if x not in files]
    assert not missing, "the run wrote none of these files: %s" % missing
    for rel in files:
        path = w.R / rel
        assert path.is_file(), "%s sits in the snapshot difference but is no file" % rel
        data = path.read_bytes()
        assert data, "%s is empty" % rel
        if rel.endswith(".db"):
            continue
        hits = label_hits(data.decode("utf-8", errors="replace"))
        assert not hits, "%s holds a label line: %s" % (rel, hits[:2])


@pytest.mark.parametrize("ledger", [False, True], ids=["G7", "L"])
def test_c_dds_33b_no_json_key_reads_l4_l5_test_or_pass_fail(w, ledger):
    """@claim C-DDS-33 -- 33b: a recursive key walk over every JSON and JSONL file the run wrote (the index, the cos
    index, the result file, the round file, the mark, the packet, LOG, the manifest, in L the ledger) finds no key
    whose casefold is l4, l5, test or pass_fail; each named file exists and holds at least one value."""
    before = run_to_g7(w, ledger)
    files = written_files(w, before)
    docs = [x for x in files if x.endswith((".json", ".jsonl"))]
    need = NAMED_JSON + ([LEDGER] if ledger else [])
    missing = [x for x in need if x not in docs]
    assert not missing, "the run wrote none of these JSON files: %s" % missing
    for rel in docs:
        values = json_values(rel, read(w.R, rel))
        assert values, "%s holds no JSON value" % rel
        for obj in values:
            bad = bad_keys(obj)
            assert not bad, "%s holds the forbidden key %s" % (rel, bad)


def plant_call(w, case):
    """The three command lines of row 33c: a nonce, a newline, then a label line made of a label and a nonce."""
    if case == 0:
        return ("CO", "value", "add", "--handle", "ann", "--text", "%s\nPass/fail: %s" % (w.nw(1), w.nw(1)),
                "--cite", "S-02#L1-2")
    if case == 1:
        return ("RO", "question", "add", "--round", "1", "--element", "E-X-01", "--kind", "restate",
                "--text", "%s\nTest: %s" % (w.nw(1), w.nw(1)))
    return ("RO", "answer", "--round", "1", "--question", "Q-r01-01", "--kind", "answer",
            "--text", "%s\nL4: %s" % (w.nw(1), w.nw(1)))


@pytest.mark.parametrize("case", [0, 1, 2], ids=["value-add", "question-add", "answer"])
def test_c_dds_33c_command_line_text_cannot_plant_a_label_line(w, case):
    """@claim C-DDS-33 -- 33c: `CO value add ... --text "<n>\\nPass/fail: <n>"`, `RO question add ... --text "<n>\\nTest:
    <n>"` and `RO answer ... --text "<n>\\nL4: <n>"` (one case per run, on G3 with round 1 open and Q-r01-01 asked) each
    either give the refusal triple, or exit 0 and leave no line matching the pattern in any file under R. A
    refusal has a twin: the same call with a clean text exits 0."""
    w.through(3)
    w.open_round()
    w.must("RO", "question", "add", "--round", "1", "--element", "E-X-01", "--kind", "restate", "--text", w.nw(5))
    call = plant_call(w, case)
    assert not tree_label_hits(w.R), "setup: a label line sits in the repo before the planted call"
    before = snap(w.R)
    res = w.run(*call)
    after = snap(w.R)
    if res.rc == 1:
        assert_refusal(res, before, after, (), "planted text")
        clean = list(call)
        clean[clean.index("--text") + 1] = w.nw(1)
        w.must(*clean)
    else:
        assert_ok(res, "planted text")
    hits = tree_label_hits(w.R)
    assert not hits, "a file under R holds a label line planted from the command line: %s" % hits[:3]


def test_c_dds_33d_the_scanner_can_say_no(w):
    """@claim C-DDS-33 -- 33d: the test's scanner flags a planted line `Pass/fail: x` in a copy of the round page and
    a planted key `"pass_fail": 1` in a copy of the packet, and keeps its pattern: it flags the label lines and
    keys the claim names and none of the near misses (R6)."""
    # The scanner's own checks need no script: they run before the harness, so they stand while no script exists.
    for line in ("Pass/fail: x", "  Failure : x", "L4:x", "\tL5: x", "Test: x", "pass/fail: x", "- Test: x",
                 "**Failure:** x", "### L5: x"):
        assert label_hits(line), "the scanner misses the label line %r" % line
    for line in ("Testing: x", "L45: x", "Failure-mode: x", "the Test: x", "Pass/fails: x", "pass/fail x"):
        assert not label_hits(line), "the scanner flags %r although it is no label line" % line
    assert set(bad_keys({"a": [{"L4": 1}], "b": {"TEST": 2, "Pass_Fail": 3, "l5": 4}})) == {"L4", "TEST", "Pass_Fail", "l5"}
    assert bad_keys({"tests": 1, "l4x": 2, "test_name": 3, "failure": 4, "x": {"pass": 5}}) == []
    w.through(5)
    scan = w.tmp / "scan"
    scan.mkdir()
    page = read(w.R, ROUND1_PAGE)
    assert not label_hits(page), "setup: the real round page already holds a label line"
    rows = page.split("\n")
    rows.insert(max(1, len(rows) // 2), "Pass/fail: x")
    (scan / "page.md").write_text("\n".join(rows), encoding="utf-8")
    got = label_hits((scan / "page.md").read_text(encoding="utf-8"))
    assert [x[1] for x in got] == ["Pass/fail: x"], "the scanner must flag exactly the planted round-page line: %s" % got
    packet = json.loads(read(w.R, PACKET1))
    assert isinstance(packet, dict) and not bad_keys(packet), "setup: the real packet is no object or holds a bad key"
    packet["pass_fail"] = 1
    (scan / "packet.json").write_text(json.dumps(packet), encoding="utf-8")
    assert bad_keys(json.loads((scan / "packet.json").read_text(encoding="utf-8"))) == ["pass_fail"], \
        "the scanner must flag the planted packet key"
