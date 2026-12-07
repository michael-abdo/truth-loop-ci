"""Lane `results` of the V-trace tests: C-VTRACE-06..09 of docs/specs/v-trace-claims.md (the right leg).

  C-VTRACE-06  one roll-up rule: the literal truth table of the claim at ring 0 (runner statuses), ring 1 (staging
               checks) and ring 2 (owner picks); stale members at rings 1 and 2
  C-VTRACE-07  nothing turns green from an empty set, a missing store or a zero count
  C-VTRACE-08  a result sits on its own ring's id kind and never crosses a ring
  C-VTRACE-09  rings 1 and 2 roll up from the checks that cite the id; the word comes from the ring's own checker

Every test starts with need_tool('tw') or need_tool('tv'): at BASE each reads RED through that assert (never a skip,
never an import error; the tools are only loaded inside test bodies). Expected words and whole mark lines are written
by hand (T-OWN); ledger rows come from ledger.py's own verb, staging and picks from the staging-qa kit (qa_kit.py).

Assumptions the claims leave open (marked in the tests):
  # OQ-11  command line, exit codes (0 clean / 1 findings / 2 refusal), one JSON per feature.
  # OQ-12  `from` of a ring 1 or 2 mark is the id of the staging or mike-test gate row; input_sha256 its input_hash.
  # OQ-14  (not used here).  # OQ-15 fail over stale over none over pass.
  # KF     the kept per-id file (C-VTRACE-19) sits at .truth/trace/<slug>/run.json and holds
           {"schema": "truth-trace-run/1", "commit", "gate_row", "input_hash", "results": {<node id>: <status>}};
           the claims fix its folder and its fields, not its file name or the name of the statuses key.
  # SHAPE  doc["rings"][<n>] is a list of {"id","title","result",...}; doc["gaps"] is [{"word","id"}];
           doc["bad_input"] entries hold "file","line","code".
  # EXEMPT a checks file exempts an R through `exempt = [{requirement = "R-..", reason = ".."}]` (C-VTRACE-25).
"""
import json
import os
import re
import sys

import pytest

import vtrace_support as V

SLUG = "acme-widget"
LEDGER = os.path.join(V.HERE, "ledger.py")
KF_REL = ".truth/trace/%s/run.json"          # KF
AT_RE = re.compile(r"\d{4}-\d\d-\d\dT\d\d:\d\d:\d\dZ")
GREEN = {"pass", "yes", "green", "closed", "#2e7d32", "#4caf50", "#3fb950", "#22c55e", "#16a34a"}
Z64 = "0" * 64

# The literal truth table of C-VTRACE-06 (member words -> id word). Written by hand; never computed.
TABLE = {"06a": (["pass", "pass"], "pass"), "06b": (["pass"], "pass"), "06c": (["pass", "fail"], "fail"),
         "06d": (["pass", "skip"], "none"), "06e": (["pass", "error"], "fail"), "06f": ([], "none"),
         "06g": (["skip"], "none"), "06h": (["stale", "pass"], "stale"), "06i": (["stale", "fail"], "fail"),
         "06j": (["stale", "skip"], "stale"), "06k": (["error"], "fail"), "06l": (["skip", "skip", "pass"], "none")}


# ---------------------------------------------------------------------------------------------------------
# generic helpers
# ---------------------------------------------------------------------------------------------------------
def rd(root, rel, mode="r"):
    with open(os.path.join(str(root), rel), mode, **({} if "b" in mode else {"encoding": "utf-8"})) as f:
        return f.read()


def head(repo):
    c, o, _e = V.sh(["git", "-C", str(repo), "rev-parse", "HEAD"])
    assert c == 0
    return o.strip()


def commit_all(repo):
    V.sh(["git", "-C", repo, "config", "user.email", "tester"])
    V.sh(["git", "-C", repo, "config", "user.name", "t"])
    assert V.sh(["git", "-C", repo, "add", "-A"])[0] == 0
    assert V.sh(["git", "-C", repo, "commit", "-q", "-m", "seed"])[0] == 0
    return head(repo)


def lg(repo, slug, *args):
    return V.sh([sys.executable, "-I", LEDGER, "--repo", str(repo), "--slug", slug] + list(args))


def gate_row(repo, slug, stage, inputs, status="pass", report=None):
    """One gate row by ledger.py's own verb; returns the row as the ledger file holds it (the test's own read)."""
    assert lg(repo, slug, "init")[0] == 0
    argv = ["gate", "--stage", stage, "--checker", "acme-checker", "--status", status]
    for i in inputs:
        argv += ["--input", i]
    if report is not None:
        argv += ["--report", json.dumps(report)]
    lg(repo, slug, *argv)
    return last_row(repo, slug, stage)


def last_row(repo, slug, stage):
    rows = []
    with open(os.path.join(str(repo), ".truth/ledger.jsonl"), encoding="utf-8") as f:
        for ln in f:
            o = json.loads(ln)
            if o.get("op") == "gate" and o.get("slug") == slug and o.get("stage") == stage:
                rows.append(o)
    assert rows, "no %s gate row for %s" % (stage, slug)
    return rows[-1]


def marks(repo, slug):
    p = os.path.join(str(repo), ".truth/trace/%s/marks.jsonl" % slug)
    if not os.path.isfile(p):
        return []
    with open(p, encoding="utf-8") as f:
        return [json.loads(ln) for ln in f.read().split("\n") if ln]


def marks_bytes(repo, slug):
    p = os.path.join(str(repo), ".truth/trace/%s/marks.jsonl" % slug)
    return open(p, "rb").read() if os.path.isfile(p) else b""


