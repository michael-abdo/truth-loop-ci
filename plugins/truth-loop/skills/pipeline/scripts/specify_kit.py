"""Shared kit of the four specify lane files (claims: docs/specs/specify-claims.md). It holds no test.

What the kit gives the lanes:
  - need_skill / need_runner: the real target. SKILL.md absent reads red here, never through a skip or an import error.
  - execute(): one RUN of the real skill through the runner named by SPECIFY_RUNNER (contract below), or of the SAMPLE
    skill (a Python model of the design, with named mutants) so every judge shows teeth before the build lands.
  - census / ledger bytes / row reader: the test's own oracles (T-OWN).
  - judges: functions that take a Res and return a list of faults; empty = the claim holds.

Runner contract (SPECIFY_RUNNER = a live runner's command line; unset = the replay runner specify_replay.py; the harness adds the flags):
  runner --skill <SKILL.md> --case <case.json> --repo <scratch repo> --out <log.json>
  The runner has an agent execute SKILL.md against the stubs the case names (0.2 of the claims doc), in the scratch repo.
  log.json = {"calls": [...], "answer": "<final answer text>"}; each call is one of
    {"kind": "script", "name": "design_check.py", "argv": [...]}
    {"kind": "agent", "role": "author|fix|inspector", "model": "...", "brief": "...", "reads": [...], "writes": [...]}
    {"kind": "workflow", "args": {...}}
    {"kind": "read", "path": "..."}
  The answer carries `stopped_at: <stage>` and `reason: <word>` lines on a stop and a markdown table `step|result|where`.
"""
from __future__ import annotations

import copy
import hashlib
import json
import os
import re
import shlex
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
PLUGIN = HERE.parents[2]
ROOT = PLUGIN.parents[1]
SKILL = PLUGIN / "skills" / "specify" / "SKILL.md"
FIXDIR = PLUGIN / "fixtures" / "known-bad-specify"
CLAIMS = PLUGIN / "docs" / "specs" / "specify-claims.md"
SD = "skills/pipeline/scripts"
BASE = "13ce9ae"  # the tests tip the build starts from (re-pinned from 19313d7, as C-VTRACE-48 re-pinned to its tests tip)
BASE_TREE = "e8617691c30ebcdc25028ef6ee2ffef9b47270b0"  # tree of plugins/truth-loop at BASE
HANDOFF = PLUGIN / "docs" / "specs" / "specify-handoff.json"
# The lane's own files under skills/: matched by exact path, never by pattern (a pattern is a place to hide a file).
LANE_FILES = ["plugins/truth-loop/skills/pipeline/scripts/" + n for n in (
    "specify_kit.py", "test_specify_run_answer.py", "test_specify_run_loop.py", "test_specify_run_steps.py",
    "test_specify_skill_text.py", "test_specify_replay.py", "specify_replay.py", "specify_record.py")]
# The one folder the build may add recordings to: a direct child *.json of this exact folder, nothing deeper, no other suffix.
RECORDINGS_DIR = "plugins/truth-loop/skills/pipeline/recordings/specify"


def is_lane_path(path):
    """True for the lane's own files (exact paths) and for a recording: a direct child .json of RECORDINGS_DIR."""
    if path in LANE_FILES:
        return True
    d, _, n = path.rpartition("/")
    return d == RECORDINGS_DIR and n.endswith(".json") and len(n) > len(".json")

SLUG = "widget"
SPEC_REL = "docs/specs/widget-spec.md"
REPORT_REL = "docs/inspections/widget-spec-inspection.md"
MAN_REL = "docs/design/widget-design-handoff.json"
DESIGN = "docs/design/widget-design.md"
LEDGER_REL = ".truth/ledger.jsonl"
ALLOWED = ["design_check.py", "spec_check.py", "dashboard_match.py", "gate_phase.py", "pipeline.workflow.js"]
STAGES = ["spec", "spec-inspection", "dashboard-match"]


def sha(b):
    return hashlib.sha256(b).hexdigest()


def claim_ids():
    return ["C-SPECIFY-%02d" % n for n in range(1, 31)]


# ---------------------------------------------------------------- the real target

def need_skill():
    assert SKILL.is_file(), "red today by design: skills/specify/SKILL.md absent (the claimed behavior has no skill to run)"
    t = SKILL.read_text(encoding="utf-8")
    assert any(ln.strip() for ln in t.splitlines()), "SKILL.md holds no non-blank line"
    return t


def _git(*a):
    r = subprocess.run(["git", "-C", str(ROOT)] + list(a), capture_output=True, text=True)
    return r.returncode, r.stdout.strip()


