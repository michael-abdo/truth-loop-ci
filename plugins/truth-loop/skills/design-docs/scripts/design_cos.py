#!/usr/bin/env python3
"""design_cos.py: the register of the design-docs skill (R-DDS-14 .. R-DDS-23).

  design_cos.py --repo R --slug S open
  design_cos.py --repo R --slug S value add --handle H --text T --cite C [--status proposed|confirmed]
  design_cos.py --repo R --slug S concern add --handle H --value VAL-H-NN --cite C --text "What if ..."
  design_cos.py --repo R --slug S concern add --adversarial --cite C --text "What if ..."
  design_cos.py --repo R --slug S concern confirm --id CON-... --cite C
  design_cos.py --repo R --slug S dim require | dim add --object O --property P | dim waive --reason-text T --cite C
  design_cos.py --repo R --slug S dim round --n N --cases C --escapes X (--case-writer-call R:I | --owner-graded)
  design_cos.py --repo R --slug S decision add --area A --title T --intent I --concern ID [--concern ID] [--value ID]
  design_cos.py --repo R --slug S decision confirm --id D-A-NN --cite C
  design_cos.py --repo R --slug S park --concern ID --reason-text T --cite C
  design_cos.py --repo R --slug S ask-draft --handle H
  design_cos.py --repo R --slug S conflict add --kind K --entries A,B --protects "A=..;B=.." --title T
  design_cos.py --repo R --slug S conflict act --id CFL-NN --act A --reason-text T --cite C
  design_cos.py --repo R --slug S conflict agree --id CFL-NN --cite C --cite C

Run as `python3 -I design_cos.py ...`. Stdlib only. No sibling import, no subprocess, no network.
Exit 0 or 1: one JSON line on stdout. Exit 2: empty stdout, one line on stderr.
Every check runs before the first byte is written; the writes then go out together. Reason text goes only
into the ignored reasons file; every committed file holds a reference (hash and location) to it.
The script never writes a layer-4 or layer-5 label, a pass/fail label or a test label or key.
"""
import datetime
import hashlib
import json
import os
import re
import sys

try:
    import tomllib
except ImportError:  # python older than 3.11
    tomllib = None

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
    ("open",): ((), (), (), ()),
    ("value", "add"): (("--handle", "--text"), ("--cite", "--status"), (), ()),
    ("concern", "add"): (("--text",), ("--handle", "--value", "--cite"), (), ("--adversarial",)),
    ("concern", "confirm"): (("--id",), ("--cite",), (), ()),
    ("dim", "require"): ((), (), (), ()),
    ("dim", "add"): (("--object", "--property"), (), (), ()),
    ("dim", "round"): (("--n", "--cases", "--escapes"), ("--case-writer-call",), (), ("--owner-graded",)),
    ("dim", "waive"): ((), ("--reason-text", "--cite"), (), ()),
    ("decision", "add"): (("--area", "--title", "--intent"), (), ("--concern", "--value"), ()),
    ("decision", "confirm"): (("--id",), ("--cite",), (), ()),
    ("park",): ((), ("--concern", "--reason-text", "--cite"), (), ()),
    ("ask-draft",): (("--handle",), (), (), ()),
    ("conflict", "add"): (("--kind", "--entries", "--protects", "--title"), (), (), ()),
    ("conflict", "act"): (("--id", "--act"), ("--reason-text", "--cite"), (), ()),
    ("conflict", "agree"): (("--id",), (), ("--cite",), ()),
    ("conflict", "reader-result"): (("--call",), (), ("--pair",), ()),
}
CLOSED = {
    ("value", "add", "--status"): ("proposed", "confirmed"),
    ("conflict", "add", "--kind"): ("value", "concern", "intent", "source"),
    ("conflict", "act", "--act"): ("value-wins", "new-intent", "park", "send"),
}
INT_FLAGS = ("--n", "--cases", "--escapes")
TEXT_FLAGS = ("--text", "--title", "--intent", "--object", "--property", "--reason-text", "--protects")


class Usage(Exception):
    """A usage refusal, a missing or unreadable input, or a bad config: exit 2."""


