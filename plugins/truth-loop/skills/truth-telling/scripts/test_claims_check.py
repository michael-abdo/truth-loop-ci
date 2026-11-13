"""claims_check must say NO: every planted defect turns one finding non-empty and the exit to 1."""
import ast
import copy
import glob
import hashlib
import io
import json
import os
import random
import re
import shutil
import string
import subprocess
import sys

import pytest

HERE = os.path.dirname(os.path.abspath(__file__))
SCRIPT = os.path.join(HERE, "claims_check.py")


def sha(text):
    return hashlib.sha256(text.encode()).hexdigest()


@pytest.fixture
def repo(tmp_path):
    """A tiny healthy repo: 2 claims, 2 tests citing them, 2 known-bad fixtures, 1 pinned source."""
    (tmp_path / "docs").mkdir()
    (tmp_path / "docs" / "page.html").write_text("<h1>rule 5</h1>")
    pin = sha("<h1>rule 5</h1>")
    (tmp_path / "docs" / "x-claims.md").write_text(
        f"# claims\n> source: page.html sha256:{pin}\n\n#### C-V-01 · no email leaves the gate\nbody\n\n**C-V-02** every vault read logs\n"
        "see C-V-01 again (a mention, not a definition)\n")
    t = tmp_path / "tests"
    t.mkdir()
    (t / "test_vault.py").write_text('def test_c_v_01():\n    """@claim C-V-01"""\n    assert True\n')
    (t / "test_audit.py").write_text('def test_c_v_02():\n    expect_pass("C-V-02", run)\n')
    (t / "helper.py").write_text("# not a test file, cites nothing\n")
    kb = tmp_path / "fixtures" / "known-bad"
    kb.mkdir(parents=True)
    (kb / "C-V-01.json").write_text("{}")
    (kb / "C-V-02.sql").write_text("select 1")
    return tmp_path


def check(repo, *extra):
    args = [sys.executable, SCRIPT, "--root", str(repo), "--claims", str(repo / "docs" / "x-claims.md"),
            "--tests", str(repo / "tests"), "--fixtures", str(repo / "fixtures" / "known-bad"), *extra]
    p = subprocess.run(args, capture_output=True, text=True)
    return p.returncode, json.loads(p.stdout)


def test_healthy_repo_passes_and_writes_map(repo):
    code, rep = check(repo, "--map-out", str(repo / "claims-map.json"))
    assert code == 0 and rep["ok"], rep
    assert rep["counts"] == {"claims": 2, "test_files": 2, "claims_with_tests": 2, "known_bad": 2, "source_pins": 1, "table_row_definitions": 0}
    m = json.load(open(repo / "claims-map.json"))
    assert m["header"].startswith("GENERATED") and m["hash"] == rep["map_hash"]
    assert m["claims"]["C-V-01"]["tests"] == ["tests/test_vault.py"]
    assert m["claims"]["C-V-02"]["known_bad"] == "fixtures/known-bad/C-V-02.sql"
    # a mention in prose never counts as a second definition
    assert rep["findings"]["duplicate_ids"] == []


def test_orphan_test(repo):
    (repo / "tests" / "test_vault.py").write_text("def test_x():\n    assert True\n")
    code, rep = check(repo)
    assert code == 1 and rep["findings"]["orphan_tests"] == ["tests/test_vault.py"]
    assert rep["findings"]["orphan_claims"] == ["C-V-01"]


def test_orphan_claim(repo):
    (repo / "docs" / "x-claims.md").write_text("#### C-V-01 · a\n**C-V-02** b\n#### C-V-03 · nobody tests me\n")
    (repo / "fixtures" / "known-bad" / "C-V-03.json").write_text("{}")
    code, rep = check(repo)
    assert code == 1 and rep["findings"]["orphan_claims"] == ["C-V-03"]


def test_unknown_id_in_test_and_fixture(repo):
    (repo / "tests" / "test_audit.py").write_text('def test_y():\n    expect_pass("C-V-99", run)\n')
    (repo / "fixtures" / "known-bad" / "C-Z-01.json").write_text("{}")
    code, rep = check(repo)
    assert code == 1
    assert set(rep["findings"]["unknown_ids"]) == {"C-V-99", "C-Z-01"}
    assert rep["findings"]["orphan_claims"] == ["C-V-02"]


def test_missing_known_bad_is_a_fake_test(repo):
    os.remove(repo / "fixtures" / "known-bad" / "C-V-01.json")
    code, rep = check(repo)
    assert code == 1 and rep["findings"]["missing_known_bad"] == ["C-V-01"]
    code, rep = check(repo, "--no-fixtures")
    assert code == 0 and rep["fixtures_checked"] is False


def test_duplicate_definition(repo):
    with open(repo / "docs" / "x-claims.md", "a") as f:
        f.write("\n#### C-V-01 · defined twice\n")
    code, rep = check(repo)
    assert code == 1 and rep["findings"]["duplicate_ids"] == ["C-V-01"]


def test_source_drift(repo):
    (repo / "docs" / "page.html").write_text("<h1>rule 5, edited</h1>")
    code, rep = check(repo)
    assert code == 1 and rep["findings"]["source_drift"][0]["problem"] == "changed"
    os.remove(repo / "docs" / "page.html")
    code, rep = check(repo)
    assert rep["findings"]["source_drift"][0]["problem"] == "missing"


def test_malformed_id_never_silently_skipped(repo):
    # found by a live mutant on a sibling project: C-CONN-01 → C-CONN-XX slipped through as "no id here"
    (repo / "tests" / "test_vault.py").write_text('def test_c_v_01():\n    """@claim C-V-XX"""\n    assert True\n')
    code, rep = check(repo)
    assert code == 1
    assert rep["findings"]["malformed_ids"] == {"C-V-XX": ["tests/test_vault.py"]}
    assert rep["findings"]["orphan_tests"] == ["tests/test_vault.py"]
    # an id in an area no claim defines is a test double (a sibling project's C-TT-VAC), never a typo
    (repo / "tests" / "test_vault.py").write_text('def test_c_v_01():\n    """@claim C-V-01; Judge("C-TT-VAC")"""\n    assert True\n')
    code, rep = check(repo)
    assert code == 0 and rep["findings"]["malformed_ids"] == {}


def test_table_row_definitions(repo):
    # some projects define claims as table rows in their design specs: `| T-VAULT-1 | asserts | red today | green at |`
    (repo / "docs" / "x-claims.md").write_text(
        "#### C-V-01 · strong\n**C-V-02** strong\n\n| ID | Asserts |\n|---|---|\n| T-V-03 | weak def |\n"
        "\n## review log\n| C-V-01 | a later note about C-V-01 (reference, not a redefinition) |\n")
    (repo / "tests" / "test_t.py").write_text('def test_t_v_03():\n    """T-V-03"""\n')
    (repo / "fixtures" / "known-bad" / "T-V-03.json").write_text("{}")
    code, rep = check(repo, "--id-pattern", r"[CT]-[A-Z]+-[0-9]+")
    assert code == 0, rep
    assert rep["counts"]["claims"] == 3 and rep["counts"]["table_row_definitions"] == 1
    assert rep["findings"]["duplicate_ids"] == []
    # an untested table-row claim still reads as an orphan
    (repo / "tests" / "test_t.py").write_text("def test_none():\n    pass\n")
    code, rep = check(repo, "--id-pattern", r"[CT]-[A-Z]+-[0-9]+")
    assert code == 1 and rep["findings"]["orphan_claims"] == ["T-V-03"]


