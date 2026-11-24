"""Lane qa-ring2 of the staging QA tests: C-STAGE-13, C-STAGE-34 and C-STAGE-35 of docs/specs/staging-qa-claims.md.

  C-STAGE-13  `--same-set` compares the CF sha256 that the latest staging row and the latest mike-test row store,
              prints one exact line, and leaves REPO and TMPDIR alone
  C-STAGE-34  ring 2 refuses in a fixed order with one `no_verdict` line, adds one fail row through GM, and never
              re-hashes an evidence file
  C-STAGE-35  ring 2 counts the latest line of each check, prints one finding line per false positive and per owner
              fail, and puts exactly CF, BJ and MT into its row

The live tests run `qa_check.py` and `qa_owner.py`, both absent at base, so they read RED (`K.need` fails; never a
skip). Every expected value comes from a doc literal or from a second oracle this file works out from the ledger
lines and the MT lines (never from QC). The offline tests read the stored known-bad fixtures
(fixtures/known-bad/<claim id>.qa-ring2.json): the verdict says NO on every modelled mutant, a verdict that accepts
everything reads red, a patch that hits nothing reads as an error, the stored file equals the scenario. They read
GREEN today because they run the verdict code over stored data and the kit's own oracle, not the missing tools.

Run:   nice -n 19 python3 -m pytest -q test_qa_check_ring2_lane.py -p no:cacheprovider --basetemp=<dir>
Regen: python3 test_qa_check_ring2_lane.py --regen
"""
import collections
import json
import os
import re
import shutil

import pytest

import qa_kit as K
import qa_proof as P

LANE = "qa-ring2"
QCS = "qa_check.py"
QOS = "qa_owner.py"
S = ["--slug", "acme"]
ADP = "@OUT@/adapters"
B1_ARGS = S + ["--build", "--commit", "abcdef1", "--adapters", ADP]
RING2 = S + ["--ring", "2"]
SAME = S + ["--same-set"]
LEDGER = ".truth/ledger.jsonl"
MT_REL = ".truth/qa/acme/mike-test.jsonl"
PNG2 = ".truth/qa/acme/staging/run-1/QA-ACME-02.png"
IDS3 = ("QA-ACME-01", "QA-ACME-02", "QA-ACME-03")
K34 = ("staging_not_green", "file_hash", "id_set", "check_hash", "stale_picks", "missing_pick")

# --- literals: each one also stands in the claims doc (a guard test below reads it from there) -------------------
SHORT_FH = K.SHORT_FH                              # dc5381ca0a05
SHORT_FH_REWORD = K.short(K.PIN["FH_REWORD"])      # ff2311dee706
OK13 = "same-set ok sha=" + SHORT_FH + "\n"
DIFF13_RE = (r"same-set differ staging_row=[0-9]+ sha=" + SHORT_FH_REWORD + r" mike_test_row=[0-9]+ sha=" + SHORT_FH)
DIFF13_SAMPLE = "same-set differ staging_row=4 sha=%s mike_test_row=3 sha=%s" % (SHORT_FH_REWORD, SHORT_FH)


def ring2_line(n, p, f, fp, sha=SHORT_FH):
    return "qa: ring=2 checks=%d pass=%d fail=%d blocked=0 sha=%s false_positive=%d" % (n, p, f, sha, fp)


L35A = ring2_line(3, 3, 0, 0)
L35B = ring2_line(3, 1, 0, 2)
L35C = ring2_line(3, 2, 1, 0)
L35D = ring2_line(3, 2, 0, 1)
SHORT_12 = K.short(K.fh(K.checks_12_text()))
L35E = ring2_line(12, 12, 0, 0, SHORT_12)


def NV(code, cid=None):
    """The one refusal line of ring 2: `no_verdict <code>` or `no_verdict <code> <id>`."""
    return "no_verdict " + code + ((" " + cid) if cid else "")


# ---------------------------------------------------------------------------------------------------------
# The lane's own oracles. They read the ledger lines and the MT lines directly and never call the tools under test.
# ---------------------------------------------------------------------------------------------------------
def _ledger(w):
    """Every ledger line that parses (file order) and the count of lines that do not."""
    rows, junk = [], 0
    with open(w.p(LEDGER), encoding="utf-8") as fp:
        for ln in fp.read().split("\n"):
            if not ln.strip():
                continue
            try:
                rows.append(json.loads(ln))
            except ValueError:
                junk += 1
    return rows, junk


def _cf_sha(w, row):
    inp = row.get("inputs")
    for e in (json.loads(inp) if isinstance(inp, str) else (inp or [])):
        if e.get("path") == w.CF:
            return e.get("sha256")
    return None


def same_oracle(w):
    """What `--same-set` must say, from the ledger lines alone: (exit, stdout), or None when a ledger line is no JSON
    (the replay fails there; the claim pins only an exit 2 and a first line that starts with `no_row`)."""
    rows, junk = _ledger(w)
    if junk:
        return None

    def latest(stage):
        mine = [x for x in rows if x.get("op") == "gate" and x.get("slug") == "acme" and x.get("stage") == stage]
        return max(mine, key=lambda x: x["id"]) if mine else None

    s, m = latest("staging"), latest("mike-test")
    if s is None:
        return 2, "no_row staging\n"
    if m is None:
        return 2, "no_row mike-test\n"
    a, b = _cf_sha(w, s), _cf_sha(w, m)
    if a is None or b is None:
        return None
    if a == b:
        return 0, "same-set ok sha=%s\n" % K.short(a)
    return 1, "same-set differ staging_row=%d sha=%s mike_test_row=%d sha=%s\n" % (s["id"], K.short(a), m["id"], K.short(b))


