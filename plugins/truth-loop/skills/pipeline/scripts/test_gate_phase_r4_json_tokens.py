"""Round-4 tests for gate_phase.py, lane json-tokens: C-GATE-12, C-GATE-13, C-GATE-31.

Claims: docs/specs/gate-phase-claims.md, round 4 (spec revision 7). C-GATE-12 round 4: the key set KS of claims 0.7
(K13, + `pin` under --pin-input, + `error` on exit 2, + `input_stamp` in every resume-only and inspection object and
never in checker mode). C-GATE-13 round 4: token 5 `ledger_unwritable` covers file-system faults on the ledger's own
paths only, permission to read included; an index that holds no database is token 6 `ledger_stale`; when two faults
are planted the lower token names the refusal. C-GATE-31 (new): a fault no token names ends as one `internal_error`
object through RAISING_LEDGER, never as a traceback with an empty stdout. Known-bad fixtures, house style (claims
§5), top-level key `round4_cases`: fixtures/known-bad/C-GATE-12.json-tokens.json, C-GATE-13.json-tokens.json and
the new claim's C-GATE-31.json.

Evidence floor (claims 0.6): every driver run is its own `[sys.executable, "-I", <driver>, ...]` subprocess on a fresh
repo under tmp_path (E1 the exit code, E3 stdout parsed whole and strictly); every case reads the jsonl bytes and the
sqlite `gate` table back (E2). Oracles (R17) come from the bytes the test wrote (the 0.1 hash, STAMP and TRUTHSNAP of
0.7) or from `ledger.py` run as its own `python3 -I` subprocess on a copy of the repo taken right before the run;
nothing here imports the driver or ledger.py in-process.

Colours (claims 0.7): the driver in this tree implements revision 2. A case that needs revision 7 reads RED today and
its fixture names the assert that fails (`red_reason`); a case whose behaviour already holds reads GREEN and is a pin.
`teeth` names the planted faults (claims §2 mutants M58, M59, M60, M71, M71b, or the lane faults JT-1 to JT-17 each
fixture file describes) that turn the case red on a scratch stand-in of a revision-7 driver; a pin's `today_teeth`
names, in words, the faults planted in a copy of today's driver that turn it red, since a pin no fault can turn red
reads green for nothing. A measured colour that differs from the claims doc carries a `colour_note`. Each case asserts
its behaviour first and its key set last, so a red names the first thing that moved. The two meta tests (the
assert_ks self-check of C-GATE-12 and the RAISING_LEDGER anchor test of C-GATE-31) read no driver and carry their own
teeth: the review dropped each assert of the reader, and each statement of the plant, in turn on a scratch copy.

Shared helpers come from test_gate_phase.py (the locked module) and the strict read of C-GATE-12 from the round-3 lane
of these claims (test_gate_phase_json_ledger.py); the round-4 helpers of claims 0.7 (KS, assert_ks, STAMP,
TRUTHSNAP, PASSROW, PROBE, INSPECT, REPORT, SCRIPTS_COPY, RAISING_LEDGER) are new names defined here. Every locked
assertion the claims' round-4 superseded table lists stays untouched.

Override (claims §2): GATE_PHASE_SCRIPT points every run, SCRIPTS_COPY included, at another driver; that driver's
folder must hold ledger.py beside it.
"""
import ast
import hashlib
import json
import os
import shutil
import stat
import subprocess

import pytest

from test_gate_phase import (  # the locked module stays the single copy of every shared helper
    CHECKER_KEYS_R2, DEFAULT_FLAGS, HEX64, K13, MODES, OK, PY, SCRIPT, SQLITE_COLS, TIMEOUT, TOKEN,
    Outcome, case_ids, db_path, fixture, flag_inputs, flag_value, gate_records, jsonl_bytes, mkdir, oracle_inputs,
    resume_on, sha256_bytes, sha256_path, sqlite_gate_count, sqlite_gate_rows, stderr_text, take_copy, write_file,
    plugin_ledger_untouched, site,  # noqa: F401  pytest fixtures: the plugin-ledger guard, one Site per test
)
from test_gate_phase_json_ledger import (  # the round-3 lane of these claims
    expect_one_row,  # one row in both stores, the stores agree, and the run appended that row's line alone
    one_object,  # E3 read strictly: one object on one line, UTF-8, no repeated key, no NaN or Infinity
    _folders_writable_again,  # noqa: F401  autouse teardown: owner write back on every folder under tmp_path
)

LANE = "json-tokens"
STAGE_I = "spec-inspection"
HASH0 = "0" * 64
STAMP_MODES = ("resume-only", "inspection")
TOKENS_R7 = ("input_missing", "input_unreadable", "same_model", "report_unreadable", "ledger_unwritable",
             "ledger_stale", "inputs_changed", "internal_error")  # R-GATE-05, in probe order (claims 0.7 T8)
BEFORE_HASHING = TOKENS_R7[:2]
INSPECTION_TOKENS = ("same_model", "report_unreadable", "inputs_changed")
PIN_KEYS = frozenset({"spec", "path", "added", "reason"})
PIN_REASONS_R7 = (None, "unpinned", "multiple", "malformed", "missing", "outside", "unreadable")
ANCHOR = "    def gate(self, slug, stage, checker, status, inputs, report=None, model=None):"
ANCHORS = {  # RAISING_LEDGER's plant points: the first statement of one `Ledger` method (claims 0.7, C-GATE-31)
    "gate": ANCHOR,  # the row's append: after a checker child ran, or an inspection row
    "init": "    def __init__(self, repo: str):",  # the ledger's construction: after the probes, before resume and any child
    "resume": "    def resume(self, slug, stage, inputs):",  # the resume question: before any child; all of a resume-only answer
}
PINSPEC_REL, PULL_REL, PULL_TEXT = "docs/specs/a.md", "docs/specs/pulls/a.json", '{"rows": 1}\n'
ABSENT = "<absent>"

CASE_KEYS = frozenset({"name", "mode", "setup", "planted", "flags", "checker", "inspection", "expect", "why", "today",
                       "red_reason", "teeth", "today_teeth", "colour_note", "skip_if_root"})
EXPECT_REQUIRED = frozenset({"exit", "key_set", "status", "skipped", "ok", "rows_added", "checker", "resume",
                             "inputs"})
EXPECT_OPTIONAL = frozenset({"error_prefix", "type_name", "detail_holds", "detail_lacks", "sentinel", "checker_exit",
                             "resume_skip", "stamp_oracle", "stamp_null", "stamp_equals_probe", "inputs_paths", "pin",
                             "truthsnap_equal", "row_checker", "row_model"})
INSPECTION_KEYS = frozenset({"model", "independent_of", "status", "report", "expect_input_hash",
                             "expect_input_stamp"})
SETUP_VERBS = ("scripts_copy", "plant", "passrow", "probe", "pinspec", "mkdir", "touch", "rm", "db_text", "chmod")
PLANTED_VERBS = ("absent", "is_dir", "gate_lines", "hash_differs", "report_absent")


# ---- the key set KS and the value rules C-GATE-12 keeps in revision 7 (claims 0.3, 0.7) -------------------------
def ks(mode, pinned, error):
    """KS of claims 0.7: K13, + `pin` exactly when --pin-input was given, + `error` exactly when the exit reads 2,
    + `input_stamp` exactly in resume-only and inspection mode (every object of those modes, error objects included,
    never in checker mode)."""
    keys = set(K13) | ({"pin"} if pinned else set()) | ({"error"} if error else set())
    if mode in STAMP_MODES:
        keys.add("input_stamp")
    return frozenset(keys)


