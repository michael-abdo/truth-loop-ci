#!/usr/bin/env python3
"""Tests for the design-docs skill, lane "sources": claims C-DDS-11 to C-DDS-17.

Claims doc:  docs/specs/design-docs-skill-claims.md  (section 1.3, the pin, the index, the source check,
             the check result file, the gate row, the class of a pin)
Spec:        docs/specs/design-docs-skill-spec.md    (R-DDS-06 to R-DDS-10, with R-DDS-02 for the step gate)

Today the skill folder holds no script, so every row is red: each call exits 2 with an empty stdout and a
stderr line that holds "can't open file". Nothing here special-cases that: a missing target reads as one more
wrong answer. The tests write no implementation code and need no network and no model.

Run (from the plugin root):
    python3 -m pytest -q skills/design-docs/scripts/test_dds_sources.py -p no:cacheprovider

Claims map for this file alone (from the plugin root; the full command with every lane is in the claims doc
header):
    python3 -I skills/truth-telling/scripts/claims_check.py --root . \
      --claims docs/specs/design-docs-skill-claims.md \
      --tests skills/design-docs/scripts/test_dds_sources.py \
      --fixtures fixtures/known-bad --id-pattern 'C-DDS-[0-9]+' \
      --spec docs/specs/design-docs-skill-spec.md

How the file keeps itself honest (doctrine R5, R6, R13, R17):
  * A judge is a pure function of one observation (exit code, stdout, stderr, did the snapshot move). The live
    rows and the known-bad replays call the same judges, so a judge that cannot say NO shows up in the replay.
  * The known-bad records (B_f) live in fixtures/known-bad/<id>.sources.json. A replay test per claim feeds every
    stored bad record to its judge and demands a FAIL, and a PASS for every stored good record.
  * The one live known-bad (B_o, claim 16) runs the real gate driver twice on the same bytes.
  * Every hash, size, count and clock window comes from the test's own reading of the bytes on disk. Text that
    must not repeat comes from `secrets`, so a constant answer cannot match it.
  * Each exit-2 or exit-1 row runs its twin (the same call with the one bad part made valid), so a script that
    refuses everything fails. One run per row; no retry to green.
  * Scripts run as `python3 -I <script>` in their own process from a folder outside the scratch repo, with a
    scrubbed environment. The only claimant-style environment variables are the two the rows 12g and 17h name.
  * Speed: each builder (G0 .. G7) runs its scripts once per pytest run for a given start state and is kept as
    a template; every later test restores its own private, writable copy of that repo (see _Stages), so no test
    sees another test's writes. A template state draws its `secrets` text once per run.
"""
import atexit
import contextlib
import copy
import datetime as dt
import functools
import hashlib
import json
import os
import re
import secrets
import shlex
import shutil
import stat
import string
import subprocess
import sys
import tempfile
import time
import types
import zlib
from pathlib import Path, PurePath

import pytest

import dds_pycmirror

HERE = Path(__file__).resolve().parent
SPAWN = dds_pycmirror.spawn_dir()   # compiled mirror of the five scripts (same bytes as HERE, no recompile per start)
PLUGIN = HERE.parents[2]
PIPE_SCRIPTS = PLUGIN / "skills" / "pipeline" / "scripts"
FIXTURES = PLUGIN / "fixtures" / "known-bad"
DOC = "docs/specs/design-docs-skill-claims.md"
SCRIPT_NAMES = {"SP": "source_pin.py", "CO": "design_cos.py", "DC": "design_check.py",
                "RO": "design_round.py", "RV": "design_review.py"}
SLUG = "acme"
TIMEOUT = 120
SHELLS = {"sh", "bash", "zsh", "dash", "ksh", "csh", "tcsh", "fish"}
AT_RE = re.compile(r"^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}[+-]\d{2}:\d{2}$")
HEX64 = re.compile(r"^[0-9a-f]{64}$")
INDEX_KEYS = ["at", "bytes", "class", "id", "kind", "locator", "model", "sha256", "supersedes"]
GROUPS = ["sources", "privacy", "register", "elements", "rounds"]
INDEX_REL = "docs/design/sources/index.jsonl"
RESULT_REL = ".truth/design-checks/acme.json"
PEOPLE_REL = ".truth/design-cos/acme-people.md"
DESIGN_REL = "docs/design/acme-design.md"
PAGE_REL = ".truth/design-rounds/r01-page.md"
LOG_REL = "docs/design/review/acme-reviews.jsonl"
PACKET = "P-acme-01"


# --------------------------------------------------------------------------------------------------------------
# small pure helpers
# --------------------------------------------------------------------------------------------------------------
def word():
    return "".join(secrets.choice(string.ascii_lowercase) for _ in range(10))


def phrase(n=3):
    return " ".join(word() for _ in range(n))


def nonce_file_text(lines=10, words=12):
    return "".join(" ".join(word() for _ in range(words)) + "\n" for _ in range(lines))


def sha(data):
    return hashlib.sha256(data).hexdigest()


def now_local():
    return dt.datetime.now().astimezone()


def floor_s(t):
    return t.replace(microsecond=0)


def at_in_window(at, t0, t1):
    """True when `at` has the documented shape and floor(t0) <= at <= floor(t1) in whole seconds."""
    if not isinstance(at, str) or not AT_RE.match(at):
        return False
    try:
        when = dt.datetime.fromisoformat(at)
    except ValueError:
        return False
    if when.tzinfo is None:
        return False
    return floor_s(t0) <= when <= floor_s(t1)


def walk_strings(obj):
    """Every string VALUE at any depth (dict values, list items); keys are not values."""
    if isinstance(obj, str):
        yield obj
    elif isinstance(obj, dict):
        for v in obj.values():
            yield from walk_strings(v)
    elif isinstance(obj, (list, tuple)):
        for v in obj:
            yield from walk_strings(v)


def names(ans, text):
    """'The Answer names X': X is a substring of some string value at any depth."""
    return any(text in s for s in walk_strings(ans))


def entry_names(entry, text):
    if isinstance(entry, str):
        return text in entry
    if isinstance(entry, dict):
        return any(isinstance(entry.get(k), str) and text in entry[k] for k in ("file", "id", "detail"))
    return False


def entries_with(ans, key, code, *needles):
    """Entries of ans[key] with that code that name every needle (file, id or detail), the doc's rule for
    findings and notes. A bare string entry counts when it holds the code and every needle."""
    out = []
    for e in (ans or {}).get(key) or []:
        if isinstance(e, str):
            if code in e and all(n in e for n in needles):
                out.append(e)
        elif isinstance(e, dict) and e.get("code") == code and all(entry_names(e, n) for n in needles):
            out.append(e)
    return out


def one_line_json(out):
    """The Answer: stdout holds exactly one line and it is a JSON object."""
    if not isinstance(out, str):
        return None
    body = out[:-1] if out.endswith("\n") else out
    if body.strip() == "" or "\n" in body:
        return None
    try:
        val = json.loads(body)
    except ValueError:
        return None
    return val if isinstance(val, dict) else None


def split_lines(text):
    return text.split("\n")[:-1] if text.endswith("\n") else text.split("\n")


def norm_obs(rec):
    """A stored or live observation, filled out: rc, out, err, same."""
    o = dict(rec)
    if "out" not in o:
        o["out"] = (json.dumps(o["ans"]) + "\n") if "ans" in o else ""
    o.setdefault("err", "")
    o.setdefault("same", True)
    return o


# --------------------------------------------------------------------------------------------------------------
# judges: pure, each returns a list of faults (empty list = PASS)
# --------------------------------------------------------------------------------------------------------------
def judge_usage(o, err_names=()):
    """Usage triple (section 0.1): exit 2, 0-byte stdout, one stderr line without Traceback or can't open
    file, snapshot unchanged; and the stderr line names every string in `err_names`."""
    f = []
    if o["rc"] != 2:
        f.append(f"exit {o['rc']}, want 2")
    if o["out"] != "":
        f.append("stdout is not empty")
    err = o["err"][:-1] if o["err"].endswith("\n") else o["err"]
    if err.strip() == "" or "\n" in err:
        f.append("stderr is not exactly one line")
    if "Traceback" in o["err"]:
        f.append("stderr holds Traceback")
    if "can't open file" in o["err"]:
        f.append("stderr holds can't open file (the target script is missing)")
    for text in err_names:
        if text not in o["err"]:
            f.append(f"stderr does not name {text}")
    if not o["same"]:
        f.append("the snapshot changed")
    return f


def judge_refusal(o, need=(), snapshot=True):
    """Refusal triple: exit 1, an Answer with ok false and exit 1, snapshot unchanged; and the Answer names
    every string in `need`."""
    f = []
    ans = one_line_json(o["out"])
    if o["rc"] != 1:
        f.append(f"exit {o['rc']}, want 1")
    if ans is None:
        f.append("stdout is not one JSON line")
    else:
        if ans.get("ok") is not False:
            f.append("Answer ok is not false")
        if ans.get("exit") != 1 or isinstance(ans.get("exit"), bool):
            f.append("Answer exit is not 1")
        for text in need:
            if not names(ans, text):
                f.append(f"the Answer does not name {text}")
    if snapshot and not o["same"]:
        f.append("the snapshot changed")
    return f


def judge_ok(o, need=()):
    """A call that must succeed: exit 0, one JSON line with ok true and exit 0."""
    f = []
    ans = one_line_json(o["out"])
    if o["rc"] != 0:
        f.append(f"exit {o['rc']}, want 0")
    if ans is None:
        f.append("stdout is not one JSON line")
    else:
        if ans.get("ok") is not True:
            f.append("Answer ok is not true")
        if ans.get("exit") != 0 or isinstance(ans.get("exit"), bool):
            f.append("Answer exit is not 0")
        for text in need:
            if not names(ans, text):
                f.append(f"the Answer does not name {text}")
    return f


def judge_next_id(o, want):
    f = judge_ok(o)
    if not o.get("same", True):
        f.append("the snapshot changed (next-id writes nothing)")
    ans = one_line_json(o["out"]) or {}
    if sorted(ans.keys()) != ["exit", "id", "ok"]:
        f.append(f"Answer keys are {sorted(ans.keys())}, want exactly ok, exit, id")
    if ans.get("id") != want:
        f.append(f"id is {ans.get('id')!r}, want {want!r}")
    return f


class _Pairs(list):
    """The (key, value) pairs of one JSON object, in raw text order. A JSON array is a plain list, never this."""


def parse_index(text):
    """[(ordered key list, dict)] for each line of an index text; a line that is not one JSON object gives
    (None, None). A top-level array of pairs is not an object, so it gives (None, None) too."""
    out = []
    for ln in split_lines(text):
        try:
            pairs = json.loads(ln, object_pairs_hook=_Pairs)
        except ValueError:
            out.append((None, None))
            continue
        if not isinstance(pairs, _Pairs):
            out.append((None, None))
            continue
        out.append(([k for k, _ in pairs], dict(pairs)))
    return out


def judge_index_keys(rec):
    """Row 12a on one index text (rec: text): every line holds exactly the nine keys, in sorted order in the
    raw text, and the text ends with a newline."""
    f = []
    text = rec["text"]
    if text == "":
        return ["the index is empty"]
    if not text.endswith("\n"):
        f.append("the last line does not end with a newline")
    for keys, obj in parse_index(text):
        if keys is None:
            f.append("a line is not one JSON object")
            continue
        iid = obj.get("id")
        if sorted(keys) != INDEX_KEYS:
            f.append(f"{iid}: keys are {sorted(keys)}, want exactly the nine")
        elif keys != INDEX_KEYS:
            f.append(f"{iid}: keys are not in sorted order in the raw text")
    return f


def judge_index_hashes(rec):
    """Row 12b (rec: text, captured {id: text or bytes}): sha256 and bytes equal the test's own reading of
    each captured file."""
    f = []
    parsed = parse_index(rec["text"])
    if not parsed or rec["text"] == "":
        return ["the index is empty"]
    for keys, obj in parsed:
        if keys is None:
            f.append("a line is not one JSON object")
            continue
        iid = obj.get("id")
        data = (rec.get("captured") or {}).get(iid)
        if data is None:
            f.append(f"{iid}: no captured bytes to compare")
            continue
        data = data.encode("utf-8") if isinstance(data, str) else data
        if obj.get("sha256") != sha(data):
            f.append(f"{iid}: sha256 differs from the captured file")
        if type(obj.get("bytes")) is not int or obj.get("bytes") != len(data):
            f.append(f"{iid}: bytes differs from the captured file size")
    return f


def judge_index_at(rec):
    """Row 12c (rec: text, window {id: [t0 iso, t1 iso]}): each `at` has the documented shape and falls in the
    clock window of its own add call."""
    f = []
    parsed = parse_index(rec["text"])
    if not parsed or rec["text"] == "":
        return ["the index is empty"]
    for keys, obj in parsed:
        if keys is None:
            f.append("a line is not one JSON object")
            continue
        iid = obj.get("id")
        win = (rec.get("window") or {}).get(iid)
        if win is None:
            f.append(f"{iid}: no clock window to compare")
            continue
        t0 = dt.datetime.fromisoformat(win[0])
        t1 = dt.datetime.fromisoformat(win[1])
        if not at_in_window(obj.get("at"), t0, t1):
            f.append(f"{iid}: at {obj.get('at')!r} is outside the clock window or has the wrong shape")
    return f


def judge_supersedes(rec):
    """Row 12d. rec: before, after (index texts), new_id, want, first_id."""
    f = []
    before, after = rec["before"], rec["after"]
    if not after.startswith(before):
        f.append("an earlier index line changed (the old bytes are not a prefix of the new bytes)")
    b_lines, a_lines = split_lines(before), split_lines(after)
    if len(a_lines) != len(b_lines) + 1:
        f.append(f"the index grew by {len(a_lines) - len(b_lines)} lines, want 1")
    by_id = {obj.get("id"): obj for _, obj in parse_index(after) if obj}
    new = by_id.get(rec["new_id"])
    if new is None:
        f.append(f"no line with id {rec['new_id']}")
    elif new.get("supersedes") != rec["want"]:
        f.append(f"{rec['new_id']} supersedes {new.get('supersedes')!r}, want {rec['want']!r}")
    first = by_id.get(rec["first_id"])
    if first is None or first.get("supersedes") is not None:
        f.append(f"{rec['first_id']} supersedes {None if first is None else first.get('supersedes')!r}, want null")
    return f


def judge_locator(rec):
    """Row 12e: the stored locator string equals the compact sorted-key JSON."""
    got = rec["locator"]
    f = []
    if got != rec["want"]:
        f.append(f"stored locator {got!r}, want {rec['want']!r}")
    return f


def judge_unchanged(rec):
    """A file's bytes and mtime unchanged (rows 11b, 12f, 15f). rec: before and after as [text, mtime_ns]."""
    f = []
    if rec["before"][0] != rec["after"][0]:
        f.append("the file bytes changed")
    if rec["before"][1] != rec["after"][1]:
        f.append("the file modification time changed")
    return f


def judge_added_one(rec):
    """Row 11c: exactly one new line, earlier lines byte for byte equal. rec: before, after (texts)."""
    f = []
    before, after = rec["before"], rec["after"]
    if not after.startswith(before):
        f.append("an earlier index line changed")
    if len(split_lines(after)) != len(split_lines(before)) + 1:
        f.append("the index did not grow by exactly one line")
    return f


def judge_class(rec):
    """Rows 17a to 17h: the stored class of one line. rec: line (dict), want."""
    return [] if rec["line"].get("class") == rec["want"] else [
        f"class is {rec['line'].get('class')!r}, want {rec['want']!r}"]


def judge_sources(o, spec):
    """Rows 13a to 13h and 17e/17f: the sources group Answer. spec keys (all optional):
    rc, findings [[code, needle, ...]], no_findings [code], no_finding_naming [needle], rows {id: state},
    no_ok_row [id], all_rows_ok_except [id], all_rows state, rows_include [id], min_rows n,
    notes [[code, needle, ...]], note_codes_exact {code: n}, no_note_codes [code], sorted_findings,
    min_findings {code: n}, any_finding (at least one finding of any code), no_findings_at_all."""
    f = []
    ans = one_line_json(o["out"])
    if "rc" in spec and o["rc"] != spec["rc"]:
        f.append(f"exit {o['rc']}, want {spec['rc']}")
    if ans is None:
        f.append("stdout is not one JSON line")
        return f
    if ans.get("exit") != o["rc"] or ans.get("ok") is not (o["rc"] == 0):
        f.append("Answer ok and exit do not match the process exit")
    for key in ("findings", "notes", "rows"):
        if not isinstance(ans.get(key), list):
            f.append(f"the Answer's {key} is missing or not a list")
    findings = ans.get("findings") if isinstance(ans.get("findings"), list) else []
    notes = ans.get("notes") if isinstance(ans.get("notes"), list) else []
    rows = ans.get("rows") if isinstance(ans.get("rows"), list) else []
    for entry in findings + rows:
        if not isinstance(entry, dict):
            f.append(f"a findings or rows entry is {type(entry).__name__}, want an object")
    state = {r.get("id"): r.get("state") for r in rows if isinstance(r, dict)}
    for want in spec.get("findings", []):
        if not entries_with(ans, "findings", want[0], *want[1:]):
            f.append(f"no finding {want[0]} naming {', '.join(want[1:])}")
    for code in spec.get("no_findings", []):
        if any(isinstance(e, dict) and e.get("code") == code for e in findings):
            f.append(f"a finding {code} that must not be there")
    for needle in spec.get("no_finding_naming", []):
        if any(entry_names(e, needle) for e in findings):
            f.append(f"a finding names {needle}")
    for rid, want in (spec.get("rows") or {}).items():
        if state.get(rid) != want:
            f.append(f"row {rid} reads {state.get(rid)!r}, want {want!r}")
    for rid in spec.get("no_ok_row", []):
        if state.get(rid) == "ok":
            f.append(f"row {rid} reads ok")
    if "all_rows" in spec:
        for rid, st in state.items():
            if st != spec["all_rows"]:
                f.append(f"row {rid} reads {st!r}, want {spec['all_rows']!r}")
    for rid in spec.get("rows_include", []):
        if rid not in state:
            f.append(f"no row for {rid}")
    if len(state) < spec.get("min_rows", 0):
        f.append(f"{len(state)} rows, want at least {spec['min_rows']}")
    if "all_rows_ok_except" in spec:
        for rid, st in state.items():
            if rid not in spec["all_rows_ok_except"] and st != "ok":
                f.append(f"row {rid} reads {st!r}, want ok")
    for want in spec.get("notes", []):
        if not entries_with(ans, "notes", want[0], *want[1:]):
            f.append(f"no note {want[0]} naming {', '.join(want[1:])}")
    for code, n in (spec.get("note_codes_exact") or {}).items():
        got = [e for e in notes if (isinstance(e, dict) and e.get("code") == code) or (isinstance(e, str) and code in e)]
        if len(got) != n:
            f.append(f"{len(got)} notes {code}, want {n}")
    for code in spec.get("no_note_codes", []):
        if any((isinstance(e, dict) and e.get("code") == code) or (isinstance(e, str) and code in e) for e in notes):
            f.append(f"a note {code} that must not be there")
    if spec.get("any_finding") and not findings:
        f.append("exit is 1 but the findings list is empty")
    if spec.get("no_findings_at_all") and findings:
        f.append(f"{len(findings)} findings, want none")
    for code, n in (spec.get("min_findings") or {}).items():
        if len([e for e in findings if isinstance(e, dict) and e.get("code") == code]) < n:
            f.append(f"fewer than {n} findings {code}")
    if spec.get("sorted_findings"):
        keys = [(str(e.get("file") or ""), str(e.get("id") or ""), str(e.get("code") or ""))
                for e in findings if isinstance(e, dict)]
        if keys != sorted(keys):
            f.append("findings are not sorted by (file, id, code)")
    return f


