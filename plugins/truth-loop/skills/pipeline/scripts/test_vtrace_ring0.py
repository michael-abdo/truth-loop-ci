"""V-trace lane `ring0`: C-VTRACE-17..22 (docs/specs/v-trace-claims.md). Every test starts at need_tool (TW) or at an assert that
the keep step's file exists, so at BASE each reads red through its own assert; none skips. Importing this file needs no
trace_view.py / trace_marks.py. Shapes assumed (all OQ-11, defaults not signed):
  * KF = a JSON file under .truth/trace/<slug>/ (not marks.jsonl) with schema `truth-trace-run/1`, keys commit, gate_row,
    input_hash and `results` ({test id: status}).
  * a ring 0 mark `from` is the gate row id as a string (OQ-12); `grain` appears only for `file`.
  * gate-driven claims (19, 20, 22) reuse the codebase gate's own harness (test_codebase_gate.build_repo, imported inside bodies);
    claims 17, 18 plant a ledger row + KF by hand beside the acme-widget fixture (the writer is the thing under test).
"""
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys

import pytest

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)
import vtrace_support as vs  # noqa: E402

SLUG = "acme-widget"
TA, TB, TC, TD = "tests/test_a.py", "tests/test_b.py", "tests/test_c.py", "tests/test_d.py"
ALL_TESTS = ["%s::%s" % (f, n) for f, ns in vs.TESTS.items() for n in ns]


def sha(b):
    return hashlib.sha256(b if isinstance(b, bytes) else b.encode()).hexdigest()


def git_head(repo):
    return vs.sh(["git", "-C", str(repo), "rev-parse", "HEAD"])[1].strip()


def commit_all(repo, msg="w"):
    vs.sh(["git", "-C", str(repo), "add", "-A"])
    c, _, e = vs.sh(["git", "-C", str(repo), "commit", "-q", "--allow-empty", "-m", msg])
    assert c == 0, e
    return git_head(repo)


# ------------------------------------------------------------------------------ planted run (claims 17, 18)
def plant_run(repo, statuses, row_id=1, slug=SLUG, extra_inputs=()):
    """A codebase gate row (ledger's own hash rule, recomputed here) and its KF. statuses: {test id: status}."""
    repo = str(repo)
    inputs = sorted(set([t for t in vs.TESTS] + ["docs/specs/%s-claims-map.json" % slug] + list(extra_inputs)))
    rows = [{"path": p, "sha256": sha(open(os.path.join(repo, p), "rb").read())} for p in inputs]
    h = sha("\n".join("%s %s" % (r["path"], r["sha256"]) for r in rows))
    head = commit_all(repo)
    rec = {"op": "gate", "id": row_id, "slug": slug, "stage": "codebase", "checker": "stub", "status": "pass",
           "input_hash": h, "inputs": json.dumps(rows), "report": json.dumps({"commit": head}), "model": "m",
           "at": "2026-12-01T09:00:00"}
    lp = os.path.join(repo, ".truth", "ledger.jsonl")
    os.makedirs(os.path.dirname(lp), exist_ok=True)
    with open(lp, "a", encoding="utf-8") as f:
        f.write(json.dumps(rec, sort_keys=True) + "\n")
    kf = {"schema": "truth-trace-run/1", "commit": head, "gate_row": row_id, "input_hash": h, "results": dict(statuses)}
    d = os.path.join(repo, ".truth", "trace", slug)
    os.makedirs(d, exist_ok=True)
    with open(os.path.join(d, "run.json"), "w", encoding="utf-8") as f:
        json.dump(kf, f, sort_keys=True)
    return head, h


def marks_lines(repo, slug=SLUG):
    p = os.path.join(str(repo), ".truth", "trace", slug, "marks.jsonl")
    if not os.path.isfile(p):
        return None
    with open(p, encoding="utf-8") as f:
        return [json.loads(x) for x in f.read().split("\n") if x]


def latest(lines):
    out = {}
    for ln in lines or []:
        out[(ln["ring"], ln["id"])] = ln
    return out


def want_line(n, result, head, h, row_id="1", grain=None):
    d = {"schema": "truth-trace-mark/1", "ring": 0, "id": "C-WID-%02d" % n, "result": result, "from": row_id,
         "input_sha256": h, "commit": head}
    if grain:
        d["grain"] = grain
    return d


def strip(ln):
    d = {k: v for k, v in ln.items() if k != "at"}
    if d.get("grain") == "id":
        del d["grain"]
    return d


