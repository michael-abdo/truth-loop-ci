"""Lane qa-owner of the staging QA tests: C-STAGE-28..33 of docs/specs/staging-qa-claims.md (R-STAGE-22, 24, 25).

  C-STAGE-28  prepare refuses with one reason line, in the spec's order, and writes nothing
  C-STAGE-29  the ready list holds the check file's words in file order and nothing of staging
  C-STAGE-30  QO refuses a bad command line with exit 2 and no write; prepare and audit never write
  C-STAGE-31  record refuses in the spec's order, prints the code first and writes no line
  C-STAGE-32  record appends one exact line and shows staging only beside a false positive
  C-STAGE-33  audit reads back the owner's words from MT and CF alone, counts like ring 2, and writes nothing

The live tests run `qa_owner.py` (QO), absent at base, so each reads RED at once (K.need asserts the file; never a
skip). Every row also builds its staging with `qa_check.py`, which is absent at base too. The offline tests read the
stored known-bad fixtures (fixtures/known-bad/<claim>.qa-owner.json): the verdict says NO on every modelled mutant, a
verdict that accepts everything reads red, a patch that hits nothing reads as an error, the stored file equals the
scenario. They hold at base and read GREEN: they exercise the verdicts, never the missing tool.

Run:   nice -n 19 python3 -m pytest -q test_qa_owner_lane.py -p no:cacheprovider --basetemp=<dir>
Regen: python3 test_qa_owner_lane.py --regen
"""
import ast
import datetime
import hashlib
import inspect
import json
import os
import re
import shutil
import sys
import types

import pytest

import qa_kit as K
import qa_proof as P

LANE = "qa-owner"
QOS = "qa_owner.py"
QCS = "qa_check.py"  # every row builds its staging with it (the doc's G1), so the live tests need it too
S = ["--slug", "acme"]
ADP = "@OUT@/adapters"
B1_ARGS = S + ["--build", "--commit", "abcdef1", "--adapters", ADP]
B2_ARGS = S + ["--build", "--commit", "1234567", "--adapters", ADP]
MT_REL = K.World.MT
MT_KEY = "repo/" + MT_REL  # the snapshot key of MT
LG_REL = ".truth/ledger.jsonl"
ZEROS = "0" * 64
PAST = 978307200  # 2001-01-01 00:00:00 UTC: the age the test gives MT and the ledger before it measures a call
IDS = ("QA-ACME-01", "QA-ACME-02", "QA-ACME-03")
LIST_OUT = "QA-ACME-01\nlist_sha256 " + ZEROS + "\n"  # what a prepare that wrongly opens the list prints (a modelled mutant)
REWORD = [["replace", "The status says Paid.", "The status reads Paid."]]
HUMAN_NOTE = "The count needs the owner's phone."
HUMAN_ONLY = [["replace", 'human_only = ""', 'human_only = "%s"' % HUMAN_NOTE, "QA-ACME-03"]]
EXEMPT_TEXT = '\n[[exempt]]\nrequirement = "R-ACME-03"\nreason = "Counted by the Demo phase."\n'
EXEMPT_CF = K.checks_text(blocks=(1, 2)) + EXEMPT_TEXT  # CF minus QA-ACME-03 plus the exempt of 29f


# ---------------------------------------------------------------------------------------------------------
# Oracles: the lines the formulas of the claims doc say, built from the test's own constants and argv words.
# ---------------------------------------------------------------------------------------------------------
def pick(cid="QA-ACME-01", answer="pass", note=None, fh="@PIN:FH@", chs="@PIN:CH1@", build=K.BUILD_ID, lh="@LH@",
         session="s1", slug="acme", drop=(), extra=()):
    """PICK's argv of the doc's table (0.3) after `--repo REPO`; `@LH@` is the hash of the latest PREP, filled at run time."""
    pairs = [("--id", cid), ("--answer", answer), ("--checks-sha256", fh), ("--check-sha256", chs),
             ("--build-id", build), ("--list-sha256", lh), ("--session", session)]
    argv = ["--slug", slug, "record"]
    for flag, val in pairs:
        if flag not in drop:
            argv += [flag, val]
    if note is not None:
        argv += ["--note", note]
    return argv + list(extra)


def pickn(n, answer="pass", **kw):
    """PICK for QA-ACME-0n with that check's own CH."""
    return pick("QA-ACME-0%d" % n, answer, chs="@PIN:CH%d@" % n, **kw)


def _kv(argv):
    it = iter(argv[argv.index("record") + 1:])
    return {flag: next(it) for flag in it}


def want_dict(argv, dv=K.PIN["DV"]):
    """The line's object (claims doc 32): the argv's words, BJ's driver_version, finding by the answer."""
    kv = _kv(argv)
    return {"answer": kv["--answer"], "build_id": kv["--build-id"], "check_sha256": kv["--check-sha256"],
            "checks_file_sha256": kv["--checks-sha256"], "driver_version": dv,
            "finding": "false_positive" if kv["--answer"] == "fail" else "", "id": kv["--id"],
            "list_sha256": kv["--list-sha256"], "note": kv.get("--note", ""), "session": kv["--session"]}


def want_line(argv, dv=K.PIN["DV"]):
    """json.dumps(d, sort_keys=True, separators=(",",":")) plus LF (exact for an ASCII line)."""
    return (json.dumps(want_dict(argv, dv), sort_keys=True, separators=(",", ":")) + "\n").encode("utf-8")


def hl_bytes(w, cid, answer, note, finding, session="s1"):
    """HL(id, answer, note, finding) of the doc's 1.7: one line the test appends to MT by hand."""
    cf = w.read(w.CF).decode("utf-8")
    d = {"answer": answer, "build_id": K.BUILD_ID, "check_sha256": K.ch_map(cf)[cid], "checks_file_sha256": K.fh(cf),
         "driver_version": K.PIN["DV"], "finding": finding, "id": cid, "list_sha256": getattr(w, "lh", None) or ZEROS,
         "note": note, "session": session}
    return (json.dumps(d, sort_keys=True, separators=(",", ":")) + "\n").encode("utf-8")


# ---------------------------------------------------------------------------------------------------------
# What a test reads from outside: QO's no-write snapshot (the kit's snapshot of REPO and OUT, the cwd's file list,
# the st_mtime_ns of MT and of the ledger), MT's bytes and the ledger's count of each op.
# ---------------------------------------------------------------------------------------------------------
def _read(path):
    if not os.path.isfile(path):
        return None
    with open(path, "rb") as fp:
        return fp.read()


def _ops(w):
    cnt = {}
    raw = _read(w.p(LG_REL))
    for ln in (raw.decode("utf-8").split("\n") if raw else []):
        if ln.strip():
            try:
                op = json.loads(ln).get("op")
            except ValueError:
                op = "unreadable"
            cnt[str(op)] = cnt.get(str(op), 0) + 1
    return cnt


def _state(w):
    mt = {}
    for rel in (MT_REL, LG_REL):
        path = w.p(rel)
        mt[rel] = os.stat(path).st_mtime_ns if os.path.isfile(path) else None
    return {"snap": K.snapshot(w.repo, w.out), "cwd": sorted(os.listdir(w.cwd)), "mt": mt, "ops": _ops(w),
            "mtb": _read(w.p(MT_REL))}


def _changed(a, b, skip_mt=False):
    skip = {MT_KEY} if skip_mt else set()
    out = [list(c) for c in K.snap_diff(a["snap"], b["snap"], lambda rel: rel in skip)]
    if a["cwd"] != b["cwd"]:
        out.append(["cwd", ",".join(b["cwd"])])
    for rel in sorted(a["mt"]):
        if skip_mt and rel == MT_REL:
            continue
        if a["mt"][rel] != b["mt"][rel]:
            out.append(["mtime", rel])
    return out


def _age(w):
    """MT and the ledger get a past modification time, so any later write shows in st_mtime_ns."""
    for rel in (MT_REL, LG_REL):
        path = w.p(rel)
        if os.path.isfile(path):
            os.utime(path, (PAST, PAST))


def _lh(w, args):
    if any("@LH@" in x for x in args):
        lh = getattr(w, "lh", None)
        assert lh, "the row names @LH@ but no PREP ran in its setup"
        return [x.replace("@LH@", lh) for x in args]
    return list(args)


def _qo_run(w, args, with_repo=True, env=None):
    argv = [sys.executable, "-I", K.script_path(QOS, w.tree)]
    if with_repo:
        argv += ["--repo", w.repo]
    e = w.env()
    e.update(env or {})
    return K.run_cmd(argv + list(args), w.cwd, e)


def read_fields(s0, s1, out, staging_delta, err=""):
    """The fields a row pins about one call, read from the two states the test took and from the streams (never from
    QO): `code`, `bad_lines` and the `staging` count read stdout; `recorded_printed` and `audit_printed` read both streams."""
    m0, m1 = s0["mtb"], s1["mtb"]
    lines = out.split("\n")
    return {"code": (out.split() or [""])[0],
            "mt_present": m1 is not None,
            "mt_lines": 0 if m1 is None else m1.count(b"\n"),
            "mt_sha_unchanged": m0 == m1,
            "mt_mtime_unchanged": s0["mt"][MT_REL] == s1["mt"][MT_REL],
            "mt_prefix_kept": m0 is None or (m1 is not None and m1.startswith(m0)),
            "ledger_ops_unchanged": s0["ops"] == s1["ops"],
            "staging_delta": staging_delta,
            "recorded_printed": "recorded" in out + err,
            "audit_printed": any(ln.startswith("audit ") for ln in lines + err.split("\n")),
            "bad_lines": sorted(ln for ln in lines if re.fullmatch(r"bad_line [0-9]+", ln))}


def _observe(w, args, with_repo=True, skip_mt=False, env=None):
    """One QO run seen from outside; the fields are read by the test from disk, never by QO."""
    args = _lh(w, args)
    _age(w)
    n0 = len(w.ledger_rows("staging"))
    s0 = _state(w)
    r = _qo_run(w, args, with_repo, env)
    s1 = _state(w)
    f = read_fields(s0, s1, r.out, len(w.ledger_rows("staging")) - n0, r.err)
    r.obs_extra = {"changed": _changed(s0, s1, skip_mt), "fields": f}
    r.s0, r.s1 = s0, s1
    return r


def act_qox(w, *args):
    return _observe(w, args)


def act_qoxr(w, *args):
    """QO run with no --repo at all (30f)."""
    return _observe(w, args, with_repo=False)


STAGING_WORDS = ("png", "run-", "120.00")  # 32a: neither stream of a pass holds one of them
QUOTE_ESCAPE = b'"note":"say \\"hi\\""'  # 32d: how a line holds the note say "hi"


def rec_fields(args, out, err, m0, m1, dv, first32a):
    """What 32 pins about one record call, from MT's bytes before (m0) and after (m1), both streams, BJ's driver_version
    and the bytes of 32a's line: pure, so a test can hand it good and bad data and watch every field say yes and no."""
    kv = _kv(args)
    new = m1[len(m0):] if m1.startswith(m0) else b""
    f = {"before_lines": m0.count(b"\n"),
         "has_quote_escape": QUOTE_ESCAPE in new,
         "appended_exact": m1 == m0 + want_line(args, dv),
         "first_is_32a": m1.split(b"\n")[0] + b"\n" == first32a}
    try:
        f["appended_roundtrip"] = new.endswith(b"\n") and new.count(b"\n") == 1 and \
            json.loads(new.decode("utf-8")) == want_dict(args, dv)
    except ValueError:
        f["appended_roundtrip"] = False
    f["no_staging_words"] = not any(t in out + err for t in STAGING_WORDS)
    others = [c for c in IDS if c != kv["--id"]]
    f["other_checks_absent"] = not any(o + "." in out for o in others) and \
        (kv["--id"] == "QA-ACME-01" or "120.00" not in out)
    return f


def act_rec(w, *args, dv=K.PIN["DV"]):
    """A record that should succeed: MT is the one file allowed to change; the line is measured against the formula."""
    K.need(QOS, w.tree)
    args = P.fill(_lh(w, args), w)
    r = _observe(w, args, skip_mt=True)
    first32a = want_line(P.fill(_lh(w, pickn(1)), w), dv)
    r.obs_extra["fields"].update(rec_fields(args, r.out, r.err, r.s0["mtb"] or b"", r.s1["mtb"] or b"", dv, first32a))
    return r


def _sibling(w, tag="base"):
    """CHECKS_A after G1 and PREP in a second REPO (the 29a stdout the rows of 29 compare with)."""
    w2 = K.make_world(os.path.join(os.path.dirname(w.base), os.path.basename(w.base) + "-" + tag))
    w2.tree = w.tree
    st_g1(w2)
    r = P.qo_prep(w2)
    assert r.rc == 0, "the sibling PREP exited %d: %r" % (r.rc, r)
    return r


# ---------------------------------------------------------------------------------------------------------
# C-STAGE-29's reading of the list: P, L, the span of each check, the markers, the link, the numbered steps.
# ---------------------------------------------------------------------------------------------------------
FACT_KEYS = ("ends_lf", "l_ok", "spans_ok", "markers_in_spans", "one_link_each", "steps_numbered", "notes_ok",
             "exempts_ok", "no_png_observed_run", "no_count_tokens")
LIST_LABEL = "list_sha256 "  # the words L opens with (claims doc 29, Predicate)
FORBIDDEN29 = ("png", "observed", "run-")  # the staging words P never holds (29's Predicate and 29b)
COUNTS29 = ("checks=", "pass=", "fail=", "blocked=")  # the count words P never holds (29's Predicate and 29b)
PAID_REF = "ZQXJ7"  # a value the paid-in-full mode makes (the doc's 0.3 table) that 29c finds nowhere in PREP's output


def _link(c):
    first_open = next(s for s in c["steps"] if s.get("do") == "open")
    return K.STAGE_URL + first_open["at"]


def _has_token(pre, j):
    """The decimal j bounded by the line start, a space, `.`, `)` or `:` (claims doc 29, Scope)."""
    return re.search(r"(?:^|[ .):])%d[ .):]" % j, pre) is not None


def _steps_ok(span, plain):
    """The Formal's last clause: the line holding plain_j holds the token j before plain_j, and these lines come in j
    order. Two steps may share a line when they stand in j order on it (the claim names lines, not one step per line)."""
    lines = span.split("\n")
    last = (-1, -1)  # the line and the end column of the step before
    for j, text in enumerate(plain, 1):
        idx = next((i for i, ln in enumerate(lines) if text in ln), None)
        if idx is None:
            return False
        col = lines[idx].index(text)
        lo = last[1] if idx == last[0] else 0  # on a shared line the token stands between the two steps
        if (idx, col) < last or not _has_token(lines[idx][lo:col], j):
            return False
        last = (idx, col + len(text))
    return True


def layout(out, cf_text):
    """(P, L, spans) of one stdout under the claim's Formal; spans = {id: (start, end)}, None when a marker is missing."""
    cf = K.parse_checks(cf_text)
    chs = K.ch_map(cf_text)
    s = out[:-1] if out.endswith("\n") else out
    cut = s.rfind("\n")
    p, l = s[:cut + 1], s[cut + 1:]
    firsts = []
    for c in cf["check"]:
        offs = [p.find(m) for m in (c["id"], chs[c["id"]], c["expect_text"])]
        if min(offs) < 0:
            return p, l, None
        firsts.append(min(offs))
    if not firsts or firsts != sorted(set(firsts)):
        return p, l, None
    ends = firsts[1:]
    ex = [p.find(e["requirement"], firsts[-1]) for e in cf.get("exempt", [])]
    ex = [o for o in ex if o >= 0]
    ends.append(min(ex) if ex else len(p))
    return p, l, {c["id"]: (a, b) for c, a, b in zip(cf["check"], firsts, ends)}


def facts29(out, cf_text):
    """Every part of the Predicate of C-STAGE-29 that a stdout can show, as booleans the rows pin."""
    cf = K.parse_checks(cf_text)
    chs = K.ch_map(cf_text)
    f = {k: False for k in FACT_KEYS}
    f["ends_lf"] = out.endswith("\n")
    p, l, spans = layout(out, cf_text)
    f["spans_ok"] = spans is not None  # every check holds a marker and the first markers lie in CF order
    f["l_ok"] = f["ends_lf"] and l == LIST_LABEL + K.sha(p)
    f["no_png_observed_run"] = not any(t in out for t in FORBIDDEN29)  # grep -c -E 'png|observed|run-' prints 0
    f["no_count_tokens"] = not any(t in out for t in COUNTS29)
    if spans is None:
        return f
    ok_m = ok_l = ok_s = ok_n = True
    for c in cf["check"]:
        a, b = spans[c["id"]]
        span = p[a:b]
        for m in (c["id"], chs[c["id"]], c["expect_text"]):
            for mm in re.finditer(re.escape(m), p):
                ok_m = ok_m and a <= mm.start() and mm.end() <= b
        ok_l = ok_l and _link(c) in span and span.count("https://") == 1
        ok_s = ok_s and _steps_ok(span, c["plain"])
        ok_n = ok_n and (not c["human_only"].strip() or c["human_only"] in span)
    last = cf["check"][-1]
    after = max(p.rfind(m) + len(m) for m in (last["id"], chs[last["id"]], last["expect_text"]))
    f["markers_in_spans"], f["one_link_each"], f["steps_numbered"], f["notes_ok"] = ok_m, ok_l, ok_s, ok_n
    f["exempts_ok"] = all(p.find(e["requirement"], after) >= 0 and p.find(e["reason"], after) >= 0
                          for e in cf.get("exempt", []))
    return f


def g_diff_ok(out, cf_text, base_out):
    """29g: the new FH and CH(QA-ACME-03) replaced by their CHECKS_A values and L dropped; the line list equals 29a's
    (without L) plus one contiguous run of inserted lines that sits inside span(QA-ACME-03) and holds the note."""
    p, _l, spans = layout(out, cf_text)
    if spans is None:
        return False
    norm = out.replace(K.fh(cf_text), K.PIN["FH"]).replace(K.ch_map(cf_text)["QA-ACME-03"], K.PIN["CH3"])[:len(p)]
    new = norm.split("\n")[:-1]
    pb, _lb, _sb = layout(base_out, K.checks_text())
    base = pb.split("\n")[:-1]
    k = len(new) - len(base)
    if k < 1:
        return False
    a3, b3 = spans["QA-ACME-03"]
    for i in range(len(base) + 1):
        if new[:i] == base[:i] and new[i + k:] == base[i:]:
            run = new[i:i + k]
            start = sum(len(x) + 1 for x in new[:i])
            end = start + sum(len(x) + 1 for x in run)
            if a3 <= start and end <= b3 and any(HUMAN_NOTE in x for x in run):
                return True
    return False


def fields29(variant, r, cf_text, base=None):
    """Every field one 29 row pins, read from one stdout. `r` stands for the run (it needs `out`, `err` and `out_b`);
    `base` stands for 29a's run, which rows c, e and g compare with. The live act and the stored mutants both take their
    fields through this one function, so a fixture and a real run read the claim the same way."""
    f = facts29(r.out, cf_text)
    if variant == "c":
        f["no_zqxj7"] = PAID_REF not in r.out  # 29c names PREP's stdout, so stderr stays out of this field
        f["same_as_29a"] = r.out_b == base.out_b
    elif variant == "e":
        p, l, spans = layout(r.out, cf_text)
        a, b = spans["QA-ACME-02"] if spans else (0, 0)
        f["span02_has_new_hash"] = K.PIN["CH2_REWORD"] in p[a:b]
        f["span02_has_new_text"] = "The status reads Paid." in p[a:b]
        f["old_text_absent"] = "The status says Paid." not in r.out
        f["l_differs_from_29a"] = l != layout(base.out, K.checks_text())[1]
    elif variant == "f":
        f["no_third_span"] = "QA-ACME-03" not in r.out and all(i in r.out for i in IDS[:2])
    elif variant == "g":
        f["diff_ok"] = g_diff_ok(r.out, cf_text, base.out)
    return f


def act_p29(w, variant):
    """PREP once, read the list (29a, b, c, e, f, g); the sibling REPO supplies 29a's stdout where a row compares."""
    r = _observe(w, S + ["prepare"])
    cf_text = w.read(w.CF).decode("utf-8")
    base = _sibling(w) if variant in ("c", "e", "g") else None
    r.obs_extra["fields"].update(fields29(variant, r, cf_text, base))
    return r


def act_p29d(w):
    """29d: byte-equal across two runs, across TZ=UTC and TZ=Pacific/Auckland, and after a second driver run and GS."""
    r1 = _observe(w, S + ["prepare"])
    r2 = _qo_run(w, S + ["prepare"])
    ru = _qo_run(w, S + ["prepare"], env={"TZ": "UTC"})
    rn = _qo_run(w, S + ["prepare"], env={"TZ": "Pacific/Auckland"})
    K.fake_driver(w, "all-ran")
    gs = w.GS()
    r3 = _qo_run(w, S + ["prepare"])
    f = r1.obs_extra["fields"]
    f["all_exit_0"] = all(x.rc == 0 for x in (r1, r2, ru, rn, r3))
    f["twice_equal"] = r1.out_b == r2.out_b
    f["tz_equal"] = r1.out_b == ru.out_b == rn.out_b
    f["rerun_green"] = gs.rc == 0 and 2 in K.run_numbers(w)
    f["after_rerun_equal"] = r1.out_b == r3.out_b
    return r1


def act_p28h(w):
    """28h: after the evidence file moved, a second PREP; exit 0 and byte-equal stdout with the first (made in the setup)."""
    r = _observe(w, S + ["prepare"])
    f = r.obs_extra["fields"]
    f["first_exit_0"] = getattr(w, "prep_rc", None) == 0
    f["same_stdout"] = r.out_b == getattr(w, "prep_out", None)
    return r


def act_recb(w, *args):
    """32e: the same record, measured against BJ's driver_version of the build whose fake.md carries the `!`."""
    return act_rec(w, *args, dv=K.PIN["DV_BANG"])


XACTS = {"qox": act_qox, "qoxr": act_qoxr, "rec": act_rec, "recb": act_recb, "p29": act_p29, "p29d": act_p29d,
         "p28h": act_p28h}


# ---------------------------------------------------------------------------------------------------------
# Setup steps of this lane. The engine hands a lane step its arguments unfilled, so each fills its own paths.
# ---------------------------------------------------------------------------------------------------------
def st_gsx(w, want):
    """GS once: exit 0 and one new staging row with status pass, or one new row with status fail."""
    n0 = len(w.ledger_rows("staging"))
    r = w.GS()
    rows = w.ledger_rows("staging")
    assert len(rows) == n0 + 1, "GS added %d staging rows: %r" % (len(rows) - n0, r)
    assert rows[-1].get("status") == want, "GS row status %r, want %r: %r" % (rows[-1].get("status"), want, r)
    assert (r.rc == 0) == (want == "pass"), "GS exit %d for a %s row" % (r.rc, want)


def st_g1(w):
    """G1 (the doc's 0.3): B1, the fake driver in mode all-ran, then GS (exit 0, a staging row with status pass)."""
    K.write_br(w, "ok")
    b1 = w.qc(*P.fill(B1_ARGS, w))
    assert b1.rc == 0, "G1: B1 exited %d: %r" % (b1.rc, b1.out)
    K.fake_driver(w, "all-ran")
    st_gsx(w, "pass")


def st_prep(w):
    r = P.qo_prep(w)
    w.prep_out, w.prep_rc = r.out_b, r.rc


def st_pick(w, cid, answer, note=None, session="s1"):
    r = P.qo_pick(w, cid, answer, note=note, session=session)
    assert r.rc == 0, "PICK(%s, %s) exited %d: %r" % (cid, answer, r.rc, r)


def st_pickv(w, cid, answer, note, session):
    """33o-33q: PICK with a `--session` or a `--note` that holds whitespace, each passed as one argv word. `record` exits
    0 and MT gains exactly one line that holds those words as given: the setup fact the row asserts before the audit, so
    no row passes on a setup that never stored the whitespace."""
    before = _read(w.p(MT_REL)) or b""
    r = P.qo_pick(w, cid, answer, note=note, session=session)
    assert r.rc == 0, "PICK(%s, %s) with the session %r and the note %r exited %d: %r" % (cid, answer, session, note, r.rc, r)
    got = _read(w.p(MT_REL)) or b""
    tail = got[len(before):]
    assert got.startswith(before) and tail.endswith(b"\n") and tail.count(b"\n") == 1, "record added %r to MT, not one line" % (tail,)
    d = json.loads(tail.decode("utf-8"))
    want = {"id": cid, "answer": answer, "session": session, "note": note or "",
            "finding": "false_positive" if answer == "fail" else ""}
    held = {k: d.get(k) for k in want}
    assert held == want, "MT's new line holds %r, not the words as given %r" % (held, want)


def st_rm(w, rel):
    os.remove(w.p(P.fill(rel, w)))


def st_append(w, rel, text):
    with open(w.p(rel), "ab") as fp:
        fp.write(P.fill(text, w).encode("utf-8"))


def st_b2(w):
    """B2 (the doc's 1.7): BR mode other, then B1's command with `--commit 1234567`; BJ's build_id becomes 1234567."""
    K.write_br(w, "other")
    r = w.qc(*P.fill(B2_ARGS, w))
    assert r.rc == 0, "B2 exited %d: %r" % (r.rc, r.out)
    assert json.loads(w.read(w.BJ).decode("utf-8"))["build_id"] == "1234567", "B2 left BJ's build_id as it was"


HPR_WORDS = ["--slug", "acme", "gate", "--stage", "staging", "--checker", "qa_check.py", "--status", "pass",
             "--input", "CF", "--input", "BJ", "--input", "RJ", "--input", "EJ"]  # the doc's HPR; CF.. name the files


def st_hpr(w):
    """HPR: a pass row over CF, BJ, RJ and EJ written by hand with LG."""
    n0 = len(w.ledger_rows("staging"))
    files = {"CF": w.CF, "BJ": w.BJ, "RJ": w.RJ, "EJ": w.EJ}
    r = w.lg(*[files.get(x, x) for x in HPR_WORDS])
    assert r.rc == 0, "HPR exited %d: %r" % (r.rc, r.out)
    assert len(w.ledger_rows("staging")) == n0 + 1, "HPR wrote no staging row"


def st_hpr_part(w, *keys):
    """A pass row written by hand with LG over only the named inputs among CF, BJ, RJ and EJ (HPR with fewer than four)."""
    n0 = len(w.ledger_rows("staging"))
    files = {"CF": w.CF, "BJ": w.BJ, "RJ": w.RJ, "EJ": w.EJ}
    assert keys and set(keys) <= set(files), keys
    words = HPR_WORDS[:HPR_WORDS.index("--input")]
    for k in keys:
        words += ["--input", files[k]]
    r = w.lg(*words)
    assert r.rc == 0, "HPR (%s) exited %d: %r" % (",".join(keys), r.rc, r.out)
    assert len(w.ledger_rows("staging")) == n0 + 1, "HPR (%s) wrote no staging row" % ",".join(keys)


def lgw_words(status):
    """The doc's 28a and 28g command for the slug widget, CF named by its letters (`--input CF`)."""
    return ["--slug", "widget", "gate", "--stage", "staging", "--checker", "qa_check.py", "--status", status,
            "--input", "CF"]


def st_lgw(w, status):
    """A staging gate row for the slug widget, written by hand with LG over CF."""
    n0 = len(w.ledger_rows("staging"))
    r = w.lg(*[w.CF if x == "CF" else x for x in lgw_words(status)])
    rows = w.ledger_rows("staging")
    assert len(rows) == n0 + 1, "LG wrote no staging row for the slug widget: %r" % (r,)
    assert rows[-1].get("slug") == "widget" and rows[-1].get("status") == status, "the widget row reads %r" % (rows[-1],)


def st_hl(w, cid, answer, note, finding):
    with open(w.p(MT_REL), "ab") as fp:
        fp.write(hl_bytes(w, cid, answer, note, finding))


def st_mtedit(w, ops):
    """Edit MT by its lines (1-based): replace(k, old, new) | brace(k, text: inserted after the line's `{`) | append(text)."""
    lines = w.read(MT_REL).decode("utf-8").split("\n")
    for op in ops:
        if op[0] == "append":
            lines.insert(len(lines) - 1, op[1])
            continue
        k = op[1]
        if op[0] == "replace":
            assert lines[k - 1].count(op[2]) == 1, "MT line %d holds %r %d times" % (k, op[2], lines[k - 1].count(op[2]))
            lines[k - 1] = lines[k - 1].replace(op[2], op[3])
        elif op[0] == "brace":
            assert lines[k - 1].startswith("{")
            lines[k - 1] = "{" + op[2] + lines[k - 1][1:]
        else:
            raise AssertionError("unknown MT edit %r" % (op[0],))
    w.write(MT_REL, "\n".join(lines).encode("utf-8"))


def st_moveout(w):
    """33i: BJ, RJ, EJ, RUN(1), CFG, the ledger file and the ledger database leave REPO (for OUT)."""
    dst = os.path.join(w.out, "moved")
    os.makedirs(dst, exist_ok=True)
    moved = 0
    for rel in (w.BJ, w.RJ, w.EJ, ".truth/qa/acme/staging/run-1", w.CFG, LG_REL, ".truth/ledger.db"):
        if os.path.lexists(w.p(rel)):
            os.rename(w.p(rel), os.path.join(dst, rel.replace("/", "__")))
            moved += 1
    assert moved >= 6, "only %d of the seven paths of 33i existed" % moved


def st_restore_fake(w):
    """32e: fake.md back to `fake driver` plus LF (the `!` of the build goes)."""
    K.write_fake_adapters(w.out)


def st_plant_x(w):
    """30g: the slug `../x` reaches docs/x-checks.toml and .truth/x/mike-test.jsonl; CHECKS_A and P3's MT bytes go there."""
    w.write("docs/x-checks.toml", w.read(w.CF))
    w.write(".truth/x/mike-test.jsonl", b"".join(want_line(P.fill(_lh(w, pickn(n)), w)) for n in (1, 2, 3)))


XSTEPS = {"g1": st_g1, "gsx": st_gsx, "prep": st_prep, "pick": st_pick, "pickv": st_pickv, "rm": st_rm, "append": st_append,
          "b2": st_b2, "hpr": st_hpr, "hpr_part": st_hpr_part, "lgw": st_lgw, "hl": st_hl, "mtedit": st_mtedit,
          "moveout": st_moveout, "restore_fake": st_restore_fake, "plant_x": st_plant_x}

# ---------------------------------------------------------------------------------------------------------
# The scenarios: one table of rows per claim. A row holds its setup, its act, its expectation, one good observation
# and the bad observations of the doc's mutants (and a few more). The verdict reads them offline from the stored
# fixtures; the live tests run the same rows on a fresh REPO with the real tools.
# ---------------------------------------------------------------------------------------------------------
SCEN = {}
CHECKS_A = K.checks_text()
PAID_IN_FULL = {"QA-ACME-01": "120.00", "QA-ACME-02": "Paid in full (ref ZQXJ7)", "QA-ACME-03": "3"}
RUN1 = ".truth/qa/acme/staging/run-1"
# FP of the doc's 1.7: G1, PREP, PICK(QA-ACME-01, pass), PICK(QA-ACME-02, fail) with the note `wrong status`, PICK(QA-ACME-03, pass)
FP_SETUP = [["g1"], ["prep"], ["pick", "QA-ACME-01", "pass"], ["pick", "QA-ACME-02", "fail", "wrong status"],
            ["pick", "QA-ACME-03", "pass"]]


def mf(exp, **changes):
    """The row's pinned `fields` with `changes` applied; a key the row does not pin stays out of the mutant."""
    fl = dict(exp.get("fields", {}))
    for k, v in changes.items():
        if k in fl:
            fl[k] = v
    return fl


def mk(name, act, exp, setup=(), muts=(), world=None, plain=False, good=None):
    kw = {"world": world} if world else {}
    if good:
        kw["good"] = good
    return (P.R if plain else P.RF)(name, act, exp, setup=setup, mut=list(muts), **kw)


def listed(name):
    """A mutant that opens the list where the claim wants a refusal."""
    return (name, {"rc": 0, "out": LIST_OUT})


def says(name, why):
    """A mutant that refuses with another reason."""
    return (name, {"rc": 2, "out": "staging_not_green %s\n" % why})


def hdr(a, p, f, fp, n=3):
    return "audit checks=%d answered=%d pass=%d fail=%d false_positive=%d" % (n, a, p, f, fp)


def aud(first, *lines):
    return "\n".join((first,) + lines) + "\n"


def F30(mt=False, audit=False, rec=False):
    """What 30's refusal rows pin beside the exit and the snapshot: MT absent, no `audit ` line and no `recorded` on either stream."""
    return {"mt_present": mt, "audit_printed": audit, "recorded_printed": rec}


# --- C-STAGE-28 -------------------------------------------------------------------------------------------
def reason_err(why):
    return ("reason_on_stderr", {"rc": 2, "out": "", "err": "staging_not_green %s\n" % why})


def refuse28(why):
    return {"exit": 2, "stdout": "staging_not_green %s\n" % why, "stderr_empty": True, "unchanged": True,
            "fields": {"staging_delta": 0, "mt_present": False}}


def clear28(**fields):
    return {"exit": 0, "no_text": "staging_not_green", "contains": ["list_sha256 "], "unchanged": True,
            "fields": dict({"staging_delta": 0, "mt_present": False}, **fields)}


# R-STAGE-22: a staging row stores four input hashes (CF, BJ, RJ, EJ). A hand-written pass row that holds fewer reads stale.
# The doc's Check lines name no such row (spec line 73 and R-STAGE-22 do), so these two rows sit beside the doc's cases.
THIN28 = ("28c-hand-row-over-cf-alone", "28c-hand-row-over-three-of-four")


