"""claims_check source pins, round 2: the round-2 delta of claims docs/specs/claims-check-claims.md (the eight pin claims).

Round 2 amended the claims in place (owner decisions D20-D23, defects 1-3 of the recheck audit). This file holds the new
tests beside the locked round-1 ones in test_claims_check.py, which stay as they are; the superseded table near the
claims doc header lists the round-1 test ids that read red on a round-2 build until the next tests author retires them.

What runs here (each row is a case of the claims doc, transcribed into fixtures/known-bad/<claim>.r2.json):
  C-PIN-01  flipped (a), (b), (c), (f): start like a pin, show no pin sign, so no candidate (D20)
            new (aa)-(az): the pin sign (a `>` in front, or `sha256` in any case on the line or the next one)
            flipped (z) and new (ba)-(bg): the one U+FEFF that opens a claims file reads as absent (D21)
  C-PIN-02  new kept rows (z4), (z5): well-formed pins with no `>` in front, once without and once with the new key
  C-PIN-03  (o) raised to 2,500 entries; C-PIN-04 (k) raised to a 5,000-character line, new (c3) (U+FEFF inside a line)
  C-PIN-06  round-2 note (1) on the (be) and (bg) files: the mark moves no key name, header or hash recipe
  C-PIN-07  new live rows (d) and (e) on every real claims doc
The fifth and the eighth pin claim (a malformed pin turns the run red; read-only and deterministic) gained no round-2
case, so this file cites neither: their round-1 tests stay in test_claims_check.py and cover them.

Evidence floor (claims 0.7), shared with the round-1 file through its helpers (imported, never copied): every run is a
separate `python3 -I` subprocess of the script; stdout parses as one JSON object tied to the exit code; the whole report
is compared (exit, ok, counts, every finding); `malformed_pins` is read only after asserting the key is present (no
defaulted read, T2); each case builds its own fixture root on top of the `repo` fixture (G, claims 0.6) and runs once,
no retry (R13). Variants (T12): every G-based single-file case of the first five pin claims runs again with 1-3
`filler <k>` lines after line 1 and `page.html` renamed (seed from CLAIMS_CHECK_TEST_SEED, printed); an expected line 1
stays 1.

Oracle (R17): the expected exit, counts, drift and entries come from the descriptor rows, transcribed from the doc; a
guard re-derives the pins and entries from the bytes the case wrote with the doc's own definitions as round 2 amended
them (0.1 byte-order mark, 0.2 START plus a pin sign, 0.3 WELL with a lower-case hex), so a descriptor typo reads as a
fixture error, never as the script's. Nothing expected is read back from the script's output. The locked round-1 guard
inside pin_build rejects round-2 descriptors by design, so this file builds its cases with its own helper (r2_build).

Red today by design (the reference build prints no `malformed_pins` key): every test here except the kept-mode test of
C-PIN-02 (z4), (z5), which reads green today by design (today's pin pattern already parses both rows) and turns red under
the kept-behaviour mutants of claims section 3 planted in a scratch copy of today's script (`re.I` dropped, a `>`
required, the line lower-cased before a case-sensitive match, `re.ASCII` folding).
"""
import copy
import hashlib
import io
import json
import os
import re

import pytest

from test_claims_check import (  # noqa: F401  (`repo` registers the G fixture of claims 0.6 in this module)
    EMPTY_OLD, G_COUNTS, HEX64, MAP_HEADER, MAP_KEYS, PIN, PIN_FIXTURES, PIN_UPPER, PIN_VARIANT_CLAIMS, WELL, _pin_mk,
    pin_assert_is_G, pin_check, pin_check_map, pin_doc_edit, pin_doc_got, pin_doc_run, pin_fill, pin_load_map,
    pin_real_docs, pin_report, pin_run, pin_variant, pin_write, repo,
)

