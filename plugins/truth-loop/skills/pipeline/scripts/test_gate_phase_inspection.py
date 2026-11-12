"""Round-3 tests for gate_phase.py, the inspection lane (truth-loop v2, build step 7).

Claims: docs/specs/gate-phase-claims.md C-GATE-16 (an inspection row names the inspector, the author and the
verdict as given), C-GATE-17 (the same model may not inspect its own work) and C-GATE-18 (an inspection never
resumes and never takes --force; every relayed verdict becomes a row), at spec revision 2: R-GATE-01 (--force
beside --inspection is a usage refusal), R-GATE-02 (an inspection never consults resume), R-GATE-05 (the K13 object
with `mode`; token order input_missing, same_model, report_unreadable, ledger_unwritable), R-GATE-07.

Known-bad fixtures: fixtures/known-bad/C-GATE-16.json, C-GATE-17.json, C-GATE-18.json (the round 1 and 2 cases;
the cases revision 2 supersedes are retired there) and C-GATE-16.inspection.json, C-GATE-17.inspection.json,
C-GATE-18.inspection.json (round 3: `cases`; `refusal_cases`, each with a `control`; `sequence_cases`). Every round-3
case carries `today` / `red_reason` (the object aspect) and `today_row` / `red_reason_row` (the row aspect).

These tests replace three locked tests of test_gate_phase.py that read those descriptors through check_outcome, which
asserted a resume answer on every inspection object and the twelve-key set, both superseded (R-GATE-02, R-GATE-05):
  test_C_GATE_16_inspection_row_records_the_verdict_as_given
  test_C_GATE_17_same_model_is_refused_before_any_ledger_write
  test_C_GATE_18_inspection_resumes_and_forces_like_any_stage

Each row case runs twice, one fresh repo and one driver run per aspect:
  row     what revision 1 and revision 2 share: the exit code, ok, status, skipped, row_id, report_bytes, checker,
          input_hash and inputs of the stdout object, the error token and its detail, the row read back from the
          jsonl and the sqlite gate table (E2), the ledger bytes and the count of lines the run added to the jsonl
          (one per row, none on an error), TREE(G), and the report file F itself (R-GATE-08: read, never touched;
          bytes, mode, size, mtime, ctime and inode read the same after the run, a missing F stays missing). It reads
          the key set exactly except that `mode` may be absent, and reads an inspection's `resume` as null or as
          ledger.py's own answer. GREEN today wherever the behaviour did not move; RED today where it did (an
          inspection that skips, --force accepted).
  object  the whole revision-2 predicate: every row-aspect assertion, then the exact K13 key set (+ error), `mode`,
          and `resume is None` on every inspection object (checker mode: ledger.py's answer). RED today on every case.
A builder therefore cannot turn the object aspect green by adding `mode` alone where `red_reason` names more.
A refusal case (`--force` beside `--inspection`) asserts the usage refusal of claims 0.2, then runs its `control`, the
same line without `--force`, on a second fresh repo through the object aspect, so the refusal is owed to the flag and
not to a driver that refuses the inspection itself. The sequence case (C-GATE-18 (f)) runs three inspections in a row
and reads them back through `ledger.py log`.

Evidence floor (claims 0.6): every driver run is a `[sys.executable, "-I", SCRIPT, ...]` subprocess from an empty cwd
with HOME and XDG_CACHE_HOME pointed at empty directories (the shared Site); the exit code, the stdout object parsed
whole and, for row claims, both ledger stores read back by the test. Expected hashes, rows, reports, byte counts and
row ids come from the bytes the test wrote and the row count it saw before the run (R17); resume and log answers come
from ledger.py run as its own `python3 -I` subprocess on a copy of G. Nothing here imports the driver or ledger.py.

Report-file shapes an `inspection` descriptor may carry (LaneSite builds F): `report_text`; `report_hex` (raw bytes);
`report_repeat` {head, unit, times, tail} (a size no literal could carry); `report_dir`; `report_path` (a repo-relative
path that stays missing); `report_mode`; `report_in_repo` (F inside G, where the workflow writes it; the case's own
`setup` writes the file so TREE(G) holds it before the run).

Mutation sweep: GATE_PHASE_SCRIPT=<copy of the driver with ledger.py beside it> points every test here at a planted
fault (claims 2, M2, M3, M17, M18, M19, M28, M35, M36), as for test_gate_phase.py.
"""
import json
import os
import stat
import sys

