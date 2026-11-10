"""Tests for spec_check.py — the Spec box gate (truth-loop v2, build step 2).

Claims: docs/specs/spec-check-claims.md, C-SPEC-01 … C-SPEC-16. Each test names its claim in the test
name and carries an `@claim` tag; known-bad fixtures sit at fixtures/known-bad/C-SPEC-<nn>.json.
Evidence floor (claims §0.6): every run is a separate `python3 -I` subprocess started in an empty cwd;
every assertion reads the exit code AND the parsed stdout JSON; expected lines, ids, codes and digests
come from the fixture text the test wrote (R17), never from the script's output. Each case's expected
findings are the whole list: one extra or one missing finding fails the case (no subset mode). The green
§0.5 baseline is asserted before every one-change B_f (T2 guard). The variant test re-runs every C-SPEC-01
… 08 case under a random area name and 1-3 filler lines above each document's title, so a checker that
hard-codes the fixtures' area or line numbers fails; it prints its seed, and SPEC_CHECK_TEST_SEED=<seed>
replays one run. These tests were written before spec_check.py existed and read RED until it was built;
a missing script still reads RED (every exit-2 assertion parses stdout). Nothing here imports the script
in-process.
"""
import ast
import hashlib
import json
import os
import random
import re
import shutil
import subprocess
import sys

import pytest

HERE = os.path.dirname(os.path.abspath(__file__))
SCRIPT = os.path.join(HERE, "spec_check.py")
PLUGIN = os.path.abspath(os.path.join(HERE, "..", "..", ".."))
FIX = os.path.join(PLUGIN, "fixtures", "known-bad")
TIMEOUT = 20  # seconds per subprocess; a hang is a red, never a wait

TOP_KEYS = {"ok", "exit", "spec", "design", "requirement_ids", "counts", "findings"}
COUNT_KEYS = {"requirements", "definitions", "non_goals", "open_questions", "elements_defined", "elements_cited", "findings"}
EXIT2_KEYS = {"ok", "exit", "error"}
FINDING_KEYS = {"file", "line", "requirement", "code", "detail"}
RID = re.compile(r"^R-[A-Z0-9]+-[0-9]{2,}$")
HEX64 = re.compile(r"^[0-9a-f]{64}$")
# claims §0.2/§0.3 regexes, used only to cross-check the fixture text the test wrote (oracle guard)
HEADER = re.compile(r"^(#{1,6})\s+(.*\S)\s*$")
STRICT_R = re.compile(r"^R-[A-Z0-9]+-[0-9]{2,}(?![A-Za-z0-9_-])")
LOOSE_E = re.compile(r"^(?:e|el|elem|element)[-_][A-Za-z0-9_]+[-_][0-9]+", re.I)
PASS_FAIL = re.compile(r"^\s*(?:[-*+]\s+|\d+[.)]\s+)?[*_]*pass\s*/\s*fail[*_]*\s*:[*_]*\s*(.*)$", re.I)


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


# ---- running the checker -------------------------------------------------------------------------------
def run_cli(argv, cwd, env=None, timeout=TIMEOUT, isolated=True, script=SCRIPT):
    """One checker run as a separate interpreter; stdout/stderr come back as bytes."""
    cmd = [sys.executable] + (["-I"] if isolated else []) + [script] + list(argv)
    return subprocess.run(cmd, cwd=str(cwd), env=env, capture_output=True, timeout=timeout)


def parse(p):
    """E1 + E3: the stdout JSON, cross-checked against the exit code and the §0.4 key sets."""
    out = p.stdout.decode("utf-8", "replace")
    err = p.stderr.decode("utf-8", "replace")[-400:]
    assert out.strip(), f"empty stdout (exit {p.returncode}); stderr: {err!r}"
    obj = json.loads(out.strip())  # a banner line or a second object raises here
    assert isinstance(obj, dict), obj
    assert obj.get("exit") == p.returncode, (obj.get("exit"), p.returncode)
    assert obj.get("ok") is (p.returncode == 0), (obj.get("ok"), p.returncode)
    if p.returncode in (0, 1):
        assert set(obj) == TOP_KEYS, sorted(obj)
        assert set(obj["counts"]) == COUNT_KEYS, sorted(obj["counts"])
        assert all(isinstance(v, int) and not isinstance(v, bool) for v in obj["counts"].values()), obj["counts"]
        ids = obj["requirement_ids"]
        assert isinstance(ids, list) and all(isinstance(i, str) and RID.match(i) for i in ids), ids
        assert len(set(ids)) == len(ids), ids
        assert obj["counts"]["requirements"] == len(ids), (obj["counts"], ids)
        assert isinstance(obj["findings"], list) and obj["counts"]["findings"] == len(obj["findings"]), obj
        assert set(obj["spec"]) == {"path", "sha256"} and HEX64.match(obj["spec"]["sha256"]), obj["spec"]
        assert all(set(d) == {"path", "sha256"} and HEX64.match(d["sha256"]) for d in obj["design"]), obj["design"]
        assert (p.returncode == 0) == (obj["findings"] == []), obj
    elif p.returncode == 2:
        assert set(obj) == EXIT2_KEYS, sorted(obj)
        assert isinstance(obj["error"], str) and ":" in obj["error"], obj
    else:
        pytest.fail(f"exit code {p.returncode} is outside {{0, 1, 2}}: {out[:300]}")
    return obj


def materialize(tmp_path, case, relative=False):
    """Write the case's texts; return the argv and paths the run uses. Design docs: str = one file,
    list = several (None = a missing path, {"kind": "dir"|"fifo"} = that non-file), None = omit --design."""
    docs = tmp_path / "docs"
    docs.mkdir(exist_ok=True)
    cwd = tmp_path / "cwd"
    cwd.mkdir(exist_ok=True)
    kind = case.get("spec_kind", "file")
    spec_text = case.get("spec_text")
    spec = docs / "spec.md"
    if kind == "dir":
        spec.mkdir()
    elif kind == "fifo":
        os.mkfifo(spec)
    elif spec_text is None:
        spec = docs / "nope.md"
    else:
        spec.write_bytes(spec_text.encode("utf-8"))
    design = case.get("design_text")
    design_paths = []
    if isinstance(design, str):
        (docs / "design.md").write_bytes(design.encode("utf-8"))
        design_paths.append(docs / "design.md")
    elif isinstance(design, list):
        for i, d in enumerate(design, 1):
            p = docs / f"design{i}.md"
            if d is None:
                p = docs / "missing.md"
            elif isinstance(d, dict) and d.get("kind") == "dir":
                p.mkdir()
            elif isinstance(d, dict) and d.get("kind") == "fifo":
                os.mkfifo(p)
            else:
                p.write_bytes(d.encode("utf-8"))
            design_paths.append(p)
    if relative:
        run_cwd, spec_arg, design_args = docs, "./" + spec.name, ["./" + d.name for d in design_paths]
    else:
        run_cwd, spec_arg, design_args = cwd, str(spec), [str(d) for d in design_paths]
    argv = ["--spec", spec_arg]
    for d in design_args:
        argv += ["--design", d]
    argv += case.get("argv_extra", [])
    return {"argv": argv, "cwd": run_cwd, "docs": docs, "spec_path": spec, "spec_arg": spec_arg,
            "design_paths": design_paths, "design_args": design_args}


