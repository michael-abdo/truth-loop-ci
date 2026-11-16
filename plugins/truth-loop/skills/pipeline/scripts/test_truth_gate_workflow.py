"""Workflow lane of the truth-phases claims: pipeline.workflow.js run under the W-stub.

Claims (docs/specs/truth-phases-claims.md): C-TRUTH-21 (with no `truth` arg the run is the base run), C-TRUTH-22 (a bad
`truth` arg throws before any agent), C-TRUTH-23 (step 1: four resume probes first; four hits end the run with no
child), C-TRUTH-25 (one child call with the spec's arguments, resumed at tests only on a proven author), C-TRUTH-27
(step 6: adopt, then four checker rows in order; the first failure ends the run) and C-TRUTH-28 (a child throw is
caught, its facts hash read, the probe fails closed once). They state R-TRUTH-11 and R-TRUTH-13 of
docs/specs/truth-phases-spec.md (revision 5) and E-TRUTH-01, -06 and -08 of the signed design. Every test names its
claim in its name and carries an `@claim` tag (R-TRUTH-05 step 5).

The W-stub (claims 0.3). HARNESS_TRUTH_JS is the round-5 stub runtime of the gate-phase workflow tests (HARNESS_R5_JS,
imported, never copied) with the truth-phase stubs patched in at anchors that must each occur exactly once, so a drift
in that harness stops the patch loudly. It runs a temp copy of the workflow in a fresh vm context whose only globals
are args, agent, parallel, pipeline, phase, log, budget and workflow; the only way out of the script is an agent
prompt or the workflow() call, and those two are the fakes (the system boundary). agent() records {label, model,
effort, prompt, schema}; a prompt holding a TG line (a line with a token ending in `truth_gate.py` followed by a
subcommand token) is answered from the row's table, keys drive:<phase>:resume-only, drive:<phase>:checker, plan and
adopt, with the claims' defaults (resume-only: a miss; checker: pass; plan: branch `feature`, a 40-hex head, child
slug `acme-1`, claims_model null; adopt: adopted true; each plus process_exit = exit). A drive answer is the stub
driver's object (slug, stage = the phase and mode from the command), or drive's own refusal (phase "drive", exit 2)
for an outcome `refuse:<error>`. GP lines (the Spec-box phases) are answered as the round-5 harness answers them.
workflow(name, args) records the call (with the count of agent calls made before it) and returns the row's child
result (default {}) or throws the row's message.

Rows and expected values live in fixtures/known-bad/<claim id>.workflow.json (claims section 5), one file per claim:
`rows` (the claims' rows, each a B_f setup with its required result; `variants` run one row on several inputs, `pair`
joins a half that holds today with one that needs the build, claims 0.4) and `mutants` (R18 faults). Expected values
come from the claims doc, the spec and the row's own bytes (R17): the base text read by `git show` at the claims'
base commit (C-TRUTH-21, digest prefix from the claims header), the row's args and the plan answer it gave the stub;
never from a run of the workflow under test.

Each row test asserts, in this order, and lists every failure: (1) the row on the real workflow (the claim; red today,
since the base workflow ignores `truth`: that is the null-target of this lane, the target with its effect removed);
(2) the row on WF_SAMPLE_TRUTH, a sample written here from R-TRUTH-11 and R-TRUTH-13 on top of the gate-phase lane's
WF_SAMPLE_R9 (imported): green, so no expectation is one a workflow cannot meet; (3) the null-oracle: the row's
expectation with one value made wrong fails on the sample's own record; (4) every mutant the fixture names for the row,
planted in a copy of the sample, must still parse and must fail the row with a problem holding its `problem_contains`
(R6, R18). A row no mutant names is itself a failure. Node or git absent is red, never a skip; a timeout is red,
never retried (claims 0.4).

Every run that carries `truth` also answers claims 0.1, "Truth call": each truth call goes to one relay agent (its
prompt opens with the Spec-box relay text, plan and adopt ask for the whole stdout object, no command line reaches a
second agent), and each TG line holds the flags its subcommand takes, once, with the row's values, and no other flag or
word (`--input`, `--model`, `--force` and `--timeout` never; `--id-pattern` only for a `truth` that gives `id_pattern`,
with its value). A TG line is split as a POSIX shell splits it (quote pairs and bare runs that touch join into one
word), so a value holding both quote marks, `$`, a backtick or a backslash must reach the line as the one word it is
(row 23i checks the test and handoff lines). A run without `truth` shows the base run's phase() titles as well.

Override for the mutation sweep of a built workflow (claims 0.4): GATE_PHASE_WORKFLOW=<path to a copy>.
Run: python3 -m pytest -q plugins/truth-loop/skills/pipeline/scripts/test_truth_gate_workflow.py
"""
import copy
import functools
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys

import pytest

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)

from test_gate_phase import TIMEOUT, WORKFLOW, fixture, read_text  # noqa: E402  explicit names only, never a test
from test_gate_phase_workflow import short, workflow_body  # noqa: E402  explicit names only, never a test function
from test_gate_phase_r4_workflow import DEFAULT_REPORT, PROBE_HASH, PROBE_STAMP  # noqa: E402  explicit names only
from test_gate_phase_r5_workflow import HARNESS_R5_JS, WF_SAMPLE_R9, report_path_of  # noqa: E402  explicit names only

FIX_21, FIX_22, FIX_23 = "C-TRUTH-21.workflow", "C-TRUTH-22.workflow", "C-TRUTH-23.workflow"
FIX_25, FIX_27, FIX_28 = "C-TRUTH-25.workflow", "C-TRUTH-27.workflow", "C-TRUTH-28.workflow"

# ---- oracle constants, from the claims doc and the spec (R17) ----------------------------------------------------
BASE_COMMIT = "b1de320"  # claims header: "Today = base b1de320"; C-TRUTH-21 reads the base text by `git show`
BASE_DIGEST_PREFIX = "f2914834"  # claims header: pipeline.workflow.js (f2914834...) at that base
CHILD_NAME = "truth-telling-loop"  # C-TRUTH-25: workflow('truth-telling-loop', A)
PHASES = ("claim", "test", "review", "handoff")
NOT_DELIBERATE = ("ParseError", "Unsettled", "TypeError", "ReferenceError", "SyntaxError", "RangeError")  # claims 0.3
HINT_SENTENCE = "every claim needs a test that fails on today's code"  # C-TRUTH-25, R-TRUTH-11 Pass/fail
HINT_TAG = "@claim <id>"
CUT = 2000  # C-TRUTH-28: child_error = E's first 2000 characters
HEAD40 = "0123456789abcdef0123456789abcdef01234567"  # the W-stub's default plan head (claims 0.3: <40 hex>)
PLAN_DEFAULT = {"ok": True, "exit": 0, "phase": "plan", "branch": "feature", "head": HEAD40, "child_slug": "acme-1",
                "claims_model": None}  # the stub's plan default (TG_STATE_JS); the child and adopt checks read it
OPTIONAL_FROM_TRUTH = ("id_pattern", "context_paths", "constraints", "author_models")
PATH_DEFAULTS = (("map_path", "docs/specs/{slug}-claims-map.json"), ("handoff_path", "docs/specs/{slug}-handoff.json"),
                 ("facts_path", "docs/specs/{slug}-review-facts.json"), ("fixtures_dir", "fixtures/known-bad"))
# the flags each TG line must carry (R-TRUTH-10 drive, R-TRUTH-11 steps 3 and 5; claims Terms, "Flags a checker takes").
# drive takes --facts and --map for every phase as its own; the rest are the phase's checker flags
PLAN_FLAGS = ("--root", "--slug", "--spec", "--claims")
ADOPT_FLAGS = ("--root",)
DRIVE_FLAGS = ("--root", "--slug", "--facts", "--map")
CHECKER_FLAGS = {"claim": ("--spec", "--claims"),
                 "test": ("--spec", "--claims", "--fixtures", "--test-command"),
                 "review": ("--spec", "--claims", "--fixtures"),
                 "handoff": ("--spec", "--claims", "--fixtures", "--handoff", "--test-command")}
FIXTURES_DEFAULT = "fixtures/known-bad"  # R-TRUTH-01: the one flag with a default, so a line may leave it out
# the flags a line MAY carry beside the ones above: nothing else (R-TRUTH-01: an unknown flag, or one the subcommand does not
# take, exits 2 `usage:`, which would end every real run). --force, --input and --model stay out on purpose (R-TRUTH-10 "list
# never in an agent's hands", R-TRUTH-11 step 6 "no --force", claims 0.1 "no subcommand takes --model"). adopt takes the
# step-5 flags; --id-pattern rides the claim and test checkers (claims 0.1) and --timeout is drive's own (R-TRUTH-02)
ADOPT_ALLOWED = ("--root", "--branch", "--scripts-dir", "--protect", "--facts", "--facts-sha", "--allow-missing")
DRIVE_OPTIONAL = ("--resume-only",)  # the workflow gives no --timeout (the driver's 1200 / 600 defaults stand, R-TRUTH-02)
CHECKER_OPTIONAL = {"claim": ("--id-pattern",), "test": ("--id-pattern",), "review": (), "handoff": ()}
REPEATABLE = ("--scripts-dir", "--protect")  # the two adopt flags that name a list (R-TRUTH-11 step 5)

# the rows' base args (invented names, claims header); `$REPO` becomes the run's repo path. scripts_dir is relative,
# so the pipeline scripts folder resolves against repo (R-TRUTH-11 step 4: gate_scripts_dir = "this folder")
BASE_ARGS = {"repo": "$REPO", "slug": "acme", "spec": "docs/specs/acme-spec.md",
             "design": ["docs/design/acme-design.md", "docs/design/acme-ui.md"], "author_model": "model-c",
             "scripts_dir": "skills/pipeline/scripts"}
