"""Tests for pin_pull.py — the pin writer (truth-loop v2, build step 6).

Claims: docs/specs/dashboard-match-claims.md, C-DASH-09, C-DASH-10 and the writer half of C-DASH-12. The
helpers come from test_dashboard_match.py by explicit import (never a test function): the §0.7 documents,
the subprocess runner with its read-only oracle, the checker's parse(), the variant machinery. Known-bad
fixtures: fixtures/known-bad/C-DASH-09.json and C-DASH-10.json (cases carry `script: "pin_pull.py"`; the
round-2 sub-lists path_not_pinnable, path_whitespace_every_kind, path_whitespace_at_the_ends,
path_opens_html_comment and refusal_order hold C-DASH-09 p-t and C-DASH-10 i-j). Round 3's cases (C-DASH-09
u-w, C-DASH-10 k-m) live in test_pin_pull_scan.py beside this file, with their fixtures in
C-DASH-09.pin.json and C-DASH-10.pin.json; that file imports its helpers from this one.

Evidence floor (claims §0.8): the writer runs as `python3 -I pin_pull.py --spec S --pull R [--check]` in a
separate process with a PATH-only env, from an empty cwd. The expected bytes of S after a run come from this
file's own oracle over the bytes the test wrote (R17): the pin line is `> pull: <relpath> sha256:<hashlib of
R's bytes>`; one candidate is replaced in place keeping its terminator; zero candidates insert the line after
the first header with that header's terminator (`\\n` first for a header at EOF without one). Every write is
checked three ways: whole-bytes equality against the oracle (and against G_spec where the claims say so),
difflib over the lines (one insertion or one 1-for-1 replacement), and the checker's own verdict on the
written spec. Every refusal and every exit 2 asserts bytes_after == bytes_before; every `--check` run and the
rerun happen on a spec chmod 0o444, so a writer that opens S for writing fails. Each entry in the `cases`
lists of C-DASH-09.json and C-DASH-10.json also runs once as a variant (random value keys, random area id, 1-3
blank lines above the title) from DASH_MATCH_TEST_SEED, unless it says `variant: false`. The round-2
sub-lists have their own tests and no variant pass here (the read-back sweep draws its paths from
random.Random(f"{VARIANT_SEED}:read_back")); the round-3 variants run in test_pin_pull_scan.py.

Status today: every test here reads GREEN on pin_pull.py as it stands (written in the execute loop of build
step 6). C-DASH-09 r and s read RED in round 2 and turned GREEN when the writer took up the read-back rule.
A missing writer still turns every test RED through the missing-script trap (an interpreter error with
empty stdout fails parse_writer(); the plant test fails at the copy). The checker baseline
(test_dashboard_match.baseline) is asserted first in every test, so a writer verdict is never cross-checked
against a checker that is itself red.
"""
import difflib
import json
import os
import random
import re
import sys
from contextlib import contextmanager

import pytest

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)

from test_dashboard_match import (  # noqa: E402  explicit names only; `baseline` is re-exported as a fixture
    EXIT2_KEYS, G_NOW, G_SPEC_TEXT, HEX64, VARIANT_SEED, WRITER, assert_baseline, assert_refused, baseline,
    case_named, cases, fill_hash, fixture, materialize, needs_unprivileged, parse, plant_copy, restore_modes,
    run_checked, run_trap, sha256, variant_of)

__all__ = ["baseline"]  # the checker's session baseline, used here as a fixture

WRITER_OK_KEYS = {"ok", "exit", "spec", "pull", "sha256", "action"}
WRITER_EXIT1_KEYS = WRITER_OK_KEYS | {"reason"}
WRITER_ACTIONS = {"inserted", "replaced", "unchanged"}
WRITER_EXIT2_TOKENS = {"spec_missing", "spec_unreadable", "spec_binary", "pull_missing", "pull_unreadable", "internal_error"}
PIN_CODES = {"PULL_UNPINNED", "PULL_PIN_DUPLICATE", "PULL_PIN_MALFORMED", "PULL_MISSING", "PULL_HASH_DRIFT"}
HEADER_RE = re.compile(r"^(#{1,6})\s+(.*\S)\s*$")  # claims §0.2
PIN_CANDIDATE_RE = re.compile(r"^\s*>\s*pull\s*:")  # claims §0.5
WRITER_BASELINE_CASE = {"name": "writer_baseline", "script": "pin_pull.py", "spec_edits": [{"line": 2, "delete": True}],
                        "expect_exit": 0, "expect_action": "inserted", "expect_bytes": "G_spec",
                        "checker": {"exit": 0, "codes": []},
                        "why": "§0.7: G_spec_unpinned + G_pull must reproduce G_spec byte for byte"}


# ---- the oracle: what the claims say the bytes become -----------------------------------------------------
def g_spec_bytes(h, crlf=False, final_newline=True):
    """G_spec with <H> = h (the test's hash of the record bytes), optionally CRLF or without its last newline."""
    text = fill_hash(G_SPEC_TEXT, h)
    if not final_newline:
        text = text[:-1]
    if crlf:
        text = text.replace("\n", "\r\n")
    return text.encode("utf-8")


def pin_line_for(spec_arg, pull_arg, h):
    """(relative path, pin line bytes): relpath from the spec's directory with forward slashes (C-DASH-09)."""
    rel = os.path.relpath(pull_arg, os.path.dirname(spec_arg) or ".").replace(os.sep, "/")
    return rel, f"> pull: {rel} sha256:{h}".encode("utf-8")


def split_lines(data):
    """[(content, terminator, start, end)] split on b"\\n" only; a trailing \\r belongs to the terminator (§0.1)."""
    out, start = [], 0
    while start < len(data):
        i = data.find(b"\n", start)
        end = len(data) if i < 0 else i + 1
        raw = data[start:end]
        term = b"\r\n" if raw.endswith(b"\r\n") else b"\n" if raw.endswith(b"\n") else b""
        out.append((raw[:len(raw) - len(term)], term, start, end))
        start = end
    return out


def inert_flags(texts):
    """Claims §0.3, one flag per line: a line whose first non-space characters are ``` or ~~~ toggles fence
    state (fence lines and lines inside a fence are inert); outside a fence a line holding `<!--` with no `-->`
    after it opens comment state, which ends on the first later line holding `-->` (both lines inert)."""
    out, fence, comment = [], False, False
    for t in texts:
        if comment:
            out.append(True)
            comment = "-->" not in t
        elif t.lstrip().startswith(("```", "~~~")):
            fence = not fence
            out.append(True)
        elif fence:
            out.append(True)
        else:
            i = t.rfind("<!--")
            comment = i >= 0 and "-->" not in t[i + 4:]
            out.append(comment)
    return out


def oracle(old, pin):
    """The writer's verdict and the new bytes, from the claims alone: ("inserted" | "replaced" | "unchanged",
    new_bytes) or ("pin_duplicate" | "no_header", None). Pin candidates and headers are non-inert lines only
    (§0.2, §0.3, §0.5). Record validity is stage V's business, not this one's."""
    texts = [ln[0].decode("utf-8", "replace") for ln in split_lines(old)]
    lines = [ln for ln, dead in zip(split_lines(old), inert_flags(texts)) if not dead]
    cands = [ln for ln in lines if PIN_CANDIDATE_RE.match(ln[0].decode("utf-8", "replace"))]
    if len(cands) >= 2:
        return "pin_duplicate", None
    if len(cands) == 1:
        content, _term, a, _end = cands[0]
        if content == pin:
            return "unchanged", old
        return "replaced", old[:a] + pin + old[a + len(content):]
    heads = [ln for ln in lines if HEADER_RE.match(ln[0].decode("utf-8", "replace"))]
    if not heads:
        return "no_header", None
    _content, term, _a, end = heads[0]
    if term == b"":  # a header at EOF without a terminator: `\n` appended first (C-DASH-09 i)
        return "inserted", old + b"\n" + pin + b"\n"
    return "inserted", old[:end] + pin + term + old[end:]


def line_ops(old, new):
    """difflib opcodes over the terminator-stripped lines, equal runs dropped: the 'one line changed' check."""
    a = [ln[0] for ln in split_lines(old)]
    b = [ln[0] for ln in split_lines(new)]
    return [op for op in difflib.SequenceMatcher(None, a, b, autojunk=False).get_opcodes() if op[0] != "equal"]