def statuses(fail=(), extra=None):
    s = {t: "pass" for t in ALL_TESTS}
    for t in fail:
        assert t in s or extra, t
        s[t] = "fail"
    s.update(extra or {})
    return s


def tid(f, n):
    return "%s::%s" % (f, n)


def written(tmp_path, st, files=()):
    """Scratch acme-widget repo + planted run + one TW run. Returns (repo, head, hash, M lines by (ring,id), exit, stdout)."""
    repo = vs.build_repo(tmp_path / "w")
    for rel, text in files:
        vs.write(repo, rel, text)
    head, h = plant_run(repo, st, extra_inputs=[f for f, _ in files])
    code, so, se = vs.run_tw(repo)
    lines = marks_lines(repo)
    assert lines, "TW wrote no marks (exit %s, stderr %r)" % (code, se[-200:])
    return repo, head, h, latest(lines), code, so


def read_kv(m, n):
    ln = m.get((0, "C-WID-%02d" % n))
    return None if ln is None else strip(ln)


# ------------------------------------------------------------------------------ C-VTRACE-17
# hand-written: which claims read fail when one test id reads fail (named join; C-WID-08 reads every id of tests/test_d.py)
JOIN_CASES = [
    ("17a-01", TA, "test_c_wid_01_parts_in_order", {1}),
    ("17a-06", TC, "test_c_wid_06_hidden_two", {6}),
    ("17a-07a", TC, "test_c_wid_07_survives_a", {7}),
    ("17a-07b", TD, "test_c_wid_07_survives_b", {7, 8}),
    ("17c-live", TD, "test_live_one", {8}),
]


@pytest.mark.parametrize("case,f,name,failing", JOIN_CASES, ids=[c[0] for c in JOIN_CASES])
def test_c_vtrace_17_a_named_id_joins_exactly_its_claim(tmp_path, case, f, name, failing):
    """C-VTRACE-17 (17a, 17c): one failing test id fails exactly the claims it joins; whole mark lines, grain file only for C-WID-08."""
    vs.need_tool("tw")
    repo, head, h, m, code, _ = written(tmp_path, statuses(fail=[tid(f, name)]))
    assert code == 0
    for n in range(1, 9):
        want = want_line(n, "fail" if n in failing else "pass", head, h, grain="file" if n == 8 else None)
        assert read_kv(m, n) == want, "C-WID-%02d" % n
    assert len(failing) > 0


def test_c_vtrace_17_b_lookalike_names_join_nothing(tmp_path):
    """C-VTRACE-17 (17b): test_c_wid_7_x, test_c_wid_070_x, test_c_giz_07_x fail and join no claim."""
    vs.need_tool("tw")
    text = "".join("def %s():\n    assert True\n\n" % n for n in ("test_c_wid_7_x", "test_c_wid_070_x", "test_c_giz_07_x"))
    extra = {tid("tests/test_x.py", n): "fail" for n in ("test_c_wid_7_x", "test_c_wid_070_x", "test_c_giz_07_x")}
    repo, head, h, m, code, _ = written(tmp_path, statuses(extra=extra), files=[("tests/test_x.py", text)])
    assert len(extra) == 3
    for n in range(1, 9):
        assert read_kv(m, n) == want_line(n, "pass", head, h, grain="file" if n == 8 else None), n


def test_c_vtrace_17_c_files_only_claim_has_grain_file(tmp_path):
    """C-VTRACE-17 (17c): C-WID-08 lists tests/test_d.py and has no named test: whole line holds grain file."""
    vs.need_tool("tw")
    repo, head, h, m, code, _ = written(tmp_path, statuses())
    assert read_kv(m, 8) == want_line(8, "pass", head, h, grain="file")
    assert [n for n in range(1, 8) if (m[(0, "C-WID-%02d" % n)].get("grain") or "id") != "id"] == []


def test_c_vtrace_17_d_claim_with_no_test_reads_none_without_grain(tmp_path):
    """C-VTRACE-17 (17d): C-WID-09 lists no file and has no named test: never a pass line; the view reads none, no grain."""
    vs.need_tool("tw")
    vs.need_tool("tv")
    repo, head, h, m, code, _ = written(tmp_path, statuses())
    assert read_kv(m, 9) in (None, want_line(9, "none", head, h))
    code, doc = vs.view_json(repo, tmp_path / "out")
    nodes = [v for _, v in vs.walk(doc) if isinstance(v, dict) and v.get("id") == "C-WID-09" and "result" in v]
    assert len(nodes) == 1
    assert nodes[0]["result"] == "none" and nodes[0].get("grain") in (None, "id")


