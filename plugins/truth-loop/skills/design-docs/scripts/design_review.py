#!/usr/bin/env python3
"""design_review.py: the stakeholder review of the design-docs skill (R-DDS-32 .. R-DDS-40).

  design_review.py --repo R --slug S release
  design_review.py --repo R --slug S record --packet P --element E --handle H --verdict yes|no --cite C [--decision D]
  design_review.py --repo R --slug S decide --element E --act revise|defend|withdraw [--reason-text T --cite C]
  design_review.py --repo R --slug S withdraw --element E [--reason-text T --cite C]   (same as decide --act withdraw)
  design_review.py --repo R --slug S reopen-scan

record, decide, withdraw and reopen-scan need a released packet (the step gate: exit 2 naming stakeholder review).

Run as `python3 -I design_review.py ...`. Stdlib only. No sibling import. The only child processes are the
dashboard lint (when the pipeline folder holds dashboard.py) and, with a ledger, one ledger.py link call per element.
Nothing here opens a connection or sends a message: release writes files and stops.
Exit 0 or 1: one JSON line on stdout. Exit 2: empty stdout, one line on stderr.

Release runs every check and every ledger link before the first byte is written; the packet, the stakeholder files
and the draft note then go out together. The packet holds ids, hashes, paths and counts, never private text.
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
    ("release",): ((), (), (), ()),
    ("record",): (("--packet", "--element", "--handle", "--verdict", "--cite"), ("--decision",), (), ()),
    ("decide",): (("--element", "--act"), ("--reason-text", "--cite"), (), ()),
    ("withdraw",): (("--element",), ("--reason-text", "--cite"), (), ()),
    ("reopen-scan",): ((), (), (), ()),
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
    import shutil
    exe = sys.executable
    if exe and PY3_RE.match(os.path.basename(exe)):
        return exe
    found = shutil.which("python3")
    if not found:
        raise Usage("no python3 on the path to run the checker")
    return found


def run_lint(repo, cfg):
    """The lint object {exit, faults}, or None when the pipeline folder holds no dashboard.py."""
    import subprocess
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
    import subprocess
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


# ---------------------------------------------------------------- the review log, the packets and the ledger rows
ACTS = ("revise", "defend", "withdraw")
VERDICTS = ("yes", "no")


def log_rel(slug):
    return "%s/%s-reviews.jsonl" % (REVIEW_REL, slug)


def reasons_rel(slug):
    return ".truth/design-cos/%s-reasons.md" % slug


def design_rel(slug):
    return "docs/design/" + slug + "-design.md"


class Log:
    """The review log: its lines as they stand on disk. The file only grows: a line already on disk never changes. A ledger
    row that lands for a line on disk arrives as a later `ledger` line naming that line (R-DDS-36); a line this call added
    takes its row id in place, since it is not on disk yet."""

    def __init__(self, repo, slug):
        self.rel = log_rel(slug)
        self.raws, self.objs = [], []
        for ln in read_text(os.path.join(repo, self.rel)).split("\n"):
            if not ln.strip():
                continue
            try:
                obj = json.loads(ln)
            except ValueError:
                raise Usage("the review log holds a line that is not JSON")
            if not isinstance(obj, dict):
                raise Usage("the review log holds a line that is not an object")
            self.raws.append(ln)
            self.objs.append(obj)
        self.disk = len(self.objs)
        self.landed = {}
        for obj in self.objs:
            self.note_ledger(obj)
        self.dirty = False

    def note_ledger(self, obj):
        """A `ledger` line gives the reply line it names (its 1-based line) that row id, when the two agree."""
        if obj.get("kind") != "ledger" or obj.get("ledger_row") is None:
            return
        n = obj.get("line")
        if isinstance(n, bool) or not isinstance(n, int) or not 1 <= n <= len(self.objs):
            return
        o = self.objs[n - 1]
        if o.get("kind") == "reply" and all(o.get(k) == obj.get(k) for k in ("packet", "element", "handle", "verdict", "cite")):
            self.landed[n - 1] = obj["ledger_row"]

    def add(self, obj):
        self.raws.append(json.dumps(obj, sort_keys=True))
        self.objs.append(obj)
        self.note_ledger(obj)
        self.dirty = True

    def row_of(self, i):
        """The ledger row id of line i (from 0): its own value, else the one a later `ledger` line gave it, else None."""
        if self.objs[i].get("ledger_row") is not None:
            return self.objs[i]["ledger_row"]
        return self.landed.get(i)

    def land(self, i, rid):
        """Record that ledger row rid landed for line i: in place for a line this call added, else as a new `ledger` line."""
        o = self.objs[i]
        if i >= self.disk:
            o["ledger_row"] = rid
            self.raws[i] = json.dumps(o, sort_keys=True)
            self.dirty = True
            return
        self.add({"kind": "ledger", "line": i + 1, "packet": o.get("packet"), "element": o.get("element"),
                  "handle": o.get("handle"), "verdict": o.get("verdict"), "cite": o.get("cite"), "ledger_row": rid})

    def data(self):
        return ("\n".join(self.raws) + "\n").encode("utf-8")


def read_packets(repo, slug):
    """[{n, id, rel, obj}] of the packets that parse, in packet order."""
    out = []
    for rel in direct_files(repo, REVIEW_REL, ".json"):
        m = PACKET_FILE_RE.fullmatch(rel.rsplit("/", 1)[1])
        if not m or m.group(1) != slug:
            continue
        raw = read_bytes(os.path.join(repo, rel))
        try:
            obj = json.loads(raw.decode("utf-8")) if raw is not None else None
        except (ValueError, UnicodeDecodeError):
            continue
        if not isinstance(obj, dict) or obj.get("schema") != PACKET_SCHEMA or not isinstance(obj.get("elements"), list):
            continue
        pid = obj.get("id") if isinstance(obj.get("id"), str) else "P-%s-%02d" % (slug, int(m.group(2)))
        out.append({"n": int(m.group(2)), "id": pid, "rel": rel, "obj": obj})
    out.sort(key=lambda p: p["n"])
    return out


def packet_entry(packet, eid):
    """(entry, is a withdrawal) of one element in a packet: the elements list first, then the withdrawals."""
    for e in packet["obj"].get("elements") or []:
        if isinstance(e, dict) and e.get("id") == eid:
            return e, False
    wd = packet["obj"].get("withdrawals")
    for e in wd if isinstance(wd, list) else []:
        if isinstance(e, dict) and e.get("id") == eid:
            return e, True
    return None, False


def latest_holder(packets, eid, h):
    """The latest packet whose element entry (not a withdrawal) holds this block hash, or None."""
    found = None
    for p in packets:
        e, wd = packet_entry(p, eid)
        if e is not None and not wd and e.get("sha256") == h:
            found = p
    return found


def first_decision(lines):
    """The first D- id of the element's Cites line, or None."""
    m = DEC_RE.search(label_value(lines, "Cites") or "")
    return m.group(0) if m else None


