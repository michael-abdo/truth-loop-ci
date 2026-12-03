"""Loop glue in the truth child: claims C-GLUE-08, C-GLUE-09 and C-GLUE-10 of docs/specs/loop-glue-claims.md (lane
`child-kill`). review_resume swaps each lane review's Worktree line for the resume line; kill_sha (with kill_note)
ends exactly the four kill prompts with the KILL line K; kill_sha becomes the handoff's claims commit and the
returned review.sha.

TL is truth-loop.workflow.js beside this file; TRUTH_CHILD_WORKFLOW=<path to a scratch copy> points every row at
another text (the house pattern). TL0, the oracle (R17), is the same path at the doc's base 09ee981b, read by
`git show` and checked against the full sha256 the doc pins before any use. Every row runs TL0 and TL under the TL
stub of claims 0.3: the C-stub of test_truth_child_changes.py, imported with its row builder (stub_row), never a
pasted copy. TL0 reads none of the new args, so both runs get the same args and the same stub answers (the doc's
"same row").

Expected values come only from TL0's record for the same row, the doc's own texts (WTLINE_k, RESUME_k, K, the four
kill labels and the three check labels, read from section 0.1 at test time), the base facts of the truth-phases row
32a (09c reuses that row's setup and its carried names), and the args each row chose. Never from TL's own output;
the sample below serves the mutation sweep only.

Rows: fixtures/known-bad/C-GLUE-08.child-kill.json, C-GLUE-09.child-kill.json, C-GLUE-10.child-kill.json (each row
with why, setup, expect and today; each file with its mutants). Rows-listed guard (R10): a claim's row list is the
union of the doc's rows (parsed from the claim's Rows paragraph), this file's extension rows (a `-` suffix) and the
fixture's rows, so a doc row the fixture lacks, or a fixture row neither the doc nor this file names, reads red.

Can say NO (R6, R18). Each row test also runs its check with TL0 as the build (the null target): that must read
red. The mutation sweep plants each fault the doc names (fixture `mutants`, as find/replace edits) in a sample of
the glue written here from the doc as patches over TL0 (test-only, never shipped; house pattern SAMPLE_PATCHES): the
sample meets the named rows, the fault turns each named row red for its named reason and still parses; an `oracle`
entry perturbs one expected value instead (null-oracle: one word of RESUME_k or K, one character of kill_sha). A doc
mutant with no fixture entry gets a test of its own that reads red. Each mutant test ends with its first row on the
real TL, so it reads red until the build. write_sample(path) writes the sample out. A `neutral` mutant (RESUME on
`false`) runs its row's neutral twin instead: the same setup with review_resume false, which must give TL0's whole
record (TL0 meets it, so it is a mutant check, never a row). A row's note may be generated ({"each", "times"}) so a
200,000-character note stays out of the fixture file.

Red today by design: TL0 reads none of the new args, so every row reads red; each pairs a half that holds today
(every call, line, log or key the claim leaves alone equals TL0's) with a half that needs the build.
"""
import copy
import functools
import json
import os
import re
import shlex
import subprocess
import sys
import tempfile

import pytest

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)

from loop_glue_pins import resolve as resolve_base  # noqa: E402  the base by commit id, else by plugin tree hash
from test_truth_child_changes import (  # noqa: E402  explicit names only: the house C-stub, its row builder, helpers
    C32, FIXTURES, NODE_TIMEOUT, NOT_A_DELIBERATE_THROW, PLUGIN, apply_edits, child_text, holds_name, need, parses,
    read_file, run_child, sha_bytes, short, stub_row,
)
from test_truth_child_changes import fixture as changes_fixture  # noqa: E402  the truth-phases rows (32a's base facts)

CLAIMS_DOC = os.path.join(PLUGIN, "docs", "specs", "loop-glue-claims.md")
LANE = "child-kill"
TL0_COMMIT = "09ee981b3116bc5b6eb94227a89be8586c3dd5c4"  # the doc's Today: base 09ee981b of truth-loop/v2
TL0_SHA256 = "c4fc69e97b61b1728b35235d810b123bcbc5c1d870ea319cbc129b0307e19a3b"  # the doc's digest of TL0
C08, C09, C10 = "C-GLUE-08", "C-GLUE-09", "C-GLUE-10"
# this file's extension rows, beyond the doc's (a `-` suffix): none now. The two it once held became the doc's own rows
# (09m, a note with edge spaces: the doc names a trimmed note a violation; 10f, 10d's kept files out of sorted order:
# 10d's are already sorted, so a sort would pass it), so the doc and this file agree on every row. A row the doc lacks
# but this file needs goes in a list here, named with a `-` suffix
EXT_ROWS = {C08: [], C09: [], C10: []}
CARRIED_ROW = "32a"  # the truth-phases row whose base facts carry names (the doc's 09c)
HANDOFF_END = "<<'PY'"
RUN_LOG = "run command (repo root): "  # the log line the doc's handoff rules name
ABSENT = object()


# ---- the doc, the oracle's text (section 0.1) ----------------------------------------------------------------------
@functools.lru_cache(maxsize=None)
def doc_lines():
    return read_file(CLAIMS_DOC).split("\n")


def doc_bullet(start):
    """The doc's one bullet that starts with `start`, its continuation lines joined by single spaces."""
    lines = doc_lines()
    hits = [i for i, line in enumerate(lines) if line.startswith(start)]
    assert len(hits) == 1, f"the doc holds {len(hits)} bullets starting {start!r} (want exactly one)"
    i, out = hits[0], [lines[hits[0]]]
    while i + 1 < len(lines) and lines[i + 1].startswith("  ") and not lines[i + 1].strip().startswith("```"):
        i += 1
        out.append(lines[i].strip())
    return " ".join(out)


def doc_fence_line(start):
    """The one line of the ```text fence right under the doc's bullet `start` (WTLINE_k and RESUME_k: one line)."""
    lines = doc_lines()
    hits = [i for i, line in enumerate(lines) if line.startswith(start)]
    assert len(hits) == 1, f"the doc holds {len(hits)} bullets starting {start!r} (want exactly one)"
    i = hits[0]
    assert lines[i + 1] == "  ```text" and lines[i + 3] == "  ```", f"{start!r}: not a one-line ```text fence"
    assert lines[i + 2].startswith("  ") and not lines[i + 2].startswith("   "), f"{start!r}: fence line indent"
    return lines[i + 2][2:]


