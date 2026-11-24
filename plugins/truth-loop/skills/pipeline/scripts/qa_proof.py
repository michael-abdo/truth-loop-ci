"""Proof layer for the nine `test_qa_*.py` lanes (staging and owner-test claims). Not a test, not a tool.

What it gives every lane:
- `edit_once` / `apply_ops`: exact-once text edits. An edit whose target text is absent or ambiguous raises
  `NullTarget`, so a patch that hits nothing reads as an error and never as a silent no-op (claims doc 0.5).
- `judge_text`: one verdict function for tools that print a first line plus finding lines (QC, QO).
- Fixture helpers for `fixtures/known-bad/<id>.<lane>.json`: write, read, "is the stored file current", `--regen`.
- The row engine: a lane is a table of rows (setup steps, one act, one expectation); each row runs live against the real
  script in a fresh scratch repo, and each row carries modelled bad observations (the observable effect of each B_f
  mutant of the claims doc) that its verdict must refuse. `offline_tests` gives every lane the same seven checks:
  the verdict says NO on every stored bad, every doc mutant has a sample, a verdict that accepts everything reads
  red (the null-oracle run of claims doc 0.5), a patch that hits nothing reads as an error (the null-target run),
  the stored files equal the scenarios, no machine path is stored, and every sample patch reads red.

Rules kept here: every expected value comes from a literal of the claims doc or from the kit oracle; nothing is
read back from the code under test; no absolute path of any machine appears in a stored file.
"""
import collections
import json
import os
import re
import sys
import tempfile

import qa_kit as K
from qa_kit import FIXDIR


class NullTarget(AssertionError):
    """An edit or patch whose target text is absent or ambiguous."""


# ---------------------------------------------------------------------------------------------------------
# Exact-once edits (ops are JSON lists so a fixture can store them)
# ---------------------------------------------------------------------------------------------------------
def edit_once(text, old, new):
    n = text.count(old)
    if n != 1:
        raise NullTarget("edit target occurs %d times, need exactly 1: %r" % (n, old[:90]))
    return text.replace(old, new)


def _scope(text, check_id):
    """(start, end) of the `[[check]]` table whose `id` is check_id."""
    key = 'id = "%s"\n' % check_id
    i = text.find(key)
    if i < 0 or text.count(key) != 1:
        raise NullTarget("scope id occurs %d times: %s" % (text.count(key), check_id))
    start = text.rfind("[[check]]\n", 0, i)
    nxt = [j for j in (text.find("\n[[", i), len(text)) if j >= 0]
    end = min(nxt) + 1 if nxt and min(nxt) < len(text) else len(text)
    return start, end


def apply_ops(text, ops):
    """Each op = [kind, a, b?, scope?]; scope = a check id that confines the edit to that check's table.
    kinds: replace(a->b) | delete(line a) | insert_after(line a, new line b) | insert_before(line a, new line b)
    | cut_after(first a, then tail b) | append(a) | prepend(a)."""
    for op in ops:
        kind = op[0]
        if kind == "cut_after":
            i = text.find(op[1])
            if i < 0:
                raise NullTarget("cut anchor absent: %r" % op[1][:90])
            text = text[:i + len(op[1])] + op[2]
            continue
        if kind == "append":
            text += op[1]
            continue
        if kind == "prepend":
            text = op[1] + text
            continue
        scope = op[-1] if (len(op) == 4 or (kind in ("delete",) and len(op) == 3)) else None
        a = op[1]
        b = op[2] if kind in ("replace", "insert_after", "insert_before") else None
        if kind == "replace":
            old, new = a, b
        elif kind == "delete":
            old, new = a + "\n", ""
        elif kind == "insert_after":
            old, new = a + "\n", a + "\n" + b + "\n"
        elif kind == "insert_before":
            old, new = a + "\n", b + "\n" + a + "\n"
        else:
            raise NullTarget("unknown op kind %r" % kind)
        if scope:
            s, e = _scope(text, scope)
            text = text[:s] + edit_once(text[s:e], old, new) + text[e:]
        else:
            text = edit_once(text, old, new)
    return text


# ---------------------------------------------------------------------------------------------------------
# Verdict for tools that print `<first line>\n<finding_name> <id>\n...`
# ---------------------------------------------------------------------------------------------------------
def out_lines(out):
    t = out[:-1] if out.endswith("\n") else out
    return t.split("\n") if t else []


def _dig(d, dotted):
    """d['a']['b'] for 'a.b'; None when a step is missing."""
    for part in dotted.split("."):
        if not isinstance(d, dict) or part not in d:
            return None
        d = d[part]
    return d


