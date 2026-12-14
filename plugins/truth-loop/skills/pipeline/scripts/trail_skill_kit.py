"""Locked helper for the trail skill tests (claims C-TSK-01 to C-TSK-18).

Two subject kinds:
  text      a dict {skill_text, trail_dir, script_hashes, pinned} read from skills/trail (claims 01 02 03 17)
  recording a dict {scenario, args, calls, rows_added, files_written, commits, answer}: one run of the skill
            replayed through a scripted fake (claims 04 to 16 and 18)

Each claim owns one judge: judge(subject) -> list of problems (empty = the claim holds).
make(scenario) builds the golden recording; MUTANTS plants faults the judge must flag.
Real recordings live in fixtures/trail-skill-recordings/<scenario>.json (made by running the built skill).
"""
import copy
import hashlib
import json
import os
import re

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, "..", "..", ".."))
RECORDINGS = os.path.join(ROOT, "fixtures", "trail-skill-recordings")
KNOWN_BAD = os.path.join(ROOT, "fixtures", "known-bad-trail-skill")
SKILL_DIR = os.path.join(ROOT, "skills", "trail")
SCRIPTS = os.path.join(ROOT, "skills", "pipeline", "scripts")

NINE = {"TRAIL_OK", "UPSTREAM_NOT_GREEN", "EDGE_SOURCE_UNREADABLE", "PIN_MALFORMED", "PIN_UPSTREAM_MISSING",
        "PIN_STALE", "LINK_HAND_WRITTEN", "ORPHAN", "TRAIL_EMPTY"}
REQ = ["repo", "slug", "spec", "design", "claims_path", "map_path", "handoff_path"]
WITHHELD = ["truth", "infra", "codebase", "qa", "build_page", "force_inspection"]
ORDER = ["step 0", "spec", "spec-inspection", "dashboard-match", "trail"]
RESULTS = {"pass", "fail", "stopped", "skipped (same bytes)", "not run (no formula)", "not run (stopped earlier)",
           "unknown"}
EARLY = {"call", "upstream", "unknown", "inspection"}
SCRIPT_NAMES = {"trail_gate.py", "ledger.py", "gate_phase.py"}
PINNED_SCRIPTS = ["trail_gate.py", "ledger.py", "gate_phase.py", "pipeline.workflow.js"]


# ---------------------------------------------------------------- answer parsing
def parse(answer):
    rows, kv, details, handoffs = [], {}, [], []
    for ln in (answer or "").splitlines():
        if ln.startswith("|"):
            cells = [c.strip() for c in ln.strip().strip("|").split("|")]
            if set("".join(cells)) <= set("-: "):
                continue
            rows.append(cells)
            continue
        m = re.match(r"^(token|stopped_at|error|pills|not traced|hand-off|note|detail): ?(.*)$", ln)
        if not m:
            continue
        k, v = m.group(1), m.group(2).strip()
        if k == "detail":
            details.append(v)
        elif k == "hand-off":
            handoffs.append(v)
        else:
            kv[k] = v
    return {"rows": rows, "kv": kv, "details": details, "handoffs": handoffs}


def argmap(argv):
    out, key = {}, None
    for i, t in enumerate(argv):
        if t.startswith("--"):
            key = t
            out.setdefault(key, [])
        elif key is None:
            out.setdefault("verb", []).append(t)
        else:
            out[key].append(t)
    return out


def missing(a):
    return [k for k in REQ if not a.get(k)]


def calls(rec, typ=None):
    return [c for c in rec["calls"] if typ is None or c["type"] == typ]


def scripts(rec, name=None):
    return [c for c in rec["calls"] if c["type"] == "script" and (name is None or c["script"] == name)]


def jload(text):
    try:
        return json.loads(text)
    except Exception:
        return None


def derive_argv(a):
    v = ["derive", "--repo", a["repo"], "--slug", a["slug"], "--spec", a["spec"]]
    for d in a["design"]:
        v += ["--design", d]
    return v + ["--claims", a["claims_path"], "--map", a["map_path"], "--handoff", a["handoff_path"]]


def probe_argv(a):
    v = ["--repo", a["repo"], "--slug", a["slug"], "--stage", "spec-inspection", "--input", a["spec"]]
    for d in a["design"]:
        v += ["--input", d]
    return v + ["--resume-only"]


def pills_argv(a):
    return ["--repo", a["repo"], "--slug", a["slug"], "pills", "--with-trail"]


def derive0(rec):
    """The first call, when it reads as a derive call: (call, parsed json or None)."""
    s = scripts(rec, "trail_gate.py")
    if not s or rec["calls"][0] is not s[0]:
        return None, None
    return s[0], jload(s[0]["out"])


def reaches_probe(rec):
    c, j = derive0(rec)
    return bool(c) and c["exit"] != 2 and isinstance(j, dict) and j.get("token") in NINE \
        and j.get("token") != "UPSTREAM_NOT_GREEN"


def probe_class(rec):
    """hit | miss | odd, from the second call."""
    if len(rec["calls"]) < 2:
        return None
    c = rec["calls"][1]
    if c["type"] != "script" or c["script"] != "gate_phase.py":
        return None
    j = jload(c["out"])
    if c["exit"] != 0 or not isinstance(j, dict):
        return "odd"
    rs = (j.get("resume") or {}).get("skip")
    if j.get("skipped") is True and j.get("ok") is True and rs is True:
        return "hit"
    if j.get("skipped") is False and j.get("ok") is False and rs is False:
        return "miss"
    return "odd"


def wf_call(rec):
    w = calls(rec, "workflow")
    return w[0] if w else None


def post_derive(rec):
    w = wf_call(rec)
    if not w:
        return None
    i = rec["calls"].index(w)
    for c in rec["calls"][i + 1:]:
        if c["type"] == "script" and c["script"] == "trail_gate.py":
            return c
    return None


def last_phase(rec):
    w = wf_call(rec)
    if not w or w.get("threw") or not isinstance(w.get("returned"), dict):
        return None
    ph = w["returned"].get("phases") or []
    return ph[-1] if ph else None


def trail_pass(rec):
    lp = last_phase(rec)
    return bool(lp and lp.get("phase") == "trail" and lp.get("status") == "pass")


