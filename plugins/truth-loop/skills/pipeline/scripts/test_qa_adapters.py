"""Lane qa-adapters of the staging QA tests: C-STAGE-19 and C-STAGE-20 of docs/specs/staging-qa-claims.md (R-STAGE-13, R-STAGE-14).

  C-STAGE-19  the driver name resolves to one file in one folder, found by the script's own location (rows 19a-19f)
  C-STAGE-20  the contract names the shape and the forbidden acts, and no adapter output carries a verdict (rows 20a-20e)

Live tests:
  - rows 19b-19f run `qa_check.py --build` (absent at base, so they read RED); row 19a lists the adapters folder
    (absent at base, RED);
  - rows 20a, 20b, 20c, 20d-email and 20e read the two adapter files (absent at base, RED); 20e also runs the real
    agnostic_check.py on a temp root;
  - row 20d-pw holds at base per the claim (`pipeline.workflow.js` names no adapter), so it reads GREEN today. The
    planted variant below shows the row can say NO.
Offline tests read the stored known-bad fixtures (fixtures/known-bad/<claim id>.qa-adapters.json): the verdict says
NO on every modelled mutant, a verdict that accepts everything reads red, a patch that hits nothing reads as an
error, the stored file equals the scenario. Planted variants (a fenced `status: pass` in the contract, a prose
`verdict` with no forbidding word, `openclaw` in the workflow, `adapters` in agnostic_check's skip set) run the real
checks on copies and must turn them red, after the same checks read green on an untouched clean pair.

Reading used for the claims (open questions are listed in the hand-off report): a token is a whole word, matched
case-sensitively, with no letter, digit or underscore on either side; the fenced-block scan treats a block with no
closing line as open to the end of the file.

Run:   nice -n 19 python3 -m pytest -q test_qa_adapters.py -p no:cacheprovider --basetemp=<dir>
Regen: python3 test_qa_adapters.py --regen
Tree under test: this tree, or the one named by the QA_TREE variable (the kit's mutation hook).
"""
import json
import os
import re
import shutil
import stat
import subprocess
import sys

import pytest

import qa_kit as K
import qa_proof as P

LANE = "qa-adapters"
QCS = "qa_check.py"
AGS = "agnostic_check.py"
PWS = "pipeline.workflow.js"
S = ["--slug", "acme"]

# The tree under test: skills/pipeline/scripts sits three folders below it (the kit's SCRIPTS follows QA_TREE).
TREE = os.path.dirname(os.path.dirname(os.path.dirname(K.SCRIPTS)))
SKILLS = os.path.join(TREE, "skills")
ADP = os.path.join(SKILLS, "pipeline", "adapters")
ADP_FILES = ["README.md", "openclaw.md"]

BJ_REL = ".truth/qa/acme/build.json"
BJ_ABS = "@REPO@/" + BJ_REL
B_NOADP = S + ["--build", "--commit", "abcdef1"]
B_ADP = B_NOADP + ["--adapters", "@OUT@/adapters"]
B1_FIRST = "build ok %s driver_version=%s" % (K.BUILD_ID, K.PIN["DV"][:12])
B1_OUT = B1_FIRST + "\ntimeout_s=900\n"

# Literals of C-STAGE-20 (claims doc, the Check lines 20a-20d); the guards below compare them with the doc.
TOKENS = ["steps", "url", "profile", "id", "status", "observed", "evidence", "ran", "blocked", "reason", "secret",
          "consent"]
PAT_KEY = r'"(pass|fail|passed|failed)"\s*:'
PAT_VERDICT = r"verdict"
PAT_STATUS = r"""\bstatus\b["']?\s*[:=]\s*["']?(?:pass|fail|passed|failed)\b"""
PAT_GREP = r'"(pass|fail|passed|failed)"|verdict'
PAT_FORBID = r"\b(?:never|no|not)\b"
PAT_EMAIL = r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}"
GREP_TIMEOUT = 30


# ---------------------------------------------------------------------------------------------------------
# Small readers (the test's own eyes: never the code under test)
# ---------------------------------------------------------------------------------------------------------
def _reg_nonempty(path):
    try:
        st = os.lstat(path)
    except OSError:
        return False
    return stat.S_ISREG(st.st_mode) and st.st_size >= 1


def _text(path):
    if not _reg_nonempty(path):
        return None
    with open(path, encoding="utf-8", errors="replace", newline="") as fp:
        return fp.read()


def _lines(text):
    return text.split("\n")


def _fenced(text):
    """The 1-based numbers of the lines inside a fenced block: between two lines that start with three backticks
    (the fence lines themselves stay out). A block with no closing line runs to the end of the text."""
    inside, on = set(), False
    for n, ln in enumerate(_lines(text), 1):
        if ln.startswith("```"):
            on = not on
            continue
        if on:
            inside.add(n)
    return inside


def _token(tok):
    return re.compile(r"(?<![A-Za-z0-9_])" + re.escape(tok) + r"(?![A-Za-z0-9_])")


def _grep(argv, path):
    """The real grep, 30 s, returns (exit, stdout). A missing grep or a timeout reads red (an exception)."""
    p = subprocess.run(argv + [path], stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=GREP_TIMEOUT)
    return p.returncode, p.stdout.decode("utf-8", "replace")