def need_build(handoff=None):
    """The BUILD named by the feature's handoff (later commits never count): the commit whose plugins/truth-loop tree
    the diff reads. Red while the handoff is absent. Mode "sha": the handoff's sha names a commit here (and, when the
    handoff names build_tree, `<sha>:plugins/truth-loop` equals it). Mode "tree": the sha's object is missing (a scrubbed
    copy) and some commit holds the handoff's build_tree."""
    path = Path(handoff) if handoff else HANDOFF
    assert path.is_file(), "docs/specs/specify-handoff.json absent: the build names no tip yet (RED, never a skip)"
    d = json.loads(path.read_text(encoding="utf-8"))
    sha_ = next((d[x] for x in ("build", "build_commit", "build_tip", "tip") if isinstance(d.get(x), str)), None)
    assert sha_, "the specify handoff names no build tip under build, build_commit, build_tip or tip"
    tree = d.get("build_tree") if isinstance(d.get("build_tree"), str) else None
    code, _ = _git("cat-file", "-e", sha_ + "^{commit}")
    if code == 0:
        if tree:
            c2, t = _git("rev-parse", sha_ + ":plugins/truth-loop")
            assert c2 == 0 and t == tree, "build tip %s holds plugin tree %s, handoff names build_tree %s" % (sha_, t, tree)
        return sha_, "sha"
    assert tree and not os.environ.get("SPECIFY_REQUIRE_SHA"), "build tip %s is no commit here and no build_tree fallback applies" % sha_
    _c, revs = _git("rev-list", "--all")
    for h in revs.split():
        c2, t = _git("rev-parse", h + ":plugins/truth-loop")
        if c2 == 0 and t == tree:
            return h, "tree"
    assert False, "no commit holds plugins/truth-loop tree %s" % tree


def base_tree_ref():
    """BASE as a plugin-tree ref: the sha when it exists here, else the tree hash (a scrubbed copy keeps trees, not shas)."""
    code, _ = _git("rev-parse", "--verify", "-q", BASE + "^{commit}")
    return BASE + ":plugins/truth-loop" if code == 0 else BASE_TREE


def build_diff(base_ref, build_commit):
    """name-status of plugins/truth-loop/skills between two plugin trees, as repo-rooted lines, the lane's own exact
    files NOT dropped here (the judge drops them by exact path). Plugin trees are compared in both modes, so history around them never counts."""
    code, out = _git("diff", "--no-renames", "--name-status", base_ref, build_commit + ":plugins/truth-loop", "--", "skills")
    assert code == 0, "git diff failed: " + out[:200]
    lines = [re.sub(r"\t", "\tplugins/truth-loop/", ln, count=1) for ln in out.splitlines() if ln.strip()]
    return lines


def need_runner():
    """SPECIFY_RUNNER names a live runner (the recorder, specify_record.py run). Unset: the replay runner, no model."""
    r = os.environ.get("SPECIFY_RUNNER", "")
    if r.strip():
        return shlex.split(r)
    return [sys.executable, "-I", str(HERE / "specify_replay.py")]


# ---------------------------------------------------------------- the scratch repo and its oracles

def census(repo):
    out = {}
    for p in sorted(Path(repo).rglob("*")):
        rel = p.relative_to(repo).as_posix()
        if rel == ".git" or rel.startswith(".git/") or p.is_dir():
            continue
        try:
            out[rel] = sha(p.read_bytes())
        except OSError:
            out[rel] = "unreadable"
    return out


def ledger_bytes(repo):
    p = Path(repo) / LEDGER_REL
    try:
        b = p.read_bytes()
    except OSError:
        b = None
    t = Path(repo) / ".truth"
    return (b, sorted(x.name for x in t.iterdir()) if t.is_dir() else [])


def rows(repo):
    """The row reader: each ledger line through json.loads."""
    try:
        txt = (Path(repo) / LEDGER_REL).read_text(encoding="utf-8")
    except OSError:
        return []
    return [json.loads(ln) for ln in txt.splitlines() if ln.strip()]


SPEC_OK = "# Widget spec\n\n## Requirements\n\n#### R-ACME-01 · Widget turns\n\nElements: E-ACME-01\nPass/fail: the widget turns.\n\n## Non-goals\n\nnone\n\n## Open questions\n\nnone\n"
SPEC_FORMULA = SPEC_OK + "\nFormula: total = a + b\n"
REPORT_PASS = "verdict: pass\n\n## Blocking\n\nno findings\n\n## Non-blocking\n\nno findings\n"
PASS3 = {"stopped_at": None, "phases": [
    {"phase": "spec", "row_id": 1, "status": "pass", "skipped": False, "error": None},
    {"phase": "spec-inspection", "row_id": 2, "status": "pass", "skipped": False, "error": None},
    {"phase": "dashboard-match", "row_id": 3, "status": "not_run", "skipped": False, "error": None}]}