class Refuse(Exception):
    """A rule refused the act: exit 1."""

    def __init__(self, code, detail, ident=None, finding=None):
        Exception.__init__(self, code)
        self.code = code
        self.detail = detail
        self.ident = ident
        self.finding = finding


def one_line(text):
    text = " ".join(str(text).split())
    return text[:200]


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
    if cmd == ("conflict", "reader-result") and "--pair" not in flags:
        raise Usage("conflict reader-result needs --pair")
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


# ---------------------------------------------------------------- the people file and the cos index
def index_line(rec):
    return json.dumps(rec, sort_keys=True)


def write_index(ctx, raws, objs):
    out = "".join(r + "\n" for r in raws)
    ctx.put("cos", out)


def do_open(ctx, flags):
    ppl = ctx.full("people")
    if os.path.lexists(ppl) and not os.path.isfile(ppl):
        raise Usage("the people file is not a regular file")
    if not os.path.isfile(ppl):
        ctx.put("people", "# People register for " + ctx.slug + "\n\n")
    if not os.path.isfile(ctx.full("cos")):
        ctx.put("cos", "")
    return {"ok": True, "exit": 0}


def handle_known(ctx, h):
    return h == ctx.cfg["owner"] or h in [s["handle"] for s in ctx.cfg["stakeholders"]]


def add_entry(ctx, ident, handle, layer, status, cite, text, value=None, person=None):
    raws, objs = ctx.index()
    block = ["### " + ident, "person: " + (handle if person is None else person), "layer: " + layer,
             "status: " + status]
    if value is not None:
        block.append("value: " + value)
    block += ["cite: " + cite, "text: " + text]
    ptext = append_block(ctx.text("people"), "# People register for " + ctx.slug, block)
    ctx.put("people", ptext)
    rec = {"id": ident, "handle": "adv" if ident.startswith("CON-ADV-") else handle, "layer": layer,
           "status": status, "cite": cite, "block_sha256": block_hash(block)}
    raws.append(index_line(rec))
    write_index(ctx, raws, objs)


def do_value_add(ctx, flags):
    h = flags["--handle"]
    text = flags["--text"]
    status = flags.get("--status", "proposed")
    cite = flags.get("--cite")
    check_text(text)
    if not ctx.opened():
        raise Refuse("not_open", "the register is not open")
    if not handle_known(ctx, h):
        raise Refuse("unknown_handle", "the handle is not in the config")
    if text == "":
        raise Refuse("text_empty", "the text is empty")
    raws, objs = ctx.index()
    owner = ctx.cfg["owner"]
    if h != owner and not any(o.get("handle") == owner for o in objs):
        raise Refuse("owner_first", "the owner's own value comes first")
    if h == owner and status == "confirmed":
        owner_cite(ctx, cite)
    else:
        line = resolve_cite(ctx, cite)
        if h != owner:
            if line.get("kind") == "session":
                raise Refuse("session_cite", "a stakeholder value cannot cite a session")
            if status == "confirmed" and line.get("kind") != "transcript":
                raise Refuse("transcript_cite", "a confirmed stakeholder value needs a transcript cite")
    n = next_number([o["id"] for o in objs], r"VAL-" + re.escape(h) + r"-(\d+)")
    ident = "VAL-%s-%02d" % (h, n)
    add_entry(ctx, ident, h, "L1", status, cite, text)
    return {"ok": True, "exit": 0, "id": ident}


