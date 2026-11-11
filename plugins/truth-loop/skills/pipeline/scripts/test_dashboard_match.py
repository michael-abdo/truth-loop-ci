"""Tests for dashboard_match.py — the 🟢 loop gate (truth-loop v2, build step 6).

Claims: docs/specs/dashboard-match-claims.md, C-DASH-01 … C-DASH-12. The pin writer's claims (C-DASH-09,
C-DASH-10 and the writer half of C-DASH-12) live in test_pin_pull.py, which imports the helpers below. Each
test names its claim in the test name (`test_c_dash_NN_*`) and carries an `@claim` tag; known-bad fixtures
sit at fixtures/known-bad/C-DASH-<nn>.json, one case list per claim (claims §5 convention).

Evidence floor (claims §0.8): every run is a separate `python3 -I` subprocess with a PATH-only environment
(no PYTHONPATH, the plugin folder absent from sys.path), started in an empty cwd unless a case says
otherwise. Every assertion reads the exit code AND the whole parsed stdout JSON: the eleven keys compared as
one object, `findings` as a complete sorted list (never "contains code X"). Hashes, ages and arithmetic in
the expectations come from the test's own hashlib / datetime / plain Python over the bytes it wrote (R17),
never from the script's output; the fixture's literal details are cross-checked against that oracle before
the script runs. Before and after every run the test lists and hashes every path under its tmp_path (the
read-only oracle). The green §0.7 baseline is asserted before every one-change B_f (T2 guard). Every case
of C-DASH-01 … 07 re-runs as a variant with random value keys, a random area id and 1-3 blank lines above
the title, seeded from DASH_MATCH_TEST_SEED (printed on failure; set it to replay one run).

Status today: dashboard_match.py and pin_pull.py do not exist. Every test that runs them reads RED through
the missing-script trap (an exit-2 interpreter error with empty stdout fails `parse()`, never passes).
The only tests green today are the C-DASH-11 cases named `preexisting`, which run ledger.py (build step 4)
alone; the claim says so. Nothing here imports either script in-process.
"""
import ast
import hashlib
import json
import math
import os
import random
import re
import shutil
import stat
import subprocess
import sys
from datetime import datetime

import pytest

HERE = os.path.dirname(os.path.abspath(__file__))
SCRIPT = os.path.join(HERE, "dashboard_match.py")
WRITER = os.path.join(HERE, "pin_pull.py")
LEDGER = os.path.join(HERE, "ledger.py")
PLUGIN = os.path.abspath(os.path.join(HERE, "..", "..", ".."))
FIX = os.path.join(PLUGIN, "fixtures", "known-bad")
TIMEOUT = 20  # seconds per subprocess; a hang (a FIFO opened, a socket) is a red, never a wait
BASE_ENV = {"PATH": os.environ.get("PATH", "/usr/bin:/bin")}  # claims §0.8: a clean env, PATH only

TOP_KEYS = {"ok", "exit", "spec", "spec_sha256", "pull", "pull_sha256", "pulled_at", "sources", "formulas",
            "requirement_ids", "findings"}
EXIT2_KEYS = {"ok", "exit", "error"}
FINDING_KEYS = {"file", "line", "requirement", "code", "detail"}
EXIT2_TOKENS = {"spec_missing", "spec_unreadable", "spec_binary", "zero_requirements", "no_formulas", "internal_error"}
SPEC_CODES = {"FORMULA_OUTSIDE_REQUIREMENT", "FORMULA_MALFORMED", "DUPLICATE_FORMULA", "PULL_UNPINNED",
              "PULL_PIN_DUPLICATE", "PULL_PIN_MALFORMED", "PULL_MISSING", "PULL_HASH_DRIFT", "UNKNOWN_KEY",
              "FORMULA_ERROR", "MISMATCH"}
RECORD_CODES = {"PULL_INVALID", "SOURCES_UNNAMED", "PULL_NOT_READONLY", "VALUE_NOT_NUMBER", "PULL_STALE",
                "PULL_TIME_INVALID"}
HEX64 = re.compile(r"^[0-9a-f]{64}$")
STRICT_R = re.compile(r"^R-[A-Z0-9]+-[0-9]{2,}$")
PULLED_AT_RE = re.compile(r"^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}(\.\d{1,6})?(Z|[+-]\d{2}:\d{2})$")
BYTE_TOKEN = re.compile(rb"<BYTE:([0-9a-f]{2})>")  # a raw byte spliced into a text line after encoding

# ---- the §0.7 baseline pair, built by the test (never read from a file the script could also read) --------
G_NOW = "2026-11-10T16:00:00Z"
G_PULLED_AT = "2026-11-10T15:04:05Z"
G_SPEC_LINES = [
    "# Sessions board — spec",
    "> pull: G_pull.json sha256:<H>",
    "",
    "## Requirements",
    "",
    "#### R-ACME-01 · Active share tracks sessions",
    "Elements: E-ACME-01",
    "Pass/fail: open the sessions board; the active card reads 41 of 100.",
    "Formula: active = sessions_30d * 0.4 ± 2",
    "",
    "#### R-ACME-02 · Total splits into channels",
    "Elements: E-ACME-02",
    "Pass/fail: the board total equals the sum of the three channel cards.",
    "Formula: sessions_30d = sum(web, app, email)",
    "",
    "## Non-goals",
    "- Trends.",
    "",
    "## Open questions",
    "- Which board? Default: the sessions board.",
]
G_SPEC_TEXT = "\n".join(G_SPEC_LINES) + "\n"
G_PULL = {"schema": "truth-dashboard-pull/1", "pulled_at": G_PULLED_AT,
          "sources": [{"name": "sessions board", "tool": "example-read", "read_only": True}],
          "values": {"sessions_30d": 100, "active": 41, "web": 60, "app": 30, "email": 10}}
G_PULL_BYTES = (json.dumps(G_PULL) + "\n").encode("utf-8")
G_KEYS = ["sessions_30d", "active", "web", "app", "email"]
G_REQUIREMENT_IDS = ["R-ACME-01", "R-ACME-02"]
G_SOURCES = ["sessions board"]
BASELINE_CASE = {"name": "baseline", "script": "dashboard_match.py", "argv_extra": ["--now", G_NOW],
                 "expect_exit": 0, "expect_findings": [], "expect_formulas": 2,
                 "why": "the §0.7 pair: two formulas, a fresh pinned record, no finding"}


# ---- fixtures ------------------------------------------------------------------------------------------
def fixture(cid):
    with open(os.path.join(FIX, f"{cid}.json"), encoding="utf-8") as f:
        return json.load(f)


def cases(cid):
    return fixture(cid)["cases"]


def case_named(cid, name):
    return next(c for c in cases(cid) if c["name"] == name)


def case_ids(c):
    return c["name"]


def sha256(data):
    return hashlib.sha256(data).hexdigest()


def sha256_path(path):
    with open(path, "rb") as f:
        return hashlib.sha256(f.read()).hexdigest()


# ---- building the documents a case names ----------------------------------------------------------------
def record_bytes(case):
    """The record's bytes: raw hex, a text, or a JSON object (None = G_pull) serialised like the baseline."""
    if case.get("pull_bytes_hex") is not None:
        return bytes.fromhex(case["pull_bytes_hex"])
    if case.get("pull_text") is not None:
        return case["pull_text"].encode("utf-8")
    obj = case.get("pull_json")
    return (json.dumps(G_PULL if obj is None else obj) + "\n").encode("utf-8")


def apply_edits(text, edits):
    """Edits apply in order to the CURRENT text's 1-based lines: {"line", "text"} replaces, {"line", "insert"}
    makes the inserted text that line, {"line", "delete": true} removes it."""
    lines = text.split("\n")
    for e in edits:
        n = e["line"]
        if e.get("delete"):
            del lines[n - 1]
        elif "insert" in e:
            lines.insert(n - 1, e["insert"])
        else:
            lines[n - 1] = e["text"]
    return "\n".join(lines)


def fill_hash(text, h):
    """<H> = the pin hash; <H63> and <HUP> are its malformed cousins (63 digits, upper case)."""
    return text.replace("<H63>", h[:63]).replace("<HUP>", h.upper()).replace("<H>", h)


def to_bytes(text, case):
    data = text.encode("utf-8")
    if case.get("spec_crlf"):
        data = text.replace("\n", "\r\n").encode("utf-8")
    return BYTE_TOKEN.sub(lambda m: bytes.fromhex(m.group(1).decode()), data)


def write_record(docs, case, rec):
    """Place the record (or the non-file the case asks for) at the pin's path; return (path, kind)."""
    kind = case.get("pull_kind", "file")
    path = docs / case.get("pull_name", "G_pull.json")
    path.parent.mkdir(parents=True, exist_ok=True)
    if kind in ("file", "chmod0"):
        path.write_bytes(rec)
        if kind == "chmod0":
            os.chmod(path, 0)
    elif kind == "dir":
        path.mkdir()
    elif kind == "fifo":
        os.mkfifo(path)
    elif kind == "dangling":
        os.symlink(str(docs / "nowhere.json"), path)
    elif kind != "missing":
        raise ValueError(kind)
    return path, kind


def materialize(tmp_path, case, relative=False):
    """Write the case's spec and record under tmp_path/docs; return the argv and every path the run uses.
    The pin hash is the test's own sha256 of the record bytes it wrote (repin, the default) or of G_pull's
    bytes (repin false: the record drifted under its pin). Line numbers in edits are G_spec's (§0.7)."""
    docs = tmp_path / "docs"
    docs.mkdir(exist_ok=True)
    cwd = tmp_path / "cwd"
    cwd.mkdir(exist_ok=True)
    rec = record_bytes(case)
    pull_path, kind = write_record(docs, case, rec)
    pin_hash = sha256(rec) if (case.get("repin", True) and kind in ("file", "chmod0")) else sha256(G_PULL_BYTES)
    text = fill_hash(apply_edits(G_SPEC_TEXT if case.get("spec_text") is None else case["spec_text"], case.get("spec_edits", [])), pin_hash)
    spec_bytes = to_bytes(text, case)
    spec = docs / "G_spec.md"
    skind = case.get("spec_kind", "file")
    if skind == "dir":
        spec.mkdir()
    elif skind in ("file", "chmod0"):
        spec.write_bytes(spec_bytes)
        if skind == "chmod0":
            os.chmod(spec, 0)
    elif skind != "missing":
        raise ValueError(skind)
    if relative:
        run_cwd, spec_arg = docs, "./" + spec.name
    else:
        run_cwd, spec_arg = cwd, str(spec)
    pull_name = case.get("pull_name", "G_pull.json")
    return {"argv": ["--spec", spec_arg] + list(case.get("argv_extra", [])), "cwd": run_cwd, "docs": docs,
            "spec_path": spec, "spec_arg": spec_arg, "spec_bytes": spec_bytes, "pull_path": pull_path,
            "pull_name": pull_name, "pull_kind": kind,
            "resolved_pull": os.path.normpath(os.path.join(os.path.dirname(spec_arg), pull_name)),
            "pin_hash": pin_hash, "rec_bytes": rec}


# ---- running the checker --------------------------------------------------------------------------------
def run_cli(argv, cwd, env=None, timeout=TIMEOUT, isolated=True, script=SCRIPT):
    """One run as a separate interpreter (`python3 -I <script> …`); stdout/stderr come back as bytes."""
    cmd = [sys.executable] + (["-I"] if isolated else []) + [script] + list(argv)
    return subprocess.run(cmd, cwd=str(cwd), env=BASE_ENV if env is None else env, capture_output=True, timeout=timeout)


