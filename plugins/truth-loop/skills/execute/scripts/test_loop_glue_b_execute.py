"""execute.workflow.js's opt-in blind lens: tests for C-GLB-11, C-GLB-12 and C-GLB-13 of
docs/specs/loop-glue-b-claims.md (lane `execute`; sections 0.1-0.6, 1, 5 and 6 of that doc).

EX = execute.workflow.js beside this file; EXECUTE_WORKFLOW=<path> points every test at another text (the mutation
sweep, or the sample that write_sample(path) writes: every test reads green on it). EX0 = the same file at base
f9a7988a of truth-loop/v2, read by `git show` (replace refs off) and checked against the full sha256 the claims header
pins before any use.

Evidence (0.4: E3 + E1). Each run is a separate node process in a fresh temp folder, 60 s at most (a timeout reads
red, never a retry: R13; node, git or python3 absent reads red, never a skip: R1):
- the stub runtime: the house EX stub (STUB_JS of test_handoff_anchor.py with slice A's patches, stub_js() of
  test_loop_glue_execute.py), imported, never pasted, plus two patches at anchors that each occur once: a row may name
  `undefined_args` (keys set to undefined in the parsed args before the Proxy wraps them, 0.3), and a label the row
  answers gets that answer whatever kind its prompt reads as (0.3: any label answered by the row).
- the integration rows of C-GLB-12 (12u, 12v, 12w, 12ac, 12ad): a temp git repo with fixed commit dates (the same
  commit ids in every run), where the anchored commit, HEAD and the working copy each hold another handoff (12ac: a
  replace ref on the handoff blob; 12ad: a second repo, an object store or a git setting the caller's environment
  names, each holding a forged handoff); the stub runs the authors relay's command for real (/bin/sh, cwd the repo,
  the row's env added), and every file of the repo, .git included, is compared before and after the run. The B_o of C-GLB-12 runs the same way on the repo that holds this plugin, at its HEAD,
  read only (its porcelain status and HEAD compared before and after, as the handoff-anchor live rows do).
- EX's own text: slice A's args scanner (args_uses), with EX0's nine names as its oracle.

Oracles (R17): EX0 on the same row, and for C-GLB-13 on the merged row row' (0.1); this doc's texts read at test time
(BLIND, SCOPED, AS, BS, checked where the doc says against EX0's own lines); the definitions of 0.1 written here (TP
and M, the refusal codes, V_blind, row', the label and log rewrites); RULE from the loop-glue claims doc (slice A's
reader); the rows' own answers and the stub's documented defaults (SUMMARY, PASS, BLOCK, read from the stub's text);
the rows, texts and statuses of the descriptors fixtures/known-bad/<claim id>.execute.json. Nothing expected comes from
EX's own output.

Can say NO (R6, R18): each row is a B_f; on EX0 (the null-target) every row the claim marks red today reads red. The
faults in each descriptor's `mutants` are planted in a sample of the change written here from the doc as patches over
EX0 (SAMPLE_PATCHES; test-only, never shipped, never the build): the sample meets every named row, each fault turns its
rows red for its named reason and still parses; an `oracle` entry perturbs one expected value instead.

Red today by design (0.4): EX = EX0 reads no blind_lens, so the bad rows of C-GLB-11 run on, and every row of C-GLB-12
and C-GLB-13 misses the authors relay and the fourth lens. The halves that hold today (C-GLB-11's same-record rows, its
order rows, its good row and its reads, row 12aa's one String.raw) each end with row 13a on EX, red until the build.
"""
import copy
import functools
import hashlib
import json
import os
import re
import subprocess
import tempfile

import pytest

from test_loop_glue_execute import resolve_base  # noqa: E402  the base by commit id, else by plugin tree hash (one resolver)
from test_handoff_anchor import (EXPORT_DECL, STATUSES, STUB_JS, clean_env, expand, git, live_state, node_path,
                                 snapshot)
from test_handoff_anchor import snap_diff as _snap_diff_all
from test_handoff_anchor import REPO as REPO_TOP
from test_loop_glue_execute import ALLOWED_ARGS as NINE
from test_loop_glue_execute import (CHECK_ARG, DIGEST, HANDOFF_ARG, OTHER, REPO_ARG, START, J, apply_edits, args_uses,
                                    labels, later_by_position, parses, relay_answer, rule, short, stub_js,
                                    unit_read_problems)

HERE = os.path.dirname(os.path.abspath(__file__))
PLUGIN = os.path.normpath(os.path.join(HERE, "..", "..", ".."))
EX_PATH = os.environ.get("EXECUTE_WORKFLOW") or os.path.join(HERE, "execute.workflow.js")
CLAIMS_DOC = os.path.join(PLUGIN, "docs", "specs", "loop-glue-b-claims.md")
FIXTURES = os.path.join(PLUGIN, "fixtures", "known-bad")
BASE_COMMIT = "f9a7988a52cb1e225893e8a00451b9519a1bc4bf"  # claims header: Today = base f9a7988a of truth-loop/v2
BASE_SHA256 = "8a478ae4fe43ae4ce75558a785443125c7bfb713b7607e9e21f2f189799a4bfa"  # claims header: EX at the base
NODE_TIMEOUT = 60  # seconds per stub run (0.4)
GIT_TIMEOUT = 60

C11, C12, C13 = "C-GLB-11", "C-GLB-12", "C-GLB-13"
ROWS = {  # the doc's rows (rows-listed guard, R10): a row the descriptor lacks reads red, so does a row it adds
    C11: "11a 11b 11c 11d 11e 11f 11g 11h 11i 11j 11k 11l 11m 11n 11o 11p 11q".split(),
    C12: ("12a 12b 12c 12d 12e 12f 12g 12h 12i 12s 12t 12t2 12ab 12j 12k 12l 12m 12n 12o 12o-err 12p 12q 12r 12u 12v "
          "12w 12x 12y 12z 12aa 12ac 12ad").split(),
    C13: "13a 13b 13c 13d 13e 13f 13g 13h 13i 13j 13k 13l 13m 13n 13o".split(),
}
MUTANTS = {  # the faults each claim names (mutants-listed guard, R10): a descriptor that drops one reads red,
    # and so does one that adds an entry this list lacks
    C11: ["null-target-ex0", "null-read-as-absent", "truthiness-read-as-true", "check-after-anchor-start",
          "check-before-todays-checks", "in-operator-presence", "blind-relay-for-false",
          "blind-call-before-the-anchor-for-false", "log-line-for-false", "reads-args-blindLens", "destructured-read",
          "another-message-for-a-bad-value", "a-string-thrown-for-a-bad-value", "a-log-line-before-the-refusal",
          "true-refused-like-a-bad-value", "absent-runs-the-lens", "check-before-the-unit-check",
          "check-before-the-legacy-check", "a-unit-key-read-in-every-run", "a-unit-key-read-in-a-true-run",
          "own-keys-of-args-read", "args-spread-into-a-copy", "args-aliased-before-the-read",
          "a-second-new-key-read-in-a-true-run", "null-oracle-status", "null-oracle-doc-row-dropped"],
    C12: ["null-target-ex0", "candidates-fable-opus-sonnet", "candidates-sonnet-opus-fable", "exact-name-matching",
          "review-key-counted", "claims-key-counted", "kill-rows-after-build-ignored", "blank-tests-value-taken",
          "non-string-read-through-J", "two-refusal-codes-merged", "refusal-thrown-as-a-string",
          "refusal-thrown-as-a-TypeError", "refusal-thrown-as-an-object-named-Error", "no-model-falls-back",
          "relay-with-a-phase", "relay-after-the-first-builder", "two-relays", "second-string-raw",
          "anchor-digest-in-the-relay-prompt", "program-reads-head", "program-reads-the-working-copy",
          "program-writes-in-the-repo", "program-passes-a-non-object", "no-blind-model-log-line",
          "log-line-before-the-refusal", "blind-lens-on-the-review-model", "prefix-match-only", "empty-parts-kept",
          "dot-splits-names", "underscore-splits-names", "dash-splits-names", "digit-splits-names",
          "split-on-space-comma-semicolon-plus", "split-on-word-breaks", "letters-only-parts",
          "no-break-space-taken-as-a-name", "no-model-checked-before-no-authors", "exit-any-falsy-value-passes",
          "exit-loose-equality", "exit-only-positive-refuses", "exit-missing-passes", "exit-checked-after-authors",
          "null-authors-checked-before-exit", "array-values-counted", "legacy-anchor-gets-no-relay",
          "program-keeps-strings-only", "program-keeps-three-keys", "relay-replace-refs-on", "relay-git-env-kept",
          "relay-git-env-partly-dropped", "null-oracle-model", "null-oracle-doc-row-dropped"],
    C13: ["null-target-ex0", "blind-lens-before-tests", "blind-lens-in-round-0-only", "tests-prior-in-its-scoped",
          "scoped-after-a-null-answer", "no-later-rule", "fail-closed-blocks", "gap-blocks", "fail-open-as-a-note",
          "null-answer-read-as-no-finding", "stub-pass-read-as-a-pass", "unknown-tag-read-as-gap",
          "no-fail-open-prefix", "blind-items-first", "status-blocked-by-blind", "round-line-counts-three",
          "falsy-answer-read-as-null", "blind-items-merged-into-the-tests-verdict", "blind-lens-on-the-review-model",
          "blind-effort-medium", "blind-schema-verdict", "blind-call-in-a-failed-unit", "tolerant-tag-case-blocks",
          "tolerant-tag-case-notes", "extra-keys-read-unreadable", "prior-shared-by-units", "problem-unchecked",
          "required-fix-unchecked", "finding-object-unchecked", "file-presence-only", "one-readable-finding-enough",
          "scoped-before-later", "later-rule-in-round-0-only", "prior-keeps-the-first-answer",
          "null-answer-resets-the-prior", "null-oracle-blind-word", "null-oracle-doc-row-dropped"],
}
TEXT_ROWS = {"11q", "12aa"}  # rows that read EX's text, not one run
HOLDS_TODAY = {"11a", "11b", "11c", "11d", "11m", "11n", "11o", "11p", "11q", "12aa"}  # each pairs with PAIR (0.4)
PAIR = (C13, "13a")  # a half that holds today pairs with this row, which needs the build (0.4)
CASE_KEYS = {"name", "why", "setup", "expect", "today"}
TEN = tuple(NINE) + ("blind_lens",)  # C-GLB-11 (d): the nine names of slice A plus the one new arg
BLIND_MSG = "execute: blind_lens must be true or false"
REFUSED = "execute: blind lens refused: "
CANDIDATES = ("opus", "fable", "sonnet")  # 0.1 M: the first of these that matches no part of TP
EMPTY_BLIND = {"findings": [], "evidence": "stub"}  # C-GLB-13 Rows: the blind lens's answer unless noted
ROUND_TAGS = ("", ":r1", ":r2")
TOKENS = {"@COMMIT@": START, "@DIGEST@": DIGEST, "@OTHER@": OTHER}

