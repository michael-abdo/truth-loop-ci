"""Tests for gate_phase.py `--pin-input` (truth-loop v2, build step 7, round 3: spec revision 2, R-GATE-12).

Claim: docs/specs/gate-phase-claims.md, C-GATE-28 alone. Every test names C-GATE-28 in its name and carries an
`@claim C-GATE-28` tag; the known-bad descriptor is fixtures/known-bad/C-GATE-28.pin-input.json (claims §5: the setup
verb `{"pinspec": <body named in claims 0.5>}` writes docs/specs/a.md and the pull record PULL).

Shared helpers come from test_gate_phase.py beside this file, imported and never copied or edited: the Site world under
tmp_path, the driver command line, the 0.1 oracle arithmetic, the two ledger stores read back by the test (E2),
ledger.py as its own `python3 -I` oracle subprocess, and the usage-refusal check with the missing-script trap of 0.6.
New here: `assert_k13` (claims §5: the K13 key set plus `error` and/or `pin`, with the value rules of 0.3), the pin
setup verbs, and the readers for `expect.pin` (compared whole) and the pin-extended `expect.inputs_oracle`.

Evidence (claims 0.6): E1 (the exit code) and E3 (stdout parsed whole) from a separate `[sys.executable, "-I",
SCRIPT, ...]` process; E2 (the jsonl bytes and the sqlite `gate` table read back here) for every row; expected rows and
digests from the bytes this test wrote (hashlib, the 0.1 formula), the pull record's digest from the text constant
PULL itself; oracle rows and resume answers from ledger.py run as its own subprocess on a copy of G taken before the
driver runs (R17). Nothing here imports the driver or ledger.py.

Colour today (claims 0.6 Round-3 rule): gate_phase.py still implements revision 1 and its parser knows no
`--pin-input`, so every run case is RED today on a usage refusal (stdout 0 bytes, exit 2) before any value is
compared; each case's `red_reason` names what the build must add beyond the key set. The refusal cases j2, p and p2
are GREEN today by accident (an unknown flag is refused too), and the B_o text tests over dashboard_match.py are GREEN
(the checker's rule reads as the claim states it).

Overrides for the mutation sweep (claims §2): GATE_PHASE_SCRIPT (read by test_gate_phase.py) points every driver run
at a copy of the driver (keep its name gate_phase.py, with ledger.py beside it); GATE_PHASE_DASHBOARD_MATCH points the
B_o text tests at a copy of the checker.
"""
import ast
import json
import os
import sys

import pytest

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)

import test_gate_phase as tg  # noqa: E402  (shared helpers; this file never edits them)

# pytest fixtures shared with the locked module: one fresh Site per test, and the suite-wide guard that the plugin's
# own ledger never changes while these tests run
site = tg.site
plugin_ledger_untouched = tg.plugin_ledger_untouched

DASHBOARD_MATCH = os.environ.get("GATE_PHASE_DASHBOARD_MATCH") or os.path.join(HERE, "dashboard_match.py")
DESCRIPTOR = os.path.join(tg.FIX, "C-GATE-28.pin-input.json")

K13 = tg.K12 | {"mode"}
MODES = ("checker", "inspection", "resume-only")
PIN_KEYS = frozenset({"spec", "path", "added", "reason"})
# re-pinned by the round-5 retire commit (claims round-4 row `PIN_REASONS`; R-GATE-12, revision 7: `unreadable` joins)
PIN_REASONS = (None, "unpinned", "multiple", "malformed", "missing", "outside", "unreadable")

# ---- claims 0.5: the pin bodies, the pull records and their digests (computed here from the text constants) ----------
SPEC_A, SPEC_B = "docs/specs/a.md", "docs/specs/b.md"
PULL_A, PULL_B = "docs/specs/pulls/a.json", "docs/specs/pulls/b.json"
PULL_TEXT, PULL_B_TEXT = '{"rows": 1}\n', '{"rows": 2}\n'
PULLSHA = tg.sha256_bytes(PULL_TEXT.encode("utf-8"))
PULLSHA_B = tg.sha256_bytes(PULL_B_TEXT.encode("utf-8"))


