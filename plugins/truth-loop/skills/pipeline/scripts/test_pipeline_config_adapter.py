"""Tests for the config-adapter lane: the optional runner `adapter` key in pipeline_config.py.

@claim C-INFRA-04
@claim C-INFRA-05

Source: docs/specs/infra-codebase-claims.md, sections C-INFRA-04 and C-INFRA-05. Target: pipeline_config.py beside
this file (PC). Today PC still reads `adapter` as UNKNOWN_KEY, so the C-INFRA-04 rows fail; the C-INFRA-05 corpus
holds today, because PC is still the base PC0 byte for byte.

Oracles, none of them the code under test:
- PC0, LG0 and GP0 come from `git show a142b02:<file>` and must match the doc's digest table (lines and sha256);
  the working tree never stands in for them.
- The mirror rows compare PC on `adapter = V` with PC0 on `merge = V` (an older string path key), renamed.
- Every `$hash_of` value comes from LG0.input_hash on the run's own repo copy.
- The rows, their tampers and the doc's mutants live in fixtures/known-bad/<claim id>.config-adapter.json.

Can say no: every row reads green on SAMPLE (a stand-in build this file makes by patching PC0; it never ships) and
red after each of its own tampers; the fixture mutants and SAMPLE_PATCHES turn named rows red; a patch whose find
text is absent or doubled raises (the null-target run); an oracle swapped for the code under test reads red (the
null-oracle run).

Run rules: `python3 -I`, a fresh repo copy per row, a fresh cwd, HOME and TMPDIR per run, stdin closed, 60 s; a
timeout reads red, never a retry; a missing tool reads red, never a skip.
"""
import atexit
import copy
import glob
import hashlib
import importlib.util
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import tomllib

import pytest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import test_pipeline_config as tpc  # noqa: E402  shared helpers: PLUGIN, FIX, the tripwire's base files, write, get_path
from test_gate_phase import plugin_ledger_untouched  # noqa: E402,F401  suite-wide guard: the plugin's own ledger never changes

PLUGIN = tpc.PLUGIN
FIX = tpc.FIX
DOC_REL = "docs/specs/infra-codebase-claims.md"
DOC = os.path.join(PLUGIN, *DOC_REL.split("/"))
ID04 = "C-INFRA-04"
ID05 = "C-INFRA-05"
LANE = "config-adapter"
FIX04 = os.path.join(FIX, f"{ID04}.{LANE}.json")
FIX05 = os.path.join(FIX, f"{ID05}.{LANE}.json")
TARGET = os.path.join(HERE, "pipeline_config.py")
IG = os.path.join(HERE, "infra_gate.py")
TRIPWIRE = os.path.join(HERE, "test_pipeline_config.py")
CC = os.path.join(PLUGIN, "skills", "truth-telling", "scripts", "claims_check.py")
WH = os.path.join(PLUGIN, "skills", "truth-telling", "scripts", "write_handoff.py")
CH = os.path.join(PLUGIN, "skills", "execute", "scripts", "check_handoff.py")
BASE = "a142b02"
BASE_FILES = ("gate_phase.py", "pipeline_config.py", "ledger.py")
EXAMPLE_REL = "../../../docs/pipeline-config.example.toml"  # relative to this folder, read at BASE only
LIMIT = 60
TRIPWIRE_LIMIT = 300
GIT = shutil.which("git")
SCHEMA = "truth-pipeline-config/1"
CFG = ".truth/pipeline.toml"

CFG_A = ('schema = "truth-pipeline-config/1"\n'
         '[project]\n'
         'slug = "acme"\n'
         'tiers = { A = ["core"], B = ["collection"], C = ["interfaces"] }\n'
         '[tests]\n'
         'command = "python3 -m pytest -q tests"\n'
         '[runners.local]\n'
         'kind = "local"\n'
         'data = "synthetic"\n'
         'proof = []\n'
         '[runners.runner-a]\n'
         'kind = "ci-hosted"\n'
         'data = "synthetic"\n'
         'workflow = "ci/runner-a.yml"\n'
         'adapter = "ci/adapter-a.py"\n'
         'proof = ["red-canary", "kill-shard"]\n'
         '[gates]\n'
         'codebase = { A = "runner-a", B = "runner-a", C = "local" }\n')
ADAPTER_LINE = 'adapter = "ci/adapter-a.py"\n'
MINUS = CFG_A.replace(ADAPTER_LINE, "")
WF = 'workflow = "ci/runner-a.yml"\n'
ADAPTER_PATH = re.compile(r"runners\.[^.]+\.adapter")

DIGEST_RE = re.compile(r"^\| `([a-z_.]+\.(?:py|js))` \| ([0-9]+) \| `([0-9a-f]{64})` \|$", re.M)
EXAMPLE_PIN_RE = re.compile(r"^> source: \.\./pipeline-config\.example\.toml sha256:([0-9a-f]{64})", re.M)
INTERPRETER_DOC_RE = re.compile(r"`INTERPRETER_RE` \(`([^`]+)`\)")
V_SET_RE = re.compile(r"V ∈ \{(.*)\}, report\(PC")
CFG_A_HEAD = "CFG_A:\n\n```toml\n"


# ---- the fixtures ------------------------------------------------------------------------------------
def _load(path):
    try:
        with open(path, encoding="utf-8") as f:
            return json.load(f), None
    except (OSError, ValueError) as e:
        return None, f"{os.path.basename(path)}: {type(e).__name__}: {e}"


FX04, FX04_ERR = _load(FIX04)
FX05, FX05_ERR = _load(FIX05)
UNREADABLE = "fixture-unreadable"  # a fixture that does not load still yields one test id, which reads red


def _ids(fx, key):
    try:
        return list(fx[key]) or [UNREADABLE]
    except (TypeError, KeyError):
        return [UNREADABLE]


ROWS04 = _ids(FX04, "cases")
ROWS05 = _ids(FX05, "cases")
PAIR = "05p-red-today"


def row_of(rid):
    """The fixture row for an id, from either claim's file, or a reason it cannot be read."""
    errs = [err for err in (FX04_ERR, FX05_ERR) if err]
    for fx, key in ((FX04, "cases"), (FX05, "cases"), (FX05, "red_today_pair")):
        if isinstance(fx, dict) and isinstance(fx.get(key), dict) and rid in fx[key]:
            return fx[key][rid]
    raise AssertionError(f"no fixture row {rid!r}" + (f"; fixture unreadable: {errs}" if errs else ""))


def fixture_mutants():
    return [m for fx in (FX04, FX05) if fx for m in fx.get("mutants", [])]


# ---- the doc and the base files ------------------------------------------------------------------------
def doc_text():
    with open(DOC, encoding="utf-8") as f:
        return f.read()


def digest_table(text=None):
    return {m.group(1): (int(m.group(2)), m.group(3)) for m in DIGEST_RE.finditer(text or doc_text())}


def digest_problem(name, data, table):
    """None when the bytes match the doc's digest row for that file, else the reason they do not."""
    if name not in table:
        return f"{name}: no row in the doc's digest table"
    lines, sha = table[name]
    got = (data.count(b"\n"), hashlib.sha256(data).hexdigest())
    if got != (lines, sha):
        return f"{name}: {got[0]} lines sha256 {got[1]}, the doc pins {lines} lines sha256 {sha}"
    return None


def claim_section(text, cid):
    head = f"\n#### {cid} "
    start = text.index(head)
    end = text.find("\n#### ", start + len(head))
    return text[start:end if end != -1 else len(text)]


def bf_line(section):
    lines = [ln for ln in section.splitlines() if ln.startswith("**B_f.**")]
    assert len(lines) == 1, f"one B_f line per claim, got {len(lines)}"
    return lines[0]


def bf_names(section):
    line = bf_line(section)
    for lead in ("mutants: ", "mutant: "):
        if lead in line:
            tail = line.split(lead, 1)[1].replace("`", "")
            assert tail.endswith("."), tail
            return tail[:-1].split("; ")
    raise AssertionError(f"no mutant list in {line!r}")


def bf_file(section):
    m = re.match(r"\*\*B_f\.\*\* `([^`]+)`", bf_line(section))
    assert m, bf_line(section)
    return m.group(1)


def doc_values(text):
    m = V_SET_RE.search(text)
    assert m, "the doc's mirror value set V is not found"
    return tomllib.loads("v = [" + m.group(1) + "]")["v"]


def doc_cfg_a(text):
    start = text.index(CFG_A_HEAD) + len(CFG_A_HEAD)
    return text[start:text.index("```", start)]


def _no_git_env():
    return {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}


def git_show(rel):
    """The bytes of a file at BASE, read through git: a failed read raises, so the case reads red."""
    if GIT is None:
        raise AssertionError("git is not on PATH: a missing tool reads red, never a skip")
    p = subprocess.run([GIT, "-C", HERE, "show", f"{BASE}:./{rel}"], env=_no_git_env(), capture_output=True,
                       stdin=subprocess.DEVNULL, timeout=LIMIT)
    if p.returncode != 0:
        raise AssertionError(f"git show {BASE}:./{rel} exited {p.returncode}: {p.stderr.decode(errors='replace')[:300]}")
    return p.stdout


def load_module(name, path):
    old = sys.dont_write_bytecode
    sys.dont_write_bytecode = True
    try:
        spec = importlib.util.spec_from_file_location(name, path)
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        return mod
    finally:
        sys.dont_write_bytecode = old


def canon(x):
    return json.dumps(x, sort_keys=True, default=str)


class SetupError(Exception):
    """A row whose setup cannot be built: the row reads red with this text."""


class PatchMiss(Exception):
    """A find text that does not occur exactly once: a patch that hits nothing is an error, never a pass."""


class TamperMiss(Exception):
    """A tamper that changes nothing: it is an error, never a red that proves something."""


def patch_once(text, find, replace):
    n = text.count(find)
    if n != 1:
        raise PatchMiss(f"find text occurs {n} times, not once: {find[:90]!r}")
    return text.replace(find, replace)


# ---- SAMPLE: a stand-in build of the claims, made here from PC0 and never shipped ------------------------
LOCAL_BRANCH = (
    '    if kind == "local":\n'
    '        if any(k in tbl for k in ADAPTER_KEYS):  # sample: local adapter\n'
    '            files, missing, _ = runner_files(repo, {k: tbl[k] for k in ADAPTER_KEYS if k in tbl}, kind)\n'
    '            info["files"] = files  # sample: local files\n'
    '            if used_by:  # sample: local adapter missing\n'
    '                for key, fname in missing:\n'
    '                    col.add("RUNNER_FILE_MISSING", dotted(f"runners.{name}", key),\n'
    '                            f"{fname} does not exist or holds no regular file", (("runner", name),),\n'
    '                            runner=name, file=fname)\n'
    '        return info\n')