def test_table_row_range(repo):
    # `| T-H-1..3 |` defines T-H-1, T-H-2, T-H-3 (a test plan may write a range like T-HARD-1..10)
    (repo / "docs" / "x-claims.md").write_text("| ID | What |\n|---|---|\n| T-H-1..3 | hardening items |\n")
    (repo / "tests" / "test_vault.py").write_text('"""T-H-1 T-H-2"""\n')
    (repo / "tests" / "test_audit.py").write_text('"""T-H-3"""\n')
    code, rep = check(repo, "--id-pattern", r"T-[A-Z]+-[0-9]+", "--no-fixtures")
    assert code == 0, rep
    assert rep["counts"]["claims"] == 3 and rep["counts"]["table_row_definitions"] == 3


def test_bad_input_exit_2(repo):
    p = subprocess.run([sys.executable, SCRIPT, "--claims", str(repo / "nope.md"), "--tests", str(repo / "tests")],
                       capture_output=True, text=True)
    assert p.returncode == 2 and "missing" in json.loads(p.stdout)["error"]


def test_map_hash_changes_when_a_tag_moves(repo):
    _, rep1 = check(repo)
    (repo / "tests" / "test_vault.py").write_text('def test_c_v_01():\n    """@claim C-V-01 C-V-02"""\n    assert True\n')
    _, rep2 = check(repo)
    assert rep1["map_hash"] != rep2["map_hash"]


# =====================================================================================================================
# Source pins: claims docs/specs/claims-check-claims.md, C-PIN-01 … C-PIN-08. This round only adds: the 12 tests
# above, the `repo` fixture and the `sha` and `check` helpers stay byte-identical (C-PIN-06 (f) checks it).
#
# Evidence floor (claims 0.7). Every run is a separate `python3 -I` subprocess of the script, never an in-process
# import; every case reads the exit code AND stdout parsed as one JSON object, so a missing script (exit 2, empty
# stdout) reads red. Each case builds its own fixture root and runs once, no retry (R13). Expected lines, texts,
# paths and counts come from the case descriptors fixtures/known-bad/C-PIN-<nn>.json (transcribed from the doc's
# rows) and from the doc's frozen constants (PIN, the G and S digests, H1, H2); an oracle guard re-derives the
# expected pins and entries from the fixture text the case wrote (claims 0.2-0.4), so a descriptor typo reads as a
# fixture error. Nothing expected is read back from the script's output (R17). `malformed_pins` is read only after
# asserting the key is present: no defaulted read (T2). Variants (T12): every G-based case of the first five claims
# (line-ending rows exempt) runs again with 1-3 `filler <k>` lines after line 1 and `page.html` renamed to a random
# name; the seed comes from CLAIMS_CHECK_TEST_SEED (random when unset) and each variant prints seed, shift and name.
# Red today by design: every test that asserts the new key or an entry. Green today by design (kept behaviour, each
# proven able to fail by a mutant planted in a scratch copy of today's script): the kept rows of C-PIN-02 (no new
# key read), C-PIN-06 (c), (e), (f) and C-PIN-08 (b)-(d).
# =====================================================================================================================

PLUGIN = os.path.abspath(os.path.join(HERE, "..", "..", ".."))
PIN_FIXTURES = os.path.join(PLUGIN, "fixtures", "known-bad")
PIN_SPECS = os.path.join(PLUGIN, "docs", "specs")
PIN_TIMEOUT = 120  # seconds per run on a loaded machine; a hang reads red, never a retry

PIN = "d781a37f6369346ee81b1c1449d6af7fda2677d53880ec4dafc8ff1416bee19e"  # sha256("<h1>rule 5</h1>"), claims 0.6
PIN_UPPER = PIN.upper()
G_CLAIMS = (
    "# claims\n"
    "> source: page.html sha256:" + PIN + "\n"
    "\n"
    "#### C-V-01 · no email leaves the gate\n"
    "body\n"
    "\n"
    "**C-V-02** every vault read logs\n"
    "see C-V-01 again (a mention, not a definition)\n"
)
G_CLAIMS_SHA = "d5ff9b8c07d03c1bd4d9b68c4a50bb43e50e7430195a18ed2a2393c82ebc4d0b"
G_FILES = {  # claims 0.6: the `repo` fixture at base, byte for byte
    "docs/page.html": "<h1>rule 5</h1>",
    "docs/x-claims.md": G_CLAIMS,
    "tests/test_vault.py": 'def test_c_v_01():\n    """@claim C-V-01"""\n    assert True\n',
    "tests/test_audit.py": 'def test_c_v_02():\n    expect_pass("C-V-02", run)\n',
    "tests/helper.py": "# not a test file, cites nothing\n",
    "fixtures/known-bad/C-V-01.json": "{}",
    "fixtures/known-bad/C-V-02.sql": "select 1",
}
S_CLAIMS = (
    "# claims\n"
    "> source: page.html sha256:" + PIN + "\n"
    "> source: gone.md sha256:" + PIN + "\n"
    "> source: page.html\n"
    "> sha256:" + PIN + "\n"
    "\n"
    "#### C-V-01 · no email leaves the gate\n"
    "#### C-V-01 · defined twice\n"
    "**C-V-02** every vault read logs\n"
    "#### C-V-03 · nobody tests me\n"
)
S_CLAIMS_SHA = "41ce56776db4566dae26c4e27414614fbe443c4341049c39781fd893ecb7441f"
S_FILES = {  # claims 0.6: S = G with these files changed
    "docs/page.html": "<h1>rule 5, edited</h1>",
    "tests/test_vault.py": 'def test_c_v_01():\n    """@claim C-V-01 C-V-XX C-V-99"""\n    assert True\n',
    "tests/test_other.py": "def test_nothing():\n    pass\n",
    "fixtures/known-bad/C-Z-01.json": "{}",
}
H1 = "f736fd7d15eb3299bf6a0377ea2c1ec7b6dfa447269ea4a2301d03bbf549103f"  # C-PIN-06 (d): G, frozen from the reference build
H2 = "4f608e3f9cc83a361c30a4749188a375b3ca4c3d6ca630a6c1690fa07d0893e0"  # C-PIN-06 (d): S, frozen from the reference build
MAP_HEADER = "GENERATED by claims_check.py — do not edit; a wrong map gets a generator fix"

PIN_TOP_KEYS = {"ok", "exit", "counts", "fixtures_checked", "findings", "map_hash"}
PIN_COUNT_KEYS = {"claims", "test_files", "claims_with_tests", "known_bad", "source_pins", "table_row_definitions"}
OLD_FINDINGS = ("orphan_claims", "orphan_tests", "unknown_ids", "missing_known_bad", "duplicate_ids", "malformed_ids", "source_drift")
NEW_FINDINGS = OLD_FINDINGS + ("malformed_pins",)
MAP_KEYS = {"header", "id_pattern", "sources", "claims", "tests", "report", "hash"}
ENTRY_KEYS = {"claims_file", "line", "text"}
EMPTY_OLD = {"orphan_claims": [], "orphan_tests": [], "unknown_ids": {}, "missing_known_bad": [], "duplicate_ids": [],
             "malformed_ids": {}, "source_drift": []}
