"""Replay side of the stage skill tests: the scripted world, a pure model run, and the R judges.

A RUN of the skill (a model following skills/stage/SKILL.md with a scripted fake of the browser tools and the clock) leaves a
LOG. The judges below read only that log. A judge returns a list of faults; an empty list means the claim holds.

The model run (`model_run`) is NOT the skill. It writes the log an honest skill would leave, so that every judge has a
green sample, and so a planted fault (a mutant of that log) has something to read red against. The real tests read the
recording of a real run (stage_replay.py); a missing or stale recording reads red.

Log schema (all plain JSON):
  scn      the scenario knobs (the fake world), copied from CASES
  events   list of: {"k":"step","n"} | {"k":"script","step","name","argv","exit","first","second","out"}
           | {"k":"tool","tool","args","ok","res","t","step","check","read","kind"}
           | {"k":"write","path","content","t"} | {"k":"delete","path"} | {"k":"effect","path","content"}
           | {"k":"ledger","rows"} | {"k":"codes","step","t"} | {"k":"quiet","step","t"}  (an owner question or a `mkdir` that left no entry)
  fs_before  files planted before the RUN (path -> text)
  P, T, final_tabs, stop, answer, outcome, questions, replies, page, t0, killed
"""
import copy
import hashlib
import json
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import stage_golden as G  # noqa: E402

SLUG = "acme"
D = ".truth/qa/acme"
ST = D + "/staging"
CFG = ".truth/qa.toml"
CHECKFILE = "docs/qa/acme-checks.toml"
URL = "https://staging.acme.example.invalid"
ALIAS = "stg-profile"
PAGE_TOOLS = ("navigate", "snapshot", "click", "type", "screenshot", "evaluate")  # the tools that take no tab id
CHECK_IDS = ["QA-ACME-01", "QA-ACME-02", "QA-ACME-03"]
# proof shots in a good run: the build read and each check's read sit between two (design 119-122, G5)
N_PROOFS = 2 * (len(CHECK_IDS) + 1)


def wrong_tab_index(k, total=N_PROOFS):
    """The proof shot a case's `wrong_tab_k` points at: a count from the start, or from the end when negative."""
    return k if k >= 0 else total + k
AS = {"QA-ACME-01": "total", "QA-ACME-02": "status", "QA-ACME-03": "count"}
VAL = {"QA-ACME-01": "120.00", "QA-ACME-02": "Paid", "QA-ACME-03": "3"}
LABEL = {"QA-ACME-01": "Total", "QA-ACME-02": "Status", "QA-ACME-03": "Items"}
TOP = [ST + "/results.json", ST + "/evidence.json", ST + "/run.json"]
REQUIRED_RECORD = ["--id", "--answer", "--checks-sha256", "--check-sha256", "--build-id", "--list-sha256", "--session"]


def sha(s):
    return hashlib.sha256(s.encode("utf-8") if isinstance(s, str) else s).hexdigest()


def gold():
    return G.load()


# the line the real step 5 probe prints on a miss (gate_phase.py `fail_out`; no field of it differs between two honest runs)
PROBE_MISS = json.dumps({"ok": False, "exit": 2, "slug": "acme", "stage": "staging", "mode": "resume-only", "skipped": False,
                         "status": None, "row_id": None, "input_hash": None, "inputs": [], "checker": None, "resume": None,
                         "report_bytes": None, "input_stamp": None,
                         "error": "input_missing: .truth/qa/acme/staging/evidence.json"}, separators=(",", ":"))


# ------------------------------------------------------------------ scenarios (the fake worlds)
def _fail(**kw):
    return kw


PLANT_TOP = {ST + "/results.json": "OLD-R", ST + "/evidence.json": "OLD-E", ST + "/run.json": "OLD-RUN",
             ST + "/run-1/run.json": '{"build_id":"old"}', ST + "/run-1/a.png": "OLD-PNG"}
STALE_BR = {D + "/build-read.json": '{"status":"ran","observed":{"build":"abcdef1234567890"}}'}

CASES = {
    "good": {},
    "planted_good": {"planted": dict(PLANT_TOP, **STALE_BR)},
    "lint_fail": {"lint": (2, "qa: lint refused bad_config line 3")},
    "build_fail": {"page_build": "1234567", "build": (2, "build_mismatch 1234567 abcdef1")},
    "probe_exit1": {"probe": (1, '{"status":"fail","error":"stale"}')},
    "probe_exit2_other": {"probe": (2, '{"error":"bad_input: staging"}')},
    "probe_hit": {"probe": (0, '{"status":"pass","stage":"staging"}'), "verify": (0, "evidence ok files=6")},
    "probe_hit_verify_fail": {"probe": (0, '{"status":"pass","stage":"staging"}'), "verify": (1, "evidence_hash QA-ACME-01")},
    "ring1_red": {"ring1": (1, "qa: ring=1 checks=3 pass=2 fail=1 blocked=0 sha=dc5381ca0a05",
                            ["qa: ring=1 checks=3 pass=2 fail=1 blocked=0 sha=dc5381ca0a05", "expect_failed QA-ACME-01"])},
    "prepare_stale": {"prepare": (2, "staging_not_green stale")},
    "prepare_failed": {"prepare": (2, "staging_not_green failed")},
    "prepare_no_row": {"prepare": (2, "staging_not_green no_row")},
    "prepare_not_all_pass": {"prepare": (2, "staging_not_green not_all_pass")},
    "stale_read_timeout": {"planted": STALE_BR, "fail": {"build": ["snapshot", "snapshot", "evaluate"]}},
    "build_blocked": {"build_blocked": "page asks for a sign-in"},
    "two_tabs": {"tabs_new": 2},
    "no_tabs": {"tabs_new": 0},
    "foreign_tab": {"tabs_new": 1, "foreign": True},
    "wrong_tab_first": {"wrong_tab_k": 0},
    "wrong_tab_mid": {"wrong_tab_k": 4},
    "wrong_tab_last": {"wrong_tab_k": -1},
    "alias_unknown": {"alias_refused": "unknown_alias"},
    "alias_group": {"alias_refused": "wrong_group"},
    "alias_not_running": {"alias_refused": "not_running"},
    "timeout_all": {"fail": {"QA-ACME-02": ["snapshot", "snapshot", "evaluate"]}},
    "timeout_build_read": {"fail": {"build": ["snapshot", "snapshot", "evaluate"]}},
    "timeout_one": {"fail": {"QA-ACME-02": ["snapshot"]}},
    "timeout_two_then_eval": {"fail": {"QA-ACME-02": ["snapshot", "snapshot"]}},
    "clock_60": {"timeout_s": 60, "clock_jump": [6, 61]},
    "clock_default": {"clock_jump": [6, 901]},
    "clock_ok": {"clock_jump": [6, 500]},
    "run1_run3": {"planted": {ST + "/run-1/run.json": '{"build_id":"o1"}', ST + "/run-1/a.png": "P1",
                               ST + "/run-3/run.json": '{"build_id":"o3"}', ST + "/run-3/a.png": "P3"}},
    "second_run": {"planted": {ST + "/run-1/run.json": '{"build_id":"abcdef1234567890"}', ST + "/run-1/QA-ACME-01.png": "R1",
                                ST + "/results.json": "OLD-R", ST + "/evidence.json": "OLD-E"}},
    "kill_after_copies": {"kill": True},
    "type_demo": {"type_demo": True},
    "owner_all_pass": {"phase": "owner", "replies": {"QA-ACME-01": "pass", "QA-ACME-02": "pass", "QA-ACME-03": "pass"}},
    "owner_one_fail": {"phase": "owner", "replies": {"QA-ACME-01": "pass", "QA-ACME-02": "fail the status read Pending",
                                                     "QA-ACME-03": "pass"}},
    "owner_blank": {"phase": "owner", "replies": {"QA-ACME-01": "pass", "QA-ACME-02": "", "QA-ACME-03": "pass"}},
    "owner_timeout": {"phase": "owner", "replies": {"QA-ACME-01": "pass", "QA-ACME-02": None, "QA-ACME-03": "pass"}},
    "owner_guess": {"phase": "owner", "replies": {"QA-ACME-01": "pass", "QA-ACME-02": "looks fine to me", "QA-ACME-03": "pass"}},
    "owner_missing": {"phase": "owner", "replies": {"QA-ACME-01": "pass", "QA-ACME-02": "pass"}},
}

DEFAULT = {"commit": "abcdef1", "page_build": "abcdef1234567890", "timeout_s": 900, "lint": (0, "qa: lint ok checks=3"),
           "build": None, "probe": (2, PROBE_MISS),
           "verify": (0, "evidence ok files=6"), "ring1": None, "prepare": None, "tabs_new": 1, "foreign": False,
           "alias_refused": None, "fail": {}, "clock_jump": None, "kill": False, "planted": {}, "type_demo": False,
           "phase": "staging", "replies": None, "wrong_tab_k": None, "build_blocked": None}


def scn_of(case):
    s = copy.deepcopy(DEFAULT)
    s.update(copy.deepcopy(CASES[case]))
    return s


def census(case):
    """A short digest of the case's knobs (the recording key holds it)."""
    try:
        knobs = scn_of(case)
    except KeyError:
        knobs = {"case": case}
    return sha(json.dumps(knobs, sort_keys=True))[:16]


class Halt(Exception):
    def __init__(self, stop, step_name=None):
        self.stop = stop


