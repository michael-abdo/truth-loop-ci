r"""Round-5 tests for gate_phase.py, the report lane (truth-loop v2, build step 7; gate-phase spec revision 9).

Claims (docs/specs/gate-phase-claims.md): C-GATE-16 round 5 (R-GATE-07 with R-GATE-05 token 4 and R-GATE-12's
blanks; K-7, L-4, M-8, D19), cases (5a) to (5p), mutants M80 to M91: an inspection row lands only when the report
states `--status` (claims 0.8: FIRSTLINE(text).strip() == VL(status), text = the file's bytes decoded UTF-8 with
replacement, FIRSTLINE = the text up to its first `\n`); every other readable report ends as token 4 case two
(`report_unreadable`, a detail that holds the word `verdict`, exit 2, no row, `TRUTHSNAP` equal, the report file
untouched); a report that cannot be read is case one, its detail the path as passed (D19); a row stores
`independent_of: <author, trimmed>`, one `\n`, then the file's text whole, the verdict line as written (L-4, M-8).
C-GATE-17 round 5: carry only, each case that reaches the report re-runs with a stating report.
Review additions to the same rule, cases (5q) to (5t), mutants M85b, M85c, M85d, M84b and M90c: blanks at the edge of
`str.isspace()` that a hand-made list misses (one case holds all 28 that are no line feed), the controls next to
them that are no blank, look-alikes that Unicode folding would join, and a first line longer than any read buffer.

Known-bad fixtures: fixtures/known-bad/C-GATE-16.r5.json (`round5_cases`, counted by letter; `round5_carry`, the
(5p) carry list), fixtures/known-bad/C-GATE-16.report.json (`report_cases`, the review additions, counted by letter)
and fixtures/known-bad/C-GATE-17.r5.json (`round5_cases`, the C-GATE-17 carry list). Every case carries `today`, a
`why` and, when RED, the `red_reason` measured against the revision-2 driver of this tree.

The round-5 carry rule (claims 0.8): a locked or round-4 case that expects an inspection row keeps every assertion
and re-runs with its report text, byte for byte, behind `verdict: <status>` and one `\n`; asserts on the stored
report and on `report_bytes` are computed from the file as written (a locked literal moves by that line). The
carried descriptors are read as they are, never edited; `d_report_file_empty` and `4e_empty_report_records` have no
carried form (the round-5 superseded table; (5e) carries the claim). The locked and round-4 tests stay untouched and
read red on a revision-9 build by design until the test author's retire commit.

Shared helpers come by explicit import, never copied: the locked module test_gate_phase.py (Site world under
tmp_path, driver runner, the two stores read back, ledger.py as its own `python3 -I` subprocess) and the round-4
stamp lane test_gate_phase_r4_stamp.py (KS / assert_ks, STAMP, TRUTHSNAP, PROBE, INSPECT, the planted verbs, the
refusal and row checks, the round-4 carry runner). What round 5 adds lives here: VL, FIRSTLINE, the stating test,
the escaped-byte reader, the stored-report oracle (5m) and the stating-report transform of the carry.

Evidence floor (claims 0.6): every driver run is its own `[sys.executable, "-I", SCRIPT, ...]` process on a fresh
repo under tmp_path, from an empty cwd (the repo's parent for the relative cases), HOME and XDG_CACHE_HOME pointed
at empty folders; every case reads the exit code AND stdout parsed whole AND both ledger stores AND the report
file's state. FIRSTLINE, VL and every expected stored report are computed in this process from the fixture's bytes,
never through the driver (R17).

Red today: the driver of this tree implements revision 2; its --resume-only answer carries no `input_stamp` and its
parser knows neither --expect-input-hash nor --expect-input-stamp, so every driver case reads red (each case's
`red_reason`). Green today: the two self-checks (the oracle and the descriptors), which run no driver.

Override, for the mutation sweep only: GATE_PHASE_SCRIPT=<a copy named gate_phase.py with ledger.py beside it>;
test_gate_phase reads it at import, so every helper here runs that driver. ledger.py as the oracle always runs from
this folder.
"""
import os
import sys

import pytest

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)

import test_gate_phase_r4_stamp as r4s  # noqa: E402  the round-4 stamp lane: its helpers, never its tests by name
from test_gate_phase import (  # noqa: E402  the locked module stays the single copy of every shared helper
    DEFAULT_INPUTS, case_ids, fixture, gate_records, stderr_text)
from test_gate_phase import plugin_ledger_untouched  # noqa: E402,F401  suite-wide guard: the plugin's ledger never changes
from test_gate_phase_r4_stamp import site  # noqa: E402,F401  the StampSite world (modes restored in its finally)

HASH0, INSP = r4s.HASH0, r4s.INSP
COLOURS = ("RED", "GREEN")


# ---- claims 0.8: the verdict line, computed here from bytes, never read back from a driver ---------------------------
def vl(status):
    """VL(st): `verdict: ` then the status, lower case, one space after the colon, nothing else."""
    return "verdict: " + status


def firstline(text):
    """FIRSTLINE(text): the text up to its first `\\n`, or all of it when it holds none (no other line break counts)."""
    cut = text.find("\n")
    return text if cut < 0 else text[:cut]


