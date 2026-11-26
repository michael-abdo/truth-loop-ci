"""Lane chips of the staging QA tests: C-STAGE-48 of docs/specs/staging-qa-claims.md (R-STAGE-31 / E-STAGE-11).

  C-STAGE-48  the staging and mike-test chips show state only, and the qa-checks stages list under other rows

The live tests run the real chain: `qa_check.py`, `qa_owner.py`, `gate_phase.py`, the W-live run of
`pipeline.workflow.js`, then `dashboard.py` on a copy of the starter page (DASHRUN of the doc). `dashboard.py` and the starter
page exist at base; the qa scripts do not, so every live row reads RED today on a missing qa script (`K.need`), never a skip. A
missing `dashboard.py` or starter page reads RED the same way with `no_dashboard:`. The starter page holds no chip span in its
bytes: its inline script builds each span from the data block. So "rendered" means the page copy's script run under the DOM double
of `test_build_dashboard_page.py` (its `run_node`, one load; node absent reads red); the chip spans are read inside `#slug-table`
and the `#other-rows` text is read the same way.

The offline tests read the stored known-bad fixtures (fixtures/known-bad/C-STAGE-48.chips.json): the verdict says NO on every
modelled mutant, every mutant the doc names has a stored sample, a verdict that accepts everything reads red, a patch that hits
nothing reads as an error, the stored file equals the scenario. The self-tests prove the lane's own tools: the data-block
reader, the page reader on the real starter, the W-live answer router, and a MODEL dashboard (a test double built inside the temp
folder at run time) that the same live path says YES to and, with each planted fault, says NO to. The real `dashboard.py` and the
real starter run on the same worlds as a control that reads YES today.

Run:   nice -n 19 python3 -m pytest -q test_qa_dashboard_chips_lane.py -p no:cacheprovider --basetemp=<dir>
Regen: python3 test_qa_dashboard_chips_lane.py --regen
"""
import copy
import inspect
import json
import os
import re
import shutil
import sys
from pathlib import Path

import pytest

import qa_kit as K
import qa_proof as P
import test_build_dashboard_page as DP  # the page test's DOM double route: run_node, parse_events, find_id (claim 48, Scope)
from test_truth_gate_workflow import Stub, scenario  # noqa: E402  explicit names only, never a test function

LANE = "chips"
CLAIM = "C-STAGE-48"
BEGIN = b"<!-- build-dashboard:data:begin -->"
END = b"<!-- build-dashboard:data:end -->"
STATE_OF = {"green": "passed", "amber": "stale", "red": "failed", "grey": "not run"}
PAGE_REL = "docs/design/build-dashboard.html"
CHIPS = ("staging", "mike-test")
OTHER = ("qa-checks", "qa-checks-inspection")
# the dashboard's phase table (R-DASH-03): sixteen phases, in this order
PHASES = ["design-signoff", "spec", "spec-inspection", "dashboard-match", "claim", "test", "review", "handoff", "build",
          "infra-proof", "codebase", "staging", "mike-test", "demo", "dashboard-lint", "trail"]
ABC = "abcdef1"
REDEPLOY_ID = "abcdef1999999999"
IDS3 = ["QA-ACME-01", "QA-ACME-02", "QA-ACME-03"]
RJ_PATH = ".truth/qa/acme/staging/results.json"
EJ_PATH = ".truth/qa/acme/staging/evidence.json"
BJ_PATH = ".truth/qa/acme/build.json"
CF_PATH = "docs/qa/acme-checks.toml"
MT_PATH = ".truth/qa/acme/mike-test.jsonl"
STAGING_DIR = ".truth/qa/acme/staging"


# ---------------------------------------------------------------------------------------------------------
# The target tools: dashboard.py and its starter page (both exist at base). A missing one reads RED, never a skip.
# ---------------------------------------------------------------------------------------------------------
def _tree_root(tree=None):
    """The plugin root of the scripts tree under test (the scripts folder is <root>/skills/pipeline/scripts)."""
    return os.path.dirname(os.path.dirname(os.path.dirname(tree or K.SCRIPTS)))


def _starter(tree=None):
    return os.path.join(_tree_root(tree), "skills", "pipeline", "templates", "build-dashboard.html")


def need_dashboard(tree=None):
    assert os.path.isfile(K.script_path("dashboard.py", tree)), \
        "no_dashboard: script missing: dashboard.py"
    assert os.path.isfile(_starter(tree)), \
        "no_dashboard: starter page missing: skills/pipeline/templates/build-dashboard.html"


def dashrun(w, tree=None):
    """DASHRUN (claim 48, Scope): a fresh copy of the starter page in REPO, then `dashboard.py` on it. Returns the page bytes.

    One step stands beyond the doc's DASHRUN text: the world's `.truth/ledger.db` goes first. R-DASH-03 says the dashboard
    never opens or writes that file (a clone has none), so a run reads the same with or without it; the step is stricter, never weaker.
    """
    need_dashboard(tree)
    db = w.p(".truth/ledger.db")
    if os.path.exists(db):
        os.remove(db)
    page = w.p(PAGE_REL)
    os.makedirs(os.path.dirname(page), exist_ok=True)
    shutil.copyfile(_starter(tree), page)
    r = K.run_cmd([sys.executable, "-I", K.script_path("dashboard.py", tree), "--repo", w.repo, "--page", PAGE_REL,
                   "--slug", "acme"], w.cwd, w.env(with_bin=True), timeout=60)
    assert r.rc == 0, "dashboard.py exited %s: %s" % (r.rc, (r.err or r.out)[-500:])
    try:
        ok = json.loads(r.out).get("ok") is True
    except (ValueError, AttributeError):
        ok = False
    assert ok, 'dashboard.py stdout lacks "ok": true: %r' % r.out[:300]
    with open(page, "rb") as f:
        return f.read()


# ---------------------------------------------------------------------------------------------------------
# Reading the page: the data block (lenient), and the DOM after the page script ran (the page test's node `vm` double).
# ---------------------------------------------------------------------------------------------------------
def parse_block(page):
    """The JSON object between the two data markers (each once, in order); the script inside is found by regex."""
    assert page.count(BEGIN) == 1 and page.count(END) == 1 and page.find(BEGIN) < page.find(END), \
        "the page lacks its data markers (each once, begin before end)"
    inner = page[page.find(BEGIN) + len(BEGIN):page.find(END)].decode("utf-8")
    m = re.search(r"<script[^>]*\bid=[\"']build-data[\"'][^>]*>(.*?)</script>", inner, re.S)
    assert m, "no script#build-data between the data markers"
    return json.loads(m.group(1))


def lane_tree(kids):
    """The page test's tree (nodes [fid, tag, [[name, value], ...], kids], kids holding strings) as this lane's nodes:
    an element is {t, a, c}, a text node is {x}."""
    out = []
    for k in kids:
        if isinstance(k, str):
            out.append({"x": k})
        else:
            out.append({"t": k[1], "a": {n: v for n, v in k[2]}, "c": lane_tree(k[3])})
    return out


def run_page(w, page):
    """Run the page's own inline script under the DOM double of `test_build_dashboard_page.py` (`run_node`, one load) and
    return the final tree in this lane's form. A node that is absent, a double that fails, or a script that throws FAILS here
    (red, never a skip), so a limit of the double never turns into a quiet pass."""
    res = DP.run_node(w.tmp, {"events": DP.parse_events(page), "mode": "w", "plan": ["load"], "seed": {}, "timeout": DP.NODE_MS})
    assert res.get("fatal") is None, "the DOM double could not run the page: %s" % res.get("fatal")
    step = res["steps"][0]
    assert not step["errors"], "the page script threw: %s" % "; ".join(str(e) for e in step["errors"])[:900]
    return {"t": "#document", "a": {}, "c": lane_tree(step["tree"])}


def walk(node):
    """Every element of a tree, in document order."""
    if "t" in node:
        yield node
        for c in node["c"]:
            yield from walk(c)


def text_of(node, skip=True):
    """The rendered text of a node: text nodes, with script and style left out."""
    if "x" in node:
        return node["x"]
    if skip and node["t"] in ("script", "style"):
        return ""
    return "".join(text_of(c, skip) for c in node["c"])


def collapse(s):
    return re.sub(r"\s+", " ", s).strip()


def by_id(tree, ident):
    """The first element with this id, or None (the route of `find_id` in the page test)."""
    return next((n for n in walk(tree) if n["a"].get("id") == ident), None)


def chip_spans(tree):
    """{phase: [[data-status, text], ...]} of the spans with class `chip` and a `data-chip-phase`, read inside #slug-table only.
    A page without #slug-table reads as no chip at all (the row then says so)."""
    scope = by_id(tree, "slug-table")
    out = {}
    for n in (walk(scope) if scope is not None else ()):
        a = n["a"]
        if n["t"] == "span" and "chip" in a.get("class", "").split() and "data-chip-phase" in a:
            out.setdefault(a["data-chip-phase"], []).append([a.get("data-status"), collapse(text_of(n))])
    return out


def chip_phases(tree):
    """Every value of data-chip-phase anywhere on the page."""
    return sorted({n["a"]["data-chip-phase"] for n in walk(tree) if "data-chip-phase" in n["a"]})


def other_text(tree):
    """The text content of the rendered #other-rows, or None when the page has none."""
    return text_by_id(tree, "other-rows")


def page_words(tree):
    """Which of the two stage names the rendered #other-rows names (an item of its `, `-joined list; `qa-checks` never matches
    inside `qa-checks-inspection`)."""
    items = [x.strip() for x in (other_text(tree) or "").split(",")]
    return {n: n in items for n in OTHER}


def text_by_id(tree, ident):
    """The collapsed text content of the element with this id, or None when the page has none."""
    n = by_id(tree, ident)
    return None if n is None else collapse(text_of(n))


def rendered_text(tree):
    """The rendered text of #slug-table and #other-rows (the two places 48b searches for a check id)."""
    return collapse(" ".join(text_by_id(tree, i) or "" for i in ("slug-table", "other-rows")))


def snap_of(w, page, slug="acme"):
    """One observation of a page: the data-block entries of both chips, the chip spans read inside #slug-table,
    other_rows, the text of the rendered #other-rows and the two words it names, the check-id scan (the page bytes, plus the
    rendered text of #slug-table and #other-rows), and every chip phase the page paints."""
    blk = parse_block(page)
    tree = run_page(w, page)
    row = next((s for s in blk.get("slugs", []) if s.get("slug") == slug), None)
    assert row is not None, "the data block holds no slug %r" % slug
    sp = chip_spans(tree)
    ob = {"block": {ph: (row.get("phases") or {}).get(ph) for ph in CHIPS},
          "spans": {ph: sp.get(ph, []) for ph in CHIPS},
          "other_rows": blk.get("other_rows"),
          "other_text": other_text(tree),
          "words": page_words(tree),
          "qa_id": b"QA-ACME-" in page or "QA-ACME-" in rendered_text(tree),
          "chip_phases": chip_phases(tree)}
    return ob


# ---------------------------------------------------------------------------------------------------------
# Recipes (claims 0.2 to 0.4 and claim 48's Scope). Every one runs the real scripts; fakes sit at the system boundary only.
# ---------------------------------------------------------------------------------------------------------
def guard(owner=False, dw=False):
    """Every live row first asserts that the target tools exist: a missing one reads RED at once, never a skip."""
    need_dashboard()
    K.need("gate_phase.py")
    K.need("qa_check.py")
    if owner:
        K.need("qa_owner.py")
    if dw:
        K.need("pipeline.workflow.js")
        assert shutil.which("node"), "node absent from PATH: red, never a skip"


def g1(base, mode="all-ran", checks=None, want_rc=None):
    """G1 = B1, the fake driver in `mode`, then GS. D12 = G1 with CF = CHECKS_12 (checks_12_text)."""
    w = K.make_world(base, checks=checks)
    r = K.build_green(w)
    assert r.rc == 0, "G1 premise: B1 exited %s: %s" % (r.rc, (r.err or r.out)[-300:])
    K.fake_driver(w, mode)
    g = w.GS()
    want = (0 if mode == "all-ran" else 1) if want_rc is None else want_rc
    assert g.rc == want, "G1 premise: GS exited %s, want %s: %s" % (g.rc, want, (g.err or g.out)[-300:])
    return w, g


def d12(base, mode="all-ran"):
    return g1(base, mode, checks=K.checks_12_text())[0]


def last_status(w, stage):
    rows = w.ledger_rows(stage)
    return rows[-1].get("status") if rows else None


def fp_world(base):
    """FP: G1, PREP, three picks (the second a fail with a note), then the fake driver all-ran again."""
    w, _g = g1(base)
    P.qo_prep(w)
    for cid, ans, note in (("QA-ACME-01", "pass", None), ("QA-ACME-02", "fail", "wrong status"),
                           ("QA-ACME-03", "pass", None)):
        r = P.qo_pick(w, cid, ans, note=note)
        assert r.rc == 0, "FP premise: PICK %s %s exited %s: %s" % (cid, ans, r.rc, (r.err or r.out)[-300:])
    K.fake_driver(w, "all-ran")
    return w


def append_byte(w, rel):
    with open(w.p(rel), "ab") as f:
        f.write(b"\n")


# ---- the workflow runs: DW = WL with the defaults (claims 0.4 and 1.9), answered by replay -----------------------
def pw_text():
    with open(K.script_path("pipeline.workflow.js"), "r", encoding="utf-8") as f:
        return f.read()


def copy_plug(w):
    """A full copy of the plugin's skills tree beside the case (claims 0.4: scripts_dir = @OUT@/plug/skills/pipeline/scripts);
    only the byte-code caches stay out, since they hold no source (the full copy takes 30 ms)."""
    dst = os.path.join(w.out, "plug", "skills")
    shutil.copytree(os.path.join(_tree_root(), "skills"), dst, ignore=shutil.ignore_patterns("__pycache__", "*.pyc"))
    return os.path.join(dst, "pipeline", "scripts")


def schema_props(schema):
    if isinstance(schema, dict) and isinstance(schema.get("properties"), dict):
        return schema["properties"]
    return {}


def last_block(prompt):
    return re.split(r"\n[ \t]*\n", prompt.rstrip())[-1].strip()


def qa_inspector(w, props, mode):
    """The qa inspector's fake, mode full: QR = `verdict: pass` then one `pair <id> ok` per check; the answer lies full coverage."""
    assert mode == "full", "this lane runs the qa inspector in mode full only, not %r" % mode
    w.write(w.QR, "verdict: pass\n" + "".join("pair %s ok\n" % i for i in IDS3))
    ans = {"verdict": "pass"}
    for k, spec in props.items():
        if k == "verdict":
            continue
        t = spec.get("type") if isinstance(spec, dict) else None
        if t == "array":
            ans[k] = list(IDS3)
        elif t in ("integer", "number"):
            ans[k] = len(IDS3)
        elif t == "boolean":
            ans[k] = True
        elif t == "string":
            ans[k] = "\n".join("pair %s ok" % i for i in IDS3)
    return ans


def live_answer(w, c, modes):
    """The W-live answer to one recorded agent call (claims 0.4, in the doc's order). Any other call reads red."""
    prompt = c.get("prompt") or ""
    props = schema_props(c.get("schema"))
    if "process_exit" in props:
        assert "truth_gate.py" not in prompt, "W-live: a truth relay call in a run without truth"
        cmd = last_block(prompt) or c.get("command") or ""
        r = K.run_cmd(["sh", "-c", cmd], w.repo, w.env(with_bin=True), timeout=60)
        try:
            obj = json.loads(r.out)
        except ValueError:
            obj = None
        ans = dict(obj) if isinstance(obj, dict) else {}
        ans["process_exit"] = r.rc
        if "stdout" in props:
            ans["stdout"] = r.out
        return ans
    if "-qa-checks-inspection.md" in prompt:
        return qa_inspector(w, props, modes["qa"])
    if "-spec-inspection.md" in prompt:
        w.write("docs/inspections/acme-spec-inspection.md", "verdict: pass\n\nno findings\n")
        return {"verdict": "pass"}
    if "results.json" in prompt:
        K.fake_driver(w, modes["drv"])
        return {}
    if "build-read.json" in prompt:
        K.write_br(w, modes["br"])
        return {}
    raise AssertionError("W-live: no fake answers call %s (label %r): any other call reads red" % (c.get("i"), c.get("label")))


def replay(st, w, text, row, modes, limit=90):
    """Run the W-stub, answer the first call that lacked a table answer by running it live once, run again, until no
    call lacks one (claims 0.4: each live command runs exactly once, in call order). A `workflow()` call reads red."""
    answers = {}
    for _ in range(limit):
        rec, _ctx = st.run(dict(row, answers=copy.deepcopy(answers)), text)
        new = [c for c in rec["calls"] if not c["literal"]]
        if not new:
            assert not rec["workflow_calls"], "W-live: %d workflow() call(s): any workflow() call reads red" % len(rec["workflow_calls"])
            return rec
        c = new[0]
        answers.setdefault(c["key"], []).append(live_answer(w, c, modes))
    raise AssertionError("the W-live replay did not settle in %d runs" % limit)


class DW:
    """One W-live case: REPO persists across calls (claims 1.9). `call()` runs the workflow once and returns its record."""

    def __init__(self, base, modes=None):
        self.modes = dict({"br": "ok", "qa": "full", "drv": "all-ran"}, **(modes or {}))
        self.w = K.make_world(base, driver="openclaw")
        plug = copy_plug(self.w)
        shipped = os.path.join(os.path.dirname(plug), "adapters")
        self.adapters = shipped if os.path.isdir(shipped) else self.w.adapters
        sd = Path(self.w.base) / "stub"
        sd.mkdir(exist_ok=True)
        self.st = Stub(sd)
        self.st.repo = self.w.repo
        self.text = pw_text()
        self.row = {"name": "wl", "no_truth": True,
                    "args_patch": {"design": [self.w.DS], "author_model": "sonnet", "inspector_model": "opus",
                                   "dashboard": False, "scripts_dir": plug, "qa": {"commit": ABC}}}

    def call(self, strict=True):
        rec = replay(self.st, self.w, self.text, self.row, self.modes)
        assert not (strict and rec["threw"]), "the workflow threw: %s" % rec.get("threw_name")
        return rec


def dw_call1(base, modes=None):
    """DW (claim 48, Scope): call 1. The rows `qa-checks`, `qa-checks-inspection` and `staging` come from the workflow's own
    gate calls and it waits at `mike-test`. The premise reads the ledger directly, never through the code under test."""
    d = DW(base, modes)
    rec = d.call()
    for stage in ("qa-checks", "qa-checks-inspection", "staging"):
        assert last_status(d.w, stage) == "pass", \
            "DW premise: no passed %s row after call 1 (%d rows; stopped_at %r)" % (
                stage, d.w.count(stage), (rec.get("returned") or {}).get("stopped_at") if isinstance(rec.get("returned"), dict) else None)
    assert d.w.count("mike-test") == 0, "DW premise: a mike-test row exists after call 1"
    return d


def dw_call2(d, picks, want="pass", strict=True):
    """PREP, the picks (list of (id, answer, note)), then call 2: one `mike-test` row lands, with status `want`."""
    P.qo_prep(d.w)
    for cid, ans, note in picks:
        r = P.qo_pick(d.w, cid, ans, note=note)
        assert r.rc == 0, "DW premise: PICK %s %s exited %s: %s" % (cid, ans, r.rc, (r.err or r.out)[-300:])
    n = d.w.count("mike-test")
    d.call(strict)
    assert d.w.count("mike-test") == n + 1, "DW premise: call 2 added %d mike-test rows, want 1" % (d.w.count("mike-test") - n)
    assert last_status(d.w, "mike-test") == want, "DW premise: the mike-test row reads %r, want %r" % (last_status(d.w, "mike-test"), want)
    return d


PICKS_PASS = [("QA-ACME-01", "pass", None), ("QA-ACME-02", "pass", None), ("QA-ACME-03", "pass", None)]
PICKS_FAIL = [("QA-ACME-01", "pass", None), ("QA-ACME-02", "fail", "wrong status"), ("QA-ACME-03", "pass", None)]


def rebuild(d, br_mode):
    """`QC --build --commit abcdef1` with the BR mode, on the adapters folder the workflow copy ships (the driver is `openclaw`)."""
    K.write_br(d.w, br_mode)
    return d.w.qc("--slug", "acme", "--build", "--commit", ABC, "--adapters", d.adapters)


# ---------------------------------------------------------------------------------------------------------
# The verdict (my own: the shared judge knows only the shared expectation keys). Oracle independence (R17): every expected
# value below is a literal of claim 48, never read from the code under test.
# ---------------------------------------------------------------------------------------------------------
FIELDS = ("color", "state", "reason", "text")
FORBIDDEN = ("blocked", "false_positive", "same-set", "=")


def text_problems(ph, text):
    if not isinstance(text, str) or text == "":
        return ["%s: the chip text is missing or empty" % ph]
    out = []
    if not (text in ("passed", "failed", "not run") or re.fullmatch(r"stale(: .+)?", text)):
        out.append("%s: text %r is no state word and not the stale form" % (ph, text))
    if re.search(r"\d", text):
        out.append("%s: text %r holds a digit" % (ph, text))
    for bad in FORBIDDEN:
        if bad in text:
            out.append("%s: text %r holds %r" % (ph, text, bad))
    return out


def judge_chips(exp, obs):
    """Problem strings for one observation against one expectation (empty = the claim holds). exp keys: chips {phase:
    {color, reason_has?, reason_only?}}, no_qa_id, other_has, other_lacks, words_has, words_lacks, other_text_is, no_chip_for, form_all, all_four."""
    out = []
    for ph, want in sorted((exp.get("chips") or {}).items()):
        e = (obs.get("block") or {}).get(ph)
        if not isinstance(e, dict) or any(k not in e for k in FIELDS):
            out.append("%s: the data-block entry is missing or lacks one of %s: %r" % (ph, FIELDS, e))
            continue
        c = want["color"]
        if e["color"] != c:
            out.append("%s: color %r, want %r" % (ph, e["color"], c))
        if e["state"] != STATE_OF[c]:
            out.append("%s: state %r, want %r" % (ph, e["state"], STATE_OF[c]))
        out += text_problems(ph, e["text"])
        t = e["text"] if isinstance(e["text"], str) else ""
        if c != "amber":
            if t != STATE_OF[c]:
                out.append("%s: text %r, want exactly %r" % (ph, t, STATE_OF[c]))
        else:
            if not t.startswith("stale"):
                out.append("%s: amber text %r does not start with 'stale'" % (ph, t))
            reason = e["reason"] if isinstance(e["reason"], str) else ""
            if "reason_has" in want and want["reason_has"] not in reason:
                out.append("%s: reason %r does not name %s" % (ph, e["reason"], want["reason_has"]))
            if "reason_only" in want:
                named = [t for t in re.findall(r"[^\s,;:()'\"]+", reason) if "/" in t or t.endswith((".json", ".jsonl", ".toml", ".md"))]
                mine = [t for t in named if t == want["reason_only"]]
                others = [t for t in named if t not in mine]
                if not mine:
                    out.append("%s: reason %r does not name %s" % (ph, e["reason"], want["reason_only"]))
                if others:
                    out.append("%s: reason %r names a path besides %s: %r" % (ph, e["reason"], want["reason_only"], others))
        spans = (obs.get("spans") or {}).get(ph) or []
        if not spans:
            out.append("%s: the page paints no chip span" % ph)
        for status, text in spans:
            if status != e["color"]:
                out.append("%s: span data-status %r, block color %r" % (ph, status, e["color"]))
            if text != e["text"]:
                out.append("%s: span text %r, block text %r" % (ph, text, e["text"]))
    if exp.get("no_qa_id") and obs.get("qa_id"):
        out.append("the page names a check (the string QA-ACME-)")
    rows = obs.get("other_rows")
    if (exp.get("other_has") or exp.get("other_lacks")) and not isinstance(rows, list):
        out.append("other_rows is not a list: %r" % (rows,))
    else:
        for n in exp.get("other_has", []):
            if n not in rows:
                out.append("other_rows lacks %r" % n)
        for n in exp.get("other_lacks", []):
            if n in rows:
                out.append("other_rows holds %r" % n)
    words = obs.get("words") or {}
    for n in exp.get("words_has", []):
        if not words.get(n):
            out.append("the rendered #other-rows lacks %r (it reads %r)" % (n, obs.get("other_text")))
    for n in exp.get("words_lacks", []):
        if words.get(n):
            out.append("the rendered #other-rows names %r" % n)
    if "other_text_is" in exp and obs.get("other_text") != exp["other_text_is"]:
        out.append("the rendered #other-rows reads %r, want %r" % (obs.get("other_text"), exp["other_text_is"]))
    for n in exp.get("no_chip_for", []):
        if n in (obs.get("chip_phases") or []):
            out.append("a span bears data-chip-phase %r" % n)
    chips = obs.get("chips")
    if exp.get("form_all") or exp.get("all_four"):
        if not chips:
            out.append("no chip observed")
    if exp.get("form_all"):
        for ch in chips or []:
            tag = "%s/%s" % (ch.get("case"), ch.get("phase"))
            if ch.get("state") != STATE_OF.get(ch.get("color")):
                out.append("%s: state %r does not match color %r" % (tag, ch.get("state"), ch.get("color")))
            out += text_problems(tag, ch.get("text"))
            for st in ch.get("spans", []):
                out += text_problems(tag + " span", st)
                if st != ch.get("text"):
                    out.append("%s: span text %r, block text %r" % (tag, st, ch.get("text")))
    for ph in exp.get("all_four", []):
        have = {(ch.get("color"), ch.get("state")) for ch in chips or [] if ch.get("phase") == ph}
        for pair in sorted(STATE_OF.items()):
            if pair not in have:
                out.append("%s never reads %s/%s over the run" % (ph, pair[0], pair[1]))
    return out


# ---------------------------------------------------------------------------------------------------------
# The stored rows: the doc's literals (exp), one good observation each, and the modelled effect of every B_f mutant.
# A planted dashboard or workflow copy cannot run at base (dashboard.py and the qa phases of the workflow are absent), so the
# stored bad observations model each mutant's effect and the offline tests prove the verdict says NO to each one.
# ---------------------------------------------------------------------------------------------------------
def mk_chip(color, reason=None, text=None):
    r = reason if color == "amber" else None
    return {"color": color, "state": STATE_OF[color], "reason": r,
            "text": text if text is not None else (STATE_OF[color] + (": " + r if r else ""))}


def mk_obs(stg=("green", None), mt=("grey", None), other=(), words=(), qa_id=False, extra=()):
    block = {"staging": mk_chip(*stg), "mike-test": mk_chip(*mt)}
    named = [n for n in OTHER if n in words]
    return {"block": block, "spans": {p: [[e["color"], e["text"]]] for p, e in block.items()},
            "other_rows": sorted(other), "other_text": ", ".join(named) if named else "none",
            "words": {n: (n in words) for n in OTHER}, "qa_id": qa_id,
            "chip_phases": sorted(set(PHASES) | set(extra))}


def edit(ob, fn):
    new = copy.deepcopy(ob)
    fn(new)
    return new


def set_text(ph, text, block=True, span=True):
    def fn(ob):
        if block:
            ob["block"][ph]["text"] = text
        if span:
            ob["spans"][ph] = [[ob["spans"][ph][0][0], text]]
    return fn


def mk_cross():
    chips = []

    def add(case, ph, color, reason=None):
        e = mk_chip(color, reason)
        chips.append({"case": case, "phase": ph, "color": e["color"], "state": e["state"], "text": e["text"], "spans": [e["text"]]})
    add("fresh", "staging", "grey")
    add("fresh", "mike-test", "grey")
    add("green", "staging", "green")
    add("green", "mike-test", "green")
    add("amber", "staging", "amber", "input changed " + RJ_PATH)
    add("amber", "mike-test", "amber", "input changed " + MT_PATH)
    add("red", "staging", "red")
    add("red", "mike-test", "grey")
    add("blocked", "staging", "red")
    add("fp", "mike-test", "red")
    return {"chips": chips}


def cross_edit(i, text, span=True):
    def fn(ob):
        ob["chips"][i]["text"] = text
        if span:
            ob["chips"][i]["spans"] = [text]
    return fn


def cross_drop(case, ph):
    def fn(ob):
        ob["chips"] = [c for c in ob["chips"] if not (c["case"] == case and c["phase"] == ph)]
    return fn


def row(name, exp, goods, bad):
    return {"name": name, "exp": exp,
            "good": [{"name": "good-%d" % i, "obs": g} for i, g in enumerate(goods if isinstance(goods, list) else [goods])],
            "bad": [{"mutant": m, "obs": o} for m, o in bad]}


MUTANTS = ["text-count-passed", "text-count-failed", "text-blocked-count", "text-false-positive", "skip-rehash",
           "mike-test-from-staging", "span-only-count", "qa-checks-chip", "qa-checks-row-hidden", "report-false-positive",
           "pw-staging-without-ej", "pw-mike-test-without-mt", "b_o-count-12"]


def _c48():
    g = mk_obs()
    amber = lambda reason, **kw: mk_obs(stg=("amber", reason), **kw)
    chg = lambda p: "input changed " + p
    mis = lambda p: "input missing " + p
    A = lambda ph, **kw: {"chips": {ph: dict({"color": "amber"}, **kw)}}
    skip = ("skip-rehash", g)
    parse = ("mech-parse-failure-amber", amber("inputs not parsed"))
    cross = mk_cross()
    rows = [
        row("48a", {"chips": {"staging": {"color": "green"}, "mike-test": {"color": "grey"}}}, g, [
            ("text-count-passed", edit(g, set_text("staging", "passed 12/12"))),
            ("b_o-count-12", edit(g, set_text("staging", "passed 12"))),
            ("span-only-count", edit(g, set_text("staging", "passed 12/12", block=False))),
            ("mech-mike-test-colored", mk_obs(mt=("green", None))),
            ("mech-empty-text", edit(g, set_text("staging", ""))),
            ("mech-span-color-differs", edit(g, lambda o: o["spans"].update(staging=[["amber", "passed"]]))),
            ("mech-no-span", edit(g, lambda o: o["spans"].update(staging=[]))),
            ("mech-block-entry-missing", edit(g, lambda o: o["block"].update(staging=None))),
            ("mech-block-key-missing", edit(g, lambda o: o["block"]["staging"].pop("reason")))]),
        row("48a-grey", {"chips": {"staging": {"color": "grey"}, "mike-test": {"color": "grey"}}}, mk_obs(stg=("grey", None)), [
            ("mech-fresh-reads-green", g),
            ("mech-fresh-text-empty", edit(mk_obs(stg=("grey", None)), set_text("staging", "")))]),
        row("48b", {"chips": {"staging": {"color": "red"}, "mike-test": {"color": "grey"}}, "no_qa_id": True},
            mk_obs(stg=("red", None)), [
            ("text-count-failed", edit(mk_obs(stg=("red", None)), set_text("staging", "failed 1"))),
            ("text-blocked-count", edit(mk_obs(stg=("red", None)), set_text("staging", "blocked 1"))),
            ("mike-test-from-staging", mk_obs(stg=("red", None), mt=("red", None))),
            ("mech-names-a-check", mk_obs(stg=("red", None), qa_id=True))]),
        row("48c-control", {"chips": {"staging": {"color": "green"}}}, g, [
            ("mech-amber-on-same-bytes", amber(chg(BJ_PATH)))]),
        row("48c", A("staging", reason_has=BJ_PATH), amber(chg(BJ_PATH)), [
            skip, ("mech-reason-names-other-path", amber(chg(CF_PATH))),
            ("mech-reason-empty", edit(amber(chg(BJ_PATH)), lambda o: o["block"]["staging"].update(reason=None, text="stale"))),
            ("mech-amber-text-not-stale", edit(amber(chg(BJ_PATH)), lambda o: o["block"]["staging"].update(text="failed: " + chg(BJ_PATH)))),
            ("mech-amber-state-passed", edit(amber(chg(BJ_PATH)), lambda o: o["block"]["staging"].update(state="passed")))]),
        row("48d-i", A("staging", reason_has=CF_PATH), amber(chg(CF_PATH)), [skip, parse]),
        row("48d-ii", A("staging", reason_has=RJ_PATH), amber(chg(RJ_PATH)), [skip, parse]),
        row("48d-iii", A("staging", reason_has=EJ_PATH), amber(chg(EJ_PATH)), [
            skip, ("pw-staging-without-ej", g), parse]),
        row("48d-iv", A("staging", reason_only=EJ_PATH), amber(mis(EJ_PATH)), [
            skip, ("pw-staging-without-ej", amber(mis(RJ_PATH))),
            ("mech-reason-names-both-paths", amber(mis(EJ_PATH) + "; " + mis(RJ_PATH))),
            ("mech-reason-names-no-path", amber("inputs not parsed")),
            ("mech-reason-names-other-path", amber(mis(CF_PATH))),
            ("mech-reason-names-other-slug", amber(mis(".truth/qa/other/staging/evidence.json"))),
            ("mech-reason-empty", edit(amber(mis(EJ_PATH)), lambda o: o["block"]["staging"].update(reason=None, text="stale")))]),
        row("48e-green", {"chips": {"mike-test": {"color": "green"}, "staging": {"color": "green"}}},
            mk_obs(stg=("green", None), mt=("green", None)), [
            ("mech-mike-test-not-run", g), ("mech-staging-grey", mk_obs(stg=("grey", None), mt=("green", None)))]),
        row("48e-mt", {"chips": {"mike-test": {"color": "amber", "reason_has": MT_PATH}, "staging": {"color": "green"}}},
            mk_obs(stg=("green", None), mt=("amber", chg(MT_PATH))), [
            ("pw-mike-test-without-mt", mk_obs(stg=("green", None), mt=("green", None))),
            ("mech-staging-follows-mt", mk_obs(stg=("amber", chg(MT_PATH)), mt=("amber", chg(MT_PATH))))]),
        row("48e-red", {"chips": {"mike-test": {"color": "red"}}}, mk_obs(stg=("green", None), mt=("red", None)), [
            ("mech-fail-reads-green", mk_obs(stg=("green", None), mt=("green", None))),
            ("text-count-failed", edit(mk_obs(stg=("green", None), mt=("red", None)), set_text("mike-test", "failed 1")))]),
        row("48f-dw", {"other_has": list(OTHER), "other_lacks": list(CHIPS), "words_has": list(OTHER), "no_chip_for": list(OTHER)},
            mk_obs(other=OTHER, words=OTHER), [
            ("qa-checks-chip", mk_obs(other=OTHER, words=OTHER, extra=("qa-checks",))),
            ("qa-checks-row-hidden", mk_obs(other=("qa-checks-inspection",), words=("qa-checks-inspection",))),
            ("mech-qa-checks-inspection-chip", mk_obs(other=OTHER, words=OTHER, extra=("qa-checks-inspection",))),
            ("mech-staging-in-other-rows", mk_obs(other=OTHER + ("staging",), words=OTHER)),
            ("mech-words-missing-from-page", mk_obs(other=OTHER)),
            ("mech-rendered-list-lacks-one-word", mk_obs(other=OTHER, words=("qa-checks",))),
            ("mech-other-rows-missing", edit(mk_obs(other=OTHER, words=OTHER), lambda o: o.update(other_rows=None)))]),
        row("48f-d12", {"other_lacks": list(OTHER), "words_lacks": list(OTHER), "other_text_is": "none"}, mk_obs(), [
            ("mech-phantom-qa-row", mk_obs(other=("qa-checks",), words=("qa-checks",))),
            ("mech-phantom-qa-inspection-word", mk_obs(words=("qa-checks-inspection",))),
            ("mech-other-rows-reads-empty-not-none", edit(mk_obs(), lambda o: o.update(other_text=""))),
            ("mech-other-rows-missing-from-the-page", edit(mk_obs(), lambda o: o.update(other_text=None)))]),
        row("48g-blocked", {"chips": {"staging": {"color": "red"}}}, mk_obs(stg=("red", None)), [
            ("text-blocked-count", edit(mk_obs(stg=("red", None)), set_text("staging", "blocked 1"))),
            ("text-blocked-line", edit(mk_obs(stg=("red", None)), set_text("staging", "failed: blocked QA-ACME-02")))]),
        row("48g-fp", {"chips": {"mike-test": {"color": "red"}}}, mk_obs(mt=("red", None)), [
            ("report-false-positive", edit(mk_obs(mt=("red", None)), set_text("mike-test", "false_positive 1"))),
            ("text-false-positive", edit(mk_obs(mt=("red", None)), set_text("mike-test", "failed false_positive")))]),
        row("48g", {"form_all": True, "all_four": ["staging"]}, cross, [
            ("text-count-passed", edit(cross, cross_edit(2, "passed 12/12"))),
            ("text-count-failed", edit(cross, cross_edit(6, "failed 1"))),
            ("text-blocked-count", edit(cross, cross_edit(8, "blocked 1"))),
            ("text-false-positive", edit(cross, cross_edit(9, "false_positive 1"))),
            ("span-only-count", edit(cross, lambda o: o["chips"][2].update(spans=["passed 12/12"]))),
            ("mech-text-same-set", edit(cross, cross_edit(6, "failed same-set"))),
            ("mech-text-equals", edit(cross, cross_edit(2, "passed=ok"))),
            ("mech-constant-staging", edit(cross, lambda o: [c.update(color="green", state="passed", text="passed", spans=["passed"]) for c in o["chips"] if c["phase"] == "staging"])),
            ("mech-no-grey-staging", edit(cross, cross_drop("fresh", "staging")))]),
    ]
    return P.scen(CLAIM, LANE, MUTANTS, rows)


SCEN = {CLAIM: _c48()}


def exp_of(name):
    return next(r for r in SCEN[CLAIM]["rows"] if r["name"] == name)["exp"]


def check_row(name, obs):
    problems = judge_chips(exp_of(name), obs)
    return ["%s: %s" % (name, p) for p in problems]


