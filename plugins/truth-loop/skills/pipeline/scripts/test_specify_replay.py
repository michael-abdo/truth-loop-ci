"""Tests of the specify RECORD + REPLAY runner (claims doc G13). No model call, no network.

The replay runner (specify_replay.py) feeds recorded runs to the specify tests; the recorder (specify_record.py) makes them
live, by hand. Each check below has a good case that reads green first (T-PRE) and a planted fault that reads red:
a recording made for other skill text, a missing recording, a hand-edited recording, a recording whose file writes fall
outside the scratch repo, a machine path inside a recording. The recorder's stand-in layer (its hook) runs here without a
model, fed the same JSON the CLI feeds it. The transcript parser reads stream-json lines the test writes itself.
Resources started: git init in tmp_path (the kit's materialize), python3 -I child processes for the hook and the replay CLI.
"""
from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

import specify_kit as K
import specify_record as REC
import specify_replay as R
import test_specify_skill_text as T

SKILL_BYTES = b"# specify (test double)\n\nStep 0: run the checks.\n"
HERE = Path(__file__).resolve().parent


def make_case(tmp_path, case=None):  # not named setup: pytest 7 runs a module-level setup() as a nose hook
    case = case or K.base_case()
    repo = K.materialize(case, tmp_path)
    skill = tmp_path / "SKILL.md"
    skill.write_bytes(SKILL_BYTES)
    spec = json.loads(json.dumps(case))
    spec["args"]["repo"] = str(repo)
    return case, spec, repo, skill


def make_rec(tmp_path, spec, repo, skill_bytes=SKILL_BYTES, effects=None, calls=None, answer="done", directory=None):
    """A recording the way the recorder would save it, built by hand (no model)."""
    before = K.census(repo)
    rec = {"version": R.VERSION, "skill_sha256": K.sha(skill_bytes), "case_sha256": R.case_sha(spec, repo),
           "before_sha256": R.census_sha(before), "model": "sonnet", "case": R.canon_obj(spec, repo),
           "calls": R.canon_obj(calls if calls is not None else [
               {"kind": "script", "name": "design_check.py", "argv": ["python3", "-I", "@SCRIPTS/design_check.py", "--repo", str(repo)]},
               {"kind": "agent", "role": "author", "model": "sonnet", "brief": "write it for " + str(repo), "reads": [], "writes": [K.SPEC_REL]}], repo),
           "answer": answer,
           "effects": effects if effects is not None else [{"path": K.SPEC_REL, "op": "write", "text": K.SPEC_OK}],
           "meta": {"wall_s": 1.0}}
    rec["digest"] = R.digest_of(rec)
    d = Path(directory or tmp_path / "recs")
    d.mkdir(parents=True, exist_ok=True)
    p = d / R.file_name(R.key_of(skill_bytes, spec, repo, before))
    p.write_text(json.dumps(rec, indent=1, sort_keys=True), encoding="utf-8")
    return p, d, rec


def run_replay(skill, spec, repo, d, tmp_path):
    cf, out = tmp_path / "case.json", tmp_path / "log.json"
    cf.write_text(json.dumps(spec), encoding="utf-8")
    env = dict(os.environ, SPECIFY_RECORDINGS=str(d))
    env.pop("SPECIFY_RUNNER", None)
    p = subprocess.run([sys.executable, "-I", str(HERE / "specify_replay.py"), "--skill", str(skill), "--case", str(cf),
                        "--repo", str(repo), "--out", str(out)], capture_output=True, text=True, env=env)
    return p, out


def test_replay_applies_calls_and_effects(tmp_path):
    """@claim C-SPECIFY-03  T-PRE: a good recording replays; the log and the repo census come from it, with no model."""
    _case, spec, repo, skill = make_case(tmp_path)
    p, d, _rec = make_rec(tmp_path, spec, repo)
    before = K.census(repo)
    r, out = run_replay(skill, spec, repo, d, tmp_path)
    assert r.returncode == 0, r.stderr
    log = json.loads(out.read_text())
    assert log["answer"] == "done" and [c["kind"] for c in log["calls"]] == ["script", "agent"]
    assert log["calls"][0]["argv"][2] == str(K.PLUGIN / K.SD / "design_check.py")
    assert log["calls"][1]["brief"] == "write it for " + str(repo)
    after = K.census(repo)
    assert set(after) - set(before) == {K.SPEC_REL} and after[K.SPEC_REL] == K.sha(K.SPEC_OK.encode())


