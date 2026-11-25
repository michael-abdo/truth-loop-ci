#!/usr/bin/env python3
"""pipeline_config.py — checks a project's pipeline config against schema truth-pipeline-config/1.

  python3 -I skills/pipeline/scripts/pipeline_config.py --repo <repo root> [--config <path>]

--config defaults to <repo>/.truth/pipeline.toml. Paths inside the config resolve against --repo.
Claims: docs/specs/pipeline-config-claims.md (C-CFG-01..10). Tests: test_pipeline_config.py.
The optional runner key `adapter` (one file path, any kind) joins the runner's hashed files; a config without it reads as before.
Claims: docs/specs/infra-codebase-claims.md (C-INFRA-04, C-INFRA-05). Tests: test_pipeline_config_adapter.py.

Stdout holds exactly one JSON object on every exit code; stderr is free text and never the verdict.
Exit 0 = every mapping checked, none failed, none unknown, at least one mapping.
Exit 1 = at least one finding (a defect in the config or in a runner's proof). Findings win over exit 2.
Exit 2 = no verdict: config missing or unparsable, zero gates, a mapping that reads unknown, any internal error.

The ledger is read only through ledger.py: the committed jsonl is copied into a fresh temporary
directory outside the repo and replayed there. Nothing under --repo changes. The checker reads no
environment variable, no home-directory file and no network; the report holds no clock value
(an `at` value is copied from a ledger row).
"""
import argparse
import json
import math
import os
import shutil
import sys
import tempfile
import tomllib

sys.dont_write_bytecode = True
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import ledger  # noqa: E402

REPORT_SCHEMA = "truth-pipeline-config/1"
CONFIG_SCHEMA = "truth-pipeline-config/1"
KINDS = ("local", "ci-hosted", "self-hosted-ephemeral")
DATA_VALUES = ("synthetic", "real")
TIERS = ("A", "B", "C")
RANK = {"A": 0, "B": 1, "C": 2, "none": 3}
TOP_KEYS = ("schema", "project", "tests", "runners", "gates")
COMMON_KEYS = ("kind", "data", "proof")
KIND_KEYS = {
    "local": COMMON_KEYS + ("adapter",),
    "ci-hosted": COMMON_KEYS + ("workflow", "shards", "merge", "adapter"),
    "self-hosted-ephemeral": COMMON_KEYS + ("workflow", "infra", "result_schema", "approvals", "adapter"),
}
KIND_REQUIRED = {
    "local": COMMON_KEYS,
    "ci-hosted": COMMON_KEYS + ("workflow",),
    "self-hosted-ephemeral": COMMON_KEYS + ("workflow", "infra", "result_schema", "approvals"),
}
UNION_KEYS = COMMON_KEYS + ("workflow", "shards", "merge", "infra", "result_schema", "approvals", "adapter")
PATH_KEYS = ("workflow", "shards", "merge", "infra", "result_schema", "adapter")
EMPTY_COUNTS = {"gates": 0, "mappings": 0, "pass": 0, "advisory": 0, "fail": 0, "unknown": 0, "findings": 0}


class UsageError(Exception):
    pass


class Parser(argparse.ArgumentParser):
    def error(self, message):
        raise UsageError(message)


def type_name(v):
    if isinstance(v, bool):
        return "boolean"
    if isinstance(v, str):
        return "string"
    if isinstance(v, int):
        return "integer"
    if isinstance(v, float):
        return "float"
    if isinstance(v, list):
        return "array"
    if isinstance(v, dict):
        return "table"
    return type(v).__name__


def dotted(path, key):
    return key if not path else path + "." + key


def is_str_list(v):
    return isinstance(v, list) and all(isinstance(x, str) for x in v)


class Collector:
    """Findings with the scopes they attach to: ("runner", name) or ("mapping", gate, tier)."""

    def __init__(self):
        self.items = []

    def add(self, code, path, message, scopes=(), **extra):
        fnd = {"code": code, "path": path, "message": message}
        fnd.update(extra)
        self.items.append((fnd, tuple(scopes)))

    def codes_for(self, scope):
        return {f["code"] for f, sc in self.items if scope in sc}


