"""V-trace lane `drops`: C-VTRACE-28, 29, 30 (docs/specs/v-trace-claims.md). Every test calls need_tool first, so at BASE
each reads red through its own assert (trace_view.py does not exist). Marks files are hand-built (the writer is not under test);
ledger rows are planted by this file's own hashing (T-OWN). View JSON shape assumed (OQ-11): top-level `drops` list of
{claim, from_ring, from_id[, to, word]}; an id's node is any dict holding "id" and "result".
"""
import hashlib
import json
import os
import re
import shutil
import sys

import pytest

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)
import vtrace_support as vs  # noqa: E402

SLUG = "acme-widget"
SPEC = "docs/specs/acme-widget-spec.md"
CLAIMS = "docs/specs/acme-widget-claims.md"
DESIGN = "docs/design/acme-widget-design.md"
PACKET = "docs/design/review/acme-widget-p01.json"
PKT_ID = "P-acme-widget-01"
# hand-listed edges of the claim's fixture (28): R-WID-03 <- C-WID-04, C-WID-05; R-WID-04 <- none; E-WID-02 <- R-WID-03, R-WID-05
R_TO_E = {1: 1, 2: 1, 3: 2, 4: 3, 5: 2, 6: 3}
C_TO_R = {1: 1, 2: 2, 3: 1, 4: 3, 5: 3, 6: 5, 7: 6, 8: 2, 9: 1}
AT = "2026-12-01T10:00:00Z"
ZERO = "0" * 40


def sha(b):
    return hashlib.sha256(b if isinstance(b, bytes) else b.encode()).hexdigest()


def cid(n):
    return "C-WID-%02d" % n


def world(root, e3_uncited=False):
    """Scratch acme-widget with the hand-listed edges above, committed. Returns (repo, head)."""
    repo = vs.build_repo(root)
    spec = "# spec\n\n"
    for n in range(1, 7):
        e = 1 if (e3_uncited and R_TO_E[n] == 3) else R_TO_E[n]
        spec += "#### R-WID-%02d · req %d\n\nElements: E-WID-%02d\n\nPass/fail: shown.\n\n" % (n, n, e)
    vs.write(repo, SPEC, spec)
    cl = "# claims\n\n"
    for n in range(1, 10):
        cl += "#### C-WID-%02d · claim %d\n\nCovers: R-WID-%02d\n\nText.\n\n" % (n, n, C_TO_R[n])
    vs.write(repo, CLAIMS, cl)
    vs.sh(["git", "-C", repo, "add", "-A"])
    c, _, e = vs.sh(["git", "-C", repo, "commit", "-q", "-m", "w"])
    assert c == 0, e
    return repo, vs.sh(["git", "-C", repo, "rev-parse", "HEAD"])[1].strip()


def plant_row(repo, rid, stage, inputs):
    """A gate row in .truth/ledger.jsonl with the ledger's own hash rule, recomputed here. Returns input_hash."""
    rows = [{"path": p, "sha256": sha(open(os.path.join(repo, p), "rb").read())} for p in sorted(set(inputs))]
    h = sha("\n".join("%s %s" % (r["path"], r["sha256"]) for r in rows))
    rec = {"op": "gate", "id": rid, "slug": SLUG, "stage": stage, "checker": "stub", "status": "pass", "input_hash": h,
           "inputs": json.dumps(rows), "report": "{}", "model": "m", "at": "2026-12-01T09:00:00"}
    p = os.path.join(repo, ".truth", "ledger.jsonl")
    os.makedirs(os.path.dirname(p), exist_ok=True)
    with open(p, "a", encoding="utf-8") as f:
        f.write(json.dumps(rec, sort_keys=True) + "\n")
    return h


def mk(ring, id_, result, frm, h, commit):
    return {"schema": "truth-trace-mark/1", "ring": ring, "id": id_, "result": result, "from": frm,
            "input_sha256": h, "commit": commit, "at": AT}


def put_marks(repo, lines):
    p = os.path.join(repo, ".truth", "trace", SLUG, "marks.jsonl")
    os.makedirs(os.path.dirname(p), exist_ok=True)
    with open(p, "w", encoding="utf-8", newline="") as f:
        for ln in lines:
            f.write(json.dumps(ln, sort_keys=True) + "\n")
    return p


def view(repo, tmp_path):
    out = tmp_path / "out"
    code, doc = vs.view_json(repo, out)
    return code, doc


