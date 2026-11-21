#!/usr/bin/env python3
"""infra_gate.py: the infra-proof phase, one script, one JSON answer per run (E-INFRA-01..05).

    infra_gate.py drive --repo R --tier T [--config P] [--gate G] [--timeout N] [--resume-only]

The phase asks pipeline_config.py which runner the config maps to gate G (default `codebase`) at tier T, then
proves that runner's proofs one at a time, in the config's order. Each proof is one canary: the runner's adapter
file runs as `<adapter> canary <proof>`, with no shell, through gate_phase.py, which writes one `gate` row at stage
`infra:<runner>` whose checker is the proof name and whose slug is the config's `project.slug`.

Resume is per proof. A proof whose verdict in the config report reads `pass` is skipped (no row, no call); any other
verdict runs through `gate_phase.py --force`. The first proof that does not pass ends the run. Each row is read back
from `.truth/ledger.jsonl` by its id, and its hash must equal the hash of the runner's files the config report gave.
`--resume-only` prints the verdicts and writes and calls nothing.

Answer: one line, one JSON object with the keys
  ok exit phase mode slug stage gate tier runner kind proofs row_id status skipped error
The process exit equals `exit` (0 proven or nothing to prove, 1 a proof or a config finding stops the run, 2 a
refusal or a driver fault); `ok` is exit == 0; `error` is `<token>: <detail>` and null only on exit 0. Each proofs
entry holds {proof, verdict_before, row_id, status, skipped}. Top-level row_id and status come from the last proof
that ran (the stopping one on a driver stop); `skipped` is true only when the run passed with at least one proof and
every proof was skipped. The sibling helpers are found from this file's real path, never from PATH or the cwd, and
every child runs with each GIT_* variable removed.
"""
from __future__ import annotations

import sys

sys.dont_write_bytecode = True

import json
import os
import re
import subprocess
import tomllib

HERE = os.path.dirname(os.path.realpath(__file__))
PIPELINE_CONFIG = os.path.join(HERE, "pipeline_config.py")
GATE_PHASE = os.path.join(HERE, "gate_phase.py")

KEYS = ("ok", "exit", "phase", "mode", "slug", "stage", "gate", "tier", "runner", "kind", "proofs", "row_id",
        "status", "skipped", "error")
NAME_RE = re.compile(r"[a-z0-9][a-z0-9._-]*")
SLUG_RE = re.compile(r"[A-Za-z0-9][A-Za-z0-9._-]*")
HEX64_RE = re.compile(r"[0-9a-f]{64}")
TIMEOUT_RE = re.compile(r"[0-9]+", re.ASCII)
P4 = frozenset(("PROOF_MISSING", "PROOF_FAILED", "PROOF_STALE", "PROOF_OPEN_FINDING"))
TIERS = ("A", "B", "C")
VALUE_FLAGS = ("--repo", "--tier", "--config", "--gate", "--timeout")
DEFAULT_CONFIG = ".truth/pipeline.toml"
DRIVER_STOPS = ("driver_void", "driver_refused")


class Stop(Exception):
    """A run that ends early: the process exit, the `<token>: <detail>` error, and the proofs list to show."""

    def __init__(self, code, error, proofs=None):
        super().__init__(error)
        self.code, self.error, self.proofs = code, error, proofs


def usage(detail):
    raise Stop(2, "usage: " + detail)


def child_env():
    return {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}


def parse(argv):
    if not argv or argv[0] != "drive":
        usage("the only subcommand is drive")
    args = {"repo": None, "tier": None, "config": None, "gate": None, "timeout": None, "resume_only": False}
    seen = set()
    i = 1
    while i < len(argv):
        flag = argv[i]
        if flag in seen:
            usage(flag + " given more than once")
        seen.add(flag)
        if flag == "--resume-only":
            args["resume_only"] = True
            i += 1
            continue
        if flag not in VALUE_FLAGS:
            usage("unknown argument " + repr(flag))
        if i + 1 >= len(argv):
            usage(flag + " needs a value")
        args[flag[2:]] = argv[i + 1]
        i += 2
    if args["repo"] is None or args["tier"] is None:
        usage("--repo and --tier are required")
    if not os.path.isdir(args["repo"]):
        usage("--repo must name an existing folder")
    if args["tier"] not in TIERS:
        usage("--tier must be A, B or C")
    config = DEFAULT_CONFIG if args["config"] is None else args["config"]
    if not config.strip() or config.startswith("/") or "\r" in config or "\n" in config or ".." in config.split("/"):
        usage("--config must be a repo-relative path")
    args["config"] = config
    gate = "codebase" if args["gate"] is None else args["gate"]
    if not SLUG_RE.fullmatch(gate):
        usage("--gate must be a name of letters, digits, dots, dashes and underscores")
    args["gate"] = gate
    timeout = args["timeout"]
    if timeout is not None and not (TIMEOUT_RE.fullmatch(timeout) and timeout.strip("0") != ""):
        usage("--timeout must be a whole number of seconds, 1 or more")
    return args


