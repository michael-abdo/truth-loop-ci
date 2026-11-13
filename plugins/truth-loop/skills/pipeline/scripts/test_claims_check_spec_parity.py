"""claims_check --spec reader parity: tests for C-CKS-03 of docs/specs/claims-check-spec-claims.md.

spec_check.py (this folder) and claims_check.py (../../truth-telling/scripts/) must read the same requirement ids from
every spec, order included, or refuse it with the same `error` text. This test lives in the pipeline skill because it
needs both scripts, and the pipeline skill depends on truth-telling, never the reverse (PIPELINE.md step 8). Both
scripts are found from this file's own path, never from an environment variable, a setting or an argument, so no switch
exists that could point the test at an agreeing pair. claims_check.py runs from an isolated copy: the file alone in a
fresh temporary folder, on fixture Z's claims file with an empty tests folder and --no-fixtures.

Corpus K: (i) every docs/specs/*-spec.md under the plugin root, globbed at test time; (ii) every row of Table 0.2
(bytes from the descriptor fixtures/known-bad/C-CKS-03.json, machine-copied from the doc); (iii) the nine filesystem
rows of 0.2, both scripts run from the folder that holds the object with the same value; (iv) seeded random specs,
drawn until 100 read at least one id on spec_check's side (refused draws on the way stay in K), each line built from
parts that hit every rule of 0.1 and 0.2: runs of 0-8 `#`, the 29 blanks plus U+200B and U+FEFF, leading `*` `_` and
back-quotes, fence lines (three or four back-quotes or tildes, indented 0-4, bare or with text), R- r- REQ- R_ shapes
with areas of capitals, digits, lower case or non-ASCII letters and 1-4 ASCII, Arabic-Indic or full-width digits,
\\n \\r\\n lone \\r U+2028 NEL and form-feed endings, undecodable bytes, a NUL before and after byte 8192, Non-goals and
Open-questions headers. The seed comes from CLAIMS_CHECK_TEST_SEED (random when unset) and is printed, so a red run
replays. Floors: (i) holds at least 2 files, gate-phase-spec.md and dashboard-match-spec.md among them; across K at
least 100 specs read ids on both sides and at least 15 are refused on both sides, with each of spec_missing,
spec_unreadable, spec_binary and zero_requirements at least once.

Evidence: E1 + E3 from both scripts, each a separate `python3 -I` subprocess (timeout 120 s, one run per spec, no
retry). A side that prints no JSON object (a crash, a missing script, a usage error) reads red, never "both failed
alike". The corpus never comes from either script's output (R17).

Red today by design: claims_check.py has no --spec flag (exit 2, empty stdout), so every spec of K reads red.
B_f, recorded in the descriptor's planted_faults and run on scratch copies of the whole plugin tree with this test run
there: spec_check.py taking one digit (rows j, bf), spec_check.py without fences (rows o, p, q, r, bf), spec_check.py
with a 16384-byte probe (row aa), and the spec-reading faults of claims section 3 planted in claims_check.py.
"""
import base64
import glob
import json
import os
import random
import shutil
import stat
import subprocess
import sys

import pytest

HERE = os.path.dirname(os.path.abspath(__file__))
PLUGIN = os.path.normpath(os.path.join(HERE, "..", "..", ".."))
SPEC_CHECK = os.path.join(HERE, "spec_check.py")
CLAIMS_CHECK = os.path.join(PLUGIN, "skills", "truth-telling", "scripts", "claims_check.py")
DESCRIPTOR = os.path.join(PLUGIN, "fixtures", "known-bad", "C-CKS-03.json")
TIMEOUT = 120  # seconds per run on a loaded machine; a hang reads red, never a retry
Z_CLAIMS = "#### C-V-01 · z\nCovers: R-ACME-01\n"  # claims 0.9, fixture Z
_SEED_ENV = os.environ.get("CLAIMS_CHECK_TEST_SEED", "").strip()
SEED = int(_SEED_ENV) if _SEED_ENV else random.SystemRandom().randrange(1, 2 ** 31)
PARITY_ROWS = (["t02_" + r for r in ("a b c d e f g h i j k l m n o p q r s t u v w x y z aa ab ba bb bc bd be bf bg bh").split()]
               + ["fs_" + r for r in "nope adir afifo devnull dangling afile empty loop locked".split()])

# ---- the random part (iv): parts that hit every rule of 0.1 and 0.2 ---------------------------------------------------
BLANKS = ([chr(c) for c in range(0x09, 0x0E)] + [chr(c) for c in range(0x1C, 0x21)] + ["\x85", "\xa0", " "]
          + [chr(c) for c in range(0x2000, 0x200B)] + [" ", " ", " ", " ", "　"])
