# Product Development Pipeline — stakeholders → codebase → demo

**This file = the one source of truth for the pipeline.** Project docs link here; they never copy it.
Owner: Mike. Source sketch: Mike's "Master" board, 2026-11-09 13:45. Status: v2 build, branch
`truth-loop/v2`. **Truth-Telling** (v1, `main`, installed, runs Thursday 2026-11-12) covers the
Claim → Test → Build → Codebase boxes; the plugin takes this name at merge.

## The pipeline

```mermaid
flowchart LR
  SH["Stakeholders<br/>MCPs (Read)<br/>• sources pulled in"]
  MK["Mike<br/>• Owner revision loop<br/>• Process<br/>• Research"]
  DD["Design Docs<br/>• L3 intents<br/>• tagged pictures"]
  SP["Agents<br/>• Spec<br/>• Define human-verifiable pass/fail"]
  CL["Agents<br/>• Claim"]
  TS["Agents<br/>• Test"]
  BD["Agents<br/>• Build"]
  CB["Codebase"]
  ST["Staging"]
  MT["Mike Test"]
  DM["Demo to stakeholders"]

  SH --> MK --> DD --> SP --> CL --> TS --> BD --> CB --> ST --> MT --> DM

  DD -. "Sign-off from stakeholders" .-> SH
  SP -. "Validate formulas match current dashboards" .-> SH
  ST -. "Openclaw validate UI" .-> SP

  linkStyle 10 stroke:#d9534f,stroke-width:2px,color:#d9534f
  linkStyle 11 stroke:#3cb371,stroke-width:2px,color:#3cb371
  linkStyle 12 stroke:#9b59b6,stroke-width:2px,color:#9b59b6
```

Three validation loops, each closing back to an earlier box:

| Loop | From → to | What it checks | Who runs it |
|---|---|---|---|
| 🔴 Sign-off from stakeholders | Design Docs → Stakeholders | the design answers what stakeholders asked; a "no" goes back to the owner revision loop | stakeholders, inside the `design-docs` skill |
| 🟢 Validate formulas match current dashboards | Spec → Stakeholders / MCPs (Read) | the spec's formulas reproduce today's dashboard numbers, read by MCP and pinned by hash | agents, via read-only MCPs |
| 🟣 Openclaw validate UI | Staging → Spec | the human-verifiable pass/fail written at Spec holds on the real UI | openclaw, then Mike Test |

## The first three boxes are one skill: `design-docs`

Stakeholders → Owner → Design Docs belong to one standalone skill, `design-docs` (design draft:
`docs/design/design-docs-skill-design.md`; ids E-DDS-NN, not final). It walks the owner and each
stakeholder through the COS layers: L1 Value, L2 Concern ("What if X?", source named), L2.5
Dimensions, L3 Intent. It pulls existing sources read-only (MCPs, existing systems, conversation
transcripts). It runs the owner's revision loop until the owner has a conceptual understanding, then the
stakeholder review loop (a "no" goes back to revision), and ends at sign-off. When the owner's values
and a stakeholder's values conflict, the skill puts both on an open list; nobody resolves it silently.

Its output = signed design docs whose elements are the L3 intents, plus the tagged pictures
(`docs/design/build-dashboard.html`, with `data-phase`, `data-element` and `data-ring` tags) set by
the signed build dashboard design (`docs/design/build-dashboard-design.md`, revision 8). That output
is exactly the Design Docs input the pipeline already expects, and the same pictures track build
status through the whole build. From the L3 check on, the rest of the pipeline takes over: design inspection, spec
Pass/fail and claims, spec check and inspection, tests and review, build, lenses, fixer, staging and
the demo "yes".

| COS layer | Pipeline phase | Owned by |
|---|---|---|
| L1 Value | Stakeholders + MCPs: sources pulled in | design-docs skill |
| L2 Concern | Owner revision loop | design-docs skill |
| L2.5 Dimensions | Owner revision loop | design-docs skill |
| L3 Intent | Design Docs elements + stakeholder sign-off + tagged pictures | design-docs skill → hands off |
| L3 check | Design inspection | pipeline |
| L4 Failure | Spec Pass/fail + claims | pipeline |
| L4.5 Formal | Spec check + spec inspection | pipeline |
| L5 QA test | Tests (fail first) + review | pipeline |
| L6 Update set | Build | pipeline |
| L6.5 Validation | 3 lenses + fixer, staging, demo yes | pipeline |

(L4 Failure = NOT intent. L4.5 = one reading of the spec.)

