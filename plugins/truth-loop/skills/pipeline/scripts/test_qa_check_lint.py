"""Lane qa-lint: claims C-STAGE-01 .. C-STAGE-10 of docs/specs/staging-qa-claims.md (QC `--lint`, the usage gate,
the fence, the check file keys, the hashes, the reporting rules).

Every live test runs the real `qa_check.py` (and `gate_phase.py` for the gate rows) as a subprocess with `python3 -I`
on a fresh temp git repo of invented names (acme). Today `qa_check.py` does not exist, so each live test reads RED
at its first line (`K.need`), never a skip. The offline half keeps the verdict honest: every row stores the
observable effect of each mutant the claims doc names, and the verdict must say NO to all of them; swapping the
verdict for one that accepts everything must read red; a patch that hits nothing is an error.

Run the lane:    nice -n 19 python3 -m pytest -q test_qa_check_lint.py -p no:cacheprovider --basetemp=<dir>
Rewrite fixtures: python3 test_qa_check_lint.py --regen
"""
import hashlib
import json
import os
import shutil
import subprocess
import sys

import pytest

import qa_kit as K
import qa_proof as P

LANE = "qa-lint"
QCS = "qa_check.py"
S = ["--slug", "acme"]
BUILD = ["build", "ok"]
DRV = ["driver", "all-ran"]
LINT_OK = "qa: lint ok checks=3\n"
LINT_OK_RC = {"rc": 0, "out": LINT_OK, "err": ""}
RING1_OK = "qa: ring=1 checks=3 pass=3 fail=0 blocked=0 sha=" + K.SHORT_FH
B1_OUT = "build ok " + K.BUILD_ID + " driver_version=a0525dcd5b68\ntimeout_s=900\n"
XSTEPS = {
    "wchecks": lambda w, rel, kw: w.write(rel, K.checks_text(**kw)),
    "outcf": lambda w, name: open(os.path.join(w.out, name), "wb").write(w.read(w.CF)),
    "outsp": lambda w, name: open(os.path.join(w.out, name), "wb").write(w.read(w.SP)),
}
SCEN = {}


def _gate_pair(tag, setup, qargs, d_exp, g_exp, gate_act, mut_d=(), mut_g=(), **kw):
    """The doc's rows run a QC mode directly and through GP; one row each."""
    return [P.R(tag + "-direct", ["qc"] + S + qargs, d_exp, setup=setup, mut=mut_d, **kw),
            P.R(tag + "-gate", [gate_act], g_exp, setup=setup, mut=mut_g, **kw)]


def _gexp(rc, status, qexit, first, nbytes=None, **more):
    """A gate row's expectation: GP exit, GP's own status, QC's exit, the row's report first line, one new row."""
    g = {"ok": status == "pass", "status": status, "exit": rc, "checker.exit": qexit}
    if nbytes is not None:
        g["checker.stdout_bytes"] = nbytes
    e = {"exit": rc, "gp": g, "delta": 1, "row": {"status": status}, "report_first": first}
    e.update(more)
    return e


# ---------------------------------------------------------------------------------------------------------
# C-STAGE-01: usage refusals
# ---------------------------------------------------------------------------------------------------------
def _c01():
    H41 = "abcdef0123" * 4 + "a"
    usage = {"exit": 2, "stdout_bytes": 0, "stderr_lines": 1, "unchanged": True}
    argv = [
        ("01a", S + ["--lint", "--bogus"]), ("01b", S + ["--lint", "--build", "--commit", "abcdef1"]),
        ("01c", S + ["--ring", "3"]), ("01d", S + ["--build", "--commit", "abc"]),
        ("01e", S + ["--build", "--commit", H41]), ("01f", S + ["--lint", "--commit", "abcdef1"]),
        ("01g", S + ["--ring", "1", "--adapters", "x"]), ("01h", S + ["--ring", "2", "--spec", "x"]),
        ("01i", S + ["--build", "--commit", "abcdef1", "--spec", "x"]), ("01j", ["--lint"]),
        ("01k", ["--slug", "../x", "--lint"]), ("01l", ["--slug", "", "--lint"]),
        ("01m", S + S + ["--lint"]), ("01n", S + ["--lint", "--check-file"]), ("01o", list(S)),
        ("01p", S + ["--ring", "1", "--ring", "2"]), ("01q", S + ["--prune", "--commit", "abcdef1"]),
        ("01r", S + ["--build"]), ("01s", S + ["--lin"]), ("01t", S + ["--lint", "--build-read", "x"]),
        ("01u", ["--slug", "acme!", "--lint"]), ("01v", ["--slug", "acme/x", "--lint"]),
        ("01w", ["--slug", ".acme", "--lint"]), ("01x", ["--slug", "acme\n", "--lint"]),
    ]
    mut = {
        "01a": [("usage-on-stdout", {"out": "usage: qa_check.py [-h] --repo REPO --slug SLUG\n", "err": ""}),
                ("gitignore-before-argv-check", {"changed": [["file", "repo/.truth/.gitignore"]]})],
        "01c": [("ring3-read-as-ring1", {"out": "no_verdict no_header\n", "err": ""})],
        "01m": [("repeat-last-wins", LINT_OK_RC)], "01s": [("allow-abbrev-on", LINT_OK_RC)],
        "01t": [("build-read-in-any-mode", LINT_OK_RC)],
        "01u": [("slug-no-end-anchor", LINT_OK_RC)], "01v": [("slug-no-end-anchor", LINT_OK_RC)],
        "01x": [("slug-dollar-anchor", LINT_OK_RC)],
    }
    rows = [P.R(n, ["qc"] + a, usage, mut=mut.get(n, ()), snap=["repo", "out"]) for n, a in argv]
    rows.append(P.R("01y", ["qcr", "--repo", "@OUT@/nope"] + S + ["--lint"], {"exit": 2, "absent": "@OUT@/nope"},
                    mut=[("creates-the-repo-folder", {"absent_ok": False})], absent_path="@OUT@/nope"))
    ok = {"exit": 0, "stdout": LINT_OK}
    rows.append(P.R("01z1-default", ["qc"] + S + ["--lint"], ok))
    rows.append(P.R("01z2-slug-v1.2-x_y", ["qc", "--slug", "v1.2-x_y", "--lint"], ok,
                    setup=[["cf", [["replace", 'slug = "acme"', 'slug = "v1.2-x_y"']]],
                           ["move", K.World.CF, "docs/qa/v1.2-x_y-checks.toml"]],
                    mut=[("slug-letters-only", {"rc": 2, "out": "", "err": "bad slug\n"})]))
    rows.append(P.R("01z3-check-file", ["qc"] + S + ["--lint", "--check-file", "@REPO@/qa-files/acme-checks.toml"], ok,
                    setup=[["move", K.World.CF, "qa-files/acme-checks.toml"],
                           ["wchecks", K.World.CF, {"blocks": [1, 2]}]],
                    mut=[("check-file-read-then-ignored", {"rc": 1, "out": "qa: lint fail checks=2 findings=1\n"})]))
    rows.append(P.R("01z3b-decoy-alone", ["qc"] + S + ["--lint"],
                    {"exit": 1, "first": "qa: lint fail checks=2 findings=1"},
                    world={"checks": {"blocks": [1, 2]}}))
    rows.append(P.R("01z4-check-file-none", ["qc"] + S + ["--lint", "--check-file", "@REPO@/qa-files/none.toml"],
                    {"exit_nonzero": True, "no_text": "qa: lint ok"},
                    mut=[("missing-check-file-read-as-default", LINT_OK_RC)]))
    rows.append(P.R("01z5-config", ["qc"] + S + ["--build", "--commit", "abcdef1", "--adapters", "@OUT@/adapters",
                                                 "--config", "@REPO@/conf/stage.toml"],
                    {"exit": 0, "stdout": B1_OUT},
                    setup=[["br", "ok"], ["move", K.World.CFG, "conf/stage.toml"]],
                    mut=[("config-ignored", {"rc": 2, "out": "no_config\n"})]))
    # 01ev1-01ev5 (R-STAGE-01 lists "flag without its value" as a usage refusal; an empty string holds no value, so it
    # never falls back to the option's default). Each runs where the default path of that option holds a good file, so
    # the empty value is the only fault: a QC that reads `''` as "use the default" would run clean (rc 0).
    ev = "empty-value-means-default"
    ev_build = {"rc": 0, "out": "build ok " + K.BUILD_ID + " driver_version=0123456789ab\ntimeout_s=900\n", "err": ""}
    # The default adapters folder sits beside the script and holds the real driver's file (openclaw.md), so 01ev4 and
    # 01ev5 run with the config's driver set to openclaw and BR mode ok at its default path.
    ev_world = {"driver": "openclaw"}
    ev_setup = [["br", "ok"]]
    BUILD_EV = S + ["--build", "--commit", "abcdef1"]
    rows += [
        P.R("01ev1", ["qc"] + S + ["--lint", "--check-file", ""], usage, mut=[(ev, LINT_OK_RC)], snap=["repo", "out"]),
        P.R("01ev2", ["qc"] + S + ["--lint", "--spec", ""], usage, mut=[(ev, LINT_OK_RC)], snap=["repo", "out"]),
        P.R("01ev3", ["qc"] + S + ["--lint", "--config", ""], usage, mut=[(ev, LINT_OK_RC)], snap=["repo", "out"]),
        P.R("01ev4", ["qc"] + BUILD_EV + ["--build-read", ""], usage, setup=ev_setup, world=ev_world,
            mut=[(ev, ev_build)], snap=["repo", "out"]),
        P.R("01ev5", ["qc"] + BUILD_EV + ["--adapters", ""], usage, setup=ev_setup, world=ev_world,
            mut=[(ev, ev_build)], snap=["repo", "out"]),
    ]
    # The same argv with a REAL path to the good file gets past usage (the empty value is the only difference).
    build_ok = {"exit": 0, "first_prefix": "build ok " + K.BUILD_ID + " driver_version="}
    rows += [
        P.R("01ev2-real", ["qc"] + S + ["--lint", "--spec", "@REPO@/" + K.World.SP], ok,
            mut=[("real-spec-path-refused", {"rc": 2, "out": "", "err": "usage: x\n"})]),
        P.R("01ev3-real", ["qc"] + S + ["--lint", "--config", "@REPO@/" + K.World.CFG], ok,
            mut=[("real-config-path-refused", {"rc": 2, "out": "", "err": "usage: x\n"})]),
        P.R("01ev4-real", ["qc"] + BUILD_EV + ["--build-read", "@REPO@/.truth/qa/acme/build-read.json"], build_ok,
            setup=ev_setup, world=ev_world,
            mut=[("real-build-read-path-refused", {"rc": 2, "out": "", "err": "usage: x\n"})]),
        P.R("01ev5-real", ["qc"] + BUILD_EV + ["--adapters", "@OUT@/adapters"], build_ok,
            setup=ev_setup + [["outwrite", "adapters/openclaw.md", "openclaw driver\n"]], world=ev_world,
            mut=[("real-adapters-path-refused", {"rc": 2, "out": "", "err": "usage: x\n"})]),
    ]
    return P.scen("C-STAGE-01", LANE,
                  ["ring3-read-as-ring1", "usage-on-stdout", "gitignore-before-argv-check", "allow-abbrev-on",
                   "repeat-last-wins", "build-read-in-any-mode", "slug-no-end-anchor", "slug-dollar-anchor",
                   "slug-letters-only", "check-file-read-then-ignored", "config-ignored",
                   "creates-the-repo-folder", "missing-check-file-read-as-default", ev,
                   "real-spec-path-refused", "real-config-path-refused", "real-build-read-path-refused",
                   "real-adapters-path-refused"], rows)