def do_concern_add(ctx, flags):
    adv = "--adversarial" in flags
    text = flags["--text"]
    cite = flags.get("--cite")
    check_text(text)
    if not ctx.opened():
        raise Refuse("not_open", "the register is not open")
    if adv:
        if "--handle" in flags or "--value" in flags:
            raise Refuse("adversarial_extra", "an adversarial concern takes no handle and no value")
    else:
        if "--handle" not in flags:
            raise Usage("concern add needs --handle")
    if not text.startswith("What if ") or text[len("What if "):].strip() == "":
        raise Refuse("bad_text", "a concern reads What if ... with words after it")
    raws, objs = ctx.index()
    h = None
    if not adv:
        h = flags["--handle"]
        if not handle_known(ctx, h):
            raise Refuse("unknown_handle", "the handle is not in the config")
        val = flags.get("--value")
        if val is None or val == "":
            raise Refuse("value_missing", "a concern names the value it threatens")
        vline = None
        for o in objs:
            if o["id"] == val:
                vline = o
        if vline is None or vline.get("layer") != "L1" or not val.startswith("VAL-"):
            raise Refuse("value_unknown", "the value is not in the register")
        if vline.get("handle") != h:
            raise Refuse("value_other_handle", "the value belongs to another handle")
    resolve_cite(ctx, cite)
    if adv:
        n = next_number([o["id"] for o in objs], r"CON-ADV-(\d+)")
        ident = "CON-ADV-%02d" % n
        add_entry(ctx, ident, "adv", "L2", "proposed", cite, text, value="", person="")
    else:
        n = next_number([o["id"] for o in objs], r"CON-" + re.escape(h) + r"-(\d+)")
        ident = "CON-%s-%02d" % (h, n)
        add_entry(ctx, ident, h, "L2", "proposed", cite, text, value=flags["--value"])
    return {"ok": True, "exit": 0, "id": ident}


def entry_block(ctx, ident):
    text = ctx.text("people")
    got = find_block(text, ident)
    if got is None:
        raise Refuse("block_missing", "the people file holds no block for " + ident, ident)
    return text, got[0], got[1]


def do_concern_confirm(ctx, flags):
    ident = flags["--id"]
    if not ctx.opened():
        raise Refuse("not_open", "the register is not open")
    if not re.fullmatch(r"CON-ADV-\d+", ident):
        raise Refuse("not_adversarial", "concern confirm takes an adversarial concern id only", ident)
    raws, objs = ctx.index()
    pos = None
    for i, o in enumerate(objs):
        if o["id"] == ident and o.get("layer") == "L2":
            pos = i
    if pos is None:
        raise Refuse("unknown_concern", "no such concern in the register", ident)
    if objs[pos].get("status") == "confirmed":
        raise Refuse("already_confirmed", "the concern is already confirmed", ident)
    cite = flags.get("--cite")
    owner_cite(ctx, cite)
    text, a, b = entry_block(ctx, ident)
    lines = text.split("\n")
    blk = lines[a:b]
    new = []
    for ln in blk:
        new.append("status: confirmed" if ln.startswith("status:") else ln)
    body = trim_block(new)
    body.append("act: " + cite)
    tail = new[len(trim_block(new)):]
    ctx.put("people", set_block(text, a, b, body + tail))
    objs[pos]["status"] = "confirmed"
    objs[pos]["block_sha256"] = block_hash(body)
    raws[pos] = index_line(objs[pos])
    write_index(ctx, raws, objs)
    return {"ok": True, "exit": 0, "id": ident}


def do_park(ctx, flags):
    ident = flags.get("--concern")
    if not ctx.opened():
        raise Refuse("not_open", "the register is not open")
    if ident is None or ident == "":
        raise Refuse("concern_missing", "a concern is required")
    check_text(flags.get("--reason-text"))
    raws, objs = ctx.index()
    pos = None
    for i, o in enumerate(objs):
        if o["id"] == ident and o.get("layer") == "L2":
            pos = i
    if pos is None:
        raise Refuse("unknown_concern", "no such concern in the register", ident)
    if "park" in objs[pos]:
        raise Refuse("already_parked", "the concern is already parked", ident)
    reason = need_reason(flags)
    owner_cite(ctx, flags.get("--cite"))
    ref, _n = add_reason(ctx, reason)
    objs[pos]["park"] = ref
    raws[pos] = index_line(objs[pos])
    write_index(ctx, raws, objs)
    return {"ok": True, "exit": 0, "id": ident}


# ---------------------------------------------------------------- dimensions
def dim_lines(ctx):
    return parse_jsonl(ctx.text("dims"), "dimensions file")


def append_dim(ctx, rec):
    text = ctx.text("dims")
    if text and not text.endswith("\n"):
        text += "\n"
    ctx.put("dims", text + json.dumps(rec, sort_keys=True) + "\n")


def next_dim_id(lines, prefix):
    return "%s-%02d" % (prefix, next_number([str(o.get("id", "")) for o in lines], prefix + r"-(\d+)"))


