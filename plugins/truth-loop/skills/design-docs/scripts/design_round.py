#!/usr/bin/env python3
"""design_round.py: the revision rounds of the design-docs skill (R-DDS-25 .. R-DDS-32).

  design_round.py --repo R --slug S start --drafter-model M [--cause C]
  design_round.py --repo R --slug S question add --round N (--element E | --picture ID | --conflict CFL-NN)
                                                 --kind restate|predict|break --text T [--input-source S-NN | --fixture T]
  design_round.py --repo R --slug S answer --round N --question Q --kind answer|redirect --text T [--element E]
  design_round.py --repo R --slug S call --round N --role ROLE (--model M | --owner-graded) --input ID [--input ID ...]
  design_round.py --repo R --slug S grade --round N --question Q --answer A --grade match|partial|miss --call R:I
                                          [--support La-b] [--override --reason-text T --cite C]
  design_round.py --repo R --slug S stop-check [--owner-stop]
  design_round.py --repo R --slug S ready --round N
  design_round.py --repo R --slug S page init | page set --from F

Run as `python3 -I design_round.py ...`. Stdlib only. No sibling import. The one subprocess here runs the dashboard
lint at the start of a round, and the gate driver at ready when the ledger is on.
Exit 0 or 1: one JSON line on stdout. Exit 2: empty stdout, one line on stderr.
Every check runs before the first byte is written; the writes then go out together. Answers go only into the
ignored answers file; the round file holds ids and hashes.
"""
import json
import os
import re
import sys

try:
    import tomllib
except ImportError:  # python older than 3.11
    tomllib = None

GROUPS = ("sources", "register", "elements", "rounds", "privacy")
CITE_RE = re.compile(r"(?<![A-Za-z0-9-])(S-\d{2,})#L(\d+)(?:-(\d+))?(?!\d)")
PY3_RE = re.compile(r"^python3(\.\d+)?$")

SCHEMA = "truth-design-docs/1"
RESULT_SCHEMA = "truth-design-check/1"
GITIGNORE_LINES = ("ledger.db", "sources/", "design-cos/", "design-rounds/", "design-review/", "design-checks/")
HANDLE_RE = re.compile(r"[a-z][a-z0-9]*")
SLUG_RE = re.compile(r"[A-Za-z0-9][A-Za-z0-9._-]*")
ALIAS_RE = re.compile(r"[A-Za-z0-9_][A-Za-z0-9._-]*")
ELEMENT_RE = re.compile(r"E-[A-Z0-9]+-\d{2,}")
SESSION_RE = re.compile(r"session:([a-z][a-z0-9]*)-(\d{2,})")
CAPTURED_RE = re.compile(r"(S-\d{2,})\.([a-z0-9]{1,8})")
CITE_ARG_RE = re.compile(r"(S-\d{2,})#L(\d+)(?:-(\d+))?")
AREA_RE = re.compile(r"[A-Z0-9]+")
DEC_RE = re.compile(r"D-([A-Z0-9]+)-(\d{2,})")
CFL_RE = re.compile(r"CFL-(\d{2,})")
INT_RE = re.compile(r"\d+")
CALL_RE = re.compile(r"(\d+):(\d+)")
PARK_RE = re.compile(r"[0-9a-f]{64} \S+#RSN-\d{2,}")
HEX64_RE = re.compile(r"[0-9a-f]{64}")
CONFIG_REL = ".truth/design-docs.toml"
CAPTURED_REL = ".truth/sources"
CONTROL_RE = re.compile(r"[\x00-\x1f\x7f\x85  ]")

TOP_KEYS = {"schema", "ledger", "pipeline_scripts", "page", "read_tools", "public_locators", "private_models",
            "max_rounds", "max_no", "leak_words", "commit_answers", "dim_trigger", "sources_dir",
            "commit_register", "roots", "owner", "stakeholders"}
STK_KEYS = {"handle", "role", "signs", "channel"}


# sub-command words -> (required flags, optional flags, repeatable flags, boolean flags)
SPECS = {
    ("start",): (("--drafter-model",), ("--cause",), (), ()),
    ("question", "add"): (("--round", "--kind", "--text"), ("--element", "--picture", "--conflict", "--input-source",
                                                           "--fixture"), (), ()),
    ("answer",): (("--round", "--question", "--kind", "--text"), ("--element",), (), ()),
    ("call",): (("--round", "--role"), ("--model",), ("--input",), ("--owner-graded",)),
    ("grade",): (("--round", "--question", "--answer", "--grade", "--call"), ("--support", "--reason-text", "--cite"),
                 (), ("--override",)),
    ("stop-check",): ((), (), (), ("--owner-stop",)),
    ("ready",): (("--round",), (), (), ()),
    ("page", "init"): ((), (), (), ()),
    ("page", "set"): (("--from",), (), (), ()),
}
CLOSED = {
    ("call", "--role"): ("reader", "drafter", "grader", "conflict-reader", "case-writer", "other"),
    ("answer", "--kind"): ("answer", "redirect"),
    ("grade", "--grade"): ("match", "partial", "miss"),
    ("question", "add", "--kind"): ("restate", "predict", "break"),
}
INT_FLAGS = ("--round",)


class Usage(Exception):
    """A usage refusal, a missing or unreadable input, or a bad config: exit 2."""


class Refuse(Exception):
    """A rule refused the act: exit 1. finding is one finding dict or a list of them."""

    def __init__(self, code, detail, ident=None, finding=None):
        Exception.__init__(self, code)
        self.code = code
        self.detail = detail
        self.ident = ident
        self.finding = finding


def one_line(text):
    text = " ".join(str(text).split())
    return text[:200]


def rs_words(text):
    return re.findall(r"[^\W_]+", text.casefold())


# ---------------------------------------------------------------- command line
def parse_argv(argv):
    """Strict parse: exact flag names, one value each (several for the repeatable ones), bare words only as the
    sub-command words."""
    for t in argv:
        if t in ("-h", "--help"):
            raise Usage("no help text; see the skill")
    known = {"--repo", "--slug"}
    for spec in SPECS.values():
        for group in spec:
            known.update(group)
    booleans = set()
    for spec in SPECS.values():
        booleans.update(spec[3])
    occ, pos = [], []
    i = 0
    while i < len(argv):
        t = argv[i]
        if t.startswith("-") and t != "-":
            if t not in known:
                raise Usage("unknown flag " + one_line(t))
            if t in booleans:
                occ.append((t, True))
                i += 1
                continue
            if i + 1 >= len(argv):
                raise Usage("flag needs a value: " + t)
            occ.append((t, argv[i + 1]))
            i += 2
        else:
            pos.append(t)
            i += 1
    cmd = tuple(pos)
    rep = SPECS[cmd][2] if cmd in SPECS else ()
    flags = {}
    for t, v in occ:
        if t in rep:
            flags.setdefault(t, []).append(v)
        elif t in flags:
            raise Usage("flag given twice: " + t)
        else:
            flags[t] = v
    if "--repo" not in flags:
        raise Usage("--repo is required")
    if "--slug" not in flags:
        raise Usage("--slug is required")
    if not SLUG_RE.fullmatch(flags["--slug"]):
        raise Usage("--slug is not a valid slug")
    if not pos:
        raise Usage("missing sub-command")
    if cmd not in SPECS:
        if len(pos) > 2 or (pos and pos[0] not in {k[0] for k in SPECS}):
            raise Usage("unknown sub-command or bare argument " + one_line(pos[-1]))
        raise Usage("unknown or incomplete sub-command " + one_line(" ".join(pos)))
    req, opt, rep, boo = SPECS[cmd]
    allowed = {"--repo", "--slug"} | set(req) | set(opt) | set(rep) | set(boo)
    for f in flags:
        if f not in allowed:
            raise Usage("flag " + f + " does not belong to " + " ".join(cmd))
    for f in req:
        if f not in flags:
            raise Usage(" ".join(cmd) + " needs " + f)
    for key, words in CLOSED.items():
        if cmd == key[:-1] and key[-1] in flags and flags[key[-1]] not in words:
            raise Usage("off-list word for " + key[-1])
    for f in INT_FLAGS:
        if f in flags and not INT_RE.fullmatch(flags[f]):
            raise Usage(f + " must be a whole number")
    if cmd == ("call",) and ("--model" in flags) == ("--owner-graded" in flags):
        raise Usage("call needs --model or --owner-graded, not both and not neither")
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


# ---------------------------------------------------------------- reading files
def sha_bytes(data):
    import hashlib
    return hashlib.sha256(data).hexdigest()


def read_bytes(path):
    try:
        with open(path, "rb") as fh:
            return fh.read()
    except OSError:
        return None


def read_text(path):
    """A file's text; empty for a missing file; unreadable input for anything else."""
    if not os.path.lexists(path):
        return ""
    if not os.path.isfile(path):
        raise Usage("an input is not a regular file")
    raw = read_bytes(path)
    if raw is None:
        raise Usage("an input is unreadable")
    try:
        return raw.decode("utf-8")
    except UnicodeDecodeError:
        raise Usage("an input is not UTF-8")


def parse_jsonl(text, what):
    out = []
    for ln in text.split("\n"):
        if not ln.strip():
            continue
        try:
            obj = json.loads(ln)
        except ValueError:
            raise Usage("the " + what + " holds a line that is not JSON")
        if not isinstance(obj, dict):
            raise Usage("the " + what + " holds a line that is not an object")
        out.append(obj)
    return out


def direct_files(repo, rel_dir, suffix=None):
    full = os.path.join(repo, rel_dir)
    out = []
    try:
        names = sorted(os.listdir(full))
    except OSError:
        return out
    for n in names:
        if suffix is not None and not n.endswith(suffix):
            continue
        if os.path.isfile(os.path.join(full, n)):
            out.append(rel_dir + "/" + n)
    return out