SCEN["C-STAGE-01"] = _c01()


# ---------------------------------------------------------------------------------------------------------
# C-STAGE-02: the first line and the gate rule
# ---------------------------------------------------------------------------------------------------------
def _c02():
    def lint_fail(n, k):
        return "qa: lint fail checks=%d findings=%d" % (n, k)

    rough1 = [["replace", 'kind = "equals"', 'kind = "roughly"', "QA-ACME-01"]]
    rough12 = rough1 + [["replace", 'kind = "contains"', 'kind = "roughly"', "QA-ACME-02"]]
    nocheck = [["cut_after", 'spec = "docs/specs/acme-spec.md"\n', ""]]
    rows = []
    rows += _gate_pair("02a", [], ["--lint"], {"exit": 0, "stdout": LINT_OK},
                       _gexp(0, "pass", 0, "qa: lint ok checks=3", 21), "gl",
                       mut_d=[("ok-with-a-finding-line", {"out": LINT_OK + "unknown_kind QA-ACME-01\n"})])
    rows += _gate_pair("02b", [["cf", rough1]], ["--lint"],
                       {"exit": 1, "stdout": lint_fail(3, 1) + "\nunknown_kind QA-ACME-01\n"},
                       _gexp(1, "fail", 1, lint_fail(3, 1)), "gl",
                       mut_d=[("summary-line-last", {"out": "unknown_kind QA-ACME-01\n" + lint_fail(3, 1) + "\n"})])
    rows += _gate_pair("02c", [["cf", nocheck]], ["--lint"], {"exit": 2, "first": "no_verdict zero_checks"},
                       _gexp(1, "fail", 2, "no_verdict zero_checks"), "gl",
                       mut_d=[("zero-checks-exits-1", {"rc": 1})])
    rows += _gate_pair("02d", [BUILD, DRV], ["--ring", "1"], {"exit": 0, "stdout": RING1_OK + "\n"},
                       _gexp(0, "pass", 0, RING1_OK), "gs",
                       mut_d=[("sha-from-check-hash", {"out": RING1_OK.replace(K.SHORT_FH, K.PIN["CH1"][:12]) + "\n"}),
                              ("sha-16-hex", {"out": RING1_OK.replace(K.SHORT_FH, K.PIN["FH"][:16]) + "\n"})])
    rows += _gate_pair("02e", [BUILD, ["driver", "one-expect-fail"]], ["--ring", "1"],
                       {"exit": 1, "first": "qa: ring=1 checks=3 pass=2 fail=1 blocked=0 sha=" + K.SHORT_FH,
                        "findings_exact": ["expect_failed QA-ACME-01"]},
                       _gexp(1, "fail", 1, "qa: ring=1 checks=3 pass=2 fail=1 blocked=0 sha=" + K.SHORT_FH), "gs")
    rows += _gate_pair("02f", [BUILD, ["driver", "stale-header"]], ["--ring", "1"],
                       {"exit": 2, "first_prefix": "no_verdict build_mismatch"},
                       {"exit": 1, "gp": {"ok": False, "status": "fail", "checker.exit": 2}, "delta": 1,
                        "row": {"status": "fail"}, "report_prefix": "no_verdict build_mismatch"}, "gs")
    rows += _gate_pair("02g", [BUILD], ["--ring", "1"], {"exit": 2, "first": "no_verdict no_header"},
                       {"exit": 2, "gp": {"error": "input_missing: .truth/qa/acme/staging/evidence.json",
                                          "row_id": None},
                        "delta": 0}, "gs")
    rows += _gate_pair("02h-two-findings-one-name", [["cf", rough12]], ["--lint"],
                       {"exit": 1, "first": lint_fail(3, 2),
                        "findings_exact": ["unknown_kind QA-ACME-01", "unknown_kind QA-ACME-02"], "k_equals_lines": True},
                       _gexp(1, "fail", 1, lint_fail(3, 2)), "gl",
                       mut_d=[("findings-counts-distinct-names", {"out": lint_fail(3, 1) +
                                                                  "\nunknown_kind QA-ACME-01\nunknown_kind QA-ACME-02\n"})])
    ring2 = "qa: ring=2 checks=3 pass=3 fail=0 blocked=0 sha=" + K.SHORT_FH
    rows.append(P.R("02i-ring2-first-line", ["qc"] + S + ["--ring", "2"],
                    {"exit": 0, "stdout": ring2 + " false_positive=0\n"},
                    setup=[BUILD, DRV, ["gs"], ["p3"]],
                    mut=[("ring2-no-false-positive", {"out": ring2 + "\n"})]))
    return P.scen("C-STAGE-02", LANE,
                  ["ok-with-a-finding-line", "findings-counts-distinct-names", "sha-from-check-hash", "sha-16-hex",
                   "zero-checks-exits-1", "summary-line-last", "ring2-no-false-positive"], rows)


SCEN["C-STAGE-02"] = _c02()