def mt_oracle(w):
    """What ring 2 prints when no refusal holds, from CF and the latest MT line of each CF id alone:
    (exit, first line, finding lines). A later line of an id replaces an earlier one."""
    cf = w.read(w.CF)
    ids = list(K.ch_map(cf.decode("utf-8")))
    latest = {}
    for ln in w.read(w.MT).decode("utf-8").split("\n"):
        if ln.strip():
            d = json.loads(ln)
            latest[d["id"]] = d
    p = f = fp = 0
    lines = []
    for cid in ids:
        d = latest[cid]
        if d["answer"] == "pass":
            p += 1
        elif d.get("finding") == "false_positive":
            fp += 1
            lines.append("false_positive " + cid)
        else:
            f += 1
            lines.append("owner_fail " + cid)
    return (0 if p == len(ids) else 1), ring2_line(len(ids), p, f, fp, K.short(K.fh(cf))), lines


# ---------------------------------------------------------------------------------------------------------
# Setup steps of the lane (the doc's 0.3 and 1.7 names: G1, HPR, HL, PICK, B2 ...).
# ---------------------------------------------------------------------------------------------------------
def st_g1(w):
    """G1 of the doc's 0.3: B1, the fake driver in mode all-ran, then GS (exit 0, one staging row, status pass)."""
    K.write_br(w, "ok")
    b1 = w.qc(*P.fill(B1_ARGS, w))
    assert b1.rc == 0, "G1: B1 exited %d: %r" % (b1.rc, b1.out)
    K.fake_driver(w, "all-ran")
    gs = w.GS()
    assert gs.rc == 0, "G1: GS exited %d: %r" % (gs.rc, gs.out[:300])
    assert [x.get("status") for x in w.ledger_rows("staging")] == ["pass"], "G1: not one staging row with pass"


def _lg_gate(w, stage, status, paths, slug="acme", report=None):
    """One gate row written by the ledger tool itself (the doc's HPR and the widget rows of 13e)."""
    argv = ["--slug", slug, "gate", "--stage", stage, "--checker", QCS, "--status", status]
    for rel in paths:
        argv += ["--input", rel]
    if report is not None:
        argv += ["--report", report]
    r = w.lg(*argv)
    want = 0 if status == "pass" else 1          # LG's exit follows the status it writes
    assert r.rc == want, "LG gate %s/%s %s exited %d: %r" % (slug, stage, status, r.rc, r.out[:300])
    return r


def st_hpr(w):
    """HPR: a staging row with status pass over CF, BJ, RJ and EJ, written by hand."""
    _lg_gate(w, "staging", "pass", [w.CF, w.BJ, w.RJ, w.EJ])


def st_gm_ok(w):
    """GM with exit 0 and exactly one mike-test row, status pass (the doc's setup of row 13a)."""
    r = w.GM()
    assert r.rc == 0, "GM exited %d: %r" % (r.rc, r.out[:300])
    assert [x.get("status") for x in w.ledger_rows("mike-test")] == ["pass"], "GM: not one mike-test row with pass"


def _gs_row(w, status):
    n0 = len(w.ledger_rows("staging"))
    r = w.GS()
    rows = w.ledger_rows("staging")
    last = rows[-1].get("status") if rows else None
    assert len(rows) == n0 + 1 and last == status, \
        "GS: wanted one more staging row with status %s; got %d new rows, last status %r (exit %d)" % (
            status, len(rows) - n0, last, r.rc)


def st_gs_ok(w):
    _gs_row(w, "pass")


def st_gs_fail(w):
    _gs_row(w, "fail")


def st_b2(w):
    """B2: the same B1 with commit 1234567 and BR mode other, so BJ's build_id changes."""
    r = K.build_green(w, "other", commit="1234567")
    assert r.rc == 0, "B2 exited %d: %r" % (r.rc, r.out[:300])


_BASE_CHM = K.ch_map(K.checks_text())          # CH(id) of the doc's CF; HL lines carry these


def hl_line(w, cid, answer, note="", finding="", over=None):
    """HL(id, answer, note, finding): one MT line made by hand, canonical JSON plus LF (the doc's 1.7)."""
    d = {"answer": answer, "build_id": K.BUILD_ID, "check_sha256": _BASE_CHM[cid], "checks_file_sha256": K.PIN["FH"],
         "driver_version": K.PIN["DV"], "finding": finding, "id": cid,
         "list_sha256": getattr(w, "lh", None) or "0" * 64, "note": note, "session": "s1"}
    d.update(over or {})
    return json.dumps(d, sort_keys=True, separators=(",", ":")) + "\n"


def st_hl(w, cid, answer, note="", finding="", over=None):
    old = w.read(w.MT) if os.path.exists(w.p(w.MT)) else b""
    w.write(w.MT, old + hl_line(w, cid, answer, note, finding, over).encode("utf-8"))


