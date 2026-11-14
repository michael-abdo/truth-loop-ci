"""check_handoff.py and the known-bad fixtures: tests for C-HFX-04, C-HFX-05, C-HFX-06, C-HFX-07 and C-HFX-09 of
docs/specs/handoff-fixtures-claims.md (sections 0.4, 0.5 E1-E5, 0.6, 0.7 and the rows of section 1).

The handoffs are written here, never by write_handoff.py: H1 and H2 follow the 0.6 and 0.3 recipes over root R, and
the builder checks them against the doc's frozen digests (H1 679579da..., H2 118b992d...) on every case, so a wrong
recipe reads red instead of agreeing with a wrong checker (R17). R's claims map is literal text (0.6: check_handoff
reads only its bytes, `report.ok` and `hash`); its digest gets checked too. This skill never runs claims_check.py or
write_handoff.py.

Evidence (0.7): E1 + E3 from a separate subprocess, `python3 -I check_handoff.py ...` with a 120 s timeout (a hang
reads red, never a retry); the whole stdout line is compared with the row's expected line, built from the doc's
literal lines (K0 plus the row's difference), from the names the test wrote and from sha256 over the bytes it wrote.
A defaulted read never stands in. The guard rows (C-HFX-09) run the command as execute.workflow.js runs it,
`python3 <check_handoff.py> <handoff> --root <repo>`, cwd = the root, with relative and absolute paths and the bare
form.

Cases come from fixtures/known-bad/C-HFX-04.json ... C-HFX-07.json and C-HFX-09.json (one descriptor per claim,
section 6). ROWS below names each descriptor's rows: a row the list lacks, a listed row a descriptor lacks, a case
with no `why`, or a variant row that loses its flag reads red (R10). Variant rows run once on R and once on a tree
drawn from HANDOFF_FIXTURES_TEST_SEED (random when unset, printed with the values drawn): folder fixtures/known-bad
-> <a>/<b>, area V -> random capitals, everything under plugins/<c>/ with root = the outer folder.

Live rows (B_o) read the repository that holds plugins/truth-loop and never write inside it: 07a runs the six
committed handoffs, named by slug, after a precondition that names any drifted file; 04m and 05i hand-build a v2
handoff over the claims-check-spec map and the real shared folder (the narrow reading of 0.2, made at run time).

Red today by design (0.8): today's checker ignores the version and the fixtures block, so every v2 row prints
today's five-key line with exit 0 (or exit 1 without the three new keys), every malformed row exits 0, and every
legacy line lacks the "fixtures": "unlocked" marker. Rows that hold today's bytes (06g, 07f) pair with a new-behaviour
row in the same test, and so does the second half of 07e (the old test file still passing).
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
CHECK = os.path.join(HERE, "check_handoff.py")
DESCRIPTORS = os.path.join(PLUGIN, "fixtures", "known-bad")
TIMEOUT = 120  # seconds per run; a hang reads red, never a retry (R13)
_SEED_TEXT = os.environ.get("HANDOFF_FIXTURES_TEST_SEED", "").strip()
SEED = int(_SEED_TEXT) if _SEED_TEXT else random.SystemRandom().randrange(1, 2 ** 31)

ROWS = {  # each descriptor's rows, as the claims doc names them (section 6, rows-listed guard)
    "C-HFX-04": "04a 04b 04c 04d 04e 04f 04g 04h 04i 04j 04k 04l 04m 04n 04o 04p 04q 04r 04s".split(),
    "C-HFX-05": "05a 05b 05c 05d 05e 05f 05g 05h 05i 05j".split(),
    "C-HFX-06": "06a 06b 06c 06d 06e 06f 06g 06h".split(),
    "C-HFX-07": "07a 07b 07c 07d 07e 07f".split(),
    "C-HFX-09": ["09"],
}
VARIANT_ROWS = {"04a", "04c", "05a", "05g"}  # rows marked `variants: true` in section 1
COMMITTED = ("claims-check", "claims-check-spec", "dashboard-match", "gate-phase", "pipeline-config", "spec-check")

# ---- 0.6: root R (each file's exact bytes and the doc's sha256), its map, H1 and H2 ------------------------------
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


def r_map_doc(tx):
    """R's claims map as claims_check.py writes it (0.6), names moved for a variant; dumped with sorted keys."""
    t = tx.path(TEST_REL)
    one, two = tx.text("C-V-01"), tx.text("C-V-02")
    return {
        "claims": {one: {"known_bad": tx.path(F1), "tests": [t], "title": "first"},
                   two: {"known_bad": tx.path(F3), "tests": [t], "title": "second"}},
        "hash": MAP_HASH,
        "header": "GENERATED by claims_check.py — do not edit; a wrong map gets a generator fix",
        "id_pattern": tx.text("C-V-[0-9]+"),
        "report": {"counts": dict(COUNTS), "exit": 0, "findings": copy.deepcopy(FINDINGS), "fixtures_checked": True,
                   "map_hash": MAP_HASH, "ok": True},
        "sources": [{"path": tx.path(CLAIMS_REL), "sha256": sha_bytes(tx.data(R_FILES[0][1]))}],
        "tests": {t: [one, two]},
    }