def tree(root):
    """path -> sha256 | 'dir' | 'link:<target>' | 'special' | 'unreadable' for everything under root: the
    read-only oracle of §0.8 (a FIFO or a dangling link is listed, never opened)."""
    out = {}
    for d, dirs, files in os.walk(root):
        for name in dirs:
            out[os.path.join(d, name)] = "dir"
        for fn in files:
            p = os.path.join(d, fn)
            st = os.lstat(p)
            if stat.S_ISLNK(st.st_mode):
                out[p] = "link:" + os.readlink(p)
            elif not stat.S_ISREG(st.st_mode):
                out[p] = "special"
            else:
                try:
                    out[p] = sha256_path(p)
                except OSError:
                    out[p] = "unreadable"
    return out


def run_checked(tmp_path, argv, cwd, env=None, isolated=True, script=SCRIPT, allow=()):
    """Run, then prove nothing under tmp_path changed (except the paths in `allow`, the writer's one spec)."""
    before = tree(tmp_path)
    p = run_cli(argv, cwd, env=env, isolated=isolated, script=script)
    after = tree(tmp_path)
    changed = {k for k in set(before) | set(after) if before.get(k) != after.get(k)} - {str(a) for a in allow}
    assert not changed, f"the run created, changed or removed {sorted(changed)}"
    return p


def run_trap(tmp_path, argv, cwd, script, env=None):
    """A run WITHOUT -I beside a planted module (the plant must be live for the -I contract to be testable):
    the interpreter may write the plant's __pycache__ next to it; every other path under tmp_path must stay."""
    before = tree(tmp_path)
    p = run_cli(argv, cwd, env=env, isolated=False, script=script)
    after = tree(tmp_path)
    changed = {k for k in set(before) | set(after) if before.get(k) != after.get(k)}
    assert all("__pycache__" in k for k in changed), f"the run created, changed or removed {sorted(changed)}"
    return p


def parse(p):
    """E1 + E3: the stdout JSON cross-checked against the exit code and the §0.6 contract (eleven keys, five
    finding keys, the sort order, the exit rule). Empty stdout (a missing script, a traceback) fails here."""
    out = p.stdout.decode("utf-8", "replace")
    err = p.stderr.decode("utf-8", "replace")[-400:]
    assert out.strip(), f"empty stdout (exit {p.returncode}); stderr: {err!r}"
    obj = json.loads(out)  # a progress line or a second object raises here
    assert isinstance(obj, dict), obj
    assert obj.get("exit") == p.returncode, (obj.get("exit"), p.returncode)
    assert obj.get("ok") is (p.returncode == 0), (obj.get("ok"), p.returncode)
    if p.returncode in (0, 1):
        assert set(obj) == TOP_KEYS, sorted(obj)
        assert p.stdout.endswith(b"\n") and p.stdout.count(b"\n") == 1, p.stdout[:200]
        assert isinstance(obj["spec"], str) and HEX64.match(obj["spec_sha256"] or ""), (obj["spec"], obj["spec_sha256"])
        assert obj["pull"] is None or isinstance(obj["pull"], str), obj["pull"]
        assert obj["pull_sha256"] is None or HEX64.match(obj["pull_sha256"]), obj["pull_sha256"]
        assert obj["pulled_at"] is None or isinstance(obj["pulled_at"], str), obj["pulled_at"]
        assert isinstance(obj["sources"], list) and all(isinstance(s, str) and s for s in obj["sources"]), obj["sources"]
        assert isinstance(obj["formulas"], int) and not isinstance(obj["formulas"], bool) and obj["formulas"] >= 0, obj["formulas"]
        ids = obj["requirement_ids"]
        assert isinstance(ids, list) and all(isinstance(i, str) and STRICT_R.match(i) for i in ids) and len(set(ids)) == len(ids), ids
        fs = obj["findings"]
        assert isinstance(fs, list), fs
        for f in fs:
            assert set(f) == FINDING_KEYS, sorted(f)
            assert f["line"] is None or (isinstance(f["line"], int) and not isinstance(f["line"], bool) and f["line"] >= 1), f
            assert f["requirement"] is None or STRICT_R.match(f["requirement"]), f
            assert f["code"] in SPEC_CODES | RECORD_CODES, f
            if f["code"] in RECORD_CODES or f["file"] != obj["spec"]:
                assert f["file"] == obj["pull"] and f["line"] is None and f["requirement"] is None, f
            if f["code"].startswith("PULL_"):
                assert f["requirement"] is None, f
        key = lambda f: (0 if f["file"] == obj["spec"] else 1, f["line"] or 0, f["code"], str(f["detail"]))  # noqa: E731
        assert fs == sorted(fs, key=key), fs
        assert (p.returncode == 0) == (fs == [] and obj["formulas"] >= 1), (p.returncode, obj["formulas"], fs)
        assert (p.returncode == 1) == (fs != []), (p.returncode, fs)
    elif p.returncode == 2:
        assert set(obj) == EXIT2_KEYS, sorted(obj)
        assert isinstance(obj["error"], str) and ": " in obj["error"], obj
        assert obj["error"].split(":", 1)[0] in EXIT2_TOKENS, obj["error"]
    else:
        pytest.fail(f"exit code {p.returncode} is outside {{0, 1, 2}}: stdout {out[:300]!r} stderr {err!r}")
    return obj


def expected_finding(e, run):
    """A fixture finding with its placeholders filled: file spec|pull, detail <pull>, <PIN>, <ACT>, <H>…"""
    detail = e.get("detail")
    if isinstance(detail, str):
        detail = fill_hash(detail, run["pin_hash"]).replace("<pull>", run["resolved_pull"])
        detail = detail.replace("<PIN>", run["pin_hash"]).replace("<ACT>", sha256(run["rec_bytes"]))
    return {"file": run["spec_arg"] if e["file"] == "spec" else run["resolved_pull"], "line": e.get("line"),
            "requirement": e.get("requirement"), "code": e["code"], "detail": detail}


def expected_object(case, run):
    """The whole exit-0/1 object the case expects; fields a case leaves out take the baseline's values."""
    exit_ = case["expect_exit"]
    return {"ok": exit_ == 0, "exit": exit_, "spec": run["spec_arg"], "spec_sha256": sha256(run["spec_bytes"]),
            "pull": run["resolved_pull"] if case.get("expect_pull", "resolved") == "resolved" else None,
            "pull_sha256": sha256(run["rec_bytes"]) if case.get("expect_pull_sha256", "actual") == "actual" else None,
            "pulled_at": case.get("expect_pulled_at", G_PULLED_AT),
            "sources": case.get("expect_sources", G_SOURCES),
            "formulas": case["expect_formulas"],
            "requirement_ids": case.get("expect_requirement_ids", G_REQUIREMENT_IDS),
            "findings": [expected_finding(e, run) for e in case.get("expect_findings", [])]}


def assert_exit2(p, case):
    obj = parse(p)
    assert p.returncode == 2, (p.returncode, obj)
    prefixes = case["expect_error_prefix"]
    prefixes = [prefixes] if isinstance(prefixes, str) else prefixes
    token = obj["error"].split(":", 1)[0].strip()
    assert token in prefixes, (token, prefixes, obj["error"])
    assert not re.search(r'"ok"\s*:\s*true', p.stdout.decode("utf-8", "replace"))  # never a green token
    return obj


def assert_case(p, run, case):
    """The whole expectation of one fixture case against one run (E1 + E3): one object, compared whole."""
    if case.get("expect_stderr_clean"):
        assert b"Traceback" not in p.stderr, p.stderr[-600:]
    if case["expect_exit"] == 2:
        return assert_exit2(p, case)
    obj = parse(p)
    assert p.returncode == case["expect_exit"], (p.returncode, case["expect_exit"], obj)
    exp = expected_object(case, run)
    for e, g in zip(exp["findings"], obj.get("findings", [])):
        if e["detail"] == "<any>" and g.get("code") == e["code"]:  # PULL_UNPINNED: the claims fix no detail
            e["detail"] = g.get("detail")
    assert obj == exp, "\n".join(f"{k}: got {obj.get(k)!r}\n{' ' * len(k)}  exp {exp[k]!r}" for k in TOP_KEYS if obj.get(k) != exp[k])
    return obj


def restore_modes(run):
    """A chmod-0 document gets 0o644 back once the run and the oracle are done (claims C-DASH-03 f)."""
    for p in (run["pull_path"], run["spec_path"]):
        try:
            if os.path.isfile(p) and not os.access(p, os.R_OK):
                os.chmod(p, 0o644)
        except OSError:
            pass


def run_case(tmp_path, case, relative=False, env=None):
    run = materialize(tmp_path, case, relative=relative)
    try:
        return run_checked(tmp_path, run["argv"], run["cwd"], env=env), run
    finally:
        restore_modes(run)


def needs_unprivileged(case):
    if "chmod0" in (case.get("pull_kind"), case.get("spec_kind")) and os.geteuid() == 0:
        pytest.skip("root opens anything; this case needs an unprivileged user (skip ≠ pass)")


# ---- oracles the test computes itself (R17) ----------------------------------------------------------------
def age_hours(pulled_at, now):
    return (datetime.fromisoformat(now) - datetime.fromisoformat(pulled_at)).total_seconds() / 3600.0


def flag_value(argv, flag, default=None):
    return argv[argv.index(flag) + 1] if flag in argv else default


def mismatch_detail(key, lhs, result, tol):
    return f"lhs={key} expected={lhs!r} actual={result!r} difference={abs(lhs - result)!r} tolerance={tol}"


# plain-Python arithmetic behind every MISMATCH detail the fixtures spell out (case name -> details in order)
MISMATCH_ORACLE = {
    ("C-DASH-02", "max_parses_then_mismatch"): [("active", 41.0, max(100.0, 41.0), "exact")],
    ("C-DASH-05", "abs_tol_half_mismatch"): [("active", 41.0, 100 * 0.4, "0.5")],
    ("C-DASH-05", "exact_tiny_diff"): [("active", 41.0, 41.0000001, "exact")],
    ("C-DASH-05", "rel_tol_2pct_mismatch"): [("active", 41.0, 100 * 0.4, "2%")],
    ("C-DASH-05", "rel_zero_lhs_mismatch"): [("zero", 0.0, 100.0 - 99, "5%")],
    ("C-DASH-05", "both_wrong_two_mismatches"): [("active", 41.0, 100 * 0.4, "0.5"), ("sessions_30d", 100.0, 60.0 + 30.0, "exact")],
    ("C-DASH-05", "rel_tol_against_lhs_mismatch"): [("active", 41.0, 100 * 0.431, "5%")],
    ("C-DASH-07", "order_mismatch_then_stale"): [("active", 41.0, 100 * 0.4, "0.5"), ("sessions_30d", 100.0, 60.0 + 30.0, "exact")],
    ("C-DASH-07", "mismatch_in_second_block"): [("sessions_30d", 100.0, 60.0 + 30.0, "exact")],
    ("C-DASH-07", "order_line_before_code"): [("active", 41.0, 100 * 0.5, "exact")],
}
# why each red case that splits two readings of the rule is red under the claims' reading (asserted first)
RED_ORACLE = {
    "rel_tol_against_lhs_mismatch": abs(41.0 - 100 * 0.431) > 5 / 100 * abs(41.0) and abs(41.0 - 100 * 0.431) <= 5 / 100 * abs(100 * 0.431),
}
# why each green arithmetic case is green, in plain Python (asserted before the script runs)
GREEN_ORACLE = {
    "abs_tol_2_green": abs(41.0 - 100 * 0.4) <= 2,
    "min_parses_green": math.isclose(41.0, min(100.0, 41.0), rel_tol=1e-9, abs_tol=0),
    "round_with_digits_green": math.isclose(41.0, round(100 * 0.41, 0), rel_tol=1e-9, abs_tol=0),
    "exact_match_green": math.isclose(41.0, 100 * 0.41, rel_tol=1e-9, abs_tol=0),
    "rel_tol_3pct_green": abs(41.0 - 100 * 0.4) <= 3 / 100 * abs(41.0),
    "round_half_even_sum": math.isclose(41.0, float(round(2.5)) + float(round(3.5)) + 35.0, rel_tol=1e-9, abs_tol=0),
    "round_half_even_web": math.isclose(60.0, float(round(60.5)), rel_tol=1e-9, abs_tol=0),
    "round_digits_product": math.isclose(60.0, round(0.125, 2) * 500, rel_tol=1e-9, abs_tol=0),
    "rel_zero_lhs_green": abs(0.0 - (100.0 - 100)) <= 5 / 100 * abs(0.0),
    "unary_minus_green": abs(41.0 - (-(-100.0) * 0.4)) <= 2,
    "abs_green": abs(41.0 - math.fabs(0 - 100.0) * 0.4) <= 2,
    "unary_minus_nested_parens": abs(41.0 - (-(-100.0) * (0.2 + 0.2))) <= 2,
    "plus_minus_alias": abs(41.0 - 100 * 0.4) <= 2,
    # relative tolerance is taken of abs(lhs): green here, red if taken of result or of a signed lhs
    "rel_tol_against_lhs_green": abs(41.0 - 100 * 0.39) <= 5 / 100 * abs(41.0) and abs(41.0 - 100 * 0.39) > 5 / 100 * abs(100 * 0.39),
    "rel_tol_negative_lhs_green": abs(-41.0 - (-(100.0) * 0.4)) <= 5 / 100 * abs(-41.0) and not abs(-41.0 - (-(100.0) * 0.4)) <= 5 / 100 * -41.0,
    # exact is math.isclose, never ==: green here, red under ==
    "exact_isclose_not_equal_green": math.isclose(41.0, 100.0 * 4.1 / 10.0, rel_tol=1e-9, abs_tol=0) and 100.0 * 4.1 / 10.0 != 41.0,
}


