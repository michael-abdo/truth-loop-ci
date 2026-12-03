"""execute.workflow.js lets later units' test ids read red: tests for C-GLUE-01, C-GLUE-02 and C-GLUE-03 of
docs/specs/loop-glue-claims.md (lane `execute`; sections 0.1, 0.3, 0.4, 1, 5 and 6 of that doc).

EX = execute.workflow.js beside this file; EXECUTE_WORKFLOW=<path to a scratch copy> points every test at another text
(the mutation sweep, or the sample written out by write_sample(path): every test reads green on it). EX0 = the same
file at base 09ee981b, read by `git show` (replace refs off) and checked against the full sha256 the claims header pins
before any test uses it.

Evidence (0.4: E3 + E1). Each run is a separate node process in a fresh temp folder, 60 s at most (a timeout reads red,
never a retry: R13; node or git absent reads red, never a skip: R1):
- the stub runtime: STUB_JS of test_handoff_anchor.py (the EX stub of 0.3), imported and patched at anchors that each
  occur exactly once (never a pasted copy): each call's opts go into the record, a lens answers the row's own verdict
  for a label the row names, a relay whose label the row answers runs no command, `args` is a Proxy that records
  every key the run reads, and each unit of args.units is a Proxy that records every key read from it. The row
  answers anchor:start and every guard:<tag>:<key> itself (0.3), so no repo exists.
- EX's own text (C-GLUE-03 (e)): a small JS lexer blanks comments and the text of strings, templates and regexes; then
  every `args` must read `args.<name>` or `args[<quoted name>]` with a name from today's nine, or stand as `!args`.

Oracles (R17): EX0 (the differential: the same row, args and stub answers on both texts); the RULE line, read from the
claims doc's section 0.1 at test time; the row ids each claim's section defines, read from the doc at test time (a row
the doc adds or drops reads red, R10); L_i by the doc's definition and as each row states it (the descriptor, cross-
checked); the rows, texts and statuses of the descriptors fixtures/known-bad/<claim id>.execute.json, one per claim.
Nothing expected comes from EX's own output.

Every row: C-GLUE-02 and C-GLUE-03 hold "in every row", and C-GLUE-01 holds in every row with two or more units, so
beside their own rows each also runs its predicate on the rows of the other claims (sweep_problems; a mutant's
`sweep_rows` shows that half can say no too; sweep_registry_problems lists every row that runs a unit with later ids).

Can say NO (R6, R18): each row is a B_f; on EX0 (the null-target) every 01 row reads red. The faults in each
descriptor's `mutants` are planted in a sample of the change written here from the doc as patches over EX0
(SAMPLE_PATCHES; test-only, never shipped, never the build): the sample meets every named row, each fault turns its
named rows red for its named reason and still parses; an `oracle` entry perturbs one expected value instead.

Red today by design (0.4): EX = EX0 adds no rule line, so every 01 row reads red. The 02 and 03 halves hold today (EX0
against EX0), so each 02 and 03 test, and each mutant test, ends with row 01a on EX, which reads red until the build.
"""
import functools
import hashlib
import json
import os
import re
import subprocess
import sys
import tempfile

import pytest

_TT = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "truth-telling", "scripts"))
if _TT not in sys.path:
    sys.path.append(_TT)  # the one shared base resolver lives beside the truth-telling tests

from loop_glue_pins import resolve as resolve_base  # noqa: E402  the base by commit id, else by plugin tree hash
from test_handoff_anchor import EXPORT_DECL, STATUSES, STUB_JS, clean_env, expand, git, node_path
from test_handoff_anchor import REPO as REPO_TOP

HERE = os.path.dirname(os.path.abspath(__file__))
PLUGIN = os.path.normpath(os.path.join(HERE, "..", "..", ".."))
EX_PATH = os.environ.get("EXECUTE_WORKFLOW") or os.path.join(HERE, "execute.workflow.js")
CLAIMS_DOC = os.path.join(PLUGIN, "docs", "specs", "loop-glue-claims.md")
FIXTURES = os.path.join(PLUGIN, "fixtures", "known-bad")
BASE_COMMIT = "09ee981b3116bc5b6eb94227a89be8586c3dd5c4"  # claims header: Today = base 09ee981b of truth-loop/v2
BASE_SHA256 = "20a00d881b2224b660c876cc6be643f83e802c75e961c15a783069d76b3a8878"  # claims header: EX at the base
NODE_TIMEOUT = 60  # seconds per stub run (0.4)

C01, C02, C03 = "C-GLUE-01", "C-GLUE-02", "C-GLUE-03"
ROWS = {  # the doc's rows (rows-listed guard, R10): a row the descriptor lacks reads red, so does a row it adds
    C01: ["01a", "01b", "01c", "01d", "01e", "01f", "01g", "01h", "01i", "01j", "01k"],
    C02: ["02a", "02b", "02c", "02d", "02e"],
    C03: ["03a", "03b", "03c", "03d", "03e", "03f", "03g"],
}
PAIR = (C01, "01a")  # a half that holds today pairs with this row, which needs the build (0.4)
CASE_KEYS = {"name", "why", "setup", "expect", "today"}
ALLOWED_ARGS = ("repo", "handoff", "check_script", "units", "legacy_handoff", "model", "reviewModel", "trailer",
                "build_commands")  # C-GLUE-03 (e): the only keys EX0 (today's execute) may read from args: the scanner's oracle
BUILT_ARGS = ALLOWED_ARGS + ("blind_lens",)  # retired by C-GLB-11 (d): the built EX may read those nine plus blind_lens
ALLOWED_UNIT_KEYS = ("key", "spec", "test_ids")  # C-GLUE-03 (e): the only keys EX may read from one unit

# Every row's args (invented; no repo exists: the row answers each relay label itself, 0.3).
REPO_ARG, HANDOFF_ARG, CHECK_ARG = "acme-repo", "docs/x-handoff.json", "acme-tools/check_handoff.py"
START = "0123456789abcdef0123456789abcdef01234567"  # anchor:start's commit
DIGEST = hashlib.sha256(b"acme handoff").hexdigest()  # worktree, index and head of the anchored handoff
OTHER = hashlib.sha256(b"acme handoff, rewritten").hexdigest()  # 03d: another worktree digest
TOKENS = {"@COMMIT@": START, "@DIGEST@": DIGEST, "@OTHER@": OTHER}

# Problem phrases (a mutant names the one its rows must show).
P_RULE = "is not today's prompt plus exactly the one rule line"
P_SAME = "differs from today's prompt"
P_LABELS = "labels differ from today's"
P_OPTS = "options differ from today's"
P_RETURNED = "returned differs from today's"
P_ROW = "returned differs from the doc's row"
P_LOGS = "logs differ from today's"
P_THREW = "throw differs from today's"
P_ARGS = "reads args outside today's keys"
P_UNITS = "reads unit keys outside today's"
P_DOCROWS = "differ from the doc's rows"
P_SWEEP = "sits in no every-row sweep"
P_PHASES = "phase titles differ from today's"
P_RECORD = "record differs from row 01a's on the same text"