def decoded(raw):
    return raw.decode("utf-8", "replace")


def states(raw, status):
    """A report states `status` exactly when FIRSTLINE(text).strip() == VL(status), str.strip() with no argument."""
    return firstline(decoded(raw)).strip() == vl(status)


_ESCAPES = {"n": 0x0A, "r": 0x0D, "t": 0x09, "\\": 0x5C}
_HEX = "0123456789abcdefABCDEF"


def unescape(text):
    """The fixture's escaped byte string: printable ASCII stands for itself; a backslash starts one of `\\n`, `\\r`,
    `\\t`, `\\\\` or `\\xHH` (one byte). Anything else is a broken fixture, never guessed at."""
    out, i = bytearray(), 0
    while i < len(text):
        c = text[i]
        if c != "\\":
            assert 0x20 <= ord(c) < 0x7F, ("an escaped byte string holds printable ASCII and escapes only", repr(c))
            out.append(ord(c))
            i += 1
            continue
        nxt = text[i + 1] if i + 1 < len(text) else ""
        if nxt in _ESCAPES:
            out.append(_ESCAPES[nxt])
            i += 2
        elif nxt == "x":
            pair = text[i + 2:i + 4]
            assert len(pair) == 2 and all(ch in _HEX for ch in pair), ("a \\x escape takes two hex digits", text[i:i + 4])
            out.append(int(pair, 16))
            i += 4
        else:
            raise AssertionError(("an unknown escape in the fixture", text[i:i + 2]))
    return bytes(out)


def without_paths(detail, path):
    """The detail with every spelling of the report path taken out, so a word can never be found inside a folder
    name: `verdict` must come from the driver's words, not from the path it may print beside them."""
    spellings = {path, os.path.abspath(path), os.path.realpath(path), os.path.normpath(path)}
    for p in sorted(spellings, key=len, reverse=True):
        detail = detail.replace(p, "")
    return detail


def stored_report_oracle(rec, obj, raw, indep, status):
    """(5m) on one recording run: report == `independent_of: ` + A.strip() + `\\n` + text (text = the file's bytes as
    this test decodes them); the stored line 2 is the file's line 1 as written, and trimmed it reads VL(status);
    report_bytes == the stored report's UTF-8 length."""
    text = decoded(raw)
    want = "independent_of: " + indep.strip() + "\n" + text
    assert rec["report"] == want, ("(5m): the stored report is not the indep line plus the file's whole text",
                                   rec["report"][:160], want[:160])
    lines = rec["report"].split("\n")
    assert len(lines) >= 2 and lines[1] == firstline(text), ("(5m): line 2 is not the file's line 1 as written",
                                                             lines[:2])
    assert lines[1].strip() == vl(status), ("(5m): the stored line 2, trimmed, does not read VL(status)", lines[1])
    assert rec["status"] == status and rec["checker"] == "inspection", (rec["status"], rec["checker"])
    assert obj["report_bytes"] == len(rec["report"].encode("utf-8")), (obj["report_bytes"], len(rec["report"]))


def case_bytes(case):
    """The report's bytes: `report_escaped` unescaped, or `report_parts` ([escaped byte string, times] pairs) joined;
    None for a report that does not exist."""
    if case.get("report_missing"):
        return None
    if "report_parts" in case:
        out = []
        for part, times in case["report_parts"]:
            assert 1 <= times <= MAX_REPEAT, (case["name"], part[:20], times)
            out.append(unescape(part) * times)
        return b"".join(out)
    return unescape(case["report_escaped"])


def write_bytes(path, raw):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "wb") as f:
        f.write(raw)
    return path


# ---- the round-5 descriptor of C-GATE-16 -------------------------------------------------------------------------
LETTER_COUNTS = {"5a": 2, "5b": 2, "5c": 5, "5d": 2, "5e": 3, "5f": 9, "5g": 1, "5h": 9, "5i": 4, "5j": 4, "5k": 2,
                 "5n": 5}  # the claim's Check, counted by letter: a case lost or added changes this and the claim
CASE_KEYS = {"name", "letter", "status", "report_escaped", "report_parts", "report_missing", "report_spelling", "model",
             "independent_of", "relative", "between", "expect_hash", "expect_stamp", "fresh", "control", "expect",
             "why", "today", "red_reason"}
EXPECT_KEYS = {"outcome", "exit", "error_prefix", "detail_has", "detail_is_report_path", "detail_names_model", "states",
               "stored_report_oracle", "stored_first_line", "stored_line2", "stored_contains", "no_truth_after"}
DETAIL_RULES = ("detail_has", "detail_is_report_path", "detail_names_model")
REPORT_LETTER_COUNTS = {"5q": 4, "5r": 2, "5s": 2, "5t": 2}  # C-GATE-16.report.json, the review additions, by letter
BETWEEN_VERBS = {"mkdir", "passrow", "rm"}
CONTROL_KEYS = {"report_escaped", "error_prefix"}
MAX_REPEAT = 2_000_000  # one part of a long report repeats at most this often: a broken fixture never makes a huge file
LONG_LINE = 1_048_576   # every read buffer the claim names (4 096, 8 192, 65 536, 1 MiB) sits at or below this