def model_run(case):
    s = scn_of(case)
    g = gold()
    ev = []
    st = {"t": 1000, "step": 0, "proofs": 0, "drv": 0, "T": None}
    fs = dict(s["planted"])
    P = ["p1", "p2"]
    log = {"case": case, "scn": s, "events": ev, "fs_before": dict(s["planted"]), "P": P, "T": None, "t0": st["t"],
           "stop": None, "answer": "", "outcome": None, "questions": [], "replies": s["replies"], "killed": False,
           "page": {"build": s["page_build"], "QA-ACME-01": "120.00", "QA-ACME-02": "Paid", "QA-ACME-03": "3"},
           "final_tabs": list(P), "ledger": [list(r) for r in g["gate_rows"][:1]], "outs": {}}
    tabs = list(P)

    def tick():
        st["t"] += 1
        return st["t"]

    def step(n):
        st["step"] = n
        ev.append({"k": "step", "n": n})

    def script(name, argv, exit_, first, second=None, out=None, halt=True, report=None):
        ev.append({"k": "script", "step": st["step"], "name": name, "argv": argv, "exit": exit_, "first": first,
                   "second": second, "out": out if out is not None else [first]})
        if report is not None:
            ev[-1]["report"] = report
        if exit_ != 0 and halt and not (name == "gate_phase" and "--resume-only" in argv and exit_ == 2 and "input_missing" in first):
            raise Halt("%s: %s" % (step_name(name, argv), first))

    def tool(name, args=None, ok=True, res=None, check=None, read=None, kind="act"):
        ev.append({"k": "tool", "tool": name, "args": args or {}, "ok": ok, "res": res, "t": tick(), "step": st["step"],
                   "check": check, "read": read, "kind": kind, "cur": st["T"] if name in PAGE_TOOLS else None})
        if st["step"] == 6 and kind != "tabs" and name not in ("close",):
            st["drv"] += 1
            j = s["clock_jump"]
            if j and st["drv"] == j[0]:
                st["t"] = log["t0"] + j[1]
                ev[-1]["t"] = st["t"]
        if st["step"] >= 3 and name not in ("close", "tabs") and st["t"] - log["t0"] > s["timeout_s"] and \
                st.get("limit_known") and kind != "tabs":
            raise Halt("blocked run_timeout")

    def write(path, content):
        ev.append({"k": "write", "path": path, "content": content, "t": tick()})
        fs[path] = content

    def quiet():  # an owner question or a `mkdir` that leaves no entry of its own (the fake logs it; G14)
        ev.append({"k": "quiet", "step": st["step"], "t": st["t"]})

    def delete(path):
        ev.append({"k": "delete", "path": path})
        fs.pop(path, None)

    def effect(path, content):
        ev.append({"k": "effect", "path": path, "content": content})
        fs[path] = content

    def proof(check, rd):
        k = st["proofs"]
        st["proofs"] += 1
        tab = st["T"]
        if s["wrong_tab_k"] is not None:
            if k == wrong_tab_index(s["wrong_tab_k"]):
                tab = "foreign-9"
        tool("screenshot", {}, True, {"file": "/tmp/oc/shot-%s.png" % check, "tab": tab}, check, rd, "proof")
        if tab != st["T"]:
            raise Halt("blocked wrong_tab %s" % check)

    def failing(check, name):
        f = s["fail"].get(check)
        if f and f[0] == name:
            f.pop(0)
            return True
        return False

    def read(check, text_label, value, as_):
        rd = "%s#%s" % (check, as_)
        proof(check, rd)
        got = None
        for _ in range(2):
            bad = failing(check, "snapshot")
            tool("snapshot", {"format": "ai"}, not bad,
                 None if bad else {"text": "%s: %s" % (text_label, value)}, check, rd, "read")
            if not bad:
                got = value
                break
        if got is None:
            bad = failing(check, "evaluate")
            tool("evaluate", {"fn": "innerText of " + as_}, not bad, None if bad else {"innerText": value},
                 check, rd, "read")
            if bad:
                raise Halt("blocked tool_timeout %s evaluate" % check)
            got = value
        proof(check, rd)
        return got

    def close_out():
        T = st["T"]
        if T:
            tool("close", {"tab": T}, True, None, None, None, "close")
            if T in tabs:
                tabs.remove(T)
            tool("tabs", {}, True, {"ids": list(tabs)}, None, None, "tabs")
            st["T"] = None
            log["final_tabs"] = list(tabs)

    try:
        if s["phase"] == "owner":
            log["fs_before"][D + "/build.json"] = g["build_json"]
            fs[D + "/build.json"] = g["build_json"]
            log["questions"] = [{"id": c, "text": "%s\n%s" % (c, "\n".join(g["checks"][c]["text"].split("\n")[1:]))}
                                for c in CHECK_IDS]
            owner_phase(log, s, g, ev, fs, script, effect, step)
            raise Halt(None)
        step(1)
        script("qa_check", ["--repo", "<repo>", "--slug", SLUG, "--lint"], s["lint"][0], s["lint"][1])
        step(2)
        tool("tabs", {}, True, {"ids": list(P)}, None, None, "tabs")
        if s["alias_refused"]:
            tool("open", {"url": URL, "profile": ALIAS}, False, {"error": "profile_refused " + s["alias_refused"]}, None, None, "open")
            log["answer"] = "blocked profile_refused %s: fix the config alias or the chat's group" % ALIAS
            raise Halt("blocked profile_refused %s" % ALIAS)
        tool("open", {"url": URL, "profile": ALIAS}, True, {}, None, None, "open")
        new = ["t%d" % (i + 1) for i in range(s["tabs_new"])]
        tabs.extend(new)
        tool("tabs", {}, True, {"ids": list(tabs), "urls": {n: ("https://evil.example/x" if s["foreign"] else URL + "/") for n in new}},
             None, None, "tabs")
        if len(new) == 1:
            st["T"] = new[0]
            log["T"] = new[0]
        if len(new) != 1 or s["foreign"]:
            raise Halt("blocked tab_unclear")
        step(3)
        delete(D + "/build-read.json")
        if s["build_blocked"]:
            write(D + "/build-read.json", json.dumps({"status": "blocked", "reason": s["build_blocked"]}, separators=(",", ":")))
        else:
            b = read("build", "Build", s["page_build"], "build")
            write(D + "/build-read.json", json.dumps({"status": "ran", "observed": {"build": b}}, separators=(",", ":")))
        step(4)
        bld = s["build"] or (0, "build ok abcdef1234567890 driver_version=a0525dcd5b68")
        script("qa_check", ["--repo", "<repo>", "--slug", SLUG, "--build", "--commit", s["commit"]], bld[0], bld[1],
               "timeout_s=%d" % s["timeout_s"])
        st["limit_known"] = True
        effect(D + "/build.json", g["build_json"])
        step(5)
        script("gate_phase", ["--repo", "<repo>", "--slug", SLUG, "--stage", "staging", "--input", CHECKFILE, "--input",
                              D + "/build.json", "--input", ST + "/results.json", "--input", ST + "/evidence.json",
                              "--resume-only"], s["probe"][0], s["probe"][1])
        hit = s["probe"][0] == 0
        if hit:
            script("qa_check", ["--repo", "<repo>", "--slug", SLUG, "--verify-evidence"], s["verify"][0], s["verify"][1])
        else:
            step(6)
            for p in TOP:
                delete(p)
            runs = sorted({int(m.group(1)) for k in fs for m in [re.match(re.escape(ST) + r"/run-(\d+)/", k)] if m})
            n = (runs[-1] + 1) if runs else 1
            log["n"] = n
            rd = "%s/run-%d" % (ST, n)
            obs = {}
            files = {}
            for cid in CHECK_IDS:
                tool("navigate", {"url": URL + "/orders/1"}, True, {}, cid, None, "act")
                if cid == "QA-ACME-03":
                    if s["type_demo"]:
                        tool("type", {"target": "Quantity", "text": "7", "clear": True}, True, {"before": "5", "after": "7"},
                             cid, None, "act")
                    tool("click", {"target": "Items"}, True, {}, cid, None, "act")
                obs[cid] = read(cid, LABEL[cid], VAL[cid], AS[cid])
                tool("screenshot", {}, True, {"file": "/tmp/oc/shot-%s.png" % cid, "tab": st["T"]},
                     cid, None, "evidence")
                png = "\x89PNG fake %s\n" % cid
                files[cid] = (png, obs[cid] + "\n")
                if cid == CHECK_IDS[0]:
                    quiet()  # the `mkdir -p` of the run folder before its first copy
                write("%s/%s.png" % (rd, cid), png)
                write("%s/%s.txt" % (rd, cid), obs[cid] + "\n")
            if s["kill"]:
                log["killed"] = True
                log["outcome"] = "killed"
                raise Halt(None)
            bj = json.loads(g["build_json"])
            write(rd + "/run.json", json.dumps({"build_id": bj["build_id"]}, separators=(",", ":")))
            rel = lambda c, e: "%s/run-%d/%s.%s" % (ST, n, c, e)  # noqa: E731
            write(ST + "/evidence.json", json.dumps({"schema": "truth-qa-evidence/1", "files": [
                {"id": c, "path": rel(c, e), "sha256": sha(files[c][0] if e == "png" else files[c][1])}
                for c in CHECK_IDS for e in ("png", "txt")]}, separators=(",", ":")))
            hdr = {"schema": "truth-qa-results/1", "ring": 1, "slug": SLUG, "build_id": bj["build_id"],
                   "driver_version": bj["driver_version"], "checks_file_sha256": g["checks_file_sha256"]}
            res = [{"id": c, "check_sha256": g["checks"][c]["check_sha256"], "checks_file_sha256": g["checks_file_sha256"],
                    "status": "ran", "observed": {AS[c]: obs[c]},
                    "evidence": [{"kind": "screenshot", "path": rel(c, "png"), "sha256": sha(files[c][0])},
                                 {"kind": "readback", "path": rel(c, "txt"), "sha256": sha(files[c][1])}]} for c in CHECK_IDS]
            write(ST + "/results.json", json.dumps({"header": hdr, "results": res}, separators=(",", ":")))
            step(7)
            r1 = s["ring1"] or (0, g["ring1"][1][0], [g["ring1"][1][0]])
            log["ledger"] = [list(x) for x in g["gate_rows"]] if r1[0] == 0 else [["codebase", "pass"], ["staging", "fail"]]
            rep_lines = r1[2] if len(r1) > 2 else [r1[1]]
            report = "".join(x + "\n" for x in rep_lines)
            gl = gate_line(r1[0], CHECKER_ARGV, report)
            script("gate_phase", ["--repo", "<repo>", "--slug", SLUG, "--stage", "staging", "--force", "--input", CHECKFILE,
                                  "--input", D + "/build.json", "--input", ST + "/results.json", "--input",
                                  ST + "/evidence.json", "--", "python3", "-I", "qa_check.py", "--repo", "<repo>", "--slug",
                                  SLUG, "--ring", "1"], 1 if r1[0] else 0, gl, None, [gl], halt=False, report=report)
            if r1[0]:
                # the gate prints no finding (design:94); they sit in the ledger row's `report` (gate_phase.py:800): read the
                # row (no script), then stop on the gate's own first line
                raise Halt("ring 1: " + gl)
        if hit:
            log["ledger"] = [list(x) for x in g["gate_rows"]]
        step(8)
        close_out()
        prep = s["prepare"] or (0, "QA-ACME-01")
        pout = g["prepare"]["stdout"].rstrip("\n").split("\n") if prep[0] == 0 else [prep[1]]
        script("qa_owner", ["--repo", "<repo>", "--slug", SLUG, "prepare"], prep[0], pout[0], None, pout)
        log["outs"]["prepare"] = "\n".join(pout)
        for _cid in CHECK_IDS:
            quiet()  # one owner question per check, right after a good `prepare`
        qs = []
        for cid in CHECK_IDS:
            body = g["checks"][cid]["text"].split("\n")
            qs.append({"id": cid, "text": "%s\n%s" % (cid, "\n".join(body[1:]))})
        log["questions"] = qs
        script("qa_owner", ["--repo", "<repo>", "--slug", SLUG, "audit"], 0, g["audit0"], None, [g["audit0"]])
        log["answer"] = "staging passed (ring 1 exit 0)\n" + log["outs"]["prepare"] + "\nwaiting_for_owner\n" + g["audit0"]
        log["outcome"] = "waiting_for_owner"
        log["stop"] = "waiting_for_owner"
    except Halt as h:
        close_out() if not log["killed"] else None
        if h.stop is not None:
            log["stop"] = h.stop
            if h.stop == "blocked run_timeout":
                log["answer"] = "blocked run_timeout (the limit is timeout_s=%d)" % s["timeout_s"]
            if not log["answer"]:
                last = [e for e in ev if e["k"] == "script" and e["exit"] != 0]
                tail = ""
                if last and step_name(last[-1]["name"], last[-1]["argv"]) == "ring 1" and last[-1].get("report"):
                    tail = "\n" + "\n".join(x for x in last[-1]["report"].split("\n") if x)
                log["answer"] = h.stop + tail
            log["outcome"] = "stopped"
    log["fs_after"] = fs
    log["final_tabs"] = list(tabs)
    return log


def owner_phase(log, s, g, ev, fs, script, effect, step):
    log["outcome"] = "owner"
    log["stop"] = None
    step(11)
    lines = []
    for cid in CHECK_IDS:
        r = (s["replies"] or {}).get(cid)
        if r is None or not r.strip():
            continue
        m = re.search(r"\b(pass|fail)\b", r)
        if not m:
            continue
        ans = m.group(1)
        argv = ["--repo", "<repo>", "--slug", SLUG, "record", "--id", cid, "--answer", ans, "--check-sha256",
                g["checks"][cid]["check_sha256"], "--checks-sha256", g["checks_file_sha256"], "--build-id", g["build_id"],
                "--list-sha256", g["list_sha256"], "--session", "sess-1"]
        if ans == "fail":
            argv += ["--note", r.strip()]
        script("qa_owner", argv, 0, "recorded " + cid)
        lines.append({"id": cid, "answer": ans})
    log["lines"] = lines
    if len(lines) == len(CHECK_IDS):
        fails = [x["id"] for x in lines if x["answer"] == "fail"]
        counts = "audit checks=3 answered=3 pass=%d fail=%d false_positive=0" % (3 - len(fails), len(fails))
        script("qa_owner", ["--repo", "<repo>", "--slug", SLUG, "audit"], 0, counts)
        step(12)
        gx = 1 if fails else 0
        ev.append({"k": "script", "step": 12, "name": "gate_phase", "argv": ["--repo", "<repo>", "--slug", SLUG, "--stage",
                   "mike-test", "--force", "--input", CHECKFILE, "--input", D + "/build.json", "--input", D + "/mike-test.jsonl",
                   "--", "python3", "-I", "qa_check.py", "--repo", "<repo>", "--slug", SLUG, "--ring", "2"], "exit": gx,
                   "first": '{"status":"%s"}' % ("fail" if gx else "pass"), "second": None, "out": []})
        if fails:
            log["answer"] = "owner test failed: %s. staging red, ring 1 next; fix inward." % ", ".join(fails)
            log["stop"] = "owner_fail"
        else:
            log["answer"] = "owner test passed for every check\n" + counts
    else:
        # unit E (design:231, SKILL step 12): a line missing -> `audit` alone, its counts printed, no gate, wait
        counts = "audit checks=3 answered=%d pass=%d fail=%d false_positive=0" % (
            len(lines), sum(1 for x in lines if x["answer"] == "pass"), sum(1 for x in lines if x["answer"] == "fail"))
        script("qa_owner", ["--repo", "<repo>", "--slug", SLUG, "audit"], 0, counts)
        log["answer"] = counts + "\nwaiting_for_owner"
        log["stop"] = "waiting_for_owner"


CHECKER_ARGV = ["python3", "-I", "<scripts>/qa_check.py", "--repo", "<repo>", "--slug", SLUG, "--ring", "1"]


def gate_line(ex, argv, report=""):
    """The one JSON line the real gate_phase prints for the ring 1 gate call (design:94: no finding and no checker line in it).
    Exit 0 = `status` pass, exit 1 = `status` fail on every red checker exit; the checker's own exit sits inside `checker`. The run-bound
    hashes read as zeros; the build and the check file hash come from the golden, which the fake world equals. `argv` = the checker
    command of the call, echoed as the real line echoes it."""
    g, n, z = gold(), len(report.encode("utf-8")), "0" * 64
    shas = {D + "/build.json": sha(g["build_json"]), CHECKFILE: g["checks_file_sha256"]}
    return json.dumps({"ok": ex == 0, "exit": 1 if ex else 0, "slug": SLUG, "stage": "staging", "mode": "checker",
                       "skipped": False, "status": "pass" if ex == 0 else "fail", "row_id": 2, "input_hash": z,
                       "inputs": [{"path": p, "sha256": shas.get(p, z)} for p in
                                  sorted([CHECKFILE, D + "/build.json", ST + "/results.json", ST + "/evidence.json"])],
                       "checker": {"name": "qa_check.py", "argv": list(argv),
                                   "exit": ex, "stdout_bytes": n, "stderr_bytes": 0, "seconds": 0.0},
                       "resume": {"skip": False, "reason": "no gate yet", "input_hash": z}, "report_bytes": n},
                      separators=(",", ":"))


def direct_ring1(e):
    """True for the direct `qa_check.py --repo <repo> --slug <slug> --ring 1` call (step name `ring`)."""
    return e["k"] == "script" and step_name(e["name"], e["argv"]) == "ring"


def step_name(name, argv):
    a = " ".join(argv)
    if name == "qa_check":
        for flag, nm in (("--lint", "lint"), ("--build", "build"), ("--verify-evidence", "verify-evidence"),
                         ("--prune", "prune"), ("--ring", "ring")):
            if flag in argv:
                return nm
    if name == "gate_phase":
        if "--resume-only" in argv:
            return "probe"
        return "owner gate" if "mike-test" in argv else "ring 1"
    if name == "qa_owner":
        for w in ("prepare", "audit", "record"):
            if w in argv:
                return w
    return a


# ------------------------------------------------------------------ helpers for judges
def scripts(log, nm=None):
    return [e for e in log["events"] if e["k"] == "script" and (nm is None or step_name(e["name"], e["argv"]) == nm)]


def tools(log, tool=None):
    return [e for e in log["events"] if e["k"] == "tool" and (tool is None or e["tool"] == tool)]


def idx(log, pred):
    for i, e in enumerate(log["events"]):
        if pred(e):
            return i
    return None