CI_LINE = '    "ci-hosted": COMMON_KEYS + ("workflow", "shards", "merge") + ADAPTER_KEYS,\n'
SELF_LINE = '    "self-hosted-ephemeral": COMMON_KEYS + ("workflow", "infra", "result_schema", "approvals") + ADAPTER_KEYS,\n'
UNION_LINE = 'UNION_KEYS = COMMON_KEYS + ("workflow", "shards", "merge", "infra", "result_schema", "approvals")'
PATH_LINE = 'PATH_KEYS = ("workflow", "shards", "merge", "infra", "result_schema")'
BAD_TYPE_LINE = ('                col.add("BAD_TYPE", dotted(path, k), f"{k} must be a string", sc, expected="string", '
                 'got=type_name(v))\n')
STDOUT_LINE = '    sys.stdout.write(json.dumps(finite(rep), default=str, allow_nan=False) + "\\n")\n'
LOCAL_FILES = '            info["files"] = files  # sample: local files\n'
PLAIN_PATH = ('        else:\n            files.append(v)\n            if not os.path.isfile(full):\n'
              '                missing.append((k, v))\n')
TYPE_GUARD = '        if k in tbl and k in allowed:\n            v = tbl[k]\n'
FALSY_GUARD = ('        if k in tbl and k in allowed and not (k in ADAPTER_KEYS and kind == "%s" and '
               'not isinstance(tbl[k], str) and not tbl[k]):\n            v = tbl[k]\n')
SAMPLE_BUILD = [
    ('KIND_KEYS = {\n    "local": COMMON_KEYS,\n    "ci-hosted": COMMON_KEYS + ("workflow", "shards", "merge"),\n'
     '    "self-hosted-ephemeral": COMMON_KEYS + ("workflow", "infra", "result_schema", "approvals"),\n}\n',
     'ADAPTER_KEYS = ("adapter",)\nKIND_KEYS = {\n    "local": COMMON_KEYS + ADAPTER_KEYS,\n' + CI_LINE + SELF_LINE + '}\n'),
    (UNION_LINE + "\n", UNION_LINE + " + ADAPTER_KEYS\n"),
    (PATH_LINE + "\n", PATH_LINE + " + ADAPTER_KEYS\n"),
    ('        keys = keys[:3]\n', '        keys = keys[:3]\n    keys = keys + list(ADAPTER_KEYS)\n'),
    ('    if kind == "local":\n        return info\n', LOCAL_BRANCH),
]


def build_sample(pc0_text):
    text = pc0_text
    for find, replace in SAMPLE_BUILD:
        text = patch_once(text, find, replace)
    return text


# Each patch breaks one part of the claims in SAMPLE.
SAMPLE_PATCHES = {
    "ci kind refuses adapter": (CI_LINE, CI_LINE.replace(" + ADAPTER_KEYS", "")),
    "self-hosted kind refuses adapter": (SELF_LINE, SELF_LINE.replace(" + ADAPTER_KEYS", "")),
    "kindless runner refuses adapter": (UNION_LINE + " + ADAPTER_KEYS\n", UNION_LINE + "\n"),
    "adapter type never checked": (PATH_LINE + " + ADAPTER_KEYS\n", PATH_LINE + "\n"),
    "missing adapter file not reported": ('            files.append(v)\n            if not os.path.isfile(full):\n',
                                          '            files.append(v)\n'
                                          '            if not os.path.isfile(full) and k not in ADAPTER_KEYS:\n'),
    "files not deduplicated": ("return sorted(set(files)), missing, complete", "return sorted(files), missing, complete"),
    "local adapter hashed": (LOCAL_FILES, LOCAL_FILES + '            if files and not missing:\n'
                                                       '                info["current_hash"] = ledger.input_hash(repo, files)[0]\n'),
    "local missing adapter not reported": ("if used_by:  # sample: local adapter missing",
                                           "if False:  # sample: local adapter missing"),
    "local adapter vacuous": (LOCAL_FILES, LOCAL_FILES + '            if used_by:\n'
                                                        '                col.add("PROOF_VACUOUS", f"runners.{name}", "no proof", '
                                                        '(("runner", name),), runner=name)\n'),
    "report schema moved": ('REPORT_SCHEMA = "truth-pipeline-config/1"\n', 'REPORT_SCHEMA = "truth-pipeline-config/2"\n'),
    "config schema moved": ('CONFIG_SCHEMA = "truth-pipeline-config/1"\n', 'CONFIG_SCHEMA = "truth-pipeline-config/2"\n'),
    "runner report grows an adapter field": ('    files, missing, complete = runner_files(repo, tbl, kind)\n',
                                             '    files, missing, complete = runner_files(repo, tbl, kind)\n'
                                             '    info["adapter"] = tbl.get("adapter")\n'),
    "report grows an adapters field": ('"reason": None}', '"reason": None, "adapters": []}'),
    "adapter required on ci": ('needed = {"ci-hosted": ("workflow",), ', 'needed = {"ci-hosted": ("workflow", "adapter"), '),
    "unknown keys never reported": ('        if k not in allowed:\n', '        if False and k not in allowed:\n'),
    "adapter type reported twice": (BAD_TYPE_LINE, BAD_TYPE_LINE + '                if k in ADAPTER_KEYS:\n    ' + BAD_TYPE_LINE),
    "adapter type unscoped": ('f"{k} must be a string", sc, expected="string"',
                              'f"{k} must be a string", () if k in ADAPTER_KEYS else sc, expected="string"'),
    "adapter type message changed": ('f"{k} must be a string", sc, expected="string"',
                                     '(f"{k} must be a path" if k in ADAPTER_KEYS else f"{k} must be a string"), sc, '
                                     'expected="string"'),
    "missing adapter file without file field": ('sc, runner=name, file=fname)',
                                                'sc, runner=name, **({} if key in ADAPTER_KEYS else {"file": fname}))'),
    "hash skips the adapter": ('            info["current_hash"] = ledger.input_hash(repo, files)[0]\n',
                               '            info["current_hash"] = ledger.input_hash(repo, [f for f in files if f not in '
                               '[tbl.get(k) for k in ADAPTER_KEYS]])[0]\n'),
    "stderr note": (STDOUT_LINE, '    sys.stderr.write("note\\n")\n' + STDOUT_LINE),
    "local runner always proven": ('        return info\n    files, missing, complete = runner_files(repo, tbl, kind)\n',
                                   '        info["proven"] = True\n        return info\n'
                                   '    files, missing, complete = runner_files(repo, tbl, kind)\n'),
    "adapter path trimmed": (PLAIN_PATH, '        else:\n            if k in ADAPTER_KEYS:\n                v = v.strip()\n'
                                         '                full = os.path.join(repo, v)\n'
                                         '            files.append(v)\n            if not os.path.isfile(full):\n'
                                         '                missing.append((k, v))\n'),
    "adapter path normalized": (PLAIN_PATH, '        else:\n            if k in ADAPTER_KEYS:\n                v = os.path.normpath(v)\n'
                                            '                full = os.path.join(repo, v)\n'
                                            '            files.append(v)\n            if not os.path.isfile(full):\n'
                                            '                missing.append((k, v))\n'),
    "blank adapter read as spaces only": ('        if not v.strip():\n            complete = False\n',
                                          '        if not (v.strip(" ") if k in ADAPTER_KEYS else v.strip()):\n'
                                          '            complete = False\n'),
    "falsy adapter read as absent on local": (TYPE_GUARD, FALSY_GUARD % "local"),
    "falsy adapter read as absent on self-hosted": (TYPE_GUARD, FALSY_GUARD % "self-hosted-ephemeral"),
    "adapter accepted under tests": ('check_keys(col, ts, "tests", ("command", "anchor"), ("command",), label="tests")',
                                     'check_keys(col, ts, "tests", ("command", "anchor", "adapter"), ("command",), '
                                     'label="tests")'),
    "adapter skipped among the gates": ("    for g, tbl in gates.items():\n        if not isinstance(tbl, dict):\n",
                                        '    for g, tbl in gates.items():\n        if g == "adapter":\n'
                                        '            continue\n        if not isinstance(tbl, dict):\n'),
    "adapter skipped among the runners": ("        for name, tbl in rs.items():\n            if not isinstance(tbl, dict):\n",
                                          '        for name, tbl in rs.items():\n            if name == "adapter":\n'
                                          '                continue\n            if not isinstance(tbl, dict):\n'),
}
PATCH_ROWS = {  # the rows each patch must turn red: up to four per claim, picked from a full run of every row
    "ci kind refuses adapter": [
        "04-ci-int", "04c-unused-blank", "04d-same-as-workflow", "04f-ledger", "05p-red-today",
    ],
    "self-hosted kind refuses adapter": ["04-self-int", "04-self-bool", "04-self-array", "04-self-table"],
    "kindless runner refuses adapter": ["04a-no-kind", "04a-unknown-kind"],
    "adapter type never checked": ["04-ci-int", "04-self-int", "04-local-int", "04m-int"],
    "missing adapter file not reported": ["04-ci-none", "04-self-none", "04-local-none", "04m-none"],
    "files not deduplicated": ["04d-same-as-workflow"],
    "local adapter hashed": ["04-local-file", "04g-advisory"],
    "local missing adapter not reported": ["04-local-empty", "04-local-spaces", "04-local-none", "04-local-dir"],
    "local adapter vacuous": ["04-local-int", "04g-advisory", "04-local-bool", "04-local-array"],
    "report schema moved": [
        "04h-schema", "04h-schema-two", "04m-int", "04m-bool", "05-example-rows", "05-example-norows", "05-adaptor",
        "05-fam-UNKNOWN_KEY",
    ],
    "config schema moved": [
        "04f-ledger", "04h-schema", "04h-schema-two", "04m-int", "05-example-rows", "05-example-norows", "05-adaptor",
        "05-fam-UNKNOWN_KEY",
    ],
    "runner report grows an adapter field": [
        "04m-int", "04m-bool", "04m-array", "04m-table", "05-example-rows", "05-example-norows", "05-adaptor",
        "05-fam-UNKNOWN_KEY",
    ],
    "report grows an adapters field": [
        "04m-int", "04m-bool", "04m-array", "04m-table", "05-example-rows", "05-example-norows", "05-adaptor",
        "05-fam-UNKNOWN_KEY",
    ],
    "adapter required on ci": [
        "04f-ledger", "04f-ig", "05-example-rows", "05-example-norows", "05-adaptor", "05-fam-UNKNOWN_KEY",
    ],
    "unknown keys never reported": ["05-adaptor", "05-fam-UNKNOWN_KEY"],
    "adapter type reported twice": ["04-ci-int", "04-self-int", "04-local-int", "04m-int"],
    "adapter type unscoped": ["04-ci-int", "04-self-int", "04-local-int", "04m-int"],
    "adapter type message changed": ["04-ci-int", "04-self-int", "04-local-int", "04m-int"],
    "missing adapter file without file field": ["04-ci-none", "04-self-none", "04m-empty", "04-ci-dir"],
    "hash skips the adapter": ["04-ci-file", "04-self-file", "04d-same-as-workflow", "04f-ledger"],
    "stderr note": ["05-example-rows", "05-example-norows", "05-adaptor", "05-fam-UNKNOWN_KEY"],
    "local runner always proven": [
        "04-local-int", "04g-advisory", "04m-int", "04-local-bool", "05-example-rows", "05-example-norows",
        "05-adaptor", "05-fam-UNKNOWN_KEY",
    ],
    "adapter path trimmed": ["04m-padded"],
    "adapter path normalized": ["04d-dot-slash"],
    "blank adapter read as spaces only": ["04-ci-tab", "04-self-tab", "04-local-tab", "04m-tab"],
    "falsy adapter read as absent on local": [
        "04-local-zero", "04-local-false", "04-local-emptyarray", "04-local-emptytable",
    ],
    "falsy adapter read as absent on self-hosted": [
        "04-self-zero", "04-self-false", "04-self-emptyarray", "04-self-emptytable",
    ],
    "adapter accepted under tests": ["05-adapter-tests"],
    "adapter skipped among the gates": ["05-adapter-gates"],
    "adapter skipped among the runners": ["05-adapter-runners"],
}