def assert_ks(obj, mode, pinned):
    """`set(obj) == KS` (with `==`, never a subset) and every value rule C-GATE-12 keeps in revision 7: `mode`; `ok`,
    `skipped` booleans and `exit` an int in 0..2; the `ok` identity; exit 1 exactly on a fail row; `inputs` rows sorted
    and once each; `input_hash` null exactly when `inputs` is []; `status`, `row_id`, `report_bytes` null together;
    `checker` an R-GATE-04 object on a checker-mode row, or on a checker-mode `internal_error` after the child
    started, never elsewhere; `resume` null on an inspection and on every error object of tokens 1 to 7; tokens 1
    and 2 before hashing, 3 to 7 after it, 3, 4 and 7 in inspection mode alone; `input_stamp` a 64-hex string or
    null exactly when `input_hash` is; a `pin` reading of R-GATE-12, null only when the stop came before the pins
    were read. Stands in for assert_k13 on resume-only and inspection objects (claims 0.7)."""
    assert mode in MODES, mode
    error = obj.get("exit") == 2
    want, got = ks(mode, pinned, error), set(obj)
    assert got == want, ("key set KS", "extra:", sorted(got - want), "missing:", sorted(want - got))
    assert obj["mode"] == mode, ("mode", obj["mode"], "want", mode)
    assert type(obj["ok"]) is bool and type(obj["skipped"]) is bool, ("ok, skipped booleans", obj["ok"], obj["skipped"])
    assert type(obj["exit"]) is int and obj["exit"] in (0, 1, 2), ("exit", obj["exit"])
    assert obj["status"] in ("pass", "fail", None), ("status", obj["status"])
    assert obj["ok"] is (obj["skipped"] or obj["status"] == "pass"), ("ok identity", obj["ok"], obj["skipped"],
                                                                       obj["status"])
    if not error:
        assert obj["exit"] == (1 if obj["status"] == "fail" else 0), ("exit for this outcome", obj["exit"],
                                                                       obj["status"])
    assert type(obj["slug"]) is str and type(obj["stage"]) is str, (obj["slug"], obj["stage"])
    inputs, digest = obj["inputs"], obj["input_hash"]
    assert type(inputs) is list, inputs
    for r in inputs:
        assert type(r) is dict and set(r) == {"path", "sha256"}, r
        assert type(r["path"]) is str and type(r["sha256"]) is str and HEX64.match(r["sha256"]), r
    paths = [r["path"] for r in inputs]
    assert paths == sorted(set(paths)), ("inputs sorted by path, each once", paths)
    assert digest is None or (type(digest) is str and HEX64.match(digest)), ("input_hash", digest)
    assert (digest is None) is (inputs == []), ("input_hash and inputs fill together", digest, inputs)
    for k in ("row_id", "report_bytes"):
        assert obj[k] is None or (type(obj[k]) is int and obj[k] >= 0), (k, obj[k])
    row = obj["row_id"] is not None
    assert (obj["status"] is not None) is row and (obj["report_bytes"] is not None) is row, (
        "status, row_id and report_bytes null together", obj["status"], obj["row_id"], obj["report_bytes"])
    resume, checker = obj["resume"], obj["checker"]
    assert resume is None or (type(resume) is dict and type(resume.get("skip")) is bool), ("resume", resume)
    if checker is not None:
        assert type(checker) is dict and set(checker) == CHECKER_KEYS_R2, ("checker object keys", checker)
        assert type(checker["name"]) is str and checker["name"], ("checker.name", checker)
        assert type(checker["argv"]) is list and checker["argv"], ("checker.argv", checker)
    if mode == "inspection":
        assert resume is None and obj["skipped"] is False and checker is None, (
            "an inspection never resumes and starts no checker", resume, obj["skipped"], checker)
    token = None
    if error:
        err = obj["error"]
        assert type(err) is str and ": " in err, ("error", err)
        token = err.split(": ", 1)[0]
        assert TOKEN.match(token) and token in TOKENS_R7, ("token", token)
        assert obj["ok"] is False and obj["skipped"] is False and not row, ("a refusal appends nothing", obj)
        if token in INSPECTION_TOKENS:
            assert mode == "inspection", ("an inspection token outside inspection mode", token, mode)
        if token in BEFORE_HASHING:
            assert digest is None, ("tokens 1 and 2 stop before the inputs hash", token, digest)
        elif token != "internal_error":
            assert digest is not None, ("tokens 3 to 7 come after the inputs hash", token)
        if token != "internal_error":
            assert resume is None and checker is None, ("tokens 1 to 7 stop before resume and before any checker",
                                                        token, resume, checker)
        else:
            assert checker is None or mode == "checker", ("a checker object outside checker mode", mode)
    elif mode == "inspection":
        assert row, ("an inspection that is not refused appends a row", obj)
    else:
        assert type(resume) is dict, ("resume ran", resume)
        if mode == "resume-only":
            assert not row and checker is None and obj["skipped"] is resume["skip"], ("a resume answer", obj)
        elif obj["skipped"]:
            assert resume["skip"] is True and not row and checker is None, ("a skip object", obj)
        else:
            assert row and checker is not None, ("a checker run that did not skip appends a row", obj)
    if mode in STAMP_MODES:
        s = obj["input_stamp"]
        assert s is None or (type(s) is str and HEX64.match(s)), ("input_stamp", s)
        assert (s is None) is (digest is None), ("input_stamp is null exactly when input_hash is", s, digest)
    if pinned:
        pins = obj["pin"] if type(obj["pin"]) is list else [obj["pin"]]
        assert pins, obj["pin"]
        for pin in pins:
            if pin is None:
                assert token in BEFORE_HASHING + ("internal_error",), (
                    "pin null only when the stop came before the pins were read", token)
                continue
            assert type(pin) is dict and set(pin) == PIN_KEYS, pin
            assert type(pin["spec"]) is str and type(pin["added"]) is bool and pin["reason"] in PIN_REASONS_R7, pin
            assert pin["added"] is (pin["reason"] is None), ("added exactly when no reason", pin)
            assert pin["path"] is None or type(pin["path"]) is str, pin
            assert not pin["added"] or type(pin["path"]) is str, pin


# ---- the round-4 oracles of claims 0.7, computed here (R17) ----------------------------------------------------
def stamp(repo, names):
    """STAMP(R, names): sha256 hex of, for each name in order, the `st_ctime_ns` of the name itself (`os.lstat`) and
    of the file it reaches (`os.stat`), each written in decimal and followed by a newline."""
    text = ""
    for name in names:
        full = os.path.join(repo, name)
        text += f"{os.lstat(full).st_ctime_ns}\n{os.stat(full).st_ctime_ns}\n"
    return hashlib.sha256(text.encode("ascii")).hexdigest()


def _snap_entry(path):
    st = os.lstat(path)
    if stat.S_ISREG(st.st_mode):
        with open(path, "rb") as f:
            body = ("file", f.read())
    elif stat.S_ISLNK(st.st_mode):
        body = ("link", os.readlink(path))
    elif stat.S_ISDIR(st.st_mode):
        body = ("dir", sorted(os.path.relpath(os.path.join(d, n), path)
                              for d, subdirs, names in os.walk(path) for n in subdirs + names))
    else:
        body = ("other", None)
    return body, st.st_mode, st.st_ino, st.st_mtime_ns


def truthsnap(repo):
    """TRUTHSNAP(G): whether `.truth/` exists, the sorted names in it, and per name its bytes (a folder: its listing),
    `st_mode`, `st_ino` and `st_mtime_ns`; equal before and after = `.truth/` left exactly as it was."""
    root = os.path.join(repo, ".truth")
    if not os.path.lexists(root):
        return {"exists": False}
    if not stat.S_ISDIR(os.lstat(root).st_mode):
        return {"exists": True, "folder": False, "self": _snap_entry(root)}
    names = sorted(os.listdir(root))
    return {"exists": True, "folder": True, "names": names,
            "entries": {n: _snap_entry(os.path.join(root, n)) for n in names}}


def store_state(repo):
    """E2 and TRUTHSNAP in one read: the record's bytes, its gate lines, the index's gate rows."""
    return {"truth": truthsnap(repo), "jsonl": jsonl_bytes(repo), "gates": len(gate_records(repo)),
            "count": sqlite_gate_count(repo)}


# ---- SCRIPTS_COPY and RAISING_LEDGER (claims 0.7 fault fixtures) -----------------------------------------------
def sibling_imports(path, folder):
    """The modules `path` imports that sit as `<name>.py` in `folder` (read from its import statements)."""
    with open(path, encoding="utf-8") as f:
        tree_ = ast.parse(f.read())
    names = set()
    for node in ast.walk(tree_):
        if isinstance(node, ast.Import):
            names.update(a.name.split(".")[0] for a in node.names)
        elif isinstance(node, ast.ImportFrom) and node.level == 0 and node.module:
            names.add(node.module.split(".")[0])
    return sorted(n for n in names if os.path.isfile(os.path.join(folder, n + ".py")))


def scripts_copy(dest):
    """SCRIPTS_COPY: a fresh folder holding the driver under test (SCRIPT, so the GATE_PHASE_SCRIPT override is
    copied as well) and every sibling module it and those modules import; run as `python3 -I <copy>/gate_phase.py`
    (no `-B`). Returns the copy's driver path."""
    src = os.path.dirname(os.path.abspath(SCRIPT))
    os.makedirs(dest)
    todo, done = [os.path.abspath(SCRIPT)], set()
    while todo:
        path = todo.pop()
        if path in done:
            continue
        done.add(path)
        shutil.copyfile(path, os.path.join(dest, os.path.basename(path)))
        todo.extend(os.path.join(src, n + ".py") for n in sibling_imports(path, src))
    assert os.path.isfile(os.path.join(dest, "ledger.py")), ("the driver imports no ledger.py beside it",
                                                             sorted(os.listdir(dest)))
    return os.path.join(dest, os.path.basename(SCRIPT))


