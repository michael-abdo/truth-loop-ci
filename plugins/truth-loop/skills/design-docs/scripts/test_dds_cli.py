"""Lane `cli` of the design-docs skill: C-DDS-01, C-DDS-02, C-DDS-03, C-DDS-04 and C-DDS-61.

Claims: docs/specs/design-docs-skill-claims.md, sections 0.1 to 0.6 and the five claims below. Spec:
docs/specs/design-docs-skill-spec.md (the phase table, the shared rules, R-DDS-01, R-DDS-02, R-DDS-03 and the command
forms of R-DDS-06 to R-DDS-44). Fixtures: fixtures/known-bad/<claim id>.cli.json, one per claim.

  C-DDS-01  the skill folder: seven step headings in order, each step's scripts and closing check, the rerun, the
            owner-session and the workflow sentence, the five scripts, a root that holds only SKILL.md and scripts/,
            and the plugin's agnostic check (it passes on the plugin and fails on a copy with a deny word added).
  C-DDS-02  the shared command line of the five scripts: strict flags, the usage triple, nothing written before parsing.
  C-DDS-03  the one-line Answer, exit codes 0, 1 and 2 only, no Traceback.
  C-DDS-04  the step gates: a gated command runs only when the step before it reads closed on the bytes on disk, in
            the order usage and config fault, step gate, every exit-1 check.
  C-DDS-61  ten closed lists (kind, role, status, conflict kind, conflict act, answer kind, grade, verdict, decide act,
            question kind).

Rows: one test function per row of the claims (01a..01i, 02a..02j, 03a..03f, 04a..04r, 61a..61k). The function name
carries the claim and the row, and its docstring carries an `@claim` tag. Five more tests hold the planted faults of
the fixtures (the oracle self-tests: they run the judges of this file on known-bad outcomes, they stand in for no
row), and one test checks that every row has its function.

What a case asserts:
- Every call is `python3 -I <script> --repo R [--slug acme] ...` run as its own subprocess from a folder outside R,
  against a repo this file builds in a temp folder outside any git repo (git init, nonce text for every source). The
  scripts are those of skills/design-docs/scripts/; a script that does not exist makes every row that needs it fail.
- Usage triple: exit 2, 0 bytes on stdout, exactly one non-blank stderr line without Traceback or "can't open file",
  and a snapshot (sha256 of every file under R outside .git, plus the set of folders) equal before and after.
- Refusal triple: exit 1, one JSON line with ok false and exit 1, and an equal snapshot.
- Twin: the same call with the one bad part made valid. A usage twin exits other than 2 and prints one JSON line; a
  refusal twin exits 0. No exit-2 row passes without its twin.
- Closed lists (row 61): the off-list word gets the usage triple and the row's twin word exits other than 2. For the
  six lists whose call has one documented shape for every word (61b, 61c, 61e, 61g, 61h, 61i), each other listed word
  runs as a twin too, from a freshly restored state. The call of 61a, 61d, 61f and 61j changes shape with the word,
  so those four rows keep the one twin word the claim names.
- Step gates: the open step is named on the stderr line (intake, people, revision rounds, ready, stakeholder review);
  a line that names all six steps names none. The gate reads the result file (.truth/design-checks/acme.json) and
  the bytes on disk: a changed byte, a forged fingerprint and a forged ok each close the gate again.
- The Answer of every call of the G0 to G7 flow is one JSON line with ok equal to (exit == 0) and exit equal to the
  process exit. Every call a row makes is judged by the shared exit contract (exit 0, 1 or 2 only; no Traceback), and
  rows 03d to 03f judge the contract sweep (the G0 to G7 flow plus the usage faults of every script) as a whole.

Phase table, held here as constants (spec, "The phase table"; never read from SKILL.md):
  1 intake: source_pin.py next-id, add; design_check.py --only sources.   closed: index line and sources group ok.
  2 people: design_cos.py open, value, concern, dim, decision, park, conflict; design_check.py --only register.
  3 revision rounds: design_round.py start, answer, call, grade, stop-check, page; design_check.py --only rounds.
  4 ready: design_round.py ready.   closed: the ready mark.
  5 stakeholder review: design_review.py release.   closed: a packet.
  6 sign-off: design_review.py record, decide, reopen-scan; design_check.py --signoff.
  7 handoff: design_check.py --handoff-dashboard, --handoff, --handoff --check.

Evidence floor (claims 0.4): an exit code never stands alone; this file computes every hash and every count itself;
nonce text (words of 10 random lowercase letters, drawn once per run) defeats a constant answer and a fixture echo;
"writes nothing" is a snapshot compare; one run per row, never retried to green; expectations come from the spec
text and from bytes this file computes, never from the code under test.

Method note: a state of the repo (G0 to G7 and a few side branches) is built once per run by the real scripts and
kept as a template folder; each test restores a fresh copy of the template into R before it calls anything, so no
test sees a byte another test wrote. A state that cannot be built (a script is missing, a call exits differently)
fails every row that needs it, with the call that broke.

Colour today (the skill does not exist): every row of the five claims is red. 01f, 01h and 01i fail for the missing SKILL.md;
01g passes its first half (the plugin is clean) and fails its second half (no SKILL.md to append to). 03d, 03e and 03f
fail on the G0 to G7 flow, which cannot be built (the state fault names the call that broke). 04n to 04r fail on the
states they build from G2, G3 and G4pre. The rest fail because the scripts do not exist: "can't open file" on stderr
is a fault of every usage row, and every twin fails. The six self-tests are green today by design: they prove that
each judge reads known-bad outcomes red.
"""
import atexit
import hashlib
import json
import os
import random
import re
import shutil
import string
import subprocess
import sys
import tempfile
import warnings
from pathlib import Path

import dds_pycmirror

HERE = Path(__file__).resolve().parent
SPAWN = dds_pycmirror.spawn_dir()   # compiled mirror of the five scripts (same bytes as HERE, no recompile per start)
SKILL = HERE.parent
PLUGIN = HERE.parents[2]
FIXDIR = PLUGIN / "fixtures" / "known-bad"
AGNOSTIC = PLUGIN / "skills" / "pipeline" / "scripts" / "agnostic_check.py"
DENY_LIST = Path(os.environ.get("TRUTH_AGNOSTIC_DENY") or os.path.expanduser("~/.config/truth-loop/agnostic-deny.txt"))

SCRIPT = {"SP": "source_pin.py", "CO": "design_cos.py", "DC": "design_check.py", "RO": "design_round.py",
          "RV": "design_review.py"}
TIMEOUT = 120
SLUG = "acme"
OTHER = "beta"
CLAIM_IDS = ("C-DDS-01", "C-DDS-02", "C-DDS-03", "C-DDS-04", "C-DDS-61")
ROWS = {
    "01": list("abcdefghi"), "02": list("abcdefghij"), "03": list("abcdef"), "04": list("abcdefghijklmnopqr"),
    "61": list("abcdefghijk"),
}
DOC = "docs/specs/design-docs-skill-claims.md"

# ---- the phase table (spec "The phase table"), held as constants --------------------------------------------------
STEPS = ["intake", "people", "revision rounds", "ready", "stakeholder review", "sign-off", "handoff"]
STEP_SCRIPTS = {
    "intake": {"source_pin.py", "design_check.py"},
    "people": {"design_cos.py", "design_check.py"},
    "revision rounds": {"design_round.py", "design_check.py"},
    "ready": {"design_round.py"},
    "stakeholder review": {"design_review.py"},
    "sign-off": {"design_review.py", "design_check.py"},
    "handoff": {"design_check.py"},
}
# (script, sub-command words) pairs each step's section must hold
STEP_COMMANDS = {
    "intake": [("source_pin.py", "next-id"), ("source_pin.py", "add")],
    "people": [("design_cos.py", w) for w in ("open", "value", "concern", "dim", "decision", "park", "conflict")],
    "revision rounds": [("design_round.py", w) for w in ("start", "answer", "call", "grade", "stop-check", "page")],
    "ready": [("design_round.py", "ready")],
    "stakeholder review": [("design_review.py", "release")],
    "sign-off": [("design_review.py", w) for w in ("record", "decide", "reopen-scan")],
    "handoff": [],
}
# (script, flag pattern) pairs: the check flags of each step
STEP_FLAGS = {
    "intake": [("design_check.py", r"--only\s+sources")],
    "people": [("design_check.py", r"--only\s+register")],
    "revision rounds": [("design_check.py", r"--only\s+rounds")],
    "ready": [],
    "stakeholder review": [],
    "sign-off": [("design_check.py", r"--signoff")],
    "handoff": [("design_check.py", r"--handoff-dashboard"), ("design_check.py", r"--handoff(?![\w-])(?!\s+--check)"),
                ("design_check.py", r"--handoff\s+--check")],
}
# the closing check of each step, a phrase that must sit in the step's section
STEP_CLOSE = {
    "intake": r"design_check\.py[^.\n]*--only\s+sources",
    "people": r"design_check\.py[^.\n]*--only\s+register",
    "revision rounds": r"design_check\.py[^.\n]*--only\s+rounds",
    "ready": r"ready\s+mark|-ready\.json",
    "stakeholder review": r"\bpacket\b|-pNN\.json",
    "sign-off": r"design_check\.py[^.\n]*--signoff",
    "handoff": r"--handoff\s+--check",
}
STEP_RX = {
    "intake": r"\bintake\b",
    "people": r"\bpeople\b",
    "revision rounds": r"revision[\s-]+rounds?",
    "ready": r"\bready\b",
    "stakeholder review": r"stakeholder[\s-]+review",
    "sign-off": r"sign[\s-]?off",
}
SCRIPT_RX = re.compile(r"\b(source_pin|design_cos|design_check|design_round|design_review)\.py\b")


# ---- nonce text: fresh per run -----------------------------------------------------------------------------------
_RNG = random.SystemRandom()
_NONCES = {}


def nword():
    return "".join(_RNG.choice(string.ascii_lowercase) for _ in range(10))


def nphrase(n=4):
    return " ".join(nword() for _ in range(n))


def nfile():
    return "\n".join(nphrase(12) for _ in range(10)) + "\n"


def N(label, n=4):
    """A nonce phrase that stays the same inside one run for one label."""
    if label not in _NONCES:
        _NONCES[label] = nphrase(n)
    return _NONCES[label]


INTENT = "every " + nphrase(3)
INTENT2 = "every " + nphrase(3)
SECONDS = {"decision": nphrase(3), "why": nphrase(3), "other": nphrase(3), "this": nphrase(3)}


class StateError(AssertionError):
    """A state of the repo could not be built."""


# ---- one call ---------------------------------------------------------------------------------------------------
_CALLED = set()
_WORLD = None
_WORLD_ERR = None


def clip(s, n=220):
    s = s if isinstance(s, str) else repr(s)
    return s if len(s) <= n else s[:n] + "..."


def scrub(s):
    if _WORLD is not None and isinstance(s, str):
        return s.replace(str(_WORLD.root), "<W>")
    return s


class Obs:
    def __init__(self, argv, code, out, err, key=None):
        self.argv, self.code, self.out, self.err, self.key = list(argv), code, out, err, key

    @property
    def ans(self):
        return parse_answer(self.out)

    def brief(self):
        a = " ".join(self.argv)
        name = SCRIPT.get(self.key, "?")
        return scrub(f"{name} {a} -> exit {self.code}; stdout={clip(self.out)!r}; stderr={clip(self.err)!r}")


def parse_answer(out):
    if not isinstance(out, str):
        return None
    body = out[:-1] if out.endswith("\n") else out
    if not body.strip() or "\n" in body:
        return None
    try:
        v = json.loads(body)
    except ValueError:
        return None
    return v if isinstance(v, dict) else None


def run_raw(key, argv):
    w = world()
    cmd = [sys.executable, "-I", "-S", str(SPAWN / SCRIPT[key]), *argv]
    env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
    _CALLED.add(key)
    try:
        cp = subprocess.run(cmd, cwd=str(w.cwd), capture_output=True, text=True, errors="replace",
                            timeout=TIMEOUT, env=env)
        o = Obs(argv, cp.returncode, cp.stdout, cp.stderr, key)
    except subprocess.TimeoutExpired as e:
        o = Obs(argv, "timeout", (e.stdout or "") if isinstance(e.stdout, str) else "", "timed out", key)
    return o


def pre(key, repo=None):
    r = str(repo if repo is not None else world().r)
    return ["--repo", r] + ([] if key == "SP" else ["--slug", SLUG])


def run_script(key, tail):
    return run_raw(key, pre(key) + list(tail))


# ---- snapshots ---------------------------------------------------------------------------------------------------
def snapshot(root):
    root = str(root)
    if not os.path.isdir(root):
        return {"absent": True}
    files, dirs = {}, set()
    for dp, dn, fn in os.walk(root):
        rel = os.path.relpath(dp, root)
        rel = "" if rel == "." else rel
        if rel == "":
            dn[:] = [d for d in dn if d != ".git"]
        keep = []
        for d in dn:
            p = os.path.join(dp, d)
            r = os.path.join(rel, d) if rel else d
            if os.path.islink(p):
                files[r] = "link:" + os.readlink(p)
            else:
                dirs.add(r)
                keep.append(d)
        dn[:] = keep
        for n in fn:
            p = os.path.join(dp, n)
            r = os.path.join(rel, n) if rel else n
            if os.path.islink(p):
                files[r] = "link:" + os.readlink(p)
                continue
            try:
                with open(p, "rb") as fh:
                    files[r] = hashlib.sha256(fh.read()).hexdigest()
            except OSError as e:
                files[r] = "unreadable:" + str(e)
    return {"files": files, "dirs": sorted(dirs)}


def snap_diff(a, b):
    if a == b:
        return ""
    fa, fb = a.get("files", {}), b.get("files", {})
    added = sorted(set(fb) - set(fa))
    gone = sorted(set(fa) - set(fb))
    chg = sorted(k for k in fa if k in fb and fa[k] != fb[k])
    da, db = set(a.get("dirs", [])), set(b.get("dirs", []))
    bits = []
    if added:
        bits.append("added " + ",".join(added[:4]))
    if gone:
        bits.append("removed " + ",".join(gone[:4]))
    if chg:
        bits.append("changed " + ",".join(chg[:4]))
    if db - da:
        bits.append("new folders " + ",".join(sorted(db - da)[:4]))
    if da - db:
        bits.append("gone folders " + ",".join(sorted(da - db)[:4]))
    return "; ".join(bits) or "snapshots differ"


# ---- judges: pure functions over an outcome, so the self-tests can feed them known-bad data ----------------------
def err_lines(err):
    e = err[:-1] if err.endswith("\n") else err
    return e.split("\n") if e != "" else []


def contract_faults(o):
    f = []
    if o.code not in (0, 1, 2):
        f.append(f"exit {o.code}, outside 0, 1 and 2")
    for name, txt in (("stdout", o.out), ("stderr", o.err)):
        if "Traceback" in txt:
            f.append(f"{name} holds Traceback")
    if "can't open file" in o.err:
        f.append("stderr says the script file cannot be opened")
    if o.code in (0, 1):
        a = o.ans
        if a is None:
            f.append("stdout is not one JSON object on one line")
        else:
            okv, ex = a.get("ok"), a.get("exit")
            if not isinstance(okv, bool):
                f.append("the Answer has no boolean ok")
            if not isinstance(ex, int) or isinstance(ex, bool):
                f.append("the Answer has no integer exit")
            elif ex != o.code:
                f.append(f"the Answer says exit {ex}, the process exit {o.code}")
            if isinstance(okv, bool) and okv != (o.code == 0):
                f.append(f"ok {okv} with exit {o.code}")
    elif o.code == 2 and o.out != "":
        f.append("exit 2 with a non-empty stdout")
    return f


def usage_faults(o, diff, step=None, needs=(), forbids=()):
    f = []
    if o.code != 2:
        f.append(f"exit {o.code}, wanted 2")
    if o.out != "":
        f.append("stdout not empty")
    lines = err_lines(o.err)
    if len(lines) != 1:
        f.append(f"stderr holds {len(lines)} lines, wanted exactly 1")
    elif not lines[0].strip():
        f.append("the stderr line is blank")
    for bad in ("Traceback", "can't open file"):
        if bad in o.err or bad in o.out:
            f.append(f"output holds {bad!r}")
    if diff:
        f.append("the snapshot changed: " + diff)
    line = lines[0] if len(lines) == 1 else o.err
    if step is not None:
        if not re.search(STEP_RX[step], line, re.I):
            f.append(f"the stderr line does not name the step {step!r}")
        if all(re.search(rx, line, re.I) for rx in STEP_RX.values()):
            f.append("the stderr line names all six steps, so it names none")
    for rx in needs:
        if not re.search(rx, line, re.I):
            f.append(f"the stderr line lacks {rx!r}")
    for rx in forbids:
        if re.search(rx, line, re.I):
            f.append(f"the stderr line holds {rx!r}")
    return f