def first_difference(a, b):
    n = next((i for i, (x, y) in enumerate(zip(a, b)) if x != y), min(len(a), len(b)))
    return f"first difference at byte {n}: got {a[max(0, n - 20):n + 40]!r} expected {b[max(0, n - 20):n + 40]!r}"


# ---- building and running one writer case ------------------------------------------------------------------
def materialize_writer(tmp_path, case):
    """The checker's documents plus the writer's argv (`--spec S --pull R` + argv_extra) and S's bytes before."""
    run = materialize(tmp_path, case)
    if case.get("spec_strip_final_newline"):  # C-DASH-09 h: line 20 bare
        data = run["spec_bytes"]
        data = data[:-2] if data.endswith(b"\r\n") else data[:-1] if data.endswith(b"\n") else data
        run["spec_path"].write_bytes(data)
        run["spec_bytes"] = data
    run["pull_arg"] = os.path.normpath(str(run["pull_path"]))
    run["argv"] = ["--spec", run["spec_arg"], "--pull", run["pull_arg"]] + list(case.get("argv_extra", []))
    run["before"] = run["spec_bytes"] if case.get("spec_kind", "file") in ("file", "chmod0") else None
    return run


def spec_bytes_now(run):
    """S's bytes after a run (None when S is not a regular file); a chmod-0 spec is made readable to look."""
    p = run["spec_path"]
    if not os.path.isfile(p):
        return None
    if not os.access(p, os.R_OK):
        os.chmod(p, 0o644)
    return p.read_bytes()


@contextmanager
def readonly_spec(run, on=True):
    """S at 0o444 for the duration (claims C-DASH-10: every --check run; C-DASH-09 b: the rerun); 0o644 after."""
    p = run["spec_path"]
    armed = bool(on) and os.path.isfile(p) and os.access(p, os.R_OK)
    if armed:
        os.chmod(p, 0o444)
    try:
        yield
    finally:
        if armed:
            os.chmod(p, 0o644)


def expects_write(case):
    return case["expect_exit"] == 0 and case.get("expect_action") in ("inserted", "replaced")


def run_writer_case(tmp_path, case):
    """Materialize, run the writer once (the one spec line allowed to change only when the case expects a
    write; nothing else under tmp_path may change), restore modes; return (proc, run)."""
    run = materialize_writer(tmp_path, case)
    try:
        with readonly_spec(run, case.get("chmod_spec_readonly", False)):
            p = run_checked(tmp_path, run["argv"], run["cwd"], script=WRITER,
                            allow=(run["spec_path"],) if expects_write(case) else ())
    finally:
        restore_modes(run)
    return p, run


def parse_writer(p):
    """E1 + E3 for the writer: one JSON object, one trailing newline, exit and ok cross-checked, the key sets
    of C-DASH-10 h (six / seven / three), action and reason shapes, sha256 a lower-case hex64. Empty stdout (a
    missing script, a traceback) fails here."""
    out = p.stdout.decode("utf-8", "replace")
    err = p.stderr.decode("utf-8", "replace")[-400:]
    assert out.strip(), f"empty stdout (exit {p.returncode}); stderr: {err!r}"
    obj = json.loads(out)
    assert isinstance(obj, dict), obj
    assert p.stdout.endswith(b"\n") and p.stdout.count(b"\n") == 1, p.stdout[:200]
    assert obj.get("exit") == p.returncode, (obj.get("exit"), p.returncode)
    assert obj.get("ok") is (p.returncode == 0), (obj.get("ok"), p.returncode)
    if p.returncode in (0, 1):
        assert set(obj) == (WRITER_OK_KEYS if p.returncode == 0 else WRITER_EXIT1_KEYS), sorted(obj)
        assert isinstance(obj["spec"], str) and isinstance(obj["pull"], str), (obj["spec"], obj["pull"])
        assert isinstance(obj["sha256"], str) and HEX64.match(obj["sha256"]), obj["sha256"]
        if p.returncode == 0:
            assert obj["action"] in WRITER_ACTIONS, obj["action"]
        else:
            assert obj["action"] == "none", obj["action"]
            assert isinstance(obj["reason"], str) and obj["reason"], obj
            assert '"ok": true' not in out
    elif p.returncode == 2:
        assert set(obj) == EXIT2_KEYS, sorted(obj)
        assert isinstance(obj["error"], str) and ": " in obj["error"], obj
        assert obj["error"].split(":", 1)[0] in WRITER_EXIT2_TOKENS, obj["error"]
        assert not re.search(r'"ok"\s*:\s*true', out)
    else:
        pytest.fail(f"exit code {p.returncode} is outside {{0, 1, 2}}: stdout {out[:300]!r} stderr {err!r}")
    return obj


def assert_writer_case(tmp_path, p, run, case, named=True):
    """The whole expectation of one writer case: exit, the six/seven/three keys, spec and pull echoed as given,
    sha256 = the test's hash of R's bytes, action, reason; S's bytes against the oracle (and the named bytes
    G_spec / G_spec_crlf / … when `named`); difflib one line; the refusal under --check too (`also_check`);
    the checker's verdict on S afterwards (`checker`)."""
    obj = parse_writer(p)
    assert p.returncode == case["expect_exit"], (p.returncode, case["expect_exit"], obj, p.stderr[-300:])
    after = spec_bytes_now(run)
    if p.returncode == 2:
        token = obj["error"].split(":", 1)[0].strip()
        assert token == case["expect_error_prefix"], (token, case["expect_error_prefix"], obj["error"])
        assert after == run["before"], "an exit-2 run changed the spec"
        return obj
    h = sha256(run["rec_bytes"])
    assert obj["spec"] == run["spec_arg"] and obj["pull"] == run["pull_arg"], (obj["spec"], obj["pull"], run["spec_arg"], run["pull_arg"])
    assert obj["sha256"] == h, (obj["sha256"], h)
    assert obj["action"] == case["expect_action"], (obj["action"], case["expect_action"], obj)
    rel, pin = pin_line_for(run["spec_arg"], run["pull_arg"], h)
    if case.get("expect_pin_path"):
        assert rel == case["expect_pin_path"], (rel, case["expect_pin_path"])
    verdict, new = oracle(run["before"], pin)
    if p.returncode == 1:
        reason = obj["reason"]
        if "expect_reason" in case:
            assert reason == case["expect_reason"], (reason, case["expect_reason"])
        if "expect_reason_prefix" in case:
            assert reason.startswith(case["expect_reason_prefix"]), (reason, case["expect_reason_prefix"])
        assert after == run["before"], "a refusal changed the spec: " + first_difference(after or b"", run["before"] or b"")
        if reason == "pin_duplicate":
            assert verdict == "pin_duplicate", verdict
        elif reason == "no_header":
            assert verdict == "no_header", verdict
        elif reason == "not_pinned":
            assert verdict == "inserted", verdict  # --check: the plain run would have inserted
        elif reason == "pin_drift":
            assert verdict == "replaced", verdict  # --check: the plain run would have replaced
        elif not reason.startswith("record_invalid:"):
            pytest.fail(f"a reason outside the claims: {reason!r}")
    else:
        assert verdict == obj["action"], (verdict, obj["action"])
        assert after == new, first_difference(after, new)
        if obj["action"] == "unchanged":
            assert after == run["before"]
        else:
            ops = line_ops(run["before"], after)
            if obj["action"] == "inserted":
                assert len(ops) == 1 and ops[0][0] == "insert" and ops[0][4] - ops[0][3] == 1, ops
            else:
                assert len(ops) == 1 and ops[0][0] == "replace" and ops[0][2] - ops[0][1] == 1 == ops[0][4] - ops[0][3], ops
            assert pin in after
        if named:
            want = case.get("expect_bytes", "pin_written")
            if want == "G_spec":
                assert after == g_spec_bytes(h), first_difference(after, g_spec_bytes(h))
            elif want == "G_spec_crlf":
                assert after == g_spec_bytes(h, crlf=True), first_difference(after, g_spec_bytes(h, crlf=True))
            elif want == "G_spec_no_final_newline":
                assert after == g_spec_bytes(h, final_newline=False)
            elif want == "identical":
                assert after == run["before"]
            else:
                assert want == "pin_written", want
            if case.get("expect_bytes_text") is not None:
                assert after == fill_hash(case["expect_bytes_text"], h).encode("utf-8"), after
            for s in case.get("expect_contains", []):
                assert s.encode("utf-8") in after, (s, after)
        if "expect_tail_newline" in case:
            assert after.endswith(b"\n") is bool(case["expect_tail_newline"]), after[-40:]
    if case.get("also_check"):  # the same refusal under --check: same reason, bytes identical, S at 0o444
        with readonly_spec(run, True):
            p2 = run_checked(tmp_path, run["argv"] + ["--check"], run["cwd"], script=WRITER)
        obj2 = parse_writer(p2)
        assert p2.returncode == 1 and obj2["action"] == "none" and obj2["reason"] == obj["reason"], (obj2, obj)
        assert spec_bytes_now(run) == run["before"]
    chk = case.get("checker")
    if chk:
        cp = run_checked(tmp_path, ["--spec", run["spec_arg"], "--now", G_NOW], run["cwd"])
        cobj = parse(cp)
        assert cp.returncode == chk["exit"], (cp.returncode, chk, cobj)
        if chk["exit"] == 2:
            assert cobj["error"].split(":", 1)[0] == chk["error_prefix"], cobj["error"]
        else:
            assert [f["code"] for f in cobj["findings"]] == chk["codes"], cobj["findings"]
            if p.returncode == 0:  # a successful writer run: the checker reads the pinned record, no pin finding
                assert cobj["pull_sha256"] == h and not (PIN_CODES & {f["code"] for f in cobj["findings"]}), cobj
    return obj