def _dv(folder):
    """The oracle DV of a folder, or None when the folder is absent or holds no file (never the digest of nothing)."""
    if not os.path.isdir(folder):
        return None
    if not any(files for _d, _dirs, files in os.walk(folder)):
        return None
    return K.dv_of(folder)


# ---------------------------------------------------------------------------------------------------------
# The checks of C-STAGE-20, each over a folder / file the caller names (so a planted copy can be read too)
# ---------------------------------------------------------------------------------------------------------
def f_listing(adp, **_):
    if not os.path.isdir(adp):
        return {"listing": None, "two_regular_nonempty": False}
    return {"listing": sorted(os.listdir(adp)),
            "two_regular_nonempty": all(_reg_nonempty(os.path.join(adp, n)) for n in ADP_FILES)}


def _pass_fail_banned(text):
    """The README states that the driver returns no pass or fail field (R-STAGE-13: "it returns no pass or fail
    field."). Whitespace may fall between the words; case does not count."""
    return re.search(r"returns\s+no\s+pass\s+or\s+fail\s+field", text, re.IGNORECASE) is not None


def f_20a(adp, **_):
    text = _text(os.path.join(adp, "README.md"))
    if text is None:
        return {"readme_present": False, "missing_tokens": list(TOKENS), "pass_fail_forbidden": False}
    return {"readme_present": True, "missing_tokens": [t for t in TOKENS if not _token(t).search(text)],
            "pass_fail_forbidden": _pass_fail_banned(text)}


def f_20b(adp, **_):
    read, hits = [], []
    for name in ADP_FILES:
        text = _text(os.path.join(adp, name))
        if text is None:
            continue
        read.append(name)
        inside = _fenced(text)
        for n, ln in enumerate(_lines(text), 1):
            if n in inside and any(re.search(p, ln, re.I) for p in (PAT_KEY, PAT_VERDICT, PAT_STATUS)):
                hits.append("%s:%d" % (name, n))
    return {"files_read": read, "fence_hits": hits}


def f_20c(adp, **_):
    path = os.path.join(adp, "openclaw.md")
    text = _text(path)
    if text is None:
        return {"openclaw_present": False, "grep_ok": False, "grep_hits_in_fence": [],
                "grep_hits_without_forbid": []}
    rc, out = _grep(["grep", "-n", "-i", "-E", PAT_GREP], path)
    inside, in_fence, bare = _fenced(text), [], []
    for ln in out.split("\n"):
        m = re.match(r"(\d+):(.*)$", ln)
        if not m:
            continue
        n = int(m.group(1))
        if n in inside:
            in_fence.append(n)
        if not re.search(PAT_FORBID, m.group(2), re.I):
            bare.append(n)
    return {"openclaw_present": True, "grep_ok": rc in (0, 1), "grep_hits_in_fence": in_fence,
            "grep_hits_without_forbid": bare}


def f_20d_pw(pw, **_):
    if not os.path.isfile(pw):
        return {"pw_present": False, "pw_openclaw_count": None}
    rc, out = _grep(["grep", "-c", "openclaw"], pw)
    return {"pw_present": True, "pw_openclaw_count": out.strip() if rc in (0, 1) else None}


def f_20d_email(adp, **_):
    read, hits = [], []
    for name in ADP_FILES:
        text = _text(os.path.join(adp, name))
        if text is None:
            continue
        read.append(name)
        for n, ln in enumerate(_lines(text), 1):
            if re.search(PAT_EMAIL, ln):
                hits.append("%s:%d" % (name, n))
    return {"files_read": read, "email_matches": hits}


def f_20e(adp, ags, out, **_):
    """A temp root `<out>/agn` holding a copy of the adapters folder at skills/pipeline/adapters/ and one plain
    marker file (so a skipped folder cannot turn the run into 'zero text files'), a deny list `<out>/deny.txt`."""
    fields = {"adp_present": False, "clean_exit": None, "clean_hits_literal": False, "planted_exit": None,
              "planted_hit_files": None}
    if not os.path.isdir(adp) or not _reg_nonempty(os.path.join(adp, "openclaw.md")):
        return fields
    fields["adp_present"] = True
    root = os.path.join(out, "agn")
    dest = os.path.join(root, "skills", "pipeline", "adapters")
    os.makedirs(os.path.dirname(dest))
    shutil.copytree(adp, dest)
    with open(os.path.join(root, "NOTES.txt"), "w", encoding="utf-8", newline="") as fp:
        fp.write("plain notes\n")
    deny = os.path.join(out, "deny.txt")
    with open(deny, "w", encoding="utf-8", newline="") as fp:
        fp.write("acmecorp\n")
    env = {"PATH": os.environ.get("PATH", "/usr/bin:/bin"), "HOME": out, "LANG": "C.UTF-8", "LC_ALL": "C.UTF-8",
           "PYTHONDONTWRITEBYTECODE": "1"}
    argv = [sys.executable, "-I", ags, "--root", root, "--deny", deny]
    r1 = K.run_cmd(argv, out, env)
    fields["clean_exit"] = r1.rc
    fields["clean_hits_literal"] = '"hits": []' in r1.out
    target = os.path.join(dest, "openclaw.md")
    with open(target, "rb") as fp:
        data = fp.read()
    with open(target, "wb") as fp:
        fp.write(data + (b"" if data.endswith(b"\n") else b"\n") + b"see acmecorp\n")
    r2 = K.run_cmd(argv, out, env)
    fields["planted_exit"] = r2.rc
    try:
        fields["planted_hit_files"] = [h["file"] for h in json.loads(r2.out)["hits"]]
    except (ValueError, KeyError, TypeError):
        fields["planted_hit_files"] = None
    return fields