def tree_files(repo, rel_dir):
    out = []
    base = os.path.join(repo, rel_dir)
    for root, dirs, files in os.walk(base):
        dirs.sort()
        for n in sorted(files):
            full = os.path.join(root, n)
            if os.path.isfile(full):
                out.append(os.path.relpath(full, repo).replace(os.sep, "/"))
    return sorted(out)


def captured_files(repo):
    out = []
    for rel in direct_files(repo, CAPTURED_REL):
        m = CAPTURED_RE.fullmatch(rel.rsplit("/", 1)[1])
        if m:
            out.append((m.group(1), rel))
    return out


def index_rel(cfg):
    return cfg["sources_dir"].replace("\\", "/").rstrip("/") + "/index.jsonl"


def count_lines(data):
    n = data.count(b"\n")
    if data and not data.endswith(b"\n"):
        n += 1
    return n


def read_source_index(path):
    """The source index lines as dicts, in order. A missing file is empty."""
    return parse_jsonl(read_text(path), "source index")


# ---------------------------------------------------------------- the step gate
def sources_fingerprint(repo, cfg):
    """The fingerprint of the sources group: config, index and captured files, as design_check computes it."""
    files = [CONFIG_REL, index_rel(cfg)] + [rel for _, rel in captured_files(repo)]
    lines = []
    for rel in sorted(set(f for f in files if os.path.isfile(os.path.join(repo, f)))):
        data = read_bytes(os.path.join(repo, rel))
        if data is None:
            continue
        lines.append(rel + " " + sha_bytes(data))
    lines.sort()
    return sha_bytes(("\n".join(lines)).encode("utf-8"))


def stored_sources_fingerprint(repo, slug):
    """The fingerprint of an ok sources group in the stored result file, or None when the file is absent, unreadable,
    of another schema, or holds no ok sources group."""
    raw = read_bytes(os.path.join(repo, ".truth", "design-checks", slug + ".json"))
    if raw is None:
        return None
    try:
        obj = json.loads(raw.decode("utf-8"))
    except (ValueError, UnicodeDecodeError):
        return None
    if not isinstance(obj, dict) or obj.get("schema") != RESULT_SCHEMA or not isinstance(obj.get("groups"), dict):
        return None
    g = obj["groups"].get("sources")
    if not (isinstance(g, dict) and g.get("ok") is True and isinstance(g.get("fingerprint"), str)
            and HEX64_RE.fullmatch(g["fingerprint"])):
        return None
    return g["fingerprint"]


def gate_open(repo, cfg, slug):
    stored = stored_sources_fingerprint(repo, slug)
    return stored is not None and stored == sources_fingerprint(repo, cfg)


# ---------------------------------------------------------------- paths
def paths_of(cfg, slug):
    people = ("docs/decisions/" + slug + "-people.md") if cfg["commit_register"] else (
        ".truth/design-cos/" + slug + "-people.md")
    return {
        "people": people,
        "reasons": ".truth/design-cos/" + slug + "-reasons.md",
        "cos": "docs/decisions/" + slug + "-cos-index.jsonl",
        "decisions": "docs/decisions/" + slug + "-decisions.md",
        "conflicts": "docs/decisions/" + slug + "-conflicts.md",
        "dims": "docs/decisions/" + slug + "-dimensions.jsonl",
    }


class Ctx:
    def __init__(self, repo, cfg, slug):
        self.repo, self.cfg, self.slug = repo, cfg, slug
        self.p = paths_of(cfg, slug)
        self.src_lines = read_source_index(os.path.join(repo, index_rel(cfg)))
        self.src = {}
        for o in self.src_lines:
            if isinstance(o.get("id"), str) and o["id"] not in self.src:
                self.src[o["id"]] = o
        self.writes = {}

    def full(self, key):
        return os.path.join(self.repo, self.p[key])

    def text(self, key):
        """The text of a register file, with this call's pending write taking the place of the disk."""
        rel = self.p[key]
        if rel in self.writes:
            return self.writes[rel].decode("utf-8")
        return read_text(self.full(key))

    def put(self, key, text):
        self.writes[self.p[key]] = text.encode("utf-8")

    def index(self):
        """(raw lines, parsed dicts) of the cos index."""
        text = self.text("cos")
        raws = [ln for ln in text.split("\n") if ln.strip()]
        objs = []
        for ln in raws:
            try:
                o = json.loads(ln)
            except ValueError:
                raise Usage("the cos index holds a line that is not JSON")
            if not isinstance(o, dict) or not isinstance(o.get("id"), str):
                raise Usage("the cos index holds a line that is not an object with an id")
            objs.append(o)
        return raws, objs

    def opened(self):
        return os.path.isfile(self.full("cos")) or self.p["cos"] in self.writes


# ---------------------------------------------------------------- cites
def resolve_cite(ctx, cite):
    """The source line of a cite that exists, whose captured file is here and whose range fits. Refuse otherwise."""
    if cite is None or cite == "":
        raise Refuse("cite_missing", "a cite is required")
    m = CITE_ARG_RE.fullmatch(cite)
    if not m:
        raise Refuse("bad_cite", "a cite reads S-NN#La-b")
    sid = m.group(1)
    a = int(m.group(2))
    b = int(m.group(3)) if m.group(3) is not None else a
    irel = index_rel(ctx.cfg)
    if sid not in ctx.src:
        raise Refuse("unknown_source", "no index line holds " + sid, sid,
                     {"file": irel, "id": sid, "code": "unknown_source", "detail": "no index line holds this id"})
    paths = [rel for i, rel in captured_files(ctx.repo) if i == sid]
    if not paths:
        raise Refuse("source_not_here", "the captured file of " + sid + " is not here", sid,
                     {"file": irel, "id": sid, "code": "source_not_here",
                      "detail": "the captured file of this source is not in the repo"})
    data = read_bytes(os.path.join(ctx.repo, paths[0]))
    if data is None:
        raise Refuse("source_not_here", "the captured file of " + sid + " is not readable", sid,
                     {"file": irel, "id": sid, "code": "source_not_here",
                      "detail": "the captured file of this source is not readable"})
    if a < 1 or a > b or b > count_lines(data):
        raise Refuse("range_past_end", "the cited range of " + sid + " does not fit its file", sid,
                     {"file": paths[0], "id": sid, "code": "range_past_end",
                      "detail": "the cited line range is empty, reversed or past the end"})
    return ctx.src[sid]


def owner_cite(ctx, cite):
    """An owner act needs a cite to the owner's own session."""
    line = resolve_cite(ctx, cite)
    m = SESSION_RE.fullmatch(line.get("locator", "")) if isinstance(line.get("locator"), str) else None
    if line.get("kind") != "session" or not m or m.group(1) != ctx.cfg["owner"]:
        raise Refuse("owner_cite", "this act needs a cite to the owner's own session")
    return line


def transcript_cite(ctx, cite):
    line = resolve_cite(ctx, cite)
    if line.get("kind") != "transcript":
        raise Refuse("transcript_cite", "this act needs a cite to a transcript")
    return line


# ---------------------------------------------------------------- blocks
def find_block(text, ident, level=3):
    """(start, end) line numbers of the block that starts at `#*level ident`, or None. A block ends at the next
    heading of level 1 to 3."""
    lines = text.split("\n")
    start = None
    for i, ln in enumerate(lines):
        if re.match(r"^#{%d} %s(\s|$)" % (level, re.escape(ident)), ln):
            start = i
            break
    if start is None:
        return None
    end = len(lines)
    for j in range(start + 1, len(lines)):
        if re.match(r"^#{1,3}\s", lines[j]):
            end = j
            break
    return start, end


def trim_block(lines):
    out = list(lines)
    while out and not out[-1].strip():
        out.pop()
    return out


def block_hash(lines):
    return sha_bytes("\n".join(trim_block(lines)).encode("utf-8"))


def append_block(text, header, block):
    """The text with a block (list of lines) and a blank line appended; a new file starts with its header."""
    if not text:
        text = header + "\n\n"
    elif not text.endswith("\n"):
        text += "\n"
    return text + "\n".join(block) + "\n\n"


def set_block(text, start, end, new_lines):
    lines = text.split("\n")
    lines[start:end] = new_lines
    return "\n".join(lines)


def next_number(ids, pattern):
    top = 0
    for i in ids:
        m = re.fullmatch(pattern, i)
        if m:
            top = max(top, int(m.group(1)))
    return top + 1


def label_value(lines, name):
    for ln in lines:
        if ln.startswith(name + ":"):
            return ln.split(":", 1)[1].strip()
    return None


def check_text(*values):
    for v in values:
        if v is not None and CONTROL_RE.search(v):
            raise Refuse("control_char", "a text value holds a line break or a control character")


# ---------------------------------------------------------------- reasons
def add_reason(ctx, reason_text):
    """Append an RSN block to the pending reasons file; (reference string, number)."""
    text = ctx.text("reasons")
    ids = re.findall(r"^### RSN-(\d+)", text, re.M)
    n = max([int(x) for x in ids] + [0]) + 1
    block = ["### RSN-%02d" % n, "text: " + reason_text]
    text = append_block(text, "# Reasons for " + ctx.slug, block)
    ctx.put("reasons", text)
    ref = "%s %s#RSN-%02d" % (block_hash(block), ctx.p["reasons"], n)
    return ref, n


def need_reason(flags):
    r = flags.get("--reason-text")
    if r is None or r == "":
        raise Refuse("reason_missing", "a reason text is required")
    return r



# ---------------------------------------------------------------- the commit
def ensure_gitignore_bytes(repo):
    """The new bytes of .truth/.gitignore, or None when it already holds all six lines."""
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
        return None
    add = "".join(x + "\n" for x in missing).encode("utf-8")
    if raw and not raw.endswith(b"\n"):
        add = b"\n" + add
    return raw + add