def build_r(root, tx):
    for rel, data, digest in R_FILES:
        assert sha_bytes(data) == digest, f"fixture transcription: {rel} differs from the 0.6 table"
        put(root, tx.path(rel), tx.data(data))
    data = (json.dumps(r_map_doc(tx), indent=2, sort_keys=True) + "\n").encode()
    if tx is IDENT:
        assert sha_bytes(data) == MAP_SHA256, "fixture transcription: R's map differs from the 0.6 digest"
    put(root, tx.path(MAP_REL), data)


def h1_doc(root, tx):
    """The 0.6 H1 doc, written by hand (the check side never runs write_handoff.py)."""
    t, mp = tx.path(TEST_REL), tx.path(MAP_REL)
    with open(os.path.join(root, mp), "rb") as f:
        m = json.loads(f.read())
    return {"version": 1, "slug": "x", "claims_path": tx.path(CLAIMS_REL), "claims_commit_sha": "abc123",
            "test_command": "python3 -m pytest -q " + t, "test_files": [{"path": t, "sha256": file_sha(root, t)}],
            "test_ids": [t + "::test_one", t + "::test_two"],
            "baseline": {"failing": [t + "::test_one"], "passing": [t + "::test_two"]},
            "authored_by": {"claims": "m1", "tests": "m2", "review": "m3"}, "tests_worktree_head": None,
            "claims_map": {"path": mp, "sha256": file_sha(root, mp), "map_hash": m["hash"], "counts": m["report"]["counts"]}}


def h2_doc(root, tx, h1):
    """0.3 applied to H1 with D = fixtures/known-bad: version 2 and the fixtures block last, files [f1, f2, f3]."""
    doc = copy.deepcopy(h1)
    doc["version"] = 2
    doc["fixtures"] = {"dir": tx.path(D0), "id_pattern": tx.text("C-V-[0-9]+"),
                       "claim_ids": [tx.text("C-V-01"), tx.text("C-V-02")],
                       "files": [{"path": tx.path(p), "sha256": file_sha(root, tx.path(p))} for p in (F1, F2, F3)]}
    return doc


def dump_doc(doc):
    return (json.dumps(doc, indent=2) + "\n").encode()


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
        out.append(pytest.param(row, False, id=row))
        if row in VARIANT_ROWS:
            out.append(pytest.param(row, True, id=row + "-variant"))
    return out


# ---- tree changes, modes and runs ----------------------------------------------------------------------------------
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
            if not hasattr(os, "mkfifo"):
                pytest.skip("this platform cannot make a FIFO")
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


def run_check(args, cwd, isolated=True):
    cmd = [sys.executable] + (["-I"] if isolated else []) + [CHECK] + [str(a) for a in args]
    p = subprocess.run(cmd, cwd=cwd, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                       timeout=TIMEOUT)
    return p.returncode, p.stdout, p.stderr


# ---- handoffs: the descriptor's `handoff` spec -----------------------------------------------------------------------
def resolve(value, root, tx):
    if isinstance(value, dict):
        if set(value) == {"$path"}:
            return tx.path(value["$path"])
        if set(value) == {"$text"}:
            return tx.text(value["$text"])
        if set(value) == {"$sha"}:
            return file_sha(root, tx.path(value["$sha"]))
        if set(value) <= {"$sha_b64", "times"} and "$sha_b64" in value:  # the digest of bytes a tree op writes later
            return sha_bytes(tx.data(base64.b64decode(value["$sha_b64"])) * value.get("times", 1))
        return {k: resolve(v, root, tx) for k, v in value.items()}
    if isinstance(value, list):
        return [resolve(v, root, tx) for v in value]
    return value


