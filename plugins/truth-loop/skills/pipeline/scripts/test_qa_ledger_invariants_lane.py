"""Invariants lane of the staging and owner-test claims: C-STAGE-46 and C-STAGE-47
(docs/specs/staging-qa-claims.md, section 1.10 and 1.11).

@claim C-STAGE-46 The five signed tools stay unedited, and no qa run adds a table, a store or a record of another kind.
@claim C-STAGE-47 Pills stay byte for byte after a full qa run, passing or failing.

What the checks read (claims doc 0.5, evidence floor E3 + E1 + E4):
- 46a is static: for each of ledger.py, gate_phase.py, pipeline_config.py, spec_check.py and dashboard.py the
  git diff against BASE_REF (env QA_BUILD_BASE, else 5e53a53) is empty, the file on disk equals `git show BASE_REF:<path>`,
  a path absent at BASE_REF stays absent, and the four base digests equal the table of the doc's section 0.1.
- 46b to 46d run the real scripts on scratch repos and read the ledger the test's own way (the jsonl bytes with the
  stdlib `json`, `ledger.db` with `sqlite3`); they never ask LG, QC or QO for a count.
- 46e parses qa_check.py and qa_owner.py with `ast` and looks for the word `signoff` in identifiers, attribute names
  and string constants (never comments or docstrings); its control sources show the scan can fire and can stay quiet.
- 46f reads dashboard.py (when it exists) for the doc's regex.
- 47 compares the bytes of `LG pills` (a fresh process, saved before the first qa call, compared with `cmp`) after
  each run the doc names; 47f holds on LG alone.

Red today (checks 46b-46e and 47a-47e: qa_check.py and qa_owner.py do not exist, so every live run stops at the
missing script) and green today (46a, 46f, 47f, the planted-fault controls and the offline fixture tests) are listed
in the lane report; "every check that cannot run FAILS, never skips": a missing tool (git, cmp, node) raises.

Run:   python3 -m pytest skills/pipeline/scripts/test_qa_ledger_invariants_lane.py
Regen: python3 skills/pipeline/scripts/test_qa_ledger_invariants_lane.py --regen
"""
import ast
import hashlib
import json
import os
import re
import shutil
import sqlite3
import sys
import urllib.parse

import pytest

import qa_kit as K
import qa_proof as P

LANE = "invariants"
QCS = "qa_check.py"
QOS = "qa_owner.py"
LGS = "ledger.py"

# ---------------------------------------------------------------------------------------------------------
# Doc literals (section 0.1 and claim 46): the default base ref, the five tools, the four base digests.
# ---------------------------------------------------------------------------------------------------------
DEFAULT_BASE = "5e53a53"
TOOLS = ("ledger.py", "gate_phase.py", "pipeline_config.py", "spec_check.py", "dashboard.py")
BASE_DIGESTS = {
    "gate_phase.py": "a1f2f8f885492925ac56391cbb3a5fdd27287c29ebcebae610bda6a956360f42",
    "pipeline_config.py": "ed84a37e45616b5fdc9557c41e85f29cc6cbf42ac86ef211cf533e1b0c3791b6",
    "ledger.py": "99569646161704bbbafed61fea01ecea373dd11560e937ed6cdb0a2afb418c70",
    "spec_check.py": "4b82c10a02747db79b25c4b7500b5e138a11533db7afc0623ca8618d4c4fb25c",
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
    """The four base digests of the doc's table against `git show <ref>:./<name>`. The doc pins them at the DEFAULT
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
    found, facts = static_findings(base_ref(), K.HERE, w.tree or K.SCRIPTS, w.home)
    dig = digest_findings(DEFAULT_BASE, K.HERE, w.home)
    return {"findings": found + dig,
            "accounted": sorted(facts["present"] + facts["absent"]) == sorted(TOOLS),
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
    p = os.path.join(w.tree or K.SCRIPTS, "dashboard.py")
    n = dashboard_name_lines(open(p, "rb").read()) if os.path.isfile(p) else 0
    return {"matches": n}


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
    """S47: one passed ship row, the link that lets pills find the element, one signoff yes."""
    lg_do(w, SHIP + ("--status", "pass"))
    lg_do(w, LINK47)
    lg_do(w, SIGN47)


def s47f(w):
    """S47': the same link and a failed ship row, no signoff (a failed gate row exits 1)."""
    lg_do(w, LINK47)
    lg_do(w, SHIP + ("--status", "fail"), rcs=(0, 1))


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
                       ("mike_test", "mike-test"), ("ship", "ship")):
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


