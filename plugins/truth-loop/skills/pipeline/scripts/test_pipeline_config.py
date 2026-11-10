"""Tests for pipeline_config.py (build step 5). Each test cites its claim id (docs/specs/pipeline-config-claims.md).

Claims C-CFG-01..10. Target: skills/pipeline/scripts/pipeline_config.py. The script does not exist yet, so
every test here fails today (a missing target = FAIL, never skip); they pass only once every claim holds.

Oracles come from this file, the fixtures and ledger.py (hashes recomputed from the bytes on disk, R17),
never from the checker's own output. The checker runs as a subprocess under `python3 -I`; every ledger
lives in a temp dir; stdlib + pytest only.

Fixture shape (fixtures/known-bad/<claim id>.json, one file per claim C-CFG-01..10, claims doc §0.9):
{"claim", "base": "H0", "variants", "why"}.
Each variant = H0 plus one change:
  config_toml (full text) | config_edits [{old, new}] (anchors verbatim from the example, exactly one hit each)
  files_create [{file, text}] | append {file, text} | delete [paths] | no_ledger | ledger_rows [...] (replaces
  the 12 H0 rows) | ledger_append [...] | ledger_item {stage, checker, text, close?} (close true = closed through
  ledger.py) | jsonl_raw_append [records] | jsonl_text_append "raw text" (a line the replay must refuse)
  db_raw_insert [rows] | config_arg "missing"|"dir" | tree_identical | compare_runs
  kind "static" + plant {line_no, text} + expect_violation (the static rule's own mutant).
Expectations: expect_exit, expect_codes (the exact multiset), expect_findings (partial dicts; a key ending in
"~" means substring), expect_finding_keys, expect_verdicts, expect_report {dotted.path: value},
expect_reason_contains, expect_proof_verdicts (one of PROOF_VERDICTS, or "!<verdict>"), expect_proofs_listed,
stale_hash_files, expect_moves_contains, expect_count_sums, skip_enumeration.
Proof verdicts (claims §0.4): pass | missing | failed | stale | open | unknown.
"""
import json
import math
import os
import re
import shutil
import sqlite3
import subprocess
import sys
import tomllib

import pytest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import ledger  # noqa: E402

SCRIPT = os.path.join(HERE, "pipeline_config.py")
PLUGIN = os.path.abspath(os.path.join(HERE, "..", "..", ".."))
FIX = os.path.join(PLUGIN, "fixtures", "known-bad")
EXAMPLE = os.path.join(PLUGIN, "docs", "pipeline-config.example.toml")

SCHEMA_ID = "truth-pipeline-config/1"
SLUG = "my-repo"
CI_FILES = [".github/workflows/ci.yml", "ci/shard-plan.json", "ci/merge-check.sh"]
RD_FILES = [".github/workflows/realdata.yml", "infra/realdata/main.tf", "infra/realdata/allowlist.txt", "infra/realdata/ami.txt"]
CI_PROOFS = ["lint-workflow", "red-canary", "shard-missing", "coverage-gap", "empty-sample", "equality-x3"]
RD_PROOFS = ["egress", "imds", "inbound", "destroy", "leak-planted", "leak-mutant"]
H0_FILES = CI_FILES + RD_FILES
H0_ROWS = ([{"slug": SLUG, "stage": "infra:ci", "checker": p, "status": "pass", "inputs": CI_FILES} for p in CI_PROOFS]
           + [{"slug": SLUG, "stage": "infra:realdata", "checker": p, "status": "pass", "inputs": RD_FILES} for p in RD_PROOFS])
H0_VERDICTS = {"codebase.A": "pass", "codebase.B": "pass", "codebase.C": "advisory", "nightly.A": "pass", "nightly.B": "pass",
               "nightly.C": "pass", "release.A": "pass", "release.B": "pass", "release.C": "pass"}
H0_COUNTS = {"gates": 3, "mappings": 9, "pass": 8, "advisory": 1, "fail": 0, "unknown": 0, "findings": 0}
H0_USED_BY = {"ci": ["codebase.A", "codebase.B", "nightly.B", "nightly.C", "release.B", "release.C"],
              "realdata": ["nightly.A", "release.A"], "local": ["codebase.C"]}
VERDICTS = {"pass", "advisory", "fail", "unknown"}
PROOF_VERDICTS = {"pass", "missing", "failed", "stale", "open", "unknown"}
MOVE_KEYS = {"layer", "from", "to", "direction", "decision"}
COUNT_KEYS = ["gates", "mappings", "pass", "advisory", "fail", "unknown", "findings"]
REPORT_KEYS = ["ok", "exit", "schema", "repo", "config", "ledger", "runners", "gates", "tier_moves", "counts", "findings", "reason"]
RUNNER_KEYS = ["kind", "data", "used_by", "files", "current_hash", "proofs", "proven"]
PROOF_KEYS = ["verdict", "gate_id", "status", "input_hash", "at"]
MISSING_TARGET = (f"target missing: {SCRIPT} — build step 5 (pipeline_config.py) is not built yet; "
                  "a missing target = FAIL, never skip")

# the static rule of C-CFG-08 (1): no sqlite3, no SQL text, the ledger only through ledger.py
SQLITE_RE = re.compile(r"(^|[^\w])(import\s+sqlite3\b|from\s+sqlite3\s+import\b|sqlite3\.|__import__\(\s*['\"]sqlite3|import_module\(\s*['\"]sqlite3)")
SQL_RE = re.compile(r"(?i)\b(select\s+(\*|count\(\*\)|\w+(\s*,\s*\w+)*)\s+from\s+\w+|insert\s+into\s+\w+|create\s+table\b|update\s+\w+\s+set\b|delete\s+from\s+\w+)")
LEDGER_REF_RE = re.compile(r"^\s*(import\s+ledger\b|from\s+ledger\s+import\b)", re.M)


# ---- fixtures and the H0 harness (§0.8) -----------------------------------------------------------
def fixture(cid):
    with open(os.path.join(FIX, f"{cid}.json"), encoding="utf-8") as f:
        fx = json.load(f)
    assert fx["claim"] == cid and fx["base"] == "H0" and fx["variants"], cid
    return fx


def variants(cid, kind="run"):
    return [v for v in fixture(cid)["variants"] if v.get("kind", "run") == kind]


def example_text():
    with open(EXAMPLE, encoding="utf-8") as f:
        return f.read()


def write(root, rel, text):
    full = os.path.join(root, rel)
    os.makedirs(os.path.dirname(full), exist_ok=True)
    with open(full, "w", encoding="utf-8") as f:
        f.write(text)