def plant_in_ledger(ledger_py, statement, anchor="gate"):
    """RAISING_LEDGER's plant: `statement` becomes the first statement of one `Ledger` method in this copy of
    ledger.py, named by `anchor` (ANCHORS: `gate` the append, `init` the construction, `resume` the resume question).
    The anchor line must occur exactly once, so a changed signature fails the fixture loudly instead of running with
    no fault planted."""
    line_ = ANCHORS[anchor]
    method = line_.strip()[len("def "):].split("(")[0]
    with open(ledger_py, encoding="utf-8") as f:
        text = f.read()
    lines = text.split("\n")
    hits = [i for i, line in enumerate(lines) if line == line_]
    assert len(hits) == 1 and text.count(f"def {method}(") == 1, (
        "the Ledger anchor line must occur exactly once in ledger.py", anchor, len(hits),
        text.count(f"def {method}("))
    lines.insert(hits[0] + 1, "        " + statement)
    with open(ledger_py, "w", encoding="utf-8") as f:
        f.write("\n".join(lines))


def raising_ledger(dest, statement, anchor="gate"):
    """RAISING_LEDGER: a SCRIPTS_COPY whose ledger.py raises through `statement` first thing in the `Ledger` method
    `anchor` names (default `gate`, the row's append)."""
    script = scripts_copy(dest)
    plant_in_ledger(os.path.join(dest, "ledger.py"), statement, anchor)
    return script


# ---- PASSROW, PROBE, INSPECT, REPORT (claims 0.7) ---------------------------------------------------------------
def passrow(site, script):
    """PASSROW(G): one pass row on slug acme, stage spec, recorded by the driver under test itself."""
    p, _ = site.run_driver(site.driver_cmd(DEFAULT_FLAGS, checker=OK, script=script), script=script)
    obj = one_object(p)
    assert (p.returncode, obj.get("status"), obj.get("row_id")) == (0, "pass", 1), ("PASSROW did not land",
                                                                                   p.returncode, obj)
    assert len(gate_records(site.repo)) == 1 and sqlite_gate_count(site.repo) == 1, "PASSROW: one row in both stores"


def input_flags(flags):
    out = []
    for value in flag_inputs(flags):
        out += ["--input", value]
    return out


def probe(site, script, flags, slug="acme"):
    """PROBE(G, inputs): one --resume-only run on STAGE_I over the case's inputs; returns (h, s) = its `input_hash`
    and `input_stamp`."""
    pflags = ["--stage", STAGE_I] + input_flags(flags) + ["--resume-only"]
    p, _ = site.run_driver(site.driver_cmd(pflags, slug=slug, script=script), script=script)
    obj = one_object(p)
    assert p.returncode == 0 and "error" not in obj, ("PROBE refused", p.returncode, obj.get("error"))
    h, s = obj.get("input_hash"), obj.get("input_stamp", ABSENT)
    assert type(h) is str and HEX64.match(h), ("PROBE: input_hash", h)
    assert type(s) is str and HEX64.match(s), (
        "PROBE: the resume-only answer holds no 64-hex input_stamp (R-GATE-02 revision 7 prints one)", s)
    return h, s


def report_file(site, report):
    """REPORT(st, body): a file whose first line reads `verdict: <st>`; "missing" names a path never written."""
    if report == "missing":
        return os.path.join(site.insp, "r4-never-written.md")
    path = os.path.join(site.insp, "r4-report.md")
    write_file(path, f"verdict: {report['verdict']}\n{report['body']}")
    return path


def inspect_tail(insp, report, h, s):
    """INSPECT(M, A, st, F, h, s) after the common flags (stage STAGE_I): the six inspection flags."""
    return ["--inspection", "--model", insp["model"], "--independent-of", insp["independent_of"],
            "--status", insp["status"], "--report-file", report, "--expect-input-hash", h,
            "--expect-input-stamp", s]


def plant_pinspec(site):
    """PINSPEC(PIN_OK) of claims 0.5: docs/specs/a.md pins docs/specs/pulls/a.json by its sha256 (computed here)."""
    write_file(site.path(PULL_REL), PULL_TEXT)
    write_file(site.path(PINSPEC_REL), f"# A\n\n> pull: pulls/a.json sha256:{sha256_bytes(PULL_TEXT.encode())}\n")


# ---- one round-4 fixture case ----------------------------------------------------------------------------------
def r4_cases(name):
    data = fixture(name)
    assert data["claim"] == name.split(".")[0] and data["why"], name
    return data["round4_cases"]


def verb_of(step):
    verbs = [k for k in step if k in SETUP_VERBS]
    assert len(verbs) == 1 and set(step) <= {verbs[0], "statement"}, ("one setup verb per step", step)
    return verbs[0]


def validate(case):
    """A case names only keys this module reads (a key nobody reads passes for nothing, claims §5), its colour and,
    when RED, the assert expected to fail; its literal key set agrees with KS for its mode and outcome."""
    assert set(case) <= CASE_KEYS, ("unknown case keys", sorted(set(case) - CASE_KEYS))
    assert case["name"] and case["why"], case.get("name")
    assert case["today"] in ("RED", "GREEN"), case["today"]
    assert case["today"] == "GREEN" or case.get("red_reason"), ("a RED case names its red_reason", case["name"])
    assert case.get("teeth"), ("a case names the faults of the stand-in that turn it red", case["name"])
    assert (case["today"] == "GREEN") is ("today_teeth" in case), (
        "a GREEN case is a pin and names today_teeth, the faults of today's driver that turn it red; a RED case names none",
        case["name"])
    assert case["today"] == "RED" or (case["today_teeth"] and all(isinstance(t, str) and t for t in case["today_teeth"])), (
        "today_teeth: a non-empty list of words", case["name"])
    mode, flags, exp, insp = case["mode"], case["flags"], case["expect"], case["inspection"]
    assert mode in MODES, mode
    assert ("--resume-only" in flags) is (mode == "resume-only"), flags
    assert (insp is not None) is (mode == "inspection") and (case["checker"] is not None) is (mode == "checker")
    assert EXPECT_REQUIRED <= set(exp) <= EXPECT_REQUIRED | EXPECT_OPTIONAL, (
        "expect keys", sorted(EXPECT_REQUIRED - set(exp)), sorted(set(exp) - EXPECT_REQUIRED - EXPECT_OPTIONAL))
    assert exp["key_set"] == sorted(exp["key_set"]), "key_set is a sorted literal list"
    assert set(exp["key_set"]) == ks(mode, "--pin-input" in flags, exp["exit"] == 2), (
        "the fixture's literal key set disagrees with KS", case["name"])
    assert ("error_prefix" in exp) is (exp["exit"] == 2), case["name"]
    assert "error_prefix" not in exp or exp["error_prefix"].endswith(": "), exp.get("error_prefix")
    assert exp["inputs"] in ("oracle", "empty") and exp["resume"] in ("oracle", "null", "by_child"), exp
    assert exp["checker"] in ("object", "null", "by_child"), exp["checker"]
    if "by_child" in (exp["resume"], exp["checker"]):  # a driver may build the Ledger before or after the child
        assert mode == "checker" and any("$HIT" in part for part in case["checker"]), (
            "by_child reads whether the child ran: a checker case whose child writes $HIT", case["name"])
    verbs = [verb_of(s) for s in case["setup"]]
    assert "scripts_copy" not in verbs[1:], "scripts_copy comes first: every later run uses the copy"
    planted_faults = [s for s in case["setup"] if "plant" in s or s.get("scripts_copy") == "raising"]
    assert len(planted_faults) <= 1, ("one planted fault per case: a mutant plants one", case["name"])
    for i, step in enumerate(case["setup"]):
        if "plant" in step:
            assert step["plant"] in ANCHORS and step.get("statement"), ("a plant names an anchor and a statement", step)
            assert verbs[:i].count("scripts_copy") == 1 and case["setup"][0].get("scripts_copy") == "plain", (
                "a plant changes the plain copy made first (RAISING_LEDGER = SCRIPTS_COPY + one statement)", step)
    tail = verbs[verbs.index("chmod"):] if "chmod" in verbs else []
    assert all(v == "chmod" for v in tail), "chmod steps come last (TRUTHSNAP is read before the modes are planted)"
    assert bool(tail) is bool(case.get("skip_if_root")), "a chmod case skips as root (claims 0.7 Permissions)"
    for fact in case.get("planted", []):
        assert len(fact) == 1 and next(iter(fact)) in PLANTED_VERBS, fact
    if insp is not None:
        assert set(insp) == INSPECTION_KEYS and flag_value(flags, "--stage") == STAGE_I, insp
        sources = (insp["expect_input_hash"], insp["expect_input_stamp"])
        assert set(sources) <= {"probe", "HASH0"}, insp
        if "probe" in sources:
            assert "probe" in verbs, ("an INSPECT line carries the values of a PROBE made before it (0.7)", insp)
        else:
            assert any("absent" in fact for fact in case.get("planted", [])), (
                "HASH0 on both --expect-* flags only where the PROBE would itself refuse (an input planted absent)",
                insp)
    if exp.get("stamp_equals_probe"):
        assert "probe" in verbs, case["name"]


class R4Run:
    def __init__(self, **kw):
        self.__dict__.update(kw)