def st_hl3(w):
    """HL pass lines for the three ids (so GM can run where PICK cannot)."""
    for cid in IDS3:
        st_hl(w, cid, "pass")


def st_hl99(w):
    """The fourth line of row 34g: HL(QA-ACME-01, pass, "", "") with its id set to QA-ACME-99."""
    st_hl(w, "QA-ACME-01", "pass", over={"id": "QA-ACME-99"})


def st_pick(w, cid, answer, note=None):
    r = P.qo_pick(w, cid, answer, note=note)
    assert r.rc == 0, "PICK %s %s exited %d: %r" % (cid, answer, r.rc, r.out[:300])


def st_picks12(w):
    """PICK pass for every id of the 12-check file, in its order."""
    for cid in K.ch_map(w.read(w.CF).decode("utf-8")):
        st_pick(w, cid, "pass")


def st_rj_byte(w):
    """One byte appended to RJ."""
    w.write(w.RJ, w.read(w.RJ) + b"\n")


def st_mt_zero_check2(w):
    """MT line 2: check_sha256 replaced by 64 zeros (the edit of row 34f)."""
    w.write(w.MT, P.edit_once(w.read(w.MT).decode("utf-8"), K.PIN["CH2"], "0" * 64))


def st_mt_drop3(w):
    """MT line 3 (QA-ACME-03) removed."""
    keep, gone = [], 0
    for ln in w.read(w.MT).decode("utf-8").splitlines(keepends=True):
        if json.loads(ln).get("id") == "QA-ACME-03":
            gone += 1
        else:
            keep.append(ln)
    assert gone == 1, "MT held %d lines for QA-ACME-03, wanted one" % gone
    w.write(w.MT, "".join(keep))


def st_mt_empty(w):
    w.write(w.MT, b"")


def st_ledger_junk(w):
    """A last line `not json` LF appended to the ledger (row 13c)."""
    w.write(LEDGER, w.read(LEDGER) + b"not json\n")


def st_widget_rows(w):
    """A staging row and a mike-test row of slug widget, written last by LG over src/widget.txt (row 13e)."""
    for stage in ("staging", "mike-test"):
        _lg_gate(w, stage, "pass", ["src/widget.txt"], slug="widget")


def st_png_x(w):
    """Row 34l: the evidence file of run 1 for QA-ACME-02 rewritten in place as `x` plus LF."""
    assert os.path.exists(w.p(PNG2)), "the fake driver left no evidence file at run 1 for QA-ACME-02"
    w.write(PNG2, b"x\n")


XSTEPS = {"g1": st_g1, "hpr": st_hpr, "gm_ok": st_gm_ok, "gs_ok": st_gs_ok, "gs_fail": st_gs_fail, "b2": st_b2,
          "hl": st_hl, "hl3": st_hl3, "hl99": st_hl99, "pick": st_pick, "picks12": st_picks12, "rj_byte": st_rj_byte,
          "mt_zero_check2": st_mt_zero_check2, "mt_drop3": st_mt_drop3, "mt_empty": st_mt_empty,
          "ledger_junk": st_ledger_junk, "widget_rows": st_widget_rows, "png_x": st_png_x}
BUILTIN_STEPS = {"cf", "sp", "write", "outwrite", "move", "linkout", "build", "br", "driver", "rj", "rjh", "qcrun",
                 "gs", "gm", "gl", "prep", "p3"}
BUILTIN_ACTS = {"qc", "qcr", "qo", "qor", "gl", "gs", "gm", "gp"}


# ---------------------------------------------------------------------------------------------------------
# Acts: a run of the tool seen from outside. `obs_extra.fields` holds what the test works out itself.
# ---------------------------------------------------------------------------------------------------------
def act_same(w, *args):
    """`--same-set` and the verdict of the ledger oracle on the same ledger."""
    want = same_oracle(w)
    r = w.qc(*args)
    r.obs_extra = {"fields": {"stdout_equals_ledger": want is not None and (r.rc, r.out) == want}}
    return r


FIRST_RE = re.compile(r"qa: ring=2 checks=(\d+) pass=(\d+) fail=(\d+) blocked=(\d+) sha=([0-9a-f]{12}) false_positive=(\d+)")


def ring2_fields(out, rc, oracle):
    """What the test works out itself about one run of ring 2 (stdout `out`, exit `rc`): the first line, the finding
    lines and the exit equal the MT oracle (`oracle` = (exit, first, findings), or None when it cannot answer); the
    counts of the printed line add up (p + f + fp = n, blocked = 0) and match the number of finding lines (35f)."""
    f = {"first_equals_oracle": False, "findings_equal_oracle": False, "exit_equals_oracle": False,
         "sum_is_n": False, "finding_count_ok": False}
    lines = P.out_lines(out)
    first = lines[0] if lines else ""
    found = lines[1:]
    m = FIRST_RE.fullmatch(first)
    if m:
        n, p, fl, b, fp = (int(m.group(i)) for i in (1, 2, 3, 4, 6))
        f["sum_is_n"] = p + fl + fp == n and b == 0
        f["finding_count_ok"] = len(found) == fl + fp
    if oracle is not None:
        code, ofirst, olines = oracle
        f["first_equals_oracle"] = first == ofirst
        f["findings_equal_oracle"] = collections.Counter(found) == collections.Counter(olines)
        f["exit_equals_oracle"] = rc == code
    return f