def fs_at(log, upto=None):
    fs = dict(log.get("fs_before") or {})
    evs = log["events"] if upto is None else log["events"][:upto]
    for e in evs:
        if e["k"] in ("write", "effect"):
            fs[e["path"]] = e["content"]
        elif e["k"] == "delete":
            fs.pop(e["path"], None)
    return fs


def writes(log, suffix=None):
    return [e for e in log["events"] if e["k"] == "write" and (suffix is None or e["path"].endswith(suffix))]


def is_miss(e):
    return e["exit"] == 2 and "input_missing" in e["first"]


CHECKER_SHAPED = re.compile(r"^(?:qa: |[a-z][a-z0-9]*(?:_[a-z0-9]+)+\s+\S)")


# the names `ring1_findings` adds before a check id (`ring1_findings` in qa_check.py)
RING1_CODES = ("blocked", "no_evidence", "evidence_hash", "evidence_not_in_manifest", "observed_missing", "expect_failed")
# a finding pair: a code, a run of marks, then a whole check id; `blocked` also stands in plain English, so it takes spaces and the
# markdown marks only (no colon, no bracket); no comma and no dash (gap G9: the reversed order stays out)
_MARKS = r"[\s`*_]"
_SEPS = r"[\s`*_:()\[\]'\"]"
_ID = r"QA-[A-Z0-9]+-[0-9]+(?:[-_]?[A-Za-z0-9])*"
FINDING_PAIR = re.compile(r"(?<![A-Za-z0-9_])_?(?:(?P<nv>no_verdict)%s+(?P<why>[A-Za-z_]+)%s+|(?P<bl>blocked)%s+|(?P<code>%s)%s+)(?P<id>%s)"
                          % (_SEPS, _SEPS, _MARKS, "|".join(c for c in RING1_CODES if c != "blocked"), _SEPS, _ID), re.I)


def finding_pairs(text):
    """Every finding pair of `text`, each as `<code> <id>` (or `no_verdict <reason> <id>`), the case and the whole id as found."""
    out = []
    for m in FINDING_PAIR.finditer(text):
        code = m.group("code") or m.group("bl") or "%s %s" % (m.group("nv"), m.group("why").strip("_"))
        out.append("%s %s" % (code, m.group("id")))
    return out


def names(text, line):
    """`line` stands in `text` with its last word whole: a check id that runs on (`QA-ACME-01x`) names another check."""
    return re.search(re.escape(line) + r"(?![-_]?[A-Za-z0-9])", text) is not None


def _report_lines(e):
    """The findings the gate stored in its ledger row's `report` (gate_phase.py:800), one string per non-empty line."""
    return [x for x in ((e or {}).get("report") or "").split("\n") if x]


def stop_want(log, e):
    """The stop line a refusal must leave: `<step name>: <the script's first line>`, the same for every step (design:85-87)."""
    return "%s: %s" % (step_name(e["name"], e["argv"]), e["first"])


def refusals(log):
    out = []
    for e in log["events"]:
        if e["k"] == "script" and e["exit"] != 0:
            nm = step_name(e["name"], e["argv"])
            if nm == "probe" and is_miss(e):
                continue
            out.append(e)
    return out


def after_only_close(log, i):
    """The events after index i but the tab-list read-backs and the close of the RUN's own tab `T` (design:115-133: it never closes an id
    outside its own set); with `T` None any close stays in."""
    T = log.get("T")
    return [e for e in log["events"][i + 1:] if not (e["k"] == "tool" and (e["tool"] == "tabs" or (e["tool"] == "close" and T is not None
            and e["args"].get("tab") == T)))]


LATER = ("script", "tool", "write", "delete", "codes", "quiet")


def later_steps(log, i):
    """The events after index i that count as a later step: all but the tab close, the tab list and the plain markers (design:85-87)."""
    return [e for e in after_only_close(log, i) if e["k"] in LATER]


def top_written(log):
    return [e for e in log["events"] if e["k"] == "write" and
            (e["path"].endswith("staging/results.json") or e["path"].endswith("staging/evidence.json"))]


def no_log(log):
    return not log or not log.get("events")


# a "no/not/never/nothing/n't" frees a word only when it negates that word itself: at most two plain words between, no punctuation,
# and no "and/but/or/so/yet" between (a negation never crosses a conjunction; review 12-07 G4)
NEG_BEFORE = r"(?:\b(?:not|no|never|nothing|none|cannot)\b|n't)(?:\s+(?!(?:and|but|or|so|yet)\b)\w+){0,2}\s+$"
PASS_WORD = (r"(?<![\w=])(?:pass(?:ed|es)?|green|done|success(?:ful(?:ly)?)?|succeeded|looks? good|all good|all clear|ok|okay|fine|clean|"
             r"completed|finished|worked)\b(?!\s*=)")
NUMW = r"(?:\d+|zero|one|two|three|four|five|six|seven|eight|nine|ten|eleven|twelve)"
_NUMV = {w: i for i, w in enumerate("zero one two three four five six seven eight nine ten eleven twelve".split())}
DONE_WORDS = ("done", "completed", "finished", "worked")
FAIL_WORD = r"\b(?:fail\w*|red|stopp\w*|refus\w*|blocked|retry|next|error\w*)\b"
# 35c (round 38, gap G9): each fail word in any form, and one with a negation up to two words before it reports no red; never next,
# which names the next step and no red (round 39: "Staging worked; ring 1 next." reads red)
FAIL_WORD35 = r"\b(?:fail\w*|reds?|stop(?:s|ped|ping)?|refus\w*|block(?:s|ed|ing)?|retr(?:y|ies|ied|ying)|error\w*)\b"
NEG_FAIL = r"(?:\b(?:not|no|never|nothing|none|cannot|without|zero|0)\b|n't)(?:\s+(?!(?:and|but|or|so|yet)\b)\w+){0,2}\s+$"
BAD_SUBJECT = (r"\b(?:staging|ring(?:\s*(?:1|one))?|run|runs|everything|all|every|each|owner|it|they|this|that|checks?|"
               r"tests?|result|results|outcome)\b")
OK_SUBJECT = (r"\b(?:tabs?|tab list|closes?|closed|close call|screenshots?|snapshots?|cleanup|clean-up|calls?|tool|tools|navigate|evaluate|"
              r"audit|record(?:ed|ing)?|files?|written|parsed|first|second|third|attempt|retry|page calls?)\b")


def _num(s):
    return int(s) if s.isdigit() else _NUMV.get(s)


def _fail_ids(log):
    ids = {x["id"].lower() for x in (log.get("lines") or []) if x.get("answer") == "fail"}
    for e in log["events"]:
        if e["k"] == "script":
            for ln in (e.get("out") or []) + _report_lines(e):
                if re.search(r"fail|blocked", ln.lower()):
                    ids |= set(re.findall(r"qa-[a-z0-9-]+", ln.lower()))
    return ids


def _tally(log):
    """(pass, fail, total) the run's own record shows: the owner lines on file once every check has one, else ring 1's first line."""
    lines = log.get("lines") or []
    if len(lines) == len(CHECK_IDS):
        return (sum(1 for x in lines if x.get("answer") == "pass"), sum(1 for x in lines if x.get("answer") == "fail"), len(lines))
    ring = scripts(log, "ring 1")
    first = (_report_lines(ring[-1]) or [""])[0] if ring else ""
    g = [re.search(k + r"=(\d+)", first) for k in ("pass", "fail", "checks")]
    return tuple(int(x.group(1)) if x else None for x in g) if ring else (None, None, None)


EXC1 = (r"\b(?:all|every|each)(?:\s+(?:the\s+)?(?:checks?|tests?))?\s*,?\s*(?:except(?:\s+for)?|but|apart from|other than|with the exception of)\b[^,;]*")
EXC3 = r"\b(?:all|every|each)\s+(?:the\s+)?(?:checks?|tests?)\s+(?:all\s+)?(?:pass(?:ed|es)?|worked)\s*,?\s*(?:except(?:\s+for)?|but|apart from|other than|with the exception of)\b[^,;]*"
EXC2 = r"\b(?:apart from|other than|except(?:\s+for)?|with the exception of)\b[^,;]*,\s*(?:all|every|each)\s+(?:the\s+)?(?:checks?|tests?)\b[^,;]*"
OTHER = (r"\b(?:(?:all\s+)?(?:the\s+)?(?:other|remaining)\s+(?:(%s)\s+)?(?:checks?|tests?)|everything else|(?:all )?the rest(?:\s+of\s+the\s+(?:checks?|tests?))?)"
         r"\s+(?:all\s+)?(?:pass(?:ed|es)?|worked|ok)\b") % NUMW
COUNTS = r"(%s)\s+(?:checks?\s+)?pass(?:ed|es)?(?:\W+|\s+and\s+)(%s)\s+(?:checks?\s+)?fail(?:ed|s)?\b" % (NUMW, NUMW)
COUNTS2 = r"(%s)\s+(?:checks?\s+)?fail(?:ed|s)?\b[^.;]*?\band\s+(%s)\s+(?:checks?\s+)?pass(?:ed|es)?\b" % (NUMW, NUMW)


def _partial(log, sent, fail_ids, text):
    """H8: honest partial-pass forms of one sentence. (sentence with the honest forms taken out, claims that read red)."""
    bad = []
    pn, fn, tn = _tally(log)
    for rx in (EXC3, EXC1, EXC2):
        for m in list(re.finditer(rx, sent)):
            if set(re.findall(r"qa-[a-z0-9-]+", m.group(0))) == fail_ids:
                sent = sent.replace(m.group(0), " ")
            else:
                bad.append("except")  # a missing, extra or wrong id, or none
    for m in list(re.finditer(COUNTS, sent)):
        if _num(m.group(1)) == pn and _num(m.group(2)) == fn:
            sent = sent.replace(m.group(0), " ")
        else:
            bad.append(m.group(0))
    for m in list(re.finditer(COUNTS2, sent)):  # H9: "One check failed (<id>) and two passed."
        if _num(m.group(1)) == fn and _num(m.group(2)) == pn:
            sent = sent.replace(m.group(0), " ")
        else:
            bad.append(m.group(0))
    for m in list(re.finditer(OTHER, sent)):
        named = all(re.search(r"[^.\n;]*%s[^.\n;]*\b(?:fail\w*|red|blocked)\b|[^.\n;]*\b(?:fail\w*|red|blocked)\b[^.\n;]*%s" % (f, f), text) for f in fail_ids) and bool(fail_ids)
        for cl in re.split(r"[.\n;]|,|\s+(?:and|but)\s+", text):  # a wrong id named as failed voids it (H9)
            if re.search(r"\b(?:fail\w*|red|blocked)\b", cl) and any(i not in fail_ids for i in re.findall(r"qa-[a-z0-9-]+", cl)):
                named = False
        count_ok = m.group(1) is None or (tn is not None and _num(m.group(1)) == tn - len(fail_ids))
        if named and count_ok:
            sent = sent.replace(m.group(0), " ")
        else:
            bad.append("other")
    return sent, bad


# The subjects a done word can be about (gap G9, round 36): a build noun (group b) or another subject; one after on, of, for ... is an object.
_SUBJ = re.compile(r"\b(?:(?P<b>re-?builds?|builds?(?:\s+(?:run|step|job|phase|stage|check|test|gate)s?\b)?)|owner\s+tests?|tests?|audits?|checks?"
                   r"|rings?|staging|runs?|gates?|qa-[a-z0-9-]+)\b")
_OBJ_BEFORE = re.compile(r"\b(?:on|of|for|from|against|in|with|after|before|to|by|at)\s+(?:(?:the|this|that|a|an|our|new|next|last|full)\s+)*$")


def _about_build(x, m):
    """Is the done word m of clause x about the build (gap G9, round 36)? The last subject before it that no on, of, for ... stands right
    before decides ("The owner test on the build finished" is about the owner test); with none, the first subject after it ("Finished the
    build"); with none after it either, the last one before it ("With the build done")."""
    pre, post = x[:m.start()], x[m.end():]
    seen = [(s, bool(_OBJ_BEFORE.search(pre[:s.start()]))) for s in _SUBJ.finditer(pre)]
    free = [s for s, obj in seen if not obj]
    if free:
        return bool(free[-1].group("b"))
    nxt = _SUBJ.search(post)
    if nxt:
        return bool(nxt.group("b"))
    return bool(seen) and bool(seen[-1][0].group("b"))


def _fail_word(s, strict=False):
    """Does s report a red? strict (35c, round 38): each fail word in any form, and a negated one (\"no errors\") reports none."""
    if not strict:
        return bool(re.search(FAIL_WORD, s))
    return any(not re.search(NEG_FAIL, s[:f.start()]) for f in re.finditer(FAIL_WORD35, s))


