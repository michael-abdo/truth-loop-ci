#!/usr/bin/env python3
"""design_review.py: the stakeholder review of the design-docs skill (R-DDS-32 .. R-DDS-35).

  design_review.py --repo R --slug S release

Run as `python3 -I design_review.py ...`. Stdlib only. No sibling import. The only child processes are the
dashboard lint (when the pipeline folder holds dashboard.py) and, with a ledger, one ledger.py link call per element.
Nothing here opens a connection or sends a message: release writes files and stops.
Exit 0 or 1: one JSON line on stdout. Exit 2: empty stdout, one line on stderr.

Release runs every check and every ledger link before the first byte is written; the packet, the stakeholder files
and the draft note then go out together. The packet holds ids, hashes, paths and counts, never private text.
"""
import fnmatch
import hashlib
import json
import os
import re
import shutil
import subprocess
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
    ("release",): ((), (), (), ()),
}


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
    """Strict parse: exact flag names, one value each, bare words only as the sub-command word."""
    for t in argv:
        if t in ("-h", "--help"):
            raise Usage("no help text; see the skill")
    known = {"--repo", "--slug"}
    for spec in SPECS.values():
        for group in spec:
            known.update(group)
    flags, pos = {}, []
    i = 0
    while i < len(argv):
        t = argv[i]
        if t.startswith("-") and t != "-":
            if t not in known:
                raise Usage("unknown flag " + one_line(t))
            if i + 1 >= len(argv):
                raise Usage("flag needs a value: " + t)
            if t in flags:
                raise Usage("flag given twice: " + t)
            flags[t] = argv[i + 1]
            i += 2
        else:
            pos.append(t)
            i += 1
    if "--repo" not in flags:
        raise Usage("--repo is required")
    if "--slug" not in flags:
        raise Usage("--slug is required")
    if not SLUG_RE.fullmatch(flags["--slug"]):
        raise Usage("--slug is not a valid slug")
    if not pos:
        raise Usage("missing sub-command")
    cmd = tuple(pos)
    if cmd not in SPECS:
        raise Usage("unknown sub-command or bare argument " + one_line(" ".join(pos)))
    req, opt, rep, boo = SPECS[cmd]
    allowed = {"--repo", "--slug"} | set(req) | set(opt) | set(rep) | set(boo)
    for f in flags:
        if f not in allowed:
            raise Usage("flag " + f + " does not belong to " + " ".join(cmd))
    for f in req:
        if f not in flags:
            raise Usage(" ".join(cmd) + " needs " + f)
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



def label_value(lines, name):
    for ln in lines:
        if ln.startswith(name + ":"):
            return ln.split(":", 1)[1].strip()
    return None


def check_text(*values):
    for v in values:
        if v is not None and CONTROL_RE.search(v):
            raise Refuse("control_char", "a text value holds a line break or a control character")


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


# ---------------------------------------------------------------- the round files and the context
ROUNDS_REL = "docs/design/rounds"
REVIEW_REL = "docs/design/review"
STAKE_REL = ".truth/design-review"
LEDGER_STAGE = "design-ready"
READY_SCHEMA = "truth-design-ready/1"
PACKET_SCHEMA = "truth-design-packet/1"
QUESTION = "if this held, would your concern be answered?"
ANSWER_LINE = "yes / no / question"
PERSON_LINE_RE = re.compile(r"^(\S+) \(([^)]*)\) protects: ?(.*)$")
PACKET_FILE_RE = re.compile(r"(.+)-p(\d{2,})\.json")


def round_rel(slug, n):
    return "%s/%s-r%02d.json" % (ROUNDS_REL, slug, n)


def mark_rel(slug):
    return "%s/%s-ready.json" % (ROUNDS_REL, slug)


def result_rel(slug):
    return ".truth/design-checks/%s.json" % slug


def dump_json(obj):
    return (json.dumps(obj, sort_keys=True, indent=1) + "\n").encode("utf-8")


class Ctx:
    def __init__(self, repo, cfg, slug):
        self.repo, self.cfg, self.slug = repo, cfg, slug
        self.writes = {}


def make_finding(rel, ident, code, detail):
    return {"file": rel, "id": ident, "code": code, "detail": detail}


