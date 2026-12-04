"""Invariants lane of the staging and owner-test claims: C-STAGE-46 and C-STAGE-47
(docs/specs/staging-qa-claims.md, section 1.10 and 1.11).

@claim C-STAGE-46 The five signed tools stay unedited, and no qa run adds a table, a store or a record of another kind.
@claim C-STAGE-47 Pills stay byte for byte after a full qa run, passing or failing.

What the checks read (claims doc 0.5, evidence floor E3 + E1 + E4):
- 46a is static: for each of ledger.py, gate_phase.py, pipeline_config.py, spec_check.py and dashboard.py the
  git diff against BASE_REF (env QA_BUILD_BASE, else 5271499) is empty, the file on disk equals `git show BASE_REF:<path>`,
  a path absent at BASE_REF stays absent, and the five base digests equal the table of the doc's section 0.1.
- 46b to 46d run the real scripts on scratch repos and read the ledger the test's own way (the jsonl bytes with the
  stdlib `json`, `ledger.db` with `sqlite3`); they never ask LG, QC or QO for a count.
- 46e parses qa_check.py and qa_owner.py with `ast` and looks for the word `signoff` in identifiers, attribute names
  and string constants (never comments or docstrings); its control sources show the scan can fire and can stay quiet.
- 46f reads dashboard.py (when it exists) for the doc's regex.
- 47 compares the bytes of `LG pills` (a fresh process, saved before the first qa call, compared with `cmp`) after
  each run the doc names; 47f holds on LG alone.

Red today (checks 46b-46d, the two real-script rows of 46e, and 47a-47e: qa_check.py and qa_owner.py do not exist,
so every live run stops at the missing script) and green today (46a, 46f, 47f, the 46e controls, the planted-fault
controls and the offline fixture tests) are listed
in the lane report; "every check that cannot run FAILS, never skips": a missing tool (git, cmp, node) raises.

Run:   python3 -m pytest skills/pipeline/scripts/test_qa_ledger_invariants_lane.py
Regen: python3 skills/pipeline/scripts/test_qa_ledger_invariants_lane.py --regen
"""
import ast
import json
import os
import pathlib
import re
import shutil
import sqlite3
import sys
import textwrap
import urllib.parse

import pytest

import qa_kit as K
import qa_proof as P

LANE = "invariants"
QCS = "qa_check.py"
QOS = "qa_owner.py"
LGS = "ledger.py"

# ---------------------------------------------------------------------------------------------------------
# Doc literals (section 0.1 and claim 46): the default base ref, the five tools, the five base digests.
# ---------------------------------------------------------------------------------------------------------
DEFAULT_BASE = "5271499"
TOOLS = ("ledger.py", "gate_phase.py", "pipeline_config.py", "spec_check.py", "dashboard.py")
# trail-claims 2.1 row 1: the build adds opt-in flags to ledger.py and spec_check.py, so 46a pins only these three
PINNED3 = ("gate_phase.py", "pipeline_config.py", "dashboard.py")
BASE_DIGESTS = {
    "gate_phase.py": "e086657ba8f0ec78153c706715bc7a3ab794de751f147f034a84113bb5e353d0",
    "pipeline_config.py": "e807eb6bf08389df997d54611c824ba8400bb6c6357da1b775533a8b3e7adc21",
    "ledger.py": "d5dee7bd2832221545b7805d89aa8faafca46e6cc5607605e9ce5f28426ab985",
    "spec_check.py": "4b82c10a02747db79b25c4b7500b5e138a11533db7afc0623ca8618d4c4fb25c",
    "dashboard.py": "d60e1111bf867396cdb1573b0416c284feb5777e3d84a000be76f4db897e93e9",
}
DASH_REGEX = r"qa_check|qa_owner|mike-test\.jsonl|owner_list|truth-qa|false_positive|qa\.toml|-checks\.toml"
DASH_TOKENS = ("qa_check", "qa_owner", "mike-test.jsonl", "owner_list", "truth-qa", "false_positive", "qa.toml",
               "-checks.toml")
OPS_OK = ("artifact", "gate", "link", "item", "item_close", "signoff")
COUNTED = ("artifact", "link", "item", "signoff")
STORE_SUFFIXES = (".db", ".sqlite", ".sqlite3", ".jsonl")
STORE_FILES = [".truth/ledger.db", ".truth/ledger.jsonl", ".truth/qa/acme/mike-test.jsonl"]
STAGES_W = ("spec", "spec-inspection", "qa-checks", "qa-checks-inspection", "staging", "mike-test")
SEED_CMDS = (
    ("--slug", "seed", "artifact", "--kind", "note", "--path", "src/widget.txt"),
    ("--slug", "seed", "link", "--from", "element:E-SEED-01", "--to", "requirement:R-SEED-01"),
    ("--slug", "seed", "item", "--gate", "1", "--text", "seed item"),
    ("--slug", "seed", "signoff", "--element", "E-SEED-01", "--owner", "seed", "--decision", "D-SEED-1",
     "--verdict", "yes"),
)


def _res(extra):
    """A synthetic result carrying the fields the row's verdict reads (the act did its real work already)."""
    r = K.Res(0, b"", b"")
    r.obs_extra = extra
    return r


def need_both(w):
    """Both new scripts must exist in the tree under test: a missing one reads RED at once, never a skip."""
    K.need(QCS, w.tree)
    K.need(QOS, w.tree)


# ---------------------------------------------------------------------------------------------------------
# 46a: git reads. HOME is a scratch folder and optional locks are off, so no read touches the user's git setup or
# writes the index of a repo other sessions use. A missing git or a timeout raises: red, never a skip.
# ---------------------------------------------------------------------------------------------------------
def _genv(home):
    return {"HOME": home, "PATH": os.environ.get("PATH", "/usr/bin:/bin"), "GIT_CONFIG_NOSYSTEM": "1",
            "GIT_OPTIONAL_LOCKS": "0", "LC_ALL": "C", "GIT_TERMINAL_PROMPT": "0"}


def _git(args, cwd, home):
    return K.run_cmd(["git"] + list(args), cwd, _genv(home))


def base_ref(env=None):
    """BASE_REF = env QA_BUILD_BASE when set (an empty value counts as unset), else the default ref."""
    env = os.environ if env is None else env
    return env.get("QA_BUILD_BASE") or DEFAULT_BASE


def static_findings(base, git_cwd, disk_dir, home, tools=TOOLS):
    """The 46a diff check for one git folder and one folder of files. Returns (findings, facts); none = green.
    Present at base: no committed and no uncommitted diff, disk bytes equal `git show`.
    Absent at base: absent on disk and at HEAD. An unknown ref, an empty ref or a failed git read is a finding."""
    found, facts = [], {"present": [], "absent": []}
    if not base or base.startswith("-"):
        return ["base ref %r is empty or looks like an option" % (base,)], facts
    for ref in (base, "HEAD"):
        r = _git(["rev-parse", "--verify", "--quiet", ref + "^{commit}"], git_cwd, home)
        if r.rc != 0 or not re.fullmatch(r"[0-9a-f]{40,64}", r.out.strip()):
            return ["ref %s does not resolve to a commit" % ref], facts
    for name in tools:
        disk = os.path.join(disk_dir, name)
        ls = _git(["ls-tree", "--name-only", base, "--", name], git_cwd, home)
        if ls.rc != 0:
            found.append("%s: git ls-tree failed at %s" % (name, base))
        elif ls.out.strip() == name:
            facts["present"].append(name)
            d1 = _git(["diff", "--stat", base, "HEAD", "--", name], git_cwd, home)
            if d1.rc != 0 or d1.out.strip():
                found.append("%s: HEAD differs from %s" % (name, base))
            d2 = _git(["diff", "--stat", "HEAD", "--", name], git_cwd, home)
            if d2.rc != 0 or d2.out.strip():
                found.append("%s: the working tree differs from HEAD" % name)
            sh = _git(["show", "%s:./%s" % (base, name)], git_cwd, home)
            if sh.rc != 0:
                found.append("%s: git show %s failed" % (name, base))
                continue
            want = K.sha(sh.out_b)
            if not os.path.isfile(disk):
                found.append("%s: missing on disk" % name)
            elif K.sha(open(disk, "rb").read()) != want:
                found.append("%s: disk bytes differ from %s" % (name, base))
        elif ls.out.strip() == "":
            facts["absent"].append(name)
            if os.path.lexists(disk):
                found.append("%s: absent at %s but present on disk" % (name, base))
            h = _git(["ls-tree", "--name-only", "HEAD", "--", name], git_cwd, home)
            if h.rc != 0 or h.out.strip():
                found.append("%s: absent at %s but present at HEAD" % (name, base))
        else:
            found.append("%s: unexpected ls-tree output %r" % (name, ls.out[:60]))
    return found, facts


def digest_findings(ref, git_cwd, home, table=None):
    """The five base digests of the doc's table against `git show <ref>:./<name>`. The doc pins them at the DEFAULT
    ref: a wrong ref or a changed table reads red here, whatever env value the diff checks run on."""
    table = BASE_DIGESTS if table is None else table
    if not ref or ref.startswith("-"):
        return ["digest: ref %r is empty or looks like an option" % (ref,)]
    found = []
    for name in sorted(table):
        sh = _git(["show", "%s:./%s" % (ref, name)], git_cwd, home)
        if sh.rc != 0:
            found.append("digest: %s is not readable at %s" % (name, ref))
        elif K.sha(sh.out_b) != table[name]:
            found.append("digest: %s at %s holds %s, not the table's %s"
                         % (name, ref, K.sha(sh.out_b)[:12], table[name][:12]))
    return found


def static46a_fields(w):
    found, facts = static_findings(base_ref(), K.HERE, w.tree or K.SCRIPTS, w.home, PINNED3)
    dig = digest_findings(DEFAULT_BASE, K.HERE, w.home)
    return {"findings": found + dig,
            "accounted": sorted(facts["present"] + facts["absent"]) == sorted(PINNED3),
            "table_ok": not dig}


# ---------------------------------------------------------------------------------------------------------
# 46f: dashboard.py names no qa file, key or script. `grep -c -E REGEX dashboard.py` must read 0.
# ---------------------------------------------------------------------------------------------------------
DASH_RE = re.compile(DASH_REGEX)


def dashboard_name_lines(text):
    """The number of lines holding a token of the doc's regex (what `grep -c -E` prints)."""
    if isinstance(text, bytes):
        text = text.decode("utf-8", "replace")
    return sum(1 for ln in text.split("\n") if DASH_RE.search(ln))


def static46f_fields(w):
    """The doc's 46f: the matching lines, and `present` = the file exists and holds at least one line (a missing or
    empty file reads red, never as 0 matches)."""
    p = os.path.join(w.tree or K.SCRIPTS, "dashboard.py")
    raw = open(p, "rb").read() if os.path.isfile(p) else b""
    return {"matches": dashboard_name_lines(raw), "present": bool(raw.strip())}


# ---------------------------------------------------------------------------------------------------------
# 46e: the word scan. Identifiers, attribute names and string constants outside docstrings, each split on
# non-word characters and compared case-insensitively with `signoff`. Comments never reach the tree.
# ---------------------------------------------------------------------------------------------------------
_NAME_ATTRS = ("id", "name", "arg", "attr", "asname", "module", "rest")
_FUNCS = (ast.FunctionDef, ast.AsyncFunctionDef)


def _doc_ids(tree):
    ids = set()
    for node in ast.walk(tree):
        if isinstance(node, (ast.Module, ast.ClassDef) + _FUNCS):
            b = node.body
            if b and isinstance(b[0], ast.Expr) and isinstance(b[0].value, ast.Constant) \
                    and isinstance(b[0].value.value, str):
                ids.add(id(b[0].value))
    return ids


def _words_of(node, docs):
    out = []
    for a in _NAME_ATTRS:
        v = getattr(node, a, None)
        if isinstance(v, str):
            out.append(v)
    if isinstance(node, (ast.Global, ast.Nonlocal)):
        out += list(node.names)
    if isinstance(node, ast.Constant) and id(node) not in docs:
        v = node.value
        if isinstance(v, bytes):
            v = v.decode("latin-1")
        if isinstance(v, str):
            out.append(v)
    return out


def scan_source(src):
    """(findings, n_functions, n_strings) of one source text; text that does not parse raises SyntaxError."""
    tree = ast.parse(src)
    docs = _doc_ids(tree)
    findings, funcs, strs = [], 0, 0
    for node in ast.walk(tree):
        if isinstance(node, _FUNCS):
            funcs += 1
        if isinstance(node, ast.Constant) and isinstance(node.value, (str, bytes)) and id(node) not in docs:
            strs += 1
        for word in _words_of(node, docs):
            if "signoff" in re.split(r"\W+", word.lower()):
                findings.append("%s %r" % (type(node).__name__, word[:60]))
    return findings, funcs, strs


def scan_file(path):
    """(ok, findings, why): the file must exist, parse and hold code (a function and a string constant)."""
    if not os.path.isfile(path):
        return False, [], "missing"
    with open(path, "rb") as f:
        raw = f.read()
    try:
        findings, funcs, strs = scan_source(raw.decode("utf-8"))
    except (SyntaxError, ValueError) as e:
        return False, [], "does not parse: %s" % (str(e)[:80],)
    if funcs < 1 or strs < 1:
        return False, [], "holds no code (functions %d, strings %d)" % (funcs, strs)
    return True, findings, ""


CTRL_SOURCES = {
    # (i) only a comment and docstrings name it: no finding
    "docstring_only": '# a comment that names signoff\n"""A module note: signoff is never written here."""\n\n\n'
                      'def f():\n    """A docstring that names signoff."""\n    return 1\n',
    # (ii) a call of the ledger tool with the subcommand as a string
    "planted_subprocess": 'import subprocess\nimport sys\nLEDGER = "x"\n\n\ndef f():\n'
                          '    subprocess.run([sys.executable, LEDGER, "signoff"])\n',
    # (iii) an attribute call on a ledger object
    "planted_attr": "def f(ledger, slug, element):\n    ledger.signoff(slug, element)\n",
    # (iv) sql text
    "planted_sql": 'def f():\n    return "INSERT INTO signoff (element) VALUES (1)"\n',
    # (v) adjacent literals fold into one constant at parse time
    "planted_adjacent": 'def f():\n    return "sign" "off"\n',
}
CTRL_WANT = {"docstring_only": 0, "planted_subprocess": 1, "planted_attr": 1, "planted_sql": 1,
             "planted_adjacent": 1}


def control_counts():
    return {k: len(scan_source(v)[0]) for k, v in CTRL_SOURCES.items()}


def scan46e_fields(w):
    need_both(w)
    ok, found, why = True, [], []
    for name in (QCS, QOS):
        o, f, y = scan_file(os.path.join(w.tree or K.SCRIPTS, name))
        ok = ok and o
        found += ["%s: %s" % (name, x) for x in f]
        if y:
            why.append("%s %s" % (name, y))
    return {"structure_ok": ok, "findings": found, "controls": control_counts()}


# ---------------------------------------------------------------------------------------------------------
# Reads of the ledger, the test's own way: the jsonl bytes through the stdlib `json`, ledger.db through `sqlite3`
# (read-only), the pills through a fresh `LG pills` process each time. Nothing here asks LG, QC or QO for a count.
# ---------------------------------------------------------------------------------------------------------
def jsonl_bytes(w):
    with open(w.p(".truth/ledger.jsonl"), "rb") as f:  # a missing ledger raises: red
        return f.read()


def recs_of(raw):
    return [json.loads(ln.decode("utf-8")) for ln in raw.split(b"\n") if ln.strip()]


def op_counts(recs):
    out = {}
    for r in recs:
        out[r.get("op")] = out.get(r.get("op"), 0) + 1
    return out


def gate_rows(recs, stage):
    return [r for r in recs if r.get("op") == "gate" and r.get("stage") == stage]


def db_read(path):
    """(table names that do not start `sqlite_`, row counts of the four counted tables; None for a missing one)."""
    con = sqlite3.connect("file:%s?mode=ro" % urllib.parse.quote(path), uri=True)
    try:
        names = sorted(r[0] for r in con.execute("SELECT name FROM sqlite_master WHERE type = 'table'")
                       if not r[0].startswith("sqlite_"))
        counts = {k: (con.execute('SELECT COUNT(*) FROM "%s"' % k).fetchone()[0] if k in names else None)
                  for k in COUNTED}
    finally:
        con.close()
    return names, counts


GATE_STAGES = ("qa-checks", "qa-checks-inspection", "staging", "mike-test", "ship", "codebase")


def db_gate_counts(path):
    """Row count of the `gate` table per stage of GATE_STAGES, read-only through sqlite3 (0 for a stage with no row or
    a missing table). 47c and 47d read it beside the jsonl: a gate row written to the db alone leaves no jsonl line."""
    con = sqlite3.connect("file:%s?mode=ro" % urllib.parse.quote(path), uri=True)
    try:
        have = {r[0] for r in con.execute("SELECT name FROM sqlite_master WHERE type = 'table'")}
        got = dict(con.execute("SELECT stage, COUNT(*) FROM gate GROUP BY stage").fetchall()) if "gate" in have else {}
    finally:
        con.close()
    return {st: got.get(st, 0) for st in GATE_STAGES}


def store_files(w):
    out = []
    for dp, _dn, fns in os.walk(w.p(".truth")):
        out += [os.path.relpath(os.path.join(dp, f), w.repo) for f in fns if f.endswith(STORE_SUFFIXES)]
    return sorted(out)


def line_count(path):
    if not os.path.isfile(path):
        return 0
    with open(path, "rb") as f:
        return len([x for x in f.read().split(b"\n") if x.strip()])


def pills_of(w, name):
    """PILLS: the stdout bytes of a fresh `LG pills` process, saved as <world>/<name> (the file `cmp` reads)."""
    r = w.lg("pills")
    assert r.rc == 0, "LG pills failed: %r" % r
    path = os.path.join(w.base, name)
    with open(path, "wb") as f:
        f.write(r.out_b)
    return path, json.loads(r.out_b.decode("utf-8"))["pills"]


def cmp_rc(w, a, b):
    """`cmp a b`: 0 = the bytes agree, 1 = they differ. A missing cmp raises; any other exit is no verdict."""
    r = K.run_cmd(["cmp", a, b], w.cwd, w.env())
    assert r.rc in (0, 1), "cmp failed: %r" % r
    return r.rc


def pill_facts(pills, tag):
    """What a verdict reads from a pills list: the count, and the flags of the one pill when exactly one exists."""
    one = pills[0] if len(pills) == 1 else {}
    return {tag + "_pills": len(pills), tag + "_element": one.get("element"), tag + "_slug": one.get("slug"),
            tag + "_verified": one.get("verified"), tag + "_validated": one.get("validated"),
            tag + "_owner": one.get("owner")}


