"""Lane qa-build of the staging QA tests: C-STAGE-14..18 of docs/specs/staging-qa-claims.md (R-STAGE-10..13, 16).

  C-STAGE-14  --build refuses each missing piece in order, with no row and no build.json
  C-STAGE-15  build.json bytes and driver_version come from the script; a same-bytes rebuild leaves the file alone
  C-STAGE-16  the config file keeps an exact shape, one default, and no reach into the pipeline config
  C-STAGE-17  no clock or random value enters build output or refusals
  C-STAGE-18  --build puts qa/ in .truth/.gitignore once and keeps every other line

The live tests run `qa_check.py --build` (absent at base, so they read RED) and, for row 16k only,
`pipeline_config.py` (unedited at base, so that row reads GREEN; a planted fault in a copied scripts tree shows
the row can say NO). The offline tests read the stored known-bad fixtures
(fixtures/known-bad/<claim id>.qa-build.json): the verdict says NO on every modelled mutant, a verdict that
accepts everything reads red, a patch that hits nothing reads as an error, the stored file equals the scenario.

Run:   nice -n 19 python3 -m pytest -q test_qa_check_build.py -p no:cacheprovider --basetemp=<dir>
Regen: python3 test_qa_check_build.py --regen
"""
import json
import os
import shutil
import sys
import time

import pytest

import qa_kit as K
import qa_proof as P

LANE = "qa-build"
QCS = "qa_check.py"
PCS = "pipeline_config.py"
S = ["--slug", "acme"]
ADP = "@OUT@/adapters"
B1_ARGS = S + ["--build", "--commit", "abcdef1", "--adapters", ADP]


def _ok_out(build=K.BUILD_ID, dv="a0525dcd5b68", t=900):
    """The two stdout lines of a successful --build (R-STAGE-11)."""
    return "build ok %s driver_version=%s\ntimeout_s=%s\n" % (build, dv, t)


B1_OUT = _ok_out()
B1_FIRST = B1_OUT.split("\n")[0]
BJ_REL = ".truth/qa/acme/build.json"
BJ_ABS = "@REPO@/" + BJ_REL
BJ_KEY = "repo/" + BJ_REL  # the snapshot key of BJ
BJ_KEYS = ["build_id", "driver", "driver_version", "environment", "schema", "slug", "url"]  # sorted: BJ_A's order
SPEC_ORDER = ["schema", "slug", "environment", "url", "build_id", "driver", "driver_version"]  # R-STAGE-11's order
# DV of an adapters folder that also holds sub/x.md = `x` LF (claims doc line 842; the kit's PIN does not hold it).
DV_SUB = "0863751449e0211bf140d9e07e2a8df0e4c6408f1a597a97c5e6774f2e89afec"
# DV of the same folder plus a folder link lnk -> a folder holding y.md = `y` LF, were the walk to follow links.
DV_LINK_MUTANT = "c42083807df293102888fa1afdb64f166258d401dd333a2b3529ac554873071b"
# DV of the same folder plus a file link alias.md -> elsewhere/y.md (`y` LF), were the walk to read each name's bytes.
DV_FILELINK_MUTANT = "ec61b3c635963039c430d5129d822b3f84e4c449f14640008dbe1aaa7b240496"
PAST = 978307200 # 2001-01-01 00:00:00 UTC, the past mtime of row 15b


# ---------------------------------------------------------------------------------------------------------
# What a test reads from outside: BJ, the ledger, the REPO + OUT snapshot, the files it must keep.
# ---------------------------------------------------------------------------------------------------------
def _read(path):
    if not os.path.isfile(path):
        return None
    with open(path, "rb") as fp:
        return fp.read()


def _bj_state(w):
    path = w.p(w.BJ)
    if not os.path.lexists(path):
        return None
    raw = _read(path)
    return {"raw": raw, "sha": K.sha(raw), "mtime_ns": os.stat(path).st_mtime_ns}


def _bj_key_order(raw):
    try:
        pairs = json.loads(raw.decode("utf-8"), object_pairs_hook=lambda p: p)
    except ValueError:
        return None
    return [k for k, _v in pairs] if isinstance(pairs, list) else None


def _bj_driver_version(raw):
    try:
        return json.loads(raw.decode("utf-8")).get("driver_version")
    except (ValueError, AttributeError):
        return None


def _fields(w, bj0, rows0):
    """Every value a row of this lane may pin, read by the test itself (never by QC)."""
    bj1 = _bj_state(w)
    gi = _read(w.p(".truth/.gitignore"))
    f = {"rows_added": len(w.ledger_rows()) - rows0,
         "bj_present": bj1 is not None,
         "bj_sha256": bj1["sha"] if bj1 else None,
         "bj_size": len(bj1["raw"]) if bj1 else None,
         "bj_keys": _bj_key_order(bj1["raw"]) if bj1 else None,
         "bj_driver_version": _bj_driver_version(bj1["raw"]) if bj1 else None,
         "gitignore": gi.decode("utf-8") if gi is not None else None}
    if bj0 is not None and bj1 is not None:
        f["bj_sha_unchanged"] = bj0["sha"] == bj1["sha"]
        f["bj_mtime_unchanged"] = bj0["mtime_ns"] == bj1["mtime_ns"]
        f["bj_mtime_ns"] = bj1["mtime_ns"]
    return f


def act_qcx(w, *args):
    """One QC run seen from outside: BJ before and after, the gate rows it added, the REPO + OUT files it changed
    (the snapshot of claims doc 0.1; `.truth/.gitignore` is the one file C-STAGE-14 lets a refusal touch)."""
    bj0 = _bj_state(w)
    rows0 = len(w.ledger_rows())
    toml0 = _read(w.p(".truth/pipeline.toml"))
    before = K.snapshot(w.repo, w.out)
    r = w.qc(*args)
    after = K.snapshot(w.repo, w.out)
    diff = K.snap_diff(before, after, lambda rel: rel == "repo/.truth/.gitignore")
    changed = [list(c) for c in diff if c[0] == "file"]
    f = _fields(w, bj0, rows0)
    if toml0 is not None:
        f["toml_kept"] = _read(w.p(".truth/pipeline.toml")) == toml0
    f["no_traceback"] = "Traceback" not in r.err
    r.obs_extra = {"changed": changed, "fields": f}
    return r


def act_pcpair(w, with_toml):
    """C-STAGE-16 row k: pipeline_config.py on REPO with CFG present, then with CFG removed."""
    if with_toml == "toml":
        with open(os.path.join(K.PLUGIN, "docs", "pipeline-config.example.toml"), "rb") as fp:
            w.write(".truth/pipeline.toml", fp.read())
    assert w.exists(w.CFG), "CFG must exist for the first run"
    argv = [sys.executable, "-I", K.script_path(PCS, w.tree), "--repo", w.repo]
    first = K.run_cmd(argv, w.cwd, w.env())
    os.remove(w.p(w.CFG))
    second = K.run_cmd(argv, w.cwd, w.env())
    first.obs_extra = {"fields": {"same_exit": first.rc == second.rc, "same_stdout": first.out_b == second.out_b,
                                  "stdout_nonempty": len(first.out_b) > 0}}
    return first


