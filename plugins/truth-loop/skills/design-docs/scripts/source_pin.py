#!/usr/bin/env python3
"""source_pin.py: pin one read source, with one captured file, into an append-only index.

Commands (R-DDS-06, R-DDS-07, R-DDS-10):
  source_pin.py --repo R next-id
  source_pin.py --repo R add --id S-NN --kind mcp|system|transcript|session --locator L
                             --file .truth/sources/S-NN.<ext> --model M [--tool T]

Run as `python3 -I source_pin.py ...`. Stdlib only. No sibling import, no subprocess, no network.
Exit 0 or 1: one JSON line on stdout. Exit 2: empty stdout, one line on stderr.
Sizes, hashes and the clock come from this script; no flag or environment variable carries them.
"""
import json
import os
import re
import sys

try:
    import tomllib
except ImportError:  # python older than 3.11
    tomllib = None

SCHEMA = "truth-design-docs/1"
KINDS = ("mcp", "system", "transcript", "session")
GITIGNORE_LINES = ("ledger.db", "sources/", "design-cos/", "design-rounds/", "design-review/", "design-checks/")
HANDLE_RE = re.compile(r"[a-z][a-z0-9]*")
ID_RE = re.compile(r"S-\d{2,}")
FILE_RE = re.compile(r"\.truth/sources/(S-\d{2,})\.([a-z0-9]{1,8})")
SESSION_RE = re.compile(r"session:([a-z][a-z0-9]*)-(\d{2,})")
ALIAS_RE = re.compile(r"[A-Za-z0-9_][A-Za-z0-9._-]*")
ELEMENT_RE = re.compile(r"E-[A-Z0-9]+-\d{2,}")

TOP_KEYS = {"schema", "ledger", "pipeline_scripts", "page", "read_tools", "public_locators", "private_models",
            "max_rounds", "max_no", "leak_words", "commit_answers", "dim_trigger", "sources_dir",
            "commit_register", "roots", "owner", "stakeholders"}
STK_KEYS = {"handle", "role", "signs", "channel"}


class Usage(Exception):
    """A usage refusal, a missing or unreadable input, or a bad config: exit 2."""


class Refuse(Exception):
    """A rule refused the act: exit 1."""

    def __init__(self, code, detail):
        Exception.__init__(self, code)
        self.code = code
        self.detail = detail


def one_line(text):
    text = " ".join(str(text).split())
    return text[:200]


# ---------------------------------------------------------------- command line
def parse_argv(argv):
    """Strict parse: exact flag names, one value each, no repeats, no bare word but the sub-command."""
    for t in argv:
        if t in ("-h", "--help"):
            raise Usage("no help text; see the skill")
    flags, pos = {}, []
    i = 0
    while i < len(argv):
        t = argv[i]
        if t.startswith("-") and t != "-":
            if t not in ("--repo", "--id", "--kind", "--locator", "--file", "--model", "--tool"):
                raise Usage("unknown flag " + one_line(t))
            if t in flags:
                raise Usage("flag given twice: " + t)
            if i + 1 >= len(argv):
                raise Usage("flag needs a value: " + t)
            flags[t] = argv[i + 1]
            i += 2
        else:
            pos.append(t)
            i += 1
    if "--repo" not in flags:
        raise Usage("--repo is required")
    if not pos:
        raise Usage("missing sub-command (next-id or add)")
    if len(pos) > 1:
        raise Usage("bare argument " + one_line(pos[1]))
    cmd = pos[0]
    if cmd not in ("next-id", "add"):
        raise Usage("unknown sub-command " + one_line(cmd))
    allowed = {"--repo"} if cmd == "next-id" else {"--repo", "--id", "--kind", "--locator", "--file", "--model", "--tool"}
    for f in flags:
        if f not in allowed:
            raise Usage("flag " + f + " does not belong to " + cmd)
    if cmd == "add":
        for f in ("--id", "--kind", "--locator", "--file", "--model"):
            if f not in flags:
                raise Usage("add needs " + f)
        if flags["--kind"] not in KINDS:
            raise Usage("unknown kind")
    return cmd, flags


# ---------------------------------------------------------------- config
def is_int(v):
    return isinstance(v, int) and not isinstance(v, bool)


