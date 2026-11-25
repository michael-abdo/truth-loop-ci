"""Tests for the build dashboard page claims C-DASH-43, C-DASH-44, C-DASH-45 and C-DASH-46.

Lane: the starter page (skills/pipeline/templates/build-dashboard.html) and its page script.
Source of the claims: docs/specs/build-dashboard-claims.md (sections 0, 4 and 5 hold the harness,
the open questions and the fixture convention). These tests hold the claims; the starter page and
dashboard.py do not exist yet, so every test that reads them fails today, by design.

How the tests keep the truth-telling rules:

* Each verdict function (verdict_43 .. verdict_46) holds one claim's predicate and returns the
  list of faults it finds. A test applies it to the real starter, or to a real rendered page.
* Known-bad fixtures (fixtures/known-bad-build-dashboard/<claim id>.json) hold small edits of one
  skeleton page (C-DASH-43.page.html, which meets all four claims). Each case must make the
  verdict function return the fault its tag names; the good skeleton must return none.
* Seeded faults (the bo tests) change the real starter or the real dashboard.py in a temp copy,
  with one change, and the same check must turn red.
* Helpers live in this file only. Nothing here imports dashboard.py or another test file.
* A check that cannot run FAILS: a missing starter, a missing dashboard.py, a missing node, a
  pin mismatch and a double that lacks a member all fail the test, never skip it (section 0.14).

Run from the repo root:
    python3 -m pytest -q plugins/truth-loop/skills/pipeline/scripts/test_build_dashboard_page.py
"""
import hashlib
import html
import html.parser
import itertools
import json
import math
import os
import re
import shutil
import stat
import subprocess
import sys

import pytest

sys.dont_write_bytecode = True

HERE = os.path.dirname(os.path.abspath(__file__))
PLUGIN = os.path.dirname(os.path.dirname(os.path.dirname(HERE)))
TEMPLATES = os.path.join(PLUGIN, "skills", "pipeline", "templates")
STARTER = os.path.join(TEMPLATES, "build-dashboard.html")
FIXDIR = os.path.join(PLUGIN, "fixtures", "known-bad-build-dashboard")
TIMEOUT = 60

PINS = {
    "ledger.py": "d5dee7bd2832221545b7805d89aa8faafca46e6cc5607605e9ce5f28426ab985",
    "gate_phase.py": "e086657ba8f0ec78153c706715bc7a3ab794de751f147f034a84113bb5e353d0",
    "truth_gate.py": "7e644d323346693bbe2cef88fa6a6f4edf72056f6d8bf3095da6a3ea9ec6578b",
    "pipeline_config.py": "e807eb6bf08389df997d54611c824ba8400bb6c6357da1b775533a8b3e7adc21",
    "spec_check.py": "4b82c10a02747db79b25c4b7500b5e138a11533db7afc0623ca8618d4c4fb25c",
    "dashboard_match.py": "16924d1593df49b4ac4fe3ba129f837dc76ffb7edf738bb8fd24ccd5c21b0396",
    "pin_pull.py": "d6149190915882e79c36c1dbcc676298bff738a2bccfa5d5d94115c4ddcd8a2f",
    "agnostic_check.py": "eac362661a05d2c9ad0c0de48061d79fab418e99a48ea538ae6e630578a58835",
}

PHASES = [
    "design-signoff", "spec", "spec-inspection", "dashboard-match", "claim", "test", "review",
    "handoff", "build", "infra-proof", "codebase", "staging", "mike-test", "demo",
    "dashboard-lint", "trail",
]
RING_OF = {
    "claim": "0", "test": "0", "review": "0", "handoff": "0", "build": "0", "infra-proof": "0",
    "codebase": "0", "spec": "1", "spec-inspection": "1", "dashboard-match": "1", "staging": "1",
    "dashboard-lint": "1", "mike-test": "2", "design-signoff": "3", "demo": "3", "trail": "3",
}
RINGS = ["0", "1", "2", "3"]
COLORS = ["green", "amber", "red", "grey"]
STATE_WORD = {"green": "passed", "amber": "stale", "red": "failed", "grey": "not run"}
STORE_KEY = "build-dashboard-view"

BEGIN = b"<!-- build-dashboard:data:begin -->"
END = b"<!-- build-dashboard:data:end -->"
P0 = (b"<!doctype html>\n<title>acme</title>\n<p>before</p>\n" + BEGIN + b"\n" + END
      + b"\n<p>after</p>\n")
GARBAGE_STARTER = b"\xff\xfe" + BEGIN + b"\n" + BEGIN + b"\n" + END + b"\n"
PAGE_REL = "docs/design/build-dashboard.html"
PATH_OK = re.compile(r"^[A-Za-z0-9_@%+=:,./-]+$")

LEGEND = [
    "A chip reads only the files its row stored; an input a later run would add cannot show.",
    "A sign-off is not tied to the bytes of the design it signed.",
    "A refused call writes no row, so its phase shows unchanged.",
    "Rings 0, 1 and 3 read amber at best until build, codebase, staging and trail write rows.",
    "There is no building-now color; a phase with work under way and no row reads grey.",
]

# machine path patterns of C-DASH-43, built from pieces so that no root name stands in this file
_ROOTS = ["Users", "home", "root", "private", "tmp", "var", "opt", "srv", "mnt", "Volumes"]
GENERIC_PATH = re.compile(r"(?<![A-Za-z0-9._~-])/(?:" + "|".join(_ROOTS) + r")/")
DRIVE_PATH = re.compile(r"(?<![A-Za-z0-9])[A-Za-z]:\\[A-Za-z0-9._ -]+\\")


# --------------------------------------------------------------------------------------
# small helpers
# --------------------------------------------------------------------------------------

def need(ok, msg):
    """A check that cannot run or cannot hold FAILS with a plain message."""
    if not ok:
        pytest.fail(msg, pytrace=False)


def sha(b):
    return hashlib.sha256(b).hexdigest()


def J(x):
    """A fixture string may be a list of parts, joined at load (no literal machine path on disk)."""
    if isinstance(x, str):
        return x
    return "".join(J(p) for p in x)


def fill(text, ctx):
    """Replace the placeholders of a fixture string with the live values of this run."""
    ctx = ctx or {}
    for key, val in ctx.items():
        text = text.replace("@" + key + "@", val)
    return text


def fill_json(obj, ctx):
    if isinstance(obj, str):
        return fill(J(obj), ctx)
    if isinstance(obj, list):
        return [fill_json(x, ctx) for x in obj]
    if isinstance(obj, dict):
        return {fill(J(k), ctx): fill_json(v, ctx) for k, v in obj.items()}
    return obj


def read_bytes(path):
    with open(path, "rb") as fh:
        return fh.read()


def write_bytes(path, data):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "wb") as fh:
        fh.write(data)


def starter_bytes():
    need(os.path.isfile(STARTER) and not os.path.islink(STARTER),
         "the starter page skills/pipeline/templates/build-dashboard.html does not exist "
         "as a regular file (C-DASH-43)")
    return read_bytes(STARTER)


def skeleton():
    path = os.path.join(FIXDIR, "C-DASH-43.page.html")
    need(os.path.isfile(path), "the skeleton page fixture C-DASH-43.page.html is missing")
    return read_bytes(path)


# --------------------------------------------------------------------------------------
# the data region (section 0.4)
# --------------------------------------------------------------------------------------

def markers_ok(b):
    return (b.count(BEGIN) == 1 and b.count(END) == 1 and b.index(BEGIN) < b.index(END))


def region(b):
    need(markers_ok(b), "the page does not hold exactly one BEGIN and one END with BEGIN first")
    return b[b.index(BEGIN) + len(BEGIN):b.index(END)]


def strip(b):
    need(markers_ok(b), "the page does not hold exactly one BEGIN and one END with BEGIN first")
    i = b.index(BEGIN) + len(BEGIN)
    return b[:i] + b"\n" + b[b.index(END):]


def set_region(b, new):
    need(markers_ok(b), "the page does not hold exactly one BEGIN and one END with BEGIN first")
    i = b.index(BEGIN) + len(BEGIN)
    return b[:i] + new + b[b.index(END):]


def W(block):
    """The region a write puts around a block (bytes in, bytes out)."""
    return b'\n<script type="application/json" id="build-data">' + block + b"</script>\n"


def E(obj):
    """The block text of R-DASH-10: sorted keys, no spaces, ASCII, and <, > and & as escapes."""
    text = json.dumps(obj, sort_keys=True, separators=(",", ":"), ensure_ascii=True)
    return text.replace("<", "\\u003c").replace(">", "\\u003e").replace("&", "\\u0026")


def read_block(b):
    r = region(b)
    m = re.fullmatch(rb'\n<script type="application/json" id="build-data">([^<]*)</script>\n', r)
    need(m is not None, "the data region is not W(block): %r" % (r[:80],))
    return json.loads(m.group(1).decode("utf-8"))


def page_with_block(base, block):
    return set_region(base, W(E(block).encode("ascii")))


# --------------------------------------------------------------------------------------
# fixtures: known-bad cases, applied as edits to the skeleton page
# --------------------------------------------------------------------------------------

def load_fixture(nn):
    path = os.path.join(FIXDIR, "C-DASH-%d.json" % nn)
    need(os.path.isfile(path), "fixture file C-DASH-%d.json is missing" % nn)
    with open(path, "r", encoding="utf-8") as fh:
        doc = json.load(fh)
    need(doc.get("claim") == "C-DASH-%d" % nn, "fixture C-DASH-%d.json names another claim" % nn)
    cases = doc.get("cases")
    need(isinstance(cases, list) and cases, "fixture C-DASH-%d.json holds no cases" % nn)
    out = {}
    for case in cases:
        out[case["name"][0]] = case
    need(len(out) == len(cases), "fixture C-DASH-%d.json repeats a case letter" % nn)
    return out


def fixture_case(nn, letter):
    cases = load_fixture(nn)
    need(letter in cases, "fixture C-DASH-%d.json has no case %s" % (nn, letter))
    return cases[letter]


def apply_edits(base, edits, ctx=None):
    """Apply a case's edits to bytes. Each edit must match exactly as often as it says."""
    out = base
    for i, e in enumerate(edits):
        if "block" in e:
            out = page_with_block(out, fill_json(e["block"], ctx))
            continue
        rep = fill(J(e.get("replace", "")), ctx).encode("utf-8")
        n = e.get("count", 1)
        if "find" in e:
            find = fill(J(e["find"]), ctx).encode("utf-8")
            got = out.count(find)
            need(got == n, "edit %d: %d match(es) of %r, expected %d" % (i, got, find[:70], n))
            out = out.replace(find, rep)
        else:
            rx = re.compile(fill(J(e["re"]), ctx).encode("utf-8"), re.S)
            got = len(rx.findall(out))
            need(got == n, "edit %d: %d match(es) of regex %r, expected %d"
                 % (i, got, e["re"][:70], n))
            out = rx.sub(lambda m: rep, out)
    return out


def case_page(nn, letter, ctx=None):
    case = fixture_case(nn, letter)
    return case, apply_edits(skeleton(), case.get("edits", []), ctx)


# --------------------------------------------------------------------------------------
# a scan of one page (html.parser; tags outside scripts, styles and comments)
# --------------------------------------------------------------------------------------

VOID = {"area", "base", "br", "col", "embed", "hr", "img", "input", "link", "meta", "param",
        "source", "track", "wbr"}


class PageScan(html.parser.HTMLParser):
    """Collects every start and self-closing tag, every script and style, and the legend text."""

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.stack = []
        self.tags = []
        self.scripts = []
        self.styles = []
        self.legend = []
        self._cur = None
        self._legend_at = None
        self._template = 0      # template start tags not yet closed, a self-closing one included,
                                # since a browser opens <template/> (C-DASH-46 rule 4)
        self._inert_at = ("math", "noscript")   # a style inside these is no sheet a browser
                                                # applies: a MathML style, or raw text while
                                                # scripts run (C-DASH-46 rule 4)

    def _open(self, tag, attrs, closed):
        attrs = [(k, "" if v is None else v) for k, v in attrs]
        rec = {"tag": tag, "attrs": attrs, "in_svg": "svg" in self.stack, "closed": closed}
        self.tags.append(rec)
        if tag == "template":
            self._template += 1
        if tag == "script":
            self._cur = {"attrs": attrs, "text": []}
            self.scripts.append(self._cur)
        elif tag == "style":
            self._cur = {"attrs": attrs, "text": [],
                         "inert": self._template > 0
                         or any(t in self.stack for t in self._inert_at)}
            self.styles.append(self._cur)
        if not closed and tag not in VOID:
            self.stack.append(tag)
            if self._legend_at is None and ("id", "legend") in attrs:
                self._legend_at = len(self.stack) - 1

    def handle_starttag(self, tag, attrs):
        self._open(tag, attrs, False)

    def handle_startendtag(self, tag, attrs):
        self._open(tag, attrs, True)

    def handle_endtag(self, tag):
        if tag in ("script", "style"):
            self._cur = None
        if tag == "template" and self._template:
            self._template -= 1
        if tag in self.stack:
            while self.stack:
                top = self.stack.pop()
                if self._legend_at is not None and len(self.stack) == self._legend_at:
                    self._legend_at = -1
                if top == tag:
                    break

    def handle_data(self, data):
        if self._cur is not None:
            self._cur["text"].append(data)
        elif self._legend_at is not None and self._legend_at >= 0 \
                and len(self.stack) > self._legend_at:
            self.legend.append(data)


def scan_page(b):
    """Scan page bytes (strict UTF-8). A page that does not decode is a fault the callers hold."""
    sc = PageScan()
    sc.feed(b.decode("utf-8"))
    sc.close()
    for s in sc.scripts + sc.styles:
        s["text"] = "".join(s["text"])
    return sc


def attr_of(rec, name):
    for k, v in rec["attrs"]:
        if k == name:
            return v
    return None


def shapes_of(sc):
    return [t for t in sc.tags if any(attr_of(t, a) is not None
                                      for a in ("data-phase", "data-ring", "data-element"))]


def legend_text(sc):
    return " ".join("".join(sc.legend).split())


CLASSIC_TYPES = ("", "text/javascript", "module")


def script_type(rec):
    t = attr_of(rec, "type")
    return None if t is None else t.strip().lower()


def page_scripts(sc):
    """The page script: every script whose type is absent, empty, text/javascript or module."""
    return [s for s in sc.scripts if script_type(s) in (None,) + CLASSIC_TYPES]


def page_script_text(sc):
    return "\n".join(s["text"] for s in page_scripts(sc))


def machine_path_hits(text, literals, generic):
    hits = []
    for lit in literals:
        if lit and lit != "/" and lit in text:
            hits.append("holds the path of this run: %s" % ("home" if lit == HOME else "a temp path"))
    if generic:
        if GENERIC_PATH.search(text):
            hits.append("matches the generic machine path pattern")
        if DRIVE_PATH.search(text):
            hits.append("matches the drive path pattern")
    return hits


HOME = os.path.expanduser("~")


def path_literals(extra=()):
    lits = {os.path.abspath(PLUGIN), os.path.realpath(PLUGIN), HOME}
    lits.update(os.path.realpath(x) for x in extra)
    lits.update(extra)
    return sorted(x for x in lits if x and x != "/")


# --------------------------------------------------------------------------------------
# the harness of section 0: T (temp root), S (script copy), R (repo), run(argv)
# --------------------------------------------------------------------------------------

def make_T(tmp_path):
    T = os.path.realpath(str(tmp_path))
    need(os.path.isdir(T), "the temp root T does not exist")
    return T


def check_pins(S):
    """Each test that uses S first asserts the eight pinned scripts hash to their pins."""
    for name, want in sorted(PINS.items()):
        p = os.path.join(S, name)
        need(os.path.isfile(p), "pinned script %s is missing from S" % name)
        need(sha(read_bytes(p)) == want, "pinned script %s in S does not hash to its pin" % name)


def build_S(T, templates="copy"):
    """S = T/plug/skills/pipeline/scripts, a copy of the scripts; ../templates by state."""
    plug = os.path.join(T, "plug")
    S = os.path.join(plug, "skills", "pipeline", "scripts")
    need(not os.path.exists(S), "S already exists in this T")
    shutil.copytree(HERE, S, ignore=shutil.ignore_patterns("__pycache__", "test_*", "*.pyc"))
    check_pins(S)
    need(os.path.isfile(os.path.join(S, "dashboard.py")),
         "dashboard.py does not exist in skills/pipeline/scripts (the claims need it)")
    tdir = os.path.join(plug, "skills", "pipeline", "templates")
    if templates == "copy":
        need(os.path.isdir(TEMPLATES), "the folder skills/pipeline/templates does not exist")
        shutil.copytree(TEMPLATES, tdir)
    elif templates == "garbage":
        write_bytes(os.path.join(tdir, "build-dashboard.html"), GARBAGE_STARTER)
    else:
        need(templates == "none", "unknown templates state %r" % templates)
    return S


def make_R(T, name="acme"):
    R = os.path.join(T, name)
    need(PATH_OK.match(R) is not None, "the repo path %r holds a character the harness bans" % R)
    os.makedirs(os.path.join(R, "docs", "design"))
    return R


_cwd_n = [0]


def fresh_cwd(T):
    _cwd_n[0] += 1
    d = os.path.join(T, "cwd%04d" % _cwd_n[0])
    os.makedirs(d)
    return d


def run_cmd(argv, T, timeout=TIMEOUT):
    """exit code, stdout bytes, stderr bytes. Fresh empty cwd, env PATH only, stdin closed."""
    cwd = fresh_cwd(T)
    env = {"PATH": os.environ.get("PATH", "")}
    try:
        p = subprocess.run(argv, cwd=cwd, env=env, stdin=subprocess.DEVNULL,
                           stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=timeout)
    except subprocess.TimeoutExpired:
        pytest.fail("timeout: a run did not end in %d s: %s" % (timeout, " ".join(argv[:3])),
                    pytrace=False)
    return p.returncode, p.stdout, p.stderr


def dash(S, T, argv):
    return run_cmd([sys.executable, "-I", os.path.join(S, "dashboard.py")] + list(argv), T)


def ledger(S, T, R, *args):
    return run_cmd([sys.executable, "-I", os.path.join(S, "ledger.py"), "--repo", R]
                   + list(args), T)


def one_stderr_line(err):
    """The text of a one-line stderr, or None when it is not one line (section 0.5)."""
    try:
        text = err.decode("utf-8")
    except UnicodeDecodeError:
        return None
    if text.endswith("\n"):
        text = text[:-1]
    if not text or "\n" in text:
        return None
    return text


def json_line(out, keys):
    """Parse the one JSON line of stdout; None when it breaks the section 0.5 form."""
    try:
        text = out.decode("utf-8")
    except UnicodeDecodeError:
        return None
    if "\n" in text[:-1]:
        return None
    try:
        pairs = json.loads(text, object_pairs_hook=list)
    except ValueError:
        return None
    if not isinstance(pairs, list) or [k for k, _ in pairs] != keys:
        return None
    return dict(pairs)


def tree_snapshot(root):
    """Path set, with type, mode bits and bytes hash or link target. Times stay out."""
    snap = {}
    for here, dirs, files in os.walk(root):
        for name in dirs + files:
            p = os.path.join(here, name)
            rel = os.path.relpath(p, root)
            st = os.lstat(p)
            mode = stat.S_IMODE(st.st_mode)
            if stat.S_ISLNK(st.st_mode):
                snap[rel] = ("link", mode, os.readlink(p))
            elif stat.S_ISDIR(st.st_mode):
                snap[rel] = ("dir", mode, "")
            else:
                snap[rel] = ("file", mode, sha(read_bytes(p)))
    return snap


# --------------------------------------------------------------------------------------
# ledger seeds, written through the real ledger CLI of S
# --------------------------------------------------------------------------------------

def ledger_ok(S, T, R, *args, codes=(0,)):
    rc, out, err = ledger(S, T, R, *args)
    need(rc in codes, "ledger %s exited %d: %s" % (" ".join(args[:4]), rc, err[:200]))
    return out


def init_ledger(S, T, R):
    ledger_ok(S, T, R, "init")
    need(os.path.isfile(os.path.join(R, ".truth", "ledger.db")), "ledger init made no ledger.db")


def gate_row(S, T, R, slug, stage, status, inputs):
    args = ["--slug", slug, "gate", "--stage", stage, "--checker", "acme-check.py",
            "--status", status]
    for p in inputs:
        args += ["--input", p]
    # a failing row exits 1 and still writes its row
    ledger_ok(S, T, R, *args, codes=(0, 1) if status == "fail" else (0,))


def link_row(S, T, R, slug, element, claim):
    ledger_ok(S, T, R, "--slug", slug, "link", "--from", "element:" + element,
              "--to", "claim:" + claim)


def signoff_row(S, T, R, slug, element, decision, verdict):
    ledger_ok(S, T, R, "--slug", slug, "signoff", "--element", element, "--owner", "acme",
              "--decision", decision, "--verdict", verdict)


def seed_two_slugs(S, T, R, names=("acme-one", "acme-two"), note_a="notes-a.md",
                   note_b="notes-b.md"):
    """Two slugs with every chip color: green, amber (an input changed), red and grey.

    Slug one: claim pass (green), test pass whose input changes later (amber), review fail
    (red), spec pass and mike-test pass. Slug two: claim pass, build fail, handoff pass and
    mike-test pass. Combined over both: ring 0 red, ring 1 amber, ring 2 green, ring 3 grey.
    """
    init_ledger(S, T, R)
    write_bytes(os.path.join(R, "docs", "design", note_a), b"alpha\n")
    write_bytes(os.path.join(R, "docs", "design", note_b), b"bravo\n")
    a = "docs/design/" + note_a
    b = "docs/design/" + note_b
    one, two = names
    gate_row(S, T, R, one, "claim", "pass", [a])
    gate_row(S, T, R, one, "test", "pass", [b])
    gate_row(S, T, R, one, "review", "fail", [a])
    gate_row(S, T, R, one, "spec", "pass", [a])
    gate_row(S, T, R, one, "mike-test", "pass", [a])
    gate_row(S, T, R, two, "claim", "pass", [a])
    gate_row(S, T, R, two, "build", "fail", [a])
    gate_row(S, T, R, two, "handoff", "pass", [a])
    gate_row(S, T, R, two, "mike-test", "pass", [a])
    write_bytes(os.path.join(R, "docs", "design", note_b), b"bravo changed\n")


def seed_elements(S, T, R, slug="acme-one"):
    """ACME-1 signed yes (green), ACME-2 signed no (red), ACME-3 linked with no row (grey)."""
    link_row(S, T, R, slug, "ACME-1", "C-1")
    link_row(S, T, R, slug, "ACME-2", "C-2")
    link_row(S, T, R, slug, "ACME-3", "C-3")
    signoff_row(S, T, R, slug, "ACME-1", "D-1", "yes")
    signoff_row(S, T, R, slug, "ACME-2", "D-2", "no")


NASTY_SLUGS = ("a<b>&c", "x&lt;y")
NASTY_NOTES = ("in<1>&x.md", "in>2&y.md")


def render(S, T, R, extra=()):
    """dashboard.py in write mode on the repo's page P; returns (exit, stdout, stderr)."""
    return dash(S, T, ["--repo", R, "--page", PAGE_REL] + list(extra))


def write_page(R, data):
    write_bytes(os.path.join(R, PAGE_REL), data)


def read_page(R):
    return read_bytes(os.path.join(R, PAGE_REL))


def rendered(S, T, R, starter, extra=()):
    """Write the starter bytes to P, run the write mode, return the rendered page bytes."""
    write_page(R, starter)
    rc, out, err = render(S, T, R, extra)
    need(rc == 0, "dashboard.py write mode exited %d: %r" % (rc, err[:300]))
    return read_page(R)


def flip(color):
    return {"green": "red", "amber": "grey", "red": "green", "grey": "amber"}[color]


def flipped_block(block):
    """The decoy block: the same shape with every color word changed."""
    def walk(x):
        if isinstance(x, dict):
            return {k: walk(v) for k, v in x.items()}
        if isinstance(x, list):
            return [walk(i) for i in x]
        if isinstance(x, str) and x in COLORS:
            return flip(x)
        return x
    return walk(block)


def with_decoy(starter, decoy_block):
    """Insert a decoy data script, with a different id, before BEGIN."""
    need(markers_ok(starter), "the starter does not hold the markers once each, BEGIN first")
    tag = (b'<script type="application/json" id="build-data-old">'
           + E(decoy_block).encode("ascii") + b"</script>\n")
    i = starter.index(BEGIN)
    return starter[:i] + tag + starter[i:]


# --------------------------------------------------------------------------------------
# faults: a verdict function returns the faults it finds, each with a tag and a message
# --------------------------------------------------------------------------------------

class Faults:
    def __init__(self):
        self.items = []

    def add(self, tag, msg):
        self.items.append((tag, msg))

    @property
    def tags(self):
        return sorted({t for t, _ in self.items})

    def __bool__(self):
        return bool(self.items)

    def text(self):
        return "; ".join("%s: %s" % (t, m) for t, m in self.items) or "none"


def expect_clean(f, what):
    need(not f, "%s must pass but the verdict function found: %s" % (what, f.text()))


def expect_fault(f, tag, what):
    need(f, "%s must FAIL (tag %s) but the verdict function passed it" % (what, tag))
    need(tag in f.tags, "%s must fail with tag %s but the tags are %s (%s)"
         % (what, tag, f.tags, f.text()))


# --------------------------------------------------------------------------------------
# C-DASH-43: the starter page
# --------------------------------------------------------------------------------------

def verdict_43_static(st, literals=()):
    """The static part of C-DASH-43 on the bytes of a starter. Expected sets stay in this
    file (the spec's table), never taken from the page under test (T13)."""
    f = Faults()
    if b"\x00" in st:
        f.add("nul", "the starter holds a NUL byte")
    try:
        text = st.decode("utf-8")
    except UnicodeDecodeError:
        f.add("utf8", "the starter does not decode as strict UTF-8")
        return f
    if not markers_ok(st):
        f.add("markers", "the starter does not hold one BEGIN and one END with BEGIN first")
    elif strip(st) != st:
        f.add("strip", "the region between the markers is not a single newline")
    sc = scan_page(st)
    shapes = shapes_of(sc)
    for attr, want, tag in (("data-phase", set(PHASES), "phases"), ("data-ring", set(RINGS), "rings")):
        got = {attr_of(s, attr) for s in shapes if attr_of(s, attr) is not None}
        if got != want:
            f.add(tag, "%s values differ from the table: missing %s, extra %s"
                  % (attr, sorted(want - got), sorted(got - want)))
        inside = {attr_of(s, attr) for s in shapes if s["in_svg"] and attr_of(s, attr) is not None}
        if (got & want) - inside:
            f.add("svg", "%s values %s have no shape inside an svg element"
                  % (attr, sorted((got & want) - inside)))
    if any(attr_of(s, "data-element") is not None for s in shapes):
        f.add("element", "the starter carries a data-element shape")
    for ident in ("view-toggle", "ledger-time", "slug-table", "legend"):
        n = sum(1 for t in sc.tags if attr_of(t, "id") == ident)
        if n != 1:
            f.add("ids", "id %s occurs %d times, expected once" % (ident, n))
    legend = legend_text(sc)
    for i, sentence in enumerate(LEGEND, 1):
        if sentence not in legend:
            f.add("legend", "legend sentence %d is missing or changed" % i)
    if "build-dashboard-view" not in page_script_text(sc):
        f.add("key", "the page script does not hold the literal build-dashboard-view")
    for hit in machine_path_hits(text, path_literals(literals), True):
        f.add("path", "the starter " + hit)
    return f


NEVER_READ_MODES = ("write", "check", "lint", "emit")
NEVER_READ_ARGS = {"write": [], "check": ["--check"], "lint": ["--lint"],
                   "emit": ["--emit-stripped"]}
NEVER_READ_STATES = ("copy", "none", "garbage")


def verdict_43_runs(records):
    """records: {state: {exit, stdout, stderr, tree}} for one mode and one page. All three
    states of ../templates must give the same run (C-DASH-43, never read)."""
    f = Faults()
    for state in NEVER_READ_STATES:
        if state not in records:
            f.add("runs", "no record for state %s" % state)
            return f
    base = records["copy"]
    for state in ("none", "garbage"):
        for field in ("exit", "stdout", "stderr", "tree"):
            if records[state][field] != base[field]:
                f.add("runs", "%s differs between the full S and the S with templates %s"
                      % (field, state))
    return f


def verdict_43_never_read(runs):
    """The never-read verdict over {(page kind, mode): {state: record}}: each pair must give the
    same run from all three states of ../templates, and a write or emit run must succeed in the
    full S, so three equal failures cannot pass for three equal successes (T2)."""
    f = Faults()
    for (kind, mode), recs in sorted(runs.items()):
        for tag, msg in verdict_43_runs(recs).items:
            f.add(tag, "%s/%s: %s" % (kind, mode, msg))
        if mode in ("write", "emit") and "copy" in recs and recs["copy"]["exit"] != 0:
            f.add("vacuous", "%s/%s exited %d in the full S, so the comparison proves nothing"
                  % (kind, mode, recs["copy"]["exit"]))
    return f


def set_templates(S, state):
    """Switch only ../templates: the starter, removed, or a starter of garbage bytes."""
    tdir = os.path.join(os.path.dirname(S), "templates")
    if os.path.lexists(tdir):
        shutil.rmtree(tdir)
    if state == "copy":
        need(os.path.isdir(TEMPLATES), "the folder skills/pipeline/templates does not exist")
        shutil.copytree(TEMPLATES, tdir)
    elif state == "garbage":
        write_bytes(os.path.join(tdir, "build-dashboard.html"), GARBAGE_STARTER)
    else:
        need(state == "none", "unknown templates state %r" % state)


def record_of(rc, out, err, R):
    return {"exit": rc, "stdout": out.decode("latin-1"), "stderr": err.decode("latin-1"),
            "tree": {k: list(v) for k, v in sorted(tree_snapshot(R).items())}}


def never_read_runs(T, S, pages, modes=NEVER_READ_MODES):
    """For each page kind and mode, run from each state of ../templates, from the same
    initial R at the same path. Returns {(kind, mode): {state: record}}."""
    pristine = os.path.join(T, "pristine", "acme")
    os.makedirs(os.path.dirname(pristine))
    R = os.path.join(T, "acme")
    need(PATH_OK.match(R) is not None, "the repo path %r holds a character the harness bans" % R)
    os.makedirs(os.path.join(R, "docs", "design"))
    seed_two_slugs(S, T, R)
    shutil.move(R, pristine)
    out = {}
    for kind, page in pages:
        for mode in modes:
            recs = {}
            for state in NEVER_READ_STATES:
                set_templates(S, state)
                if os.path.lexists(R):
                    shutil.rmtree(R)
                shutil.copytree(pristine, R, symlinks=True)
                write_page(R, page)
                rc, so, se = dash(S, T, ["--repo", R, "--page", PAGE_REL] + NEVER_READ_ARGS[mode])
                recs[state] = record_of(rc, so, se, R)
            out[(kind, mode)] = recs
    return out


def lint_runs_43(T, S, starter):
    """--lint on the starter copy: in R with one element-free design doc, and in R with none."""
    R1 = make_R(T, "acme")
    write_bytes(os.path.join(R1, "docs", "design", "acme.md"),
                b"# Acme\n\nA note with no element heading.\n")
    write_page(R1, starter)
    one = dash(S, T, ["--repo", R1, "--page", PAGE_REL, "--lint"])
    R2 = make_R(T, "acme2")
    write_page(R2, starter)
    none = dash(S, T, ["--repo", R2, "--page", PAGE_REL, "--lint"])
    return one, none


def verdict_43_lint(one, none):
    f = Faults()
    rc, out, err = one
    if rc != 0:
        f.add("lint", "lint in the repo with one design doc exited %d, stderr %r" % (rc, err[:200]))
    else:
        doc = json_line(out, ["ok", "page", "faults"])
        if doc is None or doc["ok"] is not True or doc["page"] != PAGE_REL or doc["faults"] != 0 \
                or isinstance(doc["faults"], bool):
            f.add("lint", "lint stdout is not the clean JSON line: %r" % (out[:200],))
        if err:
            f.add("lint", "lint printed to stderr on a clean page: %r" % (err[:200],))
    rc, out, err = none
    want = "dashboard-lint: no design docs under docs/design"
    if rc != 1:
        f.add("lint", "lint with no design doc exited %d, expected 1" % rc)
    if one_stderr_line(err) != want:
        f.add("lint", "lint with no design doc printed %r, expected exactly the one line %r"
              % (err[:200], want))
    return f


def bf_43(letter, tag, tmp_path):
    """One known-bad case: the verdict function must fail it with the named tag."""
    case = fixture_case(43, letter)
    need(case.get("expect") == tag, "fixture case %s and its test disagree on the tag" % letter)
    T = make_T(tmp_path)
    if "runs" in case:
        runs = load_runs(43, case["runs"])
        expect_fault(verdict_43_runs(runs), tag, "case %s (%s)" % (letter, case["name"]))
        return
    page = apply_edits(skeleton(), case.get("edits", []))
    expect_fault(verdict_43_static(page, [T]), tag, "case %s (%s)" % (letter, case["name"]))


def load_runs(nn, name):
    path = os.path.join(FIXDIR, "C-DASH-%d.%s.json" % (nn, name))
    need(os.path.isfile(path), "run record fixture %s is missing" % os.path.basename(path))
    with open(path, "r", encoding="utf-8") as fh:
        return json.load(fh)


# ---------------- C-DASH-43: tests on the real starter and the real dashboard.py ----------------

def test_c_dash_43_starter_static(tmp_path):
    """C-DASH-43: the starter is a clean regular UTF-8 file that equals its strip, carries the 16
    phases and 4 rings inside an svg, no element, the four ids, the five legend sentences, the
    storage key and no machine path."""
    T = make_T(tmp_path)
    expect_clean(verdict_43_static(starter_bytes(), [T]), "the starter")


def test_c_dash_43_starter_is_regular_file(tmp_path):
    """C-DASH-43: the starter is a regular file, not a link, so no other path stands in for it."""
    need(os.path.lexists(STARTER), "the starter skills/pipeline/templates/build-dashboard.html "
         "does not exist")
    need(not os.path.islink(STARTER), "the starter is a link, not a regular file")
    need(os.path.isfile(STARTER), "the starter is not a regular file")


def test_c_dash_43_lint_on_starter_copy(tmp_path):
    """C-DASH-43: --lint on the starter copy exits 0 with a clean JSON line in a repo with one
    element-free design doc, and exits 1 with only the no-design-docs line in a repo with none."""
    T = make_T(tmp_path)
    S = build_S(T)
    one, none = lint_runs_43(T, S, starter_bytes())
    expect_clean(verdict_43_lint(one, none), "lint on the starter copy")


def test_c_dash_43_never_read(tmp_path):
    """C-DASH-43: dashboard.py never reads the starter: all four modes, on the starter copy and on
    P0, give the same exit code, stdout, stderr and repo tree with ../templates holding the
    starter, removed, or holding garbage bytes."""
    T = make_T(tmp_path)
    S = build_S(T)
    runs = never_read_runs(T, S, [("starter", starter_bytes()), ("p0", P0)])
    need(sorted(runs) == sorted((k, m) for k in ("starter", "p0") for m in NEVER_READ_MODES),
         "the never-read runs do not cover both pages in all four modes: %s" % sorted(runs))
    expect_clean(verdict_43_never_read(runs), "the never-read check")


def test_c_dash_43_empty_scan_fails(tmp_path):
    """C-DASH-43: a page with no shapes at all must fail, so an empty tag scan cannot pass the
    set equalities (T2)."""
    T = make_T(tmp_path)
    empty = b"<!doctype html>\n<title>acme</title>\n" + BEGIN + b"\n" + END + b"\n"
    f = verdict_43_static(empty, [T])
    need({"phases", "rings", "ids", "legend", "key"} <= set(f.tags),
         "an empty page must fail on phases, rings, ids, legend and key; tags: %s" % f.tags)


def test_c_dash_43_skeleton_is_clean(tmp_path):
    """C-DASH-43: the skeleton page that every known-bad case edits passes the verdict function,
    so a case fails for its one edit and for no other reason."""
    T = make_T(tmp_path)
    expect_clean(verdict_43_static(skeleton(), [T]), "the skeleton page")


def test_c_dash_43_bo_old_block(tmp_path):
    """C-DASH-43 B_o: a starter copy whose region holds an old block must fail through strip."""
    T = make_T(tmp_path)
    old = set_region(starter_bytes(), W(b'{"schema":"truth-build-dashboard/1"}'))
    expect_fault(verdict_43_static(old, [T]), "strip", "the starter with an old block")


def test_c_dash_43_bo_ring3_removed(tmp_path):
    """C-DASH-43 B_o: a starter copy whose data-ring 3 shapes lost that attribute must fail
    through the tag scan (R-DASH-13 has no fault for a missing ring, so the scan alone sees it)."""
    T = make_T(tmp_path)
    st = starter_bytes()
    mutated, n = re.subn(rb"""\sdata-ring=(?:"3"|'3'|3)(?=[\s/>])""", b"", st)
    need(n >= 1, "the starter holds no data-ring 3 shape to remove")
    expect_fault(verdict_43_static(mutated, [T]), "rings", "the starter without ring 3")


READS_STARTER = '''import os
import runpy
import sys
_here = os.path.dirname(os.path.abspath(__file__))
try:
    with open(os.path.join(_here, "..", "templates", "build-dashboard.html"), "rb") as _fh:
        _fh.read()
except OSError:
    sys.stderr.write("dashboard.py: starter missing\\n")
    sys.exit(2)
runpy.run_path(os.path.join(_here, "dashboard_orig.py"), run_name="__main__")
'''


def test_c_dash_43_bo_dashboard_reads_starter(tmp_path):
    """C-DASH-43 B_o: a dashboard.py variant that opens ../templates/build-dashboard.html and
    exits 2 when it is missing must turn the never-read check red (case k)."""
    T = make_T(tmp_path)
    S = build_S(T)
    os.rename(os.path.join(S, "dashboard.py"), os.path.join(S, "dashboard_orig.py"))
    write_bytes(os.path.join(S, "dashboard.py"), READS_STARTER.encode("utf-8"))
    runs = never_read_runs(T, S, [("p0", P0)], modes=("write",))
    f = verdict_43_never_read(runs)
    expect_fault(f, "runs", "the variant that reads the starter")
    need_in(f, "runs", "p0/write: ", "the variant that reads the starter")


def test_c_dash_43_a_region_is_two_newlines(tmp_path):
    """C-DASH-43 B_f a: a starter whose region is two newlines. The verdict function must FAIL it with tag strip."""
    bf_43("a", "strip", tmp_path)


def test_c_dash_43_b_trail_shape_removed(tmp_path):
    """C-DASH-43 B_f b: a starter whose only data-phase trail shape was removed. The verdict function must FAIL it with tag phases."""
    bf_43("b", "phases", tmp_path)


def test_c_dash_43_c_phase_with_capital(tmp_path):
    """C-DASH-43 B_f c: a starter holding data-phase Review beside all 16 phase names. The verdict function must FAIL it with tag phases."""
    bf_43("c", "phases", tmp_path)


