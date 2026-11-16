"""The child's R-TRUTH-12 changes: claims C-TRUTH-29 to C-TRUTH-34 of docs/specs/truth-phases-claims.md (lane `changes`).

The child is truth-loop.workflow.js beside this file; TRUTH_CHILD_WORKFLOW=<path to a scratch copy> points every test
at another text (the mutation sweep, or a written-out sample). Every test names its claim in its name and carries an
`@claim` tag; rows come from fixtures/known-bad/C-TRUTH-29.changes.json to C-TRUTH-34.changes.json (the doc's rows
with their expected values; ROWS below is the rows-listed guard, extension rows carry a `-` suffix).

The C-stub (claims 0.3) runs a temp copy of the child under node in a fresh vm context whose only globals are the
Workflow script API (args, agent, parallel, pipeline, phase, log, budget, workflow). Its runtime tail is the house
stub, HARNESS_JS of test_gate_phase_workflow.py, imported and cut at one anchor (never copied); CSTUB_HEAD below
holds its agent(). agent() answers by label (claims, tests, claims-check, claims-check-final, claims-check-spec,
review, claims-recheck, equivalents-judge, handoff) from the row, a claims-recheck or equivalents-judge answer chosen
by opts.model (null or unlisted: that model answers nothing); a lane label (`tests:<key>`, `tests-merge`,
`review:<key>`, `review-merge`) from the row only when the row names it in its answers (C-TRUTH-33's throw sweep;
every other row leaves it schema-filled); and, for any other label, by content: a writer prompt
(a TG line: a token ending in truth_gate.py followed by `facts`) answers R-TRUTH-06's echo computed from its J by
Derive, or the row's override, plus `sha256` = the row's digest for that write (H1, then H2); a commit prompt (holds
`docs: review facts for <slug>`) answers every string field whose name holds `sha` with that digest; a base-read
prompt (holds `<base>:<facts_path>`, the revision `git show <base>:<facts_path>` names) answers the row's base facts
(text in string fields, the object in object fields; absent: empty text; a row's `base_facts_raw` is the file's own
bytes, 33d-base: text that is not JSON); a commit prompt's sha answer is the row's `commit_sha` for that write when it
names one (33d-commit: a commit that confirms another file); a prompt that names the facts path any
other way answers the row's other copy when the row has one (32c). Any other prompt gets its schema filled as the
house stub fills it. A throw counts only when deliberate (NOT_A_DELIBERATE_THROW, imported).

Oracles (R17): the doc's rows, the stub's own answers (J must equal them: an agent-written or trimmed J reads red),
digests the test chose (H1 != H2), the bytes the test wrote, and for C-TRUTH-34 and 31c the child's text at base
b1de320, read by `git show` (sha256 starting 72a5de8a, as the claims header pins it). Nothing expected comes from the
child's own output. C-TRUTH-31 runs the handoff prompt's own command for real (bash, the heredoc as the prompt holds
it) against a temp git repo standing in for the review worktree W (claims 0.2's G, minus facts, ledger and handoff),
with the pytest shim (claims 0.2) first on PATH and the pinned write_handoff.py beside this file.

Can say NO (R6, R18): each row is a B_f. The code faults (`mutants` in each fixture) are planted in a sample of
R-TRUTH-12 written here from the spec's text as patches over the base text (house pattern WF_SAMPLE_R9; test-only,
never shipped, never the build): the sample meets every row, each fault turns its named rows red for its named
reason and still parses; an `oracle` entry perturbs one expected value instead (null-oracle). Each mutant test ends
with its first row, and that row's pair, on the real child, so it reads red until the build. write_sample(path)
writes the sample out.

Red today by design: the child at base ignores gate_scripts_dir, facts_path and test_command, logs and returns the
first-choice re-check model and has no equivalents_judge.model, so every row of 29 to 33 reads red; the halves that
hold today pair with a half that needs the build (claims 0.4): each 34 row with 29a, 31c with 31a, 32d with 32a, 33f
with 33a, each plain half of a 33 row (`also_plain`) after that row's own tail check, and 32c's own absent name with
its base names.
"""
import functools
import json
import os
import re
import shlex
import shutil
import subprocess
import sys
import tempfile

import pytest

HERE = os.path.dirname(os.path.abspath(__file__))
PLUGIN = os.path.normpath(os.path.join(HERE, "..", "..", ".."))
PIPE_DIR = os.path.join(PLUGIN, "skills", "pipeline", "scripts")
for _d in (HERE, PIPE_DIR):
    if _d not in sys.path:
        sys.path.insert(0, _d)

from test_write_handoff_fixtures import CLAIMS_CHECK, put, sha_bytes  # noqa: E402  explicit names only
from test_gate_phase_workflow import HARNESS_JS, NOT_A_DELIBERATE_THROW, workflow_body  # noqa: E402  explicit names only

CHILD = os.environ.get("TRUTH_CHILD_WORKFLOW") or os.path.join(HERE, "truth-loop.workflow.js")
FIXTURES = os.path.join(PLUGIN, "fixtures", "known-bad")
BASE_COMMIT = "b1de320"  # claims header: Today = base b1de320 of truth-loop/v2
BASE_SHA256_PREFIX = "72a5de8a"  # claims header: truth-loop.workflow.js (72a5de8a...)
NODE_TIMEOUT = 60  # seconds per stub run; a hang reads red, never a retry (R13)
RUN_TIMEOUT = 300  # seconds for the real handoff command (claims 0.4)

C29, C30, C31, C32, C33, C34 = (f"C-TRUTH-{n}" for n in range(29, 35))
ROWS = {  # the doc's rows (rows-listed guard): a row its fixture lacks still runs, and reads red
    C29: ["29a", "29b", "29c", "29d", "29e", "29f", "29g"],
    C30: ["30a", "30b", "30c", "30d"],
    C31: ["31a", "31b", "31c"],
    C32: ["32a", "32b", "32c", "32d"],
    C33: ["33a", "33b", "33c", "33d", "33e", "33f"],
    C34: ["34a", "34b", "34c", "34d", "34e"],
}

SLUG = "acme-1"
BASE = "0123456789abcdef0123456789abcdef01234567"
FACTS = "docs/specs/acme-review-facts.json"
T_CMD = "pytest -q tests/test_acme.py"  # C-TRUTH-31 31a
H1 = sha_bytes(b"facts write 1")
H2 = sha_bytes(b"facts write 2")
AUTHORS = {"claims": "model-c", "tests": "model-t", "review": "model-r"}  # C-TRUTH-30's row setup
TEST_IDS = ["tests/test_acme.py::test_C_ACME_01_known_bad_reads_red",
            "tests/test_acme.py::test_C_ACME_02_known_bad_reads_red"]
TAIL_ANCHOR = "async function parallel(thunks) {"  # where the house stub's runtime tail starts


