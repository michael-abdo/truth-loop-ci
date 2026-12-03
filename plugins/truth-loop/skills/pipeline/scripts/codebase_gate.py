#!/usr/bin/env python3
"""codebase_gate.py: the codebase phase, one script, one JSON answer per run (E-CODE-01..06).

    codebase_gate.py drive --repo R --slug S --handoff H --tier T [--config P] [--code-path C]... [--owned O]...
                           [--resume-only] [--timeout N]

The phase gates one commit: the handoff's tests, run on the checkout, must all read green. It reads the config
(pipeline_config.py) for the runner the `codebase` gate maps to tier T, then drives gate_phase.py once at stage
`codebase`. The checker that gate_phase.py runs is this same file's internal `check` subcommand, which walks four
steps in a fixed order and stops at the first one that fails:

  proof_read  the mapping's verdict for the tier (a stale or missing proof turns the green red)
  rehash      check_handoff.py on the merged bytes (locked tests, claims map, known-bad fixtures)
  commit      a clean tree under the code paths, and a HEAD that descends from the tests' head
  run         the handoff's test command on the runner; every handoff test id must read `pass`

The proof read and the commit read also run in the drive, before resume: when either fails, gate_phase.py runs with
`--force`, so an older pass never hides a red proof, a dirty tree or a HEAD that does not descend from the tests.
The phase never merges, pushes, commits, stages, checks out or resets anything.

Exit: 0 pass (or a resume answer), 1 findings (a failed step), 2 a refusal or a driver fault. A refusal prints
exactly {"ok": false, "exit": 2, "phase": "drive", "error": "<token>: <detail>"}, writes no row and starts no
gate_phase.py, adapter or test command. A drive answer is gate_phase.py's answer plus the keys
verdict_before proof_ok commit_ok step token detail commit tree.

The sibling helpers (pipeline_config.py, gate_phase.py, ../../execute/scripts/check_handoff.py) are found from this
file's real path, never from PATH, the cwd or env. Every child runs with each GIT_* variable removed.
"""
from __future__ import annotations

import sys

sys.dont_write_bytecode = True

import json
import os
import posixpath
import re
import shlex
import stat
import subprocess
import tempfile
import tomllib

HERE = os.path.dirname(os.path.realpath(__file__))
PIPELINE_CONFIG = os.path.join(HERE, "pipeline_config.py")
GATE_PHASE = os.path.join(HERE, "gate_phase.py")
CHECK_HANDOFF = os.path.normpath(os.path.join(HERE, "..", "..", "execute", "scripts", "check_handoff.py"))

SLUG_RE = re.compile(r"[A-Za-z0-9][A-Za-z0-9._-]*")
HEX40_RE = re.compile(r"[0-9a-f]{40}")
DIGITS_RE = re.compile(r"[0-9]+", re.ASCII)
TIERS = ("A", "B", "C")
STEPS = ("proof_read", "rehash", "commit", "run")
DETAIL_CAP = 100
LINE_CAP = 65536
DEFAULT_TIMEOUT = 540
GATE_MARGIN = 60
TIMEOUT_CEILING = 10 ** 6  # as gate_phase.py clamps; keeps n + 180 far under what subprocess accepts
DEFAULT_CONFIG = ".truth/pipeline.toml"
SINGLE_FLAGS = ("--repo", "--slug", "--handoff", "--tier", "--config", "--timeout")
REPEAT_FLAGS = ("--code-path", "--owned")
REQUIRED_FLAGS = ("--repo", "--slug", "--handoff", "--tier")
RUN_SCHEMA = "truth-run-result/1"
STATUSES = ("pass", "fail", "skip", "error")
RESULT_KEYS = ("schema", "commit", "results", "env_error")
KEEP_ENV = "TRUTH_KEEP_PATH"
KEEP_SCHEMA = "truth-trace-run/1"
REPORT_KEYS = ("gate", "tier", "runner", "kind", "verdict_before", "advisory", "step", "token", "detail",
               "detail_count", "commit", "tree", "handoff_check", "run_exit")


# ---- small helpers ----------------------------------------------------------------------------------------------
def child_env(extra=None):
    env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
    env.update(extra or {})
    return env


def norm(path):
    return posixpath.normpath(path)


def under(path, root):
    """Whole segments only: `path` equals `root` or starts with `root/`."""
    return root == "." or path == root or path.startswith(root + "/")


