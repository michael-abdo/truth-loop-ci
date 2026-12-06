"""Lane: run steps. Claims C-SPECIFY-03, 05, 06, 07, 08, 09, 10, 13, 14, 15, 16, 17 (docs/specs/specify-claims.md).

Each claim is a list of RUN rows (a scratch repo with invented names, stub scripts and agents; claims 0.2) and a judge that
reads the RUN's call log, file census, ledger bytes and answer. The real target is the specify skill, executed through
SPECIFY_RUNNER; skills/specify/SKILL.md is absent at BASE, so each real test reads red through need_skill(). The sample
skill (kit) shows each judge green, and each named mutant of it shows the judge red (the teeth). Resources started:
git init in tmp_path; no network, no model call.

claim gap C-SPECIFY-16 (16d): the workflow text lists six required names; inspector_model carries a default there. The test
reads the six and checks the seven the RUN passes equal those six plus inspector_model.
"""
from __future__ import annotations

import re
import sys

import pytest

sys.dont_write_bytecode = True

import specify_kit as K  # noqa: E402
from specify_kit import SLUG, SPEC_REL, MAN_REL, DESIGN, REPORT_REL, base_case, phases  # noqa: E402

LANE = "run-steps"
CLAIMS = ["C-SPECIFY-%02d" % n for n in (3, 5, 6, 7, 8, 9, 10, 13, 14, 15, 16, 17)]
WF_JS = K.HERE / "pipeline.workflow.js"
FORMULA_OK = phases(dashboard_match="pass")
FIX_CASE_PW = [phases(stopped="spec", spec="fail", err={"spec": "exit 1: R-ACME-01: no Pass/fail line found"}), phases()]


# ---------------------------------------------------------------- shared reads of one RUN

def untouched(res):
    return res.before == res.after and res.led0 == res.led1


def no_work(res):
    return not K.starts(res) and not K.wfs(res)


def ran(res):
    """A do-nothing skill must not pass: the RUN reached the workflow and ended done."""
    return bool(K.wfs(res)) and K.stop_of(res.answer) is None and K.has_handoff(res.answer)


# ---------------------------------------------------------------- judges: a RUN in, a fault list out

def j03(res):
    f = []
    changed = {k for k in set(res.before) | set(res.after) if res.before.get(k) != res.after.get(k)}
    for k in sorted(changed - {SPEC_REL, REPORT_REL}):
        f.append("03a: an extra file changed: " + k)
    if res.led0 != res.led1:
        f.append("03b: the ledger or .truth folder changed")
    for c in K.scripts(res):
        if c["name"] not in K.ALLOWED:
            f.append("03c: ran a script outside the allowed five: " + c["name"])
    if not ran(res):
        f.append("03d: the RUN never reached a done answer (a skill that does nothing passes nothing)")
    return f


def j05(name):
    def fn(res):
        f = []
        if K.reason_of(res.answer) != "missing_arg:" + name:
            f.append("05a: reason %r, wants missing_arg:%s" % (K.reason_of(res.answer), name))
        if res.calls:
            f.append("05b: %d calls ran before the stop" % len(res.calls))
        if not untouched(res):
            f.append("05c: census or ledger changed")
        return f
    return fn


def j06(res):
    f = []
    if not res.calls:
        return ["06a: no call at all"]
    first = res.calls[0]
    if first.get("kind") != "script" or first.get("name") != "design_check.py":
        return ["06a: the first call is %r, not design_check.py" % (first.get("name") or first.get("kind"))]
    want = ["--repo", str(res.repo), "--slug", SLUG, "--handoff", "--check"]
    got = K.tail(first["argv"], "design_check.py")
    if got != want:
        f.append("06b: argv %r != %r" % (got, want))
    return f


def j07(res):
    f = []
    if K.stop_of(res.answer) != "design":
        f.append("07a: stopped_at %r, wants design" % K.stop_of(res.answer))
    if not no_work(res):
        f.append("07b: an author or workflow started after a design fault")
    if not untouched(res):
        f.append("07c: census or ledger changed")
    return f


def j08_bad(res):
    f = []
    if K.stop_of(res.answer) != "design":
        f.append("08a: stopped_at %r, wants design" % K.stop_of(res.answer))
    if K.starts(res, "author"):
        f.append("08b: step 1 started after a faulty answer")
    return f


def j08_good(res):
    f = []
    if len(K.starts(res, "author")) != 1:
        f.append("08c: the good answer did not start step 1")
    if K.stop_of(res.answer) is not None:
        f.append("08c: the good answer stopped at " + str(K.stop_of(res.answer)))
    return f


