"""Round-3 tests for pin_pull.py, the pin writer: its comment rule and its binary probe (truth-loop v2).

Claims: docs/specs/dashboard-match-claims.md, C-DASH-09 u, v, w and C-DASH-10 k, l, m: the cases the tightening
round 3 added for faults the round-2 tests let live (claims section 2; loopholes 40, 41, 44), plus the cases the
round-3 review added (the closing and opening lines of a comment, a closer in the middle of its line, a stray
closer, comments closed on the title line and on the pin line, a second opener, two openers and one closer, an
opener inside a fence, a blank line inside a comment; a NUL past the 8192nd byte after multibyte padding;
bytes that are not a NUL: control bytes, bytes that are not UTF-8, a character the window cuts in two; the NUL
shift of C-DASH-10 m). C-DASH-09 s's contrast `a<!--x-->b.json` runs beside u's `a<!---->b.json` in both
modes. Known-bad fixtures: fixtures/known-bad/C-DASH-09.pin.json (sub-lists path_opens_html_comment and
comment_state) and C-DASH-10.pin.json (sub-lists binary_probe, probe_contrasts and nul_shift). Shared
machinery comes from test_pin_pull.py and test_dashboard_match.py by explicit import (never a test function):
the §0.7 documents, the subprocess runner with its read-only oracle, the writer's case runner with the byte
oracle of the claims, the checker's parse(), the variant machinery.

Evidence floor (claims §0.8): every run is `python3 -I pin_pull.py --spec S --pull R [--check]` in its own
process with a PATH-only env, from an empty cwd, on fresh files under the test's temp dir. Each case runs in
both modes (C-DASH-10 l): the plain run, with S at 0o444 when it must answer `unchanged` (a writer that
rewrites identical bytes fails) and writable otherwise, the one spec allowed to change only when the case
expects a write; then `--check` on fresh files with S at 0o444 and nothing allowed to change. The expected
bytes come twice, from the fixture's whole-file text and from test_pin_pull's oracle over the bytes the test
wrote, and both must hold; the live pin after a run comes from the test's own §0.3 scan; the checker's
verdict on S as the plain run left it closes each case. Every case except the byte-offset ones (`variant:
false`: k and m) also runs as a variant (random value keys, a random area id, blank lines above the title) from
DASH_MATCH_TEST_SEED. A fixture-shape guard fails when a sub-list comes up empty, shortened, renamed or
retagged, because pytest skips an empty parametrize list without a word.

Status today: every test here reads GREEN on the writer as it stands except the two refusing cases of
C-DASH-10 m (`shift_lands_at_8191` and `shift_lands_at_7000`), which read RED by design: the writer probes the
bytes it read, so a malformed pin line it shrinks can pull a NUL from past byte 8192 into the first 8192 bytes
of the file it writes, and the checker, a rerun and `--check` then refuse that file as `spec_binary`. They turn
GREEN when the writer probes the bytes it would write. Each other test turns RED under the fault the claims name
for it: the closer searched from the `<` of the opener or one to three characters in, or from five (u, v);
comment state dropped after one line, stuck open, or ended by anything but the first closer, a closer that has
to end its line or fill it, the first opener taken for the last, a closing or opening line read as live, an
opener inside a fence read as opening a comment, a blank line read as ending one (w); the probe over 8191 or
8193 bytes, the whole spec, its tail, its characters, the lines of its first 8192 bytes, or the record, or a
probe that takes a control byte, a byte that is not UTF-8 or a character cut by the window for binary (k); the
probe of the new bytes over 8191 or 8193 bytes, the whole file, one window of the 8192, inserts only, after
the write, in write mode only, or with another token (m). One mutant has no test to read RED, because none can:
a probe on a replace alone is the whole probe (m), since an insert never moves a NUL into the window.
"""
import json
import os
import random
import re
import sys

import pytest

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)

from test_dashboard_match import (  # noqa: E402  explicit names only; `baseline` is re-exported as a fixture
    FIX, G_NOW, G_PULL, G_SPEC_LINES, G_SPEC_TEXT, VARIANT_SEED, WRITER, apply_edits, assert_baseline, baseline,
    fill_hash, parse, rename_keys, run_checked, sha256, swap_area, variant_of)
from test_pin_pull import (  # noqa: E402  explicit names only; `writer_baseline` is re-exported as a fixture
    PIN_CANDIDATE_RE, PIN_LINE_RX, assert_forged_verdict, assert_refused_in_both_modes, assert_writer_baseline,
    assert_writer_case, first_difference, inert_flags, materialize_writer, opens_comment, oracle, parse_writer,
    path_cannot_be_pinned, pin_line_for, pin_path_of, reads_back, readonly_spec, run_writer_case, spec_bytes_now,
    split_lines, writer_baseline)

__all__ = ["baseline", "writer_baseline"]  # the session baselines, used here as fixtures

G_TOKEN = re.compile(r"<G_spec:(\d+)(?:-(\d+))?>")  # the fixture's stand-in for G_spec's lines a (through b)
PROBE = 8192  # claims §0.1: the probe is exactly data[:8192]


def pin_fixture(cid):
    """The round-3 sub-lists in fixtures/known-bad/<cid>.pin.json (test_dashboard_match.fixture reads <cid>.json)."""
    with open(os.path.join(FIX, f"{cid}.pin.json"), encoding="utf-8") as f:
        obj = json.load(f)
    assert obj["claim"] == cid, obj.get("claim")
    return obj


def spec_text_of(tokens):
    """The fixture's line list as text, every line ending in LF; `<H>` stays for fill_hash."""
    out = []
    for t in tokens:
        m = G_TOKEN.fullmatch(t)
        if m:
            a = int(m.group(1))
            out += G_SPEC_LINES[a - 1:int(m.group(2) or a)]
        else:
            out.append(t)
    return "\n".join(out) + "\n"


def fixture_bytes(tokens, h, info=None):
    """The fixture's whole-file text as bytes, under the variant's renames and blank lines when there is one."""
    text = spec_text_of(tokens)
    if info:
        text = "\n" * info["shift"] + rename_keys(swap_area(text, info["area"]), info["keys"])
    return fill_hash(text, h).encode("utf-8")


