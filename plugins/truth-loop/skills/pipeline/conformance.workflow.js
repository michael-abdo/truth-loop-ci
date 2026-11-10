export const meta = {
  name: 'pipeline-conformance',
  description: 'Audit the truth-loop plugin against every box, loop and invariant in PIPELINE.md; refute on a different model; record CONFORMANCE.md + ledger gate rows',
  phases: [
    { title: 'Audit', detail: 'seven read-only auditors, one per group of pipeline boxes (incl. test infra)' },
    { title: 'Refute', detail: 'a different-model skeptic per group tries to knock down every done/partial', model: 'opus' },
    { title: 'Record', detail: 'CONFORMANCE.md, ledger gate rows, worktree commit (never push)' },
  ],
}

const P = args.plugin
const DATE = args.date

const GROUPS = [
  { key: 'A-intake-design', items: [
    ['BOX-01', 'Stakeholders · MCPs (Read)', 'output: what stakeholders said + what the systems show (read-only MCP pulls, hash-pinned); gate: captured, sources named; checker: Mike'],
    ['BOX-02', 'Mike · Process · Research', 'output: decision record; gate: human-confirmed; checker: Mike'],
    ['BOX-03', 'Design Docs', 'output: design elements with ids, each citing a decision; gate: Sign-off from stakeholders + M1 element cites a decision; checker: ledger signoff + trail lint'],
    ['LOOP-RED', 'Sign-off from stakeholders (Design Docs → Stakeholders)', 'the design answers what stakeholders asked; run by stakeholders; recorded as ledger signoff rows'],
  ]},
  { key: 'B-spec', items: [
    ['BOX-04', 'Agents · Spec', 'output: spec with requirement ids, non-goals, open questions, one human-verifiable pass/fail per element; gates: Validate formulas match current dashboards, I2 different-model spec inspection, M1 every element reaches a requirement; checkers: dashboard_match.py, spec_check.py, spec inspection'],
    ['LOOP-GREEN', 'Validate formulas match current dashboards (Spec → Stakeholders / MCPs Read)', 'spec formulas reproduce today\'s dashboard numbers, read by MCP and pinned by hash; run by agents via read-only MCPs'],
  ]},
  { key: 'C-claim-test', items: [
    ['BOX-05', 'Agents · Claim', 'output: claims file hash-pinned to the spec; gate: M1 every requirement ↔ ≥1 claim; checker: claims_check --spec'],
    ['BOX-06', 'Agents · Test', 'output: failing tests, known-bad fixtures, handoff JSON; gates: I3, M1 claim ↔ test, I2 different-model review; checker: claims_check + review'],
    ['INV-I3', 'I3 Red', 'every claim owns a known-bad fixture that turns its test red'],
  ]},
  { key: 'D-build-codebase', items: [
    ['BOX-07', 'Agents · Build', 'output: code in a worktree; gate: I2 spec, rules, tests lenses find no blocker (tests lens checks test-gaming); checker: lenses'],
    ['BOX-08', 'Codebase', 'output: merged commit + ledger gate row; gate: I4 fresh run, locked tests + fixtures unchanged, every handoff id green; checker: check_handoff + the repo\'s ship-test command'],
    ['INV-I2', 'I2 Inspect', 'no artifact moves to the next box until an agent that did not author it, on a different model, inspects it against that box\'s checklist and every finding closes; covers spec, claims, tests, code'],
    ['INV-I4', 'I4 Gate', 'before merge a fresh run re-hashes the locked tests AND fixtures and turns every handoff test id green; no merge without it'],
  ]},
  { key: 'E-staging-demo', items: [
    ['BOX-09', 'Staging', 'output: deployed build; gate: Openclaw validate UI, every pass/fail check from Spec passes on the real UI; checker: openclaw run'],
    ['BOX-10', 'Mike Test', 'output: Mike\'s pass/fail run; gate: the same checks by hand; checker: Mike'],
    ['BOX-11', 'Demo to stakeholders', 'output: sign-off against the decision; gate: V5 stakeholders say yes or the element goes back to Design Docs; checker: ledger signoff'],
    ['BOX-12', '(loop) status pills', 'verified (Codebase gate) / validated (Demo sign-off); gate: M1 pill = latest result, generated, never hand-edited; checker: ledger pills'],
    ['LOOP-PURPLE', 'Openclaw validate UI (Staging → Spec)', 'the human-verifiable pass/fail written at Spec holds on the real UI; run by openclaw, then Mike Test'],
    ['INV-V5', 'V5 Validate', 'every design element names its human-verifiable pass/fail (who confirms, how); runs three times: Design Docs sign-off, openclaw on Staging, Demo; pill shows verified and validated'],
  ]},
  { key: 'F-trail-ledger', items: [
    ['INV-M1', 'M1 Trail', 'every design element ↔ requirement ↔ claim ↔ test ↔ shipped commit, both directions, each link pinned to its upstream hash; pills from test results never hand edits'],
    ['LEDGER', 'The ledger makes the pipeline resumable', '.truth/ledger.db + ledger.jsonl; resume skips a box only when its latest gate passed on the exact bytes on disk; upstream change re-runs below; open findings block resume; pills/orphans derive; empty trail = unknown; claims C-LEDGER-01..06 with tests and fixtures'],
    ['RULE', 'The rule', 'each box ends with one gate, one script or one inspection; a red gate blocks the next box; humans sign at Design Docs, Mike Test, Demo'],
    ['RULE-AGNOSTIC', 'Project-agnostic plugin', 'the plugin, its PIPELINE.md and the public page name no company, repo, cloud account or test command; checker skills/pipeline/scripts/agnostic_check.py --root <plugin> --deny <list kept outside the plugin> exits 1 on any hit and 2 when nothing gets checked; claims C-AGN-01..03 (docs/specs/agnostic-claims.md) with tests and known-bad fixtures'],
  ]},
  { key: 'G-infra', items: [
    ['INFRA-01', 'Config: where gates run', '.truth/pipeline.toml (schema truth-pipeline-config/1; example docs/pipeline-config.example.toml) names a runner per gate per tier; pipeline_config.py exits 1 on an unknown key, a gate naming an unknown runner, a tier-A gate on a runner without passing infra:<runner> gate rows on the current infra hash, or real data on a hosted runner'],
    ['INFRA-02', 'Runner proof rows', 'each canary result = a ledger gate row, stage infra:<runner>, inputs = the runner files (workflow, shard plan, merge script, terraform, allow-list, AMI id); an infra edit changes the hash and resume re-runs the proof; a green from a runner with a stale or missing proof row = red'],
    ['INFRA-03', 'Sharded I4', 'on a sharded runner the Codebase gate is the merge check: every shard present (SHARD_MISSING), every handoff id green across the merge (COVERAGE_GAP, EMPTY_SAMPLE), ids and statuses equal to the serial anchor (equality record); a label without an equality record reads advisory, never PASS; one shard green means nothing; ENV = red + one clean full re-run'],
    ['INFRA-04', 'Infra is a product', 'an infra plan enters at Agents · Spec with requirement ids and one default-FAIL proof per element; canaries = its known-bad fixtures (I3); workflow/terraform text = its build; the proof run = its Codebase gate; synthetic bring-up = Staging; admin read-back = Mike Test; written approval + first real row = Demo, recorded as ledger signoff rows'],
  ]},
]