def PINLINE(path, sha):
    return f"> pull: {path} sha256:{sha}"


PIN_OK = "# A\n\n" + PINLINE("pulls/a.json", PULLSHA) + "\n"
BODIES = {
    "PIN_OK": PIN_OK,
    "PIN_NONE": "# A\n\nbody\n",
    "PIN_TWO": PIN_OK + PINLINE("pulls/a.json", PULLSHA) + "\n",
    "PIN_MALFORMED": "# A\n\n> pull: pulls/a.json\n",
    "PIN_MISSING": "# A\n\n" + PINLINE("pulls/none.json", PULLSHA) + "\n",
    "PIN_OUTSIDE": "# A\n\n" + PINLINE("../../../outside.json", PULLSHA) + "\n",
    "PIN_FENCED": "# A\n\n" + "```\n" + PINLINE("pulls/a.json", PULLSHA) + "\n```\n",
    "PIN_COMMENTED": "# A\n\n<!-- " + PINLINE("pulls/a.json", PULLSHA) + " -->\n",
    "PIN_COMMENTED2": "# A\n\n<!--\n" + PINLINE("pulls/a.json", PULLSHA) + "\n-->\n",
    "PIN_ABS": "# A\n\n" + PINLINE("/pulls/a.json", PULLSHA) + "\n",
    "PIN_DRIFT": PIN_OK.replace(PULLSHA, "0" * 64),
}
PINSPEC_B = "# B\n\n" + PINLINE("pulls/b.json", PULLSHA_B) + "\n"


# ---- the descriptor ---------------------------------------------------------------------------------------------------
def descriptor():
    with open(DESCRIPTOR, encoding="utf-8") as f:
        return json.load(f)


def pin_cases():
    return descriptor()["cases"]


def text_cases():
    return descriptor()["text_cases"]


def pin_expand(site, value):
    """The shared placeholders ($PY, $PYBASE, $SENTINEL, $REPO, $OUTSIDE, ...), the two digests of 0.5 and $FOLDER, the
    basename of G (a pin that leaves G and comes back by the repo's own name must not hard-code the harness's name)."""
    value = site.expand(value)

    def sub(v):
        if isinstance(v, str):
            return (v.replace("$PULLSHA_B", PULLSHA_B).replace("$PULLSHA", PULLSHA)
                    .replace("$FOLDER", os.path.basename(site.repo)))
        if isinstance(v, list):
            return [sub(x) for x in v]
        if isinstance(v, dict):
            return {k: sub(x) for k, x in v.items()}
        return v

    return sub(value)


def apply_pin_setup(site, step):
    """claims §5 round 3: `pinspec` writes docs/specs/a.md (a body named in 0.5) and PULL; `pinspec_text` writes a
    body given by the case (and PULL); `pinspec_latin1` writes a body given by the case as latin-1 bytes (so U+00FF
    becomes the one byte 0xFF, which is no valid UTF-8; and PULL); `pinspec_b` writes PINSPEC_B and PULL_B; `remove`
    deletes one path. Every other verb is the shared harness's (write, mkdir, symlink, write_outside, ...)."""
    if "pinspec" in step:
        tg.write_file(site.path(SPEC_A), BODIES[step["pinspec"]])
        tg.write_file(site.path(PULL_A), PULL_TEXT)
    elif "pinspec_text" in step:
        tg.write_file(site.path(SPEC_A), step["pinspec_text"])
        tg.write_file(site.path(PULL_A), PULL_TEXT)
    elif "pinspec_latin1" in step:
        spec = site.path(SPEC_A)
        os.makedirs(os.path.dirname(spec), exist_ok=True)
        with open(spec, "wb") as f:
            f.write(step["pinspec_latin1"].encode("latin-1"))
        tg.write_file(site.path(PULL_A), PULL_TEXT)
    elif "pinspec_b" in step:
        assert step["pinspec_b"] == "PINSPEC_B", step
        tg.write_file(site.path(SPEC_B), PINSPEC_B)
        tg.write_file(site.path(PULL_B), PULL_B_TEXT)
    elif "remove" in step:
        os.remove(site.path(step["remove"]))
    else:
        site.apply_setup(step)


