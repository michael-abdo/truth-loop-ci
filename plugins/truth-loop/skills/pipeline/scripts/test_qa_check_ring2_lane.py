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

The guards sit between the two halves and read GREEN today as well. They keep what this file takes from the claims doc
equal to what the doc says (rows, lines, commands, mutant names); they run the file's own oracles, steps and acts on
worlds the real ledger tool wrote and on recorded stand-ins for QC, QO and GM; they show which rows each live test
starts, that a tree with a tool missing reads red with the name of that script, that no check skips and that every test
cites its claims; and they let a canned one-line stand-in for QC carry the live path of one row to a clean verdict on
the doc's line and to a red one on each slip. A slip in this file's own code reads red there, instead of showing up as
a false red once the tools exist.

Run:   nice -n 19 python3 -m pytest -q test_qa_check_ring2_lane.py -p no:cacheprovider --basetemp=<dir>
Regen: python3 test_qa_check_ring2_lane.py --regen
"""
import ast
import collections
import inspect
import json
import os
import re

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
    (exit, first line, finding lines). A later line of an id replaces an earlier one. A line whose finding is
    false_positive counts as a false positive whatever its answer, so it never counts as a pass."""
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
        if d.get("finding") == "false_positive":
            fp += 1
            lines.append("false_positive " + cid)
        elif d["answer"] == "pass" and ("finding" not in d or (isinstance(d["finding"], str) and d["finding"] == "")):
            p += 1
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


def st_hpr_part(w, *keys):
    """A staging pass row written by hand over only the named inputs (CF, BJ, RJ, EJ): R-STAGE-22 makes a row that
    does not hold all four stored input hashes stale."""
    files = {"CF": w.CF, "BJ": w.BJ, "RJ": w.RJ, "EJ": w.EJ}
    _lg_gate(w, "staging", "pass", [files[k] for k in keys])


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


