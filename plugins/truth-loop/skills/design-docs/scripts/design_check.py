#!/usr/bin/env python3
"""design_check.py: the shared checker of the design-docs skill (R-DDS-02, R-DDS-03, R-DDS-08, R-DDS-09, R-DDS-10).

  design_check.py --repo R --slug S                      full run: five groups
  design_check.py --repo R --slug S --only G             one group: sources, register, elements, rounds, privacy
  design_check.py --repo R --slug S --gate sources       the sources group, through the ledger's gate driver
  design_check.py --repo R --slug S --signoff            the stakeholder gate: who has not said yes, what stands open
  design_check.py --repo R --slug S --handoff            the handoff file docs/design/<slug>-design-handoff.json
  design_check.py --repo R --slug S --handoff --check    the handoff file against the docs, entry by entry; writes nothing
  design_check.py --repo R --slug S --handoff-dashboard  sign-off, then the build page: lint, one write, one check

Run as `python3 -I design_check.py ...`. Stdlib only; no sibling import. The child processes are the gate driver
named by --gate, the pipeline ledger.py (sign-off rows) and the pipeline dashboard.py (--handoff-dashboard).
Exit 0 or 1: one JSON line on stdout. Exit 2: empty stdout, one stderr line.
The result file .truth/design-checks/<slug>.json holds, per group, ok and a fingerprint of the bytes read.
Each group also stores its finding pairs [code, id], so design_round.py can read them without a second run.
The rounds group holds change_no_cause, coverage_gap and predict_private. The privacy group re-derives the class of
every stored call, compares the input hashes, and scans the committed files for a run of leak_words words of a private
file; its answer carries scanned and skipped counts and a not_here note for each private file absent from the disk.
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
RESULT_SCHEMA = "truth-design-check/1"
GROUPS = ("sources", "register", "elements", "rounds", "privacy")
GITIGNORE_LINES = ("ledger.db", "sources/", "design-cos/", "design-rounds/", "design-review/", "design-checks/")
HANDLE_RE = re.compile(r"[a-z][a-z0-9]*")
SLUG_RE = re.compile(r"[A-Za-z0-9][A-Za-z0-9._-]*")
ALIAS_RE = re.compile(r"[A-Za-z0-9_][A-Za-z0-9._-]*")
ELEMENT_RE = re.compile(r"E-[A-Z0-9]+-\d{2,}")
CAPTURED_RE = re.compile(r"(S-\d{2,})\.([a-z0-9]{1,8})")
CITE_RE = re.compile(r"(?<![A-Za-z0-9-])(S-\d{2,})#L(\d+)(?:-(\d+))?(?!\d)")
PY3_RE = re.compile(r"^python3(\.\d+)?$")
HEX64_RE = re.compile(r"[0-9a-f]{64}")
PAGE_BEGIN = b"<!-- build-dashboard:data:begin -->"
PAGE_END = b"<!-- build-dashboard:data:end -->"
CONFIG_REL = ".truth/design-docs.toml"
CAPTURED_REL = ".truth/sources"

TOP_KEYS = {"schema", "ledger", "pipeline_scripts", "page", "read_tools", "public_locators", "private_models",
            "max_rounds", "max_no", "leak_words", "commit_answers", "dim_trigger", "sources_dir",
            "commit_register", "roots", "owner", "stakeholders"}
STK_KEYS = {"handle", "role", "signs", "channel"}
VALUED = ("--repo", "--slug", "--only", "--gate")
BOOLEAN = ("--signoff", "--handoff-dashboard", "--handoff", "--check")


class Usage(Exception):
    """A usage refusal, a missing or unreadable input, or a bad config: exit 2."""


def one_line(text):
    text = " ".join(str(text).split())
    return text[:200]


# ---------------------------------------------------------------- command line
def parse_argv(argv):
    """Strict parse of the whole argv before any write. Returns (mode, flags)."""
    for t in argv:
        if t in ("-h", "--help"):
            raise Usage("no help text; see the skill")
    flags = {}
    i = 0
    while i < len(argv):
        t = argv[i]
        if not t.startswith("-") or t == "-":
            raise Usage("bare argument " + one_line(t))
        if t in VALUED:
            if t in flags:
                raise Usage("flag given twice: " + t)
            if i + 1 >= len(argv) or argv[i + 1].startswith("-"):
                raise Usage("flag needs a value: " + t)
            flags[t] = argv[i + 1]
            i += 2
        elif t in BOOLEAN:
            if t in flags:
                raise Usage("flag given twice: " + t)
            flags[t] = True
            i += 1
        else:
            raise Usage("unknown flag " + one_line(t))
    if "--repo" not in flags:
        raise Usage("--repo is required")
    if "--slug" not in flags:
        raise Usage("--slug is required")
    if not SLUG_RE.fullmatch(flags["--slug"]):
        raise Usage("--slug is not a plain name")
    modes = [m for m in ("--only", "--gate", "--signoff", "--handoff-dashboard", "--handoff") if m in flags]
    if len(modes) > 1:
        raise Usage("modes exclude each other: " + " ".join(modes))
    if "--check" in flags and "--handoff" not in flags:
        raise Usage("--check belongs to --handoff")
    if "--only" in flags and flags["--only"] not in GROUPS:
        raise Usage("--only takes one of " + ", ".join(GROUPS))
    if "--gate" in flags and flags["--gate"] != "sources":
        raise Usage("--gate takes only sources")
    mode = modes[0][2:] if modes else "full"
    return mode, flags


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
    path = os.path.join(repo, CONFIG_REL)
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
        return []
    if not os.path.isfile(path):
        raise Usage("the index is not a regular file")
    try:
        with open(path, "rb") as fh:
            text = fh.read().decode("utf-8")
    except (OSError, UnicodeDecodeError):
        raise Usage("the index is unreadable")
    lines = []
    parts = text.split("\n")
    if text.endswith("\n"):
        parts = parts[:-1]
    elif not text:
        parts = []
    for ln in parts:
        try:
            obj = json.loads(ln)
        except ValueError:
            raise Usage("the index holds a line that is not JSON")
        if not isinstance(obj, dict) or not isinstance(obj.get("id"), str):
            raise Usage("the index holds a line that is not an object with an id")
        lines.append(obj)
    return lines


# ---------------------------------------------------------------- reading the repo
def sha_bytes(data):
    import hashlib
    return hashlib.sha256(data).hexdigest()


def read_file(path):
    try:
        with open(path, "rb") as fh:
            return fh.read()
    except OSError:
        return None


def direct_files(repo, rel_dir, suffix=None):
    """Repo-relative paths of the regular files directly in rel_dir, sorted."""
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
    """Repo-relative paths of every regular file under rel_dir, sorted."""
    out = []
    base = os.path.join(repo, rel_dir)
    for root, dirs, files in os.walk(base):
        dirs.sort()
        for n in sorted(files):
            full = os.path.join(root, n)
            if os.path.isfile(full):
                rel = os.path.relpath(full, repo).replace(os.sep, "/")
                out.append(rel)
    return sorted(out)


def captured_files(repo):
    """[(id, repo-relative path)] for each captured file in .truth/sources, sorted by path."""
    out = []
    for rel in direct_files(repo, CAPTURED_REL):
        m = CAPTURED_RE.fullmatch(rel.rsplit("/", 1)[1])
        if m:
            out.append((m.group(1), rel))
    return out


def index_rel(cfg):
    return cfg["sources_dir"].replace("\\", "/").rstrip("/") + "/index.jsonl"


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


read_set = rs_read_set
fingerprint = rs_fingerprint


# ---------------------------------------------------------------- the sources group
def count_lines(data):
    n = data.count(b"\n")
    if data and not data.endswith(b"\n"):
        n += 1
    return n


def check_sources(repo, cfg):
    """Findings, notes and rows of the sources group (R-DDS-08, R-DDS-10)."""
    import fnmatch
    irel = index_rel(cfg)
    lines = read_index(os.path.join(repo, irel))
    findings, notes = set(), []
    first, seen_twice = {}, set()
    superseded = set()
    for o in lines:
        sid = o["id"]
        if sid in first:
            seen_twice.add(sid)
        else:
            first[sid] = o
        sup = o.get("supersedes")
        if isinstance(sup, str):
            superseded.add(sup)
    for sid in seen_twice:
        findings.add((irel, sid, "duplicate_id", "the index holds this id on more than one line"))
    # reader_off_list: a private line whose model the config does not list
    for o in lines:
        kind, locator = o.get("kind"), o.get("locator")
        public = (kind != "session" and isinstance(locator, str) and o.get("class") == "public"
                  and any(fnmatch.fnmatchcase(locator, p) for p in cfg["public_locators"]))
        if not public and o.get("model") not in cfg["private_models"]:
            findings.add((irel, o["id"], "reader_off_list", "the reading model is not in private_models"))
    # the captured files against the first line of each id
    by_id = {}
    for sid, rel in captured_files(repo):
        by_id.setdefault(sid, []).append(rel)
    rows = []
    for sid in sorted(first):
        paths = by_id.get(sid, [])
        want = first[sid].get("sha256")
        if not paths:
            rows.append({"id": sid, "state": "not_here"})
            continue
        state = "ok"
        for rel in paths:
            data = read_file(os.path.join(repo, rel))
            if data is None or sha_bytes(data) != want:
                state = "changed"
                findings.add((rel, sid, "hash_mismatch", "the captured bytes differ from the pinned sha256"))
        rows.append({"id": sid, "state": state})
    # cites in the design docs, the decisions and the people file
    cite_files = (direct_files(repo, "docs/design", ".md") + direct_files(repo, "docs/decisions")
                  + direct_files(repo, ".truth/design-cos"))
    counts = {}
    for rel in cite_files:
        data = read_file(os.path.join(repo, rel))
        if data is None:
            continue
        text = data.decode("utf-8", "replace")
        for m in CITE_RE.finditer(text):
            sid = m.group(1)
            a = int(m.group(2))
            b = int(m.group(3)) if m.group(3) is not None else a
            lineno = text.count("\n", 0, m.start()) + 1
            if sid not in first:
                findings.add((rel, sid, "unknown_source", "no index line holds this id"))
            if a < 1 or a > b:
                findings.add((rel, sid, "range_past_end", "the cited line range is empty or reversed"))
            elif sid in first and by_id.get(sid):
                if sid not in counts:
                    cap = read_file(os.path.join(repo, by_id[sid][0]))
                    counts[sid] = count_lines(cap) if cap is not None else None
                if counts[sid] is not None and b > counts[sid]:
                    findings.add((rel, sid, "range_past_end", "the cited line range runs past the captured file"))
            if sid in superseded:
                notes.append((rel, sid, "may_be_stale",
                              "line %d cites a source that a later pin replaced" % lineno))
    to_list = lambda s: [{"file": f, "id": i, "code": c, "detail": d} for f, i, c, d in sorted(s, key=lambda t: t[:3] + (t[3],))]
    return to_list(findings), to_list(notes), rows


# ---------------------------------------------------------------- the rounds and privacy groups
ANSWER_BLOCK_RE = re.compile(r"^### (A-r\d{2,}-\d{2,})(?:\s|$)")
RSN_BLOCK_RE = re.compile(r"^### (RSN-\d+)(?:\s|$)")
ANSWERS_FILE_RE = re.compile(r"r(\d{2,})-answers\.md")


def rs_words(text):
    return re.findall(r"[^\W_]+", text.casefold())


def rs_list(obj, key):
    v = obj.get(key) if isinstance(obj, dict) else None
    return v if isinstance(v, list) else []


def check_rounds(repo, cfg, slug):
    """The rounds group (R-DDS-25 to R-DDS-28): a change with no cause, a predict question from a private source, and
    an element, picture or open conflict that no match covers and no live question in the latest round reaches."""
    findings = []

    def add(rel, ident, code, detail):
        findings.append({"file": rel, "id": ident, "code": code, "detail": detail})

    rounds = rs_rounds(repo, slug)
    if not rounds:
        return [], [], []
    rows = rs_source_rows(repo, cfg)
    for _n, rel, o in rounds:
        if o is None:
            add(rel, "file", "round_corrupt", "the file is not a round object of the round schema")
            continue
        for c in rs_list(o, "changes"):
            if isinstance(c, dict) and not c.get("cause"):
                add(rel, str(c.get("id")), "change_no_cause", "the change names no cause")
        for q in rs_list(o, "questions"):
            if isinstance(q, dict) and q.get("kind") == "predict":
                for s in rs_list(q, "from"):
                    row = rows.get(s) if isinstance(s, str) else None
                    if row is not None and not rs_source_public(cfg, row[0]):
                        add(rel, str(q.get("id")), "predict_private", "a predict question draws on a private source")
    good = [t for t in rounds if t[2] is not None]
    if not good:
        return sorted(findings, key=lambda e: (e["file"], e["id"], e["code"])), [], []
    _n, lrel, latest = good[-1]
    snap = rs_snapshot(repo, cfg, slug)
    matches = rs_matches(rounds)
    answers = [a for a in rs_list(latest, "answers") if isinstance(a, dict)]
    grades = [g for g in rs_list(latest, "grades") if isinstance(g, dict)]
    live = set()
    for q in rs_list(latest, "questions"):
        if not isinstance(q, dict) or not isinstance(q.get("target"), str):
            continue
        mine = [a for a in answers if a.get("question") == q.get("id")]
        returned = False
        if mine:
            g = [x for x in grades if x.get("answer") == mine[-1].get("id")]
            returned = bool(g) and g[-1].get("grade") == "copied"
        if not returned:
            live.add(q["target"])
    for eid, h in sorted(snap["elements"].items()):
        if (eid, h) not in matches and eid not in live:
            add(lrel, eid, "coverage_gap", "the element has no match at its current text and no question in the latest round")
    for pid, h in sorted(snap["pictures"].items()):
        if (pid, h) not in matches and pid not in live:
            add(lrel, pid, "coverage_gap", "the picture has no match at its current bytes and no question in the latest round")
    for cid, _entries in rs_open_conflicts(repo, slug):
        if cid not in live:
            add(lrel, cid, "coverage_gap", "the open conflict has no question in the latest round")
    findings.sort(key=lambda e: (e["file"], e["id"], e["code"]))
    return findings, [], []


def rs_not_here_id(iid):
    m = re.fullmatch(r"(A-r\d{2,})-\d{2,}", iid)
    return m.group(1) if m else iid


def check_privacy(repo, cfg, slug):
    """The privacy group (R-DDS-11, R-DDS-12): the class of every stored call re-derived from its inputs, the input
    hashes compared with the bytes now on disk, and a scan of the committed files for a run of leak_words words of
    a private file. Returns (findings, notes, counts)."""
    findings, notes = [], []
    seen = set()

    def add(into, rel, ident, code, detail):
        into.append({"file": rel, "id": ident, "code": code, "detail": detail})

    def absent(ident, rel, detail):
        if ident not in seen:
            seen.add(ident)
            add(notes, rel, ident, "not_here", detail)

    private_models = set(cfg["private_models"])
    rounds = rs_rounds(repo, slug)
    answers_expected = set()
    last_read = {}  # input id -> the last round whose calls read it; an earlier round's read is history
    for n, _rel, o in rounds:
        if o is None:
            continue
        for c in rs_list(o, "calls"):
            for i in (rs_list(c, "inputs") if isinstance(c, dict) else []):
                if isinstance(i, dict) and isinstance(i.get("id"), str):
                    last_read[i["id"]] = max(n, last_read.get(i["id"], n))
    for n, rel, o in rounds:
        if o is None:
            continue
        if rs_list(o, "answers"):
            answers_expected.add(n)
        for k, c in enumerate(rs_list(o, "calls"), 1):
            if not isinstance(c, dict):
                continue
            cid = "%d:%d" % (n, k)
            inputs = [i for i in rs_list(c, "inputs") if isinstance(i, dict) and isinstance(i.get("id"), str)]
            if not inputs:
                add(findings, rel, cid, "call_no_inputs", "the call lists no input")
            derived = "public"
            for inp in inputs:
                iid = inp["id"]
                got = rs_input(repo, cfg, slug, iid)
                if got is None:
                    if rs_inherent_private(iid):
                        derived = "private"
                    absent(rs_not_here_id(iid), rel, "the input is not here to read")
                    continue
                cls, sha, present = got
                if cls == "private":
                    derived = "private"
                if not present:
                    absent(rs_not_here_id(iid), rel, "the input file is not here to read")
                    continue
                # Reading, not stated in the claims (C-DDS-19 against row 49c): the hash of an input counts in the
                # last round whose calls read it. After an edit and a later round that read the input again, the
                # earlier round's stored hash is history, not a leak signal, so it gives no input_hash_differs;
                # the later round's hash still has to equal the bytes on disk.
                if inp.get("sha256") != sha and last_read.get(iid, n) == n:
                    add(findings, rel, iid, "input_hash_differs", "the bytes of the input differ from the stored hash (call " + cid + ")")
            if c.get("owner_graded") is True:
                add(notes, rel, cid, "owner_graded", "the owner judged this call, no model did")
            elif derived == "private" and c.get("model") not in private_models:
                add(findings, rel, cid, "class_model_mismatch",
                    "the inputs make the call private, and its model is not on private_models")

    # which element each answer answered, and that element's words now
    answer_target = {}
    for _n, _rel, o in rounds:
        if o is None:
            continue
        qt = dict((q.get("id"), q.get("target")) for q in rs_list(o, "questions") if isinstance(q, dict))
        for a in rs_list(o, "answers"):
            if isinstance(a, dict) and isinstance(a.get("id"), str):
                answer_target[a["id"]] = qt.get(a.get("question"))
    element_words = dict((i, rs_words("\n".join(l))) for i, l in rs_element_blocks(
        rs_text(repo, "docs/design/" + slug + "-design.md")).items())

    # the leak scan
    n_words = cfg["leak_words"]
    units = []
    scanned = skipped = 0
    captured = {}
    for sid, rel in captured_files(repo):
        captured.setdefault(sid, rel)
    for sid, (row, _ln) in sorted(rs_source_rows(repo, cfg).items()):
        if rs_source_public(cfg, row):
            continue
        data = rs_read(os.path.join(repo, captured[sid])) if sid in captured else None
        if data is None:
            skipped += 1
            absent(sid, CAPTURED_REL, "the private capture is not here to scan against")
            continue
        scanned += 1
        units.append((sid, rs_words(data.decode("utf-8", "replace")), set()))
    if not cfg["commit_register"]:
        data = rs_read(os.path.join(repo, rs_people_rel(cfg, slug)))
        if data is not None:
            scanned += 1
            units.append(("REGISTER", rs_words(data.decode("utf-8", "replace")), set()))
        elif os.path.isfile(os.path.join(repo, "docs/decisions/" + slug + "-cos-index.jsonl")):
            # the register was opened, and its gitignored people file is not here now
            skipped += 1
            absent("REGISTER", rs_people_rel(cfg, slug), "the people file is not here to scan against")
    reasons = rs_read(os.path.join(repo, ".truth/design-cos/" + slug + "-reasons.md"))
    if reasons is not None:
        scanned += 1
        for ident, lines in rs_md_blocks(reasons.decode("utf-8", "replace"), RSN_BLOCK_RE, 3).items():
            units.append((ident, rs_words("\n".join(lines)), set()))
    for rel in tree_files(repo, ".truth/design-rounds"):
        m = ANSWERS_FILE_RE.fullmatch(rel.rsplit("/", 1)[-1])
        if not m or cfg["commit_answers"]:
            continue
        data = rs_read(os.path.join(repo, rel))
        if data is not None:
            scanned += 1
            # an answer that repeats the text of the element it answers holds nothing private: that text is committed
            # already, so a run it shares with its element is a copy (R-DDS-31), not a leak
            text = data.decode("utf-8", "replace")
            ident = "A-r" + m.group(1)
            blocks = rs_md_blocks(text, ANSWER_BLOCK_RE, 3)
            if not blocks:
                units.append((ident, rs_words(text), set()))
            for aid, lines in blocks.items():
                target = answer_target.get(aid)
                own = element_words.get(target) if target else None
                units.append((ident, rs_words("\n".join(lines)), own or set()))
    if not cfg["commit_answers"]:
        for n in sorted(answers_expected):
            if not os.path.isfile(os.path.join(repo, ".truth/design-rounds/r%02d-answers.md" % n)):
                skipped += 1
                absent("A-r%02d" % n, ".truth/design-rounds", "the answers file is not here to scan against")

    grams = []
    for ident, ws, own in units:
        g = set(" ".join(ws[i:i + n_words]) for i in range(len(ws) - n_words + 1))
        if own:
            g -= set(" ".join(own[i:i + n_words]) for i in range(len(own) - n_words + 1))
        grams.append((ident, g))
    committed = set(direct_files(repo, "docs/design", ".md") + direct_files(repo, "docs/design", ".json")
                    + tree_files(repo, "docs/design/rounds") + tree_files(repo, "docs/design/review")
                    + tree_files(repo, "docs/decisions"))
    irel = index_rel(cfg)
    if os.path.isfile(os.path.join(repo, irel)):
        committed.add(irel)
    texts = {}
    for rel in sorted(committed):
        data = rs_read(os.path.join(repo, rel))
        if data is not None:
            texts[rel] = data
    page = page_bytes(repo, cfg)
    if page is not None:
        texts[cfg["page"].replace("\\", "/")] = page
    for rel in sorted(texts):
        ws = rs_words(texts[rel].decode("utf-8", "replace"))
        if len(ws) < n_words:
            continue
        have = set(" ".join(ws[i:i + n_words]) for i in range(len(ws) - n_words + 1))
        hit = set()
        for ident, g in grams:
            if g & have and ident not in hit:
                hit.add(ident)
                add(findings, rel, ident, "leaked_run",
                    "a run of %d or more words of %s appears in this file" % (n_words, ident))
    key = lambda e: (e["file"], e["id"], e["code"])
    findings.sort(key=key)
    return findings, notes, {"scanned": scanned, "skipped": skipped}


# ---------------------------------------------------------------- the register group
WAIVED_RE = re.compile(r"waived: ([0-9a-f]{64}) (\S+)#(RSN-[0-9]{2,})")
REF_RE = re.compile(r"([0-9a-f]{64}) (\S+)#(RSN-[0-9]{2,})")
ELEMENT_HEAD_RE = re.compile(r"^#### (E-[A-Z0-9]+-[0-9]{2,}) · ")
QUANT_WORDS = ("every", "all", "always", "never", "no")


def text_of(repo, rel):
    raw = read_file(os.path.join(repo, rel))
    if raw is None or not os.path.isfile(os.path.join(repo, rel)):
        return ""
    return raw.decode("utf-8", "replace")


def jsonl_objs(text):
    out = []
    for ln in text.split("\n"):
        if not ln.strip():
            continue
        try:
            o = json.loads(ln)
        except ValueError:
            continue
        if isinstance(o, dict):
            out.append(o)
    return out


def md_blocks(text, ident_re, top):
    """{id: lines} of the blocks whose heading matches ident_re; a block ends before the next heading of level
    1 to `top`."""
    lines = text.split("\n")
    out = {}
    heading = re.compile(r"^#{1,%d}\s" % top)
    for i, ln in enumerate(lines):
        m = ident_re.match(ln)
        if m:
            end = len(lines)
            for j in range(i + 1, len(lines)):
                if heading.match(lines[j]):
                    end = j
                    break
            out.setdefault(m.group(1), lines[i:end])
    return out


def line_value(lines, name):
    for ln in lines:
        if ln.startswith(name + ":"):
            return ln.split(":", 1)[1].strip()
    return None


def id_list(value):
    return re.findall(r"[A-Z][A-Za-z0-9]*(?:-[A-Za-z0-9]+)+", value or "")


def reason_hashes(text, ident):
    """The block hashes (trailing blanks dropped, and kept) of the RSN block, or None."""
    blocks = md_blocks(text, re.compile(r"^### (RSN-\d+)(?:\s|$)"), 3)
    lines = blocks.get(ident)
    if lines is None:
        return None
    kept = sha_bytes("\n".join(lines).encode("utf-8"))
    trimmed = list(lines)
    while trimmed and not trimmed[-1].strip():
        trimmed.pop()
    return {sha_bytes("\n".join(trimmed).encode("utf-8")), kept}


def valid_reference(repo, slug, text):
    """True when text reads `<hash> .truth/design-cos/<slug>-reasons.md#RSN-NN` and the hash equals a block hash
    of that RSN block on disk."""
    m = REF_RE.fullmatch(text) if isinstance(text, str) else None
    if not m:
        return False
    reasons_rel = ".truth/design-cos/" + slug + "-reasons.md"
    if m.group(2) != reasons_rel:
        return False
    hashes = reason_hashes(text_of(repo, reasons_rel), m.group(3))
    return hashes is not None and m.group(1) in hashes


def valid_waiver(repo, slug, text):
    if not isinstance(text, str) or not WAIVED_RE.fullmatch(text):
        return False
    return valid_reference(repo, slug, text[len("waived: "):])


def element_blocks(text, dups=None):
    """{id: lines} of the element blocks of a design doc: a heading `#### E-…-NN · ` outside a code fence, up to the
    line before the next h1 to h4 heading outside a code fence. Lines inside a code fence (and the fence lines) are
    left out of the returned lines, so fenced text never reads as one of the element's labels. A fence opens with
    ``` or ~~~ and closes with the same mark. The first block of an id is kept; a later block of the same id is
    appended to `dups` when that list is given."""
    lines = text.split("\n")
    fenced = []
    mark = None
    for ln in lines:
        stripped = ln.lstrip()
        if mark is None and (stripped.startswith("```") or stripped.startswith("~~~")):
            mark = stripped[:3]
            fenced.append(True)  # the fence line itself never counts
        elif mark is not None and stripped.startswith(mark):
            mark = None
            fenced.append(True)
        else:
            fenced.append(mark is not None)
    out = {}
    heading = re.compile(r"^#{1,4}\s")
    for i, ln in enumerate(lines):
        m = None if fenced[i] else ELEMENT_HEAD_RE.match(ln)
        if m:
            end = len(lines)
            for j in range(i + 1, len(lines)):
                if not fenced[j] and heading.match(lines[j]):
                    end = j
                    break
            if m.group(1) in out:
                if dups is not None and m.group(1) not in dups:
                    dups.append(m.group(1))
            else:
                out[m.group(1)] = [lines[k] for k in range(i, end) if not fenced[k]]
    return out