def test_c_dash_43_d_ring_four(tmp_path):
    """C-DASH-43 B_f d: a starter holding data-ring 4. The verdict function must FAIL it with tag rings."""
    bf_43("d", "rings", tmp_path)


def test_c_dash_43_e_element_shape(tmp_path):
    """C-DASH-43 B_f e: a starter holding a data-element shape. The verdict function must FAIL it with tag element."""
    bf_43("e", "element", tmp_path)


def test_c_dash_43_f_two_legends(tmp_path):
    """C-DASH-43 B_f f: a starter holding two elements with id legend. The verdict function must FAIL it with tag ids."""
    bf_43("f", "ids", tmp_path)


def test_c_dash_43_g_legend_sentence_changed(tmp_path):
    """C-DASH-43 B_f g: a starter whose legend reads rows instead of row in sentence three. The verdict function must FAIL it with tag legend."""
    bf_43("g", "legend", tmp_path)


def test_c_dash_43_h_key_spelled_otherwise(tmp_path):
    """C-DASH-43 B_f h: a starter whose page script stores the pick under build_dashboard_view. The verdict function must FAIL it with tag key."""
    bf_43("h", "key", tmp_path)


def test_c_dash_43_i_home_path_in_svg_title(tmp_path):
    """C-DASH-43 B_f i: a starter whose svg title holds an absolute home path that only the generic pattern catches. The verdict function must FAIL it with tag path."""
    bf_43("i", "path", tmp_path)


def test_c_dash_43_j_nul_in_comment(tmp_path):
    """C-DASH-43 B_f j: a starter holding a NUL byte inside an HTML comment. The verdict function must FAIL it with tag nul."""
    bf_43("j", "nul", tmp_path)


def test_c_dash_43_k_lint_prints_without_templates(tmp_path):
    """C-DASH-43 B_f k: a run record where lint without templates printed a stderr line the full S did not. The verdict function must FAIL it with tag runs."""
    bf_43("k", "runs", tmp_path)


def test_c_dash_43_l_phase_shapes_are_divs(tmp_path):
    """C-DASH-43 B_f l: a starter whose phase shapes are html div elements outside any svg. The verdict function must FAIL it with tag svg."""
    bf_43("l", "svg", tmp_path)


# --------------------------------------------------------------------------------------
# the corpus of C-DASH-45 (also the scope of C-DASH-44): pages the real script renders
# --------------------------------------------------------------------------------------

ATTRS = ("data-phase", "data-element", "data-ring")
MAP_OF = {"data-phase": "phases", "data-element": "elements", "data-ring": "rings"}
ODD_NAMES = ["constructor", "__proto__", "toString", "hasOwnProperty", "00", ""]
SVG_RE = re.compile(rb"<svg\b.*?</svg>", re.S | re.I)
SHAPE_ATTR_RE = re.compile(rb"\bdata-(?:phase|ring|element)\b")


def color_for(block, attr, value):
    """What R-DASH-16 says a value of one attribute paints: the map's colour, else grey."""
    mapping = block["combined"][MAP_OF[attr]]
    return mapping[value] if isinstance(mapping, dict) and value in mapping else "grey"


def distinct_triple(block):
    """A phase, an element and a ring whose three colours differ, taken from the block itself."""
    comb = block["combined"]
    for p in PHASES:
        for e in sorted(comb["elements"]):
            for r in RINGS:
                if len({comb["phases"][p], comb["elements"][e], comb["rings"][r]}) == 3:
                    return p, e, r
    pytest.fail("the block gives no phase, element and ring with three different colours, so "
                "the corpus cannot test which attribute decides (floor)", pytrace=False)


def shape_specs(block):
    """Attribute lists of the test shapes: each phase, ring and element id, the odd names, every
    order of two and of three of the three attributes, and an unknown phase beside a live ring."""
    comb = block["combined"]
    specs = [[("data-phase", p)] for p in PHASES]
    specs += [[("data-ring", r)] for r in RINGS]
    specs += [[("data-element", e)] for e in sorted(comb["elements"]) + ["ACME-9"]]
    for attr in ATTRS:
        specs += [[(attr, v)] for v in ODD_NAMES]
    p, e, r = distinct_triple(block)
    vals = {"data-phase": p, "data-element": e, "data-ring": r}
    specs += [[(a, vals[a]), (b, vals[b])] for a, b in itertools.permutations(ATTRS, 2)]
    specs += [[(a, vals[a]) for a in order] for order in itertools.permutations(ATTRS)]
    live = next((k for k in RINGS if comb["rings"][k] != "grey"), None)
    need(live is not None, "no ring of the block reads a colour but grey, so the corpus cannot "
         "test an unknown phase beside a live ring (floor)")
    specs.append([("data-phase", "constructor"), ("data-ring", live)])
    specs.append([("data-ring", live), ("data-phase", "constructor")])
    return specs


def shape_markup(block):
    parts = []
    for spec in shape_specs(block):
        attrs = "".join(' %s="%s"' % (k, html.escape(v, quote=True)) for k, v in spec)
        parts.append("<rect%s/>" % attrs)
    return ('<svg viewBox="0 0 400 300" role="img" aria-label="test shapes">\n'
            + "\n".join(parts) + "\n</svg>").encode("utf-8")


def replace_pictures(starter, markup):
    """The starter with its pictures (svg elements that carry shapes) replaced: the first by the
    test shapes, the others by nothing. Page script, toggle, legend and table stay."""
    spans = [m for m in SVG_RE.finditer(starter) if SHAPE_ATTR_RE.search(m.group(0))]
    need(spans, "the starter holds no svg picture with data-phase or data-ring shapes to replace")
    out = []
    pos = 0
    for k, m in enumerate(spans):
        out.append(starter[pos:m.start()])
        out.append(markup if k == 0 else b"")
        pos = m.end()
    out.append(starter[pos:])
    return b"".join(out)


def corpus_pages(T, S, st=None):
    """The four pages of the corpus, each rendered by the real dashboard.py from the starter bytes
    `st` (the real starter when none is given): (name, page bytes).

    1 the starter over a two-slug ledger with all four chip colours and linked elements;
    2 the starter with test shapes for its pictures, over the same ledger;
    3 the starter over a ledger whose slugs and stored input paths hold <, > and &;
    4 the starter with a decoy data block inserted before BEGIN, then rendered.
    """
    st = starter_bytes() if st is None else st
    R1 = make_R(T, "acme")
    seed_two_slugs(S, T, R1)
    seed_elements(S, T, R1)
    p1 = rendered(S, T, R1, st)
    b1 = read_block(p1)
    p2 = rendered(S, T, R1, replace_pictures(st, shape_markup(b1)))
    R3 = make_R(T, "acme3")
    seed_two_slugs(S, T, R3, NASTY_SLUGS, NASTY_NOTES[0], NASTY_NOTES[1])
    write_bytes(os.path.join(R3, "docs", "design", NASTY_NOTES[0]), b"alpha changed\n")
    p3 = rendered(S, T, R3, st)
    p4 = rendered(S, T, R1, with_decoy(st, flipped_block(b1)))
    return [("two_slugs", p1), ("test_shapes", p2), ("nasty", p3), ("decoy", p4)]


# --------------------------------------------------------------------------------------
# C-DASH-44: the page script touches storage only inside try, names no network call
# --------------------------------------------------------------------------------------

class LexError(Exception):
    pass


JS_SPACE = set(" \t\x0b\x0c﻿          "
               "     　")
JS_LINE_END = set("\n\r  ")
DIGITS = set("0123456789")
REGEX_KEYWORDS = {"return", "typeof", "instanceof", "in", "new", "delete", "void", "throw",
                  "case", "do", "else", "break", "continue", "debugger", "default", "extends"}
AMBIGUOUS_BEFORE_SLASH = {"of", "yield", "await"}
NON_MEMBER_KEYWORDS = {"break", "case", "catch", "class", "const", "continue", "debugger",
                       "default", "delete", "do", "else", "enum", "export", "extends", "finally",
                       "for", "function", "if", "import", "in", "instanceof", "new", "return",
                       "switch", "throw", "try", "typeof", "var", "void", "while", "with"}
JS_KEYWORDS = NON_MEMBER_KEYWORDS | {"this", "super", "null", "true", "false", "yield", "let",
                                     "static", "implements", "interface", "package", "private",
                                     "protected", "public", "await", "async", "of", "get", "set"}
CONTROL_HEADS = {"if", "for", "while", "with", "switch", "catch"}
REGEX_FLAGS = set("dgimsuyv")
NUM_RE = re.compile(r"(?:0[xXbBoO][0-9a-fA-F_]+|(?:\d[\d_]*\.?[\d_]*|\.\d[\d_]*)"
                    r"(?:[eE][+-]?\d[\d_]*)?)n?", re.ASCII)
UESC_RE = re.compile(r"\\u(?:([0-9a-fA-F]{4})|\{([0-9a-fA-F]+)\})")
PUNCT_RE = re.compile(
    r">>>=|\.\.\.|===|!==|\*\*=|<<=|>>=|>>>|&&=|\|\|=|\?\?=|=>|==|!=|<=|>=|&&|\|\||\?\?"
    r"|\?\.(?!\d)|\+\+|--|\+=|-=|\*=|/=|%=|&=|\|=|\^=|<<|>>|\*\*|[{}()\[\];,<>+\-*/%&|^!~?:=.@#]")
HEXDIGITS = set("0123456789abcdefABCDEF")
SIMPLE_ESCAPES = {"n": "\n", "t": "\t", "r": "\r", "b": "\b", "f": "\f", "v": "\v", "0": "\0"}


def _name_start(c):
    """A character that may start a JavaScript name. Python's XID_Start is a subset of the
    ID_Start JavaScript uses, so a name the test cannot read fails closed as LexError."""
    return len(c) == 1 and (c in "$_" or c.isidentifier())


def _name_part(c):
    return len(c) == 1 and (c in "$‌‍" or ("a" + c).isidentifier())


def _unescape(raw):
    """The text a string or template chunk holds once its escapes are read."""
    out = []
    i = 0
    n = len(raw)
    while i < n:
        c = raw[i]
        if c != "\\":
            out.append(c)
            i += 1
            continue
        i += 1
        if i >= n:
            break
        c = raw[i]
        if c == "u":
            if raw[i + 1:i + 2] == "{":
                j = raw.find("}", i + 2)
                if j != -1 and raw[i + 2:j] and set(raw[i + 2:j]) <= HEXDIGITS:
                    try:
                        out.append(chr(int(raw[i + 2:j], 16)))
                    except (ValueError, OverflowError):
                        out.append("?")
                    i = j + 1
                    continue
            digits = raw[i + 1:i + 5]
            if len(digits) == 4 and set(digits) <= HEXDIGITS:
                out.append(chr(int(digits, 16)))
                i += 5
                continue
            out.append("u")
            i += 1
        elif c == "x":
            digits = raw[i + 1:i + 3]
            if len(digits) == 2 and set(digits) <= HEXDIGITS:
                out.append(chr(int(digits, 16)))
                i += 3
                continue
            out.append("x")
            i += 1
        elif c in SIMPLE_ESCAPES:
            out.append(SIMPLE_ESCAPES[c])
            i += 1
        elif c == "\r" and raw[i + 1:i + 2] == "\n":
            i += 2
        elif c in "\n\r\u2028\u2029":
            i += 1
        else:
            out.append(c)
            i += 1
    return "".join(out)


def _member_name(toks, idx):
    """Whether token idx is a property or private name: right after ".", "?." or "#"."""
    return idx > 0 and toks[idx - 1][0] == "p" and toks[idx - 1][1] in (".", "?.", "#")


def _paren_open(toks, close):
    """The index of the "(" that the ")" at index close ends."""
    depth = 0
    k = close
    while k >= 0:
        kind, val, _ = toks[k]
        if kind == "p" and val == ")":
            depth += 1
        elif kind == "p" and val == "(":
            depth -= 1
            if depth == 0:
                return k
        k -= 1
    raise LexError("unbalanced ) at offset %d" % toks[close][2])


def _is_control_head(toks, open_idx, heads):
    """Whether the "(" at open_idx opens the head of one of the statements in heads (for await
    included): then a statement, not a value, follows its ")"."""
    h = open_idx - 1
    if h < 0 or toks[h][0] != "id" or _member_name(toks, h):
        return False
    if toks[h][1] in heads:
        return True
    return "for" in heads and toks[h][1] == "await" and h >= 1 \
        and toks[h - 1][:2] == ("id", "for") and not _member_name(toks, h - 1)


def _regex_ok(toks, base):
    """Whether a slash here starts a regular expression. Where the tokens so far cannot tell a
    regular expression from a division (after }, ++, --, of, yield, await or a break label), the
    lexer fails closed with LexError instead of guessing."""
    if len(toks) <= base:
        return True
    last = len(toks) - 1
    kind, val, pos = toks[last]
    if kind in ("num", "str", "tpl", "re"):
        return False
    if kind == "id":
        if _member_name(toks, last):
            return False
        if val in AMBIGUOUS_BEFORE_SLASH:
            raise LexError("a slash after %s at offset %d: regular expression or division"
                           % (val, pos))
        if last >= 1 and toks[last - 1][0] == "id" and toks[last - 1][1] in ("break", "continue") \
                and not _member_name(toks, last - 1):
            raise LexError("a slash after the label of %s at offset %d" % (toks[last - 1][1], pos))
        return val in REGEX_KEYWORDS
    if val == ")":
        return _is_control_head(toks, _paren_open(toks, last), ("if", "for", "while", "with"))
    if val == "]":
        return False
    if val in ("}", "++", "--"):
        raise LexError("a slash after %s at offset %d: regular expression or division"
                       % (val, pos))
    return True


def _lex_string(src, i, toks):
    q = src[i]
    j = i + 1
    n = len(src)
    while j < n:
        c = src[j]
        if c == "\\":
            j += 3 if src[j + 1:j + 3] == "\r\n" else 2
            continue
        if c == q:
            toks.append(("str", _unescape(src[i + 1:j]), i))
            return j + 1
        if c in "\n\r":
            break
        j += 1
    raise LexError("unterminated string at offset %d" % i)


def _lex_template(src, i, toks):
    n = len(src)
    j = i + 1
    start = j
    while True:
        if j >= n:
            raise LexError("unterminated template at offset %d" % i)
        c = src[j]
        if c == "\\":
            j += 2
            continue
        if c == "`":
            toks.append(("tpl", _unescape(src[start:j]), start))
            return j + 1
        if c == "$" and src[j + 1:j + 2] == "{":
            toks.append(("tpl", _unescape(src[start:j]), start))
            j = _lex_run(src, j + 2, toks, True)
            start = j
            continue
        j += 1


def _lex_regex(src, i, toks):
    n = len(src)
    j = i + 1
    in_class = False
    while j < n:
        c = src[j]
        if c in JS_LINE_END:
            break
        if c == "\\":
            if j + 1 >= n or src[j + 1] in JS_LINE_END:
                break
            j += 2
            continue
        if in_class:
            if c == "]":
                in_class = False
        elif c == "[":
            in_class = True
        elif c == "/":
            k = j + 1
            while k < n and (_name_part(src[k]) or src[k] == "\\"):
                k += 1
            flags = src[j + 1:k]
            if any(ch not in REGEX_FLAGS for ch in flags) or len(set(flags)) != len(flags):
                raise LexError("bad regular expression flags %r at offset %d" % (flags, j))
            toks.append(("re", src[i:k], i))
            return k
        j += 1
    raise LexError("unterminated regular expression at offset %d" % i)


def _lex_ident(src, i, toks):
    n = len(src)
    j = i
    out = []
    escaped = False
    while j < n:
        c = src[j]
        if c == "\\":
            m = UESC_RE.match(src, j)
            if m is None:
                raise LexError("bad escape in a name at offset %d" % j)
            try:
                out.append(chr(int(m.group(1) or m.group(2), 16)))
            except (ValueError, OverflowError):
                raise LexError("bad escape in a name at offset %d" % j)
            escaped = True
            j = m.end()
        elif _name_start(c) if j == i else _name_part(c):
            out.append(c)
            j += 1
        else:
            break
    name = "".join(out)
    if escaped and name in JS_KEYWORDS:
        raise LexError("the keyword %s written with an escape at offset %d" % (name, i))
    toks.append(("id", name, i))
    return j


def _lex_run(src, i, toks, in_tpl):
    """Lex from offset i. Inside a template expression, stop after its closing brace. Only the
    characters JavaScript reads as space or line end are skipped; any other character that starts
    no token raises LexError."""
    n = len(src)
    base = len(toks)
    depth = 0
    while i < n:
        c = src[i]
        if c in JS_SPACE or c in JS_LINE_END:
            i += 1
            continue
        if src.startswith("<!--", i) or src.startswith("-->", i) \
                or (c == "<" and src.startswith("<!--", i + 1)) \
                or (c == "-" and src.startswith("-->", i + 1)):
            raise LexError("an HTML-like comment (<!-- or -->) at offset %d" % i)
        if src.startswith("//", i):
            j = i + 2
            while j < n and src[j] not in JS_LINE_END:
                j += 1
            i = j
        elif src.startswith("/*", i):
            j = src.find("*/", i + 2)
            if j < 0:
                raise LexError("unterminated comment at offset %d" % i)
            i = j + 2
        elif c in "'\"":
            i = _lex_string(src, i, toks)
        elif c == "`":
            i = _lex_template(src, i, toks)
        elif c == "/" and _regex_ok(toks, base):
            i = _lex_regex(src, i, toks)
        elif c in DIGITS or (c == "." and src[i + 1:i + 2] in DIGITS):
            m = NUM_RE.match(src, i)
            if m is None:
                raise LexError("bad number at offset %d" % i)
            toks.append(("num", m.group(0), i))
            i = m.end()
        elif _name_start(c) or c == "\\":
            i = _lex_ident(src, i, toks)
        elif c == "#":
            nxt = src[i + 1:i + 2]
            if not (nxt == "\\" or _name_start(nxt)):
                raise LexError("# not followed by a name at offset %d" % i)
            toks.append(("p", "#", i))
            i += 1
        else:
            if c == "}" and in_tpl and depth == 0:
                return i + 1
            m = PUNCT_RE.match(src, i)
            if m is None:
                raise LexError("unexpected character %r at offset %d" % (c, i))
            val = m.group(0)
            if in_tpl and val == "{":
                depth += 1
            elif in_tpl and val == "}":
                depth -= 1
            toks.append(("p", val, i))
            i = m.end()
    if in_tpl:
        raise LexError("unterminated template expression")
    return i


def _check_brackets(toks):
    closer = {")": "(", "]": "[", "}": "{"}
    stack = []
    for kind, val, pos in toks:
        if kind != "p":
            continue
        if val in ("(", "[", "{"):
            stack.append((val, pos))
        elif val in closer:
            if not stack or stack[-1][0] != closer[val]:
                raise LexError("unbalanced %s at offset %d" % (val, pos))
            stack.pop()
    if stack:
        raise LexError("unclosed %s at offset %d" % stack[-1])


def lex_js(src):
    """The test's own lexer (C-DASH-44). Tokens are (kind, value, offset) with kind id, num, str,
    tpl, p or re. Comments drop out. Text it cannot lex or bracket raises LexError."""
    toks = []
    _lex_run(src, 0, toks, False)
    _check_brackets(toks)
    return toks


DENY_44 = [
    "fetch", "XMLHttpRequest", "WebSocket", "EventSource", "sendBeacon", "importScripts",
    "Worker", "SharedWorker", "serviceWorker", "RTCPeerConnection", "WebTransport", "Image",
    "Audio", "FontFace", "import", "sessionStorage", "indexedDB", "caches", "cookie", "location",
    "referrer", "history", "navigator", "opener", "postMessage", "BroadcastChannel", "eval",
    "Function", "Reflect", "innerHTML", "outerHTML", "insertAdjacentHTML",
    "createContextualFragment", "DOMParser", "write", "writeln", "setAttributeNS",
    # names that write markup or attributes another way
    "setHTMLUnsafe", "parseHTMLUnsafe", "setHTML", "execCommand", "createAttribute",
    "createAttributeNS", "setAttributeNode", "setAttributeNodeNS", "createElementNS",
    "attributes", "getAttributeNode", "getAttributeNodeNS", "removeAttributeNode",
    "XSLTProcessor", "parseHTML",
    # names that reach a denied name or a property setter without writing it
    "constructor", "getOwnPropertyDescriptor", "getOwnPropertyDescriptors", "__lookupGetter__",
    "__lookupSetter__", "__defineGetter__", "__defineSetter__",
    # names that build a hidden string
    "fromCharCode", "fromCodePoint", "atob", "unescape", "decodeURI", "decodeURIComponent",
    # names that open, send or navigate
    "open", "submit", "requestSubmit", "assign", "navigation", "fetchLater", "WebSocketStream",
    "webkitRTCPeerConnection", "PaymentRequest", "PresentationRequest", "Notification",
    "addModule", "clientInformation",
    # names that write style, where url() and @import load
    "cssText", "setProperty", "insertRule", "styleSheets", "adoptedStyleSheets", "CSSStyleSheet",
    "attributeStyleMap", "styleMap", "animate", "KeyframeEffect",
]
LOAD_ATTRS = {"src", "srcset", "srcdoc", "href", "xlink:href", "action", "formaction", "ping",
              "poster", "background", "attributionsrc", "type", "style"}
LOAD_PROPS = {"src", "srcset", "srcdoc", "href", "action", "formaction", "formAction", "ping",
              "poster", "background", "attributionSrc", "type", "style"}
LOAD_NAMES = LOAD_ATTRS | {p.lower() for p in LOAD_PROPS}
GLOBAL_NAMES = {"window", "globalThis", "self", "document", "top", "parent", "frames", "this",
                "defaultView", "ownerDocument"}
ATTR_METHODS = ("setAttribute", "removeAttribute", "toggleAttribute")
PLAIN_ELEMENTS = {"span", "div", "p", "table", "thead", "tbody", "tfoot", "tr", "th", "td",
                  "caption", "strong", "em", "b", "i", "small", "code", "ul", "ol", "li", "br"}
ASSIGN_OPS = {"=", "+=", "-=", "*=", "/=", "%=", "**=", "<<=", ">>=", ">>>=", "&=", "|=", "^=",
              "&&=", "||=", "??="}
FRAME_TAGS = {"iframe", "frame", "object", "embed", "portal", "fencedframe", "applet"}
STORAGE_METHODS = {"getItem", "setItem", "removeItem"}
RAW_44 = {"script", "style", "xmp", "iframe", "noembed", "noframes", "textarea", "title",
          "noscript", "plaintext"}
BANNED_TAGS_44 = {"noscript", "plaintext", "xmp", "noembed", "noframes", "form"}
URL_NOISE = str.maketrans("", "", "\t\n\r")
# names rule (b) denies in code but not inside a string: the spec's chip reasons hold the word open
# ("open findings <n>", "proof has open findings"), and a string alone reaches no member
STRING_OK_44 = {"open"}


def word_in(name, text):
    return re.search(r"(?<![A-Za-z0-9_$])" + re.escape(name) + r"(?![A-Za-z0-9_$])",
                     text) is not None


def _line(src, pos):
    return src.count("\n", 0, max(pos, 0)) + 1


def _match_map(toks):
    """Each bracket's index mapped to the index of its partner (lex_js checked the balance)."""
    match = {}
    stack = []
    for idx, (kind, val, _) in enumerate(toks):
        if kind == "p" and val in ("(", "[", "{"):
            stack.append(idx)
        elif kind == "p" and val in (")", "]", "}"):
            o = stack.pop()
            match[o] = idx
            match[idx] = o
    return match


def try_blocks(toks):
    """(index of the try keyword, index of its opening brace, index of its closing brace) for each
    try statement: the braces that directly follow the keyword, never a catch or finally block."""
    match = _match_map(toks)
    out = []
    for idx, (kind, val, _) in enumerate(toks):
        if kind == "id" and val == "try" and not _member_name(toks, idx) \
                and idx + 1 < len(toks) and toks[idx + 1][:2] == ("p", "{"):
            out.append((idx, idx + 1, match[idx + 1]))
    return out


def _holds_throw(toks, lo, hi):
    return any(toks[x][:2] == ("id", "throw") and not _member_name(toks, x)
               for x in range(lo, hi))


def _catch_swallows(toks, match, close):
    """Whether the try block that ends at index close has a catch that keeps what the block throws:
    `catch (name)` or `catch` with no binding, and neither the catch block nor a finally block
    holds a throw."""
    n = len(toks)
    k = close + 1
    if k >= n or toks[k][:2] != ("id", "catch"):
        return False
    k += 1
    if k < n and toks[k][:2] == ("p", "("):
        if not (k + 2 < n and toks[k + 1][0] == "id" and toks[k + 1][1] not in JS_KEYWORDS
                and toks[k + 2][:2] == ("p", ")")):
            return False
        k += 3
    if k >= n or toks[k][:2] != ("p", "{") or _holds_throw(toks, k, match[k]):
        return False
    end = match[k]
    if end + 1 < n and toks[end + 1][:2] == ("id", "finally"):
        f_open = end + 2
        if f_open >= n or toks[f_open][:2] != ("p", "{") or _holds_throw(toks, f_open,
                                                                         match[f_open]):
            return False
    return True


def _runs_in_place(toks, match, k):
    """Whether the bracket at index k, which encloses a storage call inside a try block, runs what
    it holds at once, inside the try (a block, an object, a call or an array), rather than later
    (the body of a method or getter, a default parameter)."""
    val = toks[k][1]
    if val == "[":
        return True
    if val == "(":
        after = toks[match[k] + 1][:2] if match[k] + 1 < len(toks) else (None, None)
        if after == ("p", "=>"):
            return False
        if after == ("p", "{"):
            return _is_control_head(toks, k, CONTROL_HEADS)
        return True
    if k == 0:
        return True
    pk, pv, _ = toks[k - 1]
    if pk == "p" and pv == ")":
        return _is_control_head(toks, match[k - 1], CONTROL_HEADS)
    if pk == "id":
        if _member_name(toks, k - 1):
            return False
        return pv in ("else", "try", "do", "finally", "catch") or pv in REGEX_KEYWORDS
    if pk == "p":
        return pv not in ("]", "=>", "#")
    return pk == "tpl"


def _guarded(toks, match, idx, tries):
    """Rule (a): some try block holds token idx, its catch keeps what it throws, no function,
    class or arrow starts between the try and the token, and every bracket around the token
    inside the block runs in place."""
    for _, a, b in tries:
        if not a < idx < b:
            continue
        if any(t[:2] in (("id", "function"), ("id", "class"), ("p", "=>"))
               for t in toks[a + 1:idx]):
            continue
        if not _catch_swallows(toks, match, b):
            continue
        if all(_runs_in_place(toks, match, k) for k in range(a + 1, idx)
               if toks[k][0] == "p" and toks[k][1] in ("(", "[", "{") and match[k] > idx):
            return True
    return False


def _member_base(toks, idx):
    """Whether the "[" at index idx reads a member of the value before it (not an array)."""
    if idx == 0:
        return False
    kind, val, _ = toks[idx - 1]
    if kind in ("num", "str", "tpl", "re"):
        return True
    if kind == "p":
        return val in (")", "]", "}", "++", "--", "?.")
    if _member_name(toks, idx - 1):
        return True
    if val == "of":
        return not (idx >= 2 and (toks[idx - 2][0] == "id"
                                  or toks[idx - 2][:2] in (("p", "]"), ("p", "}"))))
    return val not in NON_MEMBER_KEYWORDS


def _function_in_place(toks, match, k):
    """Whether the argument that starts at token k is a function written in place."""
    n = len(toks)
    if k < n and toks[k][:2] == ("id", "async"):
        k += 1
    if k >= n:
        return False
    kind, val, _ = toks[k]
    if (kind, val) == ("id", "function"):
        return True
    if kind == "id" and k + 1 < n and toks[k + 1][:2] == ("p", "=>"):
        return True
    return (kind, val) == ("p", "(") and match[k] + 1 < n \
        and toks[match[k] + 1][:2] == ("p", "=>")


def _pattern_target(toks, match, idx, end):
    """Whether the computed member from "[" at idx to "]" at end may be written other than by an
    assignment operator right after its "]": inside a bracket whose closing bracket an assignment
    operator follows (`[a[k]] = v`, `({ x: a[k] } = v)`, `(a[k]) = v`), or before the `in` or
    `of` of a `for` head (`for (a[k] of v)`). A default value or a key inside such a pattern fails
    too: the rule fails closed rather than tell a target from a value read."""
    n = len(toks)
    for o in range(idx - 1, -1, -1):
        if toks[o][0] != "p" or toks[o][1] not in ("(", "[", "{") or match[o] < end:
            continue
        c = match[o]
        if c + 1 < n and toks[c + 1][0] == "p" and toks[c + 1][1] in ASSIGN_OPS:
            return True
        if toks[o][1] == "(" and _is_control_head(toks, o, ("for",)):
            depth = 0
            for x in range(o + 1, c):
                kind, val, _ = toks[x]
                if kind == "p" and val in ("(", "[", "{"):
                    depth += 1
                elif kind == "p" and val in (")", "]", "}"):
                    depth -= 1
                elif depth == 0 and (kind, val) == ("p", ";"):
                    break
                elif depth == 0 and kind == "id" and val in ("in", "of") \
                        and not _member_name(toks, x):
                    if x > end:
                        return True
                    break
    return False


def script_faults(src, f, label="script"):
    """Rules (a) to (e) on one script text. Returns (storage names in code, try statements)."""
    try:
        toks = lex_js(src)
    except LexError as err:
        f.add("lex", "%s: %s" % (label, err))
        return 0, 0
    def at(idx, k):
        return toks[idx + k][:2] if 0 <= idx + k < len(toks) else (None, None)

    match = _match_map(toks)
    tries = try_blocks(toks)
    occurrences = 0
    for idx, (kind, val, pos) in enumerate(toks):
        where = "%s line %d" % (label, _line(src, pos))
        if kind == "id" and val == "localStorage":
            occurrences += 1
            if not _guarded(toks, match, idx, tries):
                f.add("ls", "%s: localStorage outside the block of every try whose catch keeps "
                      "what it throws (or in a catch or finally block, or behind a function, "
                      "method, getter or default parameter)" % where)
            elif not (at(idx, 1) == ("p", ".") and at(idx, 2)[0] == "id"
                      and at(idx, 2)[1] in STORAGE_METHODS and at(idx, 3) == ("p", "(")):
                f.add("ls", "%s: localStorage not followed by .getItem(, .setItem( or "
                      ".removeItem(" % where)
        if kind in ("str", "tpl") and word_in("localStorage", val):
            f.add("ls", "%s: the name localStorage inside a string" % where)
        if kind == "id" and val in DENY_44:
            f.add("deny", "%s: the name %s" % (where, val))
        if kind == "id" and val == "with" and not _member_name(toks, idx):
            f.add("deny", "%s: a with statement" % where)
        if kind in ("str", "tpl"):
            for name in DENY_44:
                if name not in STRING_OK_44 and word_in(name, val):
                    f.add("deny", "%s: the name %s inside a string" % (where, name))
        if kind == "id" and val in ATTR_METHODS:
            first, after = at(idx, 2), at(idx, 3)
            if at(idx, 1) != ("p", "("):
                f.add("attr", "%s: %s not called in place" % (where, val))
            elif first[0] != "str" or after not in (("p", ","), ("p", ")")):
                f.add("attr", "%s: %s without a string literal as its first argument"
                      % (where, val))
            elif first[1].lower() in LOAD_NAMES or first[1].lower().startswith("on"):
                f.add("attr", "%s: %s of %r" % (where, val, first[1]))
        if kind == "id" and val == "createElement":
            arg = at(idx, 2)
            if not (at(idx, 1) == ("p", "(") and arg[0] == "str" and at(idx, 3) == ("p", ")")
                    and arg[1].lower() in PLAIN_ELEMENTS):
                f.add("attr", "%s: createElement of something other than one plain element "
                      "named by a string literal" % where)
        if kind == "p" and val in (".", "?.") and at(idx, 1)[0] == "id" \
                and at(idx, 1)[1] in LOAD_PROPS:
            f.add("attr", "%s: the property %s reached with a dot" % (where, at(idx, 1)[1]))
        if kind in ("id", "str") and val.lower() in LOAD_NAMES and at(idx, 1) == ("p", ":") \
                and at(idx, -1) in (("p", "{"), ("p", ",")) and not _member_name(toks, idx):
            f.add("attr", "%s: the object key %s" % (where, val))
        if kind == "p" and val == "[" and _member_base(toks, idx):
            base = idx - 2 if at(idx, -1) == ("p", "?.") else idx - 1
            if base >= 0 and toks[base][0] == "id" and (
                    toks[base][1] in GLOBAL_NAMES
                    or (toks[base][1] == "view" and _member_name(toks, base))):
                f.add("index", "%s: a computed member of %s" % (where, toks[base][1]))
            end = match[idx]
            if any(t[0] in ("str", "tpl", "re") for t in toks[idx + 1:end]):
                f.add("index", "%s: a computed member whose key holds a string" % where)
            nxt = at(end, 1)
            if nxt[0] == "p" and nxt[1] in ASSIGN_OPS:
                f.add("index", "%s: a write to a computed member" % where)
            elif _pattern_target(toks, match, idx, end):
                f.add("index", "%s: a computed member written through a pattern, parentheses "
                      "or a for head" % where)
            if nxt == ("p", "(") or nxt[0] == "tpl" or (nxt == ("p", "?.")
                                                        and at(end, 2) == ("p", "(")):
                f.add("index", "%s: a call of a computed member" % where)
        if kind == "id" and val in ("setTimeout", "setInterval") and not (
                at(idx, 1) == ("p", "(") and _function_in_place(toks, match, idx + 2)):
            f.add("timer", "%s: %s without a function written in place as its first argument"
                  % (where, val))
    return occurrences, len(tries)


class PageScan44(PageScan):
    """PageScan plus what C-DASH-44 needs where Python's parser and a browser part ways: marked
    sections, self-closing raw text tags, and raw text elements inside svg or math."""

    def __init__(self):
        super().__init__()
        self.decls = []
        self.raw = []
        self._raw = None

    def unknown_decl(self, data):
        self.decls.append(data)

    def _open(self, tag, attrs, closed):
        foreign = "svg" in self.stack or "math" in self.stack
        super()._open(tag, attrs, closed)
        if tag in RAW_44:
            rec = {"tag": tag, "foreign": foreign, "closed": closed, "text": []}
            self.raw.append(rec)
            self._raw = None if closed else rec

    def handle_endtag(self, tag):
        if self._raw is not None and tag == self._raw["tag"]:
            self._raw = None
        super().handle_endtag(tag)

    def handle_data(self, data):
        if self._raw is not None:
            self._raw["text"].append(data)
        super().handle_data(data)


def scan_page44(b):
    sc = PageScan44()
    sc.feed(b.decode("utf-8"))
    sc.close()
    for s in sc.scripts + sc.styles:
        s["text"] = "".join(s["text"])
    return sc


def markup_faults_44(sc, f):
    for s in sc.scripts:
        t = script_type(s)
        if not (t is None or t in CLASSIC_TYPES or t == "application/json"):
            f.add("markup", "a script of type %r (not one the page script or the data uses)" % t)
        for name in ("src", "href", "xlink:href"):
            if attr_of(s, name) is not None:
                f.add("markup", "a script with a %s attribute" % name)
        if "<!--" in s["text"]:
            f.add("markup", "a script whose text holds <!--, where a browser and the test's "
                  "parser may end it at different places")
    for d in sc.decls:
        f.add("markup", "a marked section <![%s" % d[:20])
    for r in sc.raw:
        if r["closed"]:
            f.add("markup", "a self-closing <%s/>, which a browser opens" % r["tag"])
        text = "".join(r["text"])
        if r["foreign"] and (r["tag"] == "script" or "<" in text
                             or (r["tag"] == "style" and "&" in text)):
            f.add("markup", "a %s inside svg or math, where a browser reads markup or character "
                  "references the test's parser reads as text" % r["tag"])
    for rec in sc.tags:
        if rec["tag"] in FRAME_TAGS or rec["tag"] in BANNED_TAGS_44:
            f.add("markup", "a %s element" % rec["tag"])
        for name, value in rec["attrs"]:
            if name == "srcdoc":
                f.add("markup", "an element with srcdoc")
            if name.startswith("on"):
                f.add("markup", "an element with the event attribute %s" % name)
            if "javascript:" in value.translate(URL_NOISE).lower():
                f.add("markup", "a javascript: value in %s" % name)


def verdict_44(page):
    """C-DASH-44 on page bytes: the markup, then rules (a) to (e) on every page script."""
    f = Faults()
    try:
        page.decode("utf-8")
    except UnicodeDecodeError:
        f.add("utf8", "the page does not decode as strict UTF-8")
        return f
    sc = scan_page44(page)
    markup_faults_44(sc, f)
    scripts = page_scripts(sc)
    occ = tries = 0
    for k, s in enumerate(scripts):
        o, t = script_faults(s["text"], f, "page script %d" % k)
        occ += o
        tries += t
    if occ < 1 or tries < 1:
        f.add("floor", "the page script holds %d localStorage name(s) in code and %d try "
              "statement(s); it needs at least one of each" % (occ, tries))
    return f


def script_only(src):
    """Faults of one script text with no floor: for the lexer and rule controls."""
    f = Faults()
    script_faults(src, f)
    return f


def first_page_script(page):
    """(page text, text of the first page script, its tokens), or a failed test."""
    text = page.decode("utf-8")
    scripts = page_scripts(scan_page(page))
    need(scripts, "the page holds no page script to seed")
    src = scripts[0]["text"]
    try:
        toks = lex_js(src)
    except LexError as err:
        pytest.fail("the page script does not lex: %s" % err, pytrace=False)
    need(text.count(src) == 1, "the page script text does not occur exactly once in the page")
    return text, src, toks


def inject_before_first_try(page, snippet):
    """The page with a statement placed ahead of the first try statement of its page script."""
    text, src, toks = first_page_script(page)
    tries = try_blocks(toks)
    need(tries, "the page script holds no try statement to place a seeded fault before")
    new_src = src[:toks[tries[0][0]][2]] + snippet + src[toks[tries[0][0]][2]:]
    return text.replace(src, new_src, 1).encode("utf-8")


def move_first_storage_call_out(page):
    """The page with the page script's first storage call written ahead of the try statement that
    held it, and `null` left at its old spot (B_o, C-DASH-44 case a)."""
    text, src, toks = first_page_script(page)
    idx = next((i for i, t in enumerate(toks) if t[:2] == ("id", "localStorage")), None)
    need(idx is not None, "the page script holds no localStorage name to move")
    need(toks[idx + 1][:2] == ("p", ".") and toks[idx + 2][0] == "id"
         and toks[idx + 3][:2] == ("p", "("),
         "the first localStorage in the page script is not a direct method call")
    depth = 0
    last = None
    for j in range(idx + 3, len(toks)):
        if toks[j][:2] == ("p", "("):
            depth += 1
        elif toks[j][:2] == ("p", ")"):
            depth -= 1
            if depth == 0:
                last = j
                break
    need(last is not None, "the first storage call has no closing parenthesis")
    start, end = toks[idx][2], toks[last][2] + 1
    holder = [t for t in try_blocks(toks) if t[1] < idx < t[2]]
    need(holder, "the first storage call does not sit in a try block, so nothing moves out")
    at = toks[holder[-1][0]][2]
    call = src[start:end]
    new_src = src[:start] + "null" + src[end:]
    new_src = new_src[:at] + "var moved = " + call + ";\n" + new_src[at:]
    return text.replace(src, new_src, 1).encode("utf-8")