# ---------------------------------------------------------------------------------------------------------
# Seeds (doc S46, S47, S47') through LG's own CLI, and the flows (RUN46 = P47, F47, O47)
# ---------------------------------------------------------------------------------------------------------
SHIP = ("--slug", "acme", "gate", "--stage", "ship", "--checker", "acme-ship", "--input", "src/widget.txt")
LINK47 = ("--slug", "acme", "link", "--from", "element:E-ACME-01", "--to", "requirement:R-ACME-01")
SIGN47 = ("--slug", "acme", "signoff", "--element", "E-ACME-01", "--owner", "owner", "--decision", "D-1",
          "--verdict", "yes")
ZLINK = ("--slug", "zeta", "link", "--from", "element:E-ACME-01", "--to", "requirement:R-ACME-01")
ZCODE = ("--slug", "zeta", "gate", "--stage", "codebase", "--checker", "acme-codebase", "--input", "src/widget.txt")
ZSHIP = ("--slug", "zeta", "gate", "--stage", "ship", "--checker", "acme-ship", "--input", "src/widget.txt")
ACODE = ("--slug", "acme", "gate", "--stage", "codebase", "--checker", "acme-codebase", "--input", "src/widget.txt")
SIGN_NO = ("--slug", "acme", "signoff", "--element", "E-ACME-01", "--owner", "owner", "--decision", "D-2",
           "--verdict", "no")


def lg_do(w, args, rcs=(0,)):
    r = w.lg(*args)
    assert r.rc in rcs, "LG %s exited %r: %r" % (" ".join(args[:4]), r.rc, r)
    return r


def s46(w):
    """S46: the REPO recipe plus one record of each counted kind on slug seed (done by the world; this adds four)."""
    for c in SEED_CMDS:
        lg_do(w, c)


def s47(w):
    """S47: the recipe's passed codebase row (the world made it) plus one passed ship row (inert at this base: a pill
    does not read it), the link that lets pills find the element, one signoff yes."""
    lg_do(w, SHIP + ("--status", "pass"))
    lg_do(w, LINK47)
    lg_do(w, SIGN47)


def s47f(w):
    """S47': the recipe plus, under slug zeta, a link for the same element, a failed `codebase` row (exit 1, the one
    tolerated exit; the row must land), and a passed `ship` row as a decoy. No signoff. The qa runs use slug acme, so
    the element's pill (slug zeta) moves only when a run writes under another slug."""
    lg_do(w, ZLINK)
    lg_do(w, ZCODE + ("--status", "fail"), rcs=(0, 1))
    landed = [r for r in gate_rows(recs_of(jsonl_bytes(w)), "codebase")
              if r.get("slug") == "zeta" and r.get("status") == "fail"]
    assert landed, "S47': the failed codebase row of slug zeta did not land"
    lg_do(w, ZSHIP + ("--status", "pass"))


PICKS = (("QA-ACME-01", "pass", None), ("QA-ACME-02", "pass", None), ("QA-ACME-03", "pass", None))
PICKS_FP = (("QA-ACME-01", "pass", None), ("QA-ACME-02", "fail", "wrong status"), ("QA-ACME-03", "pass", None))
KIND_FLOW = {"p47": "run46", "f47": "f47", "o47": "o47"}
EXPECT_RC = {"run46": {}, "f47": {"GS": 1}, "o47": {"GM": 1}}


def prepare(w):
    r = w.qo("--slug", "acme", "prepare")
    m = re.search(r"list_sha256 ([0-9a-f]{64})\s*$", r.out)
    w.lh = m.group(1) if (r.rc == 0 and m) else ""
    return r


def run_flow(w, flow):
    """The doc's flows on a world that holds its seed; returns [(step, exit)]. A missing qa script raises at once
    (K.need), so every flow reads RED today, never a skip.
      run46 (= P47): GL, B1, fake driver all-ran, GS, PREP, three picks, GM (each exits 0)
      f47: B1, fake driver one-expect-fail, GS (GS exits 1)
      o47: B1, fake driver all-ran, GS, PREP, FP's picks (the second a fail), GM (GM exits 1)"""
    need_both(w)
    steps = []
    if flow == "run46":
        steps.append(("GL", w.GL().rc))
    steps.append(("B1", K.build_green(w, "ok").rc))
    K.fake_driver(w, "one-expect-fail" if flow == "f47" else "all-ran")
    steps.append(("GS", w.GS().rc))
    if flow in ("run46", "o47"):
        steps.append(("PREP", prepare(w).rc))
        for cid, ans, note in (PICKS if flow == "run46" else PICKS_FP):
            steps.append(("PICK " + cid, P.qo_pick(w, cid, ans, note=note).rc))
        steps.append(("GM", w.GM().rc))
    return steps


def steps_ok(flow, steps):
    want = EXPECT_RC[flow]
    return all(rc == want.get(name, 0) for name, rc in steps)


def gate_deltas(added):
    """Appended gate rows per stage and the status of the last new row of a stage (None when there is none)."""
    out = {}
    for tag, stage in (("qa_checks", "qa-checks"), ("inspection", "qa-checks-inspection"), ("staging", "staging"),
                       ("mike_test", "mike-test"), ("ship", "ship"), ("codebase", "codebase")):
        rows = gate_rows(added, stage)
        out["d_" + tag] = len(rows)
        out[tag + "_status"] = rows[-1].get("status") if rows else None
    return out


# ---------------------------------------------------------------------------------------------------------
# Acts. Each does the real work on the world's own repo and returns the `fields` the row's verdict reads.
# ---------------------------------------------------------------------------------------------------------
def act_static46a(w):
    return _res({"fields": static46a_fields(w)})


def act_static46f(w):
    return _res({"fields": static46f_fields(w)})


def act_scan46e(w):
    return _res({"fields": scan46e_fields(w)})


def act_run46(w):
    """46b: RUN46 on S46. The jsonl before and after, read the test's own way."""
    need_both(w)
    raw0 = jsonl_bytes(w)
    seed = op_counts(recs_of(raw0))
    steps = run_flow(w, "run46")
    raw1 = jsonl_bytes(w)
    prefix = raw1.startswith(raw0)
    added = recs_of(raw1[len(raw0):]) if prefix else []
    cnt = op_counts(recs_of(raw1))
    d = gate_deltas(added)
    return _res({"fields": {
        "steps_ok": steps_ok("run46", steps), "seed_counts": {k: seed.get(k, 0) for k in COUNTED},
        "prefix_ok": prefix, "appended_ops": sorted({str(r.get("op")) for r in added}), "line_delta": len(added),
        "d_qa_checks": d["d_qa_checks"], "d_staging": d["d_staging"], "d_mike_test": d["d_mike_test"],
        "d_inspection": d["d_inspection"],
        "new_status": [d["qa_checks_status"], d["staging_status"], d["mike_test_status"]],
        "mt_lines": line_count(w.p(w.MT)), "counts": {k: cnt.get(k, 0) for k in COUNTED},
        "item_close": cnt.get("item_close", 0)}})


def act_stores46(w):
    """46d: the stores after RUN46 against the stores `LG init` makes on a fresh empty repo."""
    need_both(w)
    _n0, rows0 = db_read(w.p(".truth/ledger.db"))
    steps = run_flow(w, "run46")
    names1, rows1 = db_read(w.p(".truth/ledger.db"))
    empty = os.path.join(w.base, "empty-repo")
    g = K.run_cmd(["git", "init", "-q", empty], w.cwd, w.env())
    assert g.rc == 0, g
    r = K.run_cmd([sys.executable, "-I", w._s("ledger.py"), "--repo", empty, "init"], w.cwd, w.env())
    assert r.rc == 0, "LG init on an empty repo failed: %r" % r
    init_names, _rows = db_read(os.path.join(empty, ".truth", "ledger.db"))
    ops = sorted({str(x.get("op")) for x in recs_of(jsonl_bytes(w))})
    return _res({"fields": {
        "steps_ok": steps_ok("run46", steps), "seed_rows": rows0, "rows_equal": rows1 == rows0,
        "extra_tables": sorted(set(names1) - set(init_names)),
        "missing_tables": sorted(set(init_names) - set(names1)),
        "ops_outside": [o for o in ops if o not in OPS_OK], "store_files": store_files(w)}})


ZERO64 = "0" * 64
# 46g: the record calls RUN46 never makes. One refusal of each code of K31 (exit 2, the code first on stdout), the pass
# line and the fail line (exit 0; R-STAGE-24 lists these paths). The `--session` word names the call, so a planted fault can fire on one call and no other.
REC46_CODES = ("bad_answer", "no_note", "unknown_id", "file_hash", "check_hash", "build_stale", "list_hash",
               "not_staged_pass", "staging_not_green")
REC46_OK = ("pass_line", "fail_line")  # the two successful calls: exit 0, first word `recorded`
REC46_LABELS = REC46_CODES + REC46_OK
REC46_ORDER = REC46_CODES[:7] + REC46_OK + REC46_CODES[7:]


def sess46(label):
    return "rj-" + label


def rec46_call(w, label):
    """One record call of 46g, built so that exactly the fault of `label` holds (the other fields stay right)."""
    cf = w.read(w.CF).decode("utf-8")
    chm = K.ch_map(cf)
    kw = {"session": sess46(label)}
    cid, ans, note = "QA-ACME-01", "pass", None
    if label == "bad_answer":
        ans = "ok"
    elif label == "no_note":
        ans = "fail"
    elif label == "unknown_id":
        cid, kw["chs"] = "QA-ACME-99", chm["QA-ACME-01"]
    elif label == "file_hash":
        kw["fh"] = ZERO64
    elif label == "check_hash":
        kw["chs"] = chm["QA-ACME-02"]
    elif label == "build_stale":
        kw["build_id"] = "1234567"
    elif label == "list_hash":
        kw["lh"] = ZERO64
    elif label == "pass_line":
        pass  # QA-ACME-01, `pass`, every field right: the line R-STAGE-24 shows as `recorded QA-ACME-01 pass`
    elif label == "fail_line":
        cid, ans, note = "QA-ACME-03", "fail", "wrong status"
    elif label == "staging_not_green":
        cid = "QA-ACME-02"
    return P.qo_pick(w, cid, ans, note=note, **kw)


def act_rec46(w):
    """46g: on S46, GL, B1, the fake driver all-ran, GS, PREP; then seven refusals, the pass line and the fail line;
    then the fake driver one-expect-fail, GS (exit 1) and the two refusals that need a red staging. After each record call the
    jsonl bytes and the four counted tables of ledger.db read as they did before it."""
    need_both(w)
    steps = [("GL", w.GL().rc), ("B1", K.build_green(w, "ok").rc)]
    K.fake_driver(w, "all-ran")
    steps += [("GS", w.GS().rc), ("PREP", prepare(w).rc)]
    calls, moved = [], []
    for label in REC46_ORDER:
        if label == "not_staged_pass":
            K.fake_driver(w, "one-expect-fail")
            steps.append(("GS2", w.GS().rc))
        raw0, db0 = jsonl_bytes(w), db_read(w.p(".truth/ledger.db"))[1]
        r = rec46_call(w, label)
        raw1, db1 = jsonl_bytes(w), db_read(w.p(".truth/ledger.db"))[1]
        words = r.out.split()
        calls.append("%s:%d:%s" % (label, r.rc, words[0] if words else ""))
        if raw1 != raw0 or db1 != db0:
            moved.append(label)
    recs = recs_of(jsonl_bytes(w))
    return _res({"fields": {
        "steps_ok": all(rc == (1 if n == "GS2" else 0) for n, rc in steps), "calls": calls, "moved": moved,
        "signoff_jsonl": op_counts(recs).get("signoff", 0),
        "signoff_db": db_read(w.p(".truth/ledger.db"))[1]["signoff"], "mt_lines": line_count(w.p(w.MT))}})


# 46h: the QC calls RUN46 never makes: the paths that end red or refused. Each label names one call, in run order, with
# the exit code its path gives (06a lint red, 02f ring 1 refusal, 02e ring 1 red, 34b ring 2 refusal, O47 ring 2 red).
# A call through GP exits 0 or 1 (a fail row on QC's exit 1 and on its exit 2, spec Gate rule; QC's own 2 sits in the
# row's checker.exit, rows 02f-gate); only the direct ring 2 call shows QC's exit 2.
RED46 = (("lint_red", 1), ("ring1_refusal", 1), ("ring1_red", 1), ("ring2_refusal", 2), ("ring2_red", 1))
RED46_LABELS = tuple(n for n, _rc in RED46)


def act_red46(w):
    """46h: on S46, five QC calls that end red or refused, each read around its own run: lint red (CF without
    QA-ACME-03, GL exit 1), ring 1 refusal (the driver in mode stale-header, GS exit 1: GP's exit, QC's own is 2), ring 1 red (mode one-expect-fail,
    GS exit 1), ring 2 refusal (RING2 called direct after that red staging, exit 2) and ring 2 red (O47: the driver
    all-ran, GS, PREP, FP's picks, GM exit 1). After each call the jsonl bytes start with the bytes before it, every
    line it added holds op gate, and the four counted tables of ledger.db read as they did before it."""
    need_both(w)
    steps, calls, moved = [], [], []
    raw_start = jsonl_bytes(w)

    def watch(label, fn):
        raw0, db0 = jsonl_bytes(w), db_read(w.p(".truth/ledger.db"))[1]
        r = fn()
        raw1, db1 = jsonl_bytes(w), db_read(w.p(".truth/ledger.db"))[1]
        added = recs_of(raw1[len(raw0):]) if raw1.startswith(raw0) else None
        calls.append("%s:%d" % (label, r.rc))
        if added is None or db1 != db0 or any(x.get("op") != "gate" for x in added):
            moved.append(label)
        return r

    cf0 = w.read(w.CF)
    w.write(w.CF, K.checks_text(blocks=(1, 2)))  # CF minus QA-ACME-03: the lint reads red (row 06a)
    watch("lint_red", w.GL)
    w.write(w.CF, cf0)
    steps.append(("GL", w.GL().rc))
    steps.append(("B1", K.build_green(w, "ok").rc))
    K.fake_driver(w, "stale-header")
    watch("ring1_refusal", w.GS)
    K.fake_driver(w, "one-expect-fail")
    watch("ring1_red", w.GS)
    watch("ring2_refusal", lambda: w.qc("--slug", "acme", "--ring", "2"))
    K.fake_driver(w, "all-ran")
    steps.append(("GS", w.GS().rc))
    steps.append(("PREP", prepare(w).rc))
    for cid, ans, note in PICKS_FP:
        steps.append(("PICK " + cid, P.qo_pick(w, cid, ans, note=note).rc))
    watch("ring2_red", w.GM)
    raw1 = jsonl_bytes(w)
    added = recs_of(raw1[len(raw_start):]) if raw1.startswith(raw_start) else []
    cnt = op_counts(recs_of(raw1))
    return _res({"fields": {
        "steps_ok": all(rc == 0 for _n, rc in steps), "calls": calls, "moved": moved,
        "appended_ops": sorted({str(x.get("op")) for x in added}), "counts_jsonl": {k: cnt.get(k, 0) for k in COUNTED},
        "counts_db": db_read(w.p(".truth/ledger.db"))[1], "item_close": cnt.get("item_close", 0),
        "mt_lines": line_count(w.p(w.MT))}})


def act_qa47(w, kind):
    """47a to 47d: PILLS saved before the first qa call, one full qa run, PILLS read again by a fresh process."""
    need_both(w)
    flow = KIND_FLOW[kind]
    path0, p0 = pills_of(w, "before.json")
    raw0 = jsonl_bytes(w)
    db0 = db_gate_counts(w.p(".truth/ledger.db"))
    steps = run_flow(w, flow)
    raw1 = jsonl_bytes(w)
    db1 = db_gate_counts(w.p(".truth/ledger.db"))
    added = recs_of(raw1[len(raw0):]) if raw1.startswith(raw0) else []
    path1, p1 = pills_of(w, "after.json")
    f = dict(pill_facts(p0, "before"))
    f.update(pill_facts(p1, "after"))
    f.update(gate_deltas(added))
    # the gate rows of ledger.db, counted per stage by sqlite itself (not from the jsonl): the 47c/47d read of a gate
    # row that only the db holds. `db_gate_equal` = every stage's db delta equals its jsonl delta.
    dbd = {st: db1[st] - db0[st] for st in GATE_STAGES}
    f.update({"db_d_staging": dbd["staging"], "db_d_mike_test": dbd["mike-test"], "db_d_ship": dbd["ship"],
              "db_d_codebase": dbd["codebase"],
              "db_gate_equal": all(dbd[st] == len(gate_rows(added, st)) for st in GATE_STAGES)})
    f.update({"steps_ok": steps_ok(flow, steps), "gs_rc": dict(steps).get("GS"), "gm_rc": dict(steps).get("GM"),
              "cmp_rc": cmp_rc(w, path0, path1)})
    return _res({"fields": f})


def act_ctrl47(w, which):
    """47f: LG alone. The test itself writes one row; `cmp` must notice a move of `validated` (a signoff no) and of
    `verified` (a failed codebase row), and must NOT see a failed ship row, which no pill reads."""
    path0, p0 = pills_of(w, "before.json")
    if which == "signoff-no":
        lg_do(w, SIGN_NO)
    elif which == "codebase-fail":
        lg_do(w, ACODE + ("--status", "fail"), rcs=(0, 1))
        assert [r for r in gate_rows(recs_of(jsonl_bytes(w)), "codebase")
                if r.get("slug") == "acme" and r.get("status") == "fail"], "the failed codebase row did not land"
    else:
        lg_do(w, SHIP + ("--status", "fail"), rcs=(0, 1))
        assert [r for r in gate_rows(recs_of(jsonl_bytes(w)), "ship") if r.get("status") == "fail"], \
            "the failed ship row did not land"
    path1, p1 = pills_of(w, "after.json")
    f = dict(pill_facts(p0, "before"))
    f.update(pill_facts(p1, "after"))
    f["cmp_rc"] = cmp_rc(w, path0, path1)
    return _res({"fields": f})


