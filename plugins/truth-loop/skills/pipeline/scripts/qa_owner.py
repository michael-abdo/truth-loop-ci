#!/usr/bin/env python3
"""qa_owner.py: the owner's side of the staging test (spec R-STAGE-22 to R-STAGE-25).

Run as `python3 -I qa_owner.py --repo R --slug S <prepare|record|audit> [flags]`.
  prepare  prints the ready list once staging passed in full, or `staging_not_green <why>` (exit 2).
  record   appends one pinned pick line to `.truth/qa/<slug>/mike-test.jsonl` (the only file any mode writes).
  audit    reads the picks back, one line per check.
It runs outside any gate, writes no ledger row and calls no ledger command that records a person's sign-off.
It shares the check-file and ledger helpers of qa_check.py, found beside this file.
"""
import json
import os
import re
import sys

sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.realpath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)

import qa_check as Q  # noqa: E402

RECORD_FLAGS = ("--id", "--answer", "--checks-sha256", "--check-sha256", "--build-id", "--list-sha256", "--session",
                "--note")
REQUIRED = tuple(f for f in RECORD_FLAGS if f != "--note")


class Usage(Exception):
    pass


def parse(argv):
    """(repo, slug, command, flags). Exact flag names only; a repeated or unknown flag refuses."""
    seen = {}
    cmd = None
    i = 0
    while i < len(argv):
        a = argv[i]
        if a in ("--repo", "--slug", "--check-file", "--config") or (cmd == "record" and a in RECORD_FLAGS):
            if a in seen:
                raise Usage("flag %s repeated" % a)
            if i + 1 >= len(argv):
                raise Usage("flag %s needs a value" % a)
            if a in ("--check-file", "--config") and argv[i + 1] == "":
                raise Usage("flag %s needs a value" % a)
            seen[a] = argv[i + 1]
            i += 2
        elif a in ("prepare", "record", "audit") and cmd is None:
            cmd = a
            i += 1
        else:
            raise Usage("unknown argument")
    if cmd is None:
        raise Usage("a subcommand is needed")
    for need in ("--repo", "--slug"):
        if need not in seen:
            raise Usage("%s is needed" % need)
    if not Q.SLUG_RX.fullmatch(seen["--slug"]):
        raise Usage("bad slug")
    if not os.path.isdir(seen["--repo"]):
        raise Usage("repo is not a directory")
    flags = {k: v for k, v in seen.items() if k not in ("--repo", "--slug")}
    if cmd == "record":
        for need in REQUIRED:
            if need not in flags:
                raise Usage("%s is needed" % need)
    return seen["--repo"], seen["--slug"], cmd, flags


def refuse_staging(why):
    return Q.emit(["staging_not_green " + why], 2)


# ---- the ready list --------------------------------------------------------------------------------------------
def env_url(ctx):
    cfg_bytes = ctx.read(ctx.cfg_rel)
    if cfg_bytes is None:
        return ""
    cfg, _err = Q.parse_toml(cfg_bytes)
    try:
        return cfg["environments"][cfg["staging"]["environment"]]["url"]
    except (TypeError, KeyError):
        return ""


def first_open(t):
    for s in t.get("steps") or []:
        if isinstance(s, dict) and s.get("do") == "open" and isinstance(s.get("at"), str):
            return s["at"]
    return ""


def list_body(ctx, cf):
    """The bytes of the ready list before its last line. They depend on the check file and the config alone."""
    url = env_url(ctx).rstrip("/")
    out = []
    for t in cf.tables:
        cid = t.get("id")
        out.append("%s" % cid)
        out.append("check_sha256 %s" % Q.ch_of(t))
        out.append("link %s%s" % (url, first_open(t)))
        out.append("steps")
        for n, step in enumerate(t.get("plain") or [], 1):
            out.append("%d. %s" % (n, step))
        out.append("expect %s" % t.get("expect_text", ""))
        note = t.get("human_only")
        if isinstance(note, str) and note.strip() != "":
            out.append("human_only %s" % note)
        out.append("")
    ex = cf.top.get("exempt", []) if isinstance(cf.top.get("exempt", []), list) else []
    if ex:
        out.append("exempt")
        for e in ex:
            if isinstance(e, dict):
                out.append("%s %s" % (e.get("requirement", ""), e.get("reason", "")))
        out.append("")
    return ("\n".join(out) + "\n").encode("utf-8")


def list_sha(ctx, cf):
    return Q.sha(list_body(ctx, cf))


def load_cf(ctx):
    cf = Q.load_checks(ctx)
    if cf is None or cf.top is None or not cf.tables:
        return None
    return cf


def cmd_prepare(ctx):
    cf = load_cf(ctx)
    if cf is None:
        return Q.emit(["no_check_file"], 2)
    ok, why = Q.staging_green(ctx, cf)
    if not ok:
        return refuse_staging(why)
    body = list_body(ctx, cf)
    sys.stdout.write(body.decode("utf-8") + "list_sha256 %s\n" % Q.sha(body))
    sys.stdout.flush()
    return 0


# ---- record ----------------------------------------------------------------------------------------------------
def staged_pass(cf, rj, cid):
    if not isinstance(rj, dict) or not isinstance(rj.get("results"), list):
        return None
    table = None
    for t in cf.tables:
        if t.get("id") == cid:
            table = t
            break
    for x in rj["results"]:
        if isinstance(x, dict) and x.get("id") == cid:
            if x.get("status") != "ran" or table is None:
                return None
            exp = table.get("expect")
            if isinstance(exp, dict) and Q.expect_holds(exp, x.get("observed")):
                return x
            return None
    return None