def do_dim_require(ctx, flags):
    lines = dim_lines(ctx)
    ident = next_dim_id(lines, "REQ")
    append_dim(ctx, {"id": ident, "require": True})
    return {"ok": True, "exit": 0, "id": ident}


def do_dim_add(ctx, flags):
    obj, prop = flags["--object"], flags["--property"]
    check_text(obj, prop)
    if obj.strip() == "" or prop.strip() == "":
        raise Refuse("dim_empty", "a dimension needs an object and a property")
    lines = dim_lines(ctx)
    ident = next_dim_id(lines, "DIM")
    append_dim(ctx, {"id": ident, "object": obj, "property": prop})
    return {"ok": True, "exit": 0, "id": ident}


def do_dim_waive(ctx, flags):
    check_text(flags.get("--reason-text"))
    reason = need_reason(flags)
    owner_cite(ctx, flags.get("--cite"))
    lines = dim_lines(ctx)
    ident = next_dim_id(lines, "WAIVE")
    ref, _n = add_reason(ctx, reason)
    append_dim(ctx, {"id": ident, "waived": "waived: " + ref})
    return {"ok": True, "exit": 0, "id": ident}


def do_dim_round(ctx, flags):
    n, cases, esc = int(flags["--n"]), int(flags["--cases"]), int(flags["--escapes"])
    call, graded = flags.get("--case-writer-call"), "--owner-graded" in flags
    if (call is None) == (not graded):
        raise Refuse("grader_choice", "give a case-writer call or --owner-graded, not both and not neither")
    if cases < 20 and esc == 0:
        raise Refuse("round_too_small", "a round of fewer than 20 cases needs at least one escape")
    if call is not None:
        m = CALL_RE.fullmatch(call)
        if not m:
            raise Refuse("bad_call", "a call reads R:I")
        r, i = int(m.group(1)), int(m.group(2))
        rel = "docs/design/rounds/%s-r%02d.json" % (ctx.slug, r)
        raw = read_bytes(os.path.join(ctx.repo, rel))
        if raw is None:
            raise Refuse("call_unknown", "the call names no round file")
        try:
            obj = json.loads(raw.decode("utf-8"))
        except (ValueError, UnicodeDecodeError):
            raise Refuse("call_unknown", "the round file is unreadable")
        calls = obj.get("calls") if isinstance(obj, dict) else None
        if not isinstance(calls, list) or i < 1 or i > len(calls) or not isinstance(calls[i - 1], dict):
            raise Refuse("call_unknown", "the call is not in the round file")
        entry = calls[i - 1]
        if entry.get("role") != "case-writer":
            raise Refuse("call_role", "the call is not a case-writer call")
        model = entry.get("model")
        if not isinstance(model, str) or model == obj.get("drafter_model"):
            raise Refuse("call_model", "the case writer is the drafter's model")
        if model not in ctx.cfg["private_models"]:
            raise Refuse("call_model", "the case writer's model is not in private_models")
        call_s = "%d:%d" % (r, i)
    else:
        call_s = "owner-graded"
    lines = dim_lines(ctx)
    dims = sum(1 for o in lines if str(o.get("id", "")).startswith("DIM-"))
    _raws, objs = ctx.index() if ctx.opened() else ([], [])
    adv = sum(1 for o in objs if o["id"].startswith("CON-ADV-"))
    ident = next_dim_id(lines, "RND")
    append_dim(ctx, {"id": ident, "round": n, "cases": cases, "escapes": esc, "call": call_s,
                     "dims": dims, "adv": adv})
    return {"ok": True, "exit": 0, "id": ident}


# ---------------------------------------------------------------- decisions
def decision_blocks(text):
    """[(id, start, end)] of the D- blocks."""
    lines = text.split("\n")
    out = []
    for i, ln in enumerate(lines):
        m = re.match(r"^### (D-[A-Z0-9]+-\d{2,})(\s|$)", ln)
        if m:
            end = len(lines)
            for j in range(i + 1, len(lines)):
                if re.match(r"^#{1,3}\s", lines[j]):
                    end = j
                    break
            out.append((m.group(1), i, end))
    return out