import pytest

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)

from test_gate_phase import (  # noqa: E402  explicit names only; the suite-wide C-GATE-22 guard is re-registered
    K12, PY, PYBASE, ROW_KEYS, Outcome, Site, assert_k12, assert_stores_agree, case_ids, case_stage, check_refusal,
    fixture, flag_inputs, latest_pair, ledger_json, mkdir, oracle_before_run, oracle_inputs, parse_one_object,
    plugin_ledger_untouched, run_fixture_case, sha256_path, sqlite_gate_rows, stderr_text, take_copy)

__all__ = ["plugin_ledger_untouched"]  # session guard from test_gate_phase.py: the plugin's own ledger never changes

K13 = K12 | {"mode"}  # R-GATE-05, I-12: the round-1 twelve plus `mode`
MISSING = "<key absent>"
NO_FILE = "<no such path>"  # path_state of a path where nothing exists
SKIP_REASON = "latest gate passed on these inputs"  # claims 0.4: the only reason that carries skip: true
COLOURS = ("RED", "GREEN")

# every expect key a lane case may carry, each read by check_behaviour below (a key no code reads passes for nothing)
EXPECT_KEYS = frozenset({
    # round 1 / round 2 house keys, as the locked descriptors use them
    "exit", "ok", "status", "skipped", "rows_added", "row_id", "checker_null", "row_checker", "row_model",
    "report_equals", "report_bytes", "error_prefix", "sentinel", "jsonl_absent", "ledger_bytes_unchanged",
    "resume_reason",
    # round 3, this lane
    "mode", "oracle_skip_before", "error_detail_is_report_path", "error_names_model", "report_first_line",
    "prior_rows_untouched", "jsonl_is_empty_dir",
})
REFUSAL_KEYS = frozenset({"exit", "stdout_empty", "rows_added", "truth_dir", "stderr_contains", "sentinel"})
REPORT_SHAPES = frozenset({"report_hex", "report_dir", "report_path", "report_mode", "report_repeat",
                           "report_in_repo"})


# ---- the lane's descriptors ----------------------------------------------------------------------------------
def _check_colour(case, key, reason_key):
    if key in case:
        assert case[key] in COLOURS, (case["name"], key, case[key])
        assert (case[key] == "RED") is bool(case.get(reason_key)), (case["name"], key, reason_key)


def _well_formed(cid, case, round3):
    assert case.get("why"), (cid, case.get("name"), "every case carries a non-empty why")
    if round3:
        assert "today" in case, (cid, case["name"], "every round-3 case carries a colour note (claims 0.6)")
    _check_colour(case, "today", "red_reason")
    _check_colour(case, "today_row", "red_reason_row")
    return case


def lane_cases(cid):
    """The claim's row cases: the locked descriptor's `cases` (round 1/2, superseded ones retired) followed by the
    round-3 `cases` of `<cid>.inspection.json`. Case names are unique, so each one is one pytest id."""
    old, new = fixture(cid), fixture(f"{cid}.inspection")
    assert old["claim"] == new["claim"] == cid, (old["claim"], new["claim"], cid)
    out = [_well_formed(cid, c, False) for c in old["cases"]] + [_well_formed(cid, c, True) for c in new["cases"]]
    names = [c["name"] for c in out]
    assert len(names) == len(set(names)), names
    for c in out:
        assert set(c["expect"]) <= EXPECT_KEYS, (cid, c["name"], sorted(set(c["expect"]) - EXPECT_KEYS))
    return out


