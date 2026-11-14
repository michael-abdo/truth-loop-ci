"""write_handoff.py --fixtures then check_handoff.py: tests for C-HFX-10 of docs/specs/handoff-fixtures-claims.md.

This file lives in the pipeline skill because it needs both scripts (truth-telling's writer, execute's checker); the
pipeline skill may depend on both while each of them keeps working alone (PIPELINE.md step 8). Both scripts, and
claims_check.py for the fixture maps of T and the variants, are found from this file's own path, never from an
environment variable.

(a) the writer over R, MANY, T and a variant, then the checker over the same tree, prints K0 (fixtures_locked 3, 15,
2), exit 0; (b) the same over the live repository for the claims-check-spec map (handoff in a temp folder) prints
05i's line; (c) the checker run twice prints the same bytes and leaves the tree and the handoff byte for byte, mode
for mode as they were (a FIFO, a link or a folder recorded by type alone, never opened); (d) the writer run twice
writes the same bytes and changes nothing but --out; (e) every refusal row of the writer's and the checker's
refusal claims (descriptors named in this claim's own descriptor) leaves the snapshot unchanged, each run also
asserting its exact refusal, so no row passes on a script that does nothing.

The round trip proves the two scripts agree, not that either holds the truth (T10, T15): the other claims pin each
side against the doc's oracles. Red today by design: the writer rejects --fixtures (exit 2), so (a) and (b) read
red; (c) writes its own handoff with --fixtures (no check has touched that tree before its snapshot, so a cache the
first check leaves shows) and pairs with (a) on a fresh R tree; (d) pairs with (a) on its own tree afterwards; and
(e) asserts the refusal texts today's scripts never print.
Evidence: E1 + E3 from separate `python3 -I` subprocesses, 120 s timeout, one run per case, fresh temp folders;
snapshots taken by the test. Variants draw from HANDOFF_FIXTURES_TEST_SEED (random when unset, printed).
"""
import base64
import copy
import hashlib
import json
import os
import posixpath
import random
import re
import shutil
import stat
import string
import subprocess
import sys

import pytest

HERE = os.path.dirname(os.path.abspath(__file__))
PLUGIN = os.path.normpath(os.path.join(HERE, "..", "..", ".."))
REPO = os.path.dirname(os.path.dirname(PLUGIN))
WRITE = os.path.join(PLUGIN, "skills", "truth-telling", "scripts", "write_handoff.py")
CHECK = os.path.join(PLUGIN, "skills", "execute", "scripts", "check_handoff.py")
CLAIMS_CHECK = os.path.join(PLUGIN, "skills", "truth-telling", "scripts", "claims_check.py")
DESCRIPTORS = os.path.join(PLUGIN, "fixtures", "known-bad")
TIMEOUT = 120
_SEED_TEXT = os.environ.get("HANDOFF_FIXTURES_TEST_SEED", "").strip()
SEED = int(_SEED_TEXT) if _SEED_TEXT else random.SystemRandom().randrange(1, 2 ** 31)
CLAIM = "C-HFX-10"
ROWS = ["10a_r", "10a_many", "10a_t", "10b", "10c", "10d", "10e"]
VARIANT_ROWS = {"10a_r"}
LIVE_DIR = "plugins/truth-loop/fixtures/known-bad"
AUTHORED = '{"claims":"m1","tests":"m2","review":"m3"}'
CACHES = {"__pycache__", ".pytest_cache"}  # written by any pytest run beside the scripts; never part of a snapshot