def check_register(repo, cfg, slug):
    """Findings and notes of the register group. Each item reads {file, id, code, detail}."""
    findings, notes = [], []

    def add(into, rel, ident, code, detail):
        into.append({"file": rel, "id": ident, "code": code, "detail": detail})

    cos_rel = "docs/decisions/" + slug + "-cos-index.jsonl"
    dec_rel = "docs/decisions/" + slug + "-decisions.md"
    dim_rel = "docs/decisions/" + slug + "-dimensions.jsonl"
    ppl_rel = ("docs/decisions/" + slug + "-people.md") if cfg.get("commit_register") else (
        ".truth/design-cos/" + slug + "-people.md")
    # a register file that does not read cleanly never gives a clean result (claims 0.6: a corrupt input never gives ok)
    def strict(rel):
        raw = read_file(os.path.join(repo, rel))
        if raw is None or not os.path.isfile(os.path.join(repo, rel)):
            return ""
        try:
            return raw.decode("utf-8")
        except UnicodeDecodeError:
            add(findings, rel, "file", "register_corrupt", "the file is not UTF-8 text")
            return raw.decode("utf-8", "replace")

    cos_text = strict(cos_rel)
    index = []
    for ln in cos_text.split("\n"):
        if not ln.strip():
            continue
        try:
            o = json.loads(ln)
        except ValueError:
            o = None
        if isinstance(o, dict) and isinstance(o.get("id"), str):
            index.append(o)
        else:
            add(findings, cos_rel, "line", "register_corrupt", "an index line is not a JSON object with an id")
    dec_text = strict(dec_rel)
    decisions = md_blocks(dec_text, re.compile(r"^### (D-[A-Z0-9]+-\d{2,})(?:\s|$)"), 3)
    dim_text = strict(dim_rel)
    dims = []
    for ln in dim_text.split("\n"):
        if not ln.strip():
            continue
        try:
            o = json.loads(ln)
        except ValueError:
            o = None
        if isinstance(o, dict):
            dims.append(o)
        elif not ln.strip().startswith("waived"):
            add(findings, dim_rel, "line", "register_corrupt", "a dimensions line is neither a JSON object nor a waived line")
    people = md_blocks(strict(ppl_rel), re.compile(r"^### ((?:VAL|CON)-[A-Za-z0-9]+-\d{2,})(?:\s|$)"), 3)
    by_id = {o["id"]: o for o in index}

    placed = set()
    for lines in decisions.values():
        placed.update(id_list(line_value(lines, "Concerns")))

    for o in index:
        ident = o["id"]
        if ident.startswith("CON-ADV-"):
            if o.get("status") != "confirmed":
                add(notes, cos_rel, ident, "adv_unconfirmed", "the adversarial concern awaits the owner's confirm")
        if "park" in o:
            if not valid_reference(repo, slug, o["park"]):
                add(findings, cos_rel, ident, "park_no_reason", "the park key holds no reason reference that resolves")
        if ident.startswith("CON-") and not ident.startswith("CON-ADV-"):
            if ident not in placed and "park" not in o:
                add(findings, cos_rel, ident, "concern_unplaced", "no decision names this concern and it is not parked")

    for ident, lines in decisions.items():
        concerns = id_list(line_value(lines, "Concerns"))
        if not concerns or any(c not in by_id or by_id[c].get("layer") != "L2" for c in concerns):
            add(findings, dec_rel, ident, "decision_no_concern", "the decision names no concern, or names one that is not in the register")
        intent = line_value(lines, "Intent") or ""
        words = set(w.casefold() for w in re.findall(r"[^\W_]+", intent))
        if not any(q in words for q in QUANT_WORDS):
            add(notes, dec_rel, ident, "advice_no_quantifier", "the intent holds none of every, all, always, never, no")

    # the conflict entries (R-DDS-23, R-DDS-24): an open entry blocks ready; a moved status needs the owner's act
    cfl_rel = "docs/decisions/" + slug + "-conflicts.md"
    cfl_text = strict(cfl_rel)
    conflicts = md_blocks(cfl_text, re.compile(r"^### (CFL-\d{2,})(?:\s|$)"), 3)
    src = {}
    try:
        for o in read_index(os.path.join(repo, index_rel(cfg))):
            src.setdefault(o["id"], o)
    except Usage:
        src = {}  # an unreadable source index shows in the sources group; here no cite resolves
    owner = cfg["owner"]
    for ident, lines in conflicts.items():
        # fail closed: one status line, and one line of each label the act leaves
        labels = {}
        for ln in lines:
            for lab in ("status", "act", "reason", "cite", "agreed"):
                if ln.startswith(lab + ":"):
                    labels[lab] = labels.get(lab, 0) + 1
        status = line_value(lines, "status")
        if labels.get("status", 0) == 1 and status == "open":
            add(findings, cfl_rel, ident, "conflict_open", "the conflict entry has status open")
            continue
        want = {"for-review": ("send",), "owner-decided": ("value-wins", "new-intent", "park"),
                "stakeholders-agreed": ("send",)}.get(status)
        ok = want is not None and all(n == 1 for n in labels.values())
        if ok:
            ok = (line_value(lines, "act") in want
                  and valid_reference(repo, slug, line_value(lines, "reason") or ""))
        if ok:
            # the owner's act cites the owner's own session
            cm = CITE_RE.fullmatch(line_value(lines, "cite") or "")
            line = src.get(cm.group(1)) if cm else None
            ok = (line is not None and line.get("kind") == "session"
                  and re.fullmatch(r"session:" + re.escape(owner) + r"-\d{2,}", str(line.get("locator", ""))) is not None)
        if ok and status == "stakeholders-agreed":
            # one transcript source for each named person, and at least one source (one per named person when people are named)
            sids = []
            for a in CITE_RE.findall(line_value(lines, "agreed") or ""):
                if a[0] not in sids:
                    sids.append(a[0])
            ok = all(src.get(s, {}).get("kind") == "transcript" for s in sids)
            people = []
            for ln in lines:
                pm = re.match(r"^(\S+) \(([^)]*)\) protects:", ln)
                if pm and pm.group(2) not in ("", "-", "adv", owner) and pm.group(2) not in people:
                    people.append(pm.group(2))
            if ok:
                ok = len(sids) >= max(1, len(people))
        if not ok:
            add(findings, cfl_rel, ident, "status_no_act",
                "the status " + str(status) + " has no owner act with a reason and a cite behind it")

    # the pairs a conflict-reader call listed (R-DDS-24): each needs a CFL entry that names both ids
    named = [set(re.findall(r"[A-Za-z][A-Za-z0-9]*(?:-[A-Za-z0-9]+)+", line_value(lines, "entries") or ""))
             for lines in conflicts.values()]
    readers = md_blocks(cfl_text, re.compile(r"^### (RDR-\d{2,}-\d{2,})(?:\s|$)"), 3)
    for lines in readers.values():
        for ln in lines:
            if ln.startswith("pair:"):
                pair = ln.split(":", 1)[1].strip()
                ids = [x.strip() for x in pair.split(",")]
                if not any(all(i in n for i in ids) for n in named):
                    add(findings, cfl_rel, pair, "conflict_missing",
                        "the conflict reader listed this pair and no conflict entry names both ids")

    open_decisions = set(i for i, lines in decisions.items() if "Open" in lines)
    # only the element blocks of docs/design/<slug>-design.md count (C-DDS-34's element rule)
    design_rel = "docs/design/" + slug + "-design.md"
    elements = element_blocks(text_of(repo, design_rel))
    seen_open = set()
    for eid, lines in elements.items():
        for ln in lines:
            if ln.startswith("Cites:"):
                for d in id_list(ln.split(":", 1)[1]):
                    if d in open_decisions and d not in seen_open:
                        seen_open.add(d)
                        add(findings, design_rel, d, "decision_open_cited",
                            "a design element cites a decision the owner has not confirmed")
    for eid, lines in elements.items():
        proposed = False
        for d in id_list(line_value(lines, "Cites")):
            dlines = decisions.get(d)
            if dlines is None:
                continue
            vals = set(id_list(line_value(dlines, "Values")))
            for c in id_list(line_value(dlines, "Concerns")):
                blk = people.get(c)
                if blk is not None:
                    vals.update(id_list(line_value(blk, "value")))
            for v in vals:
                if v in by_id and by_id[v].get("status") == "proposed" and v.startswith("VAL-"):
                    proposed = True
        if proposed:
            add(notes, design_rel, eid, "built_on_proposed", "this element rests on a value the person has not confirmed")

    # the dimension gate
    cons = sum(1 for o in index if o["id"].startswith("CON-"))
    required = any(o.get("require") is True for o in dims)
    trig = cfg.get("dim_trigger", 3)
    # 0 and "off" turn the count trigger off (R-DDS-18); only `dim require` turns the gate on then
    on = required or (isinstance(trig, int) and not isinstance(trig, bool) and trig >= 1 and cons > trig)
    valid_dim = any(isinstance(o.get("object"), str) and o["object"].strip() and isinstance(o.get("property"), str)
                    and o["property"].strip() for o in dims)
    # every waived entry: a JSON `waived` value of any type, or a raw (non-JSON) line that starts with `waived`
    waived = [o["waived"] for o in dims if "waived" in o]
    for ln in dim_text.split("\n"):
        s = ln.strip()
        if s.startswith("waived"):
            waived.append(s)
    good = [valid_waiver(repo, slug, w) for w in waived]
    ok_waive = any(good)
    if not all(good):
        add(findings, dim_rel, "waived", "waiver_invalid",
            "a waived entry holds no reason reference that resolves (a hash and the reasons file location)")
    if on and not valid_dim and not ok_waive:
        add(findings, dim_rel, "dimensions", "dimensions_missing", "the dimension gate is on and no dimension or valid waiver exists")
    if (trig == 0 or trig == "off") and not ok_waive:
        add(findings, dim_rel, "dim_trigger", "trigger_off_unwaived", "the trigger is off or zero and no valid waiver stands")

    prev = 0
    for o in dims:
        if "round" in o and isinstance(o.get("id"), str) and o["id"].startswith("RND-"):
            d, a, e = o.get("dims"), o.get("adv"), o.get("escapes")
            if all(isinstance(x, int) and not isinstance(x, bool) for x in (d, a, e)):
                if (d + a) - prev < e:
                    add(findings, dim_rel, o["id"], "escape_unrecorded", "fewer new dimensions or adversarial concerns than escapes")
                prev = d + a
    return findings, notes, []


