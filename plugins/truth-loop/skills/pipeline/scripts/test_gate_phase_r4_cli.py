"""Round-4 tests, cli lane: C-GATE-01 (4a)-(4m) against gate-phase spec revision 7 (R-GATE-01 with R-GATE-07 and
R-GATE-10; the open-question defaults N-7, N-9 and J-2).

Claims: docs/specs/gate-phase-claims.md, C-GATE-01 "Round 4", and section 0.7 (the twin rule, PROBE, INSPECT, the
stamp oracle, TRUTHSNAP). Cases: fixtures/known-bad/C-GATE-01.cli.json, key `round4_cases`, one entry per line of the
claim's check list: {"id", "group", "mode", "argv", "expect": "usage" | "object", "twin", "today", "why", ...}. The
locked tests, fixtures and helpers stay untouched; this file imports the harness of test_gate_phase.py (the repo G of
0.5, the snapshots, the two stores read back) and the reason-line reader of the round-3 refuse-input lane.

What a case asserts:
- "usage" (refuse): a usage refusal (0.2): exit 2, 0 bytes on stdout, stderr holding the usage text naming
  gate_phase.py plus at least one more non-empty line, and for every line but the help requests a reason line that is
  no line of the driver's `-h` text; the SENTINEL checker never starts; TREE(G), the input mtimes, the launch folder,
  HOME and the folder around G stay as they were, and TRUTHSNAP(G) is equal before and after (a repo without .truth/
  still has none).
- "twin" (0.7 twin rule): the same line with the planted fault removed must end in one JSON object of the entry's
  mode, so a refusal that came from a flag the driver does not know cannot read green. A refused line holding
  --expect-input-hash or --expect-input-stamp always carries one; so does every refused line of (4c), (4i) and (4m),
  and every refused line of (4d) but its three help requests. A known-good line carries none: it ends in an object.
- "object" (known-good): exactly one JSON object of the entry's mode, and the row it records: exit 0, one more gate
  line in the jsonl and one more sqlite gate row, both read back here (E2), with the slug, stage, model, report header
  or input names the entry names.
- (4l): one refused line of each of (4a)-(4j) and two of (4m), run on a repo with no .truth/, leaves no .truth/
  behind.
- The fixture's integrity, against the claim's own list copied into CLAIM_LIST below: every value the claim names has
  its entry, and every value with a control character is pinned by its code points before any driver runs.

Evidence floor (claims 0.6): each driver run is its own `[sys.executable, "-I", SCRIPT, ...]` subprocess from an empty
folder under tmp_path, one fresh G per case; nothing here imports the driver or ledger.py.

Colour today (the driver at 8cde5ea implements revision 2): 205 entries, 134 RED and 71 GREEN, and the fixture check
(GREEN). RED = the 30 refused lines the driver runs or answers instead of refusing ((4a) `+1`, `1_0`, ` 5 `, `5\\n`,
U+0663 and `1` plus U+0663; the eight (4b) slugs; the eleven (4c) repeats in checker and resume-only mode; the four
(4e) stages; the (4m) slug `a/b` in resume-only mode), the 82 refused lines of the inspection family through their
twins (the revision-2 parser knows no --expect-input-hash, so the twin is refused too), the (4m) outside input at its
reason line, the 12 known-good lines ((4f) 3 and (4j) 6 refused for the same reason; the three (4a) timeouts of
2147484 s and above crash the driver with an OverflowError) and nine (4l) lines. GREEN = the pins: 9 (4a) values, 11
(4d) lines, 15 (4i) lines (the two --expect-* flags by accident: they do not exist yet), 14 (4m) lines (the mode
count, the common flags and the outside inputs in checker and resume-only mode), (4k)'s refusal, 18 known-good
lines, three (4l) lines and the fixture check. A GREEN case is a pin: every one of the 205 entries, pins included,
turns red under at least one of 126 planted faults (scratch copies of a revision-7 parser and of the driver, run
through GATE_PHASE_SCRIPT; M47, M48 and M49 of the claims' section 2 among them; the review paragraph of the claim
holds the table), so no entry passes by accident.
"""
import hashlib
import json
import os
import re
import stat

import pytest

import test_gate_phase as base  # the locked module beside this file: its helpers, never its tests by name
from test_gate_phase import plugin_ledger_untouched  # noqa: F401  suite-wide guard: the plugin's own ledger never changes
from test_gate_phase_refuse_input import reason_lines  # stderr lines that are no line of the driver's `-h` text

