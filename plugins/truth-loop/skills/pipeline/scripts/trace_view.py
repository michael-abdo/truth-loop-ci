#!/usr/bin/env python3
"""trace_view.py: the V-trace view. One JSON per feature, derived from the repo files, never from a clock.

Usage: trace_view.py --root REPO --slug SLUG|all --out DIR [--board FILE | --board-cmd STUB]

Reads (never writes) the design, spec, claims, claims map, handoff, review packets, QA checks, the ledger, the marks
file and a board list. Writes only DIR/<slug>.json. Exit 0 clean, 1 when any bad_input entry exists, 2 on a refusal
(one error line, nothing written, not even DIR).

--board-cmd STUB runs `STUB list --page N` as a child with every GIT_* environment variable removed.
A symlink in place of the marks file reads as unreadable; a symlink given as --out is refused.

Standard library only. It holds no area name, no host name, no absolute path, no clock and no session history reader.
"""
import calendar
import datetime
import hashlib
import importlib.util
import json
import os
import re
import subprocess
import sys

STRICT = re.compile(r"(?<![A-Za-z0-9_-])[ERC]-[A-Z0-9]+-[0-9]{2,}(?![A-Za-z0-9_-])")
LOOSE = re.compile(r"(?<![A-Za-z0-9_-])[ERCerc]-[A-Za-z0-9]+-[A-Za-z0-9]+(?![A-Za-z0-9_-])")
HDR = re.compile(r"^#### ([ERC]-[A-Z0-9]+-[0-9]{2,}) · (.*)$")
LOOSE_HEAD = re.compile(r"^[ERCerc]-[A-Za-z0-9]+-[A-Za-z0-9]+")
FENCE = re.compile(r"^\s{0,3}(```|~~~)")
ID_PARTS = re.compile(r"^[ERC]-([A-Z0-9]+)-([0-9]+)$")
TESTNAME = re.compile(r"^test_c_([a-z0-9]+)_([0-9]+)[a-z]?(?:_|$)")
HEX64 = re.compile(r"[0-9a-f]{64}\Z")
HEX40 = re.compile(r"[0-9a-f]{40}\Z")
MARK_KEYS = frozenset(("schema", "ring", "id", "result", "from", "input_sha256", "commit", "at"))
MARK_MAX = 4096
PACKET_NAME = re.compile(r"^(.+)-p([0-9]+)\.json$")

WORDS = ["R_NO_E", "E_NO_R", "R_NO_C", "C_NO_R", "C_NO_TEST", "TEST_NO_C", "R_NO_CHECK", "C_NO_NAMED_TEST",
         "NO_SPEC_LAYER", "NO_CLAIMS_LAYER", "RING3_NO_IDS", "NO_RESULT"]
RESULTS = ("pass", "fail", "stale", "none")
STATUSES = ("queued", "running", "blocked", "STUCK", "done")
OPEN_STATUSES = ("queued", "running", "blocked", "STUCK")
RING_KIND = {0: "C", 1: "R", 2: "E", 3: "E"}
SUFFIXES = (("docs/design", "-design.md"), ("docs/specs", "-spec.md"), ("docs/specs", "-claims.md"),
            ("docs/specs", "-claims-map.json"), ("docs/specs", "-handoff.json"))
ROLLBACK_NOTE = "back to the design revision loop"


class Refuse(Exception):
    pass


class DupKey(ValueError):
    pass


def no_dup_pairs(pairs):
    d = {}
    for k, v in pairs:
        if k in d:
            raise DupKey(k)
        d[k] = v
    return d


def idkey(s):
    m = ID_PARTS.match(s)
    if m:
        return (m.group(1), int(m.group(2)), s)
    return ("", 0, s)


def sha256_bytes(b):
    return hashlib.sha256(b).hexdigest()


def read_text(path):
    with open(path, "rb") as f:
        return f.read().decode("utf-8", "replace")


def load_design_check():
    here = os.path.dirname(os.path.abspath(__file__))
    p = os.path.normpath(os.path.join(here, "..", "..", "design-docs", "scripts", "design_check.py"))
    spec = importlib.util.spec_from_file_location("vt_design_check", p)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


# ------------------------------------------------------------------------------------------------ arguments
def parse_args(argv):
    if argv in (["--help"], ["-h"]):
        sys.stdout.write(__doc__)
        sys.exit(0)
    opts = {}
    known = ("--root", "--slug", "--out", "--board", "--board-cmd")
    i = 0
    while i < len(argv):
        a = argv[i]
        if a not in known:
            raise Refuse("unknown argument: %s" % a)
        if i + 1 >= len(argv):
            raise Refuse("missing value for %s" % a)
        opts[a] = argv[i + 1]
        i += 2
    for need in ("--root", "--slug", "--out"):
        if need not in opts:
            raise Refuse("usage: trace_view.py --root REPO --slug SLUG|all --out DIR [--board FILE | --board-cmd STUB]")
    if "--board" in opts and "--board-cmd" in opts:
        raise Refuse("give --board or --board-cmd, not both")
    return opts