def lane_part(cid, key):
    """A round-3 list beside `cases` in `<cid>.inspection.json` (`refusal_cases`, `sequence_cases`)."""
    new = fixture(f"{cid}.inspection")
    assert new["claim"] == cid, (new["claim"], cid)
    out = [_well_formed(cid, c, True) for c in new[key]]
    if key == "refusal_cases":
        for c in out:
            assert c["expect"].get("stdout_empty") is True and set(c["expect"]) <= REFUSAL_KEYS, c["name"]
            ctl = c["control"]
            assert ctl.get("why") and ctl["drop_flags"] and set(ctl["drop_flags"]) <= set(c["flags"]), c["name"]
            assert set(ctl["expect"]) <= EXPECT_KEYS, (c["name"], sorted(set(ctl["expect"]) - EXPECT_KEYS))
    return out


# ---- the world: the shared Site plus the report-file shapes this lane needs ----------------------------------------
def path_state(path):
    """What the test can see of a path: type and mode, size, mtime, ctime and inode (lstat), plus the sha256 of a
    regular file it can read or the names in a directory; NO_FILE when nothing exists there. R-GATE-08: the driver
    reads the report file and leaves it exactly as found, so this reads the same before and after every run."""
    try:
        st = os.lstat(path)
    except FileNotFoundError:
        return NO_FILE
    state = {"mode": st.st_mode, "size": st.st_size, "mtime_ns": st.st_mtime_ns, "ctime_ns": st.st_ctime_ns,
             "ino": st.st_ino}
    if stat.S_ISREG(st.st_mode):
        try:
            state["sha256"] = sha256_path(path)
        except OSError:
            state["sha256"] = "<unreadable>"  # mode 0000: size, mtime and ctime still show a touch
    elif stat.S_ISDIR(st.st_mode):
        state["names"] = sorted(os.listdir(path))
    return state


class LaneSite(Site):
    """The shared Site (claims 0.5) whose --report-file can also be raw bytes (`report_hex`), a repeated block
    (`report_repeat`), a directory (`report_dir`), a repo-relative path that may be missing (`report_path`), a file
    with a given mode (`report_mode`) or a file inside G that the case's own setup wrote (`report_in_repo`, where the
    workflow puts it). It remembers the last --report-file it handed out, so a case can check the error detail names
    that path, and the state of that file on both sides of each driver run (R-GATE-08)."""

    def __init__(self, base):
        super().__init__(base)
        self.last_report = None
        self.report_run = None  # {"path", "before", "after"} of the last driver run that carried --report-file

    def inspection_flags(self, insp):
        if not REPORT_SHAPES & set(insp):
            out = super().inspection_flags(insp)
        else:
            out = super().inspection_flags({**insp, "omit_report_file": True})
            self._n += 1
            if "report_in_repo" in insp:
                path = self.path(insp["report_in_repo"])
                with open(path, "rb") as f:  # written by the case's setup, before the first snapshot of G
                    assert f.read() == report_file_bytes(insp), "setup must write report_in_repo with report_text"
            elif insp.get("report_dir"):
                path = mkdir(os.path.join(self.insp, f"report{self._n}.d"))
            elif "report_path" in insp:
                path = self.path(insp["report_path"])
                assert not os.path.lexists(path), f"report_path {insp['report_path']} must stay missing"
            else:
                path = os.path.join(self.insp, f"report{self._n}.bin")
                with open(path, "wb") as f:
                    f.write(report_file_bytes(insp) or b"")
            if "report_mode" in insp:
                os.chmod(path, int(insp["report_mode"], 8))
            out = out + ["--report-file", path]
        if "--report-file" in out:
            self.last_report = out[out.index("--report-file") + 1]
        return out

    def run_driver(self, cmd, *args, **kw):
        """The shared run, plus the report file's state before and after it (a checker run has none)."""
        head = cmd[:cmd.index("--")] if "--" in cmd else cmd
        path = head[head.index("--report-file") + 1] if "--report-file" in head else None
        before = path_state(path) if path else None
        out = super().run_driver(cmd, *args, **kw)
        self.report_run = {"path": path, "before": before, "after": path_state(path)} if path else None
        return out