def safe_rel(value, key):
    if not isinstance(value, str) or value == "" or "\x00" in value:
        raise Usage("config: " + key + " must be a folder path")
    if value.startswith("/") or value.startswith("\\") or re.match(r"^[A-Za-z]:", value):
        raise Usage("config: " + key + " must be repo-relative")
    parts = value.replace("\\", "/").split("/")
    if ".." in parts:
        raise Usage("config: " + key + " must not hold ..")
    return value


def str_list(v, key):
    if not isinstance(v, list) or not all(isinstance(x, str) for x in v):
        raise Usage("config: " + key + " must be a list of strings")
    return list(v)


def load_config(repo):
    path = os.path.join(repo, ".truth", "design-docs.toml")
    if tomllib is None:
        raise Usage("this python has no tomllib")
    try:
        with open(path, "rb") as fh:
            data = tomllib.loads(fh.read().decode("utf-8"))
    except (OSError, UnicodeDecodeError, tomllib.TOMLDecodeError):
        raise Usage("config file .truth/design-docs.toml missing or invalid")
    if not isinstance(data, dict):
        raise Usage("config is not a table")
    for k in data:
        if k not in TOP_KEYS:
            raise Usage("config: unknown key " + one_line(k))
    if data.get("schema") != SCHEMA:
        raise Usage("config: schema must be " + SCHEMA)
    cfg = {}
    for key, default in (("ledger", False), ("commit_answers", False), ("commit_register", False)):
        v = data.get(key, default)
        if not isinstance(v, bool):
            raise Usage("config: " + key + " must be true or false")
        cfg[key] = v
    cfg["pipeline_scripts"] = safe_rel(data.get("pipeline_scripts", "skills/pipeline/scripts"), "pipeline_scripts")
    cfg["page"] = safe_rel(data.get("page", "docs/design/build-dashboard.html"), "page")
    cfg["sources_dir"] = safe_rel(data.get("sources_dir", "docs/design/sources"), "sources_dir")
    for key in ("read_tools", "public_locators", "private_models"):
        cfg[key] = str_list(data.get(key, []), key)
    for key, default, floor in (("max_rounds", 5, 1), ("max_no", 3, 1), ("leak_words", 8, 6)):
        v = data.get(key, default)
        if not is_int(v) or v < floor:
            raise Usage("config: " + key + " must be an integer of at least " + str(floor))
        cfg[key] = v
    dt = data.get("dim_trigger", 3)
    if not ((is_int(dt) and dt >= 0) or dt == "off"):
        raise Usage("config: dim_trigger must be an integer of 0 or more, or off")
    cfg["dim_trigger"] = dt
    roots = data.get("roots", {})
    if not isinstance(roots, dict):
        raise Usage("config: roots must be a table")
    cfg["roots"] = {}
    for alias, folder in roots.items():
        if not ALIAS_RE.fullmatch(alias):
            raise Usage("config: bad root alias")
        cfg["roots"][alias] = safe_rel(folder, "roots." + alias)
    owner = data.get("owner")
    if not isinstance(owner, dict) or set(owner) != {"handle"}:
        raise Usage("config: [owner] must hold exactly handle")
    handles = []

    def handle(h):
        if not isinstance(h, str) or not HANDLE_RE.fullmatch(h) or h == "adv":
            raise Usage("config: bad handle")
        if h in handles:
            raise Usage("config: duplicate handle")
        handles.append(h)

    handle(owner["handle"])
    cfg["owner"] = owner["handle"]
    stk = data.get("stakeholders", [])
    if not isinstance(stk, list):
        raise Usage("config: stakeholders must be an array of tables")
    cfg["stakeholders"] = []
    for s in stk:
        if not isinstance(s, dict) or "handle" not in s or not set(s) <= STK_KEYS:
            raise Usage("config: bad stakeholder table")
        handle(s["handle"])
        for k in ("role", "channel"):
            if k in s and not isinstance(s[k], str):
                raise Usage("config: stakeholder " + k + " must be a string")
        signs = s.get("signs", [])
        if signs != "all":
            if not isinstance(signs, list) or not all(isinstance(x, str) and ELEMENT_RE.fullmatch(x) for x in signs):
                raise Usage("config: stakeholder signs must be all or a list of element ids")
        cfg["stakeholders"].append({"handle": s["handle"], "signs": signs})
    real_repo = os.path.realpath(repo)
    sd = os.path.realpath(os.path.join(repo, cfg["sources_dir"]))
    if sd != real_repo and not sd.startswith(real_repo + os.sep):
        raise Usage("config: sources_dir leaves the repo")
    if cfg["ledger"]:
        ps = os.path.join(repo, cfg["pipeline_scripts"])
        for name in ("ledger.py", "gate_phase.py"):
            if not os.path.isfile(os.path.join(ps, name)):
                raise Usage("config: ledger = true but pipeline_scripts lacks " + name)
    return cfg