def resolve_placeholders(repo, obj):
    """{"@input_hash": files} -> the digest ledger.py computes from disk; {"@inputs": files} -> its rows json."""
    if isinstance(obj, dict):
        if list(obj) == ["@input_hash"]:
            return ledger.input_hash(repo, obj["@input_hash"])[0]
        if list(obj) == ["@inputs"]:
            return json.dumps(ledger.input_hash(repo, obj["@inputs"])[1])
        return {k: resolve_placeholders(repo, x) for k, x in obj.items()}
    return obj


def build_repo(repo, v=None):
    """H0 plus the variant's one change. Returns ({(stage, checker): [gate recs]}, config text).

    Order matters: rows go in through ledger.py while the files hold their H0 bytes; append/delete come after,
    so a proof row keeps the old hash and only the disk changes (the stale case)."""
    v = v or {}
    os.makedirs(os.path.join(repo, ".truth"))
    text = v.get("config_toml", example_text())
    for e in v.get("config_edits", []):
        assert text.count(e["old"]) == 1, f"anchor must occur exactly once in the example: {e['old']!r}"
        text = text.replace(e["old"], e["new"])
    write(repo, ".truth/pipeline.toml", text)
    for i, rel in enumerate(H0_FILES, 1):
        write(repo, rel, f"line {i}\n")
    for fc in v.get("files_create", []):
        write(repo, fc["file"], fc["text"])
    recs = {}
    if not v.get("no_ledger"):
        L = ledger.Ledger(repo)
        for row in list(v.get("ledger_rows", H0_ROWS)) + list(v.get("ledger_append", [])):
            rec = L.gate(row["slug"], row["stage"], row["checker"], row["status"], row["inputs"])
            recs.setdefault((row["stage"], row["checker"]), []).append(rec)
        if "ledger_item" in v:
            it = v["ledger_item"]
            item = L.item(SLUG, recs[(it["stage"], it["checker"])][-1]["id"], it["text"])
            if it.get("close"):
                L.close_item(item["id"], "reviewer")
        L.db.close()
    if "append" in v:
        with open(os.path.join(repo, v["append"]["file"]), "a", encoding="utf-8") as f:
            f.write(v["append"]["text"])
    for rel in v.get("delete", []):
        os.remove(os.path.join(repo, rel))
    for rec in v.get("jsonl_raw_append", []):
        with open(os.path.join(repo, ".truth", "ledger.jsonl"), "a", encoding="utf-8") as f:
            f.write(json.dumps(resolve_placeholders(repo, rec), sort_keys=True) + "\n")
    if "jsonl_text_append" in v:  # raw text, not a record: Ledger.rebuild() must refuse it
        with open(os.path.join(repo, ".truth", "ledger.jsonl"), "a", encoding="utf-8") as f:
            f.write(v["jsonl_text_append"])
    for row in v.get("db_raw_insert", []):  # a row the db holds and the jsonl never saw: it must not count
        digest, rows = ledger.input_hash(repo, row["inputs"])
        db = sqlite3.connect(os.path.join(repo, ".truth", "ledger.db"))
        db.execute("INSERT INTO gate (slug, stage, checker, status, input_hash, inputs, report, model, at) VALUES (?,?,?,?,?,?,?,?,?)",
                   (row["slug"], row["stage"], row["checker"], row["status"], digest, json.dumps(rows), None, None, "2026-01-01T00:00:00"))
        db.commit()
        db.close()
    return recs, text


def config_path(repo, v, tmp):
    arg = v.get("config_arg")
    if arg is None:
        return None
    if arg == "missing":
        return os.path.join(tmp, "nope", "pipeline.toml")
    if arg == "dir":
        return os.path.join(repo, "ci")
    raise ValueError(arg)


def snapshot(root):
    """Every path under root with its sha256 (dirs and links marked), observed by the test, not the checker."""
    out = {}
    for d, dirs, files in os.walk(root, followlinks=False):
        rel_d = os.path.relpath(d, root)
        out[rel_d] = "dir"
        for fn in dirs:
            if os.path.islink(os.path.join(d, fn)):
                out[os.path.relpath(os.path.join(d, fn), root)] = "link"
        for fn in files:
            full = os.path.join(d, fn)
            out[os.path.relpath(full, root)] = "link" if os.path.islink(full) else ledger.sha256_file(full)
    return out


# ---- running the checker and reading its report -----------------------------------------------------
def run_checker(repo, config=None, env=None):
    assert os.path.isfile(SCRIPT), MISSING_TARGET
    cmd = [sys.executable, "-I", SCRIPT, "--repo", repo]
    if config is not None:
        cmd += ["--config", config]
    p = subprocess.run(cmd, capture_output=True, text=True, env=env, cwd=os.path.dirname(repo))
    try:
        rep = json.loads(p.stdout)
    except ValueError:
        rep = None
    if not isinstance(rep, dict):
        pytest.fail(f"stdout must hold exactly one JSON object on every exit (exit {p.returncode})\n"
                    f"--- stdout ---\n{p.stdout}\n--- stderr ---\n{p.stderr}")
    return p.returncode, rep, p.stdout


def get_path(rep, dotted):
    cur = rep
    for part in dotted.split("."):
        assert isinstance(cur, dict) and part in cur, f"{dotted}: {part!r} absent from the report"
        cur = cur[part]
    return cur


def matches(partial, fnd):
    for k, want in partial.items():
        if k.endswith("~"):
            got = fnd.get(k[:-1])
            if not (isinstance(got, str) and want in got):
                return False
        elif k not in fnd or fnd[k] != want:
            return False
    return True


def assert_findings(findings, partials):
    """Each expected partial matches a distinct finding and no finding stays unmatched (a bijection)."""
    left = list(range(len(findings)))
    for p in partials:
        hits = [i for i in left if matches(p, findings[i])]
        assert hits, f"no finding matches {p}\nfindings: {json.dumps(findings, indent=1)}"
        left.remove(hits[0])
    assert not left, f"unexpected findings: {[findings[i] for i in left]}"