## The rule
Each box ends with one gate: one script or one inspection. A red gate blocks the next box.
Humans sign where intent enters or leaves: Design Docs (the owner's revision loop, then each
stakeholder's sign-off, both inside the `design-docs` skill), Mike Test, Demo.

## The five invariants
Keep an invariant only if its failure, with all others holding, lets a wrong result ship.
27 candidates reduced to these.

| ID | Invariant (one checker each) | Status |
|---|---|---|
| **M1 Trail** | Every design element ↔ requirement ↔ claim ↔ test ↔ shipped commit, in both directions, each link pinned to its upstream hash. Status pills come from test results, never from hand edits. | 🟡 `claims_check` covers claim↔test; ledger `orphans` walks the rest. The `trail` phase closes the rest (design 2026-12-10). |
| **I2 Inspect** | No artifact moves to the next box until an agent that did not author it, on a different model, inspects it against that box's checklist and every blocking finding closes. Blocking = a contradiction (two rules, or a rule and its design, that cannot both hold), a fail-open gap (a rule that lets a gate pass, skip or record a verdict it should not), an untestable requirement, a missing id, Pass/fail line or default, or a project name. Every other finding (wording, an undefined term, an edge case) is non-blocking: the author fixes it or logs it as an open question with a default before the next box (severity rule, Mike 2026-11-12). Covers spec, claims, tests and code. | ✅ Spec too: `gate_phase.py --stage <st>-inspection --inspection --model M --independent-of A` records it; `pipeline.workflow.js` runs it; 13 reports in `docs/inspections/` (closed 2026-12-13). |
| **I3 Red** | Every claim owns a known-bad fixture that turns its test red. | ✅ |
| **I4 Gate** | Before merge, a fresh run re-hashes the locked tests and fixtures and turns every handoff test id green. No merge without it. | 🟡 Tests + claims map hashed; since 2026-11-14 a version-2 handoff also locks its claim ids' known-bad fixtures (build step 4). Since 2026-11-14 the execute loop also anchors the committed handoff before any builder call (merge `5892809`): any byte change to it, a rewrite to version 1 included, fails the unit; a version-1 handoff runs only with `legacy_handoff: true`. Closed 2026-12-13: `codebase_gate.py` (proof_read → rehash → commit → run) is the merge gate run, and every v2 land passes `ff_gate_junit` on hosted CI first (last: run 49195364115, 17,758 tests, 0 problems). |
| **V5 Validate** | Every design element names its human-verifiable pass/fail: who confirms and how. It runs three times: stakeholders sign the Design Docs, openclaw runs it on Staging, stakeholders say yes at the Demo. A pill shows *verified* (tests green) and *validated* (stakeholders said yes). Verification proves we built it right; validation proves we built the right thing. | 🆕 ledger `signoff` rows exist; stages pending. |

## The layer knob (scale gates by risk, like DAL / ASIL)
The gates cost time. Apply them in proportion to what a wrong number costs. A project maps its own
layers onto these tiers in its own repo (`[project].tiers` in `.truth/pipeline.toml`); the plugin
names no project.

| Tier | Holds | Gates |
|---|---|---|
| A | PII, money, the numbers people quote | all five |
| B | plumbing: collection, cleaning, matching | all but V5 (stakeholders validate the numbers downstream, not the plumbing) |
| C | surfaces: interfaces, activation | skip the spec inspection (I2 on spec); keep I2 on code, I3, I4, M1 |

A layer may move up the table, never down, without a decision record.

The five cover test infra too, with no sixth: canaries = I3 for the runner; proof rows on the
current infra hash = I4; a different model reviews the workflow / terraform diff = I2; runner ↔
proof ↔ gate rows linked = M1; the admin read-back and the written approval = V5.

## Stage by stage

| Box | Output artifact | Gate before the next box | Checker |
|---|---|---|---|
| Stakeholders · MCPs (Read) | what stakeholders said + what the systems show (read-only MCP pulls, hash-pinned); L1 Value, pulled in by the `design-docs` skill | captured, sources named | Mike |
| Mike · Process · Research | decision record from the owner's revision loop (L2 Concern, L2.5 Dimensions), run until the owner has a conceptual understanding; conflicting values stay on an open list | human-confirmed | Mike |
| Design Docs | design elements with ids (the L3 intents, each citing a decision) + the tagged pictures, written by the `design-docs` skill | 🔴 **Sign-off from stakeholders** (a "no" goes back to the owner revision loop) · M1: element cites a decision | ledger `signoff` + trail lint |
| Agents · Spec | spec: requirements with ids, non-goals, open questions, **human-verifiable pass/fail per element** | 🟢 **Validate formulas match current dashboards** · I2: a different model inspects the spec · M1: every element reaches a requirement | `dashboard_match.py` ✅ + `spec_check.py` ✅ + spec inspection ✅ (closed 2026-12-13) |
| Agents · Claim | claims file, hash-pinned to the spec | M1: every requirement ↔ ≥1 claim | `claims_check --spec` (built 2026-11-13; the truth loop runs it when a round passes `spec_path`; no pipeline phase calls it until step 7) |
| Agents · Test | failing tests, known-bad fixtures, handoff JSON | I3 · M1: claim ↔ test · I2: different-model review | `claims_check` + review ✅ |
| Agents · Build | code in a worktree | I2: spec, rules, tests lenses find no blocker (tests lens checks test-gaming) | lenses ✅ |
| Codebase | merged commit + ledger `gate` row | I4: fresh run, locked tests + fixtures unchanged, every handoff id green, **on the runner `.truth/pipeline.toml` names for the tier** (sharded: the merge check, never one shard) | `check_handoff` + the repo's ship-test command ✅ on a proven runner ✅ (hosted CI + `ff_gate_junit`, closed 2026-12-13) |
| Staging | deployed build, on the environment the config names | 🟣 **Openclaw validate UI**: every pass/fail check from Spec passes on the real UI | `stage` skill ✅ (`stage_kit.py`, `openclaw_fixture.py`, record + replay; closed 2026-12-13) |
| Mike Test | Mike's pass/fail run | the same checks, by hand | Mike |
| Demo to stakeholders | sign-off against the decision | V5: stakeholders say yes, or the element goes back to Design Docs | ledger `signoff` |
| (loop) | status pills: *verified* (Codebase gate) / *validated* (Demo sign-off) | M1: pill = latest result, generated, never hand-edited | ledger `pills` |

Across every gate the trail lint walks element → requirement → claim → test → commit in both
directions. Any orphan or stale hash = red.

## Spec vs claim vs test (why three artifacts)
- **Spec** = the blueprint: what, where, how, for the builder. Changes when the design changes.
- **Claim** = one always/never sentence that can fail, like a building code line. Outlives refactors.
- **Test** = the inspector's tape measure for one claim. **Known-bad fixture** = a stair built wrong
  on purpose, proving the tape can say no.
- **Human-verifiable pass/fail** = the check a stakeholder can run in ten seconds on the real UI.

## The build packet (what the builder receives)

| Part | From | Serves |
|---|---|---|
| spec section + requirement ids + pass/fail checks | Agents · Spec | I2, M1, V5 |
| locked tests + fixtures, hashes | Agents · Test | I4, I3 |
| unit: files allowed, test ids to turn green | orchestrator | I4 |
| rules file (short, human-written) | builders repo | I2 rules lens |

## Test lanes (big claim sets)
One test author on a big claims file reads the same huge files over and over and stalls.
The fix splits the work, not the test run (a full suite run takes minutes; authoring took hours).
- **Lanes:** `test_units` = groups of claim ids, each with its own new test file. Authors run in parallel, each in its own worktree.
- **Merge:** one agent merges the lane branches, then runs the unit test files once.
- **Review:** one reviewer per lane, on a different model from the authors, then one review merge.
- **Read rule:** never read more than 40 KB in one call; grep for line numbers, then read that slice; commit early.
- **Models:** `author_models` picks the author order; `review_model` keeps the reviewer on a different model when one model runs out.
- **Spec gate (M1):** a round that passes `spec_path` (its `*-spec.md`) runs `claims_check --spec` on the reviewed tree and writes no handoff on any finding.
- **Second judge (R18):** the recheck model re-judges every planted fault the review keeps green; a survivor stops the round with its kill row.
- **Re-check:** a reviewer may add claim entries and write their tests in the same pass, which makes one model the author of both. So when review changed the claims doc, a model that is neither the reviewer nor the test author checks only those changes against the spec. A contradiction stops the handoff; an invented rule goes to the owner; a test that cannot say NO turns `independence_ok` false.

## Where gates run: test infra (`<repo>/.truth/pipeline.toml`)

The pipeline owns two things about tests: the tests, and the machines that run them in parallel.
A gate's green counts only when the config names the runner for that gate and tier, and the
runner has proved itself. Schema `truth-pipeline-config/1`, example
`docs/pipeline-config.example.toml`, checker `pipeline_config.py` (build step 5). A project's filled
config lives in its own repo at `.truth/pipeline.toml`, every value citing that project's CI design
doc. The plugin stays project-agnostic: it names no company, repo, cloud account or test command.
Checker: `skills/pipeline/scripts/agnostic_check.py --root <plugin> --deny <list>` (claims C-AGN-01…03);
the deny list names the forbidden words, so it lives outside the plugin, in the user's own config.

| Runner kind | Data | Proves itself by (each = a ledger `gate` row, stage `infra:<runner>`) | Typical shape |
|---|---|---|---|
| `local` | synthetic | nothing; its green stays advisory for tier A | a developer's machine, the project's test command |
| `ci-hosted` | synthetic only | lint: 0 `secrets.`, every action SHA-pinned · a red canary turns the check red · a killed shard → `SHARD_MISSING` · a dropped test → `COVERAGE_GAP` · zero tests → `EMPTY_SAMPLE` · ids and statuses equal to the serial anchor three runs running | a hosted CI service, N shards, one merge script, an equality record against the serial anchor |
| `self-hosted-ephemeral` | real, after the approval sign-offs | egress, IMDS, inbound, destroy canaries · planted-address LEAK canary every run · mutant gate once per release · output = counts and hashes only | one throwaway VM per job in the project's own cloud account, a result file of counts and hashes only |

Rules:
1. **Infra is a product.** Its plan enters at Agents · Spec with requirement ids and one
   default-FAIL proof per element. Canaries = its known-bad fixtures. Workflow and terraform text =
   its build. The proof run = its Codebase gate. Bring-up on synthetic data = its Staging. The admin
   read-back = its Mike Test. Written approval + the first real row = its Demo, as `signoff` rows.
   Same boxes, same ledger, same trail.
2. **Proof rows pin the infra hash.** Inputs of an `infra:<runner>` row = the runner's files
   (workflow, shard plan, merge script, terraform, allow-list, AMI id). Any infra edit changes the
   hash; `resume` re-runs the proof before the runner serves a gate again. A green from a runner
   with a stale or missing proof row = red.
3. **Parallel = sharded, and one shard means nothing.** On a sharded runner the Codebase gate is
   the merge check: every shard present, every handoff id green across the merge, count ≥ the
   anchor, ids and statuses equal to the serial run. A label without an equality record reads
   `advisory`, never PASS. An `ENV` row = red and one clean full re-run; never retry-to-green.
4. **Tier picks the runner.** `[gates]` maps gate × tier → runner. Tier A merges run on the proven
   shared runner; tier A nightlies and releases on the real-data runner once it exists; tier C may
   stop at `local`. A tier moves up only.
5. **Secrets.** `ci-hosted` holds zero repo secrets (generated per run). `self-hosted-ephemeral`
   holds the one static key its design names, rotated, and never a production key. Real data on a
   hosted runner = `pipeline_config.py` exit 1.

## The ledger (`skills/pipeline/scripts/ledger.py`) — what makes the pipeline resumable

| Where | What | Git |
|---|---|---|
| `<repo>/.truth/ledger.db` | SQLite index: artifact, gate, link, item, signoff | ignored |
| `<repo>/.truth/ledger.jsonl` | append-only record of every write; `rebuild` replays it | committed |

The db answers fast (resume point, orphans, pills); the jsonl survives clones and merges and makes
the db disposable. `resume --stage S --input …` skips a box only when its latest gate passed on the
exact bytes now on disk; any upstream change re-runs that box and every box below it, because each
box's inputs include the artifacts above it. Open findings block resume. Pills and orphans derive;
no command sets them; an empty trail reads `unknown`, never zero.
Claims `docs/specs/ledger-claims.md` (C-LEDGER-01…11) · tests `skills/pipeline/scripts/test_ledger.py`,
`test_ledger_promote.py` · fixtures `fixtures/known-bad/`.

`promote:prod`: the 🚀 Promote step runs `ledger.py --repo R promote --sha SHA --run-id ID` and appends one
repo-level row (stage `promote:prod`, sha, run id, time) to `ledger.jsonl` and `ledger.db`. `ledger.py --repo R live`
answers "is this repo live?" (db read-only, jsonl fallback, under 50 ms): `live` with the latest sha, or `unknown`
(exit 0 / 1). It never says "not live": a missing, corrupt or promote-free ledger reads `unknown`. The row is
evidence only; no pill, resume or orphan answer reads it.

| Table | Row = | Serves |
|---|---|---|
| artifact | a file at a sha at a stage | Trail |
| gate | one checker run: stage, pass/fail, hash of inputs on disk, model (stage `infra:<runner>` = a runner proof) | Gate, Inspect, resume |
| link | element→requirement→claim→test→commit edge, pinned | Trail |
| item | one inspection finding, open/closed | Inspect |
| signoff | stakeholder verdict on an element against its decision | Validate |
| promote | the sha that went live in prod, by run id (stage `promote:prod`) | live word |

## Cut from the candidate list, and why

| Cut | Reason |
|---|---|
| provenance trailers | Audit value only. The ledger links commits to test ids. Keep as a hook. |
| decision metadata lint | Upstream. M1 already demands a parent for every element. |
| general mutation testing | Known-bad fixtures already form one targeted mutant per claim. General mutation adds noise (Google: 85% unproductive at first) and research rates it a partial proxy. |
| held-out tests | EvilGenie found held-out tests add little beyond an LLM judge; the code lens serves as that judge. **Reverse this cut** once a builder shows gaming. |
| builder file scope | The code inspection sees the whole diff. Fixture tampering falls under I4 once fixtures join the hash set. |

## Build order (v2)
1. ✅ `ledger.py` + claims + tests + fixtures (13 tests, `claims_check` ok, 4 planted faults go red)
2. ✅ `spec_check.py`: requirement ids (`R-<AREA>-NN`), non-goals, open questions, element ids cited, one human-verifiable pass/fail per element (2 truth-loop rounds, 16 claims, 258 locked tests, `check_handoff` ok)
3. ✅ built, 🔌 wired into the truth loop only: `claims_check --spec`: every requirement ↔ ≥1 claim (built 2026-11-13: 1 truth-loop round, 14 claims C-CKS-01..14, 470 locked tests, merge `9cbc857`; without `--spec` the output stays as before; the two real claims docs with a spec read 0 spec findings). Enforced only in truth-loop rounds that pass `spec_path` (since 2026-11-14); no pipeline phase or other gate passes `--spec` yet. Wiring it into the claim phase of `pipeline.workflow.js` stays with step 7
4. ✅ `write_handoff` hashes `fixtures/known-bad/**`; `check_handoff` re-checks them (built 2026-11-14: 1 truth-loop round, 11 claims C-HFX-01..11, 185 locked tests, merge `6dac065`). Locks the files of the handoff's own claim ids, not every file in the folder, so a new claims family never turns older handoffs red. Wired: the truth loop's handoff stage passes `--fixtures`, so new rounds write version 2 and the execute guard re-checks them. The seven older handoffs stay version 1 and read "fixtures unlocked"
5. ✅ `pipeline_config.py`: validates `.truth/pipeline.toml`; exit 1 on an unknown key, a gate naming an unknown runner, a tier-A gate on a runner without passing `infra:<runner>` rows on the current hash, or real data on a hosted runner (2 truth-loop rounds, 115 locked tests, `check_handoff` ok)
6. ✅ `dashboard_match.py` + `pin_pull.py`: spec formulas must reproduce a hash-pinned pull record (built 2026-11-10: 2 truth-loop rounds, 12 claims, 388 locked tests, merges `159501e` + `7397cd9`). **Round 2 paid off:** the three round-1 mutants (local clock, `splitlines()`, guard deleted) now die, and the review found **two real `pin_pull.py` defects** the first round missed: a path with whitespace only at one end pinned ANOTHER file, and a path holding `<!--` with no `-->` wrote an inert pin line. The fix: `pinnable()` builds the pin line and reads it back through the writer's own `scan()` + regex, so whatever the checker cannot read, the writer refuses. **Proof gaps still open** — mutants the locked tests let live: `scan()`'s `-->` offset (a path like `a<!-->b.json`), a comment that closes after one line or never, a `1. Formula:` list line, `0/0` not counted as division by zero, the binary probe shrunk from 8192 bytes, the checker's comment offset. Code already does the right thing; the tests cannot prove it. **Round 3 closed them (2026-11-11, merge `281b32b`):** three test lanes in parallel (formula, pin, binary; authors opus, reviewer sonnet) added 317 tests, 705 locked in all; every named mutant now dies, re-proven by planting three by hand (probe 8192 → 16: 5 red; closer read from the `<`: 4 red; `find` for `rfind`: 2 red). The review found **one more real `pin_pull.py` defect**: a replace that shortens line 2 can pull a NUL from past byte 8192 into the first 8192 bytes of the file it writes, which the checker then refuses as binary. Fix `af4b2e5` (2 lines): the writer probes the bytes it would write, in write mode and `--check`. Suite 1365 green.
7. 🟡 `pipeline.workflow.js`: phases design-signoff → spec → dashboard-match → claim → test → review → handoff → build → **infra-proof** → codebase (on the configured runner) → staging (openclaw) → mike-test → demo → trail, each behind `resume`, except `trail`, which always runs.
   - **Slice 1 · spec box ✅ (2026-11-10 → 11-13):** spec → spec-inspection → dashboard-match.
     - **First slice built 2026-11-10:** `gate_phase.py` (the phase driver: resume first, status from the exit code only, sandboxed checker, one ledger row through `ledger.py`, `--inspection` rows naming two models) + the phases spec → spec-inspection → dashboard-match (2 truth-loop rounds, 26 claims, 246 locked tests, merges `ca4f46d` + `48f53f4`).
     - **Round 2 closed the 8 proof gaps:** 38 appended cases kill every round-1 survivor (stderr tail-for-head, status read from the report text, `--independent-of` untrimmed, `./`/`//`/`..` as typed, the by-name refusal dropped, an in-repo symlink by its target, the default timeout changed, the timeout text reformatted) plus three the review planted; 33 planted faults, all red. One residual for the owner (Q13): with the default timeout left as an int, a real 600 s timeout would crash the driver instead of writing a fail row; no fast test reaches it yet.
     - **First dogfood run** on the plugin's own gate-phase spec: `spec` skipped (resume, same bytes as row 130), `spec-inspection` recorded **fail** (ledger row 131, inspector opus, independent of fable, 19 findings in `docs/inspections/gate-phase-spec-inspection.md`: a fail verdict can vanish behind resume, resume ignores the clock, a spec with no formula can never pass dashboard-match, every workflow row names its checker `python3`, requirements restate the implementation, …) and the workflow stopped there, as R-GATE-09 says it must.
     - **Spec revision 2 landed** (`f6e2778`): 12 requirements R-GATE-01..12, each naming the findings it closes (an inspection row never resumes and the caller asks resume first through `--resume-only`; a `dashboard` arg; the driver reads the pull pin itself via `--pin-input`; `author_model` required; the row's checker named from the first script argument, not the interpreter; stage pattern widened to `infra:<runner>`; one JSON shape with a `mode` key; refusal tokens ordered; inputs stored normalized; exit 0 pass|skip / 1 fail / 2 refusal; the workflow returns `stopped_at` instead of throwing). Loop glue fixed the same day (`48b33ed`): the handoff's test ids now come from `pytest --collect-only`, never from an agent's list.
     - **Round 3 landed (2026-11-11, merge `a798fed`):** nine test lanes in parallel (authors opus, reviewers sonnet), 940 locked tests, 399 red on revision 1; the build turned the driver (`6efa782`) and the workflow (`c874eac`) to revision 2 through the execute loop, and the test author's retire commit (`94a6e93`, open question Q18) re-pinned the superseded revision-1 assertions: 939 tests, 0 red. A second model audited the claims the reviewers wrote (`docs/inspections/round3-reviewer-claims-audit.md`: 1 wording contradiction fixed, owner decisions D1–D15), and the loop now runs that audit itself (`ff61281`).
     - **Dogfood run 2:** `spec` passed (ledger row 132); `spec-inspection` recorded **fail** (row 133, opus, independent of fable, 14 findings in `docs/inspections/gate-phase-spec-inspection.md`; worst three: a fresh clone cannot resume or rebuild, since git carries `ledger.jsonl` but not `ledger.db`, so gate ids repeat and `ledger.py rebuild` dies; a resume-only miss reads `ok: false`, which one rule calls a stop; an empty model name gets an inspection past I2), and the run stopped by returning `stopped_at`, as R-GATE-09 now says.
     - **Spec revisions 3–6 (2026-11-12):** `ledger_stale`, `input_unreadable`, `internal_error`, `--expect-input-hash` with `inputs_changed`, and I2's severity rule stated in R-GATE-09; the built driver still sits at revision 2. Dogfood runs 3–6 on the gate-phase spec: blocking findings fell 14 → 12 → 2 → 1 once the severity rule took effect (run 6, row 171: an edit undone during the read still lands a verdict).
     - **First run through all three phases** on a small formula fixture (`docs/specs/dogfood-formula-spec.md` + a pinned pull record): spec pass (row 167), spec-inspection pass (row 168, 0 blocking), dashboard-match pass (row 169, inputs = spec + record).
     - **Spec revisions 7–9, truth rounds 4–5 and the build (2026-11-12/13):** the driver (`85e648d`, `be93e34`, `9f70e4f`) and the workflow (`7f2e2db`) now implement revision 9 through the execute loop; the test author's retire commits (`453c281`; `7a7f73b` re-pins 8 locked cases no table named, owner approved) leave 2810 gate tests, 0 red (merge `4727374`).
     - **Dogfood runs 10–12 on the built code:** formula spec: dashboard-match refused a 27.6 h old pull (row 178, `PULL_STALE`, fails closed); after a re-pull, all three phases ran, none skipped: spec pass (row 179), spec-inspection pass (row 180, opus, independent of fable, report written by the inspector itself, 0 blocking), dashboard-match pass (row 181, inputs = spec + record). Gate-phase spec: spec and spec-inspection resumed on unchanged bytes (rows 176, 177), dashboard-match `not_run` after the formula probe answered `no_formulas` (`dashboard: false`), `stopped_at` empty.
     - **Spec-box slice ✅ (2026-11-13)**, by its own rule: the built code runs through every phase on the gate-phase spec AND runs all three phases (spec, spec-inspection, dashboard-match, none skipped by `dashboard: false`) on a spec with a `Formula:` line and a pinned pull record.
   - **Slice 2 · truth phases (2026-11-14 → 11-16):** claim → test → review → handoff, each a checker row that `truth_gate.py drive` runs through `gate_phase.py` (spec `docs/specs/truth-phases-spec.md` revision 5, R-TRUTH-01..14 after 4 inspections; design E-TRUTH-01..08).
     - **Truth loop:** 37 claims C-TRUTH-01..37 in 8 test lanes (`docs/specs/truth-phases-claims.md`), 1484 locked tests, 1198 red at the handoff (the other 286 check the harness itself), 37 fixtures locked (handoff `445085f`, `check_handoff` ok). The judge took 6 kill rounds; survivors per round: 19 → 3 → 6 → 5 → 10 → 0.
     - **Round cap (new in this slice):** from round 5 the plant set stays frozen. A FAIL-OPEN survivor still blocks and gets kill rows. The last judge round only confirms: it re-plants the earlier plants and plants nothing new. A FAIL-CLOSED leftover goes to the owner as a pick with a default (claims §4 items 7–10); a decompose pass first drops each one that only carries a rule the claims already state. One pick reached the owner (sampled near-miss phase words vs a generated sweep); the owner picked the sweep (§4 item 10(d)).
     - **Retire commit** (R-TRUTH-14, by the test author; `8d9fc24` + `f479795`, merge `ccaea5f`): re-pins the 2 locked C-GATE-01 cases (4i, s) that refused `--model` on a checker row to a row with a model, regenerates the gate-phase claims map and rewrites the gate-phase handoff (version 1, fixtures unlocked); the 4 C-TRUTH-36 cases check it.
     - **Build** (execute loop on the locked handoff; per unit an implementer on sonnet, a test hash guard, 3 lenses: spec on opus, rules on sonnet, tests on opus; up to 2 fix rounds): model `93fb242` (`gate_phase.py --model` on checker rows), gate `82c6f44` + fixes `ce3092a`, `e75cdc4` (`truth_gate.py`, 9 subcommands), drive `43b6c35` (drive, plan, adopt), child `43a0cb3` + `7c92e8c` (facts write and commit, carried names), pipeline `a887d7d` (the truth step in `pipeline.workflow.js`); merge `ed2edd7`. Only the gate unit drew blockers (3, then 1, then 0). The child unit read "blocked" only on 83 ids that belong to the later pipeline unit; the orchestrator re-ran its file (196 of 196 green) and let the run go on.
     - **After the build:** merged with the sweep and both kill-row branches (merge `c19fea9`); the whole plugin suite runs 6971 tests, 0 failed; the handoff got relocked once (`2d43e3c`: 1540 tests, 1242 of them red on the tests alone, 37 fixtures, `check_handoff` ok; the author line adds `kill_rows_after_build: sonnet`); the agnostic check finds 0 hits.
     - **Sweep** (owner pick, §4 item 10(d); `3abfcf5`, merge `f717f1a`): 20d now runs a generated near-miss phase-word sweep (4 cases).
     - **Gaps (open; for the next truth round or the owner):**
       - *Tests let it pass:* 28i accepts `""`; 27b (exit 0 with status fail) stays unpinned; the 20d dangling-flag row accepts a dropped flag where 20h pins usage (a value flag before a switch, `--fixtures --force`, answers usage today).
       - *Build-review kill rows* (test author; each green on the build and red on a planted mutant): `b909dbf` (merge `5aae779`, 39 cases: a `-c` inside a bundled flag word, `-W`/`-X` values, a bare `-` or `--`, a findings value that holds no object, ERROR lines, `inputs` without its flags) and `42adfd0` (merge `c19fea9`, 13 cases: a failing claim row that names a model, adopt over an ignored or untracked local file).
       - *Owner picks (answered 2026-11-16 in one selector, all four defaults; claims §4 item 11, `d2baad9`):* a bundled `-m` passes the runner rule (07q); `--facts` stays inside the root for `drive claim`, `drive test` and `adopt`, else exit 2 `inputs_outside` (19h–k, 26l–n; build fix `08f722e` through the build loop, 0 blockers); a resume probe answer with exit 0, `skipped: true`, `ok: false` counts as void (23j); a test file the map gained makes the facts stale (19j; §0.1 widened). Rows `7d43501` + `8902e2b` (test author; each green on the build, red on a planted mutant); handoff relocked `77eeaf5` (1590 tests, 1269 red on the tests alone). A decompose pass sent the other open points to the lists below.
       - *Child and pipeline review notes (all fail closed or change no run):* a base facts file of only blank text counts as absent; the re-check and judge prompts keep the base "stop" sentence ahead of the carried names; the child drops any `--basetemp*` word from the test command; `meta.phases` lists a static Truth entry; the TG program word and `--slug` go in unquoted, like the base `gate_phase` lines; the truth arg check also throws on a non-string `id_pattern`; 55 of 78 truth-step lines match the test file's own reference sample, so the real-git loop test (C-TRUTH-37) stays the independent check.
       - *Wording:* the R-TRUTH-10 synopsis lists `--map` for every phase, while R-TRUTH-10 and 19f let `drive claim` skip it; `claims_model` reads `.truth/ledger.jsonl` (the claims' word), R-TRUTH-11 step 3 says the ledger index; §0.1 calls only JSON null blank, while C-TRUTH-24 reads blank as empty after trim; §0.1 allows `--timeout` on a TG line, 23/27i do not; §0.1 line 50 says "once per value", 9(b) counts each occurrence (10(a) overrides it by reference only); docstrings: the r4 case reads one off, and the 20d twin always runs `drive test`.
       - *Judge calls to re-check:* drive `model_untrimmed` judged equivalent; C-TRUTH-29 `independence_ok`; the two test harnesses answer the facts writer in different shapes.
       - *Last recheck, owner notes (0 contradictions):* 10(d) flags-first answers usage (an argparse build reads red), 10(a) dedupe, the C-TRUTH-26 pin (a), 18j, 10j, 10(b); fail-closed 23h, 26g, 27i.
       - *Runs:* a recheck model answered 529 in round 4 and the loop fell back to opus; one judge run hit a full disk (ENOSPC; scratch cleared, run again); a pick relayed by another chat disagreed with the owner's own selector answer, so a confirm selector settled it.
       - *Loop glue:* the run-copy args, the later-unit build rule and the judge rules moved into the plugin in the two slices below.
   - **Loop glue slice A (2026-11-16 → 11-17):** the run-copy args now live in the plugin. `execute.workflow.js` gives each unit one rule line naming the ids only later units list (those may read red while it runs); `truth-loop.workflow.js` takes `units_regression_files`, `review_resume`, `kill_sha` and `kill_note` (claims `docs/specs/loop-glue-claims.md`, C-GLUE-01..12; 5 test lanes; 649 locked tests).
     - *Truth loop:* 3 judge rounds under the round cap (survivors 4 → 4 plus 1 from the re-check → 0), kill rows by a test author after each; 2 owner picks (§4 items 6 and 12, both the defaults; recorded as item 13).
     - *Build:* the execute loop, one unit (the plugin's execute lacked the later-unit rule this slice builds). Its tests lens ran 51 mutants: 46 killed, 2 equivalent, 2 in table prose outside C-GLUE-12, 1 real test gap (lane mode with `units_test_files` absent) → kill row 05m-absent, green on the build and red on the build before its fix; handoff relocked `eca980b`. Merged `1bcfe4b` + `0783b38`; the execute SKILL.md Done row now says a later unit's ids may read red (§4 item 11).
     - *Independent check:* a blind review on another model read only the claims (tests and fixtures off limits until its findings existed): 182 inputs, 0 fail-open, 0 fail-closed, 3 wording gaps (which message wins for a bad lane plus a bad new arg; "whitespace" has no definition; ids of mixed type). 6 of 64 added code lines match a test sample.
   - **Loop glue slice B (2026-11-17 → 11-18):** the judge rules now live in code (design `docs/design/loop-glue-b-design.md`, E-GLUEB-01..06, signed and re-signed after the owner's pick B; claims `docs/specs/loop-glue-b-claims.md`, C-GLB-01..14; 6 test lanes; 1137 locked tests). `truth-loop.workflow.js` takes `judge_round`, `judge_cap` (default 3), `judge_base_sha` and `judge_runs_dir`: the code picks the round's rule words (fresh, frozen set, confirm only), the judge saves a patch and a run output per planted fault, a new read-only script `judge_runs_check.py` counts them, and the code adds its own survivor per lane the count leaves unchecked; the review end splits survivors into kill rows and owner picks. `execute.workflow.js` takes an opt-in `blind_lens`: a fourth lens on a model no test author names, which reads the claims and the diff before any test.
     - *Truth loop:* 3 judge rounds under the round cap (survivors 5 → 4 → 0), kill rows by a test author after each; 3 owner picks (the blind-model order, a hand scan for two stale SKILL.md lines, a non-ASCII sha gap left open), all the defaults; recorded as §4 item 7.
     - *Build:* the execute loop, three units in order (counting script, truth child, execute + both SKILL.md files). Two read verified; the third read `blocked` only on a test gap (the authors relay's replace-ref and GIT_* guards sat in the code with no row to see them) → rows 12ac and 12ad by a test author, red on the built code with either guard cut, handoff relocked on the tests alone. The 52 slice A ids that C-GLB-11 (d) supersedes got their retire commit and the loop-glue handoff its relock. The builder copied 33 of 71, 7 of 93 and 19 of 47 added lines from the test samples.
     - *Independent check:* a blind review on another model read only the design, the claims and the diff: about 4,000 inputs, 0 fail-open, 0 fail-closed, 4 gaps left open for the next claims revision (§4 item 8).
   - **Infra-proof + codebase slice (2026-11-18 → 11-22):** two new phases after the truth phases (design `docs/design/infra-codebase-design.md`, E-INFRA-01..07 and E-CODE-01..08, signed with all ten defaults, revision 3 after the owner's strict E-CODE-04 pick; claims `docs/specs/infra-codebase-claims.md`, C-INFRA-01..15 and C-CODE-01..12; 6 test lanes; 1764 locked tests, 27 locked fixtures). `infra_gate.py` proves a runner's canaries one by one through `gate_phase.py` (one `infra:<runner>` row per proof, read back and hash-checked; a `local` runner writes no row); `codebase_gate.py` gates the handoff's tests on the gated commit (proof read first, re-hash with `check_handoff`, clean tree descended from the tests, every id green by script, one row per change); `gate_phase.py --checker-name` names the proof; the runner key `adapter` joins the hashed files; `ledger.py pills` reads stage `codebase`, so *verified* can turn true through the pipeline; `pipeline.workflow.js` takes the optional `infra` and `codebase` args (probe → drive, one fast-forward adopt for a build branch; with neither arg every record stays byte for byte today's).
     - *Truth loop:* kill rows by a test author, relock 1 (C-INFRA-12's top-level pair); 1 owner pick (§4 item 6, a refusal at the infra drive, strict reading A).
     - *Build:* the execute loop, six units in order (gate flag, config adapter, ledger pill, infra script, codebase script, workflow), all verified; 3 fix rounds, each a long `--timeout` digit string that ended in a traceback, now refused or clamped. The retire by a test author re-pinned C-LEDGER-05 to `codebase` and moved the C-CFG-01/05, C-GATE-11, C-TRUTH-21 and C-TRUTH-23 text to the new claims (`5f963d0`; relock `b7371df`).
     - *Gaps (open; for the next truth round):* every live fixture uses one project slug, so a hard-coded slug passes; the long `--timeout` fixes have no locked row; seven `*_fixture_and_bf_names_hold` ids and C-INFRA-15's table read the test file's own samples, not the build; the pipeline-config and gate-phase claims maps read drift from older `PIPELINE.md` and `ledger.py` edits (their handoffs still check ok); the loop-glue and loop-glue-b claims pin an older truth-phases hash; `claims_check --id-pattern` with a capturing group reads the group's text, not the whole id (fails closed: orphan claims or a traceback, never a false green; this slice used `(?:…)`), for the next claims_check round.
   - **Step 7 stays 🟡:** design-signoff, build, staging, mike-test, demo and trail have no phase yet (CONFORMANCE.md, step 7 list); claim, test, review and handoff got theirs in slice 2, infra-proof and codebase in the slice above.
8. skills `specify`, `pipeline`, `stage`, `trail` as thin wrappers; `truth-telling` and `execute` keep working alone
9. dogfood: run the pipeline on the pipeline; first infra through the pipeline = the first adopting project's hosted sharded CI; rename plugin → Product Development Pipeline, `plugin.json` 2.0.0 (done 2026-12-10: display name and version only; the id `truth-loop`, the folder and the skill names stay)

(Renumbered 2026-11-09: step 5 added; the first `CONFORMANCE.md` cites the old numbers.)

Standalone builds beside the numbered steps (they feed the Design Docs box and show build status):
- **`design-docs` skill** (the first three boxes): 🟡 design signed by the owner 2026-11-21 on revision 3 (`docs/design/design-docs-skill-design.md`); spec next.
- **Build dashboard** (tagged pictures that track build status): design signed, revision 8 (`docs/design/build-dashboard-design.md`); spec in progress.

Grow in place (A): `claims_check --spec`, fixtures in the hash set, test-gaming line in the tests
lens, spec checklist in review. Add at the edges (B): `specify`, `stage`, `validate`, `trail`.

## Against the standards (2026-11-09 search, secondary sources only)
- Safety-critical (DO-178C, ISO 26262, IEC 62304, FDA 820.30 / ISO 13485 7.3): they mandate the bidirectional trace, verifier ≠ author scaled by risk, reviews at every stage, and validation separate from verification. The five match that shape. They also mandate structural coverage, risk-control traces and process audits; omitted on purpose.
- Mainstream (Google, agile): merge gate = review + owner + tests; no trace matrix. The trail exceeds mainstream, justified because agents write the code and need the trail humans keep in their heads.

### Standards gaps → decisions (2026-11-10, from `docs/symmetry/v-model-compare.md` §4)
Seven places where the V-model and its standards hold something this pipeline lacked. Each row = one decision, taken with a before/after example of the real artifact. Every change below enters through the truth loop (claims → locked tests → different-model review → build); none gets hand-written.

| # | Gap (standard) | Decision | What changes | Status |
|---|---|---|---|---|
| 1 | Verification by test only; standards allow Test / Analysis / Inspection / Demonstration per requirement | **Declare the method.** Each requirement carries a `Method:` tag (T/A/I/D); the gate checks the matching evidence row, not only a pytest id | `spec_check.py` rule + `claims_check --spec`; ledger `link` edge names the method | pending loop |
| 2 | Tool qualification (DO-330): a checker that can hide a failure must prove itself | **Prove the checkers.** `[tools]` table in `pipeline.toml`: role + proof row per checker (planted fault turned it red, pinned to the checker's hash); a gate whose checker has no fresh proof row = red | `pipeline_config.py` keys; ledger `gate` stage `tool:<checker>` | pending loop |
| 3 | Undeletable core gates + tailoring rationale | **Name the core.** A tier that drops I3, I4 or M1 fails config; every tier row carries a reason line | `pipeline_config.py` | pending loop |
| 4 | Tier derived from stated inputs (DAL / ASIL), not hand-set | **Derive from inputs.** Each layer states three inputs: cost of a wrong number, who quotes it, how fast anyone notices; the checker computes A/B/C and refuses a hand-set tier below the computed one | `pipeline_config.py` `[layers.<name>]` inputs | pending loop |
| 5 | ISO 29148 requirement shape: rationale, source, priority per requirement; assumptions, interfaces, glossary per spec | **Add them.** Each `R-<AREA>-NN` block gains `Why:` / `Asked by:` / `Priority:`; each spec gains Assumptions, Interfaces, Glossary sections | `spec_check.py` rules | pending loop |
| 6 | Configuration + problem management: a sign-off names the exact set it blessed; every red finding tracked to a close | **Add both rows.** Ledger `baseline` (named set of artifact shas) and `problem` (stage, text, opened, closed-by) tables; a `signoff` must name a baseline; a changed baseline member flips *validated* → *unknown*; an open `problem` blocks the Demo box | `ledger.py` tables + claims C-LEDGER-07… | pending loop |
| 7 | Flatness: one Spec level, one Claim/Test level; standards layer system → component with a test kind per layer | **Two levels.** Elements and requirements carry `level: system|component`; tests carry `kind: unit|acceptance`; a system element with only unit tests reads red; pills split *verified (unit)* / *verified (end to end)* | `spec_check.py`, `claims_check`, ledger `pills` | pending loop |

Also from that compare: "the standards validate at every layer" fell (refuted 0–3; validation sits at the ends); the different-model inspector (I2) has no standards twin and stays as this pipeline's own rule.

## Sources
Research run 2026-11-09 (deep-research, 21 sources, 17 verified claims). Verified: Just et al.
FSE 2014 and Gay/Salahirad ICST 2023 (mutation limits); Petrovic et al. TSE 2021 (Google
per-change mutation); NASA SEL-93-003 (Litton inspections, 76% fewer integration trouble
reports); Anthropic long-running harness post; Gloaguen et al. arXiv 2602.11988 (context
files); Spec Kit and Kiro docs; SpecBench and EvilGenie preprints. Unverified by that run:
ISO 29148, 29119, DO-178C, 26262, 62304, FDA design controls, V-model, BDD, DoR/DoD, ADRs,
IV&V, EARS.

Deep doctrine for the Claim → Test boxes (evidence classes, rules R1–R18, loophole register):
`skills/truth-telling/references/TRUTH-TELLING-DESIGN.md`.