def commit_writes(repo, writes):
    """Write every pending file: first all temp files, then the renames."""
    gi = ensure_gitignore_bytes(repo)
    if gi is not None:
        writes = dict(writes)
        writes[".truth/.gitignore"] = gi
    tmps = []
    try:
        for rel in sorted(writes):
            full = os.path.join(repo, rel)
            os.makedirs(os.path.dirname(full), exist_ok=True)
            tmp = full + ".tmp-%d" % os.getpid()
            with open(tmp, "wb") as fh:
                fh.write(writes[rel])
            tmps.append((tmp, full))
        for tmp, full in tmps:
            os.replace(tmp, full)
        tmps = []
    finally:
        for tmp, _full in tmps:
            if os.path.lexists(tmp):
                os.unlink(tmp)



# >>> shared:rounds
# One reading of the revision-round files, used by design_check.py and design_round.py alike (R-DDS-04: no sibling
# import, so each script holds the same region). The fingerprint of a group, the block hashes of the design doc and
# the page, and the class of one call input all come from here.
RS_FENCE_RE = re.compile(r"^\s{0,3}(```|~~~)")
RS_ELEMENT_RE = re.compile(r"^#### (E-[A-Z0-9]+-\d{2,}) · ")
RS_DECISION_RE = re.compile(r"^### (D-[A-Z0-9]+-\d{2,})(?:\s|$)")
RS_PEOPLE_RE = re.compile(r"^### ((?:VAL|CON)-[A-Za-z0-9]+-\d{2,})(?:\s|$)")
RS_ANSWER_RE = re.compile(r"^### (A-r\d{2,}-\d{2,})(?:\s|$)")
RS_CONFLICT_RE = re.compile(r"^### (CFL-\d{2,})(?:\s|$)")
RS_SOURCE_TOKEN_RE = re.compile(r"(?<![A-Za-z0-9-])(S-\d{2,})(?![A-Za-z0-9-])")
RS_ATTRS = ("data-phase", "data-element", "data-ring")
RS_MARK_BEGIN = b"<!-- build-dashboard:data:begin -->"
RS_MARK_END = b"<!-- build-dashboard:data:end -->"


def rs_sha(data):
    import hashlib
    return hashlib.sha256(data).hexdigest()


def rs_read(path):
    """The bytes of a regular file, or None."""
    try:
        if not os.path.isfile(path):
            return None
        with open(path, "rb") as fh:
            return fh.read()
    except OSError:
        return None


def rs_text(repo, rel):
    raw = rs_read(os.path.join(repo, rel))
    return "" if raw is None else raw.decode("utf-8", "replace")


def page_bytes(repo, cfg):
    """The page's bytes with the data block between the markers replaced by one newline; raw when the page lacks
    exactly one marker pair. None when the page is absent."""
    raw = rs_read(os.path.join(repo, cfg["page"]))
    if raw is None:
        return None
    if raw.count(RS_MARK_BEGIN) == 1 and raw.count(RS_MARK_END) == 1:
        a = raw.index(RS_MARK_BEGIN) + len(RS_MARK_BEGIN)
        b = raw.index(RS_MARK_END)
        if a <= b:
            return raw[:a] + b"\n" + raw[b:]
    return raw


def rs_read_set(repo, cfg, group):
    """The repo-relative files one group reads (the page is handled apart), sorted, each once."""
    config = [CONFIG_REL]
    index = [index_rel(cfg)]
    captured = [rel for _, rel in captured_files(repo)]
    design = direct_files(repo, "docs/design", ".md")
    decisions = tree_files(repo, "docs/decisions")
    cos = tree_files(repo, ".truth/design-cos")
    register = config + index + cos + decisions + design
    rounds = register + tree_files(repo, "docs/design/rounds") + tree_files(repo, ".truth/design-rounds")
    if group == "sources":
        files = config + index + captured
    elif group == "register":
        files = register
    elif group == "elements":
        files = design + decisions
    elif group == "rounds":
        files = rounds
    else:
        files = rounds + captured + direct_files(repo, "docs/design", ".json") + tree_files(repo, "docs/design/review")
    return sorted(set(f for f in files if os.path.isfile(os.path.join(repo, f))))


def rs_fingerprint(repo, cfg, group):
    lines = []
    for rel in rs_read_set(repo, cfg, group):
        data = rs_read(os.path.join(repo, rel))
        if data is None:
            continue
        lines.append(rel + " " + rs_sha(data))
    if group in ("rounds", "privacy"):
        page = page_bytes(repo, cfg)
        if page is not None:
            lines.append(cfg["page"].replace("\\", "/") + " " + rs_sha(page))
    lines.sort()
    return rs_sha(("\n".join(lines)).encode("utf-8"))


def rs_without_concerns(rel, data):
    """The bytes of a people file or a cos index without its concern entries (ids that start CON-); other files as read.
    Reading, not stated in the claims (C-DDS-04 against row 49b): a concern add or park between register checks does
    not stale the `core` hash at a round start, because the register already tolerates `concern_unplaced` there (C-DDS-04
    row 04k, spec open question 1) and row 49b adds and parks a concern, then starts round 1 with no register rerun.
    A value block moving still stales it (row 04o). `ready` and `release` read the whole fingerprint, so a concern
    edit still blocks them until the register runs again."""
    if rel.endswith("-people.md"):
        keep, skip = [], False
        for ln in data.decode("utf-8", "replace").split("\n"):
            if ln.startswith("### "):
                skip = ln.startswith("### CON-")
            if not skip:
                keep.append(ln)
        return "\n".join(keep).encode("utf-8")
    if rel.endswith("-cos-index.jsonl"):
        keep = []
        for ln in data.decode("utf-8", "replace").split("\n"):
            try:
                obj = json.loads(ln)
            except ValueError:
                obj = None  # a line that is no JSON object (a blank last line, say) stays in the hashed bytes as it is
            if not (isinstance(obj, dict) and str(obj.get("id", "")).startswith("CON-")):
                keep.append(ln)
        return "\n".join(keep).encode("utf-8")
    return data


def rs_register_parts(repo, cfg):
    """Two hashes that split the register read set: `core` holds everything except the design docs, the conflict
    lists and the reasons file, `design` holds the design docs. A round may start after a design doc moved when the elements group has
    checked it since, and after a conflict list, the reasons file or a concern entry moved (an owner act writes
    them), because the register tolerates open conflicts and unplaced concerns. The concern blocks of the people
    file and the concern lines of the cos index stay out of `core`; a value block moving still counts."""
    core, design = [], []
    for rel in rs_read_set(repo, cfg, "register"):
        data = rs_read(os.path.join(repo, rel))
        if data is None:
            continue
        line = rel + " " + rs_sha(rs_without_concerns(rel, data))
        if rel.startswith("docs/design/"):
            design.append(line)
        elif not rel.endswith(("-conflicts.md", "-reasons.md")):
            core.append(line)
    return (rs_sha("\n".join(sorted(core)).encode("utf-8")), rs_sha("\n".join(sorted(design)).encode("utf-8")))


def rs_result(repo, slug):
    """The stored groups of a valid result file: {name: {ok, fingerprint, findings: [[code, id]]}}."""
    raw = rs_read(os.path.join(repo, ".truth", "design-checks", slug + ".json"))
    if raw is None:
        return {}
    try:
        obj = json.loads(raw.decode("utf-8"))
    except (ValueError, UnicodeDecodeError):
        return {}
    if not isinstance(obj, dict) or obj.get("schema") != RESULT_SCHEMA or not isinstance(obj.get("groups"), dict):
        return {}
    out = {}
    for name, g in obj["groups"].items():
        if (name in GROUPS and isinstance(g, dict) and isinstance(g.get("ok"), bool)
                and isinstance(g.get("fingerprint"), str) and HEX64_RE.fullmatch(g["fingerprint"])):
            pairs = []
            for p in g.get("findings", []) if isinstance(g.get("findings"), list) else []:
                if isinstance(p, list) and len(p) == 2 and all(isinstance(x, str) for x in p):
                    pairs.append([p[0], p[1]])
            out[name] = {"ok": g["ok"], "fingerprint": g["fingerprint"], "findings": pairs}
            for k in ("core", "design"):
                if isinstance(g.get(k), str) and HEX64_RE.fullmatch(g[k]):
                    out[name][k] = g[k]
    return out


def rs_trim(lines):
    out = list(lines)
    while out and not out[-1].strip():
        out.pop()
    return out


def rs_block_sha(lines):
    return rs_sha("\n".join(rs_trim(lines)).encode("utf-8"))


def rs_md_blocks(text, ident_re, top):
    """{id: lines} of the blocks whose heading matches ident_re; a block ends before the next heading of level
    1 to `top`. The first block of an id wins."""
    lines = text.split("\n")
    out = {}
    heading = re.compile(r"^#{1,%d}\s" % top)
    for i, ln in enumerate(lines):
        m = ident_re.match(ln)
        if m and m.group(1) not in out:
            end = len(lines)
            for j in range(i + 1, len(lines)):
                if heading.match(lines[j]):
                    end = j
                    break
            out[m.group(1)] = lines[i:end]
    return out


def rs_infence(lines):
    flags = []
    inside = False
    for ln in lines:
        if RS_FENCE_RE.match(ln):
            inside = not inside
            flags.append(True)
        else:
            flags.append(inside)
    return flags


def rs_element_blocks(text):
    """{id: lines} of the element blocks of a design doc, fence lines and fenced text kept, so the lines hash the way
    a reader sees the block. A heading inside a fence ends nothing."""
    lines = text.split("\n")
    fl = rs_infence(lines)
    out = {}
    for i, ln in enumerate(lines):
        if fl[i]:
            continue
        m = RS_ELEMENT_RE.match(ln)
        if m and m.group(1) not in out:
            end = len(lines)
            for j in range(i + 1, len(lines)):
                if not fl[j] and re.match(r"^#{1,4}\s", lines[j]):
                    end = j
                    break
            out[m.group(1)] = lines[i:end]
    return out