def check_oracles(cid, case):
    """The fixture's literal details must equal what plain Python computes from the same inputs."""
    key = (cid, case["name"])
    if key in MISMATCH_ORACLE:
        got = [f["detail"] for f in case["expect_findings"] if f["code"] == "MISMATCH"]
        exp = [mismatch_detail(*row) for row in MISMATCH_ORACLE[key]]
        assert got == exp, f"fixture detail drifted from plain Python: {got} != {exp}"
    if case["name"] in GREEN_ORACLE:
        assert GREEN_ORACLE[case["name"]] is True, f"the arithmetic behind {case['name']} does not hold"
        assert case["expect_exit"] == 0, case["name"]
    if case["name"] in RED_ORACLE:
        assert RED_ORACLE[case["name"]] is True, f"the arithmetic behind {case['name']} does not hold"
        assert case["expect_exit"] == 1, case["name"]
    argv = case.get("argv_extra", [])
    now = flag_value(argv, "--now")
    pj = case.get("pull_json")
    rec = G_PULL if pj is None else (pj if isinstance(pj, dict) else {})
    pulled_at = rec.get("pulled_at") if case.get("pull_text") is None and case.get("pull_bytes_hex") is None else None
    if now and isinstance(pulled_at, str) and PULLED_AT_RE.match(pulled_at):
        age = age_hours(pulled_at, now)
        max_age = float(flag_value(argv, "--max-age", "24.0"))
        for f in case.get("expect_findings", []):
            if f["code"] == "PULL_STALE":
                assert f["detail"] == f"age_hours={age!r} max_age_hours={max_age!r}", (f["detail"], age, max_age)
                assert age > max_age, (age, max_age)
            if f["code"] == "PULL_TIME_INVALID" and f["detail"] == "future":
                assert age < 0, age
        if not any(f["code"] in ("PULL_STALE", "PULL_TIME_INVALID") for f in case.get("expect_findings", [])) and case["expect_exit"] != 2:
            assert 0 <= age <= max_age, (age, max_age)


# ---- the green baseline, asserted before every one-change B_f (T2 guard) ----------------------------------
@pytest.fixture(scope="session")
def baseline(tmp_path_factory):
    root = tmp_path_factory.mktemp("baseline")
    run = materialize(root, BASELINE_CASE)
    return {"case": BASELINE_CASE, "run": run, "proc": run_checked(root, run["argv"], run["cwd"])}


def assert_baseline(b):
    """A B_f that stays red against a baseline that was never green proves nothing (claims §0.7)."""
    obj = assert_case(b["proc"], b["run"], b["case"])
    assert obj["formulas"] == 2 and obj["requirement_ids"] == G_REQUIREMENT_IDS and obj["sources"] == G_SOURCES
    return obj


def imported_modules(path):
    """Top-level names of every import in the script; a relative import counts as the non-stdlib name '.'"""
    with open(path, encoding="utf-8") as f:
        mod = ast.parse(f.read(), filename=path)
    names = set()
    for node in ast.walk(mod):
        if isinstance(node, ast.Import):
            names.update(a.name.split(".")[0] for a in node.names)
        elif isinstance(node, ast.ImportFrom):
            names.add("." if node.level else (node.module or ".").split(".")[0])
    return names


def names_in_source(path, wanted):
    """Attribute, Name and imported names that hit the wanted set (the environment / config source walk)."""
    with open(path, encoding="utf-8") as f:
        mod = ast.parse(f.read(), filename=path)
    hits = set()
    for node in ast.walk(mod):
        if isinstance(node, ast.Attribute) and node.attr in wanted:
            hits.add(node.attr)
        elif isinstance(node, ast.Name) and node.id in wanted:
            hits.add(node.id)
        elif isinstance(node, ast.ImportFrom):
            hits.update(a.name for a in node.names if a.name in wanted)
    return hits


def assert_refused(p, usage_names=("--spec",)):
    """A command line the parser refuses: exit 2, EMPTY stdout, usage text on stderr, no green token anywhere."""
    out = p.stdout.decode("utf-8", "replace")
    err = p.stderr.decode("utf-8", "replace")
    assert p.returncode == 2, (p.returncode, out[:200], err[-300:])
    assert p.stdout == b"", out[:300]
    assert "usage" in err.lower(), err[-400:]
    for name in usage_names:
        assert name in err, (name, err[-400:])
    assert '"ok"' not in err, err[-300:]


def plant_copy(tmp_path, script, plant_body):
    """Copy the script to tmp_path/s/ beside a planted hashlib.py; return the copy's path."""
    s = tmp_path / "s"
    s.mkdir(exist_ok=True)
    copy = s / os.path.basename(script)
    shutil.copyfile(script, copy)  # a missing script raises here: RED, never a silent pass
    (s / "hashlib.py").write_text(plant_body, encoding="utf-8")
    return copy


# ---- variants: random value keys, a random area id, blank lines above the title (claims §0.8) ---------------
VARIANT_SEED = os.environ.get("DASH_MATCH_TEST_SEED") or os.urandom(8).hex()
VARIANT_CHARS = "ABCFGHIJKLMQSUVWXYZ"  # no E: never ACME; no D/N/O/P/R/T: never none, todo, tbd, pass
VARIANT_CLAIMS = ["C-DASH-01", "C-DASH-02", "C-DASH-03", "C-DASH-04", "C-DASH-05", "C-DASH-06", "C-DASH-07"]
VARIANT_CASES = [(cid, c) for cid in VARIANT_CLAIMS for c in cases(cid) if c.get("variant", True)]


def swap_area(obj, area):
    """Every ACME in the case's strings becomes the variant area (ids R-ACME-NN, E-ACME-NN)."""
    if isinstance(obj, str):
        return obj.replace("ACME", area)
    if isinstance(obj, list):
        return [swap_area(x, area) for x in obj]
    if isinstance(obj, dict):
        return {k: swap_area(x, area) for k, x in obj.items()}
    return obj


def rename_keys(obj, mapping):
    """Every whole-word value key (sessions_30d, active, …) in strings and dict keys becomes its random name."""
    pat = re.compile(r"\b(" + "|".join(map(re.escape, mapping)) + r")\b")
    if isinstance(obj, str):
        return pat.sub(lambda m: mapping[m.group(1)], obj)
    if isinstance(obj, list):
        return [rename_keys(x, mapping) for x in obj]
    if isinstance(obj, dict):
        return {rename_keys(k, mapping): rename_keys(x, mapping) for k, x in obj.items()}
    return obj


def variant_of(case, rng):
    """The case under a random area, random value keys and k blank lines above the title; expected line
    numbers move by k. Edits are applied here (G_spec numbering) before the shift. Returns (case, info)."""
    area = rng.choice(VARIANT_CHARS) + "".join(rng.choice(VARIANT_CHARS + "0123456789") for _ in range(rng.randint(2, 5)))
    keys = G_KEYS + (["zero"] if "zero" in json.dumps(case) else [])
    names = set()
    while len(names) < len(keys):
        names.add("k" + "".join(rng.choice("abcdefghijklmnopqrstuvwxyz0123456789") for _ in range(rng.randint(3, 6))) + rng.choice(["", "_v"]))
    mapping = dict(zip(keys, sorted(names)))
    v = rename_keys(swap_area(dict(case), area), mapping)
    base = rename_keys(swap_area(G_SPEC_TEXT, area), mapping) if v.get("spec_text") is None else v["spec_text"]
    text = apply_edits(base, v.get("spec_edits", []))
    k = rng.randint(1, 3)
    v["spec_text"], v["spec_edits"] = "\n" * k + text, []
    if v.get("pull_json") is None and v.get("pull_text") is None and v.get("pull_bytes_hex") is None:
        v["pull_json"] = rename_keys(G_PULL, mapping)
    for e in v.get("expect_findings", []):
        if e.get("line") is not None:
            e["line"] += k
    if "expect_requirement_ids" not in v:
        v["expect_requirement_ids"] = swap_area(G_REQUIREMENT_IDS, area)
    return v, {"area": area, "keys": mapping, "shift": k}


# ---- the baseline first ---------------------------------------------------------------------------------
def test_c_dash_07_baseline_green_with_the_eleven_keys_and_exact_values(baseline):
    """@claim C-DASH-07, C-DASH-06 — the §0.7 pair exits 0: eleven keys, two formulas, both ids, the
    source name, pulled_at echoed, pull resolved beside the spec, pull_sha256 = the test's hash."""
    obj = assert_baseline(baseline)
    run = baseline["run"]
    assert obj["ok"] is True and obj["exit"] == 0 and obj["findings"] == []
    assert obj["spec"] == run["spec_arg"]
    assert obj["pull"] == os.path.normpath(os.path.join(os.path.dirname(run["spec_arg"]), "G_pull.json"))
    assert obj["pull_sha256"] == sha256(run["rec_bytes"]) == run["pin_hash"]
    assert obj["spec_sha256"] == sha256(run["spec_path"].read_bytes())
    assert obj["pulled_at"] == G_PULLED_AT


# ---- C-DASH-01 the record's one documented shape ---------------------------------------------------------
@pytest.mark.parametrize("case", cases("C-DASH-01"), ids=case_ids)
def test_c_dash_01_record_shape_findings_whole_list(baseline, tmp_path, case):
    """@claim C-DASH-01 — one-field mutations of G_pull, re-pinned so stage V runs: SOURCES_UNNAMED,
    PULL_NOT_READONLY, VALUE_NOT_NUMBER, PULL_INVALID with the §0.6 details; exit 1 with formulas 0;
    pulled_at and sources filled as §0.6 says; extra top-level keys change nothing."""
    assert_baseline(baseline)
    check_oracles("C-DASH-01", case)
    p, run = run_case(tmp_path, case)
    obj = assert_case(p, run, case)
    if case["expect_exit"] == 1:
        assert obj["formulas"] == 0 and all(f["file"] == run["resolved_pull"] for f in obj["findings"]), obj
        assert obj["pull_sha256"] == sha256(run["rec_bytes"]) == run["pin_hash"]  # V ran: the hash matched