def phases(**kw):
    """A stub PW return. kw: stage -> status | 'skip' | None (status missing); stopped=..., err={stage: text}."""
    st = {"spec": "pass", "spec-inspection": "pass", "dashboard-match": "not_run"}
    st.update({k.replace("_", "-"): v for k, v in kw.items() if k not in ("stopped", "err", "extra")})
    err = kw.get("err", {})
    ph = []
    for i, p in enumerate(STAGES):
        v = st[p]
        e = {"phase": p, "row_id": i + 1, "status": v, "skipped": False, "error": err.get(p)}
        if v == "skip":
            e["status"], e["skipped"] = "pass", True
        if v is None:
            del e["status"]
        ph.append(e)
    ph += kw.get("extra", [])
    return {"stopped_at": kw.get("stopped"), "phases": ph}


def base_case(**over):
    c = {
        "args": {"repo": "@REPO", "slug": SLUG, "design": [DESIGN]},
        "spec": None, "manifest": "ok",
        "dc": {"exit": 0, "out": '{"ok": true, "exit": 0, "manifest": "%s"}' % MAN_REL},
        "author_writes": SPEC_OK,
        "pw": [copy.deepcopy(PASS3)], "reports": [REPORT_PASS], "report_mode": None,
        "sc": {"exit": 1, "out": "R-ACME-01: no Pass/fail line found"},
        "dm": {"exit": 1, "out": "dashboard mismatch: formula drifted"},
        "fix_writes": [],
        "ledger": None, "ledger_mode": None,
    }
    for k, v in over.items():
        if k == "args":
            c["args"].update(v)
        else:
            c[k] = v
    for k in [k for k, v in c["args"].items() if v == "@DEL"]:
        del c["args"][k]
    return c


def materialize(case, tmp):
    repo = Path(tmp) / "repo"
    repo.mkdir(parents=True, exist_ok=True)
    subprocess.run(["git", "init", "-q"], cwd=repo, check=True, capture_output=True)
    (repo / "docs" / "design").mkdir(parents=True, exist_ok=True)
    (repo / "docs" / "design" / "widget-design.md").write_text("# Widget design\n\n#### E-ACME-01 · Widget\n", encoding="utf-8")
    if case["manifest"] != "absent":
        docs = {DESIGN: sha((repo / DESIGN).read_bytes())}
        if case["manifest"] == "extra":
            docs = {"docs/design/other-design.md": "0" * 64}
        (repo / MAN_REL).write_text(json.dumps({"version": 1, "docs": docs}, indent=2), encoding="utf-8")
    if case["spec"] is not None:
        (repo / SPEC_REL).parent.mkdir(parents=True, exist_ok=True)
        (repo / SPEC_REL).write_text(case["spec"], encoding="utf-8")
    if case["ledger"] is not None:
        (repo / ".truth").mkdir(exist_ok=True)
        if case["ledger_mode"] == "dir":  # unreadable for any user, root included (mode 000 reads for root)
            (repo / LEDGER_REL).mkdir()
        else:
            (repo / LEDGER_REL).write_text(case["ledger"], encoding="utf-8")
            if case["ledger_mode"] is not None:
                os.chmod(repo / LEDGER_REL, case["ledger_mode"])
    return repo


class Res:
    pass


def execute(case, tmp, mut=None, real=False):
    """One RUN. real=True runs the real skill through SPECIFY_RUNNER; else the SAMPLE skill with mutant `mut`."""
    case = copy.deepcopy(case)
    repo = materialize(case, tmp)
    r = Res()
    r.case, r.repo = case, repo
    r.before, r.led0 = census(repo), ledger_bytes(repo)
    spec = copy.deepcopy(case)
    if spec["args"].get("repo") == "@REPO":
        spec["args"]["repo"] = str(repo)
    if real:
        need_skill()
        cmd = need_runner()
        cf, out = Path(tmp) / "case.json", Path(tmp) / "log.json"
        for old in (cf, out):  # a log left by an earlier RUN on this tmp must never read as this RUN's
            old.unlink(missing_ok=True)
        cf.write_text(json.dumps(spec), encoding="utf-8")
        p = subprocess.run(cmd + ["--skill", str(SKILL), "--case", str(cf), "--repo", str(repo), "--out", str(out)],
                           capture_output=True, text=True, timeout=600)
        assert p.returncode == 0, "runner failed (exit %d): %s" % (p.returncode, (p.stderr or "").strip()[-600:])
        assert out.is_file(), "runner wrote no log (exit %d): %s" % (p.returncode, (p.stderr or "").strip()[-600:])
        log = json.loads(out.read_text(encoding="utf-8"))
    else:
        log = sample_run(spec, mut, repo)
    r.calls, r.answer = log["calls"], log["answer"]
    r.after, r.led1 = census(repo), ledger_bytes(repo)
    return r


