"""Tests for infra_gate.py (IG), lane infra-script: claims C-INFRA-06 .. C-INFRA-12.

Doc: docs/specs/infra-codebase-claims.md (the plugin root's path). Every case lives in a known-bad fixture,
fixtures/known-bad/<id>.infra-script.json: its setup, its steps, the answer each run must give, and the answers
that must read red.

What a live test does (evidence E3, a fresh run): it builds REPO per claims 0.2 steps 1-4 (a temp git repo holding
.truth/pipeline.toml = CFG_A, ci/runner-a.yml, the stub adapter ci/adapter-a.py and src/widget.py, one commit), runs
the real `python3 -I infra_gate.py drive ...` from a fresh cwd with HOME, TMPDIR and PATH of its own and a 60 s limit,
and reads (E1) its one stdout line. The ledger bytes (E4: the jsonl, the db and the sorted .truth name list) are read
before and after; each new row is compared with an oracle computed here from the file bytes (R17: sha256 of each input,
never ledger.py's own hash). The only fakes sit at the boundary: the stub adapter (claims 0.3), and for some cases a
wrapper that runs the real gate_phase.py or pipeline_config.py, logs the call and may doctor the answer.

Red today: infra_gate.py does not exist beside this file, so every live test FAILs with "target missing" (never a
skip). INFRA_GATE_SCRIPT=<path> points the live tests at another file.

Green today, by design (they test the harness, so a later green means something):
  - a test-only sample of IG (SAMPLE_IG, the claims' reading, never shipped) passes every case, run beside frozen
    copies of gate_phase.py, pipeline_config.py and ledger.py from commit a142b02 with test-only patches for
    `--checker-name` and the runner `adapter` key;
  - each mutant named in a claim's B_f line, applied to the sample, reads red on the rows its fixture lists;
  - a null IG (prints nothing), perturbed oracles (null-oracle) and doctored answers read red;
  - every patch anchor occurs exactly once (an anchor that hits nothing raises: the null-target of a patch);
  - each fixture names exactly the mutants its claim's B_f line names.
"""

import collections
import functools
import hashlib
import json
import os
import re
import shutil
import stat
import subprocess
import sys

import pytest

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)

import test_gate_phase as base  # noqa: E402  the locked module: its helpers, never its tests by name
from test_gate_phase import plugin_ledger_untouched  # noqa: E402,F401  suite-wide guard: the plugin's ledger never changes

IG_REAL = os.environ.get("INFRA_GATE_SCRIPT") or os.path.join(HERE, "infra_gate.py")
PY = base.PY
TIMEOUT = base.TIMEOUT
DOC_REL = "docs/specs/infra-codebase-claims.md"
DOC = os.path.join(base.PLUGIN, DOC_REL)
LANE = "infra-script"
CLAIMS = ("C-INFRA-06", "C-INFRA-07", "C-INFRA-08", "C-INFRA-09", "C-INFRA-10", "C-INFRA-11", "C-INFRA-12")
KEYS_IG = frozenset(("ok", "exit", "phase", "mode", "slug", "stage", "gate", "tier", "runner", "kind", "proofs",
                     "row_id", "status", "skipped", "error"))
ENTRY_KEYS = frozenset(("proof", "verdict_before", "row_id", "status", "skipped"))
PRE_GP_TOKENS = frozenset(("usage", "no_config", "config_check_failed", "no_gate_mapping", "unknown_runner",
                           "bad_runner_name", "bad_proof_name", "bad_slug"))
LOOSE_TOKENS = frozenset(("driver_void", "driver_refused"))
NOVALUE_FLAGS = frozenset(("--force", "--inspection", "--resume-only"))
X0_REV = "a142b02"
X0 = {
    "gate_phase.py": (812, "a1f2f8f885492925ac56391cbb3a5fdd27287c29ebcebae610bda6a956360f42"),
    "pipeline_config.py": (634, "ed84a37e45616b5fdc9557c41e85f29cc6cbf42ac86ef211cf533e1b0c3791b6"),
    "ledger.py": (265, "99569646161704bbbafed61fea01ecea373dd11560e937ed6cdb0a2afb418c70"),
}
FILES_A = ("ci/adapter-a.py", "ci/runner-a.yml")
STAGE_A = "infra:runner-a"
PROOFS_A = ("red-canary", "kill-shard")
HEX64_FULL = re.compile(r"[0-9a-f]{64}")
INTERNAL_RE = re.compile(r"internal_error: [A-Za-z_][A-Za-z0-9_]*")
CFG_A = (
    'schema = "truth-pipeline-config/1"\n'
    "[project]\n"
    'slug = "acme"\n'
    'tiers = { A = ["core"], B = ["collection"], C = ["interfaces"] }\n'
    "[tests]\n"
    'command = "python3 -m pytest -q tests"\n'
    "[runners.local]\n"
    'kind = "local"\n'
    'data = "synthetic"\n'
    "proof = []\n"
    "[runners.runner-a]\n"
    'kind = "ci-hosted"\n'
    'data = "synthetic"\n'
    'workflow = "ci/runner-a.yml"\n'
    'adapter = "ci/adapter-a.py"\n'
    'proof = ["red-canary", "kill-shard"]\n'
    "[gates]\n"
    'codebase = { A = "runner-a", B = "runner-a", C = "local" }\n'
)


def TOK(e):
    """The text before the first `:`, trimmed (claims 0.1). Compared whole, never by a substring search."""
    return e.split(":", 1)[0].strip() if isinstance(e, str) else None


def patch_once(text, old, new):
    """One exact replacement. An anchor that hits nothing (or hits twice) raises: a patch can never be a no-op."""
    n = text.count(old)
    if n != 1:
        raise AssertionError(f"mutation anchor missing or repeated ({n} times): {old[:70]!r}")
    return text.replace(old, new)


def apply_patches(text, patches):
    for old, new in patches:
        text = patch_once(text, old, new)
    return text


def load_fixtures():
    out, errors = {}, {}
    for cid in CLAIMS:
        try:
            fx = base.fixture(f"{cid}.{LANE}")
        except (OSError, ValueError) as e:
            errors[cid] = f"{type(e).__name__}: {e}"
            continue
        if not isinstance(fx, dict) or not isinstance(fx.get("cases"), dict) or not fx["cases"]:
            errors[cid] = "the fixture holds no cases object"
            continue
        out[cid] = fx
    return out, errors


FIXTURES, FIXTURE_ERRORS = load_fixtures()


def need_fixture(cid):
    if cid not in FIXTURES:
        pytest.fail(f"{cid}: known-bad fixture {cid}.{LANE}.json unreadable ({FIXTURE_ERRORS.get(cid)}): FAIL, never skip")
    return FIXTURES[cid]


def case_params(cid):
    fx = FIXTURES.get(cid)
    if fx is None:
        return [pytest.param("fixture-missing", id="fixture-missing")]
    return [pytest.param(k, id=k) for k in fx["cases"]]


def mutant_params(cid):
    fx = FIXTURES.get(cid)
    if fx is None or not isinstance(fx.get("mutants"), dict):
        return [pytest.param("fixture-missing", "fixture-missing", [], id="fixture-missing")]
    out = []
    for bf_name, variants in fx["mutants"].items():
        for v in variants:
            out.append(pytest.param(bf_name, v["name"], v["rows"], id=v["name"]))
    for name, s in (fx.get("samples") or {}).items():
        out.append(pytest.param("sample", name, s["rows"], id="sample-" + name))
    return out


@functools.lru_cache(maxsize=None)
def x0_text(name):
    """The frozen helper at X0_REV, read by git; a failed read or a digest mismatch reads red."""
    env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
    env["GIT_CONFIG_NOSYSTEM"] = "1"
    p = subprocess.run(["git", "-C", base.PLUGIN, "show", f"{X0_REV}:plugins/truth-loop/skills/pipeline/scripts/{name}"],
                       capture_output=True, env=env, timeout=TIMEOUT)
    assert p.returncode == 0, f"git show {X0_REV}:{name} failed: {p.stderr.decode('utf-8', 'replace')[-300:]}"
    lines, digest = X0[name]
    got = p.stdout.count(b"\n")
    assert got == lines, f"{name} at {X0_REV}: {got} lines, want {lines}"
    assert hashlib.sha256(p.stdout).hexdigest() == digest, f"{name} at {X0_REV}: digest differs from the frozen one"
    return p.stdout.decode("utf-8")


def doc_bf(cid):
    """(file named on the B_f line, [mutant names]) read from the claims doc at run time."""
    with open(DOC, encoding="utf-8") as f:
        lines = f.read().split("\n")
    starts = [i for i, line in enumerate(lines) if line.startswith(f"#### {cid} · ")]
    assert len(starts) == 1, f"{cid}: {len(starts)} section headers in the doc, want 1"
    end = len(lines)
    for j in range(starts[0] + 1, len(lines)):
        if lines[j].startswith("#### ") or lines[j].startswith("### "):
            end = j
            break
    bf = [line for line in lines[starts[0]:end] if line.startswith("**B_f.**")]
    assert len(bf) == 1, f"{cid}: {len(bf)} B_f lines in its section, want 1"
    fname = re.search(r"`([^`]+\.infra-script\.json)`", bf[0])
    names = re.search(r"mutants?: (.*)$", bf[0])
    assert fname and names, f"{cid}: the B_f line names no file or no mutants: {bf[0]!r}"
    text = names.group(1)
    text = text[:-1] if text.endswith(".") else text
    return fname.group(1), text.split("; ")