const STATUS = { type: 'string', enum: ['done', 'partial', 'missing'] }
const AUDIT = { type: 'object', properties: { items: { type: 'array', items: { type: 'object', properties: {
  id: { type: 'string' }, status: STATUS,
  evidence: { type: 'array', items: { type: 'string' }, description: 'file:line or command + exit code, from disk only' },
  gap: { type: 'string', description: 'what the plugin lacks for done; empty string when done' },
  build_step: { type: 'integer', description: 'PIPELINE.md build-order step (1-9) that closes the gap, 0 when none' },
}, required: ['id', 'status', 'evidence', 'gap', 'build_step'] } } }, required: ['items'] }

const VERDICT = { type: 'object', properties: { items: { type: 'array', items: { type: 'object', properties: {
  id: { type: 'string' }, upheld: { type: 'boolean' }, status_after: STATUS, reason: { type: 'string' },
}, required: ['id', 'upheld', 'status_after', 'reason'] } } }, required: ['items'] }

const RULES = `Read-only: no edits, no git writes, no push, no network. Plugin folder: ${P} (branch truth-loop/v2). Source of truth: ${P}/PIPELINE.md, read it first. You may run pytest and the plugin's python scripts with -I; quote exit codes. Grading rule: "done" = a checker exists on disk AND it blocks the next box (non-zero exit, workflow phase gating, or a skill step that refuses to continue), with file:line proof. "partial" = something exists but does not block, or covers only part of the item's text. "missing" = nothing on disk. A doc sentence or a TODO never counts as evidence. Items owned by a human (checker: Mike) count as done only if the plugin records the human verdict somewhere (ledger signoff/gate row or a workflow pause); otherwise partial with the gap "no record of the human step". Wording rule: never quote a deny-list entry, a project, repo, account, person, database or test-command name verbatim; describe it in generic words. The agnostic check scans CONFORMANCE.md and the ledger, so a quoted word turns the plugin red.`