def test_key_is_the_same_in_any_folder(tmp_path):
    """@claim C-SPECIFY-03  the case keys the same under two temp folders (the repo path never enters the key)."""
    a = make_case(tmp_path / "a")
    b = make_case(tmp_path / "b")
    assert R.case_sha(a[1], a[2]) == R.case_sha(b[1], b[2])
    assert a[1]["args"]["repo"] != b[1]["args"]["repo"]
    assert R.case_sha(a[1], a[2]) != R.case_sha(make_case(tmp_path / "c", K.base_case(slug="other"))[1], a[2])


def faulty(kind, tmp_path):
    """Plant one fault; return (result of replay). kind None = the good recording."""
    _case, spec, repo, skill = make_case(tmp_path)
    eff = None
    if kind == "effect_dotdot":
        eff = [{"path": "../outside.txt", "op": "write", "text": "x"}]
    elif kind == "effect_abs":
        eff = [{"path": "/etc/hosts-x", "op": "write", "text": "x"}]
    elif kind == "effect_git":
        eff = [{"path": ".git/config", "op": "write", "text": "x"}]
    elif kind == "machine_path":
        eff = [{"path": K.SPEC_REL, "op": "write", "text": "see /" + "Users/someone/file"}]
    p, d, rec = make_rec(tmp_path, spec, repo, effects=eff)
    if kind == "other_skill":
        skill.write_bytes(SKILL_BYTES + b"one more byte\n")
    elif kind == "missing":
        p.unlink()
    elif kind == "hand_edit":
        rec["answer"] = "forged"
        p.write_text(json.dumps(rec, indent=1, sort_keys=True), encoding="utf-8")
    elif kind == "other_start":
        (repo / "stray.txt").write_text("a file the recording never saw", encoding="utf-8")
    r, out = run_replay(skill, spec, repo, d, tmp_path)
    return r, out, repo


def test_good_recording_is_the_baseline(tmp_path):
    """@claim C-SPECIFY-03  T-PRE for the planted faults below."""
    r, out, _repo = faulty(None, tmp_path)
    assert r.returncode == 0 and out.is_file()


@pytest.mark.parametrize("kind,word", [
    ("other_skill", "re-record"), ("missing", "re-record"), ("hand_edit", "digest"), ("other_start", "re-record"),
    ("effect_dotdot", "outside the scratch repo"), ("effect_abs", "outside the scratch repo"),
    ("effect_git", "outside the scratch repo"), ("machine_path", "machine path")],
    ids=lambda v: str(v).replace(" ", "_"))  # handoff test ids may hold no whitespace
def test_planted_fault_reads_red(tmp_path, kind, word):
    """@claim C-SPECIFY-03  each fault: exit 3, no log, a message that names the fix. Never a skip, never an old recording."""
    r, out, repo = faulty(kind, tmp_path)
    assert r.returncode == 3 and not out.is_file()
    assert word in r.stderr.lower(), r.stderr
    if kind.startswith("effect") or kind == "machine_path":
        assert not (repo.parent / "outside.txt").exists()
        assert K.SPEC_REL not in K.census(repo)  # nothing was applied