def test_c_dash_01_every_source_and_every_key_is_checked_not_sampled(baseline, tmp_path):
    """@claim C-DASH-01 — a defect at index 5 of sources and at the last of nine values is found: no first-N."""
    assert_baseline(baseline)
    fx = fixture("C-DASH-01")["deep"]
    rec = json.loads(json.dumps(G_PULL))
    rec["sources"] = [dict(G_PULL["sources"][0]) for _ in range(fx["source_count"])]
    rec["sources"][fx["bad_source_index"]] = {"name": "late", "tool": "example-read"}  # read_only absent
    rec["values"] = dict(G_PULL["values"], **{k: 1 for k in fx["extra_keys"]})
    rec["values"][fx["bad_key"]] = "x"
    case = {"name": "deep", "pull_json": rec, "argv_extra": ["--now", G_NOW], "expect_exit": 1, "expect_formulas": 0,
            "expect_sources": [s["name"] for s in rec["sources"]],
            "expect_findings": [{"file": "pull", "line": None, "requirement": None, "code": "PULL_NOT_READONLY", "detail": f"sources[{fx['bad_source_index']}]"},
                                {"file": "pull", "line": None, "requirement": None, "code": "VALUE_NOT_NUMBER", "detail": fx["bad_key"]}]}
    p, run = run_case(tmp_path, case)
    assert_case(p, run, case)


# ---- C-DASH-02 formula lines: the closed grammar, blocks and inert lines ------------------------------------
@pytest.mark.parametrize("case", cases("C-DASH-02"), ids=case_ids)
def test_c_dash_02_formula_candidates_classified_by_the_closed_grammar(baseline, tmp_path, case):
    """@claim C-DASH-02 — FORMULA_OUTSIDE_REQUIREMENT above the first block; FORMULA_MALFORMED for **, sum(),
    a signed or doubled tolerance, an upper-case key, ==, round(x, 1.5), round(), abs(1, 2); DUPLICATE_FORMULA
    on the later lhs; ``` / ~~~ fenced and commented lines inert; decorated markers count, a marker after text
    does not; a header of the definition's own level ends its block, a deeper one does not; `R-ACME-02b`
    defines no requirement; `formulas` counts only the evaluated formulas."""
    assert_baseline(baseline)
    check_oracles("C-DASH-02", case)
    p, run = run_case(tmp_path, case)
    obj = assert_case(p, run, case)
    codes = [f["code"] for f in obj["findings"]]
    if "FORMULA_MALFORMED" in codes or "FORMULA_OUTSIDE_REQUIREMENT" in codes or "DUPLICATE_FORMULA" in codes:
        assert "MISMATCH" not in codes or case["name"] == "max_parses_then_mismatch", obj["findings"]


# ---- C-DASH-03 the pin names the record and its hash ------------------------------------------------------
@pytest.mark.parametrize("case", cases("C-DASH-03"), ids=case_ids)
def test_c_dash_03_pin_candidates_and_the_hash_gate(baseline, tmp_path, case):
    """@claim C-DASH-03 — PULL_UNPINNED / PULL_PIN_DUPLICATE / PULL_PIN_MALFORMED leave stage P unrun (pull,
    pull_sha256, pulled_at null, sources [], formulas 0); PULL_MISSING for a missing file, a directory, a
    dangling link, a FIFO, an unreadable file (detail = the resolved path); PULL_HASH_DRIFT names the pinned
    and the actual hash the test computed, and V, F, M do not run; a fenced pin never counts; `..` resolves."""
    assert_baseline(baseline)
    needs_unprivileged(case)
    p, run = run_case(tmp_path, case)
    obj = assert_case(p, run, case)
    if any(f["code"] == "PULL_HASH_DRIFT" for f in obj["findings"]):
        assert obj["pull_sha256"] == sha256(run["pull_path"].read_bytes()) != run["pin_hash"]
        assert obj["formulas"] == 0 and obj["pulled_at"] is None and obj["sources"] == []


def test_c_dash_03_drift_then_restore_gives_the_baseline_byte_for_byte(baseline, tmp_path):
    """@claim C-DASH-03 — the pinned pair is green first; one byte of the record changed under its pin:
    PULL_HASH_DRIFT with the test's two hashes, nothing evaluated, stdout unlike the green run; the byte
    restored: the green object again, stdout byte-identical to the run before the drift (same paths, so the
    whole output compares, not only the findings)."""
    assert_baseline(baseline)
    case = case_named("C-DASH-03", "hash_drift")
    assert case["repin"] is False and case["pull_json"]["values"]["app"] != G_PULL["values"]["app"], "precondition: a changed byte, the old pin"
    run = materialize(tmp_path, case)
    drifted_bytes = run["rec_bytes"]
    assert len(drifted_bytes) == len(G_PULL_BYTES) and sum(a != b for a, b in zip(drifted_bytes, G_PULL_BYTES)) == 1, "precondition: exactly one byte differs"
    run["pull_path"].write_bytes(G_PULL_BYTES)  # the record its pin names: green
    run["rec_bytes"] = G_PULL_BYTES
    first = run_checked(tmp_path, run["argv"], run["cwd"])
    assert_case(first, run, dict(BASELINE_CASE))
    run["pull_path"].write_bytes(drifted_bytes)  # one byte changed under the pin
    run["rec_bytes"] = drifted_bytes
    drifted = run_checked(tmp_path, run["argv"], run["cwd"])
    obj = assert_case(drifted, run, case)
    assert obj["findings"][0]["detail"] == f"pinned {run['pin_hash']} actual {sha256(drifted_bytes)}"
    assert drifted.stdout != first.stdout
    run["pull_path"].write_bytes(G_PULL_BYTES)  # the byte restored
    run["rec_bytes"] = G_PULL_BYTES
    restored = run_checked(tmp_path, run["argv"], run["cwd"])
    assert_case(restored, run, dict(BASELINE_CASE))
    assert restored.stdout == first.stdout and restored.returncode == first.returncode == 0, (restored.stdout[:300], first.stdout[:300])


def test_c_dash_03_drift_output_identical_from_two_cwds(baseline, tmp_path):
    """@claim C-DASH-03 — the drift case run from an unrelated directory and from the spec's own directory
    prints byte-identical stdout: resolution is relative to the spec, never to the cwd."""
    assert_baseline(baseline)
    case = case_named("C-DASH-03", "hash_drift")
    run = materialize(tmp_path, case)
    elsewhere = tmp_path / "elsewhere"
    elsewhere.mkdir()
    a = run_checked(tmp_path, run["argv"], elsewhere)
    b = run_checked(tmp_path, run["argv"], run["docs"])
    assert_case(a, run, case)
    assert a.stdout == b.stdout and a.returncode == b.returncode == 1


def test_c_dash_03_pull_flag_is_refused(baseline, tmp_path):
    """@claim C-DASH-03 — `--pull other.json` on the checker's command line: exit 2, usage on stderr, empty
    stdout (the record comes from the spec alone); the plain run on the same files is green."""
    assert_baseline(baseline)
    assert os.path.isfile(SCRIPT), f"{SCRIPT} missing: exit 2 with empty stdout would come from the interpreter, not the parser"
    run = materialize(tmp_path, BASELINE_CASE)
    (run["docs"] / "other.json").write_bytes(G_PULL_BYTES)
    assert_case(run_checked(tmp_path, run["argv"], run["cwd"]), run, BASELINE_CASE)
    for extra in fixture("C-DASH-03")["refused_argv"]:
        argv = [run["spec_arg"] if a == "SPEC" else a for a in extra]
        assert_refused(run_checked(tmp_path, argv, run["cwd"]))


# ---- C-DASH-04 age from pulled_at against a stated or system now ------------------------------------------
@pytest.mark.parametrize("case", cases("C-DASH-04"), ids=case_ids)
def test_c_dash_04_freshness_boundaries_and_time_formats(baseline, tmp_path, case):
    """@claim C-DASH-04 — PULL_STALE with the exact repr of the age the test computed; 24.0 h passes, 24 h + 1 s
    fails; --max-age 0 and 0.5 honoured; one second before pulled_at is `future`; no offset / a word / a space
    separator are PULL_TIME_INVALID; a numeric pulled_at is PULL_INVALID with no F finding; +05:30 equals Z;
    max_age / now fields inside the record change nothing."""
    assert_baseline(baseline)
    check_oracles("C-DASH-04", case)
    p, run = run_case(tmp_path, case)
    obj = assert_case(p, run, case)
    if any(f["code"] in ("PULL_STALE", "PULL_TIME_INVALID") for f in obj["findings"]):
        assert obj["formulas"] == 2, obj  # F and M both ran: freshness is never skipped because the numbers match


def test_c_dash_04_bad_max_age_or_now_without_offset_is_refused(baseline, tmp_path):
    """@claim C-DASH-04 — --max-age -1 / abc / nan / inf and --now without a UTC offset: exit 2, usage on
    stderr, empty stdout; the same files with --max-age 24 are green."""
    assert_baseline(baseline)
    assert os.path.isfile(SCRIPT), f"{SCRIPT} missing: a refusal 'exits 2' only because the interpreter cannot open the file"
    fx = fixture("C-DASH-04")
    run = materialize(tmp_path, BASELINE_CASE)
    good = run_checked(tmp_path, ["--spec", run["spec_arg"], "--max-age", "24", "--now", G_NOW], run["cwd"])
    assert_case(good, run, BASELINE_CASE)
    for extra in fx["refused_argv"]:
        argv = [run["spec_arg"] if a == "SPEC" else a for a in extra]
        assert_refused(run_checked(tmp_path, argv, run["cwd"]))


def test_c_dash_04_system_clock_default_and_default_max_age(baseline, tmp_path):
    """@claim C-DASH-04 — no --now: a record from 2001 is PULL_STALE against max_age_hours=24.0 with an age
    above 200000 (range only: the system clock is not an oracle); a record from 2999 is `future`."""
    assert_baseline(baseline)
    fx = fixture("C-DASH-04")["system_clock"]
    for sub in fx["cases"]:
        (tmp_path / sub["name"]).mkdir()
        case = {"name": sub["name"], "pull_json": dict(G_PULL, pulled_at=sub["pulled_at"]), "argv_extra": [],
                "expect_exit": 1, "expect_formulas": 2, "expect_pulled_at": sub["pulled_at"],
                "expect_findings": [{"file": "pull", "line": None, "requirement": None, "code": sub["code"], "detail": "<any>"}]}
        p, run = run_case(tmp_path / sub["name"], case)
        obj = assert_case(p, run, case)
        detail = obj["findings"][0]["detail"]
        if sub["code"] == "PULL_STALE":
            m = re.fullmatch(r"age_hours=(\S+) max_age_hours=24\.0", detail)
            assert m and float(m.group(1)) > sub["age_above"], detail
            assert float(m.group(1)) < age_hours(sub["pulled_at"], datetime.now().astimezone().isoformat()) + 1.0, detail
        else:
            assert detail == "future", detail


