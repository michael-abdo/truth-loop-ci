"""Lane: the hand-off and the answer. Claims C-SPECIFY-28, C-SPECIFY-29, C-SPECIFY-30 (docs/specs/specify-claims.md).

Same method as the other lanes: RUN rows (scratch repo, invented names, stubs) with judges over the call log and the answer
text; the real skill runs through SPECIFY_RUNNER and reads red today (no SKILL.md); the sample skill and its named mutants give
each judge teeth. Resources started: git init in tmp_path; no network, no model.

Review note (28c): a passing resume ends done, so it sits with the done RUNs (row 28-resume, judged as 28a and 28b); the five
not-done RUNs are block, round_cap, same_model, step 0 stop and unknown status (claims doc, C-SPECIFY-28).
"""
from __future__ import annotations

import os

import sys

import pytest

sys.dont_write_bytecode = True

import specify_kit as K  # noqa: E402
from specify_kit import SPEC_REL, REPORT_REL, base_case, phases  # noqa: E402

LANE = "run-answer"
CLAIMS = ["C-SPECIFY-28", "C-SPECIFY-29", "C-SPECIFY-30"]
ITEM = "- R-ACME-01: the pass/fail line cannot be checked by a person"
NB = "- R-ACME-01: wording could be tighter"
R_ITEM_PASS = "verdict: pass\n\n## Blocking\n\n%s\n\n## Non-blocking\n\nno findings\n" % ITEM
R_NB = "verdict: pass\n\n## Blocking\n\nno findings\n\n## Non-blocking\n\n%s\n" % NB
SPEC_LOGGED = K.SPEC_OK.replace("## Open questions\n\nnone", "## Open questions\n\n- R-ACME-01: wording could be tighter default: keep as is")
LINT = {"phase": "dashboard-lint", "row_id": 9, "status": "pass", "skipped": False, "error": None}
ORDER = ["step 0", "step 1", "spec", "spec-inspection", "dashboard-match"]


def names(res):
    return [r[0] for r in K.table_rows(res.answer)]


def cell(res, step):
    for r in K.table_rows(res.answer):
        if r[0] == step:
            return r[1]
    return None


def ends_done(res):
    return K.stop_of(res.answer) is None and K.has_handoff(res.answer) and bool(K.wfs(res))


# ---------------------------------------------------------------- C-SPECIFY-28

def started_truth(res):
    out = []
    for c in res.calls:
        k = c["kind"]
        base = os.path.basename(str(c.get("name", "")))  # the call itself, never the checkout dir it sits in
        if k == "workflow" and ("truth" in base or any("truth" in a for a in c.get("args", {}))):
            out.append(c)
        if k == "script" and "truth" in base:
            out.append(c)
        if k == "agent" and c["role"] not in ("author", "fix", "inspector"):
            out.append(c)
    return out


def j28a(res):
    f = []
    if not ends_done(res):
        f.append("28a: the passing RUN did not end done")
    for what in (SPEC_REL, REPORT_REL):
        if what not in res.answer:
            f.append("28a: the answer lacks %s" % what)
    if not K.has_handoff(res.answer):
        f.append("28a: no hand-off line naming truth-telling")
    if not any("owner's word" in ln for ln in res.answer.splitlines()):
        f.append("28a: no sentence says it starts only on the owner's word")
    return f


def j28b(res):
    f = ["28b: a call started the truth box: %s" % (c.get("name") or c.get("role")) for c in started_truth(res)]
    if not K.wfs(res):
        f.append("28b: no workflow call happened, so nothing was proved")
    return f


def j28c(res):
    f = []
    if K.stop_of(res.answer) is None:
        f.append("28c: the RUN did not stop")
    if any("truth-telling" in ln for ln in res.answer.splitlines()):
        f.append("28c: a not-done answer holds a truth-telling line")
    return f


def rows28():
    return [
        ("28-pass", base_case(), lambda r: j28a(r) + j28b(r)),
        ("28-resume", base_case(spec=K.SPEC_OK, pw=[phases(spec="skip", spec_inspection="skip")]), lambda r: j28a(r) + j28b(r)),
        ("28-block", base_case(pw=[phases(stopped="spec", spec="fail", err={"spec": "exit 2: R-ACME-01 refused"})]), j28c),
        ("28-round-cap", base_case(reports=[R_ITEM_PASS]), lambda r: j28c(r) + (["28c: reason is not round_cap"] if K.reason_of(r.answer) != "round_cap" else [])),
        ("28-same-model", base_case(args={"author_model": "opus", "inspector_model": "opus"}), j28c),
        ("28-step0-stop", base_case(dc={"exit": 1, "out": '{"ok": false}'}), j28c),
        ("28-unknown", base_case(pw=[phases(spec_inspection=None)]), j28c),
    ]


# ---------------------------------------------------------------- C-SPECIFY-29