# ---- the EX stub (0.3): the house runtime, patched at anchors that occur once ---------------------------------------
ARGS_PROXY = r'''const readKey = (k) => argReads.push(typeof k === 'symbol' ? `(symbol) ${String(k)}` : k)
const watchUnit = (u, n) => (u === null || typeof u !== 'object') ? u : new Proxy(u, {
  get(t, k, r) { unitReads.push([n, 'get', typeof k === 'symbol' ? String(k) : k]); return Reflect.get(t, k, r) },
  has(t, k) { unitReads.push([n, 'has', String(k)]); return Reflect.has(t, k) },
  ownKeys(t) { unitReads.push([n, 'ownKeys', '']); return Reflect.ownKeys(t) },
  getOwnPropertyDescriptor(t, k) { unitReads.push([n, 'descriptor', String(k)]); return Reflect.getOwnPropertyDescriptor(t, k) },
})
const parsedArgs = sc.args_absent ? undefined : innerParse(JSON.stringify(sc.args))
if (parsedArgs !== null && typeof parsedArgs === 'object' && Array.isArray(parsedArgs.units)) parsedArgs.units = parsedArgs.units.map(watchUnit)
ctx.args = sc.args_absent ? undefined : new Proxy(parsedArgs, {
  get(t, k, r) { readKey(k); return Reflect.get(t, k, r) },
  has(t, k) { readKey(`(in) ${String(k)}`); return Reflect.has(t, k) },
  ownKeys(t) { argReads.push('(own keys)'); return Reflect.ownKeys(t) },
  getOwnPropertyDescriptor(t, k) { readKey(`(descriptor) ${String(k)}`); return Reflect.getOwnPropertyDescriptor(t, k) },
})
'''
STUB_PATCHES = (
    ("const logCalls = []\n",
     "const logCalls = []\nconst argReads = []\nconst unitReads = []\nconst phaseCalls = []\n"),
    ("  const rec = { i: calls.length, label, prompt: text, schema: copy(o.schema), kind: 'other' }\n",
     "  const rec = { i: calls.length, label, prompt: text, schema: copy(o.schema), kind: 'other', opts: copy(o) }\n"),
    ("    answer = copy(sc.block.includes(lab) ? BLOCK : PASS)\n",
     "    answer = own(sc.answers, lab) ? copy(sc.answers[lab]) : copy(sc.block.includes(lab) ? BLOCK : PASS)\n"),
    ("    if (rec.command !== null) {\n", "    if (rec.command !== null && !own(sc.answers, lab)) {\n"),
    ("ctx.args = sc.args_absent ? undefined : innerParse(JSON.stringify(sc.args))\n", ARGS_PROXY),
    ("function phase(title) { return String(title) }",
     "function phase(title) { phaseCalls.push([calls.length, String(title)]); return String(title) }"),
    ("Object.assign(result, { calls, logs, log_calls: logCalls })",
     "Object.assign(result, { calls, logs, log_calls: logCalls, arg_reads: argReads, unit_reads: unitReads, "
     "phase_calls: phaseCalls })"),
)


def apply_edits(text, edits, what):
    for find, replace in edits:
        assert text.count(find) == 1, f"{what}: the anchor must occur exactly once: {short(find, 160)!r}"
        text = text.replace(find, replace)
    return text


@functools.lru_cache(maxsize=None)
def stub_js():
    return apply_edits(STUB_JS, STUB_PATCHES, "the house EX stub (0.3)")


# ---- texts and oracles -----------------------------------------------------------------------------------------------
def short(v, n=300):
    s = v if isinstance(v, str) else json.dumps(v, ensure_ascii=False)
    return s if len(s) <= n else s[:n] + f"... ({len(s)} chars)"


def read_text(path):
    with open(path, encoding="utf-8") as f:
        return f.read()


def ex_text():
    return read_text(EX_PATH)


@functools.lru_cache(maxsize=None)
def base_text():
    """EX0 by `git show` (replace refs off), checked against the claims header's full digest before any use."""
    data = git(HERE, "show", f"{resolve_base(BASE_COMMIT)}:./execute.workflow.js").stdout
    assert hashlib.sha256(data).hexdigest() == BASE_SHA256, "EX0: git printed a text other than the one the claims pin"
    return data.decode("utf-8")


@functools.lru_cache(maxsize=None)
def rule_template():
    """RULE(L) as the claims doc's section 0.1 writes it: the one line of its text block, `${J(L)}` marking the list."""
    lines = read_text(CLAIMS_DOC).split("\n")
    at = [k for k, line in enumerate(lines) if line.startswith("- **RULE(L)**")]
    assert len(at) == 1, f"claims doc 0.1: {len(at)} RULE(L) definitions, want one"
    k = at[0]
    assert lines[k + 1] == "  ```text" and lines[k + 3] == "  ```", "claims doc 0.1: RULE(L) is no one-line text block"
    line = lines[k + 2]
    assert line.startswith("  ") and not line[2:3].isspace(), "claims doc 0.1: RULE(L)'s line moved"
    t = line[2:]
    assert t.count("${J(L)}") == 1 and t.count("${") == 1, "claims doc 0.1: RULE(L) marks one value, J(L)"
    return t


def J(x):
    """J(x) = JSON.stringify(x) (0.1)."""
    return json.dumps(x, separators=(",", ":"), ensure_ascii=False)


def rule(later, oracle):
    t = rule_template()
    for old, new in oracle.get("rule_word", []):  # null-oracle: one word of RULE changed
        assert old in t, f"oracle: {old!r} is no word of RULE"
        t = t.replace(old, new, 1)
    return t.replace("${J(L)}", J(later))


def later_lists(units):
    """L_i by 0.1: walk the later units in order, each one's test_ids in order; keep an id E_i lacks and L_i lacks."""
    out = {}
    for i, u in enumerate(units):
        green = {x for v in units[: i + 1] for x in v.get("test_ids", [])}
        later = []
        for v in units[i + 1:]:
            for x in v.get("test_ids", []):
                if x not in green and x not in later:
                    later.append(x)
        out[u["key"]] = later
    return out


def later_by_position(units):
    """L_i of 0.1 for each position i, as a list (a repeated unit key gives two positions; later_lists, keyed by the
    unit key, serves the rows whose keys differ)."""
    out = []
    for i in range(len(units)):
        green = {x for v in units[: i + 1] for x in v.get("test_ids", [])}
        later = []
        for v in units[i + 1:]:
            for x in v.get("test_ids", []):
                if x not in green and x not in later:
                    later.append(x)
        out.append(later)
    return out


FIVE = re.compile(r"implement:(?P<a>[^:]+)|fix:(?P<b>[^:]+):r[1-9][0-9]*|"
                  r"verify:(?:spec|rules|tests):(?P<c>[^:]+)(?::r[1-9][0-9]*)?")
GUARD = re.compile(r"guard:[^:]+:(?P<k>[^:]+)")


