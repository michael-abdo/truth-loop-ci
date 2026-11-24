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
"""
import ast
import hashlib
import json
import os
import random
import re
import shutil
import string
import subprocess
import sys
from pathlib import Path

import pytest

HERE = Path(__file__).resolve().parent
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
        tail = [os.path.basename(a) if os.path.isabs(a) else a for a in self.argv[2:]]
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
    def script(self, key):
        p = HERE / SCRIPTS[key]
        assert p.is_file(), "script missing: %s (the design-docs skill does not exist yet)" % SCRIPTS[key]
        return p

    def _run1(self, key, args, slug, wrap, record=True):
        argv = [sys.executable, "-I"] + ([str(wrap)] if wrap else []) + [str(self.script(key)), "--repo", str(self.R)]
        if key != "SP":
            argv += ["--slug", slug]
        argv += [str(a) for a in args]
        try:
            p = subprocess.run(argv, cwd=str(self.W), env=_child_env(self.W), capture_output=True, timeout=120)
        except subprocess.TimeoutExpired:
            raise AssertionError("timeout after 120 s: %s" % " ".join(argv[2:]))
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
        plain = self._run1(key, args, slug, None, record=False)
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


def g1(lab):
    """G1: pin S-01 (session), S-02 and S-03 (transcripts), S-04 (system, public); `DC --only sources`."""
    lab.t["own"] = lab.nonce.lines()
    ok_run(pin(lab, "S-01", "session", "session:own-01", "m1", lab.t["own"], ext="md"))
    ok_run(pin(lab, "S-02", "transcript", "notes:ann.txt", "m1", lab.t["ann"]))
    ok_run(pin(lab, "S-03", "transcript", "notes:bob.txt", "m1", lab.t["bob"]))
    ok_run(pin(lab, "S-04", "system", "pub:a.txt", "m2", lab.t["pub"], tool="reader-a"))
    ok_run(lab.run("DC", "--only", "sources"))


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


def picture_flow(lab):
    """Variant D: question, answer, grader call on m3 and `match` grade for picture `pe`."""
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


def g5(lab):
    """G5: release. Writes packet P-acme-01, stakeholder files for ann and bob, the note."""
    ok_run(lab.run("RV", "release"))


def g6(lab):
    """G6: both stakeholders record yes on E-X-01; sign-off."""
    ok_run(lab.run("RV", "record", "--packet", "P-acme-01", "--element", "E-X-01", "--handle", "ann",
                   "--verdict", "yes", "--cite", "S-02#L5-6"))
    ok_run(lab.run("RV", "record", "--packet", "P-acme-01", "--element", "E-X-01", "--handle", "bob",
                   "--verdict", "yes", "--cite", "S-03#L5-6"))
    ok_run(lab.run("DC", "--signoff"))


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
    readings = {sha(line), sha(line + "\n"), json.loads(line)["sha256"]}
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
    naming round 1's call 1:2, and no finding. Twin: before that call the repo holds no owner_graded note."""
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
