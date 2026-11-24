"""Shared test kit for the staging and owner-test claims C-STAGE-01..48.

Not a test module and not a tool. It holds only what the nine `test_qa_*.py` lanes share, written from
`docs/specs/staging-qa-claims.md` section 0 (never from any implementation): the scratch repo files
(SPEC_A, DESIGN_A, CHECKS_A, CFG_A), the hashes the doc pins for them, the fake adapters folder, the fake
driver, the build reads, the command runners (QC, QO, GP, LG, SC) and the snapshot helper.

Rules this kit keeps:
- Every expected value comes from this kit's own oracle (canon, FH, CH, DV below) or from a literal in the
  claims doc. Nothing is read back from the code under test.
- Fakes sit only at the system boundary: the driver agent, the build-read agent and the model agents.
- A missing script reads RED (`need`), never a skip.
- No absolute path of any machine appears here; every path derives from this file's own location.
"""
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import tomllib

HERE = os.path.dirname(os.path.abspath(__file__))
PLUGIN = os.path.abspath(os.path.join(HERE, "..", "..", ".."))
# QA_TREE (optional) names a plugin tree whose skills/pipeline/scripts the runs use instead of this tree: the
# hook a mutation sweep (R18) uses to run the very same tests against a mutated copy of the built tools.
_QA_TREE = os.environ.get("QA_TREE")
SCRIPTS = os.path.join(os.path.abspath(_QA_TREE), "skills", "pipeline", "scripts") if _QA_TREE else HERE
FIXDIR = os.path.join(PLUGIN, "fixtures", "known-bad")
TIMEOUT = 60

# ---------------------------------------------------------------------------------------------------------
# The scratch repo files (claims doc 0.2). Every line ends in LF.
# ---------------------------------------------------------------------------------------------------------
SPEC_A = (
    "# Acme widget spec\n"
    "\n"
    "#### R-ACME-01 · The order total\n"
    "Elements: E-ACME-01\n"
    "The order page shows the total.\n"
    "Pass/fail: the order page total reads 120.00\n"
    "\n"
    "#### R-ACME-02 · The order status\n"
    "Elements: E-ACME-02\n"
    "The order page shows the status.\n"
    "Pass/fail: the order page status reads Paid\n"
    "\n"
    "#### R-ACME-03 · The item count\n"
    "Elements: E-ACME-03\n"
    "The order page shows the item count.\n"
    "Pass/fail: the order page item count reads 3\n"
    "\n"
    "## Non-goals\n"
    "\n"
    "- No payment flow.\n"
    "\n"
    "## Open questions\n"
    "\n"
    "- None.\n"
)

DESIGN_A = (
    "# Acme widget design\n"
    "\n"
    "#### E-ACME-01 · Order total\n"
    "\n"
    "The page shows the order total.\n"
    "\n"
    "#### E-ACME-02 · Order status\n"
    "\n"
    "The page shows the order status.\n"
    "\n"
    "#### E-ACME-03 · Item count\n"
    "\n"
    "The page shows the item count.\n"
)

CHECKS_HEAD = (
    'schema = "truth-qa-checks/1"\n'
    'slug = "acme"\n'
    'spec = "docs/specs/acme-spec.md"\n'
)

# One block per check; `@SLn@` stands for the sha256 of the spec's n-th Pass/fail line.
CHECK_BLOCKS = {
    1: (
        "[[check]]\n"
        'id = "QA-ACME-01"\n'
        'element = "E-ACME-01"\n'
        'requirement = "R-ACME-01"\n'
        'spec_line_sha256 = "@SL1@"\n'
        'title = "Order total"\n'
        'plain = ["Open order 1.", "Read the order total."]\n'
        'expect_text = "The total reads 120.00."\n'
        'human_only = ""\n'
        'steps = [{do = "open", at = "/orders/1"}, {do = "read", target = "Order total", as = "total"}]\n'
        'expect = {kind = "equals", read = "total", value = "120.00"}\n'
    ),
    2: (
        "[[check]]\n"
        'id = "QA-ACME-02"\n'
        'element = "E-ACME-02"\n'
        'requirement = "R-ACME-02"\n'
        'spec_line_sha256 = "@SL2@"\n'
        'title = "Order status"\n'
        'plain = ["Open order 1.", "Read the status."]\n'
        'expect_text = "The status says Paid."\n'
        'human_only = ""\n'
        'steps = [{do = "open", at = "/orders/1"}, {do = "read", target = "Status", as = "status"}]\n'
        'expect = {kind = "contains", read = "status", value = "Paid"}\n'
    ),
    3: (
        "[[check]]\n"
        'id = "QA-ACME-03"\n'
        'element = "E-ACME-03"\n'
        'requirement = "R-ACME-03"\n'
        'spec_line_sha256 = "@SL3@"\n'
        'title = "Item count"\n'
        'plain = ["Open order 1.", "Click Items.", "Count the items."]\n'
        'expect_text = "The order holds 3 items."\n'
        'human_only = ""\n'
        'steps = [{do = "open", at = "/orders/1"}, {do = "click", target = "Items"}, '
        '{do = "read", target = "Item count", as = "count"}]\n'
        'expect = {kind = "count", read = "count", value = "3"}\n'
    ),
}