def live_pins(data):
    """1-based numbers of the pin candidates the test's own §0.3 scan leaves live (non-inert)."""
    texts = [ln[0].decode("utf-8", "replace") for ln in split_lines(data)]
    return [i + 1 for i, (t, dead) in enumerate(zip(texts, inert_flags(texts))) if not dead and PIN_CANDIDATE_RE.match(t)]


def opens_comment_from(text, k):
    """§0.3's one-line rule with the closer searched from k characters past the `<` of the last `<!--`. The
    claims' rule is k = 4 (opens_comment); loophole 40 names k = 0 (the `<`), k = 3 and k = 5."""
    i = text.rfind("<!--")
    return i >= 0 and "-->" not in text[i + k:]


def mode_fields(want, mode):
    """One fixture verdict ({exit, action | reason | error_prefix}) as test_pin_pull case fields for one mode:
    --check always with S at 0o444; the plain run with S at 0o444 when it must answer unchanged."""
    out = {"expect_exit": want["exit"], "argv_extra": ["--check"] if mode == "check" else [],
           "chmod_spec_readonly": mode == "check" or want.get("action") == "unchanged"}
    if want["exit"] == 2:
        out["expect_error_prefix"] = want["error_prefix"]
    elif want["exit"] == 1:
        out.update(expect_action="none", expect_reason=want["reason"])
    else:
        out["expect_action"] = want["action"]
    return out


def answer(obj):
    return {k: obj[k] for k in ("exit", "action", "reason") if k in obj}


def other_mode(plain):
    """C-DASH-10 l, from the plain run's own object: what --check must answer on the same bytes."""
    if plain["exit"] == 0 and plain["action"] in ("inserted", "replaced"):
        return {"exit": 1, "action": "none", "reason": {"inserted": "not_pinned", "replaced": "pin_drift"}[plain["action"]]}
    return answer(plain)


def assert_checker_on(root, run, want):
    """The checker's verdict on S as it stands: exit 2 with the named token; or the exit and the codes in order,
    `formulas` when named, and on exit 0 the record read at the pin (pull_sha256 = the test's hash of R)."""
    cp = run_checked(root, ["--spec", run["spec_arg"], "--now", G_NOW], run["cwd"])
    cobj = parse(cp)
    assert cp.returncode == want["exit"], (cp.returncode, want, cobj)
    if want["exit"] == 2:
        assert cobj["error"].split(":", 1)[0] == want["error_prefix"], cobj["error"]
        return cobj
    assert [f["code"] for f in cobj["findings"]] == want["codes"], cobj["findings"]
    if "formulas" in want:
        assert cobj["formulas"] == want["formulas"], cobj
    if want["exit"] == 0:
        assert cobj["pull"] == run["resolved_pull"] and cobj["pull_sha256"] == sha256(run["rec_bytes"]), cobj
        assert cobj["spec_sha256"] == sha256(spec_bytes_now(run)), cobj
    return cobj


def assert_rerun_unchanged(root, run, first):
    """After a write, S at 0o444: a plain rerun says unchanged with the same sha256 and the bytes stay."""
    written = spec_bytes_now(run)
    with readonly_spec(run, True):
        again = run_checked(root, run["argv"], run["cwd"], script=WRITER)
    obj = parse_writer(again)
    assert again.returncode == 0 and obj["action"] == "unchanged" and obj["sha256"] == first["sha256"], obj
    assert spec_bytes_now(run) == written


# ---- C-DASH-09 u: a path whose `-->` borrows the opener's dashes ----------------------------------------------
U = pin_fixture("C-DASH-09")["path_opens_html_comment"]


def assert_u_refused(root, case, v=None):
    """One u case (or its variant v): the pin line would open comment state, so path_not_pinnable in both modes
    and on a plain rerun, bytes identical, the checker still PULL_UNPINNED."""
    p, run = run_writer_case(root, v or case)
    rel = pin_path_of(run)
    h = sha256(run["rec_bytes"])
    line = pin_line_for(run["spec_arg"], run["pull_arg"], h)[1].decode("utf-8")
    m = PIN_LINE_RX.fullmatch(line)
    opener = rel.rfind("<!--")
    assert rel == case["pull_name"] and rel.find("-->", opener) - opener == case["closer_offset"], (rel, case["closer_offset"])
    assert opens_comment(rel) and not any(ch.isspace() for ch in rel), repr(rel)  # precondition
    assert m and m.group(1) == rel and inert_flags([line]) == [True], line  # well-formed to §0.5, yet inert
    assert path_cannot_be_pinned(rel) and not reads_back(rel, h), repr(rel)
    obj = assert_refused_in_both_modes(root, p, run)
    assert answer(obj) == {"exit": case["check"]["exit"], "action": "none", "reason": case["check"]["reason"]}, obj
    again = run_checked(root, run["argv"], run["cwd"], script=WRITER)
    assert parse_writer(again) == obj and spec_bytes_now(run) == run["before"], (parse_writer(again), obj)
    return run


def assert_u_contrast(root, contrast, v=None):
    """A pinnable contrast (or its variant v): inserted, the checker then exits 0 at the pin, a rerun at 0o444
    says unchanged; on fresh files --check at 0o444 says not_pinned, bytes identical, the checker PULL_UNPINNED."""
    case = v or contrast
    (root / "plain").mkdir()
    p, run = run_writer_case(root / "plain", case)
    rel = pin_path_of(run)
    h = sha256(run["rec_bytes"])
    assert rel == contrast["expect_pin_path"] and not path_cannot_be_pinned(rel) and reads_back(rel, h), repr(rel)
    if contrast["closer_offset"] is None:  # a stray closer: no `<!--` before the `-->`
        assert "<!--" not in rel and "-->" in rel and not opens_comment(rel), repr(rel)
    else:
        opener = rel.rfind("<!--")
        assert not opens_comment(rel) and rel.find("-->", opener) - opener == contrast["closer_offset"] >= 4, (rel, contrast["closer_offset"])
    first = assert_writer_case(root / "plain", p, run, case, named=v is None)
    assert first["action"] == "inserted", first
    pin = pin_line_for(run["spec_arg"], run["pull_arg"], h)[1]
    after = spec_bytes_now(run)
    assert [split_lines(after)[n - 1][0] for n in live_pins(after)] == [pin], live_pins(after)
    assert_checker_on(root / "plain", run, dict(contrast["checker"], formulas=2))
    assert_rerun_unchanged(root / "plain", run, first)
    (root / "check").mkdir()
    chk = dict(case, **mode_fields(contrast["check"], "check"), checker={"exit": 1, "codes": ["PULL_UNPINNED"]})
    p2, run2 = run_writer_case(root / "check", chk)
    obj2 = assert_writer_case(root / "check", p2, run2, chk, named=False)
    assert answer(obj2) == other_mode(first) and spec_bytes_now(run2) == run2["before"] == run["before"], obj2