CHECKS = {"listing": f_listing, "20a": f_20a, "20b": f_20b, "20c": f_20c, "20d-pw": f_20d_pw,
          "20d-email": f_20d_email, "20e": f_20e}


# ---------------------------------------------------------------------------------------------------------
# Acts. A file-only act reads the tree under test; a QC act runs `qa_check.py --build` in a scratch repo.
# ---------------------------------------------------------------------------------------------------------
class FW:
    """A world with no repo content: a file-only row needs only a folder to write in."""

    def __init__(self, base):
        self.base = str(base)
        self.repo = os.path.join(self.base, "repo")
        self.out = os.path.join(self.base, "out")
        for d in (self.repo, self.out):
            os.makedirs(d, exist_ok=True)


def act_adp(w, which):
    fields = CHECKS[which](adp=ADP, pw=K.script_path(PWS), ags=K.script_path(AGS), out=w.out)
    r = K.Res(0, b"", b"")
    r.obs_extra = {"fields": fields}
    return r


def _bj_obj(w):
    path = w.p(w.BJ)
    if not os.path.isfile(path):
        return None
    try:
        with open(path, "rb") as fp:
            return json.loads(fp.read().decode("utf-8"))
    except ValueError:
        return {}


def _qc_fields(w, rows0, r, oracle):
    obj = _bj_obj(w)
    obj = obj if isinstance(obj, dict) else {}
    return {"bj_present": os.path.lexists(w.p(w.BJ)),
            "rows_added": len(w.ledger_rows()) - rows0,
            "bj_driver": obj.get("driver"),
            "dv_equals_oracle": oracle is not None and obj.get("driver_version") == oracle,
            "first_ends_dv12": oracle is not None and r.first.endswith("driver_version=" + oracle[:12])}


def act_qcx(w, oracle_key, *args):
    """QC from the case's own cwd; oracle_key `tree` = the DV of the tree's shipped adapters folder."""
    rows0 = len(w.ledger_rows())
    r = w.qc(*args)
    f = _qc_fields(w, rows0, r, _dv(ADP) if oracle_key == "tree" else None)
    f["shipped_without_fake"] = os.path.isdir(ADP) and not os.path.lexists(os.path.join(ADP, "fake.md"))
    f["ghost_is_dir"] = os.path.isdir(os.path.join(w.out, "adapters", "ghost.md"))
    f["missing_is_absent"] = not os.path.lexists(os.path.join(w.out, "missing"))
    r.obs_extra = {"fields": f}
    return r


def act_qcdecoy(w, *args):
    """19d: cwd = decoy/scripts, a decoy adapters folder with fake.md beside it, PATH starting with that cwd."""
    dec = os.path.join(w.out, "decoy")
    scripts = os.path.join(dec, "scripts")
    os.makedirs(scripts)
    os.makedirs(os.path.join(dec, "adapters"))
    with open(os.path.join(dec, "adapters", "fake.md"), "w", encoding="utf-8", newline="") as fp:
        fp.write("fake driver\n")
    env = w.env()
    env["PATH"] = scripts + os.pathsep + env["PATH"]
    rows0 = len(w.ledger_rows())
    r = K.run_cmd([sys.executable, "-I", K.script_path(QCS, w.tree), "--repo", w.repo] + list(args), scripts, env)
    f = _qc_fields(w, rows0, r, None)
    f["decoy_ready"] = os.path.isfile(os.path.join(dec, "adapters", "fake.md")) and os.path.isdir(scripts)
    f["path_starts_decoy"] = env["PATH"].startswith(scripts + os.pathsep)
    f["shipped_without_fake"] = os.path.isdir(ADP) and not os.path.lexists(os.path.join(ADP, "fake.md"))
    r.obs_extra = {"fields": f}
    return r


def act_qccopy(w, *args):
    """19e: a full copy of the skills tree at <out>/copy/skills, plus its adapters/fake.md; the copy's own QC runs."""
    assert os.path.isdir(SKILLS), "the tree under test has no skills folder: %s" % SKILLS
    copy = os.path.join(w.out, "copy", "skills")
    shutil.copytree(SKILLS, copy, ignore=shutil.ignore_patterns("__pycache__", "*.pyc"))
    adp = os.path.join(copy, "pipeline", "adapters")
    os.makedirs(adp, exist_ok=True)
    with open(os.path.join(adp, "fake.md"), "w", encoding="utf-8", newline="") as fp:
        fp.write("fake driver\n")
    qc = os.path.join(copy, "pipeline", "scripts", QCS)
    assert os.path.isfile(qc), "the copied tree holds no %s" % QCS
    rows0 = len(w.ledger_rows())
    r = K.run_cmd([sys.executable, "-I", qc, "--repo", w.repo] + list(args), w.cwd, w.env())
    f = _qc_fields(w, rows0, r, _dv(adp))
    f["copy_has_fake"] = os.path.isfile(os.path.join(adp, "fake.md"))
    r.obs_extra = {"fields": f}
    return r


XACTS = {"adp": act_adp, "qcx": act_qcx, "qcdecoy": act_qcdecoy, "qccopy": act_qccopy}


