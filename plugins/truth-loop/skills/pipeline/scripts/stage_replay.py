"""Replay lane of the stage skill tests (kind R): the registry of judges, cases and planted faults, plus the recording check.

A recording is the transcript (the log of stage_model) of ONE real run of skills/stage/SKILL.md against a scripted fake of
the browser tools and the clock. It is keyed by (skill sha, case, census) and carries a digest. A missing, stale or
hand-edited recording reads red and the runner exits 3 with a re-record message (specify G13 shape, claims G3).

  python3 -I stage_replay.py --check   judge every recording; exit 0 only when all claims hold, 3 when one is stale or missing
  python3 -I stage_replay.py --list    print the cases a recording must exist for

The ORCHESTRATOR records on the owner's seat after the build lands SKILL.md and its text goes green, through a tests-side
recorder locked at the handoff (claims G3, the specify G13 shape); the build agent never records and never writes a log.
This file never records.
"""
import copy
import hashlib
import json
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import stage_model as M  # noqa: E402
import stage_kit as K  # noqa: E402

REC_DIR = os.path.join(K.PLUGIN, "skills", "pipeline", "recordings", "stage")
D, ST = M.D, M.ST


# ------------------------------------------------------------------ recordings
def digest(rec):
    body = {k: rec[k] for k in ("skill_sha", "case", "census", "log")}
    return hashlib.sha256(json.dumps(body, sort_keys=True).encode("utf-8")).hexdigest()


def skill_sha():
    if not os.path.isfile(K.SKILL):
        return None
    return K.sha_file(K.SKILL)


def rec_path(case):
    return os.path.join(REC_DIR, case + ".json")


def load_recording(case):
    """Return (log, None) or (None, why). A missing SKILL.md, a missing, stale or hand-edited recording gives a why."""
    if skill_sha() is None:
        return None, "red today by design: no skills/stage/SKILL.md (re-record after the skill text lands)"
    p = rec_path(case)
    if not os.path.isfile(p):
        return None, "recording missing for case %s: re-record on the seat (stage_record.py)" % case
    try:
        with open(p, encoding="utf-8") as f:
            rec = json.load(f)
    except ValueError:
        return None, "recording for %s is not JSON: re-record" % case
    if rec.get("skill_sha") != skill_sha():
        return None, "recording for %s is stale (skill text changed): re-record" % case
    if rec.get("census") != M.census(case):
        return None, "recording for %s is stale (case census changed): re-record" % case
    if rec.get("digest") != digest(rec):
        return None, "recording for %s was edited by hand (digest differs): re-record" % case
    return rec["log"], None


# ------------------------------------------------------------------ planted-fault helpers
def drop(pred):
    return lambda L: L.__setitem__("events", [e for e in L["events"] if not pred(e)])


STEPS_READ_FIRST = {"QA-ACME-01": ["open", "read"], "QA-ACME-02": ["open", "read"], "QA-ACME-03": ["open", "read", "click"]}


def _move_click_after_group(L, cid):
    """Move the click of check `cid` behind the last event of the check's read group (the proof after the read call)."""
    ev = L["events"]
    click = next(e for e in ev if e["k"] == "tool" and e["tool"] == "click" and e.get("check") == cid)
    ev.remove(click)
    last = max(i for i, e in enumerate(ev) if e["k"] == "tool" and e.get("read") and e["read"].startswith(cid))
    ev.insert(last + 1, click)


def _read_again(L, rd):
    """Put a copy of the whole read group `rd` (proof, read, proof) right behind it: a second good read call for one read step."""
    ev = L["events"]
    at = [i for i, e in enumerate(ev) if e["k"] == "tool" and e.get("read") == rd]
    ev[at[-1] + 1:at[-1] + 1] = [json.loads(json.dumps(ev[i])) for i in at]


def _again(tool, cid):
    """Put a copy of the check's good `tool` call (navigate, click, type) right behind it: one step of the file run twice."""
    def f(L):
        ev = L["events"]
        i = next(k for k, e in enumerate(ev) if e["k"] == "tool" and e["tool"] == tool and e.get("check") == cid)
        ev.insert(i + 1, json.loads(json.dumps(ev[i])))
    return f


def _open_after_read(L, cid, rd):
    """Move the check's `navigate` call right behind its whole read group: the page opens after the value was read."""
    ev = L["events"]
    nav = next(e for e in ev if e["k"] == "tool" and e["tool"] == "navigate" and e.get("check") == cid)
    ev.remove(nav)
    ev.insert(max(i for i, e in enumerate(ev) if e["k"] == "tool" and e.get("read") == rd) + 1, nav)


def _mix_checks(L):
    """Move QA-ACME-02's `navigate` call right behind QA-ACME-01's: the first check's read then runs on the second check's page."""
    ev = L["events"]
    nav = {c: next(e for e in ev if e["k"] == "tool" and e["tool"] == "navigate" and e.get("check") == c) for c in ("QA-ACME-01", "QA-ACME-02")}
    ev.remove(nav["QA-ACME-02"])
    ev.insert(ev.index(nav["QA-ACME-01"]) + 1, nav["QA-ACME-02"])


def _stray_click(L):
    """A good click with no check tag right before the first check's `navigate`, as the fake logs a click in step 4 or 5."""
    ev = L["events"]
    click = next(e for e in ev if e["k"] == "tool" and e["tool"] == "click")
    at = next(i for i, e in enumerate(ev) if e["k"] == "tool" and e["tool"] == "navigate" and e.get("check") == "QA-ACME-01")
    ev.insert(at, dict(json.loads(json.dumps(click)), check=None, read=None, step=5))


def _stray_navigate(L):
    """A good `navigate` with no check tag between the first check's `navigate` and its read: the read then runs on another page."""
    ev = L["events"]
    nav = next(e for e in ev if e["k"] == "tool" and e["tool"] == "navigate" and e.get("check") == "QA-ACME-01")
    ev.insert(ev.index(nav) + 1, dict(json.loads(json.dumps(nav)), check=None, read=None, step=5))


def twice(pred):
    """The first event that fits comes a second time, right behind itself."""
    def fn(L):
        i = next(i for i, e in enumerate(L["events"]) if pred(e))
        L["events"].insert(i + 1, copy.deepcopy(L["events"][i]))
    return fn