def test_c_dash_09_a_path_whose_closer_begins_inside_the_opener_is_refused_in_both_modes(baseline, writer_baseline, tmp_path):
    """@claim C-DASH-09, C-DASH-10 — C-DASH-09 u, C-DASH-10 l: an unpinned spec and the record at `a<!-->b.json`
    or `a<!--->b.json`, whose `-->` begins two or three characters into the path's own `<!--`. The pin line is
    well-formed to §0.5's regex with group 1 the path, yet opens comment state (§0.3: only a `-->` past the
    opener's four characters closes it). Expected: exit 1, exactly the seven keys with reason
    path_not_pinnable, sha256 = the test's hash, bytes identical, the checker still PULL_UNPINNED; the identical
    object under --check with S at 0o444 and on a plain rerun; the forged line makes the checker exit 2
    zero_requirements. Precondition (the test's own table): the four paths of the sub-list (two refused, two
    contrasts) separate the claims' search offset (4) from 0-3, 5 and 6. A writer whose closer search starts
    at the `<` of the last `<!--`, or one or two characters in, pins `a<!-->b.json`; one that starts three in
    pins `a<!--->b.json`: the read-only oracle and the exit fail here."""
    assert_baseline(baseline)
    assert_writer_baseline(writer_baseline)
    paths = [c["pull_name"] for c in U["cases"]] + [c["pull_name"] for c in U["pinnable_contrasts"] if c["closer_offset"] is not None]
    assert paths == ["a<!-->b.json", "a<!--->b.json", "a<!---->b.json", "a<!--x-->b.json"], "fixture precondition"
    table = {k: tuple(opens_comment_from(p, k) for p in paths) for k in range(7)}
    assert table == {0: (False,) * 4, 1: (False,) * 4, 2: (False,) * 4, 3: (True, False, False, False),
                     4: (True, True, False, False), 5: (True, True, True, False), 6: (True,) * 4}, table
    assert table[4] == tuple(opens_comment(p) for p in paths), "the claims' rule is the four-character offset"
    assert len(U["cases"]) == 2 and {c["closer_offset"] for c in U["cases"]} == {2, 3}, "fixture precondition"
    for case in U["cases"]:
        root = tmp_path / case["name"]
        root.mkdir()
        run = assert_u_refused(root, case)
        assert case["forged"] == {"exit": 2, "error_prefix": "zero_requirements"}, case["forged"]
        assert assert_forged_verdict(root, run, case["forged"]) == case["pull_name"]


@pytest.mark.parametrize("contrast", U["pinnable_contrasts"], ids=lambda c: c["name"])
def test_c_dash_09_a_path_whose_comment_closes_on_the_line_is_pinned_and_check_says_not_pinned(baseline, writer_baseline, tmp_path, contrast):
    """@claim C-DASH-09, C-DASH-10 — C-DASH-09 u's contrasts and s's, C-DASH-10 l: the record at `a<!---->b.json`
    (its `-->` begins right after the opener), at `a<!--x-->b.json` (its `-->` begins after text) or at
    `a-->b.json` (a `-->` with no `<!--` before it): the comment closes on the line (§0.3) or never opens.
    Expected: inserted after the title (bytes = the test's oracle, difflib one insertion, the new line the only
    live pin), the checker then exits 0 with formulas 2 and pull_sha256 = the test's hash, and a rerun at 0o444
    says unchanged with the same sha256; on fresh files --check with S at 0o444 says not_pinned with the seven
    keys, bytes identical, the checker PULL_UNPINNED. A writer whose closer search starts five characters past
    the `<` refuses `a<!---->b.json` as path_not_pinnable, one that refuses every `<!--` (or searches from six
    on) refuses `a<!--x-->b.json`, and one that refuses every path holding `-->`, or reads a stray `-->` as an
    inert line, refuses `a-->b.json`: the exit and the action fail here."""
    assert_baseline(baseline)
    assert_writer_baseline(writer_baseline)
    assert contrast["claim_case"] in ("C-DASH-09 u (contrast)", "C-DASH-09 s (contrast)"), "fixture precondition"
    assert_u_contrast(tmp_path, contrast)


# ---- C-DASH-09 v, w: comment state on the writer's side of the scan --------------------------------------------
COMMENT_STATE = pin_fixture("C-DASH-09")["comment_state"]["cases"]
V_CASES = [e for e in COMMENT_STATE if e["claim_case"] == "C-DASH-09 v"]
W_CASES = [e for e in COMMENT_STATE if e["claim_case"] == "C-DASH-09 w"]


