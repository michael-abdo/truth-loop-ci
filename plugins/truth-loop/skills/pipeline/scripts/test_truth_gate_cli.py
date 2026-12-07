"""Tests for truth_gate.py, cli lane: claims C-TRUTH-01, C-TRUTH-02, C-TRUTH-03 and C-TRUTH-04 (truth-loop v2, build
step 7, slice 2): the output contract, `inputs`, the `--input` re-expansion, and no writes or leftovers.

Claims: docs/specs/truth-phases-claims.md, sections 0.1 (TG, GP, LOG, Answer, IL(p), the flags a checker takes), 0.2
(the clean repo G, the layout copy), 0.4 (the evidence floor) and the four claims, written against
docs/specs/truth-phases-spec.md revision 5 (R-TRUTH-01, R-TRUTH-02, R-TRUTH-05; open-question defaults as given).
Cases: fixtures/known-bad/C-TRUTH-01.cli.json, C-TRUTH-02.cli.json, C-TRUTH-03.cli.json and C-TRUTH-04.cli.json, one
entry per case, keyed by the doc's row id (`01c`) or the row id plus a case name (`01c.test`). A case holds one or more
runs; each run names its world (G plus changes, built from the claims doc's words), the TG it calls (the real one,
one reached through a symlink, or a layout copy), its argv, its required result and its known-bad answers.

What a run asserts (C-TRUTH-01's contract holds for every run outside `drive`): an answer exists (the whole stdout is
one JSON object); `phase` = the subcommand; `ok` = (`exit` = 0); the process exit = `exit` in {0, 1, 2}; exit 2 iff
`error` matches `^[a-z][a-z_]*: `. Then the row's own result: the exit, the error token and the path it names, the
whole answer (`inputs` rows: the ordered list, so a subset, a superset or a set compare reads red), no `findings` key
(`inputs_differ`), a finding the row names, a token it must never show. C-TRUTH-04 runs also compare R's snapshot
outside `.git/` (path, type, bytes, link target), `git status --porcelain --untracked-files=all --ignored`, HEAD and
`git for-each-ref` before and after, and require the fresh TMPDIR folder to be empty once TG exits. 04m also reads
the scratch copy the repo's tests ran in (they write its path to the sentinel): it lies under that TMPDIR and no
longer exists once TG exits, so a build that makes its copy under a fixed folder elsewhere reads red. 04n does the same
for the claim phase's empty `--tests` folder: its layout copy's claims_check.py logs its argv (the `--tests` value),
which must lie under that TMPDIR (compared by real path) and no longer exist once TG exits. 03e and 04d
watch a sentinel file outside R and outside TMPDIR, written by the repo's tests at import: absent when the lists
differ (no pytest run), present on the full list (it proves the run happened: the null-target). 03a.no-tool-run
does the same for claims_check: its layout copy's claims_check.py appends one line to a log outside R per process
run and then runs the plugin's real claims_check with the same argv (same stdout, same exit; an import logs
nothing), so a list that differs must leave the log empty and the full list must fill it.

Twins: a refusal that comes from the wrong flag must not read green, so every family of refusals has a twin that
must not refuse: the valid lines of the eight non-drive subcommands (`01c.valid.<sub>`, exit 0 on G) serve 01c, 01d,
01e and 01g; 01b's `--spec` cases, 01e's drive case, 01h, 01i, 03c, 03d, 03e and 03f carry their twin as a second
run of the same case, each in its own fresh world.

Known-bad answers (R6, every run): before any TG run, each run's judge must refuse its known-bad answers: the
fixture's own (the row's fault class: a cwd-relative tool lookup, an order-sensitive compare, a findings key next to
`inputs_differ`, ...) and the generic ones built here from the required result (today's empty stdout, the
null-target answer `{"ok": true, "exit": 0, "phase": <sub>}`, a process exit unequal to `exit`, a flipped `ok`, a
wrong `phase`, another token, a path one character longer, text around the object, a list, `exit` 3, ...), and must
accept the model answer the required result implies (a judge that refuses everything reads red too). The
C-TRUTH-04 world judge refuses a planted file, a changed byte, a new folder, a moved link, a moved HEAD, a new ref,
a changed status line and a non-empty TMPDIR. One test per claim (`..._cases_cover_doc_rows...`) runs those checks
for every case and compares the case list with the claim's Rows paragraph in the claims doc, so a thinned fixture
or case list reads red, never skips.

Evidence floor (claims 0.4): every TG and GP run is its own `[sys.executable, "-I", <script>, ...]` process
(300 s; a timeout is red, never retried), launched from an empty folder, with no GIT_* name in its environment, a
fresh TMPDIR, and a `python3` first on PATH that execs this interpreter, so the command `python3 -m pytest ...` the
repo names finds pytest whatever PATH holds. The ledger is read by LOG (`ledger.py --repo R log`, another process)
and by the bytes of `.truth/ledger.jsonl`; git state by `git` processes; files by this file's own reads. Expected
values come from the claims doc, the spec and the bytes this file wrote (the pinned claims_check and write_handoff
build G's map and handoff); never from TG's, GP's or a workflow's output. One fresh folder per run.

Red today: truth_gate.py does not exist, so every TG run exits 2 with an empty stdout (no answer) and every test that
runs TG reads red: every row test, `test_C_TRUTH_02_live_plugin_inputs_read_only`, and
`test_C_TRUTH_03_g_driver_records_one_fail_row` (its driver half, GP exit 1 and one new fail row, holds today; its
report half, `inputs_differ`, needs the build, so the one test reads red). Green today, by design (no TG run): the four
`..._cases_cover_doc_rows_and_refuse_known_bad` tests, a self-check of this file's case list against the claims doc
(a doc row with no case, a case the doc lacks, a fixture case or special that no list names, a fixture thinned below
its floor of own known-bad answers) and of every judge against its known-bad answers.

Mutation sweep (R18), for scratch copies only: TRUTH_GATE_SCRIPT=<path to a mutated copy of truth_gate.py> (the copy
keeps the name and needs its siblings beside it, as the real one does; `facts` and `review` run through the
`fr_snapshot.py` delegate, so a planted parse or output fault has to reach the delegate too); GATE_PHASE_SCRIPT=<a
mutated driver> moves 03g's driver. The reviewer ran over a hundred planted faults against this file, each one a
copy of a working reference with one fault; a fault turned its own rows red and no row it should leave alone. The
null-target turns every case red but the exit-0 twins and safety rows (`01c.valid.*`, `01i.twin`, `04a.*`, `04e.*`);
an always-usage mutant turns those red; an error token with no space after the colon or in capitals, an `error` beside
an exit 0, a missing `error` key, text around the object, a wrong `phase` or a process exit unequal to `exit` turns
every run that reaches that answer red. A required flag that stops being required turns its own 01l row red, one row
per flag; a flag a subcommand stops allowing turns its twin `01c.valid.<sub>` red; an unknown flag that passes turns 01c
red; an input list that loses one name turns 02a red. A mutant that writes into R (a file, an edit of an existing
file, a commit, a tag, a `.truth/` folder, a bytecode folder), leaves its scratch folder in TMPDIR, writes on an exit-1
or exit-2 path or makes the repo for `not_a_repo` turns the 04 rows red; a scratch copy made outside TMPDIR (removed or not) turns
04m red, and a claim-phase `--tests` folder made outside TMPDIR (removed or not) turns 04n red; a cwd-relative or symlink-path tool lookup
turns 01h and 01i.twin red; a missing tool that answers exit 1 turns 01i red; an order- or repeat-sensitive compare
turns 03c red; a compare that accepts a subset (03a) or a superset (03b), that runs after the checker's own findings
(03d), or that runs after the tests (03e) or the facts file (03f, 03h) have been used turns the matching 03 row red;
tests run in R turn 04d red; a driver whose row status inverts the checker's exit turns 03g red (03g reads green on
today's driver when the checker answers `inputs_differ`).
`test_C_TRUTH_02_live_plugin_inputs_read_only` runs TG on the real plugin folder, so a mutant that writes there leaves
files behind: after a sweep, check `git status --ignored --short` and delete them.

Run from the repo root: python3 -m pytest -q plugins/truth-loop/skills/pipeline/scripts/test_truth_gate_cli.py
"""
import json
import os
import re
import shlex
import shutil
import stat
import subprocess
import sys

import pytest

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)

from test_gate_phase import (  # noqa: E402  explicit names only, never a test function
    FIX, LEDGER, PLUGIN, PY, SCRIPT as GP, gate_records, jsonl_bytes, ledger_cli, plugin_ledger_untouched,
    sha256_path, write_file)

__all__ = ["plugin_ledger_untouched"]  # the suite-wide guard: the plugin's own ledger never changes

TG = os.environ.get("TRUTH_GATE_SCRIPT") or os.path.join(HERE, "truth_gate.py")
CLAIMS_CHECK = os.path.join(PLUGIN, "skills", "truth-telling", "scripts", "claims_check.py")
WRITE_HANDOFF = os.path.join(PLUGIN, "skills", "truth-telling", "scripts", "write_handoff.py")
CHECK_HANDOFF = os.path.join(PLUGIN, "skills", "execute", "scripts", "check_handoff.py")
DOC = os.path.join(PLUGIN, "docs", "specs", "truth-phases-claims.md")
LANE = "cli"
RUN_TIMEOUT = 300  # claims 0.4: each TG and GP process
TOOL_TIMEOUT = 120  # git and the pinned tools that build G