def check_shape(code, rep):
    """§0.4 on every exit: ok ⇔ exit 0, integer counts that sum, the verdict vocabulary, findings in order."""
    missing = [k for k in REPORT_KEYS if k not in rep]
    assert not missing, f"report lacks {missing}"
    assert rep["exit"] == code, (rep["exit"], code)
    assert rep["ok"] is (code == 0), (rep["ok"], code)
    assert rep["schema"] == SCHEMA_ID, rep["schema"]
    assert isinstance(rep["repo"], str) and os.path.isabs(rep["repo"]), rep["repo"]
    assert isinstance(rep["config"], str) and os.path.isabs(rep["config"]), rep["config"]
    led = rep["ledger"]
    assert isinstance(led, dict) and set(led) >= {"jsonl", "present", "gate_rows"}, led
    assert isinstance(led["present"], bool), led
    assert led["gate_rows"] is None or (isinstance(led["gate_rows"], int) and not isinstance(led["gate_rows"], bool)), led
    counts = rep["counts"]
    assert isinstance(counts, dict) and sorted(counts) == sorted(COUNT_KEYS), counts
    for k, val in counts.items():  # integers only: no ratio, no percentage, no bool
        assert isinstance(val, int) and not isinstance(val, bool), (k, val)
    gates, runners, findings = rep["gates"], rep["runners"], rep["findings"]
    assert isinstance(gates, dict) and isinstance(runners, dict) and isinstance(findings, list)
    assert counts["gates"] == len(gates), (counts["gates"], sorted(gates))
    n_map, tally = 0, {k: 0 for k in VERDICTS}
    for g, tiers in gates.items():
        assert isinstance(tiers, dict) and set(tiers) <= {"A", "B", "C"}, (g, tiers)
        for t, m in tiers.items():
            assert isinstance(m, dict) and set(m) >= {"runner", "verdict", "findings"}, (g, t, m)
            assert m["verdict"] in VERDICTS, (g, t, m["verdict"])
            assert isinstance(m["findings"], list), (g, t, m)
            tally[m["verdict"]] += 1
            n_map += 1
    assert counts["mappings"] == n_map, (counts, n_map)
    for k in VERDICTS:
        assert counts[k] == tally[k], (k, counts, tally)
    assert counts["pass"] + counts["advisory"] + counts["fail"] + counts["unknown"] == counts["mappings"], counts
    assert counts["findings"] == len(findings), (counts["findings"], len(findings))
    for r, info in runners.items():
        assert isinstance(info, dict) and set(info) >= set(RUNNER_KEYS), (r, info)
        assert isinstance(info["used_by"], list) and isinstance(info["files"], list) and isinstance(info["proofs"], dict), (r, info)
        assert info["proven"] in (True, False, None), (r, info["proven"])
        for p, st in info["proofs"].items():
            assert isinstance(st, dict) and set(st) >= set(PROOF_KEYS), (r, p, st)
            assert st["verdict"] in PROOF_VERDICTS, (r, p, st["verdict"])
        if info["kind"] == "local":  # proves itself by nothing: no proof read, proven null (Q2)
            assert info["proofs"] == {} and info["proven"] is None, (r, info)
        if info["proven"] is True:  # proven = at least one proof and every proof verdict pass (C-CFG-05)
            assert info["proofs"] and all(st["verdict"] == "pass" for st in info["proofs"].values()), (r, info["proofs"])
    for g, tiers in gates.items():  # the verdict ties to the runner's state (§0.3), never to "no finding" alone
        for t, m in tiers.items():
            info = runners.get(m["runner"]) if isinstance(m["runner"], str) else None
            if m["verdict"] == "pass":
                assert m["findings"] == [] and info is not None and info["proven"] is True, (g, t, m, info)
            elif m["verdict"] == "advisory":
                assert t != "A" and m["findings"] == [] and info is not None and info["kind"] == "local", (g, t, m, info)
            elif m["verdict"] == "fail":
                assert m["findings"], f"{g}.{t} reads fail with no finding code that drove it"
            else:
                assert m["findings"] == [], (g, t, m)
    for fnd in findings:
        assert isinstance(fnd, dict), fnd
        assert isinstance(fnd.get("code"), str) and isinstance(fnd.get("path"), str) and isinstance(fnd.get("message"), str), fnd
    keys = [(f["path"], f["code"], f.get("proof") or "") for f in findings]
    assert keys == sorted(keys), f"findings must sort by (path, code, proof): {keys}"
    tm = rep["tier_moves"]
    assert isinstance(tm, dict) and isinstance(tm.get("checked"), bool), tm
    if tm["checked"]:
        assert isinstance(tm.get("moves"), list), tm
        for mv in tm["moves"]:
            assert isinstance(mv, dict) and set(mv) == MOVE_KEYS and mv["direction"] in ("up", "down", "new"), mv
        ud = tm.get("unused_decisions")
        assert isinstance(ud, list) and all(isinstance(i, int) and not isinstance(i, bool) for i in ud), tm
    else:
        assert isinstance(tm.get("reason"), str), tm
    if code == 0:
        assert findings == [] and counts["unknown"] == 0 and counts["mappings"] >= 1, counts
        assert rep["reason"] is None, rep["reason"]
    elif code == 1:
        assert findings, "exit 1 needs at least one finding"
    elif code == 2:
        assert findings == [] and (counts["mappings"] == 0 or counts["unknown"] > 0), counts
        assert isinstance(rep["reason"], str) and rep["reason"].strip(), rep["reason"]
    else:
        pytest.fail(f"exit code {code} outside 0/1/2")


def check_paths(rep, repo, config):
    want_cfg = config or os.path.join(repo, ".truth", "pipeline.toml")
    assert os.path.realpath(rep["repo"]) == os.path.realpath(repo), (rep["repo"], repo)
    assert os.path.realpath(rep["config"]) == os.path.realpath(want_cfg), (rep["config"], want_cfg)
    want_jsonl = os.path.join(repo, ".truth", "ledger.jsonl")
    assert os.path.realpath(rep["ledger"]["jsonl"]) == os.path.realpath(want_jsonl), (rep["ledger"]["jsonl"], want_jsonl)


def enumeration(rep, config_text):
    """R9/R10: every gate × tier and every runner the config defines shows in the report; proof names from the config."""
    try:
        cfg = tomllib.loads(config_text)
    except tomllib.TOMLDecodeError:
        return
    gates = cfg.get("gates") if isinstance(cfg.get("gates"), dict) else {}
    want = {}
    for g, tiers in gates.items():
        if isinstance(tiers, dict):
            for t in ("A", "B", "C"):
                if isinstance(tiers.get(t), str):
                    want[(g, t)] = tiers[t]
    assert set(rep["gates"]) == set(gates), (sorted(rep["gates"]), sorted(gates))
    for (g, t), r in want.items():
        assert t in rep["gates"][g], f"mapping {g}.{t} absent from the report"
        assert rep["gates"][g][t]["runner"] == r, (g, t, rep["gates"][g][t], r)
    runners = cfg.get("runners") if isinstance(cfg.get("runners"), dict) else {}
    for r, tbl in runners.items():
        if not isinstance(tbl, dict):
            continue
        assert r in rep["runners"], f"runner {r} absent from the report"
        info = rep["runners"][r]
        used = sorted(f"{g}.{t}" for (g, t), name in want.items() if name == r)
        assert sorted(info["used_by"]) == used and len(info["used_by"]) == len(used), (r, info["used_by"], used)
        proof = tbl.get("proof")
        if tbl.get("kind") in ("ci-hosted", "self-hosted-ephemeral") and isinstance(proof, list) and all(isinstance(p, str) for p in proof):
            assert sorted(info["proofs"]) == sorted(set(proof)), (r, sorted(info["proofs"]), proof)