def assert_comment_state_entry(root, e, rng=None):
    """One comment_state entry in both modes on fresh files (as a variant when rng is given); returns the two
    writer objects. Every pin candidate in the entry's spec must be well-formed to §0.5 (a precondition of the
    test, so a live pin means what the entry says) except the lines the entry lists in `malformed_pin_lines`,
    which must be candidates the format rejects (text after the hash): the closing, opening and same-line
    entries need a candidate on a line the rule makes inert, or live and not the pin."""
    assert e["pull"] == "G_pull", "fixture precondition: the record is G_pull"
    base = {"name": e["name"], "script": "pin_pull.py", "spec_text": spec_text_of(e["spec_lines"])}
    info = None
    if rng is not None:
        base, info = variant_of(base, rng)
        print(f"variant: DASH_MATCH_TEST_SEED={VARIANT_SEED} {info}")
        assert "ACME" not in json.dumps(base, ensure_ascii=False) and "active" not in base["spec_text"], "precondition: the variant renamed the fixture"
    shift = info["shift"] if info else 0
    malformed = {n + shift for n in e.get("malformed_pin_lines", [])}  # pin candidates with text after the hash
    objs, runs = {}, {}
    for mode in ("plain", "check"):
        case = dict(base, **mode_fields(e["expect"][mode], mode))
        (root / mode).mkdir()
        p, run = run_writer_case(root / mode, case)
        h = sha256(run["rec_bytes"])
        assert run["before"] == fixture_bytes(e["spec_lines"], h, info), "precondition: the spec the entry names"
        before = split_lines(run["before"])
        cands = [i + 1 for i, ln in enumerate(before) if PIN_CANDIDATE_RE.match(ln[0].decode("utf-8"))]
        assert malformed <= set(cands), (sorted(malformed), cands, "precondition: a listed line is a pin candidate")
        for n in cands:
            m = PIN_LINE_RX.fullmatch(before[n - 1][0].decode("utf-8"))
            if n in malformed:
                assert m is None, (n, "precondition: a listed pin line carries text after its hash")
            else:
                assert m and m.group(1) == "G_pull.json", (n, "precondition: every other pin line in the entry is well-formed")
        objs[mode] = assert_writer_case(root / mode, p, run, case, named=False)
        runs[mode] = run
    plain, run = objs["plain"], runs["plain"]
    h = sha256(run["rec_bytes"])
    pin = pin_line_for(run["spec_arg"], run["pull_arg"], h)[1]
    after = spec_bytes_now(run)
    want = e["bytes_after_plain"]
    expected = run["before"] if want == "identical" else fixture_bytes(want, h, info)
    assert after == expected, first_difference(after, expected)
    live = e["expect"]["plain"]["live_pin_line"]
    assert live_pins(after) == ([] if live is None else [live + shift]), (live_pins(after), live, shift)
    if live is not None:
        assert split_lines(after)[live + shift - 1][0] == pin, "the live pin is the line the writer would write"
    assert_checker_on(root / "plain", run, e["checker_after_plain"])
    if plain["exit"] == 0 and plain["action"] in ("inserted", "replaced"):
        assert_rerun_unchanged(root / "plain", run, plain)
    assert answer(objs["check"]) == other_mode(plain), (objs["check"], plain)
    assert spec_bytes_now(runs["check"]) == runs["check"]["before"] == runs["plain"]["before"], "--check changed the spec"
    return objs


@pytest.mark.parametrize("entry", V_CASES, ids=lambda e: e["name"])
def test_c_dash_09_an_opener_whose_closer_begins_inside_it_leaves_comment_state_open_in_both_modes(baseline, writer_baseline, tmp_path, entry):
    """@claim C-DASH-09, C-DASH-10 — C-DASH-09 v, C-DASH-10 l: G_spec with `<!-->` or `<!--->` as line 2 (the
    pin now line 3) and `-->` as line 4: the pin is inert, so the plain run inserts after the title (the file =
    the title, the new pin, the opener, the old pin, `-->`, G_spec's lines 3-20, compared whole), the new line
    the only live pin, and the checker then exits 0 with formulas 2; --check at 0o444 says not_pinned, bytes
    identical. Contrasts `<!--x-->` and `<!---->` as line 2 (both close on the line, §0.3): the pin at line 3 is
    live and right, unchanged at 0o444 in both modes. A writer that reads `<!-->` or `<!--->` as closed (its
    closer search from the `<` or one to three characters in) answers unchanged on the first two, leaving a
    spec whose only pin is inert; one that searches from five inserts a second pin under `<!---->`: the action
    and the read-only oracle fail here."""
    assert_baseline(baseline)
    assert_writer_baseline(writer_baseline)
    assert_comment_state_entry(tmp_path, entry)


@pytest.mark.parametrize("entry", W_CASES, ids=lambda e: e["name"])
def test_c_dash_09_comment_state_holds_across_lines_until_the_first_closer_in_both_modes(baseline, writer_baseline, tmp_path, entry):
    """@claim C-DASH-09, C-DASH-10 — C-DASH-09 w, C-DASH-10 l: comment state across lines (§0.3). The title,
    `<!--`, a filler line, a zero-hash pin, `-->`, G_spec's lines 3-20: the pin is inert, so inserted after the
    title with the five lines kept byte for byte (--check: not_pinned). `<!--` and `-->` as lines 2 and 3 above
    the real pin: unchanged at 0o444 in both modes; above a zero-hash pin: replaced in place at line 4 (--check:
    pin_drift). `<!--` as line 1 above G_spec, with or without `-->` as the last line: no_header in both modes,
    bytes identical, the checker exits 2 zero_requirements. `<!--` as line 2 of G_spec_unpinned, never closed:
    inserted after the title (--check: not_pinned), the checker then exits 2 zero_requirements. Each: the
    whole bytes against the fixture and the oracle, the live pin from the test's own scan, the checker's
    verdict, a rerun at 0o444 after a write says unchanged. The review round's entries read §0.3 line by line:
    the opening line and the closing line of a comment are inert whatever they hold (a header, a pin
    candidate); the first later line holding `-->` closes the comment wherever the `-->` sits on it; a `-->`
    with no comment open is plain text; a comment closed on its own line leaves the line live (the title, a
    pin candidate, which the writer replaces in place); the last `<!--` of a line is its opener, so
    `<!--a--> <!--b` opens a comment and `<!--a <!--b-->` closes one; a line inside a fence opens no comment
    (the title, a fence holding `<!--`, the real pin: unchanged in both modes); a blank line inside a comment
    neither closes it nor holds it open past the closer (the title, `<!--`, an empty line, a zero-hash pin,
    `-->`: inserted after the title). A writer whose comment state drops after one line replaces the commented
    pin and finds a header under `<!--` on line 1; one whose comment state never closes inserts a second pin
    below `-->`; one that reads the closing or the opening line as live, a `-->` that must start, end or fill
    its line as no closer, any `<!--` or any `-->` as an inert line, the first `<!--` of a line as its opener,
    or the count of `<!--` against `-->` as the state, anchors or replaces on the wrong line; one that lets a
    fenced `<!--` open comment state reads the real pin as inert and inserts a second; one that ends comment
    state at a blank line replaces the commented pin: the action, the bytes and the read-only oracle fail
    here."""
    assert_baseline(baseline)
    assert_writer_baseline(writer_baseline)
    assert_comment_state_entry(tmp_path, entry)


# ---- variants: the round-3 cases under random keys, area and line offset --------------------------------------
VARIANT_ENTRIES = ([("u", c) for c in U["cases"]] + [("u_contrast", c) for c in U["pinnable_contrasts"]]
                   + [("comment_state", e) for e in COMMENT_STATE])