def doc_section(cid):
    text = "\n".join(doc_lines())
    heads = [m.start() for m in re.finditer(rf"^#### {re.escape(cid)} · ", text, re.M)]
    assert len(heads) == 1, f"the doc defines {cid} {len(heads)} times (want once)"
    body = text.index("\n", heads[0]) + 1  # past the claim's own heading line
    nxt = re.search(r"^#{2,4} ", text[body:], re.M)
    return text[heads[0]: body + nxt.start()] if nxt else text[heads[0]:]


def doc_part(cid, head, until):
    """The words of the claim's `**<head>.**` paragraph up to `**<until>.**`, whitespace collapsed."""
    sec = doc_section(cid)
    a = sec.index(f"**{head}.**") + len(f"**{head}.**")
    return " ".join(sec[a: sec.index(f"**{until}.**", a)].split())


def doc_rows(cid):
    n = cid.rsplit("-", 1)[1]
    return sorted(set(re.findall(rf"\b{n}[a-z]\b", doc_part(cid, "Rows", "Violation"))))


def doc_mutants(cid):
    return [x.strip() for x in doc_part(cid, "Mutants", "Tautology").rstrip(".").split("; ")]


def kill_labels():
    """The four kill prompts (section 0.1), by label; each fallback call of the same label counts."""
    labels = re.findall(r"`([^`]*)`", doc_bullet("- **The four kill prompts:**"))
    assert len(labels) == 4, f"the doc's four kill prompts read as {labels}"
    return labels


def check_labels():
    """The three check prompts (section 0.1), by label."""
    labels = re.findall(r"`([^`]*)`", doc_bullet("- **The check prompts:**").split(". ")[0])
    assert len(labels) == 3, f"the doc's check prompts read as {labels}"
    return labels


def wt(args, step):  # WT(s) of section 0.1
    return f"{args['repo']}/.claude/worktrees/truth-{args['slug']}-{step}"


def br(args, step):  # BR(s) of section 0.1
    return f"truth/{args['slug']}-{step}"


def perturbed(text, swap, what):
    """A null-oracle entry: one expected value with one word (or character) changed."""
    if not swap:
        return text
    old, new = swap
    assert old in text, f"null-oracle {what}: {old!r} is not in the expected value"
    return text.replace(old, new, 1)


PLACEHOLDER = re.compile(r"\$\{[^}]*\}")


def fill(template, subs, what):
    """The doc's text with every `${...}` placeholder filled in ONE pass: a value that holds `${...}` text (a note that
    says `${kill_sha}`) stays as written, whatever order `subs` lists. A key the text lacks, or a placeholder `subs` does
    not fill, fails loud."""
    for k in subs:
        assert k in template, f"{what}: the doc's text lacks {k}"
    unfilled = [x for x in PLACEHOLDER.findall(template) if x not in subs]
    assert not unfilled and "${" not in PLACEHOLDER.sub("", template), \
        f"{what}: the doc's text holds a placeholder this test does not fill: {unfilled or template}"
    return PLACEHOLDER.sub(lambda m: subs[m.group(0)], template)


def wtline(args, k):
    """WTLINE_k: TL0's lane line for lane k (TB = the lane run's tests branch, truth/<slug>-tests)."""
    return fill(doc_fence_line("- **WTLINE_k:**"), {
        "${repo}": args["repo"], "${BR('review-' + k)}": br(args, "review-" + k),
        "${WT('review-' + k)}": wt(args, "review-" + k), "${TB}": br(args, "tests")}, "WTLINE_k")


def resume_line(args, k, oracle=None):
    """RESUME_k, exactly the doc's one line, filled for lane k."""
    text = perturbed(doc_fence_line("- **RESUME_k**"), (oracle or {}).get("resume_replace"), "RESUME_k")
    return fill(text, {"${WT('review-' + k)}": wt(args, "review-" + k), "${BR('review-' + k)}": br(args, "review-" + k),
                       "${TB}": br(args, "tests")}, "RESUME_k")


def k_line(args, oracle=None):
    """K: `KILL ${kill_sha}`, or `KILL ${kill_sha} ${kill_note}` with the note present (the doc's two forms)."""
    forms = re.findall(r"`([^`]*)`", doc_bullet("- **K** (the KILL line):"))
    assert len(forms) == 2 and "${kill_note}" not in forms[0] and "${kill_note}" in forms[1], f"K reads as {forms}"
    note = "kill_note" in args
    text = perturbed(forms[1] if note else forms[0], (oracle or {}).get("k_replace"), "K")
    subs = {"${kill_sha}": args["kill_sha"]}
    if note:
        subs["${kill_note}"] = args["kill_note"]
    return fill(text, subs, "K")


def rel(x, args):
    """rel(x) of section 0.1: x after TL's own prefix strip."""
    s = str(x)
    for p in (wt(args, "review"), wt(args, "tests"), wt(args, "claims"), args["repo"]):
        if s.startswith(p + "/"):
            s = s[len(p) + 1:]
    return s


def drop(xs, regression, args):
    """drop(X) of section 0.1: X without every entry whose rel is listed; the rest keep order and repeats."""
    return [x for x in xs if rel(x, args) not in set(regression)]


def J(x):  # J(x) of section 0.1
    return json.dumps(x, separators=(",", ":"), ensure_ascii=False)


# ---- TL0 -----------------------------------------------------------------------------------------------------------
@functools.lru_cache(maxsize=None)
def tl0_text():
    """TL0 by `git show` at the doc's base, checked against the doc's full digest before any use."""
    p = subprocess.run([need("git"), "-C", HERE, "show", f"{resolve_base(TL0_COMMIT)}:./truth-loop.workflow.js"],
                       capture_output=True, timeout=NODE_TIMEOUT)
    assert p.returncode == 0, f"git show {TL0_COMMIT[:8]}: exit {p.returncode}: {p.stderr[-400:]!r}"
    assert sha_bytes(p.stdout) == TL0_SHA256, "the base text is not the one the doc pins (TL0's sha256)"
    return p.stdout.decode("utf-8")