BASE_TRUTH = {"target": "the acme feature", "claims_path": "docs/specs/acme-claims.md",
              "test_command": "python3 -m pytest -q tests/test_acme.py",
              "scripts_dir": "$REPO/skills/truth-telling/scripts", "review_model": "model-r"}

ROW_FIELDS = {"name", "row", "why", "no_truth", "truth", "truth_patch", "truth_drop", "args_patch", "args_drop",
              "outcomes", "answers", "verdict", "tg", "child", "expect", "variants", "pair", "label"}
EXPECT_KEYS = {"throws", "same_as_base", "probes", "no_tg", "result", "entries", "entry_phases", "none",
               "after_probes", "child", "adopt", "drives", "last_tg", "child_error_cut", "child_error_string", "shell_split"}
MUTANT_FIELDS = {"name", "why", "rows", "plant", "problem_contains"}

# ---- the W-stub: HARNESS_R5_JS plus the truth-phase stubs (claims 0.3) -------------------------------------------
TG_STATE_ANCHOR = "let toInner = (v) => v\n"
TG_STATE_JS = r'''// ---- truth phases (truth-phases claims 0.3, the W-stub) ------------------------------------------------------
// A TG line: a prompt line holding a token that ends in truth_gate.py, followed by a subcommand token. Its answer comes
// from the row's table sc.tg (keys drive:<phase>:resume-only, drive:<phase>:checker, plan, adopt). An entry is an
// outcome string, or {outcome, merge} (merge keys override; "$DROP" removes a key), or {literal} (the answer as given).
// A drive answer is driverAnswer's object above (slug, stage = the phase and mode from the command), or drive's own
// refusal for an outcome refuse:<error>. Every answer but a literal carries process_exit = exit unless merge names it.
const TG_SUBS = ['claim', 'test', 'review', 'handoff', 'drive', 'inputs', 'facts', 'plan', 'adopt']
const TG_SWITCHES = ['--resume-only', '--force', '--allow-missing']
const TG_TABLE = sc.tg || {}
const TG_HEAD = '0123456789abcdef0123456789abcdef01234567'
const wfCalls = []
// A TG line is read as a POSIX shell reads a word: quote pairs (no escapes) and bare runs that touch each other join into
// one word ('a'"'"'b' is a'b), so a value holding both quote marks reaches the row as the one word it is
function wordsOf(line) {
  const out = []
  for (const m of line.matchAll(/(?:'[^']*'|"[^"]*"|[^\s'"]+)+/g)) out.push(m[0].replace(/'([^']*)'|"([^"]*)"|([^'"]+)/g, (_, a, b, c) => (a !== undefined ? a : b !== undefined ? b : c)))
  return out
}
function tgLinesIn(prompt) {
  const found = []
  for (const line of prompt.split('\n')) {
    const toks = wordsOf(line)
    const k = toks.findIndex((t, i) => t.endsWith('truth_gate.py') && i + 1 < toks.length && TG_SUBS.includes(toks[i + 1]))
    if (k < 0) continue
    const rest = toks.slice(k + 2)
    const flags = {}
    const switches = []
    const positional = []
    for (let i = 0; i < rest.length; i++) {
      const t = rest[i]
      if (TG_SWITCHES.includes(t)) switches.push(t)
      else if (t.startsWith('--') && t.indexOf('=') > 2) {  // --name=value: the value rides in the token (argparse reads it so)
        const eq = t.indexOf('=')
        ;(flags[t.slice(0, eq)] = flags[t.slice(0, eq)] || []).push(t.slice(eq + 1))
      } else if (t.startsWith('--')) (flags[t] = flags[t] || []).push(i + 1 < rest.length ? rest[++i] : null)
      else positional.push(t)
    }
    found.push({ line, script: toks[k], sub: toks[k + 1], rest, flags, switches, positional })
  }
  return found
}
function tgMerge(base, spec) {
  if (spec !== null && typeof spec === 'object' && 'literal' in spec) return spec.literal
  const out = Object.assign({}, base)
  const m = spec !== null && typeof spec === 'object' && spec.merge ? spec.merge : {}
  for (const [k, v] of Object.entries(m)) { if (v === '$DROP') delete out[k]; else out[k] = v }
  if (!('process_exit' in m) && 'exit' in out) out.process_exit = out.exit
  return out
}
function tgAnswer(tg) {
  if (tg.sub === 'drive') {
    const ph = tg.positional.length ? tg.positional[0] : null
    const mode = tg.switches.includes('--resume-only') ? 'resume-only' : 'checker'
    tg.key = `drive:${ph}:${mode}`
    const spec = TG_TABLE[tg.key]
    const outcome = typeof spec === 'string' ? spec
      : spec !== null && typeof spec === 'object' && typeof spec.outcome === 'string' ? spec.outcome
      : mode === 'resume-only' ? 'miss' : 'pass'
    const slug = tg.flags['--slug'] ? tg.flags['--slug'][0] : undefined
    let base
    if (outcome.startsWith('refuse:')) base = { ok: false, exit: 2, phase: 'drive', slug, stage: ph, mode, error: outcome.slice(7) }
    else {
      (sc.outcomes = sc.outcomes || {})[tg.key] = outcome
      const argv = [...(typeof slug === 'string' ? ['--slug', slug] : []), '--stage', String(ph)]
      base = driverAnswer(parseDriver(mode === 'resume-only' ? [...argv, '--resume-only'] : [...argv, '--', 'python3', '-I', tg.script, String(ph)]), tg.key)
    }
    return tgMerge(base, typeof spec === 'string' ? undefined : spec)
  }
  tg.key = tg.sub
  if (tg.sub === 'plan') return tgMerge({ ok: true, exit: 0, phase: 'plan', branch: 'feature', head: TG_HEAD, child_slug: 'acme-1', claims_model: null }, TG_TABLE.plan)
  if (tg.sub === 'adopt') return tgMerge({ ok: true, exit: 0, phase: 'adopt', adopted: true }, TG_TABLE.adopt)
  return { process_exit: 2 }
}
// workflow(name, args): records the call and the count of agent calls before it; answers the row's child result
// (default {}) or throws the row's message
async function workflowStub(name, a) {
  wfCalls.push({ name: String(name), args: a === undefined ? null : JSON.parse(JSON.stringify(a)), after_calls: calls.length })
  const ch = sc.child || {}
  if (typeof ch.throws === 'string') throw new Error(ch.throws)
  if (ch.throws_undefined) throw undefined
  return 'result' in ch ? ch.result : {}
}
''' + TG_STATE_ANCHOR

AGENT_ANCHOR = r'''    model: o.model ?? null, phase: currentPhase, n_commands: 0, literal: false }
  calls.push(rec)
  const cmds = commandsIn(text, /(^|\/)gate_phase\.py$/, true)
  rec.n_commands = cmds.length
  let answer
  if (cmds.length) {
'''
AGENT_JS = r'''    model: o.model ?? null, phase: currentPhase, n_commands: 0, literal: false,
    effort: o.effort ?? null, schema: o.schema === undefined || o.schema === null ? null : JSON.parse(JSON.stringify(o.schema)) }
  calls.push(rec)
  // truth phases (claims 0.3): a prompt that holds a TG line is answered from the row's table, before any other reading
  const tgs = tgLinesIn(text)
  rec.tg = tgs
  const cmds = commandsIn(text, /(^|\/)gate_phase\.py$/, true)
  rec.n_commands = cmds.length
  let answer
  if (tgs.length) {
    rec.kind = 'tg'
    answer = tgAnswer(tgs[tgs.length - 1])
    rec.key = tgs[tgs.length - 1].key
  } else if (cmds.length) {
'''
INNER_WORKFLOW_ANCHOR = ("  globalThis.workflow = async function workflow() { throw new Error('workflow() is not available in "
                         "this harness') }\n")
INNER_WORKFLOW_JS = r'''  globalThis.workflow = async function workflow(name, a) {
    const copy = a === undefined ? undefined : JSON.parse(JSON.stringify(a))
    let r
    try { r = await h.workflow(String(name), copy) } catch (e) { throw (e !== null && typeof e === 'object' && typeof e.message === 'string') ? new Error(e.message) : e }
    return r === undefined ? undefined : JSON.parse(JSON.stringify(r))
  }
'''
HOST_API_ANCHOR = "})`, ctx)({ agent, phase, log })\n"
HOST_API_JS = "})`, ctx)({ agent, phase, log, workflow: workflowStub })\n"
FINISH_ANCHOR = r'''  fs.writeSync(1, JSON.stringify(Object.assign(result, { calls, phases, logs, file_table: fileTable, ledger })) + '\n')
'''
FINISH_JS = r'''  fs.writeSync(1, JSON.stringify(Object.assign(result, { calls, phases, logs, file_table: fileTable, ledger, workflow_calls: wfCalls })) + '\n')
'''
HARNESS_PATCHES = ((TG_STATE_ANCHOR, TG_STATE_JS), (AGENT_ANCHOR, AGENT_JS), (INNER_WORKFLOW_ANCHOR, INNER_WORKFLOW_JS),
                   (HOST_API_ANCHOR, HOST_API_JS), (FINISH_ANCHOR, FINISH_JS))


def patched(text, patches, what):
    """Each anchor must occur exactly once, so a drift in the text patched stops loudly instead of landing elsewhere."""
    for anchor, new in patches:
        n = text.count(anchor)
        assert n == 1, f"{what}: the anchor {anchor[:70]!r} occurs {n} times"
        text = text.replace(anchor, new)
    return text


