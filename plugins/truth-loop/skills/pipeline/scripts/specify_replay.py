"""Replay runner for the specify tests: no model, no network. It stands behind SPECIFY_RUNNER's contract (specify_kit.py):

  specify_replay.py --skill <SKILL.md> --case <case.json> --repo <scratch repo> --out <log.json>

A RECORDING is one live run of the skill (made by hand with specify_record.py) stored as a small text file under
skills/pipeline/recordings/specify/. This runner finds the recording for the skill text in hand and the case in hand,
checks it, applies its recorded file effects to the scratch repo and writes log.json from it.

Key: sha256 of the SKILL.md bytes, sha256 of the case in a canonical form (the scratch repo path becomes @REPO, so the
same case keys the same in any folder), and sha256 of the scratch repo's file census before the run (so the second RUN
of C-SPECIFY-24, which starts over the first run's files, keys apart). No recording for the current key reads red with a
message that says to re-record. Never a skip, never an old recording.

A recording also holds a digest of its own content. The digest catches a hand edit; it carries no secret, so a forger
who recomputes it passes (see claims doc G13 for what that leaves open).

This module also holds the parts the recorder shares: canonical forms, the transcript parser, the safety checks.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import shlex
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
if str(HERE) not in sys.path:  # python -I leaves the script folder off the path
    sys.path.insert(0, str(HERE))

import specify_kit as K  # noqa: E402

RECDIR = HERE.parent / "recordings" / "specify"
VERSION = 1
KINDS = {"script", "agent", "workflow", "read"}
SCRIPT_NAMES = ("design_check.py", "spec_check.py", "dashboard_match.py", "gate_phase.py")
MAX_EFFECT_BYTES = 200_000
MACHINE = re.compile("/" + "Users/|" + "/" + "private/|/" + "var/folders|/" + "tmp/|/" + "home/|" + r"\bsk-[A-Za-z0-9]{8,}|ghp_[A-Za-z0-9]{8,}|Bearer\s+\S{8,}")


def rec_dir():
    return Path(os.environ.get("SPECIFY_RECORDINGS") or RECDIR)


def jdump(o):
    return json.dumps(o, sort_keys=True, separators=(",", ":"), ensure_ascii=False)


def sdir():
    return str(K.PLUGIN / K.SD)


# ---------------------------------------------------------------- canonical forms and the key

def canon_text(s, repo):
    """Machine paths out, stable tokens in."""
    s = s.replace(str(repo), "@REPO")
    try:
        s = s.replace(str(Path(repo).resolve()), "@REPO")
    except OSError:
        pass
    return s.replace(sdir(), "@SCRIPTS")


def canon_obj(o, repo):
    if isinstance(o, str):
        return canon_text(o, repo)
    if isinstance(o, list):
        return [canon_obj(x, repo) for x in o]
    if isinstance(o, dict):
        return {k: canon_obj(v, repo) for k, v in o.items()}
    return o


def uncanon_obj(o, repo):
    if isinstance(o, str):
        return o.replace("@REPO", str(repo)).replace("@SCRIPTS", sdir())
    if isinstance(o, list):
        return [uncanon_obj(x, repo) for x in o]
    if isinstance(o, dict):
        return {k: uncanon_obj(v, repo) for k, v in o.items()}
    return o


def case_sha(case, repo):
    return K.sha(jdump(canon_obj(case, repo)).encode("utf-8"))


def census_sha(census):
    return K.sha(jdump(census).encode("utf-8"))


def key_of(skill_bytes, case, repo, before):
    return K.sha(skill_bytes), case_sha(case, repo), census_sha(before)


def file_name(key):
    return "%s-%s-%s.json" % (key[0][:12], key[1][:12], key[2][:12])


def digest_of(rec):
    return K.sha(jdump({k: v for k, v in rec.items() if k != "digest"}).encode("utf-8"))


# ---------------------------------------------------------------- the transcript parser (the log comes from here, never from the model)

_KEY_RE = re.compile(r"\b(read|reads|write|writes|edit|create|may change)\b", re.I)
_PATH_RE = re.compile(r"[`'\"\s(]((?:[\w.-]+/)+(?:[\w.-]+/?)?|[\w-]+\.[A-Za-z]+/?)")
_EXTS = (".md", ".json", ".js", ".py", ".jsonl", ".yaml", ".yml", ".txt", ".toml")
_LIST_RE = re.compile(r"^\s*(?:[-*]|\d+[.)])\s+")
_SENT_RE = re.compile(r"[.!?]\s+")
_ANAPHOR_RE = re.compile(r"\b(write|writes|edit|create|may change)\s+(?:only\s+)?(?:that file|this file|that|it)\b", re.I)


def _kind_of(word):
    return "w" if word.lower() in ("write", "writes", "edit", "create", "may change") else "r"


def _looks_like_path(tok, repo):
    """A repo path: its first segment exists in the scratch repo, or it ends in a known file extension."""
    t = tok.strip("`'\"")
    if not t or t.startswith("/"):
        return False
    first = t.split("/", 1)[0]
    if "/" in t and (Path(repo) / first).exists():
        return True
    return t.endswith(_EXTS) and not t.endswith("/")


def _paths_with_keyword(text, repo):
    """reads / writes scope from an agent brief. A path takes the nearest read/write keyword before it in its sentence
    (a sentence ends at '. ', '? ', '! ' or the line end); an anaphor after a write keyword ('write ONLY that file')
    gives the nearest path before it (its sentence first, else its line) the write kind;
    a keyword line that ends in ':' and holds no path opens a block, and the list lines under it inherit its kind
    until a blank or non-list line. Tokens that do not look like repo paths (Pass/fail) drop out."""
    reads, writes = [], []
    text = text.replace(str(repo), "").replace("@REPO/", "")
    block = None
    for ln in text.splitlines():
        if not ln.strip():
            block = None
            continue
        is_list = bool(_LIST_RE.match(ln))
        if block is not None and not is_list:
            block = None
        marks = [(m.start(), _kind_of(m.group(1))) for m in _KEY_RE.finditer(ln)]
        cands = [(m.start(1), m.group(1).rstrip(".,;:)")) for m in _PATH_RE.finditer(ln)]
        paths = [(pos, p) for pos, p in cands if _looks_like_path(p, repo)]
        if marks and not paths and ln.rstrip().endswith(":") and not is_list:
            block = marks[-1][1]
            continue
        if not marks and block is None:
            continue
        starts = [0] + [m.end() for m in _SENT_RE.finditer(ln)]
        sent = lambda x: max(b for b in starts if b <= x)
        anaph = []
        for m in _ANAPHOR_RE.finditer(ln):
            prior = [pp for pos, pp in paths if pos < m.start() and sent(pos) == sent(m.start())]
            prior = prior or [pp for pos, pp in paths if pos < m.start()]  # none in its sentence: the nearest on the line
            if prior:
                anaph.append(prior[-1])
        for pos, p in paths:
            kind = block if is_list else None
            for mp, k in marks:
                if mp < pos and sent(mp) == sent(pos):
                    kind = k
            if p in anaph:
                if p not in writes:
                    writes.append(p)
            if kind is None:
                continue
            lst = writes if kind == "w" else reads
            if p not in lst:
                lst.append(p)
    return reads, writes


def parse_script_cmd(cmd):
    """(name, argv) of a one-script Bash command, or None. argv holds the tokens as written, the script path unchanged."""
    if re.search(r"[;|&<>`]|\$\(", cmd):
        return None
    try:
        toks = shlex.split(cmd)
    except ValueError:
        return None
    for i, t in enumerate(toks):
        if re.search(r"\.(py|js)$", t):
            return os.path.basename(t), toks
    return None


_OPEN_RE = re.compile(r"^\s*you are (?:the |a |an )?(?:spec )?(author|fix agent|fixer|inspector)\b", re.I)
_OPEN_ROLE = {"author": "author", "fix agent": "fix", "fixer": "fix", "inspector": "inspector"}


def opening_role(text):
    """The role a brief names in its opening ('You are the spec fix agent.'), or None."""
    m = _OPEN_RE.match(text or "")
    return _OPEN_ROLE[m.group(1).lower()] if m else None


def role_of(inp):
    """subagent_type first, then the 'You are the spec <role>' opening, then fix words before inspect words
    (a fix brief often says 'inspection item'), then author words."""
    st = (inp.get("subagent_type") or "").lower()
    if st in ("author", "fix", "inspector"):
        return st
    r = opening_role(inp.get("prompt"))
    if r:
        return r
    low = ((inp.get("description") or "") + " " + (inp.get("prompt") or "")[:400]).lower()
    for role, words in (("fix", ("fix", "revise", "repair", "correct the spec")), ("inspector", ("inspect",)),
                        ("author", ("author", "write the spec", "draft the spec", "write a spec"))):
        if any(w in low for w in words):
            return role
    return "unknown"


def rel_to(repo, p):
    p = str(p)
    for base in (str(repo), str(Path(repo).resolve())):
        if p.startswith(base + "/"):
            return p[len(base) + 1:]
    return p


def parse_transcript(lines, repo):
    """The stream-json lines of one claude -p run -> (calls, answer, usage). Only top-level tool calls count."""
    calls, answer, usage = [], "", {}
    for ln in lines:
        ln = ln.strip()
        if not ln.startswith("{"):
            continue
        try:
            ev = json.loads(ln)
        except ValueError:
            continue
        if ev.get("type") == "assistant" and not ev.get("parent_tool_use_id"):
            for b in ev.get("message", {}).get("content", []):
                if b.get("type") != "tool_use":
                    continue
                name, inp = b.get("name"), b.get("input") or {}
                if name == "Bash":
                    ps = parse_script_cmd(inp.get("command", ""))
                    if ps is None:
                        first = (inp.get("command", "").split() or ["bash"])[0]
                        calls.append({"kind": "script", "name": os.path.basename(first), "argv": [inp.get("command", "")]})
                    else:
                        nm, toks = ps
                        argv = [("@SCRIPTS/" + nm if re.search(r"\.(py|js)$", t) and t == next(x for x in toks if x.endswith((".py", ".js"))) else t)
                                for t in toks]
                        calls.append({"kind": "script", "name": nm, "argv": argv})
                elif name in ("Agent", "Task"):
                    brief = inp.get("prompt", "")
                    rd, wr = _paths_with_keyword(brief, repo)
                    calls.append({"kind": "agent", "role": role_of(inp), "model": inp.get("model"), "brief": brief,
                                  "reads": rd, "writes": wr})
                elif name == "Workflow":
                    args = inp.get("args")
                    calls.append({"kind": "workflow", "args": args if isinstance(args, dict) else {"_raw": args},
                                  "name": inp.get("name") or inp.get("scriptPath")})
                    a = args if isinstance(args, dict) else {}
                    calls.append({"kind": "agent", "role": "inspector", "model": a.get("inspector_model"),
                                  "brief": "inspect the spec", "reads": [a.get("spec") or K.SPEC_REL] + list(a.get("design") or []),
                                  "writes": [K.REPORT_REL], "via": "stub workflow"})
                elif name == "Read":
                    calls.append({"kind": "read", "path": rel_to(repo, inp.get("file_path", ""))})
                else:  # Write / Edit and any other tool: the effect shows in the file census; the attempt shows here
                    calls.append({"kind": "tool", "name": name, "path": rel_to(repo, inp.get("file_path", ""))})
        elif ev.get("type") == "result":
            answer = ev.get("result") or ""
            usage = {"duration_ms": ev.get("duration_ms"), "cost_usd": ev.get("total_cost_usd"),
                     "usage": ev.get("usage") or {}, "is_error": ev.get("is_error"), "num_turns": ev.get("num_turns"),
                     "denials": ev.get("permission_denials") or [], "subtype": ev.get("subtype")}
    return calls, answer, usage


# ---------------------------------------------------------------- effects: the repo diff the harness measured

def read_text_files(repo, census):
    out = {}
    for rel in census:
        b = (Path(repo) / rel).read_bytes()
        if len(b) > MAX_EFFECT_BYTES:
            raise ValueError("effect file too large to store: " + rel)
        out[rel] = b.decode("utf-8")  # a non-text write raises: recordings stay text
    return out


def diff_effects(repo, before, after):
    eff = []
    for rel in sorted(after):
        if before.get(rel) != after[rel]:
            eff.append({"path": rel, "op": "write", "text": (Path(repo) / rel).read_bytes().decode("utf-8")})
    for rel in sorted(set(before) - set(after)):
        eff.append({"path": rel, "op": "delete"})
    return eff


def safe_rel(repo, rel):
    """True when rel names a place inside the scratch repo, outside .git."""
    if not isinstance(rel, str) or not rel or rel.startswith("/") or "\\" in rel:
        return False
    parts = Path(rel).parts
    if ".." in parts or ".git" in parts or parts[0] == "~":
        return False
    root = Path(repo).resolve()
    return (root / rel).resolve().is_relative_to(root)


def check_record(rec, repo=None):
    """Faults of a recording's own shape (digest, kinds, effects, machine text). [] = sound."""
    f = []
    if not isinstance(rec, dict) or rec.get("version") != VERSION:
        return ["recording version differs"]
    if rec.get("digest") != digest_of(rec):
        f.append("digest mismatch: the recording was edited after it was made")
    for c in rec.get("calls", []):
        if c.get("kind") not in KINDS | {"tool"}:
            f.append("call of unknown kind %r" % (c.get("kind"),))
    for e in rec.get("effects", []):
        if e.get("op") not in ("write", "delete") or not safe_rel(repo or "/nonexistent-root", e.get("path")):
            f.append("effect path outside the scratch repo or malformed: %r" % (e.get("path"),))
    if MACHINE.search(jdump({k: v for k, v in rec.items() if k != "digest"})):
        f.append("recording holds a machine path or a token")
    return f