def expected_file(key, run):
    if key == "spec":
        return run["spec_arg"]
    if key == "design":
        return run["design_args"][0]
    return run["design_args"][int(key.split(":")[1])]


def text_for(key, case):
    if key == "spec":
        return case["spec_text"]
    d = case["design_text"]
    return d if isinstance(d, str) else d[0 if key == "design" else int(key.split(":")[1])]


def check_anchor(e, case):
    """Oracle guard (R17): the fixture text the test wrote must hold what the expected finding points at."""
    if e.get("line") is None:
        return
    line = text_for(e["file"], case).split("\n")[e["line"] - 1]
    code, detail = e["code"], e.get("detail") or e.get("detail_startswith") or ""
    if code in ("duplicate_id", "no_element_cited", "no_pass_fail"):
        assert line.startswith("#") and e["requirement"] in line, (e, line)
    elif code in ("multiple_pass_fail", "placeholder_pass_fail"):
        assert PASS_FAIL.match(line), (e, line)
    elif code in ("unknown_element", "uncited_element", "malformed_id", "question_without_default"):
        assert detail and detail in line, (e, line)
    elif code in ("empty_non_goals", "empty_open_questions", "duplicate_section"):
        assert line.startswith("#"), (e, line)


def finding_matches(e, g, run):
    if g.get("code") != e["code"] or g.get("line") != e.get("line") or g.get("requirement") != e.get("requirement"):
        return False
    if g.get("file") != expected_file(e["file"], run):
        return False
    if "detail" in e and g.get("detail") != e["detail"]:
        return False
    if "detail_startswith" in e and not str(g.get("detail", "")).startswith(e["detail_startswith"]):
        return False
    return True


def assert_findings(obj, case, run):
    """Whole-list comparison: code, line, requirement, file (mapped to the path passed), detail; every
    expected finding present once, nothing extra."""
    assert not {"findings_mode", "allowed_codes", "expect_code_counts"} & set(case), "every case compares the whole finding list"
    got = list(obj["findings"])
    unmatched = list(got)
    for e in case.get("expect_findings", []):
        check_anchor(e, case)
        hit = next((g for g in unmatched if finding_matches(e, g, run)), None)
        assert hit is not None, f"expected {e} (file -> {expected_file(e['file'], run)!r}); got {got}"
        unmatched.remove(hit)
    assert unmatched == [], f"unexpected extra findings: {unmatched}"


def assert_exit2(p, case):
    obj = parse(p)
    assert p.returncode == 2, (p.returncode, obj)
    prefixes = case["expect_error_prefix"]
    prefixes = [prefixes] if isinstance(prefixes, str) else prefixes
    token = obj["error"].split(":", 1)[0].strip()
    assert token in prefixes, (token, prefixes, obj["error"])
    if case.get("expect_error_contains"):
        assert case["expect_error_contains"] in obj["error"], obj["error"]
    for k in case.get("expect_absent_keys", []):
        assert k not in obj, (k, obj)
    assert not re.search(r'"ok"\s*:\s*true', p.stdout.decode("utf-8", "replace"))  # never a green token
    return obj


def assert_case(p, run, case):
    """The whole expectation of one fixture case against one run (E1 + E3)."""
    if case["expect_exit"] == 2:
        return assert_exit2(p, case)
    obj = parse(p)
    assert p.returncode == case["expect_exit"], (p.returncode, case["expect_exit"], obj)
    assert obj["spec"]["path"] == run["spec_arg"], obj["spec"]
    assert [d["path"] for d in obj["design"]] == run["design_args"], obj["design"]
    assert_findings(obj, case, run)
    if "expect_requirement_ids" in case:
        assert obj["requirement_ids"] == case["expect_requirement_ids"], obj["requirement_ids"]
    for k, v in case.get("expect_counts", {}).items():
        assert obj["counts"][k] == v, (k, obj["counts"])
    return obj


def run_case(tmp_path, case, relative=False, env=None):
    run = materialize(tmp_path, case, relative=relative)
    return run_cli(run["argv"], run["cwd"], env=env), run


# ---- the green baseline, asserted before every one-change B_f (T2 guard) ----------------------------------
@pytest.fixture(scope="session")
def baseline(tmp_path_factory):
    case = case_named("C-SPEC-09", "baseline_green")
    run = materialize(tmp_path_factory.mktemp("baseline"), case)
    return {"case": case, "run": run, "proc": run_cli(run["argv"], run["cwd"])}


def assert_baseline(b):
    """A B_f that stays red against a baseline that was never green proves nothing (claims §0.5)."""
    return assert_case(b["proc"], b["run"], b["case"])


def headers_outside_fences(text):
    """(line_no, T) for every non-inert header; T = text after the hashes with leading *, _, ` removed."""
    out, fenced = [], False
    for n, raw in enumerate(text.split("\n"), 1):
        line = raw.rstrip("\r")
        if line.lstrip().startswith("```") or line.lstrip().startswith("~~~"):
            fenced = not fenced
            continue
        if fenced:
            continue
        m = HEADER.match(line)
        if m:
            out.append((n, m.group(2).lstrip("*_`")))
    return out


def sha256_path(path):
    with open(path, "rb") as f:
        return hashlib.sha256(f.read()).hexdigest()


def tree(*roots):
    """path -> sha256 (or 'dir') for everything under the roots; the read-only oracle of C-SPEC-14."""
    out = {}
    for root in roots:
        for d, dirs, files in os.walk(root):
            for name in dirs:
                out[os.path.join(d, name)] = "dir"
            for fn in files:
                p = os.path.join(d, fn)
                try:
                    out[p] = sha256_path(p)
                except OSError:
                    out[p] = "unreadable"
    return out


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
    """Attribute, Name and imported names that hit the wanted set (the C-SPEC-15 source walk)."""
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


# ---- C-SPEC-09 baseline first: exit 0 only when every check ran clean on ≥1 requirement -------------------
def test_C_SPEC_09_baseline_green_exit_0_with_exact_counts(baseline):
    """@claim C-SPEC-09 — the §0.5 pair exits 0 with the exact counts, both ids and no findings."""
    obj = assert_baseline(baseline)
    assert obj["ok"] is True and obj["exit"] == 0
    assert obj["requirement_ids"] == ["R-ACME-01", "R-ACME-02"]
    assert obj["counts"] == {"requirements": 2, "definitions": 2, "non_goals": 1, "open_questions": 1,
                             "elements_defined": 2, "elements_cited": 2, "findings": 0}
    assert obj["findings"] == []