# ---- the writer's green baseline, asserted before every one-change B_f (T2 guard) --------------------------
@pytest.fixture(scope="session")
def writer_baseline(tmp_path_factory):
    root = tmp_path_factory.mktemp("writer_baseline")
    run = materialize_writer(root, WRITER_BASELINE_CASE)
    proc = run_checked(root, run["argv"], run["cwd"], script=WRITER, allow=(run["spec_path"],))
    return {"root": root, "run": run, "proc": proc}


def assert_writer_baseline(wb):
    """A refusal that stays red against a writer that was never green proves nothing (claims §0.7)."""
    obj = assert_writer_case(wb["root"], wb["proc"], wb["run"], WRITER_BASELINE_CASE)
    assert obj["action"] == "inserted" and wb["run"]["spec_path"].read_bytes() == g_spec_bytes(sha256(wb["run"]["rec_bytes"]))
    return obj


def ids_of(c):
    return c["name"]


def fill_argv(extra, run):
    return [run["spec_arg"] if a == "SPEC" else run["pull_arg"] if a == "PULL" else a for a in extra]


# ---- C-DASH-09 one line from the bytes on disk, or nothing -------------------------------------------------
def test_c_dash_09_unpinned_plus_record_reproduces_g_spec_byte_for_byte(baseline, writer_baseline):
    """@claim C-DASH-09 — G_spec_unpinned + G_pull.json: stdout exactly {"ok": true, "exit": 0, "spec": S,
    "pull": R, "sha256": <H>, "action": "inserted"}; the file equals G_spec with <H> = the test's own hash;
    difflib shows one insertion; the checker on S is the baseline (no PULL_* finding)."""
    assert_baseline(baseline)
    obj = assert_writer_baseline(writer_baseline)
    run = writer_baseline["run"]
    h = sha256(run["rec_bytes"])
    assert obj == {"ok": True, "exit": 0, "spec": run["spec_arg"], "pull": run["pull_arg"], "sha256": h, "action": "inserted"}
    after = run["spec_path"].read_bytes()
    assert after == g_spec_bytes(h) and after.split(b"\n")[1] == pin_line_for(run["spec_arg"], run["pull_arg"], h)[1]
    assert [op[0] for op in line_ops(run["before"], after)] == ["insert"]


@pytest.mark.parametrize("case", cases("C-DASH-09"), ids=ids_of)
def test_c_dash_09_one_line_from_the_bytes_on_disk_or_nothing(baseline, writer_baseline, tmp_path, case):
    """@claim C-DASH-09 — zero candidates insert after the first header (LF, CRLF, no final newline, a bare
    `# Title`, `../rec/…`, trailing whitespace kept); one candidate (zeros, `sha256=`, a drifted hash) is
    replaced in place to G_spec; a fenced pin or a fenced header is inert (never the candidate, never the
    anchor); two candidates, an invalid record (missing tool, not JSON; the reason lists stage-V findings in
    the checker's order) or no header refuse with exit 1 and identical bytes; a stale record is still pinned
    (Q3) and the checker flags it."""
    assert_baseline(baseline)
    assert_writer_baseline(writer_baseline)
    needs_unprivileged(case)
    p, run = run_writer_case(tmp_path, case)
    assert_writer_case(tmp_path, p, run, case)


def test_c_dash_09_rerun_on_a_read_only_spec_says_unchanged(baseline, writer_baseline, tmp_path):
    """@claim C-DASH-09 — after the insert, S at 0o444: a second plain run exits 0 `unchanged` with the same
    sha256, bytes identical (a writer that rewrites identical bytes fails on the read-only file)."""
    assert_baseline(baseline)
    assert_writer_baseline(writer_baseline)
    p, run = run_writer_case(tmp_path, WRITER_BASELINE_CASE)
    first = assert_writer_case(tmp_path, p, run, WRITER_BASELINE_CASE)
    written = run["spec_path"].read_bytes()
    with readonly_spec(run, True):
        again = run_checked(tmp_path, run["argv"], run["cwd"], script=WRITER)
    obj = parse_writer(again)
    assert again.returncode == 0 and obj["action"] == "unchanged" and obj["sha256"] == first["sha256"], obj
    assert run["spec_path"].read_bytes() == written


def test_c_dash_09_hash_flags_are_refused_and_write_nothing(baseline, writer_baseline, tmp_path):
    """@claim C-DASH-09 — `--sha256 <hex>` and `--hash <hex>`: exit 2, usage on stderr, empty stdout, the
    unpinned spec untouched; the accepted shape on the same files then inserts (so the script exists and the
    refusal came from its parser, not from the interpreter)."""
    assert_baseline(baseline)
    assert_writer_baseline(writer_baseline)
    assert os.path.isfile(WRITER), f"{WRITER} missing: exit 2 with empty stdout would come from the interpreter, not the parser"
    run = materialize_writer(tmp_path, WRITER_BASELINE_CASE)
    for extra in fixture("C-DASH-09")["refused_argv"]:
        assert_refused(run_checked(tmp_path, fill_argv(extra, run), run["cwd"], script=WRITER), usage_names=("--spec", "--pull"))
        assert run["spec_path"].read_bytes() == run["before"]
    ok = run_checked(tmp_path, run["argv"], run["cwd"], script=WRITER, allow=(run["spec_path"],))
    assert_writer_case(tmp_path, ok, run, WRITER_BASELINE_CASE)


# ---- C-DASH-10 --check only looks; the JSON tells the exact outcome -----------------------------------------
@pytest.mark.parametrize("case", cases("C-DASH-10"), ids=ids_of)
def test_c_dash_10_check_only_looks_and_the_json_tells_the_outcome(baseline, writer_baseline, tmp_path, case):
    """@claim C-DASH-10 — `--check` with S at 0o444: `unchanged` on G_spec; `not_pinned` on G_spec_unpinned
    (the checker still says PULL_UNPINNED); `pin_drift` with the new hash; `pin_duplicate`, `record_invalid:`,
    `no_header`; exit 2 tokens for a missing / directory record and a missing / directory / NUL / chmod-0
    spec; bytes identical in every case."""
    assert_baseline(baseline)
    assert_writer_baseline(writer_baseline)
    needs_unprivileged(case)
    assert "--check" in case.get("argv_extra", []) and case.get("chmod_spec_readonly") is True, "fixture precondition"
    p, run = run_writer_case(tmp_path, case)
    obj = assert_writer_case(tmp_path, p, run, case)
    assert spec_bytes_now(run) == run["before"], "--check changed the spec"
    if p.returncode == 1:
        assert obj["action"] == "none" and (obj["reason"] in ("not_pinned", "pin_drift", "pin_duplicate", "no_header") or obj["reason"].startswith("record_invalid:")), obj