def static_violations(path):
    with open(path, encoding="utf-8") as f:
        src = f.read()
    out = [f"sqlite3 use: {m.group(2)!r}" for m in SQLITE_RE.finditer(src)]
    out += [f"SQL text: {m.group(0)!r}" for m in SQL_RE.finditer(src)]
    if not LEDGER_REF_RE.search(src) and "ledger.py" not in src:
        out.append("no reference to ledger.py (import ledger / from ledger import / its CLI)")
    return out


def run_variant(tmp, cid, v):
    """One known-bad variant: H0 must pass first (§4 loophole 11), then the change must turn the exact codes red."""
    h0 = os.path.join(tmp, "h0")
    build_repo(h0)
    code, rep, _ = run_checker(h0)
    assert code == 0 and rep.get("ok") is True, (f"H0 must pass before variant {cid}/{v['name']} can say NO: exit {code}, "
                                                 f"findings {[f.get('code') for f in rep.get('findings', [])]}, reason {rep.get('reason')}")
    repo = os.path.join(tmp, "repo")
    recs, text = build_repo(repo, v)
    config = config_path(repo, v, tmp)
    before = snapshot(repo) if v.get("tree_identical") else None
    code, rep, out = run_checker(repo, config)
    if v.get("compare_runs"):
        home = os.path.join(tmp, "home")
        os.makedirs(home)
        code2, _, out2 = run_checker(repo, config, env={"PATH": os.environ.get("PATH", ""), "HOME": home})
        assert (code2, out2) == (code, out), "two runs on identical inputs must print identical stdout and exit"
    if before is not None:
        after = snapshot(repo)
        assert after == before, f"the run changed the repo tree: {sorted(set(after) ^ set(before)) or 'bytes differ'}"
    check_shape(code, rep)
    check_paths(rep, repo, config)
    assert code == v["expect_exit"], (f"exit {code} != {v['expect_exit']}; codes {[f['code'] for f in rep['findings']]}; "
                                      f"reason {rep.get('reason')}")
    codes = sorted(f["code"] for f in rep["findings"])
    assert codes == sorted(v["expect_codes"]), (codes, sorted(v["expect_codes"]))
    if "expect_findings" in v:
        assert_findings(rep["findings"], v["expect_findings"])
    for code_name, keys in v.get("expect_finding_keys", {}).items():
        hits = [f for f in rep["findings"] if f["code"] == code_name]
        assert hits, code_name
        for f in hits:
            missing = [k for k in keys if k not in f]
            assert not missing, (code_name, missing, f)
    for m, verdict in v.get("expect_verdicts", {}).items():
        g, t = m.split(".")
        assert rep["gates"][g][t]["verdict"] == verdict, (m, rep["gates"][g][t], verdict)
    for dotted, want in v.get("expect_report", {}).items():
        got = get_path(rep, dotted)
        assert got == want, (dotted, got, want)
    if "expect_reason_contains" in v:
        assert isinstance(rep["reason"], str) and v["expect_reason_contains"] in rep["reason"], rep["reason"]
    for r, names in v.get("expect_proofs_listed", {}).items():
        assert sorted(rep["runners"][r]["proofs"]) == sorted(names), (r, sorted(rep["runners"][r]["proofs"]), names)
    for r, per in v.get("expect_proof_verdicts", {}).items():
        for p, want in per.items():
            got = rep["runners"][r]["proofs"][p]["verdict"]
            if want.startswith("!"):
                assert got != want[1:], (r, p, got)
            else:
                assert got == want, (r, p, got, want)
    for r, files in v.get("stale_hash_files", {}).items():
        H = ledger.input_hash(repo, files)[0]  # recomputed by the test from disk, after the change (R17)
        assert rep["runners"][r]["current_hash"] == H, (r, rep["runners"][r]["current_hash"], H)
        stale = [f for f in rep["findings"] if f["code"] == "PROOF_STALE" and f.get("runner") == r]
        assert stale, f"no PROOF_STALE on runner {r}"
        for f in stale:
            rec = recs[("infra:" + r, f["proof"])][-1]
            assert f["current_hash"] == H and f["proof_hash"] != H, f
            assert f["proof_hash"] == rec["input_hash"] and f["gate_id"] == rec["id"], (f, rec)
    for want in v.get("expect_moves_contains", []):
        moves = rep["tier_moves"].get("moves") or []
        assert any(all(m.get(k) == val for k, val in want.items()) for m in moves), (want, moves)
    for s in v.get("expect_count_sums", []):
        assert sum(rep["counts"][k] for k in s["keys"]) == s["total"], (s, rep["counts"])
    if not v.get("skip_enumeration"):
        enumeration(rep, text)