def drops_of(doc):
    d = doc.get("drops")
    assert isinstance(d, list), "the view JSON holds no `drops` list"
    return d


def sorted_drops(d):
    return sorted(d, key=lambda x: json.dumps(x, sort_keys=True))


def nodes(doc, id_):
    return [v for _, v in vs.walk(doc) if isinstance(v, dict) and v.get("id") == id_ and "result" in v]


def one_node(doc, id_, ring=None):
    ns = [n for n in nodes(doc, id_) if ring is None or n.get("ring", ring) == ring]
    assert len(ns) >= 1, "no node for %s in the view JSON" % id_
    return ns[0]


def flagged(node, word):
    return node.get(word) is True or word in node.values() or word in (node.get("flags") or [])


def entry(claim, ring, frm, **kw):
    d = {"claim": claim, "from_ring": ring, "from_id": frm}
    d.update(kw)
    return d


@pytest.fixture
def rows(tmp_path):
    repo, head = world(tmp_path / "r")
    h = {"code": plant_row(repo, 1, "codebase", [SPEC]), "stage": plant_row(repo, 2, "staging", [SPEC]),
         "owner": plant_row(repo, 3, "mike-test", [DESIGN]), "code2": plant_row(repo, 4, "codebase", [CLAIMS])}
    return repo, head, h


def line(h, head, ring, id_, result):
    src = {0: ("1", h["code"]), 1: ("2", h["stage"]), 2: ("3", h["owner"])}[ring]
    return mk(ring, id_, result, src[0], src[1], head if ring == 0 else ZERO)


def zero_pass(h, head):
    return [mk(0, cid(n), "pass", "1", h["code"], head) for n in range(1, 10)]


# ---------------------------------------------------------------------------------------------------- C-VTRACE-28
def test_c_vtrace_28_a_ring1_fail_drops_on_the_covering_claims(rows, tmp_path):
    """C-VTRACE-28 (28a): ring 1 fail on R-WID-03 -> drops on exactly C-WID-04 and C-WID-05."""
    vs.need_tool("tv")
    repo, head, h = rows
    assert vs.grep_ids(os.path.join(repo, CLAIMS), "C")  # T-PRE: fixture holds claims
    put_marks(repo, zero_pass(h, head) + [line(h, head, 1, "R-WID-03", "fail")])
    _, doc = view(repo, tmp_path)
    want = [entry("C-WID-04", 1, "R-WID-03"), entry("C-WID-05", 1, "R-WID-03")]
    assert len(want) == 2
    assert sorted_drops(drops_of(doc)) == sorted_drops(want)


def test_c_vtrace_28_b_failed_r_with_no_claim_reads_drop_no_claim(rows, tmp_path):
    """C-VTRACE-28 (28b): ring 1 fail on R-WID-04 (no claim covers it): one DROP_NO_CLAIM entry, no claim lit."""
    vs.need_tool("tv")
    repo, head, h = rows
    assert "R-WID-04" not in open(os.path.join(repo, CLAIMS)).read()  # T-PRE
    put_marks(repo, zero_pass(h, head) + [line(h, head, 1, "R-WID-04", "fail")])
    _, doc = view(repo, tmp_path)
    assert drops_of(doc) == [entry(None, 1, "R-WID-04", word="DROP_NO_CLAIM")]


def test_c_vtrace_28_c_ring2_fail_drops_under_both_citing_rs_and_flags_false_positive(rows, tmp_path):
    """C-VTRACE-28 (28c): ring 2 fail on E-WID-02 (cited by R-WID-03 and R-WID-05); both R pass at ring 1 -> false_positive."""
    vs.need_tool("tv")
    repo, head, h = rows
    assert open(os.path.join(repo, SPEC)).read().count("Elements: E-WID-02") == 2  # T-PRE (own grep)
    put_marks(repo, zero_pass(h, head) + [line(h, head, 1, "R-WID-03", "pass"), line(h, head, 1, "R-WID-05", "pass"),
                                          line(h, head, 2, "E-WID-02", "fail")])
    _, doc = view(repo, tmp_path)
    want = [entry("C-WID-04", 2, "E-WID-02"), entry("C-WID-05", 2, "E-WID-02"), entry("C-WID-06", 2, "E-WID-02")]
    assert sorted_drops(drops_of(doc)) == sorted_drops(want)
    for r in ("R-WID-03", "R-WID-05"):
        assert flagged(one_node(doc, r, 1), "false_positive"), r
    assert not flagged(one_node(doc, "R-WID-01", 1), "false_positive")