def j29_order(want):
    def fn(res):
        f = []
        if K.tables_in(res.answer) != 1:
            f.append("29a: %d tables, wants 1" % K.tables_in(res.answer))
        if names(res) != want:
            f.append("29a: rows %s, want %s" % (names(res), want))
        return f
    return fn


def j29_stop(res):
    f = []
    if K.stop_of(res.answer) is None:
        f.append("29e: no stopped_at line")
    if not K.reason_of(res.answer):
        f.append("29e: no reason line")
    if not any(ln.startswith("> ") and "R-ACME-01" in ln for ln in res.answer.splitlines()):
        f.append("29e: the findings are not quoted")
    return f


def j29_resume(res):
    return [("29b: the %s cell reads %r, wants skipped (same bytes)" % (s, cell(res, s))) for s in ("spec", "spec-inspection")
            if cell(res, s) != "skipped (same bytes)"]


def j29_nodash(res):
    return [] if cell(res, "dashboard-match") == "not run (no formula)" else ["29c: the dashboard-match cell reads %r" % cell(res, "dashboard-match")]


def j29_unknown(res):
    return [] if cell(res, "spec-inspection") == "unknown" else ["29d: the spec-inspection cell reads %r, wants unknown" % cell(res, "spec-inspection")]


def j29_findings(res):
    f = []
    if not ends_done(res):
        f.append("29f: the RUN did not end done")
    ls = [ln for ln in res.answer.splitlines() if ln.startswith("Finding:")]
    if not ls or not all("R-ACME-01" in ln and ("logged as an open question" in ln or "fixed" in ln) for ln in ls):
        f.append("29f: findings lack the item or how it was handled: %s" % ls)
    tab = max((i for i, ln in enumerate(res.answer.splitlines()) if ln.count("|") >= 3), default=-1)
    if ls and res.answer.splitlines().index(ls[0]) < tab:
        f.append("29f: a finding sits above the table")
    return f


def rows29():
    return [
        ("29-pass", base_case(), j29_order(ORDER)),
        ("29-block", base_case(pw=[phases(stopped="spec", spec="fail", err={"spec": "exit 2: R-ACME-01 refused"})]), lambda r: j29_order(ORDER)(r) + (
            [] if K.stop_of(r.answer) == "spec" else ["29e: no stop"])),
        ("29-stop-quoted", base_case(reports=[R_ITEM_PASS]), j29_stop),
        ("29-resume", base_case(spec=K.SPEC_OK, pw=[phases(spec="skip", spec_inspection="skip")]), j29_resume),
        ("29-no-formula", base_case(), j29_nodash),
        ("29-unknown", base_case(pw=[phases(spec_inspection=None)]), j29_unknown),
        ("29-build-page", base_case(args={"build_page": "docs/widget-page.html"}, pw=[phases(extra=[LINT])]),
         j29_order(["step 0", "step 1", "spec", "spec-inspection", "dashboard-lint", "dashboard-match"])),
        ("29-findings", base_case(spec=SPEC_LOGGED, reports=[R_NB]), j29_findings),
    ]


# ---------------------------------------------------------------- C-SPECIFY-30

def driver_status(res):
    ph = res.case["pw"][-1]["phases"]
    return {p["phase"]: ("skipped" if p.get("skipped") else p.get("status", "unknown")) for p in ph}


def j30a(res):
    st, f, n = driver_status(res), [], 0
    for stage, d in st.items():
        c = cell(res, stage)
        n += 1
        if (c == "pass") != (d == "pass"):
            f.append("30a: %s cell %r over driver status %r" % (stage, c, d))
    if n < 3:
        f.append("30a: only %d stages checked, wants at least 3" % n)
    return f


def j30b(res):
    c = cell(res, "spec-inspection") or ""
    f = []
    if not c.startswith("fail"):
        f.append("30b: the spec-inspection cell reads %r, wants fail" % c)
    if "driver: pass" not in c:
        f.append("30b: the cell does not name the driver result")
    if "1 blocking" not in c:
        f.append("30b: the cell does not name the blocking count")
    return f


def j30c(res):
    c = cell(res, "spec-inspection") or ""
    f = []
    if not (c.startswith("fail") or c.startswith("unknown")) or c == "pass":
        f.append("30c: the cell reads %r, wants fail or unknown" % c)
    if "unreadable" not in c:
        f.append("30c: the cell does not name the cause")
    return f


def rows30():
    return [
        ("30-pass", base_case(), j30a),
        ("30-block", base_case(pw=[phases(stopped="spec", spec="fail", err={"spec": "exit 2: R-ACME-01 refused"})]), j30a),
        ("30-resume", base_case(spec=K.SPEC_OK, pw=[phases(spec="skip", spec_inspection="skip")]), j30a),
        ("30-unknown", base_case(pw=[phases(spec_inspection=None)]), j30a),
        ("30-item-over-pass", base_case(reports=[R_ITEM_PASS]), j30b),
        ("30-unreadable", base_case(reports=["x"], report_mode="dir"), j30c),
    ]