# ---- registry validation (C-CFG-01, 03, 04, 07) ----------------------------------------------------
def check_keys(col, tbl, path, allowed, required, scopes=(), label="here"):
    for k in tbl:
        if k not in allowed:
            col.add("UNKNOWN_KEY", dotted(path, k), f"key {k!r} is not a key of {label}", scopes, key=k)
    for k in required:
        if k not in tbl:
            col.add("MISSING_KEY", dotted(path, k), f"required key {k!r} is absent from {label}", scopes, key=k)


def check_tiers(col, tbl, path):
    if not isinstance(tbl, dict):
        col.add("BAD_TYPE", path, f"{path} must be a table", expected="table", got=type_name(tbl))
        return
    check_keys(col, tbl, path, TIERS, TIERS, label=path)
    seen = {}
    for t in TIERS:
        if t not in tbl:
            continue
        v = tbl[t]
        if not isinstance(v, list):
            col.add("BAD_TYPE", dotted(path, t), f"{dotted(path, t)} must be an array of strings",
                    expected="array of strings", got=type_name(v))
            continue
        for i, layer in enumerate(v):
            if not isinstance(layer, str):
                col.add("BAD_TYPE", f"{dotted(path, t)}[{i}]", "a layer name must be a string",
                        expected="string", got=type_name(layer))
            else:
                seen.setdefault(layer, []).append(t)
    for layer in sorted(seen):
        if len(seen[layer]) > 1:
            col.add("LAYER_IN_TWO_TIERS", path, f"layer {layer!r} appears more than once in {path}",
                    layer=layer, tiers=list(seen[layer]))


def check_decisions(col, items, path):
    if not isinstance(items, list):
        col.add("BAD_TYPE", path, f"{path} must be an array of tables", expected="array of tables", got=type_name(items))
        return
    for i, rec in enumerate(items):
        rp = f"{path}[{i}]"
        if not isinstance(rec, dict):
            col.add("BAD_TYPE", rp, f"{rp} must be a table", expected="table", got=type_name(rec))
            continue
        allowed = ("layer", "from", "to", "decision")
        check_keys(col, rec, rp, allowed, allowed, label=rp)
        for k, enum in (("from", TIERS), ("to", TIERS + ("none",))):
            if k in rec:
                v = rec[k]
                if not isinstance(v, str):
                    col.add("BAD_TYPE", f"{rp}.{k}", f"{rp}.{k} must be a string", expected="string", got=type_name(v))
                elif v not in enum:
                    col.add("BAD_VALUE", f"{rp}.{k}", f"{rp}.{k} must be one of {list(enum)}", got=v)
        for k in ("layer", "decision"):
            if k in rec:
                v = rec[k]
                if not isinstance(v, str):
                    col.add("BAD_TYPE", f"{rp}.{k}", f"{rp}.{k} must be a string", expected="string", got=type_name(v))
                elif k == "decision" and len(v) < 1:
                    col.add("BAD_VALUE", f"{rp}.{k}", "a decision record needs an id of at least one character", got=v)