def test_c_vtrace_28_c2_no_false_positive_on_an_r_that_never_passed(rows, tmp_path):
    """C-VTRACE-28 (28c, T-ONCE variant): ring 2 fail on E-WID-02, R-WID-03 failed at ring 1 -> no false_positive on it."""
    vs.need_tool("tv")
    repo, head, h = rows
    put_marks(repo, [line(h, head, 1, "R-WID-03", "fail"), line(h, head, 2, "E-WID-02", "fail")])
    _, doc = view(repo, tmp_path)
    assert len(drops_of(doc)) > 0
    assert not flagged(one_node(doc, "R-WID-03", 1), "false_positive")


def test_c_vtrace_28_d_ring0_fail_makes_no_drop(rows, tmp_path):
    """C-VTRACE-28 (28d): a ring 0 fail: no drop entry anywhere (inward only)."""
    vs.need_tool("tv")
    repo, head, h = rows
    ms = zero_pass(h, head)[1:] + [mk(0, "C-WID-04", "fail", "1", h["code"], head)]
    assert len(ms) == 9  # T-PRE
    put_marks(repo, ms)
    _, doc = view(repo, tmp_path)
    assert drops_of(doc) == []
    assert one_node(doc, "C-WID-04", 0)["result"] == "fail"


def test_c_vtrace_28_e_claim_own_word_stays_beside_the_drop(rows, tmp_path):
    """C-VTRACE-28 (28e): C-WID-04 reads pass on ring 0 and carries a drop; the word is not rewritten."""
    vs.need_tool("tv")
    repo, head, h = rows
    put_marks(repo, zero_pass(h, head) + [line(h, head, 1, "R-WID-03", "fail")])
    _, doc = view(repo, tmp_path)
    assert len(drops_of(doc)) == 2
    assert one_node(doc, "C-WID-04", 0)["result"] == "pass"
    assert one_node(doc, "C-WID-05", 0)["result"] == "pass"
    assert one_node(doc, "C-WID-01", 0)["result"] == "pass"


def test_c_vtrace_28_f_sibling_and_outward_get_no_drop(rows, tmp_path):
    """C-VTRACE-28 (28a, inward only): after R-WID-03 fails no drop sits on R, E or an unrelated claim (the list is whole)."""
    vs.need_tool("tv")
    repo, head, h = rows
    put_marks(repo, zero_pass(h, head) + [line(h, head, 1, "R-WID-03", "fail")])
    _, doc = view(repo, tmp_path)
    ds = drops_of(doc)
    assert len(ds) == 2
    assert {d["claim"] for d in ds} == {"C-WID-04", "C-WID-05"}
    assert all(d["from_ring"] == 1 for d in ds)


# ---------------------------------------------------------------------------------------------------- C-VTRACE-29
def ring3_world(tmp_path, e3_uncited=False, stale=False, signers=None, eid="E-WID-02"):
    repo, head = world(tmp_path / "r3", e3_uncited)
    h = {"code": plant_row(repo, 1, "codebase", [SPEC]), "stage": plant_row(repo, 2, "staging", [SPEC]),
         "owner": plant_row(repo, 3, "mike-test", [DESIGN])}
    text = open(os.path.join(repo, DESIGN), encoding="utf-8").read().split("\n")
    i = next(k for k, l in enumerate(text) if l.startswith("#### " + eid + " · "))
    j = next((k for k in range(i + 1, len(text)) if text[k].startswith("#### ")), len(text))
    blk = text[i:j]
    while blk and not blk[-1].strip():
        blk.pop()
    eh = sha("\n".join(blk))
    pkt = {"schema": "truth-design-packet/1", "elements": [{"id": eid, "sha256": eh}]}
    vs.write(repo, PACKET, json.dumps(pkt, indent=1, sort_keys=True) + "\n")
    m = zero_pass(h, head) + [mk(3, eid, "fail", PKT_ID, eh, ZERO)]
    if stale:
        vs.write(repo, DESIGN, open(os.path.join(repo, DESIGN)).read().replace("Body of element 2.", "Body of element 2, edited."))
    put_marks(repo, m)
    return repo, head, h


