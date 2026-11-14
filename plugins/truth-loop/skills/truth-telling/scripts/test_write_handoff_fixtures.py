"""write_handoff.py --fixtures and the truth-loop handoff stage: tests for C-HFX-01, C-HFX-02, C-HFX-03, C-HFX-08 and
C-HFX-11 of docs/specs/handoff-fixtures-claims.md (sections 0.1-0.3, 0.5 F0-F8, 0.6, 0.7 and the rows of section 1).

Every run is A_R (0.6: today's command form, cwd = the root, GIT_CEILING_DIRECTORIES = the root's parent so
tests_worktree_head reads null) changed as the row says, in a fresh temp folder, as a separate
`python3 -I write_handoff.py ...` subprocess with a 120 s timeout (a hang, such as a FIFO opened, reads red, never a
retry). Root R's map is the literal text claims_check.py writes for it (checked against the doc's digest 0a8a3e6a...);
T, the variants and the --no-fixtures map come from claims_check.py beside this file, as 0.6 says.

Oracles (R17): the lock lists are the doc's literal lists (01a-01g), the names the test wrote (MANY) or the narrow
reading of 0.2 made at run time (live rows); file digests are the doc's frozen H1 (679579da...) and H2 (118b992d...)
on R, else the 0.3 recipe over the bytes the test wrote, hashed before the run; refusal texts are the doc's F0-F8
and today's texts, compared whole (0.7: a missing script and today's argparse both exit 2 with an empty stdout, so a
refusal row never passes on the exit code alone). Nothing expected ever comes from the script's own output, except
(C-HFX-02 a) the v1 file the same build writes for the same arguments, as the claim defines it.

Cases come from fixtures/known-bad/C-HFX-01.json, -02, -03, -08 and -11 (one descriptor per claim, section 6); ROWS
below names their rows (rows-listed guard, R10). Variant rows draw from HANDOFF_FIXTURES_TEST_SEED (random when
unset, printed with the values drawn): fixtures/known-bad -> <a>/<b>, area V -> random capitals, the tree under
plugins/<c>/ with root = the outer folder. Live rows (B_o) read the repository that holds plugins/truth-loop (or the
plugin folder, 01i) and write only to a temp folder.

Red today by design (0.8): today's parser rejects --fixtures (exit 2, usage text, no file), so every lock, shape and
refusal row reads red; the kept halves of C-HFX-08 (today's bytes without the flag, today's refusals, the old test
file) hold today and pair with (b), the same command plus --fixtures, in each test; the workflow's handoff stage
writes version 1 today and handoffCfg has no fixtures property, so every C-HFX-11 row reads red.
"""
import base64
import copy
import hashlib
import json
import os
import posixpath
import random
import re
import shlex
import shutil
import stat
import string
import subprocess
import sys

import pytest

HERE = os.path.dirname(os.path.abspath(__file__))
PLUGIN = os.path.normpath(os.path.join(HERE, "..", "..", ".."))
REPO = os.path.dirname(os.path.dirname(PLUGIN))
WRITE = os.path.join(HERE, "write_handoff.py")
CLAIMS_CHECK = os.path.join(HERE, "claims_check.py")
WORKFLOW = os.path.join(HERE, "truth-loop.workflow.js")
DESCRIPTORS = os.path.join(PLUGIN, "fixtures", "known-bad")
TIMEOUT = 120  # seconds per run; a hang reads red, never a retry (R13)
_SEED_TEXT = os.environ.get("HANDOFF_FIXTURES_TEST_SEED", "").strip()
SEED = int(_SEED_TEXT) if _SEED_TEXT else random.SystemRandom().randrange(1, 2 ** 31)

ROWS = {  # each descriptor's rows (section 6, rows-listed guard)
    "C-HFX-01": "01a 01b 01c 01d 01e 01f 01g 01h 01i 01j 01k".split(),
    "C-HFX-02": "02a 02b 02c 02d 02e 02f 02g 02h".split(),
    "C-HFX-03": "03a 03b 03c 03d 03e 03f 03g 03h 03i 03j 03k 03l".split(),
    "C-HFX-08": "08a 08c 08d 08e".split(),
    "C-HFX-11": "11a 11b 11c 11d".split(),
}
VARIANT_ROWS = {"01a", "01b", "02a", "02f", "08a", "11c"}  # `variants: true` (section 1; 02f and 11c name the variant)
VARIANT_ONLY = {"02f", "11c"}
COMMITTED = ("claims-check", "claims-check-spec", "dashboard-match", "gate-phase", "pipeline-config", "spec-check")
LIVE_DIR = "plugins/truth-loop/fixtures/known-bad"
AUTHORED = '{"claims":"m1","tests":"m2","review":"m3"}'

# ---- 0.6: roots R and T (each file's exact bytes; R's with the doc's sha256), R's map, the frozen digests ---------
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


def read(root, rel):
    with open(os.path.join(root, rel), "rb") as f:
        return f.read()


def put(root, rel, data):
    full = os.path.join(root, rel)
    os.makedirs(os.path.dirname(full), exist_ok=True)
    with open(full, "wb") as f:
        f.write(data)