# ---------------------------------------------------------------- the elements group
ELEMENT_LABELS = ("Cites", "Intent", "Decision", "Why this one", "What the other costs", "What this one costs",
                  "Confirms (draft)")
DECISION_ID_RE = re.compile(r"(?<![A-Za-z0-9-])D-[A-Z0-9]+-\d{2,}(?![A-Za-z0-9-])")
NOT_ASKED_RE = re.compile(r"not asked: (\S+) (.+)")


def signs_element(stakeholder, eid):
    signs = stakeholder.get("signs")
    return signs == "all" or (isinstance(signs, list) and eid in signs)


def check_elements(repo, cfg, slug):
    """Findings of the elements group (R-DDS-21, R-DDS-22): the element blocks of docs/design/<slug>-design.md
    against the decisions file, the cos index and the config. Each item reads {file, id, code, detail}."""
    design_rel = "docs/design/" + slug + "-design.md"
    dec_rel = "docs/decisions/" + slug + "-decisions.md"
    cos_rel = "docs/decisions/" + slug + "-cos-index.jsonl"
    findings = []

    def add(ident, code, detail):
        findings.append({"file": design_rel, "id": ident, "code": code, "detail": detail})

    dups = []
    elements = element_blocks(text_of(repo, design_rel), dups)
    if not elements:
        add("design", "no_elements", "the design doc holds no element block")
        return findings, [], []
    decisions = md_blocks(text_of(repo, dec_rel), re.compile(r"^### (D-[A-Z0-9]+-\d{2,})(?:\s|$)"), 3)
    by_id = {}
    for o in jsonl_objs(text_of(repo, cos_rel)):
        if isinstance(o.get("id"), str) and o["id"] not in by_id:
            by_id[o["id"]] = o
    known = [cfg["owner"]] + [s["handle"] for s in cfg["stakeholders"]]
    for eid in dups:
        add(eid, "element_duplicate", "the design doc holds two element blocks with this id")
    for eid in sorted(elements):
        lines = elements[eid]
        none_ok = False
        for ln in lines:
            if ln.startswith("none: ") and valid_reference(repo, slug, ln[len("none: "):]):
                none_ok = True
        for label in ELEMENT_LABELS:
            # a valid `none:` line takes the place of the Confirms (draft) line (R-DDS-22)
            if label == "Confirms (draft)" and none_ok:
                continue
            if line_value(lines, label) is None:
                add(eid, "label_missing", "no line of the block starts with " + label + ":")
        cites = line_value(lines, "Cites")
        cited = DECISION_ID_RE.findall(cites) if cites is not None else []
        if cites is not None and not cited:
            add(eid, "no_decision_cited", "the Cites line names no decision")
        reached = []
        found_any = False
        for d in dict.fromkeys(cited):
            blk = decisions.get(d)
            if blk is None:
                add(eid, "decision_unknown", "the decisions file holds no record of " + d)
                continue
            found_any = True
            if "Open" in blk:
                add(eid, "decision_open", "the cited decision " + d + " is still Open")
            for c in id_list(line_value(blk, "Concerns")):
                if c in by_id and by_id[c].get("layer") == "L2" and c not in reached:
                    reached.append(c)
        if found_any and not reached:
            add(eid, "chain_no_concern", "the cited decisions reach no concern in the register")
        people = []
        for c in reached:
            h = by_id[c].get("handle")
            if isinstance(h, str) and h != "adv" and h not in people:
                people.append(h)
        excused = set()
        for ln in lines:
            m = NOT_ASKED_RE.fullmatch(ln)
            if m and valid_reference(repo, slug, m.group(2)):
                excused.add(m.group(1))
        confirms = line_value(lines, "Confirms (draft)")
        handles = []
        if confirms is None:
            if not none_ok:
                add(eid, "confirms_missing", "the block holds no Confirms (draft) line and no valid none line")
        else:
            handles = [h.strip() for h in confirms.split(",") if h.strip()]
            for h in dict.fromkeys(handles):
                if h not in known:
                    add(eid, "confirms_handle_unknown", "the Confirms line names " + h + ", a handle the config does not hold")
            for h in people:
                if h not in handles and h not in excused:
                    add(eid, "confirms_omits_person", "the Confirms line leaves out " + h + ", who the chain reaches")
        signers = set(h for h in handles if h in known)
        signers.update(s["handle"] for s in cfg["stakeholders"] if signs_element(s, eid))
        if not signers:
            add(eid, "no_required_signer", "no Confirms handle and no stakeholder whose signs holds all or this element")
    return findings, [], []