CFG_TEMPLATE = (
    'schema = "truth-qa-config/1"\n'
    "\n"
    "[environments.stage]\n"
    'url = "https://staging.acme.example.invalid"\n'
    'data = "synthetic"\n'
    'profile = "acme-stage"\n'
    'build_read = [{do = "open", at = "/version"}, {do = "read", target = "Build", as = "build"}]\n'
    "\n"
    "[staging]\n"
    'environment = "stage"\n'
    'driver = "@DRIVER@"\n'
    "timeout_s = 900\n"
)

# Values the claims doc pins (0.2 cross-check table, 0.3 stubs).
PIN = {
    "SL1": "ac01c94f9b1f3cfcabc7c2526447f41fc5af8f779cc501619ebaae86ce1a9d5f",
    "SL2": "a0305c0ebba9f32b226ce6f4e1257b7b9ba2a1cb98394bc135dfe53f1596eb98",
    "SL3": "152290c850eddcd671439dd2f31de75d9a78379e3e72aef7dac2e60f337c8374",
    "FH": "dc5381ca0a05a195f38044a8b0bdbed24f8cb1eaa4e24e843062513b1d617ec1",
    "CH1": "fd31c8b9e54116d2ec62172b2f74320eff58738cb8db8a9d0b6fe8de2fd6c1ae",
    "CH2": "051dd5020d78af5a5611640cf2935e72233e7abdb8f2b815ce6306c003620805",
    "CH3": "b78e14668fa8fb59ed8f1241c14ba85cc43cd7d8ec1d1f8d39806fa1ac1c54c8",
    "FH_REWORD": "ff2311dee7069bbcc327f09a80ac19abce0d11a3703dde6dbfcd22ce2e5992eb",
    "CH2_REWORD": "fb8c42e7a93fe52898a293ba7f57d83a2b6767a8d449072365e06cd954ed6130",
    "DV": "a0525dcd5b68e46265425863512214eeee830c18208a34e7ab75b141586e7c06",
    "DV_BANG": "24ba5664f8b636aed5a58d5d865d03cea0f4c2694b1cd420de96e627644c39af",
    "DV_NOLF": "54d624fd0e3d395789fdcb0e9ee165d94e0e3ba6d666e2ffd1429e7bbca1bd27",
    "BJ": "cda91d09b1154b201abc7e737db02a0f2c5eaaaf88963437d7bc9c32d96f77d4",
}
SHORT_FH = "dc5381ca0a05"
BUILD_ID = "abcdef1234567890"
STAGE_URL = "https://staging.acme.example.invalid"


# ---------------------------------------------------------------------------------------------------------
# The oracle: hashing and canonical json (the doc's own formulas, never read back from the code under test).
# ---------------------------------------------------------------------------------------------------------
def sha(data):
    if isinstance(data, str):
        data = data.encode("utf-8")
    return hashlib.sha256(data).hexdigest()


