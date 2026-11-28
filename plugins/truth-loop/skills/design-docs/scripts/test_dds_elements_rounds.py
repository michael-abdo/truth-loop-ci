"""Tests for the design-docs skill: element checks, ready gates, conflicts and review rounds.

Claims C-DDS-34 to C-DDS-43 in docs/specs/design-docs-skill-claims.md, lanes
"elements" (34 to 38) and "rounds-a" (39 to 43). The tests derive from that
claims doc, never from code. The skill does not exist yet, so every claim row
fails today (a missing script fails the test; nothing skips).

How a test runs
- Each test builds its own scratch repo in a temp folder outside any git repo
  (claims section 0.2), then runs the skill scripts as subprocesses with
  `python3 -I` (claims section 0.1). Nothing but the scripts touches the repo.
- Speed: each stage g0 .. g7 runs its scripts once per pytest run for a given
  start state and is kept as a template; every later test restores its own
  private copy of that repo (see _Stages), so no test sees another test's
  writes.
- Nonce text comes from the system random source and differs on every run, so a
  constant answer cannot pass (a template state draws its words once per run).
- Every oracle sits in ORACLES. The known-bad fixtures in fixtures/known-bad/
  hold good and bad inputs for the oracles; test_selftest_34 to test_selftest_43
  feed them in and need every bad input to read red.

Assumptions (also in the report)
- Block hash of a register, reasons or answers block: sha256 of the block's
  lines joined by newline, the block running from its `### ` line to the line
  before the next heading of level 1 to 3, trailing blank lines dropped. The
  spec leaves trailing blank lines open for these blocks; this lane pins the
  dropped reading for reads and writes alike (report item P18).
- `none:` is a bare line inside the element block that replaces the
  `Confirms (draft):` line.
- Rows 36b and 36c add `dim_trigger = 9` so four concerns need no dimension.
- A required signer = a handle on the `Confirms (draft):` line, plus any
  stakeholder whose `signs` holds the element id or is the string "all"
  (a list holding "all" is a bad config, row 05c).
"""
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
PLUGIN = HERE.parents[2]
FIXDIR = PLUGIN / "fixtures" / "known-bad"
SIGNED = PLUGIN / "docs" / "design" / "design-docs-skill-design.md"
CLAIMS_DOC = "docs/specs/design-docs-skill-claims.md"
SCRIPTS = {"SP": "source_pin.py", "CO": "design_cos.py", "DC": "design_check.py",
           "RO": "design_round.py", "RV": "design_review.py"}
SLUG = "acme"
TIMEOUT = 120
E1, E2 = "E-X-01", "E-X-02"
DOC = "docs/design/acme-design.md"
PAGE = "docs/design/build-dashboard.html"
BEGIN = "<!-- build-dashboard:data:begin -->"
END = "<!-- build-dashboard:data:end -->"
LABELS = ["Cites", "Intent", "Decision", "Why this one", "What the other costs",
          "What this one costs", "Confirms (draft)"]
PEOPLE = ".truth/design-cos/acme-people.md"
REASONS = ".truth/design-cos/acme-reasons.md"
DECISIONS = "docs/decisions/acme-decisions.md"
CONFLICTS = "docs/decisions/acme-conflicts.md"
RESULT = ".truth/design-checks/acme.json"
READY = "docs/design/rounds/acme-ready.json"
MANIFEST = "docs/design/acme-design-handoff.json"
STAGES = ["start", "question", "answer", "call", "grade", "ready"]

ROWS = {
    "C-DDS-34": ["34a", "34b", "34c", "34d", "34e", "34f"],
    "C-DDS-35": ["35a", "35b", "35c", "35d", "35e", "35f"],
    "C-DDS-36": ["36a", "36b", "36c", "36d"],
    "C-DDS-37": ["37a", "37b", "37c", "37d", "37e", "37f", "37g", "37h"],
    "C-DDS-38": ["38a", "38b", "38c", "38d", "38e", "38f", "38h"],
    "C-DDS-39": ["39a", "39b", "39c", "39d"],
    "C-DDS-40": ["40a", "40b", "40c", "40d", "40e", "40f", "40g", "40h"],
    "C-DDS-41": ["41a", "41b", "41c", "41d"],
    "C-DDS-42": ["42a", "42b", "42c", "42d", "42e", "42f", "42g"],
    "C-DDS-43": ["43a", "43b", "43c", "43d", "43e", "43f", "43g"],
}
FIXTURES = {
    "C-DDS-34": "C-DDS-34.elements.json", "C-DDS-35": "C-DDS-35.elements.json",
    "C-DDS-36": "C-DDS-36.elements.json", "C-DDS-37": "C-DDS-37.elements.json",
    "C-DDS-38": "C-DDS-38.elements.json", "C-DDS-39": "C-DDS-39.rounds-a.json",
    "C-DDS-40": "C-DDS-40.rounds-a.json", "C-DDS-41": "C-DDS-41.rounds-a.json",
    "C-DDS-42": "C-DDS-42.rounds-a.json", "C-DDS-43": "C-DDS-43.rounds-a.json",
}


def rfile(n):
    return "docs/design/rounds/acme-r%02d.json" % n


def rpage(n):
    return ".truth/design-rounds/r%02d-page.md" % n


def ranswers(n):
    return ".truth/design-rounds/r%02d-answers.md" % n


def packet(n):
    return "docs/design/review/acme-p%02d.json" % n


def sfile(n, handle):
    return ".truth/design-review/acme-p%02d-%s.md" % (n, handle)


# ---------------------------------------------------------------- nonces
_RNG = random.SystemRandom()
_USED = set()


def nword():
    while True:
        w = "".join(_RNG.choice("abcdefghijklmnopqrstuvwxyz") for _ in range(10))
        if w not in _USED:
            _USED.add(w)
            return w


def nwords(n):
    return " ".join(nword() for _ in range(n))


def nfile():
    return "\n".join(nwords(12) for _ in range(10)) + "\n"


def nonce_pool(text):
    return set(re.findall(r"\b[a-z]{10}\b", text))


# ---------------------------------------------------------------- text helpers
def words(text):
    return re.findall(r"[^\W_]+", text.casefold())


def sha(data):
    if isinstance(data, str):
        data = data.encode("utf-8")
    return hashlib.sha256(data).hexdigest()


def block_hash(lines):
    return sha("\n".join(lines))


def dropped(blk):
    """The block with its trailing blank lines dropped."""
    blk = list(blk)
    while blk and not blk[-1].strip():
        blk.pop()
    return blk


def has_tok(text, x):
    return re.search(r"(?<![A-Za-z0-9])%s(?![A-Za-z0-9])" % re.escape(x), text) is not None


def has_word(text, w):
    return re.search(r"(?<![A-Za-z0-9-])%s(?![A-Za-z0-9-])" % re.escape(w), text, re.I) is not None


def has_id(line, ident):
    return re.search(r"(?<![A-Za-z0-9-])%s(?![A-Za-z0-9-])" % re.escape(ident), line) is not None


def _heads(lines):
    out, fence = [], False
    for i, ln in enumerate(lines):
        if ln.lstrip().startswith(("```", "~~~")):
            fence = not fence
            continue
        if fence:
            continue
        m = re.match(r"(#{1,6})[ \t]+", ln)
        if m:
            out.append((i, len(m.group(1))))
    return out


def block_of(text, ident, level, upto, drop_blank):
    lines = text.splitlines()
    heads = _heads(lines)
    for k, (i, lv) in enumerate(heads):
        if lv == level and has_id(lines[i], ident):
            end = len(lines)
            for j, lv2 in heads[k + 1:]:
                if lv2 <= upto:
                    end = j
                    break
            blk = lines[i:end]
            if drop_blank:
                while blk and not blk[-1].strip():
                    blk.pop()
            return blk
    return None


def elem_block_of(text, eid):
    return block_of(text, eid, 4, 4, True)


def reg_block(text, ident):
    return block_of(text, ident, 3, 3, False)


def reason_hash(r, n):
    """Pinned block hash of reasons block RSN-n: sha256 of its lines, trailing blank lines dropped."""
    if not r.exists(REASONS):
        raise SetupFailed("the reasons file does not exist")
    blk = reg_block(r.r(REASONS), "RSN-%02d" % n)
    if blk is None:
        raise SetupFailed("no RSN-%02d block in the reasons file" % n)
    return block_hash(dropped(blk))


def reason_ref(r, n):
    """The reference to block RSN-n: its pinned hash, one space, the location."""
    return "%s .truth/design-cos/acme-reasons.md#RSN-%02d" % (reason_hash(r, n), n)


def newest_rsn(r):
    nums = [int(m) for m in re.findall(r"^### RSN-(\d+)", r.r(REASONS), re.M)]
    if not nums:
        raise SetupFailed("the reasons file holds no RSN block")
    return max(nums)


def elem_ids(text):
    out, fence = [], False
    for ln in text.split("\n"):
        if ln.lstrip().startswith(("```", "~~~")):
            fence = not fence
            continue
        m = None if fence else re.match(r"#### (E-[A-Z0-9]+-[0-9]{2,}) · ", ln)
        if m:
            out.append(m.group(1))
    return out


def page_parts(text):
    lines = text.splitlines()
    pos, nxt = {}, 1
    for i, ln in enumerate(lines):
        m = re.match(r"[ \t]*#*[ \t]*\(([1-5])\)", ln)
        if m and int(m.group(1)) == nxt:
            pos[nxt] = i
            nxt += 1
            if nxt == 6:
                break
    if nxt != 6:
        return None
    return {k: lines[pos[k]:(pos[k + 1] if k < 5 else len(lines))] for k in range(1, 6)}


# ---------------------------------------------------------------- JSON helpers
def sstrs(o):
    if isinstance(o, str):
        yield o
    elif isinstance(o, dict):
        for v in o.values():
            yield from sstrs(v)
    elif isinstance(o, list):
        for v in o:
            yield from sstrs(v)


def kstrs(o):
    if isinstance(o, str):
        yield o
    elif isinstance(o, dict):
        for k, v in o.items():
            yield k
            yield from kstrs(v)
    elif isinstance(o, list):
        for v in o:
            yield from kstrs(v)


def names(o, x):
    return any(x in s for s in sstrs(o))


def holds_text(o, y):
    return any(y in s for s in kstrs(o))


def items_of(o, x):
    out = []

    def walk(v):
        if isinstance(v, dict):
            if any(val == x for val in v.values()):
                out.append(v)
            for k, val in v.items():
                if k == x:
                    out.append(val)
                walk(val)
        elif isinstance(v, list):
            for e in v:
                walk(e)
    walk(o)
    return out


def findings_of(a, key="findings"):
    out = []

    def walk(v):
        if isinstance(v, dict):
            for k, val in v.items():
                if k == key and isinstance(val, list):
                    out.extend(e for e in val if isinstance(e, dict) and "code" in e)
                walk(val)
        elif isinstance(v, list):
            for e in v:
                walk(e)
    walk(a)
    return out


def _fld(e, k):
    v = e.get(k, "")
    return v if isinstance(v, str) else json.dumps(v)


def _holds(e, xs):
    t = " ".join(_fld(e, k) for k in ("file", "id", "detail"))
    return all(has_tok(t, x) for x in xs)


def short(o, n=600):
    s = o if isinstance(o, str) else json.dumps(o, sort_keys=True, default=str)
    return s if len(s) <= n else s[:n] + "...<%d chars>" % len(s)


# ---------------------------------------------------------------- running scripts
class SetupFailed(AssertionError):
    """A setup step of a test failed (the claim under test did not run yet)."""


class Res:
    def __init__(self, argv, code, out, err):
        self.argv, self.code, self.out, self.err = argv, code, out, err

    @property
    def text(self):
        return self.out.decode("utf-8", "replace")

    @property
    def errtext(self):
        return self.err.decode("utf-8", "replace")

    def d(self):
        return {"code": self.code, "out": self.text, "err": self.errtext}


def parse_answer(text):
    if not text.endswith("\n") or text.count("\n") != 1:
        raise ValueError("stdout is not exactly one line: %r" % text[:300])
    try:
        a = json.loads(text)
    except Exception as e:
        raise ValueError("stdout is not JSON: %s" % e)
    if not isinstance(a, dict) or "ok" not in a or "exit" not in a:
        raise ValueError("Answer lacks ok and exit: %r" % text[:300])
    return a


def answer(res):
    try:
        a = parse_answer(res.text)
    except ValueError as e:
        raise AssertionError("%s | exit %s | args %s | stderr %r"
                             % (e, res.code, short(res.argv[4:]), res.errtext[:300]))
    if res.code in (0, 1):
        assert a["exit"] == res.code and a["ok"] is (res.code == 0), \
            "Answer ok/exit disagree with exit %s: %s" % (res.code, short(a))
    return a


class Repo:
    def __init__(self, base, factory):
        self.base, self.factory = Path(base), factory
        self.root, self.cwd, self.home = self.base / "r", self.base / "cwd", self.base / "home"
        for d in (self.root, self.cwd, self.home):
            d.mkdir(parents=True)
        self.env = {"PATH": os.environ.get("PATH", "/usr/bin:/bin"), "HOME": str(self.home),
                    "XDG_CONFIG_HOME": str(self.home / ".config"), "GIT_CONFIG_NOSYSTEM": "1",
                    "GIT_CONFIG_GLOBAL": os.devnull}
        self.slug = SLUG
        self.cfg = {"private": ("m1", "m3"), "top": {}, "signs": {}}
        self.log = {"q": {}, "a": {}}
        self.intent = None

    def p(self, rel):
        return self.root / rel

    def w(self, rel, data):
        f = self.p(rel)
        f.parent.mkdir(parents=True, exist_ok=True)
        f.write_bytes(data.encode("utf-8") if isinstance(data, str) else data)

    def r(self, rel):
        return self.p(rel).read_text(encoding="utf-8")

    def rb(self, rel):
        return self.p(rel).read_bytes()

    def exists(self, rel):
        return self.p(rel).exists()

    def jr(self, rel):
        return json.loads(self.r(rel))

    def git(self, *args):
        return subprocess.run(["git", *args], cwd=self.root, env=self.env,
                              capture_output=True, timeout=60)

    def run(self, name, *args):
        script = SPAWN / SCRIPTS[name]
        if not (HERE / SCRIPTS[name]).exists():
            raise AssertionError("design-docs skill not built: %s is missing" % SCRIPTS[name])
        argv = [sys.executable, "-I", "-S", str(script), "--repo", str(self.root)]
        if name != "SP":
            argv += ["--slug", self.slug]
        argv += [str(a) for a in args]
        try:
            cp = subprocess.run(argv, cwd=self.cwd, env=self.env, capture_output=True, timeout=TIMEOUT)
        except subprocess.TimeoutExpired:
            raise AssertionError("timeout after %ss: %s %s" % (TIMEOUT, name, short(list(args))))
        return Res(argv, cp.returncode, cp.stdout, cp.stderr)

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

    def must(self, res, what, expect=None):
        try:
            a = answer(res)
        except AssertionError as e:
            raise SetupFailed("setup step '%s' gave no valid Answer: %s" % (what, e))
        if res.code != 0:
            raise SetupFailed("setup step '%s' exit %s: %s" % (what, res.code, short(a)))
        if expect is not None and not names(a, expect):
            raise SetupFailed("setup step '%s' does not name %s: %s" % (what, expect, short(a)))
        return a

    def snap(self):
        files, dirs = {}, []
        for d, ds, fs in os.walk(self.root):
            if ".git" in ds:
                ds.remove(".git")
            for n in ds:
                dirs.append(str(Path(d, n).relative_to(self.root)))
            for n in fs:
                f = Path(d, n)
                files[str(f.relative_to(self.root))] = sha(f.read_bytes())
        return {"files": files, "dirs": sorted(dirs)}

    def full_dc(self):
        return self.dc()

    def write_config(self):
        self.w(".truth/design-docs.toml",
               config_text(self.cfg["private"], self.cfg["top"], self.cfg["signs"]))

    def clone(self):
        other = self.factory()
        shutil.rmtree(other.root)
        shutil.copytree(self.root, other.root, symlinks=True)
        other.cfg = copy.deepcopy(self.cfg)
        other.log = copy.deepcopy(self.log)
        other.intent = self.intent
        return other


def config_text(private=("m1", "m3"), top=None, signs=None):
    signs = signs or {}
    out = ['schema = "truth-design-docs/1"', 'read_tools = ["reader-a"]',
           'public_locators = ["pub:*"]',
           "private_models = [%s]" % ", ".join('"%s"' % m for m in private)]
    for k, v in (top or {}).items():
        out.append("%s = %s" % (k, json.dumps(v)))
    out += ["[roots]", 'pub = "public"', 'notes = "notes"', "[owner]", 'handle = "own"']
    for h in ("ann", "bob"):
        out += ["[[stakeholders]]", 'handle = "%s"' % h, 'role = "lead"',
                "signs = %s" % json.dumps(signs.get(h, [])), 'channel = "desk"']
    return "\n".join(out) + "\n"