# ---------------------------------------------------------------- the result file
def result_path(repo, slug):
    return os.path.join(repo, ".truth", "design-checks", slug + ".json")


def read_result(repo, slug):
    """The stored groups of a valid result file: {name: {ok, fingerprint, findings: [[code, id]]}}. Corrupt or
    foreign reads empty."""
    return rs_result(repo, slug)


def group_closed(repo, cfg, slug, group):
    """The step-gate reader: a group counts closed when the result file holds it ok with the fingerprint
    the bytes on disk give now."""
    g = read_result(repo, slug).get(group)
    return bool(g and g["ok"] and g["fingerprint"] == fingerprint(repo, cfg, group))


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


def stored_privacy_counts(repo, slug):
    """{scanned, skipped} of the stored privacy group when both are whole numbers, else {}."""
    raw = rs_read(result_path(repo, slug))
    try:
        obj = json.loads(raw.decode("utf-8")) if raw is not None else None
        g = obj["groups"]["privacy"]
        if (isinstance(g["scanned"], int) and not isinstance(g["scanned"], bool)
                and isinstance(g["skipped"], int) and not isinstance(g["skipped"], bool)):
            return {"scanned": g["scanned"], "skipped": g["skipped"]}
    except (ValueError, UnicodeDecodeError, KeyError, TypeError):
        pass
    return {}