# C-STAGE-17: the same files, another clock, time zone and hash seed. `-I` ignores PYTHONHASHSEED (it implies -E),
# so the seed varies only on the `-s` runs, which honour it.
SEEDED = (("-s", {"TZ": "UTC", "PYTHONHASHSEED": "0"}), ("-s", {"TZ": "Asia/Tokyo", "PYTHONHASHSEED": "1"}),
          ("-I", {"TZ": "UTC"}), ("-I", {"TZ": "Asia/Tokyo"}))


def _qc_with(w, flag, extra_env, args):
    env = w.env()
    env.update(extra_env)
    argv = [sys.executable, flag, K.script_path(QCS, w.tree), "--repo", w.repo] + list(args)
    return K.run_cmd(argv, w.cwd, env)


def act_r17a(w, *args):
    """B1 four times with BJ deleted before each, at least 1.1 s apart; each run gets another zone.

    The two -s runs take seeds 0 and 1. The two -I runs ignore PYTHONHASHSEED (-I implies -E), so the
    seed varies only on the -s runs.
    """
    runs = []
    for k, (flag, env) in enumerate(SEEDED):
        if k:
            time.sleep(1.1)
        if os.path.lexists(w.p(w.BJ)):
            os.remove(w.p(w.BJ))
        r = _qc_with(w, flag, env, args)
        st = _bj_state(w)
        runs.append((r, st["raw"] if st else None))
    first, raw0 = runs[0]
    first.obs_extra = {"fields": {
        "runs": len(runs),
        "all_exit_0": all(r.rc == 0 for r, _b in runs),
        "same_stdout": all(r.out_b == first.out_b for r, _b in runs),
        "same_bj": all(b is not None and b == raw0 for _r, b in runs),
        "bj_sha256": K.sha(raw0) if raw0 is not None else None}}
    return first


def act_r17b(w, *args):
    """A refusal twice in one REPO: isolated under UTC, then seed-honouring under Asia/Tokyo, 1.1 s later."""
    a = _qc_with(w, "-I", {"TZ": "UTC"}, args)
    time.sleep(1.1)
    b = _qc_with(w, "-s", {"TZ": "Asia/Tokyo", "PYTHONHASHSEED": "1"}, args)
    a.obs_extra = {"fields": {"runs": 2, "both_exit_2": a.rc == 2 and b.rc == 2,
                              "same_stdout": a.out_b == b.out_b, "same_stderr": a.err_b == b.err_b,
                              "stdout_nonempty": len(a.out_b) > 0}}
    return a


def act_r17c(w, *args):
    """B1 here, then B1 in a second REPO at another path built the same way."""
    base2 = os.path.join(os.path.dirname(w.base), os.path.basename(w.base) + "-second")
    r1 = w.qc(*args)
    b1 = _bj_state(w)
    w2 = K.make_world(base2)
    w2.tree = w.tree
    K.write_br(w2, "ok")
    r2 = w2.qc(*[x.replace(w.adapters, w2.adapters) for x in args])
    b2 = _bj_state(w2)
    r1.obs_extra = {"fields": {
        "both_exit_0": r1.rc == 0 and r2.rc == 0,
        "same_stdout": r1.out_b == r2.out_b,
        "same_bj": b1 is not None and b2 is not None and b1["raw"] == b2["raw"],
        "repos_differ": w.repo != w2.repo,
        "bj_sha256": b1["sha"] if b1 else None}}
    return r1


def act_s18e(w):
    """C-STAGE-18 row e: git's own answer, plus a control that git does list the files once `qa/` is gone."""
    probe = ("status", "--porcelain", "--untracked-files=all")
    r = w.git(*probe)
    named = [ln for ln in r.out.splitlines() if ".truth/qa/" in ln]
    gi = w.p(".truth/.gitignore")
    saved = _read(gi)
    with open(gi, "wb") as fp:
        fp.write(b"ledger.db\n")
    control = [ln for ln in w.git(*probe).out.splitlines() if ".truth/qa/" in ln]
    with open(gi, "wb") as fp:
        fp.write(saved if saved is not None else b"")
    r.obs_extra = {"fields": {"git_rc": r.rc, "qa_lines": len(named),
                              "evidence_present": os.path.isfile(w.p(w.RJ)),
                              "control_sees_files": len(control) >= 1}}
    return r


XACTS = {"qcx": act_qcx, "pcpair": act_pcpair, "r17a": act_r17a, "r17b": act_r17b, "r17c": act_r17c,
         "s18e": act_s18e}


# ---------------------------------------------------------------------------------------------------------
# Setup steps of this lane. The engine hands a lane step its arguments unfilled, so each fills its own paths.
# ---------------------------------------------------------------------------------------------------------
def st_rm(w, rel):
    os.remove(w.p(P.fill(rel, w)))


def st_cfg(w, ops):
    path = w.p(w.CFG)
    with open(path, encoding="utf-8") as fp:
        text = fp.read()
    with open(path, "w", encoding="utf-8") as fp:
        fp.write(P.apply_ops(text, ops))


def st_lginit(w):
    r = w.lg("init")
    assert r.rc == 0, "LG init exited %d: %r" % (r.rc, r.out)


def st_codebase_fail(w):
    r = w.lg("--slug", "acme", "gate", "--stage", "codebase", "--checker", "acme-codebase", "--status", "fail",
             "--input", "src/widget.txt")
    assert r.rc == 1, "the failed codebase gate must exit 1, not %d" % r.rc
    assert w.ledger_rows("codebase")[-1].get("status") == "fail", "the ledger holds no failed codebase row"


def st_brtext(w, text):
    w.write(w.BR, text)


def st_brto(w, mode, where):
    path = P.fill(where, w)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as fp:
        fp.write(K.BR_TEXT[mode])


def st_utime(w, rel, secs):
    path = w.p(rel)
    os.utime(path, (secs, secs))
    assert os.stat(path).st_mtime_ns == secs * 10 ** 9, "the past mtime did not stick"


def st_adapter_file(w, rel, text):
    path = os.path.join(w.adapters, rel)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as fp:
        fp.write(text)


def st_adapter_link(w, name, target, fname, text):
    """A folder link <adapters>/<name> to <out>/<target>, a folder that holds the one file <fname>."""
    tdir = os.path.join(w.out, target)
    os.makedirs(tdir, exist_ok=True)
    with open(os.path.join(tdir, fname), "w", encoding="utf-8") as fp:
        fp.write(text)
    os.symlink(tdir, os.path.join(w.adapters, name))


def st_adapter_filelink(w, name, target, text):
    """A file link <adapters>/<name> to <out>/<target>. `text` is the bytes of the target (written first), or None
    for a dangling link (the target never exists)."""
    tpath = os.path.join(w.out, target)
    if text is not None:
        os.makedirs(os.path.dirname(tpath), exist_ok=True)
        with open(tpath, "w", encoding="utf-8", newline="") as fp:
            fp.write(text)
    os.symlink(tpath, os.path.join(w.adapters, name))


def st_gitignore(w, text):
    path = w.p(".truth/.gitignore")
    if text is None:
        os.remove(path)
        return
    with open(path, "w", encoding="utf-8") as fp:
        fp.write(text)


