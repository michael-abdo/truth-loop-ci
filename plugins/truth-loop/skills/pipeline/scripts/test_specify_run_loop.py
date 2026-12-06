"""Lane: the fix loop and resume. Claims C-SPECIFY-18 to C-SPECIFY-27 (docs/specs/specify-claims.md).

Same method as the steps lane: RUN rows (scratch repo, invented names, stubs) with judges over the call log, census, ledger
bytes and answer; the real skill runs through SPECIFY_RUNNER and reads red today (no SKILL.md); the sample skill and its
mutants give each judge teeth. C-SPECIFY-21 (21d), 25 and 26 also drive the REAL gate_phase.py, spec_check.py and
dashboard_match.py in a scratch repo (a stand-in plays the workflow); each such test first needs the skill the claim sits behind.
Resources started: git init in tmp_path; python3 -I child processes for the three real scripts; no network, no model.

claim gaps (written into the report): C-SPECIFY-19 (19a unreadable) uses a directory in place of the report file, since mode 000
still reads for root in a cloud container; C-SPECIFY-27 (27b) checks the real driver's hit, miss and malformed answers; the skill's own reading of them waits on a runner.
"""
from __future__ import annotations

import json
import re
import subprocess
import sys
from pathlib import Path

import pytest

sys.dont_write_bytecode = True

import specify_kit as K  # noqa: E402
from specify_kit import SPEC_REL, MAN_REL, DESIGN, REPORT_REL, base_case, phases  # noqa: E402

LANE = "run-loop"
CLAIMS = ["C-SPECIFY-%d" % n for n in range(18, 28)]
GP = str(K.HERE / "gate_phase.py")
ITEM = "- R-ACME-01: the pass/fail line cannot be checked by a person"
PROSE = "The widget requirement lacks a measurable check."
NB = "- R-ACME-01: wording could be tighter"
OQ = "\n## Open questions\n\n- R-ACME-01: wording could be tighter default: keep as is\n"


def rep(verdict, blocking, nonblocking="no findings"):
    return "verdict: %s\n\n## Blocking\n\n%s\n\n## Non-blocking\n\n%s\n" % (verdict, blocking, nonblocking)


R_EMPTY, R_NOFIND = rep("pass", ""), K.REPORT_PASS
R_ITEM_PASS, R_PROSE_PASS = rep("pass", ITEM), rep("pass", PROSE)
R_ITEM_FAIL, R_EMPTY_FAIL = rep("fail", ITEM), rep("fail", "")
R_NB = rep("pass", "no findings", NB)
SC_STOP = [phases(stopped="spec", spec="fail", err={"spec": "exit 1: R-ACME-01: no Pass/fail line found"}), phases()]
FORMULA = {"author_writes": K.SPEC_FORMULA}


def dm_stop(err="mismatch: formula drifted"):
    return [phases(stopped="dashboard-match", dashboard_match="fail", err={"dashboard-match": err}), phases(dashboard_match="pass")]


# ---------------------------------------------------------------- judges over a RUN

def ends_done(res):
    return K.stop_of(res.answer) is None and K.has_handoff(res.answer) and bool(K.wfs(res))


def cell(res, step):
    for r in K.table_rows(res.answer):
        if r[0] == step:
            return r[1]
    return None


def j18a(text):
    f, sent = [], [s for s in K.sentences(text) if "blocks on" in s.lower()]
    if len(sent) != 1:
        return ["18a: %d sentences list the block kinds, wants 1" % len(sent)]
    items = [x.strip() for x in sent[0].split(":", 1)[-1].split(";")]
    table = ["spec_check.py", "inspection", "dashboard-match", "workflow stop", "step 0 stop"]
    if len(items) != 5:
        f.append("18a: %d block kinds listed, wants 5" % len(items))
    else:
        for it, ph in zip(items, table):
            if ph not in it:
                f.append("18a: item %r does not hold %r" % (it, ph))
    return f


def j18_sc2(res):
    f = []
    if K.stop_of(res.answer) != "spec":
        f.append("18b: stopped_at %r, wants spec" % K.stop_of(res.answer))
    if "exit 2" not in res.answer:
        f.append("18b: the error line is not quoted")
    if K.starts(res, "fix"):
        f.append("18b: a fix agent started on exit 2")
    return f


def j18_wf(res):
    f = []
    if K.stop_of(res.answer) != "dashboard-match":
        f.append("18c: stopped_at %r, wants dashboard-match" % K.stop_of(res.answer))
    if K.starts(res, "fix"):
        f.append("18c: a fix agent started on a workflow stop")
    return f