# ---------------------------------------------------------------------------------------------------------
# C-STAGE-03: the fence
# ---------------------------------------------------------------------------------------------------------
def _c03():
    keep = [["write", ".truth/qa/widget/keep.txt", "keep\n"], ["outwrite", "canary.txt", "canary\n"]]
    fence = {"snap": ["repo", "home", "tmp", "out"], "ignore": "fence"}
    mut_fence = [("cache-file-in-qa-folder", {"changed": [["file", "repo/.truth/qa/.cache"]]}),
                 ("write-under-widget", {"changed": [["file", "repo/.truth/qa/widget/keep.txt"]]}),
                 ("qc-rewrites-the-check-file", {"changed": [["file", "repo/docs/qa/acme-checks.toml"]]})]
    g1 = [BUILD, DRV]
    modes = [
        ("03a-lint", keep, ["--lint"], {"exit": 0, "first": "qa: lint ok checks=3"}),
        ("03a-build", keep + [["br", "ok"]], ["--build", "--commit", "abcdef1", "--adapters", "@OUT@/adapters"],
         {"exit": 0, "first_prefix": "build ok "}),
        ("03a-ring1", keep + g1, ["--ring", "1"], {"exit": 0, "first": RING1_OK}),
        ("03a-ring2", keep + g1 + [["gs"], ["p3"]], ["--ring", "2"],
         {"exit": 0, "first": "qa: ring=2 checks=3 pass=3 fail=0 blocked=0 sha=" + K.SHORT_FH + " false_positive=0"}),
        ("03a-same-set", keep + g1 + [["gs"], ["p3"], ["gm"]], ["--same-set"],
         {"exit": 0, "first_prefix": "same-set ok sha="}),
        ("03a-verify-evidence", keep + g1, ["--verify-evidence"], {"exit": 0, "first_prefix": "evidence ok files="}),
        ("03a-prune", keep + g1, ["--prune"], {"exit": 0, "first_prefix": "prune removed="}),
    ]
    rows = []
    for name, setup, args, exp in modes:
        e = dict(exp, unchanged=True)
        rows.append(P.R(name, ["qc"] + S + args, e, setup=setup, mut=mut_fence if name == "03a-lint" else mut_fence[:2],
                        **fence))
    rows.append(P.R("03b-link-lint", ["qc"] + S + ["--lint"], {"exit_nonzero": True, "no_text": "qa: lint ok"},
                    setup=[["linkout", K.World.CF, "c.toml"]], mut=[("check-file-link-followed", LINT_OK_RC)]))
    rows.append(P.R("03b-link-build", ["qc"] + S + ["--build", "--commit", "abcdef1", "--adapters", "@OUT@/adapters"],
                    {"exit": 2, "first": "no_check_file"}, setup=[["br", "ok"], ["linkout", K.World.CF, "c.toml"]],
                    mut=[("check-file-link-followed", {"rc": 0, "out": B1_OUT})]))
    rows.append(P.R("03c-check-file-outside", ["qc"] + S + ["--lint", "--check-file", "@OUT@/c.toml"],
                    {"exit_nonzero": True, "no_text": "qa: lint ok"}, setup=[["outcf", "c.toml"]],
                    mut=[("check-file-link-followed", LINT_OK_RC)]))
    rows.append(P.R("03c-spec-outside", ["qc"] + S + ["--lint", "--spec", "@OUT@/s.md"],
                    {"exit_nonzero": True, "no_text": "qa: lint ok"}, setup=[["outsp", "s.md"]],
                    mut=[("check-file-link-followed", LINT_OK_RC)]))
    rows.append(P.R("03d-same-set-no-mike-test-row", ["qc"] + S + ["--same-set"], {"exit": 2, "unchanged": True},
                    setup=g1 + [["gs"]], snap=["tmp"], mut=[("same-set-temp-folder-left", {"changed": [["dir", "tmp/qa-same-set"]]})]))
    return P.scen("C-STAGE-03", LANE,
                  ["cache-file-in-qa-folder", "write-under-widget", "same-set-temp-folder-left",
                   "check-file-link-followed", "qc-rewrites-the-check-file"], rows)


SCEN["C-STAGE-03"] = _c03()


# ---------------------------------------------------------------------------------------------------------
# Edit rows: one edit on CHECKS_A, then `--lint`
# ---------------------------------------------------------------------------------------------------------
OPEN = '{do = "open", at = "/orders/1"}'
READ = '{do = "read", target = "Order total", as = "total"}'
STEPS1 = "steps = [%s, %s]" % (OPEN, READ)
EXPECT1 = 'expect = {kind = "equals", read = "total", value = "120.00"}'
BAD_RC1 = lambda *names: {"rc": 1, "out": "qa: lint fail checks=3 findings=%d\n" % len(names) +
                          "".join(n + "\n" for n in names), "err": ""}


def rep(old, new, cid="QA-ACME-01"):
    return ["replace", old, new, cid]


def steps1(new):
    return rep(STEPS1, "steps = [%s]" % new)


def LFX(*findings):
    """Exit 1, the summary line of C-STAGE-02, and exactly these finding lines."""
    return {"exit": 1, "first": "qa: lint fail checks=3 findings=%d" % len(findings),
            "findings_exact": list(findings)}


def NAMES(cid="QA-ACME-01"):
    """Exit 1 with at least one finding line naming the check (the finding name stays unpinned)."""
    return {"exit": 1, "first_prefix": "qa: lint fail checks=3 findings=", "names_id": cid, "k_equals_lines": True}


def edit_row(name, ops, exp, **kw):
    return P.R(name, ["qc"] + S + ["--lint"], exp, setup=[["cf", ops]], **kw)


def z_row(name):
    return P.R(name, ["qc"] + S + ["--lint"], {"exit": 0, "stdout": LINT_OK})


# ---------------------------------------------------------------------------------------------------------
# C-STAGE-04: top keys and check keys
# ---------------------------------------------------------------------------------------------------------
def _c04():
    sl1 = 'spec_line_sha256 = "%s"' % K.PIN["SL1"]
    bf = {"exit": 1, "first": "qa: lint fail checks=3 findings=1", "findings_prefix": "bad_file "}
    ex = lambda rc_ok=LINT_OK_RC: rc_ok
    rows = [
        edit_row("04a", [["delete", 'expect_text = "The total reads 120.00."']], LFX("bad_check QA-ACME-01"),
                 mut=[("missing-key-read-as-blank", LINT_OK_RC)]),
        edit_row("04b", [["insert_after", 'human_only = ""', 'note = "x"', "QA-ACME-01"]], LFX("bad_check QA-ACME-01"),
                 mut=[("extra-check-keys-ignored", LINT_OK_RC)]),
        edit_row("04c", [["replace", 'slug = "acme"', 'slug = "other"']], bf),
        edit_row("04d", [["replace", 'schema = "truth-qa-checks/1"', 'schema = "truth-qa-checks/2"']], bf,
                 mut=[("schema-tested-by-startswith", LINT_OK_RC)]),
        edit_row("04e", [["insert_after", 'spec = "docs/specs/acme-spec.md"', 'owner = "x"']], bf,
                 mut=[("top-keys-never-checked", LINT_OK_RC)]),
        edit_row("04f", [["delete", 'spec = "docs/specs/acme-spec.md"']],
                 {"exit": 1, "first_prefix": "qa: lint fail checks=", "findings_prefix": "bad_file "}),
        edit_row("04g", [["cut_after", "[[check", "\n"]],
                 {"exit": 1, "first_prefix": "qa: lint fail checks=", "findings_prefix": "bad_file "}),
        edit_row("04h-abc", [rep(sl1, 'spec_line_sha256 = "ABC"')], NAMES()),
        edit_row("04h-upper", [rep(sl1, sl1.upper().replace("SPEC_LINE_SHA256", "spec_line_sha256"))], NAMES()),
        edit_row("04i", [rep('title = "Order total"', 'title = " "')], NAMES()),
        edit_row("04j-empty", [rep('plain = ["Open order 1.", "Read the order total."]', "plain = []")], NAMES()),
        edit_row("04j-blank", [rep('plain = ["Open order 1.", "Read the order total."]',
                                   'plain = ["Open order 1.", " "]')], NAMES()),
        edit_row("04k", [steps1("")], NAMES()),
        edit_row("04l-no-reason", [["append", '\n[[exempt]]\nrequirement = "R-ACME-03"\n']],
                 {"exit": 1, "findings_contains": ["exempt_no_reason R-ACME-03"]}),
        edit_row("04l-blank-reason", [["append", '\n[[exempt]]\nrequirement = "R-ACME-03"\nreason = " "\n']],
                 {"exit": 1, "findings_contains": ["exempt_no_reason R-ACME-03"]}),
        z_row("04z"),
    ]
    return P.scen("C-STAGE-04", LANE,
                  ["extra-check-keys-ignored", "missing-key-read-as-blank", "schema-tested-by-startswith",
                   "top-keys-never-checked"], rows)


SCEN["C-STAGE-04"] = _c04()