NON_BLANKS = ["​", "﻿"]
DIGITS = {"ascii": "0123456789", "arabic": "".join(chr(0x660 + i) for i in range(10)),
          "full": "".join(chr(0xFF10 + i) for i in range(10))}
AREAS = ["ACME"] * 6 + ["A1B2", "12", "X9", "acme", "Acme", "ÄCME", "ℜ", "é1"]
PREFIXES = ["R-"] * 10 + ["r-", "REQ-", "R_"]
TAILS = ["", "", " a", " · text", ".", ":", " c", "a", "-b", "_c", "/08", " ##", "   ", "�", "R-ACME-02", "·d"]
LEADS = [""] * 6 + ["*", "**", "_", "`", "```", "*_`", "__**"]
BEFORE = [""] * 14 + [" ", "\t", "﻿", "> ", "- "]
ENDINGS = ["\n"] * 10 + ["\r\n", "\r\n", "\r", " ", "\x85", "\x0c"]
FENCES = ["```", "````", "~~~", "~~~~"]
BAD_BYTES = [b"\xff", b"\xc3", b"\xe2\x80", b"\x80"]
assert len(BLANKS) == 29, "the 29 blanks of 0.2"


def rid(rng):
    prefix = rng.choice(PREFIXES)
    sep = "_" if prefix == "R_" else "-"
    digits = DIGITS[rng.choice(["ascii"] * 8 + ["arabic", "full"])]
    n = rng.choice([2, 2, 2, 2, 2, 3, 4, 1])
    return prefix + rng.choice(AREAS) + sep + "".join(rng.choice(digits) for _ in range(n))


def header_line(rng):
    blank = rng.choice([" "] * 12 + BLANKS + NON_BLANKS + [""])
    if rng.random() < 0.1:
        blank += rng.choice(BLANKS)
    hashes = "#" * rng.choice([0, 1, 2, 2, 2, 2, 3, 4, 4, 5, 6, 7, 8])
    return rng.choice(BEFORE) + hashes + blank + rng.choice(LEADS) + rid(rng) + rng.choice(TAILS)


def fence_line(rng):
    return rng.choice(["", " ", "  ", "   ", "    ", "\t"]) + rng.choice(FENCES) + rng.choice(["", "", "python", " not closed by this text"])


def section_line(rng):
    return rng.choice(["## Non-goals", "## Open questions", "## Non-goals " + rid(rng), "## Open questions " + rid(rng), "# spec"])


def prose_line(rng):
    return rng.choice(["The spec names ", "- ", "| ", "see ", ""]) + rid(rng) + rng.choice([" in prose.", " | a table |", ""])


def draw(rng):
    """One random spec as bytes."""
    parts = []
    for _ in range(rng.randint(1, 9)):
        r = rng.random()
        line = header_line(rng) if r < 0.66 else fence_line(rng) if r < 0.75 else section_line(rng) if r < 0.84 else prose_line(rng)
        b = line.encode("utf-8")
        if rng.random() < 0.08:
            k = rng.randint(0, len(b))
            b = b[:k] + rng.choice(BAD_BYTES) + b[k:]
        parts.append(b + rng.choice(ENDINGS).encode("utf-8"))
    if rng.random() < 0.45:  # a plain requirement header somewhere, so about half the draws read ids
        parts.insert(rng.randint(0, len(parts)), ("## R-ACME-%02d · anchor\n" % rng.randint(1, 99)).encode("utf-8"))
    data = b"".join(parts)
    r = rng.random()
    if r < 0.03:  # a NUL inside the first 8192 bytes: binary
        k = rng.randint(0, min(len(data), 8191))
        data = data[:k] + b"\x00" + data[k:]
    elif r < 0.07:  # a NUL at byte 8191 (binary), 8192 or later (text)
        at = rng.choice([8191, 8192, 8192 + rng.randint(1, 60)])
        data = data + b"x" * (max(1, at - len(data)) - 1) + b"\n"
        data = data[:at] + b"\x00\n" + parts[0]
    return data


# ---- one comparison ---------------------------------------------------------------------------------------------------
def run(argv, cwd):
    return subprocess.run([sys.executable, "-I", *argv], cwd=cwd, capture_output=True, timeout=TIMEOUT)