class Ident:
    """The base tree: every name as section 0.6 writes it."""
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
        self.label = label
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
    """R's claims map exactly as claims_check.py writes it for R (0.6); dumped with indent 2 and sorted keys."""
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


def resolve(value, tx):
    if isinstance(value, dict):
        if set(value) == {"$path"}:
            return tx.path(value["$path"])
        if set(value) == {"$text"}:
            return tx.text(value["$text"])
        return {k: resolve(v, tx) for k, v in value.items()}
    if isinstance(value, list):
        return [resolve(v, tx) for v in value]
    return value


def edit_doc(doc, edits):
    for e in edits:
        *up, last = e["at"]
        node = doc
        for k in up:
            node = node[k]
        if e["op"] == "set":
            node[last] = e["value"]
        elif e["op"] == "del":
            del node[last]
        else:
            raise AssertionError(f"descriptor: unknown map edit {e['op']!r}")


def claims_check(root, claims, tests, folder, pattern, map_out, extra=()):
    """The fixture map from claims_check.py beside this file, run from outside the root (0.6)."""
    cmd = [sys.executable, "-I", CLAIMS_CHECK, "--root", root, "--claims", os.path.join(root, claims),
           "--tests", os.path.join(root, tests), "--fixtures", os.path.join(root, folder), "--id-pattern", pattern,
           "--map-out", os.path.join(root, map_out)] + list(extra)
    p = subprocess.run(cmd, cwd=os.path.dirname(root), stdin=subprocess.DEVNULL, capture_output=True, timeout=TIMEOUT)
    assert p.returncode == 0, f"fixture map: claims_check.py exit {p.returncode}: {p.stdout[-800:]!r} {p.stderr[-800:]!r}"


def write_map(root, spec, tx):
    if spec is None and tx is IDENT:
        data = (json.dumps(r_map_doc(), indent=2, sort_keys=True) + "\n").encode()
        assert sha_bytes(data) == MAP_SHA256, "fixture transcription: R's map differs from the 0.6 digest"
        put(root, MAP_REL, data)
    elif spec is None or spec["from"] == "claims_check":  # a variant, or a map claims_check writes with extra flags
        claims_check(root, tx.path(CLAIMS_REL), tx.path("tests"), tx.path(D0), tx.text("C-V-[0-9]+"), tx.path(MAP_REL),
                     (spec or {}).get("extra", []))
    else:  # a literal R map with the row's changes
        assert spec["from"] == "R" and tx is IDENT
        doc = r_map_doc()
        if "claims_order" in spec:
            doc["claims"] = {k: doc["claims"][k] for k in spec["claims_order"]}
        edit_doc(doc, spec.get("edits", []))
        put(root, MAP_REL, (json.dumps(doc, indent=2, sort_keys="claims_order" not in spec) + "\n").encode())


def add_many(root, label):
    """MANY (0.6): 12 files C-V-02.<s>.json, s distinct random lower-case, bytes s + newline, created shuffled."""
    rng = random.Random(f"{SEED}/{label}/many")
    words = set()
    while len(words) < 12:
        words.add("".join(rng.choice(string.ascii_lowercase) for _ in range(rng.randint(3, 8))))
    order = sorted(words)
    rng.shuffle(order)
    print(f"MANY {label}: HANDOFF_FIXTURES_TEST_SEED={SEED} created in the order {order}")
    paths = []
    for s in order:
        rel = f"{D0}/C-V-02.{s}.json"
        put(root, rel, (s + "\n").encode())
        paths.append(rel)
    return paths


def build_base(root, case, tx):
    base, many = case["base"], []
    if base in ("R", "MANY"):
        for rel, data, digest in R_FILES:
            assert sha_bytes(data) == digest, f"fixture transcription: {rel} differs from the 0.6 table"
            put(root, tx.path(rel), tx.data(data))
        write_map(root, case.get("map"), tx)
        if base == "MANY":
            assert tx is IDENT
            many = add_many(root, case["name"])
    elif base == "T":
        assert tx is IDENT
        for rel, data in T_FILES:
            put(root, rel, data)
        claims_check(root, "docs/t-claims.md", "tests", D0, "T-[A-Z]+-[0-9]+", "docs/t-claims-map.json")
    else:
        raise AssertionError(f"descriptor: unknown base {base!r}")
    return many


# ---- descriptors and the rows-listed guard (section 6) -------------------------------------------------------------
def descriptor(cid):
    with open(os.path.join(DESCRIPTORS, cid + ".json"), encoding="utf-8") as f:
        d = json.load(f)
    assert d.get("claim") == cid, f"{cid}.json names claim {d.get('claim')!r}"
    cases = d["cases"]
    rows = {c["row"] for c in cases}
    assert rows == set(ROWS[cid]), (f"{cid}: descriptor rows {sorted(rows)} differ from the listed rows {ROWS[cid]} "
                                    "(a row missing on either side reads red, R10)")
    names = [c["name"] for c in cases]
    assert len(names) == len(set(names)), f"{cid}: duplicate case names"
    for c in cases:
        assert isinstance(c.get("why"), str) and c["why"].strip(), f"{c['name']}: every case carries a why"
        assert re.fullmatch(r"[0-9a-z][0-9a-z_.-]*", c["name"]), f"{c['name']}: case names stay plain"
        assert "today" in c, f"{c['name']}: the red-today record is missing"
        assert bool(c.get("variants")) == (c["row"] in VARIANT_ROWS), (
            f"{c['name']}: `variants` must read {c['row'] in VARIANT_ROWS} for row {c['row']}")
    return cases