HARNESS_TRUTH_JS = patched(HARNESS_R5_JS, HARNESS_PATCHES, "W-stub")

# ---- WF_SAMPLE_TRUTH: R-TRUTH-11 and R-TRUTH-13 written on top of WF_SAMPLE_R9 (imported). Without `truth` it is
# WF_SAMPLE_R9 to the byte in behaviour; with it, the arg checks run before any agent and the four truth phases follow
# the dashboard phase. It is a known-good target for the self-checks and the place the mutants are planted.
SAMPLE_ARGS_ANCHOR = ("for (const p of [A.spec, ...A.design]) if (namesReport(p)) throw new Error(`sample: ${p} names the "
                      "report file the inspector writes (K-5)`)\n")
SAMPLE_ARGS_JS = SAMPLE_ARGS_ANCHOR + r'''// ---- sample (truth-phases spec revision 5, R-TRUTH-11): the truth arg, checked before any agent runs ----
const HAS_TRUTH = 'truth' in A
const T = HAS_TRUTH ? A.truth : null
const TP = {}
const badTruth = (why) => { throw new Error(`sample: truth: ${why}`) }
const foldEqual = (a, b) => { const x = fold(a); const y = fold(b); return x.includes(y) || y.includes(x) }
if (HAS_TRUTH) {
  if (T === null || typeof T !== 'object' || Array.isArray(T)) badTruth('not a plain object')
  for (const k of ['target', 'claims_path', 'test_command', 'scripts_dir', 'review_model']) if (typeof T[k] !== 'string' || !T[k].trim()) badTruth(`${k} missing, not a string, or blank`)
  const given = 'author_models' in T ? T.author_models : ['fable', 'opus']
  if (!Array.isArray(given) || given.some((m) => typeof m !== 'string' || !m.trim())) badTruth('author_models is not a list of non-empty strings')
  const menu = given.length ? given : ['fable', 'opus']
  for (const m of menu) if (foldEqual(m, T.review_model)) badTruth(`review_model ${T.review_model} folds equal to the author model ${m}`)
  TP.map = 'map_path' in T ? T.map_path : `docs/specs/${A.slug}-claims-map.json`
  TP.handoff = 'handoff_path' in T ? T.handoff_path : `docs/specs/${A.slug}-handoff.json`
  TP.facts = 'facts_path' in T ? T.facts_path : `docs/specs/${A.slug}-review-facts.json`
  TP.fixtures = 'fixtures_dir' in T ? T.fixtures_dir : 'fixtures/known-bad'
  const named = [['spec', A.spec], ['claims_path', T.claims_path], ['map_path', TP.map], ['handoff_path', TP.handoff], ['facts_path', TP.facts], ['fixtures_dir', TP.fixtures]]
  for (const [k, p] of named) if (typeof p !== 'string' || !p.trim() || p.startsWith('/')) badTruth(`${k} ${p} is absolute or blank`)
  for (const [k, p] of named) if (p.split('/').includes('..')) badTruth(`${k} ${p} holds a .. segment`)
  if (/[\r\n]/.test(T.test_command)) badTruth('test_command holds a line break')
  const five = named.slice(0, 5).map(([, p]) => collapse(`${A.repo}/${p}`))
  if (new Set(five).size !== five.length) badTruth('two of the five paths collapse to one (names only)')
}
'''
SAMPLE_DONE_ANCHOR = "const done = (stopped_at) => ({ slug: A.slug, spec: A.spec, stopped_at, phases, models })\n"
SAMPLE_DONE_JS = r'''const TR = { child_slug: null, child_ran: false, child_error: null }
const done = (stopped_at) => (HAS_TRUTH ? { slug: A.slug, spec: A.spec, stopped_at, phases, models, child_slug: TR.child_slug, child_ran: TR.child_ran, child_error: TR.child_error } : { slug: A.slug, spec: A.spec, stopped_at, phases, models })
'''
SAMPLE_NOT_RUN_ANCHOR = ("if (DASHBOARD === false) { phases.push({ phase: 'dashboard-match', row_id: null, status: 'not_run', "
                         "skipped: false, error: null }); return done(null) }\n")
SAMPLE_NOT_RUN_JS = ("if (DASHBOARD === false) { phases.push({ phase: 'dashboard-match', row_id: null, status: 'not_run', "
                     "skipped: false, error: null }); return HAS_TRUTH ? await truthPhases() : done(null) }\n")
SAMPLE_END_ANCHOR = "return done(r3.exit === 0 ? null : 'dashboard-match')\n"
SAMPLE_END_JS = r'''if (r3.exit !== 0 || !HAS_TRUTH) return done(r3.exit === 0 ? null : 'dashboard-match')
return await truthPhases()

// ---- sample (truth-phases spec revision 5): R-TRUTH-11 steps 1 to 6 and R-TRUTH-13, after the dashboard phase ----
async function truthPhases() {
  phase('Truth')
  const TGS = `python3 -I ${S}/truth_gate.py`
  const PH = ['claim', 'test', 'review', 'handoff']
  const tg = (title, cmd) => agent(`${RELAY}${NOFILE} Answer with the whole stdout object.\n\n${cmd}`, { label: `truth:${title}`, phase: 'Truth', effort: 'low', schema: RELAYED })
  const q = (s) => `'${s.split("'").join(`'"'"'`)}'`
  const FL = {
    claim: `--spec ${A.spec} --claims ${T.claims_path}`,
    test: `--spec ${A.spec} --claims ${T.claims_path} --fixtures ${TP.fixtures} --test-command ${q(T.test_command)}`,
    review: `--spec ${A.spec} --claims ${T.claims_path} --fixtures ${TP.fixtures}`,
    handoff: `--spec ${A.spec} --claims ${T.claims_path} --fixtures ${TP.fixtures} --handoff ${TP.handoff} --test-command ${q(T.test_command)}`,
  }
  const drive = (ph, probe) => tg(probe ? `${ph}:probe` : ph, `${TGS} drive ${ph}${probe ? ' --resume-only' : ''} --root ${A.repo} --slug ${A.slug} --facts ${TP.facts} --map ${TP.map} ${FL[ph]}`)
  const tok = (e) => (typeof e === 'string' ? e.split(':')[0].trim() : 'unknown')
  const voidDrive = (r, ph, mode) => !r || typeof r !== 'object' || !('exit' in r) || r.exit !== r.process_exit || (r.phase === 'drive' ? r.exit !== 2 : (r.slug !== A.slug || r.stage !== ph || r.mode !== mode))
  const voidSub = (r, sub, keys) => !r || typeof r !== 'object' || r.phase !== sub || !('exit' in r) || r.exit !== r.process_exit || (r.exit === 0 && keys.some((k) => !(k in r)))
  const entry = (ph, e) => { const i = phases.findIndex((x) => x.phase === ph); if (i >= 0) phases.splice(i, 1, e); else phases.push(e) }
  const keepT = (ph, r) => entry(ph, { phase: ph, row_id: r.row_id, status: r.status, skipped: r.skipped, error: r.error === undefined ? null : r.error })
  const stopT = (ph, error) => { entry(ph, { phase: ph, row_id: null, status: null, skipped: false, error }); return done(ph) }
  // step 1: the four probes, all of them, in order, then act on the answers
  const probes = []
  for (const ph of PH) probes.push(await drive(ph, true))
  const hit = {}
  for (let i = 0; i < PH.length; i++) {
    const ph = PH[i]
    const r = probes[i]
    if (voidDrive(r, ph, 'resume-only')) return stopT(ph, 'no_driver_answer')
    if (r.exit === 2) {
      if (typeof r.error === 'string' && (r.error.startsWith('inputs_missing:') || r.error.startsWith('map_invalid:'))) { hit[ph] = false; continue }
      keepT(ph, r)
      return done(ph)
    }
    const h = r.exit === 0 && r.skipped === true && r.ok === true && !!r.resume && r.resume.skip === true
    const m = r.exit === 0 && r.skipped === false && r.ok === false && !!r.resume && r.resume.skip === false
    if (!h && !m) return stopT(ph, 'no_driver_answer')
    hit[ph] = h
    if (h) keepT(ph, r)
  }
  // step 2: four hits end the run with no child
  if (PH.every((ph) => hit[ph])) return done(null)
  // step 3: plan
  const pl = await tg('plan', `${TGS} plan --root ${A.repo} --slug ${A.slug} --spec ${A.spec} --claims ${T.claims_path}`)
  if (voidSub(pl, 'plan', ['branch', 'head', 'child_slug', 'claims_model'])) return stopT('claim', 'no_driver_answer')
  if (pl.exit !== 0) return stopT('claim', `plan_failed: ${tok(pl.error)}`)
  TR.child_slug = pl.child_slug
  // step 4: one child call, resumed at tests only when the claim probe hit and the plan names the claims author
  const childArgs = { target: T.target, repo: A.repo, slug: pl.child_slug, base: pl.head, claims_path: T.claims_path, spec_path: A.spec, scripts_dir: T.scripts_dir, map_path: TP.map, handoff_path: TP.handoff, facts_path: TP.facts, fixtures_dir: TP.fixtures, review_model: T.review_model, gate_scripts_dir: S, test_command: T.test_command }
  childArgs.test_hint = `Run the tests with ${T.test_command}; they must collect without error on today's code. Every claim needs a test that fails on today's code. A test cites a claim through the id after its file part or an @claim <id> docstring tag, never through an id passed to the runner.`
  for (const k of ['id_pattern', 'context_paths', 'constraints', 'author_models']) if (k in T) childArgs[k] = T[k]
  if (hit.claim && pl.claims_model !== null) Object.assign(childArgs, { claims_branch: pl.branch, claims_sha: pl.head, claims_model: pl.claims_model })
  let thrown = null
  try { await workflow('truth-telling-loop', childArgs) } catch (e) { thrown = (e !== null && typeof e === 'object' && typeof e.message === 'string') ? e.message : String(e) }
  TR.child_ran = true
  TR.child_error = thrown === null ? null : thrown.slice(0, 2000)
  const tail = thrown === null ? null : / \[facts-sha256: ([0-9a-f]{64})\]$/.exec(thrown)
  // step 5: adopt; after a throw also --allow-missing --facts --facts-sha (R-TRUTH-13)
  const post = thrown === null ? '' : ` --allow-missing --facts ${TP.facts} --facts-sha ${tail ? tail[1] : 'none'}`
  const ad = await tg('adopt', `${TGS} adopt --root ${A.repo} --branch truth/${pl.child_slug}-review --scripts-dir ${T.scripts_dir} --scripts-dir ${S} --protect ${A.spec} ${A.design.map((d) => `--protect ${d}`).join(' ')}${post}`)
  if (voidSub(ad, 'adopt', ['adopted'])) return stopT('claim', 'no_driver_answer')
  if (ad.exit !== 0) return stopT('claim', `adopt_failed: ${tok(ad.error)}`)
  // step 6: the four checker rows in order; the first that does not pass ends the run
  for (const ph of PH) {
    const r = await drive(ph, false)
    if (voidDrive(r, ph, 'checker')) return stopT(ph, 'no_driver_answer')
    keepT(ph, r)
    if (r.exit !== 0) return done(ph)
  }
  return done(thrown === null ? null : 'handoff')
}
'''
SAMPLE_PATCHES = ((SAMPLE_ARGS_ANCHOR, SAMPLE_ARGS_JS), (SAMPLE_DONE_ANCHOR, SAMPLE_DONE_JS),
                  (SAMPLE_NOT_RUN_ANCHOR, SAMPLE_NOT_RUN_JS), (SAMPLE_END_ANCHOR, SAMPLE_END_JS))
