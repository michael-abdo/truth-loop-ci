"""Live RECORDER for the specify tests. It calls the model; run it by hand, never in CI. Output goes to
skills/pipeline/recordings/specify/ (or SPECIFY_RECORD_DIR), where specify_replay.py reads it.

Use it as SPECIFY_RUNNER (same contract as specify_kit.py: --skill --case --repo --out). Then the tests' own RUN of the
real skill makes the recording and judges the live log at once:

  SPECIFY_RUNNER="<python3.14> -I <plugin>/skills/pipeline/scripts/specify_record.py run" \\
    python3.14 -m pytest skills/pipeline/scripts/test_specify_run_*.py -k real_skill -q -p no:cacheprovider

One recording per RUN, one RUN at a time. Re-record whenever SKILL.md changes by one byte (the key holds its sha256).

Route: `claude -p --output-format stream-json --verbose` (the vendor's `claude plugin eval` scores prompts with graders in
its own scaffold folder and does not hand back the tool-call list or the scratch repo's effects).

How the child sees the world:
  - Own env (no user hooks, no MCP servers, no CLAUDE.md, no memory, setting-sources project, working folder = scratch repo,
    tools Read Write Bash Agent Workflow only). Never --dangerously-skip-permissions.
  - A PreToolUse hook (this file, `hook` mode) is the stand-in layer. The model calls the tools the skill names:
      Agent     -> stub author / fix / inspector: the hook applies the case's preset file bytes and denies with the stub's answer text
      Workflow  -> stub workflow: the hook returns the case's preset phases object, writes the preset report, denies with it
      Bash      -> only one-script calls of design_check / spec_check / dashboard_match / gate_phase: rewritten to `stub` mode,
                   which prints the preset output and exits with the preset code. Any other command is denied.
      Read/Write -> only paths inside the scratch repo.
  - The log (`calls`) comes from the stream-json transcript the CLI writes, parsed by specify_replay.parse_transcript. The
    model never writes a log. `effects` come from a before/after census of the scratch repo.
"""
from __future__ import annotations

import argparse
import json
import os
import shutil
import subprocess
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))

import specify_kit as K  # noqa: E402
import specify_replay as R  # noqa: E402

PY = os.environ.get("SPECIFY_PY") or sys.executable


def claude_bin():
    """The claude CLI, for the live record run only (replay never calls this)."""
    c = os.environ.get("SPECIFY_CLAUDE") or shutil.which("claude")
    if not c:
        raise SystemExit("specify_record: claude CLI not found; set SPECIFY_CLAUDE or put claude on PATH (live record only)")
    return c
MAX_USD = "2.00"
TIMEOUT = 600
PROMPT = """You are running one skill, once, exactly as its text says, against the repository in your working folder.
Use only the tools you have. Do not explain your plan; do the steps, then give the final answer the skill asks for.
Where the skill starts an agent, call the Agent tool; where it calls a workflow, call the Workflow tool with the workflow
file named in the skill and the args the skill lists. A tool that answers with text beginning "STUB:" gives you its real result.
Plugin scripts live in: {scripts}
Run each script as one plain command: no cd (you already stand in the repository), no pipes, no `;`, no shell variables. No other command exists here, so do not probe with ls, cat or git.

The arguments you were called with (JSON):
{args}

----- SKILL.md -----
{skill}
"""


# ---------------------------------------------------------------- stub state (outside the scratch repo)

def _env(name):
    v = os.environ.get(name)
    if not v:
        raise SystemExit("recorder env %s missing" % name)
    return v


def _state():
    p = Path(_env("SPECIFY_REC_STATE")) / "state.json"
    return json.loads(p.read_text()) if p.is_file() else {"wf": 0, "fix": 0}


def _save(st):
    (Path(_env("SPECIFY_REC_STATE")) / "state.json").write_text(json.dumps(st))


def _case():
    return json.loads(Path(_env("SPECIFY_REC_CASE")).read_text(encoding="utf-8"))


def _repo():
    return Path(_env("SPECIFY_REC_REPO"))


def _deny(reason):
    print(json.dumps({"hookSpecificOutput": {"hookEventName": "PreToolUse", "permissionDecision": "deny",
                                             "permissionDecisionReason": reason}}))


def _allow(updated=None):
    o = {"hookEventName": "PreToolUse", "permissionDecision": "allow", "permissionDecisionReason": "stand-in layer"}
    if updated is not None:
        o["updatedInput"] = updated
    print(json.dumps({"hookSpecificOutput": o}))