# ---- the test-only sample of IG: the claims' reading, run only to prove the harness can say yes and no ----------
SAMPLE_IG = r'''# Test-only sample of infra_gate.py: the claims' reading, never shipped.
import json
import os
import re
import shlex
import subprocess
import sys
import tomllib

sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__))
PC = os.path.join(HERE, "pipeline_config.py")
GP = os.path.join(HERE, "gate_phase.py")
KEYS = ("ok", "exit", "phase", "mode", "slug", "stage", "gate", "tier", "runner", "kind", "proofs", "row_id",
        "status", "skipped", "error")
NAME_RE = re.compile(r"[a-z0-9][a-z0-9._-]*")
SLUG_RE = re.compile(r"[A-Za-z0-9][A-Za-z0-9._-]*")
HEX64 = re.compile(r"[0-9a-f]{64}")
P4 = {"PROOF_MISSING", "PROOF_FAILED", "PROOF_STALE", "PROOF_OPEN_FINDING"}
TIERS = ("A", "B", "C")
VALUE_FLAGS = ("--repo", "--tier", "--config", "--gate", "--timeout")


class Stop(Exception):
    def __init__(self, code, error, proofs=None):
        super().__init__(error)
        self.code, self.error, self.proofs = code, error, proofs


def usage(detail):
    raise Stop(2, "usage: " + detail)


def clean_env():
    return {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}


def parse(argv):
    if not argv or argv[0] != "drive":
        usage("the only subcommand is drive")
    a = {"repo": None, "tier": None, "config": None, "gate": None, "timeout": None, "resume_only": False}
    seen = set()
    i = 1
    while i < len(argv):
        flag = argv[i]
        if flag in seen:
            usage(flag + " given more than once")
        seen.add(flag)
        if flag == "--resume-only":
            a["resume_only"] = True
            i += 1
            continue
        if flag not in VALUE_FLAGS:
            usage("unknown argument " + repr(flag))
        if i + 1 >= len(argv):
            usage(flag + " needs a value")
        a[flag[2:]] = argv[i + 1]
        i += 2
    if a["repo"] is None or a["tier"] is None:
        usage("--repo and --tier are required")
    if not os.path.isdir(a["repo"]):
        usage("--repo must name an existing folder")
    if a["tier"] not in TIERS:  # tier-check
        usage("--tier must be A, B or C")
    c = ".truth/pipeline.toml" if a["config"] is None else a["config"]
    if not c.strip() or c.startswith("/") or "\r" in c or "\n" in c or ".." in c.split("/"):  # config-check
        usage("--config must be a repo-relative path")
    a["config"] = c
    g = "codebase" if a["gate"] is None else a["gate"]
    if not SLUG_RE.fullmatch(g):
        usage("--gate must match SLUG_RE")
    a["gate"] = g
    t = a["timeout"]
    if t is not None and not (re.fullmatch(r"[0-9]+", t) and int(t) >= 1):
        usage("--timeout must be a whole number of seconds, 1 or more")
    return a


def read_bytes(path):
    try:
        with open(path, "rb") as f:
            return f.read()
    except OSError:
        return None


def check_config_file(ctx):
    if not os.path.isfile(ctx["cfg_path"]):
        raise Stop(2, "no_config: no file at " + ctx["a"]["config"])


def read_config(ctx):
    ctx["before"] = read_bytes(ctx["cfg_path"])
    ctx["pc"] = subprocess.run([sys.executable, "-I", PC, "--repo", ctx["repo"], "--config", ctx["cfg_path"]],
                               capture_output=True, env=clean_env())
    ctx["after"] = read_bytes(ctx["cfg_path"])


def check_bytes(ctx):
    if ctx["before"] != ctx["after"]:
        raise Stop(2, "config_check_failed: config changed during the read")


def check_report(ctx):
    p = ctx["pc"]
    text = p.stdout.decode("utf-8", "replace").strip()
    try:
        rep, end = json.JSONDecoder().raw_decode(text)
    except ValueError:
        raise Stop(2, "config_check_failed: the config check printed no JSON object")
    if not isinstance(rep, dict) or text[end:].strip():
        raise Stop(2, "config_check_failed: the config check printed not exactly one JSON object")
    ex = rep.get("exit")
    if type(ex) is not int or ex not in (0, 1, 2) or ex != p.returncode:
        raise Stop(2, "config_check_failed: the config check exit does not match its report")
    ctx["zero"] = False
    if ex == 2:
        reason = rep.get("reason") if isinstance(rep.get("reason"), str) else ""
        if reason.startswith("zero gates: "):
            ctx["zero"] = True
        elif not reason.startswith("no ledger: "):
            raise Stop(2, "config_check_failed: " + reason)
    try:
        ctx["cfg"] = tomllib.loads(ctx["before"].decode("utf-8"))
    except (ValueError, AttributeError):
        raise Stop(2, "config_check_failed: the config does not parse")
    ctx["report"] = rep


def mapped_runner(ctx):
    gates = ctx["report"].get("gates")
    m = gates.get(ctx["a"]["gate"]) if isinstance(gates, dict) else None
    m = m.get(ctx["a"]["tier"]) if isinstance(m, dict) else None
    return m.get("runner") if isinstance(m, dict) else None


def check_gate(ctx):
    r = mapped_runner(ctx)
    if ctx["zero"] or r is None:
        raise Stop(2, "no_gate_mapping: " + ctx["a"]["gate"] + "." + ctx["a"]["tier"])
    ctx["ans"]["runner"] = r
    ctx["ans"]["stage"] = "infra:" + r if isinstance(r, str) else None


def check_runner(ctx):
    r = mapped_runner(ctx)
    runners = ctx["cfg"].get("runners")
    tbl = runners.get(r) if isinstance(runners, dict) and isinstance(r, str) else None
    if not isinstance(tbl, dict):
        raise Stop(2, "unknown_runner: " + str(r))
    ctx["tbl"] = tbl
    ctx["ans"]["kind"] = tbl.get("kind")


def check_name(ctx):
    r = mapped_runner(ctx)
    if not (isinstance(r, str) and NAME_RE.fullmatch(r)):
        raise Stop(2, "bad_runner_name: " + repr(r))


def check_proofs(ctx):
    proof = ctx["tbl"].get("proof")
    for p in proof if isinstance(proof, list) else []:
        if not (isinstance(p, str) and NAME_RE.fullmatch(p)):
            raise Stop(2, "bad_proof_name: " + repr(p))


def check_slug(ctx):
    project = ctx["cfg"].get("project")
    slug = project.get("slug") if isinstance(project, dict) else None
    if not (isinstance(slug, str) and SLUG_RE.fullmatch(slug)):
        raise Stop(2, "bad_slug: " + repr(slug))
    ctx["slug"] = slug
    ctx["ans"]["slug"] = slug


def drive(argv, ans):
    a = parse(argv)
    ans["mode"] = "resume-only" if a["resume_only"] else "checker"
    ans["gate"], ans["tier"] = a["gate"], a["tier"]
    repo = os.path.abspath(a["repo"])
    ctx = {"a": a, "repo": repo, "cfg_path": os.path.join(repo, a["config"]), "ans": ans}
    check_config_file(ctx)
    read_config(ctx)
    check_bytes(ctx)
    check_report(ctx)
    check_gate(ctx)
    check_runner(ctx)
    check_name(ctx)
    check_proofs(ctx)
    check_slug(ctx)
    return run_proofs(ctx)


def verdict(rinfo, p):
    proofs = rinfo.get("proofs") if isinstance(rinfo.get("proofs"), dict) else {}
    st = proofs.get(p)
    v = st.get("verdict") if isinstance(st, dict) else None
    return v if isinstance(v, str) else "unknown"


def gp_answer(g):
    text = g.stdout.decode("utf-8", "replace").strip()
    try:
        obj, end = json.JSONDecoder().raw_decode(text)
    except ValueError:
        return None
    return obj if isinstance(obj, dict) and not text[end:].strip() else None


def read_row(repo, row_id):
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


def run_proofs(ctx):
    a, ans, tbl, rep = ctx["a"], ctx["ans"], ctx["tbl"], ctx["report"]
    r = mapped_runner(ctx)
    kind = tbl.get("kind")
    found = rep["gates"][a["gate"]][a["tier"]].get("findings")
    drop = P4 | ({"ADVISORY_RUNNER"} if kind == "local" else set())  # f-prime
    fprime = sorted({c for c in found if c not in drop})
    runners = rep.get("runners") if isinstance(rep.get("runners"), dict) else {}
    rinfo = runners.get(r) if isinstance(runners.get(r), dict) else {}
    names = list(dict.fromkeys(tbl.get("proof"))) if isinstance(tbl.get("proof"), list) else []  # dedupe
    ent = [{"proof": p, "verdict_before": verdict(rinfo, p), "row_id": None, "status": None,
            "skipped": verdict(rinfo, p) == "pass"} for p in names]
    if kind == "local":
        if fprime:
            raise Stop(1, fprime[0] + ": " + ", ".join(fprime), ent)
        return answer(ans, 0, None, [])  # local-ok
    if fprime:  # f-prime-stop
        raise Stop(1, fprime[0] + ": " + ", ".join(fprime), ent)
    if "adapter" not in tbl:  # adapter-missing
        raise Stop(1, "ADAPTER_MISSING: " + r, ent)
    ch, files = rinfo.get("current_hash"), rinfo.get("files")
    if not (isinstance(ch, str) and HEX64.fullmatch(ch)) or not (isinstance(files, list) and files):
        raise Stop(2, "config_check_failed: no current hash for " + r)
    if a["resume_only"]:  # resume-only
        return answer(ans, 0, None, ent)
    adapter = os.path.join(ctx["repo"], tbl["adapter"])  # adapter-path
    failed = None
    for e in ent:
        p = e["proof"]
        if e["verdict_before"] == "pass":  # resume-per-proof
            continue
        argv = [sys.executable, "-I", GP, "--repo", ctx["repo"], "--slug", ctx["slug"], "--stage", "infra:" + r,
                "--force", "--checker-name", p]
        for f in files:
            argv += ["--input", f]
        if a["timeout"] is not None:
            argv += ["--timeout", a["timeout"]]
        argv += ["--", adapter, "canary", p]  # tail
        g = subprocess.run(argv, cwd=ctx["repo"], capture_output=True, env=clean_env())  # spawn
        ga = gp_answer(g)
        if g.returncode == 2 and isinstance(ga, dict) and isinstance(ga.get("error"), str):
            raise Stop(2, "driver_refused: " + p + ": " + ga["error"], ent)
        if ga is None or g.returncode not in (0, 1) or type(ga.get("row_id")) is not int:
            raise Stop(2, "driver_void: " + p, ent)
        rec = read_row(ctx["repo"], ga["row_id"])  # read-back
        chk = ga.get("checker") if isinstance(ga.get("checker"), dict) else {}
        if (rec is None or rec.get("slug") != ga.get("slug") or rec.get("stage") != ga.get("stage")
                or rec.get("checker") != chk.get("name") or rec.get("status") != ga.get("status")):
            raise Stop(2, "driver_void: " + p, ent)
        e["row_id"], e["status"], e["skipped"] = ga["row_id"], ga.get("status"), False
        if ga.get("input_hash") != ch or rec.get("input_hash") != ch:  # hash-check
            raise Stop(1, "HASH_MISMATCH: " + p, ent)
        if ga.get("status") != "pass":  # fail-stop
            raise Stop(1, "PROOF_FAILED: " + p, ent)
    return answer(ans, 0, None, ent)  # end-of-loop


def answer(ans, code, error, proofs):
    out = dict(ans)
    out["exit"], out["ok"], out["error"] = code, code == 0, error
    out["proofs"] = proofs
    ran = [e for e in (proofs or []) if e["row_id"] is not None]
    top = ran[-1] if ran else None
    if error and error.split(":", 1)[0] in ("driver_void", "driver_refused"):  # top-pair
        top = [e for e in proofs if e["proof"] == error.split(": ")[1]][0]
    out["row_id"] = top["row_id"] if top else None
    out["status"] = top["status"] if top else None
    out["skipped"] = code == 0 and bool(proofs) and all(e["skipped"] for e in proofs)  # skipped-rule
    return out


def emit(out):
    sys.stdout.write(json.dumps(out) + "\n")  # emit
    sys.stdout.flush()
    sys.exit(out["exit"])  # emit-exit


def main(argv):
    ans = {k: None for k in KEYS}
    ans.update({"ok": False, "exit": 2, "phase": "drive", "skipped": False})
    try:
        out = drive(argv, ans)
    except Stop as s:
        out = answer(ans, s.code, s.error, s.proofs)
    except Exception as e:  # internal-error
        out = answer(ans, 2, "internal_error: " + type(e).__name__, None)
    emit(out)


if __name__ == "__main__":
    main(sys.argv[1:])
'''

# ---- test-only patches of the frozen helpers: the flag and the key the build adds (claims 1.1, 1.2) ----------------
SAMPLE_GP_PATCHES = (
    ('    p.add_argument("--expect-input-stamp", dest="expect_stamp", type=hex_digest, action=Once)\n',
     '    p.add_argument("--expect-input-stamp", dest="expect_stamp", type=hex_digest, action=Once)\n'
     '    p.add_argument("--checker-name", dest="checker_name", action=Once)\n'),
    ("    a.pin_inputs = a.pin_inputs or []\n    return a, tail\n",
     "    a.pin_inputs = a.pin_inputs or []\n"
     "    if a.checker_name is not None:\n"
     "        if a.mode != \"checker\":\n"
     "            refuse(\"--checker-name belongs to a checker run\")\n"
     "        if not re.fullmatch(r\"infra:[a-z0-9][a-z0-9._-]*\", a.stage):\n"
     "            refuse(f\"--checker-name needs an infra stage: {a.stage}\")\n"
     "        if not re.fullmatch(r\"[a-z0-9][a-z0-9._-]*\", a.checker_name):\n"
     "            refuse(f\"bad --checker-name: {a.checker_name!r}\")\n"
     "    return a, tail\n"),
    ("        name = checker_name(tail)\n",
     "        name = a.checker_name if a.checker_name is not None else checker_name(tail)\n"),
)
SAMPLE_PC_PATCHES = (
    ('PATH_KEYS = ("workflow", "shards", "merge", "infra", "result_schema")\n',
     'PATH_KEYS = ("workflow", "shards", "merge", "infra", "result_schema", "adapter")\n'),
    ("    allowed = KIND_KEYS[kind] if kind_ok else UNION_KEYS\n",
     '    allowed = (KIND_KEYS[kind] if kind_ok else UNION_KEYS) + ("adapter",)\n'),
    ("        keys = keys[:3]\n",
     '        keys = keys[:3]\n    keys = keys + ["adapter"]\n'),
)

# ---- the B_f mutants, by variant name: each one a set of exact patches on SAMPLE_IG ------------------------------
_TIER_CHECK = '    if a["tier"] not in TIERS:  # tier-check\n        usage("--tier must be A, B or C")\n'
_NO_CONFIG = '        raise Stop(2, "no_config: no file at " + ctx["a"]["config"])\n'
_FAIL_STOP = '            raise Stop(1, "PROOF_FAILED: " + p, ent)\n'
_END = '    return answer(ans, 0, None, ent)  # end-of-loop\n'
_FSTOP = ('    if fprime:  # f-prime-stop\n        raise Stop(1, fprime[0] + ": " + ", ".join(fprime), ent)\n')
_AMISS = ('    if "adapter" not in tbl:  # adapter-missing\n        raise Stop(1, "ADAPTER_MISSING: " + r, ent)\n')
_GUARD = ('    ch, files = rinfo.get("current_hash"), rinfo.get("files")\n'
          '    if not (isinstance(ch, str) and HEX64.fullmatch(ch)) or not (isinstance(files, list) and files):\n'
          '        raise Stop(2, "config_check_failed: no current hash for " + r)\n')