CLAIM = "C-GATE-01"
LANE = "cli"
FIXTURE = os.path.join(base.FIX, f"{CLAIM}.{LANE}.json")
STAGE_I = "spec-inspection"  # 0.7 STAGE_I
HASH0 = "0" * 64  # 0.7 HASH0
REPORT_TEXT = "verdict: pass\nfine\n"  # 0.7 REPORT("pass", "fine"): the first line names the status given
GROUPS = ("4a", "4b", "4c", "4d", "4e", "4f", "4g", "4h", "4i", "4j", "4k", "4l", "4m")
EXPECT_FLAGS = ("--expect-input-hash", "--expect-input-stamp")
SIX = ("--model", "--independent-of", "--status", "--report-file") + EXPECT_FLAGS
VALUE_FLAGS = ("--repo", "--slug", "--stage", "--input", "--pin-input", "--timeout") + SIX
BARE_FLAGS = ("--force", "--inspection", "--resume-only")
KNOWN_FLAGS = VALUE_FLAGS + BARE_FLAGS
# longest name first wherever one name starts another ($REPORT/$REPO, $SENTINEL/$S, $H63/$H, $HASH0/$H)
PLACEHOLDER = re.compile(r"\$(REALREPO|REPORT|REPO|LINK|PY|SENTINEL|HASH0|H63|S63|H|S)")


# ---- this lane's descriptor (claims §5, round-4 fixture notes) ---------------------------------------------------
def r4_doc():
    with open(FIXTURE, encoding="utf-8") as f:
        return json.load(f)


CASES = r4_doc()["round4_cases"]
REFUSE = [c for c in CASES if c["expect"] == "usage" and c["group"] != "4l"]
KNOWN_GOOD = [c for c in CASES if c["expect"] == "object"]
NOTHING_CREATED = [c for c in CASES if c["group"] == "4l"]


def case_id(c):
    return c["id"]


@pytest.fixture
def site(tmp_path):
    return base.Site(tmp_path)


# ---- values with control characters (C-GATE-01 round 4: asserted as code points before the driver runs) ----------
def special(v):
    """Empty, an edge blank, or a character outside printable ASCII: a value an editor can tidy away."""
    return v == "" or v != v.strip() or any(not 0x20 <= ord(c) < 0x7F for c in v)


def check_codepoints(case):
    raw = case["argv"]
    pinned = set()
    for v in case.get("values", []):
        value = raw[raw.index(v["flag"]) + 1]
        assert [ord(c) for c in value] == v["codepoints"], (case["id"], v["flag"], value, v["codepoints"])
        pinned.add(value)
    loose = [x for x in raw if special(x) and x not in pinned]
    assert not loose, (case["id"], "a special value with no code-point pin", loose)


# ---- 0.7 helpers: the stamp oracle, PROBE, TRUTHSNAP ---------------------------------------------------------------
def stamp_oracle(repo, names):
    """STAMP(R, names) of 0.7, computed in this process: per name the lstat then the stat st_ctime_ns, each + "\\n"."""
    text = "".join(f"{os.lstat(os.path.join(repo, n)).st_ctime_ns}\n{os.stat(os.path.join(repo, n)).st_ctime_ns}\n"
                   for n in names)
    return hashlib.sha256(text.encode("ascii")).hexdigest()


def probe(site):
    """PROBE(G, inputs) of 0.7: one --resume-only run on STAGE_I; h = its input_hash, s = its input_stamp. The driver
    at 8cde5ea prints no input_stamp; then s is the stamp oracle, the value a revision-7 driver must print, so the
    twin of a line still reaches the parser's verdict on its own flags."""
    cmd = [base.PY, "-I", base.SCRIPT, "--repo", site.repo, "--slug", "acme", "--stage", STAGE_I]
    for p in base.DEFAULT_INPUTS:
        cmd += ["--input", p]
    proc, _ = site.run_driver(cmd + ["--resume-only"])
    assert proc.returncode == 0, ("PROBE: the --resume-only run gave no answer", proc.returncode,
                                  base.stderr_text(proc)[-400:])
    obj = base.parse_one_object(proc.stdout)
    h = obj.get("input_hash")
    assert isinstance(h, str) and base.HEX64.match(h), ("PROBE: no input_hash", obj)
    if "input_stamp" in obj:
        s = obj["input_stamp"]
        assert isinstance(s, str) and base.HEX64.match(s), ("PROBE: input_stamp is no 64-hex digest", obj)
    else:
        s = stamp_oracle(site.repo, [r["path"] for r in obj["inputs"]])
    return h, s