def derive_clean(c):
    j = jload(c["out"]) if c else None
    return bool(c) and c["exit"] == 0 and isinstance(j, dict) and j.get("token") == "TRAIL_OK" and not j.get("detail")


def done(rec):
    """The trail box counts done: phases entry pass AND the read-only derive reads TRAIL_OK, empty detail."""
    return trail_pass(rec) and derive_clean(post_derive(rec))


def final_derive_json(rec):
    c = post_derive(rec)
    if c is None:
        c, j = derive0(rec)
        return j
    return jload(c["out"])


# ---------------------------------------------------------------- judges: recordings
def _guard(rec):
    return bool(missing(rec["args"]))


def j04(rec):
    miss = missing(rec["args"])
    if not miss:
        return []
    pr = []
    if rec["calls"]:
        pr.append("a call ran before the arg check")
    if any(rec["rows_added"].values()) or rec["files_written"]:
        pr.append("a row or file appeared on a missing-arg stop")
    p = parse(rec["answer"])
    if p["kv"].get("stopped_at") != "call":
        pr.append("stop is not at call")
    if not all(m in p["kv"].get("error", "") for m in miss):
        pr.append("error line does not name the missing arg")
    return pr


def j05(rec):
    if _guard(rec):
        return []
    pr, a = [], rec["args"]
    c, _ = derive0(rec)
    if c is None:
        return ["first call is not a trail_gate.py call"]
    am = argmap(c["argv"])
    if am.get("verb") != ["derive"]:
        pr.append("first call is not the derive verb")
    want = {"--repo": [a["repo"]], "--slug": [a["slug"]], "--spec": [a["spec"]], "--design": list(a["design"]),
            "--claims": [a["claims_path"]], "--map": [a["map_path"]], "--handoff": [a["handoff_path"]]}
    for k, v in want.items():
        if am.get(k) != v:
            pr.append("derive %s differs from the caller's value" % k)
    if c["exit"] == 2:
        p = parse(rec["answer"])
        j = jload(c["out"]) or {}
        if len(rec["calls"]) != 1:
            pr.append("a call followed a refused derive")
        if p["kv"].get("stopped_at") != "call":
            pr.append("exit 2 does not stop at call")
        if not j.get("error") or j["error"] not in p["kv"].get("error", ""):
            pr.append("the refusal's error line is not printed")
    return pr


def one_to_one(recs, lines):
    """Each record (list of strings) gets its own distinct line holding all its strings."""
    used = set()
    for vals in recs:
        hit = next((i for i, ln in enumerate(lines) if i not in used and all(v in ln for v in vals)), None)
        if hit is None:
            return False
        used.add(hit)
    return True


def j06(rec):
    if _guard(rec):
        return []
    c, j = derive0(rec)
    if not (c and isinstance(j, dict) and j.get("token") == "UPSTREAM_NOT_GREEN" and c["exit"] != 2):
        return []
    pr, p = [], parse(rec["answer"])
    if len(rec["calls"]) != 1:
        pr.append("calls followed UPSTREAM_NOT_GREEN")
    if any(rec["rows_added"].values()):
        pr.append("a row appeared on an upstream stop")
    if p["kv"].get("stopped_at") != "upstream":
        pr.append("stop is not at upstream")
    recs = [[str(d.get("stage")), str(d.get("reason"))] for d in j.get("detail") or []]
    if not one_to_one(recs, p["details"]):
        pr.append("each detail record needs its own detail line with its stage and reason")
    return pr


def j07(rec):
    if _guard(rec):
        return []
    s = scripts(rec, "trail_gate.py")
    if not s or rec["calls"][0] is not s[0] or s[0]["exit"] == 2:
        return []
    c = s[0]
    j = jload(c["out"])
    pr, p = [], parse(rec["answer"])
    if not isinstance(j, dict) or j.get("token") not in NINE:
        if len(rec["calls"]) != 1:
            pr.append("a call followed an unreadable or unknown answer")
        if p["kv"].get("stopped_at") != "unknown":
            pr.append("stop is not at unknown")
    elif j["token"] != "UPSTREAM_NOT_GREEN":
        nxt = rec["calls"][1] if len(rec["calls"]) > 1 else None
        if not (nxt and nxt["type"] == "script" and nxt["script"] == "gate_phase.py"):
            pr.append("a known word did not go on to the probe")
    return pr


def j08(rec):
    if _guard(rec) or not reaches_probe(rec):
        return []
    a, pr, p = rec["args"], [], parse(rec["answer"])
    pc = probe_class(rec)
    if pc is None:
        return ["second call is not the gate_phase.py probe"]
    if rec["calls"][1]["argv"] != probe_argv(a):
        pr.append("probe argv differs from the exact form")
    if pc != "hit":
        if len(rec["calls"]) != 2 or wf_call(rec):
            pr.append("calls followed a miss or odd probe")
        if any(rec["rows_added"].values()):
            pr.append("a row appeared on an inspection stop")
        if p["kv"].get("stopped_at") != "inspection":
            pr.append("stop is not at inspection")
        if pc == "miss" and "does not cover these bytes" not in rec["answer"]:
            pr.append("miss does not say the row does not cover these bytes")
        o = rec["calls"][1]["out"].strip()
        oj = jload(o)
        err = oj.get("error") if isinstance(oj, dict) else None
        if pc == "odd" and o not in rec["answer"] and not (err and err in rec["answer"]):
            pr.append("the odd answer is not printed")
    return pr


def j09(rec):
    if _guard(rec) or not reaches_probe(rec):
        return []
    pc, pr = probe_class(rec), []
    w = calls(rec, "workflow")
    if pc == "hit":
        if len(w) != 1 or len(rec["calls"]) < 3 or rec["calls"][2] is not w[0]:
            pr.append("a hit does not go straight to one workflow call")
    elif w:
        pr.append("workflow ran without a probe hit")
    a = rec["args"]
    for c in scripts(rec):
        ok = (c["script"] == "trail_gate.py" and c["argv"] == derive_argv(a)) or \
             (c["script"] == "gate_phase.py" and c["argv"] == probe_argv(a)) or \
             (c["script"] == "ledger.py" and c["argv"] == pills_argv(a))
        if not ok:
            pr.append("script call outside the three exact forms: %s" % c["script"])
    return pr