# Problem phrases (a mutant names the one its rows must show).
P_SAME_RECORD = "record differs from today's on the same row"
P_REFUSE = "the bad blind_lens was not refused before any call"
P_ORDER = "differs from today's record for this row (today's check speaks first)"
P_FIRST = "the first call is not anchor:start"
P_READS = "reads args outside the ten keys"
P_TEXT = "EX's text reads args outside the ten keys"
P_ROW = "returned differs from the doc's row"
P_DOCROWS = "differ from the doc's rows"
P_RELAY_POS = "the authors relay is not the one call right after anchor:start"
P_RELAY_OPTS = "the authors relay's options differ from the claim's"
P_RELAY_PROMPT = "the authors relay's prompt differs from the claim's"
P_ANSWER = "the authors program's answer differs from the committed authored_by"
P_WRITES = "the authors program changed the repo"
P_REFUSAL = "the refusal differs from the rule's"
P_NO_ERROR = "the thrown value is no Error"
P_MODEL = "the blind model differs from the rule's"
P_LOGS12 = "logs differ from the anchor line, then the blind-model line"
P_RAW = "String.raw literals"
P_ANCHOR_REFUSAL = "an anchor refusal differs from today's record"
P_LABELS13 = "labels differ from the merged row's with the blind calls inserted"
P_BLIND_OPTS = "the blind call's options differ from the claim's"
P_BLIND_PROMPT = "the blind prompt differs from BLIND + later rule + SCOPED"
P_CALL = "differs from the merged row's call"
P_TESTS_R = "the re-verify tests prompt differs from the merged row's read with the tests lens's own prior"
P_RETURNED13 = "returned differs from the merged row's"
P_STATUS = "a status outside today's four"
P_LOGS13 = "logs differ from the merged row's with the blind line and 4 verdicts"
P_THREW13 = "throw differs from the merged row's"

# ---- the EX stub (0.3): slice A's patched house runtime, plus two patches at anchors that occur once -----------------
STUB_B_PATCHES = (
    ("const parsedArgs = sc.args_absent ? undefined : innerParse(JSON.stringify(sc.args))\n",
     "const parsedArgs = sc.args_absent ? undefined : innerParse(JSON.stringify(sc.args))\n"
     "if (parsedArgs !== null && typeof parsedArgs === 'object' && Array.isArray(sc.undefined_args)) "
     "for (const k of sc.undefined_args) parsedArgs[k] = undefined\n"),
    ("  rec.answer = copy(answer)\n",
     "  if (rec.kind === 'other' && own(sc.answers, lab)) answer = copy(sc.answers[lab])\n  rec.answer = copy(answer)\n"),
    ("threw_name: String((e && e.name) || typeof e),\n",  # a throw's record also says whether the value is an Error
     "threw_name: String((e && e.name) || typeof e),\n    threw_is_error: e instanceof Error || "
     "e instanceof vm.runInContext('Error', ctx),\n"),
)


# git's own housekeeping (auto maintenance, started by an earlier git call of the fixture or of the program, detached) holds
# .git/objects/maintenance.lock for a moment; a run that sees it at one snapshot and not the other did not write the repo.
# GLB_12 [null-target-ex0] [program-reads-head] [12v] flaked on this (GHA run 47186422340); only that one name is ignored.
GIT_HOUSEKEEPING = {".git/objects/maintenance.lock"}
# The cause is now stopped too: every scratch repo gets maintenance.auto false and gc.auto 0 right after init (no_housekeeping).


def snap_diff(before, after):
    return _snap_diff_all({k: v for k, v in before.items() if k not in GIT_HOUSEKEEPING},
                          {k: v for k, v in after.items() if k not in GIT_HOUSEKEEPING})


@functools.lru_cache(maxsize=None)
def stub_b():
    return apply_edits(stub_js(), STUB_B_PATCHES, "the EX stub of slice B (0.3)")


@functools.lru_cache(maxsize=None)
def stub_constants():
    """SUMMARY, PASS and BLOCK as the house stub answers them (its own lines, evaluated by node)."""
    lines = [line for line in STUB_JS.split("\n") if re.match(r"const (SUMMARY|PASS|BLOCK) = \{", line)]
    assert len(lines) == 3, f"the house stub holds {len(lines)} of its SUMMARY, PASS and BLOCK lines, want 3"
    js = "\n".join(lines) + "\nprocess.stdout.write(JSON.stringify({ SUMMARY, PASS, BLOCK }))\n"
    p = subprocess.run([node_path(), "-e", js], capture_output=True, text=True, timeout=NODE_TIMEOUT)
    assert p.returncode == 0, f"the stub's constants do not evaluate: {p.stderr[-500:]}"
    return json.loads(p.stdout)


# ---- texts and oracles -----------------------------------------------------------------------------------------------
def read_text(path):
    with open(path, encoding="utf-8") as f:
        return f.read()


def ex_text():
    return read_text(EX_PATH)


@functools.lru_cache(maxsize=None)
def base_text():
    """EX0 by `git show` (replace refs off), checked against the claims header's full digest before any use."""
    data = git(HERE, "show", f"{resolve_base(BASE_COMMIT)}:./execute.workflow.js").stdout
    assert hashlib.sha256(data).hexdigest() == BASE_SHA256, "EX0: git printed a text other than the one the claims pin"
    return data.decode("utf-8")


@functools.lru_cache(maxsize=None)
def doc_text():
    return read_text(CLAIMS_DOC)


def block_after(lead, n):
    """The n lines of the one ```text block right under the 0.1 line that starts with `lead` (two-space indent cut)."""
    lines = doc_text().split("\n")
    at = [k for k, line in enumerate(lines) if line.startswith(lead)]
    assert len(at) == 1, f"claims doc 0.1: {len(at)} lines start {lead!r}, want one"
    k = at[0] + 1
    while k < len(lines) and lines[k] != "  ```text":
        assert lines[k].startswith("  "), f"claims doc 0.1: {lead!r}: no text block under it"
        k += 1
    assert k + n + 1 < len(lines) and lines[k + n + 1] == "  ```", f"claims doc 0.1: {lead!r} is no {n}-line text block"
    out = [line[2:] for line in lines[k + 1:k + n + 1]]
    assert all(lines[j].startswith("  ") for j in range(k + 1, k + n + 1)), f"claims doc 0.1: {lead!r} moved"
    return out


BLIND_TOKENS = ("${u.key}", "${J(s)}", "${REPO}", "${HANDOFF}")


@functools.lru_cache(maxsize=None)
def blind_lines():
    """BLIND(u, s) of 0.1: three lines, u.spec verbatim on the middle one."""
    l1, l2, l3 = block_after("- **BLIND(u, s)**", 3)
    assert l2 == "${u.spec}", "claims doc 0.1: BLIND's middle line is no longer ${u.spec}"
    assert all(l1.count(t) == 1 for t in BLIND_TOKENS) and l1.count("${") == 4, "claims doc 0.1: BLIND line 1 moved"
    assert "${" not in l3, "claims doc 0.1: BLIND line 3 marks a value"
    return l1, l3


def blind_text(u, sjson, repo, handoff, oracle):
    l1, l3 = blind_lines()
    for old, new in oracle.get("blind_word", []):  # null-oracle: one word of BLIND changed
        assert old in l1 + l3, f"oracle: {old!r} is no word of BLIND"
        l1, l3 = (l1.replace(old, new, 1), l3) if old in l1 else (l1, l3.replace(old, new, 1))
    vals = {"${u.key}": u["key"], "${J(s)}": sjson, "${REPO}": repo, "${HANDOFF}": handoff}
    head = re.sub(r"\$\{(?:u\.key|J\(s\)|REPO|HANDOFF)\}", lambda m: vals[m.group(0)], l1)
    return head + "\n" + u["spec"] + "\n" + l3


F_TOKEN = "${F.join(', ') || '(none listed: run git log -5)'}"


@functools.lru_cache(maxsize=None)
def scoped_line():
    """SCOPED(r, F, p) of 0.1: one line after two newlines (written `\\n\\n` in the doc)."""
    (t,) = block_after("- **SCOPED(r, F, p)**", 1)
    assert t.startswith("\\n\\n") and t.count("${r}") == 1 and t.count(F_TOKEN) == 1 and t.count("${J(p)}") == 1, \
        "claims doc 0.1: SCOPED moved"
    return t


def scoped_text(r, ftext, prior):
    t = scoped_line()[4:]
    vals = {"${r}": str(r), F_TOKEN: ftext, "${J(p)}": J(prior)}
    pat = "|".join(re.escape(k) for k in vals)
    return "\n\n" + re.sub(pat, lambda m: vals[m.group(0)], t)


def scoped_oracle_problems():
    """0.1: the doc's SCOPED is a copy of EX0's `const rescope = ` line (the test checks it, as the doc says)."""
    t = scoped_line()
    want = ("const rescope = (round, fixCommits, prior) => `" + t.replace("${r}", "${round}")
            .replace("${F.join(", "${fixCommits.join(").replace("${J(p)}", "${JSON.stringify(prior)}")
            .replace("`", "\\`") + "`")
    got = [line for line in base_text().split("\n") if line.startswith("const rescope = ")]
    return [] if got == [want] else [f"oracle: the doc's SCOPED is no copy of EX0's rescope line: {short(got, 400)}"]


@functools.lru_cache(maxsize=None)
def relay_preface():
    """0.1, the authors relay: EX0's relay preface, the text of its relayPrompt before its `\\n\\ncd `."""
    lead = "const relayPrompt = (c, q) => `"
    got = [line for line in base_text().split("\n") if line.startswith(lead)]
    assert len(got) == 1, f"EX0 holds {len(got)} relayPrompt lines, want one"
    body = got[0][len(lead):]
    assert body.count("\\n\\ncd ") == 1, "EX0's relayPrompt holds no single `\\n\\ncd `"
    pre = body[:body.index("\\n\\ncd ")]
    assert "${" not in pre and "\\" not in pre and "`" not in pre and pre.startswith("Mechanical task"), \
        "EX0's relay preface marks a value or an escape"
    return pre


def doc_literal(lead):
    """The JS object literal of 0.1 that follows `lead` in backticks (its line breaks read as the spaces they replace)."""
    text = doc_text()
    assert text.count(lead) == 1, f"claims doc 0.1: {text.count(lead)} copies of {lead!r}, want one"
    i = text.index(lead) + len(lead)
    return text[i:text.index("`", i)].replace("\n  ", " ")