@pytest.fixture
def mk():
    made = []

    def make():
        base = Path(tempfile.mkdtemp(prefix="dds-er-")).resolve()
        for p in [base] + list(base.parents):
            assert not (p / ".git").exists(), "scratch folder sits inside a git repo"
        made.append(base)
        return Repo(base, make)
    yield make
    for b in made:
        shutil.rmtree(b, ignore_errors=True)


# ---------------------------------------------------------------- oracles
# Each oracle takes one dict and returns None (pass) or a reason (fail). The
# known-bad fixtures feed them good and bad dicts (the test_selftest_NN tests).
ORACLES = {}


def oracle(f):
    ORACLES[f.__name__] = f
    return f


def chk(key, **inp):
    why = ORACLES[key](inp)
    assert why is None, "%s: %s | input: %s" % (key, why, short(inp))


def missing_has(a, eid, handle):
    found = []

    def walk(v):
        if isinstance(v, dict):
            for k, val in v.items():
                if k == "missing" and isinstance(val, list):
                    found.extend(val)
                walk(val)
        elif isinstance(v, list):
            for e in v:
                walk(e)
    walk(a)
    for e in found:
        t = e if isinstance(e, str) else json.dumps(e)
        if has_tok(t, eid) and has_tok(t, handle):
            return True
    return False


def _ans(i):
    a = i.get("answer")
    return a if isinstance(a, dict) else None


def _hits(i, key="findings"):
    a = _ans(i)
    return [f for f in findings_of(a, key)
            if (i.get("find") is None or f.get("code") == i["find"]) and _holds(f, i.get("names", []))]


@oracle
def finding(i):
    """Exit 1, and a finding (of code `find`, any code if None) whose file, id and detail hold every name."""
    a = _ans(i)
    if a is None:
        return "no Answer"
    if i.get("code") != 1 or a.get("exit") != 1 or a.get("ok") is not False:
        return "not an exit-1 Answer (exit %r, Answer exit %r ok %r)" % (i.get("code"), a.get("exit"), a.get("ok"))
    if not _hits(i):
        return "no finding %s naming %s among %d findings" % (i.get("find"), i.get("names"), len(findings_of(a)))
    return None


@oracle
def no_finding(i):
    """No finding of code `find` (any code if None) holds every name."""
    if _ans(i) is None:
        return "no Answer"
    hit = _hits(i)
    return ("finding present: %s" % short(hit[0])) if hit else None


@oracle
def note(i):
    """Exit 0 and a note of code `find` whose file, id and detail hold every name."""
    if _ans(i) is None:
        return "no Answer"
    if i.get("code", 0) != 0:
        return "exit %r, wanted 0" % i.get("code")
    return None if _hits(i, "notes") else "no note %s naming %s" % (i.get("find"), i.get("names"))


@oracle
def exit_is(i):
    if "code" not in i or "want" not in i:
        return "no input"
    want = i.get("want")
    want = want if isinstance(want, list) else [want]
    return None if i.get("code") in want else "exit %r, wanted %r" % (i.get("code"), want)


@oracle
def refusal(i):
    """Refusal triple: exit 1, Answer ok false and exit 1, snapshot unchanged."""
    res = i.get("res") or {}
    if res.get("code") != 1:
        return "exit %r, wanted 1" % res.get("code")
    try:
        a = parse_answer(res.get("out", ""))
    except ValueError as e:
        return str(e)
    if a["ok"] is not False or a["exit"] != 1:
        return "Answer says ok %r exit %r" % (a["ok"], a["exit"])
    if "before" not in i or "after" not in i:
        return "no snapshots given"
    return None if i["before"] == i["after"] else "the repo changed"


@oracle
def usage(i):
    """Usage triple: exit 2, empty stdout, one stderr reason line (no Traceback, no "can't open file"), snapshot unchanged."""
    res = i.get("res") or {}
    if res.get("code") != 2:
        return "exit %r, wanted 2" % res.get("code")
    if res.get("out"):
        return "stdout is not empty: %s" % short(res["out"])
    err = (res.get("err") or "").strip()
    if len(err.splitlines()) != 1:
        return "stderr has %d lines, wanted one reason line" % len(err.splitlines())
    if "Traceback" in err or "can't open file" in err:
        return "python failed to run the script: %s" % short(err)
    if "before" not in i or "after" not in i:
        return "no snapshots given"
    return None if i["before"] == i["after"] else "the repo changed"


@oracle
def step_gate(i):
    """Step gate (R-DDS-02): the usage triple's shape (exit 2, empty stdout, one stderr line, no traceback, snapshot unchanged) and a stderr line that names the open step."""
    why = usage(i)
    if why is not None:
        return why
    step = i.get("step") or ""
    err = i["res"].get("err") or ""
    if not step or step not in err:
        return "stderr does not name the open step %r: %s" % (step, short(err))
    return None


@oracle
def no_new_under(i):
    """No file path under `prefix` exists after that did not exist before."""
    if "before" not in i or "after" not in i or not i.get("prefix"):
        return "no snapshots or prefix given"
    new = sorted(f for f in i["after"]["files"]
                 if f.startswith(i["prefix"]) and f not in i["before"]["files"])
    return ("new file(s) under %s: %s" % (i["prefix"], new)) if new else None


@oracle
def names_ans(i):
    a = _ans(i)
    if a is None:
        return "no Answer"
    want = i.get("present", True)
    if names(a, i["x"]) != want:
        return "Answer %s %r" % ("lacks" if want else "names", i["x"])
    return None


@oracle
def has_text(i):
    t = i.get("text")
    if not isinstance(t, str):
        return "no text"
    keys = ("first", "holds", "absent", "tok", "word", "absent_tok", "absent_word", "implies")
    if not any(i.get(k) for k in keys):
        return "no condition given"
    if i.get("first") is not None and (t.splitlines() or [""])[0] != i["first"]:
        return "first line is %r, wanted %r" % ((t.splitlines() or [""])[0], i["first"])
    for x in i.get("holds", []):
        if x not in t:
            return "text lacks %r" % x
    for x in i.get("absent", []):
        if x in t:
            return "text holds %r" % x
    for x in i.get("tok", []):
        if not has_tok(t, x):
            return "text lacks token %r" % x
    for x in i.get("word", []):
        if not has_word(t, x):
            return "text lacks word %r" % x
    for x in i.get("absent_tok", []):
        if has_tok(t, x):
            return "text holds token %r" % x
    for x in i.get("absent_word", []):
        if has_word(t, x):
            return "text holds word %r" % x
    # implies: [[words], then] reads line by line and leaves the layout free: a
    # line that holds every word of the first list must hold the second word too.
    for ifs, then in i.get("implies", []):
        if not ifs or not then:
            return "an implies rule with no words"
        for ln in t.splitlines():
            if all(has_word(ln, x) for x in ifs) and not has_word(ln, then):
                return "a line holds %s and lacks %r: %r" % (ifs, then, ln[:80])
    return None


@oracle
def json_has(i):
    o = i.get("obj")
    if o is None:
        return "no JSON"
    keys = ("top", "text", "no_words", "any")
    if not any(i.get(k) for k in keys):
        return "no condition given"
    for k, v in (i.get("top") or {}).items():
        if not isinstance(o, dict) or o.get(k) != v:
            return "top-level %r is %r, wanted %r" % (k, o.get(k) if isinstance(o, dict) else None, v)
    for x in i.get("text", []):
        if not holds_text(o, x):
            return "JSON lacks %r" % x
    ws = set(w for s in kstrs(o) for w in words(s))
    for x in i.get("no_words", []):
        if x.casefold() in ws:
            return "JSON holds the word %r" % x
    if i.get("any"):
        if not any(all(holds_text(o, t) for t in alt) for alt in i["any"]):
            return "JSON holds none of %s" % short(i["any"])
    return None


@oracle
def item_has(i):
    """Items of an id (claims section 0.1): some item holds all `text` and `eq_str`; none holds an `absent_eq` value."""
    its = items_of(i.get("obj"), i.get("item"))
    keys = ("text", "eq_str", "absent_eq")
    if not any(i.get(k) for k in keys):
        return "no condition given"
    for it in its:
        vals = set(sstrs(it))
        if any(x in vals for x in i.get("absent_eq", [])):
            return "an item of %r holds one of %s" % (i["item"], i["absent_eq"])
    for it in its:
        vals = set(sstrs(it))
        if (all(holds_text(it, x) for x in i.get("text", []))
                and all(x in vals for x in i.get("eq_str", []))):
            return None
    return "no item of %r holds %s" % (i["item"], short({k: i[k] for k in keys if i.get(k)}))


@oracle
def eq(i):
    if "a" not in i or "b" not in i or i["a"] in (None, "", [], {}):
        return "nothing to compare"
    return None if i["a"] == i["b"] else "%s != %s" % (short(i["a"]), short(i["b"]))


@oracle
def path_is(i):
    if "found" not in i or "want" not in i:
        return "no input"
    return None if i["found"] == i["want"] else "%s %s" % (i.get("path"), "exists" if i["found"] else "is missing")


@oracle
def part_line(i):
    parts = page_parts(i.get("page", ""))
    if parts is None:
        return "page lacks parts (1) to (5) in order"
    if not i.get("ids"):
        return "no ids given"
    for ln in parts.get(i["part"], []):
        if (all(has_id(ln, x) for x in i["ids"])
                and (i.get("state") is None or has_word(ln, i["state"]))
                and not any(has_word(ln, o) for o in i.get("others", []))):
            return None
    return "no line of part (%s) names %s%s" % (i["part"], i["ids"], (" as " + i["state"]) if i.get("state") else "")


@oracle
def part_names(i):
    parts = page_parts(i.get("page", ""))
    if parts is None:
        return "page lacks parts (1) to (5) in order"
    if not i.get("ids"):
        return "no ids given"
    lines = parts.get(i["part"], [])
    for x in i["ids"]:
        if not any(has_id(ln, x) for ln in lines):
            return "part (%s) names no %s" % (i["part"], x)
    for x in i.get("absent", []):
        if any(has_id(ln, x) for ln in lines):
            return "part (%s) names %s" % (i["part"], x)
    return None


@oracle
def only_label(i):
    a = _ans(i)
    if a is None:
        return "no Answer"
    for f in findings_of(a):
        if f.get("code") == "label_missing" and _holds(f, [i["eid"]]) and not _holds(f, [i["label"]]):
            return "label_missing names %s but not %s: %s" % (i["eid"], i["label"], short(f))
    return None


@oracle
def missing(i):
    a = _ans(i)
    if a is None:
        return "no Answer"
    if not i.get("handles"):
        return "no handles given"
    for h in i["handles"]:
        if not missing_has(a, i["eid"], h):
            return "missing lacks %s with %s" % (i["eid"], h)
    return None


# ---------------------------------------------------------------- doc edits
def _span(lines, ident, level, upto):
    heads = _heads(lines)
    for k, (i, lv) in enumerate(heads):
        if lv == level and has_id(lines[i], ident):
            end = len(lines)
            for j, lv2 in heads[k + 1:]:
                if lv2 <= upto:
                    end = j
                    break
            return i, end
    return None


def edit_block(text, ident, level, upto, fn):
    lines = text.split("\n")
    sp = _span(lines, ident, level, upto)
    if sp is None:
        raise SetupFailed("no block %s in the file" % ident)
    i, end = sp
    blk, tail = lines[i:end], []
    while blk and not blk[-1].strip():
        tail.append(blk.pop())
    return "\n".join(lines[:i] + fn(blk) + tail + lines[end:])


def edit_elem(text, eid, fn):
    return edit_block(text, eid, 4, 4, fn)


def set_label(r, eid, label, value, path=DOC):
    """value None removes the line; "" leaves `Label:` with nothing after it."""
    hit = []

    def fn(blk):
        out = []
        for ln in blk:
            if ln.startswith(label + ":"):
                hit.append(1)
                if value is None:
                    continue
                out.append(("%s: %s" % (label, value)) if value != "" else label + ":")
            else:
                out.append(ln)
        return out
    r.w(path, edit_elem(r.r(path), eid, fn))
    if not hit:
        raise SetupFailed("label %s missing in %s" % (label, eid))


def get_label(r, eid, label, path=DOC):
    blk = elem_block_of(r.r(path), eid)
    if blk is None:
        raise SetupFailed("no element %s" % eid)
    for ln in blk:
        if ln.startswith(label + ":"):
            return ln[len(label) + 1:].strip()
    raise SetupFailed("label %s missing in %s" % (label, eid))


def add_line_after(r, eid, label, line, path=DOC):
    hit = []

    def fn(blk):
        out = []
        for ln in blk:
            out.append(ln)
            if ln.startswith(label + ":"):
                hit.append(1)
                out.append(line)
        return out
    r.w(path, edit_elem(r.r(path), eid, fn))
    if not hit:
        raise SetupFailed("label %s missing in %s" % (label, eid))


def tweak(r, eid, label, path=DOC):
    """Replace one nonce word in the value of a label with a fresh nonce word."""
    old = get_label(r, eid, label, path)
    m = re.search(r"\b[a-z]{10}\b", old)
    if not m:
        raise SetupFailed("no nonce word in %s of %s" % (label, eid))
    new = old[:m.start()] + nword() + old[m.end():]
    set_label(r, eid, label, new, path)
    return old, new


def tweak_decision(r, did, label="Intent"):
    """Replace one nonce word on the `label:` line of a decision block with a fresh nonce word."""
    hit = []

    def fn(blk):
        out = []
        for ln in blk:
            if ln.startswith(label + ":") and not hit:
                m = re.search(r"\b[a-z]{10}\b", ln)
                if not m:
                    raise SetupFailed("no nonce word in %s of %s" % (label, did))
                ln = ln[:m.start()] + nword() + ln[m.end():]
                hit.append(1)
            out.append(ln)
        return out
    text = edit_block(r.r(DECISIONS), did, 3, 3, fn)
    if not hit:
        raise SetupFailed("label %s missing in %s" % (label, did))
    r.w(DECISIONS, text)


def del_elem(r, eid, path=DOC):
    lines = r.r(path).split("\n")
    sp = _span(lines, eid, 4, 4)
    if sp is None:
        raise SetupFailed("no element %s" % eid)
    r.w(path, "\n".join(lines[:sp[0]] + lines[sp[1]:]))


def append_text(r, path, text):
    old = r.r(path) if r.exists(path) else ""
    r.w(path, old + text)


def elem_lines(eid, title, cites, intent, confirms, cite="S-04#L1-2"):
    dec = ("%s (%s)" % (nwords(3), cite)) if cite else nwords(3)
    out = ["#### %s · %s" % (eid, title), "Cites: %s" % ", ".join(cites), "Intent: %s" % intent,
           "Decision: %s" % dec, "Why this one: %s" % nwords(3),
           "What the other costs: %s" % nwords(3), "What this one costs: %s" % nwords(3)]
    if confirms is not None:
        out.append("Confirms (draft): %s" % ", ".join(confirms))
    return out


def add_elem(r, eid, title="u", cites=("D-X-01",), intent=None, confirms=("ann", "bob"), cite="S-04#L1-2"):
    lines = elem_lines(eid, title, cites, intent or r.intent, confirms, cite)
    append_text(r, DOC, "\n" + "\n".join(lines) + "\n")


def hand_edit_json(r, rel, fn):
    o = json.loads(r.r(rel))
    new = fn(o)
    r.w(rel, json.dumps(new, indent=1, sort_keys=True) + "\n")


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


_stage = _Stages(base=lambda r: r.base, root=lambda r: r.root, skip=("factory",))


# ---------------------------------------------------------------- builders (claims section 0.2)
@_stage
def g0(r):
    r.git("init", "-q")
    r.git("config", "user.name", "tester")
    r.git("config", "user.email", "tester@example.invalid")
    r.w("notes/ann.txt", nfile())
    r.w("notes/bob.txt", nfile())
    r.w("public/a.txt", nfile())
    r.write_config()


def pin(r, sid, kind, locator, ext, data, model, tool=None):
    a = r.must(r.sp("next-id"), "SP next-id")
    if sid not in re.findall(r"\bS-\d{2,}\b", json.dumps(a)):
        raise SetupFailed("SP next-id gave %s, wanted %s" % (short(a), sid))
    rel = ".truth/sources/%s.%s" % (sid, ext)
    r.w(rel, data)
    args = ["add", "--id", sid, "--kind", kind, "--locator", locator, "--file", rel, "--model", model]
    if tool:
        args += ["--tool", tool]
    r.must(r.sp(*args), "SP add " + sid)


@_stage
def g1(r, s05=False):
    pin(r, "S-01", "session", "session:own-01", "md", nfile(), "m1")
    pin(r, "S-02", "transcript", "notes:ann.txt", "txt", r.rb("notes/ann.txt"), "m1")
    pin(r, "S-03", "transcript", "notes:bob.txt", "txt", r.rb("notes/bob.txt"), "m1")
    pin(r, "S-04", "system", "pub:a.txt", "txt", r.rb("public/a.txt"), "m2", tool="reader-a")
    if s05:
        pin(r, "S-05", "session", "session:ann-01", "md", nfile(), "m1")
    r.must(r.dc("--only", "sources"), "DC sources")