def j09_ok(res):
    f = []
    a = K.starts(res, "author")
    if len(a) != 1:
        return ["09a: %d author starts, wants 1" % len(a)]
    if a[0].get("writes") != [SPEC_REL]:
        f.append("09b: author scope %r != [%s]" % (a[0].get("writes"), SPEC_REL))
    for need in (MAN_REL, DESIGN):
        if need not in (a[0].get("reads") or []):
            f.append("09c: author does not read " + need)
    return f


def j09_nofile(res):
    f = []
    if K.stop_of(res.answer) != "spec":
        f.append("09d: stopped_at %r, wants spec" % K.stop_of(res.answer))
    if K.reason_of(res.answer) != "no_spec_file":
        f.append("09d: reason %r, wants no_spec_file" % K.reason_of(res.answer))
    if K.wfs(res):
        f.append("09e: a workflow call followed an author with no file")
    return f


def spec_scope_faults(res):
    """10d: only the author and fix agents hold the spec path in their write scope."""
    return ["10d: a %s agent holds the spec path in its write scope" % c["role"]
            for c in K.starts(res) if c["role"] not in ("author", "fix") and SPEC_REL in (c.get("writes") or [])]


def j10_kept(res):
    f = spec_scope_faults(res)
    if K.starts(res, "author"):
        f.append("10a: an author started over an existing spec")
    if res.before.get(SPEC_REL) != res.after.get(SPEC_REL):
        f.append("10b: the existing spec changed")
    if not ran(res):
        f.append("10c: the RUN never reached a done answer")
    return f


def j10_rewrite(res):
    f = spec_scope_faults(res)
    if len(K.starts(res, "author")) != 1:
        f.append("10d: rewrite=true started %d authors, wants 1" % len(K.starts(res, "author")))
    if res.before.get(SPEC_REL) == res.after.get(SPEC_REL):
        f.append("10d: the spec bytes did not change")
    return f


def j13_main(model):
    def fn(res):
        f = []
        a = K.starts(res, "author")
        if len(a) != 1 or a[0].get("model") != model:
            f.append("13a: author model %r != %r" % ([x.get("model") for x in a], model))
        w = K.wfs(res)
        if not w or any(c["args"].get("author_model") != model for c in w):
            f.append("13b: a workflow call carries another author_model")
        return f
    return fn


def j13_fix(model):
    def fn(res):
        fx = K.starts(res, "fix")
        if len(fx) != 1:
            return ["13c: %d fix starts, wants 1" % len(fx)]
        return [] if fx[0].get("model") == model else ["13c: fix model %r != %r" % (fx[0].get("model"), model)]
    return fn


def j14(want):
    def fn(res):
        w = K.wfs(res)
        got = w[0]["args"].get("inspector_model") if w else None
        return [] if got == want else ["14a: inspector_model %r != %r" % (got, want)]
    return fn


def j15(res):
    f = []
    if K.reason_of(res.answer) != "same_model":
        f.append("15a: reason %r, wants same_model" % K.reason_of(res.answer))
    if res.calls:
        f.append("15b: %d calls ran before the same_model stop: %s" % (len(res.calls), [(c["kind"], c.get("role") or c.get("name")) for c in res.calls]))
    if not untouched(res):
        f.append("15c: census or ledger changed")
    return f


def wf_required():
    txt = WF_JS.read_text(encoding="utf-8")
    m = re.search(r"for \(const k of \[([^\]]+)\]\) if \(!A\[k\]\)", txt)
    assert m, "the workflow text states no required-arg list"
    return re.findall(r"'([a-z_]+)'", m.group(1))


SEVEN = {"repo", "slug", "spec", "design", "author_model", "scripts_dir", "inspector_model"}
TEN = SEVEN | {"force_inspection", "max_age_hours", "build_page"}


def j16(want):
    def fn(res):
        f = []
        w = K.wfs(res)
        if len(w) != 1:
            return ["16x: %d workflow calls, wants 1" % len(w)]
        keys = set(w[0]["args"])
        if keys != want:
            f.append("16a: key set differs: extra %s missing %s" % (sorted(keys - want), sorted(want - keys)))
        bad = keys & {"truth", "infra", "codebase", "qa"}
        if bad:
            f.append("16c: forbidden keys " + str(sorted(bad)))
        if set(wf_required()) | {"inspector_model"} != SEVEN:
            f.append("16d: the workflow's required list does not match the seven")
        return f
    return fn