def check_out_creatable(out):
    p = os.path.abspath(out)
    if os.path.islink(out.rstrip("/") or out):
        raise Refuse("output path is a symbolic link")
    if os.path.exists(p):
        if not os.path.isdir(p):
            raise Refuse("output path is not a folder")
        if not os.access(p, os.W_OK | os.X_OK):
            raise Refuse("output folder is not writable")
        return
    q = os.path.dirname(p)
    while not os.path.exists(q):
        nq = os.path.dirname(q)
        if nq == q:
            break
        q = nq
    if not os.path.isdir(q):
        raise Refuse("output folder cannot be created")
    if not os.access(q, os.W_OK | os.X_OK):
        raise Refuse("output folder cannot be created")


# ------------------------------------------------------------------------------------------------ features
def list_features(root):
    slugs = set()
    for sub, suf in SUFFIXES:
        d = os.path.join(root, sub)
        try:
            names = sorted(os.listdir(d))
        except OSError:
            continue
        for n in names:
            if n.endswith(suf) and len(n) > len(suf) and os.path.isfile(os.path.join(d, n)):
                slugs.add(n[: -len(suf)])
    return sorted(slugs)


# ------------------------------------------------------------------------------------------------ document parse
def bad(file, line, code, text=None, id=None):
    e = {"file": file, "line": line, "code": code, "text": text if text is not None else (id or "")}
    if id is not None:
        e["id"] = id
    return e


def parse_doc(text, kind, rel):
    """-> dict(ids {id: title}, order [id], blocks {id: [(line, text, fenced)]}, ents [bad_input])"""
    lines = text.split("\n")
    ids, order, blocks, ents = {}, [], {}, []
    cur = None
    fence = False
    for n, raw in enumerate(lines, 1):
        ln = raw.rstrip("\r")
        if FENCE.match(ln):
            fence = not fence
            if cur is not None:
                blocks[cur].append((n, ln, True))
            continue
        if fence:
            if cur is not None:
                blocks[cur].append((n, ln, True))
            continue
        if re.match(r"^#{1,4}\s", ln):
            h = HDR.match(ln)
            if h and h.group(1)[0] == kind:
                i = h.group(1)
                if i in ids:
                    ents.append(bad(rel, n, "duplicate_id", ln, i))
                else:
                    ids[i] = h.group(2)
                    order.append(i)
                blocks.setdefault(i, [])
                cur = i
                continue
            if ln.startswith("#### "):
                t = LOOSE_HEAD.match(ln[5:])
                if t and t.group(0)[0].upper() == kind and not h:
                    ents.append(bad(rel, n, "loose_id", ln, t.group(0)))
            cur = None
            continue
        if cur is not None:
            blocks[cur].append((n, ln, False))
    return {"ids": ids, "order": sorted(order, key=idkey), "blocks": blocks, "ents": ents}


def cite_occurrences(block, label):
    """[(label line, joined text)] for each label line plus its lines up to the next blank line; fenced lines count for nothing."""
    out = []
    i = 0
    while i < len(block):
        n, ln, fenced = block[i]
        if not fenced and ln.startswith(label):
            parts = [ln[len(label):]]
            j = i + 1
            while j < len(block):
                n2, ln2, f2 = block[j]
                if f2:
                    j += 1
                    continue
                if not ln2.strip():
                    break
                parts.append(ln2)
                j += 1
            out.append((n, ln, " ".join(parts)))
            i = j
        else:
            i += 1
    return out


def read_cites(doc, label, target_kind, valid, rel, layer_present=True):
    """-> (edges set of (from, to), entries)"""
    edges, ents = set(), []
    # claim 03: a strict id of another kind than the line takes reads wrong_kind (claim 03 names R or C in an
    # Elements: line and C in a Covers: line; an E id in a Covers: line stays wrong_kind, as the 41b fixture reads it);
    # a right-kind id that no file defines reads unknown_target, whether or not the layer holds any id.
    wrong_kinds = tuple(k for k in "ERC" if k != target_kind)
    for src in doc["order"]:
        for n, line_text, joined in cite_occurrences(doc["blocks"][src], label):
            for m in LOOSE.finditer(joined):
                tok = m.group(0)
                if not STRICT.fullmatch(tok):
                    ents.append(bad(rel, n, "loose_id", line_text.strip(), tok))
                elif tok[0] in wrong_kinds:
                    ents.append(bad(rel, n, "wrong_kind", line_text.strip(), tok))
                elif tok[0] == target_kind and tok in valid:
                    edges.add((src, tok))
                elif layer_present:
                    # claim 26: a layer with no file at all is a hole (exit 0), not a bad citation; a file with no
                    # id of the kind still lists each citation (claim 03).
                    ents.append(bad(rel, n, "unknown_target", line_text.strip(), tok))
    return edges, ents


def has_label(doc, i, label):
    for n, ln, fenced in doc["blocks"].get(i, []):
        if not fenced and ln.startswith(label):
            return True
    return False


# ------------------------------------------------------------------------------------------------ small readers
def read_json_file(path):
    try:
        return json.loads(read_text(path)), None
    except (OSError, ValueError) as e:
        return None, e