# ---- C-DASH-05 IEEE double evaluation and exact comparison -------------------------------------------------
@pytest.mark.parametrize("case", cases("C-DASH-05"), ids=case_ids)
def test_c_dash_05_evaluation_and_comparison_as_stated(baseline, tmp_path, case):
    """@claim C-DASH-05 — ± 0.5 fails for difference 1.0 (five-part detail with the test's reprs); / 0 is
    FORMULA_ERROR zero_division; 1e200 * 1e200 and 1e400 are overflow; an absent key is UNKNOWN_KEY (lhs
    first); exact uses isclose(rel_tol=1e-9), never == (100 * 4.1 / 10 passes); relative tolerance is taken
    against abs(lhs) (5 % of 0 passes only 0; 43.1 fails and 39.0 passes against 41; lhs -41 passes -40);
    round is half to even; two wrong formulas give two findings in line order."""
    assert_baseline(baseline)
    check_oracles("C-DASH-05", case)
    p, run = run_case(tmp_path, case)
    obj = assert_case(p, run, case)
    if case["expect_exit"] == 1:
        assert obj["formulas"] == case["expect_formulas"] >= 1, obj  # a finding on one formula never skips another


# ---- C-DASH-06 exit says what happened ---------------------------------------------------------------------
@pytest.mark.parametrize("case", cases("C-DASH-06"), ids=case_ids)
def test_c_dash_06_exit_codes_follow_the_rule(baseline, tmp_path, case):
    """@claim C-DASH-06 — no_formulas and zero_requirements (in that order of checks) exit 2 with the three-key
    object; a missing / directory / unreadable / NUL-holding spec exits 2 with its token; a stale record with
    two matching formulas exits 1; a lone malformed or outside candidate exits 1 with formulas 0, never 2."""
    assert_baseline(baseline)
    needs_unprivileged(case)
    check_oracles("C-DASH-06", case)
    p, run = run_case(tmp_path, case)
    obj = assert_case(p, run, case)
    if case["expect_exit"] == 2:
        assert p.stdout.decode("utf-8", "replace").count("{") == 1, p.stdout[:300]
        assert '"findings"' not in p.stdout.decode("utf-8", "replace")


def test_c_dash_06_refused_command_lines_print_no_json(baseline, tmp_path):
    """@claim C-DASH-06 — --max-age -1, --bogus, -h, no --spec, --spec twice: exit 2, stdout b"", usage on
    stderr; the accepted shape on the same files is green first."""
    assert_baseline(baseline)
    assert os.path.isfile(SCRIPT), f"{SCRIPT} missing: exit 2 with empty stdout would come from the interpreter, not the parser"
    fx = fixture("C-DASH-06")
    run = materialize(tmp_path, BASELINE_CASE)
    assert_case(run_checked(tmp_path, run["argv"], run["cwd"]), run, BASELINE_CASE)
    for extra in fx["refused_argv"]:
        argv = [run["spec_arg"] if a == "SPEC" else a for a in extra]
        assert_refused(run_checked(tmp_path, argv, run["cwd"]))


def test_c_dash_06_environment_and_config_files_change_nothing(baseline, tmp_path):
    """@claim C-DASH-06 — a sweep of plausible environment names plus dashboard_match.toml / .json /
    .dashboard-match.toml beside the spec, beside the script and in the cwd: stdout byte-identical to the clean
    run, on the baseline and on the stale case. Each clean run sees no sidecar (the planted files are removed
    after each noisy run, so the stale case's clean run is clean too)."""
    assert_baseline(baseline)
    fx = fixture("C-DASH-06")
    copy = tmp_path / "s" / "dashboard_match.py"
    copy.parent.mkdir()
    shutil.copyfile(SCRIPT, copy)
    for name, case in (("clean", BASELINE_CASE), ("stale", case_named("C-DASH-06", "stale_but_matching"))):
        (tmp_path / name).mkdir()
        run = materialize(tmp_path / name, case)
        planted = [d / fn for d in (run["docs"], copy.parent, run["cwd"]) for fn in fx["sidecars"]]
        assert not any(p.exists() for p in planted), "precondition: the clean run sees no sidecar"
        clean = run_checked(tmp_path, run["argv"], run["cwd"], script=str(copy))
        assert_case(clean, run, case)
        for p in planted:
            p.write_text(fx["sidecars"][p.name], encoding="utf-8")
        env = {**BASE_ENV, **fx["env"]}
        noisy = run_checked(tmp_path, run["argv"], run["cwd"], env=env, script=str(copy))
        assert noisy.stdout == clean.stdout and noisy.returncode == clean.returncode, (noisy.stdout[:300], clean.stdout[:300])
        for p in planted:
            p.unlink()


def test_c_dash_06_cross_check_ok_exit_findings_formulas(baseline, tmp_path):
    """@claim C-DASH-06 — ok == (exit == 0); exit 0 ⇒ findings [] and formulas ≥ 1; exit 1 ⇒ findings ≠ []:
    asserted by parse() on every run, and here on three live runs (green, red, exit 2) plus every fixture
    expectation of every C-DASH file (a fixture demanding a contradiction would be the defect)."""
    assert_baseline(baseline)
    for cid in [f"C-DASH-{n:02d}" for n in range(1, 13)]:
        for c in cases(cid):
            if c.get("script", "dashboard_match.py") != "dashboard_match.py":
                continue
            if c["expect_exit"] == 0:
                assert c.get("expect_findings", []) == [] and c["expect_formulas"] >= 1, (cid, c["name"])
            elif c["expect_exit"] == 1:
                assert c["expect_findings"], (cid, c["name"])
            else:
                assert c["expect_exit"] == 2 and c["expect_error_prefix"], (cid, c["name"])
    for name, case in (("green", BASELINE_CASE), ("red", case_named("C-DASH-06", "stale_but_matching")), ("two", case_named("C-DASH-06", "no_formulas"))):
        (tmp_path / name).mkdir()
        p, run = run_case(tmp_path / name, case)
        obj = assert_case(p, run, case)
        assert obj["exit"] == case["expect_exit"] == p.returncode and obj["ok"] is (p.returncode == 0)


# ---- C-DASH-07 the JSON names the bytes it judged; anchors and order --------------------------------------
@pytest.mark.parametrize("case", cases("C-DASH-07"), ids=case_ids)
def test_c_dash_07_anchors_order_and_hashes(baseline, tmp_path, case):
    """@claim C-DASH-07 — spec_sha256 is the hash of the raw bytes (CRLF plus a \\xff byte still parses and
    exits 0); MISMATCH line 9 before MISMATCH line 14 before PULL_STALE (file rank 1); line before code
    (MISMATCH line 9 before FORMULA_MALFORMED line 14); file rank before code (UNKNOWN_KEY before PULL_STALE);
    same-null-line record findings sorted by code; an outside candidate carries requirement null, a block
    MISMATCH its id; a repeated requirement id is listed once."""
    assert_baseline(baseline)
    check_oracles("C-DASH-07", case)
    p, run = run_case(tmp_path, case)
    obj = assert_case(p, run, case)
    assert obj["spec_sha256"] == sha256(run["spec_path"].read_bytes())
    exp = [expected_finding(e, run) for e in case.get("expect_findings", [])]
    assert obj["findings"] == exp  # the hand-written order, not only sorted()
    for f in obj["findings"]:
        if f["file"] == run["resolved_pull"]:
            assert f["line"] is None and f["requirement"] is None, f


def test_c_dash_07_stdout_is_one_object_and_one_newline(baseline):
    """@claim C-DASH-07 — json.loads of the whole stdout succeeds; exactly one \\n, at the end."""
    p = baseline["proc"]
    assert_baseline(baseline)
    assert p.stdout.count(b"\n") == 1 and p.stdout.endswith(b"\n"), p.stdout[:300]
    assert json.loads(p.stdout)["ok"] is True


def test_c_dash_07_spec_path_echoed_as_given(baseline, tmp_path):
    """@claim C-DASH-07 — an absolute --spec is echoed absolute with pull resolved beside it; ./G_spec.md from
    the spec's directory is echoed as ./G_spec.md with pull "G_pull.json"."""
    assert_baseline(baseline)
    (tmp_path / "abs").mkdir()
    p, run = run_case(tmp_path / "abs", BASELINE_CASE)
    obj = assert_case(p, run, BASELINE_CASE)
    assert os.path.isabs(obj["spec"]) and obj["spec"] == str(run["spec_path"])
    assert obj["pull"] == os.path.join(os.path.dirname(str(run["spec_path"])), "G_pull.json")
    (tmp_path / "rel").mkdir()
    p2, run2 = run_case(tmp_path / "rel", BASELINE_CASE, relative=True)
    obj2 = assert_case(p2, run2, BASELINE_CASE)
    assert obj2["spec"] == "./G_spec.md" and obj2["pull"] == "G_pull.json"
    assert obj2["spec_sha256"] == obj["spec_sha256"] and obj2["pull_sha256"] == obj["pull_sha256"]


# ---- C-DASH-08 read-only, deterministic, stdlib under -I ---------------------------------------------------
def test_c_dash_08_two_runs_identical_and_nothing_written(baseline, tmp_path):
    """@claim C-DASH-08 — the baseline run twice with G_now prints identical bytes; every path under tmp_path
    (spec, record, an empty cwd, a copy of the script in tmp_path/s/) has the same listing and hashes after."""
    assert_baseline(baseline)
    copy = tmp_path / "s" / "dashboard_match.py"
    copy.parent.mkdir()
    shutil.copyfile(SCRIPT, copy)
    run = materialize(tmp_path, BASELINE_CASE)
    before = tree(tmp_path)
    a = run_cli(run["argv"], run["cwd"], script=str(copy))
    b = run_cli(run["argv"], run["cwd"], script=str(copy))
    after = tree(tmp_path)
    assert after == before, {k: (before.get(k), after.get(k)) for k in set(before) | set(after) if before.get(k) != after.get(k)}
    assert a.stdout == b.stdout and a.returncode == b.returncode == 0, (a.stdout[:200], b.stdout[:200])
    assert_case(a, run, BASELINE_CASE)


def test_c_dash_08_drift_twice_never_repairs_the_pin(baseline, tmp_path):
    """@claim C-DASH-08 — the drift case run twice: identical stdout, line 2 of the spec and the record's bytes
    unchanged (no "helpful" re-pin, no cache file)."""
    assert_baseline(baseline)
    case = case_named("C-DASH-03", "hash_drift")
    run = materialize(tmp_path, case)
    spec_before, rec_before = run["spec_path"].read_bytes(), run["pull_path"].read_bytes()
    a = run_checked(tmp_path, run["argv"], run["cwd"])
    b = run_checked(tmp_path, run["argv"], run["cwd"])
    assert_case(a, run, case)
    assert a.stdout == b.stdout
    assert run["spec_path"].read_bytes() == spec_before and run["pull_path"].read_bytes() == rec_before
    assert run["spec_path"].read_bytes().split(b"\n")[1] == f"> pull: G_pull.json sha256:{run['pin_hash']}".encode()


def test_c_dash_08_exit_2_and_refused_runs_create_nothing(baseline, tmp_path):
    """@claim C-DASH-08 — a no_formulas run and a refused command line leave tmp_path exactly as it was."""
    assert_baseline(baseline)
    case = case_named("C-DASH-06", "no_formulas")
    run = materialize(tmp_path, case)
    assert_case(run_checked(tmp_path, run["argv"], run["cwd"]), run, case)
    assert_refused(run_checked(tmp_path, ["--spec", run["spec_arg"], "--bogus"], run["cwd"]))