# ---------------------------------------------------------------- the index
def read_index(path):
    """The index lines as dicts, in order. A missing file is empty. An unparsable line is unreadable input."""
    if not os.path.lexists(path):
        return [], b""
    if not os.path.isfile(path):
        raise Usage("the index is not a regular file")
    try:
        with open(path, "rb") as fh:
            raw = fh.read()
        text = raw.decode("utf-8")
    except (OSError, UnicodeDecodeError):
        raise Usage("the index is unreadable")
    lines = []
    for ln in text.split("\n")[:-1] if text.endswith("\n") else (text.split("\n") if text else []):
        try:
            obj = json.loads(ln)
        except ValueError:
            raise Usage("the index holds a line that is not JSON")
        if not isinstance(obj, dict) or not isinstance(obj.get("id"), str):
            raise Usage("the index holds a line that is not an object with an id")
        lines.append(obj)
    return lines, raw


def next_id(lines):
    top = 0
    for o in lines:
        m = re.fullmatch(r"S-(\d+)", o.get("id", ""))
        if m:
            top = max(top, int(m.group(1)))
    return "S-%02d" % (top + 1)


# ---------------------------------------------------------------- .truth/.gitignore
def ensure_gitignore(repo):
    path = os.path.join(repo, ".truth", ".gitignore")
    try:
        with open(path, "rb") as fh:
            raw = fh.read()
        exists = True
    except FileNotFoundError:
        raw, exists = b"", False
    have = set(x.strip() for x in raw.decode("utf-8", "replace").splitlines())
    missing = [x for x in GITIGNORE_LINES if x not in have]
    if exists and not missing:
        return
    add = "".join(x + "\n" for x in missing).encode("utf-8")
    if raw and not raw.endswith(b"\n"):
        add = b"\n" + add
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "ab") as fh:
        fh.write(add)


# ---------------------------------------------------------------- add
def check_file(repo, rel_arg, pin_id):
    import posixpath
    rel = rel_arg
    if os.path.isabs(rel):
        rel = os.path.relpath(rel, os.path.abspath(repo))
    rel = posixpath.normpath(rel.replace(os.sep, "/"))
    m = FILE_RE.fullmatch(rel)
    if not m:
        raise Refuse("bad_file", "the captured file must be .truth/sources/<id>.<ext> with a lowercase extension")
    if m.group(1) != pin_id:
        raise Refuse("bad_file", "the captured file is named for another id than " + pin_id)
    full = os.path.join(repo, rel)
    real = os.path.realpath(full)
    real_repo = os.path.realpath(repo)
    if not real.startswith(real_repo + os.sep):
        raise Refuse("bad_file", "the captured file for " + pin_id + " lies outside the repo")
    if not os.path.isfile(full):
        raise Refuse("bad_file", "no regular captured file for " + pin_id)
    return full