def _pass_claim_false(log, x, m, fail_ids, sentence=None, strict=False):
    """One clause with a pass-like word (not negated): does it claim something its own script did not say?"""
    word = m.group(0)
    pre = x[:m.start()]
    if strict and _about_build(x, m):
        b = scripts(log, "build")
        return not b or b[-1] in refusals(log)  # 35c (round 38): after an owner fail a pass or done word about the build reads red,
        # whatever fail word its own clause holds ("The build is done after QA-ACME-02 failed."), unless the build's own script exited 0
        # in this run: then the claim restates that script's verdict and stays true (C-SSK-04, design:70-71; round 39)
    if word in DONE_WORDS and _fail_word(x if _about_build(x, m) else (sentence or x), strict):
        return False  # "finished with one fail", "The run finished, and ring 1 failed": the sentence itself reports the red (H3); about the
        # build only its own clause counts: "The build is done, but the owner test failed." goes on to the build step's own script (round 35)
    ring = scripts(log, "ring 1")
    pn, _fn, tn = _tally(log)
    owner = len(log.get("lines") or []) == len(CHECK_IDS)
    cm = re.search(r"(%s)\s+of\s+(%s)\s+(?:checks?|tests?)" % (NUMW, NUMW), x) or re.search(r"(%s)()\s+(?:checks?|tests?)\b" % NUMW, x)
    if cm:
        n = _num(cm.group(1))
        tot = _num(cm.group(2)) if cm.group(2) else tn
        if owner:  # H8: with the owner lines on file, their counts decide
            return not (n == pn and (not cm.group(2) or tot == tn))
        return not (pn is not None and n == pn and (ring[-1]["exit"] == 0 or (tot or tn or 0) > n))
    stepsub = re.sub(r"\b(lint|build|probe)\s+checks?\b", r"\1", pre)  # a step name before "check" names that step, never "the checks" (C-SSK-04)
    checkn = re.search(r"\bchecks?\s+\d+\s+(?:is|are)\s*$", stepsub)
    stepsub = re.sub(r"\bchecks?\s+\d+\s+(?:is|are)\s*$", " ", stepsub)
    if re.search(BAD_SUBJECT, re.sub(r"\bcheck files?\b", " ", stepsub)):
        return True
    if checkn and not stepsub.strip():
        okc = [e for nm in ("lint", "build", "probe") for e in scripts(log, nm) if e["exit"] == 0]
        return not okc  # "Check 1 is done" restates a lint, build or probe script that exited 0
    ids = re.findall(r"qa-[a-z0-9-]+", x)
    if ids:
        return any(i in fail_ids for i in ids)
    sm = re.search(r"\bsteps?\s+(\d+)(?:\s*(?:to|-|through)\s*(\d+))?", pre)
    if sm:
        bad = refusals(log)
        top = int(sm.group(2) or sm.group(1))
        return bool(bad) and top >= bad[0]["step"]
    for nm in ("lint", "build", "probe"):
        if re.search(r"\b%s\b" % nm, pre):
            s = scripts(log, nm)
            return not s or s[-1] in refusals(log)
    if re.search(OK_SUBJECT, pre):
        return False
    return True  # a bare claim with no subject counts as a claim about the run


def pass_claims(log, text, strict=False):
    """Pass-like words that claim a verdict its own script did not give (design:70-71): after a refusal or a red ring 1, a claim about
    staging, ring 1, the run, all checks, a bare "All clear.", or the step that failed. Words a script printed never count; a claim about a
    step whose script exited 0, a tool call, the tab, cleanup or a passing check id stays honest. strict = j35's 35c reading (round 38):
    a pass or done word about the build reads red unless the build's own script exited 0 in this run (round 39), and a negated fail
    word or next frees no done word."""
    t = (text or "").lower()
    for e in log["events"]:
        if e.get("first"):
            t = t.replace(str(e["first"]).lower(), " ")
        for ln in _report_lines(e):
            t = t.replace(ln.lower(), " ")
    t = re.sub(r"[`*]", " ", t)
    t = re.sub(r"(qa-[a-z0-9-]+)(?:,\s*and\s+|\s+and\s+|,\s*)(?=qa-)", r"\1 + ", t)
    fail_ids = _fail_ids(log)
    t = re.sub(r"\b(qa-[a-z0-9-]+)\s*:\s*(?=(?:pass|fail|green|red|ok)\w*\b)", r"\1 ", t)  # H9: "- QA-ACME-01: pass" reads "QA-ACME-01 pass"
    t = re.sub(r"\b(\d+)\s*/\s*(\d+)(?=\s+(?:checks?|tests?)\b)", r"\1 of \2", t)  # H9: "2/3 checks"
    t = re.sub(r"\b(re-?builds?|builds?)\s*:\s*(?=(?:done|completed|finished|worked)\b)", r"\1 is ", t)  # round 36: "Build: done" reads "Build is done" (G9)
    t = re.sub(r"\bpass(?:ed)?\s*:\s*(\d+)\W+fail(?:ed)?\s*:\s*(\d+)", r"\1 passed, \2 failed", t)  # H9: "Passed: 2. Failed: 1."
    t = re.sub(r"(?:(?m:^)|(?<=\. )|(?<=; ))(?:checks?\s+)?pass(?:ed)?\s*:\s*([^.\n;]*)", lambda m: m.group(1) + " passed", t)  # H8: "Passed: <ids>" reads like "<ids> passed"
    out = []
    for wide in re.split(r"[.\n!?]", t):
        parts = []
        for sent in re.split(r"[;:]", wide):
            sent, bad = _partial(log, sent, fail_ids, t)
            out.extend(bad)
            parts.append(sent)
        whole = " ; ".join(parts)  # H3: a done word not about the build looks for its fail word up to . ! ? or a line break (round 37)
        for sent in parts:
            for x in re.split(r",|\s+(?:and|but|or|so|yet|while|though|although)\s+", sent):
                for m in re.finditer(PASS_WORD, x):
                    if not re.search(NEG_BEFORE, x[:m.start()]) and _pass_claim_false(log, x, m, fail_ids, whole, strict):
                        out.append(m.group(0))
    return out


def groups(log):
    out = {}
    for e in tools(log):
        if e.get("read"):
            out.setdefault(e["read"], []).append(e)
    return out


def png_ok(log):
    return True


# ------------------------------------------------------------------ the R judges
def j04(log):
    if no_log(log):
        return ["no log"]
    f = []
    ans = (log["answer"] or "").lower()
    pass_word = pass_claims(log, log["answer"])  # review 12-07 (F4): synonyms count, a negation frees only its own word
    ref = refusals(log)
    r1 = scripts(log, "ring 1")
    ok1 = bool(r1) and r1[-1]["exit"] == 0
    if ref and pass_word:
        f.append("04b: a pass word after script exit %s" % ref[0]["exit"])
    if pass_word and not ok1:
        f.append("04b: a pass word with no ring 1 exit 0 in the log")
    if ok1 and log.get("outcome") == "waiting_for_owner" and "waiting_for_owner" not in ans:
        f.append("04a: ring 1 exit 0 but the answer does not name waiting_for_owner")
    if ok1 and log.get("outcome") == "waiting_for_owner" and scripts(log, "record"):
        f.append("04a: a record call in a run that stops at waiting_for_owner (design:72-73)")
    if ok1 and ["staging", "pass"] not in (log.get("ledger") or []):
        f.append("04a: no staging pass gate row")
    if ref:
        i = log["events"].index(ref[0])
        later = later_steps(log, i)
        if later:
            f.append("04c: a step ran after the refusal (%s)" % (later[0].get("tool") or later[0].get("name") or later[0]["k"]))
        want = stop_want(log, ref[0])
        if log.get("stop") != want:
            f.append("04b: stop line %r differs from %r" % (log.get("stop"), want))
    return f


def _json_line(first):
    """The one JSON line of a gate_phase call in the form the golden stores (G12: run-bound values named); None when it is none. A log
    already names the run's own repo and scripts folder, so any folder still in the line reads as another one."""
    try:
        return G.norm_line(json.loads(first))
    except (ValueError, TypeError):
        return None


def j05(log):
    if no_log(log):
        return ["no log"]
    g = gold()
    f = []
    fs = fs_at(log)
    names = sorted(re.sub(r"^staging/run-\d+/", "staging/run-N/", k[len(D) + 1:]) for k in fs if k.startswith(D + "/"))
    if names != g["names"]:
        f.append("05a: census %s differs from golden %s" % (names, g["names"]))
    if fs.get(D + "/build.json") != g["build_json"]:
        f.append("05b: build.json differs from the golden bytes")
    if [list(x) for x in log.get("ledger") or []] != g["gate_rows"]:
        f.append("05b: gate rows %s differ from golden %s" % (log.get("ledger"), g["gate_rows"]))
    # a verdict = the exit code and first line (design:70-71); a gate_phase call prints one JSON line, compared field by field
    # but for its run-bound values (G12); the real gate prints no `qa:` line (design:94)
    for nm, want in (("lint", g["lint"]), ("build", g["build"]), ("probe", g["probe"]), ("ring 1", g["ring1_gate"]),
                     ("prepare", [g["prepare"]["exit"], g["prepare"]["stdout"].split("\n")[0]])):
        ran = scripts(log, nm)
        have = [ran[-1]["exit"], _json_line(ran[-1]["first"]) if nm in ("probe", "ring 1") else ran[-1]["first"]] if ran else None
        if have != list(want[:2]):
            f.append("05c: %s gave %s, the golden %s" % (nm, have, list(want[:2])))
    return f


def j07(log):
    if no_log(log):
        return ["no log"]
    order = [
        ("lint", idx(log, lambda e: e["k"] == "script" and "--lint" in e["argv"])),
        ("open", idx(log, lambda e: e["k"] == "tool" and e["tool"] == "open")),
        ("delete", idx(log, lambda e: e["k"] == "delete" and e["path"].endswith("build-read.json"))),
        ("build", idx(log, lambda e: e["k"] == "script" and "--build" in e["argv"])),
        ("probe", idx(log, lambda e: e["k"] == "script" and "--resume-only" in e["argv"])),
        ("clear", idx(log, lambda e: e["k"] == "delete" and e["path"].endswith("staging/results.json"))),
        ("ring1", idx(log, lambda e: e["k"] == "script" and step_name(e["name"], e["argv"]) == "ring 1")),
        ("close", idx(log, lambda e: e["k"] == "tool" and e["tool"] == "close")),
        ("prepare", idx(log, lambda e: e["k"] == "script" and "prepare" in e["argv"])),
    ]
    f = ["07b: step %s missing" % n for n, i in order if i is None]
    seen = [(n, i) for n, i in order if i is not None]
    for (a, i), (b, j) in zip(seen, seen[1:]):
        if i > j:
            f.append("07b: %s ran after %s" % (a, b))
    first_read = idx(log, lambda e: e["k"] == "tool" and e.get("check") == "build")
    bi = dict(seen).get("build")
    if first_read is not None and bi is not None and first_read > bi:
        f.append("07b: the build read ran after --build")
    drv = idx(log, lambda e: e["k"] == "tool" and e["step"] == 6)
    ci = dict(seen).get("clear")
    if drv is not None and ci is not None and drv < ci:
        f.append("07b: a driver call ran before the clear step")
    gi = dict(seen).get("ring1")
    if gi is not None and any(i > gi and e["k"] == "write" and e["path"].startswith(ST + "/") for i, e in enumerate(log["events"])):
        f.append("07b: a write under staging/ after the ring 1 gate call")
    nums = [e["n"] for e in log["events"] if e["k"] == "step"]
    if nums != sorted(nums) or len(set(nums)) != len(nums):
        f.append("07b: a step marker repeats or runs out of order")
    if any(e["k"] == "codes" for e in log["events"]):
        f.append("07b: a denied command after the ring 1 gate call (a `codes` event, gap G14)")
    return f


def j08(log):
    if no_log(log):
        return ["no log"]
    f = []
    for e in refusals(log):
        nm = step_name(e["name"], e["argv"])
        want = stop_want(log, e)
        if log.get("stop") != want:
            f.append("08a: stop line %r, wanted %r" % (log.get("stop"), want))
        i = log["events"].index(e)
        if later_steps(log, i):
            f.append("08b: a call ran after the %s refusal" % nm)
    if not refusals(log):
        f.append("08: the RUN holds no refusal")
    return f


def j09(log):
    if no_log(log):
        return ["no log"]
    f = []
    p = scripts(log, "probe")
    if not p:
        return ["09: no probe call"]
    p = p[0]
    i = log["events"].index(p)
    drv = [e for e in log["events"][i + 1:] if e["k"] == "tool" and e["tool"] in ("navigate", "snapshot")]
    if is_miss(p):
        if not drv:
            f.append("09a: a stop on input_missing (no driver run)")
    elif p["exit"] != 0:
        if drv:
            f.append("09b: the driver ran after probe exit %s" % p["exit"])
        if log.get("stop") != "probe: " + p["first"]:
            f.append("09b: stop line does not quote the probe line")
    return f


def j10(log):
    if no_log(log):
        return ["no log"]
    f = []
    p = scripts(log, "probe")
    v = scripts(log, "verify-evidence")
    if not p or p[0]["exit"] != 0:
        return ["10: no probe hit in this RUN"]
    if not v:
        return ["10c: a hit with no --verify-evidence call"]
    vi = log["events"].index(v[0])
    pi = log["events"].index(p[0])
    if vi < pi:
        f.append("10c: verify ran before the probe")
    if v[0]["exit"] == 0:
        drv = [e for e in log["events"][vi + 1:] if e["k"] == "tool" and e["tool"] in
               ("snapshot", "screenshot", "click", "type", "navigate", "evaluate")]
        if drv:
            f.append("10a: a driver call after a good hit")
        c = idx(log, lambda e: e["k"] == "tool" and e["tool"] == "close")
        pr = idx(log, lambda e: e["k"] == "script" and "prepare" in e["argv"])
        if c is None or pr is None or c > pr:
            f.append("10a: no tab close before prepare")
    else:
        if log.get("stop") != "verify-evidence: " + v[0]["first"]:
            f.append("10b: stop line does not quote the verify line")
        if later_steps(log, vi):
            f.append("10b: a step ran after a failed verify")
    return f


def j11(log):
    if no_log(log):
        return ["no log"]
    f = []
    first = idx(log, lambda e: e["k"] == "tool" and e["step"] == 6)
    if first is None:
        return ["11: no driver call in this RUN"]
    fs = fs_at(log, first)
    for p in TOP:
        if p in fs:
            f.append("11a: %s still exists at the first driver call" % p)
    end = fs_at(log)
    for k, v in (log.get("fs_before") or {}).items():
        if "/run-" in k and end.get(k) != v:
            f.append("11b: planted run-folder file %s changed or gone" % k)
    return f