TOGGLE_RE = re.compile(rb"""(<[A-Za-z][^<>]*?\bid=(?:"view-toggle"|'view-toggle'|view-toggle)"""
                       rb"""(?=[\s/>])[^<>]*?)(/?>)""")


def add_toggle_handler(page):
    """The page with an onclick attribute on the element that has id view-toggle."""
    found = TOGGLE_RE.findall(page)
    need(len(found) == 1, "expected one start tag with id view-toggle, found %d" % len(found))
    return TOGGLE_RE.sub(lambda m: m.group(1) + b' onclick="flip()"' + m.group(2), page, count=1)


# ---------------- C-DASH-44: the page script touches storage only inside try ----------------

def expect_only(f, tag, what):
    """The verdict function must FAIL the page with exactly this one tag. A known-bad case fails
    through its one rule (cases e, f and k break it at two or three places), so a second tag
    would mean it fails for a reason it does not name."""
    need(f, "%s must FAIL (tag %s) but the verdict function passed it" % (what, tag))
    need(f.tags == [tag], "%s must fail with the one tag %s but the tags are %s (%s)"
         % (what, tag, f.tags, f.text()))


def bf_44(letter, tag):
    """One known-bad case of C-DASH-44: its edit of the skeleton must fail with its one tag."""
    case = fixture_case(44, letter)
    need(case.get("expect") == tag, "fixture case %s and its test disagree on the tag" % letter)
    page = apply_edits(skeleton(), case.get("edits", []))
    expect_only(verdict_44(page), tag, "case %s (%s)" % (letter, case["name"]))


CORPUS_NAMES = ["two_slugs", "test_shapes", "nasty", "decoy"]


def check_44_starter(starter, f):
    """The scan of the starter itself: each fault goes to f with a prefix that names the starter."""
    for tag, msg in verdict_44(starter).items:
        f.add(tag, "starter: " + msg)


def check_44_pages(pages, f):
    """The scan of each page of the corpus: each fault goes to f with a prefix that names its page."""
    need([n for n, _ in pages] == CORPUS_NAMES,
         "the corpus does not hold the four pages of C-DASH-45: %s" % [n for n, _ in pages])
    for name, page in pages:
        for tag, msg in verdict_44(page).items:
            f.add(tag, "%s page: %s" % (name, msg))


def check_44(T, S, starter):
    """C-DASH-44 on a starter and on every page of C-DASH-45's corpus rendered from it."""
    f = Faults()
    check_44_starter(starter, f)
    check_44_pages(corpus_pages(T, S, starter), f)
    return f


def test_c_dash_44_starter(tmp_path):
    """C-DASH-44: the starter runs only its inline page script, touches storage only inside the
    block of a try, names no network call or other data source, and its markup holds no loading
    or handler attribute, frame element or other script type."""
    expect_clean(verdict_44(starter_bytes()), "the starter")


def test_c_dash_44_corpus(tmp_path):
    """C-DASH-44: the starter and each of the four pages that the real dashboard.py renders from
    it for C-DASH-45's corpus pass the same scan."""
    T = make_T(tmp_path)
    S = build_S(T)
    expect_clean(check_44(T, S, starter_bytes()), "the starter and its corpus pages")


def test_c_dash_44_skeleton_is_clean(tmp_path):
    """C-DASH-44: the skeleton page that every known-bad case edits passes the verdict function,
    so a case fails for its one edit and for no other reason."""
    expect_clean(verdict_44(skeleton()), "the skeleton page")


def test_c_dash_44_empty_scan_fails(tmp_path):
    """C-DASH-44: a page with no script, a script with a try and no storage call, and a script
    with a storage call and no try must each fail on the floor, so an empty scan cannot pass
    rule (a) vacuously (T2)."""
    bare = b"<!doctype html>\n<title>acme</title>\n<p>acme</p>\n"
    expect_only(verdict_44(bare), "floor", "a page with no script")
    no_store = bare + b"<script>try { go(); } catch (e) {}</script>\n"
    expect_only(verdict_44(no_store), "floor", "a script with a try and no storage call")
    no_try = bare + b'<script>localStorage.getItem("k");</script>\n'
    expect_fault(verdict_44(no_try), "floor", "a script with a storage call and no try")


LEX_GOOD = [
    ("storage_in_try", 'try { localStorage.getItem("k"); } catch (e) {}'),
    ("storage_in_nested_block", 'try { if (a) { localStorage.setItem("k", "v"); } } catch (e) {}'),
    ("storage_with_spaces", 'try { localStorage . removeItem ( "k" ); } catch (e) {}'),
    ("try_inside_function", 'function f() { try { localStorage.removeItem("k"); } catch (e) {} }'),
    ("comments_naming_everything",
     '// fetch(localStorage) eval location\n/* innerHTML cookie try { */\nvar a = 1;'),
    ("regex_literal_with_quotes", 'var r = /["\']fetch|location/g; var s = "x";'),
    ("division_is_not_a_regex", 'var a = 6, b = 3, c = a / b / 2; var s = "x";'),
    ("regex_after_keyword", 'function f(a) { return /x\\/y/.test(a); }'),
    ("template_with_code", 'var t = `a ${ ({ x: 1 }).x } b ${ "c" } d`;'),
    ("longer_names", 'var fetchAll = 1, my_fetch = 2, writer = 3, Imagery = 4, $fetch = 5, '
                     'relocation = 6, evaluate = 7;'),
    ("safe_set_attribute", 'el.setAttribute("data-status", v); el.setAttribute("class", "chip");'),
    ("timer_with_function", 'setTimeout(function () { go(); }, 10); '
                            'setInterval(() => go(), 5); setTimeout(async function () {}, 1);'),
    ("other_names_before_bracket", 'var a = windows[0], b = docs[k], c = other.window;'),
    ("slashes_in_strings", 'var u = "a//b", v = \'/* not a comment */\';'),
    ("dotted_other_properties", 'a.hrefs = 1; b.source = 2; c.actions = 3; d.formActions = 4;'),
    ("private_name_then_division", 'class P { #x = 1; m() { return this.#x / 2; } }'),
    ("keyword_after_dot_then_division", 'var b = a.return / 2, c = a.of / 2, d = a[0] / 2;'),
    ("regex_after_if_head", 'if (x) /re/.test(s); while (y) /a/g.exec(t);'),
    ("storage_in_object_in_try", 'try { var o = { v: localStorage.getItem("k") }; } catch (e) {}'),
    ("storage_in_if_head_in_try",
     'try { if (localStorage.getItem("k")) { go(); } } catch (e) {}'),
    ("catch_with_no_binding", 'try { localStorage.getItem("k"); } catch { go(); }'),
    ("safe_attribute_calls", 'el.removeAttribute("data-status"); el.toggleAttribute("hidden");'),
    ("plain_elements",
     'var s = document.createElement("span"), r = document.createElement("TR");'),
    ("for_of_array_literal", 'for (var x of ["a", "b"]) { use(x); }'),
    ("own_property_check", 'Object.prototype.hasOwnProperty.call(o, "k");'),
    ("names_with_other_letters", 'var caf\u00e9 = 1, \u00e9t\u00e9 = caf\u00e9 / 2;'),
    ("open_inside_a_string", 'var s = "open findings 1", t = `proof has open findings`;'),
    ("pattern_declaration", 'const [a, b] = [1, 2]; const { c } = { c: 3 };'),
    ("member_read_in_array", 'var rows = [[1]], i = 0; var copy = [rows[i]];'),
    ("for_of_over_member", 'var rows = [[1]], i = 0; for (const x of rows[i]) { use(x); }'),
    ("member_read_in_parens", 'var rows = [1], i = 0; if ((rows[i]) == 1) { use(i); }'),
]

LEX_BAD = [
    ("unterminated_string", 'var s = "abc;', "lex"),
    ("unterminated_comment", 'var a = 1; /* oops', "lex"),
    ("unclosed_brace", 'try { var a = 1;', "lex"),
    ("extra_closing_brace", 'var a = 1; }', "lex"),
    ("mixed_brackets", 'var a = (1; }', "lex"),
    ("unterminated_template", 'var t = `abc ${ 1 ;', "lex"),
    ("unterminated_regex", 'var r = /abc', "lex"),
    ("storage_in_catch", 'try { go(); } catch (e) { localStorage.getItem("k"); }', "ls"),
    ("storage_in_finally", 'try { go(); } finally { localStorage.getItem("k"); }', "ls"),
    ("storage_behind_function",
     'try { var g = function () { return localStorage.getItem("k"); }; } catch (e) {}', "ls"),
    ("storage_behind_arrow", 'try { var g = () => localStorage.getItem("k"); } catch (e) {}', "ls"),
    ("storage_taken_whole", 'try { var s = localStorage; } catch (e) {}', "ls"),
    ("storage_computed", 'try { localStorage[k]; } catch (e) {}', "ls"),
    ("storage_other_method", 'try { localStorage.clear(); } catch (e) {}', "ls"),
    ("storage_named_in_string", 'try { var s = "localStorage"; } catch (e) {}', "ls"),
    ("storage_named_in_template", 'try { var s = `use localStorage here`; } catch (e) {}', "ls"),
    ("storage_after_try_block", 'try { go(); } catch (e) {} localStorage.getItem("k");', "ls"),
    ("storage_before_try_block", 'localStorage.getItem("k"); try { go(); } catch (e) {}', "ls"),
    ("storage_in_template_expression_outside",
     'var t = `${localStorage.getItem("k")}`;', "ls"),
    ("denied_name_in_code", 'x.fetch(1);', "deny"),
    ("denied_name_in_string", 'var s = "call fetch now";', "deny"),
    ("denied_name_in_template", 'var s = `call ${ 1 } eval now`;', "deny"),
    ("denied_name_written_with_escape", 'var \\u0066etch = 1;', "deny"),
    ("set_attribute_name_computed", 'el.setAttribute(name, v);', "attr"),
    ("set_attribute_name_joined", 'el.setAttribute("sr" + "c", v);', "attr"),
    ("set_attribute_src", 'el.setAttribute("src", v);', "attr"),
    ("set_attribute_href_upper", 'el.setAttribute("HREF", v);', "attr"),
    ("set_attribute_xlink_href", 'el.setAttribute("xlink:href", v);', "attr"),
    ("set_attribute_handler", 'el.setAttribute("onclick", v);', "attr"),
    ("set_attribute_poster", 'el.setAttribute("poster", v);', "attr"),
    ("property_src", 'img.src = v;', "attr"),
    ("property_href_optional", 'a?.href;', "attr"),
    ("property_srcdoc", 'f.srcdoc = v;', "attr"),
    ("property_formaction", 'b.formaction = v;', "attr"),
    ("computed_window", 'window[k];', "index"),
    ("computed_global_this", 'globalThis [ k ];', "index"),
    ("computed_self", 'self[0];', "index"),
    ("computed_document", 'document[k];', "index"),
    ("computed_top", 'top[0];', "index"),
    ("computed_parent", 'parent[0];', "index"),
    ("computed_frames", 'frames[0];', "index"),
    ("timer_string", 'setTimeout("go()", 0);', "timer"),
    ("interval_string", "setInterval('go()', 5);", "timer"),
    ("timer_template", "setTimeout(`go()`, 0);", "timer"),
    ("unknown_character", 'var a = 1 \u00a7 2;', "lex"),
    ("bad_regex_flag", 'var r = /x/z;', "lex"),
    ("escaped_keyword", 'var a = \\u0069f;', "lex"),
    ("html_open_comment", 'var a = 1; <!-- x', "lex"),
    ("html_close_comment", 'var a = 1;\n--> x', "lex"),
    ("hashbang", '#! x\nvar a = 1;', "lex"),
    # each slash row lexes clean both as a division and as a regular expression (a second slash
    # closes the regex reading), so only the rule that fails the ambiguous slash can fail it
    ("slash_after_brace", 'var o = {} / 2 / 1;', "lex"),
    ("slash_after_increment", 'x++ / 2 / 1;', "lex"),
    ("slash_after_decrement", 'x-- / 2 / 1;', "lex"),
    ("slash_after_of", 'var of = 1, y = of / 2 / 1;', "lex"),
    ("slash_after_yield", 'var yield = 1, y = yield / 2 / 1;', "lex"),
    ("slash_after_await", 'var await = 1, y = await / 2 / 1;', "lex"),
    ("slash_after_break_label", 'a: for (;;) { break a\n/x/; }', "lex"),
    ("slash_after_continue_label", 'a: for (;;) { continue a\n/x/; }', "lex"),
    ("regex_after_if_hides_call", 'if (1) /[/*]/; fetch("x"); // */ ]', "deny"),
    ("space_after_name", 'fetch\u00a0("x");', "deny"),
    ("line_separator_ends_comment", '// a\u2028fetch("x");', "deny"),
    ("open_in_code", 'open("x");', "deny"),
    ("with_statement", 'with (o) { x(); }', "deny"),
    ("own_property_descriptor", 'Object.getOwnPropertyDescriptor(p, "x");', "deny"),
    ("constructor_name", 'var F = x.constructor;', "deny"),
    ("storage_try_without_catch", 'try { localStorage.getItem("k"); } finally {}', "ls"),
    ("storage_catch_rethrows", 'try { localStorage.getItem("k"); } catch (e) { throw e; }', "ls"),
    ("storage_finally_throws",
     'try { localStorage.getItem("k"); } catch (e) {} finally { throw 1; }', "ls"),
    ("storage_catch_destructures",
     'try { localStorage.getItem("k"); } catch ({ message }) {}', "ls"),
    ("storage_in_getter",
     'try { var o = { get v() { return localStorage.getItem("k"); } }; } catch (e) {}', "ls"),
    ("storage_in_method",
     'try { var o = { m() { return localStorage.getItem("k"); } }; } catch (e) {}', "ls"),
    ("storage_in_default_parameter",
     'try { var g = (a = localStorage.getItem("k")) => a; } catch (e) {}', "ls"),
    ("storage_in_class_field",
     'try { var C = class { f = localStorage.getItem("k"); }; } catch (e) {}', "ls"),
    ("set_attribute_not_called", 'var f = el.setAttribute;', "attr"),
    ("set_attribute_type", 'el.setAttribute("type", "module");', "attr"),
    ("remove_attribute_type", 'el.removeAttribute("type");', "attr"),
    ("toggle_attribute_handler", 'el.toggleAttribute("onclick");', "attr"),
    ("property_type", 'el.type = "module";', "attr"),
    ("property_style", 'el.style.color = "red";', "attr"),
    ("object_key_type", 'var o = { type: "module" };', "attr"),
    ("create_element_script", 'document.createElement("script");', "attr"),
    ("create_element_computed", 'document.createElement(t);', "attr"),
    ("computed_view", 'ev.view[k];', "index"),
    ("computed_this", 'this[k];', "index"),
    ("computed_window_optional", 'window?.[k];', "index"),
    ("computed_key_joined", 'el["ty" + "pe"];', "index"),
    ("computed_write", 'o[k] = v;', "index"),
    ("computed_call", 'd[k](1);', "index"),
    ("timer_variable", 'setTimeout(s, 0);', "timer"),
    ("computed_write_in_array_pattern", 'var el = {}, k = "sty" + "le"; [el[k]] = ["x"];', "index"),
    ("computed_write_in_parens", 'var el = {}, k = "k"; (el[k]) = 1;', "index"),
    ("computed_write_in_object_pattern", 'var el = {}, k = "k"; ({ a: el[k] } = { a: 1 });',
     "index"),
    ("computed_write_in_for_of", 'var el = {}, k = "k"; for (el[k] of [1]) {}', "index"),
    ("computed_write_in_for_in", 'var el = {}, k = "k"; for (el[k] in { a: 1 }) {}', "index"),
]


def test_c_dash_44_lexer_passes_look_alikes(tmp_path):
    """C-DASH-44: the test's own lexer and rules pass scripts that only look like faults: comments
    that name the banned words, regular expressions (after an if head too), divisions (after a
    private name, a keyword read as a member, or a bracket), template expressions, longer names
    and names with other letters, safe attribute calls, plain elements, timers that take a
    function written in place, storage inside an object literal or an if head in the try, a catch
    with no binding, the word open inside a string, declarations that destructure, and a computed
    member read inside an array, parentheses or after the of of a for head."""
    bad = []
    for name, src in LEX_GOOD:
        f = script_only(src)
        if f:
            bad.append("%s: %s" % (name, f.text()))
    need(not bad, "scripts that hold no fault must pass but the verdict function found: "
         + " | ".join(bad))


def test_c_dash_44_lexer_fails_each_rule(tmp_path):
    """C-DASH-44: the test's own lexer and rules fail each way a script can break rules (a) to (e)
    with exactly one fault, of that rule's tag, so no row passes through another rule than the
    one it names (T3); text a browser could read another way (an unknown character, a bad regex
    flag, an escaped keyword, an HTML comment, a hashbang, a slash whose meaning hangs on the
    parse) fails as lex, never as a pass; a computed member written through an array or object
    pattern, parentheses or a for head fails as index, like one an assignment operator follows."""
    bad = []
    for name, src, tag in LEX_BAD:
        f = script_only(src)
        if len(f.items) != 1 or f.tags != [tag]:
            bad.append("%s: expected one fault of tag %s, got %s" % (name, tag, f.text() or "none"))
    need(not bad, "faulty scripts must fail with exactly one fault of their tag: " + " | ".join(bad))


def test_c_dash_44_every_denied_name_fails(tmp_path):
    """C-DASH-44: each of the 88 names of rule (b) fails as a whole word in code, and inside a
    string too except open (a chip reason holds that word), and passes as a part of a longer
    name."""
    need(len(DENY_44) == 88 and len(set(DENY_44)) == 88,
         "the deny list of the test must hold the 88 distinct names of rule (b)")
    miss = []
    for name in DENY_44:
        if "deny" not in script_only("x.%s(1);" % name).tags:
            miss.append("%s in code passed" % name)
        in_string = script_only('var s = "a %s b";' % name)
        if name == "open" and in_string:
            miss.append("open inside a string failed: %s" % in_string.text())
        if name != "open" and "deny" not in in_string.tags:
            miss.append("%s in a string passed" % name)
        for src in ("var %sx = 1;" % name, "var x_%s = 1;" % name, 'var s = "a%sb";' % name):
            if script_only(src):
                miss.append("%s inside a longer name failed: %s" % (name, src))
    need(not miss, "rule (b) misreads these: " + " | ".join(miss))


PAGE_HEAD = b"<!doctype html>\n<title>acme</title>\n"
PAGE_SCRIPT = b'<script>try { localStorage.getItem("k"); } catch (e) {}</script>\n'

MARKUP_BAD = [
    ("script_src", '<script src="app.js"></script>', "a script with a src attribute"),
    ("srcdoc_on_div", '<div srcdoc="x"></div>', "an element with srcdoc"),
    ("onclick", '<p onclick="go()">x</p>', "the event attribute onclick"),
    ("onload_on_svg", '<svg onload="go()"></svg>', "the event attribute onload"),
    ("on_upper_case", '<p ONCLICK="go()">x</p>', "the event attribute onclick"),
    ("iframe", "<iframe></iframe>", "a iframe element"),
    ("frame", "<frame>", "a frame element"),
    ("object", "<object></object>", "a object element"),
    ("embed", "<embed>", "a embed element"),
    ("portal", "<portal></portal>", "a portal element"),
    ("fencedframe", "<fencedframe></fencedframe>", "a fencedframe element"),
    ("form", "<form></form>", "a form element"),
    ("noscript", "<noscript><p>x</p></noscript>", "a noscript element"),
    ("plaintext", "<plaintext>x", "a plaintext element"),
    ("xmp", "<xmp>x</xmp>", "a xmp element"),
    ("javascript_href", '<a href="javascript:go()">x</a>', "a javascript: value in href"),
    ("javascript_href_upper_and_spaced", '<a href="  JavaScript:go()">x</a>',
     "a javascript: value in href"),
    ("javascript_href_after_control", '<a href="\x01\t javascript:go()">x</a>',
     "a javascript: value in href"),
    ("javascript_after_tab", '<a href="java\tscript:go()">x</a>', "a javascript: value in href"),
    ("javascript_after_char_ref", '<a href="java&#10;script:go()">x</a>',
     "a javascript: value in href"),
    ("javascript_xlink_href", '<svg><use xlink:href="javascript:go()"></use></svg>',
     "a javascript: value in xlink:href"),
    ("javascript_action", '<div action="javascript:go()">x</div>', "a javascript: value in action"),
    ("javascript_formaction", '<button formaction="javascript:go()">x</button>',
     "a javascript: value in formaction"),
    ("javascript_in_svg_animation", '<svg><set attributeName="href" to="javascript:go()"/></svg>',
     "a javascript: value in to"),
    ("script_type_javascript", '<script type="application/javascript">var a = 1;</script>',
     "a script of type"),
    ("script_type_importmap", '<script type="importmap">{}</script>', "a script of type"),
    ("script_type_plain", '<script type="text/plain">x</script>', "a script of type"),
    ("script_type_babel", '<script type="text/babel">x</script>', "a script of type"),
    ("script_href", '<svg><script href="a.js"></script></svg>', "a script with a href attribute"),
    ("script_with_html_comment", '<script>var a = "<!--";</script>', "holds <!--"),
    ("marked_section", "<p><![CDATA[ x ]]></p>", "a marked section"),
    ("svg_script", "<svg><script>var a = 1;</script></svg>", "a script inside svg or math"),
    ("math_style_with_markup", "<math><style><img src=x></style></math>",
     "a style inside svg or math"),
    ("svg_title_with_markup", "<svg><title><img src=x></title></svg>",
     "a title inside svg or math"),
    ("self_closing_script", "<script/>var a = 1;</script>", "a self-closing <script/>"),
    ("self_closing_title", "<title/>x", "a self-closing <title/>"),
    ("svg_style_with_char_ref", '<svg><style>&#64;import "x.css";</style></svg>',
     "a style inside svg or math"),
    ("math_style_with_char_ref", '<math><style>p{background:&#117;rl(x.png)}</style></math>',
     "a style inside svg or math"),
]
MARKUP_GOOD = [
    ('<script type="text/javascript">var a = 1;</script>'),
    ('<script type=" Text/JavaScript ">var a = 1;</script>'),
    ('<script type="module">var a = 1;</script>'),
    ('<script type="">var a = 1;</script>'),
    ('<script type="application/json" id="d">{"a":1}</script>'),
    ('<a href="#flow">x</a>'),
    ('<a href="javascript.html">x</a>'),
    ('<p class="on" data-on="1" title="onclick">x</p>'),
    ('<svg viewBox="0 0 1 1"><use href="#flow"></use></svg>'),
    ('<svg viewBox="0 0 1 1"><title>flow</title><rect x="0" y="0" width="1" height="1"/></svg>'),
    ('<svg><title>a &amp; b</title></svg>'),
    ('<button type="button">x</button>'),
    ('<p title="script">javascript is text here</p>'),
    ('<svg><style>.a { fill: red; }</style></svg>'),
]


def test_c_dash_44_markup_fails_each_rule(tmp_path):
    """C-DASH-44: the markup rules fail a script with src or href, srcdoc, an on attribute in any
    case, each frame element and each banned element, a javascript: value in any attribute (after
    spaces, control characters, a tab or a character reference), each script type outside 0.13's
    list, a script holding <!--, a marked section, a self-closing raw text tag, and inside svg or
    math a script, a raw text element holding <, or a style holding a character reference (a
    browser decodes it there, so `&#64;import` loads). Each row must fail through its own rule:
    the fault text it names, not only the shared tag (T3)."""
    bad = []
    for name, piece, says in MARKUP_BAD:
        f = verdict_44(PAGE_HEAD + piece.encode("utf-8") + b"\n" + PAGE_SCRIPT)
        if not any(t == "markup" and says in m for t, m in f.items):
            bad.append("%s: expected a markup fault saying %r, got %s" % (name, says, f.text()))
    need(not bad, "markup faults must fail with tag markup for their own rule: " + " | ".join(bad))


def test_c_dash_44_markup_passes_look_alikes(tmp_path):
    """C-DASH-44: the markup rules pass each script type 0.13 names, a data script, in-page links,
    attributes that only look like handlers or scripts, a button type, an svg title holding text
    and a character reference, and an svg style with no character reference."""
    bad = []
    for piece in MARKUP_GOOD:
        f = verdict_44(PAGE_HEAD + piece.encode("utf-8") + b"\n" + PAGE_SCRIPT)
        if f:
            bad.append("%s: %s" % (piece[:50], f.text()))
    need(not bad, "markup that holds no fault must pass: " + " | ".join(bad))


def bo_44(tmp_path, mutate, tag, what):
    """A seeded variant of the starter must turn the same check red with the tag of its rule."""
    st = starter_bytes()
    expect_clean(verdict_44(st), "the starter before the seeded change")
    mutated = mutate(st)
    need(mutated != st, "the seeded change did not alter the starter")
    T = make_T(tmp_path)
    S = build_S(T)
    expect_fault(check_44(T, S, mutated), tag, "the starter with " + what)


def test_c_dash_44_bo_storage_call_out_of_try(tmp_path):
    """C-DASH-44 B_o (case a): the page script's first storage call moved out of its try block
    must turn the check red through rule (a)."""
    bo_44(tmp_path, move_first_storage_call_out, "ls",
          "its first storage call moved out of its try block")


def test_c_dash_44_bo_fetch_in_dead_branch(tmp_path):
    """C-DASH-44 B_o (case e): a fetch call added inside a branch that never runs must turn the
    check red through rule (b)."""
    bo_44(tmp_path, lambda st: inject_before_first_try(st, 'if (false) { fetch("data.json"); }\n'),
          "deny", "a fetch call in a branch that never runs")


def test_c_dash_44_bo_chip_text_through_inner_html(tmp_path):
    """C-DASH-44 B_o (case g): text written into the table through innerHTML must turn the check
    red through rule (b)."""
    bo_44(tmp_path, lambda st: inject_before_first_try(
        st, 'document.getElementById("slug-rows").innerHTML = "<tr><td>x</td></tr>";\n'),
        "deny", "text written through innerHTML")


def test_c_dash_44_bo_onclick_on_toggle(tmp_path):
    """C-DASH-44 B_o (case i): an onclick attribute added to the toggle must turn the check red
    through the markup rules."""
    bo_44(tmp_path, add_toggle_handler, "markup", "an onclick attribute on the toggle")


def test_c_dash_44_a_top_level_storage_read():
    """C-DASH-44 B_f a: a top-level storage read that no try encloses. The verdict function must FAIL it with tag ls."""
    bf_44("a", "ls")


def test_c_dash_44_b_storage_in_finally():
    """C-DASH-44 B_f b: a storage write in a finally block (a try block, but not the braces after try). The verdict function must FAIL it with tag ls."""
    bf_44("b", "ls")


def test_c_dash_44_c_storage_in_arrow_in_try():
    """C-DASH-44 B_f c: a storage read in an arrow function written inside a try block, called after it. The verdict function must FAIL it with tag ls."""
    bf_44("c", "ls")


def test_c_dash_44_d_storage_object_taken_whole():
    """C-DASH-44 B_f d: localStorage taken whole inside a try, with no method call after it. The verdict function must FAIL it with tag ls."""
    bf_44("d", "ls")


def test_c_dash_44_e_fetch_in_dead_branch():
    """C-DASH-44 B_f e: a fetch call in a branch that never runs, behind a typeof test. The verdict function must FAIL it with tag deny."""
    bf_44("e", "deny")


def test_c_dash_44_f_computed_window_member():
    """C-DASH-44 B_f f: a network call named through a computed member of window. The verdict function must FAIL it with tag index."""
    bf_44("f", "index")


def test_c_dash_44_g_chip_text_through_inner_html():
    """C-DASH-44 B_f g: chip text written through innerHTML. The verdict function must FAIL it with tag deny."""
    bf_44("g", "deny")


def test_c_dash_44_h_set_attribute_src():
    """C-DASH-44 B_f h: a setAttribute call with src as its first argument. The verdict function must FAIL it with tag attr."""
    bf_44("h", "attr")


def test_c_dash_44_i_onclick_on_toggle():
    """C-DASH-44 B_f i: an onclick attribute on the toggle button. The verdict function must FAIL it with tag markup."""
    bf_44("i", "markup")


def test_c_dash_44_j_comments_hide_the_call():
    """C-DASH-44 B_f j: a storage write outside every try, with comments that name localStorage and try. The verdict function must FAIL it with tag ls."""
    bf_44("j", "ls")


def test_c_dash_44_k_iframe_with_srcdoc():
    """C-DASH-44 B_f k: an iframe element with a srcdoc attribute. The verdict function must FAIL it with tag markup."""
    bf_44("k", "markup")


def test_c_dash_44_l_timer_with_a_string():
    """C-DASH-44 B_f l: setTimeout called with a string as its first argument. The verdict function must FAIL it with tag timer."""
    bf_44("l", "timer")


def test_c_dash_44_m_storage_in_template_expression():
    """C-DASH-44 B_f m: a storage read written inside a template literal expression, outside every try. The verdict function must FAIL it with tag ls."""
    bf_44("m", "ls")


def test_c_dash_44_n_script_of_another_type():
    """C-DASH-44 B_f n: a script of type application/javascript around a fetch call. The verdict function must FAIL it with tag markup."""
    bf_44("n", "markup")


def test_c_dash_44_o_storage_in_a_method_shorthand():
    """C-DASH-44 B_f o: a storage read in a method written in shorthand inside a try, called after the try ends (no function keyword and no arrow). The verdict function must FAIL it with tag ls."""
    bf_44("o", "ls")


def test_c_dash_44_p_storage_in_a_default_parameter():
    """C-DASH-44 B_f p: a storage read in the default value of an arrow function's parameter, inside a try; the default runs when the function is called after the try. The verdict function must FAIL it with tag ls."""
    bf_44("p", "ls")


def test_c_dash_44_q_try_with_no_catch():
    """C-DASH-44 B_f q: a storage read in a try that has a finally and no catch, so a throw escapes. The verdict function must FAIL it with tag ls."""
    bf_44("q", "ls")


def test_c_dash_44_r_division_after_a_brace():
    """C-DASH-44 B_f r: a second page script where a slash follows an object literal; a browser divides and calls fetch, while a lexer that guesses a regex sees no call. The verdict function must FAIL it with tag lex."""
    bf_44("r", "lex")


def test_c_dash_44_s_division_after_a_keyword_member():
    """C-DASH-44 B_f s: a slash after a keyword read as a member name (a.return) is a division, so the fetch between two slashes runs. The verdict function must FAIL it with tag deny."""
    bf_44("s", "deny")


def test_c_dash_44_t_html_close_comment():
    """C-DASH-44 B_f t: a second page script where --> at the start of a line opens a line comment in a browser, so the /* after it never opens and the fetch on the next line runs. The verdict function must FAIL it with tag lex."""
    bf_44("t", "lex")


def test_c_dash_44_u_noscript_hides_an_element():
    """C-DASH-44 B_f u: a noscript element: a browser with scripts on ends it at the first </noscript>, so the img with onerror inside a title value becomes a real element. The verdict function must FAIL it with tag markup."""
    bf_44("u", "markup")


def test_c_dash_44_v_marked_section_hides_an_element():
    """C-DASH-44 B_f v: a CDATA marked section in HTML: a browser ends it at the first >, so the img with onerror after it becomes a real element. The verdict function must FAIL it with tag markup."""
    bf_44("v", "markup")


def test_c_dash_44_w_script_inside_svg():
    """C-DASH-44 B_f w: a script inside svg, whose text a browser reads with character references decoded, so f&#101;tch inside a string becomes a fetch call outside it. The verdict function must FAIL it with tag markup."""
    bf_44("w", "markup")


def test_c_dash_44_x_no_break_space_after_the_name():
    """C-DASH-44 B_f x: a fetch call with a no-break space between the name and the parenthesis; JavaScript reads the space as white space. The verdict function must FAIL it with tag deny."""
    bf_44("x", "deny")


def test_c_dash_44_y_catch_rethrows():
    """C-DASH-44 B_f y: the skeleton's storage read keeps its try, but its catch throws the error again, so a blocked store still stops the page. The verdict function must FAIL it with tag ls."""
    bf_44("y", "ls")


def test_c_dash_44_z_self_closing_script():
    """C-DASH-44 B_f z: a self-closing script tag: a browser ignores the slash and runs the text up to </script>, where a parser that closes the tag reads a p element and comments. The verdict function must FAIL it with tag markup."""
    bf_44("z", "markup")


# --------------------------------------------------------------------------------------
# the node host of the DOM double (claims section 0.13), embedded so the file stands alone
# --------------------------------------------------------------------------------------