def check_planted(site, fact, digest, h_s, report):
    """A pair case asserts each planted fault before the run (C-GATE-13 round 4), so a wrong order cannot hide behind
    a fault that never took hold."""
    verb, value = next(iter(fact.items()))
    if verb == "absent":
        assert not os.path.lexists(site.path(value)), ("planted: absent", value)
    elif verb == "is_dir":
        assert stat.S_ISDIR(os.lstat(site.path(value)).st_mode), ("planted: a folder", value)
    elif verb == "gate_lines":
        assert len(gate_records(site.repo)) == value, ("planted: gate lines in the record", value)
    elif verb == "hash_differs":
        assert h_s is not None and digest is not None and HASH0 != h_s[0] == digest, (
            "planted: HASH0 differs from the hash found", h_s, digest)
    elif verb == "report_absent":
        assert report is not None and not os.path.lexists(report), ("planted: no report file", report)


def run_r4(site, case):
    """Setup verbs in order, the planted facts, the oracles from the bytes right before the run (R17), the store
    state, the planted modes (asserted to hold, restored in `finally`), the run, the store state again."""
    validate(case)
    if case.get("skip_if_root") and os.geteuid() == 0:
        pytest.skip("running as root: a mode bit does not stop root (claims 0.7 Permissions)")
    exp = case["expect"]
    hit = os.path.join(mkdir(os.path.join(site.base, "hits")), "hit")  # outside the repo: a 0555 repo cannot hide it

    def expand(value):
        if isinstance(value, list):
            return [expand(v) for v in value]
        return value.replace("$HIT", hit).replace("$PY", PY) if isinstance(value, str) else value

    flags = expand(case["flags"])
    script, h_s, chmods = SCRIPT, None, []
    for step in case["setup"]:
        verb = verb_of(step)
        if verb == "scripts_copy":
            dest = os.path.join(site.base, "scripts-copy")
            script = (scripts_copy(dest) if step["scripts_copy"] == "plain"
                      else raising_ledger(dest, step["statement"]))
        elif verb == "plant":  # after the copy, and after any passrow that needs the working ledger
            plant_in_ledger(os.path.join(os.path.dirname(script), "ledger.py"), step["statement"], step["plant"])
        elif verb == "passrow":
            passrow(site, script)
        elif verb == "probe":
            h_s = probe(site, script, flags)
        elif verb == "pinspec":
            plant_pinspec(site)
        elif verb == "mkdir":
            os.makedirs(site.path(step["mkdir"]))
            assert stat.S_ISDIR(os.lstat(site.path(step["mkdir"])).st_mode), step
        elif verb == "touch":
            write_file(site.path(step["touch"]), "")
        elif verb == "rm":
            os.remove(site.path(step["rm"]))
            assert not os.path.lexists(site.path(step["rm"])), step
        elif verb == "db_text":
            os.makedirs(os.path.dirname(db_path(site.repo)), exist_ok=True)
            with open(db_path(site.repo), "wb") as f:
                f.write(step["db_text"].encode("utf-8"))
            with open(db_path(site.repo), "rb") as f:
                assert f.read() == step["db_text"].encode("utf-8"), "planted: the index holds the text"
        elif verb == "chmod":
            chmods.append((step["chmod"][0], int(step["chmod"][1], 8)))
    insp, report = case["inspection"], None
    if insp is not None:
        report = report_file(site, insp["report"])
        h = h_s[0] if insp["expect_input_hash"] == "probe" else HASH0
        s = h_s[1] if insp["expect_input_stamp"] == "probe" else HASH0
        flags = flags + inspect_tail(insp, report, h, s)
    tail = expand(case["checker"]) if case["checker"] is not None else None
    inputs_paths = exp.get("inputs_paths") or flag_inputs(case["flags"])
    digest, rows = oracle_inputs(site.repo, inputs_paths)
    for fact in case.get("planted", []):
        check_planted(site, fact, digest, h_s, report)
    oracle_resume = None
    if exp["resume"] in ("oracle", "by_child"):
        oracle_resume = resume_on(take_copy(site), "acme", flag_value(flags, "--stage"), inputs_paths, site.repo)
        assert oracle_resume is not None, "ledger.py resume could not answer on the pre-run copy"
    cmd = site.driver_cmd(flags, checker=tail, script=script)
    before, modes = store_state(site.repo), {}
    try:
        for rel, bits in chmods:
            full = site.path(rel)
            modes.setdefault(rel, stat.S_IMODE(os.lstat(full).st_mode))
            os.chmod(full, bits)
            assert stat.S_IMODE(os.lstat(full).st_mode) == bits, ("the planted mode did not take hold", rel, oct(bits))
        proc, wall = site.run_driver(cmd, script=script)
    finally:
        for rel, old in reversed(list(modes.items())):
            os.chmod(site.path(rel), old)
    return R4Run(case=case, proc=proc, wall=wall, flags=flags, tail=tail, hit=hit, digest=digest, rows=rows,
                 probe=h_s, oracle_resume=oracle_resume, before=before, after=store_state(site.repo))


def check_r4(site, r):
    """E1 + E3 + E2 and the oracles, behaviour first, the key set last (a red names the first thing that moved)."""
    case, exp, p = r.case, r.case["expect"], r.proc
    mode, pinned, stage = case["mode"], "--pin-input" in r.flags, flag_value(r.flags, "--stage")
    obj = one_object(p)
    assert obj.get("exit", ABSENT) == p.returncode, ("the exit field differs from the process exit", obj.get("exit"),
                                                     p.returncode)
    assert p.returncode == exp["exit"], ("exit", p.returncode, "want", exp["exit"], obj.get("error"),
                                         stderr_text(p)[-300:])
    err = obj.get("error", ABSENT)
    if "error_prefix" in exp:
        assert type(err) is str and err.startswith(exp["error_prefix"]), ("error", err, "want prefix",
                                                                          exp["error_prefix"])
        detail = err[len(exp["error_prefix"]):]
        if "type_name" in exp:
            assert exp["type_name"] in detail, ("the detail names the exception's type", detail, exp["type_name"])
        for s in exp.get("detail_holds", ()):
            assert s in detail, ("the detail names", s, detail)
        for s in exp.get("detail_lacks", ()):
            assert s not in detail, ("the detail must not name", s, detail)
    else:
        assert err == ABSENT, ("an error key off exit 2", err)
    assert (obj.get("status"), obj.get("skipped"), obj.get("ok")) == (exp["status"], exp["skipped"], exp["ok"]), (
        "status, skipped, ok", obj.get("status"), obj.get("skipped"), obj.get("ok"))
    assert (obj.get("slug"), obj.get("stage"), obj.get("mode")) == ("acme", stage, mode), (
        obj.get("slug"), obj.get("stage"), obj.get("mode"))
    # inputs: the 0.1 oracle from the bytes on disk right before the run
    if exp["inputs"] == "empty":
        assert (obj.get("input_hash"), obj.get("inputs")) == (None, []), ("tokens 1 and 2 stop before hashing",
                                                                          obj.get("input_hash"), obj.get("inputs"))
    else:
        assert r.digest is not None and (obj.get("input_hash"), obj.get("inputs")) == (r.digest, r.rows), (
            "inputs vs the 0.1 oracle", obj.get("input_hash"), obj.get("inputs"), r.digest)
    # input_stamp: STAMP from the change times, read after the driver exited and before any input was touched
    found = obj.get("input_stamp", ABSENT)
    if exp.get("stamp_null"):
        assert found is None, ("input_stamp null beside input_hash null", found)
    if exp.get("stamp_oracle"):
        want = stamp(site.repo, [row["path"] for row in r.rows])
        assert found == want, ("input_stamp vs STAMP", found, want)
    if exp.get("stamp_equals_probe"):
        assert (obj.get("input_hash"), found) == r.probe, ("hash and stamp found vs the PROBE's", obj.get("input_hash"),
                                                           found, r.probe)
    # resume: ledger.py's own answer on the pre-run copy where resume ran, null where the stop came first. `by_child`
    # (a fault at the Ledger's construction, claims 0.7): a driver may build the Ledger before resume or only at the
    # append, so the sentinel of the child decides. A child that ran means resume was asked and answered; no child
    # means null or the answer (the driver may have asked resume without a Ledger when .truth stood absent).
    ran = os.path.exists(r.hit)
    if exp["resume"] == "null":
        assert obj.get("resume") is None, ("resume null", obj.get("resume"))
    elif exp["resume"] == "by_child" and not ran:
        assert obj.get("resume") in (None, r.oracle_resume), ("resume with no child: null or ledger.py's answer",
                                                              obj.get("resume"), r.oracle_resume)
    else:
        assert obj.get("resume") == r.oracle_resume, ("resume vs ledger.py resume", obj.get("resume"), r.oracle_resume)
    if "resume_skip" in exp:
        assert type(obj["resume"]) is dict and obj["resume"].get("skip") is exp["resume_skip"], obj["resume"]
    # the checker object
    ch = obj.get("checker", ABSENT)
    want_checker = ("object" if ran else "null") if exp["checker"] == "by_child" else exp["checker"]
    if want_checker == "null":
        assert ch is None, ("checker null: no child started", ch, "child ran" if ran else "no child")
    else:
        assert type(ch) is dict and set(ch) == CHECKER_KEYS_R2 and ch["argv"] == r.tail, ("the checker object", ch)
        assert type(ch["name"]) is str and ch["name"], ("checker.name set", ch)
        if "checker_exit" in exp:
            assert ch["exit"] == exp["checker_exit"], ("checker.exit", ch["exit"], exp["checker_exit"])
    if "pin" in exp:
        assert obj.get("pin", ABSENT) == exp["pin"], ("the pin reading", obj.get("pin", ABSENT), exp["pin"])
    # E2: both stores read back by the test
    added = (r.after["gates"] - r.before["gates"], (r.after["count"] or 0) - (r.before["count"] or 0))
    assert added == (exp["rows_added"], exp["rows_added"]), ("rows added (record, index)", added, exp["rows_added"])
    if exp["rows_added"] == 0:
        assert (obj.get("row_id"), obj.get("report_bytes")) == (None, None), (obj.get("row_id"),
                                                                              obj.get("report_bytes"))
        assert r.after["jsonl"] == r.before["jsonl"], "the record's bytes changed without a row"
    else:
        (_, rec), row = gate_records(site.repo)[-1], sqlite_gate_rows(site.repo)[-1]
        assert obj["row_id"] == rec["id"] == row["id"], (obj["row_id"], rec["id"], row["id"])
        assert {k: rec[k] for k in SQLITE_COLS} == row, ("record line vs index row", rec, row)
        assert (rec["slug"], rec["stage"], rec["status"]) == ("acme", stage, obj["status"]), rec
        assert rec["input_hash"] == r.digest and json.loads(rec["inputs"]) == r.rows, rec
        assert obj["report_bytes"] == len(rec["report"].encode("utf-8")), (obj["report_bytes"], rec["report"][:80])
        if "row_checker" in exp:
            assert rec["checker"] == exp["row_checker"], (rec["checker"], exp["row_checker"])
        if "row_model" in exp:
            assert rec["model"] == exp["row_model"], (rec["model"], exp["row_model"])
    if "sentinel" in exp:
        assert os.path.exists(r.hit) is exp["sentinel"], ("the checker's sentinel", os.path.exists(r.hit))
    if exp.get("truthsnap_equal"):
        assert r.after["truth"] == r.before["truth"], (".truth/ changed", r.before["truth"], r.after["truth"])
    # last: the literal key set of the fixture (==, never a subset), then KS and its value rules
    assert set(obj) == set(exp["key_set"]), ("key set", "extra:", sorted(set(obj) - set(exp["key_set"])),
                                             "missing:", sorted(set(exp["key_set"]) - set(obj)))
    assert_ks(obj, mode, pinned)
    return obj