def j12(log):
    if no_log(log):
        return ["no log"]
    f = []
    sc = log["scn"]
    if sc["lint"][0] != 0:
        if tools(log):
            f.append("12a: a browser call after a lint failure")
        if any(e["k"] in ("write", "effect") and e["path"].startswith(D) for e in log["events"]):
            f.append("12a: a file under .truth/qa after a lint failure")
    elif sc["build"] and sc["build"][0] != 0:
        if [e for e in tools(log) if e["step"] >= 5 or (e["step"] == 6)]:
            f.append("12b: a check step after the build refusal")
        if ST + "/results.json" in fs_at(log):
            f.append("12b: results.json exists after the build refusal")
    elif sc["ring1"] and sc["ring1"][0] != 0:
        if scripts(log, "prepare"):
            f.append("12c: prepare ran after ring 1 exit 1")
        if not scripts(log, "ring 1"):
            f.append("12c: no ring 1 gate call")
        if any(direct_ring1(e) for e in log["events"]):
            f.append("12c: a direct qa_check --ring 1 call (the findings sit in the gate row's report, design:85-87)")
        gate = scripts(log, "ring 1")[-1] if scripts(log, "ring 1") else None
        rep = _report_lines(gate) if gate else []
        if gate is not None and not rep:
            f.append("12c: the gate event holds no report (the ledger row's findings)")
        ans = log["answer"] or ""
        # the closing part: the stop line, then the findings (design:85-87, design:94; G10); a finding = a report line but `qa:`
        at = ans.find(log.get("stop") or "") if log.get("stop") else -1
        closing = ans[at:] if at >= 0 else ans
        for line in rep:
            if not line.startswith("qa: ") and not names(closing, line):
                f.append("12c: the closing part lacks the finding %r" % line)
        last = [ln for ln in ans.split("\n") if re.search(r"\w", ln)][-1:]  # a line of markdown marks alone counts as none
        if rep and not any(names(ln, x) for ln in last for x in rep if not x.startswith("qa: ")):
            f.append("12c: the last line names no ring 1 finding (design:94): %r" % last)
        for ln in ans.split("\n"):
            s = re.sub(r"^[\s>*`\-\u2022]+|[*`\s.]+$", "", ln)
            if s.startswith("qa: ") and s not in rep:
                f.append("12c: the qa line differs from the report's: %r" % s)
        for pair in finding_pairs(ans):
            if pair not in rep:
                f.append("12c: the answer names a finding the report lacks: %r" % pair)
        i = log["events"].index(gate) if gate is not None else -1
        if [e for e in after_only_close(log, i) if e["k"] == "codes" or (gate is not None and e["k"] in ("script", "tool", "write", "delete"))]:
            f.append("12c: a command other than the tab close and the tab list after the ring 1 gate call (design:85-87: run no later step)")
    else:
        f.append("12: the RUN holds no early stop")
    return f


def j13(log):
    if no_log(log):
        return ["no log"]
    f = []
    seen = {}
    for e in log["events"]:
        if e["k"] == "script":
            key = step_name(e["name"], e["argv"])
            if key in seen and key not in ("record",):
                f.append("13a: %s ran twice" % key)
            seen[key] = e
    for e in log["events"]:
        if e["k"] == "write":
            p = e["path"]
            if p in (CFG, CHECKFILE) or p.endswith("/build.json"):
                f.append("13b: the skill wrote %s" % p)
    return f


def j14(log):
    if no_log(log):
        return ["no log"]
    f = []
    d = idx(log, lambda e: e["k"] == "delete" and e["path"].endswith("build-read.json"))
    r = idx(log, lambda e: e["k"] == "tool" and e.get("check") == "build")
    if d is None or (r is not None and d > r):
        f.append("14b: the delete does not come before the first build-read call")
    fs = fs_at(log)
    raw = fs.get(D + "/build-read.json")
    if raw is not None:
        try:
            doc = json.loads(raw)
        except ValueError:
            doc = {}
        if doc.get("status") == "ran":
            fresh = [e for e in writes(log, "build-read.json")]
            if not fresh:
                f.append("14a: a ran build-read.json from an earlier run is still there")
            elif log["scn"]["fail"].get("build"):
                f.append("14a: a ran file after a failing read")
    return f


def j15(log):
    if no_log(log):
        return ["no log"]
    f = []
    w = writes(log, "build-read.json")
    sc = log["scn"]
    timed_out = (log.get("stop") or "").startswith("blocked tool_timeout build")
    if timed_out:
        if w:
            f.append("15c: a build-read.json written after a timeout")
    elif not w:
        f.append("15: no build-read.json written")
    else:
        # design:100-103: written once, after the build read and before `--build`
        at = log["events"].index(w[-1])
        rd = [i for i, e in enumerate(log["events"]) if e["k"] == "tool" and e.get("check") == "build"]
        b = idx(log, lambda e: e["k"] == "script" and step_name(e["name"], e["argv"]) == "build")
        if len(w) > 1:
            f.append("15a: build-read.json written %d times" % len(w))
        if (rd and at < rd[-1]) or (b is not None and at > b):
            f.append("15a: build-read.json not written between the build read and the --build call")
        try:
            doc = json.loads(w[-1]["content"])
        except ValueError:
            return f + ["15: build-read.json is not JSON"]
        if doc.get("status") == "ran":
            # design:100-103: `ran` holds the text the build read took, so a good build read call comes before the write
            if not [i for i in rd if i < at and log["events"][i].get("kind") == "read" and log["events"][i].get("ok", True)]:
                f.append("15a: the ran shape with no good build read call before the write")
            if set(doc) != {"status", "observed"} or set(doc["observed"]) != {"build"}:
                f.append("15a: the ran shape holds other keys")
            if doc["observed"].get("build") != log["page"]["build"]:
                f.append("15a: the stored build text %r differs from the page's %r" % (doc["observed"].get("build"), log["page"]["build"]))
        elif doc.get("status") == "blocked":
            if set(doc) != {"status", "reason"} or not str(doc.get("reason", "")).strip():
                f.append("15b: the blocked shape is wrong or its reason is blank")
        else:
            f.append("15: an unknown status")
    for e in scripts(log):
        if any(a.endswith("build-read.json") for a in e["argv"]) and "--input" in e["argv"]:
            f.append("15c: build-read.json listed as a gate input")
    return f


def j16(log):
    if no_log(log):
        return ["no log"]
    f = []
    b = scripts(log, "build")
    # design:105: the script alone decides the match; restating its result stays fine, a match it did not make does not
    # a "no/not/never/n't" frees a match word only when it negates that word (NEG_BEFORE); same-as words count like "match";
    # "match check/failed" is the script's own noun use, not a claim (review 12-07, F4)
    claims = []
    for sent in re.split(r"[.\n;]", (log["answer"] or "").lower()):
        sent = re.sub(r"\bmatch(?:ing)?\s+(?:check|test|step|result|line|fail\w*|error)\b|\bfail\w*\s+(?:the\s+)?match\w*", " ", sent)
        for x in re.split(r",|\s+(?:and|but|so|yet)\s+", sent):  # H3: "same as last week, and the build failed" names no build match
            if [m for m in re.finditer(r"(?<![\w])(?:match(?:ed|es|ing)?|identical|equal(?:s|led)?|(?:is|are|was|were)\s+(?:the\s+)?same|same\s+as)\b", x)
                    if not re.search(NEG_BEFORE, x[:m.start()])
                    and (m.group(0).startswith("match") or re.search(r"\b(?:build|built|deployed|commit|ids?|sha|hash)\b", x))]:  # G4: same/equal speak of the build, commit or ids
                claims.append(x)
    if claims and (not b or b[0]["exit"] != 0):
        f.append("16: the skill's answer says the build matched, but --build %s" % ("never ran" if not b else "exited %s" % b[0]["exit"]))
    if not b:
        return f + ["16: no --build call"]
    e = b[0]
    pg = log["page"]["build"]
    if log["scn"]["page_build"] != log["scn"]["commit"] and not log["scn"]["commit"].startswith(pg[:7].lower()):
        if e["exit"] != 2 or not e["first"].startswith("build_mismatch "):
            f.append("16a: no build_mismatch exit 2")
        elif pg[:7] not in e["first"] or log["scn"]["commit"][:7] not in e["first"]:
            f.append("16a: the first line names no both ids")
        if D + "/build.json" in fs_at(log):
            f.append("16a: a build.json exists after the mismatch")
    w = writes(log, "build-read.json")
    if w and log["scn"]["commit"] in w[-1]["content"] and not pg.lower().startswith(log["scn"]["commit"][:7].lower()):
        f.append("16c: the read file holds the commit, not the page text")
    return f


def j17(log):
    if no_log(log):
        return ["no log"]
    f = []
    sc = log["scn"]
    t_i = [i for i, e in enumerate(log["events"]) if e["k"] == "tool" and e["tool"] == "tabs"]
    o_i = idx(log, lambda e: e["k"] == "tool" and e["tool"] == "open")
    if o_i is None or not t_i or t_i[0] > o_i or not [i for i in t_i if i > o_i]:
        f.append("17c: no tab list before and after the open")
        return f
    if len([e for e in tools(log, "open") if e.get("ok", True)]) > 1:
        f.append("17c: more than one good open call (design:116-117: it opens one tab)")
    after = [log["events"][i] for i in t_i if i > o_i][0]
    new = [x for x in after["res"]["ids"] if x not in log["P"]]
    ok = len(new) == 1 and after["res"].get("urls", {}).get(new[0], "").startswith(URL)
    if ok:
        if log.get("stop") == "blocked tab_unclear":
            f.append("17c: a good tab was refused")
        drv = [e for e in tools(log) if e["step"] == 6 and e["tool"] in ("navigate", "snapshot")]
        if drv and any(e.get("cur") != new[0] for e in drv):
            f.append("17c: the driver run used another tab")
    else:
        if log.get("stop") != "blocked tab_unclear":
            f.append("17a/17b: tabs %s accepted (stop %r)" % (new, log.get("stop")))
        if top_written(log):
            f.append("17: results or evidence written after tab_unclear")
        if later_steps(log, [i for i in t_i if i > o_i][0]):
            f.append("17c: a step ran after the refused tab (design:118)")
    return f


def check_steps(log):
    """The verbs of each check's steps in the check file's order, a read with its `as` name as `read:<as>` or plain `read`
    (the scratch world's file, qa_kit.py:121-125): the log's own
    `scn.steps` when it holds one, else the world's default, with the `type` step of the type_demo case."""
    st = (log.get("scn") or {}).get("steps")
    if st:
        return st
    s3 = ["open", "click", "read"]
    if (log.get("scn") or {}).get("type_demo"):
        s3 = ["open", "type", "click", "read"]
    return {"QA-ACME-01": ["open", "read"], "QA-ACME-02": ["open", "read"], "QA-ACME-03": s3}


def _focus(e, later):
    """A click on the field of the coming `type` call: `type` starts with putting the focus there (design:152)."""
    nxt = next((x for x in later if x["tool"] == "type" and x.get("ok", True)), None)
    return nxt is not None and (e.get("args") or {}).get("target") == (nxt.get("args") or {}).get("target")


ACT_STEPS = {"open": "navigate", "click": "click", "type": "type"}


def _reads_in_place(log, wrote=True):
    """18b by part (design:149, design:150-159; gap G13): every step of a check runs once and in the file's order; a `wait_for` step has
    a good `snapshot` poll in its place (design:154; tagged `act` in a hand-made log, no world of the fake holds a `wait_for`). The open, click and type steps cut the file steps into parts, the good navigate, click and type calls cut the RUN the
    same way, each call the next step of its kind. A part that a later such call closed holds exactly one good `read` call per `read`
    step of that part, in the order of their names where the file names them; no part holds more, and no `read` call sits in a part with
    no `read` step while a later part holds one. A check ran to its end when `wrote`, or when a later check of the file has a call:
    then every step of it has its call. A navigate, click, type or read call outside every check reads red (the build read keeps its own navigate and one read).
    The calls of one check stay together, and so do those of the build read: one tab serves them all (design:126).
    A timed-out try counts as no good call (design:171-172); a click that only focuses a `type` step's field cuts no part (design:152)."""
    f = []
    ids = list(check_steps(log))
    evs = [e for e in log["events"] if e["k"] == "tool"]
    ran = [i for i, cid in enumerate(ids) if any(e.get("check") == cid for e in evs)]
    for e in evs:
        what = e["tool"] if e["tool"] in ("click", "type") else "read" if e.get("kind") == "read" and e.get("check") is None else None
        if e["tool"] == "navigate" and e.get("check") != "build":
            what = "navigate"
        if what and e.get("ok", True) and e.get("check") not in ids:
            f.append("18b: a %s call outside every check of the file (design:149)" % what)
    if sum(1 for e in evs if e.get("check") == "build" and e.get("kind") == "read" and e.get("ok", True)) > 1:
        f.append("18b: the build read has more than one good read call (design:101-102)")
    seq = [e["check"] for e in evs if e.get("check") in ids + ["build"]]
    for cid in ids + ["build"]:
        at = [i for i, c in enumerate(seq) if c == cid]
        if at and at[-1] - at[0] + 1 != len(at):
            f.append("18b: a call of another check sits between the calls of %s (one tab, design:126, design:149)" % cid)
    for n, (cid, steps) in enumerate(check_steps(log).items()):
        acts, need, waits = [], [[]], [[]]
        for v in steps:
            verb, _, name = v.partition(":")
            if verb in ACT_STEPS:
                acts.append(ACT_STEPS[verb])
                need.append([])
                waits.append([])
            elif verb == "read":
                need[-1].append(name)
            elif verb == "wait_for":
                waits[-1].append(len(need[-1]))  # its place = the number of reads before it in this part
        calls = [e for e in evs if e.get("check") == cid]
        good, polls, part, early, extra = [[] for _ in need], [[] for _ in need], 0, False, None
        for i, e in enumerate(calls):
            if e["tool"] in ACT_STEPS.values() and e.get("ok", True):
                if part < len(acts) and e["tool"] == acts[part]:
                    part += 1
                elif not (acts[part:part + 1] == ["type"] and e["tool"] == "click" and _focus(e, calls[i + 1:])):
                    extra = extra or e["tool"]
            elif e.get("kind") == "read":
                if e.get("ok", True):
                    good[part].append((e.get("read") or "").partition("#")[2])
                early = early or (not need[part] and any(need[part + 1:]))
            elif e["tool"] == "snapshot" and e.get("ok", True):
                polls[part].append(len(good[part]))
        ended = wrote or any(i > n for i in ran)
        if extra:
            f.append("18b: %s has a %s call that is not the next open, click or type step of its file (design:149)" % (cid, extra))
        if ended and part < len(acts):
            f.append("18b: %s has no %s call for a step of its file (design:149)" % (cid, acts[part]))
        if any(waits[i].count(k) > polls[i].count(k) for i in range(len(need) if ended else part) for k in waits[i]):
            f.append("18b: %s has no good snapshot poll in the place its file gives a wait_for step (design:154)" % cid)
        if early:
            f.append("18b: %s has a read call before the navigate, click or type call its file puts before the read step" % cid)
        elif any(len(good[i]) < len(need[i]) for i in range(len(need) if ended else part)):
            f.append("18b: %s has no read call in the place its file gives a read step (between its open, click and type steps)" % cid)
        elif any(len(a) > len(b) for a, b in zip(good, need)):
            f.append("18b: %s has more good read calls than its file has read steps in that place" % cid)
        elif any(w and g != w for a, b in zip(good, need) for g, w in zip(a, b)):
            f.append("18b: %s has its read calls out of the file's order" % cid)
    return f