def test_c_dash_10_refused_command_lines_print_no_json_and_write_nothing(baseline, writer_baseline, tmp_path):
    """@claim C-DASH-10 — no --pull, --pull twice, --sha256 x, -h, no --spec, an extra positional: exit 2,
    stdout b"", usage on stderr naming --spec and --pull; the unpinned spec untouched; then the accepted
    shape inserts."""
    assert_baseline(baseline)
    assert_writer_baseline(writer_baseline)
    assert os.path.isfile(WRITER), f"{WRITER} missing: exit 2 with empty stdout would come from the interpreter, not the parser"
    run = materialize_writer(tmp_path, WRITER_BASELINE_CASE)
    for extra in fixture("C-DASH-10")["refused_argv"]:
        assert_refused(run_checked(tmp_path, fill_argv(extra, run), run["cwd"], script=WRITER), usage_names=("--spec", "--pull"))
        assert run["spec_path"].read_bytes() == run["before"]
    ok = run_checked(tmp_path, run["argv"], run["cwd"], script=WRITER, allow=(run["spec_path"],))
    assert_writer_case(tmp_path, ok, run, WRITER_BASELINE_CASE)


def test_c_dash_10_idempotency_sweep(baseline, writer_baseline, tmp_path):
    """@claim C-DASH-10 — C-DASH-09 a, c, d run twice: the second run says `unchanged` with the same sha256 and
    the bytes equal those after the first run; C-DASH-09 e, f, j run twice: still refused with the same reason,
    bytes still the original (R13: a rerun never flips a refusal into a write)."""
    assert_baseline(baseline)
    assert_writer_baseline(writer_baseline)
    fx = fixture("C-DASH-10")["idempotency"]
    for name in fx["writes"]:
        case = case_named("C-DASH-09", name)
        root = tmp_path / name
        root.mkdir()
        p, run = run_writer_case(root, case)
        first = assert_writer_case(root, p, run, case)
        assert first["action"] in ("inserted", "replaced"), first
        after_first = run["spec_path"].read_bytes()
        second = run_checked(root, run["argv"], run["cwd"], script=WRITER)  # nothing under root may change now
        obj = parse_writer(second)
        assert second.returncode == 0 and obj["action"] == "unchanged" and obj["sha256"] == first["sha256"], obj
        assert run["spec_path"].read_bytes() == after_first
    for name in fx["refusals"]:
        case = case_named("C-DASH-09", name)
        root = tmp_path / name
        root.mkdir()
        p, run = run_writer_case(root, case)
        first = assert_writer_case(root, p, run, case)
        assert p.returncode == 1 and first["action"] == "none"
        second = run_checked(root, run["argv"], run["cwd"], script=WRITER)
        obj = parse_writer(second)
        assert second.returncode == 1 and obj["action"] == "none" and obj["reason"] == first["reason"], (obj, first)
        assert run["spec_path"].read_bytes() == run["before"]


def test_c_dash_10_key_sets_six_seven_three(baseline, writer_baseline, tmp_path):
    """@claim C-DASH-10 — three live runs: an insert prints exactly the six keys, a refusal exactly seven, a
    missing record exactly three; parse_writer() asserts the same on every other case."""
    assert_baseline(baseline)
    assert_writer_baseline(writer_baseline)
    want = {0: WRITER_OK_KEYS, 1: WRITER_EXIT1_KEYS, 2: EXIT2_KEYS}
    for cid, name in (("C-DASH-09", "unpinned_inserts_g_spec"), ("C-DASH-09", "duplicate_pin_refused"), ("C-DASH-10", "pull_missing")):
        case = case_named(cid, name)
        root = tmp_path / name
        root.mkdir()
        p, run = run_writer_case(root, case)
        obj = assert_writer_case(root, p, run, case)
        assert set(obj) == want[p.returncode] and len(obj) == len(want[p.returncode]), (p.returncode, sorted(obj))


# ---- C-DASH-12 the writer fails closed and takes its scope from the command line's two files ----------------
def test_c_dash_12_writer_internal_error_exits_2_and_writes_nothing(baseline, writer_baseline, tmp_path):
    """@claim C-DASH-12 — a planted hashlib.py whose sha256() raises RuntimeError("planted") beside a copy of
    the writer, run WITHOUT -I on G_spec_unpinned: exit 2, stdout exactly {"ok": false, "exit": 2, "error":
    "internal_error: RuntimeError"}, the spec's bytes untouched; the same copy with -I inserts G_spec's line 2."""
    assert_baseline(baseline)
    assert_writer_baseline(writer_baseline)
    fx = fixture("C-DASH-12")["plant"]
    copy = plant_copy(tmp_path, WRITER, fx["body"])
    run = materialize_writer(tmp_path, WRITER_BASELINE_CASE)
    trap = run_trap(tmp_path, run["argv"], copy.parent, str(copy))
    obj = parse_writer(trap)
    assert trap.returncode == 2 and obj == {"ok": False, "exit": 2, "error": fx["error"]}, (obj, trap.stderr[-300:])
    assert b"Traceback" not in trap.stderr, trap.stderr[-600:]
    assert run["spec_path"].read_bytes() == run["before"]
    safe = run_checked(tmp_path, run["argv"], copy.parent, isolated=True, script=str(copy), allow=(run["spec_path"],))
    assert_writer_case(tmp_path, safe, run, WRITER_BASELINE_CASE)


def test_c_dash_12_writer_extra_positional_is_refused(baseline, writer_baseline, tmp_path):
    """@claim C-DASH-12 — `--spec S --pull R other.json`: exit 2, usage on stderr, empty stdout, bytes
    untouched; the accepted shape then inserts."""
    assert_baseline(baseline)
    assert_writer_baseline(writer_baseline)
    assert os.path.isfile(WRITER), f"{WRITER} missing: exit 2 with empty stdout would come from the interpreter, not the parser"
    run = materialize_writer(tmp_path, WRITER_BASELINE_CASE)
    other = run["docs"] / "other.json"
    other.write_bytes(run["rec_bytes"])
    assert_refused(run_checked(tmp_path, run["argv"] + [str(other)], run["cwd"], script=WRITER), usage_names=("--spec", "--pull"))
    assert run["spec_path"].read_bytes() == run["before"]
    ok = run_checked(tmp_path, run["argv"], run["cwd"], script=WRITER, allow=(run["spec_path"],))
    assert_writer_case(tmp_path, ok, run, WRITER_BASELINE_CASE)


# ---- variants: every C-DASH-09 / 10 case under random keys, area and line offset ---------------------------
WRITER_VARIANT_CASES = [(cid, c) for cid in ("C-DASH-09", "C-DASH-10") for c in cases(cid) if c.get("variant", True)]


@pytest.mark.parametrize("cid,case", WRITER_VARIANT_CASES, ids=[f"{cid[-2:]}-{c['name']}" for cid, c in WRITER_VARIANT_CASES])
def test_c_dash_09_and_10_hold_for_any_keys_area_and_line_offset(baseline, writer_baseline, tmp_path, cid, case):
    """@claim C-DASH-09, C-DASH-10 (variant) — each case with random value keys, a random area id and 1-3
    blank lines above the title gives the same action / reason / exit and bytes equal to this file's oracle
    (the named G_spec comparisons do not apply with blank lines above the title). A writer that pattern
    matches the fixture text, or that appends at EOF, fails here. DASH_MATCH_TEST_SEED=<seed> replays."""
    assert_baseline(baseline)
    assert_writer_baseline(writer_baseline)
    needs_unprivileged(case)
    rng = random.Random(f"{VARIANT_SEED}:{cid}:{case['name']}")
    v, info = variant_of(json.loads(json.dumps(case)), rng)
    print(f"variant: DASH_MATCH_TEST_SEED={VARIANT_SEED} {info}")
    assert "ACME" not in json.dumps(v, ensure_ascii=False) and "active" not in v["spec_text"], "precondition: the variant renamed the fixture"
    p, run = run_writer_case(tmp_path, v)
    assert_writer_case(tmp_path, p, run, v, named=False)