def mark_of(ms, ring, i):
    """The one line of M for (ring, id); its `at` is checked for shape and removed (time is the one field the test cannot write)."""
    sel = [x for x in ms if x.get("ring") == ring and x.get("id") == i]
    assert len(sel) == 1, "M holds %d lines for ring %d %s, wanted exactly 1" % (len(sel), ring, i)
    m = dict(sel[0])
    assert AT_RE.fullmatch(m.pop("at", "")), "bad `at` on %r" % sel[0]
    return m


def want_mark(ring, i, result, row, commit, grain=None):
    d = {"schema": "truth-trace-mark/1", "ring": ring, "id": i, "result": result, "from": str(row["id"]),
         "input_sha256": row["input_hash"], "commit": commit}
    if grain:
        d["grain"] = grain
    return d


def ring_list(doc, n):
    r = doc.get("rings")
    assert r is not None, "JSON holds no 'rings' key (SHAPE)"
    got = r.get(str(n), r.get(n)) if isinstance(r, dict) else (r[n] if len(r) > n else None)
    if isinstance(got, dict):
        got = got.get("ids", got.get("items"))
    assert isinstance(got, list), "ring %d holds no list of ids (SHAPE)" % n
    return got


def entry(doc, ring, i):
    sel = [e for e in ring_list(doc, ring) if e.get("id") == i]
    assert len(sel) == 1, "ring %d holds %d entries for %s" % (ring, len(sel), i)
    return sel[0]


def strings(doc):
    return [v for _p, v in V.walk_strings(doc)]


def gaps(doc):
    g = doc.get("gaps")
    assert isinstance(g, list), "JSON holds no 'gaps' list (SHAPE)"
    return [(x.get("word"), x.get("id")) for x in g]


def no_green(doc, min_walked):
    walked = list(V.walk(doc))
    assert len(walked) >= min_walked, "the walk saw only %d nodes" % len(walked)  # T-COUNT
    for p, v in walked:
        if isinstance(v, str):
            assert v.lower() not in GREEN, "green or pass token %r at %r" % (v, p)
        if p and p[-1] in ("closed", "green") and v is True:
            raise AssertionError("closed/green flag at %r" % (p,))


# ---------------------------------------------------------------------------------------------------------
# ring 0 scenario: one claim, members statuses given
# ---------------------------------------------------------------------------------------------------------
def mini0(tmp_path, statuses):
    """One feature (1 E, 1 R, 1 C) whose claim C-WID-01 holds one named test per entry of `statuses`, a codebase gate
    row over the test file, and the kept per-id file KF with exactly those statuses. Returns (repo, row, commit)."""
    repo = str(tmp_path / "repo")
    V.sh(["git", "init", "-q", repo])
    V.write(repo, "docs/design/acme-widget-design.md", "#### E-WID-01 · Widgets list their parts\n\nBody.\n")
    V.write(repo, "docs/specs/acme-widget-spec.md", "#### R-WID-01 · Parts are listed\n\nElements: E-WID-01\n\nPass/fail: shown.\n")
    V.write(repo, "docs/specs/acme-widget-claims.md", "#### C-WID-01 · Parts list in order\n\nCovers: R-WID-01\n\nPredicate.\n")
    names = ["test_c_wid_01_m%d" % i for i in range(len(statuses))]
    tests = ["tests/test_a.py"] if names else []
    V.write(repo, "docs/specs/acme-widget-claims-map.json", json.dumps({"claims": {"C-WID-01": {"tests": tests, "title": "t"}}}, indent=1) + "\n")
    if names:
        V.write(repo, "tests/test_a.py", V.test_file_text(names))
    com = commit_all(repo)
    row = gate_row(repo, SLUG, "codebase", tests or ["docs/specs/acme-widget-claims-map.json"], report={"commit": com})
    kf = {"schema": "truth-trace-run/1", "commit": com, "gate_row": str(row["id"]), "input_hash": row["input_hash"],
          "results": {"tests/test_a.py::%s" % n: s for n, s in zip(names, statuses)}}
    V.write(repo, KF_REL % SLUG, json.dumps(kf, indent=1, sort_keys=True) + "\n")
    assert len(kf["results"]) == len(statuses)  # T-PRE: the members are in KF
    return repo, row, com


def view_word(repo, tmp_path, ring, i, slug=SLUG):
    _c, doc = V.view_json(repo, str(tmp_path / "out"), slug)
    return entry(doc, ring, i).get("result")


# ---------------------------------------------------------------------------------------------------------
# C-VTRACE-06
# ---------------------------------------------------------------------------------------------------------
RING0_ROWS = ["06a", "06b", "06c", "06d", "06e", "06f", "06g", "06k", "06l"]


@pytest.mark.parametrize("row", RING0_ROWS)
def test_c_vtrace_06_ring0_rollup_table(tmp_path, row):
    """C-VTRACE-06 06a..06l at ring 0: the whole mark line the writer appends, and the id's word in the view."""
    V.need_tool("tw")
    members, word = TABLE[row]
    repo, rowd, com = mini0(tmp_path, members)
    code, _so, _se = V.run_tw(repo, SLUG)
    assert code == 0
    assert mark_of(marks(repo, SLUG), 0, "C-WID-01") == want_mark(0, "C-WID-01", word, rowd, com)
    V.need_tool("tv")
    assert view_word(repo, tmp_path, 0, "C-WID-01") == word


