"""Lane qa-ring1 of the staging QA tests: C-STAGE-12, 21-27 and 36 of docs/specs/staging-qa-claims.md
(R-STAGE-07, 08, 14-17, 19-21, 23-26 and the zero-checks rule).

  C-STAGE-12  ring 1 refuses a results file that does not match the check file (file hash, id set, check hash)
  C-STAGE-21  the driver reports what it saw, never a verdict; a verdict key, a stale or foreign header is refused
  C-STAGE-22  the expect kinds judge the observed values, and the expect comes from the check file
  C-STAGE-23  every finding of ring 1 (no_evidence, evidence_hash, observed_missing, blocked, ...) and the counts
  C-STAGE-24  an unaddressed owner false positive stops ring 1 before it reads any result
  C-STAGE-25  evidence is found by the manifest and the results line only, inside the repo, kinds screenshot/readback
  C-STAGE-26  --verify-evidence re-hashes the manifest files and writes nothing
  C-STAGE-27  --prune keeps the run folders a build or the manifest still needs and touches nothing else
  C-STAGE-36  zero checks give no verdict in ring 1 and ring 2, before any other test

The live tests run `qa_check.py` (and `qa_owner.py` for the rows that record owner picks), which do not exist at
base, so each reads RED at once (K.need asserts the file; never a skip). The offline tests read the stored known-bad
fixtures (fixtures/known-bad/<claim id>.qa-ring1.json): the verdict says NO on every modelled mutant, a verdict that
accepts everything reads red, a patch that hits nothing reads as an error, the stored file equals the scenario.

Run:   nice -n 19 python3 -m pytest -q test_qa_check_ring1.py -p no:cacheprovider --basetemp=<dir>
Regen: python3 test_qa_check_ring1.py --regen
"""
import inspect
import json
import os
import re
import shutil
import sys

import pytest

import qa_kit as K
import qa_proof as P

LANE = "qa-ring1"
QCS = "qa_check.py"
QOS = "qa_owner.py"
S = ["--slug", "acme"]
ADP = "@OUT@/adapters"
B1_ARGS = S + ["--build", "--commit", "abcdef1", "--adapters", ADP]
RING1 = S + ["--ring", "1"]
RING2 = S + ["--ring", "2"]
RUN1 = ".truth/qa/acme/staging/run-1"
RUN2 = ".truth/qa/acme/staging/run-2"
RUN3 = ".truth/qa/acme/staging/run-3"
RUN4 = ".truth/qa/acme/staging/run-4"
RUN5 = ".truth/qa/acme/staging/run-5"
STAGING_DIR = ".truth/qa/acme/staging"
MT_REL = ".truth/qa/acme/mike-test.jsonl"
RING1_OK = "qa: ring=1 checks=3 pass=3 fail=0 blocked=0 sha=" + K.SHORT_FH


def ring_line(ring, n, p, f, b, sha, fp=None):
    """The first line of an exit 0 or exit 1 run (R-STAGE-17): `qa: ring=<1|2> checks=<n> pass=<p> fail=<f> blocked=<b> sha=<short>`
    (ring 2 adds ` false_positive=<fp>`)."""
    s = "qa: ring=%d checks=%d pass=%d fail=%d blocked=%d sha=%s" % (ring, n, p, f, b, sha)
    return s + (" false_positive=%d" % fp if fp is not None else "")


def _gexp(rc, status, qexit, first, nbytes=None, **more):
    """A gate row's expectation: GP exit, GP's own status, QC's exit, the row's report first line, one new row."""
    g = {"ok": status == "pass", "status": status, "exit": rc, "checker.exit": qexit}
    if nbytes is not None:
        g["checker.stdout_bytes"] = nbytes
    e = {"exit": rc, "gp": g, "delta": 1, "row": {"status": status}, "report_first": first}
    e.update(more)
    return e


# ---------------------------------------------------------------------------------------------------------
# What a test reads from outside: QC's stdout lines, the counts they print, the ledger bytes, the files.
# ---------------------------------------------------------------------------------------------------------
RING_RE = re.compile(r"qa: ring=([12]) checks=(\d+) pass=(\d+) fail=(\d+) blocked=(\d+) sha=([0-9a-f]+)"
                     r"(?: false_positive=(\d+))?")


def _qc_fields(r):
    """Values a row may pin, read by the test from QC's stdout. `counts_ok`: pass+fail+blocked = checks, fail =
    the distinct ids on finding lines other than `blocked`, blocked = the distinct ids on `blocked` lines."""
    ls = r.lines
    f = {"no_ring_line": not any(x.startswith("qa: ring=") for x in ls)}
    m = RING_RE.fullmatch(ls[0]) if ls else None
    if m:
        n, p, fl, b = (int(m.group(i)) for i in (2, 3, 4, 5))
        named = [x.split(" ", 1) for x in ls[1:] if " " in x]
        fail_ids = {x[1] for x in named if x[0] != "blocked"}
        blocked_ids = {x[1] for x in named if x[0] == "blocked"}
        f["counts_ok"] = (p + fl + b == n and fl == len(fail_ids) and b == len(blocked_ids))
    return f


def act_qcx(w, *args):
    """One QC run plus the fields read from its stdout."""
    r = w.qc(*args)
    r.obs_extra = {"fields": _qc_fields(r)}
    return r


def _sha_file(path):
    with open(path, "rb") as fp:
        return K.sha(fp.read())


def _tree_state(root):
    """Every file under root as {relative path: (sha256, mtime_ns)}, folders as a sorted list; links not followed."""
    files, dirs = {}, []
    for d, dnames, fnames in os.walk(root, followlinks=False):
        dirs.append(os.path.relpath(d, root))
        for f in fnames:
            full = os.path.join(d, f)
            rel = os.path.relpath(full, root)
            if os.path.islink(full):
                files[rel] = ("link:" + os.readlink(full), None)
            else:
                files[rel] = (_sha_file(full), os.stat(full).st_mtime_ns)
    return {"files": files, "dirs": sorted(dirs)}


# ---------------------------------------------------------------------------------------------------------
# Setup steps of this lane. The engine hands a lane step its arguments unfilled, so each fills its own paths.
# ---------------------------------------------------------------------------------------------------------
def _drv_zero(w, mode):
    """The honest driver on a check file that holds no check (CF0, CF0X): a header, no results line, no file (claims
    doc 36a: RJ with no results lines, EJ with no files). The shared kit's fake_driver indexes the parsed file's
    `check` key, which these two files lack, so it would raise a KeyError before it wrote anything."""
    assert mode == "all-ran", "no zero-check stand-in for driver mode %r" % (mode,)
    cf_bytes = w.read(w.CF)
    bj = json.loads(w.read(w.BJ).decode("utf-8"))
    for rel in (w.RJ, w.EJ, w.RN):
        if w.exists(rel):
            os.remove(w.p(rel))
    ks = K.run_numbers(w)
    n = (max(ks) + 1) if ks else 1
    w.write(".truth/qa/acme/staging/run-%d/run.json" % n, K.canon({"build_id": bj["build_id"]}) + b"\n")
    header = {"schema": "truth-qa-results/1", "ring": 1, "slug": "acme", "build_id": bj["build_id"],
              "driver_version": bj["driver_version"], "checks_file_sha256": K.sha(cf_bytes)}
    w.write(w.RJ, K.canon({"header": header, "results": []}) + b"\n")
    w.write(w.EJ, K.canon({"schema": "truth-qa-evidence/1", "slug": "acme", "files": []}) + b"\n")


def st_drv(w, mode="all-ran", over=None):
    """The fake driver. Mode killed-disobedient deletes nothing and writes nothing (claims doc 0.3); the shared kit
    deletes RJ, EJ and RN first for every mode, so this lane skips the kit for that one mode. A check file with no
    `[[check]]` table gets the lane's own zero-check stand-in."""
    if mode == "killed-disobedient":
        return
    if "check" not in K.parse_checks(w.read(w.CF).decode("utf-8")):
        _drv_zero(w, mode)
        return
    K.fake_driver(w, mode, over)


def st_g1(w):
    """G1 of the doc's 0.3: B1, the fake driver in mode all-ran, then GS (exit 0, one staging row, status pass)."""
    K.write_br(w, "ok")
    b1 = w.qc(*P.fill(B1_ARGS, w))
    assert b1.rc == 0, "G1: B1 exited %d: %r" % (b1.rc, b1.out)
    K.fake_driver(w, "all-ran")
    gs = w.GS()
    assert gs.rc == 0, "G1: GS exited %d: %r" % (gs.rc, gs.out[:300])
    assert [x.get("status") for x in w.ledger_rows("staging")] == ["pass"], "G1: not one staging row with pass"


def st_fp(w):
    """FP of claim 24: G1, PREP, PICK 01 pass, PICK 02 fail (note 'wrong status'), PICK 03 pass."""
    st_g1(w)
    P.qo_prep(w)
    for cid, ans, note in (("QA-ACME-01", "pass", None), ("QA-ACME-02", "fail", "wrong status"),
                           ("QA-ACME-03", "pass", None)):
        r = P.qo_pick(w, cid, ans, note)
        assert r.rc == 0, "FP: PICK %s %s exited %d: %r" % (cid, ans, r.rc, r.out)


def st_hpr(w):
    """HPR: a hand-written pass row for stage staging (ring 1 refuses zero checks, so GS cannot write one)."""
    r = w.lg("--slug", "acme", "gate", "--stage", "staging", "--checker", "qa_check.py", "--status", "pass",
             "--input", w.CF, "--input", w.BJ, "--input", w.RJ, "--input", w.EJ)
    assert r.rc == 0, "HPR: ledger gate exited %d: %r" % (r.rc, r.out)
    assert w.ledger_rows("staging")[-1].get("status") == "pass", "HPR: no pass row"


def st_rm(w, rel):
    os.remove(w.p(P.fill(rel, w)))


def st_rmtree(w, rel):
    shutil.rmtree(w.p(P.fill(rel, w)))


def cf_variant_text(which):
    """CF0 (top keys only), CF0X (CF0 plus three exempts, each with a reason) or CHECKS_12 as text."""
    if which == "cf0":
        return K.CHECKS_HEAD
    if which == "cf0x":
        return K.CHECKS_HEAD + "".join(
            '\n[[exempt]]\nrequirement = "R-ACME-0%d"\nreason = "no ui"\n' % k for k in (1, 2, 3))
    if which == "cf12":
        return K.checks_12_text()
    raise AssertionError("unknown cf text %r" % (which,))


def st_cf_text(w, which):
    """Write one of the cf_variant_text files into CF."""
    w.write(w.CF, cf_variant_text(which))


def st_hl(w, d):
    """HL: one hand-written owner line in MT (keys sorted, compact, one LF), the way QO writes it."""
    w.write(MT_REL, json.dumps(P.fill(d, w), sort_keys=True, separators=(",", ":")) + "\n")


def st_mt_empty(w):
    w.write(MT_REL, b"")


def st_rjtext(w, text):
    w.write(w.RJ, text)


def _load_rj(w):
    return json.loads(w.read(w.RJ).decode("utf-8"))


def _save_rj(w, d):
    w.write(w.RJ, K.canon(d) + b"\n")


def st_rjx(w, kind, *a):
    """Edit the results lines of RJ. kinds: drop(id) | copy(src, new) | dup(id). Each asserts exactly one hit."""
    d = _load_rj(w)
    lines = d["results"]
    ids = [x["id"] for x in lines]
    cid = a[0]
    assert ids.count(cid) == 1, "rjx %s: %s occurs %d times" % (kind, cid, ids.count(cid))
    line = next(x for x in lines if x["id"] == cid)
    if kind == "drop":
        d["results"] = [x for x in lines if x["id"] != cid]
    elif kind == "copy":
        new = json.loads(json.dumps(line))
        new["id"] = a[1]
        lines.append(new)
    elif kind == "dup":  # the same line again, right after itself
        lines.insert(lines.index(line) + 1, json.loads(json.dumps(line)))
    else:
        raise AssertionError("unknown rjx kind %r" % (kind,))
    _save_rj(w, d)


def _ev(line, ekind):
    hits = [e for e in line["evidence"] if e["kind"] == ekind]
    assert len(hits) == 1, "%s holds %d %s entries" % (line["id"], len(hits), ekind)
    return hits[0]


def st_lnx(w, kind, cid, ekind, *a):
    """Edit one evidence entry of one results line. kinds: drop | set(key, value)."""
    d = _load_rj(w)
    line = next(x for x in d["results"] if x["id"] == cid)
    e = _ev(line, ekind)
    if kind == "drop":
        line["evidence"] = [x for x in line["evidence"] if x is not e]
    elif kind == "set":
        e[a[0]] = P.fill(a[1], w)
    else:
        raise AssertionError("unknown lnx kind %r" % (kind,))
    _save_rj(w, d)


def _load_ej(w):
    return json.loads(w.read(w.EJ).decode("utf-8"))


def _save_ej(w, d):
    d["files"] = sorted(d["files"], key=lambda x: x["path"])
    w.write(w.EJ, K.canon(d) + b"\n")


def st_ejx(w, kind, *a):
    """Edit the manifest. kinds: add(id, path) for a real file | drop(path) | set(path, key, value)."""
    d = _load_ej(w)
    if kind == "add":
        cid, path = a
        d["files"].append({"id": cid, "path": path, "sha256": _sha_file(w.p(path))})
    elif kind == "drop":
        hits = [x for x in d["files"] if x["path"] == a[0]]
        assert len(hits) == 1, "ejx drop: %d entries for %s" % (len(hits), a[0])
        d["files"] = [x for x in d["files"] if x is not hits[0]]
    elif kind == "set":
        hits = [x for x in d["files"] if x["path"] == a[0]]
        assert len(hits) == 1, "ejx set: %d entries for %s" % (len(hits), a[0])
        hits[0][a[1]] = P.fill(a[2], w)
    else:
        raise AssertionError("unknown ejx kind %r" % (kind,))
    _save_ej(w, d)