def decode(raw):
    return raw.decode("utf-8", "surrogateescape") if isinstance(raw, bytes) else raw


def one_object(text):
    """The one JSON object a text holds (white space around it allowed), else None."""
    if not isinstance(text, str):
        return None
    s = text.strip()
    try:
        obj, end = json.JSONDecoder().raw_decode(s)
    except ValueError:
        return None
    return obj if isinstance(obj, dict) and end == len(s) else None


def refuse(token, detail, phase="drive"):
    sys.stdout.write(json.dumps({"ok": False, "exit": 2, "phase": phase, "error": token + ": " + detail}) + "\n")
    sys.stdout.flush()
    sys.exit(2)


def git(repo, *args):
    """(exit, stdout bytes) of one git read; the index is never refreshed or locked on our behalf."""
    try:
        p = subprocess.run(["git", "--no-optional-locks", "-C", repo, *args], capture_output=True, env=child_env(),
                           timeout=120)
    except (OSError, subprocess.SubprocessError):
        return 1, b""
    return p.returncode, p.stdout


def regular(repo, rel):
    try:
        return stat.S_ISREG(os.lstat(os.path.join(repo, rel)).st_mode)
    except (OSError, ValueError):
        return False


def tracked_files(repo):
    rc, out = git(repo, "ls-files", "-z")
    if rc != 0:
        return None
    return sorted({x for x in decode(out).split("\0") if x})


def code_files(repo, tracked, code_paths, owned):
    """Tracked regular files under the code paths (all of them when none is given) and outside the owned set."""
    roots = [norm(c) for c in code_paths]
    return sorted(p for p in tracked
                  if (not roots or any(under(p, r) for r in roots)) and not any(under(p, o) for o in owned)
                  and regular(repo, p))


def rel_ok(value):
    return (isinstance(value, str) and value.strip() != "" and not value.startswith("/")
            and ".." not in value.split("/") and "\r" not in value and "\n" not in value)


# ---- the command line -------------------------------------------------------------------------------------------
def parse(argv, sub):
    """(args, None) or (None, why). The drive and the internal check take the same flags; the check also needs
    --timeout and has no --resume-only."""
    a = {"code_path": [], "owned": [], "resume_only": False}
    seen = set()
    i = 0
    while i < len(argv):
        flag = argv[i]
        if flag == "--resume-only" and sub == "drive":
            if a["resume_only"]:
                return None, "--resume-only given twice"
            a["resume_only"] = True
            i += 1
            continue
        if flag not in SINGLE_FLAGS and flag not in REPEAT_FLAGS:
            return None, "unknown argument " + repr(flag)
        if i + 1 >= len(argv):
            return None, flag + " needs a value"
        key = flag[2:].replace("-", "_")
        if flag in REPEAT_FLAGS:
            a[key].append(argv[i + 1])
        elif flag in seen:
            return None, flag + " given more than once"
        else:
            a[key] = argv[i + 1]
        seen.add(flag)
        i += 2
    for flag in REQUIRED_FLAGS:
        if flag not in seen:
            return None, flag + " is required"
    if not SLUG_RE.fullmatch(a["slug"]):
        return None, "--slug " + repr(a["slug"]) + " is not a name of letters, digits, dots, dashes and underscores"
    if a["tier"] not in TIERS:
        return None, "--tier " + repr(a["tier"]) + " is not A, B or C"
    if "--timeout" in seen:
        if not DIGITS_RE.fullmatch(a["timeout"]) or a["timeout"].strip("0") == "":
            return None, "--timeout " + repr(a["timeout"]) + " must be ASCII digits and at least 1"
        # a very long digit string stays valid; it clamps to a ceiling far past any real wait (never int() on it)
        digits = a["timeout"].lstrip("0")
        a["timeout"] = min(int(digits), TIMEOUT_CEILING) if len(digits) <= len(str(TIMEOUT_CEILING)) else TIMEOUT_CEILING
    elif sub == "check":
        return None, "--timeout is required"
    else:
        a["timeout"] = DEFAULT_TIMEOUT
    a.setdefault("config", DEFAULT_CONFIG)
    for flag, values in (("--handoff", [a["handoff"]]), ("--config", [a["config"]]),
                         ("--code-path", a["code_path"]), ("--owned", a["owned"])):
        for value in values:
            if not rel_ok(value):
                return None, flag + " " + repr(value) + ": must be a repo-relative path (not blank, no leading /, " \
                    "no .. segment, no line break)"
    if not os.path.isdir(a["repo"]):
        return None, "--repo " + repr(a["repo"]) + " is not an existing folder"
    return a, None