def st_example_toml(w):
    with open(os.path.join(K.PLUGIN, "docs", "pipeline-config.example.toml"), "rb") as fp:
        w.write(".truth/pipeline.toml", fp.read())


def st_g1(w):
    """G1 of the doc's 0.3: B1, the fake driver in mode all-ran, then GS (exit 0, one staging row, status pass)."""
    K.write_br(w, "ok")
    b1 = w.qc(*P.fill(B1_ARGS, w))
    assert b1.rc == 0, "G1: B1 exited %d: %r" % (b1.rc, b1.out)
    K.fake_driver(w, "all-ran")
    gs = w.GS()
    assert gs.rc == 0, "G1: GS exited %d: %r" % (gs.rc, gs.out[:300])
    assert [x.get("status") for x in w.ledger_rows("staging")] == ["pass"], "G1: not one staging row with pass"


XSTEPS = {"rm": st_rm, "cfg": st_cfg, "lginit": st_lginit, "codebase_fail": st_codebase_fail, "brtext": st_brtext,
          "brto": st_brto, "utime": st_utime, "adapter_file": st_adapter_file, "adapter_link": st_adapter_link,
          "adapter_filelink": st_adapter_filelink, "gitignore": st_gitignore, "example_toml": st_example_toml, "g1": st_g1}



# ---------------------------------------------------------------------------------------------------------
# Scenario helpers. A row stores what the test reads from outside (exit, stdout, the files a run changed, BJ,
# the ledger rows) and the same observation of each mutant the claims doc names. The verdict must say NO to all.
# ---------------------------------------------------------------------------------------------------------
SCEN = {}
CFG_SCHEMA = 'schema = "truth-qa-config/1"'
CFG_PROFILE = 'profile = "acme-stage"'
CFG_BUILD_READ = 'build_read = [{do = "open", at = "/version"}, {do = "read", target = "Build", as = "build"}]'
CFG_URL = 'url = "https://staging.acme.example.invalid"'
EXTRA_KEY = [["insert_after", CFG_SCHEMA, "extra = 1"]]
ENV_PROD = [["replace", 'environment = "stage"', 'environment = "prod"']]
DATA_REAL = [["replace", 'data = "synthetic"', 'data = "real"']]
BR_BLANK = '{"status":"ran","observed":{"build":" "}}'
BR_EMPTY = '{"status":"ran","observed":{}}'
BR_INT = '{"status":"ran","observed":{"build":7}}'
BR_SHORT = '{"status":"ran","observed":{"build":"abcdef"}}'
BR_ZEROS = '{"status":"ran","observed":{"build":"abcdef1234567890","driver_version":"' + "0" * 64 + '"}}'
CONF_BR = "@REPO@/conf/br.json"
CONF_STAGE = "@REPO@/conf/stage.toml"
REFUSE_FIELDS = {"rows_added": 0, "bj_present": False}

_OBJ = K.bj_obj()
BJ_SPACED = json.dumps(_OBJ, sort_keys=True).encode("utf-8")  # json.dump(obj, f): spaced separators, no final LF
BJ_INSERT = json.dumps({k: _OBJ[k] for k in SPEC_ORDER}, separators=(",", ":")).encode("utf-8") + b"\n"
BJ_BUILT_AT = K.canon(dict(_OBJ, built_at="2026-11-24T10:00:00Z")) + b"\n"


def _drv(name):
    return [["replace", 'driver = "fake"', 'driver = "%s"' % name]]


def _t(value):
    return [["replace", "timeout_s = 900", "timeout_s = %s" % value]]


def _built(fields, out=B1_OUT):
    """What a QC that built anyway shows: exit 0, the build lines, BJ on disk."""
    return {"rc": 0, "out": out, "absent_ok": False, "changed": [["file", BJ_KEY]],
            "fields": dict(fields, bj_present=True)}


def _ref(name, reason, setup=(), world=None, args=None, mut=(), pre_br="ok", **expx):
    """A refusal row (C-STAGE-14): exit 2, the first line begins with the reason, no file changed except
    `.truth/.gitignore`, BJ absent, no ledger row added. One named mutant on every refusal: BJ written first."""
    exp = {"exit": 2, "first_prefix": reason, "unchanged": True, "absent": BJ_REL, "fields": dict(REFUSE_FIELDS)}
    exp.update(expx)
    pre = [["br", pre_br]] if pre_br else []
    mutants = [("bj-written-before-check", {"absent_ok": False, "changed": [["file", BJ_KEY]],
                                            "fields": dict(exp["fields"], bj_present=True)})] + list(mut)
    kw = {"absent_path": BJ_ABS}
    if world:
        kw["world"] = world
    return P.RF(name, ["qcx"] + (args or B1_ARGS), exp, setup=pre + [list(x) for x in setup], mut=mutants, **kw)


def _bjf(raw, keys=None, dv="@PIN:DV@"):
    """`fields` of a QC that wrote other BJ bytes."""
    return {"bj_sha256": K.sha(raw), "bj_size": len(raw), "bj_keys": list(keys or BJ_KEYS), "bj_driver_version": dv}


# ---------------------------------------------------------------------------------------------------------
# C-STAGE-14: --build refuses each missing piece in order
# ---------------------------------------------------------------------------------------------------------
# The match rule of the claim's Formal, and the rows that depend on it: (row, BR build, --commit, matches).
def match(b, c):
    return b == c or (len(b) >= 7 and c.startswith(b)) or (len(c) >= 7 and b.startswith(c))