def row_cases(cid, row):
    got = [c for c in descriptor(cid) if c["row"] == row]
    assert got, f"{cid}: no case for row {row}"
    return got


def case_named(cid, name):
    got = [c for c in descriptor(cid) if c["name"] == name]
    assert len(got) == 1, f"{cid}: no single case named {name}"
    return got[0]


def params(cid, rows=None):
    out = []
    for row in rows or ROWS[cid]:
        if row not in VARIANT_ONLY:
            out.append(pytest.param(row, False, id=row))
        if row in VARIANT_ROWS:
            out.append(pytest.param(row, True, id=row + "-variant"))
    return out


# ---- tree changes, modes, argv and runs ----------------------------------------------------------------------------
def apply_tree(root, ops, tx):
    """Apply the ordered tree ops; chmod ops come last and get returned, applied later by chmod_all."""
    chmods = []
    for op in ops:
        kind = op["op"]
        full = os.path.join(root, tx.path(op["path"]))
        assert not chmods or kind == "chmod", "descriptor: chmod ops come last"
        if kind in ("write", "append"):
            os.makedirs(os.path.dirname(full), exist_ok=True)
            with open(full, "wb" if kind == "write" else "ab") as f:
                f.write(tx.data(base64.b64decode(op["b64"])) * op.get("times", 1))  # `times`: a big file from a small block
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
        saved.append((full, stat.S_IMODE(os.lstat(full).st_mode)))
        os.chmod(full, mode)
    return saved


def restore(saved):
    for full, mode in reversed(saved):
        os.chmod(full, mode)


def names(top):
    """Every path under top with its file type (lstat; nothing opened)."""
    out = []
    for dirpath, dirnames, filenames in os.walk(top):
        for n in sorted(dirnames + filenames):
            full = os.path.join(dirpath, n)
            out.append((os.path.relpath(full, top), stat.S_IFMT(os.lstat(full).st_mode)))
    return sorted(out)


def hashes(top):
    """sha256 of every path under top that reads as a regular file (links followed, as 0.1 reads a path), read by the
    test before the run (the oracle for 0.3's sha256)."""
    out = {}
    for dirpath, _, filenames in os.walk(top):
        for n in filenames:
            full = os.path.join(dirpath, n)
            if os.path.isfile(full):
                with open(full, "rb") as f:
                    out[os.path.relpath(full, top)] = sha_bytes(f.read())
    return out


def a_argv(tx, base):
    """A_R (0.6) as (flag, value) pairs; for T the same form over T's names."""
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


def without_fixtures(argv):
    out, skip = [], False
    for a in argv:
        if skip:
            skip = False
        elif a == "--fixtures":
            skip = True
        else:
            out.append(a)
    return out


def last_value(argv, flag):
    return [argv[i + 1] for i, a in enumerate(argv[:-1]) if a == flag][-1]


def run_write_cmd(argv, cwd, root):
    env = dict(os.environ, GIT_CEILING_DIRECTORIES=os.path.dirname(os.path.abspath(root)))
    p = subprocess.run([sys.executable, "-I", WRITE] + argv, cwd=cwd, env=env, stdin=subprocess.DEVNULL,
                       stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=TIMEOUT)
    return p.returncode, p.stdout, p.stderr


class Run:
    pass


def run_write(case, tmpf, variant=False, strip_flag=False, extra=(), tag=""):
    """One run of the case in a fresh folder: build, change the tree, run, restore modes, read back."""
    label = case["name"] + ("-variant" if variant else "")
    r = Run()
    r.tx = tx = Variant(label) if variant else IDENT
    r.root = root = str(tmpf.mktemp(label + tag))
    r.many = build_base(root, case, tx)
    chmods = apply_tree(root, case["tree"], tx)
    cwd = root
    if case.get("cwd"):
        cwd = str(tmpf.mktemp(label + tag + "-cwd"))
        assert not apply_tree(cwd, case["cwd"]["tree"], IDENT)
    argv = build_argv(case, tx, root, extra)
    if strip_flag:
        argv = without_fixtures(argv)
    r.argv, r.out_arg = argv, last_value(argv, "--out")
    r.out_path = r.out_arg if os.path.isabs(r.out_arg) else os.path.join(cwd, r.out_arg)
    if case.get("sentinel"):
        with open(r.out_path, "wb") as f:
            f.write(b"OLD\n")
    r.pre = hashes(root)
    out_dir = os.path.dirname(r.out_path)
    r.before = (names(root), names(out_dir))
    saved = chmod_all(chmods)
    try:
        r.code, r.stdout, r.stderr = run_write_cmd(argv, cwd, root)
    finally:
        restore(saved)
    r.after = (names(root), names(out_dir))
    r.file = None
    if os.path.isfile(r.out_path):
        with open(r.out_path, "rb") as f:
            r.file = f.read()
    return r