G_COUNTS = {"claims": 2, "test_files": 2, "claims_with_tests": 2, "known_bad": 2, "source_pins": 1, "table_row_definitions": 0}
HEX64 = re.compile(r"[0-9a-f]{64}")
# claims 0.1-0.3 as round 2 amended them, used ONLY by the oracle guard on the fixture text a case wrote, never as the
# verdict. CAND is part 1 of 0.2 (START): starts like a pin; a candidate also needs a pin sign (0.2 part 2, D20)
CAND = re.compile(r"^\s*(?:>\s*)?(?:\*\*)?source(?:\*\*)?:", re.IGNORECASE)
CAND_MARK = re.compile(r"^\s*>")  # pin sign (i): the first non-blank character is `>`
CAND_HASH = re.compile(r"sha256", re.IGNORECASE)  # pin signs (ii) and (iii): the hash keyword on the line or the next
CAND_BOM = "﻿"  # 0.1 (D21): the one U+FEFF that opens a claims file reads as absent
WELL = re.compile(r"^\s*(?:>\s*)?(?:\*\*)?source(?:\*\*)?:\s*(\S+)\s+sha256:([0-9a-f]{64})", re.IGNORECASE)
# C-PIN-07: the canonical house-style pin line, narrower than WELL on purpose (R17)
CANON = re.compile(r"^> source: (\S+) sha256:[0-9a-f]{64}$")

_PIN_SEED_ENV = os.environ.get("CLAIMS_CHECK_TEST_SEED", "").strip()
PIN_SEED = int(_PIN_SEED_ENV) if _PIN_SEED_ENV else random.SystemRandom().randrange(1, 2 ** 31)

PIN_ROWS = {  # the claims doc's case rows; a row its descriptor loses still runs, and reads red; a descriptor row listed nowhere here trips the rows-listed guard in pin_case_row
    "C-PIN-01": "a b c d e f g h i j k l m n1 n2 o p q r s t u v1 v2 v3 w x y z".split(),
    "C-PIN-02": "a b c d e f g h i j k l m n o p q r1 r2 s t v_clean v_drift w x y y2 z z2 z3 u1 u2".split(),
    "C-PIN-03": "a b c d e63 e12 e0 f_u1 f_u2 g h h_blanks i j_eq j_dash j_sha512 j_md5 k l m n o".split(),
    "C-PIN-04": "a_abs a_cwd a_docs b c c2 d e f g g2 h i j k".split(),
    "C-PIN-05": "a b c d e f".split(),
    "C-PIN-06": "b_G busy_S e1 e2 e3".split(),
    "C-PIN-07": "a b c".split(),
    "C-PIN-08": "W S M8".split(),
}
PIN_KEPT_ROWS = [r for r in PIN_ROWS["C-PIN-02"] if r not in ("u1", "u2")]  # green today by design (no new key read)
PIN_VARIANT_CLAIMS = ("C-PIN-01", "C-PIN-02", "C-PIN-03", "C-PIN-04", "C-PIN-05")
PIN_NO_VARIANT = {("C-PIN-02", "k"), ("C-PIN-02", "l"), ("C-PIN-04", "d"), ("C-PIN-04", "e")}  # claims 0.7: line endings
PIN_FROZEN_OLD = {  # C-PIN-06 (f): sha256 of each old function's source lines (decorators included) at base 06e7629
    "sha": "d1d456f9dd7786ff96f18bc3290c7615e472b6b553115805c80e15c762e17f0d",
    "repo": "d18b0f30ae07e04cb269afbd4e631a0d9141987a12fc95696201f6f5d9ae1e91",
    "check": "119f31397b24fd9583828eeea0d81465e117c7e39ff5084a4831965b6adbd71e",
    "test_healthy_repo_passes_and_writes_map": "6ab9deab7c3681672a1078db1ecf3a655b083c58925724b5543d2ce7cc0b7750",
    "test_orphan_test": "e42e5fad55b51e94042b7baab0d247b8bd4c7c66a074a580a412fafa7e6aa87e",
    "test_orphan_claim": "526aaeeea29d2daf0696b4bf5bcfdfe16ee9c3dbee603b1fc5f2861f51d1e903",
    "test_unknown_id_in_test_and_fixture": "f1f7ebecb4d27d7a9015134b7ba8f4297d539583bdf0311db4cb68afbf36798d",
    "test_missing_known_bad_is_a_fake_test": "3ed5523f8f01d25028bd70948c3ab177aafd0d89b470444bb160e09f5cbdad85",
    "test_duplicate_definition": "9f278e49b9be156b4e1edd917f241839cb06a4caa027bb266b41ab9de58a1f68",
    "test_source_drift": "98dd748d45f0042b011042adbdeff0b673f4baa8c2778dbfd85cc97285a301a1",
    "test_malformed_id_never_silently_skipped": "23c5786e3e1a8296f4e5ba64d864343d6006642d02698fd3e27515729bce621f",
    "test_table_row_definitions": "e6394d7b0ae327991ab644fb3efad65e0ce1cf367b2020776d05735185a838cc",
    "test_table_row_range": "682c9dacc96b76ce284e41a265bf522c2d87d836d7ce7d81f15aae2312937801",
    "test_bad_input_exit_2": "c46c8151b926a1d913ad41ba85b58c4621e8eea721657704b8681aa0dc758c6e",
    "test_map_hash_changes_when_a_tag_moves": "f58bfc6bae122e6c2d7711174ddbb8dcf61b2133d516559f8baf6ab249be79f1",
}


# ---- descriptors ----------------------------------------------------------------------------------------------------
def pin_descriptor(cid):
    with open(os.path.join(PIN_FIXTURES, cid + ".json"), encoding="utf-8") as f:
        d = json.load(f)
    assert d.get("claim") == cid, f"the descriptor for {cid} names {d.get('claim')!r}"
    return d


def pin_case_row(cid, row):
    """The descriptor's case for one doc row; a lost row, a doubled row or an empty `why` reads red (R14)."""
    cases = pin_descriptor(cid)["cases"]
    assert sorted(str(c.get("row")) for c in cases) == sorted(PIN_ROWS[cid]), (
        f"{cid}: the descriptor's rows differ from PIN_ROWS (a row that is not listed never runs): "
        f"{sorted(set(str(c.get('row')) for c in cases) ^ set(PIN_ROWS[cid]))}")
    hits = [c for c in cases if c.get("row") == row]
    assert len(hits) == 1, f"{cid}: row {row!r} appears {len(hits)} times in its descriptor"
    assert str(hits[0].get("why", "")).strip(), f"{cid} row {row}: the case gives no why"
    return hits[0]


def pin_variant_ok(cid, case):
    """claims 0.7: G-based cases of the first five claims with one claims file; line-ending rows exempt."""
    claims = case.get("claims") or [{"path": "docs/x-claims.md"}]
    return (cid in PIN_VARIANT_CLAIMS and case.get("base", "G") == "G" and len(claims) == 1
            and claims[0]["path"] == "docs/x-claims.md" and (cid, case["row"]) not in PIN_NO_VARIANT)