D0 = "fixtures/known-bad"
F1, F2, F3 = D0 + "/C-V-01.extra.json", D0 + "/C-V-01.json", D0 + "/C-V-02.json"
CLAIMS_REL, TEST_REL, MAP_REL = "docs/x-claims.md", "tests/test_x.py", "docs/x-claims-map.json"
R_FILES = (
    (CLAIMS_REL, b"# x claims\n\n#### C-V-01 \xc2\xb7 first\nbody\n\n#### C-V-02 \xc2\xb7 second\nbody\n",
     "02724955c9baa36f022de4917c3b6fedb0e06f688b3853e67c13705419e39f4b"),
    (TEST_REL, b'def test_one():\n    """@claim C-V-01"""\n    assert False\n\n\ndef test_two():\n    """@claim C-V-02"""\n'
               b'    assert True\n', "373f63319b57627b37aafb65797ea13cf4ef53361c6a5bca0a78392a9c51d618"),
    (F2, b'{"claim": "C-V-01", "case": "a"}\n', "3f73ddd2662721857038a3cb0786588e91d7cee24a62bad1b73a5f1640aac41d"),
    (F1, b'{"claim": "C-V-01", "case": "b"}\n', "11ddc0f5d21647dbe86deffa7807669444f4c9c650c72df8a034af60387be001"),
    (F3, b'{"claim": "C-V-02", "case": "a"}\n', "63d56d31ce60f9edd9afed6e11582299ae5de29ea2f227e46d588a74e7b117a2"),
    (D0 + "/C-W-01.json", b'{"claim": "C-W-01"}\n', "b2944ca4b4c52cf3e474438b1b364844ee84d39ba9651bd1bfebb9626c66e302"),
    (D0 + "/README.md", b"not a fixture\n", "0c93736acbbabd557d02495df5feebe3c07bb0c7ddef62d7d8f577dc241ce704"),
    (D0 + "/C-V-01x.json", b'{"near": "miss"}\n', "cf677bccba80b898e6dcc9f02a4a98d6129f4e5208e353cd56fa982e57f47b85"),
)
T_FILES = (
    ("docs/t-claims.md", b"# t\n\n#### T-VX-1 \xc2\xb7 one\n\n#### T-VX-2 \xc2\xb7 two\n"),
    ("tests/test_t.py", b'def test_one():\n    """@claim T-VX-1"""\n    assert False\n\n\ndef test_two():\n'
                        b'    """@claim T-VX-2"""\n    assert True\n'),
    (D0 + "/T-VX-1.json", b'{"claim": "T-VX-1"}\n'),
    (D0 + "/T-VX-2.case.json", b'{"claim": "T-VX-2", "case": "case"}\n'),
    (D0 + "/C-V-01.json", b'{"decoy": "C-V-01"}\n'),
)
MAP_SHA256 = "0a8a3e6ab3511e906f633948f48ed31250ef8759c3ae9e2f1e34f2262c578131"
MAP_HASH = "00de10e3564a81a942c10c52f4c9013a64e638d20c79c4179d4ef669777fd7a6"
H1_SHA256 = "679579da271ae4048573b10ac86df78ba6430abf79fc863a6ca658353e11f459"
H2_SHA256 = "118b992d3c6c37a4cea3f5f36d109d065a875dd55aa424dd3619eea108df8f8f"
COUNTS = {"claims": 2, "claims_with_tests": 2, "known_bad": 2, "source_pins": 0, "table_row_definitions": 0, "test_files": 1}
FINDINGS = {"duplicate_ids": [], "malformed_ids": {}, "malformed_pins": [], "missing_known_bad": [], "orphan_claims": [],
            "orphan_tests": [], "source_drift": [], "unknown_ids": {}}


def sha_bytes(data):
    return hashlib.sha256(data).hexdigest()


def file_sha(root, rel):
    with open(os.path.join(root, rel), "rb") as f:
        return sha_bytes(f.read())


def put(root, rel, data):
    full = os.path.join(root, rel)
    os.makedirs(os.path.dirname(full), exist_ok=True)
    with open(full, "wb") as f:
        f.write(data)


class Ident:
    label = "base"

    def path(self, p):
        return p

    def text(self, s):
        return s

    def data(self, b):
        return b


IDENT = Ident()


class Variant:
    """0.6 variants: fixtures/known-bad -> <a>/<b>; area V -> 2-5 capitals other than V, W, HFX; tree under plugins/<c>/."""
    TAKEN_WORDS = {"fixtures", "known-bad", "docs", "tests", "sub"}
    TAKEN_AREAS = {"V", "W", "HFX"}

    def __init__(self, label):
        rng = random.Random(f"{SEED}/{label}")

        def word():
            while True:
                w = "".join(rng.choice(string.ascii_lowercase) for _ in range(rng.randint(3, 8)))
                if w not in self.TAKEN_WORDS:
                    return w

        self.a, self.b, self.c = word(), word(), word()
        while True:
            self.area = "".join(rng.choice(string.ascii_uppercase) for _ in range(rng.randint(2, 5)))
            if self.area not in self.TAKEN_AREAS:
                break
        print(f"variant {label}: HANDOFF_FIXTURES_TEST_SEED={SEED} folder={self.a}/{self.b} area={self.area} "
              f"prefix=plugins/{self.c}/")

    def path(self, p):
        if p == D0 or p.startswith(D0 + "/"):
            p = f"{self.a}/{self.b}" + p[len(D0):]
        return f"plugins/{self.c}/" + p.replace("C-V-", f"C-{self.area}-")

    def text(self, s):
        return s.replace("C-V-", f"C-{self.area}-")

    def data(self, b):
        return b.replace(b"C-V-", f"C-{self.area}-".encode())