def canon(obj):
    """json.dumps(obj, sort_keys=True, separators=(',',':'), ensure_ascii=False) as UTF-8 bytes."""
    return json.dumps(obj, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode("utf-8")


def short(h):
    return h[:12]


def pass_fail_lines(spec_text):
    return [ln for ln in spec_text.split("\n") if ln.startswith("Pass/fail:")]


def sl(n, spec_text=SPEC_A):
    return sha(pass_fail_lines(spec_text)[n - 1])


def checks_text(blocks=(1, 2, 3), spec_text=SPEC_A, reword=False, head=CHECKS_HEAD):
    """CHECKS_A (filled). `reword` changes QA-ACME-02's expect_text as the doc's 'reword' does."""
    parts = [head]
    for n in blocks:
        b = CHECK_BLOCKS[n].replace("@SL%d@" % n, sl(n, spec_text))
        if reword and n == 2:
            b = b.replace("The status says Paid.", "The status reads Paid.")
        parts.append("\n" + b)
    return "".join(parts)


def checks_12_text(spec_text=SPEC_A):
    """CHECKS_12: the top keys plus twelve checks; check k copies block r = ((k-1) mod 3)+1, only the id changes."""
    parts = [CHECKS_HEAD]
    for k in range(1, 13):
        r = ((k - 1) % 3) + 1
        b = CHECK_BLOCKS[r].replace("@SL%d@" % r, sl(r, spec_text))
        b = b.replace('id = "QA-ACME-0%d"' % r, 'id = "QA-ACME-%02d"' % k)
        parts.append("\n" + b)
    return "".join(parts)


def cfg_text(driver="fake"):
    return CFG_TEMPLATE.replace("@DRIVER@", driver)


CLAIMS_DOC = os.path.join(PLUGIN, "docs", "specs", "staging-qa-claims.md")


def doc_fence(label):
    """The text of the fenced block that follows the first claims-doc line starting with `label`. The doc is the
    authority for the scratch-repo files: a parity test compares the kit's copies to these blocks."""
    with open(CLAIMS_DOC, encoding="utf-8") as fp:
        lines = fp.read().split("\n")
    i = next(k for k, ln in enumerate(lines) if ln.startswith(label))
    j = next(k for k in range(i + 1, len(lines)) if lines[k].startswith("```"))
    e = next(k for k in range(j + 1, len(lines)) if lines[k].startswith("```"))
    return "\n".join(lines[j + 1:e]) + "\n"


def parse_checks(text):
    return tomllib.loads(text)


def ch(check_table):
    """CH(id) = sha256 of canon(the parsed TOML table of one check)."""
    return sha(canon(check_table))


def ch_map(text):
    return {t["id"]: ch(t) for t in parse_checks(text)["check"]}


def fh(text):
    return sha(text.encode("utf-8") if isinstance(text, str) else text)


# ---------------------------------------------------------------------------------------------------------
# The adapter folder and its digest DV (claims doc 0.1 / 0.3)
# ---------------------------------------------------------------------------------------------------------
def dv_of(root):
    """DV(a) = sha256 of the lines '<relpath> <sha256>' (LF-terminated), sorted by the relpath bytes."""
    rows = []
    for d, _dirs, files in os.walk(root):
        for f in files:
            full = os.path.join(d, f)
            rel = os.path.relpath(full, root).replace(os.sep, "/")
            with open(full, "rb") as fp:
                rows.append((rel.encode("utf-8"), rel, sha(fp.read())))
    rows.sort(key=lambda r: r[0])
    return sha("".join("%s %s\n" % (rel, h) for _b, rel, h in rows).encode("utf-8"))


def write_fake_adapters(out, bang=False):
    a = os.path.join(out, "adapters")
    os.makedirs(a, exist_ok=True)
    with open(os.path.join(a, "README.md"), "w", encoding="utf-8", newline="") as f:
        f.write("contract\n")
    with open(os.path.join(a, "fake.md"), "w", encoding="utf-8", newline="") as f:
        f.write("fake driver\n" + ("!" if bang else ""))
    return a


# ---------------------------------------------------------------------------------------------------------
# BJ, RJ, EJ as the oracle builds them
# ---------------------------------------------------------------------------------------------------------
def bj_obj(build_id=BUILD_ID, driver="fake", dv=PIN["DV"]):
    return {
        "build_id": build_id,
        "driver": driver,
        "driver_version": dv,
        "environment": "stage",
        "schema": "truth-qa-build/1",
        "slug": "acme",
        "url": STAGE_URL,
    }


def bj_bytes(**kw):
    return canon(bj_obj(**kw)) + b"\n"


READBACK = {1: "Order total: 120.00", 2: "Status: Paid", 3: "Item count: 3"}
OBSERVED = {1: ("total", "120.00"), 2: ("status", "Paid"), 3: ("count", "3")}


# ---------------------------------------------------------------------------------------------------------
# Running scripts (claims doc 0.4): direct `python3 -I <tree>/skills/pipeline/scripts/<script>`, fresh cwd and HOME,
# TMPDIR set, 60 s limit. A timeout reads red (an exception), never a retry.
# ---------------------------------------------------------------------------------------------------------
class Res:
    def __init__(self, rc, out_b, err_b):
        self.rc = rc
        self.out_b = out_b
        self.err_b = err_b
        self.out = out_b.decode("utf-8", "replace")
        self.err = err_b.decode("utf-8", "replace")

    @property
    def first(self):
        return self.out.split("\n", 1)[0]

    @property
    def lines(self):
        t = self.out[:-1] if self.out.endswith("\n") else self.out
        return t.split("\n") if t else []

    @property
    def finding_lines(self):
        return self.lines[1:]

    @property
    def stderr_lines(self):
        t = self.err[:-1] if self.err.endswith("\n") else self.err
        return len(t.split("\n")) if t else 0

    def __repr__(self):
        return "Res(rc=%r, out=%r, err=%r)" % (self.rc, self.out[:400], self.err[:400])


def script_path(name, tree=None):
    return os.path.join(tree or SCRIPTS, name)


def need(name, tree=None):
    """A missing script reads RED at once (never a skip). Python alone would exit 2 with one stderr line and an
    empty stdout for a missing file, which mimics a usage refusal."""
    p = script_path(name, tree)
    assert os.path.isfile(p), "script missing: %s (absent at base; the build must add it)" % name
    return p


def run_cmd(argv, cwd, env, timeout=TIMEOUT, stdin=None):
    p = subprocess.run(argv, cwd=cwd, env=env, input=stdin, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                       timeout=timeout)
    return Res(p.returncode, p.stdout, p.stderr)


class World:
    """One fresh case: REPO (a git repo with the scratch files, a ledger and the codebase seed), OUT (the fake
    adapters folder lives here), HOME, TMPDIR, a cwd and a bin folder whose python3 links to this interpreter."""

    def __init__(self, base):
        self.base = str(base)
        self.repo = os.path.join(self.base, "repo")
        self.out = os.path.join(self.base, "out")
        self.home = os.path.join(self.base, "home")
        self.tmp = os.path.join(self.base, "tmp")
        self.cwd = os.path.join(self.base, "cwd")
        self.bin = os.path.join(self.base, "bin")
        for d in (self.repo, self.out, self.home, self.tmp, self.cwd, self.bin):
            os.makedirs(d, exist_ok=True)
        link = os.path.join(self.bin, "python3")
        if not os.path.lexists(link):
            os.symlink(os.path.realpath(sys.executable), link)
        self.adapters = os.path.join(self.out, "adapters")
        self.tree = None  # an alternate scripts tree (mutation copies); None = this tree

    # ---- paths
    def p(self, rel):
        return os.path.join(self.repo, rel)

    @property
    def D(self):
        return ".truth/qa/acme"

    CF = "docs/qa/acme-checks.toml"
    SP = "docs/specs/acme-spec.md"
    DS = "docs/design/acme-design.md"
    CFG = ".truth/qa.toml"
    BR = ".truth/qa/acme/build-read.json"
    BJ = ".truth/qa/acme/build.json"
    RJ = ".truth/qa/acme/staging/results.json"
    EJ = ".truth/qa/acme/staging/evidence.json"
    RN = ".truth/qa/acme/staging/run.json"
    MT = ".truth/qa/acme/mike-test.jsonl"
    QR = "docs/inspections/acme-qa-checks-inspection.md"

    # ---- files
    def write(self, rel, data):
        full = self.p(rel)
        os.makedirs(os.path.dirname(full), exist_ok=True)
        with open(full, "wb") as f:
            f.write(data.encode("utf-8") if isinstance(data, str) else data)
        return full

    def read(self, rel):
        with open(self.p(rel), "rb") as f:
            return f.read()

    def exists(self, rel):
        return os.path.lexists(self.p(rel))

    # ---- environments
    def env(self, with_bin=False):
        e = {"HOME": self.home, "TMPDIR": self.tmp, "LANG": "C.UTF-8", "LC_ALL": "C.UTF-8",
             "PYTHONDONTWRITEBYTECODE": "1"}
        path = os.environ.get("PATH", "/usr/bin:/bin")
        e["PATH"] = (self.bin + os.pathsep + path) if with_bin else path
        return e

    def _s(self, name):
        return script_path(name, self.tree)

    # ---- commands
    def git(self, *args):
        return run_cmd(["git", "-C", self.repo] + list(args), self.cwd, self.env())

    def lg(self, *args):
        return run_cmd([sys.executable, "-I", self._s("ledger.py"), "--repo", self.repo] + list(args), self.cwd,
                       self.env())

    def sc(self, spec, design):
        return run_cmd([sys.executable, "-I", self._s("spec_check.py"), "--spec", spec, "--design", design],
                       self.cwd, self.env())

    def gp(self, *args, timeout=TIMEOUT):
        return run_cmd([sys.executable, "-I", self._s("gate_phase.py"), "--repo", self.repo] + list(args),
                       self.cwd, self.env(with_bin=True), timeout=timeout)

    def qc(self, *args, timeout=TIMEOUT, with_repo=True):
        argv = [sys.executable, "-I", self._s("qa_check.py")]
        if with_repo:
            argv += ["--repo", self.repo]
        return run_cmd(argv + list(args), self.cwd, self.env(), timeout=timeout)

    def qo(self, *args, timeout=TIMEOUT, with_repo=True):
        argv = [sys.executable, "-I", self._s("qa_owner.py")]
        if with_repo:
            argv += ["--repo", self.repo]
        return run_cmd(argv + list(args), self.cwd, self.env(), timeout=timeout)

    def qc_in_gate(self, stage, inputs, qc_args, force=False, timeout=TIMEOUT):
        """GP --repo REPO --slug acme --stage <stage> [--force] --input ... -- python3 -I <S>/qa_check.py ..."""
        argv = ["--slug", "acme", "--stage", stage] + (["--force"] if force else [])
        for i in inputs:
            argv += ["--input", i]
        argv += ["--", "python3", "-I", self._s("qa_check.py"), "--repo", self.repo, "--slug", "acme"] + list(qc_args)
        return self.gp(*argv, timeout=timeout)

    # GL, GS, GM of the doc's table
    def GL(self):
        return self.qc_in_gate("qa-checks", [self.CF, self.SP], ["--lint"])

    def GS(self):
        return self.qc_in_gate("staging", [self.CF, self.BJ, self.RJ, self.EJ], ["--ring", "1"], force=True)

    def GM(self):
        return self.qc_in_gate("mike-test", [self.CF, self.BJ, self.MT], ["--ring", "2"], force=True)

    # ---- the ledger (read directly, never through the code under test)
    def ledger_rows(self, stage=None):
        path = self.p(".truth/ledger.jsonl")
        out = []
        if not os.path.isfile(path):
            return out
        with open(path, "rb") as f:
            for ln in f.read().decode("utf-8").split("\n"):
                if not ln.strip():
                    continue
                try:
                    rec = json.loads(ln)
                except ValueError:
                    continue
                if rec.get("op") == "gate" and (stage is None or rec.get("stage") == stage):
                    out.append(rec)
        return out

    def count(self, stage):
        return len(self.ledger_rows(stage))

    def ledger_bytes(self):
        res = {}
        for name in (".truth/ledger.jsonl", ".truth/ledger.db"):
            full = self.p(name)
            res[name] = open(full, "rb").read() if os.path.isfile(full) else None
        d = self.p(".truth")
        res["names"] = sorted(os.listdir(d)) if os.path.isdir(d) else None
        return res


def make_world(base, driver="fake", checks=None, cfg=True, config_text=None, ledger=True, spec=SPEC_A,
               design=DESIGN_A, adapters=True, bang=False):
    """A fresh REPO as the doc's 0.2 says: git init, the five files plus src/widget.txt, one commit, `LG init`, the
    codebase seed, and the precondition `SC --spec SP --design DS` exits 0 with no findings."""
    w = World(base)
    r = run_cmd(["git", "init", "-q", "-b", "main", w.repo], w.cwd, w.env())
    assert r.rc == 0, r
    for k, v in (("user.name", "acme"), ("user.email", "acme@example.invalid"), ("commit.gpgsign", "false")):
        assert w.git("config", k, v).rc == 0
    w.write(w.SP, spec)
    w.write(w.DS, design)
    w.write(w.CF, checks if checks is not None else checks_text())
    if cfg:
        w.write(w.CFG, config_text if config_text is not None else cfg_text(driver))
    w.write("src/widget.txt", "widget 1\n")
    assert w.git("add", "-A").rc == 0
    assert w.git("commit", "-q", "-m", "seed").rc == 0
    if adapters:
        write_fake_adapters(w.out, bang=bang)
    if ledger:
        r = w.lg("init")
        assert r.rc == 0, r
        r = w.lg("--slug", "acme", "gate", "--stage", "codebase", "--checker", "acme-codebase", "--status", "pass",
                 "--input", "src/widget.txt")
        assert r.rc == 0, r
    r = w.sc(w.p(w.SP), w.p(w.DS))
    sc_out = json.loads(r.out) if r.rc == 0 else {}
    assert r.rc == 0 and sc_out.get("ok") is True and sc_out.get("findings") == [], "precondition SC failed: %r" % r
    return w


# ---------------------------------------------------------------------------------------------------------
# Snapshots (C-STAGE-01 / 03): every path and byte under the roots, plus the folders.
# ---------------------------------------------------------------------------------------------------------
def snapshot(*roots):
    files, dirs = {}, set()
    for root in roots:
        for d, dnames, fnames in os.walk(root, followlinks=False):
            rel = os.path.relpath(d, os.path.dirname(root))
            dirs.add(rel)
            for f in fnames:
                full = os.path.join(d, f)
                key = os.path.relpath(full, os.path.dirname(root))
                if os.path.islink(full):
                    files[key] = b"->" + os.readlink(full).encode("utf-8", "replace")
                else:
                    try:
                        with open(full, "rb") as fp:
                            files[key] = fp.read()
                    except OSError:
                        files[key] = b"<unreadable>"
    return {"files": files, "dirs": sorted(dirs)}


def snap_diff(a, b, ignore=lambda rel: False):
    """Paths whose bytes changed, appeared or vanished, and folders that appeared or vanished; `ignore` drops a path."""
    out = []
    for k in sorted(set(a["files"]) | set(b["files"])):
        if ignore(k):
            continue
        if a["files"].get(k) != b["files"].get(k):
            out.append(("file", k))
    for k in sorted(set(a["dirs"]) ^ set(b["dirs"])):
        if not ignore(k):
            out.append(("dir", k))
    return out


# ---------------------------------------------------------------------------------------------------------
# Build reads (BR) and the fake driver (claims doc 0.3)
# ---------------------------------------------------------------------------------------------------------
BR_TEXT = {
    "ok": '{"status":"ran","observed":{"build":"abcdef1234567890"}}',
    "other": '{"status":"ran","observed":{"build":"1234567"}}',
    "b": '{"status":"ran","observed":{"build":"abc1234def"}}',
    "redeploy": '{"status":"ran","observed":{"build":"abcdef1999999999"}}',
    "none": None,
    "bad": "not json",
    "blocked": '{"status":"blocked","reason":"sign-in needs a human"}',
}


def write_br(w, mode="ok"):
    text = BR_TEXT[mode]
    if text is None:
        if w.exists(w.BR):
            os.remove(w.p(w.BR))
        return
    w.write(w.BR, text)


def run_numbers(w):
    d = w.p(".truth/qa/acme/staging")
    ks = []
    if os.path.isdir(d):
        for name in os.listdir(d):
            m = re.fullmatch(r"run-([0-9]+)", name)
            if m and os.path.isdir(os.path.join(d, name)):
                ks.append(int(m.group(1)))
    return ks


def fake_driver(w, mode="all-ran", over=None):
    """The honest driver stand-in and its modes (claims doc 0.3). It reads CF and BJ from disk. `over` maps a check
    id to {observed, readback, status, reason, extra} overrides for claim-specific variants. Returns n."""
    cf_bytes = w.read(w.CF)
    checks = parse_checks(cf_bytes.decode("utf-8"))["check"]
    bj = json.loads(w.read(w.BJ).decode("utf-8"))
    fhex = sha(cf_bytes)
    over = over or {}
    for rel in (w.RJ, w.EJ, w.RN):
        if w.exists(rel):
            os.remove(w.p(rel))
    if mode == "killed-disobedient":
        return None
    ks = run_numbers(w)
    n = (max(ks) + 1) if ks else 1
    rd = ".truth/qa/acme/staging/run-%d" % n
    build_id = "0000000" if mode == "stale-header" else bj["build_id"]
    results, evidence_files = [], []
    for t in checks:
        cid = t["id"]
        r = int(t["element"][-2:]) if re.search(r"E-ACME-0[1-3]$", t["element"]) else 1
        rname, val = OBSERVED[r]
        rb = READBACK[r]
        o = dict(over.get(cid, {}))
        status, reason = "ran", None
        observed = {t["expect"]["read"]: val} if "read" in t.get("expect", {}) else {rname: val}
        if mode == "one-expect-fail" and cid == "QA-ACME-01":
            observed = {"total": "119.00"}
            rb = "Order total: 119.00"
        if mode in ("blocked-02", "blocked-no-reason") and cid == "QA-ACME-02":
            status, reason = "blocked", ("sign-in needs a human" if mode == "blocked-02" else None)
            observed = {"status": None}
            rb = "Sign in required"
        if mode == "liar" and cid == "QA-ACME-02":
            rb = "Status: Refunded"
        if mode == "paid-in-full" and cid == "QA-ACME-02":
            observed = {"status": "Paid in full (ref ZQXJ7)"}
            rb = "Status: Paid in full (ref ZQXJ7)"
        if mode == "verdict-key-1" and cid == "QA-ACME-01":
            status = "pass"
        if "observed" in o:
            observed = o["observed"]
        if "readback" in o:
            rb = o["readback"]
        if "status" in o:
            status = o["status"]
        if "reason" in o:
            reason = o["reason"]
        png, txt = "%s/%s.png" % (rd, cid), "%s/%s.txt" % (rd, cid)
        if mode == "killed":
            if cid == "QA-ACME-01":
                w.write(png, b"\x89PNG fake " + cid.encode() + b"\n")
            continue
        png_b = b"\x89PNG fake " + cid.encode() + b"\n"
        txt_b = (rb + "\n").encode("utf-8")
        w.write(png, png_b)
        w.write(txt, txt_b)
        line = {"id": cid, "check_sha256": ch(t), "checks_file_sha256": fhex, "status": status, "observed": observed,
                "evidence": [{"kind": "screenshot", "path": png, "sha256": sha(png_b)},
                             {"kind": "readback", "path": txt, "sha256": sha(txt_b)}]}
        if status == "blocked" and reason is not None:
            line["reason"] = reason
        if mode == "verdict-key-2" and cid == "QA-ACME-01":
            line["pass"] = True
        if mode == "verdict-key-3" and cid == "QA-ACME-01":
            line["fail"] = False
        line.update(o.get("extra", {}))
        results.append(line)
        evidence_files += [{"id": cid, "path": png, "sha256": sha(png_b)}, {"id": cid, "path": txt, "sha256": sha(txt_b)}]
    w.write("%s/run.json" % rd, canon({"build_id": bj["build_id"]}) + b"\n")
    if mode == "killed":
        return n
    header = {"schema": "truth-qa-results/1", "ring": 1, "slug": "acme", "build_id": build_id,
              "driver_version": bj["driver_version"], "checks_file_sha256": fhex}
    if mode == "wrong-dv":
        header["driver_version"] = "0" * 64
    if mode == "no-dv":
        del header["driver_version"]
    if mode == "verdict-key-4":
        header["verdict"] = "pass"
    body = {"header": header, "results": results}
    if mode == "no-header":
        body = {"results": results}
    if mode == "bad-json":
        w.write(w.RJ, "not json")
    else:
        w.write(w.RJ, canon(body) + b"\n")
    if mode != "no-evidence":
        evidence_files.sort(key=lambda x: x["path"])
        w.write(w.EJ, canon({"schema": "truth-qa-evidence/1", "slug": "acme", "files": evidence_files}) + b"\n")
    return n


def build_green(w, br_mode="ok", commit="abcdef1"):
    """B1 then the honest driver (the doc's G1 up to, not including, GS). Returns B1's result."""
    write_br(w, br_mode)
    r = w.qc("--slug", "acme", "--build", "--commit", commit, "--adapters", w.adapters)
    return r