# ---- the K13 object (claims 0.3, §5 `assert_k13`) ------------------------------------------------------------------------
def assert_pin_shape(p):
    assert isinstance(p, dict) and set(p) == PIN_KEYS, p
    assert isinstance(p["spec"], str) and p["spec"], p
    assert p["path"] is None or isinstance(p["path"], str), p
    assert isinstance(p["added"], bool) and p["reason"] in PIN_REASONS, p
    assert p["added"] is (p["reason"] is None), p
    assert not p["added"] or isinstance(p["path"], str), p


def assert_k13(obj, with_error, with_pin):
    """The K13 key set (revision 2: the round-1 twelve + `mode`), plus `error` on an error object and `pin` on a
    `--pin-input` run, nothing else; and the value rules of 0.3."""
    expected = K13 | ({"error"} if with_error else set()) | ({"pin"} if with_pin else set())
    assert set(obj) == expected, ("extra keys", sorted(set(obj) - expected), "missing keys", sorted(expected - set(obj)))
    assert obj["mode"] in MODES, obj["mode"]
    assert isinstance(obj["skipped"], bool) and isinstance(obj["ok"], bool), obj
    assert isinstance(obj["exit"], int) and not isinstance(obj["exit"], bool), obj
    assert obj["status"] in ("pass", "fail", None), obj["status"]
    assert obj["ok"] is (obj["skipped"] is True or obj["status"] == "pass"), obj
    assert not (obj["status"] == "fail" and obj["ok"]) and not ("error" in obj and obj["ok"]), obj
    if "error" in obj:
        assert obj["exit"] == 2, obj
    elif obj["status"] == "fail":
        assert obj["exit"] == 1, obj
    else:
        assert obj["exit"] == 0, obj
    assert isinstance(obj["inputs"], list), obj["inputs"]
    for r in obj["inputs"]:
        assert isinstance(r, dict) and set(r) == {"path", "sha256"} and tg.HEX64.match(r["sha256"]), r
    assert [r["path"] for r in obj["inputs"]] == sorted({r["path"] for r in obj["inputs"]}), obj["inputs"]
    assert obj["input_hash"] is None or tg.HEX64.match(obj["input_hash"]), obj["input_hash"]
    assert obj["resume"] is None or isinstance(obj["resume"], dict), obj["resume"]
    assert obj["checker"] is None or isinstance(obj["checker"], dict), obj["checker"]
    assert obj["row_id"] is None or (isinstance(obj["row_id"], int) and not isinstance(obj["row_id"], bool)), obj
    assert obj["report_bytes"] is None or isinstance(obj["report_bytes"], int), obj
    if with_error:
        assert isinstance(obj["error"], str) and ": " in obj["error"], obj["error"]
        assert tg.TOKEN.match(obj["error"].split(":", 1)[0]), obj["error"]
        assert obj["status"] is None and obj["row_id"] is None and obj["checker"] is None, obj
    if with_pin and obj["pin"] is not None:
        for p in (obj["pin"] if isinstance(obj["pin"], list) else [obj["pin"]]):
            assert_pin_shape(p)


def parse_driver_object(proc):
    """E3: stdout is one JSON object. A refusal (stdout 0 bytes) fails here, naming the exit and the stderr tail."""
    assert proc.stdout.strip(), (f"no JSON object on stdout: exit {proc.returncode}, the driver refused the command "
                                 f"line: {tg.stderr_text(proc)[-240:]!r}")
    return tg.parse_one_object(proc.stdout)