def test_c_vtrace_17_e_unnamed_failing_test_in_a_named_claims_file_joins_nothing(tmp_path):
    """C-VTRACE-17 (17e): an unnamed failing test in test_a.py; the named claims there still read pass."""
    vs.need_tool("tw")
    a = vs.test_file_text(vs.TESTS[TA] + ["test_helper_unnamed"])
    repo, head, h, m, code, _ = written(tmp_path, statuses(extra={tid(TA, "test_helper_unnamed"): "fail"}), files=[(TA, a)])
    for n in (1, 2, 3):
        assert read_kv(m, n) == want_line(n, "pass", head, h), n


def test_c_vtrace_17_f_named_test_in_an_unlisted_file_still_joins(tmp_path):
    """C-VTRACE-17 (17f): test_c_wid_03_extra sits in tests/test_b.py (C-WID-03 lists test_a.py only) and fails: C-WID-03 fails."""
    vs.need_tool("tw")
    b = vs.test_file_text(vs.TESTS[TB] + ["test_c_wid_03_extra"])
    repo, head, h, m, code, _ = written(tmp_path, statuses(extra={tid(TB, "test_c_wid_03_extra"): "fail"}), files=[(TB, b)])
    assert read_kv(m, 3) == want_line(3, "fail", head, h)
    for n in (1, 2, 4, 5):
        assert read_kv(m, n) == want_line(n, "pass", head, h), n


@pytest.mark.parametrize("name,joins", [
    ("test_c_wid_03a_extra", True),     # one lowercase letter right after the digits: joins C-WID-03
    ("test_c_wid_03z", True),          # the letter may end the name
    ("test_c_wid_03ab_extra", False),  # two letters: no join
    ("test_c_wid_03A_extra", False),   # an upper-case letter: no join
    ("test_c_wid_3a_extra", False),    # digit string 3 is not 03, letter or not
    ("test_c_wid_030a_extra", False),  # digit string 030 is not 03, letter or not
])
def test_c_vtrace_17_g_one_letter_after_the_number_joins(tmp_path, name, joins):
    """C-VTRACE-17 (17g): the digits then at most one lowercase letter equal C's number: test_c_wid_03a_x joins C-WID-03, nothing else does."""
    vs.need_tool("tw")
    b = vs.test_file_text(vs.TESTS[TB] + [name])
    repo, head, h, m, code, _ = written(tmp_path, statuses(extra={tid(TB, name): "fail"}), files=[(TB, b)])
    assert read_kv(m, 3) == want_line(3, "fail" if joins else "pass", head, h)
    for n in (1, 2, 4, 5, 6, 7):
        assert read_kv(m, n) == want_line(n, "pass", head, h), n


# ------------------------------------------------------------------------------ C-VTRACE-18
def test_c_vtrace_18_a_all_green_claims_pass(tmp_path):
    """C-VTRACE-18 (18a): all green: every claim with a member reads pass (8 of the 9; C-WID-09 has no test, see report)."""
    vs.need_tool("tw")
    repo, head, h, m, code, _ = written(tmp_path, statuses())
    got = {n: read_kv(m, n)["result"] for n in range(1, 9)}
    assert got == {n: "pass" for n in range(1, 9)}


@pytest.mark.parametrize("case,f,name,failing", [
    ("18b-a", TA, "test_c_wid_02_count_equals_parts", {2}),
    ("18b-d", TD, "test_live_two", {8}),
    ("18d-c", TC, "test_c_wid_07_survives_a", {7}),
    ("18d-d", TD, "test_c_wid_07_survives_b", {7, 8}),
    ("18b-c", TC, "test_c_wid_06_hidden_one", {6}),
], ids=lambda x: x if isinstance(x, str) and x.startswith("18") else None)
def test_c_vtrace_18_b_one_red_file_reds_only_the_claims_it_backs(tmp_path, case, f, name, failing):
    """C-VTRACE-18 (18b, 18d): a red test id reds exactly the claims with a member in it; claims in other files keep pass."""
    vs.need_tool("tw")
    repo, head, h, m, code, _ = written(tmp_path, statuses(fail=[tid(f, name)]))
    got = {n: read_kv(m, n)["result"] for n in range(1, 9)}
    assert got == {n: ("fail" if n in failing else "pass") for n in range(1, 9)}
    assert len(failing) > 0 and len(failing) < 8