# claims 0.2 as round 2 amended it (D20) and 0.1's byte-order mark (D21); used ONLY by the oracle guard on the text a
# case wrote, never as the verdict
START = re.compile(r"^\s*(?:>\s*)?(?:\*\*)?source(?:\*\*)?:", re.IGNORECASE)  # part 1: starts like a pin
HASH = re.compile(r"sha256", re.IGNORECASE)  # pin signs (ii) and (iii): the hash keyword on the line or the next
MARK_IN_FRONT = re.compile(r"^\s*>")  # pin sign (i): the first non-blank character is `>`

R2_FLIPPED = ["a", "b", "c", "f"]
R2_SIGN = ("aa ab ac ad ae af ag ah ai aj ak al am an ao ap aq ar as at au av aw ax ay az").split()
R2_MARK = ["z", "ba", "bb", "bc", "bd", "be", "bf", "bg"]
R2_ROWS = {  # the round-2 rows of each descriptor; a row its descriptor lacks, or one listed nowhere here, reads red
    "C-PIN-01": R2_FLIPPED + R2_SIGN + R2_MARK,
    "C-PIN-02": ["z4", "z5"],
    "C-PIN-03": ["o"],
    "C-PIN-04": ["c3", "k"],
    "C-PIN-07": ["d", "e"],
}
R2_SIZE_O = 2500  # C-PIN-03 (o): entries, lines 2 to 2,501 (doc constant, defect 2)
R2_SIZE_K = 5000  # C-PIN-04 (k): characters in the line and in its entry's text (doc constant, defect 2)
BOM = "﻿"


# ---- descriptors ----------------------------------------------------------------------------------------------------
def r2_descriptor(cid):
    with open(os.path.join(PIN_FIXTURES, cid + ".r2.json"), encoding="utf-8") as f:
        d = json.load(f)
    assert d.get("claim") == cid and d.get("round") == 2, f"the round-2 descriptor for {cid} names {d.get('claim')!r}"
    return d


def r2_case_row(cid, row):
    """The descriptor's case for one round-2 row; a lost row, a doubled row or an empty `why` reads red (R14)."""
    cases = r2_descriptor(cid)["cases"]
    assert sorted(str(c.get("row")) for c in cases) == sorted(R2_ROWS[cid]), (
        f"{cid}: the round-2 descriptor's rows differ from R2_ROWS: "
        f"{sorted(set(str(c.get('row')) for c in cases) ^ set(R2_ROWS[cid]))}")
    hits = [c for c in cases if c.get("row") == row]
    assert len(hits) == 1, f"{cid}: row {row!r} appears {len(hits)} times in its round-2 descriptor"
    assert str(hits[0].get("why", "")).strip(), f"{cid} row {row}: the case gives no why"
    return hits[0]


def r2_variant_ok(cid, case):
    """claims 0.7: G-based cases of the first five claims with one claims file run a variant (D23: two files run once)."""
    claims = case.get("claims") or []
    return (cid in PIN_VARIANT_CLAIMS and case.get("base", "G") == "G" and len(claims) == 1
            and claims[0]["path"] == "docs/x-claims.md")


def r2_params(cid, rows):
    """(row, variant) pairs; a broken descriptor still collects the base run, which then fails."""
    out = []
    for row in rows:
        assert row in R2_ROWS[cid], f"{cid}: row {row} is listed in no round-2 row list"
        try:
            variant = r2_variant_ok(cid, r2_case_row(cid, row))
        except Exception:
            variant = False
        out.append(pytest.param(row, False, id=row))
        if variant:
            out.append(pytest.param(row, True, id=row + "-variant"))
    return out


def r2_text(claim, case):
    """A claims text with its `{REPEAT}` block expanded (descriptor `format`): `count` lines of `template`, k = 1..count."""
    text, rep = claim["text"], case.get("repeat")
    if rep is None:
        assert "{REPEAT}" not in text, f"fixture error: {case['row']} holds {{REPEAT}} and no `repeat`"
        return text
    assert text.count("{REPEAT}") == 1 and rep["count"] >= 1, f"fixture error: {case['row']} repeat"
    return text.replace("{REPEAT}", "\n".join(rep["template"].replace("{k}", str(k)) for k in range(1, rep["count"] + 1)))