def rs_pictures(pb):
    """[(id, sha256)] of the svg elements of the page bytes, in page order. The id is the id attribute of the
    opening tag, else svg-N by position."""
    out = []
    if pb is None:
        return out
    for k, m in enumerate(re.finditer(rb"<svg\b.*?</svg>", pb, re.S | re.I), 1):
        blob = m.group(0)
        head = re.match(rb"<svg\b[^>]*>", blob, re.I)
        idm = re.search(rb"(?<![A-Za-z0-9-])id\s*=\s*[\"']([^\"']+)[\"']", head.group(0)) if head else None
        out.append((idm.group(1).decode("utf-8", "replace") if idm else "svg-%d" % k, rs_sha(blob)))
    return out


def rs_tags(pb):
    """{attr: [values in first-occurrence order]} of the data-phase, data-element and data-ring tags of the page."""
    out = {}
    text = pb.decode("utf-8", "replace") if pb is not None else ""
    for attr in RS_ATTRS:
        seen = []
        for m in re.finditer(r"(?<![A-Za-z0-9-])" + attr + r"\s*=\s*[\"']([^\"']*)[\"']", text):
            if m.group(1) not in seen:
                seen.append(m.group(1))
        out[attr] = seen
    return out


def rs_snapshot(repo, cfg, slug):
    """What the round files remember of the design now: element, decision and picture hashes, the tag lists and the
    hash of every doc and of the page."""
    design = rs_text(repo, "docs/design/" + slug + "-design.md")
    elements = dict((i, rs_block_sha(l)) for i, l in rs_element_blocks(design).items())
    decisions = dict((i, rs_block_sha(l)) for i, l in rs_md_blocks(
        rs_text(repo, "docs/decisions/" + slug + "-decisions.md"), RS_DECISION_RE, 3).items())
    pb = page_bytes(repo, cfg)
    pics = {}
    for pid, h in rs_pictures(pb):
        pics.setdefault(pid, h)
    doc_sha = {}
    for rel in direct_files(repo, "docs/design", ".md"):
        data = rs_read(os.path.join(repo, rel))
        if data is not None:
            doc_sha[rel] = rs_sha(data)
    return {"elements": elements, "decisions": decisions, "pictures": pics, "tags": rs_tags(pb),
            "doc_sha": doc_sha, "page_sha": rs_sha(pb) if pb is not None else None}


def rs_rounds(repo, slug):
    """[(n, rel, obj or None)] of the round files docs/design/rounds/<slug>-rNN.json, by number. obj is None when the
    file does not parse to an object of the round schema."""
    pat = re.compile(re.escape(slug) + r"-r(\d{2,})\.json")
    out = []
    for rel in direct_files(repo, "docs/design/rounds", ".json"):
        m = pat.fullmatch(rel.rsplit("/", 1)[1])
        if not m:
            continue
        raw = rs_read(os.path.join(repo, rel))
        obj = None
        try:
            o = json.loads(raw.decode("utf-8")) if raw is not None else None
            if isinstance(o, dict) and o.get("schema") == "truth-design-round/1":
                obj = o
        except (ValueError, UnicodeDecodeError):
            obj = None
        out.append((int(m.group(1)), rel, obj))
    out.sort(key=lambda t: t[0])
    return out


def rs_matches(rounds):
    """The set of (id, block hash) that some grade of some round binds with match or override."""
    out = set()
    for _n, _rel, o in rounds:
        if not o:
            continue
        for g in o.get("grades", []) if isinstance(o.get("grades"), list) else []:
            if isinstance(g, dict) and g.get("grade") in ("match", "override") and isinstance(g.get("bound"), dict):
                b = g["bound"]
                if isinstance(b.get("id"), str) and isinstance(b.get("sha256"), str):
                    out.add((b["id"], b["sha256"]))
    return out


def rs_source_rows(repo, cfg):
    """{id: (object, raw line)} of the first index line of each id; an unreadable line is skipped."""
    out = {}
    raw = rs_read(os.path.join(repo, index_rel(cfg)))
    if raw is None:
        return out
    for ln in raw.decode("utf-8", "replace").split("\n"):
        if not ln.strip():
            continue
        try:
            o = json.loads(ln)
        except ValueError:
            continue
        if isinstance(o, dict) and isinstance(o.get("id"), str) and o["id"] not in out:
            out[o["id"]] = (o, ln)
    return out


def rs_source_public(cfg, row):
    import fnmatch
    loc = row.get("locator")
    return (row.get("kind") != "session" and row.get("class") == "public" and isinstance(loc, str)
            and any(fnmatch.fnmatchcase(loc, p) for p in cfg["public_locators"]))


def rs_people_rel(cfg, slug):
    return ("docs/decisions/" + slug + "-people.md") if cfg["commit_register"] else (
        ".truth/design-cos/" + slug + "-people.md")


def rs_inherent_private(iid):
    return iid == "REGISTER" or iid.startswith(("A-", "VAL-", "CON-"))


def rs_open_conflicts(repo, slug):
    """[(id, [entry ids])] of the conflict entries whose status is open, in file order. A conflict sent for review waits on its people, not on the owner."""
    text = rs_text(repo, "docs/decisions/" + slug + "-conflicts.md")
    out = []
    for ident, lines in rs_md_blocks(text, RS_CONFLICT_RE, 3).items():
        status, entries = None, []
        for ln in lines:
            if ln.startswith("status:"):
                status = ln.split(":", 1)[1].strip()
            elif ln.startswith("entries:"):
                entries = [x.strip() for x in ln.split(":", 1)[1].split(",") if x.strip()]
        if status == "open":
            out.append((ident, entries))
    return out


def rs_input(repo, cfg, slug, iid):
    """(class, sha256, present) of one call input as the bytes on disk give it now, or None when nothing here holds
    the id. The class comes from the input, never from a flag (R-DDS-11)."""
    if re.fullmatch(r"S-\d{2,}", iid):
        row = rs_source_rows(repo, cfg).get(iid)
        if row is None:
            return None
        cls = "public" if rs_source_public(cfg, row[0]) else "private"
        caps = [rel for i, rel in captured_files(repo) if i == iid]
        data = rs_read(os.path.join(repo, caps[0])) if caps else None
        if data is not None:
            return (cls, rs_sha(data), True)
        return (cls, rs_sha(row[1].encode("utf-8")), False)
    if iid == "REGISTER":
        data = rs_read(os.path.join(repo, rs_people_rel(cfg, slug)))
        return None if data is None else ("private", rs_sha(data), True)
    if re.fullmatch(r"(?:VAL|CON)-[A-Za-z0-9]+-\d{2,}", iid):
        blocks = rs_md_blocks(rs_text(repo, rs_people_rel(cfg, slug)), RS_PEOPLE_RE, 3)
        if iid in blocks:
            return ("private", rs_block_sha(blocks[iid]), True)
        return None
    m = re.fullmatch(r"A-r(\d{2,})-\d{2,}", iid)
    if m:
        blocks = rs_md_blocks(rs_text(repo, ".truth/design-rounds/r" + m.group(1) + "-answers.md"), RS_ANSWER_RE, 3)
        return ("private", rs_block_sha(blocks[iid]), True) if iid in blocks else None
    if re.fullmatch(r"E-[A-Z0-9]+-\d{2,}", iid) or re.fullmatch(r"D-[A-Z0-9]+-\d{2,}", iid):
        if iid.startswith("E-"):
            blocks = rs_element_blocks(rs_text(repo, "docs/design/" + slug + "-design.md"))
        else:
            blocks = rs_md_blocks(rs_text(repo, "docs/decisions/" + slug + "-decisions.md"), RS_DECISION_RE, 3)
        if iid not in blocks:
            return None
        rows = rs_source_rows(repo, cfg)
        cls = "public"
        for sm in RS_SOURCE_TOKEN_RE.finditer("\n".join(blocks[iid])):
            row = rows.get(sm.group(1))
            if row is not None and not rs_source_public(cfg, row[0]):
                cls = "private"
        return (cls, rs_block_sha(blocks[iid]), True)
    if re.fullmatch(r"Q-r\d{2,}-\d{2,}", iid):
        rows = rs_source_rows(repo, cfg)
        for _n, _rel, o in rs_rounds(repo, slug):
            for q in (o or {}).get("questions", []) if isinstance((o or {}).get("questions"), list) else []:
                if isinstance(q, dict) and q.get("id") == iid and isinstance(q.get("sha256"), str):
                    cls = "public"
                    for s in q.get("from", []) if isinstance(q.get("from"), list) else []:
                        row = rows.get(s)
                        if row is not None and not rs_source_public(cfg, row[0]):
                            cls = "private"
                    return (cls, q["sha256"], True)
        return None
    return None
# <<< shared:rounds




# ---------------------------------------------------------------- the round files
ROUNDS_REL = "docs/design/rounds"
STARTER_PARTS = ("..", "..", "pipeline", "templates", "build-dashboard.html")
LEDGER_STAGE = "design-ready"
READY_SCHEMA = "truth-design-ready/1"
ROUND_SCHEMA = "truth-design-round/1"
STATE_WORDS = ("added", "changed", "removed", "same", "moved")
TOLERATED = ("conflict_open", "conflict_missing", "concern_unplaced")
JUDGES = ("grader", "conflict-reader", "case-writer")
SUPPORT_RE = re.compile(r"L\d+(?:-\d+)?")
DATA_ATTR_RE = re.compile(rb"(?<![A-Za-z0-9_-])(data-[A-Za-z][A-Za-z0-9-]*)\s*=")


def round_rel(slug, n):
    return "%s/%s-r%02d.json" % (ROUNDS_REL, slug, n)


def page_rel(n):
    return ".truth/design-rounds/r%02d-page.md" % n


def answers_rel(n):
    return ".truth/design-rounds/r%02d-answers.md" % n


def mark_rel(slug):
    return "%s/%s-ready.json" % (ROUNDS_REL, slug)


def dump_json(obj):
    return (json.dumps(obj, sort_keys=True, indent=1) + "\n").encode("utf-8")