def ob2(rc, out, oracle):
    """A stored bad observation of ring 2: the exit, the stdout and the fields a real run would have shown."""
    return {"rc": rc, "out": out, "fields": ring2_fields(out, rc, oracle)}


def act_ring2s(w, *args):
    """Ring 2 and the verdict of the MT oracle (worked out from CF and MT before the call, so it cannot read
    anything the call wrote)."""
    try:
        oracle = mt_oracle(w)
    except (KeyError, ValueError, OSError):
        oracle = None
    r = w.qc(*args)
    r.obs_extra = {"fields": ring2_fields(r.out, r.rc, oracle)}
    return r


def _gm_row(w):
    """GM once; the one mike-test row it added (None when it added none or several)."""
    n0 = len(w.ledger_rows("mike-test"))
    r = w.GM()
    new = w.ledger_rows("mike-test")[n0:]
    return r, (new[0] if len(new) == 1 else None)


def act_gm35(w, *args):
    """GM and what row 35a pins about the row it adds: inputs exactly CF, BJ and MT (sha256 of the bytes now)."""
    r, row = _gm_row(w)
    f = {"inputs_exact": False}
    if row is not None:
        want = {rel: K.sha(w.read(rel)) for rel in (w.CF, w.BJ, w.MT)}
        try:
            got = json.loads(row["inputs"]) if isinstance(row.get("inputs"), str) else row.get("inputs")
            f["inputs_exact"] = len(got) == 3 and {e["path"]: e["sha256"] for e in got} == want
        except (KeyError, ValueError, TypeError):
            pass
    r.obs_extra = {"fields": f}
    return r


def act_gmx(w, *args):
    """Row 34k: the direct ring-2 call first, then GM; the report of the new row opens with the direct first line."""
    direct = w.qc(*RING2)
    r, row = _gm_row(w)
    rep = (row or {}).get("report") or ""
    same = row is not None and rep.split("\n", 1)[0] == direct.out.split("\n", 1)[0]
    r.obs_extra = {"fields": {"direct_first_equals_report_first": same}}
    return r


XACTS = {"same": act_same, "ring2s": act_ring2s, "gm35": act_gm35, "gmx": act_gmx}
for _k in ("gm35", "gmx"):  # these acts run GM: the engine counts mike-test rows around them and reads GP's JSON
    P.STAGE_OF[_k] = "mike-test"
    P.GATE_KINDS.add(_k)


# ---------------------------------------------------------------------------------------------------------
# The scenarios: the lane's stored known-bad data. A row names its setup steps, one act and its expectation. Its
# `good` observation comes from the doc literals of the expectation; each `bad` one models a doc mutant (or a B_f
# fault) by its observable effect. The mutant names match the claims doc's B_f lists.
# ---------------------------------------------------------------------------------------------------------
REWORD = [["replace", "The status says Paid.", "The status reads Paid."]]
BASE = [["g1"], ["p3"]]            # the doc's "G1, PREP and P3" (the built-in p3 runs PREP itself)
SNAP13 = ["repo", "tmp"]           # C-STAGE-01's definition of the REPO snapshot, plus TMPDIR (13d)

F5 = {"first_equals_oracle": True, "findings_equal_oracle": True, "exit_equals_oracle": True, "sum_is_n": True,
      "finding_count_ok": True}


def f5(**off):
    d = dict(F5)
    d.update(off)
    return d


def _c13():
    ok = {"exit": 0, "stdout": OK13, "unchanged": True, "fields": {"stdout_equals_ledger": True}}
    keep = BASE + [["gm_ok"]]                                     # 13a: G1, PREP, P3, GM (one pass row)
    act = ["same"] + SAME
    no_ledger = {"fields": {"stdout_equals_ledger": False}}
    wrong_line = "same-set differ staging_row=4 sha=%s mike_test_row=7 sha=%s\n" % (SHORT_FH, SHORT_FH)
    rows = [
        P.RF("13a-ok", act, ok, setup=keep, snap=SNAP13, mut=[
            ("input-hash-compared", dict(no_ledger, rc=1, out=wrong_line)),
            ("replay-in-place-under-repo", {"changed": [["file", "repo/.truth/ledger.db"]]}),
            ("temp-folder-left-in-tmpdir", {"changed": [["dir", "tmp/qa-same-set"]]}),
        ]),
        P.RF("13b-differ", act,
             {"exit": 1, "first_re": DIFF13_RE, "first_sample": DIFF13_SAMPLE, "findings_none": True,
              "unchanged": True, "fields": {"stdout_equals_ledger": True}},
             setup=keep + [["cf", REWORD], ["driver", "all-ran"], ["gs_ok"]], snap=SNAP13, mut=[
                 ("oldest-row-read", dict(no_ledger, rc=0, out=OK13)),
                 ("replay-in-place-under-repo", {"changed": [["file", "repo/.truth/ledger.db"]]}),
                 ("temp-folder-left-in-tmpdir", {"changed": [["dir", "tmp/qa-same-set"]]}),
             ]),
        P.RF("13c1-no-mike-test-row", act,
             {"exit": 2, "stdout": "no_row mike-test\n", "unchanged": True, "fields": {"stdout_equals_ledger": True}},
             setup=[["g1"]], snap=SNAP13),
        P.RF("13c2-no-staging-row", act,
             {"exit": 2, "stdout": "no_row staging\n", "unchanged": True, "fields": {"stdout_equals_ledger": True}},
             setup=[], snap=SNAP13),
        P.R("13c3-replay-fails", act, {"exit": 2, "first_prefix": "no_row", "unchanged": True},
            setup=keep + [["ledger_junk"]], snap=SNAP13),
        P.RF("13e-other-slug-rows-last", act, ok, setup=keep + [["widget_rows"]], snap=SNAP13, mut=[
            ("slug-ignored", dict(no_ledger, rc=2, out="no_row staging\n")),
            ("slug-ignored", dict(no_ledger, rc=1, out=wrong_line)),
        ]),
    ]
    return P.scen("C-STAGE-13", LANE, ["oldest-row-read", "input-hash-compared", "slug-ignored",
                                       "replay-in-place-under-repo", "temp-folder-left-in-tmpdir"], rows)