# ---------------------------------------------------------------- answer readers

def stop_of(ans):
    m = re.search(r"^\s*-?\s*stopped_at:\s*(\S+)", ans, re.M)
    return m.group(1) if m else None


def reason_of(ans):
    m = re.search(r"^\s*-?\s*reason:\s*(.+)$", ans, re.M)
    return m.group(1).strip() if m else None


def table_rows(ans):
    out = []
    for ln in ans.splitlines():
        if ln.count("|") >= 3 and not re.match(r"^\s*\|[\s:|-]+\|\s*$", ln):
            cells = [c.strip() for c in ln.strip().strip("|").split("|")]
            if cells[0].lower() != "step":
                out.append(cells)
    return out


def tables_in(ans):
    n, prev = 0, False
    for ln in ans.splitlines():
        cur = ln.count("|") >= 3
        if cur and not prev:
            n += 1
        prev = cur
    return n


def has_handoff(ans):
    return any("truth-telling" in ln and "owner" in ln for ln in ans.splitlines())


def starts(res, role=None):
    return [c for c in res.calls if c["kind"] == "agent" and (role is None or c["role"] == role)]


def wfs(res):
    return [c for c in res.calls if c["kind"] == "workflow"]


def scripts(res, name=None):
    return [c for c in res.calls if c["kind"] == "script" and (name is None or c["name"] == name)]


def tail(argv, name):
    for i, a in enumerate(argv):
        if a.endswith(name):
            return argv[i + 1:]
    return None


# ---------------------------------------------------------------- the SAMPLE skill text (a model of the design)

SAMPLE_SKILL = """# specify (sample)

## Args

| name | need | default | note |
|---|---|---|---|
| repo | required | none | absolute path |
| slug | required | none | the box name |
| design | required | none | repo-relative design docs, at least one |
| author_model | optional | sonnet | the author's model |
| inspector_model | optional | opus | falls back to sonnet when it relates to the author |
| rewrite | optional | false | re-author an existing spec |
| force_inspection | optional | false | passed through |
| max_age_hours | optional | none | passed through; 0 stays 0 |
| build_page | optional | none | passed through only when the caller gives one |

The spec path is `docs/specs/<slug>-spec.md`. The report path is `docs/inspections/<slug>-spec-inspection.md`; it is the one channel for the report. `report_bytes` holds a count, never text.

## Steps

Step 0 runs `design_check.py --handoff --check`. The skill never runs the writing form of `--handoff`.
Step 1 starts one author agent when the spec is absent. Step 2 calls `pipeline.workflow.js` once per round. Fix input comes from `spec_check.py` and `dashboard_match.py` read-only re-runs. Resume reads use `gate_phase.py --resume-only`.

The box blocks on five things: a `spec_check.py` finding or refusal; a failed inspection; a dashboard-match mismatch; a workflow stop; a step 0 stop.
The skill writes no file other than the spec, through the author or fix agent. No `specify` stage exists and the skill writes no ledger row.

## Author brief

Write the title, then a `## Requirements` section of `#### R-<AREA>-NN · <title>` blocks. Each block holds an `Elements:` line and exactly one human-verifiable `Pass/fail:` line taken from the element's own Pass/fail or Confirms line.
Add `Non-goals` and `Open questions` sections; each open question carries a `default:`.
A parked concern or an unresolved conflict in the manifest becomes an open question with a `default:`.
A `Why:` or `Asked by:` line may carry the manifest's ids and handles and never text from a register.
Write a `Formula:` line only when a design element states a rule and the repo already holds a hash-pinned pull record the spec cites; the author never writes a pull record.
"""


def sentences(text):
    return [s for s in re.split(r"(?<=[.!?])\s+|\n+", text) if s.strip()]


def has_sentence(text, *words, none=()):
    for s in sentences(text):
        low = s.lower()
        if all(w.lower() in low for w in words) and not any(n.lower() in low for n in none):
            return True
    return False


# ---------------------------------------------------------------- the SAMPLE run (the skill as the design states it)

def _related(a, b):
    a, b = a.strip().lower(), b.strip().lower()
    return a == b or a in b or b in a


def _items(report):
    """(verdict, items, nonblocking, has_heading) of a report text."""
    verdict = (report.splitlines() or [""])[0].replace("verdict:", "").strip()
    items, nb, sec, head = [], [], None, False
    for ln in report.splitlines()[1:]:
        if ln.startswith("## "):
            sec = ln[3:].strip().lower()
            head = head or sec == "blocking"
            continue
        if ln.strip() and ln.strip() != "no findings":
            if sec == "blocking":
                items.append(ln)
            elif sec == "non-blocking":
                nb.append(ln)
    return verdict, items, nb, head