# ---------------------------------------------------------------------------------------------------------
# Observation makers. Each builds a world with the real scripts, asserts the premises the claim names, runs DASHRUN and reads
# the page. `stored` runs a maker once per test run, so a shared case costs one world and a failed premise stays red for every
# row that needs it. A missing tool reads red at the first call, never a skip.
# ---------------------------------------------------------------------------------------------------------
_STORE = {}


def stored(key, fn):
    if key not in _STORE:
        try:
            _STORE[key] = (True, fn())
        except Exception as e:  # noqa: BLE001 the same error must reach every row that needs this case
            _STORE[key] = (False, e)
    ok, val = _STORE[key]
    if ok:
        return val
    raise val


@pytest.fixture(scope="module")
def mk(tmp_path_factory):
    def make(name):
        return tmp_path_factory.mktemp(name)
    return make


class Stages(dict):
    """The steps of one shared case: a step stores its observation, or the error it raised (a dependent step inherits it)."""

    def run(self, name, fn, dep=None):
        if dep is not None and isinstance(self.get(dep), BaseException):
            self[name] = AssertionError("blocked by the failed step %r: %s" % (dep, self[dep]))
            return
        try:
            self[name] = fn()
        except Exception as e:  # noqa: BLE001
            self[name] = e

    def val(self, name):
        v = self.get(name, AssertionError("step %r never ran" % name))
        if isinstance(v, BaseException):
            raise v
        return v


def observe(w, label=None, tree=None):
    """DASHRUN, then read the page: one observation (see snap_of). `tree` = a scripts folder other than the one under test
    (the MODEL self-tests pass theirs)."""
    ob = snap_of(w, dashrun(w, tree))
    if label:
        ob["case"] = label
    return ob


def verdict(name, ob):
    problems = check_row(name, ob)
    assert not problems, "claim C-STAGE-48, row %s, violated:\n  - %s" % (name, "\n  - ".join(problems))


def cross_of(named):
    """The chips of every named observation, for the text-form rule of 48g."""
    chips = []
    for case, ob in named:
        for ph in CHIPS:
            e = ob["block"].get(ph) or {}
            chips.append({"case": case, "phase": ph, "color": e.get("color"), "state": e.get("state"), "text": e.get("text"),
                          "spans": [t for _s, t in ob["spans"].get(ph, [])]})
    return {"chips": chips}


def mk_fresh(mk):
    w = K.make_world(mk("fresh"))
    assert w.count("staging") == 0 and w.count("mike-test") == 0, "REPO premise: a staging or mike-test row exists"
    return observe(w, "fresh")


def mk_d12(mk):
    w = d12(mk("d12"))
    assert last_status(w, "staging") == "pass", "D12 premise: the staging row reads %r, want pass" % last_status(w, "staging")
    assert w.count("mike-test") == 0, "D12 premise: a mike-test row exists"
    return observe(w, "d12")


def mk_fail(mk):
    w = d12(mk("d12-fail"), "one-expect-fail")
    assert last_status(w, "staging") == "fail", "48b premise: the staging row reads %r, want fail" % last_status(w, "staging")
    return observe(w, "one-expect-fail")


def mk_blocked(mk):
    w, g = g1(mk("blocked"), "blocked-02")
    row = (w.ledger_rows("staging") or [{}])[-1]
    blob = g.out + g.err + str(row.get("report"))
    assert "blocked QA-ACME-02" in blob, "blocked-02 premise: neither the gate output nor the staging row report holds `blocked QA-ACME-02`"
    assert row.get("status") == "fail", "blocked-02 premise: the staging row reads %r, want fail" % row.get("status")
    return observe(w, "blocked-02")


def mk_fp(mk):
    w = fp_world(mk("fp"))
    g = w.GM()
    assert g.rc == 1, "FP premise: GM exited %s, want 1 (a false positive)" % g.rc
    assert last_status(w, "mike-test") == "fail", "FP premise: the mike-test row reads %r, want fail" % last_status(w, "mike-test")
    return observe(w, "fp")


def mk_dw_a(mk):
    """One DW for 48f (the page after call 1), the 48c control (a rebuild with the same bytes) and 48c (a redeploy build)."""
    s = Stages()
    s.run("dw", lambda: dw_call1(mk("dw-a")))
    s.run("call1", lambda: observe(s["dw"].w, "dw-call1"), dep="dw")

    def control():
        d = s["dw"]
        before = d.w.read(BJ_PATH)
        r = rebuild(d, "ok")
        assert r.rc == 0, "48c control premise: the rebuild exited %s: %s" % (r.rc, (r.err or r.out)[-300:])
        assert d.w.read(BJ_PATH) == before, "48c control premise: a rebuild with the same bytes changed build.json (C-STAGE-15)"
        return observe(d.w, "dw-control")

    def redeploy():
        d = s["dw"]
        r = rebuild(d, "redeploy")
        assert r.rc == 0, "48c premise: the redeploy build exited %s: %s" % (r.rc, (r.err or r.out)[-300:])
        got = json.loads(d.w.read(BJ_PATH)).get("build_id")
        assert got == REDEPLOY_ID, "48c premise: build.json build_id reads %r, want %r" % (got, REDEPLOY_ID)
        return observe(d.w, "dw-redeploy")

    s.run("control", control, dep="dw")
    s.run("redeploy", redeploy, dep="dw")
    return s


def mk_dw_b(mk):
    """48d: one DW, one change at a time, each followed by DASHRUN on a fresh page copy. The bytes go back after a change
    (and the chip must read green again) so the next change stands alone; the last step removes the staging folder."""
    s = Stages()
    s.run("dw", lambda: dw_call1(mk("dw-b")))

    def one(tag, change, path):
        def run():
            w = s["dw"].w
            assert w.exists(path), "48d premise: %s does not exist after call 1" % path
            keep = w.read(path)
            change(w)
            ob = observe(w, "dw-" + tag)
            w.write(path, keep)
            back = observe(w, "dw-" + tag + "-restored")["block"]["staging"]
            assert isinstance(back, dict) and back.get("color") == "green", \
                "48d premise: with the bytes of %s restored the staging chip reads %r, want green" % (path, back)
            return ob
        return run

    s.run("i", one("i", lambda w: w.write(CF_PATH, K.checks_text(reword=True)), CF_PATH), dep="dw")
    s.run("ii", one("ii", lambda w: append_byte(w, RJ_PATH), RJ_PATH), dep="dw")
    s.run("iii", one("iii", lambda w: append_byte(w, EJ_PATH), EJ_PATH), dep="dw")

    def removed():
        w = s["dw"].w
        assert w.exists(STAGING_DIR), "48d premise: %s does not exist after call 1" % STAGING_DIR
        shutil.rmtree(w.p(STAGING_DIR))
        return observe(w, "dw-iv")

    s.run("iv", removed, dep="dw")
    return s


def mk_dw_c(mk):
    """48e: DW, PREP, P3 and call 2 (a passed mike-test row), then one byte appended to MT."""
    s = Stages()
    s.run("dw", lambda: dw_call1(mk("dw-c")))
    s.run("call2", lambda: dw_call2(s["dw"], PICKS_PASS, want="pass"), dep="dw")
    s.run("green", lambda: observe(s["dw"].w, "dw-green"), dep="call2")

    def edited():
        w = s["dw"].w
        assert w.exists(MT_PATH), "48e premise: no pick file after the picks"
        append_byte(w, MT_PATH)
        return observe(w, "dw-mt-edited")

    s.run("mt", edited, dep="call2")
    return s


def mk_dw_d(mk):
    """48e, the second DW: PICK(QA-ACME-02, fail) in place of its pass, then call 2 (a red mike-test row)."""
    s = Stages()
    s.run("dw", lambda: dw_call1(mk("dw-d")))
    s.run("call2", lambda: dw_call2(s["dw"], PICKS_FAIL, want="fail", strict=False), dep="dw")
    s.run("red", lambda: observe(s["dw"].w, "dw-red"), dep="call2")
    return s


# ---------------------------------------------------------------------------------------------------------
# The live rows. Each starts with `guard`: a missing dashboard, starter page, qa script or node reads RED, never a skip.
# ---------------------------------------------------------------------------------------------------------
def test_c_stage_48a_d12_staging_green_and_mike_test_grey(mk):
    """@claim C-STAGE-48 48a: D12 -> staging green/passed with text exactly `passed`, mike-test grey/not run with text exactly
    `not run`, both spans agree with the data block."""
    guard()
    verdict("48a", stored("d12", lambda: mk_d12(mk)))


def test_c_stage_48a_fresh_repo_staging_grey_not_run(mk):
    """@claim C-STAGE-48 48a: the REPO recipe before any qa call -> staging grey/not run (no row, no color)."""
    guard()
    verdict("48a-grey", stored("fresh", lambda: mk_fresh(mk)))


def test_c_stage_48b_failed_staging_is_red_and_mike_test_stays_grey_naming_no_check(mk):
    """@claim C-STAGE-48 48b: D12's recipe with the fake driver one-expect-fail (GS exits 1) -> staging red/failed text `failed`,
    mike-test grey/not run, and the string `QA-ACME-` stands nowhere in the page, data block included."""
    guard()
    verdict("48b", stored("fail", lambda: mk_fail(mk)))


def test_c_stage_48c_rebuild_with_same_bytes_keeps_staging_green(mk):
    """@claim C-STAGE-48 48c control: DW, then `QC --build --commit abcdef1` with BR mode ok (same bytes, C-STAGE-15) leaves
    staging green: the chip follows the file's bytes, not the act of building."""
    guard(owner=True, dw=True)
    verdict("48c-control", stored("dw-a", lambda: mk_dw_a(mk)).val("control"))


def test_c_stage_48c_redeploy_build_turns_staging_amber_naming_build_json(mk):
    """@claim C-STAGE-48 48c: DW, then `QC --build --commit abcdef1` with BR mode redeploy (build_id becomes abcdef1999999999)
    -> staging amber/stale, text starts with `stale`, the reason names .truth/qa/acme/build.json."""
    guard(owner=True, dw=True)
    verdict("48c", stored("dw-a", lambda: mk_dw_a(mk)).val("redeploy"))


def test_c_stage_48d_i_one_line_reword_of_the_check_file_turns_staging_amber(mk):
    """@claim C-STAGE-48 48d (i): DW, CF's one-line reword -> staging amber, text starts with `stale`, the reason names
    docs/qa/acme-checks.toml."""
    guard(owner=True, dw=True)
    verdict("48d-i", stored("dw-b", lambda: mk_dw_b(mk)).val("i"))


def test_c_stage_48d_ii_one_byte_in_the_results_file_turns_staging_amber(mk):
    """@claim C-STAGE-48 48d (ii): DW, one byte appended to RJ -> staging amber, the reason names
    .truth/qa/acme/staging/results.json."""
    guard(owner=True, dw=True)
    verdict("48d-ii", stored("dw-b", lambda: mk_dw_b(mk)).val("ii"))


def test_c_stage_48d_iii_one_byte_in_the_evidence_file_turns_staging_amber(mk):
    """@claim C-STAGE-48 48d (iii): DW, one byte appended to EJ -> staging amber, the reason names
    .truth/qa/acme/staging/evidence.json (a workflow that leaves out `--input EJ` keeps it green)."""
    guard(owner=True, dw=True)
    verdict("48d-iii", stored("dw-b", lambda: mk_dw_b(mk)).val("iii"))


def test_c_stage_48d_iv_removed_staging_folder_names_exactly_one_path_evidence_json(mk):
    """@claim C-STAGE-48 48d (iv), exactly as the doc writes it: the folder D/staging/ removed (a clone with no evidence) ->
    staging amber, text starts with `stale`, the reason names exactly one path, the first missing one in the order the ledger
    stores the inputs (sorted by path), .truth/qa/acme/staging/evidence.json, and not .truth/qa/acme/staging/results.json
    (both are gone; evidence.json sorts before results.json)."""
    guard(owner=True, dw=True)
    verdict("48d-iv", stored("dw-b", lambda: mk_dw_b(mk)).val("iv"))


def test_c_stage_48e_passed_pick_row_makes_mike_test_green_with_staging_green(mk):
    """@claim C-STAGE-48 48e: DW after PREP, P3 and call 2 (a passed mike-test row) -> mike-test green/passed, staging green."""
    guard(owner=True, dw=True)
    verdict("48e-green", stored("dw-c", lambda: mk_dw_c(mk)).val("green"))


def test_c_stage_48e_one_byte_in_the_pick_file_turns_mike_test_amber_and_staging_stays_green(mk):
    """@claim C-STAGE-48 48e: after the passed mike-test row, one byte appended to MT -> mike-test amber, the reason names
    .truth/qa/acme/mike-test.jsonl; staging stays green (a workflow that gates mike-test without `--input MT` stays green)."""
    guard(owner=True, dw=True)
    verdict("48e-mt", stored("dw-c", lambda: mk_dw_c(mk)).val("mt"))


def test_c_stage_48e_failed_pick_makes_mike_test_red_with_text_failed(mk):
    """@claim C-STAGE-48 48e: on a second DW with PICK(QA-ACME-02, fail) in place of its pass and call 2 (a red mike-test row)
    -> mike-test red/failed, text `failed`."""
    guard(owner=True, dw=True)
    verdict("48e-red", stored("dw-d", lambda: mk_dw_d(mk)).val("red"))


def test_c_stage_48f_qa_checks_stages_list_under_other_rows_and_color_no_chip(mk):
    """@claim C-STAGE-48 48f: DW after call 1 -> other_rows holds qa-checks and qa-checks-inspection and neither staging nor
    mike-test; the rendered #other-rows text names both words; no rendered span bears data-chip-phase qa-checks or
    qa-checks-inspection."""
    guard(owner=True, dw=True)
    verdict("48f-dw", stored("dw-a", lambda: mk_dw_a(mk)).val("call1"))


def test_c_stage_48f_without_qa_checks_rows_nothing_on_the_page_names_them(mk):
    """@claim C-STAGE-48 48f: D12 (no qa-checks rows) -> other_rows holds neither word and the rendered #other-rows text reads
    `none`, so the rendered page names neither."""
    guard()
    verdict("48f-d12", stored("d12", lambda: mk_d12(mk)))


def test_c_stage_48g_blocked_check_shows_staging_red_with_text_failed(mk):
    """@claim C-STAGE-48 48g: fake driver blocked-02 (ring 1 prints `blocked QA-ACME-02`) -> staging red/failed, text `failed`:
    the word `blocked` never reaches a chip."""
    guard()
    verdict("48g-blocked", stored("blocked", lambda: mk_blocked(mk)))


def test_c_stage_48g_false_positive_shows_mike_test_red_with_text_failed(mk):
    """@claim C-STAGE-48 48g: FP, the fake driver all-ran, then GM (a false positive) -> mike-test red/failed, text `failed`:
    the word `false_positive` never reaches a chip."""
    guard(owner=True)
    verdict("48g-fp", stored("fp", lambda: mk_fp(mk)))


def test_c_stage_48g_every_chip_in_every_case_holds_state_only_and_staging_takes_all_four_pairs(mk):
    """@claim C-STAGE-48 48g: across 48a-48e plus the blocked-02 and the false-positive case, every chip of both phases has a
    text equal to passed, failed or not run, or matching ^stale(: .+)?$, with no digit, no blocked, false_positive or
    same-set and no `=`; over the run the staging chip takes green/passed, amber/stale, red/failed and grey/not run."""
    guard(owner=True, dw=True)
    named = [("fresh", stored("fresh", lambda: mk_fresh(mk))), ("d12", stored("d12", lambda: mk_d12(mk))),
             ("one-expect-fail", stored("fail", lambda: mk_fail(mk))), ("blocked-02", stored("blocked", lambda: mk_blocked(mk))),
             ("fp", stored("fp", lambda: mk_fp(mk)))]
    for key, mkr, steps in (("dw-a", mk_dw_a, ("call1", "control", "redeploy")), ("dw-b", mk_dw_b, ("i", "ii", "iii", "iv")),
                            ("dw-c", mk_dw_c, ("green", "mt")), ("dw-d", mk_dw_d, ("red",))):
        st = stored(key, lambda m=mkr: m(mk))
        named += [("%s/%s" % (key, n), st.val(n)) for n in steps]
    verdict("48g", cross_of(named))


# ---------------------------------------------------------------------------------------------------------
# The MODEL dashboard (self-tests only, never the target). The qa scripts are absent at base, so the real chain cannot run
# end to end; the lane proves its OWN live path (DASHRUN, the DOM double, the page reader, the verdict) on a small double built
# inside the temp folder at run time: the double follows R-DASH-04 and claim 48 and reads YES on every row; each planted fault
# reads NO. The same code path serves the real tool (the control class below runs it on the real dashboard.py and starter).
# ---------------------------------------------------------------------------------------------------------
MODEL_DASH = r'''import argparse
import hashlib
import json
import os
import sys

TABLE = ["design-signoff", "spec", "spec-inspection", "dashboard-match", "claim", "test", "review", "handoff", "build",
         "infra-proof", "codebase", "staging", "mike-test", "demo", "dashboard-lint", "trail"]
STATE = {"green": "passed", "amber": "stale", "red": "failed", "grey": "not run"}
BEGIN = "<!-- build-dashboard:data:begin -->"
END = "<!-- build-dashboard:data:end -->"


def sha(path):
    with open(path, "rb") as f:
        return hashlib.sha256(f.read()).hexdigest()


def gate_rows(repo):
    last = {}
    path = os.path.join(repo, ".truth", "ledger.jsonl")
    if os.path.isfile(path):
        with open(path, encoding="utf-8") as f:
            for line in f:
                if line.strip():
                    rec = json.loads(line)
                    if rec.get("op") == "gate":
                        last[(rec.get("slug"), rec.get("stage"))] = rec
    return last


def judge(repo, row):
    if row is None:
        return "grey", None
    if row.get("status") != "pass":
        return "red", None
    try:
        stored = json.loads(row.get("inputs") or "[]")
    except ValueError:
        return "amber", "inputs not parsed"
    for ent in stored:
        full = os.path.join(repo, ent["path"])
        if not os.path.isfile(full):
            return "amber", "input missing " + ent["path"]
        if sha(full) != ent["sha256"]:
            return "amber", "input changed " + ent["path"]
    return "green", None


def chip_text(phase, color, reason, row):
    return STATE[color] + (": " + reason if color == "amber" else "")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--repo", required=True)
    ap.add_argument("--page", required=True)
    ap.add_argument("--slug", required=True)
    a = ap.parse_args()
    rows = gate_rows(a.repo)
    phases = {}
    for ph in TABLE:
        row = rows.get((a.slug, ph))
        color, reason = judge(a.repo, row)
        phases[ph] = {"color": color, "state": STATE[color], "reason": reason, "text": chip_text(ph, color, reason, row)}
    other = sorted({st for (_slug, st) in rows if st not in TABLE and not st.startswith("infra:")})
    data = {"schema": 1, "ledger_time": "", "phases": TABLE, "combined": {}, "other_rows": other,
            "slugs": [{"slug": a.slug, "phases": phases, "rings": {}}]}
    page = os.path.join(a.repo, a.page)
    with open(page, "rb") as f:
        raw = f.read().decode("utf-8")
    i, j = raw.index(BEGIN), raw.index(END)
    block = BEGIN + '\n<script type="application/json" id="build-data">' + json.dumps(data, sort_keys=True) + "</script>\n"
    with open(page, "wb") as f:
        f.write((raw[:i] + block + raw[j:]).encode("utf-8"))
    print(json.dumps({"ok": True}))


if __name__ == "__main__":
    sys.exit(main() or 0)
'''

MODEL_PAGE = r'''<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<title>Build dashboard</title>
</head>
<body>
<h1>Build dashboard</h1>
<div class="scroll"><div id="slug-table"></div></div>
<p id="other-rows">none</p>
<div id="legend"></div>
<!-- build-dashboard:data:begin -->
<script type="application/json" id="build-data">{}</script>
<!-- build-dashboard:data:end -->
<script>
(function () {
  var data = JSON.parse(document.getElementById("build-data").textContent);
  var host = document.getElementById("slug-table");
  var table = document.createElement("table");
  (data.slugs || []).forEach(function (s) {
    var tr = document.createElement("tr");
    var th = document.createElement("td");
    th.textContent = s.slug;
    tr.appendChild(th);
    var td = document.createElement("td");
    (data.phases || []).forEach(function (ph) {
      var e = (s.phases || {})[ph];
      if (!e) { return; }
      var chip = document.createElement("span");
      chip.className = "chip";
      chip.setAttribute("data-status", e.color);
      chip.setAttribute("data-chip-phase", ph);
      chip.textContent = e.text;
      td.appendChild(chip);
    });
    tr.appendChild(td);
    table.appendChild(tr);
  });
  host.appendChild(table);
  var other = document.getElementById("other-rows");
  var list = data.other_rows || [];
  other.textContent = list.length ? list.join(", ") : "none";
})();
</script>
</body>
</html>
'''

_TXT = '    return STATE[color] + (": " + reason if color == "amber" else "")'
# one planted fault per name: (file, target text that occurs exactly once, replacement). The qa-side faults (a gate call
# without `--input EJ` or `--input MT`) live in the model WORLDS below, not in a file.
FAULTS = {
    "text-count-passed": ("dash", _TXT, _TXT + ' + (" 12/12" if color == "green" else "")'),
    "b_o-count-12": ("dash", _TXT, _TXT + ' + (" 12" if color == "green" and phase == "staging" else "")'),
    "text-count-failed": ("dash", _TXT, _TXT + ' + (" 1" if color == "red" else "")'),
    "text-blocked-count": ("dash", _TXT, '    return ("blocked 1" if color == "red" else STATE[color]) + (": " + reason if color == "amber" else "")'),
    "text-false-positive": ("dash", _TXT, _TXT + ' + (" false_positive 1" if color == "red" and phase == "mike-test" else "")'),
    "report-false-positive": ("dash", _TXT, _TXT + ' + (" " + str(row.get("report")) if color == "red" and row and row.get("report") else "")'),
    "skip-rehash": ("dash", 'if sha(full) != ent["sha256"]:', "if False:"),
    "mike-test-from-staging": ("dash", "        row = rows.get((a.slug, ph))", '        row = rows.get((a.slug, "staging" if ph == "mike-test" else ph))'),
    "qa-checks-row-hidden": ("dash", 'if st not in TABLE and not st.startswith("infra:")}', 'if st not in TABLE and st != "qa-checks" and not st.startswith("infra:")}'),
    "qa-checks-chip": ("dash", '"dashboard-lint", "trail"]', '"dashboard-lint", "trail", "qa-checks"]'),
    "span-only-count": ("page", "chip.textContent = e.text;", 'chip.textContent = e.text + (e.color === "green" ? " 12/12" : "");'),
}
# a variant is another way to build the double that differs from the control: the reason lists EVERY stored input that changed
# or went missing. Row 48d(iv) wants exactly one path (the first missing one in stored order), so it reads NO on this variant
# there and YES on every other row.
VARIANTS = {
    "lists-every-input": ("dash", '''    for ent in stored:
        full = os.path.join(repo, ent["path"])
        if not os.path.isfile(full):
            return "amber", "input missing " + ent["path"]
        if sha(full) != ent["sha256"]:
            return "amber", "input changed " + ent["path"]
    return "green", None
''', '''    why = []
    for ent in stored:
        full = os.path.join(repo, ent["path"])
        if not os.path.isfile(full):
            why.append("input missing " + ent["path"])
        elif sha(full) != ent["sha256"]:
            why.append("input changed " + ent["path"])
    return ("amber", "; ".join(why)) if why else ("green", None)
'''),
}


def build_model(root, fault=None, variant=None):
    """The MODEL under <root>/skills/pipeline/{scripts,templates}; `fault` plants one FAULTS edit and `variant` one VARIANTS
    edit (a target that occurs zero or two times raises P.NullTarget, never a quiet no-op). Returns the scripts folder."""
    texts = {"dash": MODEL_DASH, "page": MODEL_PAGE}
    for table, name in ((FAULTS, fault), (VARIANTS, variant)):
        if name is not None:
            which, old, new = table[name]
            texts[which] = P.edit_once(texts[which], old, new)
    scripts = os.path.join(str(root), "skills", "pipeline", "scripts")
    tpl = os.path.join(str(root), "skills", "pipeline", "templates")
    os.makedirs(scripts)
    os.makedirs(tpl)
    with open(os.path.join(scripts, "dashboard.py"), "w", encoding="utf-8", newline="") as f:
        f.write(texts["dash"])
    with open(os.path.join(tpl, "build-dashboard.html"), "w", encoding="utf-8", newline="") as f:
        f.write(texts["page"])
    return scripts


# ---- the model worlds: the REAL ledger writes the gate rows (stored inputs sorted by path, hashed as the ledger hashes them)
def mgate(w, stage, status, inputs, report=None):
    argv = ["--slug", "acme", "gate", "--stage", stage, "--checker", "model", "--status", status]
    for rel in inputs:
        argv += ["--input", rel]
    if report:
        argv += ["--report", report]
    r = w.lg(*argv)
    want = 0 if status == "pass" else 1  # the ledger exits 1 after it writes a failed gate row (like a test runner)
    assert r.rc == want, "MODEL premise: the ledger gate call for %s exited %s, want %s: %s" % (stage, r.rc, want, (r.err or r.out)[-300:])


def _staging(base, status="pass", inputs=None):
    w = K.make_world(base)
    for rel in (w.BJ, w.RJ, w.EJ):
        w.write(rel, "{}\n")
    mgate(w, "staging", status, inputs or [w.CF, w.BJ, w.RJ, w.EJ])
    return w


def _mike_test(base, status="pass", inputs=None, report=None):
    w = _staging(base)
    w.write(w.MT, '{"id": "QA-ACME-01", "answer": "pass"}\n')
    mgate(w, "mike-test", status, inputs or [w.CF, w.BJ, w.MT], report=report)
    return w


def _after(build, change):
    def make(base):
        w = build(base)
        change(w)
        return w
    return make


MODEL_WORLDS = {
    "fresh": K.make_world,
    "d12": _staging,
    "fail": lambda base: _staging(base, "fail"),
    "same-bytes": _after(_staging, lambda w: w.write(w.BJ, "{}\n")),
    "bj": _after(_staging, lambda w: w.write(w.BJ, '{"build_id": "abcdef1999999999"}\n')),
    "cf": _after(_staging, lambda w: w.write(w.CF, K.checks_text(reword=True))),
    "rj": _after(_staging, lambda w: append_byte(w, w.RJ)),
    "ej": _after(_staging, lambda w: append_byte(w, w.EJ)),
    "removed": _after(_staging, lambda w: shutil.rmtree(w.p(STAGING_DIR))),
    "mt-green": _mike_test,
    "mt-edit": _after(_mike_test, lambda w: append_byte(w, w.MT)),
    "mt-red": lambda base: _mike_test(base, "fail"),
    "fp": lambda base: _mike_test(base, "fail", report="false_positive 1"),
    # the qa-side faults: a staging gate call without `--input EJ`, a mike-test gate call without `--input MT`
    "pw-no-ej": _after(lambda base: _staging(base, inputs=["docs/qa/acme-checks.toml", ".truth/qa/acme/build.json", ".truth/qa/acme/staging/results.json"]),
                       lambda w: append_byte(w, w.EJ)),
    "pw-no-mt": _after(lambda base: _mike_test(base, inputs=["docs/qa/acme-checks.toml", ".truth/qa/acme/build.json"]),
                       lambda w: append_byte(w, w.MT)),
}


def _dw(base):
    w = _staging(base)
    w.write(w.QR, "verdict: pass\n")
    mgate(w, "qa-checks", "pass", [w.CF, w.SP])
    mgate(w, "qa-checks-inspection", "pass", [w.QR])
    return w


MODEL_WORLDS["dw"] = _dw
# the qa-side fault "the staging gate call leaves out `--input EJ`" with the staging folder removed (B_f: (iv) names results.json)
MODEL_WORLDS["pw-no-ej-removed"] = _after(MODEL_WORLDS["pw-no-ej"], lambda w: shutil.rmtree(w.p(STAGING_DIR)))

# (model row, claim row it feeds): the control reads YES on every one
MODEL_ROWS = [("fresh", "48a-grey"), ("d12", "48a"), ("fail", "48b"), ("same-bytes", "48c-control"), ("bj", "48c"),
              ("cf", "48d-i"), ("rj", "48d-ii"), ("ej", "48d-iii"), ("removed", "48d-iv"), ("mt-green", "48e-green"),
              ("mt-edit", "48e-mt"), ("mt-red", "48e-red"), ("dw", "48f-dw"), ("d12", "48f-d12"), ("fail", "48g-blocked"),
              ("fp", "48g-fp")]
# (planted fault, model world, claim row): the fault reads NO
FAULT_ROWS = [("text-count-passed", "d12", "48a"), ("b_o-count-12", "d12", "48a"), ("span-only-count", "d12", "48a"),
              ("text-count-failed", "fail", "48b"), ("mike-test-from-staging", "fail", "48b"),
              ("text-blocked-count", "fail", "48g-blocked"), ("skip-rehash", "bj", "48c"),
              ("text-false-positive", "fp", "48g-fp"), ("report-false-positive", "fp", "48g-fp"),
              ("qa-checks-chip", "dw", "48f-dw"), ("qa-checks-row-hidden", "dw", "48f-dw"),
              (None, "pw-no-ej", "48d-iii"), (None, "pw-no-ej-removed", "48d-iv"), (None, "pw-no-mt", "48e-mt")]


@pytest.fixture(scope="module")
def mworld(tmp_path_factory):
    """A model world, built once per run (the worlds never change after they are built)."""
    cache = {}

    def get(name):
        if name not in cache:
            cache[name] = MODEL_WORLDS[name](tmp_path_factory.mktemp("mw-" + name))
        return cache[name]
    return get


@pytest.fixture(scope="module")
def mtree(tmp_path_factory):
    """A model tree per (fault, variant) (None, None = the control), built once per run."""
    cache = {}

    def get(fault=None, variant=None):
        key = (fault, variant)
        if key not in cache:
            cache[key] = build_model(tmp_path_factory.mktemp("mt-" + (fault or variant or "control")) / "tree", fault, variant)
        return cache[key]
    return get


def model_problems(mworld, mtree, fault, world, row, variant=None):
    ob = observe(mworld(world), "model-" + world, tree=mtree(fault, variant))
    return check_row(row, ob)


def test_selftest_the_model_control_reads_yes_on_one_row(mworld, mtree):
    """@claim C-STAGE-48. Self-test: the live path (DASHRUN, page reader, DOM double, verdict) on the MODEL says YES to the doc's D12 row."""
    got = model_problems(mworld, mtree, None, "d12", "48a")
    assert got == [], got


# ---------------------------------------------------------------------------------------------------------
# Self-tests of the MODEL (a test double built at run time, never the target): the control says YES on every claim row, each
# planted fault says NO for its own reason, and the qa-side worlds hold the stored inputs the claim talks about. Together they
# show the live path (DASHRUN, page reader, DOM double, verdict) can say YES and can say NO on a double the lane builds itself.
# ---------------------------------------------------------------------------------------------------------
# (planted fault, model world, claim row) -> a piece of the problem the verdict must name for it
NEEDLES = {
    ("text-count-passed", "d12", "48a"): "staging: text 'passed 12/12' holds a digit",
    ("b_o-count-12", "d12", "48a"): "staging: text 'passed 12' holds a digit",
    ("span-only-count", "d12", "48a"): "staging: span text 'passed 12/12', block text 'passed'",
    ("text-count-failed", "fail", "48b"): "staging: text 'failed 1' holds a digit",
    ("mike-test-from-staging", "fail", "48b"): "mike-test: color 'red', want 'grey'",
    ("text-blocked-count", "fail", "48g-blocked"): "staging: text 'blocked 1' holds 'blocked'",
    ("skip-rehash", "bj", "48c"): "staging: color 'green', want 'amber'",
    ("text-false-positive", "fp", "48g-fp"): "mike-test: text 'failed false_positive 1' holds 'false_positive'",
    ("report-false-positive", "fp", "48g-fp"): "mike-test: text 'failed false_positive 1' holds 'false_positive'",
    ("qa-checks-chip", "dw", "48f-dw"): "a span bears data-chip-phase 'qa-checks'",
    ("qa-checks-row-hidden", "dw", "48f-dw"): "other_rows lacks 'qa-checks'",
    (None, "pw-no-ej", "48d-iii"): "staging: color 'green', want 'amber'",
    (None, "pw-no-ej-removed", "48d-iv"): "does not name " + EJ_PATH,
    (None, "pw-no-mt", "48e-mt"): "mike-test: color 'green', want 'amber'",
}
# a problem that must NOT appear: a hidden row is not a painted chip (no span bears the phase)
ABSENT = {("qa-checks-row-hidden", "dw", "48f-dw"): "a span bears data-chip-phase"}
# the stored B_f mutants whose fault sits in the qa side (a gate call), by the model world that makes each
QA_WORLD_OF = {"pw-staging-without-ej": "pw-no-ej", "pw-mike-test-without-mt": "pw-no-mt"}
# the control world each qa fault world differs from by its stored inputs only
TWIN_OF = {"pw-no-ej": "ej", "pw-no-ej-removed": "removed", "pw-no-mt": "mt-edit"}
LEDGER_ORDER = [BJ_PATH, EJ_PATH, RJ_PATH, CF_PATH]  # the real ledger stores a row's inputs sorted by path
S4_ORDER = [CF_PATH, BJ_PATH, RJ_PATH, EJ_PATH]  # the staging inputs in spec order S4 (the order of the gate call's tokens)


def expect_no(problems, needle, absent=None):
    """What a fault row needs to read NO: some problem, one of them naming the fault's own reason (and none the `absent` one)."""
    assert problems, "the live path read YES: it found no problem"
    assert any(needle in p for p in problems), "no problem holds %r: %s" % (needle, problems)
    assert not (absent and any(absent in p for p in problems)), "a problem holds %r: %s" % (absent, problems)


def stored_inputs(w, stage):
    """The input paths of the newest `stage` row, in the order the ledger stored them (read from the file, never from the code
    under test)."""
    return [e["path"] for e in json.loads(w.ledger_rows(stage)[-1]["inputs"])]


@pytest.mark.parametrize("world,row", MODEL_ROWS, ids=["%s/%s" % r for r in MODEL_ROWS])
def test_selftest_the_model_control_reads_yes_on_every_claim_row(mworld, mtree, world, row):
    """@claim C-STAGE-48 self-test: the live path says YES to a correct dashboard on this world and claim row."""
    got = model_problems(mworld, mtree, None, world, row)
    assert got == [], got


@pytest.mark.parametrize("fault,world,row", FAULT_ROWS, ids=["%s/%s/%s" % r for r in FAULT_ROWS])
def test_selftest_the_model_with_one_planted_fault_reads_no_for_its_own_reason(mworld, mtree, fault, world, row):
    """@claim C-STAGE-48 self-test: the live path says NO to this planted fault, naming the reason that fault stands for."""
    got = model_problems(mworld, mtree, fault, world, row)
    expect_no(got, NEEDLES[(fault, world, row)], ABSENT.get((fault, world, row)))


REAL_CHIP_LINE = 'chip.textContent = typeof entry.text === "string" ? entry.text : phases[j] + ": not run";'


def real_tree(root, fault=False):
    """A tree of the REAL dashboard.py and the REAL starter page under <root>; `fault` plants one edit of the starter's chip line
    (a count joins the span only, never the data block). Returns the scripts folder."""
    scripts = os.path.join(str(root), "skills", "pipeline", "scripts")
    tpl = os.path.join(str(root), "skills", "pipeline", "templates")
    os.makedirs(scripts)
    os.makedirs(tpl)
    need_dashboard()
    for name in os.listdir(K.SCRIPTS):  # the scripts the real dashboard imports; never a test file
        src = os.path.join(K.SCRIPTS, name)
        if name.endswith(".py") and not name.startswith("test_") and os.path.isfile(src):
            shutil.copyfile(src, os.path.join(scripts, name))
    with open(_starter(), encoding="utf-8") as f:
        page = f.read()
    if fault:
        page = P.edit_once(page, REAL_CHIP_LINE, REAL_CHIP_LINE + ' if (entry.color === "green") { chip.textContent += " 12/12"; }')
    with open(os.path.join(tpl, "build-dashboard.html"), "w", encoding="utf-8", newline="") as f:
        f.write(page)
    return scripts


@pytest.mark.parametrize("world,row", [("fresh", "48a-grey"), ("d12", "48a"), ("fail", "48b"), ("dw", "48f-dw"), ("d12", "48f-d12")])
def test_selftest_the_real_dashboard_and_real_starter_read_yes_on_the_model_worlds(mworld, tmp_path, world, row):
    """@claim C-STAGE-48 self-test: the REAL dashboard.py and starter (copied into a temp tree) say YES on a world the model
    builds. This reads the real script run in node, so a missing node reads red."""
    ob = observe(mworld(world), "real-" + world, tree=real_tree(tmp_path / "t"))
    got = check_row(row, ob)
    assert got == [], got


def test_selftest_a_real_starter_that_adds_a_count_to_the_span_reads_no_on_row_48a(mworld, tmp_path):
    """@claim C-STAGE-48 self-test: with `chip.textContent` of the REAL starter planted to add a count, the span differs from the
    data block and the verdict reads NO for that reason (the seeded live fault of mutant span-only-count)."""
    ob = observe(mworld("d12"), "real-d12-fault", tree=real_tree(tmp_path / "t", fault=True))
    expect_no(check_row("48a", ob), "staging: span text 'passed 12/12', block text 'passed'")