# ---- the C-stub ----------------------------------------------------------------------------------------------------
CSTUB_HEAD = r'''"use strict"
// C-stub (truth-phases claims 0.3): runs a child body in a fresh vm context; agent() answers by label from the row,
// and by content: writer prompt (TG line, subcommand facts), commit prompt, base-read prompt, other copy (32c).
// argv: <body file> <row json>. stdout: one JSON object {threw, threw_name, returned, returned_type, calls, phases, logs}.
const fs = require('fs')
const vm = require('vm')

const [bodyPath, scenarioPath] = process.argv.slice(2)
const body = fs.readFileSync(bodyPath, 'utf8')
const sc = JSON.parse(fs.readFileSync(scenarioPath, 'utf8'))
const calls = []
const phases = []
const logs = []
let currentPhase = null
let settled = false
const A = sc.args || {}
const LABELS = ['claims', 'tests', 'claims-check', 'claims-check-final', 'claims-check-spec', 'review', 'claims-recheck',
  'equivalents-judge', 'handoff']
let writes = 0
let lastDigest = null

// POSIX shell words of one line (quotes, backslashes, concatenation); null when a quote never closes
function shellWords(line) {
  const out = []
  let cur = null
  let i = 0
  const n = line.length
  while (i < n) {
    const c = line[i]
    if (c === ' ' || c === '\t') { if (cur !== null) { out.push(cur); cur = null } i += 1; continue }
    if (cur === null) cur = ''
    if (c === "'") {
      const j = line.indexOf("'", i + 1)
      if (j < 0) return null
      cur += line.slice(i + 1, j)
      i = j + 1
    } else if (c === '"') {
      i += 1
      let closed = false
      while (i < n) {
        const d = line[i]
        if (d === '"') { closed = true; i += 1; break }
        if (d === '\\' && i + 1 < n && '"\\$`'.includes(line[i + 1])) { cur += line[i + 1]; i += 2; continue }
        cur += d
        i += 1
      }
      if (!closed) return null
    } else if (c === '\\' && i + 1 < n) {
      cur += line[i + 1]
      i += 2
    } else {
      cur += c
      i += 1
    }
  }
  if (cur !== null) out.push(cur)
  return out
}

// a TG line: a prompt line holding a token ending in truth_gate.py followed by the subcommand token
function tgLine(prompt, sub) {
  for (const line of String(prompt).split('\n')) {
    if (!line.includes('truth_gate.py')) continue
    const w = shellWords(line)
    if (!w) continue
    for (let k = 0; k + 1 < w.length; k++) {
      if (/truth_gate\.py$/.test(w[k]) && w[k + 1] === sub) return { line, argv: w.slice(k + 2) }
    }
  }
  return null
}

function flagValue(argv, name) {
  for (let i = 0; i < argv.length; i++) {
    if (argv[i] === name && i + 1 < argv.length) return argv[i + 1]
    if (argv[i].startsWith(name + '=')) return argv[i].slice(name.length + 1)
  }
  return null
}

function typeOf(s) {
  if (!s || typeof s !== 'object') return null
  const t = Array.isArray(s.type) ? s.type.find((x) => x !== 'null') : s.type
  return t || (s.properties ? 'object' : null)
}

// "its schema filled as today": the house stub's fill with the verdict `pass`
function fill(schema, allTrue) {
  if (!schema || typeof schema !== 'object') return null
  if (Array.isArray(schema.enum)) return schema.enum.includes('pass') ? 'pass' : schema.enum[0]
  const t = typeOf(schema)
  if (t === 'object') {
    const out = {}
    for (const [k, v] of Object.entries(schema.properties || {})) {
      if (v && v.type === 'string' && !v.enum && /verdict|status/i.test(k)) out[k] = 'pass'
      else if (v && v.type === 'boolean' && (allTrue || /pass|ok|verdict/i.test(k))) out[k] = true
      else out[k] = fill(v, allTrue)
    }
    return out
  }
  if (t === 'string') return 'stub-report'
  if (t === 'boolean') return !!allTrue
  if (t === 'number' || t === 'integer') return 0
  if (t === 'array') return []
  return null
}

function sortKeys(v) {
  if (Array.isArray(v)) return v.map(sortKeys)
  if (v && typeof v === 'object') { const o = {}; for (const k of Object.keys(v).sort()) o[k] = sortKeys(v[k]); return o }
  return v
}

// canonical bytes (claims 0.1): sorted keys, two-space indent, ASCII escapes, one trailing newline
function canonical(o) {
  return JSON.stringify(sortKeys(o), null, 2).replace(/[\u0080-￿]/g, (c) => '\\u' + c.charCodeAt(0).toString(16).padStart(4, '0')) + '\n'
}

// R-TRUTH-06's echo of J by Derive: models, and the four lists the script derives
function derive(J, path) {
  const entries = J.recheck && Array.isArray(J.recheck.entries) ? J.recheck.entries : []
  const claimsWhere = (f) => entries.filter((e) => e && typeof e === 'object' && f(e)).map((e) => e.claim)
  const eq = J.equivalents && typeof J.equivalents === 'object' ? J.equivalents : null
  return {
    ok: true, exit: 0, phase: 'facts', path,
    models: J.models === undefined ? null : J.models,
    contradicts: claimsWhere((e) => e.verdict === 'CONTRADICTS'),
    invented: claimsWhere((e) => e.verdict === 'INVENTED'),
    toothless: claimsWhere((e) => e.test_can_say_no === false),
    survivors: eq && Array.isArray(eq.survivors) ? eq.survivors.map((s) => (s && typeof s === 'object' ? s.mutant : s)) : [],
  }
}

function writerAnswer(tg) {
  writes += 1
  const n = writes
  const digest = (sc.digests || [])[n - 1] || null
  lastDigest = digest
  let J = null
  try { J = JSON.parse(flagValue(tg.argv, '--facts-json')) } catch (e) { J = null }
  let out = J && typeof J === 'object' && !Array.isArray(J)
    ? derive(J, flagValue(tg.argv, '--facts'))
    : { ok: false, exit: 2, phase: 'facts', error: 'facts_invalid: --facts-json' }
  const ov = (sc.writer || {})[String(n)]
  if (ov && ov.replace) out = JSON.parse(JSON.stringify(ov.replace))
  else if (ov && ov.patch) Object.assign(out, JSON.parse(JSON.stringify(ov.patch)))
  if (out.exit === 0 && !('sha256' in out) && digest) out.sha256 = digest
  return { n, out, digest }
}

// a relay copies the printed JSON's fields into its schema; a field the JSON lacks gets the JSON text (string; the
// digest when its name holds sha), the object (object), the exit (number), ok (boolean)
function relayInto(obj, schema, digest) {
  if (!schema || typeof schema !== 'object' || !schema.properties) return JSON.stringify(obj)
  const out = schema.additionalProperties === false ? {} : Object.assign({}, obj)
  for (const [k, v] of Object.entries(schema.properties)) {
    if (k in obj) { out[k] = obj[k]; continue }
    const t = typeOf(v)
    if (t === 'string') out[k] = /sha/i.test(k) && digest ? digest : JSON.stringify(obj)
    else if (t === 'object') out[k] = obj
    else if (t === 'number' || t === 'integer') out[k] = typeof obj.exit === 'number' ? obj.exit : 2
    else if (t === 'boolean') out[k] = obj.ok === true
    else if (t === 'array') out[k] = []
    else out[k] = null
  }
  return out
}

// a file read: the text in string fields (empty when absent; error-named fields hold git's refusal instead), the
// object in object fields, presence in booleans, git's exit (0, or 128 for a missing path) in numbers
function readAnswer(obj, schema, raw) {
  const rawText = typeof raw === 'string' ? raw : null  // a row's own bytes (33d-base: a file that is not JSON)
  const present = rawText !== null || (obj !== null && obj !== undefined)
  const text = rawText !== null ? rawText : present ? canonical(obj) : ''
  const refusal = present ? '' : `fatal: path '${A.facts_path}' does not exist in '${A.base}'`
  if (!schema || typeof schema !== 'object' || !schema.properties) return text
  const out = {}
  for (const [k, v] of Object.entries(schema.properties)) {
    const t = typeOf(v)
    if (t === 'string') out[k] = /err/i.test(k) ? refusal : text
    else if (t === 'object') out[k] = rawText !== null ? rawText : present ? obj : null
    else if (t === 'boolean') out[k] = present
    else if (t === 'number' || t === 'integer') out[k] = present ? 0 : 128
    else if (t === 'array') out[k] = []
    else out[k] = rawText !== null ? rawText : present ? obj : null
  }
  return out
}

function commitAnswer(schema) {
  // a row may make the commit after write n name another file (`commit_sha: {"<n>": "<hex>"}`, 33d-commit)
  const d = (sc.commit_sha || {})[String(writes)] || lastDigest || ''
  if (!schema || typeof schema !== 'object' || !schema.properties) return d
  const out = {}
  for (const [k, v] of Object.entries(schema.properties)) {
    const t = typeOf(v)
    if (t === 'string') out[k] = /sha/i.test(k) ? d : /err/i.test(k) ? '' : 'committed'
    else if (t === 'boolean') out[k] = true
    else if (t === 'number' || t === 'integer') out[k] = 0
    else if (t === 'array') out[k] = []
    else out[k] = fill(v, true)
  }
  return out
}

function labelAnswer(label, model, schema) {
  const table = sc.answers || {}
  if (!(label in table)) { const f = fill(schema, false); return f === null ? 'pass' : f }
  const spec = table[label]
  if (spec && typeof spec === 'object' && !Array.isArray(spec) && spec.by_model) {
    const a = spec.by_model[model]
    return a === undefined ? null : a
  }
  return spec
}

function isBaseRead(text) {
  if (!A.base || !A.facts_path) return false
  return text.includes(`${A.base}:${A.facts_path}`) || text.includes(`${A.base}:./${A.facts_path}`)
}

let toInner = (v) => v

async function agent(prompt, opts) {
  const o = opts || {}
  const text = String(prompt)
  const rec = { i: calls.length, label: o.label ?? null, model: o.model ?? null, effort: o.effort ?? null,
    phase: currentPhase, prompt: text, schema_keys: o.schema && o.schema.properties ? Object.keys(o.schema.properties) : null,
    kind: 'other' }
  calls.push(rec)
  let answer
  // a lane label (`tests:<key>`, `tests-merge`, `review:<key>`, `review-merge`) is schema-filled as today unless a row
  // names it in `answers` (C-TRUTH-33's sweep makes a lane or a merge fail that way); no other row changes
  const named = !!rec.label && Object.prototype.hasOwnProperty.call(sc.answers || {}, rec.label)
  if (LABELS.includes(rec.label) || named) {
    rec.kind = 'label'
    answer = labelAnswer(rec.label, rec.model, o.schema)
  } else {
    const tg = tgLine(text, 'facts')
    if (tg) {
      rec.kind = 'writer'
      const w = writerAnswer(tg)
      rec.write_no = w.n
      rec.echo = w.out
      // a row may make the writer's relay answer nothing at all (`writer: {"<n>": {"nothing": true}}`)
      const ovw = (sc.writer || {})[String(w.n)]
      answer = ovw && ovw.nothing ? null : relayInto(w.out, o.schema, w.digest)
    } else if (A.slug && text.includes(`docs: review facts for ${A.slug}`)) {
      rec.kind = 'commit'
      rec.digest = lastDigest
      answer = commitAnswer(o.schema)
    } else if (isBaseRead(text)) {
      rec.kind = 'base-read'
      answer = readAnswer(sc.base_facts === undefined ? null : sc.base_facts, o.schema, sc.base_facts_raw)
    } else if (A.facts_path && text.includes(A.facts_path) && sc.other_facts !== undefined) {
      rec.kind = 'other-read'
      answer = readAnswer(sc.other_facts, o.schema)
    } else {
      answer = fill(o.schema, false)
      if (answer === null) answer = 'pass'
    }
  }
  if (answer === undefined) answer = null
  rec.answered = answer !== null
  return toInner(answer)
}

'''


def cstub_js():
    assert HARNESS_JS.count(TAIL_ANCHOR) == 1, "the house stub's runtime tail anchor must occur exactly once"
    return CSTUB_HEAD + HARNESS_JS[HARNESS_JS.index(TAIL_ANCHOR):]


def need(tool):
    path = shutil.which(tool)
    assert path, f"{tool} absent from PATH: red, never a skip (R1)"
    return path


def read_file(path):
    with open(path, encoding="utf-8") as f:
        return f.read()


def child_text():
    return read_file(CHILD)