MUTANTS = {
    # C-INFRA-06 · the token order swapped
    "tier-after-config": ((_TIER_CHECK, ""), (_NO_CONFIG, _NO_CONFIG + '    if ctx["a"]["tier"] not in TIERS:\n'
                                                           '        usage("--tier must be A, B or C")\n')),
    "config-file-after-report": (("    check_config_file(ctx)\n", ""),
                                 ("    check_report(ctx)\n", "    check_report(ctx)\n    check_config_file(ctx)\n")),
    "runner-before-gate": (("    check_gate(ctx)\n    check_runner(ctx)\n", "    check_runner(ctx)\n    check_gate(ctx)\n"),),
    "name-before-runner": (("    check_runner(ctx)\n    check_name(ctx)\n", "    check_name(ctx)\n    check_runner(ctx)\n"),),
    "proofs-before-name": (("    check_name(ctx)\n    check_proofs(ctx)\n", "    check_proofs(ctx)\n    check_name(ctx)\n"),),
    "slug-before-name": (("    check_name(ctx)\n    check_proofs(ctx)\n    check_slug(ctx)\n",
                          "    check_slug(ctx)\n    check_name(ctx)\n    check_proofs(ctx)\n"),),
    "slug-before-proofs": (("    check_proofs(ctx)\n    check_slug(ctx)\n", "    check_slug(ctx)\n    check_proofs(ctx)\n"),),
    "bytes-after-gate": (("    check_bytes(ctx)\n    check_report(ctx)\n    check_gate(ctx)\n",
                          "    check_report(ctx)\n    check_gate(ctx)\n    check_bytes(ctx)\n"),),
    "zero-gates-dropped": (('        if reason.startswith("zero gates: "):\n            ctx["zero"] = True\n'
                            '        elif not reason.startswith("no ledger: "):\n',
                            '        if not reason.startswith("no ledger: "):\n'),),
    # C-INFRA-06 · the slug read from `--slug`
    "slug-flag": (('VALUE_FLAGS = ("--repo", "--tier", "--config", "--gate", "--timeout")\n',
                   'VALUE_FLAGS = ("--repo", "--tier", "--config", "--gate", "--timeout", "--slug")\n'),
                  ('"resume_only": False}\n', '"resume_only": False, "slug": None}\n'),
                  ('    slug = project.get("slug") if isinstance(project, dict) else None\n',
                   '    slug = project.get("slug") if isinstance(project, dict) else None\n'
                   '    slug = ctx["a"]["slug"] or slug\n')),
    # C-INFRA-06 · `--config` with `..` accepted
    "dotdot-config": ((' or ".." in c.split("/"):  # config-check', ':  # config-check'),),
    # C-INFRA-06 · a folder read as a config file
    "config-exists": (('    if not os.path.isfile(ctx["cfg_path"]):\n', '    if not os.path.exists(ctx["cfg_path"]):\n'),),
    # C-INFRA-06 · `--timeout` read with isdigit (a Unicode digit passes) or with a `$` anchor (a trailing newline passes)
    "timeout-isdigit": (('re.fullmatch(r"[0-9]+", t)', "t.isdigit()"),),
    "timeout-dollar": (('re.fullmatch(r"[0-9]+", t)', 're.match(r"[0-9]+$", t)'),),
    # C-INFRA-06 · a runner name matched at its start only, or with a `$` anchor; PC run with the GIT_* vars kept
    "runner-match": (("(isinstance(r, str) and NAME_RE.fullmatch(r))", "(isinstance(r, str) and NAME_RE.match(r))"),),
    "runner-dollar": (("(isinstance(r, str) and NAME_RE.fullmatch(r))",
                       '(isinstance(r, str) and re.match(NAME_RE.pattern + "$", r))'),),
    "pc-env-kept": (('capture_output=True, env=clean_env())\n    ctx["after"]', 'capture_output=True)\n    ctx["after"]'),),
    # C-INFRA-07
    "local-calls-adapter": (('        return answer(ans, 0, None, [])  # local-ok\n',
                             '        subprocess.run([os.path.join(ctx["repo"], "ci", "adapter-a.py"), "canary", "local"],'
                             ' cwd=ctx["repo"], capture_output=True)\n'
                             '        return answer(ans, 0, None, [])  # local-ok\n'),),
    "p4-kept": (("    drop = P4 | (", "    drop = set() | ("),),
    "adapter-before-fprime": ((_FSTOP + _AMISS, _AMISS + _FSTOP),),
    # C-INFRA-07 · a repeated proof name listed twice (PC stops on it; the entries list each name once)
    "no-dedupe": (('list(dict.fromkeys(tbl.get("proof"))) if isinstance', 'list(tbl.get("proof")) if isinstance'),),
    # C-INFRA-07 · the hash guard checked before ADAPTER_MISSING
    "guard-before-adapter": ((_AMISS + _GUARD, _GUARD + _AMISS),),
    # C-INFRA-07 · the hash guard matched at its start only, or with a `$` anchor
    "guard-prefix": (("HEX64.fullmatch(ch)", "HEX64.match(ch)"),),
    "guard-dollar": (("HEX64.fullmatch(ch)", 're.match(HEX64.pattern + "$", ch)'),),
    # C-INFRA-07 · ADVISORY_RUNNER dropped for a hosted runner as well (PC emits it for a local runner only)
    "advisory-always-dropped": (('({"ADVISORY_RUNNER"} if kind == "local" else set())  # f-prime',
                                 '{"ADVISORY_RUNNER"}  # f-prime'),),
    # C-INFRA-08
    "stage-resume": (('        if e["verdict_before"] == "pass":  # resume-per-proof\n',
                      '        if max(((s.get("gate_id") or 0, s.get("status")) for s in rinfo.get("proofs", {}).values()),'
                      ' default=(0, None))[1] == "pass":  # resume-per-proof\n'),),
    "sorted-order": (('list(dict.fromkeys(tbl.get("proof")))', 'sorted(dict.fromkeys(tbl.get("proof")))'),),
    "no-fail-stop": ((_FAIL_STOP, "            failed = failed or p\n            continue\n"),
                     (_END, '    if failed:\n        raise Stop(1, "PROOF_FAILED: " + failed, ent)\n' + _END)),
    # C-INFRA-09
    "hash-answer-only": (('        if ga.get("input_hash") != ch or rec.get("input_hash") != ch:  # hash-check\n',
                          '        if ga.get("input_hash") != ch:  # hash-check\n'),),
    "hash-row-only": (('        if ga.get("input_hash") != ch or rec.get("input_hash") != ch:  # hash-check\n',
                       '        if rec.get("input_hash") != ch:  # hash-check\n'),),
    "fail-before-hash": (('        if ga.get("input_hash") != ch or rec.get("input_hash") != ch:  # hash-check\n'
                          '            raise Stop(1, "HASH_MISMATCH: " + p, ent)\n'
                          '        if ga.get("status") != "pass":  # fail-stop\n'
                          '            raise Stop(1, "PROOF_FAILED: " + p, ent)\n',
                          '        if ga.get("status") != "pass":  # fail-stop\n'
                          '            raise Stop(1, "PROOF_FAILED: " + p, ent)\n'
                          '        if ga.get("input_hash") != ch or rec.get("input_hash") != ch:  # hash-check\n'
                          '            raise Stop(1, "HASH_MISMATCH: " + p, ent)\n'),),
    # C-INFRA-09 · the read-back takes any record with the row id (an item record can hold the same id)
    "read-op-unchecked": (('rec.get("op") == "gate" and rec.get("id") == row_id', 'rec.get("id") == row_id'),),
    "no-read-back": (('        rec = read_row(ctx["repo"], ga["row_id"])  # read-back\n',
                      '        rec = {"slug": ga.get("slug"), "stage": ga.get("stage"), "checker": (ga.get("checker") or {})'
                      '.get("name"), "status": ga.get("status"), "input_hash": ga.get("input_hash")}  # read-back\n'),),
    "feature-slug": (('"--slug", ctx["slug"],', '"--slug", "widget",'),),
    # C-INFRA-10
    "shell-true": (('        g = subprocess.run(argv, cwd=ctx["repo"], capture_output=True, env=clean_env())  # spawn\n',
                    '        g = subprocess.run(shlex.join(argv), shell=True, cwd=ctx["repo"], capture_output=True,'
                    ' env=clean_env())  # spawn\n'),),
    "relative-adapter": (('    adapter = os.path.join(ctx["repo"], tbl["adapter"])  # adapter-path\n',
                          '    adapter = tbl["adapter"]  # adapter-path\n'),),
    "tail-no-proof": (('        argv += ["--", adapter, "canary", p]  # tail\n', '        argv += ["--", adapter, "canary"]  # tail\n'),),
    # C-INFRA-10 · a GP answer with trailing text read as valid
    "gp-trailing-text": (("    return obj if isinstance(obj, dict) and not text[end:].strip() else None\n",
                          "    return obj if isinstance(obj, dict) else None\n"),),
    # C-INFRA-10 · a GP usage refusal (exit 2, nothing on stdout) read as a refusal that quotes GP's stderr
    "refused-no-answer": (('        if g.returncode == 2 and isinstance(ga, dict) and isinstance(ga.get("error"), str):\n'
                           '            raise Stop(2, "driver_refused: " + p + ": " + ga["error"], ent)\n',
                           '        if g.returncode == 2:\n'
                           '            raise Stop(2, "driver_refused: " + p + ": " + str((ga or {}).get("error") or '
                           'g.stderr.decode("utf-8", "replace").strip().splitlines()[-1]), ent)\n'),),
    # C-INFRA-10 · an empty GP answer crashes the reader (an IndexError on the first character)
    "gp-empty-crash": (('    text = g.stdout.decode("utf-8", "replace").strip()\n    try:\n',
                        '    text = g.stdout.decode("utf-8", "replace").strip()\n    text[0]\n    try:\n'),),
    # C-INFRA-11
    "flag-ignored": (('    if a["resume_only"]:  # resume-only\n', '    if False:  # resume-only\n'),),
    "ro-stage-flag": (('    if a["resume_only"]:  # resume-only\n        return answer(ans, 0, None, ent)\n',
                       '    if a["resume_only"]:  # resume-only\n'
                       '        return answer(ans, 0, None, [dict(e, skipped=ent[0]["skipped"]) for e in ent])\n'),),
    "ro-stray-write": (('    if a["resume_only"]:  # resume-only\n        return answer(ans, 0, None, ent)\n',
                        '    if a["resume_only"]:  # resume-only\n'
                        '        with open(os.path.join(ctx["repo"], "resume-state.txt"), "w") as f:\n'
                        '            f.write("probe")\n'
                        '        return answer(ans, 0, None, ent)\n'),),
    "ro-failed-skips": (('"skipped": verdict(rinfo, p) == "pass"} for p in names]',
                         '"skipped": verdict(rinfo, p) in ("pass", "failed")} for p in names]'),),
    # C-INFRA-12
    "skipped-on-empty": (('    out["skipped"] = code == 0 and bool(proofs) and all(e["skipped"] for e in proofs)  # skipped-rule\n',
                          '    out["skipped"] = code == 0 and all(e["skipped"] for e in (proofs or []))  # skipped-rule\n'),),
    # C-INFRA-12 · on a driver stop the top-level pair taken from the last row-writing proof, not the stopping entry
    "top-pair-last-row": (('    if error and error.split(":", 1)[0] in ("driver_void", "driver_refused"):  # top-pair\n'
                           '        top = [e for e in proofs if e["proof"] == error.split(": ")[1]][0]\n', ""),),
    "ok-on-exit-1": (('    out["exit"], out["ok"], out["error"] = code, code == 0, error\n',
                      '    out["exit"], out["ok"], out["error"] = code, code in (0, 1), error\n'),),
}
# C-INFRA-12: test-only samples of other lies the answer could tell; each must read red on its rows
SAMPLES = {
    "extra-key": (("sys.stdout.write(json.dumps(out) + ", "sys.stdout.write(json.dumps(dict(out, extra=1)) + "),),
    "printed-twice": (("    sys.stdout.flush()\n", "    sys.stdout.write(json.dumps(out) + chr(10))\n    sys.stdout.flush()\n"),),
    "exit-0-on-1": (('    sys.exit(out["exit"])  # emit-exit\n', '    sys.exit(0 if out["exit"] == 1 else out["exit"])  # emit-exit\n'),),
    "traceback-text": (("def emit(out):\n", 'def emit(out):\n    if out["exit"]:\n'
                                           '        out["error"] = out["error"] + " Traceback (most recent call last)"\n'),),
    "error-on-exit-0": (("sys.stdout.write(json.dumps(out) + ",
                         'sys.stdout.write(json.dumps(dict(out, error=out["error"] or "none")) + '),),
    "no-catch": (('    except Exception as e:  # internal-error\n'
                  '        out = answer(ans, 2, "internal_error: " + type(e).__name__, None)\n', ""),),
    # a PC that prints no JSON object reads as IG's own crash (internal_error) instead of config_check_failed
    "pc-crash-internal": (('        raise Stop(2, "config_check_failed: the config check printed no JSON object")\n',
                           "        raise\n"),),
}


# ---- boundary fakes, written into each case's temp folder at run time (claims 0.3) ----------------------------
# The stub adapter: one JSON line per call to OUT/adapter.log, then the behavior its mode names. Its shebang and
# folders are filled in at run time; no path of this machine lives in this file.
STUB = r'''#!@PY@
import json, os, sys, time
OUT = @OUT@
MODE = @MODE@
with open(os.path.join(OUT, "spawned"), "a", encoding="utf-8") as f:
    f.write("1\n")
rec = {"argv": sys.argv, "cwd": os.getcwd(), "ids": os.environ.get("TRUTH_RUN_IDS"),
       "git_env": {k: v for k, v in os.environ.items() if k.startswith("GIT_")}}
with open(os.path.join(OUT, "adapter.log"), "a", encoding="utf-8") as f:
    f.write(json.dumps(rec) + "\n")
if "SHLVL" in os.environ or "_" in os.environ or "PWD" in os.environ:
    with open(os.path.join(OUT, "shell.log"), "a", encoding="utf-8") as f:
        f.write(json.dumps(sorted(os.environ)) + "\n")
proof = sys.argv[2] if len(sys.argv) > 2 else ""
if MODE == "hang":
    time.sleep(30)
if MODE == "silent":
    sys.exit(0)
if MODE == "no-red" and proof == "red-canary":
    print("canary red-canary: runner said no")
    sys.exit(1)
if MODE == "edit-during" and proof == "red-canary":
    with open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "runner-a.yml"), "a", encoding="utf-8") as f:
        f.write("\n")
    sys.exit(0)
if MODE == "edit-during-no-red" and proof == "red-canary":
    with open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "runner-a.yml"), "a", encoding="utf-8") as f:
        f.write("\n")
    print("canary red-canary: runner said no")
    sys.exit(1)
print("canary " + proof + ": ok")
sys.exit(0)
'''

# A decoy sits wherever a wrong lookup would land (the cwd, PATH, an env override): running or importing it leaves a
# marker, so a helper found by the cwd, PATH or env instead of IG's own folder reads red (claims 0.4).
DECOY = r'''#!@PY@ -I
import os, sys
with open(os.path.join(@MARKERS@, @NAME@), "a", encoding="utf-8") as f:
    f.write("1\n")
sys.exit(3)
'''