# ---------------------------------------------------------------------------------------------------------
# C-STAGE-05: the step and expect grammar
# ---------------------------------------------------------------------------------------------------------
def _c05():
    sel = lambda t: steps1(OPEN + ', {do = "read", target = "%s", as = "total"}' % t)
    sel_exp = {"exit": 1, "findings_contains": ["selector_target QA-ACME-01"]}
    exp_ops = lambda e: rep(EXPECT1, "expect = " + e)
    ok_steps = ('{do = "open", at = "/orders/1"}, {do = "wait_for", target = "Order total"}, '
                '{do = "type", target = "Search", text = "1"}, {do = "click", target = "Go"}, ' + READ)
    rows = [
        edit_row("05a", [steps1(OPEN + ', {do = "click"}, ' + READ)], LFX("bad_step QA-ACME-01")),
        edit_row("05b", [steps1(OPEN + ', {do = "hover", target = "x"}, ' + READ)], LFX("unknown_verb QA-ACME-01")),
        edit_row("05c", [rep(EXPECT1, EXPECT1.replace("equals", "roughly"))], LFX("unknown_kind QA-ACME-01")),
        edit_row("05d-total-span", [sel(".total > span")], LFX("selector_target QA-ACME-01")),
        edit_row("05d-hash", [sel("#total")], sel_exp),
        edit_row("05d-dot", [sel(".total")], sel_exp, mut=[("selector-detected-on-hash-only", LINT_OK_RC)]),
        edit_row("05d-index", [sel("items[1]")], sel_exp, mut=[("selector-detected-on-hash-only", LINT_OK_RC)]),
        edit_row("05d-colons", [sel("a::b")], sel_exp),
        edit_row("05d-xpath", [sel("//div")], sel_exp),
        edit_row("05e", [steps1(OPEN)], LFX("no_read QA-ACME-01", "bad_expect QA-ACME-01")),
        edit_row("05f-visible-value", [exp_ops('{kind = "visible", read = "total", value = "x"}')],
                 LFX("bad_expect QA-ACME-01"), mut=[("value-allowed-on-visible", LINT_OK_RC)]),
        edit_row("05f-equals-no-value", [exp_ops('{kind = "equals", read = "total"}')],
                 LFX("bad_expect QA-ACME-01"), mut=[("missing-value-allowed-on-equals", LINT_OK_RC)]),
        edit_row("05f-read-nope", [exp_ops('{kind = "equals", read = "nope", value = "120.00"}')],
                 LFX("bad_expect QA-ACME-01"), mut=[("as-names-unchecked-against-read", LINT_OK_RC)]),
        edit_row("05f-absent-value", [exp_ops('{kind = "absent", read = "total", value = "x"}')],
                 LFX("bad_expect QA-ACME-01"), mut=[("value-allowed-on-absent", LINT_OK_RC)]),
        edit_row("05g", [steps1(OPEN + ', {do = "type", target = "Search"}, ' + READ)], LFX("bad_step QA-ACME-01")),
        edit_row("05h", [rep('human_only = ""', 'human_only = "Feel the button click."')], {"exit": 0, "stdout": LINT_OK}),
        edit_row("05i-at", [rep(STEPS1, STEPS1.replace('at = "/orders/1"', 'at = "orders/1"'))], NAMES()),
        edit_row("05i-as-case", [steps1(OPEN + ', {do = "read", target = "Order total", as = "Total"}'),
                                 exp_ops('{kind = "equals", read = "Total", value = "120.00"}')], NAMES()),
        edit_row("05i-second-read", [steps1(OPEN + ", " + READ + ", " + READ)], NAMES()),
        edit_row("05i-three", [rep('expect = {kind = "count", read = "count", value = "3"}',
                                   'expect = {kind = "count", read = "count", value = "three"}', "QA-ACME-03")],
                 NAMES("QA-ACME-03")),
        edit_row("05i-regex", [exp_ops('{kind = "matches", read = "total", value = "("}')], NAMES()),
        edit_row("05i-blank-target", [sel(" ")], NAMES()),
        edit_row("05j-steps", [steps1(ok_steps)], {"exit": 0, "stdout": LINT_OK},
                 mut=[("wait-for-missing-from-verbs", BAD_RC1("unknown_verb QA-ACME-01"))]),
        edit_row("05j-matches", [steps1(ok_steps), exp_ops("{kind = \"matches\", read = \"total\", value = '^1[0-9]{2}\\.00$'}")],
                 {"exit": 0, "stdout": LINT_OK}),
        edit_row("05j-visible", [steps1(ok_steps), exp_ops('{kind = "visible", read = "total"}')],
                 {"exit": 0, "stdout": LINT_OK}),
        edit_row("05j-absent", [steps1(ok_steps), exp_ops('{kind = "absent", read = "total"}')],
                 {"exit": 0, "stdout": LINT_OK}),
        z_row("05z"),
    ]
    return P.scen("C-STAGE-05", LANE,
                  ["wait-for-missing-from-verbs", "selector-detected-on-hash-only", "value-allowed-on-visible",
                   "missing-value-allowed-on-equals", "as-names-unchecked-against-read",
                   "value-allowed-on-absent"], rows)


SCEN["C-STAGE-05"] = _c05()


# ---------------------------------------------------------------------------------------------------------
# Shared pieces of C-STAGE-06..10
# ---------------------------------------------------------------------------------------------------------
LINT = ["qc"] + S + ["--lint"]
NOCHECK = [["cut_after", 'spec = "docs/specs/acme-spec.md"\n', ""]]  # the top keys only
SL_LF = "841aaca4317de5be6c31241f7cad75abf6b3a325dbd78bd6eb8ebe2a4bd42e9a"  # SL1 line plus its LF (C-07)
SL_CHANGED = "badb541a9cc2f3d1eeddb42ee4001d85928205e03b070d3a3c463a110c6de18c"  # R-ACME-01 reworded (C-07)
ALL3 = {"rc": 1, "out": "qa: lint fail checks=3 findings=3\nspec_moved QA-ACME-01\nspec_moved QA-ACME-02\n"
                        "spec_moved QA-ACME-03\n", "err": ""}
PF1 = "Pass/fail: the order page total reads 120.00"


def blk(n, *repls):
    """Check block n as the checks file holds it (placeholder filled), after the given (old, new) edits."""
    b = "\n" + K.CHECK_BLOCKS[n].replace("@SL%d@" % n, K.sl(n))
    for old, new in repls:
        assert b.count(old) == 1, old
        b = b.replace(old, new)
    return b


def exempt(req, reason=None):
    t = '\n[[exempt]]\nrequirement = "%s"\n' % req
    return t + ('reason = "%s"\n' % reason if reason is not None else "")


def act_seeds(w, *args):
    """C-08c: one QC run under -I twice (the seed stays ignored), and under -s with seeds 0 and 1 (honoured)."""
    script = K.script_path(QCS, w.tree)
    runs = []
    for flags, seed in (("-I", None), ("-I", None), ("-s", "0"), ("-s", "1")):
        env = w.env()
        if seed is not None:
            env["PYTHONHASHSEED"] = seed
        runs.append(K.run_cmd([sys.executable, flags, script, "--repo", w.repo] + list(args), w.cwd, env))
    first = runs[0]
    first.obs_extra = {"same_runs": all(r.out_b == first.out_b and r.rc == first.rc for r in runs)}
    return first


XACTS = {"seeds": act_seeds}
TWO = {"checks": {"blocks": [1, 2]}}  # CHECKS_A minus QA-ACME-03


# ---------------------------------------------------------------------------------------------------------
# C-STAGE-06: requirement and element coverage; a gap and an empty set never pass
# ---------------------------------------------------------------------------------------------------------
def _row_06b2():
    """06b2: an exempt with no reason reads exit 1 and `exempt_no_reason R-ACME-03` (R-STAGE-02's own finding). A build
    may add `uncovered_requirement R-ACME-03` or leave it out (spec-literal R-STAGE-04 counts the entry as present),
    so both stored good observations read clean."""
    r = P.R("06b2", LINT, {"exit": 1, "findings_contains": ["exempt_no_reason R-ACME-03"]}, world=TWO,
            setup=[["cf", [["append", exempt("R-ACME-03")]]]],
            mut=[("exempt-without-reason-counts", {"rc": 0, "out": "qa: lint ok checks=2\n", "err": ""}),
                 ("exempt-no-reason-not-reported", {"rc": 1, "out": "qa: lint fail checks=2 findings=1\n"
                                                                     "uncovered_requirement R-ACME-03\n", "err": ""})])
    r["good"].append({"obs": P.derive(r["good"][0]["obs"], {"out": "qa: lint fail checks=2 findings=2\n"
                                                                    "exempt_no_reason R-ACME-03\n"
                                                                    "uncovered_requirement R-ACME-03\n"})})
    return r