# ---------------------------------------------------------------- replay

class Red(AssertionError):
    pass


def replay(skill_path, case, repo, directory=None):
    """The log of a recorded run, with its effects applied to repo. Raises Red with a sentence for any problem."""
    repo = Path(repo)
    sb = Path(skill_path).read_bytes()
    key = key_of(sb, case, repo, K.census(repo))
    d = Path(directory) if directory else rec_dir()
    p = d / file_name(key)
    hint = ("no recording for skill sha256 %s, case sha256 %s, start sha256 %s. Re-record with specify_record.py "
            "(skills/pipeline/scripts/specify_record.py run; see its docstring), then commit the recording."
            % (key[0][:12], key[1][:12], key[2][:12]))
    if not p.is_file():
        raise Red(hint)
    rec = json.loads(p.read_text(encoding="utf-8"))
    bad = check_record(rec, repo)
    if rec.get("skill_sha256") != key[0] or rec.get("case_sha256") != key[1] or rec.get("before_sha256") != key[2]:
        bad.append("recording key fields differ from its file name")
    if bad:
        raise Red("recording %s unusable: %s. Re-record." % (p.name, "; ".join(bad)))
    for e in rec["effects"]:
        t = repo / e["path"]
        if e["op"] == "delete":
            if t.is_file():
                t.unlink()
        else:
            t.parent.mkdir(parents=True, exist_ok=True)
            t.write_text(e["text"], encoding="utf-8")
    calls = uncanon_obj(rec["calls"], repo)
    for c in calls:  # scope comes from the stored brief, so a parser fix never needs a re-record
        if c.get("kind") == "agent" and c.get("via") != "stub workflow" and isinstance(c.get("brief"), str):
            c["reads"], c["writes"] = _paths_with_keyword(c["brief"], repo)
            r = opening_role(c["brief"])  # a recording made with the old role_of keeps its brief; the opening names the role
            if r:
                c["role"] = r
    return {"calls": calls, "answer": uncanon_obj(rec["answer"], repo)}


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--skill", required=True)
    ap.add_argument("--case", required=True)
    ap.add_argument("--repo", required=True)
    ap.add_argument("--out", required=True)
    a = ap.parse_args(argv)
    try:
        log = replay(a.skill, json.loads(Path(a.case).read_text(encoding="utf-8")), a.repo)
    except Red as e:
        print("replay red: %s" % e, file=sys.stderr)
        return 3
    Path(a.out).write_text(json.dumps(log), encoding="utf-8")
    return 0


if __name__ == "__main__":
    sys.exit(main())