# A wrapper takes the place of pipeline_config.py (kind pc) or gate_phase.py (kind gp) in a copied tree: it runs the
# real helper beside it (renamed <name>_real.py) with the same argv, env and cwd, logs the call to OUT/<kind>.log,
# and in some modes doctors the answer. Imported as a module it hands over the real one.
WRAPPER = r'''# Test-only wrapper around a real helper; written by test_infra_gate.py into a temp tree.
import importlib, json, os, subprocess, sys
HERE = os.path.dirname(os.path.abspath(__file__))
REAL = @REAL@
MODNAME = @MODNAME@
KIND = @KIND@
MODE = @MODE@
TARGET = @TARGET@
OUT = @OUT@


def log(rec):
    with open(os.path.join(OUT, KIND + ".log"), "a", encoding="utf-8") as f:
        f.write(json.dumps(rec) + "\n")


if __name__ != "__main__":
    if KIND == "pc" and MODE == "raise":
        raise RuntimeError("acme")
    sys.path.insert(0, HERE)
    sys.modules[__name__] = importlib.import_module(MODNAME)
else:
    argv = sys.argv[1:]
    cut = argv.index("--") if "--" in argv else len(argv)
    head, tail = argv[:cut], argv[cut + 1:]
    base = {"argv0": sys.argv[0], "argv": argv, "executable": sys.executable, "isolated": sys.flags.isolated,
            "env": sorted(os.environ), "cwd": os.getcwd()}
    if KIND == "pc" and MODE == "raise":
        log(dict(base, real_out=None, real_exit=None, out=None, exit=1))
        raise RuntimeError("acme")
    if KIND == "pc" and MODE == "append-comment" and "--config" in head:
        with open(head[head.index("--config") + 1], "a", encoding="utf-8") as f:
            f.write("# acme\n")
    p = subprocess.run([sys.executable, "-I", os.path.join(HERE, REAL)] + argv, capture_output=True)
    out, code = p.stdout, p.returncode
    act = KIND == "pc" or (bool(tail) and tail[-1] == TARGET)
    if act and MODE not in ("log", "append-comment"):
        if MODE == "two-objects":
            out = out + out
        elif MODE == "exit-mismatch":
            code = (code + 1) % 3
        elif MODE == "no-json":
            out = b"not json\n"
        else:
            obj = json.loads(out.decode("utf-8"))
            if MODE == "exit3":
                obj["exit"], code = 3, 3
            elif MODE == "hash-upper":
                obj["runners"]["runner-a"]["current_hash"] = "A" * 64
            elif MODE == "hash-65":
                obj["runners"]["runner-a"]["current_hash"] = "a" * 65
            elif MODE == "hash-nl":
                obj["runners"]["runner-a"]["current_hash"] = "a" * 64 + "\n"
            elif MODE == "files-empty":
                obj["runners"]["runner-a"]["files"] = []
            elif MODE == "advisory-hosted":
                obj["gates"]["codebase"]["A"]["findings"] = ["ADVISORY_RUNNER"]
            elif MODE == "findings-5":
                obj["gates"]["codebase"]["A"]["findings"] = 5
            elif MODE == "drop-row-id":
                del obj["row_id"]
            elif MODE == "bogus-row-id":
                obj["row_id"] = obj["row_id"] + 1000
            elif MODE == "row-id-minus-1":
                obj["row_id"] = obj["row_id"] - 1
            elif MODE == "slug":
                obj["slug"] = "acme.b"
            elif MODE == "stage":
                obj["stage"] = "infra:runner-b"
            elif MODE == "checker":
                obj["checker"]["name"] = "kill-shard"
            elif MODE == "hash":
                obj["input_hash"] = "0" * 64
            elif MODE == "status":
                obj["status"] = "fail" if obj["status"] == "pass" else "pass"
                obj["ok"] = obj["status"] == "pass"
                obj["exit"] = 0 if obj["ok"] else 1
                code = obj["exit"]
            else:
                raise SystemExit("unknown wrapper mode " + MODE)
            out = (json.dumps(obj) + "\n").encode("utf-8")
    log(dict(base, real_out=p.stdout.decode("utf-8", "replace"), real_exit=p.returncode,
             out=out.decode("utf-8", "replace"), exit=code))
    sys.stderr.buffer.write(p.stderr)
    sys.stdout.buffer.write(out)
    sys.stdout.flush()
    sys.exit(code)
'''
NULL_IG = "import sys\nsys.exit(0)\n"


def fill(template, **values):
    """Each @KEY@ gets json.dumps(value); @PY@ gets the interpreter path raw (a shebang). Every key must occur."""
    out = template
    for k, v in values.items():
        token = "@" + k + "@"
        assert token in out, f"template has no {token}"
        out = out.replace(token, v if k == "PY" else json.dumps(v))
    assert not re.search(r"@[A-Z]+@", out), f"template keeps a placeholder: {re.findall(r'@[A-Z]+@', out)}"
    return out


# ---- trees: the sample beside the frozen helpers, and per-case copies that hold a wrapper ------------------------
class Trees:
    """Each sample or mutant text gets its own scripts folder beside frozen X0 copies of GP, PC and LG."""

    def __init__(self, root):
        self.root = root
        self.cache = {}

    def sample(self, ig_text):
        h = hashlib.sha256(ig_text.encode("utf-8")).hexdigest()[:16]
        if h not in self.cache:
            d = os.path.join(self.root, "s-" + h, "skills", "pipeline", "scripts")
            os.makedirs(d)
            base.write_file(os.path.join(d, "gate_phase.py"),
                            apply_patches(x0_text("gate_phase.py"), SAMPLE_GP_PATCHES))
            base.write_file(os.path.join(d, "pipeline_config.py"),
                            apply_patches(x0_text("pipeline_config.py"), SAMPLE_PC_PATCHES))
            base.write_file(os.path.join(d, "ledger.py"), x0_text("ledger.py"))
            base.write_file(os.path.join(d, "infra_gate.py"), ig_text)
            self.cache[h] = os.path.join(d, "infra_gate.py")
        return self.cache[h]

    def variant(self, name):
        patches = MUTANTS[name] if name in MUTANTS else SAMPLES[name]
        return self.sample(apply_patches(SAMPLE_IG, patches))

    def null_target(self):
        return self.sample(NULL_IG)


def wrap(ig, spec, case_dir, out_dir):
    """The IG to run: `ig` itself, or (spec "pc:<mode>,gp:<mode>") the same IG in a copy of its whole skills tree
    whose pipeline_config.py and/or gate_phase.py is a logging wrapper around the real file (claims 0.4)."""
    if not spec or spec == "plain":
        return ig
    scripts = os.path.dirname(os.path.abspath(ig))
    skills_src = os.path.abspath(os.path.join(scripts, "..", ".."))
    dst = os.path.join(case_dir, "tree", "skills")
    shutil.copytree(skills_src, dst, ignore=shutil.ignore_patterns("test_*.py", "__pycache__", "*.pyc"))
    d = os.path.join(dst, os.path.relpath(scripts, skills_src))
    for part in spec.split(","):
        kind, mode = part.split(":", 1)
        name = {"pc": "pipeline_config", "gp": "gate_phase"}[kind]
        os.rename(os.path.join(d, name + ".py"), os.path.join(d, name + "_real.py"))
        base.write_file(os.path.join(d, name + ".py"),
                        fill(WRAPPER, REAL=name + "_real.py", MODNAME=name + "_real", KIND=kind, MODE=mode,
                             TARGET="kill-shard" if mode == "row-id-minus-1" else "red-canary", OUT=out_dir))
    return os.path.join(d, os.path.basename(ig))


# ---- one case's site: REPO, a fresh cwd, HOME and TMPDIR, decoys where a wrong lookup would land ------------------
class Site:
    def __init__(self, tmp):
        self.case = os.path.realpath(str(tmp))
        self.repo = os.path.join(self.case, "acme repo")  # the space is on purpose: argv, never a shell string
        self.out = os.path.join(self.case, "out")
        self.markers = os.path.join(self.case, "markers")
        self.cwd = os.path.join(self.case, "cwd")
        self.home = os.path.join(self.case, "home")
        self.tmp = os.path.join(self.case, "tmp")
        self.bin = os.path.join(self.case, "bin")
        for d in (self.repo, self.out, self.markers, self.cwd, self.home, self.tmp, self.bin):
            os.makedirs(d, exist_ok=True)
        for name in ("pipeline_config.py", "gate_phase.py", "ledger.py"):
            base.write_file(os.path.join(self.cwd, name),
                            fill(DECOY, PY=PY, MARKERS=self.markers, NAME="cwd-" + name), 0o755)
        for name in ("python3", "python"):
            base.write_file(os.path.join(self.bin, name),
                            fill(DECOY, PY=PY, MARKERS=self.markers, NAME="path-" + name), 0o755)
        self.env_decoys = {}
        for var in ("GATE_PHASE_SCRIPT", "PIPELINE_CONFIG_SCRIPT", "LEDGER_SCRIPT"):
            p = os.path.join(self.cwd, "env-" + var.lower() + ".py")
            base.write_file(p, fill(DECOY, PY=PY, MARKERS=self.markers, NAME="env-" + var), 0o755)
            self.env_decoys[var] = p
        self.seeded = {}

    def path(self, rel):
        return os.path.join(self.repo, rel)

    def fill_args(self, args):
        table = {"@REPO@": self.repo, "@RELREPO@": os.path.relpath(self.repo, self.cwd),
                 "@MISSING@": os.path.join(self.case, "no-such-folder"), "@FILE@": self.path("src/widget.py")}
        return [table.get(a, a) for a in args]


def git_env(site):
    env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
    env.update({"HOME": site.home, "GIT_CONFIG_NOSYSTEM": "1"})
    return env


def build_repo(site, setup):
    """Claims 0.2 steps 1-4 (the IG part): files, stub modes chosen before commit 1, commit 1; then the setup's
    ledger rows, written through ledger.py itself, and the faults the case names."""
    cfg = CFG_A
    for old, new in setup.get("config_replace", []):
        cfg = patch_once(cfg, old, new)
    cfg += setup.get("config_append", "")
    files = {"ci/runner-a.yml": "name: runner-a\n", "src/widget.py": "def widget():\n    return 1\n"}
    files.update(setup.get("files") or {})
    at = setup.get("config_at", ".truth/pipeline.toml")
    if at is not None:
        files[at] = cfg
    for rel, text in files.items():
        base.write_file(site.path(rel), text)
    for rel in setup.get("symlink_out", []):  # claim 10: a runner file that links to a file outside REPO
        target = os.path.join(site.case, "outside-" + os.path.basename(rel))
        base.write_file(target, files[rel])
        os.remove(site.path(rel))
        os.symlink(target, site.path(rel))
    perm = setup.get("adapter_perm", 0o755)
    base.write_file(site.path("ci/adapter-a.py"),
                    fill(STUB, PY=PY, OUT=site.out, MODE=setup.get("adapter_mode", "yes")), perm)
    env = git_env(site)
    for cmd in (["init", "-q", "-b", "main"], ["config", "user.name", "acme"],
                ["config", "user.email", "acme@example.invalid"], ["config", "commit.gpgsign", "false"],
                ["add", "-A"], ["commit", "-q", "-m", "acme: commit 1"]):
        p = subprocess.run(["git"] + cmd, cwd=site.repo, env=env, capture_output=True, timeout=TIMEOUT)
        if p.returncode != 0:
            return [f"setup: git {cmd[0]} failed: {p.stderr.decode('utf-8', 'replace')[-300:]}"]
    for proof, status in setup.get("seed", []):
        row = base.ledger_gate_row(site.repo, STAGE_A, status, proof, list(FILES_A), "seed")
        site.seeded[proof] = row["id"]
    for proof in setup.get("items", []):
        p = base.ledger_cli(site.repo, ["item", "--gate", str(site.seeded[proof]), "--text", "acme finding"])
        if p.returncode != 0:
            return [f"setup: item on {proof} failed: {base.stderr_text(p)[-300:]}"]
    if setup.get("seed_other"):
        base.ledger_gate_row(site.repo, "spec", "pass", "spec-check", ["src/widget.py"], "seed", slug="other")
    if setup.get("jsonl_garbage"):
        with open(base.jsonl_path(site.repo), "ab") as f:
            f.write(b"not json\n")
    if setup.get("db_garbage"):
        os.makedirs(os.path.dirname(base.db_path(site.repo)), exist_ok=True)
        with open(base.db_path(site.repo), "wb") as f:
            f.write(b"not a database\n")
    for rel in setup.get("chmod000", []):
        os.chmod(site.path(rel), 0)
        try:
            with open(site.path(rel), "rb"):
                return [f"setup: chmod 000 did not block reading {rel} (run as root?): this case cannot run"]
        except PermissionError:
            pass
    return []


# ---- observation: everything is read by the test itself, before and after each run --------------------------------
LOGS = ("adapter.log", "shell.log", "spawned", "pc.log", "gp.log")


def ledger_snapshot(repo):
    """Claims 0.1 ledger bytes: the jsonl bytes, the db bytes and the sorted .truth name list (None when absent)."""
    t = os.path.join(repo, ".truth")
    names = sorted(os.listdir(t)) if os.path.isdir(t) else None
    db = None
    if os.path.isfile(base.db_path(repo)):
        with open(base.db_path(repo), "rb") as f:
            db = f.read()
    return base.jsonl_bytes(repo), db, names


def tree_snapshot(repo):
    """Claim 11: every folder and file under REPO but `.git`, with a sha256 per file ("unreadable" when it cannot be
    read), so a stray write anywhere in the tree shows, not only one in the ledger."""
    out = []
    for root, dirs, files in os.walk(repo):
        if root == repo and ".git" in dirs:
            dirs.remove(".git")
        for name in dirs:
            out.append((os.path.relpath(os.path.join(root, name), repo), "dir", ""))
        for name in files:
            full = os.path.join(root, name)
            try:
                with open(full, "rb") as f:
                    digest = hashlib.sha256(f.read()).hexdigest()
            except OSError:
                digest = "unreadable"
            out.append((os.path.relpath(full, repo), "file", digest))
    return sorted(out)