def write_result(repo, slug, ran):
    """Merge the groups that ran into the stored ones and write the file atomically. ran: {name: {ok, fingerprint}}."""
    import datetime
    groups = read_result(repo, slug)
    if "privacy" in groups and "privacy" not in ran:
        # the shared reader keeps four members of a group; the leak-scan counts of a stored privacy group stay with it
        counts = stored_privacy_counts(repo, slug)
        if counts:
            groups["privacy"].update(counts)
    groups.update(ran)
    now = datetime.datetime.now().astimezone().replace(microsecond=0)
    body = {"schema": RESULT_SCHEMA, "at": now.isoformat(),
            "groups": {k: groups[k] for k in sorted(groups)}}
    ensure_gitignore(repo)
    path = result_path(repo, slug)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    tmp = path + ".tmp-%d" % os.getpid()
    try:
        with open(tmp, "wb") as fh:
            fh.write((json.dumps(body, sort_keys=True) + "\n").encode("utf-8"))
        os.replace(tmp, path)
    finally:
        if os.path.lexists(tmp):
            os.unlink(tmp)


# ---------------------------------------------------------------- modes
def run_groups(repo, cfg, slug, names):
    findings, notes, rows = [], [], []
    extra = {}
    ran = {}
    for name in names:
        if name == "sources":
            f, n, r = check_sources(repo, cfg)
            rows = r
        elif name == "register":
            f, n, r = check_register(repo, cfg, slug)
        elif name == "elements":
            f, n, r = check_elements(repo, cfg, slug)
        elif name == "rounds":
            f, n, r = check_rounds(repo, cfg, slug)
        else:
            f, n, r = check_privacy(repo, cfg, slug)
            extra.update(r)
        findings += f
        notes += n
        ran[name] = {"ok": not f, "fingerprint": fingerprint(repo, cfg, name),
                     "findings": sorted([e["code"], e["id"]] for e in f)}
        if name == "register":
            ran[name]["core"], ran[name]["design"] = rs_register_parts(repo, cfg)
        if name == "privacy":
            ran[name]["scanned"], ran[name]["skipped"] = r["scanned"], r["skipped"]
    write_result(repo, slug, ran)
    key = lambda e: (e["file"], e["id"], e["code"])
    findings.sort(key=key)
    notes.sort(key=key)
    code = 1 if findings else 0
    ans = {"ok": code == 0, "exit": code, "findings": findings, "notes": notes, "rows": rows}
    ans.update(extra)
    return code, ans