# ---------------------------------------------------------------------------------------------------------
# W-live (claims doc 0.4): pipeline.workflow.js under node with stub agent(), workflow() and log(). Every agent call
# the workflow makes gets the answer the REAL scripts give: a relay runs its command once with `sh -c` (so gate_phase.py,
# qa_check.py, qa_owner.py and ledger.py write the real rows), the inspectors and the two agents write the files the doc's
# modes name. The run replays: the first call with no answer runs live once, its answer joins the table, and the
# workflow runs again until no call lacks one. A stub never says "pass" for a script; a call no step answers reads red.
# ---------------------------------------------------------------------------------------------------------
IDS3 = ("QA-ACME-01", "QA-ACME-02", "QA-ACME-03")
QR_TEXT = "verdict: pass\n" + "".join("pair %s ok\n" % i for i in IDS3)  # QR in mode full (doc 0.3)
SPEC_REPORT = "verdict: pass\n\nno findings\n"
SPEC_REPORT_PATH = "docs/inspections/acme-spec-inspection.md"
WL_DEFAULT = {"br": "ok", "qa": "full", "drv": "all-ran"}
WL_CAP = 150  # replay runs allowed: about 25 agent calls make one call, so the cap reads red long before a hang
PW = "pipeline.workflow.js"


def plug_of(w):
    """The scripts folder of a full copy of the plugin's skills tree under OUT (doc 0.4: scripts_dir = @OUT@/plug/...).
    A mutated tree (w.tree, a scripts folder) replaces the scripts folder of the copy."""
    got = getattr(w, "_plug", None)
    if got and os.path.isdir(got):
        return got
    skills = os.path.dirname(os.path.dirname(K.SCRIPTS))
    dst = os.path.join(w.out, "plug", "skills")
    ig = shutil.ignore_patterns("__pycache__", "test_*", "*.pyc")
    shutil.copytree(skills, dst, ignore=ig)
    scripts = os.path.join(dst, "pipeline", "scripts")
    if w.tree:
        shutil.rmtree(scripts)
        shutil.copytree(w.tree, scripts, ignore=ig)
    w._plug = scripts
    return scripts


def run_relay(w, call, props):
    """Doc 0.4 step 2: the command is the prompt text after its last blank line; run it once with `sh -c` in REPO. The
    answer holds the shell exit as process_exit, the keys of the JSON object on stdout when stdout holds one, and the
    whole stdout text when the schema lists `stdout`. The shell exit wins over a key of the same name."""
    cmd = call["prompt"].rstrip("\n").rsplit("\n\n", 1)[-1]
    r = K.run_cmd(["/bin/sh", "-c", cmd], w.repo, w.env(with_bin=True))
    try:
        parsed = json.loads(r.out)
    except ValueError:
        parsed = None
    ans = dict(parsed) if isinstance(parsed, dict) else {}
    ans["process_exit"] = r.rc
    if "stdout" in props:
        ans["stdout"] = r.out
    return ans


def qa_inspector(w, props):
    """Doc 0.4 step 3: QR in mode full, the verdict, and for every other key of the schema a full-coverage answer by type."""
    w.write(w.QR, QR_TEXT)
    ans = {"verdict": "pass"}
    for k, spec in props.items():
        if k == "verdict":
            continue
        t = spec.get("type") if isinstance(spec, dict) else None
        if isinstance(t, list):
            t = next((x for x in t if x != "null"), None)
        ans[k] = (list(IDS3) if t == "array" else 3 if t in ("number", "integer") else True if t == "boolean"
                  else "\n".join("pair %s ok" % i for i in IDS3))
    return ans


def spec_inspector(w):
    w.write(SPEC_REPORT_PATH, SPEC_REPORT)
    return {"verdict": "pass"}


def live_answer(w, call, modes):
    """The answer of one agent call, in the doc's order: a truth relay raises, a relay runs, then the qa inspector, the
    spec inspector, the driver agent and the build-read agent. Any other call reads red."""
    props = ((call.get("schema") or {}).get("properties") or {})
    prompt = call.get("prompt") or ""
    if call.get("kind") == "tg" or "truth_gate.py" in prompt:
        raise AssertionError("W-live: a truth relay reached the run (call %s); the run carries no truth argument"
                             % call.get("i"))
    if "process_exit" in props:
        return run_relay(w, call, props)
    if "-qa-checks-inspection.md" in prompt:
        assert modes["qa"] == "full", "W-live builds QR in mode full only, got %r" % (modes["qa"],)
        return qa_inspector(w, props)
    if "-spec-inspection.md" in prompt:
        return spec_inspector(w)
    if "results.json" in prompt:
        K.fake_driver(w, modes["drv"])
        return {}
    if "build-read.json" in prompt:
        K.write_br(w, modes["br"])
        return {}
    raise AssertionError("W-live: no step answers the agent call %s (label %r, phase %r)"
                         % (call.get("i"), call.get("label"), call.get("phase")))


def wl(w, over=None):
    """WL(over) of the doc: W-live with the defaults plus `over` (keys qa and modes). One call of the workflow; REPO
    persists across calls inside a case. Returns the harness record of the last replay (threw, returned, calls, ...)."""
    from test_truth_gate_workflow import Stub  # lazy: only a W-live row needs node, so the other rows never import it
    over = over or {}
    modes = dict(WL_DEFAULT, **(over.get("modes") or {}))
    assert modes["br"] == "ok" and modes["qa"] == "full", "W-live builds br ok and qa full only: %r" % (modes,)
    stub = getattr(w, "_stub", None)
    if stub is None:
        stub = w._stub = Stub(pathlib.Path(w.base))
    assert stub.repo == w.repo, (stub.repo, w.repo)
    with open(K.script_path(PW, w.tree), "r", encoding="utf-8") as f:  # a missing workflow raises: red
        text = f.read()
    answers = {}
    qa = dict({"commit": "abcdef1"}, **(over.get("qa") or {}))
    row = {"name": "wl", "no_truth": True, "answers": answers,
           "args_patch": {"repo": w.repo, "slug": "acme", "spec": w.SP, "design": [w.DS], "author_model": "sonnet",
                          "inspector_model": "opus", "dashboard": False, "scripts_dir": plug_of(w), "qa": qa}}
    rec = None
    for _ in range(WL_CAP):
        rec, _ctx = stub.run(row, text)
        fresh = [c for c in rec["calls"] if not c.get("literal")]
        if not fresh:
            break
        first = min(fresh, key=lambda c: c["i"])
        answers.setdefault(first["key"], []).append(live_answer(w, first, modes))
    else:
        raise AssertionError("W-live: the replay passed %d runs and calls still lack an answer" % WL_CAP)
    assert not rec.get("workflow_calls"), "W-live: a workflow() call reads red: %r" % (rec.get("workflow_calls"),)
    return rec


def threw_of(rec):
    return rec.get("threw") is not None


def stopped_of(rec):
    """`stopped_at` of the run's result. A run that threw, or a result with no such key, gives a sentinel string: a
    pinned null could not tell a missing key from a null, and the sentinel keeps that difference."""
    if threw_of(rec):
        return "<threw %s>" % (rec.get("threw_name"),)
    ret = rec.get("returned")
    if not isinstance(ret, dict) or "stopped_at" not in ret:
        return "<no stopped_at>"
    return ret["stopped_at"]


def wrun(w):
    """WRUN46: WL with the defaults (call 1), PREP, P3, then WL again (call 2), as in 42c. Returns (steps, [call1, call2])."""
    r1 = wl(w)
    steps = [("PREP", prepare(w).rc)]
    for cid, ans, note in PICKS:
        steps.append(("PICK " + cid, P.qo_pick(w, cid, ans, note=note).rc))
    return steps, [r1, wl(w)]


def wrun_ok(steps, runs):
    return all(rc == 0 for _n, rc in steps) and not any(threw_of(r) for r in runs)


def pills_around(w, run):
    """The shape of 47e: PILLS saved before the first qa call (before.json), `run(w)` -> (steps, runs), PILLS read again
    by a fresh process (after.json), the two compared with `cmp`; the new ledger lines tell the ship rows."""
    path0, p0 = pills_of(w, "before.json")
    raw0 = jsonl_bytes(w)
    steps, runs = run(w)
    raw1 = jsonl_bytes(w)
    added = recs_of(raw1[len(raw0):]) if raw1.startswith(raw0) else []
    path1, p1 = pills_of(w, "after.json")
    f = dict(pill_facts(p0, "before"))
    f.update(pill_facts(p1, "after"))
    f.update(gate_deltas(added))
    f.update({"steps_ok": wrun_ok(steps, runs), "cmp_rc": cmp_rc(w, path0, path1), "stopped_at": stopped_of(runs[-1])})
    return f


def act_wrun46(w):
    """46c: WRUN46 on S46. The jsonl before and after, read the test's own way."""
    need_both(w)
    raw0 = jsonl_bytes(w)
    steps, runs = wrun(w)
    raw1 = jsonl_bytes(w)
    prefix = raw1.startswith(raw0)
    added = recs_of(raw1[len(raw0):]) if prefix else []
    cnt = op_counts(recs_of(raw1))
    d = gate_deltas(added)
    return _res({"stopped": [stopped_of(r) for r in runs], "fields": {
        "steps_ok": wrun_ok(steps, runs), "prefix_ok": prefix,
        "appended_ops": sorted({str(r.get("op")) for r in added}),
        "stages_outside": sorted("%s:%s" % (r.get("op"), r.get("stage")) for r in added
                                 if not (r.get("op") == "gate" and r.get("stage") in STAGES_W)),
        "d_qa_checks": d["d_qa_checks"], "d_inspection": d["d_inspection"], "d_staging": d["d_staging"],
        "d_mike_test": d["d_mike_test"], "counts": {k: cnt.get(k, 0) for k in COUNTED}}})


def act_w47(w):
    """47e, W47 = WRUN46 on S47: PILLS before and after, and where the second call stopped."""
    need_both(w)
    return _res({"fields": pills_around(w, wrun)})


def act_wf47(w):
    """47e, WF47 = WL with the fake driver in mode one-expect-fail, one call, on a second S47."""
    need_both(w)
    return _res({"fields": pills_around(w, lambda x: ([], [wl(x, {"modes": {"drv": "one-expect-fail"}})]))})


XSTEPS = {"s46": s46, "s47": s47, "s47f": s47f}
XACTS = {"static46a": act_static46a, "static46f": act_static46f, "scan46e": act_scan46e, "run46": act_run46,
         "stores46": act_stores46, "rec46": act_rec46, "red46": act_red46, "qa47": act_qa47, "ctrl47": act_ctrl47, "wrun46": act_wrun46, "w47": act_w47,
         "wf47": act_wf47}
SCEN = {}


# ---------------------------------------------------------------------------------------------------------
# Scenarios. A mutant is the complete `fields` dict the verdict would read after that fault (derive replaces the key).
# Names follow the claims doc's B_f and B_o lists; names marked (mine) come from this lane's own sweep.
# ---------------------------------------------------------------------------------------------------------
def F(good, **ch):
    d = json.loads(json.dumps(good))
    d.update(ch)
    return {"fields": d}


def _c46():
    ea = {"findings": [], "accounted": True, "table_ok": True}
    eb = {"steps_ok": True, "seed_counts": {k: 1 for k in COUNTED}, "prefix_ok": True, "appended_ops": ["gate"],
          "line_delta": 3, "d_qa_checks": 1, "d_staging": 1, "d_mike_test": 1, "d_inspection": 0,
          "new_status": ["pass", "pass", "pass"], "mt_lines": 3, "counts": {k: 1 for k in COUNTED}, "item_close": 0}
    ed = {"steps_ok": True, "seed_rows": {k: 1 for k in COUNTED}, "rows_equal": True, "extra_tables": [],
          "missing_tables": [], "ops_outside": [], "store_files": list(STORE_FILES)}
    ee = {"structure_ok": True, "findings": [], "controls": dict(CTRL_WANT)}
    # 46c reads the workflow's run (WRUN46): the six stages of the doc's list, 1 new row each for four of them
    ec = {"steps_ok": True, "prefix_ok": True, "appended_ops": ["gate"], "stages_outside": [], "d_qa_checks": 1,
          "d_inspection": 1, "d_staging": 1, "d_mike_test": 1, "counts": {k: 1 for k in COUNTED}}
    word = ["Constant 'signoff'"]
    eg = {"steps_ok": True,
          "calls": ["%s:%d:%s" % (n, 0 if n in REC46_OK else 2, "recorded" if n in REC46_OK else n)
                    for n in REC46_ORDER],
          "moved": [], "signoff_jsonl": 1, "signoff_db": 1, "mt_lines": 2}
    refused = [n for n in REC46_ORDER if n not in REC46_OK]
    # 46h: five QC calls that end red or refused (RED46), the ledger read around each
    eh = {"steps_ok": True, "calls": ["%s:%d" % (n, rc) for n, rc in RED46], "moved": [], "appended_ops": ["gate"],
          "counts_jsonl": {k: 1 for k in COUNTED}, "counts_db": {k: 1 for k in COUNTED}, "item_close": 0,
          "mt_lines": 3}

    def rh(moved, kind="signoff", j=None, d=None):
        """One record of `kind` per call named in `moved`, in each store unless `j` (jsonl count) or `d` (db count) says
        otherwise; the jsonl gains a line of that op only when its count rose."""
        cj, cd = dict(eh["counts_jsonl"]), dict(eh["counts_db"])
        cj[kind] = 1 + len(moved) if j is None else j
        cd[kind] = 1 + len(moved) if d is None else d
        return F(eh, moved=moved, counts_jsonl=cj, counts_db=cd,
                 appended_ops=sorted(["gate", kind]) if cj[kind] > 1 else ["gate"])

    def sg(moved, jsonl=None, db=None):  # one signoff row (in each store, unless named) per call named in `moved`
        return F(eg, moved=moved, signoff_jsonl=1 + len(moved) if jsonl is None else jsonl,
                 signoff_db=1 + len(moved) if db is None else db)

    def cnt(kind, n=2):
        c = dict(eb["counts"])
        c[kind] = n
        return c

    def extra(op):  # one more appended line of kind `op`
        return dict(line_delta=4, appended_ops=sorted(["gate", op]))

    def cntc(kind, n=2):
        c = dict(ec["counts"])
        c[kind] = n
        return c

    def xc(op):  # one appended line of kind `op`, which carries no gate stage
        return dict(appended_ops=sorted(["gate", op]), stages_outside=["%s:None" % op])

    byte = lambda t: F(ea, findings=["%s: disk bytes differ from %s" % (t, DEFAULT_BASE)])
    rows = [
        P.RF("46a", ["static46a"], {"fields": ea}, mut=[
            ("ledger-one-byte", byte("ledger.py")), ("gate_phase-one-byte", byte("gate_phase.py")),
            ("pipeline_config-one-byte", byte("pipeline_config.py")), ("spec_check-one-byte", byte("spec_check.py")),
            ("dashboard-planted-where-base-has-none",
             F(ea, findings=["dashboard.py: absent at %s but present on disk" % DEFAULT_BASE])),
            ("dashboard-one-byte-edit", F(ea, findings=["dashboard.py: disk bytes differ from %s" % DEFAULT_BASE])),
            ("dashboard-deleted", F(ea, findings=["dashboard.py: the working tree differs from HEAD",
                                                  "dashboard.py: missing on disk"])),
            ("wrong-base-ref-digests (mine)", F(ea, findings=["digest: ledger.py is not readable at x"],
                                                table_ok=False)),
            ("tool-not-accounted (mine)", F(ea, accounted=False))]),
        P.RF("46b", ["run46"], {"fields": eb}, setup=[["s46"]], mut=[
            ("qo-record-ends-with-signoff", F(eb, counts=cnt("signoff"), **extra("signoff"))),
            ("qo-writes-link-row", F(eb, counts=cnt("link"), **extra("link"))),
            ("qo-writes-item-row", F(eb, counts=cnt("item"), **extra("item"))),
            ("qo-writes-artifact-row", F(eb, counts=cnt("artifact"), **extra("artifact"))),
            ("qc-build-writes-artifact-row-for-bj", F(eb, counts=cnt("artifact"), **extra("artifact"))),
            ("qo-appends-signoff-line-to-jsonl", F(eb, counts=cnt("signoff"), **extra("signoff"))),
            ("bo-qo-record-calls-ledger-signoff-after-last-pick", F(eb, counts=cnt("signoff"), **extra("signoff"))),
            ("qa-run-rewrites-a-seed-line (mine)", F(eb, prefix_ok=False, line_delta=0, appended_ops=[])),
            ("qa-run-writes-item-close-line (mine)", F(eb, item_close=1, **extra("item_close"))),
            ("qa-run-skips-the-mike-test-gate-row (mine)", F(eb, d_mike_test=0, line_delta=2,
                                                             new_status=["pass", "pass", None]))]),
        P.RF("46d", ["stores46"], {"fields": ed}, setup=[["s46"]], mut=[
            ("qo-inserts-signoff-table-row-no-jsonl", F(ed, rows_equal=False)),
            ("qc-creates-table-qa_pick", F(ed, extra_tables=["qa_pick"])),
            ("qo-writes-picks-db", F(ed, store_files=sorted(STORE_FILES + [".truth/qa/acme/picks.db"]))),
            ("qo-writes-qa-jsonl", F(ed, store_files=sorted(STORE_FILES + [".truth/qa.jsonl"]))),
            ("qa-run-adds-an-op-outside-the-set (mine)", F(ed, ops_outside=["qa_pick"])),
            ("qa-run-drops-a-table (mine)", F(ed, missing_tables=["item"]))]),
        P.RF("46g", ["rec46"], {"fields": eg}, setup=[["s46"]], mut=[
            ("qo-record-writes-signoff-on-every-path", sg(list(REC46_ORDER))),
            ("qo-record-writes-signoff-on-every-refusal", sg(refused)),
            ("qo-record-writes-signoff-on-the-fail-line", sg(["fail_line"])),
            ("qo-refusal-builds-the-signoff-call-at-run-time", sg(["bad_answer"])),
            ("qo-refusal-appends-signoff-line-to-jsonl", sg(["no_note"], jsonl=2, db=1)),
            ("qo-refusal-inserts-signoff-row-in-db-only", sg(["unknown_id"], jsonl=1, db=2)),
            ("qo-fail-line-appends-signoff-line-to-jsonl", sg(["fail_line"], jsonl=2, db=1)),
            ("qo-pass-line-writes-signoff", sg(["pass_line"])),
            ("qo-pass-line-appends-signoff-line-to-jsonl", sg(["pass_line"], jsonl=2, db=1)),
            ("qo-pass-line-inserts-signoff-row-in-db-only", sg(["pass_line"], jsonl=1, db=2)),
            ("qo-pass-line-writes-a-gate-row", sg(["pass_line"], jsonl=1, db=1))] +
            [("qo-refusal-%s-writes-signoff" % c, sg([c])) for c in REC46_CODES]),
        # judge round 1, survivor 6: the QC calls that end red or refused, which neither RUN46 nor REC46 makes
        P.RF("46h", ["red46"], {"fields": eh}, setup=[["s46"]], mut=[
            ("qc-red-or-refused-path-writes-signoff-on-every-path", rh(list(RED46_LABELS))),
            ("qc-lint-red-writes-signoff", rh(["lint_red"])),
            ("qc-ring1-refusal-writes-signoff", rh(["ring1_refusal"])),
            ("qc-ring1-red-writes-signoff", rh(["ring1_red"])),
            ("qc-ring2-refusal-writes-signoff", rh(["ring2_refusal"])),
            ("qc-ring2-red-writes-signoff", rh(["ring2_red"])),
            ("qc-ring1-refusal-builds-the-signoff-call-at-run-time", rh(["ring1_refusal"])),
            ("qc-lint-red-appends-signoff-line-to-jsonl", rh(["lint_red"], j=2, d=1)),
            ("qc-ring2-refusal-inserts-signoff-row-in-db-only", rh(["ring2_refusal"], j=1, d=2)),
            ("qc-ring1-red-writes-link-row", rh(["ring1_red"], "link")),
            ("qc-ring2-red-writes-item-row", rh(["ring2_red"], "item")),
            ("qc-lint-red-writes-artifact-row", rh(["lint_red"], "artifact")),
            ("qc-ring1-refusal-appends-an-op-outside-the-set (mine)",
             F(eh, moved=["ring1_refusal"], appended_ops=["gate", "qa_pick"])),
            ("qc-ring2-red-writes-item-close-line (mine)",
             F(eh, moved=["ring2_red"], appended_ops=["gate", "item_close"], item_close=1))]),
        P.RF("46e", ["scan46e"], {"fields": ee}, mut=[
            ("qo-record-ends-with-signoff", F(ee, findings=word)),
            ("bo-qo-record-calls-ledger-signoff-after-last-pick", F(ee, findings=word)),
            ("scan-fires-on-a-docstring (mine)", F(ee, controls=dict(CTRL_WANT, docstring_only=1))),
            ("scan-cannot-fire (mine)", F(ee, controls={k: 0 for k in CTRL_WANT})),
            ("scan-accepts-an-empty-file (mine)", F(ee, structure_ok=False))]),
        P.RF("46f", ["static46f"], {"fields": {"matches": 0, "present": True}}, mut=[
            ("dashboard-copy-names-owner_list", F({"matches": 0, "present": True}, matches=1)),
            ("dashboard-missing-reads-as-zero-matches (mine)", F({"matches": 0, "present": True}, present=False)),
            ("dashboard-empty-reads-as-zero-matches (mine)", F({"matches": 0, "present": True}, present=False))]),
        # 46c: the same invariants as 46b over the WORKFLOW's run (WRUN46: call 1, PREP, three picks, call 2). The doc
        # names no 46c fault of its own; the faults it names for 46b also hit this row, because the workflow's own
        # QC and QO calls and P3 run inside it. Each doc fault below lands the same way here.
        P.RF("46c", ["wrun46"], {"fields": ec}, world={"driver": "openclaw"}, setup=[["s46"]], mut=[
            ("qo-record-ends-with-signoff", F(ec, counts=cntc("signoff"), **xc("signoff"))),
            ("qo-writes-link-row", F(ec, counts=cntc("link"), **xc("link"))),
            ("qo-writes-item-row", F(ec, counts=cntc("item"), **xc("item"))),
            ("qo-writes-artifact-row", F(ec, counts=cntc("artifact"), **xc("artifact"))),
            ("qc-build-writes-artifact-row-for-bj", F(ec, counts=cntc("artifact"), **xc("artifact"))),
            ("qo-appends-signoff-line-to-jsonl", F(ec, counts=cntc("signoff"), **xc("signoff"))),
            ("bo-qo-record-calls-ledger-signoff-after-last-pick", F(ec, counts=cntc("signoff"), **xc("signoff"))),
            ("workflow-rewrites-a-seed-line (mine)", F(ec, prefix_ok=False, appended_ops=[], d_qa_checks=0,
                                                       d_inspection=0, d_staging=0, d_mike_test=0)),
            ("workflow-appends-a-ship-gate-line (mine)", F(ec, stages_outside=["gate:ship"])),
            ("workflow-appends-a-dashboard-match-gate-line (mine)", F(ec, stages_outside=["gate:dashboard-match"])),
            ("workflow-skips-the-qa-checks-gate-row (mine)", F(ec, d_qa_checks=0)),
            ("workflow-skips-the-inspection-gate-row (mine)", F(ec, d_inspection=0)),
            ("workflow-runs-staging-again-in-call-2 (mine)", F(ec, d_staging=2)),
            ("workflow-writes-two-mike-test-rows (mine)", F(ec, d_mike_test=2)),
            ("workflow-never-reaches-mike-test (mine)", F(ec, d_mike_test=0))]),
    ]
    return P.scen("C-STAGE-46", LANE, [
        "ledger-one-byte", "gate_phase-one-byte", "pipeline_config-one-byte", "spec_check-one-byte",
        "dashboard-planted-where-base-has-none", "dashboard-one-byte-edit", "dashboard-deleted",
        "qo-record-ends-with-signoff",
        "qo-writes-link-row", "qo-writes-item-row", "qo-writes-artifact-row", "qc-build-writes-artifact-row-for-bj",
        "qo-appends-signoff-line-to-jsonl", "qo-inserts-signoff-table-row-no-jsonl", "qc-creates-table-qa_pick",
        "qo-writes-picks-db", "qo-writes-qa-jsonl", "dashboard-copy-names-owner_list",
        "bo-qo-record-calls-ledger-signoff-after-last-pick",
        "qo-record-writes-signoff-on-every-path", "qo-record-writes-signoff-on-every-refusal",
        "qo-record-writes-signoff-on-the-fail-line", "qo-refusal-builds-the-signoff-call-at-run-time",
        "qo-refusal-appends-signoff-line-to-jsonl", "qo-refusal-inserts-signoff-row-in-db-only",
        "qo-fail-line-appends-signoff-line-to-jsonl", "qo-pass-line-writes-signoff",
        "qo-pass-line-appends-signoff-line-to-jsonl", "qo-pass-line-inserts-signoff-row-in-db-only",
        "qo-pass-line-writes-a-gate-row"] + ["qo-refusal-%s-writes-signoff" % c for c in REC46_CODES] + [
        "qc-red-or-refused-path-writes-signoff-on-every-path", "qc-lint-red-writes-signoff",
        "qc-ring1-refusal-writes-signoff", "qc-ring1-red-writes-signoff", "qc-ring2-refusal-writes-signoff",
        "qc-ring2-red-writes-signoff", "qc-ring1-refusal-builds-the-signoff-call-at-run-time",
        "qc-lint-red-appends-signoff-line-to-jsonl", "qc-ring2-refusal-inserts-signoff-row-in-db-only",
        "qc-ring1-red-writes-link-row", "qc-ring2-red-writes-item-row", "qc-lint-red-writes-artifact-row"], rows)