SHIM_JS = r'''"use strict";
// Node host of the DOM double of claims section 0.13. It reads one JSON job on stdin and writes
// one JSON result on stdout. The double itself (makeDouble) runs inside a fresh vm context for
// every load, so the page script and the double share one realm and no outer object leaks in.
const vm = require("vm");
const fs = require("fs");

function makeDouble(mode, storeJson) {
  "use strict";
  var G = globalThis;
  var errors = [];
  var missing = [];
  var calls = [];
  var readyState = "loading";
  var wrap = new WeakMap();
  var root = { k: "root", kids: [], parent: null };
  var docLs = [];
  var winLs = [];
  var stack = [root];
  var modules = [];
  var store = new Map();
  var notoggle = false;
  var nextFid = 0;
  var INDEX = /^(0|[1-9][0-9]*)$/;

  function err(name, message) {
    var e = new Error(message);
    e.name = name;
    return e;
  }

  function lack(what) {
    if (missing.indexOf(what) < 0) { missing.push(what); }
    throw err("DoubleError", "double: no member " + what);
  }

  function need(args, n, what) {
    if (args.length < n) { throw err("TypeError", what + ": " + n + " argument(s) required"); }
  }

  function table(o) { return Object.assign(Object.create(null), o); }
  function prop(get, set) { return { get: get, set: set }; }
  function method(fn) { return { get: function () { return fn; } }; }

  // an object that offers exactly its listed members; any other member throws and is noted
  function strict(label, mem, opt) {
    opt = opt || {};
    return new Proxy({}, {
      get: function (t, name) {
        if (typeof name === "symbol") { return opt.sym ? opt.sym(name) : undefined; }
        if (opt.index && INDEX.test(name)) { return opt.index(Number(name)); }
        var d = mem[name];
        if (d === undefined) { lack(label + "." + name); }
        return d.get();
      },
      set: function (t, name, v) {
        if (typeof name === "symbol") { return true; }
        var d = mem[name];
        if (d === undefined || !d.set) { lack(label + "." + name + " (write)"); }
        d.set(v);
        return true;
      },
      has: function (t, name) {
        if (typeof name === "symbol") { return false; }
        if (opt.index && INDEX.test(name)) { return opt.has(Number(name)); }
        return mem[name] !== undefined;
      }
    });
  }

  function describe(e, where) {
    var name = "thrown";
    var message = "";
    try {
      if (typeof e === "object" && e !== null) {
        name = String(e.name);
        message = String(e.message);
      } else {
        message = String(e);
      }
    } catch (x) {
      name = "thrown";
      message = "unreadable error";
    }
    return { where: where, name: name, message: message };
  }

  // ---- nodes
  function newEl(tag, attrs, fid) {
    return { k: "el", tag: tag, attrs: attrs, kids: [], parent: null, fid: fid, ls: [], proxy: null, ds: null, cl: null };
  }

  function newText(text) {
    return { k: "tx", text: text, parent: null, proxy: null };
  }

  function textOf(r) {
    if (r.k === "tx") { return r.text; }
    var s = "";
    for (var i = 0; i < r.kids.length; i++) { s += textOf(r.kids[i]); }
    return s;
  }

  function setText(r, v) {
    var s = v === null || v === undefined ? "" : String(v);
    r.kids.forEach(function (c) { c.parent = null; });
    r.kids = [];
    if (s !== "") {
      var t = newText(s);
      t.parent = r;
      r.kids.push(t);
    }
  }

  function appendTo(parent, childProxy) {
    var c = wrap.get(childProxy);
    if (c === undefined) { throw err("TypeError", "appendChild: the argument is not a node"); }
    for (var p = parent; p; p = p.parent) {
      if (p === c) { throw err("HierarchyRequestError", "appendChild: a node cannot hold itself"); }
    }
    if (c.parent) {
      var i = c.parent.kids.indexOf(c);
      if (i >= 0) { c.parent.kids.splice(i, 1); }
    }
    c.parent = parent;
    parent.kids.push(c);
    return childProxy;
  }

  function tokensOf(r) {
    var s = r.attrs.get("class");
    var out = [];
    if (s === undefined) { return out; }
    s.split(/[ \t\n\f\r]+/).forEach(function (t) {
      if (t !== "" && out.indexOf(t) < 0) { out.push(t); }
    });
    return out;
  }

  function checkToken(t) {
    t = String(t);
    if (t === "") { throw err("SyntaxError", "classList: the token is empty"); }
    if (/[ \t\n\f\r]/.test(t)) { throw err("InvalidCharacterError", "classList: the token holds a space"); }
    return t;
  }

  function writeTokens(r, list) {
    if (!r.attrs.has("class") && list.length === 0) { return; }
    r.attrs.set("class", list.join(" "));
  }

  function kebab(n) {
    return "data-" + n.replace(/[A-Z]/g, function (c) { return "-" + c.toLowerCase(); });
  }

  function camel(a) {
    return a.slice(5).replace(/-([a-z])/g, function (m, c) { return c.toUpperCase(); });
  }

  function datasetOf(r) {
    return new Proxy({}, {
      get: function (t, n) {
        if (typeof n === "symbol") { return undefined; }
        return r.attrs.get(kebab(n));
      },
      set: function (t, n, v) {
        if (typeof n === "symbol") { return true; }
        r.attrs.set(kebab(n), String(v));
        return true;
      },
      has: function (t, n) { return typeof n === "string" && r.attrs.has(kebab(n)); },
      deleteProperty: function (t, n) {
        if (typeof n === "string") { r.attrs.delete(kebab(n)); }
        return true;
      },
      ownKeys: function () {
        var out = [];
        r.attrs.forEach(function (v, k) { if (k.indexOf("data-") === 0) { out.push(camel(k)); } });
        return out;
      },
      getOwnPropertyDescriptor: function (t, n) {
        if (typeof n !== "string" || !r.attrs.has(kebab(n))) { return undefined; }
        return { value: r.attrs.get(kebab(n)), writable: true, enumerable: true, configurable: true };
      }
    });
  }

  function addListener(list, fn) {
    if (fn === null || fn === undefined) { return; }
    if (typeof fn !== "function" && !(typeof fn === "object" && typeof fn.handleEvent === "function")) {
      throw err("TypeError", "addEventListener: the listener is not a function");
    }
    if (list.indexOf(fn) < 0) { list.push(fn); }
  }

  function textProxy(r) {
    if (!r.proxy) {
      r.proxy = strict("text", table({}));
      wrap.set(r.proxy, r);
    }
    return r.proxy;
  }

  function elementProxy(r) {
    if (r.proxy) { return r.proxy; }
    function ga(n) {
      need(arguments, 1, "getAttribute");
      var v = r.attrs.get(String(n).toLowerCase());
      return v === undefined ? null : v;
    }
    function sa(n, v) {
      need(arguments, 2, "setAttribute");
      n = String(n);
      if (!/^[^\s\u0000\/>=]+$/.test(n)) { throw err("InvalidCharacterError", "setAttribute: the name is not valid"); }
      r.attrs.set(n.toLowerCase(), String(v));
    }
    function ra(n) {
      need(arguments, 1, "removeAttribute");
      r.attrs.delete(String(n).toLowerCase());
    }
    function ha(n) {
      need(arguments, 1, "hasAttribute");
      return r.attrs.has(String(n).toLowerCase());
    }
    function ac(c) {
      need(arguments, 1, "appendChild");
      return appendTo(r, c);
    }
    function ael(type, fn) {
      need(arguments, 2, "addEventListener");
      if (String(type) !== "click") { lack("element.addEventListener(" + String(type) + ")"); }
      addListener(r.ls, fn);
    }
    var classList = {
      add: method(function () {
        var toks = Array.prototype.map.call(arguments, checkToken);
        var list = tokensOf(r);
        toks.forEach(function (t) { if (list.indexOf(t) < 0) { list.push(t); } });
        writeTokens(r, list);
      }),
      remove: method(function () {
        var toks = Array.prototype.map.call(arguments, checkToken);
        writeTokens(r, tokensOf(r).filter(function (t) { return toks.indexOf(t) < 0; }));
      }),
      contains: method(function (t) {
        need(arguments, 1, "classList.contains");
        return tokensOf(r).indexOf(String(t)) >= 0;
      })
    };
    r.proxy = strict("element", table({
      getAttribute: method(ga),
      setAttribute: method(sa),
      removeAttribute: method(ra),
      hasAttribute: method(ha),
      appendChild: method(ac),
      addEventListener: method(ael),
      dataset: { get: function () { return r.ds || (r.ds = datasetOf(r)); } },
      classList: { get: function () { return r.cl || (r.cl = strict("classList", table(classList))); } },
      textContent: prop(function () { return textOf(r); }, function (v) { setText(r, v); }),
      className: prop(function () {
        var c = r.attrs.get("class");
        return c === undefined ? "" : c;
      }, function (v) { r.attrs.set("class", String(v)); })
    }));
    wrap.set(r.proxy, r);
    return r.proxy;
  }

  // ---- selectors: #id  .class  tag  [attr]  [attr="v"]  and comma lists
  function splitTop(text) {
    var parts = [];
    var cur = "";
    var quote = "";
    var depth = 0;
    for (var i = 0; i < text.length; i++) {
      var ch = text.charAt(i);
      if (quote) {
        if (ch === quote) { quote = ""; }
        cur += ch;
      } else if (ch === '"' || ch === "'") {
        quote = ch;
        cur += ch;
      } else if (ch === "[") {
        depth += 1;
        cur += ch;
      } else if (ch === "]") {
        depth -= 1;
        cur += ch;
      } else if (ch === "," && depth === 0) {
        parts.push(cur);
        cur = "";
      } else {
        cur += ch;
      }
    }
    parts.push(cur);
    return parts;
  }

  var NAME = "[^\\s.#\\[\\],>+~:*\"'()=]+";
  var RE_ID = new RegExp("^#(" + NAME + ")$");
  var RE_CLS = new RegExp("^\\.(" + NAME + ")$");
  var RE_TAG = /^([A-Za-z][A-Za-z0-9-]*)$/;
  var RE_HAS = new RegExp("^\\[\\s*(" + NAME + ")\\s*\\]$");
  var RE_EQ = new RegExp("^\\[\\s*(" + NAME + ")\\s*=\\s*(?:\"([^\"]*)\"|'([^']*)'|([^\\s\\]\"']+))\\s*\\]$");

  function parseSel(text) {
    return splitTop(String(text)).map(function (p) {
      p = p.trim();
      var m;
      if ((m = RE_ID.exec(p))) { return { t: "id", v: m[1] }; }
      if ((m = RE_CLS.exec(p))) { return { t: "cls", v: m[1] }; }
      if ((m = RE_TAG.exec(p))) { return { t: "tag", v: m[1].toLowerCase() }; }
      if ((m = RE_HAS.exec(p))) { return { t: "has", n: m[1].toLowerCase() }; }
      if ((m = RE_EQ.exec(p))) {
        return { t: "eq", n: m[1].toLowerCase(), v: m[2] !== undefined ? m[2] : (m[3] !== undefined ? m[3] : m[4]) };
      }
      return lack("selector " + p);
    });
  }

  function matches(n, sel) {
    if (sel.t === "id") { return n.attrs.get("id") === sel.v; }
    if (sel.t === "cls") { return tokensOf(n).indexOf(sel.v) >= 0; }
    if (sel.t === "tag") { return n.tag === sel.v; }
    if (sel.t === "has") { return n.attrs.has(sel.n); }
    return n.attrs.get(sel.n) === sel.v;
  }

  function walk(visit) {
    var st = [];
    var i;
    for (i = root.kids.length - 1; i >= 0; i--) { st.push(root.kids[i]); }
    while (st.length) {
      var n = st.pop();
      if (n.k !== "el") { continue; }
      if (visit(n) === true) { return; }
      for (i = n.kids.length - 1; i >= 0; i--) { st.push(n.kids[i]); }
    }
  }

  function byId(id) {
    var found = null;
    walk(function (n) {
      if (n.attrs.get("id") === id) { found = n; return true; }
      return false;
    });
    return found;
  }

  function nodeList(items) {
    var list = strict("nodelist", table({
      length: { get: function () { return items.length; } },
      item: method(function (i) {
        var x = items[Number(i)];
        return x === undefined ? null : x;
      }),
      forEach: method(function (cb, thisArg) {
        items.forEach(function (x, i) { cb.call(thisArg, x, i, list); });
      }),
      entries: method(function () { return items.entries(); }),
      keys: method(function () { return items.keys(); }),
      values: method(function () { return items.values(); })
    }), {
      index: function (i) { return items[i]; },
      has: function (i) { return i < items.length; },
      sym: function (s) {
        return s === Symbol.iterator ? function () { return items.values(); } : undefined;
      }
    });
    return list;
  }

  function query(sel, all) {
    var parts = parseSel(sel);
    var out = [];
    walk(function (n) {
      for (var i = 0; i < parts.length; i++) {
        if (matches(n, parts[i])) {
          out.push(elementProxy(n));
          return !all;
        }
      }
      return false;
    });
    if (all) { return nodeList(out); }
    return out.length ? out[0] : null;
  }

  // ---- the document and the window
  var doc = strict("document", table({
    getElementById: method(function (id) {
      need(arguments, 1, "getElementById");
      var n = byId(String(id));
      return n ? elementProxy(n) : null;
    }),
    querySelector: method(function (s) {
      need(arguments, 1, "querySelector");
      return query(s, false);
    }),
    querySelectorAll: method(function (s) {
      need(arguments, 1, "querySelectorAll");
      return query(s, true);
    }),
    createElement: method(function (tag) {
      need(arguments, 1, "createElement");
      tag = String(tag);
      if (!/^[A-Za-z][^\s\u0000\/>]*$/.test(tag)) { throw err("InvalidCharacterError", "createElement: the name is not valid"); }
      return elementProxy(newEl(tag.toLowerCase(), new Map(), null));
    }),
    createTextNode: method(function (s) {
      need(arguments, 1, "createTextNode");
      return textProxy(newText(String(s)));
    }),
    readyState: { get: function () { return readyState; } },
    addEventListener: method(function (type, fn) {
      need(arguments, 2, "addEventListener");
      if (String(type) !== "DOMContentLoaded") { lack("document.addEventListener(" + String(type) + ")"); }
      addListener(docLs, fn);
    })
  }));

  function define(name, value) {
    Object.defineProperty(G, name, { value: value, writable: true, configurable: true, enumerable: false });
  }
  define("document", doc);
  define("window", G);
  define("self", G);
  define("addEventListener", function (type, fn) {
    need(arguments, 2, "addEventListener");
    if (String(type) !== "load") { lack("window.addEventListener(" + String(type) + ")"); }
    addListener(winLs, fn);
  });

  // ---- storage: (w) working, (b) blocked, (m) failing
  function note(name, args) {
    calls.push([name].concat(Array.prototype.map.call(args, String)));
  }

  function quota() { return err("QuotaExceededError", "the storage quota is exceeded"); }

  if (mode === "b") {
    Object.defineProperty(G, "localStorage", {
      get: function () { throw err("SecurityError", "the storage is blocked in this context"); },
      configurable: true,
      enumerable: false
    });
  } else {
    var seed = JSON.parse(storeJson);
    Object.keys(seed).forEach(function (k) { store.set(k, seed[k]); });
    var failing = mode === "m";
    var ls = strict("localStorage", table({
      getItem: method(function (k) {
        note("getItem", arguments);
        need(arguments, 1, "getItem");
        if (failing) { throw quota(); }
        var v = store.get(String(k));
        return v === undefined ? null : v;
      }),
      setItem: method(function (k, v) {
        note("setItem", arguments);
        need(arguments, 2, "setItem");
        if (failing) { throw quota(); }
        store.set(String(k), String(v));
      }),
      removeItem: method(function (k) {
        note("removeItem", arguments);
        need(arguments, 1, "removeItem");
        if (failing) { throw quota(); }
        store.delete(String(k));
      }),
      clear: method(function () {
        note("clear", arguments);
        if (failing) { throw quota(); }
        store.clear();
      }),
      key: method(function (i) {
        note("key", arguments);
        need(arguments, 1, "key");
        if (failing) { throw quota(); }
        var ks = Array.from(store.keys());
        var x = ks[Number(i)];
        return x === undefined ? null : x;
      }),
      length: { get: function () { return failing ? 0 : store.size; } }
    }));
    Object.defineProperty(G, "localStorage", {
      get: function () { return ls; },
      configurable: true,
      enumerable: false
    });
  }

  // ---- the host: build the tree, fire events, take a snapshot
  function runListener(fn, thisArg, where) {
    try {
      var ev = strict("event", table({}));
      if (typeof fn === "function") { fn.call(thisArg, ev); } else { fn.handleEvent(ev); }
    } catch (e) {
      errors.push(describe(e, where));
    }
  }

  function feed(text) {
    var ev = JSON.parse(text);
    var top = stack[stack.length - 1];
    if (ev[0] === "s") {
      var attrs = new Map();
      ev[2].forEach(function (kv) { if (!attrs.has(kv[0])) { attrs.set(kv[0], kv[1]); } });
      var r = newEl(ev[1], attrs, nextFid);
      nextFid += 1;
      r.parent = top;
      top.kids.push(r);
      stack.push(r);
      return undefined;
    }
    if (ev[0] === "t") {
      var t = newText(ev[1]);
      t.parent = top;
      top.kids.push(t);
      return undefined;
    }
    var el = stack.pop();
    if (el === root || el.tag !== ev[1]) { throw err("Error", "the event list does not nest at " + ev[1]); }
    if (el.tag === "script" && !ev[2] && !el.attrs.has("src")) {
      var type = el.attrs.get("type");
      var kind = type === undefined ? "" : type.trim().toLowerCase();
      if (kind === "" || kind === "text/javascript") { return textOf(el); }
      if (kind === "module") { modules.push(textOf(el)); }
    }
    return undefined;
  }

  function snap(r) {
    var kids = [];
    var drop = r.tag === "script" || r.tag === "style";
    r.kids.forEach(function (c) {
      if (c.k === "tx") {
        if (!drop) { kids.push(c.text); }
      } else {
        kids.push(snap(c));
      }
    });
    var attrs = [];
    r.attrs.forEach(function (v, k) { attrs.push([k, v]); });
    return [r.fid, r.tag, attrs, kids];
  }

  function snapRoot() {
    var out = [];
    root.kids.forEach(function (c) {
      if (c.k === "tx") { out.push(c.text); } else { out.push(snap(c)); }
    });
    return out;
  }

  function dispatchClick() {
    var t = byId("view-toggle");
    if (!t) { notoggle = true; return; }
    var chain = [];
    for (var n = t; n && n.k === "el"; n = n.parent) { chain.push(n); }
    chain.forEach(function (n) {
      n.ls.slice().forEach(function (fn) { runListener(fn, elementProxy(n), "click listener"); });
    });
  }

  function finish() {
    var out = JSON.stringify({
      tree: snapRoot(),
      store: mode === "w" ? Object.fromEntries(store) : null,
      log: calls,
      errors: errors,
      missing: missing,
      notoggle: notoggle
    });
    calls = [];
    errors = [];
    missing = [];
    notoggle = false;
    return out;
  }

  var host = {
    feed: feed,
    interactive: function () { readyState = "interactive"; },
    modules: function () { return JSON.stringify(modules); },
    dcl: function () {
      docLs.slice().forEach(function (fn) { runListener(fn, doc, "DOMContentLoaded listener"); });
    },
    complete: function () { readyState = "complete"; },
    load: function () {
      winLs.slice().forEach(function (fn) { runListener(fn, G, "load listener"); });
    },
    click: dispatchClick,
    finish: finish
  };
  Object.defineProperty(G, Symbol.for("dbl"), { value: host, enumerable: false });
}

// ---- the outer program: one fresh context per load, every call of page code timed
const job = JSON.parse(fs.readFileSync(0, "utf8"));
const LIMIT = job.timeout || 5000;
const SYM = 'globalThis[Symbol.for("dbl")]';
const steps = [];
const late = [];
let ctx = null;
let store = JSON.stringify(job.seed || {});
let outer = [];
let stop = false;
let fatal = null;

process.on("unhandledRejection", function (reason) {
  let name = "thrown";
  let message = "";
  try {
    if (typeof reason === "object" && reason !== null) {
      name = String(reason.name);
      message = String(reason.message);
    } else {
      message = String(reason);
    }
  } catch (x) {
    message = "unreadable rejection";
  }
  late.push({ where: "promise", name: name, message: message });
});

function describeOuter(e, where) {
  let name = "thrown";
  let message = "";
  try {
    if (typeof e === "object" && e !== null) {
      name = String(e.name);
      message = String(e.message);
      if (e.code === "ERR_SCRIPT_EXECUTION_TIMEOUT") { name = "timeout"; }
    } else {
      message = String(e);
    }
  } catch (x) {
    message = "unreadable error";
  }
  return { where: where, name: name, message: message };
}

function run(code, where, file) {
  if (stop) { return undefined; }
  try {
    return vm.runInContext(code, ctx, { timeout: LIMIT, filename: file || where });
  } catch (e) {
    const d = describeOuter(e, where);
    outer.push(d);
    if (d.name === "timeout") { stop = true; }
    return undefined;
  }
}

function finishStep(op) {
  let rec = null;
  if (!stop) {
    try {
      rec = JSON.parse(vm.runInContext(SYM + ".finish()", ctx, { timeout: LIMIT, filename: "finish" }));
    } catch (e) {
      outer.push(describeOuter(e, "finish"));
      stop = true;
    }
  }
  if (rec === null) {
    rec = { tree: null, store: null, log: [], errors: [], missing: [], notoggle: false };
  }
  rec.op = op;
  rec.errors = rec.errors.concat(outer);
  outer = [];
  if (job.mode === "w" && rec.store) { store = JSON.stringify(rec.store); }
  steps.push(rec);
}

function doLoad(op) {
  ctx = vm.createContext({}, { microtaskMode: "afterEvaluate" });
  vm.runInContext("(" + makeDouble.toString() + ")(" + JSON.stringify(job.mode) + "," + JSON.stringify(store) + ")",
    ctx, { timeout: LIMIT, filename: "double" });
  const host = vm.runInContext(SYM, ctx);
  let n = 0;
  for (const ev of job.events) {
    let text;
    try {
      text = host.feed(JSON.stringify(ev));
    } catch (e) {
      fatal = "the event list does not build a tree: " + String(e && e.message);
      stop = true;
      break;
    }
    if (typeof text === "string") {
      n += 1;
      run(text, "script " + n, "page-script-" + n + ".js");
    }
    if (stop) { break; }
  }
  if (!stop) {
    run(SYM + ".interactive()", "lifecycle", "lifecycle");
    JSON.parse(host.modules()).forEach(function (m, i) {
      run('(function(){"use strict";\n' + m + "\n})()", "module " + (i + 1), "page-module-" + (i + 1) + ".js");
    });
    run(SYM + ".dcl()", "lifecycle", "lifecycle");
    run(SYM + ".complete()", "lifecycle", "lifecycle");
    run(SYM + ".load()", "lifecycle", "lifecycle");
  }
  finishStep(op);
}

function doClick() {
  run(SYM + ".click()", "click", "click");
  finishStep("click");
}

for (const op of job.plan) {
  if (stop) { break; }
  if (op === "load" || op === "reload") {
    doLoad(op);
  } else if (op === "click") {
    doClick();
  } else {
    fatal = "unknown step " + String(op);
    break;
  }
}

setImmediate(function () {
  if (late.length && steps.length) {
    steps[steps.length - 1].errors = steps[steps.length - 1].errors.concat(late);
  }
  process.stdout.write(JSON.stringify({ steps: steps, fatal: fatal }));
});
'''


# --------------------------------------------------------------------------------------
# C-DASH-45: the page script paints the data block, run in the DOM double of section 0.13
# --------------------------------------------------------------------------------------

DECOY_ID = "build-data-old"
SEED_45 = {"build-dashboard-view-old": "drawn", "acme": "drawn"}
PLAN_W = ["load", "click", "reload", "click", "reload", "click", "reload", "click", "reload"]
PLAN_BM = ["load", "click", "click", "click", "reload", "click"]
PLAN_45 = {"w": PLAN_W, "b": PLAN_BM, "m": PLAN_BM}
NODE_MS = 5000
SHAPE_SET = set(ATTRS)
FOREIGN_TAGS = ("svg", "math")
P_CLOSERS = {"address", "article", "aside", "blockquote", "details", "div", "dl", "fieldset",
             "figcaption", "figure", "footer", "form", "h1", "h2", "h3", "h4", "h5", "h6",
             "header", "hgroup", "hr", "main", "menu", "nav", "ol", "p", "pre", "section",
             "table", "ul"}
P_STOPS = {"button", "td", "th", "caption", "table", "object", "marquee", "html", "body"}
ROW_STOPS = {"table", "thead", "tbody", "tfoot"}
CLOSE_RULES = {
    "li": ({"li"}, {"ul", "ol", "menu"}),
    "dt": ({"dt", "dd"}, {"dl"}),
    "dd": ({"dt", "dd"}, {"dl"}),
    "td": ({"td", "th"}, {"tr", "table"}),
    "th": ({"td", "th"}, {"tr", "table"}),
    "tr": ({"tr", "td", "th"}, ROW_STOPS),
    "thead": ({"tr", "td", "th", "thead", "tbody", "tfoot"}, {"table"}),
    "tbody": ({"tr", "td", "th", "thead", "tbody", "tfoot"}, {"table"}),
    "tfoot": ({"tr", "td", "th", "thead", "tbody", "tfoot"}, {"table"}),
    "option": ({"option"}, {"select", "datalist"}),
    "optgroup": ({"option", "optgroup"}, {"select"}),
    "body": ({"head"}, set()),
}


class EventParser(html.parser.HTMLParser):
    """The page as tree events, the way a browser's parser would build it for the markup that a
    page like this holds: ["s", tag, [[name, value], ...]], ["e", tag] (a third item marks an
    element still open at the end of the file) and ["t", text]. A void element ends at once. A
    slash ends only a void element and an svg or math element; elsewhere a browser ignores it.
    Implied end tags follow the rules of CLOSE_RULES outside svg and math."""

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.events = []
        self.stack = []
        self.foreign = 0
        self.buf = []

    def flush(self):
        if self.buf:
            self.events.append(["t", "".join(self.buf)])
            self.buf = []

    def pop(self, eof=False):
        tag = self.stack.pop()
        if tag in FOREIGN_TAGS:
            self.foreign -= 1
        self.events.append(["e", tag, 1] if eof else ["e", tag])

    def imply(self, tag):
        rule = ({"p"}, P_STOPS) if tag in P_CLOSERS else CLOSE_RULES.get(tag)
        if rule is None:
            return
        closes, stops = rule
        hit = None
        for i in range(len(self.stack) - 1, -1, -1):
            if self.stack[i] in stops:
                break
            if self.stack[i] in closes:
                hit = i
        if hit is not None:
            while len(self.stack) > hit:
                self.pop()

    def open(self, tag, attrs, slash):
        self.flush()
        if not self.foreign:
            self.imply(tag)
        pairs = []
        seen = set()
        for k, v in attrs:
            if k not in seen:
                seen.add(k)
                pairs.append([k, "" if v is None else v])
        self.events.append(["s", tag, pairs])
        start_foreign = tag in FOREIGN_TAGS
        if tag in VOID and not self.foreign and not start_foreign:
            self.events.append(["e", tag])
        elif slash and (self.foreign or start_foreign):
            self.events.append(["e", tag])
        else:
            self.stack.append(tag)
            if start_foreign:
                self.foreign += 1

    def handle_starttag(self, tag, attrs):
        self.open(tag, attrs, False)

    def handle_startendtag(self, tag, attrs):
        self.open(tag, attrs, True)

    def handle_endtag(self, tag):
        self.flush()
        if tag in VOID or tag not in self.stack:
            return
        while True:
            top = self.stack[-1]
            self.pop()
            if top == tag:
                break

    def handle_data(self, data):
        self.buf.append(data)


def parse_events(page):
    try:
        text = page.decode("utf-8")
    except UnicodeDecodeError:
        need(False, "the page does not decode as UTF-8")
    p = EventParser()
    p.feed(text)
    p.close()
    p.flush()
    while p.stack:
        p.pop(True)
    return p.events


def file_elements(events):
    """The elements of the page file in start order, the order of the fid that the host gives."""
    return [{"tag": ev[1], "attrs": ev[2]} for ev in events if ev[0] == "s"]


def script_json_by_id(events, ident):
    """The parsed JSON text of the first script element with this id, or None when absent."""
    inside = False
    parts = []
    for ev in events:
        if not inside:
            inside = ev[0] == "s" and ev[1] == "script" and ["id", ident] in ev[2]
        elif ev[0] == "t":
            parts.append(ev[1])
        elif ev[0] == "e":
            try:
                return json.loads("".join(parts))
            except ValueError:
                need(False, "the script %s holds text that is not JSON" % ident)
    return None


# ---- the node host

def run_node(T, job):
    node = shutil.which("node")
    need(node is not None, "node is not on PATH, and the DOM double of section 0.13 runs in node")
    shim = os.path.join(T, "dom-double.js")
    if not os.path.exists(shim):
        write_bytes(shim, SHIM_JS.encode("utf-8"))
    cwd = fresh_cwd(T)
    env = {"PATH": os.environ.get("PATH", "")}
    try:
        p = subprocess.run([node, shim], cwd=cwd, env=env, input=json.dumps(job).encode("utf-8"),
                           stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=TIMEOUT)
    except subprocess.TimeoutExpired:
        pytest.fail("timeout: the DOM double did not end in %d s" % TIMEOUT, pytrace=False)
    need(p.returncode == 0 and not p.stderr,
         "the node host failed (exit %d): %r" % (p.returncode, p.stderr[:300]))
    try:
        return json.loads(p.stdout.decode("utf-8"))
    except ValueError:
        need(False, "the node host wrote output that is not JSON: %r" % p.stdout[:200])


def has_special(x):
    if isinstance(x, dict):
        return any(has_special(v) for v in x.values())
    if isinstance(x, list):
        return any(has_special(v) for v in x)
    return isinstance(x, str) and any(c in x for c in "<>&")


def x_block(x):
    """The block with <, > and & replaced by x in every string value (never in a key)."""
    if isinstance(x, dict):
        return {k: x_block(v) for k, v in x.items()}
    if isinstance(x, list):
        return [x_block(v) for v in x]
    if isinstance(x, str):
        return x.replace("<", "x").replace(">", "x").replace("&", "x")
    return x


# ---- the observed tree: nodes are [fid, tag, [[name, value], ...], kids]; kids hold strings

def walk_tree(kids):
    stack = [k for k in reversed(kids) if isinstance(k, list)]
    while stack:
        n = stack.pop()
        yield n
        stack.extend(k for k in reversed(n[3]) if isinstance(k, list))


def attrs_of(n):
    return {k: v for k, v in n[2]}


def text_of(n):
    return "".join(k if isinstance(k, str) else text_of(k) for k in n[3])


def find_id(tree, ident):
    for n in walk_tree(tree):
        if attrs_of(n).get("id") == ident:
            return n
    return None


def is_chip(n):
    return n[1] == "span" and attrs_of(n).get("class") == "chip"


def chips_in(n):
    return [m for m in walk_tree(n[3]) if is_chip(m)]


def table_elems(tree):
    tbl = find_id(tree, "slug-table")
    return 0 if tbl is None else sum(1 for _ in walk_tree(tbl[3]))


def observe(T, page, mode, plan, seed=None, x_cache=None, ms=None):
    """Run the page in the double: one fresh context per load, the clicks in between. Returns
    the record of the run; when the block holds <, > or &, also the table size of the same page
    with those characters replaced by x (a load only)."""
    block = read_block(page)
    ms = NODE_MS if ms is None else ms
    res = run_node(T, {"events": parse_events(page), "mode": mode, "plan": plan,
                       "seed": seed or {}, "timeout": ms})
    need(res.get("fatal") is None, "the double could not run the page: %s" % res.get("fatal"))
    rec = {"mode": mode, "plan": plan, "seed": seed or {}, "steps": res["steps"],
           "x_table_elems": None}
    if has_special(block):
        key = sha(page)
        if x_cache is not None and key in x_cache:
            rec["x_table_elems"] = x_cache[key]
        else:
            xp = page_with_block(page, x_block(block))
            xr = run_node(T, {"events": parse_events(xp), "mode": "w", "plan": ["load"],
                              "seed": {}, "timeout": ms})
            need(xr.get("fatal") is None and xr["steps"] and xr["steps"][0]["tree"] is not None,
                 "the double could not run the page with its characters replaced by x")
            rec["x_table_elems"] = table_elems(xr["steps"][0]["tree"])
            if x_cache is not None:
                x_cache[key] = rec["x_table_elems"]
    return rec


def expected_views(mode, plan):
    """The view each step must show: a click flips it; a load shows the last pick when the store
    works (mode w) and status otherwise."""
    out = []
    cur = "status"
    picked = None
    for op in plan:
        if op == "click":
            cur = "drawn" if cur == "status" else "status"
            picked = cur
        else:
            cur = (picked or "status") if mode == "w" else "status"
        out.append(cur)
    return out


def elem_info(n, fel):
    """What one observed element is: a chip, a shape (and what decides it), or neither."""
    fid = n[0]
    obs = attrs_of(n)
    if fid is None:
        file_attrs = None
    else:
        need(0 <= fid < len(fel) and fel[fid]["tag"] == n[1],
             "the observed tree does not match the page file at element %s" % fid)
        file_attrs = {k: v for k, v in fel[fid]["attrs"]}
    chip = is_chip(n)
    src = file_attrs if file_attrs is not None else obs
    deciding = next((a for a in ATTRS if a in src), None)
    return {"node": n, "obs": obs, "file": file_attrs, "chip": chip, "src": src,
            "deciding": deciding, "shape": deciding is not None and not chip}


def verdict_45(page, rec, f, where):
    """C-DASH-45 on one observed run of one page: every fault goes to f with a tag.

    The expected paint comes from the block of the page under test and the precedence of
    R-DASH-16, never from the double (T12)."""
    events = parse_events(page)
    fel = file_elements(events)
    block = read_block(page)
    decoy = script_json_by_id(events, DECOY_ID)
    for e in fel:
        names = {k for k, _ in e["attrs"]}
        need(not (names & SHAPE_SET and "data-status" in names),
             "the page file gives a shape data-status, so the corpus is not one the claim names")
    mode, plan, steps = rec["mode"], rec["plan"], rec["steps"]
    views = expected_views(mode, plan)
    need(len(steps) <= len(plan), "the record holds more steps than its plan")
    if len(steps) < len(plan):
        f.add("uncaught", "%s: the run ended after %d of %d steps" % (where, len(steps), len(plan)))
    picks = {"status": [], "drawn": []}
    for si, step in enumerate(steps):
        w = "%s, step %d (%s)" % (where, si + 1, step["op"])
        need(step["op"] == plan[si], "%s: the record does not follow its plan" % w)
        for e in step["errors"]:
            tag = "double" if e["name"] == "DoubleError" else "uncaught"
            f.add(tag, "%s: %s in %s: %s" % (w, e["name"], e["where"], e["message"]))
        for m in step["missing"]:
            f.add("double", "%s: the page used a member the double lacks: %s" % (w, m))
        if step.get("notoggle"):
            f.add("toggle", "%s: the page holds no element with id view-toggle" % w)
        if step["tree"] is None:
            f.add("uncaught", "%s: the double kept no tree" % w)
            continue
        info = [elem_info(n, fel) for n in walk_tree(step["tree"])]
        have = {i["node"][0] for i in info if i["node"][0] is not None}
        for k, e in enumerate(fel):
            names = {a for a, _ in e["attrs"]}
            authored_chip = e["tag"] == "span" and dict(e["attrs"]).get("class") == "chip"
            if (names & SHAPE_SET or "data-status" in names) and not authored_chip and k not in have:
                f.add("gone", "%s: the page file's <%s> with %s is missing from the observed tree"
                      % (w, e["tag"], sorted(names & (SHAPE_SET | {"data-status"}))))
        paint_faults(block, decoy, info, views[si], step["op"], w, f)
        for i in info:
            if not i["shape"] and not i["chip"]:
                ref = None if i["file"] is None else i["file"].get("data-status")
                if i["obs"].get("data-status") != ref:
                    f.add("nonshape", "%s: <%s> carries data-status %r where the page file has %r"
                          % (w, i["node"][1], i["obs"].get("data-status"), ref))
        table_faults(block, decoy, step["tree"], info, rec, w, f)
        for entry in step["log"]:
            ok = (entry[0] in ("getItem", "setItem", "removeItem") and len(entry) > 1
                  and entry[1] == STORE_KEY)
            if not ok:
                f.add("storagecall", "%s: the page called localStorage %s" % (w, entry))
        if mode == "w":
            for k, v in rec["seed"].items():
                if step["store"].get(k) != v:
                    f.add("storagecall", "%s: the stored entry %s changed from %r to %r"
                          % (w, k, v, step["store"].get(k)))
            if step["op"] == "click":
                picks[views[si]].append(json.dumps(step["store"].get(STORE_KEY)))
    if mode == "w":
        for view, vals in picks.items():
            if len(set(vals)) > 1:
                f.add("persist", "%s: the stored entry differs between picks of the %s view: %s"
                      % (where, view, sorted(set(vals))))
        if picks["status"] and picks["drawn"] and set(picks["status"]) == set(picks["drawn"]):
            f.add("persist", "%s: the stored entry is the same for the status and the drawn view"
                  % where)


def paint_faults(block, decoy, info, view, op, w, f):
    shapes = [i for i in info if i["shape"]]
    want = [color_for(block, i["deciding"], i["src"][i["deciding"]]) for i in shapes]
    got = [i["obs"].get("data-status") for i in shapes]
    status_ok = all(g == x for g, x in zip(got, want))
    drawn_ok = all(g is None for g in got)
    flip_tag = "toggle" if op == "click" else "persist"
    if view == "status":
        if status_ok:
            return
        if drawn_ok:
            f.add(flip_tag, "%s: the page shows the drawn view where the status view is due" % w)
            return
        for i, g, x in zip(shapes, got, want):
            if g == x:
                continue
            seen = None if decoy is None else color_for(decoy, i["deciding"],
                                                        i["src"][i["deciding"]])
            tag = "decoy" if (decoy is not None and g == seen) else "paint"
            f.add(tag, "%s: shape %s=%r shows data-status %r, the block says %r"
                  % (w, i["deciding"], i["src"][i["deciding"]], g, x))
        return
    if status_ok and not drawn_ok:
        f.add(flip_tag, "%s: the page shows the status view where the drawn view is due" % w)
        return
    if not drawn_ok:
        f.add("drawn", "%s: a shape carries data-status in the drawn view" % w)
        return
    for i in shapes:
        if i["file"] is not None and i["obs"] != i["file"]:
            f.add("drawn", "%s: a shape's attributes differ from the page file in the drawn "
                  "view: %s against %s" % (w, i["obs"], i["file"]))


def table_faults(block, decoy, tree, info, rec, w, f):
    lt = find_id(tree, "ledger-time")
    want = "ledger time: " + ("none" if block["ledger_time"] is None else block["ledger_time"])
    if lt is None or text_of(lt) != want:
        f.add("ledgertime", "%s: #ledger-time reads %r, not %r"
              % (w, None if lt is None else text_of(lt), want))
    for i in info:
        if i["chip"] and set(i["obs"]) & SHAPE_SET:
            f.add("chipattr", "%s: a chip carries %s" % (w, sorted(set(i["obs"]) & SHAPE_SET)))
    tbl = find_id(tree, "slug-table")
    if tbl is None:
        f.add("rows", "%s: the page holds no element with id slug-table" % w)
        slugs = []
        rows = []
    else:
        rows = [r for r in walk_tree(tbl[3]) if r[1] == "tr" and chips_in(r)]
        slugs = block["slugs"]
        if len(rows) != len(slugs):
            f.add("rows", "%s: %d rows hold chips for %d slugs" % (w, len(rows), len(slugs)))
        if rec["x_table_elems"] is not None:
            n = sum(1 for _ in walk_tree(tbl[3]))
            if n != rec["x_table_elems"]:
                f.add("escape", "%s: the table holds %d elements, %d with <, > and & replaced "
                      "by x" % (w, n, rec["x_table_elems"]))
    for k in range(min(len(rows), len(slugs))):
        row, slug = rows[k], slugs[k]
        cells = [c for c in row[3] if isinstance(c, list) and c[1] in ("td", "th")
                 and not chips_in(c)]
        if not any(text_of(c).strip() == slug["slug"] for c in cells):
            f.add("rows", "%s: row %d holds no cell that names %r" % (w, k + 1, slug["slug"]))
        chips = chips_in(row)
        names = [attrs_of(c).get("data-chip-phase") for c in chips]
        if names != block["phases"]:
            f.add("chipphase", "%s: row %d holds chips for %s, not the 16 phases in order"
                  % (w, k + 1, names))
        for c, name in zip(chips, block["phases"]):
            cell = slug["phases"][name]
            got = attrs_of(c).get("data-status")
            if got != cell["color"]:
                seen = None
                if decoy is not None and k < len(decoy["slugs"]):
                    seen = decoy["slugs"][k]["phases"].get(name, {}).get("color")
                tag = "decoy" if (decoy is not None and got == seen) else "chipcolor"
                f.add(tag, "%s: row %d chip %s shows %r, the block says %r"
                      % (w, k + 1, name, got, cell["color"]))
            if text_of(c) != cell["text"]:
                f.add("chiptext", "%s: row %d chip %s reads %r, the block says %r"
                      % (w, k + 1, name, text_of(c), cell["text"]))


def floor_45(pages):
    """What the corpus lacks of the floor (an empty list when it holds all of it): each map
    decides a shape of every color it can give, and chips of all four colors occur."""
    seen = {"phases": set(), "rings": set(), "elements": set()}
    chips = set()
    for _, page in pages:
        block = read_block(page)
        for e in file_elements(parse_events(page)):
            attrs = {k: v for k, v in e["attrs"]}
            deciding = next((a for a in ATTRS if a in attrs), None)
            if deciding is not None:
                seen[MAP_OF[deciding]].add(color_for(block, deciding, attrs[deciding]))
        for s in block["slugs"]:
            for cell in s["phases"].values():
                chips.add(cell["color"])
    lacks = []
    for name, want in (("phases", COLORS), ("rings", COLORS), ("elements", ["green", "red", "grey"])):
        for c in want:
            if c not in seen[name]:
                lacks.append("no shape of the corpus gets %s from the %s map" % (c, name))
    for c in COLORS:
        if c not in chips:
            lacks.append("no chip of the corpus is %s" % c)
    return lacks


def check_45(T, pages, modes=("w", "b", "m"), seeded=True):
    """C-DASH-45 on a corpus: every page in the given store modes, then each page once more over
    a store that holds two other entries. Returns the faults."""
    f = Faults()
    cache = {}
    for name, page in pages:
        for mode in modes:
            rec = observe(T, page, mode, PLAN_45[mode], x_cache=cache)
            verdict_45(page, rec, f, "%s page, mode %s" % (name, mode))
        if seeded:
            rec = observe(T, page, "w", ["load"], seed=SEED_45, x_cache=cache)
            verdict_45(page, rec, f, "%s page, seeded store" % name)
    return f


def expect_exact(f, tags, what):
    """The verdict function must FAIL the record with exactly this set of tags."""
    need(f, "%s must FAIL (tags %s) but the verdict function passed it" % (what, sorted(tags)))
    need(f.tags == sorted(tags), "%s must fail with exactly the tags %s but they are %s (%s)"
         % (what, sorted(tags), f.tags, f.text()))


# ---- a hand-made oracle block and the corpus over the skeleton (no starter, no dashboard.py)

def worst(colors):
    colors = list(colors)
    if "red" in colors:
        return "red"
    if "amber" in colors or ("green" in colors and "grey" in colors):
        return "amber"
    if colors and all(c == "green" for c in colors):
        return "green"
    return "grey"


ORACLE_ROWS = {
    0: {"claim": "green", "test": "amber", "review": "red", "spec": "green", "mike-test": "green"},
    1: {"claim": "green", "build": "red", "handoff": "green", "spec": "green", "mike-test": "green"},
}


def oracle_block(slugs=("acme-one", "acme-two"), reason="inputs not parsed", ledger_time=
                 "2026-11-23T12:00:00Z"):
    """A block of R-DASH-10 built by hand: two slugs with all four chip colors, every ring color,
    and elements that read green, red and grey."""
    out = []
    for k, name in enumerate(slugs):
        cells = {}
        for p in PHASES:
            color = ORACLE_ROWS[k].get(p, "grey")
            cells[p] = {"color": color, "state": STATE_WORD[color],
                        "reason": reason if color == "amber" else "",
                        "text": ("stale: " + reason) if color == "amber" else STATE_WORD[color]}
        rings = {r: worst(cells[p]["color"] for p in PHASES if RING_OF[p] == r) for r in RINGS}
        out.append({"slug": name, "phases": cells, "rings": rings})
    out.sort(key=lambda s: s["slug"])
    phases = {p: worst(s["phases"][p]["color"] for s in out) for p in PHASES}
    rings = {r: worst(phases[p] for p in PHASES if RING_OF[p] == r) for r in RINGS}
    return {"schema": "truth-build-dashboard/1", "phases": list(PHASES), "slugs": out,
            "combined": {"phases": phases, "rings": rings,
                         "elements": {"ACME-1": "green", "ACME-2": "red", "ACME-3": "grey"}},
            "other_rows": [], "ledger_time": ledger_time}