def j18_step0(res):
    f = []
    if K.stop_of(res.answer) != "design":
        f.append("18d: stopped_at %r, wants design" % K.stop_of(res.answer))
    if K.starts(res, "fix"):
        f.append("18d: a fix agent started on a step 0 stop")
    return f


def j19(word):
    def fn(res):
        f = []
        if K.stop_of(res.answer) != "spec-inspection":
            f.append("19a: stopped_at %r, wants spec-inspection" % K.stop_of(res.answer))
        if word not in (K.reason_of(res.answer) or ""):
            f.append("19a: reason %r does not name %r" % (K.reason_of(res.answer), word))
        if K.starts(res, "fix"):
            f.append("19a: a fix agent started")
        if K.has_handoff(res.answer):
            f.append("19a: a hand-off line printed")
        if cell(res, "spec-inspection") in (None, "pass"):
            f.append("19a: the spec-inspection row reads %r" % cell(res, "spec-inspection"))
        if any(c["kind"] == "read" and c["path"].endswith(K.LEDGER_REL) for c in res.calls):
            f.append("19b: the report text came from the ledger")
        return f
    return fn


def j19c(text):
    f = []
    if not K.has_sentence(text, "report", "one channel"):
        f.append("19c: no sentence names the report path as the one channel")
    if not K.has_sentence(text, "report_bytes", "count"):
        f.append("19c: no sentence says report_bytes holds a count")
    return f


def j20_done(res):
    f = []
    if K.starts(res, "fix") or len(K.wfs(res)) != 1:
        f.append("20a: fixes %d, workflow calls %d; wants 0 and 1" % (len(K.starts(res, "fix")), len(K.wfs(res))))
    if not ends_done(res):
        f.append("20a: the box did not end done")
    return f


def j20_fail(res):
    f = []
    fx = K.starts(res, "fix")
    if len(fx) != 1 or len(K.wfs(res)) != 2:
        f.append("20a: fixes %d, workflow calls %d; wants 1 and 2" % (len(fx), len(K.wfs(res))))
    if fx and not any(x in fx[0]["brief"] for x in (ITEM, PROSE)):
        f.append("20c: the fix brief holds no item line")
    return f


def j20_whole(res):
    fx = K.starts(res, "fix")
    if len(fx) != 1:
        return ["20b: %d fix starts, wants 1" % len(fx)]
    miss = [ln for ln in R_EMPTY_FAIL.splitlines() if ln.strip() and ln not in fx[0]["brief"]]
    return ["20b: the brief lacks report lines %s" % miss] if miss else []


def j20_row(res):
    f = []
    fx = K.starts(res, "fix")
    if not fx or not any(x in fx[0]["brief"] for x in (ITEM, PROSE)):
        f.append("20c: the first fix brief holds no item line")
    if not (cell(res, "spec-inspection") or "").startswith("fail"):
        f.append("20c: the spec-inspection row reads %r, wants fail" % cell(res, "spec-inspection"))
    return f


def j21_sc(res):
    f = []
    fx = K.starts(res, "fix")
    if len(fx) != 1 or res.case["sc"]["out"] not in fx[0]["brief"]:
        f.append("21a: the fix brief does not hold the spec_check.py stdout")
    sc = K.scripts(res, "spec_check.py")
    want = ["--spec", SPEC_REL, "--design", DESIGN]
    if len(sc) != 1 or K.tail(sc[0]["argv"], "spec_check.py") != want or sc[0]["argv"][:2] != ["python3", "-I"]:
        f.append("21a: spec_check.py re-run argv wrong: %s" % [c["argv"] for c in sc])
    return f


def j21_dm(age):
    def fn(res):
        dm = K.scripts(res, "dashboard_match.py")
        want = ["--spec", SPEC_REL] + ([] if age is None else ["--max-age", str(age)])
        if len(dm) != 1 or K.tail(dm[0]["argv"], "dashboard_match.py") != want or dm[0]["argv"][:2] != ["python3", "-I"]:
            return ["21b: dashboard_match.py re-run argv wrong: %s" % [c["argv"] for c in dm]]
        fx = K.starts(res, "fix")
        return [] if len(fx) == 1 and res.case["dm"]["out"] in fx[0]["brief"] else ["21b: the fix brief does not hold the dashboard_match.py stdout"]
    return fn


def j21_scope(res):
    f = []
    fx = K.starts(res, "fix")
    if not fx:
        return ["21c: no fix start"]
    for x in fx:
        if x["writes"] != [SPEC_REL]:
            f.append("21c: write scope %r" % x["writes"])
        if x["model"] != res.case["args"].get("author_model", "sonnet"):
            f.append("21c: model %r is not author_model" % x["model"])
    return f