@functools.lru_cache(maxsize=None)
def tl0_hard_rules():
    """TL0's own hard rules (its SAFETY text), the end of every kill prompt before K."""
    found = re.findall(r"^const SAFETY = `([^`]*)`$", tl0_text(), re.M)
    assert len(found) == 1, f"TL0 holds {len(found)} SAFETY texts"
    return found[0]


# ---- fixtures and rows ---------------------------------------------------------------------------------------------
def my_fixture(cid):
    """The claim's B_f record; a missing file reads as no rows, so every doc row of that claim reads red."""
    path = os.path.join(FIXTURES, f"{cid}.{LANE}.json")
    if not os.path.isfile(path):
        return {"rows": {}, "mutants": []}
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def row_params(cid):
    return sorted(set(doc_rows(cid)) | set(EXT_ROWS[cid]) | set(my_fixture(cid).get("rows", {})))


NUMBER_WORDS = {"one": 1, "two": 2, "three": 3, "four": 4, "five": 5, "six": 6, "seven": 7, "eight": 8, "nine": 9,
                "ten": 10}


def mutant_word_count(item):
    """How many mutants a doc item names: `(four mutants)` says four, no such words say one. A count this test cannot
    read (`(a few mutants)`) gives None, which no fixture can cover, so the item reads red rather than counting as one."""
    m = re.search(r"\((\w+) mutants\)", item)
    if not m:
        return 1
    return NUMBER_WORDS.get(m.group(1)) or (int(m.group(1)) if m.group(1).isdigit() else None)


def mutant_covered(cid, item):
    """A doc mutant counts as covered by its fixture entries, as many as the item says (each entry carries the doc's
    own words in `doc`). The one mutant the doc hands to another claim's row (RESUME on `false`, 04e) has an entry of
    its own here too: a neutral twin of row 08a (see neutral_problems)."""
    n = len([m for m in my_fixture(cid).get("mutants", []) if m.get("doc") == item])
    want = mutant_word_count(item)
    return want is not None and n >= want


def mutant_params(cid):
    names = [m["name"] for m in my_fixture(cid).get("mutants", [])]
    return names + [f"doc-mutant-{i + 1}-has-no-entry" for i, item in enumerate(doc_mutants(cid))
                    if not mutant_covered(cid, item)]


def guard_problems(cid, name):
    p = []
    if name not in doc_rows(cid) and name not in EXT_ROWS[cid]:
        p.append(f"{name}: a fixture row that neither the doc's {cid} Rows nor this file's extension list names")
    if name in EXT_ROWS[cid] and "-" not in name:
        p.append(f"{name}: an extension row without a '-' suffix")
    rows = my_fixture(cid).get("rows", {})
    if name not in rows:
        p.append(f"{name}: missing from fixtures/known-bad/{cid}.{LANE}.json (rows-listed guard)")
    else:
        lack = [k for k in ("why", "setup", "expect", "today") if k not in rows[name]]
        if lack:
            p.append(f"{name}: the descriptor lacks {lack}")
    return p


def expand(x):
    """A generated string in a setup: {"each": "M%06d,", "times": 25000} stands for the 200,000 characters
    "M000000,M000001,..." (a long note stays out of the fixture file). Every other value passes through as written."""
    if isinstance(x, dict) and set(x) == {"each", "times"}:
        return "".join(x["each"] % i for i in range(x["times"]))
    if isinstance(x, dict):
        return {k: expand(v) for k, v in x.items()}
    if isinstance(x, list):
        return [expand(v) for v in x]
    return x


def resolved_setup(cid, name, override=None):
    """The row's setup for stub_row; `from_carried_row` starts from that truth-phases row's own setup; `override` puts
    other arg values on top (a neutral twin); generated strings are expanded last."""
    setup = copy.deepcopy(my_fixture(cid)["rows"][name]["setup"])
    src = setup.pop("from_carried_row", None)
    if src is None:
        out = setup
    else:
        out = copy.deepcopy(changes_fixture(C32)["rows"][src]["setup"])
        out.setdefault("args", {}).update(setup.pop("args", {}))
        out.update(setup)
    out.setdefault("args", {}).update(override or {})
    return expand(out)


def labelled(rec, label):
    return [c for c in rec["calls"] if c["label"] == label]


# ---- whole-record checks (claims 0.4) ------------------------------------------------------------------------------
FIELDS = ("label", "model", "effort", "phase", "schema_keys")


def first_diff(got, want, ctx=40):
    """Where two prompts first differ: the line, the character, both lengths and a window around that character (a
    difference deep inside a long line, such as a note cut at 200 characters, shows, never hides behind the head)."""
    g, w = got.split("\n"), want.split("\n")
    for i, (a, b) in enumerate(zip(g, w)):
        if a != b:
            at = len(os.path.commonprefix([a, b]))
            lo = max(0, at - ctx)
            return (f"line {i}, character {at} (lengths {len(a)} vs {len(b)}): ...{a[lo: at + ctx]!r} vs "
                    f"...{b[lo: at + ctx]!r}")
    return f"{len(g)} lines vs {len(w)}: {short(g[len(w):], 160)!r} vs {short(w[len(g):], 160)!r}"


def calls_problems(base, build, rule):
    """The build's calls are TL0's, in order, field by field; each prompt equals rule(TL0's call) = (expected prompt,
    what that is), or rule gives None where another check reads that prompt."""
    p = []
    tc, bc = base["calls"], build["calls"]
    if len(bc) != len(tc):
        p.append(f"the build makes {len(bc)} calls, TL0 {len(tc)}: {[c['label'] for c in bc]} vs "
                 f"{[c['label'] for c in tc]}")
    for i, (b, t) in enumerate(zip(bc, tc)):
        bad = [f for f in FIELDS if b[f] != t[f]]
        if bad:
            p.append(f"call {i} ({t['label']}): {bad} differ from TL0's: {[b[f] for f in bad]} vs "
                     f"{[t[f] for f in bad]}")
            continue
        want = rule(t)
        if want is not None and b["prompt"] != want[0]:
            p.append(f"call {i} ({t['label']}): the prompt is not {want[1]} ({first_diff(b['prompt'], want[0])})")
    return p