# ---- the handoff ------------------------------------------------------------------------------------------------
def map_ok(cm):
    return isinstance(cm, dict) and isinstance(cm.get("path"), str)


def fixtures_ok(fx):
    """Well formed = an object with a string dir and a non-empty list of objects that each hold a string path. A bad
    id_pattern or claim_ids is not judged here: check_handoff.py exits 2 on it and the re-hash says so."""
    return (isinstance(fx, dict) and isinstance(fx.get("dir"), str) and isinstance(fx.get("files"), list)
            and fx["files"] != [] and all(isinstance(e, dict) and isinstance(e.get("path"), str)
                                          for e in fx["files"]))


def handoff_paths(h):
    paths = [e["path"] for e in h["test_files"]]
    fx = h.get("fixtures")
    if isinstance(fx, dict):
        paths += [fx["dir"]] + [e["path"] for e in fx["files"]]
    if map_ok(h.get("claims_map")):
        paths.append(h["claims_map"]["path"])
    if isinstance(h.get("claims_path"), str):
        paths.append(h["claims_path"])
    return paths


def load_handoff(repo, rel):
    """(handoff object, None) or (None, why)."""
    if not regular(repo, rel):
        return None, rel + " names no regular file"
    try:
        with open(os.path.join(repo, rel), encoding="utf-8") as f:
            h = one_object(f.read())
    except (OSError, UnicodeDecodeError):
        h = None
    if h is None:
        return None, rel + " does not hold exactly one JSON object"
    ids = h.get("test_ids")
    if not (isinstance(ids, list) and ids and all(isinstance(i, str) and i for i in ids)):
        return None, "test_ids is not a non-empty list of non-empty strings"
    command = h.get("test_command")
    if not (isinstance(command, str) and command.strip() and "\n" not in command and "\r" not in command):
        return None, "test_command is not a string, or it is blank, or it holds a line break"
    files = h.get("test_files")
    if not (isinstance(files, list) and files and all(isinstance(e, dict) and isinstance(e.get("path"), str)
                                                       for e in files)):
        return None, "test_files is not a non-empty list of objects with a string path"
    if "fixtures" in h and not fixtures_ok(h["fixtures"]):
        return None, "fixtures is present but malformed"
    if "claims_map" in h and h["claims_map"] is not None and not map_ok(h["claims_map"]):
        return None, "claims_map is neither null nor an object with a string path"
    for p in handoff_paths(h):
        if p.startswith("/") or ".." in p.split("/"):
            return None, "handoff path " + repr(p) + " is absolute or holds a .. segment"
    return h, None


def owned_set(a, h):
    """O: what earlier phases own and a gate writes itself, so it never counts as code or as a dirty path."""
    owned = {".truth", norm(a["handoff"])}
    if map_ok(h.get("claims_map")):
        owned.add(norm(h["claims_map"]["path"]))
    return owned | {norm(o) for o in a["owned"]}


# ---- the config and the commit ----------------------------------------------------------------------------------
def config_report(repo, cfg_abs):
    """(exit, report, None), or (None, None, why) when pipeline_config.py's answer cannot be used."""
    try:
        p = subprocess.run([sys.executable, "-I", PIPELINE_CONFIG, "--repo", repo, "--config", cfg_abs],
                           capture_output=True, env=child_env(), cwd=repo, timeout=300)
    except (OSError, subprocess.SubprocessError) as e:
        return None, None, "pipeline_config.py gave no answer (" + type(e).__name__ + ")"
    report = one_object(decode(p.stdout))
    if report is None:
        return None, None, "pipeline_config.py did not print exactly one JSON object"
    if p.returncode not in (0, 1, 2) or report.get("exit") != p.returncode:
        return None, None, "pipeline_config.py exit " + str(p.returncode) + " does not match its report"
    reason = report.get("reason")
    if p.returncode == 2 and not (isinstance(reason, str) and reason.startswith(("no ledger: ", "zero gates: "))):
        return None, None, str(reason)
    return p.returncode, report, None