def refusal_faults(o, diff):
    f = contract_faults(o)
    if o.code != 1:
        f.append(f"exit {o.code}, wanted 1")
    a = o.ans
    if a is not None:
        if a.get("ok") is not False:
            f.append("ok is not false")
        if a.get("exit") != 1:
            f.append("the Answer exit is not 1")
    if diff:
        f.append("the snapshot changed: " + diff)
    return f


def twin_usage_faults(o):
    f = contract_faults(o)
    if o.code == 2:
        f.append("the twin exits 2 as well")
    return f


def twin_refusal_faults(o):
    f = contract_faults(o)
    if o.code != 0:
        f.append(f"the twin exits {o.code}, wanted 0")
    return f


def answer_strings(v):
    if isinstance(v, str):
        yield v
    elif isinstance(v, dict):
        for x in v.values():
            yield from answer_strings(x)
    elif isinstance(v, (list, tuple)):
        for x in v:
            yield from answer_strings(x)


def answer_names(ans, x):
    return ans is not None and any(x in s for s in answer_strings(ans))


def has_finding(ans, code, names=(), key="findings"):
    if not isinstance(ans, dict):
        return False
    for e in ans.get(key) or []:
        if not isinstance(e, dict) or e.get("code") != code:
            continue
        blob = " ".join(str(e.get(k, "")) for k in ("file", "id", "detail"))
        if all(n in blob for n in names):
            return True
    return False


class Faults:
    def __init__(self, row):
        self.row, self.items, self.n = row, [], 0

    def add(self, label, problems, obs=None):
        for p in problems:
            self.n += 1
            if len(self.items) < 12:
                tail = f"\n        call: {obs.brief()}" if obs is not None else ""
                self.items.append(f"{label}: {p}{tail}")

    def need(self, label, cond, why, obs=None):
        if not cond:
            self.add(label, [why], obs)

    def check(self):
        if self.n:
            more = f"\n  ... {self.n - len(self.items)} more" if self.n > len(self.items) else ""
            raise AssertionError(f"{self.row}: {self.n} fault(s)\n  " + "\n  ".join(self.items) + more)


# ---- the temp world: a folder outside any git repo, one repo R, templates of built states -------------------------
def _has_git(p):
    p = Path(os.path.realpath(p))
    return any((a / ".git").exists() for a in [p, *p.parents])


def _pick_base():
    for c in (tempfile.gettempdir(), "/tmp", "/var/tmp"):
        try:
            if os.path.isdir(c) and os.access(c, os.W_OK) and not _has_git(c):
                return os.path.realpath(c)
        except OSError:
            continue
    return None


def clean_env():
    return {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}


class World:
    def __init__(self):
        base = _pick_base()
        if base is None:
            raise StateError("no writable temp folder outside a git repo to build the scratch repos in")
        self.root = Path(os.path.realpath(tempfile.mkdtemp(prefix="dds-cli-", dir=base)))
        self.r = self.root / "r"          # the repo every call names with --repo
        self.cwd = self.root / "cwd"      # the folder every call runs from (outside R, stays empty)
        self.tpl = self.root / "tpl"      # one template folder per built state
        self.side = self.root / "side"    # a regular file and an absent path, for the --repo faults
        self.gtpl = self.root / "gtpl"    # an empty git template folder
        for d in (self.cwd, self.tpl, self.side, self.gtpl):
            d.mkdir()
        (self.side / "afile").write_bytes(nword().encode() + b"\n")
        self.logs, self.errors, self.built = {}, {}, set()
        atexit.register(self.cleanup)

    @property
    def absent(self):
        return self.side / "absent"

    @property
    def afile(self):
        return self.side / "afile"

    def cleanup(self):
        shutil.rmtree(self.root, ignore_errors=True)


def world():
    global _WORLD, _WORLD_ERR
    if _WORLD is None:
        if _WORLD_ERR is not None:
            raise _WORLD_ERR
        try:
            _WORLD = World()
        except Exception as e:  # noqa: BLE001 - every failure to build the world is a red row, never a skip
            _WORLD_ERR = e if isinstance(e, StateError) else StateError(f"cannot build the temp world: {e}")
            raise _WORLD_ERR
    return _WORLD


def snap_all():
    w = world()
    return {"r": snapshot(w.r), "cwd": snapshot(w.cwd), "side": snapshot(w.side)}


def snap_delta(a, b):
    out = []
    for k in a:
        d = snap_diff(a[k], b[k])
        if d:
            out.append(f"{k}: {d}")
    return "; ".join(out)


# ---- states ------------------------------------------------------------------------------------------------------
STATES = {}
_FILES = {}


def ftext(label):
    if label not in _FILES:
        _FILES[label] = nfile()
    return _FILES[label]


def state(name, parent):
    def deco(fn):
        STATES[name] = (parent, fn)
        return fn
    return deco


class Builder:
    """Builds one state by running the real scripts; every call must keep the shared exit contract."""

    def __init__(self, w, name, log):
        self.w, self.name, self.log = w, name, log

    @property
    def r(self):
        return self.w.r

    def call(self, key, tail, expect=(0,)):
        o = run_script(key, tail)
        self.log.append(o)
        bad = contract_faults(o)
        if o.code not in expect:
            bad.append("exit %s, wanted %s" % (o.code, "/".join(str(e) for e in expect)))
        if bad:
            raise StateError(f"state {self.name} cannot be built: " + "; ".join(bad) + "\n    call: " + o.brief())
        return o

    def put(self, rel, data):
        p = self.r / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_bytes(data.encode("utf-8") if isinstance(data, str) else data)
        return p

    def git(self, *args):
        cp = subprocess.run(["git", *args], cwd=str(self.r), capture_output=True, text=True, env=clean_env(),
                            timeout=60)
        if cp.returncode != 0:
            raise StateError(f"state {self.name}: git {' '.join(args)} failed: {cp.stderr.strip()[:200]}")


def ensure(name):
    w = world()
    if name in w.errors:
        raise w.errors[name]
    if name in w.built:
        return
    parent, fn = STATES[name]
    try:
        shutil_rm(w.r)
        if parent is None:
            log = []
        else:
            ensure(parent)
            shutil_rm(w.r)
            shutil.copytree(w.tpl / parent, w.r, symlinks=True)
            log = list(w.logs[parent])
        fn(Builder(w, name, log))
        shutil.copytree(w.r, w.tpl / name, symlinks=True)
        w.logs[name] = log
        w.built.add(name)
    except StateError as e:
        w.errors[name] = e
        raise
    except Exception as e:  # noqa: BLE001
        err = StateError(f"state {name} cannot be built: {type(e).__name__}: {e}")
        w.errors[name] = err
        raise err from e


def shutil_rm(p):
    shutil.rmtree(p, ignore_errors=True)


def restore(name):
    """Put a fresh copy of the built state `name` into R and return the world."""
    w = world()
    ensure(name)
    shutil_rm(w.r)
    shutil.copytree(w.tpl / name, w.r, symlinks=True)
    shutil_rm(w.absent)
    return w


CONFIG = '''schema = "truth-design-docs/1"
read_tools = ["reader-a"]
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
'''
CONFIG_PATH = ".truth/design-docs.toml"
INDEX_PATH = "docs/design/sources/index.jsonl"
RESULT_PATH = ".truth/design-checks/acme.json"
DESIGN_PATH = "docs/design/acme-design.md"
PINS = [
    # id, kind, locator, captured file, model, tool, repo file the captured file copies (None = nonce text)
    ("S-01", "session", "session:own-01", ".truth/sources/S-01.md", "m1", None, None),
    ("S-02", "transcript", "notes:ann.txt", ".truth/sources/S-02.txt", "m1", None, "notes/ann.txt"),
    ("S-03", "transcript", "notes:bob.txt", ".truth/sources/S-03.txt", "m1", None, "notes/bob.txt"),
    ("S-04", "system", "pub:a.txt", ".truth/sources/S-04.txt", "m2", "reader-a", "public/a.txt"),
]


def pin_tail(sid, kind, loc, file, model, tool=None):
    t = ["add", "--id", sid, "--kind", kind, "--locator", loc, "--file", file, "--model", model]
    return t + (["--tool", tool] if tool else [])


def design_doc():
    return (
        "#### E-X-01 · t\n"
        "Cites: D-X-01\n"
        f"Intent: {INTENT}\n"
        f"Decision: {SECONDS['decision']} (S-04#L1-2)\n"
        f"Why this one: {SECONDS['why']}\n"
        f"What the other costs: {SECONDS['other']}\n"
        f"What this one costs: {SECONDS['this']}\n"
        "Confirms (draft): ann, bob\n"
    )


@state("G0", None)
def _g0(b):
    w = b.w
    w.r.mkdir(parents=True)
    cp = subprocess.run(["git", "init", "-q", "--template=" + str(w.gtpl), str(w.r)], cwd=str(w.cwd),
                        capture_output=True, text=True, env=clean_env(), timeout=60)
    if cp.returncode != 0:
        raise StateError("state G0: git init failed: " + cp.stderr.strip()[:200])
    b.git("config", "user.name", "dds tester")
    b.git("config", "user.email", "dds@example.invalid")
    b.put("notes/ann.txt", ftext("ann"))
    b.put("notes/bob.txt", ftext("bob"))
    b.put("public/a.txt", ftext("pub"))
    b.put(CONFIG_PATH, CONFIG)


@state("G0f", "G0")
def _g0f(b):
    b.put(".truth/sources/S-01.md", ftext("s01"))


@state("G1", "G0")
def _g1(b):
    for sid, kind, loc, file, model, tool, src in PINS:
        o = b.call("SP", ["next-id"])
        got = (o.ans or {}).get("id")
        if got != sid:
            raise StateError(f"state G1 cannot be built: next-id said {got!r}, wanted {sid!r}\n    call: {o.brief()}")
        b.put(file, (b.r / src).read_bytes() if src else ftext("s01"))
        b.call("SP", pin_tail(sid, kind, loc, file, model, tool))
    b.call("DC", ["--only", "sources"])


@state("G1f5", "G1")
def _g1f5(b):
    b.put(".truth/sources/S-05.md", ftext("s05"))


@state("G1o", "G1")
def _g1o(b):
    b.call("CO", ["open"])


@state("G2a", "G1o")
def _g2a(b):
    b.call("CO", ["value", "add", "--handle", "own", "--text", N("val-own"), "--cite", "S-01#L1-2",
                  "--status", "confirmed"])
    b.call("CO", ["value", "add", "--handle", "ann", "--text", N("val-ann"), "--cite", "S-02#L1-2"])
    b.call("CO", ["value", "add", "--handle", "bob", "--text", N("val-bob"), "--cite", "S-03#L1-2"])


@state("G2b", "G2a")
def _g2b(b):
    b.call("CO", ["concern", "add", "--handle", "ann", "--value", "VAL-ann-01", "--cite", "S-02#L3-4",
                  "--text", "What if " + N("con-ann")])
    b.call("CO", ["concern", "add", "--handle", "bob", "--value", "VAL-bob-01", "--cite", "S-03#L3-4",
                  "--text", "What if " + N("con-bob")])


def decision_add_tail(concerns):
    t = ["decision", "add", "--area", "X", "--title", "t", "--intent", INTENT]
    for c in concerns:
        t += ["--concern", c]
    return t


@state("G2c", "G2b")
def _g2c(b):
    b.call("CO", decision_add_tail(["CON-ann-01", "CON-bob-01"]))


@state("G2", "G2c")
def _g2(b):
    b.call("CO", ["decision", "confirm", "--id", "D-X-01", "--cite", "S-01#L5-6"])
    b.call("DC", ["--only", "sources"])
    b.call("DC", ["--only", "register"])


@state("G2d", "G2a")
def _g2d(b):
    """Four concerns on one decision and no dimension line (row 04l): the register fails on dimensions_missing."""
    for h, v, s in (("ann", "VAL-ann-01", "S-02"), ("bob", "VAL-bob-01", "S-03")):
        for k, rng in ((1, "L3-4"), (2, "L7-8")):
            b.call("CO", ["concern", "add", "--handle", h, "--value", v, "--cite", f"{s}#{rng}",
                          "--text", "What if " + N(f"con-{h}-{k}")])
    b.call("CO", decision_add_tail(["CON-ann-01", "CON-ann-02", "CON-bob-01", "CON-bob-02"]))
    b.call("CO", ["decision", "confirm", "--id", "D-X-01", "--cite", "S-01#L5-6"])
    b.call("DC", ["--only", "sources"])


@state("G2adv", "G2a")
def _g2adv(b):
    # the cite of an adversarial concern is a guess about the spec; the call may exit 1 without breaking the row
    b.call("CO", ["concern", "add", "--adversarial", "--text", "What if " + N("con-adv"), "--cite", "S-01#L3-4"],
           expect=(0, 1))


def conflict_add_tail(kind="value", entries=("VAL-ann-01", "VAL-bob-01"), tag="cfl"):
    e = list(entries)
    return ["conflict", "add", "--kind", kind, "--entries", ",".join(e),
            "--protects", f"{e[0]}={N(tag + '-a')};{e[1]}={N(tag + '-b')}", "--title", "t"]


@state("G2cf", "G2")
def _g2cf(b):
    b.call("CO", conflict_add_tail())


@state("G2cs", "G2cf")
def _g2cs(b):
    b.call("CO", ["conflict", "act", "--id", "CFL-01", "--act", "send", "--reason-text", N("cfl-act"),
                  "--cite", "S-01#L7-8"])


@state("G3", "G2")
def _g3(b):
    b.put(DESIGN_PATH, design_doc())
    b.call("DC", ["--only", "sources"])
    b.call("DC", ["--only", "register"])
    b.call("DC", ["--only", "elements"])


@state("G3s", "G3")
def _g3s(b):
    b.call("DC", [], expect=(0, 1))  # a full run first: the exit stays unread (claims 0.2, "after an edit")
    b.call("RO", ["start", "--drafter-model", "m1", "--cause", "S-04#L1-2"])


@state("G3q", "G3s")
def _g3q(b):
    b.call("RO", ["question", "add", "--round", "1", "--element", "E-X-01", "--kind", "restate",
                  "--text", N("question")])


ANSWER_TEXT = nphrase(14)


@state("G3a", "G3q")
def _g3a(b):
    b.call("RO", ["answer", "--round", "1", "--question", "Q-r01-01", "--kind", "answer", "--text", ANSWER_TEXT])


@state("G3c", "G3a")
def _g3c(b):
    o = b.call("RO", ["call", "--round", "1", "--role", "grader", "--model", "m3", "--input", "A-r01-01",
                      "--input", "E-X-01"])
    got = (o.ans or {}).get("call")
    if got != "1:1":
        raise StateError(f"state G3c cannot be built: the call Answer says {got!r}, wanted '1:1'\n    call: {o.brief()}")


@state("G3g", "G3c")
def _g3g(b):
    b.call("RO", ["grade", "--round", "1", "--question", "Q-r01-01", "--answer", "A-r01-01", "--grade", "match",
                  "--call", "1:1", "--support", "L1-2"])


@state("G3gc", "G3g")
def _g3gc(b):
    # a conflict-reader call on the register (spec R-DDS-24: the input id REGISTER, a private model off the drafter's):
    # it takes the call index 2 that `conflict reader-result --call 1:2` names
    o = b.call("RO", ["call", "--round", "1", "--role", "conflict-reader", "--model", "m3", "--input", "REGISTER",
                      "--input", "D-X-01"])
    got = (o.ans or {}).get("call")
    if got != "1:2":
        raise StateError(f"state G3gc cannot be built: the call Answer says {got!r}, wanted '1:2'\n    call: {o.brief()}")


@state("G4pre", "G3g")
def _g4pre(b):
    b.call("DC", [])


@state("G4", "G4pre")
def _g4(b):
    b.call("RO", ["ready", "--round", "1"])
    b.call("DC", [])


@state("G5", "G4")
def _g5(b):
    b.call("RV", ["release"])


def record_tail(handle, verdict, src):
    return ["record", "--packet", "P-acme-01", "--element", "E-X-01", "--handle", handle, "--verdict", verdict,
            "--cite", f"{src}#L5-6"]