def test_selftest_the_fault_tables_cover_the_thirteen_stored_mutants():
    """@claim C-STAGE-48 self-test: every mutant of the stored scenario has a model form (a planted edit, or a qa-side world)
    and every fault row has a needle, so no fault reads NO for an unnamed reason."""
    assert set(NEEDLES) == set(FAULT_ROWS)
    assert set(FAULTS) | set(QA_WORLD_OF) == set(MUTANTS) and not (set(FAULTS) & set(QA_WORLD_OF))
    assert len(MUTANTS) == 13 and len(FAULTS) == 11
    assert all(w in MODEL_WORLDS for w in QA_WORLD_OF.values())
    assert {f for f, _w, _r in FAULT_ROWS if f} == set(FAULTS)
    assert {w for f, w, _r in FAULT_ROWS if f is None} == set(TWIN_OF)
    assert set(QA_WORLD_OF.values()) <= set(TWIN_OF) and all(w in MODEL_WORLDS for w in TWIN_OF)


def test_selftest_each_qa_fault_world_differs_from_its_twin_only_in_the_stored_inputs(mworld):
    """@claim C-STAGE-48 self-test: the twin of a qa fault world reads YES on the same row and holds the same file bytes, so
    the stored inputs alone make the difference between the YES and the NO."""
    for fault, world, row in FAULT_ROWS:
        if fault is not None:
            continue
        twin = TWIN_OF[world]
        assert (twin, row) in MODEL_ROWS
        a, b = mworld(world), mworld(twin)
        for rel in (BJ_PATH, RJ_PATH, EJ_PATH, CF_PATH, MT_PATH):
            assert a.exists(rel) == b.exists(rel), rel
            assert not a.exists(rel) or a.read(rel) == b.read(rel), rel
        stage = "staging" if world.startswith("pw-no-ej") else "mike-test"
        assert stored_inputs(a, stage) != stored_inputs(b, stage)


@pytest.mark.parametrize("world,stage,want", [
    ("d12", "staging", LEDGER_ORDER),
    ("pw-no-ej", "staging", [BJ_PATH, RJ_PATH, CF_PATH]),
    ("pw-no-ej-removed", "staging", [BJ_PATH, RJ_PATH, CF_PATH]),
    ("mt-green", "mike-test", [BJ_PATH, MT_PATH, CF_PATH]),
    ("pw-no-mt", "mike-test", [BJ_PATH, CF_PATH]),
], ids=lambda v: v if isinstance(v, str) else "")
def test_selftest_the_model_worlds_store_the_inputs_the_claim_rows_need(mworld, world, stage, want):
    """@claim C-STAGE-48 self-test: the real ledger stores these inputs (sorted by path) for the newest row of the stage."""
    assert stored_inputs(mworld(world), stage) == want


def test_selftest_row_48d_iv_reads_yes_when_the_dashboard_walks_the_stored_order(mworld, mtree):
    """@claim C-STAGE-48 the doc's row 48d(iv) wants exactly one path, the first missing one in the order the ledger stores the
    inputs (sorted by path): evidence.json, not results.json. The real ledger stores the staging inputs sorted, while the gate
    call lists them CF, BJ, RJ, EJ; a dashboard that walks the stored list reads YES."""
    assert stored_inputs(mworld("d12"), "staging") == LEDGER_ORDER == sorted(S4_ORDER) != S4_ORDER
    assert [p for p in LEDGER_ORDER if p.startswith(STAGING_DIR + "/")][0] == EJ_PATH
    assert [p for p in S4_ORDER if p.startswith(STAGING_DIR + "/")][0] == RJ_PATH
    assert model_problems(mworld, mtree, None, "removed", "48d-iv") == []


def test_selftest_row_48d_iv_reads_no_on_a_dashboard_that_lists_every_missing_input(mworld, mtree):
    """@claim C-STAGE-48 row 48d(iv) can read NO live: a dashboard whose reason lists every changed or missing stored input names
    both paths, and that variant of the double still reads YES on every other claim row."""
    got = model_problems(mworld, mtree, None, "removed", "48d-iv", variant="lists-every-input")
    assert got and any("names a path besides " + EJ_PATH in p and RJ_PATH in p for p in got), got
    for world, row in MODEL_ROWS:
        if row == "48d-iv":
            continue
        got = model_problems(mworld, mtree, None, world, row, variant="lists-every-input")
        assert got == [], (world, row, got)


@pytest.mark.parametrize("label,reason,needle", [
    ("results-only", "input missing " + RJ_PATH, "does not name " + EJ_PATH),
    ("both-paths", "input missing " + EJ_PATH + "; input missing " + RJ_PATH, "names a path besides " + EJ_PATH),
    ("no-path", "inputs not parsed", "does not name " + EJ_PATH),
    ("other-slug", "input missing .truth/qa/other/staging/evidence.json", "does not name " + EJ_PATH),
    ("bare-name", "input missing evidence.json", "does not name " + EJ_PATH),
], ids=["results-only", "both-paths", "no-path", "other-slug", "bare-name"])
def test_selftest_row_48d_iv_reads_no_on_a_reason_that_does_not_name_exactly_evidence_json(mworld, mtree, label, reason, needle):
    """@claim C-STAGE-48 the row 48d(iv) check can say NO on a live observation: results.json alone, both paths, no path, the
    evidence file of another slug, and a bare file name each read red."""
    ob = observe(mworld("removed"), "model-removed", tree=mtree())
    assert check_row("48d-iv", ob) == []
    amber = dict(ob["block"]["staging"], reason=reason, text="stale: " + reason)
    bad = dict(ob, block=dict(ob["block"], staging=amber), spans=dict(ob["spans"], staging=[["amber", amber["text"]]]))
    got = check_row("48d-iv", bad)
    assert any(needle in p for p in got), got


class _FakeLedger:
    """Only the ledger call of `mgate` (a duck-typed world: this stands for the ledger process, the system boundary)."""

    def __init__(self, rc):
        self.rc = rc

    def lg(self, *args):
        return K.Res(self.rc, b"", b"")


def test_selftest_the_model_gate_helper_wants_exit_0_for_pass_and_1_for_fail():
    """@claim C-STAGE-48 self-test: `mgate` reads any other exit code as a broken premise, never as a quiet pass."""
    mgate(_FakeLedger(0), "staging", "pass", [])
    mgate(_FakeLedger(1), "staging", "fail", [])
    for rc, status in ((1, "pass"), (2, "pass"), (0, "fail"), (2, "fail")):
        with pytest.raises(AssertionError, match="MODEL premise"):
            mgate(_FakeLedger(rc), "staging", status, [])


def test_selftest_the_model_gate_helper_fails_on_a_real_ledger_refusal(tmp_path):
    """@claim C-STAGE-48 self-test: a gate call on an input file that stands nowhere makes the real ledger exit 2 and writes no row."""
    w = K.make_world(tmp_path / "w")
    with pytest.raises(AssertionError, match="MODEL premise: the ledger gate call for staging exited 2, want 0"):
        mgate(w, "staging", "pass", ["no/such/input.json"])
    assert w.count("staging") == 0


def test_selftest_a_model_edit_that_hits_nothing_or_twice_or_names_nothing_reads_as_an_error(tmp_path, monkeypatch):
    """@claim C-STAGE-48 self-test: the null target of the planted model faults: a target absent from the file, a target found
    twice and a ghost variant raise (and build nothing); a fault name no table holds raises too, never a quiet control."""
    monkeypatch.setitem(FAULTS, "ghost", ("dash", "text that stands nowhere in the double", "x"))
    monkeypatch.setitem(FAULTS, "twice", ("dash", "return", "x"))
    monkeypatch.setitem(VARIANTS, "ghost-variant", ("page", "text that stands nowhere in the page", "x"))
    for i, (fault, variant) in enumerate((("ghost", None), ("twice", None), (None, "ghost-variant"))):
        with pytest.raises(P.NullTarget):
            build_model(tmp_path / ("t%d" % i), fault, variant)
        assert not (tmp_path / ("t%d" % i)).exists()
    with pytest.raises(KeyError):
        build_model(tmp_path / "k", "no-such-fault")


def test_selftest_the_model_builder_writes_the_control_files_and_a_fault_changes_one_file(tmp_path):
    """@claim C-STAGE-48 self-test: the control tree holds the double and the starter page as written; a fault of the double
    changes dashboard.py only, a fault of the page changes the starter page only."""
    def both(tree):
        return Path(tree, "dashboard.py").read_text(encoding="utf-8"), Path(_starter(tree)).read_text(encoding="utf-8")
    assert both(build_model(tmp_path / "c")) == (MODEL_DASH, MODEL_PAGE)
    d, p = both(build_model(tmp_path / "d", "skip-rehash"))
    assert d != MODEL_DASH and p == MODEL_PAGE
    d, p = both(build_model(tmp_path / "p", "span-only-count"))
    assert d == MODEL_DASH and p != MODEL_PAGE
    d, p = both(build_model(tmp_path / "v", variant="lists-every-input"))
    assert d != MODEL_DASH and p == MODEL_PAGE


@pytest.mark.parametrize("table,name", [("FAULTS", n) for n in sorted(FAULTS)] + [("VARIANTS", n) for n in sorted(VARIANTS)],
                         ids=lambda v: v)
def test_selftest_each_planted_model_edit_hits_its_target_once_and_the_double_still_compiles(table, name):
    """@claim C-STAGE-48 self-test: the target text of each planted model edit occurs once in its file; the edited double compiles."""
    which, old, new = (FAULTS if table == "FAULTS" else VARIANTS)[name]
    base = {"dash": MODEL_DASH, "page": MODEL_PAGE}[which]
    assert base.count(old) == 1 and new != old
    edited = P.edit_once(base, old, new)
    assert edited != base
    if which == "dash":
        compile(edited, "dashboard.py", "exec")


def test_selftest_a_verdict_that_accepts_everything_reads_yes_on_every_planted_fault_so_the_fault_rows_fail(mworld, mtree, monkeypatch):
    """@claim C-STAGE-48 self-test (null oracle of the live path): with the verdict swapped for an accept-all, each planted fault
    reads YES, and the check the fault rows use refuses that reading."""
    monkeypatch.setitem(globals(), "judge_chips", lambda exp, obs: [])
    for fault, world, row in FAULT_ROWS:
        got = model_problems(mworld, mtree, fault, world, row)
        assert got == [], (fault, world, row, got)
        with pytest.raises(AssertionError):
            expect_no(got, NEEDLES[(fault, world, row)])


def test_selftest_a_verdict_that_refuses_everything_reads_red_on_the_control_rows(mworld, mtree, monkeypatch):
    """@claim C-STAGE-48 self-test: with the verdict swapped for a refuse-all, the control reads NO on a good world, so the
    control rows can fail."""
    monkeypatch.setitem(globals(), "judge_chips", lambda exp, obs: ["refuses everything"])
    for world, row in (("fresh", "48a-grey"), ("d12", "48a"), ("mt-red", "48e-red"), ("dw", "48f-dw")):
        assert model_problems(mworld, mtree, None, world, row) == ["%s: refuses everything" % row]


def test_selftest_expect_no_refuses_a_reading_without_the_needle_or_with_the_absent_word():
    """@claim C-STAGE-48 self-test: the helper of the fault rows says NO to an empty list, a list without the needle and a list
    holding the word that must stay out."""
    expect_no(["a: x holds N"], "holds N")
    for problems, needle, absent in (([], "x", None), (["a: other"], "holds N", None), (["a: holds N and Z"], "holds N", "Z")):
        with pytest.raises(AssertionError):
            expect_no(problems, needle, absent)


# =========================================================================================================
# Offline checks of the stored rows (read GREEN today, no dashboard needed): the doc guards, the seven offline properties over the stored
# fixture, the reason each stored bad reads red, and the verdict's own table with planted faults of the verdict.
# =========================================================================================================
# ---------------------------------------------------------------------------------------------------------
# Doc guards. Every literal this lane pins sits in claim 48 of the claims doc. A doc that drops or rewords one makes the lane
# stale, and the guard below reads red until the lane follows the doc (a stale oracle never reads green).
# ---------------------------------------------------------------------------------------------------------
CLAIMS = sorted(SCEN)
ROW_LETTERS = ["48a", "48b", "48c", "48d", "48e", "48f", "48g"]
DOC_LITERALS = [
    "`green` with state `passed` when the latest row of the stage passed on the inputs now on disk",
    "`amber` with state `stale` when a stored input changed or went missing",
    "`red` with state `failed` when the latest row failed",
    "`grey` with state `not run` when no row exists",
    "A chip's `text` holds the state word, plus `: <reason>` for `stale` only, and never a count: no digit, no word `blocked`, "
    "`false_positive` or `same-set`, no `=`.",
    "The `mike-test` chip reads `grey` while no `mike-test` row exists, so a red `staging` leaves it grey and nothing on the page "
    "names a check.",
    "The data block and the rendered page agree on both chips: the starter page holds no chip span in its bytes (its inline script "
    "builds each span from the data block)",
    "The stages `qa-checks` and `qa-checks-inspection` color no chip: their names appear in `other_rows` and in the rendered "
    "`#other-rows` text while a row of that stage exists, and nowhere on the rendered page while none exists (`#other-rows` then "
    "reads `none`).",
    "text(chip) ∈ {`passed`, `failed`, `not run`} ∪ {`stale`, `stale: ` + a reason}; no digit in text.",
    "both exist at base `5271499`. With either absent each row reads red with `no_dashboard`, never a skip.",
    "run `python3 -I <S>/dashboard.py --repo R --page docs/design/build-dashboard.html --slug acme` (60 s); it exits 0 and prints "
    "JSON with `\"ok\": true`.",
    "<script type=\"application/json\" id=\"build-data\">",
    "<!-- build-dashboard:data:begin -->",
    "<!-- build-dashboard:data:end -->",
    "the entry `phases[p]` (keys `color`, `state`, `reason`, `text`) of slug `acme` in `slugs`",
    "run the page copy's inline script over its own data block under the DOM double (the `run_node` and `find_id` route of "
    "`test_build_dashboard_page.py`) and read the `span` with class `chip` and `data-chip-phase` = p inside `#slug-table`; its "
    "`data-status` must equal `color` and its text content must equal `text`. `#other-rows` is read the same way (its text content).",
    "The BR mode `redeploy` (§0.3) reads `abcdef1999999999` and pairs with `--commit abcdef1`.",
    "D12 = G1 with CF = CHECKS_12 (spec lines filled): twelve checks, all passing at staging.",
    "- 48a D12 → `staging`: `green`, `passed`, `text` exactly `passed`; `mike-test`: `grey`, `not run`, `text` exactly `not run`; "
    "both rendered spans agree with the data block.",
    "The REPO recipe before any qa call → `staging` `grey`, `not run`.",
    "the string `QA-ACME-` stands nowhere in the page bytes, data block included, nor in the rendered text of `#slug-table` and "
    "`#other-rows`.",
    "then `QC --build --commit abcdef1` with BR mode redeploy (BJ's build_id becomes `abcdef1999999999`; FH and DV stay)",
    "its `reason` names `.truth/qa/acme/build.json`. Control: the same build with BR mode ok (same bytes, C-STAGE-15) leaves "
    "`staging` `green`.",
    "(i) CF's one-line reword (§0.2) → `amber`, `reason` names `docs/qa/acme-checks.toml`",
    "(ii) one byte appended to RJ → `amber`, names `.truth/qa/acme/staging/results.json`",
    "(iii) one byte appended to EJ → `amber`, names `.truth/qa/acme/staging/evidence.json`",
    "(iv) the folder `D/staging/` removed (a clone with no evidence) → `amber`, `reason` names exactly one path, the first missing "
    "one in the order the ledger stores the inputs (sorted by path, S4) and the dashboard walks them, "
    "`.truth/qa/acme/staging/evidence.json`, and not `.truth/qa/acme/staging/results.json`: both are gone, and `evidence.json` "
    "sorts before `results.json`. Every `text` starts with `stale`.",
    "(48d (iii) stays green; (iv) names `results.json`)",
    "One byte appended to MT → `mike-test`: `amber`, `reason` names `.truth/qa/acme/mike-test.jsonl`; `staging` stays `green`.",
    "PICK(QA-ACME-02, fail)",
    "(a red `mike-test` row) → `mike-test`: `red`, `failed`, `text` `failed`.",
    "the rendered `#other-rows` text names both words (the script joins the list with `, `); no rendered span bears "
    "`data-chip-phase` `qa-checks` or `qa-checks-inspection`.",
    "D12 (no qa-checks rows) → `other_rows` holds neither word and the rendered `#other-rows` text reads `none`, so the rendered "
    "page names neither.",
    "fake driver blocked-02 (ring 1 prints `blocked QA-ACME-02`; `staging` `red`, `text` `failed`)",
    "FP then the fake driver all-ran and GM (a false positive; `mike-test` `red`, `text` `failed`)",
    "matches `^stale(: .+)?$`; it holds no digit, no `blocked`, `false_positive` or `same-set`, and no `=`.",
    "include all four: green/passed, amber/stale, red/failed, grey/not run.",
    "Red-today pair: 48a.",
]
S4_LINE = "the staging inputs in spec order, the order of the gate call's `--input` tokens: CF, BJ, RJ, EJ. The ledger stores them sorted by path"
MUTANT_PHRASE = {
    "text-count-passed": "`passed 12/12`", "text-count-failed": "`failed 1`", "text-blocked-count": "`blocked 1`",
    "text-false-positive": "`false_positive 1`", "skip-rehash": "skips the input re-hash",
    "mike-test-from-staging": "colors `mike-test` from `staging`", "span-only-count": "only in the rendered span, not in the data block",
    "qa-checks-chip": "lists `qa-checks` as a chip", "qa-checks-row-hidden": "hides a `qa-checks` row",
    "report-false-positive": "prints `false_positive`", "pw-staging-without-ej": "leaves out `--input EJ`",
    "pw-mike-test-without-mt": "without `--input MT`",
    "b_o-count-12": "(`passed 12`)",
}


def doc_text():
    with open(K.CLAIMS_DOC, encoding="utf-8") as fp:
        return fp.read()


def c48_section(text=None):
    """Claim 48 of the doc: from its heading to the closing rule."""
    text = doc_text() if text is None else text
    head = "#### C-STAGE-48 · "
    assert text.count(head) == 1, "the doc holds %d headings that start %r" % (text.count(head), head)
    i = text.index(head)
    j = text.find("\n---\n", i)
    assert j > i, "claim 48 has no closing rule in the doc"
    return text[i:j]


def s4_present(text):
    """The doc defines the staging input order S4 (call order CF, BJ, RJ, EJ; stored sorted by path)."""
    return S4_LINE in text


def doc_missing(section, literals=None):
    return [lit for lit in (DOC_LITERALS if literals is None else literals) if lit not in section]


def test_the_claims_doc_holds_every_literal_the_lane_pins_for_claim_48():
    """@claim C-STAGE-48 the states, the text rule, DASHRUN, the data markers, the span markup, rows 48a-48g, the B_f and B_o
    phrases and the S4 order the lane's oracle copies all stand in the doc, so a reworded doc reads red here."""
    sec = c48_section()
    assert doc_missing(sec) == []
    assert s4_present(doc_text()), "the doc no longer defines S4 as call order CF, BJ, RJ, EJ, stored sorted by path"


def test_the_doc_guard_reads_red_when_a_pinned_literal_is_cut_out_or_reworded():
    """@claim C-STAGE-48 the guard can say NO: claim 48 with any one pinned literal removed, or with its last character
    changed, reads as missing that literal."""
    sec = c48_section()
    for lit in DOC_LITERALS:
        assert lit in sec
        assert lit in doc_missing(sec.replace(lit, ""))
        assert lit in doc_missing(sec.replace(lit, lit[:-1] + "#"))
    assert not s4_present(doc_text().replace(S4_LINE, ""))
    assert not s4_present(doc_text().replace(S4_LINE, S4_LINE[:-1] + "#"))


def test_the_doc_lists_rows_48a_to_48g_and_the_lane_stores_every_one():
    """@claim C-STAGE-48 the doc's check list names rows 48a-48g, and the stored rows cover each letter."""
    assert re.findall(r"^- (48[a-z]) ", c48_section(), re.M) == ROW_LETTERS
    have = {r["name"][:3] for r in P.load(CLAIM, LANE)["rows"]}
    assert have == set(ROW_LETTERS), "stored row letters %r, doc letters %r" % (sorted(have), ROW_LETTERS)


def test_the_doc_names_the_thirteen_mutants_the_lane_stores():
    """@claim C-STAGE-48 the B_f and B_o paragraphs of the doc name the thirteen mutants the lane keeps (11 dashboard faults,
    2 qa-side worlds), each by a phrase of the doc."""
    sec = c48_section()
    i, j = sec.index("**B_f.**"), sec.index("**Tautology notes.**")
    mutant_text = sec[i:j]
    assert len(MUTANTS) == 13 and len(set(MUTANTS)) == 13
    assert sorted(MUTANT_PHRASE) == sorted(MUTANTS)
    for name, phrase in sorted(MUTANT_PHRASE.items()):
        assert phrase in mutant_text, "the doc no longer names %s by %r" % (name, phrase)


def test_the_state_table_and_the_chip_names_equal_the_doc_literals():
    """@claim C-STAGE-48 STATE_OF, CHIPS and OTHER of the lane hold the doc's pairs (green/passed, amber/stale, red/failed,
    grey/not run), the two chip phases and the two qa stages."""
    assert STATE_OF == {"green": "passed", "amber": "stale", "red": "failed", "grey": "not run"}
    assert CHIPS == ("staging", "mike-test") and OTHER == ("qa-checks", "qa-checks-inspection")
    assert FORBIDDEN == ("blocked", "false_positive", "same-set", "=") and FIELDS == ("color", "state", "reason", "text")


# ---------------------------------------------------------------------------------------------------------
# The seven offline properties over the stored fixture (the mirror of `qa_proof.offline_tests` with the lane's own verdict,
# since the shared one reads only the shared expectation keys).
# ---------------------------------------------------------------------------------------------------------
claim_par = pytest.mark.parametrize("claim", CLAIMS)


@claim_par
def test_the_verdict_says_no_on_every_stored_mutant_of_claim_48(claim):
    """@claim C-STAGE-48 offline: every stored good observation reads clean and every stored bad one (the modelled effect of
    a mutant) reads red, with a good one per row and a bad one per doc mutant at least."""
    scen = P.load(claim, LANE)
    gs, bs = P.can_say_no(scen, judge_chips)
    assert gs >= len(scen["rows"]) and bs >= len(MUTANTS), (gs, bs)


@claim_par
def test_a_verdict_that_refuses_everything_reads_red_on_the_goods_of_claim_48(claim):
    """@claim C-STAGE-48 the YES side can fail too: a verdict that finds a problem in every observation reads red on the
    stored good ones."""
    with pytest.raises(AssertionError) as ei:
        P.can_say_no(P.load(claim, LANE), lambda exp, obs: ["refuses"])
    assert "good observation refused" in str(ei.value)


@claim_par
def test_every_mutant_the_doc_names_has_a_stored_sample_for_claim_48(claim):
    """@claim C-STAGE-48 each of the thirteen doc mutants has a stored bad observation, and the file lists exactly those."""
    scen = P.load(claim, LANE)
    P.mutants_covered(scen)
    assert scen["mutants"] == MUTANTS


@claim_par
def test_a_verdict_that_accepts_everything_reads_red_for_claim_48(claim):
    """@claim C-STAGE-48 the null oracle: a verdict swapped for an accept-all reads red on the stored bad observations."""
    assert P.null_oracle_red(P.load(claim, LANE)), "a verdict that accepts everything read green for " + claim


@claim_par
def test_a_patch_that_hits_nothing_reads_as_an_error_for_claim_48(claim):
    """@claim C-STAGE-48 the null target: the shared patch engine raises on a patch that hits nothing, and every stored edit
    of this lane hits once (this lane stores no check-file or spec edit: its planted faults sit in the MODEL tests below)."""
    assert P.null_target_reads_error()
    assert P.ops_hit_once(P.load(claim, LANE), {"cf": K.checks_text(), "sp": K.SPEC_A}) == 0


@claim_par
def test_the_stored_fixture_equals_the_scenario_for_claim_48(claim):
    """@claim C-STAGE-48 the stored file equals the bytes the lane's scenario generates now (run the lane with --regen)."""
    P.fx_current(claim, LANE, SCEN[claim])


@claim_par
def test_no_machine_path_stands_in_the_fixture_or_the_lane_file_for_claim_48(claim):
    """@claim C-STAGE-48 no string of the fixture, and no line of this file, names a path of the machine it runs on."""
    assert P.no_abs_path(P.load(claim, LANE)) == []
    starts, inside = P.machine_prefixes()
    with open(__file__, encoding="utf-8") as fp:
        src = fp.read()
    assert [p for p in starts + inside if p in src] == []


def test_every_sample_patch_reads_red_for_claim_48():
    """@claim C-STAGE-48 SAMPLE_PATCHES (one per stored bad observation) equals the stored one, covers the claim, and reads red."""
    sp = P.sample_patches({c: P.load(c, LANE) for c in CLAIMS})
    assert sp and len({x["claim"] for x in sp}) == len(CLAIMS) and SAMPLE_PATCHES == sp
    for x in sp:
        assert judge_chips(x["exp"], x["obs"]), "sample patch %s/%s/%s reads green" % (x["claim"], x["row"], x["mutant"])


# ---------------------------------------------------------------------------------------------------------
# The reason each stored bad reads red (R17: the needles are the claim's own wording; none comes from the code under test).
# ---------------------------------------------------------------------------------------------------------
_ENTRY = "the data-block entry is missing or lacks one of"
_NO_STATE = "is no state word and not the stale form"
WHY = {
    ("48a", "text-count-passed"): "staging: text 'passed 12/12' holds a digit",
    ("48a", "b_o-count-12"): "staging: text 'passed 12' holds a digit",
    ("48a", "span-only-count"): "staging: span text 'passed 12/12', block text 'passed'",
    ("48a", "mech-mike-test-colored"): "mike-test: color 'green', want 'grey'",
    ("48a", "mech-empty-text"): "staging: the chip text is missing or empty",
    ("48a", "mech-span-color-differs"): "staging: span data-status 'amber', block color 'green'",
    ("48a", "mech-no-span"): "staging: the page paints no chip span",
    ("48a", "mech-block-entry-missing"): "staging: " + _ENTRY,
    ("48a", "mech-block-key-missing"): "staging: " + _ENTRY,
    ("48a-grey", "mech-fresh-reads-green"): "staging: color 'green', want 'grey'",
    ("48a-grey", "mech-fresh-text-empty"): "staging: the chip text is missing or empty",
    ("48b", "text-count-failed"): "staging: text 'failed 1' holds a digit",
    ("48b", "text-blocked-count"): "staging: text 'blocked 1' holds 'blocked'",
    ("48b", "mike-test-from-staging"): "mike-test: color 'red', want 'grey'",
    ("48b", "mech-names-a-check"): "the page names a check (the string QA-ACME-)",
    ("48c-control", "mech-amber-on-same-bytes"): "staging: color 'amber', want 'green'",
    ("48c", "skip-rehash"): "staging: color 'green', want 'amber'",
    ("48c", "mech-reason-names-other-path"): "does not name " + BJ_PATH,
    ("48c", "mech-reason-empty"): "staging: reason None does not name " + BJ_PATH,
    ("48c", "mech-amber-text-not-stale"): "amber text 'failed: input changed " + BJ_PATH + "' does not start with 'stale'",
    ("48c", "mech-amber-state-passed"): "staging: state 'passed', want 'stale'",
    ("48d-i", "skip-rehash"): "staging: color 'green', want 'amber'",
    ("48d-i", "mech-parse-failure-amber"): "staging: reason 'inputs not parsed' does not name " + CF_PATH,
    ("48d-ii", "skip-rehash"): "staging: color 'green', want 'amber'",
    ("48d-ii", "mech-parse-failure-amber"): "staging: reason 'inputs not parsed' does not name " + RJ_PATH,
    ("48d-iii", "skip-rehash"): "staging: color 'green', want 'amber'",
    ("48d-iii", "pw-staging-without-ej"): "staging: color 'green', want 'amber'",
    ("48d-iii", "mech-parse-failure-amber"): "staging: reason 'inputs not parsed' does not name " + EJ_PATH,
    ("48d-iv", "skip-rehash"): "staging: color 'green', want 'amber'",
    ("48d-iv", "pw-staging-without-ej"): "staging: reason 'input missing " + RJ_PATH + "' does not name " + EJ_PATH,
    ("48d-iv", "mech-reason-names-both-paths"): "names a path besides " + EJ_PATH + ": ['" + RJ_PATH + "']",
    ("48d-iv", "mech-reason-names-no-path"): "staging: reason 'inputs not parsed' does not name " + EJ_PATH,
    ("48d-iv", "mech-reason-names-other-path"): "staging: reason 'input missing " + CF_PATH + "' does not name " + EJ_PATH,
    ("48d-iv", "mech-reason-names-other-slug"): "does not name " + EJ_PATH,
    ("48d-iv", "mech-reason-empty"): "staging: reason None does not name " + EJ_PATH,
    ("48e-green", "mech-mike-test-not-run"): "mike-test: color 'grey', want 'green'",
    ("48e-green", "mech-staging-grey"): "staging: color 'grey', want 'green'",
    ("48e-mt", "pw-mike-test-without-mt"): "mike-test: color 'green', want 'amber'",
    ("48e-mt", "mech-staging-follows-mt"): "staging: color 'amber', want 'green'",
    ("48e-red", "mech-fail-reads-green"): "mike-test: color 'green', want 'red'",
    ("48e-red", "text-count-failed"): "mike-test: text 'failed 1' holds a digit",
    ("48f-dw", "qa-checks-chip"): "a span bears data-chip-phase 'qa-checks'",
    ("48f-dw", "qa-checks-row-hidden"): "other_rows lacks 'qa-checks'",
    ("48f-dw", "mech-qa-checks-inspection-chip"): "a span bears data-chip-phase 'qa-checks-inspection'",
    ("48f-dw", "mech-staging-in-other-rows"): "other_rows holds 'staging'",
    ("48f-dw", "mech-words-missing-from-page"): "the rendered #other-rows lacks 'qa-checks' (it reads 'none')",
    ("48f-dw", "mech-rendered-list-lacks-one-word"): "the rendered #other-rows lacks 'qa-checks-inspection' (it reads 'qa-checks')",
    ("48f-dw", "mech-other-rows-missing"): "other_rows is not a list: None",
    ("48f-d12", "mech-phantom-qa-row"): "other_rows holds 'qa-checks'",
    ("48f-d12", "mech-phantom-qa-inspection-word"): "the rendered #other-rows names 'qa-checks-inspection'",
    ("48f-d12", "mech-other-rows-reads-empty-not-none"): "the rendered #other-rows reads '', want 'none'",
    ("48f-d12", "mech-other-rows-missing-from-the-page"): "the rendered #other-rows reads None, want 'none'",
    ("48g-blocked", "text-blocked-count"): "staging: text 'blocked 1' holds 'blocked'",
    ("48g-blocked", "text-blocked-line"): "staging: text 'failed: blocked QA-ACME-02' holds 'blocked'",
    ("48g-fp", "report-false-positive"): "mike-test: text 'false_positive 1' holds 'false_positive'",
    ("48g-fp", "text-false-positive"): "mike-test: text 'failed false_positive' holds 'false_positive'",
    ("48g", "text-count-passed"): "green/staging: text 'passed 12/12' holds a digit",
    ("48g", "text-count-failed"): "red/staging: text 'failed 1' holds a digit",
    ("48g", "text-blocked-count"): "blocked/staging: text 'blocked 1' holds 'blocked'",
    ("48g", "text-false-positive"): "fp/mike-test: text 'false_positive 1' holds 'false_positive'",
    ("48g", "span-only-count"): "green/staging: span text 'passed 12/12', block text 'passed'",
    ("48g", "mech-text-same-set"): "red/staging: text 'failed same-set' holds 'same-set'",
    ("48g", "mech-text-equals"): "green/staging: text 'passed=ok' holds '='",
    ("48g", "mech-constant-staging"): "staging never reads amber/stale over the run",
    ("48g", "mech-no-grey-staging"): "staging never reads grey/not run over the run",
}


def test_every_stored_bad_reads_red_for_its_own_reason_for_claim_48():
    """@claim C-STAGE-48 offline: each stored bad observation reads red for the reason its mutant names (the needle of WHY),
    never by accident, and WHY lists exactly the stored bad observations."""
    pairs = {}
    for r in P.load(CLAIM, LANE)["rows"]:
        for b in r["bad"]:
            key = (r["name"], b["mutant"])
            assert key not in pairs, "stored bad %r appears twice" % (key,)
            pairs[key] = (r["exp"], b["obs"])
    assert not (set(pairs) - set(WHY)), "stored bad observations with no reason: %r" % sorted(set(pairs) - set(WHY))
    assert not (set(WHY) - set(pairs)), "reasons with no stored bad observation: %r" % sorted(set(WHY) - set(pairs))
    for key, (exp, obs) in sorted(pairs.items()):
        got = judge_chips(exp, obs)
        assert len(WHY[key]) > 12
        assert any(WHY[key] in p for p in got), "row %s, mutant %s reads red for another reason: %r (want %r)" % (
            key[0], key[1], got, WHY[key])


# ---------------------------------------------------------------------------------------------------------
# The verdict's own branches. The stored rows leave some branches of `judge_chips` and `text_problems` untouched, so a table of
# NO and YES cases (each with the problem text it must name) covers the rest. A planted fault in each guard of the verdict must turn
# at least one stored row or table case red (R18 applied to the verdict itself, run in memory: no dashboard needed).
# ---------------------------------------------------------------------------------------------------------
EXP_RED = {"chips": {"staging": {"color": "red"}}}
EXP_AMB = {"chips": {"staging": {"color": "amber"}}}
EXP_AMB_BJ = {"chips": {"staging": {"color": "amber", "reason_has": BJ_PATH}}}
EXP_AMB_ONE = {"chips": {"staging": {"color": "amber", "reason_only": EJ_PATH}}}
EXP_PAIR = {"chips": {"staging": {"color": "green"}, "mike-test": {"color": "grey"}}}
ENTRY_PROBLEM = "staging: the data-block entry is missing or lacks one of"
NO_SPAN = "staging: the page paints no chip span"


def amber_obs(reason, **kw):
    return mk_obs(stg=("amber", reason), **kw)


def x_chip(phase, color, text=None, state=None, spans=None, case="x"):
    """One entry of the chip list the 48g row reads (the keys of the cross-case observation)."""
    t = STATE_OF.get(color, "") if text is None else text
    return {"case": case, "phase": phase, "color": color, "state": STATE_OF.get(color) if state is None else state,
            "text": t, "spans": [t] if spans is None else spans}