def mark_record(lb):
    """One marks line (bytes, no LF) -> its record when it has claim 10's exact shape, else None."""
    if len(lb) > MARK_MAX or not lb.strip():
        return None
    try:
        o = json.loads(lb.decode("utf-8"), object_pairs_hook=no_dup_pairs)
    except (ValueError, RecursionError):
        return None
    if not isinstance(o, dict):
        return None
    keys = set(o)
    if keys != MARK_KEYS and keys != MARK_KEYS | {"grain"}:
        return None
    r, i = o["ring"], o["id"]
    if o["schema"] != "truth-trace-mark/1" or not isinstance(r, int) or isinstance(r, bool) or r not in RING_KIND:
        return None
    if not (isinstance(i, str) and STRICT.fullmatch(i) and i[0] == RING_KIND[r]):
        return None
    if not (isinstance(o["result"], str) and o["result"] in RESULTS):
        return None
    if not (isinstance(o["from"], str) and o["from"]):
        return None
    for k, rx in (("input_sha256", HEX64), ("commit", HEX40)):
        if not (isinstance(o[k], str) and rx.match(o[k])):
            return None
    if parse_iso(o["at"]) is None:
        return None
    if "grain" in o and not (r == 0 and o["grain"] in ("id", "file")):
        return None
    return o


def read_ledger(root):
    rows = []
    p = os.path.join(root, ".truth", "ledger.jsonl")
    try:
        text = read_text(p)
    except OSError:
        return rows
    for ln in text.split("\n"):
        if not ln.strip():
            continue
        try:
            o = json.loads(ln)
        except ValueError:
            continue
        if isinstance(o, dict):
            rows.append(o)
    return rows


def gate_hash(root, row):
    """sha256 of '<path> <sha256>' lines over the sorted unique inputs, current bytes; None when a file is missing."""
    inputs = row.get("inputs")
    if isinstance(inputs, str):
        try:
            inputs = json.loads(inputs)
        except ValueError:
            return None
    if not isinstance(inputs, list):
        return None
    paths = set()
    for it in inputs:
        if isinstance(it, dict) and isinstance(it.get("path"), str):
            paths.add(it["path"])
        elif isinstance(it, str):
            paths.add(it)
        else:
            return None
    lines = []
    for p in sorted(paths):
        if os.path.isabs(p) or ".." in p.replace("\\", "/").split("/"):
            return None
        try:
            with open(os.path.join(root, p), "rb") as f:
                lines.append("%s %s" % (p, sha256_bytes(f.read())))
        except OSError:
            return None
    return sha256_bytes("\n".join(lines).encode("utf-8"))


def def_names(path):
    try:
        text = read_text(path)
    except OSError:
        return []
    return re.findall(r"^\s*def (test_\w+)", text, re.M)


# ------------------------------------------------------------------------------------------------ board
def parse_iso(s):
    if not isinstance(s, str):
        return None
    m = re.fullmatch(r"(\d{4})-(\d\d)-(\d\d)T(\d\d):(\d\d):(\d\d)Z", s, re.ASCII)
    if not m:
        return None
    try:
        datetime.datetime(*(int(x) for x in m.groups()))
        return calendar.timegm(tuple(int(x) for x in m.groups()) + (0, 0, 0))
    except (ValueError, OverflowError):
        return None


def check_board_obj(obj):
    if not isinstance(obj, dict) or not isinstance(obj.get("items"), list):
        raise Refuse("board source is not a {read_at, items} object")
    ra = obj.get("read_at")
    if ra is not None and not isinstance(ra, str):
        raise Refuse("board read_at is not text")
    return obj


def clean_env():
    """The child's environment: ours with every GIT_* variable removed."""
    return {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}


def load_board(opts):
    if "--board" in opts:
        try:
            obj = json.loads(read_text(opts["--board"]))
        except (OSError, ValueError):
            raise Refuse("board file is unreadable or not json")
        return check_board_obj(obj)
    if "--board-cmd" in opts:
        items, read_at = [], None
        page = 1
        while page <= 1000:
            try:
                r = subprocess.run([opts["--board-cmd"], "list", "--page", str(page)], stdout=subprocess.PIPE,
                                   stderr=subprocess.PIPE, stdin=subprocess.DEVNULL, check=False, env=clean_env())
            except OSError:
                raise Refuse("board command did not run")
            if r.returncode != 0:
                raise Refuse("board command failed")
            try:
                obj = json.loads(r.stdout.decode("utf-8", "replace"))
            except ValueError:
                raise Refuse("board command printed no json")
            check_board_obj(obj)
            if page == 1:
                read_at = obj.get("read_at")
            items.extend(obj["items"])
            if obj.get("next_page") is None:
                break
            page += 1
        return {"read_at": read_at, "items": items}
    return None


def split_targets(v):
    toks = []
    if isinstance(v, str):
        v = [v]
    if isinstance(v, list):
        for x in v:
            if isinstance(x, str):
                for t in x.split(","):
                    t = t.strip()
                    if t:
                        toks.append(t)
    return toks


def parse_ring(v):
    if v is None or isinstance(v, bool):
        return None, False
    if isinstance(v, int):
        return v, True
    if isinstance(v, str):
        s = v.strip()
        if s == "":
            return None, False
        if s.isdigit():
            return int(s), True
        return -1, True
    return -1, True