def slug(name):
    return re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-")


# ---- the scratch repo REPO, its stubs, and the lab that runs every case ----------------------------------
I1 = "C-" + "ACME-01"  # the widget's own claim ids, built so this file cites only its lane's ids
I2 = "C-" + "ACME-02"
ACME_IDS = "C-" + "ACME-[0-9]+"
TAG = "# @" + "claim "
WIDGET_TESTS = ("import os\nimport sys\n\n"
                "sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), \"..\", \"src\"))\n"
                "from widget import widget  # noqa: E402\n\n\n"
                "def test_C_ACME_01_widget():\n    " + TAG + I1 + "\n    assert widget() >= 1\n\n\n"
                "def test_C_ACME_02_widget():\n    " + TAG + I2 + "\n    assert widget() < 10\n")
WIDGET_CLAIMS = ("# Widget claims\n\n#### " + I1 + " · widget is at least one\n\nwidget() returns at least 1.\n\n"
                 "#### " + I2 + " · widget stays under ten\n\nwidget() returns less than 10.\n")
TEST_IDS = ["tests/test_widget.py::test_C_ACME_01_widget", "tests/test_widget.py::test_C_ACME_02_widget"]
TEMPLATE_FILES = {
    "ci/runner-a.yml": "name: runner-a\n",
    "src/widget.py": "def widget():\n    return 1\n",
    "tests/test_widget.py": WIDGET_TESTS,
    f"fixtures/known-bad/{I1}.json": json.dumps({"claim": I1}) + "\n",
    f"fixtures/known-bad/{I2}.json": json.dumps({"claim": I2}) + "\n",
    "docs/specs/widget-claims.md": WIDGET_CLAIMS,
}
ADAPTER_STUB = '''#!@PY@
"""Stub adapter: canary mode @CANARY@, run mode @RUN@; one log line per call."""
import json
import os
import sys

OUT = "@OUT@"
CANARY = "@CANARY@"
RUN = "@RUN@"
with open(os.path.join(OUT, "spawned"), "a", encoding="utf-8") as f:
    f.write("adapter\\n")
args = sys.argv[1:]
ids = []
if "--ids-file" in args:
    with open(args[args.index("--ids-file") + 1], encoding="utf-8") as f:
        text = f.read()
    try:
        ids = [str(i) for i in json.loads(text)]
    except ValueError:
        ids = [line.strip() for line in text.splitlines() if line.strip()]
with open(os.path.join(OUT, "adapter.log"), "a", encoding="utf-8") as f:
    f.write(json.dumps({"argv": sys.argv, "cwd": os.getcwd(), "ids": ids,
                        "git_env": {k: v for k, v in os.environ.items() if k.startswith("GIT_")}}, sort_keys=True) + "\\n")
if CANARY == "yes" and len(args) == 2 and args[0] == "canary":
    print(f"canary {args[1]}: ok")
    sys.exit(0)
if RUN == "all-pass" and args[:1] == ["run"] and "--commit" in args:
    print(json.dumps({"schema": "truth-run-result/1", "commit": args[args.index("--commit") + 1],
                      "results": {i: "pass" for i in ids}, "env_error": False, "merged": True, "shards": 2}))
    sys.exit(0)
sys.stderr.write("stub adapter: no such mode in the config-adapter lane: " + " ".join(args) + "\\n")
sys.exit(97)
'''
LOCAL_STUB = '''"""Stub local test command: mode @LOCAL@; one log line per call."""
import json
import os

OUT = "@OUT@"
with open(os.path.join(OUT, "spawned"), "a", encoding="utf-8") as f:
    f.write("local\\n")
with open(os.environ["TRUTH_RUN_IDS"], encoding="utf-8") as f:
    text = f.read()
try:
    ids = [str(i) for i in json.loads(text)]
except ValueError:
    ids = [line.strip() for line in text.splitlines() if line.strip()]
with open(os.path.join(OUT, "local.log"), "a", encoding="utf-8") as f:
    f.write(json.dumps({"cwd": os.getcwd(), "ids": ids}, sort_keys=True) + "\\n")
if "@LOCAL@" != "all-pass":
    raise SystemExit(97)
with open(os.environ["TRUTH_RUN_RESULT"], "w", encoding="utf-8") as f:
    json.dump({"schema": "truth-run-result/1", "commit": os.environ["TRUTH_RUN_COMMIT"],
               "results": {i: "pass" for i in ids}, "env_error": False, "shards": 2}, f)
'''


def fill(text, tokens):
    """Whole-token replace: each token must occur, and no token may stay unfilled."""
    for tok, val in tokens.items():
        if tok not in text:
            raise SetupError(f"token {tok} absent from the stub")
        text = text.replace(tok, val)
    left = sorted(set(re.findall(r"@[A-Z]+@", text)))
    if left:
        raise SetupError(f"tokens left unfilled: {left}")
    return text


def adapter_free(text):
    """True when no runner table holds an `adapter` key (an unparsable text: no `adapter =` line at all)."""
    try:
        doc = tomllib.loads(text)
    except tomllib.TOMLDecodeError:
        return re.search(r"^\s*adapter\s*=", text, re.M) is None
    runners = doc.get("runners")
    return not (isinstance(runners, dict) and any(isinstance(t, dict) and "adapter" in t for t in runners.values()))


def adapter_places(text):
    """Where an `adapter` key sits outside every runner table: "top", "project", "tests", "gates" or "runners" (a key of
    the runners table itself, so no runner)."""
    try:
        doc = tomllib.loads(text)
    except tomllib.TOMLDecodeError:
        return []
    places = ["top"] if "adapter" in doc else []
    return places + [k for k in ("project", "tests", "gates", "runners")
                     if isinstance(doc.get(k), dict) and "adapter" in doc[k]]


def is_hash_ref(obj):
    """{"$hash_of": files}: the files' digest once the seed has written them; with "at": i, once step i's files sit there."""
    return isinstance(obj, dict) and set(obj) in ({"$hash_of"}, {"$hash_of", "at"})


def hash_lists(obj, out):
    """Every (files, at) pair a row asks for; at is None for the seeded bytes."""
    if is_hash_ref(obj):
        out.append((obj["$hash_of"], obj.get("at")))
        return out
    if isinstance(obj, dict):
        for v in obj.values():
            hash_lists(v, out)
    elif isinstance(obj, list):
        for v in obj:
            hash_lists(v, out)
    return out


def resolve(obj, hashes):
    """{"$hash_of": files} -> the digest LG0.input_hash gave on the run's own copy; an unresolvable one raises."""
    if is_hash_ref(obj):
        got = hashes.get(canon([obj["$hash_of"], obj.get("at")]))
        assert isinstance(got, str) and len(got) == 64, f"$hash_of {obj['$hash_of']} at {obj.get('at')} did not resolve: {got}"
        return got
    if isinstance(obj, dict):
        return {k: resolve(v, hashes) for k, v in obj.items()}
    if isinstance(obj, list):
        return [resolve(v, hashes) for v in obj]
    return obj


def parse_report(step):
    """The crash detector: one JSON object line on stdout, exit 0/1/2 equal to its `exit`, no internal error."""
    probs = []
    if step["rc"] is None:
        return None, probs
    out = step["out"]
    if not out.endswith(b"\n") or out.count(b"\n") != 1:
        probs.append(f"stdout is not one line that ends in a newline: {out[:240]!r}")
    try:
        rep = json.loads(out)
    except ValueError as e:
        probs.append(f"stdout is not JSON ({e}): {out[:240]!r}; stderr {step['err'][-400:]!r}")
        return None, probs
    if not isinstance(rep, dict):
        probs.append(f"stdout JSON is a {type(rep).__name__}, not an object")
        return None, probs
    if step["rc"] not in (0, 1, 2):
        probs.append(f"exit {step['rc']}, not 0, 1 or 2")
    if not (type(rep.get("exit")) is int and rep["exit"] == step["rc"]):
        probs.append(f"the report's exit {rep.get('exit')!r} is not the process exit {step['rc']}")
    if str(rep.get("reason") or "").startswith("internal error"):
        probs.append(f"internal error: {rep.get('reason')}")
    if not isinstance(rep.get("findings"), list):
        probs.append("the report holds no findings list")
    if b"Traceback" in step["err"]:
        probs.append(f"stderr holds a traceback: {step['err'][-400:]!r}")
    return rep, probs