def trim_block(lines):
    out = list(lines)
    while out and not out[-1].strip():
        out.pop()
    return out


def block_hash(lines):
    return sha_bytes("\n".join(trim_block(lines)).encode("utf-8"))


def append_block(text, header, block):
    if not text:
        text = header + "\n\n"
    elif not text.endswith("\n"):
        text += "\n"
    return text + "\n".join(block) + "\n\n"


def add_reason(repo, slug, writes, reason_text):
    """Append an RSN block to the pending reasons file; the reference `<block hash> <file>#RSN-NN`."""
    rel = reasons_rel(slug)
    text = writes[rel].decode("utf-8") if rel in writes else read_text(os.path.join(repo, rel))
    ids = re.findall(r"^### RSN-(\d+)", text, re.M)
    n = max([int(x) for x in ids] + [0]) + 1
    block = ["### RSN-%02d" % n, "text: " + reason_text]
    writes[rel] = append_block(text, "# Reasons for " + slug, block).encode("utf-8")
    return "%s %s#RSN-%02d" % (block_hash(block), rel, n)


def source_map(repo, cfg):
    src = {}
    for o in read_source_index(os.path.join(repo, index_rel(cfg))):
        if isinstance(o.get("id"), str) and o["id"] not in src:
            src[o["id"]] = o
    return src