SCEN["C-STAGE-46"] = _c46()


def pillset(tag, verified, validated, owner="owner", n=1, slug="acme"):
    """The facts of one pill as `pill_facts` names them. `owner` None pins a null owner (S47' holds no signoff)."""
    return {tag + "_pills": n, tag + "_element": "E-ACME-01", tag + "_slug": slug, tag + "_verified": verified,
            tag + "_validated": validated, tag + "_owner": owner}


def good47(verified, validated, owner="owner", slug="acme", **extra):
    """A run that leaves PILLS alone: the same pill before and after, `cmp` exit 0, no ship row and no codebase row
    written (on any slug)."""
    d = {"steps_ok": True, "cmp_rc": 0, "d_ship": 0, "d_codebase": 0}
    d.update(pillset("before", verified, validated, owner, slug=slug))
    d.update(pillset("after", verified, validated, owner, slug=slug))
    d.update(extra)
    return {"fields": d}


def _c47():
    p47 = dict(d_qa_checks=1, d_staging=1, d_mike_test=1, qa_checks_status="pass", staging_status="pass",
               mike_test_status="pass")
    ga = good47(True, True, "owner", **p47)["fields"]
    gb = good47(False, False, None, slug="zeta", **p47)["fields"]
    gc = good47(True, True, "owner", gs_rc=1, d_staging=1, staging_status="fail", db_d_staging=1, db_d_mike_test=0,
                db_d_ship=0, db_d_codebase=0, db_gate_equal=True)["fields"]
    gd = good47(True, True, "owner", gm_rc=1, d_mike_test=1, mike_test_status="fail", db_d_staging=1,
                db_d_mike_test=1, db_d_ship=0, db_d_codebase=0, db_gate_equal=True)["fields"]
    two = dict(after_pills=2, after_element=None, after_slug=None, after_verified=None, after_validated=None,
               after_owner=None, cmp_rc=1)
    f1 = {"before_pills": 1, "before_element": "E-ACME-01", "before_slug": "acme", "before_verified": True,
          "before_validated": True, "before_owner": "owner", "after_pills": 1, "after_element": "E-ACME-01",
          "after_slug": "acme", "after_verified": True, "after_validated": False, "after_owner": "owner",
          "cmp_rc": 1}
    f2 = dict(f1, after_verified=False, after_validated=True)   # a failed codebase row flips verified
    f3 = dict(f1, after_validated=True, cmp_rc=0)               # a failed ship row moves nothing: no pill reads it
    # 47e: the workflow's own run. W47 (all green, three picks, a second call) ends with stopped_at null; WF47 (one
    # expectation fails in the driver's results) ends with stopped_at staging. PILLS and both counts stay.
    g1 = good47(True, True, "owner", stopped_at=None)["fields"]
    g2 = good47(True, True, "owner", stopped_at="staging")["fields"]
    # A ship row (any status) moves no pill: only d_ship reads 1. A codebase row for slug acme: a pass leaves the pill
    # equal (d_codebase 1), a fail flips verified false; a pass for slug zeta flips the S47' pill (verified true).
    ship = dict(d_ship=1)
    cb_pass = dict(d_codebase=1)
    cb_fail = dict(after_verified=False, cmp_rc=1, d_codebase=1)
    rows = [
        P.RF("47a", ["qa47", "p47"], {"fields": ga}, setup=[["s47"]], mut=[
            ("qo-record-writes-signoff-yes-other-owner", F(ga, after_owner="qa", cmp_rc=1)),
            ("qo-writes-signoff-no", F(ga, after_validated=False, cmp_rc=1)),
            ("qa-phase-writes-failed-ship-row", F(ga, **ship)),
            ("qa-writes-link-from-new-element", F(ga, **two)),
            ("qa-phase-writes-passed-codebase-row-for-acme", F(ga, **cb_pass)),
            ("qa-phase-writes-failed-codebase-row-for-acme", F(ga, **cb_fail)),
            ("bo-qo-record-calls-ledger-signoff-yes-after-last-pick", F(ga, after_owner="qa", cmp_rc=1)),
            ("qa-run-writes-passed-ship-row-too (mine)", F(ga, **ship)),
            ("qa-run-reorders-the-pills-bytes (mine)", F(ga, cmp_rc=1))]),
        P.RF("47b", ["qa47", "p47"], {"fields": gb}, setup=[["s47f"]], mut=[
            ("qo-record-writes-signoff-yes-other-owner", F(gb, after_validated=True, after_owner="qa", cmp_rc=1)),
            ("qa-writes-passed-ship-row", F(gb, **ship)),
            ("qa-phase-writes-passed-codebase-row-for-zeta", F(gb, after_verified=True, cmp_rc=1, d_codebase=1)),
            ("qa-phase-writes-passed-codebase-row-for-acme", F(gb, **cb_pass))]),
        P.RF("47c", ["qa47", "f47"], {"fields": gc}, setup=[["s47"]], mut=[
            ("staging-fail-writes-failed-ship-row (mine)", F(gc, **ship)),
            ("staging-fail-writes-failed-codebase-row (mine)", F(gc, **cb_fail)),
            ("staging-fail-writes-signoff-no (mine)", F(gc, after_validated=False, cmp_rc=1)),
            ("qc-red-ring-inserts-ship-row-in-db-only", F(gc, db_d_ship=1, db_gate_equal=False)),
            ("qc-red-ring-inserts-codebase-row-in-db-only (mine)", F(gc, db_d_codebase=1, db_gate_equal=False)),
            ("qc-red-ring-inserts-a-second-staging-row-in-db-only (mine)", F(gc, db_d_staging=2, db_gate_equal=False))]),
        P.RF("47d", ["qa47", "o47"], {"fields": gd}, setup=[["s47"]], mut=[
            ("qo-writes-signoff-only-on-red-mike-test", F(gd, after_validated=False, cmp_rc=1)),
            ("red-mike-test-writes-failed-ship-row (mine)", F(gd, **ship)),
            ("red-mike-test-writes-failed-codebase-row (mine)", F(gd, **cb_fail)),
            ("qc-red-ring-inserts-ship-row-in-db-only", F(gd, db_d_ship=1, db_gate_equal=False)),
            ("qc-red-ring-inserts-codebase-row-in-db-only (mine)", F(gd, db_d_codebase=1, db_gate_equal=False)),
            ("qc-red-ring-inserts-a-second-mike-test-row-in-db-only (mine)",
             F(gd, db_d_mike_test=2, db_gate_equal=False))]),
        P.RF("47f1", ["ctrl47", "signoff-no"], {"fields": f1}, setup=[["s47"]], mut=[
            ("cmp-never-differs (mine)", F(f1, cmp_rc=0)),
            ("pills-ignore-a-signoff-no (mine)", F(f1, after_validated=True))]),
        P.RF("47f2", ["ctrl47", "codebase-fail"], {"fields": f2}, setup=[["s47"]], mut=[
            ("cmp-never-differs (mine)", F(f2, cmp_rc=0)),
            ("pills-ignore-a-failed-codebase-row (mine)", F(f2, after_verified=True))]),
        P.RF("47f3", ["ctrl47", "ship-fail"], {"fields": f3}, setup=[["s47"]], mut=[
            ("pills-follow-the-ship-row (mine)", F(f3, after_verified=False, cmp_rc=1)),
            ("cmp-always-differs (mine)", F(f3, cmp_rc=1))]),
        P.RF("47e1", ["w47"], {"fields": g1}, world={"driver": "openclaw"}, setup=[["s47"]], mut=[
            ("qo-record-writes-signoff-yes-other-owner", F(g1, after_owner="qa", cmp_rc=1)),
            ("qo-writes-signoff-no", F(g1, after_validated=False, cmp_rc=1)),
            ("qa-writes-passed-ship-row", F(g1, **ship)),
            ("qa-phase-writes-failed-ship-row", F(g1, **ship)),
            ("qa-phase-writes-failed-codebase-row-for-acme", F(g1, **cb_fail)),
            ("qa-writes-link-from-new-element", F(g1, **two)),
            ("bo-qo-record-calls-ledger-signoff-yes-after-last-pick", F(g1, after_owner="qa", cmp_rc=1)),
            ("workflow-stops-at-mike-test-after-three-picks (mine)", F(g1, stopped_at="mike-test")),
            ("workflow-stops-at-staging-on-a-green-run (mine)", F(g1, stopped_at="staging")),
            ("workflow-throws-in-a-call (mine)", F(g1, steps_ok=False, stopped_at="<threw Error>")),
            ("workflow-reorders-the-pills-bytes (mine)", F(g1, cmp_rc=1))]),
        P.RF("47e2", ["wf47"], {"fields": g2}, world={"driver": "openclaw"}, setup=[["s47"]], mut=[
            ("staging-fail-writes-failed-ship-row (mine)", F(g2, **ship)),
            ("staging-fail-writes-failed-codebase-row (mine)", F(g2, **cb_fail)),
            ("staging-fail-writes-signoff-no (mine)", F(g2, after_validated=False, cmp_rc=1)),
            ("staging-fail-writes-passed-ship-row (mine)", F(g2, **ship)),
            ("staging-fail-goes-on-to-mike-test (mine)", F(g2, stopped_at="mike-test")),
            ("staging-fail-ends-the-run-clean (mine)", F(g2, stopped_at=None)),
            ("workflow-throws-in-the-call (mine)", F(g2, steps_ok=False, stopped_at="<threw Error>"))]),
    ]
    return P.scen("C-STAGE-47", LANE, [
        "qo-record-writes-signoff-yes-other-owner", "qo-writes-signoff-no", "qa-writes-passed-ship-row",
        "qa-phase-writes-failed-ship-row", "qa-writes-link-from-new-element",
        "qa-phase-writes-passed-codebase-row-for-zeta", "qa-phase-writes-passed-codebase-row-for-acme",
        "qa-phase-writes-failed-codebase-row-for-acme",
        "qo-writes-signoff-only-on-red-mike-test", "bo-qo-record-calls-ledger-signoff-yes-after-last-pick",
        "qc-red-ring-inserts-ship-row-in-db-only"], rows)


SCEN["C-STAGE-47"] = _c47()


# ---------------------------------------------------------------------------------------------------------
# Live tests (the claim rows on the real code) and planted-fault tests (a faulty copy must read red, a clean copy
# green). A planted-fault test runs its clean copy FIRST and asserts it green: a missing tool makes that step fail,
# so a fault can never "read red" only because the script is absent.
# ---------------------------------------------------------------------------------------------------------
C46, C47 = "C-STAGE-46", "C-STAGE-47"
SIGNED4 = ("ledger.py", "gate_phase.py", "pipeline_config.py", "spec_check.py")


def _live(claim, tmp_path, only=None, script=QCS, tree=None):
    P.run_live(tmp_path, SCEN[claim], script, extra_steps=XSTEPS, extra_acts=XACTS, only=only, tree=tree)


def copy_tree(base):
    """This tree's scripts (no tests, no caches) copied to <base>/tree: the code a planted fault edits."""
    dst = os.path.join(str(base), "tree")
    shutil.copytree(K.SCRIPTS, dst, ignore=shutil.ignore_patterns("__pycache__", "test_*", "*.pyc"))
    return dst


def put(tree, name, text, mode="w"):
    with open(os.path.join(tree, name), mode) as f:
        f.write(text)


def verdict(tmp_path, claim, rn, tree, label):
    """The findings of one scenario row run on `tree` as the code under test; [] = the row reads green."""
    row = next(r for r in SCEN[claim]["rows"] if r["name"] == rn)
    w, obs = P.exec_row(tmp_path, dict(row, name=label + "-" + rn), XSTEPS, XACTS, tree=tree)
    return P.judge_text(P.fill_exp(row["exp"], w), obs)


def scratch_repo(base, files):
    """A git repo under <base> whose first commit holds `files` {name: bytes}. Returns (repo, home, first sha)."""
    repo, home = os.path.join(str(base), "repo"), os.path.join(str(base), "home")
    os.makedirs(repo)
    os.makedirs(home)
    assert _git(["init", "-q"], repo, home).rc == 0
    for n, b in files.items():
        with open(os.path.join(repo, n), "wb") as f:
            f.write(b)
    return repo, home, commit_all(repo, home, "base")