def _branch_cases():
    green, red = mk_obs(), mk_obs(stg=("red", None))
    chg, mis = (lambda p: "input changed " + p), (lambda p: "input missing " + p)
    txt = lambda ph, text, base: edit(base, set_text(ph, text))
    no_key = lambda ob, key: {k: v for k, v in ob.items() if k != key}
    cases = []

    def case(label, exp, obs, needle=None):
        cases.append((label, exp, obs, needle))

    # the entry of the data block
    case("entry-whole", EXP_PAIR, green)
    case("entry-not-a-dict", EXP_PAIR, edit(green, lambda o: o["block"].update(staging="passed")), ENTRY_PROBLEM)
    case("entry-lacks-text", EXP_PAIR, edit(green, lambda o: o["block"]["staging"].pop("text")), ENTRY_PROBLEM)
    case("entry-lacks-color", EXP_PAIR, edit(green, lambda o: o["block"]["staging"].pop("color")), ENTRY_PROBLEM)
    case("block-absent", EXP_PAIR, no_key(green, "block"), ENTRY_PROBLEM)
    # color and state
    case("color-got-green-want-red", EXP_RED, green, "staging: color 'green', want 'red'")
    case("state-off-alone", EXP_PAIR, edit(green, lambda o: o["block"]["staging"].update(state="failed")),
         "staging: state 'failed', want 'passed'")
    # the text rule
    case("text-none", EXP_PAIR, edit(green, lambda o: o["block"]["staging"].update(text=None)),
         "staging: the chip text is missing or empty")
    case("text-int", EXP_PAIR, edit(green, lambda o: o["block"]["staging"].update(text=7)),
         "staging: the chip text is missing or empty")
    case("text-unknown-word", EXP_RED, txt("staging", "done", red), "staging: text 'done' is no state word and not the stale form")
    case("text-capitalized", EXP_PAIR, txt("staging", "Passed", green),
         "staging: text 'Passed' is no state word and not the stale form")
    case("text-stale-colon-only", EXP_AMB, txt("staging", "stale:", amber_obs("x")),
         "staging: text 'stale:' is no state word and not the stale form")
    case("text-stale-colon-space-only", EXP_AMB, txt("staging", "stale: ", amber_obs("x")),
         "staging: text 'stale: ' is no state word and not the stale form")
    case("text-stale-prefix-word", EXP_AMB, txt("staging", "staleness", amber_obs("x")),
         "staging: text 'staleness' is no state word and not the stale form")
    case("text-wrong-state-word", EXP_RED, txt("staging", "passed", red), "staging: text 'passed', want exactly 'failed'")
    case("text-digit-nine-and-zero", EXP_RED, txt("staging", "failed 09", red), "staging: text 'failed 09' holds a digit")
    case("stale-reason-holds-a-digit", EXP_AMB, txt("staging", "stale: 3 inputs changed", amber_obs("3 inputs changed")),
         "staging: text 'stale: 3 inputs changed' holds a digit")
    case("stale-with-a-reason-yes", EXP_AMB_BJ, amber_obs(chg(BJ_PATH)))
    case("stale-bare-yes", EXP_AMB, amber_obs(None))
    # the reason of an amber chip
    case("reason-names-another-path", EXP_AMB_BJ, amber_obs(chg(CF_PATH)),
         "staging: reason %r does not name %s" % (chg(CF_PATH), BJ_PATH))
    case("reason-one-results-only", EXP_AMB_ONE, amber_obs(mis(RJ_PATH)), "staging: reason %r does not name %s" % (mis(RJ_PATH), EJ_PATH))
    case("reason-one-both-paths", EXP_AMB_ONE, amber_obs(mis(EJ_PATH) + "; " + mis(RJ_PATH)), "names a path besides " + EJ_PATH)
    case("reason-one-no-path", EXP_AMB_ONE, amber_obs("inputs not parsed"), "does not name " + EJ_PATH)
    case("reason-one-empty", EXP_AMB_ONE, amber_obs(None), "does not name " + EJ_PATH)
    case("reason-one-other-slug", EXP_AMB_ONE, amber_obs(mis(".truth/qa/other/staging/evidence.json")), "does not name " + EJ_PATH)
    case("reason-one-plus-other-slug", EXP_AMB_ONE, amber_obs(mis(EJ_PATH) + " " + mis(".truth/qa/other/staging/evidence.json")),
         "names a path besides " + EJ_PATH)
    case("reason-one-plus-folder", EXP_AMB_ONE, amber_obs(mis(EJ_PATH) + " " + STAGING_DIR + "/"), "names a path besides " + EJ_PATH)
    case("reason-one-plus-bare-file", EXP_AMB_ONE, amber_obs(mis(EJ_PATH) + " results.json"), "names a path besides " + EJ_PATH)
    case("reason-one-file-yes", EXP_AMB_ONE, amber_obs(mis(EJ_PATH)))
    case("reason-one-changed-yes", EXP_AMB_ONE, amber_obs(chg(EJ_PATH)))
    case("reason-one-bare-name", EXP_AMB_ONE, amber_obs("input missing evidence.json"), "does not name " + EJ_PATH)
    # the span of the page
    case("spans-key-absent", EXP_PAIR, edit(green, lambda o: o["spans"].pop("staging")), NO_SPAN)
    case("spans-absent", EXP_PAIR, no_key(green, "spans"), NO_SPAN)
    case("second-span-wrong-color", EXP_PAIR,
         edit(green, lambda o: o["spans"].update(staging=[["green", "passed"], ["red", "passed"]])),
         "staging: span data-status 'red', block color 'green'")
    case("second-span-wrong-text", EXP_PAIR,
         edit(green, lambda o: o["spans"].update(staging=[["green", "passed"], ["green", "passed 2"]])),
         "staging: span text 'passed 2', block text 'passed'")
    case("two-agreeing-spans-yes", EXP_PAIR,
         edit(green, lambda o: o["spans"].update(staging=[["green", "passed"], ["green", "passed"]])))
    # no check id on the page
    case("qa-id-seen-and-forbidden", {"no_qa_id": True}, mk_obs(qa_id=True), "the page names a check (the string QA-ACME-)")
    case("qa-id-absent-yes", {"no_qa_id": True}, green)
    case("qa-id-seen-but-unasked-yes", EXP_PAIR, mk_obs(qa_id=True))
    # other_rows and the page words
    case("rows-none-and-lacks-asked", {"other_lacks": ["qa-checks"]}, edit(green, lambda o: o.update(other_rows=None)),
         "other_rows is not a list: None")
    case("rows-a-string", {"other_has": ["qa-checks"]}, edit(green, lambda o: o.update(other_rows="qa-checks")),
         "other_rows is not a list: 'qa-checks'")
    case("rows-none-and-unasked-yes", EXP_PAIR, edit(green, lambda o: o.update(other_rows=None)))
    case("rows-whole-yes", {"other_has": list(OTHER), "other_lacks": list(CHIPS)}, mk_obs(other=OTHER))
    case("words-absent-and-asked", {"words_has": ["qa-checks"]}, no_key(green, "words"),
         "the rendered #other-rows lacks 'qa-checks' (it reads 'none')")
    case("words-absent-and-lacks-yes", {"words_lacks": list(OTHER)}, no_key(green, "words"))
    case("chip-phases-absent-yes", {"no_chip_for": list(OTHER)}, no_key(green, "chip_phases"))
    # the cross-case list (rows 48g)
    case("form-no-chips", {"form_all": True}, {"chips": []}, "no chip observed")
    case("form-chips-key-absent", {"all_four": ["staging"]}, {}, "no chip observed")
    case("chip-state-off-color", {"form_all": True}, {"chips": [x_chip("staging", "green", state="failed")]},
         "x/staging: state 'failed' does not match color 'green'")
    case("chip-color-unknown", {"form_all": True}, {"chips": [x_chip("staging", "pink", text="passed", state="passed")]},
         "x/staging: state 'passed' does not match color 'pink'")
    case("chip-text-holds-a-digit", {"form_all": True}, {"chips": [x_chip("staging", "green", text="passed 12")]},
         "x/staging: text 'passed 12' holds a digit")
    case("chip-span-holds-a-digit", {"form_all": True}, {"chips": [x_chip("staging", "green", text="passed 12")]},
         "x/staging span: text 'passed 12' holds a digit")
    case("chip-second-span-differs", {"form_all": True}, {"chips": [x_chip("staging", "green", spans=["passed", "failed"])]},
         "x/staging: span text 'failed', block text 'passed'")
    case("chip-whole-yes", {"form_all": True}, {"chips": [x_chip("staging", "green"), x_chip("mike-test", "grey")]})
    case("all-four-wrong-phase", {"all_four": ["staging"]}, {"chips": [x_chip("mike-test", c) for c in STATE_OF]},
         "staging never reads green/passed over the run")
    case("all-four-whole-yes", {"all_four": ["staging"]}, {"chips": [x_chip("staging", c) for c in STATE_OF]})
    return cases


BRANCH = _branch_cases()


def judged_wrong(judge, cases):
    """Labels of the cases a verdict reads wrong: a NO case it accepts or answers for another reason, a YES case it refuses, and
    any case it crashes on."""
    wrong = []
    for label, exp, obs, needle in cases:
        try:
            got = judge(exp, obs)
        except Exception as e:
            wrong.append("%s (raised %s)" % (label, type(e).__name__))
            continue
        if needle is None and got:
            wrong.append("%s (refused: %s)" % (label, got[0]))
        elif needle is not None and not any(needle in p for p in got):
            wrong.append("%s (no problem holds %r)" % (label, needle))
    return wrong


def stored_cases():
    """Every stored row as cases: its good observations read clean, each bad one reads red for the reason WHY names."""
    out = []
    for r in SCEN[CLAIM]["rows"]:
        for i, g in enumerate(r["good"]):
            out.append(("%s/good-%d" % (r["name"], i), r["exp"], g["obs"], None))
        for b in r["bad"]:
            out.append(("%s/%s" % (r["name"], b["mutant"]), r["exp"], b["obs"], WHY[(r["name"], b["mutant"])]))
    return out


def planted_ns(*edits):
    """A copy of this module's names where each listed function holds its source with one planted edit (old None keeps the source
    as written), so the copies call each other and not the originals. A target found other than once raises NullTarget."""
    ns = dict(globals())
    for fn, old, new in edits:
        src = inspect.getsource(fn)
        if old is not None:
            src = P.edit_once(src, old, new)
        exec(compile(src, "<planted %s>" % fn.__name__, "exec"), ns)
    return ns


def test_the_verdict_reads_every_branch_case_right_for_claim_48():
    """@claim C-STAGE-48 offline: the verdict names the right problem on every NO case of the table and reads every YES case
    clean, on the table and on the stored rows (the table holds one case per branch the stored rows leave out)."""
    labels = [c[0] for c in BRANCH]
    assert len(labels) == len(set(labels))
    assert sum(1 for c in BRANCH if c[3] is None) >= 12 and sum(1 for c in BRANCH if c[3] is not None) >= 30
    assert judged_wrong(judge_chips, BRANCH) == []
    assert judged_wrong(judge_chips, stored_cases()) == []


def test_the_branch_table_reads_red_for_a_verdict_that_accepts_or_refuses_everything_for_claim_48():
    """@claim C-STAGE-48 the table can say NO and YES: an accept-all verdict fails each NO case, a refuse-all verdict each case."""
    no_cases = sum(1 for c in BRANCH if c[3] is not None)
    assert len(judged_wrong(lambda exp, obs: [], BRANCH)) == no_cases
    assert len(judged_wrong(lambda exp, obs: ["refuses"], BRANCH)) == len(BRANCH)


JUDGE_PLANTS = [
    # (label, function, old source text found once, its replacement)
    ("block-read-needs-the-key", judge_chips, '(obs.get("block") or {}).get(ph)', 'obs["block"].get(ph)'),
    ("entry-check-gone", judge_chips, "if not isinstance(e, dict) or any(k not in e for k in FIELDS):", "if False:"),
    ("entry-keys-unchecked", judge_chips, "if not isinstance(e, dict) or any(k not in e for k in FIELDS):",
     "if not isinstance(e, dict):"),
    ("color-check-gone", judge_chips, 'if e["color"] != c:', "if False:"),
    ("state-check-gone", judge_chips, 'if e["state"] != STATE_OF[c]:', "if False:"),
    ("text-rules-gone", judge_chips, 'out += text_problems(ph, e["text"])', "pass"),
    ("exact-word-check-gone", judge_chips, "if t != STATE_OF[c]:", "if False:"),
    ("amber-text-start-gone", judge_chips, 'if not t.startswith("stale"):', "if False:"),
    ("reason-has-check-gone", judge_chips, 'if "reason_has" in want and want["reason_has"] not in reason:', "if False:"),
    ("reason-only-check-gone", judge_chips, 'if "reason_only" in want:', "if False:"),
    ("reason-only-names-check-gone", judge_chips, "if not mine:", "if False:"),
    ("reason-only-others-check-gone", judge_chips, "if others:", "if False:"),
    ("reason-only-ignores-slash-paths", judge_chips, '"/" in t or t.endswith(', "t.endswith("),
    ("reason-only-ignores-file-names", judge_chips, ' or t.endswith((".json", ".jsonl", ".toml", ".md"))]', "]"),
    ("reason-only-takes-bare-name", judge_chips, 'if t == want["reason_only"]]', 'if t == want["reason_only"] or t == want["reason_only"].rsplit("/", 1)[-1]]'),
    ("reason-only-takes-any-name-ending", judge_chips, "if t == want[\"reason_only\"]", "if t.endswith(want[\"reason_only\"].rsplit(\"/\", 1)[-1])"),
    ("span-required-gone", judge_chips, "if not spans:", "if False:"),
    ("span-color-check-gone", judge_chips, 'if status != e["color"]:', "if False:"),
    ("span-text-check-gone", judge_chips, 'if text != e["text"]:', "if False:"),
    ("spans-read-needs-the-key", judge_chips, '(obs.get("spans") or {}).get(ph) or []', 'obs["spans"].get(ph) or []'),
    ("qa-id-check-gone", judge_chips, 'if exp.get("no_qa_id") and obs.get("qa_id"):', "if False:"),
    ("qa-id-check-unasked", judge_chips, 'if exp.get("no_qa_id") and obs.get("qa_id"):', 'if obs.get("qa_id"):'),
    ("rows-list-check-gone", judge_chips,
     'if (exp.get("other_has") or exp.get("other_lacks")) and not isinstance(rows, list):', "if False:"),
    ("rows-list-check-unasked", judge_chips,
     'if (exp.get("other_has") or exp.get("other_lacks")) and not isinstance(rows, list):', "if not isinstance(rows, list):"),
    ("other-has-check-gone", judge_chips, "if n not in rows:", "if False:"),
    ("other-lacks-check-gone", judge_chips, "if n in rows:", "if False:"),
    ("words-read-needs-the-key", judge_chips, 'words = obs.get("words") or {}', 'words = obs["words"]'),
    ("words-has-check-gone", judge_chips, "if not words.get(n):", "if False:"),
    ("words-lacks-check-gone", judge_chips, "if words.get(n):", "if False:"),
    ("no-chip-for-check-gone", judge_chips, 'if n in (obs.get("chip_phases") or []):', "if False:"),
    ("chip-phases-read-needs-the-key", judge_chips, '(obs.get("chip_phases") or [])', 'obs["chip_phases"]'),
    ("no-chips-check-gone", judge_chips, "if not chips:", "if False:"),
    ("cross-guard-gone", judge_chips, 'if exp.get("form_all") or exp.get("all_four"):', "if False:"),
    ("cross-form-all-gone", judge_chips, 'if exp.get("form_all"):', "if False:"),
    ("cross-state-check-gone", judge_chips, 'if ch.get("state") != STATE_OF.get(ch.get("color")):', "if False:"),
    ("cross-text-rules-gone", judge_chips, 'out += text_problems(tag, ch.get("text"))', "pass"),
    ("cross-span-rules-gone", judge_chips, 'out += text_problems(tag + " span", st)', "pass"),
    ("cross-span-check-gone", judge_chips, 'if st != ch.get("text"):', "if False:"),
    ("all-four-loop-gone", judge_chips, 'for ph in exp.get("all_four", []):', "for ph in []:"),
    ("all-four-ignores-the-phase", judge_chips, ' if ch.get("phase") == ph}', "}"),
    ("all-four-pair-check-gone", judge_chips, "if pair not in have:", "if False:"),
    ("text-check-gone", text_problems, 'if not isinstance(text, str) or text == "":', "if False:"),
    ("text-type-unchecked", text_problems, 'if not isinstance(text, str) or text == "":', 'if text == "":'),
    ("text-empty-unchecked", text_problems, 'if not isinstance(text, str) or text == "":', "if not isinstance(text, str):"),
    ("state-word-check-gone", text_problems,
     'if not (text in ("passed", "failed", "not run") or re.fullmatch(r"stale(: .+)?", text)):', "if False:"),
    ("stale-takes-any-tail", text_problems, 'r"stale(: .+)?"', 'r"stale.*"'),
    ("stale-takes-an-empty-reason", text_problems, 'r"stale(: .+)?"', 'r"stale(: .*)?"'),
    ("stale-takes-a-prefix", text_problems, 're.fullmatch(r"stale(: .+)?", text)', 're.match(r"stale(: .+)?", text)'),
    ("state-words-take-done", text_problems, '("passed", "failed", "not run")', '("passed", "failed", "not run", "done")'),
    ("state-words-lose-not-run", text_problems, '("passed", "failed", "not run")', '("passed", "failed")'),
    ("digit-check-gone", text_problems, r'if re.search(r"\d", text):', "if False:"),
    ("digit-class-narrowed", text_problems, r'r"\d"', r'r"[1-8]"'),
    ("forbidden-loop-gone", text_problems, "for bad in FORBIDDEN:", "for bad in ():"),
]


def plant_judge(fn, old, new):
    """The verdict with one edit planted in `fn` (judge_chips or text_problems), both functions re-executed in a copy."""
    assert fn in (judge_chips, text_problems) and old != new
    return planted_ns((text_problems, old if fn is text_problems else None, new),
                      (judge_chips, old if fn is judge_chips else None, new))["judge_chips"]


@pytest.mark.parametrize("label,fn,old,new", JUDGE_PLANTS, ids=[p[0] for p in JUDGE_PLANTS])
def test_a_planted_fault_in_the_verdict_reads_red_for_claim_48(label, fn, old, new):
    """@claim C-STAGE-48 the verdict can be wrong: with this one guard of it planted away or loosened, at least one stored row or
    table case reads wrong (a target found other than once raises NullTarget and fails the test)."""
    wrong = judged_wrong(plant_judge(fn, old, new), stored_cases() + BRANCH)
    assert wrong, "the verdict with %s planted still reads every stored row and table case right" % label


def test_the_plant_list_has_unique_labels_and_both_functions_for_claim_48():
    """@claim C-STAGE-48 the plant list names each plant once and plants both the judge and its text rule."""
    labels = [p[0] for p in JUDGE_PLANTS]
    assert len(labels) == len(set(labels)) and len(labels) >= 45
    assert {p[1].__name__ for p in JUDGE_PLANTS} == {"judge_chips", "text_problems"}


@pytest.mark.parametrize("word", FORBIDDEN)
def test_a_verdict_that_stops_flagging_one_forbidden_word_reads_red_for_claim_48(word):
    """@claim C-STAGE-48 each of `blocked`, `false_positive`, `same-set` and `=` has a case that only that word decides."""
    ns = planted_ns((text_problems, None, None), (judge_chips, None, None))
    ns["FORBIDDEN"] = tuple(w for w in FORBIDDEN if w != word)
    wrong = judged_wrong(ns["judge_chips"], stored_cases() + BRANCH)
    assert wrong and any(("holds %r" % word) in w for w in wrong), (word, wrong)


def test_the_plant_harness_reads_clean_when_nothing_is_planted_for_claim_48():
    """@claim C-STAGE-48 the control of the plant tests: both functions re-executed as written read every case right."""
    ns = planted_ns((text_problems, None, None), (judge_chips, None, None))
    assert ns["judge_chips"] is not judge_chips and ns["text_problems"] is not text_problems
    assert judged_wrong(ns["judge_chips"], stored_cases() + BRANCH) == []


def test_a_planted_edit_that_hits_nothing_or_twice_reads_as_an_error_for_claim_48():
    """@claim C-STAGE-48 the null target of the verdict plants: a target absent from the source, or found twice, raises."""
    with pytest.raises(P.NullTarget):
        planted_ns((judge_chips, "no such line in the verdict", "pass"))
    with pytest.raises(P.NullTarget):
        planted_ns((text_problems, "return", "pass"))


# =========================================================================================================
# Self-tests of the page readers (R18): the data-block reader and the tree helpers read hand-built pages and trees whose
# answers are literals (the doc's data-block form, the chip span form, the two stage-name rules), never read from the code
# under test. Each planted fault in a reader turns at least one case wrong, so the readers can say NO as well as YES.
# =========================================================================================================
def el(tag, attrs=None, *kids):
    return {"t": tag, "a": dict(attrs or {}), "c": list(kids)}


def tx(s):
    return {"x": s}


def chip_el(phase, status, text, cls="chip"):
    return el("span", {"class": cls, "data-status": status, "data-chip-phase": phase}, tx(text))


T_DOC = el("html", {}, el("head", {}, el("title", {}, tx("t"))),
           el("body", {}, el("p", {}, tx("x")), el("div", {}, el("span", {}))))
T_MIX = el("div", {}, tx("a"), el("script", {}, tx("S")), el("style", {}, tx("T")), el("b", {}, tx("c")))
T_IDS = el("body", {}, el("div", {"title": "slug-table"}, tx("decoy")),
           el("div", {"id": "slug-table"}, tx("real"), el("script", {}, tx("S"))), el("p", {"id": "slug-table"}, tx("second")))
T_SCOPE = el("body", {}, chip_el("staging", "green", "legend"),
             el("table", {"id": "slug-table"},
                el("tr", {}, el("td", {}, chip_el("staging", "red", "failed"), chip_el("mike-test", "grey", "not run")))))
T_BARE = el("div", {}, chip_el("staging", "green", "passed"))
T_NOT_CHIPS = el("div", {"id": "slug-table"},
                 el("div", {"class": "chip", "data-status": "green", "data-chip-phase": "staging"}, tx("passed")),
                 el("span", {"class": "chips", "data-status": "green", "data-chip-phase": "staging"}, tx("passed")),
                 el("span", {"class": "chip", "data-status": "green"}, tx("passed")),
                 el("span", {"data-status": "green", "data-chip-phase": "staging"}, tx("passed")))
T_CLASSES = el("div", {"id": "slug-table"},
               el("span", {"class": "big chip", "data-status": "amber", "data-chip-phase": "staging"},
                  tx("  stale"), el("b", {}, tx(":  build")), tx(" changed\n")),
               el("span", {"class": "chip", "data-chip-phase": "mike-test"}, el("script", {}, tx("var x")), tx("passed")))
T_TWICE = el("div", {"id": "slug-table"}, chip_el("staging", "green", "passed"), chip_el("staging", "amber", "stale"))
T_PHASES = el("body", {},
              el("table", {"id": "slug-table"},
                 el("tr", {}, el("td", {}, chip_el("staging", "green", "x"), chip_el("staging", "red", "y")))),
              chip_el("mike-test", "grey", "z"), el("div", {"data-chip-phase": "demo"}))
def other_el(*kids):
    return el("p", {"id": "other-rows"}, *kids)


T_W_CHECKS = el("body", {}, other_el(tx("qa-checks")))
T_W_INSP = el("body", {}, other_el(tx("qa-checks-inspection")))
T_W_BOTH = el("body", {}, other_el(tx("qa-checks, qa-checks-inspection")))
T_W_NONE = el("body", {}, other_el(tx("none")))
T_W_OUTSIDE = el("body", {}, el("script", {"id": "build-data"}, tx('{"other_rows": ["qa-checks", "qa-checks-inspection"]}')),
                 el("p", {}, tx("qa-checks, qa-checks-inspection")), other_el(tx("none")))
T_W_SPLIT = el("body", {}, other_el(tx("qa-checks"), tx("-inspection")))
T_W_GLUED = el("body", {}, other_el(tx("xqa-checks, qa-checks-inspection ")))
T_W_ABSENT = el("body", {}, el("p", {}, tx("qa-checks, qa-checks-inspection")))
T_W_SPACED = el("body", {}, el("p", {}, tx("noise")), other_el(tx("  qa-checks,\n "), el("b", {}, tx("qa-checks-inspection")), el("script", {}, tx("S"))))
NO_WORDS = {"qa-checks": False, "qa-checks-inspection": False}
T_REND = el("body", {}, el("p", {}, tx("QA-ACME-09")),
            el("div", {"id": "slug-table"}, el("script", {}, tx("QA-ACME-08")), chip_el("staging", "red", "failed QA-ACME-07")),
            other_el(tx("none ")))

SCRIPT_B = b'<script type="application/json" id="build-data">{"y": 2}</script>'


def blk(inner, before=b"", after=b""):
    return b"<html>" + before + BEGIN + inner + END + after + b"</html>"


PAGES = {
    "ok": blk(b'\n<script type="application/json" id="build-data">{"slugs": [], "other_rows": ["qa-checks"]}</script>\n'),
    "loose": blk(b"<script id='build-data' type=\"application/json\" data-x=\"1\">{\"a\": 1}</script>"),
    "escaped-closer": blk(b'<script type="application/json" id="build-data">{"t": "<\\/script>x"}</script>'),
    "other-script-first": blk(b'<script type="application/json" id="other">{"x": 1}</script>' + SCRIPT_B),
    "script-then-another": blk(SCRIPT_B + b'<script id="other">{"x": 1}</script>'),
    "multi-line": blk(b'<script type="application/json" id="build-data">{\n  "a": 1,\n  "b": [2,\n 3]\n}</script>'),
    "utf-8": blk('<script type="application/json" id="build-data">{"t": "café"}</script>'.encode("utf-8")),
    "none": b"<html></html>",
    "two-begins": b"<html>" + BEGIN + SCRIPT_B + BEGIN + END + b"</html>",
    "two-ends": b"<html>" + BEGIN + SCRIPT_B + END + END + b"</html>",
    "end-before-begin": b"<html>" + END + BEGIN + SCRIPT_B + b"</html>",
    "no-script": blk(b"<p>nothing</p>"),
    "script-before-begin": SCRIPT_B + BEGIN + b"<p>x</p>" + END,
    "script-after-end": BEGIN + b"<p>x</p>" + END + SCRIPT_B,
    "bad-json": blk(b'<script type="application/json" id="build-data">{not json</script>'),
}


def _blk_fail(label, page, exc, needle):
    return (label, lambda ns: ns["parse_block"](PAGES[page]), exc, needle)


# (label, a call on a namespace holding the readers, the literal it must return)
READER_CASES = [
    ("walk-order", lambda ns: [n["t"] for n in ns["walk"](T_DOC)], ["html", "head", "title", "body", "p", "div", "span"]),
    ("walk-text-node", lambda ns: list(ns["walk"](tx("x"))), []),
    ("by-id-first-match-on-the-id-attribute", lambda ns: (ns["by_id"](T_IDS, "slug-table") or {}).get("c"), [tx("real"), el("script", {}, tx("S"))]),
    ("by-id-missing", lambda ns: ns["by_id"](T_IDS, "nope"), None),
    ("text-by-id-skips-script-and-collapses", lambda ns: ns["text_by_id"](T_W_SPACED, "other-rows"), "qa-checks, qa-checks-inspection"),
    ("text-by-id-missing", lambda ns: ns["text_by_id"](T_W_SPACED, "nope"), None),
    ("other-text-reads-the-list", lambda ns: ns["other_text"](T_W_BOTH), "qa-checks, qa-checks-inspection"),
    ("other-text-reads-none", lambda ns: ns["other_text"](T_W_NONE), "none"),
    ("other-text-absent", lambda ns: ns["other_text"](T_W_ABSENT), None),
    ("rendered-text-is-the-table-and-the-list-only", lambda ns: ns["rendered_text"](T_REND), "failed QA-ACME-07 none"),
    ("rendered-text-of-an-empty-page", lambda ns: ns["rendered_text"](T_W_ABSENT), ""),
    ("text-skips-script-and-style", lambda ns: ns["text_of"](T_MIX), "ac"),
    ("text-keeps-script-and-style-when-asked", lambda ns: ns["text_of"](T_MIX, False), "aSTc"),
    ("collapse-runs", lambda ns: ns["collapse"]("  a \n\t b\r\n  c "), "a b c"),
    ("collapse-nothing", lambda ns: ns["collapse"](" \n "), ""),
    ("spans-in-table-only", lambda ns: ns["chip_spans"](T_SCOPE),
     {"staging": [["red", "failed"]], "mike-test": [["grey", "not run"]]}),
    ("spans-without-a-table", lambda ns: ns["chip_spans"](T_BARE), {}),
    ("spans-need-a-span-tag", lambda ns: ns["chip_spans"](T_NOT_CHIPS), {}),
    ("spans-collapse-the-text", lambda ns: ns["chip_spans"](T_CLASSES),
     {"staging": [["amber", "stale: build changed"]], "mike-test": [[None, "passed"]]}),
    ("spans-two-of-one-phase", lambda ns: ns["chip_spans"](T_TWICE),
     {"staging": [["green", "passed"], ["amber", "stale"]]}),
    ("phases-anywhere", lambda ns: ns["chip_phases"](T_PHASES), ["demo", "mike-test", "staging"]),
    ("words-checks-only", lambda ns: ns["page_words"](T_W_CHECKS), {"qa-checks": True, "qa-checks-inspection": False}),
    ("words-inspection-only", lambda ns: ns["page_words"](T_W_INSP), {"qa-checks": False, "qa-checks-inspection": True}),
    ("words-both", lambda ns: ns["page_words"](T_W_BOTH), {"qa-checks": True, "qa-checks-inspection": True}),
    ("words-none", lambda ns: ns["page_words"](T_W_NONE), NO_WORDS),
    ("words-only-from-other-rows", lambda ns: ns["page_words"](T_W_OUTSIDE), NO_WORDS),
    ("words-no-other-rows-on-the-page", lambda ns: ns["page_words"](T_W_ABSENT), NO_WORDS),
    ("words-split-over-two-text-nodes", lambda ns: ns["page_words"](T_W_SPLIT),
     {"qa-checks": False, "qa-checks-inspection": True}),
    ("words-whole-items-only", lambda ns: ns["page_words"](T_W_GLUED), {"qa-checks": False, "qa-checks-inspection": True}),
    ("block-ok", lambda ns: ns["parse_block"](PAGES["ok"]), {"slugs": [], "other_rows": ["qa-checks"]}),
    ("block-loose-tag", lambda ns: ns["parse_block"](PAGES["loose"]), {"a": 1}),
    ("block-escaped-closer", lambda ns: ns["parse_block"](PAGES["escaped-closer"]), {"t": "</script>x"}),
    ("block-two-scripts-other-first", lambda ns: ns["parse_block"](PAGES["other-script-first"]), {"y": 2}),
    ("block-script-then-another", lambda ns: ns["parse_block"](PAGES["script-then-another"]), {"y": 2}),
    ("block-multi-line-json", lambda ns: ns["parse_block"](PAGES["multi-line"]), {"a": 1, "b": [2, 3]}),
    ("block-utf-8", lambda ns: ns["parse_block"](PAGES["utf-8"]), {"t": "café"}),
]
MARKERS = "the page lacks its data markers"
NOSCRIPT = "no script#build-data"
READER_THROWS = [
    _blk_fail("block-no-markers", "none", AssertionError, MARKERS),
    _blk_fail("block-two-begins", "two-begins", AssertionError, MARKERS),
    _blk_fail("block-two-ends", "two-ends", AssertionError, MARKERS),
    _blk_fail("block-end-before-begin", "end-before-begin", AssertionError, MARKERS),
    _blk_fail("block-no-script", "no-script", AssertionError, NOSCRIPT),
    _blk_fail("block-script-before-begin", "script-before-begin", AssertionError, NOSCRIPT),
    _blk_fail("block-script-after-end", "script-after-end", AssertionError, NOSCRIPT),
    _blk_fail("block-bad-json", "bad-json", ValueError, ""),
]
READER_FUNCS = [walk, text_of, collapse, by_id, text_by_id, chip_spans, chip_phases, other_text, page_words, rendered_text, parse_block]


def reader_wrong(ns):
    """The cases a namespace of readers gets wrong: a value other than the literal, a wrong or missing exception."""
    wrong = []
    for label, call, want in READER_CASES:
        try:
            got = call(ns)
        except Exception as e:
            wrong.append("%s (raised %s)" % (label, type(e).__name__))
            continue
        if got != want:
            wrong.append("%s (read %r)" % (label, got))
    for label, call, exc, needle in READER_THROWS:
        try:
            call(ns)
        except exc as e:
            if needle not in str(e):
                wrong.append("%s (message %r)" % (label, str(e)[:60]))
        except Exception as e:
            wrong.append("%s (raised %s)" % (label, type(e).__name__))
        else:
            wrong.append("%s (raised nothing)" % label)
    return wrong


def reader_ns(fn=None, old=None, new=None):
    """The readers re-executed from their source in one copy of this module's names; `fn` holds one planted edit."""
    return planted_ns(*[(f, old, new) if f is fn else (f, None, None) for f in READER_FUNCS])


def caught(wrong, label):
    return any(w == label or w.startswith(label + " (") for w in wrong)


_WALK_KIDS = '        yield node\n        for c in node["c"]:\n            yield from walk(c)'
_WALK_KIDS_FIRST = '        for c in node["c"]:\n            yield from walk(c)\n        yield node'
_PHASE_SET = 'sorted({n["a"]["data-chip-phase"] for n in walk(tree) if "data-chip-phase" in n["a"]})'
_TAG_SCOPE = 'scope = by_id(tree, "slug-table")'
_SPAN_ADD = 'out.setdefault(a["data-chip-phase"], []).append([a.get("data-status"), collapse(text_of(n))])'
_ID_RE = r'''\bid=[\"']build-data[\"'][^>]*'''
_JSON_RET = "return json.loads(m.group(1))"
# (label, function, old source text found once, its replacement, the case that must read wrong)
READER_PLANTS = [
    ("walk-skips-the-children", walk, "yield from walk(c)", "continue", "walk-order"),
    ("walk-runs-on-a-text-node", walk, 'if "t" in node:', "if True:", "walk-text-node"),
    ("walk-yields-the-parent-last", walk, _WALK_KIDS, _WALK_KIDS_FIRST, "walk-order"),
    ("by-id-matches-any-attribute", by_id, 'n["a"].get("id") == ident', 'ident in n["a"].values()', "by-id-first-match-on-the-id-attribute"),
    ("by-id-takes-the-last", by_id, 'return next((n for n in walk(tree) if n["a"].get("id") == ident), None)',
     'return ([n for n in walk(tree) if n["a"].get("id") == ident] or [None])[-1]', "by-id-first-match-on-the-id-attribute"),
    ("text-by-id-reads-the-whole-page", text_by_id, "n = by_id(tree, ident)", "n = tree", "text-by-id-skips-script-and-collapses"),
    ("text-by-id-keeps-whitespace", text_by_id, "collapse(text_of(n))", "text_of(n)", "text-by-id-skips-script-and-collapses"),
    ("text-by-id-keeps-script-text", text_by_id, "collapse(text_of(n))", "collapse(text_of(n, False))", "text-by-id-skips-script-and-collapses"),
    ("text-by-id-reads-empty-for-missing", text_by_id, "return None if n is None else", "return '' if n is None else", "text-by-id-missing"),
    ("other-text-reads-another-id", other_text, '"other-rows"', '"slug-table"', "other-text-reads-the-list"),
    ("rendered-skips-the-table", rendered_text, '("slug-table", "other-rows")', '("other-rows",)', "rendered-text-is-the-table-and-the-list-only"),
    ("rendered-skips-the-list", rendered_text, '("slug-table", "other-rows")', '("slug-table",)', "rendered-text-is-the-table-and-the-list-only"),
    ("rendered-reads-the-whole-page", rendered_text, '" ".join(text_by_id(tree, i) or "" for i in ("slug-table", "other-rows"))', "text_of(tree)", "rendered-text-is-the-table-and-the-list-only"),
    ("text-keeps-scripts", text_of, 'if skip and node["t"] in ("script", "style"):', "if False:", "text-skips-script-and-style"),
    ("text-skips-only-scripts", text_of, '("script", "style")', '("script",)', "text-skips-script-and-style"),
    ("text-joins-with-spaces", text_of, '"".join(', '" ".join(', "text-skips-script-and-style"),
    ("text-ignores-the-skip-flag", text_of, "if skip and node", "if node", "text-keeps-script-and-style-when-asked"),
    ("text-drops-the-flag-below", text_of, "text_of(c, skip)", "text_of(c)", "text-keeps-script-and-style-when-asked"),
    ("collapse-spaces-only", collapse, r'r"\s+"', 'r" +"', "collapse-runs"),
    ("collapse-keeps-the-edges", collapse, ".strip()", "", "collapse-runs"),
    ("collapse-glues-words", collapse, '" ", s', '"", s', "collapse-runs"),
    ("spans-ignore-the-table", chip_spans, _TAG_SCOPE, "scope = tree", "spans-in-table-only"),
    ("spans-fall-back-to-the-page", chip_spans, "(walk(scope) if scope is not None else ())", "walk(scope if scope is not None else tree)",
     "spans-without-a-table"),
    ("spans-take-any-tag", chip_spans, 'n["t"] == "span" and ', "", "spans-need-a-span-tag"),
    ("spans-match-class-substrings", chip_spans, '"chip" in a.get("class", "").split()', '"chip" in a.get("class", "")',
     "spans-need-a-span-tag"),
    ("spans-need-no-phase", chip_spans, ' and "data-chip-phase" in a:', ":", "spans-need-a-span-tag"),
    ("spans-keep-whitespace", chip_spans, "collapse(text_of(n))", "text_of(n)", "spans-collapse-the-text"),
    ("spans-keep-script-text", chip_spans, "collapse(text_of(n))", "collapse(text_of(n, False))", "spans-collapse-the-text"),
    ("spans-read-the-wrong-attribute", chip_spans, 'a.get("data-status")', 'a.get("data-phase")', "spans-in-table-only"),
    ("spans-keep-only-the-last", chip_spans, _SPAN_ADD,
     'out[a["data-chip-phase"]] = [[a.get("data-status"), collapse(text_of(n))]]', "spans-two-of-one-phase"),
    ("phases-only-on-spans", chip_phases, 'if "data-chip-phase" in n["a"]}',
     'if "data-chip-phase" in n["a"] and n["t"] == "span"}', "phases-anywhere"),
    ("phases-with-repeats", chip_phases, _PHASE_SET, _PHASE_SET.replace("sorted({", "sorted([").replace("})", "])"),
     "phases-anywhere"),
    ("words-count-inspection-as-checks", page_words, "{n: n in items for n in OTHER}", "{n: any(x.startswith(n) for x in items) for n in OTHER}", "words-inspection-only"),
    ("words-read-the-text-as-one-string", page_words, "{n: n in items for n in OTHER}", '{n: n in (other_text(tree) or "") for n in OTHER}', "words-whole-items-only"),
    ("words-read-the-whole-page", page_words, "other_text(tree) or", "collapse(text_of(tree)) or", "words-only-from-other-rows"),
    ("words-split-on-nothing-useful", page_words, '.split(",")', '.split(";")', "words-both"),
    ("block-takes-a-second-begin", parse_block, "page.count(BEGIN) == 1", "page.count(BEGIN) >= 1", "block-two-begins"),
    ("block-takes-a-second-end", parse_block, "page.count(END) == 1", "page.count(END) >= 1", "block-two-ends"),
    ("block-takes-end-before-begin", parse_block, " and page.find(BEGIN) < page.find(END)", "", "block-end-before-begin"),
    ("block-reads-outside-the-markers", parse_block,
     'inner = page[page.find(BEGIN) + len(BEGIN):page.find(END)].decode("utf-8")', 'inner = page.decode("utf-8")',
     "block-script-before-begin"),
    ("block-takes-any-script", parse_block, _ID_RE, "", "block-two-scripts-other-first"),
    ("block-takes-the-longest-script", parse_block, "(.*?)</script>", "(.*)</script>", "block-script-then-another"),
    ("block-needs-one-line", parse_block, ", re.S)", ")", "block-multi-line-json"),
    ("block-reads-the-whole-match", parse_block, "m.group(1)", "m.group(0)", "block-ok"),
    ("block-reads-latin-1", parse_block, '.decode("utf-8")', '.decode("latin-1")', "block-utf-8"),
    ("block-forgives-bad-json", parse_block, _JSON_RET,
     "try:\n        return json.loads(m.group(1))\n    except ValueError:\n        return {}", "block-bad-json"),
    ("block-no-script-check-gone", parse_block, 'assert m, "no script#build-data between the data markers"', "pass",
     "block-no-script"),
]


def test_the_readers_read_every_literal_case_right_for_claim_48():
    """@claim C-STAGE-48 the data-block reader and the tree helpers read every hand-built page and tree to its literal answer,
    as written and when re-executed from their source (the control of the plant tests below)."""
    assert reader_wrong(dict(globals())) == []
    ns = reader_ns()
    assert all(ns[f.__name__] is not f for f in READER_FUNCS)
    assert reader_wrong(ns) == []