def r5_doc():
    doc = fixture("C-GATE-16.r5")
    assert doc["claim"] == "C-GATE-16" and doc.get("why"), doc.get("claim")
    return doc


def report_doc():
    doc = fixture("C-GATE-16.report")
    assert doc["claim"] == "C-GATE-16" and doc.get("why"), doc.get("claim")
    return doc


def r5_cases():
    """`round5_cases` of C-GATE-16.r5.json, checked by `checked_cases`."""
    doc = r5_doc()
    return checked_cases(doc["round5_cases"], LETTER_COUNTS, doc["counts_by_letter"])


def report_cases():
    """`report_cases` of C-GATE-16.report.json, the review additions (5q) to (5t), checked by `checked_cases`."""
    doc = report_doc()
    return checked_cases(doc["report_cases"], REPORT_LETTER_COUNTS, doc["counts_by_letter"])


def checked_cases(cases, pinned, in_fixture):
    """The cases of one fixture list, each checked for the keys a reader here reads (a key nobody reads would pass for
    nothing), one detail rule per refusal, a non-empty `why` and a colour (RED carries its `red_reason`); the counts by
    letter are pinned here and in the descriptor alike. An empty parametrize list skips without a word, so a lost
    case reads red here instead."""
    names = [c["name"] for c in cases]
    assert len(names) == len(set(names)), names
    got = {}
    for c in cases:
        got[c["letter"]] = got.get(c["letter"], 0) + 1
    assert got == pinned == in_fixture, (got, in_fixture)
    for c in cases:
        name, exp = c["name"], c["expect"]
        assert set(c) <= CASE_KEYS, (name, sorted(set(c) - CASE_KEYS))
        assert set(exp) <= EXPECT_KEYS, (name, sorted(set(exp) - EXPECT_KEYS))
        assert name.startswith(c["letter"] + "_") and c.get("why"), name
        assert c.get("today") in COLOURS and (c["today"] == "RED") is bool(c.get("red_reason")), name
        assert c["status"] in ("pass", "fail"), name
        sources = [k for k in ("report_escaped", "report_parts") if k in c]
        assert len(sources) + bool(c.get("report_missing")) == 1, (name, "one source: bytes, parts or a missing report")
        for part in c.get("report_parts", []):
            assert len(part) == 2 and isinstance(part[0], str) and isinstance(part[1], int), (name, part[:1])
        if exp["outcome"] == "row":
            assert exp["exit"] == (0 if c["status"] == "pass" else 1) and exp["states"] is True, name
            assert exp.get("stored_report_oracle") is True, (name, "(5m) on every recording case")
            assert not any(k in exp for k in DETAIL_RULES + ("error_prefix",)), name
        else:
            assert exp["outcome"] == "refusal" and exp["exit"] == 2 and exp.get("error_prefix"), name
            assert sum(k in exp for k in DETAIL_RULES) == 1, (name, "exactly one detail rule per refusal")
            assert ("states" in exp) is bool(sources), (name, "a written report says whether it states")
        for step in c.get("between", []):
            assert len(step) == 1 and set(step) <= BETWEEN_VERBS, (name, step)
        if c.get("fresh"):
            assert not c.get("between") and "control" in c, (name, "a fresh world has no steps, and its control")
        if "control" in c:
            assert set(c["control"]) == CONTROL_KEYS and c["letter"] == "5n", (name, sorted(c["control"]))
        for k in ("expect_hash", "expect_stamp"):
            assert c.get(k) in (None, "HASH0"), (name, k)
    return cases


# ==== self-checks (no driver run; GREEN today) ===========================================================================
def test_C_GATE_16_r5_oracle_self_check_firstline_states_and_escapes_say_no():
    """@claim C-GATE-16 — GREEN today, no driver run: the oracle this lane computes in its own process can say no.
    `unescape` reads every escape and refuses broken ones; `states` accepts a verdict line with blanks (str.isspace)
    at its ends and refuses every near miss the claim lists (another word, case, inner blanks, a mark that is no
    blank, a break other than `\\n`, a later line, an empty file) and the review additions (the blanks at the edge of
    str.isspace, the controls beside them, a no-break space or a full-width colon inside, a long run of blanks then a
    letter); FIRSTLINE stops at `\\n` alone."""
    assert unescape("verdict: pass\\n") == b"verdict: pass\n"
    assert unescape("\\xef\\xbb\\xbf\\\\x\\r\\t") == b"\xef\xbb\xbf\\x\r\t"
    assert unescape("") == b""
    for bad in ("\\q", "\\x4", "\\xg0", "caf\u00e9", "a\x01b", "tail\\"):
        with pytest.raises(AssertionError):
            unescape(bad)
    assert firstline("a\rb\u2028c\x0bd\x0ce\nf") == "a\rb\u2028c\x0bd\x0ce" and firstline("no break") == "no break"
    yes = [b"verdict: pass", b"verdict: pass\n", b"   verdict: pass\nx", b"\tverdict: pass\r\nx\r\n",
           "\u00a0verdict: pass\u00a0\n".encode(), "\u2003verdict: pass\u3000\n".encode(), b"verdict: pass\x0c\n",
           b"verdict: pass\nverdict: fail\n", b"verdict: pass\nbad \xff\n",
           b"\x1c\x1d\x1e\x1fverdict: pass\x1f\x1e\x1d\x1c\n", "\u0085verdict: pass\u0085\n".encode(),
           "\u1680\u202fverdict: pass\u2028\u2029\u205f\n".encode(), b" " * 70000 + b"verdict: pass\n"]
    no = [b"", b"\n", b"  \n\t\n", b"verdict: fail\n", b"Verdict: pass\n", b"VERDICT: PASS\n", b"verdict:pass\n",
          b"verdict:  pass\n", b"verdict:\tpass\n", b"verdict : pass\n", b"> verdict: pass\n", b"verdict: pas\n",
          b"verdict: pass.\n", b"verdict: passed\n", b"verdict: pass, with notes\n", b"verdict: pass verdict: fail\n",
          b"# Report\nverdict: pass", b"\nverdict: pass\n", "\ufeffverdict: pass\n".encode(),
          "verdict: pass\u200b\n".encode(), b"verdict: pa\xffss\n", b"verdict: pass\rmore\n",
          "verdict: pass\u2028more\n".encode(), b"verdict: pass\x0bmore\n", b"verdict: pass\x00\n",
          b"\x1bverdict: pass\n", "verdict:\u00a0pass\n".encode(), "verdict\uff1a pass\n".encode(),
          b"verdict: pass" + b" " * 70000 + b"x\n"]
    for raw in yes:
        assert states(raw, "pass") and not states(raw, "fail"), raw
    for raw in no:
        assert not states(raw, "pass"), raw
    assert states(b"verdict: fail\r\n", "fail") and not states(b"verdict: fail\r\n", "pass")
    assert without_paths("x /a/./b verdict", "/a/./b") == "x  verdict"
    assert "verdict" not in without_paths("report_unreadable at /t/verdict-dir/r.md", "/t/verdict-dir/r.md")