# --- observations that model one doc mutant by its visible effect ----------------------------------------------
def _ref(code, cid=None):
    """Ring 2 refused with another code: exit 2 and that one line."""
    return {"rc": 2, "out": NV(code, cid) + "\n"}


def _ran(line, rc=0):
    """Ring 2 skipped a refusal and ran on to its count line."""
    return {"rc": rc, "out": line + "\n"}


def _pk(cid, ans="pass", note=None):
    return ["pick", cid, ans] + ([note] if note else [])


def _gm_refusal(first):
    """Row 34k: through GM a refusal adds exactly one fail row whose report opens with the direct call's line."""
    return {"exit": 1, "gp": {"ok": False, "status": "fail", "exit": 1, "checker.exit": 2}, "delta": 1,
            "row": {"status": "fail"}, "report_first": first,
            "fields": {"direct_first_equals_report_first": True}}


# What the MT oracle says on each row of C-STAGE-35 (exit, first line, finding lines), written out by hand from the
# doc's literals; a stored bad observation carries the fields that a run with this oracle would have shown.
L35F = ring2_line(3, 1, 1, 1)
ORA_A = (0, L35A, [])
ORA_B = (1, L35B, ["false_positive QA-ACME-01", "false_positive QA-ACME-02"])
ORA_C = (1, L35C, ["owner_fail QA-ACME-03"])
ORA_D2 = (1, L35D, ["false_positive QA-ACME-02"])
ORA_E = (0, L35E, [])
ORA_F = (1, L35F, ["false_positive QA-ACME-02", "owner_fail QA-ACME-03"])


def _x2(rc, first, finds=None):
    """The expectation of one direct run of ring 2 that does not refuse: exit, first line, finding lines, the five
    fields the act works out itself."""
    e = {"exit": rc, "first": first, "fields": dict(F5)}
    if finds:
        e["findings_exact"] = list(finds)
    else:
        e["findings_none"] = True
    return e


def _gx(rc, first):
    """The expectation of GM over ring 2 that does not refuse (row 35a, and the fail rows of 35b and 35c)."""
    st = "pass" if rc == 0 else "fail"
    return {"exit": rc, "gp": {"ok": rc == 0, "status": st, "exit": rc, "checker.exit": rc}, "delta": 1,
            "row": {"status": st, "model": None}, "report_first": first, "fields": {"inputs_exact": True}}