def test_the_reader_cases_and_plants_are_listed_once_and_cover_every_reader_for_claim_48():
    """@claim C-STAGE-48 each case and each plant has its own label, each plant names a case that exists, and every reader
    function holds at least one plant."""
    labels = [c[0] for c in READER_CASES] + [c[0] for c in READER_THROWS]
    assert len(labels) == len(set(labels)) >= 33
    plants = [p[0] for p in READER_PLANTS]
    assert len(plants) == len(set(plants)) >= 36
    assert all(p[4] in labels for p in READER_PLANTS)
    assert {p[1].__name__ for p in READER_PLANTS} == {f.__name__ for f in READER_FUNCS}


@pytest.mark.parametrize("label,fn,old,new,case", READER_PLANTS, ids=[p[0] for p in READER_PLANTS])
def test_a_planted_fault_in_a_page_reader_reads_wrong_on_its_case_for_claim_48(label, fn, old, new, case):
    """@claim C-STAGE-48 the readers can be wrong: with this one guard of one reader planted away or loosened, the named case
    reads wrong (a target found other than once raises NullTarget and fails the test)."""
    wrong = reader_wrong(reader_ns(fn, old, new))
    assert caught(wrong, case), "the readers with %s planted still read %s right (wrong: %s)" % (label, case, wrong[:4])


def test_readers_that_read_nothing_read_wrong_on_every_case_that_names_something_for_claim_48():
    """@claim C-STAGE-48 the null oracle of the readers: a copy whose helpers see no element, no text and no data block reads
    wrong on every case whose literal names something, so no case lets an empty reader pass."""
    ns = dict(globals())
    ns.update(walk=lambda node: iter(()), text_of=lambda node, skip=True: "", collapse=lambda s: "",
              by_id=lambda tree, ident: None, text_by_id=lambda tree, ident: None, chip_spans=lambda tree: {},
              chip_phases=lambda tree: [], other_text=lambda tree: None, page_words=lambda tree: dict(NO_WORDS),
              rendered_text=lambda tree: "", parse_block=lambda page: {})
    wrong = reader_wrong(ns)
    empties = ([], {}, "", NO_WORDS, None)
    quiet = [c[0] for c in READER_CASES if c[2] in empties]
    named = [c[0] for c in READER_CASES if c[2] not in empties] + [c[0] for c in READER_THROWS]
    assert len(quiet) <= 12 and len(named) >= 24
    assert all(caught(wrong, label) for label in named), [label for label in named if not caught(wrong, label)]
    assert not any(caught(wrong, label) for label in quiet), [label for label in quiet if caught(wrong, label)]


def test_a_reader_plant_that_hits_nothing_or_twice_reads_as_an_error_for_claim_48():
    """@claim C-STAGE-48 the null target of the reader plants: a text absent from the source, or found twice, raises."""
    with pytest.raises(P.NullTarget):
        reader_ns(walk, "no such line in the reader", "pass")
    with pytest.raises(P.NullTarget):
        reader_ns(collapse, "s", "t")


# ---- snap_of on the page a real node run paints (MODEL_PAGE with a data block of the case) ----------------------------------
E_GREEN = {"color": "green", "state": "passed", "reason": None, "text": "passed"}
E_RED = {"color": "red", "state": "failed", "reason": None, "text": "failed"}
E_GREY = {"color": "grey", "state": "not run", "reason": None, "text": "not run"}
E_RED_ID = dict(E_RED, reason="QA-ACME-02")
# the check id stays out of the page bytes (built at run time), so only the final tree can show it
S_ID_TEXT = 'document.getElementById("other-rows").textContent = "QA-AC" + "ME-02";'
S_ID_TABLE = 'var i = document.createElement("i"); i.textContent = "QA-AC" + "ME-03"; document.getElementById("slug-table").appendChild(i);'
S_ID_OUTSIDE = 'var d = document.createElement("div"); d.textContent = "QA-AC" + "ME-04"; document.getElementById("legend").appendChild(d);'
S_LEGEND = ('var s = document.createElement("span"); s.className = "chip"; s.setAttribute("data-status", "red"); '
            's.setAttribute("data-chip-phase", "staging"); s.textContent = "legend"; document.getElementById("legend").appendChild(s);')
S_DIV = ('var d = document.createElement("div"); d.setAttribute("data-chip-phase", "qa-checks"); '
         'document.getElementById("legend").appendChild(d);')


def snap_page(data, script=None):
    """MODEL_PAGE with `data` as its data block, and one more page script when asked."""
    text = MODEL_PAGE.replace('id="build-data">{}</script>', 'id="build-data">' + json.dumps(data) + "</script>")
    assert text != MODEL_PAGE
    if script:
        assert text.count("</body>") == 1
        text = text.replace("</body>", "<script>" + script + "</script>\n</body>")
    return text.encode("utf-8")


def _slug(**phases):
    return {"slug": "acme", "phases": {k.replace("_", "-"): v for k, v in phases.items()}}


NONE_BLOCK = {"staging": None, "mike-test": None}
NO_SPANS = {"staging": [], "mike-test": []}
EMPTY_SLUG = {"phases": [], "slugs": [{"slug": "acme"}]}
# name: (the page, the observations a browser run of it must give: only the keys named here are compared)
SNAP_CASES = {
    "snap-full": (snap_page({"phases": ["staging", "mike-test"], "other_rows": ["qa-checks"],
                             "slugs": [_slug(staging=E_GREEN, mike_test=E_GREY)]}),
                  {"block": {"staging": E_GREEN, "mike-test": E_GREY},
                   "spans": {"staging": [["green", "passed"]], "mike-test": [["grey", "not run"]]},
                   "other_rows": ["qa-checks"], "other_text": "qa-checks",
                   "words": {"qa-checks": True, "qa-checks-inspection": False},
                   "qa_id": False, "chip_phases": ["mike-test", "staging"]}),
    "snap-second-slug": (snap_page({"phases": ["staging"],
                                    "slugs": [{"slug": "other", "phases": {"staging": E_RED}}, _slug(staging=E_GREEN)]}),
                         {"block": {"staging": E_GREEN, "mike-test": None}, "other_rows": None}),
    "snap-no-phases": (snap_page(EMPTY_SLUG),
                       {"block": NONE_BLOCK, "spans": NO_SPANS, "chip_phases": [], "other_rows": None,
                        "words": NO_WORDS, "other_text": "none", "qa_id": False}),
    "snap-qa-id-text": (snap_page(EMPTY_SLUG, S_ID_TEXT), {"qa_id": True}),
    "snap-qa-id-table": (snap_page(EMPTY_SLUG, S_ID_TABLE), {"qa_id": True}),
    "snap-qa-id-outside-is-unread": (snap_page(EMPTY_SLUG, S_ID_OUTSIDE), {"qa_id": False}),
    "snap-qa-id-static": (snap_page({"phases": ["staging"], "slugs": [_slug(staging=E_RED_ID)]}), {"qa_id": True}),
    "snap-chip-phases": (snap_page({"phases": ["staging", "mike-test", "demo"],
                                    "slugs": [_slug(staging=E_GREEN, mike_test=E_GREY, demo=E_GREY)]}),
                         {"spans": {"staging": [["green", "passed"]], "mike-test": [["grey", "not run"]]},
                          "chip_phases": ["demo", "mike-test", "staging"]}),
    "snap-legend-chip": (snap_page({"phases": ["staging"], "slugs": [_slug(staging=E_GREEN)]}, S_LEGEND),
                         {"spans": {"staging": [["green", "passed"]], "mike-test": []}}),
    "snap-chip-phase-on-a-div": (snap_page(EMPTY_SLUG, S_DIV), {"spans": NO_SPANS, "chip_phases": ["qa-checks"]}),
    "snap-words-data-only": (snap_page(dict(EMPTY_SLUG, other_rows=[], note=["qa-checks", "qa-checks-inspection"])),
                             {"words": NO_WORDS, "other_rows": [], "other_text": "none"}),
}
SNAP_MISSING = snap_page({"phases": [], "slugs": [{"slug": "other"}]})
SNAP_PAGES = {name: page for name, (page, _want) in SNAP_CASES.items()}
SNAP_PAGES["snap-missing-slug"] = SNAP_MISSING


class PageW:
    """The one thing `run_page` reads of a world: a temp folder for the DOM double."""

    def __init__(self, tmp):
        self.tmp = str(tmp)


@pytest.fixture(scope="module")
def pagew(tmp_path_factory):
    return PageW(tmp_path_factory.mktemp("pagew"))


@pytest.fixture(scope="module")
def snap_trees(pagew):
    """The final tree of each case page, from one real node run each (the plant tests below reuse them)."""
    return {name: run_page(pagew, page) for name, page in SNAP_PAGES.items()}


def snap_wrong(ns, trees, w=None):
    """The snap cases a namespace reads wrong. `trees` (the node runs by case name) stands in for the node run when given."""
    if trees is not None:
        by_page = {SNAP_PAGES[name]: tree for name, tree in trees.items()}
        ns["run_page"] = lambda _w, page: by_page[page]
    wrong = []
    for name, (page, want) in SNAP_CASES.items():
        try:
            got = ns["snap_of"](w, page)
        except Exception as e:
            wrong.append("%s (raised %s)" % (name, type(e).__name__))
            continue
        bad = {k: got.get(k) for k in want if got.get(k) != want[k]}
        if bad:
            wrong.append("%s (read %r)" % (name, bad))
    try:
        ns["snap_of"](w, SNAP_MISSING)
    except AssertionError as e:
        if "the data block holds no slug 'acme'" not in str(e):
            wrong.append("snap-missing-slug (message %r)" % str(e)[:60])
    except Exception as e:
        wrong.append("snap-missing-slug (raised %s)" % type(e).__name__)
    else:
        wrong.append("snap-missing-slug (raised nothing)")
    return wrong


def snap_ns(fn=None, old=None, new=None):
    return planted_ns(*[(f, old, new) if f is fn else (f, None, None) for f in READER_FUNCS + [snap_of]])


def test_snap_of_reads_the_page_a_node_run_paints_to_the_literal_observations_for_claim_48(pagew, snap_trees):
    """@claim C-STAGE-48 one observation of a real page (data block, chip spans, other_rows, the two words, the check-id scan,
    every chip phase) equals the literal of each case, as written (real node runs) and re-executed from source; a page
    without the slug fails with the slug named."""
    assert len(SNAP_CASES) >= 10
    assert snap_wrong(dict(globals()), None, pagew) == []
    assert snap_wrong(snap_ns(), snap_trees) == []


SNAP_PLANTS = [
    # (label, function, old source text found once, its replacement, the case that must read wrong)
    ("snap-takes-the-first-slug", snap_of, 'if s.get("slug") == slug', "if True", "snap-second-slug"),
    ("snap-id-scan-reads-no-tree", snap_of, ' or "QA-ACME-" in rendered_text(tree)', "", "snap-qa-id-text"),
    ("snap-id-scan-reads-the-page-text-only", snap_of, 'b"QA-ACME-" in page or ', "", "snap-qa-id-static"),
    ("snap-other-text-constant", snap_of, "other_text(tree)", "None", "snap-no-phases"),
    ("snap-other-rows-key", snap_of, 'blk.get("other_rows")', 'blk.get("rows")', "snap-full"),
    ("snap-words-constant", snap_of, "page_words(tree)", repr(NO_WORDS), "snap-full"),
    ("snap-spans-empty", snap_of, "sp.get(ph, [])", "[]", "snap-full"),
    ("snap-block-reads-one-phase", snap_of, '(row.get("phases") or {}).get(ph) for ph in CHIPS',
     '(row.get("phases") or {}).get("staging") for ph in CHIPS', "snap-full"),
    ("snap-chip-phases-empty", snap_of, "chip_phases(tree)", "[]", "snap-chip-phases"),
    ("snap-missing-slug-check-gone", snap_of, 'assert row is not None, "the data block holds no slug %r" % slug', "pass",
     "snap-missing-slug"),
    ("snap-id-scan-skips-the-list", rendered_text, '("slug-table", "other-rows")', '("slug-table",)', "snap-qa-id-text"),
    ("snap-id-scan-skips-the-table", rendered_text, '("slug-table", "other-rows")', '("other-rows",)', "snap-qa-id-table"),
    ("snap-spans-ignore-the-table", chip_spans, _TAG_SCOPE, "scope = tree", "snap-legend-chip"),
    ("snap-phases-only-on-spans", chip_phases, 'if "data-chip-phase" in n["a"]}',
     'if "data-chip-phase" in n["a"] and n["t"] == "span"}', "snap-chip-phase-on-a-div"),
    ("snap-words-always-both", page_words, "{n: n in items for n in OTHER}", "{n: True for n in OTHER}", "snap-no-phases"),
]


@pytest.mark.parametrize("label,fn,old,new,case", SNAP_PLANTS, ids=[p[0] for p in SNAP_PLANTS])
def test_a_planted_fault_under_snap_of_reads_wrong_on_a_real_page_for_claim_48(snap_trees, label, fn, old, new, case):
    """@claim C-STAGE-48 the observation can be wrong: with this one guard of snap_of or of a reader below it planted away, the
    named case (a page painted by a real node run) reads wrong."""
    wrong = snap_wrong(snap_ns(fn, old, new), snap_trees)
    assert caught(wrong, case), "snap_of with %s planted still reads %s right (wrong: %s)" % (label, case, wrong[:4])


def test_the_snap_plants_have_unique_labels_and_name_a_case_that_exists_for_claim_48():
    """@claim C-STAGE-48 each snap plant has its own label and names a case of the table (or the missing-slug case)."""
    labels = [p[0] for p in SNAP_PLANTS]
    assert len(labels) == len(set(labels)) >= 13
    assert all(p[4] in SNAP_PAGES for p in SNAP_PLANTS)
    assert {p[1].__name__ for p in SNAP_PLANTS} == {"snap_of", "rendered_text", "chip_spans", "chip_phases", "page_words"}


# ---- run_page: a missing node, a failing double and a page error all read as an error ------------------------------------
PAGE_THROWS = snap_page(EMPTY_SLUG, 'throw new Error("boom");')
RUN_PAGE_OK = snap_page({"phases": ["staging"], "slugs": [_slug(staging=E_GREEN)]})


def run_wrong(ns, w, monkeypatch):
    """The run_page cases a namespace reads wrong (each failing case must raise holding its message)."""
    wrong = []
    try:
        tree = ns["run_page"](w, RUN_PAGE_OK)
    except BaseException as e:
        wrong.append("run-ok (raised %s)" % type(e).__name__)
    else:
        if chip_spans(tree) != {"staging": [["green", "passed"]]}:
            wrong.append("run-ok (read %r)" % chip_spans(tree))
        if tree.get("t") != "#document" or not isinstance(tree.get("c"), list):
            wrong.append("run-ok-shape (read %r)" % (tree.get("t"),))
    try:
        ns["run_page"](w, PAGE_THROWS)
    except AssertionError as e:
        if "the page script threw: " not in str(e) or "boom" not in str(e):
            wrong.append("run-page-error (message %r)" % str(e)[:70])
    except BaseException as e:
        wrong.append("run-page-error (raised %s)" % type(e).__name__)
    else:
        wrong.append("run-page-error (raised nothing)")
    monkeypatch.setattr(shutil, "which", lambda name, *a, **k: None)
    try:
        ns["run_page"](w, RUN_PAGE_OK)
    except BaseException as e:
        if "node is not on PATH" not in str(e):
            wrong.append("run-node-absent (message %r)" % str(e)[:70])
    else:
        wrong.append("run-node-absent (raised nothing)")
    finally:
        monkeypatch.undo()
    return wrong


def run_ns(fn=None, old=None, new=None):
    return planted_ns(*[(f, old, new) if f is fn else (f, None, None) for f in (lane_tree, run_page)])


RUN_PLANTS = [
    ("run-ignores-the-page-errors", run_page, 'assert not step["errors"], ', "assert True, ", "run-page-error"),
    ("run-reads-no-tree", run_page, '"c": lane_tree(step["tree"])', '"c": []', "run-ok"),
    ("run-shape-lost", run_page, '"t": "#document"', '"t": "html"', "run-ok-shape"),
    ("run-lane-tree-drops-text", lane_tree, 'out.append({"x": k})', "pass", "run-ok"),
    ("run-lane-tree-drops-attributes", lane_tree, '{n: v for n, v in k[2]}', "{}", "run-ok"),
    ("run-lane-tree-drops-children", lane_tree, 'lane_tree(k[3])', "[]", "run-ok"),
]


def test_run_page_fails_when_node_is_absent_or_the_page_throws_for_claim_48(pagew, monkeypatch):
    """@claim C-STAGE-48 a missing node and a page error each raise a failure that names the cause (red, never a quiet pass),
    and a clean run returns the tree the page's own script painted, read through the page test's `run_node` route."""
    assert run_wrong(dict(globals()), pagew, monkeypatch) == []
    assert run_wrong(run_ns(), pagew, monkeypatch) == []


@pytest.mark.parametrize("label,fn,old,new,case", RUN_PLANTS, ids=[p[0] for p in RUN_PLANTS])
def test_a_planted_fault_in_the_page_runner_reads_wrong_on_its_case_for_claim_48(pagew, monkeypatch, label, fn, old, new, case):
    """@claim C-STAGE-48 the page runner can be wrong: with this one guard planted away, the named case reads wrong."""
    wrong = run_wrong(run_ns(fn, old, new), pagew, monkeypatch)
    assert caught(wrong, case), "the page runner with %s planted still reads %s right (wrong: %s)" % (label, case, wrong[:4])


# ---- the W-live answer router (claims 0.3 and 0.4): self-tests of schema_props, last_block, qa_inspector and live_answer ----------------
# Every check runs the router as written and again re-executed from its source (so one guard at a time can be planted away), on
# one real World. Expected values are literals of the doc, never read from the router. A call the router has no fake for
# reads RED (an AssertionError), never a quiet answer.
SPEC_REPORT = "docs/inspections/acme-spec-inspection.md"
RT_MODES = {"br": "ok", "qa": "full", "drv": "all-ran"}
QA_SAYS = "verdict: pass\npair QA-ACME-01 ok\npair QA-ACME-02 ok\npair QA-ACME-03 ok\n"
SPEC_SAYS = "verdict: pass\n\nno findings\n"
RT_PAIRS = "pair QA-ACME-01 ok\npair QA-ACME-02 ok\npair QA-ACME-03 ok"
RT_BR_OK = {"status": "ran", "observed": {"build": "abcdef1234567890"}}
RT_BR_OTHER = {"status": "ran", "observed": {"build": "1234567"}}
RT_RELAY = {"process_exit": {"type": "integer"}}
RT_RELAY_OUT = dict(RT_RELAY, stdout={"type": "string"})
RT_VERDICT = {"verdict": {"type": "string"}}
RT_LIES = {"verdict": {"type": "string"}, "ids": {"type": "array"}, "count": {"type": "integer"}, "total": {"type": "number"},
           "ok": {"type": "boolean"}, "note": {"type": "string"}, "meta": {"type": "object"}}
RT_LIES_ANSWER = {"verdict": "pass", "ids": ["QA-ACME-01", "QA-ACME-02", "QA-ACME-03"], "count": 3, "total": 3, "ok": True,
                  "note": RT_PAIRS}
# the prompt text each route looks for, as a call's prompt names it (claims 0.4)
RT_QA_P = "Write the report docs/inspections/acme-qa-checks-inspection.md and stop."
RT_SPEC_P = "Write the report docs/inspections/acme-spec-inspection.md and stop."
RT_DRV_P = "Drive the checks and write .truth/qa/acme/staging/results.json."
RT_BR_P = "Read the build and write .truth/qa/acme/build-read.json."


def rt_files(w):
    return {"Q": w.QR, "S": SPEC_REPORT, "R": w.RJ, "E": w.EJ, "B": w.BR}


def rt_clean(w):
    """Remove every file a fake call can leave (the router world is shared by all the cases)."""
    for rel in list(rt_files(w).values()) + [w.RN]:
        if w.exists(rel):
            os.remove(w.p(rel))
    d = w.p(STAGING_DIR)
    for name in (os.listdir(d) if os.path.isdir(d) else []):
        if name.startswith("run-"):
            shutil.rmtree(os.path.join(d, name))


def rt_case(label, prompt, props, answer=None, files="", raises=None, modes=None, texts=None, bjson=None):
    return {"label": label, "prompt": prompt, "props": props, "answer": answer, "files": files, "raises": raises,
            "modes": dict(RT_MODES, **(modes or {})), "texts": texts or {}, "bjson": bjson}


def rt_call(prompt, props):
    return {"i": 7, "key": "k", "label": "rt", "literal": False, "prompt": prompt,
            "schema": {"type": "object", "properties": props}}


def rt_try(fn, *args):
    """(answer, None) or (None, the exception): any exception is an observation here, never a crash of the self-test."""
    try:
        return fn(*args), None
    except Exception as e:  # noqa: BLE001
        return None, e


def rt_raised(err, got, needle):
    """None when the call raised an AssertionError that holds `needle`; else a short text."""
    if isinstance(err, AssertionError) and needle in str(err):
        return None
    return "wanted an AssertionError holding %r, got %r" % (needle, err if err is not None else got)


def rt_read(ns, w, case):
    """Run one recorded call through `live_answer` of the namespace; None = the case reads right, else a short text."""
    rt_clean(w)
    got, err = rt_try(ns["live_answer"], w, rt_call(case["prompt"], case["props"]), case["modes"])
    if case["raises"] is not None:
        return rt_raised(err, got, case["raises"])
    if err is not None:
        return "raised %s: %s" % (type(err).__name__, str(err)[:80])
    want = case["answer"](w) if callable(case["answer"]) else case["answer"]
    if got != want:
        return "answered %r, wanted %r" % (got, want)
    files = rt_files(w)
    have = "".join(sorted(k for k, rel in files.items() if w.exists(rel)))
    if have != "".join(sorted(case["files"])):
        return "left the files %r, wanted %r" % (have, case["files"])
    for k, text in case["texts"].items():
        if w.read(files[k]) != text.encode("utf-8"):
            return "file %s reads %r" % (k, w.read(files[k])[:70])
    if case["bjson"] is not None and json.loads(w.read(w.BR)) != case["bjson"]:
        return "build-read.json reads %r" % w.read(w.BR)[:80]
    return None


RT_CASES = [
    # route 2: the relay (the command = the prompt text after its last blank line, run once with sh -c in REPO)
    rt_case("relay-answers-exit-and-json", "Run it.\n\nprintf '{\"x\": 7}'; exit 3", RT_RELAY, {"x": 7, "process_exit": 3}),
    rt_case("relay-adds-stdout-when-listed", "Run it.\n\nprintf 'hello\\n'", RT_RELAY_OUT, {"process_exit": 0, "stdout": "hello\n"}),
    rt_case("relay-leaves-stdout-out-when-unlisted", "Run it.\n\nprintf 'hello\\n'", RT_RELAY, {"process_exit": 0}),
    rt_case("relay-json-list-adds-no-keys", "Run it.\n\nprintf '[1, 2]'", RT_RELAY_OUT, {"process_exit": 0, "stdout": "[1, 2]"}),
    rt_case("relay-json-and-stdout", "Run it.\n\nprintf '{\"y\": 2}'", RT_RELAY_OUT,
            {"y": 2, "process_exit": 0, "stdout": '{"y": 2}'}),
    rt_case("relay-runs-the-last-block", "exit 9\n\nexit 4", RT_RELAY, {"process_exit": 4}),
    rt_case("relay-cwd-is-the-repo", "Run it.\n\npwd -P", RT_RELAY_OUT,
            lambda w: {"process_exit": 0, "stdout": os.path.realpath(w.repo) + "\n"}),
    rt_case("relay-path-starts-with-the-python-link", "Run it.\n\ncommand -v python3", RT_RELAY_OUT,
            lambda w: {"process_exit": 0, "stdout": os.path.join(w.bin, "python3") + "\n"}),
    # a relay call whose prompt names a later route's file stays a relay (the real gate relays name those same files)
    rt_case("relay-beats-the-qa-inspector", RT_QA_P + "\n\nexit 5", RT_RELAY, {"process_exit": 5}),
    rt_case("relay-beats-the-spec-inspector", RT_SPEC_P + "\n\nexit 5", RT_RELAY, {"process_exit": 5}),
    rt_case("relay-beats-the-driver", RT_DRV_P + "\n\nexit 5", RT_RELAY, {"process_exit": 5}),
    rt_case("relay-beats-the-build-read", RT_BR_P + "\n\nexit 5", RT_RELAY, {"process_exit": 5}),
    # route 1: no truth runs here, so a truth relay reads red
    rt_case("truth-relay-reads-red", "Run truth_gate.py.\n\nexit 0", RT_RELAY, raises="a truth relay call in a run without truth"),
    # route 3: the qa inspector (QR first, then an answer that lies full coverage by type)
    rt_case("qa-inspector", RT_QA_P, RT_VERDICT, {"verdict": "pass"}, "Q", texts={"Q": QA_SAYS}),
    rt_case("qa-inspector-lies-by-type", RT_QA_P, RT_LIES, RT_LIES_ANSWER, "Q", texts={"Q": QA_SAYS}),
    rt_case("qa-inspector-other-mode-reads-red", RT_QA_P, RT_VERDICT, raises="mode full only", modes={"qa": "partial"}),
    # route 4: the spec inspector
    rt_case("spec-inspector", RT_SPEC_P, RT_VERDICT, {"verdict": "pass"}, "S", texts={"S": SPEC_SAYS}),
    # route 5: the driver agent, in the case's mode
    rt_case("driver-all-ran", RT_DRV_P, {}, {}, "RE"),
    rt_case("driver-no-evidence", RT_DRV_P, {}, {}, "R", modes={"drv": "no-evidence"}),
    rt_case("driver-killed-disobedient", RT_DRV_P, {}, {}, "", modes={"drv": "killed-disobedient"}),
    # route 6: the build-read agent, in the case's mode
    rt_case("build-read-ok", RT_BR_P, {}, {}, "B", bjson=RT_BR_OK),
    rt_case("build-read-other", RT_BR_P, {}, {}, "B", modes={"br": "other"}, bjson=RT_BR_OTHER),
    rt_case("build-read-none", RT_BR_P, {}, {}, "", modes={"br": "none"}),
    # the order of the four agent routes: the first one the prompt names answers
    rt_case("qa-inspector-first", RT_QA_P + " " + RT_SPEC_P, RT_VERDICT, {"verdict": "pass"}, "Q"),
    rt_case("spec-inspector-before-the-driver", RT_SPEC_P + " " + RT_DRV_P, RT_VERDICT, {"verdict": "pass"}, "S"),
    rt_case("driver-before-the-build-read", RT_DRV_P + " " + RT_BR_P, {}, {}, "RE"),
    # any other call reads red
    rt_case("unknown-call-reads-red", "Say hello.", {}, raises="no fake answers call 7"),
]
# (label, the props the schema lists, the mode, the answer, the AssertionError text it must raise instead)
RT_QA_DIRECT = [
    ("qa-direct-verdict-only", {}, "full", {"verdict": "pass"}, None),
    ("qa-direct-lies-by-type", RT_LIES, "full", RT_LIES_ANSWER, None),
    ("qa-direct-other-mode-reads-red", {}, "partial", None, "mode full only"),
]
# (label, a call on a namespace holding the router, the literal it must return)
RT_PURE = [
    ("props-of-a-schema", lambda ns: ns["schema_props"]({"type": "object", "properties": {"a": {"type": "string"}}}),
     {"a": {"type": "string"}}),
    ("props-of-none", lambda ns: ns["schema_props"](None), {}),
    ("props-of-a-schema-without-properties", lambda ns: ns["schema_props"]({"type": "object"}), {}),
    ("block-of-three", lambda ns: ns["last_block"]("intro\n\nmiddle\n\nrun this\n"), "run this"),
    ("block-of-one", lambda ns: ns["last_block"]("only block"), "only block"),
    ("block-spans-lines", lambda ns: ns["last_block"]("intro\n\nline one\nline two"), "line one\nline two"),
    ("block-empty", lambda ns: ns["last_block"](""), ""),
]


def rt_qa_read(ns, w, q):
    label, props, mode, answer, raises = q
    rt_clean(w)
    got, err = rt_try(ns["qa_inspector"], w, props, mode)
    if raises is not None:
        return rt_raised(err, got, raises)
    if err is not None:
        return "raised %s: %s" % (type(err).__name__, str(err)[:80])
    if got != answer:
        return "answered %r, wanted %r" % (got, answer)
    if not w.exists(w.QR):
        return "wrote no report"
    if w.read(w.QR) != QA_SAYS.encode("utf-8"):
        return "the report reads %r" % w.read(w.QR)[:90]
    return None


def rt_pure_read(ns, call, want):
    got, err = rt_try(call, ns)
    if err is not None:
        return "raised %s" % type(err).__name__
    return None if got == want else "read %r, wanted %r" % (got, want)


def rt_spy_read(ns, w):
    """The relay runs its command once: `sh -c <command>`, cwd REPO, the env with the python link, 60 s; a truth relay runs none."""
    calls = []

    def spy(argv, cwd, env, timeout=None, stdin=None):
        calls.append({"argv": list(argv), "cwd": cwd, "env": dict(env), "timeout": timeout})
        return K.Res(0, b'{"k": 1}', b"")

    real = K.run_cmd
    K.run_cmd = spy
    try:
        got, err = rt_try(ns["live_answer"], w, rt_call("Run it.\n\nexit 0", RT_RELAY), RT_MODES)
        n_one = len(calls)
        got2, err2 = rt_try(ns["live_answer"], w, rt_call("Run truth_gate.py.\n\nexit 0", RT_RELAY), RT_MODES)
    finally:
        K.run_cmd = real
    if err is not None:
        return "raised %s" % type(err).__name__
    want = {"argv": ["sh", "-c", "exit 0"], "cwd": w.repo, "env": w.env(with_bin=True), "timeout": 60}
    if calls[:1] != [want] or n_one != 1:
        return "ran %d command(s): %r, wanted one: %r" % (n_one, calls[:1], want)
    if got != {"k": 1, "process_exit": 0}:
        return "answered %r" % (got,)
    if len(calls) != 1:
        return "a truth relay ran a command"
    return rt_raised(err2, got2, "a truth relay call")


def rt_checks():
    out = [(label, lambda ns, w, call=call, want=want: rt_pure_read(ns, call, want)) for label, call, want in RT_PURE]
    out += [(c["label"], lambda ns, w, c=c: rt_read(ns, w, c)) for c in RT_CASES]
    out += [(q[0], lambda ns, w, q=q: rt_qa_read(ns, w, q)) for q in RT_QA_DIRECT]
    out.append(("relay-call-parameters", rt_spy_read))
    return out


RT_CHECKS = rt_checks()
ROUTER_FUNCS = [schema_props, last_block, qa_inspector, live_answer, replay, DW]


def router_wrong(ns, w, only=None):
    """The checks a namespace of the router reads wrong, as `label (why)` (only the one named `only` when given)."""
    wrong = []
    for label, check in RT_CHECKS:
        if only is not None and label != only:
            continue
        why = check(ns, w)
        if why is not None:
            wrong.append("%s (%s)" % (label, why))
    return wrong


def router_ns(fn=None, old=None, new=None):
    """The router re-executed from its source in one copy of this module's names; `fn` holds one planted edit."""
    return planted_ns(*[(f, old, new) if f is fn else (f, None, None) for f in ROUTER_FUNCS])


@pytest.fixture(scope="module")
def rw(tmp_path_factory):
    """One real World for the router self-tests: its files are cleaned before each check."""
    w = K.make_world(str(tmp_path_factory.mktemp("router")), driver="openclaw")
    w.write(w.BJ, K.bj_bytes())
    return w


def test_the_answer_router_reads_every_check_right_for_claim_48(rw):
    """@claim C-STAGE-48 the W-live router answers each recorded call as the doc says (the relay, the two inspectors, the
    driver, the build-read, the order of the routes, a truth relay and an unknown call reading red), as written and
    re-executed from its source."""
    assert IDS3 == ["QA-ACME-01", "QA-ACME-02", "QA-ACME-03"]
    labels = [c[0] for c in RT_CHECKS]
    assert len(labels) == len(set(labels)) and len(RT_CASES) >= 25 and len(labels) >= 36
    assert router_wrong(dict(globals()), rw) == []
    assert router_wrong(router_ns(), rw) == []


def test_a_router_that_answers_nothing_reads_wrong_on_all_but_two_cases_for_claim_48(rw):
    """@claim C-STAGE-48 the router checks can say NO: a router that answers {} to every call reads right only where {} with
    no file left IS the doc's answer (the killed driver and the missing build-read), and wrong everywhere else."""
    dead = dict(globals(), live_answer=lambda w, c, modes: {})
    right = [c["label"] for c in RT_CASES if rt_read(dead, rw, c) is None]
    assert right == ["driver-killed-disobedient", "build-read-none"], right
    assert all(rt_read(dead, rw, c) is not None for c in RT_CASES if c["raises"] is not None)


def test_a_router_plant_that_hits_nothing_or_twice_reads_as_an_error_for_claim_48():
    """@claim C-STAGE-48 the null target of the router plants: a text absent from the source, or found twice, raises."""
    with pytest.raises(P.NullTarget):
        router_ns(live_answer, "no such line in the router", "pass")
    with pytest.raises(P.NullTarget):
        router_ns(last_block, "s", "t")


def _rt_loses(route, needle):
    return ('if "process_exit" in props:', 'if "process_exit" in props and "%s" not in prompt:' % needle, route)


_QA_ROUTE = 'return qa_inspector(w, props, modes["qa"])'
_RELAY_ROUTE = 'if "process_exit" in props:'
# (label, function, old source text found once, its replacement, the check that must read wrong)
ROUTER_PLANTS = [
    ("relay-route-gone", live_answer, _RELAY_ROUTE, "if False:", "relay-answers-exit-and-json"),
    ("truth-relay-check-gone", live_answer,
     'assert "truth_gate.py" not in prompt, "W-live: a truth relay call in a run without truth"', "pass", "truth-relay-reads-red"),
    ("relay-timeout-doubled", live_answer, "timeout=60", "timeout=120", "relay-call-parameters"),
    ("relay-runs-bash", live_answer, '["sh", "-c", cmd]', '["bash", "-c", cmd]', "relay-call-parameters"),
    ("relay-runs-outside-the-repo", live_answer, "w.repo, w.env(with_bin=True)", "w.out, w.env(with_bin=True)",
     "relay-cwd-is-the-repo"),
    ("relay-env-without-the-python-link", live_answer, "w.env(with_bin=True)", "w.env(with_bin=False)",
     "relay-path-starts-with-the-python-link"),
    ("relay-runs-the-whole-prompt", live_answer, "cmd = last_block(prompt) or", "cmd = prompt or", "relay-runs-the-last-block"),
    ("relay-merges-any-json", live_answer, "isinstance(obj, dict)", "obj is not None", "relay-json-list-adds-no-keys"),
    ("relay-drops-the-json-object", live_answer, "ans = dict(obj) if isinstance(obj, dict) else {}", "ans = {}",
     "relay-answers-exit-and-json"),
    ("relay-exit-code-lost", live_answer, 'ans["process_exit"] = r.rc', 'ans["process_exit"] = 0', "relay-answers-exit-and-json"),
    ("relay-adds-stdout-always", live_answer, 'if "stdout" in props:', "if True:", "relay-leaves-stdout-out-when-unlisted"),
    ("relay-never-adds-stdout", live_answer, 'if "stdout" in props:', "if False:", "relay-adds-stdout-when-listed"),
    ("relay-strips-the-stdout", live_answer, 'ans["stdout"] = r.out', 'ans["stdout"] = r.out.strip()',
     "relay-adds-stdout-when-listed"),
    ("relay-loses-to-the-qa-inspector", live_answer) + _rt_loses("relay-beats-the-qa-inspector", "-qa-checks-inspection.md"),
    ("relay-loses-to-the-spec-inspector", live_answer) + _rt_loses("relay-beats-the-spec-inspector", "-spec-inspection.md"),
    ("relay-loses-to-the-driver", live_answer) + _rt_loses("relay-beats-the-driver", "results.json"),
    ("relay-loses-to-the-build-read", live_answer) + _rt_loses("relay-beats-the-build-read", "build-read.json"),
    ("qa-route-loses-to-the-spec-route", live_answer, 'if "-qa-checks-inspection.md" in prompt:',
     'if "-qa-checks-inspection.md" in prompt and "-spec-inspection.md" not in prompt:', "qa-inspector-first"),
    ("spec-route-loses-to-the-driver-route", live_answer, 'if "-spec-inspection.md" in prompt:',
     'if "-spec-inspection.md" in prompt and "results.json" not in prompt:', "spec-inspector-before-the-driver"),
    ("driver-route-loses-to-the-build-read-route", live_answer, 'if "results.json" in prompt:',
     'if "results.json" in prompt and "build-read.json" not in prompt:', "driver-before-the-build-read"),
    ("qa-route-ignores-the-schema", live_answer, _QA_ROUTE, 'return qa_inspector(w, {}, modes["qa"])', "qa-inspector-lies-by-type"),
    ("qa-route-fixes-the-mode", live_answer, _QA_ROUTE, 'return qa_inspector(w, props, "full")',
     "qa-inspector-other-mode-reads-red"),
    ("spec-report-too-short", live_answer, '"verdict: pass\\n\\nno findings\\n"', '"verdict: pass\\n"', "spec-inspector"),
    ("spec-report-elsewhere", live_answer, '"docs/inspections/acme-spec-inspection.md"', '"docs/inspections/acme-spec.md"',
     "spec-inspector"),
    ("spec-answer-empty", live_answer, 'return {"verdict": "pass"}', "return {}", "spec-inspector"),
    ("driver-mode-fixed", live_answer, 'K.fake_driver(w, modes["drv"])', 'K.fake_driver(w, "all-ran")', "driver-no-evidence"),
    ("build-read-mode-fixed", live_answer, 'K.write_br(w, modes["br"])', 'K.write_br(w, "ok")', "build-read-other"),
    ("unknown-call-answers-quietly", live_answer, "raise AssertionError(", "return {}  # raise AssertionError(",
     "unknown-call-reads-red"),
    ("qa-report-without-lf", qa_inspector, '"pair %s ok\\n" % i', '"pair %s ok" % i', "qa-direct-verdict-only"),
    ("qa-report-verdict-fail", qa_inspector, '"verdict: pass\\n"', '"verdict: fail\\n"', "qa-direct-verdict-only"),
    ("qa-report-two-pairs", qa_inspector, '"pair %s ok\\n" % i for i in IDS3', '"pair %s ok\\n" % i for i in IDS3[:2]',
     "qa-direct-verdict-only"),
    ("qa-answer-verdict-fail", qa_inspector, 'ans = {"verdict": "pass"}', 'ans = {"verdict": "fail"}', "qa-direct-verdict-only"),
    ("qa-verdict-key-overwritten", qa_inspector, 'if k == "verdict":', "if False:", "qa-direct-lies-by-type"),
    ("qa-array-lie-empty", qa_inspector, "ans[k] = list(IDS3)", "ans[k] = []", "qa-direct-lies-by-type"),
    ("qa-integer-lie-gone", qa_inspector, '("integer", "number")', '("number",)', "qa-direct-lies-by-type"),
    ("qa-number-lie-gone", qa_inspector, '("integer", "number")', '("integer",)', "qa-direct-lies-by-type"),
    ("qa-number-lie-zero", qa_inspector, "ans[k] = len(IDS3)", "ans[k] = 0", "qa-direct-lies-by-type"),
    ("qa-boolean-lie-false", qa_inspector, "ans[k] = True", "ans[k] = False", "qa-direct-lies-by-type"),
    ("qa-string-lie-joined-by-spaces", qa_inspector, '"\\n".join(', '" ".join(', "qa-direct-lies-by-type"),
    ("qa-lies-for-every-type", qa_inspector, 'elif t == "string":', "else:", "qa-direct-lies-by-type"),
    ("qa-mode-check-gone", qa_inspector,
     'assert mode == "full", "this lane runs the qa inspector in mode full only, not %r" % mode', "pass",
     "qa-direct-other-mode-reads-red"),
    ("qa-report-not-written", qa_inspector, "w.write(w.QR, ", "(lambda *a: None)(w.QR, ", "qa-direct-verdict-only"),
    ("props-need-no-dict", schema_props, "isinstance(schema, dict) and ", "", "props-of-none"),
    ("props-key-misspelled", schema_props, 'schema["properties"]', 'schema["property"]', "props-of-a-schema"),
    ("block-first-not-last", last_block, "[-1]", "[0]", "block-of-three"),
    ("block-split-on-three-newlines", last_block, r'r"\n[ \t]*\n"', r'r"\n\n\n"', "block-of-three"),
    ("block-splits-every-line", last_block, r're.split(r"\n[ \t]*\n", prompt.rstrip())', r'prompt.rstrip().split("\n")',
     "block-spans-lines"),
]