class Lab:
    """One temp root outside any repo: the base files X0, the template REPO, the patched builds, every run."""

    def __init__(self):
        self.root = tempfile.mkdtemp(prefix="cfgadapter-")
        self.problems = []
        self.results = {}
        self.mods = {}
        self.n = 0
        self.bin = self.mkdir("bin")
        os.symlink(sys.executable, os.path.join(self.bin, "python3"))
        self.nohooks = self.mkdir("nohooks")
        self.home = self.mkdir("home")
        self.lg0 = None
        self.pc0 = self.pc0_text = self.example = self.template = None
        try:
            self._setup()
        except (AssertionError, SetupError, PatchMiss, OSError, ValueError, subprocess.SubprocessError) as e:
            self.problems.append(f"lab setup: {type(e).__name__}: {e}")

    def close(self):
        shutil.rmtree(self.root, ignore_errors=True)

    def mkdir(self, rel):
        d = os.path.join(self.root, rel)
        os.makedirs(d)
        return d

    def fresh(self, kind):
        self.n += 1
        return self.mkdir(f"{kind}/{self.n}")

    def require(self):
        assert not self.problems, "the lab could not be built, so no case can read green:\n" + "\n".join(self.problems)

    # -- process helpers: no GIT_* from the caller, a fresh HOME, stdin closed, 60 s
    def env(self, home, tmp=None, extra=None):
        e = {"PATH": os.pathsep.join([self.bin, os.path.dirname(GIT), "/usr/bin", "/bin"]), "HOME": home}
        if tmp:
            e["TMPDIR"] = tmp
        e.update(extra or {})
        return e

    def git(self, repo, *args):
        p = subprocess.run([GIT, "-C", repo, *args], capture_output=True, stdin=subprocess.DEVNULL, timeout=LIMIT,
                           env=self.env(self.home, extra={"GIT_CONFIG_NOSYSTEM": "1", "GIT_CONFIG_GLOBAL": os.devnull}))
        if p.returncode != 0:
            raise SetupError(f"git {' '.join(args)} exited {p.returncode}: {p.stderr.decode(errors='replace')[:300]}")
        return p.stdout.decode().strip()

    def tool(self, argv):
        cwd = self.fresh("cwd")
        p = subprocess.run([sys.executable, "-I", *argv], cwd=cwd, capture_output=True, stdin=subprocess.DEVNULL,
                           timeout=LIMIT, env=self.env(self.home, extra={"GIT_CONFIG_NOSYSTEM": "1",
                                                                         "GIT_CONFIG_GLOBAL": os.devnull}))
        shutil.rmtree(cwd, ignore_errors=True)
        out = p.stdout.decode(errors="replace")
        try:
            rep = json.loads(out)
        except ValueError:
            rep = None
        return p.returncode, rep, out[:600] + p.stderr.decode(errors="replace")[:600]

    def _setup(self):
        if GIT is None:
            raise SetupError("git is not on PATH: a missing tool reads red, never a skip")
        pat = INTERPRETER_DOC_RE.search(doc_text())
        if not pat or not re.fullmatch(pat.group(1), os.path.basename(sys.executable)):
            self.problems.append(f"interpreter {os.path.basename(sys.executable)!r} does not match the doc's INTERPRETER_RE")
        p = subprocess.run([GIT, "-C", self.root, "rev-parse", "--is-inside-work-tree"], capture_output=True,
                           stdin=subprocess.DEVNULL, timeout=LIMIT, env=self.env(self.home))
        if p.returncode != 128:
            self.problems.append(f"the lab root sits inside a git work tree (rev-parse exit {p.returncode})")
        table = digest_table()
        x0 = self.mkdir("x0")
        for name in BASE_FILES:
            data = git_show(name)
            prob = digest_problem(name, data, table)
            if prob:
                self.problems.append(f"X0 {prob}")
            with open(os.path.join(x0, name), "wb") as f:
                f.write(data)
        self.pc0 = os.path.join(x0, "pipeline_config.py")
        with open(self.pc0, encoding="utf-8") as f:
            self.pc0_text = f.read()
        ex = git_show(EXAMPLE_REL)
        pin = EXAMPLE_PIN_RE.search(doc_text())
        if not pin or hashlib.sha256(ex).hexdigest() != pin.group(1):
            self.problems.append("the example config at the base does not match the doc's source pin")
        self.example = ex.decode("utf-8")
        self.lg0 = load_module("ledger_base_a142b02", os.path.join(x0, "ledger.py"))
        self.template, self.template_out = self.build_template(self.mkdir("template"))

    def build_template(self, base):
        """REPO: two commits, a claims map from CC, a v2 handoff from WH, and CH reads it clean."""
        repo, out = os.path.join(base, "repo"), os.path.join(base, "out")
        os.makedirs(repo)
        os.makedirs(out)
        self.git(repo, "init", "-q", "-b", "main")
        for k, v in (("user.name", "acme"), ("user.email", "acme@example.invalid"), ("commit.gpgsign", "false"),
                     ("core.hooksPath", self.nohooks), ("maintenance.auto", "false"), ("gc.auto", "0")):
            self.git(repo, "config", k, v)
        files = dict(TEMPLATE_FILES)
        files[CFG] = CFG_A
        files["ci/adapter-a.py"] = fill(ADAPTER_STUB, {"@PY@": sys.executable, "@OUT@": out, "@CANARY@": "yes",
                                                       "@RUN@": "all-pass"})
        files["tools/run-tests.py"] = fill(LOCAL_STUB, {"@OUT@": out, "@LOCAL@": "all-pass"})
        for rel, text in files.items():
            tpc.write(repo, rel, text)
        os.chmod(os.path.join(repo, "ci", "adapter-a.py"), 0o755)
        self.git(repo, "add", "-A")
        self.git(repo, "commit", "-q", "-m", "commit 1")
        head1 = self.git(repo, "rev-parse", "HEAD")
        specs = os.path.join(repo, "docs", "specs")
        rc, rep, txt = self.tool([CC, "--root", repo, "--claims", os.path.join(specs, "widget-claims.md"),
                                  "--tests", os.path.join(repo, "tests", "test_widget.py"),
                                  "--fixtures", os.path.join(repo, "fixtures", "known-bad"), "--id-pattern", ACME_IDS,
                                  "--map-out", os.path.join(specs, "widget-claims-map.json")])
        if rc != 0 or not (isinstance(rep, dict) and rep.get("ok") is True):
            raise SetupError(f"REPO: claims_check exited {rc}: {txt}")
        argv = [WH, "--root", repo, "--slug", "widget", "--claims-path", "docs/specs/widget-claims.md",
                "--claims-commit", head1, "--test-command", "python3 tools/run-tests.py",
                "--test-file", "tests/test_widget.py"]
        for t in TEST_IDS:
            argv += ["--test-id", t]
        argv += ["--authored-by", json.dumps({"claims": "model-c", "tests": "model-t", "review": "model-r"}),
                 "--claims-map", "docs/specs/widget-claims-map.json", "--fixtures", "fixtures/known-bad",
                 "--expect-count", "2", "--out", os.path.join(specs, "widget-handoff.json")]
        rc, _, txt = self.tool(argv)
        if rc != 0:
            raise SetupError(f"REPO: write_handoff exited {rc}: {txt}")
        with open(os.path.join(specs, "widget-handoff.json"), encoding="utf-8") as f:
            handoff = json.load(f)
        if handoff.get("version") != 2 or handoff.get("tests_worktree_head") != head1:
            raise SetupError(f"REPO: the handoff is not v2 at commit 1: {canon(handoff)[:400]}")
        tpc.write(repo, "src/widget.py", "def widget():\n    return 2\n")
        self.git(repo, "add", "-A")
        self.git(repo, "commit", "-q", "-m", "commit 2")
        rc, rep, txt = self.tool([CH, "--root", repo, os.path.join(specs, "widget-handoff.json")])
        if rc != 0 or not (isinstance(rep, dict) and rep.get("ok") is True and rep.get("claims_map") == "ok"
                           and rep.get("fixtures") == "ok"):
            raise SetupError(f"REPO: check_handoff exited {rc}: {txt}")
        if os.path.exists(os.path.join(repo, ".truth", "ledger.jsonl")):
            raise SetupError("REPO: a ledger exists before any case wrote one")
        if self.git(repo, "status", "--porcelain"):
            raise SetupError("REPO: the work tree is not clean after commit 2")
        return repo, out

    # -- the subjects: the target, PC0, SAMPLE, SAMPLE plus one fixture mutant or one patch; each sits beside LG0
    def _mod(self, key, text):
        if key not in self.mods:
            d = self.mkdir(f"mods/{slug(key)}")
            with open(os.path.join(d, "pipeline_config.py"), "w", encoding="utf-8") as f:
                f.write(text)
            shutil.copyfile(os.path.join(self.root, "x0", "ledger.py"), os.path.join(d, "ledger.py"))
            self.mods[key] = os.path.join(d, "pipeline_config.py")
        return self.mods[key]

    def subject(self, name):
        if name == "target":
            if not os.path.isfile(TARGET):
                raise SetupError(f"the target {os.path.basename(TARGET)} is absent")
            return TARGET
        if name == "pc0":
            return self.pc0
        if name in self.mods:
            return self.mods[name]
        sample = build_sample(self.pc0_text)
        if name == "sample":
            return self._mod(name, sample)
        for m in fixture_mutants():
            if name == "mutant-" + slug(m["name"]):
                if m.get("target") != "pipeline_config.py" or m.get("on") != "sample":
                    raise SetupError(f"mutant {m['name']!r} targets {m.get('target')!r} on {m.get('on')!r}")
                text = sample
                for e in m["edits"]:
                    text = patch_once(text, e["find"], e["replace"])
                return self._mod(name, text)
        for pname, (find, replace) in SAMPLE_PATCHES.items():
            if name == "patch-" + slug(pname):
                return self._mod(name, patch_once(sample, find, replace))
        raise SetupError(f"no subject named {name!r}")

    def oracle_ok(self, path):
        """The oracle must be PC0 by the doc's digest: an oracle swapped for any other build reads red."""
        with open(path, "rb") as f:
            prob = digest_problem("pipeline_config.py", f.read(), digest_table())
        if prob:
            raise SetupError(f"the oracle is not PC0: {prob}")
        return path

    # -- one run: a fresh repo copy per row; a fresh cwd, HOME and TMPDIR per process; stdin closed; 60 s
    def copy_repo(self):
        repo = os.path.join(self.fresh("runs"), "repo")
        shutil.copytree(self.template, repo, symlinks=True)
        return repo

    def drop_repo(self, repo):
        shutil.rmtree(os.path.dirname(repo), ignore_errors=True)

    def run_script(self, argv, path="/usr/bin:/bin", timeout=LIMIT):
        cwd, home, tmp = self.fresh("cwd"), self.fresh("home"), self.fresh("tmp")
        try:
            p = subprocess.run(argv, cwd=cwd, capture_output=True, stdin=subprocess.DEVNULL, timeout=timeout,
                               env={"PATH": path, "HOME": home, "TMPDIR": tmp})
            return {"rc": p.returncode, "out": p.stdout, "err": p.stderr}
        except subprocess.TimeoutExpired:
            return {"rc": None, "out": b"", "err": b"timeout"}
        finally:
            for d in (cwd, home, tmp):
                shutil.rmtree(d, ignore_errors=True)

    def run_pc(self, script, repo, argv=None):
        argv = ["--repo", "@REPO@"] if argv is None else list(argv)
        fills = {"@REPO@": repo, "@MISSING@": os.path.join(repo, ".truth", "none.toml")}
        return self.run_script([sys.executable, "-I", "-B", script] + [fills.get(a, a) for a in argv])

    def config_text(self, spec):
        base = spec.get("base")
        texts = {"cfg_a": CFG_A, "minus": MINUS, "example": self.example}
        if base == "raw":
            text = spec["text"]
        elif base in texts:
            text = texts[base]
        else:
            raise SetupError(f"unknown config base {base!r}")
        for find, replace in spec.get("edits") or []:
            text = patch_once(text, find, replace)
        return text

    def write_config(self, repo, text):
        tpc.write(repo, CFG, text)

    def seed(self, repo, setup, subject):
        """Files, then LG0 rows while the files hold their seeded bytes, then appends (a proof keeps its old hash)."""
        for rel, text in (setup.get("files") or {}).items():
            tpc.write(repo, rel, text)
        if setup.get("h0_files"):
            for i, rel in enumerate(tpc.H0_FILES, 1):
                tpc.write(repo, rel, f"line {i}\n")
        rows = list(setup.get("rows") or [])
        if subject != "target":
            rows += list(setup.get("standin_rows") or [])  # the rows IG writes; only the target runs IG itself
        if setup.get("h0_rows") or rows:
            L = self.lg0.Ledger(repo)
            try:
                for r in (tpc.H0_ROWS if setup.get("h0_rows") else []):
                    L.gate(r["slug"], r["stage"], r["checker"], r["status"], r["inputs"])
                recs = [L.gate(*r) for r in rows]
                for idx, text in setup.get("items") or []:
                    L.item(rows[idx][0], recs[idx]["id"], text)
            finally:
                L.db.close()
        for rel, text in (setup.get("append_after_rows") or {}).items():
            with open(os.path.join(repo, rel), "a", encoding="utf-8") as f:
                f.write(text)
        if setup.get("ledger_append"):
            with open(os.path.join(repo, ".truth", "ledger.jsonl"), "a", encoding="utf-8") as f:
                f.write(setup["ledger_append"])

    def hashes_for(self, repo, row, at=None):
        """The digests of the lists a row asks for at one moment: at None the seeded bytes, at i the bytes after step i's files."""
        out = {}
        for files, when in hash_lists([row.get("expect"), row.get("setup_check"), row.get("must_read_red")], []):
            if when != at:
                continue
            try:
                out[canon([files, when])] = self.lg0.input_hash(repo, files)[0]
            except Exception as e:  # an unhashable list reads red where a case resolves it
                out[canon([files, when])] = f"unhashable: {type(e).__name__}: {e}"
        return out

    def drive_ig(self, repo, ig, config):
        if not os.path.isfile(IG):
            raise SetupError("IG absent: infra_gate.py is not built yet, so the drive step cannot run")
        self.write_config(repo, config)
        res = self.run_script([sys.executable, "-I", "-B", IG] + [repo if a == "@REPO@" else a for a in ig["argv"]],
                              path=os.pathsep.join([self.bin, os.path.dirname(GIT), "/usr/bin", "/bin"]))
        if res["rc"] != 0:
            raise SetupError(f"IG drive exited {res['rc']}: stdout {res['out'][-300:]!r} stderr {res['err'][-300:]!r}")

    def run_row(self, subject, rid):
        """One C-INFRA-04 style row (or the red-today pair) on one subject, memoized; an error reads red."""
        key = (subject, rid)
        if key not in self.results:
            try:
                self.results[key] = self._run_row(subject, rid)
            except Exception as e:
                self.results[key] = {"error": f"{type(e).__name__}: {e}"}
        return self.results[key]

    def _run_row(self, subject, rid):
        row = row_of(rid)
        setup = row["setup"]
        if "mirror" in setup:
            return self.run_mirror(subject, setup["mirror"]["value"])
        script = self.subject(subject)
        steps = setup.get("steps") or [{"config": setup["config"]}]
        repo = self.copy_repo()
        try:
            self.seed(repo, setup, subject)
            if "ig" in setup and subject == "target":
                self.drive_ig(repo, setup["ig"], self.config_text(steps[0]["config"]))
            hashes = self.hashes_for(repo, row)
            views = []
            for i, st in enumerate(steps):
                for rel, text in (st.get("files") or {}).items():  # a step may rewrite files, as an edit after a proof
                    tpc.write(repo, rel, text)
                hashes.update(self.hashes_for(repo, row, i))
                self.write_config(repo, self.config_text(st["config"]))
                res = self.run_pc(script, repo, setup.get("argv"))
                rep, probs = parse_report(res)
                views.append({"rc": res["rc"], "rep": rep, "probs": probs, "err": res["err"]})
            return {"views": views, "hashes": hashes}
        finally:
            self.drop_repo(repo)

    def run_mirror(self, subject, value, oracle=None):
        """PC0 on `merge = V`, then the subject on `adapter = V`, one after the other on one repo copy."""
        oracle = self.oracle_ok(oracle or self.pc0)
        script = self.subject(subject)
        repo = self.copy_repo()
        try:
            out = {"mirror": True}
            for side, key, path in (("oracle", "merge", oracle), ("subject", "adapter", script)):
                self.write_config(repo, patch_once(MINUS, WF, WF + f"{key} = {value}\n"))
                res = self.run_pc(path, repo)
                rep, probs = parse_report(res)
                out[side] = {"rc": res["rc"], "rep": rep, "probs": probs, "err": res["err"]}
            return out
        finally:
            self.drop_repo(repo)

    def run05(self, subject, rid, oracle=None):
        """One corpus row: PC0, then the subject, on the same repo copy; memoized; an error reads red."""
        key = ("05", subject, rid, oracle)
        if key not in self.results:
            try:
                self.results[key] = self._run05(subject, rid, oracle)
            except Exception as e:
                self.results[key] = {"error": f"{type(e).__name__}: {e}"}
        return self.results[key]

    def _run05(self, subject, rid, oracle):
        oracle = self.oracle_ok(oracle or self.pc0)
        setup = row_of(rid)["setup"]
        text = self.config_text(setup["config"])
        if not adapter_free(text):
            raise SetupError("a corpus config holds an adapter key, so it is no case of this claim")
        script = self.subject(subject)
        repo = self.copy_repo()
        try:
            self.write_config(repo, text)
            self.seed(repo, setup, subject)
            return {"pc0": self.run_pc(oracle, repo, setup.get("argv")),
                    "subject": self.run_pc(script, repo, setup.get("argv"))}
        finally:
            self.drop_repo(repo)

    # -- the tripwire: the existing test_pipeline_config file, run whole against one build of PC
    def tripwire_layout(self, pc_text):
        t = os.path.join(self.fresh("tw"), "t")
        scripts = os.path.join(t, "skills", "pipeline", "scripts")
        fixtures = os.path.join(t, "fixtures", "known-bad")
        docs = os.path.join(t, "docs")
        for d in (scripts, fixtures, docs):
            os.makedirs(d)
        shutil.copyfile(TRIPWIRE, os.path.join(scripts, "test_pipeline_config.py"))
        shutil.copyfile(os.path.join(self.root, "x0", "ledger.py"), os.path.join(scripts, "ledger.py"))
        with open(os.path.join(scripts, "pipeline_config.py"), "w", encoding="utf-8") as f:
            f.write(pc_text)
        found = sorted(glob.glob(os.path.join(FIX, "C-" + "CFG-*.json")))
        if not found:
            raise SetupError("the tripwire's own fixtures are not found")
        for p in found:
            shutil.copyfile(p, os.path.join(fixtures, os.path.basename(p)))
        with open(os.path.join(docs, "pipeline-config.example.toml"), "w", encoding="utf-8") as f:
            f.write(self.example)
        return os.path.join(scripts, "test_pipeline_config.py")

    def run_tripwire(self, test_file, extra=()):
        cwd, home, tmp, bt = self.fresh("cwd"), self.fresh("home"), self.fresh("tmp"), self.fresh("bt")
        env = {"PATH": "/usr/bin:/bin", "HOME": home, "TMPDIR": tmp, "PYTHONDONTWRITEBYTECODE": "1"}
        try:
            p = subprocess.run([sys.executable, "-m", "pytest", "-q", "-p", "no:cacheprovider", "--basetemp",
                                os.path.join(bt, "b"), *extra, test_file], cwd=cwd, capture_output=True,
                               stdin=subprocess.DEVNULL, timeout=TRIPWIRE_LIMIT, env=env)
            return p.returncode, (p.stdout + p.stderr).decode(errors="replace")
        except subprocess.TimeoutExpired:
            return None, "timeout (a timeout reads red, never a retry)"
        finally:
            for d in (cwd, home, tmp, bt):
                shutil.rmtree(d, ignore_errors=True)