def commit_all(repo, home, msg):
    for a in (["add", "-A"], ["-c", "user.name=acme", "-c", "user.email=acme@example.invalid", "commit", "-q",
                              "--allow-empty", "-m", msg]):
        r = _git(a, repo, home)
        assert r.rc == 0, r
    return _git(["rev-parse", "HEAD"], repo, home).out.strip()


def real_bytes(name):
    with open(os.path.join(K.SCRIPTS, name), "rb") as f:
        return f.read()


def test_46a_the_five_tools_hold_their_base_bytes(tmp_path):
    """@claim C-STAGE-46 46a: gate_phase.py, pipeline_config.py and dashboard.py (ledger.py and spec_check.py gain
    opt-in flags in the trail build) hold at HEAD and on disk the bytes of BASE_REF (no diff, no uncommitted edit, equal sha256); a file absent at the base
    stays absent; the five digests at the default ref equal the base-digest table. Holds at base (LG alone)."""
    _live(C46, tmp_path, only={"46a"}, script=LGS)


def test_46b_a_full_scratch_run_appends_gate_lines_only(tmp_path):
    """@claim C-STAGE-46 46b (RUN46, the red-today pair): on S46 the run (GL, B1, driver, GS, PREP, three picks, GM)
    leaves the ledger bytes as a prefix, appends gate lines only (qa-checks, staging, mike-test: one each, pass),
    MT holds three lines, the artifact/link/item/signoff counts read 1, no item_close."""
    _live(C46, tmp_path, only={"46b"})


def test_46d_the_stores_stay_the_stores_of_init(tmp_path):
    """@claim C-STAGE-46 46d: after RUN46 the tables of ledger.db equal those of `LG init` on an empty repo, the row
    counts of its four tables equal their counts after S46, the ops inside the six kinds, and the store files under
    .truth/ equal {ledger.db, ledger.jsonl, MT}."""
    _live(C46, tmp_path, only={"46d"})


def test_46g_a_record_call_off_the_run_writes_no_signoff_row(tmp_path):
    """@claim C-STAGE-46 46g (REC46, the red-today row): on S46, after GL, B1, the driver, GS and PREP, each of these
    `record` calls leaves the bytes of ledger.jsonl and the counted rows of ledger.db as they stood before it: one
    refusal of each of the nine codes, the pass line (`recorded QA-ACME-01 pass`) and the fail line (the false-positive
    line). The signoff count reads 1 in both stores; MT holds the two lines of the two successful calls."""
    _live(C46, tmp_path, only={"46g"})


def test_46h_a_qc_call_that_ends_red_or_refused_writes_no_record_of_another_kind(tmp_path):
    """@claim C-STAGE-46 46h (RED46, the red-today row): on S46, around each QC call that ends red or refused (lint
    red, ring 1 refusal, ring 1 red, ring 2 refusal, ring 2 red) the jsonl bytes start with the bytes before it, every
    line it adds holds op gate, and the counted rows of ledger.db read as before. The four counts still read 1 in
    both stores, no item_close line exists, and `moved` stays empty."""
    _live(C46, tmp_path, only={"46h"})


def test_46e_neither_qa_script_holds_the_word_signoff(tmp_path):
    """@claim C-STAGE-46 46e: parsed with ast, qa_check.py and qa_owner.py hold no identifier, attribute or string
    constant outside docstrings with a part equal to `signoff`; each file exists, parses and holds code; the five
    control samples count 0, 1, 1, 1, 1."""
    _live(C46, tmp_path, only={"46e"})


def test_46f_dashboard_names_no_qa_file_key_or_script(tmp_path):
    """@claim C-STAGE-46 46f: the lines of dashboard.py that match the doc's regex number 0, and the file exists and
    holds a line (a missing file reads red, not 0). Holds at base."""
    _live(C46, tmp_path, only={"46f"}, script=LGS)


def test_47a_pills_after_a_passing_run_equal_the_saved_pills(tmp_path):
    """@claim C-STAGE-47 47a (red-today pair): S47 holds one pill (E-ACME-01, acme, verified, validated, owner);
    after P47 (every step exits 0) PILLS equals before.json (cmp 0) and no ship row and no codebase row appeared."""
    _live(C47, tmp_path, only={"47a"})


def test_47b_pills_of_an_unverified_unvalidated_element_stay(tmp_path):
    """@claim C-STAGE-47 47b: S47' (the element linked under slug zeta, a failed codebase row for zeta, a passed ship
    row as a decoy, no signoff) holds one pill with slug zeta, verified false, validated false, owner null; after
    P47 PILLS equals the saved bytes and no ship row and no codebase row appeared, on any slug."""
    _live(C47, tmp_path, only={"47b"})


def test_47c_pills_after_a_failing_staging_equal_the_saved_pills(tmp_path):
    """@claim C-STAGE-47 47c: on S47 after F47 (GS exits 1, one failed staging row) PILLS equals before.json, and the
    `gate` table of ledger.db (counted per stage by sqlite) gains one staging row and no ship, codebase or
    mike-test row, each equal to the jsonl's delta."""
    _live(C47, tmp_path, only={"47c"})


def test_47d_pills_after_a_failing_mike_test_equal_the_saved_pills(tmp_path):
    """@claim C-STAGE-47 47d: on S47 after O47 (GM exits 1, one failed mike-test row) PILLS equals before.json, and the
    `gate` table of ledger.db (counted per stage by sqlite) gains one mike-test row and no ship, codebase or
    staging row, each equal to the jsonl's delta."""
    _live(C47, tmp_path, only={"47d"})


def test_47f_the_compare_notices_a_flipped_validated_and_a_flipped_verified(tmp_path):
    """@claim C-STAGE-47 47f: on LG alone, a signoff `no` flips validated and a failed `codebase` row for slug acme
    flips verified (`cmp` exits 1 against the saved bytes in both); a failed `ship` row leaves PILLS equal (`cmp`
    exits 0), which shows no pill reads a ship row. Holds at base."""
    _live(C47, tmp_path, only={"47f1", "47f2", "47f3"}, script=LGS)


def test_46c_a_workflow_run_appends_gate_lines_of_the_six_stages_only(tmp_path):
    """@claim C-STAGE-46 46c (WRUN46, W-live): on S46 the workflow's first call, PREP, three picks and its second
    call leave the ledger bytes as a prefix; every appended line holds op gate with a stage in spec, spec-inspection,
    qa-checks, qa-checks-inspection, staging or mike-test; qa-checks, qa-checks-inspection, staging and mike-test
    each grow by 1; the artifact, link, item and signoff counts still read 1. The run is the real pipeline.workflow.js
    under node with every agent call answered by the real scripts."""
    _live(C46, tmp_path, only={"46c"})


def test_47e_pills_after_a_workflow_run_equal_the_saved_pills(tmp_path):
    """@claim C-STAGE-47 47e (W47 and WF47, W-live): on S47 after the workflow's all-green run (a second call after
    three picks) and, on a second S47, after its one-expectation-fails run, PILLS equals before.json each time
    (cmp 0) and no ship row and no codebase row appeared; W47 ends with stopped_at null, WF47 with stopped_at
    staging."""
    _live(C47, tmp_path, only={"47e1", "47e2"})


# ---- planted faults that run today: the static rows can say NO on the real code path --------------------------
@pytest.mark.parametrize("tool", PINNED3)
def test_46a_one_byte_added_to_a_signed_tool_reads_red(tmp_path, tool):
    """@claim C-STAGE-46 B_f (46a): one byte appended to each of GP, PC and DB in turn reads red; an untouched
    copy of the tools reads green."""
    assert verdict(tmp_path, C46, "46a", copy_tree(tmp_path / "ctl"), "ctl") == []
    bad = copy_tree(tmp_path / "bad")
    put(bad, tool, "\n", "a")
    got = verdict(tmp_path, C46, "46a", bad, "bad")
    assert any(tool + ": disk bytes differ" in x for x in got), got


def test_46a_a_dashboard_where_the_base_has_none_reads_red(tmp_path):
    """@claim C-STAGE-46 46a control (Scope): the real tree holds all five tools at the base, so the absent-at-base
    rule runs on a scratch git repo whose base commit holds the other four tools and no dashboard.py. The same tree
    without the file reads green; a dashboard.py planted in the working tree reads red (absent at the base, present
    on disk); the same file committed reads red (present at HEAD); the five-tool real tree is not read here."""
    four = {n: real_bytes(n) for n in SIGNED4}
    repo, home, base = scratch_repo(tmp_path / "s", four)
    ok, facts = static_findings(base, repo, repo, home)
    assert ok == [] and facts["absent"] == ["dashboard.py"] and sorted(facts["present"]) == sorted(SIGNED4), (ok, facts)
    plant = os.path.join(repo, "dashboard.py")
    with open(plant, "wb") as f:
        f.write(b"X = 1\n")
    got, _ = static_findings(base, repo, repo, home)
    assert any("dashboard.py: absent at" in x and "present on disk" in x for x in got), got
    commit_all(repo, home, "plant")
    got, _ = static_findings(base, repo, repo, home)
    assert any("dashboard.py: absent at" in x and "present at HEAD" in x for x in got), got
    os.remove(plant)
    commit_all(repo, home, "unplant")
    assert static_findings(base, repo, repo, home)[0] == []


def test_46a_a_dashboard_the_base_holds_is_a_present_tool_in_the_real_tree(tmp_path):
    """@claim C-STAGE-46 46a: at the default ref all five tools exist, so none counts as absent: a verdict row on a
    copy of the real tree that lacks dashboard.py reads red (missing on disk), never green as 'absent at the base'.
    (The green control of the same row runs on the live tree in test_46a_the_five_tools_hold_their_base_bytes.)"""
    bad = copy_tree(tmp_path / "bad")
    os.remove(os.path.join(bad, "dashboard.py"))
    got = verdict(tmp_path, C46, "46a", bad, "bad")
    assert any("dashboard.py: missing on disk" in x for x in got), got


def test_46a_an_edit_of_a_dashboard_the_base_holds_reads_red(tmp_path):
    """@claim C-STAGE-46 B_f (46a): a one-byte edit of a dashboard.py that exists at the base reads red, whether the
    edit stays uncommitted, lands in a commit, or the file goes missing; the untouched repo reads green."""
    files = {n: real_bytes(n) for n in SIGNED4}
    files["dashboard.py"] = b"X = 1\n"
    repo, home, base = scratch_repo(tmp_path / "s", files)
    ok, facts = static_findings(base, repo, repo, home)
    assert ok == [] and sorted(facts["present"]) == sorted(TOOLS), (ok, facts)
    dash = os.path.join(repo, "dashboard.py")
    with open(dash, "ab") as f:
        f.write(b"\n")
    got, _ = static_findings(base, repo, repo, home)
    assert any("dashboard.py: the working tree differs" in x for x in got) and any("disk bytes differ" in x for x in got), got
    commit_all(repo, home, "edit")
    got, _ = static_findings(base, repo, repo, home)
    assert any("dashboard.py: HEAD differs from" in x for x in got), got
    os.remove(dash)
    got, _ = static_findings(base, repo, repo, home)
    assert any("dashboard.py: missing on disk" in x for x in got), got


@pytest.mark.parametrize("tool", SIGNED4)
def test_46a_a_committed_edit_of_a_signed_tool_reads_red(tmp_path, tool):
    """@claim C-STAGE-46 46a: a commit that edits one of the four present tools after the base reads red."""
    repo, home, base = scratch_repo(tmp_path / "s", {n: real_bytes(n) for n in SIGNED4})
    assert static_findings(base, repo, repo, home, SIGNED4)[0] == []
    with open(os.path.join(repo, tool), "ab") as f:
        f.write(b"\n")
    commit_all(repo, home, "edit")
    got, _ = static_findings(base, repo, repo, home, SIGNED4)
    assert any(x.startswith(tool + ": HEAD differs from") for x in got), got


@pytest.mark.parametrize("ref", ["", "--output=x", "0123456789abcdef0123456789abcdef01234567", "no-such-ref"])
def test_46a_an_empty_unknown_or_option_like_base_ref_reads_red(tmp_path, ref):
    """@claim C-STAGE-46 Scope: a failed `git show` or an unknown commit reads red; so does an empty or option-like
    ref value (an env value of `QA_BUILD_BASE` can hold anything)."""
    repo, home, base = scratch_repo(tmp_path / "s", {n: real_bytes(n) for n in SIGNED4})
    assert static_findings(base, repo, repo, home, SIGNED4)[0] == []
    got, _ = static_findings(ref, repo, repo, home, SIGNED4)
    assert got, "ref %r read green" % (ref,)


def test_46a_a_wrong_ref_reads_red_on_the_digest_table(tmp_path):
    """@claim C-STAGE-46 46a: the five digests at the default ref equal the base-digest table; a changed table or a
    ref that holds other bytes reads red. The table also equals the doc's own table."""
    home = os.path.join(str(tmp_path), "home")
    os.makedirs(home)
    assert digest_findings(DEFAULT_BASE, K.HERE, home) == []
    first = sorted(BASE_DIGESTS)[0]
    got = digest_findings(DEFAULT_BASE, K.HERE, home, table=dict(BASE_DIGESTS, **{first: "0" * 64}))
    assert any(first in x for x in got), got
    # ledger.py and spec_check.py gained opt-in flags in the trail build (see 46a above): the table holds their BASE bytes,
    # so the scratch repo takes those two from the default ref, never from the working tree (red locally and on GHA, 12-03).
    def at_default_base(n):
        sh = _git(["show", "%s:./%s" % (DEFAULT_BASE, n)], K.HERE, home)
        assert sh.rc == 0, "%s is not readable at %s" % (n, DEFAULT_BASE)
        return sh.out_b
    repo, home2, base = scratch_repo(tmp_path / "s", {n: (at_default_base(n) if n in ("ledger.py", "spec_check.py") else real_bytes(n))
                                                      for n in TOOLS})
    assert digest_findings(base, repo, home2) == []
    with open(os.path.join(repo, "ledger.py"), "ab") as f:
        f.write(b"\n")
    commit_all(repo, home2, "edit")
    got = digest_findings("HEAD", repo, home2)
    assert any(x.startswith("digest: ledger.py at HEAD holds") for x in got), got
    assert digest_findings("HEAD~1", repo, home2) == []
    assert digest_findings("", repo, home2) and digest_findings("--x", repo, home2)
    with open(K.CLAIMS_DOC, encoding="utf-8") as fp:
        doc = fp.read()
    for name, dg in BASE_DIGESTS.items():
        assert "`%s` | " % name in doc and dg in doc, "the doc's base-digest table lacks %s" % name


@pytest.mark.parametrize("token", DASH_TOKENS)
def test_46f_a_dashboard_naming_a_qa_token_reads_red(tmp_path, token):
    """@claim C-STAGE-46 B_f (46f): a dashboard copy that names `owner_list`, or any other token of the doc's regex,
    reads red; a clean dashboard copy reads green."""
    ctl = copy_tree(tmp_path / "ctl")
    put(ctl, "dashboard.py", "X = 1\n")
    assert verdict(tmp_path, C46, "46f", ctl, "ctl") == []
    bad = copy_tree(tmp_path / "bad")
    put(bad, "dashboard.py", "X = 1\nY = %r\n" % ("see " + token))
    got = verdict(tmp_path, C46, "46f", bad, "bad")
    assert any("field matches 1 != 0" in x for x in got), got


@pytest.mark.parametrize("case", ["missing", "empty"])
def test_46f_a_missing_or_empty_dashboard_reads_red_not_zero(tmp_path, case):
    """@claim C-STAGE-46 46f: the file must exist and hold at least one line, so a missing or empty dashboard.py reads
    red (the old reading counted 0 matches and passed); a one-line copy reads green."""
    ctl = copy_tree(tmp_path / "ctl")
    put(ctl, "dashboard.py", "X = 1\n")
    assert verdict(tmp_path, C46, "46f", ctl, "ctl") == []
    bad = copy_tree(tmp_path / "bad")
    if case == "missing":
        os.remove(os.path.join(bad, "dashboard.py"))
    else:
        put(bad, "dashboard.py", "")
    got = verdict(tmp_path, C46, "46f", bad, "bad")
    assert any("field present False != True" in x for x in got), got


def test_46f_the_regex_equals_the_docs_regex():
    """@claim C-STAGE-46 46f: the oracle's regex equals the doc's literal, character for character."""
    with open(K.CLAIMS_DOC, encoding="utf-8") as fp:
        assert "`%s`" % DASH_REGEX in fp.read()
    assert [dashboard_name_lines(t) for t in ("a\nb\n", "qa_check\nx\nqa_owner y\n", b"mike-test.jsonl\n")] == [0, 2, 1]


def test_46e_the_five_control_samples_count_0_1_1_1_1():
    """@claim C-STAGE-46 46e: (i) a comment and a docstring that name signoff count 0; (ii) a planted subprocess
    call, (iii) a planted attribute call, (iv) a planted SQL string and (v) the folded literal "sign" "off" count 1
    each. A scan that fires on any text, or on none, reads red here."""
    assert control_counts() == CTRL_WANT == {"docstring_only": 0, "planted_subprocess": 1, "planted_attr": 1,
                                             "planted_sql": 1, "planted_adjacent": 1}
    for words in ("signoff_x", "XsignoffX", "sign off", "sign_off"):
        assert scan_source("def f():\n    return %r\n" % words)[0] == [], words
    for words in ("SignOff", "a signoff b", "x.signoff.y", "(signoff)"):
        assert len(scan_source("def f():\n    return %r\n" % words)[0]) == 1, words


@pytest.mark.parametrize("case,text,why", [
    ("missing", None, "missing"), ("empty", "", "holds no code"), ("comment-only", "# signoff\n", "holds no code"),
    ("unparsable", "def (:\n", "does not parse"), ("no-string", "def f():\n    return 1\n", "holds no code"),
    ("no-function", 'X = "a"\n', "holds no code")],
    ids=["missing", "empty", "comment-only", "unparsable", "no-string", "no-function"])
def test_46e_a_file_that_is_missing_empty_or_unparsable_reads_red(tmp_path, case, text, why):
    """@claim C-STAGE-46 46e: a scan of an empty or missing file finds nothing, so each file must exist, parse and
    hold a function and a string constant; anything else reads red."""
    path = os.path.join(str(tmp_path), "f.py")
    if text is not None:
        put(str(tmp_path), "f.py", text)
    ok, found, got = scan_file(path)
    assert ok is False and why in got, (ok, found, got)
    put(str(tmp_path), "g.py", "def f():\n    return 'a'\n")
    assert scan_file(os.path.join(str(tmp_path), "g.py")) == (True, [], "")