def test_c_vtrace_18_c_fixed_file_reads_pass_again(tmp_path):
    """C-VTRACE-18 (18c): red run, then a fixed run (new row, same file set): latest lines all pass, old lines kept as a prefix."""
    vs.need_tool("tw")
    repo, head, h, m, code, _ = written(tmp_path, statuses(fail=[tid(TA, "test_c_wid_02_count_equals_parts")]))
    p = os.path.join(str(repo), ".truth", "trace", SLUG, "marks.jsonl")
    before = open(p, "rb").read()
    assert read_kv(m, 2)["result"] == "fail"
    head2, h2 = plant_run(repo, statuses(), row_id=2)
    c2 = vs.run_tw(repo)[0]
    after = open(p, "rb").read()
    assert c2 == 0 and after.startswith(before) and len(after) > len(before)
    m2 = latest(marks_lines(repo))
    assert {n: read_kv(m2, n)["result"] for n in range(1, 9)} == {n: "pass" for n in range(1, 9)}


# ------------------------------------------------------------------------------ gate harness (claims 19, 20, 22)
def harness():
    import test_codebase_gate as T  # inside the body only: import cost and side effects stay out of collection
    return T


def gate_env(T, home, tmpd):
    e = T.harness_env(str(home))
    e["TMPDIR"] = str(tmpd)
    return e


def build_gate_repo(tmp_path, mode):
    T = harness()
    home, tmpd, dest = tmp_path / "home", tmp_path / "tmp", tmp_path / "g"
    for d in (home, tmpd, dest):
        os.makedirs(d)
    T.build_repo(str(dest), str(home), run_mode=mode)
    repo, env = str(dest / "repo"), gate_env(T, home, tmpd)
    record_proof(T, repo, env)
    return T, repo, env, str(tmpd)


def record_proof(T, repo, env):
    """Records the tier-A proof rows so the gate's proof read is green (the harness's own "ig" step). The adapter is a proof input:
    after a commit that edits it, call this again or the next gate run stops at proof_read (PROOF_STALE)."""
    ig = os.path.join(T.SKILLS, T.IG_REL)
    p = T.run([sys.executable, "-I", ig, "drive", "--repo", repo, "--config", T.CFG_REL, "--gate", "codebase", "--tier", "A"],
              cwd=repo, env=env, what="infra_gate.py drive")
    assert p.returncode == 0, "harness: infra_gate drive exit %s: %s" % (p.returncode, p.stdout[-300:])


def gate_argv(T, repo, cg=None):
    return [sys.executable, "-I", cg or T.CG_LIVE, "drive", "--repo", repo, "--slug", "widget", "--handoff", T.H_REL, "--tier", "A"]


def run_gate(T, repo, env, cg=None):
    p = T.run(gate_argv(T, repo, cg), cwd=repo, env=env, what="codebase gate")
    try:
        obj = json.loads(p.stdout)
    except ValueError:
        obj = None
    return p, obj


def find_kf(repo, slug="widget"):
    d = os.path.join(repo, ".truth", "trace", slug)
    if not os.path.isdir(d):
        return None
    for n in sorted(os.listdir(d)):
        if n == "marks.jsonl":
            continue
        try:
            o = json.load(open(os.path.join(d, n), encoding="utf-8"))
        except (ValueError, OSError):
            continue
        if isinstance(o, dict) and o.get("schema") == "truth-trace-run/1":
            return o
    return None


def set_mode(repo, old, new):
    p = os.path.join(repo, "ci", "adapter-a.py")
    t = open(p, encoding="utf-8").read()
    assert '"yes", "%s"' % old in t  # T-PRE
    open(p, "w", encoding="utf-8").write(t.replace('"yes", "%s"' % old, '"yes", "%s"' % new))
    return commit_all(repo, "mode " + new)


def set_mode_proved(T, repo, env, old, new):
    """set_mode, then record the tier-A proof again on the edited adapter so the next gate run reaches its run step."""
    c = set_mode(repo, old, new)
    record_proof(T, repo, env)
    return c


def head_of(repo):
    return git_head(repo)


# ------------------------------------------------------------------------------ C-VTRACE-19
def test_c_vtrace_19_a_kf_holds_every_reported_id_with_the_runners_statuses(tmp_path):
    """C-VTRACE-19 (19a): a red run with a skip, a fail and a passing id: KF equals the runner's three ids and statuses, bound to the run."""
    T, repo, env, _ = build_gate_repo(tmp_path, "one-skip+extra-id")
    want = {T.ID1: "pass", T.ID2: "skip", T.EXTRA_ID: "fail"}  # hand-written from the stub's modes
    p, obj = run_gate(T, repo, env)
    assert obj and obj.get("row_id") is not None, p.stdout
    kf = find_kf(repo)
    assert kf is not None, "no KF under .truth/trace/widget/ after a parsed run (the keep step is absent)"
    assert kf["results"] == want
    assert kf["commit"] == head_of(repo)
    assert kf["gate_row"] == obj["row_id"] and kf["input_hash"] == obj["input_hash"]