def kind_of(label):
    """('five', key) for the five kinds of 0.1, ('relay', key or None) for anchor:start and guards, else ('other')."""
    m = FIVE.fullmatch(label or "")
    if m:
        return "five", m.group("a") or m.group("b") or m.group("c")
    if label == "anchor:start":
        return "relay", None
    m = GUARD.fullmatch(label or "")
    return ("relay", m.group("k")) if m else ("other", None)


def inserted(t, p, x):
    """Insert(T, P, X) of 0.1: some index k has lines(P)[k] = X, and lines(P) without index k = lines(T)."""
    lt, lp = t.split("\n"), p.split("\n")
    return len(lp) == len(lt) + 1 and any(lp[k] == x and lp[:k] + lp[k + 1:] == lt for k in range(len(lp)))


def change_detail(t, p, x=None):
    lt, lp = t.split("\n"), p.split("\n")
    new = [line for line in lp if line not in lt][:3]
    gone = [line for line in lt if line not in lp][:3]
    seen = f"; the rule line occurs {lp.count(x)} times" if x is not None else ""
    return f"{len(lp)} lines vs today's {len(lt)}{seen}; new lines: {short(new, 500)}; lines gone: {short(gone, 500)}"


# ---- C-GLUE-03 (e): what EX's text reads from args ------------------------------------------------------------------
EXPR_WORDS = {"return", "typeof", "instanceof", "in", "of", "new", "delete", "void", "throw", "case", "do", "else",
              "yield", "await"}  # a `/` after one of these opens a regex


def mask_js(text):
    """`text` with each comment and the inside of each string, template and regex literal blanked (same length, lines
    kept); a template's ${...} parts stay code; quote marks stay, so a quoted key can be read from `text` itself."""
    out = list(text)
    n = len(text)

    def blank(a, b):
        for k in range(a, min(b, n)):
            if out[k] != "\n":
                out[k] = " "

    def template(i):
        while i < n:
            c = text[i]
            if c == "\\":
                blank(i, i + 2)
                i += 2
            elif c == "`":
                return i + 1
            elif text.startswith("${", i):
                i = code(i + 2, True)
            else:
                blank(i, i + 1)
                i += 1
        return i

    def code(i, in_template):
        depth, last = 0, "op"
        while i < n:
            c = text[i]
            if c.isspace():
                i += 1
            elif text.startswith("//", i):
                j = text.find("\n", i)
                j = n if j < 0 else j
                blank(i, j)
                i = j
            elif text.startswith("/*", i):
                j = text.find("*/", i + 2)
                j = n if j < 0 else j + 2
                blank(i, j)
                i = j
            elif c in "'\"":
                j = i + 1
                while j < n and text[j] not in (c, "\n"):
                    j += 2 if text[j] == "\\" else 1
                blank(i + 1, j)
                i, last = j + 1, "x"
            elif c == "`":
                i, last = template(i + 1), "x"
            elif c == "/" and last == "op":
                j, cls = i + 1, False
                while j < n and text[j] != "\n":
                    d = text[j]
                    if d == "\\":
                        j += 2
                        continue
                    if d == "[":
                        cls = True
                    elif d == "]":
                        cls = False
                    elif d == "/" and not cls:
                        break
                    j += 1
                blank(i + 1, j)
                i = j + 1
                while i < n and (text[i].isalnum() or text[i] == "_"):
                    i += 1
                last = "x"
            elif c == "{":
                depth, i, last = depth + 1, i + 1, "op"
            elif c == "}":
                if in_template and depth == 0:
                    return i + 1
                depth, i, last = depth - 1, i + 1, "op"
            elif c.isalnum() or c in "_$":
                j = i
                while j < n and (text[j].isalnum() or text[j] in "_$"):
                    j += 1
                last = "op" if text[i:j] in EXPR_WORDS else "x"
                i = j
            elif c in ")]":
                i, last = i + 1, "x"
            else:
                i, last = i + 1, "op"
        return i

    code(0, False)
    return "".join(out)


ARGS_WORD = re.compile(r"(?<![\w$])args(?![\w$])")
IDENT = re.compile(r"[A-Za-z_$][\w$]*")


def skip_space(m, k):
    while k < len(m) and m[k].isspace():
        k += 1
    return k


def args_uses(text):
    """Each use of `args` in EX's code: (form, name, line); form = dot, index, computed, not (`!args`) or bare."""
    m = mask_js(text)
    uses = []
    for mt in ARGS_WORD.finditer(m):
        line = m.count("\n", 0, mt.start()) + 1
        k = skip_space(m, mt.end())
        if m.startswith("?.", k):
            k = skip_space(m, k + 2)
            if not m.startswith("[", k):
                w = IDENT.match(m, k)
                uses.append(("dot", w.group(0) if w else None, line))
                continue
        elif m.startswith(".", k) and not m.startswith("...", k):
            w = IDENT.match(m, skip_space(m, k + 1))
            uses.append(("dot", w.group(0) if w else None, line))
            continue
        if m.startswith("[", k):
            q = skip_space(m, k + 1)
            if q < len(m) and m[q] in "'\"`":
                e = m.find(m[q], q + 1)
                name = text[q + 1:e] if e > q else None
                if name is not None and "\\" not in name and "${" not in name and m[skip_space(m, e + 1):][:1] == "]":
                    uses.append(("index", name, line))
                    continue
            uses.append(("computed", None, line))
            continue
        b = mt.start() - 1
        while b >= 0 and m[b].isspace():
            b -= 1
        uses.append(("not" if b >= 0 and m[b] == "!" else "bare", None, line))
    return uses


def arg_violations(text):
    return [(form, name, line) for form, name, line in args_uses(text)
            if not (form == "not" or (form in ("dot", "index") and name in BUILT_ARGS))]


def static_args_problems(text):
    """C-GLUE-03 (e), text half; the scanner first reads EX0 right (all nine names, nothing else), so a scanner that
    blanks too much or too little reads red instead of passing over nothing (T2)."""
    p = []
    base = args_uses(base_text())
    if arg_violations(base_text()) or {n for f, n, _ in base if f in ("dot", "index")} != set(ALLOWED_ARGS):
        p.append(f"the args scanner misreads EX0 (its oracle): {short(base, 600)}")
    uses = args_uses(text)
    if not uses:
        p.append(f"{P_ARGS}: the scan found no use of args at all (a vacuous scan, T2)")
    for form, name, line in arg_violations(text):
        p.append(f"{P_ARGS}: line {line}: {form} {name!r} (each read must be args.<name> or args[<quoted name>] "
                 f"with a name from {list(BUILT_ARGS)}; no destructuring, alias or spread)")
    return p


def read_problems(rec, which):
    """C-GLUE-03 (e), run half: every key the run read from the args Proxy is one of today's nine or blind_lens (C-GLB-11 (d))."""
    bad = []
    for k in rec["arg_reads"]:
        name = k
        for pre in ("(in) ", "(descriptor) "):
            name = name[len(pre):] if name.startswith(pre) else name
        if name not in BUILT_ARGS:
            bad.append(k)
    return [f"{P_ARGS}: {which} read {sorted(set(bad))} from args"] if bad else []