def pin_params(cid, rows=None):
    """(row, variant) pairs for every doc row; a broken descriptor still collects the base run, which then fails."""
    out = []
    for row in rows or PIN_ROWS[cid]:
        try:
            variant = pin_variant_ok(cid, pin_case_row(cid, row))
        except Exception:
            variant = False
        out.append(pytest.param(row, False, id=row))
        if variant:
            out.append(pytest.param(row, True, id=row + "-variant"))
    return out


def pin_variant(cid, row):
    """claims 0.7: 1-3 filler lines after line 1 and `page.html` renamed to 3-8 lower-case letters; seeded, printed."""
    rng = random.Random(f"{PIN_SEED}/{cid}/{row}")
    shift = rng.randint(1, 3)
    stem = "page"
    while stem == "page":
        stem = "".join(rng.choice(string.ascii_lowercase) for _ in range(rng.randint(3, 8)))
    print(f"variant {cid} row {row}: CLAIMS_CHECK_TEST_SEED={PIN_SEED} shift={shift} page={stem}.html")
    return {"shift": shift, "page": stem + ".html"}


PIN_PLACEHOLDER = re.compile(r"\{(PIN_UPPER|PIN|ABS)(?:\[(-?\d*):(-?\d*)\])?\}")


def pin_fill(text, values):
    """Fill {PIN}, {PIN_UPPER}, {ABS} and their [a:b] slices (claims section 6)."""
    def one(m):
        v = values[m.group(1)]
        if m.group(2) is None:
            return v
        return v[int(m.group(2)) if m.group(2) else None:int(m.group(3)) if m.group(3) else None]
    out = PIN_PLACEHOLDER.sub(one, text)
    assert "{PIN" not in out and "{ABS" not in out, f"fixture error: unfilled placeholder in {out!r}"
    return out


# ---- fixture roots --------------------------------------------------------------------------------------------------
def pin_write(path, text):
    """Write text as UTF-8; a lone surrogate U+DC80..U+DCFF in it (claims section 6) becomes the one raw byte 0x80..0xFF."""
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "wb") as f:
        f.write(text.encode("utf-8", "surrogateescape"))


def pin_tree(root):
    """Every folder and file under root: {relative path: "dir" or the sha256 of its bytes} (C-PIN-08 snapshots)."""
    out = {}
    for d, dirs, files in os.walk(root):
        for x in dirs:
            out[os.path.relpath(os.path.join(d, x), root)] = "dir"
        for x in files:
            with open(os.path.join(d, x), "rb") as f:
                out[os.path.relpath(os.path.join(d, x), root)] = hashlib.sha256(f.read()).hexdigest()
    return out


def pin_assert_is_G(root):
    """Precondition guard: the `repo` fixture still builds claims 0.6 G byte for byte (a fixture error, never the script's)."""
    want = {p: hashlib.sha256(t.encode("utf-8")).hexdigest() for p, t in G_FILES.items()}
    assert want["docs/x-claims.md"] == G_CLAIMS_SHA, "fixture error: G_CLAIMS differs from claims 0.6"
    got = {p: v for p, v in pin_tree(root).items() if v != "dir"}
    assert got == want, f"fixture error: the repo fixture no longer builds G (paths differing: {sorted(set(got) ^ set(want))})"


def pin_build(root, cid, case, var, mktemp, map_out=None):
    """Write one case's fixture root on top of G (the `repo` fixture) or S; return its argv, cwd and whole expected report."""
    root = str(root)
    pin_assert_is_G(root)
    base = case.get("base", "G")
    assert base in ("G", "S"), f"fixture error: base {base!r}"
    label = f"{cid} row {case['row']} ({case['name']})" + (f" variant shift={var['shift']} page={var['page']} seed={PIN_SEED}" if var else "")
    values = {"PIN": PIN, "PIN_UPPER": PIN_UPPER, "ABS": os.path.join(mktemp("abs"), "pin-target.html")}
    assert not re.search(r"\s", values["ABS"]), "fixture error: the temp folder holds a blank, so {ABS} is no single token"
    ren = (lambda s: s.replace("page.html", var["page"])) if var else (lambda s: s)
    if base == "S":
        assert hashlib.sha256(S_CLAIMS.encode("utf-8")).hexdigest() == S_CLAIMS_SHA, "fixture error: S_CLAIMS differs from claims 0.6"
        for rel, text in S_FILES.items():
            pin_write(os.path.join(root, rel), text)
    if var:
        os.rename(os.path.join(root, "docs", "page.html"), os.path.join(root, "docs", var["page"]))
    for rel, val in case.get("files", {}).items():
        full = os.path.join(root, ren(rel))
        if val is None or isinstance(val, dict):
            if os.path.isdir(full):
                shutil.rmtree(full)
            elif os.path.lexists(full):
                os.remove(full)
            if val is not None:
                assert val == {"dir": True}, f"fixture error: {val!r}"
                os.makedirs(full)
        else:
            pin_write(full, pin_fill(val, values))
    claims = case.get("claims") or [{"path": "docs/x-claims.md", "text": S_CLAIMS if base == "S" else G_CLAIMS}]
    written = []
    for c in claims:
        text = pin_fill(c["text"], values)
        if var:
            lines = text.split("\n")
            lines[1:1] = [f"filler {k}" for k in range(1, var["shift"] + 1)]
            text = ren("\n".join(lines))
        full = os.path.join(root, c["path"])
        pin_write(full, text)
        written.append({"full": full, "arg": c["path"] if c.get("relative_arg") else full,
                        "claims_file": c.get("expect_claims_file", c["path"]), "text": text})
    opt_root, opt_cwd = case.get("root"), case.get("cwd")
    root_arg = root if opt_root is None else ("." if opt_root == "." else os.path.join(root, opt_root))
    root_abs = root if opt_root in (None, ".") else os.path.join(root, opt_root)
    if opt_cwd is None:
        cwd = mktemp("cwd")
    elif opt_cwd == "root":
        cwd = root
    else:
        cwd = os.path.join(root, opt_cwd)
        os.makedirs(cwd, exist_ok=True)
    if opt_root == "." or any(c.get("relative_arg") for c in claims):
        assert cwd == root, "fixture error: a relative --root or --claims needs cwd = the fixture root"
    for w in written:  # the expected claims_file comes from the layout this case built, never from the report
        assert os.path.samefile(os.path.join(root_abs, w["claims_file"]), w["full"]), f"fixture error: {w['claims_file']}"
    argv = ["--root", root_arg]
    for w in written:
        argv += ["--claims", w["arg"]]
    argv += ["--tests", os.path.join(root, "tests"), "--fixtures", os.path.join(root, "fixtures", "known-bad")]
    argv += [pin_fill(a, values) for a in case.get("argv_extra", [])]
    if map_out is None and case.get("map_out"):
        map_out = os.path.join(mktemp("map"), "claims-map.json")
    if map_out:
        argv += ["--map-out", map_out]

    def shift(n):
        return n + var["shift"] if var and n > 1 else n
    entries = [{"claims_file": cf, "line": shift(n), "text": ren(pin_fill(t, values))} for cf, n, t in case["expect_malformed_pins"]]
    findings = copy.deepcopy(EMPTY_OLD)
    findings.update(copy.deepcopy(case.get("expect_findings", {})))
    findings["source_drift"] = [dict(d, path=ren(pin_fill(d["path"], values))) for d in case["expect_source_drift"]]
    findings["malformed_pins"] = entries
    counts = dict(G_COUNTS, **case.get("expect_counts", {}))
    counts["source_pins"] = case["expect_source_pins"]
    want = {"exit": case["expect_exit"], "ok": case["expect_ok"], "counts": counts,
            "fixtures_checked": "--no-fixtures" not in argv, "findings": findings}
    assert want["ok"] is (want["exit"] == 0), f"fixture error: {label} expects ok {want['ok']} with exit {want['exit']}"
    # oracle guard: the descriptor's pins and entries must be what claims 0.1-0.4 (as round 2 amended them) make of the
    # text this case wrote: the one leading U+FEFF read as absent (0.1), START plus a pin sign (0.2)
    pins, bad = 0, []
    for w in written:
        seen = w["text"].encode("utf-8", "surrogateescape").decode("utf-8", "replace")  # what the script reads from the bytes
        if seen.startswith(CAND_BOM):  # exactly one character, only at the very start of the file
            seen = seen[1:]
        lines = list(io.StringIO(seen, newline=None))
        for n, line in enumerate(lines, 1):
            nxt = lines[n] if n < len(lines) else ""  # the line right after it in the same file, else empty (0.2 (iii))
            if CAND.match(line) and (CAND_MARK.match(line) or CAND_HASH.search(line) or CAND_HASH.search(nxt)):
                m = WELL.match(line)
                if m and HEX64.fullmatch(m.group(2)):
                    pins += 1
                else:
                    bad.append({"claims_file": w["claims_file"], "line": n, "text": line.strip()})
    assert (pins, bad) == (counts["source_pins"], entries), (
        f"fixture error (oracle guard) in {label}: the written text gives {pins} pins and {bad}; "
        f"the descriptor expects {counts['source_pins']} and {entries}")
    return {"label": label, "argv": argv, "cwd": cwd, "root": root, "written": written, "map_out": map_out, "want": want}