def r_map_doc():
    return {
        "claims": {"C-V-01": {"known_bad": F1, "tests": [TEST_REL], "title": "first"},
                   "C-V-02": {"known_bad": F3, "tests": [TEST_REL], "title": "second"}},
        "hash": MAP_HASH,
        "header": "GENERATED by claims_check.py — do not edit; a wrong map gets a generator fix",
        "id_pattern": "C-V-[0-9]+",
        "report": {"counts": dict(COUNTS), "exit": 0, "findings": copy.deepcopy(FINDINGS), "fixtures_checked": True,
                   "map_hash": MAP_HASH, "ok": True},
        "sources": [{"path": CLAIMS_REL, "sha256": R_FILES[0][2]}],
        "tests": {TEST_REL: ["C-V-01", "C-V-02"]},
    }


def claims_check(root, claims, tests, folder, pattern, map_out, extra=()):
    cmd = [sys.executable, "-I", CLAIMS_CHECK, "--root", root, "--claims", os.path.join(root, claims),
           "--tests", os.path.join(root, tests), "--fixtures", os.path.join(root, folder), "--id-pattern", pattern,
           "--map-out", os.path.join(root, map_out)] + list(extra)
    p = subprocess.run(cmd, cwd=os.path.dirname(root), stdin=subprocess.DEVNULL, capture_output=True, timeout=TIMEOUT)
    assert p.returncode == 0, f"fixture map: claims_check.py exit {p.returncode}: {p.stdout[-800:]!r} {p.stderr[-800:]!r}"


def set_at(doc, at, value):
    *up, last = at
    for k in up:
        doc = doc[k]
    doc[last] = value


def write_map(root, spec, tx):
    if spec is None and tx is IDENT:
        data = (json.dumps(r_map_doc(), indent=2, sort_keys=True) + "\n").encode()
        assert sha_bytes(data) == MAP_SHA256, "fixture transcription: R's map differs from the 0.6 digest"
        put(root, MAP_REL, data)
    elif spec is None or spec["from"] == "claims_check":
        claims_check(root, tx.path(CLAIMS_REL), tx.path("tests"), tx.path(D0), tx.text("C-V-[0-9]+"), tx.path(MAP_REL),
                     (spec or {}).get("extra", []))
    else:
        assert spec["from"] == "R" and tx is IDENT
        doc = r_map_doc()
        if "claims_order" in spec:
            doc["claims"] = {k: doc["claims"][k] for k in spec["claims_order"]}
        for e in spec.get("edits", []):
            if e["op"] == "set":
                set_at(doc, e["at"], e["value"])
            else:
                assert e["op"] == "del", f"descriptor: unknown map edit {e['op']!r}"
                *up, last = e["at"]
                node = doc
                for k in up:
                    node = node[k]
                del node[last]
        put(root, MAP_REL, (json.dumps(doc, indent=2, sort_keys="claims_order" not in spec) + "\n").encode())


def build_base(root, case, tx):
    base, many = case["base"], 0
    if base in ("R", "MANY"):
        for rel, data, digest in R_FILES:
            assert sha_bytes(data) == digest, f"fixture transcription: {rel} differs from the 0.6 table"
            put(root, tx.path(rel), tx.data(data))
        write_map(root, case.get("map"), tx)
        if base == "MANY":
            rng = random.Random(f"{SEED}/{case['name']}/many")
            words = set()
            while len(words) < 12:
                words.add("".join(rng.choice(string.ascii_lowercase) for _ in range(rng.randint(3, 8))))
            order = sorted(words)
            rng.shuffle(order)
            print(f"MANY {case['name']}: HANDOFF_FIXTURES_TEST_SEED={SEED} created in the order {order}")
            for s in order:
                put(root, f"{D0}/C-V-02.{s}.json", (s + "\n").encode())
            many = len(order)
    elif base == "T":
        for rel, data in T_FILES:
            put(root, rel, data)
        claims_check(root, "docs/t-claims.md", "tests", D0, "T-[A-Z]+-[0-9]+", "docs/t-claims-map.json")
    else:
        raise AssertionError(f"descriptor: unknown base {base!r}")
    return many