def edit_doc(doc, edits, root, tx, h2):
    for e in edits:
        *up, last = e["at"]
        node = doc
        for k in up:
            node = node[k]
        op = e["op"]
        if op == "set":
            node[last] = resolve(e["value"], root, tx)
        elif op == "del":
            del node[last]
        elif op == "append":
            node[last].append(resolve(e["value"], root, tx))
        elif op == "copy_h2":  # the same path's value from H2 (06b: H1 plus H2's block)
            src = h2
            for k in e["at"]:
                src = src[k]
            node[last] = copy.deepcopy(src)
        elif op == "dup":  # one entry twice, right after itself
            node[last].insert(e["index"] + 1, copy.deepcopy(node[last][e["index"]]))
        elif op == "trim":
            node[last] = node[last][:-1]
        elif op == "upper":
            node[last] = node[last].upper()
        elif op == "suffix":  # the string, then the value (06e: a 65th hex digit, a trailing newline)
            node[last] = node[last] + e["value"]
        else:
            raise AssertionError(f"descriptor: unknown handoff edit {op!r}")


def narrow(names, ids, folder):
    """The narrow reading of 0.2 for live rows: n == id + ".json" or n starts with id + "."."""
    return sorted(posixpath.normpath(folder + "/" + n) for n in names
                  if any(n == i + ".json" or n.startswith(i + ".") for i in ids))


def live_handoff(root, live):
    """A hand-built v2 handoff over the live map, its test files and the shared folder (04m, 05i); hashes by the test."""
    with open(os.path.join(root, live["map"]), "rb") as f:
        m = json.loads(f.read())
    assert m["report"]["ok"] is True, f"precondition: {live['map']} reports findings"
    ids = sorted(m["claims"])
    locked = narrow(os.listdir(os.path.join(root, live["dir"])), ids, live["dir"])
    assert len(locked) >= len(ids), f"precondition: {live['dir']} lacks files for {live['map']}"
    first = live["test_files"][0] + "::test_live"
    doc = {"version": 2, "slug": "live", "claims_path": live["claims_path"], "claims_commit_sha": "abc123",
           "test_command": "python3 -m pytest -q", "test_files": [{"path": p, "sha256": file_sha(root, p)}
                                                                  for p in live["test_files"]],
           "test_ids": [first], "baseline": {"failing": [], "passing": [first]},
           "authored_by": {"claims": "m1", "tests": "m2", "review": "m3"}, "tests_worktree_head": None,
           "claims_map": {"path": live["map"], "sha256": file_sha(root, live["map"]), "map_hash": m["hash"],
                          "counts": m["report"]["counts"]},
           "fixtures": {"dir": live["dir"], "id_pattern": m["id_pattern"], "claim_ids": ids,
                        "files": [{"path": p, "sha256": file_sha(root, p)} for p in locked]}}
    return doc, len(locked)


def committed_precondition(rel):
    """07a: the committed handoff still matches the tree (true at t_fix); a drifted file fails the row by name."""
    with open(os.path.join(REPO, rel), "rb") as f:
        doc = json.loads(f.read())
    if doc.get("version") != 1 or "fixtures" in doc:
        pytest.fail(f"precondition: {rel} is no longer a legacy handoff; the fix is a new handoff, never a looser test")
    for e in doc["test_files"]:
        if not os.path.isfile(os.path.join(REPO, e["path"])) or file_sha(REPO, e["path"]) != e["sha256"]:
            pytest.fail(f"precondition: {rel}: drifted test file {e['path']}")
    cm = doc["claims_map"]
    if not os.path.isfile(os.path.join(REPO, cm["path"])) or file_sha(REPO, cm["path"]) != cm["sha256"]:
        pytest.fail(f"precondition: {rel}: drifted claims map {cm['path']}")
    with open(os.path.join(REPO, cm["path"]), "rb") as f:
        m = json.loads(f.read())
    if m["report"].get("ok") is not True or m.get("hash") != cm["map_hash"]:
        pytest.fail(f"precondition: {rel}: claims map {cm['path']} no longer reports ok with its hash")