# =================================================================================================================
# C-GATE-12 · One JSON object on stdout, the key set KS, and `ok` that cannot lie (round 4)
# =================================================================================================================
@pytest.mark.parametrize("case", r4_cases("C-GATE-12.json-tokens"), ids=case_ids)
def test_C_GATE_12_r4_key_set_is_ks_by_mode_and_outcome(site, case):
    """@claim C-GATE-12 — round 4 (R-GATE-05, revision 7): every object's key set is KS, compared whole with ==:
    K13 on a checker row (4a) and a skip (4h), K13 + `pin` under --pin-input on a row (4b) and on a token-5 error
    object whose pin holds its reading (4g), K13 + `input_stamp` on a resume-only answer, miss and hit (4c), and an
    inspection row, pass (4d) and fail (g2, carried from the locked g2 by the 0.7 carry rule), K13 + `error` +
    `input_stamp` on a resume-only `input_missing` object with the stamp null beside `input_hash: null` (4e) and on
    an inspection `same_model` object with both filled (4f); `input_stamp` equals STAMP. Today: 4a, 4b, 4g, 4h GREEN
    (pins; teeth M58); 4c, 4c2, 4e RED (no `input_stamp`), 4d, g2, 4f RED (the PROBE answer holds no stamp, and the
    INSPECT line is a usage refusal on the revision-2 parser). M59 turns 4e and 4f red, JT-8 4c, 4c2, 4d and g2."""
    check_r4(site, run_r4(site, case))


def drive_r4(site, flags, checker=None, slug="acme"):
    """One hand-written round-4 run with the universal checks: one strict object, the exit echoed, slug and stage
    echoed, TREE(G), the input mtimes and the empty folders untouched. Returns the locked Outcome; the caller asserts
    the row and runs assert_ks."""
    before = site.snapshot()
    p, wall = site.run_driver(site.driver_cmd(flags, checker=checker, slug=slug))
    obj = one_object(p)
    after = site.assert_untouched(before)
    assert obj["exit"] == p.returncode, (obj["exit"], p.returncode, stderr_text(p)[-300:])
    assert (obj["slug"], obj["stage"]) == (slug, flag_value(flags, "--stage")), (obj["slug"], obj["stage"])
    return Outcome(p, wall, obj, list(checker) if checker else None, before, after)


def test_C_GATE_12_r4_slug_and_stage_echo_the_flags_in_every_mode_ks(site):
    """@claim C-GATE-12 — round 4, carried (claims 0.7 carry rule) from the round-3 slug and stage test: slug `beta-2`
    on stage `dashboard-match` (checker row 1), then a PROBE and an INSPECT row on `spec-inspection` (row 2, the
    PROBE's hash and stamp), then `--resume-only` on `dashboard-match` answering skip on row 1; each object echoes
    its slug and stage, its `mode` is its own and its key set is KS (K13, K13 + `input_stamp`, K13 + `input_stamp`);
    the rows carry the same slug and stage. A constant slug or stage dies here alone (claims C-GATE-12, JT-9). Today
    RED: the PROBE answer holds no `input_stamp` (the first step already echoes)."""
    slug, inputs = "beta-2", DEFAULT_FLAGS[2:]
    out1 = drive_r4(site, ["--stage", "dashboard-match"] + inputs, checker=OK, slug=slug)
    rec1 = expect_one_row(site, out1, "pass", 0, row_id=1, slug=slug)
    assert rec1["stage"] == "dashboard-match", rec1
    h, s = probe(site, SCRIPT, inputs, slug=slug)
    report = report_file(site, {"verdict": "pass", "body": "fine\n"})
    insp = {"model": "opus", "independent_of": "fable", "status": "pass"}
    out2 = drive_r4(site, ["--stage", STAGE_I] + inputs + inspect_tail(insp, report, h, s), slug=slug)
    rec2 = expect_one_row(site, out2, "pass", 0, row_id=2, slug=slug)
    assert rec2["stage"] == STAGE_I and (out2.obj["input_hash"], out2.obj["input_stamp"]) == (h, s), (rec2, out2.obj)
    out3 = drive_r4(site, ["--stage", "dashboard-match"] + inputs + ["--resume-only"], slug=slug)
    assert (out3.proc.returncode, out3.obj["skipped"], out3.obj["ok"]) == (0, True, True), out3.obj
    assert out3.obj["resume"]["gate_id"] == 1, out3.obj["resume"]
    for out, mode in ((out1, "checker"), (out2, "inspection"), (out3, "resume-only")):
        assert_ks(out.obj, mode, False)


def _sample(mode, **kw):
    """A well-formed object of `mode` for the self-check below; a key set to None-sentinel _DROP is removed."""
    obj = {"ok": False, "exit": 0, "slug": "acme", "stage": "spec", "mode": mode, "skipped": False, "status": None,
           "row_id": None, "input_hash": "a" * 64, "inputs": [{"path": "docs/a.md", "sha256": "b" * 64}],
           "checker": None, "resume": None, "report_bytes": None}
    if mode in STAMP_MODES:
        obj["input_stamp"] = "c" * 64
    obj.update(kw)
    return {k: v for k, v in obj.items() if v is not _DROP}


_DROP = object()
_MISS = {"skip": False, "reason": "no gate yet", "input_hash": "a" * 64}
_HIT = {"skip": True, "reason": "latest gate passed on these inputs", "input_hash": "a" * 64, "gate_id": 1}
_CHECKER = {"name": "python3", "argv": ["python3", "-c", "pass"], "exit": 0, "stdout_bytes": 0, "stderr_bytes": 0,
            "seconds": 0.01}
_ROW = dict(ok=True, status="pass", row_id=1, report_bytes=0)
_PIN = {"spec": "docs/specs/a.md", "path": "docs/specs/pulls/a.json", "added": True, "reason": None}
_NOHASH = dict(input_hash=None, inputs=[])


def _err(token, **kw):
    out = dict(exit=2, error=f"{token}: detail", **kw)
    return out