def _c34():
    snv = NV("staging_not_green")
    rw = ["cf", REWORD]
    g1p = [["g1"], ["prep"]]
    e34 = BASE + [rw, ["build"], ["driver", "all-ran"], ["gs_ok"]]     # 34e: the reword, B1, the driver, GS (a pass row)
    h34 = BASE + [["b2"], ["driver", "all-ran"], ["gs_ok"]]            # 34h: B2, the driver, GS (a pass row on 1234567)
    ck2 = NV("check_hash", "QA-ACME-02")
    st1 = NV("stale_picks", "QA-ACME-01")
    mp = "missing-id-read-as-id-set"
    op = "only-present-lines-checked"
    # (row name, setup steps, first line the doc pins, [(mutant, observation override)])
    cases = [
        ("34a1-rj-byte", BASE + [["rj_byte"]], snv,
         [("staging-test-on-row-status-alone", _ran(L35A))]),
        ("34a2-reword", BASE + [rw], snv,
         [("file-tests-before-staging-test", _ref("file_hash")),
          ("check-test-before-staging-test", _ref("check_hash", "QA-ACME-02")),
          # B_o: a ring 2 that trusts the latest staging row's status passes picks made against an edited check file
          ("trusts-the-staging-row-status", _ran(ring2_line(3, 3, 0, 0, SHORT_FH_REWORD)))]),
        ("34b-staging-fail-row", BASE + [["driver", "one-expect-fail"], ["gs_fail"]], snv,
         [("staging-test-on-row-existence-alone", _ran(L35A))]),
        ("34c1-no-staging-row", [["build"], ["hl3"]], snv,
         [("no-staging-row-read-as-green", _ran(L35A))]),
        ("34d-blocked-line", BASE + [["build"], ["driver", "blocked-02"], ["hpr"]], snv,
         [("staging-test-on-row-status-alone", _ran(L35A))]),
        ("34e-new-check-file", e34, NV("file_hash"),
         [("file-hash-test-skipped", _ref("check_hash", "QA-ACME-02"))]),
        ("34f-check-hash-zeros", BASE + [["mt_zero_check2"]], ck2,
         [("check-hash-names-the-first-id", _ref("check_hash", "QA-ACME-01")),
          ("check-hash-test-skipped", _ran(L35A))]),
        ("34g-id-outside-cf", BASE + [["hl99"]], NV("id_set"),
         [("id-set-test-skipped", _ran(L35A))]),
        ("34h-stale-picks", h34, st1,
         [("stale-picks-skipped", _ran(L35A))]),
        ("34i1-picks-01-02", g1p + [_pk("QA-ACME-01"), _pk("QA-ACME-02")], NV("missing_pick", "QA-ACME-03"),
         [(mp, _ref("id_set")), (op, _ran(ring2_line(2, 2, 0, 0)))]),
        ("34i2-picks-02-03", g1p + [_pk("QA-ACME-02"), _pk("QA-ACME-03")], NV("missing_pick", "QA-ACME-01"),
         [(mp, _ref("id_set")), (op, _ran(ring2_line(2, 2, 0, 0)))]),
        ("34i3-pick-02-alone", g1p + [_pk("QA-ACME-02")], NV("missing_pick", "QA-ACME-01"),
         [(mp, _ref("id_set")), (op, _ran(ring2_line(1, 1, 0, 0)))]),
        ("34i4-mt-empty", g1p + [["mt_empty"]], NV("missing_pick", "QA-ACME-01"),
         [(mp, _ref("id_set")), (op, _ran(ring2_line(0, 0, 0, 0)))]),
        ("34j2-file-hash-before-id-set", e34 + [["hl99"]], NV("file_hash"),
         [("id-set-before-file-hash", _ref("id_set"))]),
        ("34j3-id-set-before-check-hash", BASE + [["hl99"], ["mt_zero_check2"]], NV("id_set"),
         [("check-hash-before-id-set", _ref("check_hash", "QA-ACME-02"))]),
        ("34j4-check-hash-before-stale-picks", h34 + [["mt_zero_check2"]], ck2,
         [("stale-picks-before-check-hash", _ref("stale_picks", "QA-ACME-01"))]),
        ("34j5-stale-picks-before-missing-pick", h34 + [["mt_drop3"]], st1,
         [("missing-pick-before-stale-picks", _ref("missing_pick", "QA-ACME-03"))]),
    ]
    rows = [P.R(name, ["qc"] + RING2, {"exit": 2, "first": first}, setup=setup, mut=mut)
            for name, setup, first, mut in cases]
    # 34c, second half: B1 only and no MT, through GM. The doc pins only that GP refuses, naming `input_missing` and
    # the MT path, and that no row appears.
    rows.append(P.R("34c2-no-mike-test-file", ["gm"],
                    {"exit_nonzero": True, "gp_error_prefix": "input_missing", "contains": [MT_REL], "delta": 0},
                    setup=[["build"]],
                    mut=[("gp-error-omits-the-input-path", {"out": '{"error":"input_missing"}\n'})]))
    # 34k: the same setups through GM; one fail row, its report opens with the direct call's first line
    for name, setup, first, _mut in cases:
        rows.append(P.RF("34k-" + name[2:], ["gmx"], _gm_refusal(first), setup=setup,
                         mut=[("refusal-adds-no-row", {"delta": 0, "row": None}),
                              ("refusal-row-reads-pass", {"row": {"status": "pass", "report": first + "\n"}})]))
    # 34l: an evidence file rewritten in place changes no verdict
    rows.append(P.RF("34l-evidence-file-rewritten", ["ring2s"] + RING2, _x2(0, L35A), setup=BASE + [["png_x"]], mut=[
        ("evidence-files-rehashed", ob2(2, snv + "\n", ORA_A))]))
    # 34m: the id named is the first one in CF order, never the first one in sorted order
    rows.append(P.R("34m-cf-order-not-sorted", ["qc"] + RING2,
                    {"exit": 2, "first": NV("missing_pick", "QA-ACME-02")},
                    setup=g1p + [_pk("QA-ACME-03")], world={"checks": {"blocks": [2, 1, 3]}},
                    mut=[("ids-sorted", _ref("missing_pick", "QA-ACME-01"))]))
    return P.scen("C-STAGE-34", LANE, ["file-tests-before-staging-test", "staging-test-on-row-status-alone",
                                       "missing-id-read-as-id-set", "stale-picks-skipped",
                                       "only-present-lines-checked", "ids-sorted", "evidence-files-rehashed"], rows)