# ---- one run and its report -----------------------------------------------------------------------------------------
def pin_run(argv, cwd):
    """E1 + E3 (claims 0.7): a separate `python3 -I` interpreter; stdout and stderr come back as bytes."""
    return subprocess.run([sys.executable, "-I", SCRIPT, *argv], cwd=cwd, capture_output=True, timeout=PIN_TIMEOUT)


def pin_report(p, label, strict=True):
    """stdout parsed as ONE JSON object and tied to the exit code. strict: the eight findings keys of claims 0.5, the
    `malformed_pins` key asserted present before anything reads it; kept: the seven old keys (today's contract)."""
    out = p.stdout.decode("utf-8", "replace")
    assert out.strip(), f"{label}: empty stdout, exit {p.returncode}, stderr {p.stderr.decode('utf-8', 'replace')[-500:]!r}"
    rep = json.loads(out)  # a banner line or a second object raises here
    assert isinstance(rep, dict), f"{label}: stdout is no JSON object"
    assert p.returncode in (0, 1), f"{label}: exit {p.returncode}: {out[:600]}"
    assert type(rep.get("exit")) is int and rep["exit"] == p.returncode, f"{label}: report exit {rep.get('exit')!r}, process {p.returncode}"
    assert rep.get("ok") is (p.returncode == 0), f"{label}: report ok {rep.get('ok')!r}, process exit {p.returncode}"
    assert set(rep) == PIN_TOP_KEYS, f"{label}: top-level keys {sorted(rep)}"
    assert set(rep["counts"]) == PIN_COUNT_KEYS, f"{label}: counts keys {sorted(rep['counts'])}"
    assert all(type(v) is int for v in rep["counts"].values()), f"{label}: counts {rep['counts']}"
    if strict:
        assert "malformed_pins" in rep["findings"], f"{label}: findings holds no `malformed_pins` key (claims 0.5, 0.7)"
        assert set(rep["findings"]) == set(NEW_FINDINGS), f"{label}: findings keys {sorted(rep['findings'])}"
    else:
        assert set(OLD_FINDINGS) <= set(rep["findings"]) <= set(NEW_FINDINGS), f"{label}: findings keys {sorted(rep['findings'])}"
    assert rep["ok"] is not any(rep["findings"].values()), f"{label}: ok {rep['ok']} disagrees with the findings"
    return rep


def pin_check(rep, run, strict=True):
    """Whole-report comparison (claims 0.7): exit, ok, counts, fixtures_checked and every finding, with
    `malformed_pins` in strict mode only; a stray, doubled or missing entry reads red."""
    want = copy.deepcopy(run["want"])
    got = {"exit": rep["exit"], "ok": rep["ok"], "counts": rep["counts"], "fixtures_checked": rep["fixtures_checked"],
           "findings": {k: v for k, v in rep["findings"].items() if strict or k != "malformed_pins"}}
    if not strict:
        del want["findings"]["malformed_pins"]
    assert got == want, f"{run['label']}: the report differs from the case"
    if strict:
        for e in rep["findings"]["malformed_pins"]:
            assert isinstance(e, dict) and set(e) == ENTRY_KEYS, f"{run['label']}: entry {e!r}"
            assert type(e["line"]) is int and e["line"] >= 1, f"{run['label']}: line {e['line']!r} is no JSON integer >= 1"
            assert type(e["claims_file"]) is str and type(e["text"]) is str, f"{run['label']}: entry {e!r}"
    assert type(rep["map_hash"]) is str and HEX64.fullmatch(rep["map_hash"]), f"{run['label']}: map_hash {rep['map_hash']!r}"


def pin_load_map(run):
    with open(run["map_out"], encoding="utf-8") as f:
        return json.load(f)


def pin_check_map(rep, run):
    """C-PIN-04 (a), (h), C-PIN-05 (c): the map's report equals stdout's, and each claims_file is the map's sources path."""
    m = pin_load_map(run)
    assert set(m) == MAP_KEYS, f"{run['label']}: map keys {sorted(m)}"
    assert m["report"] == rep, f"{run['label']}: the map's report differs from stdout's"
    paths = [s["path"] for s in m["sources"]]
    assert paths == [w["claims_file"] for w in run["written"]], f"{run['label']}: map sources {paths}"
    assert {e["claims_file"] for e in rep["findings"]["malformed_pins"]} <= set(paths), f"{run['label']}: {paths}"


def pin_case(cid, row, variant, repo, factory, strict=True):
    """Build one case, run the script once, compare the whole report (and the map when the case writes one)."""
    case = pin_case_row(cid, row)
    if variant:
        assert pin_variant_ok(cid, case), f"{cid} row {row} has no variant"
    var = pin_variant(cid, row) if variant else None
    run = pin_build(repo, cid, case, var, lambda n: str(factory.mktemp(n)))
    rep = pin_report(pin_run(run["argv"], run["cwd"]), run["label"], strict)
    pin_check(rep, run, strict)
    if run["map_out"] and strict:
        pin_check_map(rep, run)
    return rep, run