def dirty_paths(repo, code_paths, owned):
    """Counted dirty paths, sorted and raw; None when git status fails (never read as clean)."""
    rc, out = git(repo, "status", "--porcelain=v1", "-z", "--untracked-files=all")
    if rc != 0:
        return None
    fields = decode(out).split("\0")
    paths, i = [], 0
    while i < len(fields):
        entry = fields[i]
        i += 1
        if len(entry) < 4:
            continue
        paths.append(entry[3:])
        if "R" in entry[:2] or "C" in entry[:2]:  # a rename or copy: the next field holds the other path
            if i < len(fields) and fields[i]:
                paths.append(fields[i])
            i += 1
    roots = [norm(c) for c in code_paths]
    return sorted({p for p in paths if (not roots or any(under(p, r) for r in roots))
                   and not any(under(p, o) for o in owned)})


def descended(repo, head):
    if not head:
        return False
    rc, _ = git(repo, "merge-base", "--is-ancestor", head, "HEAD")
    return rc == 0


def find_row(repo, row_id):
    """The `gate` record with this id, read from the jsonl."""
    try:
        with open(os.path.join(repo, ".truth", "ledger.jsonl"), encoding="utf-8") as f:
            lines = f.read().splitlines()
    except (OSError, UnicodeDecodeError):
        return None
    for line in lines:
        try:
            rec = json.loads(line)
        except ValueError:
            continue
        if isinstance(rec, dict) and rec.get("op") == "gate" and rec.get("id") == row_id:
            return rec
    return None


# ---- drive: the refusals in token order, the pre-read, then one gate_phase.py call -------------------------------
def usage_step(c):
    a, why = parse(c["argv"], "drive")
    if a is None:
        return "usage", why
    c["a"], c["repo"] = a, os.path.abspath(a["repo"])
    c["cfg"], c["h_rel"] = norm(a["config"]), norm(a["handoff"])
    return None


def config_step(c):
    if not os.path.isfile(os.path.join(c["repo"], c["cfg"])):
        return "no_config", c["cfg"] + " is not a file"
    return None


def read_step(c):
    code, report, why = config_report(c["repo"], os.path.join(c["repo"], c["cfg"]))
    if why is not None:
        return "config_check_failed", why
    c["code"], c["report"] = code, report
    return None


def mapping_step(c):
    reason, tier = c["report"].get("reason"), c["a"]["tier"]
    if c["code"] == 2 and isinstance(reason, str) and reason.startswith("zero gates: "):
        return "no_gate_mapping", reason
    gates = c["report"].get("gates")
    by_tier = gates.get("codebase") if isinstance(gates, dict) else None
    if not isinstance(by_tier, dict):
        return "no_gate_mapping", "the config maps no gate codebase"
    mapping = by_tier.get(tier)
    if not isinstance(mapping, dict):
        return "no_gate_mapping", "gate codebase has no entry for tier " + tier
    if mapping.get("runner") is None:
        return "no_gate_mapping", "gate codebase maps tier " + tier + " to no runner"
    c["mapping"] = mapping
    return None


def handoff_step(c):
    h, why = load_handoff(c["repo"], c["h_rel"])
    if h is None:
        return "no_handoff", why
    c["h"] = h
    return None


def head_step(c):
    head = c["h"].get("tests_worktree_head")
    if not (isinstance(head, str) and HEX40_RE.fullmatch(head)):
        return "head_unknown", "tests_worktree_head " + repr(head) + " is not 40 lowercase hex digits"
    c["head"] = head
    return None


def code_path_step(c):
    tracked = tracked_files(c["repo"])
    if tracked is None:
        return "code_path_empty", "git ls-files failed"
    c["tracked"], c["owned"] = tracked, owned_set(c["a"], c["h"])
    if c["a"]["code_path"]:
        for cp in c["a"]["code_path"]:
            if not code_files(c["repo"], tracked, [cp], c["owned"]):
                return "code_path_empty", "--code-path " + cp + " holds no tracked regular file outside the owned set"
    elif not code_files(c["repo"], tracked, [], c["owned"]):
        return "code_path_empty", "the tracked tree holds no regular file outside the owned set"
    return None