def st_cfg(w, ops):
    path = w.p(w.CFG)
    with open(path, encoding="utf-8") as fp:
        text = fp.read()
    with open(path, "w", encoding="utf-8") as fp:
        fp.write(P.apply_ops(text, ops))


def st_ghostdir(w):
    """A folder named like a driver file: <out>/adapters/ghost.md/ (a folder, not a file)."""
    os.makedirs(os.path.join(w.out, "adapters", "ghost.md"))


def st_fakecase(w):
    """A driver file whose name starts with a capital letter: <out>/adapters/Fake.md. A file test passes on it on
    any disk, so only the name pattern can refuse the driver Fake."""
    folder = os.path.join(w.out, "adapters")
    os.makedirs(folder, exist_ok=True)
    with open(os.path.join(folder, "Fake.md"), "w", encoding="utf-8") as fp:
        fp.write("# Fake\n")


XSTEPS = {"cfg": st_cfg, "ghostdir": st_ghostdir, "fakecase": st_fakecase}


def _drv(name):
    return [["replace", 'driver = "fake"', 'driver = "%s"' % name]]


# ---------------------------------------------------------------------------------------------------------
# C-STAGE-19 rows. A row stores what the test reads from outside and the same observation of each mutant the
# claims doc names; the verdict must say NO to all of them.
# ---------------------------------------------------------------------------------------------------------
SCEN = {}
REFUSE = {"bj_present": False, "rows_added": 0}


def _built(fields):
    """What a QC that built anyway shows: exit 0, the build lines, BJ on disk."""
    return {"rc": 0, "out": B1_OUT, "err": "", "out_bytes": len(B1_OUT.encode("utf-8")), "err_lines": 0,
            "absent_ok": False, "fields": dict(fields, bj_present=True)}


def _refuse(name, act, setup=(), world=None, extra=None, mut=()):
    """A refusal row: exit 2, the first line begins `no_driver`, BJ absent, no ledger row added."""
    fields = dict(REFUSE, **(extra or {}))
    exp = {"exit": 2, "first_prefix": "no_driver", "absent": BJ_REL, "fields": fields}
    kw = {"absent_path": BJ_ABS}
    if world:
        kw["world"] = world
    return P.RF(name, act, exp, setup=[["br", "ok"]] + [list(x) for x in setup],
                mut=[(m, _built(fields)) for m in mut], **kw)


def _c19():
    rows = []
    a_good = {"listing": list(ADP_FILES), "two_regular_nonempty": True}
    rows.append(P.RF("19a", ["adp", "listing"], {"exit": 0, "fields": a_good},
                     mut=[("third-file-in-adp", {"fields": dict(a_good, listing=ADP_FILES + ["fake.md"])})]))
    b_fields = {"bj_present": True, "rows_added": 0, "bj_driver": "openclaw", "dv_equals_oracle": True,
                "first_ends_dv12": True}
    rows.append(P.RF("19b", ["qcx", "tree"] + B_NOADP, {"exit": 0, "fields": b_fields}, setup=[["br", "ok"]],
                     world={"driver": "openclaw"}))
    rows.append(_refuse("19c", ["qcx", "tree"] + B_NOADP, extra={"shipped_without_fake": True}))
    decoy = {"decoy_ready": True, "path_starts_decoy": True, "shipped_without_fake": True}
    rows.append(_refuse("19d", ["qcdecoy"] + B_NOADP, extra=decoy, mut=["default-folder-from-cwd"]))
    e_fields = {"bj_present": True, "rows_added": 0, "bj_driver": "fake", "dv_equals_oracle": True,
                "first_ends_dv12": True, "copy_has_fake": True}
    rows.append(P.RF("19e", ["qccopy"] + B_NOADP, {"exit": 0, "fields": e_fields}, setup=[["br", "ok"]],
                     mut=[("default-fixed-at-import",
                           {"rc": 2, "out": "no_driver fake\n", "absent_ok": True,
                            "fields": dict(e_fields, bj_present=False, bj_driver=None, dv_equals_oracle=False,
                                           first_ends_dv12=False)})]))
    rows.append(_refuse("19f-nonesuch", ["qcx", "none"] + B_ADP, setup=[["cfg", _drv("nonesuch")]]))
    rows.append(_refuse("19f-ghost", ["qcx", "none"] + B_ADP, setup=[["cfg", _drv("ghost")], ["ghostdir"]],
                        extra={"ghost_is_dir": True}, mut=["exists-instead-of-file-test"]))
    rows.append(_refuse("19f-missing", ["qcx", "none"] + B_NOADP + ["--adapters", "@OUT@/missing"],
                        extra={"missing_is_absent": True}))
    # 19f-missing-shipped: the same missing folder with a driver the SHIPPED folder does serve (openclaw): the folder is
    # the argument when given, so QC never falls back to the shipped folder (19f-missing alone cannot tell: `fake` is
    # in neither folder)
    rows.append(_refuse("19f-missing-shipped", ["qcx", "none"] + B_NOADP + ["--adapters", "@OUT@/missing"],
                        setup=[["cfg", _drv("openclaw")]], extra={"missing_is_absent": True},
                        mut=["missing-folder-falls-back-to-shipped"]))
    # a positive control: the folder named by --adapters does serve a file that exists (an always-refusing QC fails here)
    c_fields = {"bj_present": True, "rows_added": 0, "bj_driver": "fake"}
    rows.append(P.RF("19f-control", ["qcx", "none"] + B_ADP, {"exit": 0, "fields": c_fields}, setup=[["br", "ok"]]))
    # 19g: README.md sits in the shipped folder, so only the name pattern can refuse the driver README
    rows.append(_refuse("19g", ["qcx", "tree"] + B_NOADP, setup=[["cfg", _drv("README")]],
                        mut=["pattern-check-dropped"]))
    # 19h: Fake.md sits in <out>/adapters in exact case, so a file test passes on any disk: only the pattern refuses
    rows.append(_refuse("19h", ["qcx", "none"] + B_ADP, setup=[["cfg", _drv("Fake")], ["fakecase"]],
                        mut=["pattern-check-dropped"]))
    return P.scen("C-STAGE-19", LANE,
                  ["default-folder-from-cwd", "exists-instead-of-file-test", "default-fixed-at-import",
                   "third-file-in-adp", "pattern-check-dropped", "missing-folder-falls-back-to-shipped"], rows)