# ---- C-PIN-01 … C-PIN-05: the case rows -----------------------------------------------------------------------------
@pytest.mark.parametrize("row,variant", pin_params("C-PIN-01"))
def test_C_PIN_01_candidate_is_decided_by_the_line_start(row, variant, repo, tmp_path_factory):
    """@claim C-PIN-01 · every candidate line yields exactly one pin or one `malformed_pins` entry, and a line that
    only mentions "source" yields nothing: B_f rows d, e, g-j and x (today: exit 0, nothing reported), known-good rows
    k-w and y (y: an undecodable byte inside the keyword). Round 2 re-pinned rows a, b, c, f (D20: no pin sign, so no
    candidate: exit 0, nothing reported) and z (D21: the leading U+FEFF reads as absent, so line 1 is a pin)."""
    pin_case("C-PIN-01", row, variant, repo, tmp_path_factory)


@pytest.mark.parametrize("row,variant", pin_params("C-PIN-02", PIN_KEPT_ROWS))
def test_C_PIN_02_kept_pin_parses_resolves_and_drifts_as_today(row, variant, repo, tmp_path_factory):
    """@claim C-PIN-02 · kept rows a-t, v and w-z3, the whole report minus the new key: green today by design, red
    under the kept-behaviour mutants of section 3 (drop the optional `>`, drop `re.I`, ASCII-only blanks, anchor after
    the hex, resolve against the cwd or --root, exists for isfile, full-length now/pinned, first pin only, normalised
    or back-quote-stripped drift path, decode errors dropped or raised, split at more than newline/CR/CRLF)."""
    pin_case("C-PIN-02", row, variant, repo, tmp_path_factory, strict=False)


@pytest.mark.parametrize("row,variant", pin_params("C-PIN-02"))
def test_C_PIN_02_well_formed_pin_and_upper_case_hex(row, variant, repo, tmp_path_factory):
    """@claim C-PIN-02 · every row with the whole report: the kept rows add `malformed_pins == []`; rows u1 and u2
    (an upper- or mixed-case hex) read one entry, no pin and no drift (today: a pin with `changed` drift)."""
    pin_case("C-PIN-02", row, variant, repo, tmp_path_factory)


@pytest.mark.parametrize("row,variant", pin_params("C-PIN-03"))
def test_C_PIN_03_malformed_candidate_is_one_entry_never_a_pin(row, variant, repo, tmp_path_factory):
    """@claim C-PIN-03 · every malformed candidate yields exactly one entry and nothing else: never dropped (today),
    never joined with the next line, never counted, never resolved (rows a-o; a is the headline wrap W; n holds an
    undecodable byte; o holds sixty entries, so a cap reads red)."""
    pin_case("C-PIN-03", row, variant, repo, tmp_path_factory)


@pytest.mark.parametrize("row,variant", pin_params("C-PIN-04"))
def test_C_PIN_04_entry_names_file_line_and_stripped_text(row, variant, repo, tmp_path_factory):
    """@claim C-PIN-04 · entry keys exactly claims_file, line, text; claims_file relative to --root and equal to the
    map's sources path; per-file line numbers; str.strip() text of any length, Unicode blanks included; --claims
    order; no dedupe by text or by line across files (rows a_abs-k)."""
    pin_case("C-PIN-04", row, variant, repo, tmp_path_factory)


@pytest.mark.parametrize("row,variant", pin_params("C-PIN-05"))
def test_C_PIN_05_malformed_pin_turns_the_run_red(row, variant, repo, tmp_path_factory):
    """@claim C-PIN-05 · a non-empty `malformed_pins` means ok false and exit 1 on stdout and in the map, also under
    --no-fixtures; source_pins counts checked pins only; known-good partners e and f stay exit 0."""
    pin_case("C-PIN-05", row, variant, repo, tmp_path_factory)


# ---- C-PIN-06: everything else stays as it is -----------------------------------------------------------------------
def _pin_mk(factory):
    return lambda n: str(factory.mktemp(n))


@pytest.mark.parametrize("cid,row", [("C-PIN-06", "b_G"), ("C-PIN-06", "busy_S"), ("C-PIN-05", "a"), ("C-PIN-05", "b")])
def test_C_PIN_06_a_key_sets_on_stdout_and_in_the_map(cid, row, repo, tmp_path_factory):
    """@claim C-PIN-06 (a) · top level exactly six keys, findings exactly the eight of claims 0.5, counts exactly the
    six old keys (a `counts.malformed_pins` reads red), on stdout and in the map's report (G, S, W, W --no-fixtures)."""
    mk = _pin_mk(tmp_path_factory)
    run = pin_build(repo, cid, pin_case_row(cid, row), None, mk, map_out=os.path.join(mk("map"), "claims-map.json"))
    rep = pin_report(pin_run(run["argv"], run["cwd"]), run["label"], strict=True)
    m = pin_load_map(run)
    assert set(m) == MAP_KEYS, sorted(m)
    for where, r in (("stdout", rep), ("map", m["report"])):
        assert set(r) == PIN_TOP_KEYS, (where, sorted(r))
        assert set(r["findings"]) == set(NEW_FINDINGS), (where, sorted(r["findings"]))
        assert set(r["counts"]) == PIN_COUNT_KEYS, (where, sorted(r["counts"]))


@pytest.mark.parametrize("row", ["b_G", "busy_S"])
def test_C_PIN_06_b_whole_reports_of_G_and_S(row, repo, tmp_path_factory):
    """@claim C-PIN-06 (b) · G's whole stdout report is today's plus `malformed_pins: []`; S (claims 0.6) keeps all
    seven old findings and their values and adds exactly one entry at line 4."""
    pin_case("C-PIN-06", row, False, repo, tmp_path_factory)


@pytest.mark.parametrize("row", ["b_G", "busy_S"])
def test_C_PIN_06_c_map_keys_header_and_hash_recipe(row, repo, tmp_path_factory):
    """@claim C-PIN-06 (c) · kept behaviour, green today by design: the map's seven keys, the header text, the map's
    report == stdout's (map_hash included), and hash == map_hash == sha256 of json.dumps(B, sort_keys=True) with B =
    the map without `hash` and without report.map_hash."""
    mk = _pin_mk(tmp_path_factory)
    run = pin_build(repo, "C-PIN-06", pin_case_row("C-PIN-06", row), None, mk, map_out=os.path.join(mk("map"), "claims-map.json"))
    rep = pin_report(pin_run(run["argv"], run["cwd"]), run["label"], strict=False)
    m = pin_load_map(run)
    assert set(m) == MAP_KEYS, sorted(m)
    assert m["header"] == MAP_HEADER, m["header"]
    assert m["report"] == rep, "the map's report differs from stdout's"
    body = copy.deepcopy(m)
    del body["hash"]
    del body["report"]["map_hash"]
    digest = hashlib.sha256(json.dumps(body, sort_keys=True).encode()).hexdigest()
    assert m["hash"] == rep["map_hash"] == digest, (m["hash"], rep["map_hash"], digest)