# ---- G, the clean repo of claims 0.2 (names, texts and the command the doc gives) ----------------------------------
SLUG = "acme"
SPEC = "docs/specs/acme-spec.md"
CLAIMS = "docs/specs/acme-claims.md"
MAP = "docs/specs/acme-claims-map.json"
FACTS = "docs/specs/acme-review-facts.json"
HANDOFF = "docs/specs/acme-handoff.json"
TEST = "tests/test_acme.py"
FIX_DIR = "fixtures/known-bad"
FIX1 = "fixtures/known-bad/C-ACME-01.json"
FIX2 = "fixtures/known-bad/C-ACME-02.json"
CMD = "python3 -m pytest -q tests/test_acme.py"
IDS = ["tests/test_acme.py::test_C_ACME_01_known_bad_reads_red", "tests/test_acme.py::test_C_ACME_02_known_bad_reads_red"]
MODELS = {"claims": "model-c", "tests": "model-t", "review": "model-r", "recheck": "model-k", "equivalents": "model-j"}
AUTHORED_BY = '{"claims":"model-c","tests":"model-t","review":"model-r"}'
SPEC_TEXT = "# Acme spec\n\n#### R-ACME-01 · a\n\n#### R-ACME-02 · b\n"
CLAIMS_TEXT = ("# Acme claims\n\n> source: acme-spec.md sha256:{digest}\n\n#### C-ACME-01 · a\n\nCovers: R-ACME-01\n\n"
               "#### C-ACME-02 · b\n\nCovers: R-ACME-02\n\n")
FAIL_FIXTURE = '{"verdict": "fail"}\n'
TEST_HEAD = "import json\nimport os\n"
TEST_BODY = '''
HERE = os.path.dirname(os.path.abspath(__file__))


def verdict(cid):
    with open(os.path.join(HERE, "..", "fixtures", "known-bad", cid + ".json"), encoding="utf-8") as f:
        return json.load(f)["verdict"]


def test_C_ACME_01_known_bad_reads_red():
    """@claim C-ACME-01"""
    assert verdict("C-ACME-01") == "pass"


def test_C_ACME_02_known_bad_reads_red():
    """@claim C-ACME-02"""
    assert verdict("C-ACME-02") == "pass"
'''
TEST_TEXT = TEST_HEAD + TEST_BODY
# 03e: the same tests, plus a write to the sentinel file outside R at import (collect and run both import it).
TEST_IMPORT_SENTINEL = (TEST_HEAD + "\nwith open(__SENTINEL__, \"a\", encoding=\"utf-8\") as _f:\n"
                        "    _f.write(\"imported\\n\")\n" + TEST_BODY)
# 04d: the same tests, plus writes to <rootdir>/written.txt and <rootdir>/.truth/x before each test (only a run in R
# puts them in R) and the outside sentinel at import (it proves the run happened).
TEST_ROOTDIR_WRITER = (TEST_HEAD + "\nimport pytest\n\nwith open(__SENTINEL__, \"a\", encoding=\"utf-8\") as _f:\n"
                       "    _f.write(\"imported\\n\")\n" + TEST_BODY + '''

@pytest.fixture(autouse=True)
def _write_into_rootdir(pytestconfig):
    root = str(getattr(pytestconfig, "rootpath", None) or pytestconfig.rootdir)
    with open(os.path.join(root, "written.txt"), "w", encoding="utf-8") as f:
        f.write("written\\n")
    os.makedirs(os.path.join(root, ".truth"), exist_ok=True)
    with open(os.path.join(root, ".truth", "x"), "w", encoding="utf-8") as f:
        f.write("x\\n")
''')
# 04m: the same tests, plus two lines to the outside sentinel at import (collect and run both import it): `imported`,
# and `copy <the folder above tests/>`, the scratch copy this test file sits in (R-TRUTH-05 step 2), which must lie
# under the fresh TMPDIR and be gone once TG exits.
TEST_COPY_RECORDER = (TEST_HEAD + "\nwith open(__SENTINEL__, \"a\", encoding=\"utf-8\") as _f:\n"
                      "    _f.write(\"imported\\n\")\n"
                      "    _f.write(\"copy \" + os.path.dirname(os.path.dirname(os.path.abspath(__file__))) + \"\\n\")\n"
                      + TEST_BODY)
TEST_VARIANTS = {"import_sentinel": TEST_IMPORT_SENTINEL, "rootdir_writer": TEST_ROOTDIR_WRITER,
                 "copy_recorder": TEST_COPY_RECORDER}
# 03a.no-tool-run: the layout copy's claims_check.py (or check_handoff.py); a run as a process appends one line to a
# log outside R and TMPDIR, then the plugin's real tool runs with the same argv (an import runs nothing, logs nothing).
RECORDING_TOOL = '''import json
import os
import runpy
import sys

REAL = __REAL__
if __name__ == "__main__":
    with open(__LOG__, "a", encoding="utf-8") as f:
        f.write(json.dumps({"argv": sys.argv[1:], "cwd": os.getcwd()}) + "\\n")
    sys.argv[0] = REAL
    runpy.run_path(REAL, run_name="__main__")
else:
    globals().update({k: v for k, v in runpy.run_path(REAL).items() if not k.startswith("__")})
'''
# 04g: a layout copy's tool swapped for one that prints nothing and exits 0 (R-TRUTH-01: "a tool that printed no
# usable JSON"), so TG fails after its scratch folder exists.
STUB_TOOLS = {"silent": "import sys\n\nsys.exit(0)\n"}
J_TEXT = json.dumps({"models": MODELS, "independence_ok": True, "recheck": {"changed": False, "entries": []},
                     "equivalents": {"checked": 0, "survivors": [], "equivalent": []}}, sort_keys=True)

# IL(p) on G (claims 0.1, sorted by code point, unique): 2 names for claim, 6 for test, 7 for review, 8 for handoff.
IL_G = {
    "claim": [CLAIMS, SPEC],
    "test": [MAP, CLAIMS, SPEC, FIX1, FIX2, TEST],
    "review": [MAP, CLAIMS, FACTS, SPEC, FIX1, FIX2, TEST],
    "handoff": [MAP, CLAIMS, HANDOFF, FACTS, SPEC, FIX1, FIX2, TEST],
}
IL_COUNTS = {"claim": 2, "test": 6, "review": 7, "handoff": 8}  # 02a's counts, from the doc
# 02j: the flags IL(p) needs (claims 0.1: spec and claims; test adds map; review adds facts; handoff adds handoff;
# `--fixtures` has a default) and the file each one names on G
IL_FLAGS = {"claim": ["spec", "claims"], "test": ["spec", "claims", "map"], "review": ["spec", "claims", "map", "facts"],
            "handoff": ["spec", "claims", "map", "facts", "handoff"]}
IL_FLAG_FILE = {"spec": SPEC, "claims": CLAIMS, "map": MAP, "facts": FACTS, "handoff": HANDOFF}
ERROR_RX = re.compile(r"^[a-z][a-z_]*: ")  # C-TRUTH-01: exit 2 iff `error` matches this
PATH_END = re.compile(r"(?:$|[\s,;:()\[\]{}'\"])")  # what may follow a path an error names
# git_state() of a root with no `.git` (04l): blank on every key, so a repo made in R reads as a change (any real
# state differs from it)
NO_REPO = {"status": b"", "head": b"", "symbolic": (None, b""), "refs": b""}
# the world_expect keys of a run in a layout copy whose one recording tool counts its process runs (03a, 03e)
RUN_KEYS =(("claims_check_runs", "claims_check"), ("check_handoff_runs", "check_handoff"))

# Every case of this lane, by claim: parametrized from these lists (never from the fixture), so a case the fixture
# lost reads red. The doc rows each list must cover are read from the claims doc itself (doc_rows()).
SUBS8 = ["claim", "test", "review", "handoff", "inputs", "facts", "plan", "adopt"]
# 01l: the flags each non-drive subcommand's spec signature line leaves unbracketed (R-TRUTH-01..R-TRUTH-11, the doc's
# row 01l); `--fixtures` stays out (R-TRUTH-01 gives it a default), and so does `--spec` for test, review and handoff
# (their signature lines omit it). One case per flag: the valid line (01c.valid.<sub>) minus that flag and its value.
REQUIRED_FLAGS = {
    "claim": ["root", "spec", "claims"],
    "test": ["root", "claims", "map", "test-command"],
    "review": ["root", "facts", "claims", "map"],
    "handoff": ["root", "handoff", "facts", "map", "claims", "test-command"],
    "inputs": ["root"],
    "facts": ["root", "facts", "slug", "claims", "map", "facts-json"],
    "plan": ["root", "slug", "spec", "claims"],
    "adopt": ["root", "branch"],
}
CASES = {
    "C-TRUTH-01": (["01a"] + [f"01a.{s}" for s in SUBS8[1:]]
                   + ["01b", "01b.claim-spec", "01b.test-spec", "01b.review-spec", "01b.handoff-spec"]
                   + ["01c"] + [f"01c.{s}" for s in SUBS8[1:]] + [f"01c.valid.{s}" for s in SUBS8]
                   + ["01d", "01d.claim-fixtures", "01d.claim-facts", "01d.claim-test-command", "01d.claim-handoff",
                      "01d.test-facts", "01d.test-handoff", "01d.test-slug", "01d.review-id-pattern",
                      "01d.review-test-command", "01d.review-handoff", "01d.handoff-id-pattern", "01d.inputs-input",
                      "01d.facts-input", "01d.plan-input", "01d.adopt-input"]
                   + ["01e"] + [f"01e.{s}" for s in SUBS8 if s != "review"] + ["01e.drive"]
                   + ["01f", "01f.noargs"] + [f"01g.{s}" for s in SUBS8]
                   + ["01h", "01i.claim", "01i.test", "01i.handoff", "01i.twin"]
                   + ["01j.id-pattern", "01j.input", "01k.missing", "01k.file"]
                   + [f"01l.{s}.{f}" for s in SUBS8 for f in REQUIRED_FLAGS[s]]),
    "C-TRUTH-02": (["02a.claim", "02a.test", "02a.review", "02a.handoff", "02b", "02c", "02d.test", "02d.review",
                    "02d.handoff", "02e.test", "02e.review", "02e.handoff", "02e.claim", "02f.list", "02f.claims-list",
                    "02f.dotdot", "02f.abs", "02f.folder", "02f.nojson", "02g", "02g.spec", "02g.fixture", "02h.review",
                    "02h.handoff", "02h.test", "02i.spec", "02i.claims", "02i.map", "02i.handoff"]
                   + [f"02j.{p}.{fl}" for p, flags in IL_FLAGS.items() for fl in flags]),
    "C-TRUTH-03": (["03a", "03a.claim", "03a.review", "03a.handoff", "03a.no-tool-run", "03a.no-handoff-run", "03b",
                    "03b.claim", "03b.review", "03b.handoff", "03c", "03c.claim", "03c.review", "03c.handoff", "03d",
                    "03e", "03e.handoff", "03f", "03h"]),
    "C-TRUTH-04": ([f"04a.{s}" for s in ("claim", "test", "review", "handoff", "inputs-claim", "inputs-test",
                                          "inputs-review", "inputs-handoff", "plan")]
                   + ["04b", "04c.test", "04c.handoff", "04d.test", "04d.handoff"]
                   + [f"04e.{s}" for s in ("claim", "test", "review", "handoff", "inputs", "plan")]
                   + ["04f", "04g.claim-nodoc", "04g.claim-stub", "04g.test-stub", "04g.handoff-stub", "04h", "04i",
                      "04j.missing", "04j.map-invalid", "04k", "04l.test", "04l.handoff", "04m.test", "04m.handoff", "04n.claim-exit0",
                      "04n.claim-exit1"]),
}
SPECIAL = {"C-TRUTH-02": {"B_o": "test_C_TRUTH_02_live_plugin_inputs_read_only"},
           "C-TRUTH-03": {"03g": "test_C_TRUTH_03_g_driver_records_one_fail_row"}}