# ---- H0: the known-good harness, asserted first (§0.8) ---------------------------------------------
def test_C_CFG_10_h0_exit_0_report_enumerates_every_gate_runner_and_proof(tmp_path):
    """@claim C-CFG-10 — H0 exits 0 with ok true; the report lists 3 gates × 3 tiers, 3 runners, 12 proofs and counts that sum."""
    repo = str(tmp_path / "repo")
    recs, text = build_repo(repo)
    code, rep, _ = run_checker(repo)
    check_shape(code, rep)
    check_paths(rep, repo, None)
    assert code == 0 and rep["ok"] is True, (code, rep["findings"], rep["reason"])
    assert rep["counts"] == H0_COUNTS, rep["counts"]
    assert rep["ledger"]["present"] is True and rep["ledger"]["gate_rows"] == 12, rep["ledger"]
    cfg = tomllib.loads(text)
    assert set(rep["gates"]) == {"codebase", "nightly", "release"}, sorted(rep["gates"])
    for g, tiers in cfg["gates"].items():
        for t in "ABC":
            m = rep["gates"][g][t]
            assert m["runner"] == tiers[t] and m["verdict"] == H0_VERDICTS[f"{g}.{t}"] and m["findings"] == [], (g, t, m)
    assert set(rep["runners"]) == {"ci", "realdata", "local"}, sorted(rep["runners"])
    for r, files, proofs in (("ci", CI_FILES, CI_PROOFS), ("realdata", RD_FILES, RD_PROOFS)):
        info = rep["runners"][r]
        assert info["kind"] == cfg["runners"][r]["kind"] and info["data"] == cfg["runners"][r]["data"], (r, info)
        assert sorted(info["used_by"]) == H0_USED_BY[r] and len(info["used_by"]) == len(H0_USED_BY[r]), (r, info["used_by"])
        assert info["files"] == sorted(files), (r, info["files"])
        H = ledger.input_hash(repo, files)[0]
        assert info["current_hash"] == H, (r, info["current_hash"], H)
        assert sorted(info["proofs"]) == sorted(proofs), (r, sorted(info["proofs"]))
        for p in proofs:
            rec = recs[(f"infra:{r}", p)][-1]
            st = info["proofs"][p]
            assert st["verdict"] == "pass" and st["status"] == "pass", (r, p, st)
            assert st["gate_id"] == rec["id"] and st["input_hash"] == rec["input_hash"] == H, (r, p, st, rec)
            assert st["at"] == rec["at"], (r, p, st["at"], rec["at"])  # copied from the row: the checker keeps no clock
        assert info["proven"] is True, (r, info)
    local = rep["runners"]["local"]
    assert local["kind"] == "local" and local["data"] == "synthetic", local
    assert local["used_by"] == ["codebase.C"] and local["files"] == [], local
    assert local["current_hash"] is None and local["proofs"] == {} and local["proven"] is None, local
    assert rep["findings"] == [] and rep["reason"] is None
    enumeration(rep, text)


def test_C_CFG_05_proof_hash_follows_the_bytes_on_disk_not_the_row_or_the_clock(tmp_path):
    """@claim C-CFG-05 — H0 passes at the disk hash; one appended byte turns every ci proof stale; the same bytes restored pass again."""
    repo = str(tmp_path / "repo")
    recs, _ = build_repo(repo)
    H0_hash = ledger.input_hash(repo, CI_FILES)[0]
    code, rep, _ = run_checker(repo)
    check_shape(code, rep)
    assert code == 0 and rep["runners"]["ci"]["current_hash"] == H0_hash and rep["runners"]["ci"]["proven"] is True, rep["runners"]["ci"]
    for p in CI_PROOFS:
        assert rep["runners"]["ci"]["proofs"][p]["input_hash"] == H0_hash == recs[("infra:ci", p)][-1]["input_hash"], p
    merge = os.path.join(repo, "ci", "merge-check.sh")
    with open(merge, "a", encoding="utf-8") as f:
        f.write("x")
    changed = ledger.input_hash(repo, CI_FILES)[0]
    assert changed != H0_hash  # the oracle itself moved; a checker comparing the row to itself would not notice
    code, rep, _ = run_checker(repo)
    check_shape(code, rep)
    assert code == 1 and sorted(f["code"] for f in rep["findings"]) == ["PROOF_STALE"] * 6, [f["code"] for f in rep["findings"]]
    assert rep["runners"]["ci"]["current_hash"] == changed and rep["runners"]["ci"]["proven"] is False
    for f in rep["findings"]:
        assert f["current_hash"] == changed and f["proof_hash"] == H0_hash and f["path"] == "runners.ci", f
    for m in H0_USED_BY["ci"]:
        g, t = m.split(".")
        assert rep["gates"][g][t]["verdict"] == "fail", (m, rep["gates"][g][t])
    with open(merge, "w", encoding="utf-8") as f:  # same bytes as H0, new mtime
        f.write("line 3\n")
    assert ledger.input_hash(repo, CI_FILES)[0] == H0_hash
    code, rep, _ = run_checker(repo)
    check_shape(code, rep)
    assert code == 0 and rep["runners"]["ci"]["proven"] is True and rep["counts"] == H0_COUNTS, (code, rep["findings"], rep["counts"])


def test_C_CFG_05_unused_runner_reported_with_empty_used_by_and_no_finding(tmp_path):
    """@claim C-CFG-05 — a runner no mapping names gets its proof status reported (used_by []) and raises no finding."""
    repo = str(tmp_path / "repo")
    extra = ('\n[runners.runner-a]\nkind = "ci-hosted"\ndata = "synthetic"\n'
             'workflow = ".github/workflows/ci.yml"\nproof = ["red-canary"]\n')
    _, text = build_repo(repo, {"config_toml": example_text() + extra})
    code, rep, _ = run_checker(repo)
    check_shape(code, rep)
    assert code == 0 and rep["counts"] == H0_COUNTS, (code, rep["findings"], rep["counts"])
    info = rep["runners"]["runner-a"]
    assert info["used_by"] == [] and sorted(info["proofs"]) == ["red-canary"], info
    # no row exists for (my-repo, infra:runner-a, red-canary): the proof reads missing, so proven reads false, still no finding
    assert info["proofs"]["red-canary"]["verdict"] == "missing" and info["proofs"]["red-canary"]["gate_id"] is None, info["proofs"]
    assert info["proven"] is False, info
    enumeration(rep, text)


def test_C_CFG_03_unused_runner_still_checked_for_its_kind(tmp_path):
    """@claim C-CFG-03 — every runner table gets the kind rule, used by a mapping or not: kind "hosted" on an unused runner exits 1."""
    repo = str(tmp_path / "repo")
    extra = ('\n[runners.runner-a]\nkind = "hosted"\ndata = "synthetic"\n'
             'workflow = ".github/workflows/ci.yml"\nproof = ["red-canary"]\n')
    _, text = build_repo(repo, {"config_toml": example_text() + extra})
    code, rep, _ = run_checker(repo)
    check_shape(code, rep)
    assert code == 1, (code, rep["findings"], rep["reason"])
    assert_findings(rep["findings"], [{"code": "UNKNOWN_KIND", "path": "runners.runner-a.kind", "got": "hosted"}])
    for m, verdict in H0_VERDICTS.items():  # the nine H0 mappings keep their verdicts
        g, t = m.split(".")
        assert rep["gates"][g][t]["verdict"] == verdict, (m, rep["gates"][g][t])
    assert rep["counts"] == {**H0_COUNTS, "findings": 1}, rep["counts"]
    enumeration(rep, text)