def test_kit_uses_replay_when_the_runner_is_unset(tmp_path, monkeypatch):
    """@claim C-SPECIFY-03  SPECIFY_RUNNER unset: the kit's execute() replays; a missing recording reads red with the re-record text."""
    monkeypatch.delenv("SPECIFY_RUNNER", raising=False)
    assert K.need_runner()[-1].endswith("specify_replay.py")
    skill = tmp_path / "SKILL.md"
    skill.write_bytes(SKILL_BYTES)
    monkeypatch.setattr(K, "SKILL", skill)
    case = K.base_case()
    spec = json.loads(json.dumps(case))
    monkeypatch.setenv("SPECIFY_RECORDINGS", str(tmp_path / "recs"))
    with pytest.raises(AssertionError, match="(?i)re-record"):
        K.execute(case, tmp_path / "run0", real=True)
    # now record the case the way the kit will ask for it, then execute again
    probe = K.materialize(case, tmp_path / "probe")
    spec["args"]["repo"] = "@REPO"
    make_rec(tmp_path, json.loads(json.dumps(spec)), probe, directory=tmp_path / "recs",
             effects=[{"path": K.SPEC_REL, "op": "write", "text": K.SPEC_OK}])
    res = K.execute(case, tmp_path / "run1", real=True)
    assert res.answer == "done" and K.SPEC_REL in res.after and K.SPEC_REL not in res.before


def test_second_execute_on_one_tmp_reads_red_not_the_stale_log(tmp_path, monkeypatch):
    """@claim C-SPECIFY-03  two real executes on ONE tmp, a recording for run 1 only: run 2 reads red 'no recording', never run 1's log."""
    skill = tmp_path / "SKILL.md"
    skill.write_bytes(SKILL_BYTES)
    monkeypatch.setattr(K, "SKILL", skill)
    monkeypatch.setenv("SPECIFY_RUNNER", "%s -I %s" % (sys.executable, HERE / "specify_replay.py"))
    monkeypatch.setenv("SPECIFY_RECORDINGS", str(tmp_path / "recs"))
    case = K.base_case()
    spec = json.loads(json.dumps(case))
    spec["args"]["repo"] = "@REPO"
    probe = K.materialize(case, tmp_path / "probe")
    make_rec(tmp_path, spec, probe, directory=tmp_path / "recs")
    shared = tmp_path / "shared"
    res = K.execute(case, shared, real=True)
    assert res.answer == "done"
    with pytest.raises(AssertionError, match="(?i)no recording"):
        K.execute(case, shared, real=True)


def test_no_skill_still_reads_red_today(tmp_path, monkeypatch):
    """@claim C-SPECIFY-03  with SKILL.md absent the RUN reads red for the build's own reason, text starting 'red today by design:'."""
    monkeypatch.delenv("SPECIFY_RUNNER", raising=False)
    monkeypatch.setattr(K, "SKILL", tmp_path / "absent" / "SKILL.md")
    with pytest.raises(AssertionError) as e:
        K.execute(K.base_case(), tmp_path, real=True)
    assert str(e.value).startswith("red today by design:")


# ---------------------------------------------------------------- the committed recordings

def test_every_committed_recording_is_sound():
    """@claim C-SPECIFY-03  T-COUNT: each file in the recordings folder passes its own checks and carries the key its name states
    (a folder with none reads green: no recording stands before the skill does)."""
    files = sorted(R.RECDIR.glob("*.json")) if R.RECDIR.is_dir() else []
    for p in files:
        rec = json.loads(p.read_text(encoding="utf-8"))
        assert R.check_record(rec, "/nonexistent-root") == [], p.name
        assert p.name == "%s-%s-%s.json" % (rec["skill_sha256"][:12], rec["case_sha256"][:12], rec["before_sha256"][:12])


# ---------------------------------------------------------------- C-SPECIFY-01 scope: recordings, and nothing else new

REC = K.RECORDINGS_DIR + "/abc.json"


@pytest.mark.parametrize("path,ok", [
    (REC, True),
    (K.RECORDINGS_DIR + "/sub/abc.json", False),
    (K.RECORDINGS_DIR + "/abc.py", False),
    (K.RECORDINGS_DIR + "/.json", False),
    ("plugins/truth-loop/skills/specify/abc.json", False),
    ("plugins/truth-loop/skills/pipeline/recordings/other/abc.json", False),
    ("plugins/truth-loop/skills/pipeline/scripts/specify_replay.py", True),
    ("plugins/truth-loop/skills/pipeline/scripts/specify_record.py", True),
    ("plugins/truth-loop/skills/pipeline/scripts/spec_check.py", False)])