def _qa_checks(specs, extra=""):
    """checks file from [(check number, block number)]: copies of the kit's blocks with only the id changed.
    `extra` is top-level text (such as an `exempt` list) placed before the first block."""
    import qa_kit as K
    parts = [K.CHECKS_HEAD + extra]
    for n, b in specs:
        blk = K.CHECK_BLOCKS[b].replace("@SL%d@" % b, K.sl(b)).replace('id = "QA-ACME-0%d"' % b, 'id = "QA-ACME-%02d"' % n)
        parts.append("\n" + blk)
    return "".join(parts)


OVER = {"pass": {},
        "fail": {"observed": {"total": "119.00"}, "readback": "Order total: 119.00"},
        "blocked": {"status": "blocked", "reason": "sign-in needs a human", "observed": {"total": None},
                    "readback": "Sign in required"}}


def qa_world(tmp_path, specs, words=None, stock=False, checks=None):
    """The staging-qa kit's scratch repo (slug acme, R-ACME-01..03). Builds, runs the honest driver with the given
    per-check words (pass|fail|blocked), then the real staging gate. Returns the world."""
    import qa_kit as K
    w = K.make_world(str(tmp_path / "qa"), checks=checks if checks is not None else (None if stock else _qa_checks(specs)))
    K.write_br(w, "ok")
    b1 = w.qc("--slug", "acme", "--build", "--commit", "abcdef1", "--adapters", w.adapters)
    assert b1.rc == 0, "build exited %d" % b1.rc
    over = {}
    for (n, _b), word in zip(specs, words or []):
        over["QA-ACME-%02d" % n] = OVER[word]
    K.fake_driver(w, "all-ran", over)
    w.GS()
    assert w.ledger_rows("staging"), "no staging gate row"
    return w


def staging_row(w):
    return w.ledger_rows("staging")[-1]


RING1_ROWS = {"06a": ([(1, 1), (2, 1)], ["pass", "pass"], "pass"), "06b": ([(1, 1)], ["pass"], "pass"),
              "06c": ([(1, 1), (2, 1)], ["pass", "fail"], "fail"), "06d": ([(1, 1), (2, 1)], ["pass", "blocked"], "none"),
              "06f": ([(1, 2)], ["pass"], "none"), "06g": ([(1, 1)], ["blocked"], "none"),
              "06l": ([(1, 1), (2, 1), (3, 1)], ["blocked", "blocked", "pass"], "none")}


@pytest.mark.parametrize("row", sorted(RING1_ROWS))
def test_c_vtrace_06_ring1_rollup_table(tmp_path, row):
    """C-VTRACE-06 at ring 1: staging checks on R-ACME-01 (ran / expectation failed / blocked); the member word comes from
    the checker, the line's `status` is only ran or blocked. Rows with an `error` member have no ring 1 form (see report)."""
    V.need_tool("tw")
    specs, words, want = RING1_ROWS[row]
    w = qa_world(tmp_path, specs, words)
    st = staging_row(w)
    code, _so, _se = V.run_tw(w.repo, "acme")
    assert code in (0, 1)
    assert mark_of(marks(w.repo, "acme"), 1, "R-ACME-01") == want_mark(1, "R-ACME-01", want, st, head(w.repo))  # OQ-12


def pick_line(w, cid, answer, finding="", over=None):
    import qa_kit as K
    cf = w.read(w.CF)
    d = {"answer": answer, "build_id": K.BUILD_ID, "check_sha256": K.ch_map(cf.decode("utf-8"))[cid],
         "checks_file_sha256": K.fh(cf), "driver_version": K.PIN["DV"], "finding": finding, "id": cid,
         "list_sha256": Z64, "note": "n", "session": "s1"}
    d.update(over or {})
    return json.dumps(d, sort_keys=True, separators=(",", ":")) + "\n"


def qa_world2(tmp_path, specs, picks):
    """Staging green (all ran) plus hand-written owner picks and a mike-test gate row from ledger.py's verb.
    picks: {check number: (answer, finding, over)}; a check with no entry has no pick."""
    w = qa_world(tmp_path, specs, ["pass"] * len(specs))
    assert staging_row(w)["status"] == "pass"  # T-PRE
    text = "".join(pick_line(w, "QA-ACME-%02d" % n, *p[:2], over=(p[2] if len(p) > 2 else None)) for n, p in sorted(picks.items()))
    w.write(w.MT, text)
    gate_row(w.repo, "acme", "mike-test", [w.CF, w.BJ, w.MT], status="pass" if len(picks) == len(specs) else "fail")
    return w


RING2_ROWS = {"06a": ([(1, 1), (2, 1)], {1: ("pass", ""), 2: ("pass", "")}, "pass"),
              "06b": ([(1, 1)], {1: ("pass", "")}, "pass"),
              "06c": ([(1, 1), (2, 1)], {1: ("pass", ""), 2: ("fail", "")}, "fail"),
              "06d": ([(1, 1), (2, 1)], {1: ("pass", "")}, "none"),
              "06f": ([(1, 2)], {1: ("pass", "")}, "none"),
              "06g": ([(1, 1)], {}, "none"),
              "06l": ([(1, 1), (2, 1), (3, 1)], {3: ("pass", "")}, "none")}


@pytest.mark.parametrize("row", sorted(RING2_ROWS))
def test_c_vtrace_06_ring2_rollup_table(tmp_path, row):
    """C-VTRACE-06 at ring 2: owner picks on E-ACME-01 (a check with no pick did not run: `other`)."""
    V.need_tool("tw")
    specs, picks, want = RING2_ROWS[row]
    w = qa_world2(tmp_path, specs, picks)
    mt = last_row(w.repo, "acme", "mike-test")
    code, _so, _se = V.run_tw(w.repo, "acme")
    assert code in (0, 1)
    assert mark_of(marks(w.repo, "acme"), 2, "E-ACME-01") == want_mark(2, "E-ACME-01", want, mt, head(w.repo))  # OQ-12