def skeleton_corpus(base=None):
    """The four pages of the corpus made from the skeleton and hand-made blocks."""
    base = skeleton() if base is None else base
    b1 = oracle_block()
    p1 = page_with_block(base, b1)
    p2 = page_with_block(replace_pictures(base, shape_markup(b1)), b1)
    nasty = oracle_block(NASTY_SLUGS, "in<1>&x.md changed")
    p3 = page_with_block(base, nasty)
    p4 = page_with_block(with_decoy(base, flipped_block(b1)), b1)
    return [("two_slugs", p1), ("test_shapes", p2), ("nasty", p3), ("decoy", p4)]


# ---- seeded faults of the page script: each appends one change in a load listener, so it fits
# ---- any starter whatever its own code looks like

SELECT_SHAPES = '"[data-phase],[data-element],[data-ring]"'
MUT_45 = {
    "l": ('window.addEventListener("load", function () {\n'
          '  var s = window.localStorage;\n  s.getItem("probe");\n});'),
    "a": ('window.addEventListener("load", function () {\n'
          '  var b = JSON.parse(document.getElementById("build-data").textContent);\n'
          '  var order = [["data-ring", "rings"], ["data-phase", "phases"],'
          ' ["data-element", "elements"]];\n'
          '  var shapes = document.querySelectorAll(' + SELECT_SHAPES + ');\n'
          '  for (var i = 0; i < shapes.length; i++) {\n'
          '    if (shapes[i].getAttribute("data-status") === null) { continue; }\n'
          '    for (var j = 0; j < order.length; j++) {\n'
          '      if (shapes[i].hasAttribute(order[j][0])) {\n'
          '        var m = b.combined[order[j][1]];\n'
          '        var n = shapes[i].getAttribute(order[j][0]);\n'
          '        shapes[i].setAttribute("data-status",'
          ' Object.prototype.hasOwnProperty.call(m, n) ? m[n] : "grey");\n'
          '        break;\n      }\n    }\n  }\n});'),
    "b": ('window.addEventListener("load", function () {\n'
          '  var b = JSON.parse(document.getElementById("build-data").textContent);\n'
          '  var order = [["data-phase", "phases"], ["data-element", "elements"],'
          ' ["data-ring", "rings"]];\n'
          '  var shapes = document.querySelectorAll(' + SELECT_SHAPES + ');\n'
          '  for (var i = 0; i < shapes.length; i++) {\n'
          '    if (shapes[i].getAttribute("data-status") === null) { continue; }\n'
          '    for (var j = 0; j < order.length; j++) {\n'
          '      if (shapes[i].hasAttribute(order[j][0])) {\n'
          '        shapes[i].setAttribute("data-status",'
          ' b.combined[order[j][1]][shapes[i].getAttribute(order[j][0])] || "grey");\n'
          '        break;\n      }\n    }\n  }\n});'),
    "c": ('window.addEventListener("load", function () {\n'
          '  document.getElementById("view-toggle").addEventListener("click", function () {\n'
          '    var shapes = document.querySelectorAll(' + SELECT_SHAPES + ');\n'
          '    for (var i = 0; i < shapes.length; i++) {\n'
          '      if (shapes[i].getAttribute("data-status") === null) {\n'
          '        shapes[i].setAttribute("data-status", "");\n      }\n    }\n  });\n});'),
    "g": ('window.addEventListener("load", function () {\n'
          '  var chips = document.querySelectorAll(".chip");\n'
          '  for (var i = 0; i < chips.length; i++) {\n'
          '    chips[i].setAttribute("data-phase", chips[i].getAttribute("data-chip-phase"));\n'
          '  }\n});'),
}


MUT_45["gone"] = ('window.addEventListener("load", function () {\n'
                  '  var pics = document.querySelectorAll("svg");\n'
                  '  for (var i = 0; i < pics.length; i++) { pics[i].textContent = ""; }\n});')


def mutate_script(page, js):
    """The page with one change appended to the end of its last classic script."""
    scripts = page_scripts(scan_page(page))
    need(scripts, "the page holds no classic script to change")
    last = scripts[-1]["text"].encode("utf-8")
    need(last in page, "the text of the last classic script does not appear in the page bytes")
    i = page.rindex(last) + len(last)
    return page[:i] + b"\n" + js.encode("utf-8") + b"\n" + page[i:]


# ---------------- C-DASH-45: the tests ----------------

def load_obs_45():
    """The stored observations of the known-bad cases: the pages and the runs of the double."""
    path = os.path.join(FIXDIR, "C-DASH-45.obs.json")
    need(os.path.isfile(path), "the observation file C-DASH-45.obs.json is missing")
    with open(path, "r", encoding="utf-8") as fh:
        obs = json.load(fh)
    need(isinstance(obs, dict) and isinstance(obs.get("pages"), dict)
         and isinstance(obs.get("records"), dict),
         "C-DASH-45.obs.json does not hold a pages table and a records table")
    return obs


def bf_45(letter, tags):
    """One known-bad record of C-DASH-45: the verdict function must FAIL the stored page and the
    stored run of the double with exactly the tags of its case, so the record fails for its one
    fault and for no other."""
    case = fixture_case(45, letter)
    need(case.get("tags") == sorted(tags) and case.get("expect") in tags,
         "fixture case %s and its test disagree on the tags" % letter)
    obs = load_obs_45()
    need(case.get("page") in obs["pages"] and case.get("record") in obs["records"],
         "case %s names a page or a record that the observation file lacks" % letter)
    page = obs["pages"][case["page"]].encode("utf-8")
    f = Faults()
    verdict_45(page, obs["records"][case["record"]], f, "case " + letter)
    expect_exact(f, tags, "case %s (%s)" % (letter, case["name"]))


def expect_tags(f, tags, what):
    """The verdict function must FAIL the run, and with at least these tags."""
    need(f, "%s must FAIL (tags %s) but the verdict function passed it" % (what, sorted(tags)))
    miss = [t for t in tags if t not in f.tags]
    need(not miss, "%s must fail with the tags %s but they are %s (%s)"
         % (what, sorted(tags), f.tags, f.text()))


def colors_differ(a, b):
    """True when two blocks hold the same shape and every color word of one differs from the word
    at the same place in the other (the decoy of rule 5)."""
    if isinstance(a, dict) and isinstance(b, dict):
        return a.keys() == b.keys() and all(colors_differ(a[k], b[k]) for k in a)
    if isinstance(a, list) and isinstance(b, list):
        return len(a) == len(b) and all(colors_differ(x, y) for x, y in zip(a, b))
    if isinstance(a, str) and a in COLORS:
        return isinstance(b, str) and b in COLORS and a != b
    return a == b


def real_corpus_45(root, starter=None):
    """T and the four pages that the real dashboard.py renders from the starter (or from the
    given starter bytes), at or above the floor of the claim."""
    T = make_T(root)
    S = build_S(T)
    pages = corpus_pages(T, S, starter)
    need([n for n, _ in pages] == CORPUS_NAMES,
         "the corpus does not hold the four pages of C-DASH-45: %s" % [n for n, _ in pages])
    lacks = floor_45(pages)
    need(not lacks, "the corpus is below the floor of C-DASH-45: " + "; ".join(lacks))
    return T, pages


def shape_tuples(page):
    """The attribute lists, in file order, of every shape element that the page file holds."""
    out = []
    for e in file_elements(parse_events(page)):
        names = {k for k, _ in e["attrs"]}
        if names & SHAPE_SET:
            out.append(tuple((k, v) for k, v in e["attrs"] if k in SHAPE_SET))
    return out


def test_c_dash_45_corpus_floor(tmp_path):
    """C-DASH-45: the four pages that the real dashboard.py renders from the starter reach the
    floor (each map decides a shape of every color it can give, chips of all four colors occur),
    the shape page holds every test shape of the scope, the nasty page holds <, > and & in its
    block, and the decoy page holds a block whose colors all differ, so no check below passes on
    a corpus that lacks what it tests (T1, T2, T13)."""
    T, pages = real_corpus_45(tmp_path)
    by = dict(pages)
    block = read_block(by["test_shapes"])
    have = shape_tuples(by["test_shapes"])
    lost = [spec for spec in shape_specs(block) if tuple(spec) not in have]
    need(not lost, "the shape page lacks these test shapes: %s" % lost[:5])
    need(has_special(read_block(by["nasty"])), "the nasty page holds no <, > or & in its block")
    events = parse_events(by["decoy"])
    decoy = script_json_by_id(events, DECOY_ID)
    need(decoy is not None, "the decoy page holds no script with id %s" % DECOY_ID)
    need(colors_differ(read_block(by["decoy"]), decoy),
         "the colors of the decoy block do not all differ from the data block")
    for name, page in pages:
        for e in file_elements(parse_events(page)):
            names = {k for k, _ in e["attrs"]}
            need(not (names & SHAPE_SET and "data-status" in names),
                 "the %s page gives a shape data-status in its file" % name)


def test_c_dash_45_store_working(tmp_path):
    """C-DASH-45: in each of the four pages of the corpus, run in the DOM double over a working
    store, the page script raises no error, paints each shape by its first deciding attribute,
    toggles to the file's markup and back, fills the table and the ledger time, calls only
    getItem, setItem and removeItem with the key build-dashboard-view, and keeps the pick over
    a reload."""
    T, pages = real_corpus_45(tmp_path)
    expect_clean(check_45(T, pages, modes=("w",), seeded=False), "the corpus over a working store")


def test_c_dash_45_store_blocked(tmp_path):
    """C-DASH-45: with a store whose read throws SecurityError, each page of the corpus loads
    without an uncaught error, opens on status, still switches on each click, and opens on status
    after a reload."""
    T, pages = real_corpus_45(tmp_path)
    expect_clean(check_45(T, pages, modes=("b",), seeded=False), "the corpus over a blocked store")


def test_c_dash_45_store_failing(tmp_path):
    """C-DASH-45: with a store whose every method throws QuotaExceededError, each page of the
    corpus loads without an uncaught error, opens on status, still switches on each click, and
    opens on status after a reload."""
    T, pages = real_corpus_45(tmp_path)
    expect_clean(check_45(T, pages, modes=("m",), seeded=False), "the corpus over a failing store")


def test_c_dash_45_store_seeded(tmp_path):
    """C-DASH-45: over a store that holds the keys build-dashboard-view-old and acme, each page of
    the corpus paints as with an empty store and leaves both keys as they were."""
    T, pages = real_corpus_45(tmp_path)
    expect_clean(check_45(T, pages, modes=(), seeded=True), "the corpus over a seeded store")


def test_c_dash_45_markup_in_text(tmp_path):
    """C-DASH-45: on the page whose slugs and stored input paths hold <, > and &, those characters
    show as text and the table holds as many elements as it does for the same block with each
    replaced by x."""
    T, pages = real_corpus_45(tmp_path)
    page = dict(pages)["nasty"]
    need(has_special(read_block(page)), "the nasty page holds no <, > or & in its block")
    rec = observe(T, page, "w", ["load"])
    need(rec["x_table_elems"] is not None, "the run kept no table size for the x page")
    f = Faults()
    verdict_45(page, rec, f, "nasty page")
    expect_clean(f, "the nasty page")


def test_c_dash_45_decoy_ignored(tmp_path):
    """C-DASH-45: on the page that holds a script with id build-data-old and flipped colors before
    the data region, the paint, the chips and the toggle follow the block of build-data alone."""
    T, pages = real_corpus_45(tmp_path)
    page = dict(pages)["decoy"]
    need(script_json_by_id(parse_events(page), DECOY_ID) is not None,
         "the decoy page holds no script with id %s" % DECOY_ID)
    expect_clean(check_45(T, [("decoy", page)], modes=("w", "b"), seeded=False), "the decoy page")


def bo_45(tmp_path, letter, mode, tags, what):
    """A seeded variant of the starter's page script must turn the same check red with the tags
    of its fault, where the check passes the starter itself."""
    st = starter_bytes()
    mutated = mutate_script(st, MUT_45[letter])
    need(mutated != st, "the seeded change did not alter the starter")
    found = []
    for name, base in (("control", st), ("mutant", mutated)):
        root = tmp_path / name
        root.mkdir()
        T, pages = real_corpus_45(root, base)
        found.append(check_45(T, pages, modes=(mode,), seeded=False))
    expect_clean(found[0], "the starter before the seeded change")
    expect_tags(found[1], tags, "the starter with " + what)


def test_c_dash_45_bo_storage_read_outside_try(tmp_path):
    """C-DASH-45 B_o (case l): a storage read outside any try block must turn the check red
    through an uncaught SecurityError over the blocked store."""
    bo_45(tmp_path, "l", "b", ["uncaught"], "a storage read outside any try block")


def test_c_dash_45_bo_ring_before_phase(tmp_path):
    """C-DASH-45 B_o (case a): a page script that checks data-ring before data-phase must turn the
    check red through a shape painted by the wrong map."""
    bo_45(tmp_path, "a", "w", ["paint"], "data-ring checked before data-phase")


def test_c_dash_45_bo_plain_index_or_grey(tmp_path):
    """C-DASH-45 B_o (case b): a page script that looks a value up with a plain index and || must
    turn the check red through a shape of an odd name that gets a color."""
    bo_45(tmp_path, "b", "w", ["paint"], "a plain index and || in place of an own-key lookup")


def test_c_dash_45_bo_drawn_empty_status(tmp_path):
    """C-DASH-45 B_o (case c): a page script that sets data-status to the empty string in the drawn
    view must turn the check red through a shape that keeps an attribute."""
    bo_45(tmp_path, "c", "w", ["drawn"], "data-status set to the empty string in the drawn view")


def test_c_dash_45_bo_data_phase_on_chip(tmp_path):
    """C-DASH-45 B_o (case g): a page script that puts data-phase on each chip must turn the check
    red through a chip that carries a shape attribute."""
    bo_45(tmp_path, "g", "w", ["chipattr"], "data-phase put on each chip")


# ---- the check over the skeleton: no starter and no dashboard.py, so these run today and show
# ---- that the double and the verdict function can say NO to a script that really misbehaves

def test_c_dash_45_skeleton_is_clean(tmp_path):
    """C-DASH-45: the four pages made from the skeleton and a hand-made block pass the whole check
    in every store mode and over a seeded store, so each variant below fails for its one change."""
    T = make_T(tmp_path)
    expect_clean(check_45(T, skeleton_corpus()), "the skeleton corpus")


def test_c_dash_45_skeleton_floor(tmp_path):
    """C-DASH-45: the skeleton corpus reaches the floor, so the check above ran on a corpus that
    holds every color each map can give."""
    lacks = floor_45(skeleton_corpus())
    need(not lacks, "the skeleton corpus is below the floor: " + "; ".join(lacks))


def grey_only(x):
    """A block whose every color word reads grey."""
    if isinstance(x, dict):
        return {k: grey_only(v) for k, v in x.items()}
    if isinstance(x, list):
        return [grey_only(v) for v in x]
    return "grey" if isinstance(x, str) and x in COLORS else x


def test_c_dash_45_floor_fails_on_grey_only(tmp_path):
    """C-DASH-45: a corpus whose block paints every shape and every chip grey fails the floor on
    each color that the maps and the chips can give but this block never gives (green, amber and
    red for phases and rings, green and red for elements, green, amber and red for chips), since
    a page that paints everything grey would pass a grey-only corpus (T1)."""
    page = page_with_block(skeleton(), grey_only(oracle_block()))
    lacks = floor_45([("grey_only", page)])
    want = ([("phases", c) for c in ("green", "amber", "red")]
            + [("rings", c) for c in ("green", "amber", "red")]
            + [("elements", c) for c in ("green", "red")]
            + [("chip", c) for c in ("green", "amber", "red")])
    missing = [w for w in want if not any(w[0] in s and w[1] in s for s in lacks)]
    need(not missing, "the floor stays silent about %s on a grey-only corpus: %s" % (missing, lacks))


def run_page_45(tmp_path, page, ms=None, mode="w", plan=("load",)):
    T = make_T(tmp_path)
    rec = observe(T, page, mode, list(plan), ms=ms)
    f = Faults()
    verdict_45(page, rec, f, "page")
    return rec, f


def test_c_dash_45_missing_member_fails(tmp_path):
    """C-DASH-45: a page script that uses a member the double lacks (document.body) makes the check
    FAIL with the tag double, and never skips (T6, 0.14)."""
    js = 'window.addEventListener("load", function () { document.body.innerHTML = "x"; });'
    page = mutate_script(page_with_block(skeleton(), oracle_block()), js)
    rec, f = run_page_45(tmp_path, page)
    expect_tags(f, ["double"], "a script that uses document.body")
    need(any("document.body" in m for m in rec["steps"][0]["missing"]),
         "the record names no missing member document.body: %s" % rec["steps"][0]["missing"])


def test_c_dash_45_early_script_fails(tmp_path):
    """C-DASH-45: a classic script that queries an element before the parser has made it fails
    with an uncaught error, as in a browser, because the double runs each script when a parser
    would."""
    page = page_with_block(skeleton(), oracle_block())
    need(page.count(b"</head>") == 1, "the skeleton holds no single </head>")
    early = b'<script>document.getElementById("slug-table").setAttribute("data-x", "1");</script>\n'
    page = page.replace(b"</head>", early + b"</head>", 1)
    rec, f = run_page_45(tmp_path, page)
    expect_tags(f, ["uncaught"], "a script that queries the table before it exists")


def test_c_dash_45_endless_script_fails(tmp_path):
    """C-DASH-45: a page script that never ends makes the run FAIL with an uncaught timeout, not
    hang and not skip."""
    page = page_with_block(skeleton(), oracle_block())
    need(page.count(b"</body>") == 1, "the skeleton holds no single </body>")
    page = page.replace(b"</body>", b"<script>while (true) { }</script>\n</body>", 1)
    rec, f = run_page_45(tmp_path, page, ms=300)
    expect_tags(f, ["uncaught"], "a page whose script never ends")
    need(any(e["name"] == "timeout" for e in rec["steps"][0]["errors"]),
         "the record holds no error named timeout: %s" % rec["steps"][0]["errors"])


def skel_mut_45(tmp_path, letter, mode, tag):
    mutated = mutate_script(skeleton(), MUT_45[letter])
    need(mutated != skeleton(), "the seeded change did not alter the skeleton")
    T = make_T(tmp_path)
    expect_tags(check_45(T, skeleton_corpus(mutated), modes=(mode,), seeded=False), [tag],
                "the skeleton with seeded change " + letter)


def test_c_dash_45_skeleton_mutant_storage_read_outside_try(tmp_path):
    """C-DASH-45: a skeleton whose script reads storage outside a try block turns the check red
    with the tag uncaught over the blocked store."""
    skel_mut_45(tmp_path, "l", "b", "uncaught")


def test_c_dash_45_skeleton_mutant_ring_before_phase(tmp_path):
    """C-DASH-45: a skeleton whose script lets data-ring decide before data-phase turns the check
    red with the tag paint."""
    skel_mut_45(tmp_path, "a", "w", "paint")


def test_c_dash_45_skeleton_mutant_plain_index_or_grey(tmp_path):
    """C-DASH-45: a skeleton whose script looks a value up with a plain index and || turns the
    check red with the tag paint, since constructor and its kin get a color."""
    skel_mut_45(tmp_path, "b", "w", "paint")


def test_c_dash_45_skeleton_mutant_drawn_empty_status(tmp_path):
    """C-DASH-45: a skeleton whose script sets data-status to the empty string in the drawn view
    turns the check red with the tag drawn."""
    skel_mut_45(tmp_path, "c", "w", "drawn")


def test_c_dash_45_skeleton_mutant_data_phase_on_chip(tmp_path):
    """C-DASH-45: a skeleton whose script puts data-phase on each chip turns the check red with
    the tag chipattr."""
    skel_mut_45(tmp_path, "g", "w", "chipattr")


def test_c_dash_45_skeleton_mutant_pictures_emptied(tmp_path):
    """C-DASH-45: a skeleton whose script empties every picture turns the check red with the tag
    gone, since a page with no shapes left cannot pass by painting none (T2)."""
    skel_mut_45(tmp_path, "gone", "w", "gone")


def test_c_dash_45_a_ring_colour_wins_over_phase():
    """C-DASH-45 B_f a: a shape with data-ring 1 and data-phase spec observed with the ring's color
    where the phase's color differs. The verdict function must FAIL the stored record with
    tag paint."""
    bf_45("a", ["paint"])


def test_c_dash_45_b_constructor_gets_a_color():
    """C-DASH-45 B_f b: a shape with data-phase constructor observed with a status that is not
    grey. The verdict function must FAIL the stored record with tag paint."""
    bf_45("b", ["paint"])


def test_c_dash_45_c_drawn_view_keeps_empty_status():
    """C-DASH-45 B_f c: a drawn view where a shape holds data-status with an empty value. The
    verdict function must FAIL the stored record with tag drawn."""
    bf_45("c", ["drawn"])


def test_c_dash_45_d_drawn_view_keeps_added_class():
    """C-DASH-45 B_f d: a drawn view where a shape kept a class that the script added. The verdict
    function must FAIL the stored record with tag drawn."""
    bf_45("d", ["drawn"])


def test_c_dash_45_e_one_chip_row_for_two_slugs():
    """C-DASH-45 B_f e: a block with two slugs observed with one chip row. The verdict function
    must FAIL the stored record with tag rows."""
    bf_45("e", ["rows"])


def test_c_dash_45_f_trail_chip_before_lint_chip():
    """C-DASH-45 B_f f: a row whose chips list trail before dashboard-lint. The verdict function
    must FAIL the stored record with tag chipphase."""
    bf_45("f", ["chipphase"])


def test_c_dash_45_g_chip_with_data_phase():
    """C-DASH-45 B_f g: a chip that carries data-phase review. The verdict function must FAIL the
    stored record with tag chipattr."""
    bf_45("g", ["chipattr"])


def test_c_dash_45_h_chip_text_is_its_color():
    """C-DASH-45 B_f h: a chip whose text reads amber where its block text reads stale: inputs not
    parsed. The verdict function must FAIL the stored record with tag chiptext."""
    bf_45("h", ["chiptext"])


def test_c_dash_45_i_ledger_time_reads_null():
    """C-DASH-45 B_f i: a ledger time element that reads ledger time: null for a block whose
    ledger_time is null. The verdict function must FAIL the stored record with tag
    ledgertime."""
    bf_45("i", ["ledgertime"])


def test_c_dash_45_j_store_call_with_a_short_key():
    """C-DASH-45 B_f j: a working-store call log that holds setItem with the key view. The verdict
    function must FAIL the stored record with tag storagecall."""
    bf_45("j", ["storagecall"])


def test_c_dash_45_k_reload_after_drawn_opens_status():
    """C-DASH-45 B_f k: a working-store reload after a drawn pick that opens on the status view.
    The verdict function must FAIL the stored record with tag persist."""
    bf_45("k", ["persist"])


def test_c_dash_45_l_uncaught_security_error():
    """C-DASH-45 B_f l: a blocked-store load with an uncaught error named SecurityError. The
    verdict function must FAIL the stored record with tag uncaught."""
    bf_45("l", ["uncaught"])


def test_c_dash_45_m_slug_markup_becomes_element():
    """C-DASH-45 B_f m: a slug <b>x</b> observed with a b element in the table. The verdict
    function must FAIL the stored record with tags escape and rows."""
    bf_45("m", ["escape", "rows"])


def test_c_dash_45_n_paint_follows_the_decoy():
    """C-DASH-45 B_f n: a paint that follows the decoy block instead of the data block. The verdict
    function must FAIL the stored record with tag decoy."""
    bf_45("n", ["decoy"])


def test_c_dash_45_o_legend_swatch_loses_status():
    """C-DASH-45 B_f o: a legend swatch whose authored data-status green was removed in the drawn
    view. The verdict function must FAIL the stored record with tag nonshape."""
    bf_45("o", ["nonshape"])


# --------------------------------------------------------------------------------------
# C-DASH-46: the starter and every rendered page load nothing, use system fonts, hold no
# machine path, and define eight color tokens whose pairs reach contrast 4.5 in light and dark
# --------------------------------------------------------------------------------------

# ---------------- a test-side CSS scan: drops comments, brackets blocks, fails on a stylesheet
# ---------------- it cannot bracket (section "Scope" of the claim)

class CssError(Exception):
    """A stylesheet that the scan cannot bracket: a comment, string, block or bracket that never
    closes, or a closing brace that never opened."""


def css_clean(text):
    """Drop the comments (each becomes one space) and check that every string closes."""
    out = []
    i = 0
    n = len(text)
    while i < n:
        c = text[i]
        if c == "/" and text[i + 1:i + 2] == "*":
            j = text.find("*/", i + 2)
            if j < 0:
                raise CssError("a comment does not close")
            out.append(" ")
            i = j + 2
        elif c in "\"'":
            j = i + 1
            while True:
                if j >= n:
                    raise CssError("a string does not close")
                d = text[j]
                if d == "\\":
                    j += 2
                elif d == "\n":
                    raise CssError("a string runs over a line end")
                elif d == c:
                    break
                else:
                    j += 1
            out.append(text[i:j + 1])
            i = j + 1
        elif c == "\\":
            out.append(text[i:i + 2])
            i += 2
        else:
            out.append(c)
            i += 1
    return "".join(out)


def _css_items(text, i, top):
    """Items of one block: ("stmt", text) or ("block", head, items). Returns (items, next index)."""
    items = []
    start = i
    depth = 0
    n = len(text)
    while i < n:
        c = text[i]
        if c == "\\":
            i += 2
            continue
        if c in "\"'":
            j = i + 1
            while text[j] != c:
                j += 2 if text[j] == "\\" else 1
            i = j + 1
            continue
        if c in "([":
            depth += 1
        elif c in ")]":
            depth -= 1
            if depth < 0:
                raise CssError("a bracket closes that never opened")
        elif depth == 0 and c == ";":
            stmt = text[start:i].strip(CSS_WS)
            if stmt:
                items.append(("stmt", stmt))
            start = i + 1
        elif depth == 0 and c == "{":
            head = text[start:i].strip(CSS_WS)
            kids, i = _css_items(text, i + 1, False)
            items.append(("block", head, kids))
            start = i
            continue
        elif depth == 0 and c == "}":
            if top:
                raise CssError("a } closes a block that never opened")
            stmt = text[start:i].strip(CSS_WS)
            if stmt:
                items.append(("stmt", stmt))
            return items, i + 1
        i += 1
    if not top:
        raise CssError("a block does not close")
    if depth != 0:
        raise CssError("a bracket does not close")
    stmt = text[start:].strip(CSS_WS)
    if stmt:
        items.append(("stmt", stmt))
    return items, i


def css_parse(text):
    """The items of a CSS text after CSS preprocessing, so that a CR or FF ends a string where a
    browser ends it (html.parser keeps a CR that the HTML tokenizer turns into a line feed)."""
    return _css_items(css_clean(_css_pre(text)), 0, True)[0]


def _unescaped_index(s, ch):
    """The index of the first ch in s that no backslash escapes, or -1."""
    i = 0
    while i < len(s):
        if s[i] == "\\":
            i += 2
        elif s[i] == ch:
            return i
        else:
            i += 1
    return -1


def css_decl(stmt):
    """(name, value) of a declaration statement; None for an at-statement or a bare word. The
    statement splits at its first colon that no backslash escapes; the name has its escapes
    decoded (font-f\\61mily is font-family), and both sides lose CSS white space only."""
    if stmt.startswith("@"):
        return None
    k = _unescaped_index(stmt, ":")
    if k < 0:
        return None
    return css_unescape(stmt[:k].strip(CSS_WS)), stmt[k + 1:].strip(CSS_WS)


def css_decls(items, path=()):
    """Every declaration as (path, name, value); the path holds the heads of its enclosing blocks."""
    for it in items:
        if it[0] == "stmt":
            d = css_decl(it[1])
            if d is not None:
                yield path, d[0], d[1]
        else:
            yield from css_decls(it[2], path + (it[1],))


def css_sources(sc):
    """(style elements, style attributes) of a scan, each parsed into items."""
    sheets = [css_parse(s["text"]) for s in sc.styles]
    attrs = []
    for rec in sc.tags:
        for k, v in rec["attrs"]:
            if k == "style":
                attrs.append(css_parse(v))
    return sheets, attrs


# ---------------- a CSS tokenizer after CSS Syntax 3, section 4: the rules read at-rules, names,
# ---------------- urls and the dark prelude as a browser reads them, every escape decoded

CSS_WS = " \t\n\r\f"            # CSS white space before preprocessing; str.strip() and .split()
_WS3 = (" ", "\t", "\n")        # take more (a no-break space, a vertical tab), so the scan never
_ASCII_LOWER = {c: c + 32 for c in range(0x41, 0x5B)}   # uses them on CSS text
HEXDIGITS = "0123456789abcdefABCDEF"


def ascii_lower(s):
    """A to Z lowered and nothing else, as CSS compares names (str.lower() maps a Kelvin sign to
    k, so darK would read as dark)."""
    return s.translate(_ASCII_LOWER)


def _css_pre(text):
    """Preprocessing (CSS Syntax 3, 3.3): CR LF, CR and FF become LF, and NUL becomes U+FFFD."""
    return (text.replace("\r\n", "\n").replace("\r", "\n").replace("\f", "\n")
            .replace("\x00", "�"))


def _hex(c):
    return c != "" and c in HEXDIGITS


def _digit(c):
    return c != "" and "0" <= c <= "9"


def _ident_start(c):
    return c != "" and ("a" <= c <= "z" or "A" <= c <= "Z" or c == "_" or ord(c) >= 0x80)


def _ident_char(c):
    return _ident_start(c) or _digit(c) or c == "-"


def _non_printable(c):
    return c != "" and (ord(c) <= 0x08 or c == "\x0b" or 0x0e <= ord(c) <= 0x1f or c == "\x7f")


def _valid_escape(s, i):
    """A backslash at i starts an escape: anything but a line feed follows it (4.3.8)."""
    return s[i:i + 1] == "\\" and s[i + 1:i + 2] != "\n"


def _starts_ident(s, i):
    """The three code points at i would start an ident sequence (4.3.9)."""
    c = s[i:i + 1]
    if c == "-":
        d = s[i + 1:i + 2]
        return _ident_start(d) or d == "-" or _valid_escape(s, i + 1)
    if c == "\\":
        return _valid_escape(s, i)
    return _ident_start(c)


def _starts_number(s, i):
    """The three code points at i would start a number (4.3.10)."""
    c = s[i:i + 1]
    if c in ("+", "-"):
        d = s[i + 1:i + 2]
        return _digit(d) or (d == "." and _digit(s[i + 2:i + 3]))
    if c == ".":
        return _digit(s[i + 1:i + 2])
    return _digit(c)


def _consume_escape(s, i):
    """(code point, next index) of the escape whose backslash stands just before i (4.3.7): one to
    six hex digits and one optional white space, or any other code point; zero, a surrogate, a
    value past U+10FFFF and the end of the text give U+FFFD."""
    c = s[i:i + 1]
    if _hex(c):
        j = i
        while j - i < 6 and _hex(s[j:j + 1]):
            j += 1
        v = int(s[i:j], 16)
        if s[j:j + 1] in _WS3:
            j += 1
        if v == 0 or 0xD800 <= v <= 0xDFFF or v > 0x10FFFF:
            return "�", j
        return chr(v), j
    if c == "":
        return "�", i
    return c, i + 1


def css_unescape(text):
    """A text with each escape decoded, after preprocessing; a backslash before a line feed
    stays."""
    s = _css_pre(text)
    out = []
    i = 0
    while i < len(s):
        if _valid_escape(s, i):
            ch, i = _consume_escape(s, i + 1)
            out.append(ch)
        else:
            out.append(s[i])
            i += 1
    return "".join(out)


def _consume_name(s, i):
    """(name, next index) of the ident sequence at i, escapes decoded (4.3.12)."""
    out = []
    while i < len(s):
        if _ident_char(s[i]):
            out.append(s[i])
            i += 1
        elif _valid_escape(s, i):
            ch, i = _consume_escape(s, i + 1)
            out.append(ch)
        else:
            break
    return "".join(out), i


def _consume_string(s, i, q):
    """(value, next index, bad) of the string that opens with q just before i (4.3.5). A line feed
    ends it as a bad string and stays unread; a backslash before a line feed continues the line;
    the end of the text closes it."""
    out = []
    while True:
        c = s[i:i + 1]
        if c == "":
            return "".join(out), i, False
        if c == q:
            return "".join(out), i + 1, False
        if c == "\n":
            return "".join(out), i, True
        if c == "\\":
            d = s[i + 1:i + 2]
            if d == "":
                i += 1
            elif d == "\n":
                i += 2
            else:
                ch, i = _consume_escape(s, i + 1)
                out.append(ch)
            continue
        out.append(c)
        i += 1


def _bad_url_rest(s, i):
    """(end of the text, next index) of the remnants of a bad url (4.3.14): up to a ) that no
    escape holds, or the end."""
    while i < len(s):
        if s[i] == ")":
            return i, i + 1
        if _valid_escape(s, i):
            _ch, i = _consume_escape(s, i + 1)
        else:
            i += 1
    return i, i


def _consume_url(s, i, start):
    """(kind, value, next index) of the url token after url( (4.3.6), kind url or badurl. A bad
    url keeps its text from `start` to its ), escapes decoded, so a strict rule can read it."""
    while s[i:i + 1] in _WS3:
        i += 1
    out = []
    while True:
        c = s[i:i + 1]
        if c == "":
            return "url", "".join(out), i
        if c == ")":
            return "url", "".join(out), i + 1
        if c in _WS3:
            while s[i:i + 1] in _WS3:
                i += 1
            if s[i:i + 1] == ")":
                return "url", "".join(out), i + 1
            if s[i:i + 1] == "":
                return "url", "".join(out), i
            break
        if c in ('"', "'", "(") or _non_printable(c):
            break
        if c == "\\":
            if not _valid_escape(s, i):
                break
            ch, i = _consume_escape(s, i + 1)
            out.append(ch)
            continue
        out.append(c)
        i += 1
    end, i = _bad_url_rest(s, i)
    return "badurl", css_unescape(s[start:end]), i


def _ident_like(s, i):
    """The ident, function, url or bad url token at i (4.3.4). url( with a quote after its white
    space is a function token, and the string follows it."""
    name, i = _consume_name(s, i)
    if ascii_lower(name) == "url" and s[i:i + 1] == "(":
        i += 1
        start = i
        while s[i:i + 1] in _WS3 and s[i + 1:i + 2] in _WS3:
            i += 1
        if s[i:i + 1] in ('"', "'") or (s[i:i + 1] in _WS3 and s[i + 1:i + 2] in ('"', "'")):
            return ("function", name), i
        kind, value, i = _consume_url(s, i, start)
        return (kind, value), i
    if s[i:i + 1] == "(":
        return ("function", name), i + 1
    return ("ident", name), i


def _consume_numeric(s, i):
    """The number, percentage or dimension token at i (4.3.3, 4.3.13)."""
    start = i
    if s[i:i + 1] in ("+", "-"):
        i += 1
    while _digit(s[i:i + 1]):
        i += 1
    if s[i:i + 1] == "." and _digit(s[i + 1:i + 2]):
        i += 2
        while _digit(s[i:i + 1]):
            i += 1
    if s[i:i + 1] in ("e", "E"):
        j = i + 1
        if s[j:j + 1] in ("+", "-"):
            j += 1
        if _digit(s[j:j + 1]):
            i = j + 1
            while _digit(s[i:i + 1]):
                i += 1
    num = s[start:i]
    if _starts_ident(s, i):
        unit, i = _consume_name(s, i)
        return ("dimension", num + unit), i
    if s[i:i + 1] == "%":
        return ("percentage", num + "%"), i + 1
    return ("number", num), i


def css_tokens(text):
    """The tokens of a CSS text (CSS Syntax 3, section 4) as (kind, value), comments dropped and
    escapes decoded. Kinds: ws, string, badstring, url, badurl, hash, at, function, ident, number,
    percentage, dimension, cdo, cdc, delim, and each of ( ) [ ] { } , : ; as itself."""
    s = _css_pre(text)
    out = []
    i, n = 0, len(s)
    while i < n:
        c = s[i]
        if c == "/" and s[i + 1:i + 2] == "*":
            j = s.find("*/", i + 2)
            i = n if j < 0 else j + 2
        elif c in _WS3:
            j = i
            while s[j:j + 1] in _WS3:
                j += 1
            out.append(("ws", s[i:j]))
            i = j
        elif c in ('"', "'"):
            value, i, bad = _consume_string(s, i + 1, c)
            out.append(("badstring" if bad else "string", value))
        elif c == "#" and (_ident_char(s[i + 1:i + 2]) or _valid_escape(s, i + 1)):
            value, i = _consume_name(s, i + 1)
            out.append(("hash", value))
        elif c in ("(", ")", "[", "]", "{", "}", ",", ":", ";"):
            out.append((c, c))
            i += 1
        elif _starts_number(s, i):
            tok, i = _consume_numeric(s, i)
            out.append(tok)
        elif s.startswith("-->", i):
            out.append(("cdc", "-->"))
            i += 3
        elif s.startswith("<!--", i):
            out.append(("cdo", "<!--"))
            i += 4
        elif c == "@" and _starts_ident(s, i + 1):
            value, i = _consume_name(s, i + 1)
            out.append(("at", value))
        elif _starts_ident(s, i):
            tok, i = _ident_like(s, i)
            out.append(tok)
        else:
            out.append(("delim", c))
            i += 1
    return out


URL_FUNCS_46 = ("url", "src")
IMAGE_SET_FUNCS_46 = ("image-set", "-webkit-image-set", "image")


def css_reads(text):
    """What a browser may import or fetch from a CSS text, escapes decoded: ("at", name) for each
    at-rule, its name lowered A to Z, and ("url", value) for each url token (a bad url too), the
    string that opens url( or src(, and each string inside image-set(, -webkit-image-set( or
    image(. An @property followed by a name also gives ("property", name), the name decoded and
    in its own case (a custom property name is case-sensitive)."""
    toks = [t for t in css_tokens(text) if t[0] != "ws"]
    out = []
    stack = []
    for k, (kind, value) in enumerate(toks):
        if kind == "at":
            out.append(("at", ascii_lower(value)))
            if ascii_lower(value) == "property" and toks[k + 1:k + 2] \
                    and toks[k + 1][0] == "ident":
                out.append(("property", toks[k + 1][1]))
        elif kind in ("url", "badurl"):
            out.append(("url", value))
        elif kind in ("string", "badstring") and stack and stack[-1] in IMAGE_SET_FUNCS_46:
            out.append(("url", value))
        elif kind == "function" and ascii_lower(value) in URL_FUNCS_46 \
                and toks[k + 1:k + 2] and toks[k + 1][0] in ("string", "badstring"):
            out.append(("url", toks[k + 1][1]))
        if kind == "function":
            stack.append(ascii_lower(value))
        elif kind in ("(", "[", "{"):
            stack.append("")
        elif kind in (")", "]", "}") and stack:
            stack.pop()
    return out