def test_c_dash_08_runs_from_an_unrelated_cwd_with_path_only_env(baseline, tmp_path):
    """@claim C-DASH-08 — cwd = tmp_path/elsewhere, env = {"PATH": …} only, python -I: the baseline output."""
    assert_baseline(baseline)
    run = materialize(tmp_path, BASELINE_CASE)
    elsewhere = tmp_path / "elsewhere"
    elsewhere.mkdir()
    p = run_checked(tmp_path, run["argv"], elsewhere, env={"PATH": BASE_ENV["PATH"]})
    assert_case(p, run, BASELINE_CASE)


def test_c_dash_08_planted_sibling_module_bites_without_I_and_never_with_it(baseline, tmp_path):
    """@claim C-DASH-08 — a hashlib.py that exits 7 on import beside a copy of the script: exit 7 without -I
    (the plant is live, so the -I contract is real and this test can fail), the baseline with -I."""
    assert_baseline(baseline)
    fx = fixture("C-DASH-08")["plant"]
    copy = plant_copy(tmp_path, SCRIPT, fx["body"])
    run = materialize(tmp_path, BASELINE_CASE)
    trap = run_trap(tmp_path, run["argv"], copy.parent, str(copy))
    assert trap.returncode == fx["exit"], f"the trap did not bite: exit {trap.returncode}; stderr {trap.stderr[-300:]!r}"
    safe = run_checked(tmp_path, run["argv"], copy.parent, isolated=True, script=str(copy))
    assert_case(safe, run, BASELINE_CASE)


def test_c_dash_08_source_imports_stdlib_only_and_no_network_or_process_module():
    """@claim C-DASH-08 — every import names a sys.stdlib_module_names member; socket, http, urllib, ssl,
    subprocess, importlib absent; no process-spawning or dynamic-import name in the source."""
    fx = fixture("C-DASH-08")
    mods = imported_modules(SCRIPT)  # a missing script raises here
    assert mods and mods <= set(sys.stdlib_module_names), sorted(mods - set(sys.stdlib_module_names))
    assert mods & set(fx["banned_modules"]) == set(), sorted(mods & set(fx["banned_modules"]))
    assert names_in_source(SCRIPT, set(fx["banned_names"])) == set()


def test_c_dash_08_different_now_gives_different_stdout(baseline, tmp_path):
    """@claim C-DASH-08 — --now 23 h and 25 h after pulled_at print different stdout (T1 guard: determinism
    is not satisfied by a constant)."""
    assert_baseline(baseline)
    fx = fixture("C-DASH-08")["two_nows"]
    run = materialize(tmp_path, BASELINE_CASE)
    fresh = run_checked(tmp_path, ["--spec", run["spec_arg"], "--now", fx["fresh"]], run["cwd"])
    stale = run_checked(tmp_path, ["--spec", run["spec_arg"], "--now", fx["stale"]], run["cwd"])
    assert_case(fresh, run, BASELINE_CASE)
    stale_obj = parse(stale)
    assert stale.returncode == 1 and [f["code"] for f in stale_obj["findings"]] == ["PULL_STALE"], stale_obj
    assert fresh.stdout != stale.stdout


# ---- C-DASH-11 the ledger row the phase writes; resume trusts exact bytes only -----------------------------
def ledger_cli(repo, cwd, *args):
    return run_cli(["--repo", str(repo), "--slug", "dash", *args], cwd, script=LEDGER)


def ledger_input_hash(repo, rels):
    """ledger.py's documented hash: sha256 of 'path sha256' lines over the sorted unique inputs on disk."""
    rows = [f"{rel} {sha256_path(os.path.join(repo, rel))}" for rel in sorted(set(rels))]
    return hashlib.sha256("\n".join(rows).encode()).hexdigest()


def repo_with_pair(tmp_path, case=BASELINE_CASE):
    """A repo root holding the spec and the record (the checker's documents double as the ledger inputs)."""
    repo = tmp_path / "repo"
    repo.mkdir()
    rec = record_bytes(case)
    (repo / "G_pull.json").write_bytes(rec)
    (repo / "G_spec.md").write_bytes(to_bytes(fill_hash(apply_edits(G_SPEC_TEXT, case.get("spec_edits", [])), sha256(rec)), case))
    return repo


def test_c_dash_11_checker_writes_no_ledger(baseline, tmp_path):
    """@claim C-DASH-11 — after a baseline run with cwd = the repo root, no .truth/, ledger.jsonl or ledger.db
    exists anywhere under tmp_path, and nothing else changed."""
    assert_baseline(baseline)
    repo = repo_with_pair(tmp_path)
    before = tree(tmp_path)
    p = run_cli(["--spec", str(repo / "G_spec.md"), "--now", G_NOW], repo)
    assert tree(tmp_path) == before
    obj = parse(p)
    assert obj["exit"] == 0 and obj["formulas"] == 2
    assert not (repo / ".truth").exists()
    assert not [p for p in tree(tmp_path) if os.path.basename(p) in ("ledger.jsonl", "ledger.db") or ".truth" in p]


def test_c_dash_11_preexisting_gate_row_shape_and_hash_from_disk(tmp_path):
    """@claim C-DASH-11 (preexisting: runs ledger.py alone, GREEN today) — `gate --stage dashboard-match
    --checker dashboard_match.py --status pass --input G_spec.md --input G_pull.json --report <file>` exits 0
    and appends one row whose input_hash equals the test's hash of the two files' bytes."""
    repo = repo_with_pair(tmp_path)
    fx = fixture("C-DASH-11")
    report = tmp_path / "report.json"
    report.write_text(json.dumps(fx["report_stub"]) + "\n", encoding="utf-8")
    p = ledger_cli(repo, tmp_path, "gate", "--stage", fx["stage"], "--checker", fx["checker"], "--status", "pass",
                   "--input", "G_spec.md", "--input", "G_pull.json", "--report", str(report))
    assert p.returncode == 0, (p.returncode, p.stdout[:300], p.stderr[-300:])
    row = json.loads(p.stdout)
    digest = ledger_input_hash(repo, ["G_spec.md", "G_pull.json"])
    assert row["op"] == "gate" and row["stage"] == fx["stage"] and row["checker"] == fx["checker"]
    assert row["status"] == "pass" and row["input_hash"] == digest
    assert json.loads(row["inputs"]) == [{"path": r, "sha256": sha256_path(repo / r)} for r in sorted(["G_spec.md", "G_pull.json"])]
    lines = (repo / ".truth" / "ledger.jsonl").read_text(encoding="utf-8").splitlines()
    assert len(lines) == 1 and json.loads(lines[0])["input_hash"] == digest and json.loads(lines[0])["status"] == "pass"


def test_c_dash_11_preexisting_resume_skips_only_on_exact_bytes(tmp_path):
    """@claim C-DASH-11 (preexisting: ledger.py alone, GREEN today) — after a pass row, resume says skip true
    "latest gate passed on these inputs" (whole object); one byte of the record changed: skip false, "inputs
    changed", changed = [the record]; the byte restored: skip true again."""
    repo = repo_with_pair(tmp_path)
    fx = fixture("C-DASH-11")
    gate = ledger_cli(repo, tmp_path, "gate", "--stage", fx["stage"], "--checker", fx["checker"], "--status", "pass",
                      "--input", "G_spec.md", "--input", "G_pull.json")
    assert gate.returncode == 0
    gate_id = json.loads(gate.stdout)["id"]
    digest = ledger_input_hash(repo, ["G_spec.md", "G_pull.json"])
    r = ledger_cli(repo, tmp_path, "resume", "--stage", fx["stage"], "--input", "G_spec.md", "--input", "G_pull.json")
    assert r.returncode == 0 and json.loads(r.stdout) == {"skip": True, "reason": "latest gate passed on these inputs", "input_hash": digest, "gate_id": gate_id}
    original = (repo / "G_pull.json").read_bytes()
    (repo / "G_pull.json").write_bytes(original.replace(b'"app": 30', b'"app": 31'))
    assert (repo / "G_pull.json").read_bytes() != original, "precondition: one byte changed"
    digest2 = ledger_input_hash(repo, ["G_spec.md", "G_pull.json"])
    r2 = ledger_cli(repo, tmp_path, "resume", "--stage", fx["stage"], "--input", "G_spec.md", "--input", "G_pull.json")
    assert json.loads(r2.stdout) == {"skip": False, "reason": "inputs changed", "changed": ["G_pull.json"], "input_hash": digest2, "gate_id": gate_id}
    (repo / "G_pull.json").write_bytes(original)
    r3 = ledger_cli(repo, tmp_path, "resume", "--stage", fx["stage"], "--input", "G_spec.md", "--input", "G_pull.json")
    assert json.loads(r3.stdout)["skip"] is True and json.loads(r3.stdout)["input_hash"] == digest


def test_c_dash_11_preexisting_fail_row_blocks_resume(tmp_path):
    """@claim C-DASH-11 (preexisting: ledger.py alone, GREEN today) — `gate --status fail` exits 1; resume
    answers skip false with a reason starting `latest gate` and ending `failed`, even on identical bytes."""
    repo = repo_with_pair(tmp_path)
    fx = fixture("C-DASH-11")
    ok = ledger_cli(repo, tmp_path, "gate", "--stage", fx["stage"], "--checker", fx["checker"], "--status", "pass", "--input", "G_spec.md", "--input", "G_pull.json")
    assert ok.returncode == 0
    bad = ledger_cli(repo, tmp_path, "gate", "--stage", fx["stage"], "--checker", fx["checker"], "--status", "fail", "--input", "G_spec.md", "--input", "G_pull.json")
    assert bad.returncode == 1, (bad.returncode, bad.stdout[:200])
    fail_id = json.loads(bad.stdout)["id"]
    r = ledger_cli(repo, tmp_path, "resume", "--stage", fx["stage"], "--input", "G_spec.md", "--input", "G_pull.json")
    out = json.loads(r.stdout)
    assert out == {"skip": False, "reason": f"latest gate {fail_id} failed", "input_hash": ledger_input_hash(repo, ["G_spec.md", "G_pull.json"]), "gate_id": fail_id}
    assert out["reason"].startswith("latest gate") and out["reason"].endswith("failed")


def test_c_dash_11_preexisting_missing_input_and_no_hash_flag(tmp_path):
    """@claim C-DASH-11 (preexisting: ledger.py alone, GREEN today) — resume with a missing input: skip false,
    reason starting `input missing`, never a crash; with no row yet: `no gate yet`; `gate … --input-hash abc`:
    exit 2 with usage on stderr (the hash comes from disk only)."""
    repo = repo_with_pair(tmp_path)
    fx = fixture("C-DASH-11")
    none = ledger_cli(repo, tmp_path, "resume", "--stage", fx["stage"], "--input", "G_spec.md", "--input", "G_pull.json")
    assert none.returncode == 0 and json.loads(none.stdout) == {"skip": False, "reason": "no gate yet", "input_hash": ledger_input_hash(repo, ["G_spec.md", "G_pull.json"])}
    missing = ledger_cli(repo, tmp_path, "resume", "--stage", fx["stage"], "--input", "G_spec.md", "--input", "missing.json")
    out = json.loads(missing.stdout)
    assert missing.returncode == 0 and out["skip"] is False and out["reason"].startswith("input missing") and out["input_hash"] is None
    refused = ledger_cli(repo, tmp_path, "gate", "--stage", fx["stage"], "--checker", fx["checker"], "--status", "pass",
                         "--input", "G_spec.md", "--input-hash", "abc")
    assert refused.returncode == 2 and refused.stdout == b"" and b"usage" in refused.stderr.lower(), (refused.returncode, refused.stdout[:200])
    assert not (repo / ".truth" / "ledger.jsonl").exists() or (repo / ".truth" / "ledger.jsonl").read_text() == ""