def test_c_vtrace_19_b_green_run_keeps_all_pass(tmp_path):
    """C-VTRACE-19 (19b): a green run: KF holds both ids as pass."""
    T, repo, env, _ = build_gate_repo(tmp_path, "all-pass")
    p, obj = run_gate(T, repo, env)
    assert obj and obj.get("status") == "pass", p.stdout
    kf = find_kf(repo)
    assert kf is not None, "no KF after a green run (the keep step is absent)"
    assert kf["results"] == {T.ID1: "pass", T.ID2: "pass"}


def test_c_vtrace_19_c_unreadable_result_leaves_no_kf_for_this_run(tmp_path):
    """C-VTRACE-19 (19c): a first green run keeps a KF; a second run's runner prints no JSON (RESULT_UNREADABLE): KF absent or names the older commit."""
    T, repo, env, _ = build_gate_repo(tmp_path, "all-pass")
    p, obj = run_gate(T, repo, env)
    first = find_kf(repo)
    assert first is not None, "the green run kept no KF (the keep step is absent)"
    c2 = set_mode_proved(T, repo, env, "all-pass", "bad-json")
    p, obj = run_gate(T, repo, env)
    assert obj and obj.get("token") == "RESULT_UNREADABLE", p.stdout
    kf = find_kf(repo)
    assert kf is None or (kf["commit"] == first["commit"] and kf["commit"] != c2)


def test_c_vtrace_19_d_second_run_replaces_kf(tmp_path):
    """C-VTRACE-19 (19d): two runs: KF names the second run's commit and row."""
    T, repo, env, _ = build_gate_repo(tmp_path, "all-pass")
    run_gate(T, repo, env)
    assert find_kf(repo) is not None, "no KF after the first run (the keep step is absent)"
    c2 = set_mode_proved(T, repo, env, "all-pass", "one-fail")
    p, obj = run_gate(T, repo, env)
    kf = find_kf(repo)
    assert kf["commit"] == c2 and kf["gate_row"] == obj["row_id"]
    assert kf["results"] == {T.ID1: "pass", T.ID2: "fail"}


def test_c_vtrace_19_e_temp_result_file_is_still_removed(tmp_path):
    """C-VTRACE-19 (19e): after a run with the keep step, the temp dir (TMPDIR of the run) holds no file."""
    T, repo, env, tmpd = build_gate_repo(tmp_path, "all-pass")
    assert os.listdir(tmpd) == []  # T-PRE
    run_gate(T, repo, env)
    assert find_kf(repo) is not None, "no KF (the keep step is absent)"
    assert os.listdir(tmpd) == []


def test_c_vtrace_19_f_ignore_line_added_once(tmp_path):
    """C-VTRACE-19 (19f): after two runs `.truth/.gitignore` holds `trace/` exactly once."""
    T, repo, env, _ = build_gate_repo(tmp_path, "all-pass")
    run_gate(T, repo, env)
    set_mode(repo, "all-pass", "one-fail")
    run_gate(T, repo, env)
    assert find_kf(repo) is not None, "no KF (the keep step is absent)"
    lines = open(os.path.join(repo, ".truth", ".gitignore"), encoding="utf-8").read().split("\n")
    assert lines.count("trace/") == 1


# ------------------------------------------------------------------------------ C-VTRACE-20
SCENARIOS = [("green", "all-pass", None), ("red", "one-fail", None), ("unreadable", "bad-json", "RESULT_UNREADABLE"),
             ("other_commit", "other-commit", "RUN_OF_OTHER_COMMIT"), ("env_error", "env-error", "ENV_ERROR"),
             ("empty", "empty", "EMPTY_RESULT"), ("id_missing", "one-missing", "ID_MISSING"),
             ("not_green", "one-skip", "ID_NOT_GREEN"), ("unmerged", "merged-false", "UNMERGED_SHARD_RESULT")]
DROP_KEYS = ("at", "id", "row_id")