def count_problems(base, build, wanted):
    """Equal counts on both sides, exactly as the row wants (T2: a missing call never passes)."""
    p = []
    for label, n in wanted.items():
        tn, bn = len(labelled(base, label)), len(labelled(build, label))
        if not tn == bn == n:
            p.append(f"{label}: {bn} calls on the build, {tn} on TL0, the row wants {n} (equal counts)")
    return p


def need_problems(base, build, labels):
    p = []
    for label in labels:
        tn, bn = len(labelled(base, label)), len(labelled(build, label))
        if not tn == bn >= 1:
            p.append(f"{label}: {bn} calls on the build, {tn} on TL0 (T2: equal counts, at least one)")
    return p


def throw_problems(base, build, exp):
    p = []
    want = exp.get("throw", False)
    if want is False and base["threw"] is not None:
        p.append(f"TL0 throws on this row ({short(base['threw'])}): not the doc's row (asserted on T)")
    if want is not False and (base["threw"] is None or base["threw_name"] in NOT_A_DELIBERATE_THROW
                              or not str(base["threw"]).startswith(want["starts"])):
        p.append(f"TL0 does not throw {want['starts']!r} on this row (asserted on T): {short(base['threw'])}")
    if (build["threw"], build["threw_name"]) != (base["threw"], base["threw_name"]):
        p.append(f"the throw differs from TL0's: {short(build['threw'])!r} ({build['threw_name']}) vs "
                 f"{short(base['threw'])!r} ({base['threw_name']})")
    return p


def logs_problems(build, want):
    if build["logs"] == want:
        return []
    extra = [x for x in build["logs"] if x not in want][:3]
    lost = [x for x in want if x not in build["logs"]][:3]
    return [f"the logs differ from the expected: {short(extra)} vs {short(lost)} ({len(build['logs'])} vs {len(want)})"]


def dict_diff(got, want):
    if isinstance(got, dict) and isinstance(want, dict):
        return sorted(k for k in set(got) | set(want) if got.get(k, ABSENT) != want.get(k, ABSENT))
    return ["<the whole value>"]


def returned_problems(base, build):
    if build["returned"] == base["returned"]:
        return []
    return [f"returned differs from TL0's in {dict_diff(build['returned'], base['returned'])}"]


# ---- C-GLUE-08 -----------------------------------------------------------------------------------------------------
def problems_08(base, build, exp, args, oracle):
    p = []
    keys = [u["key"] for u in args["test_units"]]
    if sorted(exp["review_calls"]) != sorted(keys):
        p.append(f"the row's review_calls {sorted(exp['review_calls'])} do not name every lane {sorted(keys)}")
    if min(exp["review_calls"].values(), default=0) < 1:
        p.append("the row wants a lane with no review call (T2: at least one)")
    p += count_problems(base, build, {f"review:{k}": n for k, n in exp["review_calls"].items()})
    p += need_problems(base, build, exp.get("need_labels", []))
    swap = {k: (wtline(args, k), resume_line(args, k, oracle)) for k in keys}

    def rule(t):
        label = t["label"] or ""
        k = label[len("review:"):] if label.startswith("review:") else None
        if k not in swap:
            return t["prompt"], "TL0's prompt"
        lines = t["prompt"].split("\n")
        at = [j for j, line in enumerate(lines) if line == swap[k][0]]
        if len(at) != 1:
            p.append(f"TL0's {label} prompt holds WTLINE_{k} {len(at)} times (asserted on T: want exactly once)")
            return None
        lines[at[0]] = swap[k][1]
        return "\n".join(lines), f"TL0's prompt with WTLINE_{k} swapped for RESUME_{k} at line {at[0]}"

    p += calls_problems(base, build, rule)
    p += throw_problems(base, build, exp)
    p += logs_problems(build, base["logs"])
    p += returned_problems(base, build)
    return p


# ---- C-GLUE-09 -----------------------------------------------------------------------------------------------------
def carried_order_problems(base, build, K):
    """09c: the re-check and judge prompts hold the carried text, then the hard rules, then K as the last line."""
    p = []
    names = changes_fixture(C32)["rows"][CARRIED_ROW]["expect"]
    rules = tl0_hard_rules()
    for label, key in (("claims-recheck", "recheck_names"), ("equivalents-judge", "judge_names")):
        pairs = list(zip(labelled(base, label), labelled(build, label)))
        if not pairs:
            p.append(f"{label}: no call to read the carried text in")
        for n, (t, b) in enumerate(pairs):
            T, P = t["prompt"], b["prompt"]
            want = names.get(key) or []
            lack = [x for x in want if not holds_name(T, x)]
            if not want or lack:
                p.append(f"{label} {n}: TL0's prompt lacks the carried names {lack} (asserted on T)")
            if not T.endswith("\n" + rules):
                p.append(f"{label} {n}: TL0's prompt does not end with the hard rules (asserted on T)")
            body = P[: -len("\n" + K)] if P.endswith("\n" + K) else P
            names_at = [body.rfind(x) for x in want]  # every carried name sits before the hard rules
            rules_at = P.rfind("\n" + rules + "\n")
            last = P.split("\n")[-1]
            if last != K or rules_at < 0 or not all(0 <= q < rules_at for q in names_at):
                p.append(f"{label} {n}: not the carried text, then the hard rules, then K as the last line "
                         f"(names at {names_at}, hard rules at {rules_at}, last line {short(last, 80)!r})")
    return p