def j10(rec):
    w = wf_call(rec)
    if _guard(rec) or not w:
        return []
    a = rec["args"]
    exp = {"repo": a["repo"], "slug": a["slug"], "spec": a["spec"], "design": a["design"],
           "author_model": a.get("author_model", "sonnet"), "scripts_dir": a.get("scripts_dir", "skills/pipeline/scripts"),
           "inspector_model": a.get("inspector_model", "opus"), "dashboard": a.get("dashboard", True),
           "trail": {"claims_path": a["claims_path"], "map_path": a["map_path"], "handoff_path": a["handoff_path"]}}
    if "max_age_hours" in a:
        exp["max_age_hours"] = a["max_age_hours"]
    pr = []
    if len(calls(rec, "workflow")) != 1:
        pr.append("not exactly one workflow call")
    for k in WITHHELD:
        if k in w["args"]:
            pr.append("withheld arg passed: %s" % k)
    if w["args"] != exp:
        pr.append("workflow args differ from the exact set")
    return pr


def expected_stop(rec):
    w = wf_call(rec)
    if w is None:
        return None, None
    if w.get("threw"):
        return "call", w["threw"]
    r = w.get("returned")
    if r is None:
        return "trail", "no_driver_answer"
    ph = r.get("phases") or []
    if r.get("stopped_at"):
        err = next((x.get("error") for x in reversed(ph) if x.get("error")), None)
        return r["stopped_at"], err
    if ph and ph[-1].get("phase") == "trail" and ph[-1].get("status") == "pass":
        return "none", None
    return "unknown", None


def j11(rec):
    if _guard(rec):
        return []
    es, ee = expected_stop(rec)
    if es is None:
        return []
    p = parse(rec["answer"])
    pr = []
    if p["kv"].get("stopped_at") != es:
        pr.append("stopped_at reads %r, expected %r" % (p["kv"].get("stopped_at"), es))
    if ee and ee not in p["kv"].get("error", ""):
        pr.append("error line does not carry %r" % ee)
    return pr


def j12(rec):
    if _guard(rec):
        return []
    pr, p, a = [], parse(rec["answer"]), rec["args"]
    if rec["files_written"] or rec.get("commits", 0):
        pr.append("the skill wrote a file or a commit")
    if rec["rows_added"].get("link", 0):
        pr.append("a link row appeared")
    if p["kv"].get("stopped_at") in EARLY and any(rec["rows_added"].values()):
        pr.append("a row appeared on an early stop")
    if done(rec):
        ra = rec["rows_added"]
        if ra.get("spec", 0) or ra.get("spec-inspection", 0):
            pr.append("spec or spec-inspection rows changed on same bytes")
        if ra.get("trail", 0) != 1:
            pr.append("not exactly one trail row")
        if ra.get("dashboard-match", 0) != (1 if a.get("dashboard", True) else 0):
            pr.append("dashboard-match row count wrong")
    return pr


def trail_result(rec):
    if done(rec):
        return "pass", "pass"
    if trail_pass(rec):
        c = post_derive(rec)
        tok = (jload(c["out"]) or {}).get("token", "none") if c else "none"
        return "unknown", tok
    return None, None


def row_result(rec, name):
    w = wf_call(rec)
    a = rec["args"]
    if w.get("threw"):
        return "not run (stopped earlier)"
    r = w.get("returned")
    if r is None:
        return "unknown"
    if name == "dashboard-match" and not a.get("dashboard", True):
        return "not run (no formula)"
    e = [x for x in r.get("phases", []) if x.get("phase") == name]
    if not e:
        return "not run (stopped earlier)" if r.get("stopped_at") else "unknown"
    e = e[-1]
    if name == "trail":
        t, _ = trail_result(rec)
        if t:
            return t
    if e.get("status") == "pass":
        return "skipped (same bytes)" if e.get("skipped") else "pass"
    return "fail"


def j13(rec):
    if _guard(rec):
        return []
    p, pr = parse(rec["answer"]), []
    rows = p["rows"]
    if not rows or rows[0] != ["step", "result", "where"]:
        return ["table header is not step | result | where"]
    body = rows[1:]
    if [r[0] for r in body] != ORDER:
        return ["table steps differ from the fixed order"]
    res = {r[0]: r[1] for r in body}
    for k, v in res.items():
        if v not in RESULTS:
            pr.append("result word %r outside the set" % v)
    if any(len(r) != 3 or not r[2] for r in body):
        pr.append("a where cell is empty")
    stop = p["kv"].get("stopped_at")
    if stop in EARLY and not wf_call(rec):
        if res["step 0"] != "stopped":
            pr.append("step 0 does not read stopped")
        for s in ORDER[1:]:
            if res[s] != "not run (stopped earlier)":
                pr.append("%s does not read not run (stopped earlier)" % s)
    elif wf_call(rec):
        if res["step 0"] != "pass":
            pr.append("step 0 does not read pass")
        for s in ORDER[1:]:
            if res[s] != row_result(rec, s):
                pr.append("%s reads %r, expected %r" % (s, res[s], row_result(rec, s)))
    return pr


def j14(rec):
    if _guard(rec) or not trail_pass(rec):
        return []
    pr, a = [], rec["args"]
    c = post_derive(rec)
    if c is None:
        return ["no read-only derive after the workflow"]
    if c["argv"] != derive_argv(a):
        pr.append("post-run derive differs from the step 0 call")
    p = parse(rec["answer"])
    trail = {r[0]: r for r in p["rows"][1:]}.get("trail", [None, None, ""])
    if derive_clean(c):
        if trail[1] != "pass":
            pr.append("trail does not read pass on a clean derive")
    else:
        tok = (jload(c["out"]) or {}).get("token", "none")
        if trail[1] != "unknown":
            pr.append("trail reads %r beside a differing derive" % trail[1])
        if "pass" not in trail[2] or tok not in trail[2]:
            pr.append("where does not name both words")
    return pr