# ---------------------------------------------------------------- the lint
def python3_path():
    exe = sys.executable
    if exe and PY3_RE.match(os.path.basename(exe)):
        return exe
    found = shutil.which("python3")
    if not found:
        raise Usage("no python3 on the path to run the checker")
    return found


def run_lint(repo, cfg):
    """The lint object {exit, faults}, or None when the pipeline folder holds no dashboard.py."""
    root = os.path.abspath(repo)
    script = os.path.join(root, cfg["pipeline_scripts"], "dashboard.py")
    if not os.path.isfile(script):
        return None
    argv = [python3_path(), "-I", script, "--repo", root, "--page", cfg["page"].replace("\\", "/"), "--lint"]
    try:
        proc = subprocess.run(argv, cwd=root, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
                              stderr=subprocess.PIPE, shell=False)
    except OSError as e:
        raise Refuse("lint_not_started", "the dashboard lint did not start: "
                     + one_line(type(e).__name__ + " " + (e.strerror or "")), "lint")
    err = [x for x in proc.stderr.decode("utf-8", "replace").split("\n") if x.strip()]
    faults = None
    try:
        o = json.loads(proc.stdout.decode("utf-8", "replace").strip().split("\n")[-1])
        if isinstance(o, dict) and is_int(o.get("faults")):
            faults = o["faults"]
    except (ValueError, IndexError):
        faults = None
    if faults is None:
        faults = len(err)
    return {"exit": proc.returncode, "faults": faults}


# ---------------------------------------------------------------- the mark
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


def read_mark(repo, slug):
    """The stored ready mark as an object, or None when it does not parse to a mark. A mark that is absent or whose
    bytes cannot be read is a usage refusal."""
    full = os.path.join(repo, mark_rel(slug))
    if not os.path.lexists(full):
        raise Usage("no ready mark: finish the round and run design_round.py ready first")
    raw = read_bytes(full) if os.path.isfile(full) else None
    if raw is None:
        raise Usage("the ready mark is unreadable")
    try:
        mark = json.loads(raw.decode("utf-8"))
    except (ValueError, UnicodeDecodeError):
        return None
    if not isinstance(mark, dict) or mark.get("schema") != READY_SCHEMA or not is_int(mark.get("round")):
        return None
    return mark


# ---------------------------------------------------------------- the stored result
def stored_privacy_counts(repo, slug):
    """{scanned, skipped} of the stored privacy group when both are whole numbers, else {}."""
    raw = rs_read(os.path.join(repo, result_rel(slug)))
    try:
        obj = json.loads(raw.decode("utf-8")) if raw is not None else None
        g = obj["groups"]["privacy"]
        if is_int(g["scanned"]) and is_int(g["skipped"]) and g["scanned"] >= 0 and g["skipped"] >= 0:
            return {"scanned": g["scanned"], "skipped": g["skipped"]}
    except (ValueError, UnicodeDecodeError, KeyError, TypeError):
        pass
    return {}


def group_findings(repo, cfg, slug):
    stored = rs_result(repo, slug)
    rel = result_rel(slug)
    out = []
    for g in GROUPS:
        got = stored.get(g)
        if got is None:
            out.append(make_finding(rel, g, "group_missing", "the stored check holds no " + g + " group; run design_check"))
            continue
        if not got["ok"]:
            out.append(make_finding(rel, g, "group_not_ok", "the " + g + " group holds findings"))
        if got["fingerprint"] != rs_fingerprint(repo, cfg, g):
            out.append(make_finding(rel, g, "group_stale", "the " + g + " group read bytes that changed since its check"))
        elif g == "privacy" and got["ok"] and not stored_privacy_counts(repo, slug):
            out.append(make_finding(rel, g, "group_stale", "the privacy group holds no scan counts; run design_check"))
    return out


def gate_row_findings(repo, slug):
    """A finding when the latest design-ready row of the ledger failed. A ledger with no such row adds none."""
    rel = ".truth/ledger.jsonl"
    last = None
    for ln in read_text(os.path.join(repo, rel)).split("\n"):
        try:
            o = json.loads(ln)
        except ValueError:
            continue
        if (isinstance(o, dict) and o.get("op") == "gate" and o.get("stage") == LEDGER_STAGE
                and o.get("slug", slug) == slug):
            last = o
    if last is not None and last.get("status") != "pass":
        return [make_finding(rel, LEDGER_STAGE, "gate_failed", "the latest design-ready row of the ledger did not pass")]
    return []


