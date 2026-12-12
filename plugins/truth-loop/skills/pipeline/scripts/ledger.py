#!/usr/bin/env python3
"""ledger.py — the per-project ledger behind the resumable truth-loop pipeline (v2).

One SQLite file per repo (`<repo>/.truth/ledger.db`, gitignored) plus an append-only
`<repo>/.truth/ledger.jsonl` (committed). The db is an index; the jsonl is the record.
`rebuild` recreates the db from the jsonl, so a fresh clone resumes where the last run stopped.

  ledger.py --repo R [--slug S] init
  ledger.py --repo R --slug S artifact --kind spec|claims|tests|fixtures|handoff|code --path P [--stage ST] [--commit SHA]
  ledger.py --repo R --slug S gate --stage ST --checker C --status pass|fail --input P [--input P ...] [--report JSON] [--model M]
  ledger.py --repo R --slug S resume --stage ST --input P [--input P ...]      → {"skip": bool, ...}
  ledger.py --repo R --slug S link --from KIND:ID --to KIND:ID [--pin SHA]
  ledger.py --repo R --slug S item --gate GATE_ID --text T   |   item --close ITEM_ID --by WHO
  ledger.py --repo R --slug S signoff --element ID --owner O --decision D --verdict yes|no
  ledger.py --repo R [--slug S] pills [--element ID] [--with-trail]
  ledger.py --repo R [--slug S] orphans
  ledger.py --repo R promote --sha SHA --run-id ID        (stage promote:prod; repo-level, no --slug)
  ledger.py --repo R live                                 → {"live": "live"|"unknown"}; exit 0 live, 1 unknown; read-only
  ledger.py --repo R rebuild
  ledger.py --repo R log

Rules the tests pin (docs/specs/ledger-claims.md):
  every input hash comes from file bytes on disk, never from a caller value;
  resume skips a stage only when its LATEST gate passed on exactly the inputs now on disk;
  pills derive from gate + signoff rows, no command sets a pill;
  the empty trail reports "unknown", never zero orphans.
Exit 0 ok · 1 = a check said no (resume never exits 1; it answers) · 2 = bad inputs. Prints one JSON object.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import sqlite3
import sys
import time

TRAIL_KINDS = ["element", "requirement", "claim", "test", "commit"]
TRAIL_TOKENS = ["TRAIL_OK", "UPSTREAM_NOT_GREEN", "EDGE_SOURCE_UNREADABLE", "PIN_MALFORMED", "PIN_UPSTREAM_MISSING", "PIN_STALE",
                "LINK_HAND_WRITTEN", "ORPHAN", "TRAIL_EMPTY"]
SCHEMA = """
CREATE TABLE IF NOT EXISTS artifact (id INTEGER PRIMARY KEY, slug TEXT, kind TEXT, path TEXT, sha256 TEXT, stage TEXT, commit_sha TEXT, at TEXT);
CREATE TABLE IF NOT EXISTS gate (id INTEGER PRIMARY KEY, slug TEXT, stage TEXT, checker TEXT, status TEXT, input_hash TEXT, inputs TEXT, report TEXT, model TEXT, at TEXT);
CREATE TABLE IF NOT EXISTS link (id INTEGER PRIMARY KEY, slug TEXT, from_kind TEXT, from_id TEXT, to_kind TEXT, to_id TEXT, pin TEXT, at TEXT);
CREATE TABLE IF NOT EXISTS item (id INTEGER PRIMARY KEY, slug TEXT, gate_id INTEGER, text TEXT, status TEXT, closed_by TEXT, at TEXT);
CREATE TABLE IF NOT EXISTS signoff (id INTEGER PRIMARY KEY, slug TEXT, element_id TEXT, owner TEXT, decision_id TEXT, verdict TEXT, at TEXT);
CREATE TABLE IF NOT EXISTS promote (id INTEGER PRIMARY KEY, stage TEXT, sha TEXT, run_id TEXT, at TEXT);
"""


def sha256_file(path: str) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def input_hash(root: str, rels: list[str]) -> tuple[str, list[dict]]:
    """Hash of the inputs AS THEY SIT ON DISK. A missing file raises; no caller may hand in a hash."""
    rows = []
    for rel in sorted(set(rels)):
        full = os.path.join(root, rel)
        if not os.path.isfile(full):
            raise FileNotFoundError(rel)
        rows.append({"path": rel, "sha256": sha256_file(full)})
    digest = hashlib.sha256("\n".join(f"{r['path']} {r['sha256']}" for r in rows).encode()).hexdigest()
    return digest, rows


PROMOTE_STAGE = "promote:prod"
_SHA_RE = re.compile(r"[0-9a-f]{7,64}")


def _promote_ok(sha, run_id) -> bool:
    return (isinstance(sha, str) and _SHA_RE.fullmatch(sha) is not None
            and isinstance(run_id, str) and run_id != "" and not any(c.isspace() for c in run_id))


def _live_from_db(db_path: str):
    """Latest well-formed promote row from the db, opened read-only. Raises on any trouble."""
    c = sqlite3.connect("file:" + db_path + "?mode=ro", uri=True)
    try:
        row = c.execute("SELECT stage, sha, run_id, at FROM promote ORDER BY id DESC LIMIT 1").fetchone()
    finally:
        c.close()
    return row


def _live_from_jsonl(path: str):
    """Latest promote line of the jsonl. Raises on a line that does not parse."""
    last = None
    with open(path) as f:
        for line in f:
            if not line.strip():
                continue
            rec = json.loads(line)
            if isinstance(rec, dict) and rec.get("op") == "promote":
                last = rec
    return None if last is None else (last.get("stage"), last.get("sha"), last.get("run_id"), last.get("at"))


def live_word(repo: str) -> dict:
    """Read-only, fail closed: {"live": "live"|"unknown", ...}. Never writes, never says "not live"."""
    unknown = {"live": "unknown"}
    d = os.path.join(os.path.abspath(repo), ".truth")
    row = None
    try:
        row = _live_from_db(os.path.join(d, "ledger.db"))
    except Exception:
        pass
    if row is None:  # db missing, stale or broken: the jsonl is the record
        try:
            row = _live_from_jsonl(os.path.join(d, "ledger.jsonl"))
        except Exception:
            return unknown
    if row is None:
        return unknown
    stage, sha, run_id, at = row
    if stage != PROMOTE_STAGE or not _promote_ok(sha, run_id):
        return unknown
    return {"live": "live", "stage": stage, "sha": sha, "run_id": run_id, "at": at}


class Ledger:
    def __init__(self, repo: str):
        self.repo = os.path.abspath(repo)
        self.dir = os.path.join(self.repo, ".truth")
        self.db_path = os.path.join(self.dir, "ledger.db")
        self.jsonl = os.path.join(self.dir, "ledger.jsonl")
        os.makedirs(self.dir, exist_ok=True)
        self.db = sqlite3.connect(self.db_path)
        self.db.row_factory = sqlite3.Row
        self.db.executescript(SCHEMA)
        gi = os.path.join(self.dir, ".gitignore")
        if not os.path.exists(gi):
            with open(gi, "w") as f:
                f.write("ledger.db\n")

    # ---- writes: every write = one db row + one jsonl line --------------------------------------
    def _write(self, op: str, row: dict, replay: bool = False) -> dict:
        row = {**row, "at": row.get("at") or time.strftime("%Y-%m-%dT%H:%M:%S")}
        cols = ", ".join(row)
        vals = ", ".join("?" for _ in row)
        cur = self.db.execute(f"INSERT INTO {op} ({cols}) VALUES ({vals})", list(row.values()))
        self.db.commit()
        rec = {"op": op, "id": cur.lastrowid, **row}
        if not replay:
            with open(self.jsonl, "a") as f:
                f.write(json.dumps(rec, sort_keys=True) + "\n")
        return rec

    def artifact(self, slug, kind, path, stage=None, commit_sha=None):
        full = os.path.join(self.repo, path)
        if not os.path.isfile(full):
            raise FileNotFoundError(path)
        return self._write("artifact", {"slug": slug, "kind": kind, "path": path, "sha256": sha256_file(full), "stage": stage, "commit_sha": commit_sha})

    def gate(self, slug, stage, checker, status, inputs, report=None, model=None):
        if status not in ("pass", "fail"):
            raise ValueError("status must be pass|fail")
        digest, rows = input_hash(self.repo, inputs)
        return self._write("gate", {"slug": slug, "stage": stage, "checker": checker, "status": status, "input_hash": digest, "inputs": json.dumps(rows), "report": report, "model": model})

    def link(self, slug, frm, to, pin=None):
        fk, fid = frm.split(":", 1)
        tk, tid = to.split(":", 1)
        for k in (fk, tk):
            if k not in TRAIL_KINDS:
                raise ValueError(f"kind {k} not in {TRAIL_KINDS}")
        return self._write("link", {"slug": slug, "from_kind": fk, "from_id": fid, "to_kind": tk, "to_id": tid, "pin": pin})

    def item(self, slug, gate_id, text):
        return self._write("item", {"slug": slug, "gate_id": gate_id, "text": text, "status": "open", "closed_by": None})

    def close_item(self, item_id, by):
        self.db.execute("UPDATE item SET status='closed', closed_by=? WHERE id=?", (by, item_id))
        self.db.commit()
        rec = {"op": "item_close", "id": item_id, "closed_by": by, "at": time.strftime("%Y-%m-%dT%H:%M:%S")}
        with open(self.jsonl, "a") as f:
            f.write(json.dumps(rec, sort_keys=True) + "\n")
        return rec

    def signoff(self, slug, element_id, owner, decision_id, verdict):
        if verdict not in ("yes", "no"):
            raise ValueError("verdict must be yes|no")
        return self._write("signoff", {"slug": slug, "element_id": element_id, "owner": owner, "decision_id": decision_id, "verdict": verdict})

    def promote(self, sha, run_id):
        """One repo-level row: this sha went live in prod. Evidence only; no pill or resume reads it."""
        if not _promote_ok(sha, run_id):
            raise ValueError("promote needs --sha 7-64 lowercase hex and a non-empty --run-id without whitespace")
        return self._write("promote", {"stage": PROMOTE_STAGE, "sha": sha, "run_id": run_id})

    # ---- reads ---------------------------------------------------------------------------------
    def latest_gate(self, slug, stage):
        return self.db.execute("SELECT * FROM gate WHERE slug=? AND stage=? ORDER BY id DESC LIMIT 1", (slug, stage)).fetchone()

    def resume(self, slug, stage, inputs):
        """skip=true only when the latest gate for this stage passed on exactly these bytes."""
        try:
            digest, rows = input_hash(self.repo, inputs)
        except FileNotFoundError as e:
            return {"skip": False, "reason": f"input missing: {e}", "input_hash": None}
        g = self.latest_gate(slug, stage)
        if g is None:
            return {"skip": False, "reason": "no gate yet", "input_hash": digest}
        if g["status"] != "pass":
            return {"skip": False, "reason": f"latest gate {g['id']} failed", "input_hash": digest, "gate_id": g["id"]}
        if g["input_hash"] != digest:
            changed = [r["path"] for r in rows if r not in json.loads(g["inputs"])]
            return {"skip": False, "reason": "inputs changed", "changed": changed, "input_hash": digest, "gate_id": g["id"]}
        open_items = self.db.execute("SELECT COUNT(*) FROM item WHERE gate_id=? AND status='open'", (g["id"],)).fetchone()[0]
        if open_items:
            return {"skip": False, "reason": f"{open_items} open finding(s) on gate {g['id']}", "input_hash": digest, "gate_id": g["id"]}
        return {"skip": True, "reason": "latest gate passed on these inputs", "input_hash": digest, "gate_id": g["id"]}

    def pills(self, slug=None, element=None):
        """Derived only: verified = a passed codebase gate for the slug; validated = latest signoff says yes."""
        q = "SELECT DISTINCT from_id FROM link WHERE from_kind='element'" + (" AND slug=?" if slug else "")
        elements = [r[0] for r in self.db.execute(q, (slug,) if slug else ()).fetchall()]
        if element:
            elements = [e for e in elements if e == element] or [element]
        out = []
        for e in elements:
            s = self.db.execute("SELECT slug FROM link WHERE from_kind='element' AND from_id=? LIMIT 1", (e,)).fetchone()
            es = s[0] if s else slug
            cb = self.db.execute("SELECT status FROM gate WHERE slug=? AND stage='codebase' ORDER BY id DESC LIMIT 1", (es,)).fetchone()
            so = self.db.execute("SELECT verdict, owner FROM signoff WHERE element_id=? ORDER BY id DESC LIMIT 1", (e,)).fetchone()
            out.append({"element": e, "slug": es, "verified": bool(cb and cb["status"] == "pass"), "validated": bool(so and so["verdict"] == "yes"), "owner": so["owner"] if so else None})
        return out

    def trail_word(self, slug, element):
        """One honest word for an element, read only from the latest stage='trail' gate row of the slug:
        traced | broken | unknown. Any doubt (moved input, odd report, row and token disagree) = unknown."""
        import re as _re
        row = self.db.execute("SELECT * FROM gate WHERE slug=? AND stage='trail' ORDER BY id DESC LIMIT 1", (slug,)).fetchone()
        if row is None:
            return "unknown"
        try:
            ins = json.loads(row["inputs"])
            if not (isinstance(ins, list) and ins and all(isinstance(i, dict) and isinstance(i.get("path"), str) and isinstance(i.get("sha256"), str) and _re.fullmatch(r"[0-9a-f]{64}", i["sha256"]) for i in ins)):
                return "unknown"
            root = os.path.realpath(self.repo)
            for i in ins:  # the inputs must still match the bytes the row saw
                full = os.path.realpath(os.path.join(self.repo, i["path"]))
                if not full.startswith(root + os.sep) or not os.path.isfile(full) or sha256_file(full) != i["sha256"]:
                    return "unknown"
            rep = json.loads(row["report"])  # the whole report must parse
            if not isinstance(rep, dict) or rep.get("schema") != "truth-trail-report/1" or rep.get("token") not in TRAIL_TOKENS:
                return "unknown"
            if row["status"] not in ("pass", "fail") or (row["status"] == "pass") != (rep["token"] == "TRAIL_OK"):
                return "unknown"
            el = rep.get("elements")
            if not isinstance(el, dict) or not all(v in ("traced", "broken") for v in el.values()):
                return "unknown"
            return el[element] if element in el else "unknown"
        except Exception:
            return "unknown"

    def orphans(self, slug=None):
        """Walk element→requirement→claim→test→commit both ways. Empty trail = unknown, never 0."""
        where, params = ("WHERE slug=?", (slug,)) if slug else ("", ())
        links = self.db.execute(f"SELECT from_kind, from_id, to_kind, to_id FROM link {where}", params).fetchall()
        if not links:
            return {"status": "unknown", "reason": "no links recorded", "orphans": None}
        has_down = {(r["from_kind"], r["from_id"]) for r in links}
        has_up = {(r["to_kind"], r["to_id"]) for r in links}
        nodes = has_down | has_up
        orphans = []
        for kind, nid in sorted(nodes):
            i = TRAIL_KINDS.index(kind)
            if i < len(TRAIL_KINDS) - 1 and (kind, nid) not in has_down:
                orphans.append({"kind": kind, "id": nid, "missing": TRAIL_KINDS[i + 1]})
            if i > 0 and (kind, nid) not in has_up:
                orphans.append({"kind": kind, "id": nid, "missing": TRAIL_KINDS[i - 1]})
        return {"status": "ok" if not orphans else "findings", "orphans": orphans, "nodes": len(nodes)}

    def rebuild(self):
        """Drop the db and replay the jsonl. Same rows → same answers."""
        self.db.close()
        os.remove(self.db_path)
        self.db = sqlite3.connect(self.db_path)
        self.db.row_factory = sqlite3.Row
        self.db.executescript(SCHEMA)
        n = 0
        if os.path.exists(self.jsonl):
            with open(self.jsonl) as f:
                for line in f:
                    if not line.strip():
                        continue
                    rec = json.loads(line)
                    op = rec.pop("op")
                    if op == "item_close":
                        self.db.execute("UPDATE item SET status='closed', closed_by=? WHERE id=?", (rec["closed_by"], rec["id"]))
                    else:
                        self._write(op, rec, replay=True)
                    n += 1
        self.db.commit()
        return {"replayed": n}

    def dump(self):
        out = {}
        for t in ("artifact", "gate", "link", "item", "signoff"):
            out[t] = [dict(r) for r in self.db.execute(f"SELECT * FROM {t} ORDER BY id").fetchall()]
        rows = [dict(r) for r in self.db.execute("SELECT * FROM promote ORDER BY id").fetchall()]
        if rows:  # a ledger with no promote row dumps byte-identical to the older text
            out["promote"] = rows
        return out


class _NoExit(Exception):
    pass


class _QuietParser(argparse.ArgumentParser):
    def error(self, message):
        raise _NoExit(message)


def _promote_live(argv):
    """Handle `promote` and `live` ahead of the main parser, so the main parser's usage text and refused-call
    stderr stay byte-identical to the older text. Returns an exit code, or None when argv holds neither verb."""
    pre = _QuietParser(add_help=False)
    pre.add_argument("--repo")
    pre.add_argument("--slug")
    try:
        ns, rest = pre.parse_known_args(argv)
    except _NoExit:
        return None
    if ns.repo is None or not rest or rest[0] not in ("promote", "live"):
        return None
    cmd, rest = rest[0], rest[1:]
    sub = _QuietParser(add_help=False)
    if cmd == "promote":
        sub.add_argument("--sha", required=True)
        sub.add_argument("--run-id", required=True, dest="run_id")
    try:
        sn = sub.parse_args(rest)
    except _NoExit as e:
        print(json.dumps({"error": f"{cmd}: {e}"}))
        return 2
    if cmd == "live":  # read-only: never builds a Ledger, so it creates nothing
        out = live_word(ns.repo)
        print(json.dumps(out))
        return 0 if out["live"] == "live" else 1
    try:
        print(json.dumps(Ledger(ns.repo).promote(sn.sha, sn.run_id), default=str))
    except ValueError as e:
        print(json.dumps({"error": f"ValueError: {e}"}))
        return 2
    return 0


def main(argv=None) -> int:
    done = _promote_live(sys.argv[1:] if argv is None else argv)
    if done is not None:
        return done
    a = argparse.ArgumentParser()
    a.add_argument("--repo", required=True)
    a.add_argument("--slug")
    sub = a.add_subparsers(dest="cmd", required=True)
    sub.add_parser("init")
    p = sub.add_parser("artifact"); p.add_argument("--kind", required=True); p.add_argument("--path", required=True); p.add_argument("--stage"); p.add_argument("--commit")
    p = sub.add_parser("gate"); p.add_argument("--stage", required=True); p.add_argument("--checker", required=True); p.add_argument("--status", required=True); p.add_argument("--input", action="append", required=True); p.add_argument("--report"); p.add_argument("--model")
    p = sub.add_parser("resume"); p.add_argument("--stage", required=True); p.add_argument("--input", action="append", required=True)
    p = sub.add_parser("link"); p.add_argument("--from", dest="frm", required=True); p.add_argument("--to", required=True); p.add_argument("--pin")
    p = sub.add_parser("item"); p.add_argument("--gate", type=int); p.add_argument("--text"); p.add_argument("--close", type=int); p.add_argument("--by")
    p = sub.add_parser("signoff"); p.add_argument("--element", required=True); p.add_argument("--owner", required=True); p.add_argument("--decision", required=True); p.add_argument("--verdict", required=True)
    p = sub.add_parser("pills"); p.add_argument("--element"); p.add_argument("--with-trail", action="store_true", dest="with_trail")
    sub.add_parser("orphans")
    sub.add_parser("rebuild")
    sub.add_parser("log")
    n = a.parse_args(argv)
    needs_slug = {"artifact", "gate", "resume", "link", "item", "signoff"}
    if n.cmd in needs_slug and not n.slug:
        print(json.dumps({"error": f"{n.cmd} needs --slug"})); return 2
    try:
        L = Ledger(n.repo)
        if n.cmd == "init": out = {"db": L.db_path, "jsonl": L.jsonl}
        elif n.cmd == "artifact": out = L.artifact(n.slug, n.kind, n.path, n.stage, n.commit)
        elif n.cmd == "gate": out = L.gate(n.slug, n.stage, n.checker, n.status, n.input, n.report, n.model)
        elif n.cmd == "resume": out = L.resume(n.slug, n.stage, n.input)
        elif n.cmd == "link": out = L.link(n.slug, n.frm, n.to, n.pin)
        elif n.cmd == "item":
            if n.close is not None:
                if not n.by: raise ValueError("--close needs --by")
                out = L.close_item(n.close, n.by)
            else:
                if n.gate is None or not n.text: raise ValueError("item needs --gate and --text, or --close and --by")
                out = L.item(n.slug, n.gate, n.text)
        elif n.cmd == "signoff": out = L.signoff(n.slug, n.element, n.owner, n.decision, n.verdict)
        elif n.cmd == "pills":
            out = {"pills": L.pills(n.slug, n.element)}
            if n.with_trail:
                for pl in out["pills"]:
                    pl["trail"] = L.trail_word(pl["slug"], pl["element"])
        elif n.cmd == "orphans": out = L.orphans(n.slug)
        elif n.cmd == "rebuild": out = L.rebuild()
        else: out = L.dump()
    except (FileNotFoundError, ValueError) as e:
        print(json.dumps({"error": f"{type(e).__name__}: {e}"})); return 2
    print(json.dumps(out, default=str))
    if n.cmd == "orphans" and out.get("status") == "findings": return 1
    if n.cmd == "gate" and out.get("status") == "fail": return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