def resolve_cite(repo, cfg, src, cite):
    """The source line of a cite that exists, whose captured file is here and whose range fits. Refuse otherwise."""
    if cite is None or cite == "":
        raise Refuse("cite_missing", "a cite is required")
    m = CITE_ARG_RE.fullmatch(cite)
    if not m:
        raise Refuse("bad_cite", "a cite reads S-NN#La-b")
    sid = m.group(1)
    a = int(m.group(2))
    b = int(m.group(3)) if m.group(3) is not None else a
    irel = index_rel(cfg)
    if sid not in src:
        raise Refuse("unknown_source", "no index line holds " + sid, sid,
                     make_finding(irel, sid, "unknown_source", "no index line holds this id"))
    paths = [rel for i, rel in captured_files(repo) if i == sid]
    data = read_bytes(os.path.join(repo, paths[0])) if paths else None
    if data is None:
        raise Refuse("source_not_here", "the captured file of " + sid + " is not here", sid,
                     make_finding(irel, sid, "source_not_here", "the captured file of this source is not in the repo"))
    if a < 1 or a > b or b > count_lines(data):
        raise Refuse("range_past_end", "the cited range of " + sid + " does not fit its file", sid,
                     make_finding(paths[0], sid, "range_past_end", "the cited line range is empty, reversed or past the end"))
    return src[sid]


def session_cite(repo, cfg, src, cite, who):
    """The owner signs and decides with a cite to the owner's own session; anyone else needs a transcript."""
    line = resolve_cite(repo, cfg, src, cite)
    if who is None:
        m = SESSION_RE.fullmatch(line.get("locator", "")) if isinstance(line.get("locator"), str) else None
        if line.get("kind") != "session" or not m or m.group(1) != cfg["owner"]:
            raise Refuse("owner_cite", "this act needs a cite to the owner's own session")
    elif line.get("kind") != "transcript":
        raise Refuse("transcript_cite", "this act needs a cite to a transcript")
    return line


def ledger_signoff(repo, cfg, slug, eid, owner, decision, verdict):
    """One ledger signoff row through the pipeline script; the id it printed."""
    import subprocess
    root = os.path.abspath(repo)
    script = os.path.join(root, cfg["pipeline_scripts"], "ledger.py")
    argv = [python3_path(), "-I", script, "--repo", root, "--slug", slug, "signoff", "--element", eid,
            "--owner", owner, "--decision", decision, "--verdict", verdict]
    try:
        proc = subprocess.run(argv, cwd=repo, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
                              stderr=subprocess.PIPE, shell=False)
        bad = proc.returncode != 0
        why = "the ledger signoff exited %d" % proc.returncode
    except OSError as e:
        proc, bad, why = None, True, "the ledger signoff did not start: " + type(e).__name__
    rid = None
    if not bad:
        try:
            o = json.loads(proc.stdout.decode("utf-8", "replace").strip().split("\n")[-1])
            rid = o.get("id") if isinstance(o, dict) else None
        except (ValueError, IndexError):
            rid = None
        if not is_int(rid):
            bad, why = True, "the ledger signoff printed no row id"
    if bad:
        raise Refuse("ledger_failed", "%s for element %s" % (why, eid), eid,
                     make_finding(".truth/ledger.jsonl", eid, "ledger_failed", why))
    return rid


def read_signoffs(repo, slug):
    """The signoff rows of the ledger file for this slug, in file order. A missing file holds none."""
    rows = []
    for ln in read_text(os.path.join(repo, ".truth", "ledger.jsonl")).split("\n"):
        try:
            o = json.loads(ln)
        except ValueError:
            continue
        if isinstance(o, dict) and o.get("op") == "signoff" and o.get("slug", slug) == slug:
            rows.append(o)
    return rows


def latest_signoff_verdict(repo, slug, eid, handle):
    """The verdict of the last signoff row this handle holds on this element, or None when it holds none."""
    verdict = None
    for r in read_signoffs(repo, slug):
        if r.get("element_id") == eid and r.get("owner") == handle:
            verdict = r.get("verdict")
    return verdict