def st_bang(w):
    """Append one `!` to the fake adapter file, so the adapters digest changes."""
    with open(os.path.join(w.adapters, "fake.md"), "a", encoding="utf-8", newline="") as fp:
        fp.write("!")


def st_png(w, rel):
    """A new png file with fixed bytes (an evidence-shaped file no line lists)."""
    w.write(P.fill(rel, w).replace(w.repo + "/", ""), b"\x89PNG stray\n")


XSTEPS = {"drv": st_drv, "g1": st_g1, "fp": st_fp, "hpr": st_hpr, "rm": st_rm, "rmtree": st_rmtree,
          "cftext": st_cf_text, "hl": st_hl, "mtempty": st_mt_empty, "rjtext": st_rjtext, "rjx": st_rjx,
          "lnx": st_lnx, "ejx": st_ejx, "bang": st_bang, "png": st_png}
XACTS = {"qcx": act_qcx}


# ---------------------------------------------------------------------------------------------------------
# Live tests. Each runs the stored rows of one claim against the real script, one fresh scratch repo per row.
# Today qa_check.py does not exist, so each of these reads RED at once (K.need asserts the file; never a skip).
# ---------------------------------------------------------------------------------------------------------
def _live(claim, tmp_path, only=None, script=QCS, tree=None):
    P.run_live(tmp_path, P.load(claim, LANE), script, extra_steps=XSTEPS, extra_acts=XACTS, only=only, tree=tree)


def _live_both(claim, tmp_path, only=None, tree=None):
    """A row that runs QO as well as QC: both scripts must exist."""
    K.need(QOS, tree)
    _live(claim, tmp_path, only=only, tree=tree)


SCEN = {}


# ---------------------------------------------------------------------------------------------------------
# Row helpers shared by the claims of this lane
# ---------------------------------------------------------------------------------------------------------
RJ_REL = K.World.RJ
EJ_REL = K.World.EJ
BJ_REL = K.World.BJ
CF_REL = K.World.CF
G_B1 = [["build", "ok"]]


def gate_ok_obs(first):
    """The modelled observation of a gate run whose ring wrongly says pass: GP exit 0, one pass row."""
    return {"rc": 0, "gp": {"ok": True, "status": "pass", "exit": 0, "checker": {"exit": 0}},
            "row": {"status": "pass", "report": first + "\n"}}


def gate_fail_obs(first):
    """The modelled observation of a gate run whose report opens with another line (the row stays a fail row)."""
    return {"row": {"status": "fail", "report": first + "\n"}}


def ring_rows(rows, tag, setup, first, mut=(), gmut=(), base=G_B1, gs=True, gpre="21g-"):
    """The runs a doc row names: QC `--ring 1` direct (exit 2 and the first line) and, when `gs`, through GS (process
    exit 1, one new staging row with status fail, the report opens with the same line). The doc names the GS runs
    as one row, 21g, so they all carry the `gpre` prefix."""
    st = [list(x) for x in base] + [list(x) for x in setup]
    rows.append(P.R(tag, ["qcx"] + RING1, {"exit": 2, "first": first}, setup=st, mut=list(mut)))
    if gs:
        rows.append(P.R(gpre + tag, ["gs"], _gexp(1, "fail", 2, first), setup=st, mut=list(gmut)))


# ---------------------------------------------------------------------------------------------------------
# C-STAGE-12: ring 1 refuses results for another file, id set or check, in that order
# ---------------------------------------------------------------------------------------------------------
ZERO = "0" * 64
G_ALL = [["build", "ok"], ["drv", "all-ran"]]  # B1, then the fake driver in mode all-ran (RJ and EJ on disk)
REWORD = [["replace", 'expect_text = "The status says Paid."', 'expect_text = "The status reads Paid."',
           "QA-ACME-02"]]
RING1_REWORD_OK = ring_line(1, 3, 3, 0, 0, K.short(K.PIN["FH_REWORD"]))


def _c12():
    rows = []

    def both(tag, setup, first, mut=(), gmut=(), base=G_ALL):
        """The two runs one doc row names: QC direct (exit 2, the first line) and through GS (process exit 1, one new
        staging row with status fail, the row's report opens with the same line)."""
        st = [list(x) for x in base] + [list(x) for x in setup]
        rows.append(P.R(tag, ["qcx"] + RING1, {"exit": 2, "first": first}, setup=st, mut=list(mut)))
        rows.append(P.R(tag + "-gs", ["gs"], _gexp(1, "fail", 2, first), setup=st, mut=list(gmut)))

    zero_all = [["rj", "*", "checks_file_sha256", ZERO], ["rjh", "checks_file_sha256", ZERO]]
    cut03 = [["rjx", "drop", "QA-ACME-03"]]
    ok = RING1_OK + "\n"

    def gate_fail(report_line):
        return {"row": {"status": "fail", "report": report_line + "\n"}}

    both("12a", cut03 + zero_all, "no_verdict file_hash",
         mut=[("id-set-before-file-hash", {"out": "no_verdict id_set\n"})],
         gmut=[("id-set-before-file-hash", gate_fail("no_verdict id_set"))])
    both("12b", cut03 + [["rj", "QA-ACME-01", "check_sha256", ZERO]], "no_verdict id_set",
         mut=[("check-hash-before-id-set", {"out": "no_verdict check_hash QA-ACME-01\n"})],
         gmut=[("check-hash-before-id-set", gate_fail("no_verdict check_hash QA-ACME-01"))])
    both("12c", zero_all + [["rj", "QA-ACME-01", "check_sha256", ZERO]], "no_verdict file_hash",
         mut=[("check-hash-before-file-hash", {"out": "no_verdict check_hash QA-ACME-01\n"})],
         gmut=[("check-hash-before-file-hash", gate_fail("no_verdict check_hash QA-ACME-01"))])
    both("12d-1", cut03, "no_verdict id_set",
         mut=[("missing-line-passes", {"rc": 0, "out": ring_line(1, 3, 2, 0, 0, K.SHORT_FH) + "\n"})])
    both("12d-2", [["rjx", "copy", "QA-ACME-03", "QA-ACME-99"]], "no_verdict id_set",
         mut=[("added-line-passes", {"rc": 0, "out": ok})])
    both("12d-3", [["rjx", "dup", "QA-ACME-02"]], "no_verdict id_set",
         mut=[("ids-as-sets", {"rc": 0, "out": ok})],
         gmut=[("ids-as-sets", {"rc": 0, "gp": {"ok": True, "status": "pass", "exit": 0, "checker": {"exit": 0}},
                                "row": {"status": "pass", "report": ok}})])
    both("12e", [["cf", REWORD], ["drv", "all-ran"], ["rj", "QA-ACME-02", "check_sha256", "@PIN:CH2@"]],
         "no_verdict check_hash QA-ACME-02", base=[["build", "ok"]],
         mut=[("ch-from-results-line", {"rc": 0, "out": RING1_REWORD_OK + "\n"})],
         gmut=[("ch-from-results-line", {"rc": 0, "gp": {"ok": True, "status": "pass", "exit": 0,
                                                         "checker": {"exit": 0}},
                                         "row": {"status": "pass", "report": RING1_REWORD_OK + "\n"}})])
    both("12f", [["rj", "QA-ACME-01", "check_sha256", ZERO], ["rj", "QA-ACME-03", "check_sha256", ZERO]],
         "no_verdict check_hash QA-ACME-01",
         mut=[("last-bad-id-named", {"out": "no_verdict check_hash QA-ACME-03\n"}),
              ("ch-from-results-line", {"rc": 0, "out": ok})],
         gmut=[("last-bad-id-named", gate_fail("no_verdict check_hash QA-ACME-03"))])
    both("12g", [["rj", "*", "checks_file_sha256", ZERO]], "no_verdict file_hash",
         mut=[("file-hash-from-header-only", {"rc": 0, "out": ok})],
         gmut=[("file-hash-from-header-only",
                {"rc": 0, "gp": {"ok": True, "status": "pass", "exit": 0, "checker": {"exit": 0}},
                 "row": {"status": "pass", "report": ok}})])
    rows.append(P.R("12z", ["qcx"] + RING1, {"exit": 0, "first": RING1_OK, "findings_none": True}, setup=G_ALL,
                    mut=[("refuses-everything", {"rc": 2, "out": "no_verdict file_hash\n"})]))
    rows.append(P.R("12z-gs", ["gs"], _gexp(0, "pass", 0, RING1_OK), setup=G_ALL,
                    mut=[("refuses-everything",
                          {"rc": 1, "gp": {"ok": False, "status": "fail", "exit": 1, "checker": {"exit": 2}},
                           "row": {"status": "fail", "report": "no_verdict file_hash\n"}})]))
    return P.scen("C-STAGE-12", LANE,
                  ["check-hash-before-id-set", "ids-as-sets", "file-hash-from-header-only", "ch-from-results-line",
                   "last-bad-id-named", "id-set-before-file-hash", "check-hash-before-file-hash",
                   "refuses-everything"], rows)


SCEN["C-STAGE-12"] = _c12()


def test_c_stage_12_ring1_refuses_another_file_id_set_or_check_in_that_order(tmp_path):
    """@claim C-STAGE-12 ring 1 exits 2 with `no_verdict file_hash`, else `id_set`, else `check_hash <id>`; each refusal
    through GS adds one fail row whose report opens with the same line; the honest RJ passes."""
    _live("C-STAGE-12", tmp_path)


# ---------------------------------------------------------------------------------------------------------
# C-STAGE-21: ring 1 refuses a driver answer with a verdict, no header, or another build or driver
# ---------------------------------------------------------------------------------------------------------
def _c21():
    rows = []
    ok = RING1_OK
    ok_blocked = ring_line(1, 3, 2, 0, 1, K.SHORT_FH)
    verdict = "no_verdict driver_verdict"

    # 21a: a verdict anywhere (a status outside ran and blocked, a pass or fail key, a verdict key at any depth)
    for tag, mode in (("21a-v1", "verdict-key-1"), ("21a-v2", "verdict-key-2"), ("21a-v3", "verdict-key-3")):
        ring_rows(rows, tag, [["drv", mode]], verdict)
    ring_rows(rows, "21a-v4", [["drv", "verdict-key-4"]], verdict,
              mut=[("verdict-top-level-only", {"rc": 0, "out": ok + "\n"})],
              gmut=[("verdict-top-level-only", gate_ok_obs(ok))])
    for tag, status in (("21a-fail", "fail"), ("21a-passed", "passed"), ("21a-failed", "failed"),
                        ("21a-skipped", "skipped")):
        m = [] if status == "fail" else [("only-pass-fail-statuses-refused", {"rc": 0, "out": ok + "\n"})]
        g = [] if status == "fail" else [("only-pass-fail-statuses-refused", gate_ok_obs(ok))]
        ring_rows(rows, tag, [["drv", "all-ran"], ["rj", "QA-ACME-01", "status", status]], verdict, mut=m, gmut=g)
    ring_rows(rows, "21a-obs", [["drv", "all-ran"], ["rj", "QA-ACME-03", "observed", {"count": "3", "verdict": "pass"}]],
              verdict, mut=[("verdict-top-level-only", {"rc": 0, "out": ok + "\n"})],
              gmut=[("verdict-top-level-only", gate_ok_obs(ok))])

    # 21b: no header (a missing, unparseable or header-less RJ)
    no_hdr = "no_verdict no_header"
    ring_rows(rows, "21b-nohdr", [["drv", "no-header"]], no_hdr)
    ring_rows(rows, "21b-badjson", [["drv", "bad-json"]], no_hdr)
    ring_rows(rows, "21b-rjgone", [["drv", "all-ran"], ["rm", RJ_REL]], no_hdr, gs=False,
              mut=[("missing-rj-read-as-zero-results", {"out": "no_verdict id_set\n"})])
    ring_rows(rows, "21b-empty", [["drv", "all-ran"], ["rjtext", "[]\n"]], no_hdr, gs=False)

    # 21c: a header from another build
    ring_rows(rows, "21c-stale", [["drv", "stale-header"]], "no_verdict build_mismatch")

    # 21d: a header from another driver, or none
    dvm = [("driver-version-not-compared", {"rc": 0, "out": ok + "\n"})]
    dvg = [("driver-version-not-compared", gate_ok_obs(ok))]
    ring_rows(rows, "21d-wrongdv", [["drv", "wrong-dv"]], "no_verdict driver_version", mut=dvm, gmut=dvg)
    ring_rows(rows, "21d-nodv", [["drv", "no-dv"]], "no_verdict driver_version",
              mut=dvm + [("dv-only-when-present", {"rc": 0, "out": ok + "\n"})],
              gmut=dvg + [("dv-only-when-present", gate_ok_obs(ok))])

    # 21e: a blocked line with no reason, or a blank one
    bad = "no_verdict bad_results"
    rm = [("reason-presence-only", {"rc": 0, "out": ok_blocked + "\n"})]
    rg = [("reason-presence-only", gate_ok_obs(ok_blocked))]
    ring_rows(rows, "21e-noreason", [["drv", "blocked-no-reason"]], bad)
    ring_rows(rows, "21e-empty", [["drv", "blocked-02", {"QA-ACME-02": {"reason": ""}}]], bad, mut=rm, gmut=rg)
    ring_rows(rows, "21e-spaces", [["drv", "blocked-02", {"QA-ACME-02": {"reason": "   "}}]], bad, mut=rm, gmut=rg)

    # 21f: a driver that was killed (its RJ and EJ gone) and one that ignored the kill (the old RJ stays)
    f21 = [["g1"], ["bang"], ["build", "ok"]]
    ring_rows(rows, "21f-killed", f21 + [["drv", "killed"]], no_hdr, base=[], gs=False,
              mut=[("missing-rj-read-as-zero-results", {"out": "no_verdict id_set\n"})])
    ring_rows(rows, "21f-disobedient", f21 + [["drv", "killed-disobedient"]], "no_verdict driver_version", base=[],
              gs=False, mut=[("driver-version-not-compared", {"rc": 0, "out": ok + "\n"})])

    # 21z: the control, an honest answer passes
    rows.append(P.R("21z", ["qcx"] + RING1, {"exit": 0, "first": RING1_OK, "findings_none": True},
                    setup=G_B1 + [["drv", "all-ran"]],
                    mut=[("refuses-everything", {"rc": 2, "out": "no_verdict driver_verdict\n"})]))
    return P.scen("C-STAGE-21", LANE,
                  ["only-pass-fail-statuses-refused", "verdict-top-level-only", "dv-only-when-present",
                   "reason-presence-only", "missing-rj-read-as-zero-results", "driver-version-not-compared",
                   "refuses-everything"], rows)