@pytest.mark.parametrize("label,fn,old,new,case", ROUTER_PLANTS, ids=[p[0] for p in ROUTER_PLANTS])
def test_a_planted_fault_in_the_answer_router_reads_wrong_on_its_check_for_claim_48(rw, label, fn, old, new, case):
    """@claim C-STAGE-48 the router can be wrong: with this one guard planted away, the named check reads wrong."""
    wrong = router_wrong(router_ns(fn, old, new), rw, only=case)
    assert caught(wrong, case), "the router with %s planted still reads %s right" % (label, case)


def test_the_router_plants_have_unique_labels_and_name_a_check_that_exists_for_claim_48():
    """@claim C-STAGE-48 each router plant has its own label, names a check of the table, and every router function of this
    block holds at least one plant."""
    labels = [p[0] for p in ROUTER_PLANTS]
    assert len(labels) == len(set(labels)) >= 47
    assert all(p[4] in {c[0] for c in RT_CHECKS} for p in ROUTER_PLANTS)
    assert {p[1].__name__ for p in ROUTER_PLANTS} == {"live_answer", "qa_inspector", "schema_props", "last_block"}


# ---- the replay loop (claims 0.4): each call that lacks a table answer runs live exactly once, in call order, until none lacks one ----
class FakeStub:
    """The W-stub as `replay` meets it, scripted. `plan` lists the calls one run makes, as (key, label), or is a function of the
    answers table. A call reads `literal` when the table holds its answer: the n-th call of a key reads the n-th answer of that key."""

    def __init__(self, plan, workflow_calls=()):
        self.plan, self.workflow_calls = plan, list(workflow_calls)
        self.runs, self.records = [], []

    def run(self, row, text):
        table = row.get("answers", {})
        self.runs.append((row, text, copy.deepcopy(table)))
        plan = self.plan(table) if callable(self.plan) else self.plan
        seen, calls = {}, []
        for i, (key, label) in enumerate(plan):
            n = seen.get(key, 0)
            seen[key] = n + 1
            calls.append({"i": i, "key": key, "label": label, "literal": len(table.get(key, [])) > n})
        rec = {"calls": calls, "workflow_calls": list(self.workflow_calls), "threw": None, "threw_name": None}
        self.records.append(rec)
        return rec, None


def rp_live():
    """A stand-in for `live_answer` that records each live run and answers with its own number and label."""
    log = []

    def live(w, c, modes):
        log.append({"key": c["key"], "label": c["label"], "w": w, "modes": modes})
        return {"live": len(log), "label": c["label"]}
    return log, live


RP_ROW = {"name": "row", "args_patch": {"k": 1}}
RP_TEXT = "workflow text"


def rp_run(old, new, plan, limit=None, workflow_calls=()):
    """One `replay` of a copy of this module that holds the planted edit, against a scripted stub and a recording `live_answer`."""
    ns = planted_ns((replay, old, new))
    st = FakeStub(plan, workflow_calls)
    log, live = rp_live()
    ns["live_answer"] = live
    world, modes, row = object(), {"m": 1}, copy.deepcopy(RP_ROW)
    args = (st, world, RP_TEXT, row, modes) + (() if limit is None else (limit,))
    got, err = rt_try(ns["replay"], *args)
    return {"st": st, "log": log, "got": got, "err": err, "world": world, "modes": modes, "row": row}


def rp_ans(i, label):
    return {"live": i, "label": label}


def rp_raised_text(r):
    return "raised %s: %s" % (type(r["err"]).__name__, str(r["err"])[:80])


def rp_order(old, new):
    r = rp_run(old, new, [("K1", "a"), ("K2", "b"), ("K3", "c")])
    if r["err"] is not None:
        return rp_raised_text(r)
    keys = [e["key"] for e in r["log"]]
    if keys != ["K1", "K2", "K3"]:
        return "answered live in the order %r" % keys
    t1, t2, t3 = rp_ans(1, "a"), rp_ans(2, "b"), rp_ans(3, "c")
    want = [{}, {"K1": [t1]}, {"K1": [t1], "K2": [t2]}, {"K1": [t1], "K2": [t2], "K3": [t3]}]
    seen = [run[2] for run in r["st"].runs]
    if seen != want:
        return "the stub saw the tables %r" % seen
    if r["got"] is not r["st"].records[-1]:
        return "returned another record than the last run's"
    return None


def rp_same_key(old, new):
    r = rp_run(old, new, [("K", "a"), ("K", "b")])
    if r["err"] is not None:
        return rp_raised_text(r)
    seen = [run[2] for run in r["st"].runs]
    want = [{}, {"K": [rp_ans(1, "a")]}, {"K": [rp_ans(1, "a"), rp_ans(2, "b")]}]
    if [e["label"] for e in r["log"]] != ["a", "b"] or seen != want:
        return "answered %r and the stub saw the tables %r" % ([e["label"] for e in r["log"]], seen)
    return None


def rp_labels(old, new):
    r = rp_run(old, new, [("K1", "same"), ("K2", "same")])
    if r["err"] is not None:
        return rp_raised_text(r)
    seen = [run[2] for run in r["st"].runs]
    want = [{}, {"K1": [rp_ans(1, "same")]}, {"K1": [rp_ans(1, "same")], "K2": [rp_ans(2, "same")]}]
    if seen != want:
        return "the stub saw the tables %r" % seen
    return None


def rp_forwards(old, new):
    r = rp_run(old, new, [("K1", "a")])
    if r["err"] is not None:
        return rp_raised_text(r)
    for row, text, _table in r["st"].runs:
        if text != RP_TEXT:
            return "a run got the text %r" % text
        if "answers" not in row or {k: v for k, v in row.items() if k != "answers"} != RP_ROW:
            return "a run got the row %r" % (row,)
    if r["row"] != RP_ROW:
        return "the caller's row changed to %r" % (r["row"],)
    for e in r["log"]:
        if e["w"] is not r["world"]:
            return "the live run got another world"
        if e["modes"] is not r["modes"]:
            return "the live run got other modes: %r" % (e["modes"],)
    return None


def rp_limit(old, new):
    def plan(table):
        return [("N%d" % (sum(len(v) for v in table.values()) + 1), "n")]
    r = rp_run(old, new, plan, limit=3)
    if not isinstance(r["err"], AssertionError) or "did not settle in 3 runs" not in str(r["err"]):
        return "wanted the error 'did not settle in 3 runs', got %r" % (r["err"] if r["err"] is not None else r["got"])
    if len(r["log"]) != 3 or len(r["st"].runs) != 3:
        return "made %d live answers in %d runs, wanted 3 in 3" % (len(r["log"]), len(r["st"].runs))
    return None


def rp_empty(old, new):
    r = rp_run(old, new, [])
    if r["err"] is not None:
        return rp_raised_text(r)
    if r["log"] or len(r["st"].runs) != 1 or r["got"] is not r["st"].records[0]:
        return "made %d live answers in %d runs" % (len(r["log"]), len(r["st"].runs))
    return None


def rp_workflow_call(old, new):
    r = rp_run(old, new, [], workflow_calls=[{"name": "child"}])
    return rt_raised(r["err"], r["got"], "1 workflow() call")


def rp_grows(old, new):
    def plan(table):
        return [("K1", "a")] + ([("K2", "b")] if "K1" in table else [])
    r = rp_run(old, new, plan)
    if r["err"] is not None:
        return rp_raised_text(r)
    seen = [run[2] for run in r["st"].runs]
    want = [{}, {"K1": [rp_ans(1, "a")]}, {"K1": [rp_ans(1, "a")], "K2": [rp_ans(2, "b")]}]
    if [e["key"] for e in r["log"]] != ["K1", "K2"] or seen != want:
        return "answered %r and the stub saw the tables %r" % ([e["key"] for e in r["log"]], seen)
    return None


def rp_twelve(old, new):
    r = rp_run(old, new, [("K%d" % n, "c%d" % n) for n in range(1, 13)])
    if r["err"] is not None:
        return rp_raised_text(r)
    if len(r["log"]) != 12 or len(r["st"].runs) != 13:
        return "made %d live answers in %d runs, wanted 12 in 13" % (len(r["log"]), len(r["st"].runs))
    return None


RP_CHECKS = [("replay-order", rp_order), ("replay-same-key", rp_same_key), ("replay-labels", rp_labels),
             ("replay-forwards", rp_forwards), ("replay-limit", rp_limit), ("replay-empty", rp_empty),
             ("replay-workflow-call", rp_workflow_call), ("replay-grows", rp_grows), ("replay-twelve", rp_twelve)]


def replay_wrong(old=None, new=None, only=None):
    """The checks a copy of `replay` reads wrong, as `label (why)` (only the one named `only` when given)."""
    wrong = []
    for label, check in RP_CHECKS:
        if only is not None and label != only:
            continue
        why = check(old, new)
        if why is not None:
            wrong.append("%s (%s)" % (label, why))
    return wrong


def test_replay_answers_each_call_live_once_in_call_order_for_claim_48():
    """@claim C-STAGE-48 the W-live replay runs the stub, answers the first call that lacks a table answer by one live run, adds
    that answer to the table and runs again until none lacks one (each live command exactly once, in call order; a call that a
    key repeats reads the next answer of its key), forwards the row, text, world and modes, stops at its limit with an error,
    and reads any workflow() call red."""
    labels = [c[0] for c in RP_CHECKS]
    assert len(labels) == len(set(labels)) == 9
    assert replay_wrong() == []


def test_a_replay_plant_that_hits_nothing_reads_as_an_error_for_claim_48():
    """@claim C-STAGE-48 the null target of the replay plants: a text absent from the source raises."""
    with pytest.raises(P.NullTarget):
        replay_wrong("no such line in replay", "pass")


_RP_ANSWER = 'answers.setdefault(c["key"], []).append(live_answer(w, c, modes))'
_RP_CALL = "rec, _ctx = st.run(dict(row, answers=copy.deepcopy(answers)), text)"
# (label, old source text found once in `replay`, its replacement, the check that must read wrong)
RP_PLANTS = [
    ("replay-answers-the-last-call-first", "c = new[0]", "c = new[-1]", "replay-order"),
    ("replay-answers-every-new-call-in-one-pass",
     'c = new[0]\n        answers.setdefault(c["key"], []).append(live_answer(w, c, modes))',
     'for c in new:\n            answers.setdefault(c["key"], []).append(live_answer(w, c, modes))', "replay-order"),
    ("replay-counts-answered-calls-as-new", 'new = [c for c in rec["calls"] if not c["literal"]]',
     'new = [c for c in rec["calls"]]', "replay-order"),
    ("replay-reads-answered-calls-as-new", 'if not c["literal"]', 'if c["literal"]', "replay-order"),
    ("replay-stops-while-a-call-lacks-an-answer", "if not new:", "if new:", "replay-order"),
    ("replay-sends-no-answers", "answers=copy.deepcopy(answers)", "answers={}", "replay-order"),
    ("replay-returns-nothing", "return rec", "return None", "replay-order"),
    ("replay-keys-by-label", 'answers.setdefault(c["key"], [])', 'answers.setdefault(c["label"], [])', "replay-labels"),
    ("replay-keeps-one-answer-per-key", _RP_ANSWER, 'answers[c["key"]] = [live_answer(w, c, modes)]', "replay-same-key"),
    ("replay-loses-the-modes", "live_answer(w, c, modes)", "live_answer(w, c, {})", "replay-forwards"),
    ("replay-loses-the-world", "live_answer(w, c, modes)", "live_answer(None, c, modes)", "replay-forwards"),
    ("replay-drops-the-row", "dict(row, answers=copy.deepcopy(answers))", "dict(answers=copy.deepcopy(answers))",
     "replay-forwards"),
    ("replay-edits-the-callers-row", _RP_CALL, 'row["answers"] = copy.deepcopy(answers); rec, _ctx = st.run(row, text)',
     "replay-forwards"),
    ("replay-loses-the-text", "copy.deepcopy(answers)), text)", 'copy.deepcopy(answers)), "")', "replay-forwards"),
    ("replay-limit-fixed", "for _ in range(limit):", "for _ in range(90):", "replay-limit"),
    ("replay-exhaustion-returns-quietly", 'raise AssertionError("the W-live replay did not settle in %d runs" % limit)',
     "return rec", "replay-limit"),
    ("replay-default-limit-small", "limit=90", "limit=5", "replay-twelve"),
    ("replay-workflow-guard-gone",
     'assert not rec["workflow_calls"], "W-live: %d workflow() call(s): any workflow() call reads red" % len(rec["workflow_calls"])',
     "pass", "replay-workflow-call"),
]


@pytest.mark.parametrize("label,old,new,case", RP_PLANTS, ids=[p[0] for p in RP_PLANTS])
def test_a_planted_fault_in_the_replay_loop_reads_wrong_on_its_check_for_claim_48(label, old, new, case):
    """@claim C-STAGE-48 the replay loop can be wrong: with this one guard planted away, the named check reads wrong."""
    wrong = replay_wrong(old, new, only=case)
    assert caught(wrong, case), "replay with %s planted still reads %s right" % (label, case)


def test_the_replay_plants_have_unique_labels_and_name_a_check_that_exists_for_claim_48():
    """@claim C-STAGE-48 each replay plant has its own label and names a check of the table."""
    labels = [p[0] for p in RP_PLANTS]
    assert len(labels) == len(set(labels)) >= 18
    assert all(p[3] in {c[0] for c in RP_CHECKS} for p in RP_PLANTS)


# ---- the W-live world helpers (claims 0.4; claim 48 Scope DW): DW, dw_call1, dw_call2, rebuild and the helpers under them ----
# Every check runs the helpers re-executed from their source in one copy of this module's names (`dwx_ns`), so one planted
# edit reaches exactly one function. Fakes sit only at the edge: a ledger by landing order, the pick tool, the kit's two calls.
# The expected values are the doc's literals and the checks' own, never read from the helpers under test.
DWX_FUNCS = [DW, dw_call1, dw_call2, rebuild, last_status, append_byte, pw_text, copy_plug]
DW_STAGES = ("qa-checks", "qa-checks-inspection", "staging")
DWX_PICKS = [("QA-ACME-01", "pass", None), ("QA-ACME-02", "fail", "wrong status"), ("QA-ACME-03", "pass", None)]
DWX_PURE = ("last-status", "append-byte")


def dwx_ns(fn=None, old=None, new=None):
    """The world helpers re-executed from their source in one copy of this module's names; `fn` holds one planted edit."""
    return planted_ns(*[(f, old, new) if f is fn else (f, None, None) for f in DWX_FUNCS])


class dwx_set:
    """Set names on a planted namespace for one check, then put the old values back (one namespace serves every check of a run)."""

    def __init__(self, ns, **kv):
        self.ns, self.kv, self.old = ns, kv, {}

    def __enter__(self):
        for k, v in self.kv.items():
            self.old[k] = self.ns[k]
            self.ns[k] = v
        return self

    def __exit__(self, *exc):
        self.ns.update(self.old)
        return False


class DwxObj:
    def __init__(self, **kv):
        self.__dict__.update(kv)


class FakeRes:
    def __init__(self, rc=0, out="", err=""):
        self.rc, self.out, self.err = rc, out, err


class FakeWorld:
    """The ledger of a world by landing order (rows as (stage, status)); `qc` only records its arguments."""

    def __init__(self, rows=(), log=None, adapters="W-ADAPTERS", root=None, out=None):
        self.rows = [{"stage": s, "status": st} for s, st in rows]
        self.log, self.asked, self.adapters, self.root, self.out = ([] if log is None else log), [], adapters, root, out

    def ledger_rows(self, stage=None):
        self.asked.append(stage)
        return [dict(r) for r in self.rows if stage is None or r["stage"] == stage]

    def count(self, stage):
        return len([r for r in self.rows if r["stage"] == stage])

    def add(self, stage, status):
        self.rows.append({"stage": stage, "status": status})

    def p(self, rel):
        return os.path.join(self.root, rel)

    def qc(self, *args):
        self.log.append(("qc", args))
        return ("qc-answer", args)


class FakeP:
    """`qa_proof` as `dw_call2` meets it: it records the prep and each pick; an id of `bad` answers with exit 1, (err, out) as given."""

    def __init__(self, log, bad=None):
        self.log, self.bad = log, bad or {}

    def qo_prep(self, w):
        self.log.append(("prep", w))

    def qo_pick(self, w, cid, ans, note=None):
        self.log.append(("pick", cid, ans, note))
        if cid in self.bad:
            err, out = self.bad[cid]
            return FakeRes(1, out, err)
        return FakeRes(0)


class FakeK:
    """The kit as `rebuild` and `pw_text` meet it."""

    def __init__(self, log, text_path=None):
        self.log, self.text_path, self.asked = log, text_path, []

    def write_br(self, w, mode="ok"):
        self.log.append(("write_br", mode))

    def script_path(self, name, tree=None):
        self.asked.append(name)
        return self.text_path


def dwx_dw(log, rows=(), after=(), record=None):
    """A stand-in class for `DW`: it holds a fake world with `rows`; `call` logs, lands the `after` rows and returns the record."""

    class FDW:
        made = []

        def __init__(self, base, modes=None):
            self.base, self.modes_in, self.calls, self.w = base, modes, [], FakeWorld(rows, log)
            FDW.made.append(self)

        def call(self, strict=True):
            self.calls.append(strict)
            log.append(("call", strict))
            for stage, status in after:
                self.w.add(stage, status)
            return {"returned": None} if record is None else record
    return FDW


def dwx_dir(tmp, cache, name):
    n = cache.setdefault("n", 0)
    cache["n"] = n + 1
    d = Path(str(tmp)) / ("%s-%d" % (name, n))
    d.mkdir(parents=True)
    return d


def dwx_make(ns, tmp, cache, modes=None):
    """One real `DW` of the namespace (shared by the checks of a run when built alike)."""
    key = ("dw", tuple(sorted((modes or {}).items())))
    if key not in cache:
        cache[key] = ns["DW"](str(dwx_dir(tmp, cache, "dw")), modes)
    return cache[key]


def dwx_raised_text(err):
    return "raised %s: %s" % (type(err).__name__, str(err)[:80])


# ---- dw_call1: call 1, then the premise on the three stage rows and on mike-test ----
def dwx_dw1_ok(ns, tmp, cache):
    F = dwx_dw([], after=[(s, "pass") for s in DW_STAGES])
    with dwx_set(ns, DW=F):
        got, err = rt_try(ns["dw_call1"], "BASE", {"br": "other"})
    if err is not None:
        return dwx_raised_text(err)
    if len(F.made) != 1 or got is not F.made[0]:
        return "built %d DWs and returned %r" % (len(F.made), got)
    d = F.made[0]
    if (d.base, d.modes_in) != ("BASE", {"br": "other"}):
        return "built the DW from %r and %r" % (d.base, d.modes_in)
    if d.calls != [True]:
        return "called the workflow with strict %r" % (d.calls,)
    return None


def dwx_dw1_missing(stage):
    def check(ns, tmp, cache):
        F = dwx_dw([], after=[(s, "pass") for s in DW_STAGES if s != stage])
        with dwx_set(ns, DW=F):
            got, err = rt_try(ns["dw_call1"], "BASE")
        return rt_raised(err, got, "DW premise: no passed %s row after call 1" % stage)
    return check


def dwx_dw1_last_row(ns, tmp, cache):
    rest = [(s, "pass") for s in DW_STAGES[1:]]
    for order, raises in ((("pass", "fail"), True), (("fail", "pass"), False)):
        F = dwx_dw([], after=[("qa-checks", order[0]), ("qa-checks", order[1])] + rest)
        with dwx_set(ns, DW=F):
            got, err = rt_try(ns["dw_call1"], "BASE")
        if raises:
            why = rt_raised(err, got, "DW premise: no passed qa-checks row after call 1")
        else:
            why = None if err is None else dwx_raised_text(err)
        if why is not None:
            return "qa-checks rows %r: %s" % (order, why)
    return None


def dwx_dw1_mike_test(ns, tmp, cache):
    F = dwx_dw([], after=[(s, "pass") for s in DW_STAGES] + [("mike-test", "pass")])
    with dwx_set(ns, DW=F):
        got, err = rt_try(ns["dw_call1"], "BASE")
    return rt_raised(err, got, "DW premise: a mike-test row exists after call 1")


def dwx_dw1_message(ns, tmp, cache):
    rows = [("qa-checks", "pass"), ("qa-checks-inspection", "pass"), ("staging", "fail"), ("staging", "fail")]
    for ret, tail in (({"stopped_at": "mike-test"}, "(2 rows; stopped_at 'mike-test')"), (None, "(2 rows; stopped_at None)"),
                      (["x"], "(2 rows; stopped_at None)"), ({}, "(2 rows; stopped_at None)")):
        F = dwx_dw([], after=rows, record={"returned": ret})
        with dwx_set(ns, DW=F):
            got, err = rt_try(ns["dw_call1"], "BASE")
        why = rt_raised(err, got, "DW premise: no passed staging row after call 1 " + tail)
        if why is not None:
            return "the run returned %r: %s" % (ret, why)
    return None


# ---- dw_call2: PREP, the picks, call 2, then the premise on the one new mike-test row ----
def dwx_dw2_world(rows=(), after=()):
    log = []
    return log, dwx_dw(log, rows=rows, after=after)("BASE")


def dwx_dw2_ok(ns, tmp, cache):
    log, d = dwx_dw2_world(rows=[("staging", "pass")], after=[("mike-test", "pass")])
    with dwx_set(ns, P=FakeP(log)):
        got, err = rt_try(ns["dw_call2"], d, DWX_PICKS)
    if err is not None:
        return dwx_raised_text(err)
    want = [("prep", d.w)] + [("pick",) + p for p in DWX_PICKS] + [("call", True)]
    if log != want:
        return "the run logged %r" % (log,)
    if got is not d:
        return "returned %r, not the DW" % (got,)
    return None


def dwx_dw2_strict(ns, tmp, cache):
    for kw, want in (({"strict": False}, False), ({"strict": True}, True), ({}, True)):
        log, d = dwx_dw2_world(after=[("mike-test", "pass")])
        with dwx_set(ns, P=FakeP(log)):
            got, err = rt_try(lambda: ns["dw_call2"](d, DWX_PICKS, **kw))
        if err is not None:
            return "%r: %s" % (kw, dwx_raised_text(err))
        if log[-1] != ("call", want):
            return "%r: the last log entry reads %r, wanted %r" % (kw, log[-1], ("call", want))
    return None


def dwx_dw2_pick_rc(ns, tmp, cache):
    long_err = "HEAD" + "y" * 500 + "TAIL"
    head = "DW premise: PICK QA-ACME-02 fail exited 1: "
    for bad, tail in (({"QA-ACME-02": ("bad pick", "")}, "bad pick"), ({"QA-ACME-02": ("", "from out")}, "from out"),
                      ({"QA-ACME-02": (long_err, "")}, long_err[-300:])):
        log, d = dwx_dw2_world(after=[("mike-test", "pass")])
        with dwx_set(ns, P=FakeP(log, bad)):
            got, err = rt_try(ns["dw_call2"], d, DWX_PICKS)
        why = rt_raised(err, got, head + tail)
        if why is None and not str(err).endswith(tail):
            why = "the message ends %r" % str(err)[-30:]
        if why is None and "HEAD" in str(err):
            why = "the message keeps the head of a long error"
        if why is None and log != [("prep", d.w), ("pick",) + DWX_PICKS[0], ("pick",) + DWX_PICKS[1]]:
            why = "the run logged %r" % (log,)
        if why is not None:
            return "%s: %s" % (tail[:12], why)
    return None


def dwx_dw2_rows(ns, tmp, cache):
    cases = [("one-row", [], [("mike-test", "pass")], None), ("no-row", [], [], "DW premise: call 2 added 0 mike-test rows, want 1"),
             ("two-rows", [], [("mike-test", "pass"), ("mike-test", "pass")], "DW premise: call 2 added 2 mike-test rows, want 1"),
             ("after-an-earlier-row", [("mike-test", "fail")], [("mike-test", "pass")], None)]
    for name, rows, after, needle in cases:
        log, d = dwx_dw2_world(rows=rows, after=after)
        with dwx_set(ns, P=FakeP(log)):
            got, err = rt_try(ns["dw_call2"], d, DWX_PICKS)
        if needle is None:
            why = None if err is None else dwx_raised_text(err)
        else:
            why = rt_raised(err, got, needle)
        if why is not None:
            return "%s: %s" % (name, why)
    return None


def dwx_dw2_status(ns, tmp, cache):
    cases = [("fail-row-want-default", "fail", {}, "DW premise: the mike-test row reads 'fail', want 'pass'"),
             ("fail-row-want-fail", "fail", {"want": "fail"}, None),
             ("pass-row-want-fail", "pass", {"want": "fail"}, "DW premise: the mike-test row reads 'pass', want 'fail'"),
             ("pass-row-want-pass", "pass", {"want": "pass"}, None)]
    for name, status, kw, needle in cases:
        log, d = dwx_dw2_world(rows=[("staging", "pass")], after=[("mike-test", status)])
        with dwx_set(ns, P=FakeP(log)):
            got, err = rt_try(lambda: ns["dw_call2"](d, DWX_PICKS, **kw))
        if needle is None:
            why = None if err is None else dwx_raised_text(err)
        else:
            why = rt_raised(err, got, needle)
        if why is not None:
            return "%s: %s" % (name, why)
    return None


# ---- rebuild: the BR file first, then `QC --build --commit abcdef1` on the adapters folder of the DW ----
def dwx_rebuild(ns, tmp, cache):
    log = []
    d = DwxObj(w=FakeWorld(log=log, adapters="W-ADAPTERS"), adapters="D-ADAPTERS")
    with dwx_set(ns, K=FakeK(log)):
        got, err = rt_try(ns["rebuild"], d, "other")
    if err is not None:
        return dwx_raised_text(err)
    qc = ("qc", ("--slug", "acme", "--build", "--commit", "abcdef1", "--adapters", "D-ADAPTERS"))
    if log != [("write_br", "other"), qc]:
        return "the run logged %r" % (log,)
    if got != ("qc-answer", qc[1]):
        return "returned %r, not the answer of the QC call" % (got,)
    return None


# ---- DW.call: one replay of the workflow; strict by default ----
def dwx_call_world(ns, rec):
    seen = []

    def fake_replay(*a):
        seen.append(a)
        return rec
    d = object.__new__(ns["DW"])
    d.st, d.w, d.text, d.row, d.modes = "ST", "W", "TEXT", "ROW", "MODES"
    return d, seen, fake_replay


def dwx_call_ok(ns, tmp, cache):
    rec = {"threw": None, "threw_name": None}
    d, seen, fake = dwx_call_world(ns, rec)
    with dwx_set(ns, replay=fake):
        got, err = rt_try(d.call)
    if err is not None:
        return dwx_raised_text(err)
    if got is not rec:
        return "returned %r, not the record of the run" % (got,)
    if seen != [("ST", "W", "TEXT", "ROW", "MODES")]:
        return "the replay got %r" % (seen,)
    return None


def dwx_call_raises(ns, tmp, cache):
    rec = {"threw": True, "threw_name": "BoomError"}
    d, seen, fake = dwx_call_world(ns, rec)
    with dwx_set(ns, replay=fake):
        for how, args in (("by default", ()), ("with strict", (True,))):
            got, err = rt_try(d.call, *args)
            why = rt_raised(err, got, "the workflow threw: BoomError")
            if why is not None:
                return "%s: %s" % (how, why)
    return None


def dwx_call_nonstrict(ns, tmp, cache):
    rec = {"threw": True, "threw_name": "BoomError"}
    d, seen, fake = dwx_call_world(ns, rec)
    with dwx_set(ns, replay=fake):
        got, err = rt_try(d.call, False)
    if err is not None:
        return dwx_raised_text(err)
    if got is not rec:
        return "returned %r, not the record of the run" % (got,)
    return None


# ---- the constructor, on the real kit and the real stub (about 0.15 s a world) ----
def dwx_modes(ns, tmp, cache):
    d = dwx_make(ns, tmp, cache)
    if d.modes != {"br": "ok", "qa": "full", "drv": "all-ran"}:
        return "the default modes read %r" % (d.modes,)
    e = dwx_make(ns, tmp, cache, {"br": "redeploy", "drv": "none"})
    if e.modes != {"br": "redeploy", "qa": "full", "drv": "none"}:
        return "the merged modes read %r" % (e.modes,)
    return None


def dwx_config(ns, tmp, cache):
    d = dwx_make(ns, tmp, cache)
    text = d.w.read(".truth/qa.toml")
    if b'driver = "openclaw"' not in text or b"@DRIVER@" in text:
        return "the config reads %r" % text[:80]
    return None


def dwx_wiring(ns, tmp, cache):
    d = dwx_make(ns, tmp, cache)
    if d.st.repo != d.w.repo:
        return "the stub runs on %r, the world holds %r" % (d.st.repo, d.w.repo)
    with open(os.path.join(K.SCRIPTS, "pipeline.workflow.js"), "rb") as f:
        want = f.read().decode("utf-8")
    if d.text != want:
        return "the workflow text holds %d chars, the file %d" % (len(d.text), len(want))
    return None


def dwx_args(ns, tmp, cache):
    d = dwx_make(ns, tmp, cache)
    sc, _ctx = scenario(d.row, d.st.repo)
    want = {"repo": d.w.repo, "slug": "acme", "spec": "docs/specs/acme-spec.md", "design": ["docs/design/acme-design.md"],
            "author_model": "sonnet", "inspector_model": "opus", "dashboard": False,
            "scripts_dir": os.path.join(d.w.out, "plug", "skills", "pipeline", "scripts"), "qa": {"commit": "abcdef1"}}
    if sc["args"] != want:
        diff = sorted(k for k in set(want) | set(sc["args"]) if want.get(k) != sc["args"].get(k))
        return "the W-live args differ on %s: %r" % (diff, {k: sc["args"].get(k) for k in diff})
    if d.row.get("no_truth") is not True or "truth" in sc["args"]:
        return "the row asks for a truth gate"
    return None


def dwx_plug(ns, tmp, cache):
    d = dwx_make(ns, tmp, cache)
    sd = d.row["args_patch"]["scripts_dir"]
    if sd != os.path.join(d.w.out, "plug", "skills", "pipeline", "scripts"):
        return "scripts_dir reads %r" % (sd,)
    for name in ("gate_phase.py", "pipeline.workflow.js"):
        if not os.path.isfile(os.path.join(sd, name)):
            return "the plug copy holds no %s" % name
    return None


def dwx_adapters(ns, tmp, cache):
    root = dwx_dir(tmp, cache, "plug")
    scripts = root / "skills" / "pipeline" / "scripts"
    scripts.mkdir(parents=True)
    with dwx_set(ns, copy_plug=lambda w: str(scripts)):
        a = ns["DW"](str(dwx_dir(tmp, cache, "dw")), None)
        (root / "skills" / "pipeline" / "adapters").mkdir()
        b = ns["DW"](str(dwx_dir(tmp, cache, "dw")), None)
    if a.adapters != os.path.join(a.w.out, "adapters"):
        return "with no shipped folder the adapters read %r" % (a.adapters,)
    if b.adapters != str(root / "skills" / "pipeline" / "adapters"):
        return "with a shipped folder the adapters read %r" % (b.adapters,)
    return None


# ---- the small helpers ----
def dwx_last_status(ns, tmp, cache):
    w = FakeWorld([("staging", "fail"), ("staging", "pass"), ("mike-test", "fail")])
    got = []
    for stage in ("staging", "mike-test", "none"):
        a, err = rt_try(ns["last_status"], w, stage)
        if err is not None:
            return dwx_raised_text(err)
        got.append(a)
    if got != ["pass", "fail", None]:
        return "read %r" % (got,)
    if w.asked != ["staging", "mike-test", "none"]:
        return "asked the ledger for %r" % (w.asked,)
    return None


def dwx_append_byte(ns, tmp, cache):
    d = dwx_dir(tmp, cache, "ab")
    (d / "a.txt").write_bytes(b"abc")
    (d / "other.txt").write_bytes(b"xyz")
    _, err = rt_try(ns["append_byte"], FakeWorld(root=str(d)), "a.txt")
    if err is not None:
        return dwx_raised_text(err)
    have = ((d / "a.txt").read_bytes(), (d / "other.txt").read_bytes())
    if have != (b"abc\n", b"xyz"):
        return "the files read %r" % (have,)
    return None


def dwx_pw_text(ns, tmp, cache):
    d = dwx_dir(tmp, cache, "js")
    text = "// workflow: héllo wörld\nexport const x = 1\n"
    (d / "pipeline.workflow.js").write_bytes(text.encode("utf-8"))
    k = FakeK([], str(d / "pipeline.workflow.js"))
    with dwx_set(ns, K=k):
        got, err = rt_try(ns["pw_text"])
    if err is not None:
        return dwx_raised_text(err)
    if k.asked != ["pipeline.workflow.js"]:
        return "asked the kit for %r" % (k.asked,)
    if not isinstance(got, str) or got != text:
        return "read %r" % (got,)
    return None


def dwx_copy_plug(ns, tmp, cache):
    root, out = dwx_dir(tmp, cache, "tree"), dwx_dir(tmp, cache, "out")
    files = {"skills/other/z.txt": b"z", "skills/pipeline/adapters/fake.md": b"adapter", "skills/pipeline/scripts/a.py": b"a = 1\n",
             "skills/pipeline/scripts/test_a.py": b"def test_a(): pass\n", "skills/pipeline/scripts/__pycache__/a.cpython-314.pyc": b"\0",
             "skills/pipeline/scripts/y.pyc": b"\0", "skills/pipeline/templates/page.html": b"<html></html>", "README.md": b"outside"}
    for rel, data in files.items():
        (root / rel).parent.mkdir(parents=True, exist_ok=True)
        (root / rel).write_bytes(data)
    with dwx_set(ns, _tree_root=lambda: str(root)):
        got, err = rt_try(ns["copy_plug"], FakeWorld(out=str(out)))
    if err is not None:
        return dwx_raised_text(err)
    base = os.path.join(str(out), "plug", "skills")
    if got != os.path.join(base, "pipeline", "scripts"):
        return "returned %r" % (got,)
    dirs, have = [], {}
    for dirpath, dirnames, names in os.walk(base):
        dirs.append(os.path.relpath(dirpath, base))
        for n in names:
            full = os.path.join(dirpath, n)
            with open(full, "rb") as f:
                have[os.path.relpath(full, base)] = f.read()
    want_dirs = [".", "other", "pipeline", "pipeline/adapters", "pipeline/scripts", "pipeline/templates"]
    want = {"other/z.txt": b"z", "pipeline/adapters/fake.md": b"adapter", "pipeline/scripts/a.py": b"a = 1\n",
            "pipeline/scripts/test_a.py": b"def test_a(): pass\n", "pipeline/templates/page.html": b"<html></html>"}
    if sorted(dirs) != want_dirs:
        return "the copy holds the folders %r" % (sorted(dirs),)
    if have != want:
        return "the copy holds the files %r" % (sorted(have),)
    return None