def reopen_scan(repo, cfg, slug):
    """Write one reopened row and one reopen line for each element whose block changed since the latest packet that held
    it and whose latest verdict is a yes. The ids of the elements it reopened."""
    packets = read_packets(repo, slug)
    if not packets:
        return []
    blocks = rs_element_blocks(rs_text(repo, design_rel(slug)))
    log = Log(repo, slug)
    rows = read_signoffs(repo, slug) if cfg["ledger"] else None
    done = []
    for eid, lines in blocks.items():
        h = rs_block_sha(lines)
        held = [p for p in packets if packet_entry(p, eid)[0] is not None and not packet_entry(p, eid)[1]]
        if not held:
            continue
        old = packet_entry(held[-1], eid)[0].get("sha256")
        if old == h:
            continue
        verdict = None
        if rows is not None:
            mine = [r for r in rows if r.get("element_id") == eid]
            verdict = mine[-1].get("verdict") if mine else None
        else:
            for o in log.objs:
                if o.get("element") != eid:
                    continue
                if o.get("kind") == "reply":
                    verdict = o.get("verdict")
                elif o.get("kind") == "reopen":
                    verdict = "no"
        if verdict != "yes":
            continue
        rid = None
        if cfg["ledger"]:
            rid = ledger_signoff(repo, cfg, slug, eid, "reopened", (first_decision(lines) or eid) + ":reopened", "no")
            rows.append({"op": "signoff", "id": rid, "element_id": eid, "owner": "reopened", "verdict": "no"})
        log.add({"kind": "reopen", "element": eid, "old_hash": old, "new_hash": h, "ledger_row": rid})
        commit_writes(repo, {log.rel: log.data()})
        done.append(eid)
    return done


def last_decision_line(log, eid):
    found = None
    for i, o in enumerate(log.objs):
        if o.get("kind") == "decision" and o.get("element") == eid:
            found = (i, o)
    return found


def no_indexes(log, eid):
    return [i for i, o in enumerate(log.objs) if o.get("kind") == "reply" and o.get("element") == eid and o.get("verdict") == "no"]


def decision_gate(cfg, log, eid, h):
    """A (code, detail) when release must not take this element yet, else None."""
    nos = no_indexes(log, eid)
    if len(nos) >= cfg["max_no"]:
        if not any(i > nos[-1] and o.get("kind") == "decision" and o.get("element") == eid for i, o in enumerate(log.objs)):
            return ("decision_needed", "%d no replies stand on %s and no decision follows the latest; run decide" % (len(nos), eid))
    last = last_decision_line(log, eid)
    if last is not None and last[1].get("act") == "revise" and last[1].get("sha256") == h:
        return ("revise_unchanged", "%s was decided as revise and its block is the same; edit it first" % eid)
    return None


def reply_decision(blocks, packets, log, o):
    """The decision id a ledger row of this reply carries, or None when nothing names one."""
    eid = o.get("element")
    for p in packets:
        if p["id"] == o.get("packet"):
            e, wd = packet_entry(p, eid)
            if e is not None and wd and isinstance(e.get("decision"), str):
                return e["decision"] + ":withdrawn"
    if eid in blocks:
        return first_decision(blocks[eid])
    last = last_decision_line(log, eid)
    return last[1].get("decision") if last is not None and isinstance(last[1].get("decision"), str) else None