def check_runner(col, name, tbl):
    path = f"runners.{name}"
    sc = (("runner", name),)
    kind = tbl.get("kind")
    kind_ok = isinstance(kind, str) and kind in KINDS
    if "kind" in tbl:
        if not isinstance(kind, str):
            col.add("BAD_TYPE", dotted(path, "kind"), "kind must be a string", sc, expected="string", got=type_name(kind))
        elif kind not in KINDS:
            col.add("UNKNOWN_KIND", dotted(path, "kind"), f"kind {kind!r} is not one of {list(KINDS)}", sc, got=kind)
    allowed = KIND_KEYS[kind] if kind_ok else UNION_KEYS
    required = KIND_REQUIRED[kind] if kind_ok else COMMON_KEYS
    label = f"runner kind {kind!r}" if kind_ok else "any runner kind"
    check_keys(col, tbl, path, allowed, required, sc, label)
    if "data" in tbl:
        d = tbl["data"]
        if not isinstance(d, str):
            col.add("BAD_TYPE", dotted(path, "data"), "data must be a string", sc, expected="string", got=type_name(d))
        elif d not in DATA_VALUES:
            col.add("UNKNOWN_DATA", dotted(path, "data"), f"data {d!r} is not one of {list(DATA_VALUES)}", sc, got=d)
        elif d == "real" and kind == "ci-hosted":
            col.add("REAL_DATA_ON_HOSTED", dotted(path, "data"), "real data on a ci-hosted runner", sc, runner=name)
        elif d == "real" and kind == "local":
            col.add("REAL_DATA_ON_LOCAL", dotted(path, "data"), "real data on a local runner", sc, runner=name)
    if "proof" in tbl:
        p = tbl["proof"]
        pp = dotted(path, "proof")
        if not isinstance(p, list):
            col.add("BAD_TYPE", pp, "proof must be an array of strings", sc, expected="array of strings", got=type_name(p))
        elif not is_str_list(p):
            for i, x in enumerate(p):
                if not isinstance(x, str):
                    col.add("BAD_TYPE", f"{pp}[{i}]", "a proof name must be a string", sc, expected="string", got=type_name(x))
        elif kind == "local":
            if p != []:
                col.add("BAD_VALUE", pp, "a local runner proves itself by nothing: proof must be []", sc, got=list(p))
        elif len(set(p)) != len(p):
            col.add("BAD_VALUE", pp, "a proof name repeats", sc, got=list(p))
    for k in PATH_KEYS:
        if k in tbl and k in allowed:
            v = tbl[k]
            if not isinstance(v, str):
                col.add("BAD_TYPE", dotted(path, k), f"{k} must be a string", sc, expected="string", got=type_name(v))
    if "approvals" in tbl and "approvals" in allowed:
        a = tbl["approvals"]
        ap = dotted(path, "approvals")
        if not isinstance(a, list):
            col.add("BAD_TYPE", ap, "approvals must be an array of strings", sc, expected="array of strings", got=type_name(a))
        elif not is_str_list(a):
            for i, x in enumerate(a):
                if not isinstance(x, str):
                    col.add("BAD_TYPE", f"{ap}[{i}]", "an approval name must be a string", sc, expected="string", got=type_name(x))
        elif tbl.get("data") == "real" and kind == "self-hosted-ephemeral" and len(a) == 0:
            col.add("BAD_VALUE", ap, "a runner with real data needs at least one approval", sc, got=[])


def validate_config(cfg, col):
    """Registry checks for everything except gates. Returns (slug or None, project table or None)."""
    check_keys(col, cfg, "", TOP_KEYS, (), label="the top level")
    if cfg.get("schema") != CONFIG_SCHEMA or not isinstance(cfg.get("schema"), str):
        col.add("SCHEMA_ID", "schema", f"schema must be exactly {CONFIG_SCHEMA!r}", expected=CONFIG_SCHEMA, got=cfg.get("schema"))
    for k in ("project", "tests", "runners"):
        if k not in cfg:
            col.add("MISSING_KEY", k, f"required key {k!r} is absent from the top level", key=k)
    slug, project = None, None
    pj = cfg.get("project")
    if "project" in cfg and not isinstance(pj, dict):
        col.add("BAD_TYPE", "project", "project must be a table", expected="table", got=type_name(pj))
    elif isinstance(pj, dict):
        project = pj
        check_keys(col, pj, "project", ("slug", "tiers", "previous_tiers", "tier_decisions"), ("slug", "tiers"), label="project")
        if "slug" in pj:
            s = pj["slug"]
            if not isinstance(s, str):
                col.add("BAD_TYPE", "project.slug", "slug must be a string", expected="string", got=type_name(s))
            elif len(s) < 1:
                col.add("BAD_VALUE", "project.slug", "slug must hold at least one character", got=s)
            else:
                slug = s
        if "tiers" in pj:
            check_tiers(col, pj["tiers"], "project.tiers")
        if "previous_tiers" in pj:
            check_tiers(col, pj["previous_tiers"], "project.previous_tiers")
        if "tier_decisions" in pj:
            check_decisions(col, pj["tier_decisions"], "project.tier_decisions")
    ts = cfg.get("tests")
    if "tests" in cfg and not isinstance(ts, dict):
        col.add("BAD_TYPE", "tests", "tests must be a table", expected="table", got=type_name(ts))
    elif isinstance(ts, dict):
        check_keys(col, ts, "tests", ("command", "anchor"), ("command",), label="tests")
        for k in ("command", "anchor"):
            if k in ts and not isinstance(ts[k], str):
                col.add("BAD_TYPE", f"tests.{k}", f"tests.{k} must be a string", expected="string", got=type_name(ts[k]))
    rs = cfg.get("runners")
    if "runners" in cfg and not isinstance(rs, dict):
        col.add("BAD_TYPE", "runners", "runners must be a table", expected="table", got=type_name(rs))
    elif isinstance(rs, dict):
        for name, tbl in rs.items():
            if not isinstance(tbl, dict):
                col.add("BAD_TYPE", f"runners.{name}", f"runners.{name} must be a table", (("runner", name),),
                        expected="table", got=type_name(tbl))
            else:
                check_runner(col, name, tbl)
    return slug, project