def base_scripts(tmp_path):
    """A copy of the plugin's skills tree whose codebase_gate.py is the BASE text (hash-checked by base_text)."""
    T = harness()
    text = vs.base_text(vs.GATE_REL)
    dst = tmp_path / "base-skills"
    shutil.copytree(T.SKILLS, str(dst), ignore=shutil.ignore_patterns("__pycache__", "test_*", ".git"))
    gp = os.path.join(str(dst), "pipeline", "scripts", "codebase_gate.py")
    open(gp, "w", encoding="utf-8", newline="").write(text)
    return gp


def tuple_of(T, repo, p, obj, cg):
    norm = lambda s: re.sub(r'"seconds": [0-9.]+', '"seconds": 0', (s or "").replace(repo, "<R>").replace(cg, "<CG>"))
    rows = []
    lp = os.path.join(repo, ".truth", "ledger.jsonl")
    if os.path.isfile(lp):
        for ln in open(lp, encoding="utf-8").read().split("\n"):
            if ln.strip():
                r = json.loads(ln)
                if r.get("op") == "gate":
                    rows.append({k: v for k, v in r.items() if k not in DROP_KEYS})
    o = None if obj is None else {k: v for k, v in obj.items() if k not in DROP_KEYS}
    por = vs.sh(["git", "-C", repo, "status", "--porcelain"])[1]
    return {"exit": p.returncode, "stdout": norm(json.dumps(o, sort_keys=True)), "rows": json.loads(norm(json.dumps(rows))),
            "porcelain": por, "stderr": norm(p.stderr)}


def both(tmp_path, mode, prep=None):
    T, repo, env, _ = build_gate_repo(tmp_path, mode)
    a, b = str(tmp_path / "cA" / "repo"), str(tmp_path / "cB" / "repo")
    for r in (a, b):  # each copy keeps its own sibling `out` folder, where the harness's stubs log
        os.makedirs(os.path.dirname(r))
        shutil.copytree(repo, r, symlinks=True)
        os.makedirs(os.path.join(os.path.dirname(r), "out"))
    for r in (a, b):
        if prep:
            prep(r)
    base = base_scripts(tmp_path)
    pa, oa = run_gate(T, a, env)
    pb, ob = run_gate(T, b, env, cg=base)
    return T, (a, pa, oa), (b, pb, ob), (T.CG_LIVE, base)


@pytest.mark.parametrize("name,mode,token", SCENARIOS, ids=[s[0] for s in SCENARIOS])
def test_c_vtrace_20_a_keep_step_changes_nothing_the_gate_says(tmp_path, name, mode, token):
    """C-VTRACE-20 (20a): the same repo state under the live gate and the BASE gate: exit, stdout, ledger row, report, porcelain equal."""
    T, (a, pa, oa), (b, pb, ob), (cga, cgb) = both(tmp_path, mode)
    if name == "unreadable":  # no KF is expected for this run, so a green sibling run proves the keep step exists
        T2, r2, e2, _ = build_gate_repo(tmp_path / "sib", "all-pass")
        run_gate(T2, r2, e2)
        assert find_kf(r2) is not None, "the live gate keeps no KF on a green run: no keep step to compare (RED at BASE)"
    else:
        assert find_kf(a) is not None, "the live gate keeps no KF: no keep step to compare (RED at BASE)"
    if token:
        assert ob and ob.get("token") == token, "scenario precondition: BASE gate token"
    assert tuple_of(T, a, pa, oa, cga) == tuple_of(T, b, pb, ob, cgb)


def test_c_vtrace_20_b_unwritable_kf_folder_changes_nothing_but_one_stderr_line(tmp_path):
    """C-VTRACE-20 (20b): `.truth/trace` is a plain file so KF cannot be written: same tuple, one extra stderr line, no new token."""
    def prep(r):
        open(os.path.join(r, ".truth", "trace"), "w").write("not a folder\n") if os.path.isdir(os.path.join(r, ".truth")) \
            else (os.makedirs(os.path.join(r, ".truth")), open(os.path.join(r, ".truth", "trace"), "w").write("x\n"))
    T, (a, pa, oa), (b, pb, ob), (cga, cgb) = both(tmp_path, "all-pass", prep)
    assert os.path.isfile(os.path.join(a, ".truth", "trace"))  # T-PRE
    ta, tb = tuple_of(T, a, pa, oa, cga), tuple_of(T, b, pb, ob, cgb)
    la, lb = ta.pop("stderr").splitlines(), tb.pop("stderr").splitlines()
    assert ta == tb
    assert len(la) == len(lb) + 1, "expected exactly one extra error-stream line from the live gate"