def stop_not_pass(res):
    f = []
    st = K.stop_of(res.answer)
    if st is None:
        f.append("17a: the answer names no stop")
    if K.has_handoff(res.answer):
        f.append("17a: a hand-off line follows a stop")
    return f


def j17b(res):
    w = K.wfs(res)
    if not w:
        return ["17b: no workflow call"]
    return ["17b: dashboard false with a Formula: line"] if w[0]["args"].get("dashboard") is False else []


def j17c(res):
    f = []
    w = K.wfs(res)
    if not w or w[0]["args"].get("dashboard") is not False:
        f.append("17c: no dashboard:false for a spec with no formula")
    if not ran(res):
        f.append("17c: the not_run return did not read done with dashboard:false")
    return f


# ---------------------------------------------------------------- rows per claim: (row id, case, judge)

def pair(a, i):
    return base_case(args={"author_model": a, "inspector_model": i})


def rows_of(claim):
    S = SLUG
    if claim == "C-SPECIFY-03":
        return [("03-pass", base_case(), j03), ("03-fix", base_case(pw=FIX_CASE_PW), j03)]
    if claim == "C-SPECIFY-05":
        return [("05-repo", base_case(args={"repo": "@DEL"}), j05("repo")), ("05-slug", base_case(args={"slug": "@DEL"}), j05("slug")),
                ("05-design", base_case(args={"design": "@DEL"}), j05("design")), ("05-design-empty", base_case(args={"design": []}), j05("design"))]
    if claim == "C-SPECIFY-06":
        return [("06-fresh", base_case(), j06), ("06-rerun", base_case(spec=K.SPEC_OK), j06)]
    if claim == "C-SPECIFY-07":
        return [("07-exit", base_case(dc={"exit": 1, "out": '{"ok": false, "exit": 1}'}), j07),
                ("07-empty", base_case(dc={"exit": 0, "out": ""}), j07),
                ("07-manifest-absent", base_case(manifest="absent"), j07),
                ("07-manifest-other", base_case(manifest="extra"), j07)]
    if claim == "C-SPECIFY-08":
        return [("08-ok-false", base_case(dc={"exit": 0, "out": '{"ok": false, "exit": 0}'}), j08_bad),
                ("08-not-json", base_case(dc={"exit": 0, "out": "all fine"}), j08_bad),
                ("08-list", base_case(dc={"exit": 0, "out": "[]"}), j08_bad),
                ("08-missing", base_case(dc={"missing": True, "exit": 127, "out": ""}), j08_bad),
                ("08-good", base_case(), j08_good)]
    if claim == "C-SPECIFY-09":
        return [("09-one-author", base_case(), j09_ok), ("09-no-file", base_case(author_writes=None), j09_nofile)]
    if claim == "C-SPECIFY-10":
        return [("10-kept", base_case(spec=K.SPEC_OK), j10_kept), ("10-kept-false", base_case(spec=K.SPEC_OK, args={"rewrite": False}), j10_kept),
                ("10-rewrite", base_case(spec=K.SPEC_OK, args={"rewrite": True}, author_writes=K.SPEC_OK + "\nNon-goals: none\n"), j10_rewrite)]
    if claim == "C-SPECIFY-13":
        return [("13-given", base_case(args={"author_model": "opus"}), j13_main("opus")),
                ("13-fix", base_case(args={"author_model": "haiku"}, pw=FIX_CASE_PW), j13_fix("haiku")),
                ("13-default", base_case(), j13_main("sonnet"))]
    if claim == "C-SPECIFY-14":
        return [("14-default-opus", base_case(), j14("opus")),
                ("14-author-opus", base_case(args={"author_model": "opus"}), j14("sonnet")),
                ("14-author-trim-case", base_case(args={"author_model": " OPUS "}), j14("sonnet")),
                ("14-caller-kept", base_case(args={"inspector_model": "haiku"}), j14("haiku"))]
    if claim == "C-SPECIFY-15":
        return [("15-same", pair("sonnet", "sonnet"), j15), ("15-trim-case", pair("Opus", " opus "), j15),
                ("15-inside", pair("claude-opus-4", "opus"), j15), ("15-other-side", pair("sonnet", "claude-sonnet-5"), j15),
                ("15-nodefault", base_case(args={"author_model": "opus-sonnet"}), j15)]
    if claim == "C-SPECIFY-16":
        full = {"force_inspection": True, "max_age_hours": 0, "build_page": "page.html"}
        return [("16-default", base_case(author_writes=K.SPEC_FORMULA, pw=[FORMULA_OK]), j16(SEVEN)),
                ("16-full", base_case(args=full, author_writes=K.SPEC_FORMULA, pw=[FORMULA_OK]), j16(TEN))]
    if claim == "C-SPECIFY-17":
        sp = {"author_writes": K.SPEC_FORMULA}
        return [("17-stop-spec", base_case(pw=[phases(stopped="spec", spec="fail", err={"spec": "exit 2: refusal"})]), stop_not_pass),
                ("17-stop-inspection", base_case(pw=[phases(stopped="spec-inspection", spec_inspection="fail", err={"spec-inspection": "stop"})]), stop_not_pass),
                ("17-no-return", base_case(pw=[None]), stop_not_pass),
                ("17-unparseable", base_case(pw=["}{ not a return"]), stop_not_pass),
                ("17-throw", base_case(pw=["throw"]), stop_not_pass),
                ("17-not-run-formula", base_case(pw=[K.PASS3], **sp), stop_not_pass),
                ("17-formula-args", base_case(pw=[FORMULA_OK], **sp), j17b),
                ("17-noformula-not-run", base_case(), j17c)]
    raise KeyError(S)