class Prepared:
    pass


def prepare(case, tmpf, variant=False, extra_tree=()):
    """Build the case's tree and handoff, then apply its changes; the caller restores modes (restore(p.saved))."""
    name = case["name"] + ("-variant" if variant else "")
    tx = Variant(name) if variant else IDENT
    p = Prepared()
    p.tx, p.v2, n_locked = tx, False, None
    base = case["base"]
    if base == "R":
        root = str(tmpf.mktemp(name))
        build_r(root, tx)
        h1 = h1_doc(root, tx)
        h2 = h2_doc(root, tx, h1)
        if tx is IDENT:
            assert sha_bytes(dump_doc(h1)) == H1_SHA256, "oracle: the H1 recipe differs from the doc's frozen digest"
            assert sha_bytes(dump_doc(h2)) == H2_SHA256, "oracle: the H2 recipe differs from the doc's frozen digest"
        spec, n_locked = case["handoff"], 3
        if spec in ("H1", "H2"):
            data = dump_doc(h1 if spec == "H1" else h2)
            p.v2 = spec == "H2"
        elif "text" in spec:
            data = spec["text"].encode()
        elif "absent" in spec:
            data = None
        else:
            doc = copy.deepcopy({"H1": h1, "H2": h2,
                                 "TF": {"test_files": [{"path": tx.path(TEST_REL),
                                                        "sha256": file_sha(root, tx.path(TEST_REL))}]}}[spec["from"]])
            edit_doc(doc, spec.get("edits", []), root, tx, h2)
            data = dump_doc(doc)
            p.v2 = spec["from"] == "H2" and case["expect_exit"] in (0, 1)
        h_name = spec["absent"] if isinstance(spec, dict) and "absent" in spec else "out.json"
        p.h_abs = os.path.join(root, h_name)
        if data is not None:
            with open(p.h_abs, "wb") as f:
                f.write(data)
        p.cwd, p.h_arg, p.r_arg = root, h_name, "."
    elif base in ("live", "live-copy"):
        live = case["live"]
        if base == "live":
            root = REPO
        else:
            root = str(tmpf.mktemp(name))
            shutil.copytree(os.path.join(REPO, live["dir"]), os.path.join(root, live["dir"]))
            for rel in [live["map"]] + live["test_files"]:
                os.makedirs(os.path.dirname(os.path.join(root, rel)), exist_ok=True)
                shutil.copyfile(os.path.join(REPO, rel), os.path.join(root, rel))
        doc, n_locked = live_handoff(root, live)
        p.h_abs = os.path.join(str(tmpf.mktemp(name + "-handoff")), "handoff.json")
        with open(p.h_abs, "wb") as f:
            f.write(dump_doc(doc))
        p.v2 = True
        p.cwd, p.h_arg, p.r_arg = root, p.h_abs, "."
    elif base == "committed":
        root = REPO
        rel = posixpath.join("plugins/truth-loop", case["live"]["handoff"])
        committed_precondition(rel)
        p.h_abs = os.path.join(REPO, rel)
        p.cwd, p.h_arg, p.r_arg = REPO, rel, "."
    else:
        raise AssertionError(f"descriptor: unknown base {base!r}")
    p.root = root
    if root == REPO:
        assert not case["tree"] and not extra_tree, "live rows read the repository and never write inside it (0.7)"
    chmods = apply_tree(root, list(case["tree"]) + list(extra_tree), tx)
    if case.get("cwd"):
        decoy = str(tmpf.mktemp(name + "-cwd"))
        assert not apply_tree(decoy, case["cwd"]["tree"], IDENT)
        p.cwd, p.h_arg, p.r_arg = decoy, p.h_abs, root
    p.want_code = case["expect_exit"]
    want = copy.deepcopy(case["expect_stdout"])
    for key in ("edited", "missing", "added"):
        if key in want:
            want[key] = [tx.path(x) for x in want[key]]
    if want.get("fixtures_locked") == "$locked":
        want["fixtures_locked"] = n_locked
    p.want = want
    p.want_line = (json.dumps(want) + "\n").encode()
    p.saved = chmod_all(chmods)
    return p