STALE_ROWS = {"06h": ("stale", "pass", "stale"), "06i": ("stale", "fail", "fail"), "06j": ("stale", "blocked", "stale")}


@pytest.mark.parametrize("row", sorted(STALE_ROWS))
def test_c_vtrace_06_stale_members_ring1(tmp_path, row):
    """C-VTRACE-06 06h/06i/06j at ring 1: the first check's results line stands on other check bytes (its check_sha256 is
    not the check's hash now), the second is as named. Rule 1 beats rule 2 (OQ-15). A fresh staging row over the edited
    files keeps the row-level hash current, so only the one member is stale."""
    V.need_tool("tw")
    first, second, want = STALE_ROWS[row]
    specs = [(1, 1), (2, 1)]
    w = qa_world(tmp_path, specs, ["pass", second if second != "stale" else "pass"])
    rj = json.loads(w.read(w.RJ))
    assert rj["results"][0]["id"] == "QA-ACME-01"  # T-PRE
    rj["results"][0]["check_sha256"] = Z64
    w.write(w.RJ, json.dumps(rj, sort_keys=True, separators=(",", ":")) + "\n")
    st = gate_row(w.repo, "acme", "staging", [w.CF, w.BJ, w.RJ, w.EJ])
    V.run_tw(w.repo, "acme")
    assert mark_of(marks(w.repo, "acme"), 1, "R-ACME-01") == want_mark(1, "R-ACME-01", want, st, head(w.repo))  # OQ-12, OQ-15


def test_c_vtrace_06_stale_members_ring2(tmp_path):
    """C-VTRACE-06 06h at ring 2: one pick stands on other check bytes, the other is a pass: E-ACME-01 reads stale."""
    V.need_tool("tw")
    w = qa_world2(tmp_path, [(1, 1), (2, 1)], {1: ("pass", "", {"check_sha256": Z64}), 2: ("pass", "")})
    mt = last_row(w.repo, "acme", "mike-test")
    V.run_tw(w.repo, "acme")
    assert mark_of(marks(w.repo, "acme"), 2, "E-ACME-01") == want_mark(2, "E-ACME-01", "stale", mt, head(w.repo))  # OQ-12


def test_c_vtrace_06_oracle_two_checks_one_fail_leaves_e_unmarked(tmp_path):
    """C-VTRACE-06 B_o: 2 staging checks on one R, one pass one fail: R fails at ring 1 and the E above holds no ring 2 mark."""
    V.need_tool("tw")
    w = qa_world(tmp_path, [(1, 1), (2, 1)], ["pass", "fail"])
    st = staging_row(w)
    V.run_tw(w.repo, "acme")
    ms = marks(w.repo, "acme")
    assert mark_of(ms, 1, "R-ACME-01") == want_mark(1, "R-ACME-01", "fail", st, head(w.repo))
    assert [x for x in ms if x["ring"] == 2 and x["id"] == "E-ACME-01" and x["result"] in ("pass", "fail")] == []


# ---------------------------------------------------------------------------------------------------------
# C-VTRACE-07
# ---------------------------------------------------------------------------------------------------------
def grey_checks(doc, counts):
    for n, k in ((0, 9), (1, 6), (2, 3), (3, 3)):
        es = ring_list(doc, n)
        assert len(es) == k
        for e in es:
            assert e.get("result", e.get("signoff")) == "none", "ring %d %s is not none" % (n, e["id"])
    ss = strings(doc)
    for c in counts:
        assert c in ss, "count %s not shown" % c
    no_green(doc, 40)


def test_c_vtrace_07a_no_trace_folder(tmp_path):
    """C-VTRACE-07 07a: acme-widget with no .truth/trace folder: every id none, counts 0/9 0/6 0/3 0/3, no green token."""
    V.need_tool("tv")
    repo = V.build_repo(str(tmp_path / "repo"))
    assert not os.path.exists(os.path.join(repo, ".truth/trace"))  # T-PRE
    code, doc = V.view_json(repo, str(tmp_path / "out"))
    assert code == 0
    grey_checks(doc, ["0/9", "0/6", "0/3"])
    assert strings(doc).count("0/3") >= 2


def test_c_vtrace_07b_empty_marks_file(tmp_path):
    """C-VTRACE-07 07b: M exists and holds zero bytes: same as 07a."""
    V.need_tool("tv")
    repo = V.build_repo(str(tmp_path / "repo"))
    V.write(repo, ".truth/trace/%s/marks.jsonl" % SLUG, "")
    assert os.path.getsize(os.path.join(repo, ".truth/trace/%s/marks.jsonl" % SLUG)) == 0  # T-PRE
    code, doc = V.view_json(repo, str(tmp_path / "out"))
    assert code == 0
    grey_checks(doc, ["0/9", "0/6", "0/3"])


def test_c_vtrace_07c_no_spec_feature_shows_hole(tmp_path):
    """C-VTRACE-07 07c: acme-orb (no spec): ring 1 holds zero ids, shows 0/0 and a hole word, no green."""
    V.need_tool("tv")
    repo = V.build_repo(str(tmp_path / "repo"), features=("acme-orb",))
    assert not os.path.exists(os.path.join(repo, "docs/specs/acme-orb-spec.md"))  # T-PRE
    _c, doc = V.view_json(repo, str(tmp_path / "out"), "acme-orb")
    assert ring_list(doc, 1) == []
    assert "0/0" in strings(doc)
    assert ("NO_SPEC_LAYER" in [w for w, _i in gaps(doc)]) or ("NO_SPEC_LAYER" in strings(doc))
    no_green(doc, 20)