def setdot(d, dotted, value):
    """A deep copy of d with d['a']['b'] = value for 'a.b'."""
    d = json.loads(json.dumps(d))
    cur = d
    parts = dotted.split(".")
    for part in parts[:-1]:
        cur = cur.setdefault(part, {})
    cur[parts[-1]] = value
    return d


def nest(flat):
    """{'checker.exit': 1, 'ok': True} -> {'checker': {'exit': 1}, 'ok': True}."""
    out = {}
    for k, v in flat.items():
        out = setdot(out, k, v)
    return out


KNOWN_EXP = {
    "exit", "exit_nonzero", "stdout", "first", "first_prefix", "first_suffix", "first_re", "first_sample",
    "findings_exact", "findings_contains", "findings_prefix", "findings_none", "findings_within", "same_runs",
    "names_id", "all_name", "no_text", "contains", "stdout_bytes", "stderr_lines", "stderr_empty", "unchanged",
    "absent", "k_equals_lines", "delta", "gp", "gp_error_prefix", "row", "report_first", "report_prefix", "fields",
    "in_order",
}


def judge_text(exp, obs):
    """exp keys (all optional): exit, exit_nonzero, stdout (exact), first (exact), first_prefix, first_suffix,
    first_re (regex, full match), findings_exact (multiset), findings_contains, findings_prefix, findings_none,
    findings_within, same_runs, names_id, all_name, no_text, contains, stdout_bytes, stderr_lines, stderr_empty,
    unchanged, absent, k_equals_lines, delta, gp, gp_error_prefix, row, report_first, report_prefix, fields.
    obs keys: rc, out, err (+ out_bytes, err_lines, changed, absent_ok when the row measures them).
    A key outside KNOWN_EXP raises: a typo must never turn an assertion into a silent no-op."""
    unknown = sorted(set(exp) - KNOWN_EXP)
    if unknown:
        raise AssertionError("unknown expectation keys %r (a typo would silently drop an assertion)" % (unknown,))
    f = []
    out = obs.get("out", "")
    lines = out_lines(out)
    first = out.split("\n", 1)[0] if out else ""
    fl = lines[1:]
    if "exit" in exp and obs.get("rc") != exp["exit"]:
        f.append("exit %r != %r" % (obs.get("rc"), exp["exit"]))
    if exp.get("exit_nonzero") and obs.get("rc") in (0, None):
        f.append("exit_nonzero: exit was %r" % (obs.get("rc"),))
    if "stdout" in exp and out != exp["stdout"]:
        f.append("stdout %r != %r" % (out[:200], exp["stdout"][:200]))
    if "first" in exp and first != exp["first"]:
        f.append("first line %r != %r" % (first[:200], exp["first"][:200]))
    if "first_re" in exp and not re.fullmatch(exp["first_re"], first):
        f.append("first line %r does not match %r" % (first[:200], exp["first_re"]))
    if "first_prefix" in exp and not first.startswith(exp["first_prefix"]):
        f.append("first line %r lacks prefix %r" % (first[:200], exp["first_prefix"]))
    if "first_suffix" in exp and not first.endswith(exp["first_suffix"]):
        f.append("first line %r lacks suffix %r" % (first[:200], exp["first_suffix"]))
    if "findings_exact" in exp and collections.Counter(fl) != collections.Counter(exp["findings_exact"]):
        f.append("findings %r != exactly %r" % (sorted(fl), sorted(exp["findings_exact"])))
    for want in exp.get("findings_contains", []):
        if want not in fl:
            f.append("finding %r missing from %r" % (want, fl))
    if "findings_prefix" in exp and not any(x.startswith(exp["findings_prefix"]) for x in fl):
        f.append("no finding line starts %r in %r" % (exp["findings_prefix"], fl))
    if exp.get("findings_none") and fl:
        f.append("finding lines present: %r" % (fl,))
    if "findings_within" in exp and any(x not in exp["findings_within"] for x in fl):
        f.append("finding lines outside the allowed set: %r" % ([x for x in fl if x not in exp["findings_within"]],))
    if exp.get("same_runs") and obs.get("same_runs") is not True:
        f.append("the runs did not print byte-equal stdout")
    if "names_id" in exp and not any(exp["names_id"] in x for x in fl):
        f.append("no finding line names %s: %r" % (exp["names_id"], fl))
    if "all_name" in exp and (not fl or not all(exp["all_name"] in x for x in fl)):
        f.append("not every finding line names %s: %r" % (exp["all_name"], fl))
    if "in_order" in exp:
        pos = [out.find(x) for x in exp["in_order"]]
        if not pos or any(p < 0 for p in pos) or pos != sorted(set(pos)):
            f.append("in_order: first occurrences of %r sit at %r (a missing or out-of-order value)" % (exp["in_order"], pos))
    if "no_text" in exp and exp["no_text"] in out:
        f.append("stdout holds %r" % exp["no_text"])
    for want in exp.get("contains", []):
        if want not in out:
            f.append("stdout lacks %r" % want)
    if "stdout_bytes" in exp and obs.get("out_bytes", len(out.encode("utf-8"))) != exp["stdout_bytes"]:
        f.append("stdout_bytes %r != %r" % (obs.get("out_bytes"), exp["stdout_bytes"]))
    if "stderr_lines" in exp and obs.get("err_lines") != exp["stderr_lines"]:
        f.append("stderr_lines %r != %r" % (obs.get("err_lines"), exp["stderr_lines"]))
    if exp.get("stderr_empty") and obs.get("err"):
        f.append("stderr not empty: %r" % obs.get("err")[:200])
    if exp.get("unchanged") and obs.get("changed"):
        f.append("snapshot changed: %r" % (obs.get("changed"),))
    if "absent" in exp and obs.get("absent_ok") is not True:
        f.append("path not absent: %r" % (exp["absent"],))
    if exp.get("k_equals_lines"):
        m = re.search(r"findings=(\d+)$", first)
        if not m or int(m.group(1)) != len(fl) or len(fl) < 1:
            f.append("findings= %r does not equal %d finding lines" % (m and m.group(1), len(fl)))
    if "delta" in exp and obs.get("delta") != exp["delta"]:
        f.append("ledger delta %r != %r" % (obs.get("delta"), exp["delta"]))
    for k, v in (exp.get("gp") or {}).items():
        got = _dig(obs.get("gp") or {}, k)
        if got != v:
            f.append("gp[%s] %r != %r" % (k, got, v))
    if "gp_error_prefix" in exp and not str((obs.get("gp") or {}).get("error") or "").startswith(
            exp["gp_error_prefix"]):
        f.append("gp error %r lacks prefix %r" % ((obs.get("gp") or {}).get("error"), exp["gp_error_prefix"]))
    for k, v in (exp.get("row") or {}).items():
        if (obs.get("row") or {}).get(k) != v:
            f.append("row[%s] %r != %r" % (k, (obs.get("row") or {}).get(k), v))
    if "report_first" in exp:
        rep = (obs.get("row") or {}).get("report") or ""
        if rep.split("\n", 1)[0] != exp["report_first"]:
            f.append("row report first line %r != %r" % (rep.split("\n", 1)[0][:200], exp["report_first"]))
    if "report_prefix" in exp and not ((obs.get("row") or {}).get("report") or "").startswith(exp["report_prefix"]):
        f.append("row report lacks prefix %r" % exp["report_prefix"])
    for k, v in (exp.get("fields") or {}).items():
        if (obs.get("fields") or {}).get(k) != v:
            f.append("field %s %r != %r" % (k, (obs.get("fields") or {}).get(k), v))
    return f