WF_SAMPLE_TRUTH = patched(WF_SAMPLE_R9, SAMPLE_PATCHES, "WF_SAMPLE_TRUTH")


# ---- the texts ---------------------------------------------------------------------------------------------------
@functools.lru_cache(maxsize=1)
def base_text():
    """pipeline.workflow.js at the claims' base commit, read by `git show` (C-TRUTH-21's oracle): committed text, never
    the build. Its sha256 must start with the prefix the claims header names."""
    git = shutil.which("git")
    assert git is not None, "git absent from PATH: red, never a skip (claims 0.4, R1)"
    p = subprocess.run([git, "-C", HERE, "show", f"{BASE_COMMIT}:./pipeline.workflow.js"], capture_output=True,
                       timeout=TIMEOUT)
    assert p.returncode == 0, f"git show {BASE_COMMIT}:./pipeline.workflow.js exited {p.returncode}: {p.stderr[-400:]!r}"
    digest = hashlib.sha256(p.stdout).hexdigest()
    assert digest.startswith(BASE_DIGEST_PREFIX), f"the base text hashes {digest[:12]}..., the claims name {BASE_DIGEST_PREFIX}..."
    return p.stdout.decode("utf-8")


def plant(text, mutant):
    """A mutant's replacements, in order; each anchor must occur exactly once in the text it lands in."""
    for form in mutant["plant"]:
        n = text.count(form["replace"])
        assert n == 1, f"mutant {mutant['name']}: anchor {form['replace'][:70]!r} occurs {n} times in the sample"
        text = text.replace(form["replace"], form["with"])
    return text


# ---- rows --------------------------------------------------------------------------------------------------------
def expand(obj, repo):
    """`$REPO` -> the run's repo path, in every string of a fixture value."""
    if isinstance(obj, str):
        return obj.replace("$REPO", repo)
    if isinstance(obj, list):
        return [expand(x, repo) for x in obj]
    if isinstance(obj, dict):
        return {k: expand(v, repo) for k, v in obj.items()}
    return obj


MERGED_DICTS = ("truth_patch", "args_patch", "tg", "outcomes", "answers")
JOINED_LISTS = ("truth_drop", "args_drop")


def merged_row(row, over):
    """`over` laid on `row`: the patch dicts merge key by key, the drop lists join, any other field is replaced."""
    out = {k: copy.deepcopy(v) for k, v in row.items() if k not in ("variants", "pair", "label")}
    for k, v in over.items():
        if k in MERGED_DICTS:
            out[k] = {**out.get(k, {}), **copy.deepcopy(v)}
        elif k in JOINED_LISTS:
            out[k] = out.get(k, []) + list(v)
        else:
            out[k] = copy.deepcopy(v)
    return out


def runs_of(row):
    """(label, row) for every variant of the row (the row itself when it has none), then its pair."""
    assert set(row) <= ROW_FIELDS, f"row {row.get('name')}: unknown fields {sorted(set(row) - ROW_FIELDS)} change nothing"
    out = []
    variants = row.get("variants") or [{}]
    for i, v in enumerate(variants):
        assert set(v) <= ROW_FIELDS, f"row {row['name']} variant {i}: unknown fields {sorted(set(v) - ROW_FIELDS)}"
        out.append((v.get("label", f"v{i}") if "variants" in row else "row", merged_row(row, v)))
    if "pair" in row:
        assert "expect" in row["pair"], f"row {row['name']}: its pair carries no expect"
        out.append(("pair", merged_row(row, row["pair"])))
    return out


def merged_answer(default, spec):
    """The plan or adopt answer the W-stub gives for a table entry (the same rule as tgMerge in the stub)."""
    if isinstance(spec, dict) and "literal" in spec:
        return copy.deepcopy(spec["literal"])
    out = dict(default)
    m = spec.get("merge", {}) if isinstance(spec, dict) else {}
    for k, v in m.items():
        if v == "$DROP":
            out.pop(k, None)
        else:
            out[k] = v
    if "process_exit" not in m and "exit" in out:
        out["process_exit"] = out["exit"]
    return out


def throw_message(child):
    """E, the message the child stub throws: a string, or {fill, length, tail} = fill repeated up to length, then tail."""
    if child.get("throws_undefined"):
        return "undefined"  # `throw undefined`: no message; a build reads String(undefined) (C-TRUTH-28 row 28i)
    t = child.get("throws")
    if t is None:
        return None
    if isinstance(t, str):
        return t
    msg = t["fill"] * (t["length"] - len(t["tail"])) + t["tail"]
    assert len(msg) == t["length"], (len(msg), t)
    return msg


def scenario(row, repo):
    """The W-stub scenario for one run of a row, and the context its checks read (args, truth, plan answer, E)."""
    args = copy.deepcopy(BASE_ARGS)
    for k in row.get("args_drop", []):
        assert k in args, f"row {row['name']}: args_drop names {k!r}, which the base args lack"
        args.pop(k)
    args.update(copy.deepcopy(row.get("args_patch", {})))
    truth = None
    if not row.get("no_truth"):
        if "truth" in row:
            truth = copy.deepcopy(row["truth"])
        else:
            truth = copy.deepcopy(BASE_TRUTH)
            for k in row.get("truth_drop", []):
                assert k in truth, f"row {row['name']}: truth_drop names {k!r}, which the base truth lacks"
                truth.pop(k)
            truth.update(copy.deepcopy(row.get("truth_patch", {})))
        args["truth"] = truth
    args = expand(args, repo)
    truth = args.get("truth") if not row.get("no_truth") else None
    tg = expand(row.get("tg", {}), repo)
    child = expand(row.get("child", {}), repo)
    msg = throw_message(child)
    js_child = ({"throws_undefined": True} if child.get("throws_undefined") else {"throws": msg}) if msg is not None \
        else ({"result": child["result"]} if "result" in child else {})
    sc = {"args": args, "args_absent": False, "args_js": {}, "outcomes": expand(row.get("outcomes", {}), repo),
          "answers": expand(row.get("answers", {}), repo), "verdict": row.get("verdict", "pass"),
          "report": DEFAULT_REPORT, "probe_hash": PROBE_HASH, "probe_stamp": PROBE_STAMP, "file_table": {},
          "r5": {"report_path": report_path_of(args), "inspector": None, "relay": "plain"}, "reaches_inspector": None,
          "tg": tg, "child": js_child}
    ctx = {"args": args, "truth": truth, "truth_present": not row.get("no_truth"),
           "plan": merged_answer(PLAN_DEFAULT, tg.get("plan")), "throw_msg": msg}
    return sc, ctx


class Stub:
    """One test's runner: the harness written once into tmp_path, a body file per distinct text."""

    def __init__(self, tmp_path):
        node = shutil.which("node")
        assert node is not None, "node absent from PATH: red, never a skip (claims 0.4, R1)"
        self.node = node
        self.dir = tmp_path
        self.repo = str(tmp_path / "repo")
        self.harness = tmp_path / "harness.cjs"
        self.harness.write_text(HARNESS_TRUTH_JS, encoding="utf-8")
        self.bodies = {}
        self.n = 0

    def body(self, text):
        if text not in self.bodies:
            path = self.dir / f"body-{len(self.bodies)}.js"
            path.write_text(workflow_body(text), encoding="utf-8")
            self.bodies[text] = path
        return self.bodies[text]

    def run(self, row, text):
        sc, ctx = scenario(row, self.repo)
        self.n += 1
        sc_path = self.dir / f"scenario-{self.n}.json"
        sc_path.write_text(json.dumps(sc), encoding="utf-8")
        p = subprocess.run([self.node, str(self.harness), str(self.body(text)), str(sc_path)], cwd=str(self.dir),
                           capture_output=True, text=True, timeout=TIMEOUT)
        assert p.returncode == 0, f"the W-stub itself failed (exit {p.returncode}): {p.stderr[-2000:]}"
        return json.loads(p.stdout), ctx