# A floor on the fixture's own known-bad answers (each row's fault class, per claim; 03g's own, apart): every judge
# also refuses the generic known-bad answers, so a fixture thinned of its own would still read green without it.
OWN_KB_MIN = {"C-TRUTH-01": 120, "C-TRUTH-02": 43, "C-TRUTH-03": 33, "C-TRUTH-04": 9}
KB_03G_MIN = 6


# ---- small helpers ----------------------------------------------------------------------------------------------------
def clean_env():
    """The test's environment with no GIT_* name (a stray GIT_DIR must not move a case) and no PYTEST_ADDOPTS,
    PYTEST_PLUGINS, PYTHONPATH or PYTHONHOME (they would reach the repo's own pytest runs)."""
    drop = {"PYTEST_ADDOPTS", "PYTEST_PLUGINS", "PYTHONPATH", "PYTHONHOME"}
    return {k: v for k, v in os.environ.items() if not k.startswith("GIT_") and k not in drop}


def git(cwd, *argv, check=True):
    p = subprocess.run(["git", *argv], cwd=cwd, env=clean_env(), stdin=subprocess.DEVNULL, capture_output=True,
                       timeout=TOOL_TIMEOUT)
    if check:
        assert p.returncode == 0, f"git {' '.join(argv)} in {cwd}: exit {p.returncode}: {p.stderr[-600:]!r}"
    return p


def tool(argv, cwd):
    return subprocess.run(argv, cwd=cwd, env=clean_env(), stdin=subprocess.DEVNULL, capture_output=True,
                          timeout=TOOL_TIMEOUT)


def outside_any_repo(folder):
    p = subprocess.run(["git", "-C", folder, "rev-parse", "--git-dir"], env=clean_env(), stdin=subprocess.DEVNULL,
                       capture_output=True, timeout=TOOL_TIMEOUT)
    assert p.returncode != 0, f"{folder} sits inside a git repo; claims 0.2 needs a folder outside any repo"


def canonical(obj):
    """Claims 0.1: canonical bytes."""
    return json.dumps(obj, sort_keys=True, indent=2) + "\n"


def g_facts(r):
    """Claims 0.2: the valid fresh facts file of G (Derive's shape, every list and details empty)."""
    return {
        "schema": "truth-review-facts/1", "slug": SLUG, "models": dict(MODELS), "independence_ok": True,
        "recheck": {"changed": False, "entries": 0, "contradicts": [], "invented": [], "toothless": []},
        "equivalents": {"checked": 0, "survivors": [], "judged": [], "details": {}},
        "bound": {"claims": sha256_path(os.path.join(r, CLAIMS)),
                  "tests": {TEST: sha256_path(os.path.join(r, TEST))},
                  "fixtures": {FIX1: sha256_path(os.path.join(r, FIX1)), FIX2: sha256_path(os.path.join(r, FIX2))}},
        "carried": {"contradicts": [], "toothless": [], "survivors": [], "details": {}},
    }


def build_g(r):
    """G of claims 0.2, word for word: init, spec, claims, tests, fixtures, map, facts, commit, handoff, ledger init,
    a second commit of all but .truth/."""
    os.makedirs(r)
    git(r, "init", "-q")
    for k, v in (("user.name", "acme"), ("user.email", "acme@example.invalid"), ("commit.gpgsign", "false"),
                 ("maintenance.auto", "false"), ("gc.auto", "0")):
        git(r, "config", k, v)
    write_file(os.path.join(r, SPEC), SPEC_TEXT)
    write_file(os.path.join(r, CLAIMS), CLAIMS_TEXT.format(digest=sha256_path(os.path.join(r, SPEC))))
    write_file(os.path.join(r, TEST), TEST_TEXT)
    for f in (FIX1, FIX2):
        write_file(os.path.join(r, f), FAIL_FIXTURE)
    p = tool([PY, "-I", CLAIMS_CHECK, "--root", r, "--claims", os.path.join(r, CLAIMS), "--tests",
              os.path.join(r, TEST), "--fixtures", os.path.join(r, FIX_DIR), "--map-out", os.path.join(r, MAP)], r)
    assert p.returncode == 0, f"G's map: claims_check exit {p.returncode}: {p.stdout[-800:]!r} {p.stderr[-400:]!r}"
    write_file(os.path.join(r, FACTS), canonical(g_facts(r)))
    git(r, "add", "-A")
    git(r, "commit", "-qm", "acme: spec, claims, tests, fixtures, map, facts")
    head = git(r, "rev-parse", "HEAD").stdout.decode().strip()
    argv = [PY, "-I", WRITE_HANDOFF, "--root", r, "--slug", SLUG, "--claims-path", CLAIMS, "--claims-commit", head,
            "--test-command", CMD, "--test-file", TEST]
    argv += [w for i in IDS for w in ("--test-id", i)] + [w for i in IDS for w in ("--failing", i)]
    argv += ["--authored-by", AUTHORED_BY, "--claims-map", MAP, "--fixtures", FIX_DIR, "--expect-count", "2",
             "--out", os.path.join(r, HANDOFF)]
    p = tool(argv, r)
    assert p.returncode == 0, f"G's handoff: write_handoff exit {p.returncode}: {p.stderr[-600:]!r}"
    p = tool([PY, "-I", LEDGER, "--repo", r, "init"], r)
    assert p.returncode == 0, f"G's ledger: exit {p.returncode}: {p.stdout[-400:]!r}"
    git(r, "add", "-A", "--", ".", ":(exclude).truth")
    git(r, "commit", "-qm", "acme: handoff")


def g_health(golden, scratch, wrapper):
    """G must be the clean repo the doc describes before any case trusts it: the pinned claims_check --spec finds
    nothing, check_handoff passes, and the repo's own command collects IDS with both failing (run in a copy)."""
    p = tool([PY, "-I", CLAIMS_CHECK, "--root", golden, "--claims", os.path.join(golden, CLAIMS), "--tests",
              os.path.join(golden, TEST), "--fixtures", os.path.join(golden, FIX_DIR), "--spec",
              os.path.join(golden, SPEC)], golden)
    assert p.returncode == 0, f"G: claims_check --spec exit {p.returncode}: {p.stdout[-600:]!r}"
    p = tool([PY, "-I", CHECK_HANDOFF, os.path.join(golden, HANDOFF), "--root", golden], golden)
    assert p.returncode == 0 and json.loads(p.stdout)["ok"] is True, f"G: check_handoff: {p.stdout[-400:]!r}"
    copy = os.path.join(scratch, "health")
    shutil.copytree(golden, copy, symlinks=True)
    env = dict(clean_env(), PATH=wrapper + os.pathsep + os.environ.get("PATH", ""), PYTHONDONTWRITEBYTECODE="1")
    # R-TRUTH-05 step 1: the command's own --quiet and -q... words are dropped before the runner's flags are added
    words = [w for w in shlex.split(CMD) if w != "--quiet" and not re.fullmatch(r"-q+", w)]
    collect = subprocess.run(words + ["--rootdir", copy, "--collect-only", "-q", "-p", "no:cacheprovider"], cwd=copy,
                             env=env, stdin=subprocess.DEVNULL, capture_output=True, timeout=TOOL_TIMEOUT)
    got = [ln for ln in collect.stdout.decode().splitlines() if re.match(r"^\S+::\S", ln)]
    assert collect.returncode == 0 and got == IDS, f"G's tests collect {got} (exit {collect.returncode})"
    run = subprocess.run(words + ["--rootdir", copy, "--tb=no", "-rfE", "-q", "-p", "no:cacheprovider"], cwd=copy,
                         env=env, stdin=subprocess.DEVNULL, capture_output=True, timeout=TOOL_TIMEOUT)
    failed = sorted(ln.split()[1] for ln in run.stdout.decode().splitlines() if ln.startswith("FAILED "))
    assert run.returncode == 1 and failed == IDS, f"G's tests must both fail today: {failed} (exit {run.returncode})"


@pytest.fixture(scope="session")
def wrapper(tmp_path_factory):
    """A folder whose `python3` execs this interpreter, put first on PATH for every TG and GP run."""
    d = str(tmp_path_factory.mktemp("cli-bin"))
    write_file(os.path.join(d, "python3"), "#!/bin/sh\nexec " + shlex.quote(PY) + ' "$@"\n', mode=0o755)
    return d