def test_c_vtrace_07d_exempt_r_reads_none_without_gap(tmp_path):
    """C-VTRACE-07 07d: a checks file exempts R-WID-04 with a reason: it reads none, no R_NO_CHECK for it (the other five still fire)."""
    V.need_tool("tv")
    repo = V.build_repo(str(tmp_path / "repo"))
    V.write(repo, "docs/qa/acme-widget-checks.toml",  # EXEMPT
            'schema = "truth-qa-checks/1"\nslug = "acme-widget"\nexempt = [{requirement = "R-WID-04", reason = "date shown by hand"}]\n')
    _c, doc = V.view_json(repo, str(tmp_path / "out"))
    assert entry(doc, 1, "R-WID-04").get("result") == "none"
    g = gaps(doc)
    assert ("R_NO_CHECK", "R-WID-04") not in g
    assert sorted(i for w, i in g if w == "R_NO_CHECK") == ["R-WID-01", "R-WID-02", "R-WID-03", "R-WID-05", "R-WID-06"]
    no_green(doc, 40)


def test_c_vtrace_07e_all_skip_claim_reads_none(tmp_path):
    """C-VTRACE-07 07e: every test of C-WID-06 reads skip: the claim reads none (other claims still pass)."""
    V.need_tool("tw")
    repo = V.build_repo(str(tmp_path / "repo"))
    com = commit_all(repo)
    inputs = sorted(V.TESTS)
    row = gate_row(repo, SLUG, "codebase", inputs, report={"commit": com})
    res = {}
    for f, names in V.TESTS.items():
        for n in names:
            res["%s::%s" % (f, n)] = "skip" if n.startswith("test_c_wid_06_") else "pass"
    assert sum(1 for v in res.values() if v == "skip") == 2 and len(res) == 11  # T-PRE
    kf = {"schema": "truth-trace-run/1", "commit": com, "gate_row": str(row["id"]), "input_hash": row["input_hash"], "results": res}
    V.write(repo, KF_REL % SLUG, json.dumps(kf, indent=1, sort_keys=True) + "\n")
    V.run_tw(repo, SLUG)
    ms = marks(repo, SLUG)
    assert mark_of(ms, 0, "C-WID-06") == want_mark(0, "C-WID-06", "none", row, com)
    assert mark_of(ms, 0, "C-WID-01") == want_mark(0, "C-WID-01", "pass", row, com)  # T4: the writer does write passes


def test_c_vtrace_07f_vanished_results_file_is_none_not_carried(tmp_path):
    """C-VTRACE-07 07f: staging/results.json deleted after an earlier ring 1 pass: the next line for each R is none."""
    V.need_tool("tw")
    w = qa_world(tmp_path, [], stock=True)
    V.run_tw(w.repo, "acme")
    before = marks_bytes(w.repo, "acme")
    ms = marks(w.repo, "acme")
    assert [mark_of(ms, 1, r)["result"] for r in ("R-ACME-01", "R-ACME-02", "R-ACME-03")] == ["pass"] * 3  # T-PRE: earlier passes
    os.remove(w.p(w.RJ))
    V.run_tw(w.repo, "acme")
    after = marks_bytes(w.repo, "acme")
    assert after[:len(before)] == before and len(after) > len(before)
    new = [json.loads(ln) for ln in after[len(before):].decode("utf-8").split("\n") if ln]
    assert sorted((x["ring"], x["id"], x["result"]) for x in new if x["ring"] == 1) == \
        [(1, "R-ACME-01", "none"), (1, "R-ACME-02", "none"), (1, "R-ACME-03", "none")]


def test_c_vtrace_07g_claim_with_no_member_reads_none_at_ring0(tmp_path):
    """C-VTRACE-07 07g: a claim whose test list is empty (no member in the run file) reads none, never a vacuous pass."""
    V.need_tool("tw")
    repo, row, com = mini0(tmp_path, [])
    code, _so, _se = V.run_tw(repo, SLUG)
    assert code == 0
    assert mark_of(marks(repo, SLUG), 0, "C-WID-01") == want_mark(0, "C-WID-01", "none", row, com)


def test_c_vtrace_07h_r_with_no_check_reads_none_at_ring1(tmp_path):
    """C-VTRACE-07 07h: staging passed for the one check (on R-ACME-02): R-ACME-01 has no check, so it reads none, never pass."""
    V.need_tool("tw")
    w = qa_world(tmp_path, [(1, 2)], ["pass"])
    st = staging_row(w)
    V.run_tw(w.repo, "acme")
    ms = marks(w.repo, "acme")
    assert mark_of(ms, 1, "R-ACME-02") == want_mark(1, "R-ACME-02", "pass", st, head(w.repo))  # T4: the writer does write passes
    assert mark_of(ms, 1, "R-ACME-01") == want_mark(1, "R-ACME-01", "none", st, head(w.repo))
    assert mark_of(ms, 1, "R-ACME-03") == want_mark(1, "R-ACME-03", "none", st, head(w.repo))


def test_c_vtrace_07i_e_with_no_check_reads_none_at_ring2(tmp_path):
    """C-VTRACE-07 07i: the one pick passes (on E-ACME-02): E-ACME-01 has no check, so it reads none, never pass."""
    V.need_tool("tw")
    w = qa_world2(tmp_path, [(1, 2)], {1: ("pass", "")})
    mt = last_row(w.repo, "acme", "mike-test")
    V.run_tw(w.repo, "acme")
    ms = marks(w.repo, "acme")
    assert mark_of(ms, 2, "E-ACME-02") == want_mark(2, "E-ACME-02", "pass", mt, head(w.repo))
    assert mark_of(ms, 2, "E-ACME-01") == want_mark(2, "E-ACME-01", "none", mt, head(w.repo))