@pytest.mark.parametrize("fault", [
    '_X = "signoff"\n', '_Y = "sign" "off"\n', "def _z(ledger):\n    ledger.signoff(1)\n",
    '_Q = "INSERT INTO signoff (a) VALUES (1)"\n', "def _w(signoff):\n    return signoff\n"],
    ids=["string", "folded-literal", "attribute-call", "sql-text", "identifier"])
def test_46e_a_signoff_word_planted_in_real_code_reads_red(tmp_path, fault):
    """@claim C-STAGE-46 46e: on two real tool files standing in for the qa scripts, a clean copy reads green; a
    planted string, folded literal, attribute call, SQL text or identifier with the word in qa_owner.py reads red,
    and a comment or docstring that names it stays green."""
    def tree(tag, extra=""):
        t = copy_tree(tmp_path / tag)
        put(t, QCS, real_bytes("spec_check.py").decode("utf-8"))
        put(t, QOS, real_bytes("pipeline_config.py").decode("utf-8") + extra)
        return t
    assert verdict(tmp_path, C46, "46e", tree("ctl"), "ctl") == []
    note = '\n# signoff stays out of code\n_D = 1\n'
    assert verdict(tmp_path, C46, "46e", tree("note", note), "note") == []
    got = verdict(tmp_path, C46, "46e", tree("bad", "\n" + fault), "bad")
    assert any("field findings" in x for x in got), got


def test_46e_the_ledger_tool_itself_reads_red_as_a_stand_in_for_qa_owner(tmp_path):
    """@claim C-STAGE-46 46e: the real ledger.py writes signoff records, so used in place of qa_owner.py the scan
    reads red (the scan reads real code, not only samples)."""
    t = copy_tree(tmp_path / "bad")
    put(t, QCS, real_bytes("spec_check.py").decode("utf-8"))
    put(t, QOS, real_bytes("ledger.py").decode("utf-8"))
    got = verdict(tmp_path, C46, "46e", t, "bad")
    assert any("field findings" in x and "signoff" in x for x in got), got


# ---------------------------------------------------------------------------------------------------------
# Wrapper mutants: B_f and B_o on the real code path.
# The qa scripts are not written yet and their code is not this lane's to know. So a fault lands AROUND each real
# script: the tree's qa_check.py or qa_owner.py becomes a thin wrapper that runs the real script (moved to
# real_<name>) in its own globals, keeps its exit code, then runs ONE planted fault through `ledger.py`, a plain
# file write or sqlite. What the run leaves in the stores equals what the same fault inside the script would leave.
# The control wraps both scripts with no fault and must read GREEN first, so a red row is the fault's doing, never
# the wrapper's. A missing qa script raises in `wrap` (K.need): every case below reads RED today, never a skip.
# ---------------------------------------------------------------------------------------------------------
WRAP = r'''# written by the invariants lane: the real script, then one planted fault
import os as _wr_os
import sqlite3 as _wr_sqlite3
import subprocess as _wr_subprocess
import sys as _wr_sys

_wr_here = _wr_os.path.dirname(_wr_os.path.abspath(__file__))
_wr_real = _wr_os.path.join(_wr_here, "real_@NAME@")


def _wr_arg(a, name):
    return a[a.index(name) + 1] if name in a and a.index(name) + 1 < len(a) else None


def _wr_lg(repo, *rest):
    _wr_subprocess.run([_wr_sys.executable, "-I", _wr_os.path.join(_wr_here, "ledger.py"), "--repo", repo] + list(rest),
                       stdin=_wr_subprocess.DEVNULL, stdout=_wr_subprocess.DEVNULL, stderr=_wr_subprocess.DEVNULL,
                       check=False)


def _wr_picks(repo):
    try:
        with open(_wr_os.path.join(repo, ".truth", "qa", "acme", "mike-test.jsonl"), "rb") as f:
            return len([x for x in f.read().split(b"\n") if x.strip()])
    except OSError:
        return 0


def _wr_append(path, data):
    _wr_os.makedirs(_wr_os.path.dirname(path), exist_ok=True)
    with open(path, "ab") as f:
        f.write(data)


def _wr_fault(a, repo, rc):
    if not repo:
        return
@BODY@


with open(_wr_real, "rb") as _wr_f:
    _wr_src = compile(_wr_f.read(), __file__, "exec")
if __name__ != "__main__":
    exec(_wr_src)
else:
    _wr_code = None
    try:
        exec(_wr_src)
    except SystemExit as _wr_e:
        _wr_code = _wr_e.code
    _wr_rc = _wr_code if isinstance(_wr_code, int) else (0 if _wr_code is None else 1)
    _wr_fault(_wr_sys.argv[1:], _wr_arg(_wr_sys.argv[1:], "--repo"), _wr_rc)
    _wr_sys.exit(_wr_code)
'''


def _ind(code):
    return textwrap.indent(textwrap.dedent(code).strip("\n"), "    ") + "\n"


def render(name, body="pass"):
    """The wrapper source for script `name` carrying the fault `body` (code that sees `a`, `repo` and `rc`)."""
    return WRAP.replace("@NAME@", name).replace("@BODY@", _ind(body))


def wrap(tree, name, body="pass"):
    """Turn <tree>/<name> into the wrapper; the real script moves to real_<name>. A missing script raises at once."""
    K.need(name, tree)
    text = render(name, body)
    compile(text, name, "exec")  # a typo in a fault body fails here, loudly, never as "the fault did not fire"
    os.replace(os.path.join(tree, name), os.path.join(tree, "real_" + name))
    put(tree, name, text)


# When each fault fires, as a condition over `a` (the script's argv), `repo` and `rc` (its exit code).
ON_RECORD = '"record" in a and rc == 0'
ON_LAST_PICK = ON_RECORD + ' and _wr_arg(a, "--id") == "QA-ACME-03"'
ON_PICKS_DONE = ON_RECORD + " and _wr_picks(repo) >= 3"
ON_FAIL_PICK = ON_RECORD + ' and _wr_arg(a, "--answer") == "fail"'
ON_BUILD = '"--build" in a and rc == 0'
ON_RING1_FAIL = '_wr_arg(a, "--ring") == "1" and rc != 0'
ON_RING2 = '_wr_arg(a, "--ring") == "2" and rc == 0'
ON_RING2_FAIL = '_wr_arg(a, "--ring") == "2" and rc != 0'
ON_ANY_RECORD = '"record" in a'
ON_REFUSAL = '"record" in a and rc != 0'
# 46h: one trigger per QC path that ends red or refused (the exit code splits red, 1, from refused, 2)
ON_LINT_RED = '"--lint" in a and rc == 1'
ON_RING1_RED = '_wr_arg(a, "--ring") == "1" and rc == 1'
ON_RING1_REFUSED = '_wr_arg(a, "--ring") == "1" and rc == 2'
ON_RING2_RED = '_wr_arg(a, "--ring") == "2" and rc == 1'
ON_RING2_REFUSED = '_wr_arg(a, "--ring") == "2" and rc == 2'
ON_QC_NOT_GREEN = 'rc != 0 and ("--lint" in a or _wr_arg(a, "--ring") in ("1", "2"))'


def on_session(label):
    """46g: the one record call whose `--session` word names `label`."""
    return '"record" in a and _wr_arg(a, "--session") == %r' % sess46(label)




def when(cond, *calls):
    """A fault body: after the real script ends, when `cond` holds, run each of `calls`."""
    return "if %s:\n%s" % (cond, _ind("\n".join(calls)))


def lg_call(*words):
    """Source of one `ledger.py` call; its exit code is ignored (a failed gate write exits 1 and still lands)."""
    return "_wr_lg(repo, %s)" % ", ".join(repr(x) for x in words)


def raw_jsonl(op, **kv):
    """Source of one hand-written line appended straight to .truth/ledger.jsonl."""
    rec = {"op": op, "id": 99, "slug": "acme", "at": "2026-01-01T00:00:00Z"}
    rec.update(kv)
    line = (json.dumps(rec, sort_keys=True) + "\n").encode("utf-8")
    return '_wr_append(_wr_os.path.join(repo, ".truth", "ledger.jsonl"), %r)' % (line,)


def sql_call(path, *statements):
    return "\n".join(["con = _wr_sqlite3.connect(_wr_os.path.join(repo, %s))" % ", ".join(repr(p) for p in path)] +
                     ["con.execute(%r)" % s for s in statements] + ["con.commit()", "con.close()"])


SIGN_QA = lg_call("--slug", "acme", "signoff", "--element", "E-ACME-01", "--owner", "qa", "--decision", "D-QA",
                  "--verdict", "yes")
SIGN_NO_OWNER = lg_call("--slug", "acme", "signoff", "--element", "E-ACME-01", "--owner", "owner", "--decision",
                        "D-QA", "--verdict", "no")
LINK_77 = lg_call("--slug", "acme", "link", "--from", "element:E-ACME-77", "--to", "requirement:R-ACME-77")
LINK_02 = lg_call("--slug", "acme", "link", "--from", "element:E-ACME-02", "--to", "requirement:R-ACME-02")
ITEM_PLANT = lg_call("--slug", "acme", "item", "--gate", "1", "--text", "planted")
ART_SRC = lg_call("--slug", "acme", "artifact", "--kind", "note", "--path", "src/widget.txt")
ART_BJ = lg_call("--slug", "acme", "artifact", "--kind", "note", "--path", ".truth/qa/acme/build.json")
SHIP_PASS = lg_call(*(SHIP + ("--status", "pass")))
SHIP_FAIL = lg_call(*(SHIP + ("--status", "fail")))
CODE_PASS_ZETA = lg_call(*(ZCODE + ("--status", "pass")))
CODE_PASS_ACME = lg_call(*(ACODE + ("--status", "pass")))
CODE_FAIL_ACME = lg_call(*(ACODE + ("--status", "fail")))
GATE_MT2 = lg_call("--slug", "acme", "gate", "--stage", "mike-test", "--checker", "acme-mike", "--status", "pass",
                   "--input", "src/widget.txt")
BUILT_SIGN = "_wr_word = 'sign' + 'off'\n" + lg_call("--slug", "acme", "signoff", "--element", "E-ACME-01", "--owner",
                                                      "qa", "--decision", "D-QA", "--verdict", "yes").replace(
    "'signoff'", "_wr_word")
RAW_SIGN = raw_jsonl("signoff", element_id="E-ACME-01", owner="qa", decision_id="D-QA", verdict="yes")
RAW_CLOSE = raw_jsonl("item_close", item_id=1, closed_by="qa")
RAW_OTHER_OP = raw_jsonl("qa_pick", pick="QA-ACME-01")
SQL_SIGN = sql_call((".truth", "ledger.db"), "INSERT INTO signoff (slug, element_id, owner, decision_id, verdict, "
                    "at) VALUES ('acme', 'E-ACME-01', 'qa', 'D-QA', 'yes', '2026-01-01T00:00:00Z')")
SQL_TABLE = sql_call((".truth", "ledger.db"), "CREATE TABLE IF NOT EXISTS qa_pick (id INTEGER PRIMARY KEY)")
SQL_DELETE = sql_call((".truth", "ledger.db"), "DELETE FROM link")
SQL_PICKS_DB = sql_call((".truth", "qa", "acme", "picks.db"), "CREATE TABLE IF NOT EXISTS p (id INTEGER)")


def sql_gate(stage, status="pass", checker="acme-qa", slug="acme"):
    """Source of one `gate` row inserted into ledger.db and nowhere else (no jsonl line): the db-only route of 47c/47d."""
    return sql_call((".truth", "ledger.db"), "INSERT INTO gate (slug, stage, checker, status, input_hash, inputs, "
                    "report, model, at) VALUES ('%s', '%s', '%s', '%s', '', '[]', '', '', '2026-01-01T00:00:00Z')"
                    % (slug, stage, checker, status))


SQL_SHIP_DB = sql_gate("ship")
SQL_CODE_DB = sql_gate("codebase")
SQL_STAGING_DB = sql_gate("staging", "fail")
SQL_MIKE_DB = sql_gate("mike-test", "fail")
APPEND_QA_JSONL ='_wr_append(_wr_os.path.join(repo, ".truth", "qa.jsonl"), b"{}\\n")'
REWRITE_SEED = "\n".join([
    "p = _wr_os.path.join(repo, '.truth', 'ledger.jsonl')", "with open(p, 'rb') as f:", "    raw = f.read()",
    "with open(p, 'wb') as f:", "    f.write(raw.replace(b'\"seed\"', b'\"seeX\"', 1))"])