# ---------------------------------------------------------------------------------------------------------
# Known-bad fixtures: `fixtures/known-bad/<id>.<lane>.json`
# ---------------------------------------------------------------------------------------------------------
def fx_path(claim, lane):
    return os.path.join(FIXDIR, "%s.%s.json" % (claim, lane))


def fx_dump(obj):
    return (json.dumps(obj, indent=1, sort_keys=True, ensure_ascii=False) + "\n").encode("utf-8")


def fx_write(claim, lane, obj):
    os.makedirs(FIXDIR, exist_ok=True)
    with open(fx_path(claim, lane), "wb") as f:
        f.write(fx_dump(obj))


def fx_read(claim, lane):
    with open(fx_path(claim, lane), "rb") as f:
        return json.loads(f.read().decode("utf-8"))


def fx_current(claim, lane, obj):
    """The stored file equals the bytes the lane's scenario function generates now."""
    p = fx_path(claim, lane)
    assert os.path.isfile(p), "fixture missing: %s" % os.path.basename(p)
    with open(p, "rb") as f:
        have = f.read()
    assert have == fx_dump(obj), "fixture %s is stale; run the lane with --regen" % os.path.basename(p)


def regen(lane, scenarios):
    for claim, obj in scenarios.items():
        fx_write(claim, lane, obj)
    print("wrote %d fixtures for lane %s" % (len(scenarios), lane))


def machine_prefixes():
    """Prefixes of this machine's paths, computed at run time, so this file holds no literal path of any machine:
    (starts) every top-level folder of the root, (inside) the home, temp and plugin folders and the cwd."""
    starts = tuple("/" + n + "/" for n in sorted(os.listdir("/")))
    own = {os.path.expanduser("~"), tempfile.gettempdir(), os.path.realpath(tempfile.gettempdir()), K.PLUGIN,
           os.getcwd()}
    inside = tuple(sorted(p.rstrip("/") + "/" for p in own if p and p != "/"))
    return starts, inside