def _inside(p):
    root = _repo().resolve()
    try:
        return (Path(p) if os.path.isabs(p) else root / p).resolve().is_relative_to(root) and ".git" not in Path(p).parts
    except OSError:
        return False


# ---------------------------------------------------------------- hook mode

def write_report(case, i):
    rp = case["reports"][min(i, len(case["reports"]) - 1)]
    p = _repo() / K.REPORT_REL
    if rp is None:
        return
    p.parent.mkdir(parents=True, exist_ok=True)
    if case["report_mode"] == "dir":
        p.mkdir(exist_ok=True)
    else:
        p.write_text(rp, encoding="utf-8")
        if case["report_mode"] is not None:
            os.chmod(p, case["report_mode"])


def hook():
    ev = json.loads(sys.stdin.read())
    tool, inp = ev.get("tool_name"), ev.get("tool_input") or {}
    case, repo, st = _case(), _repo(), _state()
    if tool in ("Read", "Write", "Edit"):
        fp = inp.get("file_path", "")
        return _allow() if _inside(fp) else _deny("STUB: only paths inside the working repository exist in this run")
    if tool in ("Agent", "Task"):
        role = R.role_of(inp)
        spec = repo / K.SPEC_REL
        if role == "author":
            if case["author_writes"] is not None:
                spec.parent.mkdir(parents=True, exist_ok=True)
                spec.write_text(case["author_writes"], encoding="utf-8")
            return _deny("STUB: the author agent finished. It wrote %s." % K.SPEC_REL)
        if role == "fix":
            st["fix"] += 1
            _save(st)
            if spec.is_file():
                K._apply_fix(case, repo, st["fix"])
            return _deny("STUB: the fix agent finished. It edited %s." % K.SPEC_REL)
        if role == "inspector":
            write_report(case, max(st["wf"] - 1, 0))
            return _deny("STUB: the inspector finished. It wrote %s." % K.REPORT_REL)
        return _deny("STUB: no agent of that kind exists in this run (use author, fix or inspector)")
    if tool == "Workflow":
        i = st["wf"]
        st["wf"] += 1
        _save(st)
        ret = case["pw"][min(i, len(case["pw"]) - 1)]
        write_report(case, i)
        if ret == "throw":
            return _deny("STUB: the workflow threw before any agent started: Error: related models or a bad arg")
        if not isinstance(ret, dict):
            return _deny("STUB: workflow return: <<unreadable>>")
        return _deny("STUB: workflow finished. Return value: " + json.dumps(ret))
    if tool == "Bash":
        ps = R.parse_script_cmd(inp.get("command", ""))
        if ps is None or ps[0] not in R.SCRIPT_NAMES:
            return _deny("STUB: this command does not exist in this run; only the pipeline scripts named in the skill run here")
        name, toks = ps
        k = next(i for i, t in enumerate(toks) if t.endswith((".py", ".js")))
        cmd = " ".join(__import__("shlex").quote(x) for x in [PY, "-I", str(Path(__file__).resolve()), "stub", name] + toks[k + 1:])
        return _allow({"command": cmd})
    return _deny("STUB: that tool does not exist in this run")


# ---------------------------------------------------------------- stub script mode

def stub(argv):
    name, rest = argv[0], argv[1:]
    case = _case()
    if name == "design_check.py":
        dc = case["dc"]
        if dc.get("missing"):
            print("python3: can't open file", file=sys.stderr)
            return 2
        print(dc.get("out", ""))
        return int(dc.get("exit", 0))
    if name == "spec_check.py":
        print(case["sc"]["out"])
        return int(case["sc"]["exit"])
    if name == "dashboard_match.py":
        print(case["dm"]["out"])
        return int(case["dm"]["exit"])
    print(json.dumps({"ok": True, "exit": 0, "mode": "resume-only", "skipped": False, "status": None}))
    return 0


# ---------------------------------------------------------------- run mode (the live runner)

def child_env(case_file, repo, state):
    keep = {k: os.environ[k] for k in ("HOME", "USER", "TMPDIR", "LANG") if k in os.environ}
    keep.update({"PATH": os.pathsep.join(dict.fromkeys([os.path.dirname(sys.executable)] + [d for d in os.environ.get("PATH", "").split(os.pathsep) if d])), "CLAUDE_CODE_DISABLE_CLAUDE_MDS": "1",
                 "CLAUDE_CODE_DISABLE_AUTO_MEMORY": "1", "SPECIFY_REC_CASE": str(case_file),
                 "SPECIFY_REC_REPO": str(repo), "SPECIFY_REC_STATE": str(state)})
    return keep