def _c35():
    other = [K.short(K.PIN["BJ"]), K.short(K.PIN["CH1"]), K.PIN["FH"]]   # another file's digest, and the whole hash
    fp1, fp2 = "false_positive QA-ACME-01", "false_positive QA-ACME-02"
    ow1, ow2 = "owner_fail QA-ACME-01", "owner_fail QA-ACME-02"
    sha_mut = "sha-from-another-file-or-whole-hash"
    rj_mut = "rj-among-inputs-or-model-passed"
    g1p = [["g1"], ["prep"]]
    set_b = g1p + [_pk("QA-ACME-01", "fail", "wrong total"), _pk("QA-ACME-02", "fail", "wrong status"), _pk("QA-ACME-03")]
    set_c = g1p + [_pk("QA-ACME-01"), _pk("QA-ACME-02"), ["hl", "QA-ACME-03", "fail", "wrong count", ""]]
    set_d1 = g1p + [_pk("QA-ACME-01"), _pk("QA-ACME-02", "fail", "wrong status"), _pk("QA-ACME-03"), _pk("QA-ACME-02")]
    set_f = g1p + [_pk("QA-ACME-01"), _pk("QA-ACME-02", "fail", "x"), ["hl", "QA-ACME-03", "fail", "", ""]]
    nl = "\n"
    rows = [
        # 35a: P3, then GM: one pass row over exactly CF, BJ and MT, no model; the exact first line; no finding lines
        P.RF("35a-gm-row", ["gm35"], _gx(0, L35A), setup=BASE, mut=(
            [(sha_mut, {"row": {"status": "pass", "model": None, "report": ring2_line(3, 3, 0, 0, x) + nl}})
             for x in other] +
            [(rj_mut, {"fields": {"inputs_exact": False}}),
             (rj_mut, {"row": {"status": "pass", "model": "sonnet-5", "report": L35A + nl}})])),
        P.RF("35a-direct", ["ring2s"] + RING2, _x2(0, L35A), setup=BASE, mut=[
            (sha_mut, ob2(0, ring2_line(3, 3, 0, 0, x) + nl, ORA_A)) for x in other]),
        # 35b: two false positives, no owner_fail; exit 1; through GM a fail row
        P.RF("35b-two-false-positives", ["ring2s"] + RING2, _x2(1, L35B, [fp1, fp2]), setup=set_b, mut=[
            ("stop-at-first-fail", ob2(1, ring2_line(3, 0, 0, 1) + nl + fp1 + nl, ORA_B)),
            ("stop-at-first-fail", ob2(1, L35B + nl + fp1 + nl, ORA_B)),
            ("owner-fail-beside-false-positive", ob2(1, nl.join([L35B, fp1, fp2, ow1, ow2]) + nl, ORA_B)),
            ("fp-counted-inside-fail", ob2(1, nl.join([ring2_line(3, 1, 2, 2), fp1, fp2]) + nl, ORA_B)),
            ("fp-counted-inside-fail", ob2(1, nl.join([ring2_line(3, 1, 2, 0), ow1, ow2]) + nl, ORA_B))]),
        P.RF("35b-gm-fail-row", ["gm35"], _gx(1, L35B), setup=set_b, mut=[
            ("exit-zero-beside-false-positive",
             {"rc": 0, "gp": {"ok": True, "status": "pass", "exit": 0, "checker.exit": 0},
              "row": {"status": "pass", "model": None, "report": L35B + nl}})]),
        # 35c: an owner fail (HL makes it; record cannot): one owner_fail line, no false_positive
        P.RF("35c-owner-fail", ["ring2s"] + RING2, _x2(1, L35C, ["owner_fail QA-ACME-03"]), setup=set_c, mut=[
            ("owner-fail-printed-as-false-positive", ob2(1, L35D + nl + "false_positive QA-ACME-03" + nl, ORA_C))]),
        P.RF("35c-gm-fail-row", ["gm35"], _gx(1, L35C), setup=set_c),
        # 35d: the latest line per id decides
        P.RF("35d1-false-positive-then-pass", ["ring2s"] + RING2, _x2(0, L35A), setup=set_d1, mut=[
            ("earliest-line-per-id", ob2(1, L35D + nl + "false_positive QA-ACME-02" + nl, ORA_A))]),
        P.RF("35d2-pass-then-false-positive", ["ring2s"] + RING2, _x2(1, L35D, ["false_positive QA-ACME-02"]),
             setup=BASE + [_pk("QA-ACME-02", "fail", "x")], mut=[
                 ("earliest-line-per-id", ob2(0, L35A + nl, ORA_D2))]),
        # 35e: twelve checks: n, the digest of that file and exit 0
        P.RF("35e-twelve-checks", ["ring2s"] + RING2, _x2(0, L35E), setup=g1p + [["picks12"]],
             world={"checks": K.checks_12_text()}, mut=[
                 (sha_mut, ob2(0, ring2_line(12, 12, 0, 0) + nl, ORA_E)),
                 ("check-count-fixed-at-three", ob2(0, ring2_line(3, 3, 0, 0, SHORT_12) + nl, ORA_E))]),
        # 35f: both kinds in one run; blocked stays 0 and the finding lines add up to f + fp
        P.RF("35f-mixed-kinds", ["ring2s"] + RING2, _x2(1, L35F, ["false_positive QA-ACME-02", "owner_fail QA-ACME-03"]),
             setup=set_f, mut=[
                 ("blocked-counts-anything", ob2(1, nl.join([L35F.replace("blocked=0", "blocked=1"),
                                                             "false_positive QA-ACME-02", "owner_fail QA-ACME-03"]) + nl, ORA_F))]),
    ]
    return P.scen("C-STAGE-35", LANE, ["stop-at-first-fail", "owner-fail-beside-false-positive", "fp-counted-inside-fail",
                                       "earliest-line-per-id", "sha-from-another-file-or-whole-hash",
                                       "rj-among-inputs-or-model-passed", "blocked-counts-anything"], rows)