def input_files(c):
    """The row's inputs: sorted, unique, normalized names of regular files only."""
    a, h = c["a"], c["h"]
    names = {c["h_rel"], c["cfg"]} | {e["path"] for e in h["test_files"]}
    if map_ok(h.get("claims_map")):
        names.add(h["claims_map"]["path"])
    if isinstance(h.get("fixtures"), dict):
        names |= {e["path"] for e in h["fixtures"]["files"]}
    runners = c["report"].get("runners")
    info = runners.get(c["mapping"]["runner"]) if isinstance(runners, dict) else None
    files = info.get("files") if isinstance(info, dict) else None
    names |= {f for f in files if isinstance(f, str)} if isinstance(files, list) else set()
    names |= set(code_files(c["repo"], c["tracked"], a["code_path"], c["owned"]))
    return sorted(p for p in {norm(n) for n in names} if regular(c["repo"], p))


def gate_call(c, force):
    a, n = c["a"], c["a"]["timeout"]
    cmd = [sys.executable, "-I", GATE_PHASE, "--repo", c["repo"], "--slug", a["slug"], "--stage", "codebase"]
    if a["resume_only"]:
        cmd.append("--resume-only")
    else:
        cmd += (["--force"] if force else []) + ["--timeout", str(n + GATE_MARGIN)]
    for p in input_files(c):
        cmd += ["--input", p]
    if not a["resume_only"]:
        cmd += ["--", sys.executable, "-I", os.path.abspath(__file__), "check", "--repo", c["repo"], "--slug",
                a["slug"], "--handoff", c["h_rel"], "--tier", a["tier"], "--config", c["cfg"]]
        for cp in a["code_path"]:
            cmd += ["--code-path", cp]
        for o in a["owned"]:
            cmd += ["--owned", o]
        cmd += ["--timeout", str(n)]
    return cmd


def keep_hand_over(obj):
    """The check side of the keep step: hand the runner's per-id statuses to the driver through a private temp file."""
    path = os.environ.get(KEEP_ENV)
    if not path:
        return
    try:
        with open(path, "w", encoding="utf-8") as f:
            json.dump({"commit": obj["commit"], "results": obj["results"]}, f)
    except (OSError, ValueError, TypeError):
        pass


def keep_write(repo, slug, row_id, input_hash, kept):
    """The drive side: .truth/trace/<slug>/run.json bound to the run. A failure prints one line and changes nothing else."""
    try:
        if not (isinstance(kept, dict) and isinstance(kept.get("results"), dict) and type(row_id) is int
                and isinstance(input_hash, str) and slug and "/" not in slug and slug not in (".", "..")):
            return
        truth = os.path.join(repo, ".truth")
        os.makedirs(truth, exist_ok=True)
        ig = os.path.join(truth, ".gitignore")
        lines = []
        if os.path.isfile(ig):
            with open(ig, encoding="utf-8") as f:
                lines = f.read().split("\n")
        if "trace/" not in lines:
            with open(ig, "a", encoding="utf-8") as f:
                f.write(("" if lines in ([], [""]) or lines[-1] == "" else "\n") + "trace/\n")
        folder = os.path.join(truth, "trace", slug)
        os.makedirs(folder, exist_ok=True)
        doc = {"schema": KEEP_SCHEMA, "commit": kept.get("commit"), "gate_row": row_id, "input_hash": input_hash,
               "results": dict(kept["results"])}
        tmp = os.path.join(folder, "run.json.tmp")
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(doc, f, sort_keys=True)
        os.replace(tmp, os.path.join(folder, "run.json"))
    except (OSError, ValueError, TypeError) as e:
        sys.stderr.write("codebase_gate: could not keep the per-test results (" + type(e).__name__ + ")\n")