# ---- reading a run: each op of a row, the tampers, the mirror, the byte compare ------------------------------
def _findings(rep):
    return [f for f in (rep or {}).get("findings") or [] if isinstance(f, dict)]


def first_diff(a, b, path="$"):
    if type(a) is not type(b):
        return f"{path}: {canon(a)[:160]} vs {canon(b)[:160]}"
    if isinstance(a, dict):
        for k in sorted(set(a) | set(b)):
            if k not in a or k not in b:
                return f"{path}.{k}: on one side only"
            d = first_diff(a[k], b[k], f"{path}.{k}")
            if d:
                return d
        return None
    if isinstance(a, list):
        if len(a) != len(b):
            return f"{path}: {len(a)} items vs {len(b)}: {canon(a)[:240]} vs {canon(b)[:240]}"
        for i, (x, y) in enumerate(zip(a, b)):
            d = first_diff(x, y, f"{path}[{i}]")
            if d:
                return d
        return None
    return None if canon(a) == canon(b) else f"{path}: {canon(a)[:160]} vs {canon(b)[:160]}"


def _eval_op(op, views, hashes):
    kind = op.get("op")
    step = op.get("step", 0)
    v = views[step]
    rep = v["rep"]
    tag = f"step {step} {kind}"
    if rep is None:
        return [f"{tag}: no report (exit {v['rc']})"]
    fs = _findings(rep)
    if kind == "count":
        hits = [f for f in fs if f.get("code") == op["code"] and ("path" not in op or f.get("path") == op["path"])]
        if "n" in op:
            ok, want = len(hits) == op["n"], f"exactly {op['n']}"
        elif "min" in op:
            ok, want = len(hits) >= op["min"], f"at least {op['min']}"
        else:
            return [f"{tag}: a count op with neither n nor min"]
        return [] if ok else [f"{tag} {op['code']} at {op.get('path')}: {len(hits)} findings, want {want}"]
    if kind == "exit":
        ok = v["rc"] == op["value"] and type(rep.get("exit")) is int and rep["exit"] == op["value"]
        return [] if ok else [f"{tag}: process {v['rc']}, report {rep.get('exit')!r}, want {op['value']}"]
    if kind == "finding":
        want = resolve(op["match"], hashes)
        hits = [f for f in fs if all(k in f and canon(f[k]) == canon(w) for k, w in want.items())]
        if len(hits) == op["n"]:
            return []
        near = [f for f in fs if f.get("code") == want.get("code")]
        return [f"{tag}: {len(hits)} findings match {canon(want)[:300]}, want {op['n']}; same code: {canon(near)[:500]}"]
    if kind in ("gate_has", "gate_lacks"):
        codes = tpc.get_path(rep, f"gates.{op['gate']}.findings")
        ok = (op["code"] in codes) == (kind == "gate_has")
        return [] if ok else [f"{tag}: gates.{op['gate']}.findings = {codes}, {op['code']}"]
    if kind == "no_code":
        hits = [f for f in fs if f.get("code") == op["code"] and ("path" not in op or f.get("path") == op["path"])]
        return [] if not hits else [f"{tag}: {canon(hits)[:400]}"]
    if kind == "no_unknown_key_for_adapter":
        hits = [f for f in fs if f.get("code") == "UNKNOWN_KEY"
                and (f.get("key") == "adapter" or ADAPTER_PATH.fullmatch(str(f.get("path"))))]
        return [] if not hits else [f"{tag}: {canon(hits)[:400]}"]
    if kind == "proofs":
        proofs = tpc.get_path(rep, f"runners.{op['runner']}.proofs")
        got = {name: (p.get("verdict") if isinstance(p, dict) else p) for name, p in proofs.items()}
        return [] if got == op["verdicts"] else [f"{tag} {op['runner']}: {got}, want {op['verdicts']}"]
    if kind == "report":
        got, want = tpc.get_path(rep, op["path"]), resolve(op["value"], hashes)
        return [] if canon(got) == canon(want) else [f"{tag} {op['path']}: {canon(got)[:300]}, want {canon(want)[:300]}"]
    if kind == "runner_kind":
        got = tpc.get_path(rep, f"runners.{op['runner']}.kind")
        return [] if canon(got) == canon(op["kind"]) else [f"{tag} {op['runner']}: kind {got!r}, want {op['kind']!r}"]
    return [f"{tag}: unknown op"]