def r2_expected_rows(case):
    """The descriptor's expected entries as (claims_file, line, text), the `repeat` block's entries after the listed ones."""
    rows = [tuple(e) for e in case["expect_malformed_pins"]]
    rp = case.get("expect_malformed_pins_repeat")
    if rp:
        rep = case["repeat"]
        rows += [(rp["claims_file"], rp["first_line"] + k - 1, rep["template"].replace("{k}", str(k)))
                 for k in range(1, rep["count"] + 1)]
    return rows


# ---- the oracle guard: claims 0.1-0.4 as round 2 amended them, on the bytes a case wrote ------------------------------
def r2_lines(raw):
    """claims 0.1: UTF-8 with replacement, the ONE leading U+FEFF read as absent (D21), lines at \\n, \\r\\n or a lone \\r."""
    seen = raw.decode("utf-8", "replace")
    if seen.startswith(BOM):
        seen = seen[1:]
    return list(io.StringIO(seen, newline=None))


def r2_model(written):
    """(pins, entries) that claims 0.2-0.4 make of each written claims file, in --claims order, then line order."""
    pins, bad = 0, []
    for w in written:
        lines = r2_lines(w["bytes"])
        for i, line in enumerate(lines):
            nxt = lines[i + 1] if i + 1 < len(lines) else ""  # the line right after it in the same file, else empty
            if START.match(line) and (MARK_IN_FRONT.match(line) or HASH.search(line) or HASH.search(nxt)):
                m = WELL.match(line)
                if m and HEX64.fullmatch(m.group(2)):
                    pins += 1
                else:
                    bad.append({"claims_file": w["claims_file"], "line": i + 1, "text": line.strip()})
    return pins, bad


# ---- one case: build, run once, compare -----------------------------------------------------------------------------
def r2_build(root, cid, case, var, mktemp, map_out=None):
    """Write one round-2 case on top of G (the `repo` fixture); return its argv, cwd and whole expected report."""
    root = str(root)
    pin_assert_is_G(root)
    assert case.get("base", "G") == "G", f"fixture error: base {case.get('base')!r}"
    label = f"{cid} row {case['row']} ({case['name']})" + (f" variant shift={var['shift']} page={var['page']}" if var else "")
    values = {"PIN": PIN, "PIN_UPPER": PIN_UPPER, "ABS": ""}
    ren = (lambda s: s.replace("page.html", var["page"])) if var else (lambda s: s)
    if var:
        os.rename(os.path.join(root, "docs", "page.html"), os.path.join(root, "docs", var["page"]))
    for rel, val in case.get("files", {}).items():
        full = os.path.join(root, ren(rel))
        assert val is None, f"fixture error: round-2 cases only delete files ({rel}: {val!r})"
        os.remove(full)
    written = []
    for c in case["claims"]:
        text = pin_fill(r2_text(c, case), values)
        if var:  # claims 0.7: the fillers go in right after the case's own line 1; they hold no `>` and no `sha256`
            lines = text.split("\n")
            lines[1:1] = [f"filler {k}" for k in range(1, var["shift"] + 1)]
            text = ren("\n".join(lines))
        full = os.path.join(root, c["path"])
        pin_write(full, text)
        with open(full, "rb") as f:
            raw = f.read()  # the bytes as stored: the map's sources digest covers these (C-PIN-01 (bg))
        written.append({"full": full, "arg": full, "claims_file": c["path"], "text": text, "bytes": raw})
    for w in written:  # the expected claims_file comes from the layout this case built, never from the report
        assert os.path.samefile(os.path.join(root, w["claims_file"]), w["full"]), f"fixture error: {w['claims_file']}"
    argv = ["--root", root]
    for w in written:
        argv += ["--claims", w["arg"]]
    argv += ["--tests", os.path.join(root, "tests"), "--fixtures", os.path.join(root, "fixtures", "known-bad")]
    if map_out is None and case.get("map_out"):
        map_out = os.path.join(mktemp("map"), "claims-map.json")
    if map_out:
        assert os.path.commonpath([map_out, root]) != root, "fixture error: the map path sits under the fixture root"
        argv += ["--map-out", map_out]

    def shift(n):
        return n + var["shift"] if var and n > 1 else n
    entries = [{"claims_file": cf, "line": shift(n), "text": ren(pin_fill(t, values))} for cf, n, t in r2_expected_rows(case)]
    findings = copy.deepcopy(EMPTY_OLD)
    findings.update(copy.deepcopy(case.get("expect_findings", {})))
    findings["source_drift"] = [dict(d, path=ren(pin_fill(d["path"], values))) for d in case["expect_source_drift"]]
    findings["malformed_pins"] = entries
    counts = dict(G_COUNTS, **case.get("expect_counts", {}))
    counts["source_pins"] = case["expect_source_pins"]
    want = {"exit": case["expect_exit"], "ok": case["expect_ok"], "counts": counts, "fixtures_checked": True,
            "findings": findings}
    assert want["ok"] is (want["exit"] == 0), f"fixture error: {label} expects ok {want['ok']} with exit {want['exit']}"
    pins, bad = r2_model(written)
    assert (pins, bad) == (counts["source_pins"], entries), (
        f"fixture error (round-2 oracle guard) in {label}: the written text gives {pins} pins and {bad[:5]}; "
        f"the descriptor expects {counts['source_pins']} and {entries[:5]}")
    return {"label": label, "argv": argv, "cwd": mktemp("cwd"), "root": root, "written": written, "map_out": map_out,
            "want": want}


