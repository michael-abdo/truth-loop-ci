#!/usr/bin/env python3
"""trace_marks.py: the V-trace marks writer (TW). It only appends to the marks file, never rewrites it.

Usage: trace_marks.py --root REPO --slug SLUG

Reads the claims doc, claims map, spec, design, checks file, review packets, the ledger, the kept run file
(.truth/trace/<slug>/run.json) and the staging and owner-pick files under .truth/qa/<slug>/.
Writes only .truth/trace/<slug>/marks.jsonl (append) and one `trace/` line in .truth/.gitignore.

For each (ring, id) it builds the mark line from the inputs on disk and appends it only when it differs from the
latest line for that key in a field other than `at`. A key with no source gets no line. Before it appends, it checks
every line already in the file; any fault is printed as `marks_line <n> <code> [<id>]` and nothing is appended.

Output lines on stdout:
  marks_line <n> <code> [<id>]   code: bad_marks_line no_final_lf no_row hash_mismatch commit_mismatch
                                 result_mismatch no_packet
  unknown_target <id>            a check or exemption names a requirement the spec does not hold
  skipped <row id> <token|commit>  a ring 0 gate row that carries a token, or a green row of another commit

Exit 0 clean (a run that appends nothing is clean), 1 on any finding, 2 on a refusal (usage, no repo, unknown slug).

Standard library only. It holds no area name, no host name, no absolute path.
"""
import datetime
import hashlib
import importlib.util
import json
import os
import re
import subprocess
import sys
import time

STRICT = re.compile(r"(?<![A-Za-z0-9_-])[ERC]-[A-Z0-9]+-[0-9]{2,}(?![A-Za-z0-9_-])")
HDR = re.compile(r"^#### ([ERC]-[A-Z0-9]+-[0-9]{2,})(?: .*)?$")
FENCE = re.compile(r"^\s{0,3}(```|~~~)")
ID_PARTS = re.compile(r"^[ERC]-([A-Z0-9]+)-([0-9]+)$")
TESTNAME = re.compile(r"^test_c_([a-z0-9]+)_([0-9]+)[a-z]?(?:_|$)")
HEX64 = re.compile(r"[0-9a-f]{64}\Z")
HEX40 = re.compile(r"[0-9a-f]{40}\Z")
SLUG_RX = re.compile(r"[A-Za-z0-9][A-Za-z0-9._-]*\Z")
PACKET_NAME = re.compile(r"^(.+)-p([0-9]+)\.json$")
MARK_KEYS = frozenset(("schema", "ring", "id", "result", "from", "input_sha256", "commit", "at"))
MARK_MAX = 4096
RESULTS = ("pass", "fail", "stale", "none")
RING_KIND = {0: "C", 1: "R", 2: "E", 3: "E"}
STAGE = {0: "codebase", 1: "staging", 2: "mike-test"}
HERE = os.path.dirname(os.path.realpath(__file__))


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


def read_json_file(path):
    try:
        return json.loads(read_text(path))
    except (OSError, ValueError, RecursionError):
        return None


def load_module(name, rel):
    """A sibling module by path (this tool runs with -I, so the script folder is not on sys.path)."""
    p = os.path.normpath(os.path.join(HERE, rel))
    try:
        spec = importlib.util.spec_from_file_location(name, p)
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
    except (OSError, ImportError, AttributeError, SyntaxError) as e:
        raise Refuse("cannot load %s (%s)" % (rel, type(e).__name__))
    return mod