@pytest.mark.parametrize("case", [c for c in cases("C-SPEC-09") if c["name"] != "baseline_green"], ids=case_ids)
def test_C_SPEC_09_no_design_docs_is_a_finding_never_a_pass(baseline, tmp_path, case):
    """@claim C-SPEC-09 — --design absent ⇒ exit 1 with no_design_docs; existence stays unknown (no element findings)."""
    assert_baseline(baseline)
    p, run = run_case(tmp_path, case)
    obj = assert_case(p, run, case)
    assert obj["design"] == []
    assert not [f for f in obj["findings"] if f["code"] in ("unknown_element", "uncited_element")], obj["findings"]


# ---- C-SPEC-01 … 08: one-change B_f against the green baseline --------------------------------------------
@pytest.mark.parametrize("case", cases("C-SPEC-01"), ids=case_ids)
def test_C_SPEC_01_requirement_ids_header_defined_each_exactly_once(baseline, tmp_path, case):
    """@claim C-SPEC-01 — duplicate_id on the later header, ids deduplicated; fenced or body ids define nothing."""
    assert_baseline(baseline)
    p, run = run_case(tmp_path, case)
    obj = assert_case(p, run, case)
    if case["expect_exit"] != 2:
        assert obj["counts"]["definitions"] >= obj["counts"]["requirements"]


@pytest.mark.parametrize("case", cases("C-SPEC-02"), ids=case_ids)
def test_C_SPEC_02_near_miss_ids_are_malformed_id_findings(baseline, tmp_path, case):
    """@claim C-SPEC-02 — LOOSE-not-STRICT headers yield malformed_id on that line and define nothing."""
    assert_baseline(baseline)
    p, run = run_case(tmp_path, case)
    obj = assert_case(p, run, case)
    for f in obj["findings"]:
        if f["code"] == "malformed_id":
            assert f["requirement"] is None and f["detail"] not in obj["requirement_ids"], f


@pytest.mark.parametrize("case", cases("C-SPEC-03"), ids=case_ids)
def test_C_SPEC_03_non_goals_section_holds_a_real_entry(baseline, tmp_path, case):
    """@claim C-SPEC-03 — missing / empty / duplicate Non-goals are findings; the count is an integer."""
    assert_baseline(baseline)
    p, run = run_case(tmp_path, case)
    assert_case(p, run, case)


@pytest.mark.parametrize("case", cases("C-SPEC-04"), ids=case_ids)
def test_C_SPEC_04_every_open_question_has_a_real_default(baseline, tmp_path, case):
    """@claim C-SPEC-04 — no default / placeholder default / empty or missing section are findings; `None` is a stated empty."""
    assert_baseline(baseline)
    p, run = run_case(tmp_path, case)
    assert_case(p, run, case)


@pytest.mark.parametrize("case", cases("C-SPEC-05"), ids=case_ids)
def test_C_SPEC_05_every_requirement_cites_an_element(baseline, tmp_path, case):
    """@claim C-SPEC-05 — a block with zero CITE_E matches yields no_element_cited on its header; near-misses and fenced lines never cite."""
    assert_baseline(baseline)
    p, run = run_case(tmp_path, case)
    obj = assert_case(p, run, case)
    assert not [f for f in obj["findings"] if f["requirement"] == "R-ACME-02"], obj["findings"]  # one bad block, one finding


@pytest.mark.parametrize("case", cases("C-SPEC-06"), ids=case_ids)
def test_C_SPEC_06_cited_elements_exist_only_through_design_docs(baseline, tmp_path, case):
    """@claim C-SPEC-06 — unknown_element per (block, id) on the first citing line; the spec never defines an element."""
    assert_baseline(baseline)
    p, run = run_case(tmp_path, case)
    assert_case(p, run, case)


def test_C_SPEC_06_live_design_doc_without_element_headers_leaves_every_citation_unknown(baseline, tmp_path):
    """@claim C-SPEC-06 (B_o) — a real document that defines no E- header makes all three citations unknown_element."""
    assert_baseline(baseline)
    live = fixture("C-SPEC-06")["live"]
    design = os.path.join(PLUGIN, live["design_relpath"])
    with open(design, encoding="utf-8", errors="replace") as f:
        design_text = f.read()
    assert not [t for _, t in headers_outside_fences(design_text) if LOOSE_E.match(t)], "precondition: the live doc defines no element"
    case = {"spec_text": live["spec_text"], "design_text": None, "expect_exit": live["expect_exit"],
            "expect_findings": live["expect_findings"], "expect_counts": live["expect_counts"]}
    run = materialize(tmp_path, case)
    run["argv"] += ["--design", design]
    run["design_args"] = [design]
    p = run_cli(run["argv"], run["cwd"])
    obj = assert_case(p, run, case)
    assert obj["design"] == [{"path": design, "sha256": sha256_path(design)}]


@pytest.mark.parametrize("case", cases("C-SPEC-07"), ids=case_ids)
def test_C_SPEC_07_every_design_element_reaches_a_requirement(baseline, tmp_path, case):
    """@claim C-SPEC-07 — uncited_element anchored to the defining design doc and header line; cited-only docs add nothing."""
    assert_baseline(baseline)
    p, run = run_case(tmp_path, case)
    assert_case(p, run, case)


@pytest.mark.parametrize("case", cases("C-SPEC-08"), ids=case_ids)
def test_C_SPEC_08_exactly_one_real_pass_fail_line_per_requirement(baseline, tmp_path, case):
    """@claim C-SPEC-08 — zero → no_pass_fail; k>1 → k−1 multiple_pass_fail; placeholder content → placeholder_pass_fail."""
    assert_baseline(baseline)
    p, run = run_case(tmp_path, case)
    assert_case(p, run, case)


def pass_fail_lines_outside_fences(text):
    """1-based line numbers of every non-inert pass/fail line (claims 0.1 + 0.3), computed by the test."""
    out, fenced = [], False
    for n, raw in enumerate(text.split("\n"), 1):
        line = raw.rstrip("\r")
        if line.lstrip().startswith("```") or line.lstrip().startswith("~~~"):
            fenced = not fenced
            continue
        if not fenced and PASS_FAIL.match(line):
            out.append(n)
    return out