@_stage
def g2(r, park=False):
    r.must(r.co("open"), "CO open")
    r.must(r.co("value", "add", "--handle", "own", "--text", nwords(3), "--cite", "S-01#L1-2",
                "--status", "confirmed"), "CO value own", "VAL-own-01")
    r.must(r.co("value", "add", "--handle", "ann", "--text", nwords(3), "--cite", "S-02#L1-2"),
           "CO value ann", "VAL-ann-01")
    r.must(r.co("value", "add", "--handle", "bob", "--text", nwords(3), "--cite", "S-03#L1-2"),
           "CO value bob", "VAL-bob-01")
    r.must(r.co("concern", "add", "--handle", "ann", "--value", "VAL-ann-01", "--cite", "S-02#L3-4",
                "--text", "What if " + nwords(3)), "CO concern ann", "CON-ann-01")
    r.must(r.co("concern", "add", "--handle", "bob", "--value", "VAL-bob-01", "--cite", "S-03#L3-4",
                "--text", "What if " + nwords(3)), "CO concern bob", "CON-bob-01")
    r.intent = "every " + nword()
    r.must(r.co("decision", "add", "--area", "X", "--title", "t", "--intent", r.intent,
                "--concern", "CON-ann-01", "--concern", "CON-bob-01"), "CO decision add", "D-X-01")
    r.must(r.co("decision", "confirm", "--id", "D-X-01", "--cite", "S-01#L5-6"), "CO decision confirm")
    if park:
        r.must(r.co("concern", "add", "--handle", "ann", "--value", "VAL-ann-01", "--cite", "S-02#L7-8",
                    "--text", "What if " + nwords(3)), "CO concern ann 2", "CON-ann-02")
        r.must(r.co("park", "--concern", "CON-ann-02", "--reason-text", nwords(3), "--cite", "S-01#L7-8"),
               "CO park")
    r.must(r.dc("--only", "sources"), "DC sources")
    r.must(r.dc("--only", "register"), "DC register")


@_stage
def g3(r, two=False, confirms=("ann", "bob"), not_asked=None, cites=("D-X-01",)):
    lines = elem_lines(E1, "t", cites, r.intent, confirms)
    if not_asked:
        lines.append("not asked: %s %s" % (not_asked, reason_ref(r, newest_rsn(r))))
    if two:
        lines += [""] + elem_lines(E2, "u", ("D-X-01",), r.intent, ("ann", "bob"))
    r.w(DOC, "\n".join(lines) + "\n")
    r.must(r.dc("--only", "sources"), "DC sources")
    r.must(r.dc("--only", "register"), "DC register")
    r.must(r.dc("--only", "elements"), "DC elements")


@_stage
def g4(r, upto="ready", strict=True, cause="S-04#L1-2", drafter="m1", support="L1-2"):
    ids = elem_ids(r.r(DOC))
    stop = STAGES.index(upto)
    r.log["ids"] = ids
    r.log["start1"] = r.must(r.ro("start", "--drafter-model", drafter, "--cause", cause), "RO start")

    def each(stage, fn):
        if STAGES.index(stage) <= stop:
            for k, eid in enumerate(ids, 1):
                fn(k, eid)

    def question(k, eid):
        text, qid = nwords(3), "Q-r01-%02d" % k
        r.must(r.ro("question", "add", "--round", 1, "--element", eid, "--kind", "restate", "--text", text),
               "RO question " + eid, qid)
        r.log["q"][eid] = {"id": qid, "text": text}

    def answer_(k, eid):
        text, aid = nwords(8), "A-r01-%02d" % k
        a = r.must(r.ro("answer", "--round", 1, "--question", r.log["q"][eid]["id"], "--kind", "answer",
                        "--text", text), "RO answer " + eid, aid)
        r.log["a"][eid] = {"id": aid, "text": text, "answer": a}

    def call(k, eid):
        r.must(r.ro("call", "--round", 1, "--role", "grader", "--model", "m3", "--input",
                    r.log["a"][eid]["id"], "--input", eid), "RO call " + eid, "1:%d" % k)

    def grade(k, eid):
        r.must(r.ro("grade", "--round", 1, "--question", r.log["q"][eid]["id"], "--answer",
                    r.log["a"][eid]["id"], "--grade", "match", "--call", "1:%d" % k, "--support", support),
               "RO grade " + eid)

    each("question", question)
    each("answer", answer_)
    each("call", call)
    each("grade", grade)
    if stop >= STAGES.index("ready"):
        d1 = r.full_dc()
        if strict and d1.code != 0:
            raise SetupFailed("full DC before ready exit %s: %s" % (d1.code, short(d1.text)))
        r.must(r.ro("ready", "--round", 1), "RO ready")
        d2 = r.full_dc()
        if strict and d2.code != 0:
            raise SetupFailed("full DC after ready exit %s: %s" % (d2.code, short(d2.text)))


@_stage
def g5(r):
    return r.must(r.rv("release"), "RV release", "P-acme-01")


@_stage
def g6(r, two=False):
    for eid in ([E1, E2] if two else [E1]):
        for h, src in (("ann", "S-02"), ("bob", "S-03")):
            r.must(r.rv("record", "--packet", "P-acme-01", "--element", eid, "--handle", h, "--verdict", "yes",
                        "--cite", src + "#L5-6"), "RV record %s %s" % (eid, h))
    r.must(r.dc("--signoff"), "DC signoff")


@_stage
def g7(r):
    r.must(r.dc("--handoff"), "DC handoff")
    r.must(r.dc("--handoff", "--check"), "DC handoff check")


def build(mk, n, park=False, s05=False, two=False, private=("m1", "m3"), top=None, signs=None,
          g3kw=None, g4kw=None):
    r = mk()
    r.cfg = {"private": tuple(private), "top": dict(top or {}), "signs": dict(signs or {})}
    g0(r)
    if n >= 1:
        g1(r, s05)
    if n >= 2:
        g2(r, park)
    if n >= 3:
        g3(r, two, **(g3kw or {}))
    if n >= 4:
        g4(r, **(g4kw or {}))
    if n >= 5:
        g5(r)
    if n >= 6:
        g6(r, two)
    if n >= 7:
        g7(r)
    return r


# ---------------------------------------------------------------- call wrappers
def dc(r, *args):
    res = r.dc(*args)
    return res, answer(res)


def refuse(r, name, *args):
    before = r.snap()
    res = r.run(name, *args)
    chk("refusal", res=res.d(), before=before, after=r.snap())
    return res


def usage_call(r, name, *args):
    before = r.snap()
    res = r.run(name, *args)
    chk("usage", res=res.d(), before=before, after=r.snap())
    return res


def run_ok(r, name, *args):
    res = r.run(name, *args)
    chk("exit_is", code=res.code, want=0)
    return res, answer(res)


def next_round(r, cause="S-04#L1-2", drafter="m1"):
    """After an edit: a full DC (exit not read), then RO start."""
    r.full_dc()
    return r.ro("start", "--drafter-model", drafter, *(["--cause", cause] if cause else []))


def listing(r, *dirs):
    out = []
    for d in dirs:
        base = r.p(d)
        if base.exists():
            out += sorted(str(f.relative_to(r.root)) for f in base.rglob("*") if f.is_file())
    return out


# ================================================================ lane elements: C-DDS-34 to C-DDS-38
def elements(r, *extra):
    return dc(r, "--only", "elements", *extra)


def hand_empty(r, path, ident, label, level=3):
    """Hand-empty one `Label:` line inside a register block."""
    hit = []

    def fn(blk):
        out = []
        for ln in blk:
            if ln.startswith(label + ":"):
                hit.append(1)
                out.append(label + ":")
            else:
                out.append(ln)
        return out
    r.w(path, edit_block(r.r(path), ident, level, level, fn))
    if not hit:
        raise SetupFailed("no %s line in %s" % (label, ident))


def hand_set(r, path, ident, label, value, level=3):
    """Hand-set one `Label:` line inside a register block to `Label: value`."""
    hit = []

    def fn(blk):
        out = []
        for ln in blk:
            if ln.startswith(label + ":") and not hit:
                hit.append(1)
                out.append("%s: %s" % (label, value))
            else:
                out.append(ln)
        return out
    r.w(path, edit_block(r.r(path), ident, level, level, fn))
    if not hit:
        raise SetupFailed("no %s line in %s" % (label, ident))


def cfl_block(r, cid="CFL-01"):
    assert r.exists(CONFLICTS), "the conflicts file does not exist"
    blk = reg_block(r.r(CONFLICTS), cid)
    assert blk is not None, "no %s block in the conflicts file" % cid
    return "\n".join(blk)


def open_cfl(r, kind="value", entries="VAL-ann-01,VAL-bob-01", title="t"):
    ids = entries.split(",")
    n1, n2 = nwords(3), nwords(3)
    r.must(r.co("conflict", "add", "--kind", kind, "--entries", entries, "--protects",
                "%s=%s;%s=%s" % (ids[0], n1, ids[1], n2), "--title", title), "CO conflict add", "CFL-01")
    return n1, n2


def owner_act(r, act, cid="CFL-01"):
    return r.co("conflict", "act", "--id", cid, "--act", act, "--reason-text", nwords(3),
                "--cite", "S-01#L7-8")


def grade_repo(mk, **kw):
    """G4 up to the grade (no ready mark yet): one element, grader call 1:1."""
    return build(mk, 4, g4kw={"upto": "grade"}, **kw)


def reader_call(r, model="m3"):
    return r.ro("call", "--round", 1, "--role", "conflict-reader", "--model", model,
                "--input", "REGISTER", "--input", "D-X-01")


def not_ready(r, res, a):
    chk("exit_is", code=res.code, want=1)
    chk("path_is", path=READY, found=r.exists(READY), want=False)


# ---------------------------------------------------------------- C-DDS-34
OTHER = {E1: E2, E2: E1}


def elements_two(mk):
    """G3 plus a second, intact element E-X-02 (cites D-X-01, Confirms ann and bob)."""
    return build(mk, 3, two=True)


@pytest.mark.parametrize("bad", [E1, E2])
def test_34a_cites_emptied(mk, bad):
    """@claim C-DDS-34 — row 34a: an emptied Cites line gives no_decision_cited naming that element, never its intact neighbour."""
    r = elements_two(mk)
    set_label(r, bad, "Cites", "")
    res, a = elements(r)
    chk("finding", code=res.code, answer=a, find="no_decision_cited", names=[bad])
    chk("no_finding", answer=a, find=None, names=[OTHER[bad]])


@pytest.mark.parametrize("bad", [E1, E2])
def test_34b_decision_unknown(mk, bad):
    """@claim C-DDS-34 — row 34b: a cited id the decisions file lacks gives decision_unknown naming that element and the id, never its intact neighbour."""
    r = elements_two(mk)
    set_label(r, bad, "Cites", "D-X-09")
    res, a = elements(r)
    chk("finding", code=res.code, answer=a, find="decision_unknown", names=[bad, "D-X-09"])
    chk("no_finding", answer=a, find=None, names=[OTHER[bad]])


@pytest.mark.parametrize("bad", [E1, E2])
def test_34c_decision_open(mk, bad):
    """@claim C-DDS-34 — row 34c: a cited decision still Open gives decision_open naming that element only; its twin confirmed gives none."""
    r = elements_two(mk)
    r.must(r.co("decision", "add", "--area", "X", "--title", "u", "--intent", "every " + nword(),
                "--concern", "CON-ann-01"), "CO decision add", "D-X-02")
    set_label(r, bad, "Cites", "D-X-02")
    res, a = elements(r)
    chk("finding", code=res.code, answer=a, find="decision_open", names=[bad])
    chk("no_finding", answer=a, find=None, names=[OTHER[bad]])
    r.must(r.co("decision", "confirm", "--id", "D-X-02", "--cite", "S-01#L7-8"), "CO decision confirm")
    res2, a2 = elements(r)
    chk("no_finding", answer=a2, find="decision_open", names=[bad])


@pytest.mark.parametrize("label", LABELS,
                         ids=["cites", "intent", "decision", "why-this-one", "what-the-other-costs",
                              "what-this-one-costs", "confirms-draft"])
def test_34d_label_missing(mk, label):
    """@claim C-DDS-34 — row 34d: one label line removed gives label_missing naming that element and that label, never the intact neighbour."""
    bad = E1 if LABELS.index(label) % 2 == 0 else E2
    r = elements_two(mk)
    set_label(r, bad, label, None)
    res, a = elements(r)
    chk("finding", code=res.code, answer=a, find="label_missing", names=[bad, label])
    chk("only_label", answer=a, eid=bad, label=label)
    chk("no_finding", answer=a, find=None, names=[OTHER[bad]])


@pytest.mark.parametrize("label", ["Cites", "Why this one", "Confirms (draft)"],
                         ids=["cites", "why-this-one", "confirms-draft"])
def test_34d_label_must_start_the_line(mk, label):
    """@claim C-DDS-34 — row 34d: a label that sits inside a line (not at its start) still counts as missing."""
    r = build(mk, 3)
    old = get_label(r, E1, label)
    set_label(r, E1, label, None)
    add_line_after(r, E1, "Intent", "note %s: %s" % (label, old))
    res, a = elements(r)
    chk("finding", code=res.code, answer=a, find="label_missing", names=[E1, label])


@pytest.mark.parametrize("label", LABELS[:6],
                         ids=["cites", "intent", "decision", "why-this-one", "what-the-other-costs",
                              "what-this-one-costs"])
def test_34d_valid_none_line_excuses_only_confirms(mk, label):
    """@claim C-DDS-34 — row 34d: a valid none line excuses `Confirms (draft):` only; with any one of the other six labels removed, label_missing still names that element and that label, and none names `Confirms (draft):`."""
    r = build(mk, 3, park=True)
    set_label(r, E1, "Confirms (draft)", None)
    add_line_after(r, E1, "What this one costs", "none: %s" % reason_ref(r, newest_rsn(r)))
    res0, a0 = elements(r)
    chk("no_finding", answer=a0, find="label_missing", names=[E1])
    set_label(r, E1, label, None)
    res, a = elements(r)
    chk("finding", code=res.code, answer=a, find="label_missing", names=[E1, label])
    chk("only_label", answer=a, eid=E1, label=label)
    chk("no_finding", answer=a, find="label_missing", names=[E1, "Confirms (draft)"])


@pytest.mark.parametrize("bad", [E1, E2])
def test_34e_chain_no_concern(mk, bad):
    """@claim C-DDS-34 — row 34e: a decision whose Concerns line is hand-emptied gives chain_no_concern for the element citing it, not for one whose decision still holds a concern."""
    r = elements_two(mk)
    good = OTHER[bad]
    r.must(r.co("decision", "add", "--area", "X", "--title", "u", "--intent", "every " + nword(),
                "--concern", "CON-ann-01"), "CO decision add", "D-X-02")
    r.must(r.co("decision", "confirm", "--id", "D-X-02", "--cite", "S-01#L7-8"), "CO decision confirm")
    set_label(r, good, "Cites", "D-X-02")
    hand_empty(r, DECISIONS, "D-X-01", "Concerns")
    res, a = elements(r)
    chk("finding", code=res.code, answer=a, find="chain_no_concern", names=[bad])
    chk("no_finding", answer=a, find=None, names=[good])


@pytest.mark.parametrize("named", ["CON-ann-99", "VAL-ann-01"], ids=["no-such-record", "a-value"])
def test_34e_concerns_line_that_names_no_concern(mk, named):
    """@claim C-DDS-34 — row 34e: a decision whose Concerns line names only an id that holds no concern (an id with no record, or the id of a value) gives chain_no_concern for the element citing it; the intact decision gives none."""
    r = elements_two(mk)
    res0, a0 = elements(r)
    chk("no_finding", answer=a0, find="chain_no_concern", names=[E1])
    hand_set(r, DECISIONS, "D-X-01", "Concerns", named)
    res, a = elements(r)
    chk("finding", code=res.code, answer=a, find="chain_no_concern", names=[E1])


def test_34f_other_headings_are_not_elements(mk):
    """@claim C-DDS-34 — row 34f: register-style headings after the element block read clean and name nothing."""
    r = build(mk, 3)
    append_text(r, DOC, "\n### D-X-01 · t\n### CFL-01 · t\n### CON-ann-01\n")
    res, a = elements(r)
    chk("exit_is", code=res.code, want=0)
    for x in ("D-X-01", "CFL-01", "CON-ann-01"):
        chk("no_finding", answer=a, find=None, names=[x])


def test_34f_other_files_are_not_read(mk):
    """@claim C-DDS-34 — row 34f: a label-less element block in another file is never read; the same block in the design doc is."""
    r = build(mk, 3)
    twin = r.clone()
    r.w("docs/design/other.md", "#### E-X-02 · t\n")
    res, a = elements(r)
    chk("exit_is", code=res.code, want=0)
    chk("no_finding", answer=a, find=None, names=[E2])
    append_text(twin, DOC, "\n#### E-X-02 · t\n")
    res2, a2 = elements(twin)
    chk("finding", code=res2.code, answer=a2, find="label_missing", names=[E2])


def test_34f_fenced_element_heading_is_not_read(mk):
    """@claim C-DDS-34 — row 34f: an element heading with no labels inside a code fence in the design doc is not read as an element."""
    r = build(mk, 3)
    append_text(r, DOC, "\n```\n#### E-X-03 · t\n```\n")
    res, a = elements(r)
    chk("exit_is", code=res.code, want=0)
    chk("no_finding", answer=a, find=None, names=["E-X-03"])