def problems_09(base, build, exp, args, oracle):
    p = []
    K = k_line(args, oracle)
    kills = kill_labels()
    if sorted(exp["kill_calls"]) != sorted(kills):
        p.append(f"the row's kill_calls {sorted(exp['kill_calls'])} are not the doc's four kill prompts "
                 f"{sorted(kills)}")
    if sum(exp["kill_calls"].values()) < 1:
        p.append("the row wants no kill prompt call at all (T2: at least one)")
    p += count_problems(base, build, exp["kill_calls"])
    p += need_problems(base, build, exp.get("need_labels", []))
    if "note_len" in exp and len(args.get("kill_note", "")) != exp["note_len"]:
        p.append(f"the row's note holds {len(args.get('kill_note', ''))} characters, not {exp['note_len']}")

    def rule(t):
        if t["label"] in kills:
            return t["prompt"] + "\n" + K, "TL0's prompt, a line break, then K"
        if t["label"] == "handoff":
            return None  # the handoff prompt is C-GLUE-10's
        return t["prompt"], "TL0's prompt"

    p += calls_problems(base, build, rule)
    p += throw_problems(base, build, exp)
    p += logs_problems(build, base["logs"])
    if exp.get("carried"):
        p += carried_order_problems(base, build, K)
    return p


# ---- C-GLUE-10 -----------------------------------------------------------------------------------------------------
def handoff_words(prompt, who):
    """(index, words, error) of the handoff line: its POSIX shell words before <<'PY' (cd W && python3 - W RUN CFG)."""
    lines = prompt.split("\n")
    at = [j for j, line in enumerate(lines) if line.startswith("cd ") and line.endswith(" " + HANDOFF_END)]
    if len(at) != 1:
        return None, None, f"{who}'s handoff prompt holds {len(at)} handoff lines (want exactly one)"
    try:
        words = shlex.split(lines[at[0]][: -len(HANDOFF_END)])
    except ValueError as e:
        return None, None, f"{who}'s handoff line does not split into shell words: {e}"
    if len(words) != 8 or words[0] != "cd" or words[2:5] != ["&&", "python3", "-"]:
        return None, None, f"{who}'s handoff line is not `cd W && python3 - W RUN CFG`: {short(words, 200)}"
    return at[0], words, None


def command_line(prompt):
    lines = prompt.split("\n")
    at = [j for j, line in enumerate(lines) if "claims_check.py" in line]
    return (at[0], lines) if len(at) == 1 else (None, lines)


def drop_pairs(prompt, regression):
    """The doc's pair rule on one check prompt (10d): each adjacent (--tests, <wt>/<f>) pair with f listed goes, <wt>
    being the worktree the command line names (its --root). (prompt, pairs removed), or (None, 0) without one command
    line."""
    at, lines = command_line(prompt)
    if at is None:
        return None, 0
    words = lines[at].split(" ")
    root = words[words.index("--root") + 1] if "--root" in words[:-1] else None
    gone = {f"{root}/{f}" for f in regression}
    out, j, hit = [], 0, 0
    while j < len(words):
        if words[j] == "--tests" and j + 1 < len(words) and words[j + 1] in gone:
            j, hit = j + 2, hit + 1
            continue
        out.append(words[j])
        j += 1
    lines[at] = " ".join(out)
    return "\n".join(lines), hit


def relF0(base, args):
    """relF0 of section 0.1: the files of TL0's claims-check-final command line, without the WT('review')/ prefix."""
    finals = labelled(base, "claims-check-final")
    at, lines = command_line(finals[0]["prompt"]) if finals else (None, [])
    if at is None:
        return None
    words = lines[at].split(" ")
    pre = wt(args, "review") + "/"
    out = [b for a, b in zip(words, words[1:]) if a == "--tests"]
    return [f[len(pre):] for f in out] if all(f.startswith(pre) for f in out) else None


def derived_run(base, args, regression, run0):
    """RUN' with listed files (the doc's handoff rule): test_command as given; else pytest over drop(relF0) when that
    is non-empty and all .py; else TL0's RUN."""
    if args.get("test_command"):
        return args["test_command"]
    files = drop(relF0(base, args) or [], regression, args)
    return "python3 -m pytest -q " + " ".join(files) if files and all(f.endswith(".py") for f in files) else run0