@functools.lru_cache(maxsize=None)
def base_text():
    """The child at base, by `git show` (C-TRUTH-34's oracle), checked against the digest prefix the claims pin."""
    p = subprocess.run([need("git"), "-C", HERE, "show", f"{BASE_COMMIT}:./truth-loop.workflow.js"],
                       capture_output=True, timeout=NODE_TIMEOUT)
    assert p.returncode == 0, f"git show {BASE_COMMIT}: exit {p.returncode}: {p.stderr[-400:]!r}"
    assert sha_bytes(p.stdout).startswith(BASE_SHA256_PREFIX), "the base text is not the one the claims pin"
    return p.stdout.decode("utf-8")


def fixture(cid):
    """The claim's B_f record; a missing file reads as no rows, so every doc row of that claim reads red."""
    path = os.path.join(FIXTURES, f"{cid}.changes.json")
    if not os.path.isfile(path):
        return {"rows": {}, "mutants": []}
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def row_params(cid):
    extra = [r for r in fixture(cid).get("rows", {}) if r not in ROWS[cid]]
    return ROWS[cid] + extra


def mutant_params(cid):
    return [m["name"] for m in fixture(cid).get("mutants", [])]


# ---- stub rows -----------------------------------------------------------------------------------------------------
def entry(claim, verdict, can_say_no=True, note="follows from the spec"):
    return {"claim": claim, "verdict": verdict, "spec_quote": "none" if verdict == "INVENTED" else "R-ACME-01 · a",
            "test_can_say_no": can_say_no, "note": note}


RECHECK = {  # claims-recheck answers (RECHECK_SCHEMA), chosen by name in a fixture row
    "clean": {"changed": True, "diff_stat": "docs/specs/acme-claims.md | 4 ++--",
              "entries": [entry("C-ACME-01", "SUPPORTED"), entry("C-ACME-02 b2", "INVENTED", note="a sensible default")],
              "wording_only_hunks": 1, "summary": "two entries, none contradicts"},
    "contradicts": {"changed": True, "diff_stat": "docs/specs/acme-claims.md | 6 +++---",
                    "entries": [entry("C-ACME-01", "SUPPORTED"),
                                entry("C-ACME-02", "CONTRADICTS", note="R-ACME-02 says otherwise")],
                    "wording_only_hunks": 0, "summary": "one entry contradicts the spec"},
    "empty": {"changed": False, "diff_stat": "", "entries": [], "wording_only_hunks": 0,
              "summary": "claims doc unchanged by review"},
    "many": {"changed": True, "diff_stat": "docs/specs/acme-claims.md | 9 ++++----",
             "entries": [entry("C-ACME-01", "SUPPORTED"), entry("C-ACME-02 isn't", "INVENTED", note="an owner decides"),
                         entry("claims §0.4", "SUPPORTED", can_say_no=False, note="its test cannot say no"),
                         entry("C-ACME-09 e15", "SUPPORTED")],
             "wording_only_hunks": 2, "summary": "four entries, one toothless"},
    "pair": {"changed": True, "diff_stat": "docs/specs/acme-claims.md | 6 ++++--",
             "entries": [entry("C-ACME-01", "SUPPORTED"), entry("C-ACME-02 b2", "INVENTED", note="a sensible default"),
                         entry("C-ACME-03 b3", "INVENTED", note="a sensible default")],
             "wording_only_hunks": 1, "summary": "three entries, two invented"},
}
JUDGE = {  # equivalents-judge answers (EQUIV_SCHEMA)
    "clean": {"checked": 1, "survivors": [], "equivalent": [{"mutant": "M2", "reason": "no input the claims allow tells them apart"}],
              "summary": "one equivalent"},
    "survivors": {"checked": 2, "survivors": [{"mutant": "M7", "input": "I7", "breaks": "B7", "kill_row": "K7"}],
                  "equivalent": [{"mutant": "M2", "reason": "no input the claims allow tells them apart"}],
                  "summary": "one survivor"},
}


def default_answers():
    report = json.dumps({"ok": True, "exit": 0, "counts": {"claims": 2}})
    return {
        "claims": {"sha": "c1" * 20, "branch": f"truth/{SLUG}-claims", "claims_path": "docs/specs/acme-claims.md",
                   "claim_count": 2, "claim_ids": ["C-ACME-01", "C-ACME-02"], "top_claims": ["C-ACME-01 · a"],
                   "open_questions": []},
        "tests": {"by_model": {"model-t": {
            "sha": "c2" * 20, "branch": f"truth/{SLUG}-tests", "test_files": ["tests/test_acme.py"],
            "claims_covered": ["C-ACME-01", "C-ACME-02"], "uncovered_claims": [], "red_today": TEST_IDS,
            "green_today": [], "can_say_no_proof": "each known-bad fixture turns its test red",
            "run_command": "python3 -m pytest -q tests/test_acme.py"}}},
        "claims-check": {"ok": True, "exit": 0, "report": report},
        "review": {"sha": "c3" * 20, "branch": f"truth/{SLUG}-review", "problems": [],
                   "final_test_files": ["tests/test_acme.py"], "final_red_today": TEST_IDS, "final_green_today": [],
                   "verdict": "claims and tests hold"},
        "claims-check-final": {"ok": True, "exit": 0, "report": report},
        "claims-check-spec": {"ok": True, "exit": 0, "report": json.dumps({"ok": True, "exit": 0})},
        "handoff": {"sha": "c4" * 20, "handoff_path": "docs/specs/acme-handoff.json", "mismatch": "none"},
    }


def child_args(repo, mode):
    a = {"target": "the acme feature", "repo": repo, "base": BASE, "claims_path": "docs/specs/acme-claims.md",
         "slug": SLUG, "scripts_dir": HERE, "spec_path": "docs/specs/acme-spec.md",
         "map_path": "docs/specs/acme-claims-map.json", "handoff_path": "docs/specs/acme-handoff.json",
         "fixtures_dir": "fixtures/known-bad", "id_pattern": "C-ACME-[0-9]+", "review_model": "model-r",
         "author_models": ["model-c", "model-t"], "context_paths": ["docs/specs/acme-spec.md"],
         "constraints": "standard library only"}
    assert mode in ("gate", "plain", "plain+facts", "testcmd", "gate+testcmd"), mode
    if mode.startswith("gate"):
        a.update(gate_scripts_dir=PIPE_DIR, facts_path=FACTS)
    if mode == "plain+facts":
        a["facts_path"] = FACTS
    if mode.endswith("testcmd"):
        a.update(test_command=T_CMD, test_hint=f"the tests run with {T_CMD}")
    return a


def stub_row(setup, repo):
    args = child_args(repo, setup.get("mode", "gate"))
    for k in setup.get("drop_args", []):
        args.pop(k, None)
    args.update(setup.get("args", {}))
    answers = default_answers()
    pick = lambda table, v: table[v] if isinstance(v, str) else v  # noqa: E731
    answers["claims-recheck"] = {"by_model": {m: pick(RECHECK, v) for m, v in setup.get("recheck", {"model-c": "clean"}).items()}}
    answers["equivalents-judge"] = {"by_model": {m: pick(JUDGE, v) for m, v in setup.get("judge", {"model-c": "clean"}).items()}}
    answers.update(setup.get("answers", {}))
    if "final_test_files" in setup:
        answers["review"]["final_test_files"] = list(setup["final_test_files"])
    for path, value in setup.get("patch", {}).items():  # one field of an answer: a dotted path, e.g. tests.by_model.model-t.test_files
        *parents, leaf = path.split(".")
        node = answers
        for k in parents:
            node = node[k]
        assert leaf in node, f"patch {path}: the answer has no such field (a fixture typo would pass nothing)"
        node[leaf] = json.loads(json.dumps(value))
    row = {"args": args, "args_absent": False, "answers": answers, "digests": [H1, H2],
           "writer": setup.get("writer", {}), "base_facts": setup.get("base_facts")}
    if "base_facts_raw" in setup:
        row["base_facts_raw"] = setup["base_facts_raw"]
    if "commit_sha" in setup:
        row["commit_sha"] = setup["commit_sha"]
    if "other_facts" in setup:
        row["other_facts"] = setup["other_facts"]
    return row


def run_child(work, text, row):
    """One C-stub run of `text` with `row`; the record is the stub's JSON (never the oracle)."""
    node = need("node")
    os.makedirs(work, exist_ok=True)
    stub, body, rowf = (os.path.join(work, n) for n in ("cstub.cjs", "body.js", "row.json"))
    with open(stub, "w", encoding="utf-8") as f:
        f.write(cstub_js())
    with open(body, "w", encoding="utf-8") as f:
        f.write(workflow_body(text))
    with open(rowf, "w", encoding="utf-8") as f:
        json.dump(row, f)
    p = subprocess.run([node, stub, body, rowf], cwd=work, capture_output=True, text=True, timeout=NODE_TIMEOUT)
    assert p.returncode == 0, f"the C-stub itself failed (exit {p.returncode}): {p.stderr[-2000:]}"
    return json.loads(p.stdout)


def kind_of(c):
    if c["kind"] == "label":
        return {"claims-recheck": "recheck", "equivalents-judge": "judge"}.get(c["label"], c["label"])
    return c["kind"]


class Run:
    def __init__(self, rec, row, text):
        self.rec, self.row, self.text = rec, row, text
        self.args = row["args"]
        self.calls = rec["calls"]
        self.threw, self.threw_name = rec["threw"], rec["threw_name"]
        self.deliberate = self.threw is not None and self.threw_name not in NOT_A_DELIBERATE_THROW
        self.returned, self.logs = rec["returned"], rec["logs"]
        self.kinds = [kind_of(c) for c in self.calls]
        rc = [i for i, c in enumerate(self.calls) if c["label"] == "claims-recheck"]
        self.after_recheck = self.kinds[rc[-1] + 1:] if rc else None
        self.writers = [c for c in self.calls if c["kind"] == "writer"]

    def labelled(self, label):
        return [c for c in self.calls if c["label"] == label]

    def throw_text(self):
        return self.threw if isinstance(self.threw, str) else ""