def truthsnap(repo):
    """TRUTHSNAP(G) of 0.7: whether .truth/ exists, the sorted names in it, and each name's bytes, st_mode, st_ino and
    st_mtime_ns."""
    folder = os.path.join(repo, ".truth")
    if not os.path.lexists(folder):
        return None
    st = os.lstat(folder)
    if not stat.S_ISDIR(st.st_mode):
        return ("no folder", st.st_mode, st.st_ino, st.st_mtime_ns)
    out = []
    for name in sorted(os.listdir(folder)):
        full = os.path.join(folder, name)
        st = os.lstat(full)
        if stat.S_ISREG(st.st_mode):
            with open(full, "rb") as f:
                body = f.read()
        elif stat.S_ISLNK(st.st_mode):
            body = ("link", os.readlink(full))
        else:
            body = ("other",)
        out.append((name, body, st.st_mode, st.st_ino, st.st_mtime_ns))
    return out


# ---- one entry: its world, its command line ------------------------------------------------------------------------
def prepare(site, case):
    """G of 0.5, the report file outside G, then the entry's setup verbs in order; returns the placeholder values
    ($H, $S, $H63, $S63 only after a probe, $LINK only after link_repo). Verbs: probe; link_repo NAME (a link beside
    G that points at G); link_in_repo REL, to NAME (a link inside G at REL that points at the file NAME beside G);
    write and write_outside (the shared harness)."""
    check_codepoints(case)
    report = os.path.join(site.insp, "report-pass.txt")
    base.write_file(report, REPORT_TEXT)
    values = {"REALREPO": os.path.realpath(site.repo), "REPO": site.repo, "PY": base.PY, "SENTINEL": site.sentinel,
              "REPORT": report, "HASH0": HASH0}
    for step in case.get("setup", []):
        if step.get("probe"):
            h, s = probe(site)
            values.update(H=h, S=s, H63=h[:63], S63=s[:63])
        elif "link_repo" in step:
            link = os.path.join(site.base, step["link_repo"])
            os.symlink(site.repo, link)
            values["LINK"] = link
        elif "link_in_repo" in step:
            os.symlink(os.path.join(site.base, step["to"]), site.path(step["link_in_repo"]))
        elif "write" in step or "write_outside" in step:
            site.apply_setup(step)
        else:
            raise AssertionError(f"unknown setup verb: {step}")
    return values


def expand(value, values):
    if isinstance(value, list):
        return [expand(v, values) for v in value]

    def sub(m):
        assert m.group(1) in values, f"placeholder ${m.group(1)} needs a setup this entry lacks"
        return values[m.group(1)]

    return PLACEHOLDER.sub(sub, value)


def run_line(site, argv):
    """E1 + E3 source: the driver as its own `python3 -I` process (run_driver asserts the script exists first: the
    missing-script trap of 0.6)."""
    proc, _wall = site.run_driver([base.PY, "-I", base.SCRIPT] + list(argv))
    return proc


def last_line(proc):
    """The last non-empty stderr line (a refusal's reason), cut short, for a failure message."""
    lines = [ln for ln in base.stderr_text(proc).splitlines() if ln.strip()]
    return lines[-1][:240] if lines else ""


# ---- the three outcomes -------------------------------------------------------------------------------------------
def usage_text(err):
    """(the usage text: the first `usage:` line naming gate_phase.py and its indented continuation lines, the other
    non-empty stderr lines)."""
    lines = err.splitlines()
    for i, ln in enumerate(lines):
        if ln.lstrip().lower().startswith("usage:") and "gate_phase.py" in ln:
            j = i + 1
            while j < len(lines) and lines[j].strip() and lines[j][:1].isspace():
                j += 1
            return lines[i:j], [x for x in lines[:i] + lines[j:] if x.strip()]
    return [], [x for x in lines if x.strip()]