def _c28():
    prep = ["qox"] + S + ["prepare"]
    g1 = [["g1"]]
    fail = [["build"], ["driver", "one-expect-fail"], ["gsx", "fail"]]

    def hp(mode):
        return [["build"], ["driver", mode], ["hpr"]]

    def refuse(name, setup, why, *muts):
        return mk(name, prep, refuse28(why), setup, [reason_err(why)] + list(muts))

    e28h = {"exit": 0, "unchanged": True, "fields": {"first_exit_0": True, "same_stdout": True}}
    e28i = clear28(ledger_ops_unchanged=True)
    rows = [
        refuse("28a-fresh", [], "no_row"),
        refuse("28a-widget", [["lgw", "pass"]], "no_row", listed("widget_row_counted")),
        refuse("28b", fail, "failed"),
        refuse("28c-reword", g1 + [["cf", REWORD]], "stale"),
        refuse("28c-b2", g1 + [["b2"]], "stale", listed("stale_on_cf_alone")),
        refuse("28c-ej", g1 + [["rm", K.World.EJ]], "stale", listed("stale_on_cf_alone")),
        refuse("28c-rj", g1 + [["append", K.World.RJ, "\n"]], "stale", listed("stale_on_cf_alone")),
        refuse("28d", hp("stale-header"), "stale", listed("build_id_test_skipped")),
        refuse("28e-blocked", hp("blocked-02"), "not_all_pass"),
        refuse("28e-expect", hp("one-expect-fail"), "not_all_pass", listed("not_all_pass_status_only")),
        refuse("28f-1", fail + [["cf", REWORD]], "failed", says("stale_before_failed", "stale")),
        refuse("28f-2", hp("blocked-02") + [["cf", REWORD]], "stale",
               says("not_all_pass_before_stale", "not_all_pass")),
        refuse("28g-1", g1 + [["driver", "one-expect-fail"], ["gsx", "fail"]], "failed", listed("first_row_as_latest")),
        mk("28g-2", prep, clear28(),
           [["build"], ["driver", "one-expect-fail"], ["gsx", "fail"], ["driver", "all-ran"], ["gsx", "pass"]],
           [says("first_row_as_latest", "failed")]),
        mk("28g-3", prep, clear28(), g1 + [["lgw", "fail"]], [says("widget_row_counted", "failed")]),
        mk("28h", ["p28h"], e28h, g1 + [["prep"], ["write", RUN1 + "/QA-ACME-01.png", "x\n"]],
           [("rehashes_each_evidence_file", {"rc": 2, "out": "staging_not_green stale\n",
                                             "fields": mf(e28h, same_stdout=False)})]),
        refuse(THIN28[0], [["build"], ["driver", "all-ran"], ["hpr_part", "CF"]], "stale",
               listed("staging_test_skips_the_four_input_count")),
        refuse(THIN28[1], [["build"], ["driver", "all-ran"], ["hpr_part", "CF", "BJ", "RJ"]], "stale",
               listed("staging_test_skips_the_four_input_count")),
        mk("28i", prep, e28i, g1,
           [("prepare_writes_a_ledger_row", {"changed": [["file", "repo/" + LG_REL]],
                                             "fields": mf(e28i, staging_delta=1, ledger_ops_unchanged=False)}),
            ("prepare_creates_mt", {"changed": [["file", MT_KEY]], "fields": mf(e28i, mt_present=True)})]),
    ]
    return P.scen("C-STAGE-28", LANE,
                  ["first_row_as_latest", "stale_on_cf_alone", "build_id_test_skipped", "not_all_pass_status_only",
                   "reason_on_stderr", "widget_row_counted", "stale_before_failed", "not_all_pass_before_stale",
                   "rehashes_each_evidence_file", "prepare_writes_a_ledger_row", "prepare_creates_mt"], rows)


# --- C-STAGE-29 -------------------------------------------------------------------------------------------
def model29(cf_text, fault=None, run=1):
    """What a correct QO prints for this CF (the doc's words and nothing else); `fault` plants one named defect. The
    faults feed the stored mutants of 29, whose fields the claim's own reading (`facts29`) measures from this text."""
    cf = K.parse_checks(cf_text)
    chs = K.ch_map(cf_text)
    lines = ["run=%d" % run] if fault == "run_header_line" else []
    for c in cf["check"]:
        lines.append("%s %s" % (c["id"], chs[c["id"]]))
        for j, text in enumerate(c["plain"], 1):
            lines.append("  " + text if fault == "steps_unnumbered" else "  %d. %s" % (j, text))
        lines.append("  open " + _link(c))
        lines.append("  expect: " + c["expect_text"])
        if c["human_only"].strip():
            lines.append("  note: " + c["human_only"])
        elif fault == "empty_human_only_line":
            lines.append("  human_only:")
        if fault == "observed_value_in_block":
            lines.append("  observed: " + PAID_IN_FULL[c["id"]])
    if fault != "exempts_left_out":
        lines += ["exempt %s: %s" % (e["requirement"], e["reason"]) for e in cf.get("exempt", [])]
    p = "".join(x + "\n" for x in lines)
    h = K.sha(p + LIST_LABEL if fault == "hash_over_p_plus_label" else p[:-1] if fault == "p_without_final_lf" else p)
    return p + LIST_LABEL + h + "\n"


def _c29():
    g1 = [["g1"]]
    allt = {k: True for k in FACT_KEYS}
    base = model29(CHECKS_A)
    cf_g = P.apply_ops(CHECKS_A, HUMAN_ONLY)

    def run(out):
        return types.SimpleNamespace(out=out, err="", out_b=out.encode("utf-8"))

    def meas(exp, name, out, variant, cf=CHECKS_A, against=None):
        """A mutant that prints `out`; the fields the row pins are the claim's reading of that text, taken through the
        `fields29` the live act uses. `against` stands for 29a's stdout where the row compares with it."""
        f = fields29(variant, run(out), cf, against and run(against))
        fl = dict(exp["fields"])
        fl.update({k: f[k] for k in f if k in fl})
        return (name, {"rc": 0, "out": out, "fields": fl})

    e29a = {"exit": 0, "unchanged": True, "fields": dict(allt)}
    e29b = {"exit": 0, "fields": {"no_png_observed_run": True, "no_count_tokens": True}}
    e29c = {"exit": 0, "fields": dict(allt, no_zqxj7=True, same_as_29a=True)}
    e29d = {"exit": 0, "fields": {"all_exit_0": True, "twice_equal": True, "tz_equal": True, "rerun_green": True,
                                  "after_rerun_equal": True}}
    e29e = {"exit": 0, "fields": dict(allt, span02_has_new_hash=True, span02_has_new_text=True, old_text_absent=True,
                                      l_differs_from_29a=True)}
    e29f = {"exit": 0, "fields": dict(allt, no_third_span=True)}
    e29g = {"exit": 0, "fields": dict(allt, diff_ok=True)}
    paid = model29(CHECKS_A, "observed_value_in_block")
    r1, r2 = model29(CHECKS_A, "run_header_line", 1), model29(CHECKS_A, "run_header_line", 2)
    gbad = model29(cf_g, "empty_human_only_line")
    rows = [
        mk("29a", ["p29", "a"], e29a, g1,
           [meas(e29a, "hash_over_p_plus_label", model29(CHECKS_A, "hash_over_p_plus_label"), "a"),
            meas(e29a, "p_without_final_lf", model29(CHECKS_A, "p_without_final_lf"), "a"),
            meas(e29a, "steps_unnumbered", model29(CHECKS_A, "steps_unnumbered"), "a")]),
        mk("29b", ["p29", "b"], e29b, g1,
           [meas(e29b, "png_path_printed", base + RUN1 + "/QA-ACME-01.png\n", "b"),
            meas(e29b, "counts_printed", "checks=3 pass=3 fail=0 blocked=0\n" + base, "b")]),
        mk("29c", ["p29", "c"], e29c, [["build"], ["driver", "paid-in-full"], ["gsx", "pass"]],
           [meas(e29c, "observed_value_in_block", paid, "c", against=base)]),
        mk("29d", ["p29d"], e29d, g1,
           [("run_header_line", {"rc": 0, "out": r1, "fields": mf(e29d, after_rerun_equal=(r1 == r2))})]),
        mk("29e", ["p29", "e"], e29e, [["cf", REWORD]] + g1,
           [meas(e29e, "list_ignores_the_reword", base, "e", P.apply_ops(CHECKS_A, REWORD), against=base)]),
        mk("29f", ["p29", "f"], e29f, g1,
           [meas(e29f, "exempts_left_out", model29(EXEMPT_CF, "exempts_left_out"), "f", EXEMPT_CF)],
           world={"checks": EXEMPT_CF}),
        mk("29g", ["p29", "g"], e29g, [["cf", HUMAN_ONLY]] + g1,
           [meas(e29g, "empty_human_only_line", gbad, "g", cf_g,
                 against=model29(CHECKS_A, "empty_human_only_line"))]),
    ]
    return P.scen("C-STAGE-29", LANE,
                  ["hash_over_p_plus_label", "p_without_final_lf", "steps_unnumbered", "observed_value_in_block",
                   "run_header_line", "exempts_left_out", "empty_human_only_line", "png_path_printed",
                   "counts_printed", "list_ignores_the_reword"], rows)


# --- C-STAGE-30 -------------------------------------------------------------------------------------------
def refuse30(**fields):
    return {"exit": 2, "no_text": "recorded", "unchanged": True, "fields": dict(F30(), **fields)}


def _c30():
    set30 = [["g1"], ["prep"]]
    recp = ("prints_recorded_line", {"out": "recorded QA-ACME-01 pass\n", "fields": F30(rec=True)})
    recerr = ("prints_recorded_on_stderr", {"err": "recorded QA-ACME-01 pass\n", "fields": F30(rec=True)})
    abbrev = ["--answ" if x == "--answer" else x for x in pick()]
    p3_audit = aud(hdr(3, 3, 0, 0), "QA-ACME-01 pass - s1 -", "QA-ACME-02 pass - s1 -", "QA-ACME-03 pass - s1 -")

    def done(out):
        return {"rc": 0, "out": out, "changed": [["file", MT_KEY]], "fields": F30(mt=True, rec=True)}

    def ref(name, act, setup=None, *muts):
        return mk(name, act, refuse30(), set30 if setup is None else setup, [recp, recerr] + list(muts))

    x_plant = set30 + [["plant_x"]]
    e30y = {"exit": 0, "stdout": "recorded QA-ACME-01 pass\n", "fields": {"mt_present": True, "mt_lines": 1}}
    z_nowrite = {"mt_sha_unchanged": True, "mt_mtime_unchanged": True, "ledger_ops_unchanged": True}
    z_prep = {"exit": 0, "unchanged": True, "fields": dict(z_nowrite)}
    z_aud = {"exit": 0, "unchanged": True, "fields": dict(z_nowrite)}
    rows = [
        ref("30a", ["qox"] + S),
        ref("30b", ["qox"] + S + ["bogus"]),
        ref("30c", ["qox"] + S + ["prepare", "--bogus"]),
        ref("30d", ["qox"] + pick(drop=("--session",))),
        ref("30e", ["qox"] + pick(drop=("--list-sha256",))),
        ref("30f", ["qoxr"] + pick()),
        ref("30g-audit", ["qox", "--slug", "../x", "audit"], x_plant,
            ("slug_joined_unchecked", {"rc": 0, "out": p3_audit, "fields": F30(audit=True)})),
        ref("30g-record", ["qox"] + pick(slug="../x"), x_plant,
            ("slug_joined_unchecked", {"rc": 0, "out": "recorded QA-ACME-01 pass\n", "fields": F30(rec=True),
                                       "changed": [["file", "repo/.truth/x/mike-test.jsonl"]]})),
        ref("30h", ["qox"] + abbrev, None, ("allow_abbrev_left_on", done("recorded QA-ACME-01 pass\n"))),
        ref("30i", ["qox"] + pick(extra=("--answer", "fail", "--note", "x")), None,
            ("repeated_flag_last_wins", done("recorded QA-ACME-01 false_positive\n")),
            ("repeated_flag_first_wins", done("recorded QA-ACME-01 pass\n"))),
        ref("30j", ["qox"] + S + ["audit", "--id", "QA-ACME-01"]),
        # 30k / 30l: QO shares QC's context, so its `--check-file` and `--config` take the same empty-value rule as
        # the usage gate (a flag without its value is a usage refusal; `''` holds no value, never the default path). The
        # default CF and CFG_A stand in place after G1, so an empty value read as the default records the pick.
        ref("30k", ["qox"] + pick(extra=("--check-file", "")), None,
            ("empty_value_means_default", done("recorded QA-ACME-01 pass\n"))),
        ref("30l", ["qox"] + pick(extra=("--config", "")), None,
            ("empty_value_means_default", done("recorded QA-ACME-01 pass\n"))),
        mk("30y", ["qox"] + pick(), e30y, set30),
        mk("30z-prepare", ["qox"] + S + ["prepare"], z_prep, set30 + [["pick", "QA-ACME-01", "pass"]],
           [("prepare_touches_mt", {"changed": [["mtime", MT_REL]], "fields": mf(z_prep, mt_mtime_unchanged=False)})]),
        mk("30z-audit", ["qox"] + S + ["audit"], z_aud, [["g1"], ["p3"]],
           [("audit_writes_a_cache", {"changed": [["file", "repo/.truth/qa/acme/audit.json"]]})]),
    ]
    return P.scen("C-STAGE-30", LANE,
                  ["empty_value_means_default", "allow_abbrev_left_on", "repeated_flag_last_wins",
                   "repeated_flag_first_wins", "slug_joined_unchecked", "prints_recorded_line",
                   "prints_recorded_on_stderr", "prepare_touches_mt", "audit_writes_a_cache"], rows)


SCEN["C-STAGE-28"] = _c28()
SCEN["C-STAGE-29"] = _c29()
SCEN["C-STAGE-30"] = _c30()


# --- C-STAGE-31 -------------------------------------------------------------------------------------------
K31 = ("bad_answer", "no_note", "unknown_id", "file_hash", "check_hash", "build_stale", "not_staged_pass", "list_hash",
       "staging_not_green")


def refuse31(code, repeat=False):
    """Every refusal of 31: exit 2, the code the first token of stdout, no `recorded`, QO's no-write snapshot unchanged,
    MT still absent (31k: after one PICK(QA-ACME-03), its one line kept byte for byte and its st_mtime_ns)."""
    fl = {"code": code, "mt_present": repeat}
    if repeat:
        fl.update({"mt_lines": 1, "mt_sha_unchanged": True, "mt_mtime_unchanged": True})
    return {"exit": 2, "no_text": "recorded", "unchanged": True, "fields": fl}


def records(name, answer="pass"):
    """A mutant that records the pick where the claim wants a refusal: exit 0, `recorded` printed, MT written."""
    word = "false_positive" if answer == "fail" else "pass"
    return lambda exp: (name, {"rc": 0, "out": "recorded QA-ACME-01 %s\n" % word, "changed": [["file", MT_KEY]],
                               "fields": mf(exp, code="recorded", mt_present=True, mt_lines=2, mt_sha_unchanged=False,
                                            mt_mtime_unchanged=False)})


def swapped(later):
    """Two neighbours of K31 swapped (31j): the argv holds both faults and the mutant names the later one."""
    return lambda exp: ("k31_neighbours_swapped", {"rc": 2, "out": later + "\n", "fields": mf(exp, code=later)})


def cut_back(exp):
    """The line appended first and cut back on refusal (31k): MT's bytes return, its st_mtime_ns does not."""
    return ("line_appended_then_cut_back", {"changed": [["mtime", MT_REL]],
                                            "fields": mf(exp, mt_mtime_unchanged=False)})


def mt_made(exp):
    """MT opened (created empty) before the tests ran: a first-use refusal leaves a file behind."""
    return ("mt_created_before_refusal", {"changed": [["file", MT_KEY]], "fields": mf(exp, mt_present=True)})


def argparse_choices(exp):
    """B_o of 31: argparse `choices` refuses with exit 2 and a usage line on stderr; the code never reaches stdout."""
    return ("argparse_choices_usage", {"rc": 2, "out": "", "err": "usage: qa_owner.py record [-h]\n",
                                       "fields": mf(exp, code="")})


def code_not_first(exp):
    """The code on stdout, but not as its first token."""
    return ("code_not_first", {"out": "refused %s\n" % exp["fields"]["code"], "fields": mf(exp, code="refused")})


def list_hash_via_prepare(exp):
    """B_f of 31i's last case: the list hash computed through prepare's refusal path prints `staging_not_green`."""
    return ("list_hash_via_prepare_refusal", {"rc": 2, "out": "staging_not_green\n",
                                              "fields": mf(exp, code="staging_not_green")})


def refuse(name, code, setup, argv, *muts, repeat=False):
    """One refusal row of 31. Every row carries the mutant that prints `recorded` beside the code; `muts` add the rest."""
    exp = refuse31(code, repeat)
    named = [("prints_recorded_line", {"out": code + "\nrecorded QA-ACME-01 pass\n"})] + [m(exp) for m in muts]
    return mk(name, ["qox"] + argv, exp, setup, named, good={"out": code + "\n"})


def _c31():
    set31 = [["g1"], ["prep"]]  # S31
    blocked = set31 + [["driver", "blocked-02"], ["gsx", "fail"]]
    onefail = set31 + [["driver", "one-expect-fail"], ["gsx", "fail"]]
    b2 = set31 + [["b2"]]
    reword = set31 + [["cf", REWORD]]
    one3 = set31 + [["pick", "QA-ACME-03", "pass"]]
    rec, recf = records("records_instead_of_refusing"), records("records_instead_of_refusing", "fail")
    rows = []

    def add(name, code, setup, argv, *muts, k=False):
        rows.append(refuse(name, code, setup, argv, *muts))
        if k:  # 31k: the same refusal after one PICK(QA-ACME-03, pass)
            rows.append(refuse("31k-" + name, code, one3, argv, cut_back,
                               *([rec] if name in ("31a-ok", "31f-other", "31h-zeros") else []), repeat=True))

    only = {"ok": [rec, code_not_first, argparse_choices, mt_made], "title-case": [records("answer_lowercased")],
            "pass-space": [records("answer_stripped")]}
    # a row name stays lowercase: the engine makes one folder per name, and a file system that ignores case would
    # give two names that differ only in case one folder
    for tag, ans in (("ok", "ok"), ("title-case", "Pass"), ("yes", "yes"), ("all-caps", "PASS"),
                     ("pass-space", "pass "), ("empty", "")):
        add("31a-" + tag, "bad_answer", set31, pick(answer=ans), *only.get(tag, []), k=True)
    absent = records("no_note_tests_absence_only", "fail")
    add("31b-no-note", "no_note", set31, pick(answer="fail"), recf)
    add("31b-empty-note", "no_note", set31, pick(answer="fail", note=""), absent)
    add("31b-spaces-note", "no_note", set31, pick(answer="fail", note="   "), absent)
    add("31c-99", "unknown_id", set31, pick(cid="QA-ACME-99"), rec)
    add("31c-lower", "unknown_id", set31, pick(cid="qa-acme-01"))
    add("31d-zeros", "file_hash", set31, pick(fh=ZEROS), rec)
    add("31d-reword", "file_hash", reword, pick())
    add("31e-ch02", "check_hash", set31, pick(chs="@PIN:CH2@"), rec)
    add("31f-other", "build_stale", set31, pick(build="1234567"), rec, k=True)
    add("31f-prefix", "build_stale", set31, pick(build="abcdef1"), records("build_id_prefix_match"), k=True)
    add("31g-blocked-02", "not_staged_pass", blocked, pickn(2), rec)
    add("31g-expect-01", "not_staged_pass", onefail, pick())
    add("31h-zeros", "list_hash", set31, pick(lh=ZEROS), rec, k=True)
    add("31i-b2", "staging_not_green", b2, pick(build="1234567"), rec)
    add("31i-fail-02", "staging_not_green", onefail, pickn(2), rec)
    add("31i-fail-02-lh", "list_hash", onefail, pickn(2, lh=ZEROS), list_hash_via_prepare)
    pairs = [("31j-1", "bad_answer", set31, pick(answer="ok", cid="QA-ACME-99")),
             ("31j-2", "no_note", set31, pick(answer="fail", cid="QA-ACME-99")),
             ("31j-3", "unknown_id", set31, pick(cid="QA-ACME-99", fh=ZEROS)),
             ("31j-4", "file_hash", set31, pick(fh=ZEROS, chs="@PIN:CH2@")),
             ("31j-5", "check_hash", set31, pick(chs="@PIN:CH2@", build="1234567")),
             ("31j-6", "build_stale", onefail, pick(build="1234567")),
             ("31j-7", "not_staged_pass", onefail, pick(lh=ZEROS)),
             ("31j-8", "list_hash", b2, pick(build="1234567", lh=ZEROS))]
    for name, code, setup, argv in pairs:  # the mutant prints the later neighbour (bad_answer and no_note never meet)
        add(name, code, setup, argv, swapped(K31[K31.index(code) + (2 if code == "bad_answer" else 1)]))
    return P.scen("C-STAGE-31", LANE,
                  ["answer_lowercased", "answer_stripped", "no_note_tests_absence_only", "build_id_prefix_match",
                   "list_hash_via_prepare_refusal", "k31_neighbours_swapped", "line_appended_then_cut_back",
                   "prints_recorded_line", "records_instead_of_refusing", "code_not_first", "argparse_choices_usage",
                   "mt_created_before_refusal"], rows)


SCEN["C-STAGE-31"] = _c31()


# --- C-STAGE-32 -------------------------------------------------------------------------------------------
def exp32(first=None, out=None, contains=(), **fields):
    """Every row of 32: exit 0, no file but MT changes, the ledger's count of each op unchanged (32f), the pinned fields."""
    e = {"exit": 0, "unchanged": True, "fields": dict({"ledger_ops_unchanged": True}, **fields)}
    if out is not None:
        e["stdout"] = out
    if first is not None:
        e["first"] = first
    if contains:
        e["contains"] = list(contains)
    return e


def line_off(name):
    """The appended line differs from the formula's bytes (a reordered key, a default separator, a wrong value)."""
    return lambda exp: (name, {"fields": mf(exp, appended_exact=False)})


def second_line(exp):
    return ("second_line_appended", {"fields": mf(exp, mt_lines=exp["fields"]["mt_lines"] + 1, appended_exact=False)})


def evidence_on_pass(exp):
    out = "recorded QA-ACME-01 pass\n%s/QA-ACME-01.png\n%s/QA-ACME-01.txt\n120.00\n" % (RUN1, RUN1)
    return ("evidence_printed_on_pass", {"out": out, "fields": mf(exp, no_staging_words=False)})


def lists_every_check(exp):
    """B_f of 32b: the print holds the evidence of every check; the three contained values stay, so only the field reads it."""
    out = P.synth_good(exp)["out"] + "".join("%s/%s.%s\n" % (RUN1, c, e) for c in IDS for e in ("png", "txt")
                                             if c != "QA-ACME-02") + "120.00\n3\n"
    return ("fail_print_lists_every_check", {"out": out, "fields": mf(exp, other_checks_absent=False)})


def no_evidence(exp):
    return ("fail_print_without_evidence", {"out": P.synth_good(exp)["out"].split("\n")[0] + "\n"})


def drop_text(name, text):
    """The fail print without one of the three values the claim wants in it."""
    def mutant(exp):
        good = P.synth_good(exp)["out"]
        assert text + "\n" in good, "the good print lacks %r" % (text,)
        return (name, {"out": good.replace(text + "\n", "", 1)})
    return mutant


def mt_w(exp):
    """B_f of 32c: MT opened with `w`; the earlier lines are gone and the new line stands alone (its bytes equal 32a's)."""
    return ("mt_opened_with_w", {"fields": mf(exp, mt_lines=1, mt_prefix_kept=False, appended_exact=False)})


def reserialized(exp):
    """The earlier lines read back and written again in another form: the first line no longer equals 32a's bytes."""
    return ("earlier_lines_reserialized", {"fields": mf(exp, first_is_32a=False, mt_prefix_kept=False,
                                                          appended_exact=False)})


def signoff_written(exp):
    """B_f of 32f: the record also writes a signoff row into the ledger."""
    return ("signoff_row_written", {"changed": [["file", "repo/" + LG_REL]], "fields": mf(exp, ledger_ops_unchanged=False)})


def note_unescaped(exp):
    return ("note_not_escaped", {"fields": mf(exp, has_quote_escape=False, appended_roundtrip=False, appended_exact=False)})


def utf8_mangled(exp):
    return ("utf8_note_mangled", {"fields": mf(exp, appended_roundtrip=False)})


def newline_raw(exp):
    """A note with an LF written raw: MT gains two lines and no line parses back to the pick."""
    return ("note_newline_raw", {"fields": mf(exp, mt_lines=2, appended_roundtrip=False, appended_exact=False)})


def note_printed(exp):
    return ("note_printed_on_pass", {"out": "recorded QA-ACME-01 pass fine\n"})


def mk32(name, argv, exp, setup, *fns, world=None, act="rec"):
    return mk(name, [act] + argv, exp, setup, [fn(exp) for fn in fns], world=world)


def _c32():
    g1p = [["g1"], ["prep"]]
    p1 = g1p + [["pick", "QA-ACME-01", "pass"]]
    fp = [list(st) for st in FP_SETUP]
    ok = "recorded QA-ACME-01 pass\n"
    fail_first = "recorded QA-ACME-02 false_positive"
    ev = [RUN1 + "/QA-ACME-02.png", RUN1 + "/QA-ACME-02.txt", "Paid"]
    off = line_off
    a = exp32(out=ok, appended_exact=True, no_staging_words=True, mt_lines=1, before_lines=0)
    b = exp32(first=fail_first, contains=ev, appended_exact=True, other_checks_absent=True, mt_lines=2, before_lines=1)
    c = exp32(out=ok, appended_exact=True, before_lines=3, mt_lines=4, first_is_32a=True, mt_prefix_kept=True)
    q = exp32(out=ok, appended_exact=True, appended_roundtrip=True, has_quote_escape=True, mt_lines=1)
    u = exp32(out=ok, appended_roundtrip=True, mt_lines=1)  # a non-ASCII note only round-trips: its escape form stays unpinned
    n = exp32(out=ok, appended_exact=True, mt_lines=1)
    f = exp32(first=fail_first, contains=ev, appended_exact=True, mt_lines=1, before_lines=0)
    rows = [
        mk32("32a-pass", pick(), a, g1p, off("keys_unsorted"), off("default_separators"), off("finding_set_on_pass"),
             evidence_on_pass, second_line),
        mk32("32b-fail", pickn(2, "fail", note="wrong status"), b, p1, off("finding_blank_on_fail"),
             off("keys_unsorted"), off("default_separators"), lists_every_check, no_evidence,
             drop_text("fail_print_no_png_path", ev[0]), drop_text("fail_print_no_txt_path", ev[1]),
             drop_text("fail_print_no_value", ev[2]), second_line),
        mk32("32c-after-fp", pick(), c, fp, mt_w, reserialized, second_line),
        mk32("32d-quote", pick(note='say "hi"'), q, g1p, note_unescaped),
        mk32("32d-utf8", pick(note="naïve ✓"), u, g1p, utf8_mangled),
        mk32("32d-fine", pick(note="fine"), n, g1p, off("note_dropped_on_pass"), note_printed),
        mk32("32d-session", pick(session="s2"), n, g1p, off("session_hardcoded")),
        mk32("32d-newline", pick(note="line one\nline two"), n, g1p, newline_raw),
        mk32("32e-bang", pick(), exp32(out=ok, appended_exact=True), g1p + [["restore_fake"]],
             off("driver_version_from_adapters_now"), world={"bang": True}, act="recb"),
        mk32("32f-first-fail", pickn(2, "fail", note="wrong status"), f, g1p, signoff_written,
             off("finding_blank_on_fail")),
    ]
    return P.scen("C-STAGE-32", LANE,
                  ["keys_unsorted", "default_separators", "finding_set_on_pass", "finding_blank_on_fail",
                   "driver_version_from_adapters_now", "fail_print_lists_every_check", "evidence_printed_on_pass",
                   "signoff_row_written", "mt_opened_with_w", "fail_print_without_evidence", "fail_print_no_png_path",
                   "fail_print_no_txt_path", "fail_print_no_value", "second_line_appended", "earlier_lines_reserialized",
                   "note_not_escaped", "utf8_note_mangled", "note_newline_raw", "note_dropped_on_pass",
                   "note_printed_on_pass", "session_hardcoded"], rows)


SCEN["C-STAGE-32"] = _c32()


# --- C-STAGE-33 -------------------------------------------------------------------------------------------
NOWRITE33 = {"mt_sha_unchanged": True, "mt_mtime_unchanged": True, "ledger_ops_unchanged": True}  # 33h, in every row
L01, L02P, L03 = "QA-ACME-01 pass - s1 -", "QA-ACME-02 pass - s1 -", "QA-ACME-03 pass - s1 -"
L02F = "QA-ACME-02 fail false_positive s1 wrong status"
L02S2 = "QA-ACME-02 pass - s2 -"
L03PF = "QA-ACME-03 pass false_positive s1 -"
NONE3 = ["QA-ACME-0%d none - - -" % n for n in (1, 2, 3)]


def exp33(first, rows, code=0, **fields):
    """33a-33f and 33i: the header first, one line per check in CF order (no pin on a final LF), and 33h's no-write pins."""
    return {"exit": code, "first": first, "findings_exact": list(rows), "in_order": list(rows), "unchanged": True,
            "fields": dict(NOWRITE33, **fields)}


def exp33w(code, **fields):
    """33g and 33h: the exit, the bad lines and the no-write pins (the claim leaves the rest of a bad run open)."""
    return {"exit": code, "unchanged": True, "fields": dict(NOWRITE33, **fields)}


def printed(name, first, *rows):
    """A mutant that prints another audit."""
    return (name, {"out": aud(first, *rows)})


def bads(name, shown, rc=0):
    """A mutant whose run names these `bad_line` lines (and exits `rc`)."""
    return lambda exp: (name, {"rc": rc, "out": "".join(x + "\n" for x in shown), "fields": mf(exp, bad_lines=list(shown))})


def wrote(exp):
    """B_f of 33h: a cache file written beside MT."""
    return ("audit_writes_a_cache", {"changed": [["file", "repo/.truth/qa/acme/audit.cache"]]})


def rewrote(exp):
    """The same bytes written back to MT: its sha256 holds, its st_mtime_ns does not."""
    return ("audit_rewrites_mt_same_bytes", {"changed": [["mtime", MT_REL]], "fields": mf(exp, mt_mtime_unchanged=False)})


def repaired(exp):
    """The bad line cut out of MT by the audit."""
    return ("audit_repairs_mt", {"changed": [["file", MT_KEY]],
                                 "fields": mf(exp, mt_sha_unchanged=False, mt_mtime_unchanged=False)})


def act_a33i(w):
    """33i: the audit of FP, then the same audit after BJ, RJ, EJ, RUN(1), CFG and both ledger files left REPO."""
    before = _qo_run(w, S + ["audit"])
    st_moveout(w)
    r = _observe(w, S + ["audit"])
    f = r.obs_extra["fields"]
    f["first_exit_0"] = before.rc == 0
    f["same_as_33b"] = r.out_b == before.out_b
    return r


XACTS["a33i"] = act_a33i


def clean33(x):
    """The Predicate's field rule: at least one character and no whitespace character (`str.isspace()`, as Python holds it)."""
    return x != "" and not any(c.isspace() for c in x)


def in_order33(s, words):
    """Each word of `words` in `s`, in that order (a word may sit inside a longer run: `looks%20off` holds looks, off)."""
    at = 0
    for wd in words:
        i = s.find(wd, at)
        if i < 0:
            return False
        at = i + len(wd)
    return True


def line4_ok(out):
    """33k (ii)-(iv): line 4 of the audit, cut at its first four spaces (`split(" ", 4)`), holds five fields: `QA-ACME-03`,
    `pass`, a third field with no whitespace that is neither `-` nor `false_positive` (the claim pins no spelling of a
    finding that is no string), `s1`, `-`."""
    ls = out.split("\n")
    if len(ls) < 4:
        return False
    f = ls[3].split(" ", 4)
    return (len(f) == 5 and f[0] == "QA-ACME-03" and f[1] == "pass" and all(clean33(x) for x in f[:4])
            and f[2] not in ("-", "false_positive") and f[3:] == ["s1", "-"])


# 33l-33r: the field rules of the Predicate (open question 12's default: rules, no spelling). `spec` says what one row
# pins about line 4: {"ans": the answer, "f3": rule, "f4": rule, "f5": rule} (+ "same33a": stdout equals 33a's, for 33p).
# A rule is ["exact", v] | ["field", words] (one clean field that keeps `words` in order; the third may not read `-` or
# `false_positive`, the fourth not `-`) | ["any"] (one clean field) | ["words", words] (the rest of the line keeps `words`).
FACT33 = ("four_lf_lines", "four_pieces", "lines_2_3_exact", "five_clean_fields", "id_and_answer", "third_field_ok",
          "fourth_field_ok", "fifth_field_ok", "counts_from_lines")


def rule33(x, rule, barred=()):
    kind = rule[0]
    if kind == "exact":
        return x == rule[1]
    if kind == "any":
        return clean33(x)
    if kind == "field":
        return clean33(x) and x not in barred and in_order33(x, rule[1])
    if kind == "words":
        return any(not c.isspace() for c in x) and in_order33(x, rule[1])
    raise AssertionError("unknown field rule %r" % (rule,))


def facts33w(out_b, spec, ref=None):
    """What 33l-33r pin about one audit's stdout, read from the bytes (no newline translation): the LF view and the
    `str.splitlines()` view both give 4 lines, lines 2 and 3 exact, line 4 cut at its first four spaces gives five clean
    fields (the fifth holds a visible character), the id and answer, the three rules, and the counts the check lines give
    back (a = second field not `none`, fp = third `false_positive`, p = `pass` with third `-`, f = a - p - fp)."""
    f = dict.fromkeys(FACT33, False)
    s = out_b.decode("utf-8", "replace")
    lf = s.split("\n")
    f["four_lf_lines"] = s.endswith("\n") and s.count("\n") == 4
    f["four_pieces"] = len(s.splitlines()) == 4
    f["lines_2_3_exact"] = len(lf) >= 3 and lf[1] == L01 and lf[2] == L02P
    cut = [x.split(" ", 4) for x in lf[1:4]]
    m = re.fullmatch(r"audit checks=(\d+) answered=(\d+) pass=(\d+) fail=(\d+) false_positive=(\d+)", lf[0])
    if m and len(cut) == 3 and all(len(c) >= 3 for c in cut):
        a = sum(c[1] != "none" for c in cut)
        fp = sum(c[2] == "false_positive" for c in cut)
        p = sum(c[1] == "pass" and c[2] == "-" for c in cut)
        f["counts_from_lines"] = [int(g) for g in m.groups()] == [3, a, p, a - p - fp, fp]
    c4 = lf[3].split(" ", 4) if len(lf) >= 4 else []
    if len(c4) == 5:
        f["five_clean_fields"] = all(clean33(x) for x in c4[:4]) and any(not c.isspace() for c in c4[4])
        f["id_and_answer"] = c4[0] == "QA-ACME-03" and c4[1] == spec["ans"]
        f["third_field_ok"] = rule33(c4[2], spec["f3"], ("-", "false_positive"))
        f["fourth_field_ok"] = rule33(c4[3], spec["f4"], ("-",))
        f["fifth_field_ok"] = rule33(c4[4], spec["f5"])
    if spec.get("same33a"):
        f["same_as_33a"] = ref == out_b
    return f