def drive(argv):
    c = {"argv": argv}
    for step in (usage_step, config_step, read_step, mapping_step, handoff_step, head_step, code_path_step):
        bad = step(c)
        if bad:
            refuse(*bad)
    a, repo = c["a"], c["repo"]
    verdict = c["mapping"].get("verdict")
    proof_ok = verdict == "pass" or (verdict == "advisory" and a["tier"] == "C")
    dirty = dirty_paths(repo, a["code_path"], c["owned"])
    commit_ok = dirty == [] and descended(repo, c["head"])
    cmd = gate_call(c, force=not (proof_ok and commit_ok))
    keep_path = None
    try:
        fd, keep_path = tempfile.mkstemp(prefix="cg-keep-", suffix=".json")
        os.close(fd)
    except OSError:
        keep_path = None
    try:
        p = subprocess.run(cmd, cwd=repo, env=child_env({KEEP_ENV: keep_path} if keep_path else None),
                           capture_output=True, timeout=a["timeout"] + 180)
    except (OSError, ValueError, OverflowError, subprocess.SubprocessError) as e:
        refuse("driver_void", "gate_phase.py gave no answer (" + type(e).__name__ + ")")
    finally:
        kept = None
        if keep_path:
            try:
                with open(keep_path, encoding="utf-8") as f:
                    kept = one_object(f.read())
            except (OSError, UnicodeDecodeError):
                kept = None
            try:
                os.unlink(keep_path)
            except OSError:
                pass
    ans = one_object(decode(p.stdout))
    if ans is None:
        refuse("driver_void", "gate_phase.py printed no JSON object")
    ans.pop("phase", None)
    if kept is not None:
        keep_write(repo, a["slug"], ans.get("row_id"), ans.get("input_hash"), kept)
    extra = {"verdict_before": verdict, "proof_ok": proof_ok, "commit_ok": commit_ok, "step": None, "token": None,
             "detail": None, "commit": None, "tree": None}
    row_id = ans.get("row_id")
    if type(row_id) is int:
        row = find_row(repo, row_id)
        if row is not None:
            report = one_object(row.get("report"))
            if report is None:
                extra["token"] = "CHECK_UNREADABLE"
            else:
                for key in ("step", "token", "detail", "commit", "tree"):
                    extra[key] = report.get(key)
    ans.update(extra)
    sys.stdout.write(json.dumps(ans) + "\n")
    sys.stdout.flush()
    sys.exit(p.returncode)


# ---- check: four steps in order, one report line ----------------------------------------------------------------
def proof_read(c):
    """Step 1. The mapping verdict for the tier decides, before resume and before any test."""
    a, tier = c["a"], c["a"]["tier"]
    cfg_abs = os.path.join(c["repo"], norm(a["config"]))
    code, report, why = config_report(c["repo"], cfg_abs)
    if why is not None:
        return "PROOF_UNREAD", []
    try:
        with open(cfg_abs, "rb") as f:
            cfg = tomllib.load(f)
    except (OSError, ValueError):
        return "PROOF_UNREAD", []
    gates = report.get("gates")
    by_tier = gates.get("codebase") if isinstance(gates, dict) else None
    mapping = by_tier.get(tier) if isinstance(by_tier, dict) else None
    if not isinstance(mapping, dict):
        return "PROOF_UNREAD", []
    runner, verdict = mapping.get("runner"), mapping.get("verdict")
    c["runner"], c["verdict"] = runner, verdict
    if isinstance(runner, str):
        info = (report.get("runners") or {}).get(runner)
        c["kind"] = info.get("kind") if isinstance(info, dict) else None
        table = (cfg.get("runners") or {}).get(runner)
        c["runner_conf"] = table if isinstance(table, dict) else {}
    reason = report.get("reason")
    if code == 2 and (tier != "C" or not (isinstance(reason, str) and reason.startswith("no ledger: "))):
        return "PROOF_UNREAD", []
    findings = mapping.get("findings")
    codes = sorted(str(x) for x in findings) if isinstance(findings, list) else []
    if verdict == "pass" or (verdict == "advisory" and tier == "C"):
        return None
    if verdict == "advisory":
        return "ADVISORY_RUNNER", codes
    if verdict == "fail" and codes:
        return codes[0], codes
    return "PROOF_UNREAD", []