def expect_rows(cases, tmpf, variant=False, extra_tree=(), label=""):
    """Run each case once (0.7: one run per case, a fresh folder each) and compare exit and the whole stdout line."""
    bad = []
    for case in cases:
        p = prepare(case, tmpf, variant, extra_tree)
        try:
            code, out, err = run_check([p.h_arg, "--root", p.r_arg], p.cwd)
        finally:
            restore(p.saved)
        if (code, out) != (p.want_code, p.want_line):
            bad.append(f"{label}{case['name']}{' (variant)' if variant else ''}: exit {code}, stdout {out!r}, "
                       f"stderr {err[-500:]!r}\n    want exit {p.want_code}, stdout {p.want_line!r}")
    assert not bad, "\n".join(bad)


# ---- C-HFX-04 ------------------------------------------------------------------------------------------------------
@pytest.mark.parametrize("row,variant", params("C-HFX-04"))
def test_C_HFX_04_v2_names_each_locked_fixture_that_changed_or_vanished(row, variant, tmp_path_factory):
    """@claim C-HFX-04 · R with H2, the tree changed after the handoff: an edited fixture lands in `edited`, a gone,
    folder-replaced or unreadable one in `missing` (no traceback), the folder itself in `missing` when it cannot be
    listed; the whole line is K0 plus the row's difference, exit 1; the lists follow the handoff's file order, sorted
    or not (04f). 04l (cwd holds its own fixtures folder, absolute paths) reads K0, exit 0; 04m locks the real shared
    folder's claims-check-spec files in a temp copy."""
    expect_rows(row_cases("C-HFX-04", row), tmp_path_factory, variant)


# ---- C-HFX-05 ------------------------------------------------------------------------------------------------------
@pytest.mark.parametrize("row,variant", params("C-HFX-05"))
def test_C_HFX_05_a_file_added_for_the_own_ids_counts_and_nothing_else(row, variant, tmp_path_factory):
    """@claim C-HFX-05 · an entry added to the folder for one of the handoff's own claim ids (any kind: file, bare
    name, folder, FIFO, link, renamed file) joins `added`, sorted, exit 1; a later id, a near miss, another family, a hidden
    name, a non-fixture or a nested file reads K0, exit 0 (05g); ids come from the handoff, not the map (05h); on the
    live folder no other family's file counts (05i)."""
    expect_rows(row_cases("C-HFX-05", row), tmp_path_factory, variant)


# ---- C-HFX-06 ------------------------------------------------------------------------------------------------------
@pytest.mark.parametrize("row", ["06a", "06b", "06c", "06d", "06e", "06h"])
def test_C_HFX_06_a_malformed_v2_handoff_gets_its_exact_refusal(row, tmp_path_factory):
    """@claim C-HFX-06 · each malformed handoff built from H2 (or H1) exits 2 with exactly
    {"ok": false, "error": "<E1..E5 text>"}: a missing or non-object block (E2), a block under a legacy version (E3),
    a version neither integer 1 nor 2 (E1, bools and floats included), empty files (E4), any other fault (E5; the
    dir rule alone, the sha256 length and anchor, and an entry or value of the wrong type included); two faults at
    once (06h) read the earlier text of 0.5: E1 over E4 and E5, E3 over E4 and E5, E4 over E5."""
    expect_rows(row_cases("C-HFX-06", row), tmp_path_factory)


def test_C_HFX_06_f_refusal_comes_before_any_hash(tmp_path_factory):
    """@claim C-HFX-06 · 06f: the 06a, 06c and 06e handoffs on a tree where f1, f2, f3 and the test file all got
    edited still exit 2 with the same text (validation before any hash pass, never exit 1)."""
    (row,) = row_cases("C-HFX-06", "06f")
    cases = [c for r in row["of"] for c in row_cases("C-HFX-06", r)]
    assert len(cases) == 50, "06f runs every case of 06a (4), 06c (11) and 06e (35)"
    assert {c["expect_exit"] for c in cases} == {row["expect_exit"]}, "06f: every nested case exits as the 06f row says"
    expect_rows(cases, tmp_path_factory, extra_tree=row["tree"], label="06f over ")