def problems_10(base, build, exp, args, oracle):
    p = []
    kill = perturbed(args["kill_sha"], (oracle or {}).get("kill_replace"), "kill_sha")
    regression = list(args.get("units_regression_files") or [])
    swap = (oracle or {}).get("s_replace")  # null-oracle: one file of S changed in the expected value
    if swap:
        assert swap[0] in regression, f"null-oracle S: {swap[0]!r} is not a listed file"
        regression = [swap[1] if x == swap[0] else x for x in regression]
    p += throw_problems(base, build, exp)
    th, bh = labelled(base, "handoff"), labelled(build, "handoff")
    if not len(th) == len(bh) == 1:
        return p + [f"handoff: {len(bh)} calls on the build, {len(th)} on TL0 (want exactly one each)"]
    T, P = th[0]["prompt"], bh[0]["prompt"]
    ti, tw, err = handoff_words(T, "TL0")
    if err:
        return p + [err + " (asserted on T)"]
    bi, bw, err = handoff_words(P, "the build")
    if err:
        return p + [err]
    tl, pl = T.split("\n"), P.split("\n")
    if (len(pl), bi) != (len(tl), ti):
        p.append(f"the handoff prompt's lines moved: {len(pl)} lines, handoff line at {bi}; TL0 {len(tl)}, at {ti}")
    else:
        p += [f"handoff prompt line {j} differs from TL0's: {short(a, 160)!r} vs {short(b, 160)!r}"
              for j, (a, b) in enumerate(zip(pl, tl)) if j != ti and a != b]
    p += [f"handoff line word {j} ({what}) differs from TL0's: {short(bw[j])!r} vs {short(tw[j])!r}"
          for j, what in enumerate(("cd", "W", "&&", "python3", "-", "W")) if bw[j] != tw[j]]
    cfg = json.loads(tw[7])
    if cfg.get("claims_commit") == kill:
        p.append("TL0's claims commit equals kill_sha (asserted on T: equality could hold by chance)")
    want = dict(cfg)
    want["claims_commit"] = kill
    if regression:
        want["test_files"] = drop(cfg["test_files"], regression, args)
        if want["test_files"] == cfg["test_files"]:
            p.append("TL0's CFG test_files hold no listed file (asserted on T)")
    if regression and not args.get("test_command") and not relF0(base, args):
        p.append("TL0's claims-check-final command line names no file under WT('review') (asserted on T: no relF0)")
    want_run = derived_run(base, args, regression, tw[6]) if regression else tw[6]
    if bw[6] != want_run:
        p.append(f"RUN' {short(bw[6])!r} is not {short(want_run)!r}")
    try:
        got = json.loads(bw[7])
    except ValueError:
        got = None
        p.append(f"CFG' is not JSON: {short(bw[7])!r}")
    if isinstance(got, dict):
        if list(got) != list(cfg):
            p.append(f"CFG' keys {list(got)} are not TL0's keys in TL0's order {list(cfg)}")
        diff = dict_diff(got, want)
        if diff:
            p.append(f"CFG' differs from the expected object in {diff}: "
                     f"{short([(k, got.get(k, '<absent>'), want.get(k, '<absent>')) for k in diff], 400)}")
        if bw[7] != J(want):
            p.append("CFG' is not J of the expected object (no spaces, TL0's key order)")
    elif got is not None:
        p.append(f"CFG' is not a JSON object: {short(bw[7])!r}")
    tr, gr = base["returned"], build["returned"]
    if not isinstance(tr, dict) or not isinstance(tr.get("review"), dict) or "sha" not in tr["review"]:
        p.append("TL0 returns no review.sha (asserted on T)")
    elif tr["review"]["sha"] == kill:
        p.append("TL0's review.sha equals kill_sha (asserted on T: equality could hold by chance)")
    elif not isinstance(gr, dict) or not isinstance(gr.get("review"), dict):
        p.append(f"the build returns no review: {short(gr)}")
    else:
        if gr["review"].get("sha", "<absent>") != kill:
            p.append(f"returned.review.sha {gr['review'].get('sha', '<absent>')!r} is not kill_sha {kill!r}")
        rest = copy.deepcopy(gr)
        rest["review"]["sha"] = tr["review"]["sha"]
        if rest != tr:
            inner = dict_diff(rest.get("review"), tr["review"]) if rest.get("review") != tr["review"] else []
            p.append(f"returned differs from TL0's beyond review.sha in {dict_diff(rest, tr)} (review: {inner})")
    if regression:  # 10d: the listed file also leaves the three check prompts, and K still ends the four kill prompts
        p += whole_with_regression(base, build, exp, args, regression, want_run)
    return p


def whole_with_regression(base, build, exp, args, regression, want_run):
    p = []
    K = k_line(args)
    kills, checks = kill_labels(), check_labels()
    p += count_problems(base, build, exp["kill_calls"])
    p += need_problems(base, build, checks)

    def rule(t):
        label = t["label"]
        if label == "handoff":
            return None  # read word by word above
        if label in checks:
            q, hit = drop_pairs(t["prompt"], regression)
            if not hit:
                p.append(f"TL0's {label} command line holds no listed pair (asserted on T)")
                return None
            if label in kills:
                return q + "\n" + K, "TL0's prompt minus the listed pairs, a line break, then K"
            return q, "TL0's prompt minus the listed pairs"
        if label in kills:
            return t["prompt"] + "\n" + K, "TL0's prompt, a line break, then K"
        return t["prompt"], "TL0's prompt"

    p += calls_problems(base, build, rule)
    runs = [x for x in base["logs"] if x.startswith(RUN_LOG)]
    if len(runs) != 1:
        p.append(f"TL0 logs {len(runs)} run command lines (asserted on T: want one)")
    p += logs_problems(build, [RUN_LOG + want_run if x.startswith(RUN_LOG) else x for x in base["logs"]])
    return p


CHECKS = {C08: problems_08, C09: problems_09, C10: problems_10}


# ---- one row -------------------------------------------------------------------------------------------------------
def run_pair(cid, name, text, tmp_path, override=None):
    """TL0 and `text` on one row: the same args (the row's, `override` on top) and the same stub answers, each run in a
    fresh folder. (TL0's record, the build's record, the stub row, the row's folder)."""
    work = tempfile.mkdtemp(prefix=f"{name}-", dir=str(tmp_path))
    repo = os.path.realpath(os.path.join(work, "repo"))
    os.makedirs(repo)
    row = stub_row(resolved_setup(cid, name, override), repo)
    base = run_child(os.path.join(work, "tl0"), tl0_text(), row)
    build = run_child(os.path.join(work, "build"), text, row)
    return base, build, row, work


def row_problems(cid, name, text, tmp_path, oracle=None):
    """(the ways `text` misses row `name`, the ways TL0 itself misses it: the null target, which must not be empty).
    Both runs get the same args and the same stub answers; each run gets a fresh folder."""
    guard = guard_problems(cid, name)
    if guard:
        return guard, ["the row is not well formed, so no run"]
    exp = my_fixture(cid)["rows"][name]["expect"]
    base, build, row, work = run_pair(cid, name, text, tmp_path)
    got = CHECKS[cid](base, build, exp, row["args"], oracle)
    if exp.get("repeat"):  # 09i: the same row run again gives the identical record (the workflow cache's key)
        again = run_child(os.path.join(work, "build-again"), text, row)
        if again != build:
            got.append(f"a repeat run of the same row gives another record (differs in {dict_diff(again, build)})")
    null = CHECKS[cid](base, base, exp, row["args"], oracle)
    return [f"{name}: {x}" for x in got], null


def assert_row(cid, name, tmp_path):
    probs, null = row_problems(cid, name, child_text(), tmp_path)
    assert null, f"{name}: TL0 itself meets this row, so the row cannot say no (null target, B_f)"
    assert not probs, "\n".join(probs)