def drive13(site, flags, checker):
    """One `--pin-input` run with the universal checks: one K13 + pin object, the exit code echoed in it, mode checker,
    TREE(G), the input mtimes and the empty directories untouched. Returns the shared Outcome."""
    before = site.snapshot()
    proc, wall, tail = site.run(flags, checker=checker)
    obj = parse_driver_object(proc)
    after = site.assert_untouched(before)
    assert_k13(obj, "error" in obj, with_pin=True)
    assert obj["exit"] == proc.returncode, (obj["exit"], proc.returncode, tg.stderr_text(proc)[-300:])
    assert obj["mode"] == "checker", obj["mode"]
    return tg.Outcome(proc, wall, obj, tail, before, after)


def row_minus_id_at(rec):
    return {k: v for k, v in rec.items() if k not in ("id", "at")}


# ---- the case protocol ---------------------------------------------------------------------------------------------------
def run_pin_case(site, raw):
    """Setup, the oracles (fixed before the driver runs), one driver run, then every value the case names."""
    case = pin_expand(site, raw)
    exp = case["expect"]
    for step in case.get("setup", []):
        apply_pin_setup(site, step)
    flags, tail = case["flags"], case.get("checker")
    stage = tg.case_stage(flags)

    names = exp.get("inputs_oracle")
    digest = rows = None
    if names is not None:
        digest, rows = tg.oracle_inputs(site.repo, names)
        assert digest is not None, f"oracle broken: an expected input is no regular file: {names}"
        assert [r["path"] for r in rows] == sorted(set(names)), (names, rows)
    for path, sha in exp.get("pull_rows", {}).items():
        # the bytes on disk are the bytes the test wrote: PULL's digest comes from the text constant itself
        assert rows is not None and {"path": path, "sha256": sha} in rows, ("oracle broken", path, sha, rows)
    copy = tg.take_copy(site) if ("row_equals_ledger_gate" in exp or exp.get("resume_oracle")) else None
    resume_want = None
    if exp.get("resume_oracle"):
        resume_want = tg.resume_on(copy, "acme", stage, names, site.repo)
        assert resume_want is not None and resume_want["skip"] is False, ("oracle broken", resume_want)

    cmd = site.driver_cmd(flags, checker=tail, inspection=case.get("inspection"))
    before = site.snapshot()
    proc, wall = site.run_driver(cmd)
    after = site.snapshot()
    out = tg.Outcome(proc, wall, None, list(tail) if tail is not None else None, before, after)

    if exp.get("stdout_empty"):
        tg.check_refusal(site, out, case)
        return None

    obj = parse_driver_object(proc)
    out.obj = obj
    site.assert_untouched(before)
    with_error = "error_prefix" in exp
    assert_k13(obj, with_error, with_pin=True)
    assert obj["mode"] == "checker", obj["mode"]
    assert proc.returncode == obj["exit"] == exp["exit"], (proc.returncode, obj["exit"], exp["exit"],
                                                         tg.stderr_text(proc)[-300:])
    assert obj["pin"] == exp["pin"], ("pin", obj["pin"], "expected", exp["pin"])
    assert obj["status"] == exp["status"], (obj["status"], exp["status"])
    assert obj["ok"] is exp["ok"] and obj["skipped"] is exp["skipped"], obj
    assert os.path.exists(site.sentinel) is bool(exp.get("sentinel")), ("the checker ran" if exp.get("sentinel")
                                                                       else "no checker may run", obj)
    rec = None
    if with_error:
        assert obj["error"].startswith(exp["error_prefix"]), (obj["error"], exp["error_prefix"])
        assert tg.rows_added(out) == (0, 0), tg.rows_added(out)
        assert after["jsonl"] == before["jsonl"], "ledger bytes changed on an error object"
    else:
        rec = tg.expect_row(site, out, exp["status"], exp["exit"], row_id=1)  # ROW(1): one run on a fresh G
        assert obj["checker"]["argv"] == out.tail and obj["checker"]["exit"] == exp["checker_exit"], obj["checker"]
    if rows is not None:
        assert obj["inputs"] == rows, ("inputs", obj["inputs"], "oracle", rows)
        assert obj["input_hash"] == digest, ("input_hash", obj["input_hash"], "oracle", digest)
        if rec is not None:
            assert json.loads(rec["inputs"]) == rows and rec["input_hash"] == digest, rec
    for path, sha in exp.get("pull_rows", {}).items():
        assert {"path": path, "sha256": sha} in obj["inputs"], (path, sha, obj["inputs"])
    if resume_want is not None:
        assert obj["resume"] == resume_want, ("resume", obj["resume"], "ledger.py resume", resume_want)
    if "row_equals_ledger_gate" in exp:
        want = exp["row_equals_ledger_gate"]
        tg.ledger_gate_row(copy, stage, want["status"], want["checker"], names, want["report"])
        rec_o = tg.gate_records(copy)[-1][1]
        assert row_minus_id_at(rec) == row_minus_id_at(rec_o), ("driver row", rec, "ledger.py gate row", rec_o)
        row_d, row_o = tg.sqlite_gate_rows(site.repo)[-1], tg.sqlite_gate_rows(copy)[-1]
        assert row_minus_id_at(row_d) == row_minus_id_at(row_o), (row_d, row_o)
    return obj