# ------------------------------------------------------------------------------------------------ the feature
def build_feature(root, slug, dc, board):
    ents = {"design": [], "spec": [], "claims": [], "map": [], "packet": [], "marks": [], "checks": [], "board": []}
    rd = lambda sub, name: os.path.join(root, sub, name)
    design_rel = "docs/design/%s-design.md" % slug
    spec_rel = "docs/specs/%s-spec.md" % slug
    claims_rel = "docs/specs/%s-claims.md" % slug
    map_rel = "docs/specs/%s-claims-map.json" % slug
    handoff_rel = "docs/specs/%s-handoff.json" % slug
    checks_rel = "docs/qa/%s-checks.toml" % slug
    design_p, spec_p, claims_p = (os.path.join(root, r) for r in (design_rel, spec_rel, claims_rel))
    design_text = read_text(design_p) if os.path.isfile(design_p) else None
    spec_text = read_text(spec_p) if os.path.isfile(spec_p) else None
    claims_text = read_text(claims_p) if os.path.isfile(claims_p) else None
    empty = {"ids": {}, "order": [], "blocks": {}, "ents": []}
    D = parse_doc(design_text, "E", design_rel) if design_text is not None else empty
    S = parse_doc(spec_text, "R", spec_rel) if spec_text is not None else empty
    C = parse_doc(claims_text, "C", claims_rel) if claims_text is not None else empty
    ents["design"] += D["ents"]
    ents["spec"] += S["ents"]
    ents["claims"] += C["ents"]
    Eset, Rset, Cset = set(D["ids"]), set(S["ids"]), set(C["ids"])

    re_edges, e1 = read_cites(S, "Elements:", "E", Eset, spec_rel, design_text is not None)
    ce_edges, e2 = read_cites(C, "Covers:", "R", Rset, claims_rel, spec_text is not None)
    ents["spec"] += e1
    ents["claims"] += e2

    ledger = read_ledger(root)
    gates = {}
    signoffs = []
    pins = []
    for pos, row in enumerate(ledger):
        if row.get("slug") != slug:
            continue
        op = row.get("op")
        if op == "gate":
            gates[str(row.get("id"))] = row
        elif op == "signoff":
            signoffs.append((pos, row))
        elif op == "link":
            pins.append(row)

    edges_mode = "derived-by-view"
    if pins:
        edges_mode = "trail"
        pin_c, pin_r = {}, {}
        for row in pins:
            fk, fi, tk, ti = row.get("from_kind"), row.get("from_id"), row.get("to_kind"), row.get("to_id")
            if fk == "claim" and tk == "requirement" and fi in Cset and ti in Rset:
                pin_c.setdefault(fi, set()).add(ti)
            elif fk == "requirement" and tk == "element" and fi in Rset and ti in Eset:
                pin_r.setdefault(fi, set()).add(ti)
        ce_edges = {(a, b) for a, b in ce_edges if a not in pin_c} | {(a, b) for a, ts in pin_c.items() for b in ts}
        re_edges = {(a, b) for a, b in re_edges if a not in pin_r} | {(a, b) for a, ts in pin_r.items() for b in ts}

    # ---- claims map and tests
    files_of = {c: [] for c in Cset}
    map_path = os.path.join(root, map_rel)
    if os.path.isfile(map_path):
        mp, err = read_json_file(map_path)
        if err is not None or not isinstance(mp, dict) or not isinstance(mp.get("claims"), dict):
            ents["map"].append(bad(map_rel, None, "bad_map", "the claims map is not readable", None))
        else:
            for c in sorted(Cset, key=idkey):
                if c not in mp["claims"]:
                    continue
                info = mp["claims"][c]
                t = info.get("tests") if isinstance(info, dict) else None
                if not isinstance(t, list) or not all(isinstance(x, str) for x in t):
                    ents["map"].append(bad(map_rel, None, "bad_map", "tests of this claim is missing or not a list", c))
                    continue
                seen = []
                for x in t:
                    if x not in seen:
                        seen.append(x)
                files_of[c] = seen
    cf_edges = {(c, f) for c, fs in files_of.items() for f in fs}

    handoff = None
    hp = os.path.join(root, handoff_rel)
    if os.path.isfile(hp):
        ho, err = read_json_file(hp)
        if err is None and isinstance(ho, dict) and isinstance(ho.get("test_ids"), list):
            handoff = [x for x in ho["test_ids"] if isinstance(x, str)]
    test_source = "handoff" if handoff is not None else "map-only"

    listed = set(f for fs in files_of.values() for f in fs)
    pool = []  # test names known to the feature
    for f in sorted(listed):
        pool += def_names(os.path.join(root, f))
    for t in handoff or []:
        pool.append(t.split("::")[-1])

    def joins(name, c):
        m = TESTNAME.match(name)
        if not m:
            return False
        pm = ID_PARTS.match(c)
        return m.group(1) == pm.group(1).lower() and m.group(2) == c.rsplit("-", 1)[1]

    # ---- links
    links = set()
    for a, b in re_edges | ce_edges | cf_edges:
        links.add((a, b))

    # ---- packets
    pdir = os.path.join(root, "docs", "design", "review")
    pfiles = []
    try:
        for n in sorted(os.listdir(pdir)):
            m = PACKET_NAME.match(n)
            if m and m.group(1) == slug and os.path.isfile(os.path.join(pdir, n)):
                pfiles.append((int(m.group(2)), n))
    except OSError:
        pass
    pfiles.sort()
    good_packets = []
    for num, n in pfiles:
        rel = "docs/design/review/" + n
        obj, err = read_json_file(os.path.join(pdir, n))
        ok = err is None and isinstance(obj, dict) and obj.get("schema") == "truth-design-packet/1" \
            and isinstance(obj.get("id", ""), str) and isinstance(obj.get("elements"), list)
        if ok:
            for el in obj["elements"]:
                if not (isinstance(el, dict) and isinstance(el.get("id"), str) and isinstance(el.get("sha256"), str)
                        and isinstance(el.get("signers"), list)):
                    ok = False
                    break
            wd = obj.get("withdrawals", [])
            if not isinstance(wd, list) or not all(isinstance(w, dict) for w in wd):
                ok = False
        if not ok:
            ents["packet"].append(bad(rel, None, "bad_packet", "the packet has no valid shape", None))
            continue
        good_packets.append(obj)

    block_sha = {}
    if design_text is not None:
        for e, lines in dc.rs_element_blocks(design_text).items():
            block_sha[e] = dc.rs_block_sha(lines)

    def signer_word(e, signers):
        if not signers:
            return "none"
        latest = {}
        reopen = -1
        for pos, row in signoffs:
            if row.get("element_id") != e:
                continue
            o = row.get("owner")
            if o == "reopened" and row.get("verdict") == "no":
                reopen = max(reopen, pos)
            latest[o] = (pos, row.get("verdict"))
        words = []
        for s in signers:
            if s not in latest:
                words.append("none")
                continue
            pos, v = latest[s]
            if reopen > pos:
                v = "no"
            words.append(v)
        if any(w == "no" for w in words):
            return "no"
        if all(w == "yes" for w in words):
            return "yes"
        return "none"

    def ring3_signoff(e):
        if not good_packets:
            return "none", None
        latest = good_packets[-1]
        for w in latest.get("withdrawals", []):
            if w.get("id") == e:
                return "none", None
        listed_in = None
        for pk in reversed(good_packets):
            for el in pk["elements"]:
                if el["id"] != e:
                    continue
                if listed_in is None:
                    listed_in = pk
                if block_sha.get(e) is not None and el["sha256"] == block_sha[e]:
                    return signer_word(e, [x for x in el["signers"] if isinstance(x, str)]), pk.get("id")
        if listed_in is not None:
            return "stale", listed_in.get("id")
        return "none", None

    # ---- marks
    marks_rel = ".truth/trace/%s/marks.jsonl" % slug
    marks_p = os.path.join(root, marks_rel)
    mark_lines = []  # (ring, id, record) good lines in file order
    if os.path.lexists(marks_p):
        raw = b""
        try:
            if os.path.islink(marks_p) or os.path.isdir(marks_p):
                raise OSError("a link or a folder")
            with open(marks_p, "rb") as f:
                raw = f.read()
        except OSError:
            ents["marks"].append(bad(marks_rel, None, "marks_unreadable", "the marks file cannot be read", None))
            raw = b""
        parts = raw.split(b"\n")
        tail = parts.pop()  # text after the last LF: empty for a file that ends in LF
        numbered = [(n, p, True) for n, p in enumerate(parts, 1)]
        if tail:
            numbered.append((len(parts) + 1, tail, False))
        for n, lb, has_lf in numbered:
            rec = mark_record(lb) if has_lf else None
            if rec is None:
                ents["marks"].append(bad(marks_rel, n, "bad_marks_line", lb.decode("utf-8", "replace")[:200], None))
            else:
                mark_lines.append((rec["ring"], rec["id"], rec))
    latest = {}
    for r, i, rec in mark_lines:
        latest[(r, i)] = rec

    def mark_word(r, i):
        rec = latest.get((r, i))
        if rec is None:
            return "none"
        w = rec["result"]
        if w == "none":
            return "none"
        if r == 3:
            return w if rec["input_sha256"] == block_sha.get(i) else "stale"
        row = gates.get(rec["from"])
        if row is None:
            return w
        h = gate_hash(root, row)
        return w if h is not None and h == rec["input_sha256"] else "stale"

    # ---- checks
    checks_p = os.path.join(root, checks_rel)
    covered_r = set()
    if os.path.isfile(checks_p):
        try:
            import tomllib
            tdoc = tomllib.loads(read_text(checks_p))
        except Exception:
            tdoc = None
            ents["checks"].append(bad(checks_rel, None, "bad_check", "the checks file does not parse", None))
        if isinstance(tdoc, dict):
            cl = tdoc.get("check", [])
            for ck in cl if isinstance(cl, list) else []:
                if not isinstance(ck, dict) or not isinstance(ck.get("element"), str) or not ck.get("element") \
                        or not isinstance(ck.get("requirement"), str) or not ck.get("requirement"):
                    ents["checks"].append(bad(checks_rel, None, "bad_check", "a check lacks `requirement` or `element`",
                                              ck.get("requirement") if isinstance(ck, dict) and isinstance(ck.get("requirement"), str) else None))
                    continue
                rq = ck.get("requirement")
                if isinstance(rq, str) and rq in Rset:
                    covered_r.add(rq)
                elif isinstance(rq, str):
                    ents["checks"].append(bad(checks_rel, None, "unknown_target", "check names an unknown requirement", rq))
            ex = tdoc.get("exempt", [])
            for x in ex if isinstance(ex, list) else []:
                rq = x.get("requirement") if isinstance(x, dict) else None
                if isinstance(rq, str) and rq in Rset:
                    covered_r.add(rq)
                elif isinstance(rq, str):
                    ents["checks"].append(bad(checks_rel, None, "unknown_target", "exemption names an unknown requirement", rq))

    # ---- results per ring
    r0 = {c: mark_word(0, c) for c in C["order"]}
    r1 = {r: mark_word(1, r) for r in S["order"]}
    r2 = {e: mark_word(2, e) for e in D["order"]}
    signoff3 = {e: ring3_signoff(e) for e in D["order"]}
    r3 = {}
    for e in D["order"]:
        so, _pk = signoff3[e]
        rec = latest.get((3, e))
        mw = mark_word(3, e) if rec is not None else None
        smap = {"yes": "pass", "no": "fail", "stale": "stale", "none": "none"}[so]
        if so == "no" or mw == "fail":
            r3[e] = "fail"
        elif mw is not None and mw != "none":
            r3[e] = mw
        else:
            r3[e] = smap

    covers_of_r = {}
    for c, r in ce_edges:
        covers_of_r.setdefault(r, set()).add(c)
    cites_of_e = {}
    for r, e in re_edges:
        cites_of_e.setdefault(e, set()).add(r)
    claims_of_e = {}
    for e, rs in cites_of_e.items():
        claims_of_e[e] = sorted({c for r in rs for c in covers_of_r.get(r, ())}, key=idkey)

    # ---- drops
    drops = []
    state = {}
    for r, i, rec in mark_lines:
        if r == 1 and rec["result"] == "fail":
            state[i] = {"open": True, "h": rec["input_sha256"], "new0": False}
        elif r == 0 and rec["result"] == "pass":
            for rq, st in state.items():
                if st["open"] and i in covers_of_r.get(rq, ()) and rec["input_sha256"] != st["h"]:
                    st["new0"] = True
        elif r == 1 and rec["result"] == "pass":
            st = state.get(i)
            if st and st["open"] and st["new0"]:
                st["open"] = False
    for rq in sorted(state, key=idkey):
        if rq in Rset and state[rq]["open"]:
            cs = sorted(covers_of_r.get(rq, ()), key=idkey)
            if cs:
                drops += [{"claim": c, "from_ring": 1, "from_id": rq} for c in cs]
            else:
                drops.append({"claim": None, "from_ring": 1, "from_id": rq, "word": "DROP_NO_CLAIM"})
    false_pos = set()
    for e in D["order"]:
        rec = latest.get((2, e))
        if rec is not None and rec["result"] == "fail":
            cs = claims_of_e.get(e, [])
            if cs:
                drops += [{"claim": c, "from_ring": 2, "from_id": e} for c in cs]
            else:
                drops.append({"claim": None, "from_ring": 2, "from_id": e, "word": "DROP_NO_CLAIM"})
            for rq in cites_of_e.get(e, ()):
                if r1.get(rq) == "pass":
                    false_pos.add(rq)
        if r3[e] == "fail":
            cs = claims_of_e.get(e, [])
            if cs:
                drops += [{"claim": c, "from_ring": 3, "from_id": e} for c in cs]
            else:
                drops.append({"claim": None, "from_ring": 3, "from_id": e, "word": "DROP_NO_CLAIM"})
            drops.append({"claim": None, "from_ring": 3, "from_id": e, "to": ["ring2", "ring3"], "note": ROLLBACK_NOTE})
    drops.sort(key=lambda d: (d["from_ring"], idkey(d["from_id"]), d["claim"] or "", d.get("word", ""), d.get("to") is not None))

    # ---- ring entries
    def inner_note(word, inner):
        return word == "pass" and any(x != "pass" for x in inner)

    rings = {"0": [], "1": [], "2": [], "3": []}
    for c in C["order"]:
        en = {"id": c, "ring": 0, "title": C["ids"][c], "result": r0[c], "chip": r0[c]}
        rec = latest.get((0, c))
        if rec is not None and isinstance(rec.get("grain"), str):
            en["grain"] = rec["grain"]
        rings["0"].append(en)
    for r in S["order"]:
        en = {"id": r, "ring": 1, "title": S["ids"][r], "result": r1[r], "chip": r1[r]}
        if inner_note(r1[r], [r0[c] for c in covers_of_r.get(r, ()) if c in r0]):
            en["chip"] = "hold"
            en["note"] = "inner ring not green"
        if r in false_pos:
            en["false_positive"] = True
        rings["1"].append(en)
    for e in D["order"]:
        en = {"id": e, "ring": 2, "title": D["ids"][e], "result": r2[e], "chip": r2[e]}
        if inner_note(r2[e], [r1[r] for r in cites_of_e.get(e, ()) if r in r1]):
            en["chip"] = "hold"
            en["note"] = "inner ring not green"
        rings["2"].append(en)
        so, pk = signoff3[e]
        e3 = {"id": e, "ring": 3, "title": D["ids"][e], "signoff": so, "packet": pk, "result": r3[e], "chip": r3[e],
              "demo": {"result": "none", "note": "no demo phase yet"}}
        if inner_note(r3[e], [r2[e]]):
            e3["chip"] = "hold"
            e3["note"] = "inner ring not green"
        rings["3"].append(e3)

    counters = {}
    for k in "0123":
        tot = len(rings[k])
        counters[k] = "%d/%d" % (sum(1 for x in rings[k] if x["result"] == "pass"), tot)

    # ---- gaps
    gaps = []

    def gap(word, ident, **extra):
        g = {"word": word, "id": ident}
        g.update(extra)
        gaps.append(g)

    r_with_e = {r for r, e in re_edges}
    e_cited = {e for r, e in re_edges}
    c_with_r = {c for c, r in ce_edges}
    r_covered = {r for c, r in ce_edges}
    for r in S["order"]:
        if r not in r_with_e:
            gap("R_NO_E", r)
        if r not in r_covered:
            gap("R_NO_C", r)
    for e in D["order"]:
        if e not in e_cited:
            gap("E_NO_R", e)
    for c in C["order"]:
        if c not in c_with_r:
            gap("C_NO_R", c)
        named = any(joins(n, c) for n in pool)
        if not named:
            gap("C_NO_NAMED_TEST" if files_of[c] else "C_NO_TEST", c)
    if handoff is not None:
        areas = {ID_PARTS.match(c).group(1).lower() for c in Cset}
        nums = {ID_PARTS.match(c).group(1).lower() + ":" + c.rsplit("-", 1)[1] for c in Cset}
        for t in sorted(set(handoff)):
            name = t.split("::")[-1]
            f = t.split("::")[0] if "::" in t else None
            m = TESTNAME.match(name)
            if m and m.group(1) in areas:
                if (m.group(1) + ":" + m.group(2)) not in nums:
                    gap("TEST_NO_C", t)
                continue
            if m and any(joins(name, c) for c in Cset):
                continue
            if f is not None and f in listed:
                continue
            if f is None and name in set(n for x in listed for n in def_names(os.path.join(root, x))):
                continue
            gap("TEST_NO_C", t)
    for r in S["order"]:
        if has_label(S, r, "Pass/fail:") and r not in covered_r:
            gap("R_NO_CHECK", r)
    if not S["order"]:
        gap("NO_SPEC_LAYER", slug)
    if not C["order"]:
        gap("NO_CLAIMS_LAYER", slug)
    if design_text is not None and not pfiles:
        gap("RING3_NO_IDS", slug)
    for ring in (3, 2, 1, 0):
        ids = {3: D["order"], 2: D["order"], 1: S["order"], 0: C["order"]}[ring]
        for i in ids:
            if (ring, i) not in latest:
                gap("NO_RESULT", i, ring=ring)
    gaps.sort(key=lambda g: (WORDS.index(g["word"]), idkey(g["id"]), g.get("ring", -1)))
    counts = {w: sum(1 for g in gaps if g["word"] == w) for w in WORDS}
    gaps_line = "gaps: %d (%s)" % (len(gaps), ", ".join("%s %d" % (w, counts[w]) for w in WORDS))

    connected = {"C": len({c for c, r in ce_edges}), "R": len({r for r, e in re_edges}), "E": len({e for r, e in re_edges})}

    # ---- tasks
    tasks = {"marks": [], "strip": [], "red_no_task": [], "row_words": {}, "unplaced": [], "ring_only": [],
             "board": "board: none" if board is None else "board: read"}
    read_at = None
    if board is not None:
        read_at = board.get("read_at")
        read_ts = parse_iso(read_at)
        ring_word = {0: r0, 1: r1, 2: r2, 3: r3}
        kind_ring = {"C": r0, "R": r1, "E": None}
        allids = {"C": Cset, "R": Rset, "E": Eset}
        marks_out = []
        open_ids = set()
        stuck_keys, row_keys = set(), set()
        for row in board["items"]:
            if not isinstance(row, dict):
                ents["board"].append(bad("board.json", None, "bad_board_row", "a board row is not an object", None))
                continue
            key = row.get("Key")
            feat = row.get("Feature")
            if not isinstance(key, str) or not key.strip():
                if feat is None or feat == slug:
                    ents["board"].append(bad("board.json", None, "bad_board_row", "a board row has no Key", None))
                continue
            if feat != slug:
                continue
            ring, ring_set = parse_ring(row.get("Ring"))
            toks = split_targets(row.get("Targets"))
            if not toks:
                if not ring_set:
                    tasks["row_words"][key] = "unplaced"
                    tasks["unplaced"].append(key)
                else:
                    tasks["row_words"][key] = "ring-only"
                    tasks["ring_only"].append({"key": key, "ring": ring})
                continue
            ids, kinds = [], set()
            unknown = []
            garbage = False
            for t in toks:
                rm = re.fullmatch(r"(.+?)\.\.(.+)", t)
                if rm:
                    a, b = rm.group(1).strip(), rm.group(2).strip()
                    pa, pb = ID_PARTS.match(a), ID_PARTS.match(b)
                    if not (pa and pb and a[0] == b[0] and pa.group(1) == pb.group(1) and int(pa.group(2)) <= int(pb.group(2))):
                        garbage = True
                        continue
                    kinds.add(a[0])
                    lo, hi = int(pa.group(2)), int(pb.group(2))
                    for x in sorted(allids[a[0]], key=idkey):
                        px = ID_PARTS.match(x)
                        if px.group(1) == pa.group(1) and lo <= int(px.group(2)) <= hi:
                            ids.append(x)
                elif STRICT.fullmatch(t):
                    kinds.add(t[0])
                    if t in allids[t[0]]:
                        ids.append(t)
                    else:
                        unknown.append(t)
                else:
                    garbage = True
            if garbage:
                ents["board"].append(bad("board.json", None, "bad_board_row", "a Targets value cannot be read", key))
                continue
            status = row.get("Status")
            if not isinstance(status, str) or status not in STATUSES:
                ents["board"].append(bad("board.json", None, "bad_board_row", "a Status outside the five", key))
                continue
            want = {0} if "C" in kinds else ({1} if "R" in kinds else {2, 3})
            if not ring_set or ring not in want:
                tasks["row_words"][key] = "ring mismatch"
                continue
            for u in unknown:
                ents["board"].append(bad("board", None, "unknown_target", "target not found %s" % u, u))
            hb = row.get("Last heartbeat") if isinstance(row.get("Last heartbeat"), str) else None
            if status == "queued":
                hb = None
            age = None
            if hb is not None and read_ts is not None and parse_iso(hb) is not None:
                age = read_ts - parse_iso(hb)
            for i in sorted(set(ids), key=idkey):
                marks_out.append({"key": key, "id": i, "ring": ring, "step": row.get("Step"), "status": status,
                                  "heartbeat": hb, "age_seconds": age, "waits_on": row.get("Waits on"),
                                  "tag": "stuck" if status == "STUCK" else None})
                if status in OPEN_STATUSES:
                    open_ids.add(i)
            if ids:
                row_keys.add(key)
                if status == "STUCK":
                    stuck_keys.add(key)
        marks_out.sort(key=lambda m: (m["key"], idkey(m["id"])))
        tasks["marks"] = marks_out
        red = []
        for ring_n, words, order in ((0, r0, C["order"]), (1, r1, S["order"]), (2, r2, D["order"]), (3, r3, D["order"])):
            for i in order:
                if words[i] == "fail" and i not in open_ids and i not in red:
                    red.append(i)
        tasks["red_no_task"] = sorted(red, key=idkey)
        strip = [{"kind": "row", "key": k} for k in sorted(stuck_keys)]
        strip += [{"kind": "red_no_task", "id": i} for i in tasks["red_no_task"]]
        strip += [{"kind": "row", "key": k} for k in sorted(row_keys - stuck_keys)]
        tasks["strip"] = strip
        tasks["unplaced"].sort()
        tasks["ring_only"].sort(key=lambda x: x["key"])

    bad_input = []
    for part in ("design", "spec", "claims", "map", "packet", "marks", "checks", "board"):
        group = ents[part]
        bad_input += sorted(group, key=lambda e: (e["file"], e["line"] is None, e["line"] or 0))

    doc = {
        "slug": slug,
        "rings": rings,
        "counters": counters,
        "links": [{"from": a, "to": b} for a, b in sorted(links, key=lambda p: (idkey(p[0]), p[1]))],
        "edges": edges_mode,
        "connected": connected,
        "gaps": gaps,
        "gaps_line": gaps_line,
        "test_source": test_source,
        "drops": drops,
        "bad_input": bad_input,
        "tasks": tasks,
        "board_read_at": read_at,
    }
    if design_text is not None and not pfiles:
        doc["ring3_note"] = "no sign-off"
    return doc