def unit_read_problems(rec, which):
    """C-GLUE-03 (e), run half, units: every read of a unit (a get, a `in`, a descriptor) names `key`, `spec` or
    `test_ids`. A copy of a unit (spread, JSON round trip, Object.keys) reads every key it holds, so on a row whose
    units carry extra keys it reads red too; a read whose value goes nowhere reads red as well (the record cannot show it)."""
    bad = sorted({f"{kind} {name}" for _, kind, name in rec["unit_reads"]
                  if kind != "ownKeys" and name not in ALLOWED_UNIT_KEYS})
    return [f"{P_UNITS}: {which} read {bad} from a unit"] if bad else []


# ---- descriptors (section 5) and rows --------------------------------------------------------------------------------
@functools.lru_cache(maxsize=None)
def descriptor(cid):
    path = os.path.join(FIXTURES, f"{cid}.execute.json")
    if not os.path.isfile(path):
        return None
    with open(path, encoding="utf-8") as f:
        return json.load(f)


@functools.lru_cache(maxsize=None)
def doc_rows(cid):
    """The row ids the claims doc defines for `cid`: each `- 01a` bullet and each inline `02a:` / `03a =` between the
    claim's **Rows.** and **Violation.** lines (read at test time, so a row added to or dropped from the doc reads red)."""
    text = read_text(CLAIMS_DOC)
    head = re.search(rf"^#### {re.escape(cid)} · .*$", text, re.M)
    assert head, f"claims doc: no section for {cid}"
    nxt = re.search(r"^#### ", text[head.end():], re.M)
    sec = text[head.end(): head.end() + nxt.start()] if nxt else text[head.end():]
    a, b = sec.find("**Rows.**"), sec.find("**Violation.**")
    assert 0 <= a < b, f"claims doc: {cid} has no Rows. before Violation."
    n = re.escape(cid[-2:])
    rows = sec[a:b]
    return tuple(sorted(set(re.findall(rf"(?m)^- ({n}[a-z])\b", rows))
                        | set(re.findall(rf"(?<![\w-])({n}[a-z])(?=\s*[:=])", rows))))


def sweep_registry_problems(oracle=None):
    """R10 for C-GLUE-01's every-row sweep: a row of C-GLUE-02 or C-GLUE-03 that runs a unit with later ids and throws
    nowhere either sits in SWEEP_ROWS[C01] or repeats the setup of a C-GLUE-01 row (whose own check covers it)."""
    swept = [r for r in SWEEP_ROWS[C01] if r != (oracle or {}).get("sweep_drop")]  # null-oracle: one swept row dropped
    own = {json.dumps(c.get("setup"), sort_keys=True) for c in (descriptor(C01) or {}).get("cases", [])}
    p = []
    for cid in (C02, C03):
        for c in (descriptor(cid) or {}).get("cases", []):
            setup = c.get("setup") or {}
            if "throws" in (c.get("expect") or {}) or not any(later_lists(setup.get("units", [])).values()):
                continue
            if c.get("name") not in swept and json.dumps(setup, sort_keys=True) not in own:
                p.append(f"{cid} row {c.get('name')}: runs a unit with later ids, repeats no setup of a 01 row and "
                         f"{P_SWEEP} (R10: the rows the 01 every-row check covers)")
    return p


def descriptor_problems(cid, oracle=None):
    d = descriptor(cid)
    if d is None:
        return [f"{cid}: fixtures/known-bad/{cid}.execute.json is missing (rows-listed guard, R10)"]
    p = []
    if d.get("claim") != cid or d.get("lane") != "execute":
        p.append(f"{cid}: descriptor claim {d.get('claim')!r} / lane {d.get('lane')!r}")
    doc = [r for r in doc_rows(cid) if r != (oracle or {}).get("doc_rows_drop")]  # null-oracle: one doc row lost
    doc += [(oracle or {})["doc_rows_add"]] if (oracle or {}).get("doc_rows_add") else []  # null-oracle: one row made up
    if sorted(doc) != sorted(ROWS[cid]):
        p.append(f"{cid}: this file's ROWS {sorted(ROWS[cid])} {P_DOCROWS}: the doc defines {sorted(doc)} "
                 f"(R10: a row the doc adds must get a test, a row it drops must go)")
    names = [c.get("name") for c in d.get("cases", [])]
    if set(names) != set(ROWS[cid]):
        p.append(f"{cid}: descriptor rows {sorted(set(names))} differ from this file's rows {ROWS[cid]} (R10)")
    if cid == C01:
        p += sweep_registry_problems(oracle)
    for c in d.get("cases", []):
        if set(c) != CASE_KEYS or not all(isinstance(c.get(k), str) and c[k].strip() for k in ("why", "today")):
            p.append(f"{cid} {c.get('name')}: case keys {sorted(c)}; each case carries a why and a today")
    inner = json.dumps([d.get("cases"), d.get("mutants")], ensure_ascii=False)
    if re.search(r"(?i)\bc[-_ ]glue", inner):
        p.append(f"{cid}: a case or mutant names an id of this family (5)")
    for leak in {os.path.expanduser("~"), REPO_TOP}:
        if leak in inner:
            p.append(f"{cid}: a case or mutant holds an absolute path of this machine (5)")
    return p


def cases_of(cid, row):
    return [c for c in (descriptor(cid) or {}).get("cases", []) if c.get("name") == row]


def claim_of(row):
    return {"01": C01, "02": C02, "03": C03}[row[:2]]


def relay_answer(descends):
    return {"commit": START, "path": HANDOFF_ARG, "worktree": DIGEST, "index": DIGEST, "head": DIGEST,
            "descends": descends, "version": 2, "check_exit": 0, "check": {"ok": True, "fixtures": "ok"},
            "process_exit": 0}


def scenario(setup, cwd):
    s = expand(setup, TOKENS)
    units = [dict(u) for u in s["units"]]
    args = {"repo": REPO_ARG, "handoff": HANDOFF_ARG, "check_script": CHECK_ARG, "units": units}
    args.update(s.get("args", {}))
    for k in s.get("drop", []):
        args.pop(k, None)
    answers = {"anchor:start": relay_answer(None)}
    for u in units:
        for tag in ("impl", "fix1", "fix2"):
            answers[f"guard:{tag}:{u.get('key')}"] = relay_answer(True)
    for label, patch in s.get("relay", {}).items():
        answers[label] = dict(answers[label], **patch)
    answers.update(s.get("answers", {}))
    return {"args": args, "args_absent": False, "cwd": cwd, "env": {}, "ops": {}, "answers": answers, "patch": {},
            "block": list(s.get("block", []))}


_RUNS = {}


def run(text, setup, tmpf):
    """One stub run of `text` on a row's setup: (record, problem). One run per text and case; a fresh folder each."""
    key = (hashlib.sha256(text.encode("utf-8")).hexdigest(), json.dumps(setup, sort_keys=True))
    if key not in _RUNS:
        _RUNS[key] = run_once(text, setup, tempfile.mkdtemp(prefix="glue-ex-", dir=str(tmpf.getbasetemp())))
    return _RUNS[key]