def act_a33w(w, spec):
    """33l-33r: the audit once (QO's no-write snapshot as in every 33 row); the test reads line 4's rules from the bytes
    QO printed. 33p also builds 33a's world (G1, P3) and compares the two stdouts byte for byte."""
    r = _observe(w, S + ["audit"])
    ref = None
    if spec.get("same33a"):
        w2 = K.make_world(os.path.join(os.path.dirname(w.base), os.path.basename(w.base) + "-33a"))
        w2.tree = w.tree
        st_g1(w2)
        P.step(w2, ["p3"])
        ref = _qo_run(w2, S + ["audit"]).out_b
    r.obs_extra["fields"].update(facts33w(r.out_b, spec, ref))
    return r


XACTS["a33w"] = act_a33w


def act_a33k(w):
    """33k (ii)-(iv): the audit once; the test reads line 4's shape from the bytes QO printed."""
    r = _observe(w, S + ["audit"])
    r.obs_extra["fields"]["line4_ok"] = line4_ok(r.out)
    return r


XACTS["a33k"] = act_a33k


def _c33():
    g1p, g1p3 = [["g1"], ["prep"]], [["g1"], ["p3"]]
    p1 = g1p + [["pick", "QA-ACME-01", "pass"]]
    fp = [list(st) for st in FP_SETUP]
    act = ["qox"] + S + ["audit"]
    h3, hb = hdr(3, 3, 0, 0), hdr(3, 2, 0, 1)
    ed = lambda *ops: g1p3 + [["mtedit", [list(o) for o in ops]]]
    r1 = ["replace", 2, '"answer":"pass"', '"answer":"ok"']
    r2 = ["append", "not json"]

    def row(name, setup, exp, *muts, good=None, a=act):
        return mk(name, a, exp, setup, [m(exp) if callable(m) else m for m in muts], good=good)

    def bad_row(name, setup, shown, *muts):
        return row(name, setup, exp33w(1, bad_lines=list(shown)), *muts, good={"out": "".join(x + "\n" for x in shown)})

    k33 = lambda finding: p1 + [["pick", "QA-ACME-02", "pass"], ["hl", "QA-ACME-03", "pass", "", finding]]

    def k33row(name, finding, spelled):
        """33k (ii)-(iv): the first line exact, lines 2-3 exact, line 4 by shape (`line4_ok`); the spelling stays open."""
        h = hdr(3, 2, 1, 0)
        e = {"exit": 0, "first": h, "in_order": [L01, L02P], "unchanged": True, "fields": dict(NOWRITE33, line4_ok=True)}
        ok4 = "QA-ACME-03 pass %s s1 -" % spelled
        return row(name, k33(finding), e,
                   printed("audit-counts-by-answer", hdr(3, 3, 0, 0), L01, L02P, ok4),
                   ("audit-prints-dash-for-nonstring-finding", {"out": aud(h, L01, L02P, "QA-ACME-03 pass - s1 -"),
                                                               "fields": mf(e, line4_ok=False)}),
                   good={"out": aud(h, L01, L02P, ok4)}, a=["a33k"])

    rows = [
        row("33a-p3", g1p3, exp33(h3, [L01, L02P, L03]),
            printed("blank_note_printed_empty", h3, "QA-ACME-01 pass - s1 ", "QA-ACME-02 pass - s1 ", "QA-ACME-03 pass - s1 "),
            printed("blank_finding_printed_empty", h3, "QA-ACME-01 pass  s1 -", "QA-ACME-02 pass  s1 -", "QA-ACME-03 pass  s1 -")),
        row("33b-fp", fp, exp33(hb, [L01, L02F, L03]),
            printed("false_positive_counted_as_fail", hdr(3, 2, 1, 0), L01, L02F, L03),
            printed("false_positive_counted_in_both", hdr(3, 2, 1, 1), L01, L02F, L03),
            printed("finding_not_shown", hb, L01, "QA-ACME-02 fail - s1 wrong status", L03),
            printed("finding-printed-as-json", hb, L01, 'QA-ACME-02 fail "false_positive" s1 wrong status', L03),
            printed("note-escaped-like-finding", hb, L01, "QA-ACME-02 fail false_positive s1 wrong%20status", L03)),
        row("33c-hand-line", p1 + [["pick", "QA-ACME-02", "pass"], ["hl", "QA-ACME-03", "fail", "wrong count", ""]],
            exp33(hdr(3, 2, 1, 0), [L01, L02P, "QA-ACME-03 fail - s1 wrong count"]),
            printed("fail_counted_as_false_positive", hdr(3, 2, 0, 1), L01, L02P, "QA-ACME-03 fail - s1 wrong count"),
            printed("note-escaped-like-finding", hdr(3, 2, 1, 0), L01, L02P, "QA-ACME-03 fail - s1 wrong%20count")),
        row("33d-one-pick", p1, exp33(hdr(1, 1, 0, 0), [L01, NONE3[1], NONE3[2]]),
            printed("unanswered_counted_as_answered", hdr(3, 1, 0, 0), L01, NONE3[1], NONE3[2]),
            printed("unanswered_lines_missing", hdr(1, 1, 0, 0), L01)),
        row("33e-no-mt", g1p, exp33(hdr(0, 0, 0, 0), NONE3, mt_present=False),
            lambda exp: ("mt_created_by_audit", {"changed": [["file", MT_KEY]], "fields": mf(exp, mt_present=True)}),
            ("no_mt_refused", {"rc": 2, "out": "no_mt\n"})),
        row("33f-latest-line", fp + [["pick", "QA-ACME-02", "pass", None, "s2"]], exp33(h3, [L01, L02S2, L03]),
            printed("first_line_per_id", hb, L01, L02F, L03),
            printed("answered_counts_mt_lines", "audit checks=3 answered=4 pass=3 fail=0 false_positive=0", L01, L02S2, L03),
            printed("lines_in_mt_order", h3, L01, L03, L02S2)),
        bad_row("33g-i-answer-ok", ed(r1), ["bad_line 2"], bads("bad_line_skipped", []), bads("bad_line_numbered_from_0", ["bad_line 1"]),
                bads("bad_line_printed_exit_0", ["bad_line 2"])),
        bad_row("33g-ii-not-json", ed(r2), ["bad_line 4"], bads("bad_line_skipped", []), bads("bad_line_numbered_from_0", ["bad_line 3"]),
                bads("final_empty_piece_counted", ["bad_line 4", "bad_line 5"], rc=1), repaired),
        bad_row("33g-iii-two-answers", ed(["brace", 1, '"answer":"pass",']), ["bad_line 1"], bads("duplicate_key_last_wins", []),
                bads("bad_line_numbered_from_0", ["bad_line 0"])),
        bad_row("33g-iv-both", ed(r1, r2), ["bad_line 2", "bad_line 4"], bads("only_first_bad_line_named", ["bad_line 2"]),
                bads("only_last_bad_line_named", ["bad_line 4"]), bads("bad_line_skipped", [])),
        bad_row("33g-v-array", ed(["append", "[1]"]), ["bad_line 4"], bads("non_object_json_accepted", [])),
        row("33h-ok", g1p3, exp33w(0), wrote, rewrote),
        bad_row("33h-bad", g1p3 + [["mtedit", [["replace", 3, '"answer":"pass"', '"answer":""']]]], ["bad_line 3"], wrote, repaired),
        row("33j-pass-with-finding", p1 + [["pick", "QA-ACME-02", "pass"], ["hl", "QA-ACME-03", "pass", "", "false_positive"]],
            exp33(hdr(3, 2, 0, 1), [L01, L02P, L03PF]),
            printed("pass_with_finding_counted_twice", hdr(3, 3, 0, 1), L01, L02P, L03PF),
            printed("pass_with_finding_counted_as_pass", hdr(3, 3, 0, 0), L01, L02P, L03PF),
            printed("finding-printed-as-json", hdr(3, 2, 0, 1), L01, L02P, 'QA-ACME-03 pass "false_positive" s1 -')),
        row("33k-i-none", k33("none"), exp33(hdr(3, 2, 1, 0), [L01, L02P, "QA-ACME-03 pass none s1 -"]),
            printed("audit-counts-by-answer", hdr(3, 3, 0, 0), L01, L02P, "QA-ACME-03 pass none s1 -"),
            printed("finding-printed-as-json", hdr(3, 2, 1, 0), L01, L02P, 'QA-ACME-03 pass "none" s1 -')),
        k33row("33k-ii-false", False, "false"),
        k33row("33k-iii-zero", 0, "0"),
        k33row("33k-iv-null", None, "null"),
        row("33i-moved-out", fp, exp33(hb, [L01, L02F, L03], first_exit_0=True, same_as_33b=True),
            ("bj_or_ledger_read", {"rc": 1, "out": "no_build\n", "fields": {"first_exit_0": True, "same_as_33b": False}}),
            a=["a33i"]),
    ]
    # 33l-33r (round 4): the Predicate's field rules for a finding, a session or a note that holds whitespace. The helpers
    # below build one row each: `spec` is what the row pins about line 4 (`facts33w` reads it from the bytes QO printed).
    pl = k33("false_positive")[:-1]  # G1, PREP, PICK 01, PICK 02: the doc's prefix of 33l-33r
    A33 = aud(h3, L01, L02P, L03)  # 33a's stdout: the bytes 33p compares with
    hf, hq = hdr(3, 2, 1, 0), hdr(3, 2, 0, 1)

    def sp(f3, f4=("exact", "s1"), f5=("exact", "-"), ans="pass", **kw):
        return dict({"ans": ans, "f3": list(f3), "f4": list(f4), "f5": list(f5)}, **kw)

    def wm(name, first, line4, spec):
        """A mutant of a 33l-33r row: this stdout (the first line, lines 2-3, `line4`), read by the same `facts33w`."""
        def mut(exp):
            out = aud(first, L01, L02P, line4)
            return (name, {"out": out, "fields": mf(exp, **facts33w(out.encode("utf-8"), spec, A33.encode("utf-8")))})
        return mut

    def w33(name, setup, first, spec, good4, *muts):
        e = {"exit": 0, "first": first, "in_order": [L01, L02P], "unchanged": True,
             "fields": dict(NOWRITE33, **{k: True for k in FACT33})}
        if spec.get("same33a"):
            e["stdout"] = A33
            e["fields"]["same_as_33a"] = True
        return row(name, setup, e, *[wm(n, fr or first, l4, spec) for n, fr, l4 in muts],
                   good={"out": aud(first, L01, L02P, good4)}, a=["a33w", spec])

    hl3 = lambda finding: pl + [["hl", "QA-ACME-03", "pass", "", finding]]
    pv3 = lambda ans, note, session: pl + [["pickv", "QA-ACME-03", ans, note, session]]
    pre = "QA-ACME-03 pass "
    s_ws = sp(["field", []])
    rows += [
        w33("33l-i-two-spaces", hl3("  "), hf, s_ws, pre + "%20%20 s1 -",
            ("ws-finding-printed-raw", None, pre + "   s1 -"), ("finding-stripped-for-print", None, L03),
            ("count-moves", h3, L03), ("finding-printed-as-json", None, pre + '"  " s1 -')),
        w33("33l-ii-tab", hl3("\t"), hf, s_ws, pre + "%09 s1 -",
            ("ws-finding-printed-raw", None, pre + "\t s1 -"), ("finding-stripped-for-print", None, L03),
            ("count-moves", h3, L03)),
        w33("33m-i-inner-space", hl3("looks off"), hf, sp(["field", ["looks", "off"]]), pre + "looks%20off s1 -",
            ("inner-space-finding-raw", None, pre + "looks off s1 -"), ("finding-replaced-by-mark", None, pre + "? s1 -"),
            ("finding-printed-as-json", None, pre + '"looks off" s1 -')),
        w33("33m-ii-trailing-space", hl3("false_positive "), hf, sp(["field", ["false_positive"]]), pre + "false_positive%20 s1 -",
            ("finding-stripped-for-print", None, pre + "false_positive s1 -"),
            ("inner-space-finding-raw", None, pre + "false_positive  s1 -"), ("finding-replaced-by-mark", None, pre + "? s1 -"),
            ("finding-printed-as-json", None, pre + '"false_positive " s1 -')),
        w33("33m-iii-array", hl3([1, 2]), hf, s_ws, pre + "[1,2] s1 -",
            ("nonstring-finding-json-spaced", None, pre + "[1, 2] s1 -")),
        w33("33n-i-lf", hl3("looks\noff"), hf, sp(["field", ["looks", "off"]]), pre + "looks%0Aoff s1 -",
            ("linebreak-not-folded", None, pre + "looks\noff s1 -"), ("finding-replaced-by-mark", None, pre + "? s1 -")),
        w33("33n-ii-cr", hl3("looks\roff"), hf, sp(["field", ["looks", "off"]]), pre + "looks%0Doff s1 -",
            ("linebreak-not-folded", None, pre + "looks\roff s1 -"), ("finding-replaced-by-mark", None, pre + "? s1 -")),
        w33("33n-iii-u2028", hl3("looks off"), hf, sp(["field", ["looks", "off"]]), pre + "looks%E2%80%A8off s1 -",
            ("linebreak-not-folded", None, pre + "looks off s1 -"), ("finding-replaced-by-mark", None, pre + "? s1 -")),
    ]
    s_ses = sp(["exact", "-"], ["field", ["s1", "retry"]])
    rows += [
        w33("33o-i-inner-space", pv3("pass", None, "s1 retry"), h3, s_ses, pre + "- s1%20retry -",
            ("session-printed-raw", None, pre + "- s1 retry -"), ("session-ws-printed-dash", None, pre + "- - -")),
        w33("33o-ii-lf", pv3("pass", None, "s1\nretry"), h3, s_ses, pre + "- s1%0Aretry -",
            ("session-printed-raw", None, pre + "- s1\nretry -"), ("session-ws-printed-dash", None, pre + "- - -")),
        w33("33o-iii-u2028", pv3("pass", None, "s1 retry"), h3, s_ses, pre + "- s1%E2%80%A8retry -",
            ("session-printed-raw", None, pre + "- s1 retry -"), ("session-ws-printed-dash", None, pre + "- - -")),
        w33("33o-iv-two-spaces", pv3("pass", None, "  "), h3, sp(["exact", "-"], ["any"]), pre + "- - -",
            ("session-printed-raw", None, pre + "-    -")),
    ]
    s_p = sp(["exact", "-"], ["exact", "s1"], ["exact", "-"], same33a=True)
    rows += [
        w33("33p-i-two-spaces", pv3("pass", "  ", "s1"), h3, s_p, L03,
            ("blank-note-spaces-raw", None, pre + "- s1   ")),
        w33("33p-ii-tab", pv3("pass", "\t", "s1"), h3, s_p, L03, ("blank-note-spaces-raw", None, pre + "- s1 \t")),
        w33("33p-iii-lf", pv3("pass", "\n", "s1"), h3, s_p, L03, ("blank-note-spaces-raw", None, pre + "- s1  ")),
    ]
    s_q = sp(["exact", "false_positive"], ["exact", "s1"], ["words", ["wrong", "count"]], ans="fail")
    fq = "QA-ACME-03 fail false_positive s1 "
    rows += [
        w33("33q-i-lf", pv3("fail", "wrong\ncount", "s1"), hq, s_q, fq + "wrong count",
            ("finding-printed-as-json", None, 'QA-ACME-03 fail "false_positive" s1 wrong count'),
            ("note-lf-not-folded", None, fq + "wrong\ncount"), ("note-cut-at-linebreak", None, fq + "wrong")),
        w33("33q-ii-cr", pv3("fail", "wrong\rcount", "s1"), hq, s_q, fq + "wrong count",
            ("finding-printed-as-json", None, 'QA-ACME-03 fail "false_positive" s1 wrong count'),
            ("note-fold-lf-only", None, fq + "wrong\rcount"), ("note-cut-at-linebreak", None, fq + "wrong")),
        w33("33q-iii-u2028", pv3("fail", "wrong count", "s1"), hq, s_q, fq + "wrong count",
            ("finding-printed-as-json", None, 'QA-ACME-03 fail "false_positive" s1 wrong count'),
            ("note-fold-lf-only", None, fq + "wrong count"), ("note-cut-at-linebreak", None, fq + "wrong")),
        w33("33r-dash", hl3("-"), hf, s_ws, pre + "%2D s1 -", ("dash-finding-raw", None, L03)),
    ]
    return P.scen("C-STAGE-33", LANE,
                  ["false_positive_counted_as_fail", "false_positive_counted_in_both", "first_line_per_id",
                   "answered_counts_mt_lines", "bad_line_skipped", "bad_line_numbered_from_0", "only_first_bad_line_named",
                   "bj_or_ledger_read", "audit_writes_a_cache", "duplicate_key_last_wins", "audit_repairs_mt",
                   "audit_rewrites_mt_same_bytes", "blank_note_printed_empty", "blank_finding_printed_empty",
                   "finding_not_shown", "fail_counted_as_false_positive", "unanswered_counted_as_answered",
                   "unanswered_lines_missing", "mt_created_by_audit", "no_mt_refused", "lines_in_mt_order",
                   "bad_line_printed_exit_0", "final_empty_piece_counted", "only_last_bad_line_named",
                   "non_object_json_accepted", "pass_with_finding_counted_twice", "pass_with_finding_counted_as_pass",
                   "audit-counts-by-answer", "audit-prints-dash-for-nonstring-finding",
                   "ws-finding-printed-raw", "finding-stripped-for-print", "count-moves", "inner-space-finding-raw",
                   "finding-replaced-by-mark", "finding-printed-as-json", "nonstring-finding-json-spaced",
                   "linebreak-not-folded", "dash-finding-raw", "session-printed-raw", "session-ws-printed-dash",
                   "blank-note-spaces-raw", "note-fold-lf-only", "note-lf-not-folded", "note-cut-at-linebreak",
                   "note-escaped-like-finding"], rows)


SCEN["C-STAGE-33"] = _c33()


# ---------------------------------------------------------------------------------------------------------
# Live tests. Each runs the stored rows of one claim against the real scripts, one fresh scratch repo per row.
# Today qa_owner.py and qa_check.py do not exist, so each of these reads RED at once (K.need asserts both files;
# never a skip). Every stored row runs QO, so no row of this lane holds at base.
# ---------------------------------------------------------------------------------------------------------
def _live(claim, tmp_path, only=None, script=QOS, tree=None):
    K.need(script, tree)
    K.need(QCS, tree)
    P.run_live(tmp_path, P.load(claim, LANE), script, extra_steps=XSTEPS, extra_acts=XACTS, only=only, tree=tree)


def test_c_stage_28_prepare_refuses_with_one_reason_line_in_the_specs_order_and_writes_nothing(tmp_path):
    """@claim C-STAGE-28 prepare refuses with one reason line, in the spec's order, and writes nothing (every row
    runs qa_owner.py; red today, pair 28a)."""
    _live("C-STAGE-28", tmp_path)


def test_c_stage_29_the_ready_list_holds_the_check_files_words_in_file_order_and_nothing_of_staging(tmp_path):
    """@claim C-STAGE-29 the ready list holds the check file's words in file order and nothing of staging (red
    today, pair 29a)."""
    _live("C-STAGE-29", tmp_path)


N30_OLD = [r["name"] for r in SCEN["C-STAGE-30"]["rows"] if r["name"] not in ("30k", "30l")]


def test_c_stage_30_qo_refuses_a_bad_command_line_and_prepare_and_audit_never_write(tmp_path):
    """@claim C-STAGE-30 qa_owner.py refuses a bad command line with exit 2 and no write, and prepare and audit
    never write (red today, pair 30y)."""
    _live("C-STAGE-30", tmp_path, only=N30_OLD)


def test_c_stage_30_an_empty_check_file_or_config_value_is_a_usage_refusal_never_the_default(tmp_path):
    """@claim C-STAGE-30 rows 30k and 30l: R plus `--check-file ''` or `--config ''`, with the default CF and CFG_A in
    place, exits 2, prints no `recorded`, creates no MT and leaves QO's no-write snapshot unchanged (an empty value never
    falls back to the default path; a QO that reads it as the default records the pick and fails here)."""
    _live("C-STAGE-30", tmp_path, only=["30k", "30l"])


N31 = [r["name"] for r in SCEN["C-STAGE-31"]["rows"]]


@pytest.mark.parametrize("row", N31, ids=N31)
def test_c_stage_31_record_refuses_in_the_specs_order_prints_the_code_first_and_writes_no_line(tmp_path, row):
    """@claim C-STAGE-31 record refuses in the spec's order, prints the code first and writes no line (red today,
    pair 31a). One test id per stored row (31a through 31k, the 31j order pairs among them), so a red row names itself."""
    _live("C-STAGE-31", tmp_path, only=[row])


def test_c_stage_32_record_appends_one_exact_line_and_shows_staging_only_beside_a_false_positive(tmp_path):
    """@claim C-STAGE-32 record appends one exact line and shows staging only beside a false positive (red today,
    pair 32a)."""
    _live("C-STAGE-32", tmp_path)


def test_c_stage_33_audit_reads_back_the_owners_words_counts_like_ring_2_and_writes_nothing(tmp_path):
    """@claim C-STAGE-33 audit reads back the owner's words from MT and CF alone, counts like ring 2, and writes
    nothing (red today, pair 33a)."""
    _live("C-STAGE-33", tmp_path)


# ---------------------------------------------------------------------------------------------------------
# Reading the claims doc. A guard never trusts a number, a letter or a literal of this lane: it reads the doc.
# ---------------------------------------------------------------------------------------------------------
def _doc():
    with open(K.CLAIMS_DOC, encoding="utf-8") as fp:
        return fp.read()


def _doc_line(prefix, text=None):
    """The one doc line that starts with `prefix`; zero or two such lines fail the guard that asks."""
    hits = [ln for ln in (text or _doc()).split("\n") if ln.startswith(prefix)]
    assert len(hits) == 1, "the doc has %d lines that start with %r" % (len(hits), prefix)
    return hits[0]


def _doc_section(n, text=None):
    """The doc's section of claim n: its heading line up to the next heading of any level."""
    lines = (text or _doc()).split("\n")
    head = "#### C-STAGE-%d " % n
    at = [i for i, ln in enumerate(lines) if ln.startswith(head)]
    assert len(at) == 1, "the doc has %d headings for claim %d" % (len(at), n)
    end = next((j for j in range(at[0] + 1, len(lines)) if lines[j].startswith("#")), len(lines))
    return "\n".join(lines[at[0]:end])


def _doc_para(n, label, text=None):
    """One labelled paragraph of claim n (`**Check.**`, `**Formal.**`, `**B_f.**` ...), up to the next bold label."""
    lines = _doc_section(n, text).split("\n")
    at = [i for i, ln in enumerate(lines) if ln.startswith("**%s.**" % label)]
    assert len(at) == 1, "claim %d has %d paragraphs labelled %r" % (n, len(at), label)
    end = next((j for j in range(at[0] + 1, len(lines)) if lines[j].startswith("**")), len(lines))
    return "\n".join(lines[at[0]:end]).rstrip("\n")


# ---------------------------------------------------------------------------------------------------------
# Lane guards. They read the claims doc and the lane's own constants: every doc row has a stored row, every doc
# mutant has a stored sample, the lane's argv, literals and oracle constants equal the doc and recompute from
# first principles. They hold at base (they never start QO or QC), so they read GREEN today.
# ---------------------------------------------------------------------------------------------------------
CLAIMS = (28, 29, 30, 31, 32, 33)
DOC_ROWS = {28: "abcdefghi", 29: "abcdefg", 30: "abcdefghijklyz", 31: "abcdefghijk", 32: "abcdef", 33: "abcdefghijklmnopqr"}
# every "Mutants:" clause of a B_f paragraph in doc order: (a phrase the clause holds, the lane's mutants it maps to)
DOC_MUTANTS = {
    28: [("first staging row taken as the latest", ["first_row_as_latest"]),
         ("stale test on CF alone", ["stale_on_cf_alone"]),
         ("build-id test skipped", ["build_id_test_skipped"]),
         ("not_all_pass reading line status only", ["not_all_pass_status_only"]),
         ("reason printed on stderr", ["reason_on_stderr"]),
         ("widget row counted", ["widget_row_counted"]),
         ("stale tested before failed", ["stale_before_failed"]),
         ("not_all_pass tested before stale", ["not_all_pass_before_stale"]),
         ("prepare re-hashes each evidence file", ["rehashes_each_evidence_file"]),
         ("prepare writes a ledger row", ["prepare_writes_a_ledger_row"]),
         ("prepare creates MT", ["prepare_creates_mt"])],
    29: [("hash taken over P plus", ["hash_over_p_plus_label"]),
         ("P without its final LF", ["p_without_final_lf"]),
         ("steps printed unnumbered", ["steps_unnumbered"]),
         ("observed value added to each block", ["observed_value_in_block"]),
         ("`run=2` header line", ["run_header_line"]),
         ("exempts left out", ["exempts_left_out"]),
         ("empty `human_only:` line", ["empty_human_only_line"]),
         ("a PNG path printed after the list hash", ["png_path_printed"]),
         ("counts printed before the list", ["counts_printed"]),
         ("the list ignores the reword", ["list_ignores_the_reword"])],
    30: [("an empty `--check-file` or `--config` value read as the default path", ["empty_value_means_default"]),
         ("`allow_abbrev` left on", ["allow_abbrev_left_on"]),
         ("a repeated flag where the last wins (30i records a false positive) or the first wins (30i records a pass)",
          ["repeated_flag_last_wins", "repeated_flag_first_wins"]),
         ("slug joined into the path unchecked", ["slug_joined_unchecked"]),
         ("prepare touching MT", ["prepare_touches_mt"]),
         ("a refusal row printing `recorded` on stdout", ["prints_recorded_line"]),
         ("a refusal row printing `recorded` on stderr", ["prints_recorded_on_stderr"]),
         ("audit writes a cache file", ["audit_writes_a_cache"])],
    31: [("answer lower-cased", ["answer_lowercased"]),
         ("answer stripped", ["answer_stripped"]),
         ("no_note testing only absence", ["no_note_tests_absence_only"]),
         ("build-id prefix match", ["build_id_prefix_match"]),
         ("list_hash computed through prepare's refusal path", ["list_hash_via_prepare_refusal"]),
         ("any two neighbours of K31 swapped", ["k31_neighbours_swapped"]),
         ("line appended first and cut back on refusal", ["line_appended_then_cut_back"]),
         ("`recorded` printed after the code", ["prints_recorded_line"]),
         ("records instead of refusing", ["records_instead_of_refusing"]),
         ("code printed after a word", ["code_not_first"]),
         ("argparse `choices` usage in place of the code", ["argparse_choices_usage"]),
         ("MT created before the refusal", ["mt_created_before_refusal"])],
    32: [("keys unsorted", ["keys_unsorted"]),
         ("default separators", ["default_separators"]),
         ("finding set on a pass", ["finding_set_on_pass"]),
         ("finding blank on a fail", ["finding_blank_on_fail"]),
         ("driver_version recomputed from the adapters folder", ["driver_version_from_adapters_now"]),
         ("fail print listing every check's evidence", ["fail_print_lists_every_check"]),
         ("evidence printed on a pass", ["evidence_printed_on_pass"]),
         ("signoff row written", ["signoff_row_written"]),
         ("MT opened with `w`", ["mt_opened_with_w"]),
         ("a fail print without its evidence", ["fail_print_without_evidence"]),
         ("a fail print with no PNG path", ["fail_print_no_png_path"]),
         ("a fail print with no TXT path", ["fail_print_no_txt_path"]),
         ("a fail print with no observed value", ["fail_print_no_value"]),
         ("a second line appended", ["second_line_appended"]),
         ("earlier lines reserialized", ["earlier_lines_reserialized"]),
         ("a note with quotes not escaped", ["note_not_escaped"]),
         ("a non-ASCII note mangled", ["utf8_note_mangled"]),
         ("a note's line break written raw", ["note_newline_raw"]),
         ("a pass note dropped", ["note_dropped_on_pass"]),
         ("a pass print with the note", ["note_printed_on_pass"]),
         ("session hardcoded", ["session_hardcoded"])],
    33: [("recorded false positive counted as fail", ["false_positive_counted_as_fail"]),
         ("first line per id", ["first_line_per_id"]),
         ("answered counting MT lines", ["answered_counts_mt_lines"]),
         ("bad line skipped", ["bad_line_skipped"]),
         ("numbering from 0", ["bad_line_numbered_from_0"]),
         ("only the first bad line named", ["only_first_bad_line_named"]),
         ("BJ or the ledger read", ["bj_or_ledger_read"]),
         ("cache file written", ["audit_writes_a_cache"]),
         ("a false positive counted in both fail and false_positive", ["false_positive_counted_in_both"]),
         ("a repeated key read as its last value", ["duplicate_key_last_wins"]),
         ("audit repairs MT on a bad line", ["audit_repairs_mt"]),
         ("audit rewrites MT with the same bytes", ["audit_rewrites_mt_same_bytes"]),
         ("a blank note printed empty", ["blank_note_printed_empty"]),
         ("a blank finding printed empty", ["blank_finding_printed_empty"]),
         ("a finding not shown", ["finding_not_shown"]),
         ("a plain fail counted as a false positive", ["fail_counted_as_false_positive"]),
         ("unanswered checks counted as answered", ["unanswered_counted_as_answered"]),
         ("unanswered checks left out of the lines", ["unanswered_lines_missing"]),
         ("audit creates MT when none exists", ["mt_created_by_audit"]),
         ("audit refuses when MT is absent", ["no_mt_refused"]),
         ("lines in MT order, not CF order", ["lines_in_mt_order"]),
         ("a bad line named with exit 0", ["bad_line_printed_exit_0"]),
         ("the empty piece after the last LF counted as a bad line", ["final_empty_piece_counted"]),
         ("only the last bad line named", ["only_last_bad_line_named"]),
         ("a JSON array accepted as a line", ["non_object_json_accepted"]),
         ("a pass line that carries a false_positive finding counted twice", ["pass_with_finding_counted_twice"]),
         ("a pass line that carries a false_positive finding counted as a pass", ["pass_with_finding_counted_as_pass"]),
         ("audit-counts-by-answer", ["audit-counts-by-answer"]),
         ("audit-prints-dash-for-nonstring-finding", ["audit-prints-dash-for-nonstring-finding"])]
    + [(m, [m]) for m in ("ws-finding-printed-raw", "finding-stripped-for-print", "count-moves", "inner-space-finding-raw",
                          "finding-replaced-by-mark", "finding-printed-as-json", "nonstring-finding-json-spaced",
                          "linebreak-not-folded", "dash-finding-raw", "session-printed-raw", "session-ws-printed-dash",
                          "blank-note-spaces-raw", "note-fold-lf-only", "note-lf-not-folded", "note-cut-at-linebreak",
                          "note-escaped-like-finding")],
}


def _claim(n):
    return "C-STAGE-%d" % n


def _doc_letters(n, text=None):
    """The row letters of claim n as its Check paragraph names them (`28a` ... `30y`, `30z`)."""
    return "".join(sorted(set(re.findall(r"\b%d([a-z])\b" % n, _doc_para(n, "Check", text)))))


def _doc_mutant_clauses(n, text=None):
    para = _doc_para(n, "B_f", text)
    at = para.index("Mutants: ")
    body = para[at + len("Mutants: "):].rstrip().rstrip(".")
    # a `; ` inside round brackets (30's first clause: `x if x else default`; 30k and 30l record ...) is no clause break
    out, depth, start = [], 0, 0
    for i, ch in enumerate(body):
        depth += (ch == "(") - (ch == ")")
        if ch == ";" and depth == 0 and body[i + 1:i + 2] == " ":
            out.append(body[start:i])
            start = i + 2
    out.append(body[start:])
    return out


def test_every_row_the_claims_doc_names_has_a_stored_row():
    """@claim C-STAGE-28 @claim C-STAGE-29 @claim C-STAGE-30 @claim C-STAGE-31 @claim C-STAGE-32 @claim C-STAGE-33
    the row letters of each Check paragraph in the doc equal the lane's list, and each letter has a stored row."""
    text = _doc()
    for n in CLAIMS:
        assert _doc_letters(n, text) == "".join(sorted(DOC_ROWS[n])), "claim %d: the doc names other rows" % n
        have = {r["name"][:3] for r in SCEN[_claim(n)]["rows"]}
        for ch in DOC_ROWS[n]:
            assert "%d%s" % (n, ch) in have, "claim %d: the doc row %d%s has no stored row" % (n, n, ch)