def rehash(c):
    """Step 2. check_handoff.py on the bytes as merged; its answer is kept in the report."""
    h_abs = os.path.join(c["repo"], norm(c["a"]["handoff"]))
    try:
        p = subprocess.run([sys.executable, "-I", CHECK_HANDOFF, h_abs, "--root", c["repo"]], capture_output=True,
                           env=child_env(), cwd=c["repo"], timeout=300)
    except (OSError, subprocess.SubprocessError) as e:
        return "HANDOFF_CHECK_FAILED", ["check_handoff.py gave no answer (" + type(e).__name__ + ")"]
    ans = one_object(decode(p.stdout))
    c["handoff_check"] = ans
    if ans is None:
        return "HANDOFF_CHECK_FAILED", ["check_handoff.py did not print exactly one JSON object"]
    if p.returncode not in (0, 1):
        return "HANDOFF_CHECK_FAILED", ["check_handoff.py exit " + str(p.returncode)]
    if not isinstance(ans.get("ok"), bool) or ans["ok"] is not (p.returncode == 0):
        return "HANDOFF_CHECK_FAILED", ["check_handoff.py ok does not match its exit"]
    union = set()
    for key in ("edited", "missing", "added"):
        if isinstance(ans.get(key), list):
            union |= {str(x) for x in ans[key]}
    if union:
        return "HANDOFF_CHECK_FAILED", sorted(union)
    if ans.get("claims_map") != "ok":
        return "CLAIMS_MAP_NOT_OK", []
    if ans.get("fixtures") != "ok":
        return "FIXTURES_NOT_LOCKED", []
    if p.returncode == 1:
        return "HANDOFF_CHECK_FAILED", []
    return None


def commit_step(c):
    """Step 3. A clean tree under the code paths, then a HEAD that descends from the tests' head."""
    dirty = dirty_paths(c["repo"], c["a"]["code_path"], c["owned"])
    if dirty is None:
        return "tree_dirty", ["git status failed"]
    if dirty:
        return "tree_dirty", dirty
    head = c["h"].get("tests_worktree_head")
    if not descended(c["repo"], head):
        return "not_descended", [str(head)]
    return None


def judge_result(c, text):
    obj = one_object(text)
    if obj is None:
        return "RESULT_UNREADABLE", ["the result is not exactly one JSON object"]
    for key in RESULT_KEYS:
        if key not in obj:
            return "RESULT_UNREADABLE", ["the result has no " + key + " key"]
    if obj["schema"] != RUN_SCHEMA:
        return "RESULT_UNREADABLE", ["the result schema reads " + repr(obj["schema"])]
    if not isinstance(obj["env_error"], bool):
        return "RESULT_UNREADABLE", ["env_error is not a boolean"]
    results = obj["results"]
    if not isinstance(results, dict):
        return "RESULT_UNREADABLE", ["results is not an object"]
    odd = sorted(k for k, s in results.items() if s not in STATUSES)
    if odd:
        return "RESULT_UNREADABLE", ["a status outside pass, fail, skip and error for " + odd[0]]
    keep_hand_over(obj)
    if obj["commit"] != c["commit"]:
        return "RUN_OF_OTHER_COMMIT", [str(obj["commit"])]
    if obj["env_error"]:
        return "ENV_ERROR", []
    if not results:
        return "EMPTY_RESULT", []
    ids = c["h"]["test_ids"]
    missing = sorted(i for i in ids if i not in results)
    if missing:
        return "ID_MISSING", missing
    red = sorted(i for i in ids if results[i] != "pass")
    if red:
        return "ID_NOT_GREEN", red
    if c["kind"] == "ci-hosted" and obj.get("merged") is not True:
        return "UNMERGED_SHARD_RESULT", []
    return None