def _c14():
    rows = []
    add = rows.append
    add(_ref("14a", "no_check_file", setup=[["rm", K.World.CF]]))
    add(_ref("14b", "no_config", setup=[["rm", K.World.CFG]]))
    add(_ref("14c", "bad_config", setup=[["cfg", EXTRA_KEY]]))
    add(_ref("14d", "no_environment", setup=[["cfg", ENV_PROD]]))
    add(_ref("14e", "data_not_synthetic", setup=[["cfg", DATA_REAL]]))
    for tag, drv in (("nonesuch", "nonesuch"), ("README", "README"), ("Fake", "Fake"), ("1fake", "1fake"),
                     ("dotdot", "../adapters/fake"), ("fake.md", "fake.md")):
        mut = [("driver-by-exists", _built(REFUSE_FIELDS))] if tag in ("README", "dotdot") else []
        add(_ref("14f-" + tag, "no_driver", setup=[["cfg", _drv(drv)]], mut=mut))
    add(_ref("14g", "no_codebase_row", setup=[["lginit"]], world={"ledger": False}))
    add(_ref("14h", "codebase_not_passed", setup=[["codebase_fail"]]))
    add(_ref("14i-none", "build_unreadable", pre_br="none"))
    add(_ref("14i-bad", "build_unreadable", pre_br="bad"))
    add(_ref("14i-blocked", "build_unreadable", pre_br="blocked"))
    add(_ref("14i-blank", "build_unreadable", pre_br=None, setup=[["brtext", BR_BLANK]],
             mut=[("blank-build-accepted", {"rc": 2, "out": "build_mismatch build=' ' commit=abcdef1\n"})]))
    add(_ref("14i-empty", "build_unreadable", pre_br=None, setup=[["brtext", BR_EMPTY]],
             mut=[("blank-build-accepted", _built(REFUSE_FIELDS, _ok_out(build="")))]))
    add(_ref("14i-int", "build_unreadable", pre_br=None, setup=[["brtext", BR_INT]],
             mut=[("non-string-build-coerced", {"rc": 2, "out": "build_mismatch build=7 commit=abcdef1\n"})]))
    add(_ref("14j", "build_mismatch", pre_br="other", first_re=r"build_mismatch(?=.*1234567)(?=.*abcdef1).*",
             first_sample="build_mismatch build=1234567 commit=abcdef1",
             mut=[("mismatch-without-values", {"rc": 2, "out": "build_mismatch\n"})]))
    # order rows: two faults, the earlier reason wins
    add(_ref("14k", "no_check_file", setup=[["rm", K.World.CF], ["rm", K.World.CFG]],
             mut=[("config-tested-first", {"out": "no_config\n"})]))
    add(_ref("14l", "bad_config", setup=[["cfg", EXTRA_KEY + ENV_PROD]],
             mut=[("environment-before-bad-config", {"out": "no_environment\n"})]))
    add(_ref("14m", "no_environment", setup=[["cfg", ENV_PROD + _drv("nonesuch")]],
             mut=[("driver-before-environment", {"out": "no_driver\n"})]))
    add(_ref("14n", "data_not_synthetic", setup=[["cfg", DATA_REAL + _drv("nonesuch")]],
             mut=[("driver-tested-before-data", {"out": "no_driver\n"})]))
    add(_ref("14o", "no_driver", setup=[["cfg", _drv("nonesuch")], ["lginit"]], world={"ledger": False},
             mut=[("codebase-before-driver", {"out": "no_codebase_row\n"})]))
    add(_ref("14p", "no_codebase_row", setup=[["lginit"]], world={"ledger": False}, pre_br="none",
             mut=[("build-before-codebase", {"out": "build_unreadable\n"})]))
    add(_ref("14q", "codebase_not_passed", setup=[["codebase_fail"]], pre_br="other",
             mut=[("mismatch-before-codebase-state", {"out": "build_mismatch build=1234567 commit=abcdef1\n"})]))
    # match rows
    args_r = S + ["--build", "--commit", "abc1234", "--adapters", ADP]
    add(P.RF("14r", ["qcx"] + args_r,
             {"exit": 0, "first": _ok_out(build="abc1234def").split("\n")[0], "fields": {"bj_present": True}},
             setup=[["br", "b"]],
             mut=[("equals-only", {"rc": 2, "out": "build_mismatch build=abc1234def commit=abc1234\n"})]))
    args_s = S + ["--build", "--commit", "abcdef1234567890ab", "--adapters", ADP]
    add(P.RF("14s", ["qcx"] + args_s, {"exit": 0, "first_prefix": "build ok ", "fields": {"bj_present": True}},
             setup=[["br", "ok"]],
             mut=[("equals-only", {"rc": 2, "out": "build_mismatch build=abcdef1234567890 commit=abcdef1234567890ab\n"})]))
    add(_ref("14t", "build_mismatch", pre_br=None, setup=[["brtext", BR_SHORT]],
             mut=[("prefix-no-floor", _built(REFUSE_FIELDS, _ok_out(build="abcdef")))]))
    add(_ref("14u", "build_mismatch", args=S + ["--build", "--commit", "abcdef2", "--adapters", ADP],
             mut=[("loose-prefix-match", _built(REFUSE_FIELDS))]))
    # path rows: --build-read, the default BR file removed in each
    add(P.RF("14v", ["qcx"] + B1_ARGS + ["--build-read", CONF_BR],
             {"exit": 0, "first": B1_FIRST, "fields": {"bj_sha256": "@PIN:BJ@"}},
             setup=[["brto", "ok", CONF_BR]],
             mut=[("build-read-ignored", {"rc": 2, "out": "build_unreadable\n", "fields": {"bj_sha256": None}})]))
    add(_ref("14w", "build_unreadable", pre_br=None, setup=[["brto", "ok", "@OUT@/br.json"]],
             args=B1_ARGS + ["--build-read", "@OUT@/br.json"],
             mut=[("outside-repo-read", _built(REFUSE_FIELDS))]))
    add(_ref("14x", "build_unreadable", pre_br="none"))
    return P.scen("C-STAGE-14", LANE,
                  ["driver-tested-before-data", "prefix-no-floor", "blank-build-accepted", "equals-only",
                   "bj-written-before-check", "driver-by-exists", "build-read-ignored", "outside-repo-read",
                   "non-string-build-coerced", "mismatch-without-values", "config-tested-first",
                   "environment-before-bad-config", "driver-before-environment", "codebase-before-driver",
                   "build-before-codebase", "mismatch-before-codebase-state", "loose-prefix-match"], rows)


SCEN["C-STAGE-14"] = _c14()