SCEN["C-STAGE-21"] = _c21()


def test_c_stage_21_ring1_refuses_a_verdict_a_missing_header_another_build_or_driver_or_a_blank_reason(tmp_path):
    """@claim C-STAGE-21 ring 1 exits 2 with the exact first line for each driver fault (driver_verdict, no_header,
    build_mismatch, driver_version, bad_results); through GS a refusal adds one fail row; the honest answer passes."""
    _live("C-STAGE-21", tmp_path)


# ---------------------------------------------------------------------------------------------------------
# C-STAGE-22: ring 1 applies each check's own expect from the check file
# ---------------------------------------------------------------------------------------------------------
MISSING = "<key missing>"  # a table cell for a results line whose observed object has no `total` key
SUP_TWO = "\u00b2"  # superscript two: str.isdigit() is True, int() raises ValueError (judge round 1, survivor 3)
ARABIC_THREE = "\u0663"  # Arabic-Indic three: str.isdecimal() is True, int() gives 3, yet it is no ASCII digit (OQ10)
EXPECT_01 = 'expect = {kind = "equals", read = "total", value = "120.00"}'
FINDING_01 = "expect_failed QA-ACME-01"
# The doc's table of claim 22: (kind, value, v that passes, v that fails); None is null.
T22 = [
    ("equals", "120.00", ["120.00"], ["120.0", "120.00 ", None, MISSING]),
    ("contains", "20.0", ["120.00"], ["12.00", None]),
    ("matches", "20\\.0", ["120.00"], ["12000", None]),
    ("matches", "^20", ["20.5"], ["120.00"]),
    ("visible", None, ["120.00"], ["", "   ", None]),
    ("absent", None, [None], ["120.00", ""]),
    ("count", "3", ["3", "03"], ["3 items", "+3", " 3", "0_3", "4", None, SUP_TWO, ARABIC_THREE]),
]


def _expect_op(kind, value, check="QA-ACME-01", old=EXPECT_01, read="total"):
    """A scoped edit of one check's `expect` line (visible and absent carry no value)."""
    new = "expect = {kind = %s, read = %s%s}" % (json.dumps(kind), json.dumps(read),
                                                  "" if value is None else ", value = %s" % json.dumps(value))
    return ["replace", old, new, check]


def _fh_short_after(ops):
    """The short FH of CHECKS_A after the edits, from the oracle (never from the code under test)."""
    return K.short(K.fh(P.apply_ops(K.checks_text(), ops)))


def _over_total(v):
    """The fake driver's override for QA-ACME-01: observed `total` and the readback of that value."""
    if v is MISSING:
        return {"observed": {}, "readback": "Not found"}
    if v is None:
        return {"observed": {"total": None}, "readback": "Not found"}
    return {"observed": {"total": v}, "readback": "Order total: " + v}


def _pass_line(fhs):
    return ring_line(1, 3, 3, 0, 0, fhs)


def _fail_line(fhs):
    return ring_line(1, 3, 2, 1, 0, fhs)


def _r22_pass(tag, setup, fhs, mut=()):
    exp = {"exit": 0, "first": _pass_line(fhs), "findings_none": True, "fields": {"counts_ok": True}}
    return P.RF(tag, ["qcx"] + RING1, exp, setup=setup, mut=list(mut))


def _r22_fail(tag, setup, fhs, finding=FINDING_01, mut=()):
    exp = {"exit": 1, "first": _fail_line(fhs), "findings_exact": [finding], "fields": {"counts_ok": True}}
    return P.RF(tag, ["qcx"] + RING1, exp, setup=setup, mut=list(mut))


def _c22():
    rows = []
    ok = lambda fhs: {"rc": 0, "out": _pass_line(fhs) + "\n"}
    bad = lambda fhs: {"rc": 1, "out": _fail_line(fhs) + "\n" + FINDING_01 + "\n"}
    crash = {"rc": 1, "out": "", "err": "Traceback (most recent call last):\nValueError\n",
             "fields": {"no_ring_line": True}}
    seen = {}
    for kind, value, passing, failing in T22:
        seen[kind] = seen.get(kind, 0) + 1
        group = kind if seen[kind] == 1 else "%s%d" % (kind, seen[kind])
        ops = [_expect_op(kind, value)]
        fhs = _fh_short_after(ops)
        for part, vs in (("p", passing), ("f", failing)):
            for i, v in enumerate(vs, 1):
                tag = "22a-%s-%s%d" % (group, part, i)
                setup = [["build", "ok"], ["cf", ops], ["drv", "all-ran", {"QA-ACME-01": _over_total(v)}]]
                mut = []
                if (kind, value, v) == ("matches", "20\\.0", "120.00"):
                    mut.append(("fullmatch-for-matches", bad(fhs)))
                if kind == "count" and v in ("+3", " 3", "0_3"):
                    mut.append(("int-without-digit-test", ok(fhs)))
                if kind == "count" and v == SUP_TWO:
                    # int() with no digit test, and isdigit() before int(): the superscript passes the guard, int()
                    # raises, and QC dies with a traceback (exit 1, no ring line, no finding line)
                    mut.append(("int-without-digit-test", crash))
                    mut.append(("isdigit-then-int", crash))
                if kind == "count" and v == ARABIC_THREE:
                    # int() with no digit test, isdigit() or isdecimal() before int(): all read U+0663 as 3, a match
                    mut.append(("int-without-digit-test", ok(fhs)))
                    mut.append(("isdigit-then-int", ok(fhs)))
                    mut.append(("isdecimal-then-int", ok(fhs)))
                if kind == "visible" and v == "   ":
                    mut.append(("visible-as-bool", ok(fhs)))
                if kind == "absent" and v == "":
                    mut.append(("absent-as-not-v", ok(fhs)))
                if kind == "equals" and v == "120.00 ":
                    mut.append(("equals-as-contains", ok(fhs)))
                rows.append((_r22_pass if part == "p" else _r22_fail)(tag, setup, fhs, mut=mut))
    # 22b: the right value under another check's read name
    rows.append(_r22_fail("22b", [["build", "ok"], ["drv", "all-ran", {"QA-ACME-01": {"observed": {"status": "120.00"}}}]],
                          K.SHORT_FH, mut=[("read-name-ignored", ok(K.SHORT_FH))]))
    # 22c: CF's expect value changed to 119.00, the driver honest
    ops_c = [["replace", 'value = "120.00"', 'value = "119.00"', "QA-ACME-01"]]
    rows.append(_r22_fail("22c", [["build", "ok"], ["cf", ops_c], ["drv", "all-ran"]], _fh_short_after(ops_c)))
    # 22d: observed 119.00 against CF's 120.00; then the same line carrying its own matching expect
    rows.append(_r22_fail("22d-1", [["build", "ok"], ["drv", "one-expect-fail"]], K.SHORT_FH))
    own = {"kind": "equals", "read": "total", "value": "119.00"}
    rows.append(_r22_fail("22d-2", [["build", "ok"], ["drv", "one-expect-fail", {"QA-ACME-01": {"extra": {"expect": own}}}]],
                          K.SHORT_FH, mut=[("expect-from-results-line", ok(K.SHORT_FH))]))
    # 22e: paid-in-full passes under `contains Paid` and fails once CF asks `equals Paid`
    rows.append(_r22_pass("22e-1", [["build", "ok"], ["drv", "paid-in-full"]], K.SHORT_FH))
    ops_e = [_expect_op("equals", "Paid", check="QA-ACME-02", read="status",
                        old='expect = {kind = "contains", read = "status", value = "Paid"}')]
    rows.append(_r22_fail("22e-2", [["build", "ok"], ["cf", ops_e], ["drv", "paid-in-full"]], _fh_short_after(ops_e),
                          finding="expect_failed QA-ACME-02",
                          mut=[("contains-for-equals", {"rc": 0, "out": _pass_line(_fh_short_after(ops_e)) + "\n"})]))
    return P.scen("C-STAGE-22", LANE,
                  ["fullmatch-for-matches", "int-without-digit-test", "visible-as-bool", "absent-as-not-v",
                   "expect-from-results-line", "read-name-ignored", "equals-as-contains", "contains-for-equals",
                   "isdigit-then-int", "isdecimal-then-int"], rows)


SCEN["C-STAGE-22"] = _c22()


def test_c_stage_22_ring1_applies_each_checks_own_expect_from_the_check_file(tmp_path):
    """@claim C-STAGE-22 each expect kind (equals, contains, matches, visible, absent, count) passes and fails on the
    doc's values; the expect comes from CF, never from the results line; the read name decides which value counts."""
    _live("C-STAGE-22", tmp_path)


# ---------------------------------------------------------------------------------------------------------
# C-STAGE-23: ring 1 prints one finding line per evidence fault, and the counts add up
# ---------------------------------------------------------------------------------------------------------
def st_wr(w, rel, text):
    """Write one file (text or bytes) at a repo-relative path."""
    w.write(rel, text)


XSTEPS["wr"] = st_wr

PNG01 = RUN1 + "/QA-ACME-01.png"
TXT01 = RUN1 + "/QA-ACME-01.txt"
TXT03 = RUN1 + "/QA-ACME-03.txt"
EXTRA_PNG = RUN1 + "/extra.png"
ALL_RAN = [["build", "ok"], ["drv", "all-ran"]]


def _r23(tag, setup, first, exact=None, contains=None, name=None, mut=(), exit_code=1):
    """One row of claim 23: QC `--ring 1` after B1, the driver and the edits. Every row pins the counting rule of 23i
    (the field counts_ok, which the test reads from the stdout) and, where a name is given, that every finding line
    names the one check the row touches."""
    exp = {"exit": exit_code, "first": first, "fields": {"counts_ok": True}}
    if exact is not None:
        exp["findings_exact"] = list(exact)
    if contains:
        exp["findings_contains"] = list(contains)
    if name:
        exp["all_name"] = name
    return P.RF(tag, ["qcx"] + RING1, exp, setup=[list(x) for x in setup], mut=list(mut))