def test_every_mutant_the_claims_doc_lists_maps_to_a_stored_mutant():
    """@claim C-STAGE-28 @claim C-STAGE-29 @claim C-STAGE-30 @claim C-STAGE-31 @claim C-STAGE-32 @claim C-STAGE-33
    each clause of a B_f `Mutants:` list in the doc names one or two mutants of the lane, in the doc's order and
    with the doc's words, and every one of them is a stored mutant of that claim; a clause that names a row (`30h`,
    `33f prints 4`) means the lane stores that mutant's bad observation in a row of that letter."""
    text = _doc()
    for n in CLAIMS:
        clauses = _doc_mutant_clauses(n, text)
        assert len(clauses) == len(DOC_MUTANTS[n]), "claim %d: the doc lists %d mutants, the lane maps %d" % (
            n, len(clauses), len(DOC_MUTANTS[n]))
        have = set(SCEN[_claim(n)]["mutants"])
        covered = {name for _words, names in DOC_MUTANTS[n] for name in names}
        assert have == covered, "claim %d: the stored and doc-mapped mutants differ: %s" % (n, sorted(have ^ covered))
        rows = SCEN[_claim(n)]["rows"]
        for k, (clause, (words, names)) in enumerate(zip(clauses, DOC_MUTANTS[n])):
            assert words in clause, "claim %d clause %d: the doc says %r, the lane expects %r" % (n, k, clause, words)
            for name in names:
                assert name in have, "claim %d: the doc mutant %r has no stored mutant %r" % (n, clause, name)
                shown = {r["name"][:3] for r in rows for b in r["bad"] if b["mutant"] == name}
                for letter in sorted(set(re.findall(r"\b%d([a-z])\b" % n, clause))):
                    assert "%d%s" % (n, letter) in shown, (
                        "claim %d: the doc says row %d%s shows %r, the lane stores it in %s" % (n, n, letter, name, sorted(shown)))


def _cmd(tool, words):
    """How the doc writes a command: `TOOL --repo REPO <words>` in backticks."""
    return "`%s --repo REPO %s`" % (tool, " ".join(words))


def _fp_sentence(setup):
    """The doc's FP sentence rebuilt from the lane's setup list; a step the sentence has no word for raises."""
    words = []
    for st in setup:
        if st[0] == "g1":
            words.append("G1")
        elif st[0] == "prep":
            words.append("PREP")
        elif st[0] == "pick":
            word = "PICK(%s, %s)" % (st[1], st[2])
            if len(st) > 3:
                word += " with `--note '%s'`" % st[3]
            words.append(word)
        else:
            raise AssertionError("the doc's FP sentence has no word for the step %r" % (st[0],))
    return ", ".join(words)


def _doc_bullet(n, letter, text=None):
    """The one Check line of claim n that starts `- <n><letter> `."""
    prefix = "- %d%s " % (n, letter)
    hits = [ln for ln in _doc_para(n, "Check", text).split("\n") if ln.startswith(prefix)]
    assert len(hits) == 1, "claim %d has %d Check lines that start with %r" % (n, len(hits), prefix)
    return hits[0]


def test_the_lanes_commands_and_setups_equal_the_claims_docs_words():
    """@claim C-STAGE-28 @claim C-STAGE-29 @claim C-STAGE-30 @claim C-STAGE-31 @claim C-STAGE-32 @claim C-STAGE-33
    every command the lane runs and every setup it names reads as the doc's 0.3 table and 1.7 list write it: B1, B2,
    HPR, the two widget commands of 28, G1, PREP, PICK, P3, AUDIT, FP, the ten keys of HL and the no-write snapshot."""
    doc = _doc()
    b1 = _doc_line("B1 = `QC --repo REPO", doc)
    assert _cmd("QC", B1_ARGS) in b1 and "BR mode ok" in b1 and "`@DRIVER@` = fake" in b1, b1
    assert inspect.signature(K.make_world).parameters["driver"].default == "fake"
    b2 = _doc_line("- B2 = ", doc)
    assert _cmd("QC", B2_ARGS) in b2 and "BR mode other" in b2 and "BJ's build_id becomes `1234567`" in b2, b2
    hpr = _doc_line("- HPR = ", doc)
    assert _cmd("LG", HPR_WORDS) in hpr and "HP(m) = B1, the fake driver in mode m, then HPR" in hpr, hpr
    check28 = _doc_para(28, "Check", doc)
    for status in ("pass", "fail"):
        assert _cmd("LG", lgw_words(status)) in check28, "claim 28's Check lacks the widget %s command" % status
    g1 = _doc_line("| G1 | ", doc)
    assert "B1, the fake driver in mode all-ran, then GS" in g1 and "adds one `staging` row with status pass" in g1, g1
    assert _cmd("QO", S + ["prepare"]) in _doc_line("| PREP | ", doc)
    assert _cmd("QO", S + ["audit"]) in _doc_line("| AUDIT | ", doc)
    prow = _doc_line("| PICK(id, a) | ", doc)
    assert _cmd("QO", pick("<id>", "<a>", fh="<FH>", chs="<CH(id)>", lh="<LH>")) in prow, prow
    assert "plus `--note <text>` when a case gives one" in prow, prow
    assert pick("<id>", "<a>", note="<text>")[-2:] == ["--note", "<text>"]
    p3 = _doc_line("| P3 | ", doc)
    assert ", ".join("PICK(%s, pass)" % i for i in IDS) + ", in that order" in p3, p3
    fp = _doc_line("- FP = the setup of", doc)
    assert fp.endswith(": " + _fp_sentence(FP_SETUP) + "."), fp
    hl = _doc_line("- HL(id, answer, note, finding) = ", doc)
    m = re.search(r"where d = \{([^{}]*)\}", hl)
    assert m, hl
    keys = [item.split(" ")[0] for item in m.group(1).split(", ")]
    assert len(keys) == 10 and keys == sorted(keys) == sorted(want_dict(pick())), keys
    assert 'json.dumps(d, sort_keys=True, separators=(",",":"))` plus LF' in hl, hl
    assert "build_id `%s`" % K.BUILD_ID in hl and "session `s1`" in hl and "driver_version DV(`%s`)" % ADP in hl, hl
    assert "64 zeros" in hl and len(ZEROS) == 64 and set(ZEROS) == {"0"}
    snap = _doc_line("- QO's no-write snapshot = ", doc)
    assert "plus the cwd's file list, plus the st_mtime_ns of MT and of `%s` (each when present)" % LG_REL in snap, snap
    src = inspect.getsource(st_g1)
    assert 'K.write_br(w, "ok")' in src and 'K.fake_driver(w, "all-ran")' in src and "B1_ARGS" in src
    src = inspect.getsource(st_b2)
    assert 'K.write_br(w, "other")' in src and "B2_ARGS" in src


LH_T = "ab" * 32  # a stand-in for the list hash in the checks that recompute the lane's line oracle


def test_the_lanes_line_oracle_recomputes_the_claims_docs_line(tmp_path):
    """@claim C-STAGE-32 @claim C-STAGE-33
    want_line, the lane's formula for a line of MT, equals the literal line of the doc's 32a once the doc's
    placeholders take their values, and the 32b fail line holds the doc's words; hl_bytes, the hand-written line
    that 33 and ring 2 read, equals want_line over the same words; each line ends in one LF and nothing else."""
    bullet = _doc_bullet(32, "a")
    m = re.search(r"MT = exactly `(\{.*?\})` plus LF", bullet)
    assert m, bullet
    lit = m.group(1)
    for ph, val in (("<CH01>", K.PIN["CH1"]), ("<FH>", K.PIN["FH"]), ("<DV>", K.PIN["DV"]), ("<LH>", LH_T)):
        assert ph in lit, "the doc's 32a line lacks the placeholder %s" % ph
        lit = lit.replace(ph, val)
    got = want_line(pick("QA-ACME-01", "pass", fh=K.PIN["FH"], chs=K.PIN["CH1"], lh=LH_T), dv=K.PIN["DV"])
    assert got == (lit + "\n").encode("utf-8"), (got, lit)
    d = json.loads(got.decode("utf-8"))
    assert d["finding"] == "" and d["note"] == "" and got.count(b"\n") == 1 and got.endswith(b"\n")
    assert b'", ' not in got and b'": ' not in got
    fail = want_line(pick("QA-ACME-02", "fail", note="wrong status", fh=K.PIN["FH"], chs=K.PIN["CH2"], lh=LH_T))
    d = json.loads(fail.decode("utf-8"))
    b32 = _doc_bullet(32, "b")
    for word in ("answer `fail`", "finding `false_positive`", "id `QA-ACME-02`", "note `wrong status`"):
        assert word in b32, "the doc's 32b lacks %r" % word
    assert (d["answer"], d["finding"], d["id"], d["note"], d["check_sha256"]) == (
        "fail", "false_positive", "QA-ACME-02", "wrong status", K.PIN["CH2"])
    assert fail.count(b"\n") == 1 and fail.endswith(b"\n")
    for lh in (None, LH_T):  # no PREP in the setup: 64 zeros; a PREP before it: that PREP's hash
        ns = types.SimpleNamespace(CF=K.World.CF, read=lambda rel: CHECKS_A.encode("utf-8"))
        if lh:
            ns.lh = lh
        for cid, n, answer, note, finding in (("QA-ACME-01", 1, "pass", "", ""),
                                              ("QA-ACME-02", 2, "fail", "wrong status", "false_positive")):
            want = want_line(pick(cid, answer, note=note or None, fh=K.PIN["FH"], chs=K.PIN["CH%d" % n], lh=lh or ZEROS))
            assert hl_bytes(ns, cid, answer, note, finding) == want, (cid, lh)


# ---------------------------------------------------------------------------------------------------------
# The pins. Each hash the rows and the line oracle stand on equals the doc's table and recomputes from the doc's own
# files (SPEC_A and CHECKS_A as the doc prints them, the fake adapters as 0.3 words them), never from the kit's copy.
# ---------------------------------------------------------------------------------------------------------
PIN_LINES = (  # (the kit's pin, the doc line that prints it)
    ("SL1", "| SL1 | "), ("SL2", "| SL2 | "), ("SL3", "| SL3 | "), ("FH", "| FH (CHECKS_A filled"),
    ("CH1", "| CH(QA-ACME-01) | "), ("CH2", "| CH(QA-ACME-02) | "), ("CH3", "| CH(QA-ACME-03) | "),
    ("FH_REWORD", "| FH after the reword | "), ("CH2_REWORD", "| CH(QA-ACME-02) after the reword | "),
    ("DV", "- DV(`@OUT@/adapters`) = "), ("DV_BANG", "- With one byte `!` appended to `fake.md`: "),
    ("DV_NOLF", "- The join with no trailing LF (a mutant): "),
)


def _sha(data):
    return hashlib.sha256(data if isinstance(data, bytes) else data.encode("utf-8")).hexdigest()