@pytest.mark.parametrize("case", pin_cases(), ids=tg.case_ids)
def test_C_GATE_28_pin_input_cases(site, case):
    """@claim C-GATE-28 — `--pin-input <spec>` in checker mode: the spec joins the input set; its pull pin is read under
    the checker's line rule (fences and comments inert, the candidate and well-formed regexes, isabs); a well-formed
    pin naming a regular file inside the repo adds that file under its normalized name, relative to the spec's folder;
    every other reading adds nothing and says why (`unpinned`, `multiple`, `malformed`, `missing`, `outside`); `pin`
    is compared whole; `inputs` and `input_hash` equal the oracle the test computes from the bytes it wrote; the row
    equals ledger.py gate's row over the same set; status and exit follow the checker's exit alone (SENTINEL proves
    the checker ran); the flag outside the repo or outside checker mode is a usage refusal; an error object carries
    `pin` (null before the spec was read, the reading after). Colour per case in the descriptor (`today`)."""
    run_pin_case(site, case)


def test_C_GATE_28_o_resume_identity_includes_the_pull_record(site):
    """@claim C-GATE-28 (o) sequence — PIN_OK + OK lands row 1 (pass); the same line again is the skip object, `pin` =
    the (a) object, its resume equal to ledger.py resume on a copy of G over the spec and the pull record; then PULL
    changes by one byte (the pin text unchanged) and the same line runs again: skipped false, resume.reason `inputs
    changed`, resume.changed == [docs/specs/pulls/a.json], row 2, its inputs carrying the new bytes' digest. A driver
    that hashes the pull record from the pin's text, or leaves it out of the resume identity, skips the third run.
    today: RED (usage refusal: the parser knows no `--pin-input`; beyond K13 the pulled record must enter the resume
    identity)."""
    seq = pin_expand(site, descriptor()["sequence"]["o_resume_identity"])
    for step in seq["setup"]:
        apply_pin_setup(site, step)
    flags, checker, names, pin = seq["flags"], seq["checker"], seq["inputs"], seq["pin"]
    digest1, rows1 = tg.oracle_inputs(site.repo, names)
    assert digest1 is not None and {"path": PULL_A, "sha256": PULLSHA} in rows1, ("oracle broken", rows1)

    first = drive13(site, flags, checker)
    rec1 = tg.expect_row(site, first, "pass", 0, row_id=1)
    assert first.obj["pin"] == pin, first.obj["pin"]
    assert first.obj["inputs"] == rows1 and first.obj["input_hash"] == digest1, first.obj
    assert json.loads(rec1["inputs"]) == rows1 and rec1["input_hash"] == digest1, rec1

    want2 = tg.resume_on(tg.take_copy(site), "acme", "spec", names, site.repo)
    assert want2 is not None and want2["skip"] is True and want2["gate_id"] == 1, ("oracle broken", want2)
    second = drive13(site, flags, checker)
    tg.expect_skip(site, second)
    assert second.obj["pin"] == pin, second.obj["pin"]
    assert second.obj["inputs"] == rows1 and second.obj["input_hash"] == digest1, second.obj
    assert second.obj["resume"] == want2, (second.obj["resume"], want2)

    new = seq["pull_after"]
    assert len(new) == len(PULL_TEXT) and sum(a != b for a, b in zip(new, PULL_TEXT)) == 1, "one byte must differ"
    tg.write_file(site.path(PULL_A), new)
    digest3, rows3 = tg.oracle_inputs(site.repo, names)
    new_sha = tg.sha256_bytes(new.encode("utf-8"))
    assert digest3 not in (None, digest1) and {"path": PULL_A, "sha256": new_sha} in rows3, ("oracle broken", rows3)
    want3 = tg.resume_on(tg.take_copy(site), "acme", "spec", names, site.repo)
    assert want3 is not None and want3["reason"] == "inputs changed", ("oracle broken", want3)

    third = drive13(site, flags, checker)
    assert third.obj["skipped"] is False, ("the pull record's new bytes were not seen", third.obj["resume"])
    assert third.obj["resume"]["reason"] == "inputs changed", third.obj["resume"]
    assert third.obj["resume"]["changed"] == seq["changed"], third.obj["resume"]
    assert third.obj["resume"] == want3, (third.obj["resume"], want3)
    rec3 = tg.expect_row(site, third, "pass", 0, row_id=2)
    assert third.obj["pin"] == pin, third.obj["pin"]
    assert third.obj["inputs"] == rows3 and third.obj["input_hash"] == digest3, third.obj
    assert json.loads(rec3["inputs"]) == rows3 and rec3["input_hash"] == digest3, rec3