def _c23():
    rows = []
    sha = K.SHORT_FH
    ok = {"rc": 0, "out": RING1_OK + "\n"}
    miscount = {"counts_ok": False}

    # 23a: the screenshot file gone
    rows.append(_r23("23a", ALL_RAN + [["rm", PNG01]], ring_line(1, 3, 2, 1, 0, sha),
                     contains=["no_evidence QA-ACME-01"], name="QA-ACME-01",
                     mut=[("no-evidence-on-listing-only", ok)]))
    # 23b: the read-back rewritten (same file name, other bytes): the hash differs and the value left the text
    rows.append(_r23("23b", ALL_RAN + [["wr", TXT01, "Order total: 999\n"]], ring_line(1, 3, 2, 1, 0, sha),
                     contains=["observed_missing QA-ACME-01", "evidence_hash QA-ACME-01"], name="QA-ACME-01",
                     mut=[("pass-as-n-minus-findings",
                           {"rc": 1, "fields": miscount,
                            "out": ring_line(1, 3, 1, 2, 0, sha) + "\nobserved_missing QA-ACME-01\n"
                                   "evidence_hash QA-ACME-01\n"}),
                          ("evidence-hash-not-compared",
                           {"rc": 1, "out": ring_line(1, 3, 2, 1, 0, sha) + "\nobserved_missing QA-ACME-01\n"})]))
    # 23c: a liar (the observed value never appears in the read-back, every hash agrees)
    rows.append(_r23("23c", [["build", "ok"], ["drv", "liar"]], ring_line(1, 3, 2, 1, 0, sha),
                     exact=["observed_missing QA-ACME-02"], name="QA-ACME-02",
                     mut=[("observed-missing-skipped-when-hashes-agree", ok)]))
    # 23d: a blocked check is a finding, counted in blocked and never in fail
    rows.append(_r23("23d", [["build", "ok"], ["drv", "blocked-02"]], ring_line(1, 3, 2, 0, 1, sha),
                     exact=["blocked QA-ACME-02"],
                     mut=[("blocked-counted-in-fail",
                           {"fields": miscount, "out": ring_line(1, 3, 2, 1, 0, sha) + "\nblocked QA-ACME-02\n"})]))
    # 23e: the manifest and the results lines must agree both ways
    rows.append(_r23("23e-1", ALL_RAN + [["png", EXTRA_PNG], ["ejx", "add", "QA-ACME-01", EXTRA_PNG]],
                     ring_line(1, 3, 2, 1, 0, sha), contains=["evidence_not_in_manifest QA-ACME-01"],
                     name="QA-ACME-01", mut=[("manifest-one-way", ok)]))
    rows.append(_r23("23e-2", ALL_RAN + [["ejx", "drop", TXT03]], ring_line(1, 3, 2, 1, 0, sha),
                     contains=["evidence_not_in_manifest QA-ACME-03"], name="QA-ACME-03",
                     mut=[("manifest-one-way-reverse", ok)]))
    # 23f: a line with no read-back entry, and a manifest without it, is no evidence
    rows.append(_r23("23f", ALL_RAN + [["lnx", "drop", "QA-ACME-03", "readback"], ["ejx", "drop", TXT03]],
                     ring_line(1, 3, 2, 1, 0, sha), contains=["no_evidence QA-ACME-03"], name="QA-ACME-03",
                     mut=[("readback-not-required", ok)]))
    # 23g: two kinds at once pin the counting rules
    over = {"QA-ACME-01": {"observed": {"total": "119.00"}, "readback": "Order total: 119.00"}}
    rows.append(_r23("23g", [["build", "ok"], ["drv", "blocked-02", over]], ring_line(1, 3, 1, 1, 1, sha),
                     exact=["blocked QA-ACME-02", "expect_failed QA-ACME-01"],
                     mut=[("blocked-counted-in-fail",
                           {"fields": miscount,
                            "out": ring_line(1, 3, 1, 2, 0, sha) + "\nblocked QA-ACME-02\nexpect_failed QA-ACME-01\n"}),
                          ("blocked-not-counted",
                           {"fields": miscount,
                            "out": ring_line(1, 3, 1, 1, 0, sha) + "\nblocked QA-ACME-02\nexpect_failed QA-ACME-01\n"})]))
    # 23h: twelve checks, every one passes; the sha in the first line comes from the oracle's hash of those bytes
    sha12 = K.short(K.fh(K.checks_12_text()))
    exp = {"exit": 0, "first": ring_line(1, 12, 12, 0, 0, sha12), "findings_none": True,
           "fields": {"counts_ok": True}}
    rows.append(P.RF("23h", ["qcx"] + RING1, exp, setup=[["build", "ok"], ["cftext", "cf12"], ["drv", "all-ran"]],
                     mut=[("sha-from-another-file", {"out": ring_line(1, 12, 12, 0, 0, sha) + "\n"}),
                          ("counts-capped-at-three", {"fields": miscount, "out": ring_line(1, 12, 3, 0, 0, sha12) + "\n"})]))
    return P.scen("C-STAGE-23", LANE,
                  ["no-evidence-on-listing-only", "pass-as-n-minus-findings", "evidence-hash-not-compared",
                   "observed-missing-skipped-when-hashes-agree", "blocked-counted-in-fail", "manifest-one-way",
                   "manifest-one-way-reverse", "readback-not-required", "blocked-not-counted",
                   "sha-from-another-file", "counts-capped-at-three"], rows)


SCEN["C-STAGE-23"] = _c23()


def test_c_stage_23_ring1_prints_one_finding_per_evidence_fault_and_the_counts_add_up(tmp_path):
    """@claim C-STAGE-23 ring 1 prints no_evidence, evidence_hash, evidence_not_in_manifest, observed_missing, blocked
    and expect_failed lines for the doc's edits, exits 1 on any finding, and pass + fail + blocked = checks (23i,
    which also covers every row of C-STAGE-22)."""
    _live("C-STAGE-23", tmp_path)


# ---------------------------------------------------------------------------------------------------------
# C-STAGE-24: a recorded false positive blocks a plain staging rerun until the check or the driver changes
# ---------------------------------------------------------------------------------------------------------
def st_pick(w, cid, ans, note=None):
    """One owner pick through the real QO `record` (the line in MT comes from QO, never from the test)."""
    r = P.qo_pick(w, cid, ans, note)
    assert r.rc == 0, "PICK %s %s exited %d: %r" % (cid, ans, r.rc, r.out)


def st_rebuild(w, build_id, commit):
    """A second B1 on another build (a redeploy): BR names the new build, QC `--build` stores it in BJ."""
    w.write(w.BR, json.dumps({"status": "ran", "observed": {"build": build_id}}, separators=(",", ":")))
    r = w.qc(*P.fill(S + ["--build", "--commit", commit, "--adapters", ADP], w))
    assert r.rc == 0, "rebuild exited %d: %r" % (r.rc, r.out)
    assert json.loads(w.read(w.BJ).decode("utf-8")).get("build_id") == build_id, "rebuild: BJ holds another build"


XSTEPS["pick"] = st_pick
XSTEPS["rebuild"] = st_rebuild

FPU = "no_verdict false_positive_unaddressed "
FPU_02 = FPU + "QA-ACME-02"
FPU_01 = FPU + "QA-ACME-01"


def _c24():
    rows = []
    ok = {"rc": 0, "out": RING1_OK + "\n"}
    blocks = {"rc": 2, "out": FPU_02 + "\n"}

    # 24a: FP, the honest driver, then a plain rerun: exit 2 and the id of the one false positive; through GS one fail row
    base = [["fp"], ["drv", "all-ran"]]
    rows.append(P.R("24a", ["qcx"] + RING1, {"exit": 2, "first": FPU_02}, setup=base,
                    mut=[("mt-never-read", ok)]))
    rows.append(P.R("24a-gs", ["gs"], _gexp(1, "fail", 2, FPU_02), setup=base,
                    mut=[("mt-never-read", gate_ok_obs(RING1_OK))]))
    # 24b: the rule comes before any result read, so a missing or unreadable RJ changes nothing
    after = [("rule-after-results-read", {"rc": 2, "out": "no_verdict no_header\n"})]
    rows.append(P.R("24b-rjgone", ["qcx"] + RING1, {"exit": 2, "first": FPU_02},
                    setup=base + [["rm", RJ_REL]], mut=after))
    rows.append(P.R("24b-badjson", ["qcx"] + RING1, {"exit": 2, "first": FPU_02},
                    setup=base + [["rjtext", "not json"]], mut=after))
    # 24c: a reworded check file clears it (the FH in the pick line no longer matches)
    rows.append(P.RF("24c", ["qcx"] + RING1,
                     {"exit": 0, "first": RING1_REWORD_OK, "findings_none": True, "fields": {"counts_ok": True}},
                     setup=[["fp"], ["cf", REWORD], ["drv", "all-ran"]],
                     mut=[("rule-keyed-on-driver-only", blocks), ("rule-keyed-on-fh-only", blocks)]))
    # 24d: a changed driver clears it (one byte more in the adapter file, a new B1, a new run)
    rows.append(P.RF("24d", ["qcx"] + RING1,
                     {"exit": 0, "first": RING1_OK, "findings_none": True, "fields": {"counts_ok": True}},
                     setup=[["fp"], ["bang"], ["build", "ok"], ["drv", "all-ran"]],
                     mut=[("rule-keyed-on-fh-only", blocks)]))
    # 24e: a later pick line for the same id supersedes the false positive (G1's files stay)
    rows.append(P.RF("24e", ["qcx"] + RING1,
                     {"exit": 0, "first": RING1_OK, "findings_none": True, "fields": {"counts_ok": True}},
                     setup=[["fp"], ["prep"], ["pick", "QA-ACME-02", "pass"]],
                     mut=[("first-mt-line-per-id", blocks)]))
    # 24f: two unaddressed false positives: the check file's order names the id, never the order of the picks
    rows.append(P.R("24f", ["qcx"] + RING1, {"exit": 2, "first": FPU_01},
                    setup=[["g1"], ["prep"], ["pick", "QA-ACME-02", "fail", "wrong status"],
                           ["pick", "QA-ACME-01", "fail", "wrong total"]],
                    mut=[("id-in-mt-order", blocks)]))
    # 24g: a new build alone does not clear it
    rows.append(P.R("24g", ["qcx"] + RING1, {"exit": 2, "first": FPU_02},
                    setup=[["fp"], ["rebuild", "abcdef9999", "abcdef9"], ["drv", "all-ran"]],
                    mut=[("build-id-in-key", ok)]))
    return P.scen("C-STAGE-24", LANE,
                  ["mt-never-read", "rule-after-results-read", "rule-keyed-on-driver-only", "rule-keyed-on-fh-only",
                   "first-mt-line-per-id", "id-in-mt-order", "build-id-in-key"], rows)


SCEN["C-STAGE-24"] = _c24()


def test_c_stage_24_a_false_positive_blocks_a_plain_rerun_until_the_check_or_the_driver_changes(tmp_path):
    """@claim C-STAGE-24 after owner picks that record a false positive, ring 1 exits 2 with
    `no_verdict false_positive_unaddressed <id>` before any result read; a reworded check, a changed driver or a later
    pick clears it, a new build alone does not. The picks come from the real QO, so the test needs QC and QO."""
    _live_both("C-STAGE-24", tmp_path)


# ---------------------------------------------------------------------------------------------------------
# C-STAGE-25: each run adds a row and a manifest; ring 1 reads only listed files inside the repo
# ---------------------------------------------------------------------------------------------------------
EJ_IN = K.World.EJ
STRAY_PNG = RUN1 + "/QA-ACME-01-old.png"
STRAY_TXT = RUN1 + "/notes.txt"
OUTSIDE = "../outside.png"
ABS_PNG = "@REPO@/" + PNG01


def _row_input(row, path):
    """The sha256 a gate row stored for one input path (the row's `inputs` is a JSON string of path/sha256 pairs)."""
    ins = row.get("inputs")
    try:
        ins = json.loads(ins) if isinstance(ins, str) else ins
    except ValueError:
        return None
    for e in ins or []:
        if isinstance(e, dict) and e.get("path") == path:
            return e.get("sha256")
    return None


def st_mark(w):
    """Remember G1's ledger bytes and G1's stored EJ hash, before the second run."""
    rows = w.ledger_rows("staging")
    assert len(rows) == 1, "mark: %d staging rows after G1" % len(rows)
    lg = w.ledger_bytes()[".truth/ledger.jsonl"]
    ej = _row_input(rows[-1], EJ_IN)
    assert lg and ej, "mark: no ledger bytes or no stored EJ hash"
    w.mark = {"ledger": lg, "ej_in": ej}


def st_cp(w, src, dst):
    """Copy one repo file's bytes to another path (the path may leave the repo: the doc's `../outside.png`)."""
    w.write(dst, w.read(src))


def act_r1gs(w):
    """GS once more, then the three values 25a reads from disk (never from the code under test)."""
    r = w.GS()
    rows = w.ledger_rows("staging")
    new = rows[-1] if rows else {}
    after = w.ledger_bytes()[".truth/ledger.jsonl"] or b""
    got = _row_input(new, EJ_IN) if new else None
    r.obs_extra = {"fields": {
        "ledger_prefix": after.startswith(w.mark["ledger"]) and len(after) > len(w.mark["ledger"]),
        "ej_sha_new": got == K.sha(w.read(w.EJ)),
        "ej_sha_differs": got is not None and got != w.mark["ej_in"]}}
    return r


def act_r1stray(w):
    """QC ring 1 on G1's files, then again after two unlisted files appear next to the listed ones."""
    before = w.qc(*RING1)
    w.write(STRAY_PNG, b"\x89PNG stray old\n")
    w.write(STRAY_TXT, "scratch notes\n")
    r = w.qc(*RING1)
    r.obs_extra = {"same_runs": before.rc == r.rc and before.out_b == r.out_b, "fields": _qc_fields(r)}
    return r


XSTEPS["mark"] = st_mark
XSTEPS["cp"] = st_cp
XACTS["r1gs"] = act_r1gs
XACTS["r1stray"] = act_r1stray
P.STAGE_OF["r1gs"] = "staging"
P.GATE_KINDS.add("r1gs")


def _c25():
    rows = []
    sha = K.SHORT_FH
    ok = {"rc": 0, "out": RING1_OK + "\n"}
    fail01 = ring_line(1, 3, 2, 1, 0, sha)
    no_ev = "no_evidence QA-ACME-01"

    # 25a: a second run writes a new row; its EJ hash differs from G1's row and equals the file; the old lines stay
    exp = {"exit": 0, "gp": {"ok": True, "status": "pass", "exit": 0, "checker.exit": 0}, "delta": 1,
           "row": {"status": "pass"},
           "fields": {"ledger_prefix": True, "ej_sha_new": True, "ej_sha_differs": True}}
    rows.append(P.RF("25a", ["r1gs"], exp, setup=[["g1"], ["mark"], ["drv", "all-ran"]],
                     mut=[("ledger-rewritten-in-place",
                           {"fields": {"ledger_prefix": False, "ej_sha_new": True, "ej_sha_differs": True}}),
                          ("old-ej-hash-stored",
                           {"fields": {"ledger_prefix": True, "ej_sha_new": False, "ej_sha_differs": False}})]))
    # 25b: two unlisted files change nothing (the run reads the lines and EJ, never the folder)
    glob = {"rc": 1, "same_runs": False, "out": fail01 + "\nevidence_not_in_manifest QA-ACME-01\n"}
    rows.append(P.RF("25b", ["r1stray"],
                     {"exit": 0, "first": RING1_OK, "findings_none": True, "same_runs": True,
                      "fields": {"counts_ok": True}},
                     setup=ALL_RAN, mut=[("evidence-found-by-globbing", glob)]))
    # 25c: an absolute path, or a path that leaves the repo, counts as no file (every hash stays right)
    contain = [("join-without-containment", ok)]
    exp_c = {"exit": 1, "first": fail01, "findings_contains": [no_ev], "all_name": "QA-ACME-01",
             "fields": {"counts_ok": True}}
    rows.append(P.RF("25c-abs", ["qcx"] + RING1, exp_c,
                     setup=ALL_RAN + [["lnx", "set", "QA-ACME-01", "screenshot", "path", ABS_PNG],
                                      ["ejx", "set", PNG01, "path", ABS_PNG]], mut=contain))
    rows.append(P.RF("25c-outside", ["qcx"] + RING1, exp_c,
                     setup=ALL_RAN + [["cp", PNG01, OUTSIDE],
                                      ["lnx", "set", "QA-ACME-01", "screenshot", "path", OUTSIDE],
                                      ["ejx", "set", PNG01, "path", OUTSIDE]], mut=contain))
    # 25d: a kind other than screenshot or readback counts as not listed (the doc sets it in the line and in EJ;
    # 25d-line sets it in the line only, since an EJ entry carries no kind key in R-STAGE-16)
    kind = [("any-kind-accepted", ok)]
    rows.append(P.RF("25d", ["qcx"] + RING1, exp_c,
                     setup=ALL_RAN + [["lnx", "set", "QA-ACME-01", "screenshot", "kind", "photo"],
                                      ["ejx", "set", PNG01, "kind", "photo"]], mut=kind))
    rows.append(P.RF("25d-line", ["qcx"] + RING1, exp_c,
                     setup=ALL_RAN + [["lnx", "set", "QA-ACME-01", "screenshot", "kind", "photo"]], mut=kind))
    return P.scen("C-STAGE-25", LANE,
                  ["evidence-found-by-globbing", "join-without-containment", "any-kind-accepted",
                   "ledger-rewritten-in-place", "old-ej-hash-stored"], rows)