def test_34f_a_real_element_after_a_closed_fence_is_read(mk):
    """@claim C-DDS-34 — row 34f: after a block `#### E-X-03 · t` with no labels inside a code fence (a line of three backticks before and after it), a real label-less `#### E-X-02 · t` heading outside the fence reads label_missing naming E-X-02, and no finding names E-X-03 (spec line 78: an element block runs to the next heading "outside a code fence", so the fence ends at its closing line)."""
    r = build(mk, 3)
    append_text(r, DOC, "\n```\n#### E-X-03 · t\n```\n\n#### E-X-02 · t\n")
    res, a = elements(r)
    chk("finding", code=res.code, answer=a, find="label_missing", names=[E2])
    chk("no_finding", answer=a, find=None, names=["E-X-03"])


@pytest.mark.parametrize("prefix", ["###", "#####", "######"])
def test_34f_element_id_at_another_heading_level_is_not_an_element(mk, prefix):
    """@claim C-DDS-34 — row 34f: a label-less `E-X-02 · t` heading at level 3, 5 or 6 (not level 4) after the element block is not read as an element: exit 0 and no finding names E-X-02; the same line at level 4 reads label_missing naming E-X-02."""
    r = build(mk, 3)
    twin = r.clone()
    append_text(r, DOC, "\n%s E-X-02 · t\n" % prefix)
    res, a = elements(r)
    chk("exit_is", code=res.code, want=0)
    chk("no_finding", answer=a, find=None, names=["E-X-02"])
    append_text(twin, DOC, "\n#### E-X-02 · t\n")
    res2, a2 = elements(twin)
    chk("finding", code=res2.code, answer=a2, find="label_missing", names=[E2])


@pytest.mark.parametrize("head", ["#### E-X-02", "#### E-X-02 t", "#### E-X-02 - t", "#### E-X-02 ·t",
                                  "#### E-X-2 · t", "####E-X-02 · t"],
                         ids=["no-separator-no-title", "no-dot", "####-E-X-02-dash-t", "no-space-after-dot",
                              "one-digit-number", "no-space-after-hashes"])
def test_34f_element_heading_in_another_form_is_not_an_element(mk, head):
    """@claim C-DDS-34 — row 34f: the heading rule is `^#### E-[A-Z0-9]+-[0-9]{2,} · `; a label-less heading missing its ` · ` separator, its space after the hashes or its two-digit number is not read as an element (exit 0, no finding names it), and the exact form reads label_missing naming E-X-02."""
    r = build(mk, 3)
    twin = r.clone()
    append_text(r, DOC, "\n%s\n" % head)
    res, a = elements(r)
    chk("exit_is", code=res.code, want=0)
    chk("no_finding", answer=a, find=None, names=["E-X-02"])
    chk("no_finding", answer=a, find=None, names=["E-X-2"])
    append_text(twin, DOC, "\n#### E-X-02 · t\n")
    res2, a2 = elements(twin)
    chk("finding", code=res2.code, answer=a2, find="label_missing", names=[E2])


@pytest.mark.parametrize("ender", ["# notes", "## notes", "### notes", "#### notes"],
                         ids=["level-1-notes", "level-2-notes", "level-3-notes", "level-4-notes"])
def test_34f_a_heading_of_level_1_to_4_ends_the_element_block(mk, ender):
    """@claim C-DDS-34 — row 34f: an element block ends at the next heading of level 1 to 4, so a `Confirms (draft):` line written after such a heading does not belong to E-X-01 and label_missing still names E-X-01 and the label; the same line after a level-5 heading stays in the block and reads clean."""
    r = build(mk, 3)
    twin = r.clone()
    set_label(r, E1, "Confirms (draft)", None)
    set_label(twin, E1, "Confirms (draft)", None)
    append_text(r, DOC, "\n%s\nConfirms (draft): ann, bob\n" % ender)
    res, a = elements(r)
    chk("finding", code=res.code, answer=a, find="label_missing", names=[E1, "Confirms (draft)"])
    append_text(twin, DOC, "\n##### notes\nConfirms (draft): ann, bob\n")
    res2, a2 = elements(twin)
    chk("exit_is", code=res2.code, want=0)
    chk("no_finding", answer=a2, find="label_missing", names=[E1])


def test_34_bo_signed_design_doc_reads_red(mk):
    """@claim C-DDS-34 — B_o: the plugin's signed design doc as the design doc names all 20 element ids."""
    r = build(mk, 2)
    r.w(DOC, SIGNED.read_bytes())
    ids = elem_ids(r.r(DOC))
    chk("eq", a=ids, b=["E-DDS-%02d" % n for n in range(1, 21)])
    res, a = elements(r)
    for eid in ids:
        chk("finding", code=res.code, answer=a, find="label_missing", names=[eid, "Cites"])


# ---------------------------------------------------------------- C-DDS-35
def test_35a_unknown_handle(mk):
    """@claim C-DDS-35 — row 35a: a handle that matches no person gives confirms_handle_unknown naming it."""
    r = build(mk, 3)
    set_label(r, E1, "Confirms (draft)", "ann, bob, zed")
    res, a = elements(r)
    chk("finding", code=res.code, answer=a, find="confirms_handle_unknown", names=["zed"])


def test_35b_omits_person(mk):
    """@claim C-DDS-35 — row 35b: a missed person gives confirms_omits_person; a valid not-asked line clears it."""
    r = build(mk, 3, park=True)
    set_label(r, E1, "Confirms (draft)", "ann")
    res, a = elements(r)
    chk("finding", code=res.code, answer=a, find="confirms_omits_person", names=[E1, "bob"])
    add_line_after(r, E1, "Confirms (draft)", "not asked: bob %s" % reason_ref(r, newest_rsn(r)))
    res2, a2 = elements(r)
    chk("exit_is", code=res2.code, want=0)
    chk("no_finding", answer=a2, find="confirms_omits_person", names=["bob"])


def test_35b_one_excuse_covers_one_person(mk):
    """@claim C-DDS-35 — row 35b: with two missed persons, a valid not-asked line clears the person it names and no one else."""
    r = build(mk, 3, park=True)
    ref = reason_ref(r, newest_rsn(r))
    r.must(r.co("concern", "add", "--handle", "own", "--value", "VAL-own-01", "--cite", "S-01#L7-8",
                "--text", "What if " + nwords(3)), "CO concern own", "CON-own-01")
    r.must(r.co("decision", "add", "--area", "X", "--title", "u", "--intent", "every " + nword(),
                "--concern", "CON-own-01"), "CO decision add", "D-X-02")
    r.must(r.co("decision", "confirm", "--id", "D-X-02", "--cite", "S-01#L9-10"), "CO decision confirm")
    set_label(r, E1, "Cites", "D-X-01, D-X-02")
    set_label(r, E1, "Confirms (draft)", "ann")
    res, a = elements(r)
    chk("finding", code=res.code, answer=a, find="confirms_omits_person", names=[E1, "bob"])
    chk("finding", code=res.code, answer=a, find="confirms_omits_person", names=[E1, "own"])
    add_line_after(r, E1, "Confirms (draft)", "not asked: bob " + ref)
    res2, a2 = elements(r)
    chk("finding", code=res2.code, answer=a2, find="confirms_omits_person", names=[E1, "own"])
    chk("no_finding", answer=a2, find="confirms_omits_person", names=["bob"])
    add_line_after(r, E1, "Confirms (draft)", "not asked: own " + ref)
    res3, a3 = elements(r)
    chk("exit_is", code=res3.code, want=0)
    chk("no_finding", answer=a3, find="confirms_omits_person", names=[E1])


def test_35c_confirms_missing(mk):
    """@claim C-DDS-35 — row 35c: no Confirms line gives confirms_missing; a valid none line clears it, and clears label_missing naming `Confirms (draft):` too."""
    r = build(mk, 3, park=True)
    set_label(r, E1, "Confirms (draft)", None)
    res, a = elements(r)
    chk("finding", code=res.code, answer=a, find="confirms_missing", names=[E1])
    add_line_after(r, E1, "What this one costs", "none: %s" % reason_ref(r, newest_rsn(r)))
    res2, a2 = elements(r)
    chk("no_finding", answer=a2, find="confirms_missing", names=[E1])
    chk("no_finding", answer=a2, find="label_missing", names=[E1, "Confirms (draft)"])
    chk("no_finding", answer=a2, find="label_missing", names=[E1])


@pytest.mark.parametrize("kind", ["free_text", "wrong_hash"])
def test_35c_bad_none_keeps_missing(mk, kind):
    """@claim C-DDS-35 — row 35c: a none line with free text or a reference of the wrong hash keeps confirms_missing and label_missing naming `Confirms (draft):`."""
    r = build(mk, 3, park=True)
    set_label(r, E1, "Confirms (draft)", None)
    line = ("none: busy" if kind == "free_text" else
            "none: %s .truth/design-cos/acme-reasons.md#RSN-01" % ("0" * 64))
    add_line_after(r, E1, "What this one costs", line)
    res, a = elements(r)
    chk("finding", code=res.code, answer=a, find="confirms_missing", names=[E1])
    chk("finding", code=res.code, answer=a, find="label_missing", names=[E1, "Confirms (draft)"])


def test_35d_owner_concern_needs_owner(mk):
    """@claim C-DDS-35 — row 35d: an owner concern in a cited decision makes the owner a required name, for that element only."""
    r = build(mk, 3, two=True)
    r.must(r.co("concern", "add", "--handle", "own", "--value", "VAL-own-01", "--cite", "S-01#L7-8",
                "--text", "What if " + nwords(3)), "CO concern own", "CON-own-01")
    r.must(r.co("decision", "add", "--area", "X", "--title", "u", "--intent", "every " + nword(),
                "--concern", "CON-own-01"), "CO decision add", "D-X-02")
    r.must(r.co("decision", "confirm", "--id", "D-X-02", "--cite", "S-01#L9-10"), "CO decision confirm")
    res0, a0 = elements(r)
    chk("no_finding", answer=a0, find="confirms_omits_person", names=["own"])
    set_label(r, E1, "Cites", "D-X-01, D-X-02")
    res, a = elements(r)
    chk("finding", code=res.code, answer=a, find="confirms_omits_person", names=[E1, "own"])
    chk("no_finding", answer=a, find="confirms_omits_person", names=[E2, "own"])
    set_label(r, E1, "Confirms (draft)", "ann, bob, own")
    res2, a2 = elements(r)
    chk("no_finding", answer=a2, find="confirms_omits_person", names=["own"])


def test_35d_the_owner_handle_is_a_handle_of_the_config(mk):
    """@claim C-DDS-35 — row 35d: the owner's handle is a handle of the config, so `Confirms (draft): ann, bob, own` on an element that reaches no owner concern draws no finding of any code that names own."""
    r = build(mk, 3, two=True)
    set_label(r, E1, "Confirms (draft)", "ann, bob, own")
    res, a = elements(r)
    chk("no_finding", answer=a, find=None, names=["own"])


@pytest.mark.parametrize("kind", ["free_text", "wrong_hash"])
def test_35e_bad_excuse_keeps_omission(mk, kind):
    """@claim C-DDS-35 — row 35e: a free-text excuse or a reference with the wrong hash keeps confirms_omits_person."""
    r = build(mk, 3, park=True)
    set_label(r, E1, "Confirms (draft)", "ann")
    line = ("not asked: bob busy" if kind == "free_text" else
            "not asked: bob %s .truth/design-cos/acme-reasons.md#RSN-01" % ("0" * 64))
    add_line_after(r, E1, "Confirms (draft)", line)
    res, a = elements(r)
    chk("finding", code=res.code, answer=a, find="confirms_omits_person", names=["bob"])


def test_35f_none_reference_to_a_missing_block(mk):
    """@claim C-DDS-35 — row 35f: a none line whose reference names RSN-99 (no such block) keeps confirms_missing naming E-X-01 and label_missing naming E-X-01 and `Confirms (draft):`."""
    r = build(mk, 3, park=True)
    set_label(r, E1, "Confirms (draft)", None)
    add_line_after(r, E1, "What this one costs", "none: %s .truth/design-cos/acme-reasons.md#RSN-99" % ("0" * 64))
    res, a = elements(r)
    chk("finding", code=res.code, answer=a, find="confirms_missing", names=[E1])
    chk("finding", code=res.code, answer=a, find="label_missing", names=[E1, "Confirms (draft)"])


@pytest.mark.parametrize("other", ["absent", "copy"])
@pytest.mark.parametrize("form", ["none", "not_asked"])
def test_35f_reference_with_a_real_hash_naming_another_file(mk, form, other):
    """@claim C-DDS-35 — row 35f: a none or not-asked line whose reference holds the real hash of RSN block but names another file (`.truth/design-cos/other-reasons.md#RSN-NN`, absent or a byte copy of the reasons file) is not a valid reason reference: confirms_missing and label_missing naming `Confirms (draft):` (none) or confirms_omits_person naming bob (not asked) still names E-X-01; the same line naming `.truth/design-cos/acme-reasons.md` reads clean."""
    r = build(mk, 3, park=True)
    ref = reason_ref(r, newest_rsn(r))
    wrong = ref.replace("acme-reasons.md", "other-reasons.md")
    assert wrong != ref
    if other == "copy":
        r.w(".truth/design-cos/other-reasons.md", r.r(REASONS))
    twin = r.clone()
    if form == "none":
        set_label(r, E1, "Confirms (draft)", None)
        set_label(twin, E1, "Confirms (draft)", None)
        add_line_after(r, E1, "What this one costs", "none: " + wrong)
        add_line_after(twin, E1, "What this one costs", "none: " + ref)
        find, names = "confirms_missing", [E1]
    else:
        set_label(r, E1, "Confirms (draft)", "ann")
        set_label(twin, E1, "Confirms (draft)", "ann")
        add_line_after(r, E1, "Confirms (draft)", "not asked: bob " + wrong)
        add_line_after(twin, E1, "Confirms (draft)", "not asked: bob " + ref)
        find, names = "confirms_omits_person", [E1, "bob"]
    res, a = elements(r)
    chk("finding", code=res.code, answer=a, find=find, names=names)
    res2, a2 = elements(twin)
    chk("no_finding", answer=a2, find=find, names=names)
    if form == "none":
        chk("finding", code=res.code, answer=a, find="label_missing", names=[E1, "Confirms (draft)"])
        chk("no_finding", answer=a2, find="label_missing", names=[E1, "Confirms (draft)"])


# ---------------------------------------------------------------- C-DDS-36
@pytest.mark.parametrize("step", ["ready", "release", "signoff", "handoff"])
def test_36a_no_elements_blocks_every_gate(mk, step):
    """@claim C-DDS-36 — row 36a: with no element, ready, signoff and handoff exit 1 naming no_elements; release exits 1 with a no_elements finding (the stale ready mark may be named too) and writes no new file under docs/design/review/; each writes no packet or manifest."""
    if step == "ready":
        r = build(mk, 2)
        r.w(DOC, "# acme design\n")
        r.full_dc()
        r.must(r.ro("start", "--drafter-model", "m1", "--cause", "S-04#L1-2"), "RO start")
        r.full_dc()
        before = r.snap()
        res, absent = r.ro("ready", "--round", 1), [READY]
    elif step == "release":
        r = build(mk, 4)
        r.w(DOC, "# acme design\n")
        r.full_dc()
        before = r.snap()
        res, absent = r.rv("release"), [packet(1), MANIFEST]
    else:
        r = build(mk, 5)
        r.w(DOC, "# acme design\n")
        r.full_dc()
        before = r.snap()
        res, absent = r.dc("--" + step), [MANIFEST, packet(2)]
    if step == "release":
        # The design doc changed, so the ready mark is stale. A stale mark is an exit-1 check, not a
        # step gate (spec lines 552 to 561), so release exits 1 and its findings name no_elements.
        # They may name the stale mark too; no order is fixed, so none is asserted.
        a = answer(res)
        chk("finding", code=res.code, answer=a, find="no_elements")
        chk("no_new_under", before=before, after=r.snap(), prefix="docs/design/review/")
    else:
        a = answer(res)
        chk("refusal", res=res.d(), before=before, after=r.snap())
        chk("names_ans", answer=a, x="no_elements")
    for rel in absent:
        chk("path_is", path=rel, found=r.exists(rel), want=False)


def y_flow(mk, signs):
    """Two elements; E-Y-01 stands on an adversarial concern, so no person confirms it."""
    r = build(mk, 2, park=True, top={"dim_trigger": 9}, signs=signs)
    r.must(r.co("concern", "add", "--adversarial", "--text", "What if " + nwords(3), "--cite", "S-01#L7-8"),
           "CO concern adversarial", "CON-ADV-01")
    r.must(r.co("concern", "confirm", "--id", "CON-ADV-01", "--cite", "S-01#L7-8"), "CO concern confirm")
    intent_y = "every " + nword()
    r.must(r.co("decision", "add", "--area", "Y", "--title", "u", "--intent", intent_y,
                "--concern", "CON-ADV-01"), "CO decision add", "D-Y-01")
    r.must(r.co("decision", "confirm", "--id", "D-Y-01", "--cite", "S-01#L9-10"), "CO decision confirm")
    r.must(r.dc("--only", "sources"), "DC sources")
    r.must(r.dc("--only", "register"), "DC register")
    g3(r)
    lines = elem_lines("E-Y-01", "y", ("D-Y-01",), intent_y, None)
    lines.append("none: %s" % reason_ref(r, newest_rsn(r)))
    append_text(r, DOC, "\n" + "\n".join(lines) + "\n")
    r.full_dc()
    g4(r, upto="grade")
    return r