@functools.lru_cache(maxsize=None)
def literal_value(lit):
    js = ("const vm = require('vm'); const t = require('fs').readFileSync(0, 'utf8'); "
          "process.stdout.write(JSON.stringify(vm.runInNewContext('(' + t + ')')))")
    p = subprocess.run([node_path(), "-e", js], input=lit, capture_output=True, text=True, timeout=NODE_TIMEOUT)
    assert p.returncode == 0, f"claims doc literal does not evaluate: {lit[:200]!r}: {p.stderr[-400:]}"
    return json.loads(p.stdout)


AS_LEAD, BS_LEAD = "**AS** (its schema): `", "- **BS** (the blind schema): `"


def AS():
    return literal_value(doc_literal(AS_LEAD))


def BS():
    return literal_value(doc_literal(BS_LEAD))


SPEC_HEAD = "Adversarial reviewer, lens = SPEC ADHERENCE. Unit: ${u.key}. Implementer summary: ${JSON.stringify(s)}. " \
            "In ${REPO}, read the commit(s) (git show), the handoff ${HANDOFF}, and its claims doc"


def summary_oracle_problems():
    return [] if base_text().count(SPEC_HEAD) == 1 else ["oracle: EX0's spec lens no longer opens with the summary"]


def summary_json(recp, key, tag, repo, handoff):
    """J(s_r): the summary every lens of round r gets, as EX0 prints it in the merged row's spec lens prompt."""
    c = first_call(recp, f"verify:spec:{key}{tag}")
    if c is None:
        return None
    head = f"Adversarial reviewer, lens = SPEC ADHERENCE. Unit: {key}. Implementer summary: "
    tail = f". In {repo}, read the commit(s) (git show), the handoff {handoff}, and its claims doc"
    pr = c["prompt"]
    if not pr.startswith(head) or pr.find(tail, len(head)) < 0:
        return None
    s = pr[len(head):pr.index(tail, len(head))]
    try:
        return s if J(json.loads(s)) == s else None
    except ValueError:
        return None


# ---- 0.1's definitions, written here from the doc ------------------------------------------------------------------
def is_obj(v):
    return isinstance(v, dict)


def js_zero(v):
    return type(v) in (int, float) and v == 0  # JS `=== 0`: a boolean is no number


def outcome(a):
    """0.1 and C-GLB-12: ('refusal', code) or ('model', M) for the authors relay's answer a."""
    if not is_obj(a) or not js_zero(a.get("process_exit")) or "authored_by" not in a:
        return "refusal", "no_answer"
    ab = a["authored_by"]
    if not is_obj(ab) or not isinstance(ab.get("tests"), str) or not re.search(r"\S", ab["tests"]):
        return "refusal", "no_authors"
    parts = []
    for k, v in ab.items():  # TP: own keys in AB's order, claims and review out, string values only
        if k in ("claims", "review") or not isinstance(v, str):
            continue
        parts += [x for x in re.split(r"[^a-z0-9._-]", v.lower()) if x]
    for c in CANDIDATES:
        if not any(c in x or x in c for x in parts):
            return "model", c
    return "refusal", "no_model"


TAGS = ("FAIL-OPEN", "FAIL-CLOSED", "GAP")


def well_formed(v):
    return is_obj(v) and isinstance(v.get("findings"), list) and all(
        is_obj(f) and isinstance(f.get("tag"), str) and f["tag"] in TAGS
        and all(isinstance(f.get(k), str) for k in ("file", "problem", "required_fix")) for f in v["findings"])


def v_blind(v):
    """V_blind(v) of 0.1: (blocking, minor) the blind lens adds to its round."""
    if v is None:
        return [{"file": "-", "problem": "blind reviewer returned nothing", "required_fix": "re-run the lens"}], []
    if not well_formed(v):
        return [{"file": "-", "problem": "blind reviewer answer unreadable", "required_fix": "re-run the lens"}], []
    bb = [{"file": f["file"], "problem": "FAIL-OPEN: " + f["problem"], "required_fix": f["required_fix"]}
          for f in v["findings"] if f["tag"] == "FAIL-OPEN"]
    bm = [f"{f['tag']}: {f['file']}: {f['problem']}" for f in v["findings"] if f["tag"] in ("GAP", "FAIL-CLOSED")]
    return bb, bm


def lens_answer(sc, label):
    """What the stub answers a `verify:` label of this scenario: the row's own answer, else BLOCK or PASS."""
    if label in sc["answers"]:
        return sc["answers"][label]
    c = stub_constants()
    return c["BLOCK"] if label in sc["block"] else c["PASS"]


def fix_answer(sc, key, r):
    """What the stub answers fix:<key>:r<r>: the row's own answer, else SUMMARY."""
    label = f"fix:{key}:r{r}"
    return sc["answers"][label] if label in sc["answers"] else stub_constants()["SUMMARY"]


def f_text(fix):
    """The `${F.join(', ') || ...}` part of SCOPED: EX0's fixCommits = fix.commits || []."""
    c = fix.get("commits") if is_obj(fix) else None
    c = c if c not in (None, False, 0, "") else []
    return ", ".join(str(x) for x in c) or "(none listed: run git log -5)"


def blind_prior(sc, key, r):
    """The blind lens's last non-null answer before round r, raw: (answer, found)."""
    for rr in range(r - 1, -1, -1):
        v = lens_answer(sc, f"verify:blind:{key}{ROUND_TAGS[rr]}")
        if v is not None:
            return v, True
    return None, False


def prime(sc):
    """row' of 0.1: the same row without blind_lens; each round's verify:tests answer A gets V_blind of that round's
    blind answer appended to its blocking and minor lists."""
    s = copy.deepcopy(sc)
    s["args"].pop("blind_lens", None)
    for u in s["args"]["units"]:
        k = u.get("key")
        for t in ROUND_TAGS:
            a = lens_answer(sc, f"verify:tests:{k}{t}")
            bb, bm = v_blind(lens_answer(sc, f"verify:blind:{k}{t}"))
            s["answers"][f"verify:tests:{k}{t}"] = {"passed": a["passed"], "blocking": a["blocking"] + bb,
                                                     "minor": a["minor"] + bm, "evidence": a["evidence"]}
    return s


# ---- descriptors (section 5) and rows --------------------------------------------------------------------------------
@functools.lru_cache(maxsize=None)
def descriptor(cid):
    path = os.path.join(FIXTURES, f"{cid}.execute.json")
    if not os.path.isfile(path):
        return None
    with open(path, encoding="utf-8") as f:
        return json.load(f)


@functools.lru_cache(maxsize=None)
def doc_rows(cid):
    """The row ids the claim's section names between its **Rows.** and **Violation.** lines (read at test time)."""
    text = doc_text()
    head = re.search(rf"^#### {re.escape(cid)} · .*$", text, re.M)
    assert head, f"claims doc: no section for {cid}"
    nxt = re.search(r"^#{2,4} ", text[head.end():], re.M)
    sec = text[head.end(): head.end() + nxt.start()] if nxt else text[head.end():]
    a, b = sec.find("**Rows.**"), sec.find("**Violation.**")
    assert 0 <= a < b, f"claims doc: {cid} has no Rows. before Violation."
    n = re.escape(cid[-2:])
    return tuple(sorted(set(re.findall(rf"(?<![\w-]){n}[a-z]{{1,2}}[0-9]?(?:-err)?(?![\w])", sec[a:b]))))


def descriptor_problems(cid, oracle=None):
    oracle = oracle or {}
    d = descriptor(cid)
    if d is None:
        return [f"{cid}: fixtures/known-bad/{cid}.execute.json is missing (rows-listed guard, R10)"]
    p = []
    if d.get("claim") != cid or d.get("lane") != "execute":
        p.append(f"{cid}: descriptor claim {d.get('claim')!r} / lane {d.get('lane')!r}")
    doc = [r for r in doc_rows(cid) if r != oracle.get("doc_rows_drop")]  # null-oracle: one doc row lost
    if sorted(doc) != sorted(ROWS[cid]):
        p.append(f"{cid}: this file's ROWS {sorted(ROWS[cid])} {P_DOCROWS}: the doc defines {sorted(doc)} "
                 f"(R10: a row the doc adds must get a test, a row it drops must go)")
    names = [c.get("name") for c in d.get("cases", [])]
    if set(names) != set(ROWS[cid]):
        p.append(f"{cid}: descriptor rows {sorted(set(names))} differ from this file's rows {ROWS[cid]} (R10)")
    for c in d.get("cases", []):
        if set(c) != CASE_KEYS or not all(isinstance(c.get(k), str) and c[k].strip() for k in ("why", "today")):
            p.append(f"{cid} {c.get('name')}: case keys {sorted(c)}; each case carries a why and a today")
    inner = json.dumps([d.get("cases"), d.get("mutants")], ensure_ascii=False)
    if re.search(r"(?i)\bc[-_ ]glb", inner):
        p.append(f"{cid}: a case or mutant names an id of this family (5)")
    for leak in {os.path.expanduser("~"), REPO_TOP}:
        if leak in inner:
            p.append(f"{cid}: a case or mutant holds an absolute path of this machine (5)")
    return p


def cases_of(cid, row):
    return [c for c in (descriptor(cid) or {}).get("cases", []) if c.get("name") == row]


def claim_of(row):
    return {"11": C11, "12": C12, "13": C13}[row[:2]]


@functools.lru_cache(maxsize=None)
def default_authors_json():
    """C-GLB-13 Rows: `the authors relay 12a's answer unless noted`: row 12a's own answer in its descriptor."""
    got = cases_of(C12, "12a")
    assert len(got) == 1, "C-GLB-12's descriptor holds no single row 12a (the default authors answer)"
    return json.dumps(got[0]["setup"]["answers"]["blind:authors"])


# ---- scenarios and runs ----------------------------------------------------------------------------------------------
def scenario_b(setup, cwd, tokens):
    """A row's stub scenario: slice A's args and relay answers, the row's own keys, and (blind_lens true) the doc's
    default authors and blind answers unless the row names its own."""
    s = expand(setup, tokens)
    units = [dict(u) for u in s["units"]]
    args = {"repo": REPO_ARG, "handoff": HANDOFF_ARG, "check_script": CHECK_ARG, "units": units}
    args.update(s.get("args", {}))
    for k in s.get("drop", []):
        args.pop(k, None)
    answers = {"anchor:start": relay_answer(None)}
    for u in units:
        for tag in ("impl", "fix1", "fix2"):
            answers[f"guard:{tag}:{u.get('key')}"] = relay_answer(True)
    if args.get("blind_lens") is True:
        if s.get("authors") != "real":
            answers["blind:authors"] = json.loads(default_authors_json())
        if s.get("blind") != "stub":
            for u in units:
                for t in ROUND_TAGS:
                    answers[f"verify:blind:{u.get('key')}{t}"] = copy.deepcopy(EMPTY_BLIND)
    for label, patch in s.get("relay", {}).items():
        answers[label] = dict(answers[label], **patch)
    answers.update(s.get("answers", {}))
    return {"args": args, "args_absent": False, "cwd": cwd, "env": dict(s.get("env", {})), "ops": {},
            "answers": answers, "patch": {}, "block": list(s.get("block", [])),
            "undefined_args": list(s.get("undefined_args", []))}