SCEN["C-STAGE-25"] = _c25()


def test_c_stage_25_a_rerun_adds_a_row_and_ring1_reads_only_listed_files_inside_the_repo(tmp_path):
    """@claim C-STAGE-25 a second staging run adds one row whose stored EJ hash equals the new manifest and leaves
    the old ledger bytes as a prefix; ring 1 ignores unlisted files, refuses an absolute or escaping path and any
    kind other than screenshot or readback."""
    _live("C-STAGE-25", tmp_path)


# ---------------------------------------------------------------------------------------------------------
# C-STAGE-26: --verify-evidence re-hashes the manifest's files and writes nothing
# ---------------------------------------------------------------------------------------------------------
VERIFY = S + ["--verify-evidence"]
PNG02 = RUN1 + "/QA-ACME-02.png"
EMPTY_EJ = '{"files":[],"schema":"truth-qa-evidence/1","slug":"acme"}\n'


def _state_diff(a, b):
    """Paths whose bytes or modification time changed, appeared or vanished, and folders that appeared or vanished."""
    out = []
    for k in sorted(set(a["files"]) | set(b["files"])):
        if a["files"].get(k) != b["files"].get(k):
            out.append(["file", k])
    for k in sorted(set(a["dirs"]) ^ set(b["dirs"])):
        out.append(["dir", k])
    return out


def act_qcv(w, *args):
    """One QC run between two snapshots of the whole REPO (bytes and modification times of every file, the folders)."""
    before = _tree_state(w.repo)
    r = w.qc(*args)
    r.obs_extra = {"changed": _state_diff(before, _tree_state(w.repo))}
    return r


XACTS["qcv"] = act_qcv


def _c26():
    rows = []
    act = ["qcv"] + VERIFY
    miss02 = "no_evidence QA-ACME-02"
    hash03 = "evidence_hash QA-ACME-03"
    ok6 = {"rc": 0, "out": "evidence ok files=6\n"}
    no_ok = {"exit": 2, "no_text": "evidence ok", "unchanged": True}

    # 26a: nothing changed: six files (two per check), one line, nothing written (26e on every row)
    rows.append(P.R("26a", act, {"exit": 0, "stdout": "evidence ok files=6\n", "unchanged": True}, setup=ALL_RAN,
                    mut=[("cache-written-under-d", {"changed": [["file", ".truth/qa/acme/verify-cache.json"]]})]))
    # 26b: one screenshot gone
    rows.append(P.R("26b", act, {"exit": 1, "stdout": miss02 + "\n", "unchanged": True},
                    setup=ALL_RAN + [["rm", PNG02]]))
    # 26c: a read-back rewritten with the same length: only a hash sees it
    rows.append(P.R("26c", act, {"exit": 1, "stdout": hash03 + "\n", "unchanged": True},
                    setup=ALL_RAN + [["wr", TXT03, "Item count: 4\n"]],
                    mut=[("size-test-in-place-of-a-hash", ok6)]))
    # 26b and 26c together: one line per fault, in either order, nothing else (the two lines are 48 bytes)
    per_file = "".join(x + "\n" for x in (miss02, hash03, "evidence_ok QA-ACME-01", "evidence_ok QA-ACME-03",
                                          "evidence_ok QA-ACME-02", "evidence_ok QA-ACME-01"))
    rows.append(P.R("26bc", act,
                    {"exit": 1, "contains": [miss02, hash03], "stdout_bytes": len((miss02 + hash03).encode()) + 2,
                     "unchanged": True},
                    setup=ALL_RAN + [["rm", PNG02], ["wr", TXT03, "Item count: 4\n"]],
                    mut=[("one-line-per-file-not-per-fault", {"rc": 1, "out": per_file})]))
    # 26d: no manifest, an unparseable one, or one that lists no file: exit 2, never `evidence ok`
    rows.append(P.R("26d-gone", act, no_ok, setup=ALL_RAN + [["rm", EJ_REL]]))
    rows.append(P.R("26d-badjson", act, no_ok, setup=ALL_RAN + [["wr", EJ_REL, "not json"]]))
    rows.append(P.R("26d-empty", act, no_ok, setup=ALL_RAN + [["wr", EJ_REL, EMPTY_EJ]],
                    mut=[("empty-list-reads-ok", {"rc": 0, "out": "evidence ok files=0\n"})]))
    # 26e: the whole-repo snapshot (bytes, modification times, names) stays when the run finds both faults at once and
    # a file no manifest lists (a verifier that tidies up strays would change it)
    stray = RUN1 + "/stray.png"
    rows.append(P.R("26e", act,
                    {"exit": 1, "contains": [miss02, hash03], "stdout_bytes": len((miss02 + hash03).encode()) + 2,
                     "unchanged": True},
                    setup=ALL_RAN + [["rm", PNG02], ["wr", TXT03, "Item count: 4\n"], ["png", stray]],
                    mut=[("cache-written-under-d", {"changed": [["file", ".truth/qa/acme/verify-cache.json"]]}),
                         ("unlisted-file-removed", {"changed": [["file", stray]]})]))
    return P.scen("C-STAGE-26", LANE,
                  ["size-test-in-place-of-a-hash", "empty-list-reads-ok", "cache-written-under-d",
                   "one-line-per-file-not-per-fault", "unlisted-file-removed"], rows)


SCEN["C-STAGE-26"] = _c26()


def test_c_stage_26_verify_evidence_rehashes_the_manifest_files_and_writes_nothing(tmp_path):
    """@claim C-STAGE-26 `--verify-evidence` prints `evidence ok files=<n>` (exit 0), one line per fault (exit 1), or
    exits 2 for a missing, unparseable or empty manifest; the whole repo (bytes, mtimes, names) stays as it was."""
    _live("C-STAGE-26", tmp_path)


# ---------------------------------------------------------------------------------------------------------
# C-STAGE-27: --prune keeps the newest run per build and every folder the manifest points into
# ---------------------------------------------------------------------------------------------------------
PRUNE = S + ["--prune"]
NOTES_REL = ".truth/qa/acme/notes/x.txt"
NOTES_DIR = ".truth/qa/acme/notes"
BUILD_B = "1234567"
OUT_PRUNE_1_2 = "prune removed=1 kept=2\n"


def _run_names(state):
    """The run folders (`run-<n>`) a tree state holds, as sorted names."""
    names = set()
    for d in state["dirs"]:
        m = re.fullmatch(re.escape(STAGING_DIR) + r"/(run-[0-9]+)", d)
        if m:
            names.add(m.group(1))
    return sorted(names)


def st_runs(w, *specs):
    """Run folders the test writes by hand. A spec is `<n>:<build>` (run.json with that build id), `<n>:<build>:png`
    (plus one png) or `<n>::png` (a png and no run.json). run.json = {"build_id": ...} plus LF, as the driver writes it."""
    for s in specs:
        n, build, *rest = s.split(":")
        base = "%s/run-%s" % (STAGING_DIR, n)
        if build:
            w.write(base + "/run.json", K.canon({"build_id": build}) + b"\n")
        if rest == ["png"]:
            w.write(base + "/QA-ACME-01.png", b"\x89PNG fake QA-ACME-01\n")


def st_ejinto(w, run_dir):
    """The manifest lists the one png of a hand-written run folder and nothing else."""
    rel = "%s/QA-ACME-01.png" % run_dir
    d = {"schema": "truth-qa-evidence/1", "slug": "acme",
         "files": [{"id": "QA-ACME-01", "path": rel, "sha256": _sha_file(w.p(rel))}]}
    w.write(w.EJ, K.canon(d) + b"\n")


def st_ejmove(w, old, new):
    """Copy every file the manifest lists under `old` to the same name under `new`, then point the manifest at the
    copies. The bytes stay, so every stored hash stays right."""
    d = _load_ej(w)
    moved = 0
    for e in d["files"]:
        if e["path"].startswith(old + "/"):
            dst = new + e["path"][len(old):]
            w.write(dst, w.read(e["path"]))
            e["path"] = dst
            moved += 1
    assert moved, "ejmove: the manifest lists nothing under %s" % old
    _save_ej(w, d)


def st_prune(w):
    """One `--prune` call as a setup step (27b makes its second call the act)."""
    r = w.qc(*PRUNE)
    assert r.rc == 0, "first prune exited %d: %r" % (r.rc, r.out)


def act_qcprune(w, *args):
    """QC `--prune` between two snapshots of the whole REPO (bytes, mtimes, names). The fields a row pins come from
    those snapshots and the ledger bytes, never from QC's own stdout: which run folders went, which stay, every
    change outside the removed folders, whether the ledger kept its bytes, and how many gate rows it holds."""
    before = _tree_state(w.repo)
    lg0 = w.ledger_bytes()
    r = w.qc(*args)
    after = _tree_state(w.repo)
    gone = [n for n in _run_names(before) if n not in _run_names(after)]
    gone_dirs = {"%s/%s" % (STAGING_DIR, n) for n in gone}
    gone_pre = tuple(d + "/" for d in gone_dirs)
    outside = [x for x in _state_diff(before, after) if x[1] not in gone_dirs and not x[1].startswith(gone_pre)]
    r.obs_extra = {"fields": {"removed": gone, "kept": _run_names(after), "outside_changed": outside,
                              "ledger_same": w.ledger_bytes() == lg0, "gate_rows": len(w.ledger_rows()),
                              "no_traceback": "Traceback" not in r.err}}
    return r


XSTEPS["runs"] = st_runs
XSTEPS["ejinto"] = st_ejinto
XSTEPS["ejmove"] = st_ejmove
XSTEPS["prune"] = st_prune
XACTS["qcprune"] = act_qcprune