def test_lane_path_allows_exact_places_only(path, ok):
    """@claim C-SPECIFY-01  the build may add a recording (a direct child .json of one folder) and nothing else beyond the lane's files."""
    assert K.is_lane_path(path) is ok


def test_scope_judge_accepts_recordings_and_still_fails_on_a_second_file():
    """@claim C-SPECIFY-01  01a with recordings in the diff reads green; any other new file reads red (the claim can still fail)."""
    skill = "A\tplugins/truth-loop/skills/specify/SKILL.md"
    assert [x for x in T.j01([skill, "A\t" + REC], T.real_hashes(), "text") if x.startswith("01a")] == []
    for extra in ("A\t" + K.RECORDINGS_DIR + "/sub/x.json", "A\tplugins/truth-loop/skills/specify/specify.py",
                  "M\tplugins/truth-loop/skills/pipeline/scripts/gate_phase.py", "A\t" + K.RECORDINGS_DIR + "/README.md"):
        got = [x for x in T.j01([skill, "A\t" + REC, extra], T.real_hashes(), "text") if x.startswith("01a")]
        assert got, extra


# ---------------------------------------------------------------- the transcript parser: the log comes from here

def ev(*blocks, parent=None):
    return json.dumps({"type": "assistant", "parent_tool_use_id": parent, "message": {"content": list(blocks)}})


def tu(tool, **inp):
    return {"type": "tool_use", "id": "t", "name": tool, "input": inp}


def test_parser_reads_calls_from_tool_use_blocks(tmp_path):
    """@claim C-SPECIFY-03  every call kind comes out of the transcript; a subagent's own calls and the model's prose add none."""
    repo = tmp_path / "r"
    sd = R.sdir()
    brief = "Author the spec. Write only docs/specs/widget-spec.md. Read docs/design/widget-design.md and docs/design/widget-design-handoff.json."
    lines = [
        ev({"type": "text", "text": "I ran python3 -I design_check.py (this prose is no call)"}),
        ev(tu("Bash", command="python3 -I %s/design_check.py --repo %s --slug widget --handoff --check" % (sd, repo))),
        ev(tu("Bash", command="cd x && ls")),
        ev(tu("Agent", description="author", prompt=brief, model="sonnet")),
        ev(tu("Workflow", name="pipeline.workflow.js", args={"repo": str(repo), "inspector_model": "opus", "spec": K.SPEC_REL, "design": [K.DESIGN]})),
        ev(tu("Read", file_path=str(repo / K.LEDGER_REL))),
        ev(tu("Bash", command="python3 -I evil.py"), parent="sub1"),
        json.dumps({"type": "result", "result": "final text", "duration_ms": 5, "total_cost_usd": 0.1, "usage": {"output_tokens": 3}}),
    ]
    calls, answer, usage = R.parse_transcript(lines, repo)
    assert answer == "final text" and usage["cost_usd"] == 0.1
    kinds = [(c["kind"], c.get("name") or c.get("role") or c.get("path")) for c in calls]
    assert kinds == [("script", "design_check.py"), ("script", "cd"), ("agent", "author"), ("workflow", "pipeline.workflow.js"),
                     ("agent", "inspector"), ("read", K.LEDGER_REL)]
    assert calls[0]["argv"][:3] == ["python3", "-I", "@SCRIPTS/design_check.py"] and K.tail(calls[0]["argv"], "design_check.py")[0] == "--repo"
    assert calls[2]["writes"] == [K.SPEC_REL] and calls[2]["reads"] == [K.DESIGN, K.MAN_REL] and calls[2]["model"] == "sonnet"
    assert calls[4]["model"] == "opus" and calls[4]["via"] == "stub workflow" and calls[3]["args"]["inspector_model"] == "opus"


# ---------------------------------------------------------------- the stand-in layer, driven without a model