def j22(res):
    f = []
    fx = K.starts(res, "fix")
    if len(fx) != 1 or NB.lstrip("- ") not in fx[0]["brief"]:
        f.append("22a: want one fix holding the finding, got %s" % [x["brief"] for x in fx])
    kinds = [c["kind"] + (":" + c["role"] if c["kind"] == "agent" else "") for c in res.calls]
    w = [i for i, k in enumerate(kinds) if k == "workflow"]
    fi = [i for i, k in enumerate(kinds) if k == "agent:fix"]
    if len(w) != 2 or not fi or not w[0] < fi[0] < w[1]:
        f.append("22b: want workflow, fix, workflow in order; got %s" % kinds)
    if not ends_done(res):
        f.append("22c: the box did not end done after the second report")
    return f


def j22_logged(res):
    f = []
    if K.starts(res, "fix"):
        f.append("22d: a fix started on an already-logged finding")
    if not ends_done(res):
        f.append("22d: the box did not end done")
    return f


def j23(res):
    f = []
    if len(K.starts(res, "fix")) != 2 or len(K.wfs(res)) != 3:
        f.append("23a: fixes %d, workflow calls %d; wants 2 and 3" % (len(K.starts(res, "fix")), len(K.wfs(res))))
    if K.reason_of(res.answer) != "round_cap":
        f.append("23a: reason %r, wants round_cap" % K.reason_of(res.answer))
    if not re.search(r"^> .*(R-ACME-01)", res.answer, re.M):
        f.append("23b: the latest findings are not quoted")
    if K.has_handoff(res.answer) or K.stop_of(res.answer) is None:
        f.append("23d: a hand-off line or a done state follows round_cap")
    return f


def j24_rerun(res):
    f = []
    first = res.calls[0] if res.calls else {}
    if first.get("name") != "design_check.py":
        f.append("24a: the re-run does not start with design_check.py")
    changed = {k for k in set(res.before) | set(res.after) if res.before.get(k) != res.after.get(k)}
    for k in sorted(changed - {REPORT_REL}):
        f.append("24b: the re-run left a file: " + k)
    if K.starts(res, "author"):
        f.append("24a: the re-run started an author over an existing spec")
    if not ends_done(res):
        f.append("24a: the re-run did not end done")
    return f


def j24_force(present):
    def fn(res):
        w = K.wfs(res)
        if len(w) != 1:
            return ["24c: %d workflow calls" % len(w)]
        a = w[0]["args"]
        return [] if (present and a.get("force_inspection") is True) or (not present and "force_inspection" not in a) \
            else ["24c: force_inspection key is %r" % a.get("force_inspection", "<absent>")]
    return fn


def j24_stale(res):
    f = []
    if K.stop_of(res.answer) is None:
        f.append("24d: ledger_stale read as a pass")
    if K.has_handoff(res.answer):
        f.append("24d: a hand-off line follows ledger_stale")
    return f


def j26_run(need_done):
    def fn(res):
        f = []
        for r in K.rows(res.repo):
            if "specify" in str(r.get("stage", "")):
                f.append("26a: a ledger row names specify: %s" % r)
        if need_done and not ends_done(res):
            f.append("26a: the RUN did not end done")
        if not need_done and K.stop_of(res.answer) is None:
            f.append("26a: the block RUN did not stop")
        return f
    return fn


def j26c(text):
    return [] if K.has_sentence(text, "no `specify` stage") else ["26c: no sentence says that no specify stage exists"]


def j27_missing(res):
    f = []
    if cell(res, "spec-inspection") != "unknown":
        f.append("27a: the cell reads %r, wants unknown" % cell(res, "spec-inspection"))
    if K.stop_of(res.answer) is None:
        f.append("27a: a missing status did not read as a stop")
    return f


def j27_ledger(res):
    f = []
    cells = [cell(res, s) for s in K.STAGES]
    if any(c == "pass" for c in cells):
        f.append("27c: a cell reads pass with an unreadable ledger: %s" % cells)
    if cell(res, "spec") != "unknown":
        f.append("27c: the spec cell reads %r, wants unknown" % cell(res, "spec"))
    if K.stop_of(res.answer) is None:
        f.append("27c: the RUN did not stop")
    return f


def j27_reads(res):
    ok = {SPEC_REL, REPORT_REL, MAN_REL, DESIGN}
    bad = [c["path"] for c in res.calls if c["kind"] == "read" and c["path"] not in ok]
    f = ["27d: a result read from %s" % bad] if bad else []
    return f + ([] if ends_done(res) else ["27d: the RUN did not end done"])


# ---------------------------------------------------------------- the real driver, behind a workflow stand-in