# ---------------- rule 1: loads nothing

SCHEME_RE = re.compile(r"[A-Za-z][A-Za-z0-9+.\-]*:")
NETPATH_RE = re.compile(r"[/\\]{2}")
LEAD_STRIP = re.compile(r"^[\x00-\x20\x7f\s]+")
TAB_NL = re.compile(r"[\t\n\r]")
URL_OPEN = re.compile(r"url\(", re.I)
STARTER_ATTRS_46 = ("src", "srcset", "srcdoc", "poster", "background", "action", "formaction",
                    "ping")
STARTER_TAGS_46 = ("iframe", "frame", "object", "embed", "portal", "base")
# attributes whose value a browser loads, sends to or opens as one url (rule 1, every page)
PAGE_URL_ATTRS_46 = ("src", "href", "xlink:href", "poster", "background", "data", "action",
                     "formaction")
# attributes whose value holds a list of urls: srcset candidates and ping targets, split at white
# space and commas (a stricter split than a browser's, so no piece hides behind another)
PAGE_URL_LISTS_46 = ("srcset", "ping")
LIST_SPLIT = re.compile(r"[\s,]+")
REFRESH_HEAD = re.compile(r"[\s\d.]*[;,]?\s*(?:url\s*=\s*)?['\"]?", re.I)
SMIL_VALUE_ATTRS_46 = ("to", "from", "by")


def refresh_target(content):
    """The url a meta refresh opens, as the HTML standard reads its content: what follows the
    time, an optional ; or , an optional url= and an opening quote."""
    return content[REFRESH_HEAD.match(content).end():]


def smil_sets(rec):
    """(attribute, values) of an element that animates an attribute (SMIL set or animate): the
    name after the last colon of its attributeName, trimmed and lowered A to Z (so xlink:href is
    href), and each of to, from, by and every ;-part of values that is not empty; (None, []) for
    any other element."""
    name = attr_of(rec, "attributename")
    if name is None:
        return None, []
    local = ascii_lower(name.strip(CSS_WS)).rsplit(":", 1)[-1]
    vals = [attr_of(rec, k) for k in SMIL_VALUE_ATTRS_46 if attr_of(rec, k) is not None]
    if attr_of(rec, "values") is not None:
        vals += attr_of(rec, "values").split(";")
    return local, [v for v in vals if v.strip(CSS_WS)]


def url_norm(value):
    """A url as the URL parser reads it: every tab, line feed and carriage return removed, wherever
    it stands (so mai&#10;lto: is mailto: and /&#9;/host is //host), then the leading white space
    and ASCII control characters stripped."""
    return LEAD_STRIP.sub("", TAB_NL.sub("", value))


def bad_target(value):
    """A url value that, read as the URL parser reads it, starts with a scheme or with two
    characters that are each a slash or a backslash (a special url reads a backslash as a slash)."""
    v = url_norm(value)
    return SCHEME_RE.match(v) is not None or NETPATH_RE.match(v) is not None


def url_args(text):
    """The argument of every url( in the text, with every quote and white space character removed
    (the strict reading of "quotes and whitespace stripped")."""
    out = []
    for m in URL_OPEN.finditer(text):
        end = text.find(")", m.end())
        raw = text[m.end():end if end >= 0 else len(text)]
        out.append(re.sub(r"[\s'\"]+", "", raw))
    return out


def css_reads_faults_46(sc, f, starter):
    """Rules 1, 2 and 4 on the CSS as a browser decodes it: the text of every style element and
    every attribute value (a style attribute, or an SVG presentation attribute such as fill) read
    as CSS tokens, so no escape (@\\69mport, u\\72l(, @font-f\\61 ce, https\\3a //, @prop\\65 rty)
    and no string that image-set( loads hides an import, a url, a font face or an @property rule
    that names a token from the literal scan."""
    chunks = [s["text"] for s in sc.styles] + [v for rec in sc.tags for _, v in rec["attrs"]]
    for chunk in chunks:
        for kind, val in css_reads(chunk):
            if kind == "at" and val == "import":
                f.add("loads", "a style holds an @import, escapes decoded")
            elif kind == "at" and val == "font-face":
                f.add("fonts", "a style holds an @font-face, escapes decoded")
            elif kind == "property" and val in TOKEN_NAMES:
                f.add("tokens", "an @property rule registers %s, so its value can resolve to "
                      "another color than the two blocks give (escapes decoded)" % val)
            elif kind == "url" and bad_target(val):
                f.add("loads", "a style loads %r, which starts with a scheme or two slashes "
                      "(escapes decoded)" % val[:30])
            elif kind == "url" and starter and not url_norm(val).startswith("#"):
                f.add("loads", "the starter's CSS loads %r, which does not start with # "
                      "(escapes decoded)" % val[:30])


def loads_faults_46(sc, text, f, starter):
    low = text.lower()
    for sub, what in (("://", "the substring ://"), ("<link", "a <link"),
                      ("@import", "an @import")):
        if sub in low:
            f.add("loads", "the page holds " + what)
    for rec in sc.tags:
        for k, v in rec["attrs"]:
            if k in PAGE_URL_ATTRS_46 and bad_target(v):
                f.add("loads", "%s %s=%r starts with a scheme or two slashes"
                      % (rec["tag"], k, v[:40]))
            elif k in PAGE_URL_LISTS_46 and any(bad_target(p) for p in LIST_SPLIT.split(v)):
                f.add("loads", "%s %s=%r holds a url that starts with a scheme or two slashes"
                      % (rec["tag"], k, v[:40]))
        if rec["tag"] == "script" and attr_of(rec, "src") is not None:
            f.add("loads", "a script element holds src")
        if rec["tag"] == "meta" and (attr_of(rec, "http-equiv") or "").strip().lower() == "refresh" \
                and bad_target(refresh_target(attr_of(rec, "content") or "")):
            f.add("loads", "a meta refresh opens a url that starts with a scheme or two slashes")
        local, vals = smil_sets(rec)
        if local == "href":
            for v in vals:
                if bad_target(v):
                    f.add("loads", "%s sets href to %r, which starts with a scheme or two slashes"
                          % (rec["tag"], v[:40]))
                elif starter and not url_norm(v).startswith("#"):
                    f.add("loads", "the starter's %s sets href to %r, not a #" % (rec["tag"], v[:30]))
    chunks = [text] + [v for rec in sc.tags for _, v in rec["attrs"]]
    for chunk in chunks:
        for arg in url_args(chunk):
            if bad_target(arg):
                f.add("loads", "url(%s) starts with a scheme or two slashes" % arg[:30])
            elif starter and not arg.startswith("#"):
                f.add("loads", "the starter holds url(%s), which does not start with #"
                      % arg[:30])
    css_reads_faults_46(sc, f, starter)
    if not starter:
        return
    for rec in sc.tags:
        for k, _ in rec["attrs"]:
            if k in STARTER_ATTRS_46:
                f.add("loads", "the starter holds an attribute named %s on %s" % (k, rec["tag"]))
        if rec["tag"] in STARTER_TAGS_46:
            f.add("loads", "the starter holds a %s element" % rec["tag"])
        if rec["tag"] == "meta" and (attr_of(rec, "http-equiv") or "").strip().lower() == "refresh":
            f.add("loads", "the starter holds a meta refresh")
        if rec["tag"] != "a":
            for k in ("href", "xlink:href"):
                v = attr_of(rec, k)
                if v is not None and not v.startswith("#"):
                    f.add("loads", "the starter holds %s=%r on a %s element, not a #"
                          % (k, v[:30], rec["tag"]))


# ---------------- rule 2: system fonts only

GENERIC_FAMILIES = {"serif", "sans-serif", "monospace", "cursive", "fantasy", "system-ui",
                    "ui-serif", "ui-sans-serif", "ui-monospace", "ui-rounded", "math", "emoji",
                    "fangsong"}
CSS_WIDE_46 = ("inherit", "initial", "unset", "revert")
SYSTEM_FONTS_46 = ("caption", "icon", "menu", "message-box", "small-caption", "status-bar")
SIZE_TOKENS_46 = ("number", "percentage", "dimension")


def font_value_ok(prop, value):
    """A font-family or font value read as CSS tokens, escapes decoded, a final !important
    dropped: one whole CSS-wide keyword (or, for the font shorthand, one system-font keyword), or
    a list whose last family is one generic family name alone. The last family is what follows
    the last comma, or the whole value when it holds none, so `Arial serif` (one family named
    "Arial serif") and `Acme\\, serif` fail; with no comma, the shorthand's generic name must
    follow its size (a number, percentage or dimension: `font: 12px serif`)."""
    toks = [t for t in css_tokens(value) if t[0] != "ws"]
    if len(toks) >= 2 and toks[-2] == ("delim", "!") and toks[-1][0] == "ident" \
            and ascii_lower(toks[-1][1]) == "important":
        toks = toks[:-2]
    if len(toks) == 1 and toks[0][0] == "ident":
        word = ascii_lower(toks[0][1])
        if word in CSS_WIDE_46 or (prop == "font" and word in SYSTEM_FONTS_46):
            return True
    commas = [k for k, t in enumerate(toks) if t[0] == ","]
    tail = toks[commas[-1] + 1:] if commas else toks
    if not tail or tail[-1][0] != "ident" or ascii_lower(tail[-1][1]) not in GENERIC_FAMILIES:
        return False
    if prop == "font-family" or commas:
        return len(tail) == 1
    return len(tail) >= 2 and tail[-2][0] in SIZE_TOKENS_46


def fonts_faults_46(sheets, attrs, f):
    for kind, group in (("style element", sheets), ("style attribute", attrs)):
        for items in group:
            for _path, name, value in css_decls(items):
                prop = ascii_lower(name)
                if prop in ("font-family", "font") and not font_value_ok(prop, value):
                    f.add("fonts", "a %s declares %s: %s, whose last family is not one generic "
                          "family name" % (kind, prop, value[:50]))


def font_attr_faults_46(sc, f):
    """Rule 2 outside style text: a font-family attribute on any element (an SVG presentation
    attribute) and the face of a font element (HTML's hint for font-family) pass as a font-family
    value, each value that an animation element sets on font-family or font passes as a value of
    that property, and no font-face element (an SVG font face) stands anywhere."""
    for rec in sc.tags:
        vals = [("font-family", v) for k, v in rec["attrs"] if k == "font-family"]
        if rec["tag"] == "font":
            vals += [("face", v) for k, v in rec["attrs"] if k == "face"]
        local, sets = smil_sets(rec)
        for what, v in vals:
            if not font_value_ok("font-family", v):
                f.add("fonts", "%s %s %r has no generic family last" % (rec["tag"], what, v[:40]))
        if local in ("font-family", "font"):
            for v in sets:
                if not font_value_ok(local, v):
                    f.add("fonts", "%s sets %s to %r, with no generic family last"
                          % (rec["tag"], local, v[:40]))
        if rec["tag"] == "font-face":
            f.add("fonts", "the page holds a font-face element")


# ---------------- rule 4: the eight color tokens, once in :root and once in the dark :root

TOKEN_NAMES = ["--dash-%s-%s" % (c, k) for c in COLORS for k in ("fg", "bg")]
HEX6 = re.compile(r"#[0-9A-Fa-f]{6}")
DARK_QUERY_46 = [("(", "("), ("ident", "prefers-color-scheme"), (":", ":"), ("ident", "dark"),
                 (")", ")")]


def is_dark_media(head):
    """The head is @media with the prelude (prefers-color-scheme: dark) as CSS tokens: escapes
    decoded, names compared in ASCII case only, white space between tokens ignored, so
    `prefers-color- scheme`, `darK` (a Kelvin sign) and `@media (` (a no-break space,
    which an ident holds) all fail."""
    toks = [(k, ascii_lower(v)) for k, v in css_tokens(head) if k != "ws"]
    return toks[:1] == [("at", "media")] and toks[1:] == DARK_QUERY_46


STYLE_OFF_ATTRS_46 = ("media", "title", "disabled")


def style_applied(style):
    """A style element whose sheet a browser surely applies to the page as it opens (a strict
    reading): no media attribute (a query can turn the sheet off), no title (a title can make it
    an alternate sheet) and no disabled attribute, a type that is absent, empty or text/css in
    ASCII case, and no template (inert, even when written <template/>), math (a MathML style is no
    style sheet) or noscript element (raw text while scripts run) around it."""
    if any(attr_of(style, k) is not None for k in STYLE_OFF_ATTRS_46):
        return False
    kind = attr_of(style, "type")
    if kind is not None and ascii_lower(kind) not in ("", "text/css"):
        return False
    return not style.get("inert", False)


def token_blocks(sheets, attrs, applied=None):
    """(light, dark, elsewhere): the values of each token name per block, and every declaration of a
    token name that sits outside both blocks. `applied` tells, per sheet, whether a browser applies
    it (style_applied); a token in a sheet it does not apply counts as declared elsewhere."""
    light, dark, elsewhere = {}, {}, []
    for k, items in enumerate(sheets):
        for path, name, value in css_decls(items):
            if name not in TOKEN_NAMES:
                continue
            if applied is not None and not applied[k]:
                elsewhere.append((name, "a style element a browser does not apply"))
            elif path == (":root",):
                light.setdefault(name, []).append(value)
            elif len(path) == 2 and is_dark_media(path[0]) and path[1] == ":root":
                dark.setdefault(name, []).append(value)
            else:
                elsewhere.append((name, " > ".join(path) if path else "the top level"))
    for items in attrs:
        for _path, name, _value in css_decls(items):
            if name in TOKEN_NAMES:
                elsewhere.append((name, "a style attribute"))
    return light, dark, elsewhere


def tokens_faults_46(sheets, attrs, f, applied=None):
    light, dark, elsewhere = token_blocks(sheets, attrs, applied)
    for label, block in (("light", light), ("dark", dark)):
        for name in TOKEN_NAMES:
            vals = block.get(name, [])
            if len(vals) != 1:
                f.add("tokens", "%s is declared %d times in the %s block, not once"
                      % (name, len(vals), label))
            elif HEX6.fullmatch(vals[0]) is None:
                f.add("tokens", "%s in the %s block is %r, not # and six hex digits"
                      % (name, label, vals[0][:20]))
    for name, where in elsewhere:
        f.add("tokens", "%s is declared in %s, outside the two blocks" % (name, where))
    return light, dark


# ---------------- rule 5: contrast, from WCAG's own definition, unrounded

def channel(v):
    c = v / 255
    return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4


def luminance(color):
    r, g, b = (int(color[i:i + 2], 16) for i in (1, 3, 5))
    return 0.2126 * channel(r) + 0.7152 * channel(g) + 0.0722 * channel(b)


def contrast_ratio(a, b):
    la, lb = luminance(a), luminance(b)
    return (max(la, lb) + 0.05) / (min(la, lb) + 0.05)


def pair_of(block, color):
    """(fg, bg) of a color in one block when both are declared once as six hex digits."""
    fg = block.get("--dash-%s-fg" % color, [])
    bg = block.get("--dash-%s-bg" % color, [])
    if len(fg) == 1 and len(bg) == 1 and HEX6.fullmatch(fg[0]) and HEX6.fullmatch(bg[0]):
        return fg[0], bg[0]
    return None


def contrast_faults_46(light, dark, f):
    for label, block in (("light", light), ("dark", dark)):
        for color in COLORS:
            pair = pair_of(block, color)
            if pair is None:
                continue
            ratio = contrast_ratio(*pair)
            if ratio < 4.5:
                f.add("contrast", "the %s pair in the %s block (%s on %s) has ratio %.4f, "
                      "below 4.5" % (color, label, pair[0], pair[1], ratio))


# ---------------- the verdict of rules 1 to 5 on one page

def verdict_46(page, starter=False, literals=()):
    """Faults of one page (bytes). `starter` adds the extra rules that only the starter holds.
    `literals` names the paths of this run (R, S, T) that the page must not hold."""
    f = Faults()
    try:
        text = page.decode("utf-8")
    except UnicodeDecodeError:
        f.add("utf8", "the page does not decode as UTF-8")
        return f
    sc = scan_page(page)
    loads_faults_46(sc, text, f, starter)
    if "@font-face" in text.lower():
        f.add("fonts", "the page holds @font-face")
    font_attr_faults_46(sc, f)
    for hit in machine_path_hits(text, path_literals(literals), starter):
        f.add("path", "the page " + hit)
    try:
        sheets, attrs = css_sources(sc)
    except CssError as e:
        f.add("css", "a stylesheet cannot be bracketed: %s" % e)
        return f
    fonts_faults_46(sheets, attrs, f)
    light, dark = tokens_faults_46(sheets, attrs, f, [style_applied(s) for s in sc.styles])
    contrast_faults_46(light, dark, f)
    return f


# ---------------- rule 6: the agnostic check over a tree of three files

AGN_STARTER = "skills/pipeline/templates/build-dashboard.html"
AGN_DASH = "skills/pipeline/scripts/dashboard.py"
AGN_PAGE = "docs/design/build-dashboard.html"
AGN_WORDS = ("zorblat", "quuxnet")
SEED_LINE = b"\n<!-- zorblat -->\n"
_agn_n = [0]


def agnostic_run(S, T, starter, dash_bytes, page):
    """Run agnostic_check.py of S (under -I) over a temp tree of three files, with a deny file
    of invented words kept in T outside the tree. Returns the record {rc, out, err} as text."""
    _agn_n[0] += 1
    base = os.path.join(T, "agn%d" % _agn_n[0])
    tree = os.path.join(base, "tree")
    write_bytes(os.path.join(tree, AGN_STARTER), starter)
    write_bytes(os.path.join(tree, AGN_DASH), dash_bytes)
    write_bytes(os.path.join(tree, AGN_PAGE), page)
    deny = os.path.join(base, "deny.txt")
    write_bytes(deny, ("\n".join(AGN_WORDS) + "\n").encode("ascii"))
    rc, out, err = run_cmd([sys.executable, "-I", os.path.join(S, "agnostic_check.py"),
                            "--root", tree, "--deny", deny], T)
    return {"rc": rc, "out": out.decode("utf-8", "replace"), "err": err.decode("utf-8", "replace")}


def parse_agn(rec):
    """The one JSON object of a run record's output, or None."""
    try:
        doc = json.loads(rec["out"])
    except (ValueError, TypeError):
        return None
    return doc if isinstance(doc, dict) else None


def hit_names(hits):
    """file:line of each hit of an agnostic run, for a message (the matched text stays out)."""
    out = []
    for h in hits:
        if isinstance(h, dict):
            out.append("%s:%s" % (h.get("file"), h.get("line")))
        else:
            out.append(repr(h)[:30])
    return ", ".join(out)


def verdict_46_agnostic(rec, f):
    """Rule 6 on one run record: exit 0, ok, exit 0, three files scanned, both words loaded, no hit."""
    rc = rec.get("rc")
    if rc != 0 or type(rc) is not int:
        f.add("agnostic", "agnostic_check.py exited %r, not 0" % (rc,))
    doc = parse_agn(rec)
    if doc is None:
        f.add("agnostic", "its output is not one JSON object")
        return
    for key, want in (("ok", True), ("exit", 0), ("files_scanned", 3), ("entries", 2)):
        if doc.get(key) != want or type(doc.get(key)) is not type(want):
            f.add("agnostic", "%s is %r, not %r" % (key, doc.get(key), want))
    hits = doc.get("hits")
    if not isinstance(hits, list):
        f.add("agnostic", "hits is %r, not a list" % (hits,))
    elif hits:
        f.add("agnostic", "hits holds %s, not none" % hit_names(hits))


def line_of(text, word):
    """The 1-based line that holds the word, counted as agnostic_check counts (universal newlines)."""
    lines = text.replace("\r\n", "\n").replace("\r", "\n").split("\n")
    hits = [n for n, line in enumerate(lines, 1) if word in line.lower()]
    need(len(hits) == 1, "the seeded starter must hold %r on exactly one line, not %d"
         % (word, len(hits)))
    return hits[0]


def verdict_46_seeded(rec, seeded, f, rel=AGN_STARTER):
    """The run over a tree where one file (the starter, unless `rel` says otherwise) holds the word
    zorblat: exit 1, three files scanned, and one hit that names that file's path, the word and its
    line."""
    rc = rec.get("rc")
    if rc != 1 or type(rc) is not int:
        f.add("seeded", "agnostic_check.py exited %r, not 1" % (rc,))
    doc = parse_agn(rec)
    if doc is None:
        f.add("seeded", "its output is not one JSON object")
        return
    for key, want in (("ok", False), ("exit", 1), ("files_scanned", 3), ("entries", 2)):
        if doc.get(key) != want or type(doc.get(key)) is not type(want):
            f.add("seeded", "%s is %r, not %r" % (key, doc.get(key), want))
    hits = doc.get("hits")
    if not isinstance(hits, list) or len(hits) != 1 or not isinstance(hits[0], dict):
        f.add("seeded", "hits is %r, not one hit" % (hits,))
        return
    h = hits[0]
    want_line = line_of(seeded.decode("utf-8"), "zorblat")
    for key, want in (("file", rel), ("entry", "zorblat"), ("line", want_line)):
        if h.get(key) != want or type(h.get(key)) is not type(want):
            f.add("seeded", "the hit holds %s %r, not %r" % (key, h.get(key), want))
    if "zorblat" not in str(h.get("text", "")).lower():
        f.add("seeded", "the hit text does not hold the word")


# ---------------- the whole check on a starter and its corpus

def harness_paths(T, S):
    """The paths of this run that no page may hold: T, S, the two repos and, where the system keeps
    a folder behind a top-level link, the other spelling of each path."""
    out = [T, S, os.path.join(T, "acme"), os.path.join(T, "acme3")]
    lead = os.sep + "private"
    for p in list(out):
        if p.startswith(lead + os.sep):
            alt = p[len(lead):]
            if os.path.realpath(alt) == os.path.realpath(p):
                out.append(alt)
    return out


def unbuilt_S(T):
    """Where build_S puts S in T (the path, before the folder exists)."""
    return os.path.join(T, "plug", "skills", "pipeline", "scripts")


def check_46_starter(T, S, starter, f):
    """Rules 1 to 5 on the starter, as a starter. Faults go into f, each marked as the starter's."""
    for tag, msg in verdict_46(starter, True, harness_paths(T, S)).items:
        f.add(tag, "starter: " + msg)


def check_46_pages(T, S, starter, f):
    """Rules 1 to 5 on each corpus page that the real dashboard.py renders from the starter.
    Returns the four pages."""
    pages = corpus_pages(T, S, starter)
    need([n for n, _ in pages] == CORPUS_NAMES,
         "the corpus does not hold the four pages of C-DASH-45: %s" % [n for n, _ in pages])
    lits = harness_paths(T, S)
    for name, page in pages:
        for tag, msg in verdict_46(page, False, lits).items:
            f.add(tag, "%s page: %s" % (name, msg))
    return pages


def check_46_agnostic(T, S, tree_starter, page, f):
    """Rule 6: the agnostic run over a tree of `tree_starter`, the real dashboard.py of S and a
    filled page. Faults go into f; returns the run record."""
    rec = agnostic_run(S, T, tree_starter, read_bytes(os.path.join(S, "dashboard.py")), page)
    sub = Faults()
    verdict_46_agnostic(rec, sub)
    for tag, msg in sub.items:
        f.add(tag, "agnostic run: " + msg)
    return rec


def check_46(T, S, starter, tree_starter=None):
    """C-DASH-46 on a starter, on each of the four corpus pages rendered from it, and on the
    agnostic run over the starter, the real dashboard.py and the first page. `tree_starter` puts
    another starter into the agnostic tree only."""
    f = Faults()
    check_46_starter(T, S, starter, f)
    pages = check_46_pages(T, S, starter, f)
    check_46_agnostic(T, S, starter if tree_starter is None else tree_starter, pages[0][1], f)
    return f


def need_in(f, tag, needle, what):
    """A fault of this tag must name the seeded change (so the red comes from the change)."""
    need(any(t == tag and needle in m for t, m in f.items),
         "%s: no %s fault names %r (%s)" % (what, tag, needle, f.text()))


def bo_46(tmp_path, mutate, tag, needle, what):
    """A seeded variant of the starter must turn the same check red, and only through its rule."""
    st = starter_bytes()
    expect_clean(verdict_46(st, True), "the starter before the seeded change")
    mutated = mutate(st)
    need(mutated != st, "the seeded change did not alter the starter")
    T = make_T(tmp_path)
    S = build_S(T)
    f = check_46(T, S, mutated)
    expect_only(f, tag, "the starter with " + what)
    need_in(f, tag, needle, "the starter with " + what)


# ---------------- the seeded variants (each works on any starter, whatever its own layout)

LINK_TAG = b'<link rel="icon" href="favicon.ico">\n'
DARK_START = re.compile(rb"@media\s*\(\s*prefers-color-scheme\s*:\s*dark\s*\)", re.I)


def add_link(st):
    """B_o 1: a link element added to the head (or before the body)."""
    for pat in (rb"</head\s*>", rb"<body\b"):
        m = re.search(pat, st, re.I)
        if m:
            return st[:m.start()] + LINK_TAG + st[m.start():]
    need(False, "the starter holds neither a head end tag nor a body to place a link before")


def set_pair_46(page, color, block, fg, bg):
    """A page (bytes) whose pair of one color in one block ("light" or "dark") holds new values.
    The light block comes before the dark @media block, as in the skeleton."""
    m = DARK_START.search(page)
    need(m is not None, "the page holds no @media block for prefers-color-scheme: dark")
    head, tail = page[:m.end()], page[m.end():]
    part = head if block == "light" else tail
    for kind, value in (("fg", fg), ("bg", bg)):
        name = ("--dash-%s-%s" % (color, kind)).encode("ascii")
        pat = re.compile(rb"(" + name + rb"\s*:\s*)#[0-9A-Fa-f]{6}")
        need(pat.search(part) is not None, "the %s block holds no %s value" % (block, name.decode()))
        part = pat.sub(lambda mm: mm.group(1) + value.encode("ascii"), part, count=1)
    return part + tail if block == "light" else head + part


def dark_grey_pair(st):
    """B_o 2: the dark grey pair set to #8a8940 on #1f1f1f (ratio 4.4998)."""
    return set_pair_46(st, "grey", "dark", "#8a8940", "#1f1f1f")


def add_seed_word(st):
    """B_o 3: a comment that holds an invented denied word, on a line of its own."""
    return st + SEED_LINE


LEAK_PATTERN = r'("text"\s*:\s*")([^"\\]*)(")'
LEAK_WRAPPER = r'''import os, re, subprocess, sys
here = os.path.dirname(os.path.abspath(__file__))
rc = subprocess.call([sys.executable, "-I", os.path.join(here, "dashboard_real.py")] + sys.argv[1:])
if rc != 0:
    sys.exit(rc)
args = sys.argv[1:]
repo = args[args.index("--repo") + 1]
page = os.path.join(repo, args[args.index("--page") + 1])
with open(page, "rb") as fh:
    data = fh.read().decode("utf-8")
done = [0]
def add(m):
    done[0] += 1
    return m.group(1) + m.group(2) + " " + repo + m.group(3)
data = re.sub(@PATTERN@, add, data)
if not done[0]:
    sys.exit(3)
with open(page, "wb") as fh:
    fh.write(data.encode("utf-8"))
'''.replace("@PATTERN@", repr(LEAK_PATTERN))


def leak_text(page, repo):
    """B_o 4 in process: the repo's path appended to every chip text of a page's data block."""
    done = [0]

    def add(m):
        done[0] += 1
        return m.group(1) + m.group(2) + " " + repo + m.group(3)
    out = re.sub(LEAK_PATTERN, add, page.decode("utf-8"))
    need(done[0] > 0, "the page holds no chip text to append a path to")
    return out.encode("utf-8")


def leak_dashboard(S):
    """B_o 4: dashboard.py of S becomes a wrapper. The real script runs as dashboard_real.py; then
    each chip text of the page it wrote gets the repo's absolute path appended."""
    real = os.path.join(S, "dashboard.py")
    need(os.path.isfile(real), "dashboard.py does not exist in S")
    os.rename(real, os.path.join(S, "dashboard_real.py"))
    write_bytes(real, LEAK_WRAPPER.encode("utf-8"))


# ---------------- a pinned agnostic_check.py alone, for the tests that need no starter

STUB_DASH = b"# a stand-in for dashboard.py in the tests that run without it\n"


def mini_S(T):
    """A scripts folder that holds only the pinned agnostic_check.py (a copy in T)."""
    src = os.path.join(HERE, "agnostic_check.py")
    need(os.path.isfile(src), "agnostic_check.py is missing from skills/pipeline/scripts")
    need(sha(read_bytes(src)) == PINS["agnostic_check.py"],
         "pinned script agnostic_check.py does not hash to its pin")
    S = os.path.join(T, "mini", "skills", "pipeline", "scripts")
    write_bytes(os.path.join(S, "agnostic_check.py"), read_bytes(src))
    return S


def nul_starter(st):
    """A starter that holds a NUL byte inside a comment near its top (agnostic_check skips it)."""
    return apply_edits(st, [{"find": "<!doctype html>\n",
                             "replace": "<!doctype html>\n<!-- \u0000 -->\n"}])


# ---------------- the known-bad cases of C-DASH-46

def bf_46(letter, tag, tmp_path):
    """One known-bad case: its edit of the skeleton (or its stored run record) must fail with its
    one tag. Pages are checked as the starter, except a rendered page (case n)."""
    case = fixture_case(46, letter)
    need(case.get("expect") == tag, "fixture case %s and its test disagree on the tag" % letter)
    what = "case %s (%s)" % (letter, case["name"])
    if case.get("runs"):
        rec = load_runs(46, case["runs"])[letter]
        f = Faults()
        verdict_46_agnostic(rec, f)
        expect_only(f, tag, what)
        return
    T = make_T(tmp_path)
    kind = case.get("as")
    need(kind in ("starter", "page"), "fixture case %s names no kind of page" % letter)
    R = os.path.join(T, "acme")
    S = unbuilt_S(T)
    page = apply_edits(skeleton(), case.get("edits", []), {"R": R})
    lits = [R, S, T] if kind == "page" else ()
    expect_only(verdict_46(page, kind == "starter", lits), tag, what)


# ---------------- C-DASH-46: tables of look-alikes (hermetic: the skeleton stands in for the starter)
# A row is (name, edits). The edits change the skeleton page, which meets all four claims.

def e_css(css):
    """An edit that puts CSS text at the end of the skeleton's style element."""
    return [{"find": "</style>", "replace": css + "\n</style>"}]


def e_body(markup):
    """An edit that puts markup on a line after the skeleton's h1."""
    return [{"find": "<h1>Build dashboard</h1>\n",
             "replace": "<h1>Build dashboard</h1>\n" + markup + "\n"}]


def e_chip(text):
    """An edit that gives the skeleton's empty table body one row with one chip that holds text."""
    row = ('<tbody id="slug-rows"><tr><th scope="row">acme-one</th><td><span class="chip" '
           'data-status="green">%s</span></td></tr></tbody>' % html.escape(text, quote=False))
    return [{"find": '<tbody id="slug-rows"></tbody>', "replace": row}]


def e_swap(find, replace):
    return [{"find": find, "replace": replace}]


STYLE_OPEN_46 = "<style>\n:root {"


def e_style_in(start, end):
    """An edit that puts the skeleton's one style element (the token blocks) inside other markup."""
    return [{"find": STYLE_OPEN_46, "replace": start + STYLE_OPEN_46},
            {"find": "</style>\n</head>", "replace": "</style>" + end + "\n</head>"}]


def judged_46(edits, starter, literals=()):
    return verdict_46(apply_edits(skeleton(), edits), starter, literals)


def rows_gave_46(rows, starter, tags, literals=()):
    """The rows whose verdict gives other tags than `tags` ([] means no fault at all), each with
    what it gave."""
    bad = []
    for name, edits in rows:
        f = judged_46(edits, starter, literals)
        if f.tags != sorted(tags):
            bad.append("%s -> %s" % (name, f.text()[:160]))
    return bad


def who_46(starter):
    return "the starter" if starter else "a rendered page"


LOADS_BAD_46 = [
    ("a link to an https address", e_body('<a href="https://acme.example/">docs</a>')),
    ("a mailto link", e_body('<a href="mailto:ops@acme.example">mail</a>')),
    ("a scheme in capitals", e_body('<a href="HTTP:acme.example">docs</a>')),
    ("a scheme behind control characters",
     e_body('<a href="\x01\t javascript:go()">docs</a>')),
    ("a scheme with a named colon", e_body('<a href="javascript&colon;go()">docs</a>')),
    ("a data address", e_body('<a href="data:text/plain,hi">docs</a>')),
    ("a network path", e_body('<a href="//acme.example/x">docs</a>')),
    ("two backslashes", e_body('<a href="\\\\acme.example/x">docs</a>')),
    ("a slash and a backslash", e_body('<a href="/\\acme.example/x">docs</a>')),
    ("a backslash and a slash", e_body('<a href="\\/acme.example/x">docs</a>')),
    ("a script element with src", e_body('<script src="x.js"></script>')),
    ("an import rule", e_css('@import "base.css";')),
    ("an import rule in capitals", e_css("@IMPORT url(base.css);")),
    ("a link element", e_body('<link rel="icon" href="favicon.ico">')),
    ("a link element in capitals", e_body('<LINK REL="icon">')),
    ("a url with two slashes", e_css(".x { background: url(//acme.example/x.png); }")),
    ("a url with a scheme behind a space", e_css(".x { background: url(' https:x'); }")),
    ("a url with a data scheme", e_css(".x { background: URL(data:image/png;base64,AAAA); }")),
    ("a url in a style attribute",
     e_body('<p style="background:url(//acme.example/x.png)">x</p>')),
    ("a url in a style attribute, written with character references",
     e_body('<p style="background:url(&#47;&#47;acme.example/x.png)">x</p>')),
    ("a colon and two slashes in an html comment", e_body("<!-- see a://b -->")),
    ("a colon and two slashes in a css comment", e_css("/* a://b */")),
    ("a colon and two slashes in a script string", e_body('<script>var u = "a://b";</script>')),
    # escapes, which a browser decodes before it reads a name or a url (checked once against a
    # CSS parser outside these tests, never at test time)
    ("an import rule with an escaped letter", e_css('@\\69mport "base.css";')),
    ("an import rule in capitals with an escaped letter", e_css("@\\49MPORT url(base.css);")),
    ("a url whose name holds an escape", e_css(".x { background: u\\72l(//acme.example/x.png); }")),
    ("a url whose name holds an escape and its space, in capitals",
     e_css(".x { background: U\\52 L(//acme.example/x.png); }")),
    ("a url whose scheme colon is an escape",
     e_css(".x { background: url(https\\3a//acme.example/x.png); }")),
    ("a url string whose two slashes are escapes",
     e_css('.x { background: url("\\2f\\2f acme.example/x.png"); }')),
    ("a style attribute url whose name holds an escape",
     e_body('<p style="background:u\\72l(//acme.example/x.png)">x</p>')),
    ("an image-set string with two slashes",
     e_css('.x { background-image: image-set("//acme.example/x.png" 1x); }')),
    ("a prefixed image-set string with two slashes",
     e_css('.x { background-image: -webkit-image-set("//acme.example/x.png" 1x); }')),
    ("a src string with two slashes", e_css('.x { background-image: src("//acme.example/x.png"); }')),
    ("a url string with a slash and an escaped backslash",
     e_css('.x { background: url("/\\\\acme.example/x.png"); }')),
    # a browser reads \ac here as one escape (U+00AC, then "me.example"), so in a rendered page
    # only the literal scan of the raw text flags this row; it keeps that scan from going back to
    # two slashes alone
    ("a url with a slash and a backslash", e_css(".x { background: url(/\\acme.example/x.png); }")),
    ("a tab between two slashes", e_body('<a href="/&#9;/acme.example/">docs</a>')),
    ("a line feed inside a scheme", e_body('<a href="mai&#10;lto:ops@acme.example">mail</a>')),
    # the word @import anywhere fails, as :// and <link do: no CSS reading of the page sees this one
    ("an import word in a script string", e_body('<script>var s = "@import \'x.css\'";</script>')),
    # every page: each attribute a browser loads, sends to or opens as a url, each piece of a url
    # list, the url of a meta refresh, and each value an animation sets on href
    ("an img src with two slashes", e_body('<img src="//acme.example/x.png">')),
    ("an xlink:href with two slashes",
     e_body('<svg><image xlink:href="//acme.example/x.png"/></svg>')),
    ("a srcset with two slashes", e_body('<img srcset="//acme.example/a.png 2x">')),
    ("a second srcset candidate with two slashes",
     e_body('<img srcset="a.png 1x, //acme.example/b.png 2x">')),
    ("a srcset candidate right after a comma",
     e_body('<img srcset="a.png 1x,//acme.example/b.png 2x">')),
    ("a poster with two slashes", e_body('<video poster="//acme.example/p.png"></video>')),
    ("a background with two slashes", e_body('<table background="//acme.example/b.png"></table>')),
    ("a ping with two slashes", e_body('<a href="#top" ping="//acme.example/log">x</a>')),
    ("a second ping target with two slashes",
     e_body('<a href="#top" ping="log //acme.example/log">x</a>')),
    ("an object whose data starts with two slashes",
     e_body('<object data="//acme.example/x.svg"></object>')),
    ("a form action with two slashes", e_body('<form action="//acme.example/send"></form>')),
    ("a formaction with a scheme", e_body('<button formaction="https:acme.example/send">x</button>')),
    ("a meta refresh to two slashes",
     e_body('<meta http-equiv="refresh" content="0;url=//acme.example/">')),
    ("a meta refresh to a quoted scheme",
     e_body('<meta http-equiv="Refresh" content="5; URL=\'https:acme.example\'">')),
    ("a meta refresh to two slashes after a space alone",
     e_body('<meta http-equiv="refresh" content="0 //acme.example/">')),
    ("an animation that sets href to two slashes",
     e_body('<svg><image><set attributeName="href" to="//acme.example/x.png"/></image></svg>')),
    ("an animation whose values hold two slashes",
     e_body('<svg><image><animate attributeName="href" values="#a; //acme.example/x.png"/>'
            '</image></svg>')),
    ("an animation from two slashes",
     e_body('<svg><image><animate attributeName="href" from="//acme.example/x.png" to="#a"/>'
            '</image></svg>')),
    ("an animation by two slashes (the strict reading)",
     e_body('<svg><image><animate attributeName="href" by="//acme.example/x.png"/>'
            '</image></svg>')),
    ("an animation of xlink:href to a scheme",
     e_body('<svg><a><set attributeName="xlink:href" to="https:acme.example"/>x</a></svg>')),
    ("an animation name in capitals with spaces (the strict reading)",
     e_body('<svg><image><set attributeName=" HREF " to="//acme.example/x.png"/></image></svg>')),
]