def no_abs_path(obj):
    """A stored fixture never carries a path of this machine: no string starts with a root folder of this machine
    or holds its home, temp, plugin or working folder."""
    starts, inside = machine_prefixes()
    bad = []

    def walk(x):
        if isinstance(x, str):
            if x.startswith(starts) or any(r in x for r in inside):
                bad.append(x[:80])
        elif isinstance(x, dict):
            for v in x.values():
                walk(v)
        elif isinstance(x, list):
            for v in x:
                walk(v)

    walk(obj)
    return bad


# ---------------------------------------------------------------------------------------------------------
# The row engine: a lane is a table of rows; each row names its setup steps, one act and its expectation.
# ---------------------------------------------------------------------------------------------------------
def fill(x, w):
    """@REPO@, @OUT@ and @PIN:KEY@ filled at test time (never a stored machine path)."""
    if isinstance(x, str):
        x = x.replace("@REPO@", w.repo).replace("@OUT@", w.out)
        return re.sub(r"@PIN:([A-Z0-9_]+)@", lambda m: K.PIN[m.group(1)], x)
    if isinstance(x, list):
        return [fill(i, w) for i in x]
    if isinstance(x, dict):
        return {k: fill(v, w) for k, v in x.items()}
    return x


def _cf_ops(w, ops, rel=None):
    rel = rel or w.CF
    w.write(rel, apply_ops(w.read(rel).decode("utf-8"), ops))


def step(w, st):
    """One setup step. Lanes pass `extra` handlers through `exec_row` for steps of their own."""
    kind, a = st[0], st[1:]
    if kind == "cf":
        _cf_ops(w, a[0])
    elif kind == "sp":
        _cf_ops(w, a[0], w.SP)
    elif kind == "write":
        w.write(a[0], fill(a[1], w))
    elif kind == "outwrite":
        os.makedirs(w.out, exist_ok=True)
        with open(os.path.join(w.out, a[0]), "wb") as fp:
            fp.write(fill(a[1], w).encode("utf-8"))
    elif kind == "move":
        os.makedirs(os.path.dirname(w.p(a[1])), exist_ok=True)
        os.rename(w.p(a[0]), w.p(a[1]))
    elif kind == "linkout":  # replace repo file a[0] by a link to @OUT@/a[1], which holds the old bytes
        data = w.read(a[0])
        with open(os.path.join(w.out, a[1]), "wb") as fp:
            fp.write(data)
        os.remove(w.p(a[0]))
        os.symlink(os.path.join(w.out, a[1]), w.p(a[0]))
    elif kind == "build":
        r = K.build_green(w, a[0] if a else "ok")
        assert r.rc == 0, "setup B1 failed: %r" % r
    elif kind == "br":
        K.write_br(w, a[0])
    elif kind == "driver":
        K.fake_driver(w, a[0], a[1] if len(a) > 1 else None)
    elif kind == "rj":  # set a key on one results line ("*" = every line)
        cid, key, val = a
        d = json.loads(w.read(w.RJ).decode("utf-8"))
        hit = 0
        for line in d["results"]:
            if cid in ("*", line["id"]):
                line[key] = fill(val, w)
                hit += 1
        assert hit >= 1, "rj step hit no results line: %r" % (cid,)
        w.write(w.RJ, K.canon(d) + b"\n")
    elif kind == "rjh":  # set a key of the results header
        key, val = a
        d = json.loads(w.read(w.RJ).decode("utf-8"))
        d["header"][key] = fill(val, w)
        w.write(w.RJ, K.canon(d) + b"\n")
    elif kind == "qcrun":  # run QC once between two edits (its result is not read)
        w.qc(*fill(list(a), w))
    elif kind == "gs":
        w.GS()
    elif kind == "gm":
        w.GM()
    elif kind == "gl":
        w.GL()
    elif kind == "prep":
        qo_prep(w)
    elif kind == "p3":
        qo_p3(w)
    else:
        raise AssertionError("unknown setup step %r" % (kind,))


STAGE_OF = {"gl": "qa-checks", "gs": "staging", "gm": "mike-test"}
GATE_KINDS = {"gl", "gs", "gm", "gp"}  # a lane adds its own gate acts to both tables at import time


def _stage_of(act):
    return STAGE_OF.get(act[0])


IGNORES = {
    # QC may write inside D, the folder .truth/qa itself and .truth/.gitignore (C-STAGE-03)
    "fence": lambda k: k.startswith("repo/.truth/qa/acme") or k in ("repo/.truth/qa", "repo/.truth/.gitignore"),
}