def short(v, n=300):
    s = v if isinstance(v, str) else json.dumps(v)
    return s if len(s) <= n else s[:n] + "..."


def wt(args, step):
    return f"{args['repo']}/.claude/worktrees/truth-{args['slug']}-{step}"


# ---- C-TRUTH-29: the writer prompt and J, read by the test's own shell split (never the stub's) ----------------------
WRITER_FLAGS = ("--root", "--facts", "--slug", "--claims", "--map", "--base", "--facts-json")
SHELL_CONTROL = {"&&", "||", "|", ";", "&"}
SHELL_REDIRECT = re.compile(r"^\d*(?:>>?|<)")


def tg_facts_lines(prompt):
    found = []
    for line in prompt.split("\n"):
        if "truth_gate.py" not in line:
            continue
        try:
            w = shlex.split(line)
        except ValueError:
            continue
        for k in range(len(w) - 1):
            if w[k].endswith("truth_gate.py") and w[k + 1] == "facts":
                found.append(w[k + 2:])
                break
    return found


def writer_j(call, args, n):
    """(problems, J) for writer prompt n: its flags exactly as C-TRUTH-29 names them, J one shell word."""
    lines = tg_facts_lines(call["prompt"])
    if len(lines) != 1:
        return [f"write {n}: {len(lines)} TG lines with subcommand facts in the writer prompt (one wanted)"], None
    argv, p, pairs = lines[0], [], []
    i = 0
    while i < len(argv):
        t = argv[i]
        if t in SHELL_CONTROL or t.startswith("#"):  # the command ends (a control operator, or a comment in flag place)
            break
        if SHELL_REDIRECT.match(t):  # the shell's, not an argument: 2>&1, >out, or 2> plus its target
            i += 2 if re.fullmatch(r"\d*(?:>>?|<)", t) else 1
            continue
        if t.startswith("--") and "=" in t:
            pairs.append(tuple(t.split("=", 1)))
            i += 1
        elif t.startswith("--") and i + 1 < len(argv):
            pairs.append((t, argv[i + 1]))
            i += 2
        else:
            p.append(f"write {n}: a stray word on the TG line: {short(t, 80)}")
            i += 1
    keys = [k for k, _ in pairs]
    for k in WRITER_FLAGS:
        if keys.count(k) != 1:
            p.append(f"write {n}: {k} given {keys.count(k)} times (once wanted)")
    extra = sorted(set(keys) - set(WRITER_FLAGS))
    if extra:
        p.append(f"write {n}: flags the facts command does not take: {extra}")
    vals = dict(pairs)
    want = {"--root": wt(args, "review"), "--facts": args.get("facts_path"), "--slug": args["slug"],
            "--claims": args["claims_path"], "--map": args["map_path"], "--base": args["base"]}
    for k, v in want.items():
        if k in vals and vals[k] != v:
            p.append(f"write {n}: {k} {short(vals[k], 120)!r}, want {v!r}")
    try:
        j = json.loads(vals["--facts-json"])
    except (KeyError, ValueError):
        return p + [f"write {n}: --facts-json is not one shell word holding JSON"], None
    return p, j


def projection(items, keys):
    return sorted(tuple(json.dumps(x[k]) for k in keys) for x in items)


def j_problems(j, row, exp, n):
    """J of write n against the stub's own answers (R17): C-TRUTH-29's J, field by field, compared whole."""
    rb, jb, rv = exp.get("recheck_by", "model-c"), exp.get("judge_by", "model-c"), exp.get("review_by", AUTHORS["review"])
    rc = row["answers"]["claims-recheck"]["by_model"][rb]
    want_models = dict(AUTHORS, review=rv, recheck=rb, equivalents=jb if n == 2 else None)
    if not isinstance(j, dict):
        return [f"write {n}: J is not a JSON object"]
    p = [f"write {n}: J lacks {k}" for k in ("models", "independence_ok", "recheck", "equivalents") if k not in j]
    if p:
        return p
    if j["models"] != want_models:
        p.append(f"write {n}: J models {short(j['models'])}, want {want_models}")
    # the child's flag, as its result prints it: the reviewer's model apart from both authors' and no toothless entry
    indep = rv not in (AUTHORS["claims"], AUTHORS["tests"]) and not any(e["test_can_say_no"] is False for e in rc["entries"])
    if j["independence_ok"] is not indep:
        p.append(f"write {n}: J independence_ok {j['independence_ok']!r}, want {indep!r}")
    r = j["recheck"]
    if not isinstance(r, dict) or "changed" not in r or "entries" not in r:
        p.append(f"write {n}: J recheck {short(r)} lacks changed or entries")
    else:
        if r["changed"] is not rc["changed"]:
            p.append(f"write {n}: J recheck.changed {r['changed']!r}, want {rc['changed']!r}")
        try:
            got = projection(r["entries"], ("claim", "verdict", "test_can_say_no"))
        except (KeyError, TypeError):
            got = None
        want = projection(rc["entries"], ("claim", "verdict", "test_can_say_no"))
        if got != want:
            p.append(f"write {n}: J recheck.entries {short(r['entries'])} differ from the stub's (claim, verdict, test_can_say_no) {want}")
    eq = j["equivalents"]
    if n == 1:
        if eq is not None:
            p.append(f"write 1: J equivalents {short(eq)}, want null")
        return p
    jd = row["answers"]["equivalents-judge"]["by_model"][jb]
    if not isinstance(eq, dict) or not all(k in eq for k in ("checked", "survivors", "equivalent")):
        return p + [f"write 2: J equivalents {short(eq)} lacks checked, survivors or equivalent"]
    if eq["checked"] != jd["checked"] or isinstance(eq["checked"], bool):
        p.append(f"write 2: J equivalents.checked {eq['checked']!r}, want {jd['checked']!r}")
    for key, fields in (("survivors", ("mutant", "input", "breaks", "kill_row")), ("equivalent", ("mutant",))):
        try:
            got = projection(eq[key], fields)
        except (KeyError, TypeError):
            got = None
        if got != projection(jd[key], fields):
            p.append(f"write 2: J equivalents.{key} {short(eq[key])} differ from the judge's {jd[key]}")
    return p


def throw_problems(run, exp):
    p = []
    want = exp.get("throw")
    if want is True and not run.deliberate:
        p.append(f"no deliberate throw (threw {run.threw!r}, {run.threw_name!r}; returned {short(run.returned, 120)})")
    if want is False and run.threw is not None:
        p.append(f"threw {run.threw_name}: {short(run.threw)}")
    text = run.throw_text()
    if "throw_prefix" in exp and not text.startswith(exp["throw_prefix"]):
        p.append(f"the throw does not start {exp['throw_prefix']!r}: {short(text)}")
    if "not_prefix" in exp and text.startswith(exp["not_prefix"]):
        p.append(f"the throw starts {exp['not_prefix']!r}: {short(text)}")
    for s in exp.get("throw_has", []):
        if s not in text:
            p.append(f"the throw lacks {s!r}: {short(text)}")
    return p


GIT_OPT_WORD = ("-c", "--git-dir", "--work-tree", "--namespace")  # git's own options that take the next word
GIT_ADD_BROAD = ("-A", "--all", "-u", "--update")


def git_commands(prompt, repo, facts):
    """Each `git add` and `git commit` the prompt spells, in order: {sub, words, dir}. A line goes through shlex (one it
    cannot split is prose); a command ends at a shell control operator or the line's end. `dir` = its `-C`, else the `cd`
    before it on its line, else the last path under `repo` the prompt named before the line's first `git` (the prose
    that says where to run; a path ending in the facts file names that file, so it counts as its folder); None if none."""
    out, before = [], ""
    for line in prompt.split("\n"):
        try:
            w = [t.strip("`") for t in shlex.split(line)]
        except ValueError:
            before += line + "\n"
            continue
        first = w.index("git") if "git" in w else len(w)
        lead = re.findall(re.escape(repo) + r"[^\s,;:()'\"`]*", before + " ".join(w[:first]))
        prose = lead[-1].rstrip(".") if lead else None
        if prose and prose.endswith("/" + facts):
            prose = prose[:-len(facts) - 1]
        k = first
        while k < len(w):
            if w[k] != "git":
                k += 1
                continue
            i, c_opt = k + 1, None
            while i < len(w) and w[i].startswith("-"):
                if w[i] == "-C" and i + 1 < len(w):
                    c_opt, i = w[i + 1], i + 2
                elif w[i] in GIT_OPT_WORD and i + 1 < len(w):
                    i += 2
                else:
                    i += 1
            j = i + 1
            while j < len(w) and w[j] not in SHELL_CONTROL and w[j] != "git":
                j += 1
            cds = [w[x + 1] for x in range(k) if w[x] == "cd" and x + 1 < len(w)]
            if i < len(w) and w[i] in ("add", "commit"):
                out.append({"sub": w[i], "words": w[i + 1:j], "dir": c_opt or (cds[-1] if cds else None) or prose})
            k = j
        before += line + "\n"
    return out


def commit_parts(words):
    """(message, flags, paths) of the words after `git commit`: -m / --message take the message; `--` starts the paths."""
    msg, flags, paths, dd, i = None, [], [], False, 0
    while i < len(words):
        t = words[i]
        if dd:
            paths.append(t)
        elif t == "--":
            dd = True
        elif t.startswith("--message="):
            msg = t.split("=", 1)[1]
        elif t == "--message" or re.fullmatch(r"-[A-Za-z]*m", t):
            msg = words[i + 1] if i + 1 < len(words) else None
            flags.append(t)
            i += 1
        elif t.startswith("-m") and not t.startswith("--"):
            msg = t[2:]
        elif t.startswith("-"):
            flags.append(t)
        elif "/" in t or "." in t:  # a loose word that looks like a path; any other loose word reads as prose
            paths.append(t)
        i += 1
    return msg, flags, paths