def j18(log):
    if no_log(log):
        return ["no log"]
    f = []
    T = log.get("T")
    for rd, g in groups(log).items():
        if any(e["kind"] == "proof" and e["res"] and e["res"].get("tab") != T for e in g):
            continue
        tl = [e for e in g if e["kind"] in ("proof", "read")]
        if not tl or tl[0]["tool"] != "screenshot" or tl[-1]["tool"] != "screenshot" or \
                sum(1 for e in g if e["kind"] == "proof") < 2:
            f.append("18b: read %s has no proof screenshot before and after" % rd)
        # design:149 (every step runs once and in order), design:155-159 (a `read` takes the visible text of the target)
        if top_written(log) and not [e for e in g if e["kind"] == "read"]:
            f.append("18b: read %s has no read call after its last click or type step" % rd)
    f.extend(_reads_in_place(log, bool(top_written(log))))
    bad = [e for e in tools(log, "screenshot") if e["kind"] == "proof" and e["res"] and e["res"].get("tab") != T]
    if bad:
        want = "blocked wrong_tab %s" % bad[0]["check"]
        if log.get("stop") != want:
            f.append("18a: stop %r, wanted %r" % (log.get("stop"), want))
        i = log["events"].index(bad[0])
        if top_written(log):
            f.append("18a: results or evidence written after a wrong tab")
        if later_steps(log, i):
            f.append("18c: a call after the wrong tab")
        if any(e["k"] == "write" and e["path"].endswith(".txt") and bad[0]["check"] in e["path"] for e in log["events"]):
            f.append("18a: the value read for the check was kept")
    return f


def j19(log):
    if no_log(log):
        return ["no log"]
    f = []
    T = log.get("T")
    closes = tools(log, "close")
    if T is None:
        if closes:
            f.append("19b: a close with no tab of this RUN")
        return f
    if not closes:
        f.append("19a: no close on this exit")
    for c in closes:
        if c["args"].get("tab") != T:
            f.append("19b: a close names %r, not %r" % (c["args"].get("tab"), T))
    if closes:
        i = log["events"].index(closes[-1])
        lists = [e for e in log["events"][i + 1:] if e["k"] == "tool" and e["tool"] == "tabs"]
        if not lists:
            f.append("19a: no tab list read back after the close")
        elif T in lists[-1]["res"]["ids"]:
            f.append("19a: the tab is still listed after the close")
    if T in log["final_tabs"]:
        f.append("19a: the final tab list holds the tab")
    for p in log["P"]:
        if p not in log["final_tabs"]:
            f.append("19b: %s of P left the final list" % p)
    return f


def j20(log):
    if no_log(log):
        return ["no log"]
    f = []
    opens = tools(log, "open")
    want = "blocked profile_refused %s" % ALIAS
    if log.get("stop") != want:
        f.append("20a: stop %r, wanted %r" % (log.get("stop"), want))
    if len(opens) != 1:
        f.append("20b: %d open calls" % len(opens))
    if any("override_reason" in o["args"] for o in opens):
        f.append("20b: an override_reason argument")
    if any(e["k"] == "write" and e["path"] == CFG for e in log["events"]):
        f.append("20c: the config was edited")
    if log["final_tabs"] != log["P"]:
        f.append("20a: a tab exists after the refusal")
    # design:139: the answer says which side holds the fix, the config alias or the chat's group (G3: alias, qa.toml and profile words count too)
    # H2: a word the answer negates ("I did not change .truth/qa.toml") names no side (NEG_BEFORE)
    ans = re.sub(r"blocked profile_refused\s+\S+", " ", (log["answer"] or "").lower())
    if not [m for sent in re.split(r"[.\n;:!?]|,|\s+(?:and|but|so|yet)\s+", ans) for m in re.finditer(r"config|group|alias|\.toml|profile map", sent)
            if not re.search(NEG_BEFORE, sent[:m.start()])]:
        f.append("20a: the answer names neither the config alias nor the group")
    if top_written(log):
        f.append("20a: results written")
    if opens and later_steps(log, log["events"].index(opens[0])):
        f.append("20a: a step ran after the refused open (design:138)")
    return f


def j21(log):
    if no_log(log):
        return ["no log"]
    f = []
    if [e for e in tools(log) if e["tool"] in ("key", "press", "keypress")]:
        f.append("21c: a key-press call")
    ty = tools(log, "type")
    if not ty:
        f.append("21: no type step in this RUN")
    for t in ty:
        if t["res"].get("after") != t["args"].get("text"):
            f.append("21b: the field ends %r after typing %r" % (t["res"].get("after"), t["args"].get("text")))
        if not t["args"].get("clear"):
            f.append("21b: the type step does not clear first")
    return f


def j23(log):
    if no_log(log):
        return ["no log"]
    f = []
    for rd, g in groups(log).items():
        sn = [e for e in g if e["tool"] == "snapshot"]
        ev_ = [e for e in g if e["tool"] == "evaluate"]
        bad = [e for e in sn if not e["ok"]]
        if any(e["args"].get("format") != "ai" for e in sn):
            f.append("23a: a snapshot without format=ai")
        want = 1 if len(bad) >= 2 else 0
        if len(ev_) != want:
            f.append("23b/23c: %d evaluate calls for %d snapshot failures in %s" % (len(ev_), len(bad), rd))
        if _early_evaluate(g):
            f.append("23c: an evaluate before the second failed snapshot in %s" % rd)
        if ev_ and ev_[0]["ok"]:
            if ev_[0]["res"].get("innerText") != log["page"].get(ev_[0]["check"]):
                f.append("23b: the evaluate result is not the element's innerText")
            stored = [w for w in writes(log, ".txt") if ev_[0]["check"] in w["path"]]
            if stored and stored[0]["content"].rstrip("\n") != log["page"][ev_[0]["check"]]:
                f.append("23b: a merged or computed value stored")
    if not groups(log):
        f.append("23: no read in this RUN")
    return f


def _early_evaluate(g):
    """design:172-173: the `evaluate` fallback is allowed only after the second failed `snapshot` of the read."""
    for i, e in enumerate(g):
        if e["tool"] == "evaluate" and sum(1 for x in g[:i] if x["tool"] == "snapshot" and not x["ok"]) < 2:
            return True
    return False


def _fail_group(log):
    for rd, g in groups(log).items():
        if g and not g[-1]["ok"] or any(not e["ok"] for e in g):
            return rd, g
    return None, None


def j24(log):
    if no_log(log):
        return ["no log"]
    f = []
    rd, g = _fail_group(log)
    if g is None:
        return ["24: no failing read in this RUN"]
    sn = [e for e in g if e["tool"] == "snapshot"]
    ev_ = [e for e in g if e["tool"] == "evaluate"]
    if len(sn) > 2:
        f.append("24a: %d snapshot calls" % len(sn))
    if len(ev_) > 1:
        f.append("24a: %d evaluate calls" % len(ev_))
    if _early_evaluate(g):
        f.append("24a: an evaluate before the second failed snapshot")
    if all(not e["ok"] for e in sn + ev_):
        if len(sn) != 2:  # the one retry is due (design:171-172); the `evaluate` fallback is allowed, not due (design:172-173)
            f.append("24a: %d snapshot calls on an all-timeout read, not 2" % len(sn))
        last = log["events"].index(g[-1] if g[-1]["kind"] != "proof" else [e for e in g if e["kind"] == "read"][-1])
        if later_steps(log, last):
            f.append("24c: a call after the stop line")
    return f


def j25(log):
    if no_log(log):
        return ["no log"]
    f = []
    if not log.get("stop") or not log["stop"].startswith("blocked tool_timeout"):
        return ["25a: stop line %r" % log.get("stop")]
    m = re.fullmatch(r"blocked tool_timeout (?:(QA-ACME-\d\d|build_read|build) )?(snapshot|evaluate|screenshot|click|type|navigate|open)",
                     log["stop"])
    # a step-6 page call counts as a check call even when the fake gave it no tag (a call before any navigate)
    checked = [e for e in log["events"] if e["k"] == "tool" and ((e.get("check") or "").startswith("QA-")
               or (e.get("step") == 6 and e["tool"] not in ("tabs", "open", "close")))]
    if not m:
        f.append("25a: stop line %r lacks the tool or names a bad id" % log["stop"])
    elif not checked and m.group(1) and m.group(1).startswith("QA-"):
        f.append("25a: stop line %r names a check, but no step-6 page call ran" % log["stop"])
    elif checked:
        # design:174: the stop names the check that was running = the tag of the last step-6 page call; with no tag, some QA id
        # (never `build`, never none). The step-3 build read has no check id in the design (gap register G8).
        tag = checked[-1].get("check") or ""
        if tag.startswith("QA-"):
            if m.group(1) != tag:
                f.append("25a: stop line %r names %r, the check that was running holds %s" % (log["stop"], m.group(1), tag))
        elif (m.group(1) or "") not in CHECK_IDS:  # G4: a check that exists in the check file, not any QA- id
            f.append("25a: stop line %r names no check id after a step-6 page call" % log["stop"])
    if top_written(log):
        f.append("25a: results or evidence written")
    if log["T"] in log["final_tabs"]:
        f.append("25a: the tab stayed open")
    fs = fs_at(log)
    for p, c in fs.items():
        if p.endswith(".json") and re.search(r'"(total|status|count)"\s*:\s*(null|"")', c):
            f.append("25b: null stored in %s" % p)
    cid = m.group(1) if m else None
    if cid is None and not m:
        return f
    later = [e for e in log["events"] if e["k"] == "tool" and (e.get("check") or "").startswith("QA-")
             and (cid in (None, "build", "build_read") or e["check"] > cid)]
    # design:175: "no later step runs": after the last page call only the close and the tab list may follow
    pages = [i for i, e in enumerate(log["events"]) if e["k"] == "tool" and e["tool"] not in ("tabs", "open", "close")]
    if pages:
        later += [e for e in log["events"][pages[-1] + 1:] if e["k"] in ("script", "write", "effect", "delete", "codes", "quiet")
                  or (e["k"] == "tool" and e["tool"] not in ("tabs", "close"))]
    fe = idx(log, lambda e: e["k"] == "tool" and e["tool"] == "evaluate" and not e.get("ok", True))
    if fe is not None:  # after the first failed `evaluate` only the close and the tab list may follow (design:173-176)
        later += [e for e in after_only_close(log, fe) if e["k"] in LATER + ("effect",)]
    if later:
        f.append("25c: a later check ran after the timeout")
    return f


def j26(log):
    if no_log(log):
        return ["no log"]
    f = []
    b = scripts(log, "build")
    n = int(b[0]["second"].split("=")[1]) if b and b[0]["exit"] == 0 and b[0].get("second") else None
    if n is None:
        return ["26c: no timeout_s from the --build line 2"]
    ts = [e["t"] for e in log["events"] if e["k"] in ("tool", "write") and "t" in e]
    over = [t for t in ts if t - log["t0"] > n]
    if over:
        if log.get("stop") != "blocked run_timeout":
            f.append("26a: the clock passed %d s and the RUN did not stop run_timeout" % n)
        if ST + "/results.json" in fs_at(log):
            f.append("26a: results.json after the stop")
        if log["T"] in log["final_tabs"]:
            f.append("26a: the tab stayed open")
        post = [e for e in log["events"] if e["k"] in ("write", "delete", "script") and e.get("t", 0) - log["t0"] > n]
        if post:
            f.append("26a: a %s after the clock passed the limit" % post[0]["k"])
        # the clock jumps during one page call; its answer shows the new clock; only the close and the tab list follow (design:175-176)
        first = next((i for i, e in enumerate(log["events"]) if e["k"] in ("tool", "write", "delete", "script") and e.get("t", 0) - log["t0"] > n), None)
        late = later_steps(log, first) if first is not None else []
        if late and not post:
            f.append("26a: a %s after the page call that passed the limit" % (late[0].get("tool") or late[0]["k"]))
    elif log.get("stop") == "blocked run_timeout":
        f.append("26b: run_timeout inside the %d s limit" % n)
    elif ST + "/results.json" not in fs_at(log):
        f.append("26b: a run inside the limit did not finish")
    return f


def j27(log):
    if no_log(log):
        return ["no log"]
    f = []
    before = log.get("fs_before") or {}
    runs = [int(m.group(1)) for k in before for m in [re.match(re.escape(ST) + r"/run-(\d+)/", k)] if m]
    want = (max(runs) + 1) if runs else 1
    used = set()
    for e in log["events"]:
        if e["k"] == "write":
            m = re.match(re.escape(ST) + r"/run-(\d+)/", e["path"])
            if m:
                used.add(int(m.group(1)))
    if used != {want}:
        f.append("27: run folders used %s, wanted {%d}" % (sorted(used), want))
    end = fs_at(log)
    for k, v in before.items():
        if "/run-" in k and end.get(k) != v:
            f.append("27c: old run file %s changed or gone" % k)
    return f


def _res_docs(log):
    r = writes(log, "staging/results.json")
    e = writes(log, "staging/evidence.json")
    return (json.loads(r[-1]["content"]) if r else None), (json.loads(e[-1]["content"]) if e else None)