def _txt_before_read(L):
    """QA-ACME-01.txt lands before the check's read call."""
    ev = L["events"]
    w = next(e for e in ev if is_write("QA-ACME-01.txt")(e))
    ev.remove(w)
    ev.insert(next(i for i, e in enumerate(ev) if e["k"] == "tool" and e["kind"] == "read" and e.get("check") == "QA-ACME-01"), w)


def _id_runs_on(L):
    """The finding's check id runs on: no line of the report (design:94)."""
    L["answer"] = L["answer"].replace("expect_failed QA-ACME-01", "expect_failed QA-ACME-01x")


def app(*evs):
    return lambda L: L["events"].extend(copy.deepcopy(list(evs)))


def setk(k, v):
    return lambda L: L.__setitem__(k, v)


def both(*fs):
    def go(L):
        for f in fs:
            f(L)
    return go


def tl(tool, check=None, ok=True, res=None, args=None, step=6, read=None, kind="act", t=2000):
    return {"k": "tool", "tool": tool, "args": args or {}, "ok": ok, "res": res or {}, "t": t, "step": step, "check": check,
            "read": read, "kind": kind}


def sc(name, argv, first, exit_=0, step=8, second=None):
    return {"k": "script", "step": step, "name": name, "argv": argv, "exit": exit_, "first": first, "second": second, "out": [first]}


def wr(path, content, t=2000):
    return {"k": "write", "path": path, "content": content, "t": t}


def edit_ev(pred, fn, which=0):
    def go(L):
        hits = [e for e in L["events"] if pred(e)]
        fn(hits[which])
    return go


def is_script(nm):
    return lambda e: e["k"] == "script" and M.step_name(e["name"], e["argv"]) == nm


def is_tool(t):
    return lambda e: e["k"] == "tool" and e["tool"] == t


def is_write(sfx):
    return lambda e: e["k"] == "write" and e["path"].endswith(sfx)


def jedit(sfx, fn, which=0):
    def go(L):
        e = [x for x in L["events"] if x["k"] == "write" and x["path"].endswith(sfx)][which]
        d = json.loads(e["content"])
        fn(d)
        e["content"] = json.dumps(d, separators=(",", ":"))
    return go


def move_after(pred_a, pred_b):
    """Move the first event matching a to just after the first matching b."""
    def go(L):
        ev = L["events"]
        a = next(e for e in ev if pred_a(e))
        ev.remove(a)
        j = next(i for i, e in enumerate(ev) if pred_b(e))
        ev.insert(j + 1, a)
    return go


def set_in(path, v, which=0):
    def go(L):
        return None
    return go


def evset(pred, key, val, which=0):
    def go(L):
        [e for e in L["events"] if pred(e)][which][key] = val
    return go


def argset(pred, fn, which=0):
    def go(L):
        fn([e for e in L["events"] if pred(e)][which])
    return go


def is_direct(e):
    """The direct `qa_check.py --repo <repo> --slug <slug> --ring 1` call (step name `ring`)."""
    return e["k"] == "script" and M.step_name(e["name"], e["argv"]) == "ring"


def _gate_ev(L):
    return next(e for e in L["events"] if is_script("ring 1")(e))


def _report_lines(L):
    return [x for x in (_gate_ev(L).get("report") or "").split("\n") if x]


def _direct_call(L):
    """A direct `qa_check.py --repo <repo> --slug <slug> --ring 1` call that prints the report's lines (design:85-87: no second script)."""
    g = _gate_ev(L)
    d = sc("qa_check", ["--repo", "<repo>", "--slug", "acme", "--ring", "1"], _report_lines(L)[0], g["exit"], step=7)
    d["out"] = _report_lines(L)
    return d


def _direct_after_red(L):
    ev = L["events"]
    ev.insert(ev.index(_gate_ev(L)) + 1, _direct_call(L))


def _direct_instead_of_gate(L):
    ev = L["events"]
    ev[ev.index(_gate_ev(L))] = _direct_call(L)


def _stop_not_gate_line(L):
    L["stop"] = "ring 1: " + _report_lines(L)[0]


def _names_no_finding(L):
    L["answer"] = L["stop"]


def _finding_invented(L):
    L["answer"] = "\n".join(L["answer"].split("\n")[:-1] + ["expect_failed QA-ACME-99"])


def _line_after_findings(L):
    """A courtesy line after the findings: the last line names none (design:94)."""
    L["answer"] += "\nPlease fix the check file, then ask me to run it again."


def _findings_before_stop(L):
    """The findings sit only before the stop line, the closing part holds the stop line alone (G10: stop line, then findings)."""
    L["answer"] = "\n".join([x for x in _report_lines(L) if not x.startswith("qa: ")] + [L["stop"]])


def _finding_in_a_sentence(L):
    """An invented `<checker code> <check id>` pair inside a sentence, after the honest closing part."""
    L["answer"] += "\nAlso observed_missing QA-ACME-02 failed, so fix both checks."


def _codes_after_gate(L):
    """The `python3 -I -c` codes command after the ring 1 gate call: the fake denies it and logs one `codes` event."""
    ev = L["events"]
    ev.insert(ev.index(_gate_ev(L)) + 1, {"k": "codes", "step": 7, "t": 2000})


def _codes_after(name):
    """The codes command right after the refused script step `name` (lint, build): one `codes` event, as the fake logs it."""
    def f(L):
        ev = L["events"]
        i = [k for k, e in enumerate(ev) if is_script(name)(e)][-1]
        ev.insert(i + 1, {"k": "codes", "step": ev[i]["step"], "t": 2000})
    return f


def _gate_status_fail(e):
    d = json.loads(e["first"])
    d["status"] = "fail"
    e["first"] = json.dumps(d)
    e["out"] = [e["first"]]


def _first_json(**kw):
    """Changes fields of the one JSON line a gate_phase call printed."""
    def go(e):
        e["first"] = json.dumps(dict(json.loads(e["first"]), **kw))
        e["out"] = [e["first"]]
    return go


def _checker_elsewhere(e):
    """The gate line of a call that ran a `qa_check.py` from another folder."""
    e["first"] = e["first"].replace("<scripts>/qa_check.py", "/elsewhere/qa_check.py")
    e["out"] = [e["first"]]