SCEN["C-STAGE-19"] = _c19()


# ---------------------------------------------------------------------------------------------------------
# C-STAGE-20 rows. `plants` hold the B_f planted variants as data: each is applied to a copy by a test below.
# ---------------------------------------------------------------------------------------------------------
def _file_row(name, which, fields, mut=(), plants=()):
    row = P.RF(name, ["adp", which], {"exit": 0, "fields": fields}, mut=list(mut))
    row["plants"] = list(plants)
    return row


def _c20():
    rows = []
    a = {"readme_present": True, "missing_tokens": [], "pass_fail_forbidden": True}
    rows.append(_file_row("20a", "20a", a,
                          mut=[("readme-missing-token", {"fields": dict(a, missing_tokens=["consent"])}),
                               ("readme-no-pass-fail-ban", {"fields": dict(a, pass_fail_forbidden=False)})],
                          plants=[{"name": "readme-missing-token", "check": "20a", "file": "README.md",
                                   "drop_word": "consent"},
                                  {"name": "readme-no-pass-fail-ban", "check": "20a", "file": "README.md",
                                   "edit": ["It returns no pass or fail field.", "It returns the answer."]}]))
    b = {"files_read": list(ADP_FILES), "fence_hits": []}
    rows.append(_file_row("20b", "20b", b,
                          mut=[("planted-fenced-pass-in-readme", {"fields": dict(b, fence_hits=["README.md:30"])})],
                          plants=[{"name": "planted-fenced-pass-in-readme", "check": "20b", "file": "README.md",
                                   "append": '\n```json\n{"id": "QA-X-01", "status": "pass"}\n```\n'}]))
    c = {"openclaw_present": True, "grep_ok": True, "grep_hits_in_fence": [], "grep_hits_without_forbid": []}
    rows.append(_file_row("20c", "20c", c,
                          mut=[("planted-verdict-prose-no-forbid",
                                {"fields": dict(c, grep_hits_without_forbid=[12])})],
                          plants=[{"name": "planted-verdict-prose-no-forbid", "check": "20c", "file": "openclaw.md",
                                   "append": '\nEach answer holds "verdict": "ok" always.\n'}]))
    d_pw = {"pw_present": True, "pw_openclaw_count": "0"}
    rows.append(_file_row("20d-pw", "20d-pw", d_pw,
                          mut=[("planted-openclaw-in-pw-prompt", {"fields": dict(d_pw, pw_openclaw_count="1")})],
                          plants=[{"name": "planted-openclaw-in-pw-prompt", "check": "20d-pw",
                                   "file": "pipeline.workflow.js",
                                   "append": '\nconst note = "use the openclaw adapter";\n'}]))
    d_em = {"files_read": list(ADP_FILES), "email_matches": []}
    rows.append(_file_row("20d-email", "20d-email", d_em,
                          mut=[("account-in-adapter-file", {"fields": dict(d_em, email_matches=["openclaw.md:3"])})],
                          plants=[{"name": "account-in-adapter-file", "check": "20d-email", "file": "openclaw.md",
                                   "append": "\nSign in as someone@example.invalid first.\n"}]))
    e = {"adp_present": True, "clean_exit": 0, "clean_hits_literal": True, "planted_exit": 1,
         "planted_hit_files": ["skills/pipeline/adapters/openclaw.md"]}
    rows.append(_file_row("20e", "20e", e,
                          mut=[("agnostic-skips-adapters", {"fields": dict(e, planted_exit=0, planted_hit_files=[])})],
                          plants=[{"name": "agnostic-skips-adapters", "check": "20e", "file": AGS,
                                   "edit": ['SKIP_DIRS = {".git", "__pycache__", "node_modules"}',
                                            'SKIP_DIRS = {".git", "__pycache__", "node_modules", "adapters"}']}]))
    return P.scen("C-STAGE-20", LANE,
                  ["planted-fenced-pass-in-readme", "planted-verdict-prose-no-forbid",
                   "planted-openclaw-in-pw-prompt", "agnostic-skips-adapters", "readme-missing-token",
                   "readme-no-pass-fail-ban", "account-in-adapter-file"], rows)


SCEN["C-STAGE-20"] = _c20()