def check_gates(cfg, col):
    """Gate and mapping checks (C-CFG-02). Returns an ordered list of (gate, tier, runner name or None)."""
    gates = cfg.get("gates")
    if gates is None:
        return []
    if not isinstance(gates, dict):
        col.add("BAD_TYPE", "gates", "gates must be a table", expected="table", got=type_name(gates))
        return []
    rs = cfg.get("runners")
    defined = set(rs) if isinstance(rs, dict) else set()
    mappings = []
    for g, tbl in gates.items():
        if not isinstance(tbl, dict):
            col.add("BAD_TYPE", f"gates.{g}", f"gates.{g} must be a table", tuple(("mapping", g, t) for t in TIERS),
                    expected="table", got=type_name(tbl))
            mappings.extend((g, t, None) for t in TIERS)
            continue
        check_keys(col, tbl, f"gates.{g}", TIERS, (), label=f"gates.{g}")
        for t in TIERS:
            sc = (("mapping", g, t),)
            p = f"gates.{g}.{t}"
            if t not in tbl:
                col.add("MISSING_KEY", p, f"required key {t!r} is absent from gates.{g}", sc, key=t)
                mappings.append((g, t, None))
            elif not isinstance(tbl[t], str):
                col.add("BAD_TYPE", p, f"{p} must be a runner name", sc, expected="string", got=type_name(tbl[t]))
                mappings.append((g, t, None))
            else:
                r = tbl[t]
                if r not in defined:
                    col.add("UNKNOWN_RUNNER", p, f"runner {r!r} is not defined in [runners]", sc, gate=g, tier=t, runner=r)
                mappings.append((g, t, r))
    return mappings


# ---- tier moves (C-CFG-07) ----------------------------------------------------------------------------
def tier_letters(tbl):
    if not isinstance(tbl, dict):
        return None
    for t in TIERS:
        if not is_str_list(tbl.get(t)):
            return None
    out = {}
    for t in TIERS:
        for layer in tbl[t]:
            out.setdefault(layer, t)
    return out


def tier_moves(project, col):
    if not isinstance(project, dict) or "previous_tiers" not in project:
        return {"checked": False, "reason": "no previous_tiers"}
    prev, cur = tier_letters(project["previous_tiers"]), tier_letters(project.get("tiers"))
    if prev is None or cur is None:
        return {"checked": False, "reason": "tiers or previous_tiers hold a defect"}
    raw = project.get("tier_decisions")
    records = []
    if isinstance(raw, list):
        for i, rec in enumerate(raw):
            if (isinstance(rec, dict) and all(isinstance(rec.get(k), str) for k in ("layer", "from", "to", "decision"))
                    and len(rec["decision"]) >= 1):
                records.append((i, rec))
    used, moves = set(), []
    for layer in sorted(set(prev) | set(cur)):
        before, after = prev.get(layer, "none"), cur.get(layer, "none")
        if before == after:
            continue
        if before == "none":
            direction = "new"
        elif RANK[after] > RANK[before]:
            direction = "down"
        else:
            direction = "up"
        decision = None
        if direction == "down":
            hits = [(i, rec) for i, rec in records if rec["layer"] == layer and rec["from"] == before and rec["to"] == after]
            if hits:
                decision = hits[0][1]["decision"]
                used.update(i for i, _ in hits)
            else:
                col.add("TIER_MOVED_DOWN", "project.tiers", f"layer {layer!r} moved down from {before} to {after} with no decision record",
                        layer=layer, **{"from": before, "to": after})
        moves.append({"layer": layer, "from": before, "to": after, "direction": direction, "decision": decision})
    count = len(raw) if isinstance(raw, list) else 0
    return {"checked": True, "moves": moves, "unused_decisions": [i for i in range(count) if i not in used]}