def assert_usage_refusal(site, proc, case, values):
    """0.2 usage refusal, round-4 form: exit 2, stdout 0 bytes, stderr = the usage text and at least one more
    non-empty line; a reason line outside the `-h` text (R-GATE-01 "usage and one reason line") on every line but a
    help request; a text the entry pins sits in a reason line. Exit 2 alone cannot tell a usage refusal from an
    error object, so all three hold."""
    err = base.stderr_text(proc)
    assert os.path.isfile(base.SCRIPT), "the driver is missing: python3 -I <missing> also exits 2 with empty stdout"
    assert proc.returncode == 2 and proc.stdout == b"", (
        "usage refusal expected: exit 2 and 0 bytes on stdout", proc.returncode, proc.stdout[:300], err[-300:])
    block, rest = usage_text(err)
    assert block, ("usage refusal: stderr holds no usage text naming gate_phase.py", err[-400:])
    assert rest, ("usage refusal: stderr holds the usage text and no other non-empty line", err[-400:])
    if case.get("help"):
        return
    reasons = reason_lines(site, proc)
    assert reasons, ("usage refusal: no reason line outside the driver's -h text", err[-400:])
    for want in expand(case.get("stderr_reason_holds", []), values):
        assert any(want in ln for ln in reasons), ("the reason line does not name the path as typed", want, reasons)


def assert_recorded(site, proc, obj, before, rec):
    """A line that records: exit 0 = the object's exit, a pass object whose row_id is the new row, one more jsonl gate
    line and one more sqlite gate row read back here (E2), and the values the entry names."""
    assert proc.returncode == 0 and obj.get("exit") == 0, ("a known-good line must record a pass row", obj)
    assert obj.get("status") == "pass" and obj.get("skipped") is False, obj
    recs, rows = base.gate_records(site.repo), base.sqlite_gate_rows(site.repo) or []
    assert len(recs) == before["gates"] + 1, ("jsonl gate lines", before["gates"], len(recs))
    assert len(rows) == (before["count"] or 0) + 1, ("sqlite gate rows", before["count"], len(rows))
    base.assert_stores_agree(site.repo)
    last = recs[-1][1]
    assert obj.get("row_id") == last["id"] == rows[-1]["id"], (obj.get("row_id"), last["id"], rows[-1]["id"])
    assert last["status"] == "pass", last
    for key in ("slug", "stage", "model"):
        if key in rec:
            assert last[key] == rec[key] and obj.get(key, rec[key]) == rec[key], (key, last[key], rec[key])
    if "report_first_line" in rec:
        assert last["report"].split("\n", 1)[0] == rec["report_first_line"], last["report"][:200]
    stored = json.loads(last["inputs"])
    if "inputs0_path" in rec:
        assert obj["inputs"][0]["path"] == stored[0]["path"] == rec["inputs0_path"], (obj["inputs"], stored)
    if "inputs_len" in rec:
        assert len(obj["inputs"]) == len(stored) == rec["inputs_len"], (obj["inputs"], stored)


def assert_twin(site, case, values):
    """0.7 twin rule: the same line with the planted fault removed ends in one JSON object of the entry's mode, so
    the refusal before it came from the fault, not from a flag the driver does not know."""
    before = site.snapshot()
    proc = run_line(site, expand(case["twin"], values))
    assert proc.stdout.strip(), ("twin: the line without the fault was refused too: exit %d, empty stdout"
                                 % proc.returncode, last_line(proc))
    obj = base.parse_one_object(proc.stdout)
    assert obj.get("mode") == case["mode"], ("twin: mode", obj.get("mode"), case["mode"])
    if case.get("twin_record"):
        assert_recorded(site, proc, obj, before, case["twin_record"])