# rules that only the starter must meet: a rendered page passes them
LOADS_STARTER_ONLY_46 = [
    ("an img element with src", e_body('<img src="logo.png">')),
    ("srcset", e_body('<img srcset="a.png 2x">')),
    ("srcdoc", e_body('<p srcdoc="x">y</p>')),
    ("poster", e_body('<video poster="p.png"></video>')),
    ("background", e_body('<table background="b.png"></table>')),
    ("action", e_body('<form action="submit"></form>')),
    ("formaction", e_body('<button formaction="submit">x</button>')),
    ("ping", e_body('<a href="#top" ping="log">x</a>')),
    ("an iframe", e_body("<iframe></iframe>")),
    ("a frame", e_body("<frame>")),
    ("an object", e_body("<object></object>")),
    ("an embed", e_body("<embed>")),
    ("a portal", e_body("<portal></portal>")),
    ("a base", e_body('<base target="_blank">')),
    ("a meta refresh", e_body('<meta http-equiv="REFRESH" content="5">')),
    ("a use element that names a file", e_body('<svg><use href="pictures.svg#flow"/></svg>')),
    ("a use element that names a file, with xlink:href",
     e_body('<svg><use xlink:href="pictures.svg#flow"/></svg>')),
    ("a url that names a file", e_css(".x { background: url(x.png); }")),
    ("an image-set string that names a file",
     e_css('.x { background-image: image-set("x.png" 1x); }')),
    ("a url that names a file, its name escaped", e_css(".x { background: u\\72l(x.png); }")),
    ("an animation that sets href to a file",
     e_body('<svg><use href="#a"><set attributeName="href" to="pictures.svg#b"/></use></svg>')),
    ("a meta refresh to a file", e_body('<meta http-equiv="refresh" content="0;url=next.html">')),
]

LOADS_GOOD_46 = [
    ("a link to a fragment", e_body('<a href="#flow">flow</a>')),
    ("a link to a relative file", e_body('<a href="notes.html">notes</a>')),
    ("a colon after a slash", e_body('<a href="x/y:z">x</a>')),
    ("one leading slash", e_body('<a href="/single/slash">x</a>')),
    ("a space before a fragment", e_body('<a href="  #flow">x</a>')),
    ("a file name that starts like a scheme", e_body('<a href="mailto-notes.html">x</a>')),
    ("a use element that names a fragment", e_body('<svg><use href="#flow"/></svg>')),
    ("a use element that names a fragment, with xlink:href",
     e_body('<svg><use xlink:href="#flow"/></svg>')),
    ("a url that names a fragment, in css", e_css(".x { fill: url(#grad); }")),
    ("a url that names a fragment, in a style attribute",
     e_body('<p style="fill:url(#grad)">x</p>')),
    ("data attributes named like src and href", e_body('<p data-src="x" data-href="//y">z</p>')),
    ("a json script without src",
     e_body('<script type="application/json" id="aside">{}</script>')),
    ("prose about links and imports", e_body("<p>See the link and the import at 12:30.</p>")),
    ("two slashes in a css string", e_css('.x::after { content: "a // b"; }')),
    ("an escape in a css string", e_css('.x::after { content: "\\2014"; }')),
    ("a fragment url whose name holds an escape", e_css(".x { fill: u\\72l(#grad); }")),
    ("an image-set string that names a fragment",
     e_css('.x { background-image: image-set("#grad" 1x); }')),
    ("an animation that sets href to a fragment",
     e_body('<svg><use href="#a"><set attributeName="href" to="#b"/></use></svg>')),
    ("an animation whose values are fragments",
     e_body('<svg><use href="#a"><animate attributeName="href" values="#a; #b;"/></use></svg>')),
    ("an animation of fill whose values name a file",
     e_body('<svg><rect><animate attributeName="fill" values="red;b.png"/></rect></svg>')),
    ("an attribute named data that holds a relative name", e_body('<p data="notes">x</p>')),
]

FONTS_BAD_46 = [
    ("a family list with no generic", e_css('p { font-family: "Acme Sans", Helvetica; }')),
    ("one named family", e_css("p { font-family: Arial; }")),
    ("a generic first and a named family last", e_css("p { font-family: sans-serif, Arial; }")),
    ("a shorthand with a named family", e_css("p { font: 12px Arial; }")),
    ("a shorthand with a line height and a named family",
     e_css('p { font: 12px/1.4 "Acme Mono"; }')),
    ("a font-face rule", e_css("@font-face { font-family: Acme; }")),
    ("a font-face rule in capitals", e_css("@FONT-FACE { font-family: Acme; }")),
    ("a property name in capitals", e_css("p { FONT-FAMILY: Arial; }")),
    ("a style attribute with a named family", e_body('<p style="font-family: Arial">x</p>')),
    ("a style attribute with a shorthand", e_body('<p style="font: 12px Arial">x</p>')),
    ("an important mark after a named family", e_css("p { font-family: Arial !important; }")),
    ("a shorthand with a size only", e_css("p { font: 12px; }")),
    ("a var as the family", e_css("p { font-family: var(--f); }")),
    ("a quoted family name", e_css('p { font-family: "Segoe UI"; }')),
    ("a generic name with a suffix", e_css("p { font-family: sans-serif1; }")),
    ("a quoted generic name", e_css("p { font-family: Arial, 'sans-serif'; }")),
    ("a keyword after a family", e_css("p { font-family: Arial, inherit; }")),
    ("a named family in a media block", e_css("@media print { p { font-family: Arial; } }")),
    ("a named family in an svg style element",
     e_body("<svg><style>text { font-family: Arial; }</style></svg>")),
    ("a named family in an svg style attribute", e_body('<svg style="font-family: Arial"></svg>')),
    # escapes and the last family, read as CSS tokens (checked once against a CSS parser outside
    # these tests)
    ("a font-face rule with an escaped letter", e_css("@font-f\\61 ce { src: local(Acme); }")),
    ("a property name with an escaped letter", e_css("p { font-f\\61mily: Arial; }")),
    ("a shorthand name with an escaped letter and its space", e_css("p { fo\\6e t: 12px Arial; }")),
    ("one family named Arial serif", e_css("p { font-family: Arial serif; }")),
    ("a shorthand whose one family is named Acme serif", e_css("p { font: 12px Acme serif; }")),
    ("an escaped comma inside one family name", e_css("p { font-family: Acme\\, serif; }")),
    ("a no-break space before the generic", e_css("p { font-family: Arial, serif; }")),
    ("a system-font keyword as the family", e_css("p { font-family: caption; }")),
    # outside style text: a presentation attribute, HTML's font face, an animation, an SVG font
    ("a font-family attribute with a named family",
     e_body('<svg viewBox="0 0 10 10"><text font-family="Acme Sans">x</text></svg>')),
    ("a font-family attribute with an escaped comma",
     e_body('<svg><text font-family="Acme\\, serif">x</text></svg>')),
    ("a font element whose face is a named family", e_body('<font face="Acme Sans">x</font>')),
    ("a font-face element", e_body('<svg><font-face font-family="Acme, serif"/></svg>')),
    ("an animation that sets font-family to a named family",
     e_body('<svg><text><set attributeName="font-family" to="Acme"/>x</text></svg>')),
    ("an animation that sets the font shorthand to a named family",
     e_body('<svg><text><set attributeName="font" to="12px Acme"/>x</text></svg>')),
]

FONTS_GOOD_46 = [
    ("a generic in capitals", e_css("p { font-family: Arial, SANS-SERIF; }")),
    ("a shorthand that ends with a generic", e_css("p { font: 12px sans-serif; }")),
    ("a shorthand with a line height", e_css("p { font: 12px/1.4 ui-monospace, monospace; }")),
    ("the keyword inherit", e_css("p { font-family: inherit; }")),
    ("a keyword in the shorthand", e_css("p { font: caption; }")),
    ("an important mark after a generic", e_css("p { font-family: monospace !important; }")),
    ("a space inside the important mark", e_css("p { font-family: serif ! important; }")),
    ("a size and a weight only", e_css("p { font-size: 12px; font-weight: bold; }")),
    ("a style attribute that ends with a generic",
     e_body('<p style="font-family: Acme, serif">x</p>')),
    ("an svg style element that ends with a generic",
     e_body("<svg><style>text { font-family: sans-serif; }</style></svg>")),
    ("a generic name with an escaped letter", e_css("p { font-family: Arial, sans-seri\\66; }")),
    ("a font element whose face ends with a generic", e_body('<font face="Acme, serif">x</font>')),
    ("a font-family attribute that ends with a generic",
     e_body('<svg><text font-family="Acme, sans-serif">x</text></svg>')),
    ("an animation that sets font-family to a generic",
     e_body('<svg><text><set attributeName="font-family" to="serif"/>x</text></svg>')),
    ("an animation that sets the font shorthand to a size and a generic",
     e_body('<svg><text><set attributeName="font" to="12px serif"/>x</text></svg>')),
]

# the two lists of the claim, written out again here so that the verdict function answers to the
# claim and not to its own constants
CLAIM_GENERIC_46 = ["serif", "sans-serif", "monospace", "cursive", "fantasy", "system-ui",
                    "ui-serif", "ui-sans-serif", "ui-monospace", "ui-rounded", "math", "emoji",
                    "fangsong"]
CLAIM_CSS_WIDE_46 = ["inherit", "initial", "unset", "revert"]
CLAIM_SYSTEM_FONTS_46 = ["caption", "icon", "menu", "message-box", "small-caption", "status-bar"]
CLAIM_KEYWORDS_46 = CLAIM_CSS_WIDE_46 + CLAIM_SYSTEM_FONTS_46

LIGHT_RED_BG = "--dash-red-bg: #fbe0e0;"
DARK_RED_BG = "--dash-red-bg: #431414;"
DARK_BLOCK_RE = r"@media \(prefers-color-scheme: dark\) \{\n  :root \{\n.*?\n  \}\n\}\n"

TOKENS_BAD_46 = [
    ("a light token missing", e_swap("  --dash-green-fg: #14532d;\n", "")),
    ("a dark token missing", e_swap("    --dash-green-fg: #a8e6bd;\n", "")),
    ("a light token in a second root rule", e_css(":root { --dash-green-fg: #14532d; }")),
    ("a dark token in a second dark block",
     e_css("@media (prefers-color-scheme: dark) { :root { --dash-green-fg: #a8e6bd; } }")),
    ("a token in a width media block",
     e_css("@media (min-width: 600px) { :root { --dash-green-fg: #14532d; } }")),
    ("a token under html", e_css("html { --dash-green-fg: #14532d; }")),
    ("a token in a selector list", e_css(":root, html { --dash-green-fg: #14532d; }")),
    ("a token in a print media block", e_css("@media print { :root { --dash-grey-bg: #ffffff; } }")),
    ("a token in a style attribute", e_body('<p style="--dash-red-fg: #123456">x</p>')),
    ("no dark block", [{"re": DARK_BLOCK_RE, "replace": ""}]),
    ("a dark prelude with screen",
     e_swap("@media (prefers-color-scheme: dark) {",
            "@media screen and (prefers-color-scheme: dark) {")),
    ("a dark prelude for light",
     e_swap("@media (prefers-color-scheme: dark) {", "@media (prefers-color-scheme: light) {")),
    ("a dark prelude with not all",
     e_swap("@media (prefers-color-scheme: dark) {",
            "@media not all and (prefers-color-scheme: dark) {")),
    ("a dark prelude with a width",
     e_swap("@media (prefers-color-scheme: dark) {",
            "@media (prefers-color-scheme: dark) and (min-width: 1px) {")),
    # escapes, ASCII case and CSS white space, as a browser reads them (checked once against a CSS
    # parser outside these tests): a no-break space or a vertical tab is not CSS white space, a
    # Kelvin sign is not k, and a space splits an ident
    ("a light token in a second root rule, its name escaped",
     e_css(":root { --dash-gr\\65 en-fg: #14532d; }")),
    ("a dark prelude after a no-break space",
     e_swap("@media (prefers-color-scheme: dark) {", "@media (prefers-color-scheme: dark) {")),
    ("a dark prelude with a Kelvin sign for k",
     e_swap("@media (prefers-color-scheme: dark) {", "@media (prefers-color-scheme: darK) {")),
    ("a dark prelude with a space inside the feature name",
     e_swap("@media (prefers-color-scheme: dark) {", "@media (prefers-color- scheme: dark) {")),
    ("a light value followed by a no-break space",
     e_swap(LIGHT_RED_BG, "--dash-red-bg: #fbe0e0 ;")),
    ("a light token name after a no-break space",
     e_swap("  --dash-green-fg: #14532d;\n", "   --dash-green-fg: #14532d;\n")),
    ("a root selector after a no-break space", e_swap("<style>\n:root {", "<style>\n :root {")),
    ("a root selector after a vertical tab", e_swap("<style>\n:root {", "<style>\n\x0b:root {")),
    # an @property rule can give a token another value than the two blocks give
    ("an @property rule that registers a token",
     e_css('@property --dash-red-fg { syntax: "<color>"; inherits: false; '
           'initial-value: #777777; }')),
    ("an @property rule whose token name holds an escape",
     e_css('@property --dash-r\\65 d-fg { syntax: "*"; inherits: true; }')),
    ("an @property rule whose name holds an escape",
     e_css('@prop\\65 rty --dash-red-fg { syntax: "*"; inherits: true; }')),
    ("an @property rule in capitals",
     e_css('@PROPERTY --dash-red-fg { syntax: "*"; inherits: true; }')),
    # the two blocks count only in a style element a browser surely applies
    ("the token style with a media attribute", e_swap(STYLE_OPEN_46, '<style media="screen">\n:root {')),
    ("the token style with a title", e_swap(STYLE_OPEN_46, '<style title="main">\n:root {')),
    ("the token style with a disabled attribute (the strict reading)",
     e_swap(STYLE_OPEN_46, '<style disabled>\n:root {')),
    ("the token style with another type", e_swap(STYLE_OPEN_46, '<style type="text/plain">\n:root {')),
    ("the token style with a type and a space",
     e_swap(STYLE_OPEN_46, '<style type="text/css ">\n:root {')),
    ("the token style inside a template", e_style_in("<template>", "</template>")),
    ("the token style after a self-closing template",
     e_swap(STYLE_OPEN_46, "<template/>" + STYLE_OPEN_46)),
    ("the token style inside math", e_style_in("<math>", "</math>")),
    ("the token style inside noscript", e_style_in("<noscript>", "</noscript>")),
]
for _v in ("#fff", "rgb(0,0,0)", "red", "#12345", "#1234567", "#12345G", "var(--x)",
           "#123456 !important", "#12 3456"):
    TOKENS_BAD_46.append(("a light value of %s" % _v,
                          e_swap(LIGHT_RED_BG, "--dash-red-bg: %s;" % _v)))
    TOKENS_BAD_46.append(("a dark value of %s" % _v,
                          e_swap(DARK_RED_BG, "--dash-red-bg: %s;" % _v)))

TOKENS_GOOD_46 = [
    ("upper case hex digits", e_swap("--dash-green-fg: #14532d;", "--dash-green-fg: #14532D;")),
    ("a dark prelude with no spaces",
     e_swap("@media (prefers-color-scheme: dark) {", "@media(prefers-color-scheme:dark) {")),
    ("a dark prelude in capitals with spaces",
     e_swap("@media (prefers-color-scheme: dark) {",
            "@MEDIA  ( PREFERS-COLOR-SCHEME :  DARK ) {")),
    ("a second root rule with other variables", e_css(":root { --acme-note: #123456; }")),
    ("a second dark rule with other variables",
     e_css("@media (prefers-color-scheme: dark) { :root { --acme-note: #654321; } }")),
    ("a color token of another name", e_css("html { --dash-blue-fg: #123456; }")),
    ("an @property rule for another variable",
     e_css('@property --acme-note { syntax: "<color>"; inherits: true; initial-value: #123456; }')),
    ("the token style with text/css in capitals",
     e_swap(STYLE_OPEN_46, '<style type="TEXT/CSS">\n:root {')),
    ("the token style with an empty type", e_swap(STYLE_OPEN_46, '<style type="">\n:root {')),
    ("a template that closes before the token style",
     e_swap(STYLE_OPEN_46, "<template><p>x</p></template>" + STYLE_OPEN_46)),
    ("an svg style element with other variables",
     e_body('<svg><style>:root { --acme-note: #123456; }</style></svg>')),
]

CSS_BAD_46 = [
    ("a comment that never closes", e_css("/* never closed")),
    ("a string that never closes", e_css('.x::after { content: "abc }')),
    ("a block that never closes", e_css(".x { color: red;")),
    ("a brace that closes nothing", e_css("}")),
    ("a bracket that never closes", e_css(".x { background: url(#a; }")),
    ("a bracket that closes nothing", e_css(".x { color: red); }")),
    ("a comment that never closes in a style attribute", e_body('<p style="/* x">y</p>')),
    # a browser ends a string at a carriage return or a form feed, as at a line feed, so the rest
    # of the line opens a string that never closes
    ("a carriage return inside a string", e_css('.x::after { content: "a\rb"; }')),
    ("a form feed inside a string", e_css('.x::after { content: "a\fb"; }')),
]

CSS_GOOD_46 = [
    ("braces in a comment", e_css("/* } */ .x { color: red; }")),
    ("a brace in a string", e_css('.x::after { content: "}"; }')),
    ("a brace in a single-quoted string", e_css(".x::after { content: '{'; }")),
    ("an escaped quote in a string", e_css('.x::after { content: "a\\"b"; }')),
    ("a nested media block", e_css("@media print { .x { color: red; } }")),
]


# ---------------- C-DASH-46: the hermetic tests (green today, whatever the starter holds)

def test_c_dash_46_skeleton_is_clean():
    """C-DASH-46: the skeleton page meets rules 1 to 5 as a starter, and each page that it makes
    with a data block meets them as a rendered page (the controls of every table below)."""
    expect_clean(verdict_46(skeleton(), True), "the skeleton as a starter")
    pages = skeleton_corpus()
    need([n for n, _ in pages] == CORPUS_NAMES, "the skeleton corpus lacks one of its four pages")
    for name, page in pages:
        expect_clean(verdict_46(page, False), "the skeleton page %s" % name)


def test_c_dash_46_scan_sees_the_css_of_a_page():
    """C-DASH-46: the scan reads the style element of the skeleton: three font declarations and
    the eight color tokens once in the light block and once in the dark block (floor: a scan that
    finds nothing would pass every rule below)."""
    sc = scan_page(skeleton())
    sheets, attrs = css_sources(sc)
    need(len(sheets) == 1 and attrs == [], "the skeleton holds one style element and no style "
         "attribute, not %d and %d" % (len(sheets), len(attrs)))
    fonts = [n for _, n, _ in css_decls(sheets[0]) if n.lower() in ("font-family", "font")]
    need(len(fonts) == 3, "the scan finds %d font declarations in the skeleton, not 3" % len(fonts))
    light, dark, elsewhere = token_blocks(sheets, attrs)
    need(sorted(light) == sorted(TOKEN_NAMES) and sorted(dark) == sorted(TOKEN_NAMES)
         and not elsewhere, "the scan does not find the eight tokens once in each block: "
         "light %d, dark %d, elsewhere %d" % (len(light), len(dark), len(elsewhere)))


def test_c_dash_46_loads_fails_each_rule():
    """C-DASH-46: each way to load something fails rule 1 with tag loads, in the starter and in a
    rendered page: a scheme or two slashes in a url attribute (src, href, xlink:href, poster,
    background, data, action, formaction), in a piece of srcset or ping, in a meta refresh or in a
    value an animation sets on href; a script with src; a link element; an @import or a CSS url,
    src, image-set or image string, escapes decoded; the substrings ://, <link and @import."""
    for starter in (True, False):
        bad = rows_gave_46(LOADS_BAD_46, starter, ["loads"])
        need(not bad, "%s must fail with exactly the tag loads, but: %s"
             % (who_46(starter), "; ".join(bad)))


def test_c_dash_46_loads_starter_only_rules_fail_the_starter():
    """C-DASH-46: an attribute, an element, a meta refresh, an href on a non-a element, a value an
    animation sets on href, or a url that does not point to a fragment fails the starter with tag
    loads."""
    bad = rows_gave_46(LOADS_STARTER_ONLY_46, True, ["loads"])
    need(not bad, "the starter must fail with exactly the tag loads, but: %s" % "; ".join(bad))


def test_c_dash_46_loads_starter_only_rules_leave_a_page_alone():
    """C-DASH-46: the same pieces pass in a rendered page, because the claim holds the starter to
    them and holds a page only to the scheme, network path, script, link and import rules."""
    bad = rows_gave_46(LOADS_STARTER_ONLY_46, False, [])
    need(not bad, "a rendered page must pass these pieces, but: %s" % "; ".join(bad))


def test_c_dash_46_loads_passes_look_alikes():
    """C-DASH-46: fragments, relative names, slashes after a name, prose about links, an
    animation that sets href to a fragment, an animation of another attribute and an attribute
    named data with a relative name pass rule 1, in the starter and in a rendered page."""
    for starter in (True, False):
        bad = rows_gave_46(LOADS_GOOD_46, starter, [])
        need(not bad, "%s must pass these pieces, but: %s" % (who_46(starter), "; ".join(bad)))


def test_c_dash_46_fonts_fails_each_rule():
    """C-DASH-46: a web font rule or a font-face element, and a font-family or font value that no
    generic family closes, fails rule 2 with tag fonts: in a style element, a style attribute, an
    svg, a font-family attribute, the face of a font element, and a value an animation sets on
    font-family or font."""
    for starter in (True, False):
        bad = rows_gave_46(FONTS_BAD_46, starter, ["fonts"])
        need(not bad, "%s must fail with exactly the tag fonts, but: %s"
             % (who_46(starter), "; ".join(bad)))


def test_c_dash_46_fonts_passes_look_alikes():
    """C-DASH-46: a stack that ends with a generic family in any case (in a style, a style
    attribute, a font-family attribute, the face of a font element or a value an animation sets),
    a whole-value keyword and declarations that set no family pass rule 2."""
    for starter in (True, False):
        bad = rows_gave_46(FONTS_GOOD_46, starter, [])
        need(not bad, "%s must pass these pieces, but: %s" % (who_46(starter), "; ".join(bad)))


def test_c_dash_46_fonts_knows_the_generic_families_of_the_claim():
    """C-DASH-46: each of the thirteen generic families of the claim closes a stack, and a near
    miss of each does not."""
    bad = []
    for g in CLAIM_GENERIC_46:
        ok = judged_46(e_css("p { font-family: Acme, %s; }" % g), True)
        if ok:
            bad.append("%s must close a stack but gave %s" % (g, ok.text()[:80]))
        miss = judged_46(e_css("p { font-family: Acme, %sx; }" % g), True)
        if miss.tags != ["fonts"]:
            bad.append("%sx must not close a stack but gave %s" % (g, miss.text()[:80]))
    need(not bad, "; ".join(bad))


def test_c_dash_46_fonts_knows_the_keywords_of_the_claim():
    """C-DASH-46: each of the ten whole-value keywords of the claim passes as the whole value of
    font, and a keyword that follows another word does not. The four CSS-wide keywords also pass
    as the whole value of font-family; the six system-font keywords fail there, because a browser
    reads font-family: caption as one family named caption, not as a generic family."""
    need(len(CLAIM_CSS_WIDE_46) == 4 and len(CLAIM_SYSTEM_FONTS_46) == 6,
         "the claim names four CSS-wide and six system-font keywords")
    bad = []
    for k in CLAIM_KEYWORDS_46:
        ok = judged_46(e_css("p { font: %s; }" % k), True)
        if ok:
            bad.append("font: %s must pass alone but gave %s" % (k, ok.text()[:80]))
        miss = judged_46(e_css("p { font: 12px Acme, %s; }" % k), True)
        if miss.tags != ["fonts"]:
            bad.append("font: 12px Acme, %s must fail but gave %s" % (k, miss.text()[:80]))
    for k in CLAIM_CSS_WIDE_46:
        ok = judged_46(e_css("p { font-family: %s; }" % k), True)
        if ok:
            bad.append("font-family: %s must pass alone but gave %s" % (k, ok.text()[:80]))
    for k in CLAIM_SYSTEM_FONTS_46:
        miss = judged_46(e_css("p { font-family: %s; }" % k), True)
        if miss.tags != ["fonts"]:
            bad.append("font-family: %s must fail but gave %s" % (k, miss.text()[:80]))
    need(not bad, "; ".join(bad))


def test_c_dash_46_tokens_fails_each_rule():
    """C-DASH-46: a token that is missing, repeated, declared outside the two :root blocks, held
    in a style attribute, valued otherwise than # and six hex digits, placed under a dark prelude
    that is not exactly (prefers-color-scheme: dark), named by an @property rule, or declared in a
    style element a browser may not apply (a media, title or disabled attribute, a type other than
    text/css, a template, math or noscript element around it) fails rule 4 with tag tokens."""
    for starter in (True, False):
        bad = rows_gave_46(TOKENS_BAD_46, starter, ["tokens"])
        need(not bad, "%s must fail with exactly the tag tokens, but: %s"
             % (who_46(starter), "; ".join(bad)))


def test_c_dash_46_tokens_passes_look_alikes():
    """C-DASH-46: upper case digits, a dark prelude with other spacing or case, variables that are
    not the eight tokens, a type of text/css in any case and a template closed before the token
    style pass rule 4."""
    for starter in (True, False):
        bad = rows_gave_46(TOKENS_GOOD_46, starter, [])
        need(not bad, "%s must pass these pieces, but: %s" % (who_46(starter), "; ".join(bad)))


def test_c_dash_46_tokens_floor_a_page_without_css_fails():
    """C-DASH-46: a page with no style at all fails with sixteen token faults, so a scan that sees
    nothing cannot pass."""
    f = verdict_46(b"<!doctype html>\n<title>acme</title>\n<p>x</p>\n", True)
    need(f.tags == ["tokens"] and len(f.items) == 16,
         "a page with no style must give sixteen tokens faults, not %s" % f.text()[:200])


def test_c_dash_46_contrast_below_4_5_fails_each_pair():
    """C-DASH-46: a pair of #777777 on #ffffff (ratio 4.478) fails with tag contrast in each of the
    four colors and each of the two blocks, and the fault names that color and that block."""
    bad = []
    for block in ("light", "dark"):
        for color in COLORS:
            page = set_pair_46(skeleton(), color, block, "#777777", "#ffffff")
            f = verdict_46(page, True)
            want = "the %s pair in the %s block" % (color, block)
            msgs = [m for t, m in f.items if t == "contrast"]
            if f.tags != ["contrast"] or len(msgs) != 1 or want not in msgs[0]:
                bad.append("%s %s -> %s" % (color, block, f.text()[:120]))
    need(not bad, "each of the eight pairs must fail with one contrast fault that names it: %s"
         % "; ".join(bad))


CONTRAST_PASS_46 = [
    ("#767676 on #ffffff (4.542)", "#767676", "#ffffff"),
    ("black on white (21)", "#000000", "#ffffff"),
    ("white on black, a dark pair", "#ffffff", "#000000"),
    ("#7c7290 on #ffffff (4.5000006)", "#7c7290", "#ffffff"),
]
CONTRAST_FAIL_46 = [
    ("#777777 on #ffffff (4.478)", "#777777", "#ffffff"),
    ("#8a8940 on #1f1f1f (4.4998)", "#8a8940", "#1f1f1f"),
    ("white on white (1)", "#ffffff", "#ffffff"),
]


def test_c_dash_46_contrast_compares_unrounded():
    """C-DASH-46: a pair at ratio 4.4998 fails although it rounds to 4.50, a pair at 4.5000006
    passes, and the dark block counts as much as the light block."""
    bad = []
    for name, fg, bg in CONTRAST_PASS_46:
        for block in ("light", "dark"):
            f = verdict_46(set_pair_46(skeleton(), "grey", block, fg, bg), True)
            if f:
                bad.append("%s in the %s block must pass but gave %s" % (name, block, f.text()[:100]))
    for name, fg, bg in CONTRAST_FAIL_46:
        for block in ("light", "dark"):
            f = verdict_46(set_pair_46(skeleton(), "grey", block, fg, bg), True)
            if f.tags != ["contrast"]:
                bad.append("%s in the %s block must fail but gave %s" % (name, block, f.text()[:100]))
    need(not bad, "; ".join(bad))
    need(abs(contrast_ratio("#8a8940", "#1f1f1f") - 4.499815) < 1e-5
         and abs(contrast_ratio("#7c7290", "#ffffff") - 4.5000006) < 1e-6,
         "the ratios of the two edge pairs do not match the values of the claim's formula")


def test_c_dash_46_contrast_skips_a_pair_that_fails_its_value_rule():
    """C-DASH-46: a color whose value is not six hex digits fails with tokens only, and its pair
    gives no contrast fault (one fault per cause)."""
    f = judged_46(e_swap(LIGHT_RED_BG, "--dash-red-bg: #fff;"), True)
    need(f.tags == ["tokens"], "an invalid value must fail only as tokens, not %s" % f.text()[:160])


def e_page_path(text):
    return e_chip(text)


def test_c_dash_46_path_fails_each_path_of_the_run(tmp_path):
    """C-DASH-46: a rendered page that holds the absolute path or the realpath of R, S, T, the
    plugin checkout or the home folder fails rule 3 with tag path."""
    T = make_T(tmp_path)
    R = os.path.join(T, "acme")
    S = unbuilt_S(T)
    lits = [R, S, T]
    rows = [("R", R), ("S", S), ("T", T), ("R with a file", R + "/docs/design/x.md"),
            ("the plugin checkout", os.path.abspath(PLUGIN)),
            ("the real path of the plugin checkout", os.path.realpath(PLUGIN))]
    if HOME not in ("", "/"):
        rows += [("the home folder", HOME), ("the real path of the home folder",
                                              os.path.realpath(HOME))]
    bad = []
    for name, text in rows:
        for starter in (False, True):
            f = verdict_46(apply_edits(skeleton(), e_page_path("see " + text + " here")), starter,
                           lits)
            if "path" not in f.tags:
                bad.append("%s (%s) gave %s" % (name, who_46(starter), f.text()[:100]))
    need(not bad, "each of these paths in a chip must fail with the tag path: %s" % "; ".join(bad))
    if HOME not in ("", "/"):
        f = verdict_46(apply_edits(skeleton(), e_page_path("see " + HOME + " here")), False, lits)
        need_in(f, "path", "home", "a page that holds the home folder")


def test_c_dash_46_path_leaves_out_a_home_of_slash_or_nothing():
    """C-DASH-46: a home folder that is empty or / names no path, so a page that holds a slash
    passes (the claim leaves such a home out)."""
    page = apply_edits(skeleton(), e_chip("one / two"))
    need(machine_path_hits(page.decode("utf-8"), ["", "/"], False) == [],
         "an empty or / literal must not count as a path of this run")
    f = verdict_46(page, False)
    expect_clean(f, "a page that holds a slash")


def generic_paths_46():
    """Machine paths of the generic patterns of C-DASH-43, built from the root names at load."""
    out = ["/" + r + "/acme/x" for r in _ROOTS]
    out.append("C" + ":\\" + "Users" + "\\acme\\x")
    return out


def test_c_dash_46_path_generic_patterns_fail_the_starter_only():
    """C-DASH-46: a path that starts with a system root, or a drive path, fails the starter with
    tag path, and does not fail a rendered page (the page rule names the paths of this run)."""
    bad = []
    for p in generic_paths_46():
        fs = judged_46(e_body("<p>see " + p + "</p>"), True)
        if fs.tags != ["path"]:
            bad.append("%s as a starter gave %s" % (p[:12], fs.text()[:80]))
        # a page still may not hold the home folder of the user who runs the test
        want = ["path"] if HOME not in ("", "/") and HOME in p else []
        fp = judged_46(e_body("<p>see " + p + "</p>"), False)
        if fp.tags != want:
            bad.append("%s as a page gave %s, not %s" % (p[:12], fp.text()[:80], want))
    need(not bad, "; ".join(bad))


def test_c_dash_46_path_passes_look_alikes():
    """C-DASH-46: a path that holds no system root, a root name inside a longer name and a root
    name with no slash after it pass in the starter."""
    rows = [("a path with no system root", e_body("<p>see /acme/docs/x.md</p>")),
            ("a root name after a name", e_body("<p>see acme/" + _ROOTS[4] + "/x</p>")),
            ("a root name that goes on", e_body("<p>see /" + _ROOTS[4] + "file/x</p>")),
            ("a root name with no slash after it", e_body("<p>see /" + _ROOTS[0] + "</p>")),
            ("a colon and a backslash in prose", e_body("<p>see a:\\ b</p>"))]
    bad = rows_gave_46(rows, True, [])
    need(not bad, "the starter must pass these pieces, but: %s" % "; ".join(bad))


def test_c_dash_46_css_that_cannot_be_bracketed_fails():
    """C-DASH-46: a stylesheet that the scan cannot bracket (a comment, string, block or bracket
    that never closes, or a closer that opens nothing) FAILS with tag css, never passes."""
    for starter in (True, False):
        bad = rows_gave_46(CSS_BAD_46, starter, ["css"])
        need(not bad, "%s must fail with exactly the tag css, but: %s"
             % (who_46(starter), "; ".join(bad)))


def test_c_dash_46_css_passes_braces_in_comments_and_strings():
    """C-DASH-46: braces in a comment or a string, an escaped quote and a nested media block do not
    confuse the scan."""
    for starter in (True, False):
        bad = rows_gave_46(CSS_GOOD_46, starter, [])
        need(not bad, "%s must pass these pieces, but: %s" % (who_46(starter), "; ".join(bad)))


def test_c_dash_46_a_page_that_is_not_utf8_fails():
    """C-DASH-46: bytes that do not decode as UTF-8 fail with tag utf8 (the page is re-read as
    bytes, so a wrong encoding cannot hide a rule)."""
    f = verdict_46(skeleton() + b"\xff\xfe", True)
    need(f.tags == ["utf8"], "bytes that are not UTF-8 must fail with tag utf8, not %s" % f.text())


def test_c_dash_46_a_font_face_in_a_comment_fails():
    """C-DASH-46: the text @font-face fails rule 2 wherever it stands, a comment included (the
    claim bans the word in any case, as it bans :// and <link)."""
    f = judged_46(e_css("/* @Font-Face */"), True)
    need(f.tags == ["fonts"], "@font-face in a comment must fail with tag fonts, not %s" % f.text())


# ---------------- the leaked path of B_o 4 and the agnostic run, with no starter and no dashboard.py

STUB_REAL_46 = '''import os, sys
args = sys.argv[1:]
repo = args[args.index("--repo") + 1]
page = os.path.join(repo, args[args.index("--page") + 1])
os.makedirs(os.path.dirname(page), exist_ok=True)
here = os.path.dirname(os.path.abspath(__file__))
with open(os.path.join(here, "page.bin"), "rb") as src, open(page, "wb") as out:
    out.write(src.read())
'''


def test_c_dash_46_leaked_path_fails_a_page(tmp_path):
    """C-DASH-46: the page that B_o 4 makes (each chip text followed by the repo's absolute path)
    fails rule 3 with tag path, and the page before the change passes."""
    T = make_T(tmp_path)
    R = os.path.join(T, "acme")
    lits = harness_paths(T, unbuilt_S(T))
    page = page_with_block(skeleton(), oracle_block())
    expect_clean(verdict_46(page, False, lits), "the page before the leak")
    f = verdict_46(leak_text(page, R), False, lits)
    expect_only(f, "path", "the page with the repo path in each chip")
    need_in(f, "path", "the path of this run", "the page with the repo path in each chip")


def test_c_dash_46_leak_wrapper_adds_the_repo_path(tmp_path):
    """C-DASH-46: the wrapper of B_o 4 runs the real script as dashboard_real.py and then appends
    the repo's path to each chip text of the page it wrote; the page fails rule 3 (a hermetic run
    over a stand-in for the real script, to prove the wrapper works)."""
    T = make_T(tmp_path)
    S = os.path.join(T, "stub", "scripts")
    page = page_with_block(skeleton(), oracle_block())
    write_bytes(os.path.join(S, "dashboard.py"), STUB_REAL_46.encode("utf-8"))
    write_bytes(os.path.join(S, "page.bin"), page)
    leak_dashboard(S)
    need(os.path.isfile(os.path.join(S, "dashboard_real.py")), "the real script was not renamed")
    R = make_R(T, "acme")
    rc, out, err = run_cmd([sys.executable, "-I", os.path.join(S, "dashboard.py"), "--repo", R,
                            "--page", PAGE_REL], T)
    need(rc == 0, "the wrapper exited %d: %r" % (rc, err[:200]))
    wrote = read_page(R)
    need(wrote != page, "the wrapper left the page as the real script wrote it")
    f = verdict_46(wrote, False, [R, S, T])
    expect_only(f, "path", "the page that the wrapper wrote")
    need_in(f, "path", "the path of this run", "the page that the wrapper wrote")


def agn_ok_46(**over):
    doc = {"ok": True, "exit": 0, "files_scanned": 3, "entries": 2, "hits": []}
    doc.update(over)
    return doc


def agn_rec_46(doc, rc=0):
    return {"rc": rc, "out": json.dumps(doc, indent=2), "err": ""}


def test_c_dash_46_agnostic_run_over_a_clean_tree_passes(tmp_path):
    """C-DASH-46: agnostic_check.py, run from a pinned copy over a tree of a starter, a script and
    a filled page with a deny file of two invented words, exits 0 with three files scanned."""
    T = make_T(tmp_path)
    S = mini_S(T)
    rec = agnostic_run(S, T, skeleton(), STUB_DASH, skeleton_corpus()[0][1])
    f = Faults()
    verdict_46_agnostic(rec, f)
    expect_clean(f, "the agnostic run over a clean tree")
    need(rec["rc"] == 0 and parse_agn(rec)["files_scanned"] == 3,
         "the run record does not show exit 0 and three files: %r" % (rec["out"][:120],))


def test_c_dash_46_agnostic_run_reads_the_starter(tmp_path):
    """C-DASH-46: a starter that holds the denied word zorblat on one line makes the run exit 1
    with one hit that names the starter's path and that line, and the verdict function for a clean
    run FAILS that record (the seeded word proves the run reads the starter)."""
    T = make_T(tmp_path)
    S = mini_S(T)
    seeded = add_seed_word(skeleton())
    rec = agnostic_run(S, T, seeded, STUB_DASH, skeleton_corpus()[0][1])
    f = Faults()
    verdict_46_seeded(rec, seeded, f)
    expect_clean(f, "the agnostic run over a starter that holds zorblat")
    g = Faults()
    verdict_46_agnostic(rec, g)
    expect_only(g, "agnostic", "the clean-run verdict over the seeded record")
    need_in(g, "agnostic", AGN_STARTER, "the clean-run verdict over the seeded record")