GIT_ID = {"GIT_AUTHOR_NAME": "acme-test", "GIT_AUTHOR_EMAIL": "acme-test@example.invalid",
          "GIT_COMMITTER_NAME": "acme-test", "GIT_COMMITTER_EMAIL": "acme-test@example.invalid",
          "GIT_AUTHOR_DATE": "2026-01-01T00:00:00+00:00", "GIT_COMMITTER_DATE": "2026-01-01T00:00:00+00:00",
          "GIT_CONFIG_NOSYSTEM": "1"}


def repo_git(repo, home, *argv, data=None):
    env = clean_env(dict(GIT_ID, HOME=home, XDG_CONFIG_HOME=home))
    feed = {"stdin": subprocess.DEVNULL} if data is None else {"input": data}
    p = subprocess.run(["git", "--no-replace-objects", "-c", "commit.gpgsign=false", *argv], cwd=repo, env=env,
                       capture_output=True, timeout=GIT_TIMEOUT, **feed)
    assert p.returncode == 0, f"git {' '.join(argv)}: exit {p.returncode}: {p.stderr[-600:]!r}"
    return p.stdout.decode("utf-8")


def file_bytes(spec):
    return (json.dumps(spec["json"], indent=2) + "\n").encode("utf-8") if "json" in spec \
        else spec["text"].encode("utf-8")


def put_files(repo, files):
    for rel, spec in files.items():
        data = file_bytes(spec)
        full = os.path.join(repo, rel)
        os.makedirs(os.path.dirname(full), exist_ok=True)
        with open(full, "wb") as f:
            f.write(data)


def no_housekeeping(repo, home):
    """Repo-level config (repo_git runs with an isolated HOME): no git call in this repo starts background maintenance or gc."""
    repo_git(repo, home, "config", "maintenance.auto", "false")
    repo_git(repo, home, "config", "gc.auto", "0")


def build_repo(work, spec):
    """The integration row's temp repo: the anchored commit, then a later commit (HEAD), then working-copy edits;
    fixed dates and names, so every run of the row gets the same commit ids. Optional keys, each built before the
    later commit (the row names how a replace ref or the caller's environment could move the read, 12ac and 12ad):
    `replace` ({path: file}: a forged blob for that path, a replace ref from the real blob to it, under `replace_base`
    when that is named); `decoy` ({path: file}: a second repo whose one commit holds those files at the same paths, no
    object of the real repo in it). Returns the repo, the home, the anchored commit and the extra `@NAME@` values
    (@DECOY@: the second repo's folder)."""
    repo, home = os.path.join(work, "repo"), os.path.join(work, "home")
    os.makedirs(repo)
    os.makedirs(home)
    repo_git(repo, home, "init", "-q")
    no_housekeeping(repo, home)
    top = repo_git(repo, home, "rev-parse", "--show-toplevel").strip()
    assert os.path.realpath(top) == os.path.realpath(repo), "the case repo is no top-level of its own"
    put_files(repo, spec["anchored"])
    repo_git(repo, home, "add", "-A")
    repo_git(repo, home, "commit", "-q", "-m", "anchored")
    anchored = repo_git(repo, home, "rev-parse", "HEAD").strip()
    extra = {}
    for rel, forged in spec.get("replace", {}).items():
        real = repo_git(repo, home, "rev-parse", f"{anchored}:{rel}").strip()
        fake = repo_git(repo, home, "hash-object", "-w", "--stdin", data=file_bytes(forged)).strip()
        if spec.get("replace_base"):
            repo_git(repo, home, "update-ref", spec["replace_base"] + real, fake)
        else:
            repo_git(repo, home, "replace", real, fake)
    if spec.get("decoy"):
        decoy = os.path.join(work, "decoy")
        os.makedirs(decoy)
        repo_git(decoy, home, "init", "-q")
        no_housekeeping(decoy, home)
        put_files(decoy, spec["decoy"])
        repo_git(decoy, home, "add", "-A")
        repo_git(decoy, home, "commit", "-q", "-m", "forged")
        extra["@DECOY@"] = decoy
    if spec.get("later"):
        put_files(repo, spec["later"])
        repo_git(repo, home, "add", "-A")
        repo_git(repo, home, "commit", "-q", "-m", "later")
    put_files(repo, spec.get("worktree", {}))
    return repo, home, anchored, extra


_RUNS = {}


def run(text, setup, variant, tmpf):
    """One stub run of `text` on a row's setup (`row`, or `prime` = row'): (record, problem). One run per text, case
    and variant, in a fresh folder."""
    key = (hashlib.sha256(text.encode("utf-8")).hexdigest(), json.dumps(setup, sort_keys=True), variant)
    if key not in _RUNS:
        _RUNS[key] = run_once(text, setup, variant, tempfile.mkdtemp(prefix="glb-ex-", dir=str(tmpf.getbasetemp())))
    return _RUNS[key]


def run_once(text, setup, variant, work):
    node = node_path()
    cwd = os.path.join(work, "cwd")
    os.makedirs(cwd)
    tokens, repo, live = dict(TOKENS), None, None
    if "git" in setup:
        repo, home, anchored, extra = build_repo(work, setup["git"])
        tokens.update({"@REPO@": repo, "@HOME@": home, "@ANCHORED@": anchored})
        tokens.update(extra)
    if setup.get("live"):  # B_o: the repo that holds this plugin, read only; its status and HEAD must not move
        home = os.path.join(work, "home")
        os.makedirs(home)
        live = live_state()
        tokens.update({"@LIVE@": REPO_TOP, "@HEADSHA@": live[1], "@HOME@": home})
    sc = scenario_b(setup, cwd, tokens)
    if variant == "prime":
        sc = prime(sc)
    files = {n: os.path.join(work, n) for n in ("stub.cjs", "body.js", "scenario.json")}
    for n, data in (("stub.cjs", stub_b()), ("body.js", EXPORT_DECL.sub("", text)),
                    ("scenario.json", json.dumps(sc, ensure_ascii=False))):
        with open(files[n], "w", encoding="utf-8") as f:
            f.write(data)
    before = snapshot(repo) if repo else None
    try:
        p = subprocess.run([node, files["stub.cjs"], files["body.js"], files["scenario.json"]], cwd=work,
                           env=clean_env(), stdin=subprocess.DEVNULL, capture_output=True, encoding="utf-8",
                           timeout=NODE_TIMEOUT)
    except subprocess.TimeoutExpired:
        return None, f"the stub run passed {NODE_TIMEOUT} s: red, never a retry (R13)"
    lines = p.stdout.splitlines()
    if p.returncode != 0 or len(lines) != 1:
        return None, f"the stub runtime failed: exit {p.returncode}: {p.stderr[-1500:]}"
    rec = json.loads(lines[0])
    if "arg_reads" not in rec or "unit_reads" not in rec or any("opts" not in c for c in rec["calls"]):
        return None, "the patched stub record lacks opts, arg_reads or unit_reads (0.3)"
    rec["repo_changed"] = snap_diff(before, snapshot(repo)) if repo else []
    rec["live_moved"] = live is not None and live_state() != live
    rec["scenario"] = sc  # the run's own inputs (answers, block list, args): the oracle's side, never EX's output
    return rec, None


# ---- small readers ---------------------------------------------------------------------------------------------------
def first_call(rec, label):
    for c in rec["calls"]:
        if c["label"] == label:
            return c
    return None


def calls_by_label(rec):
    out = {}
    for c in rec["calls"]:
        out.setdefault(c["label"], []).append(c)
    return out


def status_problems(rec, phrase=P_STATUS):
    rows = rec["returned"] if isinstance(rec["returned"], list) else []
    return [f"{phrase}: a row with status {r.get('status') if isinstance(r, dict) else r!r}" for r in rows
            if not isinstance(r, dict) or r.get("status") not in STATUSES]


RECORD_KEYS = ("calls", "threw", "threw_name", "logs", "log_calls", "returned", "returned_is_array", "phase_calls")


def same_record_problems(rec, rec0, phrase):
    """The whole record of 0.1 (labels in order, each call's prompt, opts and answer, the throw, the logs and their
    positions, the phase calls, returned) equals EX0's for the same row."""
    p = []
    for k in RECORD_KEYS:
        if rec.get(k) != rec0.get(k):
            if k == "calls":
                diff = [c.get("label") for c, c0 in zip(rec[k], rec0[k]) if c != c0]
                more = f"; {len(rec[k])} calls vs today's {len(rec0[k])}" if len(rec[k]) != len(rec0[k]) else ""
                p.append(f"{phrase}: `calls` differ at {short(diff, 400)}{more}; labels {short(labels(rec), 600)}")
            else:
                p.append(f"{phrase}: `{k}` = {short(rec.get(k), 500)} vs today's {short(rec0.get(k), 500)}")
    return p


def reads_problems(rec):
    """C-GLB-11 (d), run half: every key read from the args Proxy is one of the ten; from a unit only key, spec and
    test_ids (slice A's unit reader)."""
    bad = []
    for k in rec["arg_reads"]:
        name = k
        for pre in ("(in) ", "(descriptor) "):
            name = name[len(pre):] if name.startswith(pre) else name
        if name not in TEN:
            bad.append(k)
    out = [f"{P_READS}: EX read {sorted(set(bad))} from args"] if bad else []
    if not rec["arg_reads"]:
        out.append("the args Proxy recorded no read at all (T2: a vacuous reads check)")
    return out + unit_read_problems(rec, "EX")


def static_reads_problems(text):
    """C-GLB-11 (d), text half: slice A's scanner reads EX0 right (its nine names and nothing else, the oracle), then
    every use of args in EX's text is `!args` or args.<name> / args[<quoted name>] with a name from the ten."""
    p = []
    base = args_uses(base_text())
    if [u for u in base if not (u[0] == "not" or (u[0] in ("dot", "index") and u[1] in NINE))] \
            or {n for f, n, _ in base if f in ("dot", "index")} != set(NINE):
        p.append(f"the args scanner misreads EX0 (its oracle): {short(base, 600)}")
    uses = args_uses(text)
    if not uses:
        p.append(f"{P_TEXT}: the scan found no use of args at all (a vacuous scan, T2)")
    for form, name, line in uses:
        if not (form == "not" or (form in ("dot", "index") and name in TEN)):
            p.append(f"{P_TEXT}: line {line}: {form} {name!r} (each read must be args.<name> or args[<quoted name>] "
                     f"with a name from {list(TEN)}; no destructuring, alias or spread)")
    return p