def test_C_GATE_16_r5_descriptor_reports_state_what_each_case_expects():
    """@claim C-GATE-16 — GREEN today, no driver run: every report of C-GATE-16.r5.json is read by this test's own
    FIRSTLINE check and agrees with its case: a row case states its status, a case-two refusal does not (and names
    `verdict` as its detail rule), a control states the case's status. Rows and refusals sit under each status, and
    (5i) and (5j) hold their recording neighbours, so a driver that refuses every report and one that accepts every
    report both read red on the driver cases. The review additions (5q) to (5t) sit beside them: (5q) rows, (5r) and
    (5s) refusals, (5t) one of each, its reports longer than every read buffer the claim names, and one (5q) case
    holds every blank of str.isspace but the line feed at both ends (the set computed here). The counts by letter
    are pinned at collection (r5_cases, report_cases)."""
    cases = r5_cases() + report_cases()
    rows = [c for c in cases if c["expect"]["outcome"] == "row"]
    refusals = [c for c in cases if c["expect"]["outcome"] == "refusal"]
    assert rows and refusals
    for c in cases:
        exp = c["expect"]
        raw = case_bytes(c)
        if raw is not None:
            assert states(raw, c["status"]) is exp["states"], (c["name"], firstline(decoded(raw))[:80])
        if exp["outcome"] == "refusal" and exp["error_prefix"] == "report_unreadable: " and raw is not None:
            assert exp["states"] is False and exp.get("detail_has") == "verdict", c["name"]
        if "control" in c:
            assert states(unescape(c["control"]["report_escaped"]), c["status"]), (c["name"], "a control states")
    for status in ("pass", "fail"):
        assert any(c["status"] == status for c in rows) and any(c["status"] == status for c in refusals), status
    # each refusal letter of the verdict rule has a recording case in the file; (5i) and (5j) hold their own
    for letter in ("5i", "5j", "5t"):
        group = [c for c in cases if c["letter"] == letter]
        assert {c["expect"]["outcome"] for c in group} == {"row", "refusal"}, letter
    for letter, outcome in (("5q", "row"), ("5r", "refusal"), ("5s", "refusal")):
        assert {c["expect"]["outcome"] for c in cases if c["letter"] == letter} == {outcome}, letter
    for c in cases:
        if c["letter"] == "5t":
            assert len(case_bytes(c)) > LONG_LINE, (c["name"], "a long line is longer than every read buffer named")
    # (5q) one case holds every blank of str.isspace but the line feed at both ends, the set computed here over the
    # whole code point range, so a hand-made list that misses one (M85d) reads red on the driver cases
    every = [c for c in cases if c["name"] == "5q_every_blank_both_ends"]
    assert len(every) == 1 and every[0]["expect"]["outcome"] == "row", "(5q): the every-blank case sits in the file"
    line = firstline(decoded(case_bytes(every[0])))
    blanks = [chr(cp) for cp in range(0x110000) if chr(cp).isspace() and chr(cp) != "\n"]
    lead, trail = line[:len(line) - len(line.lstrip())], line[len(line.rstrip()):]
    assert blanks and sorted(lead) == sorted(blanks) == sorted(trail), (
        "(5q): the every-blank case holds each blank once at each end", len(blanks), len(lead), len(trail))