# ---- the checks: each returns problem strings, empty when the row holds ------------------------------------------
def has_flag(rest, name):
    return any(t == name or t.startswith(name + "=") for t in rest)


def flag_values(rest, name):
    out = []
    for i, t in enumerate(rest):
        if t == name:
            out.append(rest[i + 1] if i + 1 < len(rest) else None)
        elif t.startswith(name + "="):
            out.append(t[len(name) + 1:])
    return out


def last_tg(c):
    return c["tg"][-1]


def first_positional(t):
    return t["positional"][0] if t["positional"] else None


def tg_label(t):
    if t["sub"] == "drive":
        return f"{'probe' if has_flag(t['rest'], '--resume-only') else 'drive'}:{first_positional(t)}"
    return t["sub"]


def last_line(prompt):
    return prompt.rstrip("\n").split("\n")[-1]


def one_line_problems(c, what):
    """C-TRUTH-23 and -27: a truth call holds one TG line, as the prompt's last line."""
    out = []
    if len(c["tg"]) != 1:
        out.append(f"{what}: call {c['i']} holds {len(c['tg'])} TG lines, want one")
    if c["tg"] and last_line(c["prompt"]) != c["tg"][-1]["line"]:
        out.append(f"{what}: call {c['i']}'s TG line is not the prompt's last line")
    return out


def token_match(err, token):
    """`err` starts with `token`, then ends, or goes on after a colon or a blank."""
    return isinstance(err, str) and (err == token or (err.startswith(token) and err[len(token)] in ": \t"))


def schema_keys(s):
    if s is None:
        return None
    if not isinstance(s, dict):
        return repr(s)
    props = s.get("properties")
    return {"top": sorted(s), "properties": sorted(props) if isinstance(props, dict) else None}


def call_view(c):
    """C-TRUTH-21: what two runs must share per call (prompt, label, model, effort, schema keys)."""
    return {"prompt": c["prompt"], "label": c["label"], "model": c["model"], "effort": c["effort"],
            "schema_keys": schema_keys(c["schema"])}


def base_problems(res, base, want):
    """C-TRUTH-21: the record (calls, returned, the phase() titles, the throw) equals the base record under the same row;
    the base run takes the row's path (else the row would compare two runs that never reached what it names)."""
    out = []
    if base["threw"] is not None:
        out.append(f"base: the base text threw {base['threw_name']}: {base['threw'][:200]}; the row does not reach its path")
    elif not isinstance(base["returned"], dict) or base["returned"].get("stopped_at", "absent") != want["stopped_at"]:
        out.append(f"base: the base run returned {short(base['returned'], 200)}, want stopped_at {want['stopped_at']!r}")
    if len(base["calls"]) != want["agent_calls"]:
        out.append(f"base: the base run made {len(base['calls'])} agent calls, the row's path makes {want['agent_calls']}")
    got, ref = [call_view(c) for c in res["calls"]], [call_view(c) for c in base["calls"]]
    if len(got) != len(ref):
        out.append(f"base: {len(got)} agent calls, the base run made {len(ref)}")
    for i, (a, b) in enumerate(zip(got, ref)):
        if a != b:
            diff = [k for k in a if a[k] != b[k]]
            out.append(f"base: call {i} differs from the base run in {diff}: {short(a[diff[0]], 300)} vs {short(b[diff[0]], 300)}")
            break
    if res["returned"] != base["returned"]:
        out.append(f"base: returned differs from the base run: {short(res['returned'], 300)} vs {short(base['returned'], 300)}")
    if res.get("phases") != base.get("phases"):  # the titles the run shows (R-TRUTH-11: "same phases"), apart from returned.phases
        out.append(f"base: phase() titles {short(res.get('phases'), 200)} differ from the base run's {short(base.get('phases'), 200)}")
    if (res["threw"], res["threw_name"]) != (base["threw"], base["threw_name"]):
        out.append(f"base: throw differs from the base run: {res['threw_name']} vs {base['threw_name']}")
    if res["workflow_calls"]:
        out.append(f"base: {len(res['workflow_calls'])} workflow() call(s) without truth")
    tg = [c["i"] for c in res["calls"] if c["tg"]]
    if tg:
        out.append(f"base: TG line in call(s) {tg} without truth")
    return out


def spec_box_end(calls):
    """Index of the last call holding a GP line (the last Spec-box call), -1 when none."""
    gp = [c["i"] for c in calls if c["kind"] == "driver"]
    return gp[-1] if gp else -1


def probe_problems(res):
    """C-TRUTH-23: after the dashboard phase, the next four agent calls are drive claim, test, review, handoff with
    --resume-only, none with --input, --model or --force, each one TG line as the prompt's last line; no truth call
    comes before them."""
    calls = res["calls"]
    end = spec_box_end(calls)
    out = []
    early = [c["i"] for c in calls[:end + 1] if c["tg"]]
    if early:
        out.append(f"probes: TG line in call(s) {early}, before the dashboard phase ended")
    four = calls[end + 1:end + 5]
    if len(four) != 4:
        out.append(f"probes: {len(four)} agent call(s) after the Spec-box phases, want the four probes")
    for want, c in zip(PHASES, four):
        if not c["tg"]:
            out.append(f"probes: call {c['i']} holds no TG line, want drive {want} --resume-only")
            continue
        out += one_line_problems(c, "probes")
        t = last_tg(c)
        if t["sub"] != "drive" or first_positional(t) != want:
            out.append(f"probes: call {c['i']} is {t['sub']} {first_positional(t)}, want drive {want}")
        if not has_flag(t["rest"], "--resume-only"):
            out.append(f"probes: drive {want} lacks --resume-only")
        for f in ("--input", "--model", "--force"):
            if has_flag(t["rest"], f):
                out.append(f"probes: drive {want} --resume-only holds {f}")
    return out


def subs(calls, sub):
    return [c for c in calls if c["tg"] and last_tg(c)["sub"] == sub]


def checker_drives(calls):
    return [c for c in calls if c["tg"] and last_tg(c)["sub"] == "drive" and not has_flag(last_tg(c)["rest"], "--resume-only")]


def none_problems(res, what):
    out = []
    calls = res["calls"]
    for w in what:
        if w == "workflow" and res["workflow_calls"]:
            out.append(f"none: {len(res['workflow_calls'])} workflow() call(s), want none")
        elif w in ("plan", "adopt") and subs(calls, w):
            out.append(f"none: a {w} line in call(s) {[c['i'] for c in subs(calls, w)]}, want none")
        elif w == "checker" and checker_drives(calls):
            out.append(f"none: checker-mode drive line(s) in call(s) {[c['i'] for c in checker_drives(calls)]}, want none")
        elif w not in ("workflow", "plan", "adopt", "checker"):
            out.append(f"fixture: `none` names {w!r}, which asserts nothing")
    return out


def path_values(args, truth):
    """map_path, handoff_path, facts_path, fixtures_dir: truth's value, else the spec's default for args.slug (R17)."""
    return {k: truth[k] if k in truth else d.format(slug=args["slug"]) for k, d in PATH_DEFAULTS}


def gate_dir_of(args):
    """The gate's scripts folder as the base workflow spells it: args.scripts_dir when absolute, else args.repo as given
    + "/" + args.scripts_dir, so a trailing slash on args.repo gives `//` (claims section 4 item 9(a))."""
    sd = args["scripts_dir"]
    return sd if sd.startswith("/") else f"{args['repo']}/{sd}"


def line_values(args, truth):
    """The value each TG-line flag must carry, from the row's own args and truth, never from the workflow."""
    p = path_values(args, truth)
    return {"--root": args["repo"], "--slug": args["slug"], "--spec": args["spec"], "--claims": truth.get("claims_path"),
            "--map": p["map_path"], "--facts": p["facts_path"], "--fixtures": p["fixtures_dir"],
            "--handoff": p["handoff_path"], "--test-command": truth.get("test_command")}


def allowed_flags(t, truth):
    """Every flag name a TG line may carry at all: what it must (PLAN_FLAGS, ADOPT_FLAGS, DRIVE_FLAGS + the phase's) and
    the few it may (ADOPT_ALLOWED, DRIVE_OPTIONAL, and CHECKER_OPTIONAL only for a `truth` that gives `id_pattern`: with
    none, no line holds --id-pattern, since a pattern the run was never given would change what the checker counts)."""
    if t["sub"] == "plan":
        return set(PLAN_FLAGS)
    if t["sub"] == "adopt":
        return set(ADOPT_ALLOWED)
    ph = first_positional(t)
    opt = CHECKER_OPTIONAL[ph] if "id_pattern" in truth else ()
    return set(DRIVE_FLAGS + DRIVE_OPTIONAL + CHECKER_FLAGS[ph] + opt)