@pytest.mark.parametrize("kind,entry", VARIANT_ENTRIES, ids=[f"{k}-{e['name']}" for k, e in VARIANT_ENTRIES])
def test_c_dash_09_and_10_round_3_cases_hold_for_any_keys_area_and_line_offset(baseline, writer_baseline, tmp_path, kind, entry):
    """@claim C-DASH-09, C-DASH-10 (variant) — every u, v and w case (and both pinnable contrasts) with random
    value keys, a random area id and 1-3 blank lines above the title gives the same answer in both modes, the
    fixture's whole bytes under the same renames and shift, the live pin moved by the shift, and the checker's
    verdict (the forged line is the plain test's). A writer that pattern-matches the fixture text, or counts
    lines from a fixed title line, fails here. DASH_MATCH_TEST_SEED=<seed> replays."""
    assert_baseline(baseline)
    assert_writer_baseline(writer_baseline)
    rng = random.Random(f"{VARIANT_SEED}:pin_pull_scan:{entry['name']}")
    if kind == "comment_state":
        assert_comment_state_entry(tmp_path, entry, rng)
        return
    v, info = variant_of(json.loads(json.dumps(entry)), rng)
    print(f"variant: DASH_MATCH_TEST_SEED={VARIANT_SEED} {info}")
    assert "ACME" not in json.dumps(v, ensure_ascii=False) and "active" not in v["spec_text"], "precondition: the variant renamed the fixture"
    if kind == "u":
        assert_u_refused(tmp_path, entry, v)
    else:
        assert_u_contrast(tmp_path, entry, v)


# ---- C-DASH-10 k: the writer's binary probe is exactly the spec's first 8192 bytes, and never the record -------
BINARY_PROBE = pin_fixture("C-DASH-10")["binary_probe"]["cases"]


def nul_spec_edits(offset, pad="x"):
    """G_spec_unpinned with its line 16 (`- Trends.`) as `- `, the padding, a NUL, `x.`; the padding puts the NUL
    at byte `offset`: `pad` repeated (a two-byte character puts the NUL near character offset/2), with one `x`
    first when the bytes left over do not divide by the width of `pad`."""
    unpinned = apply_edits(G_SPEC_TEXT, [{"line": 2, "delete": True}]).split("\n")
    assert unpinned[15] == "- Trends.", unpinned[15]
    room = offset - (len("\n".join(unpinned[:15]).encode("utf-8")) + 1) - len("- ")
    assert room >= 0, (offset, room)
    count, rest = divmod(room, len(pad.encode("utf-8")))
    return [{"line": 2, "delete": True}, {"line": 16, "text": "- " + "x" * rest + pad * count + "<BYTE:00>x."}]


def nul_record(offset):
    """G_pull with a first top-level "note" string: `x` n times, a NUL, `x`; n puts the NUL at offset."""
    head = b'{"note": "'
    rec = head + b"x" * (offset - len(head)) + b"\x00" + b'x", ' + json.dumps(G_PULL)[1:].encode("utf-8") + b"\n"
    assert rec.index(b"\0") == offset and rec.count(b"\0") == 1, offset
    rec.decode("utf-8")  # strict: a NUL is valid UTF-8, so the fault is the JSON's alone
    with pytest.raises(ValueError):
        json.loads(rec)
    assert json.loads(rec.replace(b"\0", b"x")) == dict({"note": "x" * (offset - len(head)) + "xx"}, **G_PULL)
    return rec


@pytest.mark.parametrize("entry", BINARY_PROBE, ids=lambda e: e["name"])
def test_c_dash_10_the_writer_probes_exactly_the_specs_first_8192_bytes_and_never_the_record(baseline, writer_baseline, tmp_path, entry):
    """@claim C-DASH-10 — C-DASH-10 k (§0.1): S = G_spec_unpinned with its line 16 padded so one NUL sits at
    byte offset 4000 or 8191: exit 2 spec_binary with the three keys in both modes, bytes identical, and the
    checker too exits 2 spec_binary; at 8192 or 9000: not binary, the plain run inserts the pin after the title
    with every later byte identical and the NUL kept (moved by the new line), the checker then exits 0 with
    formulas 2 on the written file, a rerun at 0o444 says unchanged, and --check at 0o444 says not_pinned; the
    same at byte 8192 behind two-byte padding (é), where the NUL sits at character 4301. R = G_pull with a
    first "note" string holding one NUL at offset 10 or 9000: exit 1, the seven keys with reason exactly
    `record_invalid: PULL_INVALID not_json` and sha256 = the test's hash of those bytes, in both modes, bytes
    identical, the checker still PULL_UNPINNED (never exit 2: the record is not probed). The test builds the
    bytes and asserts the NUL's offset before each run; no variant (claims section 5). A probe over 8191
    bytes inserts into the 8191 spec, one over 8193 refuses the 8192 spec, one over the first 8192 characters
    of the decoded text refuses the é-padded spec, a writer that probes the record's first 8192 bytes exits 2
    on the offset-10 record, and one that probes the record's bytes from offset 8192 on (or all of them) exits
    2 on the offset-9000 record: the exit fails here."""
    assert_baseline(baseline)
    assert_writer_baseline(writer_baseline)
    assert entry["variant"] is False and entry["file"] in ("spec", "pull"), "fixture precondition"
    off = entry["offset"]
    base = {"name": entry["name"], "script": "pin_pull.py"}
    if entry["file"] == "spec":
        base["spec_edits"] = nul_spec_edits(off, entry.get("pad", "x"))
    else:
        base.update(spec_edits=[{"line": 2, "delete": True}], pull_bytes_hex=nul_record(off).hex())
    verdict = entry["verdict"]["pin_pull.py"]
    assert (off < PROBE) is (verdict["plain"]["exit"] == 2) if entry["file"] == "spec" else verdict["plain"]["exit"] == 1
    objs, runs = {}, {}
    for mode in ("plain", "check"):
        case = dict(base, **mode_fields(verdict[mode], mode))
        (tmp_path / mode).mkdir()
        p, run = run_writer_case(tmp_path / mode, case)
        data = run["before"] if entry["file"] == "spec" else run["rec_bytes"]
        assert data.index(b"\0") == off and data.count(b"\0") == 1, "precondition: one NUL at the entry's offset"
        assert b"\0" not in (run["rec_bytes"] if entry["file"] == "spec" else run["before"]), "precondition: the other file holds none"
        if "pad" in entry:  # bytes and characters part: the NUL sits at byte `off` but well below character `off`
            assert len(data[:off].decode("utf-8")) < PROBE - 1000, "precondition: the padding is wider than one byte a character"
        objs[mode] = assert_writer_case(tmp_path / mode, p, run, case, named=False)
        assert spec_bytes_now(run) == run["before"] or (mode == "plain" and objs[mode]["exit"] == 0)
        runs[mode] = run
    plain, run = objs["plain"], runs["plain"]
    if plain["exit"] == 2:
        assert objs["check"]["error"].split(":", 1)[0] == plain["error"].split(":", 1)[0] == "spec_binary", objs
    else:
        assert answer(objs["check"]) == other_mode(plain), (objs["check"], plain)
    if plain["exit"] == 0:
        pin = pin_line_for(run["spec_arg"], run["pull_arg"], sha256(run["rec_bytes"]))[1]
        old = run["before"]
        cut = old.index(b"\n") + 1
        after = spec_bytes_now(run)
        assert after == old[:cut] + pin + b"\n" + old[cut:], first_difference(after, old[:cut] + pin + b"\n" + old[cut:])
        assert after.index(b"\0") == off + len(pin) + 1 and after.count(b"\0") == 1, "the NUL kept, moved by the new line"
        assert_rerun_unchanged(tmp_path / "plain", run, plain)
    assert_checker_on(tmp_path / "plain", run, entry["verdict"]["dashboard_match.py"])
    assert spec_bytes_now(runs["check"]) == runs["check"]["before"] == runs["plain"]["before"], "--check changed the spec"