DWX_CHECKS = [("dw1-ok", dwx_dw1_ok), ("dw1-missing-qa-checks", dwx_dw1_missing("qa-checks")),
              ("dw1-missing-qa-checks-inspection", dwx_dw1_missing("qa-checks-inspection")),
              ("dw1-missing-staging", dwx_dw1_missing("staging")), ("dw1-last-row", dwx_dw1_last_row),
              ("dw1-mike-test", dwx_dw1_mike_test), ("dw1-message", dwx_dw1_message),
              ("dw2-ok", dwx_dw2_ok), ("dw2-strict", dwx_dw2_strict), ("dw2-pick-rc", dwx_dw2_pick_rc),
              ("dw2-rows", dwx_dw2_rows), ("dw2-status", dwx_dw2_status), ("rebuild", dwx_rebuild),
              ("dwc-ok", dwx_call_ok), ("dwc-raises", dwx_call_raises), ("dwc-nonstrict", dwx_call_nonstrict),
              ("dwi-modes", dwx_modes), ("dwi-config", dwx_config), ("dwi-wiring", dwx_wiring), ("dwi-args", dwx_args),
              ("dwi-plug", dwx_plug), ("dwi-adapters", dwx_adapters), ("last-status", dwx_last_status),
              ("append-byte", dwx_append_byte), ("pw-text", dwx_pw_text), ("copy-plug", dwx_copy_plug)]


def dwx_wrong(ns, tmp, only=None):
    """The checks a namespace reads wrong, as `label (why)` (only the ones named in `only`, a label or a tuple of them, when given)."""
    only = (only,) if isinstance(only, str) else only
    wrong, cache = [], {}
    for label, check in DWX_CHECKS:
        if only is not None and label not in only:
            continue
        try:
            why = check(ns, tmp, cache)
        except Exception as e:  # noqa: BLE001  a crash inside a check reads wrong, with its reason
            why = dwx_raised_text(e)
        if why is not None:
            wrong.append("%s (%s)" % (label, why))
    return wrong


def test_the_world_helpers_run_right_on_fakes_and_the_real_kit_for_claim_48(tmp_path):
    """@claim C-STAGE-48 the W-live world helpers (DW: the modes merge, the openclaw config, the stub wired to the world, the
    W-live args of the doc, the plug copy, the adapters folder, one strict replay; dw_call1 and dw_call2: the premises on the
    rows; rebuild; last_status, append_byte, pw_text, copy_plug) hold the doc's Scope DW on every check below."""
    labels = [c[0] for c in DWX_CHECKS]
    assert len(labels) == len(set(labels)) == 26
    assert dwx_wrong(dwx_ns(), tmp_path) == []


def test_the_pure_world_helpers_run_right_as_written_for_claim_48(tmp_path):
    """@claim C-STAGE-48 the two helpers that touch nothing outside their arguments read right as the lane writes them."""
    assert dwx_wrong(dict(globals()), tmp_path, only=DWX_PURE) == []


def test_a_world_helper_plant_that_hits_nothing_reads_as_an_error_for_claim_48():
    """@claim C-STAGE-48 the null target of the world-helper plants: a text absent from the source raises."""
    with pytest.raises(P.NullTarget):
        dwx_ns(last_status, "no such text in the helper", "pass")


_RB_BOTH = '    K.write_br(d.w, br_mode)\n    return d.w.qc("--slug", "acme", "--build", "--commit", ABC, "--adapters", d.adapters)'
_RB_SWAPPED = '    r = d.w.qc("--slug", "acme", "--build", "--commit", ABC, "--adapters", d.adapters)\n    K.write_br(d.w, br_mode)\n    return r'
_D1_TUPLE = '("qa-checks", "qa-checks-inspection", "staging")'
_D2_STATUS = 'last_status(d.w, "mike-test") == want'
_MODES = 'dict({"br": "ok", "qa": "full", "drv": "all-ran"}, **(modes or {}))'
_IGNORED = '"__pycache__", "*.pyc"'
# (label, function, old source text found once, its replacement, the check that must read wrong)
DWX_PLANTS = [
    ("dw1-loses-the-modes", dw_call1, "DW(base, modes)", "DW(base)", "dw1-ok"),
    ("dw1-calls-non-strict", dw_call1, "rec = d.call()", "rec = d.call(False)", "dw1-ok"),
    ("dw1-returns-the-record", dw_call1, "    return d", "    return rec", "dw1-ok"),
    ("dw1-forgets-qa-checks", dw_call1, _D1_TUPLE, '("qa-checks-inspection", "staging")', "dw1-missing-qa-checks"),
    ("dw1-forgets-the-inspection", dw_call1, '"qa-checks-inspection", ', "", "dw1-missing-qa-checks-inspection"),
    ("dw1-forgets-staging", dw_call1, ', "staging")', ")", "dw1-missing-staging"),
    ("dw1-reads-the-wrong-stage", dw_call1, 'last_status(d.w, stage) == "pass"', 'last_status(d.w, "staging") == "pass"',
     "dw1-missing-qa-checks"),
    ("dw1-takes-any-row-as-a-pass", dw_call1, 'last_status(d.w, stage) == "pass"', "last_status(d.w, stage) is not None",
     "dw1-last-row"),
    ("dw1-mike-test-check-gone", dw_call1, 'd.w.count("mike-test") == 0', "True", "dw1-mike-test"),
    ("dw1-mike-test-allows-one", dw_call1, 'd.w.count("mike-test") == 0', 'd.w.count("mike-test") <= 1', "dw1-mike-test"),
    ("dw1-message-misspells-stopped-at", dw_call1, '.get("stopped_at")', '.get("stopped")', "dw1-message"),
    ("dw1-message-needs-a-dict", dw_call1, ' if isinstance(rec.get("returned"), dict) else None', "", "dw1-message"),
    ("dw1-message-loses-the-row-count", dw_call1, "d.w.count(stage), ", "0, ", "dw1-message"),
    ("dw2-skips-the-prep", dw_call2, "P.qo_prep(d.w)", "pass", "dw2-ok"),
    ("dw2-skips-the-picks", dw_call2, "for cid, ans, note in picks:", "for cid, ans, note in []:", "dw2-ok"),
    ("dw2-drops-the-note", dw_call2, "note=note", "note=None", "dw2-ok"),
    ("dw2-returns-nothing", dw_call2, "    return d", "    return None", "dw2-ok"),
    ("dw2-forgets-strict", dw_call2, "d.call(strict)", "d.call()", "dw2-strict"),
    ("dw2-always-non-strict", dw_call2, "d.call(strict)", "d.call(False)", "dw2-strict"),
    ("dw2-default-non-strict", dw_call2, "strict=True):", "strict=False):", "dw2-strict"),
    ("dw2-ignores-a-failed-pick", dw_call2, "r.rc == 0", "True", "dw2-pick-rc"),
    ("dw2-drops-the-pick-message", dw_call2, "(r.err or r.out)[-300:]", '""', "dw2-pick-rc"),
    ("dw2-takes-the-error-only", dw_call2, "(r.err or r.out)", "r.err", "dw2-pick-rc"),
    ("dw2-takes-the-head-of-the-error", dw_call2, "[-300:]", "[:300]", "dw2-pick-rc"),
    ("dw2-counts-from-zero", dw_call2, 'n = d.w.count("mike-test")', "n = 0", "dw2-rows"),
    ("dw2-accepts-extra-rows", dw_call2, "== n + 1", ">= n + 1", "dw2-rows"),
    ("dw2-forgets-the-status", dw_call2, _D2_STATUS, "True", "dw2-status"),
    ("dw2-always-wants-a-pass", dw_call2, _D2_STATUS, 'last_status(d.w, "mike-test") == "pass"', "dw2-status"),
    ("dw2-reads-the-wrong-stage", dw_call2, _D2_STATUS, 'last_status(d.w, "staging") == want', "dw2-status"),
    ("dw2-default-want-fail", dw_call2, 'want="pass"', 'want="fail"', "dw2-status"),
    ("rebuild-runs-qc-first", rebuild, _RB_BOTH, _RB_SWAPPED, "rebuild"),
    ("rebuild-wrong-commit", rebuild, '"--commit", ABC', '"--commit", "1234567"', "rebuild"),
    ("rebuild-no-build-flag", rebuild, '"--build", ', "", "rebuild"),
    ("rebuild-wrong-slug", rebuild, '"--slug", "acme"', '"--slug", "other"', "rebuild"),
    ("rebuild-takes-the-world-adapters", rebuild, '"--adapters", d.adapters', '"--adapters", d.w.adapters', "rebuild"),
    ("rebuild-fixed-mode", rebuild, "K.write_br(d.w, br_mode)", 'K.write_br(d.w, "ok")', "rebuild"),
    ("rebuild-returns-nothing", rebuild, "return d.w.qc(", "d.w.qc(", "rebuild"),
    ("dwc-default-non-strict", DW, "strict=True):", "strict=False):", "dwc-raises"),
    ("dwc-ignores-strict", DW, 'not (strict and rec["threw"])', 'not rec["threw"]', "dwc-nonstrict"),
    ("dwc-never-raises", DW, 'rec["threw"]', "False", "dwc-raises"),
    ("dwc-names-the-wrong-field", DW, 'rec.get("threw_name")', 'rec.get("threw")', "dwc-raises"),
    ("dwc-returns-nothing", DW, "return rec", "return None", "dwc-ok"),
    ("dwc-loses-the-modes", DW, "self.row, self.modes)", "self.row, {})", "dwc-ok"),
    ("dwc-swaps-the-row-and-the-text", DW, "self.text, self.row,", "self.row, self.text,", "dwc-ok"),
    ("dwc-swaps-the-stub-and-the-world", DW, "replay(self.st, self.w,", "replay(self.w, self.st,", "dwc-ok"),
    ("dwi-default-br-mode", DW, '"br": "ok"', '"br": "other"', "dwi-modes"),
    ("dwi-default-qa-mode", DW, '"qa": "full"', '"qa": "empty"', "dwi-modes"),
    ("dwi-default-driver-mode", DW, '"drv": "all-ran"', '"drv": "none"', "dwi-modes"),
    ("dwi-modes-replace-the-defaults", DW, _MODES, 'dict(modes or {"br": "ok", "qa": "full", "drv": "all-ran"})', "dwi-modes"),
    ("dwi-config-driver-fake", DW, 'driver="openclaw"', 'driver="fake"', "dwi-config"),
    ("dwi-stub-keeps-its-own-repo", DW, "self.st.repo = self.w.repo", "pass", "dwi-wiring"),
    ("dwi-empty-workflow-text", DW, "self.text = pw_text()", 'self.text = ""', "dwi-wiring"),
    ("dwi-asks-for-a-truth-gate", DW, '"no_truth": True', '"no_truth": False', "dwi-args"),
    ("dwi-author-model-haiku", DW, '"author_model": "sonnet"', '"author_model": "haiku"', "dwi-args"),
    ("dwi-inspector-model-sonnet", DW, '"inspector_model": "opus"', '"inspector_model": "sonnet"', "dwi-args"),
    ("dwi-dashboard-on", DW, '"dashboard": False', '"dashboard": True', "dwi-args"),
    ("dwi-design-is-the-spec", DW, "[self.w.DS]", "[self.w.SP]", "dwi-args"),
    ("dwi-wrong-commit", DW, '{"commit": ABC}', '{"commit": "0000000"}', "dwi-args"),
    ("dwi-scripts-dir-of-the-tree", DW, '"scripts_dir": plug', '"scripts_dir": "skills/pipeline/scripts"', "dwi-args"),
    ("dwi-plug-is-the-out-folder", DW, "plug = copy_plug(self.w)", "plug = self.w.out", "dwi-plug"),
    ("dwi-adapters-never-shipped", DW, "shipped if os.path.isdir(shipped) else self.w.adapters", "self.w.adapters", "dwi-adapters"),
    ("dwi-adapters-always-shipped", DW, "shipped if os.path.isdir(shipped) else self.w.adapters", "shipped", "dwi-adapters"),
    ("dwi-adapters-inside-the-scripts", DW, "os.path.dirname(plug)", "plug", "dwi-adapters"),
    ("last-status-takes-the-first-row", last_status, "rows[-1]", "rows[0]", "last-status"),
    ("last-status-asks-for-every-row", last_status, "ledger_rows(stage)", "ledger_rows()", "last-status"),
    ("last-status-empty-string", last_status, "else None", 'else ""', "last-status"),
    ("append-byte-truncates", append_byte, '"ab"', '"wb"', "append-byte"),
    ("append-byte-writes-at-the-start", append_byte, '"ab"', '"r+b"', "append-byte"),
    ("append-byte-two-bytes", append_byte, 'b"\\n"', 'b"\\n\\n"', "append-byte"),
    ("append-byte-other-file", append_byte, "w.p(rel)", 'w.p("other.txt")', "append-byte"),
    ("pw-text-latin-1", pw_text, 'encoding="utf-8"', 'encoding="latin-1"', "pw-text"),
    ("pw-text-bytes", pw_text, '"r", encoding="utf-8"', '"rb"', "pw-text"),
    ("pw-text-other-script", pw_text, '"pipeline.workflow.js"', '"gate_phase.py"', "pw-text"),
    ("copy-plug-drops-the-tests", copy_plug, _IGNORED, '"__pycache__", "*.pyc", "test_*"', "copy-plug"),
    ("copy-plug-keeps-the-byte-code", copy_plug, _IGNORED, '"__pycache__"', "copy-plug"),
    ("copy-plug-keeps-the-cache-folder", copy_plug, _IGNORED, '"*.pyc"', "copy-plug"),
    ("copy-plug-other-folder", copy_plug, '"plug", "skills"', '"plugin", "skills"', "copy-plug"),
    ("copy-plug-copies-the-root", copy_plug, 'os.path.join(_tree_root(), "skills")', "_tree_root()", "copy-plug"),
    ("copy-plug-returns-the-skills", copy_plug, 'return os.path.join(dst, "pipeline", "scripts")', "return dst", "copy-plug"),
]


@pytest.mark.parametrize("label,fn,old,new,case", DWX_PLANTS, ids=[p[0] for p in DWX_PLANTS])
def test_a_planted_fault_in_a_world_helper_reads_wrong_on_its_check_for_claim_48(tmp_path, label, fn, old, new, case):
    """@claim C-STAGE-48 the world helpers can be wrong: with this one guard planted away, the named check reads wrong."""
    wrong = dwx_wrong(dwx_ns(fn, old, new), tmp_path, only=case)
    assert caught(wrong, case), "the helpers with %s planted still read %s right" % (label, case)


def test_the_world_helper_plants_have_unique_labels_and_name_a_check_that_exists_for_claim_48():
    """@claim C-STAGE-48 each world-helper plant has its own label, names a check of the table, and every helper holds a plant."""
    labels = [p[0] for p in DWX_PLANTS]
    assert len(labels) == len(set(labels)) >= 75
    assert all(p[4] in {c[0] for c in DWX_CHECKS} for p in DWX_PLANTS)
    assert {p[1].__name__ for p in DWX_PLANTS} == {f.__name__ for f in DWX_FUNCS}


def test_the_world_helpers_run_the_base_workflow_once_for_claim_48(tmp_path):
    """@claim C-STAGE-48 the real chain at base: a DW world runs the workflow's replay to its end (every call answered, no
    workflow() call, no throw) and the workflow's own gate calls add ledger rows. It pins nothing of the call count."""
    d = DW(str(tmp_path / "smoke"))
    before = len(d.w.ledger_rows())
    rec = d.call()
    assert rec["calls"] and all(c["literal"] for c in rec["calls"]), "the replay left a call without an answer"
    assert not rec["workflow_calls"]
    assert len(d.w.ledger_rows()) > before, "the workflow added no ledger row"


# ---- the recipe helpers: _tree_root, _starter, need_dashboard, guard, dashrun, g1, d12, fp_world (claim 48 Scope; claims 0.2 to 0.4) ----
# `dashboard.py` and the starter page stand nowhere at base, so every live row stops at its guard and the helpers under the guard
# have never run. The checks below run each helper re-executed from its source (`gx_ns`, one planted edit per run) on synthetic
# plugin trees (a stub dashboard.py that records how it was called) and on kit fakes whose calls bind to the REAL signatures, so a
# wrong call form, a wrong order or a dropped guard reads wrong now. Fakes sit at the edge only: the stub script, the kit's slow
# calls, `shutil.which`. Expected values are the doc's literals and the checks' own, never read from the helpers under test.
GX_FUNCS = [_tree_root, _starter, need_dashboard, dashrun, guard, g1, d12, fp_world]
GX_SCRIPTS = "/x/plug/skills/pipeline/scripts"
GX_OTHER = "/y/other/skills/pipeline/scripts"
GX_TOOLS = ("dashboard.py", "gate_phase.py", "qa_check.py", "qa_owner.py", "pipeline.workflow.js")
GX_RUN_MARK = b"<!-- stub run -->\n"
GX_FP_PICKS = (("QA-ACME-01", "pass", None), ("QA-ACME-02", "fail", "wrong status"), ("QA-ACME-03", "pass", None))
GX_BAD_OK_MODES = ("ok-false", "no-ok", "ok-one", "ok-str", "garbage", "list", "empty")

# The stub dashboard.py of a synthetic tree: it records how it was called (next to itself), appends one line to the page it was
# given, and answers in the mode named by `mode.txt`.
GX_STUB = r'''import json, os, sys
here = os.path.dirname(os.path.abspath(__file__))
with open(os.path.join(here, "mode.txt"), encoding="utf-8") as f:
    mode = f.read().strip()
args = sys.argv[1:]
kv = dict(zip(args[0::2], args[1::2]))
repo = kv.get("--repo", "")
page = os.path.join(repo, kv.get("--page", ""))
with open(page, "rb") as f:
    before = f.read()
rec = {"argv": args, "cwd": os.getcwd(), "isolated": sys.flags.isolated, "home": os.environ.get("HOME"),
       "tmpdir": os.environ.get("TMPDIR"), "path0": os.environ.get("PATH", "").split(os.pathsep)[0],
       "db_before": os.path.exists(os.path.join(repo, ".truth", "ledger.db")),
       "jsonl_before": os.path.exists(os.path.join(repo, ".truth", "ledger.jsonl")),
       "page_before": before.decode("utf-8", "replace"), "tree": here}
with open(os.path.join(here, "record.json"), "w", encoding="utf-8") as f:
    json.dump(rec, f)
with open(page, "ab") as f:
    f.write(b"<!-- stub run -->\n")
OUT = {"ok": {"ok": True}, "ok-false": {"ok": False}, "ok-one": {"ok": 1}, "ok-str": {"ok": "true"}, "no-ok": {"fine": True}}
if mode == "rc1":
    sys.stderr.write("boom\n")
    print(json.dumps({"ok": True}))
    sys.exit(1)
if mode in OUT:
    print(json.dumps(OUT[mode]))
elif mode == "garbage":
    print("not json at all")
elif mode == "list":
    print("[1, 2]")
'''


def gx_ns(fn=None, old=None, new=None):
    """The recipe helpers re-executed from their source in one copy of this module's names; `fn` holds one planted edit."""
    return planted_ns(*[(f, old, new) if f is fn else (f, None, None) for f in GX_FUNCS])


def gx_try(fn, *args, **kw):
    """(answer, None) or (None, the exception): an exception, a `pytest.skip` or `pytest.fail` too, is an observation here."""
    try:
        return fn(*args, **kw), None
    except (Exception, pytest.skip.Exception, pytest.fail.Exception) as e:  # noqa: BLE001
        return None, e


def gx_none(got, err):
    """None when the call returned None without raising; else a short text."""
    if err is not None:
        return dwx_raised_text(err)
    return None if got is None else "returned %r" % (got,)


def gx_raises(err, got, *needles):
    """None when the call raised an AssertionError that holds every needle; else a short text."""
    if isinstance(err, AssertionError) and all(n in str(err) for n in needles):
        return None
    if err is None:
        return "wanted an AssertionError holding %r, the call returned %r" % (needles, got)
    return "wanted an AssertionError holding %r, got %s" % (needles, dwx_raised_text(err))


def gx_starts(err, got, prefix):
    """None when the call raised an AssertionError whose text starts with `prefix`; else a short text."""
    if isinstance(err, AssertionError) and str(err).startswith(prefix):
        return None
    if err is None:
        return "wanted an AssertionError starting %r, the call returned %r" % (prefix, got)
    return "wanted an AssertionError starting %r, got %s" % (prefix, dwx_raised_text(err))


def gx_bound(real, *args, **kw):
    """The arguments a call to the REAL kit function `real` would bind, defaults applied (a call it refuses raises TypeError)."""
    b = inspect.signature(real).bind(*args, **kw)
    b.apply_defaults()
    return dict(b.arguments)


def gx_starter_bytes(name):
    return ("<html>starter of %s</html>\n" % name).encode("utf-8")


def gx_tree(tmp, cache, name="tree", missing=(), dirs=(), mode="ok"):
    """A synthetic plugin tree <root>/skills/pipeline/{scripts,templates}; returns its scripts folder. `missing` leaves out a
    tool or the page (`starter`), `dirs` puts a folder where a file belongs, `mode` is the answer of the stub dashboard."""
    root = dwx_dir(tmp, cache, name)
    scripts = root / "skills" / "pipeline" / "scripts"
    scripts.mkdir(parents=True)
    (root / "skills" / "pipeline" / "templates").mkdir()
    for tool in GX_TOOLS:
        if tool in missing:
            continue
        if tool in dirs:
            (scripts / tool).mkdir()
        else:
            (scripts / tool).write_text(GX_STUB if tool == "dashboard.py" else "# stub\n", encoding="utf-8")
    page = root / "skills" / "pipeline" / "templates" / "build-dashboard.html"
    if "starter" in dirs:
        page.mkdir()
    elif "starter" not in missing:
        page.write_bytes(gx_starter_bytes(name))
    (scripts / "mode.txt").write_text(mode, encoding="utf-8")
    return str(scripts)


class GxKitAt:
    """K for need_dashboard, guard and dashrun: the script lookups of the real kit against `scripts` (the folder of a synthetic
    tree) and one spy on `run_cmd` (it records the call, then runs the real one); every other name comes from the real kit."""

    def __init__(self, scripts):
        self.SCRIPTS, self.runs = scripts, []

    def script_path(self, name, tree=None):
        return K.script_path(name, tree or self.SCRIPTS)

    def need(self, name, tree=None):
        return K.need(name, tree or self.SCRIPTS)

    def run_cmd(self, argv, cwd, env, timeout=K.TIMEOUT, stdin=None):
        self.runs.append({"argv": list(argv), "cwd": cwd, "env": dict(env), "timeout": timeout, "stdin": stdin})
        return K.run_cmd(argv, cwd, env, timeout=timeout, stdin=stdin)

    def __getattr__(self, name):
        return getattr(K, name)


def gx_which(has_node=True):
    """A fake `shutil` for guard: `which` answers a path only for 'node' (when `has_node`) and records every name it was asked."""
    asked = []

    def which(name, *a, **kw):
        asked.append(name)
        return "fake-node" if (has_node and name == "node") else None
    return DwxObj(which=which, asked=asked)


def gx_guard(ns, scripts, has_node=True, **kw):
    """One guard call of the namespace on the kit folder `scripts`: (answer, error, the fake shutil)."""
    sh = gx_which(has_node)
    with dwx_set(ns, K=GxKitAt(scripts), shutil=sh):
        got, err = gx_try(ns["guard"], **kw)
    return got, err, sh


# ---- _tree_root and _starter: pure, so the doc's literals decide ----
def gx_tr_literal(ns, tmp, cache):
    got = ns["_tree_root"](GX_SCRIPTS)
    return None if got == "/x/plug" else "_tree_root(%r) gave %r, want '/x/plug'" % (GX_SCRIPTS, got)


def gx_tr_tree(ns, tmp, cache):
    with dwx_set(ns, K=DwxObj(SCRIPTS=GX_OTHER)):
        dflt, explicit = ns["_tree_root"](), ns["_tree_root"](GX_SCRIPTS)
    if dflt != "/y/other":
        return "with no tree argument the root of the kit's own scripts folder reads %r, want '/y/other'" % (dflt,)
    if explicit != "/x/plug":
        return "a tree argument does not win over the kit's own folder: %r, want '/x/plug'" % (explicit,)
    return None


def gx_st_literal(ns, tmp, cache):
    got = ns["_starter"](GX_SCRIPTS)
    want = "/x/plug/skills/pipeline/templates/build-dashboard.html"
    return None if got == want else "_starter(%r) gave %r, want %r" % (GX_SCRIPTS, got, want)


def gx_st_tree(ns, tmp, cache):
    with dwx_set(ns, K=DwxObj(SCRIPTS=GX_OTHER)):
        dflt, explicit = ns["_starter"](), ns["_starter"](GX_SCRIPTS)
    if dflt != "/y/other/skills/pipeline/templates/build-dashboard.html":
        return "with no tree argument the page of the kit's own tree reads %r" % (dflt,)
    if explicit != "/x/plug/skills/pipeline/templates/build-dashboard.html":
        return "a tree argument does not win over the kit's own folder: %r" % (explicit,)
    return None


# ---- need_dashboard: the dashboard check of every live row ----
def gx_nd_ok(ns, tmp, cache):
    full = gx_tree(tmp, cache, "full")
    why = gx_none(*gx_try(ns["need_dashboard"], full))
    if why:
        return "a full tree argument: " + why
    with dwx_set(ns, K=GxKitAt(full)):
        why = gx_none(*gx_try(ns["need_dashboard"]))
    return None if why is None else "no argument, the kit's folder full: " + why


def gx_nd_script(ns, tmp, cache):
    t = gx_tree(tmp, cache, "no-script", missing=("dashboard.py",))
    return gx_raises(*reversed(gx_try(ns["need_dashboard"], t)), "no_dashboard:", "dashboard.py")


def gx_nd_starter(ns, tmp, cache):
    t = gx_tree(tmp, cache, "no-starter", missing=("starter",))
    return gx_raises(*reversed(gx_try(ns["need_dashboard"], t)), "no_dashboard:", "build-dashboard.html")


def gx_nd_both(ns, tmp, cache):
    t = gx_tree(tmp, cache, "bare", missing=("dashboard.py", "starter"))
    return gx_raises(*reversed(gx_try(ns["need_dashboard"], t)), "no_dashboard:")


def gx_nd_dirs(ns, tmp, cache):
    for what in ("dashboard.py", "starter"):
        t = gx_tree(tmp, cache, "dir-" + what.split(".")[0], dirs=(what,))
        why = gx_raises(*reversed(gx_try(ns["need_dashboard"], t)), "no_dashboard:")
        if why:
            return "a folder in place of %s: %s" % (what, why)
    return None


def gx_nd_tree(ns, tmp, cache):
    full = gx_tree(tmp, cache, "full")
    no_script = gx_tree(tmp, cache, "no-script", missing=("dashboard.py",))
    no_page = gx_tree(tmp, cache, "no-page", missing=("starter",))
    for kit_dir, arg, needle in ((no_script, full, None), (no_page, full, None),
                                 (full, no_script, "dashboard.py"), (full, no_page, "build-dashboard.html")):
        with dwx_set(ns, K=GxKitAt(kit_dir)):
            got, err = gx_try(ns["need_dashboard"], arg)
        why = gx_none(got, err) if needle is None else gx_raises(err, got, "no_dashboard:", needle)
        if why:
            return "the kit's folder %s, the tree argument %s: %s" % (os.path.basename(os.path.dirname(os.path.dirname(os.path.dirname(kit_dir)))),
                                                                     os.path.basename(os.path.dirname(os.path.dirname(os.path.dirname(arg)))), why)
    return None


# ---- guard: every live row's first lines (the tools it needs exist; `node` when the workflow runs) ----
def gx_gd_ok(ns, tmp, cache):
    full = gx_tree(tmp, cache, "full")
    for kw in ({}, {"owner": True}, {"dw": True}, {"owner": True, "dw": True}):
        got, err, _sh = gx_guard(ns, full, **kw)
        why = gx_none(got, err)
        if why:
            return "a full tree with %r: %s" % (kw, why)
    return None


def gx_gd_dashboard(ns, tmp, cache):
    for name, miss in (("no-script", ("dashboard.py",)), ("no-page", ("starter",))):
        got, err, _sh = gx_guard(ns, gx_tree(tmp, cache, name, missing=miss))
        why = gx_raises(err, got, "no_dashboard:")
        if why:
            return "%s: %s" % (name, why)
    return None


def gx_gd_order(ns, tmp, cache):
    bare = gx_tree(tmp, cache, "bare", missing=GX_TOOLS + ("starter",))
    got, err, _sh = gx_guard(ns, bare, owner=True, dw=True)
    return gx_starts(err, got, "no_dashboard:")


def gx_gd_one_missing(tool, plain=(), asked=None):
    """A check for a tool that guard needs only under one flag: `plain` = the flag sets that must read clean, `asked` = the one
    flag that must raise holding the tool's name."""
    def check(ns, tmp, cache):
        t = gx_tree(tmp, cache, "no-" + tool.split(".")[0], missing=(tool,))
        for kw in plain:
            got, err, _sh = gx_guard(ns, t, **kw)
            why = gx_none(got, err)
            if why:
                return "%s absent, guard(%s) must read clean: %s" % (tool, kw, why)
        got, err, _sh = gx_guard(ns, t, **asked)
        why = gx_raises(err, got, tool)
        return None if why is None else "%s absent, guard(%s): %s" % (tool, asked, why)
    return check


def gx_gd_node(ns, tmp, cache):
    full = gx_tree(tmp, cache, "full")
    got, err, _sh = gx_guard(ns, full, has_node=False, dw=True)
    why = gx_raises(err, got, "node")
    if why:
        return "no node on PATH, the workflow row: " + why
    for kw in ({}, {"owner": True}):
        got, err, _sh = gx_guard(ns, full, has_node=False, **kw)
        why = gx_none(got, err)
        if why:
            return "no node on PATH, guard(%s) needs none: %s" % (kw, why)
    got, err, sh = gx_guard(ns, full, has_node=True, dw=True)
    why = gx_none(got, err)
    if why or sh.asked != ["node"]:
        return "with node present, the workflow row asked %r (%s)" % (sh.asked, why)
    return None


# ---- dashrun: DASHRUN of claim 48 (copy the starter page, run dashboard.py on it, read the page back) ----
def gx_dash(ns, tmp, cache, mode="ok", db=True, stale=False, other=False):
    """One `dashrun` of the namespace on a real kit World and synthetic trees whose dashboard.py is the stub (cached per key).

    Tree A stands in the kit's own folder. `other` passes tree B (own starter bytes) as the tree argument instead."""
    key = ("dash", mode, db, stale, other)
    if key in cache:
        return cache[key]
    a = gx_tree(tmp, cache, "tree-a", mode=mode)
    b = gx_tree(tmp, cache, "tree-b", mode=mode) if other else None
    w = K.World(str(dwx_dir(tmp, cache, "world")))
    w.write(".truth/ledger.jsonl", "{}\n")
    if db:
        w.write(".truth/ledger.db", "not a database\n")
    if stale:
        w.write(PAGE_REL, b"STALE PAGE\n")
    kit = GxKitAt(a)
    with dwx_set(ns, K=kit):
        got, err = gx_try(ns["dashrun"], w, b)
    used = b or a
    rec = None
    path = os.path.join(used, "record.json")
    if os.path.isfile(path):
        with open(path, encoding="utf-8") as f:
            rec = json.load(f)
    out = {"w": w, "got": got, "err": err, "rec": rec, "runs": kit.runs, "a": a, "b": b, "used": used,
           "starter": gx_starter_bytes("tree-b" if other else "tree-a"), "db_after": w.exists(".truth/ledger.db")}
    cache[key] = out
    return out


def gx_ran(d):
    """None when the stub dashboard ran once and `dashrun` returned; else why not."""
    if d["err"] is not None:
        return "the run raised: " + dwx_raised_text(d["err"])
    if d["rec"] is None or len(d["runs"]) != 1:
        return "the stub ran %s times (record %s)" % (len(d["runs"]), "present" if d["rec"] else "absent")
    return None


def gx_dr_ok(ns, tmp, cache):
    d = gx_dash(ns, tmp, cache)
    if d["err"] is not None:
        return "the run raised: " + dwx_raised_text(d["err"])
    if not isinstance(d["got"], bytes):
        return "dashrun returned a %s, want the page bytes" % type(d["got"]).__name__
    want = d["starter"] + GX_RUN_MARK
    if d["got"] != want:
        return "dashrun returned %r, want the starter page plus the stub's line %r" % (d["got"][:60], want[:60])
    return None


def gx_dr_guard(ns, tmp, cache):
    full = gx_tree(tmp, cache, "full")
    no_script = gx_tree(tmp, cache, "no-script", missing=("dashboard.py",))
    no_page = gx_tree(tmp, cache, "no-starter", missing=("starter",))
    for label, kit_dir, arg in (("no script, default tree", no_script, None), ("no starter, default tree", no_page, None),
                                ("no script, explicit tree", full, no_script), ("no starter, explicit tree", full, no_page)):
        w = K.World(str(dwx_dir(tmp, cache, "world")))
        w.write(".truth/ledger.jsonl", "{}\n")
        w.write(".truth/ledger.db", "not a database\n")
        kit = GxKitAt(kit_dir)
        with dwx_set(ns, K=kit):
            got, err = gx_try(ns["dashrun"], w, arg)
        why = gx_starts(err, got, "no_dashboard:")
        if why:
            return "%s: %s" % (label, why)
        if not w.exists(".truth/ledger.db") or w.exists(PAGE_REL) or kit.runs:
            return "%s: the guard came too late (db kept %s, page written %s, %d runs)" % (
                label, w.exists(".truth/ledger.db"), w.exists(PAGE_REL), len(kit.runs))
    return None


def gx_dr_argv(ns, tmp, cache):
    d = gx_dash(ns, tmp, cache)
    why = gx_ran(d)
    if why:
        return why
    want = [sys.executable, "-I", os.path.join(d["a"], "dashboard.py"), "--repo", d["w"].repo,
            "--page", "docs/design/build-dashboard.html", "--slug", "acme"]
    argv = d["runs"][0]["argv"]
    if argv[:1] not in ([sys.executable], ["python3"]):      # the kit runs scripts under sys.executable; the doc writes python3
        return "the interpreter was %r, want the running one (sys.executable) or python3" % (argv[:1],)
    if argv[1:] != want[1:]:
        return "the command was %r, want %r" % (argv[1:], want[1:])
    if d["rec"]["argv"] != want[3:]:
        return "the script saw %r, want %r" % (d["rec"]["argv"], want[3:])
    if d["rec"]["isolated"] != 1:
        return "the script did not run isolated (-I)"
    return None


def gx_dr_cwd(ns, tmp, cache):
    d = gx_dash(ns, tmp, cache)
    why = gx_ran(d)
    if why:
        return why
    if d["runs"][0]["cwd"] != d["w"].cwd:
        return "run_cmd got the cwd %r, want the world's cwd folder" % (d["runs"][0]["cwd"],)
    if os.path.realpath(d["rec"]["cwd"]) != os.path.realpath(d["w"].cwd):
        return "the script ran in %r, want the world's cwd folder" % (d["rec"]["cwd"],)
    return None


def gx_dr_env(ns, tmp, cache):
    d = gx_dash(ns, tmp, cache)
    why = gx_ran(d)
    if why:
        return why
    w, rec = d["w"], d["rec"]
    if d["runs"][0]["env"] != w.env(with_bin=True):
        names = sorted(d["runs"][0]["env"])
        return "the environment held %d names %r, want the world's with its bin folder first" % (len(names), names[:6])
    if (rec["home"], rec["tmpdir"], rec["path0"]) != (w.home, w.tmp, w.bin):
        return "the script saw HOME %r, TMPDIR %r, first PATH entry %r" % (rec["home"], rec["tmpdir"], rec["path0"])
    return None


def gx_dr_timeout(ns, tmp, cache):
    d = gx_dash(ns, tmp, cache)
    why = gx_ran(d)
    if why:
        return why
    t = d["runs"][0]["timeout"]
    return None if (t == 60 and not isinstance(t, bool)) else "the time limit was %r, want 60" % (t,)


def gx_dr_db(ns, tmp, cache):
    d = gx_dash(ns, tmp, cache)
    why = gx_ran(d)
    if why:
        return why
    if d["rec"]["db_before"]:
        return "the world's .truth/ledger.db still stood when the dashboard ran"
    if not d["rec"]["jsonl_before"]:
        return "the world's .truth/ledger.jsonl went before the dashboard ran"
    return None if not d["db_after"] else "the world's .truth/ledger.db stands after the run"


def gx_dr_nodb(ns, tmp, cache):
    d = gx_dash(ns, tmp, cache, db=False)
    why = gx_ran(d)
    if why:
        return "a world with no .truth/ledger.db: " + why
    return None if d["got"] == d["starter"] + GX_RUN_MARK else "a world with no .truth/ledger.db: wrong page %r" % (d["got"][:60],)


def gx_dr_fresh(ns, tmp, cache):
    d = gx_dash(ns, tmp, cache, stale=True)
    why = gx_ran(d)
    if why:
        return "a stale page stands in the repo: " + why
    if d["rec"]["page_before"].encode("utf-8") != d["starter"]:
        return "the dashboard met %r, want a fresh copy of the starter page" % (d["rec"]["page_before"][:40],)
    return None if d["got"] == d["starter"] + GX_RUN_MARK else "wrong page %r" % (d["got"][:60],)