def test_C_CFG_06_h0_local_tier_c_reads_advisory_never_pass(tmp_path):
    """@claim C-CFG-06 — in H0 the local runner on codebase.C reads advisory, counts.advisory == 1, counts.pass == 8, proven null."""
    repo = str(tmp_path / "repo")
    build_repo(repo)
    code, rep, _ = run_checker(repo)
    check_shape(code, rep)
    assert code == 0, (code, rep["findings"], rep["reason"])
    assert rep["gates"]["codebase"]["C"] == {**rep["gates"]["codebase"]["C"], "runner": "local", "verdict": "advisory", "findings": []}
    assert rep["counts"]["advisory"] == 1 and rep["counts"]["pass"] == 8, rep["counts"]
    assert rep["runners"]["local"]["proven"] is None, rep["runners"]["local"]
    assert "pass" not in {rep["gates"]["codebase"]["C"]["verdict"]}


def test_C_CFG_07_h0_without_previous_tiers_reports_checked_false(tmp_path):
    """@claim C-CFG-07 — with no previous_tiers the report says tier_moves checked false with its reason, never checked true with zero moves."""
    repo = str(tmp_path / "repo")
    build_repo(repo)
    code, rep, _ = run_checker(repo)
    check_shape(code, rep)
    assert code == 0, (code, rep["findings"], rep["reason"])
    assert rep["tier_moves"] == {"checked": False, "reason": "no previous_tiers"}, rep["tier_moves"]


def test_C_CFG_07_previous_tiers_equal_to_tiers_checked_true_zero_moves(tmp_path):
    """@claim C-CFG-07 — previous_tiers equal to tiers: checked true, zero moves, exit 0."""
    repo = str(tmp_path / "repo")
    tiers_line = 'tiers = { A = ["core"], B = ["collection"], C = ["interfaces"] }\n'
    prev_line = 'previous_tiers = { A = ["core"], B = ["collection"], C = ["interfaces"] }\n'
    _, text = build_repo(repo, {"config_edits": [{"old": tiers_line, "new": tiers_line + prev_line}]})
    code, rep, _ = run_checker(repo)
    check_shape(code, rep)
    assert code == 0 and rep["counts"] == H0_COUNTS, (code, rep["findings"], rep["reason"])
    assert rep["tier_moves"]["checked"] is True and rep["tier_moves"]["moves"] == [], rep["tier_moves"]
    assert rep["tier_moves"]["unused_decisions"] == [], rep["tier_moves"]
    enumeration(rep, text)


def test_C_CFG_08_h0_run_writes_nothing_under_repo(tmp_path):
    """@claim C-CFG-08 — the tree under --repo and beside --config reads byte-identical after a run; a repo without .truth/ gets none."""
    repo = str(tmp_path / "repo")
    build_repo(repo)
    before = snapshot(repo)
    code, rep, _ = run_checker(repo)
    check_shape(code, rep)
    assert code == 0, (code, rep["findings"], rep["reason"])
    after = snapshot(repo)
    assert after == before, f"the run changed the repo tree: {sorted(set(after) ^ set(before)) or 'bytes differ'}"
    # a bare repo: runner files only, the config beside it in another directory, no .truth/ anywhere
    bare = str(tmp_path / "bare")
    os.makedirs(bare)
    for i, rel in enumerate(H0_FILES, 1):
        write(bare, rel, f"line {i}\n")
    cfg_dir = str(tmp_path / "cfg")
    cfg = os.path.join(cfg_dir, "pipeline.toml")
    write(cfg_dir, "pipeline.toml", example_text())
    before_bare, before_cfg = snapshot(bare), snapshot(cfg_dir)
    code, rep, _ = run_checker(bare, cfg)
    check_shape(code, rep)
    check_paths(rep, bare, cfg)
    assert code == 2 and rep["ledger"]["present"] is False, (code, rep["ledger"], rep["findings"])
    assert not os.path.exists(os.path.join(bare, ".truth")), "the checker created .truth/ under the repo"
    assert snapshot(bare) == before_bare and snapshot(cfg_dir) == before_cfg


def test_C_CFG_08_source_reads_ledger_only_through_ledger_py():
    """@claim C-CFG-08 — pipeline_config.py imports no sqlite3, holds no SQL text, and reaches the ledger through ledger.py."""
    assert os.path.isfile(SCRIPT), MISSING_TARGET
    assert static_violations(SCRIPT) == []


def test_C_CFG_08_known_bad_static_mutant_import_sqlite3_turns_red(tmp_path):
    """@claim C-CFG-08 — the static rule's own mutant (R18): a copy of the source with `import sqlite3` planted must fail it."""
    assert os.path.isfile(SCRIPT), MISSING_TARGET
    statics = variants("C-CFG-08", kind="static")
    assert statics, "the fixture must carry at least one static variant"
    for v in statics:
        mutant = str(tmp_path / f"{v['name']}.py")
        shutil.copyfile(SCRIPT, mutant)
        with open(mutant, encoding="utf-8") as f:
            lines = f.read().splitlines(keepends=True)
        lines.insert(v["plant"]["line_no"] - 1, v["plant"]["text"] + "\n")
        with open(mutant, "w", encoding="utf-8") as f:
            f.write("".join(lines))
        hits = static_violations(mutant)
        assert any(v["expect_violation"] in h for h in hits), (v["name"], hits)


# ---- known-bad fixtures: every variant of every claim (R6, R10) --------------------------------------
@pytest.mark.parametrize("v", variants("C-CFG-01"), ids=lambda v: v["name"])
def test_C_CFG_01_known_bad(tmp_path, v):
    """@claim C-CFG-01 — an unknown, missing or mistyped key or a foreign schema id reads its exact (code, path); all of them in one run."""
    run_variant(str(tmp_path), "C-CFG-01", v)


@pytest.mark.parametrize("v", variants("C-CFG-02"), ids=lambda v: v["name"])
def test_C_CFG_02_known_bad(tmp_path, v):
    """@claim C-CFG-02 — a mapping onto a runner [runners] never defines reads UNKNOWN_RUNNER on that gate and tier, exit 1."""
    run_variant(str(tmp_path), "C-CFG-02", v)


@pytest.mark.parametrize("v", variants("C-CFG-03"), ids=lambda v: v["name"])
def test_C_CFG_03_known_bad(tmp_path, v):
    """@claim C-CFG-03 — kind takes three byte-exact values and each kind keeps its own required and forbidden keys."""
    run_variant(str(tmp_path), "C-CFG-03", v)


@pytest.mark.parametrize("v", variants("C-CFG-04"), ids=lambda v: v["name"])
def test_C_CFG_04_known_bad(tmp_path, v):
    """@claim C-CFG-04 — data takes synthetic or real; real belongs to the self-hosted-ephemeral runner alone."""
    run_variant(str(tmp_path), "C-CFG-04", v)