@pytest.fixture
def site(tmp_path):
    return LaneSite(tmp_path)


# ---- oracles computed here from what the test wrote (R17) --------------------------------------------------------
def report_file_bytes(insp):
    """The bytes the case puts in F: raw hex, a head + repeated unit + tail (a size no literal could carry), or
    report_text. None when the case writes no readable file (a directory, a missing path)."""
    if "report_hex" in insp:
        return bytes.fromhex(insp["report_hex"])
    if "report_repeat" in insp:
        r = insp["report_repeat"]
        return (r["head"] + r["unit"] * r["times"] + r["tail"]).encode("utf-8")
    if insp.get("report_text") is not None:
        return insp["report_text"].encode("utf-8")
    return None


def report_file_text(insp):
    """F as the claim reads it: the bytes the test wrote, decoded UTF-8 with errors="replace", verbatim (no cap, no
    BOM removal, no newline change). None when the case wrote no readable file."""
    raw = report_file_bytes(insp)
    return None if raw is None else raw.decode("utf-8", "replace")


def expected_mode(case):
    """The mode the command line selected (R-GATE-05): the test built the line, so it knows."""
    mode = "inspection" if case["inspection"] is not None else "checker"
    if "mode" in case["expect"]:
        assert case["expect"]["mode"] == mode, (case["name"], case["expect"]["mode"], mode)
    return mode