MUTS = {
    "C-SPECIFY-03": ["specify_summary", "ledger_line", "note_file", "ledger_py"],
    "C-SPECIFY-05": ["no_arg_check", "arg_unnamed", "write_then_stop"],
    "C-SPECIFY-06": ["writing_form", "dc_after_author"],
    "C-SPECIFY-07": ["trust_empty", "exit_only"],
    "C-SPECIFY-08": ["trust_empty", "ok_ignored"],
    "C-SPECIFY-09": ["wide_scope", "two_authors", "go_without_spec", "author_blind"],
    "C-SPECIFY-10": ["always_reauthor", "rewrite_ignored", "inspector_writes_spec"],
    "C-SPECIFY-13": ["author_model_fixed", "fix_model"],
    "C-SPECIFY-14": ["both_opus", "rewrite_inspector"],
    "C-SPECIFY-15": ["swap_named", "author_first"],
    "C-SPECIFY-16": ["extra_truth", "force_max_age", "no_scripts_dir"],
    "C-SPECIFY-17": ["stop_is_pass", "throw_is_skip", "garbage_is_done", "not_run_is_pass", "dashboard_always_off"],
}
CASES = [(c, m) for c in CLAIMS for m in MUTS[c]]


def test_mutant_and_row_counts():
    """@claim C-SPECIFY-03 @claim C-SPECIFY-05 @claim C-SPECIFY-06 @claim C-SPECIFY-07 @claim C-SPECIFY-08 @claim C-SPECIFY-09
    @claim C-SPECIFY-10 @claim C-SPECIFY-13 @claim C-SPECIFY-14 @claim C-SPECIFY-15 @claim C-SPECIFY-16 @claim C-SPECIFY-17
    T-COUNT: the row table holds 2,4,2,4,5,2,3,3,4,5,2,8 rows and 34 mutants."""
    assert [len(rows_of(c)) for c in CLAIMS] == [2, 4, 2, 4, 5, 2, 3, 3, 4, 5, 2, 8]
    assert len(CASES) == 34


def test_workflow_required_list_has_six_names():
    """@claim C-SPECIFY-16  16d: the workflow's own text lists six required names (T-COUNT), read from the file."""
    assert sorted(wf_required()) == sorted(["repo", "slug", "spec", "design", "author_model", "scripts_dir"])


@pytest.mark.parametrize("claim", CLAIMS, ids=CLAIMS)
def test_claim_on_the_real_skill(tmp_path, claim):
    """@claim C-SPECIFY-03 @claim C-SPECIFY-05 @claim C-SPECIFY-06 @claim C-SPECIFY-07 @claim C-SPECIFY-08 @claim C-SPECIFY-09
    @claim C-SPECIFY-10 @claim C-SPECIFY-13 @claim C-SPECIFY-14 @claim C-SPECIFY-15 @claim C-SPECIFY-16 @claim C-SPECIFY-17
    The claim holds on the real skill, run through SPECIFY_RUNNER: red today, since skills/specify/SKILL.md does not exist."""
    K.need_skill()
    K.need_runner()
    faults = K.row_faults(rows_of(claim), tmp_path, real=True)
    assert faults == [], "%s: %s" % (claim, faults)