const auditPrompt = (g, retry) => `${RULES}

Audit group ${g.key}. For each item below, say whether the plugin follows it today.
${g.items.map(([id, title, text]) => `- ${id} · ${title}: ${text}`).join('\n')}

Look in: PIPELINE.md, README.md, skills/*/SKILL.md, skills/*/*.workflow.js, skills/*/scripts/*.py, docs/specs/*, docs/*.toml, fixtures/known-bad/*. Return one entry per item id, nothing else.${g.items.some(([id]) => id === 'RULE-AGNOSTIC') ? (args.deny ? `\n\nFor RULE-AGNOSTIC run exactly: python3 -I ${P}/skills/pipeline/scripts/agnostic_check.py --root ${P} --deny ${args.deny} — quote the exit code and counts; exit 0 with files_scanned > 0 = the checker passes, exit 1 = hits (list them), exit 2 = nothing checked.` : `\n\nRULE-AGNOSTIC: this run passed no deny list (args.deny), so the checker cannot run; grade it partial at best with the gap "no deny list passed to the conformance run".`) : ''}${retry ? `\n\nRETRY: the first auditor returned an empty items list. An empty list is never a valid answer: every item id above (${g.items.map(i => i[0]).join(', ')}) needs one entry, graded missing with the search commands you ran as evidence when nothing exists.` : ''}`

// an auditor that returns no entry for an item is a loop defect, not a grade: retry once before defaulting to "missing"
const complete = (g, a) => a && Array.isArray(a.items) && g.items.every(([id]) => a.items.some(i => i.id === id))

const results = await pipeline(GROUPS,
  g => agent(auditPrompt(g, false), { label: `audit:${g.key}`, phase: 'Audit', schema: AUDIT })
    .then(a => complete(g, a) ? a : (log(`${g.key}: auditor returned ${a && a.items ? a.items.length : 0} of ${g.items.length} entries, retrying once`),
      agent(auditPrompt(g, true), { label: `audit-retry:${g.key}`, phase: 'Audit', schema: AUDIT }))),
  (audit, g) => {
    if (!audit) return null
    const contested = audit.items.filter(i => i.status !== 'missing')
    if (!contested.length) { log(`${g.key}: nothing claimed done/partial, skip refute`); return { g, audit, verdict: { items: [] } } }
    return agent(`${RULES}

You did NOT write this audit. Refute it. Default to upheld=false when uncertain. For each item open the cited evidence yourself and ask: does the checker actually block the next box, or does it merely exist? Does it cover the WHOLE item text? Give status_after = the grade the evidence truly supports.
${contested.map(i => `- ${i.id}: claimed ${i.status}; evidence ${JSON.stringify(i.evidence)}; gap "${i.gap}"`).join('\n')}`,
      { label: `refute:${g.key}`, phase: 'Refute', schema: VERDICT, model: 'opus' }).then(verdict => ({ g, audit, verdict }))
  },
)