def descriptor(cid, rows=None, variant_rows=frozenset()):
    with open(os.path.join(DESCRIPTORS, cid + ".json"), encoding="utf-8") as f:
        d = json.load(f)
    assert d.get("claim") == cid, f"{cid}.json names claim {d.get('claim')!r}"
    cases = d["cases"]
    if rows is not None:  # this claim's own descriptor: the rows-listed guard (section 6)
        got = {c["row"] for c in cases}
        assert got == set(rows), f"{cid}: descriptor rows {sorted(got)} differ from the listed rows {rows} (R10)"
        for c in cases:
            assert isinstance(c.get("why"), str) and c["why"].strip(), f"{c['name']}: every case carries a why"
            assert "today" in c, f"{c['name']}: the red-today record is missing"
            assert bool(c.get("variants")) == (c["row"] in variant_rows), f"{c['name']}: variants flag"
    return cases


def own_cases(row):
    got = [c for c in descriptor(CLAIM, ROWS, VARIANT_ROWS) if c["row"] == row]
    assert got, f"no case for row {row}"
    return got


def apply_tree(root, ops, tx):
    chmods = []
    for op in ops:
        kind = op["op"]
        full = os.path.join(root, tx.path(op["path"]))
        assert not chmods or kind == "chmod", "descriptor: chmod ops come last"
        if kind in ("write", "append"):
            os.makedirs(os.path.dirname(full), exist_ok=True)
            with open(full, "wb" if kind == "write" else "ab") as f:
                f.write(tx.data(base64.b64decode(op["b64"])))
        elif kind == "delete":
            if os.path.isdir(full) and not os.path.islink(full):
                shutil.rmtree(full)
            else:
                os.unlink(full)
        elif kind == "mkdir":
            os.makedirs(full)
        elif kind == "fifo":
            os.mkfifo(full)
        elif kind == "symlink":
            os.symlink(op["target"], full)
        elif kind == "rename":
            os.rename(full, os.path.join(root, tx.path(op["to"])))
        elif kind == "chmod":
            chmods.append((full, int(op["mode"], 8)))
        else:
            raise AssertionError(f"descriptor: unknown tree op {kind!r}")
    return chmods


def chmod_all(chmods):
    if chmods:
        assert os.geteuid() != 0, "rows that chmod never run as root: a root run fails the row (0.7)"
    saved = []
    for full, mode in chmods:
        saved.append((full, stat.S_IMODE(os.lstat(full).st_mode), mode))
        os.chmod(full, mode)
    return saved


def restore(saved):
    """Put the modes back; first record any mode the run itself changed (a write that chmods a fixture)."""
    moved = [full for full, _, mode in saved if stat.S_IMODE(os.lstat(full).st_mode) != mode]
    for full, old, _ in reversed(saved):
        os.chmod(full, old)
    return moved


def snapshot(top, skip=frozenset()):
    """Every relative path under top with its type and mode; a regular file's sha256; a link's target; a folder or
    FIFO by type alone (never opened). Taken with every mode the row set restored."""
    snap = {}
    for dirpath, dirnames, filenames in os.walk(top):
        dirnames[:] = sorted(d for d in dirnames if d not in skip)
        for n in sorted(dirnames + filenames):
            full = os.path.join(dirpath, n)
            st = os.lstat(full)
            entry = (stat.S_IFMT(st.st_mode), stat.S_IMODE(st.st_mode))
            if stat.S_ISREG(st.st_mode):
                with open(full, "rb") as f:
                    entry += (sha_bytes(f.read()),)
            elif stat.S_ISLNK(st.st_mode):
                entry += (os.readlink(full),)
            snap[os.path.relpath(full, top)] = entry
    return snap


def snap_diff(a, b):
    return sorted(k for k in set(a) | set(b) if a.get(k) != b.get(k))


def a_argv(tx, base):
    claims, test, mp, slug = (("docs/t-claims.md", "tests/test_t.py", "docs/t-claims-map.json", "t") if base == "T"
                              else (CLAIMS_REL, TEST_REL, MAP_REL, "x"))
    t = tx.path(test)
    return [("--root", "."), ("--slug", slug), ("--claims-path", tx.path(claims)), ("--claims-commit", "abc123"),
            ("--test-command", "python3 -m pytest -q " + t), ("--test-file", t), ("--test-id", t + "::test_one"),
            ("--test-id", t + "::test_two"), ("--failing", t + "::test_one"), ("--authored-by", AUTHORED),
            ("--claims-map", tx.path(mp)), ("--expect-count", "2"), ("--out", "out.json")]