def r2_check_sources(run):
    """C-PIN-01 (bg), C-PIN-06 round-2 note (1): the map's sources digest covers the bytes as stored, never the text that
    0.1 reads (the guard first proves the two differ, so the case can tell them apart)."""
    m = pin_load_map(run)
    want = []
    for w in run["written"]:
        stored = hashlib.sha256(w["bytes"]).hexdigest()
        read = hashlib.sha256("".join(r2_lines(w["bytes"])).encode("utf-8")).hexdigest()
        assert stored != read, f"fixture error: {run['label']}: the stored bytes and the text read hash alike"
        want.append({"path": w["claims_file"], "sha256": stored})
    assert m["sources"] == want, f"{run['label']}: map sources {m['sources']} != {want}"


def r2_case(cid, row, variant, repo, factory, strict=True, map_out=None):
    """Build one case, run the script once, compare the whole report (and the map when the case writes one)."""
    case = r2_case_row(cid, row)
    if variant:
        assert r2_variant_ok(cid, case), f"{cid} row {row} has no variant"
    var = pin_variant(cid, "r2-" + row) if variant else None
    run = r2_build(repo, cid, case, var, lambda n: str(factory.mktemp(n)), map_out=map_out)
    rep = pin_report(pin_run(run["argv"], run["cwd"]), run["label"], strict)
    pin_check(rep, run, strict)
    if run["map_out"] and strict:
        pin_check_map(rep, run)
    if case.get("expect_map_sources"):
        r2_check_sources(run)
    return rep, run, case


# ---- C-PIN-01: the candidate rule (D20) and the byte-order mark (D21) -----------------------------------------------
@pytest.mark.parametrize("row,variant", r2_params("C-PIN-01", R2_FLIPPED))
def test_C_PIN_01_r2_flipped_rows_start_like_a_pin_and_show_no_sign(row, variant, repo, tmp_path_factory):
    """@claim C-PIN-01 · round 2 (D20) flips rows a, b, c, f: `Source: the design review notes`, `SOURCE: page.html`,
    `source: page.html` and `**source**: page.html` as line 2 start like a pin but show no pin sign (no `>` in front, no
    `sha256` on the line or the next), so no candidate: exit 0, source_pins 0, `malformed_pins` present and []. Round 1's
    rule (every line that starts like a pin is a finding, M-R2-05) reads one entry here. Red today: no key."""
    r2_case("C-PIN-01", row, variant, repo, tmp_path_factory)