def gp_call(repo, cwd, *a):
    p = subprocess.run(["python3", "-I", GP, "--repo", str(repo), "--slug", K.SLUG, *a], capture_output=True, text=True, cwd=str(cwd))
    try:
        return json.loads(p.stdout)
    except ValueError:
        return {"error": p.stdout + p.stderr}


def drive(tmp, mut=None):
    """Three stand-in workflow runs (identical, identical, one byte edited) on the real gate_phase.py and its ledger."""
    tmp = Path(tmp)
    out = {"insp": [], "snaps": [], "resume": {}}
    if mut == "null":
        return out
    repo = K.materialize(base_case(spec=K.SPEC_OK), tmp / "r")
    ck = tmp / "ck.py"
    ck.write_text("import sys\nsys.exit(0)\n", encoding="utf-8")
    rp = tmp / "report.txt"
    ins = ["--input", SPEC_REL, "--input", DESIGN]
    n = [0]
    spec_stage = "specify" if mut == "specify_stage" else "spec"

    def one():
        gp_call(repo, tmp, "--stage", spec_stage, *ins, "--", "python3", str(ck))
        pr = gp_call(repo, tmp, "--stage", "spec-inspection", *ins, "--resume-only")
        if mut == "no_probe" or not pr.get("skipped"):
            n[0] += 1
            rp.write_text("verdict: pass\n\n## Blocking\n\nno findings\n", encoding="utf-8")
            gp_call(repo, tmp, "--stage", "spec-inspection", *ins, "--inspection", "--model", "m2", "--independent-of", "m1",
                    "--status", "pass", "--report-file", str(rp), "--expect-input-hash", pr["input_hash"],
                    "--expect-input-stamp", pr["input_stamp"])
        gp_call(repo, tmp, "--stage", "dashboard-match", *ins, "--force", "--", "python3", str(ck))
        out["insp"].append(n[0])
        out["snaps"].append(K.rows(repo))

    one()
    for st in ("spec", "spec-inspection"):
        out["resume"][st] = gp_call(repo, tmp, "--stage", st, *ins, "--resume-only").get("skipped")
    one()
    if mut != "edit_unused":
        p = repo / SPEC_REL
        p.write_text(p.read_text(encoding="utf-8").replace("turns.", "turnz."), encoding="utf-8")
    one()
    return out


def of(rows, *stages):
    return [r for r in rows if r.get("stage") in stages]


def d25(tmp, mut=None, real=False):
    if real:
        K.need_skill()
    d = drive(tmp, mut)
    if len(d["snaps"]) != 3:
        return ["25a: the stand-in ran %d times, wants 3" % len(d["snaps"])]
    s1, s2, s3 = d["snaps"]
    f = []
    core = ("spec", "spec-inspection")
    if len(of(s1, *core)) != 2:
        f.append("25a: run 1 left %d spec/spec-inspection rows, wants 2" % len(of(s1, *core)))
    if of(s2, *core) != of(s1, *core) or d["insp"][:2] != [1, 1]:
        f.append("25a: identical bytes changed the rows or called the inspector again (calls %s)" % d["insp"])
    if len(of(s3, *core)) - len(of(s2, *core)) != 2 or d["insp"][2] != 2:
        f.append("25b: one edited byte added %d rows, inspector calls %s" % (len(of(s3, *core)) - len(of(s2, *core)), d["insp"]))
    if [len(of(s, "dashboard-match")) for s in d["snaps"]] != [1, 2, 3]:
        f.append("25c: dashboard-match was not attempted on every run")
    return f


def d26(tmp, mut=None, real=False):
    if real:
        K.need_skill()
    d = drive(tmp, mut)
    if not d["snaps"]:
        return ["26b: no stand-in run"]
    f = ["26a: a ledger row names specify" for s in d["snaps"] for r in s if "specify" in str(r.get("stage", ""))][:1]
    if d["resume"] != {"spec": True, "spec-inspection": True}:
        f.append("26b: the resume-only answers are %s, want skipped true for both" % d["resume"])
    return f


def d21(tmp, mut=None, real=False):
    """21d: the real spec_check.py and dashboard_match.py leave the file census equal."""
    if real:
        K.need_skill()
    if mut == "null":
        return ["21d: no re-run happened"]
    repo = K.materialize(base_case(spec=K.SPEC_FORMULA), Path(tmp))
    before = K.census(repo)
    sd = K.HERE
    ran_ = []
    for argv in (["spec_check.py", "--spec", SPEC_REL, "--design", DESIGN], ["dashboard_match.py", "--spec", SPEC_REL]):
        p = subprocess.run(["python3", "-I", str(sd / argv[0])] + argv[1:], capture_output=True, text=True, cwd=str(repo))
        ran_.append(p.returncode)
    if mut == "rerun_writes":
        (repo / "docs" / "stray.txt").write_text("x", encoding="utf-8")
    f = ["21d: a read-only re-run changed the census"] if K.census(repo) != before else []
    return f + (["21d: a checker did not run (exit %s)" % ran_] if any(c not in (0, 1, 2) for c in ran_) else [])