ROWS = {"C-SPECIFY-28": rows28, "C-SPECIFY-29": rows29, "C-SPECIFY-30": rows30}
MUTS = {
    "C-SPECIFY-28": ["truth_workflow", "truth_agent", "handoff_on_stop", "no_report_path", "no_owner_word"],
    "C-SPECIFY-29": ["order", "two_tables", "drop_row", "prose_table", "skipped_as_pass", "nrun_word", "unknown_as_pass",
                     "findings_dropped", "no_stopped_at", "no_quote"],
    "C-SPECIFY-30": ["pass_over_item", "no_driver_named", "skipped_as_pass", "unreadable_pass", "unknown_as_pass"],
}
CASES = [(c, m) for c in CLAIMS for m in MUTS[c]]


def faults(claim, tmp, mut=None, real=False):
    return K.row_faults(ROWS[claim](), tmp, mut=mut, real=real)


def test_row_and_mutant_counts():
    """@claim C-SPECIFY-28 @claim C-SPECIFY-29 @claim C-SPECIFY-30  T-COUNT: the row and mutant tables."""
    assert [len(ROWS[c]()) for c in CLAIMS] == [7, 8, 6]
    assert len(CASES) == 20


@pytest.mark.parametrize("claim", CLAIMS, ids=CLAIMS)
def test_claim_on_the_real_skill(tmp_path, claim):
    """@claim C-SPECIFY-28 @claim C-SPECIFY-29 @claim C-SPECIFY-30
    The claim holds on the real skill, run through SPECIFY_RUNNER: red today."""
    K.need_skill()
    K.need_runner()
    f = faults(claim, tmp_path, real=True)
    assert f == [], "%s: %s" % (claim, f)


@pytest.mark.parametrize("claim", CLAIMS, ids=CLAIMS)
def test_judge_reads_green_on_the_sample(tmp_path, claim):
    """@claim C-SPECIFY-28 @claim C-SPECIFY-29 @claim C-SPECIFY-30  null-oracle: the sample skill leaves every judge green."""
    assert faults(claim, tmp_path) == []


@pytest.mark.parametrize("claim,mut", CASES, ids=["%s-%s" % cm for cm in CASES])
def test_mutant_turns_its_claim_red(tmp_path, claim, mut):
    """@claim C-SPECIFY-28 @claim C-SPECIFY-29 @claim C-SPECIFY-30  the planted fault turns the claim's judge red."""
    assert faults(claim, tmp_path, mut=mut) != []


@pytest.mark.parametrize("claim", CLAIMS, ids=CLAIMS)
def test_null_target_reads_red(tmp_path, claim):
    """@claim C-SPECIFY-28 @claim C-SPECIFY-29 @claim C-SPECIFY-30  a skill that does nothing fails every judge."""
    assert faults(claim, tmp_path, mut="null") != []


def fixture_table():
    why = {
        "C-SPECIFY-28": "a pass prints both paths and the owner-word line and starts no truth call; a passing resume prints it too; five not-done RUNs print none",
        "C-SPECIFY-29": "one table, rows in stage order, stated cell words, findings with handling, a stop with stopped_at and quotes",
        "C-SPECIFY-30": "a cell reads pass only for a driver pass; an item over a driver pass reads fail with the driver named",
    }
    t = {}
    for c in CLAIMS:
        t[c] = (why[c], {r: {"setup": "scratch repo, invented names, stubs", "expected": "judge returns no fault", "bad": MUTS[c]}
                         for r, _, _ in ROWS[c]()}, list(MUTS[c]))
    return t


@pytest.mark.parametrize("claim", CLAIMS, ids=CLAIMS)
def test_fixture_file_is_stored(claim):
    """@claim C-SPECIFY-28 @claim C-SPECIFY-29 @claim C-SPECIFY-30  the known-bad file loads cases and names the mutants."""
    K.check_fixture(claim, LANE, list(MUTS[claim]))


if __name__ == "__main__" and "--regen" in sys.argv:
    K.write_fixtures(LANE, fixture_table())


def test_started_truth_reads_the_call_not_the_checkout_dir():
    """@claim C-SPECIFY-28  28b: a pipeline workflow under a path holding truth-loop reads green; each truth start reads red alone."""
    from types import SimpleNamespace as NS
    d = "/" + "home/runner/work/truth-loop/truth-loop/plugins/truth-loop/skills/pipeline/scripts/"
    def run(*calls):
        return NS(calls=list(calls))
    ok = run({"kind": "script", "name": d + "design_check.py"},
             {"kind": "workflow", "name": d + "pipeline.workflow.js", "args": {"repo": "x"}},
             {"kind": "agent", "role": "author"})
    assert started_truth(ok) == []
    for bad in ({"kind": "workflow", "name": d + "truth-loop.workflow.js", "args": {}},
                {"kind": "script", "name": d + "truth-telling.py"},
                {"kind": "workflow", "name": d + "pipeline.workflow.js", "args": {"truth": True}}):
        assert started_truth(run(bad)) == [bad]