GOOD = [
    ("checker pass row", "checker", False, _sample("checker", checker=_CHECKER, resume=_MISS, **_ROW)),
    ("checker fail row", "checker", False, _sample("checker", exit=1, status="fail", row_id=2, report_bytes=3,
                                                   checker=dict(_CHECKER, exit=1), resume=_MISS)),
    ("checker skip", "checker", False, _sample("checker", ok=True, skipped=True, resume=_HIT)),
    ("checker token 5", "checker", False, _sample("checker", **_err("ledger_unwritable"))),
    ("checker token 1", "checker", False, _sample("checker", **_err("input_missing"), **_NOHASH)),
    ("checker token 8 after the child", "checker", False,
     _sample("checker", **_err("internal_error"), checker=_CHECKER, resume=_MISS)),
    ("pinned row", "checker", True, _sample("checker", checker=_CHECKER, resume=_MISS, pin=_PIN, **_ROW)),
    ("pinned token 1", "checker", True, _sample("checker", **_err("input_missing"), pin=None, **_NOHASH)),
    ("pinned token 5", "checker", True, _sample("checker", **_err("ledger_unwritable"), pin=_PIN)),
    ("resume-only miss", "resume-only", False, _sample("resume-only", resume=_MISS)),
    ("resume-only hit", "resume-only", False, _sample("resume-only", ok=True, skipped=True, resume=_HIT)),
    ("resume-only token 1", "resume-only", False,
     _sample("resume-only", **_err("input_missing"), input_stamp=None, **_NOHASH)),
    ("resume-only token 6", "resume-only", False, _sample("resume-only", **_err("ledger_stale"))),
    ("inspection row", "inspection", False, _sample("inspection", stage="spec-inspection", **_ROW)),
    ("inspection token 3", "inspection", False, _sample("inspection", **_err("same_model"))),
    ("inspection token 8", "inspection", False, _sample("inspection", **_err("internal_error"))),
    ("checker token 2", "checker", False, _sample("checker", **_err("input_unreadable"), **_NOHASH)),
    ("inspection token 4", "inspection", False, _sample("inspection", **_err("report_unreadable"))),
    ("inspection token 7", "inspection", False, _sample("inspection", **_err("inputs_changed"))),
    ("resume-only token 5", "resume-only", False, _sample("resume-only", **_err("ledger_unwritable"))),
]

BAD = [
    ("M58: input_stamp on a checker row", "checker", False,
     _sample("checker", checker=_CHECKER, resume=_MISS, input_stamp="c" * 64, **_ROW)),
    ("M58: input_stamp on a checker skip", "checker", False,
     _sample("checker", ok=True, skipped=True, resume=_HIT, input_stamp="c" * 64)),
    ("M58: input_stamp null on a checker error object", "checker", False,
     _sample("checker", **_err("ledger_unwritable"), input_stamp=None)),
    ("a resume-only answer without input_stamp", "resume-only", False,
     _sample("resume-only", resume=_MISS, input_stamp=_DROP)),
    ("an inspection row without input_stamp", "inspection", False,
     _sample("inspection", input_stamp=_DROP, **_ROW)),
    ("M59: a resume-only error object without input_stamp", "resume-only", False,
     _sample("resume-only", **_err("input_missing"), input_stamp=_DROP, **_NOHASH)),
    ("M59: an inspection error object without input_stamp", "inspection", False,
     _sample("inspection", **_err("same_model"), input_stamp=_DROP)),
    ("input_stamp null beside a digest", "resume-only", False, _sample("resume-only", resume=_MISS, input_stamp=None)),
    ("input_stamp filled beside input_hash null", "resume-only", False,
     _sample("resume-only", **_err("input_missing"), **_NOHASH)),
    ("input_stamp in upper case", "resume-only", False, _sample("resume-only", resume=_MISS, input_stamp="C" * 64)),
    ("input_stamp 63 digits", "resume-only", False, _sample("resume-only", resume=_MISS, input_stamp="c" * 63)),
    ("input_stamp a number", "resume-only", False, _sample("resume-only", resume=_MISS, input_stamp=7)),
    ("pin missing under --pin-input", "checker", True, _sample("checker", checker=_CHECKER, resume=_MISS, **_ROW)),
    ("pin without --pin-input", "checker", False,
     _sample("checker", checker=_CHECKER, resume=_MISS, pin=_PIN, **_ROW)),
    ("pin null on a token-5 object", "checker", True, _sample("checker", **_err("ledger_unwritable"), pin=None)),
    ("pin reason outside the R-GATE-12 table", "checker", True,
     _sample("checker", checker=_CHECKER, resume=_MISS, pin=dict(_PIN, added=False, reason="gone"), **_ROW)),
    ("error key on exit 0", "checker", False, _sample("checker", ok=True, skipped=True, resume=_HIT, error="x: y")),
    ("exit 2 without an error key", "checker", False, _sample("checker", exit=2)),
    ("an extra key", "checker", False, _sample("checker", ok=True, skipped=True, resume=_HIT, driver=True)),
    ("an unknown token", "checker", False, _sample("checker", **_err("ledger_broken"))),
    ("same_model in checker mode", "checker", False, _sample("checker", **_err("same_model"))),
    ("inputs_changed in resume-only mode", "resume-only", False, _sample("resume-only", **_err("inputs_changed"))),
    ("token 6 with the inputs unhashed", "resume-only", False,
     _sample("resume-only", **_err("ledger_stale"), input_stamp=None, **_NOHASH)),
    ("token 1 with the inputs hashed", "checker", False, _sample("checker", **_err("input_missing"))),
    ("token 5 carrying a resume answer", "checker", False, _sample("checker", **_err("ledger_unwritable"),
                                                                   resume=_MISS)),
    ("token 5 carrying a checker object", "checker", False, _sample("checker", **_err("ledger_unwritable"),
                                                                    checker=_CHECKER)),
    ("token 8 with a checker object in inspection mode", "inspection", False,
     _sample("inspection", **_err("internal_error"), checker=_CHECKER)),
    ("an inspection carrying a resume answer", "inspection", False, _sample("inspection", resume=_MISS, **_ROW)),
    ("token 8 with status fail and exit 2", "checker", False,
     _sample("checker", **_err("internal_error"), status="fail", row_id=1, report_bytes=1, checker=_CHECKER,
             resume=_MISS)),
    ("ok 1 for true", "checker", False, _sample("checker", checker=_CHECKER, resume=_MISS, **dict(_ROW, ok=1))),
    ("exit 0.0 for 0", "checker", False, _sample("checker", checker=_CHECKER, resume=_MISS, exit=0.0,
                                                 **{k: v for k, v in _ROW.items()})),
    ("status fail with ok true", "checker", False,
     _sample("checker", exit=1, ok=True, status="fail", row_id=1, report_bytes=1, checker=_CHECKER, resume=_MISS)),
    ("row_id set while status is null", "checker", False,
     _sample("checker", ok=True, skipped=True, resume=_HIT, row_id=4)),
    ("a resume-only answer that skipped against its resume", "resume-only", False,
     _sample("resume-only", ok=True, skipped=True, resume=_MISS)),
    ("a checker row without a checker object", "checker", False, _sample("checker", resume=_MISS, **_ROW)),
    # the value rules each stand alone: one sample per rule that no other rule above would also refuse
    ("mode names another mode", "resume-only", False, dict(_sample("resume-only", resume=_MISS), mode="checker")),
    ("skipped 0 for false", "checker", False, _sample("checker", checker=_CHECKER, resume=_MISS, skipped=0, **_ROW)),
    ("status outside pass and fail", "checker", False,
     _sample("checker", checker=_CHECKER, resume=_MISS, ok=False, status="skip", row_id=1, report_bytes=0)),
    ("exit 1 on a pass row", "checker", False, _sample("checker", checker=_CHECKER, resume=_MISS, exit=1, **_ROW)),
    ("exit 0 on a fail row", "checker", False,
     _sample("checker", exit=0, status="fail", row_id=1, report_bytes=1, checker=dict(_CHECKER, exit=1),
             resume=_MISS)),
    ("slug null", "checker", False, _sample("checker", checker=_CHECKER, resume=_MISS, slug=None, **_ROW)),
    ("stage a number", "checker", False, _sample("checker", checker=_CHECKER, resume=_MISS, stage=7, **_ROW)),
    ("inputs an object, not a list", "checker", False,
     _sample("checker", checker=_CHECKER, resume=_MISS, inputs={}, **_ROW)),
    ("an inputs entry with an extra key", "checker", False,
     _sample("checker", checker=_CHECKER, resume=_MISS,
             inputs=[{"path": "docs/a.md", "sha256": "b" * 64, "size": 3}], **_ROW)),
    ("an inputs entry with a 63-digit sha256", "checker", False,
     _sample("checker", checker=_CHECKER, resume=_MISS, inputs=[{"path": "docs/a.md", "sha256": "b" * 63}], **_ROW)),
    ("inputs out of order", "checker", False,
     _sample("checker", checker=_CHECKER, resume=_MISS,
             inputs=[{"path": "docs/b.md", "sha256": "b" * 64}, {"path": "docs/a.md", "sha256": "b" * 64}], **_ROW)),
    ("inputs repeat a path", "checker", False,
     _sample("checker", checker=_CHECKER, resume=_MISS,
             inputs=[{"path": "docs/a.md", "sha256": "b" * 64}] * 2, **_ROW)),
    ("input_hash in upper case", "checker", False,
     _sample("checker", checker=_CHECKER, resume=_MISS, input_hash="A" * 64, **_ROW)),
    ("input_hash null beside inputs", "checker", False,
     _sample("checker", checker=_CHECKER, resume=_MISS, input_hash=None, **_ROW)),
    ("input_hash filled beside no inputs", "checker", False,
     _sample("checker", checker=_CHECKER, resume=_MISS, inputs=[], **_ROW)),
    ("row_id negative", "checker", False,
     _sample("checker", checker=_CHECKER, resume=_MISS, **dict(_ROW, row_id=-1))),
    ("report_bytes a string", "checker", False,
     _sample("checker", checker=_CHECKER, resume=_MISS, **dict(_ROW, report_bytes="0"))),
    ("a row without report_bytes", "checker", False,
     _sample("checker", checker=_CHECKER, resume=_MISS, **dict(_ROW, report_bytes=None))),
    ("resume.skip a string", "checker", False,
     _sample("checker", checker=_CHECKER, resume=dict(_MISS, skip="no"), **_ROW)),
    ("a checker object without its seconds", "checker", False,
     _sample("checker", checker={k: v for k, v in _CHECKER.items() if k != "seconds"}, resume=_MISS, **_ROW)),
    ("a checker object with an empty name", "checker", False,
     _sample("checker", checker=dict(_CHECKER, name=""), resume=_MISS, **_ROW)),
    ("a checker object with an empty argv", "checker", False,
     _sample("checker", checker=dict(_CHECKER, argv=[]), resume=_MISS, **_ROW)),
    ("an error text without a detail", "checker", False, _sample("checker", exit=2, error="ledger_unwritable")),
    ("token 8 with a checker object in resume-only mode", "resume-only", False,
     _sample("resume-only", **_err("internal_error"), checker=_CHECKER, resume=_MISS)),
    ("an inspection answer without a row", "inspection", False, _sample("inspection")),
    ("a checker skip without a resume answer", "checker", False, _sample("checker", ok=True, skipped=True)),
    ("a checker skip whose resume says run", "checker", False,
     _sample("checker", ok=True, skipped=True, resume=_MISS)),
    ("a pin list that holds no reading", "checker", True,
     _sample("checker", checker=_CHECKER, resume=_MISS, pin=[], **_ROW)),
    ("a pin without its path key", "checker", True,
     _sample("checker", checker=_CHECKER, resume=_MISS, pin={k: v for k, v in _PIN.items() if k != "path"}, **_ROW)),
    ("a pin added with a reason", "checker", True,
     _sample("checker", checker=_CHECKER, resume=_MISS, pin=dict(_PIN, reason="missing"), **_ROW)),
    ("a pin not added and with no reason", "checker", True,
     _sample("checker", checker=_CHECKER, resume=_MISS, pin=dict(_PIN, added=False), **_ROW)),
    ("a pin path that is a number", "checker", True,
     _sample("checker", checker=_CHECKER, resume=_MISS, pin=dict(_PIN, added=False, reason="missing", path=5),
             **_ROW)),
    ("a pin added with no path", "checker", True,
     _sample("checker", checker=_CHECKER, resume=_MISS, pin=dict(_PIN, path=None), **_ROW)),
    ("token 2 with the inputs hashed", "checker", False, _sample("checker", **_err("input_unreadable"))),
    ("report_unreadable in checker mode", "checker", False, _sample("checker", **_err("report_unreadable"))),
    ("an inspection that says skipped", "inspection", False, _sample("inspection", skipped=True, **_ROW)),
    ("a refusal that claims a skip", "checker", False,
     _sample("checker", ok=True, skipped=True, **_err("ledger_unwritable"))),
    ("an inspection row carrying a checker object", "inspection", False,
     _sample("inspection", checker=_CHECKER, **_ROW)),
]