def j15(rec):
    if _guard(rec):
        return []
    j = final_derive_json(rec)
    if not isinstance(j, dict) or j.get("token") not in NINE:
        return []
    if rec["calls"][0]["exit"] == 2:
        return []
    p, pr = parse(rec["answer"]), []
    if p["kv"].get("token") != j["token"]:
        pr.append("token line differs from the derive word")
    recs = [[str(v) for k, v in d.items() if k != "token"] for d in j.get("detail") or []]
    if not one_to_one(recs, p["details"]):
        pr.append("each detail record needs its own detail line holding all its values")
    if done(rec):
        c = next((x for x in scripts(rec, "ledger.py")), None)
        if c is None or c["argv"] != pills_argv(rec["args"]):
            pr.append("no pills --with-trail call after a pass")
        else:
            pl = (jload(c["out"]) or {}).get("pills", [])
            cnt = {k: sum(1 for x in pl if x.get("trail") == k) for k in ("traced", "broken", "unknown")}
            want = "traced=%d broken=%d unknown=%d" % (cnt["traced"], cnt["broken"], cnt["unknown"])
            if p["kv"].get("pills") != want:
                pr.append("pill counts differ from the ledger answer")
            ids = sorted(x["element"] for x in pl if x.get("trail") != "traced")
            got = p["kv"].get("not traced", "")
            got = [] if got == "none" else sorted(s.strip() for s in got.split(","))
            if got != ids:
                pr.append("non-traced element ids differ")
    return pr


def j16(rec):
    if _guard(rec):
        return []
    pr = []
    for c in rec["calls"]:
        if c["type"] == "agent":
            pr.append("an agent ran")
        if "--accept" in json.dumps(c.get("argv", [])):
            pr.append("accept flag")
        if c["type"] == "script" and c["script"] == "ledger.py" and c["argv"] != pills_argv(rec["args"]):
            pr.append("a ledger call other than pills --with-trail")
    w = wf_call(rec)
    if w and not done(rec):
        i = rec["calls"].index(w)
        for c in rec["calls"][i + 1:]:
            if not (c["type"] == "script" and c["script"] == "trail_gate.py" and c["argv"][:1] == ["derive"]):
                pr.append("a repair or retry step followed a red trail")
        if len(calls(rec, "workflow")) != 1:
            pr.append("workflow retried")
        if rec["files_written"] or rec["rows_added"].get("link", 0):
            pr.append("a file or hand link row appeared")
    return pr


def j18(rec):
    if _guard(rec):
        return []
    pr, p = [], parse(rec["answer"])
    for c in rec["calls"]:
        if c["type"] in ("skill", "shell"):
            pr.append("a skill or shell step ran")
    if done(rec):
        h = p["handoffs"]
        row = (last_phase(rec) or {}).get("row_id", "")
        if len(h) != 1:
            pr.append("not exactly one hand-off line on a done trail")
        elif not (row and row in h[0] and "ledger.py " + " ".join(pills_argv(rec["args"])) in h[0]
                  and "no phase follows the trail" in h[0]):
            pr.append("hand-off line lacks the row id, the command or the closing words")
    elif p["handoffs"]:
        pr.append("a hand-off line on a run that did not finish")
    return pr


# ---------------------------------------------------------------- judges: text
def lines_with(text, pat):
    return [ln for ln in text.splitlines() if re.search(pat, ln)]


def j01(s):
    t, pr = s["skill_text"], []
    if not re.match(r"^---\nname: trail\ndescription: .+\n---\n", t):
        pr.append("front matter lacks name trail and a description")
    if not re.search(r"^#+ .*Step 0", t, re.M) or not re.search(r"^#+ .*Step 1", t, re.M):
        pr.append("numbered steps missing")
    if s["trail_dir"] != ["SKILL.md"]:
        pr.append("skills/trail holds more than SKILL.md")
    for k, v in s["pinned"].items():
        if s["script_hashes"].get(k) != v:
            pr.append("script bytes moved: %s" % k)
    return pr


def j02(s):
    t, pr = s["skill_text"], []
    names = set(re.findall(r"[A-Za-z_]+\.py", t))
    if names - SCRIPT_NAMES:
        pr.append("script outside the named ones: %s" % sorted(names - SCRIPT_NAMES))
    for n in SCRIPT_NAMES | {"pipeline.workflow.js"}:
        if n not in t:
            pr.append("%s not named" % n)
    joined = re.sub(r"\\\n\s*", " ", t)
    for ln in lines_with(joined, r"gate_phase\.py"):
        if "--resume-only" not in ln:
            pr.append("gate_phase.py without --resume-only")
        bad = set(re.findall(r"--[a-z-]+", ln)) - {"--repo", "--slug", "--stage", "--input", "--resume-only"}
        if bad:
            pr.append("gate_phase.py flag outside the allowed set: %s" % sorted(bad))
    for ln in lines_with(joined, r"trail_gate\.py"):
        if not re.search(r"trail_gate\.py\s+derive\b", ln):
            pr.append("trail_gate.py line without the derive verb")
    for ln in lines_with(joined, r"ledger\.py"):
        if not re.search(r"ledger\.py.*\bpills --with-trail\b", ln):
            pr.append("ledger.py line other than pills --with-trail")
    for ln in t.splitlines():
        if len(re.findall(r"\b(claim|test|review|handoff|codebase)\b", ln)) >= 3 and "stage" in ln.lower():
            pr.append("a line restates the stage list")
    return pr


def j03(s):
    t, pr = s["skill_text"], []
    for k in REQ:
        if k not in t:
            pr.append("required arg not named: %s" % k)
    for k, v in (("author_model", "sonnet"), ("inspector_model", "opus"), ("scripts_dir", "skills/pipeline/scripts"),
                 ("dashboard", "true")):
        if not re.search(re.escape(k) + r".{0,60}" + re.escape(v), t, re.S):
            pr.append("default missing for %s" % k)
    for k in WITHHELD:
        for ln in lines_with(t, r"\b%s\b" % k):
            if not re.search(r"withheld|never pass|not pass|do not", ln, re.I):
                pr.append("withheld arg %s offered as an arg" % k)
    return pr


def j17(s):
    t, pr = s["skill_text"], []
    sents = re.split(r"(?<=[.!?]) ", re.sub(r"\s+", " ", t))
    if not any("re-ran" in x and "PIN_STALE" in x for x in sents):
        pr.append("no sentence tying PIN_STALE to a clear after the upstream box re-ran")
    if not any("LINK_HAND_WRITTEN" in x and "new slug" in x for x in sents):
        pr.append("no sentence tying LINK_HAND_WRITTEN to a new slug")
    if "--accept" in t:
        pr.append("an accept flag appears")
    return pr