def later_placeholder_lines(case):
    """Expected placeholder_pass_fail lines that sit AFTER another pass/fail line of the same requirement block,
    computed from the fixture text with the 0.2/0.3 regexes (R17: never from the script's output)."""
    text = case.get("spec_text")
    if not isinstance(text, str) or case.get("expect_exit") == 2:
        return []
    req_headers = [n for n, t in headers_outside_fences(text) if STRICT_R.match(t)]
    marks = pass_fail_lines_outside_fences(text)
    out = []
    for e in case.get("expect_findings", []):
        if e["code"] != "placeholder_pass_fail" or e.get("line") is None:
            continue
        start = max((h for h in req_headers if h < e["line"]), default=0)
        if [m for m in marks if start < m < e["line"]]:
            out.append(e["line"])
    return sorted(out)


LATER_PLACEHOLDER_CASES = [c for c in cases("C-SPEC-08") if later_placeholder_lines(c)]


# an empty derived list would skip silently (pytest's empty parameter set); the sentinel row runs and fails the precondition
@pytest.mark.parametrize("case", LATER_PLACEHOLDER_CASES or [{"name": "no_later_placeholder_rows"}], ids=case_ids)
def test_C_SPEC_08_every_pass_fail_line_is_checked_for_placeholder_content(baseline, tmp_path, case):
    """@claim C-SPEC-08 — placeholder content on a pass/fail line AFTER another one in the same block (TBD, TODO, ...,
    empty; as the second or the third line; in either block; after a real line or after another placeholder) still
    yields placeholder_pass_fail on that line, beside the multiple_pass_fail the extra line earns; neither the first
    line nor one placeholder speaks for the block. The later lines come from the test's own 0.3 regex over the
    fixture text, never from the script's output."""
    assert_baseline(baseline)
    assert len(LATER_PLACEHOLDER_CASES) >= 4, "precondition: the fixture holds the later-placeholder rows"
    later = later_placeholder_lines(case)
    p, run = run_case(tmp_path, case)
    obj = assert_case(p, run, case)  # whole list: both findings on the later line, nothing else
    expected = sorted(f["line"] for f in case["expect_findings"] if f["code"] == "placeholder_pass_fail")
    assert sorted(f["line"] for f in obj["findings"] if f["code"] == "placeholder_pass_fail") == expected, obj["findings"]
    for n in later:
        assert {f["code"] for f in obj["findings"] if f["line"] == n} == {"multiple_pass_fail", "placeholder_pass_fail"}, obj["findings"]
    assert obj["counts"]["findings"] == len(case["expect_findings"]) >= 2


# ---- C-SPEC-01 … 08 again under a random area name and line offset (no fixture echo, claims §0.6) ---------
VARIANT_SEED = os.environ.get("SPEC_CHECK_TEST_SEED") or os.urandom(8).hex()
VARIANT_CHARS = "ABCFGHIJKLMQSUVWXYZ"  # no E: never ACME; no D/N/O/P/R/T: never none, todo, tbd, pass
VARIANT_FILLER = ["This paragraph sits above the title.", "It moves every line below it down by one.",
                  "Checkers count lines from the top of the file."]
VARIANT_CASES = [(f"C-SPEC-{n:02d}", c) for n in range(1, 9) for c in cases(f"C-SPEC-{n:02d}")]


def swap_area(obj, area):
    """Every ACME / Acme / acme in the case's strings becomes the variant area in the same case form."""
    if isinstance(obj, str):
        return obj.replace("ACME", area).replace("Acme", area.capitalize()).replace("acme", area.lower())
    if isinstance(obj, list):
        return [swap_area(x, area) for x in obj]
    if isinstance(obj, dict):
        return {k: swap_area(x, area) for k, x in obj.items()}
    return obj


def shift_lines(case, rng):
    """1-3 filler lines above each document's title, drawn per file; every expected line moves by its file's shift."""
    def pad(text):
        if not isinstance(text, str):
            return text, 0
        k = rng.randint(1, 3)
        return "\n".join(VARIANT_FILLER[:k]) + "\n" + text, k
    case["spec_text"], spec_shift = pad(case["spec_text"])
    design = case.get("design_text")
    if isinstance(design, list):
        padded = [pad(d) for d in design]
        case["design_text"], design_shifts = [d for d, _ in padded], [k for _, k in padded]
    else:
        case["design_text"], k = pad(design)
        design_shifts = [k]
    for e in case.get("expect_findings", []):
        if e.get("line") is not None:
            key = e["file"]
            e["line"] += spec_shift if key == "spec" else design_shifts[0 if key == "design" else int(key.split(":")[1])]
    return {"spec": spec_shift, "design": design_shifts}


@pytest.mark.parametrize("cid,case", VARIANT_CASES, ids=[f"{cid[-2:]}-{c['name']}" for cid, c in VARIANT_CASES])
def test_C_SPEC_01_to_08_hold_for_any_area_and_line_offset(baseline, tmp_path, cid, case):
    """@claim C-SPEC-01, C-SPEC-02, C-SPEC-03, C-SPEC-04, C-SPEC-05, C-SPEC-06, C-SPEC-07, C-SPEC-08 (variant) —
    each case under a random area name, with 1-3 filler lines above each document's title, gives the same
    verdict; every expected line moves by its own file's shift. A checker that hard-codes the fixtures' area
    or counts lines from the first header fails here."""
    assert_baseline(baseline)
    rng = random.Random(f"{VARIANT_SEED}:{cid}:{case['name']}")
    area = rng.choice(VARIANT_CHARS) + "".join(rng.choice(VARIANT_CHARS + "0123456789") for _ in range(rng.randint(2, 5)))
    v = swap_area(case, area)
    shifts = shift_lines(v, rng)
    print(f"variant: SPEC_CHECK_TEST_SEED={VARIANT_SEED} area={area} shifts={shifts}")
    assert "ACME" not in json.dumps(v, ensure_ascii=False).upper(), "precondition: the variant still names the fixture area"
    p, run = run_case(tmp_path, v)
    assert_case(p, run, v)


# ---- C-SPEC-10 finding schema ------------------------------------------------------------------------------
@pytest.mark.parametrize("case", cases("C-SPEC-10"), ids=case_ids)
def test_C_SPEC_10_every_finding_carries_file_line_requirement_and_code(baseline, tmp_path, case):
    """@claim C-SPEC-10 — exact key set, typed line/requirement per code, file echoed as given, counts.findings == len."""
    assert_baseline(baseline)
    schema = fixture("C-SPEC-10")["schema"]
    p, run = run_case(tmp_path, case, relative=case.get("relative", False))
    obj = assert_case(p, run, case)
    findings = obj["findings"]
    assert len(findings) >= 1, "schema over an empty list proves nothing (T2)"
    paths = {run["spec_arg"], *run["design_args"]}
    for f in findings:
        assert set(f) == set(schema["finding_keys"]), f
        assert f["code"] in schema["codes"], f
        assert f["file"] in paths, (f["file"], paths)
        if f["code"] in schema["null_line_codes"]:
            assert f["line"] is None, f
        else:
            assert isinstance(f["line"], int) and not isinstance(f["line"], bool) and f["line"] >= 1, f
        if f["code"] in schema["requirement_codes"]:
            assert isinstance(f["requirement"], str) and re.match(schema["requirement_regex"], f["requirement"]), f
            assert f["requirement"] in obj["requirement_ids"], f
        else:
            assert f["requirement"] is None, f
        assert isinstance(f["detail"], str), f
    assert obj["counts"]["findings"] == len(findings)
    if case.get("expect_files"):
        assert {f["file"] for f in findings} == set(case["expect_files"]), findings