def need_rounds(repo, slug, flags):
    """The usage gate of the commands that work inside a round: a round file must exist, and the named round too."""
    have = rs_rounds(repo, slug)
    if not have:
        raise Usage("revision rounds have not started: run start first")
    if "--round" in flags:
        n = int(flags["--round"])
        if n not in [t[0] for t in have]:
            raise Usage("revision rounds: there is no round " + str(n))
    return have


def load_round(ctx, n):
    rel = round_rel(ctx.slug, n)
    if rel in ctx.writes:
        return json.loads(ctx.writes[rel].decode("utf-8"))
    raw = read_bytes(os.path.join(ctx.repo, rel))
    try:
        obj = json.loads(raw.decode("utf-8")) if raw is not None else None
    except (ValueError, UnicodeDecodeError):
        obj = None
    if not isinstance(obj, dict) or obj.get("schema") != ROUND_SCHEMA:
        raise Usage("revision rounds: round " + str(n) + " is not a readable round file")
    for key in ("calls", "questions", "answers", "grades", "changes"):
        if not isinstance(obj.get(key), list):
            obj[key] = []
    return obj


def save_round(ctx, n, obj):
    ctx.writes[round_rel(ctx.slug, n)] = dump_json(obj)


def read_pending(ctx, rel):
    if rel in ctx.writes:
        return ctx.writes[rel].decode("utf-8")
    return read_text(os.path.join(ctx.repo, rel))


def owner_decisions(repo, cfg, slug, items):
    """Each open item as an owner decision with its default: an open conflict parks, an element with no match keeps
    its words as they stand."""
    conflicts = set(c for c, _e in rs_open_conflicts(repo, slug))
    return [{"id": i, "default": "park" if i in conflicts else "keep as written"} for i in items]


def open_items(repo, cfg, slug, rounds):
    """The ids that still block the owner loop: open conflicts, then elements with no match at their current text.
    A picture nobody graded yet reads as a coverage gap, and a gap does not stop a round from starting."""
    snap = rs_snapshot(repo, cfg, slug)
    matches = rs_matches(rounds)
    items = [cid for cid, _e in rs_open_conflicts(repo, slug)]
    items += [i for i, h in sorted(snap["elements"].items()) if (i, h) not in matches]
    return items


# ---------------------------------------------------------------- the people gate and the cause check
def gate_people(repo, cfg, slug, tolerant, relaxed=False):
    """Exit 2 naming people unless the stored register group is current. A group that is not ok passes only when
    every stored finding is a conflict or a concern the owner still has to place (tolerant). With relaxed (a round
    start), a register that moved only in a conflict list, the reasons file, a concern entry (rs_without_concerns;
    a reading for C-DDS-04 against row 49b, not stated in the claims), or only in a design doc that the elements group
    has checked since, still counts: the owner loop edits these between rounds, and ready demands a current register."""
    g = rs_result(repo, slug).get("register")
    if g is None:
        raise Usage("people is not finished: run design_check --only register first")
    if g["fingerprint"] != rs_fingerprint(repo, cfg, "register"):
        stale = Usage("people is not finished: the register changed after its last check; run design_check --only register")
        if not relaxed or "core" not in g or "design" not in g:
            raise stale
        core, design = rs_register_parts(repo, cfg)
        el = rs_result(repo, slug).get("elements")
        checked = el is not None and el["ok"] and el["fingerprint"] == rs_fingerprint(repo, cfg, "elements")
        if core != g["core"] or (design != g["design"] and not checked):
            raise stale
    if not g["ok"]:
        codes = [p[0] for p in g["findings"]]
        if not (tolerant and codes and all(c in TOLERATED for c in codes)):
            raise Usage("people is not finished: the register check holds findings")
    return g


def split_causes(raw):
    """[(target or None, cite)] of the one --cause value (start takes one cause; None when absent)."""
    out = []
    for v in ([raw] if raw is not None else []):
        if "=" in v:
            t, c = v.split("=", 1)
            out.append((t, c))
        else:
            out.append((None, v))
    return out


def cause_refusal(repo, cfg, slug, flags):
    """Before the intake gate: a cause that cites an indexed source whose file is gone is a refusal (exit 1), the way
    design_cos reports a missing cite file, when a finished intake is on record."""
    if stored_sources_fingerprint(repo, slug) is None:
        return None
    ctx = Ctx(repo, cfg, slug)
    for _t, c in split_causes(flags.get("--cause")):
        if CITE_ARG_RE.fullmatch(c):
            try:
                resolve_cite(ctx, c)
            except Refuse as r:
                if r.code == "source_not_here":
                    return {"ok": False, "exit": 1, "code": r.code, "detail": r.detail, "id": r.ident,
                            "findings": [r.finding] if r.finding else []}
    return None


def check_cause_cites(ctx, causes, have):
    """Refuse a cause that names no real cite. A source cite must resolve; an answer id must sit in a round file."""
    known = set()
    for _n, _rel, o in have:
        for a in (o or {}).get("answers", []) if isinstance((o or {}).get("answers"), list) else []:
            if isinstance(a, dict) and isinstance(a.get("id"), str):
                known.add(a["id"])
    for _t, c in causes:
        if CITE_ARG_RE.fullmatch(c):
            resolve_cite(ctx, c)
        elif re.fullmatch(r"A-r\d{2,}-\d{2,}", c):
            if c not in known:
                raise Refuse("bad_cause", "no round file holds the answer " + c, c)
        else:
            raise Refuse("bad_cause", "a cause reads S-NN#La-b or A-rNN-NN", c)


# ---------------------------------------------------------------- the page
def part_heading(k, text):
    return "(%d) %s" % (k, text)


REVIEW_PACKET_RE = re.compile(r"(.+)-p(\d{2,})\.json")


def returned_elements(repo, slug):
    """[(element, [cite, ...])] of each element a stakeholder sent back (R-DDS-38): its latest reply or reopen line in the
    review log is a `no` reply, on the latest packet that holds it; the cites are those of every handle whose latest
    reply on that packet is a `no`. A log or packet that does not parse names nothing."""
    latest = {}
    for rel in direct_files(repo, "docs/design/review", ".json"):
        m = REVIEW_PACKET_RE.fullmatch(rel.rsplit("/", 1)[1])
        if not m or m.group(1) != slug:
            continue
        raw = read_bytes(os.path.join(repo, rel))
        try:
            obj = json.loads(raw.decode("utf-8")) if raw is not None else None
        except (ValueError, UnicodeDecodeError):
            continue
        if not isinstance(obj, dict) or not isinstance(obj.get("elements"), list):
            continue
        pid = obj.get("id") if isinstance(obj.get("id"), str) else "P-%s-%02d" % (slug, int(m.group(2)))
        for e in obj["elements"]:
            if isinstance(e, dict) and isinstance(e.get("id"), str):
                if e["id"] not in latest or latest[e["id"]][0] < int(m.group(2)):
                    latest[e["id"]] = (int(m.group(2)), pid)
    try:
        lines = parse_jsonl(read_text(os.path.join(repo, "docs/design/review/%s-reviews.jsonl" % slug)), "review log")
    except Usage:
        return []
    last, order = {}, []
    for o in lines:
        eid = o.get("element")
        if not isinstance(eid, str) or o.get("kind") not in ("reply", "reopen"):
            continue
        if eid not in order:
            order.append(eid)
        last[eid] = o
    out = []
    for eid in order:
        o = last[eid]
        if o.get("kind") != "reply" or o.get("verdict") != "no":
            continue
        pid = o.get("packet")
        if eid in latest and latest[eid][1] != pid:
            continue
        per = {}
        for x in lines:
            if x.get("kind") == "reply" and x.get("element") == eid and x.get("packet") == pid:
                per[x.get("handle")] = x
        cites = [x.get("cite") for _h, x in sorted(per.items(), key=lambda kv: str(kv[0]))
                 if x.get("verdict") == "no" and isinstance(x.get("cite"), str)]
        out.append((eid, cites))
    return out


def build_page(cfg, slug, n, snap, prev, changes, repo):
    """The five-part page of one round, as text. Every line stays terse so a line names its id and one state.
    An element a stakeholder sent back with a `no` comes first, with its pinned reply cites (R-DDS-38)."""
    lines = ["# Round %d" % n, ""]
    lines.append(part_heading(1, "Change table, with each cause"))
    for eid, cites in returned_elements(repo, slug):
        lines.append("- %s returned no %s" % (eid, " ".join(cites) if cites else "NONE"))
    if changes:
        for c in changes:
            cause = " ".join(c["cause"]) if c["cause"] else "NONE"
            lines.append("- %s %s cause %s" % (c["id"], c["state"], cause))
    else:
        lines.append("- none")
    lines += ["", part_heading(2, "Doc diff per element")]
    pe = prev["elements"] if prev else {}
    ids = sorted(set(pe) | set(snap["elements"]))
    for i in ids:
        if i not in pe:
            st = "added"
        elif i not in snap["elements"]:
            st = "removed"
        elif pe[i] != snap["elements"][i]:
            st = "changed"
        else:
            st = "same"
        lines.append("- %s %s" % (i, st))
    if not ids:
        lines.append("- none")
    lines += ["", part_heading(3, "Picture diff")]
    pt = prev["tags"] if prev else {}
    shown = 0
    for attr in RS_ATTRS:
        old = pt.get(attr, []) if isinstance(pt.get(attr, []), list) else []
        new = snap["tags"].get(attr, [])
        for k, v in enumerate(new):
            if not v:
                continue
            if v not in old:
                lines.append("- %s added %s" % (v, attr))
                shown += 1
            elif old.index(v) != k:
                lines.append("- %s moved %s" % (v, attr))
                shown += 1
        for v in old:
            if v and v not in new:
                lines.append("- %s removed %s" % (v, attr))
                shown += 1
    pp = prev["pictures"] if prev else {}
    for pid in sorted(set(pp) | set(snap["pictures"])):
        if pid not in pp:
            st = "added"
        elif pid not in snap["pictures"]:
            st = "removed"
        elif pp[pid] != snap["pictures"][pid]:
            st = "changed"
        else:
            st = "same"
        lines.append("- picture %s %s" % (pid, st))
        shown += 1
    if not shown:
        lines.append("- none")
    lines += ["", part_heading(4, "Open items")]
    items = []
    for cid, entries in rs_open_conflicts(repo, slug):
        items.append("- %s open %s" % (cid, " ".join(entries)))
    cos = rs_text(repo, "docs/decisions/" + slug + "-cos-index.jsonl")
    decisions = rs_md_blocks(rs_text(repo, "docs/decisions/" + slug + "-decisions.md"), RS_DECISION_RE, 3)
    placed = set()
    for blk in decisions.values():
        for ln in blk:
            if ln.startswith("Concerns:"):
                placed.update(re.findall(r"[A-Z][A-Za-z0-9]*(?:-[A-Za-z0-9]+)+", ln.split(":", 1)[1]))
    for ln in cos.split("\n"):
        try:
            o = json.loads(ln)
        except ValueError:
            continue
        if (isinstance(o, dict) and isinstance(o.get("id"), str) and o["id"].startswith("CON-")
                and not o["id"].startswith("CON-ADV-") and o["id"] not in placed and "park" not in o):
            items.append("- %s concern neither rolled nor parked" % o["id"])
    blocks = rs_element_blocks(rs_text(repo, "docs/design/" + slug + "-design.md"))
    cited = set()
    for eid in sorted(blocks):
        body = "\n".join(blocks[eid])
        if not CITE_RE.search(body):
            items.append("- %s no source cite" % eid)
        cited.update(m.group(1) for m in RS_SOURCE_TOKEN_RE.finditer(body))
    for did in sorted(decisions):
        if "Open" in decisions[did]:
            items.append("- %s decision open" % did)
    for sid in sorted(rs_source_rows(repo, cfg)):
        if sid not in cited:
            items.append("- %s source no element cites" % sid)
    lines += items if items else ["- none"]
    lines += ["", part_heading(5, "Check questions")]
    return "\n".join(lines) + "\n"