# ---- B_o: the checker's rule pinned as text (claims C-GATE-28 B_o) ----------------------------------------------------
PIN_CANDIDATE_LITERAL = r"^\s*>\s*pull\s*:"
PIN_WELL_FORMED_LITERAL = r"^\s*>\s*pull:\s*(\S+)\s+sha256:([0-9a-f]{64})\s*$"
FENCE_TUPLE_TEXT = '("```", "~~~")'
REGEX_LITERALS = (("candidate regex", PIN_CANDIDATE_LITERAL), ("well-formed regex", PIN_WELL_FORMED_LITERAL))
# The module-level name each literal binds to: the candidate regex counts the pins, the well-formed regex reads the one.
# Swapping the two names keeps both literals in the text and in `re.compile` calls, so the names are pinned too.
REGEX_NAMES = {"candidate regex": "PIN_CANDIDATE_RX", "well-formed regex": "PIN_RX"}

# The line rule, as the checker's own statements. Each text is the `ast.unparse` of ONE statement (a compound one whole,
# body included), found by walking the function's tree, so a comment or a string holding the same words never counts.
#   SPLIT_RULE heads split_lines: the bytes decoded as utf-8 with errors="replace", then cut on "\n" alone (no BOM
#   strip, no splitlines).
#   SCAN_RULE heads scan's loop, and its ORDER is the precedence: the open-comment state first, then the fence toggle on
#   either marker after any indent, then fenced lines, then the LAST `<!--` of a line decides whether a comment opens,
#   an opener line stays inert, and every other line is live (`inert.append(False)`).
#   RUN_RULE and RUN_TESTS sit in run: inert lines never become candidates, a candidate is a line the candidate regex
#   matches (the count of pins), the well-formed regex reads the one candidate, and its name joins the spec's directory
#   and normalizes.
# The CR strip after the split stays unpinned on purpose: it has no pin consequence (the well-formed regex's `\s*$`
# takes a CR), so a mutant of it would be one no run case can tell from the original.
SPLIT_RULE = (
    ("decode", "text = data.decode('utf-8', errors='replace')"),
    ("line split", "lines = text.split('\\n')"),
)
SCAN_RULE = (
    ("comment-close line", "if comment:\n    inert.append(True)\n    comment = '-->' not in line\n    continue"),
    ("fence toggle", "if line.lstrip().startswith(('```', '~~~')):\n    fenced = not fenced\n"
                     "    inert.append(True)\n    continue"),
    ("fenced inert", "if fenced:\n    inert.append(True)\n    continue"),
    ("opener position", "start = line.rfind('<!--')"),
    ("opener close test", "comment = start >= 0 and '-->' not in line[start + 4:]"),
    ("opener line inert", "if comment:\n    inert.append(True)\n    continue"),
    ("live line", "inert.append(False)"),
)
RUN_RULE = (
    ("candidates skip inert lines", "if inert[n - 1]:\n    continue"),
    ("candidate lines", "if PIN_CANDIDATE_RX.match(line):\n    pins.append((n, line))"),
    ("well-formed match", "m = PIN_RX.match(text)"),
    ("pin name join", "pull_path = os.path.normpath(os.path.join(os.path.dirname(spec_path), m.group(1)))"),
)
RUN_TESTS = (
    ("unpinned test", "not pins"),
    ("multiple test", "len(pins) > 1"),
    ("malformed test", "not m or os.path.isabs(m.group(1))"),
)