# ---- one run against one case -------------------------------------------------------------------------------------
def check_behaviour(site, out, case, pre):
    """Everything revision 1 and revision 2 share for this case (E1 + E3 + E2): the stdout values but `mode` and an
    inspection's `resume`, the error token and detail, the new row in both stores, the ledger bytes, TREE(G)."""
    exp, obj, p, insp = case["expect"], out.obj, out.proc, case["inspection"]
    unknown = set(exp) - EXPECT_KEYS
    assert not unknown, f"{case['name']}: expect keys no reader reads: {sorted(unknown)}"
    stage, inputs = case_stage(case["flags"]), flag_inputs(case["flags"])
    with_error = "error_prefix" in exp
    adds = exp["rows_added"]
    assert adds in (0, 1) and with_error is (adds == 0) and (exp["status"] is None) is with_error, case["name"]
    digest, rows = oracle_inputs(site.repo, inputs)
    assert digest is not None, "every lane case hashes its inputs"
    n_before = out.before["count"] or 0
    assert out.before["gates"] == n_before, ("the stores disagreed before the run", out.before)
    want_report = None
    if insp is not None:
        want_report = "independent_of: " + insp["independent_of"].strip() + "\n" + (report_file_text(insp) or "")
    # -- E1 + E3: every stdout value this case pins, compared as one dict (a missing key reads as MISSING) --
    exact = {"ok": exp["ok"], "exit": exp["exit"], "slug": "acme", "stage": stage, "skipped": exp["skipped"],
             "status": exp["status"], "row_id": (n_before + 1) if adds else None}
    if adds:
        exact["input_hash"], exact["inputs"] = digest, rows
    else:
        exact["report_bytes"] = None
    if insp is not None:
        exact["checker"] = None
        if adds:
            exact["report_bytes"] = len(want_report.encode("utf-8"))
    else:
        exact["resume"] = pre["resume"]  # checker mode asks resume in both revisions: ledger.py's own answer
    got = {k: obj.get(k, MISSING) for k in exact}
    assert p.returncode == exp["exit"], (p.returncode, exp["exit"], obj, stderr_text(p)[-400:])
    assert got == exact, {k: (got[k], exact[k]) for k in exact if got[k] != exact[k]}
    if "row_id" in exp:
        assert exp["row_id"] == exact["row_id"], ("fixture row_id disagrees with the row count", exp["row_id"])
    if exp.get("checker_null"):
        assert obj["checker"] is None, obj["checker"]
    if insp is None:
        assert isinstance(obj["checker"], dict) and obj["checker"].get("argv") == out.tail, obj["checker"]
        if "resume_reason" in exp:
            assert obj["resume"]["reason"] == exp["resume_reason"], obj["resume"]
    else:
        assert "resume_reason" not in exp, "an inspection never asks resume (R-GATE-02): no resume_reason on it"
    # -- the error object: token, detail, and an input pair 0.3 allows --
    if with_error:
        assert isinstance(obj.get("error"), str) and obj["error"].startswith(exp["error_prefix"]), obj.get("error")
        detail = obj["error"][len(exp["error_prefix"]):]
        if exp.get("error_detail_is_report_path"):
            assert detail == site.last_report, (detail, site.last_report)
        if "error_names_model" in exp:
            assert exp["error_names_model"].casefold() in detail.casefold(), (detail, exp["error_names_model"])
        assert (obj["input_hash"], obj["inputs"]) in ((digest, rows), (None, [])), (obj["input_hash"], obj["inputs"])
    else:
        assert "error" not in obj, obj["error"]
    # -- what the ledger said before the run, from ledger.py itself (the answer an inspection must ignore) --
    if exp.get("oracle_skip_before"):
        r = pre["resume"]
        assert r is not None and r["skip"] is True and r["reason"] == SKIP_REASON, r
    # -- E2: both stores, read back by the test --
    added = (out.after["gates"] - out.before["gates"], (out.after["count"] or 0) - n_before)
    assert added == (adds, adds), ("rows added (jsonl, sqlite)", added, "want", adds)
    new_lines = (out.after["jsonl"] or b"").count(b"\n") - (out.before["jsonl"] or b"").count(b"\n")
    assert new_lines == adds, ("jsonl lines added, of any op (a second ledger write)", new_lines, "want", adds)
    assert_stores_agree(site.repo)
    if adds == 0:
        assert out.after["jsonl"] == out.before["jsonl"], "ledger bytes changed without a row"
    else:
        assert (out.after["jsonl"] or b"").startswith(out.before["jsonl"] or b""), "old ledger bytes rewritten"
        rec, row = latest_pair(site.repo)
        assert set(rec) == ROW_KEYS, rec
        if insp is not None:
            want_checker, want_model = "inspection", insp["model"].strip()
        else:
            assert out.tail[:2] == [PY, "-c"] or "row_checker" in exp, "name the checker row's expected checker"
            want_checker, want_model = exp.get("row_checker", PYBASE), None  # R-GATE-11 / Q17: `-c` names the interpreter
        for key, want in (("row_checker", want_checker), ("row_model", want_model), ("report_equals", want_report)):
            if key in exp:
                assert exp[key] == want, ("fixture literal disagrees with the computed oracle", key, exp[key], want)
        want_rec = {"op": "gate", "id": n_before + 1, "slug": "acme", "stage": stage, "checker": want_checker,
                    "status": exp["status"], "input_hash": digest, "model": want_model}
        if insp is not None:
            want_rec["report"] = want_report
        got_rec = {k: rec[k] for k in want_rec}
        assert got_rec == want_rec, {k: (got_rec[k], want_rec[k]) for k in want_rec if got_rec[k] != want_rec[k]}
        assert json.loads(rec["inputs"]) == rows, rec["inputs"]
        assert obj["row_id"] == rec["id"] == row["id"], (obj["row_id"], rec["id"], row["id"])
        assert obj["report_bytes"] == len(rec["report"].encode("utf-8")), (obj["report_bytes"], rec["report"][:80])
        if "report_first_line" in exp:
            assert rec["report"].split("\n", 1)[0] == exp["report_first_line"], rec["report"][:120]
        if "report_bytes" in exp:
            assert obj["report_bytes"] == exp["report_bytes"], (obj["report_bytes"], exp["report_bytes"])
    if exp.get("prior_rows_untouched"):
        prior = sqlite_gate_rows(pre["copy"]) or []
        assert len(prior) == n_before >= 1, (len(prior), n_before)
        assert (sqlite_gate_rows(site.repo) or [])[:n_before] == prior, "an earlier row changed"
    if exp.get("ledger_bytes_unchanged"):
        assert out.after["jsonl"] == out.before["jsonl"] and (out.after["count"] or 0) == n_before
    if exp.get("jsonl_absent"):
        assert not os.path.exists(os.path.join(site.repo, ".truth", "ledger.jsonl"))
    if exp.get("jsonl_is_empty_dir"):
        p_jsonl = os.path.join(site.repo, ".truth", "ledger.jsonl")
        assert os.path.isdir(p_jsonl) and os.listdir(p_jsonl) == [], "the jsonl directory changed"
    # -- side effects (C-GATE-19's universal check), and the report file F (R-GATE-08): read, never touched --
    if insp is not None:
        run = site.report_run
        assert run is not None and run["path"] == site.last_report, ("no report-file state for this run", run)
        assert run["after"] == run["before"], ("the driver touched the report file", run["before"], run["after"])
    if "sentinel" in exp:
        assert os.path.exists(site.sentinel) is exp["sentinel"]
    site.assert_untouched(out.before)
    assert os.listdir(site.cwd) == [] and os.listdir(site.home) == [] and os.listdir(site.xdg) == []