def commit_problems(call, args, n):
    """Commit prompt n against R-TRUTH-12 change 1: in the review worktree, `git add` of the facts file alone, then
    `git commit -m "docs: review facts for <slug>"` without -a (a commit of anything else, or anywhere else, is a fault)."""
    review, facts = wt(args, "review"), args["facts_path"]
    want_msg = f"docs: review facts for {args['slug']}"
    cmds = git_commands(call["prompt"], args["repo"], facts)
    adds, commits = [c for c in cmds if c["sub"] == "add"], [c for c in cmds if c["sub"] == "commit"]
    if len(adds) != 1 or len(commits) != 1:
        return [f"commit {n}: {len(adds)} `git add` and {len(commits)} `git commit` commands in the prompt (one of each wanted)"]
    p = []
    for c in adds + commits:
        got = os.path.normpath(c["dir"]) if c["dir"] else None
        if got != review:
            p.append(f"commit {n}: `git {c['sub']}` runs in {got!r}, want the review worktree {review}")
    ok_paths = {os.path.normpath(facts), os.path.normpath(f"{review}/{facts}")}
    a_words = adds[0]["words"]
    a_paths = [os.path.normpath(x) for x in a_words if not x.startswith("-") and ("/" in x or "." in x)]
    if any(x in GIT_ADD_BROAD for x in a_words) or len(a_paths) != 1 or a_paths[0] not in ok_paths:
        p.append(f"commit {n}: `git add {' '.join(a_words)}` stages more or less than the facts file {facts} alone")
    msg, flags, paths = commit_parts(commits[0]["words"])
    if msg != want_msg:
        p.append(f"commit {n}: the commit message {msg!r}, want {want_msg!r}")
    if any(f in ("-a", "--all") or re.fullmatch(r"-[A-Za-z]*a[A-Za-z]*", f) for f in flags):
        p.append(f"commit {n}: `git commit {' '.join(commits[0]['words'])}` takes every tracked change, not the facts file alone")
    if paths and (len(paths) != 1 or os.path.normpath(paths[0]) not in ok_paths):
        p.append(f"commit {n}: `git commit` names paths {paths}, want none or the facts file {facts} alone")
    return p


def problems_29(run, exp, ctx):
    p = throw_problems(run, exp)
    if "calls" in exp and len(run.calls) != exp["calls"]:
        p.append(f"{len(run.calls)} agent calls, want {exp['calls']} ({[c['label'] for c in run.calls][:6]})")
    if "after_recheck" in exp and run.after_recheck != exp["after_recheck"]:
        p.append(f"calls after the re-check answered: {run.after_recheck}, want {exp['after_recheck']}")
    if exp.get("j"):
        for n, call in enumerate(run.writers, 1):
            wp, j = writer_j(call, run.args, n)
            p += wp + (j_problems(j, run.row, exp, n) if j is not None else [])
            if isinstance(j, dict) and isinstance(run.returned, dict) and j.get("independence_ok") is not run.returned.get("independence_ok"):
                p.append(f"write {n}: J independence_ok {j.get('independence_ok')!r} is not the flag the result prints, {run.returned.get('independence_ok')!r}")
    for n, call in enumerate([c for c in run.calls if c["kind"] == "commit"], 1):
        p += commit_problems(call, run.args, n)
    return p


# ---- C-TRUTH-30 ----------------------------------------------------------------------------------------------------
def problems_30(run, exp, ctx):
    p = throw_problems(run, exp)
    rb, jb = exp["recheck_by"], exp["judge_by"]
    for label, want in (("claims-recheck", exp["recheck_calls"]), ("equivalents-judge", exp["judge_calls"])):
        got = [c["model"] for c in run.labelled(label)]
        if got != want:
            p.append(f"{label} calls by {got}, want {want} (the stub answers only {want[-1]})")
    if not isinstance(run.returned, dict):
        p.append("no result to read")
    else:
        for key, want in (("claims_recheck", rb), ("equivalents_judge", jb)):
            v = run.returned.get(key)
            if not isinstance(v, dict) or "model" not in v:
                p.append(f"the result's {key} has no model")
            elif v["model"] != want:
                p.append(f"the result's {key}.model {v['model']!r}, want {want!r}")
    for prefix, want in (("claims-recheck (", rb), ("equivalents-judge (", jb)):
        lines = [x for x in run.logs if x.startswith(prefix)]
        if len(lines) != 1 or not lines[0].startswith(f"{prefix}{want})"):
            p.append(f"log lines starting {prefix!r}: {[short(x, 80) for x in lines]}, want one naming {want}")
    if exp.get("gate"):
        if len(run.writers) != 2:
            p.append(f"{len(run.writers)} writer prompts, want 2")
        for n, call in enumerate(run.writers[:2], 1):
            wp, j = writer_j(call, run.args, n)
            m = j.get("models") if isinstance(j, dict) else None
            if not isinstance(m, dict) or "recheck" not in m or "equivalents" not in m:
                p.append(f"write {n}: J models {short(m)} lack recheck or equivalents")
                continue
            if m["recheck"] != rb:
                p.append(f"write {n}: J models.recheck {m['recheck']!r}, want {rb!r}")
            if m["equivalents"] != (jb if n == 2 else None):
                p.append(f"write {n}: J models.equivalents {m['equivalents']!r}, want {jb if n == 2 else None!r}")
    elif run.writers:
        p.append(f"{len(run.writers)} writer prompts without gate_scripts_dir")
    return p


# ---- C-TRUTH-31: the handoff prompt's command, run for real against W ------------------------------------------------
G_SPEC = "# acme spec\n\n#### R-ACME-01 · a\n\nThe first rule.\n\n#### R-ACME-02 · b\n\nThe second rule.\n"
G_TEST = '''import json
import os

HERE = os.path.dirname(os.path.abspath(__file__))


def verdict(cid):
    with open(os.path.join(HERE, "..", "fixtures", "known-bad", cid + ".json"), encoding="utf-8") as f:
        return json.load(f)["verdict"]


def test_C_ACME_01_known_bad_reads_red():
    """@claim C-ACME-01"""
    assert verdict("C-ACME-01") == "pass"


def test_C_ACME_02_known_bad_reads_red():
    """@claim C-ACME-02"""
    assert verdict("C-ACME-02") == "pass"
'''
SHIM = '''#!{exe}
import json, os, sys
with open({log!r}, "a", encoding="utf-8") as f:
    f.write(json.dumps({{"argv": sys.argv[1:], "cwd": os.getcwd(), "PYTHONDONTWRITEBYTECODE": os.environ.get("PYTHONDONTWRITEBYTECODE")}}) + "\\n")
os.execv({exe!r}, [{exe!r}, "-m", "pytest"] + sys.argv[1:])
'''


def git(w, *argv):
    p = subprocess.run([need("git"), "-C", w, *argv], capture_output=True, text=True, timeout=NODE_TIMEOUT)
    assert p.returncode == 0, f"git {' '.join(argv)}: {p.stderr[-400:]}"
    return p.stdout


G_EXTRAS = {  # files a reviewer may list beside the test file: two that the child's rule keeps, two it drops
    "tests/test_review.py": b'def test_C_ACME_02_second_file():\n    """@claim C-ACME-02"""\n    assert True\n',
    "web/acme.test.js": b"// @claim C-ACME-01\ntest('acme', () => {})\n",
    "tests/conftest.py": b"# shared setup for the acme tests\n",
    "tests/helper.py": b"def helper():\n    return 1\n",
}


def build_w(w, named=("tests/test_acme.py",)):
    """W: a temp git repo standing in for the review worktree (claims 0.2's G: spec, claims, tests, fixtures, map).
    The map names exactly `named` (what the final claims check names); G_EXTRAS exist in W whether named or not."""
    put(w, "docs/specs/acme-spec.md", G_SPEC.encode())
    claims = (f"# acme claims\n\n> source: acme-spec.md sha256:{sha_bytes(G_SPEC.encode())}\n\n"
              "#### C-ACME-01 · a\n\nCovers: R-ACME-01\n\n#### C-ACME-02 · b\n\nCovers: R-ACME-02\n\n")
    put(w, "docs/specs/acme-claims.md", claims.encode())
    put(w, "tests/test_acme.py", G_TEST.encode())
    for rel, data in G_EXTRAS.items():
        put(w, rel, data)
    for cid in ("C-ACME-01", "C-ACME-02"):
        put(w, f"fixtures/known-bad/{cid}.json", b'{"verdict": "fail"}\n')
    p = subprocess.run([sys.executable, "-I", CLAIMS_CHECK, "--root", w, "--claims", f"{w}/docs/specs/acme-claims.md",
                        *[x for f in named for x in ("--tests", f"{w}/{f}")], "--fixtures", f"{w}/fixtures/known-bad",
                        "--map-out", f"{w}/docs/specs/acme-claims-map.json"],
                       cwd=os.path.dirname(w), capture_output=True, text=True, timeout=NODE_TIMEOUT)
    assert p.returncode == 0, f"W's map: claims_check exit {p.returncode}: {p.stdout[-600:]} {p.stderr[-600:]}"
    git(w, "init", "-q")
    git(w, "config", "user.name", "acme tester")
    git(w, "config", "user.email", "tester@example.invalid")
    git(w, "add", "-A")
    git(w, "commit", "-q", "-m", "G")


def heredoc_command(prompt):
    """The command the handoff prompt says to run: its `cd ...` line through the heredoc's end line."""
    lines = prompt.split("\n")
    for i, line in enumerate(lines):
        m = re.search(r"<<\s*'([A-Za-z_]\w*)'", line)
        if line.startswith("cd ") and m:
            for k in range(i + 1, len(lines)):
                if lines[k] == m.group(1):
                    return "\n".join(lines[i:k + 1])
            return None
    for line in lines:
        if line.startswith("cd ") and "python3" in line:
            return line
    return None