def python3_path():
    import shutil
    exe = sys.executable
    if exe and PY3_RE.match(os.path.basename(exe)):
        return exe
    found = shutil.which("python3")
    if not found:
        raise Usage("no python3 on the path to run the checker")
    return found


def gate_sources(repo, cfg, slug):
    import subprocess
    repo = os.path.abspath(repo)  # the driver runs with cwd=repo, so a relative path would resolve twice
    if not cfg["ledger"]:
        raise Usage("design-docs.toml: --gate needs ledger = true in the config")
    inputs = direct_files(repo, "docs/design", ".md")
    irel = index_rel(cfg)
    if os.path.isfile(os.path.join(repo, irel)):
        inputs.append(irel)
    inputs += [rel for _, rel in captured_files(repo)]
    if not inputs:
        raise Usage("nothing to gate: no design doc, index or captured file")
    py = python3_path()
    driver = os.path.join(repo, cfg["pipeline_scripts"], "gate_phase.py")
    me = os.path.join(os.path.dirname(os.path.abspath(__file__)), "design_check.py")
    argv = [py, "-I", driver, "--repo", repo, "--slug", slug, "--stage", "design-sources"]
    for rel in inputs:
        argv += ["--input", rel]
    argv += ["--", py, "-I", me, "--repo", repo, "--slug", slug, "--only", "sources"]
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
    if (not isinstance(ans, dict) or ans.get("exit") != proc.returncode
            or ans.get("ok") != (proc.returncode == 0)):
        raise Usage("the gate driver answer does not match its exit code")
    chk = ans.get("checker")
    if isinstance(chk, dict):
        chk.pop("seconds", None)  # a wall-clock reading: two runs on the same bytes must print one Answer
    return proc.returncode, ans


# ---------------------------------------------------------------- the signoff gate (R-DDS-41)
class Refuse(Exception):
    """A refusal that reads as an exit 1 Answer."""

    def __init__(self, code, detail, finding=None):
        Exception.__init__(self, detail)
        self.code, self.detail, self.finding = code, detail, finding


def so_finding(rel, ident, code, detail):
    return {"file": rel, "id": ident, "code": code, "detail": detail}


def log_rel_of(slug):
    return "docs/design/review/%s-reviews.jsonl" % slug


def read_log(repo, slug):
    """[(line number from 1, object)] of the review log. A missing file holds none; a line that is not a JSON
    object is unreadable input."""
    out = []
    for n, ln in enumerate(text_of(repo, log_rel_of(slug)).split("\n"), 1):
        if not ln.strip():
            continue
        try:
            obj = json.loads(ln)
        except ValueError:
            raise Usage("the review log holds a line that is not JSON")
        if not isinstance(obj, dict):
            raise Usage("the review log holds a line that is not an object")
        out.append((n, obj))
    return out


def read_packets(repo, slug):
    """[{n, id, rel, obj}] of the packets that parse, in packet order."""
    out = []
    pat = re.compile(re.escape(slug) + r"-p(\d{2,})\.json")
    for rel in direct_files(repo, "docs/design/review", ".json"):
        m = pat.fullmatch(rel.rsplit("/", 1)[1])
        if not m:
            continue
        raw = read_file(os.path.join(repo, rel))
        try:
            obj = json.loads(raw.decode("utf-8")) if raw is not None else None
        except (ValueError, UnicodeDecodeError):
            continue
        if not isinstance(obj, dict) or not isinstance(obj.get("elements"), list):
            continue
        pid = obj.get("id") if isinstance(obj.get("id"), str) else "P-%s-%02d" % (slug, int(m.group(1)))
        out.append({"n": int(m.group(1)), "id": pid, "rel": rel, "obj": obj})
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


def first_decision_of(lines):
    m = DECISION_ID_RE.search(line_value(lines, "Cites") or "")
    return m.group(0) if m else None


def read_signoffs(repo, slug):
    """The signoff rows of the ledger file for this slug, in file order. A missing file holds none."""
    rows = []
    for ln in text_of(repo, ".truth/ledger.jsonl").split("\n"):
        try:
            o = json.loads(ln)
        except ValueError:
            continue
        if isinstance(o, dict) and o.get("op") == "signoff" and o.get("slug", slug) == slug:
            rows.append(o)
    return rows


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
        raise Refuse("ledger_failed", "%s for element %s" % (why, eid),
                     so_finding(".truth/ledger.jsonl", eid, "ledger_failed", why))
    return rid


def write_log_lines(repo, slug, lines):
    """Write the whole review log (one JSON object per line) atomically."""
    path = os.path.join(repo, log_rel_of(slug))
    os.makedirs(os.path.dirname(path), exist_ok=True)
    ensure_gitignore(repo)
    tmp = path + ".tmp-%d" % os.getpid()
    try:
        with open(tmp, "wb") as fh:
            fh.write(("\n".join(lines) + "\n").encode("utf-8"))
        os.replace(tmp, path)
    finally:
        if os.path.lexists(tmp):
            os.unlink(tmp)


def reopen_scan(repo, cfg, slug, write=True):
    """Write one reopened row and one reopen line for each element whose block changed since the latest packet that held
    it and whose latest verdict is a yes. The ids of the elements it reopened. With write False it writes nothing and
    returns the ids of the elements whose reopen stands due."""
    packets = read_packets(repo, slug)
    if not packets:
        return []
    blocks = rs_element_blocks(rs_text(repo, "docs/design/" + slug + "-design.md"))
    raws = [ln for ln in text_of(repo, log_rel_of(slug)).split("\n") if ln.strip()]
    objs = [o for _, o in read_log(repo, slug)]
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
            for o in objs:
                if o.get("element") != eid:
                    continue
                if o.get("kind") == "reply":
                    verdict = o.get("verdict")
                elif o.get("kind") == "reopen":
                    verdict = "no"
        if verdict != "yes":
            continue
        if not write:
            done.append(eid)
            continue
        rid = None
        if cfg["ledger"]:
            rid = ledger_signoff(repo, cfg, slug, eid, "reopened", (first_decision_of(lines) or eid) + ":reopened", "no")
            rows.append({"op": "signoff", "id": rid, "element_id": eid, "owner": "reopened", "verdict": "no"})
        obj = {"kind": "reopen", "element": eid, "old_hash": old, "new_hash": h, "ledger_row": rid}
        objs.append(obj)
        raws.append(json.dumps(obj, sort_keys=True))
        write_log_lines(repo, slug, raws)
        done.append(eid)
    return done


def so_signers(cfg, blocks):
    """{element id: sorted handles}: the Confirms (draft) handles the config knows plus each stakeholder who signs it."""
    known = set([cfg["owner"]] + [s["handle"] for s in cfg["stakeholders"]])
    out = {}
    for eid, lines in blocks.items():
        who = set(h.strip() for h in (line_value(lines, "Confirms (draft)") or "").split(",") if h.strip() in known)
        for st in cfg["stakeholders"]:
            if signs_element(st, eid):
                who.add(st["handle"])
        out[eid] = sorted(who)
    return out


def open_decisions_of(repo, slug):
    """[(file, id)] of the decision blocks that still hold a line that reads exactly Open."""
    rel = "docs/decisions/" + slug + "-decisions.md"
    out = []
    for ident, lines in md_blocks(text_of(repo, rel), re.compile(r"^### (D-[A-Z0-9]+-\d{2,})(?:\s|$)"), 3).items():
        if any(ln.strip() == "Open" for ln in lines):
            out.append((rel, ident))
    return out


def latest_yes(replies, handle):
    """True when the latest reply of this handle among the (packet, handle, verdict) tuples reads yes."""
    last = None
    for r in replies:
        if r[1] == handle:
            last = r[2]
    return last == "yes"