def test_c_vtrace_20_c_tree_stays_clean(tmp_path):
    """C-VTRACE-20 (20c): after a live green run `git status --porcelain` equals the BASE run's and names no trace path."""
    T, (a, pa, oa), (b, pb, ob), (cga, cgb) = both(tmp_path, "all-pass")
    assert find_kf(a) is not None, "the live gate keeps no KF (no keep step)"
    pa_, pb_ = vs.sh(["git", "-C", a, "status", "--porcelain"])[1], vs.sh(["git", "-C", b, "status", "--porcelain"])[1]
    assert pa_ == pb_ and ".truth/trace" not in pa_


# ------------------------------------------------------------------------------ C-VTRACE-21
def view_state(repo, tmp_path, tag):
    code, doc = vs.view_json(repo, tmp_path / ("out-" + tag))
    res = {}
    for _, v in vs.walk(doc):
        if isinstance(v, dict) and "id" in v and "result" in v and str(v["id"]).startswith("C-WID-"):
            res[v["id"]] = v["result"]
    return res


def stale_world(tmp_path, extra_file=True):
    vs.need_tool("tw")
    vs.need_tool("tv")
    repo = vs.build_repo(tmp_path / "w")
    vs.write(repo, "notes/unlisted.txt", "not an input\n")
    plant_run(repo, statuses())
    c = vs.run_tw(repo)[0]
    assert c == 0
    return repo


ALL9 = {"C-WID-%02d" % n: "pass" for n in range(1, 9)}


def test_c_vtrace_21_a_changed_input_byte_reads_stale(tmp_path):
    """C-VTRACE-21 (21a): one byte of a listed input changes: every claim with a result reads stale."""
    repo = stale_world(tmp_path)
    assert {k: v for k, v in view_state(repo, tmp_path, "0").items() if k != "C-WID-09"} == ALL9  # T-PRE
    with open(os.path.join(repo, TA), "a") as f:
        f.write("# x\n")
    got = view_state(repo, tmp_path, "1")
    assert {k: v for k, v in got.items() if k != "C-WID-09"} == {k: "stale" for k in ALL9}


def test_c_vtrace_21_b_restored_byte_reads_pass_again(tmp_path):
    """C-VTRACE-21 (21b): change a byte, restore it: pass."""
    repo = stale_world(tmp_path)
    p = os.path.join(repo, TA)
    orig = open(p, "rb").read()
    open(p, "wb").write(orig + b"# x\n")
    assert set(v for k, v in view_state(repo, tmp_path, "1").items() if k != "C-WID-09") == {"stale"}  # T-PRE
    open(p, "wb").write(orig)
    assert {k: v for k, v in view_state(repo, tmp_path, "2").items() if k != "C-WID-09"} == ALL9


def test_c_vtrace_21_c_unlisted_file_change_keeps_pass(tmp_path):
    """C-VTRACE-21 (21c): a file the gate row does not list changes: still pass."""
    repo = stale_world(tmp_path)
    open(os.path.join(repo, "notes", "unlisted.txt"), "a").write("more\n")
    assert {k: v for k, v in view_state(repo, tmp_path, "1").items() if k != "C-WID-09"} == ALL9


def test_c_vtrace_21_d_deleted_input_reads_stale(tmp_path):
    """C-VTRACE-21 (21d): a listed input is deleted: stale."""
    repo = stale_world(tmp_path)
    os.remove(os.path.join(repo, TB))
    got = view_state(repo, tmp_path, "1")
    assert {k: v for k, v in got.items() if k != "C-WID-09"} == {k: "stale" for k in ALL9}


def test_c_vtrace_21_e_touch_without_byte_change_keeps_pass(tmp_path):
    """C-VTRACE-21 (21e): mtime moves, bytes do not: pass."""
    repo = stale_world(tmp_path)
    os.utime(os.path.join(repo, TA), (2000000000, 2000000000))
    assert {k: v for k, v in view_state(repo, tmp_path, "1").items() if k != "C-WID-09"} == ALL9


def test_c_vtrace_21_f_fail_on_changed_input_reads_stale(tmp_path):
    """C-VTRACE-21 (21f): a fail line plus a changed input reads stale (never none, never pass); the drop side is C-VTRACE-30."""
    vs.need_tool("tw")
    vs.need_tool("tv")
    repo = vs.build_repo(tmp_path / "w")
    plant_run(repo, statuses(fail=[tid(TA, "test_c_wid_01_parts_in_order")]))
    assert vs.run_tw(repo)[0] == 0
    assert view_state(repo, tmp_path, "0")["C-WID-01"] == "fail"  # T-PRE
    open(os.path.join(repo, TA), "a").write("# x\n")
    assert view_state(repo, tmp_path, "1")["C-WID-01"] == "stale"