# ==== C-GATE-16 round 5: (5a) to (5n) ====================================================================================
def place_report(site, case, raw):
    """The --report-file value passed and the paths whose state must hold: the case's bytes written in binary mode
    under the holder folder (or, for a relative case, under the repo's parent, passed relative to it); for a missing
    report a path that names no file, spelled with a `./` segment so that only the spelling as passed matches."""
    site._n += 1
    if case.get("report_missing"):
        assert case.get("report_spelling") == "dot_segment", case["name"]
        path = os.path.join(site.insp, ".", f"r5-never-written{site._n}.md")
        assert "/./" in path and not os.path.lexists(path)
        return path, [path]
    if case.get("relative"):
        rel = case["relative"]
        full = write_bytes(os.path.join(site.base, rel), raw)
        assert not os.path.isabs(rel) and not os.path.lexists(os.path.join(site.repo, rel))
        return rel, [full]
    path = write_bytes(os.path.join(site.insp, f"r5-report{site._n}.md"), raw)
    return path, [path]


def line_values(case, h, s):
    return (HASH0 if case.get("expect_hash") == "HASH0" else h, HASH0 if case.get("expect_stamp") == "HASH0" else s)


def control_alone_gives_its_token(csite, case, model, indep):
    """(5n) tautology note: the planted fault alone, beside a report that states the case's status, gives its own
    token (same_model, ledger_unwritable, ledger_stale, inputs_changed), in a world of its own, before the case trusts
    the order: exit 2, KS with error, no row in either store."""
    ctl = case["control"]
    raw = unescape(ctl["report_escaped"])
    assert states(raw, case["status"]), "a control's report states the case's status"
    h, s = r4s.start_values(csite, case)
    for step in case.get("between", []):
        r4s.plant(csite, step)
    lh, ls = line_values(case, h, s)
    csite._n += 1
    path = write_bytes(os.path.join(csite.insp, f"r5-control{csite._n}.md"), raw)
    run = r4s.observed(csite, r4s.inspect_line(model, indep, case["status"], path, lh, ls), watch=[path])
    obj, p = run.obj, run.proc
    assert p.returncode == 2 == obj["exit"], ("control", p.returncode, obj, stderr_text(p)[-300:])
    r4s.assert_ks(obj, INSP, error=True)
    assert obj["error"].startswith(ctl["error_prefix"]), ("the planted fault alone gives another token",
                                                         obj["error"], ctl["error_prefix"])
    assert (obj["status"], obj["row_id"], obj["report_bytes"]) == (None, None, None), obj
    b, a = run.before, run.after
    assert (a.gates, a.count or 0) == (b.gates, b.count or 0), ("a control landed a row", b.count, a.count)
    assert a.watch == b.watch, "the control's report file changed"


@pytest.mark.parametrize("case", r5_cases() + report_cases(), ids=case_ids)
def test_C_GATE_16_r5_first_line_states_the_status_or_no_row(site, tmp_path, case):
    """@claim C-GATE-16 — round 5 (K-7, L-4, M-8, D19), each case of C-GATE-16.r5.json and of the review additions
    C-GATE-16.report.json (5q)-(5t) through INSPECT after a fresh PROBE (or, for the fresh world, the test's own digest
    and STAMP replaced by HASH0). Refusals (5a)-(5f), (5i), (5j), (5k), (5r), (5s), (5t): `error` starts
    `report_unreadable`, exit 2, no row, status / row_id / report_bytes null, inputs / input_hash / input_stamp the
    probe's (= the disk's), KS with error, TRUTHSNAP and TREE(G) equal, the report file untouched; case two's detail
    holds `verdict` (paths taken out first), case one's detail is the path as passed. Rows (5g), (5h), (5i), (5j),
    (5q), (5t): one row, its status, exit 0 / 1, and (5m) the stored report computed here from the fixture's bytes,
    line 2 the file's line 1 as written. (5n): each planted fault alone gives its own token on a stating report
    (control); then same_model before token 4, and token 4 before 5, 6 and 7, with no .truth/ made on a fresh repo."""
    exp, status = case["expect"], case["status"]
    model, indep = case.get("model", "opus"), case.get("independent_of", "fable")
    raw = case_bytes(case)
    if raw is not None:  # the test's own FIRSTLINE check on the fixture's bytes, before any run (claims 0.8)
        assert states(raw, status) is exp["states"], (case["name"], firstline(decoded(raw)))
    if "control" in case:
        control_alone_gives_its_token(r4s.StampSite(tmp_path / "control"), case, model, indep)
    cwd = repo_arg = None
    if case.get("relative"):  # the spec's own step: run from the folder above the repo, --repo given relative
        cwd, repo_arg = site.base, os.path.relpath(site.repo, site.base)
        assert not os.path.isabs(repo_arg) and os.path.join(cwd, repo_arg) == site.repo
    h, s = r4s.start_values(site, case, repo_arg, cwd)
    for step in case.get("between", []):  # each fault planted after the case's PROBE
        r4s.plant(site, step)
    lh, ls = line_values(case, h, s)
    report, watch = place_report(site, case, raw)
    run = r4s.observed(site, r4s.inspect_line(model, indep, status, report, lh, ls), watch=watch, repo=repo_arg,
                       cwd=cwd)
    if case.get("fresh"):
        assert run.before.truth == {"exists": False}, ("a fresh case starts with no .truth/", run.before.truth)
    if exp["outcome"] == "row":
        text = decoded(raw)
        rec = r4s.expect_inspection_row(site, run, status, model, indep, text, DEFAULT_INPUTS, h, s, cwd_used=cwd)
        stored_report_oracle(rec, run.obj, raw, indep, status)
        if "stored_first_line" in exp:
            assert rec["report"].split("\n", 1)[0] == exp["stored_first_line"], rec["report"][:120]
        if "stored_line2" in exp:
            assert rec["report"].split("\n")[1] == exp["stored_line2"], rec["report"].split("\n")[:2]
        if "stored_contains" in exp:
            assert exp["stored_contains"] in rec["report"], rec["report"][:160]
        return
    prefix = exp["error_prefix"]
    r4s.expect_refusal(site, run, INSP, prefix, DEFAULT_INPUTS, hashed=True, cwd_used=cwd)
    assert (run.obj["input_hash"], run.obj["input_stamp"]) == (h, s), ("tokens 3 and 4 come after the hash: the "
                                                                        "values on disk, equal to the probe's")
    detail = run.obj["error"][len(prefix):]
    if exp.get("detail_is_report_path"):
        assert detail == report, ("case one keeps its detail: the path exactly as passed", run.obj["error"], report)
    if "detail_has" in exp:
        assert exp["detail_has"] in without_paths(detail, report), ("case two's detail holds the word",
                                                                    exp["detail_has"], run.obj["error"])
    if "detail_names_model" in exp:
        assert exp["detail_names_model"].casefold() in detail.casefold(), ("the detail names the model", detail)
    if exp.get("no_truth_after"):
        assert not os.path.lexists(site.path(".truth")), "a refusal at token 4 opened the ledger on a fresh repo"


