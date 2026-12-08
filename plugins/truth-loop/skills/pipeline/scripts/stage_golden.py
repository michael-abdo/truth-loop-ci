"""The golden of C-SSK-05 (claims doc G4): what the workflow route leaves for one input set, made once from the real
scripts, never by hand.

The workflow cannot run without a model, so the golden replays the workflow's own command order
(pipeline.workflow.js, the staging block) with the real `qa_check.py`, `gate_phase.py` and `qa_owner.py` over the
scratch world of qa_kit and the honest driver stand-in of qa_kit. It stores the file set under
`.truth/qa/acme/`, the bytes of the script-written `build.json`, the exits and first lines, and the facts the
replay model of stage_kit reads (check hashes, the ready list). It adds no rule; a re-run that differs from the
stored file reads red (test_stage_files.py).

Regen:  nice -n 19 python3 stage_golden.py --regen   (writes fixtures/golden-stage/workflow-route.json)
"""
import json
import os
import re
import shutil
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import qa_kit as K  # noqa: E402

PLUGIN = os.path.abspath(os.path.join(HERE, "..", "..", ".."))
GOLD = os.path.join(PLUGIN, "fixtures", "golden-stage", "workflow-route.json")
COMMIT = "abcdef1"


def norm_line(d, repo=None, scripts=None):
    """The one JSON line of a gate_phase call with its run-bound values named, not given (claims doc G12): the input hash (top and
    `resume`), the sha256 of results.json and evidence.json, the checker's seconds. A value of another kind at such a place stays
    as it came, so it differs from the golden. `repo` and `scripts` = the run's own two folders: only these turn into `<repo>` and
    `<scripts>` in the checker's argv (design:67); any other folder stays as it came."""
    d = json.loads(json.dumps(d))
    if not isinstance(d, dict):
        return d

    def hide(x, k):
        if isinstance(x, dict) and re.fullmatch(r"[0-9a-f]{64}", str(x.get(k))):
            x[k] = "<hash>"
    hide(d, "input_hash")
    hide(d.get("resume"), "input_hash")
    for x in d["inputs"] if isinstance(d.get("inputs"), list) else []:
        if isinstance(x, dict) and str(x.get("path")).endswith(("/staging/results.json", "/staging/evidence.json")):
            hide(x, "sha256")
    c = d.get("checker")
    if isinstance(c, dict):
        if isinstance(c.get("seconds"), (int, float)) and not isinstance(c["seconds"], bool):
            c["seconds"] = "<seconds>"
        av = c.get("argv")
        if isinstance(av, list):
            repos = {repo, os.path.realpath(repo)} if repo else set()
            checks = {os.path.join(x, "qa_check.py") for x in (scripts, os.path.realpath(scripts))} if scripts else set()
            c["argv"] = [x if not isinstance(x, str) else "<repo>" if i and av[i - 1] == "--repo" and x in repos
                         else "<scripts>/qa_check.py" if x in checks else x for i, x in enumerate(av)]
    return d


def first(r):
    return r.out.split("\n")[0] if isinstance(r.out, str) else r.out.decode().split("\n")[0]


def text(b):
    return b if isinstance(b, str) else b.decode("utf-8")


def norm_names(w):
    root = w.p(w.D)
    names = []
    for d, _dn, fn in os.walk(root):
        for f in fn:
            rel = os.path.relpath(os.path.join(d, f), root).replace(os.sep, "/")
            names.append(re.sub(r"^staging/run-\d+/", "staging/run-N/", rel))
    return sorted(names)


def build(base):
    w = K.make_world(base)
    out = {"slug": "acme", "url": K.STAGE_URL, "commit": COMMIT, "environment_page_build": K.BUILD_ID}
    r = w.qc("--slug", "acme", "--lint")
    out["lint"] = [r.rc, first(r)]
    K.write_br(w, "ok")
    r = w.qc("--slug", "acme", "--build", "--commit", COMMIT, "--adapters", w.adapters)
    out["build"] = [r.rc] + text(r.out).split("\n")[:2]
    out["build_json"] = text(w.read(w.BJ))
    bj = json.loads(out["build_json"])
    out["build_id"] = bj["build_id"]
    out["driver_version"] = bj["driver_version"]
    r = w.gp("--slug", "acme", "--stage", "staging", "--input", w.CF, "--input", w.BJ, "--input", w.RJ, "--input",
             w.EJ, "--resume-only")
    pj = json.loads(text(r.out).split("\n")[0])
    own = (w.repo, os.path.dirname(w._s("qa_check.py")))
    out["probe"] = [r.rc, norm_line(pj, *own)]
    K.fake_driver(w, "all-ran")
    g = w.GS()
    gj = json.loads(text(g.out).split("\n")[0])
    out["ring1_gate"] = [g.rc, norm_line(gj, *own)]
    r = w.qc("--slug", "acme", "--ring", "1")
    out["ring1"] = [r.rc, text(r.out).split("\n")[:3]]
    r = w.qc("--slug", "acme", "--verify-evidence")
    out["verify"] = [r.rc, first(r)]
    r = w.qo("--slug", "acme", "prepare")
    pre = text(r.out)
    out["prepare"] = {"exit": r.rc, "stdout": pre}
    m = re.search(r"^list_sha256 ([0-9a-f]{64})$", pre, re.M)
    out["list_sha256"] = m.group(1) if m else None
    blocks, cur = {}, None
    for ln in pre.split("\n"):
        if re.fullmatch(r"QA-ACME-\d+", ln):
            cur = ln
            blocks[cur] = []
        elif cur is not None:
            blocks[cur].append(ln)
    out["checks"] = {}
    for cid, lines in blocks.items():
        sha = [x.split(" ", 1)[1] for x in lines if x.startswith("check_sha256 ")][0]
        body = [x for x in lines if not x.startswith("check_sha256 ") and not x.startswith("list_sha256 ")]
        out["checks"][cid] = {"check_sha256": sha, "text": "\n".join(body).strip()}
    out["checks_file_sha256"] = K.fh(text(w.read(w.CF)))
    out["audit0"] = text(w.qo("--slug", "acme", "audit").out).split("\n")[0]
    r = w.qc("--slug", "acme", "--prune")
    out["prune"] = [r.rc, first(r)]
    out["names"] = norm_names(w)
    out["gate_rows"] = [[x.get("stage"), x.get("status")] for x in w.ledger_rows()]
    return out


def load():
    with open(GOLD, "rb") as f:
        return json.loads(f.read().decode("utf-8"))


def regen():
    base = tempfile.mkdtemp(prefix="stage-golden-", dir=os.environ.get("STAGE_TMP") or None)
    try:
        out = build(base)
    finally:
        shutil.rmtree(base, ignore_errors=True)
    os.makedirs(os.path.dirname(GOLD), exist_ok=True)
    with open(GOLD, "wb") as f:
        f.write((json.dumps(out, indent=1, sort_keys=True) + "\n").encode("utf-8"))
    return out


if __name__ == "__main__":
    if sys.argv[1:] == ["--regen"]:
        regen()
        print("wrote", GOLD)
    else:
        print(__doc__)
        sys.exit(2)