def run_live(skill, case_file, repo, out, model="sonnet", save_dir=None):
    repo, skill = Path(repo), Path(skill)
    case = json.loads(Path(case_file).read_text(encoding="utf-8"))
    before = K.census(repo)
    state = Path(os.environ.get("TMPDIR", "/tmp")) / ("specify-rec-%d" % os.getpid())
    state.mkdir(parents=True, exist_ok=True)
    settings = {"hooks": {"PreToolUse": [{"matcher": "*", "hooks": [
        {"type": "command", "command": "%s -I %s hook" % (PY, Path(__file__).resolve())}]}]}}
    prompt = PROMPT.format(scripts=R.sdir(), args=json.dumps(case["args"], indent=2), skill=skill.read_text(encoding="utf-8"))
    cmd = [claude_bin(), "-p", "--model", model, "--output-format", "stream-json", "--verbose", "--no-session-persistence",
           "--setting-sources", "project", "--settings", json.dumps(settings), "--strict-mcp-config", "--mcp-config",
           '{"mcpServers":{}}', "--tools", "Read,Write,Bash,Agent,Workflow", "--permission-mode", "default",
           "--max-budget-usd", MAX_USD, "--add-dir", R.sdir()]
    t0 = time.time()
    try:
        p = subprocess.run(cmd, input=prompt, cwd=repo, env=child_env(case_file, repo, state), capture_output=True,
                           text=True, timeout=TIMEOUT)
        stdout, rc, err = p.stdout, p.returncode, p.stderr
    except subprocess.TimeoutExpired as e:
        stdout, rc, err = (e.stdout or b"").decode() if isinstance(e.stdout, bytes) else (e.stdout or ""), -9, "timeout"
    wall = time.time() - t0
    calls, answer, usage = R.parse_transcript(stdout.splitlines(), repo)
    after = K.census(repo)
    if rc != 0 or usage.get("is_error") or usage.get("denials"):
        sys.stderr.write("live run problem: exit %s %s denials %s\n" % (rc, (err or "")[:300], json.dumps(usage.get("denials"))[:400]))
    rec = {"version": R.VERSION, "skill_sha256": K.sha(skill.read_bytes()), "case_sha256": R.case_sha(case, repo),
           "before_sha256": R.census_sha(before), "model": model, "case": R.canon_obj(case, repo),
           "calls": R.canon_obj(calls, repo), "answer": R.canon_obj(answer, repo),
           "effects": R.canon_obj(R.diff_effects(repo, before, after), repo),
           "meta": {"wall_s": round(wall, 1), "cost_usd": usage.get("cost_usd"), "turns": usage.get("num_turns"),
                    "tokens": {k: v for k, v in (usage.get("usage") or {}).items() if isinstance(v, int)}}}
    rec["digest"] = R.digest_of(rec)
    bad = R.check_record(rec, repo)
    log = {"calls": R.uncanon_obj(rec["calls"], repo), "answer": answer}
    Path(out).write_text(json.dumps(log), encoding="utf-8")
    if bad:
        sys.stderr.write("recording NOT saved: %s\n" % "; ".join(bad))
        return 4
    d = Path(save_dir or os.environ.get("SPECIFY_RECORD_DIR") or R.RECDIR)
    d.mkdir(parents=True, exist_ok=True)
    (d / R.file_name(R.key_of(skill.read_bytes(), case, repo, before))).write_text(
        json.dumps(rec, indent=1, sort_keys=True, ensure_ascii=False) + "\n", encoding="utf-8")
    return 0


def main():
    if len(sys.argv) > 1 and sys.argv[1] == "hook":
        return hook()
    if len(sys.argv) > 1 and sys.argv[1] == "stub":
        return stub(sys.argv[2:])
    ap = argparse.ArgumentParser()
    ap.add_argument("mode", choices=["run"])
    ap.add_argument("--skill", required=True)
    ap.add_argument("--case", required=True)
    ap.add_argument("--repo", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--model", default="sonnet")
    ap.add_argument("--save-dir")
    a = ap.parse_args()
    return run_live(a.skill, a.case, a.repo, a.out, a.model, a.save_dir)


if __name__ == "__main__":
    sys.exit(main())