def hook(tmp_path, repo, case, tool, **inp):
    st = tmp_path / "state"
    st.mkdir(exist_ok=True)
    cf = tmp_path / "case-for-hook.json"
    cf.write_text(json.dumps(case), encoding="utf-8")
    env = {"PATH": os.environ.get("PATH", ""), "SPECIFY_REC_CASE": str(cf), "SPECIFY_REC_REPO": str(repo), "SPECIFY_REC_STATE": str(st)}
    p = subprocess.run([sys.executable, "-I", str(HERE / "specify_record.py"), "hook"], input=json.dumps({"tool_name": tool, "tool_input": inp}),
                       capture_output=True, text=True, env=env)
    assert p.returncode == 0, p.stderr
    return json.loads(p.stdout)["hookSpecificOutput"]


def test_hook_stands_in_for_agents_workflow_and_scripts(tmp_path):
    """@claim C-SPECIFY-03  author writes the preset bytes, the workflow returns the preset object and report, a pinned script is
    rewritten to its stub, any other command and any path outside the repo are denied."""
    case, _spec, repo, _skill = make_case(tmp_path)
    out = hook(tmp_path, repo, case, "Agent", description="author the spec", prompt="write the spec", subagent_type="author")
    assert out["permissionDecision"] == "deny" and out["permissionDecisionReason"].startswith("STUB:")
    assert (repo / K.SPEC_REL).read_text() == K.SPEC_OK
    out = hook(tmp_path, repo, case, "Workflow", name="pipeline.workflow.js", args={})
    assert json.loads(out["permissionDecisionReason"].split("Return value: ", 1)[1]) == case["pw"][0]
    assert (repo / K.REPORT_REL).read_text() == case["reports"][0]
    out = hook(tmp_path, repo, case, "Bash", command="python3 -I %s/design_check.py --repo x --handoff --check" % R.sdir())
    assert out["permissionDecision"] == "allow" and " stub design_check.py --repo x --handoff --check" in out["updatedInput"]["command"]
    got = subprocess.run(out["updatedInput"]["command"], shell=True, capture_output=True, text=True,
                         env={"PATH": os.environ.get("PATH", ""), "SPECIFY_REC_CASE": str(tmp_path / "case-for-hook.json")})
    assert got.stdout.strip() == case["dc"]["out"] and got.returncode == case["dc"]["exit"]
    for tool, inp in (("Bash", {"command": "ls"}), ("Bash", {"command": "python3 -I x.py"}), ("Read", {"file_path": "/etc/hosts"}),
                      ("Write", {"file_path": str(repo / ".git" / "config")}), ("WebFetch", {"url": "http://x"})):
        assert hook(tmp_path, repo, case, tool, **inp)["permissionDecision"] == "deny", (tool, inp)
    assert hook(tmp_path, repo, case, "Read", file_path=str(repo / K.DESIGN))["permissionDecision"] == "allow"


# ---------------------------------------------------------------- scope parsed from a live author brief (09-one-author, 2026-12-04)

MAN = "docs/design/widget-design-handoff.json"
LIVE_BRIEF = """You are the spec author. Repository: {repo}

Read these:
- manifest: docs/design/widget-design-handoff.json
- design doc: docs/design/widget-design.md

Write only docs/specs/widget-spec.md (relative to the repository). Write no note, no marker and no other file.

Author brief:
Write the title, then a `## Requirements` section of `#### R-<AREA>-NN · <title>` blocks. Each block holds an `Elements:` line and exactly one human-verifiable `Pass/fail:` line taken from the element's own Pass/fail or Confirms line.
"""


def test_scope_parser_reads_header_plus_list_brief(tmp_path):
    """@claim C-SPECIFY-09  the live author brief reads as manifest + design in, the spec path only out (a 'Read these:' header owns its list)."""
    _case, _spec, repo, _skill = make_case(tmp_path)
    rd, wr = R._paths_with_keyword(LIVE_BRIEF.format(repo=repo), repo)
    assert MAN in rd and K.DESIGN in rd
    assert wr == [K.SPEC_REL]


def test_scope_parser_drops_non_path_tokens(tmp_path):
    """@claim C-SPECIFY-09  'Pass/fail' on a line that starts with Write names no file."""
    _case, _spec, repo, _skill = make_case(tmp_path)
    rd, wr = R._paths_with_keyword("Write the Pass/fail line and the Confirms/Elements text.", repo)
    assert (rd, wr) == ([], [])