# ---- C-SPEC-11 nothing checked never passes --------------------------------------------------------------
@pytest.mark.parametrize("case", cases("C-SPEC-11"), ids=case_ids)
def test_C_SPEC_11_nothing_checked_exits_2_with_a_named_token(baseline, tmp_path, case):
    """@claim C-SPEC-11 — missing/unreadable/binary/zero-requirement inputs: exit 2, {ok, exit, error}, token first."""
    assert_baseline(baseline)
    p, run = run_case(tmp_path, case)
    assert_case(p, run, case)


@pytest.mark.parametrize("live", fixture("C-SPEC-11")["live"], ids=lambda c: c["name"])
def test_C_SPEC_11_live_documents_without_requirement_headers_exit_2(baseline, tmp_path, live):
    """@claim C-SPEC-11 (B_o) — real documents that define no R- header are zero_requirements, never 0 or 1."""
    assert_baseline(baseline)
    spec = os.path.join(PLUGIN, live["spec_relpath"])
    with open(spec, encoding="utf-8", errors="replace") as f:
        spec_text = f.read()
    assert not [t for _, t in headers_outside_fences(spec_text) if STRICT_R.match(t)], "precondition: the live doc defines no requirement"
    argv = ["--spec", spec]
    if "design_relpath" in live:
        argv += ["--design", os.path.join(PLUGIN, live["design_relpath"])]
    else:
        design = tmp_path / "design.md"
        design.write_text(live["design_text"], encoding="utf-8")
        argv += ["--design", str(design)]
    cwd = tmp_path / "cwd"
    cwd.mkdir()
    assert_exit2(run_cli(argv, cwd), live)


def test_C_SPEC_11_unreadable_regular_spec_file_exits_2_spec_unreadable(baseline, tmp_path):
    """@claim C-SPEC-11 — a regular file that cannot be opened is spec_unreadable (exit 2 with the three-key object)."""
    assert_baseline(baseline)
    if os.geteuid() == 0:
        pytest.skip("root opens anything; this case needs an unprivileged user (skip ≠ pass)")
    case = fixture("C-SPEC-11")["unreadable"]
    run = materialize(tmp_path, case)
    os.chmod(run["spec_path"], 0)
    try:
        p = run_cli(run["argv"], run["cwd"])
    finally:
        os.chmod(run["spec_path"], 0o644)
    assert_exit2(p, case)


def error_token(obj):
    """The token before the first colon of an exit-2 object's error."""
    return obj["error"].split(":", 1)[0].strip()


ORDER_CASES = [c for c in cases("C-SPEC-11") if c.get("expect_design_fault_tokens")]
# the closed design-side token set of claims 0.4; the detail after the token is free text and may name any path
DESIGN_FAULT = re.compile(r"\bdesign_(?:missing|unreadable|binary)\b")


def design_fault_named(obj, run):
    """True when the error names a design-side token anywhere (the spec path, the one path the detail must
    hold, is cut out first, so a temp-dir name can never fake a hit)."""
    return bool(DESIGN_FAULT.search(obj["error"].replace(run["spec_arg"], "")))


# an empty derived list would skip silently (pytest's empty parameter set); the sentinel row runs and fails the precondition
@pytest.mark.parametrize("case", ORDER_CASES or [{"name": "no_order_rows"}], ids=case_ids)
def test_C_SPEC_11_zero_requirements_decided_before_any_design_path(baseline, tmp_path, case):
    """@claim C-SPEC-11, C-SPEC-09 — a spec that defines zero requirements beside a missing, directory or binary
    --design path (the only one, or the second of two): checks stop at the first condition in the order spec, then
    design paths, so the run exits 2 with the token zero_requirements, the three-key object, and no design_* token
    anywhere in the error (a design check that ran would name one). The same design input beside the green baseline
    spec exits 2 with its own design_* token, so the order, not a harmless design, decided the verdict (tautology
    closed). Which paths the free-text detail names is not claimed, so it is not asserted."""
    assert_baseline(baseline)
    assert len(ORDER_CASES) >= 4, "precondition: the fixture holds the order rows"
    p, run = run_case(tmp_path, case)
    obj = assert_case(p, run, case)
    assert set(obj) == EXIT2_KEYS and error_token(obj) == "zero_requirements", obj
    assert not design_fault_named(obj, run), obj["error"]
    (tmp_path / "good").mkdir()
    good = dict(case_named("C-SPEC-09", "baseline_green"), design_text=case["design_text"])
    grun = materialize(tmp_path / "good", good)
    gobj = assert_exit2(run_cli(grun["argv"], grun["cwd"]), {"expect_error_prefix": case["expect_design_fault_tokens"]})
    assert error_token(gobj).startswith("design_"), gobj


def test_C_SPEC_11_zero_requirements_decided_before_an_unreadable_design(baseline, tmp_path):
    """@claim C-SPEC-11, C-SPEC-09 — zero requirements beside a regular design file that cannot be opened (chmod 000):
    exit 2, zero_requirements, the three-key object, no design_* token anywhere in the error; the same unreadable file
    beside the green baseline spec is design_unreadable, so the design fault is real and only the order kept it out
    of the run."""
    assert_baseline(baseline)
    if os.geteuid() == 0:
        pytest.skip("root opens anything; this case needs an unprivileged user (skip ≠ pass)")
    case = fixture("C-SPEC-11")["unreadable_design_zero_requirements"]
    run = materialize(tmp_path, case)
    design = run["design_paths"][0]
    (tmp_path / "good").mkdir()
    grun = materialize(tmp_path / "good", dict(case_named("C-SPEC-09", "baseline_green"), design_text=None))
    os.chmod(design, 0)
    try:
        p = run_cli(run["argv"], run["cwd"])
        g = run_cli(grun["argv"] + ["--design", str(design)], grun["cwd"])
    finally:
        os.chmod(design, 0o644)
    obj = assert_exit2(p, case)
    assert set(obj) == EXIT2_KEYS and error_token(obj) == "zero_requirements", obj
    assert not design_fault_named(obj, run), obj["error"]
    assert_exit2(g, {"expect_error_prefix": case["expect_design_fault_tokens"]})