def _c06():
    ok2 = {"exit": 0, "stdout": "qa: lint ok checks=2\n"}
    unc3 = "qa: lint fail checks=2 findings=1\nuncovered_requirement R-ACME-03\n"
    el = lambda new: rep('element = "E-ACME-02"', 'element = "%s"' % new, "QA-ACME-02")
    rows = [
        P.R("06a", LINT, {"exit": 1, "stdout": unc3}, world=TWO,
            mut=[("uncovered-ignored", {"rc": 0, "out": "qa: lint ok checks=2\n", "err": ""})]),
        P.R("06b", LINT, ok2, world=TWO, setup=[["cf", [["append", exempt("R-ACME-03", "covered by the demo")]]]],
            mut=[("exempt-ignored", {"rc": 1, "out": unc3, "err": ""})]),
        _row_06b2(),
        edit_row("06c-requirement", [rep('requirement = "R-ACME-01"', 'requirement = "R-ACME-99"')],
                 {"exit": 1, "findings_contains": ["unknown_requirement QA-ACME-01", "uncovered_requirement R-ACME-01"]},
                 mut=[("unknown-requirement-not-reported", BAD_RC1("uncovered_requirement R-ACME-01"))]),
        edit_row("06c-fourth", [["append", blk(1, ('id = "QA-ACME-01"', 'id = "QA-ACME-04"'),
                                               ('requirement = "R-ACME-01"', 'requirement = "R-ACME-99"'))]],
                 {"exit": 1, "findings_contains": ["unknown_requirement QA-ACME-04"], "all_name": "QA-ACME-04"}),
        edit_row("06d", [el("E-ACME-01")], LFX("requirement_not_citing QA-ACME-02")),
        edit_row("06e", [el("E-ACME-09")],
                 {"exit": 1, "findings_contains": ["unknown_element QA-ACME-02"],
                  "findings_within": ["unknown_element QA-ACME-02", "requirement_not_citing QA-ACME-02"]}),
        edit_row("06e2", [el("E-ACME-0")],
                 {"exit": 1, "findings_contains": ["unknown_element QA-ACME-02"],
                  "findings_within": ["unknown_element QA-ACME-02", "requirement_not_citing QA-ACME-02"]},
                 mut=[("element-matched-by-prefix", LINT_OK_RC)]),
        edit_row("06f", [["append", exempt("R-ACME-99", "x")]], LFX("unknown_requirement R-ACME-99")),
        P.R("06g-bare", LINT, {"exit": 2, "first": "no_verdict zero_checks"}, setup=[["cf", NOCHECK]],
            mut=[("zero-checks-ok", {"rc": 0, "out": "qa: lint ok checks=0\n", "err": ""})]),
        P.R("06g-exempts", LINT, {"exit": 2, "first": "no_verdict zero_checks"},
            setup=[["cf", NOCHECK + [["append", exempt("R-ACME-01", "r1") + exempt("R-ACME-02", "r2") +
                                      exempt("R-ACME-03", "r3")]]]],
            mut=[("zero-checks-ok", {"rc": 0, "out": "qa: lint ok checks=0\n", "err": ""})]),
        P.R("06h", LINT, {"exit": 0, "stdout": LINT_OK},
            setup=[["sp", [["append", "\n```\n#### R-ACME-04 · Fake\nPass/fail: x\n```\n"]]]],
            mut=[("fenced-headers-read", {"rc": 1, "out": "qa: lint fail checks=3 findings=1\n"
                                                           "uncovered_requirement R-ACME-04\n", "err": ""})]),
        z_row("06z"),
    ]
    return P.scen("C-STAGE-06", LANE, ["zero-checks-ok", "exempt-without-reason-counts",
                                       "element-matched-by-prefix", "fenced-headers-read", "exempt-ignored",
                                       "uncovered-ignored", "unknown-requirement-not-reported",
                                       "exempt-no-reason-not-reported"], rows)


SCEN["C-STAGE-06"] = _c06()


# ---------------------------------------------------------------------------------------------------------
# C-STAGE-07: spec_line_sha256 pins the exact Pass/fail line
# ---------------------------------------------------------------------------------------------------------
def _c07():
    reword = [["replace", PF1, "Pass/fail: the order page total shows 120.00"]]
    hashes = ["hash-with-lf", "hash-after-label-only", "hash-whole-block"]
    sl = lambda v: rep('spec_line_sha256 = "%s"' % K.PIN["SL1"], 'spec_line_sha256 = "%s"' % v)
    rows = [
        P.R("07a", LINT, LFX("spec_moved QA-ACME-01"), setup=[["sp", reword]], mut=[(m, ALL3) for m in hashes]),
        P.R("07b", LINT, {"exit": 0, "stdout": LINT_OK},
            setup=[["sp", reword], ["qcrun", "--slug", "acme", "--lint"],
                   ["sp", [["replace", "Pass/fail: the order page total shows 120.00", PF1]]]],
            mut=[(m, ALL3) for m in hashes]),
        P.R("07c", LINT, {"exit": 0, "stdout": LINT_OK}, setup=[["sp", [["replace", PF1 + "\n", PF1 + "\r\n"]]]],
            mut=[("cr-kept", BAD_RC1("spec_moved QA-ACME-01"))]),
        edit_row("07e", [sl(K.PIN["SL2"])], LFX("spec_moved QA-ACME-01"),
                 mut=[("hash-never-compared", LINT_OK_RC)]),
        edit_row("07f", [sl(SL_LF)], LFX("spec_moved QA-ACME-01"),
                 mut=[("hash-with-lf", LINT_OK_RC)]),
        # R-STAGE-05: the hash runs "from the first character of the label to the last character before the line
        # break". A trailing space or tab is inside that span, so it moves the hash (07g, 07g2). An indent or a
        # list marker sits before the label, so it stays out of the span (07h indent, 07i bullet, 07j number).
        P.R("07g", LINT, LFX("spec_moved QA-ACME-01"), setup=[["sp", [["replace", PF1, PF1 + "  "]]]],
            mut=[("trailing-ws-stripped", LINT_OK_RC)]),
        P.R("07g2", LINT, LFX("spec_moved QA-ACME-01"), setup=[["sp", [["replace", PF1, PF1 + "\t"]]]],
            mut=[("trailing-ws-stripped", LINT_OK_RC)]),
        P.R("07h", LINT, {"exit": 0, "stdout": LINT_OK}, setup=[["sp", [["replace", PF1, "  " + PF1]]]],
            mut=[("indent-hashed", BAD_RC1("spec_moved QA-ACME-01"))]),
        P.R("07i", LINT, {"exit": 0, "stdout": LINT_OK}, setup=[["sp", [["replace", PF1, "- " + PF1]]]],
            mut=[("marker-hashed", BAD_RC1("spec_moved QA-ACME-01"))]),
        P.R("07j", LINT, {"exit": 0, "stdout": LINT_OK}, setup=[["sp", [["replace", PF1, "1. " + PF1]]]],
            mut=[("marker-hashed", BAD_RC1("spec_moved QA-ACME-01"))]),
        # 07k: the whole Pass/fail line of R-ACME-01 deleted (its LF with it), CHECKS_A unchanged: QA-ACME-01 keeps its
        # stored hash, so the compare is the only road to a finding. R-ACME-01 holds no Pass/fail line any more, so no
        # uncovered_requirement; QA-ACME-01 still cites it, so no unknown_requirement or requirement_not_citing.
        P.R("07k", LINT, LFX("spec_moved QA-ACME-01"), setup=[["sp", [["replace", PF1 + "\n", ""]]]],
            mut=[("pf-none-skipped", LINT_OK_RC)]),
        z_row("07z"),
    ]
    return P.scen("C-STAGE-07", LANE, hashes + ["cr-kept", "hash-never-compared", "trailing-ws-stripped",
                                                "indent-hashed", "marker-hashed", "pf-none-skipped"], rows)


SCEN["C-STAGE-07"] = _c07()