def neutral_problems(cid, name, text, tmp_path, override):
    """The neutral twin of row `name` (C-GLUE-08's row 08a): its setup with the `override` args on top, here
    review_resume false. A neutral value changes nothing, so every call, the logs, the throw and `returned` equal TL0's
    whole record for the same row, with the row's own equal counts (at least one review call a lane) and, so the twin
    cannot pass by an empty swap, WTLINE_k in each of TL0's lane prompts (asserted on T). TL0 meets the twin, so it
    is no row and has no null target: it can say NO because a planted fault that reads `false` as resume turns it red."""
    guard = guard_problems(cid, name)
    if guard:
        return guard
    exp = my_fixture(cid)["rows"][name]["expect"]
    base, build, row, _ = run_pair(cid, name, text, tmp_path, override)
    p = count_problems(base, build, {f"review:{k}": n for k, n in exp["review_calls"].items()})
    for k in exp["review_calls"]:
        want = wtline(row["args"], k)
        for t in labelled(base, f"review:{k}"):
            n = t["prompt"].split("\n").count(want)
            if n != 1:
                p.append(f"TL0's review:{k} prompt holds WTLINE_{k} {n} times (asserted on T: want exactly once)")
    p += calls_problems(base, build, lambda t: (t["prompt"], "TL0's prompt"))
    p += throw_problems(base, build, {})
    p += logs_problems(build, base["logs"])
    p += returned_problems(base, build)
    return [f"{name} with {override}: {x}" for x in p]


# ---- the sample of the glue (test-only; written from the doc's section 0.1 as patches over TL0) ---------------------
SAMPLE_PATCHES = [
    ("const BR = (step) => `truth/${A.slug}-${step}`\n", r'''const BR = (step) => `truth/${A.slug}-${step}`
// ---- loop-glue sample (test-only, never shipped): written from the claims doc as patches over TL0 ----------------
const KILL_LINE = A.kill_sha === undefined ? '' : `\nKILL ${A.kill_sha}${A.kill_note === undefined ? '' : ` ${A.kill_note}`}`
const RESUME_ON = A.review_resume === true
const REGRESSION = new Set(Array.isArray(A.units_regression_files) ? A.units_regression_files : [])
const keepFile = (f) => !REGRESSION.has(f)
const resumeLine = (k, tb) => `Worktree (resume): ${WT('review-' + k)} on branch ${BR('review-' + k)} already exists from a review that stopped part way. Do not recreate or reset the worktree or the branch. First read its commits since ${tb} and its uncommitted diff. Keep the good commits; finish and commit the good edits; restore the rest with \`git checkout -- <file>\` (never stash). Then finish the whole review.`
'''),
    ("Worktree: git -C ${A.repo} worktree add -b ${BR('review-' + u.key)} ${WT('review-' + u.key)} ${tests.r.branch}\n",
     "${RESUME_ON ? resumeLine(u.key, tests.r.branch) : `Worktree: git -C ${A.repo} worktree add -b "
     "${BR('review-' + u.key)} ${WT('review-' + u.key)} ${tests.r.branch}`}\n"),
    ("const testFiles1 = (tests.r.test_files || []).map(rel).filter(isTestFile)\n",
     "const testFiles1 = (tests.r.test_files || []).map(rel).filter(isTestFile).filter(keepFile)\n"),
    ("tests.r.test_files) || []).map(rel).filter(isTestFile)\n",
     "tests.r.test_files) || []).map(rel).filter(isTestFile).filter(keepFile)\n"),
    ("const check2 = await agent(claimsCheckPromptFixed(WT('review'), review.branch), {",
     "const check2 = await agent(claimsCheckPromptFixed(WT('review'), review.branch) + KILL_LINE, {"),
    ("${SAFETY}`, { label: 'claims-check-spec',", "${SAFETY}${KILL_LINE}`, { label: 'claims-check-spec',"),
    ("${CARRIED_CLAIMS_TEXT}\n${SAFETY}`\n", "${CARRIED_CLAIMS_TEXT}\n${SAFETY}${KILL_LINE}`\n"),
    ("${CARRIED_MUTANTS_TEXT}\n${SAFETY}`\n", "${CARRIED_MUTANTS_TEXT}\n${SAFETY}${KILL_LINE}`\n"),
    ("const handoffTestFiles = A.test_command ? relTestFiles : (review.final_test_files && review.final_test_files.length"
     " ? review.final_test_files : relTestFiles).map(rel)\n",
     "const handoffTestFiles = (A.test_command ? relTestFiles : (review.final_test_files && review.final_test_files.length"
     " ? review.final_test_files : relTestFiles).map(rel)).filter(keepFile)\n"
     "if (A.kill_sha !== undefined) review.sha = A.kill_sha\n"),
]


@functools.lru_cache(maxsize=None)
def sample_text():
    return apply_edits(tl0_text(), SAMPLE_PATCHES, "sample")


def write_sample(path):
    """Write the sample out, e.g. to run every row on it: TRUTH_CHILD_WORKFLOW=<path> (all rows green)."""
    with open(path, "w", encoding="utf-8") as f:
        f.write(sample_text())


def mutant_run(cid, m, row, text, tmp_path, oracle=None):
    """The problems `text` has on the entry's row: the row itself, or, for a `neutral` entry, the row's neutral twin
    (the row's setup with the entry's `args` on top)."""
    if m.get("neutral"):
        return neutral_problems(cid, row, text, tmp_path, m["args"])
    return row_problems(cid, row, text, tmp_path, oracle=oracle)[0]