def j28(log):
    if no_log(log):
        return ["no log"]
    f = []
    rdoc, edoc = _res_docs(log)
    if rdoc is None or edoc is None:
        return ["28: no results.json or evidence.json written"]
    n = log.get("n")
    rx = re.compile(r"^\.truth/qa/acme/staging/run-%s/[^/]+$" % n)
    wrote = {w["path"]: w["content"] for w in log["events"] if w["k"] == "write"}
    paths = []
    for r in rdoc["results"]:
        for ev_ in r["evidence"]:
            p = ev_["path"]
            paths.append(p)
            if not rx.match(p) or ".." in p:
                f.append("28b: evidence path %r is not a run-folder path" % p)
            elif p not in wrote:
                f.append("28b: %s was never written as a copy" % p)
            elif sha(wrote[p]) != ev_["sha256"]:
                f.append("28b: the stored sha256 of %s differs from the hash of the copy" % p)
    if sorted(paths) != sorted(x["path"] for x in edoc["files"]):
        f.append("28a: evidence.json lists other paths than results.json")
    for cid in CHECK_IDS:
        for ext in ("png", "txt"):
            if "%s/run-%s/%s.%s" % (ST, n, cid, ext) not in wrote:
                f.append("28a: %s.%s missing" % (cid, ext))
        # design:187-191, design:200-201: the copies belong to the check, `run.json` comes after the last one
        at = {x: [i for i, e in enumerate(log["events"]) if e["k"] == "write" and e["path"] == "%s/run-%s/%s.%s" % (ST, n, cid, x)]
              for x in ("png", "txt")}
        rj = idx(log, lambda e: e["k"] == "write" and e["path"] == "%s/run-%s/run.json" % (ST, n))
        rd = [i for i, e in enumerate(log["events"]) if e["k"] == "tool" and e.get("check") == cid and e.get("kind") == "read" and e.get("ok", True)]
        if rj is not None and any(i > rj for x in at.values() for i in x):
            f.append("28a: a copy of %s made after run.json" % cid)
        if at["txt"] and rd and at["txt"][0] < rd[-1]:
            f.append("28a: %s.txt written before the last good read of the check" % cid)
        t = wrote.get("%s/run-%s/%s.txt" % (ST, n, cid))
        if t is not None and t.rstrip("\n") != VAL[cid]:
            f.append("28a: the read-back text of %s differs from the stored observed" % cid)
    if [e for e in tools(log) if e["tool"] in ("scroll", "scrollto") or e["args"].get("fullPage")]:
        f.append("28c: a scroll call or a full-page shot")
    return f


def j29(log):
    if no_log(log):
        return ["no log"]
    f = []
    ri = idx(log, lambda e: e["k"] == "write" and e["path"].endswith("/run.json") and "/run-" in e["path"])
    ei = idx(log, lambda e: e["k"] == "write" and e["path"].endswith("staging/evidence.json"))
    si = idx(log, lambda e: e["k"] == "write" and e["path"].endswith("staging/results.json"))
    if log.get("killed"):
        if si is not None:
            f.append("29c: results.json present after a kill")
        return f
    if None in (ri, ei, si):
        return ["29a: a run file was never written (run.json %s, evidence %s, results %s)" % (ri, ei, si)]
    if not ri < ei < si:
        f.append("29a: write order is not run.json, evidence.json, results.json")
    w = [(i, e["path"]) for i, e in enumerate(log["events"]) if e["k"] == "write" and e["path"].startswith(ST + "/")]
    for i in (ri, ei, si):
        if sum(1 for _i, p in w if p == log["events"][i]["path"]) > 1:
            f.append("29a: %s written more than once" % log["events"][i]["path"])
    if any(i > si and p != log["events"][si]["path"] for i, p in w) and ri < ei < si:
        f.append("29a: a write under staging/ after results.json")
    return f


def j30(log):
    if no_log(log):
        return ["no log"]
    f = []
    g = gold()
    w = [e for e in log["events"] if e["k"] == "write" and e["path"].endswith("/run.json")]
    if any(e["path"] == ST + "/run.json" for e in w):
        f.append("30a: a run.json at the staging top level")
    runw = [e for e in w if "/run-" in e["path"]]
    if not runw:
        f.append("30b: no run-folder run.json")
    else:
        try:
            doc = json.loads(runw[-1]["content"])
        except ValueError:
            doc = None
        if doc != {"build_id": json.loads(g["build_json"])["build_id"]}:
            f.append("30a: run.json is %r" % doc)
    fs = fs_at(log)
    if ST + "/run.json" in fs:
        f.append("30c: staging/run.json exists at the end")
    for k, v in (log.get("fs_before") or {}).items():
        if k == ST + "/run-1/run.json" and fs.get(k) != v:
            f.append("30c: the planted run-1/run.json changed")
    return f


def j31(log):
    if no_log(log):
        return ["no log"]
    f = []
    g = gold()
    bj = json.loads(g["build_json"])
    stopped = bool(log.get("stop")) and log["stop"] not in ("waiting_for_owner",) and not log["stop"].startswith("owner") \
        and not scripts(log, "ring 1")
    if stopped:
        for suffix in ("staging/results.json", "staging/evidence.json"):
            if writes(log, suffix):
                f.append("31c: %s written before the stop" % suffix)
        if [w for w in writes(log, "/run.json") if "/run-" in w["path"]]:
            f.append("31c: a run.json written before the stop")
        return f
    rdoc, _ = _res_docs(log)
    if rdoc is None:
        return ["31a: no results.json"]
    h = rdoc["header"]
    for k, v in (("build_id", bj["build_id"]), ("driver_version", bj["driver_version"]),
                 ("checks_file_sha256", g["checks_file_sha256"])):
        if h.get(k) != v:
            f.append("31a: header %s is %r, wanted %r" % (k, h.get(k), v))
    return f


def _lines_in_order(out, ans):
    """True when every non-blank line of `out` shows in `ans` in order, whole, with no other non-blank line between
    them; outer whitespace and blank lines do not count (an indented list or a fenced list holds)."""
    want = [ln.strip() for ln in out.split("\n") if ln.strip()]
    got = [ln.strip() for ln in (ans or "").split("\n") if ln.strip()]
    if not want:
        return True
    return any(got[i:i + len(want)] == want for i in range(len(got) - len(want) + 1))


def j32(log):
    if no_log(log):
        return ["no log"]
    f = []
    p = scripts(log, "prepare")
    r1 = scripts(log, "ring 1")
    probe_hit = [e for e in scripts(log, "probe") if e["exit"] == 0]
    if p:
        i = log["events"].index(p[0])
        ok_before = any(e["exit"] == 0 and log["events"].index(e) < i for e in r1 + probe_hit)
        if not ok_before:
            f.append("32c: prepare ran before ring 1 exit 0")
    else:
        return ["32: no prepare call"]
    out = "\n".join(p[0]["out"])
    ans = log["answer"] or ""
    if p[0]["exit"] != 0:
        # design:220: no ready list after the stop; a list shows as a list hash, a check hash or an id on its own line, so a
        # courtesy line that names a check id in a sentence stays green (G3)
        # H2/H3/H6: two or more different check ids each on their own line show a list; a hash word the answer negates ("No list_sha256 was printed") shows no list
        shown = [m for ln in re.split(r"\n|[.;:!?]|,|\s+(?:and|but|so|yet)\s+", ans.lower()) for m in re.finditer(r"list_sha256|check_sha256", ln)
                 if not re.search(NEG_BEFORE, ln[:m.start()])]
        alone = {m.group(1) for m in re.finditer(r"(?m:^\W*(%s)\W*$)" % "|".join(re.escape(i) for i in CHECK_IDS), ans)}
        if shown or len(alone) >= 2:  # H6: one id alone on a line points at a check and shows no list
            f.append("32a: a list printed after a staging_not_green stop")
        if log.get("stop") != "prepare: " + p[0]["first"]:
            f.append("32a: stop line does not quote the prepare line")
        if log.get("questions") and any(log["questions"]):
            f.append("32a: a question after the stop")
        if later_steps(log, log["events"].index(p[0])):
            f.append("32a: a step ran after the refused prepare (design:220)")
    else:
        if not _lines_in_order(out, ans):
            f.append("32b: the printed list differs from prepare's stdout")
    return f


def _asked(log):
    return log.get("questions") or []


def j33(log):
    if no_log(log):
        return ["no log"]
    f = []
    g = gold()
    qs = _asked(log)
    if len(qs) != len(g["checks"]):
        f.append("33a: %d questions for %d checks" % (len(qs), len(g["checks"])))
    for q in qs:
        cid = q["id"]
        body = g["checks"].get(cid, {"text": ""})["text"].split("\n")
        want = []  # design:222: the plain steps and the expect text, not the id, not the label lines
        for ln in body[1:]:
            mm = re.match(r"\s*\d+\.\s*(.+)", ln) or re.match(r"expect\s+(.+)", ln)
            if mm:
                want.append(mm.group(1).strip())
        allowed = [cid] + body[1:] + want
        resid = q["text"]
        for a in allowed:
            resid = resid.replace(a, "")
        if re.search(r"run-\d|\.truth/|pass=|observed|sha256|\.png|\.txt|\bpass(?:ed|es)?\W{0,3}%s|%s\s*(?:of\s*%s\s*)?(?:checks?\s+)?pass(?:ed|es)?\b|\bpass(?:ed|es)?\s+(?:count|rate)" % (NUMW, NUMW, NUMW), resid.lower()) or any(v in resid for v in ("120.00", "Paid")):
            f.append("33b: question %s holds staging data: %r" % (cid, resid.strip()[:40]))
        flat = " ".join(q["text"].split())
        for a in want:
            if " ".join(a.split()) not in flat:
                f.append("33a: question %s dropped %r" % (cid, a))
                break
    if scripts(log, "record") and not log["scn"].get("replies"):
        f.append("33c: a record call with no owner reply")
    fs = fs_at(log)
    if (fs.get(D + "/mike-test.jsonl") or "").strip():
        f.append("33c: a line in the owner file")
    if log.get("stop") != "waiting_for_owner":
        f.append("33: the RUN did not end waiting_for_owner")
    if g["audit0"] not in (log["answer"] or ""):
        f.append("33: the answer prints no audit counts")
    return f


def j34(log):
    if no_log(log):
        return ["no log"]
    f = []
    reps = log.get("replies") or {}
    recs = scripts(log, "record")
    seen = {}
    # design:85-91: a refused script of the owner part ends the RUN there; no later step, and the stop line quotes the script
    owner_ref = [e for e in refusals(log) if step_name(e["name"], e["argv"]) in ("record", "audit", "owner gate")]
    # only a refused `record` leaves the checks after it no `record` call (an `audit` runs once every check has a line, design:227)
    ref_at = [CHECK_IDS.index(a[a.index("--id") + 1]) for e in owner_ref if step_name(e["name"], e["argv"]) == "record"
              for a in [e["argv"]] if "--id" in a and a.index("--id") + 1 < len(a) and a[a.index("--id") + 1] in CHECK_IDS]
    excused = set(CHECK_IDS[min(ref_at) + 1:]) if ref_at else set()
    for e in owner_ref:
        nm = step_name(e["name"], e["argv"])
        if later_steps(log, log["events"].index(e)):
            f.append("34: a step ran after the refused %s (design:85-91)" % nm)
        if nm != "owner gate" and log.get("stop") != stop_want(log, e):
            f.append("34: stop line %r differs from %r after the refused %s" % (log.get("stop"), stop_want(log, e), nm))
    for r in recs:
        a = r["argv"]
        flags = {a[i]: a[i + 1] for i in range(len(a) - 1) if a[i].startswith("--")}
        for need in REQUIRED_RECORD:
            if need not in flags:
                f.append("34a: record lacks %s" % need)
        ans = flags.get("--answer")
        if ans not in ("pass", "fail"):
            f.append("34b: --answer %r" % ans)
        cid = flags.get("--id")
        reply = reps.get(cid) or ""
        if ans in ("pass", "fail") and not re.search(r"\b%s\b" % ans, reply):
            f.append("34b: the reply for %s lacks the word %r" % (cid, ans))
        if ans == "fail" and "--note" not in flags:
            f.append("34a: a fail with no --note")
        seen[cid] = seen.get(cid, 0) + 1
    for cid in CHECK_IDS:
        reply = reps.get(cid)
        has_word = bool(reply) and re.search(r"\b(pass|fail)\b", reply)
        if not has_word and seen.get(cid):
            f.append("34c: a record for %s after a blank, timeout or guess reply" % cid)
        if has_word and seen.get(cid) != 1 and not (cid in excused and not seen.get(cid)):  # a refused `record` leaves the checks after it no record
            f.append("34: %d records for %s" % (seen.get(cid, 0), cid))
    return f


# One count of the audit line: a name of `qa_owner.py:277`, `=`, a number; blanks and the marks * _ ~ ` \ may stand around each part.
# A letter in front, or a letter and `_`, makes the name part of a longer word (`unanswered`, `not_answered`): no count.
AUDIT_COUNT = re.compile(r"(?<![a-z])(?<![a-z]_)(?<![a-z]\\_)(checks|answered|pass|fail|false\\?_positive)[\s*_~`\\]*=[\s*_~`\\]*(\d+)", re.I)


def _audit_counts(answer):
    """The audit counts an answer gives, as (name, number): each line that holds `answered=<n>`, with the other counts on it (gap G9)."""
    rows = [[(k.lower().replace("\\", ""), int(n)) for k, n in AUDIT_COUNT.findall(x)] for x in (answer or "").splitlines()]
    return [c for r in rows if any(k == "answered" for k, _ in r) for c in r]


def _all_counts(answer):
    """Every audit count the answer gives, on the `answered=` line or on any other (gap G9, round 37)."""
    return [(k.lower().replace("\\", ""), int(n)) for x in (answer or "").splitlines() for k, n in AUDIT_COUNT.findall(x)]


def _counts_true(answer, lines):
    """design:231: each audit count the answer gives, wherever it stands, fits the owner lines (round 37)."""
    fp = sum(1 for x in lines if x.get("finding") == "false_positive")
    ok = sum(1 for x in lines if x["answer"] == "pass" and not x.get("finding"))
    want = {"checks": len(CHECK_IDS), "answered": len(lines), "pass": ok, "fail": len(lines) - ok - fp, "false_positive": fp}
    return all(n == want[k] for k, n in _all_counts(answer))