def written_block(r):
    """The written file's fixtures block, or None when no file or no block came out."""
    try:
        block = json.loads(r.file)["fixtures"]
        return block if isinstance(block, dict) else None
    except (TypeError, ValueError, KeyError):
        return None


def locked(r):
    """The fixtures.files paths of the written file, or None when no v2 file came out."""
    try:
        return [e["path"] for e in written_block(r)["files"]]
    except (TypeError, KeyError):
        return None


def want_paths(case, r):
    spec = case["expect_paths"]
    out = []
    for p in spec:
        out += r.many if p == "{MANY}" else [r.tx.path(p)]
    return sorted(out) if "{MANY}" in spec else out


def show(r):
    return f"exit {r.code}, stdout {r.stdout[-300:]!r}, stderr {r.stderr[-400:]!r}"


def h1_recipe(r, with_map=True):
    """The 0.6 H1 doc over the run's names and the bytes the test wrote (hashed before the run)."""
    tx = r.tx
    t, mp = tx.path(TEST_REL), tx.path(MAP_REL)
    m = json.loads(read(r.root, mp))
    return {"version": 1, "slug": "x", "claims_path": tx.path(CLAIMS_REL), "claims_commit_sha": "abc123",
            "test_command": "python3 -m pytest -q " + t, "test_files": [{"path": t, "sha256": r.pre[t]}],
            "test_ids": [t + "::test_one", t + "::test_two"],
            "baseline": {"failing": [t + "::test_one"], "passing": [t + "::test_two"]},
            "authored_by": {"claims": "m1", "tests": "m2", "review": "m3"}, "tests_worktree_head": None,
            "claims_map": ({"path": mp, "sha256": r.pre[mp], "map_hash": m["hash"], "counts": m["report"]["counts"]}
                           if with_map else None)}


def r_block(r):
    tx = r.tx
    return {"dir": tx.path(D0), "id_pattern": tx.text("C-V-[0-9]+"), "claim_ids": [tx.text("C-V-01"), tx.text("C-V-02")],
            "files": [{"path": tx.path(p), "sha256": r.pre[tx.path(p)]} for p in (F1, F2, F3)]}


def dump_doc(doc):
    return (json.dumps(doc, indent=2) + "\n").encode()


def narrow(listing, ids, folder):
    """The narrow reading of 0.2 for live rows: n == id + ".json" or n starts with id + "."."""
    return sorted(posixpath.normpath(folder + "/" + n) for n in listing
                  if any(n == i + ".json" or n.startswith(i + ".") for i in ids))


# ---- C-HFX-01 ------------------------------------------------------------------------------------------------------
@pytest.mark.parametrize("row,variant", params("C-HFX-01", rows=[r for r in ROWS["C-HFX-01"] if r not in ("01h", "01i")]))
def test_C_HFX_01_v2_locks_every_file_its_own_ids_own_and_nothing_else(row, variant, tmp_path_factory):
    """@claim C-HFX-01 · with --fixtures D, [e.path for e in fixtures.files] equals L of 0.2 (same members, same
    order): every top-level entry assigned to the map's own ids (both files of C-V-01 though the map names one),
    never a later id, a near miss, another family, a hidden name, a non-fixture or a nested file; the map's own
    pattern decides (T); D reads against --root in normal form, never against cwd; L reads the folder, never the
    map's known_bad strings (01j: not in normal form, 01k: null)."""
    bad = []
    for case in row_cases("C-HFX-01", row):
        r = run_write(case, tmp_path_factory, variant)
        want = want_paths(case, r)
        if r.code != case["expect_exit"] or locked(r) != want:
            bad.append(f"{case['name']}: locked {locked(r)}, want {want}; {show(r)}")
    assert not bad, "\n".join(bad)


def live_args(case):
    """The live row's root and arguments, from the committed handoff (01h) or the descriptor (01i, 03j)."""
    live = case["live"]
    if "handoff" in live:
        with open(os.path.join(PLUGIN, live["handoff"]), "rb") as f:
            h = json.loads(f.read())
        return (REPO, [e["path"] for e in h["test_files"]], h["test_ids"][0], h["claims_map"]["path"],
                h["claims_path"], LIVE_DIR)
    root = PLUGIN if live["root"] == "plugin" else REPO
    return root, live["test_files"], live["test_files"][0] + "::test_live", live["map"], live["claims_path"], live["fixtures"]


def run_live(case, tmp_path):
    root, tests, first, mp, claims, folder = live_args(case)
    with open(os.path.join(root, mp), "rb") as f:
        m = json.loads(f.read())
    assert m["report"]["ok"] is True and m["report"]["fixtures_checked"] is True, f"precondition: {mp} reports findings"
    r = Run()
    r.map, r.root, r.folder = m, root, folder
    r.out_path = str(tmp_path / "live-handoff.json")
    argv = ["--root", root, "--slug", "live", "--claims-path", claims, "--claims-commit", "abc123",
            "--test-command", "python3 -m pytest -q"]
    for t in tests:
        argv += ["--test-file", t]
    argv += ["--test-id", first, "--authored-by", AUTHORED, "--claims-map", mp, "--fixtures", folder, "--out", r.out_path]
    before = (hashes(os.path.join(root, folder)), sorted(os.listdir(str(tmp_path))))
    r.code, r.stdout, r.stderr = run_write_cmd(argv, root, root)
    r.listing = os.listdir(os.path.join(root, folder))
    assert hashes(os.path.join(root, folder)) == before[0], "a live row wrote inside the repository's fixtures folder"
    r.out_dir_after = sorted(os.listdir(str(tmp_path)))
    r.out_dir_before = before[1]
    r.file = None
    if os.path.isfile(r.out_path):
        with open(r.out_path, "rb") as f:
            r.file = f.read()
    return r