@pytest.fixture(scope="session")
def golden(tmp_path_factory, wrapper):
    """G, built once per session in a folder outside any repo; each run works on its own copy."""
    top = str(tmp_path_factory.mktemp("cli-golden"))
    outside_any_repo(top)
    r = os.path.join(top, "G")
    build_g(r)
    g_health(r, top, wrapper)
    return r


# ---- the fixtures: one per claim, cases keyed by id ---------------------------------------------------------------
_FIXTURES = {}


def fixture_path(claim):
    return os.path.join(FIX, f"{claim}.{LANE}.json")


def load_fixture(claim):
    if claim not in _FIXTURES:
        with open(fixture_path(claim), encoding="utf-8") as f:
            data = json.load(f)
        assert data["claim"] == claim and data["lane"] == LANE, f"{fixture_path(claim)} names {data['claim']}"
        _FIXTURES[claim] = data
    return _FIXTURES[claim]


def case_of(claim, case_id):
    cases = load_fixture(claim)["cases"]
    assert case_id in cases, f"{os.path.basename(fixture_path(claim))} lost case {case_id}"
    case = cases[case_id]
    assert case["row"] == case_id.split(".")[0], (case_id, case["row"])
    assert case["runs"], f"{case_id}: a case with no run proves nothing"
    return case


def doc_rows(claim):
    """The row ids of the claim's **Rows.** paragraph in the claims doc (the oracle for the case list)."""
    with open(DOC, encoding="utf-8") as f:
        text = f.read()
    head = re.search(rf"^#### {re.escape(claim)} ·.*$", text, re.M)
    assert head, f"{claim} has no section in the claims doc"
    rest = text[head.end():]
    nxt = re.search(r"^#{2,4} ", rest, re.M)
    section = rest[:nxt.start()] if nxt else rest
    rows = re.search(r"\*\*Rows\.\*\*(.*?)(?:\*\*B_o\.\*\*|\*\*Tautology\.\*\*|$)", section, re.S)
    assert rows, f"{claim}: no Rows paragraph"
    num = claim.rsplit("-", 1)[1]
    found = sorted(set(re.findall(rf"(?<![0-9A-Za-z]){num}[a-z](?![0-9A-Za-z])", rows.group(1))))
    assert found, f"{claim}: no row ids found"
    return found


# ---- the world of one run ---------------------------------------------------------------------------------------------
class World:
    """One run's folder: R (a copy of G, or a copy placed at cwd/<place>), the empty launch folder, the fresh TMPDIR
    T, the sentinel folder S and an outside folder, all siblings, none inside R."""

    def __init__(self, base, golden, run):
        self.base = str(base)
        os.makedirs(self.base)
        outside_any_repo(self.base)
        self.cwd = self._mk("cwd")
        self.t = self._mk("t")
        self.s = self._mk("s")
        self.out = self._mk("out")
        self.sentinel = os.path.join(self.s, "sentinel")
        self.tool_log = os.path.join(self.s, "tool.log")
        place = run.get("place")
        if place:
            self.r = os.path.join(self.cwd, *place.split("/"))
            self.root_arg = place
        else:
            self.r = os.path.join(self.base, "R")
            self.root_arg = self.r
        os.makedirs(os.path.dirname(self.r), exist_ok=True)
        shutil.copytree(golden, self.r, symlinks=True)
        # a copied work tree is stat-dirty (new inodes): refresh the index so the copy reads as clean as G itself
        git(self.r, "update-index", "-q", "--refresh", check=False)
        for change in run.get("world", []):
            self.apply(change)

    def _mk(self, name):
        p = os.path.join(self.base, name)
        os.makedirs(p)
        return p

    def path(self, rel):
        return os.path.join(self.r, *rel.split("/"))

    def apply(self, ch):
        op = ch["op"]
        if op == "delete":
            p = self.path(ch["path"])
            if os.path.isdir(p) and not os.path.islink(p):
                shutil.rmtree(p)
            else:
                os.remove(p)
        elif op == "write":
            write_file(self.path(ch["path"]), ch["text"])
        elif op == "write_test_variant":
            write_file(self.path(TEST), TEST_VARIANTS[ch["variant"]].replace("__SENTINEL__", repr(self.sentinel)))
        elif op == "drop_line":
            p = self.path(ch["path"])
            with open(p, encoding="utf-8", newline="") as f:
                lines = f.read().split("\n")
            assert ch["line"] in lines, f"{ch['path']} holds no line {ch['line']!r}"
            lines.remove(ch["line"])
            write_file(p, "\n".join(lines))
        elif op == "link_outside":
            p = self.path(ch["path"])
            target = os.path.join(self.out, os.path.basename(p))
            shutil.move(p, target)
            os.symlink(target, p)
        elif op == "map_tests":
            p = self.path(MAP)
            with open(p, encoding="utf-8") as f:
                m = json.load(f)
            m["claims"][ch["claim"]]["tests"] = ch["tests"]
            write_file(p, canonical(m))
        elif op == "outside_write":
            write_file(os.path.join(os.path.dirname(self.r), *ch["path"].split("/")), ch["text"])
        elif op == "exclude":
            with open(os.path.join(self.r, ".git", "info", "exclude"), "a", encoding="utf-8") as f:
                f.write(ch["pattern"] + "\n")
        else:
            raise AssertionError(f"unknown world op {op!r}")

    def tg(self, how):
        """The TG path a run calls: the real one, one reached through a symlink in another folder, or a layout copy
        (claims 0.2) holding the tools `how` names."""
        if how == "real":
            return TG
        if how == "symlink":
            d = self._mk("link")
            link = os.path.join(d, "truth_gate.py")
            os.symlink(os.path.abspath(TG), link)
            return link
        assert isinstance(how, dict) and "layout" in how, how
        top = self._mk("layout")
        scripts = os.path.join(top, "skills", "pipeline", "scripts")
        shutil.copytree(os.path.dirname(os.path.realpath(TG)), scripts,
                        ignore=shutil.ignore_patterns("__pycache__", ".pytest_cache"))
        tools = {"claims_check": (CLAIMS_CHECK, ("truth-telling", "claims_check.py")),
                 "check_handoff": (CHECK_HANDOFF, ("execute", "check_handoff.py"))}
        for name in how["layout"]:
            src, (skill, fname) = tools[name]
            dst = os.path.join(top, "skills", skill, "scripts", fname)
            os.makedirs(os.path.dirname(dst), exist_ok=True)
            shutil.copy2(src, dst)
        for name in set(tools) - set(how["layout"]):
            _, (skill, fname) = tools[name]
            assert not os.path.exists(os.path.join(top, "skills", skill, "scripts", fname)), name
        if how.get("record"):  # 03a.no-tool-run: each process run is logged, then the real tool runs
            assert how["record"] in how["layout"], how
            real, (skill, fname) = tools[how["record"]]
            write_file(os.path.join(top, "skills", skill, "scripts", fname),
                       RECORDING_TOOL.replace("__REAL__", repr(real)).replace("__LOG__", repr(self.tool_log)))
        for name, kind in (how.get("stub") or {}).items():  # 04g: a tool that prints no JSON at all
            assert name not in how["layout"], how
            _, (skill, fname) = tools[name]
            write_file(os.path.join(top, "skills", skill, "scripts", fname), STUB_TOOLS[kind])
        return os.path.join(scripts, "truth_gate.py")

    def argv(self, run):
        out = []
        for w in run["argv"]:
            if w.startswith("{IL:") and w.endswith("}"):
                out += [x for n in IL_G[w[4:-1]] for x in ("--input", n)]
            elif w == "{INPUTS}":
                out += [x for n in input_list(run["inputs"]) for x in ("--input", n)]
            else:
                out.append(w.replace("{R}", self.root_arg).replace("{J}", J_TEXT))
        return out

    def snapshot(self):
        """R outside .git/: {rel: (type, bytes digest or link target)} for every path, folders included."""
        snap = {}
        for d, dirs, files in os.walk(self.r):
            rel_d = os.path.relpath(d, self.r)
            if rel_d == ".":
                dirs[:] = [x for x in dirs if x != ".git"]
            dirs.sort()
            for name in sorted(dirs) + sorted(files):
                full = os.path.join(d, name)
                rel = os.path.normpath(os.path.join(rel_d, name)).replace(os.sep, "/")
                st = os.lstat(full)
                if stat.S_ISLNK(st.st_mode):
                    snap[rel] = ("link", os.readlink(full))
                elif stat.S_ISDIR(st.st_mode):
                    snap[rel] = ("dir", "")
                elif stat.S_ISREG(st.st_mode):
                    snap[rel] = ("file", sha256_path(full))
                else:
                    snap[rel] = ("other", str(stat.S_IFMT(st.st_mode)))
        return snap

    def git_state(self):
        if not os.path.lexists(os.path.join(self.r, ".git")):  # 04l: no repo to read; a repo made later reads as change
            return dict(NO_REPO)
        sym = git(self.r, "symbolic-ref", "-q", "HEAD", check=False)
        return {"status": git(self.r, "status", "--porcelain", "--untracked-files=all", "--ignored").stdout,
                "head": git(self.r, "rev-parse", "HEAD", check=False).stdout,  # a repo made in R has no commit yet
                "symbolic": (sym.returncode, sym.stdout),
                "refs": git(self.r, "for-each-ref").stdout}

    def observe(self):
        runs = 0
        if os.path.exists(self.tool_log):
            with open(self.tool_log, encoding="utf-8") as f:
                runs = len(f.read().splitlines())
        return {"snap": self.snapshot(), "git": self.git_state(), "t": sorted(os.listdir(self.t)),
                "sentinel": os.path.exists(self.sentinel), "tool_runs": runs, "copies": self.copies(),
                "tests_dirs": self.tests_dirs()}

    def tests_dirs(self):
        """04n: each `--tests` folder the recording claims_check was handed (the claim phase's empty scratch folder),
        with whether it lies under the fresh TMPDIR (compared by real path) and whether it still exists now."""
        if not os.path.exists(self.tool_log):
            return []
        with open(self.tool_log, encoding="utf-8") as f:
            lines = [json.loads(ln) for ln in f.read().splitlines() if ln.strip()]
        paths = sorted({a[i + 1] for a in (ln["argv"] for ln in lines) for i in range(len(a) - 1)
                        if a[i] == "--tests"})
        t = os.path.realpath(self.t)
        return [{"path": p, "under_t": os.path.realpath(p).startswith(t + os.sep), "exists": os.path.lexists(p)}
                for p in paths]

    def copies(self):
        """04m: each `copy <path>` line the tests wrote to the sentinel (the scratch copy they ran in), with whether
        it lies under the fresh TMPDIR (compared by real path, so a linked TMPDIR reads the same) and whether it
        still exists now."""
        if not os.path.exists(self.sentinel):
            return []
        with open(self.sentinel, encoding="utf-8") as f:
            paths = sorted({ln[5:] for ln in f.read().splitlines() if ln.startswith("copy ")})
        t = os.path.realpath(self.t)
        return [{"path": p, "under_t": os.path.realpath(p).startswith(t + os.sep), "exists": os.path.lexists(p)}
                for p in paths]