def act_qa47(w, kind):
    """47a to 47d: PILLS saved before the first qa call, one full qa run, PILLS read again by a fresh process."""
    need_both(w)
    flow = KIND_FLOW[kind]
    path0, p0 = pills_of(w, "before.json")
    raw0 = jsonl_bytes(w)
    steps = run_flow(w, flow)
    raw1 = jsonl_bytes(w)
    added = recs_of(raw1[len(raw0):]) if raw1.startswith(raw0) else []
    path1, p1 = pills_of(w, "after.json")
    f = dict(pill_facts(p0, "before"))
    f.update(pill_facts(p1, "after"))
    f.update(gate_deltas(added))
    f.update({"steps_ok": steps_ok(flow, steps), "gs_rc": dict(steps).get("GS"), "gm_rc": dict(steps).get("GM"),
              "cmp_rc": cmp_rc(w, path0, path1)})
    return _res({"fields": f})


def act_ctrl47(w, which):
    """47f: LG alone. The test itself flips one flag; `cmp` must notice it and the pill must show it."""
    path0, p0 = pills_of(w, "before.json")
    if which == "signoff-no":
        lg_do(w, SIGN_NO)
    else:
        lg_do(w, SHIP + ("--status", "fail"), rcs=(0, 1))
    path1, p1 = pills_of(w, "after.json")
    f = dict(pill_facts(p0, "before"))
    f.update(pill_facts(p1, "after"))
    f["cmp_rc"] = cmp_rc(w, path0, path1)
    return _res({"fields": f})