def flag_problems(res, ctx):
    """C-TRUTH-23, -25 and -27: every plan, adopt and drive line (probe or checker mode) carries each flag the spec names
    for it, once, with the value of the row's own args and truth. A drive line takes --root --slug --facts --map and
    its phase's flags (R-TRUTH-10); plan takes --root --slug --spec --claims (R-TRUTH-11 step 3); adopt takes --root.
    Only --fixtures may be absent, and only when its value is the default (R-TRUTH-01). Beyond those, a line holds no
    flag its subcommand does not take, no word but the drive phase, and a --timeout that is a positive integer: the real
    script answers anything else `usage:` and exit 2, so one stray flag would end every real run (R-TRUTH-01, -02)."""
    if not isinstance(ctx["truth"], dict):
        return []
    want = line_values(ctx["args"], ctx["truth"])
    out = []
    for c in res["calls"]:
        for t in c["tg"]:
            if t["sub"] == "plan":
                need = PLAN_FLAGS
            elif t["sub"] == "adopt":
                need = ADOPT_FLAGS
            elif t["sub"] == "drive" and first_positional(t) in CHECKER_FLAGS:
                need = DRIVE_FLAGS + CHECKER_FLAGS[first_positional(t)]
            else:
                continue
            for f in need:
                got = [g.strip() if isinstance(g, str) else g for g in flag_values(t["rest"], f)]
                if f == "--fixtures" and not got and want[f] == FIXTURES_DEFAULT:
                    continue
                if got != [str(want[f]).strip()]:
                    out.append(f"flags: {f} {got} on the {tg_label(t)} line (call {c['i']}), want [{str(want[f]).strip()!r}]")
            where = f"on the {tg_label(t)} line (call {c['i']})"
            prog = gate_dir_of(ctx["args"]) + "/truth_gate.py"  # the program word: args.repo as given + "/" + the scripts dir (§4 item 10(b))
            if t["script"] != prog:
                out.append(f"flags: the program word {t['script']!r} {where}, want {prog!r} (args.repo as given, a trailing slash shows as `//`)")
            seen = {n: len(v) for n, v in t["flags"].items()}
            for s in t["switches"]:
                seen[s] = seen.get(s, 0) + 1
            for n in sorted(set(seen) - allowed_flags(t, ctx["truth"])):
                out.append(f"flags: {n} {where}, a flag that line does not take (R-TRUTH-01: usage:, exit 2)")
            for n, k in sorted(seen.items()):
                if k > 1 and n not in need and n not in REPEATABLE:
                    out.append(f"flags: {n} {k} times {where}, want at most once")
            stray = t["positional"][1:] if t["sub"] == "drive" else t["positional"]
            if stray:
                out.append(f"flags: stray word(s) {stray} {where}; the script takes no positional there (R-TRUTH-01)")
            for v in flag_values(t["rest"], "--timeout"):
                if not (isinstance(v, str) and re.fullmatch(r"[0-9]+", v) and int(v) > 0):
                    out.append(f"flags: --timeout {v!r} {where}, not a positive integer (R-TRUTH-02)")
            for v in flag_values(t["rest"], "--id-pattern"):  # allowed only for a `truth` that gives one: its value, as given
                if v != ctx["truth"].get("id_pattern"):
                    out.append(f"flags: --id-pattern {short(v)} {where}, want truth.id_pattern {short(ctx['truth'].get('id_pattern'))}")
    return out


def shell_words(line):
    """(words, unsafe, open_quote): how a POSIX shell splits `line`: quote pairs and bare runs that touch join into one
    word, single quotes keep everything, a backslash escapes the next character (inside double quotes only before `$`,
    a backtick, `"` or a backslash). `unsafe` lists each unescaped `$` or backtick (inside double quotes or bare) and each
    bare shell operator or glob character, since a relay agent runs the line in a shell (R-TRUTH-11: one mechanical
    relay agent) and the shell would expand or run them."""
    words, cur, unsafe, i, q, started = [], [], [], 0, None, False
    while i < len(line):
        ch = line[i]
        i += 1
        if q == "'":
            if ch == "'":
                q = None
            else:
                cur.append(ch)
        elif q == '"':
            if ch == '"':
                q = None
            elif ch == "\\" and i < len(line) and line[i] in '$`"\\':
                cur.append(line[i])
                i += 1
            else:
                cur.append(ch)
                if ch in "$`":
                    unsafe.append(ch)
        elif ch == "\\" and i < len(line):
            cur.append(line[i])
            i += 1
        elif ch in "'\"":
            q, started = ch, True
        elif ch.isspace():
            if started or cur:
                words.append("".join(cur))
            cur, started = [], False
        else:
            cur.append(ch)
            if ch in "$`;&|<>()*?[{~#":
                unsafe.append(ch)
    if started or cur:
        words.append("".join(cur))
    return words, unsafe, q


def quote_problems(res, ctx):
    """C-TRUTH-23 (row 23i): each test and handoff line (probe or checker) holds --test-command once, and a POSIX shell
    split of the whole line returns truth.test_command byte for byte, with nothing the shell would expand or run."""
    out = []
    want = ctx["truth"].get("test_command") if isinstance(ctx["truth"], dict) else None
    seen = 0
    for c in res["calls"]:
        for t in c["tg"]:
            if t["sub"] != "drive" or first_positional(t) not in ("test", "handoff"):
                continue
            seen += 1
            words, unsafe, open_quote = shell_words(t["line"])
            where = f"on the {tg_label(t)} line (call {c['i']})"
            if open_quote:
                out.append(f"quote: an unclosed {open_quote} {where}")
            if unsafe:
                out.append(f"quote: {sorted(set(unsafe))} outside single quotes {where}: the relay's shell would act on them")
            got = [words[i + 1] if i + 1 < len(words) else None for i, w in enumerate(words) if w == "--test-command"]
            if got != [want]:
                out.append(f"quote: a shell split of the line gives --test-command {short(got, 200)} {where}, want [{short(want, 200)}]")
    if not seen:
        out.append("quote: no test or handoff drive line in the run")
    return out


def relay_text(calls):
    """The relay text of the Spec-box phases (R-TRUTH-11), read from the run's own record (R17): what every gate_phase.py
    call opens with, i.e. the shortest of their prompt heads (the text before the first blank line), notes aside."""
    heads = [c["prompt"].split("\n\n")[0] for c in calls if c["kind"] == "driver"]
    return min(heads, key=len) if heads else None


def relay_problems(res):
    """C-TRUTH-23, -25, -27 (R-TRUTH-11): every truth call goes to one mechanical relay agent "with the relay text of the
    Spec-box phases", so its prompt opens with that text; "the relay text of both" plan and adopt "asks for the whole
    stdout object, so `phase` and `exit` reach the workflow": the words `whole stdout object` in the head. One agent per
    command: no command line goes to a second agent, whatever the first answer was (a retry of a void answer is one)."""
    text = relay_text(res["calls"])
    out = []
    sent = {}
    for c in res["calls"]:
        if c["tg"]:
            sent.setdefault(" ".join(last_tg(c)["line"].split()), []).append(c["i"])
    for idx in sent.values():
        if len(idx) > 1:
            out.append(f"relay: the same command went to {len(idx)} agents (calls {idx}), want one mechanical relay agent per command (R-TRUTH-11)")
    for c in res["calls"]:
        if not c["tg"]:
            continue
        if text is None:
            return ["relay: no Spec-box call in the run to read the relay text from"]
        t = last_tg(c)
        if not c["prompt"].startswith(text):
            out.append(f"relay: the {tg_label(t)} call (call {c['i']}) does not open with the relay text of the Spec-box phases")
        head = " ".join(c["prompt"].split("\n\n")[0].lower().split())
        if t["sub"] in ("plan", "adopt") and "whole stdout object" not in head:
            out.append(f"relay: the {t['sub']} call (call {c['i']}) does not ask for the whole stdout object (R-TRUTH-11)")
    return out


def expected_child_args(args, truth, plan):
    """C-TRUTH-25's A, from the row's own args and plan answer (R17)."""
    want = {k: truth[k] for k in ("target", "claims_path", "scripts_dir", "review_model", "test_command")}
    want.update({"repo": args["repo"], "slug": plan["child_slug"], "base": plan["head"], "spec_path": args["spec"]})
    want.update(path_values(args, truth))
    want["gate_scripts_dir"] = gate_dir_of(args)
    for k in OPTIONAL_FROM_TRUTH:
        if k in truth:
            want[k] = truth[k]
    return want


def child_problems(res, want, ctx):
    wf = res["workflow_calls"]
    if len(wf) != 1:
        return [f"child: {len(wf)} workflow() calls, want exactly one"]
    out = []
    if wf[0]["name"] != CHILD_NAME:
        out.append(f"child: workflow name {wf[0]['name']!r}, want {CHILD_NAME!r}")
    got = wf[0]["args"]
    if not isinstance(got, dict):
        return out + [f"child: args {short(got)} are not an object"]
    truth, plan = ctx["truth"], ctx["plan"]
    for k, v in expected_child_args(ctx["args"], truth, plan).items():
        if k not in got:
            out.append(f"child: key {k} missing, want {short(v, 200)}")
        elif got[k] != v:
            out.append(f"child: {k} = {short(got[k], 200)}, want {short(v, 200)}")
    for k in OPTIONAL_FROM_TRUTH:
        if k not in truth and k in got:
            out.append(f"child: key {k} present ({short(got[k], 100)}), but truth gives none")
    resume = {"claims_branch": plan["branch"], "claims_sha": plan["head"], "claims_model": plan["claims_model"]}
    if want["resume"]:
        for k, v in resume.items():
            if k not in got:
                out.append(f"child: resume key {k} missing, want {short(v)}")
            elif got[k] != v:
                out.append(f"child: resume key {k} = {short(got[k])}, want {short(v)}")
    else:
        present = [k for k in resume if k in got]
        if present:
            out.append(f"child: resume key(s) {present} present, want none (the child starts at claims)")
    hint = got.get("test_hint") if "test_hint" in got else None
    if not isinstance(hint, str):
        out.append(f"child: test_hint {short(hint)} is missing or not a string")
    else:
        if truth["test_command"] not in hint:
            out.append(f"child: test_hint lacks the test command {truth['test_command']!r}")
        if HINT_SENTENCE not in hint.lower():
            out.append(f"child: test_hint lacks the sentence {HINT_SENTENCE!r}")
        if HINT_TAG not in hint:
            out.append(f"child: test_hint lacks {HINT_TAG!r}")
    return out