LIVE_CASES = ["01h_" + s for s in COMMITTED] + ["01i"]


@pytest.mark.parametrize("name", LIVE_CASES)
def test_C_HFX_01_live_lock_set_is_the_narrow_reading_of_the_real_folder(name, tmp_path):
    """@claim C-HFX-01 · 01h, 01i (B_o): each committed handoff's test files and map (root = the repository) and the
    agnostic map (root = the plugin folder) over the real shared folder lock exactly the narrow reading of 0.2 for
    that map's ids, made now, prefixed with the folder; no file of another family."""
    case = case_named("C-HFX-01", name)
    r = run_live(case, tmp_path)
    want = narrow(r.listing, sorted(r.map["claims"]), r.folder)
    assert want, f"precondition: the real folder holds no file for the ids {sorted(r.map['claims'])} (an empty set proves nothing)"
    got = locked(r)
    assert r.code == case["expect_exit"] and got == want, f"locked {got}\nwant {want}\n{show(r)}"
    ids = sorted(r.map["claims"])
    stray = [p for p in got if not any(posixpath.basename(p).startswith(i) for i in ids)]
    assert not stray, f"files of another family locked: {stray}"


# ---- C-HFX-02 ------------------------------------------------------------------------------------------------------
@pytest.mark.parametrize("row,variant", params("C-HFX-02"))
def test_C_HFX_02_v2_file_is_todays_file_plus_version_2_and_the_block(row, variant, tmp_path_factory):
    """@claim C-HFX-02 · the v2 file equals json.dumps(doc2, indent=2) + newline, doc2 = the file the same arguments
    write without --fixtures with version 2 and the 0.3 block appended last (dir in normal form, the map's pattern,
    its ids sorted, files in L order with the sha256 of each file's raw bytes); on R the frozen H2 digest; stdout the
    --out value, exit 0, stderr empty; a variant run records only root-relative plugins/<c>/ paths."""
    bad = []
    for case in row_cases("C-HFX-02", row):
        v1 = run_write(case, tmp_path_factory, variant, strip_flag=True, tag="-v1")
        v2 = run_write(case, tmp_path_factory, variant, tag="-v2")
        name = case["name"] + (" (variant)" if variant else "")
        if v1.code != 0 or v1.file is None:
            bad.append(f"{name}: the same arguments without --fixtures wrote no file: {show(v1)}")
            continue
        if (v2.code, v2.stdout, v2.stderr) != (case["expect_exit"], case["expect_stdout"].encode(),
                                               case["expect_stderr"].encode()):
            bad.append(f"{name}: (d) {show(v2)}")
        doc2 = json.loads(v1.file)
        doc2["version"] = 2
        doc2["fixtures"] = {"dir": resolve(case["expect_block"]["dir"], v2.tx),
                            "id_pattern": resolve(case["expect_block"]["id_pattern"], v2.tx),
                            "claim_ids": resolve(case["expect_block"]["claim_ids"], v2.tx),
                            "files": [{"path": p, "sha256": v2.pre[p]} for p in want_paths(case, v2)]}
        want = dump_doc(doc2)
        if v2.file != want:
            bad.append(f"{name}: (a) the file differs from the recipe\n got  {v2.file!r}\n want {want!r}")
        if case["expect_sha256"] and not variant and (v2.file is None or sha_bytes(v2.file) != case["expect_sha256"]):
            bad.append(f"{name}: (a) sha256 {v2.file and sha_bytes(v2.file)}, want the frozen {case['expect_sha256']}")
        block = written_block(v2)
        for p, digest in (case.get("expect_entry_sha256") or {}).items():
            entry = [e.get("sha256") for e in (block or {}).get("files", []) if e.get("path") == p]
            if v2.pre.get(p) != digest or entry != [digest]:
                bad.append(f"{name}: (b) {p} should record the raw-byte digest {digest}, got {entry}")
        if row == "02f":
            paths = [block["dir"]] + [e["path"] for e in block["files"]] if block else None
            if not paths or not all(p.startswith(f"plugins/{v2.tx.c}/") and not os.path.isabs(p) for p in paths):
                bad.append(f"{name}: the variant file's paths do not all carry plugins/{v2.tx.c}/: {paths}")
    assert not bad, "\n".join(bad)