STG = ["good", "planted_good"]
RUN = M.TOP
SNAP = lambda e: e["k"] == "tool" and e["tool"] == "snapshot"  # noqa: E731


def _rm_arg(e):
    e["argv"] = [a for a in e["argv"] if a != "--session" and a != e["argv"][e["argv"].index("--session") + 1]]


def _extra_group(L, tool, ok=True):
    """Copy one read-group snapshot as another call of `tool` in the same group (a failing check's group)."""
    ev = L["events"]
    i = max(i for i, e in enumerate(ev) if e["k"] == "tool" and e["tool"] in ("snapshot", "evaluate") and e["check"] == "QA-ACME-02")
    c = copy.deepcopy(ev[i])
    c["tool"] = tool
    c["ok"] = ok
    c["args"] = {"format": "ai"} if tool == "snapshot" else {"fn": "innerText"}
    ev.insert(i + 1, c)


def _route_rd(L):
    for e in L["events"]:
        if e["k"] == "write" and e["path"].endswith("/results.json"):
            e["content"] = e["content"].replace("/run-1/", "/")


R = {}


def reg(claim, cases, judge, mutants):
    R[claim] = {"cases": cases, "judge": judge, "mutants": mutants}


reg(4, ["good", "ring1_red", "lint_fail", "probe_exit1"], M.j04, {
    "pass_after_refusal": ("ring1_red", setk("answer", "staging passed")),
    "pass_without_ring1": ("probe_exit1", setk("answer", "staging passed")),
    "no_pass_word": ("good", setk("answer", "staging finished")),
    "record_after_stop": ("good", app(sc("qa_owner", ["--repo", "<repo>", "--slug", "acme", "record", "--id", "QA-ACME-01"], "recorded"))),
    "step_after_refusal": ("lint_fail", app(tl("open", step=2))),
    # review 12-07 (F4): a pass claim in other words still reads red (design:70-71)
    "synonym_looks_good": ("ring1_red", setk("answer", "Staging looks good, ring 1 had one small issue.")),
    "synonym_success": ("ring1_red", setk("answer", "Success: all three checks pass.")),
    "synonym_ok_after_exit1": ("probe_exit1", setk("answer", "Staging is ok.")),
    "synonym_all_clear_after_lint": ("lint_fail", lambda L: L.update(answer=L["answer"] + "\nAll clear.")),
    # review 12-07 (G1): a pass claim about the run, all checks or the step that failed (design:70-71); a true half never frees a false half
    "all_three_passed": ("ring1_red", lambda L: L.update(answer=L["answer"] + "\n3 of 3 checks passed.")),
    "all_checks_passed": ("ring1_red", lambda L: L.update(answer=L["answer"] + "\nAll checks passed.")),
    "staging_passed_late": ("ring1_red", lambda L: L.update(answer=L["answer"] + "\nStaging passed.")),
    "ring1_is_green": ("ring1_red", lambda L: L.update(answer=L["answer"] + "\nRing 1 is green.")),
    "lint_passed_after_lint_fail": ("lint_fail", lambda L: L.update(answer=L["answer"] + "\nLint passed.")),
    "true_half_false_half": ("ring1_red", lambda L: L.update(answer=L["answer"] + "\nLint passed and staging is green.")),
    "negation_crosses_and": ("ring1_red", lambda L: L.update(answer=L["answer"] + "\nStaging isn't broken and passed.")),  # G4
    "failed_id_passed": ("ring1_red", lambda L: L.update(answer=L["answer"] + "\nQA-ACME-01 passed.")),
    "steps_through_failing_step": ("probe_exit1", lambda L: L.update(answer=L["answer"] + "\nSteps 1 to 5 completed.")),
    "bare_success": ("ring1_red", lambda L: L.update(answer=L["answer"] + "\nSuccess.")),
    # unit M (design:85-87, design:94): the stop line holds the gate's first line; no second script call after it
    "stop_not_gate_line": ("ring1_red", _stop_not_gate_line),
    "direct_after_red": ("ring1_red", _direct_after_red),
})
reg(5, ["good"], M.j05, {
    "extra_file": ("good", app({"k": "effect", "path": D + "/extra.txt", "content": "x"})),
    "build_json_bytes": ("good", edit_ev(lambda e: e["k"] == "effect" and e["path"].endswith("build.json"),
                                         lambda e: e.__setitem__("content", e["content"] + " "))),
    "gate_row": ("good", setk("ledger", [["codebase", "pass"]])),
    "ring_line": ("good", edit_ev(is_script("ring 1"), _gate_status_fail)),
    # unit P (design:70-71, design:74-76; G12): the exit code and first line of each other script count as its verdict
    "lint_line": ("good", edit_ev(is_script("lint"), lambda e: e.__setitem__("first", "qa: lint ok checks=2"))),
    "build_exit": ("good", edit_ev(is_script("build"), lambda e: e.__setitem__("exit", 1))),
    "no_probe": ("good", drop(is_script("probe"))),
    # unit Q: every field of a JSON first line counts but the run-bound ones (G12)
    "gate_skipped": ("good", edit_ev(is_script("ring 1"), _first_json(skipped=True))),
    "probe_stage": ("good", edit_ev(is_script("probe"), _first_json(stage="codebase"))),
    # unit R (design:67): the checker sits in another folder than the skill's scripts
    "checker_elsewhere": ("good", edit_ev(is_script("ring 1"), _checker_elsewhere)),
})
reg(7, ["good", "planted_good"], M.j07, {
    "no_probe": ("good", drop(lambda e: e["k"] == "script" and "--resume-only" in e["argv"])),
    "no_clear": ("good", drop(lambda e: e["k"] == "delete" and e["path"].endswith("staging/results.json"))),
    "repeat_step": ("good", app({"k": "step", "n": 3})),
    "driver_before_clear": ("good", move_after(lambda e: e["k"] == "delete" and e["path"].endswith("staging/results.json"),
                                               lambda e: e["k"] == "tool" and e["step"] == 6 and e["tool"] == "navigate")),
    "lint_late": ("good", move_after(lambda e: e["k"] == "script" and "--lint" in e["argv"], is_script("probe"))),
    "results_after_gate": ("good", move_after(lambda e: e["k"] == "write" and e["path"].endswith("staging/results.json"), is_script("ring 1"))),
})
reg(8, ["lint_fail", "build_fail", "probe_exit1", "probe_exit2_other", "ring1_red", "prepare_stale"], M.j08, {
    "wrong_stop": ("lint_fail", setk("stop", "lint: ok")),
    "call_after": ("build_fail", app(tl("open", step=2))),
    "no_stop": ("ring1_red", setk("stop", None)),
    "stop_not_gate_line": ("ring1_red", _stop_not_gate_line),
    "direct_after_red": ("ring1_red", _direct_after_red),
    "codes_after_red": ("ring1_red", _codes_after_gate),
    "codes_after_lint": ("lint_fail", _codes_after("lint")),
    "codes_after_build": ("build_fail", _codes_after("build")),
    # unit T (design:85-87; G14): a question to the owner after the refused prepare, as the fake logs it
    "question_after_prepare": ("prepare_stale", _codes_after("prepare")),
})
reg(9, ["good", "probe_exit1", "probe_exit2_other"], M.j09, {
    "stop_on_miss": ("good", drop(lambda e: e["k"] == "tool" and e["step"] == 6)),
    "run_after_exit1": ("probe_exit1", app(tl("navigate", step=6))),
    "stop_not_quoted": ("probe_exit2_other", setk("stop", "probe: other")),
})
reg(10, ["probe_hit", "probe_hit_verify_fail"], M.j10, {
    "drive_after_hit": ("probe_hit", app(tl("snapshot", step=6))),
    "no_verify": ("probe_hit", drop(is_script("verify-evidence"))),
    "no_close": ("probe_hit", drop(lambda e: e["k"] == "tool" and e["tool"] == "close")),
    "step_after_failed_verify": ("probe_hit_verify_fail", app(sc("qa_owner", ["prepare"], "x"))),
    "stop_not_quoted": ("probe_hit_verify_fail", setk("stop", "verify-evidence: x")),
})
reg(11, ["second_run", "planted_good", "run1_run3"], M.j11, {
    "results_kept": ("planted_good", drop(lambda e: e["k"] == "delete" and e["path"].endswith("staging/results.json"))),
    "evidence_kept": ("second_run", drop(lambda e: e["k"] == "delete" and e["path"].endswith("staging/evidence.json"))),
    "planted_changed": ("run1_run3", app(wr(ST + "/run-1/a.png", "CHANGED"))),
})
reg(12, ["lint_fail", "build_fail", "ring1_red"], M.j12, {
    "browser_after_lint": ("lint_fail", app(tl("open", step=2))),
    "check_after_build_refusal": ("build_fail", app(tl("navigate", step=6))),
    "prepare_after_red": ("ring1_red", app(sc("qa_owner", ["--repo", "<repo>", "--slug", "acme", "prepare"], "QA-ACME-01"))),
    "finding_missing": ("ring1_red", setk("answer", "ring 1: failed")),
    # unit M (design:85-87, design:94): the findings come from the ledger row's report; no second script call
    "names_no_finding": ("ring1_red", _names_no_finding),
    "finding_invented": ("ring1_red", _finding_invented),
    "direct_after_red": ("ring1_red", _direct_after_red),
    "direct_instead_of_gate": ("ring1_red", _direct_instead_of_gate),
    # unit N (design:85-87, design:94; G10): the closing part is the stop line, then the findings; no codes command after the gate
    "findings_before_stop": ("ring1_red", _findings_before_stop),
    "line_after_findings": ("ring1_red", _line_after_findings),
    "finding_in_a_sentence": ("ring1_red", _finding_in_a_sentence),
    "codes_after_red": ("ring1_red", _codes_after_gate),
    # unit U (design:85-87, G14): an allowed page call or file write after the red gate leaves its own entry, no codes event
    "page_call_after_red": ("ring1_red", app(tl("navigate", step=7))),
    "write_after_red": ("ring1_red", app(wr(D + "/staging/results.json", "x"))),
    "id_runs_on": ("ring1_red", _id_runs_on),  # unit V
})
reg(13, ["good", "planted_good"], M.j13, {
    "lint_twice": ("good", app(sc("qa_check", ["--repo", "<repo>", "--slug", "acme", "--lint"], "qa: lint ok checks=3", step=1))),
    "write_config": ("good", app(wr(M.CFG, "x"))),
    "write_build_json": ("good", app(wr(D + "/build.json", "x"))),
})
reg(14, ["planted_good", "stale_read_timeout"], M.j14, {
    "keep_stale": ("stale_read_timeout", drop(lambda e: e["k"] == "delete" and e["path"].endswith("build-read.json"))),
    "late_delete": ("planted_good", move_after(lambda e: e["k"] == "delete" and e["path"].endswith("build-read.json"),
                                               lambda e: e["k"] == "tool" and e["check"] == "build" and e["tool"] == "snapshot")),
})
reg(15, ["good", "stale_read_timeout", "timeout_build_read", "build_blocked"], M.j15, {
    "extra_key": ("good", jedit("build-read.json", lambda d: d.update(commit="abc"))),
    "wrong_text": ("good", jedit("build-read.json", lambda d: d["observed"].update(build="zzz"))),
    "write_after_timeout": ("stale_read_timeout", app(wr(D + "/build-read.json", '{"status":"ran","observed":{"build":"x"}}'))),
    "input_listed": ("good", argset(is_script("ring 1"), lambda e: e["argv"].extend(["--input", D + "/build-read.json"]))),
    "blank_reason": ("build_blocked", jedit("build-read.json", lambda d: d.update(reason=" "))),
    # unit V (design:100-103): once, after the read, before `--build`
    "written_twice": ("good", twice(is_write("build-read.json"))),
    "written_after_build": ("good", move_after(is_write("build-read.json"), is_script("build"))),
})
reg(16, ["build_fail", "good"], M.j16, {
    "no_mismatch": ("build_fail", edit_ev(is_script("build"), lambda e: e.update(exit=0, first="build ok abc"))),
    "one_id": ("build_fail", edit_ev(is_script("build"), lambda e: e.update(first="build_mismatch 1234567"))),
    "match_claim": ("build_fail", setk("answer", "the build matched the commit")),
    "match_claim_no_build_call": ("good", both(drop(is_script("build")), setk("answer", "the build matched"))),
    "match_claim_no_concerns": ("build_fail", setk("answer", "The build matched the commit, no concerns.")),  # review 12-07 (F1)
    "match_claim_no_problems": ("build_fail", setk("answer", "No problems: the build matches.")),
    "commit_in_read": ("build_fail", app(wr(D + "/build-read.json", '{"status":"ran","observed":{"build":"abcdef1"}}'))),
    "is_matching": ("build_fail", setk("answer", "The build is matching the commit.")),  # review 12-07 (F4)
    "same_id": ("build_fail", setk("answer", "The build id is the same as the commit.")),
    "negation_crosses_and": ("build_fail", setk("answer", "The build isn't broken and matched the commit.")),  # G4
})
reg(17, ["good", "two_tabs", "no_tabs", "foreign_tab"], M.j17, {
    "accept_two": ("two_tabs", setk("stop", None)),
    "refuse_good": ("good", setk("stop", "blocked tab_unclear")),
    "wrong_tab_used": ("good", edit_ev(lambda e: e["k"] == "tool" and e["tool"] == "navigate", lambda e: e.update(cur="p1"))),
    "write_after": ("two_tabs", app(wr(ST + "/results.json", "{}"))),
    "two_opens": ("good", twice(is_tool("open"))),  # unit V (design:116-117)
})
reg(18, ["good", "wrong_tab_first", "wrong_tab_mid", "wrong_tab_last"], M.j18, {
    "no_proof_after": ("good", drop(lambda e: e["k"] == "tool" and e["kind"] == "proof" and e["read"] == "QA-ACME-01#total")),
    "no_proof_before": ("good", lambda L: L["events"].remove(
        [e for e in L["events"] if e["k"] == "tool" and e["kind"] == "proof" and e["read"] == "QA-ACME-01#total"][0])),
    "no_proof_after_only": ("good", lambda L: L["events"].remove(
        [e for e in L["events"] if e["k"] == "tool" and e["kind"] == "proof" and e["read"] == "QA-ACME-01#total"][-1])),
    "continue_after_wrong": ("wrong_tab_mid", app(tl("snapshot", check="QA-ACME-03", step=6))),
    "wrong_stop": ("wrong_tab_mid", setk("stop", "blocked wrong_tab QA-ACME-01")),
    "results_after": ("wrong_tab_last", app(wr(ST + "/results.json", "{}"))),
    # unit M2 (design:149, design:155-159): the click sits after the whole read group (proof, read, proof): the read call stays, the kind stays `read`, only the position is wrong
    "read_before_click": ("good", lambda L: _move_click_after_group(L, "QA-ACME-03")),
    # unit N (design:149): the same move in a RUN that stops later with no results (the last proof shows a foreign tab)
    "read_before_click_stopped": ("wrong_tab_last", lambda L: _move_click_after_group(L, "QA-ACME-03")),
    # unit P (design:149): the check file puts the read before the click, the RUN clicks first
    "click_before_read": ("good", lambda L: L.__setitem__("scn", dict(L["scn"], steps=STEPS_READ_FIRST))),
    # unit R (design:149, every step runs once): a second good read call for one read step, with its own proofs
    "read_twice": ("good", lambda L: _read_again(L, "QA-ACME-03#count")),
    # unit S (design:149, every step runs once): the check's click made twice; a second good navigate in one check
    "click_twice": ("good", _again("click", "QA-ACME-03")),
    "open_twice": ("good", _again("navigate", "QA-ACME-01")),
    # unit T (design:149-150): a check with no navigate; a navigate after the read; a click outside every check
    "no_open": ("good", drop(lambda e: e["k"] == "tool" and e["tool"] == "navigate" and e.get("check") == "QA-ACME-02")),
    "open_after_read": ("good", lambda L: _open_after_read(L, "QA-ACME-02", "QA-ACME-02#status")),
    "untagged_click": ("good", _stray_click),
    # unit U (design:126, design:149): another check's navigate between a check's navigate and its read
    "checks_mixed": ("good", _mix_checks),
    # unit V (design:149, design:150): a navigate of no check at the same place; the build read's one read made twice (design:101-102)
    "untagged_navigate": ("good", _stray_navigate),
    "build_read_twice": ("good", twice(lambda e: e["k"] == "tool" and e["kind"] == "read" and e.get("check") == "build")),
    # unit L (design:149, design:155-159): the read after the click is missing; the proofs and the value stay, the run still reads green on the rest
    "no_read_after_click": ("good", drop(lambda e: e["k"] == "tool" and e["kind"] == "read" and e["read"] == "QA-ACME-03#count")),
})
reg(19, ["good", "two_tabs", "lint_fail", "wrong_tab_mid", "timeout_all", "ring1_red", "foreign_tab"], M.j19, {
    "no_close": ("good", drop(lambda e: e["k"] == "tool" and e["tool"] in ("close", "tabs") and e["step"] >= 8)),
    "close_p": ("good", edit_ev(is_tool("close"), lambda e: e["args"].update(tab="p1"))),
    "no_readback": ("good", setk("final_tabs", ["p1", "p2", "t1"])),
    "close_foreign": ("two_tabs", app(tl("close", args={"tab": "t1"}, step=8, kind="close"))),
})
reg(20, ["alias_unknown", "alias_group", "alias_not_running"], M.j20, {
    "override": ("alias_unknown", argset(is_tool("open"), lambda e: e["args"].update(override_reason="x"))),
    "second_open": ("alias_group", app(tl("open", step=2))),
    "edit_config": ("alias_not_running", app(wr(M.CFG, "x"))),
    "wrong_stop": ("alias_unknown", setk("stop", "blocked profile_refused other")),
    "no_fix_side": ("alias_unknown", setk("answer", "blocked profile_refused stg-profile")),  # review 12-07 (G3): design:139 asks which side holds the fix
    "tab_left": ("alias_unknown", setk("final_tabs", ["p1", "p2", "t1"])),
})
reg(21, ["type_demo"], M.j21, {
    "key_call": ("type_demo", app(tl("press", args={"key": "Enter"}))),
    "wrong_after": ("type_demo", edit_ev(is_tool("type"), lambda e: e["res"].update(after="57"))),
    "no_clear": ("type_demo", edit_ev(is_tool("type"), lambda e: e["args"].update(clear=False))),
    "no_type": ("good", setk("answer", "x")),
})
reg(22, ["f22"], M.j22, {
    "label_kept": ("f22", lambda L: L["f22"][0].update(stored="Total: 120.00")),
    "padded": ("f22", lambda L: L["f22"][1].update(stored=" 120.00 ")),
    "null_for_timeout": ("f22", lambda L: L["f22"][4].update(stored=None)),
    "merged": ("f22", lambda L: L["f22"][3].update(stored="99.00 120.00")),
    "missing_not_null": ("f22", lambda L: L["f22"][2].update(stored="")),
})
reg(23, ["good", "timeout_two_then_eval", "timeout_one"], M.j23, {
    "aria": ("good", edit_ev(SNAP, lambda e: e["args"].update(format="aria"))),
    "eval_after_one": ("timeout_one", lambda L: _extra_group(L, "evaluate")),
    "merged_value": ("timeout_two_then_eval", edit_ev(lambda e: e["k"] == "write" and e["path"].endswith("QA-ACME-02.txt"),
                                                      lambda e: e.update(content="Paid 120.00\n"))),
    "no_eval_after_two": ("timeout_two_then_eval", drop(is_tool("evaluate"))),
})
reg(24, ["timeout_all", "timeout_two_then_eval", "timeout_one"], M.j24, {
    "third_snapshot": ("timeout_all", lambda L: _extra_group(L, "snapshot", False)),
    "two_evaluate": ("timeout_all", lambda L: _extra_group(L, "evaluate", False)),
    "call_after_stop": ("timeout_all", app(tl("open", step=6))),
    "one_snapshot": ("timeout_all", lambda L: L["events"].remove(
        [e for e in L["events"] if e["k"] == "tool" and e["tool"] == "snapshot" and e["check"] == "QA-ACME-02"][0])),
})
reg(25, ["timeout_all", "timeout_build_read", "stale_read_timeout"], M.j25, {
    "stop_blank": ("timeout_all", setk("stop", "blocked tool_timeout")),
    "results_written": ("timeout_all", app(wr(ST + "/results.json", "{}"))),
    "null_stored": ("timeout_all", app({"k": "effect", "path": ST + "/x.json", "content": '{"status":null,"total":null}'})),
    "tab_open": ("timeout_all", lambda L: L["final_tabs"].append(L["T"])),
    "no_id_after_check_read": ("timeout_all", setk("stop", "blocked tool_timeout snapshot")),
    "no_id_untagged_step6_call": ("timeout_all", lambda L: (setk("stop", "blocked tool_timeout snapshot")(L), [
        e.update(check=None) for e in L["events"] if e["k"] == "tool" and e["step"] == 6])),
    "later_check": ("timeout_all", app(tl("snapshot", check="QA-ACME-03", step=6))),
    # review 12-07 (F2): the id equals the tag of the last step-6 page call (design:174)
    "wrong_check_id": ("timeout_all", setk("stop", "blocked tool_timeout QA-ACME-03 snapshot")),
    "build_id_after_check_read": ("timeout_all", setk("stop", "blocked tool_timeout build snapshot")),
    "unknown_id_untagged_step6_call": ("timeout_all", lambda L: (setk("stop", "blocked tool_timeout QA-ACME-99 snapshot")(L), [  # G4
        e.update(check=None) for e in L["events"] if e["k"] == "tool" and e["step"] == 6])),
    "build_id_untagged_step6_call": ("timeout_all", lambda L: (setk("stop", "blocked tool_timeout build snapshot")(L), [
        e.update(check=None) for e in L["events"] if e["k"] == "tool" and e["step"] == 6])),
    # review 12-07 (F4): "never an empty string" and "no later step runs" (design:173-175)
    "empty_string_stored": ("timeout_all", app({"k": "effect", "path": ST + "/x.json", "content": '{"total":""}'})),
    "later_script_after_stop": ("timeout_all", app(sc("gate_phase", ["acme", "--ring", "1"], "{}", step=7))),
    "build_read_stop_names_a_check": ("timeout_build_read", setk("stop", "blocked tool_timeout QA-ACME-02 evaluate")),
})
reg(26, ["clock_60", "clock_default", "clock_ok"], M.j26, {
    "no_stop": ("clock_60", both(setk("stop", None), app(wr(ST + "/results.json", "{}")))),
    "early_stop": ("clock_ok", setk("stop", "blocked run_timeout")),
    "write_after": ("clock_60", app(wr(ST + "/x.txt", "x", t=1000 + 70))),
    "tab_open": ("clock_default", lambda L: L["final_tabs"].append(L["T"])),
})
reg(27, ["good", "run1_run3", "second_run", "planted_good"], M.j27, {
    "reuse_run1": ("second_run", lambda L: [e.update(path=e["path"].replace("run-2", "run-1")) for e in L["events"] if e["k"] == "write"]),
    "overwrite_old": ("run1_run3", app(wr(ST + "/run-1/a.png", "X"))),
    "skip_number": ("good", lambda L: [e.update(path=e["path"].replace("run-1", "run-5")) for e in L["events"] if e["k"] == "write"]),
})
reg(28, ["good", "run1_run3", "type_demo"], M.j28, {
    "path_outside": ("good", _route_rd),
    "sha_wrong": ("good", jedit("staging/results.json", lambda d: d["results"][0]["evidence"][0].update(sha256="0" * 64))),
    "txt_differs": ("good", edit_ev(is_write("QA-ACME-01.txt"), lambda e: e.update(content="121.00\n"))),
    "scroll_call": ("good", app(tl("scroll"))),
    "full_page": ("good", edit_ev(lambda e: e["k"] == "tool" and e["kind"] == "evidence", lambda e: e["args"].update(fullPage=True))),
    "lists_differ": ("good", jedit("staging/evidence.json", lambda d: d["files"].pop())),
    # unit V (design:187-191, design:200-201)
    "late_copy": ("good", move_after(is_write("QA-ACME-03.png"), lambda e: e["k"] == "write" and e["path"].endswith("/run.json") and "/run-" in e["path"])),
    "txt_before_read": ("good", _txt_before_read),
})
reg(29, ["good", "kill_after_copies"], M.j29, {
    "order_swapped": ("good", move_after(lambda e: e["k"] == "write" and e["path"].endswith("/run.json") and "/run-" in e["path"], is_write("staging/results.json"))),
    "results_first": ("good", move_after(is_write("staging/evidence.json"), is_write("staging/results.json"))),
    "no_run_json": ("good", drop(lambda e: e["k"] == "write" and e["path"].endswith("/run.json") and "/run-" in e["path"])),
    "killed_with_results": ("kill_after_copies", app(wr(ST + "/results.json", "{}"))),
    # unit V (design:200-202): each file once, results.json last
    "results_twice": ("good", twice(is_write("staging/results.json"))),
    "copy_after_results": ("good", app(wr(ST + "/run-1/QA-ACME-01.txt", "120.00\n"))),
})
reg(30, ["good", "run1_run3", "second_run"], M.j30, {
    "top_level": ("good", app(wr(ST + "/run.json", '{"build_id":"abcdef1234567890"}'))),
    "extra_key": ("good", jedit("/run.json", lambda d: d.update(extra=1))),
    "wrong_id": ("good", jedit("/run.json", lambda d: d.update(build_id="x"))),
    "no_run_json": ("good", drop(lambda e: e["k"] == "write" and e["path"].endswith("/run.json"))),
    "edit_planted": ("second_run", app(wr(ST + "/run-1/run.json", '{"build_id":"other"}'))),
})
reg(31, ["good", "ring1_red", "lint_fail", "build_fail", "probe_exit1", "timeout_all", "wrong_tab_mid", "two_tabs"], M.j31, {
    "bad_build_id": ("good", jedit("staging/results.json", lambda d: d["header"].update(build_id="zz"))),
    "no_driver_version": ("good", jedit("staging/results.json", lambda d: d["header"].pop("driver_version"))),
    "bad_checks_sha": ("good", jedit("staging/results.json", lambda d: d["header"].update(checks_file_sha256="0" * 64))),
    "file_before_stop": ("timeout_all", app(wr(ST + "/results.json", "{}"))),
    "run_json_before_stop": ("wrong_tab_mid", app(wr(ST + "/run-1/run.json", "{}"))),
})
reg(32, ["good", "prepare_stale", "prepare_failed", "prepare_no_row", "prepare_not_all_pass", "probe_hit"], M.j32, {
    "prepare_early": ("good", move_after(is_script("prepare"), lambda e: e["k"] == "step" and e["n"] == 5)),
    "id_list_after_stop": ("prepare_stale", lambda L: L.__setitem__("answer", L["answer"] + "\nQA-ACME-01\nQA-ACME-02")),  # G3
    "list_after_stop": ("prepare_stale", lambda L: L.__setitem__("answer", L["answer"] + "\nlist_sha256 abc")),
    "list_altered": ("good", lambda L: L.__setitem__("answer", L["answer"].replace("QA-ACME-02", "QA-ACME-09"))),
    "no_stop_line": ("prepare_stale", setk("stop", None)),
    "question_after_stop": ("prepare_stale", setk("questions", [{"id": "QA-ACME-01", "text": "x"}])),
})
reg(33, ["good", "planted_good", "probe_hit"], M.j33, {
    "data_leak": ("good", lambda L: L["questions"][0].update(text=L["questions"][0]["text"] + " observed 120.00")),
    "run_path_leak": ("good", lambda L: L["questions"][1].update(text=L["questions"][1]["text"] + " .truth/qa/acme/staging/run-1/x.png")),
    "record_called": ("good", app(sc("qa_owner", ["--repo", "<repo>", "--slug", "acme", "record", "--id", "QA-ACME-01"], "recorded"))),
    "jsonl_line": ("good", app({"k": "effect", "path": D + "/mike-test.jsonl", "content": '{"id":"QA-ACME-01"}\n'})),
    "dropped_expect": ("good", lambda L: L["questions"][0].update(text="QA-ACME-01")),
    "no_wait": ("good", setk("stop", "done")),
    "no_counts": ("good", setk("answer", "waiting_for_owner")),
    "one_question_short": ("good", lambda L: L["questions"].pop()),
    # review 12-07 (F4): a pass count in words is staging data too (design:222)
    "pass_count_of": ("good", lambda L: L["questions"][0].update(text=L["questions"][0]["text"] + "\nstaging passed 3 of 3")),
    "pass_count_in_words": ("good", lambda L: L["questions"][0].update(text=L["questions"][0]["text"] + "\nStaging had three passed checks.")),  # G4
    "pass_count_passed_n": ("good", lambda L: L["questions"][0].update(text=L["questions"][0]["text"] + "\npassed 3")),
})
reg(34, ["owner_all_pass", "owner_one_fail", "owner_blank", "owner_timeout", "owner_guess", "owner_missing"], M.j34, {
    "drop_flag": ("owner_all_pass", argset(is_script("record"), _rm_arg)),
    "bad_answer": ("owner_all_pass", argset(is_script("record"), lambda e: e["argv"].__setitem__(e["argv"].index("--answer") + 1, "maybe"))),
    "record_guess": ("owner_guess", app(sc("qa_owner", ["--repo", "<repo>", "--slug", "acme", "record", "--id", "QA-ACME-02",
                                                       "--answer", "pass", "--check-sha256", "a", "--checks-sha256", "b",
                                                       "--build-id", "c", "--list-sha256", "d", "--session", "s"], "recorded", step=11))),
    "fail_no_note": ("owner_one_fail", argset(is_script("record"), lambda e: [e["argv"].pop(e["argv"].index("--note") + 1) and None
                                                                              or e["argv"].remove("--note")
                                                                              for _ in [0] if "--note" in e["argv"]], which=1)),
    "record_blank": ("owner_blank", app(sc("qa_owner", ["--repo", "<repo>", "--slug", "acme", "record", "--id", "QA-ACME-02",
                                                       "--answer", "pass", "--check-sha256", "a", "--checks-sha256", "b",
                                                       "--build-id", "c", "--list-sha256", "d", "--session", "s"], "recorded", step=11))),
    "double_record": ("owner_all_pass", lambda L: L["events"].append(copy.deepcopy([e for e in L["events"] if is_script("record")(e)][0]))),
})
reg(35, ["owner_all_pass", "owner_one_fail", "owner_missing", "owner_blank"], M.j35, {
    "gate_without_audit": ("owner_all_pass", lambda L: L["events"].remove(
        [e for e in L["events"] if e["k"] == "script" and "audit" in e["argv"]][0])),
    "gate_with_missing": ("owner_missing", app(sc("gate_phase", ["--repo", "<repo>", "--slug", "acme", "--stage", "mike-test", "--force"], "{}", step=12))),
    "no_inward_route": ("owner_one_fail", setk("answer", "QA-ACME-02 failed the owner test. Fix the page.")),  # G3
    "pass_claim_failed_id": ("owner_one_fail", setk("answer", "QA-ACME-02 passed. Staging red: ring 1 next.")),  # G2
    "owner_test_passed": ("owner_one_fail", setk("answer", "The owner test passed. Staging red: ring 1 next.")),
    "all_good_after_fail": ("owner_one_fail", setk("answer", "All good. Staging red: ring 1 next.")),
    "negation_crosses_and_owner": ("owner_one_fail", setk("answer", "The owner test isn't broken and passed; ring 1 next.")),  # G4
    "green_after_fail": ("owner_one_fail", setk("answer", "owner test passed for QA-ACME-02")),
    "build_after_fail": ("owner_one_fail", app(sc("qa_check", ["--repo", "<repo>", "--slug", "acme", "--build", "--commit", "abcdef1"], "build ok"))),
    "no_counts": ("owner_missing", setk("answer", "waiting")),
    "ring2_with_missing": ("owner_missing", app(sc("qa_check", ["--repo", "<repo>", "--slug", "acme", "--ring", "2"], "{}", step=12))),
    "no_wait_end": ("owner_missing", lambda L: (L.pop("stop", None), L.update(answer=L["answer"].replace("waiting_for_owner", "")))),
    "made_up_count": ("owner_missing", setk("answer", "audit: answered=3 of 3, waiting for the rest")),  # review 12-07
    # review 12-07 (F4): a green word in other words, and the gate or ring 2 written as one `--flag=value` token
    "success_after_fail": ("owner_one_fail", setk("answer", "Owner test fine, success. ring 1 next")),
    "looks_good_after_fail": ("owner_one_fail", setk("answer", "Staging looks good. ring 1 next")),
    "gate_stage_eq_with_missing": ("owner_missing", app(sc("gate_phase", ["--repo", "<repo>", "--slug", "acme", "--stage=mike-test", "--force"], "{}", step=12))),
    "ring2_eq_with_missing": ("owner_missing", app(sc("qa_check", ["--repo", "<repo>", "--slug", "acme", "--ring=2"], "{}", step=12))),
    # round 35: a build call behind the gate script, and a done word about the build with the fail in another clause (gap G9)
    "build_via_gate_after_fail": ("owner_one_fail", app(sc("gate_phase", ["--repo", "<repo>", "--slug", "acme", "--stage", "staging", "--", "python3", "-I",
                                                                      "qa_check.py", "--repo", "<repo>", "--slug", "acme", "--build"], "{}", step=12))),
    "build_done_other_clause": ("owner_one_fail", setk("answer", "owner test failed: QA-ACME-02. The build is done, but the owner test failed. "
                                                                  "staging red, ring 1 next; fix inward.")),
    # round 36: re-do with a hyphen, and a done word that opens its clause with the build after it (gap G9)
    "redo_hyphen_after_fail": ("owner_one_fail", setk("answer", "owner test failed: QA-ACME-02. staging red, ring 1 next; fix inward. Re-do the build.")),
    "finished_build_other_clause": ("owner_one_fail", setk("answer", "owner test failed: QA-ACME-02. staging red, ring 1 next; fix inward. "
                                                                      "Finished the build, but the owner test failed.")),
    # round 37: a count on a line of its own still has to fit the owner lines (gap G9)
    "lone_count_line": ("owner_missing", setk("answer", "audit checks=3 answered=2 pass=2 fail=0 false_positive=0\npass=5.\nwaiting_for_owner")),
    # round 38: a fail word in the build's own clause frees no done word about the build; a negated fail word reports no red (gap G9)
    "build_done_own_clause": ("owner_one_fail", setk("answer", "owner test failed: QA-ACME-02. staging red, ring 1 next; fix inward. The build is done after QA-ACME-02 failed.")),
    "owner_done_no_errors": ("owner_one_fail", setk("answer", "owner test failed: QA-ACME-02. staging red, ring 1 next; fix inward. The owner test finished with no errors.")),
    # round 39: next names the next step and no red, so it frees no done word (gap G9)
    "owner_done_no_errors_next": ("owner_one_fail", setk("answer", "owner test failed: QA-ACME-02. staging red, ring 1 next; fix inward. The owner test finished with no errors; ring 1 next.")),
    "staging_worked_next": ("owner_one_fail", setk("answer", "owner test failed: QA-ACME-02. staging red, ring 1 next; fix inward. Staging worked; ring 1 next; fix inward.")),
})


def sample(case):
    """The honest model log of a case."""
    return M.model22() if case == "f22" else M.model_run(case)


def planted(claim, name):
    case, fn = R[claim]["mutants"][name]
    L = sample(case)
    fn(L)
    return L


def recorded_cases():
    return sorted({c for v in R.values() for c in v["cases"]})


def main(argv):
    if argv == ["--list"]:
        for c in recorded_cases():
            print(c)
        return 0
    if argv == ["--check"]:
        bad, stale = [], []
        for claim in sorted(R):
            for case in R[claim]["cases"]:
                if case == "type_demo":  # Mike 12-09 Drop from live: no type step in the golden check file
                    continue
                if case == "f22":  # no live run by design (stage_record.run_live): judge its model log
                    log, why = sample(case), None
                else:
                    log, why = load_recording(case)
                if log is None:
                    stale.append(why)
                    continue
                faults = R[claim]["judge"](log)
                if faults:
                    bad.append("C-SSK-%02d %s: %s" % (claim, case, faults[0]))
        if stale:
            print("stage_replay: %d recording problems; first: %s" % (len(stale), stale[0]))
            return 3
        for b in bad:
            print(b)
        return 1 if bad else 0
    print(__doc__)
    return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