def reading(p, who):
    """('ids', [...]) or ('refused', error), or ('red', why) when the side printed no JSON object or broke its contract."""
    out = p.stdout.decode("utf-8", "replace")
    if not out.strip():
        return ("red", f"{who} printed no JSON (exit {p.returncode}, stderr {p.stderr.decode('utf-8', 'replace')[-200:]!r})")
    try:
        obj = json.loads(out)
    except ValueError as exc:
        return ("red", f"{who} printed no single JSON object ({exc})")
    if not isinstance(obj, dict):
        return ("red", f"{who} printed no JSON object")
    if p.returncode == 2:
        if obj.get("exit") == 2 and obj.get("ok") is False and type(obj.get("error")) is str:
            return ("refused", obj["error"])
        return ("red", f"{who} exit 2 without the refusal object: {out[:200]!r}")
    if p.returncode not in (0, 1) or obj.get("exit") != p.returncode:
        return ("red", f"{who} exit {p.returncode}, report exit {obj.get('exit')!r}")
    if who == "spec_check":
        ids = obj["requirement_ids"] if "requirement_ids" in obj else None
    else:
        spec = obj["spec"] if "spec" in obj else None
        ids = spec["requirement_ids"] if isinstance(spec, dict) and "requirement_ids" in spec else None
    if not isinstance(ids, list):
        return ("red", f"{who} read the spec but printed no requirement_ids list")
    return ("ids", ids)


class Parity:
    def __init__(self, factory):
        self.factory = factory
        alone = str(factory.mktemp("alone"))
        shutil.copyfile(CLAIMS_CHECK, os.path.join(alone, "claims_check.py"))
        assert os.listdir(alone) == ["claims_check.py"], os.listdir(alone)
        self.alone = os.path.join(alone, "claims_check.py")
        self.results = []

    def z_root(self):
        root = str(self.factory.mktemp("z"))
        os.makedirs(os.path.join(root, "docs"))
        os.makedirs(os.path.join(root, "tests"))
        with open(os.path.join(root, "docs", "z-claims.md"), "wb") as f:
            f.write(Z_CLAIMS.encode("utf-8"))
        return root

    def compare(self, part, name, value, cwd):
        sc = reading(run([SPEC_CHECK, "--spec", value], cwd), "spec_check")
        z = self.z_root()
        cc = reading(run([self.alone, "--root", z, "--claims", os.path.join(z, "docs", "z-claims.md"), "--tests",
                          os.path.join(z, "tests"), "--no-fixtures", "--spec", value], cwd), "claims_check")
        agree = sc[0] != "red" and cc[0] != "red" and sc == cc
        rec = {"part": part, "name": name, "spec_check": sc, "claims_check": cc, "agree": agree}
        self.results.append(rec)
        return rec

    def part(self, part):
        return [r for r in self.results if r["part"] == part]


def descriptor():
    with open(DESCRIPTOR, encoding="utf-8") as f:
        d = json.load(f)
    assert d.get("claim") == "C-CKS-03", d.get("claim")
    rows = [str(c.get("row")) for c in d["cases"]]
    assert sorted(rows) == sorted(PARITY_ROWS), f"the descriptor's rows differ from PARITY_ROWS: {sorted(set(rows) ^ set(PARITY_ROWS))}"
    assert all(str(c.get("why", "")).strip() for c in d["cases"]), "a case gives no why"
    return d


def make(full, val):
    """One filesystem object of 0.2's filesystem rows; returns a path whose mode must be restored, or None."""
    if isinstance(val, str):
        with open(full, "w", encoding="utf-8") as f:
            f.write(val)
    elif val.get("dir"):
        os.makedirs(full)
    elif val.get("fifo"):
        os.mkfifo(full)
    elif "symlink" in val:
        os.symlink(val["symlink"], full)
    elif val.get("mode") == "000":
        with open(full, "w", encoding="utf-8") as f:
            f.write(val["text"])
        os.chmod(full, 0)
        assert stat.S_IMODE(os.stat(full).st_mode) == 0, f"fixture error: mode 000 did not take hold on {full}"
        return full
    else:
        raise AssertionError(f"fixture error: {val!r}")
    return None


@pytest.fixture(scope="module")
def parity(tmp_path_factory):
    """Build K and run both scripts once on each spec of it, from the same working directory with the same value."""
    d = descriptor()
    k = Parity(tmp_path_factory)
    # (i) the plugin's real specs, globbed now
    for path in sorted(glob.glob(os.path.join(PLUGIN, "docs", "specs", "*-spec.md"))):
        k.compare("i", os.path.basename(path), path, str(tmp_path_factory.mktemp("cwd")))
    # (ii) Table 0.2, byte for byte
    for c in d["cases"]:
        if c["row"].startswith("t02_"):
            folder = str(tmp_path_factory.mktemp("t02"))
            spec = os.path.join(folder, c["row"][4:] + "-spec.md")
            with open(spec, "wb") as f:
                f.write(base64.b64decode(c["spec_b64"]))
            k.compare("ii", c["row"], spec, str(tmp_path_factory.mktemp("cwd")))
    # (iii) the filesystem rows, run from the folder that holds the object, the value as 0.2 writes it
    for c in d["cases"]:
        if c["row"].startswith("fs_"):
            folder = str(tmp_path_factory.mktemp("fs"))
            locked = []
            try:
                for name, val in c["make"].items():
                    m = make(os.path.join(folder, name), val)
                    if m:
                        locked.append(m)
                k.compare("iii", c["row"], c["value"], folder)
            finally:
                for m in locked:
                    os.chmod(m, 0o644)
    # (iv) seeded random specs until 100 read ids on spec_check's side
    rnd = d["random"]
    rng = random.Random(f"{SEED}/parity")
    print(f"C-CKS-03 random part: CLAIMS_CHECK_TEST_SEED={SEED}")
    folder = str(tmp_path_factory.mktemp("random"))
    cwd = str(tmp_path_factory.mktemp("cwd"))
    read, n = 0, 0
    while read < rnd["reading_draws"] and n < rnd["max_draws"]:
        spec = os.path.join(folder, f"r{n:04d}-spec.md")
        with open(spec, "wb") as f:
            f.write(draw(rng))
        rec = k.compare("iv", f"draw {n} (seed {SEED})", spec, cwd)
        n += 1
        if rec["spec_check"][0] == "ids" and rec["spec_check"][1]:
            read += 1
    k.draws, k.read = n, read
    k.descriptor = d
    return k