def do_decision_add(ctx, flags):
    area, title, intent = flags["--area"], flags["--title"], flags["--intent"]
    concerns, values = flags.get("--concern", []), flags.get("--value", [])
    check_text(title, intent)
    if not AREA_RE.fullmatch(area):
        raise Refuse("bad_area", "an area is capital letters and digits")
    if not concerns:
        raise Refuse("concern_missing", "a decision names at least one concern")
    if title.strip() == "" or intent.strip() == "":
        raise Refuse("text_empty", "the title and the intent need words")
    _raws, objs = ctx.index()
    have = {o["id"]: o for o in objs}
    for c in concerns:
        if c not in have or have[c].get("layer") != "L2":
            raise Refuse("unknown_concern", "a named concern is not in the register")
    for v in values:
        if v not in have or have[v].get("layer") != "L1":
            raise Refuse("unknown_value", "a named value is not in the register")
    text = ctx.text("decisions")
    ids = [b[0] for b in decision_blocks(text)]
    n = next_number(ids, r"D-" + re.escape(area) + r"-(\d+)")
    ident = "D-%s-%02d" % (area, n)
    block = ["### %s · %s" % (ident, title), "Intent: " + intent, "Concerns: " + ", ".join(concerns),
             "Values: " + ", ".join(values), "Open"]
    ctx.put("decisions", append_block(text, "# Decisions for " + ctx.slug, block))
    return {"ok": True, "exit": 0, "id": ident}


def do_decision_confirm(ctx, flags):
    ident = flags["--id"]
    if not DEC_RE.fullmatch(ident):
        raise Refuse("bad_id", "a decision id reads D-AREA-NN", ident)
    text = ctx.text("decisions")
    got = None
    for b in decision_blocks(text):
        if b[0] == ident:
            got = b
    if got is None:
        raise Refuse("unknown_decision", "no such decision", ident)
    lines = text.split("\n")
    blk = lines[got[1]:got[2]]
    if "Open" not in blk:
        raise Refuse("not_open", "the decision is not open", ident)
    cite = flags.get("--cite")
    owner_cite(ctx, cite)
    today = datetime.datetime.now().astimezone().date().isoformat()
    new = []
    for ln in blk:
        if ln == "Open":
            new.append("Confirmed by owner: " + today)
            new.append("Act: " + cite)
        else:
            new.append(ln)
    ctx.put("decisions", set_block(text, got[1], got[2], new))
    return {"ok": True, "exit": 0, "id": ident}


# ---------------------------------------------------------------- conflicts
def conflict_blocks(text):
    lines = text.split("\n")
    out = []
    for i, ln in enumerate(lines):
        m = re.match(r"^### (CFL-\d{2,})(\s|$)", ln)
        if m:
            end = len(lines)
            for j in range(i + 1, len(lines)):
                if re.match(r"^#{1,3}\s", lines[j]):
                    end = j
                    break
            out.append((m.group(1), i, end))
    return out


def entry_exists(ctx, kind, ident, objs):
    if kind == "value":
        return any(o["id"] == ident and o.get("layer") == "L1" for o in objs)
    if kind == "concern":
        return any(o["id"] == ident and o.get("layer") == "L2" for o in objs)
    if kind == "intent":
        return any(b[0] == ident for b in decision_blocks(ctx.text("decisions")))
    return ident in ctx.src