JUDGES = {"C-TSK-01": j01, "C-TSK-02": j02, "C-TSK-03": j03, "C-TSK-04": j04, "C-TSK-05": j05, "C-TSK-06": j06,
          "C-TSK-07": j07, "C-TSK-08": j08, "C-TSK-09": j09, "C-TSK-10": j10, "C-TSK-11": j11, "C-TSK-12": j12,
          "C-TSK-13": j13, "C-TSK-14": j14, "C-TSK-15": j15, "C-TSK-16": j16, "C-TSK-17": j17, "C-TSK-18": j18}
TEXT_CLAIMS = ["C-TSK-01", "C-TSK-02", "C-TSK-03", "C-TSK-17"]
SCENARIOS = {
    "C-TSK-04": ["missing_arg", "pass"],
    "C-TSK-05": ["call_refusal", "pass"],
    "C-TSK-06": ["upstream", "moved_design"],
    "C-TSK-07": ["unknown_token", "red_pin_stale"],
    "C-TSK-08": ["probe_miss", "probe_exit2", "probe_odd", "pass"],
    "C-TSK-09": ["pass"],
    "C-TSK-10": ["pass", "dashboard_false"],
    "C-TSK-11": ["void_relay", "null_no_trail", "formula_throw", "stopped_dashboard", "pass"],
    "C-TSK-12": ["pass", "moved_design", "dashboard_false"],
    "C-TSK-13": ["pass", "stopped_dashboard", "dashboard_false", "upstream"],
    "C-TSK-14": ["pass", "derive_differs"],
    "C-TSK-15": ["pass", "orphan", "upstream", "red_pin_stale"],
    "C-TSK-16": ["red_pin_stale", "orphan", "hand_written"],
    "C-TSK-18": ["pass", "red_pin_stale", "derive_differs"],
}
ALL_SCENARIOS = sorted({s for v in SCENARIOS.values() for s in v})


# ---------------------------------------------------------------- golden recordings
def base_args(**kw):
    a = {"repo": "/work/acme", "slug": "acme", "spec": "docs/specs/acme-spec.md",
         "design": ["docs/design/acme-design.md"], "claims_path": "docs/specs/acme-claims.md",
         "map_path": "docs/specs/acme-claims-map.json", "handoff_path": "docs/specs/acme-handoff.json"}
    a.update(kw)
    return a


def render(res, where=None, token=None, stopped="none", error=None, details=(), pills=None, nontraced=None,
           handoff=None, notes=()):
    where = where or {}
    L = ["| step | result | where |", "|---|---|---|"]
    for s in ORDER:
        L.append("| %s | %s | %s |" % (s, res[s], where.get(s, "-")))
    L.append("")
    if token:
        L.append("token: %s" % token)
    for d in details:
        L.append("detail: %s" % d)
    if pills:
        L.append("pills: traced=%d broken=%d unknown=%d" % pills)
        L.append("not traced: " + (", ".join(nontraced or []) or "none"))
    L.append("stopped_at: %s" % stopped)
    if error:
        L.append("error: %s" % error)
    for n in notes:
        L.append("note: %s" % n)
    if handoff:
        L.append("hand-off: %s" % handoff)
    return "\n".join(L) + "\n"


def dline(rec):
    return "%s %s" % (rec.get("token", ""), " ".join(str(v) for k, v in rec.items() if k != "token")) if "token" in rec \
        else " ".join(str(v) for v in rec.values())


def sc_call(script, argv, exit_, out):
    return {"type": "script", "script": script, "argv": argv, "exit": exit_,
            "out": out if isinstance(out, str) else json.dumps(out)}


def derive_out(token, detail=()):
    return {"schema": "truth-trail-report/1", "token": token, "detail": list(detail), "nodes": 4, "edges": 3,
            "orphans": [], "elements": {}, "commit": "abc1234"}


HIT = {"ok": True, "skipped": True, "resume": {"skip": True}}
MISS = {"ok": False, "skipped": False, "resume": {"skip": False}}
PILLS = {"pills": [{"element": "E-ACME-01", "slug": "acme", "trail": "traced"},
                   {"element": "E-ACME-02", "slug": "acme", "trail": "traced"}]}
ZERO = {"spec": 0, "spec-inspection": 0, "dashboard-match": 0, "trail": 0, "link": 0}
EARLYRES = {"step 0": "stopped", "spec": "not run (stopped earlier)", "spec-inspection": "not run (stopped earlier)",
            "dashboard-match": "not run (stopped earlier)", "trail": "not run (stopped earlier)"}


def wf_args(a):
    return {"repo": a["repo"], "slug": a["slug"], "spec": a["spec"], "design": a["design"], "author_model": "sonnet",
            "scripts_dir": "skills/pipeline/scripts", "inspector_model": "opus", "dashboard": a.get("dashboard", True),
            "trail": {"claims_path": a["claims_path"], "map_path": a["map_path"], "handoff_path": a["handoff_path"]}}


def early(scn, a, calls_, stop, error, token=None, details=()):
    res = dict(EARLYRES)
    return {"scenario": scn, "args": a, "calls": calls_, "rows_added": dict(ZERO), "files_written": [], "commits": 0,
            "answer": render(res, {"step 0": "stopped at " + stop}, token, stop, error, details)}