def test_C_GATE_12_r4_assert_ks_self_check_says_no_to_each_violation():
    """@claim C-GATE-12 — GREEN-TODAY: self-check of the round-4 reader, reads no driver. assert_ks accepts every
    well-formed object of the three modes (rows, skips, answers, error objects of tokens 1, 3, 5, 6 and 8, with and
    without --pin-input) and refuses each violation the round-4 claim names: `input_stamp` on a checker object
    (M58), missing on a resume-only or inspection object, error objects included (M59), null beside a digest, filled
    beside a null hash, not 64 lower-case hex; `pin` and `error` off their rule; an extra key; a token in the wrong
    mode or on the wrong side of the hashing; a resume answer or checker object on a token 1-7 object; a checker
    object on an inspection; the round-3 type and fill-together rules. A reader that stops refusing one reads red
    here before any driver runs: the review dropped each of the 44 asserts of assert_ks in turn on a scratch copy of
    this file and the GOOD and BAD lists, with the unknown-mode check at the end, refused every one of the 44 (two
    single-clause drops of the refusal branch read alike, since the `ok` rule covers each; their combination dies).
    Beside the driver cases of test_C_GATE_12_r4_key_set_is_ks_by_mode_and_outcome."""
    for label, mode, pinned, obj in GOOD:
        try:
            assert_ks(obj, mode, pinned)
        except AssertionError as e:
            raise AssertionError(f"assert_ks refused a well-formed object ({label}): {e}") from None
    survivors = []
    for label, mode, pinned, obj in BAD:
        try:
            assert_ks(obj, mode, pinned)
        except AssertionError:
            continue
        survivors.append(label)
    assert not survivors, ("assert_ks accepted a violation", survivors)
    try:
        assert_ks(_sample("bogus", checker=_CHECKER, resume=_MISS, **_ROW), "bogus", False)
    except AssertionError:
        pass
    else:
        raise AssertionError("assert_ks accepted a mode outside the three")
    assert ks("checker", False, False) == K13 and ks("inspection", True, True) == K13 | {"pin", "error",
                                                                                        "input_stamp"}


# =================================================================================================================
# C-GATE-13 · A ledger that cannot be opened or written stops the run before any checker starts (round 4)
# =================================================================================================================
@pytest.mark.parametrize("case", r4_cases("C-GATE-13.json-tokens"), ids=case_ids)
def test_C_GATE_13_r4_token_5_is_file_system_only_and_the_lower_token_wins(site, case):
    """@claim C-GATE-13 — round 4 (R-GATE-05 tokens 5 and 6, R-GATE-13): `ledger_unwritable` covers a file-system
    fault on `.truth`, `ledger.jsonl` or `ledger.db` (no folder, no regular file after following links, no
    permission to read or to write) and nothing else, so an index that holds text is `ledger_stale` naming
    `ledger.db` (4a); with two faults planted, and both asserted before the run, the lower token names the refusal:
    5 over 6 (4b, 4c2), 4 over 5 (4c1), 6 over 7 (4c3); a record or `.truth/` the driver cannot read is token 5 (4d1,
    4d1b, 4d2); a db at 0200, a jsonl at 0444, `.truth/` at 0555 and a 0555 repo with no `.truth/` are token 5 (4e);
    the locked order cases that run --inspection or --resume-only, carried into the round-4 shape (claims 0.7):
    1 over 4, 5 and 7 (f2), 3 over 5 (g), a resume-only run still probing token 5 (h). Review additions: (4a2) the
    plant of (4a) under --force still answers `ledger_stale` (R-GATE-02: --force lifts only a resume skip), (4c4)
    token 5 alone in inspection mode and (4e5) token 5 under --force: no mode and no flag skips the probe. Every
    case: KS, `checker: null`, `resume: null`, no checker started (the sentinel absent), no row, TRUTHSNAP equal.
    Today, RED: 4a and 4a2 (`ledger_unwritable: file is not a database`: no token 6), 4d1, 4d1b, 4d2 (the run records
    a row), 4c1, 4c3, 4c4, f2, g (PROBE / INSPECT: no `input_stamp`, the `--expect-*` flags refused), h (no
    `input_stamp`). Today, GREEN pins: 4b, 4c2 (by accident: token 6 does not exist yet) and 4e1 to 4e5; the fixture
    names each pin's `today_teeth` (faults planted in a copy of today's driver) and every case's `teeth` (M58, M59,
    M60, JT-1 to JT-8, JT-10, JT-15 to JT-17 on the stand-in)."""
    check_r4(site, run_r4(site, case))