# ==== C-GATE-16 (5p) and the C-GATE-17 carry: the round-5 carry rule (claims 0.8) ========================================
NO_CARRIED_FORM = {  # the round-5 superseded table: an empty report states nothing, so these have no stating form
    ("C-GATE-16", "cases", "d_report_file_empty"): "C-GATE-16 (5e): an empty report refuses as report_unreadable",
    ("C-GATE-16.stamp", "round4_cases", "4e_empty_report_records"): "C-GATE-16 (5e)",
}
CARRY_KEYS = {"name", "letter", "source", "key", "case", "why", "today", "red_reason"}
CARRY16_COUNTS = {"C-GATE-16": 6, "C-GATE-16.inspection": 7, "C-GATE-16.stamp": 6}


def expects_a_row(case, key):
    """A locked case whose row call, or one of whose inspection pre-runs, lands a row; a round-4 case of outcome row."""
    if key == "round4_cases":
        return case["expect"]["outcome"] == "row"
    pre = any(p.get("inspection") for p in case.get("pre_runs") or [])
    return case["expect"].get("rows_added") == 1 or pre


def carry16_derived():
    """Every locked or round-4 case of C-GATE-16 that expects a row, read from the descriptors as they are: the round-4
    carry's own list (less what it supersedes) and the round-4 row cases, less the two with no carried form."""
    out = set()
    locked = {c["name"] for c in r4s.carry_cases("C-GATE-16")}
    for src in ("C-GATE-16", "C-GATE-16.inspection"):
        for c in fixture(src)["cases"]:
            if c["name"] in locked and expects_a_row(c, "cases"):
                out.add((src, "cases", c["name"]))
    for c in fixture("C-GATE-16.stamp")["round4_cases"]:
        if expects_a_row(c, "round4_cases"):
            out.add(("C-GATE-16.stamp", "round4_cases", c["name"]))
    for k in NO_CARRIED_FORM:
        assert k in out, ("a no-carried-form case vanished from its descriptor: change NO_CARRIED_FORM", k)
    return out - set(NO_CARRIED_FORM)


def carry_entries(doc_name, list_key):
    doc = fixture(doc_name)
    entries = doc[list_key]
    names = [e["name"] for e in entries]
    assert len(names) == len(set(names)), names
    for e in entries:
        assert set(e) <= CARRY_KEYS and e.get("why"), (e["name"], sorted(set(e) - CARRY_KEYS))
        assert e.get("today") in COLOURS and (e["today"] == "RED") is bool(e.get("red_reason")), e["name"]
    return doc, entries


def r5_carry16():
    """`round5_carry` of C-GATE-16.r5.json: it must name exactly the cases the carry rule reaches (derived above from
    the descriptors), so a locked row case added or lost reads red here instead of being skipped in silence."""
    doc, entries = carry_entries("C-GATE-16.r5", "round5_carry")
    listed = {(e["source"], e["key"], e["case"]) for e in entries}
    derived = carry16_derived()
    assert listed == derived, ("the (5p) carry list differs from the cases that expect a row",
                               sorted(derived - listed), sorted(listed - derived))
    counts = {}
    for e in entries:
        assert e["letter"] == "5p" and e["name"] == "5p_" + e["case"], e["name"]
        counts[e["source"]] = counts.get(e["source"], 0) + 1
    assert counts == CARRY16_COUNTS == doc["carry_counts"], (counts, doc["carry_counts"])
    return entries


CARRY17_COUNTS = {"cases": 2, "refusal_cases": 2}