# ===============================================================================================================
# C-GATE-01 · A refused command line runs nothing and records nothing (round 4, revision 7)
# ===============================================================================================================
@pytest.mark.parametrize("case", REFUSE, ids=case_id)
def test_C_GATE_01_r4_refused_line_is_a_usage_refusal_that_changes_nothing(site, case):
    """@claim C-GATE-01 (4a)-(4k) and (4m), every line marked "refuse": the closed list R-GATE-01 (a)-(k) plus the
    N-9 and J-2 defaults. (4a) --timeout off the seconds pattern or not finite and above 0; (4b) --slug off its
    pattern; (4c) a flag other than --input and --pin-input given twice; (4d) an unknown or abbreviated flag, a flag
    without its value, a bare argument before --, -h and --help; (4e) checker mode on a stage ending in -inspection
    (N-9); (4f) inspection mode on any other stage (J-2); (4g) an inspection line short of one of its six flags or
    with a status other than pass or fail; (4h) a --expect-* value off [0-9a-f]{64}; (4i) a flag of another mode; (4j)
    a model name empty after strip() or holding a splitlines() break (N-7); (4k) an absolute --input spelled through
    the real path of a --repo typed as a link (R-GATE-10); (4m) the mode count and the four common flags and patterns
    in every mode (no mode, two modes in all three pairs, nothing after --, a common flag left out, a bad --repo,
    --stage or --slug, an --input outside by name, outside by target or naming --repo, in an inspection or resume-only
    line). Each line is a usage refusal, starts no checker and leaves TREE(G) and TRUTHSNAP equal; its twin, the line
    without the fault, ends in one JSON object.
    today: RED on 113 lines: the 30 lines the revision-2 driver runs or answers (a (4a) value, a (4b) slug, a (4c)
    repeat in checker or resume-only mode, a (4e) stage, the (4m) slug a/b in resume-only mode: exit 0 and one JSON
    object where a refusal is due), the 82 inspection-family lines of (4c), (4d), (4f)-(4j) and (4m) through their
    twins (the twin is refused too: unrecognized --expect-input-hash) and the (4m) outside input at its reason line.
    GREEN on 50 pins: the other nine (4a) values, the 11 (4d) lines, the 15 checker-mode and resume-only lines of
    (4i), the 14 (4m) lines in checker or resume-only mode (no mode, nothing after --, checker with resume-only, a
    common flag left out, the three outside-input shapes), (4k)'s refusal."""
    values = prepare(site, case)
    before, snap = site.snapshot(), truthsnap(site.repo)
    proc = run_line(site, expand(case["argv"], values))
    assert_usage_refusal(site, proc, case, values)
    assert not os.path.lexists(site.sentinel), "a refused line started its checker"
    site.assert_untouched(before)
    assert truthsnap(site.repo) == snap, ".truth/ changed under a usage refusal"
    if case["twin"] is not None:
        assert_twin(site, case, values)


@pytest.mark.parametrize("case", KNOWN_GOOD, ids=case_id)
def test_C_GATE_01_r4_known_good_line_ends_in_one_object_and_records(site, case):
    """@claim C-GATE-01 (4a)-(4k), every line marked "known-good": a line that fits one mode's shape and passes every
    rule never ends as a usage refusal and never as a crash (the list is closed). Timeouts 1, 1., 1.5, .5, 1e0, 1E+2
    and the large finite 2147484, 1e10 and 1e300 (no upper bound; a clamp stands in the driver); slugs a., 0, A-b_c.1
    (the row's slug as typed); --input three times and --pin-input twice; --help and -h after the checker's own --
    (the checker's arguments, run as given); checker mode on `inspection`, `inspection-x` and `spec-inspection:b`
    (Q30: they do not end in -inspection); the six-flag line on spec-inspection, code-inspection and tool:x-inspection;
    the names 'opus\\n' and ' opal ' trimmed into the row's model or the report's independent_of: line, and 'opus 4'
    with a blank inside, kept whole, as --model and as --independent-of beside --model fable (N-7; the second re-pinned
    from 'fable 5' by the round-5 retire commit, J-6); --repo typed as a link with a relative input and with an
    absolute input spelled through the link, recorded under its repo-relative name (R-GATE-10). Each ends in one JSON
    object of its mode and records one pass row (E2).
    today: GREEN on 18 lines (the revision-2 parser takes them); RED on 12: the nine six-flag lines ((4f) 3, (4j) 6)
    are refused (exit 2, empty stdout: the revision-2 parser knows no --expect-input-hash) and the three large
    timeouts crash the driver (exit 1, empty stdout, OverflowError)."""
    values = prepare(site, case)
    before = site.snapshot()
    proc = run_line(site, expand(case["argv"], values))
    assert proc.stdout.strip(), ("known-good line refused: exit %d, empty stdout" % proc.returncode, last_line(proc))
    obj = base.parse_one_object(proc.stdout)
    assert obj.get("mode") == case["mode"], ("mode", obj.get("mode"), case["mode"])
    assert_recorded(site, proc, obj, before, case["record"])


@pytest.mark.parametrize("case", NOTHING_CREATED, ids=case_id)
def test_C_GATE_01_r4_l_refused_line_on_a_repo_without_truth_leaves_none(site, case):
    """@claim C-GATE-01 (4l): one refused line of each of (4a)-(4j) and two of (4m), run on a repo with no .truth/ (no
    probe ran, so the inspection lines carry $HASH0), leaves no .truth/ behind, starts no checker and leaves TREE(G)
    equal; an inspection line's twin ends in one JSON object (an inputs_changed object on a revision-7 driver).
    today: RED on (4a), (4b), (4c), (4e) (the line runs: .truth/ appears) and on (4f), (4g), (4h), (4j) and the (4m)
    two-mode line through the twin: nine lines; GREEN on (4d), (4i) and the (4m) resume-only line (pins)."""
    assert not any(step.get("probe") for step in case.get("setup", [])), "(4l) runs with no probe"
    values = prepare(site, case)
    truth = os.path.join(site.repo, ".truth")
    assert not os.path.lexists(truth), "(4l) starts from a repo with no .truth/"
    before = site.snapshot()
    proc = run_line(site, expand(case["argv"], values))
    assert_usage_refusal(site, proc, case, values)
    assert not os.path.lexists(truth), "a refused line created .truth/"
    assert not os.path.lexists(site.sentinel), "a refused line started its checker"
    site.assert_untouched(before)
    if case["twin"] is not None:
        assert_twin(site, case, values)