def function_named(mod, name):
    return next((n for n in ast.walk(mod) if isinstance(n, ast.FunctionDef) and n.name == name), None)


def head_problems(where, body, rules):
    """The statements at the head of `body`, in order, against `rules`: one named problem per statement that reads
    differently (a missing, moved or rewritten statement also shifts the ones after it)."""
    problems = []
    for i, (label, want) in enumerate(rules):
        got = ast.unparse(body[i]) if i < len(body) else "(nothing)"
        if got != want:
            problems.append(f"{label}: {where} reads {got!r} at statement {i + 1}, the rule needs {want!r}")
    return problems


def line_rule_problems(mod):
    """What the checker's code lacks of the line rule (split_lines, scan, run); [] = it reads as the claim states."""
    problems = []
    fn = function_named(mod, "split_lines")
    if fn is None:
        problems.append("decode: split_lines is gone from the checker's code")
    else:
        problems += head_problems("split_lines", fn.body, SPLIT_RULE)
    fn = function_named(mod, "scan")
    loop = next((n for n in ast.walk(fn) if isinstance(n, ast.For)), None) if fn is not None else None
    if loop is None:
        problems.append("comment-close line: scan has no loop in the checker's code")
    else:
        problems += head_problems("scan's loop", loop.body, SCAN_RULE)
    fn = function_named(mod, "run")
    if fn is None:
        problems.append("candidates skip inert lines: run is gone from the checker's code")
    else:
        statements = {ast.unparse(n) for n in ast.walk(fn) if isinstance(n, ast.stmt)}
        tests = {ast.unparse(n.test) for n in ast.walk(fn) if isinstance(n, ast.If)}
        problems += [f"{label}: run holds no statement reading {want!r}"
                     for label, want in RUN_RULE if want not in statements]
        problems += [f"{label}: run holds no `if` test reading {want!r}"
                     for label, want in RUN_TESTS if want not in tests]
    return problems