# ---------------------------------------------------------------------------------------------------------
# Live tests. Each runs the stored rows of one claim against the tree under test. Today qa_check.py and the
# adapters folder do not exist, so these read RED at once (never a skip, never a collection error).
# ---------------------------------------------------------------------------------------------------------
def _live(claim, tmp_path, only):
    P.run_live(tmp_path, P.load(claim, LANE), QCS, extra_steps=XSTEPS, extra_acts=XACTS, only=only)


def _live_files(claim, tmp_path, only):
    """Rows that read files (and, for 20e, run the real agnostic_check.py): no scratch repo, a folder to write in."""
    sc = P.load(claim, LANE)
    ran, fails = 0, []
    for row in sc["rows"]:
        if row["name"] not in only:
            continue
        w = FW(os.path.join(str(tmp_path), row["name"]))
        obs = P.act_obs(w, row["act"], extra=XACTS)
        got = P.judge_text(P.fill_exp(row["exp"], w), obs)
        ran += 1
        if got:
            fails.append("%s: %s" % (row["name"], "; ".join(got)))
    assert ran == len(only), "ran %d of the %d rows asked for: %r" % (ran, len(only), only)
    assert not fails, "%d of %d rows failed:\n  " % (len(fails), ran) + "\n  ".join(fails)


def test_row_19a_the_shipped_adapters_folder_holds_exactly_the_contract_and_the_first_adapter(tmp_path):
    """@claim C-STAGE-19 row 19a: sorted(os.listdir(skills/pipeline/adapters)) = README.md, openclaw.md, both
    regular files of at least one byte (red today, the red-today pair)."""
    _live_files("C-STAGE-19", tmp_path, ["19a"])


def test_row_19b_the_default_folder_serves_the_shipped_driver_and_its_digest(tmp_path):
    """@claim C-STAGE-19 row 19b: driver openclaw and no --adapters: exit 0, build.json's driver and driver_version
    (the oracle's DV of the shipped folder) and the first line's 12-digit tail."""
    _live("C-STAGE-19", tmp_path, ["19b"])


def test_row_19c_a_driver_the_shipped_folder_lacks_reads_no_driver(tmp_path):
    """@claim C-STAGE-19 row 19c: driver fake, no --adapters: no_driver, exit 2, no build.json, no ledger row."""
    _live("C-STAGE-19", tmp_path, ["19c"])


def test_row_19d_a_decoy_folder_beside_the_cwd_and_the_path_is_never_the_default(tmp_path):
    """@claim C-STAGE-19 row 19d: 19c with the cwd = decoy/scripts (decoy/adapters/fake.md beside it) and PATH
    starting with that folder: still no_driver."""
    _live("C-STAGE-19", tmp_path, ["19d"])


def test_row_19e_the_default_folder_follows_the_script_to_a_copied_tree(tmp_path):
    """@claim C-STAGE-19 row 19e: a full copy of the skills tree plus adapters/fake.md; the copy's own QC with
    driver fake and no --adapters builds, and driver_version = the oracle's DV of the copy's folder."""
    _live("C-STAGE-19", tmp_path, ["19e"])


def test_row_19f_an_unknown_name_a_folder_named_like_a_file_and_a_missing_folder_read_no_driver(tmp_path):
    """@claim C-STAGE-19 row 19f with --adapters: driver nonesuch; a folder ghost.md/ with driver ghost; a folder
    that does not exist (with driver fake, then with driver openclaw, which the shipped folder holds): each no_driver,
    exit 2, no build.json. A control row shows --adapters serves a real file."""
    _live("C-STAGE-19", tmp_path, ["19f-nonesuch", "19f-ghost", "19f-missing", "19f-missing-shipped",
                           "19f-control"])


def test_row_19g_a_capitalised_driver_name_reads_no_driver_though_its_file_is_shipped(tmp_path):
    """@claim C-STAGE-19 row 19g: driver README and no --adapters: README.md is in the shipped folder, so only the
    name pattern refuses it: no_driver, exit 2, no build.json."""
    _live("C-STAGE-19", tmp_path, ["19g"])


def test_row_19h_a_capitalised_driver_name_reads_no_driver_though_its_file_exists_in_exact_case(tmp_path):
    """@claim C-STAGE-19 row 19h: driver Fake and <out>/adapters/Fake.md on disk: a file test passes on any disk, so
    only the name pattern refuses it: no_driver, exit 2, no build.json."""
    _live("C-STAGE-19", tmp_path, ["19h"])


def test_row_20a_the_contract_names_every_token_of_the_shape_and_the_forbidden_acts(tmp_path):
    """@claim C-STAGE-20 row 20a: README.md holds each of the twelve words as a whole token and states that the
    driver returns no pass or fail field (red today, the red-today pair)."""
    _live_files("C-STAGE-20", tmp_path, ["20a"])


def test_row_20b_no_fenced_block_of_either_adapter_file_shows_a_verdict(tmp_path):
    """@claim C-STAGE-20 row 20b: no fenced block of README.md or openclaw.md holds a pass/fail key, the word
    verdict, or a status line whose value is pass or fail."""
    _live_files("C-STAGE-20", tmp_path, ["20b"])


def test_row_20c_every_grep_hit_in_the_first_adapter_sits_in_prose_that_forbids_it(tmp_path):
    """@claim C-STAGE-20 row 20c: every line the R-STAGE-13 grep prints lies outside fenced blocks and holds
    never, no or not as a whole word."""
    _live_files("C-STAGE-20", tmp_path, ["20c"])