def log_lines(site):
    out = {}
    for name in LOGS:
        p = os.path.join(site.out, name)
        if os.path.isfile(p):
            with open(p, encoding="utf-8") as f:
                out[name] = f.read().splitlines()
        else:
            out[name] = []
    return out


def parse_lines(lines):
    out = []
    for ln in lines:
        try:
            out.append(json.loads(ln))
        except ValueError:
            out.append({"unparsed": ln})
    return out


def run_ig(site, ig, args, env_git=False):
    """`python3 -I IG drive ...` from a fresh cwd with its own HOME, TMPDIR and PATH (decoys first) and a 60 s cap."""
    env = {"HOME": site.home, "TMPDIR": site.tmp, "PATH": site.bin + os.pathsep + os.defpath,
           "PYTHONPATH": site.cwd}
    env.update(site.env_decoys)
    if env_git:
        env.update({"GIT_DIR": os.path.join(site.case, "no-such-git"), "GIT_WORK_TREE": site.case,
                    "GIT_INDEX_FILE": os.path.join(site.case, "no-such-index"), "GIT_ACME_PROBE": "1"})
    try:
        p = subprocess.run([PY, "-I", ig] + site.fill_args(args), cwd=site.cwd, stdin=subprocess.DEVNULL,
                           capture_output=True, env=env, timeout=TIMEOUT)
    except subprocess.TimeoutExpired as e:
        return None, (e.stdout or b""), (e.stderr or b"")
    return p.returncode, p.stdout, p.stderr


def oracle(repo):
    """R17: the digest and rows of FILES_A from the bytes on disk (base.oracle_inputs); (None, None) when a file
    cannot be read, so a chmod 000 case never crashes the harness."""
    try:
        return base.oracle_inputs(repo, list(FILES_A))
    except OSError:
        return None, None


def observe_run(site, ig, step):
    led0, lines0, logs0 = ledger_snapshot(site.repo), base.jsonl_lines(site.repo), log_lines(site)
    or0, tree0 = oracle(site.repo), tree_snapshot(site.repo)
    rc, out, err = run_ig(site, ig, step["args"], step.get("env_git", False))
    led1, lines1, logs1 = ledger_snapshot(site.repo), base.jsonl_lines(site.repo), log_lines(site)
    or1, tree1 = oracle(site.repo), tree_snapshot(site.repo)
    new = {k: logs1[k][len(logs0[k]):] if logs1[k][:len(logs0[k])] == logs0[k] else ["<log rewritten>"]
           for k in LOGS}
    return {"rc": rc, "stdout": out, "stderr": err.decode("utf-8", "replace"), "args": list(step["args"]),
            "led_before": led0, "led_after": led1, "tree_before": tree0, "tree_after": tree1,
            "prefix_ok": lines1[:len(lines0)] == lines0,
            "new_rows": parse_lines(lines1[len(lines0):]), "adapter": parse_lines(new["adapter.log"]),
            "shell": new["shell.log"], "spawned": len(new["spawned"]), "pc": parse_lines(new["pc.log"]),
            "gp": parse_lines(new["gp.log"]), "markers": sorted(os.listdir(site.markers)),
            "oracle_before": or0, "oracle_after": or1, "ig_dir": os.path.realpath(os.path.dirname(ig)),
            "repo": site.repo}


def fresh_pc(site, ig, want):
    """Claims 2.2 residual: a fresh PC read after the run, with the PC the IG itself uses."""
    d = os.path.dirname(ig)
    pc = os.path.join(d, "pipeline_config_real.py")
    pc = pc if os.path.isfile(pc) else os.path.join(d, "pipeline_config.py")
    p = subprocess.run([PY, "-I", pc, "--repo", site.repo, "--config", site.path(".truth/pipeline.toml")],
                       capture_output=True, cwd=site.cwd, timeout=TIMEOUT)
    try:
        rep = json.loads(p.stdout.decode("utf-8"))
        info = rep["runners"]["runner-a"]
    except (ValueError, KeyError, TypeError) as e:
        return [f"fresh PC: no runner-a report ({type(e).__name__}: {e}); stdout {p.stdout[:200]!r}"]
    probs = []
    got = {k: (info.get("proofs") or {}).get(k, {}).get("verdict") for k in want["verdicts"]}
    if got != want["verdicts"]:
        probs.append(f"fresh PC verdicts {got}, want {want['verdicts']}")
    digest = oracle(site.repo)[0]
    if info.get("current_hash") != digest:
        probs.append(f"fresh PC current_hash {info.get('current_hash')!r}, want the oracle digest {digest}")
    return probs


def edit_file(site, which):
    rel = {"adapter": "ci/adapter-a.py", "runner": "ci/runner-a.yml"}[which]
    with open(site.path(rel), "a", encoding="utf-8") as f:
        f.write("# edit\n")


def edit_config(site, pairs):
    p = site.path(".truth/pipeline.toml")
    with open(p, encoding="utf-8") as f:
        text = f.read()
    base.write_file(p, apply_patches(text, pairs))


def run_case(case, ig, tmp):
    """Runs one fixture case against `ig`. Returns (problems, [(step index, expect, observation)]). Never raises:
    any crash of the harness is itself a problem, so it reads red."""
    problems, runs = [], []
    site = None
    try:
        site = Site(tmp)
        problems += build_repo(site, case.get("setup") or {})
        if problems:
            return problems, runs
        ig_run = wrap(ig, case.get("tree"), os.path.join(site.case, "w"), site.out)
        for i, step in enumerate(case["steps"]):
            if "run" in step:
                ob = observe_run(site, ig_run, step["run"])
                ob["step"] = i
                ob["tree"] = case.get("tree") or "plain"
                runs.append((i, step["run"]["expect"], ob))
                problems += [f"step {i}: {m}" for m in judge(step["run"]["expect"], ob)]
            elif "edit" in step:
                edit_file(site, step["edit"])
            elif "edit_config" in step:
                edit_config(site, step["edit_config"])
            elif "fresh_pc" in step:
                problems += [f"step {i}: {m}" for m in fresh_pc(site, ig_run, step["fresh_pc"])]
            else:
                problems.append(f"step {i}: unknown step {sorted(step)}")
    except Exception as e:  # a harness crash reads red, never green
        problems.append(f"harness: {type(e).__name__}: {e}")
    finally:
        if site is not None:
            for rel in (case.get("setup") or {}).get("chmod000", []):
                try:
                    os.chmod(site.path(rel), 0o644)
                except OSError:
                    pass
    return problems, runs


# ---- the judge: one run's answer against its fixture expectation and what the test itself saw ---------------------
ERROR_FORMS = ("error", "token", "tokens_any", "error_re", "driver_refused_from_gp")
SHELL_ENV = ("SHLVL", "_", "PWD")  # names a shell sets; the run's own env never holds them, so one seen = a shell
REFUSAL_TOKENS = PRE_GP_TOKENS | LOOSE_TOKENS | {"internal_error"}


def _no_dupes(pairs):
    keys = [k for k, _ in pairs]
    dupes = sorted({k for k in keys if keys.count(k) > 1})
    if dupes:
        raise ValueError(f"duplicate keys {dupes}")
    return dict(pairs)


def _no_constant(name):
    raise ValueError(f"{name} is not JSON")


def parse_answer(stdout):
    """Claim 12: stdout holds exactly one line, a JSON object with exactly KEYS_IG. Returns (object or None, problems)."""
    try:
        text = stdout.decode("utf-8")
    except UnicodeDecodeError as e:
        return None, [f"stdout is not UTF-8: {e}"]
    body = text[:-1] if text.endswith("\n") else text
    if not body.strip():
        return None, [f"stdout holds no answer line: {text[:200]!r}"]
    if "\n" in body or "\r" in body:
        return None, [f"stdout holds more than one line: {text[:300]!r}"]
    try:
        obj = json.loads(body, object_pairs_hook=_no_dupes, parse_constant=_no_constant)
    except ValueError as e:
        return None, [f"stdout is not one JSON object ({e}): {text[:300]!r}"]
    if not isinstance(obj, dict):
        return None, [f"stdout is JSON but not an object: {text[:300]!r}"]
    if set(obj) != KEYS_IG:
        return obj, [f"answer keys differ from KEYS_IG: extra {sorted(set(obj) - KEYS_IG)}, "
                     f"missing {sorted(KEYS_IG - set(obj))}"]
    return obj, []


def flag_arg(args, flag, default=None):
    """The value after the first `flag` in a run's own args (as the fixture wrote them), else `default`."""
    for i, a in enumerate(args):
        if a == flag and i + 1 < len(args):
            return args[i + 1]
    return default


def same(a, b):
    """Whole-value equality that never lets 1 == True or 1 == 1.0 pass."""
    return json.dumps(a, sort_keys=True) == json.dumps(b, sort_keys=True)


def is_int(v):
    return type(v) is int


def head_pairs(head):
    """GP's flags before `--` as (flag, value) pairs; `--x v` and `--x=v` read the same, a no-value flag reads None."""
    out, i = [], 0
    while i < len(head):
        t = head[i]
        if t in NOVALUE_FLAGS:
            out.append((t, None))
            i += 1
        elif t.startswith("--") and "=" in t:
            k, v = t.split("=", 1)
            out.append((k, v))
            i += 1
        elif t.startswith("--") and i + 1 < len(head):
            out.append((t, head[i + 1]))
            i += 2
        else:
            out.append(("<stray>", t))
            i += 1
    return out


def check_answer(obj, ob):
    """Claims 06 and 12, for every answer: exit, ok and error agree; refusal fields; each entry; the top-level fields."""
    p = []
    ex = obj.get("exit")
    if not is_int(ex) or ex not in (0, 1, 2):
        return [f"exit {ex!r} is not the int 0, 1 or 2"]
    if ex != ob["rc"]:
        p.append(f"the process exit {ob['rc']} differs from the answer's exit {ex}")
    if obj.get("ok") is not (ex == 0):
        p.append(f"ok {obj.get('ok')!r} with exit {ex}")
    err = obj.get("error")
    tok = None
    if ex == 0:
        if err is not None:
            p.append(f"error {err!r} on exit 0")
    elif not (isinstance(err, str) and ": " in err and TOK(err)):
        p.append(f"error {err!r} on exit {ex} is not `<token>: <detail>`")
    else:
        tok = TOK(err)
    if obj.get("phase") != "drive":
        p.append(f"phase {obj.get('phase')!r}, want 'drive'")
    if type(obj.get("skipped")) is not bool:
        p.append(f"skipped {obj.get('skipped')!r} is not a bool")
    if ex == 2 and tok not in REFUSAL_TOKENS:
        p.append(f"exit 2 with token {tok!r}: no claim gives exit 2 for it")
    if tok in REFUSAL_TOKENS and ex != 2:
        p.append(f"token {tok!r} with exit {ex}, want exit 2")
    args = ob["args"]
    if tok == "usage":
        for k in ("mode", "gate", "tier", "slug", "stage", "runner", "kind", "proofs", "row_id", "status"):
            if obj.get(k) is not None:
                p.append(f"a usage refusal holds {k} = {obj.get(k)!r}, want null")
        if obj.get("skipped") is not False:
            p.append("a usage refusal reads skipped other than false")
        return p
    want_mode = "resume-only" if "--resume-only" in args else "checker"
    if obj.get("mode") != want_mode:
        p.append(f"mode {obj.get('mode')!r}, want {want_mode!r}")
    if obj.get("gate") != flag_arg(args, "--gate", "codebase"):
        p.append(f"gate {obj.get('gate')!r} does not echo the args ({flag_arg(args, '--gate', 'codebase')!r})")
    if obj.get("tier") != flag_arg(args, "--tier"):
        p.append(f"tier {obj.get('tier')!r} does not echo the args ({flag_arg(args, '--tier')!r})")
    proofs = obj.get("proofs")
    if ex == 2 and tok in LOOSE_TOKENS:
        if not isinstance(proofs, list):
            p.append(f"{tok} carries proofs {proofs!r}, want the full list")
    elif ex == 2:
        if tok == "internal_error" and not INTERNAL_RE.fullmatch(err):
            p.append(f"error {err!r} is not `internal_error: <Type>`")
        if proofs is not None:
            p.append(f"a {tok} refusal carries proofs {proofs!r}, want null")
    elif not isinstance(proofs, list):
        p.append(f"proofs {proofs!r} on exit {ex}, want a list")
    ran = []
    for i, e in enumerate(proofs if isinstance(proofs, list) else []):
        if not isinstance(e, dict) or set(e) != ENTRY_KEYS:
            p.append(f"proofs[{i}] = {e!r}: keys differ from {sorted(ENTRY_KEYS)}")
            continue
        rid, st, sk, vb = e["row_id"], e["status"], e["skipped"], e["verdict_before"]
        if not isinstance(e["proof"], str) or not isinstance(vb, str):
            p.append(f"proofs[{i}] proof {e['proof']!r} / verdict_before {vb!r} are not strings")
        if type(sk) is not bool:
            p.append(f"proofs[{i}] skipped {sk!r} is not a bool")
        if rid is None:
            if st is not None:
                p.append(f"proofs[{i}] status {st!r} with no row")
            if sk is not (vb == "pass"):
                p.append(f"proofs[{i}] has no row, so skipped must read {vb == 'pass'} (verdict_before {vb!r}), got {sk!r}")
        else:
            if not is_int(rid):
                p.append(f"proofs[{i}] row_id {rid!r} is not an int")
            if not isinstance(st, str):
                p.append(f"proofs[{i}] has a row but status {st!r}")
            if sk is not False:
                p.append(f"proofs[{i}] has a row but skipped {sk!r}")
            ran.append(e)
    if tok not in LOOSE_TOKENS:
        want_rid = ran[-1]["row_id"] if ran else None
        want_st = ran[-1]["status"] if ran else None
        if not same(obj.get("row_id"), want_rid) or not same(obj.get("status"), want_st):
            p.append(f"top-level row_id/status {obj.get('row_id')!r}/{obj.get('status')!r}, want the last proof that ran: "
                     f"{want_rid!r}/{want_st!r}")
    if tok in LOOSE_TOKENS and isinstance(proofs, list):  # the stop ran through GP: the top-level pair = the stopping entry's
        named = err.split(": ")[1] if err.count(": ") >= 1 else None
        stops = [e for e in proofs if isinstance(e, dict) and e.get("proof") == named]
        if len(stops) != 1:
            p.append(f"{tok} names proof {named!r}, which holds {len(stops)} entries, want exactly one")
        elif (not same(obj.get("row_id"), stops[0].get("row_id")) or not same(obj.get("status"), stops[0].get("status"))):
            p.append(f"top-level row_id/status {obj.get('row_id')!r}/{obj.get('status')!r}, want the stopping entry's: "
                     f"{stops[0].get('row_id')!r}/{stops[0].get('status')!r}")
    want_sk = bool(ex == 0 and isinstance(proofs, list) and proofs
                   and all(isinstance(e, dict) and e.get("skipped") is True for e in proofs))
    if obj.get("skipped") is not want_sk:
        p.append(f"top-level skipped {obj.get('skipped')!r}, want {want_sk} (exit {ex}, proofs {proofs!r})"[:400])
    return p