# ---------------------------------------------------------------- the lint
def python3_path():
    import shutil
    exe = sys.executable
    if exe and PY3_RE.match(os.path.basename(exe)):
        return exe
    found = shutil.which("python3")
    if not found:
        raise Usage("no python3 on the path to run the checker")
    return found


def run_lint(repo, cfg):
    """(lint object or None, advice lines). The dashboard script runs only when the pipeline folder holds it."""
    import subprocess
    script = os.path.join(repo, cfg["pipeline_scripts"], "dashboard.py")
    if not os.path.isfile(script):
        return None, []
    argv = [python3_path(), "-I", script, "--repo", repo, "--page", cfg["page"].replace("\\", "/"), "--lint"]
    try:
        proc = subprocess.run(argv, cwd=repo, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
                              stderr=subprocess.PIPE, shell=False)
    except OSError as e:
        raise Refuse("lint_not_started", "the dashboard lint did not start: " + one_line(type(e).__name__ + " " + (e.strerror or "")),
                     "lint")
    err = [one_line(x) for x in proc.stderr.decode("utf-8", "replace").split("\n") if x.strip()]
    faults = None
    try:
        o = json.loads(proc.stdout.decode("utf-8", "replace").strip().split("\n")[-1])
        if isinstance(o, dict) and is_int(o.get("faults")):
            faults = o["faults"]
    except (ValueError, IndexError):
        faults = None
    if faults is None:
        faults = len(err)
    return {"exit": proc.returncode, "faults": faults}, err[:10]


# ---------------------------------------------------------------- start
def do_start(ctx, flags):
    repo, cfg, slug = ctx.repo, ctx.cfg, ctx.slug
    dm = flags["--drafter-model"]
    if dm not in cfg["private_models"]:
        raise Refuse("drafter_not_private", "the drafter model is not on private_models", dm)
    have = rs_rounds(repo, slug)
    n = (have[-1][0] if have else 0) + 1
    if n > cfg["max_rounds"]:
        items = open_items(repo, cfg, slug, have)
        if items:
            raise Refuse("round_cap", "the round cap is reached; open: " + ", ".join(items), items[0])
    causes = split_causes(flags.get("--cause"))
    check_cause_cites(ctx, causes, have)
    snap = rs_snapshot(repo, cfg, slug)
    prev = None
    for _n, _rel, o in reversed(have):
        if o is not None and isinstance(o.get("snapshot"), dict):
            prev = o["snapshot"]
            break
    changes = []
    if prev is not None:
        glob = [c for t, c in causes if t is None]
        per = {}
        for t, c in causes:
            if t is not None:
                per.setdefault(t, []).append(c)
        for kind, key in (("element", "elements"), ("decision", "decisions"), ("picture", "pictures")):
            old = prev.get(key, {}) if isinstance(prev.get(key), dict) else {}
            new = snap[key]
            for i in sorted(set(old) | set(new)):
                if i not in old:
                    st = "added"
                elif i not in new:
                    st = "removed"
                elif old[i] != new[i]:
                    st = "changed"
                else:
                    continue
                cause = per.get(i) or (glob if glob else None)
                changes.append({"id": i, "kind": kind, "state": st, "cause": list(cause) if cause else None})
    lint, advice = run_lint(repo, cfg)
    obj = {"schema": ROUND_SCHEMA, "round": n, "drafter_model": dm, "calls": [], "lint": lint, "questions": [],
           "answers": [], "grades": [], "changes": changes, "snapshot": snap}
    save_round(ctx, n, obj)
    ctx.writes[page_rel(n)] = build_page(cfg, slug, n, snap, prev, changes, repo).encode("utf-8")
    return {"ok": True, "exit": 0, "round": n, "round_file": round_rel(slug, n), "page": page_rel(n),
            "lint": lint, "advice": advice}


# ---------------------------------------------------------------- question add
def do_question_add(ctx, flags):
    repo, cfg, slug = ctx.repo, ctx.cfg, ctx.slug
    n = int(flags["--round"])
    obj = load_round(ctx, n)
    targets = [k for k in ("--element", "--picture", "--conflict") if k in flags]
    if len(targets) != 1:
        raise Usage("question add needs exactly one of --element, --picture, --conflict")
    target = flags[targets[0]]
    if "--input-source" in flags and "--fixture" in flags:
        raise Usage("question add takes --input-source or --fixture, not both")
    text = flags["--text"]
    check_text(text, flags.get("--fixture"))
    if text.strip() == "":
        raise Refuse("text_missing", "a question needs text")
    snap = rs_snapshot(repo, cfg, slug)
    if targets[0] == "--element" and target not in snap["elements"]:
        raise Refuse("unknown_target", "the design doc holds no element " + target, target)
    if targets[0] == "--picture" and target not in snap["pictures"]:
        raise Refuse("unknown_target", "the page holds no picture " + target, target)
    if targets[0] == "--conflict" and target not in [c for c, _e in rs_open_conflicts(repo, slug)] and \
            target not in rs_md_blocks(rs_text(repo, "docs/decisions/" + slug + "-conflicts.md"), RS_CONFLICT_RE, 3):
        raise Refuse("unknown_target", "the conflicts file holds no entry " + target, target)
    frm = []
    if "--input-source" in flags:
        sid = flags["--input-source"]
        row = ctx.src.get(sid)
        if row is None:
            raise Refuse("unknown_source", "no index line holds " + sid, sid)
        if flags["--kind"] == "predict" and not rs_source_public(cfg, row):
            raise Refuse("predict_private", "a predict question may not draw on a private source", sid)
        frm = [sid]
    qid = "Q-r%02d-%02d" % (n, len(obj["questions"]) + 1)
    obj["questions"].append({"id": qid, "kind": flags["--kind"], "target": target, "from": frm,
                             "sha256": sha_bytes(text.encode("utf-8"))})
    save_round(ctx, n, obj)
    prel = page_rel(n)
    page = read_pending(ctx, prel)
    if page and not page.endswith("\n"):
        page += "\n"
    line = "- %s %s %s: %s" % (qid, flags["--kind"], target, text)
    if "--fixture" in flags:
        line += " | fixture: " + flags["--fixture"]
    ctx.writes[prel] = (page + line + "\n").encode("utf-8")
    return {"ok": True, "exit": 0, "round": n, "question": qid}


# ---------------------------------------------------------------- answer
def answer_blocks(ctx, n):
    return rs_md_blocks(read_pending(ctx, answers_rel(n)), RS_ANSWER_RE, 3)


def do_answer(ctx, flags):
    n = int(flags["--round"])
    obj = load_round(ctx, n)
    qid = flags["--question"]
    kind = flags["--kind"]
    if kind == "redirect" and "--element" not in flags:
        raise Usage("answer --kind redirect needs --element")
    if kind == "answer" and "--element" in flags:
        raise Usage("--element belongs to a redirect answer")
    if qid not in [q.get("id") for q in obj["questions"] if isinstance(q, dict)]:
        raise Refuse("unknown_question", "the round holds no question " + qid, qid)
    text = flags["--text"]
    check_text(text)
    if text.strip() == "":
        raise Refuse("text_missing", "an answer needs text")
    if kind == "redirect":
        if flags["--element"] not in rs_snapshot(ctx.repo, ctx.cfg, ctx.slug)["elements"]:
            raise Refuse("unknown_target", "the design doc holds no element " + flags["--element"], flags["--element"])
    prefix = "A-r%02d-" % n
    body = read_pending(ctx, answers_rel(n))
    top = max([int(m) for m in re.findall(r"^### " + re.escape(prefix) + r"(\d+)", body, re.M)] + [0])
    aid = "%s%02d" % (prefix, top + 1)
    block = ["### " + aid, "question: " + qid, "kind: " + kind]
    if kind == "redirect":
        block.append("element: " + flags["--element"])
    block.append("text: " + text)
    ctx.writes[answers_rel(n)] = append_block(body, "# Answers round %d" % n, block).encode("utf-8")
    entry = {"id": aid, "question": qid, "kind": kind, "sha256": block_hash(block)}
    if kind == "redirect":
        entry["element"] = flags["--element"]
    obj["answers"].append(entry)
    save_round(ctx, n, obj)
    return {"ok": True, "exit": 0, "round": n, "answer": aid}