def cmd_record(ctx, f):
    def refuse(code):
        return Q.emit([code], 2)

    cid, answer, note = f["--id"], f["--answer"], f.get("--note", "")
    if answer not in ("pass", "fail"):
        return refuse("bad_answer")
    if answer == "fail" and note.strip() == "":
        return refuse("no_note")
    cf = load_cf(ctx)
    if cf is None or cid not in cf.ch:
        return refuse("unknown_id")
    if f["--checks-sha256"] != cf.fh:
        return refuse("file_hash")
    if f["--check-sha256"] != cf.ch[cid]:
        return refuse("check_hash")
    bj = Q.read_bj(ctx)
    if bj is None or f["--build-id"] != bj.get("build_id"):
        return refuse("build_stale")
    rj = ctx.read_json(ctx.rj_rel)
    line = staged_pass(cf, rj, cid)
    if line is None:
        return refuse("not_staged_pass")
    if f["--list-sha256"] != list_sha(ctx, cf):
        return refuse("list_hash")
    ok, _why = Q.staging_green(ctx, cf)
    if not ok:
        return refuse("staging_not_green")
    finding = "false_positive" if answer == "fail" else ""
    d = {"id": cid, "check_sha256": f["--check-sha256"], "checks_file_sha256": f["--checks-sha256"],
         "build_id": f["--build-id"], "list_sha256": f["--list-sha256"], "answer": answer, "note": note,
         "session": f["--session"], "driver_version": bj.get("driver_version", ""), "finding": finding}
    text = json.dumps(d, sort_keys=True, separators=(",", ":")) + "\n"
    full = ctx.full(ctx.mt_rel)
    os.makedirs(os.path.dirname(full), exist_ok=True)
    with open(full, "a", encoding="utf-8") as fp:
        fp.write(text)
    out = ["recorded %s %s" % (cid, "false_positive" if finding else answer)]
    if finding:
        for e in line.get("evidence") or []:
            if isinstance(e, dict) and isinstance(e.get("path"), str):
                out.append(e["path"])
        obs = line.get("observed")
        if isinstance(obs, dict):
            for k in sorted(obs):
                if obs[k] is not None:
                    out.append("observed %s %s" % (k, str(obs[k]).replace("\n", " ")))
    return Q.emit(out, 0)


# ---- audit -----------------------------------------------------------------------------------------------------
def cmd_audit(ctx):
    cf = load_cf(ctx)
    if cf is None:
        return Q.emit(["no_check_file"], 2)
    data = ctx.read(ctx.mt_rel)
    latest, bad = {}, []
    if data is not None:
        text = data.decode("utf-8", errors="replace")
        for n, ln in enumerate(text.split("\n"), 1):
            if ln == "":
                continue
            try:
                obj = json.loads(ln, object_pairs_hook=Q._no_repeat)
            except ValueError:
                bad.append(n)
                continue
            if (not isinstance(obj, dict) or obj.get("answer") not in ("pass", "fail")
                    or not isinstance(obj.get("id"), str)):
                bad.append(n)
                continue
            latest[obj["id"]] = obj
    p = fl = fp = a = 0
    rows = []

    def esc(t):
        """One field: every whitespace character (a line break, a tab, U+2028 too) as its percent-escaped UTF-8 bytes."""
        return "".join("".join("%%%02X" % b for b in c.encode("utf-8")) if c.isspace() else c for c in t)

    def dash(v):
        return esc(v) if isinstance(v, str) and v != "" else "-"

    def shown(ln):
        """The finding as line 4 prints it, as one field: a missing key or "" as `-`, a string with whitespace escaped
        (a lone `-` as `%2D`, so it never reads as no finding), any other value as compact JSON."""
        if "finding" not in ln or ln["finding"] == "":
            return "-"
        v = ln["finding"]
        if not isinstance(v, str):
            return esc(json.dumps(v, separators=(",", ":")))
        return "%2D" if v == "-" else esc(v)

    def note_shown(v):
        """The note on one line: a blank note as `-`, every line-break character folded to a space."""
        t = str(v)
        if t.strip() == "":
            return "-"
        return "".join(" " if len(("a" + c + "b").splitlines()) > 1 else c for c in t)

    for cid in cf.ids:
        ln = latest.get(cid)
        if ln is None:
            rows.append("%s none - - -" % cid)
            continue
        a += 1
        if ln.get("finding") == "false_positive":
            fp += 1
        elif ln["answer"] == "pass" and ("finding" not in ln or ln["finding"] == ""):
            p += 1
        else:
            fl += 1
        rows.append("%s %s %s %s %s" % (cid, ln["answer"], shown(ln), dash(ln.get("session")),
                                        note_shown(ln.get("note", ""))))
    first = "audit checks=%d answered=%d pass=%d fail=%d false_positive=%d" % (len(cf.ids), a, p, fl, fp)
    return Q.emit([first] + rows + ["bad_line %d" % n for n in bad], 1 if bad else 0)


def main(argv=None):
    argv = list(sys.argv[1:] if argv is None else argv)
    try:
        repo, slug, cmd, flags = parse(argv)
    except Usage as e:
        sys.stderr.write("qa_owner.py: %s\n" % str(e).replace("\n", " "))
        return 2
    ctx = Q.Ctx(repo, slug, flags.get("--check-file"), flags.get("--config"))
    if cmd == "prepare":
        return cmd_prepare(ctx)
    if cmd == "record":
        return cmd_record(ctx, flags)
    return cmd_audit(ctx)


if __name__ == "__main__":
    sys.exit(main())