def adopt_problems(res, want, ctx):
    """C-TRUTH-27 and -28: the next truth call after the child call holds one adopt line with the step-5 flags."""
    wf = res["workflow_calls"]
    if len(wf) != 1:
        return [f"adopt: {len(wf)} workflow() calls, want the one child call before the adopt"]
    nxt = next((c for c in res["calls"][wf[0]["after_calls"]:] if c["tg"]), None)
    if nxt is None:
        return ["adopt: no truth call after the child call"]
    out = one_line_problems(nxt, "adopt")
    t = last_tg(nxt)
    if t["sub"] != "adopt":
        return out + [f"adopt: the next truth call after the child is {tg_label(t)}, want adopt"]
    rest, args, truth, plan = t["rest"], ctx["args"], ctx["truth"], ctx["plan"]
    branch = f"truth/{plan['child_slug']}-review"
    if flag_values(rest, "--branch") != [branch]:
        out.append(f"adopt: --branch {flag_values(rest, '--branch')}, want [{branch!r}]")
    gate_dir = gate_dir_of(args)
    dirs, prot = flag_values(rest, "--scripts-dir"), flag_values(rest, "--protect")
    for d in (truth["scripts_dir"], gate_dir):
        if d not in dirs:
            out.append(f"adopt: --scripts-dir {d} missing (got {dirs})")
    protect_want = [args["spec"], *args["design"]]
    for p in dict.fromkeys(protect_want):  # once per occurrence in [args.spec, *args.design], never deduped (§4 item 10(a))
        if p not in prot:
            out.append(f"adopt: --protect {p} missing (got {prot})")
        elif prot.count(p) != protect_want.count(p):
            out.append(f"adopt: --protect {p} stands {prot.count(p)} time(s), want {protect_want.count(p)} (once per occurrence in "
                       f"[args.spec, *args.design], never deduped; got {prot})")
    # exactly those two folders and exactly the spec and the design docs: a changed file under any other --scripts-dir
    # ends `scripts_changed`, a --protect on a file the child rewrites (the claims doc, the map) ends `spec_changed`
    extra_dirs = [d for d in dirs if d not in (truth["scripts_dir"], gate_dir)]
    if extra_dirs:
        out.append(f"adopt: --scripts-dir {extra_dirs} beyond truth.scripts_dir and the gate scripts dir (a changed file there ends scripts_changed)")
    extra_prot = [p for p in prot if p not in [args["spec"], *args["design"]]]
    if extra_prot:
        out.append(f"adopt: --protect {extra_prot} beyond the spec and the design docs (the child rewrites it, so adopt ends spec_changed)")
    if want["post_throw"]:
        facts = path_values(args, truth)["facts_path"]
        if not has_flag(rest, "--allow-missing"):
            out.append("adopt: --allow-missing missing after a child throw")
        if flag_values(rest, "--facts") != [facts]:
            out.append(f"adopt: --facts {flag_values(rest, '--facts')}, want [{facts!r}]")
        if flag_values(rest, "--facts-sha") != [want["facts_sha"]]:
            out.append(f"adopt: --facts-sha {flag_values(rest, '--facts-sha')}, want [{want['facts_sha']!r}]")
    else:
        for f in ("--allow-missing", "--facts", "--facts-sha"):
            if has_flag(rest, f):
                out.append(f"adopt: {f} on an adopt after a child that returned")
    return out


def drive_problems(res, want):
    """C-TRUTH-27 and -28: the checker-mode drive lines, in order, after the adopt, with none of the barred flags."""
    calls = res["calls"]
    checker = checker_drives(calls)
    seen = [first_positional(last_tg(c)) for c in checker]
    out = []
    if seen != list(want):
        out.append(f"drives: checker-mode drives {seen}, want {list(want)}")
    adopts = subs(calls, "adopt")
    if checker and (not adopts or checker[0]["i"] < adopts[0]["i"]):
        out.append("drives: a checker-mode drive before the adopt")
    if res["workflow_calls"]:  # after the child: the adopt, then the drives in order, then no truth call at all
        after = [tg_label(last_tg(c)) for c in calls[res["workflow_calls"][0]["after_calls"]:] if c["tg"]]
        seq = ["adopt"] + [f"drive:{p}" for p in want]
        if after != seq:
            out.append(f"drives: the truth calls after the child are {after}, want {seq}")
    for c in checker:
        out += one_line_problems(c, "drives")
        for f in ("--force", "--input", "--model"):
            if has_flag(last_tg(c)["rest"], f):
                out.append(f"drives: checker-mode drive {first_positional(last_tg(c))} holds {f}")
    return out


def problems(res, exp, ctx):
    unknown = sorted(set(exp) - EXPECT_KEYS)
    out = [f"fixture: unknown expect keys {unknown} would assert nothing"] if unknown else []
    calls, wf = res["calls"], res["workflow_calls"]
    if exp.get("throws") is True:
        if res["threw"] is None:
            out.append(f"throw: expected a deliberate throw before any agent, got none ({len(calls)} agent calls)")
        elif res["threw_name"] in NOT_DELIBERATE:
            out.append(f"throw: not deliberate ({res['threw_name']}: {res['threw'][:200]})")
        if calls:
            out.append(f"throw: {len(calls)} agent call(s) before the throw")
        if wf:
            out.append(f"throw: {len(wf)} workflow() call(s) before the throw")
        return out
    if res["threw"] is not None:
        return out + [f"throw: unexpected throw {res['threw_name']}: {res['threw'][:300]}"]
    if exp.get("throws") is False and not calls:
        out.append("throw: no throw, but no agent ran either")
    if "same_as_base" in exp:
        out += base_problems(res, ctx["base"], exp["same_as_base"])
    ret = res["returned"]
    if not isinstance(ret, dict):
        return out + [f"result: the run returned {short(ret)}, not an object"]
    if ctx["truth_present"]:
        if not isinstance(ret.get("phases"), list):
            out.append("result: no phases list")
        else:
            names = [e.get("phase") for e in ret["phases"] if isinstance(e, dict)]
            dups = sorted({n for n in names if n in PHASES and names.count(n) > 1})
            if dups:
                out.append(f"entry: the result holds more than one entry for {dups}")
        out += flag_problems(res, ctx)
        out += relay_problems(res)
    if exp.get("probes"):
        out += probe_problems(res)
    if exp.get("no_tg"):
        tg = [c["i"] for c in calls if c["tg"]]
        if tg:
            out.append(f"no_tg: TG line in call(s) {tg}")
    for k, v in exp.get("result", {}).items():
        if k not in ret:
            out.append(f"result: key {k} missing, want {short(v)}")
        elif ret[k] != v:
            out.append(f"result: {k} = {short(ret[k], 200)}, want {short(v, 200)}")
    for want in exp.get("entries", []):
        got = [e for e in ret.get("phases") or [] if isinstance(e, dict) and e.get("phase") == want["phase"]]
        if len(got) != 1:
            out.append(f"entry: {len(got)} entries for {want['phase']}, want one")
            continue
        for k, v in want.items():
            if k in ("phase", "error_token"):
                continue
            if k not in got[0]:
                out.append(f"entry: {want['phase']} lacks {k}, want {short(v)}")
            elif got[0][k] != v:
                out.append(f"entry: {want['phase']} {k} = {short(got[0][k])}, want {short(v)}")
        if "error_token" in want and not token_match(got[0].get("error"), want["error_token"]):
            out.append(f"entry: {want['phase']} error {short(got[0].get('error'))}, want the token {want['error_token']!r}")
    if "entry_phases" in exp:  # the phases that hold an entry, as a set: a miss or an unreached phase leaves none
        held = sorted(n for n in (e.get("phase") for e in ret.get("phases") or [] if isinstance(e, dict)) if n in PHASES)
        if held != sorted(exp["entry_phases"]):
            out.append(f"entry: the result holds entries for {held}, want {sorted(exp['entry_phases'])}")
    out += none_problems(res, exp.get("none", []))
    if "after_probes" in exp:
        start = spec_box_end(calls) + 5
        nxt = next((c for c in calls[start:] if c["tg"]), None)
        label = tg_label(last_tg(nxt)) if nxt else None
        if label != exp["after_probes"]:
            out.append(f"after_probes: the truth call after the four probes is {label}, want {exp['after_probes']}")
    if "child" in exp:
        out += child_problems(res, exp["child"], ctx)
    if "adopt" in exp:
        out += adopt_problems(res, exp["adopt"], ctx)
    if "drives" in exp:
        out += drive_problems(res, exp["drives"])
    if "last_tg" in exp:
        tgc = [c for c in calls if c["tg"]]
        label = tg_label(last_tg(tgc[-1])) if tgc else None
        if label != exp["last_tg"]:
            out.append(f"last_tg: the last truth call is {label}, want {exp['last_tg']} (no later TG line)")
    if exp.get("shell_split"):
        out += quote_problems(res, ctx)
    if exp.get("child_error_string"):  # a throw with no message text still reads as a throw: a string, never null
        if not isinstance(ret.get("child_error"), str):
            out.append(f"child_error: {short(ret.get('child_error'))} after a throw, want a string")
    if exp.get("child_error_cut"):
        cut = ctx["throw_msg"][:CUT]
        if "child_error" not in ret:
            out.append("child_error: key missing")
        elif ret["child_error"] != cut:
            got = ret["child_error"]
            out.append(f"child_error: {short(got, 120)} ({len(got) if isinstance(got, str) else '-'} chars), "
                       f"want E's first {CUT} characters ({len(cut)} chars)")
    return out