# ---- C-GLB-11 --------------------------------------------------------------------------------------------------------
def problems_11(case, text, tmpf, oracle):
    exp, setup = case["expect"], case["setup"]
    kind = exp.get("kind")
    if kind == "reads":
        return reads_sweep_problems(text, tmpf, exp)
    rec, err = run(text, setup, "row", tmpf)
    rec0, err0 = run(base_text(), setup, "row", tmpf)
    if err or err0:
        return [err or err0]
    p = []
    if kind == "today":  # (a): the record equals EX0's whole
        if labels(rec0) != exp["labels"]:
            p.append(f"descriptor: today's labels {short(labels(rec0), 900)} differ from the row's")
        if "throws" in exp and rec0["threw"] != exp["throws"]:
            p.append(f"descriptor: today's throw {rec0['threw']!r} differs from the row's {exp['throws']!r}")
        if "returned" in exp:
            want = expand(exp["returned"], TOKENS)
            if rec0["returned"] != want:
                p.append(f"descriptor: today's returned {short(rec0['returned'], 900)} differs from the row's")
            if "status" in oracle:  # null-oracle: one expected status perturbed
                want = [dict(want[0], status=oracle["status"])] + want[1:]
            if rec["returned"] != want:
                p.append(f"{P_ROW}: {short(rec['returned'], 900)} vs {short(want, 900)}")
        p += same_record_problems(rec, rec0, P_SAME_RECORD)
    elif kind == "refuse":  # (b): the one message, threw_name Error, zero calls
        if (exp.get("throws"), exp.get("threw_name"), exp.get("labels")) != (BLIND_MSG, "Error", []):
            p.append(f"descriptor: the row's refusal {exp.get('throws')!r} / {exp.get('threw_name')!r} is no 11 (b)")
        got = (rec["threw"], rec["threw_name"], labels(rec), rec["logs"], rec["returned"])
        if got != (BLIND_MSG, "Error", [], [], None):
            p.append(f"{P_REFUSE}: threw {rec['threw']!r} ({rec['threw_name']}) after calls {short(labels(rec), 500)},"
                     f" logs {short(rec['logs'], 300)}")
    elif kind == "order":  # (b): today's own check speaks first, so the whole record is today's
        if rec0["threw"] != exp.get("throws") or labels(rec0) != []:
            p.append(f"descriptor: today's throw {rec0['threw']!r} differs from the row's {exp.get('throws')!r}")
        p += same_record_problems(rec, rec0, P_ORDER)
    elif kind == "passes":  # (c)
        if exp.get("first_label") != "anchor:start":
            p.append("descriptor: the good row names another first call")
        if rec["threw"] == BLIND_MSG or not rec["calls"] or rec["calls"][0]["label"] != "anchor:start":
            p.append(f"{P_FIRST}: threw {rec['threw']!r}, calls {short(labels(rec), 300)}")
    else:
        p.append(f"descriptor: unknown kind {kind!r}")
    return p


def runnable_rows():
    return [(cid, row) for cid in (C11, C12, C13) for row in ROWS[cid] if row not in TEXT_ROWS]


def reads_sweep_problems(text, tmpf, exp):
    """Row 11q: the text half, then the run half on every row of the three claims that runs EX."""
    p = []
    if list(exp.get("args_keys", [])) != list(TEN) or list(exp.get("unit_keys", [])) != ["key", "spec", "test_ids"]:
        p.append(f"descriptor: 11q names {exp.get('args_keys')} / {exp.get('unit_keys')}, not 11 (d)'s keys")
    p += static_reads_problems(text)
    n = 0
    for cid, row in runnable_rows():
        got = cases_of(cid, row)
        if not got:
            p.append(f"{cid} row {row}: no case in its descriptor (rows-listed guard, R10)")
        for i, case in enumerate(got):
            rec, err = run(text, case["setup"], "row", tmpf)
            if err:
                p.append(f"{row}#{i}: {err}")
                continue
            n += 1
            p += [f"{row}#{i}: {x}" for x in reads_problems(rec)]
    if n == 0:
        p.append("no run to read (T2)")
    return p


# ---- C-GLB-12 --------------------------------------------------------------------------------------------------------
def authors_answer(setup, exp):
    """The authors relay's answer a: the row's own, the default (12a's), or for an integration row the answer the
    program must print (the row's expect.answer)."""
    if setup.get("authors") == "real":
        return exp["answer"]
    ans = setup.get("answers", {})
    return ans["blind:authors"] if "blind:authors" in ans else json.loads(default_authors_json())


def authors_prompt_problems(prompt, repo, commit, path, digest):
    """0.1, the authors relay's prompt: the preface, a blank line, the heredoc block from its cd line to its PY line
    (the prompt's last line, the block's only PY line), and no anchor digest anywhere (C-HAN-01 (d))."""
    p = []
    cd = f"cd {repo} && python3 -I - {commit} {path} <<'PY'"
    head = relay_preface() + "\n\n" + cd + "\n"
    if not prompt.startswith(head):
        p.append(f"{P_RELAY_PROMPT}: it does not open with EX0's preface, a blank line and {cd!r}: "
                 f"{short(prompt[:len(head) + 80], 500)}")
    lines = prompt.split("\n")
    k = relay_preface().count("\n") + 2
    if len(lines) < k + 2 or lines[-1] != "PY" or "PY" in lines[k + 1:-1]:
        p.append(f"{P_RELAY_PROMPT}: the heredoc block does not end on the prompt's last line, its only PY line")
    if digest and digest in prompt:
        p.append(f"{P_RELAY_PROMPT}: it holds the anchor digest (no prompt after anchor:start may)")
    return p


def real_answer_problems(c, want):
    """12u-12w: the program, run for real, exits 0 and prints one line holding exactly {"authored_by": X}."""
    ans = c.get("answer")
    if not is_obj(ans) or c.get("timed_out"):
        return [f"{P_ANSWER}: no answer ({short(ans, 300)}); stderr {short(c.get('stderr'), 400)}"]
    p = []
    got = {"authored_by": ans.get("authored_by"), "process_exit": ans.get("process_exit")}
    if "authored_by" not in ans or got != want:
        p.append(f"{P_ANSWER}: {short(got, 400)} vs {short(want, 400)}; stderr {short(c.get('stderr'), 400)}")
    raw = ans.get("raw") if isinstance(ans.get("raw"), str) else ""
    body = raw[:-1] if raw.endswith("\n") else raw
    try:
        printed = json.loads(body) if "\n" not in body else None
    except ValueError:
        printed = None
    if printed != {"authored_by": want.get("authored_by")}:
        p.append(f"{P_ANSWER}: the program printed {short(raw, 400)}, not one line holding one {{\"authored_by\": X}}")
    return p


def problems_12(case, text, tmpf, oracle):
    exp, setup = case["expect"], case["setup"]
    if exp.get("kind") == "text":  # 12aa
        n = text.count("String.raw")
        bad = exp.get("string_raw") != 1
        return ([f"descriptor: 12aa names {exp.get('string_raw')!r}"] if bad else []) + \
            ([] if n == 1 else [f"{P_RAW}: EX's text holds {n} String.raw, want exactly one (ANCHOR_PY's)"])
    rec, err = run(text, setup, "row", tmpf)
    rec0, err0 = run(base_text(), setup, "row", tmpf)
    if err or err0:
        return [err or err0]
    p = []
    if exp.get("kind") == "anchor_refusal":  # an anchor refusal throws EX0's message and runs no authors relay
        if rec0["threw"] != exp.get("throws") or labels(rec0) != exp.get("labels"):
            p.append(f"descriptor: today's anchor refusal {rec0['threw']!r} differs from the row's")
        return p + same_record_problems(rec, rec0, P_ANCHOR_REFUSAL)
    want = outcome(authors_answer(setup, exp))
    named = ("model", exp["model"]) if "model" in exp else ("refusal", exp.get("refusal"))
    if want != named:
        p.append(f"descriptor: the row says {named}, 0.1's rule gives {want}")
    if want[0] == "model":
        want = ("model", oracle.get("model", want[1]))  # null-oracle: one expected model perturbed
    labs = labels(rec)
    rel = [c for c in rec["calls"] if c["label"] == "blind:authors"]
    if len(rel) != 1 or labs[:2] != ["anchor:start", "blind:authors"]:
        p.append(f"{P_RELAY_POS} (before any builder): {len(rel)} relay calls; labels {short(labs, 500)}")
    sc = rec["scenario"]
    anchor = sc["answers"]["anchor:start"]
    if rel:
        c = rel[0]
        want_opts = {"label": "blind:authors", "schema": AS(), "model": "sonnet", "effort": "low"}
        if c["opts"] != want_opts or J(c["schema"]) != J(AS()):
            p.append(f"{P_RELAY_OPTS}: {short(c['opts'], 500)}")
        p += authors_prompt_problems(c["prompt"], sc["args"]["repo"], anchor["commit"], anchor["path"],
                                     anchor.get("worktree"))
        if setup.get("authors") == "real":
            named_env = sorted(k for k in setup.get("env", {}) if k.startswith("GIT_"))
            tail = f" [caller env {', '.join(named_env)}]" if named_env else ""  # 12ad: which variable moved the read
            p += [x + tail for x in real_answer_problems(c, exp["answer"])]
    if rec["repo_changed"]:
        p.append(f"{P_WRITES}: {short(rec['repo_changed'], 400)}")
    anchor_line = rec0["logs"][0] if rec0["logs"] else ""
    if not anchor_line.startswith("handoff anchored: "):
        p.append(f"descriptor: today's first log line {anchor_line!r} is no anchor line")
    if want[0] == "refusal":
        msg = REFUSED + want[1]
        if (rec["threw"], rec["returned"]) != (msg, None):
            p.append(f"{P_REFUSAL}: threw {rec['threw']!r}, want {msg!r}")
        if rec["threw_name"] != exp.get("threw_name", "Error"):  # EX0's own refusals throw `new Error(...)`
            p.append(f"{P_REFUSAL}: {P_NO_ERROR}: threw a {rec['threw_name']}, want an Error")
        if rec.get("threw_is_error") is not True:  # a caller reads e.message off an Error, not off a look-alike
            p.append(f"{P_REFUSAL}: {P_NO_ERROR}: the thrown value (named {rec['threw_name']}) is not an instance of "
                     "Error")
        if labs != ["anchor:start", "blind:authors"]:
            p.append(f"{P_REFUSAL}: the refusal must end the run before any builder: labels {short(labs, 500)}")
        if rec["logs"] != [anchor_line]:
            p.append(f"{P_LOGS12}: a refusal logs today's anchor line alone: {short(rec['logs'], 400)}")
    else:
        if rec["threw"] is not None:
            p.append(f"{P_REFUSAL}: threw {rec['threw']!r} where the rule picks {want[1]}")
        line = f"blind lens on {want[1]}"
        if rec["logs"][:2] != [anchor_line, line] or sum(x.startswith("blind lens on ") for x in rec["logs"]) != 1:
            p.append(f"{P_LOGS12} ({line!r}): {short(rec['logs'][:4], 500)}")
        blind = [c for c in rec["calls"] if (c["label"] or "").startswith("verify:blind:")]
        if not blind:
            p.append(f"{P_MODEL}: no blind call ran (T2: every blind call runs on {want[1]})")
        for c in blind:
            if c["opts"].get("model") != want[1]:
                p.append(f"{P_MODEL}: {c['label']} on {c['opts'].get('model')!r}, want {want[1]!r}")
    if "labels" in exp and labs != exp["labels"]:
        p.append(f"{P_RELAY_POS}: labels {short(labs, 700)} vs the row's {short(exp['labels'], 700)}")
    if "throws" in exp and (want[0] != "refusal" or exp["throws"] != REFUSED + want[1]
                            or exp.get("threw_name") != "Error"):
        p.append(f"descriptor: the row's throw {exp['throws']!r} / {exp.get('threw_name')!r} is no Error with the "
                 "refusal's message")
    if "log" in exp and (want[0] != "model" or exp["log"] != f"blind lens on {exp.get('model')}"):
        p.append(f"descriptor: the row's log line {exp['log']!r} is no `blind lens on <M>` line for its model")
    return p