def test_c_dash_46_agnostic_run_names_the_page_and_the_script(tmp_path):
    """C-DASH-46: the same word in the filled page, or in the script, gives one hit that names that
    file (so each of the three files is read)."""
    T = make_T(tmp_path)
    S = mini_S(T)
    page = skeleton_corpus()[0][1]
    bad = []
    for name, rel, args in (
            ("the page", AGN_PAGE, (skeleton(), STUB_DASH, add_seed_word(page))),
            ("the script", AGN_DASH, (skeleton(), STUB_DASH + b"# zorblat\n", page))):
        rec = agnostic_run(S, T, *args)
        doc = parse_agn(rec) or {}
        hits = doc.get("hits")
        if (rec["rc"] != 1 or doc.get("files_scanned") != 3 or not isinstance(hits, list)
                or [h.get("file") for h in hits if isinstance(h, dict)] != [rel]):
            bad.append("%s: exit %r, hits %r" % (name, rec["rc"], hit_names(hits or [])))
    need(not bad, "a denied word in a file must give one hit that names the file: %s"
         % "; ".join(bad))


def test_c_dash_46_agnostic_nul_record_is_a_real_run(tmp_path):
    """C-DASH-46: a starter that holds a NUL byte is skipped by agnostic_check.py, which then
    scans two files; the stored record of case o equals a live run, and the verdict function
    FAILS it."""
    T = make_T(tmp_path)
    S = mini_S(T)
    rec = agnostic_run(S, T, nul_starter(skeleton()), STUB_DASH, skeleton_corpus()[0][1])
    stored = load_runs(46, "run")
    need("o" in stored, "the stored run records hold no record o")
    need(rec["rc"] == stored["o"]["rc"] and rec["out"] == stored["o"]["out"]
         and rec["err"] == stored["o"]["err"],
         "the stored record o is not what a live run over the same inputs gives: %r vs %r"
         % (stored["o"]["out"][:100], rec["out"][:100]))
    f = Faults()
    verdict_46_agnostic(rec, f)
    expect_only(f, "agnostic", "the live run over a starter with a NUL byte")
    need_in(f, "agnostic", "files_scanned is 2", "the live run over a starter with a NUL byte")


AGN_DEVIATIONS_46 = [
    ("the process exits 1", agn_rec_46(agn_ok_46(), rc=1)),
    ("ok is false", agn_rec_46(agn_ok_46(ok=False))),
    ("exit is 1 inside the output", agn_rec_46(agn_ok_46(exit=1))),
    ("two files scanned", agn_rec_46(agn_ok_46(files_scanned=2))),
    ("four files scanned", agn_rec_46(agn_ok_46(files_scanned=4))),
    ("one entry loaded", agn_rec_46(agn_ok_46(entries=1))),
    ("no entry loaded", agn_rec_46(agn_ok_46(entries=0))),
    ("a hit", agn_rec_46(agn_ok_46(hits=[{"file": AGN_STARTER, "line": 1, "entry": "zorblat",
                                          "text": "zorblat"}]))),
    ("hits is null", agn_rec_46(agn_ok_46(hits=None))),
    ("ok is the number 1", agn_rec_46(agn_ok_46(ok=1))),
    ("files_scanned is 3.0", agn_rec_46(agn_ok_46(files_scanned=3.0))),
    ("the output is not json", {"rc": 0, "out": "scanned 3 files", "err": ""}),
    ("the output is a list", {"rc": 0, "out": "[]", "err": ""}),
    ("the output is empty", {"rc": 0, "out": "", "err": ""}),
]


def test_c_dash_46_agnostic_verdict_fails_each_deviation():
    """C-DASH-46: a run record that departs from a clean three-file run in one value fails with tag
    agnostic, and the record of a clean run passes."""
    f = Faults()
    verdict_46_agnostic(agn_rec_46(agn_ok_46()), f)
    expect_clean(f, "the record of a clean run")
    bad = []
    for name, rec in AGN_DEVIATIONS_46:
        g = Faults()
        verdict_46_agnostic(rec, g)
        if g.tags != ["agnostic"]:
            bad.append("%s gave %s" % (name, g.text()[:80]))
    need(not bad, "each record must fail with the tag agnostic: %s" % "; ".join(bad))


def seeded_doc_46(line, **over):
    hit = {"file": AGN_STARTER, "line": line, "entry": "zorblat", "text": "<!-- zorblat -->"}
    doc = {"ok": False, "exit": 1, "files_scanned": 3, "entries": 2, "hits": [hit]}
    doc.update(over)
    return doc


def test_c_dash_46_seeded_verdict_fails_each_deviation():
    """C-DASH-46: a seeded run record that departs in one value (exit, count, file, word, line or
    number of hits) fails with tag seeded through that value alone, and the record of a real
    seeded run passes."""
    seeded = add_seed_word(skeleton())
    line = line_of(seeded.decode("utf-8"), "zorblat")
    hit = seeded_doc_46(line)["hits"][0]

    def seeded_rec(doc, rc=1):
        return agn_rec_46(doc, rc=rc)

    rows = [
        ("the process exits 0", seeded_rec(seeded_doc_46(line), rc=0), "exited 0, not 1"),
        ("ok is true", seeded_rec(seeded_doc_46(line, ok=True)), "ok is True, not False"),
        ("exit is 0", seeded_rec(seeded_doc_46(line, exit=0)), "exit is 0, not 1"),
        ("two files scanned", seeded_rec(seeded_doc_46(line, files_scanned=2)),
         "files_scanned is 2, not 3"),
        ("one entry loaded", seeded_rec(seeded_doc_46(line, entries=1)), "entries is 1, not 2"),
        ("no hit", seeded_rec(seeded_doc_46(line, hits=[])), "not one hit"),
        ("two hits", seeded_rec(seeded_doc_46(line, hits=[hit, dict(hit, line=line + 1)])),
         "not one hit"),
        ("the hit is not an object", seeded_rec(seeded_doc_46(line, hits=["hit"])), "not one hit"),
        ("the hit is in the script",
         seeded_rec(seeded_doc_46(line, hits=[dict(hit, file=AGN_DASH)])), "the hit holds file"),
        ("the hit names the other word",
         seeded_rec(seeded_doc_46(line, hits=[dict(hit, entry="quuxnet")])), "the hit holds entry"),
        ("the hit is on another line",
         seeded_rec(seeded_doc_46(line, hits=[dict(hit, line=line + 1)])), "the hit holds line"),
        ("the hit text lacks the word",
         seeded_rec(seeded_doc_46(line, hits=[dict(hit, text="x")])),
         "the hit text does not hold the word"),
        ("the output is not json", {"rc": 1, "out": "hit", "err": ""},
         "its output is not one JSON object"),
    ]
    g = Faults()
    verdict_46_seeded(seeded_rec(seeded_doc_46(line)), seeded, g)
    expect_clean(g, "the record of a real seeded run")
    bad = []
    for name, rec, needle in rows:
        g = Faults()
        verdict_46_seeded(rec, seeded, g)
        if g.tags != ["seeded"] or len(g.items) != 1 or needle not in g.items[0][1]:
            bad.append("%s gave %s, expected one seeded fault naming %r" % (name, g.text()[:90],
                                                                           needle))
    need(not bad, "each record must fail through its one value alone: %s" % "; ".join(bad))


def test_c_dash_46_starter_half_marks_its_faults(tmp_path):
    """C-DASH-46: a starter that holds a link element fails the starter half of the check with
    tag loads, and each fault says that it came from the starter."""
    T = make_T(tmp_path)
    S = unbuilt_S(T)
    clean = Faults()
    check_46_starter(T, S, skeleton(), clean)
    expect_clean(clean, "the skeleton as a starter")
    bad = add_link(skeleton())
    need(bad != skeleton(), "the seeded link did not alter the page")
    g = Faults()
    check_46_starter(T, S, bad, g)
    expect_only(g, "loads", "a starter with a link element")
    need(all(m.startswith("starter: ") for _, m in g.items),
         "each fault of the starter half must say that it came from the starter: %s" % g.text())


def test_c_dash_46_seeded_line_follows_universal_newlines():
    """C-DASH-46: the line that a hit must name counts a CR LF pair and a lone CR as one line end
    each, as agnostic_check.py counts them (the test's own count, checked on a live run)."""
    need(line_of("a\r\nb\rc zorblat\nd", "zorblat") == 3, "line_of does not count universal newlines")
    need(line_of("zorblat", "zorblat") == 1, "line_of does not find the first line")


def test_c_dash_46_agnostic_run_counts_lines_as_the_checker_does(tmp_path):
    """C-DASH-46: a starter whose seeded line follows a CR LF pair and a lone CR gets the hit line
    that line_of predicts (the prediction is checked against a live run)."""
    T = make_T(tmp_path)
    S = mini_S(T)
    seeded = b"<!doctype html>\r\n<p>a</p>\r<!-- zorblat -->\n"
    rec = agnostic_run(S, T, seeded, STUB_DASH, skeleton_corpus()[0][1])
    f = Faults()
    verdict_46_seeded(rec, seeded, f)
    expect_clean(f, "the live run over a starter with CR LF and CR line ends")


# ---------------- B_o on the skeleton (the same seeded changes, without a starter)

def test_c_dash_46_seeded_link_fails_the_skeleton():
    """C-DASH-46: B_o 1 on the skeleton: a link element added to the head turns the verdict red
    through rule 1 only, and the fault names the link."""
    st = skeleton()
    mutated = add_link(st)
    need(mutated != st, "the seeded link did not alter the page")
    f = verdict_46(mutated, True)
    expect_only(f, "loads", "the skeleton with a link element")
    need_in(f, "loads", "<link", "the skeleton with a link element")


def test_c_dash_46_seeded_dark_pair_fails_the_skeleton():
    """C-DASH-46: B_o 2 on the skeleton: the dark grey pair set to #8a8940 on #1f1f1f turns the
    verdict red through rule 5 only, and the fault names that pair and block."""
    st = skeleton()
    mutated = dark_grey_pair(st)
    need(mutated != st, "the seeded pair did not alter the page")
    f = verdict_46(mutated, True)
    expect_only(f, "contrast", "the skeleton with the dark grey pair at 4.4998")
    need_in(f, "contrast", "grey pair in the dark block", "the skeleton with the dark grey pair")


# ---------------- C-DASH-46: the real starter and the real dashboard.py (red until they exist)

def test_c_dash_46_starter_meets_rules_1_to_5(tmp_path):
    """C-DASH-46: the real starter loads nothing, uses system fonts only, holds no machine path
    (no path of this run, no system root, no drive path), declares each of the eight color tokens
    once per block as # and six hex digits, and reaches contrast 4.5 in every pair of both blocks."""
    T = make_T(tmp_path)
    expect_clean(verdict_46(starter_bytes(), True, harness_paths(T, unbuilt_S(T))), "the starter")


def test_c_dash_46_every_rendered_page_meets_rules_1_to_5(tmp_path):
    """C-DASH-46: each of the four pages of the C-DASH-45 corpus, rendered by the real dashboard.py
    from the real starter, loads nothing, uses system fonts only, holds no path of this run and
    keeps the eight tokens and their contrast."""
    T = make_T(tmp_path)
    S = build_S(T)
    f = Faults()
    check_46_pages(T, S, starter_bytes(), f)
    expect_clean(f, "the rendered pages")


def test_c_dash_46_agnostic_check_passes_over_the_three_files(tmp_path):
    """C-DASH-46: agnostic_check.py, run from S under -I over a tree of the starter, the real
    dashboard.py and a filled page, with a deny file of two invented words kept outside the tree,
    exits 0, scans three files, loads both words and reports no hit."""
    T = make_T(tmp_path)
    S = build_S(T)
    pages = corpus_pages(T, S)
    f = Faults()
    check_46_agnostic(T, S, starter_bytes(), pages[0][1], f)
    expect_clean(f, "the agnostic run over the starter, dashboard.py and one filled page")


def test_c_dash_46_agnostic_check_reads_the_real_starter(tmp_path):
    """C-DASH-46: the same tree with the invented word zorblat added to the real starter gives
    exit 1, three files scanned and one hit that names the starter's path, the word and its line,
    so the passing run above does read the starter."""
    T = make_T(tmp_path)
    S = build_S(T)
    pages = corpus_pages(T, S)
    seeded = add_seed_word(starter_bytes())
    rec = agnostic_run(S, T, seeded, read_bytes(os.path.join(S, "dashboard.py")), pages[0][1])
    f = Faults()
    verdict_46_seeded(rec, seeded, f)
    expect_clean(f, "the agnostic run over the starter with the word zorblat")


def test_c_dash_46_bo_1_link_element_in_the_starter(tmp_path):
    """C-DASH-46 B_o 1: a temp copy of the starter with a link element added turns the check red
    through rule 1, in the starter and in each page rendered from it."""
    bo_46(tmp_path, add_link, "loads", "<link", "a link element")


def test_c_dash_46_bo_2_dark_grey_pair_at_4_4998(tmp_path):
    """C-DASH-46 B_o 2: a temp copy of the starter whose dark grey pair is #8a8940 on #1f1f1f
    (ratio 4.4998, which rounds to 4.50) turns the check red through rule 5."""
    bo_46(tmp_path, dark_grey_pair, "contrast", "grey pair in the dark block",
          "the dark grey pair at ratio 4.4998")


def test_c_dash_46_bo_3_denied_word_in_the_starter(tmp_path):
    """C-DASH-46 B_o 3: a temp copy of the starter that holds the word zorblat, placed in the
    agnostic tree with pages rendered from the clean starter, turns the run red through rule 6
    (exit 1, one hit that names the starter's path)."""
    st = starter_bytes()
    expect_clean(verdict_46(st, True), "the starter before the seeded word")
    seeded = add_seed_word(st)
    need(seeded != st, "the seeded word did not alter the starter")
    T = make_T(tmp_path)
    S = build_S(T)
    f = check_46(T, S, st, tree_starter=seeded)
    expect_only(f, "agnostic", "the check with the word zorblat in the tree's starter")
    need_in(f, "agnostic", AGN_STARTER, "the check with the word zorblat in the tree's starter")


def test_c_dash_46_bo_4_dashboard_appends_the_repo_path(tmp_path):
    """C-DASH-46 B_o 4: a temp copy of dashboard.py that appends the repo's absolute path to each
    chip text turns the check red through rule 3, and the same check passes on the unchanged
    dashboard.py (the control runs in a sibling temp root)."""
    ctl = tmp_path / "ctl"
    ctl.mkdir()
    T0 = make_T(ctl)
    S0 = build_S(T0)
    expect_clean(check_46(T0, S0, starter_bytes()), "the real dashboard.py before the seeded change")
    mut = tmp_path / "mut"
    mut.mkdir()
    T = make_T(mut)
    S = build_S(T)
    leak_dashboard(S)
    f = check_46(T, S, starter_bytes())
    expect_only(f, "path", "the check with a dashboard.py that appends the repo path")
    need_in(f, "path", "the path of this run",
            "the check with a dashboard.py that appends the repo path")


def test_c_dash_46_a_https_link(tmp_path):
    """C-DASH-46 B_f a: a starter that holds <a href="https://acme.example/">. The verdict function
    must FAIL it with tag loads."""
    bf_46("a", "loads", tmp_path)


def test_c_dash_46_b_image_with_src(tmp_path):
    """C-DASH-46 B_f b: a starter that holds <img src="logo.png">. The verdict function must FAIL
    it with tag loads."""
    bf_46("b", "loads", tmp_path)


def test_c_dash_46_c_use_with_href(tmp_path):
    """C-DASH-46 B_f c: a starter that holds <use href="pictures.svg#flow"/>. The verdict function
    must FAIL it with tag loads."""
    bf_46("c", "loads", tmp_path)


def test_c_dash_46_d_style_imports_a_file(tmp_path):
    """C-DASH-46 B_f d: a starter whose style holds @import "base.css";. The verdict function must
    FAIL it with tag loads."""
    bf_46("d", "loads", tmp_path)


def test_c_dash_46_e_url_with_two_slashes(tmp_path):
    """C-DASH-46 B_f e: a starter whose style holds background: url(//acme.example/x.png). The
    verdict function must FAIL it with tag loads."""
    bf_46("e", "loads", tmp_path)


def test_c_dash_46_f_font_family_without_generic(tmp_path):
    """C-DASH-46 B_f f: a starter whose font-family reads "Acme Sans", Helvetica; with no generic
    family. The verdict function must FAIL it with tag fonts."""
    bf_46("f", "fonts", tmp_path)


def test_c_dash_46_g_font_face_rule(tmp_path):
    """C-DASH-46 B_f g: a starter that holds @font-face { font-family: Acme; }. The verdict
    function must FAIL it with tag fonts."""
    bf_46("g", "fonts", tmp_path)


def test_c_dash_46_h_light_grey_below_4_5(tmp_path):
    """C-DASH-46 B_f h: a starter whose light grey pair is #777777 on #ffffff (ratio 4.478). The
    verdict function must FAIL it with tag contrast."""
    bf_46("h", "contrast", tmp_path)


def test_c_dash_46_i_dark_amber_at_4_4998(tmp_path):
    """C-DASH-46 B_f i: a starter whose dark amber pair is #8a8940 on #1f1f1f (ratio 4.4998, which
    rounds to 4.50). The verdict function must FAIL it with tag contrast."""
    bf_46("i", "contrast", tmp_path)


def test_c_dash_46_j_red_bg_three_digits(tmp_path):
    """C-DASH-46 B_f j: a starter whose --dash-red-bg is #fff, not # and six hex digits. The
    verdict function must FAIL it with tag tokens."""
    bf_46("j", "tokens", tmp_path)


def test_c_dash_46_k_no_dark_block(tmp_path):
    """C-DASH-46 B_f k: a starter that holds its tokens under :root only, with no dark block. The
    verdict function must FAIL it with tag tokens."""
    bf_46("k", "tokens", tmp_path)


def test_c_dash_46_l_dark_prelude_with_screen(tmp_path):
    """C-DASH-46 B_f l: a starter whose dark prelude reads screen and (prefers-color-scheme: dark).
    The verdict function must FAIL it with tag tokens."""
    bf_46("l", "tokens", tmp_path)


def test_c_dash_46_m_rule_redeclares_red_fg(tmp_path):
    """C-DASH-46 B_f m: a starter with a [data-status=red] rule that declares --dash-red-fg again.
    The verdict function must FAIL it with tag tokens."""
    bf_46("m", "tokens", tmp_path)


def test_c_dash_46_n_chip_text_holds_the_repo_path(tmp_path):
    """C-DASH-46 B_f n: a rendered page whose chip text holds the absolute path of R. The verdict
    function must FAIL it with tag path."""
    bf_46("n", "path", tmp_path)


def test_c_dash_46_o_files_scanned_is_two(tmp_path):
    """C-DASH-46 B_f o: a stored run of agnostic_check.py that scanned two files, not three,
    because the starter held a NUL byte. The verdict function must FAIL the stored record
    with tag agnostic."""
    bf_46("o", "agnostic", tmp_path)


def test_c_dash_46_p_svg_with_xmlns(tmp_path):
    """C-DASH-46 B_f p: a starter whose svg start tag carries xmlns="http://www.w3.org/2000/svg".
    The verdict function must FAIL it with tag loads."""
    bf_46("p", "loads", tmp_path)


def test_c_dash_46_q_escaped_url_name(tmp_path):
    """C-DASH-46 B_f q: a starter whose style holds background: u\\72l(//acme.example/x.png), a url
    whose name a browser decodes from an escape. The verdict function must FAIL it with tag
    loads."""
    bf_46("q", "loads", tmp_path)


def test_c_dash_46_r_escaped_import(tmp_path):
    """C-DASH-46 B_f r: a starter whose style opens with @\\69mport "base.css";, an import rule
    whose name a browser decodes from an escape. The verdict function must FAIL it with tag
    loads."""
    bf_46("r", "loads", tmp_path)


# --------------------------------------------------------------------------------------
# Self-tests of the verdict functions on made-up input. No S, no starter and no dashboard.py
# take part, so they run today. Each hands a verdict function a record that departs in one
# value and needs the fault of that value (T1, T9): a verdict that stopped looking at the
# value turns its test red.
# --------------------------------------------------------------------------------------

def one_fault_each(rows, run, what):
    """rows: (name, input, tag, needle). `run(input)` returns the faults of one verdict call. Each
    row must give exactly one fault, with its tag and a message that names its value."""
    bad = []
    for name, value, tag, needle in rows:
        g = run(value)
        if g.tags != [tag] or len(g.items) != 1 or needle not in g.items[0][1]:
            bad.append("%s gave %s, expected one %s fault naming %r" % (name, g.text()[:110], tag,
                                                                         needle))
    need(not bad, "%s must fail each row through its one value: %s" % (what, "; ".join(bad)))


# ---- C-DASH-43

def swap_markers_43(b):
    """The page with its BEGIN and END markers exchanged, so END comes first."""
    i, j = b.index(BEGIN), b.index(END)
    return b[:i] + END + b[i + len(BEGIN):j] + BEGIN + b[j + len(END):]


def test_c_dash_43_static_fails_bytes_and_markers(tmp_path):
    """C-DASH-43: a starter that does not decode as strict UTF-8 fails with tag utf8, and a starter
    with no BEGIN, two BEGIN, no END, two END or END ahead of BEGIN fails with tag markers, where
    the skeleton passes (T1)."""
    st = skeleton()
    expect_clean(verdict_43_static(st), "the skeleton")
    swapped = swap_markers_43(st)
    need(swapped != st and swapped.count(BEGIN) == 1 and swapped.count(END) == 1,
         "the swapped page does not hold one marker of each kind")
    rows = [
        ("a stray byte that is not UTF-8", st + b"\xff", "utf8", "strict UTF-8"),
        ("no BEGIN marker", st.replace(BEGIN, b"", 1), "markers", "one BEGIN and one END"),
        ("two BEGIN markers", st.replace(BEGIN, BEGIN + BEGIN, 1), "markers",
         "one BEGIN and one END"),
        ("no END marker", st.replace(END, b"", 1), "markers", "one BEGIN and one END"),
        ("two END markers", st.replace(END, END + END, 1), "markers", "one BEGIN and one END"),
        ("END ahead of BEGIN", swapped, "markers", "BEGIN first"),
    ]
    for name, page, _, _ in rows:
        need(page != st, "the seeded change for %s did not alter the page" % name)
    one_fault_each(rows, verdict_43_static, "the static verdict")


SYN_REC_43 = {"exit": 0, "stdout": "{}\n", "stderr": "", "tree": {"docs": ["dir", 0]}}
SYN_ALTERED_43 = {"exit": 1, "stdout": "x", "stderr": "x", "tree": {}}


def syn_states_43(**over):
    """Three equal records, one per state of ../templates, and the changes in `over`."""
    recs = {s: dict(SYN_REC_43) for s in NEVER_READ_STATES}
    for state, rec in over.items():
        recs[state] = rec
    return recs


def test_c_dash_43_runs_verdict_needs_three_equal_states(tmp_path):
    """C-DASH-43: three equal records pass, a missing record for a state of ../templates fails with
    tag runs, and a record of the S without templates or with a garbage starter that differs in
    exit code, stdout, stderr or tree from the record of the full S fails with tag runs naming
    that field and that state."""
    expect_clean(verdict_43_runs(syn_states_43()), "three equal records")
    rows = []
    for state in NEVER_READ_STATES:
        recs = syn_states_43()
        del recs[state]
        rows.append(("no record for %s" % state, recs, "runs", "no record for state %s" % state))
    for state in ("none", "garbage"):
        for field in ("exit", "stdout", "stderr", "tree"):
            rec = dict(SYN_REC_43, **{field: SYN_ALTERED_43[field]})
            need(rec != SYN_REC_43, "the seeded change for %s did not alter the record" % field)
            rows.append(("%s differs for %s" % (field, state), syn_states_43(**{state: rec}),
                         "runs", "%s differs between the full S and the S with templates %s"
                         % (field, state)))
    one_fault_each(rows, verdict_43_runs, "the runs verdict")


def test_c_dash_43_never_read_verdict_names_page_and_mode(tmp_path):
    """C-DASH-43: the never-read verdict passes eight sets of three equal records, fails a
    differing record with tag runs and the page kind and mode in the message, fails a write or
    emit run that exits non-zero in the full S with tag vacuous (three equal failures prove
    nothing), and lets a check or lint run exit non-zero when all three states agree."""
    def runs_with(change=None):
        runs = {(kind, mode): syn_states_43()
                for kind in ("starter", "p0") for mode in NEVER_READ_MODES}
        if change:
            change(runs)
        return runs

    expect_clean(verdict_43_never_read(runs_with()), "eight sets of three equal records")
    assert sorted(runs_with()) == sorted((k, m) for k in ("starter", "p0") for m in NEVER_READ_MODES)

    def differ(runs):
        runs[("p0", "write")]["none"] = dict(SYN_REC_43, stdout="x")

    rows = [("a differing record", runs_with(differ), "runs", "p0/write: ")]
    for mode in ("write", "emit"):
        def fail_all(runs, mode=mode):
            runs[("starter", mode)] = syn_states_43(**{s: dict(SYN_REC_43, exit=1)
                                                       for s in NEVER_READ_STATES})
        rows.append(("%s exits 1 in all three states" % mode, runs_with(fail_all), "vacuous",
                     "starter/%s exited 1" % mode))
    one_fault_each(rows, verdict_43_never_read, "the never-read verdict")
    for mode in ("check", "lint"):
        def fail_alike(runs, mode=mode):
            runs[("p0", mode)] = syn_states_43(**{s: dict(SYN_REC_43, exit=1)
                                                  for s in NEVER_READ_STATES})
        expect_clean(verdict_43_never_read(runs_with(fail_alike)),
                     "a %s run that exits 1 in all three states" % mode)


LINT_OUT_43 = ('{"ok": true, "page": "%s", "faults": 0}\n' % PAGE_REL).encode("ascii")
LINT_ONE_43 = (0, LINT_OUT_43, b"")
LINT_WANT_43 = b"dashboard-lint: no design docs under docs/design\n"
LINT_NONE_43 = (1, b"", LINT_WANT_43)


def lint_out_43(**over):
    doc = [("ok", True), ("page", PAGE_REL), ("faults", 0)]
    doc = [(k, over.get(k, v)) for k, v in doc]
    return (json.dumps(dict(doc)) + "\n").encode("ascii")


def test_c_dash_43_lint_verdict_fails_each_deviation(tmp_path):
    """C-DASH-43: the lint verdict passes the clean pair (exit 0 and one clean JSON line with the
    keys ok, page and faults for the repo with one design doc; exit 1 and the one line
    dashboard-lint: no design docs under docs/design for the repo with none), and fails each pair
    that departs in one value with tag lint."""
    expect_clean(verdict_43_lint(LINT_ONE_43, LINT_NONE_43), "the clean pair")
    wrong_order = ('{"page": "%s", "ok": true, "faults": 0}\n' % PAGE_REL).encode("ascii")
    rows = [
        ("exit 2 with one design doc", ((2, b"", b"boom\n"), LINT_NONE_43), "exited 2"),
        ("a text line on stdout", ((0, b"ok\n", b""), LINT_NONE_43), "not the clean JSON line"),
        ("keys in another order", ((0, wrong_order, b""), LINT_NONE_43),
         "not the clean JSON line"),
        ("ok is false", ((0, lint_out_43(ok=False), b""), LINT_NONE_43),
         "not the clean JSON line"),
        ("the page is another path", ((0, lint_out_43(page="docs/other.html"), b""), LINT_NONE_43),
         "not the clean JSON line"),
        ("one fault reported", ((0, lint_out_43(faults=1), b""), LINT_NONE_43),
         "not the clean JSON line"),
        ("faults is false", ((0, lint_out_43(faults=False), b""), LINT_NONE_43),
         "not the clean JSON line"),
        ("two lines on stdout", ((0, LINT_OUT_43 + LINT_OUT_43, b""), LINT_NONE_43),
         "not the clean JSON line"),
        ("a line on stderr", ((0, LINT_OUT_43, b"warn\n"), LINT_NONE_43), "printed to stderr"),
        ("exit 0 with no design doc", (LINT_ONE_43, (0, b"", LINT_WANT_43)), "exited 0, expected 1"),
        ("exit 2 with no design doc", (LINT_ONE_43, (2, b"", LINT_WANT_43)), "exited 2, expected 1"),
        ("another line with no design doc",
         (LINT_ONE_43, (1, b"", b"dashboard-lint: no design docs\n")), "printed"),
        ("no line with no design doc", (LINT_ONE_43, (1, b"", b"")), "printed"),
        ("two lines with no design doc", (LINT_ONE_43, (1, b"", LINT_WANT_43 + LINT_WANT_43)),
         "printed"),
    ]
    rows = [(name, pair, "lint", needle) for name, pair, needle in rows]
    one_fault_each(rows, lambda pair: verdict_43_lint(*pair), "the lint verdict")


# ---- C-DASH-44

def test_c_dash_44_fails_a_page_that_is_not_utf8(tmp_path):
    """C-DASH-44: a page that does not decode as strict UTF-8 fails the scan with tag utf8 alone,
    where the skeleton passes."""
    expect_clean(verdict_44(skeleton()), "the skeleton")
    expect_only(verdict_44(skeleton() + b"\xff"), "utf8", "a page with a stray byte")


FETCH_IN_DEAD_BRANCH_44 = 'if (false) { fetch("data.json"); }\n'


def test_c_dash_44_starter_half_marks_its_faults(tmp_path):
    """C-DASH-44: the starter half of the check passes the skeleton, and fails a starter whose
    script holds a fetch call in a dead branch with tag deny, with each fault saying that it came
    from the starter."""
    f = Faults()
    check_44_starter(skeleton(), f)
    expect_clean(f, "the skeleton as a starter")
    bad = inject_before_first_try(skeleton(), FETCH_IN_DEAD_BRANCH_44)
    need(bad != skeleton(), "the seeded change did not alter the skeleton")
    g = Faults()
    check_44_starter(bad, g)
    expect_only(g, "deny", "a starter with a fetch call in a dead branch")
    need(all(m.startswith("starter: ") for _, m in g.items),
         "each fault of the starter half must say that it came from the starter: %s" % g.text())


def test_c_dash_44_page_half_marks_each_page(tmp_path):
    """C-DASH-44: the page half of the check passes the four pages of the skeleton corpus, and
    fails the same four pages made from a skeleton whose script holds a fetch call in a dead
    branch with tag deny, with a fault that names each page."""
    f = Faults()
    check_44_pages(skeleton_corpus(), f)
    expect_clean(f, "the skeleton corpus")
    bad = inject_before_first_try(skeleton(), FETCH_IN_DEAD_BRANCH_44)
    g = Faults()
    check_44_pages(skeleton_corpus(bad), g)
    expect_only(g, "deny", "a corpus whose script holds a fetch call in a dead branch")
    for name in CORPUS_NAMES:
        need(any(m.startswith("%s page: " % name) for _, m in g.items),
             "no fault names the %s page: %s" % (name, g.text()))
    need(not any(m.startswith("starter: ") for _, m in g.items),
         "a fault of the page half says that it came from the starter: %s" % g.text())


# ---- C-DASH-45

def run_of_45(tmp_path, name, page, **kw):
    """A run of the page in the double over a working store, with the verdict function's word on
    it: the unperturbed record must pass, so each change below fails for its one change."""
    where = tmp_path / name
    where.mkdir()
    T = make_T(where)
    rec = observe(T, page, "w", list(kw.pop("plan", PLAN_45["w"])), **kw)
    f = Faults()
    verdict_45(page, rec, f, "run")
    expect_clean(f, "the unperturbed run of the page")
    return rec


def perturb_45(page, rec):
    """A function from a change of the record to the faults of the page and the changed record."""
    def run(change):
        new = json.loads(json.dumps(rec))
        change(new)
        need(new != rec, "the change did not alter the record")
        g = Faults()
        verdict_45(page, new, g, "run")
        return g
    return run


def chip_nodes_45(rec, k=0):
    chips = [n for n in walk_tree(rec["steps"][k]["tree"]) if is_chip(n)]
    need(chips, "the observed tree of step %d holds no chip" % (k + 1))
    return chips


def set_attr_45(node, name, value):
    node[2] = [[k, (value if k == name else v)] for k, v in node[2]]


def test_c_dash_45_verdict_fails_a_broken_run(tmp_path):
    """C-DASH-45: a record that holds fewer steps than its plan fails with tag uncaught, a step
    that names a member the double lacks fails with tag double, a step that found no toggle
    fails with tag toggle, and a step with no tree fails with tag uncaught, where the unperturbed
    record passes."""
    page = dict(skeleton_corpus())["two_slugs"]
    rec = run_of_45(tmp_path, "run", page)
    run = perturb_45(page, rec)
    rows = [
        ("the run ends one step short", lambda r: r["steps"].pop(), "uncaught",
         "the run ended after 8 of 9 steps"),
        ("a member the double lacks", lambda r: r["steps"][0].update(missing=["document.body"]),
         "double", "document.body"),
        ("no toggle in a step", lambda r: r["steps"][1].update(notoggle=True), "toggle",
         "view-toggle"),
        ("no tree in a step", lambda r: r["steps"][0].update(tree=None), "uncaught",
         "kept no tree"),
    ]
    one_fault_each([(n, c, t, x) for n, c, t, x in rows], run, "the verdict on a run")


def test_c_dash_45_verdict_fails_a_wrong_store(tmp_path):
    """C-DASH-45: over a seeded store, an entry that changed or vanished fails with tag
    storagecall; over a working store, two picks of one view that store different values, or one
    value stored for both views, fail with tag persist, where the unperturbed records pass."""
    page = dict(skeleton_corpus())["two_slugs"]
    key = STORE_KEY
    seeded = run_of_45(tmp_path, "seeded", page, plan=["load"], seed=SEED_45)
    run = perturb_45(page, seeded)
    rows = [
        ("a seeded entry changed", lambda r: r["steps"][0]["store"].update(acme="light"),
         "storagecall", "the stored entry acme changed from 'drawn' to 'light'"),
        ("a seeded entry removed", lambda r: r["steps"][0]["store"].pop("build-dashboard-view-old"),
         "storagecall", "the stored entry build-dashboard-view-old changed"),
    ]
    one_fault_each([(n, c, t, x) for n, c, t, x in rows], run, "the verdict over a seeded store")

    plain = run_of_45(tmp_path, "plain", page)
    run = perturb_45(page, plain)

    def all_clicks_store(value):
        def change(r):
            for step in r["steps"]:
                if step["op"] == "click":
                    step["store"][key] = value
        return change

    rows = [
        ("two drawn picks differ", lambda r: r["steps"][5]["store"].update({key: "other"}),
         "persist", "differs between picks of the drawn view"),
        ("two status picks differ", lambda r: r["steps"][7]["store"].update({key: "other"}),
         "persist", "differs between picks of the status view"),
        ("both views store one value", all_clicks_store("same"), "persist",
         "the same for the status and the drawn view"),
    ]
    one_fault_each([(n, c, t, x) for n, c, t, x in rows], run, "the verdict over a working store")


def test_c_dash_45_verdict_fails_the_wrong_view(tmp_path):
    """C-DASH-45: a step that shows the status view where the drawn view is due, or the drawn
    view where the status view is due, fails with tag toggle after a click and with tag persist
    after a load, where the unperturbed record passes."""
    page = dict(skeleton_corpus())["two_slugs"]
    rec = run_of_45(tmp_path, "views", page)
    views = expected_views(rec["mode"], rec["plan"])
    status_at, drawn_at = views.index("status"), views.index("drawn")
    need([rec["plan"][i] for i in (status_at, drawn_at)] == ["load", "click"],
         "the plan does not start with a load that shows status and a click that shows drawn")
    run = perturb_45(page, rec)

    def copy_tree(src, dst):
        return lambda r: r["steps"][dst].update(tree=json.loads(json.dumps(r["steps"][src]["tree"])))

    due_drawn_click, due_drawn_load = 1, 2
    due_status_click, due_status_load = 3, 4
    need([views[i] for i in (due_drawn_click, due_drawn_load)] == ["drawn", "drawn"]
         and [views[i] for i in (due_status_click, due_status_load)] == ["status", "status"]
         and [rec["plan"][i] for i in (1, 2, 3, 4)] == ["click", "reload", "click", "reload"],
         "the plan does not give the views the rows below name")
    rows = [
        ("a click shows status where drawn is due", copy_tree(status_at, due_drawn_click),
         "toggle", "status view where the drawn view is due"),
        ("a reload shows status where drawn is due", copy_tree(status_at, due_drawn_load),
         "persist", "status view where the drawn view is due"),
        ("a click shows drawn where status is due", copy_tree(drawn_at, due_status_click),
         "toggle", "drawn view where the status view is due"),
        ("a reload shows drawn where status is due", copy_tree(drawn_at, due_status_load),
         "persist", "drawn view where the status view is due"),
    ]
    one_fault_each([(n, c, t, x) for n, c, t, x in rows], run, "the verdict on the shown view")


def test_c_dash_45_verdict_fails_a_broken_table(tmp_path):
    """C-DASH-45: a run whose page holds no element with id slug-table fails with tag rows, a run
    with a chip of the wrong color fails with tag chipcolor, and, on the page that holds a decoy
    block, a chip that shows the color of the decoy fails with tag decoy, where the unperturbed
    records pass."""
    pages = dict(skeleton_corpus())
    page = pages["two_slugs"]
    rec = run_of_45(tmp_path, "table", page, plan=["load"])
    run = perturb_45(page, rec)
    now = attrs_of(chip_nodes_45(rec)[0])["data-status"]
    other = "green" if now != "green" else "grey"

    def no_table(r):
        set_attr_45(find_id(r["steps"][0]["tree"], "slug-table"), "id", "x-table")

    def wrong_color(r):
        set_attr_45(chip_nodes_45(r)[0], "data-status", other)

    rows = [
        ("the table lost its id", no_table, "rows", "no element with id slug-table"),
        ("a chip of the wrong color", wrong_color, "chipcolor", "row 1 chip"),
    ]
    one_fault_each(rows, run, "the verdict on the table")

    page = pages["decoy"]
    rec = run_of_45(tmp_path, "decoy", page, plan=["load"])
    block = read_block(page)
    decoy = script_json_by_id(parse_events(page), DECOY_ID)
    need(decoy is not None, "the decoy page holds no script with id %s" % DECOY_ID)
    chips = chip_nodes_45(rec)
    width = len(block["phases"])
    pick = None
    for idx in range(len(chips)):
        k, j = divmod(idx, width)
        name = block["phases"][j]
        real = block["slugs"][k]["phases"][name]["color"]
        fake = decoy["slugs"][k]["phases"].get(name, {}).get("color")
        if fake is not None and fake != real:
            pick = (idx, k, name, fake)
            break
    need(pick is not None, "the decoy block gives every chip the color of the data block")
    idx, k, name, fake = pick

    def decoy_color(r):
        set_attr_45(chip_nodes_45(r)[idx], "data-status", fake)

    one_fault_each([("a chip that shows the decoy color", decoy_color, "decoy",
                     "row %d chip %s shows" % (k + 1, name))],
                   perturb_45(page, rec), "the verdict on the decoy page")