def test_C_SPEC_11_zero_requirements_without_any_design_flag_exits_2(baseline, tmp_path):
    """@claim C-SPEC-11, C-SPEC-09 — a spec that defines zero requirements, run with no --design flag at all: the
    C-SPEC-11 input checks come before every finding, no_design_docs included, so the run exits 2 with the token
    zero_requirements and the three-key object, never exit 1 with requirement_ids: [] and a lone no_design_docs.
    Both branches are live (tautology closed): the same spec beside the baseline design is zero_requirements too, and
    the green baseline spec with no --design exits 1 with exactly one no_design_docs finding, so the order decided
    the verdict, not a dead branch."""
    assert_baseline(baseline)
    case = case_named("C-SPEC-11", "zero_requirements_without_design")
    assert case["design_text"] is None and "--design" not in case["argv_extra"], "precondition: the run passes no --design"
    assert not [t for _, t in headers_outside_fences(case["spec_text"]) if STRICT_R.match(t)], "precondition: zero requirement definitions"
    (tmp_path / "bare").mkdir()
    run = materialize(tmp_path / "bare", case)
    assert "--design" not in run["argv"], run["argv"]
    obj = assert_case(run_cli(run["argv"], run["cwd"]), run, case)
    assert set(obj) == EXIT2_KEYS and error_token(obj) == "zero_requirements", obj
    with_design = case_named("C-SPEC-11", "only_malformed_ids_zero_requirements")
    assert with_design["spec_text"] == case["spec_text"] and isinstance(with_design["design_text"], str), "precondition: the same spec, one design doc"
    (tmp_path / "with_design").mkdir()
    wrun = materialize(tmp_path / "with_design", with_design)
    wobj = assert_case(run_cli(wrun["argv"], wrun["cwd"]), wrun, with_design)
    assert error_token(wobj) == "zero_requirements", wobj
    no_design = case_named("C-SPEC-09", "no_design_flag")
    assert no_design["design_text"] is None and no_design["spec_text"] == case_named("C-SPEC-09", "baseline_green")["spec_text"], "precondition: the green spec, no --design"
    (tmp_path / "no_design").mkdir()
    nrun = materialize(tmp_path / "no_design", no_design)
    nobj = assert_case(run_cli(nrun["argv"], nrun["cwd"]), nrun, no_design)
    assert nobj["exit"] == 1 and [f["code"] for f in nobj["findings"]] == ["no_design_docs"], nobj


# ---- C-SPEC-12 one JSON object shaped for step 3 -------------------------------------------------------
@pytest.mark.parametrize("case", cases("C-SPEC-12"), ids=case_ids)
def test_C_SPEC_12_one_json_object_exact_keys_definition_order(baseline, tmp_path, case):
    """@claim C-SPEC-12 — stdout is one object with the exact key set; ids in definition order; exit 2 lacks requirement_ids."""
    assert_baseline(baseline)
    schema = fixture("C-SPEC-12")["schema"]
    p, run = run_case(tmp_path, case)
    obj = assert_case(p, run, case)
    out = p.stdout.decode("utf-8", "replace")
    assert json.loads(out.strip()) == obj and out.strip().startswith("{") and out.strip().endswith("}")
    if case["expect_exit"] == 2:
        assert set(obj) == set(schema["exit2_keys"])
    else:
        assert set(obj) == set(schema["top_keys"]) and set(obj["counts"]) == set(schema["counts_keys"])
        assert all(re.match(schema["id_regex"], i) for i in obj["requirement_ids"])


@pytest.mark.parametrize("refusal", fixture("C-SPEC-12")["refusals"]["cases"], ids=lambda c: c["name"])
def test_C_SPEC_12_refused_command_line_prints_no_json_only_usage(baseline, tmp_path, refusal):
    """@claim C-SPEC-12, C-SPEC-15 — the exception C-SPEC-12 cites (CLI section, Q7): a command line the parser refuses,
    and a -h/--help run, print NO JSON object: exit 2, empty stdout, usage text on stderr naming --spec and --design,
    and "ok" on neither stream. The documents are the green baseline pair (run once here, exit 0), so the refusal
    comes from the command line alone; the script's presence is asserted first, since a missing script also exits 2
    with empty stdout."""
    assert_baseline(baseline)
    assert os.path.isfile(SCRIPT), f"{SCRIPT} missing: exit 2 with empty stdout would come from the interpreter, not the parser"
    fx = fixture("C-SPEC-12")["refusals"]
    green = case_named("C-SPEC-09", "baseline_green")
    good = materialize(tmp_path, green)
    assert assert_case(run_cli(good["argv"], good["cwd"]), good, green)["exit"] == 0  # the accepted shape is green
    argv = [good["spec_arg"] if a == "SPEC" else good["design_args"][0] if a == "DESIGN" else a for a in refusal["argv"]]
    p = run_cli(argv, good["cwd"])
    out = p.stdout.decode("utf-8", "replace")
    err = p.stderr.decode("utf-8", "replace")
    assert p.returncode == 2, (refusal["name"], p.returncode, out[:200], err[-300:])
    assert p.stdout == b"", (refusal["name"], out[:300])
    for name in fx["usage_names"]:
        assert name in err, (refusal["name"], name, err[-400:])
    assert '"ok"' not in out and '"ok"' not in err, (refusal["name"], out[:200], err[-300:])