def fill(item, tx, root):
    if isinstance(item, dict):
        assert set(item) == {"$path"}, f"descriptor: argv item {item!r}"
        return tx.path(item["$path"])
    return item.replace("{ROOT}", root)


def build_argv(case, tx, root, extra=()):
    drop, sets = set(case.get("argv_drop") or []), case.get("argv_set") or {}
    out = []
    for flag, value in a_argv(tx, case["base"]):
        if flag not in drop:
            out += [flag, fill(sets[flag], tx, root) if flag in sets else value]
    return out + [fill(x, tx, root) for x in list(case.get("argv_extra") or []) + list(extra)]


def run_script(script, argv, cwd, root):
    env = dict(os.environ, GIT_CEILING_DIRECTORIES=os.path.dirname(os.path.abspath(root)))
    p = subprocess.run([sys.executable, "-I", script] + [str(a) for a in argv], cwd=cwd, env=env,
                       stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=TIMEOUT)
    return p.returncode, p.stdout, p.stderr


def k0(locked, checked=1):
    return (json.dumps({"ok": True, "edited": [], "missing": [], "checked": checked, "claims_map": "ok",
                        "fixtures": "ok", "fixtures_locked": locked, "added": []}) + "\n").encode()


def write_v2(case, tmp_path_factory, variant=False, label="", part="(a)"):
    """The writer with --fixtures over the case's base on a fresh root (no check has run there); returns the root."""
    tx = Variant(case["name"] + "-variant") if variant else IDENT
    root = str(tmp_path_factory.mktemp(case["name"] + ("-variant" if variant else "") + label))
    many = build_base(root, case, tx)
    argv = build_argv(case, tx, root, ["--fixtures", {"$path": D0}])
    code, out, err = run_script(WRITE, argv, root, root)
    assert code == 0 and out == b"out.json\n" and os.path.isfile(os.path.join(root, "out.json")), (
        f"{part} write: exit {code}, stdout {out!r}, stderr {err[-600:]!r}")
    assert many in (0, 12)
    return root, tx


def write_then_check(case, tmp_path_factory, variant=False, label=""):
    """(a): the writer with --fixtures over the case's base, then the checker over the same tree; returns the root."""
    root, tx = write_v2(case, tmp_path_factory, variant, label)
    want = k0(case["expect_locked"])
    code, out, err = run_script(CHECK, ["out.json", "--root", "."], root, root)
    assert (code, out) == (case["expect_exit"], want), (
        f"(a) check: exit {code}, stdout {out!r}, want {want!r}; stderr {err[-400:]!r}")
    return root, tx


@pytest.mark.parametrize("row,variant", [pytest.param("10a_r", False, id="10a_r"),
                                         pytest.param("10a_r", True, id="10a_r-variant"),
                                         pytest.param("10a_many", False, id="10a_many"),
                                         pytest.param("10a_t", False, id="10a_t")])
def test_C_HFX_10_a_write_then_check_reads_K0(row, variant, tmp_path_factory):
    """@claim C-HFX-10 · (a) write_handoff --fixtures over R, MANY, T and a variant, then check_handoff over the same
    tree: exactly K0 (fixtures_locked 3, 15, 2), exit 0."""
    (case,) = own_cases(row)
    write_then_check(case, tmp_path_factory, variant)


def narrow(listing, ids, folder):
    return sorted(posixpath.normpath(folder + "/" + n) for n in listing
                  if any(n == i + ".json" or n.startswith(i + ".") for i in ids))


def test_C_HFX_10_b_live_write_then_check_reads_the_05i_line(tmp_path):
    """@claim C-HFX-10 · (b) (B_o) a v2 handoff written for the claims-check-spec map over the live repository
    (--out in a temp folder) and checked there prints the 05i line, exit 0: no other family's file counts."""
    (case,) = own_cases("10b")
    live = case["live"]
    with open(os.path.join(REPO, live["map"]), "rb") as f:
        m = json.loads(f.read())
    assert m["report"]["ok"] is True, f"precondition: {live['map']} reports findings"
    n = len(narrow(os.listdir(os.path.join(REPO, LIVE_DIR)), sorted(m["claims"]), LIVE_DIR))
    out = str(tmp_path / "live-handoff.json")
    argv = ["--root", REPO, "--slug", "live", "--claims-path", live["claims_path"], "--claims-commit", "abc123",
            "--test-command", "python3 -m pytest -q"]
    for t in live["test_files"]:
        argv += ["--test-file", t]
    argv += ["--test-id", live["test_files"][0] + "::test_live", "--authored-by", AUTHORED, "--claims-map", live["map"],
             "--fixtures", LIVE_DIR, "--out", out]
    code, so, se = run_script(WRITE, argv, REPO, REPO)
    assert code == 0 and os.path.isfile(out), f"write: exit {code}, stdout {so!r}, stderr {se[-600:]!r}"
    code, so, se = run_script(CHECK, [out, "--root", "."], REPO, REPO)
    assert (code, so) == (case["expect_exit"], k0(n, checked=2)), f"check: exit {code}, stdout {so!r}, want {k0(n, 2)!r}"