def test_c_vtrace_29_a_ring3_no_marks_two_rungs_then_claims(tmp_path):
    """C-VTRACE-29 (29a): E-WID-02 signed no: rung words, drops on claims of R-WID-03 and R-WID-05 (from_ring 3), E-01/E-03 untouched."""
    vs.need_tool("tv")
    repo, head, h = ring3_world(tmp_path)
    _, doc = view(repo, tmp_path)
    ds = drops_of(doc)
    claim_drops = [d for d in ds if d.get("claim")]
    want = [entry("C-WID-04", 3, "E-WID-02"), entry("C-WID-05", 3, "E-WID-02"), entry("C-WID-06", 3, "E-WID-02")]
    assert sorted_drops(claim_drops) == sorted_drops(want)
    rung = [d for d in ds if d.get("to")]
    assert len(rung) == 1
    assert rung[0]["to"] == ["ring2", "ring3"] and rung[0]["from_ring"] == 3 and rung[0]["from_id"] == "E-WID-02"
    text = json.dumps(doc)
    assert text.count("back to the design revision loop") >= 1
    assert all(d["from_id"] == "E-WID-02" for d in ds)


def test_c_vtrace_29_b_stale_ring3_line_adds_no_drop(tmp_path):
    """C-VTRACE-29 (29b): the E text changed after the no: the line reads stale, no drop."""
    vs.need_tool("tv")
    repo, head, h = ring3_world(tmp_path, stale=True)
    assert "edited" in open(os.path.join(repo, DESIGN)).read()  # T-PRE
    _, doc = view(repo, tmp_path)
    assert one_node(doc, "E-WID-02", 3)["result"] == "stale"
    assert drops_of(doc) == []


def test_c_vtrace_29_c_ring3_no_on_uncited_e_marks_rungs_and_drop_no_claim(tmp_path):
    """C-VTRACE-29 (29c): E-WID-03 cited by no R: two rung marks plus DROP_NO_CLAIM."""
    vs.need_tool("tv")
    repo, head, h = ring3_world(tmp_path, e3_uncited=True, eid="E-WID-03")
    assert "Elements: E-WID-03" not in open(os.path.join(repo, SPEC)).read()  # T-PRE
    _, doc = view(repo, tmp_path)
    ds = drops_of(doc)
    assert len(ds) == 2
    assert [d for d in ds if d.get("word") == "DROP_NO_CLAIM"] == [entry(None, 3, "E-WID-03", word="DROP_NO_CLAIM")]
    assert any(d.get("to") == ["ring2", "ring3"] and d["from_id"] == "E-WID-03" for d in ds)


def test_c_vtrace_29_d_one_no_one_yes_reads_no_and_drops(tmp_path):
    """C-VTRACE-29 (29d): one signer no, another yes: E reads no (fail) and drops. The sign-off rows are ledger signoff rows (no hash)."""
    vs.need_tool("tv")
    repo, head, h = ring3_world(tmp_path)
    p = os.path.join(repo, ".truth", "ledger.jsonl")
    with open(p, "a", encoding="utf-8") as f:  # OQ-11: signoff row shape from the glossary: element_id, owner, decision_id, verdict, at
        for i, (o, v) in enumerate((("owner-a", "no"), ("owner-b", "yes"))):
            f.write(json.dumps({"op": "signoff", "id": 10 + i, "element_id": "E-WID-02", "owner": o, "decision_id": "D-%d" % i,
                                "verdict": v, "at": "2026-12-01T09:30:00"}, sort_keys=True) + "\n")
    _, doc = view(repo, tmp_path)
    assert one_node(doc, "E-WID-02", 3)["result"] == "fail"
    assert len([d for d in drops_of(doc) if d.get("claim")]) == 3


# ---------------------------------------------------------------------------------------------------- C-VTRACE-30
# R-WID-05 is covered by C-WID-06 alone; row 1 (codebase) and row 2 (staging) share input bytes (hash hX); row 4 stands on other bytes.
def drop_case(rows, tmp_path, seq):
    """seq: list of (ring, result, which) with which in {'same','new'} for ring 0 lines; returns the view's drops."""
    repo, head, h = rows
    ms = []
    for ring, result, which in seq:
        if ring == 0:
            frm, hh = ("1", h["code"]) if which == "same" else ("4", h["code2"])
            ms.append(mk(0, "C-WID-06", result, frm, hh, head))
        else:
            ms.append(line(h, head, 1, "R-WID-05", result))
    assert h["code"] == h["stage"] and h["code"] != h["code2"]  # T-PRE: same vs changed bytes
    put_marks(repo, ms)
    _, doc = view(repo, tmp_path)
    return doc