# ---- the claim's own list (C-GATE-01 round 4, "Check (round 4)"), copied from the claim text, never from the fixture --
BREAKS = "\n\r\x0b\x0c\x1c\x1d\x1e\x85" + "\N{LINE SEPARATOR}\N{PARAGRAPH SEPARATOR}"  # every break splitlines() knows
NAMES = ["", " ", "\t\n"] + [f"op{c}us" for c in BREAKS]
HEX_FAULTS = {"--expect-input-hash": ["$H63", "$H0", "$H63A", "$H63g", "$H\n", ""],
              "--expect-input-stamp": ["$S63", "$S0", "$S63A", "$S63g", "$S\n", ""]}
CLAIM_LIST = {
    ("4a", "usage"): {"+1", "1_0", " 5 ", "5\n", "\N{ARABIC-INDIC DIGIT THREE}", "0", "-1", "abc", "inf", "nan",
                      "1e999", "0x10", "1e-400", "<no value>", "1\N{ARABIC-INDIC DIGIT THREE}"},
    ("4a", "object"): {"1", "1.", "1.5", ".5", "1e0", "1E+2", "2147484", "1e10", "1e300"},
    ("4b", "usage"): {"a/b", ".a", "", "a\n", "a b", "\N{LATIN SMALL LETTER E WITH ACUTE}", "_a",
                      "a\N{LATIN SMALL LETTER E WITH ACUTE}"},
    ("4b", "object"): {"a.", "0", "A-b_c.1"},
    ("4c", "usage"): {"--repo", "--slug", "--stage", "--timeout", "--force", "--resume-only", "--inspection",
                      "--model", "--independent-of", "--status", "--report-file", "--expect-input-hash",
                      "--expect-input-stamp",
                      # two different values, so neither one wins in silence (the Violation text: --repo a --repo b)
                      "--repo (differing values)", "--slug (differing values)", "--stage (differing values)",
                      "--timeout (differing values)", "--status (differing values)",
                      # the common flags repeat-check in every mode, not in checker mode alone
                      "--stage in inspection mode", "--repo in resume-only mode"},
    ("4c", "object"): {"--input", "--pin-input"},
    ("4d", "usage"): {"--bogus", "--rep", "--inp", "--time", "<no value> --slug", "<bare> extra", "-h", "--help",
                      "--help beside a full line", "--resume", "--inspect", "--independent", "<no value> --input",
                      # --report-file takes a free path, so an empty one breaks no other rule: these two lines isolate
                      # "a flag has no value" (--slug before --stage fails the slug pattern as well)
                      "<no value> --report-file", "<no value> --report-file at the end"},
    ("4d", "object"): {"-h after --", "--help after --"},
    ("4e", "usage"): {"spec-inspection", "code-inspection", "x-inspection", "tool:x-inspection"},
    ("4e", "object"): {"inspection", "inspection-x", "spec-inspection:b"},
    ("4f", "usage"): {"spec", "dashboard-match", "inspection", "tool:spec_check.py", "spec-inspection:b"},
    ("4f", "object"): {"spec-inspection", "code-inspection", "tool:x-inspection"},
    ("4g", "usage"): {f"<without> {f}" for f in SIX} | {"maybe", "PASS", "", "pass\n", " fail"},
    ("4h", "usage"): {f"{flag} {v}" for flag, vs in HEX_FAULTS.items() for v in vs},
    # `checker --model` re-pinned by the truth-phases retire commit (R-TRUTH-14, R-TRUTH-09): checker mode with
    # `--model x` writes a row whose model reads `x`, so it left the refused list for the known-good one
    ("4i", "usage"): ({f"checker {f}" for f in SIX if f != "--model"}
                      | {f"resume-only {f}" for f in SIX + ("--timeout", "--force", "--pin-input")}
                      | {f"inspection {f}" for f in ("--timeout", "--force", "--pin-input")}),
    ("4i", "object"): {"checker --model"},
    ("4j", "usage"): {f"{flag} {v}" for flag in ("--model", "--independent-of") for v in NAMES},
    ("4j", "object"): ({f"{flag} {v}" for flag in ("--model", "--independent-of") for v in ("opus\n", " opal ")}
                       # `--independent-of opus 4`: re-pinned by the round-5 retire commit from 'fable 5' beside
                       # --model fable, which J-6 (C-GATE-17 (4a)) reads as one name inside the other
                       | {"--model opus 4", "--independent-of opus 4"}),
    ("4k", "usage"): {"through the real path"},
    ("4k", "object"): {"relative", "through the link"},
    ("4l", "usage"): {"4a", "4b", "4c", "4d", "4e", "4f", "4g", "4h", "4i", "4j", "4m"},
    ("4m", "usage"): {"two modes: checker and inspection", "two modes: checker and resume-only",
                      "two modes: inspection and resume-only", "no mode",
                      "checker mode with nothing after --",
                      *(f"no {f} in {m} mode" for m in ("checker", "inspection", "resume-only")
                        for f in ("--repo", "--slug", "--stage", "--input")),
                      "--repo $REPO/none in inspection mode", "--input ../outside.md in inspection mode",
                      *(f"--input {v} in {m} mode" for m in ("inspection", "resume-only")
                        for v in ("../back/docs/acme-design.md", "docs/linkout.md", ".")),
                      "--stage Spec-inspection in inspection mode", "--slug a/b in inspection mode",
                      "--slug a/b in resume-only mode"},
}