@pytest.mark.parametrize("name", ["10c_r", "10c_edited", "10c_odd", "10c_compact"])
def test_C_HFX_10_c_check_twice_same_stdout_tree_and_handoff(name, tmp_path_factory):
    """@claim C-HFX-10 · (c) on a tree no check has touched: the writer's v2 handoff (10c_compact: the same document
    laid out another way, sorted keys, compact, no final newline), then the tree changes the row names, then
    check_handoff run twice prints the same bytes, and the tree's snapshot (paths, types, modes, regular files'
    bytes) and the handoff's bytes stay as they were before the first check: no re-hash into the handoff, no
    rewrite of it in any layout, no cache, lock or log under the root. Paired with (a) on a fresh R tree in the
    same test."""
    (case,) = [c for c in own_cases("10c") if c["name"] == name]
    root, tx = write_v2(case, tmp_path_factory, part="(c)")
    assert not apply_tree(root, case["tree"], tx)
    if case.get("reformat"):  # the file came from another tool: the same document, not write_handoff's bytes
        assert case["reformat"] == "compact", f"descriptor: unknown reformat {case['reformat']!r}"
        with open(os.path.join(root, "out.json"), "rb") as f:
            doc = json.loads(f.read())
        with open(os.path.join(root, "out.json"), "wb") as f:
            f.write(json.dumps(doc, sort_keys=True, separators=(",", ":")).encode())
    with open(os.path.join(root, "out.json"), "rb") as f:
        handoff = f.read()
    block = json.loads(handoff).get("fixtures")
    n_locked = len(block["files"]) if isinstance(block, dict) and isinstance(block.get("files"), list) else None
    assert n_locked == case["expect_locked"], f"(c) the writer locked {n_locked} files, want {case['expect_locked']}"
    before = snapshot(root)
    first = run_script(CHECK, ["out.json", "--root", "."], root, root)
    second = run_script(CHECK, ["out.json", "--root", "."], root, root)
    after = snapshot(root)
    assert first[:2] == second[:2], f"two checks differ: {first[:2]!r} then {second[:2]!r}"
    assert before == after, f"the check changed the tree: {snap_diff(before, after)}"
    with open(os.path.join(root, "out.json"), "rb") as f:
        assert f.read() == handoff, "the check rewrote the handoff"
    write_then_check(own_cases("10a_r")[0], tmp_path_factory, label="-paired")  # (a) on R, in this test


@pytest.mark.parametrize("name", ["10d_r", "10d_many", "10d_crlf"])
def test_C_HFX_10_d_write_twice_same_bytes_tree_unchanged(name, tmp_path_factory):
    """@claim C-HFX-10 · (d) write_handoff twice with the same arguments writes the same bytes and leaves every other
    path under the root (bytes and modes) as it was; paired with (a) on the same tree afterwards."""
    (case,) = [c for c in own_cases("10d") if c["name"] == name]
    root = str(tmp_path_factory.mktemp(name))
    many = build_base(root, case, IDENT)
    assert not apply_tree(root, case["tree"], IDENT)
    before = snapshot(root)
    argv = build_argv(case, IDENT, root, ["--fixtures", D0])
    runs = []
    for _ in range(2):
        code, out, err = run_script(WRITE, argv, root, root)
        data = None
        if os.path.isfile(os.path.join(root, "out.json")):
            with open(os.path.join(root, "out.json"), "rb") as f:
                data = f.read()
        runs.append((code, out, data))
    assert runs[0][0] == 0 and runs[0][2] is not None and runs[0] == runs[1], (
        f"two writes failed or differ: {runs[0][:2]!r} / {runs[1][:2]!r}; stderr {err[-400:]!r}")
    after = snapshot(root)
    after.pop("out.json", None)
    assert before == after, f"the write changed the tree beyond --out: {snap_diff(before, after)}"
    assert many in (0, 12)
    want = k0(case["expect_locked"])
    code, out, err = run_script(CHECK, ["out.json", "--root", "."], root, root)
    assert (code, out) == (0, want), f"(a) check: exit {code}, stdout {out!r}, want {want!r}"