def shape_problems(obj, case, pre, aspect):
    """The key set, `mode` and an inspection's `resume`: exact in the object aspect (revision 2); in the row aspect
    `mode` may be absent (revision 1) and `resume` may be ledger.py's own answer, nothing else."""
    with_error = "error_prefix" in case["expect"]
    want_keys = K13 | ({"error"} if with_error else set())
    mode = expected_mode(case)
    inspection = case["inspection"] is not None
    problems = []
    if aspect == "object":
        if set(obj) != want_keys:
            problems.append(f"key set: missing {sorted(want_keys - set(obj))}, extra {sorted(set(obj) - want_keys)}")
        if obj.get("mode", MISSING) != mode:
            problems.append(f"mode: {obj.get('mode', MISSING)!r}, want {mode!r}")
        if inspection and obj.get("resume", MISSING) is not None:
            problems.append(f"resume: {obj.get('resume', MISSING)!r}, want None (an inspection never asks resume)")
    else:
        if set(obj) - {"mode"} != want_keys - {"mode"}:
            problems.append(f"key set beyond `mode`: missing {sorted(want_keys - set(obj) - {'mode'})}, "
                            f"extra {sorted(set(obj) - want_keys)}")
        if "mode" in obj and obj["mode"] != mode:
            problems.append(f"mode: {obj['mode']!r}, want {mode!r}")
        if inspection and obj.get("resume") is not None and obj.get("resume") != pre["resume"]:
            problems.append(f"resume: {obj.get('resume')!r} is neither None nor ledger.py's answer {pre['resume']!r}")
    return problems


def check_shape(obj, case, pre, aspect):
    problems = shape_problems(obj, case, pre, aspect)
    assert problems == [], problems
    assert_k12({k: v for k, v in obj.items() if k != "mode"}, "error_prefix" in case["expect"])  # the 0.3 value rules


def run_lane_case(site, case, aspect):
    out, case, pre = run_fixture_case(site, case, before_run=oracle_before_run)
    check_behaviour(site, out, case, pre)
    check_shape(out.obj, case, pre, aspect)
    return out


def check_force_refusal_and_control(site, tmp_path, case):
    """The usage refusal of claims 0.2 for the line with --force (the shared check_refusal: script present, usage
    text from gate_phase.py on stderr, empty stdout, exit 2, no row, nothing created), then the control on a second
    fresh repo: the same line without the dropped flags gives the case's whole revision-2 outcome, so the refusal is
    owed to --force alone and not to a driver that refuses the inspection itself."""
    out, expanded, _ = run_fixture_case(site, case)
    check_refusal(site, out, expanded)
    ctl = case["control"]
    control = {**case, "name": case["name"] + " control", "expect": ctl["expect"],
               "flags": [f for f in case["flags"] if f not in ctl["drop_flags"]]}
    run_lane_case(LaneSite(tmp_path / "control"), control, "object")