KEEP = [entry("C-WID-06", 1, "R-WID-05")]


def test_c_vtrace_30_a_fail_alone_keeps_the_drop(rows, tmp_path):
    """C-VTRACE-30 (30a): a ring 1 fail, nothing more: the drop stands."""
    vs.need_tool("tv")
    doc = drop_case(rows, tmp_path, [(1, "fail", None)])
    assert drops_of(doc) == KEEP


def test_c_vtrace_30_b_ring0_pass_on_new_hash_alone_keeps_the_drop(rows, tmp_path):
    """C-VTRACE-30 (30b): ring 0 pass on a new hash, no new ring 1 line: the drop stands."""
    vs.need_tool("tv")
    doc = drop_case(rows, tmp_path, [(1, "fail", None), (0, "pass", "new")])
    assert drops_of(doc) == KEEP


def test_c_vtrace_30_c_same_hash_then_ring1_pass_keeps_the_drop(rows, tmp_path):
    """C-VTRACE-30 (30c): ring 0 pass on the same hash, then ring 1 pass: the drop stays."""
    vs.need_tool("tv")
    doc = drop_case(rows, tmp_path, [(1, "fail", None), (0, "pass", "same"), (1, "pass", None)])
    assert drops_of(doc) == KEEP


def test_c_vtrace_30_d_new_hash_pass_then_ring1_pass_clears(rows, tmp_path):
    """C-VTRACE-30 (30d): ring 0 pass on a new hash then ring 1 pass: cleared (the only clearing case)."""
    vs.need_tool("tv")
    doc = drop_case(rows, tmp_path, [(1, "fail", None), (0, "pass", "new"), (1, "pass", None)])
    assert one_node(doc, "R-WID-05", 1)["result"] == "pass"
    assert one_node(doc, "C-WID-06", 0)["result"] == "pass"
    assert drops_of(doc) == []


def test_c_vtrace_30_e_outward_pass_before_ring0_pass_keeps_the_drop(rows, tmp_path):
    """C-VTRACE-30 (30e): ring 1 pass first, ring 0 pass after it: the outward pass must come after; the drop stays."""
    vs.need_tool("tv")
    doc = drop_case(rows, tmp_path, [(1, "fail", None), (1, "pass", None), (0, "pass", "new")])
    assert drops_of(doc) == KEEP


def test_c_vtrace_30_f_cleared_then_new_fail_restores_the_drop(rows, tmp_path):
    """C-VTRACE-30 (30f): cleared, then a new ring 1 fail: the drop is back."""
    vs.need_tool("tv")
    doc = drop_case(rows, tmp_path, [(1, "fail", None), (0, "pass", "new"), (1, "pass", None), (1, "fail", None)])
    assert drops_of(doc) == KEEP


def test_c_vtrace_30_g_failed_line_gone_stale_keeps_the_drop(rows, tmp_path):
    """C-VTRACE-30 (30g): the staging row's bytes change so the fail reads stale: the drop stays."""
    vs.need_tool("tv")
    repo, head, h = rows
    put_marks(repo, [line(h, head, 1, "R-WID-05", "fail")])
    with open(os.path.join(repo, SPEC), "a", encoding="utf-8") as f:
        f.write("\n<!-- edit -->\n")
    _, doc = view(repo, tmp_path)
    assert one_node(doc, "R-WID-05", 1)["result"] == "stale"
    assert drops_of(doc) == KEEP


def test_c_vtrace_30_h_time_never_clears(rows, tmp_path):
    """C-VTRACE-30 (30a, time): the same fail with `at` a year later than the pass: still the drop (order is file order, not `at`)."""
    vs.need_tool("tv")
    repo, head, h = rows
    f = line(h, head, 1, "R-WID-05", "fail")
    f["at"] = "2027-12-01T10:00:00Z"
    p = mk(0, "C-WID-06", "pass", "4", h["code2"], head)
    p["at"] = "2026-12-02T10:00:00Z"
    put_marks(repo, [p, f])
    _, doc = view(repo, tmp_path)
    assert drops_of(doc) == KEEP