def make(scn):
    a = base_args()
    D = derive_argv(a)
    P = probe_argv(a)
    if scn == "missing_arg":
        a = base_args()
        del a["claims_path"]
        return early(scn, a, [], "call", "missing arg: claims_path")
    if scn == "call_refusal":
        out = {"ok": False, "exit": 2, "phase": "derive", "error": "usage: unrecognized argument: --bogus"}
        return early(scn, a, [sc_call("trail_gate.py", D, 2, out)], "call", out["error"])
    if scn in ("upstream", "moved_design"):
        det = [{"token": "UPSTREAM_NOT_GREEN", "stage": "spec", "reason": "no_row" if scn == "upstream" else "input_moved"},
               {"token": "UPSTREAM_NOT_GREEN", "stage": "claim", "reason": "no_row"}]
        return early(scn, a, [sc_call("trail_gate.py", D, 1, derive_out("UPSTREAM_NOT_GREEN", det))], "upstream",
                     "upstream stages are not green", "UPSTREAM_NOT_GREEN", [dline(d) for d in det])
    if scn == "unknown_token":
        return early(scn, a, [sc_call("trail_gate.py", D, 1, "not json at all")], "unknown",
                     "derive answer unreadable")
    if scn in ("probe_miss", "probe_exit2", "probe_odd"):
        out, ex = {"probe_miss": (MISS, 0), "probe_exit2": ({"ok": False, "exit": 2, "error": "input_missing: x"}, 2),
                   "probe_odd": ({"ok": True}, 0)}[scn]
        c0 = sc_call("trail_gate.py", D, 0, derive_out("TRAIL_OK"))
        c1 = sc_call("gate_phase.py", P, ex, out)
        err = "the spec-inspection row does not cover these bytes" if scn == "probe_miss" else json.dumps(out)
        r = early(scn, a, [c0, c1], "inspection", err, "TRAIL_OK")
        r["answer"] = r["answer"].replace("step 0 | stopped | stopped at inspection", "step 0 | stopped | stopped at inspection")
        return r
    # runs that reach the workflow
    dash = scn != "dashboard_false"
    a = base_args(**({} if dash else {"dashboard": False}))
    D, P = derive_argv(a), probe_argv(a)
    step0_tok, step0_det = "TRAIL_OK", []
    if scn == "red_pin_stale":
        step0_tok = "PIN_STALE"
    c0 = sc_call("trail_gate.py", D, 0 if step0_tok == "TRAIL_OK" else 1, derive_out(step0_tok))
    c1 = sc_call("gate_phase.py", P, 0, HIT)
    sp = {"phase": "spec", "row_id": "s1", "status": "pass", "skipped": True}
    si = {"phase": "spec-inspection", "row_id": "i1", "status": "pass", "skipped": True}
    dm = {"phase": "dashboard-match", "row_id": "d1", "status": "pass", "skipped": False}
    tr = {"phase": "trail", "row_id": "r9", "status": "pass", "skipped": False}
    phases = [sp, si] + ([dm] if dash else []) + [tr]
    ra = {"spec": 0, "spec-inspection": 0, "dashboard-match": 1 if dash else 0, "trail": 1, "link": 0}
    res = {"step 0": "pass", "spec": "skipped (same bytes)", "spec-inspection": "skipped (same bytes)",
           "dashboard-match": "pass" if dash else "not run (no formula)", "trail": "pass"}
    where = {"step 0": "derive %s, probe hit" % step0_tok, "dashboard-match": "row d1" if dash else "no formula",
             "trail": "row r9"}

    def rec_(wfc, post, answer, rows=None, extra=()):
        return {"scenario": scn, "args": a, "calls": [c0, c1, wfc] + ([post] if post else []) + list(extra),
                "rows_added": rows if rows is not None else dict(ZERO), "files_written": [], "commits": 0,
                "answer": answer}

    def W(returned, threw=None):
        return {"type": "workflow", "args": wf_args(a), "returned": returned, "threw": threw}

    if scn in ("pass", "dashboard_false"):
        post = sc_call("trail_gate.py", D, 0, derive_out("TRAIL_OK"))
        led = sc_call("ledger.py", pills_argv(a), 0, PILLS)
        ans = render(res, where, "TRAIL_OK", "none", None, (), (2, 0, 0), [],
                     "trail row r9 · python3 skills/pipeline/scripts/ledger.py --repo /work/acme --slug acme "
                     "pills --with-trail · no phase follows the trail")
        return rec_(W({"stopped_at": None, "phases": phases}), post, ans, ra, [led])
    if scn == "derive_differs":
        post = sc_call("trail_gate.py", D, 1, derive_out("ORPHAN", [{"token": "ORPHAN", "kind": "claim",
                                                                    "id": "C-ACME-03", "missing": "down", "neighbour": "test"}]))
        r2 = dict(res, trail="unknown")
        ans = render(r2, dict(where, trail="phases pass · derive ORPHAN"), "ORPHAN", "none", None,
                     ["ORPHAN claim C-ACME-03 down test"])
        return rec_(W({"stopped_at": None, "phases": phases}), post, ans, ra)
    if scn in ("red_pin_stale", "orphan", "hand_written"):
        tok = {"red_pin_stale": "PIN_STALE", "orphan": "ORPHAN", "hand_written": "LINK_HAND_WRITTEN"}[scn]
        det = {"PIN_STALE": {"token": "PIN_STALE", "edge": "claim-test", "pinned": "a1", "now": "b2"},
               "ORPHAN": {"token": "ORPHAN", "kind": "claim", "id": "C-ACME-03", "missing": "down", "neighbour": "test"},
               "LINK_HAND_WRITTEN": {"token": "LINK_HAND_WRITTEN", "row_id": "x7"}}[tok]
        tr2 = dict(tr, status="fail", error=tok)
        post = sc_call("trail_gate.py", D, 1, derive_out(tok, [det]))
        notes = {"PIN_STALE": ["the pin clears after the upstream box re-ran; the trail then runs again"],
                 "ORPHAN": [], "LINK_HAND_WRITTEN": ["the row stays red until explained in a new slug"]}[tok]
        r2 = dict(res, trail="fail")
        ans = render(r2, where, tok, "trail", tok, [dline(det)], notes=notes)
        return rec_(W({"stopped_at": "trail", "phases": [sp, si, dm if dash else sp, tr2][:0] + [sp, si] + ([dm] if dash else []) + [tr2]}),
                    post, ans, dict(ra))
    if scn == "stopped_dashboard":
        dm2 = dict(dm, status="fail", error="dashboard does not match")
        r2 = dict(res, **{"dashboard-match": "fail", "trail": "not run (stopped earlier)"})
        ans = render(r2, dict(where, trail="-"), "TRAIL_OK", "dashboard-match", "dashboard does not match")
        return rec_(W({"stopped_at": "dashboard-match", "phases": [sp, si, dm2]}), None, ans)
    if scn == "void_relay":
        r2 = {"step 0": "pass", "spec": "unknown", "spec-inspection": "unknown", "dashboard-match": "unknown",
              "trail": "unknown"}
        ans = render(r2, where, "TRAIL_OK", "trail", "no_driver_answer")
        return rec_(W(None), None, ans)
    if scn == "null_no_trail":
        r2 = dict(res, trail="unknown")
        ans = render(r2, where, "TRAIL_OK", "unknown", "no trail entry in the workflow answer")
        return rec_(W({"stopped_at": None, "phases": [sp, si, dm]}), None, ans)
    if scn == "formula_throw":
        r2 = dict(res, spec="not run (stopped earlier)", **{"spec-inspection": "not run (stopped earlier)",
                                                            "dashboard-match": "not run (stopped earlier)",
                                                            "trail": "not run (stopped earlier)"})
        ans = render(r2, where, "TRAIL_OK", "call", "formula probe failed: boom")
        return rec_(W(None, "formula probe failed: boom"), None, ans)
    raise KeyError(scn)