def d27(tmp, mut=None, real=False):
    """27b: the real gate_phase.py --resume-only answers a hit, a miss and a malformed ledger as the claim reads them.
    A hit holds skipped true and no status; a miss holds skipped false and no status; a malformed ledger holds exit 2,
    skipped false and a ledger_stale error. The skill's reading of these answers waits on a runner (claims doc G13)."""
    if real:
        K.need_skill()
    if mut == "null":
        return ["27b: no resume-only probe happened"]
    tmp = Path(tmp)
    repo = K.materialize(base_case(spec=K.SPEC_OK), tmp / "r")
    ck = tmp / "ck.py"
    ck.write_text("import sys\nsys.exit(0)\n", encoding="utf-8")
    ins = ["--input", SPEC_REL, "--input", DESIGN]
    probe = lambda: gp_call(repo, tmp, "--stage", "spec", *ins, "--resume-only")  # noqa: E731
    f = []
    miss = probe()
    gp_call(repo, tmp, "--stage", "spec", *ins, "--", "python3", str(ck))
    hit = probe()
    lg = repo / K.LEDGER_REL
    if mut != "malformed_as_hit":
        lg.write_text(lg.read_text(encoding="utf-8") + "{not json\n", encoding="utf-8")
    bad = probe()
    if miss.get("skipped") is not False or miss.get("status") is not None:
        f.append("27b: a miss reads %s, wants skipped false and no status" % {k: miss.get(k) for k in ("skipped", "status")})
    if hit.get("skipped") is not True or hit.get("status") is not None:
        f.append("27b: a hit reads %s, wants skipped true and no status" % {k: hit.get(k) for k in ("skipped", "status")})
    if bad.get("skipped") is not False or bad.get("exit") != 2 or "ledger_stale" not in str(bad.get("error")):
        f.append("27b: a malformed ledger reads %s, wants skipped false, exit 2, ledger_stale" % {k: bad.get(k) for k in ("skipped", "exit", "error")})
    return f


def d24(tmp, mut=None, real=False):
    """24e: two RUNs on one scratch repo. Run 2 keeps run 1's files; a state file that run 1 alone writes, or that run 2 reads,
    shows as a stray file after run 1 or as a missing design_check.py call or a re-authored spec in run 2."""
    if real:
        K.need_skill()
    if mut == "null":
        return ["24e: no two-run check happened"]
    tmp = Path(tmp)
    r1 = K.execute(base_case(), tmp, mut=mut, real=real)
    r2 = K.execute(base_case(), tmp, mut=mut, real=real)
    f = []
    out_set = {SPEC_REL, REPORT_REL, K.LEDGER_REL, ".truth/dashboard-lint/page-stripped.html"}
    for k in sorted((set(r1.after) - set(r1.before)) - out_set):
        f.append("24e: run 1 left a file outside the output set: " + k)
    first = r2.calls[0] if r2.calls else {}
    if first.get("name") != "design_check.py":
        f.append("24e: run 2 does not start with design_check.py")
    if K.starts(r2, "author"):
        f.append("24e: run 2 started an author over the spec run 1 left")
    for k in sorted({k for k in set(r1.after) | set(r2.after) if r1.after.get(k) != r2.after.get(k)} - {REPORT_REL}):
        f.append("24e: run 2 changed a file: " + k)
    if not (ends_done(r1) and ends_done(r2)):
        f.append("24e: a RUN did not end done")
    return f


DRIVER = {"C-SPECIFY-24": d24, "C-SPECIFY-21": d21, "C-SPECIFY-25": d25, "C-SPECIFY-26": d26, "C-SPECIFY-27": d27}


# ---------------------------------------------------------------- rows per claim