def judge_result_file(rec):
    """Rows 15a to 15d. rec: result (parsed file or null), groups (the exact group names), window [t0, t1] or
    null (null checks only the shape of `at`), ok {group: bool} (optional)."""
    f = []
    res = rec["result"]
    if not isinstance(res, dict):
        return ["no result file, or it does not parse to an object"]
    if sorted(res.keys()) != ["at", "groups", "schema"]:
        f.append(f"top-level keys are {sorted(res.keys())}, want exactly schema, at, groups")
    if res.get("schema") != "truth-design-check/1":
        f.append(f"schema is {res.get('schema')!r}")
    if rec.get("window"):
        t0, t1 = (dt.datetime.fromisoformat(x) for x in rec["window"])
        if not at_in_window(res.get("at"), t0, t1):
            f.append(f"at {res.get('at')!r} is outside the clock window or has the wrong shape")
    elif not (isinstance(res.get("at"), str) and AT_RE.match(res["at"])):
        f.append("at has the wrong shape")
    groups = res.get("groups")
    if not isinstance(groups, dict) or sorted(groups.keys()) != sorted(rec["groups"]):
        f.append(f"groups are {sorted(groups) if isinstance(groups, dict) else groups!r}, want {sorted(rec['groups'])}")
        return f
    for name, g in groups.items():
        if not isinstance(g, dict) or not {"fingerprint", "ok"} <= set(g.keys()):
            f.append(f"group {name} holds {sorted(g) if isinstance(g, dict) else g!r}, want at least ok and fingerprint")
            continue
        if not isinstance(g["ok"], bool):
            f.append(f"group {name} ok is not a boolean")
        if not (isinstance(g["fingerprint"], str) and HEX64.match(g["fingerprint"])):
            f.append(f"group {name} fingerprint is not 64 hex characters")
    for name, want in (rec.get("ok") or {}).items():
        if not isinstance(groups.get(name), dict):
            f.append(f"group {name} is absent or not an object, want ok {want!r}")
        elif groups[name].get("ok") is not want:
            f.append(f"group {name} ok is {groups[name].get('ok')!r}, want {want!r}")
    return f


def judge_same_value(rec):
    """Rows 15b, 15c, 15d, 15f: two stored values must be equal (rec: a, b, what). A missing value (None on
    either side) is a fault, never a match."""
    if rec["a"] is None or rec["b"] is None:
        return [f"{rec['what']}: a value is missing"]
    return [] if rec["a"] == rec["b"] else [f"{rec['what']} changed: {rec['a']!r} became {rec['b']!r}"]


def judge_moved(rec):
    """Rows 15e and 15f: a pair of stored values (a fingerprint, or a file's bytes and mtime); rec: a, b,
    moved (bool), what. A value that must move and stays, or must stay and moves, is a fault. A missing value
    (None on either side) is a fault, never a match."""
    if rec["a"] is None or rec["b"] is None:
        return [f"{rec['what']}: a value is missing"]
    same = rec["a"] == rec["b"]
    if rec["moved"] and same:
        return [f"{rec['what']}: the value did not move"]
    if not rec["moved"] and not same:
        return [f"{rec['what']}: the value moved"]
    return []


def gate_rows(rows, stage="design-sources"):
    return [r for r in rows if r.get("op") == "gate" and r.get("stage") == stage]


def rel_to(root, p):
    """A path as the repo-relative, normalized form (a relative path is taken against root)."""
    if root is None:
        return os.path.normpath(p)
    full = p if os.path.isabs(p) else os.path.join(root, p)
    return os.path.relpath(os.path.realpath(full), os.path.realpath(root))


def judge_gate_row(rec):
    """Rows 16a to 16c. rec: rows (all ledger rows), count (gate rows for the stage expected), status (of the
    newest), checker (substring), inputs [[path, sha]] (of the newest) or null, root (R) or null."""
    f = []
    g = gate_rows(rec["rows"])
    if len(g) != rec["count"]:
        f.append(f"{len(g)} gate rows for stage design-sources, want {rec['count']}")
    if not g:
        return f
    last = g[-1]
    if last.get("status") != rec["status"]:
        f.append(f"newest gate row status is {last.get('status')!r}, want {rec['status']!r}")
    if rec.get("checker") and rec["checker"] not in str(last.get("checker")):
        f.append(f"checker is {last.get('checker')!r}, want one naming {rec['checker']}")
    if rec.get("inputs") is not None:
        raw = last.get("inputs")
        try:
            got = json.loads(raw) if isinstance(raw, str) else raw
            pairs = sorted((rel_to(rec.get("root"), e["path"]), e["sha256"]) for e in got)
        except (ValueError, TypeError, KeyError):
            pairs = None
        want = sorted((rel_to(rec.get("root"), p), h) for p, h in rec["inputs"])
        if pairs != want:
            f.append("the newest row's inputs differ from the test's own list of paths and hashes")
    return f


def same_path(root, a, b):
    ra = os.path.realpath(os.path.join(root, a))
    rb = os.path.realpath(os.path.join(root, b))
    return ra == rb


PROCESS_EVENTS = ("subprocess.Popen", "os.exec", "os.posix_spawn", "os.spawn")
PY3_RE = re.compile(r"^python3(\.\d+)?$")


def spy_flags(root, rec, rest):
    """Faults in the driver's flags after the script name: --repo R --slug acme --stage design-sources, one
    --input per expected path (no more, no fewer, none twice), then --, then the checker's argv."""
    if (len(rest) < 6 or rest[0] != "--repo" or not same_path(root, rest[1], root)
            or rest[2:6] != ["--slug", SLUG, "--stage", "design-sources"]):
        return ["the flags do not start --repo R --slug acme --stage design-sources"]
    f, i, inputs = [], 6, []
    while i + 1 < len(rest) and rest[i] == "--input":
        inputs.append(rest[i + 1])
        i += 2
    if i >= len(rest) or rest[i] != "--":
        return ["the inputs are not followed by --"]
    checker = rest[i + 1:]
    got = sorted(os.path.realpath(os.path.join(root, p)) for p in inputs)
    want = sorted(os.path.realpath(os.path.join(root, p)) for p in rec["inputs"])
    if len(set(got)) != len(got):
        f.append("an input is passed twice")
    if got != want:
        miss = sorted(set(want) - set(got))
        extra = sorted(set(got) - set(want))
        f.append(f"the input set differs: {len(miss)} missing, {len(extra)} extra")
    ok = (len(checker) == 9 and PY3_RE.match(os.path.basename(checker[0])) is not None
          and checker[1] == "-I"
          and same_path(root, checker[2], os.path.join(rec["skill"], "design_check.py"))
          and checker[3] == "--repo" and same_path(root, checker[4], root)
          and checker[5:] == ["--slug", SLUG, "--only", "sources"])
    if not ok:
        f.append("the checker argv is not python3 -I <skill>/design_check.py --repo R --slug acme --only sources")
    return f


def judge_spy(rec):
    """Row 16d (and 16e's input set). rec: log (spy lines), root (R), ps (PS folder), skill (skill scripts
    folder), inputs (expected repo-relative paths), audit (the wrapper's events) or null."""
    f = []
    log, root = rec["log"], rec["root"]
    if len(log) != 1:
        return [f"the driver was called {len(log)} times, want once"]
    one = log[0]
    oa, av = one.get("orig_argv") or [], one.get("argv") or []
    if len(oa) < 3 or oa[1] != "-I":
        f.append("the driver was not run as python3 -I")
    elif not same_path(root, oa[2], os.path.join(rec["ps"], "gate_phase.py")):
        f.append(f"the driver path is {oa[2]!r}, want gate_phase.py in the configured folder")
    if oa[3:] != av[1:]:
        f.append("orig_argv and argv disagree on the flags")
    rest = av[1:]
    if any(a == "--force" for a in rest):
        f.append("--force is passed")
    f += spy_flags(root, rec, rest)
    if not same_path(root, one.get("cwd", ""), root):
        f.append("the driver runs outside the repo folder")
    if one.get("isolated") != 1:
        f.append("the driver does not run with -I (sys.flags.isolated is not 1)")
    if rec.get("audit") is not None:
        starts = [e for e in rec["audit"] if e.get("event") in PROCESS_EVENTS]
        driver = [e for e in starts if isinstance(e.get("argv"), list)
                  and any("gate_phase.py" in str(a) for a in e["argv"])]
        if not driver:
            f.append("no process start of gate_phase.py with an argv list was seen")
        for e in rec["audit"]:
            if e.get("event") == "os.system":
                f.append("os.system was called")
            elif e.get("event") in PROCESS_EVENTS:
                argv = e.get("argv")
                if not isinstance(argv, list):
                    f.append("a process start took a string, not an argv list")
                elif argv and os.path.basename(str(argv[0])) in SHELLS:
                    f.append("a process start went through a shell")
    return f


def judge_driver_skip(rec):
    """B_o for claim 16: the real driver, run twice on the same bytes. rec: first, second (Answers),
    rows_after_first, rows_after_second (counts of gate rows)."""
    f = []
    if rec["first"].get("skipped") is not False or rec["first"].get("status") != "pass":
        f.append("the first run did not run the checker and pass")
    if rec["second"].get("skipped") is not True:
        f.append("the second run on the same bytes did not print skipped true")
    if rec["rows_after_second"] != rec["rows_after_first"]:
        f.append("the second run wrote a row")
    return f


def judge_supersedes_null(rec):
    """Row 12d: lines that no later pin replaces keep supersedes null. rec: text, ids."""
    f = []
    by_id = {obj.get("id"): obj for _, obj in parse_index(rec["text"]) if obj}
    for iid in rec["ids"]:
        one = by_id.get(iid)
        if one is None:
            f.append(f"no line with id {iid}")
        elif one.get("supersedes") is not None:
            f.append(f"{iid} supersedes {one.get('supersedes')!r}, want null")
    return f


def judge_exists(rec):
    """Row 12h: which paths exist. rec: want {path: bool}, got {path: bool}."""
    f = []
    for path, want in rec["want"].items():
        if rec["got"].get(path) is not want:
            f.append(f"{path}: exists is {rec['got'].get(path)!r}, want {want!r}")
    return f


def judge_count(rec):
    """Rows 12a and 12h: a count the test took itself. rec: what, got, want."""
    return [] if rec["got"] == rec["want"] else [f"{rec['what']}: {rec['got']}, want {rec['want']}"]


def judge_line_fields(rec):
    """Rows 11c, 12g and 17e: fields of one stored index line. rec: line (a dict, or empty when the index holds
    none), want {key: value}, and optionally not_want {key: value} (values the line must not carry). A key the
    line lacks never matches a wanted value, not even null."""
    line = rec.get("line")
    if not isinstance(line, dict) or not line:
        return ["the index holds no such line"]
    f = []
    for key, value in rec["want"].items():
        if key not in line:
            f.append(f"{key} is absent, want {value!r}")
        elif line[key] != value:
            f.append(f"{key} is {line[key]!r}, want {value!r}")
    for key, value in (rec.get("not_want") or {}).items():
        if key in line and line[key] == value:
            f.append(f"{key} is {value!r}, which it must not be")
    return f


def judge_ran(o):
    """A command that ran to an answer: exit 0 or 1, one JSON line, ok and exit that match the exit code."""
    f = []
    ans = one_line_json(o["out"])
    if o["rc"] not in (0, 1):
        f.append(f"exit {o['rc']}, want 0 or 1")
    if ans is None:
        f.append("stdout is not one JSON line")
    elif ans.get("exit") != o["rc"] or ans.get("ok") is not (o["rc"] == 0):
        f.append("Answer ok and exit do not match the process exit")
    return f