def qo_prep(w):
    r = w.qo("--slug", "acme", "prepare")
    assert r.rc == 0, "PREP failed: %r" % r
    m = re.search(r"list_sha256 ([0-9a-f]{64})\s*$", r.out)
    assert m, "PREP printed no list_sha256: %r" % r
    w.lh = m.group(1)
    return r


def qo_pick(w, cid, ans, note=None, build_id=K.BUILD_ID, lh=None, session="s1", fh=None, chs=None):
    cf = w.read(w.CF)
    argv = ["--slug", "acme", "record", "--id", cid, "--answer", ans, "--checks-sha256", fh or K.fh(cf),
            "--check-sha256", chs or K.ch_map(cf.decode("utf-8"))[cid], "--build-id", build_id,
            "--list-sha256", lh or w.lh, "--session", session] + (["--note", note] if note else [])
    return w.qo(*argv)


def qo_p3(w):
    qo_prep(w)
    for cid in ("QA-ACME-01", "QA-ACME-02", "QA-ACME-03"):
        r = qo_pick(w, cid, "pass")
        assert r.rc == 0, "PICK %s failed: %r" % (cid, r)


def act_obs(w, act, snap=None, extra=None, ignore=None):
    """Run the row's act and build the observation the verdict reads."""
    kind, a = act[0], fill(act[1:], w)
    stage = _stage_of(act)
    n0 = len(w.ledger_rows(stage)) if stage else 0
    before = K.snapshot(*snap) if snap else None
    if kind == "qc":
        r = w.qc(*a)
    elif kind == "qcr":
        r = w.qc(*a, with_repo=False)
    elif kind == "qo":
        r = w.qo(*a)
    elif kind == "qor":
        r = w.qo(*a, with_repo=False)
    elif kind == "gl":
        r = w.GL()
    elif kind == "gs":
        r = w.GS()
    elif kind == "gm":
        r = w.GM()
    elif kind == "gp":
        r = w.gp(*a)
    elif extra and kind in extra:
        r = extra[kind](w, *a)
    else:
        raise AssertionError("unknown act %r" % (kind,))
    obs = {"rc": r.rc, "out": r.out, "err": r.err, "out_bytes": len(r.out_b), "err_lines": r.stderr_lines}
    obs.update(getattr(r, "obs_extra", None) or {})
    if kind in GATE_KINDS:
        try:
            obs["gp"] = json.loads(r.out)
        except ValueError:
            obs["gp"] = None
        if stage:
            rows = w.ledger_rows(stage)
            obs["delta"] = len(rows) - n0
            obs["row"] = dict(rows[-1]) if len(rows) > n0 else None
            if obs["row"] and isinstance(obs["row"].get("inputs"), str):
                try:
                    obs["row"]["inputs_parsed"] = json.loads(obs["row"]["inputs"])
                except ValueError:
                    obs["row"]["inputs_parsed"] = None
    if before is not None:
        obs["changed"] = K.snap_diff(before, K.snapshot(*snap), ignore or (lambda rel: False))
    return obs


def world_kwargs(world):
    """A world's `checks` may be a dict of checks_text() arguments (stored compactly in a fixture)."""
    w = dict(world)
    if isinstance(w.get("checks"), dict):
        w["checks"] = K.checks_text(**w["checks"])
    return w


def exec_row(tmp, row, extra_steps=None, extra_acts=None, tree=None):
    """A fresh world, the row's setup steps, then its act. Returns (world, obs)."""
    w = K.make_world(os.path.join(str(tmp), row["name"].replace("/", "_")), **world_kwargs(row.get("world", {})))
    w.tree = tree  # a mutated copy of the tools under test (None = this tree); the setup above used the real ones
    for st in row.get("setup", []):
        if extra_steps and st[0] in extra_steps:
            extra_steps[st[0]](w, *st[1:])
        else:
            step(w, st)
    snap = [getattr(w, n) for n in row["snap"]] if row.get("snap") else None
    obs = act_obs(w, row["act"], snap=snap, extra=extra_acts, ignore=IGNORES.get(row.get("ignore")))
    if "absent_path" in row:
        obs["absent_ok"] = not os.path.lexists(fill(row["absent_path"], w))
    return w, obs


def run_live(tmp, scen, script, judge=None, extra_steps=None, extra_acts=None, only=None, tree=None):
    """The live half of a lane: the script must exist (a missing one reads red at once); every row runs on a fresh
    world; every failing row is listed together. At least one row must run, so an empty set never passes."""
    K.need(script, tree)
    judge = judge or judge_text
    ran, fails = 0, []
    for row in scen["rows"]:
        if only and row["name"] not in only:
            continue
        _w, obs = exec_row(tmp, row, extra_steps, extra_acts, tree)
        got = judge(fill_exp(row["exp"], _w), obs)
        ran += 1
        if got:
            fails.append("%s: %s" % (row["name"], "; ".join(got)))
    assert ran >= 1, "no row ran for %s" % scen.get("claim")
    assert not fails, "%d of %d rows failed:\n  " % (len(fails), ran) + "\n  ".join(fails)