def test_C_HFX_06_g_todays_reading_runs_before_the_version_check(tmp_path_factory):
    """@claim C-HFX-06 · 06g: H2 without test_files and with version 3 keeps today's bytes
    {"ok": false, "error": "bad handoff: 'test_files'"}; paired in this test with 06c's version 3 (E1)."""
    (row,) = row_cases("C-HFX-06", "06g")
    expect_rows([row, case_named("C-HFX-06", row["paired"])], tmp_path_factory)


# ---- C-HFX-07 ------------------------------------------------------------------------------------------------------
@pytest.mark.parametrize("slug", COMMITTED)
def test_C_HFX_07_a_committed_handoff_keeps_its_verdict_and_says_unlocked(slug, tmp_path_factory):
    """@claim C-HFX-07 · 07a (B_o): each committed handoff, named by slug, run from the repository root with --root .
    prints exactly today's ok line with "fixtures": "unlocked" last, checked = the doc's N; precondition first."""
    expect_rows([case_named("C-HFX-07", "07a_" + slug)], tmp_path_factory)


@pytest.mark.parametrize("row", ["07b", "07c", "07d"])
def test_C_HFX_07_legacy_line_is_todays_line_plus_the_marker(row, tmp_path_factory):
    """@claim C-HFX-07 · H1 on R: today's line with its final } replaced by , "fixtures": "unlocked"} and today's
    exit; an edited or vanished fixture under a legacy handoff changes nothing (07d), and never reads as locked."""
    expect_rows(row_cases("C-HFX-07", row), tmp_path_factory)


def test_C_HFX_07_e_version_less_shape_and_the_old_test_file(tmp_path_factory, tmp_path):
    """@claim C-HFX-07 · 07e: the shape test_check_handoff.py writes (only test_files, no version) reads today's line
    with "claims_map": null and the marker; and test_check_handoff.py itself, byte-identical to the doc's pin, still
    passes its 4 tests against the script beside it."""
    (case,) = row_cases("C-HFX-07", "07e")
    for rel, digest in case["files_sha256"].items():  # kept half first, so a fault planted in it shows by name
        assert file_sha(PLUGIN, rel) == digest, f"{rel} changed since the doc pinned it"
    old = os.path.join(PLUGIN, "skills/execute/scripts/test_check_handoff.py")
    p = subprocess.run([sys.executable, "-I", "-B", "-m", "pytest", "-q", "-p", "no:cacheprovider", "--basetemp",
                        str(tmp_path / "bt"), old], cwd=str(tmp_path), stdin=subprocess.DEVNULL,
                       capture_output=True, text=True, timeout=TIMEOUT)
    tail = p.stdout.strip().splitlines()[-1] if p.stdout.strip() else ""
    assert p.returncode == 0 and re.search(r"\b4 passed\b", tail) and "failed" not in tail and "error" not in tail, (
        f"kept half: test_check_handoff.py exit {p.returncode}\n{p.stdout[-1500:]}\n{p.stderr[-800:]}")
    expect_rows([case], tmp_path_factory)


def test_C_HFX_07_f_exit_2_bytes_stay_as_today(tmp_path_factory):
    """@claim C-HFX-07 · 07f: inputs that exit 2 today keep today's exact bytes and gain no key (no JSON, no
    test_files, an empty or non-list test_files, an entry without sha256, a handoff that does not exist); paired in
    this test with 07b (H1 on R gains the marker)."""
    expect_rows(row_cases("C-HFX-07", "07f") + row_cases("C-HFX-07", "07b"), tmp_path_factory)


# ---- C-HFX-09 ------------------------------------------------------------------------------------------------------
def guard_params():
    out = []
    for cid in ("C-HFX-04", "C-HFX-05", "C-HFX-06", "C-HFX-07"):
        for row in ROWS[cid]:
            out.append(pytest.param(cid, row, False, id=row))
            if row in VARIANT_ROWS:
                out.append(pytest.param(cid, row, True, id=row + "-variant"))
    return out


def guard_cases(cid, row, rule):
    if row == "06f":
        (f,) = row_cases(cid, row)
        return [c for r in f["of"] for c in row_cases(cid, r)], f["tree"]
    cases = list(row_cases(cid, row))
    pair = rule["pairs"].get(row)
    if pair:  # a row that holds today's bytes pairs with a new-behaviour row (0.7: red today)
        cases += row_cases(*pair)
    return cases, ()