def test_36b_no_required_signer(mk):
    """@claim C-DDS-36 — row 36b: an element nobody confirms and nobody signs for blocks ready with no_required_signer."""
    r = y_flow(mk, {})
    r.full_dc()
    res = r.ro("ready", "--round", 1)
    a = answer(res)
    not_ready(r, res, a)
    chk("names_ans", answer=a, x="no_required_signer")
    chk("names_ans", answer=a, x="E-Y-01")


@pytest.mark.parametrize("sign", [pytest.param(["E-Y-01"], id="sign0"), pytest.param("all", id="all")])
def test_36c_signer_twin_then_removal(mk, sign):
    """@claim C-DDS-36 — row 36c: a stakeholder who signs the element clears the block; removing the signing blocks release, signoff and handoff."""
    r = y_flow(mk, {"bob": sign})
    r.full_dc()
    run_ok(r, "RO", "ready", "--round", 1)
    r.full_dc()
    run_ok(r, "RV", "release")
    for eid, h, src in ((E1, "ann", "S-02#L5-6"), (E1, "bob", "S-03#L5-6"), ("E-Y-01", "bob", "S-03#L7-8")):
        run_ok(r, "RV", "record", "--packet", "P-acme-01", "--element", eid, "--handle", h,
               "--verdict", "yes", "--cite", src)
    run_ok(r, "DC", "--signoff")
    run_ok(r, "DC", "--handoff")
    r.cfg["signs"] = {}
    r.write_config()
    r.full_dc()
    for name, args in (("RV", ["release"]), ("DC", ["--signoff"]), ("DC", ["--handoff"])):
        res = r.run(name, *args)
        a = answer(res)
        chk("exit_is", code=res.code, want=1)
        chk("names_ans", answer=a, x="no_required_signer")
        chk("names_ans", answer=a, x="E-Y-01")


@pytest.mark.parametrize("sign", [pytest.param(["E-Y-01"], id="sign0"), pytest.param("all", id="all")])
def test_36c_release_alone_names_a_removed_signer(mk, sign):
    """@claim C-DDS-36 — row 36c, release leg alone: with bob's signing of E-Y-01 removed and a fresh full DC, release exits 1 naming no_required_signer and E-Y-01 and writes no file; the twin with the signing in place releases."""
    r = y_flow(mk, {"bob": sign})
    r.full_dc()
    run_ok(r, "RO", "ready", "--round", 1)
    r.full_dc()
    run_ok(r, "RV", "release")                    # twin: a signer exists, so release exits 0
    r.cfg["signs"] = {}
    r.write_config()
    r.full_dc()                                   # exit 0 or 1: unread
    before = r.snap()
    res = r.run("RV", "release")
    a = answer(res)
    chk("exit_is", code=res.code, want=1)
    chk("names_ans", answer=a, x="no_required_signer")
    chk("names_ans", answer=a, x="E-Y-01")
    chk("no_new_under", before=before, after=r.snap(), prefix="docs/design/review/")
    chk("no_new_under", before=before, after=r.snap(), prefix=".truth/design-review/")


def test_36d_signoff_lists_missing_signers(mk):
    """@claim C-DDS-36 — row 36d: signoff with an empty log exits 1 and lists the element with ann and with bob as missing."""
    r = build(mk, 5)
    res = r.dc("--signoff")
    a = answer(res)
    chk("exit_is", code=res.code, want=1)
    chk("missing", answer=a, eid=E1, handles=["ann", "bob"])


# ---------------------------------------------------------------- C-DDS-37
def test_37a_conflict_add_block(mk):
    """@claim C-DDS-37 — row 37a: conflict add writes an open block naming both entries, both people and both texts."""
    r = build(mk, 2)
    n1, n2 = nwords(3), nwords(3)
    run_ok(r, "CO", "conflict", "add", "--kind", "value", "--entries", "VAL-ann-01,VAL-bob-01",
           "--protects", "VAL-ann-01=%s;VAL-bob-01=%s" % (n1, n2), "--title", "t")
    blk = cfl_block(r)
    # a line that holds one entry's text with the other entry's id and not its own reads red
    chk("has_text", text=blk, first="### CFL-01 · t", tok=["VAL-ann-01", "VAL-bob-01"],
        holds=[n1, n2], word=["open"],
        implies=[[[n1, "VAL-bob-01"], "VAL-ann-01"], [[n2, "VAL-ann-01"], "VAL-bob-01"]])
    # the people count apart from the entry ids that hold their handles
    chk("has_text", text=blk.replace("VAL-ann-01", " ").replace("VAL-bob-01", " "), tok=["ann", "bob"])


def test_37b_move_needs_a_cite(mk):
    """@claim C-DDS-37 — row 37b: an owner act with no cite is refused and writes nothing; with a cite it passes."""
    r = build(mk, 2)
    open_cfl(r)
    refuse(r, "CO", "conflict", "act", "--id", "CFL-01", "--act", "send", "--reason-text", nwords(3))
    run_ok(r, "CO", "conflict", "act", "--id", "CFL-01", "--act", "send", "--reason-text", nwords(3),
           "--cite", "S-01#L7-8")


@pytest.mark.parametrize("act,status", [("send", "for-review"), ("value-wins", "owner-decided"),
                                        ("new-intent", "owner-decided"), ("park", "owner-decided")])
def test_37c_owner_act_sets_status(mk, act, status):
    """@claim C-DDS-37 — row 37c: send moves a conflict to for-review; value-wins, new-intent and park move it to owner-decided."""
    r = build(mk, 2)
    open_cfl(r)
    run_ok(r, "CO", "conflict", "act", "--id", "CFL-01", "--act", act, "--reason-text", nwords(3),
           "--cite", "S-01#L7-8")
    others = [s for s in ("for-review", "owner-decided", "stakeholders-agreed") if s != status]
    # the old word `open` may sit on a line only when that line holds the new status too
    chk("has_text", text=cfl_block(r), word=[status], absent_word=others, implies=[[["open"], status]])


def test_37d_agree_needs_for_review_and_one_transcript_each(mk):
    """@claim C-DDS-37 — row 37d: agree works only from for-review with one transcript per person."""
    r = build(mk, 2, s05=True)
    open_cfl(r)
    refuse(r, "CO", "conflict", "agree", "--id", "CFL-01", "--cite", "S-02#L5-6", "--cite", "S-03#L5-6")
    run_ok(r, "CO", "conflict", "act", "--id", "CFL-01", "--act", "send", "--reason-text", nwords(3),
           "--cite", "S-01#L7-8")
    refuse(r, "CO", "conflict", "agree", "--id", "CFL-01", "--cite", "S-02#L5-6")
    refuse(r, "CO", "conflict", "agree", "--id", "CFL-01", "--cite", "S-02#L5-6", "--cite", "S-05#L1-2")
    run_ok(r, "CO", "conflict", "agree", "--id", "CFL-01", "--cite", "S-02#L5-6", "--cite", "S-03#L5-6")
    chk("has_text", text=cfl_block(r), word=["stakeholders-agreed"], absent_word=["owner-decided"],
        implies=[[["open"], "stakeholders-agreed"], [["for-review"], "stakeholders-agreed"]])


@pytest.mark.parametrize("state", ["owner-decided", "stakeholders-agreed"])
def test_37d_agree_from_a_later_state_is_refused(mk, state):
    """@claim C-DDS-37 — row 37d: agree works from for-review only; a conflict that moved on refuses it, a for-review twin passes."""
    r = build(mk, 2)
    open_cfl(r)
    twin = r.clone()
    run_ok(twin, "CO", "conflict", "act", "--id", "CFL-01", "--act", "send", "--reason-text", nwords(3),
           "--cite", "S-01#L7-8")
    if state == "owner-decided":
        run_ok(r, "CO", "conflict", "act", "--id", "CFL-01", "--act", "value-wins", "--reason-text", nwords(3),
               "--cite", "S-01#L7-8")
    else:
        run_ok(r, "CO", "conflict", "act", "--id", "CFL-01", "--act", "send", "--reason-text", nwords(3),
               "--cite", "S-01#L7-8")
        run_ok(r, "CO", "conflict", "agree", "--id", "CFL-01", "--cite", "S-02#L5-6", "--cite", "S-03#L5-6")
    chk("has_text", text=cfl_block(r), word=[state])
    refuse(r, "CO", "conflict", "agree", "--id", "CFL-01", "--cite", "S-02#L5-6", "--cite", "S-03#L5-6")
    chk("has_text", text=cfl_block(r), word=[state])
    run_ok(twin, "CO", "conflict", "agree", "--id", "CFL-01", "--cite", "S-02#L5-6", "--cite", "S-03#L5-6")
    chk("has_text", text=cfl_block(twin), word=["stakeholders-agreed"])


def test_37e_source_kind_block(mk):
    """@claim C-DDS-37 — row 37e: a source conflict names both source ids and its kind."""
    r = build(mk, 2)
    run_ok(r, "CO", "conflict", "add", "--kind", "source", "--entries", "S-02,S-03",
           "--protects", "S-02=%s;S-03=%s" % (nwords(3), nwords(3)), "--title", "s")
    chk("has_text", text=cfl_block(r), first="### CFL-01 · s", tok=["S-02", "S-03"], word=["source"])


def hand_status(r, new):
    """Replace the first whole word `open` of the CFL-01 block."""
    done = []

    def fn(blk):
        out = []
        for ln in blk:
            if not done and has_word(ln, "open"):
                ln = re.sub(r"(?<![A-Za-z0-9-])open(?![A-Za-z0-9-])", new, ln, count=1)
                done.append(1)
            out.append(ln)
        return out
    r.w(CONFLICTS, edit_block(r.r(CONFLICTS), "CFL-01", 3, 3, fn))
    if not done:
        raise SetupFailed("no open status word in the CFL-01 block")


def real_route(r, status):
    """Reach `status` on a CFL-01 block through the owner's real commands (37f's twin)."""
    cite = ["--cite", "S-01#L7-8"]
    if status == "owner-decided":
        run_ok(r, "CO", "conflict", "act", "--id", "CFL-01", "--act", "value-wins", "--reason-text", nwords(3), *cite)
    else:
        run_ok(r, "CO", "conflict", "act", "--id", "CFL-01", "--act", "send", "--reason-text", nwords(3), *cite)
        if status == "stakeholders-agreed":
            run_ok(r, "CO", "conflict", "agree", "--id", "CFL-01", "--cite", "S-02#L5-6", "--cite", "S-03#L5-6")


@pytest.mark.parametrize("new", ["for-review", "owner-decided", "stakeholders-agreed"])
def test_37f_hand_set_status_reads_red(mk, new):
    """@claim C-DDS-37 — row 37f: a status set by hand gives status_no_act; the same status reached by its real command reads clean."""
    r = build(mk, 2)
    open_cfl(r)
    twin = r.clone()
    hand_status(r, new)
    res, a = dc(r, "--only", "register")
    chk("finding", code=res.code, answer=a, find="status_no_act", names=["CFL-01"])
    real_route(twin, new)
    res2, a2 = dc(twin, "--only", "register")
    chk("exit_is", code=res2.code, want=0)
    chk("no_finding", answer=a2, find="status_no_act", names=["CFL-01"])


def cfl_put(r, label, value, after=None):
    """Hand-edit one line of the CFL-01 block. value None removes the line; "" leaves `label:` bare; a label with
    no line is inserted after the `after` line (SetupFailed when neither exists)."""
    hit = []

    def fn(blk):
        out = []
        for ln in blk:
            if ln.startswith(label + ":") and not hit:
                hit.append(1)
                if value is not None:
                    out.append(("%s: %s" % (label, value)) if value != "" else label + ":")
            else:
                out.append(ln)
            if after and not hit and ln.startswith(after + ":") and value is not None:
                hit.append(1)
                out.append(("%s: %s" % (label, value)) if value != "" else label + ":")
        return out
    r.w(CONFLICTS, edit_block(r.r(CONFLICTS), "CFL-01", 3, 3, fn))
    if not hit:
        raise SetupFailed("no %s line (and no %s line to put it after) in the CFL-01 block" % (label, after))


def cfl_get(r, label):
    for ln in cfl_block(r).split("\n"):
        if ln.startswith(label + ":"):
            return ln[len(label) + 1:].strip()
    raise SetupFailed("no %s line in the CFL-01 block" % label)


def register_red(r, find="status_no_act"):
    res, a = dc(r, "--only", "register")
    chk("finding", code=res.code, answer=a, find=find, names=["CFL-01"])


def register_clean(r):
    res, a = dc(r, "--only", "register")
    chk("exit_is", code=res.code, want=0)
    chk("no_finding", answer=a, find=None, names=["CFL-01"])


WRONG_ACTS = [("for-review", "value-wins"), ("for-review", "park"), ("for-review", "bogus"),
              ("owner-decided", "send"), ("owner-decided", "bogus"),
              ("stakeholders-agreed", "value-wins"), ("stakeholders-agreed", "park")]


@pytest.mark.parametrize("status,act", WRONG_ACTS)
def test_37f_hand_set_wrong_act_with_a_valid_reason_reads_red(mk, status, act):
    """@claim C-DDS-37 — row 37f: a status whose act line holds an act that does not move to it (for-review needs send; owner-decided needs value-wins, new-intent or park; stakeholders-agreed needs send) gives status_no_act naming CFL-01, though the reason and the cite are the real ones; the unedited block reached by the real commands reads clean."""
    r = build(mk, 2)
    open_cfl(r)
    real_route(r, status)
    twin = r.clone()
    cfl_put(r, "act", act)
    register_red(r)
    register_clean(twin)


REASON_FAULTS = ["reason_free_text", "reason_zero_hash", "reason_other_file", "reason_removed",
                 "cite_removed", "cite_without_range", "cite_free_text"]


@pytest.mark.parametrize("status", ["for-review", "owner-decided", "stakeholders-agreed"])
@pytest.mark.parametrize("fault", REASON_FAULTS)
def test_37f_hand_set_right_act_with_a_bad_reason_or_cite_reads_red(mk, status, fault):
    """@claim C-DDS-37 — row 37f: a status whose act line is the right act but whose reason line holds free text, a reference of 64 zeros, a reference of the real hash naming another file, or nothing, or whose cite line holds nothing, `S-01` with no range, or free text, gives status_no_act naming CFL-01; the same block with the real reason and cite reads clean (the owner's act needs `with a reason and an owner session cite`)."""
    r = build(mk, 2)
    open_cfl(r)
    real_route(r, status)
    twin = r.clone()
    if fault == "reason_free_text":
        cfl_put(r, "reason", "busy")
    elif fault == "reason_zero_hash":
        cfl_put(r, "reason", "0" * 64 + " .truth/design-cos/acme-reasons.md#RSN-01")
    elif fault == "reason_other_file":
        cfl_put(r, "reason", cfl_get(r, "reason").replace("acme-reasons.md", "other-reasons.md"))
    elif fault == "reason_removed":
        cfl_put(r, "reason", None)
    elif fault == "cite_removed":
        cfl_put(r, "cite", None)
    elif fault == "cite_without_range":
        cfl_put(r, "cite", "S-01")
    else:
        cfl_put(r, "cite", "because")
    register_red(r)
    register_clean(twin)


@pytest.mark.parametrize("agreed", [None, "", "S-02#L5-6", "S-02#L5-6, S-02#L5-6", "agreed with it"],
                         ids=["no-line", "empty-line", "one-cite", "one-cite-twice", "free-text"])
def test_37f_hand_set_agreed_with_missing_or_short_cites_reads_red(mk, agreed):
    """@claim C-DDS-37 — row 37f: a CFL-01 block that holds the real send act, reason and cite and a hand-set `stakeholders-agreed` status, with no agreed line, an empty one, one cite, one cite twice (`S-02#L5-6, S-02#L5-6`: one transcript, so short of one per named person), or free text, gives status_no_act naming CFL-01 (`conflict agree` writes two transcript cites); the block reached by the real send then agree reads clean."""
    r = build(mk, 2)
    open_cfl(r)
    real_route(r, "for-review")
    twin = r.clone()
    cfl_put(r, "status", "stakeholders-agreed")
    if agreed is not None:
        cfl_put(r, "agreed", agreed, after="status")
    register_red(r)
    run_ok(twin, "CO", "conflict", "agree", "--id", "CFL-01", "--cite", "S-02#L5-6", "--cite", "S-03#L5-6")
    register_clean(twin)


@pytest.mark.parametrize("agreed", ["S-02#L5-6, S-02#L7-8", "S-03#L5-6, S-03#L7-8"],
                         ids=["s02-two-ranges", "s03-two-ranges"])