def eval_ops(ops, views, hashes):
    """Every op of a row against the run's views: an empty list means each one holds."""
    fails = []
    for op in ops or []:
        try:
            fails += _eval_op(op, views, hashes)
        except (AssertionError, AttributeError, IndexError, KeyError, TypeError) as e:
            fails.append(f"{canon(op)[:200]}: {type(e).__name__}: {e}")
    return fails


def check04(row, res, setup_check=True):
    """The failures of one row's run: the crash detector on every step, then the row's ops."""
    if "error" in res:
        return [res["error"]]
    if res.get("mirror"):
        return mirror_failures(res)
    fails = []
    for i, v in enumerate(res["views"]):
        if v["rc"] is None:
            fails.append(f"step {i}: timeout (a timeout reads red, never a retry)")
        fails += [f"step {i}: {p}" for p in v["probs"]]
    fails += eval_ops(row.get("expect"), res["views"], res["hashes"])
    if setup_check:
        fails += [f"setup_check: {x}" for x in eval_ops(row.get("setup_check"), res["views"], res["hashes"])]
    return fails


def apply_tamper(views, t):
    """A copy of the views with one tamper in it; a tamper that changes nothing raises TamperMiss."""
    views = copy.deepcopy(views)
    kind = t.get("t")
    v = views[t.get("step", 0)]
    rep = v["rep"]
    if not isinstance(rep, dict) or not isinstance(rep.get("findings"), list):
        raise TamperMiss(f"{kind}: no report to tamper")
    fs = rep["findings"]
    if kind == "add_finding":
        fs.append(copy.deepcopy(t["finding"]))
    elif kind in ("drop_findings", "dup_finding", "edit_finding"):
        hits = [f for f in fs if isinstance(f, dict) and f.get("code") == t["code"] and f.get("path") == t["path"]]
        if not hits:
            raise TamperMiss(f"{kind}: no {t['code']} at {t['path']}")
        if kind == "drop_findings":
            rep["findings"] = [f for f in fs if not any(f is h for h in hits)]
        elif kind == "dup_finding":
            fs.append(copy.deepcopy(hits[0]))
        else:
            changed = [h for h in hits if t["field"] not in h or canon(h[t["field"]]) != canon(t["value"])]
            if not changed:
                raise TamperMiss(f"edit_finding: {t['field']} already holds {t['value']!r}")
            for h in changed:
                h[t["field"]] = copy.deepcopy(t["value"])
    elif kind == "exit":
        if v["rc"] == t["value"] and rep.get("exit") == t["value"]:
            raise TamperMiss(f"exit: already {t['value']}")
        v["rc"] = rep["exit"] = t["value"]
    elif kind == "set":
        parts = t["path"].split(".")
        cur = rep
        for p in parts[:-1]:
            if not isinstance(cur, dict) or p not in cur:
                raise TamperMiss(f"set: {t['path']} absent")
            cur = cur[p]
        if not isinstance(cur, dict) or parts[-1] not in cur:
            raise TamperMiss(f"set: {t['path']} absent")
        if canon(cur[parts[-1]]) == canon(t["value"]):
            raise TamperMiss(f"set: {t['path']} already holds {canon(t['value'])}")
        cur[parts[-1]] = copy.deepcopy(t["value"])
    else:
        raise TamperMiss(f"unknown tamper {kind!r}")
    return views


def tamper_result(res, t):
    """The row's result with one tamper applied: on the mirror's subject side, else on the views."""
    if res.get("mirror"):
        return {**res, "subject": apply_tamper([res["subject"]], {**t, "step": 0})[0]}
    return {**res, "views": apply_tamper(res["views"], t)}


RENAME = {"runners.runner-a.merge": "runners.runner-a.adapter", "merge must be a string": "adapter must be a string"}


def rename(obj, hits):
    if isinstance(obj, dict):
        return {k: rename(v, hits) for k, v in obj.items()}
    if isinstance(obj, list):
        return [rename(v, hits) for v in obj]
    if isinstance(obj, str) and obj in RENAME:
        hits.append(obj)
        return RENAME[obj]
    return obj


def pc0_order(f):
    """PC0's own sort key for findings, applied again after the rename moves a path."""
    return (f["path"], f["code"], f.get("proof") or "", json.dumps(f, sort_keys=True, default=str))


def mirror_failures(res):
    fails = []
    for side in ("oracle", "subject"):
        v = res[side]
        if v["rc"] is None:
            fails.append(f"{side}: timeout (a timeout reads red, never a retry)")
        fails += [f"{side}: {p}" for p in v["probs"]]
    if fails:
        return fails
    hits = []
    want = rename(res["oracle"]["rep"], hits)
    if not hits:
        return ["the rename hit nothing: the oracle's report holds no merge path or message, so it mirrors nothing"]
    want["findings"] = sorted(want["findings"], key=pc0_order)
    if res["subject"]["rc"] != res["oracle"]["rc"]:
        fails.append(f"exit {res['subject']['rc']}, the mirror gives {res['oracle']['rc']}")
    d = first_diff(res["subject"]["rep"], want)
    if d:
        fails.append(f"the report differs from the renamed PC0 report at {d}")
    return fails


def compare05(a, b):
    """Equal exit code, stdout bytes and stderr bytes, no masks; else where they first differ."""
    fails = []
    if a["rc"] is None or b["rc"] is None:
        fails.append("a run timed out (a timeout reads red, never a retry)")
    if a["rc"] != b["rc"]:
        fails.append(f"exit {b['rc']}, PC0 gave {a['rc']}")
    for name, label in (("out", "stdout"), ("err", "stderr")):
        x, y = a[name], b[name]
        if x != y:
            i = next((k for k in range(min(len(x), len(y))) if x[k] != y[k]), min(len(x), len(y)))
            fails.append(f"{label} differs at byte {i}: PC0 {x[i:i + 80]!r}, this build {y[i:i + 80]!r}")
    return fails


def pc0_self_check(row, run):
    """PC0's own run shows what the corpus row says it holds (its family, exit and reason)."""
    want = row["pc0"]
    rep, probs = parse_report(run)
    fails = [f"PC0: {p}" for p in probs]
    if rep is None:
        return fails + [f"PC0 gave no report (exit {run['rc']})"]
    if run["rc"] != want["exit"]:
        fails.append(f"PC0 exit {run['rc']}, the row says {want['exit']}")
    if want.get("family"):
        hits = [f for f in _findings(rep)
                if f.get("code") == want["family"] and ("path" not in want or f.get("path") == want["path"])]
        if not hits:
            fails.append(f"PC0 shows no {want['family']} at {want.get('path')}: {canon(_findings(rep))[:400]}")
    if want.get("reason_prefix") and not str(rep.get("reason") or "").startswith(want["reason_prefix"]):
        fails.append(f"PC0 reason {rep.get('reason')!r} does not start with {want['reason_prefix']!r}")
    if want.get("counts_h0") and rep.get("counts") != tpc.H0_COUNTS:
        fails.append(f"PC0 counts {rep.get('counts')}, H0 gives {tpc.H0_COUNTS}")
    return fails


def tamper05(run, t):
    run = dict(run)
    kind = t.get("t")
    if kind == "stdout_append":
        run["out"] = run["out"] + t["text"].encode()
    elif kind == "stderr_append":
        run["err"] = run["err"] + t["text"].encode()
    elif kind == "exit_add":
        if run["rc"] is None:
            raise TamperMiss("exit_add: the run has no exit code")
        run["rc"] = run["rc"] + t["value"]
    else:
        raise TamperMiss(f"unknown tamper {kind!r}")
    return run


def row_failures(lab, subject, rid):
    """One row of either claim on one subject: an empty list means the row holds there."""
    if isinstance(FX05, dict) and rid in (FX05.get("cases") or {}):
        res = lab.run05(subject, rid)
        return [res["error"]] if "error" in res else compare05(res["pc0"], res["subject"])
    return check04(row_of(rid), lab.run_row(subject, rid))


CASES05 = set(FX05["cases"]) if isinstance(FX05, dict) and isinstance(FX05.get("cases"), dict) else set()


def survivors(lab, subject, rids):
    """(rows that still read green on the subject, rows whose run errored): an error is never a kill."""
    still, errors = [], []
    for rid in rids:
        res = lab.run05(subject, rid) if rid in CASES05 else lab.run_row(subject, rid)  # memoized: row_failures reuses it
        if "error" in res:
            errors.append(f"{rid}: {res['error']}")
        elif not row_failures(lab, subject, rid):
            still.append(rid)
    return still, errors


def mutant_named(fx, name):
    hits = [m for m in (fx or {}).get("mutants", []) if m.get("name") == name]
    assert len(hits) == 1, f"{len(hits)} fixture mutants named {name!r}"
    return hits[0]


def names_of(fx):
    return [m.get("name") for m in fx.get("mutants", [])] if isinstance(fx, dict) else []


def ids_of(names):
    return [slug(n) for n in names]


MUT04 = names_of(FX04) or [UNREADABLE]
MUT05 = names_of(FX05) or [UNREADABLE]
P04 = [n for n in SAMPLE_PATCHES if any(r.startswith("04") for r in PATCH_ROWS.get(n, []))] or [UNREADABLE]
P05 = [n for n in SAMPLE_PATCHES if any(r.startswith("05") for r in PATCH_ROWS.get(n, []))] or [UNREADABLE]
MIRROR_ROWS = [r for r in ROWS04 if isinstance(FX04, dict) and "mirror" in FX04["cases"][r].get("setup", {})]


@pytest.fixture(scope="module")
def lab():
    lb = Lab()
    atexit.register(lb.close)
    try:
        yield lb
    finally:
        lb.close()