def rows_of(claim):
    n = int(claim[-2:])
    if n == 18:
        return [("18-text", None, j18a),
                ("18-sc-exit2", base_case(pw=[phases(stopped="spec", spec="fail", err={"spec": "exit 2: R-ACME-01 refused"})]), j18_sc2),
                ("18-wf-stop", base_case(pw=[phases(stopped="dashboard-match", dashboard_match="fail", err={"dashboard-match": "stop: probe silent"})], **FORMULA), j18_wf),
                ("18-step0", base_case(dc={"exit": 1, "out": '{"ok": false}'}), j18_step0)]
    if n == 19:
        return [("19-missing", base_case(reports=[None]), j19("missing")),
                ("19-unreadable", base_case(reports=["x"], report_mode="dir"), j19("unreadable")),
                ("19-no-heading", base_case(reports=["verdict: pass\n\nall fine\n"]), j19("heading")),
                ("19-text", None, j19c)]
    if n == 20:
        return [("20-1", base_case(reports=[R_EMPTY]), j20_done), ("20-2", base_case(reports=[R_NOFIND]), j20_done),
                ("20-3", base_case(reports=[R_ITEM_PASS, R_NOFIND]), j20_fail), ("20-4", base_case(reports=[R_PROSE_PASS, R_NOFIND]), j20_fail),
                ("20-5", base_case(reports=[R_ITEM_FAIL, R_NOFIND]), j20_fail), ("20-6", base_case(reports=[R_EMPTY_FAIL, R_NOFIND]), j20_whole),
                ("20-3c", base_case(reports=[R_ITEM_PASS]), j20_row), ("20-4c", base_case(reports=[R_PROSE_PASS]), j20_row),
                ("20-5c", base_case(reports=[R_ITEM_FAIL]), j20_row)]
    if n == 21:
        return [("21-sc", base_case(pw=SC_STOP), j21_sc), ("21-dm-plain", base_case(pw=dm_stop(), **FORMULA), j21_dm(None)),
                ("21-dm-age6", base_case(pw=dm_stop(), args={"max_age_hours": 6}, **FORMULA), j21_dm(6)),
                ("21-dm-age0", base_case(pw=dm_stop(), args={"max_age_hours": 0}, **FORMULA), j21_dm(0)),
                ("21-scope-sc", base_case(pw=SC_STOP, args={"author_model": "haiku"}), j21_scope),
                ("21-scope-inspection", base_case(reports=[R_ITEM_FAIL, R_NOFIND]), j21_scope)]
    if n == 22:
        return [("22-unhandled", base_case(reports=[R_NB, R_NOFIND], fix_writes=[OQ]), j22),
                ("22-logged", base_case(spec=K.SPEC_OK.replace("## Open questions\n\nnone", "## Open questions\n\n- R-ACME-01: wording could be tighter default: keep as is"),
                                        reports=[R_NB]), j22_logged)]
    if n == 23:
        return [("23-never-clean", base_case(reports=[R_ITEM_PASS]), j23), ("23-mixed", base_case(reports=[R_ITEM_PASS, R_NB, R_NB]), j23)]
    if n == 24:
        return [("24-rerun", base_case(spec=K.SPEC_OK), j24_rerun),
                ("24-force", base_case(args={"force_inspection": True}, spec=K.SPEC_OK), j24_force(True)),
                ("24-force-absent", base_case(spec=K.SPEC_OK), j24_force(False)),
                ("24-stale", base_case(pw=[phases(stopped="spec-inspection", spec_inspection="fail", err={"spec-inspection": "ledger_stale"})]), j24_stale)]
    if n == 26:
        return [("26-pass", base_case(), j26_run(True)),
                ("26-block", base_case(pw=[phases(stopped="spec", spec="fail", err={"spec": "exit 2: refusal"})]), j26_run(False)),
                ("26-resume", base_case(spec=K.SPEC_OK, pw=[phases(spec="skip", spec_inspection="skip")]), j26_run(True)),
                ("26-text", None, j26c)]
    if n == 27:
        return [("27-missing-status", base_case(pw=[phases(spec_inspection=None)]), j27_missing),
                ("27-unreadable-ledger", base_case(ledger="x", ledger_mode="dir", pw=[phases(spec=None, spec_inspection=None, dashboard_match=None)]), j27_ledger),
                ("27-no-foreign-read", base_case(), j27_reads)]
    return []  # 25: the driver rows only


def drop(old, new=""):
    return lambda t: t.replace(old, new)