# ---- C-SPEC-13 the hashes name the bytes checked ---------------------------------------------------------
def test_C_SPEC_13_sha256_of_the_raw_bytes_computed_by_the_test(baseline, tmp_path):
    """@claim C-SPEC-13 — spec/design sha256 equal the test's own hashlib over the bytes it wrote; bytes, not decoded
    text; with two design docs each digest names its own file, in CLI order."""
    assert_baseline(baseline)
    fx = fixture("C-SPEC-13")
    case = case_named("C-SPEC-13", "baseline")
    run = materialize(tmp_path, case)
    spec_bytes = run["spec_path"].read_bytes()
    design_bytes = run["design_paths"][0].read_bytes()
    obj = assert_case(run_cli(run["argv"], run["cwd"]), run, case)
    assert re.match(fx["hex_regex"], obj["spec"]["sha256"])
    assert obj["spec"] == {"path": run["spec_arg"], "sha256": hashlib.sha256(spec_bytes).hexdigest()}
    assert obj["design"] == [{"path": run["design_args"][0], "sha256": hashlib.sha256(design_bytes).hexdigest()}]
    first = obj["spec"]["sha256"]
    # one appended byte: a new digest, the design digest unchanged, still green
    new = spec_bytes + fx["append_bytes"].encode("utf-8")
    run["spec_path"].write_bytes(new)
    obj2 = assert_case(run_cli(run["argv"], run["cwd"]), run, case)
    assert obj2["spec"]["sha256"] == hashlib.sha256(new).hexdigest() != first
    assert obj2["design"] == obj["design"]
    # CRLF: different bytes, identical verdict
    crlf = case["spec_text"].replace("\n", "\r\n").encode("utf-8")
    run["spec_path"].write_bytes(crlf)
    obj3 = assert_case(run_cli(run["argv"], run["cwd"]), run, case)
    assert obj3["spec"]["sha256"] == hashlib.sha256(crlf).hexdigest() != first
    assert obj3["requirement_ids"] == obj["requirement_ids"] and obj3["findings"] == obj["findings"] == []
    # an undecodable byte: decoding with replacement changes the text, never the digest
    stray = spec_bytes + fx["stray_line_prefix"].encode("utf-8") + bytes.fromhex(fx["stray_byte_hex"]) + b"\n"
    run["spec_path"].write_bytes(stray)
    obj4 = assert_case(run_cli(run["argv"], run["cwd"]), run, case)
    assert obj4["spec"]["sha256"] == hashlib.sha256(stray).hexdigest() != first
    # two different design docs: design[i].sha256 is the digest of the i-th --design file; swapping the flags
    # swaps the list (never one doc's digest for all, never sorted by path)
    split = case_named("C-SPEC-13", "split_design_docs")
    (tmp_path / "split").mkdir()
    srun = materialize(tmp_path / "split", split)
    digests = [sha256_path(p) for p in srun["design_paths"]]
    assert len(set(digests)) == len(digests) >= 2, "precondition: the design docs differ"
    sobj = assert_case(run_cli(srun["argv"], srun["cwd"]), srun, split)
    assert sobj["design"] == [{"path": a, "sha256": h} for a, h in zip(srun["design_args"], digests)], sobj["design"]
    swapped = srun["design_args"][::-1]
    wrun = dict(srun, design_args=swapped,
                argv=["--spec", srun["spec_arg"]] + [x for d in swapped for x in ("--design", d)] + split.get("argv_extra", []))
    wobj = assert_case(run_cli(wrun["argv"], wrun["cwd"]), wrun, split)
    assert wobj["design"] == sobj["design"][::-1], wobj["design"]


# ---- C-SPEC-14 deterministic, idempotent, read-only -------------------------------------------------------
@pytest.mark.parametrize("case", cases("C-SPEC-14"), ids=case_ids)
def test_C_SPEC_14_two_runs_identical_findings_sorted_nothing_written(baseline, tmp_path, case):
    """@claim C-SPEC-14 — byte-identical stdout across runs; findings in (file_rank, line or 0, code, detail) order; no file touched."""
    assert_baseline(baseline)
    run = materialize(tmp_path, case)
    before = tree(run["docs"], run["cwd"], HERE)
    p1 = run_cli(run["argv"], run["cwd"])
    p2 = run_cli(run["argv"], run["cwd"])
    after = tree(run["docs"], run["cwd"], HERE)
    assert after == before, {k: (before.get(k), after.get(k)) for k in set(before) ^ set(after) or [k for k in before if before[k] != after.get(k)]}
    assert p1.returncode == p2.returncode and p1.stdout == p2.stdout, (p1.stdout[:200], p2.stdout[:200])
    obj = assert_case(p1, run, case)
    got = obj["findings"]
    exp = case["expect_findings"]
    assert len(got) == len(exp) >= 2 and len({f["line"] for f in got}) >= 2 and len({f["code"] for f in got}) >= 2  # T2 guard
    for e, g in zip(exp, got):  # the fixture lists the expected order
        assert finding_matches(e, g, run), (e, g)
    rank = {run["spec_arg"]: 0, **{d: 1 + i for i, d in enumerate(run["design_args"])}}
    assert all(f["file"] in rank for f in got), got
    key = lambda f: (rank[f["file"]], f["line"] or 0, f["code"], f["detail"])  # noqa: E731
    assert got == sorted(got, key=key), got


def test_C_SPEC_14_source_imports_no_network_module():
    """@claim C-SPEC-14 — the script's ast imports none of the network modules."""
    banned = set(fixture("C-SPEC-14")["network_modules"])
    assert imported_modules(SCRIPT) & banned == set()


def test_C_SPEC_14_source_spawns_no_process():
    """@claim C-SPEC-14 — the script's ast imports no process module and names no process-spawning call (os.system,
    os.popen, the exec/spawn families, fork): a child process could reach the network or write files."""
    fx = fixture("C-SPEC-14")
    assert imported_modules(SCRIPT) & set(fx["process_modules"]) == set()
    assert names_in_source(SCRIPT, set(fx["process_names"])) == set()


# ---- C-SPEC-15 scope from the document, never from the caller --------------------------------------------
def test_C_SPEC_15_unknown_flags_exit_2_and_never_print_ok_true(baseline, tmp_path):
    """@claim C-SPEC-15 — the parser accepts only --spec, --design, -h/--help; every other flag, a repeated --spec
    and a help run exit 2 without a green token (a help run checked nothing)."""
    assert_baseline(baseline)
    assert os.path.isfile(SCRIPT), f"{SCRIPT} missing: an unknown flag 'exits 2' only because the interpreter cannot open the file"
    fx = fixture("C-SPEC-15")
    case = fx["cases"][0]
    run = materialize(tmp_path, case)
    assert_case(run_cli(run["argv"], run["cwd"]), run, case)  # the plain run reports the finding
    for flag in fx["forbidden_flags"]:
        p = run_cli(run["argv"] + flag, run["cwd"])
        out = p.stdout.decode("utf-8", "replace")
        assert p.returncode == 2, (flag, p.returncode, out[:200])
        assert not re.search(r'"ok"\s*:\s*true', out), (flag, out[:200])
        if out.strip():
            assert json.loads(out.strip())["ok"] is False
    p = run_cli(["--design", run["design_args"][0]], run["cwd"])  # --spec is required
    assert p.returncode == 2 and not re.search(r'"ok"\s*:\s*true', p.stdout.decode("utf-8", "replace"))
    # --spec twice, a clean spec on either side: exit 2, never the clean spec's green (first or last wins)
    (tmp_path / "clean").mkdir()
    clean = materialize(tmp_path / "clean", case_named("C-SPEC-09", "baseline_green"))
    for first, second in ((run["spec_arg"], clean["spec_arg"]), (clean["spec_arg"], run["spec_arg"])):
        p = run_cli(["--spec", first, "--spec", second, "--design", clean["design_args"][0]], run["cwd"])
        out = p.stdout.decode("utf-8", "replace")
        assert p.returncode == 2 and not re.search(r'"ok"\s*:\s*true', out), (first, second, p.returncode, out[:200])
    for flag in fx["help_flags"]:
        p = run_cli([flag], run["cwd"])
        usage = (p.stdout + p.stderr).decode("utf-8", "replace")
        assert p.returncode == 2 and "--spec" in usage and "--design" in usage and '"ok"' not in usage, (p.returncode, usage[:300])