# ---------------------------------------------------------------------------------------------------------
# C-STAGE-15: BJ bytes and driver_version come from the script
# ---------------------------------------------------------------------------------------------------------
def _c15():
    pin = {"bj_sha256": "@PIN:BJ@", "bj_size": 241, "bj_keys": list(BJ_KEYS), "bj_driver_version": "@PIN:DV@"}
    a = P.RF("15a", ["qcx"] + B1_ARGS, {"exit": 0, "stdout": B1_OUT, "fields": pin}, setup=[["br", "ok"]],
             mut=[("spaced-separators", {"fields": _bjf(BJ_SPACED)}),
                  ("insertion-order-keys", {"fields": _bjf(BJ_INSERT, SPEC_ORDER)}),
                  ("no-lf-dv-join", {"out": _ok_out(dv=K.PIN["DV_NOLF"][:12]),
                                     "fields": _bjf(K.bj_bytes(dv=K.PIN["DV_NOLF"]), dv=K.PIN["DV_NOLF"])})])
    b = P.RF("15b", ["qcx"] + B1_ARGS,
             {"exit": 0, "stdout": B1_OUT,
              "fields": {"bj_sha256": "@PIN:BJ@", "bj_sha_unchanged": True, "bj_mtime_unchanged": True,
                         "bj_mtime_ns": PAST * 10 ** 9}},
             setup=[["br", "ok"], ["qcrun"] + B1_ARGS, ["utime", BJ_REL, PAST]],
             mut=[("rewrite-every-call", {"fields": {"bj_sha256": "@PIN:BJ@", "bj_sha_unchanged": True,
                                                     "bj_mtime_unchanged": False,
                                                     "bj_mtime_ns": 1795000000 * 10 ** 9}})])
    dv_bang = K.PIN["DV_BANG"]
    c = P.RF("15c", ["qcx"] + B1_ARGS,
             {"exit": 0, "first": _ok_out(dv=dv_bang[:12]).split("\n")[0], "fields": {"bj_driver_version": "@PIN:DV_BANG@"}},
             setup=[["br", "ok"]], world={"bang": True},
             mut=[("dv-ignores-adapter-bytes", {"out": B1_OUT, "fields": {"bj_driver_version": "@PIN:DV@"}})])
    d = P.RF("15d", ["qcx"] + B1_ARGS,
             {"exit": 0, "stdout": B1_OUT, "fields": {"bj_sha256": "@PIN:BJ@", "bj_driver_version": "@PIN:DV@"}},
             setup=[["brtext", BR_ZEROS]],
             mut=[("dv-from-br", {"out": _ok_out(dv="0" * 12),
                                  "fields": {"bj_sha256": K.sha(K.bj_bytes(dv="0" * 64)), "bj_driver_version": "0" * 64}})])
    e1 = P.RF("15e-file", ["qcx"] + B1_ARGS,
              {"exit": 0, "first": _ok_out(dv=DV_SUB[:12]).split("\n")[0], "fields": {"bj_driver_version": DV_SUB}},
              setup=[["br", "ok"], ["adapter_file", "sub/x.md", "x\n"]],
              mut=[("subfolders-not-walked", {"out": B1_OUT, "fields": {"bj_driver_version": "@PIN:DV@"}})])
    e2 = P.RF("15e-link", ["qcx"] + B1_ARGS,
              {"exit": 0, "first": B1_FIRST, "fields": {"bj_driver_version": "@PIN:DV@"}},
              setup=[["br", "ok"], ["adapter_link", "lnk", "elsewhere", "y.md", "y\n"]],
              mut=[("links-followed", {"out": _ok_out(dv=DV_LINK_MUTANT[:12]),
                                       "fields": {"bj_driver_version": DV_LINK_MUTANT}})])
    # 15e-dangling, 15e-filelink (open question 11, signed 2026-12-01: skip every link): the digest holds regular files
    # only, and a link of any kind never raises. A walk that opens each name raises on a dangling file link
    # (a traceback, exit 1, no line, no BJ) and hashes a live file link's target under the link's name.
    e3 = P.RF("15e-dangling", ["qcx"] + B1_ARGS,
              {"exit": 0, "stdout": B1_OUT, "stderr_empty": True,
               "fields": {"bj_driver_version": "@PIN:DV@", "bj_sha256": "@PIN:BJ@", "no_traceback": True}},
              setup=[["br", "ok"], ["adapter_filelink", "gone.md", "nowhere.md", None]],
              mut=[("dangling-link-crashes",
                    {"rc": 1, "out": "", "out_bytes": 0,
                     "err": "Traceback (most recent call last):\nFileNotFoundError: [Errno 2] No such file or directory\n",
                     "err_lines": 2,
                     "fields": {"bj_driver_version": None, "bj_sha256": None, "no_traceback": False}})])
    e4 = P.RF("15e-filelink", ["qcx"] + B1_ARGS,
              {"exit": 0, "stdout": B1_OUT, "fields": {"bj_driver_version": "@PIN:DV@", "bj_sha256": "@PIN:BJ@"}},
              setup=[["br", "ok"], ["adapter_filelink", "alias.md", "elsewhere/y.md", "y\n"]],
              mut=[("file-links-hashed", {"out": _ok_out(dv=DV_FILELINK_MUTANT[:12]),
                                          "fields": {"bj_driver_version": DV_FILELINK_MUTANT,
                                                     "bj_sha256": K.sha(K.bj_bytes(dv=DV_FILELINK_MUTANT))}})])
    return P.scen("C-STAGE-15", LANE,
                  ["dv-from-br", "spaced-separators", "insertion-order-keys", "rewrite-every-call", "no-lf-dv-join",
                   "links-followed", "dv-ignores-adapter-bytes", "subfolders-not-walked", "dangling-link-crashes",
                   "file-links-hashed"], [a, b, c, d, e1, e2, e3, e4])


SCEN["C-STAGE-15"] = _c15()


# ---------------------------------------------------------------------------------------------------------
# C-STAGE-16: the config file keeps an exact shape
# ---------------------------------------------------------------------------------------------------------
CFG_EDITS = [  # (row, cfg ops, the mutant: a QC that accepts the fault and builds)
    ("16a-top", EXTRA_KEY, "extra-keys-ignored"),
    ("16a-env", [["insert_after", CFG_PROFILE, 'region = "x"']], "extra-keys-ignored"),
    ("16a-staging", [["insert_after", "timeout_s = 900", "retries = 1"]], "extra-keys-ignored"),
    ("16b-zero", _t("0"), "non-positive-timeout-accepted"),
    ("16b-negative", _t("-1"), "non-positive-timeout-accepted"),
    ("16b-string", _t('"900"'), "string-timeout-accepted"),
    ("16b-float", _t("1.5"), "float-timeout-accepted"),
    ("16b-true", _t("true"), "bool-as-int-timeout"),
    ("16c-deleted", [["delete", CFG_BUILD_READ]], "build-read-optional"),
    ("16c-empty", [["replace", CFG_BUILD_READ, "build_read = []"]], "empty-build-read-accepted"),
    ("16c-as", [["replace", 'as = "build"', 'as = "version"']], "read-name-unchecked"),
    ("16d-ftp", [["replace", CFG_URL, 'url = "ftp://staging.acme.example.invalid"']], "url-scheme-unchecked"),
    ("16d-bare", [["replace", CFG_URL, 'url = "staging.acme.example.invalid"']], "url-scheme-unchecked"),
    ("16e", [["replace", CFG_SCHEMA, 'schema = "truth-qa-config/2"']], "schema-version-unchecked"),
    ("16g-profile", [["delete", CFG_PROFILE]], "missing-key-defaulted"),
    ("16g-data", [["replace", 'data = "synthetic"', "data = 1"]], "wrong-type-accepted"),
    ("16h-staging", [["delete", "[staging]"]], "missing-table-defaulted"),
    ("16h-environment", [["delete", 'environment = "stage"']], "missing-key-defaulted"),
]


def _pc(name, flavour):
    """Row k: pipeline_config.py gives the same exit and bytes with CFG present and removed."""
    ok = {"same_exit": True, "same_stdout": True, "stdout_nonempty": True}
    return P.RF(name, ["pcpair", flavour], {"fields": ok},
                mut=[("pc-reads-cfg", {"fields": {"same_exit": False, "same_stdout": False, "stdout_nonempty": True}})])