def run_once(text, setup, work):
    node = node_path()
    cwd = os.path.join(work, "cwd")
    os.makedirs(cwd)
    files = {n: os.path.join(work, n) for n in ("stub.cjs", "body.js", "scenario.json")}
    for n, data in (("stub.cjs", stub_js()), ("body.js", EXPORT_DECL.sub("", text)),
                    ("scenario.json", json.dumps(scenario(setup, cwd), ensure_ascii=False))):
        with open(files[n], "w", encoding="utf-8") as f:
            f.write(data)
    try:
        p = subprocess.run([node, files["stub.cjs"], files["body.js"], files["scenario.json"]], cwd=work,
                           env=clean_env(), stdin=subprocess.DEVNULL, capture_output=True, encoding="utf-8",
                           timeout=NODE_TIMEOUT)
    except subprocess.TimeoutExpired:
        return None, f"the stub run passed {NODE_TIMEOUT} s: red, never a retry (R13)"
    lines = p.stdout.splitlines()
    if p.returncode != 0 or len(lines) != 1:
        return None, f"the stub runtime failed: exit {p.returncode}: {p.stderr[-1500:]}"
    rec = json.loads(lines[0])
    if "arg_reads" not in rec or "unit_reads" not in rec or "phase_calls" not in rec \
            or any("opts" not in c for c in rec["calls"]):
        return None, "the patched stub record lacks opts, arg_reads, unit_reads or phase_calls (0.3)"
    return rec, None


# ---- the checks, one per claim ---------------------------------------------------------------------------------------
def labels(rec):
    return [c["label"] for c in rec["calls"]]


def by_label(rec):
    out = {}
    for c in rec["calls"]:
        out.setdefault(c["label"], c)
    return out


def paired(rec, rec0):
    """(call, EX0's call) pairs. Same labels in the same order (the stub record keeps calls in order): call n pairs with
    EX0's call n, so a repeated unit key (01j) never pairs a call with the first call of its label. Other label lists
    (floor_problems says so): each call pairs with EX0's first call of its label, None when EX0 made none."""
    if labels(rec) == labels(rec0):
        return list(zip(rec["calls"], rec0["calls"]))
    t0 = by_label(rec0)
    return [(c, t0.get(c["label"])) for c in rec["calls"]]


def floor_problems(exp, rec, rec0):
    """Both texts make the row's calls: the same labels in the same order, the row's own list (T2)."""
    p = []
    if labels(rec0) != exp["labels"]:
        p.append(f"descriptor: today's labels {short(labels(rec0), 900)} differ from the row's {short(exp['labels'])}")
    if labels(rec) != labels(rec0):
        p.append(f"{P_LABELS}: {short(labels(rec), 900)} vs today's {short(labels(rec0), 900)}")
    if rec0["threw"] is not None and "throws" not in exp:
        p.append(f"descriptor: today's text threw on this row: {rec0['threw']!r}")
    return p


def opts_problems(rec, rec0):
    p = []
    for c, c0 in paired(rec, rec0):
        if c0 is not None and c["opts"] != c0["opts"]:
            keys = sorted(k for k in set(c["opts"]) | set(c0["opts"]) if c["opts"].get(k) != c0["opts"].get(k))
            p.append(f"{c['label']}: {P_OPTS}: keys {keys}: "
                     f"{short({k: c['opts'].get(k) for k in keys})} vs {short({k: c0['opts'].get(k) for k in keys})}")
    return p


def rest_problems(rec, rec0):
    p = []
    if (rec["returned"], rec["returned_is_array"]) != (rec0["returned"], rec0["returned_is_array"]):
        p.append(f"{P_RETURNED}: {short(rec['returned'], 900)} vs today's {short(rec0['returned'], 900)}")
    if (rec["logs"], rec["log_calls"]) != (rec0["logs"], rec0["log_calls"]):
        p.append(f"{P_LOGS}: {short(rec['logs'], 900)} vs today's {short(rec0['logs'], 900)}")
    if rec["phase_calls"] != rec0["phase_calls"]:
        p.append(f"{P_PHASES}: {short(rec['phase_calls'], 900)} vs today's {short(rec0['phase_calls'], 900)}")
    if (rec["threw"], rec["threw_name"]) != (rec0["threw"], rec0["threw_name"]):
        p.append(f"{P_THREW}: {rec['threw']!r} ({rec['threw_name']}) vs today's {rec0['threw']!r}")
    return p


def status_problems(rec):
    rows = rec["returned"] if isinstance(rec["returned"], list) else []
    return [f"{P_RETURNED}: a row with status {r.get('status') if isinstance(r, dict) else r!r}" for r in rows
            if not isinstance(r, dict) or r.get("status") not in STATUSES]


def problems_01(case, rec, rec0, text, tmpf, oracle):
    """C-GLUE-01 on one row: every five-kind call of a unit with L_i != [] is Insert(T, P, RULE(L_i)); the rest of the
    record equals today's (0.4: whole values, exactly the change the claim names)."""
    exp, units = case["expect"], case["setup"]["units"]
    p = []
    by_pos = "later_by_position" in exp  # a repeated unit key (01j): the lists go by the unit's position, not its key
    if by_pos:
        by_def, want = later_by_position(units), exp["later_by_position"]
    else:
        by_def, want = later_lists(units), exp["later"]
    if by_def != want:
        p.append(f"descriptor: the row's later lists {want} differ from 0.1's definition: {by_def}")
    later = want if by_pos else dict(exp["later"], **oracle.get("later", {}))
    p += floor_problems(exp, rec, rec0)
    counts, at = {u["key"]: 0 for u in units}, -1  # at: the position of the unit a call belongs to (implement opens each)
    for c, c0 in paired(rec, rec0):
        kind, key = kind_of(c["label"])
        at += c["label"].startswith("implement:")
        if c0 is None:
            continue
        if kind == "five":
            counts[key] = counts.get(key, 0) + 1
        ids = (later[at] if 0 <= at < len(later) else []) if by_pos else later.get(key)
        if kind == "five" and ids:
            x = rule(ids, oracle)
            if not inserted(c0["prompt"], c["prompt"], x):
                p.append(f"{c['label']}: {P_RULE} {short(x, 200)}: {change_detail(c0['prompt'], c['prompt'], x)}")
        elif c["prompt"] != c0["prompt"]:
            p.append(f"{c['label']}: {P_SAME}: {change_detail(c0['prompt'], c['prompt'])}")
    if counts != exp["five_kinds"]:
        p.append(f"five-kind calls per unit {counts} differ from the row's {exp['five_kinds']} (T2)")
    return p + opts_problems(rec, rec0) + rest_problems(rec, rec0)