def check_side_effects(obj, ob):
    """What the test read itself: the jsonl only grows, rows match the entries, a refusal touches nothing,
    no shell, one spawn mark per adapter line, the adapter's cwd and env."""
    p = []
    if not ob["prefix_ok"]:
        p.append("the jsonl lost or changed a line it held before the run")
    for i, r in enumerate(ob["new_rows"]):
        if r.get("op") != "gate":
            p.append(f"new jsonl line {i} is not a gate row: {r!r}"[:300])
    tok = TOK(obj.get("error")) if isinstance(obj, dict) and obj.get("exit") else None
    if isinstance(obj, dict) and tok not in LOOSE_TOKENS and isinstance(obj.get("proofs"), list):
        got = [(e.get("row_id"), e.get("status")) for e in obj["proofs"]
               if isinstance(e, dict) and e.get("row_id") is not None]
        want = [(r.get("id"), r.get("status")) for r in ob["new_rows"]]
        if got != want:
            p.append(f"entries with a row {got} differ from the rows the jsonl gained {want}")
    if tok in PRE_GP_TOKENS:
        if ob["led_before"] != ob["led_after"]:
            p.append(f"a {tok} refusal changed the ledger bytes")
        if ob["adapter"] or ob["spawned"]:
            p.append(f"a {tok} refusal still called the adapter ({len(ob['adapter'])} log lines)")
        if ob["gp"]:
            p.append(f"a {tok} refusal still called GP ({len(ob['gp'])} times)")
    if ob["shell"]:
        p.append(f"the adapter ran under a shell: {ob['shell'][0][:200]}")
    if ob["spawned"] != len(ob["adapter"]):
        p.append(f"{ob['spawned']} spawn marks but {len(ob['adapter'])} adapter log lines")
    for i, a in enumerate(ob["adapter"]):
        if a.get("cwd") != ob["repo"]:
            p.append(f"adapter call {i} ran in {a.get('cwd')!r}, want REPO")
        if a.get("git_env") != {}:
            p.append(f"adapter call {i} saw GIT_* vars {sorted(a.get('git_env') or {})}")
    return p


def check_error(expect, err, ob):
    p = []
    if "error" in expect and err != expect["error"]:
        p.append(f"error {err!r}, want {expect['error']!r}")
    if "token" in expect and TOK(err) != expect["token"]:
        p.append(f"token {TOK(err)!r} (error {err!r}), want {expect['token']!r}")
    if "tokens_any" in expect and TOK(err) not in expect["tokens_any"]:
        p.append(f"token {TOK(err)!r} (error {err!r}), want one of {expect['tokens_any']}")
    if "error_re" in expect and not (isinstance(err, str) and re.fullmatch(expect["error_re"], err)):
        p.append(f"error {err!r} does not fully match {expect['error_re']!r}")
    if "driver_refused_from_gp" in expect:
        pr = expect["driver_refused_from_gp"]
        calls = [g for g in ob["gp"] if isinstance(g.get("argv"), list) and g["argv"][-1:] == [pr]]
        if not calls:
            p.append(f"no logged GP call for {pr!r}, so GP's own error cannot be read")
        else:
            try:
                gp_err = json.loads(calls[-1].get("real_out") or "")["error"]
            except (ValueError, KeyError, TypeError) as e:
                gp_err = None
                p.append(f"the logged GP answer for {pr!r} holds no error ({type(e).__name__})")
            if gp_err is not None and err != f"driver_refused: {pr}: {gp_err}":
                p.append(f"error {err!r}, want {'driver_refused: ' + pr + ': ' + str(gp_err)!r}")
    return p


def check_entries(want, got, ob):
    p = []
    if want is None:
        if got is not None:
            p.append(f"proofs {got!r}, want null")
        return p
    if want == "any":
        return p
    if not isinstance(got, list) or len(got) != len(want):
        return [f"proofs {got!r}, want {len(want)} entries"[:400]]
    for i, (w, g) in enumerate(zip(want, got)):
        if not isinstance(g, dict):
            p.append(f"proofs[{i}] = {g!r} is not an object")
            continue
        if g.get("proof") != w["proof"]:
            p.append(f"proofs[{i}] proof {g.get('proof')!r}, want {w['proof']!r}")
        for key, wk in (("verdict_before", "vb"), ("status", "status"), ("skipped", "skipped")):
            if w[wk] != "any" and not same(g.get(key), w[wk]):
                p.append(f"proofs[{i}] {key} {g.get(key)!r}, want {w[wk]!r}")
        row = w["row"]
        if row is None:
            if g.get("row_id") is not None:
                p.append(f"proofs[{i}] row_id {g.get('row_id')!r}, want null")
        elif row != "any":
            rows = ob["new_rows"]
            want_id = rows[row].get("id") if row < len(rows) else "<no such new row>"
            if not same(g.get("row_id"), want_id):
                p.append(f"proofs[{i}] row_id {g.get('row_id')!r}, want new row {row} (id {want_id!r})")
    return p


def check_rows(want_rows, ob):
    """Each new row against the R17 oracle: the sha256 of each runner file, computed here from its bytes."""
    p = []
    new = ob["new_rows"]
    if not want_rows:
        if ob["led_before"] != ob["led_after"]:
            p.append(f"the ledger bytes changed ({len(new)} new jsonl lines), want them unchanged")
        if "--resume-only" in ob["args"] and ob["tree_before"] != ob["tree_after"]:  # claim 11: writes nothing
            moved = sorted(set(ob["tree_before"]) ^ set(ob["tree_after"]))
            p.append(f"--resume-only changed the repo tree (paths {sorted({m[0] for m in moved})[:6]}), want it unchanged")
        return p
    if len(new) != len(want_rows):
        p.append(f"{len(new)} new rows, want {len(want_rows)}: {[(r.get('checker'), r.get('status')) for r in new]}")
    for i, (w, r) in enumerate(zip(want_rows, new)):
        when = w.get("hash", "before")
        digest, orows = ob["oracle_" + when]
        if digest is None:
            p.append(f"row {i}: the oracle could not read the runner files ({when} the run)")
            continue
        want = {"op": "gate", "slug": "acme", "stage": STAGE_A, "checker": w["checker"], "status": w["status"],
                "model": None, "input_hash": digest}
        for k, v in want.items():
            if not same(r.get(k), v):
                p.append(f"row {i}: {k} {r.get(k)!r}, want {v!r}")
        try:
            inputs = json.loads(r.get("inputs"))
        except (TypeError, ValueError):
            inputs = r.get("inputs")
        if not same(inputs, orows):
            p.append(f"row {i}: inputs {inputs!r}, want {orows!r}"[:400])
        if "report_prefix" in w and not (isinstance(r.get("report"), str)
                                         and r["report"].startswith(w["report_prefix"])):
            p.append(f"row {i}: report {str(r.get('report'))[:120]!r} does not start {w['report_prefix']!r}")
    return p


def check_pc_log(ob):
    p = []
    if not ob["pc"]:
        return ["no PC call was logged"]
    cfg = os.path.join(ob["repo"], flag_arg(ob["args"], "--config", ".truth/pipeline.toml"))
    want = ["--repo", ob["repo"], "--config", cfg]
    for i, c in enumerate(ob["pc"]):
        if c.get("argv") != want:
            p.append(f"PC call {i} argv {c.get('argv')!r}, want {want!r}")
        if os.path.realpath(c.get("argv0") or "") != os.path.join(ob["ig_dir"], "pipeline_config.py"):
            p.append(f"PC call {i} ran {c.get('argv0')!r}, not pipeline_config.py from IG's folder")
        if c.get("isolated") != 1:
            p.append(f"PC call {i} ran without -I")
        if os.path.realpath(c.get("executable") or "") != os.path.realpath(PY):
            p.append(f"PC call {i} ran under {c.get('executable')!r}, not IG's own interpreter")
        bad = sorted(n for n in c.get("env") or [] if n.startswith("GIT_"))
        if bad:
            p.append(f"PC call {i} env holds {bad} (a GIT_* var)")
    return p


def check_gp_log(expect, ob):
    p = []
    want_gp = expect.get("gp_proofs", expect.get("calls", []))
    if len(ob["gp"]) != len(want_gp):
        p.append(f"{len(ob['gp'])} GP calls, want {len(want_gp)} ({want_gp})")
    adapter = os.path.join(ob["repo"], "ci", "adapter-a.py")
    t = flag_arg(ob["args"], "--timeout")
    for i, (pr, g) in enumerate(zip(want_gp, ob["gp"])):
        argv = g.get("argv") or []
        cut = argv.index("--") if "--" in argv else len(argv)
        head, tail = argv[:cut], argv[cut + 1:]
        pairs = ([("--repo", ob["repo"]), ("--slug", "acme"), ("--stage", STAGE_A), ("--force", None),
                  ("--checker-name", pr)] + [("--input", f) for f in FILES_A]
                 + ([("--timeout", t)] if t is not None else []))
        if collections.Counter(head_pairs(head)) != collections.Counter(pairs):
            p.append(f"GP call {i} flags {head_pairs(head)!r}, want the set {pairs!r}")
        if tail != [adapter, "canary", pr]:
            p.append(f"GP call {i} tail {tail!r}, want [<abs adapter>, 'canary', {pr!r}]")
        if os.path.realpath(g.get("argv0") or "") != os.path.join(ob["ig_dir"], "gate_phase.py"):
            p.append(f"GP call {i} ran {g.get('argv0')!r}, not gate_phase.py from IG's folder")
        if g.get("isolated") != 1:
            p.append(f"GP call {i} ran without -I")
        if os.path.realpath(g.get("executable") or "") != os.path.realpath(PY):
            p.append(f"GP call {i} ran under {g.get('executable')!r}, not IG's own interpreter")
        bad = sorted(n for n in g.get("env") or [] if n.startswith("GIT_") or n in SHELL_ENV)
        if bad:
            p.append(f"GP call {i} env holds {bad} (a GIT_* var or a shell)")
    return p


def check_expect(expect, obj, ob):
    p = []
    if ob["rc"] != expect["exit"]:
        p.append(f"process exit {ob['rc']}, want {expect['exit']}")
    if not same(obj.get("exit"), expect["exit"]):
        p.append(f"answer exit {obj.get('exit')!r}, want {expect['exit']}")
    p += check_error(expect, obj.get("error"), ob)
    for k, v in (expect.get("fields") or {}).items():
        got = obj.get(k)
        if isinstance(v, dict) and set(v) == {"any_of"}:
            if not any(same(got, x) for x in v["any_of"]):
                p.append(f"{k} {got!r}, want one of {v['any_of']!r}")
        elif not same(got, v):
            p.append(f"{k} {got!r}, want {v!r}")
    p += check_entries(expect["proofs"], obj.get("proofs"), ob)
    adapter = os.path.join(ob["repo"], "ci", "adapter-a.py")
    want_calls = [[adapter, "canary", c] for c in expect.get("calls", [])]
    got_calls = [a.get("argv") for a in ob["adapter"]]
    if got_calls != want_calls:
        p.append(f"adapter calls {[c[1:] if isinstance(c, list) else c for c in got_calls]!r}, "
                 f"want {[c[1:] for c in want_calls]!r} (argv[0] = the abs adapter path)")
    p += check_rows(expect.get("rows", []), ob)
    if "pc:" in ob["tree"] and (ob["pc"] or not expect.get("pc_optional")):
        p += check_pc_log(ob)  # pc_optional: an IG that imports PC (so the raise lands in IG) logs no PC call
    if "gp:" in ob["tree"]:
        p += check_gp_log(expect, ob)
    return p