def settle_rows(repo, cfg, slug, log, packets, blocks, signers):
    """With a ledger: the rows every log line is due, in the order of the spec. First each no without a row, in log order
    (an identical repeat takes its twin's row); then, for each element whose required handles all hold a yes on the packet
    that holds the element at its hash, exactly one yes row per required handle, for the handle's latest reply, in handle
    order; the row lands on every row-less line identical to that reply, and a superseded, non-identical yes line gets none.
    The ids it wrote."""
    written = []
    if not cfg["ledger"]:
        return written
    for i, o in enumerate(list(log.objs)):
        if o.get("kind") == "reply" and o.get("verdict") == "no" and log.row_of(i) is None:
            dec = reply_decision(blocks, packets, log, o)
            if dec is None:
                continue
            rid = twin_row(repo, slug, log, i)  # an identical repeat of a no that has a row shares that row (C-DDS-10)
            if rid is None:
                rid = ledger_signoff(repo, cfg, slug, o["element"], o["handle"], dec, "no")
                written.append(rid)
            log.land(i, rid)
    seen = []
    for o in log.objs:
        if o.get("kind") == "reply" and o.get("element") not in seen:
            seen.append(o.get("element"))
    for eid in seen:
        if eid in blocks:
            holder = latest_holder(packets, eid, rs_block_sha(blocks[eid]))
            required = signers.get(eid, [])
            dec = first_decision(blocks[eid])
            pid = holder["id"] if holder is not None else None
        else:
            holder, required, dec = None, [], None
            for p in packets:
                e, wd = packet_entry(p, eid)
                if e is not None and wd and isinstance(e.get("decision"), str):
                    holder, required, dec = p, [x for x in e.get("signers", []) if isinstance(x, str)], e["decision"] + ":withdrawn"
            pid = holder["id"] if holder is not None else None
        if holder is None or not required or dec is None:
            continue
        latest = {}
        for i, o in enumerate(log.objs):
            if o.get("kind") == "reply" and o.get("element") == eid and o.get("packet") == pid:
                latest[o.get("handle")] = i
        if not all(h in latest and log.objs[latest[h]].get("verdict") == "yes" for h in required):
            continue
        for h in sorted(required):
            top = log.objs[latest[h]]
            if log.row_of(latest[h]) is not None:
                continue
            # every row-less yes line identical to the handle's latest reply takes one shared row; a superseded,
            # non-identical yes line stays without one (C-DDS-53: one row per stakeholder)
            same = [i for i, o in enumerate(log.objs)
                    if o.get("kind") == "reply" and log.row_of(i) is None
                    and all(o.get(k) == top.get(k) for k in ("packet", "element", "handle", "verdict", "cite"))]
            rid = twin_row(repo, slug, log, latest[h])  # a repeat of an earlier identical reply shares that reply's row
            if rid is None:
                rid = ledger_signoff(repo, cfg, slug, eid, h, dec, "yes")
                written.append(rid)
            for i in same:
                log.land(i, rid)
    return written


def twin_row(repo, slug, log, i):
    """The ledger row of the earliest reply line before line i that is identical to it (same packet, element, handle,
    verdict and cite) and has a row, or None. A repeat shares that row only while the handle's latest signoff on the
    element still holds the same verdict (C-DDS-53); otherwise the repeat gets a row of its own."""
    o = log.objs[i]
    if latest_signoff_verdict(repo, slug, o.get("element"), o.get("handle")) != o.get("verdict"):
        return None
    for j in range(i):
        p = log.objs[j]
        if p.get("kind") == "reply" and all(p.get(k) == o.get(k) for k in ("packet", "element", "handle", "verdict", "cite")):
            rid = log.row_of(j)
            if rid is not None:
                return rid
    return None


def target_of(blocks, signers, packet, eid):
    """{hash, signers, decision, withdrawn} of one element in one packet for a reply, or a refusal that names the element."""
    entry, wd = packet_entry(packet, eid)
    if entry is None:
        raise Refuse("element_not_in_packet", "packet %s holds no element %s" % (packet["id"], eid), eid,
                     make_finding(packet["rel"], eid, "element_not_in_packet", "the packet holds no such element"))
    if wd:
        who = [x for x in entry.get("signers", []) if isinstance(x, str)]
        dec = entry.get("decision") if isinstance(entry.get("decision"), str) else None
        return {"hash": entry.get("sha256"), "signers": who, "decision": dec, "withdrawn": True}
    if eid not in blocks or rs_block_sha(blocks[eid]) != entry.get("sha256"):
        raise Refuse("element_changed", "element %s changed since packet %s" % (eid, packet["id"]), eid,
                     make_finding(packet["rel"], eid, "element_changed", "the block hash is not the packet's hash"))
    return {"hash": entry.get("sha256"), "signers": signers.get(eid, []), "decision": first_decision(blocks[eid]),
            "withdrawn": False}