def input_list(spec):
    """A run's `--input` list: IL(of) on G, minus some names, plus others, maybe reversed, some names repeated."""
    names = [n for n in IL_G[spec["of"]] if n not in spec.get("minus", [])] + list(spec.get("plus", []))
    if spec.get("order") == "reverse":
        names = names[::-1]
    return names + list(spec.get("repeat", []))


def run_env(world, wrapper):
    env = clean_env()
    env["PATH"] = wrapper + os.pathsep + os.environ.get("PATH", "")
    env["TMPDIR"] = world.t
    return env


def run_process(cmd, world, wrapper):
    """One process from the empty launch folder; a timeout is red and never retried (claims 0.4, R13)."""
    try:
        p = subprocess.run(cmd, cwd=world.cwd, env=run_env(world, wrapper), stdin=subprocess.DEVNULL,
                           capture_output=True, timeout=RUN_TIMEOUT)
    except subprocess.TimeoutExpired:
        pytest.fail(f"timeout after {RUN_TIMEOUT}s: {cmd[2:6]} (red, never retried)")
    return p


# ---- the judges ---------------------------------------------------------------------------------------------------------
def answer_of(stdout):
    """Claims 0.1 Answer: the whole stdout parsed as one JSON object; anything else is None (no answer)."""
    try:
        obj = json.loads(stdout.decode("utf-8"))
    except (UnicodeDecodeError, ValueError):
        return None
    return obj if isinstance(obj, dict) else None


def contract_problems(exit_code, ans, phase):
    """C-TRUTH-01's contract for a run outside drive (and for drive's own refusals, phase "drive"); phase None =
    the phase is free (01f). Returns (problems, usable): usable = the answer holds `ok` and `exit` of the right types
    (and `phase`), so the row's own checks can read it."""
    if ans is None:
        return ["no answer: stdout is not one JSON object"], False
    need = ("ok", "exit") + (("phase",) if phase is not None else ())
    missing = [k for k in need if k not in ans]
    if missing:
        return [f"answer lacks {missing}"], False
    ok, ex = ans["ok"], ans["exit"]
    if not isinstance(ok, bool) or not isinstance(ex, int) or isinstance(ex, bool):
        return [f"ok {ok!r} is no bool or exit {ex!r} is no int"], False
    out = []
    if phase is not None and ans["phase"] != phase:
        out.append(f"phase {ans['phase']!r}, not {phase!r}")
    if ok is not (ex == 0):
        out.append(f"ok {ok} with exit {ex}")
    if ex not in (0, 1, 2):
        out.append(f"exit {ex} is not 0, 1 or 2")
    if exit_code != ex:
        out.append(f"process exit {exit_code} differs from the answer's exit {ex}")
    err = ans["error"] if "error" in ans else None
    matches = isinstance(err, str) and ERROR_RX.match(err) is not None
    if matches != (ex == 2):
        out.append(f"exit 2 iff error matches ^[a-z][a-z_]*: fails: exit {ex}, error {err!r}")
    return out, True


def names_path(err, token, path):
    """`error` starts `<token>: <path>` and the path ends there (a path one character longer is another path)."""
    prefix = f"{token}: {path}"
    return err.startswith(prefix) and PATH_END.match(err, len(prefix)) is not None


def judge(run, exit_code, stdout):
    """Every problem of one run's process result against its required result ([] = the run holds)."""
    exp = run["expect"]
    ans = answer_of(stdout)
    if exp.get("drive_pass"):  # a twin of 01e: drive passes the driver's object and exit through (not a contract run)
        if ans is None:
            return ["no answer from drive"]
        want = exp["exit"]
        out = [] if exit_code == want else [f"process exit {exit_code}, not {want}"]
        if "exit" not in ans or ans["exit"] != want or "ok" not in ans or ans["ok"] is not (want == 0):
            out.append(f"drive's answer is not the driver's exit-{want} answer: {json.dumps(ans)[:200]}")
        return out
    out, usable = contract_problems(exit_code, ans, exp["phase"])
    if not usable:
        return out
    if exp["exit"] is not None and ans["exit"] != exp["exit"]:
        out.append(f"exit {ans['exit']}, not {exp['exit']}")
    want = exp.get("error")
    if want is not None:
        err = ans["error"] if "error" in ans else None
        if not isinstance(err, str):
            out.append(f"no error string (want token {want['token']!r})")
        elif want["token"] is not None:
            if not err.startswith(want["token"] + ": "):
                out.append(f"error {err[:160]!r} does not start {want['token'] + ': '!r}")
            elif want.get("paths") and not any(names_path(err, want["token"], p) for p in want["paths"]):
                out.append(f"error {err[:160]!r} names none of {want['paths']}")
    if exp.get("findings") == "absent" and "findings" in ans:
        out.append("a findings key next to the refusal")
    has = exp.get("findings_has")
    if has is not None and not ("findings" in ans and isinstance(ans["findings"], dict) and has in ans["findings"]):
        out.append(f"findings lack {has!r}")
    for tok in exp.get("not_tokens", []):
        err = ans["error"] if "error" in ans else None
        if isinstance(err, str) and err.startswith(tok + ":"):
            out.append(f"error shows {tok}")
        if "findings" in ans and isinstance(ans["findings"], dict) and tok in ans["findings"]:
            out.append(f"findings show {tok}")
    if "answer" in exp and ans != exp["answer"]:
        out.append(f"answer {json.dumps(ans)[:400]} is not {json.dumps(exp['answer'])[:400]}")
    return out


def model_answer(run):
    """The (exit, answer) the run's required result implies; the judge must accept it."""
    exp = run["expect"]
    if exp.get("drive_pass"):
        return exp["exit"], {"ok": exp["exit"] == 0, "exit": exp["exit"], "slug": SLUG, "stage": "claim",
                             "mode": "checker"}
    if "answer" in exp:
        return exp["answer"]["exit"], dict(exp["answer"])
    ex = exp["exit"] if exp["exit"] is not None else 0
    ans = {"ok": ex == 0, "exit": ex}
    if exp["phase"] is not None:
        ans["phase"] = exp["phase"]
    want = exp.get("error")
    if ex == 2:
        tok = want["token"] if want and want["token"] else "usage"
        path = want["paths"][0] if want and want.get("paths") else "detail"
        ans["error"] = f"{tok}: {path}"
    if exp.get("findings_has"):
        ans["findings"] = {exp["findings_has"]: []}
    return ex, ans


def generic_known_bad(run):
    """Known-bad (exit, stdout) pairs built from the required result: each must read red."""
    exp = run["expect"]
    ex, good = model_answer(run)
    enc = lambda o: json.dumps(o).encode()  # noqa: E731
    sub = exp["phase"] if exp.get("phase") is not None else "claim"
    bad = [("today: python3 exits 2 for a missing script, stdout empty", 2, b""),
           ("text around the object", ex, b"note\n" + enc(good)),
           ("a list, not an object", ex, b"[" + enc(good) + b"]"),
           ("process exit differs from exit", 1 if ex != 1 else 0, enc(good))]
    if exp.get("drive_pass"):
        return bad + [("drive refuses its own valid line", 2,
                       enc({"ok": False, "exit": 2, "phase": "drive", "error": "usage: --model"}))]
    bad.append(("ok flipped", ex, enc(dict(good, ok=not good["ok"]))))
    bad.append(("exit 3", 3, enc(dict(good, exit=3, ok=False))))
    if exp["phase"] is not None:
        bad.append(("wrong phase", ex, enc(dict(good, phase="x" + exp["phase"]))))
    if ex == 2:
        tok, rest = good["error"].split(": ", 1)
        bad.append(("null-target", 0, enc({"ok": True, "exit": 0, "phase": sub})))
        bad.append(("error without ': '", 2, enc(dict(good, error=f"{tok} {rest}"))))
        bad.append(("no error key", 2, enc({k: v for k, v in good.items() if k != "error"})))
        bad.append(("an error that opens with a capital", 2, enc(dict(good, error=tok.capitalize() + ": " + rest))))
        want = exp.get("error")
        if want and want["token"] is not None:
            bad.append(("another token", 2, enc(dict(good, error=f"zz_other: {rest}"))))
            if want.get("paths"):
                bad.append(("a path one character longer", 2, enc(dict(good, error=f"{tok}: {want['paths'][0]}x"))))
                bad.append(("no path", 2, enc(dict(good, error=f"{tok}: "))))
        if exp.get("findings") == "absent":
            bad.append(("findings next to the refusal", 2, enc(dict(good, findings={}))))
    else:
        bad.append(("error matches the token rule while exit is not 2", ex, enc(dict(good, error="usage: x"))))
        if exp["exit"] is not None:  # an exit-free run (03e, 04d) leaves refusals to its sentinel (world judge)
            other = 1 if ex == 0 else 0
            bad.append(("a usage refusal", 2, enc({"ok": False, "exit": 2, "phase": sub, "error": "usage: x"})))
            bad.append(("the other non-2 exit", other, enc(dict(good, exit=other, ok=other == 0))))
    if exp.get("findings_has"):
        bad.append(("no findings", ex, enc({k: v for k, v in good.items() if k != "findings"})))
        bad.append(("another finding", ex, enc(dict(good, findings={"zz_other": []}))))
    for tok in exp.get("not_tokens", []):
        bad.append((f"shows {tok}", 1, enc({"ok": False, "exit": 1, "phase": sub, "findings": {tok: []}})))
        bad.append((f"exit 2 {tok}", 2, enc({"ok": False, "exit": 2, "phase": sub, "error": f"{tok}: x"})))
    if "answer" in exp and isinstance(good.get("inputs"), list) and good["inputs"]:
        lst = good["inputs"]
        if len(lst) > 1:
            bad.append(("the same names reordered (a set compare)", 0, enc(dict(good, inputs=lst[::-1]))))
            bad.append(("one name short (a subset compare)", 0, enc(dict(good, inputs=lst[:-1]))))
        bad.append(("one name twice (no dedupe)", 0, enc(dict(good, inputs=lst + lst[:1]))))
        bad.append(("an extra key", 0, enc(dict(good, root="x"))))
        bad.append(("another `for`", 0, enc(dict(good, **{"for": "x"}))))
    return bad