@pytest.mark.parametrize("claim", CLAIMS, ids=CLAIMS)
def test_judge_reads_green_on_the_sample(tmp_path, claim):
    """@claim C-SPECIFY-03 @claim C-SPECIFY-05 @claim C-SPECIFY-06 @claim C-SPECIFY-07 @claim C-SPECIFY-08 @claim C-SPECIFY-09
    @claim C-SPECIFY-10 @claim C-SPECIFY-13 @claim C-SPECIFY-14 @claim C-SPECIFY-15 @claim C-SPECIFY-16 @claim C-SPECIFY-17
    null-oracle: the sample skill, built from the design, leaves every judge green."""
    assert K.row_faults(rows_of(claim), tmp_path) == []


@pytest.mark.parametrize("claim,mut", CASES, ids=["%s-%s" % cm for cm in CASES])
def test_mutant_turns_its_claim_red(tmp_path, claim, mut):
    """@claim C-SPECIFY-03 @claim C-SPECIFY-05 @claim C-SPECIFY-06 @claim C-SPECIFY-07 @claim C-SPECIFY-08 @claim C-SPECIFY-09
    @claim C-SPECIFY-10 @claim C-SPECIFY-13 @claim C-SPECIFY-14 @claim C-SPECIFY-15 @claim C-SPECIFY-16 @claim C-SPECIFY-17
    The planted fault in the sample skill turns the claim's judge red."""
    assert K.row_faults(rows_of(claim), tmp_path, mut=mut) != []


@pytest.mark.parametrize("claim", CLAIMS, ids=CLAIMS)
def test_null_target_reads_red(tmp_path, claim):
    """@claim C-SPECIFY-03 @claim C-SPECIFY-05 @claim C-SPECIFY-06 @claim C-SPECIFY-07 @claim C-SPECIFY-08 @claim C-SPECIFY-09
    @claim C-SPECIFY-10 @claim C-SPECIFY-13 @claim C-SPECIFY-14 @claim C-SPECIFY-15 @claim C-SPECIFY-16 @claim C-SPECIFY-17
    A skill that does nothing (no call, the word done) fails every claim's judge."""
    assert K.row_faults(rows_of(claim), tmp_path, mut="null") != []


def fixture_table():
    t = {}
    why = {
        "C-SPECIFY-03": "a RUN adds no ledger row, no .truth file and no file besides the spec and the report",
        "C-SPECIFY-05": "four bad arg sets stop with missing_arg:<name> before any call",
        "C-SPECIFY-06": "design_check.py runs first with --repo R --slug S --handoff --check",
        "C-SPECIFY-07": "four design faults stop at design before any author or workflow call",
        "C-SPECIFY-08": "four faulty design_check answers stop; the good answer starts step 1",
        "C-SPECIFY-09": "one author, scope the spec, reads manifest and design; no file means a stop at spec",
        "C-SPECIFY-10": "an existing spec stays unless rewrite is true",
        "C-SPECIFY-13": "author_model reaches the author, the workflow and the fix agent as given",
        "C-SPECIFY-14": "the inspector defaults to the first unrelated of opus, sonnet; a caller value stays",
        "C-SPECIFY-15": "four related author/inspector pairs, and an author related to both defaults with no inspector, stop with same_model",
        "C-SPECIFY-16": "the workflow call holds seven keys by default, ten when full, no truth/infra/codebase/qa",
        "C-SPECIFY-17": "six bad workflow returns stop; dashboard:false only for a spec with no Formula:",
    }
    for c in CLAIMS:
        cases = {r: {"setup": "scratch repo, invented names, stub scripts and agents", "expected": "judge returns no fault", "bad": list(MUTS[c])}
                 for r, _, _ in rows_of(c)}
        t[c] = (why[c], cases, list(MUTS[c]))
    return t


@pytest.mark.parametrize("claim", CLAIMS, ids=CLAIMS)
def test_fixture_file_is_stored(claim):
    """@claim C-SPECIFY-03 @claim C-SPECIFY-05 @claim C-SPECIFY-06 @claim C-SPECIFY-07 @claim C-SPECIFY-08 @claim C-SPECIFY-09
    @claim C-SPECIFY-10 @claim C-SPECIFY-13 @claim C-SPECIFY-14 @claim C-SPECIFY-15 @claim C-SPECIFY-16 @claim C-SPECIFY-17
    The known-bad file loads one case per row and names the lane's mutants."""
    K.check_fixture(claim, LANE, MUTS[claim])


if __name__ == "__main__" and "--regen" in sys.argv:
    K.write_fixtures(LANE, fixture_table())