def do_record(ctx, flags):
    repo, cfg, slug = ctx.repo, ctx.cfg, ctx.slug
    pid, eid, handle, verdict = flags["--packet"], flags["--element"], flags["--handle"], flags["--verdict"]
    packets = read_packets(repo, slug)
    if not packets:
        raise Usage("no stakeholder review packet exists yet: run release first")
    packet = None
    for p in packets:
        if p["id"] == pid:
            packet = p
    if packet is None:
        raise Refuse("unknown_packet", "no packet " + pid, pid)
    blocks = rs_element_blocks(rs_text(repo, design_rel(slug)))
    signers = required_signers(cfg, blocks)
    if handle not in [cfg["owner"]] + [s["handle"] for s in cfg["stakeholders"]]:
        raise Refuse("unknown_handle", "no such handle " + handle, handle)
    tgt = target_of(blocks, signers, packet, eid)
    if handle not in tgt["signers"]:
        raise Refuse("not_a_signer", "%s is not a required signer of %s" % (handle, eid), eid)
    src = source_map(repo, cfg)
    session_cite(repo, cfg, src, flags["--cite"], None if handle == cfg["owner"] else handle)
    given = flags.get("--decision")
    if given is not None:
        if given.startswith("DEMO-"):
            raise Refuse("demo_decision", "a decision id that starts DEMO- is refused", eid)
        if given != tgt["decision"]:
            raise Refuse("decision_mismatch", "the decision id of %s is %s" % (eid, tgt["decision"]), eid)
    if tgt["decision"] is None:
        raise Refuse("no_decision", "the Cites line of %s holds no decision id" % eid, eid)
    log = Log(repo, slug)
    same = None
    for i, o in enumerate(log.objs):
        if (o.get("kind") == "reply" and o.get("packet") == pid and o.get("element") == eid
                and o.get("handle") == handle and o.get("verdict") == verdict and o.get("cite") == flags["--cite"]):
            same = i
    # every record appends one reply line (R-DDS-36); a repeat of an identical reply carries that reply's ledger row
    # (if it has one) and so adds no ledger row of its own, but only while the handle's latest signoff still holds the
    # same verdict (C-DDS-53); a repeat after a later, different signoff gets a row of its own
    twin = None if same is None else log.row_of(same)
    if twin is not None and latest_signoff_verdict(repo, slug, eid, handle) != verdict:
        twin = None
    log.add({"kind": "reply", "packet": pid, "element": eid, "handle": handle, "verdict": verdict,
             "cite": flags["--cite"], "ledger_row": twin})
    try:
        rows = settle_rows(repo, cfg, slug, log, packets, blocks, signers)
    except Refuse:
        if log.dirty:
            commit_writes(repo, {log.rel: log.data()})
        raise
    if log.dirty:
        ctx.writes[log.rel] = log.data()
    ans = {"ok": True, "exit": 0, "id": pid, "packet": pid, "element": eid, "handle": handle, "verdict": verdict,
           "ledger_rows": rows}
    nos = [o for o in log.objs if o.get("kind") == "reply" and o.get("element") == eid and o.get("verdict") == "no"]
    if verdict == "no" and len(nos) >= cfg["max_no"]:  # each `no` Answer from the max_no-th on (§0.6)
        ans["owner_decision"] = {"element": eid, "count": len(nos), "choices": list(ACTS),
                                 "cites": [o.get("cite") for o in nos],
                                 "detail": "%d no replies stand on %s; run decide with revise, defend or withdraw" % (len(nos), eid)}
    return ans


def do_decide(ctx, flags):
    repo, cfg, slug = ctx.repo, ctx.cfg, ctx.slug
    eid, act = flags["--element"], flags["--act"]
    blocks = rs_element_blocks(rs_text(repo, design_rel(slug)))
    packets = read_packets(repo, slug)
    held = [p for p in packets if packet_entry(p, eid)[0] is not None]
    if eid not in blocks and not held:
        raise Refuse("unknown_element", "no element " + eid + " in the design doc or in a packet", eid)
    reason, cite = flags.get("--reason-text"), flags.get("--cite")
    if reason is not None and (reason == "" or cite is None):
        raise Refuse("reason_missing", "a reason text needs a cite to the owner's session and some words")
    check_text(reason)
    if cite is not None:
        session_cite(repo, cfg, source_map(repo, cfg), cite, None)
    if eid in blocks:
        h, dec = rs_block_sha(blocks[eid]), first_decision(blocks[eid])
    else:
        h, dec = packet_entry(held[-1], eid)[0].get("sha256"), None
    log = Log(repo, slug)
    if dec is None:
        prior = last_decision_line(log, eid)
        dec = prior[1].get("decision") if prior is not None and isinstance(prior[1].get("decision"), str) else None
    ref = add_reason(repo, slug, ctx.writes, reason) if reason is not None else None
    log.add({"kind": "decision", "element": eid, "act": act, "reason": ref, "cite": cite, "decision": dec, "sha256": h})
    ctx.writes[log.rel] = log.data()
    return {"ok": True, "exit": 0, "id": eid, "element": eid, "act": act}