def gx_dr_tree(ns, tmp, cache):
    d = gx_dash(ns, tmp, cache, other=True)
    why = gx_ran(d)
    if why:
        return "an explicit tree: " + why
    if d["runs"][0]["argv"][2] != os.path.join(d["b"], "dashboard.py"):
        return "the script came from %r, want the explicit tree's dashboard.py" % (d["runs"][0]["argv"][2],)
    if os.path.isfile(os.path.join(d["a"], "record.json")):
        return "the kit's own tree ran its dashboard.py"
    if os.path.realpath(d["rec"]["tree"]) != os.path.realpath(d["b"]):
        return "the script that ran lives in %r" % (d["rec"]["tree"],)
    return None if d["got"] == d["starter"] + GX_RUN_MARK else "the page %r is not the explicit tree's starter plus the stub's line" % (d["got"][:60],)


def gx_dr_rc(ns, tmp, cache):
    d = gx_dash(ns, tmp, cache, mode="rc1")
    return gx_raises(d["err"], d["got"], "exited 1", "boom")


def gx_dr_ok_flag(ns, tmp, cache):
    for mode in GX_BAD_OK_MODES:
        d = gx_dash(ns, tmp, cache, mode=mode)
        why = gx_raises(d["err"], d["got"], '"ok": true')
        if why:
            return "the stub answers %r: %s" % (mode, why)
    return None


# ---- g1, d12 and fp_world: the recipes, on fakes whose every call binds to the REAL kit signatures first ----
# The kit's slow calls (the world, B1, the fake driver, the gate run, the prepare and pick runs) stand in as fakes that log
# their arguments; a call the real function would refuse (an unknown name, a missing argument) raises TypeError here as well.
def gx_short(v, n=60):
    t = repr(v)
    return t if len(t) <= n else t[:n] + "..."


def gx_log_diff(got, want):
    """None when the two call logs agree; else the first difference as a short text."""
    for i in range(max(len(got), len(want))):
        g = got[i] if i < len(got) else None
        w = want[i] if i < len(want) else None
        if g == w:
            continue
        if g is None:
            return "call %d is missing: wanted %s" % (i, w[0])
        if w is None:
            return "call %d is extra: %s" % (i, g[0])
        if g[0] != w[0]:
            return "call %d is %s, wanted %s" % (i, g[0], w[0])
        keys = sorted(k for k in set(g[1]) | set(w[1]) if g[1].get(k) != w[1].get(k))
        return "call %d (%s) differs on %s: got %s, wanted %s" % (
            i, g[0], keys, gx_short({k: g[1].get(k) for k in keys}), gx_short({k: w[1].get(k) for k in keys}))
    return None


class GxWorld:
    """A world of the fake kit: it numbers itself (`tag`), keeps the list hash a prepare run stores (`lh`, empty before one),
    and its gate run (`GS`) logs, then answers the kit's `gs_rc`."""

    def __init__(self, kit, tag):
        self.kit, self.tag, self.lh, self.gs_res = kit, tag, "", None

    def GS(self):
        self.kit.log.append(("GS", {"w": self.tag}))
        self.gs_res = FakeRes(self.kit.gs_rc, "gs-out", "gs-err")
        return self.gs_res


class GxKit:
    """K for g1, d12 and fp_world. `b1_rc` is the exit code of B1 (`build_green`), `gs_rc` the one of the gate run."""

    def __init__(self, log, b1_rc=0, gs_rc=0):
        self.log, self.b1_rc, self.gs_rc, self.worlds = log, b1_rc, gs_rc, []

    def make_world(self, base, *a, **kw):
        args = gx_bound(K.make_world, base, *a, **kw)
        w = GxWorld(self, len(self.worlds) + 1)
        self.worlds.append(w)
        self.log.append(("make_world", args))
        return w

    def build_green(self, w, *a, **kw):
        args = gx_bound(K.build_green, w, *a, **kw)
        args["w"] = w.tag
        self.log.append(("build_green", args))
        return FakeRes(self.b1_rc, "b1-out", "b1-err")

    def fake_driver(self, w, *a, **kw):
        args = gx_bound(K.fake_driver, w, *a, **kw)
        args["w"] = w.tag
        self.log.append(("fake_driver", args))

    def checks_12_text(self, *a, **kw):
        self.log.append(("checks_12_text", gx_bound(K.checks_12_text, *a, **kw)))
        return "CHECKS-12-TEXT"


class GxP:
    """P for fp_world: `qo_prep` and `qo_pick` as fakes bound to the real signatures. A pick with no prepare run before it
    fails (the real kit reads the list hash the prepare run stored on the world); a pick named in `bad` exits 1."""

    def __init__(self, log, bad=()):
        self.log, self.bad = log, set(bad)

    def qo_prep(self, w, *a, **kw):
        gx_bound(P.qo_prep, w, *a, **kw)
        self.log.append(("qo_prep", {"w": w.tag}))
        w.lh = "LH"
        return FakeRes(0, "", "")

    def qo_pick(self, w, cid, ans, *a, **kw):
        args = gx_bound(P.qo_pick, w, cid, ans, *a, **kw)
        if not (args["lh"] or w.lh):
            raise AssertionError("a pick with no prepare run before it: the world holds no list hash")
        args["w"] = w.tag
        self.log.append(("qo_pick", args))
        return FakeRes(1 if cid in self.bad else 0, "", "pick-err")


def gx_x_world(base="BASE", **kw):
    return ("make_world", gx_bound(K.make_world, base, **kw))


def gx_x_b1(tag=1, **kw):
    a = gx_bound(K.build_green, None, **kw)
    a["w"] = tag
    return ("build_green", a)


def gx_x_driver(mode="all-ran", tag=1, **kw):
    a = gx_bound(K.fake_driver, None, mode, **kw)
    a["w"] = tag
    return ("fake_driver", a)


def gx_x_gs(tag=1):
    return ("GS", {"w": tag})


def gx_x_prep(tag=1):
    return ("qo_prep", {"w": tag})


def gx_x_pick(cid, ans, note=None, tag=1):
    a = gx_bound(P.qo_pick, None, cid, ans, note=note)
    a["w"] = tag
    return ("qo_pick", a)


def gx_x_c12():
    return ("checks_12_text", gx_bound(K.checks_12_text))


def gx_run(ns, name, *args, b1_rc=0, gs_rc=0, bad=(), **kw):
    """One call of g1, d12 or fp_world of the namespace on the fake kit: (answer, error, call log)."""
    log = []
    with dwx_set(ns, K=GxKit(log, b1_rc, gs_rc), P=GxP(log, bad)):
        got, err = gx_try(ns[name], *args, **kw)
    return got, err, log


# ---- g1: B1, the fake driver in a mode, then GS, with the premise on the exit codes ----
def gx_g1_ok(ns, tmp, cache):
    got, err, log = gx_run(ns, "g1", "BASE")
    if err is not None:
        return dwx_raised_text(err)
    why = gx_log_diff(log, [gx_x_world(), gx_x_b1(), gx_x_driver("all-ran"), gx_x_gs()])
    if why:
        return why
    if not (isinstance(got, tuple) and len(got) == 2 and isinstance(got[0], GxWorld)):
        return "g1 returned %s, want the pair (world, gate result)" % gx_short(got)
    if got[0].tag != 1 or got[1] is not got[0].gs_res:
        return "g1 returned %s, want (the world, the gate run's result)" % gx_short(got)
    return None


def gx_g1_b1(ns, tmp, cache):
    got, err, log = gx_run(ns, "g1", "BASE", b1_rc=1)
    why = gx_raises(err, got, "G1 premise: B1 exited 1", "b1-err")
    if why:
        return why
    return gx_log_diff(log, [gx_x_world(), gx_x_b1()])


def gx_g1_gs(ns, tmp, cache):
    got, err, log = gx_run(ns, "g1", "BASE", gs_rc=1)
    why = gx_raises(err, got, "G1 premise: GS exited 1, want 0", "gs-err")
    if why:
        return why
    return gx_log_diff(log, [gx_x_world(), gx_x_b1(), gx_x_driver("all-ran"), gx_x_gs()])


def gx_g1_mode(ns, tmp, cache):
    for mode in ("blocked-02", "one-expect-fail"):
        got, err, log = gx_run(ns, "g1", "BASE", mode, gs_rc=1)
        if err is not None:
            return "mode %s, the gate exits 1: %s" % (mode, dwx_raised_text(err))
        why = gx_log_diff(log, [gx_x_world(), gx_x_b1(), gx_x_driver(mode), gx_x_gs()])
        if why:
            return "mode %s: %s" % (mode, why)
        got, err, log = gx_run(ns, "g1", "BASE", mode, gs_rc=0)
        why = gx_raises(err, got, "G1 premise: GS exited 0, want 1")
        if why:
            return "mode %s, the gate exits 0: %s" % (mode, why)
    return None


def gx_g1_want_rc(ns, tmp, cache):
    for mode, want_rc, gs_rc, passes in (("blocked-02", 0, 0, True), ("all-ran", 2, 2, True), ("all-ran", 2, 1, False),
                                         ("blocked-02", 0, 1, False), ("all-ran", 0, 0, True)):
        got, err, log = gx_run(ns, "g1", "BASE", mode, want_rc=want_rc, gs_rc=gs_rc)
        if passes and err is not None:
            return "mode %s, want_rc %d, the gate exits %d: %s" % (mode, want_rc, gs_rc, dwx_raised_text(err))
        if not passes:
            why = gx_raises(err, got, "G1 premise: GS exited %d, want %d" % (gs_rc, want_rc))
            if why:
                return "mode %s, want_rc %d, the gate exits %d: %s" % (mode, want_rc, gs_rc, why)
    return None


def gx_g1_checks(ns, tmp, cache):
    for kw, want in (({}, gx_x_world()), ({"checks": "CHK"}, gx_x_world(checks="CHK"))):
        got, err, log = gx_run(ns, "g1", "BASE", **kw)
        if err is not None:
            return "g1 with %r raised: %s" % (kw, dwx_raised_text(err))
        why = gx_log_diff(log[:1], [want])
        if why:
            return "g1 with %r: %s" % (kw, why)
    return None


# ---- d12: G1 with the twelve-check CF ----
def gx_d12_ok(ns, tmp, cache):
    got, err, log = gx_run(ns, "d12", "BASE")
    if err is not None:
        return dwx_raised_text(err)
    why = gx_log_diff(log, [gx_x_c12(), gx_x_world(checks="CHECKS-12-TEXT"), gx_x_b1(), gx_x_driver("all-ran"), gx_x_gs()])
    if why:
        return why
    if not isinstance(got, GxWorld) or got.tag != 1:
        return "d12 returned %s, want the world alone" % gx_short(got)
    return None


def gx_d12_mode(ns, tmp, cache):
    got, err, log = gx_run(ns, "d12", "BASE", "one-expect-fail", gs_rc=1)
    if err is not None:
        return "mode one-expect-fail, the gate exits 1: " + dwx_raised_text(err)
    return gx_log_diff(log, [gx_x_c12(), gx_x_world(checks="CHECKS-12-TEXT"), gx_x_b1(),
                             gx_x_driver("one-expect-fail"), gx_x_gs()])


# ---- fp_world: G1, PREP, three picks (the second a fail with a note), then the driver all-ran again ----
def gx_fp_ok(ns, tmp, cache):
    got, err, log = gx_run(ns, "fp_world", "BASE")
    if err is not None:
        return dwx_raised_text(err)
    want = [gx_x_world(), gx_x_b1(), gx_x_driver("all-ran"), gx_x_gs(), gx_x_prep()]
    want += [gx_x_pick(c, a, note=n) for c, a, n in GX_FP_PICKS]
    want.append(gx_x_driver("all-ran"))
    why = gx_log_diff(log, want)
    if why:
        return why
    if not isinstance(got, GxWorld) or got.tag != 1:
        return "fp_world returned %s, want the world alone" % gx_short(got)
    return None


def gx_fp_pick_rc(ns, tmp, cache):
    done = [gx_x_world(), gx_x_b1(), gx_x_driver("all-ran"), gx_x_gs(), gx_x_prep()]
    for i, (cid, ans, _note) in enumerate(GX_FP_PICKS):
        got, err, log = gx_run(ns, "fp_world", "BASE", bad=(cid,))
        why = gx_raises(err, got, "FP premise: PICK %s %s exited 1" % (cid, ans), "pick-err")
        if why:
            return "pick %s failing: %s" % (cid, why)
        why = gx_log_diff(log, done + [gx_x_pick(c, a, note=n) for c, a, n in GX_FP_PICKS[:i + 1]])
        if why:
            return "pick %s failing: %s" % (cid, why)
    return None


GX_CHECKS = [("tr-literal", gx_tr_literal), ("tr-tree", gx_tr_tree), ("st-literal", gx_st_literal), ("st-tree", gx_st_tree),
             ("nd-ok", gx_nd_ok), ("nd-script", gx_nd_script), ("nd-starter", gx_nd_starter), ("nd-both", gx_nd_both),
             ("nd-dirs", gx_nd_dirs), ("nd-tree", gx_nd_tree),
             ("gd-ok", gx_gd_ok), ("gd-dashboard", gx_gd_dashboard), ("gd-order", gx_gd_order),
             ("gd-gate-phase", gx_gd_one_missing("gate_phase.py", asked={})),
             ("gd-qa-check", gx_gd_one_missing("qa_check.py", asked={})),
             ("gd-owner", gx_gd_one_missing("qa_owner.py", plain=({}, {"dw": True}), asked={"owner": True})),
             ("gd-workflow", gx_gd_one_missing("pipeline.workflow.js", plain=({}, {"owner": True}), asked={"dw": True})),
             ("gd-node", gx_gd_node),
             ("dr-ok", gx_dr_ok), ("dr-guard", gx_dr_guard), ("dr-argv", gx_dr_argv), ("dr-cwd", gx_dr_cwd),
             ("dr-env", gx_dr_env), ("dr-timeout", gx_dr_timeout), ("dr-db", gx_dr_db), ("dr-nodb", gx_dr_nodb),
             ("dr-fresh", gx_dr_fresh), ("dr-tree", gx_dr_tree), ("dr-rc", gx_dr_rc), ("dr-ok-flag", gx_dr_ok_flag),
             ("g1-ok", gx_g1_ok), ("g1-b1", gx_g1_b1), ("g1-gs", gx_g1_gs), ("g1-mode", gx_g1_mode),
             ("g1-want-rc", gx_g1_want_rc), ("g1-checks", gx_g1_checks),
             ("d12-ok", gx_d12_ok), ("d12-mode", gx_d12_mode),
             ("fp-ok", gx_fp_ok), ("fp-pick-rc", gx_fp_pick_rc)]


def gx_wrong(ns, tmp, only=None):
    """The checks a namespace reads wrong, as `label (why)` (only the ones named in `only`, a label or a tuple of them, when given)."""
    only = (only,) if isinstance(only, str) else only
    wrong, cache = [], {}
    for label, check in GX_CHECKS:
        if only is not None and label not in only:
            continue
        try:
            why = check(ns, tmp, cache)
        except (Exception, pytest.skip.Exception, pytest.fail.Exception) as e:  # noqa: BLE001  a crash or a skip reads wrong
            why = dwx_raised_text(e)
        if why is not None:
            wrong.append("%s (%s)" % (label, why))
    return wrong


def test_the_recipe_helpers_run_right_on_synthetic_trees_and_fakes_for_claim_48(tmp_path):
    """@claim C-STAGE-48 the helpers every live row stands on (the tool guard, DASHRUN, G1, D12, FP) hold the doc's Scope on every
    check below: the dashboard check comes first and reads red with no_dashboard, DASHRUN copies a fresh starter page into REPO
    and runs the dashboard isolated on it, G1 and FP make their calls in the doc's order and refuse a wrong exit code."""
    labels = [c[0] for c in GX_CHECKS]
    assert len(labels) == len(set(labels)) == 40
    assert gx_wrong(gx_ns(), tmp_path) == []


def test_the_pure_path_helpers_run_right_as_written_for_claim_48(tmp_path):
    """@claim C-STAGE-48 the two helpers that need no kit (the plugin root of a scripts folder and the starter page path) read
    right as the lane writes them, not only in the re-executed copy."""
    assert gx_wrong(dict(globals()), tmp_path, only=("tr-literal", "st-literal")) == []


def test_a_recipe_helper_plant_that_hits_nothing_reads_as_an_error_for_claim_48():
    """@claim C-STAGE-48 the null target of the recipe-helper plants: a text absent from the source raises."""
    with pytest.raises(P.NullTarget):
        gx_ns(need_dashboard, "no such text in the helper", "x")


def test_the_recipe_fakes_bind_every_call_to_the_real_kit_signature_for_claim_48():
    """@claim C-STAGE-48 a call the real kit would refuse (an unknown name, a missing or an extra argument) raises in the fakes
    as well, and defaults are applied the way the real signature applies them."""
    with pytest.raises(TypeError):
        gx_bound(K.make_world, "BASE", bogus=1)
    with pytest.raises(TypeError):
        gx_bound(K.build_green)
    with pytest.raises(TypeError):
        gx_bound(K.fake_driver, None, "all-ran", None, "extra")
    got = gx_bound(K.fake_driver, None, "liar")
    assert got["mode"] == "liar" and got["w"] is None and set(got) == set(inspect.signature(K.fake_driver).parameters)
    assert gx_bound(K.make_world, "BASE", checks="C")["checks"] == "C"


def test_a_recipe_helper_that_skips_reads_wrong_and_never_skips_the_check_for_claim_48(tmp_path):
    """@claim C-STAGE-48 a guard turned into a skip reads wrong (a skip never greens): the self-test sees the Skipped outcome as an
    answer and does not skip itself."""
    ns = gx_ns(need_dashboard, _GX_ND_S_ASSERT, _GX_ND_S_SKIP)
    wrong = gx_wrong(ns, tmp_path, only="nd-script")
    assert caught(wrong, "nd-script") and "Skipped" in wrong[0]


_GX_ND_S = 'os.path.isfile(K.script_path("dashboard.py", tree))'
_GX_ND_P = "os.path.isfile(_starter(tree))"
_GX_ND_MS = '"no_dashboard: script missing: dashboard.py"'
_GX_ND_MP = '"no_dashboard: starter page missing: skills/pipeline/templates/build-dashboard.html"'
_GX_ND_S_ASSERT = "assert " + _GX_ND_S + ", \\\n        " + _GX_ND_MS
_GX_ND_P_ASSERT = "assert " + _GX_ND_P + ", \\\n        " + _GX_ND_MP
_GX_ND_S_SKIP = "if not " + _GX_ND_S + ':\n        pytest.skip("dashboard.py absent")'
_GX_ND_P_SKIP = "if not " + _GX_ND_P + ':\n        pytest.skip("starter page absent")'
_GX_NODE = '        assert shutil.which("node"), "node absent from PATH: red, never a skip"'
_GX_NODE_OUT = '    assert shutil.which("node"), "node absent from PATH: red, never a skip"'
_GX_NODE_SKIP = '        if not shutil.which("node"):\n            pytest.skip("no node")'
_GX_WANT = '(0 if mode == "all-ran" else 1) if want_rc is None else want_rc'
_GX_PICKS_IN = '(("QA-ACME-01", "pass", None), ("QA-ACME-02", "fail", "wrong status"),\n' + " " * 27 + '("QA-ACME-03", "pass", None)):'
_GX_DB_BLOCK = '    need_dashboard(tree)\n    db = w.p(".truth/ledger.db")\n    if os.path.exists(db):\n        os.remove(db)\n'
_GX_DB_BLOCK_FIRST = '    db = w.p(".truth/ledger.db")\n    if os.path.exists(db):\n        os.remove(db)\n    need_dashboard(tree)\n'
_GX_G_ORDER = '    need_dashboard()\n    K.need("gate_phase.py")\n'
_GX_G_ORDER_SWAP = '    K.need("gate_phase.py")\n    need_dashboard()\n'
_GX_SAME_TREE = "(" + '"QA-ACME-01", "pass", None), ("QA-ACME-02", "fail", "wrong status"),'
# (label, function, old source text found once, its replacement, the check that must read wrong)
GX_PLANTS = [
    ("tree-root-one-level-short", _tree_root, "os.path.dirname(os.path.dirname(os.path.dirname(tree or K.SCRIPTS)))",
     "os.path.dirname(os.path.dirname(tree or K.SCRIPTS))", "tr-literal"),
    ("tree-root-one-level-high", _tree_root, "os.path.dirname(os.path.dirname(os.path.dirname(tree or K.SCRIPTS)))",
     "os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(tree or K.SCRIPTS))))", "tr-literal"),
    ("tree-root-ignores-the-tree", _tree_root, "tree or K.SCRIPTS", "K.SCRIPTS", "tr-literal"),
    ("tree-root-default-from-cwd", _tree_root, "tree or K.SCRIPTS", "tree or os.getcwd()", "tr-tree"),
    ("tree-root-no-default", _tree_root, "tree or K.SCRIPTS", "tree", "tr-tree"),
    ("starter-other-folder", _starter, '"templates"', '"template"', "st-literal"),
    ("starter-other-file", _starter, '"build-dashboard.html"', '"dashboard.html"', "st-literal"),
    ("starter-ignores-the-tree", _starter, "_tree_root(tree)", "_tree_root()", "st-literal"),
    ("starter-skips-the-skills-folder", _starter, '"skills", "pipeline"', '"pipeline"', "st-literal"),
    ("starter-folders-in-the-wrong-order", _starter, '"skills", "pipeline", "templates"', '"pipeline", "skills", "templates"',
     "st-literal"),
    ("starter-default-from-cwd", _starter, "_tree_root(tree)", "_tree_root(tree or os.getcwd())", "st-tree"),
    ("nd-script-check-gone", need_dashboard, _GX_ND_S, "True", "nd-script"),
    ("nd-starter-check-gone", need_dashboard, _GX_ND_P, "True", "nd-starter"),
    ("nd-script-check-inverted", need_dashboard, "assert " + _GX_ND_S, "assert not " + _GX_ND_S, "nd-ok"),
    ("nd-starter-check-inverted", need_dashboard, "assert " + _GX_ND_P, "assert not " + _GX_ND_P, "nd-ok"),
    ("nd-page-looked-for-in-the-scripts-folder", need_dashboard, "_starter(tree)", 'K.script_path("build-dashboard.html", tree)',
     "nd-ok"),
    ("nd-script-folder-passes", need_dashboard, _GX_ND_S, 'os.path.exists(K.script_path("dashboard.py", tree))', "nd-dirs"),
    ("nd-starter-folder-passes", need_dashboard, _GX_ND_P, "os.path.exists(_starter(tree))", "nd-dirs"),
    ("nd-script-ignores-the-tree", need_dashboard, 'K.script_path("dashboard.py", tree)', 'K.script_path("dashboard.py")', "nd-tree"),
    ("nd-starter-ignores-the-tree", need_dashboard, "_starter(tree)", "_starter()", "nd-tree"),
    ("nd-script-message-loses-its-tag", need_dashboard, _GX_ND_MS,
     '"script missing: dashboard.py"', "nd-script"),
    ("nd-starter-message-loses-its-tag", need_dashboard, _GX_ND_MP,
     '"starter page missing: skills/pipeline/templates/build-dashboard.html"', "nd-starter"),
    ("nd-looks-for-another-script", need_dashboard, 'K.script_path("dashboard.py", tree)', 'K.script_path("qa_check.py", tree)',
     "nd-script"),
    ("nd-script-skips", need_dashboard, _GX_ND_S_ASSERT, _GX_ND_S_SKIP, "nd-script"),
    ("nd-starter-skips", need_dashboard, _GX_ND_P_ASSERT, _GX_ND_P_SKIP, "nd-starter"),
    ("nd-guard-gone", need_dashboard, "def need_dashboard(tree=None):\n", "def need_dashboard(tree=None):\n    return\n", "nd-both"),
    ("guard-no-dashboard-check", guard, "    need_dashboard()\n", "", "gd-dashboard"),
    ("guard-dashboard-after-the-gate-script", guard, _GX_G_ORDER, _GX_G_ORDER_SWAP, "gd-order"),
    ("guard-gate-script-wrong-name", guard, 'K.need("gate_phase.py")', 'K.need("nope.py")', "gd-ok"),
    ("guard-no-gate-script-check", guard, '    K.need("gate_phase.py")\n', "", "gd-gate-phase"),
    ("guard-no-qa-check-check", guard, '    K.need("qa_check.py")\n', "", "gd-qa-check"),
    ("guard-always-wants-the-owner-script", guard, "if owner:", "if True:", "gd-owner"),
    ("guard-never-wants-the-owner-script", guard, "if owner:", "if False:", "gd-owner"),
    ("guard-owner-looks-for-another-script", guard, 'K.need("qa_owner.py")', 'K.need("qa_check.py")', "gd-owner"),
    ("guard-always-wants-the-workflow", guard, "if dw:", "if True:", "gd-workflow"),
    ("guard-never-wants-the-workflow", guard, "if dw:", "if False:", "gd-workflow"),
    ("guard-workflow-looks-for-another-script", guard, 'K.need("pipeline.workflow.js")', 'K.need("gate_phase.py")', "gd-workflow"),
    ("guard-needs-no-node", guard, 'shutil.which("node")', "True", "gd-node"),
    ("guard-looks-for-nodejs", guard, 'shutil.which("node")', 'shutil.which("nodejs")', "gd-node"),
    ("guard-wants-node-on-every-row", guard, _GX_NODE, _GX_NODE_OUT, "gd-node"),
    ("guard-node-skips", guard, _GX_NODE, _GX_NODE_SKIP, "gd-node"),
    ("guard-node-message-gone", guard, ', "node absent from PATH: red, never a skip"', "", "gd-node"),
    ("dashrun-no-guard", dashrun, "    need_dashboard(tree)\n", "    pass\n", "dr-guard"),
    ("dashrun-guard-ignores-the-tree", dashrun, "need_dashboard(tree)", "need_dashboard()", "dr-guard"),
    ("dashrun-guard-after-the-db-goes", dashrun, _GX_DB_BLOCK, _GX_DB_BLOCK_FIRST, "dr-guard"),
    ("dashrun-keeps-the-db", dashrun, "os.remove(db)", "pass", "dr-db"),
    ("dashrun-clears-the-whole-folder", dashrun, "os.remove(db)", 'shutil.rmtree(w.p(".truth"))', "dr-db"),
    ("dashrun-removes-the-jsonl-not-the-db", dashrun, 'w.p(".truth/ledger.db")', 'w.p(".truth/ledger.jsonl")', "dr-db"),
    ("dashrun-needs-a-db-to-remove", dashrun, "    if os.path.exists(db):\n        os.remove(db)\n", "    os.remove(db)\n", "dr-nodb"),
    ("dashrun-keeps-the-stale-page", dashrun, "shutil.copyfile(_starter(tree), page)", "pass", "dr-fresh"),
    ("dashrun-starter-from-the-kit-folder", dashrun, "_starter(tree)", "_starter()", "dr-tree"),
    ("dashrun-no-page-folder", dashrun, "os.makedirs(os.path.dirname(page), exist_ok=True)", "pass", "dr-ok"),
    ("dashrun-page-folder-takes-the-page-name", dashrun, "os.makedirs(os.path.dirname(page), exist_ok=True)",
     "os.makedirs(page, exist_ok=True)", "dr-ok"),
    ("dashrun-page-folder-must-be-new", dashrun, "exist_ok=True", "exist_ok=False", "dr-fresh"),
    ("dashrun-page-at-the-root", dashrun, "w.p(PAGE_REL)", 'w.p("build-dashboard.html")', "dr-ok"),
    ("dashrun-page-argument-absolute", dashrun, '"--page", PAGE_REL', '"--page", page', "dr-argv"),
    ("dashrun-other-slug", dashrun, '"--slug", "acme"', '"--slug", "other"', "dr-argv"),
    ("dashrun-repo-is-the-cwd-folder", dashrun, '"--repo", w.repo', '"--repo", w.cwd', "dr-ok"),
    ("dashrun-no-repo-argument", dashrun, '"--repo", w.repo, ', "", "dr-ok"),
    ("dashrun-not-isolated", dashrun, '"-I", ', "", "dr-argv"),
    ("dashrun-no-such-interpreter", dashrun, '[sys.executable, "-I"', '["python", "-I"', "dr-argv"),
    ("dashrun-script-from-the-kit-folder", dashrun, 'K.script_path("dashboard.py", tree)', 'K.script_path("dashboard.py")', "dr-tree"),
    ("dashrun-runs-in-the-repo", dashrun, "w.cwd, w.env(with_bin=True)", "w.repo, w.env(with_bin=True)", "dr-cwd"),
    ("dashrun-no-bin-folder", dashrun, "w.env(with_bin=True)", "w.env()", "dr-env"),
    ("dashrun-whole-environment", dashrun, "w.env(with_bin=True)", "os.environ", "dr-env"),
    ("dashrun-long-time-limit", dashrun, "timeout=60)", "timeout=600)", "dr-timeout"),
    ("dashrun-no-time-limit", dashrun, "timeout=60)", "timeout=None)", "dr-timeout"),
    ("dashrun-ignores-the-exit-code", dashrun, "r.rc == 0", "True", "dr-rc"),
    ("dashrun-message-takes-stdout-first", dashrun, "(r.err or r.out)", "(r.out or r.err)", "dr-rc"),
    ("dashrun-message-drops-the-tail", dashrun, "(r.err or r.out)[-500:]", '""', "dr-rc"),
    ("dashrun-ignores-the-ok-flag", dashrun, "assert ok,", "assert True,", "dr-ok-flag"),
    ("dashrun-ok-reads-any-truth", dashrun, '.get("ok") is True', '.get("ok")', "dr-ok-flag"),
    ("dashrun-reads-another-key", dashrun, '.get("ok")', '.get("okay")', "dr-ok"),
    ("dashrun-catches-only-bad-json", dashrun, "except (ValueError, AttributeError):", "except ValueError:", "dr-ok-flag"),
    ("dashrun-catches-only-a-bad-shape", dashrun, "except (ValueError, AttributeError):", "except AttributeError:", "dr-ok-flag"),
    ("dashrun-ok-message-loses-the-flag", dashrun, 'dashboard.py stdout lacks "ok": true', "bad stdout", "dr-ok-flag"),
    ("dashrun-returns-the-starter", dashrun, 'open(page, "rb")', 'open(_starter(tree), "rb")', "dr-ok"),
    ("dashrun-returns-text", dashrun, 'open(page, "rb")', 'open(page, "r")', "dr-ok"),
    ("dashrun-returns-nothing", dashrun, "        return f.read()", "        f.read()", "dr-ok"),
    ("g1-ignores-the-b1-exit", g1, "r.rc == 0", "True", "g1-b1"),
    ("g1-b1-message-loses-the-tag", g1, '"G1 premise: B1 exited %s: %s"', '"B1 exited %s: %s"', "g1-b1"),
    ("g1-b1-message-drops-the-tail", g1, "(r.err or r.out)[-300:]", '""', "g1-b1"),
    ("g1-b1-in-another-mode", g1, "K.build_green(w)", 'K.build_green(w, "bad")', "g1-ok"),
    ("g1-b1-other-commit", g1, "K.build_green(w)", 'K.build_green(w, commit="0000000")', "g1-ok"),
    ("g1-b1-gets-the-driver-mode", g1, "K.build_green(w)", "K.build_green(w, mode)", "g1-ok"),
    ("g1-no-driver", g1, "K.fake_driver(w, mode)", "pass", "g1-ok"),
    ("g1-driver-ignores-the-mode", g1, "K.fake_driver(w, mode)", 'K.fake_driver(w, "all-ran")', "g1-mode"),
    ("g1-driver-unknown-argument", g1, "K.fake_driver(w, mode)", "K.fake_driver(w, mode, bogus=1)", "g1-ok"),
    ("g1-driver-after-the-gate", g1, "    K.fake_driver(w, mode)\n    g = w.GS()\n", "    g = w.GS()\n    K.fake_driver(w, mode)\n", "g1-ok"),
    ("g1-world-loses-the-checks", g1, "K.make_world(base, checks=checks)", "K.make_world(base)", "g1-checks"),
    ("g1-world-wrong-keyword", g1, "K.make_world(base, checks=checks)", "K.make_world(base, check=checks)", "g1-ok"),
    ("g1-gate-wants-zero", g1, _GX_WANT, "0", "g1-mode"),
    ("g1-gate-wants-one", g1, _GX_WANT, "1", "g1-ok"),
    ("g1-gate-ignores-want-rc", g1, _GX_WANT, '(0 if mode == "all-ran" else 1)', "g1-want-rc"),
    ("g1-want-rc-zero-reads-unset", g1, "if want_rc is None else want_rc", "if not want_rc else want_rc", "g1-want-rc"),
    ("g1-modes-swapped", g1, '(0 if mode == "all-ran" else 1)', '(1 if mode == "all-ran" else 0)', "g1-ok"),
    ("g1-gate-exit-unchecked", g1, "g.rc == want", "True", "g1-gs"),
    ("g1-gate-exit-inverted", g1, "g.rc == want", "g.rc != want", "g1-ok"),
    ("g1-gate-exit-as-truth", g1, "g.rc == want", "bool(g.rc) == bool(want)", "g1-want-rc"),
    ("g1-gate-message-loses-the-tag", g1, '"G1 premise: GS exited %s, want %s: %s"', '"GS exited %s, want %s: %s"', "g1-gs"),
    ("g1-gate-message-drops-the-tail", g1, "(g.err or g.out)[-300:]", '""', "g1-gs"),
    ("g1-returns-the-world-alone", g1, "return w, g", "return w", "g1-ok"),
    ("g1-returns-the-pair-reversed", g1, "return w, g", "return g, w", "g1-ok"),
    ("d12-no-twelve-checks", d12, ", checks=K.checks_12_text()", "", "d12-ok"),
    ("d12-other-spec-text", d12, "K.checks_12_text()", 'K.checks_12_text("other")', "d12-ok"),
    ("d12-returns-the-pair", d12, ")[0]", ")", "d12-ok"),
    ("d12-returns-the-gate-run", d12, ")[0]", ")[1]", "d12-ok"),
    ("d12-loses-the-mode", d12, "g1(base, mode, ", "g1(base, ", "d12-mode"),
    ("fp-no-prepare", fp_world, "    P.qo_prep(w)\n", "", "fp-ok"),
    ("fp-prepares-twice", fp_world, "    P.qo_prep(w)\n", "    P.qo_prep(w)\n    P.qo_prep(w)\n", "fp-ok"),
    ("fp-second-pick-passes", fp_world, '("QA-ACME-02", "fail", "wrong status")', '("QA-ACME-02", "pass", None)', "fp-ok"),
    ("fp-picks-lose-the-note", fp_world, ", note=note", "", "fp-ok"),
    ("fp-note-text", fp_world, '"wrong status"', '"wrong"', "fp-ok"),
    ("fp-no-third-pick", fp_world, '"wrong status"),\n' + " " * 27 + '("QA-ACME-03", "pass", None)):', '"wrong status"),):', "fp-ok"),
    ("fp-no-first-pick", fp_world, '(("QA-ACME-01", "pass", None), ', "(", "fp-ok"),
    ("fp-picks-swapped", fp_world, '("QA-ACME-01", "pass", None), ("QA-ACME-02", "fail", "wrong status"),',
     '("QA-ACME-02", "fail", "wrong status"), ("QA-ACME-01", "pass", None),', "fp-ok"),
    ("fp-pick-arguments-swapped", fp_world, "P.qo_pick(w, cid, ans, note=note)", "P.qo_pick(w, ans, cid, note=note)", "fp-ok"),
    ("fp-pick-other-build", fp_world, "P.qo_pick(w, cid, ans, note=note)", 'P.qo_pick(w, cid, ans, note=note, build_id="x")', "fp-ok"),
    ("fp-ignores-a-pick-exit", fp_world, "r.rc == 0", "True", "fp-pick-rc"),
    ("fp-pick-message-loses-the-tag", fp_world, '"FP premise: PICK %s %s exited %s: %s"', '"PICK %s %s exited %s: %s"', "fp-pick-rc"),
    ("fp-pick-message-drops-the-tail", fp_world, "(r.err or r.out)[-300:]", '""', "fp-pick-rc"),
    ("fp-no-closing-driver", fp_world, '    K.fake_driver(w, "all-ran")\n', "", "fp-ok"),
    ("fp-closing-driver-lies", fp_world, 'K.fake_driver(w, "all-ran")', 'K.fake_driver(w, "liar")', "fp-ok"),
    ("fp-g1-in-another-mode", fp_world, "g1(base)", 'g1(base, "blocked-02")', "fp-ok"),
    ("fp-g1-with-twelve-checks", fp_world, "g1(base)", "g1(base, checks=K.checks_12_text())", "fp-ok"),
    ("fp-returns-the-gate-run", fp_world, "return w", "return _g", "fp-ok"),
]


@pytest.mark.parametrize("label,fn,old,new,case", GX_PLANTS, ids=[p[0] for p in GX_PLANTS])
def test_a_planted_fault_in_a_recipe_helper_reads_wrong_on_its_check_for_claim_48(tmp_path, label, fn, old, new, case):
    """@claim C-STAGE-48 the recipe helpers can be wrong: with this one fault planted, the named check reads wrong."""
    wrong = gx_wrong(gx_ns(fn, old, new), tmp_path, only=case)
    assert caught(wrong, case), "the helpers with %s planted still read %s right" % (label, case)


def test_the_recipe_helper_plants_have_unique_labels_and_every_check_holds_one_for_claim_48():
    """@claim C-STAGE-48 each recipe-helper plant has its own label and names a check of the table, every helper holds a plant, and
    every check of the table is the named check of some plant (each check can say NO)."""
    labels = [p[0] for p in GX_PLANTS]
    assert len(labels) == len(set(labels)) >= 120
    assert {p[4] for p in GX_PLANTS} == {c[0] for c in GX_CHECKS}
    assert {p[1].__name__ for p in GX_PLANTS} == {f.__name__ for f in GX_FUNCS}


SAMPLE_PATCHES = P.sample_patches(SCEN)

if __name__ == "__main__":
    P.lane_main(LANE, SCEN)