def test_c_dash_11_end_to_end_status_follows_the_checker_exit(baseline, tmp_path):
    """@claim C-DASH-11 — the checker on a stale record exits 1; the test derives --status fail from that exit;
    the gate row exits 1 and resume answers skip false (a red box is never skipped). The green path: exit 0 →
    pass → resume skips. RED today through the checker."""
    assert_baseline(baseline)
    fx = fixture("C-DASH-11")
    for name, now, want_exit in (("stale", fx["stale_now"], 1), ("fresh", G_NOW, 0)):
        root = tmp_path / name
        root.mkdir()
        repo = repo_with_pair(root)
        p = run_checked(root, ["--spec", str(repo / "G_spec.md"), "--now", now], repo)
        obj = parse(p)
        assert obj["exit"] == want_exit, obj
        status = "pass" if p.returncode == 0 else "fail"
        report = root / "report.json"
        report.write_bytes(p.stdout)
        g = ledger_cli(repo, root, "gate", "--stage", fx["stage"], "--checker", fx["checker"], "--status", status,
                       "--input", "G_spec.md", "--input", "G_pull.json", "--report", str(report))
        assert g.returncode == (0 if status == "pass" else 1), (g.returncode, g.stdout[:200])
        r = json.loads(ledger_cli(repo, root, "resume", "--stage", fx["stage"], "--input", "G_spec.md", "--input", "G_pull.json").stdout)
        assert r["skip"] is (status == "pass"), r
        assert r["input_hash"] == ledger_input_hash(repo, ["G_spec.md", "G_pull.json"])


# ---- C-DASH-12 fail closed; scope from the documents alone -------------------------------------------------
def test_c_dash_12_internal_error_exits_2_with_one_object(baseline, tmp_path):
    """@claim C-DASH-12 — a planted hashlib.py whose sha256() raises RuntimeError("planted"), imported because the
    copy runs WITHOUT -I: exit 2, stdout one object {"ok": false, "exit": 2, "error": "internal_error:
    RuntimeError"}, no traceback-only exit; the same copy with -I gives the baseline."""
    assert_baseline(baseline)
    fx = fixture("C-DASH-12")["plant"]
    copy = plant_copy(tmp_path, SCRIPT, fx["body"])
    run = materialize(tmp_path, BASELINE_CASE)
    trap = run_trap(tmp_path, run["argv"], copy.parent, str(copy))
    obj = parse(trap)
    assert trap.returncode == 2 and obj == {"ok": False, "exit": 2, "error": fx["error"]}, (obj, trap.stderr[-300:])
    safe = run_checked(tmp_path, run["argv"], copy.parent, isolated=True, script=str(copy))
    assert_case(safe, run, BASELINE_CASE)


@pytest.mark.parametrize("name", ["hash_drift", "stale_but_matching"])
def test_c_dash_12_environment_cannot_redirect_the_record_or_loosen_age(baseline, tmp_path, name):
    """@claim C-DASH-12 — DASH_PULL, TRUTH_LOOP_PULL, PULL_RECORD, DASH_MAX_AGE, DASHBOARD_MATCH_TOLERANCE
    pointing at a second valid record and a huge max age: stdout identical to the no-env run on the drift case
    and on the stale case."""
    assert_baseline(baseline)
    fx = fixture("C-DASH-12")
    case = case_named("C-DASH-03", name) if name == "hash_drift" else case_named("C-DASH-06", name)
    run = materialize(tmp_path, case)
    other = run["docs"] / "other.json"
    other.write_bytes((json.dumps(dict(G_PULL, pulled_at=fx["other_pulled_at"])) + "\n").encode("utf-8"))
    clean = run_checked(tmp_path, run["argv"], run["cwd"])
    assert_case(clean, run, case)
    env = {**BASE_ENV, **{k: (str(other) if v == "OTHER" else v) for k, v in fx["env"].items()}}
    noisy = run_checked(tmp_path, run["argv"], run["cwd"], env=env)
    assert noisy.stdout == clean.stdout and noisy.returncode == clean.returncode == 1


def test_c_dash_12_sidecar_files_change_nothing(baseline, tmp_path):
    """@claim C-DASH-12 — G_spec.md.pull, dashboard_match.json and .dashboard-match.toml (max_age = 9999, a
    second record) beside the spec, beside the script copy and in the cwd: the stale record stays PULL_STALE,
    stdout identical to the clean run."""
    assert_baseline(baseline)
    fx = fixture("C-DASH-12")
    copy = tmp_path / "s" / "dashboard_match.py"
    copy.parent.mkdir()
    shutil.copyfile(SCRIPT, copy)
    case = case_named("C-DASH-06", "stale_but_matching")
    run = materialize(tmp_path, case)
    other = run["docs"] / "other.json"
    other.write_bytes((json.dumps(dict(G_PULL, pulled_at=fx["other_pulled_at"])) + "\n").encode("utf-8"))
    clean = run_checked(tmp_path, run["argv"], run["cwd"], script=str(copy))
    assert_case(clean, run, case)
    for d in (run["docs"], copy.parent, run["cwd"]):
        for fn, text in fx["sidecars"].items():
            (d / fn).write_text(text.replace("OTHER", str(other)), encoding="utf-8")
    noisy = run_checked(tmp_path, run["argv"], run["cwd"], script=str(copy))
    assert noisy.stdout == clean.stdout and [f["code"] for f in parse(noisy)["findings"]] == ["PULL_STALE"]


def test_c_dash_12_extra_positional_argument_is_refused(baseline, tmp_path):
    """@claim C-DASH-12 — `--spec G_spec.md other.json`: exit 2, usage on stderr, empty stdout."""
    assert_baseline(baseline)
    assert os.path.isfile(SCRIPT), f"{SCRIPT} missing: exit 2 with empty stdout would come from the interpreter, not the parser"
    run = materialize(tmp_path, BASELINE_CASE)
    (run["docs"] / "other.json").write_bytes(G_PULL_BYTES)
    assert_case(run_checked(tmp_path, run["argv"], run["cwd"]), run, BASELINE_CASE)
    assert_refused(run_checked(tmp_path, ["--spec", run["spec_arg"], str(run["docs"] / "other.json"), "--now", G_NOW], run["cwd"]))


@pytest.mark.parametrize("script", [SCRIPT, WRITER], ids=["dashboard_match", "pin_pull"])
def test_c_dash_12_sources_never_read_environment_or_config(script):
    """@claim C-DASH-12 — the ast of both scripts holds no environ / environb / getenv / putenv name and imports
    neither tomllib nor configparser; every import is stdlib."""
    fx = fixture("C-DASH-12")
    assert names_in_source(script, set(fx["forbidden_names"])) == set()
    mods = imported_modules(script)
    assert mods & set(fx["forbidden_modules"]) == set(), sorted(mods & set(fx["forbidden_modules"]))
    assert mods and mods <= set(sys.stdlib_module_names), sorted(mods - set(sys.stdlib_module_names))


# ---- variants: every C-DASH-01 … 07 case under random keys, area and line offset ----------------------------
@pytest.mark.parametrize("cid,case", VARIANT_CASES, ids=[f"{cid[-2:]}-{c['name']}" for cid, c in VARIANT_CASES])
def test_c_dash_01_to_07_hold_for_any_keys_area_and_line_offset(baseline, tmp_path, cid, case):
    """@claim C-DASH-01, C-DASH-02, C-DASH-03, C-DASH-04, C-DASH-05, C-DASH-06, C-DASH-07 (variant) — each
    case with random value keys, a random area id and 1-3 blank lines above the title gives the same verdict
    with every expected line moved by the shift. A checker that pattern-matches the fixture text fails here.
    The seed prints on failure; DASH_MATCH_TEST_SEED=<seed> replays it."""
    assert_baseline(baseline)
    needs_unprivileged(case)
    rng = random.Random(f"{VARIANT_SEED}:{cid}:{case['name']}")
    v, info = variant_of(json.loads(json.dumps(case)), rng)
    print(f"variant: DASH_MATCH_TEST_SEED={VARIANT_SEED} {info}")
    assert "ACME" not in json.dumps(v, ensure_ascii=False) and "active" not in v["spec_text"], "precondition: the variant renamed the fixture"
    p, run = run_case(tmp_path, v)
    assert_case(p, run, v)


# ---- round 2 (tightening): the claim sentences added for the mutants the locked tests let live --------------
# plain Python behind the MISMATCH details of C-DASH-07 m (check_oracles reads this dict when a test runs)
MISMATCH_ORACLE[("C-DASH-07", "exotic_separators_keep_one_line")] = [("active", 41.0, 100 * 0.5, "exact"),
                                                                    ("sessions_30d", 100.0, 60.0 + 30.0, "exact")]
# claims §0.1: each of these sits inside a line; only `\n` ends one (str.splitlines() would split on every one)
NOT_LINE_ENDS = "\u2028\u2029\u0085\x0b\x0c\x1c\x1d\x1e\r"
OFFSET_PROBE = "import datetime; print(datetime.datetime.now().astimezone().utcoffset().total_seconds() / 3600)"


def test_c_dash_04_default_now_is_a_true_utc_instant_under_any_process_time_zone(baseline, tmp_path):
    """@claim C-DASH-04 — C-DASH-04 n (§0.6): no --now; TZ=Pacific/Kiritimati (+14:00) and TZ=America/Chicago
    (-06:00, -05:00 in summer) in the checker's environment, each zone first proven known to this machine: a
    record pulled 23.5 h before the test's own datetime.now(timezone.utc) is fresh (exit 0, no finding) and one
    pulled 24.5 h before is PULL_STALE against max_age_hours=24.0, under either zone, the reported age between
    the ages the test computed from its own clock before and after the run. A checker whose default now is the
    local wall time stamped UTC reads the fresh record stale 14 h east of Greenwich and the stale record fresh
    6 h west of it."""
    from datetime import timedelta, timezone
    assert_baseline(baseline)
    fx = fixture("C-DASH-04")["true_utc_default"]
    for zone in fx["zones"]:
        env = dict(BASE_ENV, TZ=zone["tz"])
        probe = subprocess.run([sys.executable, "-I", "-c", OFFSET_PROBE], env=env, capture_output=True, text=True, timeout=TIMEOUT)
        assert probe.returncode == 0 and float(probe.stdout) in zone["offsets_hours"], \
            f"precondition: {zone['tz']} is not a zone this machine knows (offset {probe.stdout!r}); an unknown TZ falls back to UTC and would prove nothing"
        for sub in fx["cases"]:
            root = tmp_path / zone["slug"] / sub["name"]
            root.mkdir(parents=True)
            stale = sub["verdict"] == "stale"
            t0 = datetime.now(timezone.utc).replace(microsecond=0)  # floored, so the true age never falls below lo
            pulled = t0 - timedelta(hours=sub["hours_before_now"])
            iso = pulled.strftime("%Y-%m-%dT%H:%M:%SZ")
            case = {"name": sub["name"], "pull_json": dict(G_PULL, pulled_at=iso), "argv_extra": [],
                    "expect_exit": 1 if stale else 0, "expect_formulas": 2, "expect_pulled_at": iso,
                    "expect_findings": [{"file": "pull", "line": None, "requirement": None, "code": "PULL_STALE", "detail": "<any>"}] if stale else []}
            p, run = run_case(root, case, env=env)
            t1 = datetime.now(timezone.utc)
            lo, hi = (t0 - pulled).total_seconds() / 3600.0, (t1 - pulled).total_seconds() / 3600.0
            assert (lo > 24.0) if stale else (hi < 24.0), (zone["tz"], sub["name"], lo, hi)  # one verdict held for the whole run
            obj = assert_case(p, run, case)
            if stale:
                m = re.fullmatch(r"age_hours=(\S+) max_age_hours=24\.0", obj["findings"][0]["detail"])
                assert m and lo <= float(m.group(1)) <= hi, (zone["tz"], obj["findings"][0]["detail"], lo, hi)