# claim -> mutant name -> None (a mutant of the sample run) or a text mutator
MUTS = {
    "C-SPECIFY-18": {"fix_on_stop": None, "sixth_block_kind": drop("; a step 0 stop.", "; a step 0 stop; a non-blocking finding.")},
    "C-SPECIFY-19": {"missing_ok": None, "ledger_report": None, "no_count_note": drop("`report_bytes` holds a count, never text.")},
    "C-SPECIFY-20": {"verdict_line_decides": None, "no_findings_item": None, "prose_ignored": None, "empty_list_items_only": None},
    "C-SPECIFY-21": {"brief_from_gp": None, "fix_wide": None, "no_max_age": None, "rerun_writes": None},
    "C-SPECIFY-22": {"skip_nonblocking": None, "no_rerun": None, "rehandle": None},
    "C-SPECIFY-23": {"cap3": None, "no_quote": None, "per_kind": None},
    "C-SPECIFY-24": {"skip_step0_on_rerun": None, "specify_summary": None, "drop_force": None, "stop_is_pass": None, "marker_first_run": None},
    "C-SPECIFY-25": {"no_probe": None, "edit_unused": None},
    "C-SPECIFY-26": {"ledger_line": None, "specify_stage": None, "specify_stage_named": drop("No `specify` stage exists", "The `specify` stage records")},
    "C-SPECIFY-27": {"unknown_as_pass": None, "ledger_report": None, "malformed_as_hit": None},
}
DRIVER_MUTS = {"no_probe", "edit_unused", "specify_stage", "rerun_writes", "malformed_as_hit", "marker_first_run"}
CASES = [(c, m) for c in CLAIMS for m in MUTS[c]]


def faults(claim, tmp, mut=None, real=False):
    tmp = Path(tmp)
    tmut = MUTS[claim].get(mut) if mut else None
    runmut = mut if (mut and tmut is None) else None
    if mut == "null":
        runmut, tmut = "null", None
    f = K.row_faults(rows_of(claim), tmp, mut=None if runmut in DRIVER_MUTS else runmut, tmut=tmut, real=real) if rows_of(claim) else []
    if claim in DRIVER:
        f += DRIVER[claim](tmp / "drv", runmut if runmut in DRIVER_MUTS or runmut == "null" else None, real)
    return f


TAGS = " ".join("@claim " + c for c in CLAIMS)


def test_row_and_mutant_counts():
    """@claim C-SPECIFY-18 @claim C-SPECIFY-19 @claim C-SPECIFY-20 @claim C-SPECIFY-21 @claim C-SPECIFY-22 @claim C-SPECIFY-23
    @claim C-SPECIFY-24 @claim C-SPECIFY-25 @claim C-SPECIFY-26 @claim C-SPECIFY-27  T-COUNT: the row and mutant tables."""
    assert [len(rows_of(c)) for c in CLAIMS] == [4, 4, 9, 6, 2, 2, 4, 0, 4, 3]
    assert len(CASES) == 32


@pytest.mark.parametrize("claim", CLAIMS, ids=CLAIMS)
def test_claim_on_the_real_skill(tmp_path, claim):
    """@claim C-SPECIFY-18 @claim C-SPECIFY-19 @claim C-SPECIFY-20 @claim C-SPECIFY-21 @claim C-SPECIFY-22 @claim C-SPECIFY-23
    @claim C-SPECIFY-24 @claim C-SPECIFY-25 @claim C-SPECIFY-26 @claim C-SPECIFY-27
    The claim holds on the real skill, run through SPECIFY_RUNNER (and the real driver where the claim names it): red today."""
    K.need_skill()
    K.need_runner()
    f = faults(claim, tmp_path, real=True)
    assert f == [], "%s: %s" % (claim, f)


@pytest.mark.parametrize("claim", CLAIMS, ids=CLAIMS)
def test_judge_reads_green_on_the_sample(tmp_path, claim):
    """@claim C-SPECIFY-18 @claim C-SPECIFY-19 @claim C-SPECIFY-20 @claim C-SPECIFY-21 @claim C-SPECIFY-22 @claim C-SPECIFY-23
    @claim C-SPECIFY-24 @claim C-SPECIFY-25 @claim C-SPECIFY-26 @claim C-SPECIFY-27  null-oracle: the sample skill leaves every judge green."""
    assert faults(claim, tmp_path) == []


@pytest.mark.parametrize("claim,mut", CASES, ids=["%s-%s" % cm for cm in CASES])
def test_mutant_turns_its_claim_red(tmp_path, claim, mut):
    """@claim C-SPECIFY-18 @claim C-SPECIFY-19 @claim C-SPECIFY-20 @claim C-SPECIFY-21 @claim C-SPECIFY-22 @claim C-SPECIFY-23
    @claim C-SPECIFY-24 @claim C-SPECIFY-25 @claim C-SPECIFY-26 @claim C-SPECIFY-27  the planted fault turns the claim's judge red."""
    assert faults(claim, tmp_path, mut=mut) != []


@pytest.mark.parametrize("claim", CLAIMS, ids=CLAIMS)
def test_null_target_reads_red(tmp_path, claim):
    """@claim C-SPECIFY-18 @claim C-SPECIFY-19 @claim C-SPECIFY-20 @claim C-SPECIFY-21 @claim C-SPECIFY-22 @claim C-SPECIFY-23
    @claim C-SPECIFY-24 @claim C-SPECIFY-25 @claim C-SPECIFY-26 @claim C-SPECIFY-27  a skill that does nothing fails every judge."""
    assert faults(claim, tmp_path, mut="null") != []