def read_bytes(path):
    try:
        with open(path, "rb") as f:
            return f.read()
    except OSError:
        return None


def one_object(raw):
    """The one JSON object a helper printed, or None when stdout holds anything else."""
    text = raw.decode("utf-8", "replace").strip()
    try:
        obj, end = json.JSONDecoder().raw_decode(text)
    except ValueError:
        return None
    return obj if isinstance(obj, dict) and not text[end:].strip() else None


def read_config(ctx):
    """Run pipeline_config.py once; keep its report and the parsed config, both from the same bytes."""
    args = ctx["args"]
    cfg_path = os.path.join(ctx["repo"], args["config"])
    if not os.path.isfile(cfg_path):
        raise Stop(2, "no_config: no file at " + args["config"])
    before = read_bytes(cfg_path)
    proc = subprocess.run([sys.executable, "-I", PIPELINE_CONFIG, "--repo", ctx["repo"], "--config", cfg_path],
                          capture_output=True, env=child_env())
    after = read_bytes(cfg_path)
    if before != after:
        raise Stop(2, "config_check_failed: config changed during the read")
    report = one_object(proc.stdout)
    if report is None:
        raise Stop(2, "config_check_failed: the config check did not print exactly one JSON object")
    code = report.get("exit")
    if type(code) is not int or code not in (0, 1, 2) or code != proc.returncode:
        raise Stop(2, "config_check_failed: the config check exit does not match its report")
    ctx["zero_gates"] = False
    if code == 2:
        reason = report.get("reason") if isinstance(report.get("reason"), str) else ""
        if reason.startswith("zero gates: "):
            ctx["zero_gates"] = True
        elif not reason.startswith("no ledger: "):
            raise Stop(2, "config_check_failed: " + reason)
    try:
        ctx["cfg"] = tomllib.loads(before.decode("utf-8"))
    except (ValueError, AttributeError):
        raise Stop(2, "config_check_failed: the config does not parse")
    ctx["report"] = report


def mapped_runner(ctx):
    args = ctx["args"]
    gates = ctx["report"].get("gates")
    by_tier = gates.get(args["gate"]) if isinstance(gates, dict) else None
    entry = by_tier.get(args["tier"]) if isinstance(by_tier, dict) else None
    return entry.get("runner") if isinstance(entry, dict) else None


def pick_runner(ctx):
    """Tokens 4 to 8: the mapping, the runner table, the names, the slug."""
    args, ans = ctx["args"], ctx["ans"]
    runner = mapped_runner(ctx)
    if ctx["zero_gates"] or runner is None:
        raise Stop(2, "no_gate_mapping: " + args["gate"] + "." + args["tier"])
    ans["runner"] = runner
    ans["stage"] = "infra:" + runner if isinstance(runner, str) else None
    runners = ctx["cfg"].get("runners")
    table = runners.get(runner) if isinstance(runners, dict) and isinstance(runner, str) else None
    if not isinstance(table, dict):
        raise Stop(2, "unknown_runner: " + str(runner))
    ctx["table"] = table
    ans["kind"] = table.get("kind")
    if not (isinstance(runner, str) and NAME_RE.fullmatch(runner)):
        raise Stop(2, "bad_runner_name: " + repr(runner))
    proof = table.get("proof")
    for name in proof if isinstance(proof, list) else []:
        if not (isinstance(name, str) and NAME_RE.fullmatch(name)):
            raise Stop(2, "bad_proof_name: " + repr(name))
    project = ctx["cfg"].get("project")
    slug = project.get("slug") if isinstance(project, dict) else None
    if not (isinstance(slug, str) and SLUG_RE.fullmatch(slug)):
        raise Stop(2, "bad_slug: " + repr(slug))
    ctx["slug"] = slug
    ans["slug"] = slug


def verdict_of(runner_info, proof):
    states = runner_info.get("proofs") if isinstance(runner_info.get("proofs"), dict) else {}
    state = states.get(proof)
    value = state.get("verdict") if isinstance(state, dict) else None
    return value if isinstance(value, str) else "unknown"


def read_gate_row(repo, row_id):
    """The `gate` record with this id, read from the jsonl; an item or signoff record never stands in for it."""
    try:
        with open(os.path.join(repo, ".truth", "ledger.jsonl"), encoding="utf-8") as f:
            lines = f.read().splitlines()
    except OSError:
        return None
    for line in lines:
        try:
            rec = json.loads(line)
        except ValueError:
            continue
        if isinstance(rec, dict) and rec.get("op") == "gate" and rec.get("id") == row_id:
            return rec
    return None