def test_row_20d_no_adapter_file_holds_an_account(tmp_path):
    """@claim C-STAGE-20 row 20d (second half): neither adapter file holds a text that matches the e-mail shape."""
    _live_files("C-STAGE-20", tmp_path, ["20d-email"])


def test_row_20d_the_workflow_names_no_adapter(tmp_path):
    """@claim C-STAGE-20 row 20d (first half): `grep -c openclaw` on pipeline.workflow.js prints 0. It holds at
    base, so this row reads GREEN today; the planted variant below turns it red."""
    _live_files("C-STAGE-20", tmp_path, ["20d-pw"])


def test_row_20e_agnostic_check_reads_the_adapters_folder_like_any_other(tmp_path):
    """@claim C-STAGE-20 row 20e: a temp root holding a copy of the adapters folder passes with an empty hits list;
    one planted line `see acmecorp` in openclaw.md exits 1 with one hit in that file."""
    _live_files("C-STAGE-20", tmp_path, ["20e"])


# ---------------------------------------------------------------------------------------------------------
# Planted variants (B_f of C-STAGE-20) and the controls. They run the same checks on copies of a clean stand-in
# pair of adapter files, or of the real workflow and agnostic_check. Offline: they read GREEN today, because they
# prove the checks can say NO. A plant that hits nothing reads as an error.
# ---------------------------------------------------------------------------------------------------------
GOOD_README = (
    "# Adapter contract\n"
    "\n"
    "A driver gets one check's `steps`, the environment's `url` and its `profile`.\n"
    "It returns one JSON object per check:\n"
    "\n"
    "```json\n"
    '{"id": "QA-ACME-01", "status": "ran", "observed": {"total": "120.00"}, "evidence": []}\n'
    "```\n"
    "\n"
    "The `status` takes `ran` or `blocked`; a `blocked` answer carries a `reason`.\n"
    "A driver holds no `secret`, reads none, and never clicks a `consent` screen.\n"
    "It returns no pass or fail field.\n"
)
GOOD_OPENCLAW = (
    "# First adapter\n"
    "\n"
    "It reads the steps, the url and the profile, and returns ran or blocked.\n"
    'A driver returns no "pass" field and never a verdict.\n'
)
GOOD_PW = "const x = 1;\n"


def _write_pair(folder):
    os.makedirs(folder)
    for name, text in (("README.md", GOOD_README), ("openclaw.md", GOOD_OPENCLAW)):
        with open(os.path.join(folder, name), "w", encoding="utf-8", newline="") as fp:
            fp.write(text)
    return folder


def _verdict(row, fields):
    return P.judge_text(row["exp"], {"rc": 0, "out": "", "fields": fields})


def _rows20():
    return {r["name"]: r for r in SCEN["C-STAGE-20"]["rows"]}


PLANTS = [(r["name"], p["name"]) for r in SCEN["C-STAGE-20"]["rows"] for p in r["plants"]]


def test_the_clean_stand_in_pair_reads_green_on_every_file_row_of_claim_20(tmp_path):
    """@claim C-STAGE-20 a pair of clean files (the control of every plant below) reads green on rows 20a, 20b,
    20c and 20d-email and on the 20e run, so a red plant is red because of the plant."""
    adp = _write_pair(os.path.join(str(tmp_path), "adp"))
    rows = _rows20()
    for which in ("20a", "20b", "20c", "20d-email", "20e"):
        out = os.path.join(str(tmp_path), "out-" + which)
        os.makedirs(out)
        f = CHECKS[which](adp=adp, ags=K.script_path(AGS), out=out)
        assert _verdict(rows[which], f) == [], "%s: %r" % (which, f)
    pw = os.path.join(str(tmp_path), "pw.js")
    with open(pw, "w", encoding="utf-8", newline="") as fp:
        fp.write(GOOD_PW)
    assert _verdict(rows["20d-pw"], f_20d_pw(pw=pw)) == []


@pytest.mark.parametrize("row_name,plant_name", PLANTS, ids=["%s-%s" % p for p in PLANTS])
def test_a_planted_variant_turns_its_row_red(tmp_path, row_name, plant_name):
    """@claim C-STAGE-20 each planted variant of the B_f line (a fenced pass in the contract, a prose verdict with
    no forbidding word, openclaw in the workflow, an account, a dropped contract token, adapters in agnostic_check's
    skip set) turns its row red after an untouched copy read green on the same row."""
    row = _rows20()[row_name]
    plant = next(p for p in row["plants"] if p["name"] == plant_name)
    base = str(tmp_path)
    adp = _write_pair(os.path.join(base, "adp"))
    real_pw = K.script_path(PWS)
    real_ags = K.script_path(AGS)
    assert os.path.isfile(real_pw) and os.path.isfile(real_ags), "the workflow and agnostic_check exist at base"
    pw = os.path.join(base, "pw.js")
    ags = os.path.join(base, "agnostic_check.py")
    shutil.copyfile(real_pw, pw)
    shutil.copyfile(real_ags, ags)
    out = os.path.join(base, "out")
    os.makedirs(out)
    os.makedirs(os.path.join(base, "out2"))
    kw = {"adp": adp, "pw": pw, "ags": ags}
    control = CHECKS[plant["check"]](out=out, **kw)
    assert _verdict(row, control) == [], "control copy reads red: %r" % (control,)
    target = {"README.md": os.path.join(adp, "README.md"), "openclaw.md": os.path.join(adp, "openclaw.md"),
              PWS: pw, AGS: ags}[plant["file"]]
    with open(target, encoding="utf-8", newline="") as fp:
        text = fp.read()
    if "append" in plant:
        text += plant["append"]
    elif "drop_word" in plant:
        assert _token(plant["drop_word"]).search(text), "the plant hits nothing"
        text = _token(plant["drop_word"]).sub("xx", text)
    else:
        text = P.edit_once(text, plant["edit"][0], plant["edit"][1])
    assert text != "", "empty plant"
    with open(target, "w", encoding="utf-8", newline="") as fp:
        fp.write(text)
    got = CHECKS[plant["check"]](out=os.path.join(base, "out2"), **kw)
    assert _verdict(row, got) != [], "planted variant %s read green on row %s: %r" % (plant_name, row_name, got)