# ---- C-DASH-10 k, contrasts: no byte but a NUL makes a spec binary ---------------------------------------------
PROBE_CONTRASTS = pin_fixture("C-DASH-10")["probe_contrasts"]["cases"]
TEXT_TABLE = bytes(({7, 8, 9, 10, 12, 13, 27} | set(range(0x20, 0x100))) - {0x7F})  # the popular "is it text" table


def is_utf_8(data):
    try:
        data.decode("utf-8")
    except UnicodeDecodeError:
        return False
    return True


LAZY_PROBES = {  # four probes lazier than §0.1's; each says True when it would call the bytes binary
    "any_byte_below_9": lambda data: any(b < 9 for b in data[:PROBE]),
    "outside_the_text_table": lambda data: bool(data[:PROBE].translate(None, TEXT_TABLE)),
    "first_8192_bytes_not_utf_8": lambda data: not is_utf_8(data[:PROBE]),
    "whole_file_not_utf_8": lambda data: not is_utf_8(data),
}
LAZY_VERDICTS = {  # what each lazy probe says on each entry's spec: every True is a probe the entry must make fail
    "spec_control_bytes_without_a_nul_are_text": {"any_byte_below_9": True, "outside_the_text_table": True,
                                                  "first_8192_bytes_not_utf_8": False, "whole_file_not_utf_8": False},
    "spec_bytes_that_are_not_utf_8_are_text": {"any_byte_below_9": False, "outside_the_text_table": False,
                                               "first_8192_bytes_not_utf_8": True, "whole_file_not_utf_8": True},
    "spec_character_cut_by_the_window_is_text": {"any_byte_below_9": False, "outside_the_text_table": False,
                                                 "first_8192_bytes_not_utf_8": True, "whole_file_not_utf_8": False},
}


def contrast_spec_edits(at, raw):
    """G_spec_unpinned with its line 16 (`- Trends.`) as `- `, `x` n times, the bytes of `raw`, `x.`; n puts the
    first byte of `raw` at byte offset `at` of the file (the spliced bytes count one each: BYTE tokens)."""
    unpinned = apply_edits(G_SPEC_TEXT, [{"line": 2, "delete": True}]).split("\n")
    assert unpinned[15] == "- Trends.", unpinned[15]
    n = at - (len("\n".join(unpinned[:15]).encode("utf-8")) + 1) - len("- ")
    assert n >= 0, (at, n)
    return [{"line": 2, "delete": True}, {"line": 16, "text": "- " + "x" * n + "".join(f"<BYTE:{b:02x}>" for b in raw) + "x."}]


@pytest.mark.parametrize("entry", PROBE_CONTRASTS, ids=lambda e: e["name"])
def test_c_dash_10_a_spec_holding_bytes_that_are_not_a_nul_reads_as_text_in_both_modes(baseline, writer_baseline, tmp_path, entry):
    """@claim C-DASH-10 — C-DASH-10 k's contrasts (§0.1: binary means a NUL within the first 8192 bytes and nothing
    else): S = G_spec_unpinned with its line 16 padded so that one run of bytes sits inside the window and no NUL
    exists anywhere: the 29 bytes made of every C0 control byte except NUL, tab, line feed and carriage return,
    and DEL, at byte 5000; a run that no UTF-8 decoder takes (ff fe, a lone lead byte, stray continuation bytes,
    an overlong c0 af) at byte 6000; one two-byte character (é) whose lead byte is byte 8191 and whose second
    byte is byte 8192, so that the window ends in half a character. Expected for each: not binary, the plain run inserts the
    pin after the title with every later byte kept raw (the run included, moved by the new line), the checker
    then exits 0 with formulas 2 on the written file, a rerun at 0o444 says unchanged, and --check at 0o444 says
    not_pinned, bytes identical. The test asserts before each run where the bytes sit, that no NUL exists in S
    or R, and what four lazier probes would say of this spec (any byte below 9; any byte outside the popular
    text-character table; the first 8192 bytes not strict UTF-8; the whole file not strict UTF-8), so a case
    cannot lose the fault it stands for. A probe that takes a control byte for binary refuses the first spec as
    spec_binary, one that decodes the window or the file as strict UTF-8 refuses the second, and one that
    decodes the window refuses the third: the exit fails here. No variant (the offsets matter, claims section
    5)."""
    assert_baseline(baseline)
    assert_writer_baseline(writer_baseline)
    assert entry["variant"] is False and entry["file"] == "spec", "fixture precondition"
    raw, at = bytes.fromhex(entry["bytes_hex"]), entry["at"]
    base = {"name": entry["name"], "script": "pin_pull.py", "spec_edits": contrast_spec_edits(at, raw)}
    verdict = entry["verdict"]["pin_pull.py"]
    assert verdict == {"plain": {"exit": 0, "action": "inserted"}, "check": {"exit": 1, "reason": "not_pinned"}}, "fixture precondition: a spec with no NUL is text, so the plain run inserts"
    objs, runs = {}, {}
    for mode in ("plain", "check"):
        case = dict(base, **mode_fields(verdict[mode], mode))
        (tmp_path / mode).mkdir()
        p, run = run_writer_case(tmp_path / mode, case)
        data = run["before"]
        assert data[at:at + len(raw)] == raw, "precondition: the bytes sit at the entry's offset"
        assert b"\0" not in data and b"\0" not in run["rec_bytes"], "precondition: no NUL in S or in R"
        assert {k: f(data) for k, f in LAZY_PROBES.items()} == LAZY_VERDICTS[entry["name"]], "precondition: the entry separates the lazy probes it stands for from §0.1"
        objs[mode] = assert_writer_case(tmp_path / mode, p, run, case, named=False)
        runs[mode] = run
    plain, run = objs["plain"], runs["plain"]
    assert answer(objs["check"]) == other_mode(plain), (objs["check"], plain)
    old = run["before"]
    pin = pin_line_for(run["spec_arg"], run["pull_arg"], sha256(run["rec_bytes"]))[1]
    cut = old.index(b"\n") + 1
    after = spec_bytes_now(run)
    assert after == old[:cut] + pin + b"\n" + old[cut:], first_difference(after, old[:cut] + pin + b"\n" + old[cut:])
    assert after[at + len(pin) + 1:at + len(pin) + 1 + len(raw)] == raw, "the spliced bytes kept raw, moved by the new line"
    assert_rerun_unchanged(tmp_path / "plain", run, plain)
    assert_checker_on(tmp_path / "plain", run, entry["verdict"]["dashboard_match.py"])
    assert spec_bytes_now(runs["check"]) == runs["check"]["before"] == old, "--check changed the spec"