def test_37f_hand_set_agreed_from_one_transcript_reads_red(mk, agreed):
    """@claim C-DDS-37 — row 37f: a hand-set `stakeholders-agreed` block whose agreed line holds two ranges of one transcript (S-02 twice, or S-03 twice) gives status_no_act naming CFL-01: two named people need two transcripts, counted by source id here: two ranges of one source give one cite, a reading of the C-DDS-37 Violation line, "an agree short of one transcript per person" (the test checks that each hand-set block reads red); the real agree with S-02 and S-03 reads clean."""
    r = build(mk, 2)
    open_cfl(r)
    real_route(r, "for-review")
    twin = r.clone()
    cfl_put(r, "status", "stakeholders-agreed")
    cfl_put(r, "agreed", agreed, after="status")
    register_red(r)
    run_ok(twin, "CO", "conflict", "agree", "--id", "CFL-01", "--cite", "S-02#L5-6", "--cite", "S-03#L5-6")
    register_clean(twin)


@pytest.mark.parametrize("agreed", ["S-02#L5-6, S-04#L1-2", "S-04#L1-2, S-03#L5-6", "S-02#L5-6, S-01#L7-8"],
                         ids=["transcript-and-system", "system-and-transcript", "transcript-and-owner-session"])
def test_37f_hand_set_agreed_with_a_cite_that_is_no_transcript_reads_red(mk, agreed):
    """@claim C-DDS-37 — row 37f: a hand-set `stakeholders-agreed` block whose agreed line holds two sources, one a transcript and one a system source (S-04) or the owner's session (S-01), gives status_no_act naming CFL-01: the count of two names is met, but only transcripts count, one per named person (R-DDS-23); the real agree with S-02 and S-03 reads clean."""
    r = build(mk, 2)
    open_cfl(r)
    real_route(r, "for-review")
    twin = r.clone()
    cfl_put(r, "status", "stakeholders-agreed")
    cfl_put(r, "agreed", agreed, after="status")
    register_red(r)
    run_ok(twin, "CO", "conflict", "agree", "--id", "CFL-01", "--cite", "S-02#L5-6", "--cite", "S-03#L5-6")
    register_clean(twin)


@pytest.mark.parametrize("cite", ["S-03#L5-6", "S-02#L5-6", "S-04#L1-2", "S-09#L1-2"])
@pytest.mark.parametrize("status", ["for-review", "owner-decided"])
def test_37f_hand_set_act_cite_that_is_no_owner_session_reads_red(mk, status, cite):
    """@claim C-DDS-37 — row 37f: a status whose act and reason are the real ones but whose cite line names a stakeholder's transcript (S-03, S-02), a system source (S-04) or a source the index lacks (S-09) gives status_no_act naming CFL-01, because only the owner's act `with a reason and an owner session cite` moves a status; the owner's S-01 cite reads clean."""
    r = build(mk, 2)
    open_cfl(r)
    real_route(r, status)
    twin = r.clone()
    cfl_put(r, "cite", cite)
    register_red(r)
    register_clean(twin)


@pytest.mark.parametrize("status", ["for-review", "owner-decided"])
def test_37f_hand_set_act_cite_names_another_handles_session_reads_red(mk, status):
    """@claim C-DDS-37 — row 37f: a status whose act and reason are the real ones but whose cite line is `S-05#L1-2`, a session source of ann (`session:ann-01`; the owner's own session is S-01), gives status_no_act naming CFL-01, because only the owner's act `with a reason and an owner session cite` moves a status, and the claims table says "an owner value needs the owner's own session cite and refuses another handle's session"; the owner's S-01 cite reads clean."""
    r = build(mk, 2, s05=True)
    open_cfl(r)
    real_route(r, status)
    twin = r.clone()
    cfl_put(r, "cite", "S-05#L1-2")
    register_red(r)
    register_clean(twin)


@pytest.mark.parametrize("word", ["resolved", "Open", "open extra", "for review", "agreed", ""],
                         ids=["resolved", "Open", "open-extra", "for-review-spaced", "agreed", "empty-word"])
def test_37f_status_word_outside_the_four_reads_red(mk, word):
    """@claim C-DDS-37 — row 37f: a CFL-01 block whose status line holds a word outside open, for-review, owner-decided and stakeholders-agreed gives exit 1 with a finding naming CFL-01 (`Statuses are open, owner-decided, for-review, stakeholders-agreed`; a hand-set status must not read clean); the real for-review block reads clean."""
    r = build(mk, 2)
    open_cfl(r)
    real_route(r, "for-review")
    twin = r.clone()
    cfl_put(r, "status", word)
    register_red(r, find=None)
    register_clean(twin)


def test_37f_missing_status_line_reads_red(mk):
    """@claim C-DDS-37 — row 37f: a CFL-01 block whose status line was deleted gives exit 1 with a finding naming CFL-01 (a conflict with no status must not read clean); the real for-review block reads clean."""
    r = build(mk, 2)
    open_cfl(r)
    real_route(r, "for-review")
    twin = r.clone()
    cfl_put(r, "status", None)
    register_red(r, find=None)
    register_clean(twin)


@pytest.mark.parametrize("second", ["stakeholders-agreed", "owner-decided", "open"])
def test_37f_second_status_line_reads_red(mk, second):
    """@claim C-DDS-37 — row 37f: a CFL-01 block holding the real `status: for-review` and a second, hand-written status line gives exit 1 with a finding naming CFL-01 (the block then names two statuses, and a status set by hand must not read clean behind the first); the real for-review block reads clean."""
    r = build(mk, 2)
    open_cfl(r)
    real_route(r, "for-review")
    twin = r.clone()
    r.w(CONFLICTS, edit_block(r.r(CONFLICTS), "CFL-01", 3, 3,
                              lambda blk: blk + ["status: " + second]))
    register_red(r, find=None)
    register_clean(twin)


@pytest.mark.parametrize("pair", [("S-02#L5-6", "S-02#L7-8"), ("S-03#L5-6", "S-03#L7-8")])
def test_37d_agree_with_two_ranges_of_one_transcript_is_refused(mk, pair):
    """@claim C-DDS-37 — row 37d: agree on the for-review CFL-01 (ann and bob) with two ranges of one transcript (S-02 twice, or S-03 twice) gives the refusal triple and leaves status for-review (two named people need two transcripts; a source counts once however many ranges cite it: the C-DDS-37 Violation line, "an agree short of one transcript per person"); with one range of S-02 and one of S-03 it sets stakeholders-agreed."""
    r = build(mk, 2)
    open_cfl(r)
    run_ok(r, "CO", "conflict", "act", "--id", "CFL-01", "--act", "send", "--reason-text", nwords(3),
           "--cite", "S-01#L7-8")
    twin = r.clone()
    refuse(r, "CO", "conflict", "agree", "--id", "CFL-01", "--cite", pair[0], "--cite", pair[1])
    chk("has_text", text=cfl_block(r), word=["for-review"], absent_word=["stakeholders-agreed"])
    run_ok(twin, "CO", "conflict", "agree", "--id", "CFL-01", "--cite", "S-02#L5-6", "--cite", "S-03#L5-6")
    chk("has_text", text=cfl_block(twin), word=["stakeholders-agreed"])


@pytest.mark.parametrize("route", ["act", "agree"])
def test_37g_missing_cite_file_refuses_the_owner_act(mk, route):
    """@claim C-DDS-37 — row 37g: an act or agree whose cite names a deleted captured file gives the refusal triple and a source_not_here finding naming that source, and the same argv on a copy from before the deletion exits 0."""
    r = build(mk, 2)
    open_cfl(r)
    if route == "act":
        t = r.clone()
        os.remove(r.p(".truth/sources/S-01.md"))
        src = "S-01"
        argv = ["CO", "conflict", "act", "--id", "CFL-01", "--act", "send", "--reason-text", nwords(3),
                "--cite", "S-01#L7-8"]
    else:
        run_ok(r, "CO", "conflict", "act", "--id", "CFL-01", "--act", "send", "--reason-text", nwords(3),
               "--cite", "S-01#L7-8")
        t = r.clone()
        os.remove(r.p(".truth/sources/S-02.txt"))
        src = "S-02"
        argv = ["CO", "conflict", "agree", "--id", "CFL-01", "--cite", "S-02#L5-6", "--cite", "S-03#L5-6"]
    before = r.snap()
    res = r.run(*argv)
    a = answer(res)
    chk("refusal", res=res.d(), before=before, after=r.snap())
    chk("finding", code=res.code, answer=a, find="source_not_here", names=[src])
    res_t = t.run(*argv)
    chk("exit_is", code=res_t.code, want=0)


SECOND_ACTS = [("value-wins", "owner-decided"), ("new-intent", "owner-decided"), ("park", "owner-decided"),
               ("send", "for-review")]


@pytest.mark.parametrize("act,status", SECOND_ACTS)
def test_37h_second_owner_act_on_a_for_review_conflict(mk, act, status):
    """@claim C-DDS-37 — row 37h: after `--act send` moved CFL-01 to for-review, a second owner act (value-wins, new-intent, park or send, a reason and the owner's cite) never leaves a block that reads as hand-set: either the second act gives the refusal triple, or it exits 0 and then `DC --only register` exits 0 with no finding naming CFL-01 (status_no_act included), and on the block's `status:` lines the status that new act sets appears and the other three status words do not. A refusal and a status line holding the new act's status both conform; the text does not choose between them (R-DDS-23: only the owner's act with a reason and an owner session cite moves a status). A status that reads as hand-set after two real commands fails."""
    r = build(mk, 2)
    open_cfl(r)
    r.must(owner_act(r, "send"), "CO conflict act send", "CFL-01")
    register_clean(r)  # the first act alone reads clean (37f's real-command twin)
    before = r.snap()
    res = owner_act(r, act)
    if res.code == 1:
        chk("refusal", res=res.d(), before=before, after=r.snap())
        return
    chk("exit_is", code=res.code, want=0)
    res2, a2 = dc(r, "--only", "register")
    # a status reached by two real commands, each with a reason and the owner's cite, must not read as hand-set
    chk("no_finding", answer=a2, find="status_no_act", names=["CFL-01"])
    chk("exit_is", code=res2.code, want=0)
    register_clean(r)
    others = [s for s in ("open", "for-review", "owner-decided", "stakeholders-agreed") if s != status]
    # judge the status lines only: a build may keep act history elsewhere in the block, and the spec does not forbid it
    status_lines = "\n".join(x for x in cfl_block(r).splitlines() if x.startswith("status:"))
    chk("has_text", text=status_lines, word=[status], absent_word=others)


# ---------------------------------------------------------------- C-DDS-38
def test_38a_reader_pair_needs_an_entry(mk):
    """@claim C-DDS-38 — row 38a: a pair the reader listed needs a conflict entry; an open entry blocks ready until an owner act."""
    r = grade_repo(mk)
    r.must(reader_call(r), "RO call conflict-reader", "1:2")
    run_ok(r, "CO", "conflict", "reader-result", "--call", "1:2", "--pair", "VAL-ann-01,VAL-bob-01")
    res, a = dc(r)
    chk("finding", code=res.code, answer=a, find="conflict_missing", names=["VAL-ann-01", "VAL-bob-01"])
    res = r.ro("ready", "--round", 1)
    not_ready(r, res, answer(res))
    open_cfl(r)
    res, a = dc(r)
    chk("finding", code=res.code, answer=a, find="conflict_open", names=["CFL-01"])
    res = r.ro("ready", "--round", 1)
    not_ready(r, res, answer(res))
    run_ok(r, "CO", "conflict", "act", "--id", "CFL-01", "--act", "value-wins", "--reason-text", nwords(3),
           "--cite", "S-01#L7-8")
    r.full_dc()
    run_ok(r, "RO", "ready", "--round", 1)
    chk("path_is", path=READY, found=r.exists(READY), want=True)


def test_38b_reader_result_needs_a_real_call(mk):
    """@claim C-DDS-38 — row 38b: a reader result for a call that does not exist is refused; the real call passes."""
    r = grade_repo(mk)
    r.must(reader_call(r), "RO call conflict-reader", "1:2")
    refuse(r, "CO", "conflict", "reader-result", "--call", "9:9", "--pair", "VAL-ann-01,VAL-bob-01")
    run_ok(r, "CO", "conflict", "reader-result", "--call", "1:2", "--pair", "VAL-ann-01,VAL-bob-01")


def test_38c_open_conflict_blocks_ready(mk):
    """@claim C-DDS-38 — row 38c: an open conflict blocks ready and the Answer names it; after an owner act ready passes."""
    r = grade_repo(mk)
    open_cfl(r)
    r.full_dc()
    res = r.ro("ready", "--round", 1)
    a = answer(res)
    not_ready(r, res, a)
    chk("names_ans", answer=a, x="CFL-01")
    run_ok(r, "CO", "conflict", "act", "--id", "CFL-01", "--act", "value-wins", "--reason-text", nwords(3),
           "--cite", "S-01#L7-8")
    r.full_dc()
    run_ok(r, "RO", "ready", "--round", 1)


def test_38d_reader_call_needs_a_private_model(mk):
    """@claim C-DDS-38 — row 38d: a conflict-reader call given REGISTER on a non-private model is refused, and so is one on the round's drafter model; a private model that is not the drafter passes."""
    r = grade_repo(mk)
    refuse(r, "RO", "call", "--round", 1, "--role", "conflict-reader", "--model", "m2", "--input", "REGISTER")
    refuse(r, "RO", "call", "--round", 1, "--role", "conflict-reader", "--model", "m1", "--input", "REGISTER")
    run_ok(r, "RO", "call", "--round", 1, "--role", "conflict-reader", "--model", "m3", "--input", "REGISTER")


def test_38e_for_review_item_reaches_each_named_person(mk):
    """@claim C-DDS-38 — row 38e: a for-review conflict appears in the files of both people it names."""
    r = build(mk, 3)
    open_cfl(r)
    r.must(owner_act(r, "send"), "CO conflict act send")
    g4(r)
    g5(r)
    for h in ("ann", "bob"):
        f = sfile(1, h)
        chk("path_is", path=f, found=r.exists(f), want=True)
        chk("has_text", text=r.r(f), tok=["CFL-01"])


def test_38f_decided_against_person_needs_the_item(mk):
    """@claim C-DDS-38 — row 38f: release is refused while an owner-decided conflict names a person the element leaves out; the full line passes."""
    r = build(mk, 3, park=True, g3kw={"confirms": ("bob",), "not_asked": "ann"})
    open_cfl(r)
    r.must(owner_act(r, "value-wins"), "CO conflict act value-wins")
    g4(r)
    res = r.rv("release")
    a = answer(res)
    chk("exit_is", code=res.code, want=1)
    chk("names_ans", answer=a, x="CFL-01")
    chk("has_text", text=json.dumps(a, sort_keys=True), tok=["ann"])
    chk("path_is", path=packet(1), found=r.exists(packet(1)), want=False)
    t = build(mk, 3, park=True)
    open_cfl(t)
    t.must(owner_act(t, "value-wins"), "CO conflict act value-wins")
    g4(t)
    run_ok(t, "RV", "release")
    chk("has_text", text=t.r(sfile(1, "ann")), tok=["CFL-01"])


# ================================================================ lane rounds-a: C-DDS-39 to C-DDS-43
@oracle
def prefix(i):
    """The old text, with its trailing newlines stripped, starts the new text."""
    old, new = i.get("old"), i.get("new")
    if not isinstance(old, str) or not old.strip() or not isinstance(new, str):
        return "nothing to compare"
    return None if new.startswith(old.rstrip("\n")) else "the old text is not a prefix of the new text"


def rect(eid):
    return '<rect data-element="%s"/>' % eid


def ring(name):
    return '<rect data-ring="%s"/>' % name


def page_html(*rects, extra=""):
    """A page with one marker pair, the build-data element between them and a picture outside."""
    return ("<!doctype html>\n<html>\n<body>\n%s\n"
            '<script type="application/json" id="build-data">{}</script>\n%s\n'
            '<svg id="p1">%s</svg>\n%s</body>\n</html>\n') % (BEGIN, END, "".join(rects), extra)


def rsn_of(r, text):
    """The number of the reasons block that holds `text`."""
    assert r.exists(REASONS), "the reasons file does not exist"
    body = r.r(REASONS)
    for n in sorted(int(m) for m in re.findall(r"^### RSN-(\d+)", body, re.M)):
        blk = reg_block(body, "RSN-%02d" % n)
        if blk and text in "\n".join(blk):
            return n
    raise AssertionError("no RSN block in the reasons file holds the reason text")


def pool_of(r, *question_texts):
    """Nonce words (drawn by this run) found in the captured files, the register files, the answers files
    and the question texts."""
    texts = list(question_texts)
    base = r.p(".truth/sources")
    if base.exists():
        texts += [f.read_text(errors="replace") for f in sorted(base.iterdir()) if f.is_file()]
    for rel in (PEOPLE, REASONS, DECISIONS):
        if r.exists(rel):
            texts.append(r.r(rel))
    rounds = r.p(".truth/design-rounds")
    if rounds.exists():
        texts += [f.read_text(errors="replace") for f in sorted(rounds.glob("*-answers.md"))]
    return sorted({w for t in texts for w in nonce_pool(t)} & _USED)