def guard_check(case, p):
    """C-HFX-09 (a)-(e) on one prepared tree, plus the row's own expected line in every form."""
    msgs = []
    name = case["name"]
    rel_h = os.path.relpath(p.h_abs, p.root)
    absent = isinstance(case.get("handoff"), dict) and "absent" in case["handoff"]
    want_abs = p.want_line
    if absent:  # the error text echoes the path it was given
        want_abs = (json.dumps({"ok": False, "error": "bad handoff: [Errno 2] No such file or directory: "
                                + repr(p.h_abs)}) + "\n").encode()
    faulted = [x for k in ("edited", "missing", "added") for x in p.want.get(k, [])]
    runs = {}
    for form, args, want in (("rel", [rel_h, "--root", "."], p.want_line),
                             ("abs", [p.h_abs, "--root", p.root], want_abs),
                             ("bare", [rel_h], p.want_line)):
        code, out, err = run_check(args, p.root, isolated=False)  # exactly the guard's form: python3 <script> ...
        runs[form] = out
        where = f"{name} [{form}]"
        if out != want or code != p.want_code:
            msgs.append(f"{where}: exit {code}, stdout {out!r}; want exit {p.want_code}, stdout {want!r}; "
                        f"stderr {err[-300:]!r}")
        if not out.endswith(b"\n") or out.count(b"\n") != 1:
            msgs.append(f"{where}: (a) stdout is not one line ending in a newline")
            continue
        try:
            obj = json.loads(out)
        except ValueError:
            msgs.append(f"{where}: (a) stdout does not parse as JSON")
            continue
        if not isinstance(obj, dict):
            msgs.append(f"{where}: (a) stdout is no JSON object")
            continue
        if not isinstance(obj.get("ok"), bool) or obj["ok"] != (code == 0):
            msgs.append(f"{where}: (b) ok {obj.get('ok')!r} with exit {code}")
        if code in (0, 1):
            keys = ("edited", "missing", "added") if p.v2 else ("edited", "missing")
            for k in keys:
                if not isinstance(obj.get(k), list) or not all(isinstance(x, str) for x in obj[k]):
                    msgs.append(f"{where}: (c) {k} is no list of strings")
            seen = {x for k in keys for x in (obj.get(k) or []) if isinstance(x, str)}
            lost = [x for x in faulted if x not in seen]
            if lost:
                msgs.append(f"{where}: (c) faulted paths in no list: {lost}")
        elif code == 2:
            if obj.get("ok") is not False:
                msgs.append(f"{where}: (d) exit 2 without \"ok\": false")
        else:
            msgs.append(f"{where}: exit {code} is none of 0, 1, 2")
    if runs.get("bare") != runs.get("rel"):
        msgs.append(f"{name}: (e) the bare form printed {runs.get('bare')!r}, --root . printed {runs.get('rel')!r}")
    return msgs


@pytest.mark.parametrize("cid,row,variant", guard_params())
def test_C_HFX_09_guard_contract_holds_on_every_row(cid, row, variant, tmp_path_factory):
    """@claim C-HFX-09 · every row of the checker claims run as execute.workflow.js runs the guard: one JSON line,
    `ok` a bool that holds exactly on exit 0, `edited`/`missing` (v2 also `added`) lists of strings holding every path
    the row faulted, exit 2 with "ok": false, and the bare form (default --root .) printing the same bytes; relative
    and absolute paths alike. Each form also prints the row's expected line (rows holding today's bytes pair with a
    new-behaviour row, as the descriptor's `pairs` say)."""
    (rule,) = descriptor("C-HFX-09")
    assert rule["of"] == ["C-HFX-04", "C-HFX-05", "C-HFX-06", "C-HFX-07"]
    assert rule["forms"] == ["rel", "abs", "bare"], "descriptor: the three argv forms guard_check runs"
    assert rule["pairs"] == {"06g": ["C-HFX-06", "06c"], "07f": ["C-HFX-07", "07b"]}, (
        "descriptor: the rows that hold today's bytes and the new-behaviour row each pairs with (0.7)")
    cases, extra = guard_cases(cid, row, rule)
    bad = []
    for case in cases:
        p = prepare(case, tmp_path_factory, variant and case["row"] in VARIANT_ROWS, extra)
        try:
            bad += guard_check(case, p)
        finally:
            restore(p.saved)
    assert not bad, "\n".join(bad)