def do_withdraw(ctx, flags):
    """`withdraw --element E` records the same decision line as `decide --element E --act withdraw` (R-DDS-40)."""
    return do_decide(ctx, dict(flags, **{"--act": "withdraw"}))


def do_reopen_scan(ctx, flags):
    return {"ok": True, "exit": 0, "reopened": list(ctx.reopened)}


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
    log = Log(repo, slug)
    for eid, lines in blocks.items():
        gate = decision_gate(cfg, log, eid, rs_block_sha(lines))
        if gate is not None:
            findings.append(make_finding(log.rel, eid, gate[0], gate[1]))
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
    withdrawals = []
    earlier = read_packets(repo, slug)
    decided = {}
    for o in log.objs:
        if o.get("kind") == "decision" and isinstance(o.get("element"), str):
            decided[o["element"]] = o
    for eid, o in decided.items():
        if o.get("act") != "withdraw" or eid in blocks:
            continue
        if any(packet_entry(p, eid)[1] for p in earlier):
            continue
        carried = [packet_entry(p, eid)[0] for p in earlier if packet_entry(p, eid)[0] is not None]
        if not carried:
            continue
        item = {"id": eid, "sha256": carried[-1].get("sha256"), "signers": list(carried[-1].get("signers") or []),
                "withdraw": True, "decision": o.get("decision")}
        withdrawals.append(item)
    packet = {"schema": PACKET_SCHEMA, "id": pid, "slug": slug, "round": mark["round"], "elements": entries,
              "docs": docs,
              "page": {"path": cfg["page"].replace("\\", "/"), "sha256": sha_bytes(pb)} if pb is not None else None,
              "sources": sorted(cited), "page_linted": lint is not None, "scanned": counts["scanned"],
              "skipped": counts["skipped"], "withdrawals": withdrawals}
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
HANDLERS = {("release",): do_release, ("record",): do_record, ("decide",): do_decide,
            ("withdraw",): do_withdraw, ("reopen-scan",): do_reopen_scan}
# the commands that rest on a released packet (the spec's step gates, R-DDS-02)
PACKET_STEP = {("record",), ("decide",), ("withdraw",), ("reopen-scan",)}


def check_args(cmd, flags):
    """The values that must come from a short list; anything else is a usage refusal before any file moves."""
    if cmd == ("record",):
        if flags["--verdict"] not in VERDICTS:
            raise Usage("--verdict reads yes or no")
        if not HANDLE_RE.fullmatch(flags["--handle"]):
            raise Usage("--handle is not a valid handle")
        if not ELEMENT_RE.fullmatch(flags["--element"]):
            raise Usage("--element is not an element id")
    elif cmd == ("decide",):
        if flags["--act"] not in ACTS:
            raise Usage("--act reads revise, defend or withdraw")
        if not ELEMENT_RE.fullmatch(flags["--element"]):
            raise Usage("--element is not an element id")
    elif cmd == ("withdraw",):
        if not ELEMENT_RE.fullmatch(flags["--element"]):
            raise Usage("--element is not an element id")


def main(argv):
    cmd, flags = parse_argv(argv)
    repo = flags["--repo"]
    if not os.path.isdir(repo):
        raise Usage("--repo is not an existing directory")
    try:
        cfg = load_config(repo)
    except Usage as e:
        raise Usage("design-docs.toml: " + one_line(e))
    check_args(cmd, flags)
    if cmd in PACKET_STEP and not read_packets(repo, flags["--slug"]):
        raise Usage("stakeholder review: no released packet exists yet; run release first")
    ctx = Ctx(repo, cfg, flags["--slug"])
    try:
        ctx.reopened = reopen_scan(repo, cfg, flags["--slug"])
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