def test_c_vtrace_07j_exempt_r_never_reads_pass_at_ring1(tmp_path):
    """C-VTRACE-07 07j: R-ACME-01 is exempt (with a reason) and holds no check while staging passed: the writer marks it none, never pass."""
    V.need_tool("tw")
    ex = 'exempt = [{requirement = "R-ACME-01", reason = "total is read by hand"}]\n'
    chk = _qa_checks([(1, 2)], extra=ex)
    assert chk.count("exempt") == 1  # T-PRE
    w = qa_world(tmp_path, [(1, 2)], ["pass"], checks=chk)
    st = staging_row(w)
    assert st["status"] == "pass"  # T-PRE: staging is green, an exemption could turn it into a pass only by a bug
    V.run_tw(w.repo, "acme")
    ms = marks(w.repo, "acme")
    assert mark_of(ms, 1, "R-ACME-02") == want_mark(1, "R-ACME-02", "pass", st, head(w.repo))
    assert mark_of(ms, 1, "R-ACME-01") == want_mark(1, "R-ACME-01", "none", st, head(w.repo))


# ---------------------------------------------------------------------------------------------------------
# C-VTRACE-08
# ---------------------------------------------------------------------------------------------------------
def test_c_vtrace_08a_r_fail_leaves_e_none(tmp_path):
    """C-VTRACE-08 08a: 2 staging checks on one R, pass and fail: R ring 1 fail, the E above reads none at ring 2 (present, not absent)."""
    V.need_tool("tw")
    w = qa_world(tmp_path, [(1, 1), (2, 1)], ["pass", "fail"])
    st = staging_row(w)
    V.run_tw(w.repo, "acme")
    ms = marks(w.repo, "acme")
    assert mark_of(ms, 1, "R-ACME-01") == want_mark(1, "R-ACME-01", "fail", st, head(w.repo))
    assert [x for x in ms if x["ring"] == 2 and x["id"] == "E-ACME-01" and x["result"] != "none"] == []
    V.need_tool("tv")
    _c, doc = V.view_json(w.repo, str(tmp_path / "out"), "acme")
    assert entry(doc, 1, "R-ACME-01").get("result") == "fail"
    assert entry(doc, 2, "E-ACME-01").get("result") == "none"


def test_c_vtrace_08b_r_pass_does_not_lift_e(tmp_path):
    """C-VTRACE-08 08b: both pass: R ring 1 pass; the E above still none at ring 2."""
    V.need_tool("tw")
    w = qa_world(tmp_path, [(1, 1), (2, 1)], ["pass", "pass"])
    st = staging_row(w)
    V.run_tw(w.repo, "acme")
    ms = marks(w.repo, "acme")
    assert mark_of(ms, 1, "R-ACME-01") == want_mark(1, "R-ACME-01", "pass", st, head(w.repo))
    assert [x for x in ms if x["ring"] == 2 and x["id"] == "E-ACME-01" and x["result"] != "none"] == []
    V.need_tool("tv")
    _c, doc = V.view_json(w.repo, str(tmp_path / "out"), "acme")
    assert entry(doc, 2, "E-ACME-01").get("result") == "none"


def test_c_vtrace_08c_cross_kind_mark_is_bad_marks_line(tmp_path):
    """C-VTRACE-08 08c: a hand line {"ring":0,"id":"R-WID-03",...}: bad_marks_line in the view; the writer exits 1 and never writes it."""
    V.need_tool("tw")
    repo, row, com = mini0(tmp_path, ["pass"])
    bad = {"schema": "truth-trace-mark/1", "ring": 0, "id": "R-WID-03", "result": "pass", "from": str(row["id"]),
           "input_sha256": row["input_hash"], "commit": com, "at": "2026-12-02T10:00:00Z"}
    V.write(repo, ".truth/trace/%s/marks.jsonl" % SLUG, json.dumps(bad, sort_keys=True) + "\n")
    before = marks_bytes(repo, SLUG)
    code, so, _se = V.run_tw(repo, SLUG)
    after = marks_bytes(repo, SLUG)
    assert code == 1
    assert [ln for ln in so.split("\n") if "bad_marks_line" in ln and re.search(r"\b1\b", ln)], "no finding naming line 1"
    assert after[:len(before)] == before
    assert "R-WID-03" not in [json.loads(ln)["id"] for ln in after[len(before):].decode().split("\n") if ln]
    V.need_tool("tv")
    c, doc = V.view_json(repo, str(tmp_path / "out"))
    assert c == 1
    assert [(x.get("code"), x.get("line")) for x in doc["bad_input"]] == [("bad_marks_line", 1)]
    assert "R-WID-03" not in [e["id"] for e in ring_list(doc, 0)]