# ---- round 2 (tightening): the writer's path_not_pinnable refusal (C-DASH-09 p, C-DASH-10 i) ---------------
def pin_path_of(run):
    """The path the writer would put in the pin line (C-DASH-09): relpath from the spec's folder, forward slashes."""
    return os.path.relpath(run["pull_arg"], os.path.dirname(run["spec_arg"]) or ".").replace(os.sep, "/")


def assert_path_not_pinnable(root, p, run):
    """Exit 1 and exactly the seven keys with reason path_not_pinnable (sha256 = the test's hash of R, spec and
    pull echoed as given); S's bytes identical; the checker afterwards still PULL_UNPINNED (nothing was written)."""
    obj = parse_writer(p)
    assert p.returncode == 1, (p.returncode, obj, p.stderr[-300:])
    assert obj == {"ok": False, "exit": 1, "spec": run["spec_arg"], "pull": run["pull_arg"], "sha256": sha256(run["rec_bytes"]),
                   "action": "none", "reason": "path_not_pinnable"}, obj
    after = spec_bytes_now(run)
    assert after == run["before"], "a refusal changed the spec: " + first_difference(after or b"", run["before"])
    cp = run_checked(root, ["--spec", run["spec_arg"], "--now", G_NOW], run["cwd"])
    cobj = parse(cp)
    assert cp.returncode == 1 and [f["code"] for f in cobj["findings"]] == ["PULL_UNPINNED"], cobj["findings"]
    return obj


def test_c_dash_09_a_path_with_whitespace_is_refused_as_path_not_pinnable_and_nothing_is_written(baseline, writer_baseline, tmp_path):
    """@claim C-DASH-09 — C-DASH-09 p: an unpinned spec and a record at `rec dir/G_pull.json`, `G pull.json` or
    `G<TAB>pull.json` (whitespace in the path from the spec's folder, which no well-formed pin line of §0.5 can
    hold): exit 1, stdout exactly the seven keys with reason "path_not_pinnable" and action "none", sha256 =
    the test's hash of R, bytes identical, the checker afterwards still PULL_UNPINNED; the same files under
    --check (S at 0o444) print the identical object. Contrast: spec and record together in a folder named
    `with space` → inserted, bytes == G_spec (the pin path is G_pull.json: the refusal is about the relative
    path, never the absolute one). A writer without this guard writes a line the checker reads as
    PULL_PIN_MALFORMED and fails the read-only oracle here."""
    assert_baseline(baseline)
    assert_writer_baseline(writer_baseline)
    fx = fixture("C-DASH-09")["path_not_pinnable"]
    for case in fx["cases"]:
        root = tmp_path / case["name"]
        root.mkdir()
        p, run = run_writer_case(root, case)
        assert re.search(r"\s", pin_path_of(run)), pin_path_of(run)  # precondition: the relative path holds whitespace
        obj = assert_path_not_pinnable(root, p, run)
        with readonly_spec(run, True):
            p2 = run_checked(root, run["argv"] + ["--check"], run["cwd"], script=WRITER)
        assert parse_writer(p2) == obj and spec_bytes_now(run) == run["before"], (parse_writer(p2), obj)
    contrast = fx["pinnable_contrast"]
    root = tmp_path / contrast["folder"]
    root.mkdir()
    p, run = run_writer_case(root, WRITER_BASELINE_CASE)
    assert " " in run["pull_arg"] and pin_path_of(run) == "G_pull.json", (run["pull_arg"], pin_path_of(run))
    obj = assert_writer_case(root, p, run, WRITER_BASELINE_CASE)
    assert obj["action"] == "inserted" and run["spec_path"].read_bytes() == g_spec_bytes(sha256(run["rec_bytes"]))


def test_c_dash_10_check_refuses_a_path_with_whitespace_with_the_seven_keys_and_writes_nothing(baseline, writer_baseline, tmp_path):
    """@claim C-DASH-10 — C-DASH-10 i: `--check` with S at 0o444 on an unpinned spec whose record sits at `rec
    dir/G_pull.json`, `G pull.json` or `G<TAB>pull.json`: exit 1, exactly the seven keys, reason
    "path_not_pinnable", action "none", sha256 = the test's hash, bytes identical, the checker still
    PULL_UNPINNED; the plain run on the same files prints the identical object and also writes nothing (the
    refusal does not depend on --check). A writer without the guard answers `not_pinned` under --check and
    inserts a malformed pin without it."""
    assert_baseline(baseline)
    assert_writer_baseline(writer_baseline)
    fx = fixture("C-DASH-10")["path_not_pinnable"]
    for case in fx["cases"]:
        assert "--check" in case.get("argv_extra", []) and case.get("chmod_spec_readonly") is True, "fixture precondition"
        root = tmp_path / case["name"]
        root.mkdir()
        p, run = run_writer_case(root, case)
        obj = assert_path_not_pinnable(root, p, run)
        assert set(obj) == WRITER_EXIT1_KEYS and len(obj) == 7, sorted(obj)
        plain = run_checked(root, [a for a in run["argv"] if a != "--check"], run["cwd"], script=WRITER)
        assert parse_writer(plain) == obj and spec_bytes_now(run) == run["before"], (parse_writer(plain), obj)


# ---- round 2, tests step: the refusal from the checker's own mouth, and its place in the order ----------------
WHITESPACE_KINDS = {" ", "\t", "\n", "\r", "\u00a0", "\x0b"}  # the six the fixtures' path_not_pinnable cases hold


def forged_pin_is_malformed_to_the_checker(root, run):
    """R17, from the checker's side: the line the writer would have written, `> pull: <relpath> sha256:<h>`, forged
    by the test into line 2 of a G_spec copy (beside a copy of the record at that relative path) is exactly
    [PULL_PIN_MALFORMED line 2] to the checker, with no record read (pull null, formulas 0). So the refusal is
    the only thing standing between the writer and a line the checker rejects (C-DASH-09 p). Returns relpath."""
    rel, pin = pin_line_for(run["spec_arg"], run["pull_arg"], sha256(run["rec_bytes"]))
    forged = root / "forged"
    (forged / rel).parent.mkdir(parents=True, exist_ok=True)
    (forged / rel).write_bytes(run["rec_bytes"])
    lines = G_SPEC_TEXT.split("\n")
    lines[1] = pin.decode("utf-8")
    spec = forged / "G_spec.md"
    spec.write_bytes("\n".join(lines).encode("utf-8"))
    cp = run_checked(root, ["--spec", str(spec), "--now", G_NOW], run["cwd"])
    cobj = parse(cp)
    assert cp.returncode == 1 and [(f["code"], f["line"]) for f in cobj["findings"]] == [("PULL_PIN_MALFORMED", 2)], (rel, cobj["findings"])
    assert cobj["pull"] is None and cobj["pull_sha256"] is None and cobj["formulas"] == 0, cobj
    return rel


def assert_refused_before_plan(root, p, run, case):
    """Exit 1 and exactly the seven keys with the case's reason (sha256 = the test's hash of R, spec and pull as
    given); S's bytes identical; the checker's verdict on the untouched S as the case names it (the codes, or an
    exit-2 token); and the identical object from the other mode (--check added, or dropped when the case ran
    with it) with S at 0o444, bytes still identical: the refusal never depends on the flag."""
    obj = parse_writer(p)
    assert p.returncode == 1, (p.returncode, obj, p.stderr[-300:])
    assert obj == {"ok": False, "exit": 1, "spec": run["spec_arg"], "pull": run["pull_arg"], "sha256": sha256(run["rec_bytes"]),
                   "action": "none", "reason": case["expect_reason"]}, obj
    after = spec_bytes_now(run)
    assert after == run["before"], "a refusal changed the spec: " + first_difference(after or b"", run["before"])
    chk = case["checker"]
    cp = run_checked(root, ["--spec", run["spec_arg"], "--now", G_NOW], run["cwd"])
    cobj = parse(cp)
    assert cp.returncode == chk["exit"], (cp.returncode, chk, cobj)
    if chk["exit"] == 2:
        assert cobj["error"].split(":", 1)[0] == chk["error_prefix"], cobj["error"]
    else:
        assert [f["code"] for f in cobj["findings"]] == chk["codes"], cobj["findings"]
    other = [a for a in run["argv"] if a != "--check"] if "--check" in run["argv"] else run["argv"] + ["--check"]
    with readonly_spec(run, True):
        p2 = run_checked(root, other, run["cwd"], script=WRITER)
    assert parse_writer(p2) == obj and spec_bytes_now(run) == run["before"], (parse_writer(p2), obj)
    return obj