@pytest.mark.parametrize("slug", COMMITTED)
def test_C_HFX_02_live_every_sha256_is_the_real_files_digest(slug, tmp_path):
    """@claim C-HFX-02 · B_o: on 01h's runs over the real shared folder every recorded sha256 equals this test's own
    hash of the real file's raw bytes."""
    r = run_live(case_named("C-HFX-01", "01h_" + slug), tmp_path)
    assert r.code == 0 and r.file is not None, show(r)
    files = json.loads(r.file).get("fixtures", {}).get("files") or []
    assert files, "no fixtures.files in the written file"
    wrong = [e for e in files if e["sha256"] != file_sha(REPO, e["path"])]
    assert not wrong, f"recorded digests that differ from the real files: {wrong}"


# ---- C-HFX-03 ------------------------------------------------------------------------------------------------------
def refusal_problems(case, r):
    msgs = []
    if r.code != case["expect_exit"] or r.stdout != case["expect_stdout"].encode():
        msgs.append(f"exit {r.code} and stdout {r.stdout[-200:]!r}, want exit {case['expect_exit']} and stdout "
                    f"{case['expect_stdout']!r}")
    text = r.stderr.decode("utf-8", "replace")
    if case.get("expect_stderr_last") is not None:
        if not text.endswith("\n") or text.splitlines()[-1:] != [case["expect_stderr_last"]]:
            msgs.append(f"stderr's last line {text.splitlines()[-1:]!r}, want {case['expect_stderr_last']!r}")
    elif text != case["expect_stderr"]:
        msgs.append(f"stderr {text!r}, want {case['expect_stderr']!r}")
    if case.get("sentinel"):
        if r.file != b"OLD\n":
            msgs.append(f"the existing --out file now holds {r.file!r}, want b'OLD\\n'")
    elif r.file is not None:
        msgs.append("a file sits at the fresh --out name")
    if r.before != r.after:
        gained = sorted(set(r.after[0] + r.after[1]) - set(r.before[0] + r.before[1]))
        msgs.append(f"the tree or the out folder changed: {gained or 'entries removed'}")
    return msgs


@pytest.mark.parametrize("row", [r for r in ROWS["C-HFX-03"] if r != "03j"])
def test_C_HFX_03_refused_lock_exits_2_with_its_text_and_writes_nothing(row, tmp_path_factory):
    """@claim C-HFX-03 · F0-F8 of 0.5: exit 2, empty stdout, stderr exactly the text plus a newline (F0: its last
    line), no file at a fresh --out name, the out folder and the root listed as before; an existing --out file keeps
    its bytes b"OLD\\n" (03k). Odd entries assigned to an own id (mode 000, folder, FIFO, dangling link) are refused,
    never skipped and never opened. Every F5 fault of 0.5 (absent or wrong-typed keys included, 03f) and every bare
    folder form (03c) gets its own row; the ids of F7 and F8 come sorted, never in the map's order (03h, 03i); two
    faults at once read the earlier refusal of 0.5, one row per adjacent pair (03l)."""
    bad = []
    for case in row_cases("C-HFX-03", row):
        r = run_write(case, tmp_path_factory)
        bad += [f"{case['name']}: {m}" for m in refusal_problems(case, r)]
    assert not bad, "\n".join(bad)


def test_C_HFX_03_j_live_map_and_handoff_disagreeing_on_the_root_never_lock(tmp_path):
    """@claim C-HFX-03 · 03j (B_o): the agnostic map records plugin-relative paths; with root = the repository and
    --fixtures plugins/truth-loop/fixtures/known-bad its known_bad path lies outside L: F7, exit 2, no file."""
    (case,) = row_cases("C-HFX-03", "03j")
    r = run_live(case, tmp_path)
    assert (r.code, r.stdout, r.stderr.decode("utf-8", "replace")) == (
        case["expect_exit"], case["expect_stdout"].encode(), case["expect_stderr"]), show(r)
    assert r.file is None and r.out_dir_after == r.out_dir_before, "a file was written"


# ---- C-HFX-08 ------------------------------------------------------------------------------------------------------
def paired_b(tmp_path_factory, variant):
    """(b), paired into every C-HFX-08 test: A_R + --fixtures fixtures/known-bad writes H2's bytes (0.3 on a variant)."""
    case = case_named("C-HFX-08", "08a")
    r = run_write(case, tmp_path_factory, variant, extra=["--fixtures", {"$path": D0}], tag="-b")
    if variant:
        doc = h1_recipe(r)
        doc["version"] = 2
        doc["fixtures"] = r_block(r)
        ok = r.file == dump_doc(doc)
    else:
        ok = r.file is not None and sha_bytes(r.file) == case["paired"]["expect_sha256"]
    assert ok and r.code == 0, f"(b) the same command plus --fixtures: {show(r)}; file {r.file!r}"


@pytest.mark.parametrize("variant", [pytest.param(False, id="08a"), pytest.param(True, id="08a-variant")])
def test_C_HFX_08_a_without_the_flag_writes_todays_bytes(variant, tmp_path_factory):
    """@claim C-HFX-08 · (a) A_R exits 0, prints out.json and a newline, writes nothing to stderr and writes H1's
    bytes (sha256 frozen at t_fix from the reference build; a variant: the H1 recipe over its names and hashes);
    paired with (b)."""
    (case,) = row_cases("C-HFX-08", "08a")
    assert case["expect_sha256"] == H1_SHA256, "descriptor: 08a freezes the digest of H1's bytes (0.6)"
    r = run_write(case, tmp_path_factory, variant)
    want_ok = (r.file == dump_doc(h1_recipe(r))) if variant else (
        r.file is not None and sha_bytes(r.file) == case["expect_sha256"])
    assert (r.code, r.stdout, r.stderr) == (case["expect_exit"], case["expect_stdout"].encode(),
                                            case["expect_stderr"].encode()) and want_ok, (
        f"kept half (a): {show(r)}; file sha256 {r.file and sha_bytes(r.file)}")
    paired_b(tmp_path_factory, variant)