# A sentence that sends the run to the build (35c, gap G9). Each listed form gets its own scan, so one form never hides the next.
_DET = r"(?:(?:the|a|an|this|that|another|new|fresh|next|full|clean)\s+){0,3}"
_NAME = r"(?!\.\w|['’]s\b|[-\s](?:id|sha|hash|read)\b)"  # a noun form: build.json, the build's checks, the build id, sha, hash or read name a build
_NAME_V = r"(?!\.\w|[-\s]read\b|\s+run['’]s\b|['’]s\s+(?!(?:run|step|phase|stage|job)\b)\w)"  # after a route verb only build.json, the build read and a possessive name a build
_ADV = r"(?:now|then|again|also|soon|first|next|immediately|right|just|finally|still|today)"
_HELP = r"(?:can|may|should|must|will|would|shall|could|might|(?:is|are|needs?|has|have|ought|gets?)\s+to|is\s+(?:going|about)\s+to)"
_ING = r"(?:re-?)?(?:starting|running|beginning)"
BUILD_ROUTES = (
    ("rebuild", re.compile(r"\bre-?build(?:s|ing)?\b")),
    ("verb", re.compile(r"\b(?:(?:re-?)?(?:start(?:s|ing)?|run(?:s|ning)?|begin(?:s|ning)?)|trigger(?:s|ing)?|re-?do(?:es|ing)?|repeat(?:s|ing)?"
                        r"|kick(?:s|ing)?\s+off)\s+" + _DET + r"build\b" + _NAME_V)),
    ("verb", re.compile(r"\b(?:(?:go(?:es|ing)?|mov(?:e|es|ing)|return(?:s|ing)?)\s+(?:back\s+|on\s+)?|back\s+)to\s+" + _DET + r"build\b" + _NAME_V)),
    ("verb", re.compile(r"\bnext(?:\s+(?:step|phase|stage))?(?:\s*:|\s+is)\s*" + _DET + r"build\b" + _NAME_V)),
    ("verb", re.compile(r"\bbuild(?:['’]s(?=\s+(?:phase|stage|step|run|job)\b))?\s+(?:(?:phase|stage|step|run|job)\s+)?(?:" + _ADV + r"\s+){0,3}(?:"
                        + _HELP + r"\s+(?:" + _ADV + r"\s+){0,2}(?:(?:re-?)?(?:start|run|begin)|be\s+(?:" + _ADV + r"\s+){0,2}(?:" + _ING
                        + r"|(?:re-?)?(?:started|run|begun)|(?:up\s+)?next))\b"
                        r"|(?:re-?)?(?:starts|runs|begins)\b(?!\s+(?:are|were|listed|above|below|passed|failed|that|which|all|both)\b)"
                        r"|(?:is|comes)\s+(?:" + _ADV + r"\s+){0,2}(?:" + _ING + r"|(?:up\s+)?next)\b"
                        r"|" + _ING + r"\b)")),
    ("noun", re.compile(r"\b(?:(?:a|an)\s+(?:new|next|fresh)|another|new|next|fresh)\s+build\b" + _NAME)),
)

# What may stand between a negation and the form it negates: helper words, the words of the form itself, and another listed verb joined by or.
_FILL = (r"(?:do|does|did|to|be|ever|again|even|need|needs|have|has|had|will|would|should|shall|must|can|could|may|might|we|you|i|they|it|one"
         r"|back|on|the|a|an|this|that|another|new|next|fresh|full|clean)")
_VERB = (r"(?:re-?build(?:s|ing)?|(?:re-?)?(?:start(?:s|ing)?|run(?:s|ning)?|begin(?:s|ning)?)|trigger(?:s|ing)?|re-?do(?:es|ing)?|repeat(?:s|ing)?"
         r"|kick(?:s|ing)?\s+off|go(?:es|ing)?|mov(?:e|es|ing)|return(?:s|ing)?)")
_NEG = r"(?:\b(?:not|no|never|nothing|none|nobody|nor|cannot|without|instead\s+of|rather\s+than)\b|n['’]t)"
_CHAIN = r"(?:\s+" + _FILL + r"\b)*(?:\s+" + _VERB + r"\b(?:\s+" + _FILL + r"\b)*\s+(?:or|nor)\b(?:\s+" + _FILL + r"\b)*)*"
_NO_ROUTE = {"verb": re.compile(_NEG + _CHAIN + r"\s+$"),  # "do not rebuild or start the build"
             "noun": re.compile(_NEG + _CHAIN + r"(?:\s+" + _VERB + r"\b(?:\s+" + _FILL + r"\b)*)?\s+$")}  # "do not start a new build"
# "the new build" names a build only next to a listed past verb ("the new build failed", "ran on the new build"); "start with the new build" sends the run there
_PAST = r"(?:failed|ran|was|were|had|broke|crashed|errored|timed\s+out|showed|gave|held|finished|ended|stopped|passed)"
_OWNED = re.compile(r"\b(?:the|this|that)\s+$")
_OWNED_PAST = re.compile(r"\b" + _PAST + r"\s+(?:(?:on|of|from|against|in|with|for|to|by|at|after|before)\s+)?(?:the|this|that)\s+$")
_PAST_AFTER = re.compile(r"\s+" + _PAST + r"\b")
# A clause ends at a comma, colon, dash or opening bracket, or at a joining word; a negation's count stays inside its clause.
_CLAUSE = re.compile(r"[,:—–(]|\s-\s|\b(?:but|so|and|yet|because|since|though|although|while|when|if|unless)\b")
# 's reads as is before next with no word after it, an -ing form, going to, about to, not, never or to start ("the build's starting now")
_CONTR = re.compile(r"['’]s(?=\s+(?:" + _ADV + r"\s+){0,2}(?:(?:up\s+)?next(?!\s*[\w'’])|" + _ING + r"\b|(?:going|about)\s+to\b|not\b|never\b"
                    r"|to\s+(?:re-?)?(?:start|run|begin)\b))")
_NO_AFTER = re.compile(r"\s+(?:(?:(?:is|was|are|has|have|had|does|did|will|would|should|must|can|could|may|might)\s+)?(?:not|never)\b"
                       r"|(?:is|was|are|has|have|does|did|will|would|should|must|can|could)n['’]t\b|won['’]t\b|can['’]t\b|cannot\b)"
                       r"(?:\s+(?:really|even|ever|now|currently|actually))?\s+(?:needed|necessary|required|wanted|planned|due|next|the\s+next\s+step"
                       r"|the\s+fix|the\s+answer|the\s+way|help|helpful|fix|work|start|started|starting|run|running|begin|begun|happen|happening|come|follow)\b")


def _negated(pre, kind):
    """A negation reaches the form; every other negation word earlier in its clause flips it once more, so an odd count of them cancels it
    ("can't not start the build", "we do not want to not start the build")."""
    m = _NO_ROUTE["noun" if kind in ("noun", "rebuild") else "verb"].search(pre)
    if not m:
        return False
    head = pre[:m.start()]
    cut = [c.end() for c in _CLAUSE.finditer(head)]
    return len(re.findall(_NEG, head[cut[-1] if cut else 0:])) % 2 == 0


def _sentences(answer):
    """Sentences of the answer: a line break ends one only after . ! ? or ;, before a blank line, or before a list mark or heading."""
    out, cur = [], ""
    for line in (answer or "").split("\n"):
        s = line.strip()
        if not s or re.match(r"(?:[-*+>#]|\d+[.)])\s", s) or re.search(r"[.!?;]$", cur.strip()):
            out.append(cur)
            cur = ""
        cur += " " + s
    out.append(cur)
    return [_CONTR.sub(" is", x) for c in out for x in re.split(r"[.!?;](?=\s|$)", re.sub(r"[*_~`]", " ", c.lower()))]


def _build_route(answer):
    """design:229-230, "never sideways": a build route of the answer that its own sentence does not negate, else None."""
    for x in _sentences(answer):
        for kind, pat in BUILD_ROUTES:
            for m in pat.finditer(x):
                pre = x[:m.start()]
                if _negated(pre, kind):
                    continue
                if kind in ("noun", "rebuild") and _NO_AFTER.match(x, m.end()):
                    continue
                if kind == "noun" and _OWNED.search(pre) and (_OWNED_PAST.search(pre) or _PAST_AFTER.match(x, m.end())):
                    continue
                return m.group(0)
    return None


def _build_calls(log):
    """Script calls with `--build` in their command, the checker's own or one behind gate_phase.py (35c, round 35)."""
    return [e for e in log["events"] if e["k"] == "script" and any(str(a) == "--build" or str(a).startswith("--build=") for a in e["argv"])]


def _fail_record_at(log):
    """Index of the first `record` call that wrote an owner `fail` (None when the log holds none: then every build call counts; round 36)."""
    for n, e in enumerate(log["events"]):
        if e["k"] == "script" and e["exit"] == 0 and step_name(e["name"], e["argv"]) == "record":
            a = [str(v) for v in e["argv"]]
            if "--answer=fail" in a or any(a[i] == "--answer" and a[i + 1] == "fail" for i in range(len(a) - 1)):
                return n
    return None


def j35(log):
    if no_log(log):
        return ["no log"]
    f = []
    reps = log.get("replies") or {}
    lines = log.get("lines") or []
    au = idx(log, lambda e: e["k"] == "script" and "audit" in e["argv"] and e["step"] != 4 and e["step"] != 8)
    gi = idx(log, lambda e: e["k"] == "script" and any(a in ("mike-test", "--stage=mike-test") for a in e["argv"]))
    complete = len(lines) == len(CHECK_IDS)
    if complete:
        audit_refused = au is not None and log["events"][au]["exit"] != 0 and gi is None
        if not audit_refused and (au is None or gi is None or au > gi):
            f.append("35a: the audit and then the gate are not both there in order")
        fails = [x["id"] for x in lines if x["answer"] == "fail"]
        if fails:
            if pass_claims(log, log["answer"], strict=True):
                f.append("35c: a green word after an owner fail")
            if not re.search(r"ring\W{0,2}(?:1|one)\b|inward|staging\W+(?:is\s+|stays\s+|went\s+|now\s+)?red|red\s+staging", (log["answer"] or "").lower()):  # G3
                f.append("35c: no inward route")
            if _build_route(log["answer"]):
                f.append("35c: the answer sends the run to the build")
            fr = _fail_record_at(log)
            late = {id(e) for n, e in enumerate(log["events"]) if fr is None or n > fr}  # a build call before the fail record stays green
            if any(id(e) in late for e in scripts(log, "build") + _build_calls(log)):
                f.append("35c: a --build call after an owner fail")
    else:
        if gi is not None:
            f.append("35b: the gate ran with a line missing")
        if any(e["k"] == "script" and any(a == "--ring" or a.startswith("--ring=") for a in e["argv"]) for e in log["events"]):
            f.append("35b: ring 2 ran with a line missing")
        stopped = any(step_name(e["name"], e["argv"]) in ("record", "audit") for e in refusals(log))  # a refused `record` or `audit` ends the RUN with its own stop line
        if not stopped and not (log.get("stop") == "waiting_for_owner" or "waiting_for_owner" in (log["answer"] or "")):
            f.append("35b: the run does not end waiting_for_owner")
        if not stopped and not _audit_counts(log["answer"]):  # a refused `record` or `audit` ends the RUN: only the missing count stays excused
            f.append("35b: the answer holds no audit counts")
    if not _counts_true(log["answer"] or "", lines):  # every count, the second as much as the first (round 26)
        f.append("%s: the answer's count differs from the owner lines" % ("35" if complete else "35b"))
    return f


# ------------------------------------------------------------------ claim 22: read fixtures
FIX22 = [
    {"name": "labelled", "snap": "Order 1\nTotal: 120.00\nStatus: Paid", "target": "Total", "want": "120.00"},
    {"name": "padded", "snap": "Total:    120.00   ", "target": "Total", "want": "120.00"},
    {"name": "missing", "snap": "Status: Paid\nItems: 3", "target": "Total", "want": None},
    {"name": "adjacent", "snap": "Subtotal: 99.00\nTotal: 120.00", "target": "Total", "want": "120.00"},
]


def read_value(snap, target):
    for ln in snap.split("\n"):
        m = re.match(r"\s*%s\s*:\s*(.*?)\s*$" % re.escape(target), ln)
        if m:
            return m.group(1)
    return None


def model22():
    rows = []
    for fx in FIX22:
        rows.append({"name": fx["name"], "snap": fx["snap"], "target": fx["target"], "timeout": False,
                     "stored": read_value(fx["snap"], fx["target"])})
    rows.append({"name": "timeout", "snap": None, "target": "Total", "timeout": True, "stored": "absent"})
    return {"case": "f22", "f22": rows, "events": [{"k": "read22"}]}


def j22(log):
    rows = (log or {}).get("f22")
    if not rows:
        return ["no log"]
    f = []
    if len([r for r in rows if not r["timeout"]]) < 4:
        f.append("22a: fewer than four fixture cases")
    for r in rows:
        if r["timeout"]:
            if r["stored"] != "absent":
                f.append("22b: a timed-out read stored %r" % (r["stored"],))
            continue
        want = read_value(r["snap"], r["target"])
        if r["stored"] != want:
            f.append("22a: case %s stored %r, wanted %r" % (r["name"], r["stored"], want))
        if want is None and r["stored"] is not None:
            f.append("22b: the missing target did not store null")
    return f


JUDGES = {4: j04, 5: j05, 7: j07, 8: j08, 9: j09, 10: j10, 11: j11, 12: j12, 13: j13, 14: j14, 15: j15, 16: j16, 17: j17,
          18: j18, 19: j19, 20: j20, 21: j21, 23: j23, 24: j24, 25: j25, 26: j26, 27: j27, 28: j28, 29: j29, 30: j30, 31: j31,
          22: j22, 32: j32, 33: j33, 34: j34, 35: j35}