def judge(expect, ob):
    """Every problem one run shows; an empty list is the only green."""
    if ob["rc"] is None:
        return [f"the run hit the {TIMEOUT} s limit: a hang reads red, never a retry"]
    p = []
    if b"Traceback" in ob["stdout"]:
        p.append("stdout holds a traceback")
    if ob["markers"]:
        p.append(f"a decoy ran (a helper found through the cwd, PATH or an env var): {ob['markers']}")
    obj, ap = parse_answer(ob["stdout"])
    p += ap
    if obj is not None:
        p += check_answer(obj, ob)
    p += check_side_effects(obj, ob)
    p += check_expect(expect, obj or {}, ob)
    if p:
        p.append("context: stderr tail " + repr(ob["stderr"][-400:]))
    return p


# ---- self-check helpers: doctored answers, wrong oracles and doctored observations must each read red -------------
def _with_answer(ob, obj):
    return dict(ob, stdout=(json.dumps(obj) + "\n").encode("utf-8"))


def answer_lies(ob):
    obj = json.loads(ob["stdout"].decode("utf-8"))
    out = [("ok-flipped", _with_answer(ob, dict(obj, ok=not obj["ok"]))),
           ("exit-moved", _with_answer(ob, dict(obj, exit=(obj["exit"] + 1) % 3))),
           ("key-missing", _with_answer(ob, {k: v for k, v in obj.items() if k != "phase"})),
           ("key-extra", _with_answer(ob, dict(obj, acme=1))),
           ("error-lie", _with_answer(ob, dict(obj, error=None if obj["exit"] else "usage: acme"))),
           ("rc-moved", dict(ob, rc=ob["rc"] + 1)),
           ("printed-twice", dict(ob, stdout=ob["stdout"] + ob["stdout"]))]
    if isinstance(obj.get("proofs"), list) and obj["proofs"]:
        ents = [dict(e) for e in obj["proofs"]]
        ents[0]["skipped"] = not ents[0]["skipped"]
        out.append(("entry-skipped-flipped", _with_answer(ob, dict(obj, proofs=ents))))
    return out


def wrong_oracles(expect, ob):
    out = [("exit", dict(expect, exit=(expect["exit"] + 1) % 3))]
    for form in ERROR_FORMS:
        if form in expect:
            v = expect[form]
            bad = {"error": lambda: v + "x", "token": lambda: "x" + v, "tokens_any": lambda: ["x" + t for t in v],
                   "error_re": lambda: "(?!)", "driver_refused_from_gp": lambda: "x" + v}[form]()
            out.append(("error-form-" + form, dict(expect, **{form: bad})))
    if expect["exit"] == 0:
        out.append(("token-on-exit-0", dict(expect, token="usage")))
    wp = expect["proofs"]
    if isinstance(wp, list):
        for i, w in enumerate(wp):
            if w["vb"] != "any":
                ents = [dict(x) for x in wp]
                ents[i]["vb"] = "x" + w["vb"]
                out.append(("verdict-before", dict(expect, proofs=ents)))
                break
    bad_p = ([] if wp is None else None if wp == "any" else wp[:-1] if wp else
             [{"proof": "red-canary", "vb": "any", "row": "any", "status": "any", "skipped": "any"}])
    out.append(("proofs", dict(expect, proofs=bad_p)))
    calls = expect.get("calls", [])
    out.append(("calls", dict(expect, calls=calls[:-1] if calls else ["red-canary"])))
    rows = expect.get("rows", [])
    out.append(("rows", dict(expect, rows=rows[:-1] if rows else [{"checker": "red-canary", "status": "pass"}])))
    if expect.get("fields"):
        k = sorted(expect["fields"])[0]
        out.append(("fields-" + k, dict(expect, fields=dict(expect["fields"], **{k: "x-acme"}))))
    if "gp:" in ob["tree"]:
        want = expect.get("gp_proofs", calls)
        out.append(("gp-proofs", dict(expect, gp_proofs=want[:-1] if want else ["kill-shard"])))
    return out


def wrong_digests(ob):
    d0, r0 = ob["oracle_before"]
    d1, r1 = ob["oracle_after"]
    return [("oracle-digest", dict(ob, oracle_before=("0" * 64, r0), oracle_after=("0" * 64, r1))),
            ("oracle-inputs", dict(ob, oracle_before=(d0, []), oracle_after=(d1, [])))]


def observation_lies(expect, ob):
    out = [("shell-line", dict(ob, shell=['["SHLVL"]'])), ("decoy-marker", dict(ob, markers=["cwd-gate_phase.py"]))]
    if "pc:" in ob["tree"] and ob["pc"] and not expect.get("pc_optional"):
        out.append(("pc-log-empty", dict(ob, pc=[])))
    if "gp:" in ob["tree"] and ob["gp"]:
        g = [dict(x) for x in ob["gp"]]
        g[0]["argv"] = ["--model", "x"] + list(g[0].get("argv") or [])
        out.append(("gp-model", dict(ob, gp=g)))
    if ob["adapter"]:
        a = [dict(x) for x in ob["adapter"]]
        a[0]["git_env"] = {"GIT_DIR": "x"}
        out.append(("adapter-git-env", dict(ob, adapter=a)))
    if ob["new_rows"]:
        r = [dict(x) for x in ob["new_rows"]]
        r[0]["status"] = "fail" if r[0].get("status") == "pass" else "pass"
        out.append(("row-status", dict(ob, new_rows=r)))
    if not expect.get("rows"):
        j, d, n = ob["led_after"]
        out.append(("ledger-changed", dict(ob, led_after=((j or b"") + b"x", d, n))))
        if "--resume-only" in ob["args"]:
            out.append(("tree-changed", dict(ob, tree_after=ob["tree_after"] + [("stray.txt", "file", "0" * 64)])))
    return out


# ---- the tests: five literal defs per claim over the shared runners below ----------------------------------------
SAMPLE_PATCHES = MUTANTS  # claims 0.5: the patches the sample proves can say no ARE the B_f mutants
CASE_KEYS = frozenset(("what", "setup", "tree", "steps"))
SETUP_KEYS = frozenset(("config_replace", "config_append", "files", "config_at", "adapter_perm", "adapter_mode",
                        "seed", "items", "seed_other", "jsonl_garbage", "db_garbage", "chmod000",
                        "symlink_out"))
RUN_KEYS = frozenset(("args", "env_git", "expect"))
EXPECT_KEYS = frozenset(("exit", "fields", "proofs", "calls", "rows", "gp_proofs", "pc_optional") + ERROR_FORMS)
STEP_KINDS = frozenset(("run", "edit", "edit_config", "fresh_pc"))


@pytest.fixture(scope="session")
def trees(tmp_path_factory):
    """One scripts folder per sample or mutant text, shared by every self-check of the session."""
    return Trees(str(tmp_path_factory.mktemp("ig-trees")))


def preconditions():
    """What the harness itself needs; a missing piece reads red, never a skip."""
    name = os.path.basename(PY)
    if not base.PY_INTERPRETER.fullmatch(name) or re.search(r"\s", PY):
        pytest.fail(f"the interpreter {name!r} is not a plain python name, or its path holds whitespace (the stub's "
                    "shebang cannot carry it): FAIL, never skip")
    if shutil.which("git") is None:
        pytest.fail("git is not on PATH, so REPO cannot be built: FAIL, never skip")


def live_ig():
    """The real IG. Today it does not exist, so every live test reads red with this message."""
    if not os.path.isfile(IG_REAL):
        pytest.fail("target missing: infra_gate.py does not exist beside this file (or at INFRA_GATE_SCRIPT): "
                    "FAIL, never skip")
    return IG_REAL


def say(problems, limit=40):
    shown = [str(m) for m in problems[:limit]]
    more = len(problems) - len(shown)
    return "\n  - ".join([""] + shown) + (f"\n  ... and {more} more" if more > 0 else "")


def real(problems):
    """The problems the target itself causes: a broken harness or setup never counts as a target reading red."""
    return [m for m in problems if not m.startswith(("harness:", "setup:"))]


def live_case(cid, key, tmp_path):
    fx = need_fixture(cid)
    if key not in fx["cases"]:
        pytest.fail(f"{cid}: case {key!r} is not in the fixture")
    ig = live_ig()
    preconditions()
    case = fx["cases"][key]
    problems, _ = run_case(case, ig, str(tmp_path))
    assert not problems, f"{cid} case {key} ({case.get('what')}):" + say(problems)


def sample_reads_cases(cid, trees, tmp_path):
    """The harness can say yes (the sample passes every case) and no (on each run, a doctored answer, a wrong
    oracle, a wrong digest and a doctored observation each read red)."""
    fx = need_fixture(cid)
    preconditions()
    ig = trees.sample(SAMPLE_IG)
    bad = []
    for n, (key, case) in enumerate(fx["cases"].items()):
        problems, runs = run_case(case, ig, os.path.join(str(tmp_path), f"{n:02d}-{key}"))
        if problems:
            bad.append(f"case {key}: the sample reads red:" + say(problems, 12))
            continue
        for i, expect, ob in runs:
            green = [f"answer {name}" for name, lie in answer_lies(ob) if not judge(expect, lie)]
            green += [f"oracle {name}" for name, wrong in wrong_oracles(expect, ob) if not judge(wrong, ob)]
            if expect.get("rows"):
                green += [f"digest {name}" for name, lie in wrong_digests(ob) if not judge(expect, lie)]
            green += [f"observation {name}" for name, lie in observation_lies(expect, ob) if not judge(expect, lie)]
            if green:
                bad.append(f"case {key} step {i}: the {', '.join(green)} lie still reads green")
    assert not bad, f"{cid}:" + say(bad)


def mutants_read_red(cid, bf_name, variant, rows, trees, tmp_path):
    """Claims 0.5: each mutant the claim's B_f line names, applied to the sample, reads red on every row its fixture
    lists. A harness or setup failure never counts as red."""
    if variant == "fixture-missing":
        pytest.fail(f"{cid}: known-bad fixture {cid}.{LANE}.json unreadable ({FIXTURE_ERRORS.get(cid)}): "
                    "FAIL, never skip")
    fx = need_fixture(cid)
    preconditions()
    assert rows, f"{cid} {variant}: the fixture lists no rows for it"
    missing = [k for k in rows if k not in fx["cases"]]
    assert not missing, f"{cid} {variant}: rows {missing} are not cases"
    ig = trees.variant(variant)
    green = []
    for n, key in enumerate(rows):
        problems, _ = run_case(fx["cases"][key], ig, os.path.join(str(tmp_path), f"{n:02d}-{key}"))
        if not real(problems):
            green.append(f"row {key}: the mutant reads green" + (say(problems, 6) if problems else ""))
    assert not green, f"{cid} B_f {bf_name!r}, variant {variant}:" + say(green)


def null_target_reads_red(cid, trees, tmp_path):
    """R18 null-target: an IG that prints nothing and exits 0 reads red on every case."""
    fx = need_fixture(cid)
    preconditions()
    ig = trees.null_target()
    green = []
    for n, (key, case) in enumerate(fx["cases"].items()):
        problems, _ = run_case(case, ig, os.path.join(str(tmp_path), f"{n:02d}-{key}"))
        if not real(problems):
            green.append(f"case {key}: the null IG reads green" + (say(problems, 6) if problems else ""))
    assert not green, f"{cid}:" + say(green)


def case_shape(key, case):
    """The shape the runner reads; a key it would ignore, or an expectation that checks nothing, reads red."""
    if not isinstance(case, dict):
        return [f"case {key}: not an object"]
    p = []
    if set(case) - CASE_KEYS or "what" not in case or "steps" not in case:
        p.append(f"case {key}: keys {sorted(case)}, want what + steps (+ setup, tree)")
    setup = case.get("setup") or {}
    if not isinstance(setup, dict) or set(setup) - SETUP_KEYS:
        p.append(f"case {key}: setup {setup!r} holds a key outside {sorted(SETUP_KEYS)}"[:300])
    steps = case.get("steps")
    if not isinstance(steps, list) or not steps:
        return p + [f"case {key}: steps must be a non-empty list"]
    runs = 0
    for i, st in enumerate(steps):
        if not isinstance(st, dict) or len(st) != 1 or not set(st) <= STEP_KINDS:
            p.append(f"case {key} step {i}: want one key of {sorted(STEP_KINDS)}, got {st!r}"[:300])
            continue
        if "run" not in st:
            continue
        runs += 1
        r = st["run"]
        if not isinstance(r, dict) or set(r) - RUN_KEYS or "args" not in r or "expect" not in r:
            p.append(f"case {key} step {i}: run {r!r} wants args + expect (+ env_git)"[:300])
            continue
        e = r["expect"]
        if not isinstance(e, dict) or set(e) - EXPECT_KEYS or "exit" not in e or "proofs" not in e:
            p.append(f"case {key} step {i}: expect {e!r} wants exit + proofs, keys within {sorted(EXPECT_KEYS)}"[:300])
            continue
        forms = [f for f in ERROR_FORMS if f in e]
        if e["exit"] == 0 and forms:
            p.append(f"case {key} step {i}: an error form {forms} on exit 0")
        if e["exit"] != 0 and len(forms) != 1:
            p.append(f"case {key} step {i}: exit {e['exit']} needs exactly one error form, got {forms}")
        if e["proofs"] == "any":
            p.append(f"case {key} step {i}: top-level proofs 'any' checks nothing")
    if runs == 0:
        p.append(f"case {key}: no run step")
    return p