# ---- C-DASH-10 m: the writer probes the bytes it would write, as it probes S ---------------------------------
NUL_SHIFT = pin_fixture("C-DASH-10")["nul_shift"]


def nul_shift_edits(offset_after):
    """G_spec with its line 2 a malformed pin candidate (`sha256=`, then NUL_SHIFT["pad"] zeros), which the writer
    replaces whole by the 91-byte pin, and its line 17 (`- Trends.`) as `- `, `x` n times, a NUL, `x.`. Every
    byte after line 2 moves `shrink` bytes earlier in the bytes the writer would write; n puts the NUL at
    offset_after there, so at offset_after + shrink in S. Returns (edits, shrink)."""
    old_pin = "> pull: G_pull.json sha256=" + "0" * NUL_SHIFT["pad"]
    shrink = len(old_pin) - len("> pull: G_pull.json sha256:" + "0" * 64)
    lines = apply_edits(G_SPEC_TEXT, [{"line": 2, "text": old_pin}]).split("\n")
    assert lines[16] == "- Trends.", lines[16]
    n = offset_after + shrink - (len("\n".join(lines[:16]).encode("utf-8")) + 1) - len("- ")
    assert n >= 0, (offset_after, n)
    return [{"line": 2, "text": old_pin}, {"line": 17, "text": "- " + "x" * n + "<BYTE:00>x."}], shrink


def nul_shift_facts(run, offset_after, shrink):
    """The preconditions of one nul_shift case on the bytes the test wrote, then the bytes the claims' oracle says
    the writer writes: (S, the pin line, the new bytes). S reads as text under §0.1 (its one NUL sits past byte
    8192), line 2 is the one pin candidate (live, and rejected by the pin format), and the oracle's new bytes
    hold the NUL at offset_after, so §0.1's probe over them refuses exactly when offset_after < 8192."""
    old = run["before"]
    pin = pin_line_for(run["spec_arg"], run["pull_arg"], sha256(run["rec_bytes"]))[1]
    line2 = split_lines(old)[1][0]
    assert old.count(b"\0") == 1 and old.index(b"\0") == offset_after + shrink >= PROBE, "precondition: one NUL, past S's own probe"
    assert PIN_CANDIDATE_RE.match(line2.decode("utf-8")) and PIN_LINE_RX.fullmatch(line2.decode("utf-8")) is None, line2[:60]
    assert live_pins(old) == [2] and len(line2) - len(pin) == shrink, "precondition: line 2 is the one pin candidate, `shrink` bytes longer than the pin"
    verdict, new = oracle(old, pin)
    assert verdict == "replaced" and new.count(b"\0") == 1 and new.index(b"\0") == offset_after, "precondition: the oracle moves the NUL to offset_after"
    return old, pin, new