# ---- (e): every refusal of the writer's and the checker's refusal claims leaves the snapshot unchanged ---------------
def refusal_rows():
    (rule,) = own_cases("10e")
    out = []
    for cid, rows in zip(rule["of"], rule["rows"]):
        for row in rows:
            out.append(pytest.param(cid, row, id="10e-" + row))
    return out


def h_docs(root):
    """H1 and H2 by the 0.6 and 0.3 recipes, checked against the doc's frozen digests."""
    with open(os.path.join(root, MAP_REL), "rb") as f:
        m = json.loads(f.read())
    h1 = {"version": 1, "slug": "x", "claims_path": CLAIMS_REL, "claims_commit_sha": "abc123",
          "test_command": "python3 -m pytest -q " + TEST_REL, "test_files": [{"path": TEST_REL,
                                                                             "sha256": file_sha(root, TEST_REL)}],
          "test_ids": [TEST_REL + "::test_one", TEST_REL + "::test_two"],
          "baseline": {"failing": [TEST_REL + "::test_one"], "passing": [TEST_REL + "::test_two"]},
          "authored_by": {"claims": "m1", "tests": "m2", "review": "m3"}, "tests_worktree_head": None,
          "claims_map": {"path": MAP_REL, "sha256": file_sha(root, MAP_REL), "map_hash": m["hash"],
                         "counts": m["report"]["counts"]}}
    h2 = copy.deepcopy(h1)
    h2["version"] = 2
    h2["fixtures"] = {"dir": D0, "id_pattern": "C-V-[0-9]+", "claim_ids": ["C-V-01", "C-V-02"],
                      "files": [{"path": p, "sha256": file_sha(root, p)} for p in (F1, F2, F3)]}
    for doc, digest in ((h1, H1_SHA256), (h2, H2_SHA256)):
        assert sha_bytes((json.dumps(doc, indent=2) + "\n").encode()) == digest, "oracle: H1/H2 recipe drifted"
    return h1, h2


def hand_edit(doc, edits, root, h2):
    def res(v):
        if isinstance(v, dict):
            if set(v) == {"$path"}:
                return v["$path"]
            if set(v) == {"$sha"}:
                return file_sha(root, v["$sha"])
            return {k: res(x) for k, x in v.items()}
        return [res(x) for x in v] if isinstance(v, list) else v

    for e in edits:
        *up, last = e["at"]
        node = doc
        for k in up:
            node = node[k]
        op = e["op"]
        if op == "set":
            node[last] = res(e["value"])
        elif op == "del":
            del node[last]
        elif op == "append":
            node[last].append(res(e["value"]))
        elif op == "copy_h2":
            src = h2
            for k in e["at"]:
                src = src[k]
            node[last] = copy.deepcopy(src)
        elif op == "dup":
            node[last].insert(e["index"] + 1, copy.deepcopy(node[last][e["index"]]))
        elif op == "trim":
            node[last] = node[last][:-1]
        elif op == "upper":
            node[last] = node[last].upper()
        elif op == "suffix":
            node[last] = node[last] + e["value"]
        else:
            raise AssertionError(f"descriptor: unknown handoff edit {op!r}")