def signoff_gate(repo, cfg, slug, scan=True):
    """The Answer of DC --signoff: who has not said yes, and what else stands open. With scan False the reopen scan
    stays out (the caller has read it without writing)."""
    packets = read_packets(repo, slug)
    if not packets:
        raise Usage("no stakeholder review packet exists yet: run release first")
    rel_design = "docs/design/" + slug + "-design.md"
    try:
        if scan:
            reopen_scan(repo, cfg, slug)
    except Refuse as e:
        f = [e.finding] if e.finding else [so_finding(".truth/ledger.jsonl", "reopen", e.code, e.detail)]
        return 1, {"ok": False, "exit": 1, "missing": [], "findings": f}
    blocks = rs_element_blocks(rs_text(repo, rel_design))
    log = read_log(repo, slug)
    findings, missing = [], []
    if not blocks:
        findings.append(so_finding(rel_design, "elements", "no_elements", "the design doc holds no element block"))
    signers = so_signers(cfg, blocks)
    by_element = {}
    for _, o in log:
        if o.get("kind") == "reply":
            by_element.setdefault(o.get("element"), []).append((o.get("packet"), o.get("handle"), o.get("verdict")))
    for eid, lines in blocks.items():
        who = signers.get(eid, [])
        if not who:
            findings.append(so_finding(rel_design, eid, "no_required_signer",
                                       "no stakeholder confirms or signs this element"))
            continue
        h = rs_block_sha(lines)
        held = set(p["id"] for p in packets if packet_entry(p, eid)[0] is not None
                   and not packet_entry(p, eid)[1] and packet_entry(p, eid)[0].get("sha256") == h)
        mine = [r for r in by_element.get(eid, []) if r[0] in held]
        lacking = [x for x in who if not latest_yes(mine, x)]
        if lacking:
            missing.append({"element": eid, "handles": lacking,
                            "detail": "no yes on the current block of %s from %s" % (eid, ", ".join(lacking))})
    # an element that left the design doc needs a withdrawal every item signer has said yes to
    ever = []
    for p in packets:
        for e in p["obj"].get("elements") or []:
            if isinstance(e, dict) and isinstance(e.get("id"), str) and e["id"] not in ever:
                ever.append(e["id"])
    for eid in ever:
        if eid in blocks:
            continue
        cleared = False
        for p in packets:
            e, wd = packet_entry(p, eid)
            if e is None or not wd:
                continue
            who = [x for x in e.get("signers", []) if isinstance(x, str)]
            mine = [r for r in by_element.get(eid, []) if r[0] == p["id"]]
            if who and all(latest_yes(mine, x) for x in who):
                cleared = True
        if not cleared:
            findings.append(so_finding(rel_design, eid, "unwithdrawn_element",
                                       "the element left the design doc and no withdrawal of it is signed by every signer"))
    f, _, _ = check_register(repo, cfg, slug)
    findings += f
    for rel, ident in open_decisions_of(repo, slug):
        findings.append(so_finding(rel, ident, "decision_open", "the decision stands Open"))
    f, _, _ = check_sources(repo, cfg)
    findings += f
    if os.path.isfile(os.path.join(repo, ".truth", "ledger.jsonl")):
        rows = {}
        for r in read_signoffs(repo, slug):
            rows[str(r.get("id"))] = r
        lrel = log_rel_of(slug)
        for n, o in log:
            if o.get("ledger_row") is None or o.get("kind") not in ("reply", "reopen", "ledger"):
                continue
            row = rows.get(str(o.get("ledger_row")))
            want_owner = "reopened" if o.get("kind") == "reopen" else o.get("handle")
            want_verdict = "no" if o.get("kind") == "reopen" else o.get("verdict")
            if (row is None or row.get("element_id") != o.get("element") or row.get("owner") != want_owner
                    or row.get("verdict") != want_verdict):
                findings.append(so_finding(lrel, str(n), "ledger_row_mismatch",
                                           "line %d of the review log names a ledger row that does not match it" % n))
    findings.sort(key=lambda e: (e["file"], e["id"], e["code"]))
    code = 1 if (findings or missing) else 0
    return code, {"ok": code == 0, "exit": code, "missing": missing, "findings": findings}


# ---------------------------------------------------------------- the handoff (R-DDS-42, R-DDS-43, R-DDS-44)
HANDOFF_VERSION = 1
DASH_DATA_TAG = b'<script type="application/json" id="build-data">'


def manifest_rel_of(slug):
    return "docs/design/" + slug + "-design-handoff.json"


PAGE_NO_STRIP = "the page lacks exactly one marker pair with the begin marker first: it has no stripped page to hash"


def handoff_page(repo, cfg):
    """(member, ok) of the page for the handoff file. No page file gives (None, True). A page with exactly one marker
    pair, begin first, gives its path and the sha256 of its stripped page. Any other page has no stripped page and
    gives (None, False): a command that needs the page hash then exits 1 (claims section 0.1, page hash)."""
    raw = rs_read(os.path.join(repo, cfg["page"]))
    if raw is None:
        return None, True
    if raw.count(RS_MARK_BEGIN) == 1 and raw.count(RS_MARK_END) == 1:
        a = raw.index(RS_MARK_BEGIN) + len(RS_MARK_BEGIN)
        b = raw.index(RS_MARK_END)
        if a <= b:
            return {"path": cfg["page"], "sha256": rs_sha(raw[:a] + b"\n" + raw[b:])}, True
    return None, False


def handoff_manifest(repo, cfg, slug):
    """The handoff file as an object: ids, handles, hashes and locations only, one item per element (R-DDS-43). It
    reads the disk and writes nothing; the same inputs give the same object."""
    design_rel = "docs/design/" + slug + "-design.md"
    dec_rel = "docs/decisions/" + slug + "-decisions.md"
    cos_rel = "docs/decisions/" + slug + "-cos-index.jsonl"
    dim_rel = "docs/decisions/" + slug + "-dimensions.jsonl"
    cfl_rel = "docs/decisions/" + slug + "-conflicts.md"
    blocks = rs_element_blocks(rs_text(repo, design_rel))
    decisions = md_blocks(text_of(repo, dec_rel), re.compile(r"^### (D-[A-Z0-9]+-\d{2,})(?:\s|$)"), 3)
    index = [o for o in jsonl_objs(text_of(repo, cos_rel)) if isinstance(o.get("id"), str)]
    by_id = {}
    for o in index:
        by_id.setdefault(o["id"], o)
    packets = read_packets(repo, slug)
    replies = {}
    for n, o in read_log(repo, slug):
        if o.get("kind") == "reply":
            replies.setdefault(o.get("element"), []).append((n, o.get("packet"), o.get("handle"), o.get("verdict")))
    signers = so_signers(cfg, blocks)
    elements = []
    for eid in sorted(blocks):
        lines = blocks[eid]
        h = rs_block_sha(lines)
        cited = list(dict.fromkeys(DECISION_ID_RE.findall(line_value(lines, "Cites") or "")))
        reached = []
        for d in cited:
            for c in id_list(line_value(decisions.get(d) or [], "Concerns")):
                if c in by_id and by_id[c].get("layer") == "L2" and c not in reached:
                    reached.append(c)
        people = sorted(set(by_id[c].get("handle") for c in reached
                            if isinstance(by_id[c].get("handle"), str) and by_id[c].get("handle") != "adv"))
        sources = sorted(set(RS_SOURCE_TOKEN_RE.findall("\n".join(lines))))
        confirms = list(dict.fromkeys(x.strip() for x in (line_value(lines, "Confirms (draft)") or "").split(",")
                                      if x.strip()))
        held = set(p["id"] for p in packets if packet_entry(p, eid)[0] is not None
                   and not packet_entry(p, eid)[1] and packet_entry(p, eid)[0].get("sha256") == h)
        states = []
        for handle in signers.get(eid, []):
            last = None
            for r in replies.get(eid, []):
                if r[1] in held and r[2] == handle:
                    last = r
            if last is not None:
                states.append({"handle": handle, "packet": last[1], "verdict": last[3], "log_line": last[0]})
        elements.append({"id": eid, "doc": design_rel, "block_sha256": h, "decisions": cited, "concerns": reached,
                         "people": people, "sources": sources, "confirms_draft": confirms, "signoffs": states})
    decs = [{"id": d, "intent": dec_rel + "#" + d} for d in sorted(decisions)]
    parked = []
    for o in sorted(index, key=lambda x: x["id"]):
        if "park" in o:
            ref = o["park"] if valid_reference(repo, slug, o["park"]) else None
            parked.append({"id": o["id"], "reason": ref})
    conflicts = []
    for ident, lines in sorted(md_blocks(text_of(repo, cfl_rel), re.compile(r"^### (CFL-\d{2,})(?:\s|$)"), 3).items()):
        reason = line_value(lines, "reason")
        conflicts.append({"id": ident, "status": line_value(lines, "status"),
                          "reason": reason if valid_reference(repo, slug, reason or "") else None})
    dims = None
    dim_raw = read_file(os.path.join(repo, dim_rel))
    if dim_raw is not None and os.path.isfile(os.path.join(repo, dim_rel)):
        waived = []
        for ln in dim_raw.decode("utf-8", "replace").split("\n"):
            s = ln.strip()
            if not s:
                continue
            try:
                o = json.loads(s)
            except ValueError:
                o = None
            cand = o.get("waived") if isinstance(o, dict) else (s if s.startswith("waived") else None)
            if valid_waiver(repo, slug, cand) and cand not in waived:
                waived.append(cand)
        dims = {"file": dim_rel, "sha256": sha_bytes(dim_raw), "waived": sorted(waived)}
    page = handoff_page(repo, cfg)[0]
    irel = index_rel(cfg)
    iraw = rs_read(os.path.join(repo, irel))
    docs = {}
    for rel in direct_files(repo, "docs/design", ".md"):
        raw = rs_read(os.path.join(repo, rel))
        if raw is not None:
            docs[rel] = rs_sha(raw)
    return {"version": HANDOFF_VERSION, "elements": elements, "decisions": decs, "parked": parked,
            "conflicts": conflicts, "dimensions": dims, "page": page,
            "source_index": {"path": irel, "sha256": None if iraw is None else rs_sha(iraw)}, "docs": docs}


def handoff_bytes(m):
    return (json.dumps(m, indent=2, sort_keys=True) + "\n").encode("utf-8")