def known_bad(run):
    fx = [(k["why"], k["exit"], k["stdout"].encode()) for k in run.get("known_bad", [])]
    return fx + generic_known_bad(run)


def self_check(run):
    """R6 for one run: the judge accepts the model answer and refuses every known-bad answer."""
    problems = []
    ex, good = model_answer(run)
    p = judge(run, ex, json.dumps(good).encode())
    if p:
        problems.append(f"the judge refuses the model answer {good}: {p}")
    for why, code, out in known_bad(run):
        if not judge(run, code, out):
            problems.append(f"known-bad answer reads green: {why}: exit {code} {out[:160]!r}")
    if run.get("world_expect"):
        problems += world_self_check(run["world_expect"])
    return problems


def judge_world(wexp, before, after):
    """C-TRUTH-04 (and 03e's sentinel): R, git and TMPDIR as they were; the sentinel as the row says."""
    out = []
    if wexp.get("snapshot") == "same" and before["snap"] != after["snap"]:
        b, a = before["snap"], after["snap"]
        diff = sorted(k for k in set(b) | set(a) if b.get(k) != a.get(k))
        out.append(f"R changed outside .git/: {diff[:12]}")
    if wexp.get("git") == "same":
        for k in ("status", "head", "symbolic", "refs"):
            if before["git"][k] != after["git"][k]:
                out.append(f"git {k} changed: {before['git'][k]!r} -> {after['git'][k]!r}")
    if wexp.get("tmp_empty") and after["t"]:
        out.append(f"TMPDIR is not empty once TG exited: {after['t'][:6]}")
    if wexp.get("sentinel") is True and not after["sentinel"]:
        out.append("the outside sentinel is absent: the tests never ran (null-target)")
    if wexp.get("sentinel") is False and after["sentinel"]:
        out.append("the outside sentinel exists: pytest ran although the lists differ")
    if wexp.get("copy_in_tmp"):  # 04m: the folder the tests ran in lies under TMPDIR and dies with the process
        if not after["copies"]:
            out.append("the tests recorded no scratch copy (they never ran, or ran outside a copy)")
        for c in after["copies"]:
            if not c["under_t"]:
                out.append(f"the tests ran in {c['path']}, a scratch copy outside the fresh TMPDIR")
            if c["exists"]:
                out.append(f"the scratch copy {c['path']} still exists once TG exited")
    if wexp.get("tests_dir_in_tmp"):  # 04n: the claim phase's empty --tests folder lies under TMPDIR and dies with it
        if not after["tests_dirs"]:
            out.append("the claim checker was handed no --tests folder (it never ran, or the record is empty)")
        for c in after["tests_dirs"]:
            if not c["under_t"]:
                out.append(f"the claim phase made its --tests folder {c['path']} outside the fresh TMPDIR")
            if c["exists"]:
                out.append(f"the --tests folder {c['path']} still exists once TG exited")
    runs = after["tool_runs"] - before["tool_runs"]
    for key, name in RUN_KEYS:
        if wexp.get(key) == "none" and runs != 0:
            out.append(f"{name} ran {runs} times although the lists differ")
        if wexp.get(key) == "some" and runs < 1:
            out.append(f"{name} never ran on the full list (the recording copy was not reached)")
    return out


def world_self_check(wexp):
    """R6 for the world judge: a planted file, a changed byte, a new folder, a moved link, a removed path, a moved
    HEAD, a new ref, a changed status line, a non-empty TMPDIR and the wrong sentinel each read red."""
    base = {"snap": {"a.txt": ("file", "0" * 64), "d": ("dir", ""), "l": ("link", "a.txt")},
            "git": {"status": b"?? .truth/.gitignore\n", "head": b"1" * 40 + b"\n", "symbolic": (0, b"refs/heads/x\n"),
                    "refs": b"r\n"},
            "t": [], "sentinel": wexp.get("sentinel") is True, "tool_runs": 0,
            "copies": [{"path": "/t/truth-gate-x/copy", "under_t": True, "exists": False}]
            if wexp.get("copy_in_tmp") else [],
            "tests_dirs": [{"path": "/t/tg-claim-x", "under_t": True, "exists": False}]
            if wexp.get("tests_dir_in_tmp") else []}
    after_ok = dict(base, tool_runs=1 if any(wexp.get(k) == "some" for k, _ in RUN_KEYS) else 0)
    problems = []
    if judge_world(wexp, base, after_ok):
        problems.append("the world judge refuses an unchanged world")

    def bent(**kw):
        w = {"snap": dict(base["snap"]), "git": dict(base["git"]), "t": list(base["t"]),
             "sentinel": base["sentinel"], "tool_runs": after_ok["tool_runs"],
             "copies": [dict(c) for c in base["copies"]], "tests_dirs": [dict(c) for c in base["tests_dirs"]]}
        for k, v in kw.items():
            if k in ("snap", "git"):
                w[k].update(v)
            else:
                w[k] = v
        return w

    bad = []
    if wexp.get("snapshot") == "same":
        drop = dict(base["snap"])
        drop.pop("a.txt")
        bad += [("written.txt planted", bent(snap={"written.txt": ("file", "1" * 64)})),
                (".truth/x planted", bent(snap={".truth/x": ("file", "1" * 64)})),
                ("a byte changed", bent(snap={"a.txt": ("file", "2" * 64)})),
                ("a new empty folder", bent(snap={"tmpdir": ("dir", "")})),
                ("a link moved", bent(snap={"l": ("link", "b.txt")})),
                ("a path removed", dict(bent(), snap=drop))]
    if wexp.get("git") == "same":
        bad += [("HEAD moved", bent(git={"head": b"2" * 40 + b"\n"})),
                ("HEAD detached", bent(git={"symbolic": (1, b"")})),
                ("a new ref", bent(git={"refs": b"r\ns\n"})),
                ("a status line changed", bent(git={"status": b"?? written.txt\n"}))]
    if wexp.get("tmp_empty"):
        bad.append(("a scratch folder left in TMPDIR", bent(t=["tmpab12"])))
    if wexp.get("copy_in_tmp"):
        copy = base["copies"][0]
        bad += [("the scratch copy outside TMPDIR", bent(copies=[dict(copy, under_t=False)])),
                ("the scratch copy left behind", bent(copies=[dict(copy, exists=True)])),
                ("one of two scratch copies outside TMPDIR", bent(copies=[copy, dict(copy, under_t=False)])),
                ("no scratch copy recorded", bent(copies=[]))]
    if wexp.get("tests_dir_in_tmp"):
        folder = base["tests_dirs"][0]
        bad += [("the --tests folder outside TMPDIR", bent(tests_dirs=[dict(folder, under_t=False)])),
                ("the --tests folder left behind", bent(tests_dirs=[dict(folder, exists=True)])),
                ("the --tests folder outside TMPDIR and left behind",
                 bent(tests_dirs=[dict(folder, under_t=False, exists=True)])),
                ("one of two --tests folders outside TMPDIR", bent(tests_dirs=[folder, dict(folder, under_t=False)])),
                ("no --tests folder recorded", bent(tests_dirs=[]))]
    if wexp.get("sentinel") is not None:
        bad.append(("the wrong sentinel state", bent(sentinel=not base["sentinel"])))
    if any(wexp.get(k) is not None for k, _ in RUN_KEYS):
        bad.append(("the wrong recording-tool run count", bent(tool_runs=0 if after_ok["tool_runs"] else 1)))
    for why, w in bad:
        if not judge_world(wexp, base, w):
            problems.append(f"world known-bad reads green: {why}")
    if wexp.get("git") == "same" and not judge_world(wexp, dict(base, git=dict(NO_REPO)), base):
        problems.append("world known-bad reads green: a repo made in R that held none (04l)")
    return problems