def fixture_names_doc_mutants(cid):
    """The fixture names exactly the mutants its claim's B_f line names (read from the doc now, in order); each
    patch applies exactly once; every row is a case; every case has the shape the runner reads."""
    fx = need_fixture(cid)
    fname, names = doc_bf(cid)
    p = []
    if fname != f"{cid}.{LANE}.json":
        p.append(f"the B_f line names {fname!r}, want {cid}.{LANE}.json")
    for k, want in (("claim", cid), ("lane", LANE), ("doc", DOC_REL)):
        if fx.get(k) != want:
            p.append(f"fixture {k} {fx.get(k)!r}, want {want!r}")
    muts = fx.get("mutants") if isinstance(fx.get("mutants"), dict) else {}
    if list(muts) != names:
        p.append(f"fixture mutants {list(muts)}, want the doc's B_f names in order {names}")
    for bf, variants in muts.items():
        if not isinstance(variants, list) or not variants:
            p.append(f"B_f {bf!r}: no variants")
            continue
        for v in variants:
            name, rows = (v.get("name"), v.get("rows")) if isinstance(v, dict) else (None, None)
            if name not in SAMPLE_PATCHES:
                p.append(f"B_f {bf!r}: variant {name!r} is not in SAMPLE_PATCHES")
                continue
            try:
                apply_patches(SAMPLE_IG, SAMPLE_PATCHES[name])
            except AssertionError as e:
                p.append(f"variant {name}: {e}")
            if not isinstance(rows, list) or not rows or any(k not in fx["cases"] for k in rows):
                p.append(f"variant {name}: rows {rows!r} must be a non-empty list of cases")
    samples = fx.get("samples")
    if cid == "C-INFRA-12":
        if not isinstance(samples, dict) or set(samples) != set(SAMPLES):
            p.append(f"samples {sorted(samples or {})}, want {sorted(SAMPLES)}")
            samples = samples if isinstance(samples, dict) else {}
        for name, s in samples.items():
            if name in SAMPLES:
                try:
                    apply_patches(SAMPLE_IG, SAMPLES[name])
                except AssertionError as e:
                    p.append(f"sample {name}: {e}")
            rows = s.get("rows") if isinstance(s, dict) else None
            if not isinstance(rows, list) or not rows or any(k not in fx["cases"] for k in rows):
                p.append(f"sample {name}: rows {rows!r} must be a non-empty list of cases")
    elif samples:
        p.append("samples belong to the claim-12 fixture only")
    if FIXTURE_ERRORS:
        p.append(f"unreadable fixtures: {sorted(FIXTURE_ERRORS)}")
    else:
        used = sorted(v.get("name") for c in CLAIMS for vs in (FIXTURES[c].get("mutants") or {}).values()
                      for v in vs if isinstance(v, dict))
        if used != sorted(MUTANTS):
            p.append(f"the 7 fixtures name the variants {used}, want each of MUTANTS once: {sorted(MUTANTS)}")
    for name, patches in (("gate_phase.py", SAMPLE_GP_PATCHES), ("pipeline_config.py", SAMPLE_PC_PATCHES)):
        try:
            apply_patches(x0_text(name), patches)
        except AssertionError as e:
            p.append(f"{name} at {X0_REV}: {e}")
    for key, case in fx["cases"].items():
        p += case_shape(key, case)
    assert not p, f"{cid}:" + say(p)


# ---- C-INFRA-06 · the CLI and the refusal order --------------------------------------------------------------------
@pytest.mark.parametrize("key", case_params("C-INFRA-06"))
def test_C_INFRA_06_cli_refusal_order(key, tmp_path):
    """@claim C-INFRA-06 · the CLI and the refusal order: one fixture case against the real IG (E3, E1, E4)."""
    live_case("C-INFRA-06", key, tmp_path)


def test_C_INFRA_06_sample_reads_cases(trees, tmp_path):
    """@claim C-INFRA-06 · self-check: the sample passes every case, and each doctored answer or oracle reads red."""
    sample_reads_cases("C-INFRA-06", trees, tmp_path)


@pytest.mark.parametrize("bf_name,variant,rows", mutant_params("C-INFRA-06"))
def test_C_INFRA_06_mutants_read_red(bf_name, variant, rows, trees, tmp_path):
    """@claim C-INFRA-06 · self-check: each B_f mutant, applied to the sample, reads red on its rows."""
    mutants_read_red("C-INFRA-06", bf_name, variant, rows, trees, tmp_path)


def test_C_INFRA_06_null_target_reads_red(trees, tmp_path):
    """@claim C-INFRA-06 · self-check (R18 null-target): an IG that prints nothing reads red on every case."""
    null_target_reads_red("C-INFRA-06", trees, tmp_path)


def test_C_INFRA_06_fixture_names_doc_mutants():
    """@claim C-INFRA-06 · self-check: the fixture names the doc's B_f mutants in order; every case is well formed."""
    fixture_names_doc_mutants("C-INFRA-06")


# ---- C-INFRA-07 · runner selection ----------------------------------------------------------------------------------
@pytest.mark.parametrize("key", case_params("C-INFRA-07"))
def test_C_INFRA_07_runner_selection(key, tmp_path):
    """@claim C-INFRA-07 · runner selection: one fixture case against the real IG (E3, E1, E4)."""
    live_case("C-INFRA-07", key, tmp_path)


def test_C_INFRA_07_sample_reads_cases(trees, tmp_path):
    """@claim C-INFRA-07 · self-check: the sample passes every case, and each doctored answer or oracle reads red."""
    sample_reads_cases("C-INFRA-07", trees, tmp_path)


@pytest.mark.parametrize("bf_name,variant,rows", mutant_params("C-INFRA-07"))
def test_C_INFRA_07_mutants_read_red(bf_name, variant, rows, trees, tmp_path):
    """@claim C-INFRA-07 · self-check: each B_f mutant, applied to the sample, reads red on its rows."""
    mutants_read_red("C-INFRA-07", bf_name, variant, rows, trees, tmp_path)


def test_C_INFRA_07_null_target_reads_red(trees, tmp_path):
    """@claim C-INFRA-07 · self-check (R18 null-target): an IG that prints nothing reads red on every case."""
    null_target_reads_red("C-INFRA-07", trees, tmp_path)


def test_C_INFRA_07_fixture_names_doc_mutants():
    """@claim C-INFRA-07 · self-check: the fixture names the doc's B_f mutants in order; every case is well formed."""
    fixture_names_doc_mutants("C-INFRA-07")


# ---- C-INFRA-08 · resume per proof ----------------------------------------------------------------------------------
@pytest.mark.parametrize("key", case_params("C-INFRA-08"))
def test_C_INFRA_08_resume_per_proof(key, tmp_path):
    """@claim C-INFRA-08 · resume per proof: one fixture case against the real IG (E3, E1, E4)."""
    live_case("C-INFRA-08", key, tmp_path)


def test_C_INFRA_08_sample_reads_cases(trees, tmp_path):
    """@claim C-INFRA-08 · self-check: the sample passes every case, and each doctored answer or oracle reads red."""
    sample_reads_cases("C-INFRA-08", trees, tmp_path)


@pytest.mark.parametrize("bf_name,variant,rows", mutant_params("C-INFRA-08"))
def test_C_INFRA_08_mutants_read_red(bf_name, variant, rows, trees, tmp_path):
    """@claim C-INFRA-08 · self-check: each B_f mutant, applied to the sample, reads red on its rows."""
    mutants_read_red("C-INFRA-08", bf_name, variant, rows, trees, tmp_path)


def test_C_INFRA_08_null_target_reads_red(trees, tmp_path):
    """@claim C-INFRA-08 · self-check (R18 null-target): an IG that prints nothing reads red on every case."""
    null_target_reads_red("C-INFRA-08", trees, tmp_path)


def test_C_INFRA_08_fixture_names_doc_mutants():
    """@claim C-INFRA-08 · self-check: the fixture names the doc's B_f mutants in order; every case is well formed."""
    fixture_names_doc_mutants("C-INFRA-08")


# ---- C-INFRA-09 · row read-back with a hash check -------------------------------------------------------------------
@pytest.mark.parametrize("key", case_params("C-INFRA-09"))
def test_C_INFRA_09_row_read_back(key, tmp_path):
    """@claim C-INFRA-09 · row read-back and the hash check: one fixture case against the real IG (E3, E1, E4)."""
    live_case("C-INFRA-09", key, tmp_path)


def test_C_INFRA_09_sample_reads_cases(trees, tmp_path):
    """@claim C-INFRA-09 · self-check: the sample passes every case, and each doctored answer or oracle reads red."""
    sample_reads_cases("C-INFRA-09", trees, tmp_path)


@pytest.mark.parametrize("bf_name,variant,rows", mutant_params("C-INFRA-09"))
def test_C_INFRA_09_mutants_read_red(bf_name, variant, rows, trees, tmp_path):
    """@claim C-INFRA-09 · self-check: each B_f mutant, applied to the sample, reads red on its rows."""
    mutants_read_red("C-INFRA-09", bf_name, variant, rows, trees, tmp_path)


def test_C_INFRA_09_null_target_reads_red(trees, tmp_path):
    """@claim C-INFRA-09 · self-check (R18 null-target): an IG that prints nothing reads red on every case."""
    null_target_reads_red("C-INFRA-09", trees, tmp_path)


def test_C_INFRA_09_fixture_names_doc_mutants():
    """@claim C-INFRA-09 · self-check: the fixture names the doc's B_f mutants in order; every case is well formed."""
    fixture_names_doc_mutants("C-INFRA-09")


# ---- C-INFRA-10 · the canary call through GP, no shell --------------------------------------------------------------
@pytest.mark.parametrize("key", case_params("C-INFRA-10"))
def test_C_INFRA_10_canary_call(key, tmp_path):
    """@claim C-INFRA-10 · the canary call through GP with no shell: one fixture case against the real IG."""
    live_case("C-INFRA-10", key, tmp_path)


def test_C_INFRA_10_sample_reads_cases(trees, tmp_path):
    """@claim C-INFRA-10 · self-check: the sample passes every case, and each doctored answer or oracle reads red."""
    sample_reads_cases("C-INFRA-10", trees, tmp_path)


@pytest.mark.parametrize("bf_name,variant,rows", mutant_params("C-INFRA-10"))
def test_C_INFRA_10_mutants_read_red(bf_name, variant, rows, trees, tmp_path):
    """@claim C-INFRA-10 · self-check: each B_f mutant, applied to the sample, reads red on its rows."""
    mutants_read_red("C-INFRA-10", bf_name, variant, rows, trees, tmp_path)


def test_C_INFRA_10_null_target_reads_red(trees, tmp_path):
    """@claim C-INFRA-10 · self-check (R18 null-target): an IG that prints nothing reads red on every case."""
    null_target_reads_red("C-INFRA-10", trees, tmp_path)


def test_C_INFRA_10_fixture_names_doc_mutants():
    """@claim C-INFRA-10 · self-check: the fixture names the doc's B_f mutants in order; every case is well formed."""
    fixture_names_doc_mutants("C-INFRA-10")


# ---- C-INFRA-11 · --resume-only writes nothing ----------------------------------------------------------------------
@pytest.mark.parametrize("key", case_params("C-INFRA-11"))
def test_C_INFRA_11_resume_only(key, tmp_path):
    """@claim C-INFRA-11 · --resume-only writes nothing and calls nothing: one fixture case against the real IG."""
    live_case("C-INFRA-11", key, tmp_path)


def test_C_INFRA_11_sample_reads_cases(trees, tmp_path):
    """@claim C-INFRA-11 · self-check: the sample passes every case, and each doctored answer or oracle reads red."""
    sample_reads_cases("C-INFRA-11", trees, tmp_path)


@pytest.mark.parametrize("bf_name,variant,rows", mutant_params("C-INFRA-11"))
def test_C_INFRA_11_mutants_read_red(bf_name, variant, rows, trees, tmp_path):
    """@claim C-INFRA-11 · self-check: each B_f mutant, applied to the sample, reads red on its rows."""
    mutants_read_red("C-INFRA-11", bf_name, variant, rows, trees, tmp_path)


def test_C_INFRA_11_null_target_reads_red(trees, tmp_path):
    """@claim C-INFRA-11 · self-check (R18 null-target): an IG that prints nothing reads red on every case."""
    null_target_reads_red("C-INFRA-11", trees, tmp_path)


def test_C_INFRA_11_fixture_names_doc_mutants():
    """@claim C-INFRA-11 · self-check: the fixture names the doc's B_f mutants in order; every case is well formed."""
    fixture_names_doc_mutants("C-INFRA-11")


# ---- C-INFRA-12 · an answer that cannot lie -------------------------------------------------------------------------
@pytest.mark.parametrize("key", case_params("C-INFRA-12"))
def test_C_INFRA_12_answer_cannot_lie(key, tmp_path):
    """@claim C-INFRA-12 · one stdout line, KEYS_IG, exit = rc, ok and error agree: one fixture case against the real IG."""
    live_case("C-INFRA-12", key, tmp_path)


def test_C_INFRA_12_sample_reads_cases(trees, tmp_path):
    """@claim C-INFRA-12 · self-check: the sample passes every case, and each doctored answer or oracle reads red."""
    sample_reads_cases("C-INFRA-12", trees, tmp_path)


@pytest.mark.parametrize("bf_name,variant,rows", mutant_params("C-INFRA-12"))
def test_C_INFRA_12_mutants_read_red(bf_name, variant, rows, trees, tmp_path):
    """@claim C-INFRA-12 · self-check: each B_f mutant and each answer-lie sample reads red on its rows."""
    mutants_read_red("C-INFRA-12", bf_name, variant, rows, trees, tmp_path)


def test_C_INFRA_12_null_target_reads_red(trees, tmp_path):
    """@claim C-INFRA-12 · self-check (R18 null-target): an IG that prints nothing reads red on every case."""
    null_target_reads_red("C-INFRA-12", trees, tmp_path)


def test_C_INFRA_12_fixture_names_doc_mutants():
    """@claim C-INFRA-12 · self-check: the fixture names the doc's B_f mutants in order; every case is well formed."""
    fixture_names_doc_mutants("C-INFRA-12")