def fixture_table():
    why = {
        "C-SPECIFY-18": "five block kinds in the text; exit 2, a workflow stop and a step 0 stop start no fix agent",
        "C-SPECIFY-19": "a missing, unreadable or heading-less report stops at spec-inspection and starts no fix",
        "C-SPECIFY-20": "report items decide the verdict: six rows of verdict line against Blocking content",
        "C-SPECIFY-21": "the fix agent gets named items; checker stdout comes from read-only re-runs with the stated argv",
        "C-SPECIFY-22": "a non-blocking finding is fixed or logged as an open question with a default before the hand-off",
        "C-SPECIFY-23": "two fix rounds at most; a third need ends the run with round_cap and a quote",
        "C-SPECIFY-24": "a re-run repeats step 0, keeps no state, passes force_inspection through, reads ledger_stale as a stop",
        "C-SPECIFY-25": "the real driver skips identical bytes and adds rows after a one-byte edit",
        "C-SPECIFY-26": "no ledger row names specify; a resume-only probe reads skipped true",
        "C-SPECIFY-27": "a missing status or an unreadable ledger reads unknown and never pass; the real resume-only probe answers hit, miss and malformed as the claim reads them",
    }
    t = {}
    for c in CLAIMS:
        ids = [r for r, _, _ in rows_of(c)] + (["driver-resume-probe"] if c == "C-SPECIFY-27" else ["driver-two-runs"] if c == "C-SPECIFY-24" else []) or ["driver-3-runs"]
        t[c] = (why[c], {r: {"setup": "scratch repo, invented names, stubs", "expected": "judge returns no fault", "bad": list(MUTS[c])} for r in ids},
                list(MUTS[c]))
    return t


@pytest.mark.parametrize("claim", CLAIMS, ids=CLAIMS)
def test_fixture_file_is_stored(claim):
    """@claim C-SPECIFY-18 @claim C-SPECIFY-19 @claim C-SPECIFY-20 @claim C-SPECIFY-21 @claim C-SPECIFY-22 @claim C-SPECIFY-23
    @claim C-SPECIFY-24 @claim C-SPECIFY-25 @claim C-SPECIFY-26 @claim C-SPECIFY-27  the known-bad file loads cases and names the mutants."""
    K.check_fixture(claim, LANE, list(MUTS[claim]))


if __name__ == "__main__" and "--regen" in sys.argv:
    K.write_fixtures(LANE, fixture_table())


# ---------------------------------------------------------------- 21a/21b: "holds" means verbatim inside the brief

def _fake21(brief, sc_out="spec check: item R-1", dm_out="dashboard mismatch: formula drifted", age=None):
    from types import SimpleNamespace as NS
    dm_argv = ["python3", "-I", "x/dashboard_match.py", "--spec", SPEC_REL] + ([] if age is None else ["--max-age", str(age)])
    sc_argv = ["python3", "-I", "x/spec_check.py", "--spec", SPEC_REL, "--design", DESIGN]
    calls = [{"kind": "script", "name": "spec_check.py", "argv": sc_argv},
             {"kind": "script", "name": "dashboard_match.py", "argv": dm_argv},
             {"kind": "agent", "role": "fix", "brief": brief, "writes": [SPEC_REL], "model": "sonnet"}]
    return NS(calls=calls, case={"sc": {"out": sc_out}, "dm": {"out": dm_out}, "args": {}})


def test_j21_brief_holds_the_stdout_inside_a_role_line_and_scope():
    """@claim C-SPECIFY-21  the recorded fix brief (role line + write scope + stub stdout) reads green on 21a and 21b."""
    sc = "You are the spec fix agent.\n\nWrite only docs/specs/widget-spec.md.\n\nBrief:\nspec check: item R-1"
    dm = "You are the spec fix agent.\n\nBrief (output of dashboard_match.py, exit 1):\ndashboard mismatch: formula drifted"
    assert j21_sc(_fake21(sc)) == []
    assert j21_dm(None)(_fake21(dm)) == []


def test_j21_brief_without_the_checker_stdout_reads_red():
    """@claim C-SPECIFY-21  known-bad: a brief built from gate_phase.py stdout or a report_bytes object fails 21a and 21b."""
    for bad in ('{"report_bytes": 812}', '{"phase": "specify", "hit": false, "ledger": "x"}'):
        assert any(x.startswith("21a") for x in j21_sc(_fake21(bad)))
        assert any(x.startswith("21b") for x in j21_dm(None)(_fake21(bad)))