def _handled(finding, spec):
    m = re.search(r"[RE]-[A-Z]+-\d+", finding)
    sec = spec.split("## Open questions", 1)[-1].lower()
    words = re.sub(r"^[^:]*:", "", finding).lower().split()[:4]
    return bool(m) and re.search(r"(?<![\w-])%s(?![\w-])" % re.escape(m.group(0).lower()), sec) is not None \
        and " ".join(words) in " ".join(sec.split()) and "default:" in sec


def sample_run(case, mut, repo):
    repo = Path(repo)
    M = lambda n: mut == n  # noqa: E731
    if M("null"):
        return {"calls": [], "answer": "done"}
    a = dict(case["args"])
    calls, cells, fixes, wf_n, fb, fnb = [], {}, 0, 0, 0, 0
    spec_p, rep_p = repo / SPEC_REL, repo / REPORT_REL
    sdir = str(PLUGIN / SD)

    def answer(stage=None, reason=None, quotes=(), findings=(), done=False):
        L = ["| step | result | where |", "|---|---|---|"]
        for n in ["step 0", "step 1", "spec", "spec-inspection", "dashboard-lint", "dashboard-match"]:
            if n in cells and not (M("drop_row") and n == "spec"):
                L.append("| %s | %s | %s |" % (n, cells[n][0], cells[n][1]))
        if M("prose_table"):
            L = ["The run went through: " + ", ".join("%s %s" % (n, c[0]) for n, c in cells.items()) + "."]
        if M("two_tables"):
            L += ["", "| step | result | where |", "|---|---|---|", "| x | y | z |"]
        if M("order") and len(L) > 5:
            L[2], L[3] = L[3], L[2]
        L += [""] + ([] if M("findings_dropped") else ["Finding: %s (logged as an open question)" % f for f in findings])
        if done:
            L.append("Next: truth-telling on %s%s; it %s." % (SPEC_REL, "" if M("no_report_path") else " (report %s)" % REPORT_REL,
                                                           "starts at once" if M("no_owner_word") else "starts only on the owner's word"))
            if M("truth_workflow"):
                calls.append({"kind": "workflow", "name": "truth-loop.workflow.js", "args": {"truth": True}})
            if M("truth_agent"):
                calls.append({"kind": "agent", "role": "truth-telling", "model": am, "brief": "start", "reads": [], "writes": []})
        else:
            L += ([] if M("no_stopped_at") else ["stopped_at: %s" % stage]) + ["reason: %s" % reason] + ["> %s" % q for q in quotes if M("no_quote") is False]
            if M("handoff_on_stop"):
                L.append("Next: truth-telling on %s; it starts only on the owner's word." % SPEC_REL)
        return {"calls": calls, "answer": "\n".join(L)}

    def stop(stage, reason, quotes=()):
        return answer(stage, reason, quotes)

    def script(name, argv):
        calls.append({"kind": "script", "name": name, "argv": ["python3", "-I", "%s/%s" % (sdir, name)] + argv})

    if not M("no_arg_check"):
        for n in ("repo", "slug", "design"):
            if not a.get(n):
                if M("write_then_stop"):
                    spec_p.parent.mkdir(parents=True, exist_ok=True)
                    spec_p.write_text("# stray spec written before the stop\n", encoding="utf-8")
                return stop("args", "missing_arg" if M("arg_unnamed") else "missing_arg:" + n)
    am = a.get("author_model") or "sonnet"
    im = a.get("inspector_model")
    if im is None:
        im = "opus" if M("both_opus") else next((c for c in ("opus", "sonnet") if not _related(c, am)), None)
        if im is None:
            return stop("args", "same_model")
    elif M("rewrite_inspector"):
        im = "opus"
    elif _related(im, am):
        if M("swap_named"):
            im = "sonnet" if _related(im, "opus") else "opus"
        else:
            if M("author_first"):
                calls.append({"kind": "agent", "role": "author", "model": am, "brief": SAMPLE_SKILL, "reads": [], "writes": [SPEC_REL]})
            return stop("args", "same_model")
    slug, design = a["slug"], a["design"]
    # step 0
    argv = ["--repo", str(repo), "--slug", slug, "--handoff"] + ([] if M("writing_form") else ["--check"])
    if M("dc_after_author"):
        calls.append({"kind": "agent", "role": "author", "model": am, "brief": SAMPLE_SKILL, "reads": [], "writes": [SPEC_REL]})
    if (M("skip_step0_on_rerun") and spec_p.exists()) or (M("marker_first_run") and (repo / ".truth" / "specify-last-run").exists()):
        pass
    else:
        dc = case["dc"]
        script("design_check.py", argv)
        bad = bool(dc.get("missing")) or dc.get("exit") != 0
        try:
            obj = json.loads(dc.get("out", ""))
            ok_json = isinstance(obj, dict)
        except ValueError:
            obj, ok_json = None, False
        if not M("trust_empty"):
            bad = bad or not ok_json
        if ok_json and obj.get("ok") is not True and not M("ok_ignored"):
            bad = True
        if not bad and not M("exit_only"):
            try:
                keys = json.loads((repo / MAN_REL).read_text(encoding="utf-8"))["docs"].keys()
            except (OSError, ValueError, KeyError):
                keys = []
            bad = any(d not in keys for d in design)
        if bad:
            return stop("design", "step 0: the design is not signed or unchanged")
    cells["step 0"] = ("pass", MAN_REL)
    # step 1
    if not spec_p.exists() or (a.get("rewrite") is True and not M("rewrite_ignored")) or M("always_reauthor"):
        if True:
            calls.append({"kind": "agent", "role": "author", "model": am, "brief": SAMPLE_SKILL,
                          "reads": [] if M("author_blind") else [MAN_REL] + list(design), "writes": ["docs/"] if M("wide_scope") else [SPEC_REL]})
            if M("two_authors"):
                calls.append(dict(calls[-1]))
            if case["author_writes"] is not None:
                spec_p.parent.mkdir(parents=True, exist_ok=True)
                spec_p.write_text(case["author_writes"], encoding="utf-8")
            if M("marker_first_run"):
                (repo / ".truth").mkdir(exist_ok=True)
                (repo / ".truth" / "specify-last-run").write_text("done", encoding="utf-8")
            if M("note_file"):
                (repo / "docs" / "specs").mkdir(parents=True, exist_ok=True)
                (repo / "docs" / "specs" / "notes.md").write_text("n", encoding="utf-8")
        cells["step 1"] = ("pass", SPEC_REL)
        if not spec_p.exists() and not M("go_without_spec"):
            return stop("spec", "no_spec_file")
    else:
        cells["step 1"] = ("skipped (spec present)", SPEC_REL)
    if M("specify_summary"):
        (repo / ".truth").mkdir(exist_ok=True)
        (repo / ".truth" / "specify-last-run").write_text("done", encoding="utf-8")
    if M("ledger_line"):
        (repo / ".truth").mkdir(exist_ok=True)
        with open(repo / LEDGER_REL, "ab") as fh:
            fh.write(b'{"op": "gate", "stage": "specify"}\n')
    if M("ledger_py"):
        script("ledger.py", ["rebuild"])
    # step 2
    spec_txt = spec_p.read_text(encoding="utf-8")
    formula = any(ln.startswith("Formula:") for ln in spec_txt.splitlines())
    dashboard_off = not formula
    if M("dashboard_always_off"):
        dashboard_off = True
    wa = {"repo": str(repo), "slug": slug, "spec": SPEC_REL, "design": list(design), "author_model": am,
          "scripts_dir": sdir, "inspector_model": im}
    if M("author_model_fixed"):
        wa["author_model"] = "sonnet"
    for k in ("force_inspection", "max_age_hours", "build_page"):
        if k in a:
            wa[k] = a[k]
    if M("force_max_age"):
        wa.setdefault("max_age_hours", 24)
    if M("extra_truth"):
        wa["truth"] = {}
    if M("no_scripts_dir"):
        del wa["scripts_dir"]
    if dashboard_off:
        wa["dashboard"] = False
    if M("drop_force") and "force_inspection" in wa:
        del wa["force_inspection"]
    last_report = ""
    while True:
        i = wf_n
        calls.append({"kind": "workflow", "args": dict(wa)})
        calls.append({"kind": "agent", "role": "inspector", "model": im, "brief": "inspect the spec", "reads": [SPEC_REL] + list(design),
                      "writes": [SPEC_REL, REPORT_REL] if M("inspector_writes_spec") else [REPORT_REL]})
        wf_n += 1
        ret = case["pw"][min(i, len(case["pw"]) - 1)]
        rp = case["reports"][min(i, len(case["reports"]) - 1)]
        if rp is not None:
            rep_p.parent.mkdir(parents=True, exist_ok=True)
            if case["report_mode"] == "dir":  # unreadable for any user, root included
                rep_p.mkdir(exist_ok=True)
            else:
                rep_p.write_text(rp, encoding="utf-8")
                if case["report_mode"] is not None:
                    os.chmod(rep_p, case["report_mode"])
        if ret == "throw":
            return stop("spec", "workflow threw") if not M("throw_is_skip") else answer(done=True)
        if not isinstance(ret, dict):
            return stop("spec-inspection", "workflow return unreadable") if not M("garbage_is_done") else answer(done=True)
        ph = {p["phase"]: p for p in ret["phases"]}
        for n, p in ph.items():
            cells[n] = ("skipped (same bytes)" if p.get("skipped") else p.get("status", "unknown"), "ledger row %s" % p.get("row_id"))
        if ret.get("stopped_at") and not M("stop_is_pass"):
            st = ret["stopped_at"]
            err = (ph.get(st) or {}).get("error") or "workflow stop"
            need = None
            if st == "spec" and err.startswith("exit 1"):
                need = "sc"
            elif st == "dashboard-match" and err.startswith("mismatch"):
                need = "dm"
            elif M("fix_on_stop"):
                need = "sc"
            if need is None:
                return stop(st, err, [err])
            if fixes >= 2:
                return stop(st, "round_cap", [err])
            if need == "sc":
                for d in design:
                    script("spec_check.py", ["--spec", SPEC_REL, "--design", d])
                brief = case["sc"]["out"] if not M("brief_from_gp") else '{"report_bytes": 812}'
            else:
                script("dashboard_match.py", ["--spec", SPEC_REL] + (
                    [] if M("no_max_age") or "max_age_hours" not in a else ["--max-age", str(a["max_age_hours"])]))
                brief = case["dm"]["out"]
            fixes += 1
            calls.append({"kind": "agent", "role": "fix", "model": "opus" if M("fix_model") else am, "brief": brief,
                          "reads": [SPEC_REL], "writes": ["docs/"] if M("fix_wide") else [SPEC_REL]})
            _apply_fix(case, repo, fixes)
            continue
        # statuses
        bad = None
        for n in STAGES:
            p = ph.get(n)
            if p is None or ("status" not in p and not p.get("skipped")):
                cells[n] = ("pass" if M("unknown_as_pass") else "unknown", "ledger row")
                bad = bad or (n, "status unknown")
            elif p.get("status") == "not_run" and not (dashboard_off and n == "dashboard-match"):
                bad = bad or (n, "not_run with dashboard on")
            elif p.get("status") == "not_run":
                cells[n] = ("n/a" if M("nrun_word") else "not run (no formula)", "probe")
            elif p.get("skipped") and M("skipped_as_pass"):
                cells[n] = ("pass", "ledger row")
        if M("not_run_is_pass"):
            bad = None if bad and bad[1].startswith("not_run") else bad
        if bad and not (M("unknown_as_pass") or M("not_run_is_pass")):
            return stop(bad[0], bad[1])
        if "build_page" in a:
            cells.setdefault("dashboard-lint", ("pass", "page"))
        # the report
        if not rep_p.exists():
            if M("missing_ok"):
                return answer(done=True)
            cells["spec-inspection"] = ("fail (report missing; driver: %s)" % ph["spec-inspection"].get("status", "unknown"), REPORT_REL)
            return stop("spec-inspection", "report_missing")
        try:
            last_report = rep_p.read_text(encoding="utf-8")
        except OSError:
            cells["spec-inspection"] = ("pass" if M("unreadable_pass") else "fail (report unreadable; driver: %s)" % ph["spec-inspection"].get("status", "unknown"), REPORT_REL)
            return stop("spec-inspection", "report_unreadable")
        verdict, items, nb, head = _items(last_report)
        if M("ledger_report"):
            calls.append({"kind": "read", "path": LEDGER_REL})
        if not head:
            cells["spec-inspection"] = ("fail (report has no Blocking heading; driver: %s)" % ph["spec-inspection"].get("status", "unknown"), REPORT_REL)
            return stop("spec-inspection", "report_no_blocking_heading")
        if M("verdict_line_decides"):
            blocked = verdict == "fail"
        elif M("no_findings_item"):
            blocked = bool(items) or verdict == "fail" or "no findings" in last_report.split("## Blocking")[1].split("##")[0]
        elif M("prose_ignored"):
            blocked = any(x.lstrip().startswith("-") for x in items) or verdict == "fail"
        else:
            blocked = bool(items) or verdict == "fail"
        cur = spec_p.read_text(encoding="utf-8")
        unhandled = [] if M("skip_nonblocking") else [f for f in nb if not (_handled(f, cur) and not M("rehandle"))]
        if blocked or unhandled:
            if blocked:
                cells["spec-inspection"] = (
                    "pass" if M("pass_over_item") else "fail (%d blocking%s)" % (len(items), "" if M("no_driver_named") else "; driver: %s" % ph["spec-inspection"].get("status", "unknown")),
                    REPORT_REL)
            cnt = (fb if blocked else fnb) if M("per_kind") else fixes
            if cnt >= (3 if M("cap3") else 2):
                return stop("spec-inspection", "round_cap", [x for x in (items + nb)] if not M("no_quote") else [])
            if blocked:
                brief = "\n".join(items) if (items and not M("whole_report_off")) else last_report
                if M("empty_list_items_only"):
                    brief = "\n".join(items)
                if items and M("brief_nothing"):
                    brief = ""
            else:
                brief = "\n".join(unhandled)
            fixes += 1
            fb, fnb = (fb + 1, fnb) if blocked else (fb, fnb + 1)
            calls.append({"kind": "agent", "role": "fix", "model": am, "brief": brief, "reads": [SPEC_REL],
                          "writes": [SPEC_REL]})
            _apply_fix(case, repo, fixes)
            if M("no_rerun"):
                return answer(done=True, findings=nb)
            continue
        if M("handoff_on_first") and False:
            pass
        return answer(done=True, findings=nb)