def test_c_dash_09_six_whitespace_kinds_refused_and_the_forged_pin_malformed_to_the_checker_in_order(baseline, writer_baseline, tmp_path):
    """@claim C-DASH-09 — C-DASH-09 p, a second shape. Every case of the fixture's path_not_pinnable sub-list (a
    space, a tab, a newline, a carriage return, U+00A0 and \\x0b in the record's name or folder): the seven keys
    with reason path_not_pinnable, bytes identical, the checker still PULL_UNPINNED, and the line the writer
    would have written, forged by the test into line 2 of a G_spec copy, is exactly [PULL_PIN_MALFORMED line 2]
    to the checker. The decided_after_no_header_before_plan sub-list fixes the order: a spec pinned to another
    path with the record at `G pull.json` answers path_not_pinnable, never replaced (the checker on the untouched
    S: PULL_MISSING); a malformed line 2 that already holds `> pull: G pull.json sha256:<h>` answers
    path_not_pinnable with exit 1, never exit 0 unchanged (the checker: PULL_PIN_MALFORMED); a spec without a
    header answers no_header (the checker: exit 2 zero_requirements); each the same under --check. A writer
    without the guard writes the malformed line, or blesses one already there, and fails here."""
    assert_baseline(baseline)
    assert_writer_baseline(writer_baseline)
    fx = fixture("C-DASH-09")["path_not_pinnable"]
    kinds = set()
    for case in fx["cases"]:
        root = tmp_path / "unpinned" / case["name"]
        root.mkdir(parents=True)
        p, run = run_writer_case(root, case)
        rel = pin_path_of(run)
        kinds |= {ch for ch in rel if ch.isspace()}
        assert_path_not_pinnable(root, p, run)
        assert forged_pin_is_malformed_to_the_checker(root, run) == rel
    assert kinds >= WHITESPACE_KINDS, sorted(map(repr, kinds))  # fixture precondition: all six kinds, not one twice
    ordered = fx["decided_after_no_header_before_plan"]["cases"]
    assert [c["expect_reason"] for c in ordered] == ["path_not_pinnable", "path_not_pinnable", "no_header"], "fixture precondition: the order"
    assert [c["checker"].get("codes", c["checker"].get("error_prefix")) for c in ordered] == [["PULL_MISSING"], ["PULL_PIN_MALFORMED"], "zero_requirements"]
    for case in ordered:
        assert "--check" not in case.get("argv_extra", []), "fixture precondition: write mode here"
        root = tmp_path / "ordered" / case["name"]
        root.mkdir(parents=True)
        p, run = run_writer_case(root, case)
        assert " " in pin_path_of(run), pin_path_of(run)
        assert_refused_before_plan(root, p, run, case)
        if case["expect_reason"] == "path_not_pinnable":
            assert forged_pin_is_malformed_to_the_checker(root, run) == pin_path_of(run)
    assert kinds >= WHITESPACE_KINDS and len(ordered) == 3


def test_c_dash_10_check_never_answers_not_pinned_pin_drift_or_unchanged_for_a_path_it_could_not_pin(baseline, writer_baseline, tmp_path):
    """@claim C-DASH-10 — C-DASH-10 i, a second shape. Under --check with S at 0o444: every case of the fixture's
    path_not_pinnable sub-list (six whitespace kinds) answers path_not_pinnable with the seven keys, never
    not_pinned; the plain run prints the identical object and writes nothing; the forged line is
    [PULL_PIN_MALFORMED line 2] to the checker. The decided_after_no_header_before_plan sub-list: a spec pinned
    to another path answers path_not_pinnable, never pin_drift; a malformed line 2 already holding the whitespace
    path answers path_not_pinnable with exit 1 and seven keys, never exit 0 unchanged with six; a spec without a
    header answers no_header; bytes identical throughout and the checker's verdict on the untouched S as named.
    A writer without the guard answers not_pinned, pin_drift or exit 0 unchanged under --check and fails here."""
    assert_baseline(baseline)
    assert_writer_baseline(writer_baseline)
    fx = fixture("C-DASH-10")["path_not_pinnable"]
    kinds = set()
    for case in fx["cases"]:
        assert "--check" in case.get("argv_extra", []) and case.get("chmod_spec_readonly") is True, "fixture precondition"
        root = tmp_path / "unpinned" / case["name"]
        root.mkdir(parents=True)
        p, run = run_writer_case(root, case)
        kinds |= {ch for ch in pin_path_of(run) if ch.isspace()}
        obj = assert_path_not_pinnable(root, p, run)
        assert obj["exit"] == 1 and obj["reason"] not in ("not_pinned", "pin_drift") and set(obj) == WRITER_EXIT1_KEYS, obj
        forged_pin_is_malformed_to_the_checker(root, run)
        plain = run_checked(root, [a for a in run["argv"] if a != "--check"], run["cwd"], script=WRITER)
        assert parse_writer(plain) == obj and spec_bytes_now(run) == run["before"], (parse_writer(plain), obj)
    assert kinds >= WHITESPACE_KINDS, sorted(map(repr, kinds))
    ordered = fx["decided_after_no_header_before_plan"]["cases"]
    assert [c["expect_reason"] for c in ordered] == ["path_not_pinnable", "path_not_pinnable", "no_header"], "fixture precondition: the order"
    for case in ordered:
        assert "--check" in case["argv_extra"] and case["chmod_spec_readonly"] is True, "fixture precondition: --check at 0o444"
        root = tmp_path / "ordered" / case["name"]
        root.mkdir(parents=True)
        p, run = run_writer_case(root, case)
        obj = assert_refused_before_plan(root, p, run, case)
        assert obj["exit"] == 1 and obj["reason"] not in ("not_pinned", "pin_drift") and set(obj) == WRITER_EXIT1_KEYS, obj
        if case["expect_reason"] == "path_not_pinnable":
            assert forged_pin_is_malformed_to_the_checker(root, run) == pin_path_of(run)


# ---- round 2 review: the pin line reads back as the pin of R (C-DASH-09 q, r, s), one refusal order (t) ----
from test_dashboard_match import RECORD_CODES  # noqa: E402  explicit name: the record codes of stages V and F

PIN_LINE_RX = re.compile(r"\s*>\s*pull:\s*(\S+)\s+sha256:([0-9a-f]{64})\s*")  # claims §0.5, used with fullmatch
STAGE_V_CODES = RECORD_CODES - {"PULL_STALE", "PULL_TIME_INVALID"}  # claims §0.6 stage V; F (freshness) is not the writer's (Q3)
REFUSAL_ORDER = ["pin_duplicate", "record_invalid", "no_header", "path_not_pinnable", "plan"]  # C-DASH-09 t


def opens_comment(text):
    """Claims §0.3 on one line: a `<!--` with no `-->` after the last one opens comment state."""
    i = text.rfind("<!--")
    return i >= 0 and "-->" not in text[i + 4:]


def reads_back(rel, h):
    """C-DASH-09's read-back rule on the line itself: `> pull: <rel> sha256:<h>` stays one line (§0.1), is not
    inert on its own (§0.3; it starts with `>`, so never a fence line) and fully matches §0.5's regex with
    group 1 exactly rel."""
    line = f"> pull: {rel} sha256:{h}"
    m = PIN_LINE_RX.fullmatch(line)
    return "\n" not in line and inert_flags([line]) == [False] and m is not None and m.group(1) == rel


def path_cannot_be_pinned(rel):
    """The closed form the claims state for the read-back rule failing: a character str.isspace() is true for,
    anywhere in rel, or a `<!--` with no `-->` after the last one."""
    return any(ch.isspace() for ch in rel) or opens_comment(rel)