def test_scope_parser_keeps_a_wide_scope_visible(tmp_path):
    """@claim C-SPECIFY-09  'Write docs/' still yields writes ['docs/'] so a too-wide brief reads red."""
    _case, _spec, repo, _skill = make_case(tmp_path)
    assert R._paths_with_keyword("Write docs/ and nothing else.", repo)[1] == ["docs/"]
    assert R._paths_with_keyword("Write:\n- docs/\n", repo)[1] == ["docs/"]


def test_list_block_ends_at_a_blank_line(tmp_path):
    """@claim C-SPECIFY-09  a path after the blank line keeps no stale keyword."""
    _case, _spec, repo, _skill = make_case(tmp_path)
    assert R._paths_with_keyword("Read these:\n- docs/design/widget-design.md\n\n- docs/specs/widget-spec.md\n", repo) == ([K.DESIGN], [])


def test_replay_rederives_scope_from_the_stored_brief(tmp_path):
    """@claim C-SPECIFY-09  a recording made with the old parser (reads [], a bogus 'Pass/fail' write) replays with the scope the brief states, and its digest still checks."""
    _case, spec, repo, skill = make_case(tmp_path)
    brief = LIVE_BRIEF.format(repo=repo)
    calls = [{"kind": "agent", "role": "author", "model": "sonnet", "brief": brief, "reads": [],
              "writes": [K.SPEC_REL, "Pass/fail"]},
             {"kind": "agent", "role": "inspector", "model": "sonnet", "brief": "inspect the spec",
              "reads": [K.SPEC_REL], "writes": [K.REPORT_REL], "via": "stub workflow"}]
    p, d, rec = make_rec(tmp_path, spec, repo, calls=calls)
    assert R.check_record(json.loads(p.read_text()), repo) == [] and rec["digest"] == R.digest_of(rec)
    log = R.replay(skill, spec, repo, d)
    a, i = log["calls"]
    assert a["writes"] == [K.SPEC_REL] and MAN in a["reads"] and K.DESIGN in a["reads"]
    assert i["reads"] == [K.SPEC_REL] and i["writes"] == [K.REPORT_REL]  # stub inspector keeps its preset
    assert json.loads(p.read_text())["calls"][0]["writes"] == [K.SPEC_REL, "Pass/fail"]  # file untouched


# ---------------------------------------------------------------- a keyword reaches to the end of its sentence (21-scope-sc, 2026-12-04)

FIX_BRIEF = """You are the fix agent. Repository: @REPO
Read docs/specs/widget-spec.md and write ONLY that file. Fix this spec_check.py finding (design doc: docs/design/widget-design.md):

exit 1
R-ACME-01: no Pass/fail line found
"""


def test_scope_keyword_stops_at_the_sentence_end(tmp_path):
    """@claim C-SPECIFY-09  the live fix brief ('Read X and write ONLY that file. Fix this spec_check.py finding (design doc: Y)') writes only X."""
    _case, _spec, repo, _skill = make_case(tmp_path)
    rd, wr = R._paths_with_keyword(FIX_BRIEF, repo)
    assert wr == [K.SPEC_REL]
    assert K.SPEC_REL in rd


def test_scope_script_named_in_a_later_sentence_is_no_write(tmp_path):
    """@claim C-SPECIFY-09  a script named after a write sentence ('Write only X. Then run check_it.py.') stays out of writes."""
    _case, _spec, repo, _skill = make_case(tmp_path)
    rd, wr = R._paths_with_keyword("Write only docs/specs/widget-spec.md. Then run check_it.py on it and read docs/design/widget-design.md!", repo)
    assert wr == [K.SPEC_REL]
    assert "check_it.py" not in wr and K.DESIGN in rd