def checker_rule_problems(text):
    """What the checker's text lacks of the rule C-GATE-28 states: the two regex literals verbatim (as text, and as the
    exact string handed to a `re.compile` call), the `isabs` token (and an isabs call in the code), the fence tuple
    verbatim (and as a tuple in the code), and the line rule's statements (SPLIT_RULE, SCAN_RULE in order, RUN_RULE,
    RUN_TESTS) read from the code's tree. [] = the rule stands as the claim states it."""
    problems = []
    for label, lit in REGEX_LITERALS:
        if lit not in text:
            problems.append(f"{label}: the literal {lit} is not in the checker's text")
    if "isabs" not in text:
        problems.append("isabs: the token is not in the checker's text")
    if FENCE_TUPLE_TEXT not in text:
        problems.append(f"fence tuple: {FENCE_TUPLE_TEXT} is not in the checker's text")
    try:
        mod = ast.parse(text)
    except SyntaxError as e:
        return problems + [f"syntax error (an unrelated problem, never a named kill): {e}"]
    compiled = set()
    for node in ast.walk(mod):
        if (isinstance(node, ast.Call) and tg.dotted(node.func) == "re.compile" and node.args
                and isinstance(node.args[0], ast.Constant) and isinstance(node.args[0].value, str)):
            compiled.add(node.args[0].value)
    for label, lit in REGEX_LITERALS:
        if lit not in compiled:
            problems.append(f"{label}: no re.compile call holds exactly {lit}")
    bound = {}
    for node in mod.body:
        if (isinstance(node, ast.Assign) and len(node.targets) == 1 and isinstance(node.targets[0], ast.Name)
                and isinstance(node.value, ast.Call) and tg.dotted(node.value.func) == "re.compile"
                and node.value.args and isinstance(node.value.args[0], ast.Constant)):
            bound[node.targets[0].id] = node.value.args[0].value
    for label, lit in REGEX_LITERALS:
        if bound.get(REGEX_NAMES[label]) != lit:
            problems.append(f"{label}: {REGEX_NAMES[label]} is not bound to re.compile({lit})")
    if not any(isinstance(n, ast.Attribute) and n.attr == "isabs" for n in ast.walk(mod)):
        problems.append("isabs: no isabs call in the checker's code")
    if not any(isinstance(n, ast.Tuple) and [getattr(e, "value", None) for e in n.elts] == ["```", "~~~"]
               for n in ast.walk(mod)):
        problems.append("fence tuple: no (```, ~~~) tuple in the checker's code")
    return problems + line_rule_problems(mod)


def test_C_GATE_28_checker_pin_regex_text_pinned():
    """@claim C-GATE-28 B_o — dashboard_match.py holds, verbatim, the candidate regex `^\\s*>\\s*pull\\s*:`, the
    well-formed regex `^\\s*>\\s*pull:\\s*(\\S+)\\s+sha256:([0-9a-f]{64})\\s*$` (each the exact literal of a re.compile
    call), the token `isabs`, the fence tuple ("```", "~~~"), and the line rule's statements as its code tree reads them
    (split_lines: utf-8 with errors="replace", then a cut on "\\n" alone; scan: the seven statements that decide
    comment, fence and opener in that order, then the live line; run: inert lines skipped, the candidate regex counts
    the pins, the well-formed regex reads the one, its name joins and normalizes), and the two regexes bound to the
    names PIN_CANDIDATE_RX and PIN_RX: the rule the driver must re-implement is the rule the checker runs, and a change
    to any statement or literal named here turns this test red before the two readings can drift (what it does not
    name, such as the CR strip, stays free to change).
    today: GREEN (the checker's text holds all of it); its teeth: the known-bad text cases below, every run."""
    problems = checker_rule_problems(tg.read_text(DASHBOARD_MATCH))
    assert problems == [], problems


@pytest.mark.parametrize("case", text_cases(), ids=tg.case_ids)
def test_C_GATE_28_checker_pin_regex_text_known_bad(case):
    """@claim C-GATE-28 B_o known-bad — each case plants one change to the checker's pin rule in a copy of
    dashboard_match.py's text (a widened or narrowed candidate regex, a 40-digit or space-tolerant well-formed regex,
    isabs dropped, the ~~~ fence dropped, the two regexes trading names, and the line rule: the first `<!--` instead
    of the last, any `-->` on the line, a swapped comment and fence order, the indent no longer stripped, an ordinary
    line marked inert, splitlines, a strict or BOM-stripping decode, inert lines kept as candidates, a changed pin
    count, an unnormalized pin name) and the B_o reader must name it; the unmutated text and the three harmless
    edits (a comment appended, the CR strip dropped, the header text rewritten) must read clean. today: GREEN (the
    reader catches every planted change and none of the harmless ones)."""
    text = tg.read_text(DASHBOARD_MATCH)
    if case["mutate"] is not None:
        text = tg.mutate_text(text, case["mutate"])
    problems = checker_rule_problems(text)
    if case["expect"].get("walk_ok"):
        assert problems == [], problems
    else:
        tg.assert_named_problem(case, problems)