def _c27():
    rows = []
    act = ["qcprune"] + PRUNE
    strays = [["wr", NOTES_REL, "keep me\n"], ["wr", MT_REL, "{}\n"]]
    # PR3 of the doc: B1, the fake driver twice (RUN(1), RUN(2); EJ points into RUN(2)), then RUN(3) of another build
    pr3 = [["build", "ok"], ["drv", "all-ran"], ["drv", "all-ran"], ["runs", "3:" + BUILD_B + ":png"]] + strays

    def exp(out, removed, kept, **more):
        f = {"removed": removed, "kept": kept, "outside_changed": [], "ledger_same": True}
        f.update(more)
        return {"exit": 0, "stdout": out, "fields": f}

    def mobs(out, removed, kept, **more):
        """A mutant's observation: what a wrong prune would print and leave."""
        f = {"removed": removed, "kept": kept, "outside_changed": [], "ledger_same": True}
        f.update(more)
        return {"rc": 0, "out": out, "fields": f}

    notes_gone = [["file", NOTES_REL], ["dir", NOTES_DIR]]

    def crash(kept, **more):
        """A prune that raises on the folder it cannot read: a traceback, exit 1, no line, every folder still there."""
        f = {"removed": [], "kept": kept, "outside_changed": [], "ledger_same": True}
        f.update(more)
        return {"rc": 1, "out": "", "fields": f}

    all4 = ["run-1", "run-2", "run-3", "run-4"]
    # 27a: RUN(1) goes (RUN(2) is the newest of its build); RUN(2) and RUN(3) keep every byte and time
    rows.append(P.RF("27a", act, exp(OUT_PRUNE_1_2, ["run-1"], ["run-2", "run-3"]), setup=pr3,
                     mut=[("deletes-d-notes", mobs(OUT_PRUNE_1_2, ["run-1"], ["run-2", "run-3"],
                                                    outside_changed=notes_gone))]))
    # 27b: a second call has nothing left to remove
    rows.append(P.RF("27b", act, exp("prune removed=0 kept=2\n", [], ["run-2", "run-3"]), setup=pr3 + [["prune"]]))
    # 27c: the manifest points into RUN(1), so RUN(1) stays although RUN(2) holds the newer run of its build
    rows.append(P.RF("27c", act, exp("prune removed=0 kept=3\n", [], ["run-1", "run-2", "run-3"]),
                     setup=pr3 + [["ejmove", RUN2, RUN1]],
                     mut=[("manifest-folders-not-protected", mobs(OUT_PRUNE_1_2, ["run-1"], ["run-2", "run-3"]))]))
    # 27d: run-10 beats run-9 as a number (the text order says the opposite); run-3 stays through the manifest
    rows.append(P.RF("27d", act, exp(OUT_PRUNE_1_2, ["run-9"], ["run-10", "run-3"]),
                     setup=[["build", "ok"], ["runs", "3:" + BUILD_B + ":png", "9:" + K.BUILD_ID, "10:" + K.BUILD_ID],
                            ["ejinto", STAGING_DIR + "/run-3"]] + strays,
                     mut=[("folders-sorted-as-text", mobs(OUT_PRUNE_1_2, ["run-10"], ["run-3", "run-9"]))]))
    # 27e: a folder with no run.json (or one that does not parse) stays
    rows.append(P.RF("27e", act, exp("prune removed=1 kept=3\n", ["run-1"], ["run-2", "run-3", "run-4"]),
                     setup=pr3 + [["png", RUN4 + "/QA-ACME-01.png"]],
                     mut=[("no-run-json-folder-removed",
                           mobs("prune removed=2 kept=2\n", ["run-1", "run-4"], ["run-2", "run-3"])),
                          ("missing-run-json-crashes", crash(all4))]))
    # 27e-list, 27e-empty, 27e-nokey (judge round 1, survivor 4; open question 8): a run.json that parses to a list, a
    # file of no bytes, and valid objects with no build_id all give no readable build id, so the folder stays. `{}` in
    # two folders must not read as one build (the older of the two would go).
    all5 = all4 + ["run-5"]
    kept4 = ["run-2", "run-3", "run-4"]
    rows.append(P.RF("27e-list", act, exp("prune removed=1 kept=3\n", ["run-1"], kept4),
                     setup=pr3 + [["png", RUN4 + "/QA-ACME-01.png"], ["wr", RUN4 + "/run.json", "[]\n"]],
                     mut=[("non-object-run-json-folder-removed",
                           mobs("prune removed=2 kept=2\n", ["run-1", "run-4"], ["run-2", "run-3"])),
                          ("non-object-run-json-crashes", crash(all4))]))
    rows.append(P.RF("27e-empty", act, exp("prune removed=1 kept=3\n", ["run-1"], kept4),
                     setup=pr3 + [["png", RUN4 + "/QA-ACME-01.png"], ["wr", RUN4 + "/run.json", ""]],
                     mut=[("empty-run-json-folder-removed",
                           mobs("prune removed=2 kept=2\n", ["run-1", "run-4"], ["run-2", "run-3"]))]))
    rows.append(P.RF("27e-nokey", act, exp("prune removed=1 kept=4\n", ["run-1"], kept4 + ["run-5"]),
                     setup=pr3 + [["png", RUN4 + "/QA-ACME-01.png"], ["wr", RUN4 + "/run.json", "{}\n"],
                                  ["png", RUN5 + "/QA-ACME-01.png"], ["wr", RUN5 + "/run.json", "{}\n"]],
                     mut=[("no-build-id-grouped-as-one-build",
                           mobs("prune removed=2 kept=3\n", ["run-1", "run-4"], ["run-2", "run-3", "run-5"])),
                          ("no-build-id-key-error-crashes", crash(all5))]))
    # 27e-num, 27e-bool, 27e-blank (i, ii): a build_id that is no non-blank string gives no build id, so two such folders
    # make no one build and both stay (claims doc, open question 8). A map keyed on the raw value groups 7 with 7, true
    # with 1 and "" with "" (and "  " with "  "), so the older of the two goes: `removed=2 kept=3`.
    grouped = mobs("prune removed=2 kept=3\n", ["run-1", "run-4"], ["run-2", "run-3", "run-5"])
    both5 = exp("prune removed=1 kept=4\n", ["run-1"], kept4 + ["run-5"])

    def two(j4, j5):
        return pr3 + [["png", RUN4 + "/QA-ACME-01.png"], ["wr", RUN4 + "/run.json", j4],
                      ["png", RUN5 + "/QA-ACME-01.png"], ["wr", RUN5 + "/run.json", j5]]

    rows.append(P.RF("27e-num", act, both5, setup=two('{"build_id":7}\n', '{"build_id":7}\n'),
                     mut=[("nonstr-build-id-grouped", grouped)]))
    rows.append(P.RF("27e-bool", act, both5, setup=two('{"build_id":true}\n', '{"build_id":1}\n'),
                     mut=[("nonstr-build-id-grouped", grouped)]))
    rows.append(P.RF("27e-blank-i", act, both5, setup=two('{"build_id":""}\n', '{"build_id":""}\n'),
                     mut=[("blank-build-id-grouped", grouped)]))
    rows.append(P.RF("27e-blank-ii", act, both5, setup=two('{"build_id":"  "}\n', '{"build_id":"  "}\n'),
                     mut=[("blank-build-id-grouped", grouped)]))
    # 27e-arr, 27e-obj: an array or an object as the build id (unhashable) must not raise: no traceback, the folder stays
    for nm, js in (("27e-arr", '{"build_id":["abcdef1234567890"]}\n'), ("27e-obj", '{"build_id":{}}\n')):
        rows.append(P.RF(nm, act, exp("prune removed=1 kept=3\n", ["run-1"], kept4, no_traceback=True),
                         setup=pr3 + [["png", RUN4 + "/QA-ACME-01.png"], ["wr", RUN4 + "/run.json", js]],
                         mut=[("nonstr-build-id-raises", crash(all4, no_traceback=False))]))
    # 27e-null (a control, green today): None already protects the folder
    rows.append(P.RF("27e-null", act, exp("prune removed=1 kept=3\n", ["run-1"], kept4),
                     setup=pr3 + [["png", RUN4 + "/QA-ACME-01.png"], ["wr", RUN4 + "/run.json", '{"build_id":null}\n']]))
    rows.append(P.RF("27e-bad", act, exp("prune removed=1 kept=3\n", ["run-1"], ["run-2", "run-3", "run-4"]),
                     setup=pr3 + [["png", RUN4 + "/QA-ACME-01.png"], ["wr", RUN4 + "/run.json", "not json\n"]],
                     mut=[("unreadable-run-json-folder-removed",
                           mobs("prune removed=2 kept=2\n", ["run-1", "run-4"], ["run-2", "run-3"])),
                          ("unreadable-run-json-crashes", crash(all4))]))
    # 27f: with gate rows in the ledger (the world's codebase seed row plus G1's staging row), the hashes of RJ, EJ, BJ,
    # CF and MT and a stray file under D stay as they were
    rows.append(P.RF("27f", act, exp(OUT_PRUNE_1_2, ["run-1"], ["run-2", "run-3"], gate_rows=2),
                     setup=[["g1"], ["drv", "all-ran"], ["runs", "3:" + BUILD_B + ":png"]] + strays,
                     mut=[("row-written", mobs(OUT_PRUNE_1_2, ["run-1"], ["run-2", "run-3"], ledger_same=False,
                                               gate_rows=3))]))
    return P.scen("C-STAGE-27", LANE,
                  ["folders-sorted-as-text", "manifest-folders-not-protected", "no-run-json-folder-removed",
                   "deletes-d-notes", "unreadable-run-json-folder-removed", "missing-run-json-crashes",
                   "unreadable-run-json-crashes", "non-object-run-json-folder-removed", "non-object-run-json-crashes",
                   "empty-run-json-folder-removed", "no-build-id-grouped-as-one-build",
                   "no-build-id-key-error-crashes", "nonstr-build-id-grouped", "nonstr-build-id-raises",
                   "blank-build-id-grouped", "row-written"], rows)


SCEN["C-STAGE-27"] = _c27()


def test_c_stage_27_prune_keeps_the_newest_run_per_build_and_every_folder_the_manifest_points_into(tmp_path):
    """@claim C-STAGE-27 `--prune` prints `prune removed=<k> kept=<m>`, removes every run folder except the highest n
    (as a number) per build and each folder the manifest points into, keeps a folder with no readable run.json, and
    touches nothing else: no other file, no row, no hash of RJ, EJ, BJ, CF, MT or the stray file under D."""
    _live("C-STAGE-27", tmp_path)


# ---------------------------------------------------------------------------------------------------------
# C-STAGE-36: zero checks never pass either ring
# ---------------------------------------------------------------------------------------------------------
NO_CHECKS = "no_verdict zero_checks"
SHA0 = K.short(K.fh(cf_variant_text("cf0")))
SHA0X = K.short(K.fh(cf_variant_text("cf0x")))


def _gate_report_act(method, stage):
    """One gate run (GS or GM) plus the field the claim's 36d pins for a gate row: no line of the report the gate
    stored (the checker's stdout) starts `qa: ring=`. The field reads None when the run added no row at all."""
    def act(w):
        n0 = len(w.ledger_rows(stage))
        r = getattr(w, method)()
        rows = w.ledger_rows(stage)
        rep = rows[-1].get("report") if len(rows) > n0 else None
        ok = None if rep is None else not any(x.startswith("qa: ring=") for x in str(rep).split("\n"))
        r.obs_extra = {"fields": {"report_no_ring_line": ok}}
        return r
    return act


XACTS["gsr"] = _gate_report_act("GS", "staging")
XACTS["gmr"] = _gate_report_act("GM", "mike-test")
P.STAGE_OF["gsr"] = "staging"
P.STAGE_OF["gmr"] = "mike-test"
P.GATE_KINDS.update({"gsr", "gmr"})


def _c36():
    rows = []
    z = {"fields": {"no_ring_line": True}}
    gz = {"fields": {"report_no_ring_line": True}}
    # what a mutant prints and leaves: a ring line on stdout (or in the stored report)
    ring_seen = {"no_ring_line": False, "counts_ok": True}
    rep_seen = {"report_no_ring_line": False}

    def ring_obs(rc, line):
        return {"rc": rc, "out": line + "\n", "fields": ring_seen}

    def gate_obs(line):
        return dict(gate_ok_obs(line), fields=rep_seen)

    for tag, cf, sha in (("", "cf0", SHA0), ("-x", "cf0x", SHA0X)):
        # 36a: CF holds no check; B1; the honest driver (RJ with no results line, EJ with no file)
        z0 = [["cftext", cf], ["build", "ok"], ["drv", "all-ran"]]
        m1 = ([("ring1-zero-results-read-as-clean", ring_obs(0, ring_line(1, 0, 0, 0, 0, sha)))] if not tag else
              [("exempts-counted-as-checks", ring_obs(0, ring_line(1, 3, 3, 0, 0, sha)))])
        g1 = ([("ring1-zero-results-read-as-clean", gate_obs(ring_line(1, 0, 0, 0, 0, sha)))] if not tag else
              [("exempts-counted-as-checks", gate_obs(ring_line(1, 3, 3, 0, 0, sha)))])
        rows.append(P.RF("36a" + tag, ["qcx"] + RING1, dict({"exit": 2, "first": NO_CHECKS}, **z), setup=z0, mut=m1))
        rows.append(P.RF("36a%s-gs" % tag, ["gsr"], _gexp(1, "fail", 2, NO_CHECKS, **gz), setup=z0, mut=g1))
        # 36b: a pass row for staging that ring 1 could never give (HPR), an empty owner file; ring 2 refuses on its own
        z1 = z0 + [["hpr"], ["mtempty"]]
        m2 = [("all-of-empty-list-passes-ring2", ring_obs(0, ring_line(2, 0, 0, 0, 0, sha, 0)))]
        g2 = [("all-of-empty-list-passes-ring2", gate_obs(ring_line(2, 0, 0, 0, 0, sha, 0)))]
        rows.append(P.RF("36b" + tag, ["qcx"] + RING2, dict({"exit": 2, "first": NO_CHECKS}, **z), setup=z1, mut=m2))
        rows.append(P.RF("36b%s-gm" % tag, ["gmr"], _gexp(1, "fail", 2, NO_CHECKS, **gz), setup=z1, mut=g2))
        # 36c: G1, PREP and three pass picks on the three checks; then CF holds no check: zero_checks comes before
        # the file hash, the id set, the staging test and the picks test
        z2 = [["g1"], ["p3"], ["cftext", cf]]
        rows.append(P.RF("36c%s-1" % tag, ["qcx"] + RING1, dict({"exit": 2, "first": NO_CHECKS}, **z), setup=z2,
                         mut=[("zero-checks-after-r08-tests", {"rc": 2, "out": "no_verdict file_hash\n"}),
                              ("zero-checks-after-r08-tests-id-set", {"rc": 2, "out": "no_verdict id_set\n"})]))
        rows.append(P.RF("36c%s-2" % tag, ["qcx"] + RING2, dict({"exit": 2, "first": NO_CHECKS}, **z), setup=z2,
                         mut=[("zero-checks-after-staging-test", {"rc": 2, "out": "no_verdict staging_not_green\n"}),
                              ("zero-checks-after-picks-test", {"rc": 2, "out": "no_verdict stale_picks QA-ACME-01\n"})]))
        # 36d: no stdout line starts `qa: ring=`, whatever else the run prints. The mutant keeps the right first line
        # and adds a ring line below it, so only this pin sees it (every row above carries the same field)
        for ring, args, setup, fp in ((1, RING1, z0, None), (2, RING2, z1, 0)):
            later = NO_CHECKS + "\n" + ring_line(ring, 0, 0, 0, 0, sha, fp) + "\n"
            rows.append(P.RF("36d-%d%s" % (ring, tag), ["qcx"] + args, dict({"exit": 2, "first": NO_CHECKS}, **z),
                             setup=setup, mut=[("ring-line-after-the-refusal",
                                                {"rc": 2, "out": later, "fields": {"no_ring_line": False}})]))
    return P.scen("C-STAGE-36", LANE,
                  ["all-of-empty-list-passes-ring2", "ring1-zero-results-read-as-clean", "zero-checks-after-r08-tests",
                   "exempts-counted-as-checks", "zero-checks-after-staging-test", "ring-line-after-the-refusal"], rows)