@pytest.mark.parametrize("row,frozen,claims_sha", [("b_G", H1, G_CLAIMS_SHA), ("busy_S", H2, S_CLAIMS_SHA)])
def test_C_PIN_06_d_only_the_new_key_moved_the_map_digest(row, frozen, claims_sha, repo, tmp_path_factory):
    """@claim C-PIN-06 (d) · with report.findings.malformed_pins also removed from B, the digest equals today's map
    hash for the same root: H1 for G, H2 for S (frozen from the reference build before any new code, R17)."""
    mk = _pin_mk(tmp_path_factory)
    run = pin_build(repo, "C-PIN-06", pin_case_row("C-PIN-06", row), None, mk, map_out=os.path.join(mk("map"), "claims-map.json"))
    rep = pin_report(pin_run(run["argv"], run["cwd"]), run["label"], strict=False)
    m = pin_load_map(run)
    assert m["sources"][0]["sha256"] == claims_sha, "fixture error (precondition guard): the claims bytes differ from claims 0.6"
    assert "malformed_pins" in rep["findings"] and "malformed_pins" in m["report"]["findings"], "no `malformed_pins` key"
    pin_check(rep, run, strict=True)
    assert m["report"] == rep, "the map's report differs from stdout's"
    body = copy.deepcopy(m)
    del body["hash"]
    del body["report"]["map_hash"]
    del body["report"]["findings"]["malformed_pins"]
    assert hashlib.sha256(json.dumps(body, sort_keys=True).encode()).hexdigest() == frozen


@pytest.mark.parametrize("row", ["e1", "e2", "e3"])
def test_C_PIN_06_e_bad_inputs_exit_2_with_the_three_key_object(row, repo, tmp_path_factory):
    """@claim C-PIN-06 (e) · kept behaviour, green today by design: a missing claims file alone, one after a file
    holding a malformed pin, and a folder as --claims each exit 2 with stdout exactly one JSON object
    {"ok": false, "error": "claims file missing: <that --claims value>", "exit": 2}."""
    case = pin_case_row("C-PIN-06", row)
    root = str(repo)
    pin_assert_is_G(root)
    argv, missing = ["--root", root], None
    for c in case["claims"]:
        full = os.path.join(root, c["path"])
        if c.get("missing"):
            assert not os.path.isfile(full), f"fixture error: {c['path']} exists as a file"
            missing = missing or full
        else:
            pin_write(full, pin_fill(c["text"], {"PIN": PIN, "PIN_UPPER": PIN_UPPER, "ABS": ""}))
        argv += ["--claims", full]
    argv += ["--tests", os.path.join(root, "tests"), "--fixtures", os.path.join(root, "fixtures", "known-bad")]
    p = pin_run(argv, str(tmp_path_factory.mktemp("cwd")))
    out = p.stdout.decode("utf-8", "replace")
    assert p.returncode == 2, f"exit {p.returncode}: {out[:600]}"
    obj = json.loads(out)  # exactly one object: extra data raises
    assert obj == {"ok": False, "error": "claims file missing: " + missing, "exit": 2}, obj
    assert type(obj["ok"]) is bool and type(obj["exit"]) is int, obj


def test_C_PIN_06_f_old_tests_fixture_and_helpers_stay_byte_identical():
    """@claim C-PIN-06 (f) · the 12 existing test functions, the `repo` fixture and the `sha` and `check` helpers are
    byte-identical to base 06e7629 (each defined once at module level), so no old test was edited to fit. The other
    half of (f) and all of (g) need the build commit: `git diff` and check_handoff.py at build review."""
    with open(__file__, encoding="utf-8") as f:
        source = f.read()
    lines = source.splitlines(keepends=True)
    seen = {}
    for node in ast.parse(source).body:
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)) and node.name in PIN_FROZEN_OLD:
            first = min([node.lineno] + [d.lineno for d in node.decorator_list])
            seg = "".join(lines[first - 1:node.end_lineno])
            seen.setdefault(node.name, []).append(hashlib.sha256(seg.encode("utf-8")).hexdigest())
    assert seen == {k: [v] for k, v in PIN_FROZEN_OLD.items()}


# ---- C-PIN-07: the real claims docs ---------------------------------------------------------------------------------
def pin_real_docs():
    """D = docs/specs/*-claims.md under the plugin root, found now, each with its canonical pin lines; the floor first."""
    docs = []
    for path in sorted(glob.glob(os.path.join(PIN_SPECS, "*-claims.md"))):
        with open(path, "rb") as f:
            raw = f.read()
        pins = []
        for n, line in enumerate(raw.decode("utf-8", "replace").split("\n"), 1):
            line = line[:-1] if line.endswith("\r") else line
            m = CANON.match(line)
            if m:
                pins.append({"line": n, "path": m.group(1), "text": line})
        docs.append({"name": os.path.basename(path), "raw": raw, "pins": pins})
    names = [d["name"] for d in docs]
    assert len(docs) >= 7 and "claims-check-claims.md" in names, f"floor: D = {names}"
    assert sum(len(d["pins"]) for d in docs) >= 1, "floor: the real docs hold no canonical pin"
    assert not [p["path"] for d in docs for p in d["pins"] if os.path.isabs(p["path"])], "floor: an absolute pin path"
    return docs


def pin_doc_edit(raw, line_no, new_text):
    """raw with line `line_no` (split at newline) replaced by new_text; a trailing CR stays on the line."""
    parts = raw.split(b"\n")
    cr = parts[line_no - 1].endswith(b"\r")
    parts[line_no - 1] = new_text.encode("utf-8") + (b"\r" if cr else b"")
    return b"\n".join(parts)


def pin_doc_run(doc, raw, mktemp):
    """A scratch copy of one real doc alone in a fresh root, nested one folder deeper than its deepest `..`; --tests
    an empty folder in another temp root; --no-fixtures. Returns the report and the copy's path relative to the root."""
    depth = 1 + max([p["path"].split("/").count("..") for p in doc["pins"]] or [0])
    root = mktemp("doc")
    folders = [f"n{k}" for k in range(1, depth + 1)]
    copy_path = os.path.join(root, *folders, doc["name"])
    os.makedirs(os.path.dirname(copy_path))
    with open(copy_path, "wb") as f:
        f.write(raw)
    p = pin_run(["--root", root, "--claims", copy_path, "--tests", mktemp("empty-tests"), "--no-fixtures"], mktemp("cwd"))
    return pin_report(p, doc["name"], strict=True), "/".join(folders + [doc["name"]])


def pin_doc_got(rep):
    return {"malformed_pins": rep["findings"]["malformed_pins"], "source_pins": rep["counts"]["source_pins"],
            "source_drift": rep["findings"]["source_drift"]}


def test_C_PIN_07_a_every_real_claims_doc_reads_clean_and_keeps_every_pin(tmp_path_factory):
    """@claim C-PIN-07 (a) · each claims doc of the plugin, copied alone: `malformed_pins` present and [], source_pins
    == its n canonical pins, and each canonical pin one `missing` drift entry in line order (floor: >= 7 docs, this
    doc among them, >= 1 pin, no absolute path)."""
    pin_case_row("C-PIN-07", "a")
    mk, bad = _pin_mk(tmp_path_factory), []
    for d in pin_real_docs():
        rep, _ = pin_doc_run(d, d["raw"], mk)
        want = {"malformed_pins": [], "source_pins": len(d["pins"]),
                "source_drift": [{"path": p["path"], "problem": "missing"} for p in d["pins"]]}
        if pin_doc_got(rep) != want:
            bad.append({"doc": d["name"], "got": pin_doc_got(rep), "want": want})
    assert not bad, json.dumps(bad, indent=1)[:4000]