# ---- the ledger, read only through ledger.py (C-CFG-08) ----------------------------------------------
def read_ledger(repo, jsonl):
    """Returns (present, gate_rows, item_rows, error). A replay that raises reads as no rows at all."""
    present = os.path.isfile(jsonl)
    if not present:
        return False, None, None, None
    scratch = tempfile.mkdtemp(prefix="pipeline-config-")
    led = None
    try:
        if os.path.realpath(scratch).startswith(os.path.realpath(repo) + os.sep):
            raise RuntimeError("scratch directory sits inside the repo")
        os.makedirs(os.path.join(scratch, ".truth"))
        shutil.copyfile(jsonl, os.path.join(scratch, ".truth", "ledger.jsonl"))
        led = ledger.Ledger(scratch)
        led.rebuild()
        dump = led.dump()
        return True, list(dump["gate"]), list(dump["item"]), None
    except Exception as e:  # a bad replay reads unknown, never a partial result
        return True, None, None, f"{type(e).__name__}: {str(e).replace(scratch, '<scratch>')}"
    finally:
        if led is not None:
            try:
                led.db.close()
            except Exception:
                pass
        shutil.rmtree(scratch, ignore_errors=True)


# ---- runner files, hash and proofs (C-CFG-05) --------------------------------------------------------
def runner_files(repo, tbl, kind):
    """Returns (files, missing [(key, file)], complete). files = sorted unique relative paths."""
    keys = ["workflow", "shards", "merge", "infra", "adapter"]
    if kind == "ci-hosted":
        keys = ["workflow", "shards", "merge", "adapter"]
    elif kind == "local":
        keys = ["adapter"]
    needed = {"ci-hosted": ("workflow",), "self-hosted-ephemeral": ("workflow", "infra")}.get(kind)
    complete = needed is not None
    files, missing = [], []
    if needed is not None:
        for k in needed:
            if not (isinstance(tbl.get(k), str) and tbl[k].strip()):
                complete = False
    for k in keys:
        if k not in tbl:
            continue
        v = tbl[k]
        if not isinstance(v, str):
            complete = False
            continue
        if not v.strip():
            complete = False
            missing.append((k, v))
            continue
        full = os.path.join(repo, v)
        if k == "infra":
            if os.path.isdir(full):
                found = []
                for d, dirs, fns in os.walk(full, followlinks=False):
                    dirs.sort()
                    for fn in sorted(fns):
                        p = os.path.join(d, fn)
                        if not os.path.islink(p) and os.path.isfile(p):
                            found.append(os.path.relpath(p, repo).replace(os.sep, "/"))
                if found:
                    files.extend(found)
                else:
                    missing.append((k, v))
            elif os.path.isfile(full):
                files.append(v)
            else:
                missing.append((k, v))
        else:
            files.append(v)
            if not os.path.isfile(full):
                missing.append((k, v))
    return sorted(set(files)), missing, complete


UNREAD = {"verdict": "unknown", "gate_id": None, "status": None, "input_hash": None, "at": None}


def read_proof(slug, name, proof, current_hash, gate_rows, item_rows):
    """One proof name: the latest row decides. Returns (state, extra finding fields or None)."""
    stage = "infra:" + name
    cands = [g for g in gate_rows if g.get("slug") == slug and g.get("stage") == stage and g.get("checker") == proof]
    if not cands:
        return {"verdict": "missing", "gate_id": None, "status": None, "input_hash": None, "at": None}, None
    row = max(cands, key=lambda g: g["id"])
    state = {"verdict": "pass", "gate_id": row["id"], "status": row.get("status"), "input_hash": row.get("input_hash"), "at": row.get("at")}
    if row.get("status") != "pass":
        state["verdict"] = "failed"
    elif row.get("input_hash") != current_hash:
        state["verdict"] = "stale"
    else:
        open_ids = sorted(i["id"] for i in item_rows if i.get("gate_id") == row["id"] and i.get("status") == "open")
        if open_ids:
            state["verdict"] = "open"
            return state, {"open_items": open_ids}
    return state, None


