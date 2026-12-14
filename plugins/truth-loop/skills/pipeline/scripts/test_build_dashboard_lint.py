"""Tests for the lint lane of the build dashboard: claims C-DASH-39, C-DASH-40, C-DASH-41, C-DASH-42.

Claims: docs/specs/build-dashboard-claims.md (the four claims of the dashboard-lint stage); spec R-DASH-12,
R-DASH-13, R-DASH-14 in docs/specs/build-dashboard-spec.md. Each test names its claim id first in its docstring
and in its name (`test_c_dash_<nn>_*`). Known-bad fixtures sit at
fixtures/known-bad-build-dashboard/C-DASH-<nn>.lint.json (a folder of its own, so truth_gate.py never counts
them as inputs of the test, review and handoff gates).

How the lane works (claims section 0): every real-CLI test builds a fresh temp root T holding the repo R, a temp
copy S of the scripts folder and an empty working folder, asserts that the eight pinned scripts in S still hash
to their pins, then runs `python3 -I S/dashboard.py ...` as a child with a PATH-only environment. Before and after
each run the test lists and hashes every path under T (the read-only oracle). Expected values come from this
file's own oracles (hashlib, html.parser run on the page the test wrote, the claims' rules), never from the
script's output. `ledger.py` and `gate_phase.py` from S only build the ledger rows (a real gate row) and serve as
oracles in a child process. Nothing here imports `dashboard.py` or another lane's file.

Verdict functions: each claim has one `judge_*` function that takes a recorded observation and returns the list
of faults against the claim. The same function judges (1) the stored known-bad fixtures (B_f: it must FAIL each
one, and PASS the good twin that differs by one change), (2) the real CLI, and (3) the reference double below.

The reference double (`REF_SRC`): `dashboard.py` does not exist yet, so a lane cannot show that its tests can say
NO against it. The double is a small stdlib script that meets the four claims, written from the spec. The tests
run it in a temp S as a stand-in at the process boundary (B_o: one planted fault per run, the matching test must
turn red; and a positive control: the unmutated double meets every case). Real-CLI tests never run the double.
The double does not replace the reviewer's source-level mutation sweep of the built script (R18).

Status today: `dashboard.py` and the starter template do not exist. Every test that needs them FAILS through an
explicit existence check (a missing script would otherwise exit 2 with one stderr line, and exit-2 tests would
turn green by accident). Green today: verdict functions against the fixtures, the oracle cross-checks, the double
positive controls and the double mutant runs.
"""
import hashlib
import html
import json
import os
import random
import re
import shutil
import stat
import subprocess
import sys
from html.parser import HTMLParser
from pathlib import Path

import pytest

HERE = Path(__file__).resolve().parent
PLUGIN = HERE.parents[2]
TEMPLATES = HERE.parent / "templates"
FIXDIR = PLUGIN / "fixtures" / "known-bad-build-dashboard"

PINS = {
    "ledger.py": "5bb638888434213731a6e7bfb685abe73b417d1863eca5a81d261fd230d66dcc",
    "gate_phase.py": "e086657ba8f0ec78153c706715bc7a3ab794de751f147f034a84113bb5e353d0",
    "truth_gate.py": "7e644d323346693bbe2cef88fa6a6f4edf72056f6d8bf3095da6a3ea9ec6578b",
    "pipeline_config.py": "e807eb6bf08389df997d54611c824ba8400bb6c6357da1b775533a8b3e7adc21",
    "spec_check.py": "a090a9d871b6931b0507bc7a79f6237f38d851fdfcd093dd0e20efaa3f5dd827",
    "dashboard_match.py": "16924d1593df49b4ac4fe3ba129f837dc76ffb7edf738bb8fd24ccd5c21b0396",
    "pin_pull.py": "d6149190915882e79c36c1dbcc676298bff738a2bccfa5d5d94115c4ddcd8a2f",
    "agnostic_check.py": "2ed5b030e8d1d4ac23c5e290e89afd4cfb30647a4ca3ff9e62626593b9c8e54d",
}
BEGIN = b"<!-- build-dashboard:data:begin -->"
END = b"<!-- build-dashboard:data:end -->"
COPY = ".truth/dashboard-lint/page-stripped.html"
IGN = "dashboard-lint/"
PAGE = "docs/design/build-dashboard.html"
DOT = "\u00b7"
DOC_A = f"# Design\n\n#### Q-ELEM-1 {DOT} Title\n\nbody\n"
PHASES = ["design-signoff", "spec", "spec-inspection", "dashboard-match", "claim", "test", "review", "handoff",
          "build", "infra-proof", "codebase", "staging", "mike-test", "demo", "dashboard-lint", "trail"]
MARK = "dashboard-lint: markers: need exactly one begin and one end marker, in order"
NOPH = "dashboard-lint: no data-phase shape"
NODOC = "dashboard-lint: no design docs under docs/design"
P0 = (b"<!doctype html>\n<title>acme</title>\n<p>before</p>\n<!-- build-dashboard:data:begin -->\n"
      b"<!-- build-dashboard:data:end -->\n<p>after</p>\n")
STARTER_STANDIN = (b'<!doctype html>\n<meta charset="utf-8">\n<title>starter</title>\n'
                   b'<svg><g data-phase="spec" data-ring="0"></g><g data-phase="dashboard-lint" data-ring="1"></g></svg>\n'
                   b"<!-- build-dashboard:data:begin -->\n<!-- build-dashboard:data:end -->\n")


# ---- page bytes: the marker pair, the strip and the stored data block (own code, claims section 0) ------------
def pair_ok(raw):
    return raw.count(BEGIN) == 1 and raw.count(END) == 1 and raw.find(BEGIN) < raw.find(END)


def strip(raw):
    assert pair_ok(raw), "page has no single marker pair"
    return raw[: raw.index(BEGIN) + len(BEGIN)] + b"\n" + raw[raw.index(END):]


def W(block):
    return b'\n<script type="application/json" id="build-data">' + block + b"</script>\n"


def fill(raw, block=b'{"schema":"truth-build-dashboard/1"}'):
    assert pair_ok(raw)
    return raw[: raw.index(BEGIN) + len(BEGIN)] + W(block) + raw[raw.index(END):]


def read_block(raw):
    assert pair_ok(raw), "page has no single marker pair"
    region = raw[raw.index(BEGIN) + len(BEGIN): raw.index(END)]
    head, tail = W(b"")[:-len(b"</script>\n")], b"</script>\n"
    assert region.startswith(head) and region.endswith(tail), f"region is no data block: {region[:80]!r}"
    block = region[len(head): -len(tail)]
    assert b"<" not in block and W(block) == region
    return json.loads(block.decode("ascii"))


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def one_line(raw):
    """Claims section 0 'one stderr line': strict UTF-8, one optional final newline, non-empty, no other newline."""
    text = raw.decode("utf-8")
    text = text[:-1] if text.endswith("\n") else text
    assert text and "\n" not in text, f"stderr is not exactly one line: {raw!r}"
    return text


def json_pairs(raw):
    """Claims section 0 'the JSON line': strict UTF-8, no newline but the last byte, key pairs in order."""
    text = raw.decode("utf-8")
    assert text.endswith("\n") and "\n" not in text[:-1], f"stdout is not one JSON line: {raw!r}"
    return json.loads(text, object_pairs_hook=list)


# ---- the read-only oracle: a snapshot of every path under T (links not followed, FIFOs never opened) ----------
def snap(root):
    out = {}

    def walk(p):
        st = os.lstat(p)
        m, rel = st.st_mode, os.path.relpath(p, root)
        if stat.S_ISLNK(m):
            ent = ("link", os.readlink(p))
        elif stat.S_ISDIR(m):
            ent = ("dir", None)
        elif stat.S_ISREG(m):
            try:
                with open(p, "rb") as f:
                    ent = ("file", sha(f.read()))
            except OSError:
                ent = ("file", "unreadable")
        else:
            ent = ("other", stat.S_IFMT(m))
        out[rel] = ent + (stat.S_IMODE(m), st.st_mtime_ns)
        if stat.S_ISDIR(m):
            try:
                names = sorted(os.listdir(p))
            except OSError:
                names = []
            for n in names:
                walk(os.path.join(p, n))

    walk(root)
    return out


def delta(a, b):
    """Paths whose entries differ, appear or vanish; a folder that differs only in mtime while a path directly
    inside it is in the set stays out (claims section 0)."""
    d = {p for p in a.keys() | b.keys() if a.get(p) != b.get(p)}
    keep = []
    for p in sorted(d):
        x, y = a.get(p), b.get(p)
        if x and y and x[0] == y[0] == "dir" and x[:3] == y[:3] and any((os.path.dirname(q) or ".") == p for q in d if q != p):
            continue
        keep.append(p)
    return keep


def thaw(p):
    """Give every path under p its owner bits back so a temp root can go away."""
    try:
        st = os.lstat(p)
    except OSError:
        return
    if stat.S_ISLNK(st.st_mode):
        return
    os.chmod(p, 0o700 if stat.S_ISDIR(st.st_mode) else 0o600)
    if stat.S_ISDIR(st.st_mode):
        for n in os.listdir(p):
            thaw(os.path.join(p, n))


def need_user():
    assert os.geteuid() != 0, "this case needs a file mode a superuser ignores: run as an ordinary user"


class World:
    """T holds the repo R, a temp copy S of the scripts folder (with ../templates beside it) and an empty cwd C."""

    def __init__(self, base, script=None):
        self.T = Path(base)
        self.S, self.R, self.C = self.T / "pl" / "scripts", self.T / "acme", self.T / "cwd"
        assert re.fullmatch(r"[A-Za-z0-9_@%+=:,./-]+", str(self.R)), "repo path outside the harness alphabet"
        shutil.copytree(HERE, self.S, ignore=shutil.ignore_patterns("test_*", "__pycache__", "*.pyc", ".pytest_cache"))
        for d in (self.C, self.R):
            d.mkdir()
        tpl = self.T / "pl" / "templates"
        if script is None:
            if TEMPLATES.is_dir():
                shutil.copytree(TEMPLATES, tpl)
        else:
            (self.S / "dashboard.py").write_text(script, encoding="utf-8")
            tpl.mkdir()
            (tpl / "build-dashboard.html").write_bytes(STARTER_STANDIN)

    def need(self):
        for name, want in PINS.items():
            got = sha((self.S / name).read_bytes())
            assert got == want, f"{name} in the temp copy differs from its pin"
        assert (self.S / "dashboard.py").is_file(), "dashboard.py does not exist (the build step has not run)"
        return self

    def starter(self):
        p = self.T / "pl" / "templates" / "build-dashboard.html"
        assert p.is_file(), "the starter template build-dashboard.html does not exist (the build step has not run)"
        return p.read_bytes()

    def fresh_repo(self):
        for d in (self.R, self.C):
            thaw(d)
            shutil.rmtree(d)
            d.mkdir()

    def put(self, rel, data):
        p = self.R / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_bytes(data if isinstance(data, bytes) else data.encode("utf-8"))

    def _exec(self, argv, timeout=60):
        try:
            p = subprocess.run(argv, cwd=self.C, env={"PATH": os.environ["PATH"]}, stdin=subprocess.DEVNULL,
                               capture_output=True, timeout=timeout)
        except subprocess.TimeoutExpired:
            pytest.fail(f"timeout after {timeout} s: {[str(a) for a in argv[-4:]]}")
        return p.returncode, p.stdout, p.stderr

    def run(self, *argv):
        return self._exec([sys.executable, "-I", str(self.S / "dashboard.py"), *map(str, argv)])  # 60 s, a hang FAILS

    def helper(self, name, *argv):
        return self._exec([sys.executable, "-I", "-B", str(self.S / name), *map(str, argv)])

    def init_truth(self):
        rc, out, err = self.helper("ledger.py", "--repo", self.R, "init")
        assert rc == 0, f"ledger.py init failed: {err!r}"

    def rebuild(self):
        rc, out, err = self.helper("ledger.py", "--repo", self.R, "rebuild")
        assert rc == 0, f"ledger.py rebuild failed: {err!r}"

    def gate(self, stage, inputs, checker, slug="acme"):
        if os.path.isdir(self.R / ".truth"):
            self.rebuild()  # claims section 0: a deleted db or a hand line needs a rebuild before the next CLI write
        argv = ["--repo", self.R, "--slug", slug, "--stage", stage]
        for i in inputs:
            argv += ["--input", i]
        # R-DASH-20's command has no --force. No call here repeats a passed gate on the same input bytes, so the
        # resume skip never fires; the assert below turns red if one does.
        rc, out, err = self.helper("gate_phase.py", *argv, "--", *checker)
        assert rc == 0, f"gate_phase.py failed ({rc}): {out!r} {err!r}"
        ans = json.loads(out)
        assert ans["status"] == "pass" and not ans["skipped"], f"no passing row: {ans}"
        return ans

    def observe(self, *argv):
        """One dashboard run between two snapshots of T, db-free (claims section 0): the index goes first."""
        db = self.R / ".truth" / "ledger.db"
        if os.path.lexists(db):
            os.unlink(db)
        before = snap(self.T)
        rc, out, err = self.run(*argv)
        return rc, out, err, delta(before, snap(self.T))

    def rows(self):
        path = self.R / ".truth" / "ledger.jsonl"
        text = path.read_text(encoding="utf-8") if path.exists() else ""
        return [json.loads(line) for line in text.split("\n") if line.strip()]

    def last_gate(self, stage, slug="acme"):
        mine = [r for r in self.rows() if r.get("op") == "gate" and r.get("stage") == stage and r.get("slug") == slug]
        assert mine, f"the ledger holds no gate row of stage {stage}"
        return max(mine, key=lambda r: r["id"])

    def hand_row(self, **fields):
        """Append a hand line (claims section 0): the latest dashboard-lint row, a new id, fields replaced."""
        rec = dict(self.last_gate(fields.get("stage", "dashboard-lint")))
        rec["id"] = max(r["id"] for r in self.rows() if r.get("op") == "gate") + 1
        rec.update(fields)
        with open(self.R / ".truth" / "ledger.jsonl", "a", encoding="utf-8", newline="") as f:
            f.write(json.dumps(rec, sort_keys=True) + "\n")
        assert self.replay_fault() is None, "the hand line breaks the replay of the ledger"
        return rec

    def lint_checker(self):
        return [sys.executable, "-I", str(self.S / "dashboard.py"), "--repo", str(self.R), "--page", PAGE, "--lint"]

    def replay_fault(self):
        prog = ("import sys, json\nsys.path.insert(0, sys.argv[1])\nimport gate_phase\n"
                "print(json.dumps(gate_phase.replay_record(sys.argv[2])[0]))")
        rc, out, err = self._exec([sys.executable, "-I", "-B", "-c", prog, str(self.S), str(self.R / ".truth" / "ledger.jsonl")])
        assert rc == 0, f"replay oracle failed: {err!r}"
        return json.loads(out)

    def good_ledger_template(self):
        """A .truth folder whose ledger replays with no fault and names the slug acme; built once per world."""
        tpl = self.T / "truth-good"
        if not tpl.exists():
            self.fresh_repo()
            self.init_truth()
            self.gate("test", [".truth/.gitignore"], [sys.executable, "-c", "pass"])
            assert self.replay_fault() is None, "the template ledger does not replay clean"
            assert '"slug": "acme"' in (self.R / ".truth" / "ledger.jsonl").read_text(encoding="utf-8")
            shutil.copytree(self.R / ".truth", tpl)
        return tpl


@pytest.fixture
def world(tmp_path):
    made = []

    def make(script=None):
        base = tmp_path / f"w{len(made)}"
        base.mkdir()
        w = World(base, script)
        made.append(w)
        return w

    yield make
    for w in made:
        thaw(w.T)


# ---- the verdict functions: written from the spec text, never read from the script ---------------------------
# Each takes one recorded observation and returns the list of faults against the claim (empty = it meets the claim).
# The same function judges the stored known-bad fixtures (it must FAIL each), the real CLI and the reference double.
GI = ".truth/.gitignore"
FOLD = ".truth/dashboard-lint"
TRUTH = ".truth"
HEAD = re.compile("^#### ([A-Z][A-Z0-9]*(?:-[A-Z0-9]+)+) " + DOT + " ")
SHAPE_ATTRS = ("data-phase", "data-ring", "data-element")