def problems_02(case, rec, rec0, text, tmpf, oracle):
    """C-GLUE-02 on one row: each call in the row's scope (a unit with L_i = [], or the relay calls) equals today's
    byte for byte; the labels equal today's; a scope of `all` compares the whole record."""
    exp, units = case["expect"], case["setup"]["units"]
    scope = exp["scope"]
    p = floor_problems(exp, rec, rec0)
    by_def = later_lists(units)
    if scope == "all" and any(by_def.values()) or scope.startswith("unit:") and by_def.get(scope[5:]) != []:
        p.append(f"descriptor: scope {scope} holds a unit whose later list is not empty: {by_def}")
    n = 0
    for c, c0 in paired(rec, rec0):
        kind, key = kind_of(c["label"])
        if not (scope == "all" or scope == "relay" and kind == "relay" or scope == f"unit:{key}"):
            continue
        if c0 is None:
            continue
        n += 1
        t = c0["prompt"] + (" " if oracle.get("perturb") == c["label"] else "")  # null-oracle: one byte more
        if c["prompt"] != t:
            p.append(f"{c['label']}: {P_SAME}: {change_detail(t, c['prompt'])}")
    if n != exp["scope_calls"] or n == 0:
        p.append(f"{n} calls in scope {scope}; the row names {exp['scope_calls']} (T2: never a check over no call)")
    if scope == "all":
        p += opts_problems(rec, rec0) + rest_problems(rec, rec0)
    return p


def problems_03(case, rec, rec0, text, tmpf, oracle):
    """C-GLUE-03 on one row: (a) labels and each call's opts (model, effort, phase, schema) equal today's; (b) the
    returned rows equal today's whole and the doc's row, statuses only today's four; (c) logs equal; (d) a throw equals
    today's text; (e) the run reads only today's args keys, and on 03e the text does too and the extra keys change no
    part of the record."""
    exp = case["expect"]
    p = []
    if "throws" in exp:
        if rec0["threw"] != exp["throws"]:
            p.append(f"descriptor: today's throw {rec0['threw']!r} differs from the row's {exp['throws']!r}")
        if rec["threw"] != exp["throws"]:
            p.append(f"{P_THREW}: {rec['threw']!r}; the row (today's text) says {exp['throws']!r}")
    p += floor_problems(exp, rec, rec0) + opts_problems(rec, rec0) + status_problems(rec)
    if "returned" in exp:
        want = expand(exp["returned"], TOKENS)
        if rec0["returned"] != want:
            p.append(f"descriptor: today's returned {short(rec0['returned'], 900)} differs from the row's")
        if "status" in oracle:  # null-oracle: one expected status perturbed
            want = [dict(want[0], status=oracle["status"])] + want[1:]
        if rec["returned"] != want:
            p.append(f"{P_ROW}: {short(rec['returned'], 900)} vs {short(want, 900)}")
    p += rest_problems(rec, rec0) + read_problems(rec, "EX") + read_problems(rec0, "EX0 (harness fault)")
    p += unit_read_problems(rec, "EX") + unit_read_problems(rec0, "EX0 (harness fault)")
    if "same_record_as" in exp:
        p += static_args_problems(text)
        other = cases_of(C01, exp["same_record_as"])
        if len(other) != 1:
            return p + [f"descriptor: row {exp['same_record_as']} of {C01} is no single case"]
        rec_a, err = run(text, other[0]["setup"], tmpf)
        if err:
            return p + [f"row {exp['same_record_as']}: {err}"]
        for k in ("calls", "returned", "returned_is_array", "logs", "log_calls", "threw", "threw_name"):
            if rec[k] != rec_a[k]:
                diff = [c["label"] for c, ca in zip(rec[k], rec_a[k]) if c != ca] if k == "calls" else rec[k]
                p.append(f"{P_RECORD}: `{k}` differs ({short(diff, 600)})")
    return p


CHECK = {C01: problems_01, C02: problems_02, C03: problems_03}


def row_problems(cid, row, text, tmpf, oracle=None):
    """Every case of `row` run on `text` and on EX0 (the same args and stub answers); the ways it misses its claim."""
    p = descriptor_problems(cid, oracle)
    got = cases_of(cid, row)
    if not got:
        return p + [f"{cid} row {row}: no case in fixtures/known-bad/{cid}.execute.json (rows-listed guard, R10)"]
    for i, case in enumerate(got):
        rec, err = run(text, case["setup"], tmpf)
        rec0, err0 = run(base_text(), case["setup"], tmpf)
        if err or err0:
            p.append(f"{row}#{i}: {err or err0}")
            continue
        p += [f"{row}#{i}: {x}" for x in CHECK[cid](case, rec, rec0, text, tmpf, oracle or {})]
    return p


def pair_problems(tmpf):
    return [f"pair {PAIR[1]}: {x}" for x in row_problems(PAIR[0], PAIR[1], ex_text(), tmpf)]


def real_problems(cid, row, tmpf):
    """`row` on EX, plus row 01a when the row's half holds today (0.4: each test can read red today)."""
    return row_problems(cid, row, ex_text(), tmpf) + (pair_problems(tmpf) if cid != PAIR[0] else [])


# ---- every row: C-GLUE-02 and C-GLUE-03 hold on the rows of the other two claims too (their scope: every row) -------
def sweep_02(case, rec, rec0):
    """C-GLUE-02 on any row: the labels equal today's; each relay call and each call of a unit with L_i = [] equals
    today's prompt byte for byte (the five-kind calls of a unit with later ids are C-GLUE-01's)."""
    p = [] if labels(rec) == labels(rec0) else [f"{P_LABELS}: {short(labels(rec), 900)} vs {short(labels(rec0), 900)}"]
    later = later_lists(case["setup"]["units"])
    for c, c0 in paired(rec, rec0):
        kind, key = kind_of(c["label"])
        if c0 is not None and (kind != "five" or not later.get(key)) and c["prompt"] != c0["prompt"]:
            p.append(f"{c['label']}: {P_SAME}: {change_detail(c0['prompt'], c['prompt'])}")
    return p


def sweep_03(case, rec, rec0):
    """C-GLUE-03 (a)-(d) and the run half of (e) on any row: labels, opts, statuses, returned, logs and throw equal
    today's, and the run reads only today's args keys."""
    p = [] if labels(rec) == labels(rec0) else [f"{P_LABELS}: {short(labels(rec), 900)} vs {short(labels(rec0), 900)}"]
    return (p + opts_problems(rec, rec0) + status_problems(rec) + rest_problems(rec, rec0) + read_problems(rec, "EX")
            + unit_read_problems(rec, "EX"))