def evaluate_runner(repo, name, tbl, used_by, slug, gate_rows, item_rows, col):
    kind = tbl.get("kind") if isinstance(tbl.get("kind"), str) else None
    kind_ok = kind in KINDS
    info = {"kind": kind, "data": tbl.get("data") if isinstance(tbl.get("data"), str) else None,
            "used_by": used_by, "files": [], "current_hash": None, "proofs": {}, "proven": None}
    if kind == "local":
        if "adapter" in tbl:
            info["files"], missing, _ = runner_files(repo, tbl, kind)
            if used_by:
                for key, fname in missing:
                    col.add("RUNNER_FILE_MISSING", dotted(f"runners.{name}", key),
                            f"{fname} does not exist or holds no regular file", (("runner", name),), runner=name, file=fname)
        return info
    files, missing, complete = runner_files(repo, tbl, kind)
    info["files"] = files
    if complete and not missing and files:
        try:
            info["current_hash"] = ledger.input_hash(repo, files)[0]
        except OSError:
            info["current_hash"] = None
    sc = (("runner", name),)
    path = f"runners.{name}"
    used = bool(used_by)
    if used and kind_ok:
        for key, fname in missing:
            col.add("RUNNER_FILE_MISSING", dotted(path, key), f"{fname} does not exist or holds no regular file", sc, runner=name, file=fname)
    proof = tbl.get("proof")
    names = None
    if is_str_list(proof):
        names = list(dict.fromkeys(proof))
    if used and kind_ok and names is not None and len(names) == 0:
        col.add("PROOF_VACUOUS", path, "a non-local runner with proof = [] cannot be proven", sc, runner=name)
    readable = kind_ok and gate_rows is not None and slug is not None and info["current_hash"] is not None
    if names is not None:
        for p in names:
            if not readable:
                info["proofs"][p] = dict(UNREAD)
                continue
            state, extra = read_proof(slug, name, p, info["current_hash"], gate_rows, item_rows)
            info["proofs"][p] = state
            if used and state["verdict"] != "pass":
                code = {"missing": "PROOF_MISSING", "failed": "PROOF_FAILED", "stale": "PROOF_STALE", "open": "PROOF_OPEN_FINDING"}[state["verdict"]]
                fields = {"runner": name, "proof": p}
                if state["verdict"] != "missing":
                    fields["gate_id"] = state["gate_id"]
                if state["verdict"] == "stale":
                    fields["proof_hash"] = state["input_hash"]
                    fields["current_hash"] = info["current_hash"]
                if extra:
                    fields.update(extra)
                col.add(code, path, f"proof {p!r} on runner {name!r} reads {state['verdict']}", sc, **fields)
    info["proven"] = bool(readable and names and len(names) == len(proof)
                          and all(s["verdict"] == "pass" for s in info["proofs"].values()))
    return info


# ---- the run ------------------------------------------------------------------------------------------
def base_report(repo, config, jsonl, present):
    return {"ok": False, "exit": 2, "schema": REPORT_SCHEMA, "repo": repo, "config": config,
            "ledger": {"jsonl": jsonl, "present": present, "gate_rows": None},
            "runners": {}, "gates": {}, "tier_moves": {"checked": False, "reason": "config not read"},
            "counts": dict(EMPTY_COUNTS), "findings": [], "reason": None}