def prove(ctx):
    args, ans, table, report = ctx["args"], ctx["ans"], ctx["table"], ctx["report"]
    runner = ans["runner"]
    kind = table.get("kind")
    findings = report["gates"][args["gate"]][args["tier"]].get("findings")
    if not (isinstance(findings, list) and all(isinstance(c, str) for c in findings)):
        raise Stop(2, "config_check_failed: the gate findings are not a list of codes")
    dropped = P4 | ({"ADVISORY_RUNNER"} if kind == "local" else set())
    blocking = sorted({c for c in findings if c not in dropped})
    runners = report.get("runners") if isinstance(report.get("runners"), dict) else {}
    info = runners.get(runner) if isinstance(runners.get(runner), dict) else {}
    names = list(dict.fromkeys(table.get("proof"))) if isinstance(table.get("proof"), list) else []
    entries = []
    for name in names:
        v = verdict_of(info, name)
        entries.append({"proof": name, "verdict_before": v, "row_id": None, "status": None, "skipped": v == "pass"})
    if kind == "local":
        if blocking:
            raise Stop(1, blocking[0] + ": " + ", ".join(blocking), entries)
        return finish(ans, 0, None, [])
    if blocking:
        raise Stop(1, blocking[0] + ": " + ", ".join(blocking), entries)
    if "adapter" not in table:
        raise Stop(1, "ADAPTER_MISSING: " + runner, entries)
    current, files = info.get("current_hash"), info.get("files")
    if not (isinstance(current, str) and HEX64_RE.fullmatch(current)) or not (isinstance(files, list) and files):
        raise Stop(2, "config_check_failed: no current hash for " + runner)
    if args["resume_only"]:
        return finish(ans, 0, None, entries)
    adapter = os.path.join(ctx["repo"], table["adapter"])
    for entry in entries:
        name = entry["proof"]
        if entry["verdict_before"] == "pass":
            continue
        call = [sys.executable, "-I", GATE_PHASE, "--repo", ctx["repo"], "--slug", ctx["slug"],
                "--stage", "infra:" + runner, "--force", "--checker-name", name]
        for f in files:
            call += ["--input", f]
        if args["timeout"] is not None:
            call += ["--timeout", args["timeout"]]
        call += ["--", adapter, "canary", name]
        proc = subprocess.run(call, cwd=ctx["repo"], capture_output=True, env=child_env())
        got = one_object(proc.stdout)
        if proc.returncode == 2 and isinstance(got, dict) and isinstance(got.get("error"), str):
            raise Stop(2, "driver_refused: " + name + ": " + got["error"], entries)
        if got is None or proc.returncode not in (0, 1) or type(got.get("row_id")) is not int:
            raise Stop(2, "driver_void: " + name, entries)
        row = read_gate_row(ctx["repo"], got["row_id"])
        checker = got.get("checker") if isinstance(got.get("checker"), dict) else {}
        if (row is None or row.get("slug") != got.get("slug") or row.get("stage") != got.get("stage")
                or row.get("checker") != checker.get("name") or row.get("status") != got.get("status")):
            raise Stop(2, "driver_void: " + name, entries)
        entry["row_id"], entry["status"], entry["skipped"] = got["row_id"], got.get("status"), False
        if got.get("input_hash") != current or row.get("input_hash") != current:
            raise Stop(1, "HASH_MISMATCH: " + name, entries)
        if got.get("status") != "pass":
            raise Stop(1, "PROOF_FAILED: " + name, entries)
    return finish(ans, 0, None, entries)


def finish(ans, code, error, proofs):
    out = dict(ans)
    out["exit"], out["ok"], out["error"] = code, code == 0, error
    out["proofs"] = proofs
    ran = [e for e in (proofs or []) if e["row_id"] is not None]
    top = ran[-1] if ran else None
    if error and error.split(":", 1)[0] in DRIVER_STOPS:
        top = [e for e in proofs if e["proof"] == error.split(": ")[1]][0]
    out["row_id"] = top["row_id"] if top else None
    out["status"] = top["status"] if top else None
    out["skipped"] = code == 0 and bool(proofs) and all(e["skipped"] for e in proofs)
    return out


def drive(argv, ans):
    args = parse(argv)
    ans["mode"] = "resume-only" if args["resume_only"] else "checker"
    ans["gate"], ans["tier"] = args["gate"], args["tier"]
    ctx = {"args": args, "repo": os.path.abspath(args["repo"]), "ans": ans}
    read_config(ctx)
    pick_runner(ctx)
    return prove(ctx)


def main(argv):
    ans = {k: None for k in KEYS}
    ans.update({"ok": False, "exit": 2, "phase": "drive", "skipped": False})
    try:
        out = drive(argv, ans)
    except Stop as s:
        out = finish(ans, s.code, s.error, s.proofs)
    except Exception as e:
        out = finish(ans, 2, "internal_error: " + type(e).__name__, None)
    sys.stdout.write(json.dumps(out) + "\n")
    sys.stdout.flush()
    sys.exit(out["exit"])


if __name__ == "__main__":
    main(sys.argv[1:])