BO = (("loop-glue", "fable"), ("pipeline-config", "opus"))  # C-GLB-12 B_o: the plugin's own handoffs and their M
BO_UNIT = {"key": "u1", "spec": "stub unit u1: touch only src/u1/", "test_ids": ["tests/test_acme.py::test_a1"]}


def bo_problems(slug, model, text, tmpf):
    """C-GLB-12 B_o: the program the build writes, run for real on the repo that holds this plugin at HEAD (read only),
    reads the committed handoff's authored_by (the test's own `git show`, E1) and the blind lens runs on the doc's M."""
    path = os.path.relpath(os.path.join(PLUGIN, "docs", "specs", f"{slug}-handoff.json"), REPO_TOP)
    head = live_state()[1]
    doc = json.loads(git(REPO_TOP, "show", f"{head}:{path}").stdout)
    want = {"authored_by": doc.get("authored_by"), "process_exit": 0}
    p = []
    if outcome(want) != ("model", model):
        p.append(f"descriptor: the doc's B_o names {model} for {slug}; 0.1's rule on its committed authored_by "
                 f"gives {outcome(want)}")
    setup = {"units": [BO_UNIT], "args": {"blind_lens": True, "repo": "@LIVE@"}, "authors": "real", "live": True,
             "env": {"HOME": "@HOME@"},
             "relay": {"anchor:start": {"commit": "@HEADSHA@", "path": path}, "guard:impl:u1": {"path": path}}}
    rec, err = run(text, setup, "row", tmpf)
    if err:
        return p + [err]
    c = first_call(rec, "blind:authors")
    if c is None or labels(rec)[:2] != ["anchor:start", "blind:authors"]:
        return p + [f"{P_RELAY_POS}: labels {short(labels(rec), 500)}"]
    p += real_answer_problems(c, want)
    blind = [x for x in rec["calls"] if (x["label"] or "").startswith("verify:blind:")]
    if not blind or any(x["opts"].get("model") != model for x in blind):
        p.append(f"{P_MODEL}: blind calls on {[x['opts'].get('model') for x in blind]}, want {model!r}")
    if rec["live_moved"]:
        p.append(f"{P_WRITES}: the repo that holds the plugin moved (porcelain status or HEAD)")
    return p


# ---- C-GLB-13 --------------------------------------------------------------------------------------------------------
TESTS_LABEL =re.compile(r"verify:tests:(?P<k>[^:]+)(?P<t>:r[1-9][0-9]*)?")
BLIND_LABEL = re.compile(r"verify:blind:(?P<k>[^:]+)(?P<t>:r[1-9][0-9]*)?")
ROUND_LINE = re.compile(r"^.+: round [0-9]+ — [0-9]+ verdicts, [0-9]+ blocking$")


def insert_blind(labels0):
    """(c): EX0(row')'s labels with blind:authors after anchor:start and each blind call after its verify:tests call."""
    out = []
    for label in labels0:
        out.append(label)
        if label == "anchor:start":
            out.append("blind:authors")
        m = TESTS_LABEL.fullmatch(label or "")
        if m:
            out.append(f"verify:blind:{m['k']}{m['t'] or ''}")
    return out


def rewrite_logs(logs0, model):
    """(c): EX0(row')'s logs with `blind lens on M` after the anchor line and each round line's 3 verdicts as 4."""
    out = []
    for line in logs0:
        out.append(line.replace(" — 3 verdicts, ", " — 4 verdicts, ", 1) if ROUND_LINE.match(line) else line)
        if line.startswith("handoff anchored: "):
            out.append(f"blind lens on {model}")
    return out


def round_of(tag):
    return int(tag[2:]) if tag else 0


def blind_call_problems(c, m, sc, recp, model, oracle):
    """(a) for one blind call: label, model M, effort high, phase the unit's key, schema J(BS), prompt BLIND(u, s_r) +
    later_i + (r > 0 and a non-null blind answer before: SCOPED(r, F_r, that answer, raw))."""
    key, tag = m["k"], m["t"] or ""
    r, label = round_of(tag), c["label"]
    p = []
    want_opts = {"label": label, "phase": key, "schema": BS(), "model": model, "effort": "high"}
    if c["opts"] != want_opts or J(c["schema"]) != J(BS()):
        p.append(f"{label}: {P_BLIND_OPTS}: {short({k: v for k, v in c['opts'].items() if k != 'schema'}, 300)}; "
                 f"schema {short(c['schema'], 200)}")
    units = sc["args"]["units"]
    at = [i for i, u in enumerate(units) if u.get("key") == key]
    if not at:
        return p + [f"{label}: no unit {key!r} in the row"]
    i, repo, handoff = at[0], sc["args"]["repo"], sc["args"]["handoff"]
    sjson = summary_json(recp, key, tag, repo, handoff)
    if sjson is None:
        return p + [f"{label}: {P_BLIND_PROMPT}: the merged row has no verify:spec:{key}{tag} summary to compare"]
    later = later_by_position(units)[i]
    want = blind_text(units[i], sjson, repo, handoff, oracle) + (("\n" + rule(later, {})) if later else "")
    if r > 0:
        prior, found = blind_prior(sc, key, r)
        if found:
            want += scoped_text(r, f_text(fix_answer(sc, key, r)), prior)
    if c["prompt"] != want:
        k = next((j for j in range(min(len(want), len(c["prompt"]))) if want[j] != c["prompt"][j]),
                 min(len(want), len(c["prompt"])))
        p.append(f"{label}: {P_BLIND_PROMPT}: first difference at {k}: got {short(c['prompt'][k:k + 160], 200)!r}, "
                 f"want {short(want[k:k + 160], 200)!r}")
    return p


def same_call_problems(c, c0):
    p = []
    if c["prompt"] != c0["prompt"]:
        p.append(f"{c['label']}: prompt {P_CALL}: {short(c['prompt'][-300:], 320)!r} vs "
                 f"{short(c0['prompt'][-300:], 320)!r}")
    if c["opts"] != c0["opts"] or J(c["schema"]) != J(c0["schema"]):
        p.append(f"{c['label']}: options {P_CALL}: {short(c['opts'], 300)} vs {short(c0['opts'], 300)}")
    return p


def rewrite_r_problems(c, c0, m, sc, scp):
    """(c): a verify:tests prompt of round r > 0 equals EX0(row')'s with `Your previous verdict was: ${J(A')}.` read
    as `Your previous verdict was: ${J(A)}.` (A the tests lens's own answer of round r - 1, A' its merged form)."""
    key, r = m["k"], round_of(m["t"])
    prev = f"verify:tests:{key}{ROUND_TAGS[r - 1]}"
    old = f"Your previous verdict was: {J(scp['answers'][prev])}."
    new = f"Your previous verdict was: {J(lens_answer(sc, prev))}."
    if c0["prompt"].count(old) != 1:
        return [f"{c['label']}: harness: the merged row's prompt holds {c0['prompt'].count(old)} copies of its prior"]
    p = []
    if c["prompt"] != c0["prompt"].replace(old, new):
        p.append(f"{c['label']}: {P_TESTS_R}: {short(c['prompt'][-400:], 420)!r}")
    if c["opts"] != c0["opts"] or J(c["schema"]) != J(c0["schema"]):
        p.append(f"{c['label']}: options {P_CALL}: {short(c['opts'], 300)} vs {short(c0['opts'], 300)}")
    return p