@pytest.mark.parametrize("row,variant", r2_params("C-PIN-01", R2_SIGN))
def test_C_PIN_01_r2_pin_sign_decides_the_candidate(row, variant, repo, tmp_path_factory):
    """@claim C-PIN-01 · round 2 (D20), rows aa-az: a line that starts like a pin is a candidate exactly when it shows a
    pin sign: a `>` in front (ac, ai), `sha256` in any case on the line (ae, ah, aj, aq) or on the next line (ab, ad, af,
    ag, as); never from the line before (ak), two lines below (al, am), behind the word (ar), another digest name (at),
    `ß` (au), a keyword split across lines (av), past the last line (ao, aq) or into the next claims file (ap). Lines that
    do not start like a pin stay silent whatever sign they show (an, aw-az). One entry per malformed candidate with its
    line and stripped text, nothing for the rest. Red today: B_f rows read exit 0 with nothing; every row lacks the key."""
    r2_case("C-PIN-01", row, variant, repo, tmp_path_factory)


@pytest.mark.parametrize("row,variant", r2_params("C-PIN-01", R2_MARK))
def test_C_PIN_01_r2_byte_order_mark_reads_as_absent_once(row, variant, repo, tmp_path_factory):
    """@claim C-PIN-01 · round 2 (D21), rows z and ba-bg: the one U+FEFF that opens a claims file reads as absent for
    every line scan: a pin behind it counts and is drift-checked (z, ba), a malformed pin there is an entry at line 1 with
    no U+FEFF in its text (bb), a claim definition there counts (be), and the map's sources digest still covers the
    stored bytes (bg). Every other U+FEFF stays an ordinary character, no blank: a later line (bc), a second mark (bd), the
    first non-empty line behind an empty line 1 (bf). Red today: z, bg read source_pins 0; ba, bb exit 0 with nothing; be
    claims 2; bc, bd, bf the missing key."""
    r2_case("C-PIN-01", row, variant, repo, tmp_path_factory)


# ---- C-PIN-02: well-formed pins with no `>` in front ----------------------------------------------------------------
@pytest.mark.parametrize("row,variant", r2_params("C-PIN-02", R2_ROWS["C-PIN-02"]))
def test_C_PIN_02_r2_kept_pin_with_no_marker_parses_as_today(row, variant, repo, tmp_path_factory):
    """@claim C-PIN-02 · kept rows z4 (`ſource: page.html ſha256:<pin>`, the long s in both keywords) and z5 (`SOURCE:
    page.html SHA256:<pin>`), the whole report minus the new key: exit 0, source_pins 1, no drift. Green today by
    design; red under `re.I` dropped, a `>` required, the line lower-cased before a case-sensitive match, or `re.ASCII`
    folding (z4), each planted in a scratch copy of today's script."""
    r2_case("C-PIN-02", row, variant, repo, tmp_path_factory, strict=False)


@pytest.mark.parametrize("row,variant", r2_params("C-PIN-02", R2_ROWS["C-PIN-02"]))
def test_C_PIN_02_r2_well_formed_pin_with_no_marker_whole_report(row, variant, repo, tmp_path_factory):
    """@claim C-PIN-02 · rows z4, z5 with the whole report: `malformed_pins` present and [], so a build that reads the
    keyword or the start in another letter folding than the pin pattern (case-sensitive keyword M-R2-04, `lower()` or
    `re.ASCII` M-R2-11, the same-line look dropped M-R2-16 in a build that decides the candidate first) reads red, as a
    lost pin or a stray entry. Red today: no key."""
    r2_case("C-PIN-02", row, variant, repo, tmp_path_factory)