const final = []
for (const r of results.filter(Boolean)) {
  for (const [id, title] of r.g.items) {
    const a = r.audit.items.find(i => i.id === id) || { status: 'missing', evidence: [], gap: 'auditor returned no entry', build_step: 0 }
    const v = (r.verdict && r.verdict.items || []).find(i => i.id === id)
    const status = v && !v.upheld ? v.status_after : a.status
    final.push({ id, title, group: r.g.key, status, evidence: a.evidence, gap: a.gap, build_step: a.build_step, refuter: v ? (v.upheld ? 'upheld' : `downgraded: ${v.reason}`) : 'not contested' })
  }
}
const count = s => final.filter(i => i.status === s).length
log(`conformance: ${count('done')} done · ${count('partial')} partial · ${count('missing')} missing of ${final.length}`)

phase('Record')
const record = await agent(`Plugin folder: ${P} (git worktree, branch truth-loop/v2). Date: ${DATE}. Write the conformance record from this JSON (verdicts already final, do not regrade):
${JSON.stringify(final)}

Do exactly this:
1. Write ${P}/CONFORMANCE.md: header "# Pipeline conformance — ${DATE}", one line saying this file is generated by the conformance loop (skills/pipeline/conformance.workflow.js) against PIPELINE.md and the page ${args.artifact}, a totals line (done/partial/missing), then one table with columns Item · Status · Evidence · Gap · Build step · Refuter, ordered by PIPELINE.md order (BOX-01..12, LOOP-*, INV-*, LEDGER, RULE, INFRA-01..04). Status cells: ✅ done · 🟡 partial · 🔴 missing. Then a short "Next" list: the distinct build_step numbers that close gaps, lowest first, each with the items it closes.
2. Ledger rows: run \`python3 -I ${P}/skills/pipeline/scripts/ledger.py --repo ${P} init\` then read \`--help\` for the gate subcommand and write one gate row per item: slug pipeline-conformance, stage = the item id, checker = conformance-loop, status pass for done and fail otherwise, inputs = PIPELINE.md plus the evidence files that exist (paths relative to ${P}), report = the gap text, model = the auditing model name if the CLI takes one. Then run \`ledger.py --repo ${P} --slug pipeline-conformance log\` and quote its last 3 lines.
3. Gate before committing: run \`python3 -I ${P}/skills/pipeline/scripts/agnostic_check.py --root ${P} --deny ${args.deny || "<none passed: skip this gate and say so>"}\`. Exit 1 = a hit: rewrite the quoted word in CONFORMANCE.md AND in the matching ledger row report (edit the jsonl line, then \`ledger.py --repo ${P} rebuild\`) into generic words, re-run until exit 0. Then run \`python3 -I -m pytest -q ${P}/skills\` and require exit 0. Quote both exit codes.
4. Commit in ${P} only: \`git add CONFORMANCE.md .truth\` then commit with message "conformance: loop run against PIPELINE.md (${DATE}, ${final.length} items)" and the trailer line "Claude-Session: ${args.session}". Never push. Never amend. Never touch main. If the pre-commit hook or a guard refuses, stop and report the exact text.
Return: the commit sha, the totals line, the ledger log lines, and any refusal text.`, { label: 'record', phase: 'Record' })

return { totals: { done: count('done'), partial: count('partial'), missing: count('missing'), total: final.length }, items: final, record }