def run_step(c):
    """Step 4. The handoff's own test command (never the config's) on the gated commit; every id must pass."""
    if not c["h"]:
        return "RESULT_UNREADABLE", ["the handoff did not load in the check"]
    repo, n = c["repo"], c["a"]["timeout"]
    command = c["h"]["test_command"]
    fd, ids_path = tempfile.mkstemp(prefix="cg-ids-", suffix=".txt")
    with os.fdopen(fd, "w", encoding="utf-8", newline="") as f:
        f.write("".join(i + "\n" for i in c["h"]["test_ids"]))
    result_path = None
    try:
        adapter = c["runner_conf"].get("adapter")
        if isinstance(adapter, str) and adapter:
            argv = [os.path.join(repo, adapter), "run", "--commit", c["commit"], "--test-command", command,
                    "--ids-file", ids_path]
            try:
                p = subprocess.run(argv, cwd=repo, env=child_env(), capture_output=True, timeout=n)
            except subprocess.TimeoutExpired:
                return "RESULT_UNREADABLE", ["the adapter ran past " + str(n) + " s"]
            except (OSError, ValueError, OverflowError, subprocess.SubprocessError) as e:
                return "RESULT_UNREADABLE", ["the adapter did not start (" + type(e).__name__ + ")"]
            if p.returncode != 0:
                return "RESULT_UNREADABLE", ["the adapter exited " + str(p.returncode)]
            text = decode(p.stdout)
        else:
            fd, result_path = tempfile.mkstemp(prefix="cg-result-", suffix=".json")
            os.close(fd)
            os.unlink(result_path)
            env = child_env({"TRUTH_RUN_RESULT": result_path, "TRUTH_RUN_IDS": ids_path,
                             "TRUTH_RUN_COMMIT": c["commit"] or ""})
            try:
                p = subprocess.run(shlex.split(command), cwd=repo, env=env, capture_output=True, timeout=n)
            except subprocess.TimeoutExpired:
                return "RESULT_UNREADABLE", ["the test command ran past " + str(n) + " s"]
            except (OSError, ValueError, OverflowError, subprocess.SubprocessError) as e:
                return "RESULT_UNREADABLE", ["the test command did not start (" + type(e).__name__ + ")"]
            c["run_exit"] = p.returncode
            if p.returncode != 0:
                return "RESULT_UNREADABLE", ["the test command exited " + str(p.returncode)]
            try:
                with open(result_path, encoding="utf-8") as f:
                    text = f.read()
            except (OSError, UnicodeDecodeError):
                return "RESULT_UNREADABLE", ["the test command wrote no result file"]
        return judge_result(c, text)
    finally:
        for path in (ids_path, result_path):
            if path and os.path.lexists(path):
                os.unlink(path)


def fit(report, handoff_check):
    """The report line, with one shared cut for `detail` and every list in handoff_check: DETAIL_CAP entries, or
    the largest count that keeps the line (and its newline) under the stdout cap of gate_phase.py."""
    cut = DETAIL_CAP
    while True:
        report["detail"] = report["detail"][:cut]
        if isinstance(handoff_check, dict):
            report["handoff_check"] = {k: (v[:cut] if isinstance(v, list) else v) for k, v in handoff_check.items()}
        line = json.dumps({k: report[k] for k in REPORT_KEYS})
        if len(line.encode("utf-8")) + 1 < LINE_CAP or cut == 0:
            return line
        cut -= 1


def check(argv):
    a, why = parse(argv, "check")
    if a is None:
        refuse("usage", why, phase="check")
    repo = os.path.abspath(a["repo"])
    rc_commit, out_commit = git(repo, "rev-parse", "--verify", "HEAD")
    rc_tree, out_tree = git(repo, "rev-parse", "--verify", "HEAD^{tree}")
    c = {"a": a, "repo": repo, "commit": decode(out_commit).strip() if rc_commit == 0 else None,
         "tree": decode(out_tree).strip() if rc_tree == 0 else None, "handoff_check": None, "run_exit": None,
         "runner": None, "kind": None, "verdict": None, "runner_conf": {}}
    h, _ = load_handoff(repo, norm(a["handoff"]))
    c["h"] = h or {}
    c["owned"] = owned_set(a, c["h"])
    report = dict.fromkeys(REPORT_KEYS)
    report["detail"] = []
    for name, step in (("proof_read", proof_read), ("rehash", rehash), ("commit", commit_step), ("run", run_step)):
        bad = step(c)
        if bad:
            report["step"], report["token"] = name, bad[0]
            report["detail"] = sorted(str(d) for d in bad[1])
            break
    report["detail_count"] = len(report["detail"])
    handoff_check = c["handoff_check"]
    if isinstance(handoff_check, dict):
        handoff_check = {k: (sorted(v, key=str) if isinstance(v, list) else v) for k, v in handoff_check.items()}
    report.update(gate="codebase", tier=a["tier"], runner=c["runner"], kind=c["kind"], verdict_before=c["verdict"],
                  advisory=c["verdict"] == "advisory", commit=c["commit"], tree=c["tree"],
                  handoff_check=handoff_check, run_exit=c["run_exit"])
    sys.stdout.write(fit(report, handoff_check) + "\n")
    sys.stdout.flush()
    sys.exit(0 if report["step"] is None else 1)


def main(argv):
    if argv[:1] == ["drive"]:
        drive(argv[1:])
    elif argv[:1] == ["check"]:
        check(argv[1:])
    else:
        refuse("usage", "the first word must be drive or check")


if __name__ == "__main__":
    main(sys.argv[1:])