# ---- running a case -----------------------------------------------------------------------------------------------
def run_case(claim, case_id, tmp_path, golden, wrapper):
    case = case_of(claim, case_id)
    bf = [f"run {i}: {p}" for i, run in enumerate(case["runs"]) for p in self_check(run)]
    assert not bf, f"{case_id}: the judge cannot say no (R6):\n" + "\n".join(bf)
    problems = []
    for i, run in enumerate(case["runs"]):
        world = World(tmp_path / f"run{i}", golden, run)
        tg = world.tg(run["tg"])
        argv = world.argv(run)
        wexp = run.get("world_expect")
        before = world.observe() if wexp else None
        p = run_process([PY, "-I", tg] + argv, world, wrapper)
        got = judge(run, p.returncode, p.stdout)
        if wexp:
            got += judge_world(wexp, before, world.observe())
        problems += [f"run {i} ({run['why']}): {g}" for g in got]
        if got:
            problems.append(f"run {i}: exit {p.returncode}; stdout {p.stdout[:300]!r}; stderr {p.stderr[-300:]!r}")
    assert not problems, f"{case_id}:\n" + "\n".join(problems)


def cover_check(claim):
    """The case list covers every row of the claim's Rows paragraph and names no row the doc lacks; every case and
    every special row sits in the fixture; every judge can say no (R6)."""
    rows = doc_rows(claim)
    have = {c.split(".")[0] for c in CASES[claim]} | set(SPECIAL.get(claim, {}))
    problems = [f"doc row {r} has no case" for r in rows if r not in have]
    problems += [f"case row {r} is no row of the doc" for r in sorted(have) if r not in rows and r != "B_o"]
    for cid in CASES[claim]:
        case = case_of(claim, cid)
        problems += [f"{cid} run {i}: {p}" for i, run in enumerate(case["runs"]) for p in self_check(run)]
    for special in SPECIAL.get(claim, {}):
        assert special in load_fixture(claim)["special"], f"the fixture lost {special}"
    assert len(CASES[claim]) == len(set(CASES[claim])), "a case id twice"
    # the other way round: a fixture case or special that no test lists would never run, and nothing would notice
    fx = load_fixture(claim)
    problems += [f"fixture case {c} is in no test list (it would never run)" for c in fx["cases"]
                 if c not in CASES[claim]]
    problems += [f"fixture special {s} is in no test list" for s in fx["special"] if s not in SPECIAL.get(claim, {})]
    own = sum(len(run.get("known_bad", [])) for cid in CASES[claim] for run in case_of(claim, cid)["runs"])
    if own < OWN_KB_MIN[claim]:
        problems.append(f"the fixture holds {own} known-bad answers of its own, fewer than the {OWN_KB_MIN[claim]} it "
                        f"held: a thinned fixture")
    return problems


# ---- C-TRUTH-01 ---------------------------------------------------------------------------------------------------------
@pytest.mark.parametrize("case_id", CASES["C-TRUTH-01"])
def test_C_TRUTH_01_rows(case_id, tmp_path, golden, wrapper):
    """@claim C-TRUTH-01 · one JSON answer, exit 0/1/2, sibling tools found from the real path (rows 01a-01l, their
    sweeps over the nine subcommands and their twins; fixture C-TRUTH-01.cli.json)."""
    run_case("C-TRUTH-01", case_id, tmp_path, golden, wrapper)


def test_C_TRUTH_01_cases_cover_doc_rows_and_refuse_known_bad():
    """@claim C-TRUTH-01 · GREEN-TODAY self-check (no TG run): the case list covers rows 01a-01l of the claims doc,
    every 01l case is its valid line (01c.valid.<sub>) minus exactly the one flag it names, and every run's judge
    refuses its known-bad answers and accepts its model answer."""
    problems = cover_check("C-TRUTH-01")
    for sub in SUBS8:
        valid = case_of("C-TRUTH-01", f"01c.valid.{sub}")["runs"][0]["argv"]
        for flag in REQUIRED_FLAGS[sub]:
            run = case_of("C-TRUTH-01", f"01l.{sub}.{flag}")["runs"][0]
            want = list(valid)
            i = want.index("--" + flag)
            del want[i:i + 2]
            if run["argv"] != want:
                problems.append(f"01l.{sub}.{flag}: argv is not the valid {sub} line minus --{flag} and its value")
            if run["expect"] != {"exit": 2, "phase": sub, "error": {"token": "usage", "paths": None}}:
                problems.append(f"01l.{sub}.{flag}: the required result is not exit 2 usage")
    assert not problems, "\n".join(problems)


# ---- C-TRUTH-02 ---------------------------------------------------------------------------------------------------------
@pytest.mark.parametrize("case_id", CASES["C-TRUTH-02"])
def test_C_TRUTH_02_rows(case_id, tmp_path, golden, wrapper):
    """@claim C-TRUTH-02 · `inputs` prints the script's list, or one of three refusals (rows 02a-02j; 02j: `inputs <p>`
    without a flag IL(p) needs is exit 2 `usage:`, never a shortened list; fixture C-TRUTH-02.cli.json)."""
    run_case("C-TRUTH-02", case_id, tmp_path, golden, wrapper)


def test_C_TRUTH_02_cases_cover_doc_rows_and_refuse_known_bad():
    """@claim C-TRUTH-02 · GREEN-TODAY self-check (no TG run): the case list covers rows 02a-02j and B_o, 02a's lists
    are IL(p) of claims 0.1 with the doc's counts, every 02j case is 02a's line minus exactly the one flag it names
    (exit 2 `usage:`), and every judge refuses its known-bad answers."""
    problems = cover_check("C-TRUTH-02")
    for p, flags in IL_FLAGS.items():
        valid = case_of("C-TRUTH-02", f"02a.{p}")["runs"][0]["argv"]
        for fl in flags:
            run = case_of("C-TRUTH-02", f"02j.{p}.{fl}")["runs"][0]
            want = list(valid)
            i = want.index("--" + fl)
            del want[i:i + 2]
            if run["argv"] != want:
                problems.append(f"02j.{p}.{fl}: argv is not 02a.{p}'s line minus --{fl} and its value")
            if run["expect"] != {"exit": 2, "phase": "inputs", "error": {"token": "usage", "paths": None}}:
                problems.append(f"02j.{p}.{fl}: the required result is not exit 2 usage")
            short = {"ok": True, "exit": 0, "phase": "inputs", "for": p,
                     "inputs": [n for n in IL_G[p] if n != IL_FLAG_FILE[fl]]}
            if not any(json.loads(k["stdout"]) == short for k in run["known_bad"]):
                problems.append(f"02j.{p}.{fl}: no known-bad answer holds the shortened list at exit 0")
    for p, names in IL_G.items():
        if names != sorted(set(names)) or len(names) != IL_COUNTS[p]:
            problems.append(f"IL_G[{p}] is not sorted, unique and {IL_COUNTS[p]} names long")
        exp = case_of("C-TRUTH-02", f"02a.{p}")["runs"][0]["expect"]["answer"]
        if exp != {"ok": True, "exit": 0, "phase": "inputs", "for": p, "inputs": names}:
            problems.append(f"02a.{p}'s expected answer is not IL(p) of G")
    assert not problems, "\n".join(problems)


class Launch:
    """The empty launch folder and the fresh TMPDIR of a run with no scratch repo (the live B_o)."""

    def __init__(self, base):
        self.cwd = os.path.join(str(base), "cwd")
        self.t = os.path.join(str(base), "t")
        os.makedirs(self.cwd)
        os.makedirs(self.t)


def live_files(folders):
    """{path: (is a link, sha256 or None)} for every file under the named folders of the live plugin."""
    out = {}
    for top in folders:
        for d, _dirs, files in os.walk(top):
            for n in files:
                full = os.path.join(d, n)
                out[full] = (os.path.islink(full), sha256_path(full) if os.path.isfile(full) else None)
    return out


def live_root(special):
    """The root the live map's own names are relative to: the plugin folder, or the repo above it when every map-named
    test file starts with the plugin's path in that repo (the plugin's maps use both); the doc paths follow it."""
    rel = {k: special[k] for k in ("spec", "claims", "map", "fixtures")}
    map_path = os.path.join(PLUGIN, *rel["map"].split("/"))
    if os.path.isfile(map_path):
        with open(map_path, encoding="utf-8") as f:
            claims = json.load(f)["claims"]
        tests = [t for c in claims.values() for t in c["tests"]]
        top = os.path.dirname(os.path.dirname(PLUGIN))
        prefix = os.path.relpath(PLUGIN, top).replace(os.sep, "/") + "/"
        if tests and all(t.startswith(prefix) for t in tests):
            return top, {k: prefix + v for k, v in rel.items()}
    return PLUGIN, rel