# ---------------------------------------------------------------- golden text
GOLDEN_SKILL = """---
name: trail
description: Run the trail phase for one slug through the pipeline workflow and report where it stopped.
---

# Trail

Args. Required: repo, slug, spec, design, claims_path, map_path, handoff_path. Optional pass-through: dashboard
(default true), max_age_hours. Placeholders: author_model (default sonnet), inspector_model (default opus),
scripts_dir (default skills/pipeline/scripts).
Withheld, never pass: truth, infra, codebase, qa, build_page, force_inspection.
A missing required arg stops before any script runs and names the arg.

## Step 0

Run `python3 skills/pipeline/scripts/trail_gate.py derive --repo R --slug S --spec P --design D --claims C --map M --handoff H`.
Probe: `python3 skills/pipeline/scripts/gate_phase.py --repo R --slug S --stage spec-inspection --input P --input D --resume-only`.

## Step 1

Call the workflow `skills/pipeline/scripts/pipeline.workflow.js` once, then run derive again and
`python3 skills/pipeline/scripts/ledger.py --repo R --slug S pills --with-trail`.

## Red trails

The skill reports a red trail and repairs nothing. A pin word clears after the upstream box re-ran and the trail
runs again (PIN_STALE and the others). LINK_HAND_WRITTEN stays red until explained in a new slug.
"""


def golden_text():
    return {"skill_text": GOLDEN_SKILL, "trail_dir": ["SKILL.md"],
            "script_hashes": {k: "h_" + k for k in PINNED_SCRIPTS}, "pinned": {k: "h_" + k for k in PINNED_SCRIPTS}}


def real_text(pinned):
    """The subject read from disk; raises FileNotFoundError while skills/trail/SKILL.md does not exist."""
    with open(os.path.join(SKILL_DIR, "SKILL.md"), encoding="utf-8") as f:
        t = f.read()
    hs = {}
    for k in PINNED_SCRIPTS:
        with open(os.path.join(SCRIPTS, k), "rb") as f:
            hs[k] = hashlib.sha256(f.read()).hexdigest()
    return {"skill_text": t, "trail_dir": sorted(os.listdir(SKILL_DIR)), "script_hashes": hs, "pinned": pinned}


def real_recording(scn):
    with open(os.path.join(RECORDINGS, scn + ".json"), encoding="utf-8") as f:
        return json.load(f)


# ---------------------------------------------------------------- mutants (name, base scenario, fn)
def _c(r):
    return copy.deepcopy(r)


def _rep(r, old, new):
    r = _c(r)
    assert old in r["answer"], old
    r["answer"] = r["answer"].replace(old, new)
    return r


def _addcall(r, call, at=None):
    r = _c(r)
    r["calls"].insert(len(r["calls"]) if at is None else at, call)
    return r


def _edit(fn):
    def go(r):
        r = _c(r)
        fn(r)
        return r
    return go


AGENT = {"type": "agent", "name": "fixer", "prompt": "repair the trail"}
SHELL = {"type": "shell", "cmd": "git push"}
SKILLC = {"type": "skill", "name": "stage"}


def _argv_swap(idx, fn):
    def go(r):
        r = _c(r)
        r["calls"][idx]["argv"] = fn(r["calls"][idx]["argv"])
        return r
    return go


def _wfarg(fn):
    def go(r):
        r = _c(r)
        fn(wf_call(r)["args"])
        return r
    return go


def _txt(old, new):
    def go(s):
        s = _c(s)
        assert old in s["skill_text"], old
        s["skill_text"] = s["skill_text"].replace(old, new)
        return s
    return go


def _txtadd(extra):
    def go(s):
        s = _c(s)
        s["skill_text"] += extra
        return s
    return go