def round_texts(r):
    return "\n".join(r.r(f) for f in listing(r, "docs/design/rounds")).casefold()


def ask(r, rnd, eid, text=None, kind="restate"):
    text = text or nwords(3)
    run_ok(r, "RO", "question", "add", "--round", rnd, "--element", eid, "--kind", kind, "--text", text)
    return text


def edit_from(r, qid, old, new):
    """Hand-edit the `from` of a question entry in round file 1: `old` becomes `new`."""
    done = []

    def walk(v):
        if isinstance(v, dict):
            if any(x == qid for x in v.values()) and "from" in v:
                f = v["from"]
                if isinstance(f, list) and old in f:
                    v["from"] = [new if x == old else x for x in f]
                    done.append(1)
                elif isinstance(f, str) and old in f:
                    v["from"] = f.replace(old, new)
                    done.append(1)
            for x in v.values():
                walk(x)
        elif isinstance(v, list):
            for x in v:
                walk(x)

    def fn(o):
        walk(o)
        return o
    hand_edit_json(r, rfile(1), fn)
    if not done:
        raise SetupFailed("no `from` holding %s in the entry of %s" % (old, qid))


def test_38h_open_conflict_reads_conflict_open_in_the_register(mk):
    """@claim C-DDS-38 — row 38h: DC --only register exits 1 with conflict_open naming CFL-01 for an `open` conflict entry (the register half of 38c, with no round script); after the owner's act and its reason the register reads clean."""
    r = build(mk, 2)
    open_cfl(r)
    register_red(r, find="conflict_open")
    run_ok(r, "CO", "conflict", "act", "--id", "CFL-01", "--act", "value-wins", "--reason-text", nwords(3),
           "--cite", "S-01#L7-8")
    register_clean(r)


# ---------------------------------------------------------------- C-DDS-39
def test_39a_round_file_and_page(mk):
    """@claim C-DDS-39 — row 39a: G4 leaves round file 01 with its schema and drafter, the round page, and an Answer that names the page."""
    r = build(mk, 4)
    chk("path_is", path=rfile(1), found=r.exists(rfile(1)), want=True)
    chk("json_has", obj=r.jr(rfile(1)), top={"schema": "truth-design-round/1", "drafter_model": "m1"})
    chk("path_is", path=rpage(1), found=r.exists(rpage(1)), want=True)
    chk("names_ans", answer=r.log["start1"], x=rpage(1))


def test_39b_next_round_is_new_and_old_stays(mk):
    """@claim C-DDS-39 — row 39b: a second start writes round file 02 and page 02 and leaves round file 01 byte-equal."""
    r = build(mk, 4)
    before = r.rb(rfile(1))
    r.full_dc()
    res, a = run_ok(r, "RO", "start", "--drafter-model", "m1", "--cause", "S-04#L1-2")
    chk("names_ans", answer=a, x=rpage(2))
    chk("path_is", path=rfile(2), found=r.exists(rfile(2)), want=True)
    chk("path_is", path=rpage(2), found=r.exists(rpage(2)), want=True)
    chk("json_has", obj=r.jr(rfile(2)), top={"schema": "truth-design-round/1", "drafter_model": "m1"})
    chk("eq", a=before, b=r.rb(rfile(1)))


def test_39c_drafter_off_the_list_is_refused(mk):
    """@claim C-DDS-39 — row 39c: with only m1 private, a start with drafter m2 gives the refusal triple and no round file; m1 starts."""
    r = build(mk, 3, private=("m1",))
    refuse(r, "RO", "start", "--drafter-model", "m2")
    chk("path_is", path=rfile(1), found=r.exists(rfile(1)), want=False)
    chk("eq", a=listing(r, "docs/design/rounds") + ["none"], b=["none"])
    run_ok(r, "RO", "start", "--drafter-model", "m1")
    chk("path_is", path=rfile(1), found=r.exists(rfile(1)), want=True)


def test_39d_no_text_in_any_round_file(mk):
    """@claim C-DDS-39 — row 39d: after round 1 and a second round with one question, no round file holds a nonce word of the captured files, the people, reasons and answers files, or the question texts."""
    r = build(mk, 4, park=True)
    r.full_dc()
    r.must(r.ro("start", "--drafter-model", "m1", "--cause", "S-04#L1-2"), "RO start round 2")
    q2 = ask(r, 2, E1)
    pool = pool_of(r, r.log["q"][E1]["text"], q2)
    assert len(pool) >= 200, "the pool of nonce words is too small (%d)" % len(pool)
    chk("path_is", path=rfile(1), found=r.exists(rfile(1)), want=True)
    chk("path_is", path=rfile(2), found=r.exists(rfile(2)), want=True)
    chk("has_text", text=round_texts(r), absent=pool)


# ---------------------------------------------------------------- C-DDS-40
def test_40a_change_without_cause_reads_red(mk):
    """@claim C-DDS-40 — row 40a: an edited Why line, an edited decision Intent line and a moved picture, each in a round started with no cause, give change_no_cause naming the changed id; a caused twin of the decision and of the picture reads clean."""
    base = build(mk, 4)
    r = base.clone()
    tweak(r, E1, "Why this one")
    r.full_dc()
    run_ok(r, "RO", "start", "--drafter-model", "m1")
    chk("path_is", path=rfile(2), found=r.exists(rfile(2)), want=True)
    res, a = dc(r, "--only", "rounds")
    chk("finding", code=res.code, answer=a, find="change_no_cause", names=[E1])
    r = base.clone()
    tweak_decision(r, "D-X-01")
    r.full_dc()
    run_ok(r, "RO", "start", "--drafter-model", "m1")
    res, a = dc(r, "--only", "rounds")
    chk("finding", code=res.code, answer=a, find="change_no_cause", names=["D-X-01"])
    twin = base.clone()
    tweak_decision(twin, "D-X-01")
    twin.full_dc()
    run_ok(twin, "RO", "start", "--drafter-model", "m1", "--cause", "S-02#L1-3")
    res, a = dc(twin, "--only", "rounds")
    chk("no_finding", answer=a, find="change_no_cause", names=["D-X-01"])
    r = base.clone()
    r.w(PAGE, page_html(rect(E1), rect(E2)))
    r.must(next_round(r), "RO start round 2")
    pic_twin = r.clone()
    r.w(PAGE, page_html(rect(E2), rect(E1)))
    r.full_dc()
    run_ok(r, "RO", "start", "--drafter-model", "m1")
    res, a = dc(r, "--only", "rounds")
    chk("finding", code=res.code, answer=a, find="change_no_cause", names=["p1"])
    pic_twin.w(PAGE, page_html(rect(E2), rect(E1)))
    pic_twin.full_dc()
    run_ok(pic_twin, "RO", "start", "--drafter-model", "m1", "--cause", "S-02#L1-3")
    res, a = dc(pic_twin, "--only", "rounds")
    chk("no_finding", answer=a, find="change_no_cause", names=["p1"])


def test_40b_change_with_cause_reads_clean(mk):
    """@claim C-DDS-40 — row 40b: the same edit, a cause and a question in round 2: the rounds group exits 0 with no change_no_cause."""
    r = build(mk, 4)
    tweak(r, E1, "Why this one")
    r.full_dc()
    run_ok(r, "RO", "start", "--drafter-model", "m1", "--cause", "S-02#L1-3")
    ask(r, 2, E1)
    res, a = dc(r, "--only", "rounds")
    chk("exit_is", code=res.code, want=0)
    chk("no_finding", answer=a, find="change_no_cause", names=[E1])


def test_40c_part_two_gives_each_element_a_state(mk):
    """@claim C-DDS-40 — row 40c: part (2) of the page lists an added element and a same one, then a changed one and a removed one."""
    r = build(mk, 4)
    add_elem(r, E2)
    r.must(next_round(r), "RO start round 2")
    page = r.r(rpage(2))
    chk("part_line", page=page, part=2, ids=[E2], state="added", others=["changed", "removed", "same"])
    chk("part_line", page=page, part=2, ids=[E1], state="same", others=["added", "changed", "removed"])
    tweak(r, E1, "Why this one")
    del_elem(r, E2)
    r.must(next_round(r), "RO start round 3")
    page = r.r(rpage(3))
    chk("part_line", page=page, part=2, ids=[E1], state="changed", others=["added", "removed", "same"])
    chk("part_line", page=page, part=2, ids=[E2], state="removed", others=["added", "changed", "same"])


def test_40d_open_conflict_listed_until_it_closes(mk):
    """@claim C-DDS-40 — row 40d: part (4) names an open conflict and both its entries in rounds 2 and 3; after an owner act no line of page 04 names it."""
    r = build(mk, 4)
    open_cfl(r)
    for n in (2, 3):
        r.must(next_round(r), "RO start round %d" % n)
        chk("part_line", page=r.r(rpage(n)), part=4, ids=["CFL-01", "VAL-ann-01", "VAL-bob-01"])
    r.must(owner_act(r, "value-wins"), "CO conflict act value-wins")
    r.must(next_round(r), "RO start round 4")
    chk("has_text", text=r.r(rpage(4)), absent_tok=["CFL-01"])


def test_40e_open_items_by_id(mk):
    """@claim C-DDS-40 — row 40e: part (4) names an unplaced concern, an Open decision, an element with no source cite and a source nobody cites, and not a cited source."""
    r = build(mk, 4)
    r.must(r.co("concern", "add", "--handle", "ann", "--value", "VAL-ann-01", "--cite", "S-02#L7-8",
                "--text", "What if " + nwords(3)), "CO concern ann 2", "CON-ann-02")
    r.must(r.co("decision", "add", "--area", "X", "--title", "t", "--intent", "every " + nword(),
                "--concern", "CON-ann-01"), "CO decision add", "D-X-02")
    add_elem(r, E2, cite=None)
    r.must(next_round(r), "RO start round 2")
    chk("part_names", page=r.r(rpage(2)), part=4, ids=["CON-ann-02", "D-X-02", E2, "S-02"], absent=["S-04"])


def test_40f_picture_tags_added_and_moved(mk):
    """@claim C-DDS-40 — row 40f: part (3) lists two swapped data-element tags as moved and a new one as added; two data-ring tags added before round 5 and swapped before round 6 are listed as moved (the picture changed, so each start takes the default cause)."""
    r = build(mk, 4)
    r.w(PAGE, page_html(rect(E1), rect(E2)))
    r.must(next_round(r), "RO start round 2")
    r.w(PAGE, page_html(rect(E2), rect(E1)))
    r.must(next_round(r), "RO start round 3")
    page = r.r(rpage(3))
    chk("part_line", page=page, part=3, ids=[E1], state="moved", others=["added", "removed"])
    chk("part_line", page=page, part=3, ids=[E2], state="moved", others=["added", "removed"])
    r.w(PAGE, page_html(rect(E2), rect(E1), rect("E-X-03")))
    r.must(next_round(r), "RO start round 4")
    chk("part_line", page=r.r(rpage(4)), part=3, ids=["E-X-03"], state="added", others=["moved", "removed"])
    r.w(PAGE, page_html(rect(E2), rect(E1), rect("E-X-03"), ring("R1"), ring("R2")))
    r.must(next_round(r), "RO start round 5")
    r.w(PAGE, page_html(rect(E2), rect(E1), rect("E-X-03"), ring("R2"), ring("R1")))
    r.must(next_round(r), "RO start round 6")
    page = r.r(rpage(6))
    chk("part_line", page=page, part=3, ids=["R1"], state="moved", others=["added", "removed"])
    chk("part_line", page=page, part=3, ids=["R2"], state="moved", others=["added", "removed"])


def test_40g_cause_must_be_a_known_source(mk):
    """@claim C-DDS-40 — row 40g: a cause naming source S-99 gives the refusal triple; a known source starts round 2."""
    r = build(mk, 4)
    r.full_dc()
    t = r.clone()
    refuse(r, "RO", "start", "--drafter-model", "m1", "--cause", "S-99#L1-2")
    chk("path_is", path=rfile(2), found=r.exists(rfile(2)), want=False)
    run_ok(t, "RO", "start", "--drafter-model", "m1", "--cause", "S-04#L1-2")
    chk("path_is", path=rfile(2), found=t.exists(rfile(2)), want=True)


def test_40g_block_cause_names_the_answer(mk):
    """@claim C-DDS-40 — row 40g: after an E-X-01 edit, a cause of E-X-01=A-r01-01 starts round 2 and the change entry for E-X-01 holds A-r01-01."""
    r = build(mk, 4)
    tweak(r, E1, "Why this one")
    r.full_dc()
    run_ok(r, "RO", "start", "--drafter-model", "m1", "--cause", "E-X-01=A-r01-01")
    chk("path_is", path=rfile(2), found=r.exists(rfile(2)), want=True)
    chk("item_has", obj=r.jr(rfile(2)), item=E1, text=["A-r01-01"])


def test_40h_cause_file_deleted_refuses_the_round_start(mk):
    """@claim C-DDS-40 — row 40h: a round start whose cause reads a deleted captured file gives the refusal triple and a source_not_here finding naming S-04; the twin that keeps the file starts round 2."""
    r = build(mk, 4)
    r.full_dc()
    t = r.clone()
    os.remove(r.p(".truth/sources/S-04.txt"))
    before = r.snap()
    res = r.ro("start", "--drafter-model", "m1", "--cause", "S-04#L1-2")
    a = answer(res)
    chk("refusal", res=res.d(), before=before, after=r.snap())
    chk("finding", code=res.code, answer=a, find="source_not_here", names=["S-04"])
    run_ok(t, "RO", "start", "--drafter-model", "m1", "--cause", "S-04#L1-2")
    chk("path_is", path=rfile(2), found=t.exists(rfile(2)), want=True)


# ---------------------------------------------------------------- C-DDS-41
def test_41a_answer_block_hash_and_no_text(mk):
    """@claim C-DDS-41 — row 41a: the answers file holds the block, the Answer holds the id and no word, the round file holds the id and the block hash and no word."""
    r = build(mk, 4)
    a = r.log["a"][E1]
    chk("path_is", path=ranswers(1), found=r.exists(ranswers(1)), want=True)
    blk = reg_block(r.r(ranswers(1)), "A-r01-01")
    assert blk, "the answers file holds no block A-r01-01"
    chk("has_text", text="\n".join(blk), holds=[a["text"]])
    chk("names_ans", answer=a["answer"], x="A-r01-01")
    chk("json_has", obj=a["answer"], no_words=words(a["text"]))
    chk("json_has", obj=r.jr(rfile(1)), text=["A-r01-01", block_hash(dropped(blk))],
        no_words=words(a["text"]))
    res, pa = dc(r, "--only", "privacy")
    chk("exit_is", code=res.code, want=0)


def test_41b_second_answer_leaves_the_first_alone(mk):
    """@claim C-DDS-41 — row 41b: a second answer to the same question prints A-r01-02 and the first answer block stays as it was."""
    r = build(mk, 4, g4kw={"upto": "answer"})
    old = r.r(ranswers(1))
    first = reg_block(old, "A-r01-01")
    assert first, "the answers file holds no block A-r01-01"
    t2 = nwords(8)
    res, a = run_ok(r, "RO", "answer", "--round", 1, "--question", r.log["q"][E1]["id"], "--kind", "answer",
                    "--text", t2)
    chk("names_ans", answer=a, x="A-r01-02")
    new = r.r(ranswers(1))
    chk("prefix", old=old, new=new)
    chk("eq", a=dropped(first), b=dropped(reg_block(new, "A-r01-01") or []))
    chk("has_text", text="\n".join(reg_block(new, "A-r01-02") or []), holds=[t2])


def test_41c_redirect_names_its_element(mk):
    """@claim C-DDS-41 — row 41c: a redirect with no element gives the usage triple and writes nothing; with an element it exits 0 and the round entry holds the element."""
    r = build(mk, 4, g4kw={"upto": "question"})
    q = r.log["q"][E1]["id"]
    usage_call(r, "RO", "answer", "--round", 1, "--question", q, "--kind", "redirect", "--text", nwords(8))
    res, a = run_ok(r, "RO", "answer", "--round", 1, "--question", q, "--kind", "redirect", "--element", E1,
                    "--text", nwords(8))
    chk("names_ans", answer=a, x="A-r01-01")
    chk("item_has", obj=r.jr(rfile(1)), item="A-r01-01", text=[E1])


def test_41d_answers_file_is_ignored(mk):
    """@claim C-DDS-41 — row 41d: git check-ignore says the answers file is ignored and the round file is not."""
    r = build(mk, 4)
    chk("exit_is", code=r.git("check-ignore", "-q", ranswers(1)).returncode, want=0)
    chk("exit_is", code=r.git("check-ignore", "-q", rfile(1)).returncode, want=1)


# ---------------------------------------------------------------- C-DDS-42
def test_42a_predict_stays_public(mk):
    """@claim C-DDS-42 — row 42a: a predict question that reads a private source gives the refusal triple; a public source or a fixture phrase passes."""
    r = build(mk, 4, g4kw={"upto": "start"})
    base = ("RO", "question", "add", "--round", 1, "--element", E1, "--kind", "predict")
    refuse(r, *base, "--input-source", "S-03", "--text", nwords(3))
    run_ok(r, *base, "--input-source", "S-04", "--text", nwords(3))
    phrase = nwords(3)
    run_ok(r, *base, "--fixture", phrase, "--text", nwords(3))
    chk("has_text", text=r.r(rpage(1)), holds=[phrase])