@pytest.mark.parametrize("v", variants("C-CFG-05"), ids=lambda v: v["name"])
def test_C_CFG_05_known_bad(tmp_path, v):
    """@claim C-CFG-05 — a stale, missing, failed or open proof row, an empty proof list or a missing runner file reads red on every tier."""
    run_variant(str(tmp_path), "C-CFG-05", v)


@pytest.mark.parametrize("v", variants("C-CFG-06"), ids=lambda v: v["name"])
def test_C_CFG_06_known_bad(tmp_path, v):
    """@claim C-CFG-06 — a tier-A mapping onto a local runner reads ADVISORY_RUNNER with exit 1, ledger or no ledger."""
    run_variant(str(tmp_path), "C-CFG-06", v)


@pytest.mark.parametrize("v", variants("C-CFG-07"), ids=lambda v: v["name"])
def test_C_CFG_07_known_bad(tmp_path, v):
    """@claim C-CFG-07 — a layer moved down or dropped needs a decision record naming that exact move with a non-empty id."""
    run_variant(str(tmp_path), "C-CFG-07", v)


@pytest.mark.parametrize("v", variants("C-CFG-08"), ids=lambda v: v["name"])
def test_C_CFG_08_known_bad(tmp_path, v):
    """@claim C-CFG-08 — the jsonl replay decides (a db-only row never counts), the tree stays byte-identical, two runs print the same."""
    run_variant(str(tmp_path), "C-CFG-08", v)


@pytest.mark.parametrize("v", variants("C-CFG-09"), ids=lambda v: v["name"])
def test_C_CFG_09_known_bad(tmp_path, v):
    """@claim C-CFG-09 — a missing, unparsable or gate-less config, or a mapping with no ledger to read, exits 2 with a reason; findings win."""
    run_variant(str(tmp_path), "C-CFG-09", v)


@pytest.mark.parametrize("v", variants("C-CFG-10"), ids=lambda v: v["name"])
def test_C_CFG_10_known_bad(tmp_path, v):
    """@claim C-CFG-10 — one broken tier anywhere flips ok; every gate, tier, runner and proof name stays listed; counts sum."""
    run_variant(str(tmp_path), "C-CFG-10", v)


# ---- round 2 (gap fill): partial decision records, blank paths, non-finite floats, flag prefixes -----------------
def variant_named(cid, name):
    hits = [v for v in variants(cid) if v["name"] == name]
    assert len(hits) == 1, (cid, name, [v["name"] for v in variants(cid)])
    return hits[0]


def built_config(v):
    """The config a variant builds (the edits build_repo applies), parsed by tomllib: the fixture's own oracle, never the report."""
    text = v.get("config_toml", example_text())
    for e in v.get("config_edits", []):
        assert text.count(e["old"]) == 1, e["old"]
        text = text.replace(e["old"], e["new"])
    return tomllib.loads(text)


def non_finite_leaves(obj, path=""):
    """Dotted paths of every nan / inf / -inf float inside a parsed config or a report."""
    if isinstance(obj, dict):
        return [p for k, x in obj.items() for p in non_finite_leaves(x, f"{path}.{k}" if path else k)]
    if isinstance(obj, list):
        return [p for i, x in enumerate(obj) for p in non_finite_leaves(x, f"{path}[{i}]")]
    return [path] if isinstance(obj, float) and not math.isfinite(obj) else []


def refuse_constant(token):
    pytest.fail(f"stdout holds a bare {token}: RFC 8259 JSON has no NaN/Infinity token; the report must stay strict JSON (§0.1)")


R2_PARTIAL_DECISIONS = {"i_decision_right_layer_right_from_wrong_to": "to",
                        "j_decision_right_from_right_to_other_layer": "layer",
                        "k_decision_right_layer_right_to_wrong_from": "from"}
R2_BLANK_PATHS = {"q_blank_workflow_path_reads_missing_not_absent": ("ci", "workflow"),
                  "r_blank_shards_path_reads_missing_not_absent": ("ci", "shards"),
                  "s_blank_infra_path_reads_missing_not_absent": ("realdata", "infra"),
                  "t_whitespace_only_workflow_path_reads_missing": ("ci", "workflow"),
                  # review (round 2): the fourth path key of §0.5 — optional, yet a present blank names no file
                  "u_blank_merge_path_reads_missing_not_absent": ("ci", "merge")}
R2_NON_FINITE = ["q_schema_nan_reads_schema_id_text_form", "r_schema_neg_inf_reads_schema_id_text_form",
                 "s_tests_command_inf_reads_bad_type_float", "t_runner_shards_inf_reads_bad_type_float"]
R2_FLAG_PREFIXES = {"rep": ["--rep", "{repo}"], "re": ["--re", "{repo}"],
                    "conf_before_repo": ["--conf", "{cfg}", "--repo", "{repo}"],
                    "conf_after_repo": ["--repo", "{repo}", "--conf", "{cfg}"],
                    "conf_equals": ["--repo", "{repo}", "--conf={cfg}"]}


@pytest.mark.parametrize("name", list(R2_PARTIAL_DECISIONS))
def test_C_CFG_07_partial_decision_match_does_not_count(tmp_path, name):
    """@claim C-CFG-07 — a decision record that agrees with the B→C move on two of its three fields (layer, from, to) clears
    nothing: TIER_MOVED_DOWN, unused_decisions [0], the nine mapping verdicts untouched. Each variant breaks a different field."""
    v = variant_named("C-CFG-07", name)
    recs = built_config(v)["project"]["tier_decisions"]
    assert len(recs) == 1 and recs[0]["decision"], recs  # one well-formed record: BAD_VALUE is not what fires here
    move = {"layer": "collection", "from": "B", "to": "C"}
    wrong = [k for k in move if recs[0][k] != move[k]]
    assert wrong == [R2_PARTIAL_DECISIONS[name]], f"the fixture must break exactly the named field: {recs[0]}"
    run_variant(str(tmp_path), "C-CFG-07", v)