# ---------------------------------------------------------------- the register as the review reads it
def split_list(value):
    return [x.strip() for x in (value or "").split(",") if x.strip()]


def required_signers(cfg, blocks):
    """{element id: sorted handles}: the Confirms (draft) handles the config knows, owner included, plus each
    stakeholder whose signs holds all or this element. The ids keep the order of the design doc."""
    known = set([cfg["owner"]] + [s["handle"] for s in cfg["stakeholders"]])
    out = {}
    for eid, lines in blocks.items():
        signers = set(h for h in split_list(label_value(lines, "Confirms (draft)")) if h in known)
        for st in cfg["stakeholders"]:
            signs = st.get("signs")
            if signs == "all" or (isinstance(signs, list) and eid in signs):
                signers.add(st["handle"])
        out[eid] = sorted(signers)
    return out


def read_people(repo, cfg, slug):
    out = {}
    for ident, lines in rs_md_blocks(rs_text(repo, rs_people_rel(cfg, slug)), RS_PEOPLE_RE, 3).items():
        out[ident] = {"person": label_value(lines, "person"), "status": label_value(lines, "status"),
                      "value": label_value(lines, "value"), "text": label_value(lines, "text")}
    return out


def read_decisions(repo, slug):
    out = {}
    text = rs_text(repo, "docs/decisions/" + slug + "-decisions.md")
    for ident, lines in rs_md_blocks(text, RS_DECISION_RE, 3).items():
        out[ident] = {"concerns": split_list(label_value(lines, "Concerns")),
                      "values": split_list(label_value(lines, "Values"))}
    return out


def read_conflicts(repo, slug):
    """[{id, kind, status, people: {handle: protects text}}] in file order."""
    out = []
    text = rs_text(repo, "docs/decisions/" + slug + "-conflicts.md")
    for ident, lines in rs_md_blocks(text, RS_CONFLICT_RE, 3).items():
        people = {}
        for ln in lines:
            m = PERSON_LINE_RE.match(ln)
            if m and m.group(2) not in ("", "-", "adv") and m.group(2) not in people:
                people[m.group(2)] = m.group(3).strip()
        out.append({"id": ident, "kind": label_value(lines, "kind") or "", "status": label_value(lines, "status"),
                    "people": people})
    return out


def own_items(handle, block, decisions, people):
    """(concern ids, value ids) of one person that the element's cited decisions reach."""
    concerns, values = [], []
    for m in DEC_RE.finditer(label_value(block, "Cites") or ""):
        dec = decisions.get(m.group(0))
        if dec is None:
            continue
        for c in dec["concerns"]:
            if people.get(c, {}).get("person") == handle and c not in concerns:
                concerns.append(c)
        for v in dec["values"]:
            if people.get(v, {}).get("person") == handle and v not in values:
                values.append(v)
    for c in concerns:
        v = people[c].get("value")
        if v and people.get(v, {}).get("person") == handle and v not in values:
            values.append(v)
    return concerns, values


def picture_of(pb, eid):
    """The id of the first svg of the page that tags this element, else None."""
    if pb is None:
        return None
    want = re.compile(rb"data-element\s*=\s*[\"']" + re.escape(eid.encode("utf-8")) + rb"[\"']")
    for k, m in enumerate(re.finditer(rb"<svg\b.*?</svg>", pb, re.S | re.I), 1):
        blob = m.group(0)
        if want.search(blob):
            head = re.match(rb"<svg\b[^>]*>", blob, re.I)
            idm = re.search(rb"(?<![A-Za-z0-9-])id\s*=\s*[\"']([^\"']+)[\"']", head.group(0)) if head else None
            return idm.group(1).decode("utf-8", "replace") if idm else "svg-%d" % k
    return None