def driver_words(argv):
    return argv[:argv.index("--")] if "--" in argv else list(argv)


def after(words, flag):
    i = words.index(flag)
    return words[i + 1] if i + 1 < len(words) else "<no value>"


def claim_key(c):
    """What one entry tests, in the words of CLAIM_LIST."""
    g, words = c["group"], driver_words(c["argv"])
    if g == "4a":
        return after(words, "--timeout")
    if g == "4b":
        return after(words, "--slug")
    if g == "4c":
        twice = [f for f in KNOWN_FLAGS if words.count(f) > (2 if f == "--input" else 1)]
        assert len(twice) == 1, (c["id"], twice)
        flag = twice[0]
        values = {words[i + 1] for i, w in enumerate(words[:-1]) if w == flag}
        key = flag + (" (differing values)" if len(values) > 1 and flag not in ("--input", "--pin-input") else "")
        if flag in ("--repo", "--slug", "--stage") and c["mode"] != "checker":
            key += f" in {c['mode']} mode"
        return key
    if g == "4d":
        if "--" in c["argv"] and c["argv"][-1] in ("-h", "--help"):  # after the first --: the checker's own argument
            return f"{c['argv'][-1]} after --"
        if "-h" in words or "--help" in words:
            return ("-h" if "-h" in words else "--help") + ("" if len(words) == 1 else " beside a full line")
        odd = [w for w in words if w.startswith("-") and w not in KNOWN_FLAGS]
        if odd:
            return odd[0]
        if words[-1] in VALUE_FLAGS:  # the last word of the line, a flag with nothing after it
            return f"<no value> {words[-1]} at the end"
        for i, w in enumerate(words[:-1]):
            if w in VALUE_FLAGS and words[i + 1].startswith("--"):
                return f"<no value> {w}"
        values_at = {i + 1 for i, w in enumerate(words) if w in VALUE_FLAGS}
        bare = [w for i, w in enumerate(words) if not w.startswith("-") and i not in values_at]
        return f"<bare> {bare[0]}" if bare else None
    if g in ("4e", "4f"):
        return after(words, "--stage")
    if g == "4g":
        missing = [f for f in SIX if f not in words]
        return f"<without> {missing[0]}" if missing else after(words, "--status")
    if g == "4h":
        bad = [f for f in EXPECT_FLAGS if after(words, f) not in ("$H", "$S")]
        assert len(bad) == 1, (c["id"], bad)
        return f"{bad[0]} {after(words, bad[0])}"
    if g == "4i":
        foreign = {"checker": SIX, "resume-only": SIX + ("--timeout", "--force", "--pin-input"),
                   "inspection": ("--timeout", "--force", "--pin-input")}[c["mode"]]
        present = [f for f in foreign if f in words]
        assert len(present) == 1, (c["id"], present)
        return f"{c['mode']} {present[0]}"
    if g == "4j":
        flag = "--model" if after(words, "--model") != "fable" else "--independent-of"
        return f"{flag} {after(words, flag)}"
    if g == "4k":
        typed = [w for i, w in enumerate(words) if i and words[i - 1] == "--input"]
        if typed == base.DEFAULT_INPUTS:
            return "relative"
        return "through the link" if typed[0].startswith("$LINK/") else "through the real path"
    if g == "4l":
        return c["id"][3:5]
    if g == "4m":
        modes = [m for m, f in (("checker", "--"), ("inspection", "--inspection"), ("resume-only", "--resume-only"))
                 if f in c["argv"]]
        if not modes:
            return "no mode"
        if len(modes) > 1:
            return "two modes: " + " and ".join(modes)
        if c["argv"][-1] == "--":
            return "checker mode with nothing after --"
        missing = [f for f in ("--repo", "--slug", "--stage", "--input") if f not in words]
        if missing:
            return f"no {missing[0]} in {modes[0]} mode"
        for flag, plain in (("--repo", "$REPO"), ("--slug", "acme")):
            if after(words, flag) != plain:
                return f"{flag} {after(words, flag)} in {modes[0]} mode"
        if after(words, "--stage") not in ("spec", STAGE_I):
            return f"--stage {after(words, '--stage')} in {modes[0]} mode"
        typed = [w for i, w in enumerate(words) if i and words[i - 1] == "--input" and w not in base.DEFAULT_INPUTS]
        assert len(typed) == 1, (c["id"], "an entry of (4m) names one fault", typed)
        return f"--input {typed[0]} in {modes[0]} mode"
    raise AssertionError(c["id"])