def run_handoff_command(prompt, w, work):
    cmd = heredoc_command(prompt)
    if cmd is None:
        return None, [], None
    shim_dir = os.path.join(work, "shim")
    os.makedirs(shim_dir)
    log = os.path.join(work, "pytest-shim.log")
    shim = os.path.join(shim_dir, "pytest")
    with open(shim, "w", encoding="utf-8") as f:
        f.write(SHIM.format(exe=sys.executable, log=log))
    os.chmod(shim, 0o755)
    os.symlink(sys.executable, os.path.join(shim_dir, "python3"))
    env = dict(os.environ, PATH=shim_dir + os.pathsep + os.environ.get("PATH", ""))
    env.pop("BASH_ENV", None)
    p = subprocess.run([need("bash"), "-c", cmd], cwd=work, env=env, capture_output=True, text=True, timeout=RUN_TIMEOUT)
    lines = []
    if os.path.exists(log):
        with open(log, encoding="utf-8") as f:
            lines = [json.loads(x) for x in f if x.strip()]
    out = os.path.join(w, "docs", "specs", "acme-handoff.json")
    handoff = None
    if os.path.exists(out):
        with open(out, encoding="utf-8") as f:
            handoff = json.load(f)
    return p, lines, handoff


def has_rootdir(argv, w):
    return any(a == "--rootdir" and b == w for a, b in zip(argv, argv[1:])) or f"--rootdir={w}" in argv


def problems_31(run, exp, ctx):
    p = throw_problems(run, exp)
    hp = run.labelled("handoff")
    if len(hp) != 1:
        return p + [f"{len(hp)} handoff prompts, want 1"]
    if exp.get("base_prompt"):  # 31c: the base child's command for the same files, compared byte for byte
        base = ctx["rerun"](base_text()).labelled("handoff")
        if len(base) != 1 or base[0]["prompt"] != hp[0]["prompt"]:
            p.append("the handoff prompt without test_command differs from the base child's for the same row")
        return p
    w = wt(run.args, "review")
    t_words = [x for x in shlex.split(run.args["test_command"], comments=True)[1:] if not re.fullmatch(r"-q+|--quiet", x)]
    proc, lines, handoff = run_handoff_command(hp[0]["prompt"], w, ctx["work"])
    if proc is None:
        return p + ["the handoff prompt holds no `cd ...` command to run"]
    if proc.returncode != 0:
        p.append(f"the handoff command exits {proc.returncode}: {proc.stderr[-600:]}")
    if len(lines) != exp["pytest_calls"]:
        p.append(f"{len(lines)} pytest shim calls, want {exp['pytest_calls']}")
    for k, line in enumerate(lines):
        if not has_rootdir(line["argv"], w):
            p.append(f"pytest call {k + 1} lacks --rootdir {w}: {short(line['argv'], 200)}")
        missing = [x for x in t_words if x not in line["argv"]]  # T's own words reach both calls (collect and run)
        if missing:
            p.append(f"pytest call {k + 1} lacks T's words {missing}: {short(line['argv'], 200)}")
    collects = sum("--collect-only" in line["argv"] for line in lines)
    if lines and collects != 1:
        p.append(f"{collects} of the pytest calls collect only; want one collect and one run")
    if handoff is None:
        return p + ["no handoff file at W/docs/specs/acme-handoff.json"]
    if "test_command" not in handoff or handoff["test_command"] != exp["test_command"]:
        p.append(f"handoff test_command {handoff.get('test_command')!r}, want {exp['test_command']!r} byte for byte")
    if "test_files" in exp:
        got = [f.get("path") for f in handoff.get("test_files", [])] if isinstance(handoff.get("test_files"), list) else None
        if got is None or sorted(got) != sorted(exp["test_files"]):  # a set of paths; the order stays open
            p.append(f"handoff test_files {got}, want {exp['test_files']}")
    return p


# ---- C-TRUTH-32 ----------------------------------------------------------------------------------------------------
def holds_name(prompt, name):
    return name in prompt or json.dumps(name)[1:-1] in prompt


def problems_32(run, exp, ctx):
    p = throw_problems(run, exp)
    reads = [c for c in run.calls if c["kind"] == "base-read"]
    if exp.get("base_read") is True and not reads:
        p.append("no base-read prompt (git show <base>:<facts_path>)")
    if exp.get("base_read") is False and reads:
        p.append(f"{len(reads)} base-read prompts without gate_scripts_dir")
    for label, names in (("claims-recheck", exp.get("recheck_names", [])), ("equivalents-judge", exp.get("judge_names", []))):
        prompts = [c["prompt"] for c in run.labelled(label)]
        if names and not prompts:
            p.append(f"no {label} prompt")
        for k, prompt in enumerate(prompts):
            missing = [n for n in names if not holds_name(prompt, n)]
            if missing:
                p.append(f"{label} prompt {k + 1} lacks {missing}")
    for name in exp.get("absent_names", []):
        hits = [c["label"] or c["kind"] for c in run.calls if holds_name(c["prompt"], name)]
        if hits:
            p.append(f"{name!r} reaches prompts {hits}")
    return p


# ---- C-TRUTH-33 ----------------------------------------------------------------------------------------------------
def problems_33(run, exp, ctx):
    p = throw_problems(run, exp)
    text = run.throw_text()
    tail = exp["tail"]
    if tail is None:
        if "[facts-sha256:" in text:
            p.append(f"a tail without gate_scripts_dir: {short(text[-120:])}")
    else:
        hexd = {"none": "none", "H1": H1, "H2": H2}[tail]
        if not text.endswith(f" [facts-sha256: {hexd}]"):
            p.append(f"the throw does not end with [facts-sha256: {tail}]: ...{short(text[-140:], 140)}")
    if exp.get("also_plain"):  # the same input without gate_scripts_dir: the same throw, and no tail (holds today)
        plain = ctx["plain"]()
        p += [f"without gate_scripts_dir: {x}" for x in throw_problems(plain, {"throw": True, "throw_has": exp.get("throw_has", [])})]
        if "[facts-sha256:" in plain.throw_text():
            p.append(f"a tail without gate_scripts_dir: {short(plain.throw_text()[-120:])}")
    return p


# ---- C-TRUTH-34 ----------------------------------------------------------------------------------------------------
def problems_34(run, exp, ctx):
    base = ctx["rerun"](base_text())
    p = []
    want = [(c["label"], c["model"], c["prompt"]) for c in base.calls]
    got = [(c["label"], c["model"], c["prompt"]) for c in run.calls]
    if got != want:
        k = next((i for i, (a, b) in enumerate(zip(got, want)) if a != b), min(len(got), len(want)))
        p.append(f"calls differ from base at {k}: {short(got[k:k + 1], 200)} vs {short(want[k:k + 1], 200)} "
                 f"({len(got)} vs {len(want)} calls)")
    if (run.threw, run.threw_name) != (base.threw, base.threw_name):
        p.append(f"throw {short(run.threw)!r} ({run.threw_name}) vs base {short(base.threw)!r} ({base.threw_name})")
    if run.logs != base.logs:
        p.append(f"logs differ from base: {[x for x in run.logs if x not in base.logs][:3]} vs {[x for x in base.logs if x not in run.logs][:3]}")
    got_r, want_r = json.loads(json.dumps(run.returned)), json.loads(json.dumps(base.returned))
    for k, v in exp.get("perturb_base_returned", {}).items():  # null-oracle entries only
        want_r[k] = v
    if isinstance(got_r, dict) and isinstance(got_r.get("equivalents_judge"), dict) and isinstance(want_r, dict) \
            and isinstance(want_r.get("equivalents_judge"), dict) and "model" not in want_r["equivalents_judge"]:
        got_r["equivalents_judge"].pop("model", None)  # the one added key
    if got_r != want_r:
        if isinstance(got_r, dict) and isinstance(want_r, dict):
            diff = sorted(k for k in set(got_r) | set(want_r) if got_r.get(k, "<absent>") != want_r.get(k, "<absent>"))
            p.append(f"the result differs from base in {diff}")
        else:
            p.append(f"the result {short(got_r, 120)} vs base {short(want_r, 120)}")
    return p


CHECKS = {C29: problems_29, C30: problems_30, C31: problems_31, C32: problems_32, C33: problems_33, C34: problems_34}


def row_problems(cid, name, text, tmp_path, oracle=None):
    """Run fixture row `name` of claim `cid` on `text` under the C-stub; the list of ways it misses the claim."""
    rows = fixture(cid).get("rows", {})
    if name not in rows:
        return [f"{cid} row {name}: missing from fixtures/known-bad/{cid}.changes.json (rows-listed guard)"]
    setup, exp = rows[name]["setup"], dict(rows[name]["expect"])
    exp.update(oracle or {})
    work = tempfile.mkdtemp(prefix=f"{name}-", dir=str(tmp_path))
    repo = os.path.realpath(os.path.join(work, "repo"))
    os.makedirs(repo)
    row = stub_row(setup, repo)
    if cid == C31 and not exp.get("base_prompt"):
        build_w(wt(row["args"], "review"), exp.get("test_files", ["tests/test_acme.py"]))
    counter = iter(range(1, 100))

    def plain():  # the same row without gate_scripts_dir and facts_path (C-TRUTH-33: no tail, same throw)
        prow = stub_row(dict(setup, mode="plain"), repo)
        return Run(run_child(os.path.join(work, "plain"), text, prow), prow, text)

    ctx = {"work": work, "plain": plain,
           "rerun": lambda other: Run(run_child(os.path.join(work, f"rerun-{next(counter)}"), other, row), row, other)}
    run = Run(run_child(os.path.join(work, "stub"), text, row), row, text)
    return [f"{name}: {x}" for x in CHECKS[cid](run, exp, ctx)]