def do_conflict_add(ctx, flags):
    kind, title = flags["--kind"], flags["--title"]
    entries = flags["--entries"].split(",")
    protects = flags["--protects"]
    check_text(title, protects)
    if len(entries) < 2 or len(set(entries)) != len(entries) or any(e == "" for e in entries):
        raise Refuse("bad_entries", "a conflict names two or more distinct entries")
    _raws, objs = ctx.index() if ctx.opened() else ([], [])
    for e in entries:
        if not entry_exists(ctx, kind, e, objs):
            raise Refuse("unknown_entry", "a named entry does not exist as this kind")
    prot = {}
    for part in protects.split(";"):
        if "=" not in part:
            raise Refuse("bad_protects", "protects reads ID=text;ID=text")
        k, v = part.split("=", 1)
        k = k.strip()
        if k in prot or k not in entries or v.strip() == "":
            raise Refuse("bad_protects", "protects names each entry once, with words")
        prot[k] = v.strip()
    if set(prot) != set(entries):
        raise Refuse("bad_protects", "protects must cover every entry")
    if title.strip() == "":
        raise Refuse("text_empty", "the title needs words")
    handles = {o["id"]: o.get("handle", "") for o in objs}
    text = ctx.text("conflicts")
    n = next_number(re.findall(r"^### (CFL-\d+)", text, re.M), r"CFL-(\d+)")
    ident = "CFL-%02d" % n
    block = ["### %s · %s" % (ident, title), "kind: " + kind, "entries: " + ", ".join(entries)]
    for e in entries:
        who = handles.get(e) or "-"
        block.append("%s (%s) protects: %s" % (e, who, prot[e]))
    block.append("status: open")
    ctx.put("conflicts", append_block(text, "# Conflicts for " + ctx.slug, block))
    return {"ok": True, "exit": 0, "id": ident}


def conflict_target(ctx, ident):
    if not CFL_RE.fullmatch(ident):
        raise Refuse("bad_id", "a conflict id reads CFL-NN", ident)
    text = ctx.text("conflicts")
    for b in conflict_blocks(text):
        if b[0] == ident:
            return text, b
    raise Refuse("unknown_conflict", "no such conflict", ident)


def do_conflict_act(ctx, flags):
    ident, act = flags["--id"], flags["--act"]
    check_text(flags.get("--reason-text"))
    text, b = conflict_target(ctx, ident)
    lines = text.split("\n")
    blk = lines[b[1]:b[2]]
    status = label_value(blk, "status")
    if status not in ("open", "for-review"):
        raise Refuse("bad_status", "the conflict is not open or for review", ident)
    reason = need_reason(flags)
    cite = flags.get("--cite")
    owner_cite(ctx, cite)
    ref, _n = add_reason(ctx, reason)
    new_status = "for-review" if act == "send" else "owner-decided"
    new = []
    for ln in blk:
        if ln.startswith("status:"):
            new += ["status: " + new_status, "act: " + act, "reason: " + ref, "cite: " + cite]
        else:
            new.append(ln)
    ctx.put("conflicts", set_block(text, b[1], b[2], new))
    return {"ok": True, "exit": 0, "id": ident}


PERSON_LINE_RE = re.compile(r"^(\S+) \(([^)]*)\) protects:")


def named_people(ctx, blk):
    """The distinct stakeholder handles a conflict block names on its `ID (handle) protects:` lines. The owner
    agrees through the owner's own session act, so the owner is not counted; `-` and `adv` name nobody."""
    out = []
    for ln in blk:
        m = PERSON_LINE_RE.match(ln)
        if m:
            h = m.group(2)
            if h not in ("", "-", "adv") and h != ctx.cfg["owner"] and h not in out:
                out.append(h)
    return out


def transcript_people(ctx, sid, objs):
    """The handles a transcript source belongs to: a register entry of that handle cites it, or the file name in
    its locator is that handle (`notes:ann.txt`)."""
    out = set()
    for o in objs:
        m = CITE_ARG_RE.match(o.get("cite", "")) if isinstance(o.get("cite"), str) else None
        h = o.get("handle")
        if m and m.group(1) == sid and isinstance(h, str) and h not in ("", "adv"):
            out.add(h)
    loc = ctx.src.get(sid, {}).get("locator")
    if isinstance(loc, str) and ":" in loc:
        out.add(os.path.basename(loc.split(":", 1)[1]).split(".")[0])
    return out


def people_matched(people, ties):
    """True when every person can take a different source that is tied to them (a matching, by augmenting paths)."""
    owner_of = {}

    def take(p, seen):
        for s, who in ties.items():
            if p in who and s not in seen:
                seen.add(s)
                if s not in owner_of or take(owner_of[s], seen):
                    owner_of[s] = p
                    return True
        return False

    return all(take(p, set()) for p in people)