# ---- C-INFRA-04: each row on PC; each row can say no; the today labels; the doc's mutants --------------------
@pytest.mark.parametrize("rid", ROWS04)
def test_C_INFRA_04_row(lab, rid):
    """@claim C-INFRA-04 — each row of the known-bad file holds on PC: the adapter key is allowed on every kind, typed,
    listed once in the runner's files, hashed, reported when missing, and the schema id stays put (red today: PC still
    reads `adapter` as UNKNOWN_KEY; the two schema rows hold today)."""
    lab.require()
    fails = check04(row_of(rid), lab.run_row("target", rid))
    assert not fails, f"{rid} on PC:\n" + "\n".join(fails)


@pytest.mark.parametrize("rid", ROWS04)
def test_C_INFRA_04_row_can_say_no(lab, rid):
    """@claim C-INFRA-04 — the row reads green on SAMPLE (its setup check too) and red after each of its own tampers;
    a tamper that changes nothing raises, so it never counts as a red."""
    lab.require()
    row = row_of(rid)
    res = lab.run_row("sample", rid)
    fails = check04(row, res)
    assert not fails, f"{rid} on SAMPLE:\n" + "\n".join(fails)
    tampers = row.get("must_read_red") or []
    assert tampers, f"{rid}: the row lists no tampers, so it cannot show that it says no"
    green = [canon(t) for t in tampers if not check04(row, tamper_result(res, t))]
    assert not green, f"{rid}: these tampers still read green: {green}"


@pytest.mark.parametrize("rid", ROWS04)
def test_C_INFRA_04_row_today_label_matches_base(lab, rid):
    """@claim C-INFRA-04 — a row marked red today reads red on PC0 and a row marked green reads green, so each red row
    tests the change; the row's setup check holds on PC0 as well (it checks the setup, not the claim)."""
    lab.require()
    row = row_of(rid)
    res = lab.run_row("pc0", rid)
    assert "error" not in res, f"{rid} on PC0: {res.get('error')}"
    fails = check04(row, res, setup_check=False)
    if row.get("today") == "red":
        assert fails, f"{rid} is marked red today but holds on PC0, so it does not test the change"
    else:
        assert row.get("today") == "green", f"{rid}: today label {row.get('today')!r}"
        assert not fails, f"{rid} is marked green today but fails on PC0:\n" + "\n".join(fails)
    if row.get("setup_check"):
        sc = eval_ops(row["setup_check"], res["views"], res["hashes"])
        assert not sc, f"{rid}: the setup check fails on PC0:\n" + "\n".join(sc)


@pytest.mark.parametrize("name", MUT04, ids=ids_of(MUT04))
def test_C_INFRA_04_doc_mutant_turns_rows_red(lab, name):
    """@claim C-INFRA-04 — each B_f mutant (the adapter left out of files; a blank adapter read as absent; UNKNOWN_KEY
    kept for local; a missing adapter reported though no gate uses the runner; a blank adapter listed in files; a falsy
    non-string adapter read as absent), applied to SAMPLE, turns every row it names red, and none of them by an
    error. Each mutant's list holds the rows it kills and no more (checked once against a full run of every row)."""
    lab.require()
    m = mutant_named(FX04, name)
    subject = "mutant-" + slug(name)
    lab.subject(subject)  # an edit whose find text does not occur once raises here: an error, never a kill
    assert m.get("rows"), f"mutant {name!r} names no rows"
    still, errors = survivors(lab, subject, m["rows"])
    assert not errors, f"mutant {name!r}: runs that errored:\n" + "\n".join(errors)
    assert not still, f"mutant {name!r} survives these rows: {still}"


def test_C_INFRA_04_fixture_contract():
    """@claim C-INFRA-04 — the known-bad file names this claim, lane, doc and base; it runs every value on every kind
    (the four falsy non-strings 0, false, [] and {} on self-hosted and local runners too, and a tab-only blank on all
    three: PC0 reads blank with str.strip()), the unused-runner rows, the path spelling row, the edit-after-proof row,
    clauses a to h, the B_o row and the doc's mirror set; each row has tampers, and every count is whole and at least
    one; each mutant's rows are rows of the file."""
    assert FX04_ERR is None, FX04_ERR
    assert (FX04.get("claim"), FX04.get("lane"), FX04.get("doc"), FX04.get("base")) == (ID04, LANE, DOC_REL, BASE)
    cases = FX04["cases"]
    values = ("int", "bool", "array", "table", "empty", "spaces", "tab", "none", "dir", "file")
    missing = [f"04-{k}-{v}" for k in ("ci", "self", "local") for v in values if f"04-{k}-{v}" not in cases]
    assert not missing, f"value and kind rows missing: {missing}"
    falsy = {"zero": "0", "false": "false", "emptyarray": "[]", "emptytable": "{}"}
    for k in ("self", "local"):
        for name, text in falsy.items():
            rid = f"04-{k}-{name}"
            assert rid in cases, f"falsy non-string row missing: {rid}"
            row = cases[rid]
            edits = row["setup"]["config"]["edits"]
            assert row["value"] == text and any(f"adapter = {text}\n" in e[1] for e in edits), \
                f"{rid}: the config does not hold `adapter = {text}`"
    for k in ("ci", "self", "local"):
        rid = f"04-{k}-tab"
        edits = cases[rid]["setup"]["config"]["edits"]
        assert cases[rid]["value"] == '"\\t"' and any('adapter = "\\t"\n' in e[1] for e in edits), \
            f"{rid}: the config does not hold a tab-only adapter (the TOML escape \\t)"
    assert cases["04m-tab"]["setup"]["mirror"]["value"] == '"\\t"', "04m-tab: the mirror value is not a tab-only string"
    named = ["04c-unused-blank", "04c-unused-none-ci", "04c-unused-none-self", "04c-unused-none-local", "04d-dot-slash",
             "04d-same-as-workflow", "04f-ledger", "04f-edit", "04f-ig", "04g-advisory", "04h-schema", "04h-schema-two"]
    assert not [r for r in named if r not in cases], f"rows missing: {[r for r in named if r not in cases]}"
    clauses = set()
    for rid, row in cases.items():
        assert rid.startswith("04"), rid
        assert row.get("today") in ("red", "green"), f"{rid}: today {row.get('today')!r}"
        assert row.get("must_read_red"), f"{rid}: no tampers"
        clause = row.get("clause") or ""
        if clause != "B_o" and not clause.startswith("mirror "):
            clauses |= set(clause)
        if "mirror" in row["setup"]:
            assert row["expect"] == [{"op": "mirror"}], f"{rid}: a mirror row checks only the mirror"
        for op in (row.get("expect") or []) + (row.get("setup_check") or []):
            for k in ("n", "min"):
                if k in op:
                    assert type(op[k]) is int and op[k] >= 1, f"{rid}: {canon(op)} is no whole count of at least one"
    assert clauses == set("abcdefgh"), f"clauses covered: {sorted(clauses)}"
    assert any(r.get("clause") == "B_o" for r in cases.values()), "no B_o row"
    assert len(MIRROR_ROWS) >= 1
    for m in FX04["mutants"]:
        assert m.get("rows") and set(m["rows"]) <= set(cases), f"mutant {m.get('name')!r}: rows {m.get('rows')}"


# ---- C-INFRA-05: the corpus byte compare; it can say no; the red-today pair; the doc's mutant; the tripwire ------
@pytest.mark.parametrize("rid", ROWS05)
def test_C_INFRA_05_corpus(lab, rid):
    """@claim C-INFRA-05 — on a config with no adapter key, PC and PC0, run one after the other on the same repo copy,
    give equal stdout bytes, stderr bytes and exit code, no masks; PC0's own run shows the row's family, exit and
    reason (holds today: PC is still PC0)."""
    lab.require()
    row = row_of(rid)
    res = lab.run05("target", rid)
    assert "error" not in res, f"{rid}: {res.get('error')}"
    fails = pc0_self_check(row, res["pc0"]) + compare05(res["pc0"], res["subject"])
    assert not fails, f"{rid}:\n" + "\n".join(fails)


@pytest.mark.parametrize("rid", ROWS05)
def test_C_INFRA_05_corpus_can_say_no(lab, rid):
    """@claim C-INFRA-05 — SAMPLE, a build that reads the adapter key, matches PC0 byte for byte on the row, and each of
    the row's tampers (one byte more on stdout, one on stderr, the exit code moved) reads red."""
    lab.require()
    row = row_of(rid)
    res = lab.run05("sample", rid)
    assert "error" not in res, f"{rid}: {res.get('error')}"
    fails = pc0_self_check(row, res["pc0"]) + compare05(res["pc0"], res["subject"])
    assert not fails, f"{rid} on SAMPLE:\n" + "\n".join(fails)
    tampers = row.get("must_read_red") or []
    assert tampers, f"{rid}: the row lists no tampers"
    green = [canon(t) for t in tampers if not compare05(res["pc0"], tamper05(res["subject"], t))]
    assert not green, f"{rid}: these tampers still read green: {green}"


def test_C_INFRA_05_red_today_pair(lab):
    """@claim C-INFRA-05 — the paired red-today row: PC on CFG_A reads no UNKNOWN_KEY (fails at base), so the corpus
    that holds today sits beside a row that tests the change."""
    lab.require()
    fails = check04(row_of(PAIR), lab.run_row("target", PAIR))
    assert not fails, "\n".join(fails)


def test_C_INFRA_05_red_today_pair_can_say_no(lab):
    """@claim C-INFRA-05 — the pair reads green on SAMPLE, red after each of its tampers, and red on PC0."""
    lab.require()
    row = row_of(PAIR)
    assert row.get("today") == "red", row.get("today")
    res = lab.run_row("sample", PAIR)
    fails = check04(row, res)
    assert not fails, "the pair on SAMPLE:\n" + "\n".join(fails)
    tampers = row.get("must_read_red") or []
    assert tampers, "the pair lists no tampers"
    green = [canon(t) for t in tampers if not check04(row, tamper_result(res, t))]
    assert not green, f"these tampers still read green: {green}"
    base = lab.run_row("pc0", PAIR)
    assert "error" not in base, base.get("error")
    assert check04(row, base), "the pair holds on PC0, so it is no red-today pair"


@pytest.mark.parametrize("name", MUT05, ids=ids_of(MUT05))
def test_C_INFRA_05_doc_mutant_turns_corpus_red(lab, name):
    """@claim C-INFRA-05 — the B_f mutant (`adaptor` accepted as an alias), applied to SAMPLE, turns each corpus row it
    names red, and none of them by an error."""
    lab.require()
    m = mutant_named(FX05, name)
    subject = "mutant-" + slug(name)
    lab.subject(subject)
    assert m.get("rows"), f"mutant {name!r} names no rows"
    still, errors = survivors(lab, subject, m["rows"])
    assert not errors, f"mutant {name!r}: runs that errored:\n" + "\n".join(errors)
    assert not still, f"mutant {name!r} survives these rows: {still}"