def check(repo, config_arg):
    repo = os.path.abspath(repo)
    config = os.path.abspath(config_arg) if config_arg else os.path.join(repo, ".truth", "pipeline.toml")
    jsonl = os.path.join(repo, ".truth", "ledger.jsonl")
    rep = base_report(repo, config, jsonl, os.path.isfile(jsonl))
    if not os.path.isdir(repo):
        rep["reason"] = f"repo is not a directory: {repo}"
        return rep
    try:
        with open(config, "rb") as f:
            raw = f.read()
    except FileNotFoundError:
        rep["reason"] = f"config missing: {config}"
        return rep
    except OSError as e:
        rep["reason"] = f"config unreadable: {type(e).__name__}: {e.strerror or e}"
        return rep
    try:
        cfg = tomllib.loads(raw.decode("utf-8"))
    except (tomllib.TOMLDecodeError, UnicodeDecodeError) as e:
        rep["reason"] = f"config does not parse: {type(e).__name__}: {e}"
        return rep

    col = Collector()
    slug, project = validate_config(cfg, col)
    mappings = check_gates(cfg, col)
    present, gate_rows, item_rows, err = read_ledger(repo, jsonl)
    rep["ledger"] = {"jsonl": jsonl, "present": present, "gate_rows": len(gate_rows) if gate_rows is not None else None}

    runners_cfg = cfg.get("runners") if isinstance(cfg.get("runners"), dict) else {}
    tables = {n: t for n, t in runners_cfg.items() if isinstance(t, dict)}
    used = {n: [] for n in tables}
    for g, t, r in mappings:
        if r in used:
            used[r].append(f"{g}.{t}")
    for g, t, r in mappings:
        if t == "A" and r in tables and tables[r].get("kind") == "local":
            col.add("ADVISORY_RUNNER", f"gates.{g}.A", f"tier A runs on local runner {r!r}: advisory evidence cannot carry tier A",
                    (("mapping", g, t),), gate=g, tier="A", runner=r)
    infos = {n: evaluate_runner(repo, n, t, sorted(used[n]), slug, gate_rows, item_rows, col) for n, t in tables.items()}
    rep["tier_moves"] = tier_moves(project, col)
    rep["runners"] = infos

    ledger_readable = gate_rows is not None
    gates, tally = {}, {"pass": 0, "advisory": 0, "fail": 0, "unknown": 0}
    for g, t, r in mappings:
        codes = col.codes_for(("mapping", g, t))
        if r is not None:
            codes |= col.codes_for(("runner", r))
        info = infos.get(r)
        if codes:
            verdict = "fail"
        elif info is not None and info["kind"] == "local":
            verdict = "advisory"
        elif info is not None and ledger_readable and slug is not None and info["proven"] is True:
            verdict = "pass"
        else:
            verdict = "unknown"
        tally[verdict] += 1
        gates.setdefault(g, {})[t] = {"runner": r, "verdict": verdict, "findings": sorted(codes)}
    rep["gates"] = gates

    findings = [f for f, _ in col.items]
    findings.sort(key=lambda f: (f["path"], f["code"], f.get("proof") or "", json.dumps(f, sort_keys=True, default=str)))
    rep["findings"] = findings
    rep["counts"] = {"gates": len(gates), "mappings": len(mappings), **tally, "findings": len(findings)}

    if findings:
        rep["exit"] = 1
    elif not mappings:
        rep["reason"] = "zero gates: [gates] holds no gate table, so nothing was checked"
    elif tally["unknown"] > 0:
        n = tally["unknown"]
        if not present:
            rep["reason"] = f"no ledger: {jsonl} does not exist; {n} mapping(s) read unknown"
        elif err is not None:
            rep["reason"] = f"ledger replay failed ({err}); {n} mapping(s) read unknown"
        else:
            rep["reason"] = f"{n} mapping(s) read unknown"
    else:
        rep["exit"] = 0
    rep["ok"] = rep["exit"] == 0
    return rep


def finite(v):
    """Strict JSON: a non-finite float reads as its text form."""
    if isinstance(v, float) and not math.isfinite(v):
        return repr(v)
    if isinstance(v, dict):
        return {k: finite(x) for k, x in v.items()}
    if isinstance(v, (list, tuple)):
        return [finite(x) for x in v]
    return v


def main(argv=None):
    repo, config = "", None
    try:
        ap = Parser(add_help=False, allow_abbrev=False)
        ap.add_argument("--repo", required=True)
        ap.add_argument("--config")
        n = ap.parse_args(argv)
        repo, config = n.repo, n.config
        rep = check(repo, config)
    except UsageError as e:
        rep = base_report(repo, config or "", "", False)
        rep["reason"] = f"usage: {e}"
    except Exception as e:  # R1: a crashed checker returns no verdict, never a traceback
        rep = base_report(os.path.abspath(repo) if repo else "", os.path.abspath(config) if config else "", "", False)
        rep["reason"] = f"internal error: {type(e).__name__}: {e}"
        sys.stderr.write(f"internal error: {type(e).__name__}: {e}\n")
    sys.stdout.write(json.dumps(finite(rep), default=str, allow_nan=False) + "\n")
    return rep["exit"]


if __name__ == "__main__":
    sys.exit(main())