def handoff_gate(repo, cfg, slug):
    """(code, Answer) of the sign-off conditions, read only: a due reopen is named, never written (R-DDS-43)."""
    due = reopen_scan(repo, cfg, slug, write=False)
    code, ans = signoff_gate(repo, cfg, slug, scan=False)
    if due:
        lrel = log_rel_of(slug)
        ans["findings"] = sorted(ans["findings"] + [
            so_finding(lrel, eid, "reopen_due", "the block of %s changed after a yes: a reopen stands due" % eid)
            for eid in due], key=lambda e: (e["file"], e["id"], e["code"]))
        code = 1
        ans["ok"], ans["exit"] = False, 1
    return code, ans


def handoff_write(repo, cfg, slug):
    """DC --handoff: the sign-off conditions, then the handoff file, written only when its bytes change."""
    code, ans = handoff_gate(repo, cfg, slug)
    if code != 0:
        return code, ans
    if not handoff_page(repo, cfg)[1]:
        return 1, {"ok": False, "exit": 1, "findings": [so_finding(cfg["page"], "page", "page_markers_bad", PAGE_NO_STRIP)]}
    rel = manifest_rel_of(slug)
    data = handoff_bytes(handoff_manifest(repo, cfg, slug))
    path = os.path.join(repo, rel)
    if rs_read(path) != data:
        os.makedirs(os.path.dirname(path), exist_ok=True)
        tmp = path + ".tmp-%d" % os.getpid()
        try:
            with open(tmp, "wb") as fh:
                fh.write(data)
            os.replace(tmp, path)
        finally:
            if os.path.lexists(tmp):
                os.unlink(tmp)
    return 0, {"ok": True, "exit": 0, "manifest": rel}


def handoff_check(repo, cfg, slug):
    """DC --handoff --check: the handoff file against a fresh reading of the docs, entry by entry (R-DDS-44)."""
    rel = manifest_rel_of(slug)
    raw = rs_read(os.path.join(repo, rel))
    if raw is None:
        raise Usage("no handoff file at " + rel + ": run --handoff first")
    try:
        got = json.loads(raw.decode("utf-8"))
    except (ValueError, UnicodeDecodeError):
        raise Usage("the handoff file " + rel + " is not JSON")
    if not isinstance(got, dict):
        raise Usage("the handoff file " + rel + " holds no JSON object")
    v = got.get("version")
    if not is_int(v) or v != HANDOFF_VERSION:
        raise Usage("the handoff file " + rel + " is not version 1")
    want = handoff_manifest(repo, cfg, slug)
    findings = []

    def add(f, ident, code, detail):
        findings.append({"file": f, "id": ident, "code": code, "detail": detail})

    # the design docs, path by path
    gd = got.get("docs")
    if not isinstance(gd, dict):
        add(rel, "docs", "doc_changed", "the docs member is not an object of paths and hashes")
    else:
        for p in sorted(set(gd) | set(want["docs"])):
            if p not in want["docs"]:
                add(p, "docs", "doc_changed", "the handoff file lists a design doc the disk does not hold")
            elif p not in gd:
                add(p, "docs", "doc_changed", "the design doc is missing from the handoff file")
            elif gd[p] != want["docs"][p]:
                add(p, "docs", "doc_changed", "the design doc's sha256 differs from the handoff file")
    # the element items, id by id
    ge = got.get("elements")
    wanted = dict((it["id"], it) for it in want["elements"])
    if not isinstance(ge, list):
        add(rel, "elements", "field_differs", "the elements member is not a list")
    else:
        seen = []
        for it in ge:
            eid = it.get("id") if isinstance(it, dict) else None
            if not isinstance(eid, str):
                add(rel, "elements", "field_differs", "an element item holds no id")
                continue
            if eid in seen:
                add(rel, eid, "field_differs", "the handoff file holds two items of this element")
                continue
            seen.append(eid)
            if eid not in wanted:
                add(rel, eid, "element_unknown", "the handoff file holds an element the design doc lacks")
            elif it != wanted[eid]:
                keys = sorted(k for k in set(it) | set(wanted[eid]) if it.get(k) != wanted[eid].get(k))
                add(rel, eid, "field_differs", "the item differs at " + ", ".join(keys))
        for eid in sorted(wanted):
            if eid not in seen:
                add(rel, eid, "element_missing", "the design doc holds an element the handoff file lacks")
    # every other member, as a whole
    where = {"page": cfg["page"], "source_index": index_rel(cfg),
             "dimensions": "docs/decisions/" + slug + "-dimensions.jsonl",
             "decisions": "docs/decisions/" + slug + "-decisions.md",
             "parked": "docs/decisions/" + slug + "-cos-index.jsonl",
             "conflicts": "docs/decisions/" + slug + "-conflicts.md"}
    page_ok = handoff_page(repo, cfg)[1]
    if not page_ok:
        add(cfg["page"], "page", "field_differs", PAGE_NO_STRIP)
    for k in sorted(set(got) | set(want)):
        if k in ("version", "docs", "elements") or (k == "page" and not page_ok):
            continue
        if k not in want:
            add(rel, k, "field_differs", "the handoff file holds a member the format does not know")
        elif k not in got or got[k] != want[k]:
            add(where.get(k, rel), k, "field_differs", "the member " + k + " differs from the docs")
    findings.sort(key=lambda e: (e["file"], e["id"], e["code"]))
    if findings:
        return 1, {"ok": False, "exit": 1, "findings": findings}
    return 0, {"ok": True, "exit": 0, "findings": []}


def dash_markers_ok(raw):
    """One begin and one end marker, begin first, and the build-data element between them."""
    if raw is None or raw.count(RS_MARK_BEGIN) != 1 or raw.count(RS_MARK_END) != 1:
        return False
    a = raw.index(RS_MARK_BEGIN) + len(RS_MARK_BEGIN)
    b = raw.index(RS_MARK_END)
    return a <= b and DASH_DATA_TAG in raw[a:b]


def handoff_dashboard(repo, cfg, slug):
    """DC --handoff-dashboard: the sign-off gate, then the pipeline dashboard.py: --lint, one --slug write, one --check
    (R-DDS-42). It writes no ledger row; any failure ends the run there with exit 1."""
    code, ans = signoff_gate(repo, cfg, slug)
    if code != 0:
        return code, ans
    root = os.path.abspath(repo)
    script = os.path.join(root, cfg["pipeline_scripts"], "dashboard.py")
    page = cfg["page"]

    def refuse(ident, code, detail):
        return 1, {"ok": False, "exit": 1, "findings": [so_finding(page, ident, code, detail)]}

    if not os.path.isfile(script):
        return refuse("dashboard", "dashboard_missing", "the pipeline scripts hold no dashboard.py")
    base = [python3_path(), "-I", script, "--repo", root, "--page", page]

    def call(extra):
        import subprocess
        try:
            proc = subprocess.run(base + extra, cwd=repo, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
                                  stderr=subprocess.PIPE, shell=False)
            return proc.returncode
        except OSError:
            return None

    rc = call(["--lint"])
    if rc != 0:
        return refuse("lint", "dashboard_lint_failed", "dashboard.py --lint exited %s" % rc)
    if not dash_markers_ok(rs_read(os.path.join(root, page))):
        return refuse("markers", "page_markers_bad",
                      "the page lacks one begin marker, one end marker in order, or the build-data element between them")
    rc = call(["--slug", slug])
    if rc != 0:
        return refuse("write", "dashboard_write_failed", "dashboard.py --slug exited %s" % rc)
    rc = call(["--check"])
    if rc != 0:
        return refuse("check", "dashboard_check_failed", "dashboard.py --check exited %s" % rc)
    line = "build_page = " + page
    sys.stderr.write(line + "\n")
    return 0, {"ok": True, "exit": 0, "arg_line": line}


def main(argv):
    mode, flags = parse_argv(argv)
    repo = flags["--repo"]
    if not os.path.isdir(repo):
        raise Usage("--repo is not an existing directory")
    slug = flags["--slug"]
    try:
        cfg = load_config(repo)
    except Usage as e:
        raise Usage("design-docs.toml: " + one_line(e))
    if mode == "signoff":
        return signoff_gate(repo, cfg, slug)
    if mode == "handoff-dashboard":
        return handoff_dashboard(repo, cfg, slug)
    if mode == "handoff":
        return handoff_check(repo, cfg, slug) if "--check" in flags else handoff_write(repo, cfg, slug)
    if mode == "gate":
        return gate_sources(repo, cfg, slug)
    names = [flags["--only"]] if mode == "only" else list(GROUPS)
    return run_groups(repo, cfg, slug, names)


def run():
    try:
        code, ans = main(sys.argv[1:])
    except Usage as e:
        sys.stderr.write("design_check.py: " + one_line(e) + "\n")
        return 2
    except Exception as e:  # never a traceback
        sys.stderr.write("design_check.py: internal fault " + type(e).__name__ + "\n")
        return 2
    sys.stdout.write(json.dumps(ans, sort_keys=True) + "\n")
    return code


if __name__ == "__main__":
    sys.exit(run())