def test_c_vtrace_08d_inner_ring_not_green(tmp_path):
    """C-VTRACE-08 08d: a ring 1 pass on R-WID-03 while the claim under it holds a ring 0 fail: shown with `inner ring not green`, chip not green."""
    V.need_tool("tv")
    repo = V.build_repo(str(tmp_path / "repo"))
    com = commit_all(repo)
    r0 = gate_row(repo, SLUG, "codebase", sorted(V.TESTS), status="fail", report={"commit": com})
    r1 = gate_row(repo, SLUG, "staging", ["docs/specs/acme-widget-spec.md"])
    mk = [want_mark(0, "C-WID-03", "fail", r0, com), want_mark(1, "R-WID-03", "pass", r1, com)]
    V.write(repo, ".truth/trace/%s/marks.jsonl" % SLUG, "".join(json.dumps(dict(m, at="2026-12-02T10:00:00Z"), sort_keys=True) + "\n" for m in mk))
    _c, doc = V.view_json(repo, str(tmp_path / "out"))
    e = entry(doc, 1, "R-WID-03")
    assert "inner ring not green" in [v for _p, v in V.walk_strings(e)]
    assert str(e.get("chip", "")).lower() not in GREEN
    assert entry(doc, 0, "C-WID-03").get("result") == "fail"


def test_c_vtrace_08f_ring0_pass_never_becomes_a_ring1_pass(tmp_path):
    """C-VTRACE-08 08f: the claim under R-WID-01 passes at ring 0 and ring 1 holds no line: R-WID-01 reads none at ring 1, counter 0/1 (a ring never reads from the ring inside it)."""
    V.need_tool("tw")
    repo, row, com = mini0(tmp_path, ["pass"])
    V.run_tw(repo, SLUG)
    ms = marks(repo, SLUG)
    assert mark_of(ms, 0, "C-WID-01") == want_mark(0, "C-WID-01", "pass", row, com)
    assert [x for x in ms if x["ring"] == 1] == []  # T-PRE: no ring 1 line
    V.need_tool("tv")
    _c, doc = V.view_json(repo, str(tmp_path / "out"))
    assert entry(doc, 0, "C-WID-01").get("result") == "pass"
    assert entry(doc, 1, "R-WID-01").get("result") == "none"
    assert str(entry(doc, 1, "R-WID-01").get("chip", "")).lower() not in GREEN
    assert "0/1" in strings(doc)


def test_c_vtrace_08e_rule_is_stated_in_repo(tmp_path):
    """C-VTRACE-08 B_o: docs/symmetry/rings.md states that a ring opens only after the ring inside it closes green."""
    V.need_tool("tw")
    text = rd(V.PLUGIN, "docs/symmetry/rings.md")
    assert re.search(r"opens only after the ring inside it (?:closes|is) green", text), "rings.md does not state the rule"
    repo, row, com = mini0(tmp_path, ["pass"])  # the cited rule only matters once the writer marks ring 0 first
    V.run_tw(repo, SLUG)
    assert mark_of(marks(repo, SLUG), 0, "C-WID-01") == want_mark(0, "C-WID-01", "pass", row, com)


# ---------------------------------------------------------------------------------------------------------
# C-VTRACE-09
# ---------------------------------------------------------------------------------------------------------
def _no_verdict_words(w):
    rj = json.loads(w.read(w.RJ))
    assert rj["results"] and all(x["status"] in ("ran", "blocked") for x in rj["results"])  # T-PRE
    return [x["status"] for x in rj["results"]]


def test_c_vtrace_09a_checker_fail_makes_r_fail(tmp_path):
    """C-VTRACE-09 09a: 2 checks on R-ACME-01, the real checker says pass / fail: ring 1 fail (every results line says only `ran`)."""
    V.need_tool("tw")
    w = qa_world(tmp_path, [(1, 1), (2, 1)], ["pass", "fail"])
    assert _no_verdict_words(w) == ["ran", "ran"]
    assert w.qc("--slug", "acme", "--ring", "1").rc == 1  # the real checker's own verdict, T4
    st = staging_row(w)
    V.run_tw(w.repo, "acme")
    assert mark_of(marks(w.repo, "acme"), 1, "R-ACME-01") == want_mark(1, "R-ACME-01", "fail", st, head(w.repo))


def test_c_vtrace_09a_checker_pass_makes_r_pass(tmp_path):
    """C-VTRACE-09 09a: both checks pass: ring 1 pass."""
    V.need_tool("tw")
    w = qa_world(tmp_path, [(1, 1), (2, 1)], ["pass", "pass"])
    assert w.qc("--slug", "acme", "--ring", "1").rc == 0
    st = staging_row(w)
    V.run_tw(w.repo, "acme")
    assert mark_of(marks(w.repo, "acme"), 1, "R-ACME-01") == want_mark(1, "R-ACME-01", "pass", st, head(w.repo))


def test_c_vtrace_09b_blocked_check_is_other(tmp_path):
    """C-VTRACE-09 09b: a check whose results line says blocked is member `other`: alone, R reads none."""
    V.need_tool("tw")
    w = qa_world(tmp_path, [(1, 1)], ["blocked"])
    assert _no_verdict_words(w) == ["blocked"]
    st = staging_row(w)
    V.run_tw(w.repo, "acme")
    assert mark_of(marks(w.repo, "acme"), 1, "R-ACME-01") == want_mark(1, "R-ACME-01", "none", st, head(w.repo))


@pytest.mark.parametrize("case,pick,want", [("09c1", ("pass", "false_positive"), "fail"), ("09c2", ("pass", ""), "pass"),
                                            ("09c3", ("fail", ""), "fail")])
def test_c_vtrace_09c_picks_decide_ring2(tmp_path, case, pick, want):
    """C-VTRACE-09 09c: answer pass + finding false_positive: fail; answer pass, no finding: pass; answer fail: fail."""
    V.need_tool("tw")
    w = qa_world2(tmp_path, [(1, 1)], {1: pick})
    mt = last_row(w.repo, "acme", "mike-test")
    V.run_tw(w.repo, "acme")
    assert mark_of(marks(w.repo, "acme"), 2, "E-ACME-01") == want_mark(2, "E-ACME-01", want, mt, head(w.repo))  # OQ-12