def now_iso():
    return datetime.datetime.fromtimestamp(int(time.time()), datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def parse_iso(s):
    if not isinstance(s, str):
        return None
    m = re.fullmatch(r"(\d{4})-(\d\d)-(\d\d)T(\d\d):(\d\d):(\d\d)Z", s, re.ASCII)
    if not m:
        return None
    try:
        datetime.datetime(*(int(x) for x in m.groups()))
    except ValueError:
        return None
    return s


# ------------------------------------------------------------------------------------------------ arguments
def parse_args(argv):
    opts = {}
    i = 0
    while i < len(argv):
        a = argv[i]
        if a in ("--root", "--slug"):
            if i + 1 >= len(argv) or a in opts:
                raise Refuse("usage: trace_marks.py --root REPO --slug SLUG")
            opts[a] = argv[i + 1]
            i += 2
        else:
            raise Refuse("usage: trace_marks.py --root REPO --slug SLUG")
    if "--root" not in opts or "--slug" not in opts:
        raise Refuse("usage: trace_marks.py --root REPO --slug SLUG")
    if not opts["--root"] or not os.path.isdir(opts["--root"]):
        raise Refuse("the repo folder does not exist")
    if not SLUG_RX.match(opts["--slug"]):
        raise Refuse("the slug is not a plain name")
    return os.path.abspath(opts["--root"]), opts["--slug"]


# ------------------------------------------------------------------------------------------------ reads
def parse_ids(text, kind):
    """Ids of the `#### <id> · <title>` headings of one kind, outside code fences, in id order."""
    ids = []
    fence = False
    for raw in text.split("\n"):
        ln = raw.rstrip("\r")
        if FENCE.match(ln):
            fence = not fence
            continue
        if fence:
            continue
        h = HDR.match(ln)
        if h and h.group(1)[0] == kind and h.group(1) not in ids:
            ids.append(h.group(1))
    return sorted(ids, key=idkey)


def git_head(root):
    env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
    try:
        p = subprocess.run(["git", "-C", root, "rev-parse", "HEAD"], stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
                           env=env, timeout=30)
    except (OSError, subprocess.SubprocessError):
        return None
    out = p.stdout.decode("utf-8", "replace").strip()
    return out if p.returncode == 0 and HEX40.match(out) else None


def read_ledger(root):
    rows = []
    try:
        text = read_text(os.path.join(root, ".truth", "ledger.jsonl"))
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


def row_num(row):
    try:
        return int(row.get("id"))
    except (TypeError, ValueError):
        return -1


def row_report(row):
    r = row.get("report")
    if isinstance(r, str):
        try:
            r = json.loads(r)
        except ValueError:
            r = None
    return r if isinstance(r, dict) else {}


def row_commit(row):
    c = row_report(row).get("commit")
    return c if isinstance(c, str) and HEX40.match(c) else None


def rollup(words):
    """Fail beats stale beats pass; pass needs one member and every member pass; else none."""
    if "fail" in words:
        return "fail"
    if "stale" in words:
        return "stale"
    if words and all(w == "pass" for w in words):
        return "pass"
    return "none"


def status_word(s):
    if s == "pass":
        return "pass"
    if s in ("fail", "error"):
        return "fail"
    return "other"


class World:
    """Everything the writer reads, once."""

    def __init__(self, root, slug):
        self.root, self.slug = root, slug
        p = lambda sub, name: os.path.join(root, sub, name)
        self.design_rel = "docs/design/%s-design.md" % slug
        self.spec_rel = "docs/specs/%s-spec.md" % slug
        self.claims_rel = "docs/specs/%s-claims.md" % slug
        self.map_rel = "docs/specs/%s-claims-map.json" % slug
        self.checks_rel = "docs/qa/%s-checks.toml" % slug
        self.design_p, self.spec_p = p("docs/design", "%s-design.md" % slug), p("docs/specs", "%s-spec.md" % slug)
        self.claims_p = p("docs/specs", "%s-claims.md" % slug)
        self.design_text = read_text(self.design_p) if os.path.isfile(self.design_p) else None
        self.spec_text = read_text(self.spec_p) if os.path.isfile(self.spec_p) else None
        self.claims_text = read_text(self.claims_p) if os.path.isfile(self.claims_p) else None
        self.E = parse_ids(self.design_text, "E") if self.design_text is not None else []
        self.R = parse_ids(self.spec_text, "R") if self.spec_text is not None else []
        self.C = parse_ids(self.claims_text, "C") if self.claims_text is not None else []
        self.head = git_head(root)
        self.ledger = [r for r in read_ledger(root) if r.get("slug") == slug]
        self.gates = [r for r in self.ledger if r.get("op") == "gate"]
        self.signoffs = [(pos, r) for pos, r in enumerate(self.ledger) if r.get("op") == "signoff"]

    def known(self):
        return bool(self.design_text is not None or self.spec_text is not None or self.claims_text is not None
                    or self.ledger)

    def gate_by_id(self, rid, stage):
        for r in self.gates:
            if str(r.get("id")) == rid and r.get("stage") == stage:
                return r
        return None

    def latest_gate(self, stage):
        best = None
        for r in self.gates:
            if r.get("stage") == stage and (best is None or row_num(r) >= row_num(best)):
                best = r
        return best


# ------------------------------------------------------------------------------------------------ ring 0
def claims_map(w):
    mp = read_json_file(os.path.join(w.root, w.map_rel))
    out = {}
    if isinstance(mp, dict) and isinstance(mp.get("claims"), dict):
        for c, info in mp["claims"].items():
            t = info.get("tests") if isinstance(info, dict) else None
            if isinstance(t, list):
                out[c] = [x for x in t if isinstance(x, str)]
    return out


def joins(name, c):
    """The digits between test_c_<area>_ and the next `_` equal C's number as text; the area equals C's."""
    m = TESTNAME.match(name)
    pm = ID_PARTS.match(c)
    return bool(m and pm and m.group(1) == pm.group(1).lower() and m.group(2) == c.rsplit("-", 1)[1])


def ring0_lines(w, notes):
    """{(0, id): line} from the latest codebase gate row and the kept run file; notes gets the `skipped` lines."""
    row = w.latest_gate("codebase")
    if row is None or not w.C:
        return {}, None
    rid = str(row.get("id"))
    token = row_report(row).get("token")
    if token:
        notes.append("skipped %s %s" % (rid, token))
        return {}, None
    rc = row_commit(row)
    if row.get("status") == "pass" and rc is not None and w.head is not None and rc != w.head:
        notes.append("skipped %s commit" % rid)
        return {}, None
    h = row.get("input_hash")
    kf = read_json_file(os.path.join(w.root, ".truth", "trace", w.slug, "run.json"))
    if not (isinstance(h, str) and HEX64.match(h) and isinstance(kf, dict) and kf.get("schema") == "truth-trace-run/1"
            and isinstance(kf.get("results"), dict) and str(kf.get("gate_row")) == rid):
        return {}, None
    kc = kf.get("commit") if isinstance(kf.get("commit"), str) and HEX40.match(kf.get("commit")) else None
    commit = rc or kc or w.head
    if commit is None:
        return {}, None
    results = {k: v for k, v in kf["results"].items() if isinstance(k, str) and isinstance(v, str)}
    cmap = claims_map(w)
    out = {}
    for c in w.C:
        named = [k for k in results if joins(k.rpartition("::")[2], c)]
        grain = None
        if named:
            members = named
        elif cmap.get(c):
            members = [k for k in results if k.rpartition("::")[0] in cmap[c]]
            grain = "file"
        else:
            members = []
        d = {"schema": "truth-trace-mark/1", "ring": 0, "id": c, "result": rollup([status_word(results[k]) for k in members]),
             "from": rid, "input_sha256": h, "commit": commit}
        if grain:
            d["grain"] = grain
        out[(0, c)] = d
    return out, row


# ------------------------------------------------------------------------------------------------ rings 1 and 2
class QA:
    """The checks file and what the staging checker and the owner picks say, check by check."""

    def __init__(self, w):
        self.w = w
        self.ok = False
        self.qc = None
        self.tables, self.exempt, self.cf = [], [], None
        if not os.path.isfile(os.path.join(w.root, w.checks_rel)):
            return
        self.qc = load_module("vt_qa_check", "qa_check.py")
        self.ctx = self.qc.Ctx(w.root, w.slug)
        cf, _why = self.qc.gate_load(self.ctx)
        if cf is not None:
            self.cf = cf
            self.tables = [t for t in cf.tables if isinstance(t.get("id"), str)]
            ex = cf.top.get("exempt", [])
            self.exempt = [x for x in ex if isinstance(x, dict)] if isinstance(ex, list) else []
        self.ok = True

    def unknown_targets(self):
        """Requirement ids named by a check or an exemption that the spec does not hold, in file order."""
        out = []
        if self.cf is None:
            return out
        Rset = set(self.w.R)
        for t in list(self.cf.tables) + self.exempt:
            rq = t.get("requirement")
            if isinstance(rq, str) and rq not in Rset and rq not in out:
                out.append(rq)
        return out

    def ring1_words(self):
        """{check id: pass|fail|stale|other}, or None when the checker holds no verdict (every R reads none)."""
        qc, ctx, cf = self.qc, self.ctx, self.cf
        if cf is None:
            return None
        bj = qc.read_bj(ctx)
        if bj is None or qc.false_positive_hit(ctx, cf, bj):
            return None
        rj = ctx.read_json(ctx.rj_rel)
        stale = set()
        if isinstance(rj, dict) and isinstance(rj.get("results"), list):
            rj = json.loads(json.dumps(rj))
            for x in rj["results"]:
                if isinstance(x, dict) and x.get("id") in cf.ch and x.get("check_sha256") != cf.ch[x["id"]]:
                    stale.add(x["id"])
                    x["check_sha256"] = cf.ch[x["id"]]
        if qc.results_refusal(cf, bj, rj):
            return None
        ej = ctx.read_json(ctx.ej_rel)
        if not isinstance(ej, dict):
            return None
        findings = qc.ring1_findings(ctx, cf, rj, ej, True)[0]
        bad = {cid for name, cid in findings if name != "blocked"}
        blocked = {cid for name, cid in findings if name == "blocked"}
        out = {}
        for cid in cf.ids:
            if cid in stale:
                out[cid] = "stale"
            elif cid in bad:
                out[cid] = "fail"
            elif cid in blocked:
                out[cid] = "other"
            else:
                out[cid] = "pass"
        return out

    def ring2_words(self):
        """{check id: pass|fail|stale|other} from the owner picks."""
        latest, _bad = self.qc.read_picks(self.ctx)
        out = {}
        for cid in self.cf.ids:
            if cid not in latest:
                out[cid] = "other"
                continue
            ln = latest[cid][1]
            if ln.get("check_sha256") != self.cf.ch.get(cid):
                out[cid] = "stale"
            elif ln.get("finding") == "false_positive":
                out[cid] = "fail"
            elif ln.get("answer") == "pass" and ("finding" not in ln or ln["finding"] == ""):
                out[cid] = "pass"
            else:
                out[cid] = "fail"
        return out


def ring12_lines(w, qa):
    out = {}
    if not qa.ok or w.head is None:
        return out
    st = w.latest_gate("staging")
    if st is not None and isinstance(st.get("input_hash"), str) and HEX64.match(st["input_hash"]) and w.R:
        words = qa.ring1_words()
        for r in w.R:
            mem = [words[t["id"]] for t in qa.tables if t.get("requirement") == r] if words is not None else []
            out[(1, r)] = {"schema": "truth-trace-mark/1", "ring": 1, "id": r, "result": rollup(mem) if words is not None else "none",
                           "from": str(st.get("id")), "input_sha256": st["input_hash"], "commit": w.head}
    mt = w.latest_gate("mike-test")
    if mt is not None and isinstance(mt.get("input_hash"), str) and HEX64.match(mt["input_hash"]) and qa.cf is not None:
        words = qa.ring2_words()
        ids = list(w.E)
        for t in qa.tables:
            e = t.get("element")
            if isinstance(e, str) and STRICT.fullmatch(e) and e[0] == "E" and e not in ids:
                ids.append(e)
        for e in sorted(ids, key=idkey):
            mem = [words[t["id"]] for t in qa.tables if t.get("element") == e]
            out[(2, e)] = {"schema": "truth-trace-mark/1", "ring": 2, "id": e, "result": rollup(mem),
                           "from": str(mt.get("id")), "input_sha256": mt["input_hash"], "commit": w.head}
    return out


# ------------------------------------------------------------------------------------------------ ring 3
class Packets:
    """The review packets of the slug and the sign-off words of the ledger."""

    def __init__(self, w):
        self.w = w
        self.good = []  # (number, object) in number order
        pdir = os.path.join(w.root, "docs", "design", "review")
        found = []
        try:
            for n in os.listdir(pdir):
                m = PACKET_NAME.match(n)
                if m and m.group(1) == w.slug and os.path.isfile(os.path.join(pdir, n)):
                    found.append((int(m.group(2)), n))
        except OSError:
            pass
        for num, n in sorted(found):
            obj = read_json_file(os.path.join(pdir, n))
            if self.shape_ok(obj):
                self.good.append((num, obj))
        self.block_sha = {}
        if self.good and w.design_text is not None:
            dc = load_module("vt_design_check", "../../design-docs/scripts/design_check.py")
            for e, lines in dc.rs_element_blocks(w.design_text).items():
                self.block_sha[e] = dc.rs_block_sha(lines)

    @staticmethod
    def shape_ok(obj):
        if not (isinstance(obj, dict) and obj.get("schema") == "truth-design-packet/1"
                and isinstance(obj.get("id", ""), str) and isinstance(obj.get("elements"), list)):
            return False
        for el in obj["elements"]:
            if not (isinstance(el, dict) and isinstance(el.get("id"), str) and isinstance(el.get("sha256"), str)
                    and isinstance(el.get("signers"), list)):
                return False
        wd = obj.get("withdrawals", [])
        return isinstance(wd, list) and all(isinstance(x, dict) for x in wd)

    def pid(self, num):
        return "P-%s-%02d" % (self.w.slug, num)

    def by_pid(self, pid):
        for num, obj in self.good:
            if self.pid(num) == pid:
                return num, obj
        return None

    def entry(self, obj, e):
        for el in obj["elements"]:
            if el["id"] == e:
                return el
        return None

    def signer_word(self, e, signers):
        if not signers:
            return "none"
        latest = {}
        reopen = -1
        for pos, row in self.w.signoffs:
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
        if any(x == "no" for x in words):
            return "no"
        if all(x == "yes" for x in words):
            return "yes"
        return "none"

    def withdrawn(self, e):
        return bool(self.good) and any(x.get("id") == e for x in self.good[-1][1].get("withdrawals", []))

    def word_in(self, e, obj):
        """The result word of E on one packet's entry: pass, fail, stale or none."""
        el = self.entry(obj, e)
        if el is None or self.withdrawn(e):
            return "none"
        if self.block_sha.get(e) != el["sha256"]:
            return "stale"
        sw = self.signer_word(e, [s for s in el["signers"] if isinstance(s, str)])
        return {"yes": "pass", "no": "fail", "none": "none"}[sw]

    def lines(self):
        out = {}
        w = self.w
        if not self.good or w.head is None:
            return out
        for e in w.E:
            if self.withdrawn(e):
                continue
            pick = None
            for num, obj in reversed(self.good):
                el = self.entry(obj, e)
                if el is None:
                    continue
                if pick is None:
                    pick = (num, obj, el)
                if self.block_sha.get(e) is not None and el["sha256"] == self.block_sha[e]:
                    pick = (num, obj, el)
                    break
            if pick is None or not HEX64.match(pick[2]["sha256"]):
                continue
            num, obj, el = pick
            out[(3, e)] = {"schema": "truth-trace-mark/1", "ring": 3, "id": e, "result": self.word_in(e, obj),
                           "from": self.pid(num), "input_sha256": el["sha256"], "commit": w.head}
        return out


# ------------------------------------------------------------------------------------------------ the marks file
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


def read_marks(m_path):
    """(numbered lines [(n, bytes, has_lf)], raw bytes)."""
    if os.path.islink(m_path) or os.path.isdir(m_path):
        raise Refuse("the marks file is a link or a folder")
    if not os.path.exists(m_path):
        return [], b""
    with open(m_path, "rb") as f:
        raw = f.read()
    parts = raw.split(b"\n")
    tail = parts.pop()
    numbered = [(n, p, True) for n, p in enumerate(parts, 1)]
    if tail:
        numbered.append((len(parts) + 1, tail, False))
    return numbered, raw


def check_lines(w, numbered, desired, packets, m_path):
    """Findings for every line of M: [(n, code, id or None)], plus the latest good record per key."""
    found = []
    latest = {}
    last_n = {}
    for n, lb, has_lf in numbered:
        if not has_lf:
            found.append((n, "no_final_lf", None))
            continue
        rec = mark_record(lb)
        if rec is None:
            found.append((n, "bad_marks_line", None))
            continue
        latest[(rec["ring"], rec["id"])] = rec
        last_n[(rec["ring"], rec["id"])] = n
        r, i = rec["ring"], rec["id"]
        if r in STAGE:
            row = w.gate_by_id(rec["from"], STAGE[r])
            if row is None:
                found.append((n, "no_row", i))
                continue
            if rec["input_sha256"] != row.get("input_hash"):
                found.append((n, "hash_mismatch", i))
            if r == 0:
                rc = row_commit(row)
                if rc is not None and rec["commit"] != rc:
                    found.append((n, "commit_mismatch", i))
        else:
            hit = packets.by_pid(rec["from"])
            if hit is None:
                found.append((n, "no_packet", i))
                continue
            el = packets.entry(hit[1], i)
            if el is None or rec["input_sha256"] != el["sha256"]:
                found.append((n, "hash_mismatch", i))
    bad_at = {(n) for n, _c, _i in found}
    for key, rec in latest.items():
        n = last_n[key]
        if n in bad_at:
            continue
        r, i = key
        if r in STAGE:
            want = desired.get(key)
            # a source that vanished reads none: the writer then appends that line, so it never counts as a fault
            if want and want["result"] != "none" and want["from"] == rec["from"] \
                    and want["input_sha256"] == rec["input_sha256"] and want["result"] != rec["result"]:
                found.append((n, "result_mismatch", i))
        else:
            hit = packets.by_pid(rec["from"])
            if hit is not None and packets.block_sha.get(i) == rec["input_sha256"] \
                    and packets.word_in(i, hit[1]) != rec["result"]:
                found.append((n, "result_mismatch", i))
    found.sort(key=lambda x: (x[0], x[1]))
    return found, latest


def same_but_at(a, b):
    """True when two lines differ at most in `at`; with the same input hash, `from` alone does not count."""
    skip = {"at"}
    if a.get("input_sha256") == b.get("input_sha256"):
        skip.add("from")
    return {k: v for k, v in a.items() if k not in skip} == {k: v for k, v in b.items() if k not in skip}


def ensure_gitignore(root):
    gi = os.path.join(root, ".truth", ".gitignore")
    os.makedirs(os.path.dirname(gi), exist_ok=True)
    old = b""
    if os.path.isfile(gi):
        with open(gi, "rb") as f:
            old = f.read()
    if "trace/" in old.decode("utf-8", "replace").split("\n"):
        return
    add = (b"" if not old or old.endswith(b"\n") else b"\n") + b"trace/\n"
    with open(gi, "ab") as f:
        f.write(add)


# ------------------------------------------------------------------------------------------------ main
def run(root, slug):
    w = World(root, slug)
    if not w.known():
        raise Refuse("unknown slug: nothing of it in the repo")
    ensure_gitignore(root)  # C-VTRACE-11: every run for a known slug, fault or no append included
    qa = QA(w)
    packets = Packets(w)
    notes = []
    desired, _row = ring0_lines(w, notes)
    desired.update(ring12_lines(w, qa))
    desired.update(packets.lines())
    for n in notes:
        sys.stdout.write(n + "\n")
    m_path = os.path.join(root, ".truth", "trace", slug, "marks.jsonl")
    numbered, _raw = read_marks(m_path)
    found, latest = check_lines(w, numbered, desired, packets, m_path)
    out = ["marks_line %d %s%s" % (n, code, (" " + i) if i else "") for n, code, i in found]
    out += ["unknown_target " + t for t in qa.unknown_targets()]
    if out:
        sys.stdout.write("\n".join(out) + "\n")
        return 1
    at = now_iso()
    new = []
    for key in sorted(desired, key=lambda k: (k[0], idkey(k[1]))):
        d = desired[key]
        if key in latest and same_but_at(latest[key], d):
            continue
        line = dict(d, at=at)
        text = json.dumps(line, sort_keys=True, separators=(", ", ": "))
        if len(text.encode("utf-8")) > MARK_MAX or mark_record(text.encode("utf-8")) is None:
            raise Refuse("the writer built a line outside the shape for %s" % d["id"])
        new.append(text + "\n")
    if new:
        os.makedirs(os.path.dirname(m_path), exist_ok=True)
        with open(m_path, "ab") as f:
            f.write("".join(new).encode("utf-8"))
    sys.stdout.write("marks: appended %d line(s)\n" % len(new))
    return 0


def main(argv):
    if any(a in ("-h", "--help") for a in argv):
        sys.stdout.write(__doc__)
        return 0
    try:
        root, slug = parse_args(argv)
        return run(root, slug)
    except Refuse as e:
        sys.stderr.write("trace_marks.py: %s\n" % e)
        return 2
    except OSError as e:
        sys.stderr.write("trace_marks.py: %s\n" % type(e).__name__)
        return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