def _canon(t):
    return json.dumps(t, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode("utf-8")


def _doc_hex(line):
    got = re.findall(r"`([0-9a-f]{64})`", line)
    assert len(got) == 1, "the doc line %r holds %d hash literals" % (line[:50], len(got))
    return got[0]


def test_the_pins_the_lane_stands_on_equal_the_claims_docs_table_and_recompute_from_its_files(tmp_path):
    """@claim C-STAGE-28 @claim C-STAGE-29 @claim C-STAGE-30 @claim C-STAGE-31 @claim C-STAGE-32 @claim C-STAGE-33
    each hash the rows and the line oracle stand on (SL1-3, FH, CH of the three checks, FH and CH(02) after the
    reword, DV plain, with the stray byte and with the join cut short) is the one the doc's table prints, and it
    recomputes from the doc's own files: SPEC_A, CHECKS_A and the fake adapters as 0.3 words them."""
    doc = _doc()
    printed = {key: _doc_hex(_doc_line(prefix, doc)) for key, prefix in PIN_LINES}
    assert len(set(printed.values())) == len(PIN_LINES), "two pins of the doc print one hash"
    for key, lit in printed.items():
        assert K.PIN[key] == lit, "the kit's pin %s differs from the doc's table" % key
    # the doc's formulas read as the lane writes them
    formula = re.search(r"`(json\.dumps\(.*\)\.encode\(\"utf-8\"\))`", _doc_line("| canon(t) | ", doc))
    assert formula, "the doc's canon formula is gone"
    assert "".join(formula.group(1).split()) in "".join(inspect.getsource(_canon).split())
    assert "sha256 of CF's bytes" in _doc_line("| FH | ", doc)
    assert "sha256 of canon(the parsed TOML table of that one check)" in _doc_line("| CH(id) | ", doc)
    assert "the first 12 hex digits" in _doc_line("| short(h) | ", doc)
    dv_row = _doc_line("| DV(a) | ", doc)
    for words in ("`<relpath> <sha256 of the file>`", "each ending in LF", "sorted by relpath bytes"):
        assert words in dv_row, dv_row
    # SL1-3 from SPEC_A, FH and CH from CHECKS_A as the doc prints it
    pf = [ln for ln in K.doc_fence("SPEC_A (each line ends in LF):").split("\n") if ln.startswith("Pass/fail:")]
    assert len(pf) == 3, pf
    sls = [_sha(ln) for ln in pf]
    assert sls == [printed["SL1"], printed["SL2"], printed["SL3"]]
    head = "CHECKS_A (each line ends in LF; "
    sizes = re.search(r"(\d+) bytes before the fill, (\d+) after", _doc_line(head, doc))
    assert sizes, "the doc's CHECKS_A line names no sizes"
    cks = K.doc_fence(head)
    assert len(cks.encode("utf-8")) == int(sizes.group(1))
    for n in (1, 2, 3):
        assert cks.count("@SL%d@" % n) == 1
        cks = cks.replace("@SL%d@" % n, sls[n - 1])
    assert len(cks.encode("utf-8")) == int(sizes.group(2)) and _sha(cks) == printed["FH"]
    filled = re.search(r"\(CHECKS_A filled, (\d+) bytes\)", _doc_line("| FH (CHECKS_A filled", doc))  # the table's own size
    assert filled and int(filled.group(1)) == int(sizes.group(2)) == len(CHECKS_A.encode("utf-8")), (
        filled and filled.group(1), sizes.groups(), len(CHECKS_A.encode("utf-8")))
    assert printed["FH"][:12] == K.SHORT_FH and "short(FH) = `%s`" % K.SHORT_FH in doc
    chs = {t["id"]: _sha(_canon(t)) for t in K.parse_checks(cks)["check"]}
    assert [chs["QA-ACME-0%d" % n] for n in (1, 2, 3)] == [printed["CH1"], printed["CH2"], printed["CH3"]]
    # the reword: the lane's edit equals the doc's words; only check 2 moves
    old, new = "The status says Paid.", "The status reads Paid."
    assert "changed from `%s` to `%s`" % (old, new) in doc and REWORD == [["replace", old, new]]
    assert cks.count(old) == 1
    rew = cks.replace(old, new)
    rchs = {t["id"]: _sha(_canon(t)) for t in K.parse_checks(rew)["check"]}
    assert _sha(rew) == printed["FH_REWORD"] and rchs["QA-ACME-02"] == printed["CH2_REWORD"]
    assert (rchs["QA-ACME-01"], rchs["QA-ACME-03"]) == (chs["QA-ACME-01"], chs["QA-ACME-03"])
    # DV from the two files 0.3 words, with the stray byte, with the join cut short, and from the folder the kit writes
    sent = _doc_line("The fake adapters folder `@OUT@/adapters/` holds", doc)
    m = re.search(r"`README\.md` = `([^`]*)` plus LF and `fake\.md` = `([^`]*)` plus LF", sent)
    assert m, sent
    files = {"README.md": m.group(1) + "\n", "fake.md": m.group(2) + "\n"}

    def rows(fs):
        return ["%s %s" % (rel, _sha(fs[rel])) for rel in sorted(fs, key=lambda r: r.encode("utf-8"))]

    bang = dict(files, **{"fake.md": files["fake.md"] + "!"})
    assert _sha("".join(r + "\n" for r in rows(files))) == printed["DV"]
    assert _sha("".join(r + "\n" for r in rows(bang))) == printed["DV_BANG"]
    assert _sha("\n".join(rows(files))) == printed["DV_NOLF"]
    for stray, key in ((False, "DV"), (True, "DV_BANG")):
        assert K.dv_of(K.write_fake_adapters(str(tmp_path / key), bang=stray)) == printed[key], key


# ---------------------------------------------------------------------------------------------------------
# The order of the reasons: claim 28's list and claim 31's K31 read as the doc writes them, each row expects the word
# the doc's Check line names for it, and an order mutant swaps two words the right way round.
# ---------------------------------------------------------------------------------------------------------
def _doc_list(n, text=None):
    """The first bracketed list of claim n's Formal paragraph, as words."""
    m = re.search(r"\[([^\]]*)\]", _doc_para(n, "Formal", text))
    assert m, "claim %d: the Formal paragraph holds no list" % n
    return tuple(w.strip() for w in m.group(1).split(","))


def _doc_codes(n, text=None):
    """The reasons of claim n's Predicate in its order: each backticked word that opens a parenthesis."""
    return tuple(re.findall(r"`(\w+)` \(", _doc_para(n, "Predicate", text)))


def _doc_results(bullet):
    """What a Check line says each case prints: the word after every arrow, `ok` for a case that exits 0."""
    out = []
    for part in bullet.split("→")[1:]:
        m = re.match(r"\s*(?:both\s+)?(?:`(?:staging_not_green\s+)?(\w+)`|(exit 0))", part)
        assert m, "no result after the arrow in %r" % part[:60]
        out.append(m.group(1) or "ok")
    return out


def _rows_of(n, letter):
    """The rows of one doc letter that the doc's Check line names; THIN28 rows (hand-written staging rows) sit beside them."""
    return [r for r in SCEN[_claim(n)]["rows"] if r["name"][:3] == "%d%s" % (n, letter) and r["name"] not in THIN28]


def _row28_result(row):
    exp = row["exp"]
    if exp["exit"] == 0:
        return "ok"
    m = re.fullmatch(r"staging_not_green (\w+)\n", exp["stdout"])
    assert m and exp["exit"] == 2 and exp["stderr_empty"] is True, (row["name"], exp)
    return m.group(1)


def _row31_code(row):
    exp = row["exp"]
    assert exp["exit"] == 2 and exp["no_text"] == "recorded" and exp.get("unchanged") is True, (row["name"], exp)
    return exp["fields"]["code"]


def test_claim_28_reasons_stand_in_the_docs_order_and_each_row_expects_the_reason_the_doc_names():
    """@claim C-STAGE-28
    the reasons of the Formal list and of the Predicate agree in the doc; every Check line's arrows name the reason,
    or the exit 0, of the lane's rows of that letter in the same order; every row leaves the snapshot unchanged
    (28i); each order mutant prints a later reason of the doc's order where the row expects an earlier one."""
    order = _doc_list(28)
    assert order == _doc_codes(28) and len(set(order)) == len(order) == 4, (order, _doc_codes(28))
    for letter in DOC_ROWS[28]:
        bullet = _doc_bullet(28, letter)
        have = [_row28_result(r) for r in _rows_of(28, letter)]
        assert have, "claim 28 has no stored row for %s" % letter
        assert all(w == "ok" or w in order for w in have), have
        if "→" in bullet:  # 28i names no case of its own: it says every row above
            assert have == _doc_results(bullet), (letter, have, _doc_results(bullet))
    for r in SCEN[_claim(28)]["rows"]:
        assert r["exp"].get("unchanged") is True, r["name"]
    seen = 0
    for mut in SCEN[_claim(28)]["mutants"]:
        m = re.fullmatch(r"(\w+?)_before_(\w+)", mut)
        if not m:
            continue
        late, early = m.groups()
        assert order.index(early) < order.index(late), "the doc's order does not put %s before %s" % (early, late)
        hits = [b for r in SCEN[_claim(28)]["rows"] if _row28_result(r) == early for b in r["bad"] if b["mutant"] == mut]
        assert hits and all(b["obs"]["rc"] == 2 and b["obs"]["out"] == "staging_not_green %s\n" % late for b in hits), mut
        seen += 1
    assert seen == 2, "claim 28 has %d order mutants" % seen


def test_claim_31_codes_stand_in_the_docs_order_and_each_row_expects_the_code_the_doc_names():
    """@claim C-STAGE-31
    K31 of the lane equals the doc's list and the order of its Predicate; every Check line's arrows name the code of
    the lane's rows of that letter in the same order (`each` stands for every value of 31a and 31b); the eight
    pairs of 31j print the earlier code, which reads K31 without its last word; 31k repeats 31a, 31f and 31h."""
    assert _doc_list(31) == K31 == _doc_codes(31) and len(set(K31)) == len(K31) == 9, (_doc_list(31), K31)
    for letter in "abcdefghij":
        bullet = _doc_bullet(31, letter)
        want = _doc_results(bullet)
        have = [_row31_code(r) for r in _rows_of(31, letter)]
        if bullet.rstrip(".").endswith(" each"):
            assert len(want) == 1, bullet
            want = want * len(have)
        assert have == want and have, (letter, have, want)
    assert [_row31_code(r) for r in _rows_of(31, "j")] == list(K31[:8])
    again = sorted(r["name"] for r in SCEN[_claim(31)]["rows"] if r["name"].startswith("31k-"))
    assert again == sorted("31k-" + r["name"] for letter in "afh" for r in _rows_of(31, letter)), again
    k31 = _doc_bullet(31, "k")
    assert "Rows 31a, 31f and 31h again after one PICK(QA-ACME-03, pass)" in k31 and "st_mtime_ns" in k31, k31
    for r in SCEN[_claim(31)]["rows"]:
        _row31_code(r)  # every row: exit 2, no `recorded` on stdout, the snapshot unchanged
        once = r["name"].startswith("31k-")
        assert r["exp"]["fields"]["mt_present"] is once, r["name"]
        picks = [s for s in r["setup"] if s[0] == "pick"]  # 31k holds the one PICK(QA-ACME-03, pass) of the doc, no other row a PICK
        assert picks == ([["pick", "QA-ACME-03", "pass"]] if once else []), (r["name"], picks)
    # a pair swapped in K31 prints the pair's later code; bad_answer and no_note never hold together, so no pair joins them
    assert "`bad_answer` and `no_note` never hold together, so no pair joins them" in _doc_para(31, "Tautology notes")
    swapped = [(r, b) for r in _rows_of(31, "j") for b in r["bad"] if b["mutant"] == "k31_neighbours_swapped"]
    assert swapped, "no 31j row holds the swapped-neighbours mutant"
    for r, b in swapped:
        later = K31[max(K31.index(_row31_code(r)) + 1, K31.index("unknown_id"))]
        assert b["obs"]["rc"] == 2 and b["obs"]["out"].split()[0] == later, (r["name"], b["obs"]["out"])


# ---------------------------------------------------------------------------------------------------------
# Static resolution of the stored rows. At base the live tests stop at K.need, so a typo in a step kind, an act kind,
# a word count, a placeholder, a world key or a driver mode would stay hidden until QO and QC exist, and then read as
# a false red. These guards resolve every name of every stored row against the harness today, never running QO.
# ---------------------------------------------------------------------------------------------------------
ROW_KEYS = {"name", "act", "exp", "setup", "good", "bad", "world", "snap", "ignore", "absent_path"}  # what exec_row reads
ROW_NEEDS = {"name", "act", "exp", "good", "bad"}
ENGINE_STEP_KINDS = set(re.findall(r'kind == "(\w+)"', inspect.getsource(P.step)))
ENGINE_ACT_KINDS = set(re.findall(r'kind == "(\w+)"', inspect.getsource(P.act_obs)))
ENGINE_STEP_ARGS = {"cf": (1, 1), "write": (2, 2), "build": (0, 1), "driver": (1, 2), "p3": (0, 0)}  # P.step's words (lo, hi)
FILLS_ITSELF = {"write": (1,), "rm": (0,), "append": (1,)}  # the setup words a step fills (the engine fills none of a setup)
LH_ACTS = ("qox", "qoxr", "rec", "recb")  # the acts that fill @LH@ in their argv from the PREP of the setup
PLACEHOLDER = re.compile(r"@[A-Z][A-Z0-9_]*(?::[A-Z0-9_]+)?@")
# what a setup step leaves for the next ones: BJ, RJ with EJ, a passing staging row, the PREP hash, MT
LEAVES = {"bj": {"build", "g1", "b2"}, "rj": {"driver", "g1"}, "green": {"g1", "hpr", "hpr_part"}, "lh": {"prep", "p3"},
          "mt": {"pick", "p3", "hl"}}
NEEDS = {"driver": ("bj",), "gsx": ("rj",), "hpr": ("bj", "rj"), "hpr_part": ("bj", "rj"), "prep": ("green",), "p3": ("green",), "pick": ("lh",),
         "mtedit": ("mt",)}
FILE_NEEDS = {K.World.BJ: "bj", K.World.RJ: "rj", K.World.EJ: "rj"}  # `rm` and `append` name a file an earlier step made


def _strings(x):
    """Every string of a nested list, tuple or dict (keys and values)."""
    if isinstance(x, str):
        yield x
    elif isinstance(x, dict):
        for k, v in x.items():
            yield from _strings(k)
            yield from _strings(v)
    elif isinstance(x, (list, tuple)):
        for v in x:
            yield from _strings(v)


def _holds(x):
    """The placeholders (`@LH@`, `@PIN:CH1@` ...) a nested value names."""
    return [m for s in _strings(x) for m in PLACEHOLDER.findall(s)]


def _binds(fn, *args, **kw):
    """True when `fn(*args, **kw)` fits fn's signature (the call itself never runs)."""
    try:
        inspect.signature(fn).bind(*args, **kw)
    except TypeError:
        return False
    return True


def test_every_stored_row_names_only_steps_acts_placeholders_and_worlds_the_harness_resolves():
    """@claim C-STAGE-28 @claim C-STAGE-29 @claim C-STAGE-30 @claim C-STAGE-31 @claim C-STAGE-32 @claim C-STAGE-33
    every row resolves before any tool exists: each setup step names a step of this lane or one of the five engine steps
    with the number of words the handler takes; each act names an act of this lane or an engine act; a lane handler
    never hides an engine one but `prep`; a placeholder is one the engine or the lane fills (`@LH@` only in an act that
    fills it, after a PREP of the setup); the world binds to K.make_world; no step reads a file or a hash that no
    earlier step left; each row name carries its claim number, uses lowercase letters, digits and hyphens only (one folder
    per name on a file system that ignores case) and stands once; every step and act of the lane has a row."""
    assert ENGINE_STEP_KINDS >= set(ENGINE_STEP_ARGS) and ENGINE_ACT_KINDS >= {"qo", "qor"}, (ENGINE_STEP_KINDS, ENGINE_ACT_KINDS)
    assert not set(XACTS) & ENGINE_ACT_KINDS, "a lane act hides an engine act: %s" % sorted(set(XACTS) & ENGINE_ACT_KINDS)
    assert set(XSTEPS) & ENGINE_STEP_KINDS == {"prep"}, sorted(set(XSTEPS) & ENGINE_STEP_KINDS)  # the one deliberate overlap
    steps_used, acts_used = set(), set()
    for n in CLAIMS:
        names = set()
        for r in SCEN[_claim(n)]["rows"]:
            name, act = r["name"], r["act"]
            assert set(r) <= ROW_KEYS and ROW_NEEDS <= set(r), (name, sorted(set(r) ^ ROW_KEYS))
            m = re.fullmatch(r"(\d\d)([a-z])[a-z0-9-]*", name)
            assert m and int(m.group(1)) == n and name not in names, name
            names.add(name)  # lowercase only: the engine makes one folder per name (a file system may ignore case)
            assert _binds(K.make_world, "base", **P.world_kwargs(r.get("world", {}))), (name, r.get("world"))
            have = set()
            for st in r.get("setup", []):
                assert isinstance(st, list) and st and isinstance(st[0], str), (name, st)
                kind, words = st[0], st[1:]
                steps_used.add(kind)
                if kind in XSTEPS:
                    assert _binds(XSTEPS[kind], object(), *words), (name, "the step of this lane takes other words", st)
                else:
                    assert kind in ENGINE_STEP_ARGS, (name, "no step of this lane, no engine step it vetted", st)
                    assert ENGINE_STEP_ARGS[kind][0] <= len(words) <= ENGINE_STEP_ARGS[kind][1], (name, st)
                for i, word in enumerate(words):
                    assert not _holds(word) or i in FILLS_ITSELF.get(kind, ()), (name, "the step fills no placeholder in word", i, st)
                need = set(NEEDS.get(kind, ()))
                if kind in ("rm", "append") and words and words[0] in FILE_NEEDS:
                    need.add(FILE_NEEDS[words[0]])
                assert need <= have, (name, "the step reads what no earlier step left", st, sorted(need - have))
                have |= {key for key, kinds in LEAVES.items() if kind in kinds}
                if kind == "gsx" and words == ["pass"]:
                    have.add("green")
            assert isinstance(act, list) and act and isinstance(act[0], str), (name, act)
            acts_used.add(act[0])
            if act[0] in XACTS:
                assert _binds(XACTS[act[0]], object(), *act[1:]), (name, "the act of this lane takes other words", act)
            else:
                assert act[0] in ENGINE_ACT_KINDS, (name, "no act of this lane, no engine act", act)
            for part, val in (("act", act), ("exp", r["exp"])):
                for ph in _holds(val):
                    pin = re.fullmatch(r"@PIN:([A-Z0-9_]+)@", ph)
                    fills = ph in ("@REPO@", "@OUT@") or bool(pin and pin.group(1) in K.PIN)
                    fills = fills or (ph == "@LH@" and part == "act" and act[0] in LH_ACTS and "lh" in have)
                    assert fills, (name, part, "the placeholder is filled by no one", ph)
            for part, val in (("world", r.get("world", {})), ("good", r["good"]), ("bad", r["bad"])):
                assert not _holds(val), (name, part, _holds(val))
    assert set(XSTEPS) - steps_used == {"moveout"}, sorted(set(XSTEPS) - steps_used)  # 33i's act runs it, no row names it
    assert "st_moveout(w)" in inspect.getsource(act_a33i)
    assert set(XACTS) <= acts_used, sorted(set(XACTS) - acts_used)


def _doc_driver_modes():
    """The modes the claims doc lists for the fake driver: the all-ran item and the rows of its table (a cell
    `verdict-key-1 to -4` stands for four)."""
    lines = _doc().split("\n")
    at = lines.index(_doc_line("The fake driver: a test function"))
    end = lines.index(_doc_line("The qa inspector's fake (workflow runs)"))
    assert 0 < at < end, (at, end)
    modes = set()
    for ln in lines[at:end]:
        m = re.match(r"- ([a-z][a-z0-9-]*) \(", ln) or re.match(r"\| ([a-z][a-z0-9 -]*) \|", ln)
        if m:
            span = re.fullmatch(r"(.+-)(\d) to -(\d)", m.group(1))
            modes |= {span.group(1) + str(k) for k in range(int(span.group(2)), int(span.group(3)) + 1)} if span else {m.group(1)}
    return modes


def test_every_driver_mode_a_row_names_stands_in_the_claims_doc_and_in_the_kits_driver():
    """@claim C-STAGE-28 @claim C-STAGE-29 @claim C-STAGE-30 @claim C-STAGE-31 @claim C-STAGE-32 @claim C-STAGE-33
    each mode of a `driver` step is a mode the claims doc lists (its all-ran item or a row of its mode table) and, but
    for all-ran, one K.fake_driver names; the kit never validates a mode, so a typo would build the honest run and
    read as a false red once the tools exist."""
    modes = {st[1] for n in CLAIMS for r in SCEN[_claim(n)]["rows"] for st in r.get("setup", []) if st[0] == "driver"}
    listed = _doc_driver_modes()
    assert modes and modes <= listed, (sorted(modes), sorted(listed))
    src = inspect.getsource(K.fake_driver)
    assert all('"%s"' % mode in src for mode in modes - {"all-ran"}), (sorted(modes), "a mode the kit's driver never names")


def test_this_file_holds_no_path_of_this_machine_and_cites_no_claim_but_its_six():
    """@claim C-STAGE-28 @claim C-STAGE-29 @claim C-STAGE-30 @claim C-STAGE-31 @claim C-STAGE-32 @claim C-STAGE-33
    no string constant of this file starts with a root folder of this machine or holds its home, temp, plugin or
    working folder; no line of its text (a comment too) names one of those folders or a piece of a machine path the
    fixture guard cannot see; every claim id it names lies in the lane's six, and each of the six stands in it."""
    with open(__file__, encoding="utf-8") as fp:
        src = fp.read()
    strings = [n.value for n in ast.walk(ast.parse(src)) if isinstance(n, ast.Constant) and isinstance(n.value, str)]
    assert len(strings) > 200, len(strings)
    assert P.no_abs_path(strings) == [], P.no_abs_path(strings)
    starts, inside = P.machine_prefixes()
    assert not [p for p in inside if p in src], [p for p in inside if p in src]
    pieces = ("/Us" + "ers/", "/pri" + "vate/", "/Vol" + "umes/", "/op" + "t/homebrew", "claude-" + "502")
    assert not [p for p in pieces if p in src], [p for p in pieces if p in src]
    ids = set(re.findall(r"\bC-[A-Za-z0-9]+-[A-Za-z0-9]+", src))
    assert ids == {_claim(n) for n in CLAIMS}, sorted(ids ^ {_claim(n) for n in CLAIMS})


def test_the_past_time_the_lane_gives_mt_and_the_ledger_reads_as_the_year_2001():
    """@claim C-STAGE-28 @claim C-STAGE-29 @claim C-STAGE-30 @claim C-STAGE-31 @claim C-STAGE-32 @claim C-STAGE-33
    PAST, the age the test gives MT and the ledger before it measures a call, equals 2001-01-01 00:00:00 UTC, so any
    write of a call moves st_mtime_ns by decades and the no-write pins can say NO."""
    stamp = datetime.datetime.fromtimestamp(PAST, datetime.timezone.utc)
    assert stamp.isoformat() == "2001-01-01T00:00:00+00:00", stamp.isoformat()


# ---------------------------------------------------------------------------------------------------------
# G7: each row of a claim pins what the doc's Check bullets print, in the doc's own words (a literal the doc prints
# in backticks), and wherever the doc's Predicate fixes a rule (audit's header, counts and lines, its bad-line rule)
# the pins equal that rule applied to the row's own setup words. A wrong pin would read as a false red once QO
# exists; these guards read it red today.
# ---------------------------------------------------------------------------------------------------------
def _ticks(text):
    """The backticked words of a doc line, in order."""
    return re.findall(r"`([^`]*)`", text)


def _row(n, name):
    hits = [r for r in SCEN[_claim(n)]["rows"] if r["name"] == name]
    assert len(hits) == 1, "claim %d has %d rows named %r" % (n, len(hits), name)
    return hits[0]


class _MemMT:
    """Just enough of a world for st_mtedit and hl_bytes: MT's bytes in memory, CF, and the hash of the latest PREP."""
    CF = K.World.CF

    def __init__(self):
        self.mt, self.lh = None, LH_T

    def read(self, rel):
        return CHECKS_A.encode("utf-8") if rel == self.CF else self.mt

    def write(self, rel, data):
        assert rel == MT_REL, rel
        self.mt = data


def _mt_of(setup):
    """MT's bytes after a setup list: the line of each pick from the lane's formula, each hl line, each edit (None: no MT)."""
    w = _MemMT()
    for st in setup:
        kind = st[0]
        if kind in ("g1", "prep"):
            continue
        if kind == "mtedit":
            st_mtedit(w, st[1])
        elif kind == "hl":
            w.mt = (w.mt or b"") + hl_bytes(w, *st[1:])
        elif kind in ("p3", "pick", "pickv"):
            picks = [(cid, "pass", None, "s1") for cid in IDS] if kind == "p3" else [
                (st[1], st[2], st[3] if len(st) > 3 else None, st[4] if len(st) > 4 else "s1")]
            for cid, answer, note, session in picks:
                n = IDS.index(cid) + 1
                line = pick(cid, answer, note=note, fh=K.PIN["FH"], chs=K.PIN["CH%d" % n], lh=LH_T, session=session)
                w.mt = (w.mt or b"") + want_line(line)
        else:
            raise AssertionError("the model of MT has no word for the step %r" % (kind,))
    return w.mt


def _doc_bad_lines(mt):
    """The doc's rule for a bad MT line (claim 33's Predicate): a line that does not parse as a JSON object, repeats a
    key or holds an answer other than `pass` or `fail`; k counts from 1 and the empty piece after the final LF counts
    as no line."""
    def pairs(items):
        keys = [k for k, _ in items]
        if len(set(keys)) != len(keys):
            raise ValueError("repeated key")
        return dict(items)

    pieces = (mt or b"").decode("utf-8").split("\n")
    if pieces and pieces[-1] == "":
        pieces.pop()
    bad = []
    for k, piece in enumerate(pieces, 1):
        try:
            d = json.loads(piece, object_pairs_hook=pairs)
        except ValueError:
            d = None
        if not isinstance(d, dict) or d.get("answer") not in ("pass", "fail"):
            bad.append("bad_line %d" % k)
    return bad


def _doc_audit(mt):
    """What claim 33's Predicate says audit prints over the checks of CHECKS_A for MT's bytes (no bad line in them):
    the first line, then one line per check in CF order from the latest line per id."""
    latest = {}
    for piece in (mt or b"").decode("utf-8").split("\n"):
        if piece:
            d = json.loads(piece)
            latest[d["id"]] = d
    got = [(c["id"], latest.get(c["id"])) for c in K.parse_checks(CHECKS_A)["check"]]
    done = [d for _, d in got if d]
    # the doc: fp = finding `false_positive` (whatever the answer); p = answer `pass` with the finding absent or ""; f = the
    # rest of the answered lines (a `fail`, or a `pass` that carries any other finding of any JSON type); p + f + fp = a always
    fp = sum(d.get("finding", "") == "false_positive" for d in done)
    p = sum(d["answer"] == "pass" and d.get("finding", "") == "" for d in done)
    f = len(done) - p - fp
    assert p + f + fp == len(done), (p, f, fp, len(done))  # the doc: p + f + fp = a

    def shown(x):  # a blank prints `-`; a finding that is not blank, whatever its JSON type, never prints `-`
        return "-" if x == "" else (x if isinstance(x, str) else json.dumps(x))

    lines = [" ".join([cid] + ([d["answer"], shown(d.get("finding", "")), d["session"] or "-", d["note"] or "-"]
                               if d else ["none", "-", "-", "-"])) for cid, d in got]
    return hdr(len(done), p, f, fp, n=len(got)), lines


A33_BYTES = aud(hdr(3, 3, 0, 0), L01, L02P, L03).encode("utf-8")  # 33a's stdout


def _doc_spec33(mt):
    """The field rules claim 33's Predicate gives for line 4 of the audit, from the MT the setup built (its last line is
    the check under test): the third field by the finding, the fourth by the session, the fifth by the note."""
    d = json.loads((mt or b"").decode("utf-8").split("\n")[-2])
    fnd, ses, note = d.get("finding", ""), d["session"], d["note"]
    if fnd == "":
        f3 = ["exact", "-"]
    elif fnd == "false_positive":
        f3 = ["exact", "false_positive"]
    else:  # the owner's words, in order, as one clean field in an open spelling
        f3 = ["field", fnd.split() if isinstance(fnd, str) and fnd != "-" else []]
    if ses == "":
        f4 = ["exact", "-"]
    elif ses.strip() == "":
        f4 = ["any"]
    elif any(c.isspace() for c in ses):
        f4 = ["field", ses.split()]
    else:
        f4 = ["exact", ses]
    if note.strip() == "":
        f5 = ["exact", "-"]
    elif "\n" not in note and "\r" not in note and all(c.isprintable() for c in note) and note == note.strip():
        f5 = ["exact", note]
    else:
        f5 = ["words", note.split()]
    return {"ans": d["answer"], "f3": f3, "f4": f4, "f5": f5}


def test_claim_33_rows_pin_the_docs_audit_header_lines_bad_lines_and_the_no_write_snapshot():
    """@claim C-STAGE-33
    the header template and the line template of the Predicate rebuild the lane's hdr and its line shape; every Check
    bullet's literals sit in the rows of that letter at the place the bullet gives (first line, line 3, lines 3 and
    4, three `none` lines, `--session s2`, the five `bad_line` sets with their edits and `exit 1`, the moved files of
    33i); each row's header and lines also equal the Predicate's rule applied to the MT its own setup builds, and each
    row's `bad_lines` equals the doc's bad-line rule applied to that MT; every row pins 33h's no-write snapshot."""
    pred = _doc_para(33, "Predicate")
    template = "audit checks=<n> answered=<a> pass=<p> fail=<f> false_positive=<fp>"
    assert "`%s`" % template in pred and "`<id> <answer|none> <finding|-> <session|-> <note|->`" in pred, pred
    shaped = template
    for ph, val in (("<n>", 5), ("<a>", 1), ("<p>", 2), ("<f>", 3), ("<fp>", 4)):
        shaped = shaped.replace(ph, str(val))
    assert hdr(1, 2, 3, 4, n=5) == shaped, (hdr(1, 2, 3, 4, n=5), shaped)
    assert pred.startswith("**Predicate.** audit reads only MT and CF. Its first line reads "), pred
    assert ("prints a line exactly `bad_line <k>` (k counts from 1; the empty piece after the final LF counts as no line) "
            "and the run exits 1; otherwise exit 0. It never writes.") in pred and "does not parse as a JSON object" in pred
    assert "so p + f + fp = a always;" in pred, pred  # _doc_audit asserts the same sum over the lines it counts
    assert "a finding that is not blank, whatever its JSON type, never prints `-`" in pred, pred
    assert ("p = answer `pass` with the `finding` key absent or the string `\"\"`, f = every other answered line (answer `fail`, "
            "or a `pass` that carries any other finding: a string such as `\"none\"`, or a JSON `false`, `0` or `null`)") in pred, pred
    assert _cmd("QO", S + ["audit"]) in _doc_para(33, "Scope")
    rows = {r["name"]: r for r in SCEN[_claim(33)]["rows"]}
    bul = {x: _doc_bullet(33, x) for x in "abcdefghijklmnopqr"}
    tk = {x: _ticks(b) for x, b in bul.items()}
    ra, rb, rc, rd, re_, rf = (_row(33, n) for n in ("33a-p3", "33b-fp", "33c-hand-line", "33d-one-pick", "33e-no-mt",
                                                      "33f-latest-line"))
    # the setups, in the doc's words
    assert bul["a"].startswith("- 33a P3 → exit 0; ") and ra["setup"] == [["g1"], ["p3"]], ra["setup"]
    assert bul["b"].startswith("- 33b FP → ") and rb["setup"] == FP_SETUP, rb["setup"]
    assert bul["e"].startswith("- 33e no MT → exit 0, ") and re_["setup"] == [["g1"], ["prep"]], re_["setup"]
    assert bul["i"].startswith("- 33i after FP, BJ, RJ, EJ, RUN(1), CFG, ") and _row(33, "33i-moved-out")["setup"] == FP_SETUP

    def said(setup):
        """The doc's words for the steps after G1 and PREP: PICK(id, answer), ..., then HL(id, answer, `note`, "finding")."""
        assert setup[:2] == [["g1"], ["prep"]], setup
        return ", ".join("PICK(%s, %s)" % (st[1], st[2]) if st[0] == "pick" else
                         'then HL(%s, %s, `%s`, "%s")' % (st[1], st[2], st[3], st[4]) for st in setup[2:])

    assert bul["c"].startswith("- 33c %s → " % said(rc["setup"])), (said(rc["setup"]), bul["c"])
    assert bul["d"].startswith("- 33d %s only → " % said(rd["setup"])), (said(rd["setup"]), bul["d"])
    assert rf["setup"][:len(FP_SETUP)] == FP_SETUP and len(rf["setup"]) == len(FP_SETUP) + 1, rf["setup"]
    tail = rf["setup"][-1]
    assert bul["f"].startswith("- 33f FP, then PICK(%s, %s) with `--session %s` → " % (tail[1], tail[2], tail[4])), bul["f"]
    # the literals of each bullet, at the places it gives
    assert "stdout exactly 4 lines: " in bul["a"] and len(tk["a"]) == 4, tk["a"]
    assert (ra["exp"]["first"], ra["exp"]["findings_exact"]) == (tk["a"][0], tk["a"][1:])
    assert "line 3 exactly" in bul["b"] and len(tk["b"]) == 2, tk["b"]
    assert (rb["exp"]["first"], rb["exp"]["findings_exact"][3 - 2]) == tuple(tk["b"])  # line 1 = the header, so line 3 = the 2nd check
    rj = _row(33, "33j-pass-with-finding")
    assert bul["j"].startswith("- 33j PICK(QA-ACME-01, pass), PICK(QA-ACME-02, pass), then "
                               'HL(QA-ACME-03, pass, "", false_positive) → exit 0, '), bul["j"]
    assert rj["setup"] == [["g1"], ["prep"], ["pick", "QA-ACME-01", "pass"], ["pick", "QA-ACME-02", "pass"],
                           ["hl", "QA-ACME-03", "pass", "", "false_positive"]], rj["setup"]
    assert len(tk["j"]) == 2 and "as line 4" in bul["j"], tk["j"]
    assert (rj["exp"]["first"], rj["exp"]["findings_exact"][2]) == tuple(tk["j"])
    assert rj["exp"]["first"] == hdr(3, 2, 0, 1), "pass + fail + false_positive = answered, the line counted once"
    assert "never as a pass" in bul["j"] and "R-STAGE-23" in bul["j"], bul["j"]
    assert tk["c"][0] == rc["setup"][-1][3] and len(tk["c"]) == 3, tk["c"]
    assert (rc["exp"]["first"], rc["exp"]["findings_exact"][2]) == (tk["c"][1], tk["c"][2])
    assert "as lines 3 and 4" in bul["d"] and len(tk["d"]) == 3, tk["d"]
    assert (rd["exp"]["first"], rd["exp"]["findings_exact"][1:]) == (tk["d"][0], tk["d"][1:])
    assert "three `none - - -` lines" in bul["e"] and len(tk["e"]) == 2, tk["e"]
    assert (re_["exp"]["first"], re_["exp"]["findings_exact"]) == (tk["e"][0], ["%s %s" % (i, tk["e"][1]) for i in IDS])
    assert re_["exp"]["fields"]["mt_present"] is False
    assert tk["f"][0] == "--session s2" and len(tk["f"]) == 3, tk["f"]
    assert (rf["exp"]["first"], rf["exp"]["findings_exact"][1]) == (tk["f"][1], tk["f"][2])
    # the rule of the Predicate, applied to the MT each row's setup builds
    for r in rows.values():
        mt = _mt_of(r["setup"])
        want_bad = _doc_bad_lines(mt)
        assert want_bad == r["exp"]["fields"].get("bad_lines", []), (r["name"], want_bad, r["exp"]["fields"])
        assert r["exp"]["exit"] == (1 if want_bad else 0), (r["name"], r["exp"]["exit"], want_bad)
        if want_bad or r["name"] == "33h-ok":  # 33h's own rows pin the exit and the no-write snapshot, nothing printed
            assert "first" not in r["exp"] and "findings_exact" not in r["exp"], r["name"]  # the claim leaves the rest open
            continue
        first, lines = _doc_audit(mt)
        if r["name"][:3] in ("33l", "33m", "33n", "33o", "33p", "33q", "33r"):  # field rules by the doc, no spelling
            spec = r["act"][1]
            want = _doc_spec33(mt)
            is_p = r["name"][:3] == "33p"
            assert r["act"][0] == "a33w" and spec == (dict(want, same33a=True) if is_p else want), (r["name"], spec, want)
            assert r["exp"]["first"] == first and r["exp"]["in_order"] == lines[:2] and "findings_exact" not in r["exp"], r["name"]
            assert all(r["exp"]["fields"][k] is True for k in FACT33), r["name"]
            assert (r["exp"].get("stdout") == aud(hdr(3, 3, 0, 0), L01, L02P, L03)) == is_p, r["name"]  # 33a's bytes
            assert (r["exp"]["fields"].get("same_as_33a") is True) == is_p, r["name"]
            continue
        if r["name"] in ("33k-ii-false", "33k-iii-zero", "33k-iv-null"):  # line 4 by shape only: the spelling stays open
            assert r["exp"]["first"] == first and r["exp"]["in_order"] == lines[:2] and "findings_exact" not in r["exp"], r["name"]
            assert r["exp"]["fields"]["line4_ok"] is True and r["act"] == ["a33k"], (r["name"], r["act"])
            assert len(lines[2].split(" ")) == 5 and lines[2].split(" ")[2] not in ("", "-"), lines[2]  # the doc's own print
            continue
        assert (r["exp"]["first"], r["exp"]["findings_exact"], r["exp"]["in_order"]) == (first, lines, lines), r["name"]
        assert r["act"] == ["qox"] + S + ["audit"] or r["name"] == "33i-moved-out", (r["name"], r["act"])
    # 33k: the four finding types, each in its own row; (i) pins line 4, (ii)-(iv) pin its shape
    rk = {n: _row(33, n) for n in ("33k-i-none", "33k-ii-false", "33k-iii-zero", "33k-iv-null")}
    assert bul["k"].startswith("- 33k PICK(QA-ACME-01, pass), PICK(QA-ACME-02, pass), then "
                               'HL(QA-ACME-03, pass, "", <finding>) with the finding\'s JSON type kept'), bul["k"]
    assert "in one row per sub-case: (i) the string `\"none\"`, (ii) `false`, (iii) `0`, (iv) `null` → each exit 0" in bul["k"], bul["k"]
    assert tk["k"][0] == "json.dumps", tk["k"]  # the finding's JSON type kept, as in 35h
    t4 = tk["k"][1:]  # the four sub-case findings, the first line, then line 4 of (i)
    kf = [json.loads(x) for x in t4[:4]]
    assert kf == ["none", False, 0, None] and t4[4] == hdr(3, 2, 1, 0) == "audit checks=3 answered=3 pass=2 fail=1 false_positive=0"
    assert "Line 4: (i) exactly `%s`; (ii)–(iv) five space-separated fields: " % t4[5] in bul["k"], bul["k"]
    assert t4[5] == "QA-ACME-03 pass none s1 -" and "a third field that is non-empty and is not `-`" in bul["k"], tk["k"]
    for (name, r), want in zip(rk.items(), kf):
        hl = r["setup"][-1]
        assert r["setup"][:-1] == [["g1"], ["prep"], ["pick", "QA-ACME-01", "pass"], ["pick", "QA-ACME-02", "pass"]], r["setup"]
        assert hl[:4] == ["hl", "QA-ACME-03", "pass", ""] and hl[4] == want and type(hl[4]) is type(want), (name, hl)
        assert r["exp"]["exit"] == 0 and r["exp"]["first"] == t4[4], (name, r["exp"])
    assert rk["33k-i-none"]["exp"]["findings_exact"] == [L01, L02P, t4[5]], rk["33k-i-none"]["exp"]
    assert rk["33k-i-none"]["act"] == ["qox"] + S + ["audit"]
    assert all(line4_ok(aud(hdr(3, 2, 1, 0), L01, L02P, "QA-ACME-03 pass %s s1 -" % x)) for x in ("false", "False", "0", "null", "None", "x"))
    for bad4 in ("QA-ACME-03 pass - s1 -", "QA-ACME-03 pass  s1 -", "QA-ACME-03 pass s1 -", "QA-ACME-03 pass false s1", "QA-ACME-03 pass false s2 -",
                 "QA-ACME-03 fail false s1 -", "QA-ACME-02 pass false s1 -", "QA-ACME-03 pass false s1 - x", "QA-ACME-03 pass a b s1 -"):
        assert not line4_ok(aud(hdr(3, 2, 1, 0), L01, L02P, bad4)), bad4
    assert not line4_ok(aud(hdr(3, 2, 1, 0), L01, L02P)) and not line4_ok("")
    for r in rows.values():  # every stored obs of 33l-33r carries the facts its own stdout gives
        if r["name"][:3] in ("33l", "33m", "33n", "33o", "33p", "33q", "33r"):
            spec = r["act"][1]
            for o in [g["obs"] for g in r["good"]] + [b["obs"] for b in r["bad"] if not b["mutant"].startswith("auto:")]:  # the named ones
                again = facts33w(o["out"].encode("utf-8"), spec, A33_BYTES if spec.get("same33a") else None)
                assert {k: o["fields"][k] for k in again} == again, (r["name"], o["out"])
    # 33l-33r: each bullet's setup words, its sub-case values (JSON text in the ticks) and its first line
    stem = 'PICK(QA-ACME-01, pass), PICK(QA-ACME-02, pass), then '
    for x in "lmnr":
        assert bul[x].startswith("- 33%s %sHL(QA-ACME-03, pass, \"\", <finding>) " % (x, stem)), bul[x]
    for x in "opq":
        assert bul[x].startswith("- 33%s %sPICK(QA-ACME-03, %s) with " % (x, stem, "fail" if x == "q" else "pass")), bul[x]
    assert "`--session <value>`" in bul["o"] and "`--note`" in bul["p"] and "`--note`" in bul["q"]

    def vals(x):  # the sub-case values the bullet writes as JSON text (a tick that parses to a string or an array)
        out = []
        for t in tk[x]:
            try:
                v = json.loads(t)
            except ValueError:
                continue
            if isinstance(v, (str, list)) and t.startswith(('"', "[")):
                out.append(v)
        return out

    def held(name):
        d = json.loads(_mt_of(_row(33, name)["setup"]).decode("utf-8").split("\n")[-2])
        return d

    for x, key, names in (("l", "finding", ("33l-i-two-spaces", "33l-ii-tab")),
                          ("m", "finding", ("33m-i-inner-space", "33m-ii-trailing-space", "33m-iii-array")),
                          ("n", "finding", ("33n-i-lf", "33n-ii-cr", "33n-iii-u2028")),
                          ("o", "session", ("33o-i-inner-space", "33o-ii-lf", "33o-iii-u2028", "33o-iv-two-spaces")),
                          ("p", "note", ("33p-i-two-spaces", "33p-ii-tab", "33p-iii-lf")),
                          ("q", "note", ("33q-i-lf", "33q-ii-cr", "33q-iii-u2028")),
                          ("r", "finding", ("33r-dash",))):
        got = [held(n)[key] for n in names]
        want = vals(x)
        assert want[:len(got)] == got and all(type(a) is type(b) for a, b in zip(want, got)), (x, want, got)
    for x, h in (("l", hdr(3, 2, 1, 0)), ("m", hdr(3, 2, 1, 0)), ("n", hdr(3, 2, 1, 0)), ("o", hdr(3, 3, 0, 0)),
                 ("q", hdr(3, 2, 0, 1)), ("r", hdr(3, 2, 1, 0))):
        assert "`%s`" % h in bul[x], (x, h)
        assert all(r["exp"]["first"] == h for n, r in rows.items() if n[:3] == "33" + x), x
    assert "`QA-ACME-03 pass - s1 -`" in bul["p"] and "equals 33a's byte for byte" in bul["p"]
    assert "stdout exactly 4 lines" in bul["l"] and "exactly 4 pieces under `str.splitlines()`" in bul["n"]
    assert "(`line.split(\" \", 4)`)" in bul["l"]
    for x, n in (("l", 2), ("m", 3), ("n", 3), ("o", 4), ("p", 3), ("q", 3), ("r", 1)):
        assert len([r for r in rows if r[:3] == "33" + x]) == n, x
    # facts33w on literal stdouts: the good ones and the raw ones the claims name
    sp0 = {"ans": "pass", "f3": ["field", []], "f4": ["exact", "s1"], "f5": ["exact", "-"]}
    ok = lambda t, sp=sp0: facts33w(t.encode("utf-8"), sp)
    good = aud(hdr(3, 2, 1, 0), L01, L02P, "QA-ACME-03 pass %20%20 s1 -")
    assert all(ok(good)[k] for k in FACT33), ok(good)
    for raw in ("QA-ACME-03 pass    s1 -", "QA-ACME-03 pass \t s1 -", "QA-ACME-03 pass - s1 -", "QA-ACME-03 pass false_positive s1 -",
                "QA-ACME-03 pass a\rb s1 -", "QA-ACME-03 pass a\u2028b s1 -", "QA-ACME-03 pass a\nb s1 -"):
        t = aud(hdr(3, 2, 1, 0), L01, L02P, raw)
        assert not all(ok(t)[k] for k in FACT33), raw
    assert not ok(aud(hdr(3, 2, 1, 0), L01, L02P, "QA-ACME-03 pass x\ry s1 -"))["four_pieces"]
    assert not ok(aud(hdr(3, 2, 1, 0), L01, L02P, "QA-ACME-03 pass x\u2028y s1 -"))["four_pieces"]
    assert ok(aud(hdr(3, 2, 1, 0), L01, L02P, "QA-ACME-03 pass x\ty s1 -"))["four_pieces"] is True  # a tab splits no line
    assert not ok(aud(hdr(3, 3, 0, 0), L01, L02P, "QA-ACME-03 pass x s1 -"))["counts_from_lines"]  # counts moved off the lines
    assert not ok(aud(hdr(3, 2, 1, 0), L01, L02P, "QA-ACME-03 pass - s1 -"))["counts_from_lines"]
    assert ok(good)["counts_from_lines"] and not ok(good.replace("fail=1", "fail=0"))["counts_from_lines"]
    spq = {"ans": "fail", "f3": ["exact", "false_positive"], "f4": ["exact", "s1"], "f5": ["words", ["wrong", "count"]]}
    fq = aud(hdr(3, 2, 0, 1), L01, L02P, "QA-ACME-03 fail false_positive s1 wrong%0Acount")
    assert all(facts33w(fq.encode("utf-8"), spq)[k] for k in FACT33)
    for raw in ("QA-ACME-03 fail false_positive s1 wrong", "QA-ACME-03 fail false_positive s1 wrong\rcount",
                "QA-ACME-03 fail false_positive s1 wrong\ncount", "QA-ACME-03 fail \"false_positive\" s1 wrong count"):
        assert not all(facts33w(aud(hdr(3, 2, 0, 1), L01, L02P, raw).encode("utf-8"), spq)[k] for k in FACT33), raw
    spo = {"ans": "pass", "f3": ["exact", "-"], "f4": ["any"], "f5": ["exact", "-"]}
    assert all(facts33w(aud(hdr(3, 3, 0, 0), L01, L02P, "QA-ACME-03 pass - - -").encode("utf-8"), spo)[k] for k in FACT33)
    assert not facts33w(aud(hdr(3, 3, 0, 0), L01, L02P, "QA-ACME-03 pass -    -").encode("utf-8"), spo)["five_clean_fields"]
    spp = {"ans": "pass", "f3": ["exact", "-"], "f4": ["exact", "s1"], "f5": ["exact", "-"], "same33a": True}
    a33 = aud(hdr(3, 3, 0, 0), L01, L02P, L03).encode("utf-8")
    assert facts33w(a33, spp, a33)["same_as_33a"] is True and facts33w(a33 + b" ", spp, a33)["same_as_33a"] is False
    assert facts33w(aud(hdr(3, 3, 0, 0), L01, L02P, "QA-ACME-03 pass - s1 ").encode("utf-8"), spp, a33)["fifth_field_ok"] is False
    # 33g: the five edits, each with its `bad_line` lines, from the doc's own words
    parts = re.split(r"; (?=\((?:ii|iii|iv|v)\) )", bul["g"])
    assert len(parts) == 5 and parts[0].startswith("- 33g P3, then (i) ") and all("exit 1" in x for x in parts), parts
    ti, tii, tiii, tiv, tv = (_ticks(x) for x in parts)
    k1, k2, k3, k4 = (int(re.search(pat, x).group(1)) for pat, x in ((r"line (\d+)'s", parts[0]),
                                                                      (r"appended as line (\d+)", parts[1]),
                                                                      (r"line (\d+) with", parts[2]),
                                                                      (r"appended as line (\d+)", parts[4])))
    assert len(ti) == 3 and len(tii) == 2 and len(tiii) == 3 and tiii[1] == "{" and "after its `{`" in parts[2]
    assert "(i) and (ii) at once" in parts[3] and "both `bad_line %d` and `bad_line %d`" % (k1, k2) in parts[3]
    assert len(tv) == 2 and tv[0] == "[1]", tv
    op_i, op_ii, op_iii, op_v = ["replace", k1, ti[0], ti[1]], ["append", tii[0]], ["brace", k3, tiii[0]], ["append", tv[0]]
    for name, ops, shown in (("33g-i-answer-ok", [op_i], ["bad_line %d" % k1]),
                             ("33g-ii-not-json", [op_ii], ["bad_line %d" % k2]),
                             ("33g-iii-two-answers", [op_iii], ["bad_line %d" % k3]),
                             ("33g-iv-both", [op_i, op_ii], ["bad_line %d" % k1, "bad_line %d" % k2]),
                             ("33g-v-array", [op_v], ["bad_line %d" % k4])):
        r = _row(33, name)
        assert r["setup"] == [["g1"], ["p3"], ["mtedit", ops]], (name, r["setup"])
        assert r["exp"]["exit"] == 1 and r["exp"]["fields"]["bad_lines"] == shown, (name, r["exp"])
    assert [ti[2], tii[1], tiii[2]] == ["bad_line %d" % k for k in (k1, k2, k3)] and tiv == ["bad_line %d" % k1, "bad_line %d" % k2]
    assert tv[1] == "bad_line %d" % k4, tv
    # 33h: every row pins the no-write snapshot and MT's sha256 (and, beside them, its mtime and the ledger's ops)
    assert "every row: QO's no-write snapshot unchanged and MT's sha256 unchanged" in bul["h"], bul["h"]
    for r in rows.values():
        assert r["exp"]["unchanged"] is True, r["name"]  # QO's no-write snapshot
        for key in ("mt_sha_unchanged", "mt_mtime_unchanged", "ledger_ops_unchanged"):  # MT's sha256, then two lane extras
            assert r["exp"]["fields"].get(key) is True, (r["name"], key, r["exp"]["fields"])
    # 33i: the files moved out, and the second audit equals the first (33b's)
    assert tk["i"] == [LG_REL, ".truth/ledger.db"], tk["i"]
    assert "BJ, RJ, EJ, RUN(1), CFG, `%s` and `%s` moved out of REPO → stdout byte-equal to 33b's, exit 0." % tuple(tk["i"]) in bul["i"]
    ri = _row(33, "33i-moved-out")
    assert ri["act"] == ["a33i"] and ri["exp"]["exit"] == 0, ri
    assert (ri["exp"]["first"], ri["exp"]["findings_exact"]) == (rb["exp"]["first"], rb["exp"]["findings_exact"])
    assert ri["exp"]["fields"]["same_as_33b"] is True and ri["exp"]["fields"]["first_exit_0"] is True
    src = inspect.getsource(st_moveout)
    assert all(tok in src for tok in ("w.BJ", "w.RJ", "w.EJ", "w.CFG", "LG_REL", tk["i"][1], RUN1)), src
    assert not re.search(r"\bw\.(MT|CF)\b|MT_REL", src), src  # "audit reads only MT and CF": 33i leaves those two in REPO


def test_claim_32_rows_pin_the_docs_prints_line_bytes_counts_note_cases_driver_version_and_ledger_words():
    """@claim C-STAGE-32
    the Predicate's key list equals the line oracle's; every row of 32 runs one PICK of the doc's table, expects exit 0,
    no file but MT changed and the ledger's op counts unchanged (32f), the exact `recorded <id> pass` line for a pass
    or that id's `recorded <id> false_positive` first line and its evidence for a fail, and the exact line bytes
    unless the note holds a non-ASCII word (which only round-trips); each Check bullet's literals sit in the rows of
    that letter at the place the bullet gives them: the staging words of 32a, the evidence and the forbidden words of
    32b, the line counts of 32c, the three notes of 32d, the stray byte and the two driver_version prefixes of 32e."""
    pred = _doc_para(32, "Predicate")
    m = re.search(r"The line holds exactly the keys (.+?): the argv's words for ", pred)
    assert m, pred
    keys = re.split(r", | and ", m.group(1))
    assert len(keys) == 10 and keys == sorted(keys) == sorted(want_dict(pick())), keys
    for words in ("A record that passes every test of C-STAGE-31 appends exactly one line to MT, creating MT on first use",
                  'driver_version = BJ\'s; finding = `false_positive` for a `fail`, else ""',
                  'For an ASCII-only line its bytes equal `json.dumps(d, sort_keys=True, separators=(",",":"))` plus LF',
                  "a non-ASCII note only round-trips",
                  "A `pass` prints exactly `recorded <id> pass` plus LF and no staging value.",
                  "A `fail` prints first `recorded <id> false_positive`, then that id's evidence paths from RJ and its "
                  "observed values, and nothing of another check.",
                  "The run adds no ledger record of any op."):
        assert words in pred, words
    formal = _doc_para(32, "Formal")  # the same formula in the Formal paragraph, and the lane's oracle wears it
    assert 'ASCII d ⇒ line = json.dumps(d, sort_keys=True, separators=(",",":")) + LF; ' in formal, formal
    assert "bytes(MT_after) = bytes(MT_before) + line;" in formal and "count_op unchanged" in formal, formal
    assert "".join('json.dumps(want_dict(argv, dv), sort_keys=True, separators=(",", ":"))'.split()) in "".join(
        inspect.getsource(want_line).split())
    rows = {r["name"]: r for r in SCEN[_claim(32)]["rows"]}
    bul = {x: _doc_bullet(32, x) for x in "abcdef"}
    tk = {x: _ticks(b) for x, b in bul.items()}
    paid = {"QA-ACME-02": "Paid"}  # the one observed value the doc's 32b names, for the one fail it runs
    for r in rows.values():  # every row, by the Predicate's rules
        kv = _kv(r["act"])
        cid, note, e, fl = kv["--id"], kv.get("--note", ""), r["exp"], r["exp"]["fields"]
        assert (e.get("exit"), e.get("unchanged"), fl.get("ledger_ops_unchanged")) == (0, True, True), r["name"]
        if kv["--answer"] == "pass":
            assert e.get("stdout") == "recorded %s pass\n" % cid and not {"first", "contains"} & set(e), r["name"]
        else:
            assert kv["--answer"] == "fail" and e.get("first") == "recorded %s false_positive" % cid, r["name"]
            assert "stdout" not in e and e.get("contains") == [RUN1 + "/%s.png" % cid, RUN1 + "/%s.txt" % cid, paid[cid]], r["name"]
        if note.isascii():
            assert fl.get("appended_exact") is True, r["name"]
        else:
            assert "appended_exact" not in fl and fl.get("appended_roundtrip") is True, (r["name"], fl)
    g1p = [["g1"], ["prep"]]
    # 32a
    ra, ta = rows["32a-pass"], tk["a"]
    kva = _kv(ra["act"])
    assert len(ta) == 5 and bul["a"].startswith("- 32a PICK(%s, %s) → exit 0; stdout exactly `%s` plus LF; neither stream holds "
                                                "`%s`, `%s` or `%s`; MT = exactly `{" % (kva["--id"], kva["--answer"], *ta[:4])), bul["a"]
    assert ra["act"] == ["rec"] + pick() and ra["setup"] == g1p and ta[0] == "recorded %s pass" % kva["--id"]
    assert tuple(ta[1:4]) == STAGING_WORDS and ra["exp"].get("stdout") == ta[0] + "\n"
    fla = ra["exp"]["fields"]
    assert (fla.get("no_staging_words"), fla.get("before_lines"), fla.get("mt_lines")) == (True, 0, 1), fla  # MT = the one line plus LF
    # 32b
    rb, tb = rows["32b-fail"], tk["b"]
    kvb = _kv(rb["act"])
    assert len(tb) == 11 and bul["b"].startswith("- 32b FP's PICK(%s, %s) call → exit 0; stdout's first line exactly `%s`; "
                                                 % (kvb["--id"], kvb["--answer"], tb[0])), bul["b"]
    assert "stdout holds `%s`, `%s` and `%s`, and no `%s`, no `%s` and no `%s`; " % tuple(tb[1:7]) in bul["b"], bul["b"]
    assert "MT's line 2 = the formula with answer `%s`, CH(%s), finding `%s`, id `%s` and note `%s`." % (
        tb[7], tb[9], tb[8], tb[9], tb[10]) in bul["b"], bul["b"]
    assert tb[7:] == ["fail", "false_positive", kvb["--id"], kvb["--note"]], tb
    assert rb["act"] == ["rec"] + pickn(int(tb[9][-1]), tb[7], note=tb[10]), rb["act"]
    assert rb["setup"] == FP_SETUP[:3] and FP_SETUP[3] == ["pick", tb[9], tb[7], tb[10]], (rb["setup"], FP_SETUP)
    assert (rb["exp"].get("first"), rb["exp"].get("contains")) == (tb[0], tb[1:4]), rb["exp"]
    assert tb[4:6] == [i + "." for i in IDS if i != tb[9]] and tb[6] == STAGING_WORDS[2], tb  # what other_checks_absent reads
    k2 = int(re.search(r"MT's line (\d+) = the formula", bul["b"]).group(1))
    flb = rb["exp"]["fields"]
    assert (flb.get("before_lines"), flb.get("mt_lines"), flb.get("other_checks_absent")) == (k2 - 1, k2, True), flb
    # 32c
    rc = rows["32c-after-fp"]
    m = re.fullmatch(r"- 32c after FP, MT holds (\d+) lines and its first line equals 32a's bytes; one more "
                     r"PICK\((QA-ACME-0\d), (pass|fail)\) → (\d+) lines, the first (\d+) byte for byte unchanged\.", bul["c"])
    assert m, bul["c"]
    before, cid, answer, after, kept = m.groups()
    assert int(kept) == int(before) and int(after) == int(before) + 1 and not tk["c"], bul["c"]
    assert rc["setup"] == FP_SETUP and rc["act"] == ["rec"] + pickn(int(cid[-1]), answer), (rc["setup"], rc["act"])
    assert len([st for st in FP_SETUP if st[0] == "pick"]) == int(before)  # FP's three PICKs put three lines in MT
    flc = rc["exp"]["fields"]
    assert (flc.get("before_lines"), flc.get("mt_lines"), flc.get("first_is_32a"), flc.get("mt_prefix_kept")) == (
        int(before), int(after), True, True), flc
    # 32d
    td = tk["d"]
    assert len(td) == 10 and bul["d"].rstrip() == ("- 32d PICK(QA-ACME-01, pass) with `%s` → the line holds `%s`; with `%s` → `%s` of the line "
                                                  "gives that note back; a pass with `%s` stores `%s` and prints exactly `%s`; with `%s` → the line "
                                                  "holds `%s`, not `%s`; with a note holding an LF → the line is still one MT line, equal to the formula's bytes."
                                                  % tuple(td)), bul["d"]
    quote, utf = (td[i][len("--note '"):-1] for i in (0, 2))
    fine = td[5]
    assert td[0] == "--note '%s'" % quote and td[2] == "--note '%s'" % utf and td[4] == "--note " + fine, td
    assert td[1].encode("utf-8") == QUOTE_ESCAPE and td[3] == "json.loads" and "json.loads(" in inspect.getsource(rec_fields)
    assert td[6] == "recorded QA-ACME-01 pass" and not utf.isascii() and quote.isascii() and fine.isascii()
    assert td[7] == "--session s2" and td[8] == '"session":"s2"' and td[9] == '"s1"', td
    for name, words in (("32d-quote", quote), ("32d-utf8", utf), ("32d-fine", fine)):
        r = rows[name]
        assert r["act"] == ["rec"] + pick(note=words) and r["setup"] == g1p, (name, r["act"], r["setup"])
        assert r["exp"].get("stdout") == td[6] + "\n", name
    assert (rows["32d-quote"]["exp"]["fields"].get("has_quote_escape"), rows["32d-quote"]["exp"]["fields"].get("appended_roundtrip")) == (True, True)
    assert rows["32d-utf8"]["exp"]["fields"].get("appended_roundtrip") is True
    sess, newl = rows["32d-session"], rows["32d-newline"]  # lane extras: the line holds the argv's session and a note that holds an LF
    assert sess["act"] == ["rec"] + pick(session="s2") and sess["setup"] == g1p and _kv(sess["act"])["--session"] != "s1"
    assert newl["act"] == ["rec"] + pick(note="line one\nline two") and newl["setup"] == g1p
    assert newl["exp"]["fields"].get("mt_lines") == 1  # json.dumps escapes the LF, so the line stays one line
    # 32e
    te, re_ = tk["e"], rows["32e-bang"]
    assert len(te) == 4 and bul["e"].startswith("- 32e `%s` appended to fake.md before G1 (DV `%s`), PREP, then fake.md restored, then "
                                                "PICK(QA-ACME-01, pass) → the line's driver_version holds the `%s` value (BJ's), not `%s`."
                                                % (te[0], te[1], te[2], te[3])), bul["e"]
    assert te[1] == K.PIN["DV_BANG"] and K.PIN["DV_BANG"].startswith(te[2].rstrip("…")) and K.PIN["DV"].startswith(te[3].rstrip("…"))
    assert te[2] != te[3] and not K.PIN["DV_BANG"].startswith(te[3].rstrip("…")), te
    assert re_["world"] == {"bang": True} and re_["setup"] == g1p + [["restore_fake"]] and re_["act"] == ["recb"] + pick(), re_
    assert 'dv=K.PIN["DV_BANG"]' in inspect.getsource(act_recb)
    assert re_["exp"]["fields"].get("appended_exact") is True
    # 32f: the generic loop pinned the ledger counts and the no-write snapshot of every row; the lane's extra fail row
    assert "every row: the ledger's count of each op unchanged across the call; no file but MT changes." in bul["f"], bul["f"]
    rf = rows["32f-first-fail"]
    flf = rf["exp"]["fields"]
    assert rf["act"] == rb["act"] and rf["setup"] == g1p and (flf.get("before_lines"), flf.get("mt_lines")) == (0, 1), rf


def _spec_doc():
    with open(os.path.join(K.PLUGIN, "docs", "specs", "staging-qa-spec.md"), encoding="utf-8") as fp:
        return fp.read()


def _empty_flag(tick):
    """The doc writes an empty value as `--flag ''`; the argv word is the empty string."""
    flag, quotes = tick.split(" ")
    assert quotes == "''" and flag in ("--check-file", "--config"), tick
    return [flag, ""]


def test_claim_30_rows_pin_the_docs_corpus_argv_exit_2_no_write_the_positive_control_and_the_30z_snapshots(tmp_path):
    """@claim C-STAGE-30
    the Predicate, Scope and Tautology words stand in the doc and the spec's three QO commands hold the flags the
    lane's R carries; each Corpus30 clause rebuilds from its frame and the lane's argv of each row equals the argv
    that clause names (R with its one fault); every refusal row expects exit 2, no `recorded`, no `audit ` line, no
    MT and the unchanged snapshot, and the verdict says NO to each single fault yet accepts a usage message on either
    stream; 30y expects the doc's one line and one MT line and the verdict says NO to a QO that refuses everything;
    the 30z rows and the `unchanged` pins of every 28 row, 29a and every 33 row stand; each mutant's observation
    holds the effect the doc names; st_plant_x writes exactly the two files the slug `../x` reaches."""
    pred, scope, taut = (_doc_para(30, lab) for lab in ("Predicate", "Scope", "Tautology notes"))
    assert ("QO takes `--repo`, `--slug` and one subcommand; `prepare` and `audit` take nothing more, and `record` takes "
            "exactly R-STAGE-24's flags, all required but `--note`.") in pred, pred
    assert ("Every argv in Corpus30 exits 2, prints no `recorded` and no `audit ` line, creates no MT, and leaves QO's "
            "no-write snapshot unchanged. prepare and audit leave the snapshot unchanged on every exit.") in pred, pred
    assert ("Each Corpus30 row runs on a fresh REPO after G1 and PREP, so the same argv without its fault records a "
            "line. R = PICK(QA-ACME-01, pass)'s argv.") in scope, scope
    assert "30y keeps a QO that refuses everything from passing." in taut, taut
    assert "the rows pin only the exit, the absence of `recorded` and the snapshot." in taut, taut
    # the spec's three commands: R carries exactly the flags of `record`, the one optional flag is `--note`
    spec = _spec_doc()
    cmd = _ticks(_doc_line("`qa_owner.py --repo R --slug S record ", spec))[0]
    assert " [" in cmd, "the spec's record command holds no bracketed optional flag: %r" % cmd
    head, opt = cmd.split(" [", 1)
    assert head.startswith("qa_owner.py --repo R --slug S record "), head
    spec_flags = re.findall(r"--[a-z0-9-]+", head.split(" record ", 1)[1])
    assert len(spec_flags) == 7 and sorted(spec_flags) == sorted(_kv(pick())), (spec_flags, sorted(_kv(pick())))
    assert opt == "--note <text>]" and list(_kv(pick(note="x")))[-1] == "--note" and "--note" not in _kv(pick()), opt
    for sub in ("prepare", "audit"):
        line = _doc_line("`qa_owner.py --repo R --slug S %s`" % sub, spec)
        assert _ticks(line)[0] == "qa_owner.py --repo R --slug S %s" % sub, line
    # Corpus30: twelve clauses (30a-30l), each one frame with its backticked words in it
    clauses = _doc_bullet(30, "a").split("; ")
    assert len(clauses) == 12 and clauses[0] == "- 30a no subcommand", clauses
    tk = [_ticks(c) for c in clauses]
    assert [len(t) for t in tk] == [0, 1, 1, 1, 1, 1, 5, 2, 1, 1, 1, 1], tk
    frames = {1: "30b subcommand `%s`", 2: "30c `%s`", 3: "30d R without `%s`", 4: "30e R without `%s`",
              5: "30f R without `%s`",
              6: "30g with `%s` = CHECKS_A and `%s` = P3's MT bytes planted first (the slug `%s` reaches both), `%s`, "
                 "and R with `%s`",
              7: "30h R with `%s` written `%s`", 8: "30i R followed by `%s`", 9: "30j `%s`",
              10: "30k R plus `%s`",
              11: "30l R plus `%s` (the default CF and CFG_A stand in place, so an empty value read as the default "
                  "would record the pick)."}
    for i, frame in frames.items():
        assert clauses[i] == frame % tuple(tk[i]), (clauses[i], frame)
    # the argv each clause names, built from R = PICK(QA-ACME-01, pass)'s argv
    R = pick()

    def cut(flag):
        assert flag in R, "the doc names a flag R does not carry: %r not in %r" % (flag, R)
        at = R.index(flag)
        return R[:at] + R[at + 2:]

    X = tk[6][2]
    want = {"30a": ["qox"] + S,
            "30b": ["qox"] + S + [tk[1][0]],
            "30c": ["qox"] + S + tk[2][0].split(" "),
            "30d": ["qox"] + cut(tk[3][0]),
            "30e": ["qox"] + cut(tk[4][0]),
            "30f": ["qoxr"] + R,
            "30g-audit": ["qox", "--slug", X, "audit"],
            "30g-record": ["qox"] + pick(slug=X),
            "30h": ["qox"] + [tk[7][1] if x == tk[7][0] else x for x in R],
            "30i": ["qox"] + R + tk[8][0].split(" "),
            "30j": ["qox"] + S + tk[9][0].split(" "),
            "30k": ["qox"] + R + _empty_flag(tk[10][0]),
            "30l": ["qox"] + R + _empty_flag(tk[11][0])}
    assert want["30d"] == ["qox"] + pick(drop=(tk[3][0],)) and want["30e"] == ["qox"] + pick(drop=(tk[4][0],))
    assert tk[3][0] == "--session" and tk[4][0] == "--list-sha256" and tk[3][0] in R and tk[4][0] in R, tk
    assert tk[5][0] == "--repo" and "--repo" not in R and "with_repo=False" in inspect.getsource(act_qoxr), tk[5]
    assert tk[6][3] == _cmd("QO", S[:1] + [X, "audit"]).strip("`"), tk[6]
    assert tk[6][4] == "--slug " + X and pick(slug=X)[:2] == tk[6][4].split(" "), tk[6]
    assert K.World.CF.count("acme") == 1 and MT_REL.count("acme") == 1, (K.World.CF, MT_REL)
    assert os.path.normpath(K.World.CF.replace("acme", X)) == tk[6][0], (K.World.CF, tk[6])
    assert os.path.normpath(MT_REL.replace("acme", X)) == tk[6][1], (MT_REL, tk[6])
    flag, typo = tk[7]
    assert flag in R and typo != flag and flag.startswith(typo), tk[7]
    flags = set(_kv(pick(note="x"))) | {"--repo", "--slug"}
    assert [f for f in sorted(flags) if f.startswith(typo)] == [flag], (typo, sorted(flags))  # the one flag it abbreviates
    rep = tk[8][0].split(" ")
    assert rep[0] == flag and rep[1] != _kv(R)[flag] and rep[2:] == ["--note", "x"] and "--note" not in _kv(R), (rep, R)
    rows = {r["name"]: r for r in SCEN[_claim(30)]["rows"]}
    assert sorted(rows) == sorted(list(want) + ["30y", "30z-prepare", "30z-audit"]), sorted(rows)
    g1p = [["g1"], ["prep"]]
    refuse = {"exit": 2, "no_text": "recorded", "unchanged": True,
              "fields": {"mt_present": False, "audit_printed": False, "recorded_printed": False}}
    for name, act in want.items():
        assert rows[name]["act"] == act, (name, rows[name]["act"], act)
        assert rows[name]["setup"] == g1p + ([["plant_x"]] if name.startswith("30g") else []), (name, rows[name]["setup"])
        assert rows[name]["exp"] == refuse, (name, rows[name]["exp"])
    # the verdict says NO to each single fault of a refusal row, and stays open on the usage stream
    hdr_line = hdr(3, 3, 0, 0)

    def v30(exp=None, **kw):
        obs = P.O(kw.pop("rc", 2), kw.pop("out", ""), kw.pop("err", ""), changed=kw.pop("changed", []),
                  fields=kw.pop("fields", F30()))
        assert not kw, kw
        return P.judge_text(exp or refuse, obs)

    tick = _ticks(_doc_bullet(30, "y"))[0] + "\n"
    assert tick == "recorded QA-ACME-01 pass\n", tick
    assert v30() == [], v30()
    usage = "usage: qa_owner.py [-h] --repo REPO --slug SLUG {prepare,record,audit} ...\n"
    assert v30(out=usage) == [] and v30(err=usage + "qa_owner.py: error: unrecognized arguments: --bogus\n") == []
    assert [v30(rc=n) for n in (0, 1, 3)] == [["exit 0 != 2"], ["exit 1 != 2"], ["exit 3 != 2"]]
    assert v30(out=tick) == ["stdout holds 'recorded'"], v30(out=tick)
    assert v30(err=tick, fields=F30(rec=True)) == ["field recorded_printed True != False"]
    assert v30(out=hdr_line + "\n", fields=F30(audit=True)) == ["field audit_printed True != False"]
    assert v30(err=hdr_line + "\n", fields=F30(audit=True)) == ["field audit_printed True != False"]
    got = v30(changed=[["file", MT_KEY]], fields=F30(mt=True))
    assert len(got) == 2 and got[0].startswith("snapshot changed: ") and got[1] == "field mt_present True != False", got
    for kind, key in (("mtime", MT_REL), ("file", "repo/stray"), ("dir", "repo/stray"), ("cwd", "stray")):
        got = v30(changed=[[kind, key]])
        assert len(got) == 1 and got[0].startswith("snapshot changed: "), (kind, got)
    # 30y: the positive control; a QO that refuses everything reads red
    b30y = _doc_bullet(30, "y")
    assert b30y.startswith("- 30y R as given (the positive control) → exit 0, stdout exactly `") and \
        b30y.endswith("` plus LF, MT one line.") and _ticks(b30y) == [tick[:-1]], b30y
    ry = rows["30y"]
    exp_y = {"exit": 0, "stdout": tick, "fields": {"mt_present": True, "mt_lines": 1}}
    assert ry["act"] == ["qox"] + R and ry["setup"] == g1p and ry["exp"] == exp_y, ry
    good_y = ry["good"][0]["obs"]
    assert P.judge_text(exp_y, good_y) == [], P.judge_text(exp_y, good_y)
    nothing = P.O(2, "", usage, changed=[], fields={"mt_present": False, "mt_lines": 0})
    got = P.judge_text(exp_y, nothing)
    assert got[0] == "exit 2 != 0" and len(got) == 4 and got[-2:] == ["field mt_present False != True",
                                                                       "field mt_lines 0 != 1"], got
    assert P.judge_text(exp_y, P.derive(good_y, {"out": tick[:-1]})), "30y: a line with no LF read clean"
    assert P.judge_text(exp_y, P.derive(good_y, {"out": tick * 2})), "30y: a doubled line read clean"
    # 30z: prepare on every 28 row and on 29a, audit on every 33 row, plus the lane's own two rows
    assert _doc_bullet(30, "z") == ("- 30z prepare on every C-STAGE-28 row and on 29a, and audit on every C-STAGE-33 row: "
                                    "QO's no-write snapshot unchanged."), _doc_bullet(30, "z")
    for r in SCEN[_claim(28)]["rows"]:
        assert r["exp"].get("unchanged") is True and r["act"] in (["qox"] + S + ["prepare"], ["p28h"]), (r["name"], r["act"])
    assert _row(29, "29a")["exp"].get("unchanged") is True and _row(29, "29a")["act"] == ["p29", "a"]
    for r in SCEN[_claim(33)]["rows"]:
        assert r["exp"].get("unchanged") is True and (r["act"] in (["qox"] + S + ["audit"], ["a33i"], ["a33k"]) or r["act"][0] == "a33w"), (r["name"], r["act"])
    assert 'S + ["prepare"]' in inspect.getsource(act_p28h) and 'S + ["prepare"]' in inspect.getsource(act_p29)
    assert 'S + ["audit"]' in inspect.getsource(act_a33i) and 'S + ["audit"]' in inspect.getsource(act_a33k) and 'S + ["audit"]' in inspect.getsource(act_a33w)
    z_now = {"mt_sha_unchanged": True, "mt_mtime_unchanged": True, "ledger_ops_unchanged": True}
    zp, za = rows["30z-prepare"], rows["30z-audit"]
    assert zp["act"] == ["qox"] + S + ["prepare"] and zp["setup"] == g1p + [["pick", "QA-ACME-01", "pass"]], zp
    assert za["act"] == ["qox"] + S + ["audit"] and za["setup"] == [["g1"], ["p3"]], za
    assert zp["exp"] == za["exp"] == {"exit": 0, "unchanged": True, "fields": z_now}, (zp["exp"], za["exp"])
    # the effect each mutant names, and the verdict's answer to it

    def non_auto(name):
        return {b["mutant"]: b["obs"] for b in rows[name]["bad"] if not b["mutant"].startswith("auto:")}

    extras = {"30g-audit": {"slug_joined_unchecked"}, "30g-record": {"slug_joined_unchecked"},
              "30h": {"allow_abbrev_left_on"}, "30i": {"repeated_flag_last_wins", "repeated_flag_first_wins"},
              "30k": {"empty_value_means_default"}, "30l": {"empty_value_means_default"}}
    for name in want:
        muts = non_auto(name)
        assert set(muts) == {"prints_recorded_line", "prints_recorded_on_stderr"} | extras.get(name, set()), (name, sorted(muts))
        pl, pe = muts["prints_recorded_line"], muts["prints_recorded_on_stderr"]
        assert (pl["rc"], pl["out"], pl["err"], pl["changed"], pl["fields"]) == (2, tick, "", [], F30(rec=True)), (name, pl)
        assert (pe["rc"], pe["out"], pe["err"], pe["changed"], pe["fields"]) == (2, "", tick, [], F30(rec=True)), (name, pe)
        assert P.judge_text(refuse, pl) == ["stdout holds 'recorded'", "field recorded_printed True != False"], name
        assert P.judge_text(refuse, pe) == ["field recorded_printed True != False"], name
    p3_first, p3_lines = _doc_audit(_mt_of([["g1"], ["p3"]]))
    sa = non_auto("30g-audit")["slug_joined_unchecked"]
    assert (sa["rc"], sa["out"], sa["err"], sa["changed"], sa["fields"]) == (
        0, aud(p3_first, *p3_lines), "", [], F30(audit=True)), sa
    assert P.judge_text(refuse, sa) == ["exit 0 != 2", "field audit_printed True != False"], P.judge_text(refuse, sa)
    sr = non_auto("30g-record")["slug_joined_unchecked"]
    assert (sr["rc"], sr["out"], sr["err"], sr["changed"], sr["fields"]) == (
        0, tick, "", [["file", "repo/" + tk[6][1]]], F30(rec=True)), sr
    got = P.judge_text(refuse, sr)
    assert len(got) == 4 and got[:2] == ["exit 0 != 2", "stdout holds 'recorded'"] and \
        got[2].startswith("snapshot changed: ") and got[3] == "field recorded_printed True != False", got
    done30 = {"rc": 0, "err": "", "changed": [["file", MT_KEY]], "fields": F30(mt=True, rec=True)}
    for name, mname, out in (("30h", "allow_abbrev_left_on", tick),
                             ("30i", "repeated_flag_last_wins", "recorded QA-ACME-01 false_positive\n"),
                             ("30i", "repeated_flag_first_wins", tick),
                             ("30k", "empty_value_means_default", tick), ("30l", "empty_value_means_default", tick)):
        mo = non_auto(name)[mname]
        assert {k: mo[k] for k in done30} == done30 and mo["out"] == out, (name, mname, mo)
        got = P.judge_text(refuse, mo)
        assert len(got) == 5 and got[:2] == ["exit 0 != 2", "stdout holds 'recorded'"] and \
            got[2].startswith("snapshot changed: ") and got[3:] == ["field mt_present True != False",
                                                                     "field recorded_printed True != False"], (name, got)
    assert set(non_auto("30z-prepare")) == {"prepare_touches_mt"} and set(non_auto("30z-audit")) == {"audit_writes_a_cache"}
    pm = non_auto("30z-prepare")["prepare_touches_mt"]
    assert pm["changed"] == [["mtime", MT_REL]] and pm["fields"] == dict(z_now, mt_mtime_unchanged=False), pm
    got = P.judge_text(zp["exp"], pm)
    assert len(got) == 2 and got[0].startswith("snapshot changed: ") and got[1] == "field mt_mtime_unchanged False != True", got
    am = non_auto("30z-audit")["audit_writes_a_cache"]
    assert am["changed"] == [["file", "repo/.truth/qa/acme/audit.json"]] and am["fields"] == z_now, am
    got = P.judge_text(za["exp"], am)
    assert len(got) == 1 and got[0].startswith("snapshot changed: "), got
    # st_plant_x on a real world: the slug `../x` reaches two files, the planted copies of CHECKS_A and of P3's MT bytes
    w = K.make_world(str(tmp_path / "w"))
    w.lh = LH_T
    before = K.snapshot(w.repo, w.out)
    st_plant_x(w)
    after = K.snapshot(w.repo, w.out)
    for planted in tk[6][:2]:
        assert w.exists(planted), "st_plant_x did not write the file the doc names: %r" % planted
    assert w.read(tk[6][0]) == CHECKS_A.encode("utf-8"), "the planted check file is not CHECKS_A"
    assert w.read(tk[6][1]) == _mt_of([["g1"], ["p3"]]), "the planted MT is not P3's bytes"
    assert sorted(K.snap_diff(before, after)) == sorted([("file", "repo/" + tk[6][0]), ("file", "repo/" + tk[6][1]),
                                                         ("dir", "repo/" + os.path.dirname(tk[6][1]))]), K.snap_diff(before, after)


def _relist(p):
    """A claim-29 list rebuilt by hand from its P: P, then `list_sha256 ` and sha256(P) in lower-case hex, then LF."""
    return p + LIST_LABEL + hashlib.sha256(p.encode("utf-8")).hexdigest() + "\n"


def _flips29(row, mutant):
    """The expected field keys that a stored mutant's observation reads differently from the row's `exp`."""
    obs = next(b["obs"] for b in row["bad"] if b["mutant"] == mutant)
    want = row["exp"]["fields"]
    return {k for k in want if obs["fields"].get(k) != want[k]}


def test_claim_29_rows_pin_the_docs_words_link_forbidden_tokens_and_each_bullets_literals():
    """@claim C-STAGE-29
    the Predicate, Formal, Scope, Violation and Tautology words stand in the doc; its ticks name the list label, the
    link words, the three forbidden words and the four count words the lane's constants hold; the doc's url line
    stands in CFG and its link sentence rebuilds from each CHECKS_A check (the url plus the first `open` step's
    path); each bullet 29a to 29g names the literals the stored row carries (setup, world, paid-in-full value, reword,
    exempt, note, time zones); and each stored mutant flips the fields the doc's clause for it names."""
    pred, formal, scope, viol, taut = (_doc_para(29, lab) for lab in
                                       ("Predicate", "Formal", "Scope", "Violation", "Tautology notes"))
    for sentence in ("After a green staging, PREP exits 0 and prints the list.",
                     "Stdout ends in LF; let s = stdout minus that LF, P = s up to and including its last LF, and L = "
                     "the rest of s. Then L = `list_sha256 ` + sha256(P) in lower-case hex.",
                     "P holds, per check in CF order, one span with its id, its CH, exactly one `https://` link (the "
                     "url plus the path of the check's first `open` step), its plain steps in order, each numbered, "
                     "its expect_text, and its human_only note when not blank; after the last span, every exempt's "
                     "requirement and reason.",
                     "P holds no staging value: no `png`, `observed` or `run-`, no count (`checks=`, `pass=`, "
                     "`fail=`, `blocked=`) and no observed text.",
                     "Its bytes depend on CF and CFG alone."):
        assert sentence in pred, (sentence, pred)
    for piece in ("markers(c) = {id(c), CH(c), expect_text(c)}",
                  "first(c) = the least byte offset in P of any marker of c",
                  "span(c) = P[first(c), first(c′)) for the next check c′ in CF order, else up to the first exempt "
                  "requirement, else to the end of P",
                  "∀ c: every occurrence of a marker of c lies in span(c) ∧ link ∈ span(c) ∧ count(`https://`, "
                  "span(c)) = 1 ∧ ∀ j: the line in span(c) holding plain_j(c) holds the token j before plain_j(c), "
                  "and these lines come in j order."):
        assert piece in formal, (piece, formal)
    assert "PREP after G1 on CHECKS_A unless a row says otherwise." in scope, scope
    bound = re.search(r"A token j = the decimal j bounded by the line start, a space, `(.)`, `(.)` or `(.)`\.", scope)
    assert bound is not None and bound.groups() == (".", ")", ":"), scope
    assert viol == ("**Violation.** Any part of the Predicate false; two runs with the same CF and CFG printing "
                    "different bytes."), viol
    assert "Every expected marker comes from §0.2 and the oracle's hashes, never from QO." in taut, taut
    assert "29d proves the bytes ignore the run, the clock and the row." in taut, taut
    assert "29g tests an insertion, not a label." in taut, taut
    # the ticks of the Predicate and the Formal are the words the lane's constants hold
    pt = _ticks(pred)
    assert len(pt) == 10, pt
    assert pt[0] == LIST_LABEL and pt[1] == "https://" and pt[2] == "open", pt
    assert tuple(pt[3:6]) == FORBIDDEN29 and tuple(pt[6:]) == COUNTS29, (pt, FORBIDDEN29, COUNTS29)
    assert _ticks(formal) == ["https://"] and _ticks(scope) == [".", ")", ":"], (_ticks(formal), _ticks(scope))
    # the url and the link: the doc's CFG line stands in cfg_text, and every CHECKS_A check rebuilds the doc's link
    url_line = _doc_line('url = "')
    assert url_line == 'url = "%s"' % K.STAGE_URL and url_line in K.cfg_text().split("\n"), url_line
    link_line = _doc_line("Prepare's link for every CHECKS_A check = ")
    assert _ticks(link_line) == [K.STAGE_URL + "/orders/1", "open"], link_line
    assert link_line.endswith("(the url plus the first `open` step's path)."), link_line
    cks = K.parse_checks(CHECKS_A)["check"]
    assert [c["id"] for c in cks] == list(IDS), [c["id"] for c in cks]
    for c in cks:
        assert _link(c) == _ticks(link_line)[0], (c["id"], _link(c))
    # the first `open` step names the link, whatever stands before it and after it
    odd = {"steps": [{"do": "read", "target": "T", "as": "t", "at": "/r"}, {"do": "open", "at": "/a"},
                     {"do": "open", "at": "/b"}]}
    assert _link(odd) == K.STAGE_URL + "/a", _link(odd)
    paid = _doc_line("| paid-in-full | ")
    assert _ticks(paid) == [PAID_IN_FULL["QA-ACME-02"]] and PAID_REF in PAID_IN_FULL["QA-ACME-02"], paid
    assert paid.startswith("| paid-in-full | QA-ACME-02's observed and readback read "), paid
    # 29a: G1, PREP; all ten facts true; the no-write snapshot stays unchanged (30z names 29a)
    ra = _row(29, "29a")
    assert _doc_bullet(29, "a") == ("- 29a G1, PREP → exit 0; the span rules hold for QA-ACME-01, 02 and 03 with "
                                    "§0.2's words and link; L's hash matches P."), _doc_bullet(29, "a")
    assert ra["setup"] == [["g1"]] and ra["act"] == ["p29", "a"] and "world" not in ra, ra
    assert ra["exp"] == {"exit": 0, "unchanged": True, "fields": {k: True for k in FACT_KEYS}}, ra["exp"]
    assert "prepare on every C-STAGE-28 row and on 29a" in _doc_bullet(30, "z"), _doc_bullet(30, "z")
    # 29b: the doc's grep pattern names the three forbidden words; the row pins exactly the two facts that read them
    rb = _row(29, "29b")
    grep = "grep -c -E '" + "|".join(FORBIDDEN29) + "'"
    assert _doc_bullet(29, "b") == ("- 29b `%s` on stdout prints 0; stdout holds none of `%s`, `%s`, `%s`, `%s`."
                                    % ((grep,) + COUNTS29)), _doc_bullet(29, "b")
    assert rb["setup"] == [["g1"]] and rb["act"] == ["p29", "b"] and "world" not in rb, rb
    assert rb["exp"] == {"exit": 0, "fields": {"no_png_observed_run": True, "no_count_tokens": True}}, rb["exp"]
    # 29c: the paid-in-full mode and the value no list may hold
    rc = _row(29, "29c")
    assert rc["setup"] == [["build"], ["driver", "paid-in-full"], ["gsx", "pass"]] and rc["act"] == ["p29", "c"], rc
    assert "world" not in rc, rc
    assert _doc_bullet(29, "c") == ("- 29c G1 with the fake driver in mode %s (GS still passes) → PREP's stdout "
                                    "holds no `%s` and matches 29a's byte for byte." % (rc["setup"][1][1], PAID_REF))
    assert rc["exp"] == {"exit": 0, "fields": dict({k: True for k in FACT_KEYS}, no_zqxj7=True, same_as_29a=True)}
    # 29d: two PREP calls, two time zones, a second driver run and GS; the doc's zones stand in the bullet in order
    rd = _row(29, "29d")
    bd = _doc_bullet(29, "d")
    assert bd == ("- 29d stdout byte-equal across two PREP calls, across TZ=UTC and TZ=Pacific/Auckland, and after a "
                  "second fake driver all-ran and GS (the latest row then covers RUN(2))."), bd
    assert re.findall(r"TZ=([A-Za-z_]+(?:/[A-Za-z_]+)?)", bd) == ["UTC", "Pacific/Auckland"], bd
    assert rd["setup"] == [["g1"]] and rd["act"] == ["p29d"] and "world" not in rd, rd
    assert rd["exp"] == {"exit": 0, "fields": {"all_exit_0": True, "twice_equal": True, "tz_equal": True,
                                               "rerun_green": True, "after_rerun_equal": True}}, rd["exp"]
    # 29e: the reword names CH(QA-ACME-02), the new text and the old text; its hash recomputes from the reworded CF
    re_ = _row(29, "29e")
    assert _doc_bullet(29, "e") == ("- 29e the reword, then B1, the fake driver all-ran and GS → span(QA-ACME-02) holds "
                                    "`%s` and `%s` and no `%s`; L's hash matches the new P and differs from 29a's."
                                    % (K.PIN["CH2_REWORD"], REWORD[0][2], REWORD[0][1])), _doc_bullet(29, "e")
    assert K.ch_map(P.apply_ops(CHECKS_A, REWORD))["QA-ACME-02"] == K.PIN["CH2_REWORD"], "CH of the reworded check"
    assert K.ch_map(CHECKS_A)["QA-ACME-02"] != K.PIN["CH2_REWORD"] and REWORD[0][0] == "replace", REWORD
    assert re_["setup"] == [["cf", REWORD], ["g1"]] and re_["act"] == ["p29", "e"] and "world" not in re_, re_
    assert re_["exp"] == {"exit": 0, "fields": dict({k: True for k in FACT_KEYS}, span02_has_new_hash=True,
                                                    span02_has_new_text=True, old_text_absent=True,
                                                    l_differs_from_29a=True)}, re_["exp"]
    # 29f: CF minus QA-ACME-03 plus one exempt; the exempt's two words stand after the last span
    rf = _row(29, "29f")
    tk = _ticks(_doc_bullet(29, "f"))
    assert len(tk) == 5 and tk[0] == "[[exempt]]" and tk[3:] == ["R-ACME-03", "Counted by the Demo phase."], tk
    assert _doc_bullet(29, "f") == ("- 29f CF minus QA-ACME-03 plus `%s` with `%s` and `%s`, then G1 → two spans, then "
                                    "`%s` and `%s` after span(QA-ACME-02)'s last marker and before L." % tuple(tk))
    assert EXEMPT_TEXT == "\n" + "\n".join(tk[:3]) + "\n", EXEMPT_TEXT
    ex = K.parse_checks(EXEMPT_CF)
    assert [c["id"] for c in ex["check"]] == list(IDS[:2]) and ex["check"] == cks[:2], ex["check"]
    assert ex["exempt"] == [{"requirement": tk[3], "reason": tk[4]}], ex["exempt"]
    assert rf["setup"] == [["g1"]] and rf["act"] == ["p29", "f"] and rf.get("world") == {"checks": EXEMPT_CF}, rf
    assert rf["exp"] == {"exit": 0, "fields": dict({k: True for k in FACT_KEYS}, no_third_span=True)}, rf["exp"]
    # 29g: QA-ACME-03's human_only holds the note; the two other checks keep a blank note
    rg = _row(29, "29g")
    tk = _ticks(_doc_bullet(29, "g"))
    assert len(tk) == 1 and tk[0] == 'human_only = "%s"' % HUMAN_NOTE, tk
    assert _doc_bullet(29, "g") == ("- 29g QA-ACME-03's `%s`, then G1 → in that stdout, replace the new FH and the new "
                                    "CH(QA-ACME-03) by their CHECKS_A values wherever they appear, and drop L; the "
                                    "result's line list equals 29a's (without L) plus one contiguous run of inserted "
                                    "lines that sits inside span(QA-ACME-03) and holds the note." % tk[0])
    assert HUMAN_ONLY == [["replace", 'human_only = ""', tk[0], "QA-ACME-03"]], HUMAN_ONLY
    noted = K.parse_checks(P.apply_ops(CHECKS_A, HUMAN_ONLY))["check"]
    assert [(c["id"], c["human_only"]) for c in noted] == [("QA-ACME-01", ""), ("QA-ACME-02", ""),
                                                           ("QA-ACME-03", HUMAN_NOTE)], noted
    assert rg["setup"] == [["cf", HUMAN_ONLY], ["g1"]] and rg["act"] == ["p29", "g"] and "world" not in rg, rg
    assert rg["exp"] == {"exit": 0, "fields": dict({k: True for k in FACT_KEYS}, diff_ok=True)}, rg["exp"]
    # every row expects exit 0; each stored mutant flips the fields the doc's clause for it names, no more
    for n in "abcdefg":
        assert _row(29, "29" + n)["exp"]["exit"] == 0, n
    rest = set(FACT_KEYS) - {"ends_lf", "l_ok", "no_png_observed_run", "no_count_tokens"}
    assert _flips29(ra, "hash_over_p_plus_label") == {"l_ok"}
    assert _flips29(ra, "p_without_final_lf") == {"l_ok"}
    assert _flips29(ra, "steps_unnumbered") == {"steps_numbered"}
    assert _flips29(rb, "png_path_printed") == {"no_png_observed_run"}
    assert _flips29(rb, "counts_printed") == {"no_count_tokens"}
    assert _flips29(rc, "observed_value_in_block") == {"no_png_observed_run", "no_zqxj7", "same_as_29a"}
    assert _flips29(rd, "run_header_line") == {"after_rerun_equal"}
    assert _flips29(re_, "list_ignores_the_reword") == rest | {"span02_has_new_hash", "span02_has_new_text",
                                                               "old_text_absent", "l_differs_from_29a"}
    assert _flips29(rf, "exempts_left_out") == {"exempts_ok"}
    assert _flips29(rg, "empty_human_only_line") == {"diff_ok"}
    assert sorted(m for r in SCEN[_claim(29)]["rows"] for m in (b["mutant"] for b in r["bad"]
                                                                 if not b["mutant"].startswith("auto:"))) == sorted(
        SCEN[_claim(29)]["mutants"]), "a stored mutant sits in no row, or twice"
    # each stored mutant prints the defect the doc names (a flipped field alone proves nothing about the text)
    def said(row, mutant):
        return next(b["obs"] for b in row["bad"] if b["mutant"] == mutant)["out"]

    out = said(ra, "hash_over_p_plus_label")
    p_, l_, _ = layout(out, CHECKS_A)
    assert l_ == LIST_LABEL + hashlib.sha256((p_ + LIST_LABEL).encode("utf-8")).hexdigest() and l_ != LIST_LABEL + K.sha(p_), l_
    out = said(ra, "p_without_final_lf")
    p_, l_, _ = layout(out, CHECKS_A)
    assert l_ == LIST_LABEL + hashlib.sha256(p_[:-1].encode("utf-8")).hexdigest() and l_ != LIST_LABEL + K.sha(p_), l_
    out = said(ra, "steps_unnumbered")
    for c in cks:
        for j, text in enumerate(c["plain"], 1):
            assert "\n  %s\n" % text in out and "%d. %s" % (j, text) not in out, (c["id"], j, text)
    out = said(rb, "png_path_printed")
    assert out.endswith(".png\n") and "run-" in out.rsplit("\n", 2)[-2], out
    out = said(rb, "counts_printed")
    assert out.startswith("checks=3 pass=3 fail=0 blocked=0\n"), out
    out = said(rc, "observed_value_in_block")
    for c in cks:
        assert "\n  observed: %s\n" % PAID_IN_FULL[c["id"]] in out, (c["id"], out)
    assert said(rd, "run_header_line").startswith("run=1\n"), said(rd, "run_header_line")
    assert said(re_, "list_ignores_the_reword") == model29(CHECKS_A), "the stale list must be 29a's own list"
    out = said(rf, "exempts_left_out")
    assert "exempt " not in out and "R-ACME-03" not in out and HUMAN_NOTE not in out, out
    out = said(rg, "empty_human_only_line")
    assert out.count("\n  human_only:\n") == 2 and ("\n  note: " + HUMAN_NOTE + "\n") in out, out


def _blocks29(chs, note=None, expect02="The status says Paid."):
    """The three CHECKS_A blocks of a list as literal lines in the claims doc's 0.2 words: the id and its CH, the numbered
    plain steps, the link, the expect text; `note` closes the block of QA-ACME-03 with its human_only note."""
    link = K.STAGE_URL + "/orders/1"
    bl = [
        ["QA-ACME-01 " + chs["QA-ACME-01"], "  1. Open order 1.", "  2. Read the order total.", "  open " + link,
         "  expect: The total reads 120.00."],
        ["QA-ACME-02 " + chs["QA-ACME-02"], "  1. Open order 1.", "  2. Read the status.", "  open " + link,
         "  expect: " + expect02],
        ["QA-ACME-03 " + chs["QA-ACME-03"], "  1. Open order 1.", "  2. Click Items.", "  3. Count the items.",
         "  open " + link, "  expect: The order holds 3 items."],
    ]
    if note:
        bl[2].append("  note: " + note)
    return bl


def _text29(bl, head=(), tail=()):
    """P as bytes of text: a header, the block lines, a tail, each line closed by one LF."""
    return "".join(x + "\n" for x in list(head) + [ln for b in bl for ln in b] + list(tail))


def _false29(out, cf_text):
    """The fact keys one stdout reads False for, sorted."""
    return sorted(k for k, v in facts29(out, cf_text).items() if not v)


def _grep_hits(argv, text):
    """The number the doc's own `grep -c -E` prints for `text` on stdin; a grep that cannot run fails the test."""
    exe = shutil.which(argv[0])
    assert exe, "no %r on this machine: the doc's 29b command cannot run" % argv[0]
    r = K.run_cmd([exe] + argv[1:], os.getcwd(), dict(os.environ, LC_ALL="C"), stdin=text.encode("utf-8"))
    assert r.rc in (0, 1) and r.err == "", (argv, r.rc, r.err)
    return int(r.out.strip())


def test_claim_29_the_list_reading_flags_each_defect_and_keeps_the_free_layout_green():
    """@claim C-STAGE-29
    the lane's reading of one stdout (`layout`, `facts29`, `_has_token`) says yes to the list the Predicate describes
    and no to each defect it names: a list without its final LF, with a wrong, upper-case or label-less hash, with a
    block that lost a marker or two blocks swapped, with a second, missing or wrong link, with unnumbered, misnumbered
    or reversed steps, with a staging word or a count word; it keeps the layout the claim leaves free green (every
    bound token, two steps on one line, a header, other labels, blank lines, a marker repeated in its own span); its
    answer for the three staging words agrees with the doc's own `grep -c -E` run on each sample."""
    chs = {"QA-ACME-01": K.PIN["CH1"], "QA-ACME-02": K.PIN["CH2"], "QA-ACME-03": K.PIN["CH3"]}
    link = K.STAGE_URL + "/orders/1"
    blocks = _blocks29(chs)
    good_p = _text29(blocks)
    digest = hashlib.sha256(good_p.encode("utf-8")).hexdigest()
    good = good_p + LIST_LABEL + digest + "\n"
    assert good == _relist(good_p) == model29(CHECKS_A), "the hand-built list is not the model's list"
    assert _false29(good, CHECKS_A) == [], _false29(good, CHECKS_A)
    # P, L and the span of each check read from the literal blocks (null oracle)
    p, l, spans = layout(good, CHECKS_A)
    sizes = [sum(len(x) + 1 for x in b) for b in blocks]
    assert p == good_p and l == LIST_LABEL + digest and p + l + "\n" == good, (p, l)
    assert spans == {IDS[0]: (0, sizes[0]), IDS[1]: (sizes[0], sizes[0] + sizes[1]),
                     IDS[2]: (sizes[0] + sizes[1], len(good_p))}, spans
    for out, want in (("a\nb", ("a\n", "b")), ("abc", ("", "abc")), ("\n", ("", "")), ("", ("", "")),
                      ("\n\n", ("\n", "")), ("x\n\n", ("x\n", "")), ("p\n" + LIST_LABEL + "h\n", ("p\n", LIST_LABEL + "h"))):
        got = layout(out, CHECKS_A)
        assert (got[0], got[1]) == want and got[2] is None, (out, got)

    def make(edit=None, head=(), tail=()):
        bl = _blocks29(chs)
        if edit is not None:
            edit(bl)
        return _relist(_text29(bl, head, tail))

    def add(i, line):
        return lambda bl: bl[i].append(line)

    def put(i, j, line):
        return lambda bl: bl[i].insert(j, line)

    def sub(i, j, line):
        return lambda bl: bl[i].__setitem__(j, line)

    def steps(i, n, *lines):
        return lambda bl: bl[i].__setitem__(slice(1, 1 + n), list(lines))

    lost = ["exempts_ok", "markers_in_spans", "notes_ok", "one_link_each", "spans_ok", "steps_numbered"]
    plus_label = good_p + LIST_LABEL + hashlib.sha256((good_p + LIST_LABEL).encode("utf-8")).hexdigest() + "\n"
    no_final_lf = good_p + LIST_LABEL + hashlib.sha256(good_p[:-1].encode("utf-8")).hexdigest() + "\n"
    assert plus_label == model29(CHECKS_A, "hash_over_p_plus_label"), "the 29a mutant does not hash P plus the label"
    assert no_final_lf == model29(CHECKS_A, "p_without_final_lf"), "the 29a mutant does not hash P minus its LF"
    defects = [
        # P and L: stdout ends in LF, L = `list_sha256 ` + the lower-case hex of sha256(P)
        ("stdout without its final LF", good[:-1], ["ends_lf", "l_ok"]),
        ("a wrong hash", good_p + LIST_LABEL + "0" * 64 + "\n", ["l_ok"]),
        ("an upper-case hash", good_p + LIST_LABEL + digest.upper() + "\n", ["l_ok"]),
        ("a hash with no label", good_p + digest + "\n", ["l_ok"]),
        ("a label with no space", good_p + LIST_LABEL.rstrip() + digest + "\n", ["l_ok"]),
        ("a second LF after L", good + "\n", ["l_ok"]),
        ("the hash over P plus the label", plus_label, ["l_ok"]),
        ("the hash over P without its final LF", no_final_lf, ["l_ok"]),
        # the spans and the markers: a block that lost a marker, blocks out of CF order, a marker of another check
        ("the expect line of QA-ACME-02 missing", make(lambda bl: bl[1].pop(4)), lost),
        ("the blocks of QA-ACME-01 and 02 swapped", make(lambda bl: bl.__setitem__(slice(0, 2), [bl[1], bl[0]])), lost),
        ("QA-ACME-01 named inside the block of QA-ACME-02", make(add(1, "  see QA-ACME-01")), ["markers_in_spans"]),
        # the link: exactly one `https://` link per span, the url plus the path of the first `open` step
        ("a second link in a block", make(put(1, 3, "  see " + link)), ["one_link_each"]),
        ("no link in a block", make(lambda bl: bl[1].pop(3)), ["one_link_each"]),
        ("the path /orders/2", make(sub(1, 3, "  open " + K.STAGE_URL + "/orders/2")), ["one_link_each"]),
        ("another host", make(sub(1, 3, "  open " + link.replace("staging.", "prod."))), ["one_link_each"]),
        ("http in place of https", make(sub(1, 3, "  open " + link.replace("https", "http"))), ["one_link_each"]),
        ("a second https link", make(add(1, "  docs https://docs.acme.example.invalid/x")), ["one_link_each"]),
        # the plain steps: each numbered, in order, the token before the step
        ("unnumbered steps", make(steps(1, 2, "  Open order 1.", "  Read the status.")), ["steps_numbered"]),
        ("the steps in reverse order", make(steps(1, 2, "  1. Read the status.", "  2. Open order 1.")),
         ["steps_numbered"]),
        ("step 2 numbered 3", make(steps(1, 2, "  1. Open order 1.", "  3. Read the status.")), ["steps_numbered"]),
        ("a parenthesis before the digit", make(steps(1, 2, "  (1) Open order 1.", "  2. Read the status.")),
         ["steps_numbered"]),
        ("brackets round the digit", make(steps(1, 2, "  [1] Open order 1.", "  2. Read the status.")),
         ["steps_numbered"]),
        ("the number 10 for step 1", make(steps(1, 2, "  10. Open order 1.", "  2. Read the status.")),
         ["steps_numbered"]),
        ("both steps on one line, reversed", make(steps(1, 2, "  2. Read the status. 1. Open order 1.")),
         ["steps_numbered"]),
        ("step 3 unnumbered", make(steps(2, 3, "  1. Open order 1.", "  2. Click Items.", "  Count the items.")),
         ["steps_numbered"]),
        ("steps 2 and 3 with each other's numbers",
         make(steps(2, 3, "  1. Open order 1.", "  3. Click Items.", "  2. Count the items.")), ["steps_numbered"]),
        ("the steps in reverse order, each with its own number",
         make(steps(1, 2, "  2. Read the status.", "  1. Open order 1.")), ["steps_numbered"]),
        ("both numbers ahead of the first step on one line", make(steps(1, 2, "  1. 2. Open order 1. Read the status.")),
         ["steps_numbered"]),
        ("step 2 missing", make(lambda bl: bl[1].pop(2)), ["steps_numbered"]),
        ("the expect text of QA-ACME-02 repeated in block 3", make(add(2, "  again: The status says Paid.")),
         ["markers_in_spans"]),
        ("the hash of QA-ACME-01 repeated in block 3", make(add(2, "  hash " + chs["QA-ACME-01"])),
         ["markers_in_spans"]),
    ]
    # the staging words and the count words, alone on a line and inside a longer word
    for w in FORBIDDEN29:
        defects.append(("the word %r" % w, make(add(2, "  " + w)), ["no_png_observed_run"]))
    for w in ("  evidence.png", "  unobserved", "  rerun-1"):
        defects.append(("the word inside %r" % w.strip(), make(add(2, w)), ["no_png_observed_run"]))
    for w in COUNTS29:
        defects.append(("the word %r" % w, make(add(2, "  " + w + "3")), ["no_count_tokens"]))
    # layout the claim leaves free: all of these read green
    free = [("a bare number 1 at the line start", make(steps(1, 2, "1. Open order 1.", "2. Read the status."))),
            ("two steps on one line, in order", make(steps(1, 2, "  1. Open order 1. 2. Read the status."))),
            ("two steps on one line, tokens with a space", make(steps(1, 2, "  1 Open order 1. 2 Read the status."))),
            ("the link inside <>", make(sub(1, 3, "  open <" + link + ">"))),
            ("the link inside ()", make(sub(1, 3, "  open (" + link + ")"))),
            ("a header line before the first block", make(head=["Checks for the owner:"])),
            ("other label words", make(lambda bl: (sub(1, 3, "  link: " + link)(bl), sub(1, 4, "  want: The status says Paid.")(bl)))),
            ("the expect line second", make(lambda bl: bl[1].insert(1, bl[1].pop(4)))),
            ("the expect line before the id line", make(lambda bl: bl[1].insert(0, bl[1].pop(4)))),
            ("the id repeated in its own block", make(add(1, "  (QA-ACME-02)"))),
            ("its own CH repeated in its block", make(add(0, "  hash " + chs["QA-ACME-01"]))),
            ("a blank line between the blocks", make(lambda bl: (bl[0].append(""), bl[1].append("")))),
            ("the words PNG, Observed and RUN- in capitals", make(add(2, "  PNG Observed RUN-"))),
            ("the count words in capitals", make(add(2, "  CHECKS=3 PASS=3 FAIL=0 BLOCKED=0"))),
            ("a reference that is not an https link", make(add(1, "  see http://docs.acme.example.invalid/x")))]
    bound = _ticks(_doc_para(29, "Scope"))
    assert bound == [".", ")", ":"], bound
    for right in [" "] + bound:  # the token j = the decimal j bounded by a space, `.`, `)` or `:` after it, too
        for gap in ("", " "):
            if (right, gap) == (".", " "):
                continue  # the list the model prints
            free.append(("tokens `1%s` and `2%s` then %r" % (right, right, gap),
                         make(steps(1, 2, "  1%s%sOpen order 1." % (right, gap), "  2%s%sRead the status." % (right, gap)))))
    names = [n for n, _o, _w in defects] + [n for n, _o in free]
    assert len(set(names)) == len(names), "two cases share a name"
    bad = []
    for name, out, want in defects:
        got = _false29(out, CHECKS_A)
        if out == good or got != want:
            bad.append((name, got, want))
    for name, out in free:
        got = _false29(out, CHECKS_A)
        if out == good or got != []:
            bad.append((name, got, []))
    assert not bad, bad
    # the token set: the decimal j bounded by the line start or a space, `.`, `)` or `:` on each side
    for left in ["", " "] + bound:
        for right in [" "] + bound:
            assert _has_token(left + "1" + right, 1), repr(left + "1" + right)
    for pre, j in (("(1)", 1), ("11 ", 1), ("21 ", 1), ("1x", 1), ("x1 ", 1), ("1", 1), ("a2. ", 2), ("[1] ", 1),
                   ("-1 ", 1), ("1,", 1), ("", 1), ("  ", 1), (" 12. ", 1), (" 1. ", 10), ("1 2 ", 12), (" 2. ", 1)):
        assert not _has_token(pre, j), (pre, j)
    for pre, j in ((" 10. ", 10), (" 12. ", 12), ("1. 2) 3: ", 3), ("x 3.", 3)):
        assert _has_token(pre, j), (pre, j)
    # the doc's own grep: its count is 0 exactly when the lane reads no staging word, for every sample above
    tick = _ticks(_doc_bullet(29, "b"))[0]
    parts = tick.split("'")
    assert len(parts) == 3 and parts[0] == "grep -c -E " and parts[2] == "", tick
    assert parts[1] == "|".join(FORBIDDEN29), (parts[1], FORBIDDEN29)
    argv = parts[0].split() + [parts[1]]
    seen = set()
    for name, out, _want in [("the good list", good, None)] + defects + [(n, o, None) for n, o in free]:
        hits = _grep_hits(argv, out)
        seen.add(hits > 0)
        assert (hits == 0) == facts29(out, CHECKS_A)["no_png_observed_run"], (name, hits)
    assert seen == {True, False}, "grep must say both yes and no on the samples: %r" % seen


def _runlike(out, err="", out_b=None):
    """A stand-in for one PREP run: the three attributes `fields29` reads."""
    return types.SimpleNamespace(out=out, err=err, out_b=out.encode("utf-8") if out_b is None else out_b)


def test_claim_29_notes_exempts_the_diff_and_the_row_fields_read_as_the_doc_says():
    """@claim C-STAGE-29
    the lane's reading of the rows that change the check file (29e, 29f, 29g) and of the rows that compare two lists
    (29c, 29e, 29g) agrees with the Predicate on literal stdout text: a human_only note that went missing, sits in
    another block or lost words reads red; an exempt whose requirement or reason went missing, or that comes before
    the last marker, reads red; an insertion that is not one contiguous run inside the block of QA-ACME-03 that holds
    the note reads red; a stdout with ZQXJ7 or other bytes than 29a's, a list that kept the old text after the reword,
    a third span after the exempt and a list with no note each flip exactly the fields their row names."""
    cha = {i: K.PIN[k] for i, k in zip(IDS, ("CH1", "CH2", "CH3"))}
    link = K.STAGE_URL + "/orders/1"
    base = model29(CHECKS_A)
    assert base == _relist(_text29(_blocks29(cha))), "29a's list is not the one the literal blocks give"
    assert K.fh(CHECKS_A) == K.PIN["FH"], "the oracle's file hash is not the pinned one"

    # ---- the human_only note of QA-ACME-03 (the check file of 29g)
    cf_g = P.apply_ops(CHECKS_A, HUMAN_ONLY)
    chg = K.ch_map(cf_g)
    assert chg[IDS[0]] == cha[IDS[0]] and chg[IDS[1]] == cha[IDS[1]] and chg[IDS[2]] != cha[IDS[2]], chg
    assert K.fh(cf_g) != K.PIN["FH"], "a new note must change the file hash"
    note = "  note: " + HUMAN_NOTE

    def with_note(edit=None, head=(), has_note=True):
        bl = _blocks29(chg, HUMAN_NOTE if has_note else None)
        if edit is not None:
            edit(bl)
        return _relist(_text29(bl, head))

    good_g = with_note()
    assert good_g == model29(cf_g) and _false29(good_g, cf_g) == [], _false29(good_g, cf_g)
    cut_note = "  note: " + HUMAN_NOTE.rsplit(" ", 1)[0]
    assert cut_note != note and HUMAN_NOTE not in cut_note
    note_defects = [
        ("no note line", with_note(has_note=False), ["notes_ok"]),
        ("the note in the block of QA-ACME-02", with_note(lambda bl: bl[1].append(note), has_note=False), ["notes_ok"]),
        ("the note ahead of the id line of QA-ACME-03", with_note(lambda bl: bl[2].insert(0, note), has_note=False),
         ["notes_ok"]),
        ("the note cut short", with_note(lambda bl: bl[2].append(cut_note), has_note=False), ["notes_ok"]),
        ("the note in capitals", with_note(lambda bl: bl[2].append(note.upper()), has_note=False), ["notes_ok"]),
    ]
    note_free = [
        ("the note right after the id line", with_note(lambda bl: bl[2].insert(1, bl[2].pop()))),
        ("the note between the steps and the link", with_note(lambda bl: bl[2].insert(4, bl[2].pop()))),
        ("the note twice", with_note(lambda bl: bl[2].append(note))),
        ("the note without its label", with_note(lambda bl: bl[2].__setitem__(-1, "  " + HUMAN_NOTE))),
        ("a header line", with_note(head=["Checks for the owner:"])),
    ]

    # ---- the exempt of 29f (the check file minus QA-ACME-03 plus an [[exempt]]), and a second exempt
    che = K.ch_map(EXEMPT_CF)
    assert che[IDS[0]] == cha[IDS[0]] and che[IDS[1]] == cha[IDS[1]] and IDS[2] not in che, che
    chs_e = dict(cha, **che)  # the list of 29f prints no block for QA-ACME-03; the kit's block helper wants all three
    ex_line = "exempt R-ACME-03: Counted by the Demo phase."
    assert "R-ACME-03" in EXEMPT_CF and "Counted by the Demo phase." in EXEMPT_CF

    def with_exempt(tail=(ex_line,), edit=None):
        bl = _blocks29(chs_e)[:2]
        if edit is not None:
            edit(bl)
        return _relist(_text29(bl, tail=tail))

    good_e = with_exempt()
    assert good_e == model29(EXEMPT_CF) and _false29(good_e, EXEMPT_CF) == [], _false29(good_e, EXEMPT_CF)
    cf_two = EXEMPT_CF + '\n[[exempt]]\nrequirement = "R-ACME-04"\nreason = "Counted by the Pilot phase."\n'
    ex_two = "exempt R-ACME-04: Counted by the Pilot phase."
    assert K.ch_map(cf_two) == che and [e["requirement"] for e in K.parse_checks(cf_two)["exempt"]] == ["R-ACME-03", "R-ACME-04"]
    repeat = "  again: The status says Paid."
    # a reason that the last expect line holds, too: only a copy after that line counts as "after the last marker"
    cf_ov = EXEMPT_CF.replace('reason = "Counted by the Demo phase."', 'reason = "Paid."')
    assert cf_ov != EXEMPT_CF and K.ch_map(cf_ov) == che, "the reworded exempt must leave the hashes of the checks alone"
    assert K.parse_checks(cf_ov)["exempt"][0]["reason"] == "Paid."
    assert K.parse_checks(cf_ov)["check"][-1]["expect_text"].endswith("Paid."), "the last expect text holds the reason"
    exempt_defects = [
        ("the exempt left out", EXEMPT_CF, with_exempt(tail=()), ["exempts_ok"]),
        ("the reason left out", EXEMPT_CF, with_exempt(tail=("exempt R-ACME-03",)), ["exempts_ok"]),
        ("the requirement left out", EXEMPT_CF, with_exempt(tail=("exempt: Counted by the Demo phase.",)),
         ["exempts_ok"]),
        ("the exempt inside the block of QA-ACME-01", EXEMPT_CF,
         with_exempt(tail=(), edit=lambda bl: bl[0].append(ex_line)), ["exempts_ok"]),
        ("the exempt ahead of the last expect line", EXEMPT_CF,
         with_exempt(tail=(), edit=lambda bl: bl[1].insert(2, ex_line)),
         ["exempts_ok", "markers_in_spans", "one_link_each", "steps_numbered"]),
        ("the exempt between the expect line and a repeat of it", EXEMPT_CF,
         with_exempt(tail=(), edit=lambda bl: bl[1].extend([ex_line, repeat])), ["exempts_ok", "markers_in_spans"]),
        ("the requirement only inside the block of QA-ACME-01, the reason after the last marker", EXEMPT_CF,
         with_exempt(tail=("Counted by the Demo phase.",), edit=lambda bl: bl[0].append("exempt R-ACME-03")),
         ["exempts_ok"]),
        ("the reason only inside the block of QA-ACME-01, the requirement after the last marker", EXEMPT_CF,
         with_exempt(tail=("exempt R-ACME-03",), edit=lambda bl: bl[0].append("Counted by the Demo phase.")),
         ["exempts_ok"]),
        ("the reason named only inside the last expect line", cf_ov, with_exempt(tail=("exempt R-ACME-03",)),
         ["exempts_ok"]),
        ("the second exempt left out", cf_two, with_exempt(tail=(ex_line,)), ["exempts_ok"]),
        ("the first exempt left out", cf_two, with_exempt(tail=(ex_two,)), ["exempts_ok"]),
    ]
    exempt_free = [
        ("the exempt twice", EXEMPT_CF, with_exempt(tail=(ex_line, ex_line))),
        ("the exempt without its label", EXEMPT_CF, with_exempt(tail=("R-ACME-03 - Counted by the Demo phase.",))),
        ("the exempts in the other order", cf_two, with_exempt(tail=(ex_two, ex_line))),
        ("the exempt after a blank line", EXEMPT_CF, with_exempt(tail=("", ex_line))),
    ]
    names = ([n for n, _o, _w in note_defects] + [n for n, _o in note_free] + [n for n, _c, _o, _w in exempt_defects]
             + [n for n, _c, _o in exempt_free])
    assert len(set(names)) == len(names), "two cases share a name"
    bad = []
    for name, out, want in note_defects:
        got = _false29(out, cf_g)
        if out == good_g or got != want:
            bad.append((name, got, want))
    for name, out in note_free:
        got = _false29(out, cf_g)
        if out == good_g or got != []:
            bad.append((name, got, []))
    for name, cf, out, want in exempt_defects:
        got = _false29(out, cf)
        if out == model29(cf) or got != want:
            bad.append((name, got, want))
    for name, cf, out in exempt_free:
        got = _false29(out, cf)
        if out == model29(cf) or got != []:
            bad.append((name, got, []))
    assert not bad, bad
    assert model29(cf_two) == with_exempt(tail=(ex_line, ex_two)), "the model prints both exempts in the file's order"
    assert _false29(model29(cf_two), cf_two) == [], "the model's list for two exempts must read green"
    assert model29(cf_ov) == with_exempt(tail=("exempt R-ACME-03: Paid.",)), "the model prints the reason after the marker"
    assert _false29(model29(cf_ov), cf_ov) == [], "the model's list for the short reason must read green"

    # ---- 29g's own diff: the new FH and CH(QA-ACME-03) put back, L dropped, then 29a's lines plus one contiguous run
    def run_after_id(bl):
        bl[2].insert(1, bl[2].pop())
        bl[2][5] = "  link: " + link

    header_old = _relist(_text29(_blocks29(cha), head=["fh " + K.PIN["FH"]]))
    diff_cases = [
        ("the note closes the block of QA-ACME-03", good_g, base, True),
        ("the note right after the id line", with_note(lambda bl: bl[2].insert(1, bl[2].pop())), base, True),
        ("the note between the steps and the link", with_note(lambda bl: bl[2].insert(4, bl[2].pop())), base, True),
        ("two inserted lines, the note first", with_note(lambda bl: bl[2].append("  (ask the owner)")), base, True),
        ("two inserted lines, the note second",
         with_note(lambda bl: bl[2].insert(len(bl[2]) - 1, "  (ask the owner)")), base, True),
        ("the new hash of QA-ACME-03 on a line of its own beside the note",
         with_note(lambda bl: bl[2].append("  hash " + chg[IDS[2]])), base, True),
        ("a header line with the file hash in both lists", with_note(head=["fh " + K.fh(cf_g)]), header_old, True),
        ("the note in the block of QA-ACME-02", with_note(lambda bl: bl[1].append(bl[2].pop())), base, False),
        ("the note ahead of the id line of QA-ACME-03", with_note(lambda bl: bl[2].insert(0, bl[2].pop())), base, False),
        ("an extra line in the block of QA-ACME-01 beside the note", with_note(lambda bl: bl[0].append("  (extra)")),
         base, False),
        ("no note", with_note(has_note=False), base, False),
        ("one inserted line that is not the note",
         with_note(lambda bl: (bl[2].pop(), bl[2].append("  (ask the owner)"))), base, False),
        ("a line before the note changed", with_note(lambda bl: bl[1].__setitem__(1, "  1. Open the order.")), base, False),
        ("a line in the same block before the note changed", with_note(lambda bl: bl[2].__setitem__(4, "  link: " + link)),
         base, False),
        ("a line after the note changed", with_note(run_after_id), base, False),
        ("a line dropped beside the note", with_note(lambda bl: bl[1].pop(4)), base, False),
        ("a header line with the file hash only in the new list", with_note(head=["fh " + K.fh(cf_g)]), base, False),
    ]
    names = [n for n, _o, _b, _w in diff_cases]
    assert len(set(names)) == len(names), "two diff cases share a name"
    bad = [(n, g_diff_ok(o, cf_g, b), w) for n, o, b, w in diff_cases if g_diff_ok(o, cf_g, b) is not w]
    assert not bad, bad
    assert {w for _n, _o, _b, w in diff_cases} == {True, False}
    for n, o, _b, w in diff_cases:
        if w:  # a run that the reading accepts keeps the facts of the Predicate green, too
            assert _false29(o, cf_g) == [], (n, _false29(o, cf_g))

    # ---- the fields each row pins, read from literal stdout (29c, 29e, 29f, 29g)
    cf_e = P.apply_ops(CHECKS_A, REWORD)
    che2 = dict(cha, **{IDS[1]: K.PIN["CH2_REWORD"]})
    assert K.ch_map(cf_e) == che2, "the oracle's hashes after the reword"
    reword = "The status reads Paid."

    def reworded(edit=None, chs_=None):
        bl = _blocks29(chs_ or che2, expect02=reword)
        if edit is not None:
            edit(bl)
        return _relist(_text29(bl))

    good_r = reworded()
    assert good_r == model29(cf_e) and _false29(good_r, cf_e) == []
    old_text = "The status says Paid."
    paid = old_text + " Paid in full (ref " + PAID_REF + ")"
    ex_third = ["QA-ACME-03 " + cha[IDS[2]], "  1. Open order 1."]
    extra = {"a": set(), "c": {"no_zqxj7", "same_as_29a"},
             "e": {"span02_has_new_hash", "span02_has_new_text", "old_text_absent", "l_differs_from_29a"},
             "f": {"no_third_span"}, "g": {"diff_ok"}}
    cases = [
        # (name, variant, run, check file, 29a's run, flipped fields)
        ("29c: 29a's list again", "c", _runlike(base), CHECKS_A, _runlike(base), []),
        ("29c: ZQXJ7 only on stderr", "c", _runlike(base, err=paid), CHECKS_A, _runlike(base), []),
        ("29c: ZQXJ7 in the expect line", "c",
         _runlike(_relist(_text29(_blocks29(cha, expect02=paid)))), CHECKS_A, _runlike(base),
         ["no_zqxj7", "same_as_29a"]),
        ("29c: a header line, no ZQXJ7", "c", _runlike(_relist(_text29(_blocks29(cha), ["Checks:"]))), CHECKS_A,
         _runlike(base), ["same_as_29a"]),
        ("29c: the same text, one other byte", "c", _runlike(base, out_b=base.encode("utf-8")[:-1] + b"\xff"), CHECKS_A,
         _runlike(base), ["same_as_29a"]),
        ("29e: the list after the reword", "e", _runlike(good_r), cf_e, _runlike(base), []),
        ("29e: 29a's list again", "e", _runlike(base), cf_e, _runlike(base),
         ["exempts_ok", "l_differs_from_29a", "markers_in_spans", "notes_ok", "old_text_absent", "one_link_each",
          "span02_has_new_hash", "span02_has_new_text", "spans_ok", "steps_numbered"]),
        ("29e: the old text kept beside the new", "e",
         _runlike(reworded(lambda bl: bl[1].append("  was: " + old_text))), cf_e, _runlike(base), ["old_text_absent"]),
        ("29e: the old text in the block of QA-ACME-03", "e",
         _runlike(reworded(lambda bl: bl[2].append("  was: " + old_text))), cf_e, _runlike(base), ["old_text_absent"]),
        ("29e: the old hash with the new text", "e", _runlike(reworded(chs_=cha)), cf_e, _runlike(base),
         ["exempts_ok", "markers_in_spans", "notes_ok", "one_link_each", "span02_has_new_hash", "span02_has_new_text",
          "spans_ok", "steps_numbered"]),
        ("29e: the new hash and text named in the block of QA-ACME-03 only", "e",
         _runlike(_relist(_text29([b if i != 2 else b + ["  hash " + K.PIN["CH2_REWORD"], "  " + reword]
                                   for i, b in enumerate(_blocks29(cha))]))), cf_e, _runlike(base),
         ["markers_in_spans", "old_text_absent", "span02_has_new_hash", "span02_has_new_text"]),
        ("29e: the new list with 29a's L line", "e",
         _runlike(good_r[:good_r.rindex(LIST_LABEL)] + base[base.rindex(LIST_LABEL):]), cf_e, _runlike(base),
         ["l_differs_from_29a", "l_ok"]),
        ("29f: the list with the exempt", "f", _runlike(good_e), EXEMPT_CF, None, []),
        ("29f: a third block inside the list", "f",
         _runlike(_relist(_text29(_blocks29(chs_e)[:2] + [ex_third], tail=[ex_line]))), EXEMPT_CF, None,
         ["no_third_span"]),
        ("29f: only the block of QA-ACME-01", "f",
         _runlike(_relist(_text29(_blocks29(chs_e)[:1], tail=[ex_line]))), EXEMPT_CF, None,
         ["exempts_ok", "markers_in_spans", "no_third_span", "notes_ok", "one_link_each", "spans_ok", "steps_numbered"]),
        ("29g: the list with the note", "g", _runlike(good_g), cf_g, _runlike(base), []),
        ("29g: no note", "g", _runlike(with_note(has_note=False)), cf_g, _runlike(base), ["diff_ok", "notes_ok"]),
        ("29g: the note in the block of QA-ACME-02", "g",
         _runlike(with_note(lambda bl: bl[1].append(bl[2].pop()))), cf_g, _runlike(base), ["diff_ok", "notes_ok"]),
        ("29g: the note and a changed link line", "g",
         _runlike(with_note(lambda bl: bl[2].__setitem__(4, "  link: " + link))), cf_g, _runlike(base), ["diff_ok"]),
    ]
    names = [c[0] for c in cases]
    assert len(set(names)) == len(names), "two field cases share a name"
    bad = []
    for name, variant, r, cf, b, want in cases:
        got = fields29(variant, r, cf, b)
        if set(got) != set(FACT_KEYS) | extra[variant]:
            bad.append((name, "keys", sorted(set(got) ^ (set(FACT_KEYS) | extra[variant]))))
            continue
        flipped = sorted(k for k, v in got.items() if not v)
        if flipped != want:
            bad.append((name, flipped, want))
    assert not bad, bad
    assert {c[1] for c in cases} == {"c", "e", "f", "g"}


def _swap(pairs):
    """Put stand-ins under names in module dicts for one call; the list it returns undoes them (`_swap_back`)."""
    old = [(d, n, d[n]) for d, n, _ in pairs]
    for d, n, v in pairs:
        d[n] = v
    return old


def _swap_back(old):
    for d, n, v in reversed(old):
        d[n] = v


def test_claim_29_acts_prepare_in_the_docs_order_with_its_zones_and_compare_with_29a(tmp_path):
    """@claim C-STAGE-29
    the acts that measure claim 29 run PREP the way the doc's bullets write it: the command line of the doc's PREP
    row, the first run under the no-write snapshot; 29d runs PREP again, once in each zone of its bullet, then the
    fake driver in the bullet's mode and GS, then PREP once more, and each of its five fields says no to exactly the
    runs that differ (bytes, not decoded text); the rows whose bullet names 29a's list (29c, 29e, 29g) compare with a
    second REPO's G1 and PREP in the same scripts tree, read the check file from the REPO under test and hand the
    sibling's own result to the reading; a sibling PREP that fails raises."""
    doc = _doc()
    # the words come from the doc, never from the acts: PREP's command line, the zones and the mode of 29d, the rows
    # whose bullet names 29a's list
    m = re.fullmatch(r"\| PREP \| `QO --repo REPO ([^`]+)` \|", _doc_line("| PREP | ", doc))
    assert m, "the doc's PREP row changed its shape"
    prep = m.group(1).split(" ")
    assert prep == ["--slug", "acme", "prepare"], prep
    bd = _doc_bullet(29, "d", doc)
    zones = re.findall(r"TZ=([A-Za-z_]+(?:/[A-Za-z_]+)?)", bd)
    mm = re.search(r"a second fake driver (\S+) and GS", bd)
    assert zones == ["UTC", "Pacific/Auckland"] and mm and mm.group(1) == "all-ran", bd
    mode = mm.group(1)
    assert sorted(x for x in "abcdefg" if "29a's" in _doc_bullet(29, x, doc)) == ["c", "e", "g"], doc
    cmp29 = ("c", "e", "g")
    rows29 = {x: _row(29, "29" + x) for x in "abcdefg"}
    variants = sorted(r["act"][1] for r in rows29.values() if r["act"][0] == "p29")
    assert variants == ["a", "b", "c", "e", "f", "g"], variants
    e29d = rows29["d"]["exp"]["fields"]
    assert sorted(e29d) == ["after_rerun_equal", "all_exit_0", "rerun_green", "twice_equal", "tz_equal"], e29d
    assert XACTS["p29"] is act_p29 and XACTS["p29d"] is act_p29d
    G, KD, PD = globals(), K.__dict__, P.__dict__
    # 29d: five PREP runs and the driver, GS and the run numbers between them, all stand-ins
    GOOD, ODD = b"list \xff\n", b"list \xfe\n"  # equal text once decoded with "replace": only the bytes tell them apart
    assert GOOD != ODD and GOOD.decode("utf-8", "replace") == ODD.decode("utf-8", "replace")
    good = {"r1": (0, GOOD), "r2": (0, GOOD), "ru": (0, GOOD), "rn": (0, GOOD), "r3": (0, GOOD), "gs": 0,
            "runs": [1, 2]}
    cur, ev, made = {}, [], {}
    label_of_zone = {zones[0]: "ru", zones[1]: "rn"}

    def res_of(label, extra=False):
        rc, out_b = cur[label]
        r = K.Res(rc, out_b, b"")
        if extra:
            r.obs_extra = {"changed": {}, "fields": {}}
            made["r1"] = r
        return r

    def observe_stub(w, args, with_repo=True, skip_mt=False, env=None):
        ev.append(("observe", list(args), with_repo, skip_mt, env or None))
        return res_of("r1", extra=True)

    def qo_stub(w, args, with_repo=True, env=None):
        key = tuple(sorted((env or {}).items()))
        ev.append(("qo", list(args), with_repo, key))
        zone = dict(key).get("TZ")
        driven = any(e[0] == "driver" for e in ev)
        return res_of(label_of_zone.get(zone) or ("r3" if driven else "r2"))

    def driver_stub(w, mode="all-ran", over=None):
        ev.append(("driver", mode, over))

    def runs_stub(w):
        return list(cur["runs"]) if any(e[0] == "driver" for e in ev) else [1]

    def gs_stub():
        ev.append(("gs",))
        return K.Res(cur["gs"], b"", b"")

    def gm_stub():
        ev.append(("gm",))
        return K.Res(0, b"", b"")

    plain = ("qo", prep, True, ())
    middle = sorted([plain] + [("qo", prep, True, (("TZ", z),)) for z in zones], key=repr)
    cases = [
        ("every run agrees", {}, ()),
        # every PREP that fails fails with another non-zero code, so no reading of "exits 0" that tolerates some code passes
        ("the first PREP fails", {"r1": (1, GOOD)}, ("all_exit_0",)),
        ("the second PREP fails", {"r2": (2, GOOD)}, ("all_exit_0",)),
        ("the PREP in the first zone fails", {"ru": (3, GOOD)}, ("all_exit_0",)),
        ("the PREP in the second zone fails", {"rn": (4, GOOD)}, ("all_exit_0",)),
        ("the PREP after the second driver run fails", {"r3": (255, GOOD)}, ("all_exit_0",)),
        ("the second PREP prints other bytes", {"r2": (0, ODD)}, ("twice_equal",)),
        ("the first zone prints other bytes", {"ru": (0, ODD)}, ("tz_equal",)),
        ("the second zone prints other bytes", {"rn": (0, ODD)}, ("tz_equal",)),
        ("both zones print the other bytes", {"ru": (0, ODD), "rn": (0, ODD)}, ("tz_equal",)),
        ("the last PREP prints other bytes", {"r3": (0, ODD)}, ("after_rerun_equal",)),
        ("the first PREP prints other bytes", {"r1": (0, ODD)}, ("twice_equal", "tz_equal", "after_rerun_equal")),
        ("the second and the last PREP print the other bytes", {"r2": (0, ODD), "r3": (0, ODD)},
         ("twice_equal", "after_rerun_equal")),
        ("GS fails", {"gs": 1}, ("rerun_green",)),
        ("GS fails with another code", {"gs": 2}, ("rerun_green",)),
        ("GS fails with a third code", {"gs": 255}, ("rerun_green",)),
        ("no RUN(2) after the driver", {"runs": [1]}, ("rerun_green",)),
        ("RUN(3) but no RUN(2)", {"runs": [1, 3]}, ("rerun_green",)),
    ]
    undo = _swap([(G, "_observe", observe_stub), (G, "_qo_run", qo_stub), (KD, "fake_driver", driver_stub),
                  (KD, "run_numbers", runs_stub)])
    try:
        for name, change, flips in cases:
            cur.clear()
            cur.update(good)
            cur.update(change)
            del ev[:]
            r = act_p29d(types.SimpleNamespace(GS=gs_stub, GM=gm_stub))
            assert len(ev) == 7 and ev[0] == ("observe", prep, True, False, None), (name, ev)
            assert sorted(ev[1:4], key=repr) == middle, (name, ev)
            assert ev[4:] == [("driver", mode, None), ("gs",), plain], (name, ev)
            assert r is made["r1"], (name, "the act hands back the first run, the one under the no-write snapshot")
            f = r.obs_extra["fields"]
            assert sorted(f) == sorted(e29d), (name, f)
            assert sorted(k for k in e29d if f[k] != e29d[k]) == sorted(flips), (name, f)
    finally:
        _swap_back(undo)
    # 29a, 29b, 29c, 29e, 29f, 29g: one PREP, the reading of the list, and the sibling's list where the bullet names it
    sibling = K.Res(0, b"the sibling's list\n", b"")
    paths = {k: getattr(K.World, k) for k in ("CF", "SP", "DS", "CFG", "BR", "BJ", "RJ", "EJ", "RN", "MT", "QR")}

    def read_stub(rel):
        return ("bytes of " + rel).encode("utf-8")

    world = types.SimpleNamespace(read=read_stub, **paths)

    def observe2(w, args, with_repo=True, skip_mt=False, env=None):
        ev.append(("observe", list(args), with_repo, skip_mt, env or None))
        r = K.Res(0, b"the list\n", b"")
        r.obs_extra = {"changed": {"c": 1}, "fields": {"pre": 1}}
        made["r"] = r
        return r

    def sibling2(w, tag="base"):
        ev.append(("sibling", w))
        return sibling

    def fields2(variant, r, cf_text, base=None):
        ev.append(("fields29", variant, r, cf_text, base))
        return {"var": variant}

    undo = _swap([(G, "_observe", observe2), (G, "_sibling", sibling2), (G, "fields29", fields2)])
    try:
        for v in variants:
            del ev[:]
            r = act_p29(world, v)
            kinds = [e[0] for e in ev]
            assert kinds.count("observe") == 1 and kinds.count("fields29") == 1, (v, kinds)
            assert next(e for e in ev if e[0] == "observe")[1:] == (prep, True, False, None), (v, ev)
            fe = next(e for e in ev if e[0] == "fields29")
            assert fe[1] == v and fe[2] is made["r"], (v, fe)
            assert isinstance(fe[3], str) and fe[3] == "bytes of " + K.World.CF, (v, fe)
            if v in cmp29:
                sibs = [e for e in ev if e[0] == "sibling"]
                assert len(sibs) == 1 and sibs[0][1] is world and fe[4] is sibling, (v, ev)
            assert r is made["r"], (v, "the act hands back the run under the no-write snapshot")
            assert r.obs_extra["fields"] == {"pre": 1, "var": v}, (v, r.obs_extra)
            assert r.obs_extra["changed"] == {"c": 1}, (v, r.obs_extra)
    finally:
        _swap_back(undo)
    # the sibling: a second REPO on CHECKS_A and the default config, G1 then PREP, in the scripts tree of the REPO under test
    ref = K.make_world(str(tmp_path / "ref"))
    main = types.SimpleNamespace(base=str(tmp_path / "main"), tree="tree-sentinel")
    steps, listing = [], K.Res(0, b"list_sha256 " + b"0" * 64 + b"\n", b"")

    def g1_stub(w2):
        real = isinstance(w2, K.World)  # a stand-in for the REPO under test holds no check file to read
        cfg = w2.read(w2.CFG) if real and w2.exists(w2.CFG) else None
        steps.append(("g1", w2, w2.tree, w2.read(w2.CF) if real else None, cfg))

    def prep_stub(w2):
        steps.append(("prep", w2))
        return listing

    undo = _swap([(G, "st_g1", g1_stub), (PD, "qo_prep", prep_stub)])
    try:
        got = _sibling(main)
    finally:
        _swap_back(undo)
    assert got is listing and [s[0] for s in steps] == ["g1", "prep"] and steps[0][1] is steps[1][1], steps
    b2 = steps[0][1].base
    assert b2 != main.base and not (b2 + os.sep).startswith(main.base + os.sep), "a second REPO beside the first"
    assert not (main.base + os.sep).startswith(b2 + os.sep), "a second REPO beside the first"
    assert steps[0][2] == "tree-sentinel", "the sibling runs the scripts of the REPO under test"
    assert steps[0][3].decode("utf-8") == CHECKS_A and steps[0][3] == ref.read(ref.CF), "the sibling holds CHECKS_A"
    assert steps[0][4] is not None and steps[0][4] == ref.read(ref.CFG), "the sibling holds the config of a default REPO"
    for rc in (1, 2, 3, 255):
        other = types.SimpleNamespace(base=str(tmp_path / ("other%d" % rc)), tree=None)
        failed = K.Res(rc, b"", b"no")
        undo = _swap([(G, "st_g1", lambda w2: None), (PD, "qo_prep", lambda w2: failed)])
        try:
            with pytest.raises(AssertionError):
                _sibling(other)
        finally:
            _swap_back(undo)


def _pk31(cid, answer):
    """PICK(id, answer) of the doc's 0.3 table as `pick` keywords: that id's own check hash, every other word at its default."""
    return {"cid": cid, "answer": answer, "chs": "@PIN:CH%d@" % (IDS.index(cid) + 1)}


def _doc31_cases(text=None):
    """Every case claim 31's Check lines name, read from the doc's words and nothing else: {letter: [(setup steps, `pick`
    keywords)]} in the doc's order, and under "k" the letters 31k repeats with the one PICK step it adds. Each row runs
    PICK(QA-ACME-01, pass) after S31 with only the change it names."""
    scope = _doc_para(31, "Scope", text)
    assert "S31 = G1, then PREP (LH from its last line)" in scope, scope
    assert "Each row runs PICK(QA-ACME-01, pass) after S31 with only the change it names" in scope, scope
    assert "the fake driver one-expect-fail, GS (a fail row)" in _doc_bullet(28, "b", text)
    s31 = [["g1"], ["prep"]]

    def failing(mode):
        return s31 + [["driver", mode], ["gsx", "fail"]]

    def line(letter):
        return _doc_bullet(31, letter, text)

    def flag(name, b):
        return re.findall(r"`--%s ([^`]*)`" % name, b)

    out = {}
    b = line("a")
    head = b.split("→")[0]
    quoted = re.findall(r"`([^`]*)`", head)
    assert quoted[0] == "--answer" and "`pass ` (a trailing space) and the empty string" in head, head
    out["a"] = [(s31, {"answer": x}) for x in quoted[1:] + [""]]
    b = line("b")
    assert flag("answer", b) == ["fail"] and "with no `--note`, with `--note ''` and with `--note '   '`" in b, b
    out["b"] = [(s31, {"answer": "fail", "note": n}) for n in [None] + re.findall(r"`--note '([^']*)'`", b)]
    out["c"] = [(s31, {"cid": x}) for x in flag("id", line("c"))]
    b = line("d")
    assert "`--checks-sha256` = 64 zeros" in b and "the reword after S31, with the old FH in the argv" in b, b
    out["d"] = [(s31, {"fh": ZEROS}), (s31 + [["cf", REWORD]], {})]
    out["e"] = [(s31, {"chs": "@PIN:CH%d@" % (IDS.index(x) + 1)})
                for x in re.findall(r"`--check-sha256` = CH\((QA-ACME-0\d)\)", line("e"))]
    b = line("f")
    assert "`--build-id abcdef1` (a prefix of BJ's build_id)" in b and K.BUILD_ID.startswith("abcdef1"), b
    out["f"] = [(s31, {"build": x}) for x in flag("build-id", b)]
    b = line("g")
    assert "and GS (a fail row): PICK(QA-ACME-02, pass)" in b, b
    out["g"] = [(failing(m), _pk31(i, a)) for m, i, a in
                re.findall(r"the fake driver (\S+) and GS[^:]*: PICK\((QA-ACME-0\d), (\w+)\)", b)]
    assert "`--list-sha256` = 64 zeros" in line("h")
    out["h"] = [(s31, {"lh": ZEROS})]
    b = line("i")
    m1 = re.search(r"after S31, B2: `--build-id (\w+)`", b)
    m2 = re.search(r"the fake driver (\S+) and GS: PICK\((QA-ACME-0\d), (\w+)\)", b)
    assert m1 and m2 and "and the same with `--list-sha256` = 64 zeros" in b, b
    third = _pk31(m2.group(2), m2.group(3))
    out["i"] = [(s31 + [["b2"]], {"build": m1.group(1)}), (failing(m2.group(1)), third),
                (failing(m2.group(1)), dict(third, lh=ZEROS))]
    b = line("j")
    assert "adjacent pairs, each argv holding both faults, print the earlier code: " in b, b
    own, out["j"] = {"answer": "answer", "id": "cid", "build-id": "build"}, []
    for clause in b.split("print the earlier code: ")[1].rstrip(".").split("; "):
        body = clause.split(" → ")[0]
        base = re.match(r"31([a-z])'s (first|second) setup", body)  # a pair that builds on one case of 31g or 31i
        setup, kw = out[base.group(1)][("first", "second").index(base.group(2))] if base else (s31, {})
        kw = dict(kw, **{own[f]: v for f, v in re.findall(r"--(answer|id|build-id) ([^\s`]+)", body)})
        if "FH zeros" in body:
            kw["fh"] = ZEROS
        if "LH zeros" in body:
            kw["lh"] = ZEROS
        for x in re.findall(r"CH\((QA-ACME-0\d)\)", body):
            kw["chs"] = "@PIN:CH%d@" % (IDS.index(x) + 1)
        assert kw.get("answer") != "fail" or "with no note" in body, body  # the one pair that asks for a fail names no note
        out["j"].append((setup, kw))
    b = line("k")
    assert "every row: exit 2, no `recorded` on stdout, MT still absent, QO's no-write snapshot unchanged." in b, b
    m = re.search(r"Rows ((?:31[a-z](?:, | and )?)+) again after one PICK\((QA-ACME-0\d), (\w+)\): "
                  r"MT keeps its one line byte for byte and its st_mtime_ns\.", b)
    assert m, b
    out["k"] = (re.findall(r"31([a-z])", m.group(1)), ["pick", m.group(2), m.group(3)])
    return out


def test_claim_31_rows_pin_the_docs_argv_setups_pairs_31k_repeat_and_refusal_fields():
    """@claim C-STAGE-31
    each stored row of 31a to 31j runs the setup and the argv the doc's Check line gives it, in the doc's order: the
    six answers of 31a (`pass ` with its trailing space, the empty string), the three notes of 31b, the ids of 31c,
    the hashes of 31d, 31e and 31h, the build ids of 31f, the two setups of 31g, the three cases of 31i and the eight
    pairs of 31j with the two faults each clause names; every row expects exit 2, no `recorded` on stdout, MT still
    absent and the no-write snapshot unchanged; the rows 31k names repeat their base row's argv after the one
    PICK(QA-ACME-03, pass) and expect MT's one line, its bytes and its st_mtime_ns kept; the claim holds no row
    beside those."""
    cases = _doc31_cases()
    again, step = cases.pop("k")
    assert sorted(cases) == list("abcdefghij") and again and len(set(again)) == len(again), (sorted(cases), again)

    def refusal(r, repeat):
        code = (r["exp"].get("fields") or {}).get("code")
        assert isinstance(code, str) and code, (r["name"], r["exp"])  # the code itself stands in the codes guard
        fl = {"code": code, "mt_present": repeat}
        if repeat:
            fl.update({"mt_lines": 1, "mt_sha_unchanged": True, "mt_mtime_unchanged": True})
        return {"exit": 2, "no_text": "recorded", "unchanged": True, "fields": fl}

    base = []
    for letter in "abcdefghij":
        rows, want = _rows_of(31, letter), cases[letter]
        assert want and len(rows) == len(want), (letter, [r["name"] for r in rows], len(want))
        for r, (setup, kw) in zip(rows, want):
            assert r["act"] == ["qox"] + pick(**kw), (r["name"], r["act"], kw)
            assert r["setup"] == setup, (r["name"], r["setup"], setup)
            assert r["exp"] == refusal(r, False), (r["name"], r["exp"])
            if letter in again:
                base.append(r)
    assert [r["name"] for r in _rows_of(31, "k")] == ["31k-" + r["name"] for r in base], [r["name"] for r in base]
    for r in base:
        k = _row(31, "31k-" + r["name"])
        assert k["act"] == r["act"] and k["setup"] == r["setup"] + [step], (k["name"], k["act"], k["setup"])
        assert k["exp"] == refusal(r, True), (k["name"], k["exp"])
    rows = SCEN[_claim(31)]["rows"]
    assert len(rows) == sum(len(v) for v in cases.values()) + len(base), [r["name"] for r in rows]


def _doc_path(key, text=None):
    """One path of the doc's 0.2 table with D spelled out (`D/staging/evidence.json` reads `.truth/qa/acme/staging/evidence.json`)."""
    d = re.match(r"\| D \| `([^`]+)`", _doc_line("| D | ", text))
    m = re.match(r"\| %s \| `([^`]+)`" % re.escape(key), _doc_line("| %s | " % key, text))
    assert d and m and m.group(1).startswith("D/"), key
    return d.group(1) + m.group(1)[2:]


GS_OF = {"one-expect-fail": "fail", "all-ran": "pass"}  # the status of the row GS adds under each fake driver mode (28b, G1)


def _doc28_cases(text=None):
    """Every case claim 28's Check lines name, read from the doc's words and nothing else: {letter: [case]} in the doc's
    order; a case = {label, setup, act, result}, result = the reason it prints or `ok` for an exit 0. The words below
    hold the lane's one step for each phrase of those lines, so a phrase they do not cover fails the guard and a
    reworded line cannot slip past it."""
    pred = _doc_para(28, "Predicate", text)
    assert "prints exactly `staging_not_green <why>` plus LF on stdout and nothing on stderr" in pred, pred
    ej, rj = _doc_path("EJ", text), _doc_path("RJ", text)
    assert (ej, rj) == (K.World.EJ, K.World.RJ), (ej, rj)
    m = re.fullmatch(r"\| PREP \| `QO --repo REPO ([^`]+)` \|", _doc_line("| PREP | ", text))
    assert m and m.group(1).split(" ") == S + ["prepare"], "the doc's PREP row changed its shape"
    prep, g1 = ["qox"] + S + ["prepare"], [["g1"]]
    assert "adds one `staging` row with status pass" in _doc_line("| G1 | ", text)
    assert "HP(m) = B1, the fake driver in mode m, then HPR" in _doc_line("- HPR = ", text)
    then = {"the reword": [["cf", REWORD]], "B2": [["b2"]], "EJ deleted": [["rm", ej]],
            "one byte appended to RJ": [["append", rj, "\n"]]}

    def case(label, setup, result, act=None):
        return {"label": label, "setup": setup, "act": act or prep, "result": result}

    def hp(mode):
        return [["build"], ["driver", mode], ["hpr"]]

    def widget(words):  # the doc's `LG ... --status <s> --input CF`: the status it names, the command the lane writes
        w = words.split(" ")
        st = w[w.index("--status") + 1]
        assert w == lgw_words(st), w
        return st

    out, bullet = {}, (lambda letter: _doc_bullet(28, letter, text))
    m = re.fullmatch(r"- 28a fresh REPO → `staging_not_green (\w+)`\. Separately, only `LG --repo REPO ([^`]+)` → "
                     r"`staging_not_green (\w+)`\.", bullet("a"))
    assert m, bullet("a")
    out["a"] = [case("fresh REPO", [], m.group(1)), case("LG widget", [["lgw", widget(m.group(2))]], m.group(3))]
    m = re.fullmatch(r"- 28b B1, the fake driver ([\w-]+), GS \(a fail row\) → `staging_not_green (\w+)`\.", bullet("b"))
    assert m and GS_OF[m.group(1)] == "fail", bullet("b")
    fail = [["build"], ["driver", m.group(1)], ["gsx", "fail"]]
    out["b"] = [case("28b", fail, m.group(2))]
    b = bullet("c")
    clauses, results = b[len("- 28c "):].rstrip(".").split("; "), _doc_results(b)
    assert len(clauses) == len(results) == 4, b
    out["c"] = []
    for clause, why in zip(clauses, results):
        m = re.fullmatch(r"G1, then (.+?) → .*", clause)
        assert m and m.group(1) in then, "28c: no step for the phrase in %r" % clause
        out["c"].append(case(m.group(1), g1 + then[m.group(1)], why))
    m = re.fullmatch(r"- 28d HP\(([\w-]+)\): the four stored hashes match the disk and only the build ids differ → "
                     r"`staging_not_green (\w+)`\.", bullet("d"))
    assert m, bullet("d")
    out["d"] = [case("HP(%s)" % m.group(1), hp(m.group(1)), m.group(2))]
    b = bullet("e")
    modes, results = re.findall(r"HP\(([\w-]+)\) →", b), _doc_results(b)
    assert len(modes) == len(results) == 2, b
    out["e"] = [case("HP(%s)" % x, hp(x), why) for x, why in zip(modes, results)]
    m = re.fullmatch(r"- 28f order: 28b, then the reword → `(\w+)`; HP\(([\w-]+)\), then the reword → `(\w+)`\.",
                     bullet("f"))
    assert m, bullet("f")
    out["f"] = [case("28b + reword", fail + then["the reword"], m.group(1)),
                case("HP(%s) + reword" % m.group(2), hp(m.group(2)) + then["the reword"], m.group(3))]
    m = re.fullmatch(r"- 28g latest row: G1, then the fake driver ([\w-]+) and GS → `(\w+)`; 28b, then the fake driver "
                     r"([\w-]+) and GS → exit 0; G1, then `LG --repo REPO ([^`]+)` → exit 0\.", bullet("g"))
    assert m, bullet("g")
    first, why, second, st = m.group(1), m.group(2), m.group(3), widget(m.group(4))
    assert why == "failed" and GS_OF[first] == "fail" and GS_OF[second] == "pass" and st == "fail", bullet("g")
    out["g"] = [case("G1 + fail row", g1 + [["driver", first], ["gsx", "fail"]], why),
                case("28b + pass row", fail + [["driver", second], ["gsx", "pass"]], "ok"),
                case("G1 + widget fail", g1 + [["lgw", st]], "ok")]
    m = re.fullmatch(r"- 28h G1, PREP, then `RUN\((\d+)\)/(QA-ACME-0\d\.png)` rewritten in place as `(\w+)` plus LF, PREP "
                     r"again → both exit 0 with byte-equal stdout \(prepare re-hashes EJ, not each file\)\.", bullet("h"))
    assert m, bullet("h")
    run = _doc_path("RUN(n)", text).replace("<n>", m.group(1)).rstrip("/")
    out["h"] = [case("evidence file moved", g1 + [["prep"], ["write", run + "/" + m.group(2), m.group(3) + "\n"]], "ok",
                     act=["p28h"])]
    assert bullet("i") == "- 28i every row above: QO's no-write snapshot unchanged across the PREP call, so Δ(staging) = 0."
    out["i"] = [case("G1, PREP", g1, "ok")]  # the doc names no case of its own: the lane's one row is a clear run
    return out


def _rows28_named(paren, cases):
    """The rows a `(...)` of the doc's 28 Mutants list names, as (letter, index among the lane's rows of that letter,
    the reason that row must refuse with, or None where it must exit 0)."""
    m = re.fullmatch(r"28([a-z])'s (first|second) case exits 0", paren)
    if m:
        return [(m.group(1), ("first", "second").index(m.group(2)), None)]
    m = re.fullmatch(r"28([a-z])'s (first|second) case exits 2 with `staging_not_green ([a-z_]+)`", paren)
    if m:
        return [(m.group(1), ("first", "second").index(m.group(2)), m.group(3))]
    m = re.fullmatch(r"28([a-z])'s second PREP exits 2 with `staging_not_green ([a-z_]+)`", paren)
    if m:  # 28h: its one row runs both PREP calls, and the second one refuses
        assert len(cases[m.group(1)]) == 1, paren
        return [(m.group(1), 0, m.group(2))]
    m = re.fullmatch(r"28([a-z])'s (.+) cases exit 0", paren)
    if m:
        words = re.split(r", | and ", m.group(2))
        got = [(m.group(1), i, None) for i, c in enumerate(cases[m.group(1)]) for w in words
               if c["label"] == w or c["label"].startswith(w + " ") or c["label"].endswith(" " + w)]
        assert len(got) == len(words) == len(set(got)), (paren, got)
        return got
    m = re.fullmatch(r"28([a-z]) exits 0", paren)
    if m:
        return [(m.group(1), i, None) for i in range(len(cases[m.group(1)]))]
    m = re.fullmatch(r"28([a-z]): .+", paren)
    if m:  # 28i: its one row, with no exit code; the caller reads the change list and the facts the words give
        return [(m.group(1), 0, None)]
    m = re.fullmatch(r"HP\(([\w-]+)\) exits 0", paren)
    if m:
        got = [(x, i, None) for x, cs in cases.items() for i, c in enumerate(cs) if c["label"] == "HP(%s)" % m.group(1)]
        assert len(got) == 1, (paren, got)
        return got
    raise AssertionError("the doc's 28 Mutants list holds a parenthesis this guard has no reading for: %r" % (paren,))


def test_claim_28_rows_pin_the_docs_setups_argv_literals_and_the_rows_each_mutant_names():
    """@claim C-STAGE-28
    each stored row of 28a to 28i runs the setup the doc's Check line gives it, in the doc's order (a fresh REPO, the
    widget command, B1 with the fake driver and GS, G1 with the reword, B2, EJ deleted or one byte added to RJ, the
    four HP rows, the order pairs, the latest-row cases, the moved evidence file), with the argv of the doc's PREP row
    (28h: the second PREP of its own act); every refusal expects exit 2, the doc's one stdout line and an empty
    stderr, every clear row exit 0 with no refusal word, every row an unchanged snapshot; the rows each B_f mutant's
    parenthesis names hold that mutant with the effect it states (exit 0, the refusal it prints, or 28i's ledger and MT
    change), and every refusal row holds the reason printed on stderr; the claim holds no row beside those."""
    cases = _doc28_cases()
    assert sorted(cases) == list("abcdefghi"), sorted(cases)
    refusals = []
    for letter in "abcdefghi":
        rows, want = _rows_of(28, letter), cases[letter]
        assert want and len(rows) == len(want), (letter, [r["name"] for r in rows], [c["label"] for c in want])
        for r, c in zip(rows, want):
            assert r["act"] == c["act"], (r["name"], r["act"], c["act"])
            assert r["setup"] == c["setup"], (r["name"], r["setup"], c["setup"])
            fl = {"staging_delta": 0, "mt_present": False}  # what the lane's reading adds to the doc's words (Δ(staging) = 0)
            if letter == "h":
                exp = {"exit": 0, "unchanged": True, "fields": {"first_exit_0": True, "same_stdout": True}}
            elif c["result"] == "ok":  # the doc's `exit 0`; the list and its last line are claim 29's words
                exp = {"exit": 0, "no_text": "staging_not_green", "contains": ["list_sha256 "], "unchanged": True,
                       "fields": dict(fl, **({"ledger_ops_unchanged": True} if letter == "i" else {}))}
            else:
                exp = {"exit": 2, "stdout": "staging_not_green %s\n" % c["result"], "stderr_empty": True,
                       "unchanged": True, "fields": fl}
                refusals.append((r, c["result"]))
            assert r["exp"] == exp, (r["name"], r["exp"], exp)
    assert len(SCEN[_claim(28)]["rows"]) == sum(len(v) for v in cases.values()) + len(THIN28), [r["name"] for r in SCEN[_claim(28)]["rows"]]
    assert len(refusals) == 13, [r["name"] for r, _ in refusals]
    clauses = _doc_mutant_clauses(28)
    assert len(clauses) == len(DOC_MUTANTS[28]) == 11, clauses
    for clause, (words, names) in zip(clauses, DOC_MUTANTS[28]):
        assert words in clause, (clause, words)
        if " (" not in clause:  # a clause with no parenthesis names every refusal row: the reason on stderr
            assert names == ["reason_on_stderr"] and clause.endswith("the reason printed on stderr"), (clause, names)
            for r, why in refusals:
                hit = [b["obs"] for b in r["bad"] if b["mutant"] in names]
                assert len(hit) == 1 and (hit[0]["rc"], hit[0]["out"], hit[0]["err"]) == (
                    2, "", "staging_not_green %s\n" % why), (r["name"], hit)
            continue
        assert clause.endswith(")"), clause
        paren = clause[clause.index(" (") + 2:-1]
        for letter, i, why in _rows28_named(paren, cases):
            r = _rows_of(28, letter)[i]
            hit = [b["obs"] for b in r["bad"] if b["mutant"] in names]
            assert len(hit) == 1, (clause, r["name"], hit)
            h = hit[0]
            if letter == "i":  # 28i has no exit code: each path the words name is in the change list, the facts hold
                for path in re.findall(r"`([^`]+)`", paren):
                    assert ["file", "repo/" + path] in h["changed"], (clause, h)
                m = re.search(r"Δ\(staging\) is (\d+)", paren)
                assert m is None or h["fields"]["staging_delta"] == int(m.group(1)), (clause, h)
                assert "appears" not in paren or h["fields"]["mt_present"] is True, (clause, h)
            elif why is None:
                assert h["rc"] == 0, (clause, r["name"], hit)
            else:  # a refusal printed in the clean row's place: exit 2 and the doc's one stdout line
                assert (h["rc"], h["out"]) == (2, "staging_not_green %s\n" % why), (clause, r["name"], hit)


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