def test_C_INFRA_05_fixture_contract(lab):
    """@claim C-INFRA-05 — the corpus is the doc's: the example with and without rows, CFG_A minus the adapter with and
    without rows, the `adaptor` typo, one config per finding family of PC0, usage, a missing config and an unparsable
    one; no runner table holds an adapter key; the key sits at the top level, under project, under tests, under gates
    and in the runners table itself in five rows of its own (and in no other); every row holds today and has tampers;
    the pair is red today."""
    lab.require()
    assert FX05_ERR is None, FX05_ERR
    assert (FX05.get("claim"), FX05.get("lane"), FX05.get("doc"), FX05.get("base")) == (ID05, LANE, DOC_REL, BASE)
    cases = FX05["cases"]
    named = ["05-example-rows", "05-example-norows", "05-cfga-minus-rows", "05-cfga-minus-norows", "05-adaptor",
             "05-usage", "05-missing-config", "05-unparsable"]
    assert not [r for r in named if r not in cases], [r for r in named if r not in cases]
    assert cases["05-example-rows"]["setup"]["config"]["base"] == "example"
    assert cases["05-cfga-minus-rows"]["setup"]["config"]["base"] == "minus"
    typo = tomllib.loads(lab.config_text(cases["05-adaptor"]["setup"]["config"]))
    assert "adaptor" in typo["runners"]["runner-a"], "the typo row holds no `adaptor` key"
    codes = set(re.findall(r'col\.add\("([A-Z_]+)"', lab.pc0_text)) | set(re.findall(r'"(PROOF_[A-Z_]+)"', lab.pc0_text))
    families = {r["pc0"].get("family") for rid, r in cases.items() if rid.startswith("05-fam-")}
    assert len(codes) >= 1 and families == codes, f"PC0 codes {sorted(codes)}, family rows {sorted(families)}"
    outside = {"05-adapter-top": "top", "05-adapter-project": "project", "05-adapter-tests": "tests",
               "05-adapter-gates": "gates", "05-adapter-runners": "runners"}
    assert not [r for r in outside if r not in cases], f"rows missing: {[r for r in outside if r not in cases]}"
    for rid, row in cases.items():
        assert row.get("today") == "green", f"{rid}: today {row.get('today')!r}"
        text = lab.config_text(row["setup"]["config"])
        assert adapter_free(text), f"{rid}: a runner table holds an adapter key"
        assert adapter_places(text) == ([outside[rid]] if rid in outside else []), \
            f"{rid}: the adapter key sits at {adapter_places(text)}"
        kinds = [t.get("t") for t in row.get("must_read_red") or []]
        assert kinds and set(kinds) <= {"stdout_append", "stderr_append", "exit_add"}, f"{rid}: tampers {kinds}"
    pair = FX05.get("red_today_pair", {}).get(PAIR)
    assert pair and pair.get("today") == "red" and pair["setup"]["config"]["base"] == "cfg_a", canon(pair)[:300]
    for m in FX05["mutants"]:
        assert m.get("rows") and set(m["rows"]) <= set(cases), f"mutant {m.get('name')!r}: rows {m.get('rows')}"


def test_C_INFRA_05_tripwire_in_place(lab):
    """@claim C-INFRA-05 — the B_o run: the existing test_pipeline_config file stays green against PC as it stands."""
    lab.require()
    rc, text = lab.run_tripwire(TRIPWIRE)
    assert rc == 0, text[-3000:]


def test_C_INFRA_05_tripwire_can_say_no(lab):
    """@claim C-INFRA-05 — in a copied layout the tripwire passes on SAMPLE (it does not forbid the adapter key) and
    fails once SAMPLE's report schema moves."""
    lab.require()
    sample = build_sample(lab.pc0_text)
    rc, text = lab.run_tripwire(lab.tripwire_layout(sample))
    assert rc == 0, text[-3000:]
    find, replace = SAMPLE_PATCHES["report schema moved"]
    rc, text = lab.run_tripwire(lab.tripwire_layout(patch_once(sample, find, replace)), extra=("-x",))
    assert rc == 1, text[-3000:]


# ---- the mutation sweep: SAMPLE_PATCHES, the null-target run, the null-oracle run, the doc pins ------------------
@pytest.mark.parametrize("name", P04, ids=ids_of(P04))
def test_C_INFRA_04_sample_patch_turns_rows_red(lab, name):
    """@claim C-INFRA-04 — each SAMPLE patch breaks one part of the claim; every row of this claim it names reads red on
    the patched build, and none of them by an error."""
    lab.require()
    subject = "patch-" + slug(name)
    lab.subject(subject)
    rows = [r for r in PATCH_ROWS[name] if r.startswith("04")]
    still, errors = survivors(lab, subject, rows)
    assert not errors, f"patch {name!r}: runs that errored:\n" + "\n".join(errors)
    assert not still, f"patch {name!r} survives these rows: {still}"


@pytest.mark.parametrize("name", P05, ids=ids_of(P05))
def test_C_INFRA_05_sample_patch_turns_corpus_red(lab, name):
    """@claim C-INFRA-05 — each SAMPLE patch that moves bytes on a config with no adapter key (or breaks the red-today
    pair) turns every corpus row, or the pair, it names red, and none of them by an error."""
    lab.require()
    subject = "patch-" + slug(name)
    lab.subject(subject)
    rows = [r for r in PATCH_ROWS[name] if r.startswith("05")]
    still, errors = survivors(lab, subject, rows)
    assert not errors, f"patch {name!r}: runs that errored:\n" + "\n".join(errors)
    assert not still, f"patch {name!r} survives these rows: {still}"


def test_sample_patches_each_name_rows():
    """@claim C-INFRA-04 @claim C-INFRA-05 — every SAMPLE patch names at least one row it turns red, and every row it
    names is a row of the known-bad files."""
    assert set(PATCH_ROWS) == set(SAMPLE_PATCHES), sorted(set(PATCH_ROWS) ^ set(SAMPLE_PATCHES))
    for name, rows in PATCH_ROWS.items():
        assert rows, f"patch {name!r} names no rows"
        for rid in rows:
            row_of(rid)


def test_null_target_patch_reads_as_an_error(lab, monkeypatch):
    """@claim C-INFRA-04 @claim C-INFRA-05 — the null-target run: every edit's find text occurs once in its target, an
    edit whose find text is absent or doubled raises, and a build that cannot be made turns each row into an error,
    never a kill."""
    lab.require()
    sample = build_sample(lab.pc0_text)
    edits = [(lab.pc0_text, f, r) for f, r in SAMPLE_BUILD]
    edits += [(sample, f, r) for f, r in SAMPLE_PATCHES.values()]
    edits += [(sample, e["find"], e["replace"]) for m in fixture_mutants() for e in m["edits"]]
    for text, find, replace in edits:
        assert text.count(find) == 1, f"find text occurs {text.count(find)} times: {find[:90]!r}"
        with pytest.raises(PatchMiss):
            patch_once(text.replace(find, "\0"), find, replace)
        with pytest.raises(PatchMiss):
            patch_once(text + find, find, replace)
    monkeypatch.setitem(SAMPLE_PATCHES, "null target", ("# a line that no build holds\n", "\n"))
    with pytest.raises(PatchMiss):
        lab.subject("patch-null-target")
    still, errors = survivors(lab, "patch-null-target", ["04-ci-int", "05-adaptor"])
    assert len(errors) == 2 and not still, (still, errors)


def test_null_oracle_reads_red(lab):
    """@claim C-INFRA-04 @claim C-INFRA-05 — the null-oracle run: an oracle swapped for the code under test reads red;
    the mirror of a build with itself mirrors nothing, and PC0 must come from git show plus the digest."""
    lab.require()
    sample = lab.subject("sample")
    with pytest.raises(SetupError):
        lab.oracle_ok(sample)
    with pytest.raises(SetupError):
        lab.run_mirror("sample", "1", oracle=sample)
    res = lab.run05("sample", "05-adaptor", oracle=sample)
    assert "the oracle is not PC0" in res.get("error", ""), res
    assert MIRROR_ROWS, "no mirror rows"
    for rid in MIRROR_ROWS:
        res = lab.run_row("sample", rid)
        assert "error" not in res, f"{rid}: {res.get('error')}"
        assert not check04(row_of(rid), res), f"{rid}: the real mirror reads red on SAMPLE"
        self_mirror = {"mirror": True, "oracle": res["subject"], "subject": res["subject"]}
        assert mirror_failures(self_mirror), f"{rid}: a mirror of SAMPLE with itself reads green"
    try:  # a mirror of PC with itself: refused once PC differs from PC0 by bytes, else the mirror itself reads red
        own = lab.run_mirror("target", "1", oracle=lab.subject("target"))
    except SetupError:
        own = None
    assert own is None or mirror_failures(own), "a mirror of PC with itself reads green"


def test_doc_pins_hold(lab):
    """@claim C-INFRA-04 @claim C-INFRA-05 — the inputs are the doc's own: CFG_A, the base files' digest rows, the
    example pin, INTERPRETER_RE, the mirror value set, the B_f file name and the B_f mutant names."""
    lab.require()
    text = doc_text()
    assert doc_cfg_a(text) == CFG_A, "CFG_A differs from the doc"
    table = digest_table(text)
    for name in BASE_FILES:
        assert digest_problem(name, git_show(name), table) is None, digest_problem(name, git_show(name), table)
    pin = EXAMPLE_PIN_RE.search(text)
    assert pin and hashlib.sha256(git_show(EXAMPLE_REL)).hexdigest() == pin.group(1), "the example pin does not hold"
    pat = INTERPRETER_DOC_RE.search(text)
    assert pat and re.fullmatch(pat.group(1), os.path.basename(sys.executable)), os.path.basename(sys.executable)
    got = [tomllib.loads("v = " + row_of(r)["setup"]["mirror"]["value"])["v"] for r in MIRROR_ROWS]
    assert canon(got) == canon(doc_values(text)), f"mirror values {canon(got)}, the doc's V {canon(doc_values(text))}"
    s04, s05 = claim_section(text, ID04), claim_section(text, ID05)
    assert bf_file(s04) == os.path.basename(FIX04)
    assert bf_names(s04) == names_of(FX04), (bf_names(s04), names_of(FX04))
    assert bf_names(s05) == names_of(FX05), (bf_names(s05), names_of(FX05))


def test_lab_repo_is_the_doc_repo(lab):
    """@claim C-INFRA-04 @claim C-INFRA-05 — REPO is the doc's scratch repo: CFG_A committed, the stub adapter
    executable, two commits, no ledger, a clean tree (the lab built a v2 handoff that check_handoff reads clean)."""
    lab.require()
    repo = lab.template
    with open(os.path.join(repo, CFG), encoding="utf-8") as f:
        assert f.read() == CFG_A
    assert os.access(os.path.join(repo, "ci", "adapter-a.py"), os.X_OK)
    assert not os.path.exists(os.path.join(repo, ".truth", "ledger.jsonl"))
    assert lab.git(repo, "status", "--porcelain") == ""
    assert lab.git(repo, "rev-list", "--count", "HEAD") == "2"