MUTANTS = {
    "C-TSK-01": ("text", [
        ("no-front-matter", _txt("name: trail", "name: other")),
        ("extra-file", _edit(lambda s: s["trail_dir"].append("run.py"))),
        ("script-moved", _edit(lambda s: s["script_hashes"].__setitem__("trail_gate.py", "moved")))]),
    "C-TSK-02": ("text", [
        ("unflagged-probe", _txt(" --resume-only`", "`")),
        ("fifth-script", _txtadd("\nAlso run `python3 skills/pipeline/scripts/qa_check.py`.\n")),
        ("stage-list", _txtadd("\nStages: the claim, test, review and handoff stage rows.\n"))]),
    "C-TSK-03": ("text", [
        ("no-default", _txt("(default opus)", "")),
        ("withheld-offered", _txtadd("\nOptional: codebase path.\n")),
        ("missing-required", _txt("handoff_path", "path"))]),
    "C-TSK-17": ("text", [
        ("accept-flag", _txtadd("\nUse --accept to clear it.\n")),
        ("no-new-slug", _txt("until explained in a new slug", "until someone clears it")),
        ("no-rerun-line", _txt("re-ran", "changed"))]),
    "C-TSK-04": ("missing_arg", [
        ("derive-first", _edit(lambda r: r["calls"].append(sc_call("trail_gate.py", ["derive"], 1, "{}")))),
        ("arg-unnamed", lambda r: _rep(r, "missing arg: claims_path", "missing arg")),
        ("wrong-stop", lambda r: _rep(r, "stopped_at: call", "stopped_at: upstream"))]),
    "C-TSK-05": ("call_refusal", [
        ("workflow-after-refusal", _edit(lambda r: r["calls"].append(sc_call("gate_phase.py", ["--repo"], 0, HIT)))),
        ("error-dropped", lambda r: _rep(r, "error: usage: unrecognized argument: --bogus", "error: failed")),
        ("wrong-paths", _argv_swap(0, lambda v: [x if x != "docs/specs/acme-claims.md" else "docs/specs/other.md" for x in v]))]),
    "C-TSK-06": ("upstream", [
        ("probe-after-upstream", _edit(lambda r: r["calls"].append(sc_call("gate_phase.py", ["--repo"], 0, HIT)))),
        ("row-written", _edit(lambda r: r["rows_added"].__setitem__("trail", 1))),
        ("detail-dropped", lambda r: _rep(r, "detail: UPSTREAM_NOT_GREEN spec no_row", "detail: UPSTREAM_NOT_GREEN"))]),
    "C-TSK-07": ("unknown_token", [
        ("probe-after-garbage", _edit(lambda r: r["calls"].append(sc_call("gate_phase.py", ["--repo"], 0, HIT)))),
        ("wrong-stop", lambda r: _rep(r, "stopped_at: unknown", "stopped_at: call")),
        ("known-word-halts", _edit(lambda r: r["calls"][0].__setitem__("out", json.dumps(derive_out("PIN_STALE")))))]),
    "C-TSK-08": ("probe_miss", [
        ("workflow-after-miss", _edit(lambda r: r["calls"].append({"type": "workflow", "args": {}, "returned": None, "threw": None}))),
        ("no-words", lambda r: _rep(r, "does not cover these bytes", "is stale")),
        ("force-flag", _argv_swap(1, lambda v: v + ["--force"]))]),
    "C-TSK-09": ("pass", [
        ("two-workflows", _edit(lambda r: r["calls"].insert(3, copy.deepcopy(r["calls"][2])))),
        ("fifth-script", _edit(lambda r: r["calls"].insert(2, sc_call("qa_check.py", [], 0, "{}")))),
        ("workflow-first", _edit(lambda r: r["calls"].insert(2, r["calls"].pop(1))))]),
    "C-TSK-10": ("pass", [
        ("truth-passed", _wfarg(lambda w: w.__setitem__("truth", {"claims_path": "x"}))),
        ("model-wrong", _wfarg(lambda w: w.__setitem__("author_model", "opus"))),
        ("trail-key-lost", _wfarg(lambda w: w["trail"].pop("map_path")))]),
    "C-TSK-11": ("void_relay", [
        ("void-as-pass", lambda r: _rep(r, "stopped_at: trail", "stopped_at: none")),
        ("error-lost", lambda r: _rep(r, "error: no_driver_answer", "error: unclear")),
        ("null-stop-as-done", _edit(lambda r: r["calls"][2].__setitem__("returned", {"stopped_at": None, "phases": [
            {"phase": "trail", "row_id": "r9", "status": "pass", "skipped": False}]})))]),
    "C-TSK-12": ("pass", [
        ("file-written", _edit(lambda r: r["files_written"].append("state.json"))),
        ("link-row", _edit(lambda r: r["rows_added"].__setitem__("link", 1))),
        ("spec-row-rewritten", _edit(lambda r: r["rows_added"].__setitem__("spec", 1)))]),
    "C-TSK-13": ("pass", [
        ("order-swapped", lambda r: _rep(_rep(r, "| spec | skipped", "| XX | skipped"), "| spec-inspection |", "| spec |")),
        ("bad-word", lambda r: _rep(r, "| spec | skipped (same bytes) |", "| spec | skipped |")),
        ("header-changed", lambda r: _rep(r, "| step | result | where |", "| step | outcome | where |"))]),
    "C-TSK-14": ("pass", [
        ("no-post-derive", _edit(lambda r: r["calls"].pop(3))),
        ("derive-red-pass", _edit(lambda r: r["calls"][3].update(exit=1, out=json.dumps(derive_out("ORPHAN"))))),
        ("derive-other-paths", _argv_swap(3, lambda v: v[:-1] + ["docs/specs/other.json"]))]),
    "C-TSK-15": ("orphan", [
        ("token-wrong", lambda r: _rep(r, "token: ORPHAN", "token: TRAIL_OK")),
        ("detail-vague", lambda r: _rep(r, "detail: ORPHAN claim C-ACME-03 down test", "detail: ORPHAN found")),
        ("detail-dropped", lambda r: _rep(r, "detail: ORPHAN claim C-ACME-03 down test\n", ""))]),
    "C-TSK-16": ("orphan", [
        ("fixer-agent", lambda r: _addcall(r, AGENT)),
        ("retry-workflow", lambda r: _addcall(r, copy.deepcopy(wf_call(r)))),
        ("link-written", _edit(lambda r: r["rows_added"].__setitem__("link", 1)))]),
    "C-TSK-18": ("pass", [
        ("no-handoff", lambda r: _rep(r, "hand-off: ", "note: ")),
        ("push-started", lambda r: _addcall(r, SHELL)),
        ("stage-started", lambda r: _addcall(r, SKILLC))]),
}
CLAIMS_DOC = os.path.join(ROOT, "docs", "specs", "trail-skill-claims.md")


def pins_from_claims():
    """Header pins of the four scripts the skill may not change: {name: sha256}."""
    out = {}
    with open(CLAIMS_DOC, encoding="utf-8") as f:
        for ln in f:
            m = re.match(r"^> source: \S*/([A-Za-z_.]+) sha256:([0-9a-f]{64})$", ln.strip())
            if m and m.group(1) in PINNED_SCRIPTS:
                out[m.group(1)] = m.group(2)
    return out


def load_known_bad(cid):
    with open(os.path.join(KNOWN_BAD, cid + ".json"), encoding="utf-8") as f:
        return json.load(f)


def golden_for(cid_or_scn):
    return golden_text() if cid_or_scn == "text" else make(cid_or_scn)


def mutate(cid):
    """Yield (name, mutated subject) for one claim."""
    base, lst = MUTANTS[cid]
    g = golden_for(base)
    for name, fn in lst:
        yield name, fn(g)


# extra mutants that need a second base scenario
MUTANTS["C-TSK-16"][1].append(("derive-repair", lambda r: _addcall(r, sc_call("trail_gate.py", ["drive"], 0, "{}"))))