SCEN = {"C-STAGE-13": _c13(), "C-STAGE-34": _c34(), "C-STAGE-35": _c35()}


# ---------------------------------------------------------------------------------------------------------
# The live half. QC and QO are absent at base, so each test reads RED: K.need fails before any row runs (never a
# skip). A row that cannot run FAILS: a setup step that breaks (G1, PREP, PICK ...) raises inside the row and the row
# is listed. Once the tools exist, each test runs its rows on fresh worlds and lists every row that reads wrong.
# ---------------------------------------------------------------------------------------------------------
def _live(claim, tmp_path, only=None, script=QCS, tree=None):
    K.need(QOS, tree)   # the setups of these rows call QO (PREP, PICK): a missing QO reads red at once
    P.run_live(tmp_path, P.load(claim, LANE), script, extra_steps=XSTEPS, extra_acts=XACTS, only=only, tree=tree)


def _names(claim, keep):
    return [r["name"] for r in SCEN[claim]["rows"] if keep(r)]


N34_DIRECT = _names("C-STAGE-34", lambda r: r["act"][0] == "qc")
N34_GM = _names("C-STAGE-34", lambda r: r["act"][0] in ("gm", "gmx"))
N34_EVIDENCE = _names("C-STAGE-34", lambda r: r["name"].startswith("34l"))
N35_DIRECT = _names("C-STAGE-35", lambda r: r["act"][0] == "ring2s")
N35_GM = _names("C-STAGE-35", lambda r: r["act"][0] == "gm35")


def test_c_stage_13_same_set_compares_the_cf_hash_of_the_latest_rows_and_writes_nothing(tmp_path):
    """@claim C-STAGE-13 `--same-set` answers `same-set ok sha=<short>` (0), `same-set differ staging_row=<id> sha=<short>
    mike_test_row=<id> sha=<short>` (1) or `no_row <stage>` (2) from the latest rows of slug acme in a replayed copy of the
    ledger, and REPO and TMPDIR stay as they were (rows 13a, 13b, 13c, 13d, 13e)."""
    _live("C-STAGE-13", tmp_path)


def test_c_stage_34_ring2_refuses_in_the_order_of_k34_with_one_line(tmp_path):
    """@claim C-STAGE-34 ring 2 exits 2 and prints `no_verdict <code>` (+ the first id in CF order for check_hash,
    stale_picks and missing_pick) for the first of K34 that holds (rows 34a-34j and 34m)."""
    _live("C-STAGE-34", tmp_path, only=N34_DIRECT)


def test_c_stage_34_through_gm_each_refusal_adds_one_fail_row_with_the_same_first_line(tmp_path):
    """@claim C-STAGE-34 through GM every refusal adds exactly one fail row whose report opens with the direct call's
    line (row 34k), and GM with no MT file is refused by GP naming `input_missing` and the MT path (row 34c)."""
    _live("C-STAGE-34", tmp_path, only=N34_GM)


def test_c_stage_34_ring2_never_rehashes_an_evidence_file(tmp_path):
    """@claim C-STAGE-34 a screenshot of run 1 rewritten in place changes no verdict: ring 2 still exits 0 with the line
    of row 35a (row 34l)."""
    _live("C-STAGE-34", tmp_path, only=N34_EVIDENCE)


def test_c_stage_35_ring2_counts_add_up_and_each_miss_gets_one_finding_line(tmp_path):
    """@claim C-STAGE-35 the first line reads `qa: ring=2 checks=<n> pass=<p> fail=<f> blocked=0 sha=<short(FH)>
    false_positive=<fp>` over the latest MT line per id, one finding line per false positive and per owner fail, exit 0
    iff p = n (rows 35a-35f)."""
    _live("C-STAGE-35", tmp_path, only=N35_DIRECT)


def test_c_stage_35_through_gm_the_row_holds_cf_bj_and_mt_and_no_model(tmp_path):
    """@claim C-STAGE-35 through GM ring 2 adds one mike-test row: status pass iff exit 0, inputs exactly CF, BJ and MT with
    their sha256 now, model null (rows 35a, 35b and 35c)."""
    _live("C-STAGE-35", tmp_path, only=N35_GM)


# <<GUARDS: the tests below read the claims doc and run this file's own oracles, steps and acts; all offline>>


# ---------------------------------------------------------------------------------------------------------
# The offline half over the STORED fixtures (fixtures/known-bad/<claim id>.qa-ring2.json): the verdict says NO on every
# modelled mutant, every doc mutant has a stored sample, a verdict that accepts everything reads red, a patch that hits
# nothing reads as an error, the stored file equals the scenario, no machine path, every sample patch reads red.
# ---------------------------------------------------------------------------------------------------------
(test_verdict_says_no_on_every_stored_mutant, test_every_doc_mutant_has_a_stored_sample,
 test_a_verdict_that_accepts_everything_reads_red, test_a_patch_that_hits_nothing_reads_as_an_error,
 test_stored_fixture_equals_the_scenario, test_no_machine_path_in_a_fixture,
 test_every_sample_patch_reads_red) = P.offline_tests(SCEN, LANE)

SAMPLE_PATCHES = P.sample_patches(SCEN)

if __name__ == "__main__":
    P.lane_main(LANE, SCEN)