def sweep_01(case, rec, rec0):
    """C-GLUE-01 on any row with two or more units (its scope): the labels equal today's, and each five-kind call of a
    unit with L_i != [] is Insert(T, P, RULE(L_i)) on the row's own units (the verdicts a lens answers, the fix prompts'
    blocking and minor lists and the re-verify text included); a row with no such call reads red (T2)."""
    p = [] if labels(rec) == labels(rec0) else [f"{P_LABELS}: {short(labels(rec), 900)} vs {short(labels(rec0), 900)}"]
    later, n = later_lists(case["setup"]["units"]), 0
    for c, c0 in paired(rec, rec0):
        kind, key = kind_of(c["label"])
        if c0 is None or kind != "five" or not later.get(key):
            continue
        n += 1
        x = rule(later[key], {})
        if not inserted(c0["prompt"], c["prompt"], x):
            p.append(f"{c['label']}: {P_RULE} {short(x, 200)}: {change_detail(c0['prompt'], c['prompt'], x)}")
    if n == 0:
        p.append("no five-kind call of a unit with later ids on this row (T2: never a check over no call)")
    return p


SWEEP = {C01: sweep_01, C02: sweep_02, C03: sweep_03}
SWEEP_ROWS = {  # the rows of the other two claims (C-GLUE-01: those with a unit that has later ids and no setup of its own)
    C01: ["03b", "03c", "03d", "03e", "03g"], C02: ROWS[C01] + ROWS[C03], C03: ROWS[C01] + ROWS[C02]}


def sweep_problems(claim, row, text, tmpf):
    """`claim`'s every-row predicate on each case of `row` (a row of another claim), `text` against EX0."""
    cid = claim_of(row)
    p = descriptor_problems(cid)
    got = cases_of(cid, row)
    if not got:
        return p + [f"{cid} row {row}: no case in fixtures/known-bad/{cid}.execute.json (rows-listed guard, R10)"]
    calls = 0
    for i, case in enumerate(got):
        rec, err = run(text, case["setup"], tmpf)
        rec0, err0 = run(base_text(), case["setup"], tmpf)
        if err or err0:
            p.append(f"{row}#{i}: {err or err0}")
            continue
        calls += len(rec0["calls"])
        p += [f"{row}#{i} ({claim}, every row): {x}" for x in SWEEP[claim](case, rec, rec0)]
    if calls == 0:
        p.append(f"{row}: no call to compare (T2: never a check over no call)")
    return p


# ---- the sample of the change (test-only; written from the claims doc as patches over EX0) --------------------------
SAMPLE_LATER = (
    "// ---- sample of the loop-glue change (test-only, never shipped; written from the claims doc)\n"
    "const LATER = args.units.map((u, i) => {\n"
    "  const green = new Set(args.units.slice(0, i + 1).flatMap((v) => v.test_ids))\n"
    "  const later = []\n"
    "  for (const v of args.units.slice(i + 1)) for (const id of v.test_ids) if (!green.has(id) && !later.includes(id)) "
    "later.push(id)\n"
    "  return later\n"
    "})\n"
    "const laterRule = (i) => (LATER[i].length ? `\\n@RULE@` : '')\n"
)
SAMPLE_PATCHES = (
    ("const LEGACY = args.legacy_handoff === true\n", "const LEGACY = args.legacy_handoff === true\n" + SAMPLE_LATER),
    ("for (const u of args.units) {\n  phase(u.key)", "for (const [ui, u] of args.units.entries()) {\n  phase(u.key)"),
    (r"Test ids that must be green: ${JSON.stringify(u.test_ids)}`, { label: `implement:",
     r"Test ids that must be green: ${JSON.stringify(u.test_ids)}${laterRule(ui)}`, { label: `implement:"),
    ("const v = await agent(l.prompt(u, summary) + scoped, {",
     "const v = await agent(l.prompt(u, summary) + laterRule(ui) + scoped, {"),
    (r"Test ids that must be green: ${JSON.stringify(u.test_ids)}\n\nYour predecessor",
     r"Test ids that must be green: ${JSON.stringify(u.test_ids)}${laterRule(ui)}\n\nYour predecessor"),
)


@functools.lru_cache(maxsize=None)
def sample_text():
    t = rule_template()
    assert "`" not in t and "\\" not in t, "RULE holds a character a JS template would read"
    js_rule = t.replace("${J(L)}", "${JSON.stringify(LATER[i])}")
    return apply_edits(base_text(), [(f, r.replace("@RULE@", js_rule)) for f, r in SAMPLE_PATCHES], "sample")


def write_sample(path):
    """Write the sample out, e.g. to run every test on it: EXECUTE_WORKFLOW=<path> (all green)."""
    with open(path, "w", encoding="utf-8") as f:
        f.write(sample_text())


def parses(text, tmpf):
    work = tempfile.mkdtemp(prefix="glue-parse-", dir=str(tmpf.getbasetemp()))
    wrapped = os.path.join(work, "wrapped.js")
    with open(wrapped, "w", encoding="utf-8") as f:
        f.write("(async function () {\n" + EXPORT_DECL.sub("", text) + "\n})\n")
    p = subprocess.run([node_path(), "--check", wrapped], capture_output=True, text=True, timeout=NODE_TIMEOUT)
    return p.returncode == 0, p.stderr[-400:]


def mutant_names(cid):
    names = [m.get("name") for m in (descriptor(cid) or {}).get("mutants", [])]
    return names or ["(no mutants)"]


def check_mutant(cid, name, tmpf):
    """A mutant: every named row holds on the sample; the planted fault (or the perturbed oracle, or EX0 itself for
    the null-target) turns each named row (and each named every-row `sweep_rows` target) red for the named reason;
    then (red today by design) the first named row and its pair on EX, or the first sweep row."""
    ms = [m for m in (descriptor(cid) or {}).get("mutants", []) if m.get("name") == name]
    assert len(ms) == 1, f"{cid}: descriptor holds no single mutant {name!r} (R18: a claim with no mutant is UNKNOWN)"
    m = ms[0]
    assert (m.get("rows") or m.get("sweep_rows")) and m.get("problem_contains"), \
        f"{name}: a mutant names its rows or its sweep rows, and its reason"
    sample = sample_text()
    for r in m.get("rows", []):
        good = row_problems(claim_of(r), r, sample, tmpf)
        assert not good, f"the sample misses row {r} (a row no build could meet?): " + "\n".join(good)
    if m.get("target") == "base":
        bad = base_text()
    else:
        bad = apply_edits(sample, [(e["find"], e["replace"]) for e in m.get("edits", [])], name)
        assert bad != sample or m.get("oracle"), f"{name}: no edit, no oracle and no target: a no-op mutant"
    ok, err = parses(bad, tmpf)
    assert ok, f"{name} does not parse (a syntax error never counts as the kill): {err}"
    for r in m.get("rows", []):
        probs = row_problems(claim_of(r), r, bad, tmpf, oracle=m.get("oracle"))
        assert probs, f"{name} survives row {r} (UNKNOWN: the row cannot say no to this fault)"
        assert any(m["problem_contains"] in x for x in probs), f"{name} turns row {r} red for another reason: {probs}"
    for r in m.get("sweep_rows", []):  # the claim's every-row test on a row of another claim
        assert r in SWEEP_ROWS.get(cid, []), f"{name}: {r} is no every-row target of {cid}"
        good = sweep_problems(cid, r, sample, tmpf)
        assert not good, f"the sample misses {cid}'s every-row check on {r}: " + "\n".join(good)
        probs = sweep_problems(cid, r, bad, tmpf)
        assert probs, f"{name} survives {cid}'s every-row check on {r} (UNKNOWN)"
        assert any(m["problem_contains"] in x for x in probs), f"{name} turns {r} red for another reason: {probs}"
    if m.get("rows"):
        today = real_problems(claim_of(m["rows"][0]), m["rows"][0], tmpf)
    else:  # a sweep-only mutant: its first every-row target on EX (plus the pair when the claim's own half holds today)
        today = sweep_problems(cid, m["sweep_rows"][0], ex_text(), tmpf) + (pair_problems(tmpf) if cid != PAIR[0] else [])
    assert not today, "red today by design (EX is not built yet):\n" + "\n".join(today)