def test_c_vtrace_09d_unknown_requirement_joins_nobody(tmp_path):
    """C-VTRACE-09 09d: a check citing R-ACME-99: unknown_target, no member of any R, no mark for R-ACME-99."""
    V.need_tool("tw")
    import qa_kit as K
    bad = _qa_checks([(1, 1), (2, 1)]).replace('requirement = "R-ACME-01"', 'requirement = "R-ACME-99"', 1)
    assert bad.count("R-ACME-99") == 1  # T-PRE
    w = K.make_world(str(tmp_path / "qa"), checks=bad)
    gate_row(w.repo, "acme", "staging", [w.CF])
    code, so, _se = V.run_tw(w.repo, "acme")
    assert code == 1
    assert [ln for ln in so.split("\n") if "unknown_target" in ln and "R-ACME-99" in ln], "no unknown_target finding for R-ACME-99"
    assert [x for x in marks(w.repo, "acme") if x["id"] == "R-ACME-99"] == []


@pytest.mark.parametrize("case,words,qrc,want", [("09e1", ["pass", "pass", "pass"], 0, ["pass", "pass", "pass"]),
                                                 ("09e2", ["fail", "pass", "pass"], 1, ["fail", "pass", "pass"])])
def test_c_vtrace_09e_checker_exit_agrees_with_writer(tmp_path, case, words, qrc, want):
    """C-VTRACE-09 09e (B_o): qa_check.py --ring 1 exit 0 exactly when every R with a check reads pass."""
    V.need_tool("tw")
    w = qa_world(tmp_path, [(1, 1), (2, 2), (3, 3)], [words[0], "pass", "pass"])
    assert w.qc("--slug", "acme", "--ring", "1").rc == qrc
    st = staging_row(w)
    V.run_tw(w.repo, "acme")
    ms = marks(w.repo, "acme")
    got = [mark_of(ms, 1, r)["result"] for r in ("R-ACME-01", "R-ACME-02", "R-ACME-03")]
    assert got == want
    assert (qrc == 0) == all(g == "pass" for g in got)
    assert mark_of(ms, 1, "R-ACME-01")["from"] == str(st["id"])  # OQ-12


def test_c_vtrace_09c_other_finding_makes_a_pass_answer_fail(tmp_path):
    """C-VTRACE-09 09c4: answer pass but a non-empty finding (any word, not only false_positive): the pick reads fail."""
    V.need_tool("tw")
    w = qa_world2(tmp_path, [(1, 1)], {1: ("pass", "label_typo")})
    mt = last_row(w.repo, "acme", "mike-test")
    V.run_tw(w.repo, "acme")
    assert mark_of(marks(w.repo, "acme"), 2, "E-ACME-01") == want_mark(2, "E-ACME-01", "fail", mt, head(w.repo))


def test_c_vtrace_09f_check_joins_its_requirement_not_its_element(tmp_path):
    """C-VTRACE-09 09f: QA-ACME-02 sits on element E-ACME-01 but cites R-ACME-02; it fails, QA-ACME-01 passes: R-ACME-01 reads pass, R-ACME-02 fail."""
    V.need_tool("tw")
    import qa_kit as K
    chk = _qa_checks([(1, 1), (2, 2)]).replace('element = "E-ACME-02"', 'element = "E-ACME-01"')
    assert chk.count('element = "E-ACME-01"') == 2 and 'E-ACME-02"' not in chk.split("QA-ACME-02")[1].split("[[check]]")[0].split("requirement")[0]  # T-PRE
    w = qa_world(tmp_path, [(1, 1), (2, 2)], ["pass", "fail"], checks=chk)
    st = staging_row(w)
    V.run_tw(w.repo, "acme")
    ms = marks(w.repo, "acme")
    assert mark_of(ms, 1, "R-ACME-01") == want_mark(1, "R-ACME-01", "pass", st, head(w.repo))
    assert mark_of(ms, 1, "R-ACME-02") == want_mark(1, "R-ACME-02", "fail", st, head(w.repo))


def test_c_vtrace_09g_unknown_requirement_check_never_joins_a_known_r(tmp_path):
    """C-VTRACE-09 09g: QA-ACME-02 cites R-ACME-99 (not in the spec) and fails, QA-ACME-01 passes. The writer finds unknown_target and
    appends nothing; the hand-written ring 1 pass for R-ACME-01 stands, so the writer must not call it a result_mismatch
    (that would mean the unknown check joined R-ACME-01)."""
    V.need_tool("tw")
    chk = _qa_checks([(1, 1), (2, 2)]).replace('requirement = "R-ACME-02"', 'requirement = "R-ACME-99"')
    assert chk.count("R-ACME-99") == 1  # T-PRE
    w = qa_world(tmp_path, [(1, 1), (2, 2)], ["pass", "fail"], checks=chk)
    st = staging_row(w)
    line = dict(want_mark(1, "R-ACME-01", "pass", st, head(w.repo)), at="2026-12-02T10:00:00Z")
    V.write(w.repo, ".truth/trace/acme/marks.jsonl", json.dumps(line, sort_keys=True) + "\n")
    before = marks_bytes(w.repo, "acme")
    code, so, _se = V.run_tw(w.repo, "acme")
    assert code == 1
    assert [ln for ln in so.split("\n") if "unknown_target" in ln and "R-ACME-99" in ln], "no unknown_target finding: %r" % so[-300:]
    assert [ln for ln in so.split("\n") if ln.startswith("marks_line")] == [], "the unknown check joined a known R: %r" % so[-300:]
    assert marks_bytes(w.repo, "acme") == before