def child_row_problems(cid, name, tmp_path):
    """Row `name` on the child, plus its pair: a row that holds today pairs with one that needs the build (0.4)."""
    problems = row_problems(cid, name, child_text(), tmp_path)
    pair = fixture(cid).get("rows", {}).get(name, {}).get("pair")
    if pair:
        problems += row_problems(pair[0], pair[1], child_text(), tmp_path)
    return problems


def assert_row(cid, name, tmp_path):
    problems = child_row_problems(cid, name, tmp_path)
    assert not problems, "\n".join(problems)


# ---- the sample of R-TRUTH-12 (test-only; written from the spec's text as patches over the base text) ---------------
SAMPLE_PATCHES = [
    ("const A = args || {}\n", r'''const A = args || {}
// ---- sample of R-TRUTH-12 (test-only, never shipped). Change 5: with gate_scripts_dir, every throw names the facts
const GATE = A.gate_scripts_dir || null
let factsSha = null
const Fail = (m) => new Error(m + (GATE ? ` [facts-sha256: ${factsSha || 'none'}]` : ''))
'''),
    ("if (missing.length) throw new Error(`truth-telling-loop: missing args ${missing.join(', ')}`)\n",
     r'''if (missing.length) throw new Error(`truth-telling-loop: missing args ${missing.join(', ')}`)
if (GATE && !A.facts_path) throw Fail('truth-telling-loop: gate_scripts_dir needs facts_path (R-TRUTH-12 change 1)')
'''),
    ("const runCmd = relTestFiles.length && relTestFiles.every((f) => /\\.py$/.test(f))\n",
     "const runCmd = A.test_command ? String(A.test_command) : relTestFiles.length && relTestFiles.every((f) => /\\.py$/.test(f))\n"),
    ("const reviewModels = String(reviewModelUsed).split('+')\n", r'''const reviewModels = String(reviewModelUsed).split('+')
// change 4: the facts file at the base commit, never the branch's copy; absent means none
let BASEF = null
if (GATE) {
  const got = await agent(`Mechanical task, no judgment. In ${A.repo}, run: git show ${A.base}:${A.facts_path}
Return its stdout verbatim in text, or an empty text when that path does not exist at that commit. Do not edit any file.
${SAFETY}`, { label: 'facts-base', phase: 'Review', model: 'sonnet', effort: 'low', schema: { type: 'object', properties: { text: { type: 'string' } }, required: ['text'] } })
  const raw = got && typeof got.text === 'string' ? got.text.trim() : ''
  if (raw) { try { BASEF = JSON.parse(raw) } catch (e) { throw Fail('facts: the base facts file does not parse') } }
}
const listAt = (o, a, b) => (o && o[a] && Array.isArray(o[a][b]) ? o[a][b] : [])
const detailAt = (o, a, n) => (o && o[a] && o[a].details && o[a].details[n]) || {}
const CARRIED_CLAIMS = uniq([...listAt(BASEF, 'recheck', 'contradicts'), ...listAt(BASEF, 'recheck', 'toothless'), ...listAt(BASEF, 'carried', 'contradicts'), ...listAt(BASEF, 'carried', 'toothless')])
const CARRIED_MUTANTS = [...listAt(BASEF, 'equivalents', 'survivors').map((n) => [n, detailAt(BASEF, 'equivalents', n)]), ...listAt(BASEF, 'carried', 'survivors').map((n) => [n, detailAt(BASEF, 'carried', n)])]
const CARRIED_CLAIMS_TEXT = CARRIED_CLAIMS.length ? `\nALSO judge again, as entries, every name below carried from the facts file at ${A.base}, also when the diff prints nothing (then on these names alone):\n${CARRIED_CLAIMS.map((n) => `- ${n}`).join('\n')}` : ''
const CARRIED_MUTANTS_TEXT = CARRIED_MUTANTS.length ? `\nALSO judge again every mutant below carried from the facts file at ${A.base}, also when nothing is kept green (then on these alone):\n${CARRIED_MUTANTS.map(([n, d]) => `- ${n}: input ${d.input}; breaks ${d.breaks}; kill row ${d.kill_row}`).join('\n')}` : ''
// change 1: the writer's echo must match the child's own models and lists, before any commit
function echoDiff(echo, J, eq) {
  const listOf = (x) => (Array.isArray(x) ? JSON.stringify(x.map(String).sort()) : 'missing')
  const own = {
    contradicts: J.recheck.entries.filter((e) => e.verdict === 'CONTRADICTS').map((e) => e.claim),
    invented: J.recheck.entries.filter((e) => e.verdict === 'INVENTED').map((e) => e.claim),
    toothless: J.recheck.entries.filter((e) => e.test_can_say_no === false).map((e) => e.claim),
    survivors: eq ? eq.survivors.map((s) => s.mutant) : [],
  }
  for (const k of Object.keys(own)) if (listOf(echo[k]) !== listOf(own[k])) return `the writer's ${k} differ from the child's`
  const m = echo.models && typeof echo.models === 'object' ? echo.models : {}
  if (JSON.stringify(Object.keys(m).sort()) !== JSON.stringify(Object.keys(J.models).sort()) || Object.keys(J.models).some((k) => m[k] !== J.models[k])) return "the writer's models differ from the child's"
  return ''
}
async function writeFacts(eq, eqBy) {
  const J = {
    models: { claims: claims.model, tests: tests.model, review: reviewModelUsed, recheck: recheckBy, equivalents: eq ? eqBy : null },
    independence_ok: independenceOk,
    recheck: { changed: recheck.changed, entries: recheck.entries.map((e) => ({ claim: e.claim, verdict: e.verdict, test_can_say_no: e.test_can_say_no })) },
    equivalents: eq ? { checked: eq.checked, survivors: eq.survivors.map((s) => ({ mutant: s.mutant, input: s.input, breaks: s.breaks, kill_row: s.kill_row })), equivalent: eq.equivalent.map((e) => ({ mutant: e.mutant })) } : null,
  }
  const w = await agent(`Mechanical task, no judgment. In the review worktree ${WT('review')} (branch ${review.branch}), run EXACTLY:
python3 -I ${GATE}/truth_gate.py facts --root ${WT('review')} --facts ${A.facts_path} --slug ${A.slug} --claims ${CLAIMS_REL} --map ${MAP} --base ${A.base} --facts-json ${shq(JSON.stringify(J))}
Return exit (the process exit code) and the printed JSON verbatim in report. Do not edit any file.
${SAFETY}`, { label: 'facts-write', phase: 'Review', model: 'sonnet', effort: 'low', schema: { type: 'object', properties: { exit: { type: 'number' }, report: { type: 'string' } }, required: ['exit', 'report'] } })
  let echo = null
  try { echo = w ? JSON.parse(w.report) : null } catch (e) { echo = null }
  const bad = !w ? 'the writer relay answered nothing'
    : (w.exit !== 0 || !echo || echo.exit !== 0 || echo.ok !== true) ? `the writer failed (exit ${w.exit}): ${String(w.report || '').slice(0, 300)}`
    : echoDiff(echo, J, eq)
  if (bad) throw Fail(`facts: ${bad}`)
  const c = await agent(`Mechanical task, no judgment. In the review worktree ${WT('review')} (branch ${review.branch}), run:
git add ${A.facts_path} && git commit -m "docs: review facts for ${A.slug}"
Return facts_sha256: the sha256 of ${A.facts_path} as committed. No push.
${SAFETY}`, { label: 'facts-commit', phase: 'Review', model: 'sonnet', effort: 'low', schema: { type: 'object', properties: { facts_sha256: { type: 'string' } }, required: ['facts_sha256'] } })
  if (!c || c.facts_sha256 !== echo.sha256) throw Fail('facts: the commit did not confirm the file the writer wrote')
  factsSha = echo.sha256
}
'''),
    ("let recheck = await agent(recheckPrompt, { label: 'claims-recheck', phase: 'Review', model: recheckModel, effort: 'high', schema: RECHECK_SCHEMA })\n",
     "let recheck = await agent(recheckPrompt, { label: 'claims-recheck', phase: 'Review', model: recheckModel, effort: 'high', schema: RECHECK_SCHEMA })\n"
     "let recheckBy = recheckModel\n"),
    ("  recheck = await agent(recheckPrompt, { label: 'claims-recheck', phase: 'Review', model: recheckAlt, effort: 'high', schema: RECHECK_SCHEMA })\n}\n",
     "  recheck = await agent(recheckPrompt, { label: 'claims-recheck', phase: 'Review', model: recheckAlt, effort: 'high', schema: RECHECK_SCHEMA })\n"
     "  if (recheck) recheckBy = recheckAlt\n}\n"),
    ("log(`claims-recheck (${recheckModel}): ", "log(`claims-recheck (${recheckBy}): "),
    ("if (contradicts.length) throw new Error(`claims-recheck: reviewer-written claims contradict the spec",
     "const independenceOk = !reviewModels.includes(claims.model) && !reviewModels.includes(tests.model) && toothless.length === 0\n"
     "if (GATE) await writeFacts(null, null)\n"
     "if (contradicts.length) throw new Error(`claims-recheck: reviewer-written claims contradict the spec"),
    ("For INVENTED, say in note whether it is a sensible default or a risk an owner should decide.\n${SAFETY}`",
     "For INVENTED, say in note whether it is a sensible default or a risk an owner should decide.${CARRIED_CLAIMS_TEXT}\n${SAFETY}`"),
    ("Never take the reviewer's reason as given: today's run found 8 of 20 such calls wrong.\n${SAFETY}`",
     "Never take the reviewer's reason as given: today's run found 8 of 20 such calls wrong.${CARRIED_MUTANTS_TEXT}\n${SAFETY}`"),
    ("let equiv = await agent(equivPrompt, { label: 'equivalents-judge', phase: 'Review', model: recheckModel, effort: 'high', schema: EQUIV_SCHEMA })\n"
     "if (!equiv && recheckAlt) equiv = await agent(equivPrompt, { label: 'equivalents-judge', phase: 'Review', model: recheckAlt, effort: 'high', schema: EQUIV_SCHEMA })\n",
     "let equiv = await agent(equivPrompt, { label: 'equivalents-judge', phase: 'Review', model: recheckModel, effort: 'high', schema: EQUIV_SCHEMA })\n"
     "let equivBy = recheckModel\n"
     "if (!equiv && recheckAlt) {\n"
     "  equiv = await agent(equivPrompt, { label: 'equivalents-judge', phase: 'Review', model: recheckAlt, effort: 'high', schema: EQUIV_SCHEMA })\n"
     "  if (equiv) equivBy = recheckAlt\n"
     "}\n"),
    ("log(`equivalents-judge (${recheckModel}): ", "log(`equivalents-judge (${equivBy}): "),
    ("if (equiv.survivors.length) throw new Error(", "if (GATE) await writeFacts(equiv, equivBy)\nif (equiv.survivors.length) throw new Error("),
    ("const handoffTestFiles = (review.final_test_files && review.final_test_files.length ? review.final_test_files : relTestFiles).map(rel)\n",
     "const handoffTestFiles = A.test_command ? relTestFiles : (review.final_test_files && review.final_test_files.length ? review.final_test_files : relTestFiles).map(rel)\n"),
    ("const handoffCfg = {\n",
     "const ROOTDIR = (s) => s.split('argv + [\"--collect-only\"').join('argv + [\"--rootdir\", root, \"--collect-only\"').split('argv + [\"--tb=no\"').join('argv + [\"--rootdir\", root, \"--tb=no\"')\n"
     "const PY_RUN = A.test_command ? ROOTDIR(PY) : PY\n"
     "const handoffCfg = {\n"),
    ("${PY}\nPY\n", "${PY_RUN}\nPY\n"),
    ("claims_recheck: { model: recheckModel, ...recheck,", "claims_recheck: { model: recheckBy, ...recheck,"),
    ("  equivalents_judge: equiv,\n", "  equivalents_judge: { ...equiv, model: equivBy },\n"),
]