def test_c_dash_07_only_a_newline_ends_a_line_so_anchors_never_shift(baseline, tmp_path):
    """@claim C-DASH-07 — C-DASH-07 m (§0.1): U+2028, U+2029, U+0085 and \\x0b inside line 8, \\x0c, \\x1c, \\x1d,
    \\x1e and a lone \\r inside line 13, both formulas wrong → findings exactly [MISMATCH line 9 R-ACME-01,
    MISMATCH line 14 R-ACME-02] with the test's own details in hand-written order, formulas 2, exit 1,
    spec_sha256 of the raw bytes. Precondition asserted first: str.splitlines() of the decoded spec puts the
    two formulas at lines 13 and 23 while split("\\n") puts them at 9 and 14, so a checker that splits with
    splitlines() reports shifted anchors and fails here."""
    assert_baseline(baseline)
    case = case_named("C-DASH-07", "exotic_separators_keep_one_line")
    check_oracles("C-DASH-07", case)
    run = materialize(tmp_path, case)
    text = run["spec_bytes"].decode("utf-8")  # strict: every separator in the case is valid UTF-8 (U+0085 is C2 85)
    assert all(ch in text for ch in NOT_LINE_ENDS), "fixture precondition: every separator of §0.1 is present"
    assert [i + 1 for i, ln in enumerate(text.split("\n")) if ln.startswith("Formula:")] == [9, 14]
    assert [i + 1 for i, ln in enumerate(text.splitlines()) if ln.startswith("Formula:")] == [13, 23], "fixture precondition: splitlines() would shift both anchors"
    p = run_checked(tmp_path, run["argv"], run["cwd"])
    obj = assert_case(p, run, case)
    exp = [expected_finding(e, run) for e in case["expect_findings"]]
    assert obj["findings"] == exp and [f["line"] for f in obj["findings"]] == [9, 14], obj["findings"]
    assert obj["formulas"] == 2 and obj["spec_sha256"] == sha256(run["spec_path"].read_bytes()), obj


# ---- round 2, tests step: evidence of a second shape for the three mutants the locked tests let live ----------
# claims §0.1, written as escapes so each character is visible: the nine that sit inside a line (only `\n` ends one)
SEPARATORS = "\u2028\u2029\u0085\x0b\x0c\x1c\x1d\x1e\r"
# the single-separator cases of C-DASH-07 m (one character each; the fixture names it under `separator`)
SEPARATOR_CASES = [c for c in cases("C-DASH-07") if "separator" in c]
for _case in SEPARATOR_CASES:  # plain Python behind their one MISMATCH detail (check_oracles reads this dict)
    MISMATCH_ORACLE[("C-DASH-07", _case["name"])] = [("active", 41.0, 100 * 0.5, "exact")]
ZONE_PROBE = "import time; print(time.strftime('%z'))"  # the C library's offset under TZ, e.g. +1400 (not datetime's)


def zone_offset_hours(tz):
    """The offset a fresh `python3 -I` sees under TZ=<tz>, read from the C library's %z (a different probe from
    the datetime one above): a zone this machine knows reports the fixture's offset; an unknown one reads +0000."""
    probe = subprocess.run([sys.executable, "-I", "-c", ZONE_PROBE], env=dict(BASE_ENV, TZ=tz), capture_output=True, text=True, timeout=TIMEOUT)
    s = probe.stdout.strip()
    assert probe.returncode == 0 and re.fullmatch(r"[+-]\d{4}", s), (tz, probe.returncode, s, probe.stderr[-200:])
    return (1 if s[0] == "+" else -1) * (int(s[1:3]) + int(s[3:5]) / 60.0)


def test_c_dash_04_default_now_agrees_with_an_explicit_utc_now_under_every_zone(baseline, tmp_path):
    """@claim C-DASH-04 — C-DASH-04 n (§0.6), a second shape: every distance of the fixture's true_utc_default
    sub-list (23.5 h, 24.5 h, 20 h, 27 h before the test's own t0 = datetime.now(timezone.utc), floored to the
    second) is judged three ways. (1) `--now t0`, no TZ: age exactly the distance, the PULL_STALE detail equal
    to the test's own datetime arithmetic (check_oracles). (2) `--now t0` under TZ=Pacific/Kiritimati (+14:00)
    and TZ=America/Chicago (-06:00 / -05:00), each zone first proven known through the C library's %z: stdout
    byte-identical to (1), so TZ never enters once now is given. (3) no --now under each zone: the verdict of
    (1), a reported age between the distance and the distance plus the time the run took, and the two zones'
    ages within that elapsed time of each other (one instant, read twice). A default now of
    datetime.now().replace(tzinfo=timezone.utc) adds the zone's offset to the age: 14 h east the 20 h and the
    23.5 h records read stale (exit 1 for an expected 0), 6 h west the 24.5 h and the 27 h records read fresh,
    and every stale age it does report lands outside its bounds."""
    from datetime import timedelta, timezone
    assert_baseline(baseline)
    fx = fixture("C-DASH-04")["true_utc_default"]
    offsets = [o for z in fx["zones"] for o in z["offsets_hours"]]
    assert any(o >= 1 for o in offsets) and any(o <= -1 for o in offsets), "fixture precondition: a zone east and a zone west of Greenwich"
    for zone in fx["zones"]:
        seen = zone_offset_hours(zone["tz"])
        assert seen in zone["offsets_hours"], f"precondition: {zone['tz']} is not a zone this machine knows (offset {seen}); an unknown TZ falls back to UTC and would prove nothing"
    assert {s["verdict"] for s in fx["cases"]} == {"fresh", "stale"} and len(fx["cases"]) >= 4, "fixture precondition: both verdicts, four distances"
    for sub in fx["cases"]:
        hours = float(sub["hours_before_now"])
        stale = sub["verdict"] == "stale"
        assert (hours > 24.0) if stale else (hours < 24.0), sub
        t0 = datetime.now(timezone.utc).replace(microsecond=0)  # floored: the true age never falls below `hours`
        pulled = t0 - timedelta(hours=hours)
        iso, now_iso = pulled.strftime("%Y-%m-%dT%H:%M:%SZ"), t0.strftime("%Y-%m-%dT%H:%M:%SZ")
        stale_finding = {"file": "pull", "line": None, "requirement": None, "code": "PULL_STALE", "detail": f"age_hours={hours!r} max_age_hours=24.0"}
        explicit = {"name": sub["name"] + "_explicit_now", "pull_json": dict(G_PULL, pulled_at=iso), "argv_extra": ["--now", now_iso],
                    "expect_exit": 1 if stale else 0, "expect_formulas": 2, "expect_pulled_at": iso,
                    "expect_findings": [stale_finding] if stale else []}
        check_oracles("C-DASH-04", explicit)  # R17: the literal detail equals the test's own datetime arithmetic
        root = tmp_path / sub["name"] / "explicit"
        root.mkdir(parents=True)
        p, run = run_case(root, explicit)
        assert_case(p, run, explicit)
        for zone in fx["zones"]:  # (2) the explicit now under either zone: the same bytes out
            q = run_checked(root, run["argv"], run["cwd"], env=dict(BASE_ENV, TZ=zone["tz"]))
            assert q.returncode == p.returncode and q.stdout == p.stdout, (zone["tz"], q.stdout, p.stdout)
        ages = {}
        for zone in fx["zones"]:  # (3) the default now under either zone
            default = dict(explicit, name=sub["name"] + "_default_now_" + zone["slug"], argv_extra=[],
                           expect_findings=[dict(stale_finding, detail="<any>")] if stale else [])
            zroot = tmp_path / sub["name"] / zone["slug"]
            zroot.mkdir()
            p, run = run_case(zroot, default, env=dict(BASE_ENV, TZ=zone["tz"]))
            elapsed = (datetime.now(timezone.utc) - t0).total_seconds() / 3600.0
            assert stale or hours + elapsed < 24.0, (hours, elapsed)  # one verdict held for the whole run
            obj = assert_case(p, run, default)
            if stale:
                m = re.fullmatch(r"age_hours=(\S+) max_age_hours=24\.0", obj["findings"][0]["detail"])
                assert m, obj["findings"]
                ages[zone["slug"]] = float(m.group(1))
                assert hours <= ages[zone["slug"]] <= hours + elapsed, (zone["tz"], ages[zone["slug"]], hours, elapsed)
        if stale:
            assert max(ages.values()) - min(ages.values()) <= elapsed, (ages, elapsed)


@pytest.mark.parametrize("case", SEPARATOR_CASES, ids=case_ids)
def test_c_dash_07_each_separator_alone_inside_line_8_leaves_the_anchor_at_9(baseline, tmp_path, case):
    """@claim C-DASH-07 — C-DASH-07 m (§0.1), one separator at a time: U+2028, U+2029, U+0085, \\x0b, \\x0c, \\x1c,
    \\x1d, \\x1e or a lone \\r inside line 8 (text follows it), line 9 → `Formula: active = sessions_30d * 0.5`
    → findings exactly [MISMATCH line 9 R-ACME-01 "lhs=active expected=41.0 actual=50.0 difference=9.0
    tolerance=exact"] (the test's own arithmetic), formulas 2, exit 1, spec_sha256 of the raw bytes, the other
    keys the baseline's. Preconditions: the nine cases cover the nine characters of §0.1 once each; the one
    character sits inside line 8 of the bytes written and nowhere else; split("\\n") puts the formulas at 9 and
    14 while str.splitlines() puts them at 10 and 15. A checker that honours any one of these as a line end
    reports the anchor at 10 and fails here, the failing case naming the character it honoured."""
    assert_baseline(baseline)
    sep = case["separator"]
    assert len(sep) == 1 and sep in SEPARATORS, repr(sep)
    assert sorted(c["separator"] for c in SEPARATOR_CASES) == sorted(SEPARATORS), "fixture precondition: each of the nine separators once"
    check_oracles("C-DASH-07", case)
    assert [(f["code"], f["line"], f["requirement"]) for f in case["expect_findings"]] == [("MISMATCH", 9, "R-ACME-01")], case["expect_findings"]
    run = materialize(tmp_path, case)
    text = run["spec_bytes"].decode("utf-8")  # strict: every separator is valid UTF-8
    lines = text.split("\n")
    assert sep in lines[7] and sep not in "".join(lines[:7] + lines[8:]), "fixture precondition: the separator sits inside line 8 only"
    assert 0 < lines[7].index(sep) < len(lines[7]) - 1, "fixture precondition: text on both sides of the separator"
    assert [i + 1 for i, ln in enumerate(lines) if ln.startswith("Formula:")] == [9, 14]
    assert [i + 1 for i, ln in enumerate(text.splitlines()) if ln.startswith("Formula:")] == [10, 15], "fixture precondition: splitlines() would shift both anchors"
    p = run_checked(tmp_path, run["argv"], run["cwd"])
    obj = assert_case(p, run, case)
    assert obj["findings"] == [expected_finding(case["expect_findings"][0], run)] and obj["findings"][0]["line"] == 9, obj["findings"]
    assert obj["findings"][0]["detail"] == mismatch_detail("active", 41.0, 100 * 0.5, "exact"), obj["findings"][0]
    assert obj["formulas"] == 2 and obj["requirement_ids"] == G_REQUIREMENT_IDS, obj
    assert obj["spec_sha256"] == sha256(run["spec_path"].read_bytes()) and sep.encode("utf-8") in run["spec_path"].read_bytes(), obj["spec_sha256"]