# ---------------------------------------------------------------------------------------------------------
# C-STAGE-08: a multiset of finding lines, one per fault; the count matches; equal bytes on every run
# ---------------------------------------------------------------------------------------------------------
def _c08():
    dup = "duplicate_id QA-ACME-01"
    one = {"exit": 1, "findings_exact": [dup], "first_prefix": "qa: lint fail checks=", "first_suffix": "findings=1",
           "first_sample": "qa: lint fail checks=4 findings=1", "k_equals_lines": True}
    two = {"exit": 1, "findings_exact": [dup, dup], "first_prefix": "qa: lint fail checks=",
           "first_suffix": "findings=2", "first_sample": "qa: lint fail checks=5 findings=2", "k_equals_lines": True}
    d_ops = [rep(EXPECT1, EXPECT1.replace("equals", "roughly")),
             rep('element = "E-ACME-02"', 'element = "E-ACME-01"', "QA-ACME-02")]
    d_find = ["unknown_kind QA-ACME-01", "requirement_not_citing QA-ACME-02", "uncovered_requirement R-ACME-03"]
    seeds = {"exit": 1, "same_runs": True, "first_suffix": "findings=2", "findings_exact": [dup, dup]}
    rows = [
        edit_row("08a", [["append", blk(1)]], one),
        edit_row("08b", [["append", blk(1) + blk(1)]], two,
                 mut=[("duplicates-in-a-set", {"rc": 1, "out": "qa: lint fail checks=5 findings=1\n" + dup + "\n", "err": ""}),
                      ("findings-counts-distinct-names", {"rc": 1, "out": "qa: lint fail checks=5 findings=1\n"
                                                                          + dup + "\n" + dup + "\n", "err": ""})]),
        P.R("08c", ["seeds", "--slug", "acme", "--lint"], seeds, setup=[["cf", [["append", blk(1) + blk(1)]]]],
            mut=[("finding-lines-in-set-order", {"same_runs": False})]),
        P.R("08c-d", ["seeds", "--slug", "acme", "--lint"],
            {"exit": 1, "same_runs": True, "first": "qa: lint fail checks=2 findings=3", "findings_exact": d_find},
            world=TWO, setup=[["cf", d_ops]], mut=[("finding-lines-in-set-order", {"same_runs": False})]),
        P.R("08d", LINT, {"exit": 1, "first": "qa: lint fail checks=2 findings=3", "findings_exact": d_find},
            world=TWO, setup=[["cf", d_ops]]),
        z_row("08z"),
    ]
    return P.scen("C-STAGE-08", LANE, ["duplicates-in-a-set", "findings-counts-distinct-names",
                                       "finding-lines-in-set-order"], rows)


SCEN["C-STAGE-08"] = _c08()


# ---------------------------------------------------------------------------------------------------------
# C-STAGE-09: both hashes come from the bytes on disk, never from a results file
# ---------------------------------------------------------------------------------------------------------
FH_09B = "f59c1f164f957112031f6aa2c4bc4e46e49245a63ae9902e57a74a96051410f7"
FH_09D = "638a668762631931d9815785066c6cc82aa3df16620c5fc7d16db8fc828f483d"
CH1_09D = "772536d2537e263a892620ec5010bbd1126a7c107c1e047bbd02eda1d1ae3357"
FH_09F = "a58b61e124907513269c9a4e603aa2d53c724687b0d836786b5520b115028d9b"
CH1_09F = "39dc295c157884fb4fdb0d16fccc0f83bbe5cf90de02468cba7bdd55fb1e9e3d"
ASCII_09F = "51809b1391b8bb079821d233472b268eb344c8593e8728dab66272bfff4710df"
B_O_DEFAULT_SEPARATORS = "65798935e2074cbee43ff9d276bd717523f989ba57b29d167d427be8f109a869"
RING1 = ["qc"] + S + ["--ring", "1"]
BUILT = [["build", "ok"], ["driver", "all-ran"]]
R1_LINE = lambda sha12: "qa: ring=1 checks=3 pass=3 fail=0 blocked=0 sha=" + sha12
R1_RC = lambda sha12: {"rc": 0, "out": R1_LINE(sha12) + "\n", "err": ""}
NV = lambda reason: {"rc": 2, "out": "no_verdict " + reason + "\n", "err": ""}


def _c09():
    t_old, t_new = '"Read the order total."', '"Read the order total!"'
    o_umlaut = rep('title = "Order total"', 'title = "Order tötal"')
    move = [["delete", 'title = "Order total"'],
            ["insert_after", 'human_only = ""', 'title = "Order total"', "QA-ACME-01"]]
    rows = [
        P.R("09a", ["qo", "--slug", "acme", "prepare"], {"exit": 0, "in_order": ["@PIN:CH1@", "@PIN:CH2@", "@PIN:CH3@"]},
            setup=BUILT + [["gs"]],
            mut=[("ch-over-raw-toml-text", {"out": "".join("QA-ACME-0%d %s\n" % (i, str(i) * 64) for i in (1, 2, 3))})]),
        P.R("09b", RING1, {"exit": 0, "first": R1_LINE("f59c1f164f95")}, setup=[["cf", move]] + BUILT,
            mut=[("ch-over-raw-toml-text", NV("check_hash QA-ACME-01"))]),
        P.R("09c", RING1, {"exit": 2, "first": "no_verdict check_hash QA-ACME-02"}, world={"checks": {"reword": True}},
            setup=BUILT + [["rj", "QA-ACME-02", "check_sha256", "@PIN:CH2@"]],
            mut=[("ch-from-results-line", R1_RC("ff2311dee706"))]),
        P.R("09d-ok", RING1, {"exit": 0, "first": R1_LINE("638a66876263")}, setup=[["cf", [rep(t_old, t_new)]]] + BUILT,
            mut=[("ch-over-raw-toml-text", NV("check_hash QA-ACME-01"))]),
        P.R("09d-stale", RING1, {"exit": 2, "first": "no_verdict check_hash QA-ACME-01"},
            setup=[["cf", [rep(t_old, t_new)]]] + BUILT + [["rj", "QA-ACME-01", "check_sha256", "@PIN:CH1@"]],
            mut=[("ch-from-results-line", R1_RC("638a66876263"))]),
        P.R("09e", RING1, {"exit": 2, "first": "no_verdict file_hash"},
            setup=BUILT + [["rjh", "checks_file_sha256", "0" * 64], ["rj", "*", "checks_file_sha256", "0" * 64]],
            mut=[("fh-from-results-header", R1_RC("000000000000"))]),
        P.R("09f-ok", RING1, {"exit": 0, "first": R1_LINE("a58b61e12490")}, setup=[["cf", [o_umlaut]]] + BUILT,
            mut=[("ensure-ascii-true", NV("check_hash QA-ACME-01"))]),
        P.R("09f-stale", RING1, {"exit": 2, "first": "no_verdict check_hash QA-ACME-01"},
            setup=[["cf", [o_umlaut]]] + BUILT + [["rj", "QA-ACME-01", "check_sha256", ASCII_09F]],
            mut=[("ensure-ascii-true", R1_RC("a58b61e12490"))]),
        P.R("09z", RING1, {"exit": 0, "first": R1_LINE(K.SHORT_FH)}, setup=BUILT),
    ]
    return P.scen("C-STAGE-09", LANE, ["ch-over-raw-toml-text", "ensure-ascii-true", "fh-from-results-header",
                                       "ch-from-results-line"], rows)


SCEN["C-STAGE-09"] = _c09()


# ---------------------------------------------------------------------------------------------------------
# C-STAGE-10: the qa-checks gate runs lint alone; the inspection gate refuses a same-model reader
# ---------------------------------------------------------------------------------------------------------
QR_FULL = "verdict: pass\npair QA-ACME-01 ok\npair QA-ACME-02 ok\npair QA-ACME-03 ok\n"
CF_REL, SP_REL = "docs/qa/acme-checks.toml", "docs/specs/acme-spec.md"


def act_gins(w, model, status, qr_text=None, author="sonnet"):
    """The inspection call of C-10c..e: write QR, probe with --resume-only, then call GP with the probe's hash and
    stamp. The returned result is the second call; `fields` keeps what the probe said."""
    w.write(w.QR, qr_text if qr_text is not None else QR_FULL)
    base = ["--slug", "acme", "--stage", "qa-checks-inspection", "--input", w.CF, "--input", w.SP]
    probe = w.gp(*base, "--resume-only")
    pj = json.loads(probe.out)
    r = w.gp(*base, "--inspection", "--model", model, "--independent-of", author, "--status", status,
             "--report-file", w.p(w.QR), "--expect-input-hash", pj["input_hash"],
             "--expect-input-stamp", pj["input_stamp"])
    r.obs_extra = {"fields": {"probe_rc": probe.rc, "probe_skipped": pj.get("skipped"),
                              "probe_has_stamp": bool(pj.get("input_stamp"))}}
    return r


P.STAGE_OF["gins"] = "qa-checks-inspection"
P.GATE_KINDS.add("gins")
XACTS["gins"] = act_gins


def _inputs(fh):
    return [{"path": CF_REL, "sha256": fh}, {"path": SP_REL, "sha256": K.sha(K.SPEC_A)}]