# ---------------------------------------------------------------- the files release writes
def stakeholder_text(handle, pid, order, blocks, signers, decisions, people, conflicts, pb):
    lines = ["# Review for %s" % handle, "", "Packet %s. A draft for you to read; nothing has been sent." % pid, ""]
    for eid in order:
        if handle not in signers[eid]:
            continue
        block = blocks[eid]
        concerns, values = own_items(handle, block, decisions, people)
        lines += ["## " + eid, "", "Intent: " + (label_value(block, "Intent") or "")]
        pic = picture_of(pb, eid)
        lines.append("Picture: " + (pic if pic is not None else "none in the page"))
        if not concerns and not values:
            lines.append("No concern of yours reaches this element.")
        for c in concerns:
            lines.append("Your concern %s: %s" % (c, people[c].get("text") or ""))
        for v in values:
            tail = " (proposed)" if people[v].get("status") == "proposed" else ""
            lines.append("Your value %s: %s%s" % (v, people[v].get("text") or "", tail))
        lines += ["", "Question: " + QUESTION, "Your answer: " + ANSWER_LINE, ""]
    mine = [c for c in conflicts if c["status"] != "open" and handle in c["people"]]
    for c in mine:
        lines += ["## Conflict " + c["id"], "", "Kind: " + c["kind"], "What you protect: " + c["people"][handle], ""]
    return "\n".join(lines).rstrip("\n") + "\n"


def note_text(pid, files):
    lines = ["# Draft note for packet " + pid, "",
             "Draft only. Nothing was sent and nothing sends from here. Read each file, then send it yourself.", ""]
    lines += ["- " + rel for rel in files]
    return "\n".join(lines) + "\n"


def next_packet_number(repo, slug):
    top = 0
    for rel in direct_files(repo, REVIEW_REL, ".json"):
        m = PACKET_FILE_RE.fullmatch(rel.rsplit("/", 1)[1])
        if m and m.group(1) == slug:
            top = max(top, int(m.group(2)))
    return top + 1


def link_elements(repo, cfg, slug, pins):
    """One ledger link per element, in order, each element to itself pinned to its block hash. The first non-zero
    exit stops the run and names the element."""
    root = os.path.abspath(repo)
    script = os.path.join(root, cfg["pipeline_scripts"], "ledger.py")
    py = python3_path()
    for eid, pin in pins:
        argv = [py, "-I", script, "--repo", root, "--slug", slug, "link", "--from", "element:" + eid,
                "--to", "element:" + eid, "--pin", pin]
        try:
            proc = subprocess.run(argv, cwd=repo, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
                                  stderr=subprocess.PIPE, shell=False)
            bad = proc.returncode != 0
            why = "the ledger link exited %d" % proc.returncode
        except OSError as e:
            bad, why = True, "the ledger link did not start: " + type(e).__name__
        if bad:
            raise Refuse("link_failed", "%s for element %s; no packet file was written" % (why, eid), eid,
                         [make_finding(".truth/ledger.jsonl", eid, "link_failed", why)])