# ---------------------------------------------------------------- call
def do_call(ctx, flags):
    repo, cfg, slug = ctx.repo, ctx.cfg, ctx.slug
    n = int(flags["--round"])
    obj = load_round(ctx, n)
    owner = "--owner-graded" in flags
    if owner == ("--model" in flags):
        raise Usage("call needs --model or --owner-graded, not both and not neither")
    model = "owner" if owner else flags["--model"]
    role = flags["--role"]
    ids = flags.get("--input", [])
    if not ids:
        raise Refuse("call_no_inputs", "a call lists at least one --input")
    inputs, private = [], False
    for iid in ids:
        got = rs_input(repo, cfg, slug, iid)
        if got is None:
            raise Refuse("unknown_input", "no file here holds the input " + iid, iid)
        cls, sha, _present = got
        private = private or cls == "private"
        inputs.append({"id": iid, "sha256": sha})
    if not owner:
        if role in JUDGES and model == obj.get("drafter_model"):
            raise Refuse("drafter_model_judges", "the drafter model may not take the role " + role, model)
        if private and model not in cfg["private_models"]:
            raise Refuse("class_model_mismatch", "a private input needs a model on private_models", model)
    obj["calls"].append({"role": role, "model": model, "class": "private" if private else "public",
                         "inputs": inputs, "owner_graded": owner})
    save_round(ctx, n, obj)
    return {"ok": True, "exit": 0, "call": "%d:%d" % (n, len(obj["calls"])), "class": "private" if private else "public"}


# ---------------------------------------------------------------- grade
def has_shared_run(a_words, b_words, k):
    if len(a_words) < k or len(b_words) < k:
        return False
    grams = set(" ".join(b_words[i:i + k]) for i in range(len(b_words) - k + 1))
    return any(" ".join(a_words[i:i + k]) in grams for i in range(len(a_words) - k + 1))


def do_grade(ctx, flags):
    repo, cfg, slug = ctx.repo, ctx.cfg, ctx.slug
    n = int(flags["--round"])
    obj = load_round(ctx, n)
    qid, aid, grade = flags["--question"], flags["--answer"], flags["--grade"]
    question = next((q for q in obj["questions"] if isinstance(q, dict) and q.get("id") == qid), None)
    if question is None:
        raise Refuse("unknown_question", "the round holds no question " + qid, qid)
    answer = next((a for a in obj["answers"] if isinstance(a, dict) and a.get("id") == aid), None)
    if answer is None or answer.get("question") != qid:
        raise Refuse("unknown_answer", "the round holds no answer " + aid + " to " + qid, aid)
    m = CALL_RE.fullmatch(flags["--call"])
    if not m:
        raise Usage("--call reads R:I")
    cr, ci = int(m.group(1)), int(m.group(2))
    if cr != n:
        raise Refuse("call_other_round", "the grader call must come from round " + str(n), flags["--call"])
    cobj = obj
    if ci < 1 or ci > len(cobj["calls"]) or not isinstance(cobj["calls"][ci - 1], dict):
        raise Refuse("unknown_call", "no call " + flags["--call"] + " is recorded", flags["--call"])
    call = cobj["calls"][ci - 1]
    if call.get("role") != "grader":
        raise Refuse("call_not_grader", "the call is not a grader call", flags["--call"])
    owner = call.get("owner_graded") is True
    if not owner:
        if call.get("model") == obj.get("drafter_model"):
            raise Refuse("drafter_model_judges", "the drafter model may not grade", flags["--call"])
        if call.get("model") not in cfg["private_models"]:
            raise Refuse("grader_not_private", "the grader model is not on private_models", flags["--call"])
    support = flags.get("--support")
    if support is not None and not SUPPORT_RE.fullmatch(support):
        raise Refuse("bad_support", "a support reads L<a>-<b>", aid)
    if grade == "match" and support is None and "--override" not in flags:
        raise Refuse("support_missing", "a match needs --support", aid)
    # what the grade binds to
    snap = rs_snapshot(repo, cfg, slug)
    bound = None
    elem_words = None
    if answer.get("kind") == "redirect":
        eid = answer.get("element")
        if eid not in snap["elements"]:
            raise Refuse("unknown_target", "the design doc holds no element " + str(eid), str(eid))
        bound = {"id": eid, "sha256": snap["elements"][eid]}
    elif question.get("target") in snap["elements"]:
        eid = question["target"]
        bound = {"id": eid, "sha256": snap["elements"][eid]}
    elif question.get("target") in snap["pictures"]:
        bound = {"id": question["target"], "sha256": snap["pictures"][question["target"]]}
    elif str(question.get("target")).startswith("CFL-"):
        bound = None
    else:
        raise Refuse("unknown_target", "the bound element or picture is not here now", str(question.get("target")))
    if bound is not None and bound["id"] in snap["elements"]:
        blk = rs_element_blocks(rs_text(repo, "docs/design/" + slug + "-design.md")).get(bound["id"], [])
        elem_words = rs_words("\n".join(blk))
    entry = {"answer": aid, "question": qid, "call": flags["--call"], "support": support, "bound": bound,
             "reason": None}
    block = answer_blocks(ctx, n).get(aid)
    atext = ""
    if block:
        for ln in block:
            if ln.startswith("text: "):
                atext = ln[len("text: "):]
    if elem_words is not None and has_shared_run(rs_words(atext), elem_words, 12):
        entry.update({"grade": "copied", "support": None, "bound": None})
        out = "copied"
    elif "--override" in flags:
        reason = need_reason(flags)
        check_text(reason)
        owner_cite(ctx, flags.get("--cite"))
        ref, _k = add_reason(ctx, reason)
        entry.update({"grade": "override", "reason": ref})
        out = "override"
    else:
        entry["grade"] = grade
        out = grade
    obj["grades"] = [g for g in obj["grades"] if not (isinstance(g, dict) and g.get("answer") == aid)] + [entry]
    save_round(ctx, n, obj)
    return {"ok": True, "exit": 0, "round": n, "grade": out}


# ---------------------------------------------------------------- the mark and stop-check
def current_mark_parts(repo, cfg, slug, n):
    docs = []
    for rel in direct_files(repo, "docs/design", ".md"):
        data = read_bytes(os.path.join(repo, rel))
        if data is not None:
            docs.append({"path": rel, "sha256": sha_bytes(data)})
    pb = page_bytes(repo, cfg)
    page = {"path": cfg["page"].replace("\\", "/"), "sha256": sha_bytes(pb)} if pb is not None else None
    irel = index_rel(cfg)
    idata = read_bytes(os.path.join(repo, irel))
    index = {"path": irel, "sha256": sha_bytes(idata) if idata is not None else None}
    rrel = round_rel(slug, n)
    rdata = read_bytes(os.path.join(repo, rrel))
    return {"schema": READY_SCHEMA, "round": n, "docs": docs, "page": page, "index": index,
            "round_file": {"path": rrel, "sha256": sha_bytes(rdata) if rdata is not None else None}}


def mark_is_current(repo, cfg, slug):
    raw = read_bytes(os.path.join(repo, mark_rel(slug)))
    if raw is None:
        return False
    try:
        mark = json.loads(raw.decode("utf-8"))
    except (ValueError, UnicodeDecodeError):
        return False
    if not isinstance(mark, dict) or mark.get("schema") != READY_SCHEMA or not is_int(mark.get("round")):
        return False
    return current_mark_parts(repo, cfg, slug, mark["round"]) == mark


def full_check_clean(repo, cfg, slug):
    """True when the stored result of the last full design_check run holds all five groups, each ok and each
    fingerprint equal to the bytes on disk now: the same answer a full run gives (exit 0). A script of this skill
    cannot start design_check (R-DDS-13), so it reads the run the checker stored."""
    stored = rs_result(repo, slug)
    for g in GROUPS:
        got = stored.get(g)
        if got is None or not got["ok"] or got["fingerprint"] != rs_fingerprint(repo, cfg, g):
            return False
    return True


def do_stop_check(ctx, flags):
    repo, cfg, slug = ctx.repo, ctx.cfg, ctx.slug
    have = rs_rounds(repo, slug)
    if mark_is_current(repo, cfg, slug) and full_check_clean(repo, cfg, slug):
        return {"ok": True, "exit": 0, "stop": "ready"}
    top = have[-1][0]
    items = open_items(repo, cfg, slug, have)
    if top >= cfg["max_rounds"] and items:
        return {"ok": True, "exit": 0, "stop": "cap", "open": items,
                "decisions": owner_decisions(repo, cfg, slug, items)}
    good = [t for t in have if t[2] is not None]
    if len(good) >= 2:
        a, b = good[-2][2], good[-1][2]
        sa, sb = a.get("snapshot"), b.get("snapshot")
        if isinstance(sa, dict) and isinstance(sb, dict) and sa.get("doc_sha") == sb.get("doc_sha") \
                and sa.get("page_sha") == sb.get("page_sha"):
            graded = [g for g in b.get("grades", []) if isinstance(g, dict) and g.get("grade") in ("match", "override")]
            if not graded:
                sys.stderr.write("design_round.py: stalled\n")
                return {"ok": True, "exit": 0, "stop": "stall"}
    if "--owner-stop" in flags:
        return {"ok": True, "exit": 0, "stop": "owner"}
    return {"ok": True, "exit": 0, "stop": "none"}