def do_conflict_agree(ctx, flags):
    ident = flags["--id"]
    cites = flags.get("--cite", [])
    text, b = conflict_target(ctx, ident)
    lines = text.split("\n")
    blk = lines[b[1]:b[2]]
    if label_value(blk, "status") != "for-review":
        raise Refuse("bad_status", "the conflict is not for review", ident)
    sids = []
    for c in cites:
        line = transcript_cite(ctx, c)
        if line["id"] not in sids:
            sids.append(line["id"])
    people = named_people(ctx, blk)
    if len(sids) < max(2, len(people)):
        raise Refuse("cites_missing", "agreement needs one transcript source for each named person, and two at least",
                     ident)
    _raws, objs = ctx.index() if ctx.opened() else ([], [])
    ties = {s: transcript_people(ctx, s, objs) for s in sids}
    if not people_matched(people, ties):
        raise Refuse("cites_person", "each named person needs a transcript of their own among the cites", ident)
    new = []
    for ln in blk:
        if ln.startswith("status:"):
            new += ["status: stakeholders-agreed", "agreed: " + ", ".join(cites)]
        else:
            new.append(ln)
    ctx.put("conflicts", set_block(text, b[1], b[2], new))
    return {"ok": True, "exit": 0, "id": ident}


def do_conflict_reader_result(ctx, flags):
    """Record the pairs a conflict-reader call listed (R-DDS-24). The call must stand in its round file with role
    conflict-reader and a model other than the drafter's; each pair names two distinct entries of this register."""
    call = flags["--call"]
    m = CALL_RE.fullmatch(call)
    if not m:
        raise Refuse("bad_call", "a call reads R:I")
    r, i = int(m.group(1)), int(m.group(2))
    rel = "docs/design/rounds/%s-r%02d.json" % (ctx.slug, r)
    raw = read_bytes(os.path.join(ctx.repo, rel))
    if raw is None:
        raise Refuse("call_unknown", "the call names no round file")
    try:
        obj = json.loads(raw.decode("utf-8"))
    except (ValueError, UnicodeDecodeError):
        raise Refuse("call_unknown", "the round file is unreadable")
    calls = obj.get("calls") if isinstance(obj, dict) else None
    if not isinstance(calls, list) or i < 1 or i > len(calls) or not isinstance(calls[i - 1], dict):
        raise Refuse("call_unknown", "the call is not in the round file")
    entry = calls[i - 1]
    if entry.get("role") != "conflict-reader":
        raise Refuse("call_role", "the call is not a conflict-reader call")
    model = entry.get("model")
    if not isinstance(model, str) or model == obj.get("drafter_model"):
        raise Refuse("call_model", "the conflict reader is the drafter's model")
    if not ctx.opened():
        raise Refuse("not_open", "the register is not open")
    _raws, objs = ctx.index()
    known = set(o["id"] for o in objs)
    known.update(b[0] for b in decision_blocks(ctx.text("decisions")))
    known.update(ctx.src)
    pairs = []
    for p in flags["--pair"]:
        ids = p.split(",")
        if len(ids) != 2 or ids[0] == "" or ids[1] == "" or ids[0] == ids[1]:
            raise Refuse("bad_pair", "a pair reads ID,ID with two different ids")
        for e in ids:
            if e not in known:
                raise Refuse("unknown_entry", "a listed id is not an entry of this register", e)
        if p not in pairs:
            pairs.append(p)
    ident = "RDR-%02d-%02d" % (r, i)
    block = ["### " + ident, "call: %d:%d" % (r, i)] + ["pair: " + p for p in pairs]
    text = ctx.text("conflicts")
    got = find_block(text, ident)
    if got is None:
        ctx.put("conflicts", append_block(text, "# Conflicts for " + ctx.slug, block))
    else:
        ctx.put("conflicts", set_block(text, got[0], got[1], block + [""]))
    return {"ok": True, "exit": 0, "id": ident}


# ---------------------------------------------------------------- ask-draft
ASK_LINES = (
    "# Questions to ask",
    "",
    "1. What do you care about most in this work?",
    "2. What would you hate to see go wrong?",
    "3. What would make you trust the result?",
    "4. Who else should we hear from?",
    "",
)