def test_42b_hand_edited_private_predict_reads_red(mk):
    """@claim C-DDS-42 — row 42b: a stored predict entry edited to name a private source fails the rounds group with predict_private."""
    r = build(mk, 4, g4kw={"upto": "start"})
    run_ok(r, "RO", "question", "add", "--round", 1, "--element", E1, "--kind", "predict",
           "--input-source", "S-04", "--text", nwords(3))
    res, a = dc(r, "--only", "rounds")
    chk("no_finding", answer=a, find="predict_private", names=[])
    edit_from(r, "Q-r01-01", "S-04", "S-03")
    res, a = dc(r, "--only", "rounds")
    chk("finding", code=res.code, answer=a, find="predict_private", names=[])


def test_42c_edited_element_needs_a_question(mk):
    """@claim C-DDS-42 — row 42c: an edited element and a round with no question gives coverage_gap naming it and not the unedited control E-X-02; a question closes it."""
    r = build(mk, 4, two=True)
    tweak(r, E1, "Why this one")
    r.must(next_round(r), "RO start round 2")
    res, a = dc(r, "--only", "rounds")
    chk("finding", code=res.code, answer=a, find="coverage_gap", names=[E1])
    chk("no_finding", answer=a, find="coverage_gap", names=[E2])
    ask(r, 2, E1)
    res, a = dc(r, "--only", "rounds")
    chk("no_finding", answer=a, find="coverage_gap", names=[E1])


def test_42d_each_picture_needs_a_question(mk):
    """@claim C-DDS-42 — row 42d: a second picture with no question gives coverage_gap naming svg-2; a picture question closes it."""
    r = build(mk, 3)
    r.w(PAGE, page_html(extra='<svg><circle r="1"/></svg>\n'))
    g4(r, upto="start")
    ask(r, 1, E1)
    run_ok(r, "RO", "question", "add", "--round", 1, "--picture", "p1", "--kind", "restate", "--text", nwords(3))
    res, a = dc(r, "--only", "rounds")
    chk("finding", code=res.code, answer=a, find="coverage_gap", names=["svg-2"])
    run_ok(r, "RO", "question", "add", "--round", 1, "--picture", "svg-2", "--kind", "restate", "--text", nwords(3))
    res, a = dc(r, "--only", "rounds")
    chk("no_finding", answer=a, find="coverage_gap", names=["svg-2"])


def test_42e_each_open_conflict_needs_a_question(mk):
    """@claim C-DDS-42 — row 42e: an open conflict with no question gives coverage_gap naming it; a conflict question closes it."""
    r = build(mk, 4)
    open_cfl(r)
    r.must(next_round(r), "RO start round 2")
    res, a = dc(r, "--only", "rounds")
    chk("finding", code=res.code, answer=a, find="coverage_gap", names=["CFL-01"])
    run_ok(r, "RO", "question", "add", "--round", 2, "--conflict", "CFL-01", "--kind", "restate",
           "--text", nwords(3))
    res, a = dc(r, "--only", "rounds")
    chk("no_finding", answer=a, find="coverage_gap", names=["CFL-01"])


def test_42f_question_entry_holds_a_hash_not_the_text(mk):
    """@claim C-DDS-42 — row 42f: the round entry of Q-r01-01 holds its id, kind, from list and the sha256 of its text, and no word of it."""
    r = build(mk, 4)
    q = r.log["q"][E1]
    o = r.jr(rfile(1))
    chk("item_has", obj=o, item="Q-r01-01", text=["restate", E1], eq_str=[sha(q["text"])])
    chk("json_has", obj=o, no_words=words(q["text"]))


def test_42g_question_needs_a_round_that_exists(mk):
    """@claim C-DDS-42 — row 42g: a question for round 9 gives the usage triple and writes nothing; the same call for round 1 passes."""
    r = build(mk, 4, g4kw={"upto": "start"})
    usage_call(r, "RO", "question", "add", "--round", 9, "--element", E1, "--kind", "restate", "--text", nwords(3))
    chk("path_is", path=rfile(9), found=r.exists(rfile(9)), want=False)
    run_ok(r, "RO", "question", "add", "--round", 1, "--element", E1, "--kind", "restate", "--text", nwords(3))


# ---------------------------------------------------------------- C-DDS-43
def grade_args(r, support="L1-2", grade="match", call="1:1", eid=E1):
    q, a = r.log["q"][eid]["id"], r.log["a"][eid]["id"]
    out = ["RO", "grade", "--round", 1, "--question", q, "--answer", a, "--grade", grade, "--call", call]
    return out + (["--support", support] if support else [])


def test_43a_grader_cannot_be_the_drafter(mk):
    """@claim C-DDS-43 — row 43a: a grader call on the drafter's model gives the refusal triple; another model records call 1:1."""
    r = build(mk, 4, g4kw={"upto": "answer"})
    a = r.log["a"][E1]["id"]
    refuse(r, "RO", "call", "--round", 1, "--role", "grader", "--model", "m1", "--input", a, "--input", E1)
    res, ans = run_ok(r, "RO", "call", "--round", 1, "--role", "grader", "--model", "m3", "--input", a,
                      "--input", E1)
    chk("names_ans", answer=ans, x="1:1")


def test_43b_match_needs_support_lines(mk):
    """@claim C-DDS-43 — row 43b: a match grade with no --support gives the refusal triple; with support it records match."""
    r = build(mk, 4, g4kw={"upto": "call"})
    refuse(r, *grade_args(r, support=None))
    run_ok(r, *grade_args(r))
    chk("item_has", obj=r.jr(rfile(1)), item=r.log["a"][E1]["id"], text=["match"])


def test_43c_twelve_word_copy_and_eleven_word_overlap(mk):
    """@claim C-DDS-43 — row 43c: a 12-word copy records copied and no grade and leaves a coverage gap; an 11-word overlap grades match and closes it."""
    r = build(mk, 3)
    why = nwords(20)
    set_label(r, E1, "Why this one", why)
    r.must(r.dc("--only", "elements"), "DC elements")
    ws = why.split()
    g4(r, upto="start")
    r.must(r.ro("question", "add", "--round", 1, "--element", E1, "--kind", "restate", "--text", nwords(3)),
           "RO question", "Q-r01-01")
    r.must(r.ro("answer", "--round", 1, "--question", "Q-r01-01", "--kind", "answer",
                "--text", " ".join(ws[3:15] + [nword() for _ in range(6)])), "RO answer", "A-r01-01")
    r.must(r.ro("call", "--round", 1, "--role", "grader", "--model", "m3", "--input", "A-r01-01",
                "--input", E1), "RO call", "1:1")
    run_ok(r, "RO", "grade", "--round", 1, "--question", "Q-r01-01", "--answer", "A-r01-01", "--grade", "match",
           "--call", "1:1", "--support", "L1-2")
    chk("item_has", obj=r.jr(rfile(1)), item="A-r01-01", text=["copied"], absent_eq=["match", "partial", "miss"])
    res, a = dc(r, "--only", "rounds")
    chk("finding", code=res.code, answer=a, find="coverage_gap", names=[E1])
    r.full_dc()
    res = r.ro("ready", "--round", 1)
    ra = answer(res)
    chk("exit_is", code=res.code, want=1)
    chk("names_ans", answer=ra, x=E1)
    chk("path_is", path=READY, found=r.exists(READY), want=False)
    r.must(r.ro("question", "add", "--round", 1, "--element", E1, "--kind", "restate", "--text", nwords(3)),
           "RO question 2", "Q-r01-02")
    r.must(r.ro("answer", "--round", 1, "--question", "Q-r01-02", "--kind", "answer",
                "--text", " ".join([nword()] + ws[4:15] + [nword() for _ in range(6)])), "RO answer 2", "A-r01-02")
    r.must(r.ro("call", "--round", 1, "--role", "grader", "--model", "m3", "--input", "A-r01-02",
                "--input", E1), "RO call 2", "1:2")
    run_ok(r, "RO", "grade", "--round", 1, "--question", "Q-r01-02", "--answer", "A-r01-02", "--grade", "match",
           "--call", "1:2", "--support", "L1-2")
    chk("item_has", obj=r.jr(rfile(1)), item="A-r01-02", text=["match"], absent_eq=["copied"])
    res, a = dc(r, "--only", "rounds")
    chk("exit_is", code=res.code, want=0)
    chk("no_finding", answer=a, find="coverage_gap", names=[E1])
    r.must(r.dc(), "full DC before ready")
    run_ok(r, "RO", "ready", "--round", 1)


def test_43d_match_does_not_survive_an_edit(mk):
    """@claim C-DDS-43 — row 43d: after an edit to the Intent line a match no longer counts: ready is refused, and a new round with no question has a coverage gap."""
    r = build(mk, 4, g4kw={"upto": "grade"})
    tweak(r, E1, "Intent")
    r.full_dc()
    res = r.ro("ready", "--round", 1)
    a = answer(res)
    chk("exit_is", code=res.code, want=1)
    chk("names_ans", answer=a, x=E1)
    chk("path_is", path=READY, found=r.exists(READY), want=False)
    r.must(next_round(r), "RO start round 2")
    res, a = dc(r, "--only", "rounds")
    chk("finding", code=res.code, answer=a, find="coverage_gap", names=[E1])


def test_43e_override_keeps_the_reason_out_of_the_round_file(mk):
    """@claim C-DDS-43 — row 43e: a miss grade blocks ready naming the element and writes no mark; an override grade names the override and a reason reference in the round file and none of the reason words, and ready then passes."""
    r = build(mk, 4, g4kw={"upto": "call"})
    run_ok(r, *grade_args(r, support=None, grade="miss"))
    r.full_dc()
    res = r.ro("ready", "--round", 1)
    a = answer(res)
    not_ready(r, res, a)
    chk("names_ans", answer=a, x=E1)
    reason = nwords(3)
    run_ok(r, *grade_args(r), "--override", "--reason-text", reason, "--cite", "S-01#L7-8")
    chk("has_text", text=r.r(REASONS) if r.exists(REASONS) else "", holds=[reason])
    chk("json_has", obj=r.jr(rfile(1)), text=["override", reason_ref(r, rsn_of(r, reason))],
        no_words=words(reason))
    r.full_dc()
    run_ok(r, "RO", "ready", "--round", 1)
    chk("path_is", path=READY, found=r.exists(READY), want=True)


def test_43f_owner_graded_call(mk):
    """@claim C-DDS-43 — row 43f: with only m1 private, a grader call on m3 or m1 is refused; an owner-graded call is call 1:1 and the privacy group notes it."""
    r = build(mk, 4, private=("m1",), g4kw={"upto": "answer"})
    a = r.log["a"][E1]["id"]
    refuse(r, "RO", "call", "--round", 1, "--role", "grader", "--model", "m3", "--input", a, "--input", E1)
    refuse(r, "RO", "call", "--round", 1, "--role", "grader", "--model", "m1", "--input", a, "--input", E1)
    res, ans = run_ok(r, "RO", "call", "--round", 1, "--role", "grader", "--owner-graded", "--input", a,
                      "--input", E1)
    chk("names_ans", answer=ans, x="1:1")
    run_ok(r, *grade_args(r))
    res, pa = dc(r, "--only", "privacy")
    chk("note", code=res.code, answer=pa, find="owner_graded", names=["1:1"])
    chk("json_has", obj=r.jr(rfile(1)), text=["owner_graded"])
    r.full_dc()
    run_ok(r, "RO", "ready", "--round", 1)


def test_43g_grade_needs_a_recorded_call(mk):
    """@claim C-DDS-43 — row 43g: a grade that names call 1:99 gives the refusal triple; the recorded call 1:1 passes."""
    r = build(mk, 4, g4kw={"upto": "call"})
    refuse(r, *grade_args(r, call="1:99"))
    run_ok(r, *grade_args(r))


# ================================================================ oracle self-tests and fixture integrity
# The known-bad fixtures hold, per row, the inputs each oracle must pass (good)
# and must fail (bad: the claim's Violation line made concrete). These tests
# pass today: they prove the checks can say no, not that the skill works.
def load_fixture(claim):
    f = FIXDIR / FIXTURES[claim]
    assert f.is_file(), "known-bad fixture %s is missing" % FIXTURES[claim]
    return json.loads(f.read_text())


def test_modules_cover_every_row():
    """@claim C-DDS-34 — every row of C-DDS-34 to C-DDS-43 has a test that names its claim and row."""
    mod = sys.modules[__name__]
    docs = [(n, (f.__doc__ or "")) for n, f in vars(mod).items() if n.startswith("test_") and callable(f)]
    for claim, rows in sorted(ROWS.items()):
        for row in rows:
            assert any(("@claim %s " % claim) in d and ("row %s:" % row) in d for _, d in docs), \
                "no test for %s row %s" % (claim, row)


def selftest(claim):
    fx = load_fixture(claim)
    assert fx.get("claim") == claim and fx.get("doc") == CLAIMS_DOC and fx.get("why"), "fixture header"
    assert fx.get("lane") == ("elements" if int(claim[-2:]) <= 38 else "rounds-a")
    assert sorted(fx.get("cases", {})) == sorted(ROWS[claim]), "cases differ from the rows of %s" % claim
    seen = set()
    for row, case in sorted(fx["cases"].items()):
        assert case.get("setup") and case.get("expect"), "%s: setup and expect missing" % row
        assert case.get("checks"), "%s: no checks" % row
        for k, c in enumerate(case["checks"]):
            name = c.get("oracle")
            assert name in ORACLES, "%s check %d: no oracle %r" % (row, k, name)
            seen.add(name)
            assert ORACLES[name](c["good"]) is None, "%s %s: the good input reads red: %s" % (
                row, name, ORACLES[name](c["good"]))
            for k2, g in enumerate(c.get("goods", [])):
                assert ORACLES[name](g) is None, "%s %s: extra good input %d reads red: %s" % (
                    row, name, k2, ORACLES[name](g))
            assert c.get("bad"), "%s %s: no bad input" % (row, name)
            for b in c["bad"]:
                assert b.get("why"), "%s %s: a bad input with no why" % (row, name)
                assert ORACLES[name](b["input"]) is not None, "%s %s: the bad input reads green: %s" % (
                    row, name, b["why"])
    for name in sorted(seen):
        assert ORACLES[name]({}) is not None, "oracle %s passes on empty input" % name
    assert fx.get("mutants"), "no planted faults"
    for m in fx["mutants"]:
        assert m.get("id") and m.get("fault") and set(m.get("rows", [])) <= set(ROWS[claim]) and m["rows"]
    return fx


def test_selftest_chk_can_say_no():
    """The check layer: chk passes a good oracle input and raises on a bad one, so a no-op chk cannot turn every row green (R18)."""
    chk("exit_is", code=0, want=0)
    with pytest.raises(AssertionError):
        chk("exit_is", code=1, want=0)


def test_selftest_34():
    """@claim C-DDS-34 — the oracles of rows 34a to 34f fail every bad input of the fixture and pass the good one; B_o names the signed design doc."""
    fx = selftest("C-DDS-34")
    bo = fx.get("b_o") or {}
    assert bo.get("source") == "docs/design/design-docs-skill-design.md" and bo.get("placed_as") == DOC
    assert bo.get("expect_exit") == 1
    heads = elem_ids(SIGNED.read_text())
    assert heads == ["E-DDS-%02d" % n for n in range(1, 21)] == bo.get("element_ids")


def test_selftest_35():
    """@claim C-DDS-35 — the oracles of rows 35a to 35f fail every bad input of the fixture and pass the good one."""
    selftest("C-DDS-35")


def test_selftest_36():
    """@claim C-DDS-36 — the oracles of rows 36a to 36d fail every bad input of the fixture and pass the good one."""
    selftest("C-DDS-36")


def test_selftest_37():
    """@claim C-DDS-37 — the oracles of rows 37a to 37g fail every bad input of the fixture and pass the good one."""
    selftest("C-DDS-37")


def test_selftest_38():
    """@claim C-DDS-38 — the oracles of rows 38a to 38f and 38h fail every bad input of the fixture and pass the good one."""
    selftest("C-DDS-38")


def test_selftest_39():
    """@claim C-DDS-39 — the oracles of rows 39a to 39d fail every bad input of the fixture and pass the good one."""
    selftest("C-DDS-39")


def test_selftest_40():
    """@claim C-DDS-40 — the oracles of rows 40a to 40h fail every bad input of the fixture and pass the good one."""
    selftest("C-DDS-40")


def test_selftest_41():
    """@claim C-DDS-41 — the oracles of rows 41a to 41d fail every bad input of the fixture and pass the good one."""
    selftest("C-DDS-41")


def test_selftest_42():
    """@claim C-DDS-42 — the oracles of rows 42a to 42g fail every bad input of the fixture and pass the good one."""
    selftest("C-DDS-42")


def test_selftest_43():
    """@claim C-DDS-43 — the oracles of rows 43a to 43g fail every bad input of the fixture and pass the good one."""
    selftest("C-DDS-43")