# ------------------------------------------------------------------------------------------------ main
def main(argv):
    try:
        opts = parse_args(argv)
        root = opts["--root"]
        if not os.path.isdir(root):
            raise Refuse("repo folder not found")
        slugs = list_features(root)
        want = opts["--slug"]
        if want == "all":
            chosen = slugs
        elif want in slugs:
            chosen = [want]
        else:
            raise Refuse("unknown slug: %s" % want)
        board = load_board(opts)
        check_out_creatable(opts["--out"])
        dc = load_design_check()
        docs = {}
        for s in chosen:
            docs[s] = build_feature(root, s, dc, board)
    except Refuse as e:
        sys.stderr.write("trace_view: %s\n" % e)
        return 2
    except Exception as e:  # any unexpected fault refuses before a byte is written
        sys.stderr.write("trace_view: internal error: %s\n" % type(e).__name__)
        return 2
    try:
        os.makedirs(opts["--out"], exist_ok=True)
        for s, doc in docs.items():
            data = json.dumps(doc, sort_keys=True, indent=1, ensure_ascii=True) + "\n"
            with open(os.path.join(opts["--out"], s + ".json"), "wb") as f:
                f.write(data.encode("ascii"))
    except OSError:
        sys.stderr.write("trace_view: cannot write the output folder\n")
        return 2
    for s in chosen:
        sys.stdout.write(s + "\n")
    return 1 if any(d["bad_input"] for d in docs.values()) else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