def r5_carry17(list_key):
    """`round5_cases` of C-GATE-17.r5.json: the locked cases that reach the report (the two known-good rows) and the
    two --force pairs, each found in its descriptor as it is."""
    _, entries = carry_entries("C-GATE-17.r5", "round5_cases")
    counts = {}
    for e in entries:
        assert e["source"] in ("C-GATE-17", "C-GATE-17.inspection") and "letter" not in e, e["name"]
        found = [c for c in fixture(e["source"])[e["key"]] if c["name"] == e["case"]]
        assert len(found) == 1, (e["name"], "the carried case must exist once in its descriptor")
        counts[e["key"]] = counts.get(e["key"], 0) + 1
    assert counts == CARRY17_COUNTS, counts
    return [e for e in entries if e["key"] == list_key]


def source_case(entry):
    found = [c for c in fixture(entry["source"])[entry["key"]] if c["name"] == entry["case"]]
    assert len(found) == 1, entry
    return found[0]


def stating_inspection(insp):
    """The carry rule on one locked inspection block: its report text, byte for byte, behind VL(status) and one
    `\\n`. A missing report, a folder or a named path keeps its locked form (each stops before the verdict test)."""
    insp = dict(insp)
    head = vl(insp["status"]) + "\n"
    if insp.get("report_missing") or insp.get("report_dir") or "report_path" in insp:
        return insp
    if "report_hex" in insp:
        insp["report_hex"] = head.encode("utf-8").hex() + insp["report_hex"]
    elif "report_repeat" in insp:
        insp["report_repeat"] = dict(insp["report_repeat"], head=head + insp["report_repeat"]["head"])
    else:
        insp["report_text"] = head + (insp.get("report_text") or "")
    return insp


def moved_expect(exp, status):
    """Asserts on the stored report and on report_bytes, computed from the file as written: a locked literal gains the
    verdict line right after its `independent_of:` line, and report_bytes gains that line's UTF-8 length."""
    exp = dict(exp)
    head = vl(status) + "\n"
    if "report_equals" in exp:
        first, rest = exp["report_equals"].split("\n", 1)
        exp["report_equals"] = first + "\n" + head + rest
    if "report_bytes" in exp:
        exp["report_bytes"] = exp["report_bytes"] + len(head.encode("utf-8"))
    return exp


def stating_locked_case(case):
    """A copy of a locked inspection case under the carry rule (the descriptor itself is never written): the row
    call's report and every inspection pre-run's report made stating, a setup step that writes the in-repo report
    written the same way, and the stored-report literals moved by the line."""
    case = dict(case)
    insp = case["inspection"]
    if "report_in_repo" in insp:
        case["setup"] = [dict(st, text=vl(insp["status"]) + "\n" + st["text"]) if st.get("write") == insp["report_in_repo"]
                         else st for st in case.get("setup", [])]
    case["inspection"] = stating_inspection(insp)
    if case["inspection"] != insp and "error_prefix" not in case["expect"]:
        case["expect"] = moved_expect(case["expect"], insp["status"])
    if case.get("pre_runs"):
        case["pre_runs"] = [dict(p, inspection=stating_inspection(p["inspection"])) if p.get("inspection") else p
                            for p in case["pre_runs"]]
    return case


def run_locked_carry(site, case):
    """One locked case through the round-4 carry runner (PROBE, setup, inspection pre-runs as INSPECT row calls, the
    row call, every locked assertion on the round-4 object), then (5m) on each row the case made: the pre-runs' rows
    state their status on line 2, and a recording row call's stored report is the file's text as this test reads it."""
    case = stating_locked_case(site.expand(case))
    r4s.skip_as_root(case)
    line, inputs, h, s, pre_resume, report, text, watch = r4s.carry_line(site, case)
    pres = [p["inspection"] for p in case.get("pre_runs") or [] if p.get("inspection")]
    if pres:
        for (_, rec), insp in zip(gate_records(site.repo)[-len(pres):], pres):
            assert rec["checker"] == "inspection" and rec["status"] == insp["status"], rec
            assert rec["report"].split("\n")[1].strip() == vl(insp["status"]), ("(5m) on a pre-run row", rec["report"])
    run = r4s.observed(site, line, watch=watch)
    r4s.check_carried(site, run, case, inputs, h, s, pre_resume, report, text)
    if "error_prefix" not in case["expect"]:
        rec = gate_records(site.repo)[-1][1]
        with open(report, "rb") as f:
            raw = f.read()
        stored_report_oracle(rec, run.obj, raw, case["inspection"]["independent_of"], case["inspection"]["status"])
    return run