# ---- C-PIN-03, C-PIN-04: the raised sizes and the inner U+FEFF ------------------------------------------------------
@pytest.mark.parametrize("row,variant", r2_params("C-PIN-03", R2_ROWS["C-PIN-03"]))
def test_C_PIN_03_r2_no_cap_at_2500_entries(row, variant, repo, tmp_path_factory):
    """@claim C-PIN-03 (o) · round 2 raised the row to 2,500: lines 2 to 2,501 = `> source: f1.html` … `> source:
    f2500.html` give exactly 2,500 entries in line order, each with its own text, the last one included: exit 1,
    source_pins 0, no drift. A cap at 50, 100 or 1,000 in all, or 20 per file (M-R2-25), reads red. Red today: exit 0."""
    rep, run, case = r2_case("C-PIN-03", row, variant, repo, tmp_path_factory)
    entries = run["want"]["findings"]["malformed_pins"]
    assert case["repeat"]["count"] == R2_SIZE_O == len(entries), "fixture error: row o no longer holds 2,500 candidates"
    assert [e["line"] for e in entries] == list(range(entries[0]["line"], entries[0]["line"] + R2_SIZE_O))
    assert rep["findings"]["malformed_pins"][-1] == entries[-1], "the 2,500th entry differs"


@pytest.mark.parametrize("row,variant", r2_params("C-PIN-04", R2_ROWS["C-PIN-04"]))
def test_C_PIN_04_r2_entry_text_keeps_every_character(row, variant, repo, tmp_path_factory):
    """@claim C-PIN-04 · round 2: (c3) line 2 = a blank, `> source: `, U+FEFF, `page.html`, U+FEFF reads one entry
    whose text keeps both U+FEFF (no blank, so str.strip() leaves the last one and nothing takes out the inner one);
    (k) a 5,000-character line `> source: ` + 4,990 x reads one entry holding the whole line, never a cut at 200, 1,000,
    2,000 or 4,096 characters (M-R2-26). Red today: exit 0, no key."""
    rep, run, case = r2_case("C-PIN-04", row, variant, repo, tmp_path_factory)
    (entry,) = run["want"]["findings"]["malformed_pins"]
    if row == "k":
        assert len(entry["text"]) == R2_SIZE_K, "fixture error: row k no longer holds a 5,000-character line"
    if row == "c3":
        assert entry["text"].count(BOM) == 2 and entry["text"].endswith(BOM), "fixture error: row c3 lost a U+FEFF"


# ---- C-PIN-06: round-2 note (1) -------------------------------------------------------------------------------------
@pytest.mark.parametrize("row", ["be", "bg"])
def test_C_PIN_06_r2_mark_moves_no_key_header_or_hash_recipe(row, repo, tmp_path_factory):
    """@claim C-PIN-06 · round-2 note (1), on the files of C-PIN-01 (be) (a claim definition behind the mark) and (bg)
    (a pin behind it), run with --map-out outside the root: the mark changes what the line scans see and nothing else.
    Key sets on stdout and in the map stay those of claims 0.5, the header text and the hash recipe stay (hash ==
    map_hash == sha256 of json.dumps(B, sort_keys=True), B = the map without `hash` and report.map_hash), the map's
    report equals stdout's, and its sources digest covers the stored bytes, the three mark bytes included. Red today:
    the reports differ (be: claims 2, bg: source_pins 0) and lack the key."""
    mk = _pin_mk(tmp_path_factory)
    rep, run, _ = r2_case("C-PIN-01", row, False, repo, tmp_path_factory, map_out=os.path.join(mk("map"), "claims-map.json"))
    m = pin_load_map(run)
    assert set(m) == MAP_KEYS, sorted(m)
    assert m["header"] == MAP_HEADER, m["header"]
    assert m["report"] == rep, "the map's report differs from stdout's"
    body = copy.deepcopy(m)
    del body["hash"]
    del body["report"]["map_hash"]
    digest = hashlib.sha256(json.dumps(body, sort_keys=True).encode()).hexdigest()
    assert m["hash"] == rep["map_hash"] == digest, (m["hash"], rep["map_hash"], digest)
    r2_check_sources(run)