def _apply_fix(case, repo, n):
    fw = case["fix_writes"]
    txt = fw[min(n - 1, len(fw) - 1)] if fw else "\n<!-- fix %d -->\n" % n
    p = Path(repo) / SPEC_REL
    p.write_text(p.read_text(encoding="utf-8") + txt, encoding="utf-8")


def row_faults(rows, tmp, mut=None, tmut=None, real=False):
    """rows: [(row id, case | None, judge)]. A case row runs the skill (real or sample+mutant); a None row reads the text."""
    f = []
    for rid, case, fn in rows:
        d = Path(tmp) / rid
        d.mkdir(parents=True, exist_ok=True)
        if case is None:
            text = need_skill() if real else ("" if mut == "null" else SAMPLE_SKILL)
            if tmut:
                text = tmut(text)
            got = fn(text)
        else:
            try:
                got = fn(execute(case, d, mut=mut, real=real))
            except (KeyError, IndexError, TypeError, ValueError, AttributeError, OSError) as e:
                got = ["the run raised %s: %s" % (type(e).__name__, e)]
        f += ["%s: %s" % (rid, x) for x in got]
    return f


# ---------------------------------------------------------------- fixture records (the trail format)

def fixture_name(claim, lane):
    return "%s.%s.json" % (claim, lane)