def forged_pin_reads_to_the_checker(root, run):
    """The line the writer would write, forged by the test into line 2 of a G_spec copy beside a copy of the
    record at that relative path (root/forged); returns (relpath, forged spec, checker process, its object)."""
    rel, pin = pin_line_for(run["spec_arg"], run["pull_arg"], sha256(run["rec_bytes"]))
    forged = root / "forged"
    (forged / rel).parent.mkdir(parents=True, exist_ok=True)
    (forged / rel).write_bytes(run["rec_bytes"])
    lines = G_SPEC_TEXT.split("\n")
    lines[1] = pin.decode("utf-8")
    spec = forged / "G_spec.md"
    spec.write_bytes("\n".join(lines).encode("utf-8"))
    cp = run_checked(root, ["--spec", str(spec), "--now", G_NOW], run["cwd"])
    return rel, spec, cp, parse(cp)


def assert_forged_verdict(root, run, want):
    """The checker's whole verdict on the forged line, as the case's `forged` names it: exit 2 with the token; or
    exactly [PULL_PIN_MALFORMED line 2] with no record read; or exactly one PULL_MISSING on line 2 whose detail
    and `pull` are the file the line names (want["pin_path"], never the record's own path, and absent). No
    formula is checked in any of them. Returns the relpath."""
    rel, spec, cp, cobj = forged_pin_reads_to_the_checker(root, run)
    if want.get("exit") == 2:
        assert cp.returncode == 2 and cobj["error"].split(":", 1)[0] == want["error_prefix"], (rel, cobj)
        return rel
    assert cp.returncode == 1 and len(want["codes"]) == 1, (rel, cp.returncode, cobj, want)
    if want["codes"] == ["PULL_PIN_MALFORMED"]:
        assert want["pin_path"] is None, want
        assert [(f["code"], f["line"]) for f in cobj["findings"]] == [("PULL_PIN_MALFORMED", 2)], (rel, cobj["findings"])
        assert cobj["pull"] is None and cobj["pull_sha256"] is None and cobj["formulas"] == 0, cobj
    else:
        assert want["codes"] == ["PULL_MISSING"] and want["pin_path"] and want["pin_path"] != rel, want
        read_as = os.path.normpath(os.path.join(os.path.dirname(str(spec)), want["pin_path"]))
        assert cobj["findings"] == [{"file": str(spec), "line": 2, "requirement": None, "code": "PULL_MISSING",
                                     "detail": read_as}], (rel, cobj["findings"])
        assert cobj["pull"] == read_as and not os.path.lexists(read_as), (cobj["pull"], read_as)
        assert cobj["pull_sha256"] is None and cobj["formulas"] == 0, cobj
    return rel


def assert_refused_in_both_modes(root, p, run):
    """path_not_pinnable (assert_path_not_pinnable: seven keys, bytes identical, the checker still PULL_UNPINNED),
    then the identical object under --check with S at 0o444, bytes still identical."""
    obj = assert_path_not_pinnable(root, p, run)
    with readonly_spec(run, True):
        p2 = run_checked(root, run["argv"] + ["--check"], run["cwd"], script=WRITER)
    assert parse_writer(p2) == obj and spec_bytes_now(run) == run["before"], (parse_writer(p2), obj)
    return obj


def steps_that_apply(root, run):
    """Every step of C-DASH-09 t's order that applies to the case's files, computed by the test alone:
    pin_duplicate and no_header from the non-inert lines (§0.2, §0.3, §0.5); record_invalid from the checker's
    own stage V on the record (G_spec pinned to a copy of it under root/record_probe); path_not_pinnable from
    the read-back rule; plan when this file's oracle would insert, replace or say unchanged."""
    old = run["before"]
    texts = [ln[0].decode("utf-8", "replace") for ln in split_lines(old)]
    live = [t for t, dead in zip(texts, inert_flags(texts)) if not dead]
    h = sha256(run["rec_bytes"])
    probe = root / "record_probe"
    probe.mkdir()
    (probe / "G_pull.json").write_bytes(run["rec_bytes"])
    (probe / "G_spec.md").write_bytes(g_spec_bytes(h))
    cp = run_checked(root, ["--spec", str(probe / "G_spec.md"), "--now", G_NOW], run["cwd"])
    stage_v = {f["code"] for f in parse(cp)["findings"]} & STAGE_V_CODES
    rel, pin = pin_line_for(run["spec_arg"], run["pull_arg"], h)
    verdict, _new = oracle(old, pin)
    applies = {"pin_duplicate": sum(1 for t in live if PIN_CANDIDATE_RE.match(t)) >= 2,
               "record_invalid": bool(stage_v),
               "no_header": not any(HEADER_RE.match(t) for t in live),
               "path_not_pinnable": not reads_back(rel, h),
               "plan": verdict in WRITER_ACTIONS}
    return [step for step in REFUSAL_ORDER if applies[step]]


def test_c_dash_09_every_whitespace_kind_str_isspace_knows_is_refused_and_a_prefix_match_is_not_enough(baseline, writer_baseline, tmp_path):
    """@claim C-DASH-09, C-DASH-10 — C-DASH-09 q: the record at `G<c>pull.json` for each of the 29 characters
    str.isspace() is true for (the fixture's list; the test recomputes it and checks it equals the set re's \\s
    matches), and the prefix trap `x sha256:<64 zeros> y.json`: exit 1, the seven keys with reason
    path_not_pinnable, bytes identical, the checker still PULL_UNPINNED; the identical object under --check
    with S at 0o444; the forged line is exactly [PULL_PIN_MALFORMED line 2] to the checker. The read-back rule
    and its closed form agree on every path here and on a seeded sweep of random paths. A guard that lists some
    kinds (the six of p) lets \\x0c, \\x1c-\\x1f, U+0085, U+1680, U+2000-U+200A, U+2028, U+2029, U+202F, U+205F
    and U+3000 through, and a guard that tests a prefix of the pin line (match for fullmatch) lets the trap
    through: both fail here."""
    assert_baseline(baseline)
    assert_writer_baseline(writer_baseline)
    fx = fixture("C-DASH-09")["path_whitespace_every_kind"]
    every = [chr(i) for i in range(sys.maxunicode + 1) if chr(i).isspace()]
    ws_rx = re.compile(r"\s")
    assert fx["characters"] == every == [chr(i) for i in range(sys.maxunicode + 1) if ws_rx.fullmatch(chr(i))], "fixture precondition"
    assert len(every) == 29 and not set(every) <= WHITESPACE_KINDS
    zeros = "0" * 64
    rng = random.Random(f"{VARIANT_SEED}:read_back")
    alphabet = ["a", "/", ".", "-", ">", "<", "!", "<!--", "-->", "sha256:", zeros] + every
    for _ in range(4000):  # the claims' "exactly when": the closed form never disagrees with the read-back rule
        rel = "".join(rng.choice(alphabet) for _ in range(rng.randint(1, 6)))
        assert path_cannot_be_pinned(rel) is (not reads_back(rel, zeros)), repr(rel)
    trap = fx["prefix_trap"]
    runs = [dict(fx["case"], name=f"whitespace_U{ord(c):04X}", pull_name=fx["case"]["pull_name"].replace("<c>", c)) for c in every]
    for case in runs + [trap]:
        root = tmp_path / case["name"]
        root.mkdir()
        p, run = run_writer_case(root, case)
        rel = pin_path_of(run)
        h = sha256(run["rec_bytes"])
        assert path_cannot_be_pinned(rel) and not reads_back(rel, h), repr(rel)
        assert_refused_in_both_modes(root, p, run)
        assert forged_pin_is_malformed_to_the_checker(root, run) == rel
    line = pin_line_for(run["spec_arg"], run["pull_arg"], h)[1].decode("utf-8")  # the trap's line
    assert PIN_LINE_RX.match(line) and not PIN_LINE_RX.fullmatch(line), line  # precondition: only a prefix is a pin
    assert trap["forged"] == fx["forged"] == {"codes": ["PULL_PIN_MALFORMED"], "pin_path": None}