SCEN["C-STAGE-36"] = _c36()


def test_c_stage_36_zero_checks_never_pass_either_ring(tmp_path):
    """@claim C-STAGE-36 a check file with no `[[check]]` table (CF0, or CF0X with three exempts) gives `--ring 1`
    and `--ring 2` exit 2 with first line exactly `no_verdict zero_checks`, before any other test; through GS or GM
    one fail row opens with that line; no stdout line (and no line of the stored report) starts `qa: ring=`. Row 36c
    records real owner picks, so the test needs QC and QO."""
    _live_both("C-STAGE-36", tmp_path)


# ---------------------------------------------------------------------------------------------------------
# Lane guards. They need no qa_check.py and read GREEN today, each for a reason it names: the stored rows call real
# steps and acts with the right argument counts, every placeholder fills, every row letter of the claims doc has a
# stored row, the argv and the oracle literals equal the doc, and the lane's own steps edit what they say they edit
# (a step that did nothing would leave its row testing nothing).
# ---------------------------------------------------------------------------------------------------------
ENGINE_ARITY = {"cf": (1, 1), "sp": (1, 1), "write": (2, 2), "outwrite": (2, 2), "move": (2, 2), "linkout": (2, 2),
                "build": (0, 1), "br": (1, 1), "driver": (1, 2), "rj": (3, 3), "rjh": (2, 2), "qcrun": (0, None),
                "gs": (0, 0), "gm": (0, 0), "gl": (0, 0), "prep": (0, 0), "p3": (0, 0)}
ENGINE_ACTS = ("qc", "qcr", "qo", "qor", "gl", "gs", "gm", "gp")
DOC_ROWS = {"C-STAGE-12": "abcdefgz", "C-STAGE-21": "abcdefgz", "C-STAGE-22": "abcde", "C-STAGE-23": "abcdefgh",
            "C-STAGE-24": "abcdefg", "C-STAGE-25": "abcd", "C-STAGE-26": "abcde", "C-STAGE-27": "abcdef",
            "C-STAGE-36": "abcd"}
LIVE_CLAIMS = sorted(DOC_ROWS)


def _wiring_errors(scenarios, steps=None, acts=None):
    """Every setup step and act of every stored row names a real step or act and gives it the arguments it takes."""
    steps = XSTEPS if steps is None else steps
    acts = XACTS if acts is None else acts
    bad = []
    for claim, sc in sorted(scenarios.items()):
        for row in sc["rows"]:
            where = "%s row %s" % (claim, row["name"])
            for st in row["setup"]:
                kind, args = st[0], st[1:]
                if kind in steps:
                    try:
                        inspect.signature(steps[kind]).bind(None, *args)
                    except TypeError as e:
                        bad.append("%s: step %s: %s" % (where, kind, e))
                elif kind in ENGINE_ARITY:
                    lo, hi = ENGINE_ARITY[kind]
                    if len(args) < lo or (hi is not None and len(args) > hi):
                        bad.append("%s: step %s takes %s to %s arguments, got %d" % (where, kind, lo, hi, len(args)))
                else:
                    bad.append("%s: unknown setup step %r" % (where, kind))
            kind, args = row["act"][0], row["act"][1:]
            if kind in acts:
                try:
                    inspect.signature(acts[kind]).bind(None, *args)
                except TypeError as e:
                    bad.append("%s: act %s: %s" % (where, kind, e))
            elif kind not in ENGINE_ACTS:
                bad.append("%s: unknown act %r" % (where, kind))
    return bad


def test_every_step_and_act_of_every_stored_row_exists_and_takes_its_arguments():
    """@claim C-STAGE-12 the rows of C-STAGE-12, 21-27 and 36 call only steps and acts the engine or this lane
    defines, with argument counts they take (a typo would turn a live row into an error, not a verdict)."""
    assert sorted(SCEN) == LIVE_CLAIMS
    assert sum(len(sc["rows"]) for sc in SCEN.values()) >= 60
    assert _wiring_errors(SCEN) == []


def test_the_wiring_guard_says_no_to_an_unknown_step_a_wrong_argument_count_and_an_unknown_act():
    """The wiring guard has teeth: a row with an unknown step, a step with too few or too many arguments, a lane step
    with the wrong count and an unknown act each read as one error."""
    rows = [{"name": "99a", "setup": [["nonesuch"], ["write", "only-one"], ["wr", "x"], ["gs", "extra"]],
             "act": ["qcx"]},
            {"name": "99b", "setup": [], "act": ["nonesuch"]},
            {"name": "99c", "setup": [["drv"], ["g1"], ["build"], ["driver", "all-ran"]], "act": ["qc", "--ring", "1"]}]
    errs = _wiring_errors({"C-STAGE-" + "99": {"rows": rows}})
    assert len(errs) == 5, errs
    for need in ("unknown setup step 'nonesuch'", "step write takes 2 to 2 arguments, got 1", "step wr:",
                 "step gs takes 0 to 0 arguments, got 1", "unknown act 'nonesuch'"):
        assert any(need in e for e in errs), (need, errs)


def test_every_placeholder_of_every_stored_row_fills_in_a_scratch_repo(tmp_path):
    """@claim C-STAGE-12 every `@REPO@`, `@OUT@` and `@PIN:KEY@` of a stored row (setup, act and expectation) fills
    in a real scratch repo; an unknown pin key raises, so a row cannot carry one silently."""
    w = K.make_world(os.path.join(str(tmp_path), "fill"))
    n = 0
    for claim, sc in sorted(SCEN.items()):
        for row in sc["rows"]:
            P.fill_exp(row["exp"], w)
            P.fill(row["act"], w)
            for st in row["setup"]:
                P.fill(st, w)
            n += 1
    assert n >= 60
    with pytest.raises(KeyError):
        P.fill("@PIN:NOT_A_KEY@", w)
    assert P.fill("@PIN:FH@", w) == K.PIN["FH"] and P.fill(["@OUT@/a"], w) == [w.out + "/a"]


def test_every_row_the_claims_doc_names_has_a_stored_row():
    """@claim C-STAGE-12 the stored rows cover every row letter the doc names for C-STAGE-12, 21-27 and 36 (a letter
    with no stored row would leave that part of the claim unchecked)."""
    missing = []
    for claim, letters in sorted(DOC_ROWS.items()):
        have = {r["name"][:3] for r in SCEN[claim]["rows"]}
        missing += ["%s%s" % (claim[-2:], ch) for ch in letters if claim[-2:] + ch not in have]
    assert missing == [], "the doc names rows with no stored row: %s" % missing


def test_a_row_letter_the_doc_names_but_no_row_carries_is_found_missing():
    """The row-letter guard has teeth: a scenario that lacks one letter reads as missing it."""
    rows = [{"name": "12a"}, {"name": "12b-x"}]
    have = {r["name"][:3] for r in rows}
    assert [ch for ch in "abc" if "12" + ch not in have] == ["c"]


def test_every_claim_of_the_lane_has_a_live_test_that_runs_the_script():
    """@claim C-STAGE-12 each of the nine claims keeps its live test (the one that runs qa_check.py); the stored rows
    alone never stand in for it."""
    names = [n for n in globals() if n.startswith("test_c_stage_")]
    for claim in LIVE_CLAIMS:
        assert any(n.startswith("test_c_stage_%s_" % claim[-2:]) for n in names), "%s has no live test" % claim
    assert not [n for n in names if not any(n.startswith("test_c_stage_%s_" % c[-2:]) for c in LIVE_CLAIMS)]


def _doc_text():
    with open(K.CLAIMS_DOC, encoding="utf-8") as fp:
        return fp.read()


def test_the_lane_argv_equal_the_claims_doc():
    """@claim C-STAGE-12 the ring 1, ring 2, verify-evidence and prune argv the rows run equal the doc's own
    command lines (C-STAGE-12, 24, 26, 27 and 36)."""
    doc = _doc_text()
    for args in (RING1, RING2, VERIFY, PRUNE):
        assert "`QC --repo REPO %s`" % " ".join(args) in doc, "the doc names no command %r" % (args,)
    assert RING1 == ["--slug", "acme", "--ring", "1"] and RING2 == ["--slug", "acme", "--ring", "2"]
    assert VERIFY == ["--slug", "acme", "--verify-evidence"] and PRUNE == ["--slug", "acme", "--prune"]


def test_the_oracle_literals_of_the_lane_equal_the_claims_doc():
    """@claim C-STAGE-12 the lane's expected first lines equal the doc's literals, and the short hash recomputes from
    the check file's bytes (not from anything the code under test prints)."""
    doc = _doc_text()
    assert RING1_OK == "qa: ring=1 checks=3 pass=3 fail=0 blocked=0 sha=dc5381ca0a05" and RING1_OK in doc
    assert K.SHORT_FH == "dc5381ca0a05" == K.fh(K.checks_text())[:12] == K.PIN["FH"][:12]
    for lit in ("evidence ok files=6", "prune removed=1 kept=2", NO_CHECKS, "no_verdict false_positive_unaddressed",
                "no_verdict stale_picks", "no_verdict staging_not_green"):
        assert lit in doc, "the doc does not print %r" % lit
    assert OUT_PRUNE_1_2 == "prune removed=1 kept=2\n" and EMPTY_EJ.count("\n") == 1
    assert SHA0 == K.fh(K.CHECKS_HEAD)[:12] != SHA0X == K.fh(cf_variant_text("cf0x"))[:12] != K.SHORT_FH
    assert ring_line(1, 3, 3, 0, 0, K.SHORT_FH) == RING1_OK
    assert ring_line(2, 3, 2, 1, 0, "abc", 1) == "qa: ring=2 checks=3 pass=2 fail=1 blocked=0 sha=abc false_positive=1"


def _rows_without_the_counting_rule(scenarios):
    """Rows of C-STAGE-22 and C-STAGE-23 that print a ring line (exit 0 or 1) and do not pin `counts_ok` true."""
    return [(c, r["name"]) for c in ("C-STAGE-22", "C-STAGE-23") for r in scenarios[c]["rows"]
            if r["exp"].get("exit") in (0, 1) and (r["exp"].get("fields") or {}).get("counts_ok") is not True]


def test_every_ring_line_row_of_c_stage_22_and_23_pins_the_counting_rule():
    """@claim C-STAGE-23 check 23i: for every row of C-STAGE-23 and C-STAGE-22 that prints a ring line (exit 0 or 1),
    the stored expectation pins `counts_ok`: p + f + b = n, f = distinct ids on non-blocked finding lines, b = distinct
    ids on blocked lines. (Row 22d-2 expects exit 1, its one finding and the counting line, like every ring line row.)"""
    assert _rows_without_the_counting_rule(SCEN) == []
    assert sum(1 for c in ("C-STAGE-22", "C-STAGE-23") for r in SCEN[c]["rows"]
               if (r["exp"].get("fields") or {}).get("counts_ok") is True) >= 40


def test_the_counting_rule_guard_says_no_to_a_row_that_leaves_the_counts_unpinned():
    """The 23i guard has teeth: a copy of the scenarios with one row's `counts_ok` pin removed reads as one error."""
    import copy
    sc = copy.deepcopy(SCEN)
    victim = next(r for r in sc["C-STAGE-23"]["rows"] if r["name"] == "23a")
    victim["exp"]["fields"].pop("counts_ok")
    assert _rows_without_the_counting_rule(sc) == [("C-STAGE-23", "23a")]


def test_every_row_of_c_stage_36_pins_that_no_stdout_line_starts_with_a_ring_line():
    """@claim C-STAGE-36 check 36d reads every row: each stored row pins `no_ring_line` (its stdout) or
    `report_no_ring_line` (the stored gate report), and the dedicated 36d rows each add a mutant that prints the
    right first line and then a ring line."""
    for r in SCEN["C-STAGE-36"]["rows"]:
        keys = set((r["exp"].get("fields") or {}))
        assert keys & {"no_ring_line", "report_no_ring_line"}, "row %s pins no ring-line field" % r["name"]
    d = [r for r in SCEN["C-STAGE-36"]["rows"] if r["name"].startswith("36d")]
    assert len(d) == 4
    for r in d:
        assert any(b["mutant"] == "ring-line-after-the-refusal" for b in r["bad"]), r["name"]


# ---- the lane's own helpers, run on a scratch repo a base checkout can build (BJ written by hand, then the fake driver)
def _hand_world(tmp_path, name, driver=True):
    w = K.make_world(os.path.join(str(tmp_path), name))
    w.write(w.BJ, K.bj_bytes())
    if driver:
        K.fake_driver(w, "all-ran")
    return w


def _ids(w):
    return [x["id"] for x in _load_rj(w)["results"]]