# =================================================================================================================
# C-GATE-31 · A fault no token names ends as an `internal_error` object, never as a traceback
# =================================================================================================================
@pytest.mark.parametrize("case", r4_cases("C-GATE-31"), ids=case_ids)
def test_C_GATE_31_internal_error_object_never_a_traceback(site, case):
    """@claim C-GATE-31 — R-GATE-05 token 8 through RAISING_LEDGER (claims 0.7): a fault in the append after the
    checker child ran ends as one object, `error` = `internal_error: ` + the exception's type (RuntimeError,
    KeyError, OperationalError, OSError: read from the fault, never `ledger_unwritable`), exit 2 whatever the child
    returned, `status`, `row_id`, `report_bytes` null, `checker` (exit, name) and `resume` filled, inputs the 0.1
    oracle, no gate line and no gate row (a)-(d); in inspection mode K13 + `error` + `input_stamp` with `checker` and
    `resume` null (e); never chosen while a token above applies: the claim's pins 1, 5 and 3 (f1, f2, f3) and, for
    the same rule, 7, 6, 2 and 4 (f4 to f7); an unchanged copy records its row and a resume-only run answers (g);
    a fault planted before the append ends the same way, so the catch-all covers the whole run and not the append
    alone: the Ledger's construction raising a `RuntimeError` (h1) or a locked database, an `OperationalError`, which
    no file-system fault names and so reads `internal_error`, never `ledger_unwritable` (h2), and the resume question
    raising in a --resume-only run (h3). Today, RED: (a), (b), (c), (h1), (h3) a traceback with an empty stdout;
    (d1), (d2), (h2) `ledger_unwritable` where `internal_error` belongs; (e), (f3), (f4), (f7) PROBE / INSPECT;
    (f5) no token 6; (f6) a traceback; (g2) key set only. Today, GREEN pins: (f1), (f2), (g1); the fixture names each
    pin's `today_teeth` and every case's `teeth` (M58, M59, M60, M71, M71b, JT-1, JT-2, JT-4, JT-5, JT-8, JT-11 to
    JT-14 on the stand-in)."""
    check_r4(site, run_r4(site, case))


def test_C_GATE_31_raising_ledger_plants_one_fault_at_the_anchor(tmp_path):
    """@claim C-GATE-31 — GREEN-TODAY: ledger.py oracle only (the fault fixture of claims 0.7, beside the driver
    cases above). SCRIPTS_COPY holds the driver and every sibling it imports, byte for byte; RAISING_LEDGER adds
    exactly one line, the planted statement, right after the `Ledger.gate` anchor; the copy's own `ledger.py gate`
    (its own `python3 -I` subprocess) then raises the planted type and writes no gate row, while the plain copy's
    records one; a ledger.py whose anchor is missing or doubled fails the plant loudly instead of running with no
    fault. The two further plant points of cases h1 to h3 stand the same way: `init` (the Ledger's construction)
    makes every ledger.py command raise before `.truth/` exists, `resume` leaves `gate` working (one row) and makes
    only `ledger.py resume` raise; each adds exactly one line and fails loudly on a missing or doubled anchor."""
    src = os.path.dirname(os.path.abspath(SCRIPT))
    plain = scripts_copy(str(tmp_path / "plain"))
    raising = raising_ledger(str(tmp_path / "raising"), 'raise KeyError("planted")')
    for copy in (plain, raising):
        names = sorted(os.listdir(os.path.dirname(copy)))
        assert {"gate_phase.py", "ledger.py"} <= set(names), names
        for n in names:
            assert os.path.isfile(os.path.join(src, n)), ("a copied file the driver does not import", n)
        assert sha256_path(os.path.join(os.path.dirname(copy), "gate_phase.py")) == sha256_path(SCRIPT)
    with open(os.path.join(src, "ledger.py"), encoding="utf-8") as f:
        original = f.read().split("\n")
    with open(os.path.join(tmp_path, "raising", "ledger.py"), encoding="utf-8") as f:
        planted = f.read().split("\n")
    at = original.index(ANCHOR)
    assert planted == original[:at + 1] + ['        raise KeyError("planted")'] + original[at + 1:], "one line added"
    assert sha256_path(os.path.join(tmp_path, "plain", "ledger.py")) == sha256_path(os.path.join(src, "ledger.py"))
    for folder, want_rows in (("plain", 1), ("raising", 0)):
        repo = os.path.join(tmp_path, f"repo-{folder}")
        write_file(os.path.join(repo, "docs", "a.md"), "# A\n")
        p = subprocess.run([PY, "-I", os.path.join(tmp_path, folder, "ledger.py"), "--repo", repo, "--slug", "acme",
                            "gate", "--stage", "spec", "--checker", "x", "--status", "pass", "--input", "docs/a.md"],
                           cwd=repo, capture_output=True, timeout=TIMEOUT)
        assert (p.returncode == 0) is (want_rows == 1), (folder, p.returncode, stderr_text(p)[-300:])
        if want_rows == 0:
            assert "KeyError" in stderr_text(p) and "planted" in stderr_text(p), stderr_text(p)[-300:]
        assert len(gate_records(repo)) == want_rows and (sqlite_gate_count(repo) or 0) == want_rows, folder
    # an anchor that fails the plant loudly: a changed signature (no anchor line at all), the anchor line twice, and the
    # anchor line once beside a second `def gate(` of another signature (the plant could land in the wrong method)
    broken_gate = ("    def gate(self, slug, stage, checker, status, inputs):\n", ANCHOR + "\n" + ANCHOR + "\n",
                   ANCHOR + "\n        pass\n    def gate(self, other):\n")
    for i, broken in enumerate(broken_gate):
        path = os.path.join(tmp_path, f"broken-gate-{i}.py")
        write_file(path, "class Ledger:\n" + broken + "        pass\n")
        with pytest.raises(AssertionError, match="anchor line must occur exactly once"):
            plant_in_ledger(path, 'raise RuntimeError("planted")')
    # SCRIPTS_COPY's import walk reads plain and from-imports of a module that sits beside the file; a relative import,
    # a standard-library name and a name with no file beside it stay out
    folder_ = os.path.join(tmp_path, "imports")
    for name_ in ("b", "c", "d"):
        write_file(os.path.join(folder_, name_ + ".py"), "")
    write_file(os.path.join(folder_, "a.py"), "import b\nimport sys\nfrom c import x\nfrom .d import y\nimport nowhere\n")
    assert sibling_imports(os.path.join(folder_, "a.py"), folder_) == ["b", "c"], "the import walk"
    # the two further plant points (cases h1 to h3): `init` makes the Ledger's construction raise, so every ledger.py
    # command stops before it makes `.truth/`; `resume` leaves `gate` working and makes only the resume question raise
    gate_cli = ["gate", "--stage", "spec", "--checker", "x", "--status", "pass", "--input", "docs/a.md"]
    resume_cli = ["resume", "--stage", "spec", "--input", "docs/a.md"]
    for anchor, plan in (("init", ((gate_cli, True),)), ("resume", ((gate_cli, False), (resume_cli, True)))):
        dest = os.path.join(tmp_path, f"anchor-{anchor}")
        script = raising_ledger(dest, 'raise KeyError("planted")', anchor)
        with open(os.path.join(dest, "ledger.py"), encoding="utf-8") as f:
            planted = f.read().split("\n")
        at = original.index(ANCHORS[anchor])
        assert planted == original[:at + 1] + ['        raise KeyError("planted")'] + original[at + 1:], (
            "one line added", anchor)
        assert sha256_path(script) == sha256_path(SCRIPT), "the driver copy stays byte for byte"
        repo = os.path.join(tmp_path, f"repo-{anchor}")
        write_file(os.path.join(repo, "docs", "a.md"), "# A\n")
        for cli, must_raise in plan:
            p = subprocess.run([PY, "-I", os.path.join(dest, "ledger.py"), "--repo", repo, "--slug", "acme"] + cli,
                               cwd=repo, capture_output=True, timeout=TIMEOUT)
            assert (p.returncode != 0) is must_raise, (anchor, cli[0], p.returncode, stderr_text(p)[-300:])
            if must_raise:
                assert "KeyError" in stderr_text(p) and "planted" in stderr_text(p), (anchor, stderr_text(p)[-300:])
        if anchor == "init":
            assert not os.path.exists(os.path.join(repo, ".truth")), "the raise comes before `.truth/` is made"
        else:
            assert len(gate_records(repo)) == 1, "a gate row lands: only the resume question raises"
        other_signature = ANCHORS[anchor].replace("self, ", "self, extra, ")
        broken_here = (other_signature + "\n", ANCHORS[anchor] + "\n" + ANCHORS[anchor] + "\n",
                       ANCHORS[anchor] + "\n        pass\n" + other_signature + "\n")
        for i, broken in enumerate(broken_here):
            path = os.path.join(tmp_path, f"broken-{anchor}-{i}.py")
            write_file(path, "class Ledger:\n" + broken + "        pass\n")
            with pytest.raises(AssertionError, match="anchor line must occur exactly once"):
                plant_in_ledger(path, 'raise RuntimeError("planted")', anchor)