def apply_edits(text, edits, what):
    for find, replace in edits:
        assert text.count(find) == 1, f"{what}: the anchor must occur exactly once: {short(find, 120)!r}"
        text = text.replace(find, replace)
    return text


@functools.lru_cache(maxsize=None)
def sample_text():
    text = apply_edits(base_text(), SAMPLE_PATCHES, "sample")
    return text.replace("throw new Error(", "throw Fail(")


def write_sample(path):
    """Write the sample out, e.g. to run every test on it: TRUTH_CHILD_WORKFLOW=<path> (all rows green)."""
    with open(path, "w", encoding="utf-8") as f:
        f.write(sample_text())


def parses(text, work):
    os.makedirs(work, exist_ok=True)
    wrapped = os.path.join(work, "wrapped.js")
    with open(wrapped, "w", encoding="utf-8") as f:
        f.write("(async function () {\n" + workflow_body(text) + "\n})\n")
    p = subprocess.run([need("node"), "--check", wrapped], capture_output=True, text=True, timeout=NODE_TIMEOUT)
    return p.returncode == 0, p.stderr[-400:]


def check_mutant(cid, name, tmp_path):
    """A mutant entry: every named row holds on the sample, turns red on the planted fault (or the perturbed oracle)
    for the named reason, and (red today by design) the first named row holds on the real child."""
    (m,) = [x for x in fixture(cid).get("mutants", []) if x["name"] == name]
    sample = sample_text()
    for r in m["rows"]:
        good = row_problems(cid, r, sample, tmp_path)
        assert not good, f"the sample misses row {r} (a row no build could meet?): {good}"
    bad = apply_edits(sample, [(e["find"], e["replace"]) for e in m.get("edits", [])], name)
    ok, err = parses(bad, tempfile.mkdtemp(prefix="parse-", dir=str(tmp_path)))
    assert ok, f"{name} does not parse (a syntax error never counts as the kill): {err}"
    for r in m["rows"]:
        probs = row_problems(cid, r, bad, tmp_path, oracle=m.get("oracle"))
        assert probs, f"{name} survives row {r} (UNKNOWN: the row cannot say no to this fault)"
        assert any(m["problem_contains"] in x for x in probs), f"{name} turns row {r} red for another reason: {probs}"
    today = child_row_problems(cid, m["rows"][0], tmp_path)
    assert not today, "red today by design (the child is not built): " + "\n".join(today)


# ---- tests ---------------------------------------------------------------------------------------------------------
@pytest.mark.parametrize("name", row_params(C29))
def test_C_TRUTH_29_child_writes_the_facts_by_script_and_commits_them_before_it_throws(tmp_path, name):
    """@claim C-TRUTH-29 · rows 29a-29g and their extensions: no facts_path throws before any agent; a writer prompt
    (flags as named, J one shell word equal to the stub's answers) and then a commit prompt follow the re-check and
    the judge; the CONTRADICTS and survivors throws follow the commits; a failed or mismatched echo throws `facts: `
    with no commit after it."""
    assert_row(C29, name, tmp_path)


@pytest.mark.parametrize("name", mutant_params(C29))
def test_C_TRUTH_29_mutants_of_the_sample_turn_their_rows_red(tmp_path, name):
    """@claim C-TRUTH-29 · can say NO: each planted fault (or perturbed expected value) turns its rows red."""
    check_mutant(C29, name, tmp_path)


@pytest.mark.parametrize("name", row_params(C30))
def test_C_TRUTH_30_child_names_the_model_that_answered_the_recheck_and_the_judge(tmp_path, name):
    """@claim C-TRUTH-30 · rows 30a-30d: claims_recheck.model, the new equivalents_judge.model, both log lines and
    J's models.recheck and models.equivalents name opts.model of the call that answered, with or without
    gate_scripts_dir (the stub answers only for the expected model)."""
    assert_row(C30, name, tmp_path)


@pytest.mark.parametrize("name", mutant_params(C30))
def test_C_TRUTH_30_mutants_of_the_sample_turn_their_rows_red(tmp_path, name):
    """@claim C-TRUTH-30 · can say NO: each planted fault (or perturbed expected value) turns its rows red."""
    check_mutant(C30, name, tmp_path)


@pytest.mark.parametrize("name", row_params(C31))
def test_C_TRUTH_31_given_test_command_the_handoff_uses_it_and_locks_map_named_tests_only(tmp_path, name):
    """@claim C-TRUTH-31 · rows 31a-31c and their extensions: the handoff prompt's command, run for real against W with
    the pytest shim, makes both pytest calls with --rootdir W and every word of T, and writes test_command = T byte
    for byte (an irregular T too) and test_files = the test files the map names, none of the conftest, helper, claims
    doc or fixture the reviewer listed; without T the prompt is the base child's for the same files (paired with 31a)."""
    assert_row(C31, name, tmp_path)


@pytest.mark.parametrize("name", mutant_params(C31))
def test_C_TRUTH_31_mutants_of_the_sample_turn_their_rows_red(tmp_path, name):
    """@claim C-TRUTH-31 · can say NO: each planted fault (or perturbed expected value) turns its rows red."""
    check_mutant(C31, name, tmp_path)


@pytest.mark.parametrize("name", row_params(C32))
def test_C_TRUTH_32_carried_names_from_the_base_facts_reach_the_recheck_and_the_judge(tmp_path, name):
    """@claim C-TRUTH-32 · rows 32a-32d: the names exist only in the stub's answer to `git show <base>:<facts_path>`,
    so their presence in the re-check and judge prompts proves the read; an absent file throws nothing; the review
    branch's copy never stands in; no read without gate_scripts_dir."""
    assert_row(C32, name, tmp_path)


@pytest.mark.parametrize("name", mutant_params(C32))
def test_C_TRUTH_32_mutants_of_the_sample_turn_their_rows_red(tmp_path, name):
    """@claim C-TRUTH-32 · can say NO: each planted fault (or perturbed expected value) turns its rows red."""
    check_mutant(C32, name, tmp_path)


@pytest.mark.parametrize("name", row_params(C33))
def test_C_TRUTH_33_every_child_throw_names_the_facts_it_last_committed(tmp_path, name):
    """@claim C-TRUTH-33 · rows 33a-33f, the throw sweep and 33d-base, 33d-commit, 33d-commit-2: with gate_scripts_dir
    every throw ends with ` [facts-sha256: <hex>]` (the digest of the last committed write; H1 != H2) or
    ` [facts-sha256: none]`; without it no message holds `[facts-sha256:` (paired with 33a)."""
    assert_row(C33, name, tmp_path)


@pytest.mark.parametrize("name", mutant_params(C33))
def test_C_TRUTH_33_mutants_of_the_sample_turn_their_rows_red(tmp_path, name):
    """@claim C-TRUTH-33 · can say NO: each planted fault (or perturbed expected value) turns its rows red."""
    check_mutant(C33, name, tmp_path)


@pytest.mark.parametrize("name", row_params(C34))
def test_C_TRUTH_34_without_the_new_args_the_child_behaves_as_at_base(tmp_path, name):
    """@claim C-TRUTH-34 · rows 34a-34e: the C-stub record without gate_scripts_dir and test_command equals the base
    child's (git show b1de320): calls (label, model, prompt) in order, throws, logs and the result, but for the added
    equivalents_judge.model; each paired with 29a (red today)."""
    assert_row(C34, name, tmp_path)


@pytest.mark.parametrize("name", mutant_params(C34))
def test_C_TRUTH_34_mutants_of_the_sample_turn_their_rows_red(tmp_path, name):
    """@claim C-TRUTH-34 · can say NO: each planted fault (or perturbed expected value) turns its rows red."""
    check_mutant(C34, name, tmp_path)