def test_C_HFX_08_c_todays_refusals_keep_text_exit_1_and_no_file(tmp_path_factory):
    """@claim C-HFX-08 · (c) today's six refusals keep their text, exit 1 and "no file", also with
    --fixtures fixtures/known-bad added (today's checks run first)."""
    bad = []
    for case in row_cases("C-HFX-08", "08c"):
        for extra in ((), ("--fixtures", D0)):
            r = run_write(case, tmp_path_factory, extra=list(extra), tag="-f" if extra else "")
            got = (r.code, r.stdout, r.stderr.decode("utf-8", "replace"), r.file)
            if got != (case["expect_exit"], b"", case["expect_stderr"], None):
                bad.append(f"{case['name']}{' + --fixtures' if extra else ''}: {show(r)}")
    assert not bad, "\n".join(bad)


def test_C_HFX_08_d_the_old_write_handoff_tests_still_pass(tmp_path_factory, tmp_path):
    """@claim C-HFX-08 · (d) test_write_handoff.py, byte-identical to the doc's pin, still passes its 5 tests (it
    imports well_formed_id from the script); paired with (b)."""
    (case,) = row_cases("C-HFX-08", "08d")
    for rel, digest in case["files_sha256"].items():
        assert file_sha(PLUGIN, rel) == digest, f"{rel} changed since the doc pinned it"
    old = os.path.join(PLUGIN, "skills/truth-telling/scripts/test_write_handoff.py")
    p = subprocess.run([sys.executable, "-I", "-B", "-m", "pytest", "-q", "-p", "no:cacheprovider", "--basetemp",
                        str(tmp_path / "bt"), old], cwd=str(tmp_path), stdin=subprocess.DEVNULL,
                       capture_output=True, text=True, timeout=TIMEOUT)
    tail = p.stdout.strip().splitlines()[-1] if p.stdout.strip() else ""
    assert p.returncode == 0 and re.search(r"\b5 passed\b", tail) and "failed" not in tail and "error" not in tail, (
        f"kept half (d): test_write_handoff.py exit {p.returncode}\n{p.stdout[-1500:]}\n{p.stderr[-800:]}")
    paired_b(tmp_path_factory, False)


def test_C_HFX_08_e_no_claims_map_writes_version_1_without_a_block(tmp_path_factory):
    """@claim C-HFX-08 · (e) A_R without --claims-map writes version 1, "claims_map": null and no fixtures key: the
    whole file equals the H1 recipe with claims_map null; paired with (b)."""
    (case,) = row_cases("C-HFX-08", "08e")
    r = run_write(case, tmp_path_factory)
    assert (r.code, r.stdout, r.stderr) == (case["expect_exit"], case["expect_stdout"].encode(),
                                            case["expect_stderr"].encode()) and r.file == dump_doc(h1_recipe(r, False)), (
        f"kept half (e): {show(r)}; file {r.file!r}")
    paired_b(tmp_path_factory, False)


# ---- C-HFX-11 ------------------------------------------------------------------------------------------------------
def workflow_text():
    with open(WORKFLOW, encoding="utf-8") as f:
        return f.read()


def handoff_cfg(text):
    key = "const handoffCfg = {"
    assert text.count(key) == 1, "exactly one handoffCfg object literal"
    start = text.index(key) + len(key) - 1
    depth = 0
    for j in range(start, len(text)):
        depth += {"{": 1, "}": -1}.get(text[j], 0)
        if depth == 0:
            return text[start:j + 1]
    raise AssertionError("the handoffCfg literal never closes")


def py_text(text):
    key = "const PY = String.raw`"
    assert text.count(key) == 1, "exactly one PY String.raw literal"
    start = text.index(key) + len(key)
    py = text[start:text.index("`", start)]
    assert "${" not in py, "the PY literal interpolates nothing"
    return py