def _c10():
    grow = {"status": "pass", "checker": "qa_check.py", "model": None, "inputs_parsed": _inputs(K.PIN["FH"])}
    gp_ok = {"ok": True, "exit": 0, "status": "pass", "skipped": False, "checker.name": "qa_check.py"}
    a_exp = {"exit": 0, "delta": 1, "row": grow, "report_prefix": LINT_OK, "gp": gp_ok}
    skip = {"exit": 0, "delta": 0, "gp": {"skipped": True, "row_id": None, "status": None}}
    rw = [rep('expect_text = "The status says Paid."', 'expect_text = "The status reads Paid."', "QA-ACME-02")]
    c_exp = {"exit": 0, "delta": 1,
             "row": {"status": "pass", "checker": "inspection", "model": "opus", "inputs_parsed": _inputs(K.PIN["FH"]),
                     "report": "independent_of: sonnet\n" + QR_FULL},
             "fields": {"probe_rc": 0, "probe_skipped": False, "probe_has_stamp": True}}
    wrote = {"rc": 0, "delta": 1, "gp": {"ok": True, "exit": 0, "status": "pass"}, "row": dict(c_exp["row"])}
    d_exp = {"exit": 2, "delta": 0, "gp_error_prefix": "same_model: "}
    e_exp = {"exit": 2, "delta": 0, "gp_error_prefix": "report_unreadable: "}
    rows = [
        P.R("10a", ["gl"], a_exp,
            mut=[("lint-line-on-stderr-only", {"row": dict(grow, report="\n--- stderr ---\n" + LINT_OK)}),
                 ("clock-value-on-lint-line", {"row": dict(grow, report="qa: lint ok checks=3 at=2026-11-23T10:00:00Z\n")})]),
        P.R("10b-skip", ["gl"], skip, setup=[["gl"]],
            mut=[("qc-fills-spec-line-hash-into-cf", {"delta": 1, "gp": {"ok": True, "exit": 0, "status": "pass",
                                                                         "skipped": False}})]),
        P.R("10b-reword", ["gl"], {"exit": 0, "delta": 1, "row": {"status": "pass",
                                                                 "inputs_parsed": _inputs(K.PIN["FH_REWORD"])}},
            setup=[["gl"], ["cf", rw]],
            mut=[("stale-input-hash-stored", {"row": dict(grow, inputs_parsed=_inputs(K.PIN["FH"]))}),
                 ("reworded-file-skipped", {"delta": 0, "row": None})]),
        P.R("10c", ["gins", "opus", "pass"], c_exp,
            mut=[("inspection-row-not-written", {"delta": 0, "row": None}),
                 ("inspection-report-lacks-independent-of", {"row": dict(c_exp["row"], report=QR_FULL)})]),
        P.R("10d-sonnet", ["gins", "sonnet", "pass"], d_exp, mut=[("same-model-accepted", wrote)]),
        P.R("10d-Sonnet", ["gins", "Sonnet", "pass"], d_exp, mut=[("same-model-accepted", wrote)]),
        P.R("10d-sonnet-5", ["gins", "sonnet-5", "pass"], d_exp, mut=[("same-model-accepted", wrote)]),
        P.R("10e", ["gins", "opus", "fail"], e_exp, mut=[("first-line-unchecked", wrote)]),
    ]
    return P.scen("C-STAGE-10", LANE, ["lint-line-on-stderr-only", "clock-value-on-lint-line",
                                       "qc-fills-spec-line-hash-into-cf", "first-line-unchecked",
                                       "inspection-report-lacks-independent-of", "inspection-row-not-written",
                                       "reworded-file-skipped", "same-model-accepted", "stale-input-hash-stored"], rows)


SCEN["C-STAGE-10"] = _c10()


# =========================================================================================================
# The tests
#
# Live half: each claim's STORED rows (the known-bad fixture files) run against the real scripts, each on a
# fresh scratch repo. QC does not exist today, so every QC test reads RED at the first line (K.need): the
# script missing. The GP rows of C-STAGE-10 (10c..10e) hold at base, since GP stays unedited: they read GREEN,
# and a copied GP with one planted fault (GP_PATCHES) proves they can say NO.
# =========================================================================================================
GPS = "gate_phase.py"
QC_ROWS_10 = ["10a", "10b-skip", "10b-reword"]
GP_ROWS_10 = ["10c", "10d-sonnet", "10d-Sonnet", "10d-sonnet-5", "10e"]


def _live(claim, tmp_path, only=None, script=QCS, tree=None):
    P.run_live(tmp_path, P.load(claim, LANE), script, extra_steps=XSTEPS, extra_acts=XACTS, only=only, tree=tree)


def _names01(keep):
    return [r["name"] for r in SCEN["C-STAGE-01"]["rows"] if keep(r["name"])]


N01_EV = _names01(lambda n: n.startswith("01ev") and not n.endswith("-real"))
N01_EV_REAL = _names01(lambda n: n.startswith("01ev") and n.endswith("-real"))
N01_OLD = _names01(lambda n: not n.startswith("01ev"))


def test_c_stage_01_usage_refusal(tmp_path):
    """@claim C-STAGE-01 a usage refusal exits 2 with empty stdout, one stderr line and no file created."""
    _live("C-STAGE-01", tmp_path, only=N01_OLD)


def test_c_stage_01_an_empty_path_option_is_a_usage_refusal_never_the_default(tmp_path):
    """@claim C-STAGE-01 rows 01ev1-01ev5: `--check-file ''`, `--spec ''`, `--config ''`, `--build-read ''` and
    `--adapters ''` each exit 2 with empty stdout, one stderr line and no file changed, on a REPO where the default
    path of that option holds a good file (R-STAGE-01: a flag without its value; an empty string holds no value)."""
    _live("C-STAGE-01", tmp_path, only=N01_EV)


def test_c_stage_01_the_same_argv_with_a_real_path_gets_past_usage(tmp_path):
    """@claim C-STAGE-01 the positive controls of 01ev1-01ev5: the same options given a REAL path to the good file
    (the spec, the config, the build-read file, the adapters folder) run to their usual outcome, so a refusal of the
    empty value comes from the empty value alone."""
    _live("C-STAGE-01", tmp_path, only=N01_EV_REAL)


def test_c_stage_02_first_line_and_exit_code(tmp_path):
    """@claim C-STAGE-02 the first line names the outcome and the exit code follows the gate rule."""
    _live("C-STAGE-02", tmp_path)


def test_c_stage_03_fence(tmp_path):
    """@claim C-STAGE-03 QC reads and writes only inside its fence."""
    _live("C-STAGE-03", tmp_path)


def test_c_stage_04_top_keys_and_check_keys(tmp_path):
    """@claim C-STAGE-04 the check file takes exactly the pinned top keys and check keys."""
    _live("C-STAGE-04", tmp_path)


def test_c_stage_05_step_and_expect_grammar(tmp_path):
    """@claim C-STAGE-05 the step and expect grammar refuses what a driver could misread."""
    _live("C-STAGE-05", tmp_path)


def test_c_stage_06_requirement_coverage(tmp_path):
    """@claim C-STAGE-06 every check cites a real requirement and element; a gap and an empty set never pass."""
    _live("C-STAGE-06", tmp_path)


def test_c_stage_07_spec_line_pin(tmp_path):
    """@claim C-STAGE-07 spec_line_sha256 pins the exact Pass/fail line."""
    _live("C-STAGE-07", tmp_path, only=["07a", "07b", "07c", "07e", "07f", "07z"])


def test_c_stage_07_a_deleted_pass_fail_line_still_moves_the_pin(tmp_path):
    """@claim C-STAGE-07 row 07k: R-ACME-01's whole Pass/fail line deleted, CHECKS_A unchanged, gives exit 1, the first
    line `qa: lint fail checks=3 findings=1` and the one finding `spec_moved QA-ACME-01`; a lint that skips the compare
    when no Pass/fail line exists reads `qa: lint ok checks=3` and fails here."""
    _live("C-STAGE-07", tmp_path, only=["07k"])


def test_c_stage_07_trailing_whitespace_moves_the_pin(tmp_path):
    """@claim C-STAGE-07 a trailing space or tab on the Pass/fail line moves the hash (R-STAGE-05: through the last
    character before the line break)."""
    _live("C-STAGE-07", tmp_path, only=["07g", "07g2"])


def test_c_stage_07_indent_and_list_marker_stay_out_of_the_pin(tmp_path):
    """@claim C-STAGE-07 an indent or a list marker before the label stays out of the hash (R-STAGE-05: from the
    first character of the label)."""
    _live("C-STAGE-07", tmp_path, only=["07h", "07i", "07j"])


def test_c_stage_08_findings_multiset(tmp_path):
    """@claim C-STAGE-08 one finding line per fault, the count matches the lines, equal bytes on every run."""
    _live("C-STAGE-08", tmp_path)


def test_c_stage_09_hashes_from_disk(tmp_path):
    """@claim C-STAGE-09 FH and CH come from the bytes on disk, never from a results file."""
    _live("C-STAGE-09", tmp_path)