# ---- null-oracle (claims 0.4, R17): one expected value made wrong must fail on a record that holds --------------
STOP_CYCLE = (None, "claim", "test", "review", "handoff", "spec", "dashboard-match")


def wrong_oracle(exp, ctx):
    """(expectation, context) with one value made wrong, or None when no value applies."""
    e, c = copy.deepcopy(exp), dict(ctx)
    if "same_as_base" in e:
        base = copy.deepcopy(ctx["base"])
        if base["calls"]:
            base["calls"][0]["prompt"] += " (null-oracle)"
        else:
            base["returned"] = {"null-oracle": True}
        c["base"] = base
        return e, c
    if "throws" in e:
        e["throws"] = not e["throws"]
        return e, c
    if "stopped_at" in e.get("result", {}):
        e["result"]["stopped_at"] = next(s for s in STOP_CYCLE if s != e["result"]["stopped_at"])
        return e, c
    if "child" in e:
        e["child"]["resume"] = not e["child"]["resume"]
        return e, c
    for k, wrong in (("after_probes", "adopt"), ("last_tg", "probe:nowhere")):
        if k in e:
            e[k] = wrong
            return e, c
    if "adopt" in e:
        e["adopt"]["post_throw"] = not e["adopt"]["post_throw"]
        return e, c
    return None


# ---- one row: the claim on the real workflow, then the self-checks ----------------------------------------------
def evaluate(stub, row, text, base_for):
    """Run every variant of the row (and its pair) on `text`: [(label, record, expect, context)]."""
    out = []
    for label, sub in runs_of(row):
        res, ctx = stub.run(sub, text)
        if "same_as_base" in sub["expect"]:
            ctx["base"] = base_for(label, sub)
        out.append((label, res, sub["expect"], ctx))
    return out


def check_row(tmp_path, fix, name):
    data = fixture(fix)
    assert set(data) == {"claim", "why", "rows", "mutants"}, f"{fix}: keys {sorted(data)}"
    names = [r["name"] for r in data["rows"]]
    assert len(names) == len(set(names)), f"{fix}: row names repeat: {names}"
    for m in data["mutants"]:
        assert set(m) == MUTANT_FIELDS, f"mutant {m.get('name')}: fields {sorted(m)}"
        assert m["rows"] and set(m["rows"]) <= set(names), f"mutant {m['name']}: rows {m['rows']} (each must name a row)"
    row = next(r for r in data["rows"] if r["name"] == name)
    killers = [m for m in data["mutants"] if name in m["rows"]]
    stub = Stub(tmp_path)
    self_fail = [] if killers else [f"fixture: no mutant names row {name} (R6: every row needs a known-bad)"]
    cache = {}

    def base_on(text, key):
        def base_for(label, sub):
            if (key, label) not in cache:
                cache[(key, label)] = stub.run(sub, text)[0]
            return cache[(key, label)]
        return base_for

    needs_base = any("same_as_base" in sub["expect"] for _, sub in runs_of(row))
    real = evaluate(stub, row, read_text(WORKFLOW), base_on(base_text(), "git") if needs_base else None)
    sample_base = base_on(WF_SAMPLE_R9, "r9")
    sample = evaluate(stub, row, WF_SAMPLE_TRUTH, sample_base)
    for label, res, exp, ctx in sample:
        p = problems(res, exp, ctx)
        if p:
            self_fail.append(f"SELF-CHECK sample, {label}: {p}")
        if label == "pair":
            continue
        wrong = wrong_oracle(exp, ctx)
        if wrong is None:
            self_fail.append(f"SELF-CHECK null-oracle, {label}: no expected value to make wrong")
        elif not problems(res, *wrong):
            self_fail.append(f"SELF-CHECK null-oracle, {label}: a wrong expected value still passes")
    for m in killers:
        try:
            planted = plant(WF_SAMPLE_TRUTH, m)
        except AssertionError as e:  # a stale or ambiguous anchor is a self-check line, never a reason to hide the claim's lines
            self_fail.append(f"SELF-CHECK mutant {m['name']}: {e}")
            continue
        runs = evaluate(stub, row, planted, sample_base)
        if any(res["threw_name"] == "ParseError" for _, res, _, _ in runs):
            self_fail.append(f"SELF-CHECK mutant {m['name']}: does not parse, so it cannot count as a kill")
            continue
        got = [f"{label}: {p}" for label, res, exp, ctx in runs for p in problems(res, exp, ctx)]
        if not any(m["problem_contains"] in p for p in got):
            self_fail.append(f"SELF-CHECK mutant {m['name']} survives row {name}: no problem holds "
                             f"{m['problem_contains']!r} (got {got[:3]})")
    claim_fail = [f"{label}: {p}" for label, res, exp, ctx in real for p in problems(res, exp, ctx)]
    assert not claim_fail and not self_fail, "\n".join(
        [f"{data['claim']} row {row['row']} ({name}) on the workflow:"] + claim_fail
        + (["self-checks:"] + self_fail if self_fail else []))


def row_names(fix):
    return [r["name"] for r in fixture(fix)["rows"]]


# ---- the tests ---------------------------------------------------------------------------------------------------
@pytest.mark.parametrize("name", row_names(FIX_21))
def test_C_TRUTH_21_without_truth_the_run_is_the_base_run(tmp_path, name):
    """@claim C-TRUTH-21 · rows 21a to 21g. With no `truth` key the record (calls in order: prompt, label, model,
    effort, schema keys; returned; throw) equals the record of the base text read by `git show`, with no workflow()
    call and no TG line. Each row is paired with 22a (`truth: []` throws before any agent), the half that needs the
    build, so the test is red today although the no-truth half holds."""
    check_row(tmp_path, FIX_21, name)


@pytest.mark.parametrize("name", row_names(FIX_22))
def test_C_TRUTH_22_a_bad_truth_arg_throws_before_any_agent(tmp_path, name):
    """@claim C-TRUTH-22 · rows 22a to 22g. A bad `truth` arg: a deliberate throw (threw_name none of the engine
    faults) with zero agent and zero workflow() calls. The no-throw row (22c, author_models given) is paired with a
    throwing one; the absolute spec without truth (22d) is compared with the base run and paired with its throw."""
    check_row(tmp_path, FIX_22, name)


@pytest.mark.parametrize("name", row_names(FIX_23))
def test_C_TRUTH_23_step1_four_resume_probes_first(tmp_path, name):
    """@claim C-TRUTH-23 · rows 23a to 23i. After the dashboard phase the next four calls are the four resume probes;
    four hits end the run with stopped_at null and no plan, adopt, child or checker drive; inputs_missing and
    map_invalid are misses; any other exit 2 or a void answer stops at that phase after all four probes, the first in
    phase order when two stop (23g), the hits before it keeping their entries and the hits after it none (23h);
    test_command reaches its lines as one shell word, whatever it holds (23i)."""
    check_row(tmp_path, FIX_23, name)


@pytest.mark.parametrize("name", row_names(FIX_25))
def test_C_TRUTH_25_one_child_call_with_the_spec_arguments(tmp_path, name):
    """@claim C-TRUTH-25 · rows 25a to 25i. After a valid plan answer: exactly one workflow('truth-telling-loop', A),
    A built from truth, args and the plan answer; the three resume keys iff the claim probe hit, a later probe missed
    and claims_model is not null; a path spelt oddly in truth (or args.spec, args.design, args.repo) reaches every line,
    the adopt line too, as given, each design doc of a list too (25i)."""
    check_row(tmp_path, FIX_25, name)


@pytest.mark.parametrize("name", row_names(FIX_27))
def test_C_TRUTH_27_step6_adopt_then_four_checker_rows(tmp_path, name):
    """@claim C-TRUTH-27 · rows 27a to 27i. After the child returns: one adopt line with the step-5 flags, then the
    checker-mode drives in order; the first non-zero or void answer ends the run with no later TG line (a non-zero exit with status pass, or exit 1 or 2 beside ok true, skipped true or both, at every phase too, 27b: exit alone decides, whatever ok, skipped, status or error read, alone or together, exits 1, 2, 3 and -1); a void or
    failed plan or adopt stops at claim; the workflow never throws after its first agent call; no drive line holds --timeout, and none --id-pattern
    unless truth gives one (27i)."""
    check_row(tmp_path, FIX_27, name)


@pytest.mark.parametrize("name", row_names(FIX_28))
def test_C_TRUTH_28_a_child_throw_is_caught_and_fails_closed(tmp_path, name):
    """@claim C-TRUTH-28 · rows 28a to 28m. A child throw E: child_ran true, child_error = E's first 2000 characters,
    the facts hash read from E's tail before the cut (else none), adopt with --allow-missing --facts --facts-sha,
    then the checker drives; four passes still stop at handoff; the workflow never throws. A throw with an empty or
    no message is a throw too (28i), only a lower-case hex tail is a digest (28d), and the post-throw adopt and the
    drive lines after it name facts_path and every other path as the run got it, never respelt, with or without a facts
    tail (28j, 28k, 28l); the adopt line's --protect count and every program word read the same there. A failing
    checker after a throw ends the run at its phase, whatever ok, skipped, status or error read (28m)."""
    check_row(tmp_path, FIX_28, name)