def problems_13(case, text, tmpf, oracle):
    exp, setup = case["expect"], case["setup"]
    rec, err = run(text, setup, "row", tmpf)
    recp, errp = run(base_text(), setup, "prime", tmpf)
    if err or errp:
        return [err or errp]
    sc, scp = rec["scenario"], recp["scenario"]
    p = scoped_oracle_problems() + summary_oracle_problems()
    kind, model = outcome(sc["answers"].get("blind:authors"))
    if (kind, model) != ("model", exp.get("model")):
        p.append(f"descriptor: the row's blind model {exp.get('model')!r}; 0.1's rule gives {(kind, model)}")
    if recp["threw"] is not None:
        p.append(f"descriptor: the merged row threw on EX0: {recp['threw']!r}")
    want_labels = insert_blind(labels(recp))
    if want_labels != exp["labels"]:
        p.append(f"descriptor: the merged row's labels with the blind calls {short(want_labels, 900)} differ from "
                 f"the row's {short(exp['labels'], 900)}")
    if labels(rec) != want_labels:
        p.append(f"{P_LABELS13}: {short(labels(rec), 900)} vs {short(want_labels, 900)}")
    if "lens_calls" in exp and sum(x.startswith("verify:") for x in labels(rec)) != exp["lens_calls"]:
        p.append(f"{P_LABELS13}: {sum(x.startswith('verify:') for x in labels(rec))} lens calls, the row says "
                 f"{exp['lens_calls']}")
    by0, seen = calls_by_label(recp), {}
    for c in rec["calls"]:
        label = c["label"] or ""
        if label == "blind:authors":
            continue
        mb = BLIND_LABEL.fullmatch(label)
        if mb:
            p += blind_call_problems(c, mb, sc, recp, model, oracle)
            continue
        k = seen.get(label, 0)
        seen[label] = k + 1
        if k >= len(by0.get(label, [])):
            p.append(f"{label}: {P_CALL}: the merged row makes no such call")
            continue
        c0 = by0[label][k]
        mt = TESTS_LABEL.fullmatch(label)
        p += rewrite_r_problems(c, c0, mt, sc, scp) if mt and mt["t"] else same_call_problems(c, c0)
    if "later" in exp:  # 13i: u1's blind prompt ends with \n + RULE(L_0), u2's with \n + RULE(L_1), u3's has no rule
        units = sc["args"]["units"]
        by_def = later_by_position(units)
        if by_def != [exp["later"].get(u.get("key")) for u in units]:
            p.append(f"descriptor: the row's later lists {exp['later']} differ from 0.1's definition: {by_def}")
        lead = rule(["x"], {}).split(":")[0] + ":"
        for u, ids in zip(units, by_def):
            c = first_call(rec, f"verify:blind:{u.get('key')}")
            pr = c["prompt"] if c else ""
            if (ids and not pr.endswith("\n" + rule(ids, {}))) or (not ids and lead in pr):
                p.append(f"verify:blind:{u.get('key')}: {P_BLIND_PROMPT}: its later rule is not \\n + RULE({ids})")
    for label, prior_label in exp.get("scoped_prior", {}).items():  # 13j: SCOPED with the blind lens's raw answer
        mb = BLIND_LABEL.fullmatch(label)
        r, key = round_of(mb["t"]), mb["k"]
        tail = scoped_text(r, f_text(fix_answer(sc, key, r)), lens_answer(sc, prior_label))
        c = first_call(rec, label)
        if c is None or not c["prompt"].endswith(tail):
            p.append(f"{label}: {P_BLIND_PROMPT}: it does not end with SCOPED({r}, F, the answer of {prior_label})")
    if (rec["returned"], rec["returned_is_array"]) != (recp["returned"], recp["returned_is_array"]):
        p.append(f"{P_RETURNED13}: {short(rec['returned'], 900)} vs {short(recp['returned'], 900)}")
    p += status_problems(rec)
    for which, r0, phrase in (("merged row (descriptor)", recp, "descriptor"), ("EX", rec, P_ROW)):
        rows = r0["returned"] if isinstance(r0["returned"], list) else []
        st = {x.get("unit"): x.get("status") for x in rows if isinstance(x, dict)}
        if st != exp["statuses"]:
            p.append(f"{phrase}: {which} statuses {st} vs the row's {exp['statuses']}")
        last = rows[-1] if rows and isinstance(rows[-1], dict) else {}
        for k in ("blocking", "minor"):
            if k in exp and last.get(k) != exp[k]:
                p.append(f"{phrase}: {which} {k} {short(last.get(k), 600)} vs the row's {short(exp[k], 600)}")
        if "minor_ends" in exp and (last.get("minor") or [None])[-1] != exp["minor_ends"]:
            p.append(f"{phrase}: {which} minor {short(last.get('minor'), 600)} does not end {exp['minor_ends']!r}")
    want_logs = rewrite_logs(recp["logs"], model)
    if sum(x.startswith("handoff anchored: ") for x in recp["logs"]) != 1:
        p.append("descriptor: the merged row logs no single anchor line")
    if rec["logs"] != want_logs:
        p.append(f"{P_LOGS13}: {short(rec['logs'], 900)} vs {short(want_logs, 900)}")
    if "round_lines" in exp:
        if [x for x in want_logs if ROUND_LINE.match(x)] != exp["round_lines"]:
            p.append(f"descriptor: the merged row's round lines read as 4 verdicts differ from {exp['round_lines']}")
        if [x for x in rec["logs"] if ROUND_LINE.match(x)] != exp["round_lines"]:
            p.append(f"{P_LOGS13}: round lines {[x for x in rec['logs'] if ROUND_LINE.match(x)]}")
    if (rec["threw"], rec["threw_name"]) != (recp["threw"], recp["threw_name"]):
        p.append(f"{P_THREW13}: {rec['threw']!r} vs {recp['threw']!r}")
    return p


CHECK = {C11: problems_11, C12: problems_12, C13: problems_13}


def row_problems(cid, row, text, tmpf, oracle=None):
    """Every case of `row` run on `text` (and on EX0 for the same or the merged row); the ways it misses its claim."""
    p = descriptor_problems(cid, oracle)
    got = cases_of(cid, row)
    if not got:
        return p + [f"{cid} row {row}: no case in fixtures/known-bad/{cid}.execute.json (rows-listed guard, R10)"]
    for i, case in enumerate(got):
        p += [f"{row}#{i}: {x}" for x in CHECK[cid](case, text, tmpf, oracle or {})]
    return p


def pair_problems(tmpf):
    return [f"pair {PAIR[1]}: {x}" for x in row_problems(PAIR[0], PAIR[1], ex_text(), tmpf)]


def real_problems(cid, row, tmpf):
    """`row` on EX, plus row 13a when the row's half holds today (0.4: each test can read red today)."""
    return row_problems(cid, row, ex_text(), tmpf) + (pair_problems(tmpf) if row in HOLDS_TODAY else [])


# ---- the sample of the change (test-only; written from the claims doc as patches over EX0) --------------------------
ANCHOR_LOG = ("log(`handoff anchored: ${ANCHOR.path} at ${ANCHOR.commit}${ANCHOR.version === 1 ? "
              "' (legacy handoff, fixtures unlocked)' : ''}`)\n")
SAMPLE_CHECK = (
    "// ---- sample of the loop-glue-b change (test-only, never shipped; written from the claims doc)\n"
    "if (args.blind_lens !== undefined && args.blind_lens !== true && args.blind_lens !== false) "
    "throw new Error(\"execute: blind_lens must be true or false\")\n"
    "const BLIND = args.blind_lens === true\n"
)
SAMPLE_AUTHORS = r'''// ---- sample: the authors relay picks the blind model
const AUTHORS_SCHEMA = @AS@
const AUTHORS_PY = `import json, os, subprocess, sys

ENV = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
found = None
try:
    p = subprocess.run(["git", "--no-replace-objects", "show", sys.argv[1] + ":" + sys.argv[2]], env=ENV,
                       stdin=subprocess.DEVNULL, capture_output=True, timeout=120)
    if p.returncode == 0:
        doc = json.loads(p.stdout.decode("utf-8"))
        if isinstance(doc, dict) and isinstance(doc.get("authored_by"), dict):
            found = doc["authored_by"]
except (OSError, subprocess.SubprocessError, ValueError, RecursionError):
    found = None
print(json.dumps({"authored_by": found}))`
const BLIND_CANDIDATES = ['opus', 'fable', 'sonnet']
let BLIND_MODEL = null
async function blindAuthors() {
  const preface = relayPrompt('-', '-').split('\n\ncd ')[0]
  const a = await agent(`${preface}\n\ncd ${REPO} && python3 -I - ${ANCHOR.commit} ${ANCHOR.path} <<'PY'\n${AUTHORS_PY}\nPY`, { label: 'blind:authors', schema: AUTHORS_SCHEMA, model: 'sonnet', effort: 'low' })
  if (!isObj(a) || a.process_exit !== 0 || !hasKey(a, 'authored_by')) throw new Error('execute: blind lens refused: no_answer')
  const ab = a.authored_by
  if (!isObj(ab) || typeof ab.tests !== 'string' || !/\S/.test(ab.tests)) throw new Error('execute: blind lens refused: no_authors')
  const parts = []
  for (const k of Object.keys(ab)) if (k !== 'claims' && k !== 'review' && typeof ab[k] === 'string') for (const p of ab[k].toLowerCase().split(/[^a-z0-9._-]/)) if (p) parts.push(p)
  BLIND_MODEL = BLIND_CANDIDATES.find((c) => !parts.some((p) => p.includes(c) || c.includes(p))) || null
  if (BLIND_MODEL === null) throw new Error('execute: blind lens refused: no_model')
  log(`blind lens on ${BLIND_MODEL}`)
}
if (BLIND) await blindAuthors()
'''
SAMPLE_DEFS = r'''// ---- sample: the fourth lens
const BLIND_SCHEMA = @BS@
const BLIND_TAGS = ['FAIL-OPEN', 'FAIL-CLOSED', 'GAP']
const blindPrompt = (u, s) => `@BLIND1@\n${u.spec}\n@BLIND3@`
const blindReadable = (v) => isObj(v) && Array.isArray(v.findings) && v.findings.every((f) => isObj(f) && BLIND_TAGS.includes(f.tag) && typeof f.file === 'string' && typeof f.problem === 'string' && typeof f.required_fix === 'string')
function blindVerdict(v) {
  if (v === null || v === undefined) return { blocking: [{ file: '-', problem: 'blind reviewer returned nothing', required_fix: 're-run the lens' }], minor: [] }
  if (!blindReadable(v)) return { blocking: [{ file: '-', problem: 'blind reviewer answer unreadable', required_fix: 're-run the lens' }], minor: [] }
  return {
    blocking: v.findings.filter((f) => f.tag === 'FAIL-OPEN').map((f) => ({ file: f.file, problem: 'FAIL-OPEN: ' + f.problem, required_fix: f.required_fix })),
    minor: v.findings.filter((f) => f.tag !== 'FAIL-OPEN').map((f) => `${f.tag}: ${f.file}: ${f.problem}`),
  }
}
async function blindLens(u, round, summary, later, fixCommits, prior, verdicts) {
  const scoped = round > 0 && prior.blind !== undefined ? rescope(round, fixCommits, prior.blind) : ''
  const v = await agent(blindPrompt(u, summary) + later + scoped, { label: `verify:blind:${u.key}${round ? `:r${round}` : ''}`, phase: u.key, schema: BLIND_SCHEMA, model: BLIND_MODEL, effort: 'high' })
  verdicts.push(blindVerdict(v))
  if (v !== null && v !== undefined) prior.blind = v
}
'''
SAMPLE_PATCHES = (
    ("const LEGACY = args.legacy_handoff === true\n", "const LEGACY = args.legacy_handoff === true\n" + SAMPLE_CHECK),
    (ANCHOR_LOG, ANCHOR_LOG + SAMPLE_AUTHORS),
    ("const results = []\n", SAMPLE_DEFS + "const results = []\n"),
    ("      if (v) prior[l.id] = v\n    }\n",
     "      if (v) prior[l.id] = v\n    }\n    if (BLIND) await blindLens(u, round, summary, later, fixCommits, prior, "
     "verdicts)\n"),
)


@functools.lru_cache(maxsize=None)
def sample_text():
    l1, l3 = blind_lines()
    assert not any(ch in l1 + l3 for ch in "`\\"), "BLIND holds a character a JS template would read"
    subs = {"@AS@": doc_literal(AS_LEAD), "@BS@": doc_literal(BS_LEAD),
            "@BLIND1@": l1.replace("${J(s)}", "${JSON.stringify(s)}"), "@BLIND3@": l3}
    pat = "|".join(re.escape(k) for k in subs)
    edits = [(f, re.sub(pat, lambda m: subs[m.group(0)], r)) for f, r in SAMPLE_PATCHES]
    return apply_edits(base_text(), edits, "sample")