XSTEPS = {"s46": s46, "s47": s47, "s47f": s47f}
XACTS = {"static46a": act_static46a, "static46f": act_static46f, "scan46e": act_scan46e, "run46": act_run46,
         "stores46": act_stores46, "qa47": act_qa47, "ctrl47": act_ctrl47}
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
    word = ["Constant 'signoff'"]

    def cnt(kind, n=2):
        c = dict(eb["counts"])
        c[kind] = n
        return c

    def extra(op):  # one more appended line of kind `op`
        return dict(line_delta=4, appended_ops=sorted(["gate", op]))

    byte = lambda t: F(ea, findings=["%s: disk bytes differ from %s" % (t, DEFAULT_BASE)])
    rows = [
        P.RF("46a", ["static46a"], {"fields": ea}, mut=[
            ("ledger-one-byte", byte("ledger.py")), ("gate_phase-one-byte", byte("gate_phase.py")),
            ("pipeline_config-one-byte", byte("pipeline_config.py")), ("spec_check-one-byte", byte("spec_check.py")),
            ("dashboard-planted-where-base-has-none",
             F(ea, findings=["dashboard.py: absent at %s but present on disk" % DEFAULT_BASE])),
            ("dashboard-one-byte-edit", F(ea, findings=["dashboard.py: disk bytes differ from %s" % DEFAULT_BASE])),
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
        P.RF("46e", ["scan46e"], {"fields": ee}, mut=[
            ("qo-record-ends-with-signoff", F(ee, findings=word)),
            ("bo-qo-record-calls-ledger-signoff-after-last-pick", F(ee, findings=word)),
            ("scan-fires-on-a-docstring (mine)", F(ee, controls=dict(CTRL_WANT, docstring_only=1))),
            ("scan-cannot-fire (mine)", F(ee, controls={k: 0 for k in CTRL_WANT})),
            ("scan-accepts-an-empty-file (mine)", F(ee, structure_ok=False))]),
        P.RF("46f", ["static46f"], {"fields": {"matches": 0}}, mut=[
            ("dashboard-copy-names-owner_list", F({"matches": 0}, matches=1))]),
    ]
    return P.scen("C-STAGE-46", LANE, [
        "ledger-one-byte", "gate_phase-one-byte", "pipeline_config-one-byte", "spec_check-one-byte",
        "dashboard-planted-where-base-has-none", "dashboard-one-byte-edit", "qo-record-ends-with-signoff",
        "qo-writes-link-row", "qo-writes-item-row", "qo-writes-artifact-row", "qc-build-writes-artifact-row-for-bj",
        "qo-appends-signoff-line-to-jsonl", "qo-inserts-signoff-table-row-no-jsonl", "qc-creates-table-qa_pick",
        "qo-writes-picks-db", "qo-writes-qa-jsonl", "dashboard-copy-names-owner_list",
        "bo-qo-record-calls-ledger-signoff-after-last-pick"], rows)


SCEN["C-STAGE-46"] = _c46()


def pillset(tag, verified, validated, owner="owner", n=1):
    """The facts of one pill as `pill_facts` names them; `owner` None leaves the owner unpinned."""
    d = {tag + "_pills": n, tag + "_element": "E-ACME-01", tag + "_slug": "acme", tag + "_verified": verified,
         tag + "_validated": validated}
    if owner is not None:
        d[tag + "_owner"] = owner
    return d


def good47(verified, validated, owner="owner", **extra):
    """A run that leaves PILLS alone: the same pill before and after, `cmp` exit 0, no ship row written."""
    d = {"steps_ok": True, "cmp_rc": 0, "d_ship": 0}
    d.update(pillset("before", verified, validated, owner))
    d.update(pillset("after", verified, validated, owner))
    d.update(extra)
    return {"fields": d}


def _c47():
    p47 = dict(d_qa_checks=1, d_staging=1, d_mike_test=1, qa_checks_status="pass", staging_status="pass",
               mike_test_status="pass")
    ga = good47(True, True, "owner", **p47)["fields"]
    gb = good47(False, False, None, **p47)["fields"]
    gc = good47(True, True, "owner", gs_rc=1, d_staging=1, staging_status="fail")["fields"]
    gd = good47(True, True, "owner", gm_rc=1, d_mike_test=1, mike_test_status="fail")["fields"]
    two = dict(after_pills=2, after_element=None, after_slug=None, after_verified=None, after_validated=None,
               after_owner=None, cmp_rc=1)
    f1 = {"before_pills": 1, "before_element": "E-ACME-01", "before_slug": "acme", "before_verified": True,
          "before_validated": True, "before_owner": "owner", "after_pills": 1, "after_element": "E-ACME-01",
          "after_slug": "acme", "after_verified": True, "after_validated": False, "after_owner": "owner",
          "cmp_rc": 1}
    f2 = dict(f1, after_verified=False, after_validated=True)
    rows = [
        P.RF("47a", ["qa47", "p47"], {"fields": ga}, setup=[["s47"]], mut=[
            ("qo-record-writes-signoff-yes-other-owner", F(ga, after_owner="qa", cmp_rc=1)),
            ("qo-writes-signoff-no", F(ga, after_validated=False, cmp_rc=1)),
            ("qa-phase-writes-failed-ship-row", F(ga, after_verified=False, cmp_rc=1, d_ship=1)),
            ("qa-writes-link-from-new-element", F(ga, **two)),
            ("bo-qo-record-calls-ledger-signoff-yes-after-last-pick", F(ga, after_owner="qa", cmp_rc=1)),
            ("qa-run-writes-passed-ship-row-too (mine)", F(ga, d_ship=1)),
            ("qa-run-reorders-the-pills-bytes (mine)", F(ga, cmp_rc=1))]),
        P.RF("47b", ["qa47", "p47"], {"fields": gb}, setup=[["s47f"]], mut=[
            ("qo-record-writes-signoff-yes-other-owner", F(gb, after_validated=True, after_owner="qa", cmp_rc=1)),
            ("qa-writes-passed-ship-row", F(gb, after_verified=True, cmp_rc=1, d_ship=1)),
            ("ring-pass-lends-verified-to-the-element (mine)", F(gb, after_verified=True, cmp_rc=1))]),
        P.RF("47c", ["qa47", "f47"], {"fields": gc}, setup=[["s47"]], mut=[
            ("staging-fail-writes-failed-ship-row (mine)", F(gc, after_verified=False, cmp_rc=1, d_ship=1)),
            ("staging-fail-writes-signoff-no (mine)", F(gc, after_validated=False, cmp_rc=1))]),
        P.RF("47d", ["qa47", "o47"], {"fields": gd}, setup=[["s47"]], mut=[
            ("qo-writes-signoff-only-on-red-mike-test", F(gd, after_validated=False, cmp_rc=1)),
            ("red-mike-test-writes-failed-ship-row (mine)", F(gd, after_verified=False, cmp_rc=1, d_ship=1))]),
        P.RF("47f1", ["ctrl47", "signoff-no"], {"fields": f1}, setup=[["s47"]], mut=[
            ("cmp-never-differs (mine)", F(f1, cmp_rc=0)),
            ("pills-ignore-a-signoff-no (mine)", F(f1, after_validated=True))]),
        P.RF("47f2", ["ctrl47", "ship-fail"], {"fields": f2}, setup=[["s47"]], mut=[
            ("cmp-never-differs (mine)", F(f2, cmp_rc=0)),
            ("pills-ignore-a-failed-ship-row (mine)", F(f2, after_verified=True))]),
    ]
    return P.scen("C-STAGE-47", LANE, [
        "qo-record-writes-signoff-yes-other-owner", "qo-writes-signoff-no", "qa-writes-passed-ship-row",
        "qa-phase-writes-failed-ship-row", "qa-writes-link-from-new-element",
        "qo-writes-signoff-only-on-red-mike-test", "bo-qo-record-calls-ledger-signoff-yes-after-last-pick"], rows)


SCEN["C-STAGE-47"] = _c47()