def fill_exp(exp, w):
    return fill(exp, w)


def can_say_no(scen, judge=None):
    """The offline half: for every row, each stored `good` observation reads clean and each stored `bad`
    observation (the modelled effect of a doc mutant or a B_f fault) reads red. Returns (goods, bads)."""
    judge = judge or judge_text
    gs = bs = 0
    for row in scen["rows"]:
        exp = row["exp"]
        for g in row.get("good", []):
            got = judge(exp, g["obs"])
            assert got == [], "row %s: good observation refused: %s" % (row["name"], got)
            gs += 1
        for b in row.get("bad", []):
            got = judge(exp, b["obs"])
            assert got, "row %s: mutant %r accepted: the verdict cannot say NO" % (row["name"], b["mutant"])
            bs += 1
    assert gs >= 1 and bs >= 1, "%s: need good and bad observations (%d, %d)" % (scen.get("claim"), gs, bs)
    return gs, bs


def mutants_covered(scen):
    """Every mutant the claims doc names for this claim has at least one stored bad observation."""
    have = {b["mutant"] for r in scen["rows"] for b in r.get("bad", [])}
    missing = [m for m in scen.get("mutants", []) if m not in have]
    assert scen.get("mutants"), "claim %s lists no mutants" % scen.get("claim")
    assert not missing, "mutants without a stored bad observation: %r" % missing


def null_oracle_red(scen):
    """The verdict swapped for one that accepts everything reads red on the stored bad observations."""
    try:
        can_say_no(scen, judge=lambda exp, obs: [])
    except AssertionError:
        return True
    return False


def ops_hit_once(scen, texts):
    """Every stored edit applies to its base text with each target found exactly once (a patch that hits nothing,
    or twice, raises NullTarget). texts maps 'cf' and 'sp' to the base texts; returns the count of ops applied."""
    n = 0
    for row in scen["rows"]:
        wk = world_kwargs(row.get("world", {}))
        cur = {"cf": wk.get("checks") or texts["cf"], "sp": wk.get("spec") or texts["sp"]}
        for st in row.get("setup", []):
            if st[0] in ("cf", "sp"):
                cur[st[0]] = apply_ops(cur[st[0]], st[1])
                n += len(st[1])
    return n


def lane_main(lane, scenarios):
    """`python3 test_qa_<lane>.py --regen` rewrites the lane's known-bad fixtures."""
    if "--regen" in sys.argv:
        regen(lane, scenarios)
        return True
    return False


# ---------------------------------------------------------------------------------------------------------
# Row builders. A row's `good` observation is the one the claims doc's literals describe (synthesized from the
# row's own expectation, so it proves the expectation satisfiable); each `bad` observation is the good one
# with the observable effect of one named mutant (a doc mutant, a B_f fault, or a mechanical one) applied.
# ---------------------------------------------------------------------------------------------------------
def _dc(x):
    return json.loads(json.dumps(x))


def O(rc=0, out="", err="", **kw):
    d = {"rc": rc, "out": out, "err": err, "out_bytes": len(out.encode("utf-8")),
         "err_lines": len(err.splitlines())}
    d.update(kw)
    return d


def synth_good(exp):
    """The observation a correct tool gives, built only from the row's expectation (doc literals)."""
    rc = exp["exit"] if "exit" in exp else (1 if exp.get("exit_nonzero") else 0)
    fl = list(exp.get("findings_exact", []))
    fl += [x for x in exp.get("findings_contains", []) if x not in fl]
    if "findings_prefix" in exp:
        fl.append(exp["findings_prefix"] + "QA-ACME-01")
    for key in ("names_id", "all_name"):
        if key in exp and not any(exp[key] in x for x in fl):
            fl.append("some_finding " + exp[key])
    if "stdout" in exp:
        out = exp["stdout"]
    elif exp.get("stdout_bytes") == 0:
        out = ""
    else:
        first = exp.get("first")
        if first is None:
            first = exp.get("first_sample") or (exp.get("first_prefix", "") + exp.get("first_suffix", ""))
        if not first and fl:
            first = "qa: lint fail checks=3 findings=%d" % len(fl)
        if exp.get("k_equals_lines") and first.endswith("findings="):
            first += str(len(fl))
        out = (first + "\n" if first else "") + "".join(x + "\n" for x in fl)
        for c in exp.get("contains", []):
            if c not in out:
                out += c + "\n"
        for c in exp.get("in_order", []):
            if c not in out:
                out += c + "\n"
    err = "usage: x\n" * exp.get("stderr_lines", 0)
    o = O(rc, out, err)
    if exp.get("unchanged"):
        o["changed"] = []
    if "absent" in exp:
        o["absent_ok"] = True
    if exp.get("same_runs"):
        o["same_runs"] = True
    if "delta" in exp:
        o["delta"] = exp["delta"]
    if "gp" in exp:
        o["gp"] = nest(exp["gp"])
    if "gp_error_prefix" in exp:
        o["gp"] = dict(o.get("gp") or {}, error=exp["gp_error_prefix"] + "x")
    if "row" in exp or "report_first" in exp or "report_prefix" in exp:
        o["row"] = _dc(exp.get("row") or {})
        if "report_first" in exp:
            o["row"]["report"] = exp["report_first"] + "\n"
        if "report_prefix" in exp:
            o["row"]["report"] = exp["report_prefix"]
    if "fields" in exp:
        o["fields"] = _dc(exp["fields"])
    return o