def _c16():
    rows = []
    add = rows.append
    for name, ops, mutant in CFG_EDITS:
        add(_ref(name, "bad_config", setup=[["cfg", ops]], mut=[(mutant, _built(REFUSE_FIELDS))]))
    add(_ref("16f", "bad_config", setup=[["write", K.World.CFG, "[environments"]],
             mut=[("parse-error-traceback", {"rc": 1, "out": "", "err": "TOMLDecodeError\n"})]))
    add(_ref("16h-order", "bad_config", setup=[["cfg", EXTRA_KEY + ENV_PROD]],
             mut=[("bad-config-after-environment", {"out": "no_environment\n"})]))
    add(_ref("16i", "no_environment", setup=[["cfg", ENV_PROD]],
             mut=[("unknown-environment-as-bad-config", {"out": "bad_config\n"})]))
    add(P.RF("16j-default", ["qcx"] + B1_ARGS, {"exit": 0, "stdout": B1_OUT},
             setup=[["br", "ok"], ["cfg", [["delete", "timeout_s = 900"]]]],
             mut=[("default-600", {"out": _ok_out(t=600)})]))
    add(P.RF("16j-30", ["qcx"] + B1_ARGS, {"exit": 0, "stdout": _ok_out(t=30)},
             setup=[["br", "ok"], ["cfg", _t("30")]], mut=[("timeout-ignored", {"out": B1_OUT})]))
    add(_pc("16k-toml", "toml"))
    add(_pc("16k-notoml", "none"))
    add(P.RF("16l", ["qcx"] + B1_ARGS,
             {"exit": 0, "stdout": B1_OUT, "fields": {"bj_sha256": "@PIN:BJ@", "toml_kept": True}},
             setup=[["br", "ok"], ["write", ".truth/pipeline.toml", "not toml ["]],
             mut=[("reads-pipeline-toml", {"rc": 2, "out": "bad_config\n", "fields": {"bj_sha256": None, "toml_kept": True}}),
                  ("rewrites-pipeline-toml", {"fields": {"bj_sha256": "@PIN:BJ@", "toml_kept": False}})]))
    named = B1_ARGS + ["--config", CONF_STAGE]
    ok16 = {"exit": 0, "stdout": B1_OUT, "fields": {"bj_sha256": "@PIN:BJ@"}}
    add(P.RF("16m-named", ["qcx"] + named, ok16, setup=[["br", "ok"], ["move", K.World.CFG, "conf/stage.toml"]],
             mut=[("config-flag-ignored", {"rc": 2, "out": "no_config\n", "fields": {"bj_sha256": None}})]))
    decoy = ["write", K.World.CFG, K.cfg_text("README")]
    add(P.RF("16m-decoy", ["qcx"] + named, ok16,
             setup=[["br", "ok"], ["move", K.World.CFG, "conf/stage.toml"], decoy],
             mut=[("config-flag-ignored", {"rc": 2, "out": "no_driver\n", "fields": {"bj_sha256": None}}),
                  ("default-path-read-despite-flag", {"rc": 2, "out": "no_driver\n", "fields": {"bj_sha256": None}})]))
    add(_ref("16m-decoy-alone", "no_driver", setup=[decoy]))
    add(_ref("16m-none", "no_config", args=B1_ARGS + ["--config", "@REPO@/conf/none.toml"],
             mut=[("default-path-fallback", _built(REFUSE_FIELDS))]))
    return P.scen("C-STAGE-16", LANE,
                  ["bool-as-int-timeout", "extra-keys-ignored", "default-600", "url-scheme-unchecked",
                   "bad-config-after-environment", "reads-pipeline-toml", "config-flag-ignored",
                   "default-path-fallback", "non-positive-timeout-accepted", "string-timeout-accepted",
                   "float-timeout-accepted", "build-read-optional", "empty-build-read-accepted",
                   "read-name-unchecked", "schema-version-unchecked", "missing-key-defaulted",
                   "wrong-type-accepted", "missing-table-defaulted", "parse-error-traceback",
                   "unknown-environment-as-bad-config", "timeout-ignored", "pc-reads-cfg",
                   "rewrites-pipeline-toml", "default-path-read-despite-flag", "bj-written-before-check"], rows)


SCEN["C-STAGE-16"] = _c16()


# ---------------------------------------------------------------------------------------------------------
# C-STAGE-17: no clock or random value enters build output or refusals
# ---------------------------------------------------------------------------------------------------------
def _c17():
    f17a = {"runs": 4, "all_exit_0": True, "same_stdout": True, "same_bj": True, "bj_sha256": "@PIN:BJ@"}
    a = P.RF("17a", ["r17a"] + B1_ARGS, {"fields": f17a}, setup=[["br", "ok"]],
             mut=[("built-at-key", {"fields": dict(f17a, same_bj=False, bj_sha256=K.sha(BJ_BUILT_AT))}),
                  ("local-time-on-build-line", {"fields": dict(f17a, same_stdout=False)})])
    f17b = {"runs": 2, "both_exit_2": True, "same_stdout": True, "same_stderr": True, "stdout_nonempty": True}
    mut_b = [("local-time-on-refusal", {"fields": dict(f17b, same_stdout=False)}),
             ("random-temp-name-on-stderr", {"fields": dict(f17b, same_stderr=False)})]
    rows = [a]
    for tag, setup, world in (("17b-14a", [["rm", K.World.CF]], None), ("17b-14b", [["rm", K.World.CFG]], None),
                              ("17b-14g", [["lginit"]], {"ledger": False}), ("17b-14j", [], None)):
        pre = [["br", "other" if tag.endswith("14j") else "ok"]]
        kw = {"world": world} if world else {}
        rows.append(P.RF(tag, ["r17b"] + B1_ARGS, {"exit": 2, "fields": f17b}, setup=pre + setup, mut=mut_b,
                         good={"rc": 2}, **kw))  # a refusal exits 2 (R-STAGE-10): the stored runs say so, too
    f17c = {"both_exit_0": True, "same_stdout": True, "same_bj": True, "repos_differ": True, "bj_sha256": "@PIN:BJ@"}
    rows.append(P.RF("17c", ["r17c"] + B1_ARGS, {"fields": f17c}, setup=[["br", "ok"]],
                     mut=[("repo-path-in-bj", {"fields": dict(f17c, same_bj=False, bj_sha256="0" * 64)}),
                          ("repo-path-on-build-line", {"fields": dict(f17c, same_stdout=False)})]))
    return P.scen("C-STAGE-17", LANE,
                  ["built-at-key", "local-time-on-refusal", "random-temp-name-on-stderr", "local-time-on-build-line",
                   "repo-path-in-bj", "repo-path-on-build-line"], rows)


SCEN["C-STAGE-17"] = _c17()


# ---------------------------------------------------------------------------------------------------------
# C-STAGE-18: --build puts qa/ in .truth/.gitignore once and keeps every other line
# ---------------------------------------------------------------------------------------------------------
def _c18():
    def gi_row(name, start, want, mut, again=False):
        setup = [["br", "ok"]]
        if start != "as-built":
            setup.append(["gitignore", start])
        if again:
            setup.append(["qcrun"] + B1_ARGS)
        return P.RF(name, ["qcx"] + B1_ARGS, {"exit": 0, "fields": {"gitignore": want}}, setup=setup,
                    mut=[(m, {"fields": {"gitignore": g}}) for m, g in mut])

    rows = [
        gi_row("18a", "as-built", "ledger.db\nqa/\n", [("no-slash", "ledger.db\nqa\n"), ("old-lines-replaced", "qa/\n")]),
        gi_row("18b", None, "ledger.db\nqa/\n", [("no-slash", "ledger.db\nqa\n"), ("created-without-ledger-line", "qa/\n")]),
        gi_row("18c-lines", "ledger.db\n*.tmp\n", "ledger.db\n*.tmp\nqa/\n",
               [("old-lines-replaced", "qa/\n"), ("no-slash", "ledger.db\n*.tmp\nqa\n")]),
        gi_row("18c-no-lf", "ledger.db", "ledger.db\nqa/\n", [("append-glued-to-last-line", "ledger.dbqa/\n")]),
        gi_row("18d-present", "ledger.db\nqa/\n", "ledger.db\nqa/\n", [("line-added-every-call", "ledger.db\nqa/\nqa/\n")]),
        gi_row("18d-twice", "as-built", "ledger.db\nqa/\n", [("line-added-every-call", "ledger.db\nqa/\nqa/\n")], again=True),
    ]
    rows.append(P.RF("18e", ["s18e"],
                     {"exit": 0, "fields": {"git_rc": 0, "qa_lines": 0, "evidence_present": True,
                                            "control_sees_files": True}},
                     setup=[["g1"]],
                     mut=[("qa-line-missing", {"fields": {"git_rc": 0, "qa_lines": 5, "evidence_present": True,
                                                          "control_sees_files": True}})]))
    return P.scen("C-STAGE-18", LANE,
                  ["append-glued-to-last-line", "line-added-every-call", "old-lines-replaced", "no-slash",
                   "created-without-ledger-line", "qa-line-missing"], rows)