# ---- C-PIN-07: the real claims docs, round 2 ------------------------------------------------------------------------
def r2_doc_cases(transform):
    """For each real doc and each canonical pin line: (doc, pin index, edited bytes, expected), per C-PIN-07 (d) or (e)."""
    out = []
    for d in pin_real_docs():
        for i, pin in enumerate(d["pins"]):
            head = "> source: " + pin["path"]
            assert pin["text"].startswith(head + " sha256:"), pin
            hexpart = pin["text"][len(head + " sha256:"):]
            assert HEX64.fullmatch(hexpart), pin
            others = [{"path": q["path"], "problem": "missing"} for j, q in enumerate(d["pins"]) if j != i]
            if transform == "d":  # `> ` cut, the blank before sha256: turned into a newline
                raw = pin_doc_edit(d["raw"], pin["line"], "source: " + pin["path"] + "\nsha256:" + hexpart)
                want = {"source_pins": len(d["pins"]) - 1, "source_drift": others,
                        "malformed_pins": [{"line": pin["line"], "text": "source: " + pin["path"]}]}
            else:  # only the `> ` cut: a full pin with no `>` in front
                raw = pin_doc_edit(d["raw"], pin["line"], pin["text"][2:])
                want = {"source_pins": len(d["pins"]), "malformed_pins": [],
                        "source_drift": [{"path": q["path"], "problem": "missing"} for q in d["pins"]]}
            assert raw != d["raw"], f"fixture error: {d['name']} line {pin['line']} unchanged"
            out.append((d, pin, raw, want))
    assert out, "floor: no canonical pin to edit"
    return out


def r2_doc_check(transform, tmp_path_factory):
    mk, bad, docs_seen = _pin_mk(tmp_path_factory), [], set()
    cases = r2_doc_cases(transform)
    for d, pin, raw, want in cases:
        rep, rel = pin_doc_run(d, raw, mk)
        want = dict(want, malformed_pins=[dict(e, claims_file=rel) for e in want["malformed_pins"]])
        if pin_doc_got(rep) != want:
            bad.append({"doc": d["name"], "line": pin["line"], "got": pin_doc_got(rep), "want": want})
        docs_seen.add(d["name"])
    assert len(cases) == sum(len(d["pins"]) for d in pin_real_docs()) >= 1
    assert "claims-check-claims.md" in docs_seen, "floor: this doc's own pin was not edited"
    assert not bad, json.dumps(bad, indent=1, ensure_ascii=True)[:4000]


def test_C_PIN_07_d_each_real_pin_wrapped_with_no_marker_reads_as_one_entry(tmp_path_factory):
    """@claim C-PIN-07 (d) · live known-bad, round 2: for each claims doc and each canonical pin line i, a scratch copy
    with the `> ` in front of line i cut and the blank before `sha256:` turned into a newline (line i reads `source:
    <path>`, the next line `sha256:<hex>`): exactly one entry at line i with text `source: <path>`, source_pins n - 1,
    the other pins `missing` in order. The next line is the one pin sign (iii): dropping that look (M-R2-02) or asking
    for a `>` at the start of a candidate reads red. Red today: no key."""
    r2_case_row("C-PIN-07", "d")
    r2_doc_check("d", tmp_path_factory)


def test_C_PIN_07_e_each_real_pin_with_no_marker_stays_a_pin(tmp_path_factory):
    """@claim C-PIN-07 (e) · live known-good partner of (d), round 2: for each claims doc and each canonical pin line i,
    only the `> ` in front of line i cut (a full pin with no `>`): `malformed_pins` present and [], source_pins n, every
    pin `missing` in order. A `>` required by the pin pattern, or the same-line look dropped in a build that decides the
    candidate first (M-R2-16, the last pin of each doc), reads red. Red today: no key."""
    r2_case_row("C-PIN-07", "e")
    r2_doc_check("e", tmp_path_factory)