# ---------------------------------------------------------------- release
def do_release(ctx, flags):
    repo, cfg, slug = ctx.repo, ctx.cfg, ctx.slug
    mark = read_mark(repo, slug)
    findings = group_findings(repo, cfg, slug)
    mrel = mark_rel(slug)
    if mark is None or current_mark_parts(repo, cfg, slug, mark["round"]) != mark:
        findings.append(make_finding(mrel, "mark", "mark_stale",
                                     "the ready mark does not hold the hashes now on disk; run the round to ready again"))
    if cfg["ledger"]:
        findings += gate_row_findings(repo, slug)
    drel = "docs/design/" + slug + "-design.md"
    blocks = rs_element_blocks(rs_text(repo, drel))
    signers = required_signers(cfg, blocks)
    if not blocks:
        findings.append(make_finding(drel, "elements", "no_elements", "the design doc holds no element"))
    for eid, who in signers.items():
        if not who:
            findings.append(make_finding(drel, eid, "no_required_signer",
                                         "no Confirms handle and no stakeholder whose signs holds all or this element"))
    conflicts = read_conflicts(repo, slug)
    have_file = set(h for who in signers.values() for h in who)  # the owner too, when the owner is a required signer (§0.6)
    known = set(s["handle"] for s in cfg["stakeholders"])
    for c in conflicts:
        if c["status"] != "owner-decided":
            continue
        for h in sorted(c["people"]):
            if h in known and h not in have_file:
                findings.append(make_finding("docs/decisions/" + slug + "-conflicts.md", c["id"], "conflict_person_missing",
                                             "%s is decided against %s, who signs no element and has no file" % (c["id"], h)))
    if findings:
        raise Refuse(findings[0]["code"], "release is blocked: " + ", ".join(
            sorted(set(f["code"] for f in findings))), findings[0]["id"], findings)
    lint = run_lint(repo, cfg)
    if lint is not None and lint["exit"] != 0:
        raise Refuse("lint_failed", "the dashboard lint exited %d with %d fault(s)" % (lint["exit"], lint["faults"]), "lint",
                     [make_finding(cfg["page"].replace("\\", "/"), "lint", "lint_failed",
                                   "the dashboard lint exited %d" % lint["exit"])])
    counts = stored_privacy_counts(repo, slug)
    if not counts:
        raise Refuse("group_stale", "the privacy group holds no scan counts; run design_check", "privacy",
                     [make_finding(result_rel(slug), "privacy", "group_stale", "the privacy group holds no scan counts")])
    n = next_packet_number(repo, slug)
    pid = "P-%s-%02d" % (slug, n)
    pb = page_bytes(repo, cfg)
    docs = []
    for rel in direct_files(repo, "docs/design", ".md"):
        data = read_bytes(os.path.join(repo, rel))
        if data is not None:
            docs.append({"path": rel, "sha256": sha_bytes(data)})
    entries, cited = [], set()
    for eid, lines in blocks.items():
        entries.append({"id": eid, "sha256": rs_block_sha(lines), "signers": signers[eid]})
        cited.update(RS_SOURCE_TOKEN_RE.findall("\n".join(lines)))
    packet = {"schema": PACKET_SCHEMA, "id": pid, "slug": slug, "round": mark["round"], "elements": entries,
              "docs": docs,
              "page": {"path": cfg["page"].replace("\\", "/"), "sha256": sha_bytes(pb)} if pb is not None else None,
              "sources": sorted(cited), "page_linted": lint is not None, "scanned": counts["scanned"],
              "skipped": counts["skipped"], "withdrawals": []}
    people, decisions = read_people(repo, cfg, slug), read_decisions(repo, slug)
    order = list(blocks)
    writes = {}
    files = []
    for h in sorted(have_file):
        rel = "%s/%s-p%02d-%s.md" % (STAKE_REL, slug, n, h)
        files.append(rel)
        writes[rel] = stakeholder_text(h, pid, order, blocks, signers, decisions, people, conflicts, pb).encode("utf-8")
    note = "%s/%s-p%02d-note.md" % (STAKE_REL, slug, n)
    writes[note] = note_text(pid, files).encode("utf-8")
    prel = "%s/%s-p%02d.json" % (REVIEW_REL, slug, n)
    writes[prel] = dump_json(packet)
    if cfg["ledger"]:
        link_elements(repo, cfg, slug, [(e["id"], e["sha256"]) for e in entries])
    ctx.writes.update(writes)
    return {"ok": True, "exit": 0, "id": pid, "packet": prel, "files": files, "note": note,
            "page_linted": packet["page_linted"]}


# ---------------------------------------------------------------- main
HANDLERS = {("release",): do_release}


def main(argv):
    cmd, flags = parse_argv(argv)
    repo = flags["--repo"]
    if not os.path.isdir(repo):
        raise Usage("--repo is not an existing directory")
    try:
        cfg = load_config(repo)
    except Usage as e:
        raise Usage("design-docs.toml: " + one_line(e))
    ctx = Ctx(repo, cfg, flags["--slug"])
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
        sys.stderr.write("design_review.py: " + one_line(e) + "\n")
        return 2
    except Exception as e:  # never a traceback
        sys.stderr.write("design_review.py: internal fault " + type(e).__name__ + "\n")
        return 2
    sys.stdout.write(json.dumps(ans, sort_keys=True) + "\n")
    return code


if __name__ == "__main__":
    sys.exit(run())