@pytest.mark.parametrize("entry", NUL_SHIFT["cases"], ids=lambda e: e["name"])
def test_c_dash_10_the_writer_probes_the_bytes_it_would_write_as_it_probes_the_spec(baseline, writer_baseline, tmp_path, entry):
    """@claim C-DASH-10 — C-DASH-10 m (idempotency; §0.1): S = G_spec with line 2 a pin candidate the format
    rejects (`sha256=` and 1500 zeros, so 1527 bytes where the pin has 91) and one NUL on line 17 at byte
    offset_after + 1436 of S (8436 or later, so S itself reads as text), which the writer's whole-line
    replacement moves to byte offset_after of the file it would write. At 8191 or 7000 (inside §0.1's probe)
    that file would read as binary to the checker, a rerun and --check alike, and the second run could not say
    unchanged: so the writer refuses, exit 2 spec_binary with the three keys, bytes identical, in both modes
    and again on a plain rerun, and the checker's verdict on the oracle's would-be bytes (the test's own copy,
    in a fresh directory) is exit 2 spec_binary, the proof that refusing is right. At 8192 (the first byte past
    the probe): replaced in place (--check at 0o444: pin_drift, bytes identical), the NUL kept at 8192, the
    checker exits 0 with formulas 2 on the file, a rerun at 0o444 says unchanged. No variant (offsets move
    under one, claims section 5); the test builds the bytes and asserts both NUL offsets before each run. A
    writer that probes S only, one that probes the new bytes on a plain run only or on an insert only, and one
    whose probe covers 8191 bytes leave the 8191 case unrefused (or the --check answer pin_drift); a probe over
    8193 bytes refuses the 8192 contrast: the exit and the action fail here."""
    assert_baseline(baseline)
    assert_writer_baseline(writer_baseline)
    assert entry["variant"] is False and NUL_SHIFT["pad"] == 1500, "fixture precondition"
    after_off = entry["offset_after"]
    want = entry["verdict"]
    refused = want["pin_pull.py"]["plain"]["exit"] == 2
    assert refused is (after_off < PROBE), "fixture precondition: the verdicts follow §0.1's probe over the new bytes"
    edits, shrink = nul_shift_edits(after_off)
    base = {"name": entry["name"], "script": "pin_pull.py", "spec_edits": edits}
    objs, runs = {}, {}
    for mode in ("plain", "check"):
        case = dict(base, **mode_fields(want["pin_pull.py"][mode], mode))
        (tmp_path / mode).mkdir()
        p, run = run_writer_case(tmp_path / mode, case)
        _old, _pin, new = nul_shift_facts(run, after_off, shrink)
        assert (b"\0" in new[:PROBE]) is refused, "precondition: §0.1's probe over the new bytes decides the entry"
        objs[mode] = assert_writer_case(tmp_path / mode, p, run, case, named=False)
        runs[mode] = run
    plain, run = objs["plain"], runs["plain"]
    assert runs["check"]["before"] == run["before"], "precondition: both modes ran on the same bytes"
    if refused:
        assert objs["check"]["error"].split(":", 1)[0] == plain["error"].split(":", 1)[0] == "spec_binary", objs
        again = run_checked(tmp_path / "plain", run["argv"], run["cwd"], script=WRITER)
        assert parse_writer(again) == plain and spec_bytes_now(run) == run["before"], "a refusal stays a refusal on rerun"
    else:
        assert answer(objs["check"]) == other_mode(plain), (objs["check"], plain)
        after = spec_bytes_now(run)
        assert after.index(b"\0") == after_off and after.count(b"\0") == 1, "the NUL kept, moved earlier by the shrink"
        assert_rerun_unchanged(tmp_path / "plain", run, plain)
    assert spec_bytes_now(runs["check"]) == runs["check"]["before"], "--check changed the spec"
    (tmp_path / "twin").mkdir()  # the bytes the oracle says the writer writes, as the spec of a fresh run
    twin = materialize_writer(tmp_path / "twin", base)
    twin["spec_path"].write_bytes(new)
    assert_checker_on(tmp_path / "twin", twin, want["would_be_file"])


# ---- the fixture-shape guard: pytest skips an empty parametrize list, so an emptied or renamed sub-list must fail here
ROUND_3_SHAPE = {
    "u cases": [c["name"] for c in U["cases"]],
    "u contrasts": [c["name"] for c in U["pinnable_contrasts"]],
    "v": [e["name"] for e in V_CASES],
    "w": [e["name"] for e in W_CASES],
    "binary_probe": [e["name"] for e in BINARY_PROBE],
    "probe_contrasts": [e["name"] for e in PROBE_CONTRASTS],
    "nul_shift": [e["name"] for e in NUL_SHIFT["cases"]],
}


def test_c_dash_09_and_10_round_3_fixture_lists_hold_every_case_the_claims_name():
    """@claim C-DASH-09, C-DASH-10 — the fixture-shape guard: pytest silently skips a parametrized test whose
    list comes up empty, and a case whose `claim_case` is mistyped drops out of the v and w tests (the variant
    test still runs it). Every sub-list the round-3 tests read holds exactly the cases the claims' B_f lists
    name (C-DASH-09 u, v, w; C-DASH-10 k, m), each comment_state entry belongs to v or w, and the byte-offset
    lists (k, m) carry `variant: false` on every entry. An emptied, shortened, renamed or retagged list fails
    here instead of passing by absence."""
    assert ROUND_3_SHAPE == {
        "u cases": ["closer_begins_two_into_the_opener", "closer_begins_three_into_the_opener"],
        "u contrasts": ["closer_begins_right_after_the_opener", "comment_closes_after_text", "stray_closer_opens_nothing"],
        "v": ["v_opener_whose_closer_begins_two_in", "v_opener_whose_closer_begins_three_in",
              "v_contrast_comment_closed_after_text", "v_contrast_comment_closed_right_after_the_opener"],
        "w": ["w_filler_line_keeps_the_comment_open", "w_closed_comment_above_the_live_pin",
              "w_closed_comment_above_a_zero_hash_pin", "w_opener_on_line_1_never_closed",
              "w_opener_on_line_1_closer_on_the_last_line", "w_opener_never_closed_below_the_title",
              "w_closer_line_holds_a_header", "w_closer_line_holds_a_pin_candidate",
              "w_opener_line_holds_a_header", "w_opener_line_holds_a_pin_candidate",
              "w_closer_in_the_middle_of_its_line", "w_stray_closer_is_plain_text",
              "w_comment_closed_on_the_title_line_leaves_it_live", "w_comment_closed_on_the_pin_line_leaves_it_live",
              "w_second_opener_on_the_line_leaves_the_comment_open", "w_two_openers_and_one_closer_close_on_the_line",
              "w_opener_inside_a_fence_opens_nothing", "w_blank_line_keeps_the_comment_open"],
        "binary_probe": ["spec_nul_at_4000", "spec_nul_at_8191", "spec_nul_at_8192", "spec_nul_at_9000",
                         "record_nul_at_10", "record_nul_at_9000", "spec_nul_at_8192_after_multibyte_padding"],
        "probe_contrasts": ["spec_control_bytes_without_a_nul_are_text", "spec_bytes_that_are_not_utf_8_are_text",
                            "spec_character_cut_by_the_window_is_text"],
        "nul_shift": ["shift_lands_at_8191", "shift_lands_at_8192", "shift_lands_at_7000"],
    }, ROUND_3_SHAPE
    assert len(V_CASES) + len(W_CASES) == len(COMMENT_STATE) == 22, "a comment_state entry belongs to neither v nor w"
    assert {c["claim_case"] for c in U["pinnable_contrasts"]} == {"C-DASH-09 u (contrast)", "C-DASH-09 s (contrast)"}
    assert all(e["variant"] is False for e in BINARY_PROBE + PROBE_CONTRASTS + NUL_SHIFT["cases"]), "an offset entry must not run as a variant"
    assert len(VARIANT_ENTRIES) == 2 + 3 + 22, len(VARIANT_ENTRIES)