def test_a_plant_that_hits_nothing_reads_as_an_error(tmp_path):
    """@claim C-STAGE-20 an edit of agnostic_check's skip set whose target text is absent raises an error."""
    with pytest.raises(P.NullTarget):
        P.edit_once("SKIP_DIRS = set()\n", 'SKIP_DIRS = {".git", "__pycache__", "node_modules"}', "x")


def test_every_plant_names_a_stored_mutant_and_every_planted_mutant_has_a_plant():
    """@claim C-STAGE-20 the planted variants and the stored mutants of rows 20a-20e are the same list."""
    sc = SCEN["C-STAGE-20"]
    planted = {p["name"] for r in sc["rows"] for p in r["plants"]}
    stored = {b["mutant"] for r in sc["rows"] for b in r["bad"] if not b["mutant"].startswith("auto:")}
    assert planted and planted == stored, (sorted(planted), sorted(stored))


# ---------------------------------------------------------------------------------------------------------
# Lane guards: every doc row has a stored row; the lane's literals equal the claims doc.
# ---------------------------------------------------------------------------------------------------------
DOC_ROWS = {"C-STAGE-19": "abcdefgh", "C-STAGE-20": "abcde"}


def _doc():
    with open(K.CLAIMS_DOC, encoding="utf-8") as fp:
        return fp.read()


def _claim_section(claim):
    text = _doc()
    i = text.index("#### %s · " % claim)
    j = text.find("\n#### ", i + 1)
    return text[i:j if j >= 0 else len(text)]


def test_every_row_the_claims_doc_names_has_a_stored_row():
    """@claim C-STAGE-19 the stored rows cover every row letter of C-STAGE-19 and C-STAGE-20 in the doc."""
    for claim, letters in sorted(DOC_ROWS.items()):
        have = {r["name"][:3] for r in SCEN[claim]["rows"]}
        for ch in letters:
            assert claim[-2:] + ch in have, "%s: the doc row %s%s has no stored row" % (claim, claim[-2:], ch)


def test_the_token_list_and_the_patterns_of_the_lane_equal_the_claims_doc():
    """@claim C-STAGE-20 the twelve tokens, the pass/fail key pattern, the grep expression and the e-mail pattern of
    the lane appear in the doc's Check lines."""
    sec = _claim_section("C-STAGE-20")
    line = next(ln for ln in sec.split("\n") if ln.startswith("- 20a "))
    assert re.findall(r"`([a-z]+)`", line.split("whole token:", 1)[1]) == TOKENS
    for lit in (PAT_KEY, PAT_GREP, PAT_EMAIL):
        assert lit in sec, "the doc does not print %s" % lit
    assert "`verdict` (case-insensitive)" in sec


def test_the_doc_check_lines_of_claim_19_match_the_lane_arguments():
    """@claim C-STAGE-19 the lane's folder names and driver names equal the ones the doc's Check lines print."""
    sec = _claim_section("C-STAGE-19")
    for lit in ("`README.md`, `openclaw.md`", "`no_driver`", "`@OUT@/decoy/scripts`", "`@OUT@/copy/skills`",
                "`driver = \"nonesuch\"`", "`@OUT@/adapters/ghost.md/`", "`--adapters @OUT@/missing`", "`driver = \"openclaw\"`"):
        assert lit in sec, "the doc's Check lines lack %s" % lit
    assert B1_FIRST == "build ok abcdef1234567890 driver_version=a0525dcd5b68"


# ---------------------------------------------------------------------------------------------------------
# Offline checks of the stored rows (read GREEN today): each stored mutant reads red, the stored fixtures equal the
# scenarios, a verdict that accepts everything reads red, a patch that hits nothing reads as an error.
# ---------------------------------------------------------------------------------------------------------
(test_verdict_says_no_on_every_stored_mutant, test_every_doc_mutant_has_a_stored_sample,
 test_a_verdict_that_accepts_everything_reads_red, test_a_patch_that_hits_nothing_reads_as_an_error,
 test_stored_fixture_equals_the_scenario, test_no_machine_path_in_a_fixture,
 test_every_sample_patch_reads_red) = P.offline_tests(SCEN, LANE)

SAMPLE_PATCHES = P.sample_patches(SCEN)


if __name__ == "__main__":
    P.lane_main(LANE, SCEN)