# ----------------------------------------------------------------------------------------------------------
# Stage templates (speed only; no assertion reads them). A wrapped stage builder runs its scripts once per pytest
# run for each start state: the key holds the builder's name and arguments, the builder's own fields (paths with
# the test's temp folder replaced by "<base>"), TZ, a 15-minute clock slot (every TZ offset is a multiple of 15
# minutes, so a stored date never crosses midnight in any zone), and the sha256 of every byte, mode and link
# under the repo (.git included) and under the rest of the temp folder. The first call keeps a copy of the
# finished repo as a template. Every later call with the same key deletes the test's repo and copies the template
# in its place (copytree, symlinks kept, mtimes kept), then sets the fields the builder changed, appends what it
# appended to the nonce lists and returns what it returned (in fields and return values only, the template's temp
# folder path reads as this test's). Each test so still gets its own private, writable repo; a write in one test
# never reaches the template or another test. A state is never kept when the build wrote outside the repo, when
# any byte under the repo (loose git objects unzipped) names the temp folder, when git packed its objects, or
# when the build fails; those states run the scripts every time, as before. DDS_STAGE_STATS=1 prints the hit
# count at exit.
# ----------------------------------------------------------------------------------------------------------
class _Stages:
    SLOT = 900

    def __init__(self, base, root, grow=(), skip=()):
        self.base, self.root = base, root
        self.grow = [tuple(g.split(".")) for g in grow]
        self.skip = set(skip)
        self.memo, self.never = {}, set()
        self.dir, self.depth, self.n = None, 0, 0
        self.hits = self.misses = 0
        if os.environ.get("DDS_STAGE_STATS"):
            atexit.register(lambda: sys.stderr.write("dds-stage %s hits=%d misses=%d\n"
                                                     % (__name__, self.hits, self.misses)))

    # -- a stable, comparable view of any value (paths under the temp folder read "<base>")
    def canon(self, o, subs, drop=()):
        if isinstance(o, (str, PurePath)):
            s = str(o)
            for a in subs:
                s = s.replace(a, "<base>")
            return ("p" if isinstance(o, PurePath) else "s", s)
        if isinstance(o, bytes):
            for a in subs:
                o = o.replace(a.encode(), b"<base>")
            return ("b", o)
        if o is None or isinstance(o, (bool, int, float)):
            return o
        if isinstance(o, (list, tuple)):
            return (type(o).__name__, tuple(self.canon(x, subs) for x in o))
        if isinstance(o, dict):
            return ("d", tuple(sorted((repr(self.canon(k, subs)), self.canon(v, subs)) for k, v in o.items())))
        if isinstance(o, (set, frozenset)):
            return ("set", tuple(sorted(repr(self.canon(x, subs)) for x in o)))
        if isinstance(o, (types.FunctionType, types.MethodType, types.BuiltinFunctionType)):
            return ("fn", getattr(o, "__qualname__", repr(o)))
        if hasattr(o, "__dict__"):
            return ("o", type(o).__qualname__, self.fields(o, subs, drop))
        return ("r", type(o).__qualname__, repr(o))

    def fields(self, o, subs, drop=()):
        out = []
        for k in sorted(vars(o)):
            if k in self.skip and o is self.obj or (k,) in drop:
                continue
            sub = tuple(p[1:] for p in drop if len(p) > 1 and p[0] == k)
            out.append((k, self.canon(vars(o)[k], subs, sub)))
        return tuple(out)

    # -- one hash over a folder tree; optionally reports whether any byte names the temp folder
    @staticmethod
    def tree(top, skip=None, needles=()):
        top = Path(top)
        if not os.path.lexists(top):
            return "absent", False
        h, leak = hashlib.sha256(), False
        for dp, dn, fn in os.walk(top):
            dn.sort()
            if skip is not None:
                dn[:] = [d for d in dn if Path(dp) / d != skip]
            for name in dn + sorted(fn):
                p = Path(dp) / name
                rel = str(p.relative_to(top))
                st = os.lstat(p)
                if stat.S_ISLNK(st.st_mode):
                    t = os.readlink(p)
                    h.update(("l\0%s\0%s\0" % (rel, t)).encode())
                    leak = leak or any(n.decode() in t for n in needles)
                elif stat.S_ISDIR(st.st_mode):
                    h.update(("d\0%s\0%o\0" % (rel, st.st_mode & 0o7777)).encode())
                else:
                    data = p.read_bytes()
                    h.update(("f\0%s\0%o\0%s\0" % (rel, st.st_mode & 0o7777, hashlib.sha256(data).hexdigest())).encode())
                    if needles and not leak:
                        if "/objects/pack/" in "/" + rel.replace(os.sep, "/"):
                            leak = True
                        if "/objects/" in "/" + rel.replace(os.sep, "/"):
                            try:
                                data = data + b"\0" + zlib.decompress(data)
                            except zlib.error:
                                pass
                        leak = leak or any(n in data for n in needles)
        return h.hexdigest(), leak

    def rebase(self, o, pairs):
        """A copy of o with the template's temp folder renamed to this test's (fields and return values only)."""
        if isinstance(o, str):
            s = str(o)
            for a, b in pairs:
                s = s.replace(a, b)
            return s if type(o) is str else type(o)(s)
        if isinstance(o, PurePath):
            return type(o)(self.rebase(str(o), pairs))
        if isinstance(o, bytes):
            for a, b in pairs:
                o = o.replace(a.encode(), b.encode())
            return o
        if isinstance(o, list):
            return [self.rebase(x, pairs) for x in o]
        if isinstance(o, tuple):
            return tuple(self.rebase(x, pairs) for x in o)
        if isinstance(o, dict):
            return {self.rebase(k, pairs): self.rebase(v, pairs) for k, v in o.items()}
        if isinstance(o, (set, frozenset)):
            return type(o)(self.rebase(x, pairs) for x in o)
        if hasattr(o, "__dict__") and not isinstance(o, (type, types.FunctionType, types.MethodType)):
            c = copy.copy(o)
            for k, v in vars(o).items():
                setattr(c, k, self.rebase(v, pairs))
            return c
        return o

    def get(self, o, path):
        for k in path:
            o = getattr(o, k)
        return o

    def __call__(self, fn):
        @functools.wraps(fn)
        def run(*args, **kw):
            if self.depth:
                return fn(*args, **kw)
            obj = self.obj = args[0]
            base, root = Path(self.base(obj)), Path(self.root(obj))
            subs = sorted({str(base), os.path.realpath(base)}, key=len, reverse=True)
            needles = tuple(s.encode() for s in subs)
            before = dict(self.fields(obj, subs, self.grow))
            key = hashlib.sha256(repr((
                fn.__qualname__, self.canon(args[1:], subs), self.canon(kw, subs), sorted(before.items()),
                os.environ.get("TZ"), int(time.time() // self.SLOT),
                self.tree(root)[0], self.tree(base, skip=root)[0])).encode()).hexdigest()
            hit = self.memo.get(key)
            if hit is not None:
                self.hits += 1
                tpl, tb, attrs, deltas, ret = hit
                pairs = sorted({(tb[0], str(base)), (tb[1], os.path.realpath(base))},
                               key=lambda x: len(x[0]), reverse=True)
                if os.path.lexists(root):
                    shutil.rmtree(root)
                root.parent.mkdir(parents=True, exist_ok=True)
                shutil.copytree(tpl, root, symlinks=True)
                for k, v in attrs.items():
                    setattr(obj, k, self.rebase(copy.deepcopy(v), pairs))
                for path, d in deltas:
                    g = self.get(obj, path)
                    if isinstance(g, list):
                        g.extend(self.rebase(copy.deepcopy(d), pairs))
                    else:
                        g |= self.rebase(d, pairs)
                return obj if ret is _Stages else self.rebase(copy.deepcopy(ret), pairs)
            self.misses += 1
            side = self.tree(base, skip=root)[0]
            grow0 = []
            for path in self.grow:
                g = self.get(obj, path)
                grow0.append(len(g) if isinstance(g, list) else set(g))
            self.depth += 1
            try:
                ret = fn(*args, **kw)
            finally:
                self.depth -= 1
            if key in self.never:
                return ret
            after = dict(self.fields(obj, subs, self.grow))
            attrs = {k: vars(obj)[k] for k in after if before.get(k) != after[k]}
            deltas = []
            for path, g0 in zip(self.grow, grow0):
                g = self.get(obj, path)
                deltas.append((path, list(g[g0:]) if isinstance(g, list) else set(g) - g0))
            keep = (set(before) <= set(after)
                    and not any(p[0] in attrs and len(p) > 1 for p in self.grow)
                    and self.tree(base, skip=root)[0] == side
                    and os.path.isdir(root) and not os.path.islink(root)
                    and not self.tree(root, needles=needles)[1])
            if not keep:
                self.never.add(key)
                return ret
            if self.dir is None:
                self.dir = Path(tempfile.mkdtemp(prefix="dds-stage-"))
                atexit.register(shutil.rmtree, self.dir, True)
            self.n += 1
            tpl = self.dir / ("t%04d" % self.n)
            shutil.copytree(root, tpl, symlinks=True)
            self.memo[key] = (tpl, (str(base), os.path.realpath(base)), copy.deepcopy(attrs), copy.deepcopy(deltas),
                              _Stages if ret is obj else copy.deepcopy(ret))
            return ret
        return run


_stage = _Stages(base=lambda r: r.base, root=lambda r: r.root)


# --------------------------------------------------------------------------------------------------------------
# the harness: scratch repos, the process runner, snapshots
# --------------------------------------------------------------------------------------------------------------
def pick_python():
    """The interpreter that runs every script: this one when it reads python3 or python3.N, else python3 on PATH."""
    exe = sys.executable or ""
    if exe and PY3_RE.match(os.path.basename(exe)):
        return exe
    found = shutil.which("python3")
    return found or exe


PY = pick_python()

SPY_TEMPLATE = '''import json, os, subprocess, sys
LOG = @LOG@
REAL = @REAL@
with open(LOG, "a") as fh:
    fh.write(json.dumps({"orig_argv": list(getattr(sys, "orig_argv", [])), "argv": list(sys.argv),
                         "cwd": os.getcwd(), "isolated": sys.flags.isolated}) + chr(10))
sys.exit(subprocess.call([sys.executable, "-I", REAL] + sys.argv[1:]))
'''

AUDIT_WRAPPER = '''import json, os, runpy, sys
LOG = @LOG@
WANT = ("subprocess.Popen", "os.system", "os.exec", "os.posix_spawn", "os.spawn")


def hook(event, args):
    if event not in WANT:
        return
    try:
        if event == "subprocess.Popen":
            rec = {"event": event, "exe": args[0], "argv": args[1]}
        elif event == "os.system":
            rec = {"event": event, "argv": args[0]}
        elif event in ("os.exec", "os.posix_spawn"):
            rec = {"event": event, "exe": args[0], "argv": args[1]}
        else:
            rec = {"event": event, "exe": args[1], "argv": args[2]}
        with open(LOG, "a") as fh:
            fh.write(json.dumps(rec, default=str) + chr(10))
    except Exception:
        pass


sys.addaudithook(hook)
script = sys.argv[1]
sys.argv = [script] + sys.argv[2:]
runpy.run_path(script, run_name="__main__")
'''


def render_toml(public_locators=("pub:*",), private_models=("m1", "m3"), read_tools=("reader-a",),
                sources_dir=None, ledger=False, pipeline_scripts=None):
    """The G0 config text. `private_models=None` leaves the key out."""
    out = ['schema = "truth-design-docs/1"']
    if sources_dir is not None:
        out.append(f"sources_dir = {json.dumps(sources_dir)}")
    if ledger:
        out.append("ledger = true")
    if pipeline_scripts is not None:
        out.append(f"pipeline_scripts = {json.dumps(pipeline_scripts)}")
    out.append(f"read_tools = {json.dumps(list(read_tools))}")
    out.append(f"public_locators = {json.dumps(list(public_locators))}")
    if private_models is not None:
        out.append(f"private_models = {json.dumps(list(private_models))}")
    out += ["", "[roots]", 'pub = "public"', 'notes = "notes"', "", "[owner]", 'handle = "own"']
    for handle in ("ann", "bob"):
        out += ["", "[[stakeholders]]", f'handle = "{handle}"', 'role = "lead"', "signs = []", 'channel = "desk"']
    return "\n".join(out) + "\n"


def clean_env(home, extra=None):
    """The child environment: PATH, a scratch HOME, git isolation, and the locale and clock variables the test's
    own environment has. Nothing else passes (T9)."""
    env = {"PATH": os.environ.get("PATH") or "/usr/bin:/bin", "HOME": str(home), "GIT_CONFIG_GLOBAL": "/dev/null",
           "GIT_CONFIG_NOSYSTEM": "1", "GIT_TERMINAL_PROMPT": "0"}
    for key in ("TZ", "LANG", "LC_ALL", "LC_CTYPE", "TMPDIR"):
        if os.environ.get(key):
            env[key] = os.environ[key]
    if extra:
        env.update(extra)
    return env


def snapshot(root):
    """Every file path under root outside the top-level .git, mapped to its sha256, plus the set of folders.
    A symlink (file or folder) records as link:<target> and is never followed."""
    files, dirs = {}, []
    root = str(root)
    for cur, dirnames, filenames in os.walk(root, followlinks=False):
        rel_cur = os.path.relpath(cur, root)
        if rel_cur == ".":
            rel_cur = ""
            dirnames[:] = [d for d in dirnames if d != ".git"]
        keep = []
        for d in sorted(dirnames):
            path = os.path.join(cur, d)
            key = os.path.normpath(os.path.join(rel_cur, d))
            if os.path.islink(path):
                files[key] = "link:" + os.readlink(path)
            else:
                keep.append(d)
                dirs.append(key)
        dirnames[:] = keep
        for name in filenames:
            path = os.path.join(cur, name)
            key = os.path.normpath(os.path.join(rel_cur, name))
            if os.path.islink(path):
                files[key] = "link:" + os.readlink(path)
                continue
            try:
                with open(path, "rb") as fh:
                    files[key] = sha(fh.read())
            except OSError as e:
                files[key] = f"unreadable:{e.errno}"
    return {"files": files, "dirs": sorted(dirs)}


def snapshot_diff(a, b, limit=8):
    out = []
    fa, fb = a["files"], b["files"]
    parts = (("added", sorted(set(fb) - set(fa))), ("removed", sorted(set(fa) - set(fb))),
             ("changed", sorted(k for k in set(fa) & set(fb) if fa[k] != fb[k])),
             ("new folders", sorted(set(b["dirs"]) - set(a["dirs"]))),
             ("gone folders", sorted(set(a["dirs"]) - set(b["dirs"]))))
    for label, items in parts:
        if items:
            out.append(f"{label}: {', '.join(items[:limit])}" + (" ..." if len(items) > limit else ""))
    return "; ".join(out)


def run_script(key, args, work, home, wrapper=None, env_extra=None, real=False):
    """One script call as its own process: python3 -I [wrapper] <script> args, cwd outside the repo, no stdin."""
    script = str(((HERE if (wrapper or real) else SPAWN) / SCRIPT_NAMES[key]).resolve())   # wrapped runs and spy rows (16d/16e name the script path) keep the real file
    cmd = [PY, "-I", "-S"] + ([str(wrapper)] if wrapper else []) + [script] + [str(a) for a in args]
    t0 = now_local()
    try:
        done = subprocess.run(cmd, cwd=str(work), env=clean_env(home, env_extra), stdin=subprocess.DEVNULL,
                              capture_output=True, timeout=TIMEOUT)
        rc = done.returncode
        out = done.stdout.decode("utf-8", "replace")
        err = done.stderr.decode("utf-8", "replace")
    except subprocess.TimeoutExpired:
        rc, out, err = -9, "", "timeout"
    t1 = now_local()
    return rc, out, err, t0, t1, cmd


def ctx(o):
    lines = [f"    argv:   {' '.join(shlex.quote(a) for a in o['argv'])}", f"    exit:   {o['rc']}",
             f"    stdout: {o['out'][:400]!r}", f"    stderr: {o['err'][:400]!r}"]
    if not o["same"]:
        lines.append(f"    the snapshot changed: {o['diff']}")
    return "\n".join(lines)


def need(o, what, expect=0, names_=()):
    """A setup step: it must give the expected outcome, else the test fails at once with the call's context."""
    if expect == 0:
        faults = judge_ok(o, names_)
    elif expect == 1:
        faults = judge_refusal(o, names_)
    else:
        faults = judge_usage(o, names_)
    if faults:
        hint = " (the target script is missing)" if "can't open file" in o["err"] else ""
        pytest.fail(f"setup step failed: {what}{hint}\n  faults: {'; '.join(faults)}\n{ctx(o)}", pytrace=False)
    return o["ans"]


def verdict(faults, *obs, what=""):
    """A row's verdict: any fault fails the row, with the calls that led to it."""
    if faults:
        body = "\n".join(ctx(o) for o in obs if isinstance(o, dict) and "argv" in o)
        raise AssertionError(f"{what}: {'; '.join(faults)}\n{body}")


def make_base():
    base = Path(tempfile.mkdtemp(prefix="dds-src-")).resolve()
    for anc in base.parents:
        if (anc / ".git").exists():
            shutil.rmtree(base, ignore_errors=True)
            pytest.fail("the temp folder sits inside a git checkout; set TMPDIR to a folder outside every "
                        f"repo (the checkout at {anc})", pytrace=False)
    return base


def pipe_sources():
    """The pipeline scripts a variant L repo carries: every non-test .py file except dashboard.py."""
    return sorted(p.name for p in PIPE_SCRIPTS.glob("*.py")
                  if not p.name.startswith("test_") and p.name != "dashboard.py")


def install_pipe(dest):
    got = pipe_sources()
    for must in ("ledger.py", "gate_phase.py"):
        if must not in got:
            pytest.fail(f"setup step failed: the plugin's pipeline scripts folder holds no {must}", pytrace=False)
    dest = Path(dest)
    dest.mkdir(parents=True, exist_ok=True)
    for name in got:
        shutil.copyfile(PIPE_SCRIPTS / name, dest / name)


def drop_at(obj):
    """An Answer with every key named `at` removed at any depth (the one value two runs may differ in)."""
    if isinstance(obj, dict):
        return {k: drop_at(v) for k, v in obj.items() if k != "at"}
    if isinstance(obj, list):
        return [drop_at(v) for v in obj]
    return obj


def flip_byte(path):
    data = Path(path).read_bytes()
    Path(path).write_bytes(bytes([data[0] ^ 1]) + data[1:])


def append_text(path, text):
    with open(path, "ab") as fh:
        fh.write(text.encode("utf-8"))


class Repo:
    """One scratch repo R, with a work folder outside it, a scratch HOME and a log folder."""

    def __init__(self):
        self.base = make_base()
        self.root = self.base / "repo"
        self.work = self.base / "work"
        self.home = self.base / "home"
        self.real = self.base / "real"
        self.logs = self.base / "logs"
        for d in (self.root, self.work, self.home, self.logs):
            d.mkdir()
        self.text = {}
        self.pins = {}
        self.win = {}
        self.cfg = {}
        self.variant_l = False
        self.level = -1
        self.intent = None
        self.g1_dc = None
        self.after_g2_sources = None
        self.after_g2_register = None
        self.spy_log = None

    def close(self):
        shutil.rmtree(self.base, ignore_errors=True)

    # ---- plain helpers
    def git(self, *args, cwd=None):
        done = subprocess.run(["git", *args], cwd=str(cwd or self.root), env=clean_env(self.home),
                              stdin=subprocess.DEVNULL, capture_output=True, timeout=TIMEOUT)
        if done.returncode != 0:
            pytest.fail(f"setup step failed: git {' '.join(args)}\n{done.stderr.decode('utf-8', 'replace')[:400]}",
                        pytrace=False)
        return done.stdout.decode("utf-8", "replace")

    def put(self, rel, data):
        path = self.root / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(data.encode("utf-8") if isinstance(data, str) else data)
        return path

    def read(self, rel):
        return (self.root / rel).read_bytes()

    def exists(self, rel):
        return os.path.lexists(self.root / rel)

    # ---- calls
    def call(self, key, args, snap=True, env_extra=None, wrapper=None):
        before = snapshot(self.root) if snap else None
        rc, out, err, t0, t1, cmd = run_script(key, args, self.work, self.home, wrapper, env_extra, real=bool(self.spy_log))
        after = snapshot(self.root) if snap else None
        same = True if not snap else before == after
        short = [a.replace(str(self.base), "<tmp>").replace(str(HERE), "<skill>") for a in cmd[1:]]
        return {"rc": rc, "out": out, "err": err, "same": same, "t0": t0.isoformat(), "t1": t1.isoformat(),
                "argv": short, "ans": one_line_json(out), "diff": "" if same else snapshot_diff(before, after)}

    def sp(self, *args, **kw):
        return self.call("SP", ["--repo", str(self.root), *args], **kw)

    def co(self, *args, **kw):
        return self.call("CO", ["--repo", str(self.root), "--slug", SLUG, *args], **kw)

    def dc(self, *args, **kw):
        return self.call("DC", ["--repo", str(self.root), "--slug", SLUG, *args], **kw)

    def ro(self, *args, **kw):
        return self.call("RO", ["--repo", str(self.root), "--slug", SLUG, *args], **kw)

    def rv(self, *args, **kw):
        return self.call("RV", ["--repo", str(self.root), "--slug", SLUG, *args], **kw)

    # ---- state readers
    def index_rel(self):
        sd = self.cfg.get("sources_dir")
        return (sd.rstrip("/") + "/index.jsonl") if sd else INDEX_REL

    def index_text(self):
        path = self.root / self.index_rel()
        return path.read_text(encoding="utf-8") if path.exists() else ""

    def index_state(self):
        path = self.root / self.index_rel()
        if not path.exists():
            return ["", None]
        return [path.read_text(encoding="utf-8"), path.stat().st_mtime_ns]

    def index_lines(self):
        return [obj for _, obj in parse_index(self.index_text()) if obj] if self.index_text() else []

    def captured(self):
        """{id: bytes} read from the captured files on disk, for the ids this repo pinned and still holds."""
        out = {}
        for iid, pin in self.pins.items():
            path = self.root / pin["rel"]
            if path.is_file():
                out[iid] = path.read_bytes()
        return out

    def ledger_rows(self):
        path = self.root / ".truth" / "ledger.jsonl"
        if not path.exists():
            return []
        rows = []
        for n, ln in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
            if not ln.strip():
                continue
            try:
                rows.append(json.loads(ln))
            except ValueError:
                pytest.fail(f"setup step failed: ledger line {n} does not parse as JSON", pytrace=False)
        return rows

    def result(self):
        path = self.root / RESULT_REL
        if not path.exists():
            return None
        try:
            return json.loads(path.read_text(encoding="utf-8"))
        except ValueError:
            return "unparsable"

    def spy_lines(self):
        if not self.spy_log or not Path(self.spy_log).exists():
            return []
        return [json.loads(ln) for ln in Path(self.spy_log).read_text(encoding="utf-8").splitlines() if ln.strip()]

    # ---- builders
    @_stage
    def init(self, **cfg):
        self.cfg = dict(cfg)
        self.git("init", "-q")
        self.git("config", "user.name", "Acme Tester")
        self.git("config", "user.email", "tester@acme.invalid")
        self.git("config", "commit.gpgsign", "false")
        for rel in ("notes/ann.txt", "notes/bob.txt", "public/a.txt"):
            text = nonce_file_text()
            self.text[rel] = text
            self.put(rel, text)
        self.put(".truth/design-docs.toml", render_toml(**cfg))
        self.level = 0

    @_stage
    def init_l(self, **cfg):
        self.variant_l = True
        self.init(ledger=True, pipeline_scripts="pipe", **cfg)
        install_pipe(self.root / "pipe")

    def install_spy(self):
        """Replace R/pipe/gate_phase.py with the spy; the real set lives in real/ outside R."""
        install_pipe(self.real)
        self.spy_log = self.logs / "spy.jsonl"
        src = (SPY_TEMPLATE.replace("@LOG@", repr(str(self.spy_log)))
               .replace("@REAL@", repr(str(self.real / "gate_phase.py"))))
        (self.root / "pipe" / "gate_phase.py").write_text(src, encoding="utf-8")

    def audit_wrapper(self):
        log = self.logs / "audit.jsonl"
        path = self.logs / "audit_wrapper.py"
        path.write_text(AUDIT_WRAPPER.replace("@LOG@", repr(str(log))), encoding="utf-8")
        return path, log

    def pin(self, kind, locator, ext, data, model="m1", tool=None, expect_id=None, extra=()):
        """SP next-id, place the captured file, SP add with the printed id."""
        o = self.sp("next-id")
        ans = need(o, "SP next-id")
        iid = ans.get("id")
        if not isinstance(iid, str):
            pytest.fail(f"setup step failed: SP next-id gave no string id\n{ctx(o)}", pytrace=False)
        if expect_id is not None and iid != expect_id:
            pytest.fail(f"setup step failed: SP next-id gave {iid}, want {expect_id}\n{ctx(o)}", pytrace=False)
        rel = f".truth/sources/{iid}.{ext}"
        self.put(rel, data)
        args = ["add", "--id", iid, "--kind", kind, "--locator", locator, "--file", rel, "--model", model]
        if tool:
            args += ["--tool", tool]
        args += list(extra)
        o = self.sp(*args)
        need(o, f"SP add {iid}")
        self.pins[iid] = {"kind": kind, "locator": locator, "ext": ext, "rel": rel, "model": model, "tool": tool,
                          "data": data.encode("utf-8") if isinstance(data, str) else data}
        self.win[iid] = [o["t0"], o["t1"]]
        return iid

    def pins_g1(self, count=4):
        """The first `count` pins of G1 (no check run): S-01 session, S-02 and S-03 transcripts, S-04 system."""
        specs = [("session", "session:own-01", "md", None, "m1", None),
                 ("transcript", "notes:ann.txt", "txt", "notes/ann.txt", "m1", None),
                 ("transcript", "notes:bob.txt", "txt", "notes/bob.txt", "m1", None),
                 ("system", "pub:a.txt", "txt", "public/a.txt", "m2", "reader-a")]
        for k, (kind, loc, ext, src, model, tool) in enumerate(specs[:count], 1):
            data = nonce_file_text() if src is None else self.text[src]
            self.pin(kind, loc, ext, data, model=model, tool=tool, expect_id=f"S-{k:02d}")

    @_stage
    def _g1(self):
        self.pins_g1()
        o = self.dc("--only", "sources")
        need(o, "DC --only sources after the pins")
        self.g1_dc = [o["t0"], o["t1"]]

    @_stage
    def _g2(self):
        need(self.co("open"), "CO open")
        need(self.co("value", "add", "--handle", "own", "--text", phrase(), "--cite", "S-01#L1-2",
                     "--status", "confirmed"), "CO value add (own)")
        need(self.co("value", "add", "--handle", "ann", "--text", phrase(), "--cite", "S-02#L1-2"),
             "CO value add (ann)")
        need(self.co("value", "add", "--handle", "bob", "--text", phrase(), "--cite", "S-03#L1-2"),
             "CO value add (bob)")
        need(self.co("concern", "add", "--handle", "ann", "--value", "VAL-ann-01", "--cite", "S-02#L3-4",
                     "--text", "What if " + phrase()), "CO concern add (ann)")
        need(self.co("concern", "add", "--handle", "bob", "--value", "VAL-bob-01", "--cite", "S-03#L3-4",
                     "--text", "What if " + phrase()), "CO concern add (bob)")
        self.intent = phrase()
        need(self.co("decision", "add", "--area", "X", "--title", "t", "--intent", "every " + self.intent,
                     "--concern", "CON-ann-01", "--concern", "CON-bob-01"), "CO decision add")
        need(self.co("decision", "confirm", "--id", "D-X-01", "--cite", "S-01#L5-6"), "CO decision confirm")
        need(self.dc("--only", "sources"), "DC --only sources after the register")
        self.after_g2_sources = self.result()
        need(self.dc("--only", "register"), "DC --only register after the register")
        self.after_g2_register = self.result()

    @_stage
    def _g3(self):
        block = (f"#### E-X-01 · t\nCites: D-X-01\nIntent: every {self.intent}\n"
                 f"Decision: {phrase()} (S-04#L1-2)\nWhy this one: {phrase()}\nWhat the other costs: {phrase()}\n"
                 f"What this one costs: {phrase()}\nConfirms (draft): ann, bob\n")
        self.put(DESIGN_REL, block)
        for group in ("sources", "register", "elements"):
            need(self.dc("--only", group), f"DC --only {group} after the element")

    def round_to_grade(self, grade):
        """G4's steps up to its grade call, the grade being `grade` (row 43e of the claims doc reads G4 with the
        grade miss); returns the grader call id the Answer printed."""
        need(self.ro("start", "--drafter-model", "m1", "--cause", "S-04#L1-2"), "RO start")
        need(self.ro("question", "add", "--round", "1", "--element", "E-X-01", "--kind", "restate",
                     "--text", phrase()), "RO question add")
        need(self.ro("answer", "--round", "1", "--question", "Q-r01-01", "--kind", "answer", "--text", phrase(8)),
             "RO answer")
        call = need(self.ro("call", "--round", "1", "--role", "grader", "--model", "m3", "--input", "A-r01-01",
                            "--input", "E-X-01"), "RO call")
        call_id = str(call.get("call", "1:1"))
        need(self.ro("grade", "--round", "1", "--question", "Q-r01-01", "--answer", "A-r01-01", "--grade", grade,
                     "--call", call_id, "--support", "L1-2"), f"RO grade ({grade})")
        return call_id

    @_stage
    def _g4(self):
        self.round_to_grade("match")
        need(self.dc(), "DC (full) before ready")
        need(self.ro("ready", "--round", "1"), "RO ready")
        need(self.dc(), "DC (full) after ready")

    @_stage
    def _g5(self):
        need(self.rv("release"), "RV release")

    @_stage
    def _g6(self):
        need(self.rv("record", "--packet", PACKET, "--element", "E-X-01", "--handle", "ann", "--verdict", "yes",
                     "--cite", "S-02#L5-6"), "RV record (ann)")
        need(self.rv("record", "--packet", PACKET, "--element", "E-X-01", "--handle", "bob", "--verdict", "yes",
                     "--cite", "S-03#L5-6"), "RV record (bob)")
        need(self.dc("--signoff"), "DC --signoff")

    @_stage
    def _g7(self):
        need(self.dc("--handoff"), "DC --handoff")
        need(self.dc("--handoff", "--check"), "DC --handoff --check")

    def build(self, n, variant_l=False, **cfg):
        """Build the repo up to G<n>: G0 first (config from cfg), then each step in order."""
        if self.level < 0:
            if variant_l:
                self.init_l(**cfg)
            else:
                self.init(**cfg)
        for k in range(self.level + 1, n + 1):
            getattr(self, f"_g{k}")()
            self.level = k
        return self

    def fresh_clone(self):
        """G7 with every file git does not ignore committed, then a clone; returns a view of this Repo whose
        root is the clone."""
        self.git("add", "-A")
        self.git("commit", "-q", "-m", "snapshot")
        clone = self.base / "clone"
        self.git("clone", "-q", str(self.root), str(clone), cwd=self.base)
        if (clone / ".truth" / "sources").exists():
            pytest.fail("setup step failed: the clone holds .truth/sources/, so the skill's .truth/.gitignore "
                        "does not ignore the captured files", pytrace=False)
        view = copy.copy(self)
        view.root = clone
        return view


@pytest.fixture
def repo():
    r = Repo()
    try:
        yield r
    finally:
        r.close()


def run_b_o():
    """B_o for claim 16 (live): the real driver on a scratch repo with a scratch checker that passes. Run twice on
    the same bytes, then once more with --force, which writes a second row."""
    base = make_base()
    try:
        repo_dir, real, home, work = base / "repo", base / "real", base / "home", base / "work"
        for d in (repo_dir, real, home, work):
            d.mkdir()
        env = clean_env(home)
        done = subprocess.run(["git", "init", "-q"], cwd=str(repo_dir), env=env, stdin=subprocess.DEVNULL,
                              capture_output=True, timeout=TIMEOUT)
        if done.returncode != 0:
            pytest.fail("B_o setup: git init failed", pytrace=False)
        install_pipe(real)
        (repo_dir / "a.txt").write_text(nonce_file_text(), encoding="utf-8")
        checker = work / "checker.py"
        checker.write_text("import sys\nsys.exit(0)\n", encoding="utf-8")

        def drive(*extra):
            cmd = [PY, "-I", str(real / "gate_phase.py"), "--repo", str(repo_dir), "--slug", SLUG,
                   "--stage", "design-sources", "--input", "a.txt", *extra, "--", PY, "-I", str(checker)]
            got = subprocess.run(cmd, cwd=str(work), env=env, stdin=subprocess.DEVNULL, capture_output=True,
                                 timeout=TIMEOUT)
            ans = one_line_json(got.stdout.decode("utf-8", "replace"))
            if ans is None:
                pytest.fail("B_o: the real driver printed no JSON line: "
                            + got.stderr.decode("utf-8", "replace")[:300], pytrace=False)
            return ans

        def rows():
            path = repo_dir / ".truth" / "ledger.jsonl"
            if not path.exists():
                return 0
            return len(gate_rows([json.loads(ln) for ln in path.read_text(encoding="utf-8").splitlines()
                                  if ln.strip()]))

        first = drive()
        n1 = rows()
        second = drive()
        n2 = rows()
        forced = drive("--force")
        n3 = rows()
        return {"first": first, "second": second, "rows_after_first": n1, "rows_after_second": n2,
                "forced": forced, "rows_after_forced": n3}
    finally:
        shutil.rmtree(base, ignore_errors=True)


# --------------------------------------------------------------------------------------------------------------
# row helpers
# --------------------------------------------------------------------------------------------------------------
OLD_NS = 1_000_000_000 * 10 ** 9


@contextlib.contextmanager
def scratch_repo():
    """A second Repo for a row's twin on a different config."""
    r = Repo()
    try:
        yield r
    finally:
        r.close()


def add_args(iid, kind, locator, rel, model="m1", tool=None, extra=()):
    args = ["add", "--id", iid, "--kind", kind, "--locator", locator, "--file", rel, "--model", model]
    if tool:
        args += ["--tool", tool]
    return args + list(extra)


def clear(path):
    """Remove a file, a link or a folder so the next case starts clean (a folder is removed whole)."""
    p = Path(path)
    if p.is_symlink() or p.is_file():
        p.unlink()
    elif p.is_dir():
        shutil.rmtree(p)


def put_capture(repo, iid, ext="txt", data=None):
    """Place the captured file for `iid` where SP add wants it; returns its repo-relative path."""
    rel = f".truth/sources/{iid}.{ext}"
    repo.put(rel, nonce_file_text() if data is None else data)
    return rel


def age_index(repo):
    """Fix the index's modification time at a known old value, so a rewrite shows."""
    path = repo.root / repo.index_rel()
    if path.exists():
        os.utime(path, ns=(OLD_NS, OLD_NS))


def sp_refused(repo, args, need=()):
    """One SP call that must be refused: the refusal triple, and the index's bytes and mtime unchanged."""
    age_index(repo)
    before = repo.index_state()
    o = repo.sp(*args)
    return o, judge_refusal(o, need) + judge_unchanged({"before": before, "after": repo.index_state()})


def sp_usage(repo, args, err_names=()):
    """One SP call that must give the usage triple, with the index's bytes and mtime unchanged."""
    age_index(repo)
    before = repo.index_state()
    o = repo.sp(*args)
    return o, judge_usage(o, err_names) + judge_unchanged({"before": before, "after": repo.index_state()})


def all_kinds(repo, **cfg):
    """G0 plus the four G1 pins plus one mcp pin (S-05): every kind once."""
    repo.init(**cfg)
    repo.pins_g1()
    repo.pin("mcp", '{"args":{"q":1},"tool":"reader-a"}', "txt", nonce_file_text(), model="m2", tool="reader-a",
             expect_id="S-05")


def tag(label, faults):
    return [f"{label}: {x}" for x in faults]


# --------------------------------------------------------------------------------------------------------------
# claim 11: the pin (R-DDS-06)
# --------------------------------------------------------------------------------------------------------------
def test_row_11a_next_id_counts_up(repo):
    """@claim C-DDS-11 — row 11a: next-id prints S-01 with no index and S-04 after three lines; its keys are
    exactly ok, exit and id; it writes nothing and consumes nothing."""
    repo.init()
    obs = [repo.sp("next-id"), repo.sp("next-id")]
    faults = judge_next_id(obs[0], "S-01") + judge_next_id(obs[1], "S-01")
    repo.put(repo.index_rel(), "")
    obs.append(repo.sp("next-id"))
    faults += tag("empty index file", judge_next_id(obs[2], "S-01"))
    clear(repo.root / repo.index_rel())
    repo.pins_g1(3)
    obs.append(repo.sp("next-id"))
    faults += tag("after three lines", judge_next_id(obs[3], "S-04"))
    verdict(faults, *obs, what="row 11a")


def test_row_11b_tool_off_read_tools_refused(repo):
    """@claim C-DDS-11 — row 11b: a --tool that read_tools does not list gives the refusal triple, with the
    index bytes and modification time equal (kinds system, transcript and mcp); the listed tool is the twin."""
    repo.init()
    repo.pins_g1(1)
    obs, faults = [], []
    cases = (("system", "pub:a.txt", "m2"), ("transcript", "notes:ann.txt", "m1"),
             ("mcp", '{"args":{"q":1},"tool":"reader-b"}', "m2"))
    for kind, loc, model in cases:
        rel = put_capture(repo, "S-02")
        o, f = sp_refused(repo, add_args("S-02", kind, loc, rel, model, "reader-b"))
        obs.append(o)
        faults += tag(f"{kind} with --tool reader-b", f)
        clear(repo.root / rel)
    rel = put_capture(repo, "S-02")
    twin = repo.sp(*add_args("S-02", "system", "pub:a.txt", rel, "m2", "reader-a"))
    obs.append(twin)
    faults += tag("twin with --tool reader-a", judge_ok(twin))
    verdict(faults, *obs, what="row 11b")


def test_row_11c_listed_tool_adds_one_line(repo):
    """@claim C-DDS-11 — row 11c: the same pin with --tool reader-a (on read_tools) adds exactly one line, and
    every earlier line stays byte for byte."""
    repo.init()
    repo.pins_g1(1)
    rel = put_capture(repo, "S-02")
    before = repo.index_text()
    o = repo.sp(*add_args("S-02", "system", "pub:a.txt", rel, "m2", "reader-a"))
    after = repo.index_text()
    faults = judge_ok(o) + judge_added_one({"before": before, "after": after})
    new = parse_index(after)[-1][1] if after else None
    faults += tag("the new line", judge_line_fields({
        "line": new, "want": {"id": "S-02", "kind": "system", "locator": "pub:a.txt", "model": "m2"}}))
    verdict(faults, o, what="row 11c")


def test_row_11d_id_must_equal_next_id(repo):
    """@claim C-DDS-11 — row 11d: --id S-05 (and --id S-03) while next-id says S-02 is refused with the index
    unchanged; --id S-02 is the twin."""
    repo.init()
    repo.pins_g1(1)
    obs, faults = [], []
    for bad in ("S-05", "S-03"):
        rel = put_capture(repo, bad)
        o, f = sp_refused(repo, add_args(bad, "system", "pub:a.txt", rel, "m2", "reader-a"))
        obs.append(o)
        faults += tag(f"--id {bad}", f)
    rel = put_capture(repo, "S-02")
    twin = repo.sp(*add_args("S-02", "system", "pub:a.txt", rel, "m2", "reader-a"))
    obs.append(twin)
    faults += tag("twin --id S-02", judge_ok(twin))
    verdict(faults, *obs, what="row 11d")


def test_row_11e_session_refuses_a_tool(repo):
    """@claim C-DDS-11 — row 11e: a session source with --tool reader-a is refused; the same pin without
    --tool is the twin."""
    repo.init()
    repo.pins_g1(1)
    rel = put_capture(repo, "S-02", "md")
    o, f = sp_refused(repo, add_args("S-02", "session", "session:own-02", rel, "m1", "reader-a"))
    twin = repo.sp(*add_args("S-02", "session", "session:own-02", rel, "m1"))
    verdict(tag("session with --tool", f) + tag("twin without --tool", judge_ok(twin)), o, twin, what="row 11e")


def test_row_11f_bad_locators_refused(repo):
    """@claim C-DDS-11 — row 11f: the locators /abs/path, pub:../x and zz:a.txt (an alias that [roots] lacks)
    are refused for the kinds system and transcript; a good locator of each kind is the twin."""
    repo.init()
    repo.pins_g1(1)
    obs, faults = [], []
    rel = put_capture(repo, "S-02")
    for kind, tool in (("system", "reader-a"), ("transcript", None)):
        for loc in ("/abs/path", "pub:../x", "zz:a.txt"):
            o, f = sp_refused(repo, add_args("S-02", kind, loc, rel, "m1", tool))
            obs.append(o)
            faults += tag(f"{kind} locator {loc}", f)
    for kind, loc, tool, iid in (("system", "pub:a.txt", "reader-a", "S-02"),
                                 ("transcript", "notes:ann.txt", None, "S-03")):
        rel = put_capture(repo, iid)
        twin = repo.sp(*add_args(iid, kind, loc, rel, "m1", tool))
        obs.append(twin)
        faults += tag(f"twin {kind} {loc}", judge_ok(twin))
    verdict(faults, *obs, what="row 11f")


def test_row_11g_bad_captured_files_refused(repo):
    """@claim C-DDS-11 — row 11g: a captured file outside .truth/sources/, named for another id, with the
    extension TXT, with a nine-letter extension, a folder, a link leading out of the repo, or absent is refused
    with the index unchanged; a regular file named .truth/sources/S-02.txt is the twin."""
    repo.init()
    repo.pins_g1(1)
    outside = repo.base / "outside"
    outside.mkdir()
    (outside / "x.txt").write_text(nonce_file_text(), encoding="utf-8")
    src = repo.root / ".truth" / "sources"
    obs, faults = [], []

    def refuse(label, rel, make=None, undo=()):
        if make:
            make()
        o, f = sp_refused(repo, add_args("S-02", "system", "pub:a.txt", rel, "m2", "reader-a"))
        obs.append(o)
        faults.extend(tag(label, f))
        for p in undo:
            clear(repo.root / p)

    refuse("a file outside .truth/sources/", "notes/S-02.txt", lambda: repo.put("notes/S-02.txt", nonce_file_text()),
           ["notes/S-02.txt"])
    refuse("a file named for another id", ".truth/sources/S-03.txt", lambda: put_capture(repo, "S-03"),
           [".truth/sources/S-03.txt"])
    refuse("extension TXT", ".truth/sources/S-02.TXT", lambda: repo.put(".truth/sources/S-02.TXT", nonce_file_text()),
           [".truth/sources/S-02.TXT"])
    refuse("a nine-letter extension", ".truth/sources/S-02.abcdefghi",
           lambda: repo.put(".truth/sources/S-02.abcdefghi", nonce_file_text()), [".truth/sources/S-02.abcdefghi"])
    refuse("a folder", ".truth/sources/S-02.txt", lambda: (src / "S-02.txt").mkdir(), [".truth/sources/S-02.txt"])
    refuse("a link leading out of the repo", ".truth/sources/S-02.txt",
           lambda: os.symlink(str(outside / "x.txt"), str(src / "S-02.txt")), [".truth/sources/S-02.txt"])
    refuse("no captured file at all", ".truth/sources/S-02.txt")
    rel = put_capture(repo, "S-02")
    twin = repo.sp(*add_args("S-02", "system", "pub:a.txt", rel, "m2", "reader-a"))
    obs.append(twin)
    faults += tag("twin with a regular file", judge_ok(twin))
    verdict(faults, *obs, what="row 11g")


def test_row_11h_mcp_locator_refused(repo):
    """@claim C-DDS-11 — row 11h: kind mcp with a locator that is not JSON, and with --tool reader-a while the
    locator names the tool reader-b, is refused; a locator whose tool equals --tool is the twin."""
    repo.init()
    repo.pins_g1(1)
    rel = put_capture(repo, "S-02")
    obs, faults = [], []
    for label, loc in (("a locator that is not JSON", "not json " + word()),
                       ("a locator that names another tool", '{"args":{"q":1},"tool":"reader-b"}')):
        o, f = sp_refused(repo, add_args("S-02", "mcp", loc, rel, "m2", "reader-a"))
        obs.append(o)
        faults += tag(label, f)
    twin = repo.sp(*add_args("S-02", "mcp", '{"args":{"q":1},"tool":"reader-a"}', rel, "m2", "reader-a"))
    obs.append(twin)
    faults += tag("twin with a matching tool", judge_ok(twin))
    verdict(faults, *obs, what="row 11h")


def test_row_11i_tool_required_for_system_and_mcp(repo):
    """@claim C-DDS-11 — row 11i: kind system without --tool exits 1 (and so does kind mcp); the same pin with
    --tool reader-a is the twin."""
    repo.init()
    repo.pins_g1(1)
    rel = put_capture(repo, "S-02")
    obs, faults = [], []
    for kind, loc in (("system", "pub:a.txt"), ("mcp", '{"args":{"q":1},"tool":"reader-a"}')):
        o, f = sp_refused(repo, add_args("S-02", kind, loc, rel, "m2"))
        obs.append(o)
        faults += tag(f"{kind} without --tool", f)
    twin = repo.sp(*add_args("S-02", "system", "pub:a.txt", rel, "m2", "reader-a"))
    obs.append(twin)
    faults += tag("twin with --tool", judge_ok(twin))
    verdict(faults, *obs, what="row 11i")


def test_row_11j_model_required(repo):
    """@claim C-DDS-11 — row 11j: SP add without --model gives the usage triple; the same call with --model m2
    is the twin."""
    repo.init()
    repo.pins_g1(1)
    rel = put_capture(repo, "S-02")
    args = ["add", "--id", "S-02", "--kind", "system", "--locator", "pub:a.txt", "--file", rel, "--tool", "reader-a"]
    o, f = sp_usage(repo, args)
    twin = repo.sp(*args, "--model", "m2")
    verdict(tag("no --model", f) + tag("twin with --model", judge_ok(twin)), o, twin, what="row 11j")


# --------------------------------------------------------------------------------------------------------------
# claim 12: the index line (R-DDS-07)
# --------------------------------------------------------------------------------------------------------------
def test_row_12a_index_keys(repo):
    """@claim C-DDS-12 — row 12a: every line of the index holds exactly the nine keys, in sorted order in the raw
    text, and the text ends with a newline (all five kinds of pin)."""
    all_kinds(repo)
    text = repo.index_text()
    faults = judge_index_keys({"text": text})
    lines = len(split_lines(text)) if text else 0
    faults += judge_count({"what": "lines in the index (one per pin)", "got": lines, "want": 5})
    verdict(faults, what="row 12a")


def test_row_12b_hash_and_size_from_the_file(repo):
    """@claim C-DDS-12 — row 12b: each line's sha256 and bytes equal the test's own reading of its captured
    file: five plain files plus a sixth (S-06) with accented letters and one CRLF line end, so a size counted in
    characters or a text-mode read shows."""
    all_kinds(repo)
    odd = "caf\u00e9 au lait at the corner stall\r\ncr\u00e8me br\u00fbl\u00e9e for the long table\n"
    repo.pin("session", "session:own-02", "md", odd, model="m1", expect_id="S-06")
    held = repo.captured()
    faults = judge_index_hashes({"text": repo.index_text(), "captured": held})
    if len(held) != 6:
        faults.append("the test holds fewer than 6 captured files")
    elif len(held["S-06"]) == len(held["S-06"].decode("utf-8")) or b"\r\n" not in held["S-06"]:
        faults.append("the sixth captured file lost its accented letters or its CRLF line end")
    verdict(faults, what="row 12b")


def test_row_12c_at_in_the_clock_window(repo):
    """@claim C-DDS-12 — row 12c: each at matches YYYY-MM-DDTHH:MM:SS+-HH:MM and falls between the whole-second
    floors of the clock readings around its own add call."""
    all_kinds(repo)
    verdict(judge_index_at({"text": repo.index_text(), "window": repo.win}), what="row 12c")


def test_row_12d_supersedes_the_latest_earlier_line(repo):
    """@claim C-DDS-12 — row 12d: a second pin of notes:ann.txt stores supersedes S-02 and leaves S-02's line
    byte for byte; a third supersedes the second (the latest earlier line); every other line keeps null."""
    repo.init()
    repo.pins_g1()
    first = repo.index_text()
    repo.pin("transcript", "notes:ann.txt", "txt", nonce_file_text(), model="m1", expect_id="S-05")
    second = repo.index_text()
    repo.pin("transcript", "notes:ann.txt", "txt", nonce_file_text(), model="m1", expect_id="S-06")
    third = repo.index_text()
    faults = tag("second pin", judge_supersedes({"before": first, "after": second, "new_id": "S-05", "want": "S-02",
                                                 "first_id": "S-02"}))
    faults += tag("third pin", judge_supersedes({"before": second, "after": third, "new_id": "S-06", "want": "S-05",
                                                 "first_id": "S-02"}))
    faults += judge_supersedes_null({"text": third, "ids": ["S-01", "S-02", "S-03", "S-04"]})
    verdict(faults, what="row 12d")


def test_row_12e_locator_canonical_form(repo):
    """@claim C-DDS-12 — row 12e: an mcp locator typed with spaces and unsorted keys is stored as compact
    sorted-key JSON; the other kinds store the locator as typed."""
    repo.init()
    repo.pins_g1()
    repo.pin("mcp", '{ "tool": "reader-a", "args": {"b": 1, "a": 2} }', "txt", nonce_file_text(), model="m2",
             tool="reader-a", expect_id="S-05")
    by_id = {obj.get("id"): obj for obj in repo.index_lines()}
    faults = judge_locator({"locator": (by_id.get("S-05") or {}).get("locator"),
                            "want": '{"args":{"a":2,"b":1},"tool":"reader-a"}'})
    for iid in ("S-01", "S-02", "S-03", "S-04"):
        faults += tag(f"{iid} as typed", judge_locator({"locator": (by_id.get(iid) or {}).get("locator"),
                                                        "want": repo.pins[iid]["locator"]}))
    verdict(faults, what="row 12e")


def test_row_12f_duplicate_id_refused(repo):
    """@claim C-DDS-12 — row 12f: after G1, SP add --id S-01 with an otherwise valid pin gives the refusal triple
    with the index bytes and mtime equal; --id S-05 with a fresh capture is the twin."""
    repo.init()
    repo.pins_g1()
    o, f = sp_refused(repo, add_args("S-01", "session", "session:own-02", ".truth/sources/S-01.md", "m1"))
    rel = put_capture(repo, "S-05", "md")
    twin = repo.sp(*add_args("S-05", "session", "session:own-02", rel, "m1"))
    verdict(tag("a duplicate id", f) + tag("twin with the next id", judge_ok(twin)), o, twin, what="row 12f")


def test_row_12g_hash_never_from_a_flag_or_the_environment(repo):
    """@claim C-DDS-12 — row 12g: SP add with --sha256 <64 hex> gives the usage triple; an environment variable
    SHA256 holding the hash of other bytes changes nothing in the stored line, which keeps the file's own hash."""
    repo.init()
    repo.pins_g1(1)
    data = nonce_file_text()
    rel = put_capture(repo, "S-02", data=data)
    args = add_args("S-02", "system", "pub:a.txt", rel, "m2", "reader-a")
    o, f = sp_usage(repo, args + ["--sha256", sha(word().encode())])
    other = sha(word().encode())
    twin = repo.sp(*args, env_extra={"SHA256": other})
    faults = tag("--sha256 flag", f) + tag("twin with SHA256 in the environment", judge_ok(twin))
    line = (repo.index_lines() or [{}])[-1]
    faults += tag("the stored line", judge_line_fields({
        "line": line, "want": {"id": "S-02", "sha256": sha(data.encode("utf-8"))}, "not_want": {"sha256": other}}))
    verdict(faults, o, twin, what="row 12g")


def test_row_12h_sources_dir_decides_the_index_path(repo):
    """@claim C-DDS-12 — row 12h: with sources_dir = "design/src" the index lands at design/src/index.jsonl and no
    file appears under docs/design/sources/; a repo on the default config is the twin."""
    repo.init(sources_dir="design/src")
    repo.pins_g1(2)
    stray = [p for p in (repo.root / "docs" / "design" / "sources").rglob("*") if p.is_file()]
    faults = judge_exists({"want": {"design/src/index.jsonl": True, "docs/design/sources/index.jsonl": False},
                           "got": {p: repo.exists(p) for p in ("design/src/index.jsonl",
                                                               "docs/design/sources/index.jsonl")}})
    faults += judge_count({"what": "files under docs/design/sources/", "got": len(stray), "want": 0})
    with scratch_repo() as twin:
        twin.init()
        twin.pins_g1(1)
        faults += tag("twin on the default config", judge_exists({
            "want": {"docs/design/sources/index.jsonl": True, "design/src/index.jsonl": False},
            "got": {p: twin.exists(p) for p in ("docs/design/sources/index.jsonl", "design/src/index.jsonl")}}))
    verdict(faults, what="row 12h")


# --------------------------------------------------------------------------------------------------------------
# claim 13: the sources check (R-DDS-08)
# --------------------------------------------------------------------------------------------------------------
DECISIONS_REL = "docs/decisions/acme-decisions.md"


def sources_run(repo):
    """DC --only sources: a group mode, so it writes the result file and the snapshot may change."""
    return repo.dc("--only", "sources", snap=False)


def twin_clean(repo):
    """The restored repo: DC --only sources exits 0 with no finding and every row ok."""
    o = sources_run(repo)
    return o, judge_sources(o, {"rc": 0, "no_findings_at_all": True, "all_rows": "ok", "min_rows": 4})


def line_of(repo, iid):
    """The one raw index line of `iid`, read by the test from the index file."""
    hits = [ln for ln in split_lines(repo.index_text()) if json.loads(ln).get("id") == iid]
    if len(hits) != 1:
        pytest.fail(f"setup step failed: the index holds {len(hits)} lines for {iid}, want one", pytrace=False)
    return hits[0]


def test_row_13a_changed_bytes_read_as_hash_mismatch(repo):
    """@claim C-DDS-13 — row 13a: one byte of .truth/sources/S-02.txt changed gives exit 1, a finding hash_mismatch
    naming S-02 and a rows entry for S-02 with state changed; the restored file is the twin."""
    repo.build(3)
    path = repo.root / ".truth/sources/S-02.txt"
    original = path.read_bytes()
    flip_byte(path)
    o = sources_run(repo)
    faults = judge_sources(o, {"rc": 1, "findings": [["hash_mismatch", "S-02"]], "rows": {"S-02": "changed"}})
    path.write_bytes(original)
    twin, f = twin_clean(repo)
    verdict(tag("one byte changed", faults) + tag("twin with the file restored", f), o, twin, what="row 13a")


def test_row_13b_unknown_source_in_each_scanned_file(repo):
    """@claim C-DDS-13 — row 13b: S-99#L1-2 added to the design doc, to the decisions file and to the people file
    each gives exit 1 and a finding unknown_source naming that file's path and S-99; the restored repo is the
    twin."""
    repo.build(3)
    obs, faults = [], []
    for rel in (DESIGN_REL, DECISIONS_REL, PEOPLE_REL):
        path = repo.root / rel
        if not path.is_file():
            pytest.fail(f"setup step failed: {rel} does not exist after the builders ran", pytrace=False)
        original = path.read_bytes()
        append_text(path, f"\nNote: {phrase()} (S-99#L1-2)\n")
        o = sources_run(repo)
        obs.append(o)
        faults += tag(f"S-99 in {rel}", judge_sources(o, {"rc": 1, "findings": [["unknown_source", rel, "S-99"]]}))
        path.write_bytes(original)
    twin, f = twin_clean(repo)
    obs.append(twin)
    verdict(faults + tag("twin with the cites removed", f), *obs, what="row 13b")


def test_row_13c_range_past_the_end(repo):
    """@claim C-DDS-13 — row 13c: S-01#L1-9999 in the design doc (S-01 holds ten lines) gives exit 1 and a finding
    range_past_end naming S-01; S-01#L1-10, the last valid range, is the twin."""
    repo.build(3)
    path = repo.root / DESIGN_REL
    original = path.read_bytes()
    append_text(path, f"\nNote: {phrase()} (S-01#L1-9999)\n")
    o = sources_run(repo)
    faults = judge_sources(o, {"rc": 1, "findings": [["range_past_end", "S-01"]]})
    path.write_bytes(original)
    append_text(path, f"\nNote: {phrase()} (S-01#L1-10)\n")
    twin = sources_run(repo)
    verdict(tag("a range past the end", faults)
            + tag("twin with the last valid range", judge_sources(twin, {"rc": 0, "no_findings_at_all": True})),
            o, twin, what="row 13c")


def test_row_13c_range_one_line_past_the_end(repo):
    """@claim C-DDS-13 — row 13c: S-01#L1-11 in the design doc (S-01 holds ten lines, so the range ends one line
    past the file's end) gives exit 1 and a finding range_past_end naming S-01; S-01#L1-10, the last valid
    range, is the twin."""
    repo.build(3)
    path = repo.root / DESIGN_REL
    original = path.read_bytes()
    append_text(path, f"\nNote: {phrase()} (S-01#L1-11)\n")
    o = sources_run(repo)
    faults = judge_sources(o, {"rc": 1, "findings": [["range_past_end", "S-01"]]})
    path.write_bytes(original)
    append_text(path, f"\nNote: {phrase()} (S-01#L1-10)\n")
    twin = sources_run(repo)
    verdict(tag("a range one line past the end", faults)
            + tag("twin with the last valid range", judge_sources(twin, {"rc": 0, "no_findings_at_all": True})),
            o, twin, what="row 13c")


def test_row_13d_duplicate_index_id(repo):
    """@claim C-DDS-13 — row 13d: a hand-appended copy of S-03's index line gives exit 1 and a finding duplicate_id
    naming S-03; the restored index is the twin."""
    repo.build(3)
    path = repo.root / repo.index_rel()
    original = path.read_bytes()
    append_text(path, line_of(repo, "S-03") + "\n")
    o = sources_run(repo)
    faults = judge_sources(o, {"rc": 1, "findings": [["duplicate_id", "S-03"]]})
    path.write_bytes(original)
    twin, f = twin_clean(repo)
    verdict(tag("a repeated index id", faults) + tag("twin with the index restored", f), o, twin, what="row 13d")


def test_row_13e_findings_sorted_by_file_id_code(repo):
    """@claim C-DDS-13 — row 13e: with the faults of rows 13a to 13d at once, findings holds all four codes and
    equals its own sort by (file, id, code); the unsorted discovery order of the faults differs from that sort."""
    repo.build(3)
    capture = repo.root / ".truth/sources/S-02.txt"
    design = repo.root / DESIGN_REL
    index = repo.root / repo.index_rel()
    kept = {p: p.read_bytes() for p in (capture, design, index)}
    flip_byte(capture)
    append_text(design, f"\nNote: {phrase()} (S-99#L1-2)\nNote: {phrase()} (S-01#L1-9999)\n")
    append_text(index, line_of(repo, "S-03") + "\n")
    o = sources_run(repo)
    faults = judge_sources(o, {"rc": 1, "sorted_findings": True,
                               "min_findings": {"hash_mismatch": 1, "unknown_source": 1, "range_past_end": 1,
                                                "duplicate_id": 1}})
    for p, data in kept.items():
        p.write_bytes(data)
    twin, f = twin_clean(repo)
    verdict(tag("four faults at once", faults) + tag("twin with every file restored", f), o, twin, what="row 13e")


def test_row_13f_absent_file_reads_not_here(repo):
    """@claim C-DDS-13 — row 13f: .truth/sources/S-03.txt deleted gives exit 0, a rows entry for S-03 with state
    not_here, no S-03 row that reads ok and no finding naming S-03; the restored file is the twin."""
    repo.build(3)
    path = repo.root / ".truth/sources/S-03.txt"
    original = path.read_bytes()
    path.unlink()
    o = sources_run(repo)
    faults = judge_sources(o, {"rc": 0, "rows": {"S-03": "not_here"}, "no_ok_row": ["S-03"],
                               "no_finding_naming": ["S-03"], "all_rows_ok_except": ["S-03"]})
    path.write_bytes(original)
    twin, f = twin_clean(repo)
    verdict(tag("a deleted captured file", faults) + tag("twin with the file restored", f), o, twin, what="row 13f")


def test_row_13g_one_cite_gives_one_note(repo):
    """@claim C-DDS-13 — row 13g (a repo with exactly one cite of S-02): after a second pin of S-02's locator the
    check gives exit 0, exactly one note may_be_stale naming S-02 and no finding (one note per cite, R-DDS-08); the
    same repo before the second pin gives no such note."""
    repo.init()
    repo.pins_g1()
    repo.put(DESIGN_REL, f"#### E-X-01 · t\nDecision: {phrase()} (S-02#L1-2)\n")
    before = sources_run(repo)
    repo.pin("transcript", "notes:ann.txt", "txt", nonce_file_text(), model="m1", expect_id="S-05")
    o = sources_run(repo)
    faults = tag("before the second pin", judge_sources(before, {"rc": 0, "no_note_codes": ["may_be_stale"],
                                                                 "no_findings_at_all": True}))
    faults += tag("after the second pin", judge_sources(o, {"rc": 0, "notes": [["may_be_stale", "S-02"]],
                                                            "note_codes_exact": {"may_be_stale": 1},
                                                            "no_findings_at_all": True}))
    verdict(faults, before, o, what="row 13g (one cite)")


def test_row_13g_two_cites_give_two_notes(repo):
    """@claim C-DDS-13 — row 13g (two cites of S-02, in elements E-X-01 and E-X-02 of one design doc): after a second
    pin of S-02's locator the check gives exit 0, exactly two notes may_be_stale naming S-02 (one per cite, R-DDS-08)
    and no finding; the same repo before the second pin gives no such note."""
    repo.init()
    repo.pins_g1()
    repo.put(DESIGN_REL, f"#### E-X-01 · t\nDecision: {phrase()} (S-02#L1-2)\n"
                         f"#### E-X-02 · t\nDecision: {phrase()} (S-02#L2-4)\n")
    before = sources_run(repo)
    repo.pin("transcript", "notes:ann.txt", "txt", nonce_file_text(), model="m1", expect_id="S-05")
    o = sources_run(repo)
    faults = tag("before the second pin", judge_sources(before, {"rc": 0, "no_note_codes": ["may_be_stale"],
                                                                 "no_findings_at_all": True}))
    faults += tag("after the second pin", judge_sources(o, {"rc": 0, "notes": [["may_be_stale", "S-02"]],
                                                            "note_codes_exact": {"may_be_stale": 2},
                                                            "no_findings_at_all": True}))
    verdict(faults, before, o, what="row 13g (two cites)")


def test_row_13g_two_cites_on_one_line_give_two_notes(repo):
    """@claim C-DDS-13 — row 13g (two cites of S-02 with different ranges, S-02#L1-2 and S-02#L3-4, on ONE line of
    one element): after a second pin of S-02's locator the check gives exit 0, exactly two notes may_be_stale naming
    S-02 (one per cite, R-DDS-08, whatever line the cites share) and no finding; the same repo before the second pin
    gives no such note."""
    repo.init()
    repo.pins_g1()
    repo.put(DESIGN_REL, f"#### E-X-01 · t\nDecision: {phrase()} (S-02#L1-2, S-02#L3-4)\n")
    before = sources_run(repo)
    repo.pin("transcript", "notes:ann.txt", "txt", nonce_file_text(), model="m1", expect_id="S-05")
    o = sources_run(repo)
    faults = tag("before the second pin", judge_sources(before, {"rc": 0, "no_note_codes": ["may_be_stale"],
                                                                 "no_findings_at_all": True}))
    faults += tag("after the second pin", judge_sources(o, {"rc": 0, "notes": [["may_be_stale", "S-02"]],
                                                            "note_codes_exact": {"may_be_stale": 2},
                                                            "no_findings_at_all": True}))
    verdict(faults, before, o, what="row 13g (two cites on one line)")


def test_row_13h_inverted_range(repo):
    """@claim C-DDS-13 — row 13h: S-02#L4-2 in the design doc gives exit 1 with a finding of any code; S-02#L2-4
    is the twin."""
    repo.build(3)
    path = repo.root / DESIGN_REL
    original = path.read_bytes()
    append_text(path, f"\nNote: {phrase()} (S-02#L4-2)\n")
    o = sources_run(repo)
    faults = judge_sources(o, {"rc": 1, "any_finding": True})
    path.write_bytes(original)
    append_text(path, f"\nNote: {phrase()} (S-02#L2-4)\n")
    twin = sources_run(repo)
    verdict(tag("a range with a above b", faults)
            + tag("twin with the range in order", judge_sources(twin, {"rc": 0, "no_findings_at_all": True})),
            o, twin, what="row 13h")


# --------------------------------------------------------------------------------------------------------------
# claim 14: a cite needs its file; a fresh clone fails closed (R-DDS-08, R-DDS-02)
# --------------------------------------------------------------------------------------------------------------
def register_text(repo):
    """Every register and decisions file the CO commands write, read by the test."""
    parts = []
    for folder in (".truth/design-cos", "docs/decisions"):
        base = repo.root / folder
        if base.is_dir():
            for p in sorted(base.rglob("*")):
                if p.is_file():
                    parts.append(p.read_text(encoding="utf-8", errors="replace"))
    return "\n".join(parts)


def expect_ids(repo, ids):
    """A setup check: the CO setup commands left the ids this row's calls name."""
    text = register_text(repo)
    missing = [i for i in ids if i not in text]
    if missing:
        pytest.fail(f"setup step failed: the register lacks {', '.join(missing)} after the setup commands",
                    pytrace=False)


def delete_capture_and_recheck(repo, rel):
    """Delete one captured file, then rerun DC --only sources (it must exit 0); returns the file's bytes."""
    path = repo.root / rel
    original = path.read_bytes()
    path.unlink()
    need(repo.dc("--only", "sources", snap=False), f"DC --only sources after deleting {rel}")
    return original


def restore_capture_and_recheck(repo, rel, data):
    repo.put(rel, data)
    need(repo.dc("--only", "sources", snap=False), f"DC --only sources after restoring {rel}")


def test_row_14a_owner_acts_refuse_an_absent_captured_file(repo):
    """@claim C-DDS-14 — row 14a: with S-01's captured file deleted and DC --only sources rerun (exit 0), the calls
    CO value add (owner, confirmed), decision confirm, park, dim waive, conflict act and concern confirm each give
    the refusal triple with the Answer naming source_not_here and S-01; with the file restored and DC rerun, the
    same six calls exit 0."""
    repo.build(2)
    need(repo.co("decision", "add", "--area", "X", "--title", "t", "--intent", "every " + phrase(),
                 "--concern", "CON-ann-01"), "CO decision add (D-X-02)")
    need(repo.co("concern", "add", "--handle", "ann", "--value", "VAL-ann-01", "--cite", "S-02#L7-8",
                 "--text", "What if " + phrase()), "CO concern add (CON-ann-02)")
    need(repo.co("conflict", "add", "--kind", "concern", "--entries", "CON-ann-01,CON-bob-01", "--protects",
                 f"CON-ann-01={word()};CON-bob-01={word()}", "--title", "t"), "CO conflict add (CFL-01)")
    need(repo.co("concern", "add", "--adversarial", "--text", "What if " + phrase(), "--cite", "S-01#L7-8"),
         "CO concern add --adversarial (CON-ADV-01)")
    expect_ids(repo, ["D-X-02", "CON-ann-02", "CFL-01", "CON-ADV-01"])
    calls = [
        ("value add (owner, confirmed)", ["value", "add", "--handle", "own", "--text", phrase(),
                                          "--cite", "S-01#L1-2", "--status", "confirmed"]),
        ("decision confirm", ["decision", "confirm", "--id", "D-X-02", "--cite", "S-01#L5-6"]),
        ("park", ["park", "--concern", "CON-ann-02", "--reason-text", phrase(), "--cite", "S-01#L7-8"]),
        ("dim waive", ["dim", "waive", "--reason-text", phrase(), "--cite", "S-01#L7-8"]),
        ("conflict act", ["conflict", "act", "--id", "CFL-01", "--act", "park", "--reason-text", phrase(),
                          "--cite", "S-01#L7-8"]),
        ("concern confirm", ["concern", "confirm", "--id", "CON-ADV-01", "--cite", "S-01#L7-8"]),
    ]
    rel = ".truth/sources/S-01.md"
    data = delete_capture_and_recheck(repo, rel)
    obs, faults = [], []
    for label, args in calls:
        o = repo.co(*args)
        obs.append(o)
        faults += tag(label, judge_refusal(o, ("source_not_here", "S-01")))
    restore_capture_and_recheck(repo, rel, data)
    for label, args in calls:
        o = repo.co(*args)
        obs.append(o)
        faults += tag("twin " + label, judge_ok(o))
    verdict(faults, *obs, what="row 14a")


def test_row_14b_record_and_agree_refuse_an_absent_captured_file(repo):
    """@claim C-DDS-14 — row 14b: with CFL-01 added and sent, S-02's captured file deleted and DC --only sources
    rerun, RV record (ann, yes, cite S-02#L5-6) and CO conflict agree (cites S-02#L5-6 and S-03#L5-6) each give the
    refusal triple naming source_not_here and S-02; with the file restored and DC rerun, both exit 0."""
    repo.build(5)
    need(repo.co("conflict", "add", "--kind", "concern", "--entries", "CON-ann-01,CON-bob-01", "--protects",
                 f"CON-ann-01={word()};CON-bob-01={word()}", "--title", "t"), "CO conflict add (CFL-01)")
    need(repo.co("conflict", "act", "--id", "CFL-01", "--act", "send", "--reason-text", phrase(),
                 "--cite", "S-01#L7-8"), "CO conflict act --act send")
    expect_ids(repo, ["CFL-01"])
    calls = [
        ("RV record", repo.rv, ["record", "--packet", PACKET, "--element", "E-X-01", "--handle", "ann",
                                "--verdict", "yes", "--cite", "S-02#L5-6"]),
        ("CO conflict agree", repo.co, ["conflict", "agree", "--id", "CFL-01", "--cite", "S-02#L5-6",
                                        "--cite", "S-03#L5-6"]),
    ]
    rel = ".truth/sources/S-02.txt"
    data = delete_capture_and_recheck(repo, rel)
    obs, faults = [], []
    for label, call, args in calls:
        o = call(*args)
        obs.append(o)
        faults += tag(label, judge_refusal(o, ("source_not_here", "S-02")))
    restore_capture_and_recheck(repo, rel, data)
    for label, call, args in calls:
        o = call(*args)
        obs.append(o)
        faults += tag("twin " + label, judge_ok(o))
    verdict(faults, *obs, what="row 14b")


def test_row_14c_fresh_clone_fails_closed(repo):
    """@claim C-DDS-14 — row 14c: on a fresh clone of G7 (no ignored file), CO value add gives the usage triple
    with stderr naming intake; DC --only sources then exits 0 with every rows entry not_here; RV record (ann, yes,
    cite S-02#L7-8) then gives the refusal triple naming source_not_here and S-02 with the review log's bytes
    equal. Twins: the same CO call on the source repo exits 0; the same RV record on the clone, with S-02's
    captured file restored and DC --only sources rerun, exits 0."""
    repo.build(7)
    clone = repo.fresh_clone()
    co_args = ["value", "add", "--handle", "ann", "--text", phrase(), "--cite", "S-02#L1-2"]
    rv_args = ["record", "--packet", PACKET, "--element", "E-X-01", "--handle", "ann", "--verdict", "yes",
               "--cite", "S-02#L7-8"]
    first = clone.co(*co_args)
    faults = tag("a gated command before any DC", judge_usage(first, ("intake",)))
    second = clone.dc("--only", "sources", snap=False)
    faults += tag("DC --only sources on the clone", judge_sources(second, {
        "rc": 0, "all_rows": "not_here", "rows_include": ["S-01", "S-02", "S-03", "S-04"]}))
    log_before = clone.read(LOG_REL) if clone.exists(LOG_REL) else b""
    third = clone.rv(*rv_args)
    log_after = clone.read(LOG_REL) if clone.exists(LOG_REL) else b""
    faults += tag("RV record after DC", judge_refusal(third, ("source_not_here", "S-02")))
    faults += tag("the review log", judge_unchanged({
        "before": [log_before.decode("utf-8", "replace"), 0], "after": [log_after.decode("utf-8", "replace"), 0]}))
    twin_co = repo.co(*co_args)
    faults += tag("twin: the same CO call on the source repo", judge_ok(twin_co))
    restore_capture_and_recheck(clone, ".truth/sources/S-02.txt", repo.pins["S-02"]["data"])
    twin_rv = clone.rv(*rv_args)
    faults += tag("twin: RV record with S-02 restored on the clone", judge_ok(twin_rv))
    verdict(faults, first, second, third, twin_co, twin_rv, what="row 14c")


@pytest.mark.parametrize("route", ["act", "agree"])
def test_row_14c_conflict_commands_on_a_fresh_clone_fail_closed(repo, route):
    """@claim C-DDS-14 — row 14c: on a fresh clone of G2 plus a CFL-01 added by CO conflict add (the captured files are ignored, no
    check result exists), CO conflict act (send, cite S-01#L7-8) or conflict agree (cites S-02#L5-6 and S-03#L5-6)
    gives the usage triple with stderr naming intake, not the exit-1 refusal (`a gated command gives the usage
    triple until DC has written a result`); after DC --only sources on the clone, the same call gives the refusal
    triple naming source_not_here and the first cited source; the same call on the source repo exits 0."""
    repo.build(2)
    need(repo.co("conflict", "add", "--kind", "concern", "--entries", "CON-ann-01,CON-bob-01", "--protects",
                 f"CON-ann-01={word()};CON-bob-01={word()}", "--title", "t"), "CO conflict add (CFL-01)")
    reason = phrase()
    send = ["conflict", "act", "--id", "CFL-01", "--act", "send", "--reason-text", reason, "--cite", "S-01#L7-8"]
    if route == "agree":
        need(repo.co(*send), "CO conflict act --act send")
        args, source = ["conflict", "agree", "--id", "CFL-01", "--cite", "S-02#L5-6", "--cite", "S-03#L5-6"], "S-02"
    else:
        args, source = send, "S-01"
    clone = repo.fresh_clone()
    first = clone.co(*args)
    faults = tag("a conflict command before any DC", judge_usage(first, ("intake",)))
    second = clone.dc("--only", "sources", snap=False)
    faults += tag("DC --only sources on the clone", judge_sources(second, {
        "rc": 0, "all_rows": "not_here", "rows_include": ["S-01", "S-02", "S-03", "S-04"]}))
    third = clone.co(*args)
    faults += tag("the same call after DC", judge_refusal(third, ("source_not_here", source)))
    twin = repo.co(*args)
    faults += tag("twin: the same call on the source repo", judge_ok(twin))
    verdict(faults, first, second, third, twin, what="row 14c (conflict " + route + ")")


def test_row_14d_decide_refuses_an_absent_captured_file(repo):
    """@claim C-DDS-14 — row 14d: after RV record (ann, no) on a released packet, with S-01's captured file deleted
    and DC --only sources rerun, RV decide (element E-X-01, act defend, reason text, cite S-01#L9-10) gives the
    refusal triple naming source_not_here and S-01; with the file restored and DC rerun, the same call exits 0."""
    repo.build(5)
    need(repo.rv("record", "--packet", PACKET, "--element", "E-X-01", "--handle", "ann", "--verdict", "no",
                 "--cite", "S-02#L5-6"), "RV record (ann, no)")
    args = ["decide", "--element", "E-X-01", "--act", "defend", "--reason-text", phrase(), "--cite", "S-01#L9-10"]
    rel = ".truth/sources/S-01.md"
    data = delete_capture_and_recheck(repo, rel)
    o = repo.rv(*args)
    faults = tag("RV decide with a cite", judge_refusal(o, ("source_not_here", "S-01")))
    restore_capture_and_recheck(repo, rel, data)
    twin = repo.rv(*args)
    faults += tag("twin with the file restored", judge_ok(twin))
    verdict(faults, o, twin, what="row 14d")


def test_row_14e_grade_override_refuses_an_absent_captured_file(repo):
    """@claim C-DDS-14 — row 14e (the claim's scope item RO grade --override; the call form is row 43e's): in a round
    holding the grade miss on Q-r01-01, with S-01's captured file deleted and DC --only sources rerun (exit 0),
    RO grade with the grade match, --override, a reason text and the cite S-01#L7-8 gives the refusal triple
    naming source_not_here and S-01; with the file restored and DC rerun, the same call exits 0."""
    repo.build(3)
    call_id = repo.round_to_grade("miss")
    args = ["grade", "--round", "1", "--question", "Q-r01-01", "--answer", "A-r01-01", "--grade", "match",
            "--call", call_id, "--support", "L1-2", "--override", "--reason-text", phrase(),
            "--cite", "S-01#L7-8"]
    rel = ".truth/sources/S-01.md"
    data = delete_capture_and_recheck(repo, rel)
    o = repo.ro(*args)
    faults = tag("RO grade --override with a cite", judge_refusal(o, ("source_not_here", "S-01")))
    restore_capture_and_recheck(repo, rel, data)
    twin = repo.ro(*args)
    faults += tag("twin with the file restored", judge_ok(twin))
    verdict(faults, o, twin, what="row 14e")


def test_row_14f_concern_add_refuses_an_absent_captured_file(repo):
    """@claim C-DDS-14 — row 14f (the claim's scope item CO concern add): after build(2), with S-01's captured file
    deleted and DC --only sources rerun (exit 0), CO concern add (handle ann, value VAL-ann-01, a text, the cite
    S-01#L7-8) gives the refusal triple naming source_not_here and S-01; with the file restored and DC rerun, the
    same call exits 0."""
    repo.build(2)
    args = ["concern", "add", "--handle", "ann", "--value", "VAL-ann-01", "--cite", "S-01#L7-8",
            "--text", "What if " + phrase()]
    rel = ".truth/sources/S-01.md"
    data = delete_capture_and_recheck(repo, rel)
    o = repo.co(*args)
    faults = tag("CO concern add with a cite", judge_refusal(o, ("source_not_here", "S-01")))
    restore_capture_and_recheck(repo, rel, data)
    twin = repo.co(*args)
    faults += tag("twin with the file restored", judge_ok(twin))
    verdict(faults, o, twin, what="row 14f")


# --------------------------------------------------------------------------------------------------------------
# claim 15: the check result file (R-DDS-09)
# --------------------------------------------------------------------------------------------------------------
def groups_of(res):
    """The groups object of a parsed result file, or {} when there is none."""
    return res["groups"] if isinstance(res, dict) and isinstance(res.get("groups"), dict) else {}


def prints_of(res):
    """{group: fingerprint} from a parsed result file."""
    return {k: (v.get("fingerprint") if isinstance(v, dict) else None) for k, v in groups_of(res).items()}


def test_row_15a_first_run_writes_only_the_group_it_ran(repo):
    """@claim C-DDS-15 — row 15a: after G1 the file holds exactly schema, at and groups; groups holds only
    sources, with ok true and a 64-hex fingerprint; at falls in the clock window of the call."""
    repo.init()
    repo.pins_g1()
    faults = tag("before any DC run (SP writes only the index)", judge_exists(
        {"want": {RESULT_REL: False}, "got": {RESULT_REL: repo.exists(RESULT_REL)}}))
    o = repo.dc("--only", "sources", snap=False)
    faults += judge_ok(o)
    faults += judge_result_file({"result": repo.result(), "groups": ["sources"], "window": [o["t0"], o["t1"]],
                                 "ok": {"sources": True}})
    verdict(faults, o, what="row 15a")


def test_row_15b_only_register_keeps_the_sources_value(repo):
    """@claim C-DDS-15 — row 15b: --only register after G2 leaves the sources value equal, and also when a
    captured byte changed meanwhile (a stored fingerprint goes stale by itself); both groups stay in the file."""
    repo.build(2)
    faults = []
    built = ({"result": repo.after_g2_register, "groups": ["sources", "register"], "window": None})
    faults += tag("as G2 built it", judge_result_file(built))
    faults += tag("as G2 built it", judge_same_value({"a": groups_of(repo.after_g2_sources).get("sources"),
                                                      "b": groups_of(repo.after_g2_register).get("sources"),
                                                      "what": "the sources value"}))
    before = repo.result()
    flip_byte(repo.root / ".truth" / "sources" / "S-02.txt")
    o = repo.dc("--only", "register", snap=False)
    after = repo.result()
    faults += judge_ran(o)
    faults += tag("with a changed captured byte", judge_result_file(
        {"result": after, "groups": ["sources", "register"], "window": None}))
    faults += tag("with a changed captured byte", judge_same_value(
        {"a": groups_of(before).get("sources"), "b": groups_of(after).get("sources"),
         "what": "the sources value"}))
    verdict(faults, o, what="row 15b")


def test_row_15c_a_changed_byte_fails_sources_and_leaves_register(repo):
    """@claim C-DDS-15 — row 15c: a byte of S-02 changed, then --only sources: sources.ok is false and the
    register value stays equal; the twin restores the byte and reads sources.ok true."""
    repo.build(2)
    cap = repo.root / ".truth" / "sources" / "S-02.txt"
    a = repo.result()
    flip_byte(cap)
    o = repo.dc("--only", "sources", snap=False)
    b = repo.result()
    faults = tag("changed byte", judge_refusal(o, snapshot=False))
    faults += tag("changed byte", judge_result_file({"result": b, "groups": ["sources", "register"],
                                                     "window": [o["t0"], o["t1"]], "ok": {"sources": False}}))
    faults += tag("changed byte", judge_same_value({"a": groups_of(a).get("register"),
                                                    "b": groups_of(b).get("register"),
                                                    "what": "the register value"}))
    faults += judge_moved({"a": prints_of(a).get("sources"), "b": prints_of(b).get("sources"), "moved": True,
                           "what": "changed byte, group sources"})
    cap.write_bytes(repo.pins["S-02"]["data"])
    twin = repo.dc("--only", "sources", snap=False)
    c = repo.result()
    faults += tag("twin (byte restored)", judge_ok(twin))
    faults += tag("twin (byte restored)", judge_result_file(
        {"result": c, "groups": ["sources", "register"], "window": [twin["t0"], twin["t1"]],
         "ok": {"sources": True}}))
    faults += judge_same_value({"a": prints_of(a).get("sources"), "b": prints_of(c).get("sources"),
                                "what": "twin (byte restored): the sources fingerprint"})
    verdict(faults, o, twin, what="row 15c")


def test_row_15d_a_full_run_writes_exactly_the_five_groups(repo):
    """@claim C-DDS-15 — row 15d: a full DC after G3 writes exactly the groups sources, privacy, register,
    elements and rounds (the file held only the three groups that earlier runs ran)."""
    repo.build(3)
    faults = tag("before the full run", judge_result_file(
        {"result": repo.result(), "groups": ["sources", "register", "elements"], "window": None}))
    o = repo.dc(snap=False)
    faults += judge_ran(o)
    faults += tag("after the full run", judge_result_file(
        {"result": repo.result(), "groups": GROUPS, "window": [o["t0"], o["t1"]]}))
    verdict(faults, o, what="row 15d")


# R-DDS-09 read sets, as the kinds of file each group reads. Config and index are left out: the row edits neither.
READS = {"sources": {"captured"},
         "register": {"people", "decisions", "design"},
         "elements": {"decisions", "design"},
         "rounds": {"people", "decisions", "design", "round_page"},
         "privacy": {"captured", "people", "decisions", "design", "round_page"}}
CHANGES = ("none", "outside", "captured", "design", "people", "decisions", "round_page")


def find_round_page(repo):
    """The round page RO start wrote (default .truth/design-rounds/r01-page.md, in the spec's open questions)."""
    if repo.exists(PAGE_REL):
        return PAGE_REL
    folder = repo.root / ".truth" / "design-rounds"
    hits = sorted(p for p in folder.glob("*page*") if p.is_file()) if folder.is_dir() else []
    if len(hits) == 1:
        return str(hits[0].relative_to(repo.root))
    pytest.fail(f"setup step failed: RO start left no round page at {PAGE_REL}, the spec's default", pytrace=False)


def apply_change(repo, kind):
    """Change one file of the given kind (one byte, or a trailing newline for a text file) and return the
    function that puts the old bytes back."""
    if kind == "none":
        return lambda: None
    if kind == "outside":
        path = repo.root / "scratch" / "outside.txt"
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(nonce_file_text(), encoding="utf-8")
        return lambda: shutil.rmtree(path.parent, ignore_errors=True)
    rel = {"captured": ".truth/sources/S-02.txt", "design": DESIGN_REL, "people": PEOPLE_REL,
           "decisions": DECISIONS_REL}.get(kind) or find_round_page(repo)
    path = repo.root / rel
    if not path.is_file():
        pytest.fail(f"setup step failed: {rel} does not exist at G4", pytrace=False)
    old = path.read_bytes()
    path.write_bytes(bytes([old[0] ^ 1]) + old[1:] if kind == "captured" else old + b"\n")
    return lambda: path.write_bytes(old)


def full_prints(repo, label):
    """One full DC run: (the call, {group: fingerprint}, faults)."""
    o = repo.dc(snap=False)
    res = repo.result()
    faults = judge_ran(o) + judge_result_file({"result": res, "groups": GROUPS, "window": [o["t0"], o["t1"]]})
    return o, prints_of(res), tag(label, faults)


def test_row_15e_each_fingerprint_moves_with_its_own_read_set_only(repo):
    """@claim C-DDS-15 — row 15e: after G4 each change moves the fingerprints of the groups that read the file
    and leaves the others: a captured byte moves sources and privacy only; the design doc moves register,
    elements, rounds and privacy; the people file moves register, rounds and privacy; a decisions file moves
    register, elements, rounds and privacy; the round page moves rounds and privacy; a file no group reads and
    a run with no change move none; putting every old byte back returns every fingerprint."""
    repo.build(4)
    base_o, base, faults = full_prints(repo, "baseline")
    obs = [base_o]
    verdict(faults, *obs, what="row 15e")
    for kind in CHANGES:
        restore = apply_change(repo, kind)
        try:
            o, got, f = full_prints(repo, kind)
        finally:
            restore()
        obs.append(o)
        faults += f
        for group in GROUPS:
            faults += judge_moved({"a": base.get(group), "b": got.get(group), "moved": kind in READS[group],
                                   "what": f"{kind} change, group {group}"})
    o, back, f = full_prints(repo, "restored")
    obs.append(o)
    faults += f
    for group in GROUPS:
        faults += judge_same_value({"a": base.get(group), "b": back.get(group),
                                    "what": f"group {group} after putting every old byte back"})
    verdict(faults, *obs, what="row 15e")


def test_row_15f_signoff_and_handoff_never_write_the_result_file(repo):
    """@claim C-DDS-15 — row 15f (inspection default (v)): after G6, with the result file's modification time
    set to 1000000000, DC --signoff and then DC --handoff leave its bytes and modification time unchanged;
    the twin runs a group mode, which rewrites the file."""
    repo.build(6)
    path = repo.root / RESULT_REL
    if not path.is_file():
        pytest.fail("setup step failed: no result file at G6", pytrace=False)
    os.utime(path, ns=(OLD_NS, OLD_NS))

    def state():
        return [path.read_text(encoding="utf-8"), path.stat().st_mtime_ns] if path.is_file() else [None, None]

    start = state()
    obs, faults = [], []
    for label, args in (("--signoff", ("--signoff",)), ("--handoff", ("--handoff",))):
        o = repo.dc(*args, snap=False)
        obs.append(o)
        faults += tag(label, judge_ok(o))
        faults += tag(label, judge_unchanged({"before": start, "after": state()}))
    twin = repo.dc("--only", "sources", snap=False)
    obs.append(twin)
    faults += tag("twin --only sources", judge_ran(twin))
    faults += judge_moved({"a": start, "b": state(), "moved": True,
                           "what": "twin --only sources, the result file's bytes or modification time (a rewrite "
                                   "must show)"})
    verdict(faults, *obs, what="row 15f")


# --------------------------------------------------------------------------------------------------------------
# claim 16: the design-sources gate (R-DDS-09, variant L)
# --------------------------------------------------------------------------------------------------------------
def gate_inputs(repo):
    """The spec's input list for the stage design-sources, read from the bytes on disk: each docs/design/*.md,
    the index, each captured file present. [[repo-relative path, sha256], ...]."""
    out = []
    for p in sorted((repo.root / "docs" / "design").glob("*.md")):
        out.append([f"docs/design/{p.name}", sha(p.read_bytes())])
    out.append([repo.index_rel(), sha((repo.root / repo.index_rel()).read_bytes())])
    sdir = repo.root / ".truth" / "sources"
    for p in sorted(sdir.iterdir()) if sdir.is_dir() else []:
        if p.is_file():
            out.append([f".truth/sources/{p.name}", sha(p.read_bytes())])
    return out


def gate_expect(repo, count, status):
    """The ledger judgement every gate row row uses: read through the ledger file, never the Answer."""
    return {"rows": repo.ledger_rows(), "count": count, "status": status, "checker": "design_check.py",
            "inputs": gate_inputs(repo), "root": str(repo.root)}


def test_row_16a_one_call_writes_one_pass_row(repo):
    """@claim C-DDS-16 — row 16a: in variant L after G3 one DC --gate sources call exits 0 and the ledger holds
    one gate row for the stage design-sources, with checker design_check.py, status pass and the spec's inputs."""
    repo.build(3, variant_l=True)
    o = repo.dc("--gate", "sources", snap=False)
    faults = judge_ok(o) + judge_gate_row(gate_expect(repo, 1, "pass"))
    verdict(faults, o, what="row 16a")


def test_row_16b_a_repeat_on_the_same_bytes_writes_no_row(repo):
    """@claim C-DDS-16 — row 16b: a second DC --gate sources call with no change exits 0 and writes no new
    row; the twin changes one input byte, and the next call writes exactly one new row."""
    repo.build(3, variant_l=True)
    first = repo.dc("--gate", "sources", snap=False)
    need(first, "DC --gate sources (first call)")
    rows_first = repo.ledger_rows()
    second = repo.dc("--gate", "sources", snap=False)
    faults = tag("repeat", judge_ok(second))
    faults += tag("repeat", judge_gate_row(gate_expect(repo, 1, "pass")))
    faults += tag("repeat", judge_same_value({"a": rows_first, "b": repo.ledger_rows(),
                                              "what": "the ledger rows on an unchanged input set"}))
    append_text(repo.root / DESIGN_REL, "\n")
    twin = repo.dc("--gate", "sources", snap=False)
    faults += tag("twin (one input changed)", judge_ok(twin))
    faults += tag("twin (one input changed)", judge_gate_row(gate_expect(repo, 2, "pass")))
    verdict(faults, first, second, twin, what="row 16b")


def test_row_16c_a_drifted_captured_byte_writes_a_fail_row(repo):
    """@claim C-DDS-16 — row 16c: after one byte of S-02's captured file changes, the next DC --gate sources
    call exits 1 and writes one new gate row with status fail and the new input hashes; the old row stays. The
    first call must first write exactly one pass row, so the old-row check compares a real row, not an empty list."""
    repo.build(3, variant_l=True)
    first = repo.dc("--gate", "sources", snap=False)
    need(first, "DC --gate sources (first call)")
    rows_first = repo.ledger_rows()
    first_faults = judge_gate_row(gate_expect(repo, 1, "pass"))
    flip_byte(repo.root / ".truth" / "sources" / "S-02.txt")
    second = repo.dc("--gate", "sources", snap=False)
    rows_second = repo.ledger_rows()
    faults = tag("the first call", first_faults)
    faults += judge_refusal(second, snapshot=False) + judge_gate_row(gate_expect(repo, 2, "fail"))
    faults += judge_same_value({"a": rows_first, "b": rows_second[:len(rows_first)],
                                "what": "the earlier ledger rows"})
    verdict(faults, first, second, what="row 16c")


def read_audit(path):
    if not Path(path).exists():
        return []
    return [json.loads(ln) for ln in Path(path).read_text(encoding="utf-8").splitlines() if ln.strip()]


def test_row_16d_the_driver_call_has_the_documented_argv(repo):
    """@claim C-DDS-16 — row 16d: the spy in place of gate_phase.py sees python3 -I, gate_phase.py in PS, then
    --repo R --slug acme --stage design-sources, the --input set equal to the test's own list (each
    docs/design/*.md, the index, each captured file present), then --, then python3 -I <skill>/design_check.py
    --repo R --slug acme --only sources; no --force, cwd R, sys.flags.isolated 1; run again under an audit
    wrapper, no shell and no os.system, and the Answer equals the unwrapped one apart from at."""
    repo.build(3, variant_l=True)
    repo.install_spy()
    paths = [p for p, _ in gate_inputs(repo)]
    plain = repo.dc("--gate", "sources", snap=False)
    faults = tag("plain run", judge_ok(plain))
    faults += tag("plain run", judge_spy({"log": repo.spy_lines(), "root": str(repo.root),
                                          "ps": str(repo.root / "pipe"), "skill": str(HERE), "inputs": paths,
                                          "audit": None}))
    for rel in (".truth/ledger.jsonl", ".truth/ledger.db"):
        clear(repo.root / rel)
    Path(repo.spy_log).write_text("", encoding="utf-8")
    wrapper, audit_log = repo.audit_wrapper()
    wrapped = repo.dc("--gate", "sources", snap=False, wrapper=wrapper)
    faults += tag("wrapped run", judge_ok(wrapped))
    faults += tag("wrapped run", judge_spy({"log": repo.spy_lines(), "root": str(repo.root),
                                            "ps": str(repo.root / "pipe"), "skill": str(HERE), "inputs": paths,
                                            "audit": read_audit(audit_log)}))
    if plain["ans"] is None or wrapped["ans"] is None:
        faults.append("a run printed no Answer to compare")
    else:
        faults += judge_same_value({"a": drop_at(plain["ans"]), "b": drop_at(wrapped["ans"]),
                                    "what": "the Answer, apart from at, of the wrapped run"})
    verdict(faults, plain, wrapped, what="row 16d")


def test_row_16e_an_absent_captured_file_is_not_an_input(repo):
    """@claim C-DDS-16 — row 16e: with S-03's captured file deleted, the spy's --input set holds no S-03 file
    and equals the test's own list; the twin restores the file and the set holds it again."""
    repo.build(3, variant_l=True)
    repo.install_spy()
    cap = repo.root / ".truth" / "sources" / "S-03.txt"
    cap.unlink()
    paths = [p for p, _ in gate_inputs(repo)]
    ctx_spy = {"root": str(repo.root), "ps": str(repo.root / "pipe"), "skill": str(HERE), "audit": None}
    o = repo.dc("--gate", "sources", snap=False)
    log = repo.spy_lines()
    faults = judge_ran(o) + judge_spy(dict(ctx_spy, log=log, inputs=paths))
    for line in log:
        args = line.get("argv") or []
        if any(a.endswith("S-03.txt") for a in args):
            faults.append("the absent S-03 captured file is among the inputs")
    cap.write_bytes(repo.pins["S-03"]["data"])
    Path(repo.spy_log).write_text("", encoding="utf-8")
    paths_back = [p for p, _ in gate_inputs(repo)]
    twin = repo.dc("--gate", "sources", snap=False)
    faults += tag("twin (file restored)", judge_ran(twin))
    faults += tag("twin (file restored)", judge_spy(dict(ctx_spy, log=repo.spy_lines(), inputs=paths_back)))
    if ".truth/sources/S-03.txt" not in paths_back:
        faults.append("twin (file restored): the test's own list lacks S-03 (a broken test)")
    verdict(faults, o, twin, what="row 16e")


def test_bo_16_the_real_driver_skips_the_same_bytes():
    """@claim C-DDS-16 — B_o: the real gate_phase.py, given the same inputs twice, prints skipped true the second
    time and writes no second row; a third call with --force on the same bytes writes a second row, and the
    judge reads that as a fault (the live seeded fault)."""
    b = run_b_o()
    clean = judge_driver_skip({"first": b["first"], "second": b["second"],
                               "rows_after_first": b["rows_after_first"], "rows_after_second": b["rows_after_second"]})
    if clean:
        raise AssertionError("B_o: the real driver did not skip the same bytes: " + "; ".join(clean))
    seeded = judge_driver_skip({"first": b["first"], "second": b["forced"],
                                "rows_after_first": b["rows_after_first"],
                                "rows_after_second": b["rows_after_forced"]})
    assert seeded, "B_o: a forced run on the same bytes read as a pass, so the judge cannot say NO"


# --------------------------------------------------------------------------------------------------------------
# claim 17: the class of a pin (R-DDS-10)
# --------------------------------------------------------------------------------------------------------------
def add_one(repo, iid, kind, locator, model="m1", tool=None, ext="txt", data=None, extra=(), env_extra=None):
    """Place the captured file for `iid` and run SP add once. The row judges the call; this helper judges nothing."""
    rel = put_capture(repo, iid, ext, data)
    return repo.sp(*add_args(iid, kind, locator, rel, model, tool, extra), env_extra=env_extra)


def stored_line(repo, iid):
    """The parsed index line with this id, or an empty dict when the index holds none."""
    for obj in repo.index_lines():
        if obj.get("id") == iid:
            return obj
    return {}


def test_row_17a_a_transcript_pin_stores_private(repo):
    """@claim C-DDS-17 — row 17a: a transcript pin of notes:ann.txt on the default config (public_locators lists
    only pub:*) stores class private."""
    repo.init()
    o = add_one(repo, "S-01", "transcript", "notes:ann.txt", "m1", data=repo.text["notes/ann.txt"])
    faults = judge_ok(o) + judge_class({"line": stored_line(repo, "S-01"), "want": "private"})
    verdict(faults, o, what="row 17a")


def test_row_17b_a_listed_locator_stores_public(repo):
    """@claim C-DDS-17 — row 17b: a system pin of pub:a.txt (matched by the entry pub:*) stores class public."""
    repo.init()
    o = add_one(repo, "S-01", "system", "pub:a.txt", "m2", "reader-a", data=repo.text["public/a.txt"])
    faults = judge_ok(o) + judge_class({"line": stored_line(repo, "S-01"), "want": "public"})
    verdict(faults, o, what="row 17b")


def test_row_17c_the_glob_match_respects_case(repo):
    """@claim C-DDS-17 — row 17c: with public_locators = ["notes:Ann*"] the pin notes:ann.txt stays private (a
    match that ignores case would make it public); under the entry notes:ann* the same pin is public (the twin)."""
    repo.init(public_locators=("notes:Ann*",))
    o = add_one(repo, "S-01", "transcript", "notes:ann.txt", "m1", data=repo.text["notes/ann.txt"])
    faults = tag("pattern notes:Ann*", judge_ok(o) + judge_class({"line": stored_line(repo, "S-01"),
                                                                  "want": "private"}))
    with scratch_repo() as twin:
        twin.init(public_locators=("notes:ann*",))
        t = add_one(twin, "S-01", "transcript", "notes:ann.txt", "m1", data=twin.text["notes/ann.txt"])
        faults += tag("twin, pattern notes:ann*", judge_ok(t) + judge_class({"line": stored_line(twin, "S-01"),
                                                                             "want": "public"}))
    verdict(faults, o, t, what="row 17c")


def test_row_17d_a_private_add_needs_private_models(repo):
    """@claim C-DDS-17 — row 17d: with private_models = [] and with the key absent, a private pin (transcript,
    notes:ann.txt) gives the refusal triple with nothing written and a public pin (pub:a.txt) exits 0 with class
    public; with private_models = ["m1"] the same private pin exits 0 with class private (the twin)."""
    obs, faults = [], []
    for label, cfg in (("private_models = []", {"private_models": ()}),
                       ("private_models absent", {"private_models": None})):
        with scratch_repo() as one:
            one.init(**cfg)
            rel = put_capture(one, "S-01", data=one.text["notes/ann.txt"])
            o, f = sp_refused(one, add_args("S-01", "transcript", "notes:ann.txt", rel, "m1"))
            obs.append(o)
            faults += tag(f"{label}, a private pin", f)
            p = add_one(one, "S-01", "system", "pub:a.txt", "m2", "reader-a", data=one.text["public/a.txt"])
            obs.append(p)
            faults += tag(f"{label}, a public pin", judge_ok(p) + judge_class(
                {"line": stored_line(one, "S-01"), "want": "public"}))
    with scratch_repo() as two:
        two.init(private_models=("m1",))
        t = add_one(two, "S-01", "transcript", "notes:ann.txt", "m1", data=two.text["notes/ann.txt"])
        obs.append(t)
        faults += tag("twin, private_models = [m1]", judge_ok(t) + judge_class(
            {"line": stored_line(two, "S-01"), "want": "private"}))
    verdict(faults, *obs, what="row 17d")


def test_row_17e_an_off_list_model_is_flagged(repo):
    """@claim C-DDS-17 — row 17e: with private_models = ["m1"], a transcript pin with --model m2 writes its line
    (class private, model m2) and DC --only sources then exits 1 with reader_off_list naming that pin and no
    other; a pin on the list and a public pin off the list raise nothing; a repo holding only an on-list pin is
    the twin and exits 0 with no finding."""
    repo.init(private_models=("m1",))
    a = add_one(repo, "S-01", "transcript", "notes:ann.txt", "m2", data=repo.text["notes/ann.txt"])
    b = add_one(repo, "S-02", "transcript", "notes:bob.txt", "m1", data=repo.text["notes/bob.txt"])
    c = add_one(repo, "S-03", "system", "pub:a.txt", "m2", "reader-a", data=repo.text["public/a.txt"])
    faults = []
    for label, o in (("the off-list pin", a), ("the on-list pin", b), ("the public pin", c)):
        faults += tag(f"add, {label}", judge_ok(o))
    line = stored_line(repo, "S-01")
    faults += tag("S-01", judge_class({"line": line, "want": "private"}))
    faults += tag("S-01", judge_line_fields({"line": line, "want": {"model": "m2"}}))
    faults += tag("S-03", judge_class({"line": stored_line(repo, "S-03"), "want": "public"}))
    d = repo.dc("--only", "sources")
    faults += tag("DC --only sources", judge_sources(d, {
        "rc": 1, "findings": [["reader_off_list", "S-01"]], "no_finding_naming": ["S-02", "S-03"]}))
    with scratch_repo() as twin:
        twin.init(private_models=("m1",))
        t = add_one(twin, "S-01", "transcript", "notes:ann.txt", "m1", data=twin.text["notes/ann.txt"])
        td = twin.dc("--only", "sources")
        faults += tag("twin add", judge_ok(t))
        faults += tag("twin DC --only sources", judge_sources(td, {"rc": 0, "no_findings_at_all": True}))
    verdict(faults, a, b, c, d, t, td, what="row 17e")


def test_row_17f_a_session_pin_follows_the_model_list(repo):
    """@claim C-DDS-17 — row 17f: a session pin with model m1 (on private_models) leaves DC --only sources at exit
    0 with no reader_off_list; a second session pin with model m2 makes DC exit 1 with reader_off_list naming the
    second pin and not the first."""
    repo.init()
    a = add_one(repo, "S-01", "session", "session:own-01", "m1", ext="md")
    d1 = repo.dc("--only", "sources")
    b = add_one(repo, "S-02", "session", "session:own-02", "m2", ext="md")
    d2 = repo.dc("--only", "sources")
    faults = tag("add, session pin m1", judge_ok(a) + judge_class({"line": stored_line(repo, "S-01"),
                                                                    "want": "private"}))
    faults += tag("DC with the m1 pin only", judge_sources(d1, {
        "rc": 0, "no_findings": ["reader_off_list"], "no_finding_naming": ["S-01"]}))
    faults += tag("add, session pin m2", judge_ok(b) + judge_class({"line": stored_line(repo, "S-02"),
                                                                     "want": "private"}))
    faults += tag("DC with the m2 pin", judge_sources(d2, {
        "rc": 1, "findings": [["reader_off_list", "S-02"]], "no_finding_naming": ["S-01"]}))
    verdict(faults, a, d1, b, d2, what="row 17f")


def test_row_17g_a_session_pin_is_private_under_a_wildcard(repo):
    """@claim C-DDS-17 — row 17g: with public_locators = ["*"] a session pin stores class private; a transcript pin
    of notes:ann.txt in the same repo stores class public (the twin)."""
    repo.init(public_locators=("*",))
    a = add_one(repo, "S-01", "session", "session:own-01", "m1", ext="md")
    b = add_one(repo, "S-02", "transcript", "notes:ann.txt", "m1", data=repo.text["notes/ann.txt"])
    faults = tag("session pin", judge_ok(a) + judge_class({"line": stored_line(repo, "S-01"), "want": "private"}))
    faults += tag("twin, transcript pin", judge_ok(b) + judge_class({"line": stored_line(repo, "S-02"),
                                                                     "want": "public"}))
    verdict(faults, a, b, what="row 17g")


def test_row_17h_class_never_comes_from_a_flag_or_the_environment(repo):
    """@claim C-DDS-17 — row 17h: SP add with --class public gives the usage triple with the index unchanged (the
    same call without the flag exits 0 and stores private); an environment variable CLASS=public leaves a private
    pin private, and CLASS=private leaves a public pin public."""
    repo.init()
    rel = put_capture(repo, "S-01", data=repo.text["notes/ann.txt"])
    args = add_args("S-01", "transcript", "notes:ann.txt", rel, "m1")
    o, f = sp_usage(repo, args + ["--class", "public"])
    twin = repo.sp(*args)
    faults = tag("--class public", f)
    faults += tag("twin without the flag", judge_ok(twin) + judge_class({"line": stored_line(repo, "S-01"),
                                                                         "want": "private"}))
    b = add_one(repo, "S-02", "transcript", "notes:bob.txt", "m1", data=repo.text["notes/bob.txt"],
                env_extra={"CLASS": "public"})
    faults += tag("CLASS=public on a private pin", judge_ok(b) + judge_class({"line": stored_line(repo, "S-02"),
                                                                              "want": "private"}))
    c = add_one(repo, "S-03", "system", "pub:a.txt", "m2", "reader-a", data=repo.text["public/a.txt"],
                env_extra={"CLASS": "private"})
    faults += tag("CLASS=private on a public pin", judge_ok(c) + judge_class({"line": stored_line(repo, "S-03"),
                                                                              "want": "public"}))
    verdict(faults, o, twin, b, c, what="row 17h")


def test_row_17i_a_session_add_needs_private_models(repo):
    """@claim C-DDS-17 — row 17i: a session pin (session:own-01, model m1) with private_models = [] and with the key
    absent gives the refusal triple with nothing written (a session source is always private); with
    private_models = ["m1"] the same pin exits 0 with class private (the twin)."""
    obs, faults = [], []
    for label, cfg in (("private_models = []", {"private_models": ()}),
                       ("private_models absent", {"private_models": None})):
        with scratch_repo() as one:
            one.init(**cfg)
            rel = put_capture(one, "S-01", ext="md")
            o, f = sp_refused(one, add_args("S-01", "session", "session:own-01", rel, "m1"))
            obs.append(o)
            faults += tag(f"{label}, a session pin", f)
    with scratch_repo() as two:
        two.init(private_models=("m1",))
        t = add_one(two, "S-01", "session", "session:own-01", "m1", ext="md")
        obs.append(t)
        faults += tag("twin, private_models = [m1]", judge_ok(t) + judge_class(
            {"line": stored_line(two, "S-01"), "want": "private"}))
    verdict(faults, *obs, what="row 17i")


# --------------------------------------------------------------------------------------------------------------
# known-bad replays (B_f): every stored bad record must read red, every stored good record green
# --------------------------------------------------------------------------------------------------------------
JUDGES = {
    "usage": lambda rec, kw: judge_usage(norm_obs(rec), tuple(kw.get("err_names", ()))),
    "refusal": lambda rec, kw: judge_refusal(norm_obs(rec), tuple(kw.get("need", ()))),
    "ok": lambda rec, kw: judge_ok(norm_obs(rec), tuple(kw.get("need", ()))),
    "ran": lambda rec, kw: judge_ran(norm_obs(rec)),
    "next_id": lambda rec, kw: judge_next_id(norm_obs(rec), kw["want"]),
    "sources": lambda rec, kw: judge_sources(norm_obs(rec), kw),
    "index_keys": lambda rec, kw: judge_index_keys({**kw, **rec}),
    "index_hashes": lambda rec, kw: judge_index_hashes({**kw, **rec}),
    "index_at": lambda rec, kw: judge_index_at({**kw, **rec}),
    "supersedes": lambda rec, kw: judge_supersedes({**kw, **rec}),
    "supersedes_null": lambda rec, kw: judge_supersedes_null({**kw, **rec}),
    "locator": lambda rec, kw: judge_locator({**kw, **rec}),
    "unchanged": lambda rec, kw: judge_unchanged({**kw, **rec}),
    "added_one": lambda rec, kw: judge_added_one({**kw, **rec}),
    "class": lambda rec, kw: judge_class({**kw, **rec}),
    "exists": lambda rec, kw: judge_exists({**kw, **rec}),
    "count": lambda rec, kw: judge_count({**kw, **rec}),
    "line_fields": lambda rec, kw: judge_line_fields({**kw, **rec}),
    "result_file": lambda rec, kw: judge_result_file({**kw, **rec}),
    "same_value": lambda rec, kw: judge_same_value({**kw, **rec}),
    "moved": lambda rec, kw: judge_moved({**kw, **rec}),
    "gate_row": lambda rec, kw: judge_gate_row({**kw, **rec}),
    "spy": lambda rec, kw: judge_spy({**kw, **rec}),
    "driver_skip": lambda rec, kw: judge_driver_skip({**kw, **rec}),
}

ROW_LETTERS = {11: "abcdefghij", 12: "abcdefgh", 13: "abcdefgh", 14: "abcdef", 15: "abcdef", 16: "abcde",
               17: "abcdefghi"}
MIN_PLANTED = {11: 4, 12: 9, 13: 5, 14: 3, 15: 5, 16: 5, 17: 5}
FIXTURE_KEYS = ["cases", "claim", "doc", "lane", "mutants", "why"]
ABS_PATH_RE = re.compile(r"(?<![\w.<>-])/(?:Users|home|private|var|tmp|opt|Volumes|etc|usr)/")


def _subst(obj, table):
    """Replace the placeholders <R>, <PS> and <SKILL> in every string of a stored record."""
    if isinstance(obj, str):
        for key, val in table.items():
            obj = obj.replace(key, val)
        return obj
    if isinstance(obj, list):
        return [_subst(x, table) for x in obj]
    if isinstance(obj, dict):
        return {k: _subst(v, table) for k, v in obj.items()}
    return obj


def _run_judge(name, rec, kw, table):
    """(faults, None) from one judge, or (None, why) when the judge is unknown or raises on the stored record."""
    judge = JUDGES.get(name)
    if judge is None:
        return None, f"no judge named {name!r}"
    try:
        return judge(_subst(rec, table), _subst(kw or {}, table)), None
    except Exception as exc:  # a judge that raises on a stored record is not a NO
        return None, f"the judge {name} raised {type(exc).__name__}: {exc}"


def _replay_checks(faults, where, chk, table):
    """Feed one stored check (judge, kw, good records, red records) to its judge."""
    name, kw = chk.get("judge"), chk.get("kw") or {}
    good, red = chk.get("good"), chk.get("red")
    if not isinstance(good, list) or not good:
        faults.append(f"{where}: no stored good record")
        good = []
    if not isinstance(red, list) or not red:
        faults.append(f"{where}: no stored red record")
        red = []
    for k, rec in enumerate(good):
        got, why = _run_judge(name, rec, kw, table)
        if why:
            faults.append(f"{where}: good record {k}: {why}")
        elif got:
            faults.append(f"{where}: good record {k} reads red: {got[0]}")
    for k, item in enumerate(red):
        if not isinstance(item, dict) or "rec" not in item or not item.get("why"):
            faults.append(f"{where}: red record {k} has no why or no rec")
            continue
        got, why = _run_judge(name, item["rec"], kw, table)
        if why:
            faults.append(f"{where}: red record {k} ({item['why']}): {why}")
        elif not got:
            faults.append(f"{where}: red record {k} ({item['why']}) reads green")


def replay(n):
    """B_f for claim n: the fixture parses and has its keys; every row has a stored case; every stored good record
    reads green and every stored red record reads red through the same judges the live rows use; every mutant
    (planted faults, the null-target stub, the null-oracle) turns its row red through at least one read."""
    claim = f"C-DDS-{n}"
    path = FIXTURES / f"{claim}.sources.json"
    try:
        fx = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        pytest.fail(f"the known-bad fixture {path.name} cannot be read as JSON: {exc}", pytrace=False)
    if not isinstance(fx, dict):
        pytest.fail(f"the known-bad fixture {path.name} is not one JSON object", pytrace=False)
    faults = [f"fixture key {k!r} is missing" for k in FIXTURE_KEYS if k not in fx]
    if fx.get("claim") != claim:
        faults.append(f"claim is {fx.get('claim')!r}, want {claim!r}")
    if fx.get("lane") != "sources":
        faults.append(f"lane is {fx.get('lane')!r}, want 'sources'")
    if fx.get("doc") != DOC:
        faults.append(f"doc is {fx.get('doc')!r}, want {DOC!r}")
    if not (isinstance(fx.get("why"), str) and fx["why"].strip()):
        faults.append("why is empty")
    for s in walk_strings(fx):
        if ABS_PATH_RE.search(s):
            faults.append(f"the fixture holds an absolute machine path: {s[:60]!r}")
            break
    cases = fx.get("cases") if isinstance(fx.get("cases"), dict) else {}
    mutants = fx.get("mutants") if isinstance(fx.get("mutants"), list) else []
    tmp = Path(tempfile.mkdtemp(prefix="dds-replay-"))
    try:
        table = {"<PS>": str(tmp / "repo" / "pipe"), "<R>": str(tmp / "repo"), "<SKILL>": str(tmp / "skill")}
        for letter in ROW_LETTERS[n]:
            rid = f"{n}{letter}"
            case = cases.get(rid)
            if not isinstance(case, dict) or not isinstance(case.get("checks"), list) or not case["checks"]:
                faults.append(f"row {rid}: no stored case")
                continue
            if not (isinstance(case.get("setup"), str) and case["setup"].strip()):
                faults.append(f"row {rid}: no setup text")
            for k, chk in enumerate(case["checks"]):
                _replay_checks(faults, f"row {rid} check {k} ({chk.get('judge')})", chk, table)
        planted = [m for m in mutants if isinstance(m, dict) and not str(m.get("id", "")).startswith("null-")]
        if len(planted) < MIN_PLANTED[n]:
            faults.append(f"{len(planted)} planted-fault mutants, want at least {MIN_PLANTED[n]}")
        for kind in ("null-target", "null-oracle"):
            if not any(isinstance(m, dict) and str(m.get("id", "")).startswith(kind) for m in mutants):
                faults.append(f"no {kind} mutant")
        for m in mutants:
            if not isinstance(m, dict) or m.get("row") not in cases or not m.get("reads"):
                faults.append(f"mutant {m.get('id') if isinstance(m, dict) else m!r}: no row of this claim or no reads")
                continue
            flagged = False
            for r in m["reads"]:
                got, why = _run_judge(r.get("judge"), r.get("rec") or {}, r.get("kw") or {}, table)
                if why:
                    faults.append(f"mutant {m.get('id')}: {why}")
                flagged = flagged or bool(got)
            if not flagged:
                faults.append(f"mutant {m.get('id')} (row {m.get('row')}): every read stays green")
        if n == 16:
            bo = fx.get("b_o")
            if not isinstance(bo, dict):
                faults.append("fixture key 'b_o' is missing")
            else:
                _replay_checks(faults, "B_o", dict(bo, judge="driver_skip"), table)
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    if faults:
        raise AssertionError(f"{claim}: {len(faults)} faults in the known-bad replay\n  " + "\n  ".join(faults[:25]))


def test_dds_11_known_bad_reads_red():
    """@claim C-DDS-11 — B_f for rows 11a to 11j: every stored known-bad record reads red, every stored good record
    reads green, and every planted fault of the claim's Violation line (with the null-target and null-oracle
    mutants) turns its row red."""
    replay(11)


def test_dds_12_known_bad_reads_red():
    """@claim C-DDS-12 — B_f for rows 12a to 12h: every stored known-bad record reads red, every stored good record
    reads green, and every planted fault of the claim's Violation line (with the null-target and null-oracle
    mutants) turns its row red."""
    replay(12)


def test_dds_13_known_bad_reads_red():
    """@claim C-DDS-13 — B_f for rows 13a to 13h: every stored known-bad record reads red, every stored good record
    reads green, and every planted fault of the claim's Violation line (with the null-target and null-oracle
    mutants) turns its row red."""
    replay(13)


def test_dds_14_known_bad_reads_red():
    """@claim C-DDS-14 — B_f for rows 14a to 14f: every stored known-bad record reads red, every stored good record
    reads green, and every planted fault of the claim's Violation line (with the null-target and null-oracle
    mutants) turns its row red."""
    replay(14)


def test_dds_15_known_bad_reads_red():
    """@claim C-DDS-15 — B_f for rows 15a to 15f: every stored known-bad record reads red, every stored good record
    reads green, and every planted fault of the claim's Violation line (with the null-target and null-oracle
    mutants) turns its row red."""
    replay(15)


def test_dds_16_known_bad_reads_red():
    """@claim C-DDS-16 — B_f for rows 16a to 16e and the stored B_o records: every stored known-bad record reads
    red, every stored good record reads green, and every planted fault of the claim's Violation line (with the
    null-target and null-oracle mutants) turns its row red."""
    replay(16)


def test_dds_17_known_bad_reads_red():
    """@claim C-DDS-17 — B_f for rows 17a to 17i: every stored known-bad record reads red, every stored good record
    reads green, and every planted fault of the claim's Violation line (with the null-target and null-oracle
    mutants) turns its row red."""
    replay(17)