# ---------------------------------------------------------------- ready
def run_ledger_gate(repo, cfg, slug, n):
    import subprocess
    repo = os.path.abspath(repo)
    inputs = direct_files(repo, "docs/design", ".md")
    if os.path.isfile(os.path.join(repo, cfg["page"])):
        inputs.append(cfg["page"].replace("\\", "/"))
    irel = index_rel(cfg)
    if os.path.isfile(os.path.join(repo, irel)):
        inputs.append(irel)
    inputs.append(round_rel(slug, n))
    py = python3_path()
    driver = os.path.join(repo, cfg["pipeline_scripts"], "gate_phase.py")
    checker = os.path.join(os.path.dirname(os.path.abspath(__file__)), "design_check.py")
    argv = [py, "-I", driver, "--repo", repo, "--slug", slug, "--stage", LEDGER_STAGE]
    for rel in inputs:
        argv += ["--input", rel]
    argv += ["--", py, "-I", checker, "--repo", repo, "--slug", slug]
    try:
        proc = subprocess.run(argv, cwd=repo, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
                              stderr=subprocess.PIPE, shell=False)
    except OSError:
        raise Usage("the gate driver could not start")
    out = proc.stdout.decode("utf-8", "replace").strip()
    if proc.returncode not in (0, 1) or not out or "\n" in out:
        raise Usage("the gate driver gave no single answer line (exit %d)" % proc.returncode)
    try:
        ans = json.loads(out)
    except ValueError:
        raise Usage("the gate driver answer is not JSON")
    if not isinstance(ans, dict) or ans.get("exit") != proc.returncode or ans.get("ok") != (proc.returncode == 0):
        raise Usage("the gate driver answer does not match its exit code")
    return proc.returncode, ans


def finding_dicts(pairs, rel):
    return [{"file": rel, "id": i, "code": c, "detail": "the stored check holds this finding"} for c, i in pairs]


def elements_without_signer(repo, cfg, slug):
    """The element ids with no required signer, read from the design doc and the config as they stand now: a handle
    on the Confirms (draft) line that the config knows, or a stakeholder whose signs holds all or this element."""
    known = set([cfg["owner"]] + [s["handle"] for s in cfg["stakeholders"]])
    out = []
    blocks = rs_element_blocks(rs_text(repo, "docs/design/" + slug + "-design.md"))
    for eid in sorted(blocks):
        confirms = label_value(blocks[eid], "Confirms (draft)")
        handles = [h.strip() for h in confirms.split(",") if h.strip()] if confirms is not None else []
        signers = set(h for h in handles if h in known)
        for st in cfg["stakeholders"]:
            signs = st.get("signs")
            if signs == "all" or (isinstance(signs, list) and eid in signs):
                signers.add(st["handle"])
        if not signers:
            out.append(eid)
    return out


def do_ready(ctx, flags):
    repo, cfg, slug = ctx.repo, ctx.cfg, ctx.slug
    n = int(flags["--round"])
    stored = rs_result(repo, slug)
    findings = []
    reg = stored.get("register")
    if reg is None:
        raise Refuse("register_missing", "the register group has no stored result; run design_check first", "register")
    if not reg["ok"]:
        findings += finding_dicts(reg["findings"], "docs/decisions")
        ids = [p[1] for p in reg["findings"]]
        raise Refuse("register_not_ok", "the register group holds findings: " + ", ".join(ids),
                     ids[0] if ids else "register", findings)
    src = stored.get("sources")
    if src is None or not src["ok"]:
        raise Refuse("sources_not_ok", "the sources group is not ok", "sources")
    snap = rs_snapshot(repo, cfg, slug)
    if not snap["elements"]:
        raise Refuse("no_elements", "the design doc holds no element", "elements")
    unsigned = elements_without_signer(repo, cfg, slug)
    if unsigned:
        raise Refuse("no_required_signer", "no required signer for: " + ", ".join(unsigned), unsigned[0],
                     [{"file": "docs/design/" + slug + "-design.md", "id": i, "code": "no_required_signer",
                       "detail": "no Confirms handle and no stakeholder whose signs holds all or this element"}
                      for i in unsigned])
    opened = [c for c, _e in rs_open_conflicts(repo, slug)]
    if opened:
        raise Refuse("conflict_open", "an open conflict blocks ready: " + ", ".join(opened), opened[0],
                     [{"file": "docs/decisions/" + slug + "-conflicts.md", "id": c, "code": "conflict_open",
                       "detail": "the conflict entry is still open"} for c in opened])
    matches = rs_matches(rs_rounds(repo, slug))
    gaps = [i for i, h in sorted(snap["elements"].items()) if (i, h) not in matches]
    gaps += [i for i, h in sorted(snap["pictures"].items()) if (i, h) not in matches]
    if gaps:
        raise Refuse("ungraded", "no match at the current text for: " + ", ".join(gaps), gaps[0],
                     [{"file": round_rel(slug, n), "id": g, "code": "ungraded",
                       "detail": "no match or override at the hash now on disk"} for g in gaps])
    ans = {"ok": True, "exit": 0, "round": n, "mark": mark_rel(slug)}
    if cfg["ledger"]:
        code, gate = run_ledger_gate(repo, cfg, slug, n)
        if code != 0:
            chk = gate.get("checker") if isinstance(gate.get("checker"), dict) else {}
            fl = chk.get("findings") if isinstance(chk.get("findings"), list) else []
            fl = [f for f in fl if isinstance(f, dict)]
            raise Refuse("gate_failed", "the gate driver failed the design check", fl[0].get("id") if fl else None, fl)
    ctx.writes[mark_rel(slug)] = dump_json(current_mark_parts(repo, cfg, slug, n))
    return ans


# ---------------------------------------------------------------- the page commands
def starter_path():
    return os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), *STARTER_PARTS))


def do_page_init(ctx, flags):
    full = os.path.join(ctx.repo, ctx.cfg["page"])
    if os.path.lexists(full):
        raise Refuse("page_exists", "the page is already there", ctx.cfg["page"])
    src = starter_path()
    data = read_bytes(src)
    if data is None:
        raise Refuse("no_starter", "the starter page is not in this skill", ctx.cfg["page"])
    ctx.writes[ctx.cfg["page"]] = data
    return {"ok": True, "exit": 0, "page": ctx.cfg["page"]}


def split_region(raw):
    """(head incl. begin marker, region, tail from end marker) or None unless the markers form exactly one pair."""
    if raw.count(RS_MARK_BEGIN) != 1 or raw.count(RS_MARK_END) != 1:
        return None
    a = raw.index(RS_MARK_BEGIN) + len(RS_MARK_BEGIN)
    b = raw.index(RS_MARK_END)
    if a > b:
        return None
    return raw[:a], raw[a:b], raw[b:]


def do_page_set(ctx, flags):
    cur = read_bytes(os.path.join(ctx.repo, ctx.cfg["page"]))
    if cur is None:
        raise Refuse("no_page", "the page is not there; run page init first", ctx.cfg["page"])
    new = read_bytes(flags["--from"])
    if new is None or not os.path.isfile(flags["--from"]):
        raise Usage("--from is not a readable file")
    a, b = split_region(cur), split_region(new)
    if b is None:
        raise Refuse("marker_pair", "the new page needs exactly one data marker pair", ctx.cfg["page"])
    if a is None:
        raise Refuse("marker_pair", "the current page needs exactly one data marker pair", ctx.cfg["page"])

    def names(parts):
        found = set(m.group(1) for m in DATA_ATTR_RE.finditer(parts[0] + parts[2]))
        return found - set(x.encode() for x in RS_ATTRS)

    if names(a) != names(b):
        raise Refuse("data_attrs_differ", "the data- attribute names of the new page differ from the current page",
                     ctx.cfg["page"])
    ctx.writes[ctx.cfg["page"]] = b[0] + a[1] + b[2]
    return {"ok": True, "exit": 0, "page": ctx.cfg["page"]}


# ---------------------------------------------------------------- main
HANDLERS = {
    ("start",): do_start,
    ("question", "add"): do_question_add,
    ("answer",): do_answer,
    ("call",): do_call,
    ("grade",): do_grade,
    ("stop-check",): do_stop_check,
    ("ready",): do_ready,
    ("page", "init"): do_page_init,
    ("page", "set"): do_page_set,
}
WRITES_NOTHING = (("stop-check",),)


def main(argv):
    cmd, flags = parse_argv(argv)
    repo = flags["--repo"]
    if not os.path.isdir(repo):
        raise Usage("--repo is not an existing directory")
    try:
        cfg = load_config(repo)
    except Usage as e:
        raise Usage("design-docs.toml: " + one_line(e))
    slug = flags["--slug"]
    if cmd == ("start",):
        gone = cause_refusal(repo, cfg, slug, flags)
        if gone is not None and not gate_open(repo, cfg, slug):
            return 1, gone
        if not gate_open(repo, cfg, slug):
            raise Usage("intake is not finished: pin the sources and run design_check --only sources first")
        gate_people(repo, cfg, slug, True, True)
    elif cmd == ("ready",):
        if not gate_open(repo, cfg, slug):
            raise Usage("intake is not finished: pin the sources and run design_check --only sources first")
        reg = rs_result(repo, slug).get("register")
        if reg is not None and reg["fingerprint"] != rs_fingerprint(repo, cfg, "register"):
            raise Usage("people is not finished: the register changed after its last check; run design_check --only register")
        need_rounds(repo, slug, flags)
    elif cmd != ("page", "set"):
        need_rounds(repo, slug, flags)
    ctx = Ctx(repo, cfg, slug)
    try:
        ans = HANDLERS[cmd](ctx, flags)
    except Refuse as r:
        fl = r.finding
        findings = fl if isinstance(fl, list) else ([fl] if fl else [])
        return 1, {"ok": False, "exit": 1, "code": r.code, "detail": r.detail, "id": r.ident, "findings": findings}
    if ctx.writes:
        commit_writes(repo, ctx.writes)
    return 0, ans


def run():
    try:
        code, ans = main(sys.argv[1:])
    except Usage as e:
        sys.stderr.write("design_round.py: " + one_line(e) + "\n")
        return 2
    except Exception as e:  # never a traceback
        sys.stderr.write("design_round.py: internal fault " + type(e).__name__ + "\n")
        return 2
    sys.stdout.write(json.dumps(ans, sort_keys=True) + "\n")
    return code


if __name__ == "__main__":
    sys.exit(run())