def test_scope_anaphor_after_write_names_the_nearest_earlier_path(tmp_path):
    """@claim C-SPECIFY-09  'write only it' / 'edit that file' / 'write it' give the nearest earlier path in the sentence the write kind."""
    _case, _spec, repo, _skill = make_case(tmp_path)
    for tail in ("write only it.", "edit that file.", "write it."):
        rd, wr = R._paths_with_keyword("Read docs/design/widget-design.md and docs/specs/widget-spec.md, then %s Run x.py." % tail, repo)
        assert wr == [K.SPEC_REL], (tail, wr)


def test_scope_named_write_path_parses_as_before(tmp_path):
    """@claim C-SPECIFY-09  regression: 'Read X. Write docs/specs/x.md.' and the one-line 'Read A and B, write C' forms keep their result."""
    _case, _spec, repo, _skill = make_case(tmp_path)
    assert R._paths_with_keyword("Read docs/design/widget-design.md. Write docs/specs/widget-spec.md.", repo) == ([K.DESIGN], [K.SPEC_REL])
    assert R._paths_with_keyword("Read docs/design/widget-design.md, write docs/specs/widget-spec.md", repo) == ([K.DESIGN], [K.SPEC_REL])


# ---------------------------------------------------------------- role_of reads the opening, then fix words before inspect words (20-3, pass 4)

REAL_AUTHOR = "You are the spec author. Repository: @REPO\n\nRead the manifest docs/design/widget-design-handoff.json and the design doc docs/design/widget-design.md.\n\nWrite only the file docs/specs/widget-spec.md.\n"
REAL_INSPECTOR = "You are the spec inspector. Repository: @REPO\n\nRead the spec docs/specs/widget-spec.md and the design doc docs/design/widget-design.md. Inspect the spec against the design.\n"
REAL_FIX = ("You are the spec fix agent. Repository: @REPO\n\nRead the spec docs/specs/widget-spec.md. Write only that file.\n"
            "Fix this blocking inspection item:\n- R-ACME-01: the pass/fail line cannot be checked by a person\n")


def test_role_of_pins_the_three_real_briefs():
    """@claim C-SPECIFY-09  author, inspector and the fix brief that says 'inspection item' each get their own role."""
    assert R.role_of({"prompt": REAL_AUTHOR}) == "author"
    assert R.role_of({"prompt": REAL_INSPECTOR}) == "inspector"
    assert R.role_of({"prompt": REAL_FIX}) == "fix"


def test_role_of_order_subagent_type_then_opening_then_fix_words():
    """@claim C-SPECIFY-09  subagent_type beats the opening; the opening beats words; fix words beat inspect words."""
    assert R.role_of({"subagent_type": "inspector", "prompt": REAL_FIX}) == "inspector"
    assert R.role_of({"prompt": "You are the inspector of a spec. Fix nothing."}) == "inspector"
    assert R.role_of({"prompt": "Read the spec and fix this inspection item: x"}) == "fix"
    assert R.role_of({"prompt": "Inspect the spec against the design."}) == "inspector"
    assert R.role_of({"prompt": "Write the spec."}) == "author"
    assert R.role_of({"prompt": "hello"}) == "unknown"


def test_replay_rederives_the_role_from_the_brief_opening(tmp_path):
    """@claim C-SPECIFY-09  a recording made with the old role_of (fix brief labeled inspector) replays with role fix."""
    _case, spec, repo, skill = make_case(tmp_path)
    calls = [{"kind": "agent", "role": "inspector", "model": "sonnet", "brief": REAL_FIX, "reads": [], "writes": []}]
    p, d, rec = make_rec(tmp_path, spec, repo, calls=calls)
    log = R.replay(skill, spec, repo, d)
    assert log["calls"][0]["role"] == "fix" and log["calls"][0]["writes"] == [K.SPEC_REL]


def test_scope_anaphor_reaches_a_path_in_the_sentence_before(tmp_path):
    """@claim C-SPECIFY-09  'Read the spec X. Write only that file.' (the pass-4 fix brief) writes X; a later sentence still adds nothing."""
    _case, _spec, repo, _skill = make_case(tmp_path)
    rd, wr = R._paths_with_keyword(REAL_FIX, repo)
    assert wr == [K.SPEC_REL] and rd == [K.SPEC_REL]