def test_the_steps_that_edit_the_results_file_change_exactly_what_they_name(tmp_path):
    """The `rjx` and `lnx` steps edit one results line or one evidence entry and refuse an ambiguous target."""
    w = _hand_world(tmp_path, "rj")
    assert _ids(w) == ["QA-ACME-01", "QA-ACME-02", "QA-ACME-03"]
    st_rjx(w, "drop", "QA-ACME-02")
    assert _ids(w) == ["QA-ACME-01", "QA-ACME-03"]
    st_rjx(w, "copy", "QA-ACME-03", "QA-ACME-99")
    lines = _load_rj(w)["results"]
    assert [x["id"] for x in lines] == ["QA-ACME-01", "QA-ACME-03", "QA-ACME-99"]
    assert lines[2]["check_sha256"] == lines[1]["check_sha256"] != lines[0]["check_sha256"]
    st_rjx(w, "dup", "QA-ACME-01")
    assert _ids(w) == ["QA-ACME-01", "QA-ACME-01", "QA-ACME-03", "QA-ACME-99"]
    for bad in (("drop", "QA-ACME-01"), ("nonesuch", "QA-ACME-03"), ("drop", "QA-ACME-02")):
        with pytest.raises(AssertionError):
            st_rjx(w, *bad)
    assert w.read(w.RJ).endswith(b"}\n") and w.read(w.RJ).count(b"\n") == 1
    st_lnx(w, "set", "QA-ACME-03", "screenshot", "kind", "photo")
    line = next(x for x in _load_rj(w)["results"] if x["id"] == "QA-ACME-03")
    assert sorted(e["kind"] for e in line["evidence"]) == ["photo", "readback"]
    st_lnx(w, "drop", "QA-ACME-03", "readback")
    line = next(x for x in _load_rj(w)["results"] if x["id"] == "QA-ACME-03")
    assert [e["kind"] for e in line["evidence"]] == ["photo"]
    with pytest.raises(AssertionError):
        st_lnx(w, "drop", "QA-ACME-03", "readback")
    st_rjtext(w, "not json")
    assert w.read(w.RJ) == b"not json"


def test_the_steps_that_edit_the_manifest_change_exactly_what_they_name(tmp_path):
    """The `ejx` step adds a real file with its hash, drops one entry or sets one key, keeps the list sorted by path."""
    w = _hand_world(tmp_path, "ej")
    before = _load_ej(w)
    assert [e["path"] for e in before["files"]] == sorted(e["path"] for e in before["files"]) and len(before["files"]) == 6
    w.write(STRAY_PNG, b"stray bytes\n")
    st_ejx(w, "add", "QA-ACME-01", STRAY_PNG)
    got = _load_ej(w)["files"]
    assert len(got) == 7 and [e["path"] for e in got] == sorted(e["path"] for e in got)
    assert next(e for e in got if e["path"] == STRAY_PNG) == {"id": "QA-ACME-01", "path": STRAY_PNG,
                                                            "sha256": K.sha(b"stray bytes\n")}
    st_ejx(w, "drop", STRAY_PNG)
    assert _load_ej(w) == before
    st_ejx(w, "set", PNG01, "path", "@REPO@/x")
    assert next(e for e in _load_ej(w)["files"] if e["id"] == "QA-ACME-01" and e["path"].endswith("/x"))["path"] \
        == w.repo + "/x"
    for bad in (("drop", "no/such"), ("set", "no/such", "k", "v"), ("nonesuch",)):
        with pytest.raises(AssertionError):
            st_ejx(w, *bad)


def test_the_steps_that_write_hand_made_files_write_the_bytes_their_names_say(tmp_path):
    """`hl`, `mtempty`, `cftext`, `png`, `wr`, `cp`, `bang`, `rm`, `rmtree`: each leaves the bytes it names."""
    w = _hand_world(tmp_path, "files")
    st_hl(w, {"id": "QA-ACME-01", "answer": "pass", "session": "s1"})
    assert w.read(MT_REL) == b'{"answer":"pass","id":"QA-ACME-01","session":"s1"}\n'
    st_mt_empty(w)
    assert w.read(MT_REL) == b""
    for which, has_check, exempts in (("cf0", False, 0), ("cf0x", False, 3), ("cf12", True, 0)):
        st_cf_text(w, which)
        doc = K.parse_checks(w.read(w.CF).decode("utf-8"))
        assert ("check" in doc) is has_check and len(doc.get("exempt", [])) == exempts, which
    assert [e["reason"] for e in K.parse_checks(cf_variant_text("cf0x"))["exempt"]] == ["no ui"] * 3
    with pytest.raises(AssertionError):
        cf_variant_text("nonesuch")
    st_png(w, RUN1 + "/stray-x.png")
    assert w.read(RUN1 + "/stray-x.png") == b"\x89PNG stray\n"
    st_wr(w, NOTES_REL, "keep me\n")
    assert w.read(NOTES_REL) == b"keep me\n"
    st_cp(w, PNG01, OUTSIDE)
    assert w.read(OUTSIDE) == w.read(PNG01) and os.path.isfile(os.path.join(w.repo, OUTSIDE))
    dv0 = K.dv_of(w.adapters)
    st_bang(w)
    assert K.dv_of(w.adapters) == K.PIN["DV_BANG"] != dv0
    st_rm(w, PNG01)
    assert not w.exists(PNG01)
    st_rmtree(w, RUN1)
    assert not w.exists(RUN1)


def test_the_zero_check_driver_writes_a_header_and_nothing_else(tmp_path):
    """On a check file with no `[[check]]` table the `drv` step writes the honest driver's files for zero checks (the
    kit's driver would raise a KeyError there): a header, no results line, no evidence file, one run folder."""
    w = _hand_world(tmp_path, "zero", driver=False)
    st_cf_text(w, "cf0x")
    st_drv(w, "all-ran")
    d = _load_rj(w)
    assert d["results"] == [] and d["header"] == {
        "schema": "truth-qa-results/1", "ring": 1, "slug": "acme", "build_id": K.BUILD_ID,
        "driver_version": K.PIN["DV"], "checks_file_sha256": K.fh(cf_variant_text("cf0x"))}
    assert _load_ej(w) == {"schema": "truth-qa-evidence/1", "slug": "acme", "files": []}
    assert w.read(RUN1 + "/run.json") == K.canon({"build_id": K.BUILD_ID}) + b"\n" and sorted(K.run_numbers(w)) == [1]
    st_drv(w, "all-ran")
    assert sorted(K.run_numbers(w)) == [1, 2], "a second driver run takes the next run number"
    with pytest.raises(AssertionError):
        st_drv(w, "one-expect-fail")


def test_the_killed_disobedient_driver_deletes_nothing_and_writes_nothing(tmp_path):
    """Claims doc 0.3: in mode killed-disobedient the driver deletes nothing and writes nothing. The shared kit's
    driver deletes RJ, EJ and the run marker first for every mode, so this lane's `drv` step leaves the mode alone."""
    w = _hand_world(tmp_path, "kill")
    before = _tree_state(w.repo)
    st_drv(w, "killed-disobedient")
    assert _tree_state(w.repo) == before
    assert w.exists(w.RJ) and w.exists(w.EJ)
    kit = _hand_world(tmp_path, "kit")
    K.fake_driver(kit, "killed-disobedient")
    assert not kit.exists(kit.RJ) and not kit.exists(kit.EJ), "the kit still deletes RJ and EJ in this mode"


def test_the_run_folder_steps_write_and_move_what_the_prune_rows_expect(tmp_path):
    """`runs`, `ejinto` and `ejmove`: a folder per spec (run.json with the build id; a png when named), a manifest that
    lists one png, a move that keeps the bytes and repoints the manifest."""
    w = _hand_world(tmp_path, "runs")
    st_runs(w, "3:" + BUILD_B + ":png", "9:" + K.BUILD_ID, "10::png")
    assert _run_names(_tree_state(w.repo)) == ["run-1", "run-10", "run-3", "run-9"]
    assert w.read(RUN3 + "/run.json") == K.canon({"build_id": BUILD_B}) + b"\n" and w.exists(RUN3 + "/QA-ACME-01.png")
    assert not w.exists(".truth/qa/acme/staging/run-10/run.json") and w.exists(".truth/qa/acme/staging/run-10/QA-ACME-01.png")
    assert not w.exists(".truth/qa/acme/staging/run-9/QA-ACME-01.png")
    st_ejinto(w, STAGING_DIR + "/run-3")
    ej = _load_ej(w)
    assert [e["path"] for e in ej["files"]] == [RUN3 + "/QA-ACME-01.png"]
    assert ej["files"][0]["sha256"] == K.sha(w.read(RUN3 + "/QA-ACME-01.png"))
    st_ejmove(w, STAGING_DIR + "/run-3", STAGING_DIR + "/run-4")
    assert [e["path"] for e in _load_ej(w)["files"]] == [RUN4 + "/QA-ACME-01.png"]
    assert w.read(RUN4 + "/QA-ACME-01.png") == w.read(RUN3 + "/QA-ACME-01.png")
    with pytest.raises(AssertionError):
        st_ejmove(w, STAGING_DIR + "/run-8", STAGING_DIR + "/run-9")


def test_the_hand_written_pass_row_and_the_mark_step_read_the_ledger(tmp_path):
    """`hpr` writes one staging pass row over CF, BJ, RJ and EJ (ring 1 refuses zero checks, so GS never could);
    `mark` keeps the ledger bytes and the stored EJ hash; `_row_input` reads one stored input hash by path."""
    w = _hand_world(tmp_path, "hpr")
    assert [x.get("status") for x in w.ledger_rows("staging")] == []
    st_hpr(w)
    rows = w.ledger_rows("staging")
    assert [x.get("status") for x in rows] == ["pass"]
    for rel, data in ((w.CF, w.read(w.CF)), (w.BJ, w.read(w.BJ)), (w.RJ, w.read(w.RJ)), (EJ_IN, w.read(w.EJ))):
        assert _row_input(rows[-1], rel) == K.sha(data), rel
    assert _row_input(rows[-1], "no/such/path") is None and _row_input({"inputs": "not json"}, w.CF) is None
    assert _row_input({"inputs": [{"path": "p", "sha256": "h"}]}, "p") == "h"
    st_mark(w)
    assert w.mark["ledger"] == w.ledger_bytes()[".truth/ledger.jsonl"] and w.mark["ej_in"] == K.sha(w.read(w.EJ))
    with pytest.raises(AssertionError):
        st_mark(_hand_world(tmp_path, "nomark"))


def test_the_tree_snapshot_sees_a_changed_byte_a_changed_time_a_new_name_and_a_new_folder(tmp_path):
    """`_tree_state` and `_state_diff` (26e, 27 and the prune acts): bytes, modification times, names and folders."""
    root = os.path.join(str(tmp_path), "t")
    os.makedirs(os.path.join(root, "a", "run-1"))
    os.makedirs(os.path.join(root, ".truth", "qa", "acme", "staging", "run-2"))
    for rel in ("a/x.txt", "a/run-1/y.txt"):
        with open(os.path.join(root, rel), "wb") as fp:
            fp.write(b"one\n")
    s0 = _tree_state(root)
    assert _state_diff(s0, _tree_state(root)) == []
    with open(os.path.join(root, "a", "x.txt"), "wb") as fp:
        fp.write(b"two\n")
    assert _state_diff(s0, _tree_state(root)) == [["file", os.path.join("a", "x.txt")]]
    s1 = _tree_state(root)
    os.utime(os.path.join(root, "a", "x.txt"), ns=(1, 1))
    assert _state_diff(s1, _tree_state(root)) == [["file", os.path.join("a", "x.txt")]], "a time change alone counts"
    s2 = _tree_state(root)
    os.makedirs(os.path.join(root, "a", "newdir"))
    with open(os.path.join(root, "a", "new.txt"), "wb") as fp:
        fp.write(b"n\n")
    assert _state_diff(s2, _tree_state(root)) == [["file", os.path.join("a", "new.txt")],
                                                  ["dir", os.path.join("a", "newdir")]]
    os.symlink(os.path.join(root, "a", "x.txt"), os.path.join(root, "lnk"))
    assert _tree_state(root)["files"]["lnk"] == ("link:" + os.path.join(root, "a", "x.txt"), None)
    assert _run_names({"dirs": [".", STAGING_DIR + "/run-10", STAGING_DIR + "/run-9", STAGING_DIR + "/run-3/sub",
                                STAGING_DIR + "/runs", "x/" + STAGING_DIR + "/run-1"]}) == ["run-10", "run-9"]


def test_the_ring_line_reader_counts_the_way_the_claims_doc_defines_the_counts():
    """`_qc_fields` (claims 23, 25, 36): the counts hold when pass+fail+blocked = checks, fail = the distinct ids on
    finding lines other than `blocked`, blocked = the distinct ids on `blocked` lines; a refusal has no ring line."""
    def res(text, rc=1):
        return K.Res(rc, text.encode("utf-8"), b"")

    sha = K.SHORT_FH
    assert _qc_fields(res(RING1_OK + "\n", 0)) == {"no_ring_line": False, "counts_ok": True}
    two_faults = ring_line(1, 3, 2, 1, 0, sha) + "\nno_evidence QA-ACME-01\nevidence_hash QA-ACME-01\n"
    assert _qc_fields(res(two_faults))["counts_ok"] is True, "two faults on one check count one failed check"
    assert _qc_fields(res(two_faults.replace("pass=2 fail=1", "pass=1 fail=2")))["counts_ok"] is False
    assert _qc_fields(res(two_faults.replace("pass=2 fail=1", "pass=3 fail=0")))["counts_ok"] is False
    blocked = ring_line(1, 3, 2, 0, 1, sha) + "\nblocked QA-ACME-02\n"
    assert _qc_fields(res(blocked))["counts_ok"] is True
    assert _qc_fields(res(blocked.replace("fail=0 blocked=1", "fail=1 blocked=0")))["counts_ok"] is False
    assert _qc_fields(res(NO_CHECKS + "\n", 2)) == {"no_ring_line": True}
    assert _qc_fields(res("", 2)) == {"no_ring_line": True}
    after = NO_CHECKS + "\n" + ring_line(1, 0, 0, 0, 0, SHA0) + "\n"
    assert _qc_fields(res(after, 2)) == {"no_ring_line": False}, "a ring line below the refusal still shows"
    assert RING_RE.fullmatch(ring_line(2, 3, 3, 0, 0, sha, 0)) and not RING_RE.fullmatch(ring_line(1, 3, 3, 0, 0, "xyz"))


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