def run_stage(tmp_path_factory, variant, with_fixtures):
    """The handoff prompt's own run of the PY text: python3 - <root> <run_cmd> <cfg json>, cwd = root."""
    text = workflow_text()
    keys = re.findall(r"(?<![\w$.'`])([A-Za-z_]\w*)\s*:", handoff_cfg(text))
    case = case_named("C-HFX-11", "11c" if variant else ("11b" if with_fixtures else "11d"))
    assert (case["cfg_fixtures"] is not None) == with_fixtures and case["variants"] == variant
    r = Run()
    r.case = case
    label = "11c-variant" if variant else ("11b" if with_fixtures else "11d")
    r.tx = tx = Variant(label) if variant else IDENT
    r.root = root = str(tmp_path_factory.mktemp(label))
    build_base(root, case, tx)
    r.pre = hashes(root)
    cfg = {"script": WRITE, "slug": "x", "claims_path": tx.path(CLAIMS_REL), "claims_commit": "abc123",
           "test_files": [tx.path(TEST_REL)], "authored_by": {"claims": "m1", "tests": "m2", "review": "m3"},
           "map": tx.path(MAP_REL), "out": os.path.join(root, "out.json"), "review_red": []}
    assert sorted(set(keys) - {"fixtures"}) == sorted(cfg), f"cfg must carry every key handoffCfg sets: {keys}"
    if with_fixtures:
        cfg["fixtures"] = resolve(case["cfg_fixtures"], tx)
    run_cmd = shlex.quote(sys.executable) + " -m pytest -q " + tx.path(TEST_REL)
    env = dict(os.environ, PYTHONDONTWRITEBYTECODE="1", GIT_CEILING_DIRECTORIES=os.path.dirname(root))
    p = subprocess.run([sys.executable, "-", root, run_cmd, json.dumps(cfg)], input=py_text(text).encode(), cwd=root,
                       env=env, capture_output=True, timeout=TIMEOUT)
    r.code, r.stdout, r.stderr = p.returncode, p.stdout, p.stderr
    r.file = None
    if os.path.isfile(cfg["out"]):
        with open(cfg["out"], "rb") as f:
            r.file = f.read()
    return r


def test_C_HFX_11_a_handoff_cfg_holds_fixtures_FIXTURES_once():
    """@claim C-HFX-11 · (a) in truth-loop.workflow.js the handoffCfg object literal holds the property
    fixtures: FIXTURES exactly once (and no other fixtures key), FIXTURES is the one
    const FIXTURES = A.fixtures_dir || 'fixtures/known-bad', and both claims_check templates still read
    --fixtures ${wt}/${FIXTURES}."""
    (case,) = row_cases("C-HFX-11", "11a")
    want = case["workflow"]
    assert WORKFLOW.replace(os.sep, "/").endswith("/" + want["file"]), "descriptor: the file this test reads"
    text = workflow_text()
    assert text.count(want["const"]) == 1 and len(re.findall(r"\bconst\s+FIXTURES\b", text)) == 1, "kept: FIXTURES"
    assert text.count(want["template"]) == want["template_count"], "kept: both claims_check templates"
    lit = handoff_cfg(text)
    key, val = [x.strip() for x in want["property"].split(":")]  # "fixtures: FIXTURES"
    assert key == "fixtures" and val == "FIXTURES", f"descriptor: unexpected property {want['property']!r}"
    assert len(re.findall(r"(?<![\w$.])" + re.escape(key) + r"\s*:", lit)) == 1, (
        f"handoffCfg holds no single {key} key:\n{lit}")
    assert len(re.findall(r"(?<![\w$.])" + re.escape(key) + r"\s*:\s*" + re.escape(val) + r"(?![\w$])", lit)) == 1, (
        f"{want['property']} missing:\n{lit}")


def test_C_HFX_11_b_the_stage_writes_version_2_with_h2s_block(tmp_path_factory):
    """@claim C-HFX-11 · (b) the PY text run as the handoff prompt runs it on R, cfg fixtures = fixtures/known-bad,
    exits 0 and writes version 2 holding exactly H2's fixtures block."""
    r = run_stage(tmp_path_factory, False, True)
    doc = json.loads(r.file) if r.file else {}
    assert r.code == r.case["expect_exit"] and doc.get("version") == 2, (
        f"exit {r.code}, version {doc.get('version')}\n{r.stderr[-1500:]!r}")
    assert json.dumps(doc.get("fixtures")) == json.dumps(r_block(r)), f"block {doc.get('fixtures')}"


def test_C_HFX_11_c_the_stage_passes_the_folder_it_was_given(tmp_path_factory):
    """@claim C-HFX-11 · (c) the same on a variant tree, cfg fixtures = its folder: fixtures.dir = that folder and
    the block is the variant's 0.3 block."""
    (case,) = row_cases("C-HFX-11", "11c")
    assert case["variants"] is True
    r = run_stage(tmp_path_factory, True, True)
    doc = json.loads(r.file) if r.file else {}
    assert r.code == r.case["expect_exit"] and doc.get("version") == 2, (
        f"exit {r.code}, version {doc.get('version')}\n{r.stderr[-1500:]!r}")
    assert json.dumps(doc.get("fixtures")) == json.dumps(r_block(r)), f"block {doc.get('fixtures')}"
    assert doc["fixtures"]["dir"] == resolve(r.case["cfg_fixtures"], r.tx)


def test_C_HFX_11_d_no_fixtures_key_fails_and_writes_no_file(tmp_path_factory):
    """@claim C-HFX-11 · (d) the same with no fixtures key in cfg: a non-zero exit and no file at cfg["out"], never
    a silent version 1."""
    r = run_stage(tmp_path_factory, False, False)
    assert r.case["expect_exit"] == "non-zero", "descriptor: 11d expects a non-zero exit"
    assert r.code != 0 and r.file is None, f"exit {r.code}, file {r.file and r.file[:200]!r}"