XSTEPS = {"g1": st_g1, "hpr": st_hpr, "hpr_part": st_hpr_part, "gm_ok": st_gm_ok, "gs_ok": st_gs_ok, "gs_fail": st_gs_fail, "b2": st_b2,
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
        # R-STAGE-09 reads "the latest `staging` row", whatever its status: a fail row on a changed file is the latest row
        # and its hash differs from the mike-test row's. A reader that skips fail rows would answer from the older pass row.
        P.RF("13b2-differ-on-a-fail-row", act,
             {"exit": 1, "first_re": DIFF13_RE, "first_sample": DIFF13_SAMPLE, "findings_none": True,
              "unchanged": True, "fields": {"stdout_equals_ledger": True}},
             setup=keep + [["cf", REWORD], ["driver", "one-expect-fail"], ["gs_fail"]], snap=SNAP13, mut=[
                 ("fail-rows-skipped", dict(no_ledger, rc=0, out=OK13)),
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
ORA_G = (1, L35D, ["false_positive QA-ACME-03"])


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
    # R-STAGE-22 (and R-STAGE-23: "the same test as prepare"): a staging row that holds fewer than the four stored
    # inputs reads stale, so ring 2 refuses `staging_not_green` however its status and the hashes it does hold read.
    for name, keys in (("34a3-hand-row-over-cf-alone", ["CF"]), ("34a4-hand-row-over-three-of-four", ["CF", "BJ", "RJ"])):
        rows.append(P.R(name, ["qc"] + RING2, {"exit": 2, "first": snv}, setup=BASE + [["hpr_part"] + keys],
                        mut=[("staging-test-skips-the-four-input-count", _ran(L35A))]))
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


H35 = [("35h1-finding-false", False), ("35h2-finding-zero", 0), ("35h3-finding-empty-list", []),
       ("35h4-finding-empty-object", {}), ("35h5-finding-null", None)]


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
        # 35g2, 35g3 (R-STAGE-23: exit 0 only when every latest line answers `pass` with no finding): a pass line with
        # any other finding, and a line whose answer is not the word `pass`, never reach exit 0. The spec names no
        # output line for either, so only the exit and the absence of the all-pass line are pinned.
        P.R("35g2-pass-with-other-finding", ["qc"] + RING2, {"exit_nonzero": True, "no_text": L35A},
            setup=g1p + [_pk("QA-ACME-01"), _pk("QA-ACME-02"), ["hl", "QA-ACME-03", "pass", "", "x"]],
            mut=[("pass-with-any-finding-counted-as-pass", _ran(L35A))]),
        P.R("35g3-answer-ok-is-no-pass", ["qc"] + RING2, {"exit_nonzero": True, "no_text": L35A},
            setup=g1p + [_pk("QA-ACME-01"), _pk("QA-ACME-02"), ["hl", "QA-ACME-03", "ok", "", ""]],
            mut=[("answer-ok-counted-as-pass", _ran(L35A))]),
        # 35g: a pass line that carries a false_positive finding is a false positive, never a pass
        P.RF("35g-pass-with-finding", ["ring2s"] + RING2, _x2(1, L35D, ["false_positive QA-ACME-03"]), setup=g1p + [
            _pk("QA-ACME-01"), _pk("QA-ACME-02"), ["hl", "QA-ACME-03", "pass", "", "false_positive"]], mut=[
                ("pass-with-finding-counted-as-pass", ob2(0, L35A + nl, ORA_G))]),
    ]
    # 35h: a pass line whose finding is a falsy-looking JSON value is still a finding (the Predicate: "the key absent or the
    # string `""`; any other value, whatever its JSON type, is a finding"), so it reads as an owner fail, never a pass.
    # Sub-cases (i)-(iv) are the doc's; (v) `null` follows from the same sentence (null is a value, not an absent key).
    for nm, val in H35:
        set_h = g1p + [_pk("QA-ACME-01"), _pk("QA-ACME-02"), ["hl", "QA-ACME-03", "pass", "", val]]
        rows.append(P.RF(nm, ["ring2s"] + RING2, _x2(1, L35C, ["owner_fail QA-ACME-03"]), setup=set_h, mut=[
            ("finding-read-by-truthiness", ob2(0, L35A + nl, ORA_C))]))
        rows.append(P.RF(nm + "-gm", ["gm35"], _gx(1, L35C), setup=set_h, mut=[
            ("finding-read-by-truthiness",
             {"rc": 0, "gp": {"ok": True, "status": "pass", "exit": 0, "checker.exit": 0},
              "row": {"status": "pass", "model": None, "report": L35A + nl}})]))
    return P.scen("C-STAGE-35", LANE, ["stop-at-first-fail", "owner-fail-beside-false-positive", "fp-counted-inside-fail",
                                       "earliest-line-per-id", "sha-from-another-file-or-whole-hash",
                                       "rj-among-inputs-or-model-passed", "blocked-counts-anything",
                                       "pass-with-finding-counted-as-pass", "finding-read-by-truthiness",
                                       "pass-with-any-finding-counted-as-pass"], rows)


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


N34_THIN = _names("C-STAGE-34", lambda r: r["name"].startswith(("34a3-", "34a4-")))
N34_DIRECT = _names("C-STAGE-34", lambda r: r["act"][0] == "qc" and r["name"] not in N34_THIN)
N34_GM = _names("C-STAGE-34", lambda r: r["act"][0] in ("gm", "gmx"))
N34_EVIDENCE = _names("C-STAGE-34", lambda r: r["name"].startswith("34l"))
N35_DIRECT = _names("C-STAGE-35", lambda r: r["act"][0] == "ring2s" and r["name"][2] != "h")
N35_GM = _names("C-STAGE-35", lambda r: r["act"][0] == "gm35" and r["name"][2] != "h")
N35_H_DIRECT = _names("C-STAGE-35", lambda r: r["act"][0] == "ring2s" and r["name"][2] == "h")
N35_H_GM = _names("C-STAGE-35", lambda r: r["act"][0] == "gm35" and r["name"][2] == "h")
N35_NONPASS = _names("C-STAGE-35", lambda r: r["act"][0] == "qc")


def test_c_stage_13_same_set_compares_the_cf_hash_of_the_latest_rows_and_writes_nothing(tmp_path):
    """@claim C-STAGE-13 `--same-set` answers `same-set ok sha=<short>` (0), `same-set differ staging_row=<id> sha=<short>
    mike_test_row=<id> sha=<short>` (1) or `no_row <stage>` (2) from the latest rows of slug acme in a replayed copy of the
    ledger, and REPO and TMPDIR stay as they were (rows 13a, 13b, 13c, 13d, 13e)."""
    _live("C-STAGE-13", tmp_path)


def test_c_stage_34_ring2_refuses_in_the_order_of_k34_with_one_line(tmp_path):
    """@claim C-STAGE-34 ring 2 exits 2 and prints `no_verdict <code>` (+ the first id in CF order for check_hash,
    stale_picks and missing_pick) for the first of K34 that holds (rows 34a-34j and 34m)."""
    _live("C-STAGE-34", tmp_path, only=N34_DIRECT)


def test_c_stage_34_ring2_refuses_a_hand_made_staging_row_with_fewer_than_four_inputs(tmp_path):
    """@claim C-STAGE-34 a staging pass row that holds CF alone, or three of the four inputs, is stale:
    ring 2 exits 2 and prints `no_verdict staging_not_green` (rows 34a3 and 34a4; R-STAGE-22 and R-STAGE-23)."""
    _live("C-STAGE-34", tmp_path, only=N34_THIN)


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


def test_c_stage_35_a_pass_line_with_another_finding_or_an_answer_that_is_not_pass_never_exits_zero(tmp_path):
    """@claim C-STAGE-35 exit 0 only when every latest line answers `pass` with no finding (R-STAGE-23): a `pass` line with
    finding `x` and a line that answers `ok` both exit non-zero and print no all-pass line (rows 35g2 and 35g3)."""
    _live("C-STAGE-35", tmp_path, only=N35_NONPASS)


def test_c_stage_35_through_gm_the_row_holds_cf_bj_and_mt_and_no_model(tmp_path):
    """@claim C-STAGE-35 through GM ring 2 adds one mike-test row: status pass iff exit 0, inputs exactly CF, BJ and MT with
    their sha256 now, model null (rows 35a, 35b and 35c)."""
    _live("C-STAGE-35", tmp_path, only=N35_GM)


def test_c_stage_35_a_pass_line_with_a_falsy_looking_finding_is_an_owner_fail_never_a_pass(tmp_path):
    """@claim C-STAGE-35 the finding is tested by value: a `pass` line whose `finding` is JSON `false`, `0`, `[]`, `{}` or
    `null` carries a finding (the Predicate: the key absent or the string `""`; any other value, whatever its JSON type,
    is a finding), so ring 2 prints exactly `owner_fail QA-ACME-03`, `pass=2 fail=1 ... false_positive=0` and exits 1
    (rows 35h1-35h5)."""
    _live("C-STAGE-35", tmp_path, only=N35_H_DIRECT)


def test_c_stage_35_through_gm_a_falsy_looking_finding_adds_a_fail_row(tmp_path):
    """@claim C-STAGE-35 the same five rows through GM add one mike-test row with status fail, inputs exactly CF, BJ and MT,
    model null, and the first line of row 35c (rows 35h1-35h5)."""
    _live("C-STAGE-35", tmp_path, only=N35_H_GM)


# ---------------------------------------------------------------------------------------------------------
# Guards. What this file takes from the claims doc stays equal to what the doc says, and the file's own oracles, steps
# and acts run on worlds the real ledger tool wrote. All offline: they read GREEN today, and a slip in the lane's own
# code (a typo in a step name, an oracle that reads the wrong row) reads red here instead of showing up as a false red
# once the tools exist.
# ---------------------------------------------------------------------------------------------------------
def _doc():
    with open(K.CLAIMS_DOC, encoding="utf-8") as fp:
        return fp.read()


def _claim_text(claim):
    """The doc's section of one claim: from its `#### <id> ` heading up to the next heading of that level."""
    text = _doc()
    i = text.index("\n#### %s " % claim) + 1
    j = text.find("\n#### ", i)
    return text[i:j if j >= 0 else len(text)]


def _doc_row(claim, letter):
    """The doc's bullet of one Check row (`- 34a ...`)."""
    pre = "- %s%s " % (claim[-2:], letter)
    for ln in _claim_text(claim).split("\n"):
        if ln.startswith(pre):
            return ln
    raise AssertionError("claims doc: %s has no row %s%s" % (claim, claim[-2:], letter))


def _doc_line(prefix):
    for ln in _doc().split("\n"):
        if ln.startswith(prefix):
            return ln
    raise AssertionError("claims doc: no line starts with %r" % prefix)


def _rows(claim):
    return SCEN[claim]["rows"]


def _row(claim, name):
    return next(r for r in _rows(claim) if r["name"] == name)


def _kinds(row):
    return [st[0] for st in row["setup"]]


DOC_ROWS = {"C-STAGE-13": "abcde", "C-STAGE-34": "abcdefghijklm", "C-STAGE-35": "abcdefgh"}
DELTA = "Δ"       # the doc writes the row count as Δ(mike-test)


def test_the_rows_of_the_doc_and_the_rows_of_this_file_match_letter_for_letter():
    """@claim C-STAGE-13 @claim C-STAGE-34 @claim C-STAGE-35 the doc's Check lists rows 13a-13e, 34a-34m and 35a-35h; every
    letter has a stored row (13d lives as the REPO and TMPDIR snapshot on every row of 13), every stored row names a
    letter of the doc, and no row name repeats (two rows with one name would share one world folder)."""
    for claim, letters in DOC_ROWS.items():
        doc = "".join(re.findall(r"^- %s([a-z]) " % claim[-2:], _claim_text(claim), re.M))
        assert doc == letters, "%s: the doc lists rows %r, this file expects %r" % (claim, doc, letters)
        have = "".join(sorted({r["name"][2] for r in _rows(claim)}))
        want = letters.replace("d", "") if claim == "C-STAGE-13" else letters
        assert have == want, "%s: stored rows cover %r, the doc lists %r" % (claim, have, want)
        names = [r["name"] for r in _rows(claim)]
        assert len(names) == len(set(names)), "%s: a row name repeats" % claim
        assert all(n.startswith(claim[-2:]) for n in names), claim


def test_the_red_today_pairs_of_the_doc_have_rows():
    """@claim C-STAGE-13 @claim C-STAGE-34 @claim C-STAGE-35 the doc names 13a, 34i and 35a as the red-today pair of its claim;
    each has a stored row that runs a live act."""
    for claim, letter in (("C-STAGE-13", "13a"), ("C-STAGE-34", "34i"), ("C-STAGE-35", "35a")):
        assert "Red-today pair: %s." % letter in _claim_text(claim), claim
        assert [r for r in _rows(claim) if r["name"].startswith(letter) and r["act"][0] != "gp"], claim


DOC_MUTANTS = {
    "C-STAGE-13": {"the oldest row read": "oldest-row-read", "the rows' input_hash compared": "input-hash-compared",
                   "the slug ignored": "slug-ignored", "the replay run in place under REPO": "replay-in-place-under-repo",
                   "the temp folder left in TMPDIR": "temp-folder-left-in-tmpdir"},
    "C-STAGE-34": {"R-STAGE-08's tests before the staging test": "file-tests-before-staging-test",
                   "the staging test on the row's status alone": "staging-test-on-row-status-alone",
                   "a missing id read as `id_set`": "missing-id-read-as-id-set",
                   "stale_picks skipped": "stale-picks-skipped", "only present lines checked": "only-present-lines-checked",
                   "ids sorted": "ids-sorted", "every evidence file re-hashed": "evidence-files-rehashed"},
    "C-STAGE-35": {"a stop at the first fail": "stop-at-first-fail",
                   "`owner_fail` beside `false_positive`": "owner-fail-beside-false-positive",
                   "fp counted inside fail": "fp-counted-inside-fail", "the earliest line per id": "earliest-line-per-id",
                   "sha from another file or the whole hash": "sha-from-another-file-or-whole-hash",
                   "RJ among the inputs or `--model` passed": "rj-among-inputs-or-model-passed",
                   "`blocked=` counting anything": "blocked-counts-anything",
                   "a pass line with a `finding=false_positive` counted as a pass": "pass-with-finding-counted-as-pass",
                   "finding-read-by-truthiness": "finding-read-by-truthiness",
                   "pass-with-any-finding-counted-as-pass": "pass-with-any-finding-counted-as-pass"},
}


def _doc_mutant_phrases(claim):
    """The items of the B_f paragraph's `Mutants:` list, each without its trailing `(row ...)` note."""
    line = next(ln for ln in _claim_text(claim).split("\n") if ln.startswith("**B_f.**"))
    tail = line.partition("Mutants: ")[2]
    assert tail, "%s: no `Mutants:` list in the B_f paragraph" % claim
    items, depth, cur = [], 0, ""
    for i, ch in enumerate(tail.rstrip(".")):    # split on "; " at paren depth 0 only (a clause may hold "; " inside its note)
        depth += (ch == "(") - (ch == ")")
        if ch == ";" and depth == 0 and tail[i + 1:i + 2] == " ":
            items.append(cur)
            cur = ""
        else:
            cur += ch
    items.append(cur)
    return [re.sub(r"\s*\(.*\)$", "", item.strip()) for item in items]


def test_every_mutant_the_doc_names_has_one_lane_name_in_the_docs_order():
    """@claim C-STAGE-13 @claim C-STAGE-34 @claim C-STAGE-35 the B_f paragraphs list 5, 7 and 10 mutants; the lane's list holds one
    name for each, in the doc's order (the offline test then demands a stored bad observation for every name)."""
    for claim, table in DOC_MUTANTS.items():
        phrases = _doc_mutant_phrases(claim)
        assert phrases == list(table), "%s: the doc's mutants read %r" % (claim, phrases)
        assert list(table.values()) == SCEN[claim]["mutants"], claim
    assert [len(DOC_MUTANTS[c]) for c in sorted(DOC_MUTANTS)] == [5, 7, 10]


def test_the_commands_of_this_file_stand_in_the_doc():
    """@claim C-STAGE-13 @claim C-STAGE-34 @claim C-STAGE-35 B1, B2, HPR, RING2 and the `--same-set` call are the argv the doc
    names for the setups and acts of these rows."""
    assert "`QC --repo REPO %s`" % " ".join(B1_ARGS) in _doc_line("B1 = `QC --repo REPO")
    b2 = S + ["--build", "--commit", "1234567", "--adapters", ADP]
    assert "`QC --repo REPO %s`" % " ".join(b2) in _doc_line("- B2 = ")
    assert "with BR mode other" in _doc_line("- B2 = ")
    assert _doc_line("RING2 = ").startswith("RING2 = `QC --repo REPO %s`" % " ".join(RING2))
    hpr = "`LG --repo REPO --slug acme gate --stage staging --checker %s --status pass --input CF --input BJ --input RJ --input EJ`"
    assert hpr % QCS in _doc_line("- HPR = ")
    assert "`QC --repo REPO %s`" % " ".join(SAME) in _claim_text("C-STAGE-13")


def test_the_lines_and_rows_of_claim_13_stand_in_the_doc():
    """@claim C-STAGE-13 the ok, differ and no_row lines, the reword and the widget rows this file pins are the doc's literals,
    and every row stores the line the doc names for it."""
    t = _claim_text("C-STAGE-13")
    for lit in ("same-set ok sha=<short>", "same-set differ staging_row=<id> sha=<short> mike_test_row=<id> sha=<short>",
                "`no_row <stage>`", "(staging is checked first, so `staging` when neither row exists)", "A failed replay → exit 2 and a line starting `no_row`"):
        assert lit in t, lit
    a, b, c, e = (_doc_row("C-STAGE-13", x) for x in "abce")
    assert "G1, PREP, P3, GM (one mike-test row, status pass)" in a and "`same-set ok sha=%s`" % SHORT_FH in a
    assert "sha=%s mike_test_row=<m> sha=%s" % (SHORT_FH_REWORD, SHORT_FH) in b
    assert "the reword, the fake driver in mode all-ran and GS (a pass row on the new CF)" in b
    assert "`no_row mike-test`" in c and "`no_row staging`" in c and "`not json`" in c and "stdout starts `no_row`" in c
    assert "`--input src/widget.txt`" in e and "slug `widget`" in e and "`same-set ok sha=%s`" % SHORT_FH in e
    exp = {r["name"]: r["exp"] for r in _rows("C-STAGE-13")}
    assert exp["13a-ok"]["exit"] == 0 and exp["13a-ok"]["stdout"] == OK13 == exp["13e-other-slug-rows-last"]["stdout"]
    assert exp["13b-differ"]["exit"] == 1 and exp["13b-differ"]["first_re"] == DIFF13_RE
    assert re.fullmatch(DIFF13_RE, DIFF13_SAMPLE) and DIFF13_SAMPLE.count("sha=") == 2
    assert (exp["13c1-no-mike-test-row"]["exit"], exp["13c1-no-mike-test-row"]["stdout"]) == (2, "no_row mike-test\n")
    assert (exp["13c2-no-staging-row"]["exit"], exp["13c2-no-staging-row"]["stdout"]) == (2, "no_row staging\n")
    assert (exp["13c3-replay-fails"]["exit"], exp["13c3-replay-fails"]["first_prefix"]) == (2, "no_row")
    assert _kinds(_row("C-STAGE-13", "13a-ok")) == ["g1", "p3", "gm_ok"]
    assert _kinds(_row("C-STAGE-13", "13b-differ")) == ["g1", "p3", "gm_ok", "cf", "driver", "gs_ok"]
    assert _row("C-STAGE-13", "13b-differ")["setup"][3] == ["cf", REWORD]
    assert _kinds(_row("C-STAGE-13", "13c1-no-mike-test-row")) == ["g1"]
    assert _kinds(_row("C-STAGE-13", "13c2-no-staging-row")) == []
    assert _kinds(_row("C-STAGE-13", "13c3-replay-fails")) == ["g1", "p3", "gm_ok", "ledger_junk"]
    assert _kinds(_row("C-STAGE-13", "13e-other-slug-rows-last")) == ["g1", "p3", "gm_ok", "widget_rows"]


def test_row_13d_the_repo_and_tmpdir_snapshots_ride_on_every_row_of_claim_13():
    """@claim C-STAGE-13 `--same-set` leaves REPO and TMPDIR as they were: every stored row of 13 snapshots both folders and
    expects them unchanged (row 13d; the replay in a temp folder outside REPO and its removal)."""
    d = _doc_row("C-STAGE-13", "d")
    assert "the REPO snapshot after equals the one before" in d and "TMPDIR holds the same entries after exit" in d
    for r in _rows("C-STAGE-13"):
        assert r["snap"] == ["repo", "tmp"], r["name"]
        assert r["exp"].get("unchanged") is True, r["name"]


def test_the_refusal_lines_of_claim_34_stand_in_their_doc_rows():
    """@claim C-STAGE-34 K34 reads as the doc says; every direct row pins exit 2 and the one `no_verdict` line its doc row names
    (the id after the code only for check_hash, stale_picks and missing_pick), and all six codes occur."""
    assert "K34 = [%s]" % ", ".join(K34) in _claim_text("C-STAGE-34")
    seen = set()
    for r in _rows("C-STAGE-34"):
        if r["act"][0] != "qc":
            continue
        first = r["exp"]["first"]
        assert r["exp"]["exit"] == 2 and first.startswith("no_verdict "), r["name"]
        code = first[len("no_verdict "):].split(" ")
        assert code[0] in K34 and len(code) == (2 if code[0] in K34[3:] else 1), r["name"]
        assert " ".join(code) in _doc_row("C-STAGE-34", r["name"][2]), r["name"]
        seen.add(code[0])
    assert seen == set(K34)


def test_the_setups_of_claim_34_follow_their_doc_rows():
    """@claim C-STAGE-34 each row's setup steps follow its doc row: the sequence of step kinds and a phrase of the doc row for
    every row whose setup is more than G1, PREP and P3."""
    s = "C-STAGE-34"
    cases = [("a", "34a1-rj-byte", "one byte appended to RJ", ["g1", "p3", "rj_byte"]),
             ("a", "34a2-reword", "the reword instead", ["g1", "p3", "cf"]),
             ("a", "34a2-reword", "(file_hash and check_hash also hold)", ["g1", "p3", "cf"]),
             ("b", "34b-staging-fail-row", "the fake driver one-expect-fail, then GS (a fail row)",
              ["g1", "p3", "driver", "gs_fail"]),
             ("c", "34c1-no-staging-row", "B1 only (no staging row), MT = HL lines for the three ids, each pass",
              ["build", "hl3"]),
             ("c", "34c2-no-mike-test-file", "B1 only with no MT, through GM", ["build"]),
             ("d", "34d-blocked-line", "HP(blocked-02)", ["g1", "p3", "build", "driver", "hpr"]),
             ("e", "34e-new-check-file", "the reword, then B1, the fake driver all-ran and GS (a pass row on the new CF)",
              ["g1", "p3", "cf", "build", "driver", "gs_ok"]),
             ("f", "34f-check-hash-zeros", "MT line 2's check_sha256 replaced by 64 zeros", ["g1", "p3", "mt_zero_check2"]),
             ("g", "34g-id-outside-cf", "a fourth line = HL(QA-ACME-01, pass, \"\", \"\") with its id set to `QA-ACME-99`",
              ["g1", "p3", "hl99"]),
             ("h", "34h-stale-picks", "B2, the fake driver all-ran and GS (a pass row on build `1234567`)",
              ["g1", "p3", "b2", "driver", "gs_ok"]),
             ("j", "34j2-file-hash-before-id-set", "34e plus 34g's line", ["g1", "p3", "cf", "build", "driver", "gs_ok", "hl99"]),
             ("j", "34j3-id-set-before-check-hash", "34g plus 34f's edit", ["g1", "p3", "hl99", "mt_zero_check2"]),
             ("j", "34j4-check-hash-before-stale-picks", "34h plus 34f's edit",
              ["g1", "p3", "b2", "driver", "gs_ok", "mt_zero_check2"]),
             ("j", "34j5-stale-picks-before-missing-pick", "34h with MT's line 3 removed",
              ["g1", "p3", "b2", "driver", "gs_ok", "mt_drop3"]),
             ("l", "34l-evidence-file-rewritten", "`RUN(1)/QA-ACME-02.png` rewritten in place as `x` plus LF",
              ["g1", "p3", "png_x"]),
             ("m", "34m-cf-order-not-sorted", "CF = CHECKS_A with the QA-ACME-02 table moved first",
              ["g1", "prep", "pick"])]
    for letter, name, phrase, kinds in cases:
        assert phrase in _doc_row(s, letter), "%s: the doc row has no %r" % (name, phrase)
        assert _kinds(_row(s, name)) == kinds, name
    assert _doc_row(s, "d").count("a line reads blocked") == 1
    assert _row(s, "34a2-reword")["setup"][2] == ["cf", REWORD]
    assert _row(s, "34e-new-check-file")["setup"][2] == ["cf", REWORD]
    assert _row(s, "34d-blocked-line")["setup"][3] == ["driver", "blocked-02"]
    assert _row(s, "34b-staging-fail-row")["setup"][2] == ["driver", "one-expect-fail"]
    assert _row(s, "34m-cf-order-not-sorted")["setup"][2] == ["pick", "QA-ACME-03", "pass"]
    assert _row(s, "34m-cf-order-not-sorted")["world"] == {"checks": {"blocks": [2, 1, 3]}}
    assert "(CF order, not sorted order)" in _doc_row(s, "m") and "`no_verdict missing_pick QA-ACME-02`" in _doc_row(s, "m")


def test_row_34i_each_picks_case_matches_its_segment_of_the_doc_row():
    """@claim C-STAGE-34 row 34i: PICK 01 and 02, PICK 02 and 03, PICK 02 alone and an empty MT file, each from G1 and PREP; the
    doc row's four segments name the picks and the first missing id, and each stored row says the same."""
    segs = _doc_row("C-STAGE-34", "i").split("; ")
    rows = [r for r in _rows("C-STAGE-34") if r["name"].startswith("34i")]
    assert len(segs) == 4 == len(rows) and "from G1 and PREP" in segs[0]
    for seg, r in zip(segs, rows):
        assert r["setup"][:2] == [["g1"], ["prep"]], r["name"]
        picks = ["PICK(%s, %s)" % (s[1], s[2]) for s in r["setup"] if s[0] == "pick"]
        if picks:
            phrase = " and ".join(picks) + (" alone" if len(picks) == 1 else "")
        else:
            assert r["setup"][2:] == [["mt_empty"]], r["name"]
            phrase = "MT an empty file"
        assert phrase in seg, (r["name"], phrase, seg)
        assert r["exp"]["first"].split(" ", 1)[1] in seg, r["name"]


def test_row_34k_through_gm_each_refusal_adds_one_fail_row_and_row_34c_names_the_missing_file():
    """@claim C-STAGE-34 row 34k: GM on rows 34a, 34b, 34c (with MT) and 34d-34j gives exit 1, one new row, status fail and a
    report that opens with the direct call's line; row 34c: GM with no MT file is refused naming `input_missing` and
    the MT path, with no row."""
    s = "C-STAGE-34"
    k = _doc_row(s, "k")
    assert "exit 1, %s(mike-test) = 1, status fail, report first line equal to the direct call's" % DELTA in k
    direct = [r for r in _rows(s) if r["act"][0] == "qc" and not r["name"].startswith("34m") and r["name"] not in N34_THIN]
    twins = [r for r in _rows(s) if r["name"].startswith("34k-")]
    assert len(direct) == len(twins) == 17
    for d, t in zip(direct, twins):
        assert t["name"] == "34k-" + d["name"][2:], (d["name"], t["name"])
        assert t["setup"] == d["setup"] and t["act"] == ["gmx"] and not t.get("world"), t["name"]
        e = t["exp"]
        assert (e["exit"], e["delta"], e["row"], e["report_first"]) == (1, 1, {"status": "fail"}, d["exp"]["first"]), t["name"]
        assert e["gp"] == {"ok": False, "status": "fail", "exit": 1, "checker.exit": 2}, t["name"]
        assert e["fields"] == {"direct_first_equals_report_first": True}, t["name"]
    c = _doc_row(s, "c")
    assert "GP refuses naming `input_missing` and `%s`, %s(mike-test) = 0" % (MT_REL, DELTA) in c
    e = _row(s, "34c2-no-mike-test-file")["exp"]
    assert (e["gp_error_prefix"], e["contains"], e["delta"], e["exit_nonzero"]) == ("input_missing", [MT_REL], 0, True)
    l = _doc_row(s, "l")
    assert "RING2 exits 0 with C-STAGE-" + "35a's first line" in l
    assert _row(s, "34l-evidence-file-rewritten")["exp"]["first"] == L35A and PNG2.endswith("run-1/QA-ACME-02.png")


def test_the_count_lines_and_rows_of_claim_35_stand_in_the_doc():
    """@claim C-STAGE-35 the first line, its five counts and the finding lines this file pins are the doc's literals, and every
    row stores the line the doc names for it."""
    s = "C-STAGE-35"
    t = _claim_text(s)
    tmpl = "qa: ring=2 checks=<n> pass=<p> fail=<f> blocked=0 sha=<short(FH)> false_positive=<fp>"
    assert "`%s`" % tmpl in t
    keys = ["ring", "checks", "pass", "fail", "blocked", "sha", "false_positive"]
    assert re.findall(r"(\w+)=", tmpl) == re.findall(r"(\w+)=", ring2_line(1, 1, 0, 0)) == keys
    assert re.findall(r"(\w+)=", FIRST_RE.pattern) == keys
    a, b, c, d, e = (_doc_row(s, x) for x in "abcde")
    for row, line in ((a, L35A), (b, L35B), (c, L35C)):
        assert "`%s`" % line in row
    assert "`false_positive QA-ACME-01` and `false_positive QA-ACME-02`" in b and "no `owner_fail`" in b and "exit 1" in b
    assert "`owner_fail QA-ACME-03`" in c and "exit 1" in c and "HL(QA-ACME-03, fail, `wrong count`, \"\")" in c
    assert "no finding lines" in a and "model null" in a and "inputs exactly CF, BJ and MT with their sha256 now" in a
    assert "`pass=2 fail=0` and `false_positive=1`" in d and "`--note x`" in d and "35a's first line" in d
    assert "checks=12 pass=12 fail=0 blocked=0 sha=<short of its sha256> false_positive=0" in e and "exit 0" in e
    assert L35E == "qa: ring=2 checks=12 pass=12 fail=0 blocked=0 sha=%s false_positive=0" % SHORT_12
    assert SHORT_12 != SHORT_FH and len(SHORT_12) == len(SHORT_FH) == 12
    ex = {r["name"]: r["exp"] for r in _rows(s)}
    assert ex["35a-direct"]["first"] == L35A == ex["35a-gm-row"]["report_first"]
    assert ex["35b-two-false-positives"]["first"] == L35B and ex["35b-gm-fail-row"]["report_first"] == L35B
    assert ex["35c-owner-fail"]["first"] == L35C and ex["35c-gm-fail-row"]["report_first"] == L35C
    assert ex["35d1-false-positive-then-pass"]["first"] == L35A
    assert ex["35d2-pass-then-false-positive"]["first"] == L35D == ring2_line(3, 2, 0, 1)
    assert ex["35e-twelve-checks"]["first"] == L35E and ex["35e-twelve-checks"]["exit"] == 0
    assert ex["35f-mixed-kinds"]["first"] == L35F
    assert ex["35b-two-false-positives"]["findings_exact"] == ["false_positive QA-ACME-01", "false_positive QA-ACME-02"]
    assert ex["35c-owner-fail"]["findings_exact"] == ["owner_fail QA-ACME-03"]
    assert [ex[n]["exit"] for n in ("35a-direct", "35b-two-false-positives", "35c-owner-fail", "35d1-false-positive-then-pass",
                                    "35d2-pass-then-false-positive", "35e-twelve-checks", "35f-mixed-kinds")] == [0, 1, 1, 0, 1, 0, 1]
    for n in ("35a-gm-row", "35b-gm-fail-row", "35c-gm-fail-row"):
        g = ex[n]
        st = "pass" if g["exit"] == 0 else "fail"
        assert g["delta"] == 1 and g["row"] == {"status": st, "model": None} and g["fields"] == {"inputs_exact": True}, n
        assert g["gp"]["status"] == st and g["gp"]["exit"] == g["exit"], n


def test_the_setups_of_claim_35_follow_their_doc_rows():
    """@claim C-STAGE-35 the picks each row makes are the picks its doc row names (35a-35f); every direct row pins the five
    fields of row 35f (counts add up, blocked 0, finding lines = f + fp, and the lines and exit of the second oracle)."""
    s = "C-STAGE-35"

    def picks(name):
        return ["PICK(%s, %s)" % (st[1], st[2]) + (" with `--note '%s'`" % st[3] if len(st) > 3 else "")
                for st in _row(s, name)["setup"] if st[0] == "pick"]

    b = _doc_row(s, "b")
    assert picks("35b-two-false-positives") == ["PICK(QA-ACME-01, fail) with `--note 'wrong total'`",
                                                 "PICK(QA-ACME-02, fail) with `--note 'wrong status'`", "PICK(QA-ACME-03, pass)"]
    assert ", ".join(picks("35b-two-false-positives")) in b
    c = _row(s, "35c-owner-fail")["setup"]
    assert [st[0] for st in c] == ["g1", "prep", "pick", "pick", "hl"] and c[4] == ["hl", "QA-ACME-03", "fail", "wrong count", ""]
    assert ", ".join(picks("35c-owner-fail")) in _doc_row(s, "c")
    d1 = _row(s, "35d1-false-positive-then-pass")["setup"]
    assert d1[:2] == [["g1"], ["prep"]] and d1[2:5] == [["pick", "QA-ACME-01", "pass"], ["pick", "QA-ACME-02", "fail", "wrong status"],
                                                        ["pick", "QA-ACME-03", "pass"]] and d1[5] == ["pick", "QA-ACME-02", "pass"]
    assert "FP, then PICK(QA-ACME-02, pass)" in _doc_row(s, "d")
    d2 = _row(s, "35d2-pass-then-false-positive")["setup"]
    assert d2 == BASE + [["pick", "QA-ACME-02", "fail", "x"]] and "P3, then PICK(QA-ACME-02, fail) with `--note x`" in _doc_row(s, "d")
    assert "FP = the setup of C-STAGE-24: G1, PREP, PICK(QA-ACME-01, pass), PICK(QA-ACME-02, fail) with `--note 'wrong status'`, PICK(QA-ACME-03, pass)" \
        in _doc_line("- FP = ")
    e = _row(s, "35e-twelve-checks")
    assert _kinds(e) == ["g1", "prep", "picks12"] and e["world"] == {"checks": K.checks_12_text()}
    assert "CF = CHECKS_12: G1, PREP, then PICK pass for each of the twelve ids" in _doc_row(s, "e")
    assert _kinds(_row(s, "35a-gm-row")) == ["g1", "p3"] == _kinds(_row(s, "35a-direct"))
    assert "35a P3, then GM" in _doc_row(s, "a")
    f = _row(s, "35f-mixed-kinds")
    assert "every row: the first line's p + f + fp = n with blocked = 0, and the count of finding lines equals f + fp" in _doc_row(s, "f")
    for r in _rows(s):
        if r["act"][0] == "ring2s":
            assert r["exp"]["fields"] == F5, r["name"]
    assert f["exp"]["fields"] == F5


# ---------------------------------------------------------------------------------------------------------
# Guards, part 2: the lane's own oracles and its line maker run on worlds the real ledger tool wrote. No QC and no QO
# runs in them, so they read GREEN today. A slip in an oracle (the wrong row, the wrong slug, a count off by one) reads
# red here instead of passing for a red or a green of the tools once they exist.
# ---------------------------------------------------------------------------------------------------------
def _mini(tmp_path, name, **kw):
    """A fresh world whose BJ, RJ, EJ and MT came by hand: what GS and GM read, without a run of QC or QO."""
    w = K.make_world(str(tmp_path / name), **kw)
    w.write(w.BJ, K.bj_bytes())
    w.write(w.RJ, b"{}\n")
    w.write(w.EJ, b"{}\n")
    w.write(w.MT, b"")
    return w


def _mtr(w):
    """A mike-test row (status pass) over CF, BJ and MT, written by the ledger tool: what GM leaves behind."""
    _lg_gate(w, "mike-test", "pass", [w.CF, w.BJ, w.MT])


def _reworded(w):
    w.write(w.CF, P.apply_ops(w.read(w.CF).decode("utf-8"), REWORD))


def _original(w):
    w.write(w.CF, K.checks_text())


def test_oracle_13_names_the_stage_without_a_row_and_ignores_rows_of_another_slug(tmp_path):
    """@claim C-STAGE-13 the second oracle of rows 13a-13e answers from the ledger lines alone: `no_row staging` while no staging
    row stands (also with a mike-test row alone), `no_row mike-test` with a staging row alone, `same-set ok` once both rows
    hold the same CF hash, rows of slug widget change nothing, and one line that is no JSON leaves it without an answer."""
    w = _mini(tmp_path, "seq")
    assert same_oracle(w) == (2, "no_row staging\n")
    st_hpr(w)
    assert same_oracle(w) == (2, "no_row mike-test\n")
    _mtr(w)
    assert same_oracle(w) == (0, OK13)
    st_widget_rows(w)
    assert same_oracle(w) == (0, OK13)
    st_ledger_junk(w)
    assert same_oracle(w) is None
    m = _mini(tmp_path, "mike-test-only")
    _mtr(m)
    assert same_oracle(m) == (2, "no_row staging\n")


def test_oracle_13_names_both_rows_and_both_hashes_when_the_sets_differ(tmp_path):
    """@claim C-STAGE-13 after the reword and a new staging row, the second oracle says `same-set differ` with the staging row
    first, the id of each row and the short CF hash of each, exit 1 (row 13b); the ids and hashes come from the ledger lines,
    and the stored fixture's sample line equals the line of the doc's own chain (rows 2, 3 and 4 of the ledger)."""
    w = _mini(tmp_path, "differ")
    st_hpr(w)
    _mtr(w)
    _reworded(w)
    st_hpr(w)
    s_id, m_id = w.ledger_rows("staging")[-1]["id"], w.ledger_rows("mike-test")[-1]["id"]
    line = "same-set differ staging_row=%d sha=%s mike_test_row=%d sha=%s\n" % (s_id, SHORT_FH_REWORD, m_id, SHORT_FH)
    assert same_oracle(w) == (1, line)
    assert re.fullmatch(DIFF13_RE + "\n", line)
    assert s_id > m_id
    assert line == DIFF13_SAMPLE + "\n"
    st_widget_rows(w)
    assert same_oracle(w) == (1, line)


def test_oracle_13_reads_the_row_with_the_highest_id_of_each_stage(tmp_path):
    """@claim C-STAGE-13 the latest row of a stage decides, by id: an older staging row over another CF, or an older mike-test
    row over another CF, changes nothing once a newer row of that stage holds the CF the other stage holds (rows 13a and
    13b); a staging row with no CF among its inputs leaves the oracle without an answer."""
    a = _mini(tmp_path, "old-staging-row")
    _reworded(a)
    st_hpr(a)
    _original(a)
    st_hpr(a)
    _mtr(a)
    assert same_oracle(a) == (0, OK13)
    b = _mini(tmp_path, "old-mike-test-row")
    st_hpr(b)
    _reworded(b)
    _mtr(b)
    _original(b)
    _mtr(b)
    assert same_oracle(b) == (0, OK13)
    c = _mini(tmp_path, "staging-row-without-cf")
    _lg_gate(c, "staging", "pass", [c.BJ, c.RJ, c.EJ])
    _mtr(c)
    assert same_oracle(c) is None


_FP = "false_positive"
_MT_CASES = [
    ("35a-three-pass", [("QA-ACME-01", "pass"), ("QA-ACME-02", "pass"), ("QA-ACME-03", "pass")], ORA_A),
    ("35b-two-false-positives", [("QA-ACME-01", "fail", "wrong total", _FP), ("QA-ACME-02", "fail", "wrong status", _FP),
                                 ("QA-ACME-03", "pass")], ORA_B),
    ("35c-owner-fail", [("QA-ACME-01", "pass"), ("QA-ACME-02", "pass"), ("QA-ACME-03", "fail", "wrong count", "")], ORA_C),
    ("35d1-false-positive-then-pass", [("QA-ACME-01", "pass"), ("QA-ACME-02", "fail", "wrong status", _FP),
                                       ("QA-ACME-03", "pass"), ("QA-ACME-02", "pass")], ORA_A),
    ("35d2-pass-then-false-positive", [("QA-ACME-01", "pass"), ("QA-ACME-02", "pass"), ("QA-ACME-03", "pass"),
                                       ("QA-ACME-02", "fail", "x", _FP)], ORA_D2),
    ("35f-mixed-kinds", [("QA-ACME-01", "pass"), ("QA-ACME-02", "fail", "x", _FP), ("QA-ACME-03", "fail", "", "")], ORA_F),
    ("35g-pass-with-finding", [("QA-ACME-01", "pass"), ("QA-ACME-02", "pass"), ("QA-ACME-03", "pass", "", _FP)], ORA_G),
] + [(nm, [("QA-ACME-01", "pass"), ("QA-ACME-02", "pass"), ("QA-ACME-03", "pass", "", val)], ORA_C) for nm, val in H35]


@pytest.mark.parametrize("name,lines,want", _MT_CASES, ids=[c[0] for c in _MT_CASES])
def test_the_mt_oracle_counts_the_latest_line_of_each_id(tmp_path, name, lines, want):
    """@claim C-STAGE-35 the second oracle of rows 35a-35f counts the latest MT line of each CF id as pass, owner fail (answer
    fail, no finding) or false positive (finding `false_positive`), lists the finding lines in CF order and answers exit 0
    iff every id passes; it says what the ORA_* tuples of the stored rows say."""
    w = _mini(tmp_path, name)
    for ln in lines:
        st_hl(w, *ln)
    assert mt_oracle(w) == want


def test_the_mt_oracle_counts_twelve_checks_and_hashes_that_file(tmp_path):
    """@claim C-STAGE-35 row 35e: with CHECKS_12 the oracle counts twelve ids and carries the short hash of that file, not FH."""
    w = _mini(tmp_path, "twelve", checks=K.checks_12_text())
    ids = list(K.ch_map(w.read(w.CF).decode("utf-8")))
    assert len(ids) == 12
    w.write(w.MT, "".join(json.dumps({"answer": "pass", "finding": "", "id": cid}) + "\n" for cid in ids))
    assert mt_oracle(w) == ORA_E
    assert SHORT_12 == K.short(K.sha(w.read(w.CF))) != SHORT_FH


def test_the_mt_oracle_follows_the_cf_on_disk_and_cannot_answer_without_a_line_for_every_id(tmp_path):
    """@claim C-STAGE-35 the hash in the oracle's line comes from the CF now on disk (after the reword: the doc's FH after the
    reword); an id with no MT line leaves the oracle with no answer (a KeyError, which the act turns into `no oracle`), so a
    row whose ring 2 must refuse never reads green by comparing with an invented count."""
    w = _mini(tmp_path, "reworded")
    for cid in IDS3:
        st_hl(w, cid, "pass")
    assert mt_oracle(w) == ORA_A
    _reworded(w)
    assert mt_oracle(w) == (0, ring2_line(3, 3, 0, 0, SHORT_FH_REWORD), [])
    st_mt_drop3(w)
    with pytest.raises(KeyError):
        mt_oracle(w)
    st_mt_empty(w)
    with pytest.raises(KeyError):
        mt_oracle(w)


_OUT_F = "\n".join([L35F, "false_positive QA-ACME-02", "owner_fail QA-ACME-03"]) + "\n"
_FIELD_CASES = [
    # (name, stdout, exit, oracle, the fields that must read False; every other field reads True)
    ("right-output", _OUT_F, 1, ORA_F, ()),
    ("findings-in-another-order", "\n".join([L35F, "owner_fail QA-ACME-03", "false_positive QA-ACME-02"]) + "\n", 1, ORA_F, ()),
    ("another-sha", _OUT_F.replace(SHORT_FH, SHORT_FH_REWORD), 1, ORA_F, ("first_equals_oracle",)),
    ("one-finding-line-dropped", "\n".join([L35F, "false_positive QA-ACME-02"]) + "\n", 1, ORA_F,
     ("findings_equal_oracle", "finding_count_ok")),
    ("one-finding-line-twice", "\n".join([L35F, "false_positive QA-ACME-02", "false_positive QA-ACME-02", "owner_fail QA-ACME-03"]) + "\n",
     1, ORA_F, ("findings_equal_oracle", "finding_count_ok")),
    ("another-exit", _OUT_F, 0, ORA_F, ("exit_equals_oracle",)),
    ("blocked-one", _OUT_F.replace("blocked=0", "blocked=1"), 1, ORA_F, ("first_equals_oracle", "sum_is_n")),
    ("counts-miss-n", _OUT_F.replace("checks=3", "checks=4"), 1, ORA_F, ("first_equals_oracle", "sum_is_n")),
    ("first-line-of-ring-1", _OUT_F.replace("ring=2", "ring=1"), 1, ORA_F,
     ("first_equals_oracle", "sum_is_n", "finding_count_ok")),
    ("no-oracle", _OUT_F, 1, None, ("first_equals_oracle", "findings_equal_oracle", "exit_equals_oracle")),
    ("empty-output", "", 1, ORA_F, ("first_equals_oracle", "findings_equal_oracle", "sum_is_n", "finding_count_ok")),
]


@pytest.mark.parametrize("name,out,rc,oracle,reads_false", _FIELD_CASES, ids=[c[0] for c in _FIELD_CASES])
def test_the_five_fields_of_ring_2_each_turn_false_for_their_own_slip(name, out, rc, oracle, reads_false):
    """@claim C-STAGE-35 row 35f's five fields: the first line, the finding lines (as a multiset) and the exit equal the second
    oracle's; p + f + fp = n with blocked 0; the finding lines are as many as f + fp. A run with one slip turns exactly the
    fields of that slip False, and a missing oracle turns the three fields that need it False."""
    assert ring2_fields(out, rc, oracle) == f5(**{k: False for k in reads_false})


def test_hl_line_makes_the_line_the_doc_defines(tmp_path):
    """@claim C-STAGE-34 @claim C-STAGE-35 `hl_line` writes one MT line as the doc's HL says: the ten keys of d in sorted order, canonical
    JSON plus one LF, the build id, CH(id), FH, DV of the adapters folder, session `s1`, 64 zeros for LH when no PREP ran
    (the LH of PREP when one did), and `over` replaces only the keys it names."""
    w = _mini(tmp_path, "hl")
    body = _doc_line("- HL(id, answer, note, finding)").split("where d = {", 1)[1].rsplit("}", 1)[0]
    keys = [piece.split(" ", 1)[0] for piece in body.split(", ")]
    assert len(keys) == 10 and keys == sorted(keys)
    assert "build_id `%s`" % K.BUILD_ID in body and "session `s1`" in body and "64 zeros" in body
    line = hl_line(w, "QA-ACME-02", "fail", "wrong status", "false_positive")
    d = json.loads(line)
    assert list(d) == keys
    assert line == json.dumps(d, sort_keys=True, separators=(",", ":")) + "\n" and line.count("\n") == 1
    assert d == {"answer": "fail", "build_id": K.BUILD_ID, "check_sha256": K.PIN["CH2"], "checks_file_sha256": K.PIN["FH"],
                 "driver_version": K.dv_of(w.adapters), "finding": "false_positive", "id": "QA-ACME-02",
                 "list_sha256": "0" * 64, "note": "wrong status", "session": "s1"}
    assert d["driver_version"] == K.PIN["DV"] and d["checks_file_sha256"] == K.fh(w.read(w.CF))
    assert d["check_sha256"] == K.ch_map(w.read(w.CF).decode("utf-8"))["QA-ACME-02"]
    w.lh = "ab" * 32
    assert json.loads(hl_line(w, "QA-ACME-01", "pass"))["list_sha256"] == w.lh
    over = json.loads(hl_line(w, "QA-ACME-01", "pass", over={"id": "QA-ACME-99"}))
    assert over == dict(json.loads(hl_line(w, "QA-ACME-01", "pass")), id="QA-ACME-99")
    assert _BASE_CHM == {"QA-ACME-01": K.PIN["CH1"], "QA-ACME-02": K.PIN["CH2"], "QA-ACME-03": K.PIN["CH3"]}


def test_the_reword_of_this_file_is_the_docs_reword_with_the_docs_hashes():
    """@claim C-STAGE-13 @claim C-STAGE-34 the reword that rows 13b, 34a, 34e and 34j use turns `says` into `reads` in QA-ACME-02 alone:
    the new CF hashes to the doc's FH after the reword, only CH(QA-ACME-02) changes (to the doc's value), and the doc
    holds both hashes and both phrases."""
    base = K.checks_text()
    new = P.apply_ops(base, REWORD)
    assert new == K.checks_text(reword=True) != base
    assert K.fh(base) == K.PIN["FH"] and K.fh(new) == K.PIN["FH_REWORD"]
    old, nw = K.ch_map(base), K.ch_map(new)
    assert nw["QA-ACME-01"] == old["QA-ACME-01"] == K.PIN["CH1"] and nw["QA-ACME-03"] == old["QA-ACME-03"] == K.PIN["CH3"]
    assert old["QA-ACME-02"] == K.PIN["CH2"] and nw["QA-ACME-02"] == K.PIN["CH2_REWORD"] != old["QA-ACME-02"]
    assert SHORT_FH == K.PIN["FH"][:12] and SHORT_FH_REWORD == K.PIN["FH_REWORD"][:12] != SHORT_FH
    doc = _doc()
    for h in (K.PIN["FH"], K.PIN["FH_REWORD"], K.PIN["CH2_REWORD"], K.PIN["CH2"]):
        assert h in doc, h
    assert "`%s` changed from `The status says Paid.` to `The status reads Paid.`" % "expect_text" in _doc_line("short(FH) = ")


# ---------------------------------------------------------------------------------------------------------
# Guards, part 3: every setup step of the lane runs against stand-ins at the tool boundary (a recorded call of QC, GS,
# GM or QO that leaves in the world what the real tool would and answers what the test says). So a slip in the glue
# (a wrong flag, a count off by one, a message that names the wrong step) reads red here, and a step that raises on a
# broken setup raises with the words the lane relies on. No QC and no QO runs: they read GREEN today.
# ---------------------------------------------------------------------------------------------------------
def _res(rc=0, out="", err=""):
    return K.Res(rc, out.encode("utf-8"), err.encode("utf-8"))


class Rec:
    """A stand-in for one tool call of a World (`w.qc`, `w.GS`, `w.GM`, `w.qo`). It records the arguments and the BR
    bytes on disk at the call, runs `on_call(w, *args)` (what the real tool would leave in the world), and answers the
    next of `results` (the last one again once they run out)."""

    def __init__(self, w, *results, on_call=None):
        self.w = w
        self.results = results or (_res(),)
        self.on_call = on_call
        self.calls, self.br = [], []

    def __call__(self, *args, **kw):
        self.calls.append(list(args))
        self.br.append(self.w.read(self.w.BR) if self.w.exists(self.w.BR) else None)
        if self.on_call is not None:
            self.on_call(self.w, *args)
        return self.results[min(len(self.calls), len(self.results)) - 1]


_GATE_INPUTS = {"staging": lambda w: [w.CF, w.BJ, w.RJ, w.EJ], "mike-test": lambda w: [w.CF, w.BJ, w.MT]}


def _gate_rows(stage, *statuses, report=None):
    """`on_call` of a stand-in for GS or GM: one gate row per status, written by the ledger tool over the inputs the
    doc names for that stage (what the real gate would add)."""
    def hook(w, *args):
        for st in statuses:
            _lg_gate(w, stage, st, _GATE_INPUTS[stage](w), report=report)
    return hook


def _doc_words(prefix, tool):
    """The words the doc writes after `<tool> --repo REPO` in the first backticked command of the line that starts with
    `prefix`."""
    words = _doc_line(prefix).split("`")[1].split()
    assert words[:3] == [tool, "--repo", "REPO"], words
    return words[3:]


def _g1_world(tmp_path, name, b1=None, gs_result=None, gs_rows=("pass",)):
    """A mini world with stand-ins for B1 (`w.qc`) and GS; `seen` records what stood on disk when GS ran."""
    w = _mini(tmp_path, name)
    seen = {}

    def at_gs(w, *args):
        seen["runs"] = K.run_numbers(w)
        seen["schema"] = json.loads(w.read(w.RJ).decode("utf-8"))["header"]["schema"]
        _gate_rows("staging", *gs_rows)(w)

    w.qc = Rec(w, b1 or _res())
    w.GS = Rec(w, gs_result or _res(), on_call=at_gs)
    return w, seen


def test_step_g1_runs_b1_then_the_all_ran_driver_then_gs_once(tmp_path):
    """@claim C-STAGE-13 @claim C-STAGE-34 @claim C-STAGE-35 G1, the first step of nearly every row, makes the green staging the doc
    names: B1 with BR mode ok and the doc's argv, the fake driver in mode all-ran (its run folder and an RJ with the
    results schema stand when GS runs), GS exactly once, and one staging row with status pass."""
    w, seen = _g1_world(tmp_path, "right")
    st_g1(w)
    assert w.qc.calls == [P.fill(_doc_words("B1 = `QC --repo REPO", "QC"), w)]
    assert w.qc.br == [K.BR_TEXT["ok"].encode("utf-8")]
    assert w.GS.calls == [[]]
    assert seen == {"runs": [1], "schema": "truth-qa-results/1"}
    assert [x["status"] for x in w.ledger_rows("staging")] == ["pass"]
    assert "a green staging: B1, the fake driver in mode all-ran, then GS" in _doc_line("| G1 |")


_G1_RED = [
    ("b1-exits-3", dict(b1=_res(3, "no")), "G1: B1 exited 3", False),
    ("gs-exits-1-with-a-fail-row", dict(gs_result=_res(1), gs_rows=("fail",)), "G1: GS exited 1", True),
    ("gs-exits-0-with-a-fail-row", dict(gs_rows=("fail",)), "G1: not one staging row with pass", True),
    ("gs-exits-0-and-writes-no-row", dict(gs_rows=()), "G1: not one staging row with pass", True),
    ("gs-exits-0-and-writes-two-pass-rows", dict(gs_rows=("pass", "pass")), "G1: not one staging row with pass", True),
]


@pytest.mark.parametrize("name,kw,msg,gs_runs", _G1_RED, ids=[c[0] for c in _G1_RED])
def test_step_g1_raises_where_its_green_staging_does_not_hold(tmp_path, name, kw, msg, gs_runs):
    """@claim C-STAGE-13 @claim C-STAGE-34 @claim C-STAGE-35 G1 never goes on past a staging that is not green: a B1 that exits non-zero stops
    it before GS runs; a GS that exits non-zero, adds a fail row, adds no row or adds two rows stops it with the words of the
    broken step (a setup that cannot run FAILS the row, never skips it)."""
    w, _seen = _g1_world(tmp_path, name, **kw)
    with pytest.raises(AssertionError, match=re.escape(msg)):
        st_g1(w)
    assert len(w.GS.calls) == (1 if gs_runs else 0)


def test_step_b2_runs_b1_with_commit_1234567_and_br_mode_other(tmp_path):
    """@claim C-STAGE-34 B2 (rows 34h and 34j4, 34j5) is the doc's B1 with commit `1234567` and BR mode other, run once; a B1 that exits
    non-zero stops the step with `B2 exited <rc>`."""
    w = _mini(tmp_path, "b2")
    w.qc = Rec(w)
    st_b2(w)
    assert w.qc.calls == [P.fill(_doc_words("- B2 = `QC --repo REPO", "QC"), w)]
    assert w.qc.calls[0][w.qc.calls[0].index("--commit") + 1] == "1234567"
    assert w.qc.br == [K.BR_TEXT["other"].encode("utf-8")]
    bad = _mini(tmp_path, "b2-exits-3")
    bad.qc = Rec(bad, _res(3, "no"))
    with pytest.raises(AssertionError, match="B2 exited 3"):
        st_b2(bad)


@pytest.mark.parametrize("step,status", [(st_gs_ok, "pass"), (st_gs_fail, "fail")], ids=["gs_ok", "gs_fail"])
def test_steps_gs_ok_and_gs_fail_demand_one_more_staging_row_of_their_status(tmp_path, step, status):
    """@claim C-STAGE-13 @claim C-STAGE-34 `gs_ok` and `gs_fail` (rows 13b, 34b, 34e, 34h ...) run GS once and demand exactly one MORE staging row,
    and that row with the wanted status: an older row of the same status does not stand in for it, no new row, two new
    rows and a row of the other status each raise."""
    other = "fail" if status == "pass" else "pass"
    right = _mini(tmp_path, "right")
    st_hpr(right)
    right.GS = Rec(right, _res(0 if status == "pass" else 1), on_call=_gate_rows("staging", status))
    step(right)
    assert right.GS.calls == [[]] and len(right.ledger_rows("staging")) == 2
    for name, rows, old in (("no-new-row", (), False), ("no-new-row-and-an-old-row-of-the-status", (), True),
                            ("two-new-rows", (status, status), False), ("the-other-status", (other,), False)):
        w = _mini(tmp_path, name)
        if old:
            _lg_gate(w, "staging", status, _GATE_INPUTS["staging"](w))
        w.GS = Rec(w, _res(), on_call=_gate_rows("staging", *rows))
        with pytest.raises(AssertionError, match="wanted one more staging row with status %s" % status):
            step(w)


def test_step_gm_ok_demands_exit_0_and_exactly_one_mike_test_row_with_pass(tmp_path):
    """@claim C-STAGE-13 the `gm_ok` step (row 13a: GM with one mike-test row, status pass) runs GM once; a GM that exits non-zero
    stops it with `GM exited <rc>`, and one that leaves no row, a fail row or two pass rows stops it with the words
    `not one mike-test row with pass`."""
    w = _mini(tmp_path, "right")
    w.GM = Rec(w, _res(0), on_call=_gate_rows("mike-test", "pass"))
    st_gm_ok(w)
    assert w.GM.calls == [[]] and [x["status"] for x in w.ledger_rows("mike-test")] == ["pass"]
    for name, rc, rows, msg in (("exit-1-with-a-fail-row", 1, ("fail",), "GM exited 1"),
                                ("exit-0-with-a-fail-row", 0, ("fail",), "GM: not one mike-test row with pass"),
                                ("exit-0-and-no-row", 0, (), "GM: not one mike-test row with pass"),
                                ("exit-0-and-two-pass-rows", 0, ("pass", "pass"), "GM: not one mike-test row with pass")):
        v = _mini(tmp_path, name)
        v.GM = Rec(v, _res(rc), on_call=_gate_rows("mike-test", *rows))
        with pytest.raises(AssertionError, match=re.escape(msg)):
            st_gm_ok(v)


def _pick_argv(w, cid, ans, note=None):
    """PICK(id, a) as the doc's table row writes it: the placeholders filled from the world, `--note <text>` last and only
    when a case gives one."""
    parts = _doc_line("| PICK(id, a) |").split("`")
    assert parts[3].split()[0] == "--note", parts
    words = parts[1].split()
    assert words[:3] == ["QO", "--repo", "REPO"], words
    cf = w.read(w.CF)
    fill = {"<id>": cid, "<a>": ans, "<FH>": K.fh(cf), "<CH(id)>": K.ch_map(cf.decode("utf-8"))[cid], "<LH>": w.lh}
    return [fill.get(x, x) for x in words[3:]] + (["--note", note] if note else [])


def test_step_pick_passes_the_flags_the_doc_names_in_the_doc_order(tmp_path):
    """@claim C-STAGE-34 @claim C-STAGE-35 PICK(id, a) (the picks of rows 34m, 35b-35e) calls QO once with the doc's argv: `record --id <id> --answer <a>
    --checks-sha256 <FH> --check-sha256 <CH(id)> --build-id abcdef1234567890 --list-sha256 <LH> --session s1`, FH and CH of the
    file now on disk, LH of the latest PREP, and `--note <text>` last and only when a case gives a note; a QO that exits
    non-zero stops the step with `PICK <id> <answer> exited <rc>`."""
    w = _mini(tmp_path, "pick")
    w.lh = "ab" * 32
    w.qo = Rec(w)
    st_pick(w, "QA-ACME-02", "fail", "wrong status")
    st_pick(w, "QA-ACME-01", "pass")
    assert w.qo.calls == [_pick_argv(w, "QA-ACME-02", "fail", "wrong status"), _pick_argv(w, "QA-ACME-01", "pass")]
    first, second = w.qo.calls
    assert first[-2:] == ["--note", "wrong status"] and "--note" not in second
    assert first[first.index("--list-sha256") + 1] == w.lh and first[first.index("--build-id") + 1] == K.BUILD_ID
    assert first[first.index("--checks-sha256") + 1] == K.PIN["FH"] and first[first.index("--check-sha256") + 1] == K.PIN["CH2"]
    flags = [x for x in first if x.startswith("--")]
    assert flags == re.findall(r"--[a-z0-9-]+", _doc_line("| PICK(id, a) |").split("`")[1])[1:] + ["--note"]
    bad = _mini(tmp_path, "pick-exits-2")
    bad.lh = "ab" * 32
    bad.qo = Rec(bad, _res(2, "no"))
    with pytest.raises(AssertionError, match=r"PICK QA-ACME-01 pass exited 2"):
        st_pick(bad, "QA-ACME-01", "pass")


def test_step_picks12_picks_pass_for_every_id_of_the_twelve_check_file_in_its_order(tmp_path):
    """@claim C-STAGE-35 `picks12` (row 35e: CF = CHECKS_12, PICK pass for each of the twelve ids) calls QO twelve times, one id each in the order
    of the file, answer pass, FH of the twelve-check file (not the three-check FH) and CH of that id in that file."""
    w = _mini(tmp_path, "twelve", checks=K.checks_12_text())
    w.lh = "cd" * 32
    w.qo = Rec(w)
    st_picks12(w)
    ids = list(K.ch_map(K.checks_12_text()))
    assert len(ids) == 12 and len(w.qo.calls) == 12
    assert [c[c.index("--id") + 1] for c in w.qo.calls] == ids
    assert w.qo.calls == [_pick_argv(w, cid, "pass") for cid in ids]
    assert {c[c.index("--answer") + 1] for c in w.qo.calls} == {"pass"}
    assert {c[c.index("--checks-sha256") + 1] for c in w.qo.calls} == {K.fh(K.checks_12_text())}
    assert K.fh(K.checks_12_text()) != K.PIN["FH"]


def _mt_lines(w):
    """The MT file as parsed lines (every line must end in LF)."""
    raw = w.read(w.MT).decode("utf-8")
    assert raw == "" or raw.endswith("\n"), raw[-40:]
    return [json.loads(x) for x in raw.split("\n")[:-1]]


def test_steps_rj_byte_and_ledger_junk_append_exactly_what_the_doc_names(tmp_path):
    """@claim C-STAGE-13 @claim C-STAGE-34 `rj_byte` (row 34a: one byte appended to RJ) adds one LF to RJ and touches nothing else; `ledger_junk`
    (row 13c: a last line `not json` plus LF) appends those bytes to the ledger and keeps every older byte."""
    w = _mini(tmp_path, "append")
    w.write(w.RJ, b'{"header":{}}\n')
    old_rj, old_ej, old_ledger = w.read(w.RJ), w.read(w.EJ), w.read(LEDGER)
    st_rj_byte(w)
    assert w.read(w.RJ) == old_rj + b"\n" and w.read(w.EJ) == old_ej
    st_ledger_junk(w)
    assert w.read(LEDGER) == old_ledger + b"not json\n" and w.read(w.RJ) == old_rj + b"\n"
    assert _ledger(w)[1] == 1
    assert "`not json`" in _doc_row("C-STAGE-13", "c")


def test_step_hl_appends_one_line_and_keeps_every_older_byte_and_makes_the_file_when_it_is_absent(tmp_path):
    """@claim C-STAGE-34 @claim C-STAGE-35 `hl` (rows 34c, 35c: HL(id, answer, note, finding)) appends one canonical line to MT and keeps every older
    byte, makes MT when it does not stand, and carries the answer, the note and the finding it was given."""
    w = _mini(tmp_path, "hl")
    os.remove(w.p(w.MT))
    st_hl(w, "QA-ACME-03", "fail", "wrong count", "")
    one = w.read(w.MT)
    assert one == hl_line(w, "QA-ACME-03", "fail", "wrong count", "").encode("utf-8")
    st_hl(w, "QA-ACME-02", "fail", "x", "false_positive")
    assert w.read(w.MT).startswith(one) and len(_mt_lines(w)) == 2
    last = _mt_lines(w)[-1]
    assert (last["id"], last["answer"], last["note"], last["finding"]) == ("QA-ACME-02", "fail", "x", "false_positive")


def test_steps_hl3_hl99_mt_empty_make_the_mt_files_of_rows_34c_34g_and_34i(tmp_path):
    """@claim C-STAGE-34 `hl3` writes three pass lines for the three ids in order (row 34c1), `hl99` adds a fourth line, a copy of
    QA-ACME-01's pass line with its id set to QA-ACME-99 (row 34g), and `mt_empty` leaves MT an empty file (row 34i)."""
    w = _mini(tmp_path, "hl3")
    st_hl3(w)
    lines = _mt_lines(w)
    assert [x["id"] for x in lines] == list(IDS3) and {x["answer"] for x in lines} == {"pass"}
    assert [x["check_sha256"] for x in lines] == [K.PIN["CH1"], K.PIN["CH2"], K.PIN["CH3"]]
    assert {x["checks_file_sha256"] for x in lines} == {K.PIN["FH"]}
    before = w.read(w.MT)
    st_hl99(w)
    assert w.read(w.MT).startswith(before) and len(_mt_lines(w)) == 4
    fourth = _mt_lines(w)[3]
    assert fourth == dict(lines[0], id="QA-ACME-99") and fourth["check_sha256"] == K.PIN["CH1"]
    st_mt_empty(w)
    assert w.read(w.MT) == b""


def test_step_mt_zero_check2_changes_only_the_check_hash_of_line_2(tmp_path):
    """@claim C-STAGE-34 `mt_zero_check2` (row 34f) replaces CH(QA-ACME-02) by 64 zeros in the one line that holds it and leaves every other
    byte of MT alone; it raises NullTarget when no line holds the hash and when two lines do."""
    w = _mini(tmp_path, "zero")
    st_hl3(w)
    before = w.read(w.MT).decode("utf-8").split("\n")
    st_mt_zero_check2(w)
    after = w.read(w.MT).decode("utf-8").split("\n")
    assert len(after) == len(before) and after[0] == before[0] and after[2] == before[2] and after[3] == before[3]
    assert json.loads(after[1]) == dict(json.loads(before[1]), check_sha256="0" * 64)
    assert K.PIN["CH2"] not in "".join(after)
    empty = _mini(tmp_path, "zero-on-an-empty-mt")
    with pytest.raises(P.NullTarget):
        st_mt_zero_check2(empty)
    twice = _mini(tmp_path, "zero-with-two-hits")
    st_hl3(twice)
    st_hl(twice, "QA-ACME-02", "pass")
    with pytest.raises(P.NullTarget):
        st_mt_zero_check2(twice)


def test_step_mt_drop3_keeps_the_other_lines_byte_for_byte_and_demands_exactly_one_line_of_id_03(tmp_path):
    """@claim C-STAGE-34 `mt_drop3` (row 34j5: MT's line 3 removed) keeps the lines of QA-ACME-01 and QA-ACME-02 byte for byte and drops the
    one line of QA-ACME-03; with no such line or two of them it raises `MT held <n> lines for QA-ACME-03, wanted one`."""
    w = _mini(tmp_path, "drop")
    st_hl3(w)
    lines = w.read(w.MT).decode("utf-8").splitlines(keepends=True)
    st_mt_drop3(w)
    assert w.read(w.MT).decode("utf-8") == lines[0] + lines[1]
    with pytest.raises(AssertionError, match="MT held 0 lines for QA-ACME-03, wanted one"):
        st_mt_drop3(w)
    twice = _mini(tmp_path, "drop-twice")
    st_hl3(twice)
    st_hl(twice, "QA-ACME-03", "pass")
    with pytest.raises(AssertionError, match="MT held 2 lines for QA-ACME-03, wanted one"):
        st_mt_drop3(twice)


def test_step_hpr_writes_a_staging_pass_row_over_cf_bj_rj_and_ej_with_the_sha256_of_the_bytes(tmp_path):
    """@claim C-STAGE-34 `hpr` (row 34d: HPR, a pass row written by hand over the files on disk) adds one gate row: slug acme, stage staging,
    checker qa_check.py, status pass, inputs CF, BJ, RJ and EJ with the sha256 of the bytes on disk."""
    w = _mini(tmp_path, "hpr")
    n0 = len(w.ledger_rows())
    st_hpr(w)
    rows = w.ledger_rows()
    assert len(rows) == n0 + 1
    row = rows[-1]
    assert (row["slug"], row["stage"], row["checker"], row["status"]) == ("acme", "staging", QCS, "pass")
    got = {e["path"]: e["sha256"] for e in json.loads(row["inputs"])}
    assert got == {rel: K.sha(w.read(rel)) for rel in (w.CF, w.BJ, w.RJ, w.EJ)} and len(json.loads(row["inputs"])) == 4


def test_step_widget_rows_adds_a_staging_row_then_a_mike_test_row_of_slug_widget_over_src_widget_txt(tmp_path):
    """@claim C-STAGE-13 `widget_rows` (row 13e) adds, last, one staging row and then one mike-test row of slug `widget`, status pass, the one
    input `src/widget.txt` with its sha256, and the ids of both rows lie above every older row."""
    w = _mini(tmp_path, "widget")
    st_hpr(w)
    _mtr(w)
    top = max(x["id"] for x in w.ledger_rows())
    st_widget_rows(w)
    new = [x for x in w.ledger_rows() if x["id"] > top]
    assert [(x["slug"], x["stage"], x["status"], x["checker"]) for x in new] == [("widget", "staging", "pass", QCS),
                                                                                  ("widget", "mike-test", "pass", QCS)]
    assert new[0]["id"] < new[1]["id"]
    for x in new:
        assert [(e["path"], e["sha256"]) for e in json.loads(x["inputs"])] == [("src/widget.txt", K.sha(w.read("src/widget.txt")))]


def test_step_png_x_rewrites_only_the_png_of_check_02_in_run_1_and_needs_that_file(tmp_path):
    """@claim C-STAGE-34 `png_x` (row 34l) rewrites `RUN(1)/QA-ACME-02.png` in place as `x` plus LF, leaves every other file of the run alone,
    and raises when the fake driver left no such file (a setup that cannot run FAILS)."""
    w = _mini(tmp_path, "png")
    K.fake_driver(w, "all-ran")
    run = os.path.dirname(PNG2)
    names = sorted(os.listdir(w.p(run)))
    others = {n: w.read(run + "/" + n) for n in names if n != "QA-ACME-02.png"}
    assert "QA-ACME-02.png" in names and w.read(PNG2) != b"x\n"
    st_png_x(w)
    assert w.read(PNG2) == b"x\n" and sorted(os.listdir(w.p(run))) == names
    assert {n: w.read(run + "/" + n) for n in names if n != "QA-ACME-02.png"} == others
    bare = _mini(tmp_path, "png-without-a-run")
    with pytest.raises(AssertionError, match="left no evidence file at run 1 for QA-ACME-02"):
        st_png_x(bare)


# ---------------------------------------------------------------------------------------------------------
# Guards, part 4: the four acts of this file (`same`, `ring2s`, `gm35`, `gmx`) run against stand-ins at the tool
# boundary, through the engine's own act_obs, and the stored expectations then judge what the act gave back. An act
# works out its oracle BEFORE it calls the tool, hands the tool the argv of its row, and reads its field False for each
# slip of the tool. No QC and no QO runs: they read GREEN today.
# ---------------------------------------------------------------------------------------------------------
_DIFF_RE = re.compile(r"same-set differ staging_row=(\d+) sha=([0-9a-f]{12}) mike_test_row=(\d+) sha=([0-9a-f]{12})\n")


def _differ_line(s_id, s_sha, m_id, m_sha):
    return "same-set differ staging_row=%s sha=%s mike_test_row=%s sha=%s\n" % (s_id, s_sha, m_id, m_sha)


def _swap_ids(line):
    a, sa, b, sb = _DIFF_RE.fullmatch(line).groups()
    return _differ_line(b, sa, a, sb)


def _swap_hashes(line):
    a, sa, b, sb = _DIFF_RE.fullmatch(line).groups()
    return _differ_line(a, sb, b, sa)


def _same_world(tmp_path, name, differ=False):
    """A mini world with one staging row and one mike-test row written by the ledger tool: both over the same CF, or
    (differ) the latest staging row over the reworded CF. Returns (world, the stdout and the exit `--same-set` owes)."""
    w = _mini(tmp_path, name)
    st_hpr(w)
    _mtr(w)
    if not differ:
        return w, OK13, 0
    _reworded(w)
    st_hpr(w)
    s_id, m_id = w.ledger_rows("staging")[-1]["id"], w.ledger_rows("mike-test")[-1]["id"]
    return w, _differ_line(s_id, SHORT_FH_REWORD, m_id, SHORT_FH), 1


def test_act_same_calls_qc_once_with_the_argv_of_its_row_and_reads_true_on_the_line_the_ledger_implies(tmp_path):
    """@claim C-STAGE-13 the act of rows 13a-13e hands QC the argv of its row (`--slug acme --same-set`) once, and sets
    `stdout_equals_ledger` True when the exit and the whole stdout equal what the ledger lines alone imply: `same-set ok`
    over equal CF hashes, `same-set differ` with both row ids and both short hashes, and the `no_row` line of the stage
    that has no row; the stored expectations of rows 13a, 13b, 13c1 and 13c2 then read clean on what the act gave."""
    only_staging = _mini(tmp_path, "no-mike-test")
    st_hpr(only_staging)
    cases = [("13a-ok",) + _same_world(tmp_path, "ok"),
             ("13b-differ",) + _same_world(tmp_path, "differ", differ=True),
             ("13c1-no-mike-test-row", only_staging, "no_row mike-test\n", 2),
             ("13c2-no-staging-row", _mini(tmp_path, "no-staging"), "no_row staging\n", 2)]
    for row, w, line, rc in cases:
        w.qc = Rec(w, _res(rc, line))
        obs = P.act_obs(w, ["same"] + SAME, extra=XACTS)
        assert w.qc.calls == [SAME], row
        assert (obs["rc"], obs["out"]) == (rc, line), row
        assert obs["fields"] == {"stdout_equals_ledger": True}, row
        assert P.judge_text(P.fill_exp(_row("C-STAGE-13", row)["exp"], w), obs) == [], row


_SAME_RED = [
    # (name, the ledger holds a differ pair, exit, what the stand-in prints given the line the ledger implies)
    ("another-sha", False, 0, lambda ok: "same-set ok sha=" + SHORT_FH_REWORD + "\n"),
    ("another-exit", False, 1, lambda ok: ok),
    ("one-more-line", False, 0, lambda ok: ok + ok),
    ("no-final-lf", False, 0, lambda ok: ok[:-1]),
    ("no-row-line-over-two-rows", False, 2, lambda ok: "no_row mike-test\n"),
    ("ok-line-over-a-differ-ledger", True, 0, lambda dl: OK13),
    ("differ-line-with-exit-0", True, 0, lambda dl: dl),
    ("swapped-row-ids", True, 1, _swap_ids),
    ("swapped-hashes", True, 1, _swap_hashes),
    ("empty-stdout", True, 1, lambda dl: ""),
]


@pytest.mark.parametrize("name,differ,rc,make", _SAME_RED, ids=[c[0] for c in _SAME_RED])
def test_act_same_reads_false_for_each_slip_of_the_tool(tmp_path, name, differ, rc, make):
    """@claim C-STAGE-13 `stdout_equals_ledger` reads False for another sha, another exit, a second line, a missing LF, a
    `no_row` line over two rows, the ok line over a differ ledger, the differ line with exit 0, swapped row ids, swapped
    hashes and an empty stdout; each of them also reads red against the stored expectation of its row."""
    w, line, right_rc = _same_world(tmp_path, name, differ)
    out = make(line)
    assert (rc, out) != (right_rc, line)
    w.qc = Rec(w, _res(rc, out))
    obs = P.act_obs(w, ["same"] + SAME, extra=XACTS)
    assert w.qc.calls == [SAME]
    assert obs["fields"] == {"stdout_equals_ledger": False}
    assert P.judge_text(P.fill_exp(_row("C-STAGE-13", "13b-differ" if differ else "13a-ok")["exp"], w), obs) != []


def test_act_same_never_reads_true_on_a_ledger_it_cannot_read_and_raises_without_one(tmp_path):
    """@claim C-STAGE-13 one ledger line that is no JSON leaves the oracle without an answer, so the field reads False
    whatever the tool printed (the claim pins only exit 2 and a `no_row` first line there, which row 13c3 judges); a ledger
    file that is gone makes the act raise before QC runs (a row that cannot run FAILS, never reads green)."""
    for name, differ, rc, out in (("no-row-line", False, 2, "no_row staging\n"), ("ok-line", False, 0, OK13),
                                  ("differ-line", True, 1, None)):
        w, line, _rc = _same_world(tmp_path, "junk-" + name, differ)
        st_ledger_junk(w)
        w.qc = Rec(w, _res(rc, line if out is None else out))
        assert act_same(w, *SAME).obs_extra == {"fields": {"stdout_equals_ledger": False}}, name
        assert w.qc.calls == [SAME], name
    gone = _same_world(tmp_path, "no-ledger-file")[0]
    os.remove(gone.p(LEDGER))
    gone.qc = Rec(gone, _res(2, "no_row staging\n"))
    with pytest.raises(OSError):
        act_same(gone, *SAME)
    assert gone.qc.calls == []


def test_act_same_works_out_its_oracle_before_it_calls_qc(tmp_path):
    """@claim C-STAGE-13 the oracle reads the ledger BEFORE the call: a tool that changes the ledger while it runs (a junk
    line, or a new staging row over the reworded CF) cannot make its own output read wrong or right by that change; the
    field answers for the ledger the tool met."""
    def junk(w, *args):
        st_ledger_junk(w)

    def reword(w, *args):
        _reworded(w)
        st_hpr(w)

    for name, hook in (("junk-line", junk), ("new-staging-row-over-the-reword", reword)):
        w, line, rc = _same_world(tmp_path, name)
        w.qc = Rec(w, _res(rc, line), on_call=hook)
        assert act_same(w, *SAME).obs_extra == {"fields": {"stdout_equals_ledger": True}}, name
        assert same_oracle(w) != (rc, line), name         # the hook did change what the ledger implies afterwards


def test_the_stored_snapshot_mutants_of_row_13a_equal_what_the_engine_sees_when_a_tool_leaves_those_traces(tmp_path):
    """@claim C-STAGE-13 row 13d: the two stored snapshot mutants of row 13a (a `ledger.db` left under REPO, a
    `qa-same-set` folder left in TMPDIR) equal what the engine's own snapshot diff shows when a stand-in tool leaves that
    trace; a tool that leaves nothing shows nothing; the judge reads the two traces red and the clean run clean."""
    row = _row("C-STAGE-13", "13a-ok")
    names = ("replay-in-place-under-repo", "temp-folder-left-in-tmpdir")
    stored = {m["mutant"]: m["obs"]["changed"] for m in row["bad"] if m["mutant"] in names}
    assert stored == {names[0]: [["file", "repo/.truth/ledger.db"]], names[1]: [["dir", "tmp/qa-same-set"]]}
    assert row["snap"] == SNAP13 == ["repo", "tmp"]
    traces = (("clean", None),
              (names[0], lambda w, *a: w.write(".truth/ledger.db", b"x")),
              (names[1], lambda w, *a: os.makedirs(os.path.join(w.tmp, "qa-same-set"))))
    for mutant, hook in traces:
        w, line, rc = _same_world(tmp_path, "snap-" + mutant)
        w.qc = Rec(w, _res(rc, line), on_call=hook)
        obs = P.act_obs(w, ["same"] + SAME, snap=[getattr(w, n) for n in row["snap"]], extra=XACTS)
        assert [list(x) for x in obs["changed"]] == stored.get(mutant, []), mutant
        assert bool(P.judge_text(P.fill_exp(row["exp"], w), obs)) == (mutant != "clean"), mutant


def _ring2_world(tmp_path, name, lines):
    """A mini world whose MT holds the lines `st_hl` makes from `lines` (tuples of the arguments after the world)."""
    w = _mini(tmp_path, name)
    for ln in lines:
        st_hl(w, *ln)
    return w


def _ring2_out(oracle):
    """The stdout of ring 2 for (exit, first line, finding lines): the first line, then one finding per line, each LF-ended."""
    return oracle[1] + "\n" + "".join(x + "\n" for x in oracle[2])


_RING2_ROWS = {"35a-three-pass": "35a-direct"}      # the case of _MT_CASES -> the stored row that judges it
_MT_LINES = {c[0]: c[1] for c in _MT_CASES}


@pytest.mark.parametrize("name,lines,want", _MT_CASES, ids=[c[0] for c in _MT_CASES])
def test_act_ring2s_hands_qc_the_ring_2_argv_and_reads_every_field_true_on_the_doc_output(tmp_path, name, lines, want):
    """@claim C-STAGE-35 for each MT of rows 35a-35f the act calls QC once with `--slug acme --ring 2`, and a QC that prints
    exactly the first line, the finding lines and the exit the doc's literals give turns all five fields True and reads clean
    against the stored expectation of its row."""
    w = _ring2_world(tmp_path, name, lines)
    w.qc = Rec(w, _res(want[0], _ring2_out(want)))
    obs = P.act_obs(w, ["ring2s"] + RING2, extra=XACTS)
    assert w.qc.calls == [RING2]
    assert (obs["rc"], obs["out"]) == (want[0], _ring2_out(want))
    assert obs["fields"] == F5
    assert P.judge_text(P.fill_exp(_row("C-STAGE-35", _RING2_ROWS.get(name, name))["exp"], w), obs) == []


_RING2_SLIPS = [
    # (name, what the stand-in prints given the right stdout of row 35f, the exit it answers)
    ("another-sha", lambda o: o.replace(SHORT_FH, SHORT_FH_REWORD), 1),
    ("finding-line-dropped", lambda o: o.rsplit("\n", 2)[0] + "\n", 1),
    ("finding-line-twice", lambda o: o + "owner_fail QA-ACME-03\n", 1),
    ("exit-zero", lambda o: o, 0),
    ("blocked-one", lambda o: o.replace("blocked=0", "blocked=1"), 1),
    ("a-count-misses-n", lambda o: o.replace("checks=3", "checks=4"), 1),
    ("first-line-of-ring-1", lambda o: o.replace("ring=2", "ring=1"), 1),
    ("empty-stdout", lambda o: "", 1),
]


@pytest.mark.parametrize("name,make,rc", _RING2_SLIPS, ids=[c[0] for c in _RING2_SLIPS])
def test_act_ring2s_and_the_stored_expectation_read_red_for_a_tool_that_slips(tmp_path, name, make, rc):
    """@claim C-STAGE-35 on the mixed MT of row 35f (a false positive and an owner fail), a QC that prints another sha, drops
    or repeats a finding line, exits 0, counts a blocked check, misses n, prints the ring-1 line or prints nothing turns at
    least one of the five fields False, and the stored expectation of the row reads red on what the act gave."""
    right = _ring2_out(ORA_F)
    w = _ring2_world(tmp_path, name, _MT_LINES["35f-mixed-kinds"])
    w.qc = Rec(w, _res(rc, make(right)))
    obs = P.act_obs(w, ["ring2s"] + RING2, extra=XACTS)
    assert (rc, make(right)) != (ORA_F[0], right)
    assert w.qc.calls == [RING2]
    assert obs["fields"] != F5
    assert P.judge_text(P.fill_exp(_row("C-STAGE-35", "35f-mixed-kinds")["exp"], w), obs) != []


def test_act_ring2s_works_out_its_oracle_before_it_calls_qc_and_names_what_it_cannot_answer(tmp_path):
    """@claim C-STAGE-35 the oracle reads CF and MT BEFORE the call (a QC that appends a line to MT cannot make its own output
    read wrong); with no line for an id, no MT file or an MT line that is no JSON the act still calls QC once and turns the
    three fields that need the oracle False, while the two count fields keep judging the printed line."""
    pass3 = _MT_LINES["35a-three-pass"]
    w = _ring2_world(tmp_path, "mt-grows", pass3)
    w.qc = Rec(w, _res(0, _ring2_out(ORA_A)), on_call=lambda w, *a: st_hl(w, "QA-ACME-02", "fail", "x", _FP))
    assert act_ring2s(w, *RING2).obs_extra == {"fields": F5}
    assert mt_oracle(w) == ORA_D2                      # the hook did change what MT implies afterwards
    blind = f5(first_equals_oracle=False, findings_equal_oracle=False, exit_equals_oracle=False)
    missing = _ring2_world(tmp_path, "no-line-for-03", pass3[:2])
    nofile = _ring2_world(tmp_path, "no-mt-file", pass3)
    os.remove(nofile.p(nofile.MT))
    badjson = _ring2_world(tmp_path, "mt-line-no-json", pass3)
    badjson.write(badjson.MT, b"not json\n")
    for name, world in (("missing-id", missing), ("no-file", nofile), ("bad-json", badjson)):
        world.qc = Rec(world, _res(0, _ring2_out(ORA_A)))
        assert act_ring2s(world, *RING2).obs_extra == {"fields": blind}, name
        assert world.qc.calls == [RING2], name


def _gp(rc, checker_rc=None):
    """What GP prints for one gate run: the JSON the engine reads into `obs['gp']`."""
    return json.dumps({"ok": rc == 0, "status": "pass" if rc == 0 else "fail", "exit": rc,
                       "checker": {"exit": rc if checker_rc is None else checker_rc}}) + "\n"


def _gm_row_with(status="pass", report=L35A, model=None, names=("CF", "BJ", "MT")):
    """`on_call` of a stand-in for GM: one mike-test row written by the ledger tool with the report, the model and the
    inputs (names of the world's path attributes) the test names; the doc's three inputs by default."""
    def hook(w, *args):
        argv = ["--slug", "acme", "gate", "--stage", "mike-test", "--checker", QCS, "--status", status]
        for n in names:
            argv += ["--input", getattr(w, n)]
        argv += ["--report", report] + (["--model", model] if model else [])
        got = w.lg(*argv)
        assert got.rc == (0 if status == "pass" else 1), got.out[:300]
    return hook


def _then(first, change):
    """`on_call` that runs `first` and then `change(w)`: a world the tool changed once more after its row."""
    def hook(w, *args):
        first(w, *args)
        change(w)
    return hook


def _grow_mt(w):
    st_hl(w, "QA-ACME-01", "pass")


def _gm35_run(tmp_path, name, hook, result=None, old=False):
    """A mini world (with an old mike-test row when `old`) and a stand-in GM; returns the world and what the engine's act
    runner gives for the act `gm35`."""
    w = _mini(tmp_path, name)
    if old:
        _mtr(w)
    w.GM = Rec(w, result or _res(0, _gp(0)), on_call=hook)
    return w, P.act_obs(w, ["gm35"], extra=XACTS)


def _judge35(w, obs, row="35a-gm-row"):
    return P.judge_text(P.fill_exp(_row("C-STAGE-35", row)["exp"], w), obs)


def test_act_gm35_reads_inputs_exact_true_only_for_one_new_row_over_cf_bj_and_mt_with_their_sha256_now(tmp_path):
    """@claim C-STAGE-35 the field of row 35a reads True for exactly one NEW mike-test row whose inputs are CF, BJ and MT
    with the sha256 of the bytes now on disk, and False for four inputs, two inputs, RJ in place of MT, an MT or a CF that
    changed after the row, no new row (an old row does not stand in) and two new rows; the act calls GM once, bare."""
    cases = [
        # (name, a mike-test row stood before the call, what GM leaves in the world, the field)
        ("right", False, _gm_row_with(), True),
        ("right-after-an-old-row", True, _gm_row_with(), True),
        ("four-inputs", False, _gm_row_with(names=("CF", "BJ", "MT", "RJ")), False),
        ("two-inputs", False, _gm_row_with(names=("CF", "BJ")), False),
        ("rj-in-place-of-mt", False, _gm_row_with(names=("CF", "BJ", "RJ")), False),
        ("mt-changed-after-the-row", False, _then(_gm_row_with(), _grow_mt), False),
        ("cf-changed-after-the-row", False, _then(_gm_row_with(), _reworded), False),
        ("no-new-row", False, None, False),
        ("only-an-old-row", True, None, False),
        ("two-new-rows", False, _gate_rows("mike-test", "pass", "pass"), False),
    ]
    for name, old, hook, want in cases:
        w = _mini(tmp_path, name)
        if old:
            _mtr(w)
        w.GM = Rec(w, _res(0, _gp(0)), on_call=hook)
        assert act_gm35(w).obs_extra == {"fields": {"inputs_exact": want}}, name
        assert w.GM.calls == [[]], name


def test_act_gm35_and_the_stored_expectation_of_row_35a_read_clean_on_the_right_row_and_red_on_each_slip(tmp_path):
    """@claim C-STAGE-35 row 35a-gm-row through the engine's act runner: a GM that exits 0, prints a GP line `ok` and adds one
    pass row (no model, the ring-2 line of three passes as the report, CF + BJ + MT as inputs) reads clean; a model name, another
    report line, a fourth input, GM exit 1 over a pass row, no row and a GP line that says `not ok` each read red with the
    message of that slip."""
    w, obs = _gm35_run(tmp_path, "right", _gm_row_with())
    assert (obs["rc"], obs["delta"], obs["fields"]) == (0, 1, {"inputs_exact": True})
    assert (obs["row"]["status"], obs["row"]["model"], obs["row"]["report"]) == ("pass", None, L35A)
    assert _judge35(w, obs) == []
    slips = [
        ("model-named", _gm_row_with(model="sonnet-5"), _res(0, _gp(0)), "row[model] 'sonnet-5' != None"),
        ("another-report-line", _gm_row_with(report=L35B), _res(0, _gp(0)), "row report first line"),
        ("fourth-input", _gm_row_with(names=("CF", "BJ", "MT", "RJ")), _res(0, _gp(0)), "field inputs_exact False != True"),
        ("exit-1-over-a-pass-row", _gm_row_with(), _res(1, _gp(0)), "exit 1 != 0"),
        ("no-row", None, _res(0, _gp(0)), "ledger delta 0 != 1"),
        ("gp-says-not-ok", _gm_row_with(), _res(0, _gp(1)), "gp[ok] False != True"),
    ]
    for name, hook, result, msg in slips:
        w, obs = _gm35_run(tmp_path, name, hook, result)
        got = _judge35(w, obs)
        assert any(m.startswith(msg) for m in got), (name, got)


def _gmx_run(w, direct_out, rows, gm_result=None, direct_rc=2):
    """Stand-ins for the direct ring-2 call and for GM (it adds one mike-test row per (status, report) pair of `rows`, written
    by the ledger tool); returns what the engine's act runner gives for the act `gmx`."""
    def hook(w, *args):
        for status, report in rows:
            _lg_gate(w, "mike-test", status, [w.CF, w.BJ, w.MT], report=report)
    w.qc = Rec(w, _res(direct_rc, direct_out))
    w.GM = Rec(w, gm_result or _res(1, _gp(1, 2)), on_call=hook)
    return P.act_obs(w, ["gmx"], extra=XACTS)


def _gmx_rows():
    rows = [r for r in _rows("C-STAGE-34") if r["name"].startswith("34k-")]
    assert len(rows) == 17, [r["name"] for r in rows]
    return rows


def test_act_gmx_calls_qc_ring_2_and_gm_once_and_reads_true_when_the_one_new_row_opens_with_the_direct_first_line(tmp_path):
    """@claim C-STAGE-34 row 34k: the act calls QC once with `--slug acme --ring 2` and GM once, bare; the field reads True when
    the one new mike-test row carries a report whose first line equals the first line of the direct output, and each of the 17
    stored rows `34k-*` reads clean on a run where its own refusal line stands in both places."""
    w = _mini(tmp_path, "gmx")
    for row in _gmx_rows():
        first = row["exp"]["report_first"]
        obs = _gmx_run(w, first + "\n", [("fail", first + "\n")])
        assert w.qc.calls == [RING2] and w.GM.calls == [[]], row["name"]
        assert (obs["rc"], obs["delta"], obs["fields"]) == (1, 1, {"direct_first_equals_report_first": True}), row["name"]
        assert P.judge_text(P.fill_exp(row["exp"], w), obs) == [], row["name"]


def test_act_gmx_reads_false_when_the_report_does_not_open_with_the_direct_first_line_or_the_row_count_is_not_one(tmp_path):
    """@claim C-STAGE-34 row 34k: another first line in the report, a report that starts with an empty line, no row, two rows and a
    row with no report all turn the field False (or the delta wrong) and read red against the stored expectation."""
    first = NV("staging_not_green")
    other = NV("file_hash")
    cases = [
        ("another-first-line", [("fail", other + "\n")], "row report first line"),
        ("blank-line-first", [("fail", "\n" + first + "\n")], "row report first line"),
        ("no-report", [("fail", None)], "row report first line"),
        ("no-row", [], "ledger delta 0 != 1"),
        ("two-rows", [("fail", first + "\n"), ("fail", first + "\n")], "ledger delta 2 != 1"),
    ]
    for name, rows, msg in cases:
        w = _mini(tmp_path, "gmx-" + name)
        obs = _gmx_run(w, first + "\n", rows)
        assert obs["fields"] == {"direct_first_equals_report_first": False}, name
        got = P.judge_text(P.fill_exp(_gm_refusal(first), w), obs)
        assert any(m.startswith(msg) for m in got), (name, got)
        assert any(m.startswith("field direct_first_equals_report_first False != True") for m in got), (name, got)


def test_act_gmx_reads_true_on_two_empty_first_lines_so_the_stored_report_first_line_must_say_no(tmp_path):
    """@claim C-STAGE-34 row 34k: a direct run that prints nothing and a row with no report equal each other, so the field alone
    reads True; the stored `report_first` literal of the row reads that run red, which is why each 34k row pins it."""
    first = NV("staging_not_green")
    w = _mini(tmp_path, "gmx-vacuous")
    obs = _gmx_run(w, "", [("fail", None)])
    assert obs["fields"] == {"direct_first_equals_report_first": True}
    got = P.judge_text(P.fill_exp(_gm_refusal(first), w), obs)
    assert any(m.startswith("row report first line ''") for m in got), got
    assert all(r["exp"].get("report_first") for r in _gmx_rows())


# ---------------------------------------------------------------------------------------------------------
# Guards, part 3: the rows reach the engine. A row names each step and its act by a word and hands them arguments. An
# unknown word raises (a row that cannot run FAILS, never skips), but a word the engine owns that this file also names
# would run the wrong handler, and an argument a handler drops would leave a row weaker than it reads. The engine's own
# source gives its kinds, so a kind that moves there reads red here. All offline: no QC and no QO runs.
# ---------------------------------------------------------------------------------------------------------
def _engine_kinds(fn):
    """The kinds one dispatcher of the engine names: every `kind == "<word>"` of its source."""
    return set(re.findall(r'kind == "(\w+)"', inspect.getsource(fn)))


def _all_rows():
    rows = [(claim, row) for claim in SCEN for row in _rows(claim)]
    assert rows, "no stored row at all"
    return rows


def test_the_kinds_this_file_lists_as_the_engines_exist_there_and_no_step_or_act_of_the_file_takes_one_of_those_names():
    """@claim C-STAGE-13 @claim C-STAGE-34 @claim C-STAGE-35 each setup kind and each act kind this file lists as built in stands in
    the engine's own dispatchers, and no step or act of this file carries the name of one: the engine tries its own act kinds
    before a lane's (a lane act with an engine name would never run) and a lane's own steps before its own (a lane step with an
    engine name would shadow the engine's)."""
    steps, acts = _engine_kinds(P.step), _engine_kinds(P.act_obs)
    assert BUILTIN_STEPS and BUILTIN_ACTS
    assert BUILTIN_STEPS <= steps, sorted(BUILTIN_STEPS - steps)
    assert BUILTIN_ACTS <= acts, sorted(BUILTIN_ACTS - acts)
    assert not set(XSTEPS) & steps, sorted(set(XSTEPS) & steps)
    assert not set(XACTS) & acts, sorted(set(XACTS) & acts)


def test_every_step_and_act_a_stored_row_names_has_a_handler_and_every_handler_of_this_file_has_a_row():
    """@claim C-STAGE-13 @claim C-STAGE-34 @claim C-STAGE-35 a row whose step or act names a word no handler knows would raise when
    it runs; here each word of every stored row stands in the engine's dispatchers or in XSTEPS and XACTS, and each handler of
    XSTEPS and XACTS is named by at least one row (a handler no row names hides a typo in the row that should have used it)."""
    steps = _engine_kinds(P.step) | set(XSTEPS)
    acts = _engine_kinds(P.act_obs) | set(XACTS)
    used_steps, used_acts = set(), set()
    for _claim, row in _all_rows():
        for st in row["setup"]:
            assert st[0] in steps, "%s: no handler for the step %r" % (row["name"], st[0])
            used_steps.add(st[0])
        assert row["act"][0] in acts, "%s: no handler for the act %r" % (row["name"], row["act"][0])
        used_acts.add(row["act"][0])
    assert set(XSTEPS) <= used_steps, sorted(set(XSTEPS) - used_steps)
    assert set(XACTS) <= used_acts, sorted(set(XACTS) - used_acts)


# (fewest, most) arguments each built-in setup step reads after its name, as the engine's `step` reads them (a[0], a[1] ...).
_ARITY = {"cf": (1, 1), "sp": (1, 1), "write": (2, 2), "outwrite": (2, 2), "move": (2, 2), "linkout": (2, 2),
          "build": (0, 1), "br": (1, 1), "driver": (1, 2), "rj": (3, 3), "rjh": (2, 2), "qcrun": (0, None),
          "gs": (0, 0), "gm": (0, 0), "gl": (0, 0), "prep": (0, 0), "p3": (0, 0)}


def test_each_step_of_a_stored_row_hands_its_handler_the_arguments_it_takes():
    """@claim C-STAGE-13 @claim C-STAGE-34 @claim C-STAGE-35 a built-in step gets the number of arguments the engine reads (`cf` one
    list of edits, `driver` a mode word, `build`, `prep` and `p3` none: the engine drops what it does not read, so an extra
    argument would pass for a setup the row never makes), and each step of this file binds to its handler's signature (a
    wrong count would fail late, inside the live run)."""
    assert set(_ARITY) == BUILTIN_STEPS
    for _claim, row in _all_rows():
        for st in row["setup"]:
            kind, args = st[0], st[1:]
            if kind in XSTEPS:
                try:
                    inspect.signature(XSTEPS[kind]).bind(None, *args)
                except TypeError as e:
                    raise AssertionError("%s: step %r: %s" % (row["name"], kind, e))
                continue
            lo, hi = _ARITY[kind]
            ok = len(args) >= lo and (hi is None or len(args) <= hi)
            assert ok, "%s: step %r takes %d to %s arguments, the row gives %d" % (
                row["name"], kind, lo, "any" if hi is None else hi, len(args))
            if kind == "cf":
                assert isinstance(args[0], list) and args[0], "%s: cf takes a list of edits" % row["name"]
            if kind == "driver":
                assert isinstance(args[0], str), "%s: driver takes a mode word" % row["name"]


def test_each_act_of_a_stored_row_carries_the_arguments_its_runner_passes_on(tmp_path):
    """@claim C-STAGE-13 @claim C-STAGE-34 @claim C-STAGE-35 `same` rows carry `--slug acme --same-set`, every `ring2s` row and every
    direct `qc` row `--slug acme --ring 2`, and `gm`, `gm35` and `gmx` carry none (the engine calls GM bare and the two GM acts
    of this file drop what they get, so a word written there would pass for a check never made); the acts of this file bind to
    their runners, and each name a row lists in `snap` is a path of the world."""
    want = {"same": SAME, "ring2s": RING2, "qc": RING2, "gm": [], "gm35": [], "gmx": []}
    w = _mini(tmp_path, "snap")
    for _claim, row in _all_rows():
        kind, args = row["act"][0], row["act"][1:]
        assert kind in want, "%s: the act %r has no stored argument list" % (row["name"], kind)
        assert args == want[kind], "%s: act %r carries %r, expected %r" % (row["name"], kind, args, want[kind])
        if kind in XACTS:
            inspect.signature(XACTS[kind]).bind(None, *args)
        for name in row.get("snap", []):
            assert os.path.isdir(getattr(w, name)), "%s: snap names %r, which is no folder of the world" % (row["name"], name)


def test_a_step_or_an_act_with_a_word_nobody_handles_raises_so_a_typo_in_a_row_reads_red(tmp_path):
    """@claim C-STAGE-13 @claim C-STAGE-34 @claim C-STAGE-35 the engine raises on a step word or an act word it does not know (a lane
    word reaches the lane's handler only through the tables the live test hands over), also through `exec_row` on a hand-made
    row: a typo in a stored row fails the row, it never skips it."""
    w = _mini(tmp_path, "typo")
    with pytest.raises(AssertionError, match="unknown setup step 'nope'"):
        P.step(w, ["nope"])
    with pytest.raises(AssertionError, match="unknown setup step 'g1'"):
        P.step(w, ["g1"])
    with pytest.raises(AssertionError, match="unknown act 'nope'"):
        P.act_obs(w, ["nope"], extra=XACTS)
    with pytest.raises(AssertionError, match="unknown act 'same'"):
        P.act_obs(w, ["same"] + SAME)
    row = {"name": "typo-step", "setup": [["nope"]], "act": ["same"] + SAME}
    with pytest.raises(AssertionError, match="unknown setup step 'nope'"):
        P.exec_row(tmp_path, row, XSTEPS, XACTS)
    row = {"name": "typo-act", "setup": [], "act": ["sam"] + SAME}
    with pytest.raises(AssertionError, match="unknown act 'sam'"):
        P.exec_row(tmp_path, row, XSTEPS, XACTS)


def test_the_gate_acts_of_this_file_are_counted_like_gm_by_the_engine():
    """@claim C-STAGE-34 @claim C-STAGE-35 `gm35` and `gmx` run GM, so the engine counts mike-test rows around them and reads GP's
    JSON from their stdout as it does for `gm`; the direct acts (`same`, `ring2s`, `qc`) count no row; and every stored row
    with a gate act pins the row count in its expectation (`delta`)."""
    assert P.STAGE_OF["gm"] == P.STAGE_OF["gm35"] == P.STAGE_OF["gmx"] == "mike-test"
    assert {"gm", "gm35", "gmx"} <= P.GATE_KINDS
    assert not {"same", "ring2s", "qc"} & (set(P.STAGE_OF) | P.GATE_KINDS)
    gate_rows = [row for _c, row in _all_rows() if row["act"][0] in P.GATE_KINDS]
    assert {r["act"][0] for r in gate_rows} == {"gm", "gm35", "gmx"}
    for row in gate_rows:
        assert "delta" in row["exp"], "%s: a GM row must pin the number of rows it adds" % row["name"]


def test_the_worlds_the_rows_ask_for_hold_the_checks_in_the_order_and_the_count_the_doc_names(tmp_path):
    """@claim C-STAGE-34 @claim C-STAGE-35 only two rows ask for a world of their own: 34m (CF with the QA-ACME-02 table first, so
    the ids read 02, 01, 03 and CF order differs from sorted order) and 35e (CF = CHECKS_12: twelve ids); their stored
    arguments reach `make_world` through `world_kwargs`, and every other row runs on the default CF with 01, 02, 03."""
    own = {row["name"]: row["world"] for _c, row in _all_rows() if "world" in row}
    assert sorted(own) == ["34m-cf-order-not-sorted", "35e-twelve-checks"], sorted(own)
    for name, world in own.items():
        kw = P.world_kwargs(world)
        inspect.signature(K.make_world).bind(str(tmp_path / name), **kw)
        w = K.make_world(str(tmp_path / name), **kw)
        ids = list(K.ch_map(w.read(w.CF).decode("utf-8")))
        if name.startswith("34m"):
            assert world == {"checks": {"blocks": [2, 1, 3]}}
            assert ids == ["QA-ACME-02", "QA-ACME-01", "QA-ACME-03"] and ids != sorted(ids), ids
            assert w.read(w.CF) == K.checks_text(blocks=[2, 1, 3]).encode("utf-8")
        else:
            assert ids == ["QA-ACME-%02d" % i for i in range(1, 13)], ids
            assert w.read(w.CF) == K.checks_12_text().encode("utf-8")
    w = K.make_world(str(tmp_path / "default"))
    assert list(K.ch_map(w.read(w.CF).decode("utf-8"))) == ["QA-ACME-01", "QA-ACME-02", "QA-ACME-03"]


_DRIVER_MODES = ("all-ran", "one-expect-fail", "blocked-02")
_HONEST = {"QA-ACME-01": "Order total: 120.00\n", "QA-ACME-02": "Status: Paid\n", "QA-ACME-03": "Item count: 3\n"}


def _doc_mode(mode):
    """The doc's line for one fake-driver mode: the bullet of the honest run or a row of the mode table."""
    for ln in _doc().split("\n"):
        if ln.startswith("- %s (" % mode) or ln.startswith("| %s |" % mode):
            return ln
    raise AssertionError("claims doc: no fake-driver mode %r" % mode)


def _driven(tmp_path, mode):
    """The kit's fake driver in one mode on a hand-made world: the results lines and the readback texts, both by id."""
    w = _mini(tmp_path, "drv-" + mode)
    assert K.fake_driver(w, mode) == 1
    lines = {ln["id"]: ln for ln in json.loads(w.read(w.RJ).decode("utf-8"))["results"]}
    reads = {cid: w.read(ln["evidence"][1]["path"]).decode("utf-8") for cid, ln in lines.items()}
    return lines, reads


def test_the_driver_modes_of_the_rows_are_modes_of_the_doc_and_each_reads_as_the_doc_says(tmp_path):
    """@claim C-STAGE-13 @claim C-STAGE-34 @claim C-STAGE-35 the rows name exactly three fake-driver modes, `all-ran`, `one-expect-fail`
    and `blocked-02`, each with a line in the doc (the bullet of the honest run or a row of the mode table); the kit's driver
    reads any other word like the honest run, so a typo in a row would pass for it. On a hand-made world the honest run writes
    the three readbacks of the doc, one-expect-fail changes only the first check (observed total 119.00) and blocked-02 only
    the second (blocked, the reason `sign-in needs a human`, observed status null, readback `Sign in required`)."""
    named = sorted({st[1] for _c, row in _all_rows() for st in row["setup"] if st[0] == "driver"})
    assert named == sorted(_DRIVER_MODES), named
    for text in _HONEST.values():
        assert text.strip() in _doc_mode("all-ran")
    assert "119.00" in _doc_mode("one-expect-fail")
    assert all(s in _doc_mode("blocked-02") for s in ("`blocked`", "`sign-in needs a human`", "Sign in required"))
    honest, reads = _driven(tmp_path, "all-ran")
    assert reads == _HONEST
    assert {c: ln["status"] for c, ln in honest.items()} == dict.fromkeys(_HONEST, "ran")
    assert {c: ln["observed"] for c, ln in honest.items()} == {
        "QA-ACME-01": {"total": "120.00"}, "QA-ACME-02": {"status": "Paid"}, "QA-ACME-03": {"count": "3"}}
    one, reads = _driven(tmp_path, "one-expect-fail")
    assert reads == dict(_HONEST, **{"QA-ACME-01": "Order total: 119.00\n"})
    assert (one["QA-ACME-01"]["status"], one["QA-ACME-01"]["observed"]) == ("ran", {"total": "119.00"})
    assert one["QA-ACME-02"] == honest["QA-ACME-02"] and one["QA-ACME-03"] == honest["QA-ACME-03"]
    blk, reads = _driven(tmp_path, "blocked-02")
    assert reads == dict(_HONEST, **{"QA-ACME-02": "Sign in required\n"})
    b2 = blk["QA-ACME-02"]
    assert (b2["status"], b2["reason"], b2["observed"]) == ("blocked", "sign-in needs a human", {"status": None})
    assert blk["QA-ACME-01"] == honest["QA-ACME-01"] and blk["QA-ACME-03"] == honest["QA-ACME-03"]


# ---------------------------------------------------------------------------------------------------------
# The live half seen from outside: which rows each live test starts, and what a tree with a tool missing does. QC and QO
# stay absent at base; these guards read GREEN because the first one stops at the call that would start the rows and the
# second one builds its own trees.
# ---------------------------------------------------------------------------------------------------------
def _record_live(monkeypatch):
    """Stand-ins for the kit's `need` and the engine's `run_live` that write each call down and start nothing, so a live
    test runs up to the point where it would start its rows. Returns (needs, runs)."""
    needs, runs = [], []

    def need(script, tree=None):
        needs.append((script, tree))
        return script

    def run_live(tmp, scen, script, judge=None, extra_steps=None, extra_acts=None, only=None, tree=None):
        runs.append({"claim": scen["claim"], "script": script, "only": only, "judge": judge, "tree": tree,
                     "steps_ok": extra_steps is XSTEPS, "acts_ok": extra_acts is XACTS})

    monkeypatch.setattr(K, "need", need)
    monkeypatch.setattr(P, "run_live", run_live)
    return needs, runs


def _live_tests():
    """The live tests of this file by name; the claim number sits in the name (`test_c_stage_<nn>_...`)."""
    return {n: f for n, f in sorted(globals().items()) if n.startswith("test_c_stage_") and callable(f)}


def test_the_live_tests_start_the_rows_of_their_claim_with_the_steps_and_acts_of_this_file_and_run_each_stored_row_once(
        tmp_path, monkeypatch):
    """@claim C-STAGE-13 @claim C-STAGE-34 @claim C-STAGE-35 each live test asks for QO in the tree under test and then hands the
    engine QC with this file's steps and acts, no judge of its own and the real tree; the row lists of one claim do not overlap
    and together make every row of the scenario and of the stored fixture (13 in one test, 34 in four, 35 in five); no list is
    empty (an empty list would start every row)."""
    needs, runs = _record_live(monkeypatch)
    live = _live_tests()
    assert collections.Counter(n.split("_")[3] for n in live) == {"13": 1, "34": 4, "35": 5}, sorted(live)
    seen = collections.defaultdict(list)
    for name, fn in live.items():
        claim = "C-STAGE-" + name.split("_")[3]
        n0, r0 = len(needs), len(runs)
        fn(tmp_path)
        assert needs[n0:] == [(QOS, None)], (name, needs[n0:])
        assert len(runs) == r0 + 1, name
        got = runs[-1]
        assert (got["claim"], got["script"], got["tree"], got["judge"]) == (claim, QCS, None, None), (name, got)
        assert got["steps_ok"] and got["acts_ok"], name
        assert got["only"] is None or (isinstance(got["only"], list) and len(got["only"]) >= 1), (name, got["only"])
        seen[claim] += [r["name"] for r in SCEN[claim]["rows"]] if got["only"] is None else got["only"]
    assert sorted(seen) == sorted(SCEN)
    for claim in sorted(SCEN):
        names = [r["name"] for r in SCEN[claim]["rows"]]
        assert len(set(names)) == len(names), claim
        assert len(set(seen[claim])) == len(seen[claim]), (claim, "a row runs in two tests")
        assert sorted(seen[claim]) == sorted(names), (claim, sorted(set(names) ^ set(seen[claim])))
        assert [r["name"] for r in P.load(claim, LANE)["rows"]] == names, claim


def _tree_with(tmp_path, name, *files):
    """A folder that holds the named files, each empty: a tree of tools with some of them missing."""
    d = tmp_path / name
    d.mkdir()
    for f in files:
        (d / f).write_text("")
    return str(d)


def test_a_tree_without_qa_owner_or_without_qa_check_reads_red_with_the_name_of_the_missing_script_before_any_row_starts(tmp_path):
    """@claim C-STAGE-13 @claim C-STAGE-34 @claim C-STAGE-35 the live tests ask for both tools before a row starts: a tree with
    no qa_owner.py fails with `script missing: qa_owner.py`, a tree with qa_owner.py and no qa_check.py fails with `script
    missing: qa_check.py`, an empty tree fails on qa_owner.py first, and no world gets built in any of the three."""
    cases = [("only-qc", (QCS,), QOS), ("only-qo", (QOS,), QCS), ("empty", (), QOS)]
    for claim in sorted(SCEN):
        for name, files, missing in cases:
            tree = _tree_with(tmp_path, "tree-%s-%s" % (claim, name), *files)
            run = tmp_path / ("run-%s-%s" % (claim, name))
            run.mkdir()
            with pytest.raises(AssertionError, match="script missing: " + re.escape(missing)):
                _live(claim, run, tree=tree)
            assert os.listdir(str(run)) == [], (claim, name, "a row started")


# ---------------------------------------------------------------------------------------------------------
# The file itself: no check skips, and every test cites the claims it covers.
# ---------------------------------------------------------------------------------------------------------
_NO_SKIP = {"skip", "skipif", "xfail", "importorskip", "skipTest", "SkipTest"}


def _skippers(tree):
    """The names a parsed module uses to skip a check or to expect a failure: attributes, names and imports (words inside
    strings, docstrings and comments do not count)."""
    hits = set()
    for n in ast.walk(tree):
        if isinstance(n, ast.Attribute) and n.attr in _NO_SKIP:
            hits.add(n.attr)
        elif isinstance(n, ast.Name) and n.id in _NO_SKIP:
            hits.add(n.id)
        elif isinstance(n, ast.alias) and n.name.split(".")[-1] in _NO_SKIP:
            hits.add(n.name)
    return sorted(hits)


def test_no_check_of_this_file_or_of_the_kit_and_the_engine_skips_or_expects_a_failure():
    """@claim C-STAGE-13 @claim C-STAGE-34 @claim C-STAGE-35 a check that cannot run must fail, so this file, qa_kit.py and
    qa_proof.py use no skip, skipif, xfail, importorskip or skipTest (read from the syntax tree, so a word inside a docstring
    does not count); the scanner reads each of seven samples that skip or expect a failure as a hit and a text that only
    names the words as none."""
    with open(__file__, encoding="utf-8") as fp:
        assert _skippers(ast.parse(fp.read())) == []
    for mod in (K, P):
        assert _skippers(ast.parse(inspect.getsource(mod))) == [], mod.__name__
    hits = [
        ("pytest.skip('x')", ["skip"]),
        ("@pytest.mark.skipif(True, reason='r')\ndef t(): pass", ["skipif"]),
        ("@pytest.mark.xfail\ndef t(): pass", ["xfail"]),
        ("pytest.importorskip('x')", ["importorskip"]),
        ("self.skipTest('x')", ["skipTest"]),
        ("from pytest import skip", ["skip"]),
        ("raise SkipTest('x')", ["SkipTest"]),
    ]
    for src, want in hits:
        assert _skippers(ast.parse(src)) == want, src
    assert _skippers(ast.parse('"""skip xfail"""\nx = "pytest.skip"  # skipif\n')) == []


_CLAIM_IDS = ("C-STAGE-13", "C-STAGE-34", "C-STAGE-35")
_GENERATED = ("test_verdict_says_no_on_every_stored_mutant", "test_every_doc_mutant_has_a_stored_sample",
              "test_a_verdict_that_accepts_everything_reads_red", "test_a_patch_that_hits_nothing_reads_as_an_error",
              "test_stored_fixture_equals_the_scenario", "test_no_machine_path_in_a_fixture")
# test_every_sample_patch_reads_red runs once over every claim (its body asserts each claim has a sample), so it is not listed.


def test_every_test_of_this_file_cites_its_claims_and_each_claim_has_a_live_test_and_an_offline_test():
    """@claim C-STAGE-13 @claim C-STAGE-34 @claim C-STAGE-35 every test names the claims it covers as `@claim <id>` in its docstring
    and only the three claims of this lane; each claim has at least one live test (named `test_c_stage_<nn>_...` and citing that
    claim alone) and at least one offline test; the generated tests of the offline half run once per claim of the scenario
    (the sample-patch test runs once over every claim and asserts each claim has a sample)."""
    tests = {n: f for n, f in globals().items() if n.startswith("test_") and callable(f)}
    cites = {}
    for n, f in sorted(tests.items()):
        found = re.findall(r"@claim (C-STAGE-\d+)", f.__doc__ or "")
        assert found, n + " cites no claim"
        assert set(found) <= set(_CLAIM_IDS), (n, found)
        cites[n] = set(found)
    assert tuple(sorted(SCEN)) == _CLAIM_IDS
    live = _live_tests()
    for c in _CLAIM_IDS:
        mine = [n for n in live if n.startswith("test_c_stage_%s_" % c[-2:])]
        assert mine, c + ": no live test"
        assert all(cites[n] == {c} for n in mine), (c, "a live test cites another claim")
        assert [n for n, s in cites.items() if c in s and n not in live], c + ": no offline test"
    for n in _GENERATED:
        marks = [m for m in getattr(tests[n], "pytestmark", []) if m.name == "parametrize"]
        assert len(marks) == 1 and marks[0].args == ("claim", sorted(SCEN)), n


# ---------------------------------------------------------------------------------------------------------
# The live path of one row, end to end, with a stand-in for the tool: the stand-in prints one canned line and implements
# nothing of the claims. It lets the real chain (`_live`, the engine's row runner, this file's act and oracle, the
# snapshot and the stored expectation) reach a verdict, so the guards show that chain reads clean on the doc's answer and
# red on each slip, and that a setup step that cannot run raises. Once the real tools exist the live tests run on them.
# ---------------------------------------------------------------------------------------------------------
_STUB_QC = (
    "import os, sys\n"
    "argv = sys.argv[1:]\n"
    "repo = argv[argv.index('--repo') + 1]\n"
    "if '--build' in argv:\n"
    "    sys.stderr.write('stub: no build\\n')\n"
    "    sys.exit(3)\n"
    "%(extra)s\n"
    "sys.stdout.write(%(line)r)\n"
    "sys.exit(%(rc)d)\n"
)
_ROW13C2 = "13c2-no-staging-row"


def _stub_tree(tmp_path, name, line="no_row staging\n", rc=2, extra=""):
    """A tree of two files under `tmp_path`: an empty qa_owner.py and a qa_check.py that exits 3 on `--build` and otherwise
    runs the one statement `extra` (when given), prints the canned `line` and exits `rc`."""
    d = tmp_path / name
    d.mkdir()
    (d / QOS).write_text("")
    (d / QCS).write_text(_STUB_QC % {"extra": extra, "line": line, "rc": rc})
    return str(d)


def test_row_13c2_runs_through_the_live_path_and_reads_clean_on_the_doc_line_and_red_on_each_slip(tmp_path):
    """@claim C-STAGE-13 row 13c2 (no staging row) on a canned stand-in for QC: the line `no_row staging`, exit 2 and nothing
    written read clean; another stage in the line, exit 1, an empty stdout, a folder made in TMPDIR and a file made in REPO
    each read red, and the failure names the row."""
    _live("C-STAGE-13", tmp_path / "w-right", only=[_ROW13C2], tree=_stub_tree(tmp_path, "right"))
    slips = [
        ("other-stage", dict(line="no_row mike-test\n"), "stdout 'no_row mike-test"),
        ("exit-1", dict(rc=1), "exit 1 != 2"),
        ("empty-stdout", dict(line=""), "stdout '' !="),
        ("tmp-folder", dict(extra="os.makedirs(os.path.join(os.environ['TMPDIR'], 'qa-same-set'))"), "snapshot changed"),
        ("repo-file", dict(extra="open(os.path.join(repo, 'ledger.db'), 'w').write('x')"), "snapshot changed"),
    ]
    for name, kw, msg in slips:
        with pytest.raises(AssertionError) as ei:
            _live("C-STAGE-13", tmp_path / ("w-" + name), only=[_ROW13C2], tree=_stub_tree(tmp_path, name, **kw))
        text = str(ei.value)
        assert "1 of 1 rows failed" in text and _ROW13C2 in text and msg in text, (name, text[:400])


def test_a_row_whose_setup_cannot_run_raises_with_the_message_of_the_step_and_is_never_dropped(tmp_path):
    """@claim C-STAGE-13 @claim C-STAGE-34 @claim C-STAGE-35 the first row of each claim that starts with G1, run on a stand-in whose
    QC exits 3 on `--build`, raises `G1: B1 exited 3` out of the live path (the test reads red; no row is skipped or counted)."""
    tree = _stub_tree(tmp_path, "no-build")
    for claim in sorted(SCEN):
        row = next(r["name"] for r in SCEN[claim]["rows"] if r.get("setup") and r["setup"][0][0] == "g1")
        with pytest.raises(AssertionError, match="G1: B1 exited 3"):
            _live(claim, tmp_path / ("w-" + claim), only=[row], tree=tree)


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

# The generated tests carry no docstring of their own: give each the claims it covers and the property it holds.
_CITES = "@claim C-STAGE-13 @claim C-STAGE-34 @claim C-STAGE-35 "
for _fn, _what in (
        (test_verdict_says_no_on_every_stored_mutant,
         "per claim: the stored good observation of each row reads clean under the row's expectation and each stored bad "
         "observation (the modelled effect of a doc mutant or of a planted fault) reads red; at least one of each exists."),
        (test_every_doc_mutant_has_a_stored_sample,
         "per claim: every mutant the claims doc names for it has at least one stored bad observation."),
        (test_a_verdict_that_accepts_everything_reads_red,
         "per claim: a verdict swapped for one that accepts everything fails on the stored bad observations (the checks can "
         "say NO)."),
        (test_a_patch_that_hits_nothing_reads_as_an_error,
         "per claim: an edit whose target text sits nowhere or twice raises instead of changing nothing, and each stored "
         "edit of the rows hits its base text once."),
        (test_stored_fixture_equals_the_scenario,
         "per claim: the stored fixture file holds the bytes this file's scenario writes now (a stale file reads red)."),
        (test_no_machine_path_in_a_fixture,
         "per claim: no stored fixture holds the absolute path of a machine."),
        (test_every_sample_patch_reads_red,
         "every stored bad observation of every row, with the row's expectation, reads red through the verdict, and each "
         "claim has at least one sample.")):
    _fn.__doc__ = _CITES + _what

if __name__ == "__main__":
    P.lane_main(LANE, SCEN)