def assert_clean(problems):
    assert not problems, "\n".join(problems)


# ---- tests -----------------------------------------------------------------------------------------------------------
@pytest.mark.parametrize("row", ROWS[C01])
def test_C_GLUE_01_earlier_units_prompts_gain_one_rule_line_naming_the_later_ids(row, tmp_path_factory):
    """@claim C-GLUE-01 · rows 01a-01k: for each unit u_i with L_i != [] every implement, fix and lens prompt (every
    round) is EX0's prompt for the same label with exactly one more line, RULE(L_i), L_i exact and in order (green
    wins, every later unit, J escaping, a repeat inside one unit, ids that prefix or case-differ from each other, 120
    ids); a repeated unit key (01j, 01k) takes its list by position (the second u1 never hears its own id, in the fix
    prompt too, calls paired by position); the label lists of both texts match the row's (01b: 16 calls, 12 of the five kinds) and every other part of
    the record equals EX0's (01f: with model, reviewModel, trailer and build_commands set, so each lens's model, the
    trailer clause and the gates text stay today's)."""
    assert_clean(real_problems(C01, row, tmp_path_factory))


@pytest.mark.parametrize("row", SWEEP_ROWS[C01])
def test_C_GLUE_01_every_other_row_with_later_ids_gets_the_line_in_every_prompt(row, tmp_path_factory):
    """@claim C-GLUE-01 · every row with two or more units (its scope): on each row of the other two claims that runs a
    unit with later ids (03b-03e, 03g: a verdict naming a later id, a null implementer, a changed guard digest, extra
    args and unit keys, a null lens), every five-kind call of that unit (each fix, each re-verify round) is EX0's prompt
    plus exactly RULE(L_i) on the same labels; and every row of C-GLUE-02 and C-GLUE-03 that runs such a unit sits in
    this sweep or repeats a C-GLUE-01 setup (R10)."""
    assert_clean(sweep_problems(C01, row, ex_text(), tmp_path_factory) + sweep_registry_problems())


@pytest.mark.parametrize("name", mutant_names(C01))
def test_C_GLUE_01_mutants_turn_their_rows_red(name, tmp_path_factory):
    """@claim C-GLUE-01 · can say NO: EX0 (null-target), a perturbed L_0, RULE word, doc row or swept row (null-
    oracle), and each fault the doc lists (one prompt kind left out, round 0 only, every or own or next ids, sorted,
    repeats, an earlier id, `, ` joins, the rule inside the Done line, the line twice) plus a verdict filter in the fix
    or re-verify text, a dropped trailer clause, gates or model hard-coded in one lens, an id repeated inside one unit,
    prefix, substring and case-folded id matches, a cap on the list, and the later ids found by the unit key, not the
    position (01j) or in the fix prompt only (01k), turn their rows red."""
    check_mutant(C01, name, tmp_path_factory)


@pytest.mark.parametrize("row", ROWS[C02])
def test_C_GLUE_02_calls_with_no_later_id_stay_byte_for_byte(row, tmp_path_factory):
    """@claim C-GLUE-02 · rows 02a-02e: every call of a unit with L_i = [] (the only unit, the last unit, a unit whose
    later units list only its own or earlier ids) and every relay call equals EX0's prompt byte for byte, with the same
    labels in the same order; paired with row 01a (red today)."""
    assert_clean(real_problems(C02, row, tmp_path_factory))


@pytest.mark.parametrize("row", SWEEP_ROWS[C02])
def test_C_GLUE_02_every_other_row_keeps_relay_and_no_later_id_prompts(row, tmp_path_factory):
    """@claim C-GLUE-02 · every row (its scope): on each row of the other two claims, each relay call and each call of
    a unit with L_i = [] equals EX0's prompt byte for byte, with the same labels in the same order; paired with row
    01a (red today)."""
    assert_clean(sweep_problems(C02, row, ex_text(), tmp_path_factory) + pair_problems(tmp_path_factory))


@pytest.mark.parametrize("name", mutant_names(C02))
def test_C_GLUE_02_mutants_turn_their_rows_red(name, tmp_path_factory):
    """@claim C-GLUE-02 · can say NO: RULE([]) for every unit or the last unit, RULE in guard prompts, the builder
    text's leading newline dropped or one blank changed, and a perturbed expected prompt turn their rows red."""
    check_mutant(C02, name, tmp_path_factory)


@pytest.mark.parametrize("row", ROWS[C03])
def test_C_GLUE_03_statuses_labels_options_logs_and_refusals_stay_todays(row, tmp_path_factory):
    """@claim C-GLUE-03 · rows 03a-03g: labels, order and each call's model, effort, phase and schema; the returned
    rows whole (today's four statuses and keys, a blocking or minor item that names a later id kept, a null lens
    verdict still failing closed); the logs; every throw's text; EX reads only today's nine args keys (text and run)
    and from a unit only key, spec and test_ids (run), and extra args or unit keys change no part of the record;
    paired with row 01a (red today)."""
    assert_clean(real_problems(C03, row, tmp_path_factory))


@pytest.mark.parametrize("row", SWEEP_ROWS[C03])
def test_C_GLUE_03_every_other_row_keeps_todays_labels_options_rows_logs_and_reads(row, tmp_path_factory):
    """@claim C-GLUE-03 · every row: on each row of the other two claims, the labels and each call's opts, the
    returned rows (today's four statuses), the logs and any throw equal EX0's, and the run reads only today's nine
    args keys and from a unit only key, spec and test_ids; paired with row 01a (red today)."""
    assert_clean(sweep_problems(C03, row, ex_text(), tmp_path_factory) + pair_problems(tmp_path_factory))


@pytest.mark.parametrize("name", mutant_names(C03))
def test_C_GLUE_03_mutants_turn_their_rows_red(name, tmp_path_factory):
    """@claim C-GLUE-03 · can say NO: a verdict filter (also on the returned minor list), a null lens read as a pass, a
    fifth status, no stop after blocked, the tests lens on sonnet, reads of new args keys (expected_red, allow_red,
    destructuring, an alias), a unit key read (one that changes a prompt, one that changes nothing, a unit copy), a
    new log line, the later lists computed before today's checks, a reworded refusal and a perturbed status turn rows
    red."""
    check_mutant(C03, name, tmp_path_factory)