def test_C_PIN_07_b_each_real_pin_wrapped_reads_as_one_entry(tmp_path_factory):
    """@claim C-PIN-07 (b) · live known-bad: for each doc and each canonical pin line i, the blank before `sha256:`
    turned into a newline plus `> ` (the wrap): one entry at line i with text `> source: <path>`, source_pins n - 1,
    the other pins `missing` in order."""
    pin_case_row("C-PIN-07", "b")
    mk, bad, total = _pin_mk(tmp_path_factory), [], 0
    docs = pin_real_docs()
    for d in docs:
        for i, pin in enumerate(d["pins"]):
            head = "> source: " + pin["path"]
            assert pin["text"].startswith(head + " sha256:"), pin
            raw = pin_doc_edit(d["raw"], pin["line"], head + "\n> sha256:" + pin["text"][len(head + " sha256:"):])
            rep, rel = pin_doc_run(d, raw, mk)
            want = {"malformed_pins": [{"claims_file": rel, "line": pin["line"], "text": head}],
                    "source_pins": len(d["pins"]) - 1,
                    "source_drift": [{"path": q["path"], "problem": "missing"} for j, q in enumerate(d["pins"]) if j != i]}
            if pin_doc_got(rep) != want:
                bad.append({"doc": d["name"], "line": pin["line"], "got": pin_doc_got(rep), "want": want})
            total += 1
    assert total == sum(len(d["pins"]) for d in docs) >= 1
    assert not bad, json.dumps(bad, indent=1)[:4000]


def test_C_PIN_07_c_first_real_pin_upper_case_hex_reads_as_one_entry(tmp_path_factory):
    """@claim C-PIN-07 (c) · live known-bad: for each doc with n >= 1, the hex of its first canonical pin upper-cased:
    one entry at that line with the edited line as text, source_pins n - 1, no drift entry for that pin."""
    pin_case_row("C-PIN-07", "c")
    mk, bad, total = _pin_mk(tmp_path_factory), [], 0
    for d in pin_real_docs():
        if not d["pins"]:
            continue
        pin = d["pins"][0]
        hexpart = pin["text"][-64:]
        assert HEX64.fullmatch(hexpart) and hexpart.upper() != hexpart, pin
        edited = pin["text"][:-64] + hexpart.upper()
        rep, rel = pin_doc_run(d, pin_doc_edit(d["raw"], pin["line"], edited), mk)
        want = {"malformed_pins": [{"claims_file": rel, "line": pin["line"], "text": edited}],
                "source_pins": len(d["pins"]) - 1,
                "source_drift": [{"path": q["path"], "problem": "missing"} for q in d["pins"][1:]]}
        if pin_doc_got(rep) != want:
            bad.append({"doc": d["name"], "got": pin_doc_got(rep), "want": want})
        total += 1
    assert total >= 1
    assert not bad, json.dumps(bad, indent=1)[:4000]


# ---- C-PIN-08: read-only and deterministic --------------------------------------------------------------------------
@pytest.mark.parametrize("row", ["W", "S"])
def test_C_PIN_08_a_reports_the_entry_and_repairs_nothing(row, repo, tmp_path_factory):
    """@claim C-PIN-08 (a) · a run without --map-out reports the expected entry (asserted first, T2) and leaves every
    file and folder under the root identical, the claims file with the malformed pin included."""
    run = pin_build(repo, "C-PIN-08", pin_case_row("C-PIN-08", row), None, _pin_mk(tmp_path_factory))
    before = pin_tree(run["root"])
    rep = pin_report(pin_run(run["argv"], run["cwd"]), run["label"], strict=True)
    pin_check(rep, run, strict=True)
    assert pin_tree(run["root"]) == before, "the run changed the fixture root"


@pytest.mark.parametrize("row", ["W", "S"])
def test_C_PIN_08_b_map_out_outside_the_root_changes_nothing_under_it(row, repo, tmp_path_factory):
    """@claim C-PIN-08 (b) · kept behaviour, green today by design: --map-out to a path outside the root writes that
    map and changes nothing under the root."""
    mk = _pin_mk(tmp_path_factory)
    run = pin_build(repo, "C-PIN-08", pin_case_row("C-PIN-08", row), None, mk, map_out=os.path.join(mk("map"), "claims-map.json"))
    assert os.path.commonpath([run["map_out"], run["root"]]) != run["root"], "fixture error: the map path sits under the root"
    before = pin_tree(run["root"])
    rep = pin_report(pin_run(run["argv"], run["cwd"]), run["label"], strict=False)
    assert pin_tree(run["root"]) == before, "the run changed the fixture root"
    m = pin_load_map(run)
    assert set(m) == MAP_KEYS and m["report"] == rep


@pytest.mark.parametrize("row", ["W", "S", "M8"])
def test_C_PIN_08_c_repeat_runs_print_and_write_the_same_bytes(row, repo, tmp_path_factory):
    """@claim C-PIN-08 (c) · kept behaviour, green today by design: two runs print byte-identical stdout, the second
    from another cwd, and two --map-out runs write byte-identical maps. M8 (eight entries) is added beyond W and S
    because one entry cannot show an unordered collection."""
    mk = _pin_mk(tmp_path_factory)
    run = pin_build(repo, "C-PIN-08", pin_case_row("C-PIN-08", row), None, mk)
    p1, p2 = pin_run(run["argv"], run["cwd"]), pin_run(run["argv"], mk("cwd-other"))
    m1, m2 = os.path.join(mk("map"), "claims-map.json"), os.path.join(mk("map"), "claims-map.json")
    q1, q2 = pin_run(run["argv"] + ["--map-out", m1], mk("cwd-a")), pin_run(run["argv"] + ["--map-out", m2], mk("cwd-b"))
    for p in (p1, p2, q1, q2):
        pin_report(p, run["label"], strict=False)
    assert p1.stdout == p2.stdout == q1.stdout == q2.stdout, "stdout differs between runs"
    with open(m1, "rb") as f1, open(m2, "rb") as f2:
        assert f1.read() == f2.read(), "the two maps differ"


@pytest.mark.parametrize("row", ["W", "S"])
def test_C_PIN_08_d_stdout_names_no_machine_path(row, repo, tmp_path_factory):
    """@claim C-PIN-08 (d) · kept behaviour, green today by design: stdout (every entry included) holds no absolute
    path of the claims file, of the fixture root or of the cwd, and not the root folder's name."""
    run = pin_build(repo, "C-PIN-08", pin_case_row("C-PIN-08", row), None, _pin_mk(tmp_path_factory))
    p = pin_run(run["argv"], run["cwd"])
    pin_report(p, run["label"], strict=False)
    out = p.stdout.decode("utf-8", "replace")
    full = run["written"][0]["full"]
    needles = {run["root"], os.path.realpath(run["root"]), os.path.basename(run["root"]), full, os.path.realpath(full),
               run["cwd"], os.path.realpath(run["cwd"])}
    assert not [s for s in needles if s and s in out], [s for s in needles if s and s in out]