def disagreements(rows):
    return [{"name": r["name"], "spec_check": r["spec_check"], "claims_check": r["claims_check"]} for r in rows if not r["agree"]]


def test_C_CKS_03_i_the_real_specs_read_the_same_on_both_sides(parity):
    """@claim C-CKS-03 (i) · every docs/specs/*-spec.md of the plugin (globbed now; floor: >= 2 files with
    gate-phase-spec.md and dashboard-match-spec.md among them) reads the same requirement ids, in the same order, on both
    sides."""
    rows = parity.part("i")
    floors = parity.descriptor["floors"]
    names = [r["name"] for r in rows]
    assert len(rows) >= floors["real_specs_min"] and set(floors["real_specs_named"]) <= set(names), f"floor: {names}"
    bad = disagreements(rows)
    assert not bad, json.dumps(bad, ensure_ascii=True)[:3000]


def test_C_CKS_03_ii_table_0_2_reads_the_same_on_both_sides(parity):
    """@claim C-CKS-03 (ii) · every row of Table 0.2 (36 byte-exact specs): the same id list, or the same refusal text."""
    rows = parity.part("ii")
    assert len(rows) == len([r for r in PARITY_ROWS if r.startswith("t02_")]), len(rows)
    bad = disagreements(rows)
    assert not bad, json.dumps(bad, ensure_ascii=True)[:3000]


def test_C_CKS_03_iii_filesystem_rows_refuse_with_the_same_text(parity):
    """@claim C-CKS-03 (iii) · the nine filesystem rows (nothing, a folder, a FIFO, /dev/null, a dangling link, a path
    through a file, the empty string, a link loop, a mode-000 file), run from the folder holding the object: the same
    `error` on both sides (as root the mode-000 file reads ids on both sides, which still agrees)."""
    rows = parity.part("iii")
    assert len(rows) == 9, len(rows)
    bad = disagreements(rows)
    assert not bad, json.dumps(bad, ensure_ascii=True)[:3000]


def test_C_CKS_03_iv_random_specs_read_the_same_on_both_sides(parity):
    """@claim C-CKS-03 (iv) · seeded random specs, drawn until 100 read at least one id on spec_check's side (the seed is
    printed; refused draws stay in K): no draw differs."""
    rows = parity.part("iv")
    assert parity.read >= parity.descriptor["random"]["reading_draws"], f"only {parity.read} of {parity.draws} draws read ids"
    bad = disagreements(rows)
    assert not bad, (f"CLAIMS_CHECK_TEST_SEED={SEED}: {len(bad)} of {len(rows)} draws differ: " + json.dumps(bad, ensure_ascii=True)[:3000])


def test_C_CKS_03_floors_across_the_corpus(parity):
    """@claim C-CKS-03 floors · across K at least 100 specs read ids on both sides and at least 15 are refused on both
    sides, with each of spec_missing, spec_unreadable, spec_binary and zero_requirements at least once (counted on
    agreeing specs only, so an empty or broken corpus never passes)."""
    floors = parity.descriptor["floors"]
    agree = [r for r in parity.results if r["agree"]]
    both_read = [r for r in agree if r["spec_check"][0] == "ids" and r["spec_check"][1]]
    both_refused = [r for r in agree if r["spec_check"][0] == "refused"]
    tokens = {r["spec_check"][1].split(":")[0] for r in both_refused}
    assert len(both_read) >= floors["read_both_min"], f"{len(both_read)} specs read ids on both sides"
    assert len(both_refused) >= floors["refused_both_min"], f"{len(both_refused)} specs refused on both sides"
    assert set(floors["tokens"]) <= tokens, f"refusal tokens seen on both sides: {sorted(tokens)}"