# ------------------------------------------------------------------------------ C-VTRACE-22
TOKEN_MODES = [("RESULT_UNREADABLE", "bad-json"), ("RUN_OF_OTHER_COMMIT", "other-commit"), ("ENV_ERROR", "env-error"),
               ("EMPTY_RESULT", "empty"), ("ID_MISSING", "one-missing"), ("ID_NOT_GREEN", "one-skip"),
               ("UNMERGED_SHARD_RESULT", "merged-false")]


def m_bytes(repo):
    p = os.path.join(repo, ".truth", "trace", "widget", "marks.jsonl")
    return open(p, "rb").read() if os.path.isfile(p) else None


def skipped(so):
    return [l for l in so.split("\n") if l.startswith("skipped ")]


@pytest.mark.parametrize("token,mode", TOKEN_MODES, ids=[t[0] for t in TOKEN_MODES])
def test_c_vtrace_22_a_token_row_writes_no_mark(tmp_path, token, mode):
    """C-VTRACE-22 (22a): a gate row that carries the token: M's bytes unchanged, one `skipped <row id> <token>` line, exit 0."""
    vs.need_tool("tw")
    T, repo, env, _ = build_gate_repo(tmp_path, mode)
    p, obj = run_gate(T, repo, env)
    assert obj and obj.get("token") == token and obj.get("row_id") is not None, p.stdout  # gate's own token (B_o)
    before = m_bytes(repo)
    code, so, se = vs.run_tw(repo, "widget")
    assert code == 0, se
    assert m_bytes(repo) == before
    assert skipped(so) == ["skipped %s %s" % (obj["row_id"], token)]


def claim_ids(T):
    return sorted(re.findall(r"^#### (C-ACME-[0-9]+) ", T.CLAIMS_MD, re.M))


def test_c_vtrace_22_b_green_row_writes_its_lines(tmp_path):
    """C-VTRACE-22 (22b): a green row at HEAD: lines written for the two claims, bound to the row and HEAD; no skipped line."""
    vs.need_tool("tw")
    T, repo, env, _ = build_gate_repo(tmp_path, "all-pass")
    p, obj = run_gate(T, repo, env)
    assert obj and obj.get("status") == "pass" and obj.get("token") is None, p.stdout
    code, so, se = vs.run_tw(repo, "widget")
    lines = marks_lines(repo, "widget")
    assert code == 0 and lines, se
    ids = claim_ids(T)
    assert len(ids) == 2
    assert sorted(l["id"] for l in lines if l["ring"] == 0) == ids
    for l in lines:
        assert (l["result"], l["from"], l["input_sha256"], l["commit"]) == ("pass", str(obj["row_id"]), obj["input_hash"], head_of(repo))
    assert skipped(so) == []


def test_c_vtrace_22_c_green_row_then_new_commit_writes_no_pass(tmp_path):
    """C-VTRACE-22 (22c): green row, then a new commit before a new gate run: no pass mark, one `skipped <row id> commit` line."""
    vs.need_tool("tw")
    T, repo, env, _ = build_gate_repo(tmp_path, "all-pass")
    p, obj = run_gate(T, repo, env)
    assert obj and obj.get("status") == "pass", p.stdout
    c0 = head_of(repo)
    c1 = commit_all(repo, "next")
    assert c1 != c0
    before = m_bytes(repo)
    code, so, se = vs.run_tw(repo, "widget")
    assert code == 0, se
    assert m_bytes(repo) == before
    assert skipped(so) == ["skipped %s commit" % obj["row_id"]]


def test_c_vtrace_22_d_earlier_marks_stand_after_a_token_row(tmp_path):
    """C-VTRACE-22 (22d): good M first, then an ENV_ERROR row: M unchanged (earlier lines still there), one skipped line, exit 0."""
    vs.need_tool("tw")
    T, repo, env, _ = build_gate_repo(tmp_path, "all-pass")
    run_gate(T, repo, env)
    assert vs.run_tw(repo, "widget")[0] == 0
    good = m_bytes(repo)
    assert good, "no earlier marks to protect"
    set_mode_proved(T, repo, env, "all-pass", "env-error")
    p, obj = run_gate(T, repo, env)
    assert obj and obj.get("token") == "ENV_ERROR", p.stdout
    code, so, se = vs.run_tw(repo, "widget")
    assert code == 0 and m_bytes(repo) == good
    assert skipped(so) == ["skipped %s ENV_ERROR" % obj["row_id"]]