def test_C_GATE_01_r4_fixture_holds_the_claims_whole_check_list():
    """@claim C-GATE-01 round 4, B_f (fixtures/known-bad/C-GATE-01.cli.json, key round4_cases): one entry per line of
    the claim's check list, (4a) to (4m), each named by the value the claim names (CLAIM_LIST is copied from the claim
    text, not from the fixture, so a dropped, edited or tidied entry reads red here and can never shrink the
    parametrized tests above into a vacuous pass); (4l) with two of its lines from (4m); entry ids unique; every entry
    with a mode, an expectation, a colour and a why, a RED one with its red_reason; every refused line that holds
    --expect-input-hash or --expect-input-stamp with a twin (0.7 twin rule), and so every refused (4c), (4d), (4i) and
    (4m) line but the help requests; every known-good line with the row it records; every family holding a known-good
    line or twins, so a driver that refuses everything reads red. today: GREEN (it reads the fixture alone, beside the
    driver cases above)."""
    ids = [c["id"] for c in CASES]
    assert len(ids) == len(set(ids)), "duplicate ids"
    found = {}
    for c in CASES:
        assert c["group"] in GROUPS and c["mode"] in base.MODES and c["expect"] in ("usage", "object"), c["id"]
        assert c["today"] in ("RED", "GREEN") and c["why"].strip(), c["id"]
        assert c["today"] == "GREEN" or c.get("red_reason", "").strip(), (c["id"], "a RED entry needs red_reason")
        assert isinstance(c["argv"], list) and all(isinstance(x, str) for x in c["argv"]), c["id"]
        check_codepoints(c)
        if c["expect"] == "usage":
            if any(f in c["argv"] for f in EXPECT_FLAGS) or c["group"] in ("4c", "4d", "4i", "4m"):
                assert c["twin"] is not None or c.get("help"), (c["id"], "the twin rule needs a twin")
        else:
            assert c["twin"] is None and c.get("record"), (c["id"], "a known-good line names the row it records")
        found.setdefault((c["group"], c["expect"]), set()).add(claim_key(c))
    for key, want in CLAIM_LIST.items():
        assert want <= found.get(key, set()), (key, "missing", sorted(want - found.get(key, set())))
    # (4l) names one refused line of each of (4a)-(4j) and TWO of (4m): the key set above counts a group once
    assert len([c for c in NOTHING_CREATED if c["id"].startswith("4l_4m_")]) >= 2, "(4l) names two lines of (4m)"
    for g in GROUPS:
        if g == "4l":  # (4l) re-runs lines of the other groups; its own rule sits in the test of its own
            continue
        refuse = [c for c in CASES if c["group"] == g and c["expect"] == "usage"]
        assert refuse, (g, "no refused line")
        assert (g, "object") in found or all(c["twin"] or c.get("help") for c in refuse), (g, "no known-good side")