def write_sample(path):
    """Write the sample out, e.g. to run every test on it: EXECUTE_WORKFLOW=<path> (all green)."""
    with open(path, "w", encoding="utf-8") as f:
        f.write(sample_text())


def mutant_names(cid):
    """MUTANTS[cid], then any descriptor entry it lacks (that test reads red: a list that misses an entry)."""
    return MUTANTS[cid] + [m.get("name") for m in (descriptor(cid) or {}).get("mutants", [])
                           if m.get("name") not in MUTANTS[cid]]


def check_mutant(cid, name, tmpf):
    """A mutant: every named row holds on the sample; the planted fault (or the perturbed oracle, or EX0 itself for
    the null-target) turns each named row red for the named reason; then (red today by design) the first named row
    on EX, with its pair when that row's half holds today."""
    assert name in MUTANTS[cid], f"{cid} mutant {name}: a descriptor entry MUTANTS does not list (mutants-listed guard)"
    ms = [m for m in (descriptor(cid) or {}).get("mutants", []) if m.get("name") == name]
    assert len(ms) == 1, f"{cid}: descriptor holds no single mutant {name!r} (R18: a claim with no mutant is UNKNOWN)"
    m = ms[0]
    assert m.get("rows") and m.get("problem_contains"), f"{name}: a mutant names its rows and its reason"
    assert all(claim_of(r) == cid for r in m["rows"]), f"{name}: a row of another claim"
    sample = sample_text()
    for r in m["rows"]:
        good = row_problems(cid, r, sample, tmpf)
        assert not good, f"the sample misses row {r} (a row no build could meet?): " + "\n".join(good)
    if m.get("target") == "base":
        bad = base_text()
    else:
        bad = apply_edits(sample, [(e["find"], e["replace"]) for e in m.get("edits", [])], name)
        assert bad != sample or m.get("oracle"), f"{name}: no edit, no oracle and no target: a no-op mutant"
    ok, err = parses(bad, tmpf)
    assert ok, f"{name} does not parse (a syntax error never counts as the kill): {err}"
    for r in m["rows"]:
        probs = row_problems(cid, r, bad, tmpf, oracle=m.get("oracle"))
        assert probs, f"{name} survives row {r} (UNKNOWN: the row cannot say no to this fault)"
        assert any(m["problem_contains"] in x for x in probs), f"{name} turns row {r} red for another reason: {probs}"
    today = real_problems(cid, m["rows"][0], tmpf)
    assert not today, "red today by design (EX is not built yet):\n" + "\n".join(today)


def assert_clean(problems):
    assert not problems, "\n".join(problems)


# ---- tests -----------------------------------------------------------------------------------------------------------
@pytest.mark.parametrize("row", [r for r in ROWS[C11] if r != "11q"])
def test_C_GLB_11_absent_or_false_runs_as_today_and_a_non_boolean_throws_first(row, tmp_path_factory):
    """@claim C-GLB-11 · rows 11a-11p: (a) blind_lens absent, false or present as undefined gives EX0's record for the
    same row, whole (11a: one unit blocked by the spec lens in all three rounds, in each of the three runs; 11b: three
    units; 11c: a tamper; 11d: an anchor refusal), and 11a's returned row equals the doc's; (b) null, "true", 1, 0, "",
    [], {} and "false" each throw `execute: blind_lens must be true or false` (Error) with zero calls and no log
    (11e-11l), while a row that also fails one of EX0's checks gets EX0's whole record and message (11m-11o); (c) true
    passes the check: the first call is anchor:start (11p). Rows whose half holds today pair with row 13a."""
    assert_clean(real_problems(C11, row, tmp_path_factory))


def test_C_GLB_11_every_row_reads_only_the_ten_args_keys(tmp_path_factory):
    """@claim C-GLB-11 · row 11q (d): on every run of every row of C-GLB-11, -12 and -13, every key read from the args
    Proxy (get, `in`, descriptor, own keys) is one of slice A's nine names or blind_lens, and from a unit only key, spec
    and test_ids; EX's text reads args only as `!args`, args.<name> or args[<quoted name>] with a name from the ten
    (slice A's scanner, EX0's nine names as its oracle); paired with row 13a."""
    assert_clean(real_problems(C11, "11q", tmp_path_factory))


@pytest.mark.parametrize("name", mutant_names(C11))
def test_C_GLB_11_mutants_turn_their_rows_red(name, tmp_path_factory):
    """@claim C-GLB-11 · can say NO: EX0 (null-target: every bad value runs on), null read as absent, truthiness, the
    check after anchor:start or before EX0's own checks, a blind relay or a log line for false, a read of args.blindLens
    or a destructured read, a perturbed status and a dropped doc row each turn their rows red. Edge faults too: another
    message, a string thrown in place of an Error, a log line before the refusal, true refused, an absent value that
    runs the lens, the check after the unit check or after the legacy check, a read of a unit key outside the three,
    the own keys, a spread or an alias of args, and a second new key in a true run."""
    check_mutant(C11, name, tmp_path_factory)


@pytest.mark.parametrize("row", ROWS[C12])
def test_C_GLB_12_one_authors_relay_picks_the_blind_model_or_refuses(row, tmp_path_factory):
    """@claim C-GLB-12 · rows 12a-12aa: with blind_lens true and an anchor that holds, the one call right after
    anchor:start is blind:authors (sonnet, low effort, no phase, schema J(AS)), its prompt EX0's relay preface, a blank
    line and the heredoc block `cd REPO && python3 -I - <commit> <path> <<'PY'` ... `PY`, with no anchor digest; its
    answer picks M (the first of opus, fable, sonnet no test-author part matches: tests and every other string key but
    claims and review, lower-cased, split into name parts, matched by substring either way) or refuses with no_answer,
    no_authors or no_model before any builder, thrown as an Error (the record anchor:start, blind:authors; today's anchor
    line alone);
    otherwise `blind lens on M` follows the anchor line and every blind call runs on M. 12u-12w run the program for real
    on a temp repo whose anchored commit, HEAD and working copy disagree: it prints {"authored_by": X} from the anchored
    commit (null when that text is no JSON, the path is missing, or the value is no object) and changes nothing; 12ac and
        12ad: a replace ref or one GIT_* variable of the caller's env (per case) changes nothing it prints. An
    anchor refusal keeps EX0's record (12y extension). 12aa: EX holds one String.raw (paired with row 13a)."""
    assert_clean(real_problems(C12, row, tmp_path_factory))


@pytest.mark.parametrize("slug,model", BO)
def test_C_GLB_12_the_plugins_own_handoffs_pick_their_blind_model(slug, model, tmp_path_factory):
    """@claim C-GLB-12 · B_o: the authors program the build writes, run for real on the repo that holds this plugin at
    its HEAD (read only: porcelain status and HEAD unchanged), prints the committed handoff's authored_by (the test's
    own `git show`), and the blind lens runs on the model the doc names: the loop-glue handoff (tests opus,
    kill_rows_after_build sonnet) on fable, the pipeline-config handoff (tests fable) on opus."""
    assert_clean(bo_problems(slug, model, ex_text(), tmp_path_factory))


@pytest.mark.parametrize("name", mutant_names(C12))
def test_C_GLB_12_mutants_turn_their_rows_red(name, tmp_path_factory):
    """@claim C-GLB-12 · can say NO: EX0 (no relay), the candidates in another order, exact-name matching, review or
    claims counted, kill_rows_after_build ignored, a blank tests value taken, a non-string read through J, two codes
    merged, a phase on the relay, the relay after the first builder, a second String.raw, an anchor digest in the
    prompt, a program that reads HEAD or the working copy, writes, or passes a non-object, no blind-model log line, the
    blind lens on the review model, and a perturbed model each turn their rows red, as does a refusal thrown as a
    string, as a TypeError or as a plain object named Error in place of an Error (12f, 12j, 12o-err). MUTANTS lists
    every mutant by name: a descriptor that drops one, or adds one the list lacks, reads red. Edge faults too: a match by prefix
    only or with empty parts kept, a split that keeps or cuts a wrong character (dot, underscore, dash, digit, white
    space, punctuation), a no-break space taken as text, the refusals checked in another order, a process_exit check
    looser than the number 0, a list value counted as a part, no relay for a legacy v1 anchor, and a program that keeps
    string values only or only three keys."""
    check_mutant(C12, name, tmp_path_factory)


@pytest.mark.parametrize("row", ROWS[C13])
def test_C_GLB_13_a_fourth_lens_after_tests_blocks_on_fail_open_only(row, tmp_path_factory):
    """@claim C-GLB-13 · rows 13a-13o, against EX0 on the merged row row' (the tests lens's answer of each round with
    V_blind of that round's blind answer appended): the labels are row''s with blind:authors after anchor:start and
    verify:blind:<key>[:r<r>] after each verify:tests call, on M (fable), effort high, phase the unit's key, schema
    J(BS), prompt BLIND(u, s_r) + later_i + SCOPED with the blind lens's own last non-null answer; every other call
    equals row''s (fix prompts with their lists), a re-verify tests prompt with its own prior; returned and logs equal
    row''s (the blind-model line, 4 verdicts); FAIL-OPEN blocks, GAP and FAIL-CLOSED become notes, a null or ill-formed
    answer blocks, and a unit that stops before its lenses has no blind call."""
    assert_clean(real_problems(C13, row, tmp_path_factory))


@pytest.mark.parametrize("name", mutant_names(C13))
def test_C_GLB_13_mutants_turn_their_rows_red(name, tmp_path_factory):
    """@claim C-GLB-13 · can say NO: EX0 (three lenses), the blind lens before tests or in round 0 only, the tests
    prior in its SCOPED, no later rule, FAIL-CLOSED or GAP blocking, FAIL-OPEN as a note or without its prefix, a null
    answer read as no finding, the stub's PASS read as a pass, an unknown tag read as GAP, the blind items first, a
    status blocked_by_blind, the round line counting 3, a falsy answer read as null, the blind items merged into the
    tests verdict, another model, effort or schema, a blind call in a failed unit, and a perturbed BLIND word each turn
    their rows red. Reading and prior faults too: a tag matched without its case, an extra key read as unreadable, a
    readable-shape check dropped (problem, fix, finding object, file type) or loosened to one good finding, a prior
    shared by the units, SCOPED placed before the later rule, the later rule kept to round 0, and a prior that keeps the
    first answer or resets on a null answer."""
    check_mutant(C13, name, tmp_path_factory)