def check_locator(cfg, kind, locator, tool):
    """The canonical locator string; a Refuse for a bad one."""
    if kind == "mcp":
        try:
            obj = json.loads(locator)
        except ValueError:
            raise Refuse("bad_locator", "an mcp locator must be a JSON object")
        if not isinstance(obj, dict):
            raise Refuse("bad_locator", "an mcp locator must be a JSON object")
        if tool is None:
            raise Refuse("tool_required", "kind mcp needs --tool")
        if obj.get("tool") != tool:
            raise Refuse("bad_locator", "--tool differs from the tool the locator names")
        return json.dumps(obj, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
    if kind == "session":
        if tool is not None:
            raise Refuse("tool_refused", "a session source takes no --tool")
        if not SESSION_RE.fullmatch(locator):
            raise Refuse("bad_locator", "a session locator reads session:<handle>-NN")
        return locator
    if kind == "system" and tool is None:
        raise Refuse("tool_required", "kind system needs --tool")
    m = re.fullmatch(r"([^:/]+):(.+)", locator, re.S)
    if not m:
        raise Refuse("bad_locator", "a locator reads <alias>:<relative path>")
    alias, rel = m.group(1), m.group(2)
    if alias not in cfg["roots"]:
        raise Refuse("bad_locator", "the alias is not in [roots]")
    if rel.startswith("/") or rel.startswith("\\") or ".." in rel.replace("\\", "/").split("/") or "\x00" in rel:
        raise Refuse("bad_locator", "a locator path must be relative and hold no ..")
    return locator


def do_add(repo, cfg, flags, lines):
    import datetime
    import fnmatch
    import hashlib
    pin_id, kind = flags["--id"], flags["--kind"]
    locator, model = flags["--locator"], flags["--model"]
    tool = flags.get("--tool")
    want = next_id(lines)
    if pin_id != want:
        raise Refuse("id_not_next", "the id is not the next id " + want)
    if any(o.get("id") == pin_id for o in lines):
        raise Refuse("duplicate_id", "the id " + pin_id + " is already in the index")
    if tool is not None and tool not in cfg["read_tools"]:
        raise Refuse("tool_off_list", "the tool is not in read_tools")
    full = check_file(repo, flags["--file"], pin_id)
    canon = check_locator(cfg, kind, locator, tool)
    if model == "":
        raise Refuse("model_empty", "the model name is empty")
    public = kind != "session" and any(fnmatch.fnmatchcase(canon, p) for p in cfg["public_locators"])
    cls = "public" if public else "private"
    if cls == "private" and not cfg["private_models"]:
        raise Refuse("no_private_models", "a private source needs a non-empty private_models list")
    try:
        with open(full, "rb") as fh:
            data = fh.read()
    except OSError:
        raise Refuse("bad_file", "the captured file cannot be read")
    sup = None
    for o in lines:
        if o.get("locator") == canon:
            sup = o["id"]
    now = datetime.datetime.now().astimezone().replace(microsecond=0)
    rec = {"at": now.isoformat(), "bytes": len(data), "class": cls, "id": pin_id, "kind": kind,
           "locator": canon, "model": model, "sha256": hashlib.sha256(data).hexdigest(), "supersedes": sup}
    line = (json.dumps(rec, sort_keys=True, ensure_ascii=False) + "\n").encode("utf-8")
    return rec, line


def main(argv):
    cmd, flags = parse_argv(argv)
    repo = flags["--repo"]
    if not os.path.isdir(repo):
        raise Usage("--repo is not an existing directory")
    try:
        cfg = load_config(repo)
    except Usage as e:
        raise Usage("design-docs.toml: " + one_line(e))
    index_path = os.path.join(repo, cfg["sources_dir"], "index.jsonl")
    lines, raw = read_index(index_path)
    if cmd == "next-id":
        return 0, {"ok": True, "exit": 0, "id": next_id(lines)}
    try:
        rec, line = do_add(repo, cfg, flags, lines)
    except Refuse as r:
        return 1, {"ok": False, "exit": 1, "code": r.code, "detail": r.detail, "id": flags["--id"]}
    os.makedirs(os.path.dirname(index_path), exist_ok=True)
    pre = b"\n" if raw and not raw.endswith(b"\n") else b""
    with open(index_path, "ab") as fh:
        fh.write(pre + line)
    ensure_gitignore(repo)
    return 0, {"ok": True, "exit": 0, "id": rec["id"], "kind": rec["kind"], "class": rec["class"],
               "sha256": rec["sha256"], "bytes": rec["bytes"], "supersedes": rec["supersedes"]}


def run():
    try:
        code, ans = main(sys.argv[1:])
    except Usage as e:
        sys.stderr.write("source_pin.py: " + one_line(e) + "\n")
        return 2
    except Exception as e:  # never a traceback
        sys.stderr.write("source_pin.py: internal fault " + type(e).__name__ + "\n")
        return 2
    sys.stdout.write(json.dumps(ans, sort_keys=True) + "\n")
    return code


if __name__ == "__main__":
    sys.exit(run())