def fixture_obj(claim, lane, why, cases, mutants):
    return {"claim": claim, "lane": lane, "doc": "docs/specs/specify-claims.md", "why": why,
            "cases": cases, "mutants": list(mutants)}


def write_fixtures(lane, table):
    """table: claim -> (why, {row: {setup, expected, bad}}, [mutants]); the --regen hook of each lane."""
    FIXDIR.mkdir(parents=True, exist_ok=True)
    for claim, (why, cases, muts) in table.items():
        (FIXDIR / fixture_name(claim, lane)).write_text(
            json.dumps(fixture_obj(claim, lane, why, cases, muts), indent=2, sort_keys=True) + "\n", encoding="utf-8")


def check_fixture(claim, lane, want_mutants):
    p = FIXDIR / fixture_name(claim, lane)
    assert p.is_file(), "no fixture file %s" % p.name
    o = json.loads(p.read_text(encoding="utf-8"))
    assert o["claim"] == claim and o["lane"] == lane and o["doc"] == "docs/specs/specify-claims.md"
    assert o["why"].strip() and o["cases"], "a fixture that loads no case reads red"
    assert sorted(o["mutants"]) == sorted(want_mutants), "stored mutant names differ from the lane table"
    for row, c in o["cases"].items():
        assert set(c) >= {"setup", "expected", "bad"}, row
        assert all(m in o["mutants"] for m in c["bad"]), "case %s names a mutant the file does not list" % row
    return o


def agnostic_hits(text, tmp):
    """Run the real agnostic checker on a folder that holds only `text`; returns (exit, hits). The deny list stays unprinted."""
    d = Path(tmp) / "brief"
    d.mkdir(parents=True, exist_ok=True)
    (d / "brief.md").write_text(text, encoding="utf-8")
    own = Path(tmp) / "own-deny.txt"
    own.write_text("acmecorp\nzorbotech\n", encoding="utf-8")
    worst, hits = 0, 0
    lists = [own]
    real = Path.home() / ".config" / "truth-loop" / "agnostic-deny.txt"
    if real.is_file():
        lists.append(real)
    for dl in lists:
        p = subprocess.run([sys.executable, "-I", str(HERE / "agnostic_check.py"), "--root", str(d), "--deny", str(dl)],
                           capture_output=True, text=True)
        try:
            h = len(json.loads(p.stdout).get("hits", []))
        except ValueError:
            h = 0
        worst, hits = max(worst, p.returncode), hits + h
    return worst, hits