def do_ask_draft(ctx, flags):
    h = flags["--handle"]
    if not handle_known(ctx, h):
        raise Refuse("unknown_handle", "the handle is not in the config")
    rel = ".truth/design-cos/%s-ask-%s.md" % (ctx.slug, h)
    ctx.writes[rel] = "\n".join(ASK_LINES).encode("utf-8")
    return {"ok": True, "exit": 0, "id": "ask-" + h, "path": rel}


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


# ---------------------------------------------------------------- main
HANDLERS = {
    ("open",): do_open,
    ("value", "add"): do_value_add,
    ("concern", "add"): do_concern_add,
    ("concern", "confirm"): do_concern_confirm,
    ("dim", "require"): do_dim_require,
    ("dim", "add"): do_dim_add,
    ("dim", "round"): do_dim_round,
    ("dim", "waive"): do_dim_waive,
    ("decision", "add"): do_decision_add,
    ("decision", "confirm"): do_decision_confirm,
    ("park",): do_park,
    ("ask-draft",): do_ask_draft,
    ("conflict", "add"): do_conflict_add,
    ("conflict", "act"): do_conflict_act,
    ("conflict", "agree"): do_conflict_agree,
    ("conflict", "reader-result"): do_conflict_reader_result,
}


def label_scan(writes):
    """No written line may read as a layer-4, layer-5, pass/fail or test label."""
    pat = re.compile(r"^\s*(?:(?:[-*+]|#{1,6})\s+)?(?:\*\*|__)?(?:Pass/fail|Failure|L4|L5|Test)(?:\*\*|__)?\s*:", re.I)
    for rel, data in writes.items():
        if rel.endswith(".json") or rel.endswith(".jsonl"):
            continue
        for ln in data.decode("utf-8", "replace").split("\n"):
            if pat.match(ln):
                raise Refuse("label_line", "a written line would read as a layer or test label")


def missing_cite_refusal(repo, cfg, slug, cmd, flags):
    """A conflict act or agree whose cite names an indexed source with no captured file is a refusal (exit 1,
    source_not_here), even though the deleted file also closed the step gate (R-DDS-23). None otherwise.
    This beats the step gate only for a repo that had a finished intake: a stored result with an ok sources group
    must exist (a fresh clone, or a result that never held an ok sources group, stays at the exit-2 intake message),
    and the cited file's absence is what the refusal reports."""
    if cmd not in (("conflict", "act"), ("conflict", "agree")):
        return None
    if stored_sources_fingerprint(repo, slug) is None:
        return None
    cites = flags.get("--cite")
    cites = [cites] if isinstance(cites, str) else list(cites or [])
    ctx = Ctx(repo, cfg, slug)
    for c in cites:
        try:
            resolve_cite(ctx, c)
        except Refuse as r:
            if r.code == "source_not_here":
                ident = r.ident or flags.get("--id")
                return {"ok": False, "exit": 1, "code": r.code, "detail": r.detail, "id": ident,
                        "findings": [r.finding] if r.finding else []}
    return None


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
    if not gate_open(repo, cfg, slug):
        gone = missing_cite_refusal(repo, cfg, slug, cmd, flags)
        if gone is not None:
            return 1, gone
        raise Usage("intake is not finished: pin the sources and run design_check --only sources first")
    ctx = Ctx(repo, cfg, slug)
    if not ctx.src:
        raise Usage("intake is not finished: the source index is empty")
    target = flags.get("--id") or flags.get("--concern")
    try:
        ans = HANDLERS[cmd](ctx, flags)
        label_scan(ctx.writes)
    except Refuse as r:
        findings = [r.finding] if r.finding else []
        ident = r.ident or (target if isinstance(target, str) else None)
        return 1, {"ok": False, "exit": 1, "code": r.code, "detail": r.detail, "id": ident, "findings": findings}
    if ctx.writes:
        commit_writes(repo, ctx.writes)
    return 0, ans


def run():
    try:
        code, ans = main(sys.argv[1:])
    except Usage as e:
        sys.stderr.write("design_cos.py: " + one_line(e) + "\n")
        return 2
    except Exception as e:  # never a traceback
        sys.stderr.write("design_cos.py: internal fault " + type(e).__name__ + "\n")
        return 2
    sys.stdout.write(json.dumps(ans, sort_keys=True) + "\n")
    return code


if __name__ == "__main__":
    sys.exit(run())