def write_refusal(case, tmp_path_factory):
    """One writer refusal: snapshot, run, assert the exact refusal, snapshot again."""
    if case["base"] == "live":
        live = case["live"]
        out_dir = str(tmp_path_factory.mktemp(case["name"] + "-out"))
        argv = ["--root", REPO, "--slug", "live", "--claims-path", live["claims_path"], "--claims-commit", "abc123",
                "--test-command", "python3 -m pytest -q"]
        for t in live["test_files"]:
            argv += ["--test-file", t]
        argv += ["--test-id", live["test_files"][0] + "::test_live", "--authored-by", AUTHORED, "--claims-map",
                 live["map"], "--fixtures", live["fixtures"], "--out", os.path.join(out_dir, "h.json")]
        before = (snapshot(PLUGIN, CACHES), snapshot(out_dir))
        code, out, err = run_script(WRITE, argv, REPO, REPO)
        after = (snapshot(PLUGIN, CACHES), snapshot(out_dir))
        moved = []
    else:
        root = str(tmp_path_factory.mktemp(case["name"]))
        build_base(root, case, IDENT)
        chmods = apply_tree(root, case["tree"], IDENT)
        argv = build_argv(case, IDENT, root)
        if case.get("sentinel"):
            put(root, "out.json", b"OLD\n")
        before = (snapshot(root), None)
        saved = chmod_all(chmods)
        try:
            code, out, err = run_script(WRITE, argv, root, root)
        finally:
            moved = restore(saved)
        after = (snapshot(root), None)
    msgs = []
    text = err.decode("utf-8", "replace")
    want_ok = (text.endswith("\n") and text.splitlines()[-1:] == [case["expect_stderr_last"]]
               if case.get("expect_stderr_last") is not None else text == case["expect_stderr"])
    if code != 2 or out != b"" or not want_ok:
        msgs.append(f"not the refusal: exit {code}, stdout {out[-200:]!r}, stderr {text[-300:]!r}")
    if before != after or moved:
        msgs.append(f"the refusal changed the tree: {snap_diff(before[0], after[0])} {moved}")
    return msgs


def check_refusal(case, tmp_path_factory, extra_tree=()):
    root = str(tmp_path_factory.mktemp(case["name"]))
    build_base(root, {"base": "R", "name": case["name"]}, IDENT)
    h1, h2 = h_docs(root)
    spec = case["handoff"]
    doc = copy.deepcopy({"H1": h1, "H2": h2}[spec["from"]])
    hand_edit(doc, spec.get("edits", []), root, h2)
    put(root, "out.json", (json.dumps(doc, indent=2) + "\n").encode())
    assert not apply_tree(root, list(case["tree"]) + list(extra_tree), IDENT)
    before = snapshot(root)
    code, out, err = run_script(CHECK, ["out.json", "--root", "."], root, root)
    after = snapshot(root)
    msgs = []
    want = (json.dumps(case["expect_stdout"]) + "\n").encode()
    if (code, out) != (2, want):
        msgs.append(f"not the refusal: exit {code}, stdout {out!r}, want {want!r}")
    if before != after:
        msgs.append(f"the refusal changed the tree: {snap_diff(before, after)}")
    return msgs


@pytest.mark.parametrize("cid,row", refusal_rows())
def test_C_HFX_10_e_every_refusal_leaves_the_tree_unchanged(cid, row, tmp_path_factory):
    """@claim C-HFX-10 · (e) each refusal row of the writer's and the checker's refusal claims, run as that row says,
    refuses exactly as it says (exit 2 and its text) and leaves the snapshot (paths, types, modes, bytes; for the
    live writer row the plugin folder and the out folder) unchanged; paired with (a) on R."""
    (rule,) = own_cases("10e")
    assert rule["of"] == ["C-HFX-03", "C-HFX-06"] and len(rule["rows"]) == 2, "descriptor: the claims (e) covers"
    for c_id, listed in zip(rule["of"], rule["rows"]):  # no refusal row goes unlisted, none runs unnamed (R10)
        have = list(dict.fromkeys(c["row"] for c in descriptor(c_id)))
        assert listed == have, f"{c_id}: 10e lists rows {listed}; its descriptor holds {have} (R10)"
    cases = [c for c in descriptor(cid) if c["row"] == row]
    assert cases, f"{cid}: no case for row {row}"
    bad = []
    for case in cases:
        if "of" in case:  # 06f: its rows again on a tree where f1, f2 and f3 got edited
            for r in case["of"]:
                for c in [x for x in descriptor(cid) if x["row"] == r]:
                    bad += [f"{case['name']} over {c['name']}: {m}" for m in check_refusal(c, tmp_path_factory,
                                                                                          case["tree"])]
        elif case.get("handoff") is not None:
            bad += [f"{case['name']}: {m}" for m in check_refusal(case, tmp_path_factory)]
        else:
            bad += [f"{case['name']}: {m}" for m in write_refusal(case, tmp_path_factory)]
    try:  # paired with (a) on R, as the claim's Today line says ((c)-(e) pair with (a) in one test)
        write_then_check(own_cases("10a_r")[0], tmp_path_factory, label="-paired")
    except AssertionError as e:
        bad.append(f"paired (a): {e}")
    assert not bad, "\n".join(bad)