@state("G5n", "G5")
def _g5n(b):
    b.call("RV", record_tail("ann", "no", "S-02"))


@state("G6a", "G5")
def _g6a(b):
    b.call("RV", record_tail("ann", "yes", "S-02"))


@state("G6b", "G6a")
def _g6b(b):
    b.call("RV", record_tail("bob", "yes", "S-03"))


@state("G6", "G6b")
def _g6(b):
    b.call("DC", ["--signoff"])


@state("G7", "G6")
def _g7(b):
    b.call("DC", ["--handoff"])
    b.call("DC", ["--handoff", "--check"])


# ---- small helpers for the rows ----------------------------------------------------------------------------------
def edit_result(mutate):
    p = world().r / RESULT_PATH
    d = json.loads(p.read_text(encoding="utf-8"))
    mutate(d)
    p.write_text(json.dumps(d), encoding="utf-8")


def read_result():
    p = world().r / RESULT_PATH
    try:
        return json.loads(p.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None


def flip_letter(path, line_prefix=None):
    """Change one lowercase letter (one byte) of a file, keep its mtime; return the undo token."""
    path = Path(path)
    data = bytearray(path.read_bytes())
    st = os.stat(path)
    start, stop = 0, len(data)
    if line_prefix is not None:
        at = bytes(data).find(line_prefix.encode())
        if at < 0:
            raise AssertionError(f"no line starting {line_prefix!r} in {path.name}")
        start = at + len(line_prefix)
        nl = bytes(data).find(b"\n", start)
        stop = len(data) if nl < 0 else nl
    for i in range(start, stop):
        if 97 <= data[i] <= 122:
            old = data[i]
            data[i] = 97 + ((old - 97 + 1) % 26)
            path.write_bytes(bytes(data))
            os.utime(path, ns=(st.st_atime_ns, st.st_mtime_ns))
            return (str(path), i, old, st.st_atime_ns, st.st_mtime_ns)
    raise AssertionError(f"no lowercase letter to change in {path.name}")


def unflip(tok):
    path, i, old, a, m = tok
    data = bytearray(Path(path).read_bytes())
    data[i] = old
    Path(path).write_bytes(bytes(data))
    os.utime(path, ns=(a, m))


def run_bad(F, label, key, argv, step=None, needs=(), forbids=()):
    """One bad call, judged as the usage triple against snapshots of R, the launch folder and the side folder."""
    before = snap_all()
    o = run_raw(key, argv)
    d = snap_delta(before, snap_all())
    F.add(label, usage_faults(o, d, step, needs, forbids), o)
    return o, bool(d)


def run_refused(F, label, key, argv):
    before = snap_all()
    o = run_raw(key, argv)
    d = snap_delta(before, snap_all())
    F.add(label, refusal_faults(o, d), o)
    return o, bool(d)


def run_twin(F, label, key, argv, kind="usage"):
    o = run_raw(key, argv)
    F.add(label + " (twin)", twin_usage_faults(o) if kind == "usage" else twin_refusal_faults(o), o)
    return o


# ---- row 01: the skill folder (pure judges over SKILL.md text, so the self-tests can feed them planted faults) ----------
HEAD_RX = re.compile(r"^ {0,3}(#{1,6})[ \t]+(.+?)[ \t]*#*[ \t]*$")
FENCE_RX = re.compile(r"^ {0,3}(`{3,}|~{3,})")
NUM_RX = re.compile(r"^(?:step\s*)?\d+\s*[.):\-–—·|]*\s*", re.I)
SENT_RX = re.compile(r"(?<=[.!?])\s+(?=[A-Z`\"'(\[])")
LIST_RX = re.compile(r"^\s*(?:[-*+]|\d+[.)])\s+")


def md_headings(text):
    """[(line index, level, raw text)] of the ATX headings that sit outside code fences."""
    out, fence = [], None
    for i, ln in enumerate(text.split("\n")):
        m = FENCE_RX.match(ln)
        if m:
            tok = m.group(1)
            if fence is None:
                fence = tok[0]
            elif tok[0] == fence:
                fence = None
            continue
        if fence is not None:
            continue
        h = HEAD_RX.match(ln)
        if h:
            out.append((i, len(h.group(1)), h.group(2)))
    return out


def heading_name(raw):
    """The heading text without emphasis, numbering and case: '## 3. Revision rounds' reads 'revision rounds'."""
    s = re.sub(r"[`*]", "", raw).strip().lower()
    s = NUM_RX.sub("", s)
    s = re.sub(r"[\s:.,;–—-]+$", "", s)
    return re.sub(r"\s+", " ", s).strip()


def is_numbered(raw):
    return re.match(r"^\s*(?:step\s*)?\d+\b", re.sub(r"[`*]", "", raw), re.I) is not None


def step_sections(text):
    """(step names in file order, {name: the lines of its section}). A step heading names a step or carries a number."""
    lines = text.split("\n")
    hs = md_headings(text)
    names, secs = [], {}
    for k, (i, lvl, raw) in enumerate(hs):
        n = heading_name(raw)
        if n not in STEPS and not is_numbered(raw):
            continue
        names.append(n)
        end = len(lines)
        for (j, l2, _raw) in hs[k + 1:]:
            if l2 <= lvl:
                end = j
                break
        secs.setdefault(n, lines[i + 1:end])
    return names, secs


def clean_unit(s):
    return re.sub(r"\s+", " ", re.sub(r"[`*]", "", s)).strip()


def split_units(lines):
    """Sentence-like units of markdown lines: a sentence of a paragraph or list item, a table row, a fenced line."""
    units, para, fence = [], [], None

    def flush():
        if para:
            for s in SENT_RX.split(" ".join(para)):
                s = clean_unit(s)
                if s:
                    units.append(s)
            para.clear()

    for ln in lines:
        m = FENCE_RX.match(ln)
        if m:
            flush()
            tok = m.group(1)
            if fence is None:
                fence = tok[0]
            elif tok[0] == fence:
                fence = None
            continue
        if fence is not None:
            if ln.strip():
                units.append(clean_unit(ln))
            continue
        s = ln.strip()
        if not s:
            flush()
            continue
        h = HEAD_RX.match(ln)
        if h:
            flush()
            units.append(clean_unit(h.group(2)))
            continue
        if s.startswith("|"):
            flush()
            units.append(clean_unit(s))
            continue
        if LIST_RX.match(ln) or s.startswith(">"):
            flush()
            para.append(LIST_RX.sub("", ln).lstrip("> ").strip())
            continue
        para.append(s)
    flush()
    return units


def has_phrase(unit, phrase):
    rx = r"(?<![\w-])" + r"\s+".join(re.escape(w) for w in phrase.split()) + r"(?![\w-])"
    return re.search(rx, unit, re.I) is not None


def judge_01a(text):
    names, _ = step_sections(text)
    if names == STEPS:
        return []
    return [f"the step headings, in file order, read {names!r}; wanted exactly {STEPS!r}"]


def judge_01b(text):
    _, secs = step_sections(text)
    f = []
    for step in STEPS:
        if step not in secs:
            f.append(f"{step}: no section")
            continue
        units = split_units(secs[step])
        joined = "\n".join(units)
        found = {m + ".py" for m in SCRIPT_RX.findall(joined)}
        if found != STEP_SCRIPTS[step]:
            f.append(f"{step}: the section names the scripts {sorted(found)}, wanted exactly {sorted(STEP_SCRIPTS[step])}")
        for script, word in STEP_COMMANDS[step]:
            rx = re.compile(re.escape(script) + r"\b.*?(?<![\w-])" + re.escape(word) + r"(?![\w-])")
            if not any(rx.search(u) for u in units):
                f.append(f"{step}: no sentence names {script} before the sub-command {word!r}")
        for script, flag in STEP_FLAGS[step]:
            rx = re.compile(re.escape(script) + r"\b.*?" + flag)
            if not any(rx.search(u) for u in units):
                f.append(f"{step}: no sentence names {script} with the flag {flag!r}")
        if not re.search(STEP_CLOSE[step], joined):
            f.append(f"{step}: the closing check ({STEP_CLOSE[step]!r}) is not named")
        if step == "intake" and not re.search(r"\bindex\b", joined, re.I):
            f.append("intake: the closing check does not name the source index")
    return f


def judge_01c(text):
    us = split_units(text.split("\n"))
    if any(has_phrase(u, "after each act") and has_phrase(u, "design_check.py --only sources") for u in us):
        return []
    return ["no sentence holds both 'after each act' and 'design_check.py --only sources'"]


def judge_01d(text):
    us = split_units(text.split("\n"))
    f = []
    if not any("owner" in u.lower() and "session" in u.lower() for u in us):
        f.append("no sentence holds both 'owner' and 'session'")
    if not any("workflow script" in u.lower() and re.search(r"\b(no|not|never)\b", u, re.I) for u in us):
        f.append("no sentence holds 'workflow script' together with no, not or never")
    return f


def judge_01e_text(text):
    us = split_units(text.split("\n"))
    if any(has_phrase(u, "claims, tests, review and handoff loop") for u in us):
        return []
    return ["no sentence holds 'claims, tests, review and handoff loop'"]


MODEL_RX = re.compile(r"\b(?:opus|sonnet|haiku|fable)\b|\bclaude-[a-z0-9.-]*\d", re.I)


def judge_01h(text):
    """Row 01h: SKILL.md names no real model family (opus, sonnet, haiku, fable) and no model id (claude-...)."""
    hits = []
    for m in MODEL_RX.finditer(text):
        if m.group(0).lower() not in hits:
            hits.append(m.group(0).lower())
    return [f"SKILL.md names the model {h!r}; the skill names no model family or model id" for h in hits]


# Spellings the 01h definition covers: a model family name (opus, sonnet, haiku, fable) in any letter case, bare or inside
# markup, and a `claude-` word that holds a digit. Each line must read red under judge_01h; the plain lines must read green
# (a `claude-` word with no digit is no model id).
SPELL_RED = (
    [(f"Use {w} for the drafter.", w) for fam in ("opus", "sonnet", "haiku", "fable")
     for w in (fam, fam.title(), fam.upper())]
    + [("Run it on `sonnet` only.", "sonnet"), ("The **Opus** model drafts.", "opus"), ("(haiku) grades.", "haiku"),
       ("A fable, in the older sense.", "fable")]
    + [(f"Call {w} here.", w) for w in ("claude-opus-5-5", "claude-3-5-sonnet-20241022", "claude-sonnet-4.5",
                                         "Claude-Haiku-4", "CLAUDE-3", "claude-3", "claude-fable-1")]
)
SPELL_GREEN = (
    "Take one design from the first source to a signed-off handoff.",
    "The claude-session word names no model id.",
    "Ask Claude to read the page, then run the check again.",
)


def judge_01i(text):
    """Row 01i: judge_01h reads every spelling of the definition red, reads the plain lines green, and SKILL.md holds none."""
    f = []
    for line, want in SPELL_RED:
        got = judge_01h(line)
        if not got:
            f.append(f"the model judge misses the spelling {want!r} in {line!r}")
        elif not any(repr(want.lower()) in g for g in got):
            f.append(f"the model judge reads {line!r} red, but not for {want.lower()!r}: {got[0]}")
    for line in SPELL_GREEN:
        got = judge_01h(line)
        if got:
            f.append(f"the model judge flags the plain line {line!r}: {got[0]}")
    f += [x for x in judge_01h(text)]
    return f


def judge_01e_files(names):
    miss = sorted(set(SCRIPT.values()) - set(names))
    return [f"skills/design-docs/scripts/ lacks {', '.join(miss)}"] if miss else []


def judge_01f(names):
    got = sorted(names)
    return [] if got == ["SKILL.md", "scripts"] else [f"the skill root holds {got!r}; wanted exactly ['SKILL.md', 'scripts']"]


def judge_01g(base, clean, bad):
    """Each argument: (exit code, parsed JSON object or None) of one agnostic-check run."""
    f = []
    for label, (code, data) in (("the plugin", base), ("the layout copy", clean)):
        if code != 0:
            f.append(f"the agnostic check exits {code} on {label}, wanted 0")
        elif not isinstance(data, dict) or data.get("ok") is not True or data.get("hits") or not data.get("files_scanned"):
            f.append(f"the agnostic check exits 0 on {label} without a clean, non-empty scan")
    code, data = bad
    if code != 1:
        f.append(f"the agnostic check exits {code} on the layout copy with a deny entry appended, wanted 1")
    else:
        hits = data.get("hits") if isinstance(data, dict) else None
        if not hits or not any(isinstance(h, dict) and str(h.get("file", "")).endswith("SKILL.md") for h in hits):
            f.append("the agnostic check exits 1 on the layout copy without a hit in SKILL.md")
    return f


def skill_text():
    p = SKILL / "SKILL.md"
    if not p.is_file():
        raise AssertionError("SKILL.md does not exist in skills/design-docs/")
    return p.read_text(encoding="utf-8")


def first_deny_entry():
    if not DENY_LIST.is_file():
        raise AssertionError("the agnostic deny list is missing (TRUTH_AGNOSTIC_DENY or ~/.config/truth-loop/agnostic-deny.txt)")
    for ln in DENY_LIST.read_text(encoding="utf-8").splitlines():
        s = ln.strip()
        if s and not s.startswith("#"):
            return s
    raise AssertionError("the agnostic deny list holds no entry")


def run_agnostic(root):
    cmd = [sys.executable, "-I", str(AGNOSTIC), "--root", str(root), "--deny", str(DENY_LIST)]
    cp = subprocess.run(cmd, cwd=str(world().cwd), capture_output=True, text=True, errors="replace",
                        timeout=TIMEOUT, env=clean_env())
    try:
        data = json.loads(cp.stdout)
    except ValueError:
        data = None
    return cp.returncode, data


def test_C_DDS_01_01a_step_headings():
    """@claim C-DDS-01 row 01a: the step headings of SKILL.md, in file order and ignoring numbering and case, read
    exactly intake, people, revision rounds, ready, stakeholder review, sign-off, handoff, each once."""
    f = judge_01a(skill_text())
    assert not f, "01a: " + "; ".join(f)


def test_C_DDS_01_01b_scripts_commands_closing_check():
    """@claim C-DDS-01 row 01b: each step's section names the scripts, the sub-commands and the closing check of that
    step's row of the phase table (held in this file as constants), and no script of another step."""
    f = judge_01b(skill_text())
    assert not f, "01b: " + "; ".join(f)


def test_C_DDS_01_01c_rerun_after_each_act():
    """@claim C-DDS-01 row 01c: one sentence holds 'after each act' and 'design_check.py --only sources'."""
    f = judge_01c(skill_text())
    assert not f, "01c: " + "; ".join(f)


def test_C_DDS_01_01d_owner_session_no_workflow_script():
    """@claim C-DDS-01 row 01d: one sentence holds 'owner' and 'session'; one holds 'workflow script' with no, not or
    never."""
    f = judge_01d(skill_text())
    assert not f, "01d: " + "; ".join(f)


def test_C_DDS_01_01e_five_scripts_and_loop_sentence():
    """@claim C-DDS-01 row 01e: the five scripts exist in skills/design-docs/scripts/, and one sentence holds
    'claims, tests, review and handoff loop'."""
    f = judge_01e_files(os.listdir(HERE))
    f += judge_01e_text(skill_text())
    assert not f, "01e: " + "; ".join(f)


def test_C_DDS_01_01f_skill_root_holds_only_skill_md_and_scripts():
    """@claim C-DDS-01 row 01f: the skill root holds exactly SKILL.md and scripts/ (no other entry, hidden ones
    included)."""
    f = judge_01f(os.listdir(SKILL))
    assert not f, "01f: " + "; ".join(f)


def test_C_DDS_01_01g_agnostic_check_passes_and_can_fail():
    """@claim C-DDS-01 row 01g: the plugin's agnostic check exits 0 on the plugin, and exits 1 on a layout copy whose
    SKILL.md has the first entry of the deny list appended (the planted twin: the check can fail on this folder)."""
    entry = first_deny_entry()
    base = run_agnostic(PLUGIN)
    need = ["SKILL.md"] + [f"scripts/{n}" for n in SCRIPT.values()]
    miss = [p for p in need if not (SKILL / p).is_file()]
    clean = bad = (None, None)
    if not miss:
        copy = world().root / "layout-copy"
        shutil_rm(copy)
        (copy / "skills" / "design-docs" / "scripts").mkdir(parents=True)
        shutil.copy2(SKILL / "SKILL.md", copy / "skills" / "design-docs" / "SKILL.md")
        for n in SCRIPT.values():
            shutil.copy2(SKILL / "scripts" / n, copy / "skills" / "design-docs" / "scripts" / n)
        clean = run_agnostic(copy)
        with open(copy / "skills" / "design-docs" / "SKILL.md", "a", encoding="utf-8") as fh:
            fh.write("\n" + entry + "\n")
        bad = run_agnostic(copy)
    f = judge_01g(base, clean, bad)
    if miss:
        f.insert(0, "the layout copy cannot be built; missing: " + ", ".join(miss))
    assert not f, "01g: " + "; ".join(f)


def test_C_DDS_01_01h_no_real_model_name():
    """@claim C-DDS-01 row 01h: SKILL.md names no real model family (opus, sonnet, haiku, fable) and no model id
    (claude-...), so the skill reads the same on every model."""
    f = judge_01h(skill_text())
    assert not f, "01h: " + "; ".join(f)


def test_C_DDS_01_01i_model_judge_reads_every_spelling():
    """@claim C-DDS-01 row 01i: the pure model judge of row 01h flags each family name (opus, sonnet, haiku, fable) in lower,
    title and upper case, bare or inside markup, and each `claude-` word that holds a digit; it flags no plain line (a
    `claude-` word with no digit names no model id); and SKILL.md holds none of those spellings."""
    f = judge_01i(skill_text())
    assert not f, "01i: " + "; ".join(f[:8])


# ---- a plausible SKILL.md built from the constants, and the planted faults the self-tests apply to it -----------------
def gen_skill_md():
    return "\n".join([
        "# Design docs",
        "",
        "Take one design from the first source to a signed-off handoff, one step at a time.",
        "",
        "The owner answers in the session.",
        "",
        "No step is a workflow script.",
        "",
        "Each of the five scripts below was added through the claims, tests, review and handoff loop.",
        "",
        "After each act, rerun `design_check.py --only sources` and read its Answer before the next act.",
        "",
        "## 1. Intake",
        "",
        "Pin every source with `source_pin.py next-id`, then `source_pin.py add`.",
        "Close the step with `design_check.py --only sources`: the index holds a line and the sources group reads ok.",
        "",
        "## 2. People",
        "",
        "Record the people with `design_cos.py open`, `design_cos.py value`, `design_cos.py concern`, "
        "`design_cos.py dim`, `design_cos.py decision`, `design_cos.py park` and `design_cos.py conflict`.",
        "Close the step with `design_check.py --only register`.",
        "",
        "## 3. Revision rounds",
        "",
        "Run each round with `design_round.py start`, `design_round.py answer`, `design_round.py call`, "
        "`design_round.py grade`, `design_round.py stop-check` and `design_round.py page`.",
        "Close the step with `design_check.py --only rounds`.",
        "",
        "## 4. Ready",
        "",
        "Mark the design with `design_round.py ready`; the ready mark `docs/design/rounds/<slug>-ready.json` closes "
        "the step.",
        "",
        "## 5. Stakeholder review",
        "",
        "Release the packet with `design_review.py release`; the packet `docs/design/review/<slug>-pNN.json` closes "
        "the step.",
        "",
        "## 6. Sign-off",
        "",
        "Collect the verdicts with `design_review.py record`, `design_review.py decide` and "
        "`design_review.py reopen-scan`.",
        "Close the step with `design_check.py --signoff`.",
        "",
        "## 7. Handoff",
        "",
        "Run `design_check.py --handoff-dashboard`, then `design_check.py --handoff`, then "
        "`design_check.py --handoff --check`.",
        "The step closes when `--handoff --check` exits 0.",
        "",
    ])


def apply_op(text, name):
    """One named planted fault, applied to a SKILL.md text."""
    kind, _, arg = name.partition(":")
    args = arg.split("|") if arg else []
    lines = text.split("\n")
    if kind == "drop_heading":
        for i, lvl, raw in md_headings(text):
            if heading_name(raw) == args[0]:
                del lines[i]
                break
        return "\n".join(lines)
    if kind == "dup_heading":
        for i, lvl, raw in md_headings(text):
            if heading_name(raw) == args[0]:
                lines[i:i + 1] = [lines[i], "", "Again.", "", lines[i]]
                break
        return "\n".join(lines)
    if kind == "swap":
        pos = {heading_name(r): i for i, l, r in md_headings(text)}
        a, b = pos[args[0]], pos[args[1]]
        lines[a], lines[b] = lines[b], lines[a]
        return "\n".join(lines)
    if kind == "extra_numbered":
        return text + "\n## 8. Cleanup\n\nRemove the temp files.\n"
    if kind == "rename":
        for i, lvl, raw in md_headings(text):
            if heading_name(raw) == args[0]:
                lines[i] = "#" * lvl + " " + args[1]
                break
        return "\n".join(lines)
    if kind == "foreign":
        hs = md_headings(text)
        for k, (i, lvl, raw) in enumerate(hs):
            if heading_name(raw) == args[0]:
                end = hs[k + 1][0] if k + 1 < len(hs) else len(lines)
                lines[end:end] = [f"Also run `{args[1]}` here.", ""]
                break
        return "\n".join(lines)
    if kind == "drop_line":
        return "\n".join(ln for ln in lines if args[0].lower() not in ln.lower())
    if kind == "replace":
        return text.replace(args[0], args[1])
    if kind == "append":
        return text + "\n" + arg + "\n"
    raise AssertionError(f"unknown planted fault {name!r}")


def judge_text_rows(text):
    """Every row of claim 01 that reads SKILL.md text, as {row: faults}."""
    return {"01a": judge_01a(text), "01b": judge_01b(text), "01c": judge_01c(text), "01d": judge_01d(text),
            "01e": judge_01e_text(text), "01h": judge_01h(text), "01i": judge_01i(text)}


# ---- row 02: the shared command line of the five scripts ---------------------------------------------------------
# One entry per command form: (form id, script, the state where the form passes, the tokens after `--repo R --slug S`).
# Each entry is one valid call; every row builds its bad calls from it and runs the valid call last as the twin.
FORMS = []


def form(fid, key, state, tail):
    FORMS.append((fid, key, state, list(tail)))


form("sp.next-id", "SP", "G0", ["next-id"])
form("sp.add", "SP", "G0f", pin_tail("S-01", "session", "session:own-01", ".truth/sources/S-01.md", "m1"))
form("co.open", "CO", "G1", ["open"])
form("co.value.add", "CO", "G1o",
     ["value", "add", "--handle", "ann", "--cite", "S-02#L1-2", "--text", N("f-value")])
form("co.concern.add", "CO", "G2a",
     ["concern", "add", "--handle", "ann", "--value", "VAL-ann-01", "--cite", "S-02#L3-4",
      "--text", "What if " + N("f-concern")])
form("co.concern.adv", "CO", "G2a",
     ["concern", "add", "--adversarial", "--text", "What if " + N("f-adv"), "--cite", "S-01#L3-4"])
form("co.concern.confirm", "CO", "G2adv", ["concern", "confirm", "--id", "CON-ADV-01", "--cite", "S-01#L5-6"])
form("co.ask-draft", "CO", "G2", ["ask-draft", "--handle", "ann"])
form("co.dim.add", "CO", "G2", ["dim", "add", "--object", "o", "--property", "p"])
form("co.decision.add", "CO", "G2b", decision_add_tail(["CON-ann-01", "CON-bob-01"]))
form("co.decision.confirm", "CO", "G2c", ["decision", "confirm", "--id", "D-X-01", "--cite", "S-01#L5-6"])
form("co.park", "CO", "G2b", ["park", "--concern", "CON-ann-01", "--reason-text", N("f-park"), "--cite", "S-01#L5-6"])
form("co.conflict.add", "CO", "G2", conflict_add_tail(tag="f-cfl"))
form("co.conflict.act", "CO", "G2cf",
     ["conflict", "act", "--id", "CFL-01", "--act", "send", "--reason-text", N("f-act"), "--cite", "S-01#L7-8"])
form("co.conflict.agree", "CO", "G2cs",
     ["conflict", "agree", "--id", "CFL-01", "--cite", "S-02#L5-6", "--cite", "S-03#L5-6"])
form("co.conflict.reader-result", "CO", "G3gc",
     ["conflict", "reader-result", "--call", "1:2", "--pair", "VAL-ann-01,VAL-bob-01"])
form("dc.only.sources", "DC", "G1", ["--only", "sources"])
form("dc.only.register", "DC", "G2", ["--only", "register"])
form("dc.only.elements", "DC", "G3", ["--only", "elements"])
form("dc.only.rounds", "DC", "G4pre", ["--only", "rounds"])
form("dc.only.privacy", "DC", "G4pre", ["--only", "privacy"])
form("dc.full", "DC", "G3", [])
form("dc.signoff", "DC", "G6b", ["--signoff"])
form("dc.handoff", "DC", "G6", ["--handoff"])
form("dc.handoff.check", "DC", "G7", ["--handoff", "--check"])
form("ro.start", "RO", "G3", ["start", "--drafter-model", "m1", "--cause", "S-04#L1-2"])
form("ro.question.add", "RO", "G3s",
     ["question", "add", "--round", "1", "--element", "E-X-01", "--kind", "restate", "--text", N("f-question")])
form("ro.answer", "RO", "G3q",
     ["answer", "--round", "1", "--question", "Q-r01-01", "--kind", "answer", "--text", N("f-answer")])
form("ro.call", "RO", "G3a",
     ["call", "--round", "1", "--role", "grader", "--model", "m3", "--input", "A-r01-01", "--input", "E-X-01"])
form("ro.grade", "RO", "G3c",
     ["grade", "--round", "1", "--question", "Q-r01-01", "--answer", "A-r01-01", "--grade", "match", "--call", "1:1",
      "--support", "L1-2"])
form("ro.ready", "RO", "G4pre", ["ready", "--round", "1"])
form("ro.stop-check", "RO", "G3s", ["stop-check"])
form("ro.page.init", "RO", "G3s", ["page", "init"])
form("rv.release", "RV", "G4", ["release"])
form("rv.record", "RV", "G5", record_tail("ann", "yes", "S-02"))
form("rv.decide", "RV", "G5n",
     ["decide", "--element", "E-X-01", "--act", "defend", "--reason-text", N("f-decide"), "--cite", "S-01#L9-10"])
form("rv.reopen-scan", "RV", "G5", ["reopen-scan"])

# the call each row of 02j makes: a documented repeatable flag given twice, with valid values
REPEATS = [
    ("ro.call: --input twice", "RO", "G3a",
     ["call", "--round", "1", "--role", "grader", "--model", "m3", "--input", "A-r01-01", "--input", "E-X-01"]),
    ("co.decision.add: --concern twice", "CO", "G2b", decision_add_tail(["CON-ann-01", "CON-bob-01"])),
    ("co.decision.add: --value twice", "CO", "G2b",
     decision_add_tail(["CON-ann-01"]) + ["--value", "VAL-ann-01", "--value", "VAL-bob-01"]),
    ("co.conflict.reader-result: --pair twice", "CO", "G3gc",
     ["conflict", "reader-result", "--call", "1:2", "--pair", "VAL-ann-01,VAL-bob-01", "--pair",
      "CON-ann-01,CON-bob-01"]),
    ("co.conflict.agree: --cite twice", "CO", "G2cs",
     ["conflict", "agree", "--id", "CFL-01", "--cite", "S-02#L5-6", "--cite", "S-03#L5-6"]),
]


def first_forms():
    out = {}
    for fid, key, _st, _tail in FORMS:
        out.setdefault(key, fid)
    return out


FIRST_FORM = first_forms()


def lead_words(tail):
    """How many leading tokens of a tail are sub-command words (they come before the first flag)."""
    k = 0
    while k < len(tail) and not tail[k].startswith("--"):
        k += 1
    return k


def v_02a(fid, key, tail):
    out = [("--bogus x at the end", pre(key) + tail + ["--bogus", "x"]),
           ("--bogus x right after the repo flags", pre(key) + ["--bogus", "x"] + tail)]
    fl = [i for i, t in enumerate(tail) if t.startswith("--") and len(t) > 3]
    if fl:
        t = list(tail)
        t[fl[-1]] = t[fl[-1]][:-1]
        out.append((f"the last flag abbreviated to {t[fl[-1]]}", pre(key) + t))
    if key == "SP":
        out.append(("--slug acme on SP, which takes no slug", pre(key) + ["--slug", SLUG] + tail))
    return out


def v_02b(fid, key, tail):
    base = pre(key)
    out = [("--rep in place of --repo", ["--rep"] + base[1:] + tail)]
    if key != "SP":
        out.append(("--sl in place of --slug", base[:2] + ["--sl", SLUG] + tail))
    return out


def v_02c(fid, key, tail):
    k = lead_words(tail)
    out = [("a bare word at the end", pre(key) + tail + ["bare"])]
    if k < len(tail):
        out.append(("a bare word before the first flag", pre(key) + tail[:k] + ["bare"] + tail[k:]))
    return out


def v_02d(fid, key, tail):
    out = []
    for h in ("-h", "--help"):
        out.append((f"{h} at the end", pre(key) + tail + [h]))
        out.append((f"{h} before --repo", [h] + pre(key) + tail))
        if FIRST_FORM[key] == fid:
            out.append((f"{h} as the only argument", [h]))
    return out


def v_02e(fid, key, tail):
    base = pre(key)
    out = [("--repo R given twice", base + ["--repo", str(world().r)] + tail)]
    if key != "SP":
        out.append(("--slug given twice", base + ["--slug", SLUG] + tail))
    if fid == "co.value.add":
        out.append(("--handle ann given twice", base + tail + ["--handle", "ann"]))
    if fid == "ro.start":
        out.append(("--cause given twice (spec line 468: one cause)", base + tail + ["--cause", "S-04#L3-4"]))
    return out


def v_02f(fid, key, tail):
    out = []
    k = lead_words(tail)
    if key == "DC":
        if FIRST_FORM[key] == fid:
            out.append(("--frob as the mode", pre(key) + ["--frob"]))
        if tail[:1] == ["--only"]:
            t = list(tail)
            t[1] = "frob"
            out.append(("--only frob", pre(key) + t))
        return out
    if FIRST_FORM[key] == fid:
        out.append(("no sub-command", pre(key)))
    t = list(tail)
    t[k - 1] = "frob"
    out.append(("frob in place of the last sub-command word", pre(key) + t))
    if k == 2:
        t = list(tail)
        t[0] = "frob"
        out.append(("frob in place of the first sub-command word", pre(key) + t))
        out.append(("the second sub-command word missing", pre(key) + tail[:1] + tail[2:]))
    return out


def v_02g(fid, key, tail):
    w = world()
    sl = [] if key == "SP" else ["--slug", SLUG]
    return [("--repo missing", sl + tail),
            ("--repo names a path that does not exist", ["--repo", str(w.absent)] + sl + tail),
            ("--repo names a regular file", ["--repo", str(w.afile)] + sl + tail)]


def v_02h(fid, key, tail):
    if key == "SP":
        return []
    r = ["--repo", str(world().r)]
    out = [("--slug missing", r + tail)]
    for s in ("-S", "a/b", ".x", "a b"):
        out.append((f"--slug {s!r}", r + ["--slug", s] + tail))
    return out


def v_02i(fid, key, tail):
    if len(tail) >= 2 and tail[-2].startswith("--") and not tail[-1].startswith("--"):
        return [(f"{tail[-2]} with no value as the last argument", pre(key) + tail[:-1])]
    return []


def run_matrix(row, make):
    """Run `make`'s bad calls for every form, each judged as the usage triple, then the form's valid call as its twin."""
    F = Faults("C-DDS-02 row " + row)
    ran, seen = 0, set()
    for fid, key, st, tail in FORMS:
        try:
            calls = make(fid, key, tail)
            if not calls:
                continue
            restore(st)
            for label, argv in calls:
                _o, changed = run_bad(F, f"{fid}: {label}", key, argv)
                ran += 1
                seen.add(key)
                if changed:
                    restore(st)
            run_twin(F, fid, key, pre(key) + tail)
        except StateError as e:
            F.add(fid, [str(e)])
    F.need("matrix", ran >= len(FORMS) // 2, f"only {ran} bad calls ran over {len(FORMS)} command forms")
    return F, seen


def finish_matrix(F, seen, scripts):
    miss = sorted(set(scripts) - seen)
    F.need("matrix", not miss, "no bad call ran for the scripts " + ", ".join(SCRIPT[m] for m in miss))
    F.check()


ALL_SCRIPTS = ("SP", "CO", "DC", "RO", "RV")
SLUG_SCRIPTS = ("CO", "DC", "RO", "RV")


def test_C_DDS_02_02a_unknown_flag():
    """@claim C-DDS-02 row 02a: `--bogus x` added to a valid call of each script (at the end and right after the repo
    flags), the last flag of each call cut short, and `--slug acme` added to each SP call (SP takes no slug), exit 2
    with the usage triple; the valid call is the twin."""
    F, seen = run_matrix("02a", v_02a)
    finish_matrix(F, seen, ALL_SCRIPTS)


def test_C_DDS_02_02b_abbreviated_repo_and_slug_flags():
    """@claim C-DDS-02 row 02b: `--rep R` in place of `--repo R`, and `--sl acme` in place of `--slug acme`, exit 2 with
    the usage triple; the valid call is the twin."""
    F, seen = run_matrix("02b", v_02b)
    finish_matrix(F, seen, ALL_SCRIPTS)


def test_C_DDS_02_02c_bare_argument():
    """@claim C-DDS-02 row 02c: a bare word after the sub-command (and one before the first flag) exits 2 with the
    usage triple; the valid call is the twin."""
    F, seen = run_matrix("02c", v_02c)
    finish_matrix(F, seen, ALL_SCRIPTS)


def test_C_DDS_02_02d_help_flags():
    """@claim C-DDS-02 row 02d: `-h` and `--help` (appended, before `--repo`, and alone) exit 2 with the usage triple:
    no help text on stdout; the valid call is the twin."""
    F, seen = run_matrix("02d", v_02d)
    finish_matrix(F, seen, ALL_SCRIPTS)


def test_C_DDS_02_02e_repeated_flag_not_documented_as_repeatable():
    """@claim C-DDS-02 row 02e: `--repo R` given twice (and `--slug`, `--handle ann` on `CO value add`, and `--cause` on
    `RO start`, which takes one cause) exits 2 with the usage triple; the valid call is the twin."""
    F, seen = run_matrix("02e", v_02e)
    finish_matrix(F, seen, ALL_SCRIPTS)


def test_C_DDS_02_02f_missing_or_unknown_sub_command_or_mode():
    """@claim C-DDS-02 row 02f: no sub-command on SP, CO, RO and RV, the sub-command `frob` in place of each
    sub-command word, and DC `--frob`, exit 2 with the usage triple; the valid call is the twin."""
    F, seen = run_matrix("02f", v_02f)
    finish_matrix(F, seen, ALL_SCRIPTS)


def test_C_DDS_02_02g_repo_missing_absent_or_a_file():
    """@claim C-DDS-02 row 02g: `--repo` missing, naming an absent path, or naming a regular file exits 2 with the
    usage triple, and creates neither the absent path nor any file; the valid call is the twin."""
    F, seen = run_matrix("02g", v_02g)
    finish_matrix(F, seen, ALL_SCRIPTS)


def test_C_DDS_02_02h_slug_missing_or_bad():
    """@claim C-DDS-02 row 02h: `--slug` missing on CO, DC, RO and RV, and the slugs -S, a/b, .x and 'a b', exit 2
    with the usage triple; the valid call is the twin."""
    F, seen = run_matrix("02h", v_02h)
    finish_matrix(F, seen, SLUG_SCRIPTS)


def test_C_DDS_02_02i_flag_without_value_as_last_argument():
    """@claim C-DDS-02 row 02i: a flag with no value as the last argument (`CO value add ... --text` and the last valued
    flag of every other form) exits 2 with the usage triple; the valid call is the twin."""
    F, seen = run_matrix("02i", v_02i)
    finish_matrix(F, seen, ALL_SCRIPTS)


def repeat_faults(o):
    f = contract_faults(o)
    if o.code == 2:
        f.append("a documented repeatable flag given twice exits 2")
    return f


def test_C_DDS_02_02j_documented_repeatable_flags_accepted():
    """@claim C-DDS-02 row 02j: `RO call --input`, `CO decision add --concern` and `--value`, `CO conflict
    reader-result --pair` and `CO conflict agree --cite`, each given twice with valid values, exit other than 2
    (and keep the shared exit contract)."""
    F = Faults("C-DDS-02 row 02j")
    ran = 0
    for label, key, st, tail in REPEATS:
        try:
            restore(st)
            o = run_raw(key, pre(key) + tail)
            ran += 1
            F.add(label, repeat_faults(o), o)
        except StateError as e:
            F.add(label, [str(e)])
    F.need("matrix", ran == len(REPEATS), f"only {ran} of {len(REPEATS)} repeat calls ran")
    F.check()


# ---- shared helpers of rows 03, 04 and 61 -----------------------------------------------------------------------------
MARK_PATH = "docs/design/rounds/acme-ready.json"
ROUND1_PATH = "docs/design/rounds/acme-r01.json"
REVIEW_DIR = "docs/design/review"
SOURCE2 = ".truth/sources/S-02.txt"


def row(name):
    """Turn `fn(F)` into a pytest test: a state that cannot be built is one more fault of the row, never a skip."""
    def deco(fn):
        def wrapper():
            F = Faults(name)
            try:
                fn(F)
            except StateError as e:
                F.add("state", [str(e)])
            F.check()
        wrapper.__name__ = fn.__name__
        wrapper.__qualname__ = fn.__qualname__
        wrapper.__doc__ = fn.__doc__
        wrapper.__module__ = fn.__module__
        return wrapper
    return deco


class case:
    """Inside the block a StateError becomes one fault of the row, and the next case still runs."""

    def __init__(self, F, label):
        self.F, self.label = F, label

    def __enter__(self):
        return self

    def __exit__(self, et, ev, tb):
        if et is not None and issubclass(et, StateError):
            self.F.add(self.label, [str(ev)])
            return True
        return False


def group_of(res, name):
    g = res.get("groups") if isinstance(res, dict) else None
    g = g.get(name) if isinstance(g, dict) else None
    return g if isinstance(g, dict) else {}


def step_faults(o, want=0, names=(), findings=()):
    """A call the row needs to go one way: its exit code, the shared exit contract, names in the Answer, findings."""
    f = contract_faults(o)
    if o.code != want:
        f.append(f"exit {o.code}, wanted {want}")
    for x in names:
        if not answer_names(o.ans, x):
            f.append(f"the Answer does not name {x!r}")
    for code, nm in findings:
        if not has_finding(o.ans, code, nm):
            f.append(f"no finding {code!r}" + (f" naming {list(nm)}" if nm else ""))
    return f


def step_call(F, label, key, tail, want=0, names=(), findings=()):
    """One call the row needs to go one way, judged by `step_faults`, never retried."""
    o = run_script(key, tail)
    F.add(label, step_faults(o, want, names, findings), o)
    return o


# ---- row 03: one JSON line, an honest ok and exit, nothing outside 0, 1 and 2, no Traceback --------------------------
_SWEEP = []
SWEEP_MAKERS = (v_02a, v_02b, v_02c, v_02d, v_02e, v_02f, v_02g, v_02h, v_02i)


def contract_sweep():
    """The calls rows 03d, 03e and 03f judge: the cached G0 to G7 flow, one refused CO call, and the usage faults of the
    first command form of every script (the matrix of C-DDS-02 in miniature). Built once per run."""
    if _SWEEP:
        return _SWEEP
    ensure("G7")
    calls = list(world().logs["G7"])
    restore("G2")
    calls.append(run_script("CO", ["value", "add", "--handle", "zed", "--text", N("03d"), "--cite", "S-02#L1-2"]))
    for fid, key, st, tail in FORMS:
        if FIRST_FORM[key] != fid:
            continue
        restore(st)
        for mk in SWEEP_MAKERS:
            for _label, argv in mk(fid, key, tail):
                calls.append(run_raw(key, argv))
        shutil_rm(world().absent)
    _SWEEP.extend(calls)
    return _SWEEP


def flow_shape_faults(log):
    """What a flow of calls must look like to prove row 03a: long enough, every script in it, mostly exit 0."""
    f = []
    if len(log) < 30:
        f.append(f"the flow holds only {len(log)} calls")
    miss = sorted(set(SCRIPT) - {o.key for o in log})
    if miss:
        f.append("the flow never calls " + ", ".join(SCRIPT[m] for m in miss))
    if sum(1 for o in log if o.code == 0) < 30:
        f.append("fewer than 30 calls of the flow exited 0")
    return f


def flow_faults(log):
    return [f"flow call {i}: {p}" for i, o in enumerate(log, 1) for p in contract_faults(o)] + flow_shape_faults(log)


@row("C-DDS-03 row 03a")
def test_C_DDS_03_03a_every_answer_of_the_g0_to_g7_flow(F):
    """@claim C-DDS-03 row 03a: every Answer of the G0 to G7 flow is one line, its `exit` equals the process exit, and
    its `ok` equals (exit == 0)."""
    ensure("G7")
    log = world().logs["G7"]
    for i, o in enumerate(log, 1):
        F.add(f"flow call {i}", contract_faults(o), o)
    F.add("flow", flow_shape_faults(log))


@row("C-DDS-03 row 03b")
def test_C_DDS_03_03b_a_refusal_exits_1_with_ok_false(F):
    """@claim C-DDS-03 row 03b: `CO value add --handle zed --text <nonce> --cite S-02#L1-2` after G2 exits 1 with one
    Answer holding `ok` false and `exit` 1, and writes nothing; the twin with the handle `ann` exits 0."""
    restore("G2")
    tail = ["value", "add", "--handle", "zed", "--text", N("03b"), "--cite", "S-02#L1-2"]
    _o, changed = run_refused(F, "an unknown handle", "CO", pre("CO") + tail)
    if changed:
        restore("G2")
    run_twin(F, "the handle ann", "CO", pre("CO") + ["value", "add", "--handle", "ann", "--text", N("03b"),
                                                   "--cite", "S-02#L1-2"], kind="refusal")


def sources_ok_faults(res, want):
    """Row 03c reads the result file, never the Answer: groups.sources.ok must hold `want`."""
    got = group_of(res, "sources").get("ok")
    return [] if got is want else [f"the result file holds groups.sources.ok {got!r}, wanted {str(want).lower()}"]


@row("C-DDS-03 row 03c")
def test_C_DDS_03_03c_a_failing_group_run_writes_its_result(F):
    """@claim C-DDS-03 row 03c: after G1, one byte of `.truth/sources/S-02.txt` changed: `DC --only sources` exits 1
    with `ok` false and `exit` 1, and the result file now holds `groups.sources.ok` false (read from the file, not from
    the Answer); the twin with the byte restored exits 0 and the file holds true."""
    restore("G1")
    F.add("G1", sources_ok_faults(read_result(), True))
    tok = flip_letter(world().r / SOURCE2)
    o = run_raw("DC", pre("DC") + ["--only", "sources"])
    F.add("DC --only sources after a byte of S-02 changed", refusal_faults(o, ""), o)
    F.add("result file after the failing run", sources_ok_faults(read_result(), False), o)
    unflip(tok)
    t = step_call(F, "the twin: the byte restored", "DC", ["--only", "sources"], want=0)
    F.add("result file after the clean run", sources_ok_faults(read_result(), True), t)


def exit_faults(calls):
    """Row 03d: no exit code outside 0, 1, 2 in the sweep; the sweep must be non-empty, reach 0, 1 and 2, and hold
    exit 0 and exit 2 calls of every script."""
    if not calls:
        return ["the sweep is empty, so the row proves nothing"]
    f = []
    odd = sorted({repr(o.code) for o in calls if o.code not in (0, 1, 2)})
    if odd:
        f.append("exit codes outside 0, 1 and 2 appeared: " + ", ".join(odd))
    seen = {o.code for o in calls}
    for want in (0, 1, 2):
        if want not in seen:
            f.append(f"no call of the sweep exited {want}, so the row proves nothing about it")
    for key in SCRIPT:
        codes = {o.code for o in calls if o.key == key}
        if not (0 in codes and 2 in codes):
            f.append(f"{SCRIPT[key]}: the sweep saw the exit codes {sorted(map(str, codes))}, wanted both 0 and 2")
    return f


def trace_faults(calls):
    """Row 03e: no Traceback on stdout or stderr of any call of the sweep; the sweep must hold at least 100 calls
    and reach every script with exit 0 or 1."""
    f = []
    bad = [o.brief() for o in calls if "Traceback" in o.out or "Traceback" in o.err]
    if bad:
        f.append("Traceback appeared in " + "; ".join(bad[:3]))
    if len(calls) < 100:
        f.append(f"the sweep holds only {len(calls)} calls")
    for key in SCRIPT:
        if not any(o.key == key and o.code in (0, 1) for o in calls):
            f.append(f"{SCRIPT[key]} never answered with exit 0 or 1, so it cannot print a Traceback here")
    return f


def exit2_faults(calls):
    """Row 03f: each call of the sweep that exits 2 is the usage triple's stream half: empty stdout, exactly one
    non-blank stderr line, no Traceback and no "can't open file"; the sweep must hold at least one exit-2 call."""
    twos = [o for o in calls if o.code == 2]
    if not twos:
        return ["the sweep holds no call that exits 2, so the row proves nothing about the usage stream"]
    f = []
    for o in twos:
        bad = []
        if o.out != "":
            bad.append("stdout not empty")
        lines = err_lines(o.err)
        if len(lines) != 1:
            bad.append(f"stderr holds {len(lines)} lines, wanted exactly 1")
        elif not lines[0].strip():
            bad.append("the stderr line is blank")
        if "Traceback" in o.out or "Traceback" in o.err:
            bad.append("a Traceback")
        if "can't open file" in o.out or "can't open file" in o.err:
            bad.append("the script file cannot be opened")
        if bad:
            f.append(o.brief() + ": " + "; ".join(bad))
    return f


@row("C-DDS-03 row 03d")
def test_C_DDS_03_03d_no_exit_code_outside_0_1_2(F):
    """@claim C-DDS-03 row 03d: no call of the contract sweep (the G0 to G7 flow, one refused CO call, and the usage
    faults of the first form of every script) exits outside 0, 1 and 2; the sweep itself must be non-empty and hold
    exit 0 and exit 2 calls of every script."""
    F.add("exit codes", exit_faults(contract_sweep()))


@row("C-DDS-03 row 03e")
def test_C_DDS_03_03e_no_traceback_anywhere(F):
    """@claim C-DDS-03 row 03e: no stdout or stderr of any call of the contract sweep (the same calls as row 03d) holds
    `Traceback`; the sweep itself must hold at least 100 calls and reach every script with exit 0 or 1."""
    F.add("Traceback", trace_faults(contract_sweep()))


@row("C-DDS-03 row 03f")
def test_C_DDS_03_03f_exit_2_is_the_usage_triple(F):
    """@claim C-DDS-03 row 03f: every call of the contract sweep that exits 2 has empty stdout, exactly one non-blank
    stderr line, no `Traceback` and no `can't open file`; the sweep holds at least one exit-2 call."""
    F.add("exit 2 calls", exit2_faults(contract_sweep()))


# ---- row 04: the step gates -------------------------------------------------------------------------------------------
# The step each gate row expects the stderr line to name (phase-table names; claims 0.6).
GATE_STEP = {
    "04a": "intake", "04b": "intake", "04d": "intake", "04e": "intake", "04f": "people", "04g": "people",
    "04h": "revision rounds", "04i": "ready", "04j": "stakeholder review", "04l": "people",
    "04n": "intake", "04o": "people", "04q": "intake", "04r": "intake",
}


@state("G0e", "G0")
def _g0e(b):
    """An empty index file and a `DC --only sources` that exits 0 (row 04b)."""
    b.put(INDEX_PATH, "")
    b.call("DC", ["--only", "sources"])


@state("G3k", "G3")
def _g3k(b):
    """G3 plus an open conflict between CON-ann-01 and CON-bob-01 (row 04k)."""
    b.call("CO", conflict_add_tail(kind="concern", entries=("CON-ann-01", "CON-bob-01"), tag="cfl04k"))


def value_call(tag):
    return pre("CO") + ["value", "add", "--handle", "ann", "--text", N(tag), "--cite", "S-02#L1-2"]


@row("C-DDS-04 row 04a")
def test_C_DDS_04_04a_open_before_intake(F):
    """@claim C-DDS-04 row 04a: at G0 `CO open` gives the usage triple with a stderr line naming intake, and no
    docs/decisions folder appears; the twin (at G1) exits 0."""
    restore("G0")
    o, _changed = run_bad(F, "CO open at G0", "CO", pre("CO") + ["open"], step=GATE_STEP["04a"])
    F.need("04a", not (world().r / "docs" / "decisions").exists(), "a docs/decisions folder appeared", o)
    restore("G1")
    run_twin(F, "CO open at G1", "CO", pre("CO") + ["open"], kind="refusal")


@row("C-DDS-04 row 04b")
def test_C_DDS_04_04b_an_empty_index_never_closes_intake(F):
    """@claim C-DDS-04 row 04b: at G0 with an empty index file and a `DC --only sources` that exits 0 (the result file
    reads sources ok), `CO open` still gives the usage triple naming intake; the twin (at G1) exits 0."""
    restore("G0e")
    idx = world().r / INDEX_PATH
    F.need("G0e", idx.is_file() and idx.stat().st_size == 0, "the index is not an empty file")
    F.need("G0e", group_of(read_result(), "sources").get("ok") is True,
           "the result file does not hold groups.sources.ok true, so the row would test a missing result, not an empty index")
    run_bad(F, "CO open with an empty index", "CO", pre("CO") + ["open"], step=GATE_STEP["04b"])
    restore("G1")
    run_twin(F, "CO open at G1", "CO", pre("CO") + ["open"], kind="refusal")


OPEN_FILES = (".truth/design-cos/acme-people.md", "docs/decisions/acme-cos-index.jsonl")


def open_faults(o, wrote, exists):
    """Row 04c: `CO open` at G1 exits 0, writes something, and leaves the people file and the cos index behind."""
    f = step_faults(o, 0)
    if not wrote:
        f.append("CO open wrote nothing")
    for rel in OPEN_FILES:
        if not exists.get(rel):
            f.append(f"{rel} does not exist after CO open")
    return f


@row("C-DDS-04 row 04c")
def test_C_DDS_04_04c_open_after_intake(F):
    """@claim C-DDS-04 row 04c: at G1 `CO open` exits 0, and it writes the people file and the cos index."""
    restore("G1")
    before = snapshot(world().r)
    o = run_script("CO", ["open"])
    after = snapshot(world().r)
    F.add("CO open at G1", open_faults(o, before != after, {rel: (world().r / rel).is_file() for rel in OPEN_FILES}), o)


@row("C-DDS-04 row 04d")
def test_C_DDS_04_04d_a_changed_source_byte_closes_the_gate(F):
    """@claim C-DDS-04 row 04d: after G2, one byte of S-02's captured file changed: `CO value add --handle ann --text
    <nonce> --cite S-02#L1-2` gives the usage triple naming intake; `DC --only sources` then exits 1 with the finding
    `hash_mismatch` naming S-02; with the byte restored and DC rerun (exit 0) the same call exits 0."""
    restore("G2")
    call = value_call("04d")
    tok = flip_letter(world().r / SOURCE2)
    run_bad(F, "CO value add after a byte of S-02 changed", "CO", call, step=GATE_STEP["04d"])
    step_call(F, "DC --only sources after the byte change", "DC", ["--only", "sources"], want=1,
              findings=[("hash_mismatch", ("S-02",))])
    unflip(tok)
    step_call(F, "DC --only sources after the byte is restored", "DC", ["--only", "sources"], want=0)
    run_twin(F, "the same CO call after the rerun", "CO", call, kind="refusal")


@row("C-DDS-04 row 04e")
def test_C_DDS_04_04e_a_forged_result_closes_the_gate(F):
    """@claim C-DDS-04 row 04e: after G2, the result file's sources fingerprint replaced by 64 zeros, and then `ok` set
    false, each give the usage triple naming intake for the call of row 04d; the untouched file lets it exit 0."""
    restore("G2")
    p = world().r / RESULT_PATH
    orig = p.read_bytes()
    call = value_call("04e")
    forged = (("the sources fingerprint replaced by 64 zeros", lambda d: d["groups"]["sources"].__setitem__("fingerprint", "0" * 64)),
              ("the sources ok set false", lambda d: d["groups"]["sources"].__setitem__("ok", False)))
    for label, mutate in forged:
        try:
            edit_result(mutate)
        except (KeyError, TypeError, ValueError, OSError) as e:
            F.add(label, [f"the result file cannot be edited as the claim says: {e!r}"])
            p.write_bytes(orig)
            continue
        run_bad(F, "CO value add with " + label, "CO", call, step=GATE_STEP["04e"])
        p.write_bytes(orig)
    run_twin(F, "the untouched result file", "CO", call, kind="refusal")


@row("C-DDS-04 row 04f")
def test_C_DDS_04_04f_start_needs_the_register_run(F):
    """@claim C-DDS-04 row 04f: at G1 plus `CO open`, with no `DC --only register` ever run, `RO start --drafter-model
    m1` gives the usage triple naming people; the twin (at G2, whose register ran) exits 0."""
    call = pre("RO") + ["start", "--drafter-model", "m1"]
    restore("G1o")
    run_bad(F, "RO start before any register run", "RO", call, step=GATE_STEP["04f"])
    restore("G2")
    run_twin(F, "RO start at G2", "RO", call, kind="refusal")


@row("C-DDS-04 row 04g")
def test_C_DDS_04_04g_an_edited_design_doc_makes_the_register_stale(F):
    """@claim C-DDS-04 row 04g: at G3, one byte of the `Why this one:` line changed (the design doc sits in the register
    read set): `RO start --drafter-model m1 --cause S-04#L1-2` gives the usage triple, and after `DC --only register`
    (exit 0) it exits 0."""
    restore("G3")
    call = pre("RO") + ["start", "--drafter-model", "m1", "--cause", "S-04#L1-2"]
    flip_letter(world().r / DESIGN_PATH, "Why this one: ")
    run_bad(F, "RO start after the design doc changed", "RO", call, step=GATE_STEP["04g"])
    step_call(F, "DC --only register after the edit", "DC", ["--only", "register"], want=0)
    run_twin(F, "RO start after the register run", "RO", call, kind="refusal")


@row("C-DDS-04 row 04h")
def test_C_DDS_04_04h_round_commands_need_a_started_round(F):
    """@claim C-DDS-04 row 04h: at G3, `RO answer`, `call`, `grade`, `stop-check` and `page init` with no round file each
    give the usage triple naming revision rounds; each has a twin in a state with a round."""
    cases = [
        ("answer", ["answer", "--round", "1", "--question", "Q-r01-01", "--kind", "answer", "--text", N("04h-a", 14)], "G3q"),
        ("call", ["call", "--round", "1", "--role", "grader", "--model", "m3", "--input", "A-r01-01", "--input", "E-X-01"], "G3a"),
        ("grade", ["grade", "--round", "1", "--question", "Q-r01-01", "--answer", "A-r01-01", "--grade", "match",
                   "--call", "1:1", "--support", "L1-2"], "G3c"),
        ("stop-check", ["stop-check"], "G3s"),
        ("page init", ["page", "init"], "G3s"),
    ]
    for label, tail, twin_state in cases:
        with case(F, "RO " + label):
            restore("G3")
            run_bad(F, f"RO {label} with no round file", "RO", pre("RO") + tail, step=GATE_STEP["04h"])
            F.need(label, not (world().r / ROUND1_PATH).exists(), "a round file appeared")
            restore(twin_state)
            run_twin(F, f"RO {label} with a round", "RO", pre("RO") + tail)


@row("C-DDS-04 row 04i")
def test_C_DDS_04_04i_release_needs_the_ready_mark(F):
    """@claim C-DDS-04 row 04i: at G4 stopped before `RO ready`, `RV release` gives the usage triple naming ready; the
    twin (after `RO ready`, at G4) exits 0."""
    call = pre("RV") + ["release"]
    restore("G4pre")
    run_bad(F, "RV release before RO ready", "RV", call, step=GATE_STEP["04i"])
    F.need("04i", not (world().r / REVIEW_DIR).exists(), "a packet folder appeared")
    restore("G4")
    run_twin(F, "RV release after RO ready", "RV", call, kind="refusal")


@row("C-DDS-04 row 04j")
def test_C_DDS_04_04j_sign_off_commands_need_a_packet(F):
    """@claim C-DDS-04 row 04j: at G4 complete, with no packet, `RV record`, `decide` (act defend, and act withdraw, the
    tested form of a withdrawal), the literal `RV withdraw`, `reopen-scan` and `DC --signoff` each give the usage triple
    naming stakeholder review; each but the literal withdraw has a twin in a state with a packet."""
    why = N("04j")
    cases = [
        ("RV", "record", record_tail("ann", "yes", "S-02"), "G5"),
        ("RV", "decide --act defend", ["decide", "--element", "E-X-01", "--act", "defend", "--reason-text", why,
                                        "--cite", "S-01#L9-10"], "G5n"),
        ("RV", "decide --act withdraw", ["decide", "--element", "E-X-01", "--act", "withdraw", "--reason-text", why,
                                         "--cite", "S-01#L9-10"], "G5n"),
        ("RV", "withdraw", ["withdraw", "--element", "E-X-01", "--reason-text", why, "--cite", "S-01#L9-10"], None),
        ("RV", "reopen-scan", ["reopen-scan"], "G5"),
        ("DC", "--signoff", ["--signoff"], "G6b"),
    ]
    for key, label, tail, twin_state in cases:
        with case(F, label):
            restore("G4")
            run_bad(F, f"{SCRIPT[key]} {label} with no packet", key, pre(key) + tail, step=GATE_STEP["04j"])
            F.need(label, not (world().r / REVIEW_DIR).exists(), "a packet folder appeared")
            if twin_state is not None:
                restore(twin_state)
                run_twin(F, f"{SCRIPT[key]} {label} with a packet", key, pre(key) + tail)


@row("C-DDS-04 row 04k")
def test_C_DDS_04_04k_start_passes_an_open_conflict_and_ready_refuses(F):
    """@claim C-DDS-04 row 04k: at G3 plus an open CFL-01 between CON-ann-01 and CON-bob-01, `DC --only register` exits
    1 with `conflict_open`, `RO start --drafter-model m1 --cause S-04#L1-2` exits 0, and after the G4 question, answer,
    call, grade and a full DC, `RO ready --round 1` exits 1 and writes no mark; the twin (at G4pre) exits 0."""
    restore("G3k")
    step_call(F, "DC --only register with an open conflict", "DC", ["--only", "register"], want=1,
              findings=[("conflict_open", ())])
    step_call(F, "RO start with an open conflict", "RO", ["start", "--drafter-model", "m1", "--cause", "S-04#L1-2"])
    step_call(F, "RO question add", "RO", ["question", "add", "--round", "1", "--element", "E-X-01", "--kind", "restate",
                                           "--text", N("04k-q")])
    step_call(F, "RO answer", "RO", ["answer", "--round", "1", "--question", "Q-r01-01", "--kind", "answer",
                                     "--text", N("04k-a", 14)])
    o = step_call(F, "RO call", "RO", ["call", "--round", "1", "--role", "grader", "--model", "m3", "--input", "A-r01-01",
                                       "--input", "E-X-01"])
    F.need("04k", (o.ans or {}).get("call") == "1:1", "the grader call Answer does not say call 1:1", o)
    step_call(F, "RO grade", "RO", ["grade", "--round", "1", "--question", "Q-r01-01", "--answer", "A-r01-01", "--grade",
                                    "match", "--call", "1:1", "--support", "L1-2"])
    full = run_script("DC", [])  # the exit stays unread: the register still fails on conflict_open
    F.add("full DC", contract_faults(full), full)
    ready = pre("RO") + ["ready", "--round", "1"]
    o, _changed = run_refused(F, "RO ready with an open conflict", "RO", ready)
    F.need("04k", not (world().r / MARK_PATH).exists(), "a ready mark exists", o)
    restore("G4pre")
    run_twin(F, "RO ready with no open conflict (G4pre)", "RO", ready, kind="refusal")


@row("C-DDS-04 row 04l")
def test_C_DDS_04_04l_start_refuses_a_register_missing_its_dimension(F):
    """@claim C-DDS-04 row 04l: at G2d (G2 with two concerns per stakeholder and no DIM line), `DC --only register` exits
    1 with `dimensions_missing`, `RO start --drafter-model m1` gives the usage triple naming people, and after `CO dim
    add --object o --property p` and a register run that exits 0, the same `RO start` exits 0. The waived path, from
    G2d again: `CO dim waive --reason-text <nonce> --cite S-01#L9-10` exits 0 and writes a `waived:` line, a register
    run exits 0 (spec lines 371 to 373: a waived line clears dimensions_missing), and the `RO start` twin exits 0."""
    restore("G2d")
    start = pre("RO") + ["start", "--drafter-model", "m1"]
    step_call(F, "DC --only register without a dimension line", "DC", ["--only", "register"], want=1,
              findings=[("dimensions_missing", ())])
    run_bad(F, "RO start with dimensions_missing", "RO", start, step=GATE_STEP["04l"])
    step_call(F, "CO dim add", "CO", ["dim", "add", "--object", "o", "--property", "p"], want=0)
    step_call(F, "DC --only register after the dimension", "DC", ["--only", "register"], want=0)
    run_twin(F, "RO start after the dimension", "RO", start, kind="refusal")
    restore("G2d")
    step_call(F, "CO dim waive", "CO", ["dim", "waive", "--reason-text", N("04l-waive"), "--cite", "S-01#L9-10"],
              want=0)
    step_call(F, "DC --only register after the waiver", "DC", ["--only", "register"], want=0)
    run_twin(F, "RO start after the waiver", "RO", start, kind="refusal")


@row("C-DDS-04 row 04m")
def test_C_DDS_04_04m_config_comes_before_the_gate_and_staleness_after_it(F):
    """@claim C-DDS-04 row 04m: (a) at G3 with the result file deleted and `color = "x"` added to the config, `CO value add
    --handle ann --text <nonce> --cite S-02#L1-2` gives the usage triple with a stderr line holding design-docs.toml and
    not intake; (b) after G4, one byte of the design doc changed, `RV release` exits 1 naming `group_stale` and writes no
    packet. Part (b) expects an exit-1 finding, not a usage triple, and the spec says so: spec lines 552 to 561 (R-DDS-33)
    make `release` exit 1 and write no new file when a design doc changed after ready, and one stale fingerprint exits
    1 with `group_stale`. Each part has a twin that passes."""
    call = value_call("04m")
    with case(F, "04m (a)"):
        restore("G3")
        r = world().r
        (r / RESULT_PATH).unlink()
        cfg = r / CONFIG_PATH
        orig = cfg.read_bytes()
        cfg.write_bytes(b'color = "x"\n' + orig)
        run_bad(F, "(a) a bad config and no result file", "CO", call, needs=(r"design-docs\.toml",),
                forbids=(r"\bintake\b",))
        cfg.write_bytes(orig)
        run_bad(F, "(a) the config fixed, still no result file", "CO", call, step="intake")
        step_call(F, "(a) DC --only sources", "DC", ["--only", "sources"], want=0)
        run_twin(F, "(a) the same call once the gate opened", "CO", call, kind="refusal")
    with case(F, "04m (b)"):
        restore("G4")
        r = world().r
        tok = flip_letter(r / DESIGN_PATH, "Why this one: ")
        release = pre("RV") + ["release"]
        o, _changed = run_refused(F, "(b) RV release after a design doc byte changed", "RV", release)
        F.need("(b)", answer_names(o.ans, "group_stale"), "the Answer does not name group_stale", o)
        F.need("(b)", not (r / REVIEW_DIR).exists(), "a packet folder appeared", o)
        unflip(tok)
        run_twin(F, "(b) RV release once the byte is restored", "RV", release, kind="refusal")


@row("C-DDS-04 row 04n")
def test_C_DDS_04_04n_a_source_byte_stales_intake_and_not_register(F):
    """@claim C-DDS-04 row 04n: at G3, one byte of S-02's captured file changed: `DC --only register` exits 0 (the
    register read set holds no captured source byte), and `RO start --drafter-model m1 --cause S-04#L1-2` gives the usage
    triple naming intake. With the byte restored, `DC --only sources` exits 0 and the same `RO start` exits 0 (its
    twin)."""
    restore("G3")
    start = pre("RO") + ["start", "--drafter-model", "m1", "--cause", "S-04#L1-2"]
    tok = flip_letter(world().r / SOURCE2)
    step_call(F, "DC --only register after the source byte changed", "DC", ["--only", "register"], want=0)
    run_bad(F, "RO start after the source byte changed", "RO", start, step=GATE_STEP["04n"])
    unflip(tok)
    step_call(F, "DC --only sources after the byte is restored", "DC", ["--only", "sources"], want=0)
    run_twin(F, "RO start after the byte is restored", "RO", start, kind="refusal")


@row("C-DDS-04 row 04o")
def test_C_DDS_04_04o_a_co_write_stales_the_register(F):
    """@claim C-DDS-04 row 04o: at G2, `CO value add --handle ann --text <nonce> --cite S-02#L1-2` exits 0 and writes the
    people file, which the register read set holds, so `RO start --drafter-model m1` gives the usage triple naming
    people; after `DC --only register` (exit 0) the same `RO start` exits 0 (its twin)."""
    restore("G2")
    start = pre("RO") + ["start", "--drafter-model", "m1"]
    step_call(F, "CO value add at G2", "CO", ["value", "add", "--handle", "ann", "--text", N("04o"), "--cite", "S-02#L1-2"],
              want=0)
    run_bad(F, "RO start after the CO write", "RO", start, step=GATE_STEP["04o"])
    step_call(F, "DC --only register after the CO write", "DC", ["--only", "register"], want=0)
    run_twin(F, "RO start after the register run", "RO", start, kind="refusal")


@row("C-DDS-04 row 04p")
def test_C_DDS_04_04p_ready_is_gated_on_steps_one_and_two(F):
    """@claim C-DDS-04 row 04p: at G4pre, one byte of S-02's captured file changed: `RO ready --round 1` gives the usage
    triple naming intake. With the byte restored and `DC --only sources` (exit 0), one byte of the `Why this one:` line
    of the design doc changed gives `RO ready --round 1` the usage triple naming people. With that byte restored and
    `DC --only register` (exit 0), the G4pre twin, `RO ready --round 1`, exits 0."""
    restore("G4pre")
    ready = pre("RO") + ["ready", "--round", "1"]
    tok = flip_letter(world().r / SOURCE2)
    run_bad(F, "RO ready after the source byte changed", "RO", ready, step="intake")
    unflip(tok)
    step_call(F, "DC --only sources after the source byte is restored", "DC", ["--only", "sources"], want=0)
    tok = flip_letter(world().r / DESIGN_PATH, "Why this one: ")
    run_bad(F, "RO ready after the design doc changed", "RO", ready, step="people")
    unflip(tok)
    step_call(F, "DC --only register after the design doc is restored", "DC", ["--only", "register"], want=0)
    run_twin(F, "RO ready at G4pre", "RO", ready, kind="refusal")


@row("C-DDS-04 row 04q")
def test_C_DDS_04_04q_a_corrupt_or_foreign_result_file_closes_the_gate(F):
    """@claim C-DDS-04 row 04q: at G2, the result file replaced by bytes that are not JSON, and then by a JSON file of
    schema `truth-design-check/0`, each gives `CO value add --handle ann --text <nonce> --cite S-02#L1-2` the usage
    triple naming intake. Each variant starts from a restored G2; with the original bytes back, the same call exits 0
    (its twin)."""
    restore("G2")
    p = world().r / RESULT_PATH
    orig = p.read_bytes()
    tail = ["value", "add", "--handle", "ann", "--text", N("04q"), "--cite", "S-02#L1-2"]
    variants = (
        ("bytes that are not JSON", b"{not json\n"),
        ("a JSON file of schema truth-design-check/0",
         json.dumps({"schema": "truth-design-check/0", "at": "2026-11-24T00:00:00Z", "groups": {}}).encode()),
    )
    for label, data in variants:
        restore("G2")
        p.write_bytes(data)
        run_bad(F, f"CO value add with {label}", "CO", pre("CO") + tail, step=GATE_STEP["04q"])
        p.write_bytes(orig)
        run_twin(F, f"CO value add with the original result file ({label} variant)", "CO", pre("CO") + tail,
                 kind="refusal")


@row("C-DDS-04 row 04r")
def test_C_DDS_04_04r_another_slugs_result_file_does_not_close_the_gate(F):
    """@claim C-DDS-04 row 04r: at G2, the result file copied to `.truth/design-checks/beta.json` and the own file
    `acme.json` deleted: `CO value add --handle ann --text <nonce> --cite S-02#L1-2` gives the usage triple naming
    intake. After `DC --only sources` (slug acme, exit 0) writes acme.json, the same call exits 0 (its twin)."""
    restore("G2")
    own = world().r / RESULT_PATH
    shutil.copy2(own, own.with_name(f"{OTHER}.json"))
    own.unlink()
    tail = ["value", "add", "--handle", "ann", "--text", N("04r"), "--cite", "S-02#L1-2"]
    run_bad(F, "CO value add with only another slug's result file", "CO", pre("CO") + tail, step=GATE_STEP["04r"])
    step_call(F, "DC --only sources (slug acme) after the gate closed", "DC", ["--only", "sources"], want=0)
    F.need("04r", own.is_file(), "the own result file acme.json was not written by the sources run")
    run_twin(F, "CO value add once acme's result file holds sources ok", "CO", pre("CO") + tail, kind="refusal")


# ---- row 61: ten closed lists --------------------------------------------------------------------------------------
# Typed from the spec's command forms: row -> (flag, the listed words, an off-list word, the listed word of the twin).
CLOSED = {
    "61a": ("SP add --kind", ["mcp", "system", "transcript", "session"], "memo", "session"),
    "61b": ("RO call --role", ["reader", "drafter", "grader", "conflict-reader", "case-writer", "other"], "judge", "other"),
    "61c": ("CO value add --status", ["proposed", "confirmed"], "maybe", "proposed"),
    "61d": ("CO conflict add --kind", ["value", "concern", "intent", "source"], "other", "value"),
    "61e": ("CO conflict act --act", ["value-wins", "new-intent", "send", "park"], "drop", "send"),
    "61f": ("RO answer --kind", ["answer", "redirect"], "note", "answer"),
    "61g": ("RO grade --grade", ["match", "partial", "miss"], "good", "match"),
    "61h": ("RV record --verdict", ["yes", "no"], "maybe", "yes"),
    "61i": ("RV decide --act", ["revise", "defend", "withdraw"], "drop", "defend"),
    "61j": ("RO question add --kind", ["restate", "predict", "break"], "quiz", "restate"),
}


def closed_row(F, rid, key, state_name, make, every_word=False):
    """The off-list call gets the usage triple; the same call with the listed word exits other than 2.
    every_word: the twin also runs once for each other listed word, each from a freshly restored state (the claim's
    predicate says the flag accepts those words, and a listed value refused breaks it). Every row also runs the listed
    word with its first letter capitalized, and the empty word, each from a freshly restored state: the lists are exact,
    case-sensitive matches, so both are off-list and get the usage triple."""
    flag, words, bad, good = CLOSED[rid]
    restore(state_name)
    _o, changed = run_bad(F, f"{flag} {bad}", key, pre(key) + make(bad))
    if changed:
        restore(state_name)
    run_twin(F, f"{flag} {good}", key, pre(key) + make(good))
    if every_word:
        for w in words:
            if w != good:
                restore(state_name)
                run_twin(F, f"{flag} {w}", key, pre(key) + make(w))
    for variant in (good[:1].upper() + good[1:], ""):
        restore(state_name)
        _o, changed = run_bad(F, f"{flag} {variant!r}", key, pre(key) + make(variant))
        if changed:
            restore(state_name)


@row("C-DDS-61 row 61a")
def test_C_DDS_61_61a_source_kind(F):
    """@claim C-DDS-61 row 61a: at G1 with the S-05 file written first, `SP add --id S-05 --kind memo --locator
    session:ann-01 --file .truth/sources/S-05.md --model m1` gives the usage triple; the twin has `--kind session`."""
    closed_row(F, "61a", "SP", "G1f5", lambda v: ["add", "--id", "S-05", "--kind", v, "--locator", "session:ann-01",
                                                  "--file", ".truth/sources/S-05.md", "--model", "m1"])


@row("C-DDS-61 row 61b")
def test_C_DDS_61_61b_call_role(F):
    """@claim C-DDS-61 row 61b: at G3 and `RO start`, `RO call --round 1 --role judge --model m3 --input E-X-01` gives the
    usage triple; the twin has `--role other`, and each other listed word exits other than 2 too."""
    closed_row(F, "61b", "RO", "G3s",
               lambda v: ["call", "--round", "1", "--role", v, "--model", "m3", "--input", "E-X-01"], every_word=True)


@row("C-DDS-61 row 61c")
def test_C_DDS_61_61c_value_status(F):
    """@claim C-DDS-61 row 61c: at G2, `CO value add --handle bob --text <nonce> --cite S-03#L1-2 --status maybe` gives
    the usage triple; the twin has `--status proposed`, and each other listed word exits other than 2 too."""
    closed_row(F, "61c", "CO", "G2",
               lambda v: ["value", "add", "--handle", "bob", "--text", N("61c"), "--cite", "S-03#L1-2", "--status", v],
               every_word=True)


@row("C-DDS-61 row 61d")
def test_C_DDS_61_61d_conflict_kind(F):
    """@claim C-DDS-61 row 61d: at G2, `CO conflict add --kind other --entries VAL-ann-01,VAL-bob-01 --protects
    "VAL-ann-01=<nonce>;VAL-bob-01=<nonce>" --title t` gives the usage triple; the twin has `--kind value`."""
    closed_row(F, "61d", "CO", "G2", lambda v: conflict_add_tail(kind=v))


@row("C-DDS-61 row 61e")
def test_C_DDS_61_61e_conflict_act(F):
    """@claim C-DDS-61 row 61e: at G2 with an open CFL-01 (the twin of row 61d), `CO conflict act --id CFL-01 --act drop
    --reason-text <nonce> --cite S-01#L7-8` gives the usage triple; the twin has `--act send`, and each other listed
    word exits other than 2 too."""
    closed_row(F, "61e", "CO", "G2cf",
               lambda v: ["conflict", "act", "--id", "CFL-01", "--act", v, "--reason-text", N("61e"), "--cite", "S-01#L7-8"],
               every_word=True)


@row("C-DDS-61 row 61f")
def test_C_DDS_61_61f_answer_kind(F):
    """@claim C-DDS-61 row 61f: at G3 and `RO start`, then `RO question add` (Q-r01-01), `RO answer --round 1 --question
    Q-r01-01 --kind note --text <nonce>` gives the usage triple; the twin has `--kind answer`."""
    closed_row(F, "61f", "RO", "G3q", lambda v: ["answer", "--round", "1", "--question", "Q-r01-01", "--kind", v,
                                                 "--text", N("61f", 14)])


@row("C-DDS-61 row 61g")
def test_C_DDS_61_61g_grade(F):
    """@claim C-DDS-61 row 61g: at the state of row 61f plus the answer (A-r01-01) and the grader call `1:1`, `RO grade
    --round 1 --question Q-r01-01 --answer A-r01-01 --grade good --call 1:1 --support L1-2` gives the usage triple; the
    twin has `--grade match`, and each other listed word exits other than 2 too."""
    closed_row(F, "61g", "RO", "G3c",
               lambda v: ["grade", "--round", "1", "--question", "Q-r01-01", "--answer", "A-r01-01", "--grade", v,
                          "--call", "1:1", "--support", "L1-2"], every_word=True)


@row("C-DDS-61 row 61h")
def test_C_DDS_61_61h_verdict(F):
    """@claim C-DDS-61 row 61h: at G5, `RV record --packet P-acme-01 --element E-X-01 --handle ann --verdict maybe --cite
    S-02#L5-6` gives the usage triple; the twin has `--verdict yes`, and each other listed word exits other than 2 too."""
    closed_row(F, "61h", "RV", "G5",
               lambda v: ["record", "--packet", "P-acme-01", "--element", "E-X-01", "--handle", "ann", "--verdict", v,
                          "--cite", "S-02#L5-6"], every_word=True)


@row("C-DDS-61 row 61i")
def test_C_DDS_61_61i_decide_act(F):
    """@claim C-DDS-61 row 61i: at G5 and ann's `no`, `RV decide --element E-X-01 --act drop --reason-text <nonce> --cite
    S-01#L9-10` gives the usage triple; the twin has `--act defend`, and each other listed word exits other than 2 too."""
    closed_row(F, "61i", "RV", "G5n",
               lambda v: ["decide", "--element", "E-X-01", "--act", v, "--reason-text", N("61i"), "--cite", "S-01#L9-10"],
               every_word=True)


@row("C-DDS-61 row 61j")
def test_C_DDS_61_61j_question_kind(F):
    """@claim C-DDS-61 row 61j: at G3 and `RO start`, `RO question add --round 1 --element E-X-01 --kind quiz --text
    <nonce>` gives the usage triple; the twin has `--kind restate`."""
    closed_row(F, "61j", "RO", "G3s", lambda v: ["question", "add", "--round", "1", "--element", "E-X-01", "--kind", v,
                                                 "--text", N("61j")])


# The call of each of the ten flags again, one word `v` at a time: (script, state, the tail for the word v). The words
# of row 61k come from CLOSED; the shapes repeat those of rows 61a to 61j.
CLOSED_CALL = {
    "61a": ("SP", "G1f5", lambda v: ["add", "--id", "S-05", "--kind", v, "--locator", "session:ann-01",
                                     "--file", ".truth/sources/S-05.md", "--model", "m1"]),
    "61b": ("RO", "G3s", lambda v: ["call", "--round", "1", "--role", v, "--model", "m3", "--input", "E-X-01"]),
    "61c": ("CO", "G2", lambda v: ["value", "add", "--handle", "bob", "--text", N("61k-c"), "--cite", "S-03#L1-2",
                                   "--status", v]),
    "61d": ("CO", "G2", lambda v: conflict_add_tail(kind=v)),
    "61e": ("CO", "G2cf", lambda v: ["conflict", "act", "--id", "CFL-01", "--act", v, "--reason-text", N("61k-e"),
                                     "--cite", "S-01#L7-8"]),
    "61f": ("RO", "G3q", lambda v: ["answer", "--round", "1", "--question", "Q-r01-01", "--kind", v,
                                    "--text", N("61k-f", 14)]),
    "61g": ("RO", "G3c", lambda v: ["grade", "--round", "1", "--question", "Q-r01-01", "--answer", "A-r01-01",
                                    "--grade", v, "--call", "1:1", "--support", "L1-2"]),
    "61h": ("RV", "G5", lambda v: ["record", "--packet", "P-acme-01", "--element", "E-X-01", "--handle", "ann",
                                   "--verdict", v, "--cite", "S-02#L5-6"]),
    "61i": ("RV", "G5n", lambda v: ["decide", "--element", "E-X-01", "--act", v, "--reason-text", N("61k-i"),
                                    "--cite", "S-01#L9-10"]),
    "61j": ("RO", "G3s", lambda v: ["question", "add", "--round", "1", "--element", "E-X-01", "--kind", v,
                                    "--text", N("61k-j")]),
}


def padded_words(good):
    """The listed word with one space before it and with one space after it: neither is a listed word (exact match)."""
    return [" " + good, good + " "]


@row("C-DDS-61 row 61k")
def test_C_DDS_61_61k_padded_listed_word_is_off_list(F):
    """@claim C-DDS-61 row 61k: for each of the ten closed-list flags, the twin's listed word with one leading space and,
    separately, with one trailing space gives the usage triple and writes nothing, each from a freshly restored state;
    the same call with the bare listed word exits other than 2 with one JSON line."""
    for rid, (key, state_name, make) in CLOSED_CALL.items():
        flag, _words, _bad, good = CLOSED[rid]
        for padded in padded_words(good):
            restore(state_name)
            _o, changed = run_bad(F, f"{rid} {flag} {padded!r}", key, pre(key) + make(padded))
            if changed:
                restore(state_name)
        restore(state_name)
        run_twin(F, f"{rid} {flag} {good}", key, pre(key) + make(good))


# ---- the oracle self-tests: the judges of this file read the planted faults of the fixtures red --------------------
# Each fixture (fixtures/known-bad/<claim id>.cli.json) holds, per row, a green outcome that must read green and planted
# outcomes that must read red for the named reason, plus one planted outcome per clause of the claim's Violation line.
# The fixture names a judge; the judges live in this file. These tests run the judges on synthetic data: they call no
# script, they stand in for no row, and they read green today by design.
LOOSE_ID = re.compile(r"\bC-[A-Za-z0-9]+-[A-Za-z0-9]+\b")


def fx_load(cid):
    p = FIXDIR / f"{cid}.cli.json"
    if not p.is_file():
        raise AssertionError(f"the fixture {p.name} does not exist in fixtures/known-bad/")
    raw = p.read_text(encoding="utf-8")
    try:
        d = json.loads(raw)
    except ValueError as e:
        raise AssertionError(f"the fixture {p.name} is not JSON: {e}")
    if not isinstance(d, dict):
        raise AssertionError(f"the fixture {p.name} is not one JSON object")
    return d, raw


def fx_obs(d, key="CO"):
    return Obs(["fixture"], d.get("code", 0), d.get("out", ""), d.get("err", ""), key)


def fx_diff(d):
    return "a planted file appeared" if d.get("changed") else ""


def fx_calls(n, codes=(0,), plant=None, skip=None):
    """n well-formed calls cycling over the five scripts and over the exit codes; `plant` replaces one of them."""
    keys = [k for k in SCRIPT if k != skip]
    out = []
    for i in range(n):
        k, code = keys[i % len(keys)], codes[(i // len(keys)) % len(codes)]
        if code == 2:
            out.append(Obs(["fixture"], 2, "", "usage: one reason\n", k))
        else:
            out.append(Obs(["fixture"], code, json.dumps({"ok": code == 0, "exit": code}) + "\n", "", k))
    if plant:
        at = plant.get("at", 0)
        out[at] = Obs(["fixture"], plant["code"], plant.get("out", ""), plant.get("err", ""), out[at].key)
    return out


def fx_judge(d):
    """The faults the judges of this file report for one fixture outcome; the outcome's `judge` names the judge."""
    j, a = d.get("judge"), d.get("args") or {}
    if j == "usage":
        return usage_faults(fx_obs(d), fx_diff(d), step=a.get("step"), needs=tuple(a.get("needs", ())),
                            forbids=tuple(a.get("forbids", ())))
    if j == "refusal":
        return refusal_faults(fx_obs(d), fx_diff(d))
    if j == "contract":
        return contract_faults(fx_obs(d))
    if j == "twin_usage":
        return twin_usage_faults(fx_obs(d))
    if j == "twin_refusal":
        return twin_refusal_faults(fx_obs(d))
    if j == "finding":
        ans = parse_answer(d.get("out", ""))
        if has_finding(ans, a["code"], tuple(a.get("names", ()))):
            return []
        return [f"no finding {a['code']!r}" + (f" naming {list(a.get('names', ()))}" if a.get("names") else "")]
    if j == "text":
        text = gen_skill_md()
        if d.get("op"):
            text = apply_op(text, d["op"])
        return judge_text_rows(text)[d["row"]]
    if j == "files":
        return judge_01e_files(d["names"])
    if j == "root":
        return judge_01f(d["names"])
    if j == "agnostic":
        return judge_01g(tuple(d["base"]), tuple(d["clean"]), tuple(d["bad"]))
    if j == "flow":
        return flow_faults(fx_calls(d.get("n", 36), codes=tuple(d.get("codes", (0,))), plant=d.get("plant"),
                                    skip=d.get("skip")))
    if j == "exits":
        calls = fx_calls(d.get("n", 30), codes=tuple(d.get("codes", (0, 1, 2))), plant=d.get("plant"), skip=d.get("skip"))
        return exit_faults(calls)
    if j == "traces":
        calls = fx_calls(d.get("n", 120), codes=tuple(d.get("codes", (0, 2))), plant=d.get("plant"), skip=d.get("skip"))
        return trace_faults(calls)
    if j == "exit2":
        calls = fx_calls(d.get("n", 30), codes=tuple(d.get("codes", (0, 1, 2))), plant=d.get("plant"), skip=d.get("skip"))
        return exit2_faults(calls)
    if j == "names":
        x = a["x"]
        return [] if answer_names(parse_answer(d.get("out", "")), x) else [f"the Answer does not name {x!r}"]
    if j == "repeat":
        return repeat_faults(fx_obs(d))
    if j == "step":
        return step_faults(fx_obs(d), a.get("want", 0), tuple(a.get("names", ())),
                           [(c, tuple(n)) for c, n in a.get("findings", [])])
    if j == "open":
        return open_faults(fx_obs(d), bool(a.get("wrote")), dict(a.get("exists", {})))
    if j == "sources_ok":
        return sources_ok_faults(d["result"], d["want"])
    raise AssertionError(f"the fixture names an unknown judge {j!r}")


def fx_outcome_faults(where, d, want_red):
    """One fixture outcome: a green one must read green, a planted one must read red for the reason it names."""
    try:
        got = fx_judge(d)
    except (AssertionError, KeyError, TypeError, ValueError, IndexError) as e:
        return [f"{where}: the judge cannot read the outcome ({type(e).__name__}: {e})"]
    name = d.get("name", "?")
    if not want_red:
        return [f"{where}: the green outcome {name!r} reads red: {got[0]}"] if got else []
    if not got:
        return [f"{where}: the planted outcome {name!r} reads green"]
    why = d.get("fault")
    if not isinstance(why, str) or not why:
        return [f"{where}: the planted outcome {name!r} names no fault"]
    if not any(why in g for g in got):
        return [f"{where}: the planted outcome {name!r} reads red, but not for {why!r}: {got[0]}"]
    return []


def fx_check(cid):
    """Every promise of one fixture, as a list of faults (empty when the fixture holds)."""
    num = cid[-2:]
    want = [num + r for r in ROWS[num]]
    d, raw = fx_load(cid)
    f = []
    for k in ("claim", "lane", "doc", "why", "clauses", "cases", "mutants"):
        if k not in d:
            f.append(f"{cid}: the fixture lacks the key {k!r}")
    if f:
        return f
    clauses = d["clauses"]
    if not isinstance(clauses, list) or not clauses or any(not isinstance(c, str) or not c.strip() for c in clauses):
        f.append(f"{cid}: the fixture's clauses are not a non-empty list of text")
        clauses = []
    if sorted(d.get("rows", [])) != sorted(want):
        f.append(f"{cid}: the fixture's rows are {sorted(d.get('rows', []))}, wanted {want}")
    if d["claim"] != cid:
        f.append(f"{cid}: the fixture says claim {d['claim']!r}")
    if d["lane"] != "cli":
        f.append(f"{cid}: the fixture says lane {d['lane']!r}, wanted 'cli'")
    if d["doc"] != DOC:
        f.append(f"{cid}: the fixture says doc {d['doc']!r}, wanted {DOC!r}")
    if not isinstance(d["why"], str) or len(d["why"].split()) < 8:
        f.append(f"{cid}: the fixture's why is not a sentence")
    foreign = sorted(set(LOOSE_ID.findall(raw)) - {cid})
    if foreign:
        f.append(f"{cid}: the fixture names ids of other claims: {foreign}")
    if "b_o" in d:
        f.append(f"{cid}: the fixture holds a b_o, this claim has none")
    cases = d["cases"] if isinstance(d["cases"], dict) else {}
    if sorted(cases) != sorted(want):
        f.append(f"{cid}: the fixture's cases are {sorted(cases)}, wanted {want}")
    for rid in want:
        c = cases.get(rid)
        if not isinstance(c, dict):
            continue
        for k in ("setup", "call", "twin", "expected"):
            if not isinstance(c.get(k), str) or len(c[k].split()) < 2:
                f.append(f"{rid}: the case has no {k}")
        greens, reds = c.get("green"), c.get("red_outcomes")
        if not isinstance(greens, list) or not greens:
            f.append(f"{rid}: the case has no green outcome")
            greens = []
        if not isinstance(reds, list) or not reds:
            f.append(f"{rid}: the case has no red outcome")
            reds = []
        for i, g in enumerate(greens):
            f += fx_outcome_faults(f"{rid} green {i + 1}", g, False)
        for i, r in enumerate(reds):
            f += fx_outcome_faults(f"{rid} red {i + 1}", r, True)
        if not any(r.get("judge", "").startswith("twin_") for r in reds if isinstance(r, dict)) and \
                any(g.get("judge", "").startswith("twin_") for g in greens if isinstance(g, dict)):
            f.append(f"{rid}: the case has a twin judge in green but no planted twin fault")
    muts = d["mutants"] if isinstance(d["mutants"], list) else []
    if not muts:
        f.append(f"{cid}: the fixture holds no mutant")
    seen = set()
    covered = set()
    for m in muts:
        mid = m.get("id") if isinstance(m, dict) else None
        if not isinstance(mid, str) or not mid or mid in seen:
            f.append(f"{cid}: a mutant has a missing or repeated id ({mid!r})")
            continue
        seen.add(mid)
        if m.get("violation") not in clauses:
            f.append(f"{mid}: its violation {m.get('violation')!r} is not a clause of the claim's Violation line")
        else:
            covered.add(m["violation"])
        if not isinstance(m.get("plant"), str) or len(m["plant"].split()) < 2:
            f.append(f"{mid}: no plant text")
        rows = m.get("rows")
        if not isinstance(rows, list) or not rows or any(r not in want for r in rows):
            f.append(f"{mid}: its rows {rows!r} are not rows of {cid}")
        out = m.get("outcome")
        if not isinstance(out, dict):
            f.append(f"{mid}: no outcome")
        else:
            f += fx_outcome_faults(mid, out, True)
    for c in clauses:
        if c not in covered:
            f.append(f"{cid}: no mutant plants the clause {c!r}")
    return f


def fx_test(cid):
    f = fx_check(cid)
    assert not f, f"{cid}: {len(f)} fixture fault(s)\n  " + "\n  ".join(f[:20])


def test_C_DDS_01_fixture_bf_planted_faults_read_red():
    """@claim C-DDS-01 oracle self-test, stands in for no row: the fixture's SKILL.md edits, a real model name, stray
    root entries, missing scripts and deny-word run read red for the named reason under the judges of rows 01a to 01i,
    and the plausible text reads green."""
    fx_test("C-DDS-01")


def test_C_DDS_02_fixture_bf_planted_faults_read_red():
    """@claim C-DDS-02 oracle self-test, stands in for no row: the fixture's planted outcomes (exit 0 or 1, JSON on
    stdout, Traceback, two stderr lines, a file written early, a repeatable flag refused) read red under the usage
    triple and the twin judge, and the clean shapes read green."""
    fx_test("C-DDS-02")


def test_C_DDS_03_fixture_bf_planted_faults_read_red():
    """@claim C-DDS-03 oracle self-test, stands in for no row: the fixture's planted Answers (two lines, non-JSON,
    missing key, ok true with exit 1, wrong exit, exit 3, Traceback, a result file left as it was, a constant
    {"ok": true}) read red under the contract judges, and the clean shapes read green."""
    fx_test("C-DDS-03")


def test_C_DDS_04_fixture_bf_planted_faults_read_red():
    """@claim C-DDS-04 oracle self-test, stands in for no row: the fixture's planted gates (open, stale, forged,
    not-ok, exit 1, a write, a constant line naming every step, config after the gate, staleness as usage) read red
    under the gate judges, and the clean shapes read green."""
    fx_test("C-DDS-04")


def test_C_DDS_61_fixture_bf_planted_faults_read_red():
    """@claim C-DDS-61 oracle self-test, stands in for no row: the fixture's planted outcomes for the ten closed lists
    (an off-list word accepted, refused with exit 1, written before the check, a Traceback, a listed word refused)
    read red under the usage triple and the twin judge, and the clean shapes read green."""
    fx_test("C-DDS-61")


def _pyc_tree(tmp_path):
    """A throwaway plugin tree (plugin/skills/design-docs/scripts) holding copies of the five scripts."""
    real = tmp_path / "plugin" / "skills" / "design-docs" / "scripts"
    real.mkdir(parents=True)
    for name in dds_pycmirror.SCRIPTS:
        shutil.copy2(HERE / name, real / name)
    return real, tmp_path / "mirrors"


def _help(path):
    cp = subprocess.run([sys.executable, "-I", str(path), "--help"], cwd=tempfile.gettempdir(), capture_output=True)
    return cp.returncode, cp.stdout, cp.stderr


def test_C_DDS_01_pyc_mirror_key_follows_the_source_bytes(tmp_path):
    """@claim C-DDS-01 helper self-test, stands in for no row: the precompiled mirror the other tests spawn from is
    keyed by the five sources, so one changed byte of one script gives a new mirror folder and the changed behavior
    runs from it (a mirror never serves stale bytes), and an untouched source keeps its mirror."""
    real, root = _pyc_tree(tmp_path)
    key0 = dds_pycmirror.mirror_key(real)
    folder = dds_pycmirror._scripts_of(dds_pycmirror.ensure_mirror(real, root), real)    # the build alone; the probe has its own test
    assert folder != real and (folder / "source_pin.py").is_file()
    assert _help(folder / "source_pin.py") == _help(real / "source_pin.py"), "the mirror answers --help unlike its source"
    assert dds_pycmirror.mirror_key(real) == key0 and dds_pycmirror._scripts_of(dds_pycmirror.ensure_mirror(real, root), real) == folder
    src = real / "source_pin.py"
    text = src.read_text(encoding="utf-8")
    assert text.count("no help text") == 1
    src.write_text(text.replace("no help text", "No help text"), encoding="utf-8")      # one byte
    assert dds_pycmirror.mirror_key(real) != key0, "a changed source byte left the mirror key unchanged"
    folder2 = dds_pycmirror._scripts_of(dds_pycmirror.ensure_mirror(real, root), real)
    assert folder2 != folder, "a changed source byte reused the old mirror folder"
    rc, out, err = _help(folder2 / "source_pin.py")
    assert rc == 2 and b"No help text" in err + out, "the new bytes did not run from the new mirror"
    assert _help(folder2 / "source_pin.py") == _help(src)


def test_C_DDS_01_pyc_mirror_probe_mismatch_falls_back_with_a_warning(tmp_path):
    """@claim C-DDS-01 helper self-test, stands in for no row: when the --help probe of the mirror differs from the
    real scripts, or the probe fails, the helper returns the real folder (the suite keeps running on the sources)
    and `spawn_dir` raises a RuntimeWarning, so a lost speedup shows in the pytest warning summary."""
    real, root = _pyc_tree(tmp_path)
    folder, why = dds_pycmirror.resolve(real, root, probe=lambda a, b: False)
    assert folder == real and "differs" in why, (folder, why)

    def broken(a, b):
        raise OSError("probe broke")
    folder, why = dds_pycmirror.resolve(real, root, probe=broken)
    assert folder == real and "probe broke" in why, (folder, why)
    saved_cache, saved_resolve = dict(dds_pycmirror._CACHE), dds_pycmirror.resolve
    try:
        dds_pycmirror._CACHE.clear()
        dds_pycmirror.resolve = lambda r, *a, **k: (r, "forced mismatch")
        with warnings.catch_warnings(record=True) as caught:
            warnings.simplefilter("always")
            got = dds_pycmirror.spawn_dir()
    finally:
        dds_pycmirror.resolve = saved_resolve
        dds_pycmirror._CACHE.clear()
        dds_pycmirror._CACHE.update(saved_cache)
    assert got == Path(dds_pycmirror.HERE), "the fallback is not the real folder"
    assert any(issubclass(w.category, RuntimeWarning) and "forced mismatch" in str(w.message) for w in caught), \
        "the fallback raised no RuntimeWarning"


def test_C_DDS_meta_every_row_has_a_test_function():
    """@claim C-DDS-01 @claim C-DDS-02 @claim C-DDS-03 @claim C-DDS-04 @claim C-DDS-61 meta-test, stands in for no
    row: every row id of the five claims has exactly one test function in this file whose name carries the claim and
    the row and whose docstring carries the claim tag with the row."""
    ns = globals()
    f = []
    for num, letters in ROWS.items():
        for letter in letters:
            rid = num + letter
            hits = sorted(n for n, v in ns.items() if n.startswith(f"test_C_DDS_{num}_{rid}_") and callable(v))
            if len(hits) != 1:
                f.append(f"row {rid}: {len(hits)} test functions ({hits}), wanted 1")
                continue
            doc = ns[hits[0]].__doc__ or ""
            if f"@claim C-DDS-{num} row {rid}" not in doc:
                f.append(f"row {rid}: the docstring of {hits[0]} lacks the tag '@claim C-DDS-{num} row {rid}'")
    rows = sum(len(v) for v in ROWS.values())
    tests = [n for n in ns if re.match(r"test_C_DDS_(01|02|03|04|61)_\d\d[a-z]_", n)]
    if len(tests) != rows:
        f.append(f"{len(tests)} row test functions, wanted {rows}")
    assert not f, "\n".join(f)