SCEN["C-STAGE-18"] = _c18()


# ---------------------------------------------------------------------------------------------------------
# Live tests. Each runs the stored rows of one claim against the real script, one fresh scratch repo per row.
# Today qa_check.py does not exist, so each of these reads RED at once (K.need asserts the file; never a skip).
# ---------------------------------------------------------------------------------------------------------
def _live(claim, tmp_path, only=None, script=QCS, tree=None):
    P.run_live(tmp_path, P.load(claim, LANE), script, extra_steps=XSTEPS, extra_acts=XACTS, only=only, tree=tree)


QC_ROWS_16 = [r["name"] for r in SCEN["C-STAGE-16"]["rows"] if not r["name"].startswith("16k")]
PC_ROWS_16 = [r["name"] for r in SCEN["C-STAGE-16"]["rows"] if r["name"].startswith("16k")]


def test_c_stage_14_build_refuses_each_missing_piece_in_order(tmp_path):
    """@claim C-STAGE-14 --build refuses each missing piece in order, with no row and no build.json."""
    _live("C-STAGE-14", tmp_path)


def test_c_stage_15_build_json_bytes_and_driver_version_come_from_the_script(tmp_path):
    """@claim C-STAGE-15 build.json bytes and driver_version come from the script, and a same-bytes rebuild
    leaves the file alone."""
    _live("C-STAGE-15", tmp_path)


def test_c_stage_16_config_shape_default_and_qc_side_of_no_reach(tmp_path):
    """@claim C-STAGE-16 the config file keeps an exact shape, with one default and no reach into the pipeline
    config (every row that runs qa_check.py; red today, pair 16a)."""
    _live("C-STAGE-16", tmp_path, only=QC_ROWS_16)


def test_c_stage_16_pipeline_config_output_does_not_depend_on_the_qa_config(tmp_path):
    """@claim C-STAGE-16 row 16k: pipeline_config.py gives an equal exit and byte-equal stdout with the QA config
    present and removed. It holds at base (PC is unedited and nothing reads the QA config), so it reads GREEN today;
    the planted faults below prove it can say NO."""
    _live("C-STAGE-16", tmp_path, only=PC_ROWS_16, script=PCS)


def test_c_stage_17_no_clock_or_random_value_enters_build_output(tmp_path):
    """@claim C-STAGE-17 no clock or random value enters build output or refusals."""
    _live("C-STAGE-17", tmp_path)


def test_c_stage_18_build_puts_qa_in_the_gitignore_once_and_keeps_every_other_line(tmp_path):
    """@claim C-STAGE-18 --build puts qa/ in .truth/.gitignore once and keeps every other line."""
    _live("C-STAGE-18", tmp_path)


# ---------------------------------------------------------------------------------------------------------
# Planted faults in the one real script a base-holding row runs (pipeline_config.py). The control copy must read
# green, the patched copy red on both 16k rows; a patch that hits nothing reads as an error.
# ---------------------------------------------------------------------------------------------------------
PC_PATCHES = [
    ("pc-reads-the-qa-config-as-its-config",
     'os.path.join(repo, ".truth", "pipeline.toml")', 'os.path.join(repo, ".truth", "qa.toml")'),
    ("pc-takes-the-qa-config-for-its-ledger",
     'os.path.join(repo, ".truth", "ledger.jsonl")', 'os.path.join(repo, ".truth", "qa.toml")'),
]


def _tree(base, target, old=None, new=None):
    """A copy of the scripts tree (no tests, no caches); one exact-once edit to `target` when `old` is given."""
    os.makedirs(str(base), exist_ok=True)
    dst = os.path.join(str(base), "tree")
    shutil.copytree(K.SCRIPTS, dst, ignore=shutil.ignore_patterns("__pycache__", "test_*", "*.pyc"))
    if old is not None:
        path = os.path.join(dst, target)
        with open(path, encoding="utf-8") as fp:
            text = fp.read()
        with open(path, "w", encoding="utf-8") as fp:
            fp.write(P.edit_once(text, old, new))
    return dst


@pytest.mark.parametrize("name,old,new", PC_PATCHES, ids=[p[0] for p in PC_PATCHES])
def test_c_stage_16_planted_pc_fault_reads_red(tmp_path, name, old, new):
    """@claim C-STAGE-16 a pipeline_config.py whose output depends on the QA config turns both 16k rows red; an
    unedited copy reads green on the same rows."""
    sc = P.load("C-STAGE-16", LANE)
    by = {r["name"]: r for r in sc["rows"]}
    assert PC_ROWS_16 and all(rn in by for rn in PC_ROWS_16)
    trees = (("control", _tree(os.path.join(str(tmp_path), "ctl"), PCS)),
             ("patched", _tree(os.path.join(str(tmp_path), "pat"), PCS, old, new)))
    for label, tree in trees:
        reds = []
        for rn in PC_ROWS_16:
            w, obs = P.exec_row(tmp_path, dict(by[rn], name=label + "-" + rn), XSTEPS, XACTS, tree=tree)
            reds.append((rn, P.judge_text(P.fill_exp(by[rn]["exp"], w), obs)))
        if label == "control":
            assert all(not got for _rn, got in reds), "control copy of pipeline_config.py reads red: %r" % (reds,)
        else:
            assert all(got for _rn, got in reds), \
                "planted fault %s read green on %r" % (name, [r for r, g in reds if not g])


def test_c_stage_16_planted_pc_fault_with_no_target_is_an_error(tmp_path):
    """@claim C-STAGE-16 a planted fault that hits nothing reads as an error, never as a green run."""
    with pytest.raises(P.NullTarget):
        _tree(tmp_path, PCS, "if this line never appears in pipeline_config:", "if False:")


# ---------------------------------------------------------------------------------------------------------
# Lane guards: the lane's own edits hit their targets, every doc row has a stored row, the lane's argv and
# its oracle constants equal the claims doc and recompute from first principles.
# ---------------------------------------------------------------------------------------------------------
DOC_ROWS = {"C-STAGE-14": "abcdefghijklmnopqrstuvwx", "C-STAGE-15": "abcde", "C-STAGE-16": "abcdefghijklm",
            "C-STAGE-17": "abc", "C-STAGE-18": "abcde"}