def check_mutant(cid, name, tmp_path):
    """A mutant entry: every named row holds on the sample, turns red on the planted fault (or the perturbed oracle)
    for the named reason, and (red today by design) the first named row holds on the real TL."""
    fx = my_fixture(cid)
    found = [m for m in fx.get("mutants", []) if m["name"] == name]
    assert len(found) == 1, f"{cid} {name}: a mutant the doc names has no fixture entry (or the name repeats, or the " \
                            f"doc's count word reads as none); the doc's mutants: {doc_mutants(cid)}"
    m = found[0]
    if "doc" in m:
        assert m["doc"] in doc_mutants(cid), f"{name}: the doc phrase {m['doc']!r} is not one of the doc's {cid} " \
                                             f"mutants"
        n = cid.rsplit("-", 1)[1]
        named = set(re.findall(rf"\b{n}[a-z]\b", m["doc"]))
        assert named <= set(m.get("rows", [])), f"{name}: the doc's item names rows {sorted(named)}, the entry runs " \
                                                f"{m.get('rows')}"
    assert m.get("rows"), f"{name}: no rows named"
    assert m.get("problem_contains"), f"{name}: no problem_contains (an empty text sits in every problem, so any " \
                                      f"reason for the red would do)"
    if m.get("neutral"):
        assert m.get("args"), f"{name}: a neutral entry needs the args of its twin"
    see = m.get("see")  # the doc hands the mutant to another claim's row: that row must exist in the doc
    if see:
        assert f"{see['claim']}'s {see['row']}" in m.get("doc", ""), f"{name}: the doc item does not name {see}"
        assert see["row"] in doc_rows(see["claim"]), f"{name}: the doc's {see['claim']} Rows do not list {see['row']}"
    sample = sample_text()
    for r in m["rows"]:
        good = mutant_run(cid, m, r, sample, tmp_path)
        assert not good, f"the sample misses row {r} (a row no build could meet?): {good}"
    edits = [(e["find"], e["replace"]) for e in m.get("edits", [])]
    assert edits or m.get("oracle"), f"{name}: neither a planted fault nor a perturbed oracle"
    bad = apply_edits(sample, edits, name) if edits else sample
    if edits:
        ok, err = parses(bad, tempfile.mkdtemp(prefix="parse-", dir=str(tmp_path)))
        assert ok, f"{name} does not parse (a syntax error never counts as the kill): {err}"
    for r in m["rows"]:
        probs = mutant_run(cid, m, r, bad, tmp_path, oracle=m.get("oracle"))
        assert probs, f"{name} survives row {r} (UNKNOWN: the row cannot say no to this fault)"
        assert any(m["problem_contains"] in x for x in probs), f"{name} turns row {r} red for another reason: {probs}"
    today, _ = row_problems(cid, m["rows"][0], child_text(), tmp_path)
    assert not today, "red today by design (TL is not built yet): " + "\n".join(today)


# ---- tests ---------------------------------------------------------------------------------------------------------
@pytest.mark.parametrize("name", row_params(C08))
def test_C_GLUE_08_review_resume_swaps_each_lane_worktree_line_in_place(tmp_path, name):
    """@claim C-GLUE-08 · rows 08a-08d: with review_resume true, every `review:<k>` call (each lane, each fallback
    call; equal counts on both sides) is TL0's prompt with its one WTLINE_k line replaced by RESUME_k at the same
    index (both lines as the doc writes them); every other call, the logs, the throw and `returned` equal TL0's for
    the same row. TL0 itself reads red on every row (null target)."""
    assert_row(C08, name, tmp_path)


@pytest.mark.parametrize("name", mutant_params(C08))
def test_C_GLUE_08_mutants_of_the_sample_turn_their_rows_red(tmp_path, name):
    """@claim C-GLUE-08 · can say NO: each fault the doc names (kept beside, the merged review's worktree, the first
    lane only, stash allowed, the line in tests lanes, a lane found by key prefix), the line moved, and one perturbed
    word of RESUME_k turn their rows red. `RESUME on false` (the doc hands it to C-GLUE-04's 04e, whose row is listed
    in the doc) gets a kill here too: row 08a's neutral twin, review_resume false, must give TL0's whole record."""
    check_mutant(C08, name, tmp_path)


@pytest.mark.parametrize("name", row_params(C09))
def test_C_GLUE_09_kill_sha_ends_exactly_the_four_kill_prompts_with_K(tmp_path, name):
    """@claim C-GLUE-09 · rows 09a-09m: with kill_sha present, each call to the four kill prompts (fallback calls
    included; equal counts on both sides, as the row wants) is TL0's prompt + a line break + K (the doc's K, the note
    verbatim: 09g quotes, 09j 200,000 characters, 09k tab, double spaces, backslash, `$` patterns, `${kill_sha}`,
    combining accent, ligature, escape and U+2028, 09l one space, 09m edge spaces); every other call but `handoff`
    equals TL0's; the logs equal TL0's; a throw equals TL0's. 09c: the carried text, then the hard rules, then K
    last. 09i: a repeat run gives the identical record."""
    assert_row(C09, name, tmp_path)


@pytest.mark.parametrize("name", mutant_params(C09))
def test_C_GLUE_09_mutants_of_the_sample_turn_their_rows_red(tmp_path, name):
    """@claim C-GLUE-09 · can say NO: each kill prompt without K, K before the hard rules, K on the base-read prompt,
    K twice on a fallback call, the note cut (at 200, 65,536 or 100,000 characters), escaped, trimmed, tidied (a tab,
    double spaces, a backslash and `n`, `$` patterns, Unicode form, control characters, U+2028, `${kill_sha}` filled)
    or a blank note read as none, plus K before the carried text, K on other prompts, K twice, the note first, built
    in or `undefined`, a clock stamp, and one perturbed word of K turn their rows red."""
    check_mutant(C09, name, tmp_path)


@pytest.mark.parametrize("name", row_params(C10))
def test_C_GLUE_10_kill_sha_becomes_the_claims_commit_and_review_sha(tmp_path, name):
    """@claim C-GLUE-10 · rows 10a-10f: with kill_sha present, CFG' (the handoff line's last shell word, read as JSON)
    equals TL0's CFG except claims_commit = kill_sha, same keys in the same order, and CFG' = J of it; RUN' and the
    other words and lines of the handoff prompt equal TL0's; returned.review.sha = kill_sha and the rest of
    `returned` equals TL0's whole. 10e: a 40-character kill_sha stays whole. 10d and 10f add a listed regression file:
    CFG' holds both changes (10f: with the kept files out of sorted order), RUN' drops the file, and the three check
    prompts lose its pair (two of them then end with K)."""
    assert_row(C10, name, tmp_path)


@pytest.mark.parametrize("name", mutant_params(C10))
def test_C_GLUE_10_mutants_of_the_sample_turn_their_rows_red(tmp_path, name):
    """@claim C-GLUE-10 · can say NO: the claims commit untouched, only CFG changed, kill_sha only when review.sha
    is empty, kill_sha cut to 7 characters, test_files reordered or sorted, a moved or added CFG key, RUN changed, K on
    the handoff prompt, one perturbed character of kill_sha and one perturbed file of S each turn their rows red."""
    check_mutant(C10, name, tmp_path)