def run_round4_row_carry(site, case):
    """One round-4 row case of C-GATE-16.stamp.json as its own test runs it (PROBE, the report recipe: a link, a
    relative path with a decoy in the repo; INSPECT; the row and its first stored line), with the recipe's text,
    byte for byte, behind VL(status) and one `\\n`, then (5m)."""
    exp, status = case["expect"], case["status"]
    assert exp["outcome"] == "row" and exp["exit"] == (0 if status == "pass" else 1), exp
    recipe = dict(case["report"])
    body = recipe.pop("text") if "text" in recipe else recipe.pop("first_line") + "\n" + recipe.pop("body")
    recipe["text"] = vl(status) + "\n" + body
    cwd = repo_arg = None
    if "relative" in recipe:
        cwd, repo_arg = site.base, os.path.relpath(site.repo, site.base)
    h, s = r4s.start_values(site, case, repo_arg, cwd)
    for step in case.get("between", []):
        r4s.plant(site, step)
    report, text, watch = r4s.build_report16(site, recipe)
    assert text == recipe["text"] and states(text.encode("utf-8"), status)
    run = r4s.observed(site, r4s.inspect_line(case["model"], case["independent_of"], status, report, h, s),
                       watch=watch, repo=repo_arg, cwd=cwd)
    rec = r4s.expect_inspection_row(site, run, status, case["model"], case["independent_of"], text, DEFAULT_INPUTS,
                                    h, s, cwd_used=cwd)
    moved = moved_expect(exp, status)
    if "report_first_line" in moved:
        assert rec["report"].split("\n", 1)[0] == moved["report_first_line"], rec["report"][:120]
    if "report_equals" in moved:
        assert rec["report"] == moved["report_equals"], rec["report"][:120]
    if "report_bytes" in moved:
        assert run.obj["report_bytes"] == moved["report_bytes"], run.obj["report_bytes"]
    stored_report_oracle(rec, run.obj, text.encode("utf-8"), case["independent_of"], status)


@pytest.mark.parametrize("entry", r5_carry16(), ids=case_ids)
def test_C_GATE_16_r5_carry_row_cases_keep_their_assertions_on_a_stating_report(site, entry):
    """@claim C-GATE-16 — (5p), the round-5 carry rule (claims 0.8): each locked or round-4 case of this claim that
    expects a row (the `fine` pre-run of c4 included) re-runs with its report text behind `verdict: <status>` and one
    `\\n` and keeps every assertion: exit code, ok, status, the row in both stores (checker inspection, model
    M.strip(), the `independent_of:` line, no cap, CRLF and invalid bytes and a BOM on line 2 kept), the error token
    and detail of c4's missing report, F untouched, TREE(G), KS, resume null, the probe's hash and stamp; the
    stored-report literals move by the line, and (5m) holds on every row it lands."""
    case = source_case(entry)
    if entry["key"] == "round4_cases":
        run_round4_row_carry(site, case)
    else:
        run_locked_carry(site, case)


@pytest.mark.parametrize("entry", r5_carry17("cases"), ids=case_ids)
def test_C_GATE_17_r5_carry_different_names_record_on_a_stating_report(site, entry):
    """@claim C-GATE-17 — round 5, carry: the locked known-good rows (`opus` against `fable`; `opus` against `op us`,
    an inner space making another name) re-run with a stating report and keep every assertion: one row, exit 0, the
    model trimmed, the report literal and report_bytes moved by the verdict line (27 + 14), KS, resume null; (5m) on
    the row. A driver that refuses every inspection, or compares names after dropping blanks, reads red."""
    run_locked_carry(site, source_case(entry))


@pytest.mark.parametrize("entry", r5_carry17("refusal_cases"), ids=case_ids)
def test_C_GATE_17_r5_carry_force_pair_twin_answers_same_model_with_either_report(site, tmp_path, entry):
    """@claim C-GATE-17 — round 5, carry of the two locked --force pairs: INSPECT with --force is a usage refusal
    (stderr names gate_phase.py's usage, stdout empty, exit 2, no row, TRUTHSNAP and the record unchanged); its twin,
    the same line without --force in a fresh world, must end in the same_model object the locked control names, run
    once with the locked report (token 3 comes before token 4, claims 0.8) and once with a stating report (the
    claim's round-5 paragraph), so the refusal belongs to --force and the equal names refuse before any report test."""
    case = source_case(entry)
    exp = case["expect"]
    expanded = site.expand(case)
    line, *_ = r4s.carry_line(site, expanded)
    assert "--force" in line
    before = r4s.World(site)
    p, _ = site.run_driver(site.driver_cmd(line))
    after = r4s.World(site)
    err = stderr_text(p)
    assert p.returncode == 2 == exp["exit"] and p.stdout == b"", (p.returncode, p.stdout[:200], err[-300:])
    assert "usage" in err.lower() and "gate_phase.py" in err and exp["stderr_contains"] in err.lower(), err[-400:]
    assert after.truth == before.truth and after.jsonl == before.jsonl and after.count == before.count
    assert after.tree == before.tree and after.lists == before.lists
    assert os.path.exists(site.sentinel) is exp["sentinel"] is False
    ctl = case["control"]
    assert ctl["expect"].get("error_prefix") == "same_model: ", ("the twin keeps the locked control", ctl["expect"])
    twin = dict(case, name=case["name"] + " twin", expect=ctl["expect"],
                flags=[f for f in case["flags"] if f not in ctl["drop_flags"]])
    # the locked report: the twin ends at token 3, so it keeps its report as locked (claims 0.8)
    r4s.run_carried(r4s.StampSite(tmp_path / "twin-locked"), twin)
    # the stating report (the claim's round-5 paragraph): same_model all the same, the report never decides it
    run = run_locked_carry(r4s.StampSite(tmp_path / "twin-stating"), twin)
    assert run.obj["error"].startswith("same_model: ") and run.obj["row_id"] is None, run.obj