class _Shapes(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.found = []

    def handle_starttag(self, tag, attrs):  # a self-closing tag reaches here too (HTMLParser.handle_startendtag)
        for k, v in attrs:
            if k in SHAPE_ATTRS:
                assert v is not None, "oracle: a shape attribute with no value is outside this lane"
                self.found.append((k, v))


def scan_shapes(text):
    """R-DASH-13: every start or self-closing tag with a data-phase, data-ring or data-element attribute, as
    html.parser reports it (names lower-cased, values entity-decoded; script, style and comment text is no tag)."""
    p = _Shapes()
    p.feed(text)
    p.close()
    return p.found


def heading_ids(text):
    """R-DASH-13: the ids of the element headings of one doc; a fence line (first non-blank characters are three
    backticks or three tildes) flips the fence, and a line inside a fence is skipped."""
    ids, fenced = [], False
    for line in text.split("\n"):
        if line.lstrip().startswith(("```", "~~~")):
            fenced = not fenced
        elif not fenced and HEAD.match(line):
            ids.append(HEAD.match(line).group(1))
    return ids


def lint_expect(page, docs):
    """page: bytes, or None when it is missing or unreadable. docs: {name: bytes | None (unreadable)} of the files
    that count as design docs. Returns ("exit2", why) or ("lines", [the faults of R-DASH-13, in order])."""
    if page is None:
        return "exit2", "the page cannot be read"
    try:
        text = page.decode("utf-8")
    except UnicodeDecodeError:
        return "exit2", "the page is not UTF-8"
    ids = set()
    for name in sorted(docs):
        raw = docs[name]
        if raw is None:
            return "exit2", f"design doc {name} cannot be read"
        try:
            ids |= set(heading_ids(raw.decode("utf-8")))
        except UnicodeDecodeError:
            return "exit2", f"design doc {name} is not UTF-8"
    shapes = scan_shapes(text)
    got = {a: {v for k, v in shapes if k == a} for a in SHAPE_ATTRS}
    lines = []
    if not pair_ok(page):
        lines.append(MARK)
    if not got["data-phase"]:
        lines.append(NOPH)
    lines += [f'dashboard-lint: data-phase "{v}" names no phase' for v in sorted(got["data-phase"] - set(PHASES))]
    lines += [f'dashboard-lint: data-ring "{v}" is not 0, 1, 2 or 3' for v in sorted(got["data-ring"] - set("0123"))]
    lines += [f'dashboard-lint: data-element "{v}" names no design element' for v in sorted(got["data-element"] - ids)]
    lines += [f"dashboard-lint: element {i} has no shape" for i in sorted(ids - got["data-element"])]
    if not docs:
        lines.append(NODOC)
    return "lines", lines


def try_json(out):
    try:
        return json_pairs(out), None
    except (AssertionError, ValueError, UnicodeDecodeError):
        return None, f"stdout is not one JSON line: {out[:100]!r}"


def judge_lint(page, docs, typed, rc, out, err):
    """C-DASH-40 and C-DASH-41: the exit, the stderr lines in order and the JSON line of one --lint run."""
    kind, want = lint_expect(page, docs)
    bad = []
    if kind == "exit2":
        if rc != 2:
            bad.append(f"exit {rc}, want 2 ({want})")
        if out != b"":
            bad.append("stdout is not empty on exit 2")
        try:
            one_line(err)
        except (AssertionError, UnicodeDecodeError):
            bad.append("stderr is not one line on exit 2")
        return bad
    if rc != (1 if want else 0):
        bad.append(f"exit {rc}, want {1 if want else 0}")
    try:
        got = err.decode("utf-8").split("\n")
    except UnicodeDecodeError:
        return bad + ["stderr is not UTF-8"]
    if got[-1] == "":
        got.pop()
    if got != want:
        bad.append(f"stderr lines {got} differ from {want}")
    if rc in (0, 1):
        pairs, why = try_json(out)
        if why:
            bad.append(why)
        elif [k for k, _ in pairs] != ["ok", "page", "faults"]:
            bad.append(f"stdout keys {[k for k, _ in pairs]}, want ok, page, faults")
        else:
            ok, shown, n = [v for _, v in pairs]
            if ok is not (rc == 0):
                bad.append(f"stdout ok is {ok!r} for exit {rc}")
            if shown != typed:
                bad.append(f"stdout page is {shown!r}, want the typed {typed!r}")
            if type(n) is not int or n != len(got):
                bad.append(f"stdout faults is {n!r} for {len(got)} stderr lines")
    return bad


def chip_expected(stored, page, files):
    """R-DASH-04 and R-DASH-12 for the stage dashboard-lint, a passing latest row. stored: the row's `inputs`
    field (a string); page: the live page text; files: {rel: {"kind", "text", "mode"}} of the other inputs."""
    def amber(why):
        return {"color": "amber", "state": "stale", "reason": why, "text": "stale: " + why}
    try:
        rows = json.loads(stored)
    except (TypeError, ValueError):
        rows = None
    named = isinstance(rows, list) and all(isinstance(e, dict) and isinstance(e.get("path"), str)
                                           and isinstance(e.get("sha256"), str) for e in rows)
    if not named or COPY not in [e["path"] for e in rows]:
        return amber("inputs not parsed")
    for e in sorted(rows, key=lambda e: e["path"]):
        p = e["path"]
        if p == COPY:  # the strip of the live page, in memory; reasons 2 to 4 skipped
            cur = sha(strip(page.encode("utf-8")))
        else:
            f = files.get(p)
            if os.path.isabs(p) or ".." in p.split("/") or (f is not None and f["kind"] == "outside"):
                return amber("input outside repo")  # reason 2 never prints the path
            if f is None or f["kind"] != "file":
                return amber(f"input missing {p}")
            if f.get("mode", 0o644) & 0o400 == 0 or f["text"] is None:
                return amber(f"input unreadable {p}")
            cur = sha(f["text"].encode("utf-8"))
        if cur != e["sha256"]:
            return amber(f"input changed {p}")
    return {"color": "green", "state": "passed", "reason": None, "text": "passed"}


CHIP_KEYS = ("color", "state", "reason", "text")  # claims 0.5: exactly these keys, and a check compares all four


def judge_chip(stored, page, files, observed):
    """C-DASH-39: one observed dashboard-lint chip against the chip the rules give for the same row and files. The
    chip holds exactly the four keys of claims 0.5 and all four are compared: a green chip's reason is null."""
    want = chip_expected(stored, page, files)
    if not isinstance(observed, dict):
        return [f"chip is {type(observed).__name__}, want an object with the keys {list(CHIP_KEYS)}"]
    bad = []
    if sorted(observed) != sorted(CHIP_KEYS):
        bad.append(f"chip keys are {sorted(observed)}, want {sorted(CHIP_KEYS)}")
    bad += [f"chip {k} is {observed.get(k)!r}, want {want[k]!r}" for k in CHIP_KEYS if observed.get(k) != want[k]]
    return bad


def rule_g(g):
    """The claim's rule(g): the texts the ignore file may hold after a good run. g = None when it did not exist."""
    if g is None:
        return ("ledger.db\n" + IGN + "\n",)
    if IGN in g.split("\n"):
        return (g,)
    if g == "":
        return (IGN + "\n", "\n" + IGN + "\n")
    return (g + ("" if g.endswith("\n") else "\n") + IGN + "\n",)


def file_entry(p):
    """One path as the oracles see it. Never opens a FIFO or a directory as a file; links are not followed."""
    st = os.lstat(p)
    m = st.st_mode
    if stat.S_ISDIR(m):
        return {"kind": "dir", "mode": stat.S_IMODE(m)}
    if stat.S_ISREG(m):
        try:
            with open(p, "rb") as f:
                text = f.read().decode("utf-8", "surrogateescape")
        except OSError:
            text = None
        return {"kind": "file", "text": text, "mode": stat.S_IMODE(m), "mtime": st.st_mtime_ns, "ino": st.st_ino}
    if stat.S_ISFIFO(m):
        return {"kind": "fifo", "mode": stat.S_IMODE(m)}
    return {"kind": "other", "mode": stat.S_IMODE(m)}


def files_of(repo, rels):
    """{rel: entry or None} for the stored input paths the chip reads from disk. A link is followed; a path whose
    real location lies outside the repo reads {"kind": "outside"} (reason 2)."""
    root = os.path.realpath(repo)
    out = {}
    for r in rels:
        full = os.path.join(repo, r)
        real = os.path.realpath(full)
        if not os.path.lexists(full):
            out[r] = None
        elif real != root and not real.startswith(root + os.sep):
            out[r] = {"kind": "outside"}
        elif not os.path.lexists(real):
            out[r] = None  # a dangling link inside the repo: no regular file after following links
        else:
            out[r] = file_entry(real)
    return out


def docs_from_entries(entries):
    """entries: {name: entry} of the direct children of docs/design -> {name: bytes | None} of the design docs
    (regular files whose name ends in .md; None when the bytes cannot be read)."""
    return {n: (None if e["text"] is None else e["text"].encode("utf-8", "surrogateescape"))
            for n, e in sorted(entries.items()) if n.endswith(".md") and e["kind"] == "file"}


def docs_on_disk(repo):
    folder = os.path.join(repo, "docs", "design")
    if not os.path.isdir(folder):
        return {}
    return docs_from_entries({n: file_entry(os.path.join(folder, n)) for n in os.listdir(folder)})


def page_on_disk(repo, rel=PAGE):
    """The page bytes, or None when the path is missing, a directory or unreadable."""
    try:
        with open(os.path.join(repo, rel), "rb") as f:
            return f.read()
    except OSError:
        return None


def tree_of(repo):
    """PAGE and every path under .truth as {rel: entry}; files carry text, mode, mtime and inode."""
    out = {}

    def walk(p, rel):
        out[rel] = file_entry(p)
        if out[rel]["kind"] == "dir":
            try:
                names = sorted(os.listdir(p))
            except OSError:
                names = []
            for n in names:
                walk(os.path.join(p, n), rel + "/" + n)

    page = os.path.join(repo, PAGE)
    if os.path.lexists(page):
        walk(page, PAGE)
    if os.path.lexists(os.path.join(repo, TRUTH)):
        walk(os.path.join(repo, TRUTH), TRUTH)
    return out


def _same(a, b):
    """Two entries alike in every field both carry (kind, text, mode, mtime, inode)."""
    if a is None or b is None:
        return a is b
    return all(a[k] == b[k] for k in ("kind", "text", "mode", "mtime", "ino") if k in a and k in b)


def _kids(tree, p):
    return sorted(k for k in tree if k.startswith(p + "/"))


def _page_bytes(e):
    return e["text"].encode("utf-8", "surrogateescape") if e and e["kind"] == "file" and e["text"] is not None else None


def judge_emit(before, after, rc, out, err):
    """C-DASH-42: one --emit-stripped run. before, after: tree_of() entries; rc, out, err: the run."""
    bad = []
    page, truth, g, fold, cp = before.get(PAGE), before.get(TRUTH), before.get(GI), before.get(FOLD), before.get(COPY)
    raw = _page_bytes(page)
    gtext = g["text"] if g and g["kind"] == "file" else None
    rules = rule_g(gtext)
    if raw is None or page["mode"] & 0o400 == 0 or not pair_ok(raw) or truth is None or truth["kind"] != "dir":
        case = "check"
    elif g is not None and g["kind"] != "file":
        case = "gitignore-dir"
    elif fold is not None and fold["kind"] == "file":
        case = "folder-file"
    elif fold is not None and fold["kind"] == "dir" and fold["mode"] & 0o200 == 0 and cp is None:
        case = "folder-readonly"
    elif cp is not None and cp["kind"] == "dir":
        case = "copy-dir"
    else:
        case = "ok"
    want_exit = 0 if case == "ok" else 2
    if rc != want_exit:
        bad.append(f"exit {rc}, want {want_exit} ({case})")
    if want_exit == 2:
        if out != b"":
            bad.append("stdout is not empty on exit 2")
        try:
            one_line(err)
        except (AssertionError, UnicodeDecodeError):
            bad.append("stderr is not one line on exit 2")
    ga = after.get(GI)
    old_or_rule = (ga is None and g is None) or (ga is not None and ga["kind"] == "file"
                                                 and (ga["text"] in rules or ga["text"] == gtext))
    if case in ("check", "gitignore-dir"):
        moved = sorted(k for k in before.keys() | after.keys() if not _same(before.get(k), after.get(k)))
        if moved:
            bad.append(f"files changed or created on a refused run (delta not empty): {moved}")
    elif case == "folder-file":
        if ga is None or ga["kind"] != "file" or ga["text"] not in rules:
            bad.append(f"ignore file is not rule(g): {None if ga is None else ga.get('text')!r}")
        if not _same(fold, after.get(FOLD)):
            bad.append("the regular file at .truth/dashboard-lint changed")
        if COPY in after:
            bad.append("a copy exists beside a regular file at .truth/dashboard-lint")
    elif case in ("folder-readonly", "copy-dir"):
        node = FOLD if case == "folder-readonly" else COPY
        if not _same(before[node], after.get(node)):
            bad.append(f"{node} lost its kind or mode: {after.get(node)}")
        if _kids(after, node):
            bad.append(f"{node} holds entries after the run: {_kids(after, node)}")
        if not old_or_rule:
            bad.append(f"ignore file is neither its old bytes nor rule(g): {None if ga is None else ga.get('text')!r}")
    else:
        if ga is None or ga["kind"] != "file" or ga["text"] not in rules:
            bad.append(f"ignore file is not rule(g): {None if ga is None else ga.get('text')!r}")
        elif gtext is not None and IGN in gtext.split("\n") and not _same(g, ga):
            bad.append("ignore file changed in bytes or mtime although it held the line")
        ca = after.get(COPY)
        want = strip(raw)
        if ca is None or ca["kind"] != "file" or _page_bytes(ca) != want:
            bad.append("copy is not the strip of the page")
        cur = cp is not None and cp["kind"] == "file" and _page_bytes(cp) == want
        if cur and ca is not None and not _same(cp, ca):
            bad.append("a current copy was rewritten (inode or mtime moved)")
        pairs, why = try_json(out)
        if why:
            bad.append(why)
        elif [list(p) for p in pairs] != [["ok", True], ["out", COPY], ["changed", not cur]]:
            bad.append(f"stdout is {pairs}, want ok true, out the copy path, changed {not cur}")
        allowed = {GI, FOLD, COPY}
        for k in sorted(before.keys() | after.keys()):
            if k in allowed or k.startswith(FOLD + "/"):
                continue
            if not _same(before.get(k), after.get(k)):
                bad.append(f"{k} changed or was created")
    if not _same(page, after.get(PAGE)):
        bad.append("the page changed (emit writes the ignore line, the folder and the copy only)")
    ca = after.get(COPY)
    if ca is not None and ca["kind"] == "file" and not (ga is not None and ga["kind"] == "file"
                                                        and IGN in ga["text"].split("\n")):
        bad.append("a copy exists without the ignore line")
    return bad


def judge_runs(page, docs, typed, runs):
    """C-DASH-41: runs = [{"state", "rc", "out", "err", "delta"}] of one case under several ledger states: each run
    meets the lint verdict, changed no path under T, and all runs print the same bytes and exit."""
    bad = []
    for r in runs:
        bad += [f"{r['state']}: {w}" for w in judge_lint(page, docs, typed, r["rc"], r["out"], r["err"])]
        if r.get("delta"):
            bad.append(f"{r['state']}: the run changed paths under T: {r['delta']}")
    first = runs[0]
    for r in runs[1:]:
        if (r["rc"], r["out"], r["err"]) != (first["rc"], first["out"], first["err"]):
            bad.append(f"the outcome moves with the ledger: {first['state']} vs {r['state']}")
    return bad
# ---- the reference double: a stand-in `dashboard.py` for the process boundary ---------------------------------
# `dashboard.py` does not exist yet. This script meets the four claims, written from the spec text (stdlib only,
# own code). The lane runs it in a temp copy S where the real script will sit: with `MUTANT = None` as the positive
# control (every claim check must pass), and with one planted fault per run (the check that names that fault must
# turn red). It is no part of the claims' proof about the real script: real-CLI tests never run it, and the
# reviewer's source-level mutation sweep of the built script (R18) stays separate.
REF_SRC = r'''import sys

sys.dont_write_bytecode = True

import hashlib
import json
import os
import re
from html.parser import HTMLParser

MUTANT = None  # @@MUTANT@@

BEGIN = b"<!-- build-dashboard:data:begin -->"
END = b"<!-- build-dashboard:data:end -->"
PHASES = ["design-signoff", "spec", "spec-inspection", "dashboard-match", "claim", "test", "review", "handoff",
          "build", "infra-proof", "codebase", "staging", "mike-test", "demo", "dashboard-lint", "trail"]
GATE_PHASES = [p for p in PHASES if p not in ("design-signoff", "infra-proof", "demo")]
COPY = ".truth/dashboard-lint/page-stripped.html"
LINE = "dashboard-lint/"
ID = r"[A-Z][A-Z0-9]*(?:-[A-Z0-9]+)+"
HEADS = {
    None: r"^#### (" + ID + r") \u00b7 ",
    "near_spaces": r"^####  ?(" + ID + r") \u00b7 ",
    "near_five": r"^#{4,5} (" + ID + r") \u00b7 ",
    "near_hyphen": r"^#### (" + ID + r") [\u00b7-] ",
    "near_nospace": r"^#### (" + ID + r") ?\u00b7 ",
    "near_lower": r"^#### ([A-Za-z][A-Za-z0-9]*(?:-[A-Za-z0-9]+)+) \u00b7 ",
    "near_nohyphen": r"^#### ([A-Z][A-Z0-9]*(?:-[A-Z0-9]+)*) \u00b7 ",
    "near_indent": r"^ *#### (" + ID + r") \u00b7 ",
    "near_digit_first": r"^#### ([A-Z0-9][A-Z0-9]*(?:-[A-Z0-9]+)+) \u00b7 ",
    "near_trailing_hyphen": r"^#### ([A-Z][A-Z0-9]*(?:-[A-Z0-9]*)+) \u00b7 ",
    "near_bullet": r"^#### (" + ID + r") [\u00b7\u2022] ",
    "near_underscore": r"^#### ([A-Z][A-Z0-9_]*(?:-[A-Z0-9_]+)+) \u00b7 ",
    "near_nospace_after": r"^#### (" + ID + r") \u00b7",
}
HEAD = re.compile(HEADS.get(MUTANT, HEADS[None]))


class Refuse(Exception):
    pass


def refuse(why):
    raise Refuse(why)


def pair_ok(raw):
    return raw.count(BEGIN) == 1 and raw.count(END) == 1 and raw.index(BEGIN) < raw.index(END)


def strip(raw):
    if not pair_ok(raw):
        refuse("page needs exactly one begin and one end marker, in order")
    i = raw.index(BEGIN) + len(BEGIN)
    return raw[:i] + b"\n" + raw[raw.index(END):]


def read_file(path, what):
    try:
        with open(path, "rb") as f:
            return f.read()
    except OSError as e:
        refuse("cannot read %s: %s" % (what, e.strerror or type(e).__name__))


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def decode(raw):
    return raw.decode("utf-8", "replace" if MUTANT == "utf8_lax" else "strict")


# ---- lint ---------------------------------------------------------------------------------------
class Shapes(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.found = []

    def handle_starttag(self, tag, attrs):
        if MUTANT == "shapes_rect_only" and tag != "rect":
            return
        keep = [(k, v) for k, v in attrs if k in ("data-phase", "data-ring", "data-element")]
        if keep:
            self.found.append(keep)

    if MUTANT == "shapes_no_selfclose":
        def handle_startendtag(self, tag, attrs):
            pass


def shapes_of(text):
    if MUTANT == "regex_shapes":
        return [[(m.group(1), m.group(2))] for m in
                re.finditer(r'<[A-Za-z][^<>]*?\b(data-phase|data-ring|data-element)="([^"]*)"', text)]
    if MUTANT == "shapes_anywhere":
        return [[(m.group(1), m.group(2))] for m in
                re.finditer(r'\b(data-phase|data-ring|data-element)="([^"]*)"', text)]
    p = Shapes()
    p.feed(text)
    p.close()
    return p.found


def is_fence(line):
    s = line if MUTANT == "fence_unindented_only" else line.lstrip(" \t")
    marks = ("```",) if MUTANT == "fence_backtick_only" else ("~~~",) if MUTANT == "fence_tilde_only" else ("```", "~~~")
    if not s.startswith(marks):
        return False
    if MUTANT == "fence_no_info" and s.strip("`~") != "":
        return False
    return True


def heading_ids(text):
    ids, fenced = [], False
    for line in text.split("\n"):
        if is_fence(line):
            fenced = not fenced
            continue
        if fenced and MUTANT != "ignore_fences":
            continue
        m = HEAD.match(line)
        if m:
            ids.append(m.group(1))
    return ids


def ordered(values):
    if MUTANT == "dup_values":
        return sorted(values)
    values = set(values)
    if MUTANT == "numeric_sort" and all(v.isdigit() for v in values):
        return sorted(values, key=int)
    if MUTANT == "casefold_sort":
        return sorted(values, key=str.lower)
    return sorted(values)


def doc_names(folder):
    if not os.path.isdir(folder):
        return []
    if MUTANT == "docs_recursive":
        names = []
        for top, _dirs, files in os.walk(folder):
            names += [os.path.relpath(os.path.join(top, n), folder) for n in files if n.endswith(".md")]
        return sorted(names)
    if MUTANT == "docs_any_suffix":
        return sorted(n for n in os.listdir(folder) if os.path.isfile(os.path.join(folder, n)))
    if MUTANT == "docs_dirs":
        return sorted(n for n in os.listdir(folder) if n.endswith(".md"))
    return sorted(n for n in os.listdir(folder) if n.endswith(".md") and os.path.isfile(os.path.join(folder, n)))


MARK = "dashboard-lint: markers: need exactly one begin and one end marker, in order"


def lint(repo, typed, page):
    shown = os.path.realpath(page) if MUTANT == "page_resolved" else typed
    if MUTANT == "lint_writes":
        with open(os.path.join(repo, "lint.tmp"), "w") as f:
            f.write("x")
    try:
        text = decode(read_file(page, "page"))
    except Refuse:
        if MUTANT != "read_error_as_fault":
            raise
        sys.stderr.write(MARK + "\n")
        print(json.dumps({"ok": False, "page": shown, "faults": 1}))
        return 1
    folder = os.path.join(repo, "docs", "design")
    names = doc_names(folder)
    ids_list = []
    for n in names:
        ids_list += heading_ids(decode(read_file(os.path.join(folder, n), "design doc")))
    ids = set(ids_list)
    if MUTANT == "ledger_read":
        try:
            with open(os.path.join(repo, ".truth", "ledger.jsonl"), "rb") as f:
                for ln in f.read().split(b"\n"):
                    if ln.strip():
                        json.loads(ln.decode("utf-8"))
        except FileNotFoundError:
            pass
        except ValueError:
            refuse("ledger is not json")
    vals = {"data-phase": [], "data-ring": [], "data-element": []}
    for attrs in shapes_of(text):
        for k, v in attrs:
            vals[k].append(v)
    out = []
    raw = text.encode("utf-8")
    bad_marks = not pair_ok(raw)
    if MUTANT == "markers_loose":
        bad_marks = raw.count(BEGIN) == 0 and raw.count(END) == 0
    if bad_marks:
        out.append(MARK)
    if not vals["data-phase"]:
        out.append("dashboard-lint: no data-phase shape")
    grp_p = ['dashboard-lint: data-phase "%s" names no phase' % v for v in ordered(vals["data-phase"]) if v not in PHASES]
    grp_g = ['dashboard-lint: data-ring "%s" is not 0, 1, 2 or 3' % v
             for v in ordered(vals["data-ring"]) if v not in ("0", "1", "2", "3")]
    norm = (lambda v: v.strip().upper()) if MUTANT == "elem_loose" else (lambda v: v)
    grp_e = ['dashboard-lint: data-element "%s" names no design element' % v
             for v in ordered(vals["data-element"]) if norm(v) not in ids]
    id_order = ids_list if MUTANT in ("dup_ids", "ids_doc_order") else sorted(ids)
    grp_h = ["dashboard-lint: element %s has no shape" % i for i in id_order
             if i not in {norm(v) for v in vals["data-element"]}]
    grp_d = [] if names else ["dashboard-lint: no design docs under docs/design"]
    if MUTANT == "ring_first":
        out += grp_g + grp_p + grp_e + grp_h + grp_d
    elif MUTANT == "docs_line_early":
        out += grp_p + grp_g + grp_d + grp_e + grp_h
    else:
        out += grp_p + grp_g + grp_e + grp_h + grp_d
    if MUTANT == "stop_at_first":
        out = out[:1]
    for line in out:
        sys.stderr.write(line + "\n")
    print(json.dumps({"ok": not out, "page": shown, "faults": len(out)}))
    return 1 if out else 0


# ---- emit-stripped ------------------------------------------------------------------------------
def emit(repo, page):
    raw = read_file(page, "page")
    truth = os.path.join(repo, ".truth")
    gi = os.path.join(truth, ".gitignore")
    folder = os.path.join(truth, "dashboard-lint")
    copy = os.path.join(folder, "page-stripped.html")
    state = {"changed": True}

    def step1():
        try:
            with open(gi, "rb") as f:
                old = f.read().decode("utf-8", "replace")
            exists = True
        except FileNotFoundError:
            old, exists = "", False
        except OSError as e:
            refuse("cannot use .gitignore: %s" % (e.strerror or type(e).__name__))
        lines = old.splitlines() if MUTANT == "splitlines_lines" else old.split("\n")
        if MUTANT == "strip_lines":
            lines = [l.strip() for l in lines]
        have = LINE in lines
        if MUTANT == "loose_line":
            have = have or "dashboard-lint" in lines
        if MUTANT == "overwrite_ignore":
            new = LINE + "\n"
        elif not exists or (MUTANT == "empty_as_absent" and old == ""):
            new = "ledger.db\n" + LINE + "\n"
        elif have and MUTANT == "rewrite_ignore":
            new = old
        elif have and MUTANT != "append_blindly":
            return
        elif old == "":
            new = LINE + "\n"
        else:
            sep = "" if (old.endswith("\n") or MUTANT == "no_newline_fix") else "\n"
            new = old + sep + LINE + "\n"
        try:
            with open(gi, "w", encoding="utf-8", newline="") as f:
                f.write(new)
        except OSError as e:
            refuse("cannot write .gitignore: %s" % (e.strerror or type(e).__name__))

    if MUTANT == "ignore_before_check" and os.path.isdir(truth):
        step1()
    body = raw if MUTANT == "copy_whole_page" else strip(raw)
    strip(raw)
    if MUTANT == "makes_truth" and not os.path.lexists(truth):
        os.mkdir(truth)
    if not os.path.isdir(truth):
        refuse(".truth is not a folder")

    def step23():
        try:
            os.makedirs(folder, exist_ok=True)
            try:
                with open(copy, "rb") as f:
                    old = f.read()
                if (old == body and MUTANT != "rewrite_copy") or MUTANT == "keep_existing_copy":
                    state["changed"] = old != body
                    return
            except FileNotFoundError:
                pass
            with open(copy, "wb") as f:
                f.write(body)
        except OSError as e:
            if MUTANT == "swallow_io":
                return
            refuse("cannot write the copy: %s" % (e.strerror or type(e).__name__))

    if MUTANT == "copy_before_ignore":
        step23()
        step1()
    elif MUTANT == "ignore_before_check":
        if not os.path.exists(gi) or True:
            step1()
        step23()
    else:
        step1()
        step23()
    print(json.dumps({"ok": True, "out": COPY, "changed": state["changed"]}))
    return 0


# ---- write mode (the chips the lint lane reads) -------------------------------------------------
def replay(repo):
    path = os.path.join(repo, ".truth", "ledger.jsonl")
    rows = []
    with open(path, "rb") as f:
        data = f.read()
    for n, line in enumerate(data.split(b"\n"), 1):
        if not line.strip():
            continue
        try:
            rec = json.loads(line.decode("utf-8"))
        except ValueError:
            refuse("ledger line %d: not json" % n)
        rows.append(rec)
    return rows


def chip(color, state, reason=None):
    return {"color": color, "state": state, "reason": reason,
            "text": state if reason is None else state + ": " + reason}


def stale(reason):
    return chip("amber", "stale", reason)


def gate_chip(row, repo, stage, page_raw):
    if row is None:
        return chip("grey", "not run")
    if row.get("status") == "fail":
        return chip("red", "failed")
    try:
        pairs = json.loads(row["inputs"])
        assert isinstance(pairs, list)
        ok = [p for p in pairs if isinstance(p, dict) and isinstance(p.get("path"), str)
              and isinstance(p.get("sha256"), str)]
        if MUTANT == "lenient_parse":
            pairs = ok
        else:
            assert len(ok) == len(pairs)
    except (ValueError, KeyError, TypeError, AssertionError):
        return stale("inputs not parsed")
    paths = sorted({p["path"] for p in pairs}, reverse=(MUTANT == "paths_reversed"))
    if stage == "dashboard-lint" and COPY not in paths and MUTANT != "no_copy_rule":
        return stale("inputs not parsed")
    stored = {p["path"]: p["sha256"] for p in pairs}
    root = os.path.realpath(repo)
    for p in paths:
        if stage == "dashboard-lint" and p == COPY:
            if MUTANT == "copy_skipped":
                continue
            if MUTANT == "chip_whole_page":
                cur = sha(page_raw)
            elif MUTANT == "chip_copy_on_disk":
                full = os.path.join(repo, p)
                if not os.path.isfile(full):
                    return stale("input missing " + p)
                try:
                    with open(full, "rb") as f:
                        cur = sha(f.read())
                except OSError:
                    return stale("input unreadable " + p)
            else:
                try:
                    cur = sha(strip(page_raw))
                except Refuse:
                    return stale("input unreadable " + p)
        elif MUTANT == "chip_ignore_docs":
            continue
        else:
            full = os.path.join(repo, p)
            real = os.path.realpath(full)
            if os.path.isabs(p) or ".." in p.split("/") or not (real == root or real.startswith(root + os.sep)):
                return stale("input outside repo")
            if not os.path.isfile(full):
                return stale("input missing " + p)
            try:
                with open(full, "rb") as f:
                    cur = sha(f.read())
            except OSError:
                return stale("input unreadable " + p)
        if cur != stored[p]:
            return stale("input changed " + p)
    if MUTANT == "chip_new_docs":
        folder = os.path.join(repo, "docs", "design")
        for n in sorted(os.listdir(folder)) if os.path.isdir(folder) else []:
            rel = "docs/design/" + n
            if n.endswith(".md") and rel not in stored:
                return stale("input changed " + rel)
    digest = hashlib.sha256("\n".join("%s %s" % (p, stored[p]) for p in sorted(paths)).encode()).hexdigest()
    if digest != row.get("input_hash"):
        return stale("input hash differs")
    return chip("green", "passed")


def E(obj):
    text = json.dumps(obj, sort_keys=True, separators=(",", ":"), ensure_ascii=True)
    return text.replace("<", "\\u003c").replace(">", "\\u003e").replace("&", "\\u0026")


def write_mode(repo, typed, page, slugs):
    raw = read_file(page, "page")
    strip(raw)
    rows = replay(repo)
    gates = [r for r in rows if r.get("op") == "gate"]
    if not slugs:
        slugs = sorted({r["slug"] for r in rows if isinstance(r.get("slug"), str)})
    if not slugs:
        refuse("no slug")
    out = []
    for s in slugs:
        phases = {}
        for ph in PHASES:
            if ph in GATE_PHASES:
                mine = [r for r in gates if r.get("slug") == s and r.get("stage") == ph]
                latest = max(mine, key=lambda r: r["id"]) if mine else None
                phases[ph] = gate_chip(latest, repo, ph, raw)
            else:
                phases[ph] = chip("grey", "not run")
        out.append({"slug": s, "phases": phases, "rings": {str(i): "grey" for i in range(4)}})
    block = {"schema": "truth-build-dashboard/1", "ledger_time": None, "phases": PHASES, "slugs": out,
             "combined": {}, "other_rows": []}
    i = raw.index(BEGIN) + len(BEGIN)
    new = raw[:i] + b'\n<script type="application/json" id="build-data">' + E(block).encode() + b"</script>\n" + raw[raw.index(END):]
    changed = new != raw
    if changed:
        with open(page, "wb") as f:
            f.write(new)
    print(json.dumps({"ok": True, "out": typed, "changed": changed}))
    return 0


def main(argv):
    repo = page = mode = None
    slugs = []
    i = 0
    while i < len(argv):
        a = argv[i]
        if a in ("--repo", "--page", "--slug") and i + 1 < len(argv):
            v = argv[i + 1]
            i += 2
            if a == "--repo":
                if repo is not None:
                    refuse("usage: repeated --repo")
                repo = v
            elif a == "--page":
                if page is not None:
                    refuse("usage: repeated --page")
                page = v
            else:
                slugs.append(v)
        elif a in ("--check", "--lint", "--emit-stripped"):
            if mode is not None:
                refuse("usage: one mode flag only")
            mode = a
            i += 1
        else:
            refuse("usage: unknown argument")
    if repo is None or page is None or not os.path.isdir(repo):
        refuse("usage: --repo <dir> --page <path>")
    if slugs and mode in ("--lint", "--emit-stripped"):
        refuse("usage: --slug belongs to write mode and --check")
    if mode == "--check":
        refuse("this double has no --check")
    path = page if os.path.isabs(page) else os.path.join(repo, page)
    if mode == "--lint":
        return lint(repo, page, path)
    if mode == "--emit-stripped":
        return emit(repo, path)
    return write_mode(repo, page, path, slugs)


if __name__ == "__main__":
    try:
        sys.exit(main(sys.argv[1:]))
    except Refuse as e:
        sys.stdout.flush()
        sys.stderr.write("dashboard.py: %s\n" % str(e).replace("\n", " "))
        sys.exit(2)
    except UnicodeDecodeError:
        sys.stderr.write("dashboard.py: input is not UTF-8\n")
        sys.exit(2)
'''
MUT_MARK = "MUTANT = None  # @@MUTANT@@"


def ref_src(mutant=None):
    assert REF_SRC.count(MUT_MARK) == 1
    return REF_SRC.replace(MUT_MARK, f"MUTANT = {mutant!r}")


def fails(fn, *args):
    """True when the check raises a test failure (an assert or pytest.fail); any other error goes up."""
    try:
        fn(*args)
    except (AssertionError, pytest.fail.Exception):
        return True
    return False


# ======================================================================================================================
# C-DASH-39: the dashboard-lint chip hashes the strip of the live page for COPY and reads every other input from disk
# ======================================================================================================================
RECT = b'<rect data-element="Q-ELEM-1"></rect>\n'
RECT_EDIT = b'<rect data-element="Q-ELEM-1" fill="red"></rect>\n'
DOCA = "docs/design/a.md"
RPAGE = "acme/" + PAGE  # snapshot keys are relative to T, and R is T/acme
STALE_COPY = "stale: input changed " + COPY
STALE_DOCA = "stale: input changed " + DOCA
NOT_PARSED = "stale: inputs not parsed"
COPY_STATES = ["absent", "junk", "dir", "fifo", "mode000", "link-out", "link-dangling"]
DOC_VARIANTS = ["changed", "missing", "dir", "unreadable"]
OUTSIDE = ["dotdot", "absolute", "link"]


def pairs_json(items):
    return json.dumps([{"path": p, "sha256": h} for p, h in items])


def stored_paths(stored):
    try:
        rows = json.loads(stored)
    except (TypeError, ValueError):
        return []
    if not isinstance(rows, list):
        return []
    return [e["path"] for e in rows if isinstance(e, dict) and isinstance(e.get("path"), str)]


def chip_page(w):
    """The claim's scope: the starter copy plus one rect with a data-element, right before the begin marker."""
    raw = w.starter()
    assert pair_ok(raw), "the starter has no single marker pair"
    i = raw.index(BEGIN)
    return raw[:i] + RECT + raw[i:]


def edit_picture(page):
    out = page.replace(RECT, RECT_EDIT)
    assert out != page and strip(out) != strip(page), "the picture edit changed nothing"
    return out


def b39(w):
    """The repo of the claim's scope: the page lints clean, and a real lint row (gate_phase.py) follows --emit-stripped."""
    w.need()
    w.fresh_repo()
    page = chip_page(w)
    w.put(PAGE, page)
    w.put(DOCA, DOC_A)
    assert lint_expect(page, {"a.md": DOC_A.encode()}) == ("lines", []), "the base page does not lint clean (oracle)"
    w.init_truth()
    rc, out, err, d = w.observe("--repo", w.R, "--page", PAGE, "--emit-stripped")
    assert rc == 0, f"--emit-stripped exit {rc}: {err!r}"
    assert (w.R / COPY).read_bytes() == strip(page), "the copy is not the strip of the page"
    w.gate("dashboard-lint", [COPY, DOCA], w.lint_checker())
    stored = {e["path"]: e["sha256"] for e in json.loads(w.last_gate("dashboard-lint")["inputs"])}
    assert stored == {COPY: sha(strip(page)), DOCA: sha(DOC_A.encode())}, f"stored inputs differ from the oracle: {stored}"
    return page


def only_page(d):
    assert set(d) <= {RPAGE}, f"write mode changed paths besides the page: {d}"


def write_run(w, pre=None):
    """Reset the page to `pre` when given, run write mode db-free, read the chip back from the page (E3)."""
    if pre is not None:
        w.put(PAGE, pre)
    rc, out, err, d = w.observe("--repo", w.R, "--page", PAGE, "--slug", "acme")
    assert rc == 0, f"write mode exit {rc}: {err!r}"
    raw = (w.R / PAGE).read_bytes()
    mine = [e for e in read_block(raw)["slugs"] if e["slug"] == "acme"]
    assert len(mine) == 1, "the block holds no single acme entry"
    return {"raw": raw, "chip": mine[0]["phases"]["dashboard-lint"], "delta": d}


def read39(w, text, pre=None):
    """One write run. The chip must meet the rules (judge_chip: the strip of the page, every other input read from
    disk by this file's oracle) and read exactly `text`; the run must change the page and nothing else."""
    run = write_run(w, pre)
    only_page(run["delta"])
    row = w.last_gate("dashboard-lint")
    files = files_of(w.R, [p for p in stored_paths(row["inputs"]) if p != COPY])
    bad = judge_chip(row["inputs"], run["raw"].decode("utf-8"), files, run["chip"])
    assert not bad, "; ".join(bad)
    assert run["chip"]["text"] == text, f"chip text {run['chip']['text']!r}, want {text!r}"
    return run


def degrade(w, state):
    p = w.R / COPY
    if state == "absent":
        p.unlink()
    elif state == "junk":
        p.write_bytes(b"junk\n")
    elif state == "dir":
        p.unlink()
        p.mkdir()
    elif state == "fifo":
        p.unlink()
        os.mkfifo(p)
    elif state == "mode000":
        need_user()
        os.chmod(p, 0)
    elif state == "link-out":
        other = w.T / "elsewhere.html"
        other.write_bytes(b"elsewhere\n")
        p.unlink()
        os.symlink(str(other), str(p))
    elif state == "link-dangling":
        p.unlink()
        os.symlink(str(w.T / "no-such-file"), str(p))
    else:
        raise AssertionError(state)


# ---- the eight cases of the spec ---------------------------------------------------------------------------------
def check39_spec_green(w):
    b39(w)
    run = read39(w, "passed")
    assert (run["chip"]["color"], run["chip"]["state"]) == ("green", "passed")


def check39_spec_data_only(w):
    page = b39(w)
    one = read39(w, "passed")
    w.gate("test", [".truth/.gitignore"], [sys.executable, "-c", "pass"])  # a new row: the data region moves, the picture stays
    two = read39(w, "passed")  # the live page now holds the block of run one
    three = read39(w, "passed")
    assert one["raw"] != two["raw"], "the new row left the data region as it was"
    assert strip(one["raw"]) == strip(two["raw"]) == strip(page), "a write moved more than the data region"
    assert three["raw"] == two["raw"], "a second render of the same ledger and page moved bytes"


def check39_spec_picture_edit(w):
    page = b39(w)
    edited = edit_picture(page)
    run = read39(w, STALE_COPY, pre=edited)
    assert run["chip"]["color"] == "amber"
    assert (w.R / COPY).read_bytes() == strip(page) != strip(edited), "the copy moved or matches the new picture"


def check39_spec_new_row_green(w):
    page = b39(w)
    edited = edit_picture(page)
    read39(w, STALE_COPY, pre=edited)
    rc, out, err, d = w.observe("--repo", w.R, "--page", PAGE, "--emit-stripped")
    assert rc == 0, f"--emit-stripped exit {rc}: {err!r}"
    assert (w.R / COPY).read_bytes() == strip(edited), "the new copy is not the strip of the edited page"
    w.gate("dashboard-lint", [COPY, DOCA], w.lint_checker())
    read39(w, "passed")


def check39_spec_copy_deleted(w):
    b39(w)
    (w.R / COPY).unlink()
    read39(w, "passed")
    assert not os.path.lexists(w.R / COPY), "write mode recreated the copy"


def check39_spec_doc_edit(w):
    b39(w)
    w.put(DOCA, DOC_A + "more\n")
    run = read39(w, STALE_DOCA)
    assert run["chip"]["color"] == "amber"


def check39_spec_copy_deleted_edited(w):
    page = b39(w)
    (w.R / COPY).unlink()
    run = read39(w, STALE_COPY, pre=edit_picture(page))
    assert "missing" not in run["chip"]["text"] and "unreadable" not in run["chip"]["text"]


def check39_spec_docs_only(w):
    b39(w)
    w.gate("dashboard-lint", [DOCA], w.lint_checker())
    run = read39(w, NOT_PARSED)
    assert run["chip"]["color"] == "amber"


# ---- rows whose stored inputs name no COPY, or do not parse ------------------------------------------------------
HAND_INPUTS = {  # kind -> the `inputs` text of a hand-written passing row; none of them reads green
    "empty-list": lambda page: "[]",
    "nonsense": lambda page: "nonsense",
    "empty-string": lambda page: "",
    "object": lambda page: "{}",
    "list-of-ints": lambda page: "[1, 2]",
    "no-sha": lambda page: json.dumps([{"path": COPY}, {"path": DOCA, "sha256": sha(DOC_A.encode())}]),
    "int-sha": lambda page: json.dumps([{"path": COPY, "sha256": 5}]),
    "int-path": lambda page: json.dumps([{"path": 5, "sha256": "x"}]),
    "dotted-copy": lambda page: pairs_json([("./" + COPY, sha(strip(page))), (DOCA, sha(DOC_A.encode()))]),
    "junk-element": lambda page: json.dumps([{"path": COPY, "sha256": sha(strip(page))}, 5]),
    "doc-no-sha": lambda page: json.dumps([{"path": COPY, "sha256": sha(strip(page))}, {"path": DOCA}]),
    "doc-int-sha": lambda page: json.dumps([{"path": COPY, "sha256": sha(strip(page))}, {"path": DOCA, "sha256": 5}]),
}


def check39_not_parsed(w, kind):
    page = b39(w)
    read39(w, "passed")  # control: the same repo reads green before the hand row
    w.hand_row(inputs=HAND_INPUTS[kind](page))
    run = read39(w, NOT_PARSED)
    assert run["chip"]["color"] == "amber"


# ---- the copy never opened: absent, junk, directory, FIFO, mode 000, links ----------------------------------------
def check39_copy_state(w, state):
    page = b39(w)
    edited = edit_picture(page)
    cases = (("passed", page), (STALE_COPY, edited))
    base = {t: read39(w, t, pre=p)["raw"] for t, p in cases}  # the pages written beside an intact copy
    degrade(w, state)
    for t, p in cases:
        run = read39(w, t, pre=p)  # the run changes the page only: the copy path keeps its kind, mode and bytes
        assert run["raw"] == base[t], f"the page differs from the page written beside an intact copy ({state})"


# ---- every other stored input is read from disk -------------------------------------------------------------------
def check39_doc_input(w, variant):
    b39(w)
    doc = w.R / DOCA
    read39(w, "passed")
    if variant == "changed":
        doc.write_text(DOC_A + "more\n", encoding="utf-8")
        read39(w, STALE_DOCA)
    elif variant == "missing":
        doc.unlink()
        read39(w, "stale: input missing " + DOCA)
    elif variant == "dir":
        doc.unlink()
        doc.mkdir()
        read39(w, "stale: input missing " + DOCA)  # no regular file: a directory reads missing
    elif variant == "unreadable":
        need_user()
        os.chmod(doc, 0)
        read39(w, "stale: input unreadable " + DOCA)
        os.chmod(doc, 0o644)
        read39(w, "passed")
    else:
        raise AssertionError(variant)


def check39_doc_outside(w, how):
    page = b39(w)
    read39(w, "passed")  # control: the same repo reads green before the change
    outside = w.T / "outside.md"
    outside.write_text(DOC_A, encoding="utf-8")  # the same bytes as a.md: only the place differs
    if how == "link":
        (w.R / DOCA).unlink()
        os.symlink(str(outside), str(w.R / DOCA))
    else:
        name = "../outside.md" if how == "dotdot" else str(outside)
        items = [(name, sha(DOC_A.encode())), (COPY, sha(strip(page))), (DOCA, sha(DOC_A.encode()))]
        w.hand_row(inputs=pairs_json(items))
    run = read39(w, "stale: input outside repo")
    assert "outside.md" not in run["chip"]["text"], "reason 2 printed the path"


def check39_doc_added(w):
    b39(w)
    w.put("docs/design/b.md", "# More\n\n#### Q-ELEM-2 " + DOT + " Other\n")
    read39(w, "passed")


def check39_picture_and_doc(w):
    page = b39(w)
    w.put(DOCA, DOC_A + "more\n")
    read39(w, STALE_COPY, pre=edit_picture(page))  # `.` sorts before `d`: COPY is named, not the doc


CHECKS39 = {
    "spec_green": check39_spec_green,
    "spec_data_only": check39_spec_data_only,
    "spec_picture_edit": check39_spec_picture_edit,
    "spec_new_row_green": check39_spec_new_row_green,
    "spec_copy_deleted": check39_spec_copy_deleted,
    "spec_doc_edit": check39_spec_doc_edit,
    "spec_copy_deleted_edited": check39_spec_copy_deleted_edited,
    "spec_docs_only": check39_spec_docs_only,
    "doc_added": check39_doc_added,
    "picture_and_doc": check39_picture_and_doc,
}
for _k in HAND_INPUTS:
    CHECKS39["not_parsed_" + _k] = (lambda k: lambda w: check39_not_parsed(w, k))(_k)
for _s in COPY_STATES:
    CHECKS39["copy_" + _s] = (lambda s: lambda w: check39_copy_state(w, s))(_s)
for _v in DOC_VARIANTS:
    CHECKS39["doc_" + _v] = (lambda v: lambda w: check39_doc_input(w, v))(_v)
for _o in OUTSIDE:
    CHECKS39["doc_outside_" + _o] = (lambda o: lambda w: check39_doc_outside(w, o))(_o)


# ---- the tests: the real script ---------------------------------------------------------------------------------
def test_c_dash_39_spec_green(world):
    """C-DASH-39: spec case 1 - a passing lint row written by gate_phase.py after --emit-stripped reads green. @claim C-DASH-39"""
    check39_spec_green(world())


def test_c_dash_39_spec_data_only_write_stays_green(world):
    """C-DASH-39: spec case 2 - a write that changed only the data region keeps the chip green (strip, not the whole page). @claim C-DASH-39"""
    check39_spec_data_only(world())


def test_c_dash_39_spec_picture_edit_reads_changed_copy(world):
    """C-DASH-39: spec case 3 - a rect attribute edit with the copy untouched reads `input changed` on COPY. @claim C-DASH-39"""
    check39_spec_picture_edit(world())


def test_c_dash_39_spec_new_copy_and_row_green(world):
    """C-DASH-39: spec case 4 - green after --emit-stripped and a new passing row. @claim C-DASH-39"""
    check39_spec_new_row_green(world())


def test_c_dash_39_spec_copy_deleted_green(world):
    """C-DASH-39: spec case 5 - green with the copy deleted and the picture unchanged. @claim C-DASH-39"""
    check39_spec_copy_deleted(world())


def test_c_dash_39_spec_doc_edit_reads_changed_doc(world):
    """C-DASH-39: spec case 6 - an edit to docs/design/a.md reads `input changed docs/design/a.md`. @claim C-DASH-39"""
    check39_spec_doc_edit(world())


def test_c_dash_39_spec_copy_deleted_picture_edited(world):
    """C-DASH-39: spec case 7 - copy deleted and picture edited reads `input changed` on COPY, never `input missing`. @claim C-DASH-39"""
    check39_spec_copy_deleted_edited(world())


def test_c_dash_39_spec_docs_only_row_not_parsed(world):
    """C-DASH-39: spec case 8 - a passing row naming only design docs reads amber `inputs not parsed`. @claim C-DASH-39"""
    check39_spec_docs_only(world())


@pytest.mark.parametrize("kind", sorted(HAND_INPUTS))
def test_c_dash_39_rows_without_copy_read_not_parsed(world, kind):
    """C-DASH-39: a passing row whose stored inputs fail reason 1 or name no COPY (spelled exactly) reads `inputs not parsed`. @claim C-DASH-39"""
    check39_not_parsed(world(), kind)


@pytest.mark.parametrize("state", COPY_STATES)
def test_c_dash_39_copy_file_never_opened(world, state):
    """C-DASH-39: the file at COPY (absent, junk, directory, FIFO, mode 000, links) changes no byte of the page, never hangs. @claim C-DASH-39"""
    check39_copy_state(world(), state)


@pytest.mark.parametrize("variant", DOC_VARIANTS)
def test_c_dash_39_design_doc_read_from_disk(world, variant):
    """C-DASH-39: a stored design doc input is read from disk under reasons 3 to 5 (changed, missing, directory, unreadable). @claim C-DASH-39"""
    check39_doc_input(world(), variant)


@pytest.mark.parametrize("how", OUTSIDE)
def test_c_dash_39_input_outside_repo_hides_path(world, how):
    """C-DASH-39: a stored input outside the repo (dot-dot, absolute, link) reads `input outside repo`, path never printed. @claim C-DASH-39"""
    check39_doc_outside(world(), how)


def test_c_dash_39_doc_added_after_row_changes_nothing(world):
    """C-DASH-39: a design doc added after the row (docs/design/b.md) leaves the chip green. @claim C-DASH-39"""
    check39_doc_added(world())


def test_c_dash_39_picture_and_doc_edit_name_copy(world):
    """C-DASH-39: a picture edit and a doc edit together name COPY, since `.` sorts before `d`. @claim C-DASH-39"""
    check39_picture_and_doc(world())


# ======================================================================================================================
# C-DASH-40: `--lint` finds the design docs, the element headings (fences) and the shapes (html.parser)
# ======================================================================================================================
STATES = ("absent", "not-json", "good")  # `.truth/` absent, a ledger holding `not json`, a ledger that replays clean
MARKS = {
    "ok": BEGIN + b"\n" + END + b"\n",
    "none": b"",
    "begin-only": BEGIN + b"\n",
    "end-only": END + b"\n",
    "reversed": END + b"\n" + BEGIN + b"\n",
    "two-begins": BEGIN + b"\n" + BEGIN + b"\n" + END + b"\n",
    "two-ends": BEGIN + b"\n" + END + b"\n" + END + b"\n",
    "two-pairs": BEGIN + b"\n" + END + b"\n" + BEGIN + b"\n" + END + b"\n",
    "block": BEGIN + b'\n<script type="application/json" id="build-data">{"s": "<rect data-phase=\\"nope\\">"}</script>\n'
    + END + b"\n",
}
GOOD_SHAPE = '<g data-phase="spec" data-ring="1"></g>\n'
ELEM1_SHAPE = '<g data-element="Q-ELEM-1"></g>\n'
E1 = "dashboard-lint: element Q-ELEM-1 has no shape"
KINDS = ["rect", "g", "path", "circle", "text", "div"]
HERE_DOC = "docs/design/"


def L_phase(v):
    return f'dashboard-lint: data-phase "{v}" names no phase'


def L_ring(v):
    return f'dashboard-lint: data-ring "{v}" is not 0, 1, 2 or 3'


def L_elem(v):
    return f'dashboard-lint: data-element "{v}" names no design element'


def L_none(i):
    return f"dashboard-lint: element {i} has no shape"


def lint_page(before="", marks="ok", after=""):
    enc = lambda s: s if isinstance(s, bytes) else s.encode("utf-8")
    return b"<!doctype html>\n<title>acme</title>\n" + enc(before) + MARKS[marks] + enc(after)


def head(i, title="Title"):
    return f"#### {i} {DOT} {title}\n"


# ---- one lint case: build R, run under each ledger state, judge every run with this file's oracle ----------------
def build_lint_repo(w, page, docs=None, extras=None, page_rel=PAGE, good=False):
    """R holds the page (bytes), the design docs {name: text} and extra paths {rel: bytes, or None for a folder}."""
    if good:
        w.good_ledger_template()  # builds T/truth-good once; it wipes R, so it goes first
    w.fresh_repo()
    if page is not None:
        w.put(page_rel, page)
    for name, text in sorted((docs or {}).items()):
        w.put(HERE_DOC + name, text)
    for rel, data in sorted((extras or {}).items()):
        if data is None:
            (w.R / rel).mkdir(parents=True, exist_ok=True)
        else:
            w.put(rel, data)


def set_state(w, state):
    truth = w.R / ".truth"
    if os.path.lexists(truth):
        shutil.rmtree(truth)
    if state == "not-json":
        truth.mkdir()
        (truth / "ledger.jsonl").write_bytes(b"not json\n")
    elif state == "ledger-dir":
        (truth / "ledger.jsonl").mkdir(parents=True)
    elif state == "good":
        shutil.copytree(w.T / "truth-good", truth)
    else:
        assert state == "absent", state


def lint_runs(w, typed, states):
    runs = []
    for s in states:
        set_state(w, s)
        rc, out, err, d = w.observe("--repo", w.R, "--page", typed, "--lint")
        runs.append({"state": s, "rc": rc, "out": out, "err": err, "delta": d})
    return runs


def lint_case(w, page, docs, want, extras=None, typed=None, states=("absent",), page_rel=PAGE, mutate=None):
    """want: the exact stderr lines the case must give (the case is built so they stay few and named: T2), or the
    word "exit2". The oracle on the files the test wrote must agree with `want` before any run."""
    w.need()
    typed = page_rel if typed is None else typed
    build_lint_repo(w, page, docs, extras, page_rel, "good" in states)
    if mutate is not None:
        mutate(w)
    kind, got = lint_expect(page_on_disk(w.R, typed), docs_on_disk(w.R))
    if want == "exit2":
        assert kind == "exit2", f"the case does not read as an exit 2 case: {got}"
    else:
        assert (kind, got) == ("lines", want), f"the case does not give its planned lines: {kind} {got}"
    runs = lint_runs(w, typed, states)
    bad = judge_runs(page_on_disk(w.R, typed), docs_on_disk(w.R), typed, runs)
    assert not bad, "; ".join(bad)
    return runs


# ---- element headings: near misses, fences --------------------------------------------------------------------------
NEAR = {  # one character off the heading rule each; the id sits in each, so a wrong accept names it
    "two-spaces-after-signs": f"####  Q-ELEM-2 {DOT} Title",
    "five-signs": f"##### Q-ELEM-3 {DOT} Title",
    "hyphen-for-dot": "#### Q-ELEM-4 - Title",
    "no-space-before-dot": f"#### Q-ELEM-5{DOT} Title",
    "lower-case-id": f"#### q-elem-6 {DOT} Title",
    "id-without-hyphen": f"#### QELEM7 {DOT} Title",
    "no-space-after-dot": f"#### Q-ELEM-8 {DOT}Title",
    "indented": f" #### Q-ELEM-9 {DOT} Title",
    "digit-first-id": f"#### 1-ELEM {DOT} Title",
    "trailing-hyphen-id": f"#### Q-ELEM- {DOT} Title",
    "bullet-for-dot": "#### Q-ELEM-11 • Title",
    "mixed-case-id": f"#### Q-Elem-12 {DOT} Title",
    "underscore-id": f"#### Q_ELEM-13 {DOT} Title",
}
FENCES = {
    "backtick": "```",
    "backtick-info": "```text",
    "backtick-indent": "  ```",
    "backtick-indent-info": "  ```python",
    "backtick-tab": "\t```",
    "backtick-four": "````",
    "tilde": "~~~",
    "tilde-info": "~~~text",
    "tilde-indent": "  ~~~",
    "tilde-indent-info": "  ~~~ md",
    "tilde-tab": "\t~~~",
}


def check40_near(w, name):
    doc = f"# Design\n\n{NEAR[name]}\n\n" + head("Q-ELEM-1", "Real")
    lint_case(w, lint_page(GOOD_SHAPE), {"a.md": doc}, [E1])


def check40_fence(w, form):
    opener = FENCES[form]
    closer = opener[: len(opener) - len(opener.lstrip())] + opener.lstrip()[:3]
    doc = f"# Design\n\n{opener}\n" + head("Q-ELEM-3", "Hidden") + f"{closer}\n\n" + head("Q-ELEM-1", "Real")
    lint_case(w, lint_page(GOOD_SHAPE), {"a.md": doc}, [E1])


def check40_fence_per_doc(w):
    docs = {"a.md": "# A\n\n" + head("Q-ELEM-1", "One") + "\n```\n" + head("Q-ELEM-3", "Hidden"),  # never closes
            "b.md": "# B\n\n" + head("Q-ELEM-2", "Two")}
    lint_case(w, lint_page(GOOD_SHAPE), docs, [E1, L_none("Q-ELEM-2")])


# ---- design docs: regular files docs/design/*.md, no subfolders ----------------------------------------------------
DOC_REAL = "# Design\n\n" + head("Q-ELEM-1", "Real")
DOC_OTHER = "# Other\n\n" + head("Q-ELEM-7", "Other")
DISCOVERY = ["subfolder", "folder-named-md", "txt-file", "md-beside-docs", "only-non-docs", "empty-folder", "no-folder"]


def check40_discovery(w, variant):
    docs, extras, want, page_rel = {"a.md": DOC_REAL}, {}, [E1], PAGE
    if variant == "subfolder":
        extras = {"docs/design/sub/x.md": DOC_OTHER.encode()}
    elif variant == "folder-named-md":
        extras = {"docs/design/d.md": None}
    elif variant == "txt-file":
        extras = {"docs/design/notes.txt": DOC_OTHER.encode()}
    elif variant == "md-beside-docs":
        extras = {"docs/other.md": DOC_OTHER.encode()}
    elif variant == "only-non-docs":
        docs, want = {}, [NODOC]
        extras = {"docs/design/sub/x.md": DOC_OTHER.encode(), "docs/design/d.md": None,
                  "docs/design/notes.txt": DOC_OTHER.encode(), "docs/other.md": DOC_OTHER.encode()}
    elif variant == "empty-folder":
        docs, want, page_rel = {}, [NODOC], "site/dash.html"
        extras = {"docs/design": None}
    elif variant == "no-folder":
        docs, want, page_rel = {}, [NODOC], "site/dash.html"
    else:
        raise AssertionError(variant)
    lint_case(w, lint_page(GOOD_SHAPE), docs, want, extras=extras, page_rel=page_rel)


def check40_three_docs(w):
    """Ids interleave over three docs; the lines go by id in code point order, each id once, not by doc order."""
    docs = {"a.md": "# A\n\n" + head("Q-ELEM-2") + head("Q-ELEM-6"),
            "b.md": "# B\n\n" + head("Q-ELEM-1") + head("Q-ELEM-5"),
            "c.md": "# C\n\n" + head("Q-ELEM-3") + head("Q-ELEM-4") + head("Q-ELEM-2") + head("Q-ELEM-9") + head("Q-ELEM-10")}
    page = lint_page(GOOD_SHAPE + '<g data-element="Q-ELEM-5"></g>\n')
    want = [L_none(i) for i in ("Q-ELEM-1", "Q-ELEM-10", "Q-ELEM-2", "Q-ELEM-3", "Q-ELEM-4", "Q-ELEM-6", "Q-ELEM-9")]
    lint_case(w, page, docs, want)


# ---- shapes: every start or self-closing tag, as html.parser reports it --------------------------------------------
def check40_tag_kinds(w):
    body, ph, rg, el = GOOD_SHAPE + ELEM1_SHAPE, [], [], []
    for k in KINDS:
        for form in ("pair", "self"):
            tag = f"{k}-{form}"
            ph.append(f"ph-{tag}")
            rg.append(f"rg-{tag}")
            el.append(f"X-{tag.upper()}")
            attrs = f'data-phase="ph-{tag}" data-ring="rg-{tag}" data-element="X-{tag.upper()}"'
            body += f"<{k} {attrs}></{k}>\n" if form == "pair" else f"<{k} {attrs}/>\n"
    want = [L_phase(v) for v in sorted(ph)] + [L_ring(v) for v in sorted(rg)] + [L_elem(v) for v in sorted(el)]
    lint_case(w, lint_page(body), {"a.md": DOC_A}, want)


def check40_not_shapes(w):
    body = (GOOD_SHAPE + ELEM1_SHAPE
            + "<script>var s = '<rect data-phase=\"nope\">';</script>\n"
            + "<style>[data-ring=\"9\"] { fill: red }</style>\n"
            + '<!-- <rect data-element="Q-ELEM-9"> -->\n'
            + "<p title='<rect data-phase=\"nope2\">'>shown &lt;rect data-element=\"Q-ELEM-8\"&gt;</p>\n"
            + '<g></g data-phase="nope3">\n')
    lint_case(w, lint_page(body, "block"), {"a.md": DOC_A}, [])  # the data block of a built page holds shape text too


def check40_names_fold(w):
    body = (GOOD_SHAPE + ELEM1_SHAPE + '<rect DATA-PHASE="nope"></rect>\n<RECT Data-Ring=\'9\'/>\n'
            + '<g DATA-ELEMENT="Q-ELEM-7"></g>\n')
    lint_case(w, lint_page(body), {"a.md": DOC_A}, [L_phase("nope"), L_ring("9"), L_elem("Q-ELEM-7")])


def check40_char_refs(w):
    body = (GOOD_SHAPE + '<rect data-phase="sp&#101;c"/>\n<rect data-phase="n&#111;pe"/>\n'
            + '<rect data-phase="a&amp;b"/>\n<rect data-ring="&#x34;"/>\n<rect data-element="Q-ELEM-&#49;"/>\n')
    lint_case(w, lint_page(body), {"a.md": DOC_A}, [L_phase("a&b"), L_phase("nope"), L_ring("4")])


def check40_quote_styles(w):
    body = (GOOD_SHAPE + ELEM1_SHAPE + "<g data-phase='single'></g>\n<g data-phase=bare></g>\n"
            + '<g data-phase = "spaced"></g>\n<g\n   data-phase="split"\n></g>\n')
    lint_case(w, lint_page(body), {"a.md": DOC_A}, [L_phase(v) for v in ("bare", "single", "spaced", "split")])


def check40_elem_values(w):
    """A data-element value names a design element only when it equals an id: no case fold, no trim, no prefix."""
    body = (GOOD_SHAPE + ELEM1_SHAPE + '<g data-element="q-elem-1"></g>\n<g data-element="Q-ELEM-1 "></g>\n'
            + '<g data-element=" Q-ELEM-1"></g>\n<g data-element="Q-ELEM"></g>\n<g data-element=""></g>\n'
            + '<g data-element="Q-ELEM-1,Q-ELEM-2"></g>\n')
    want = [L_elem(v) for v in ("", " Q-ELEM-1", "Q-ELEM", "Q-ELEM-1 ", "Q-ELEM-1,Q-ELEM-2", "q-elem-1")]
    lint_case(w, lint_page(body), {"a.md": DOC_A}, want)


def check40_crlf(w):
    """A doc with CRLF line ends: a fence line and a heading read as they do with LF."""
    doc = ("# Design\r\n\r\n```\r\n" + head("Q-ELEM-3", "Hidden").rstrip("\n") + "\r\n```\r\n\r\n"
           + head("Q-ELEM-1", "Real").rstrip("\n") + "\r\n")
    lint_case(w, lint_page(GOOD_SHAPE), {"a.md": doc.encode("utf-8")}, [E1])


CHECKS40 = {"elem_values": check40_elem_values, "crlf": check40_crlf, "fence_per_doc": check40_fence_per_doc, "three_docs": check40_three_docs, "tag_kinds": check40_tag_kinds,
            "not_shapes": check40_not_shapes, "names_fold": check40_names_fold, "char_refs": check40_char_refs,
            "quote_styles": check40_quote_styles}
for _n in NEAR:
    CHECKS40["near_" + _n] = (lambda n: lambda w: check40_near(w, n))(_n)
for _f in FENCES:
    CHECKS40["fence_" + _f] = (lambda f: lambda w: check40_fence(w, f))(_f)
for _v in DISCOVERY:
    CHECKS40["docs_" + _v] = (lambda v: lambda w: check40_discovery(w, v))(_v)


# ---- the tests: the real script ---------------------------------------------------------------------------------
def test_c_dash_40_element_values_match_an_id_exactly(world):
    """C-DASH-40: data-element values that differ from an id by case, padding, a prefix or a list name no design element. @claim C-DASH-40"""
    check40_elem_values(world())


def test_c_dash_40_crlf_docs_read_like_lf_docs(world):
    """C-DASH-40: a design doc with CRLF line ends keeps its fences and its element headings. @claim C-DASH-40"""
    check40_crlf(world())


@pytest.mark.parametrize("name", sorted(NEAR))
def test_c_dash_40_near_miss_heading_is_no_element(world, name):
    """C-DASH-40: a heading one character off the rule beside one real heading adds no element: stderr names the real one alone. @claim C-DASH-40"""
    check40_near(world(), name)


@pytest.mark.parametrize("form", sorted(FENCES))
def test_c_dash_40_fenced_heading_is_no_element(world, form):
    """C-DASH-40: a heading inside a fence (backtick or tilde, indented or not, with or without an info string) counts as no element. @claim C-DASH-40"""
    check40_fence(world(), form)


def test_c_dash_40_fence_state_ends_with_its_doc(world):
    """C-DASH-40: a fence that never closes hides the rest of its own doc only; the next doc starts outside any fence. @claim C-DASH-40"""
    check40_fence_per_doc(world())


@pytest.mark.parametrize("variant", DISCOVERY)
def test_c_dash_40_design_docs_are_the_md_files_of_docs_design(world, variant):
    """C-DASH-40: design docs are the regular docs/design/*.md files: no subfolder file, folder named .md, .txt file or docs/*.md. @claim C-DASH-40"""
    check40_discovery(world(), variant)


def test_c_dash_40_ids_of_three_docs_come_out_in_code_point_order(world):
    """C-DASH-40: ids that interleave over three docs print once each in code point order (10 before 2), never in doc order. @claim C-DASH-40"""
    check40_three_docs(world())


def test_c_dash_40_every_tag_kind_and_form_is_a_shape(world):
    """C-DASH-40: rect, g, path, circle, text and div tags, open and self-closing, all carry data-phase, data-ring and data-element shapes. @claim C-DASH-40"""
    check40_tag_kinds(world())


def test_c_dash_40_script_style_comment_end_tag_and_text_are_no_shapes(world):
    """C-DASH-40: shape text inside script, style, a comment, an end tag, an attribute value or escaped text is no shape. @claim C-DASH-40"""
    check40_not_shapes(world())


def test_c_dash_40_attribute_names_fold_to_lower_case(world):
    """C-DASH-40: DATA-PHASE, Data-Ring and DATA-ELEMENT are shapes (html.parser lower-cases names). @claim C-DASH-40"""
    check40_names_fold(world())


def test_c_dash_40_attribute_values_decode_character_references(world):
    """C-DASH-40: sp&#101;c reads as spec, Q-ELEM-&#49; as Q-ELEM-1 and &#x34; as 4 (values are entity-decoded). @claim C-DASH-40"""
    check40_char_refs(world())


def test_c_dash_40_attribute_quote_styles(world):
    """C-DASH-40: single-quoted, unquoted, spaced and line-split attributes are shapes as html.parser reads them. @claim C-DASH-40"""
    check40_quote_styles(world())


# ======================================================================================================================
# C-DASH-41: `--lint` fault lines, their order and the exit codes 0, 1 and 2; it writes nothing and reads no ledger
# ======================================================================================================================
SPEC41 = ["unknown_element", "element_without_shape", "no_marker", "bad_phase_and_ring", "all_valid",
          "fenced_heading", "no_doc_no_element", "no_doc_with_element"]


def spec_case(name):
    """The pass/fail cases of R-DASH-13 in its order, each as (design docs, page bytes, the exact stderr lines). Its
    case 6 (a missing page exits 2) runs as EXIT2 page_missing under the same ledger states; its last case splits in
    two (no data-element, and one whose line sits above the docs line)."""
    a = {"a.md": DOC_A}
    if name == "unknown_element":
        return a, lint_page(GOOD_SHAPE + ELEM1_SHAPE + '<g data-element="Q-ELEM-9"></g>\n'), [L_elem("Q-ELEM-9")]
    if name == "element_without_shape":
        return {"a.md": DOC_A + "\n" + head("Q-ELEM-2")}, lint_page(GOOD_SHAPE + ELEM1_SHAPE), [L_none("Q-ELEM-2")]
    if name == "no_marker":
        return a, lint_page(GOOD_SHAPE + ELEM1_SHAPE, "none"), [MARK]
    if name == "bad_phase_and_ring":
        return a, lint_page(ELEM1_SHAPE + '<g data-phase="nope" data-ring="4"></g>\n'), [L_phase("nope"), L_ring("4")]
    if name == "all_valid":
        return a, lint_page(GOOD_SHAPE + ELEM1_SHAPE), []
    if name == "fenced_heading":  # Q-ELEM-3 inside a fence is no element: a reader that counts it adds its line
        return {"a.md": DOC_A + "\n```\n" + head("Q-ELEM-3") + "```\n"}, lint_page(GOOD_SHAPE + ELEM1_SHAPE), []
    if name == "no_doc_no_element":
        return {}, lint_page(GOOD_SHAPE), [NODOC]
    if name == "no_doc_with_element":
        return {}, lint_page(GOOD_SHAPE + ELEM1_SHAPE), [L_elem("Q-ELEM-1"), NODOC]
    raise AssertionError(name)


def check41_spec(w, name):
    docs, page, want = spec_case(name)
    runs = lint_case(w, page, docs, want, states=STATES)
    assert runs[0]["rc"] == (1 if want else 0), f"exit {runs[0]['rc']} for {len(want)} fault lines"


EXIT2 = ["page_missing", "page_missing_no_docs", "page_not_utf8", "doc_not_utf8", "doc_unreadable", "page_unreadable"]


def check41_exit2(w, name):
    docs, page, extras, mutate = {"a.md": DOC_A}, lint_page(GOOD_SHAPE + ELEM1_SHAPE), None, None
    if name == "page_missing":
        page = None
    elif name == "page_missing_no_docs":
        page, docs = None, {}
    elif name == "page_not_utf8":
        page += b"<!-- \xff\xfe -->\n"
    elif name == "doc_not_utf8":
        extras = {"docs/design/b.md": b"# B\n\n#### Q-ELEM-2 \xc2\xb7 Title\n\xff\n"}
    elif name == "doc_unreadable":
        need_user()
        mutate = lambda w: os.chmod(w.R / "docs/design/a.md", 0)
    elif name == "page_unreadable":
        need_user()
        mutate = lambda w: os.chmod(w.R / PAGE, 0)
    else:
        raise AssertionError(name)
    runs = lint_case(w, page, docs, "exit2", extras=extras, mutate=mutate, states=STATES)
    assert all(r["rc"] == 2 and r["out"] == b"" for r in runs), [(r["rc"], r["out"]) for r in runs]


ORDER = ["docs_line_last", "all_groups_with_phase", "all_groups_no_phase", "ring_text_order", "code_point_order",
         "code_point_order_wide", "digit_text_order", "duplicates_once", "element_groups_sorted", "markers_first"]


def order_case(name):
    a = {"a.md": DOC_A}
    base = GOOD_SHAPE + ELEM1_SHAPE
    if name == "docs_line_last":  # no doc: the element fault comes first, the docs line stays last
        return {}, lint_page(base), [L_elem("Q-ELEM-1"), NODOC]
    if name == "all_groups_with_phase":  # M, P, G, E, H
        body = (ELEM1_SHAPE + '<g data-element="Q-ELEM-9"></g>\n<g data-ring="4"></g>\n<g data-phase="nope"></g>\n')
        return ({"a.md": DOC_A + "\n" + head("Q-ELEM-2")}, lint_page(body, "none"),
                [MARK, L_phase("nope"), L_ring("4"), L_elem("Q-ELEM-9"), L_none("Q-ELEM-2")])
    if name == "all_groups_no_phase":  # M, N, G, E, D
        body = '<g data-element="Q-ELEM-9"></g>\n<g data-ring="4"></g>\n'
        return {}, lint_page(body, "none"), [MARK, NOPH, L_ring("4"), L_elem("Q-ELEM-9"), NODOC]
    if name == "ring_text_order":  # as text 10 comes before 4
        body = base + '<g data-ring="4"></g>\n<g data-ring="10"></g>\n<g data-ring="2"></g>\n'
        return a, lint_page(body), [L_ring("10"), L_ring("4")]
    if name == "code_point_order":  # B before Z before a; a case fold or a locale sort reads a first
        body = base + '<g data-phase="a"></g>\n<g data-phase="B"></g>\n<g data-phase="Z"></g>\n'
        return a, lint_page(body), [L_phase("B"), L_phase("Z"), L_phase("a")]
    if name == "code_point_order_wide":  # z, e acute, an Arabic-Indic three, a ligature, an astral letter
        vals = ["\U0001d49c", "ﬁ", "٣", "é", "z"]
        body = base + "".join(f'<g data-phase="{v}"></g>\n' for v in vals)
        return a, lint_page(body), [L_phase(v) for v in ("z", "é", "٣", "ﬁ", "\U0001d49c")]
    if name == "digit_text_order":  # as a number the Arabic-Indic three comes before 10; as text it comes after
        body = base + '<g data-ring="٣"></g>\n<g data-ring="10"></g>\n'
        return a, lint_page(body), [L_ring("10"), L_ring("٣")]
    if name == "duplicates_once":
        body = (base + '<g data-phase="nope"></g>\n<rect data-phase="nope"/>\n<g data-phase="nope" data-ring="7"></g>\n'
                + '<g data-ring="7"></g>\n<g data-element="Q-X-1"></g>\n<g data-element="Q-X-1"/>\n')
        return a, lint_page(body), [L_phase("nope"), L_ring("7"), L_elem("Q-X-1")]
    if name == "element_groups_sorted":  # names no element (ascending), then element has no shape (ascending)
        docs = {"a.md": DOC_A + head("Q-ELEM-3") + head("Q-ELEM-2")}
        body = base + '<g data-element="Z-9"></g>\n<g data-element="A-1"></g>\n'
        return docs, lint_page(body), [L_elem("A-1"), L_elem("Z-9"), L_none("Q-ELEM-2"), L_none("Q-ELEM-3")]
    if name == "markers_first":  # the markers line leads even when every other group fails too
        body = '<g data-phase="nope" data-ring="4" data-element="Q-ELEM-9"></g>\n'
        return a, lint_page(body, "reversed"), [MARK, L_phase("nope"), L_ring("4"), L_elem("Q-ELEM-9"), L_none("Q-ELEM-1")]
    raise AssertionError(name)


def check41_order(w, name):
    docs, page, want = order_case(name)
    lint_case(w, page, docs, want, states=STATES)


MARK_FORMS = ["none", "begin-only", "end-only", "reversed", "two-begins", "two-ends", "two-pairs"]


def check41_markers(w, form):
    lint_case(w, lint_page(GOOD_SHAPE + ELEM1_SHAPE, form), {"a.md": DOC_A}, [MARK], states=STATES)


TYPED = ["plain", "dot_slash", "dot_dot", "absolute", "symlink"]


def check41_typed(w, form):
    """The JSON line names the page as typed: not resolved, not made absolute, not cleaned."""
    typed = {"plain": PAGE, "dot_slash": "./" + PAGE, "dot_dot": "docs/../" + PAGE, "absolute": str(w.R / PAGE),
             "symlink": "docs/design/link.html"}[form]
    link = (lambda w: os.symlink("build-dashboard.html", w.R / "docs/design/link.html")) if form == "symlink" else None
    for page, want in ((lint_page(GOOD_SHAPE + ELEM1_SHAPE + '<g data-ring="4"></g>\n'), [L_ring("4")]),
                       (lint_page(GOOD_SHAPE + ELEM1_SHAPE), [])):
        lint_case(w, page, {"a.md": DOC_A}, want, typed=typed, states=STATES, mutate=link)


def check41_no_ledger(w, name):
    """Whatever .truth holds (nothing, junk, a folder where the ledger goes, a good ledger) the run prints the same."""
    if name == "page_missing":
        runs = lint_case(w, None, {"a.md": DOC_A}, "exit2", states=STATES + ("ledger-dir",))
    else:
        docs, page, want = spec_case(name)
        runs = lint_case(w, page, docs, want, states=STATES + ("ledger-dir",))
    assert [r["state"] for r in runs] == ["absent", "not-json", "good", "ledger-dir"], [r["state"] for r in runs]


# ---- the seeded walk --------------------------------------------------------------------------------------------
WALK_N = 160
WALK_SEED = 4141
WALK_KINDS = ["clean", "nodoc", "marks", "noph", "badph", "badring", "badelem", "noshape", "mixed", "mixed"]
WALK_IDS = [f"Q-ELEM-{n}" for n in range(1, 13)] + ["AA-1", "Z9-X", "M-10-B", "B-2", "A-10"]
WALK_PH_BAD = ["nope", "Spec", "spec ", "SPEC", "spec-", "étape", "phase\U0001d49c", "dashboard_lint", "0", "", "B", "a", "10", "4"]
WALK_RG_BAD = ["4", "10", "-1", "01", "1.0", "٣", " 1", "1 ", "", "9", "B", "a", "ﬁ", "\U0001d49c"]
WALK_EL_BAD = ["Q-ELEM-99", "q-elem-1", "B", "a", "Z", "é", "Q-ELEM-1 ", "", "\U0001d49c", "ﬁ", "10", "4"]
WALK_MARKS_BAD = ["none", "begin-only", "end-only", "reversed", "two-begins", "two-ends", "two-pairs"]
WALK_FLOORS = {"clean": 10, "D": 10, "M": 10, "N": 10, "P": 10, "G": 10, "E": 10, "H": 10, "multi": 20, "dups": 20,
               "numtext": 6, "wide": 8}


def walk_doc(rng, ids):
    lines = ["# Doc", ""]
    for i in ids:
        lines += [f"#### {i} {DOT} {rng.choice(['Title', 'Two words', 'x'])}", "", "body", ""]
        if rng.random() < 0.3:  # a decoy beside a real heading: hidden by a fence, or one character off
            if rng.random() < 0.5:
                op = rng.choice(sorted(FENCES.values()))
                lines += [op, f"#### {rng.choice(WALK_IDS)} {DOT} Hidden", op[: len(op) - len(op.lstrip())] + op.lstrip()[:3], ""]
            else:
                lines += [rng.choice(sorted(NEAR.values())), ""]
    return "\n".join(lines) + "\n"


def walk_case(rng, kind):
    n_docs = 0 if kind == "nodoc" else rng.choice([1, 2, 3])
    ids = rng.sample(WALK_IDS, rng.randint(1, 5)) if n_docs else []
    docs = {f"d{d}.md": walk_doc(rng, ids[d::n_docs]) for d in range(n_docs)}
    items, marks = [], rng.choice(["ok", "ok", "block"])

    def add(attr, pool, lo, hi):
        items.extend((attr, rng.choice(pool)) for _ in range(rng.randint(lo, hi)))

    def good():
        add("data-phase", PHASES, 1, 3)
        add("data-ring", ["0", "1", "2", "3"], 0, 2)
        items.extend(("data-element", i) for i in ids for _ in range(rng.randint(1, 2)))

    if kind == "clean":
        good()
    elif kind == "nodoc":
        add("data-phase", PHASES, 1, 3)
        add("data-ring", ["0", "1", "2", "3"], 0, 2)
        if rng.random() < 0.5:
            add("data-element", WALK_EL_BAD + WALK_IDS, 1, 2)
    elif kind == "marks":
        good()
        marks = rng.choice(WALK_MARKS_BAD)
    elif kind == "noph":
        add("data-ring", ["0", "1", "2", "3"] + WALK_RG_BAD, 0, 3)
        items.extend(("data-element", i) for i in ids)
    elif kind == "badph":
        add("data-phase", PHASES, 0, 2)
        add("data-phase", WALK_PH_BAD, 1, 4)
        add("data-ring", ["0", "1", "2", "3"], 0, 2)
        items.extend(("data-element", i) for i in ids)
    elif kind == "badring":
        add("data-phase", PHASES, 1, 2)
        add("data-ring", ["0", "1", "2", "3"], 0, 2)
        add("data-ring", WALK_RG_BAD, 1, 4)
        if rng.random() < 0.5:
            items += [("data-ring", "4"), ("data-ring", "10")]
        items.extend(("data-element", i) for i in ids)
    elif kind == "badelem":
        add("data-phase", PHASES, 1, 2)
        items.extend(("data-element", i) for i in ids)
        add("data-element", WALK_EL_BAD, 1, 3)
    elif kind == "noshape":
        add("data-phase", PHASES, 1, 2)
        keep = rng.sample(ids, rng.randint(0, len(ids) - 1))
        items.extend(("data-element", i) for i in keep)
    else:  # mixed
        if rng.random() < 0.4:
            marks = rng.choice(WALK_MARKS_BAD)
        if rng.random() < 0.85:
            add("data-phase", PHASES, 0, 2)
            add("data-phase", WALK_PH_BAD, 0, 3)
        add("data-ring", ["0", "1", "2", "3"], 0, 2)
        add("data-ring", WALK_RG_BAD, 0, 3)
        items.extend(("data-element", i) for i in ids if rng.random() < 0.7)
        add("data-element", WALK_EL_BAD, 0, 2)
    rng.shuffle(items)
    tags = []
    while items:  # one or two attributes per tag, never the same attribute twice on one tag
        mine = [items.pop()]
        if items and rng.random() < 0.4 and items[-1][0] != mine[0][0]:
            mine.append(items.pop())
        k, attrs = rng.choice(KINDS), " ".join(f'{a}="{v}"' for a, v in mine)
        tags.append(f"<{k} {attrs}></{k}>" if rng.random() < 0.5 else f"<{k} {attrs}/>")
    if rng.random() < 0.25:  # text that holds shape-like words but no tag
        tags.insert(rng.randint(0, len(tags)), rng.choice([
            "<script>var a = '<g data-phase=\"nope\">';</script>", "<style>[data-ring=\"9\"] { fill: red }</style>",
            '<!-- <g data-element="Q-ELEM-99"> -->', "<p>shown &lt;g data-phase=\"nope\"&gt;</p>"]))
    cut = rng.randint(0, len(tags))
    page = lint_page("".join(t + "\n" for t in tags[:cut]), marks, "".join(t + "\n" for t in tags[cut:]))
    return {"kind": kind, "docs": docs, "page": page}


def line_tag(line):
    if line == MARK:
        return "M"
    if line == NOPH:
        return "N"
    if line == NODOC:
        return "D"
    for pre, tag in (('dashboard-lint: data-phase "', "P"), ('dashboard-lint: data-ring "', "G"),
                     ('dashboard-lint: data-element "', "E"), ("dashboard-lint: element ", "H")):
        if line.startswith(pre):
            return tag
    raise AssertionError(f"a line outside the fault list: {line!r}")


def walk_tally(cases):
    """Counts the cases by what the oracle says they must print: the floor of the walk (claims section 0.9)."""
    tally = {k: 0 for k in WALK_FLOORS}
    for c in cases:
        kind, lines = lint_expect(c["page"], {n: t.encode("utf-8") for n, t in c["docs"].items()})
        assert kind == "lines", f"a walk case the oracle cannot read: {kind} {lines}"
        tags = [line_tag(x) for x in lines]
        tally["clean"] += not lines
        for t in "DMNPGEH":
            tally[t] += t in tags
        tally["multi"] += len(set(tags)) >= 3
        seen = scan_shapes(c["page"].decode("utf-8"))
        tally["dups"] += len(seen) != len(set(seen))
        rings = [v for k, v in set(seen) if k == "data-ring" and v.isdigit() and v not in "0123"]
        tally["numtext"] += any(int(a) < int(b) and a > b for a in rings for b in rings)
        tally["wide"] += any(not x.isascii() for x in lines)
    return tally


def check41_walk(w, n=WALK_N, seed=WALK_SEED):
    """A seeded walk over pages and design docs that mix every fault kind, repeat values, put them out of order and
    use non-ASCII values and values that sort differently as numbers and as text; each case runs with .truth absent
    and with the not-json ledger (and with a good ledger on every fifth case)."""
    w.need()
    rng = random.Random(seed)
    cases = [walk_case(rng, WALK_KINDS[i % len(WALK_KINDS)]) for i in range(n)]
    tally = walk_tally(cases)
    low = {k: (tally[k], WALK_FLOORS[k]) for k in WALK_FLOORS if tally[k] < WALK_FLOORS[k]}
    assert not low, f"the seeded walk sits below its floor (seen, floor): {low}"
    for i, c in enumerate(cases):
        states = ("absent", "not-json") + (("good",) if i % 5 == 0 else ())
        build_lint_repo(w, c["page"], c["docs"], good="good" in states)
        runs = lint_runs(w, PAGE, states)
        bad = judge_runs(page_on_disk(w.R), docs_on_disk(w.R), PAGE, runs)
        assert not bad, f"walk case {i} ({c['kind']}): {bad[:3]}"
    return tally


CHECKS41 = {"walk": check41_walk}
for _n in SPEC41:
    CHECKS41["spec_" + _n] = (lambda n: lambda w: check41_spec(w, n))(_n)
for _n in EXIT2:
    CHECKS41["exit2_" + _n] = (lambda n: lambda w: check41_exit2(w, n))(_n)
for _n in ORDER:
    CHECKS41["order_" + _n] = (lambda n: lambda w: check41_order(w, n))(_n)
for _n in MARK_FORMS:
    CHECKS41["markers_" + _n] = (lambda n: lambda w: check41_markers(w, n))(_n)
for _n in TYPED:
    CHECKS41["typed_" + _n] = (lambda n: lambda w: check41_typed(w, n))(_n)
for _n in ("all_valid", "bad_phase_and_ring", "no_doc_no_element", "page_missing"):
    CHECKS41["noledger_" + _n] = (lambda n: lambda w: check41_no_ledger(w, n))(_n)


# ---- the tests: the real script ---------------------------------------------------------------------------------
@pytest.mark.parametrize("name", SPEC41)
def test_c_dash_41_spec_case(world, name):
    """C-DASH-41: a spec pass/fail case (unknown element, element without a shape, no marker, bad phase and ring, all valid, fenced heading, no design doc) prints its exact lines and exit under each ledger state; a missing page runs as an exit-2 case. @claim C-DASH-41"""
    check41_spec(world(), name)


@pytest.mark.parametrize("name", EXIT2)
def test_c_dash_41_unreadable_page_or_doc_exits_2(world, name):
    """C-DASH-41: a missing, unreadable or non-UTF-8 page, or an unreadable or non-UTF-8 design doc, exits 2 with empty stdout and one stderr line. @claim C-DASH-41"""
    check41_exit2(world(), name)


@pytest.mark.parametrize("name", ORDER)
def test_c_dash_41_fault_lines_come_in_the_stated_order(world, name):
    """C-DASH-41: markers, no-phase or phase, ring, element, element-without-shape, then the docs line; each distinct value once, in code point order. @claim C-DASH-41"""
    check41_order(world(), name)


@pytest.mark.parametrize("form", MARK_FORMS)
def test_c_dash_41_each_marker_fault_prints_the_markers_line(world, form):
    """C-DASH-41: a page with no marker, one marker, reversed markers or doubled markers prints the markers line and exits 1. @claim C-DASH-41"""
    check41_markers(world(), form)


@pytest.mark.parametrize("form", TYPED)
def test_c_dash_41_json_names_the_page_as_typed(world, form):
    """C-DASH-41: the stdout JSON holds ok, the page exactly as typed, and the count of fault lines. @claim C-DASH-41"""
    check41_typed(world(), form)


@pytest.mark.parametrize("name", ["all_valid", "bad_phase_and_ring", "no_doc_no_element", "page_missing"])
def test_c_dash_41_lint_reads_no_ledger(world, name):
    """C-DASH-41: the lint prints the same bytes and exit with no .truth, a not-json ledger, a folder where the ledger goes and a good ledger. @claim C-DASH-41"""
    check41_no_ledger(world(), name)


def test_c_dash_41_seeded_walk_over_mixed_faults(world):
    """C-DASH-41: 160 seeded pages and doc sets mixing every fault kind give the exact lines in order, exit 0/1, and write nothing. @claim C-DASH-41"""
    check41_walk(world())


# ======================================================================================================================
# C-DASH-42: `--emit-stripped` writes the strip, merges one ignore line into `.truth/.gitignore`, and writes in order
# ======================================================================================================================
OLD_S = 1_000_000_000  # a modification time in 2001: a rewrite stamps "now" and shows, whatever the clock grain
BLOCK = b'{"schema":"truth-build-dashboard/1","note":"' + b"x" * 300 + b'"}'
OLDCOPY = b"<!doctype html>\nan old copy\n"
SAME = None  # the ignore file keeps its bytes and its modification time


def stamp_old(path):
    os.utime(path, ns=(OLD_S * 10**9, OLD_S * 10**9))


# The old bytes of the ignore file -> the bytes R-DASH-14 gives after one run. Typed by hand from the claim (T12:
# never computed by the code that is under test); `rule_g` in the oracle must agree with every row (cross-check test).
IGN_FORMS = {
    "absent": (None, (b"ledger.db\ndashboard-lint/\n",)),
    "empty": (b"", (b"dashboard-lint/\n", b"\ndashboard-lint/\n")),
    "ledger-py": (b"ledger.db\n", (b"ledger.db\ndashboard-lint/\n",)),
    "has-line": (b"ledger.db\ndashboard-lint/\n", SAME),
    "has-line-first": (b"dashboard-lint/\nledger.db\n", SAME),
    "has-line-middle": (b"a\ndashboard-lint/\nb\n", SAME),
    "has-line-no-final-newline": (b"ledger.db\ndashboard-lint/", SAME),
    "only-line": (b"dashboard-lint/\n", SAME),
    "only-line-no-final-newline": (b"dashboard-lint/", SAME),
    "has-line-twice": (b"dashboard-lint/\nx\ndashboard-lint/\n", SAME),
    "build-no-final-newline": (b"build/", (b"build/\ndashboard-lint/\n",)),
    "two-lines-no-final-newline": (b"ledger.db\nbuild/", (b"ledger.db\nbuild/\ndashboard-lint/\n",)),
    "no-slash": (b"dashboard-lint\n", (b"dashboard-lint\ndashboard-lint/\n",)),
    "slash-both": (b"/dashboard-lint/\n", (b"/dashboard-lint/\ndashboard-lint/\n",)),
    "trailing-space": (b"dashboard-lint/ \n", (b"dashboard-lint/ \ndashboard-lint/\n",)),
    "leading-space": (b" dashboard-lint/\n", (b" dashboard-lint/\ndashboard-lint/\n",)),
    "comment": (b"# dashboard-lint/\n", (b"# dashboard-lint/\ndashboard-lint/\n",)),
    "negated": (b"!dashboard-lint/\n", (b"!dashboard-lint/\ndashboard-lint/\n",)),
    "glob": (b"dashboard-lint/*\n", (b"dashboard-lint/*\ndashboard-lint/\n",)),
    "crlf-no-line": (b"ledger.db\r\n*.tmp\r\n", (b"ledger.db\r\n*.tmp\r\ndashboard-lint/\n",)),
    "crlf-line": (b"ledger.db\r\ndashboard-lint/\r\n", (b"ledger.db\r\ndashboard-lint/\r\ndashboard-lint/\n",)),
    "cr-separated": (b"ledger.db\rdashboard-lint/\n", (b"ledger.db\rdashboard-lint/\ndashboard-lint/\n",)),
    "comments-blank": (b"# keep me\n\nledger.db\n*.tmp\n\n# end\n",
                       (b"# keep me\n\nledger.db\n*.tmp\n\n# end\ndashboard-lint/\n",)),
    "unicode-comment": ("# café ☃\nledger.db\n".encode("utf-8"),
                        ("# café ☃\nledger.db\ndashboard-lint/\n".encode("utf-8"),)),
    "newline-only": (b"\n", (b"\ndashboard-lint/\n",)),
    "blank-lines": (b"\n\n", (b"\n\ndashboard-lint/\n",)),
}


def page42(w, kind):
    """One page of the claim's scope: the starter and P0, before writes (empty region) and after (a data block), plus
    CRLF, inline markers, non-ASCII text and a large region."""
    if kind == "p0":
        return P0
    if kind == "starter":
        return w.starter()
    if kind == "p0_written":
        return fill(P0, BLOCK)
    if kind == "starter_written":
        return fill(w.starter(), BLOCK)
    if kind == "crlf":
        return b"<!doctype html>\r\n<p>one</p>\r\n" + BEGIN + W(BLOCK) + END + b"\r\n<p>two</p>\r\n"
    if kind == "inline":
        return b"<p>a</p>" + BEGIN + W(BLOCK) + END + b"<p>z</p>"
    if kind == "unicode":
        return ("<!doctype html>\n<title>caf\u00e9 \u2603</title>\n<p>\U0001f600</p>\n".encode("utf-8") + BEGIN + W(BLOCK)
                + END + "\n<p>\u00fcber</p>\n".encode("utf-8"))
    assert kind == "big", kind
    return fill(P0, b'{"a":"' + b"y" * 20000 + b'"}')


PAGES42 = ["p0", "starter", "p0_written", "starter_written", "crlf", "inline", "unicode", "big"]


def build42(w, page, g=None, truth="dir", fold=None, copy=None, ledger=None, stamp=False):
    """R holds the page (bytes, or None) and a .truth as asked.
    truth: "dir" | "absent" | "file" (a regular file). g: the bytes of .truth/.gitignore, None = no such file,
    "init" = what the real `ledger.py init` writes, "dir" = a folder there. fold: None | "dir" | "file" | "ro" (a
    folder of mode 0o500). copy: None | bytes | "dir" (a folder at the copy path). ledger: None | bytes | "dir".
    stamp: every file made here gets a time in 2001, so a rewrite shows."""
    w.fresh_repo()
    if page is not None:
        w.put(PAGE, page)
    t = w.R / ".truth"
    if g == "init":
        assert truth == "dir", truth
        w.init_truth()  # the real ledger.py: .truth/.gitignore and ledger.db
        g = (t / ".gitignore").read_bytes()
        assert g == b"ledger.db\n", f"ledger.py init wrote {g!r}"
    elif truth == "dir":
        t.mkdir()
    elif truth == "file":
        t.write_bytes(b"not a folder\n")
    else:
        assert truth == "absent", truth
    if truth != "dir":
        return

    def wr(path, data):
        path.write_bytes(data)
        if stamp:
            stamp_old(path)

    gi = t / ".gitignore"
    if g == "dir":
        gi.mkdir()
        wr(gi / "keep", b"keep\n")
    elif g is not None:
        wr(gi, g)
    if ledger == "dir":
        (t / "ledger.jsonl").mkdir()
    elif ledger is not None:
        wr(t / "ledger.jsonl", ledger)
    if copy is not None and fold is None:
        fold = "dir"
    fd = t / "dashboard-lint"
    if fold == "file":
        wr(fd, b"not a folder\n")
    elif fold in ("dir", "ro"):
        fd.mkdir()
        if copy == "dir":
            (fd / "page-stripped.html").mkdir()
        elif copy is not None:
            wr(fd / "page-stripped.html", copy)
        if fold == "ro":
            assert copy is None, "a read-only folder case holds no copy yet"
            os.chmod(fd, 0o500)
    else:
        assert fold is None and copy is None, (fold, copy)


def run42(w, typed=PAGE):
    """One --emit-stripped run between two snapshots, db-free: the oracle's verdict on the files, plus a check that
    nothing changed under T outside R/.truth (the cwd, the scripts copy, other repo paths)."""
    db = w.R / ".truth" / "ledger.db"
    if os.path.lexists(db):
        os.unlink(db)
    before = tree_of(w.R)
    rc, out, err, d = w.observe("--repo", w.R, "--page", typed, "--emit-stripped")
    after = tree_of(w.R)
    bad = judge_emit(before, after, rc, out, err)
    bad += [f"{p} changed outside R/.truth" for p in d if p != "acme/.truth" and not p.startswith("acme/.truth/")]
    return {"rc": rc, "out": out, "err": err, "delta": d, "before": before, "after": after, "bad": bad}


def twice42(w, page, g, **kw):
    """Build R and run --emit-stripped twice; each run meets judge_emit. After a first run that exits 0, both files get
    a time in 2001 and the second run changes nothing under T (same bytes, inode and mtime_ns)."""
    w.need()
    build42(w, page, g, **kw)
    runs = [run42(w)]
    if runs[0]["rc"] == 0:
        for rel in (COPY, GI):
            if (w.R / rel).is_file():
                stamp_old(w.R / rel)
    runs.append(run42(w))
    for n, r in enumerate(runs, 1):
        assert not r["bad"], f"run {n}: {r['bad']}"
    if runs[0]["rc"] == 0:
        assert runs[1]["rc"] == 0 and runs[1]["delta"] == [], f"the second run changed {runs[1]['delta']} (exit {runs[1]['rc']})"
    return runs


def check42_ignore(w, form):
    """Each old ignore file gets exactly the claim's bytes (hand-typed in IGN_FORMS), and keeps bytes and time when it
    already held the line; the copy is the strip; a second run changes nothing."""
    old, new = IGN_FORMS[form]
    page = fill(P0, BLOCK)
    runs = twice42(w, page, old, stamp=True)
    assert runs[0]["rc"] == 0, f"exit {runs[0]['rc']}: {runs[0]['err']!r}"
    got = (w.R / GI).read_bytes()
    assert got in ((old,) if new is SAME else new), f"ignore file {old!r} became {got!r}"
    if new is SAME:
        e0, e1 = runs[0]["before"][GI], runs[0]["after"][GI]
        assert (e0["mtime"], e0["ino"]) == (e1["mtime"], e1["ino"]) and e1["mtime"] == OLD_S * 10**9, "the ignore file was touched"
    assert (w.R / COPY).read_bytes() == strip(page) and BLOCK not in (w.R / COPY).read_bytes()


def check42_page(w, kind):
    """The copy holds the strip of each page byte for byte (CRLF, inline markers, non-ASCII, a large region dropped)."""
    w.need()
    page = page42(w, kind)
    runs = twice42(w, page, "init", stamp=True)
    assert runs[0]["rc"] == 0, f"exit {runs[0]['rc']}: {runs[0]['err']!r}"
    copy = (w.R / COPY).read_bytes()
    assert copy == strip(page), "the copy is not the strip of the page"
    assert copy[copy.index(BEGIN) + len(BEGIN): copy.index(END)] == b"\n", "the region of the copy is not one newline"
    assert json.loads(runs[0]["out"]) == {"ok": True, "out": COPY, "changed": True}
    assert json.loads(runs[1]["out"]) == {"ok": True, "out": COPY, "changed": False}
    assert (w.R / GI).read_bytes() == b"ledger.db\ndashboard-lint/\n"


def check42_region_only_change(w):
    """A change inside the region leaves the strip alone: the copy stays current (changed false, inode and time kept)."""
    w.need()
    build42(w, P0, "init", stamp=True)
    first = run42(w)
    assert not first["bad"] and first["rc"] == 0, f"exit {first['rc']}, {first['err']!r}: " + "; ".join(first["bad"])
    stamp_old(w.R / COPY)
    w.put(PAGE, fill(P0, BLOCK))  # what write mode does to the page
    second = run42(w)
    assert not second["bad"], "; ".join(second["bad"])
    assert json.loads(second["out"])["changed"] is False
    e0, e1 = second["before"][COPY], second["after"][COPY]
    assert e0["mtime"] == OLD_S * 10**9, "bad setup: the copy was not stamped"
    assert (e1["ino"], e1["mtime"]) == (e0["ino"], e0["mtime"]), "a current copy was rewritten"


def check42_outside_change(w):
    """A change outside the region changes the strip: the copy follows (changed true)."""
    w.need()
    build42(w, fill(P0, BLOCK), "init", stamp=True)
    first = run42(w)
    assert not first["bad"] and first["rc"] == 0, f"exit {first['rc']}, {first['err']!r}: " + "; ".join(first["bad"])
    stamp_old(w.R / COPY)
    page2 = fill(P0, BLOCK).replace(b"after", b"later")
    assert strip(page2) != strip(fill(P0, BLOCK))
    w.put(PAGE, page2)
    second = run42(w)
    assert not second["bad"], "; ".join(second["bad"])
    assert json.loads(second["out"])["changed"] is True and (w.R / COPY).read_bytes() == strip(page2)


STALE = {
    "old-bytes": lambda s, p: OLDCOPY,
    "prefix": lambda s, p: s[:-1],
    "extra-byte": lambda s, p: s + b"x",
    "whole-page": lambda s, p: p,
    "empty-file": lambda s, p: b"",
    "one-byte-off": lambda s, p: s[:-2] + bytes([s[-2] ^ 1]) + s[-1:],
}


def check42_stale_copy(w, form):
    """A copy that differs from the strip, by any bytes, gets replaced; the run prints changed true."""
    w.need()
    page = fill(P0, BLOCK)
    s = strip(page)
    old = STALE[form](s, page)
    assert old != s
    build42(w, page, b"ledger.db\ndashboard-lint/\n", copy=old, stamp=True)
    r = run42(w)
    assert not r["bad"] and r["rc"] == 0, f"exit {r['rc']}, {r['err']!r}: " + "; ".join(r["bad"])
    assert (w.R / COPY).read_bytes() == s and json.loads(r["out"])["changed"] is True


def check42_current_copy_missing_line(w, how):
    """A copy that already holds the strip stays as it is (same inode and time, changed false), and the run still
    adds the ignore line the file lacks: the ignore step does not hide behind a current copy."""
    w.need()
    page = fill(P0, BLOCK)
    build42(w, page, b"ledger.db\n", stamp=True)
    first = run42(w)
    assert not first["bad"] and first["rc"] == 0, f"exit {first['rc']}, {first['err']!r}: " + "; ".join(first["bad"])
    stamp_old(w.R / COPY)
    if how == "line-removed":
        (w.R / GI).write_bytes(b"ledger.db\n")
        stamp_old(w.R / GI)
    else:
        (w.R / GI).unlink()
    second = run42(w)
    before = second["before"]
    assert before[COPY]["kind"] == "file" and (GI not in before or IGN not in before[GI]["text"].split("\n")), "bad setup"
    assert not second["bad"], "; ".join(second["bad"])
    assert json.loads(second["out"])["changed"] is False
    assert (w.R / GI).read_bytes() == b"ledger.db\ndashboard-lint/\n"
    assert second["after"][COPY]["mtime"] == OLD_S * 10**9 and second["after"][COPY]["ino"] == before[COPY]["ino"]


def check42_gitignore_dir(w, entry):
    """.truth/.gitignore a folder: exit 2, nothing changes, neither the dashboard-lint folder nor a copy exists."""
    w.need()
    build42(w, fill(P0, BLOCK), "dir", stamp=True)
    if not entry:
        os.unlink(w.R / GI / "keep")
    for n in (1, 2):
        r = run42(w)
        assert r["rc"] == 2 and r["out"] == b"" and not r["bad"] and r["delta"] == [], f"run {n}: exit {r['rc']}, " + "; ".join(r["bad"]) + f", delta {r['delta']}"
        assert FOLD not in r["after"] and COPY not in r["after"]


IO_G = {"absent": None, "lacks-line": b"ledger.db\n", "has-line": b"ledger.db\ndashboard-lint/\n"}
IO_KW = {"folder-file": {"fold": "file"}, "folder-readonly": {"fold": "ro"}, "copy-dir": {"fold": "dir", "copy": "dir"}}


def check42_io(w, name, gform):
    """An I/O error in step 2 or 3 exits 2: a regular file at .truth/dashboard-lint keeps its bytes, a folder of mode
    0o500 or a folder at the copy path keeps its mode and stays empty, no copy appears, and the ignore file holds its old
    bytes (absent stays absent) or the rule's bytes."""
    w.need()
    if name == "folder-readonly":
        need_user()  # a superuser can still write into the folder: the case cannot be built, so the test FAILS
    build42(w, fill(P0, BLOCK), IO_G[gform], stamp=True, **IO_KW[name])
    for n in (1, 2):
        r = run42(w)
        assert r["rc"] == 2 and r["out"] == b"" and not r["bad"], f"run {n}: exit {r['rc']}, out {r['out']!r}, {r['bad']}"
        assert COPY not in r["after"] or r["after"][COPY]["kind"] == "dir"
        if name == "folder-file":
            assert (w.R / FOLD).read_bytes() == b"not a folder\n"
        elif name == "folder-readonly":
            assert stat.S_IMODE(os.lstat(w.R / FOLD).st_mode) == 0o500 and os.listdir(w.R / FOLD) == []
        else:
            assert stat.S_ISDIR(os.lstat(w.R / COPY).st_mode) and os.listdir(w.R / COPY) == []
    ga = r["after"].get(GI)
    got = None if ga is None else ga["text"].encode("utf-8", "surrogateescape")
    assert got in (IO_G[gform], b"ledger.db\ndashboard-lint/\n"), f"the ignore file holds {got!r}, not its old bytes or the rule's"


FAULTS42 = ["page-missing", "page-unreadable", "page-folder", "marks-none", "marks-begin-only", "marks-end-only",
            "marks-reversed", "marks-two-begins", "marks-two-ends", "marks-two-pairs", "truth-absent", "truth-file"]


def check42_fault(w, kind):
    """A check fault (unreadable page, no single marker pair, .truth absent or no folder) exits 2 before any write: the
    ignore file and an earlier copy keep their bytes and time; with .truth absent nothing is created."""
    w.need()
    forms = [(None, None), (b"ledger.db\n", None), (b"ledger.db\ndashboard-lint/\n", OLDCOPY)]
    if kind.startswith("truth-"):
        forms = forms[:1]
    for g, copy in forms:
        page, kw = fill(P0, BLOCK), {}
        if kind in ("page-missing", "page-folder"):
            page = None
        elif kind == "page-unreadable":
            need_user()
        elif kind.startswith("marks-"):
            page = lint_page("<p>x</p>\n", kind[len("marks-"):], "<p>y</p>\n")
        elif kind == "truth-absent":
            kw["truth"] = "absent"
        elif kind == "truth-file":
            kw["truth"] = "file"
        build42(w, page, g, copy=copy, stamp=True, **kw)
        if kind == "page-unreadable":
            os.chmod(w.R / PAGE, 0)
        if kind == "page-folder":
            (w.R / PAGE).mkdir(parents=True)
        for n in (1, 2):
            r = run42(w)
            assert r["rc"] == 2 and r["out"] == b"" and not r["bad"], f"{g!r} run {n}: exit {r['rc']}, out {r['out']!r}, {r['bad']}"
            assert r["delta"] == [], f"{g!r} run {n}: a refused run changed {r['delta']}"
            if kind == "truth-absent":
                assert not os.path.lexists(w.R / ".truth"), ".truth was created"


def check42_ledger(w, state):
    """The ledger files under .truth play no part: a junk ledger, a folder where the ledger goes and a clean ledger all
    leave the same exit 0, the same copy and ignore file, and no change to a ledger file."""
    w.need()
    page = fill(P0, BLOCK)
    if state == "clean":
        tpl = w.good_ledger_template()
        build42(w, page, None, truth="absent")
        shutil.copytree(tpl, w.R / ".truth")
    else:
        build42(w, page, b"ledger.db\n", ledger={"junk": b"not json\n", "folder": "dir"}[state], stamp=True)
    runs = [run42(w), run42(w)]
    for n, r in enumerate(runs, 1):
        assert r["rc"] == 0 and not r["bad"], f"run {n}: exit {r['rc']}, {r['err']!r}, {r['bad']}"
    assert (w.R / COPY).read_bytes() == strip(page) and IGN in (w.R / GI).read_bytes().decode("utf-8").split("\n")
    if state != "folder":
        assert "ledger.jsonl" in os.listdir(w.R / ".truth")


def check42_typed(w, form):
    """--page typed as ./path or as an absolute path: the same copy, and `out` stays the copy path relative to the repo."""
    w.need()
    page = fill(P0, BLOCK)
    build42(w, page, "init")
    typed = {"dot-slash": "./" + PAGE, "absolute": str(w.R / PAGE), "dot-dot": "docs/../" + PAGE}[form]
    r = run42(w, typed)
    assert r["rc"] == 0 and not r["bad"], f"exit {r['rc']}, {r['err']!r}: " + "; ".join(r["bad"])
    assert (w.R / COPY).read_bytes() == strip(page)


CHECKS42 = {"region_only_change": check42_region_only_change, "outside_change": check42_outside_change}
for _n in IGN_FORMS:
    CHECKS42["ign_" + _n] = (lambda n: lambda w: check42_ignore(w, n))(_n)
for _n in PAGES42:
    CHECKS42["page_" + _n] = (lambda n: lambda w: check42_page(w, n))(_n)
for _n in STALE:
    CHECKS42["stale_" + _n] = (lambda n: lambda w: check42_stale_copy(w, n))(_n)
for _n in ("line-removed", "file-removed"):
    CHECKS42["current_" + _n] = (lambda n: lambda w: check42_current_copy_missing_line(w, n))(_n)
for _n in (True, False):
    CHECKS42["gitignore_dir_" + ("entry" if _n else "empty")] = (lambda n: lambda w: check42_gitignore_dir(w, n))(_n)
for _n in IO_KW:
    for _g in IO_G:
        CHECKS42[f"io_{_n}_{_g}"] = (lambda n, g: lambda w: check42_io(w, n, g))(_n, _g)
for _n in FAULTS42:
    CHECKS42["fault_" + _n] = (lambda n: lambda w: check42_fault(w, n))(_n)
for _n in ("junk", "folder", "clean"):
    CHECKS42["ledger_" + _n] = (lambda n: lambda w: check42_ledger(w, n))(_n)
for _n in ("dot-slash", "absolute", "dot-dot"):
    CHECKS42["typed_" + _n] = (lambda n: lambda w: check42_typed(w, n))(_n)


# ---- the tests: the real script ---------------------------------------------------------------------------------
@pytest.mark.parametrize("form", sorted(IGN_FORMS))
def test_c_dash_42_ignore_file_gets_the_rule_bytes(world, form):
    """C-DASH-42: an ignore file in this form ends as the claim's rule says, keeps bytes and time when it holds the line, and a second run changes nothing. @claim C-DASH-42"""
    check42_ignore(world(), form)


@pytest.mark.parametrize("kind", PAGES42)
def test_c_dash_42_copy_is_the_strip_of_the_page(world, kind):
    """C-DASH-42: the copy holds strip(page) byte for byte for the starter and P0, before and after writes, and for CRLF, inline, non-ASCII and large pages. @claim C-DASH-42"""
    check42_page(world(), kind)


def test_c_dash_42_a_change_inside_the_region_keeps_the_copy_current(world):
    """C-DASH-42: a page change inside the region leaves the copy current: changed false, same inode and mtime_ns. @claim C-DASH-42"""
    check42_region_only_change(world())


def test_c_dash_42_a_change_outside_the_region_updates_the_copy(world):
    """C-DASH-42: a page change outside the region moves the strip, so the copy follows and the run prints changed true. @claim C-DASH-42"""
    check42_outside_change(world())


@pytest.mark.parametrize("form", sorted(STALE))
def test_c_dash_42_a_stale_copy_is_replaced(world, form):
    """C-DASH-42: a copy that differs from the strip (old bytes, a prefix, one byte more, the whole page, empty) becomes the strip. @claim C-DASH-42"""
    check42_stale_copy(world(), form)


@pytest.mark.parametrize("how", ["line-removed", "file-removed"])
def test_c_dash_42_a_current_copy_still_gets_its_missing_ignore_line(world, how):
    """C-DASH-42: a current copy keeps its inode and time, prints changed false, and the run still adds the missing ignore line. @claim C-DASH-42"""
    check42_current_copy_missing_line(world(), how)


@pytest.mark.parametrize("entry", [True, False])
def test_c_dash_42_gitignore_folder_exits_2_and_changes_nothing(world, entry):
    """C-DASH-42: with .truth/.gitignore a folder the run exits 2, changes nothing, and writes neither the folder nor a copy. @claim C-DASH-42"""
    check42_gitignore_dir(world(), entry)


@pytest.mark.parametrize("gform", sorted(IO_G))
@pytest.mark.parametrize("name", sorted(IO_KW))
def test_c_dash_42_io_errors_exit_2_and_leave_no_copy(world, name, gform):
    """C-DASH-42: a file at .truth/dashboard-lint, a folder of mode 0o500, or a folder at the copy path exits 2 with no copy and the ignore file old or ruled. @claim C-DASH-42"""
    check42_io(world(), name, gform)


@pytest.mark.parametrize("kind", FAULTS42)
def test_c_dash_42_check_faults_exit_2_before_any_write(world, kind):
    """C-DASH-42: an unreadable page, no single marker pair, .truth absent or a regular file exits 2 and changes nothing (ignore file, earlier copy, no new .truth). @claim C-DASH-42"""
    check42_fault(world(), kind)


@pytest.mark.parametrize("state", ["junk", "folder", "clean"])
def test_c_dash_42_ledger_files_play_no_part(world, state):
    """C-DASH-42: a junk ledger, a folder at the ledger path or a clean ledger leave exit 0, the same copy and ignore file, and the ledger untouched. @claim C-DASH-42"""
    check42_ledger(world(), state)


@pytest.mark.parametrize("form", ["dot-slash", "absolute", "dot-dot"])
def test_c_dash_42_page_typed_other_ways_gives_the_same_copy(world, form):
    """C-DASH-42: --page typed with ./, an absolute path or .. gives the same copy and the same `out` path. @claim C-DASH-42"""
    check42_typed(world(), form)


# ---- links and FIFOs on the paths `--emit-stripped` writes -------------------------------------------------------
# What the claims fix here. C-DASH-16: Delta(emit) holds only .truth/.gitignore, .truth/dashboard-lint and the copy
# (snapshot of all of T, links not followed), so a write that lands in a folder outside R shows as a path outside that
# set; on exit 2 Delta stays empty bar the ignore line and the mtime of .truth/dashboard-lint. R-DASH-14: "It never
# writes outside that folder and that one file"; "writes only when .truth/ exists and never creates it". C-DASH-42: exit 0
# gives copy = strip(page) and the ignore file rule(g); a copy never exists without the ignore line; a step-3 error exits
# 2 with no copy. Claims 0.1: every run has a timeout and a timeout FAILS. R-DASH-01: exit 0 or 2; exit 2 prints nothing
# on stdout and one stderr line. No claim says whether a link or a FIFO at these paths ends in exit 0 or exit 2 (except a
# link as .truth, where exit 0 would need a path outside the allowed set), so each row accepts both and judges what
# the chosen exit owes. Every run here has the 60 s timeout of claims 0.1, so a hang FAILS; a FIFO never gets a reader or a writer.
ODD_T = 60
ODD_GI, ODD_FOLD, ODD_COPY = "acme/" + GI, "acme/" + FOLD, "acme/" + COPY
ODD_PAGE = fill(P0, BLOCK)


def odd42_run(w):
    """One --emit-stripped run between two snapshots of all of T; a run past the timeout FAILS."""
    before = snap(w.T)
    rc, out, err = w._exec([sys.executable, "-I", str(w.S / "dashboard.py"), "--repo", str(w.R), "--page", PAGE,
                            "--emit-stripped"], timeout=ODD_T)
    after = snap(w.T)
    return rc, out, err, before, after


def odd42_outside(w, stale_copy=False):
    """A folder in T beside R, outside the repo, with files a write through a link would reach."""
    outside = w.T / "outside"
    outside.mkdir()
    (outside / "keep.txt").write_bytes(b"keep\n")
    if stale_copy:
        (outside / "page-stripped.html").write_bytes(OLDCOPY)
    return outside


def odd42_ignore(w):
    """The ignore file after the run: None when absent, its bytes when a regular file, "other" for anything else."""
    p = w.R / GI
    try:
        st = os.lstat(p)
    except OSError:
        return None
    return p.read_bytes() if stat.S_ISREG(st.st_mode) else "other"


def odd42_has_line(ign):
    return isinstance(ign, bytes) and IGN.encode() in ign.split(b"\n")


def odd42_judge(w, rc, out, err, before, after, old_g, rules, allow0, allowed2, no_copy2=False):
    """Faults of one run. rules: the bytes the ignore file may hold after a good run (None: any regular file holding the
    line). allowed2: the paths a run that exits 2 may change; on exit 2 the folder .truth/dashboard-lint keeps its kind
    and mode (only its mtime may move); no_copy2: no regular file at the copy path after an exit 2."""
    bad = []
    d = delta(before, after)
    if rc not in (0, 2):
        return [f"exit {rc}, want 0 or 2"]
    if isinstance(old_g, bytes) and IGN.encode() in old_g.split(b"\n"):
        # C-DASH-42 Formal: "dashboard-lint/" in g.split("\n") => g' = g and mtime(g') = mtime(g), whatever the exit
        # (the clause carries no exit; on exit 2 the step-3 clause gives g' in {g, rule(g)}, and rule(g) = g here)
        b4, af = before.get(ODD_GI), after.get(ODD_GI)
        if af is None or (af[0], af[1], af[3]) != (b4[0], b4[1], b4[3]):
            bad.append(f"the ignore file held the line, yet its bytes or mtime moved: {b4} -> {af}")
    if rc == 2:
        if out != b"":
            bad.append("stdout is not empty on exit 2")
        try:
            one_line(err)
        except (AssertionError, UnicodeDecodeError):
            bad.append("stderr is not one line on exit 2")
        stray = [p for p in d if p not in allowed2]
        if stray:
            bad.append(f"an exit 2 changed paths it may not change: {stray}")
        if before.get(ODD_FOLD) and before[ODD_FOLD][:3] != (after.get(ODD_FOLD) or ("gone",))[:3]:
            bad.append(f".truth/dashboard-lint changed kind or mode on an exit 2: {before[ODD_FOLD][:3]} -> {after.get(ODD_FOLD)}")
        ign = odd42_ignore(w)
        if ODD_GI in allowed2 and ign != old_g and not (ign in rules if rules else odd42_has_line(ign)):
            bad.append(f"the ignore file is neither its old state nor the rule's bytes: {ign!r}")
        if no_copy2 and os.path.lexists(w.R / COPY) and stat.S_ISREG(os.lstat(w.R / COPY).st_mode):
            bad.append("a copy exists after an exit 2")
        return bad
    if not allow0:
        bad.append("exit 0, although every write this case allows would land outside the three paths")
    stray = [p for p in d if p not in (ODD_GI, ODD_FOLD, ODD_COPY)]
    if stray:
        bad.append(f"an exit 0 changed paths outside .truth/.gitignore, .truth/dashboard-lint and the copy: {stray}")
    pairs, why = try_json(out)
    if why:
        bad.append(why)
    elif [list(p) for p in pairs] != [["ok", True], ["out", COPY], ["changed", True]]:
        bad.append(f"stdout is {pairs}, want ok true, out the copy path, changed true")
    for rel in (TRUTH, FOLD):
        if os.path.islink(w.R / rel):
            bad.append(f"{rel} is still a link after an exit 0")
    try:
        got = (w.R / COPY).read_bytes() if stat.S_ISREG(os.lstat(w.R / COPY).st_mode) else None
    except OSError:
        got = None
    if got != strip(ODD_PAGE):
        bad.append("the copy is no regular file holding strip(page)")
    ign = odd42_ignore(w)
    if not (ign in rules if rules else odd42_has_line(ign)):
        bad.append(f"the ignore file is not rule(g): {ign!r}")
    return bad


def odd42_folder_link(w, gform):
    """.truth/dashboard-lint is a link to a folder outside the repo: no write lands there (exit 2, or exit 0 with a copy
    inside R that no link leads to)."""
    w.need()
    build42(w, ODD_PAGE, IO_G[gform], stamp=True)
    os.symlink(odd42_outside(w, stale_copy=True), w.R / FOLD)
    rc, out, err, before, after = odd42_run(w)
    old_g = IO_G[gform]
    rules = tuple(x.encode() for x in rule_g(None if old_g is None else old_g.decode()))
    bad = odd42_judge(w, rc, out, err, before, after, old_g, rules, True, {ODD_GI, ODD_FOLD})
    assert not bad, f"exit {rc}, stderr {err!r}: " + "; ".join(bad)


def odd42_copy_fifo(w, gform):
    """The copy path is a FIFO: the run ends (a hang FAILS). Exit 2 leaves the FIFO in place and no copy; exit 0 left a
    regular copy holding the strip."""
    w.need()
    build42(w, ODD_PAGE, IO_G[gform], fold="dir", stamp=True)
    os.mkfifo(w.R / COPY)
    rc, out, err, before, after = odd42_run(w)
    old_g = IO_G[gform]
    rules = tuple(x.encode() for x in rule_g(None if old_g is None else old_g.decode()))
    bad = odd42_judge(w, rc, out, err, before, after, old_g, rules, True, {ODD_GI, ODD_FOLD}, no_copy2=True)
    assert not bad, f"exit {rc}, stderr {err!r}: " + "; ".join(bad)


def odd42_gitignore_fifo(w):
    """.truth/.gitignore is a FIFO: the run ends (a hang FAILS). Exit 2 writes no folder and no copy; exit 0 left a regular
    ignore file holding the line, and the copy."""
    w.need()
    build42(w, ODD_PAGE, None, stamp=True)
    os.mkfifo(w.R / GI)
    rc, out, err, before, after = odd42_run(w)
    bad = odd42_judge(w, rc, out, err, before, after, "other", None, True, {ODD_GI}, no_copy2=True)
    assert not bad, f"exit {rc}, stderr {err!r}: " + "; ".join(bad)


def odd42_truth_link(w, form):
    """.truth is a link to a folder outside the repo: exit 2 and nothing changes anywhere under T (an exit 0 would need
    a write outside the three paths)."""
    w.need()
    build42(w, ODD_PAGE, None, truth="absent")
    outside = odd42_outside(w)
    if form == "populated":
        (outside / ".gitignore").write_bytes(b"ledger.db\n")
        (outside / "ledger.jsonl").write_bytes(b"")
        (outside / "dashboard-lint").mkdir()
        (outside / "dashboard-lint" / "page-stripped.html").write_bytes(OLDCOPY)
    os.symlink(outside, w.R / TRUTH)
    rc, out, err, before, after = odd42_run(w)
    bad = odd42_judge(w, rc, out, err, before, after, None, None, False, set())
    assert not bad, f"exit {rc}, stderr {err!r}: " + "; ".join(bad)


@pytest.mark.parametrize("gform", sorted(IO_G))
def test_c_dash_42_folder_that_is_a_link_out_gets_no_write_outside(world, gform):
    """C-DASH-42: with .truth/dashboard-lint a link to a folder outside the repo, the run writes nothing outside .truth/.gitignore, .truth/dashboard-lint and the copy (exit 2, or exit 0 with a real copy inside the repo). @claim C-DASH-42"""
    odd42_folder_link(world(), gform)


@pytest.mark.parametrize("gform", sorted(IO_G))
def test_c_dash_42_copy_that_is_a_fifo_ends_with_exit_0_or_2(world, gform):
    """C-DASH-42: with a FIFO at the copy path the run ends within the timeout; exit 2 leaves no copy and the ignore file old or ruled, exit 0 leaves the strip as a regular copy. @claim C-DASH-42"""
    odd42_copy_fifo(world(), gform)


def test_c_dash_42_gitignore_that_is_a_fifo_ends_with_exit_0_or_2(world):
    """C-DASH-42: with a FIFO as .truth/.gitignore the run ends within the timeout; exit 2 writes neither the folder nor a copy, exit 0 leaves an ignore file with the line and the copy. @claim C-DASH-42"""
    odd42_gitignore_fifo(world())


@pytest.mark.parametrize("form", ["empty", "populated"])
def test_c_dash_42_truth_that_is_a_link_out_exits_2_and_changes_nothing(world, form):
    """C-DASH-42: with .truth a link to a folder outside the repo the run exits 2 with one stderr line and changes no path under the temp root. @claim C-DASH-42"""
    odd42_truth_link(world(), form)


def test_c_dash_42_oracle_rule_matches_the_hand_typed_literals():
    """C-DASH-42: the oracle's rule(g) agrees with every hand-typed row of the ignore table (two encodings of the same claim text). @claim C-DASH-42"""
    for form, (old, new) in IGN_FORMS.items():
        text = None if old is None else old.decode("utf-8")
        got = tuple(x.encode("utf-8") for x in rule_g(text))
        assert got == ((old,) if new is SAME else new), f"{form}: rule_g gives {got}, the table {new}"


# ======================================================================================================================
# The known-bad records (B_f), the seeded faults (B_o) and the positive controls
# ======================================================================================================================
# B_f: one stored bad record per case beside its good twin, in fixtures/known-bad-build-dashboard/C-DASH-<nn>.lint.json.
# The verdict function the record names must FAIL the bad record and PASS the good twin. The records hold the
# claims' letters a to l (39), a to k (40), a to p (41) and a to n (42).
# B_o: the reference double with one planted fault runs through the same checks the real script gets. The check
# that names the fault must turn red, for the reason the table gives.
# Positive controls: the unmutated double passes every check, so no check fails for any reason of its own.
CLAIMS_DOC = "docs/specs/build-dashboard-claims.md"
VERDICT = {39: "chip", 40: "lint", 41: "runs", 42: "emit"}
LETTERS = {39: "abcdefghijkl", 40: "abcdefghijk", 41: "abcdefghijklmnop", 42: "abcdefghijklmn"}
TOP_KEYS = ["claim", "why", "doc", "verdict", "note", "cases"]
CASE_KEYS = ["id", "why", "inputs", "bad", "good", "names"]
MACHINE_PATHS = ("/" + "Users" + "/", "/" + "home" + "/", "/private" + "/tmp", "/var" + "/folders", "/" + "tmp" + "/")


def _txt(v):
    """A fixture text: a str, or {"hex": ...} for bytes JSON cannot carry (decoded like file_entry does)."""
    if isinstance(v, dict):
        return bytes.fromhex(v["hex"]).decode("utf-8", "surrogateescape")
    return v


def _raw(v):
    """A fixture value as bytes: None stays None, {"hex": ...} decodes, a str encodes as UTF-8."""
    if v is None:
        return None
    if isinstance(v, dict):
        return bytes.fromhex(v["hex"])
    return v.encode("utf-8")


def _entry(e):
    """A fixture file entry as the oracles read it (the text decoded); a missing path stays None."""
    if e is None:
        return None
    out = dict(e)
    if "text" in out:
        out["text"] = _txt(out["text"])
    return out


def _docs_of(tree):
    """The direct children of docs/design a fixture lists (names with a slash sit in a subfolder) -> design docs."""
    return docs_from_entries({n: _entry(e) for n, e in sorted(tree.items()) if "/" not in n})


def judge_record(verdict, inputs, obs):
    """Run the verdict function a record names on one stored observation; returns its faults (empty = it meets the claim)."""
    if verdict == "chip":
        files = {p: _entry(e) for p, e in inputs["files"].items()}
        return judge_chip(inputs["stored"], _txt(inputs["page"]), files, obs)
    if verdict == "lint":
        return judge_lint(_raw(inputs["page"]), _docs_of(inputs["tree"]), inputs["typed"], obs["rc"],
                          _raw(obs["out"]), _raw(obs["err"]))
    if verdict == "runs":
        runs = [{"state": r["state"], "rc": r["rc"], "out": _raw(r["out"]), "err": _raw(r["err"]),
                 "delta": r.get("delta", [])} for r in obs["runs"]]
        return judge_runs(_raw(inputs["page"]), _docs_of(inputs["tree"]), inputs["typed"], runs)
    if verdict == "emit":
        before = {k: _entry(v) for k, v in inputs["before"].items()}
        after = {k: _entry(v) for k, v in obs["after"].items()}
        return judge_emit(before, after, obs["rc"], _raw(obs["out"]), _raw(obs["err"]))
    raise AssertionError(f"the fixture names a verdict {verdict!r} that no verdict function serves")


def load_fixture(n):
    """The stored records of one claim. A missing file FAILS the test (it never skips)."""
    path = FIXDIR / f"C-DASH-{n}.lint.json"
    assert path.is_file(), f"the known-bad fixture {path.name} is missing from fixtures/known-bad-build-dashboard"
    return json.loads(path.read_text(encoding="utf-8"))


def bf_check(n, letter):
    """B_f of one case: the verdict function fails the bad record (naming the fault the case names) and passes the twin."""
    data = load_fixture(n)
    found = [c for c in data["cases"] if c["id"] == letter]
    assert len(found) == 1, f"C-DASH-{n}.lint.json holds {len(found)} cases with id {letter}"
    c = found[0]
    bad = judge_record(data["verdict"], c["inputs"], c["bad"])
    assert bad, f"the verdict function passed the known-bad record {n}{letter} ({c['why']})"
    assert any(c["names"] in f for f in bad), f"record {n}{letter}: no fault names {c['names']!r}; the faults are {bad}"
    good = judge_record(data["verdict"], c["inputs"], c["good"])
    assert good == [], f"the good twin of record {n}{letter} fails the verdict function: {good}"


def claim_section(n):
    """The section of claim C-DASH-<n> in the claims doc: its heading line up to the next heading of any level."""
    doc = PLUGIN / CLAIMS_DOC
    assert doc.is_file(), f"{CLAIMS_DOC} is missing from the plugin"
    lines = doc.read_text(encoding="utf-8").split("\n")
    starts = [i for i, ln in enumerate(lines) if ln.startswith(f"#### C-DASH-{n} ")]
    assert len(starts) == 1, f"{CLAIMS_DOC} holds {len(starts)} headings for C-DASH-{n}"
    end = next((j for j in range(starts[0] + 1, len(lines)) if re.match(r"#{1,6} ", lines[j])), len(lines))
    return "\n".join(lines[starts[0]:end])


def claim_bf(n):
    """What the claim's own section says of this lane: its B_f letters, its fixture file and its Check line."""
    sec = claim_section(n)
    start = sec.find("**B_f (")
    end = sec.find("\nB_o:", start)
    assert start >= 0 and end > start, f"the section of C-DASH-{n} holds no B_f list ended by a B_o line"
    letters = "".join(re.findall(r"(?m)^([a-z])\. ", sec[start:end]))
    return letters, sec[start:sec.index("\n", start)], sec


def check_fixture_file(n):
    path = FIXDIR / f"C-DASH-{n}.lint.json"
    assert path.is_file(), f"the known-bad fixture {path.name} is missing from fixtures/known-bad-build-dashboard"
    raw = path.read_bytes()
    assert all(b < 128 for b in raw), f"{path.name} holds a non-ASCII byte"
    text = raw.decode("ascii")
    for frag in MACHINE_PATHS:
        assert frag not in text, f"{path.name} names a machine path ({frag!r})"
    data = json.loads(text)
    assert list(data) == TOP_KEYS, f"{path.name} keys are {list(data)}, want {TOP_KEYS}"
    assert data["claim"] == f"C-DASH-{n}", f"{path.name} claim is {data['claim']!r}"
    assert data["verdict"] == VERDICT[n], f"{path.name} verdict is {data['verdict']!r}, want {VERDICT[n]!r}"
    assert data["doc"] == CLAIMS_DOC, f"{path.name} doc is {data['doc']!r}, want {CLAIMS_DOC!r}"
    letters, bf_head, sec = claim_bf(n)  # the claim's section, not a hand copy, fixes the letters this file holds
    assert letters == LETTERS[n], f"the B_f list of C-DASH-{n} holds {letters!r}, this lane expects {LETTERS[n]!r}"
    assert f"`fixtures/known-bad-build-dashboard/{path.name}`" in bf_head, f"the B_f line of C-DASH-{n} names no {path.name}: {bf_head!r}"
    check = f"**Check.** `{Path(__file__).name}::test_c_dash_{n}_*`."
    assert check in sec, f"the section of C-DASH-{n} lacks the Check line {check!r}"
    for k in ("why", "note"):
        assert isinstance(data[k], str) and data[k].strip(), f"{path.name} has an empty {k}"
    assert [c["id"] for c in data["cases"]] == list(LETTERS[n]), f"{path.name} case ids are not {list(LETTERS[n])}"
    for c in data["cases"]:
        assert list(c) == CASE_KEYS, f"{path.name} case {c.get('id')} keys are {list(c)}, want {CASE_KEYS}"
        assert c["why"].strip() and c["names"].strip(), f"{path.name} case {c['id']} has an empty why or names"
        assert c["bad"] != c["good"], f"{path.name} case {c['id']}: the bad record equals its good twin"


@pytest.mark.parametrize("letter", list(LETTERS[39]))
def test_c_dash_39_known_bad_chip_fails_and_good_twin_passes(letter):
    """C-DASH-39: each stored known-bad chip record (cases a to l) fails the chip verdict and its good twin passes. @claim C-DASH-39"""
    bf_check(39, letter)


@pytest.mark.parametrize("letter", list(LETTERS[40]))
def test_c_dash_40_known_bad_lint_fails_and_good_twin_passes(letter):
    """C-DASH-40: each stored known-bad --lint record (cases a to k) fails the lint verdict and its good twin passes. @claim C-DASH-40"""
    bf_check(40, letter)


@pytest.mark.parametrize("letter", list(LETTERS[41]))
def test_c_dash_41_known_bad_runs_fail_and_good_twin_passes(letter):
    """C-DASH-41: each stored known-bad --lint run record (cases a to p) fails the runs verdict and its good twin passes. @claim C-DASH-41"""
    bf_check(41, letter)


@pytest.mark.parametrize("letter", list(LETTERS[42]))
def test_c_dash_42_known_bad_emit_fails_and_good_twin_passes(letter):
    """C-DASH-42: each stored known-bad --emit-stripped record (cases a to n) fails the emit verdict and its good twin passes. @claim C-DASH-42"""
    bf_check(42, letter)


def test_c_dash_39_fixture_file_is_well_formed():
    """C-DASH-39: C-DASH-39.lint.json holds cases a to l, ASCII only, no machine path, with the claim id, the verdict and the claims doc named; the claim's section lists the same B_f letters and names this file and this test file. @claim C-DASH-39"""
    check_fixture_file(39)


def test_c_dash_40_fixture_file_is_well_formed():
    """C-DASH-40: C-DASH-40.lint.json holds cases a to k, ASCII only, no machine path, with the claim id, the verdict and the claims doc named; the claim's section lists the same B_f letters and names this file and this test file. @claim C-DASH-40"""
    check_fixture_file(40)


def test_c_dash_41_fixture_file_is_well_formed():
    """C-DASH-41: C-DASH-41.lint.json holds cases a to p, ASCII only, no machine path, with the claim id, the verdict and the claims doc named; the claim's section lists the same B_f letters and names this file and this test file. @claim C-DASH-41"""
    check_fixture_file(41)


def test_c_dash_42_fixture_file_is_well_formed():
    """C-DASH-42: C-DASH-42.lint.json holds cases a to n, ASCII only, no machine path, with the claim id, the verdict and the claims doc named; the claim's section lists the same B_f letters and names this file and this test file. @claim C-DASH-42"""
    check_fixture_file(42)


# ---- B_o: the double with one planted fault must turn the check that names it red -------------------------------
def seeded(world, checks, name, mutant, must):
    """Run check `name` against the double with `mutant` planted. It must go red, and its message must hold `must`
    (a text, or a tuple of texts that all appear), so a crash or an unrelated failure never counts as the catch."""
    musts = (must,) if isinstance(must, str) else tuple(must)
    w = world(ref_src(mutant))
    try:
        checks[name](w)
    except (AssertionError, pytest.fail.Exception) as e:
        said = str(e).replace("\\\\", "\\").replace("\\'", "'")  # one level of repr escaping undone
        missing = [m for m in musts if m not in said]
        assert not missing, f"the seeded fault {mutant} turned {name} red for another reason (no {missing!r}): {said[:700]}"
        return
    pytest.fail(f"the seeded fault {mutant} left the check {name} green: the check cannot say NO to it")


def bo_row(rows, mutant, check):
    found = [must for m, c, must in rows if (m, c) == (mutant, check)]
    assert len(found) == 1, f"the B_o table holds {len(found)} rows for {mutant} x {check}"
    return found[0]


E1_ONLY = "element Q-ELEM-1 has no shape']"
DIFFER_E1 = "'] differ from ['dashboard-lint: " + E1_ONLY
BO39 = [
    ("chip_copy_on_disk", "spec_picture_edit", "chip reason is None, want 'input changed " + COPY + "'"),
    ("chip_copy_on_disk", "spec_copy_deleted", "chip text is 'stale: input missing " + COPY + "', want 'passed'"),
    ("chip_whole_page", "spec_data_only", "chip text is 'stale: input changed " + COPY + "', want 'passed'"),
    ("no_copy_rule", "not_parsed_empty-list", "chip text is 'stale: input hash differs', want 'stale: inputs not parsed'"),
    ("lenient_parse", "not_parsed_doc-no-sha", "chip text is 'stale: input hash differs', want 'stale: inputs not parsed'"),
    ("chip_ignore_docs", "spec_doc_edit", "chip reason is None, want 'input changed " + DOCA + "'"),
    ("chip_new_docs", "doc_added", "chip text is 'stale: input changed docs/design/b.md', want 'passed'"),
    ("paths_reversed", "picture_and_doc", "chip reason is 'input changed " + DOCA + "', want 'input changed " + COPY + "'"),
    ("copy_skipped", "spec_picture_edit", "chip reason is None, want 'input changed " + COPY + "'"),
]
BO40 = [
    ("docs_recursive", "docs_subfolder", "element Q-ELEM-7 has no shape" + DIFFER_E1),
    ("docs_dirs", "docs_folder-named-md", "absent: exit 2, want 1"),
    ("docs_any_suffix", "docs_txt-file", "element Q-ELEM-7 has no shape" + DIFFER_E1),
    ("ignore_fences", "fence_backtick", "element Q-ELEM-3 has no shape" + DIFFER_E1),
    ("ignore_fences", "fence_tilde-indent", "element Q-ELEM-3 has no shape" + DIFFER_E1),
    ("fence_unindented_only", "fence_backtick-indent", "element Q-ELEM-3 has no shape" + DIFFER_E1),
    ("fence_backtick_only", "fence_tilde", "element Q-ELEM-3 has no shape" + DIFFER_E1),
    ("fence_tilde_only", "fence_backtick", "element Q-ELEM-3 has no shape" + DIFFER_E1),
    ("fence_no_info", "fence_backtick-info", "stderr lines ['dashboard-lint: element Q-ELEM-3 has no shape'] differ from ['dashboard-lint: " + E1_ONLY),
    ("shapes_rect_only", "tag_kinds", "stderr lines ['dashboard-lint: data-phase \"ph-rect-pair\" names no phase', 'dashboard-lint: data-phase \"ph-rect-self\" names no phase'"),
    ("shapes_no_selfclose", "tag_kinds", "data-phase \"ph-circle-pair\" names no phase', 'dashboard-lint: data-phase \"ph-div-pair\" names no phase'"),
    ("regex_shapes", "not_shapes", "exit 1, want 0; absent: stderr lines ['dashboard-lint: data-phase \"nope\" names no phase', 'dashboard-lint: data-phase \"nope2\" names no phase'"),
    ("regex_shapes", "names_fold", "exit 0, want 1; absent: stderr lines [] differ from ['dashboard-lint: data-phase \"nope\" names no phase', 'dashboard-lint: data-ring \"9\" is not 0, 1, 2 or 3'"),
    ("regex_shapes", "char_refs", "data-phase \"a&amp;b\" names no phase'"),
    ("regex_shapes", "quote_styles", "stderr lines ['dashboard-lint: data-phase \"split\" names no phase'] differ from ['dashboard-lint: data-phase \"bare\" names no phase'"),
    ("shapes_anywhere", "not_shapes", "exit 1, want 0; absent: stderr lines ['dashboard-lint: data-phase \"nope\" names no phase', 'dashboard-lint: data-phase \"nope2\" names no phase', 'dashboard-lint: data-phase \"nope3\" names no phase'"),
    ("elem_loose", "elem_values", "stderr lines ['dashboard-lint: data-element \"\" names no design element', 'dashboard-lint: data-element \"Q-ELEM\" names no design element', 'dashboard-lint: data-element \"Q-ELEM-1,Q-ELEM-2\" names no design element'] differ from ['dashboard-lint: data-element \"\" names no design element', 'dashboard-lint: data-element \" Q-EL"),
    ("near_bullet", "near_bullet-for-dot", "element Q-ELEM-11 has no shape" + DIFFER_E1),
    ("near_digit_first", "near_digit-first-id", "element 1-ELEM has no shape', 'dashboard-lint: element Q-ELEM-1 has no shape'] differ from"),
    ("near_five", "near_five-signs", "element Q-ELEM-3 has no shape" + DIFFER_E1),
    ("near_hyphen", "near_hyphen-for-dot", "element Q-ELEM-4 has no shape" + DIFFER_E1),
    ("near_indent", "near_indented", "element Q-ELEM-9 has no shape" + DIFFER_E1),
    ("near_lower", "near_lower-case-id", "element q-elem-6 has no shape" + DIFFER_E1),
    ("near_lower", "near_mixed-case-id", "element Q-Elem-12 has no shape" + DIFFER_E1),
    ("near_nohyphen", "near_id-without-hyphen", "element QELEM7 has no shape" + DIFFER_E1),
    ("near_nospace", "near_no-space-before-dot", "element Q-ELEM-5 has no shape" + DIFFER_E1),
    ("near_nospace_after", "near_no-space-after-dot", "element Q-ELEM-8 has no shape" + DIFFER_E1),
    ("near_spaces", "near_two-spaces-after-signs", "element Q-ELEM-2 has no shape" + DIFFER_E1),
    ("near_trailing_hyphen", "near_trailing-hyphen-id", "element Q-ELEM- has no shape', 'dashboard-lint: element Q-ELEM-1 has no shape'] differ from"),
    ("near_underscore", "near_underscore-id", "element Q_ELEM-13 has no shape" + DIFFER_E1),
    ("dup_ids", "three_docs", "stderr lines ['dashboard-lint: element Q-ELEM-2 has no shape', 'dashboard-lint: element Q-ELEM-6 has no shape', 'dashboard-lint: element Q-ELEM-1 has no shape', 'dashboard-lint: element Q-ELEM-3 has no shape'"),
    ("ids_doc_order", "three_docs", "stderr lines ['dashboard-lint: element Q-ELEM-2 has no shape', 'dashboard-lint: element Q-ELEM-6 has no shape', 'dashboard-lint: element Q-ELEM-1 has no shape', 'dashboard-lint: element Q-ELEM-3 has no shape'"),
]
BO41 = [
    ("dup_values", "order_duplicates_once", "stderr lines ['dashboard-lint: data-phase \"nope\" names no phase', 'dashboard-lint: data-phase \"nope\" names no phase'"),
    ("numeric_sort", "order_ring_text_order", "stderr lines ['dashboard-lint: data-ring \"4\" is not 0, 1, 2 or 3', 'dashboard-lint: data-ring \"10\" is not 0, 1, 2 or 3'] differ from ['dashboard-lint: data-ring \"10\" is not 0, 1, 2 or 3', 'dashboard-lint: data-ring \"4\" is not 0, 1, 2 or 3']"),
    ("numeric_sort", "order_digit_text_order", "stderr lines ['dashboard-lint: data-ring \"٣\" is not 0, 1, 2 or 3', 'dashboard-lint: data-ring \"10\" is not 0, 1, 2 or 3'] differ from"),
    ("casefold_sort", "order_code_point_order", "stderr lines ['dashboard-lint: data-phase \"a\" names no phase', 'dashboard-lint: data-phase \"B\" names no phase', 'dashboard-lint: data-phase \"Z\" names no phase'] differ from"),
    ("ring_first", "order_all_groups_with_phase", "in order', 'dashboard-lint: data-ring \"4\" is not 0, 1, 2 or 3', 'dashboard-lint: data-phase \"nope\" names no phase'"),
    ("docs_line_early", "order_docs_line_last", "stderr lines ['dashboard-lint: no design docs under docs/design', 'dashboard-lint: data-element \"Q-ELEM-1\" names no design element'] differ from"),
    ("stop_at_first", "order_markers_first", "stderr lines ['dashboard-lint: markers: need exactly one begin and one end marker, in order'] differ from ['dashboard-lint: markers: need exactly one begin and one end marker, in order', 'dashboard-lint: data-phase \"nope\" names no phase'"),
    ("stop_at_first", "order_all_groups_with_phase", "stderr lines ['dashboard-lint: markers: need exactly one begin and one end marker, in order'] differ from ['dashboard-lint: markers: need exactly one begin and one end marker, in order', 'dashboard-lint: data-phase \"nope\" names no phase'"),
    ("stop_at_first", "order_docs_line_last", "stderr lines ['dashboard-lint: data-element \"Q-ELEM-1\" names no design element'] differ from ['dashboard-lint: data-element \"Q-ELEM-1\" names no design element', 'dashboard-lint: no design docs under docs/design']"),
    ("markers_loose", "markers_begin-only", "exit 0, want 1; absent: stderr lines [] differ from ['dashboard-lint: markers: need exactly one begin and one end marker, in order']"),
    ("read_error_as_fault", "exit2_page_missing", "exit 1, want 2 (the page cannot be read)"),
    ("utf8_lax", "exit2_doc_not_utf8", "exit 1, want 2 (design doc b.md is not UTF-8)"),
    ("utf8_lax", "exit2_page_not_utf8", "exit 0, want 2 (the page is not UTF-8)"),
    ("ledger_read", "noledger_all_valid", "not-json: exit 2, want 0; not-json: stderr lines ['dashboard.py: ledger is not json'] differ from []"),
    ("page_resolved", "typed_plain", ("stdout page is '", "want the typed 'docs/design/build-dashboard.html'")),
    ("lint_writes", "markers_none", "the run changed paths under T: ['acme/lint.tmp']"),
    ("dup_ids", "order_element_groups_sorted", "element Q-ELEM-3 has no shape', 'dashboard-lint: element Q-ELEM-2 has no shape'] differ from"),
    ("ids_doc_order", "order_element_groups_sorted", "element Q-ELEM-3 has no shape', 'dashboard-lint: element Q-ELEM-2 has no shape'] differ from"),
    ("docs_any_suffix", "order_docs_line_last", "stderr lines ['dashboard-lint: data-element \"Q-ELEM-1\" names no design element'] differ from ['dashboard-lint: data-element \"Q-ELEM-1\" names no design element', 'dashboard-lint: no design docs under docs/design']"),
]
BO42 = [
    ("splitlines_lines", "ign_cr-separated", "ignore file is not rule(g): 'ledger.db\\rdashboard-lint/\\n'"),
    ("strip_lines", "ign_leading-space", "ignore file is not rule(g): ' dashboard-lint/\\n'"),
    ("loose_line", "ign_no-slash", "ignore file is not rule(g): 'dashboard-lint\\n'"),
    ("overwrite_ignore", "ign_has-line", "ignore file is not rule(g): 'dashboard-lint/\\n'"),
    ("empty_as_absent", "ign_empty", "ignore file is not rule(g): 'ledger.db\\ndashboard-lint/\\n'"),
    ("rewrite_ignore", "ign_has-line", "ignore file changed in bytes or mtime although it held the line"),
    ("append_blindly", "ign_has-line", "ignore file is not rule(g): 'ledger.db\\ndashboard-lint/\\ndashboard-lint/\\n'"),
    ("no_newline_fix", "ign_build-no-final-newline", "ignore file is not rule(g): 'build/dashboard-lint/\\n'"),
    ("ignore_before_check", "fault_marks-begin-only", "files changed or created on a refused run (delta not empty): ['.truth/.gitignore']"),
    ("copy_whole_page", "ign_absent", "copy is not the strip of the page"),
    ("makes_truth", "fault_truth-absent", "exit 0, want 2 (check)"),
    ("rewrite_copy", "region_only_change", "a current copy was rewritten (inode or mtime moved)"),
    ("keep_existing_copy", "outside_change", "copy is not the strip of the page"),
    ("swallow_io", "io_copy-dir_absent", "exit 0, want 2 (copy-dir)"),
    ("copy_before_ignore", "io_folder-file_absent", "ignore file is not rule(g): None"),
    ("copy_before_ignore", "gitignore_dir_empty", "a copy exists without the ignore line"),
]


def _bo_ids(rows):
    return [f"{m}-{c}" for m, c, _ in rows]


@pytest.mark.parametrize("mutant,check,must", BO39, ids=_bo_ids(BO39))
def test_c_dash_39_seeded_fault_turns_its_check_red(world, mutant, check, must):
    """C-DASH-39: a script with one planted fault (copy hashed on disk, whole page hashed, no COPY rule, lenient parse, doc inputs skipped, new docs counted, paths reversed, COPY skipped) turns the check that names it red. @claim C-DASH-39"""
    seeded(world, CHECKS39, check, mutant, must)


@pytest.mark.parametrize("mutant,check,must", BO40, ids=_bo_ids(BO40))
def test_c_dash_40_seeded_fault_turns_its_check_red(world, mutant, check, must):
    """C-DASH-40: a script with one planted fault (doc discovery, fence handling, shape finding, element value match, heading look-alike, id order) turns the check that names it red. @claim C-DASH-40"""
    seeded(world, CHECKS40, check, mutant, must)


@pytest.mark.parametrize("mutant,check,must", BO41, ids=_bo_ids(BO41))
def test_c_dash_41_seeded_fault_turns_its_check_red(world, mutant, check, must):
    """C-DASH-41: a script with one planted fault (duplicate values, number sort, case-folded sort, group order, early docs line, stop at first fault, loose marker count, exit codes, ledger read, page path, a write) turns the check that names it red. @claim C-DASH-41"""
    seeded(world, CHECKS41, check, mutant, must)


@pytest.mark.parametrize("mutant,check,must", BO42, ids=_bo_ids(BO42))
def test_c_dash_42_seeded_fault_turns_its_check_red(world, mutant, check, must):
    """C-DASH-42: a script with one planted fault (line split, strip, loose line, overwrite, append, copy of the whole page, rewrite, write order, swallowed error) turns the check that names it red. @claim C-DASH-42"""
    seeded(world, CHECKS42, check, mutant, must)


# The seeded faults the claims name, each as its own test so the claim text and the check stay side by side.
def test_c_dash_39_b_o_copy_hashed_on_disk_turns_cases_a_and_b_red(world):
    """C-DASH-39: B_o of cases a and b - a script that hashes the copy file on disk instead of strip(live page) turns the picture-edit check and the deleted-copy check red. @claim C-DASH-39"""
    for check in ("spec_picture_edit", "spec_copy_deleted"):
        seeded(world, CHECKS39, check, "chip_copy_on_disk", bo_row(BO39, "chip_copy_on_disk", check))


def test_c_dash_39_b_o_whole_page_hashed_turns_case_d_red(world):
    """C-DASH-39: B_o of case d - a script that hashes the whole live page instead of its strip turns the data-only-write check red. @claim C-DASH-39"""
    seeded(world, CHECKS39, "spec_data_only", "chip_whole_page", bo_row(BO39, "chip_whole_page", "spec_data_only"))


def test_c_dash_40_b_o_ignored_fences_turn_case_a_red(world):
    """C-DASH-40: B_o of case a - a script that ignores fences and reads a heading inside a fence as an element turns the fence checks red. @claim C-DASH-40"""
    for check in ("fence_backtick", "fence_tilde-indent"):
        seeded(world, CHECKS40, check, "ignore_fences", bo_row(BO40, "ignore_fences", check))


def test_c_dash_40_b_o_regex_shapes_turn_cases_i_and_j_red(world):
    """C-DASH-40: B_o of cases i and j - a script that finds shapes with a regular expression over the page text turns the script-string check and the upper-case-name check red. @claim C-DASH-40"""
    for check in ("not_shapes", "names_fold"):
        seeded(world, CHECKS40, check, "regex_shapes", bo_row(BO40, "regex_shapes", check))


def test_c_dash_41_b_o_number_sort_turns_case_b_red(world):
    """C-DASH-41: B_o of case b - a script that sorts values as numbers when they parse turns the ring order checks red. @claim C-DASH-41"""
    for check in ("order_ring_text_order", "order_digit_text_order"):
        seeded(world, CHECKS41, check, "numeric_sort", bo_row(BO41, "numeric_sort", check))


def test_c_dash_41_b_o_stop_at_first_fault_turns_case_e_red(world):
    """C-DASH-41: B_o of case e - a script that stops at the first fault turns the markers-first and docs-line-last order checks red. @claim C-DASH-41"""
    for check in ("order_markers_first", "order_all_groups_with_phase", "order_docs_line_last"):
        seeded(world, CHECKS41, check, "stop_at_first", bo_row(BO41, "stop_at_first", check))


def test_c_dash_42_b_o_copy_before_ignore_line_turns_cases_g_and_j_red(world):
    """C-DASH-42: B_o of cases g and j - a script that writes the copy before the ignore line turns the folder-is-a-file check and the ignore-file-is-a-folder check red. @claim C-DASH-42"""
    for check in ("io_folder-file_absent", "gitignore_dir_empty"):
        seeded(world, CHECKS42, check, "copy_before_ignore", bo_row(BO42, "copy_before_ignore", check))


def test_c_dash_42_b_o_blind_append_turns_case_c_red(world):
    """C-DASH-42: B_o of case c - a script that appends the ignore line without looking for it first turns the has-line check red. @claim C-DASH-42"""
    seeded(world, CHECKS42, "ign_has-line", "append_blindly", bo_row(BO42, "append_blindly", "ign_has-line"))


# ---- positive controls: the unmutated double passes every check -------------------------------------------------
@pytest.mark.parametrize("name", sorted(CHECKS39))
def test_c_dash_39_double_meets_every_check(world, name):
    """C-DASH-39: the unmutated reference script passes the check, so the check fails only for a real fault. @claim C-DASH-39"""
    CHECKS39[name](world(ref_src()))


@pytest.mark.parametrize("name", sorted(CHECKS40))
def test_c_dash_40_double_meets_every_check(world, name):
    """C-DASH-40: the unmutated reference script passes the check, so the check fails only for a real fault. @claim C-DASH-40"""
    CHECKS40[name](world(ref_src()))


@pytest.mark.parametrize("name", sorted(CHECKS41))
def test_c_dash_41_double_meets_every_check(world, name):
    """C-DASH-41: the unmutated reference script passes the check, so the check fails only for a real fault. @claim C-DASH-41"""
    CHECKS41[name](world(ref_src()))


@pytest.mark.parametrize("name", sorted(CHECKS42))
def test_c_dash_42_double_meets_every_check(world, name):
    """C-DASH-42: the unmutated reference script passes the check, so the check fails only for a real fault. @claim C-DASH-42"""
    CHECKS42[name](world(ref_src()))