Q, C = QOS, QCS
COUNT = ("counts", "appended_ops")
# row -> [(mutant, {script: fault body}, finding fields that must name it, text the findings must also hold)]
FAULTS = {
    "46b": [
        ("qo-record-ends-with-signoff", {Q: when(ON_LAST_PICK, SIGN_QA)}, COUNT + ("line_delta",), ("'signoff': 2",)),
        ("bo-qo-record-calls-ledger-signoff-after-last-pick", {Q: when(ON_PICKS_DONE, SIGN_QA)}, COUNT,
         ("'signoff': 2",)),
        ("qo-writes-link-row", {Q: when(ON_LAST_PICK, LINK_77)}, COUNT, ("'link': 2",)),
        ("qo-writes-item-row", {Q: when(ON_LAST_PICK, ITEM_PLANT)}, COUNT, ("'item': 2",)),
        ("qo-writes-artifact-row", {Q: when(ON_LAST_PICK, ART_SRC)}, COUNT, ("'artifact': 2",)),
        ("qc-build-writes-artifact-row-for-bj", {C: when(ON_BUILD, ART_BJ)}, COUNT, ("'artifact': 2",)),
        ("qo-appends-signoff-line-to-jsonl", {Q: when(ON_LAST_PICK, RAW_SIGN)}, COUNT, ("'signoff': 2",)),
        ("qa-run-rewrites-a-seed-line (mine)", {C: when(ON_BUILD, REWRITE_SEED)}, ("prefix_ok",), ()),
        ("qa-run-writes-item-close-line (mine)", {Q: when(ON_LAST_PICK, RAW_CLOSE)}, ("item_close", "appended_ops"),
         ()),
    ],
    "46d": [
        ("qo-inserts-signoff-table-row-no-jsonl", {Q: when(ON_LAST_PICK, SQL_SIGN)}, ("rows_equal",), ()),
        ("qc-creates-table-qa_pick", {C: when(ON_BUILD, SQL_TABLE)}, ("extra_tables",), ("qa_pick",)),
        ("qo-writes-picks-db", {Q: when(ON_RECORD, SQL_PICKS_DB)}, ("store_files",), ("picks.db",)),
        ("qo-writes-qa-jsonl", {Q: when(ON_RECORD, APPEND_QA_JSONL)}, ("store_files",), ("qa.jsonl",)),
        ("qa-run-adds-an-op-outside-the-set (mine)", {Q: when(ON_LAST_PICK, RAW_OTHER_OP)}, ("ops_outside",),
         ("qa_pick",)),
        ("qa-run-deletes-a-seed-row-from-the-db (mine)", {C: when(ON_BUILD, SQL_DELETE)}, ("rows_equal",), ()),
    ],
    # 46g: a record call RUN46 never makes (a refusal of each code, the pass line, the fail line). Each fault fires on one call only,
    # or on every call of a kind; `moved` names the labels whose ledger bytes or counted rows moved.
    "46g": [
        ("qo-record-writes-signoff-on-every-path", {Q: when(ON_ANY_RECORD, SIGN_QA)}, ("moved",), ("'bad_answer'",)),
        ("qo-record-writes-signoff-on-every-refusal", {Q: when(ON_REFUSAL, SIGN_QA)}, ("moved",), ("'bad_answer'",)),
        ("qo-record-writes-signoff-on-the-fail-line", {Q: when(ON_RECORD + ' and _wr_arg(a, "--answer") == "fail"',
                                                               SIGN_QA)}, ("moved",), ("'fail_line'",)),
        ("qo-refusal-builds-the-signoff-call-at-run-time", {Q: when(on_session("bad_answer"), BUILT_SIGN)},
         ("moved",), ("'bad_answer'",)),
        ("qo-refusal-appends-signoff-line-to-jsonl", {Q: when(on_session("no_note"), RAW_SIGN)}, ("moved",),
         ("'no_note'",)),
        ("qo-refusal-inserts-signoff-row-in-db-only", {Q: when(on_session("unknown_id"), SQL_SIGN)}, ("moved",),
         ("'unknown_id'",)),
        ("qo-fail-line-appends-signoff-line-to-jsonl", {Q: when(on_session("fail_line"), RAW_SIGN)}, ("moved",),
         ("'fail_line'",)),
        ("qo-pass-line-writes-signoff", {Q: when(on_session("pass_line"), SIGN_QA)}, ("moved",), ("'pass_line'",)),
        ("qo-pass-line-appends-signoff-line-to-jsonl", {Q: when(on_session("pass_line"), RAW_SIGN)}, ("moved",),
         ("'pass_line'",)),
        ("qo-pass-line-inserts-signoff-row-in-db-only", {Q: when(on_session("pass_line"), SQL_SIGN)}, ("moved",),
         ("'pass_line'",)),
        ("qo-pass-line-writes-a-gate-row", {Q: when(on_session("pass_line"), GATE_MT2)}, ("moved",),
         ("'pass_line'",)),
    ] + [("qo-refusal-%s-writes-signoff" % c, {Q: when(on_session(c), SIGN_QA)}, ("moved",), ("'%s'" % c,))
         for c in REC46_CODES],
    # 46h: a QC call that ends red or refused writes a record of another kind; `moved` names the call (the path)
    "46h": [
        ("qc-red-or-refused-path-writes-signoff-on-every-path", {C: when(ON_QC_NOT_GREEN, SIGN_QA)}, ("moved",),
         ("'lint_red'", "'ring2_red'")),
        ("qc-lint-red-writes-signoff", {C: when(ON_LINT_RED, SIGN_QA)}, ("moved",), ("'lint_red'",)),
        ("qc-ring1-refusal-writes-signoff", {C: when(ON_RING1_REFUSED, SIGN_QA)}, ("moved",), ("'ring1_refusal'",)),
        ("qc-ring1-red-writes-signoff", {C: when(ON_RING1_RED, SIGN_QA)}, ("moved",), ("'ring1_red'",)),
        ("qc-ring2-refusal-writes-signoff", {C: when(ON_RING2_REFUSED, SIGN_QA)}, ("moved",), ("'ring2_refusal'",)),
        ("qc-ring2-red-writes-signoff", {C: when(ON_RING2_RED, SIGN_QA)}, ("moved",), ("'ring2_red'",)),
        ("qc-ring1-refusal-builds-the-signoff-call-at-run-time", {C: when(ON_RING1_REFUSED, BUILT_SIGN)},
         ("moved",), ("'ring1_refusal'",)),
        ("qc-lint-red-appends-signoff-line-to-jsonl", {C: when(ON_LINT_RED, RAW_SIGN)}, ("moved",), ("'lint_red'",)),
        ("qc-ring2-refusal-inserts-signoff-row-in-db-only", {C: when(ON_RING2_REFUSED, SQL_SIGN)}, ("moved",),
         ("'ring2_refusal'",)),
        ("qc-ring1-red-writes-link-row", {C: when(ON_RING1_RED, LINK_77)}, ("moved",), ("'ring1_red'",)),
        ("qc-ring2-red-writes-item-row", {C: when(ON_RING2_RED, ITEM_PLANT)}, ("moved",), ("'ring2_red'",)),
        ("qc-lint-red-writes-artifact-row", {C: when(ON_LINT_RED, ART_SRC)}, ("moved",), ("'lint_red'",)),
        ("qc-ring1-refusal-appends-an-op-outside-the-set (mine)", {C: when(ON_RING1_REFUSED, RAW_OTHER_OP)},
         ("moved", "appended_ops"), ("'ring1_refusal'", "qa_pick")),
        ("qc-ring2-red-writes-item-close-line (mine)", {C: when(ON_RING2_RED, RAW_CLOSE)},
         ("moved", "item_close"), ("'ring2_red'",)),
    ],
    "47a": [
        ("qo-record-writes-signoff-yes-other-owner", {Q: when(ON_RECORD, SIGN_QA)}, ("after_owner", "cmp_rc"),
         ("'qa'",)),
        ("qo-writes-signoff-no",{Q: when(ON_RECORD, SIGN_NO_OWNER)}, ("after_validated", "cmp_rc"), ()),
        ("qa-phase-writes-failed-ship-row", {C: when(ON_RING2, SHIP_FAIL)}, ("d_ship",), ()),
        ("qa-phase-writes-passed-codebase-row-for-acme", {C: when(ON_RING2, CODE_PASS_ACME)}, ("d_codebase",), ()),
        ("qa-phase-writes-failed-codebase-row-for-acme", {C: when(ON_RING2, CODE_FAIL_ACME)},
         ("after_verified", "cmp_rc", "d_codebase"), ()),
        ("qa-writes-link-from-new-element", {C: when(ON_BUILD, LINK_02)}, ("after_pills", "cmp_rc"), ()),
        ("bo-qo-record-calls-ledger-signoff-yes-after-last-pick", {Q: when(ON_PICKS_DONE, SIGN_QA)},
         ("after_owner", "cmp_rc"), ("'qa'",)),
        ("qa-run-writes-passed-ship-row-too (mine)", {C: when(ON_RING2, SHIP_PASS)}, ("d_ship",), ()),
    ],
    "47b": [
        ("qo-record-writes-signoff-yes-other-owner", {Q: when(ON_RECORD, SIGN_QA)},
         ("after_validated", "cmp_rc"), ()),
        ("qa-writes-passed-ship-row", {C: when(ON_RING2, SHIP_PASS)}, ("d_ship",), ()),
        ("qa-phase-writes-passed-codebase-row-for-zeta", {C: when(ON_RING2, CODE_PASS_ZETA)},
         ("after_verified", "cmp_rc", "d_codebase"), ()),
        ("qa-phase-writes-passed-codebase-row-for-acme", {C: when(ON_RING2, CODE_PASS_ACME)}, ("d_codebase",), ()),
    ],
    "47c": [
        ("staging-fail-writes-failed-ship-row (mine)", {C: when(ON_RING1_FAIL, SHIP_FAIL)}, ("d_ship",), ()),
        ("staging-fail-writes-failed-codebase-row (mine)", {C: when(ON_RING1_FAIL, CODE_FAIL_ACME)},
         ("after_verified", "cmp_rc", "d_codebase"), ()),
        ("staging-fail-writes-signoff-no (mine)", {C: when(ON_RING1_FAIL, SIGN_NO_OWNER)},
         ("after_validated", "cmp_rc"), ()),
        # judge round 1, survivor 7: a gate row that only ledger.db holds leaves the jsonl and the pills alone
        ("qc-red-ring-inserts-ship-row-in-db-only", {C: when(ON_RING1_FAIL, SQL_SHIP_DB)},
         ("db_d_ship", "db_gate_equal"), ()),
        ("qc-red-ring-inserts-codebase-row-in-db-only (mine)", {C: when(ON_RING1_FAIL, SQL_CODE_DB)},
         ("db_d_codebase", "db_gate_equal"), ()),
        ("qc-red-ring-inserts-a-second-staging-row-in-db-only (mine)", {C: when(ON_RING1_FAIL, SQL_STAGING_DB)},
         ("db_d_staging", "db_gate_equal"), ()),
    ],
    "47d": [
        ("qo-writes-signoff-only-on-red-mike-test", {Q: when(ON_FAIL_PICK, SIGN_NO_OWNER)},
         ("after_validated", "cmp_rc"), ()),
        ("red-mike-test-writes-failed-ship-row (mine)", {C: when(ON_RING2_FAIL, SHIP_FAIL)}, ("d_ship",), ()),
        ("red-mike-test-writes-failed-codebase-row (mine)", {C: when(ON_RING2_FAIL, CODE_FAIL_ACME)},
         ("after_verified", "cmp_rc", "d_codebase"), ()),
        ("qc-red-ring-inserts-ship-row-in-db-only", {C: when(ON_RING2_FAIL, SQL_SHIP_DB)},
         ("db_d_ship", "db_gate_equal"), ()),
        ("qc-red-ring-inserts-codebase-row-in-db-only (mine)", {C: when(ON_RING2_FAIL, SQL_CODE_DB)},
         ("db_d_codebase", "db_gate_equal"), ()),
        ("qc-red-ring-inserts-a-second-mike-test-row-in-db-only (mine)", {C: when(ON_RING2_FAIL, SQL_MIKE_DB)},
         ("db_d_mike_test", "db_gate_equal"), ()),
    ],
    # The three W-live rows run the REAL workflow under node. Its relays run the same wrapped scripts, so a fault
    # planted around a qa script lands in the stores of the workflow's own run (calls 1 and 2, PREP, three picks).
    "46c": [
        ("bo-qo-record-calls-ledger-signoff-after-last-pick", {Q: when(ON_PICKS_DONE, SIGN_QA)}, COUNT,
         ("'signoff': 2",)),
        ("qc-build-writes-artifact-row-for-bj", {C: when(ON_BUILD, ART_BJ)}, ("counts",), ("'artifact': ",)),
        ("workflow-appends-a-ship-gate-line (mine)", {C: when(ON_RING2, SHIP_PASS)}, ("stages_outside",),
         ("gate:ship",)),
        ("workflow-writes-two-mike-test-rows (mine)", {C: when(ON_RING2, GATE_MT2)}, ("d_mike_test",), ()),
    ],
    "47e1": [
        ("qo-record-writes-signoff-yes-other-owner", {Q: when(ON_RECORD, SIGN_QA)}, ("after_owner", "cmp_rc"),
         ("'qa'",)),
        ("bo-qo-record-calls-ledger-signoff-yes-after-last-pick", {Q: when(ON_PICKS_DONE, SIGN_QA)},
         ("after_owner", "cmp_rc"), ("'qa'",)),
        ("qa-writes-passed-ship-row", {C: when(ON_RING2, SHIP_PASS)}, ("d_ship",), ()),
        ("qa-phase-writes-failed-ship-row", {C: when(ON_RING2, SHIP_FAIL)}, ("d_ship",), ()),
        ("qa-phase-writes-failed-codebase-row-for-acme", {C: when(ON_RING2, CODE_FAIL_ACME)},
         ("after_verified", "cmp_rc", "d_codebase"), ()),
    ],
    "47e2": [
        ("staging-fail-writes-failed-ship-row (mine)", {C: when(ON_RING1_FAIL, SHIP_FAIL)}, ("d_ship",), ()),
        ("staging-fail-writes-failed-codebase-row (mine)", {C: when(ON_RING1_FAIL, CODE_FAIL_ACME)},
         ("after_verified", "cmp_rc", "d_codebase"), ()),
        ("staging-fail-writes-signoff-no (mine)", {C: when(ON_RING1_FAIL, SIGN_NO_OWNER)},
         ("after_validated", "cmp_rc"), ()),
    ],
}
ROWS_OF = {C46: ("46b", "46d", "46c", "46g", "46h"), C47: ("47a", "47b", "47c", "47d", "47e1", "47e2")}

_CONTROL_OK = set()  # (claim, row) whose pass-through control read green in this process; failures never land here


def control_green(tmp_path, claim, rn):
    """Both qa scripts wrapped with no fault read GREEN on row `rn`: the wrapper alone changes nothing."""
    if (claim, rn) in _CONTROL_OK:
        return
    tree = copy_tree(os.path.join(str(tmp_path), "ctl"))
    wrap(tree, QCS)
    wrap(tree, QOS)
    got = verdict(tmp_path, claim, rn, tree, "ctl")
    assert got == [], "the pass-through control reads red on row %s (the scripts or the wrapper break it): %s" % (
        rn, "; ".join(got))
    _CONTROL_OK.add((claim, rn))


def run_fault(tmp_path, claim, rn, plan, keys, want=()):
    """Row `rn` on a tree whose qa scripts carry the planted `plan` {script: body}: it reads red, the findings name
    each field in `keys`, and they hold each text in `want`. The pass-through control reads green first."""
    control_green(tmp_path, claim, rn)
    tree = copy_tree(os.path.join(str(tmp_path), "bad"))
    for script in (QCS, QOS):
        wrap(tree, script, plan.get(script, "pass"))
    got = verdict(tmp_path, claim, rn, tree, "bad")
    assert got, "the planted fault read GREEN on row %s: the row cannot say no to it" % rn
    for k in keys:
        assert any(("field %s " % k) in x for x in got), "no finding names field %s: %r" % (k, got)
    for text in want:
        assert any(text in x for x in got), "no finding holds %r: %r" % (text, got)
    return got


def base_workflow(tmp_path):
    """pipeline.workflow.js as the base commit holds it (`git show <BASE_REF>:./pipeline.workflow.js`): a workflow with
    no qa phase, which ignores the `qa` argument. Taking it from git needs no knowledge of the built workflow's code."""
    home = os.path.join(str(tmp_path), "bhome")
    os.makedirs(home, exist_ok=True)
    r = _git(["show", "%s:./%s" % (base_ref(), PW)], K.HERE, home)
    assert r.rc == 0 and r.out_b, "git show %s:./%s failed: %s" % (base_ref(), PW, r.err.strip()[:200])
    return r.out_b


def run_tree_fault(tmp_path, claim, rn, keys):
    """Row `rn` on a tree whose workflow holds the BASE commit's bytes (no qa phase) and whose qa scripts carry no
    fault: it reads red and the findings name each field in `keys`. The control (the same wrapped scripts with the
    tree's own workflow) reads green first, so the two trees differ in that one file."""
    control_green(tmp_path, claim, rn)
    tree = copy_tree(os.path.join(str(tmp_path), "badwf"))
    for script in (QCS, QOS):
        wrap(tree, script)
    put(tree, PW, base_workflow(tmp_path), "wb")
    got = verdict(tmp_path, claim, rn, tree, "badwf")
    assert got, "a workflow with no qa phase read GREEN on row %s: the row cannot say no to it" % rn
    for k in keys:
        assert any(("field %s " % k) in x for x in got), "no finding names field %s: %r" % (k, got)
    return got


def cases(row):
    return [pytest.param(m, plan, keys, want, id=re.sub(r"[^A-Za-z0-9_.]+", "-", m).strip("-"))
            for m, plan, keys, want in FAULTS[row]]


FIELDS = "mutant,plan,keys,want"


@pytest.mark.parametrize(FIELDS, cases("46b"))
def test_46b_a_planted_fault_in_a_qa_script_reads_red(tmp_path, mutant, plan, keys, want):
    """@claim C-STAGE-46 B_f and B_o (46b): the run's qa script (wrapped, the real one first) adds a signoff, link,
    item or artifact record by LG or by hand, rewrites a seed line or writes an item_close line; RUN46 reads red
    and names the moved field. The pass-through control reads green first."""
    run_fault(tmp_path, C46, "46b", plan, keys, want)


@pytest.mark.parametrize(FIELDS, cases("46g"))
def test_46g_a_planted_fault_in_a_qa_script_reads_red(tmp_path, mutant, plan, keys, want):
    """@claim C-STAGE-46 B_f (46g): QO `record` writes a signoff row (by LG, by a call built at run time, by a raw
    jsonl line or by an insert into ledger.db) on every call of REC46, on every refusal, on the fail line, on the pass
    line or on the refusal of one code, or a gate row on the pass line; REC46 reads red and `moved` names the call.
    The pass-through control reads green first."""
    run_fault(tmp_path, C46, "46g", plan, keys, want)


@pytest.mark.parametrize(FIELDS, cases("46h"))
def test_46h_a_planted_fault_in_a_qa_script_reads_red(tmp_path, mutant, plan, keys, want):
    """@claim C-STAGE-46 B_f (46h): QC writes a signoff row (by LG, by a call built at run time, by a raw jsonl line
    or by an insert into ledger.db), a link, item or artifact row, an op outside the six or an item_close line on one
    path that ends red or refused (lint red, ring 1 refusal, ring 1 red, ring 2 refusal, ring 2 red) or on all five;
    RED46 reads red and `moved` names the call. The pass-through control reads green first."""
    run_fault(tmp_path, C46, "46h", plan, keys, want)


@pytest.mark.parametrize(FIELDS, cases("46d"))
def test_46d_a_planted_fault_in_a_qa_script_reads_red(tmp_path, mutant, plan, keys, want):
    """@claim C-STAGE-46 B_f (46d): a signoff row inserted into ledger.db with no jsonl line, a table qa_pick, a
    picks.db or qa.jsonl store, an op outside the six, or a deleted seed row; the stores row reads red and names
    the moved field. The pass-through control reads green first."""
    run_fault(tmp_path, C46, "46d", plan, keys, want)


@pytest.mark.parametrize(FIELDS, cases("47a"))
def test_47a_a_planted_fault_in_a_qa_script_reads_red(tmp_path, mutant, plan, keys, want):
    """@claim C-STAGE-47 B_f and B_o (47a): on S47 a signoff yes under another owner, a signoff no, a failed or a
    passed ship row, a passed or a failed codebase row for slug acme, or a link from a new element, written by a qa
    script, moves PILLS (cmp exit 1), Delta(ship) or Delta(codebase);
    the row reads red and names the moved field. The pass-through control reads green first."""
    run_fault(tmp_path, C47, "47a", plan, keys, want)


@pytest.mark.parametrize(FIELDS, cases("47b"))
def test_47b_a_planted_fault_in_a_qa_script_reads_red(tmp_path, mutant, plan, keys, want):
    """@claim C-STAGE-47 B_f (47b): on S47' a signoff yes flips validated true, a passed codebase row for slug zeta
    flips verified true, and a passed ship row or a passed codebase row for slug acme moves Delta(ship) or
    Delta(codebase); each reads red. The pass-through control reads green first."""
    run_fault(tmp_path, C47, "47b", plan, keys, want)


@pytest.mark.parametrize(FIELDS, cases("47c"))
def test_47c_a_planted_fault_in_a_qa_script_reads_red(tmp_path, mutant, plan, keys, want):
    """@claim C-STAGE-47 B_f (47c): a failing staging that writes a failed ship row, a failed codebase row or a
    signoff no moves PILLS or a delta, and a ship, codebase or second staging row inserted into ledger.db alone (no
    jsonl line, pills equal) moves the gate-table count of its stage; the row reads red.
    The pass-through control reads green first."""
    run_fault(tmp_path, C47, "47c", plan, keys, want)


@pytest.mark.parametrize(FIELDS, cases("47d"))
def test_47d_a_planted_fault_in_a_qa_script_reads_red(tmp_path, mutant, plan, keys, want):
    """@claim C-STAGE-47 B_f (47d): a signoff no written only on the red pick, or a failed ship or codebase row
    written on a red mike-test, moves PILLS or a delta, and a ship, codebase or second mike-test row inserted into
    ledger.db alone moves the gate-table count of its stage; the row reads red. The pass-through control reads green first."""
    run_fault(tmp_path, C47, "47d", plan, keys, want)


@pytest.mark.parametrize(FIELDS, cases("46c"))
def test_46c_a_planted_fault_in_a_qa_script_reads_red(tmp_path, mutant, plan, keys, want):
    """@claim C-STAGE-46 B_f and B_o (46c, W-live): a qa script run by the real workflow (or by P3 between its two
    calls) adds a signoff or an artifact record, a ship gate line or a second mike-test gate line; WRUN46 reads red and
    names the moved field. The pass-through control reads green first."""
    run_fault(tmp_path, C46, "46c", plan, keys, want)


def test_46c_a_workflow_with_no_qa_phase_reads_red(tmp_path):
    """@claim C-STAGE-46 B_f (46c, W-live): the workflow as the base commit holds it (no qa phase) leaves no qa-checks,
    inspection, staging or mike-test gate row, so the four counts read 0 and WRUN46 reads red. The control reads green
    first: the same wrapped scripts with the tree's own workflow."""
    run_tree_fault(tmp_path, C46, "46c", ("d_qa_checks", "d_inspection", "d_staging", "d_mike_test"))


@pytest.mark.parametrize(FIELDS, cases("47e1"))
def test_47e_a_planted_fault_in_a_qa_script_reads_red_on_the_green_run(tmp_path, mutant, plan, keys, want):
    """@claim C-STAGE-47 B_f and B_o (47e, W47, W-live): on S47 a signoff yes under another owner, a passed or a failed ship
    row, or a failed codebase row for slug acme, written by a qa script during the workflow's all-green run, moves
    PILLS (cmp exit 1), Delta(ship) or Delta(codebase); the row reads red and names the moved field. The pass-through control reads green first."""
    run_fault(tmp_path, C47, "47e1", plan, keys, want)


@pytest.mark.parametrize(FIELDS, cases("47e2"))
def test_47e_a_planted_fault_in_a_qa_script_reads_red_on_the_failing_run(tmp_path, mutant, plan, keys, want):
    """@claim C-STAGE-47 B_f (47e, WF47, W-live): on a second S47 a failing staging that writes a failed ship row, a failed codebase
    row or a signoff no, during the workflow's one-expectation-fails run, moves PILLS; the row reads red. The pass-through
    control reads green first."""
    run_fault(tmp_path, C47, "47e2", plan, keys, want)