def derive(good, ov):
    o = _dc(good)
    o.update(_dc(ov))
    if "out" in ov and "out_bytes" not in ov:
        o["out_bytes"] = len(o["out"].encode("utf-8"))
    if "err" in ov and "err_lines" not in ov:
        o["err_lines"] = len(o["err"].splitlines())
    return o


def auto_bads(exp, good):
    """One mechanical mutant per key the expectation pins, so every pinned key shows it can say NO."""
    bad = []

    def add(name, **ch):
        bad.append({"mutant": "auto:" + name, "obs": derive(good, ch)})

    out = good.get("out", "")
    first = out.split("\n", 1)[0]
    ls = out_lines(out)
    if "exit" in exp:
        add("wrong-exit", rc=(good["rc"] + 1) if good.get("rc") is not None else 9)
    if "exit_nonzero" in exp:
        add("exit-zero", rc=0)
    if "stdout" in exp or "first" in exp:
        add("first-line-changed", out=first + "x" + out[len(first):])
    if "stdout" in exp or "findings_exact" in exp or exp.get("findings_none"):
        add("extra-finding", out=out + "bad_check QA-ACME-99\n")
    if "findings_exact" in exp and len(ls) > 1:
        add("finding-dropped", out="\n".join(ls[:-1]) + "\n")
    if "first_prefix" in exp or "first_re" in exp:
        add("prefix-broken", out="x" + out)
    if exp.get("k_equals_lines"):
        add("k-off-by-one", out=re.sub(r"findings=(\d+)", lambda m: "findings=%d" % (int(m.group(1)) + 1), first) + out[len(first):])
    if "stdout_bytes" in exp:
        add("stdout-not-empty", out="usage: x\n")
    if "findings_within" in exp:
        add("stray-finding", out=out + "bad_file stray\n")
    if exp.get("same_runs"):
        add("runs-differ", same_runs=False)
    for i, want in enumerate(exp.get("findings_contains", [])):
        add("contained-finding-%d-dropped" % i, out="\n".join(x for x in ls if x != want) + "\n")
    if "all_name" in exp:
        other = "QA-ACME-01" if exp["all_name"] != "QA-ACME-01" else "QA-ACME-02"
        add("stray-finding-names-another-check", out=out + "bad_check %s\n" % other)
    if exp.get("in_order") and len(exp["in_order"]) >= 2:
        io = exp["in_order"]
        add("in-order-swapped", out=out.replace(io[0], "\0", 1).replace(io[1], io[0], 1).replace("\0", io[1], 1))
        add("in-order-value-dropped", out=out.replace(io[-1], "", 1))
    if "stderr_lines" in exp:
        add("stderr-doubled", err=good.get("err", "") * 2)
    if exp.get("unchanged"):
        add("snapshot-changed", changed=[["added", "repo/x"]])
    if "delta" in exp:
        add("wrong-delta", delta=exp["delta"] + 1)
    if "report_first" in exp:
        add("wrong-report-first", row=dict(good.get("row") or {}, report="x" + (good.get("row") or {}).get("report", "")))
    if "gp_error_prefix" in exp:
        add("wrong-gp-error", gp=dict(good.get("gp") or {}, error="other"))
    for k, v in (exp.get("row") or {}).items():
        add("row-" + k, row=dict(good.get("row") or {}, **{k: "other" if not isinstance(v, (int, float)) else v + 1}))
    for k, v in (exp.get("gp") or {}).items():
        bad_v = (not v) if isinstance(v, bool) else ("other" if not isinstance(v, (int, float)) else v + 1)
        add("gp-" + k, gp=setdot(good.get("gp") or {}, k, bad_v))
    return bad