# ---- C-GATE-16 -------------------------------------------------------------------------------------------------
@pytest.mark.parametrize("case", lane_cases("C-GATE-16"), ids=case_ids)
def test_C_GATE_16_inspection_row_names_inspector_author_and_verdict(site, case):
    """@claim C-GATE-16 (row aspect) — `--inspection --model M --independent-of A --status s --report-file F` with
    M != A lands exactly one row, and one jsonl line: checker inspection, model M.strip() with its case, status s from
    the flag and never from the report's words, report = "independent_of: " + A.strip() + "\\n" + F's bytes decoded
    UTF-8 with errors="replace", verbatim (any size: m; a leading BOM stays: n; F inside G: o; tab and newline names
    trimmed: p); the object says status s, ok (s == "pass"), skipped false, checker null, row_id and report_bytes of
    that row, and the driver exits 0 on pass, 1 on fail. F reads the same after the run as before it (R-GATE-08, every
    case). A missing, directory or unreadable F is a `report_unreadable: <path>` error object, exit 2, no row, also
    behind a passing history (c4). Today GREEN on every case but c4 (RED: the revision-1 driver skips before it reads
    the report)."""
    run_lane_case(site, case, "row")


@pytest.mark.parametrize("case", lane_cases("C-GATE-16"), ids=case_ids)
def test_C_GATE_16_inspection_object_is_k13_mode_inspection_resume_null(site, case):
    """@claim C-GATE-16 (object aspect) — every row-aspect assertion, then the whole revision-2 object: exactly the
    K13 keys (+ error), mode "inspection", and resume None by identity on every inspection object, rows and errors
    alike (R-GATE-02/05: the inspection never asks resume, so there is no answer to print). Today RED on every case:
    no `mode`, and a resume answer on every row and on report_unreadable."""
    run_lane_case(site, case, "object")


# ---- C-GATE-17 -------------------------------------------------------------------------------------------------
@pytest.mark.parametrize("case", lane_cases("C-GATE-17"), ids=case_ids)
def test_C_GATE_17_same_model_refused_before_report_and_ledger(site, case):
    """@claim C-GATE-17 (row aspect) — when strip().casefold() of --model equals that of --independent-of (case,
    spaces, tabs, newlines, sharp s), the outcome is a same_model error object whose detail names the model, exit 2,
    no row, ledger bytes unchanged (or no jsonl on a fresh repo); the names are compared before the report is read
    (h), before the ledger is probed (i) and whatever the ledger holds (d2); names that differ after both steps land a
    row (known-good, kg2, kg3). Today GREEN on every case."""
    run_lane_case(site, case, "row")


@pytest.mark.parametrize("case", lane_cases("C-GATE-17"), ids=case_ids)
def test_C_GATE_17_same_model_object_is_k13_error_mode_inspection(site, case):
    """@claim C-GATE-17 (object aspect) — every row-aspect assertion, then the whole object: K13 + error on a refusal
    (stdout is never empty: a wrapper reads the token), K13 on a known-good row, mode "inspection", resume None.
    Today RED on every case: the key set lacks `mode` (the rows also carry a resume answer)."""
    run_lane_case(site, case, "object")


@pytest.mark.parametrize("case", lane_part("C-GATE-17", "refusal_cases"), ids=case_ids)
def test_C_GATE_17_force_never_reaches_the_same_model_test(site, tmp_path, case):
    """@claim C-GATE-17 — `--force` never reaches the same-model test (R-GATE-01, C-GATE-01 (k), loophole 64): beside
    --inspection it is a usage refusal, exit 2, usage text from gate_phase.py on stderr, nothing on stdout, no row,
    nothing created (d2 on a fresh repo; d3 over a ledger that already holds a passing inspection row); this replaces
    the retired d_force_never_bypasses. The control (the same pair without --force)
    must still be the same_model error object with its token on stdout, so a driver that turns the name test itself
    into a usage refusal reads red here. Today RED: the revision-1 parser accepts --force and prints the same_model
    object."""
    check_force_refusal_and_control(site, tmp_path, case)