def test_47e_a_workflow_with_no_qa_phase_reads_red_on_the_failing_run(tmp_path):
    """@claim C-STAGE-47 B_f (47e, WF47, W-live): the workflow as the base commit holds it never stops at staging on a
    failed expectation (stopped_at stays null), so WF47 reads red. The control reads green first."""
    run_tree_fault(tmp_path, C47, "47e2", ("stopped_at",))


# ---- 46e on the REAL qa scripts: the word planted in code (the B_o fault) reads red -----------------------------
APPEND_46E = (
    ("string", '_X = "signoff"\n'),
    ("folded-literal", '_Y = "sign" "off"\n'),
    ("attribute-call", "def _z(ledger):\n    ledger.signoff(1)\n"),
    ("sql-text", '_Q = "INSERT INTO signoff (a) VALUES (1)"\n'),
    ("subprocess-list", 'import subprocess as _sp\n\n\ndef _b(repo):\n    _sp.run(["python3", "ledger.py", "--repo", '
                        'repo, "signoff"])\n'),
)
_CONTROL_46E = []


def control_46e(tmp_path):
    """The two real qa scripts, untouched or with a comment that names the word, read green on row 46e."""
    if _CONTROL_46E:
        return
    K.need(QCS)
    K.need(QOS)
    assert verdict(tmp_path, C46, "46e", copy_tree(os.path.join(str(tmp_path), "ctl")), "ctl") == [], (
        "the real qa scripts hold the word signoff (or read red for another reason)")
    note = copy_tree(os.path.join(str(tmp_path), "note"))
    for script in (QCS, QOS):
        put(note, script, "\n# signoff stays out of code\n_NOTE = 1\n", "a")
    assert verdict(tmp_path, C46, "46e", note, "note") == [], "a comment that names the word reads red"
    _CONTROL_46E.append(1)


@pytest.mark.parametrize("script", [QCS, QOS], ids=["qa_check", "qa_owner"])
@pytest.mark.parametrize("name,code", APPEND_46E, ids=[n for n, _c in APPEND_46E])
def test_46e_a_signoff_word_appended_to_a_real_qa_script_reads_red(tmp_path, script, name, code):
    """@claim C-STAGE-46 B_f and B_o (46e): a string, folded literal, attribute call, SQL text or subprocess list
    that holds the word, appended to the real qa_check.py or qa_owner.py, reads red; the untouched real scripts and
    a comment that names the word read green first."""
    control_46e(tmp_path)
    bad = copy_tree(os.path.join(str(tmp_path), "bad"))
    put(bad, script, "\n" + code, "a")
    got = verdict(tmp_path, C46, "46e", bad, "bad")
    assert any("field findings" in x and "signoff" in x for x in got), got


# ---- the wrapper itself and the fault triggers: these read GREEN today and fail when a trigger or the wrapper is wrong
def _stand_in_tree(tmp_path, script_text, body):
    """A scripts copy whose qa_check.py is the stand-in `script_text`, wrapped with fault `body`; plus a repo."""
    tree = copy_tree(os.path.join(str(tmp_path), "t"))
    put(tree, QCS, script_text)
    wrap(tree, QCS, body)
    repo, home, _sha = scratch_repo(os.path.join(str(tmp_path), "r"), {"src.txt": b"x\n"})
    return tree, repo, home


def test_the_wrapper_runs_the_real_script_keeps_its_exit_and_then_runs_the_fault(tmp_path):
    """@claim C-STAGE-46 @claim C-STAGE-47 the wrapper (a) runs the real script as __main__ with its own argv, (b)
    keeps its exit code, (c) runs the fault after it, with the argv, the repo and the exit code in scope, and (d)
    prints an exit message as the real script would. A wrapper that skips the fault, runs it before the real
    script or changes the exit code reads red here."""
    real = ("import sys\nprint('ran', __name__, sys.argv[1:])\nopen(sys.argv[2] + '/order.txt', 'a').write('real\\n')\n"
            "sys.exit(3)\n")
    body = when('"--build" in a', "open(repo + '/order.txt', 'a').write('fault rc=%d\\n' % rc)")
    tree, repo, home = _stand_in_tree(tmp_path, real, body)
    argv = [sys.executable, "-I", os.path.join(tree, QCS), "--repo", repo, "--build"]
    r = K.run_cmd(argv, repo, _genv(home))
    assert r.rc == 3 and "ran __main__ ['--repo'" in r.out, r
    with open(os.path.join(repo, "order.txt")) as f:
        assert f.read() == "real\nfault rc=3\n"
    r2 = K.run_cmd(argv[:-1], repo, _genv(home))  # no --build: the fault stays quiet
    assert r2.rc == 3
    with open(os.path.join(repo, "order.txt")) as f:
        assert f.read() == "real\nfault rc=3\nreal\n"
    msg = _stand_in_tree(os.path.join(str(tmp_path), "m"), "import sys\nsys.exit('refused: no way')\n", "pass")
    r3 = K.run_cmd([sys.executable, "-I", os.path.join(msg[0], QCS), "--repo", msg[1]], msg[1], _genv(msg[2]))
    assert r3.rc == 1 and "refused: no way" in r3.err, r3


def test_the_wrapper_fault_can_write_to_the_ledger_after_the_real_script(tmp_path):
    """@claim C-STAGE-46 @claim C-STAGE-47 a fault that calls the real ledger.py from the wrapper lands one more
    jsonl line after the stand-in script's own work, and the lines before it stay byte for byte."""
    body = when(ON_BUILD, LINK_02)
    tree, repo, home = _stand_in_tree(tmp_path, "import sys\nsys.exit(0)\n", body)
    init = K.run_cmd([sys.executable, "-I", os.path.join(tree, LGS), "--repo", repo, "init"], repo, _genv(home))
    assert init.rc == 0, init
    path = os.path.join(repo, ".truth", "ledger.jsonl")
    before = open(path, "rb").read() if os.path.isfile(path) else b""
    r = K.run_cmd([sys.executable, "-I", os.path.join(tree, QCS), "--repo", repo, "--build"], repo, _genv(home))
    assert r.rc == 0, r
    after = open(path, "rb").read()
    assert after.startswith(before) and len(recs_of(after[len(before):])) == 1
    assert recs_of(after[len(before):])[0]["op"] == "link"


TRIGGERS = (
    # (condition, argv, exit code, lines in MT, does it fire)
    (ON_RECORD, ("--slug", "acme", "record", "--id", "QA-ACME-01", "--answer", "pass"), 0, 1, True),
    (ON_RECORD, ("--slug", "acme", "prepare"), 0, 0, False),
    (ON_RECORD, ("--slug", "acme", "record", "--id", "QA-ACME-01"), 1, 1, False),
    (ON_LAST_PICK, ("record", "--id", "QA-ACME-03"), 0, 3, True),
    (ON_LAST_PICK, ("record", "--id", "QA-ACME-02"), 0, 2, False),
    (ON_LAST_PICK, ("record", "--id", "QA-ACME-03"), 2, 3, False),
    (ON_PICKS_DONE, ("record", "--id", "QA-ACME-03"), 0, 3, True),
    (ON_PICKS_DONE, ("record", "--id", "QA-ACME-02"), 0, 2, False),
    (ON_PICKS_DONE, ("prepare",), 0, 3, False),
    (ON_FAIL_PICK, ("record", "--id", "QA-ACME-02", "--answer", "fail"), 0, 2, True),
    (ON_FAIL_PICK, ("record", "--id", "QA-ACME-02", "--answer", "pass"), 0, 2, False),
    (ON_BUILD, ("--slug", "acme", "--build", "--commit", "abcdef1"), 0, 0, True),
    (ON_BUILD, ("--slug", "acme", "record", "--build-id", "abcdef1234567890"), 0, 1, False),
    (ON_BUILD, ("--slug", "acme", "--ring", "1"), 0, 0, False),
    (ON_BUILD, ("--slug", "acme", "--build"), 2, 0, False),
    (ON_RING1_FAIL, ("--slug", "acme", "--ring", "1"), 1, 0, True),
    (ON_RING1_FAIL, ("--slug", "acme", "--ring", "1"), 0, 0, False),
    (ON_RING1_FAIL, ("--slug", "acme", "--ring", "2"), 1, 0, False),
    (ON_RING2, ("--slug", "acme", "--ring", "2"), 0, 3, True),
    (ON_RING2, ("--slug", "acme", "--ring", "2"), 1, 3, False),
    (ON_RING2, ("--slug", "acme", "--ring", "1"), 0, 0, False),
    (ON_RING2_FAIL, ("--slug", "acme", "--ring", "2"), 1, 3, True),
    (ON_RING2_FAIL, ("--slug", "acme", "--ring", "2"), 0, 3, False),
    (ON_RING2_FAIL, ("--slug", "acme", "--ring", "1"), 1, 0, False),
    (ON_ANY_RECORD, ("--slug", "acme", "record", "--id", "QA-ACME-01"), 2, 0, True),
    (ON_ANY_RECORD, ("--slug", "acme", "prepare"), 0, 0, False),
    (ON_REFUSAL, ("--slug", "acme", "record", "--id", "QA-ACME-01"), 2, 0, True),
    (ON_REFUSAL, ("--slug", "acme", "record", "--id", "QA-ACME-01"), 0, 1, False),
    (ON_REFUSAL, ("--slug", "acme", "prepare"), 2, 0, False),
    # 46h: each path fires on its own exit code and ring, on no other; the all-paths trigger fires on the five
    (ON_LINT_RED, ("--slug", "acme", "--lint"), 1, 0, True),
    (ON_LINT_RED, ("--slug", "acme", "--lint"), 0, 0, False),
    (ON_LINT_RED, ("--slug", "acme", "--ring", "1"), 1, 0, False),
    (ON_RING1_RED, ("--slug", "acme", "--ring", "1"), 1, 0, True),
    (ON_RING1_RED, ("--slug", "acme", "--ring", "1"), 2, 0, False),
    (ON_RING1_RED, ("--slug", "acme", "--ring", "2"), 1, 3, False),
    (ON_RING1_REFUSED, ("--slug", "acme", "--ring", "1"), 2, 0, True),
    (ON_RING1_REFUSED, ("--slug", "acme", "--ring", "1"), 1, 0, False),
    (ON_RING1_REFUSED, ("--slug", "acme", "--ring", "2"), 2, 0, False),
    (ON_RING2_RED, ("--slug", "acme", "--ring", "2"), 1, 3, True),
    (ON_RING2_RED, ("--slug", "acme", "--ring", "2"), 2, 0, False),
    (ON_RING2_RED, ("--slug", "acme", "--ring", "1"), 1, 0, False),
    (ON_RING2_REFUSED, ("--slug", "acme", "--ring", "2"), 2, 0, True),
    (ON_RING2_REFUSED, ("--slug", "acme", "--ring", "2"), 1, 3, False),
    (ON_RING2_REFUSED, ("--slug", "acme", "--ring", "1"), 2, 0, False),
    (ON_QC_NOT_GREEN, ("--slug", "acme", "--lint"), 1, 0, True),
    (ON_QC_NOT_GREEN, ("--slug", "acme", "--ring", "1"), 2, 0, True),
    (ON_QC_NOT_GREEN, ("--slug", "acme", "--ring", "2"), 1, 3, True),
    (ON_QC_NOT_GREEN, ("--slug", "acme", "--ring", "2"), 0, 3, False),
    (ON_QC_NOT_GREEN, ("--slug", "acme", "--build"), 2, 0, False),
)
for _lab in REC46_LABELS:
    TRIGGERS += ((on_session(_lab), ("--slug", "acme", "record", "--session", sess46(_lab)), 2, 0, True),
                 (on_session(_lab), ("--slug", "acme", "record", "--session", "s1"), 2, 0, False),
                 (on_session(_lab), ("--slug", "acme", "prepare", "--session", sess46(_lab)), 0, 0, False))


def test_every_fault_trigger_fires_on_its_step_and_on_no_other(tmp_path):
    """@claim C-STAGE-46 @claim C-STAGE-47 each trigger condition of the wrapper mutants fires on the argv and exit
    code of the step it names and on no other step of the runs (a record, a prepare, a pick that fails, B1, ring 1,
    ring 2, `--build-id` against `--build`). A trigger that never fires would turn a case into a fault-free run."""
    repo = os.path.join(str(tmp_path), "repo")
    ns = {"__file__": os.path.join(str(tmp_path), QCS), "__name__": "wrapper-helpers"}
    exec(render(QCS).split("with open(_wr_real")[0], ns)  # the template's helpers, without its run
    wrong = []
    for cond, argv, rc, picks, fires in TRIGGERS:
        mt = os.path.join(repo, ".truth", "qa", "acme", "mike-test.jsonl")
        os.makedirs(os.path.dirname(mt), exist_ok=True)
        with open(mt, "w") as f:
            f.write('{"n": 1}\n' * picks)
        got = bool(eval(cond, dict(ns), {"a": list(argv), "rc": rc, "repo": repo}))
        if got is not fires:
            wrong.append((cond, argv, rc, picks, got))
    assert not wrong, wrong
    assert len({c for c, *_ in TRIGGERS}) == 8 + 2 + 6 + len(REC46_LABELS) and {t[4] for t in TRIGGERS} == {True, False}


def test_every_planted_fault_body_compiles_inside_the_wrapper(tmp_path):
    """@claim C-STAGE-46 @claim C-STAGE-47 each fault body of the tables compiles inside the template and holds the
    word it plants (a body that only reads would be a fault-free run)."""
    for row, rows in sorted(FAULTS.items()):
        assert rows, row
        for mutant, plan, keys, _want in rows:
            assert keys and plan and set(plan) <= {QCS, QOS}, (row, mutant)
            for script, body in plan.items():
                compile(render(script, body), "%s-%s" % (row, mutant), "exec")
                assert body.startswith("if ") and "_wr_" in body, (row, mutant)


# ---------------------------------------------------------------------------------------------------------
# Lane guards: every row of the doc has a stored row and a test (or a named open note), every doc mutant has a live
# case, and every test names its claim.
# ---------------------------------------------------------------------------------------------------------
NOT_COVERED = {C46: set(), C47: set()}  # every row of the two claims has a stored row and a test
STATIC_MUTANTS = {
    C46: {"ledger-one-byte": "test_46a_one_byte_added_to_a_signed_tool_reads_red",
          "gate_phase-one-byte": "test_46a_one_byte_added_to_a_signed_tool_reads_red",
          "pipeline_config-one-byte": "test_46a_one_byte_added_to_a_signed_tool_reads_red",
          "spec_check-one-byte": "test_46a_one_byte_added_to_a_signed_tool_reads_red",
          "dashboard-planted-where-base-has-none": "test_46a_a_dashboard_where_the_base_has_none_reads_red",
          "dashboard-one-byte-edit": "test_46a_an_edit_of_a_dashboard_the_base_holds_reads_red",
          "dashboard-deleted": "test_46a_a_dashboard_the_base_holds_is_a_present_tool_in_the_real_tree",
          "dashboard-copy-names-owner_list": "test_46f_a_dashboard_naming_a_qa_token_reads_red"},
    C47: {},
}


def doc_rows(claim):
    """The row letters of the doc's Check list for `claim` (the bullets that start `- <number><letter>`)."""
    with open(K.CLAIMS_DOC, encoding="utf-8") as fp:
        doc = fp.read()
    m = re.search(r"(?ms)^#### %s .*?(?=^#### C-STAGE-|^## |\Z)" % re.escape(claim), doc)
    assert m, "the doc holds no section for %s" % claim
    num = claim.rsplit("-", 1)[1]
    return sorted(set(re.findall(r"(?m)^- (%s[a-z])\b" % num, m.group(0))))


def test_every_check_row_of_claims_46_and_47_has_a_stored_row_and_a_test():
    """@claim C-STAGE-46 @claim C-STAGE-47 each row letter of the doc's Check list has a stored scenario row and a
    test whose name starts `test_<row>_`; the rows this lane leaves open are named in NOT_COVERED, none hidden."""
    names = [n for n in globals() if n.startswith("test_")]
    for claim in (C46, C47):
        want = doc_rows(claim)
        have = {r["name"][:3] for r in SCEN[claim]["rows"]}
        assert set(want) == have | NOT_COVERED[claim], (claim, want, sorted(have), NOT_COVERED[claim])
        assert not (have & NOT_COVERED[claim]), claim
        for row in sorted(have):
            assert any(n.startswith("test_%s_" % row) for n in names), "no test for row %s" % row


def test_every_doc_mutant_of_claims_46_and_47_has_a_live_case():
    """@claim C-STAGE-46 @claim C-STAGE-47 each B_f and B_o mutant the doc names for the two claims has a live case
    (a wrapper case, a planted tool edit or a planted dashboard) that plants it in a copy and reads the row red."""
    for claim in (C46, C47):
        live = {m for r in ROWS_OF[claim] for m, _p, _k, _w in FAULTS[r]}
        for m, fn in STATIC_MUTANTS[claim].items():
            assert callable(globals().get(fn)), "%s names the missing test %s" % (m, fn)
            live.add(m)
        missing = [m for m in SCEN[claim]["mutants"] if m not in live]
        assert not missing, "%s: doc mutants with no live case: %s" % (claim, missing)
        for r in ROWS_OF[claim]:
            for m, *_rest in FAULTS[r]:
                assert m in SCEN[claim]["mutants"] or m.endswith(" (mine)"), "%s: %s is no doc mutant" % (r, m)


def test_every_test_of_this_lane_names_its_claim():
    """@claim C-STAGE-46 @claim C-STAGE-47 every test function defined in this file cites C-STAGE-46 or C-STAGE-47
    in its docstring."""
    bad = [n for n, fn in sorted(globals().items())
           if n.startswith("test_") and callable(fn) and getattr(fn, "__module__", None) == __name__
           and not re.search(r"@claim C-STAGE-" + r"4[67]\b", fn.__doc__ or "")]
    assert not bad, bad


# ---------------------------------------------------------------------------------------------------------
# Offline checks of the stored rows (read GREEN today): each stored mutant reads red, the stored fixtures equal the
# scenarios, a verdict that accepts everything reads red, a patch that hits nothing reads as an error.
# ---------------------------------------------------------------------------------------------------------
(test_verdict_says_no_on_every_stored_mutant, test_every_doc_mutant_has_a_stored_sample,
 test_a_verdict_that_accepts_everything_reads_red, test_a_patch_that_hits_nothing_reads_as_an_error,
 test_stored_fixture_equals_the_scenario, test_no_machine_path_in_a_fixture,
 test_every_sample_patch_reads_red) = P.offline_tests(SCEN, LANE)

SAMPLE_PATCHES = P.sample_patches(SCEN)


if __name__ == "__main__":
    P.lane_main(LANE, SCEN)