def test_C_CFG_07_partial_decision_variants_break_every_field(tmp_path):
    """@claim C-CFG-07 — the three partial-match variants break layer, from and to in turn, so dropping any one term of the
    exact match turns one of them green (mutants drop_layer_term / drop_from_term / drop_to_term).
    Review (round 2): the union alone reads only the fixtures and stayed green with the target deleted (T12 fixture echo);
    the checker now runs on all three, so a match that skips any one field turns this test red."""
    assert os.path.isfile(SCRIPT), MISSING_TARGET
    move = {"layer": "collection", "from": "B", "to": "C"}
    broken = set()
    for name in R2_PARTIAL_DECISIONS:
        rec = built_config(variant_named("C-CFG-07", name))["project"]["tier_decisions"][0]
        broken |= {k for k in move if rec[k] != move[k]}
    assert broken == set(move), broken
    cleared = []
    for name in R2_PARTIAL_DECISIONS:
        repo = str(tmp_path / name / "repo")
        build_repo(repo, variant_named("C-CFG-07", name))
        code, rep, _ = run_checker(repo)
        check_shape(code, rep)
        down = [(f.get("layer"), f.get("from"), f.get("to")) for f in rep["findings"] if f["code"] == "TIER_MOVED_DOWN"]
        tm = rep["tier_moves"]
        if not (code == 1 and down == [("collection", "B", "C")] and tm["checked"] is True
                and [m["decision"] for m in tm["moves"]] == [None] and tm["unused_decisions"] == [0]):
            cleared.append((name, code, down, tm))
    assert cleared == [], f"a decision record off by one field cleared the B→C move: {cleared}"


@pytest.mark.parametrize("name", list(R2_BLANK_PATHS))
def test_C_CFG_05_empty_path_is_missing_and_never_hashed(tmp_path, name):
    """@claim C-CFG-05 — a path key present but blank ('' or whitespace) names no file: RUNNER_FILE_MISSING at runners.<r>.<key>
    with file = the blank value (never MISSING_KEY: the key exists), current_hash null, the blank never listed in files."""
    runner, key = R2_BLANK_PATHS[name]
    v = variant_named("C-CFG-05", name)
    raw = built_config(v)["runners"][runner][key]
    assert isinstance(raw, str) and raw.strip() == "", raw
    run_variant(str(tmp_path), "C-CFG-05", v)
    code, rep, _ = run_checker(os.path.join(str(tmp_path), "repo"))
    assert code == 1, (code, rep["findings"], rep["reason"])
    hits = [(f["path"], f["runner"], f["file"]) for f in rep["findings"] if f["code"] == "RUNNER_FILE_MISSING"]
    assert hits == [(f"runners.{runner}.{key}", runner, raw)], rep["findings"]
    assert "MISSING_KEY" not in {f["code"] for f in rep["findings"]}, rep["findings"]
    info = rep["runners"][runner]
    assert info["current_hash"] is None and info["proven"] is False, info
    assert raw not in info["files"] and all(p.strip() for p in info["files"]), info["files"]
    assert {st["verdict"] for st in info["proofs"].values()} == {"unknown"}, info["proofs"]
    for m in H0_USED_BY[runner]:
        g, t = m.split(".")
        assert rep["gates"][g][t]["verdict"] == "fail", (m, rep["gates"][g][t])


@pytest.mark.parametrize("name", R2_NON_FINITE)
def test_C_CFG_01_non_finite_float_never_reaches_the_report(tmp_path, name):
    """@claim C-CFG-01 — nan / inf / -inf in the config: a string key reads BAD_TYPE (got "float"), schema reads SCHEMA_ID with got
    in text form ("nan", "-inf"); stdout stays strict JSON — no bare NaN or Infinity token (§0.1: exactly one JSON object)."""
    v = variant_named("C-CFG-01", name)
    leaves = non_finite_leaves(built_config(v))
    assert len(leaves) == 1, f"the fixture must plant exactly one non-finite float, found {leaves}"
    run_variant(str(tmp_path), "C-CFG-01", v)
    code, rep, out = run_checker(os.path.join(str(tmp_path), "repo"))
    strict = json.loads(out, parse_constant=refuse_constant)  # Python's json accepts a bare NaN by default; this test does not
    assert code == 1 and strict == rep, (code, out)
    for f in rep["findings"]:
        assert not any(isinstance(x, float) for x in f.values()), f  # got / expected hold text or a type name, never the float


@pytest.mark.parametrize("argv", list(R2_FLAG_PREFIXES.values()), ids=list(R2_FLAG_PREFIXES))
def test_C_CFG_09_cli_abbreviation_refused(tmp_path, argv):
    """@claim C-CFG-09 — a prefix of a flag (--rep, --re, --conf, --conf=) is not the flag: exit 2, one JSON object, ok false,
    reason starting "usage:", nothing checked (zero counts, runners {} and gates {}); the full flags on the same H0 exit 0."""
    assert os.path.isfile(SCRIPT), MISSING_TARGET
    repo = str(tmp_path / "repo")
    build_repo(repo)
    cfg = os.path.join(repo, ".truth", "pipeline.toml")
    full = subprocess.run([sys.executable, "-I", SCRIPT, "--repo", repo, "--config", cfg], capture_output=True, text=True, cwd=str(tmp_path))
    assert full.returncode == 0 and json.loads(full.stdout)["ok"] is True, full.stdout  # the refusal below comes from the spelling alone
    args = [a.format(repo=repo, cfg=cfg) for a in argv]
    p = subprocess.run([sys.executable, "-I", SCRIPT] + args, capture_output=True, text=True, cwd=str(tmp_path))
    try:
        rep = json.loads(p.stdout)
    except ValueError:
        rep = None
    assert isinstance(rep, dict), f"stdout must hold exactly one JSON object on every exit (exit {p.returncode})\n{p.stdout}\n{p.stderr}"
    assert "Traceback" not in p.stderr, p.stderr
    assert p.returncode == 2 and rep["exit"] == 2 and rep["ok"] is False, (p.returncode, rep["exit"], rep["ok"], rep["reason"])
    missing = [k for k in REPORT_KEYS if k not in rep]
    assert not missing, missing
    assert rep["schema"] == SCHEMA_ID, rep["schema"]
    assert isinstance(rep["reason"], str) and rep["reason"].startswith("usage:"), rep["reason"]
    assert rep["findings"] == [] and rep["runners"] == {} and rep["gates"] == {}, rep
    assert rep["counts"] == {k: 0 for k in COUNT_KEYS}, rep["counts"]
    assert rep["ledger"]["present"] is False and rep["ledger"]["gate_rows"] is None, rep["ledger"]
    assert rep["tier_moves"]["checked"] is False and isinstance(rep["tier_moves"].get("reason"), str), rep["tier_moves"]
    # §0.4: exit 2 keeps every field it could compute; a parse the parser refused computed no path, so repo and config
    # stay strings here and are not asserted absolute (observed today: "")
    assert isinstance(rep["repo"], str) and isinstance(rep["config"], str), (rep["repo"], rep["config"])