def test_c_stage_10_qa_checks_gate(tmp_path):
    """@claim C-STAGE-10 (10a, 10b) GL adds exactly one qa-checks row with QC's first line; a second GL resumes."""
    _live("C-STAGE-10", tmp_path, only=QC_ROWS_10)


def test_c_stage_10_inspection_gate(tmp_path):
    """@claim C-STAGE-10 (10c..10e) GP's inspection mode lands one row for a fresh reader and refuses the rest.
    GP stays unedited, so this holds at base: GREEN today. The planted faults below prove it can say NO."""
    _live("C-STAGE-10", tmp_path, only=GP_ROWS_10, script=GPS)


GP_PATCHES = [
    ("same-model-check-removed", "if reader == author or reader in author or author in reader:", "if False:",
     ["10d-sonnet", "10d-Sonnet", "10d-sonnet-5"]),
    ("same-model-exact-name-only", "if reader == author or reader in author or author in reader:",
     "if reader == author:", ["10d-sonnet-5"]),
    ("first-line-check-removed", 'if report.split("\\n", 1)[0].strip() != f"verdict: {a.status}":', "if False:",
     ["10e"]),
]


def _gp_tree(base, old=None, new=None):
    """A copy of the scripts folder (tests left out); with old/new, GP carries one planted fault. A target that
    hits nothing, or twice, raises NullTarget: it never passes as a silent no-op."""
    os.makedirs(str(base), exist_ok=True)
    dst = os.path.join(str(base), "tree")
    shutil.copytree(K.SCRIPTS, dst, ignore=shutil.ignore_patterns("__pycache__", "test_*", "*.pyc"))
    if old is not None:
        path = os.path.join(dst, GPS)
        with open(path, encoding="utf-8") as fp:
            text = fp.read()
        with open(path, "w", encoding="utf-8") as fp:
            fp.write(P.edit_once(text, old, new))
    return dst


@pytest.mark.parametrize("name,old,new,rows", GP_PATCHES, ids=[p[0] for p in GP_PATCHES])
def test_c_stage_10_planted_gp_fault_reads_red(tmp_path, name, old, new, rows):
    """@claim C-STAGE-10 the control copy of GP reads green on rows 10c..10e; the copy with one planted fault
    reads red on the rows that guard it (a same-model reader lands a row; a wrong first line lands a row)."""
    sc = P.load("C-STAGE-10", LANE)
    by = {r["name"]: r for r in sc["rows"]}
    trees = (("control", _gp_tree(os.path.join(str(tmp_path), "ctl"))),
             ("patched", _gp_tree(os.path.join(str(tmp_path), "pat"), old, new)))
    for label, tree in trees:
        reds = []
        for rn in rows:
            w, obs = P.exec_row(tmp_path, dict(by[rn], name=label + "-" + rn), XSTEPS, XACTS, tree=tree)
            reds.append((rn, P.judge_text(P.fill_exp(by[rn]["exp"], w), obs)))
        if label == "control":
            assert all(not got for _rn, got in reds), "control copy of GP reads red: %r" % (reds,)
        else:
            assert all(got for _rn, got in reds), "planted fault %s read green on %r" % (name, [r for r, g in reds if not g])


def test_c_stage_10_planted_gp_fault_with_no_target_is_an_error(tmp_path):
    """@claim C-STAGE-10 a planted fault whose target does not exist reads as an error, never as a green run."""
    with pytest.raises(P.NullTarget):
        _gp_tree(tmp_path, "if this line never appears in gate_phase:", "if False:")


# ---------------------------------------------------------------------------------------------------------
# Oracle pins: each digest the claims doc names must reproduce from the oracle's own computation.
# ---------------------------------------------------------------------------------------------------------
def _edited(claim, row_name):
    r = {x["name"]: x for x in SCEN[claim]["rows"]}[row_name]
    text = K.checks_text(**r.get("world", {}).get("checks", {}))
    for st in r["setup"]:
        if st[0] == "cf":
            text = P.apply_ops(text, st[1])
    return text


def test_c_stage_07_oracle_hashes_the_pass_fail_line():
    """@claim C-STAGE-07 (07d) the test's own sha256 of each Pass/fail line equals the SL values of the doc."""
    lines = K.pass_fail_lines(K.SPEC_A)
    assert len(lines) == 3 and lines[0] == PF1
    assert [K.sha(x) for x in lines] == [K.PIN["SL1"], K.PIN["SL2"], K.PIN["SL3"]]
    assert K.PIN["SL1"] == "ac01c94f9b1f3cfcabc7c2526447f41fc5af8f779cc501619ebaae86ce1a9d5f"
    assert K.sha("Pass/fail: the order page total shows 120.00") == SL_CHANGED
    assert K.sha(lines[0] + "\n") == SL_LF  # the line plus its LF: the most common wrong recipe


def test_c_stage_09_oracle_digests_reproduce():
    """@claim C-STAGE-09 FH, CH and the named variants reproduce from the oracle (a mismatch reads red)."""
    base = K.checks_text()
    chs = K.ch_map(base)
    assert len(base.encode("utf-8")) == 1449 and K.fh(base) == K.PIN["FH"]
    assert [chs[i] for i in ("QA-ACME-01", "QA-ACME-02", "QA-ACME-03")] == [K.PIN["CH1"], K.PIN["CH2"], K.PIN["CH3"]]
    moved = _edited("C-STAGE-09", "09b")  # a key moved inside one check: FH moves, no CH moves
    assert K.fh(moved) == FH_09B != K.PIN["FH"] and K.ch_map(moved) == chs
    one = _edited("C-STAGE-09", "09d-ok")  # one character in one check: FH and that CH move
    assert K.fh(one) == FH_09D and K.ch_map(one)["QA-ACME-01"] == CH1_09D != chs["QA-ACME-01"]
    assert K.ch_map(one)["QA-ACME-02"] == chs["QA-ACME-02"] and K.ch_map(one)["QA-ACME-03"] == chs["QA-ACME-03"]
    uml = _edited("C-STAGE-09", "09f-ok")
    table = K.parse_checks(uml)["check"][0]
    assert len(uml.encode("utf-8")) == 1450 and K.fh(uml) == FH_09F and K.ch(table) == CH1_09F
    ascii_digest = K.sha(json.dumps(table, sort_keys=True, separators=(",", ":"), ensure_ascii=True).encode("utf-8"))
    assert ascii_digest == ASCII_09F != CH1_09F
    spaced = K.sha(json.dumps(K.parse_checks(base)["check"][0], sort_keys=True).encode("utf-8"))
    assert spaced == B_O_DEFAULT_SEPARATORS != chs["QA-ACME-01"]
    rew = K.checks_text(reword=True)
    assert K.fh(rew) == K.PIN["FH_REWORD"] and K.ch_map(rew)["QA-ACME-02"] == K.PIN["CH2_REWORD"]


def test_scratch_repo_text_equals_the_claims_doc():
    """@claim C-STAGE-07 @claim C-STAGE-09 @claim C-STAGE-10 the oracle's SPEC_A, DESIGN_A, CHECKS_A and CFG_A equal
    the fenced blocks of the claims doc byte for byte (section 0.2, step 5: any other value reads red)."""
    assert K.SPEC_A == K.doc_fence("SPEC_A (each line")
    assert K.DESIGN_A == K.doc_fence("DESIGN_A (each line")
    raw = K.doc_fence("CHECKS_A (each line")
    assert len(raw.encode("utf-8")) == 1272 and raw.count("@SL") == 3
    filled = raw.replace("@SL1@", K.PIN["SL1"]).replace("@SL2@", K.PIN["SL2"]).replace("@SL3@", K.PIN["SL3"])
    assert filled == K.checks_text() and len(filled.encode("utf-8")) == 1449
    assert K.cfg_text("fake") == K.doc_fence("CFG_A (each line").replace("@DRIVER@", "fake")


# ---------------------------------------------------------------------------------------------------------
# Offline half: the verdict can say NO on every stored mutant; the files are current; no machine path.
# ---------------------------------------------------------------------------------------------------------
(test_verdict_says_no_on_every_stored_mutant, test_every_doc_mutant_has_a_stored_sample,
 test_a_verdict_that_accepts_everything_reads_red, test_a_patch_that_hits_nothing_reads_as_an_error,
 test_stored_fixture_equals_the_scenario, test_no_machine_path_in_a_fixture,
 test_every_sample_patch_reads_red) = P.offline_tests(SCEN, LANE)

SAMPLE_PATCHES = P.sample_patches(SCEN)

if __name__ == "__main__":
    P.lane_main(LANE, SCEN)