def test_C_TRUTH_02_live_plugin_inputs_read_only(tmp_path, wrapper):
    """@claim C-TRUTH-02 · B_o: the live plugin repo, read-only. `inputs claim` for this slug prints exactly its two
    docs; `inputs test` lists no name twice, each a regular file inside the root, sorted, holding the spec, the claims
    doc and the map, while the map exists; before the map is generated it is `inputs_missing:` naming the map. The
    docs, the fixtures and the plugin's own .truth/ keep their bytes, and TMPDIR stays empty."""
    root, rel = live_root(load_fixture("C-TRUTH-02")["special"]["B_o"])
    spec, claims, mp, fx = rel["spec"], rel["claims"], rel["map"], rel["fixtures"]
    for name in (spec, claims):
        assert os.path.isfile(os.path.join(root, name)), f"the live slug lacks {name}"
    world = Launch(tmp_path)
    # a TG (or a mutant of it) that writes reads red here: the docs, the fixtures and the plugin's own .truth/
    watched = [os.path.join(PLUGIN, "docs", "specs"), os.path.join(PLUGIN, "fixtures", "known-bad"),
               os.path.join(PLUGIN, ".truth")]
    before = live_files(watched)
    problems = []
    p = run_process([PY, "-I", TG, "inputs", "claim", "--root", root, "--spec", spec, "--claims", claims], world,
                    wrapper)
    run = {"why": "B_o claim", "expect": {"exit": 0, "phase": "inputs", "answer": {
        "ok": True, "exit": 0, "phase": "inputs", "for": "claim", "inputs": sorted([spec, claims])}}}
    problems += [f"inputs claim: {g}" for g in judge(run, p.returncode, p.stdout)]
    p = run_process([PY, "-I", TG, "inputs", "test", "--root", root, "--spec", spec, "--claims", claims, "--map", mp,
                     "--fixtures", fx], world, wrapper)
    ans = answer_of(p.stdout)
    if os.path.isfile(os.path.join(root, mp)):
        got, usable = contract_problems(p.returncode, ans, "inputs")
        if usable and not got:
            lst = ans["inputs"] if "inputs" in ans else None
            real_root = os.path.realpath(root)
            if ans["exit"] != 0 or not isinstance(lst, list) or not lst:
                got.append(f"no list: {json.dumps(ans)[:300]}")
            else:
                if len(lst) != len(set(lst)):
                    got.append("a name twice")
                if lst != sorted(lst):
                    got.append("not sorted by code point")
                for n in lst:
                    full = os.path.join(root, n)
                    inside = os.path.realpath(full).startswith(real_root + os.sep)
                    if os.path.isabs(n) or not os.path.isfile(full) or not inside:
                        got.append(f"{n} is no regular file inside the root")
                missing = {spec, claims, mp} - set(lst)
                if missing:
                    got.append(f"the list lacks {sorted(missing)}")
                if "for" not in ans or ans["for"] != "test":
                    got.append("`for` is not test")
        problems += [f"inputs test: {g}" for g in got]
    else:
        run = {"why": "B_o test, no map yet", "expect": {"exit": 2, "phase": "inputs",
                                                          "error": {"token": "inputs_missing", "paths": [mp]}}}
        problems += [f"inputs test (no map yet): {g}" for g in judge(run, p.returncode, p.stdout)]
    after = live_files(watched)
    if after != before:
        changed = sorted(k for k in set(before) | set(after) if before.get(k) != after.get(k))
        problems.append(f"the live tree changed: {[os.path.relpath(k, PLUGIN) for k in changed][:8]}")
    if os.listdir(world.t):
        problems.append(f"TMPDIR not empty: {os.listdir(world.t)[:5]}")
    assert not problems, "\n".join(problems) + f"\nlast stdout {p.stdout[:300]!r} stderr {p.stderr[-300:]!r}"


# ---- C-TRUTH-03 ---------------------------------------------------------------------------------------------------------
@pytest.mark.parametrize("case_id", CASES["C-TRUTH-03"])
def test_C_TRUTH_03_rows(case_id, tmp_path, golden, wrapper):
    """@claim C-TRUTH-03 · a checker given `--input` re-expands its list first and refuses any other (rows 03a-03f and
    03h, their sweep over the four checkers and their twins; 03g runs below; fixture C-TRUTH-03.cli.json)."""
    run_case("C-TRUTH-03", case_id, tmp_path, golden, wrapper)


def judge_03g(spec, gp_exit, log_before, log_after, jsonl_before, jsonl_after):
    """03g: GP exit 1, one new row in LOG and one new line in .truth/ledger.jsonl, status fail, the report holding
    `inputs_differ` naming the test file; the two stores agree."""
    out = []
    if gp_exit != spec["gp_exit"]:
        out.append(f"GP exit {gp_exit}, not {spec['gp_exit']}")
    new_rows = log_after[len(log_before):] if log_after[:len(log_before)] == log_before else None
    if new_rows is None or len(new_rows) != 1:
        out.append(f"LOG holds {len(log_after) - len(log_before)} new rows, not one")
    before_lines = (jsonl_before or b"").splitlines()
    after_lines = (jsonl_after or b"").splitlines()
    if after_lines[:len(before_lines)] != before_lines or len(after_lines) != len(before_lines) + 1:
        out.append(f"the jsonl grew by {len(after_lines) - len(before_lines)} lines, not one")
        return out
    try:
        line = json.loads(after_lines[-1])
    except ValueError:
        return out + ["the new jsonl line is no JSON"]
    rows = [("LOG", new_rows[0])] if new_rows and len(new_rows) == 1 else []
    rows.append(("jsonl", line))
    for where, row in rows:
        for k, v in (("slug", SLUG), ("stage", spec["stage"]), ("status", spec["status"])):
            if k not in row or row[k] != v:
                out.append(f"{where} row {k} {row[k] if k in row else None!r}, not {v!r}")
        report = row["report"] if "report" in row else None
        if not isinstance(report, str) or spec["report_holds"] not in report:
            out.append(f"{where} row report does not hold {spec['report_holds']!r}: {str(report)[:200]!r}")
    if "op" not in line or line["op"] != "gate":
        out.append("the new jsonl line is no gate row")
    return out


def self_check_03g(spec):
    problems = []
    row = {"slug": SLUG, "stage": "test", "status": "fail", "report": '{"error": "' + spec["report_holds"] + '"}'}
    good = (1, [], [dict(row, id=1)], None, (json.dumps(dict(row, op="gate")) + "\n").encode())
    if judge_03g(spec, *good):
        problems.append(f"the 03g judge refuses its model: {judge_03g(spec, *good)}")
    if len(spec["known_bad"]) < KB_03G_MIN:
        problems.append(f"03g holds {len(spec['known_bad'])} known-bad answers, fewer than the {KB_03G_MIN} it held")
    for kb in spec["known_bad"]:
        rws = kb["rows"]
        obs = (kb["gp_exit"], [], [dict(r, id=i + 1) for i, r in enumerate(rws)], None,
               "".join(json.dumps(dict(r, op="gate")) + "\n" for r in rws).encode() if rws else None)
        if not judge_03g(spec, *obs):
            problems.append(f"03g known-bad reads green: {kb['why']}")
    return problems


def test_C_TRUTH_03_g_driver_records_one_fail_row(tmp_path, golden, wrapper):
    """@claim C-TRUTH-03 · 03g (spec line of R-TRUTH-02): GP in checker mode, stage `test`, the driver's and the
    checker's `--input` lists both IL(test) minus the test file: GP exits 1 and writes one new row, `status` fail, its
    `report` holding `inputs_differ` naming that file (E4: LOG in another process and the jsonl bytes). RED TODAY as
    one test: its driver checks (GP exit 1, one new fail row; python3 cannot open the missing script) hold, its report
    check (`inputs_differ`) needs the build."""
    spec = load_fixture("C-TRUTH-03")["special"]["03g"]
    bf = self_check_03g(spec)
    assert not bf, "\n".join(bf)
    world = World(tmp_path / "run0", golden, {"world": []})
    names = input_list(spec["inputs"])
    assert TEST not in names and len(names) == IL_COUNTS["test"] - 1, names
    log = lambda: json.loads(ledger_cli(world.r, ["log"], slug=None).stdout)["gate"]  # noqa: E731
    log_before, jsonl_before = log(), jsonl_bytes(world.r)
    cmd = [PY, "-I", GP, "--repo", world.r, "--slug", SLUG, "--stage", spec["stage"]]
    cmd += [w for n in names for w in ("--input", n)]
    cmd += ["--", PY, "-I", TG, "test", "--root", world.r, "--spec", SPEC, "--claims", CLAIMS, "--map", MAP,
            "--fixtures", FIX_DIR, "--test-command", CMD]
    cmd += [w for n in names for w in ("--input", n)]
    p = run_process(cmd, world, wrapper)
    log_after, jsonl_after = log(), jsonl_bytes(world.r)
    got = judge_03g(spec, p.returncode, log_before, log_after, jsonl_before, jsonl_after)
    assert len(gate_records(world.r)) == len(log_after), "the jsonl and LOG disagree on the gate rows"
    assert not got, "\n".join(got) + f"\nGP stdout {p.stdout[:400]!r}"


def test_C_TRUTH_03_cases_cover_doc_rows_and_refuse_known_bad():
    """@claim C-TRUTH-03 · GREEN-TODAY self-check (no TG run): the case list covers rows 03a-03h and every judge,
    03g's included, refuses its known-bad answers."""
    problems = cover_check("C-TRUTH-03") + self_check_03g(load_fixture("C-TRUTH-03")["special"]["03g"])
    assert not problems, "\n".join(problems)


# ---- C-TRUTH-04 ---------------------------------------------------------------------------------------------------------
@pytest.mark.parametrize("case_id", CASES["C-TRUTH-04"])
def test_C_TRUTH_04_rows(case_id, tmp_path, golden, wrapper):
    """@claim C-TRUTH-04 · checkers write nothing in the tree, and their scratch folders die with them (rows
    04a-04n over claim, test, review, handoff, inputs and plan; fixture C-TRUTH-04.cli.json)."""
    run_case("C-TRUTH-04", case_id, tmp_path, golden, wrapper)


def test_C_TRUTH_04_cases_cover_doc_rows_and_refuse_known_bad():
    """@claim C-TRUTH-04 · GREEN-TODAY self-check (no TG run): the case list covers rows 04a-04n, each of the six
    subcommands sits in 04a and 04e, and the answer and world judges refuse their known-bad cases."""
    problems = cover_check("C-TRUTH-04")
    six = {"claim", "test", "review", "handoff", "inputs", "plan"}
    for row in ("04a", "04e"):
        subs = {case_of("C-TRUTH-04", c)["runs"][0]["argv"][0] for c in CASES["C-TRUTH-04"] if c.startswith(row)}
        if subs != six:
            problems.append(f"{row} runs {sorted(subs)}, not the six subcommands")
    for cid in CASES["C-TRUTH-04"]:
        for run in case_of("C-TRUTH-04", cid)["runs"]:
            w = run.get("world_expect") or {}
            if not (w.get("snapshot") == "same" and w.get("git") == "same" and w.get("tmp_empty") is True):
                problems.append(f"{cid} does not compare R, git and TMPDIR")
    assert not problems, "\n".join(problems)