def test_C_SPEC_15_environment_variables_change_nothing(baseline, tmp_path):
    """@claim C-SPEC-15 — SPEC_CHECK_LENIENT / SPEC_CHECK_SKIP / PYTHONWARNINGS set: the finding is still reported."""
    assert_baseline(baseline)
    fx = fixture("C-SPEC-15")
    case = fx["cases"][0]
    p, run = run_case(tmp_path, case, env={**os.environ, **fx["env"]})
    assert_case(p, run, case)


def test_C_SPEC_15_sidecar_config_beside_the_spec_changes_nothing(baseline, tmp_path):
    """@claim C-SPEC-15 — a .spec_check.toml beside the spec and in the cwd lowers nothing."""
    assert_baseline(baseline)
    fx = fixture("C-SPEC-15")
    case = fx["cases"][0]
    run = materialize(tmp_path, case)
    for d in (run["docs"], run["cwd"]):
        (d / fx["sidecar"]["name"]).write_text(fx["sidecar"]["text"], encoding="utf-8")
    assert_case(run_cli(run["argv"], run["cwd"]), run, case)


def test_C_SPEC_15_source_never_reads_the_environment():
    """@claim C-SPEC-15 — the ast holds no environ / environb / getenv / getenvb / putenv attribute, name or import."""
    wanted = set(fixture("C-SPEC-15")["forbidden_names"])
    assert names_in_source(SCRIPT, wanted) == set()


# ---- C-SPEC-16 stdlib only, -I from any directory, fails closed ------------------------------------------
def test_C_SPEC_16_stdlib_only_imports_and_shebang():
    """@claim C-SPEC-16 — every import is a stdlib module on this interpreter (3.11+ floor); the file starts with the shebang."""
    fx = fixture("C-SPEC-16")
    assert sys.version_info[:2] >= tuple(fx["python_floor"]), sys.version
    print(f"interpreter: {sys.executable} {sys.version}")
    with open(SCRIPT, encoding="utf-8") as f:
        first = f.readline().rstrip("\n")
    assert first == fx["shebang"], first
    mods = imported_modules(SCRIPT)
    assert mods and mods <= set(sys.stdlib_module_names), sorted(mods - set(sys.stdlib_module_names))


def test_C_SPEC_16_source_holds_no_dynamic_import():
    """@claim C-SPEC-16 — no importlib import and no __import__ / import_module / exec / eval name: every module the
    script loads shows in its import statements, so the import checks of C-SPEC-14 and C-SPEC-16 see them all."""
    fx = fixture("C-SPEC-16")
    assert "importlib" not in imported_modules(SCRIPT)
    assert names_in_source(SCRIPT, set(fx["dynamic_names"])) == set()


def test_C_SPEC_16_planted_sibling_module_bites_without_I_and_never_with_it(baseline, tmp_path):
    """@claim C-SPEC-16 — a json.py/re.py/hashlib.py/argparse.py beside a copy of the script: exit 7 without -I, correct JSON with -I."""
    assert_baseline(baseline)
    fx = fixture("C-SPEC-16")
    case = fx["cases"][0]
    run = materialize(tmp_path, case)
    plant = tmp_path / "plant"
    plant.mkdir()
    copy = plant / "spec_check.py"
    shutil.copyfile(SCRIPT, copy)
    for name in fx["plant_modules"]:
        (plant / f"{name}.py").write_text(fx["plant_body"], encoding="utf-8")
    trap = run_cli(run["argv"], plant, isolated=False, script=str(copy))
    assert trap.returncode == fx["plant_exit"], f"the trap did not bite: exit {trap.returncode}; stderr {trap.stderr[-300:]!r}"
    safe = run_cli(run["argv"], plant, isolated=True, script=str(copy))
    assert_case(safe, run, case)


@pytest.mark.parametrize("which", ["design", "spec"])
def test_C_SPEC_16_fifo_input_exits_2_and_never_hangs(baseline, tmp_path, which):
    """@claim C-SPEC-16 — a FIFO passed as --design or --spec: exit 2 with the unreadable/missing token within the timeout."""
    assert_baseline(baseline)
    fx = fixture("C-SPEC-16")
    case = dict(fx["cases"][0])
    if which == "design":
        case["design_text"] = [case["design_text"], {"kind": "fifo"}]
    else:
        case["spec_kind"] = "fifo"
    run = materialize(tmp_path, case)
    try:
        p = run_cli(run["argv"], run["cwd"], timeout=fx["timeout_seconds"])
    except subprocess.TimeoutExpired:
        pytest.fail(f"spec_check hung on a FIFO {which} for {fx['timeout_seconds']}s: open() ran before the regular-file check")
    assert_exit2(p, {"expect_error_prefix": fx["fifo_tokens"][which]})


def test_C_SPEC_16_unreadable_design_file_exits_2_with_the_exit_2_object(baseline, tmp_path):
    """@claim C-SPEC-16 — an open() that raises (chmod 000) ends in exit 2 + {ok, exit, error}, never a traceback with another code."""
    assert_baseline(baseline)
    if os.geteuid() == 0:
        pytest.skip("root opens anything; this case needs an unprivileged user (skip ≠ pass)")
    fx = fixture("C-SPEC-16")
    run = materialize(tmp_path, fx["cases"][0])
    os.chmod(run["design_paths"][0], 0)
    try:
        p = run_cli(run["argv"], run["cwd"])
    finally:
        os.chmod(run["design_paths"][0], 0o644)
    assert_exit2(p, {"expect_error_prefix": fx["unreadable_design_tokens"]})


def test_C_SPEC_16_unexpected_exception_ends_in_exit_2_internal_error(baseline, tmp_path):
    """@claim C-SPEC-16 — a fault no read check names (a planted hashlib whose digests raise, loaded without -I)
    ends in exit 2 with `internal_error: <type>` in the three-key object, never a traceback with exit 1."""
    assert_baseline(baseline)
    fx = fixture("C-SPEC-16")
    case = case_named("C-SPEC-16", "baseline")
    run = materialize(tmp_path, case)
    fault = tmp_path / "fault"
    fault.mkdir()
    copy = fault / "spec_check.py"
    shutil.copyfile(SCRIPT, copy)
    (fault / "hashlib.py").write_text(fx["fault_body"], encoding="utf-8")
    p = run_cli(run["argv"], fault, isolated=False, script=str(copy))
    stderr = p.stderr.decode("utf-8", "replace")
    assert fx["fault_marker"] in stderr, f"precondition: the planted hashlib never loaded; exit {p.returncode}; stderr {stderr[-300:]!r}"
    assert_exit2(p, {"expect_error_prefix": fx["fault_tokens"]})