def R(name, act, exp, setup=(), mut=(), good=None, auto=True, **kw):
    """One row. mut = [(mutant name, {obs field overrides})]; good = overrides of the synthesized good obs."""
    g = derive(synth_good(exp), good or {})
    row = {"name": name, "act": list(act), "exp": exp, "setup": [list(x) for x in setup],
           "good": [{"obs": g}], "bad": [{"mutant": m, "obs": derive(g, ov)} for m, ov in mut]}
    if auto:
        row["bad"] += auto_bads(exp, g)
    row.update(kw)
    return row


def field_bads(exp, good):
    """One mutant per key of `fields` the expectation pins: that key altered, the rest of `fields` whole.
    (`auto_bads` leaves `fields` alone; a lane whose claims pin values read from disk wants this on top.)"""
    bad = []
    for k, v in (exp.get("fields") or {}).items():
        if isinstance(v, bool):
            nv = not v
        elif isinstance(v, (int, float)):
            nv = v + 1
        elif isinstance(v, str):
            nv = v + "x"
        elif isinstance(v, list):
            nv = (v[1:] + v[:1]) if len(v) > 1 and (v[1:] + v[:1]) != v else v + ["x"]
        else:
            nv = "other"
        assert nv != v, "field_bads made no change for %r" % (k,)
        flds = _dc(good.get("fields") or {})
        flds[k] = nv
        bad.append({"mutant": "auto:field-" + k, "obs": derive(good, {"fields": flds})})
    return bad


def RF(name, act, exp, **kw):
    """R plus one mutant per pinned `fields` key."""
    row = R(name, act, exp, **kw)
    row["bad"] += field_bads(exp, row["good"][0]["obs"])
    return row


def scen(claim, lane, mutants, rows):
    return {"claim": claim, "lane": lane, "mutants": list(mutants), "rows": rows}


def sample_patches(scenarios):
    """SAMPLE_PATCHES of a lane (claims doc 0.5): every stored mutant observation, with the row's expectation."""
    return [{"claim": c, "row": r["name"], "mutant": b["mutant"], "exp": r["exp"], "obs": b["obs"]}
            for c, sc in sorted(scenarios.items()) for r in sc["rows"] for b in r["bad"]]


def load(claim, lane):
    """The stored fixture is the lane's known-bad data; a missing one fails the test that needs it."""
    assert os.path.isfile(fx_path(claim, lane)), "known-bad fixture missing: %s" % os.path.basename(fx_path(claim, lane))
    return fx_read(claim, lane)


def null_target_reads_error():
    """A patch that hits nothing, or twice, is an error (claims doc 0.5), never a silent no-op."""
    for ops in ([["replace", "text that is not there", "x"]], [["replace", "id", "x"]], [["delete", "no such line"]]):
        try:
            apply_ops(K.checks_text(), ops)
        except NullTarget:
            continue
        return False
    return True


def offline_tests(SCEN, LANE, texts=None):
    """The offline half of a lane, one parametrized test per property, built over the STORED fixtures:
    verdict says NO on every modelled mutant, every doc mutant has a stored sample, null-oracle reads red,
    null-target reads as an error, the stored file is current, no machine path, SAMPLE_PATCHES all read red."""
    import pytest
    texts = texts or {"cf": K.checks_text(), "sp": K.SPEC_A}
    claims = sorted(SCEN)
    par = pytest.mark.parametrize("claim", claims)

    @par
    def t_can_say_no(claim):
        gs, bs = can_say_no(load(claim, LANE))
        assert gs >= 1 and bs >= 1

    @par
    def t_mutants_covered(claim):
        mutants_covered(load(claim, LANE))

    @par
    def t_null_oracle(claim):
        assert null_oracle_red(load(claim, LANE)), "a verdict that accepts everything read green for " + claim

    @par
    def t_null_target(claim):
        assert null_target_reads_error()
        ops_hit_once(load(claim, LANE), texts)

    @par
    def t_fixture_current(claim):
        fx_current(claim, LANE, SCEN[claim])

    @par
    def t_no_machine_path(claim):
        assert no_abs_path(load(claim, LANE)) == []

    def t_sample_patches():
        sp = sample_patches({c: load(c, LANE) for c in claims})
        assert len({x["claim"] for x in sp}) == len(claims), "a claim has no sample patch"
        assert sp, "no sample patches"
        for x in sp:
            assert judge_text(x["exp"], x["obs"]), "sample patch %s/%s/%s reads green" % (x["claim"], x["row"], x["mutant"])

    return t_can_say_no, t_mutants_covered, t_null_oracle, t_null_target, t_fixture_current, t_no_machine_path, t_sample_patches