def test_every_config_edit_of_the_lane_hits_its_target_exactly_once():
    """@claim C-STAGE-16 each `cfg` edit changes the scratch config at exactly one place (a null edit would
    leave the row testing nothing)."""
    base = K.cfg_text("fake")
    seen = 0
    for claim, sc in sorted(SCEN.items()):
        for row in sc["rows"]:
            for st in row["setup"]:
                if st[0] == "cfg":
                    seen += 1
                    assert P.apply_ops(base, st[1]) != base, "%s row %s: the cfg edit changes nothing" % (claim, row["name"])
    assert seen >= 1


def test_every_row_the_claims_doc_names_has_a_stored_row():
    """@claim C-STAGE-14 the stored rows cover every row letter of C-STAGE-14 to C-STAGE-18 in the doc."""
    for claim, letters in sorted(DOC_ROWS.items()):
        have = {r["name"][:3] for r in SCEN[claim]["rows"]}
        for ch in letters:
            assert claim[-2:] + ch in have, "%s: the doc row %s%s has no stored row" % (claim, claim[-2:], ch)


def test_the_b1_argv_equals_the_claims_doc():
    """@claim C-STAGE-14 the lane's B1 argv equals the doc's definition of B1 (0.3)."""
    with open(K.CLAIMS_DOC, encoding="utf-8") as fp:
        line = next(ln for ln in fp.read().split("\n") if ln.startswith("B1 = `QC --repo REPO"))
    assert "`QC --repo REPO %s`" % " ".join(B1_ARGS) in line
    assert B1_FIRST == "build ok abcdef1234567890 driver_version=a0525dcd5b68"


def test_bj_a_oracle_equals_the_claims_doc():
    """@claim C-STAGE-15 BJ_A (the bytes B1 writes) equals the doc's block, 241 bytes with its final LF."""
    doc = K.doc_fence("B1 = ").encode("utf-8")
    assert K.bj_bytes() == doc
    assert len(doc) == 241 and doc.endswith(b"\n") and not doc.endswith(b"\n\n")
    assert K.sha(doc) == K.PIN["BJ"]
    assert list(json.loads(doc.decode("utf-8"))) == BJ_KEYS
    assert BJ_SPACED != doc and BJ_INSERT != doc and BJ_BUILT_AT != doc and BJ_SPACED.endswith(b"}")
    assert json.loads(BJ_INSERT.decode("utf-8")) == json.loads(doc.decode("utf-8"))
    assert list(json.loads(BJ_INSERT.decode("utf-8"))) == SPEC_ORDER


def test_driver_version_oracle_digests_reproduce(tmp_path):
    """@claim C-STAGE-15 every DV constant of the lane recomputes from the adapter files, from first principles."""
    adp = K.write_fake_adapters(str(tmp_path))
    assert K.dv_of(adp) == K.PIN["DV"]
    rows = []
    for name in sorted(os.listdir(adp)):
        with open(os.path.join(adp, name), "rb") as fp:
            rows.append("%s %s" % (name, K.sha(fp.read())))
    assert K.sha("".join(r + "\n" for r in rows)) == K.PIN["DV"]
    assert K.sha("\n".join(rows)) == K.PIN["DV_NOLF"], "the join without the final LF"
    assert K.PIN["DV_NOLF"] != K.PIN["DV"]
    bang = K.write_fake_adapters(os.path.join(str(tmp_path), "bang"), bang=True)
    assert K.dv_of(bang) == K.PIN["DV_BANG"] != K.PIN["DV"]
    with open(os.path.join(adp, "fake.md"), "rb") as fp:
        assert fp.read() == b"fake driver\n"
    with open(os.path.join(bang, "fake.md"), "rb") as fp:
        assert fp.read() == b"fake driver\n!"
    # a file in a subfolder: the relative path carries its folder
    os.makedirs(os.path.join(adp, "sub"))
    with open(os.path.join(adp, "sub", "x.md"), "w", encoding="utf-8", newline="") as fp:
        fp.write("x\n")
    assert K.dv_of(adp) == DV_SUB != K.PIN["DV"]
    # a folder link: os.walk does not follow it, so the digest stays; a walk that follows it adds its files
    os.makedirs(os.path.join(str(tmp_path), "elsewhere"))
    with open(os.path.join(str(tmp_path), "elsewhere", "y.md"), "w", encoding="utf-8", newline="") as fp:
        fp.write("y\n")
    adp2 = K.write_fake_adapters(os.path.join(str(tmp_path), "two"))
    os.symlink(os.path.join(str(tmp_path), "elsewhere"), os.path.join(adp2, "lnk"))
    assert K.dv_of(adp2) == K.PIN["DV"]
    rows2 = []
    for d, _dirs, files in os.walk(adp2, followlinks=True):
        for f in files:
            full = os.path.join(d, f)
            rel = os.path.relpath(full, adp2).replace(os.sep, "/")
            with open(full, "rb") as fp:
                rows2.append((rel.encode("utf-8"), "%s %s\n" % (rel, K.sha(fp.read()))))
    rows2.sort()
    assert K.sha("".join(r for _b, r in rows2)) == DV_LINK_MUTANT != K.PIN["DV"]
    # a file link (open question 11): the digest of regular files only is the pinned DV; a walk that reads each name
    # (the kit's dv_of does) hashes the link's target bytes under the link's name and lands on DV_FILELINK_MUTANT
    adp3 = K.write_fake_adapters(os.path.join(str(tmp_path), "three"))
    os.symlink(os.path.join(str(tmp_path), "elsewhere", "y.md"), os.path.join(adp3, "alias.md"))
    rows3 = []
    for name in sorted(os.listdir(adp3)):
        full = os.path.join(adp3, name)
        if os.path.islink(full):
            continue
        with open(full, "rb") as fp:
            rows3.append("%s %s\n" % (name, K.sha(fp.read())))
    assert K.sha("".join(rows3)) == K.PIN["DV"]
    assert K.dv_of(adp3) == DV_FILELINK_MUTANT != K.PIN["DV"]


def test_the_driver_version_literals_of_the_lane_appear_in_the_claims_doc():
    """@claim C-STAGE-15 the lane's driver_version literals equal the ones the doc prints."""
    with open(K.CLAIMS_DOC, encoding="utf-8") as fp:
        doc = fp.read()
    for lit in (DV_SUB, K.PIN["BJ"], K.PIN["DV"], K.PIN["DV_BANG"]):
        assert lit in doc, "the doc does not print %s" % lit
    assert K.PIN["DV_NOLF"][:8] in doc and K.PIN["DV"][:12] in doc and K.PIN["DV_BANG"][:12] in doc


def test_the_past_modification_time_of_row_15b_is_the_first_of_january_2001():
    """@claim C-STAGE-15 row 15b sets BJ's times to 2001-01-01 00:00:00 UTC."""
    import datetime
    assert datetime.datetime.fromtimestamp(PAST, datetime.timezone.utc).isoformat() == "2001-01-01T00:00:00+00:00"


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