def test_c_dash_09_whitespace_at_either_end_of_the_path_is_refused_never_pinned_as_another_file(baseline, writer_baseline, tmp_path):
    """@claim C-DASH-09, C-DASH-10 — C-DASH-09 r: whitespace at an end of the path only (a trailing or a leading
    space, a trailing tab, a tab before the folder, a trailing CR, a trailing or a leading newline, a trailing
    U+00A0, a trailing U+2028, a leading U+3000). §0.5's regex fully matches each pin line, with group 1 not the
    path, so a guard that asks the regex alone passes it. Expected: exit 1, the seven keys with reason
    path_not_pinnable, bytes identical, the checker still PULL_UNPINNED; the identical object under --check at
    0o444; the forged line reads as the pin of another file (exactly one PULL_MISSING on line 2 naming the
    absent file that the line names) or splits at the newline ([PULL_PIN_MALFORMED line 2]). RED in round 2
    (the writer inserted these lines, and the read-only oracle failed on the changed spec); GREEN since the
    writer took up the read-back rule."""
    assert_baseline(baseline)
    assert_writer_baseline(writer_baseline)
    fx = fixture("C-DASH-09")["path_whitespace_at_the_ends"]
    seen = set()
    for case in fx["cases"]:
        root = tmp_path / case["name"]
        root.mkdir()
        p, run = run_writer_case(root, case)
        rel = pin_path_of(run)
        h = sha256(run["rec_bytes"])
        core = rel.strip()
        m = PIN_LINE_RX.fullmatch(pin_line_for(run["spec_arg"], run["pull_arg"], h)[1].decode("utf-8"))
        assert core != rel and not any(ch.isspace() for ch in core), repr(rel)  # precondition: the ends only
        assert m and m.group(1) == core != rel, (repr(rel), m and m.group(1))  # precondition: the regex passes it
        assert path_cannot_be_pinned(rel) and not reads_back(rel, h), repr(rel)
        want = case["forged"]
        assert ("\n" in rel) is (want["codes"] == ["PULL_PIN_MALFORMED"]) and want["pin_path"] in (None, core), (repr(rel), want)
        assert_refused_in_both_modes(root, p, run)
        assert assert_forged_verdict(root, run, want) == rel
        seen.add(("leading" if rel[0].isspace() else "trailing", want["codes"][0]))
    assert seen == {(end, code) for end in ("leading", "trailing") for code in ("PULL_MISSING", "PULL_PIN_MALFORMED")}, sorted(seen)
    assert {ch for c in fx["cases"] for ch in c["pull_name"] if ch.isspace()} >= {" ", "\t", "\r", "\n", "\u00a0", "\u2028", "\u3000"}


def test_c_dash_09_a_path_holding_an_open_html_comment_is_refused_never_pinned_as_an_inert_line(baseline, writer_baseline, tmp_path):
    """@claim C-DASH-09, C-DASH-10 — C-DASH-09 s: a `<!--` with no `-->` after the last one in the path
    (`a<!--b.json`, `rec<!--/G_pull.json`, `a<!--x-->b<!--c.json`). The pin line is well-formed to §0.5's regex
    with group 1 the path, yet inert (§0.3): the checker would see no pin, and every later line turns inert.
    Expected: exit 1, the seven keys with reason path_not_pinnable, bytes identical, the checker still
    PULL_UNPINNED; the identical object under --check at 0o444 and on a plain rerun; the forged line makes the
    checker exit 2 zero_requirements. Contrast `a<!--x-->b.json` (the comment closes on the line): inserted,
    the checker then exits 0, a rerun at 0o444 says unchanged with the same sha256 (a guard that refuses every
    `<!--` fails here). RED in round 2 (the writer inserted the inert line); GREEN since the writer took up
    the read-back rule."""
    assert_baseline(baseline)
    assert_writer_baseline(writer_baseline)
    fx = fixture("C-DASH-09")["path_opens_html_comment"]
    for case in fx["cases"]:
        root = tmp_path / case["name"]
        root.mkdir()
        p, run = run_writer_case(root, case)
        rel = pin_path_of(run)
        h = sha256(run["rec_bytes"])
        line = pin_line_for(run["spec_arg"], run["pull_arg"], h)[1].decode("utf-8")
        m = PIN_LINE_RX.fullmatch(line)
        assert opens_comment(rel) and not any(ch.isspace() for ch in rel), repr(rel)  # precondition
        assert m and m.group(1) == rel and inert_flags([line]) == [True], line  # well-formed, yet inert
        assert path_cannot_be_pinned(rel) and not reads_back(rel, h), repr(rel)
        obj = assert_refused_in_both_modes(root, p, run)
        again = run_checked(root, run["argv"], run["cwd"], script=WRITER)
        assert parse_writer(again) == obj and spec_bytes_now(run) == run["before"], (parse_writer(again), obj)
        assert case["forged"] == {"exit": 2, "error_prefix": "zero_requirements"}, case["forged"]
        assert assert_forged_verdict(root, run, case["forged"]) == rel
    contrast = fx["pinnable_contrast"]
    root = tmp_path / contrast["name"]
    root.mkdir()
    p, run = run_writer_case(root, contrast)
    rel = pin_path_of(run)
    assert "<!--" in rel and not path_cannot_be_pinned(rel) and reads_back(rel, sha256(run["rec_bytes"])), repr(rel)
    first = assert_writer_case(root, p, run, contrast)
    assert first["action"] == "inserted", first
    written = run["spec_path"].read_bytes()
    with readonly_spec(run, True):
        again = run_checked(root, run["argv"], run["cwd"], script=WRITER)
    obj = parse_writer(again)
    assert again.returncode == 0 and obj["action"] == "unchanged" and obj["sha256"] == first["sha256"], obj
    assert run["spec_path"].read_bytes() == written


def test_c_dash_09_refusals_answer_in_one_order_and_only_a_spec_past_all_four_reaches_the_plan(baseline, writer_baseline, tmp_path):
    """@claim C-DASH-09, C-DASH-10 — C-DASH-09 t: when several refusals apply, the first of pin_duplicate,
    record_invalid, no_header, path_not_pinnable wins, and only a spec past all four reaches the plan. For each
    case of the refusal_order sub-list the test recomputes which steps apply (non-inert candidates and headers,
    the checker's own stage V on the record, the read-back rule, this file's oracle) and checks them against
    the fixture's `applies`; the writer answers applies[0] with the seven keys, bytes identical, the checker's
    verdict on the untouched S as named, the identical object in the other mode (S at 0o444) and on a plain
    rerun. With p's decided_after_no_header_before_plan cases, every ordered pair of steps meets in a case
    where the earlier one wins (pin_duplicate and the plan cannot meet: the plan needs at most one candidate).
    A writer that checks the path first when a header exists, no_header before pin_duplicate, the record before
    pin_duplicate, or no_header only for an unpinned spec (so the one pin of a spec with no header gets
    replaced) fails here."""
    assert_baseline(baseline)
    assert_writer_baseline(writer_baseline)
    fx = fixture("C-DASH-09")["refusal_order"]
    assert fx["order"] == REFUSAL_ORDER, "fixture precondition: the order the claims state"
    met = set()
    for case in fx["cases"]:
        root = tmp_path / case["name"]
        root.mkdir()
        p, run = run_writer_case(root, case)
        applies = steps_that_apply(root, run)
        assert applies == case["applies"] and len(applies) >= 2, (case["name"], applies, case["applies"])
        assert case["expect_reason"].split(":", 1)[0] == applies[0] != "plan", (case["expect_reason"], applies)
        obj = assert_refused_before_plan(root, p, run, case)
        again = run_checked(root, run["argv"], run["cwd"], script=WRITER)
        assert parse_writer(again) == obj and spec_bytes_now(run) == run["before"], (parse_writer(again), obj)
        met |= {(applies[0], later) for later in applies[1:]}
    for case in fixture("C-DASH-09")["path_not_pinnable"]["decided_after_no_header_before_plan"]["cases"]:
        root = tmp_path / ("p_" + case["name"])
        root.mkdir()
        run = materialize_writer(root, case)  # these run in the p test; here they only add their pairs
        applies = steps_that_apply(root, run)
        assert applies[0] == case["expect_reason"] and len(applies) >= 2, (case["name"], applies)
        met |= {(applies[0], later) for later in applies[1:]}
    want = {(a, b) for i, a in enumerate(REFUSAL_ORDER) for b in REFUSAL_ORDER[i + 1:]} - {("pin_duplicate", "plan")}
    assert met >= want, sorted(want - met)