# ---- C-GATE-18 -------------------------------------------------------------------------------------------------
@pytest.mark.parametrize("case", lane_cases("C-GATE-18"), ids=case_ids)
def test_C_GATE_18_every_relayed_verdict_lands_a_row(site, case):
    """@claim C-GATE-18 (row aspect) — an inspection appends one row whatever the ledger holds: a latest pass on these
    bytes (the oracle ledger.py resume says skip: true before the run) does not skip it (a2, e, e2), a latest fail
    does not change it (c, c2), a pass under another stage never stands for it (d2), and old rows stay byte-for-byte;
    a spec-inspection pass never greens a checker run on --stage spec (d: it runs, `no gate yet`). Today RED on a2, e,
    e2 (the revision-1 driver skips: exit 0, skipped true, no row); GREEN on c, c2, d, d2."""
    run_lane_case(site, case, "row")


@pytest.mark.parametrize("case", lane_cases("C-GATE-18"), ids=case_ids)
def test_C_GATE_18_inspection_object_never_carries_a_resume_answer(site, case):
    """@claim C-GATE-18 (object aspect) — every row-aspect assertion, then the whole object: skipped false, resume None,
    mode "inspection", row_id the new row's id, K13 exactly (the checker run of d: mode "checker" and ledger.py's own
    resume answer). Today RED on every case."""
    run_lane_case(site, case, "object")


@pytest.mark.parametrize("case", lane_part("C-GATE-18", "refusal_cases"), ids=case_ids)
def test_C_GATE_18_force_beside_inspection_is_a_usage_refusal(site, tmp_path, case):
    """@claim C-GATE-18 — there is no --force in inspection mode (R-GATE-01; C-GATE-01 (k)): after a pass (b2) or on a
    fresh repo (b3), `--inspection ... --force` is a usage refusal, exit 2, empty stdout, no row, so --force can never
    decide whether a verdict is recorded; the control (the same line without --force) lands its row, exit per
    --status. Today RED: the revision-1 driver accepts the flag and records a row."""
    check_force_refusal_and_control(site, tmp_path, case)


@pytest.mark.parametrize("seq", lane_part("C-GATE-18", "sequence_cases"), ids=case_ids)
def test_C_GATE_18_f_three_inspections_land_three_rows_in_order(site, seq):
    """@claim C-GATE-18 (f) — three inspections in a row on the same bytes (pass, pass, fail): each run lands its own
    row (ids 1, 2, 3, exits 0, 0, 1, each checked as a row case against ledger.py's answer before it), `ledger.py log`
    on a copy of G lists exactly those three gate rows in order, and then every object is the revision-2 K13 object
    with mode "inspection" and resume None. Today RED: run 2 skips (exit 0, skipped true, no row 2)."""
    seq = site.expand(seq)
    runs = []
    for k, step in enumerate(seq["runs"], start=1):
        case = {"name": f"{seq['name']} run {k}", "flags": seq["flags"], "checker": None,
                "inspection": step["inspection"], "expect": step["expect"]}
        pre = oracle_before_run(site, case)
        before = site.snapshot()
        proc, wall = site.run_driver(site.driver_cmd(case["flags"], inspection=case["inspection"]))
        out = Outcome(proc, wall, parse_one_object(proc.stdout), None, before, site.snapshot())
        check_behaviour(site, out, case, pre)
        runs.append((out, case, pre))
    log = ledger_json(take_copy(site), ["log"], slug=None)
    keys = ("id", "stage", "checker", "status", "model", "report")
    assert [{k: g[k] for k in keys} for g in log["gate"]] == seq["log_gates"], log["gate"]
    for out, case, pre in runs:
        check_shape(out.obj, case, pre, "object")
