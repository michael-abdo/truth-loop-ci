# Our pipeline vs the systems-engineering V-model (research note, 2026-11-09)

Status: temporary note. Source: deep-research run `wf_6508c1d8-ff3` (5 search angles, 19 sources,
66 extracted claims, 25 verified by three-vote adversarial check: 20 confirmed, 5 refuted).
Companions: `rings.md`, `v-fold.md`. Canonical pipeline: `../../PIPELINE.md`.

Every "ours" column below = the synthesizer's mapping, not a source statement. Evidence grades:
🟩 verified 3-0 · 🟨 verified 2-1 or secondary source · ⬜ not covered by any surviving claim.

## 1. One-line verdict
The pipeline follows the classic Vee shape: the inward boxes write, the outward boxes check against
what the matching inward box wrote. *Verified* / *validated* match NASA's split exactly ("built it
right" vs "built the right thing") 🟩. Our ordering is stricter than any verified source: tests before
build, locked hashes, a red fixture per claim, a different-model inspector, and the rings rule.

## 2. Level pairing (Q1)

| Ring | V-Modell 97 left ↔ right pair 🟨 | Ours: inward box | Ours: outward check | Grade |
|---|---|---|---|---|
| 3 | requirements definition ↔ acceptance test | Stakeholders · MCPs (Read); Design Docs signed | Demo → stakeholders say yes → lands in outside systems | 🟨 mapping ours |
| 2 | (no classic twin; the human layer) | Owner: decision record | Owner test, by hand | 🟨 |
| 1 | rough design ↔ system test | Agents · Spec (requirements, pass/fail per element, formulas match) | Staging: openclaw runs the same pass/fail on the real UI | 🟨 |
| 0 | detailed design ↔ integration test · module implementation ↔ module test | Agents · Claim → Test → Build | Codebase merge gate (I4: fresh run, locked hashes, every handoff id green) | 🟨 |

NASA / JPL place V&V on the "right ascending branch" confirming each decomposition level and finally
stakeholder needs 🟨 (2-1). **Flatness:** we hold one Spec level and one Claim/Test level, not
requirements → architecture → detailed design. The classic "rough design ↔ system test" and
"detailed design ↔ integration test" rungs have no box of their own here.

## 3. Where our order differs (Q2)

| Classic V / V-Modell | Ours | Grade |
|---|---|---|
| Tests designed on the left leg, **executed** on the right | Tests written **and locked (hash-pinned)** before Build; Build may not edit them | ours, no source describes it |
| Independence = separate people / organisation (IV&V) | Independence = a non-author agent on a **different model** (I2) | ours; open question whether a standards reviewer accepts it |
| Test cases exist; no rule that each can fail | **Known-bad fixture per claim** turns its test red (I3) | ours |
| Requirements derive from stakeholder statements | Spec formulas must **reproduce live dashboard numbers**, read by MCP, hash-pinned | ours |
| V-Modell XT gate = management decides on completed products 🟩 | Merge gate = automated re-hash + fresh run; human gates only at Design Docs, Owner test, Demo | 🟩 for XT side |
| V-Modell XT drops fixed left-to-right order; order comes from execution strategy + decision points 🟩 | Fixed box order plus the rings rule | 🟩 for XT side |

## 4. Gaps: what the standards hold that we lack (Q3)

| Gap | Source says | Closable how | Grade |
|---|---|---|---|
| Verification methods beyond test | NASA: verification uses **test, analysis, inspection or demonstration**; JPL adds review of design; method choice trades confidence vs cost vs risk | Let each Spec requirement declare its method (T / A / I / D); let the tier say which methods a ring needs. Today the merge gate counts tests only; I2 (inspection) and Staging (demonstration) sit outside the gate | 🟩 |
| Tool qualification ("verification of verification") | DO-178C / DO-330: Tool Qualification Levels by DAL × tool criteria (can insert an error / justifies dropping other checks / could miss an error) | Our locked-test runner, re-hash and merge gate = verification tools, yet we scale by risk tier only, never by tool role. I3 red fixtures already act as partial tool validation. Add: a canary row per runner (already planned as infra proof rows) and a "tool role" column in the tier table | 🟩 (DO-330 matrix, vendor paper + 3 confirmations) |
| Undeletable core gate set | V-Modell: a mandatory core no tailoring can remove; tailoring rationale documented in the project handbook | Name the core gates no tier may skip (I3, I4, M1 today by implication); require a one-line rationale per tier assignment in `pipeline.toml` | 🟨 (2-1, 2004 draft + XT 1.3) |
| Tier derived from a stated input | DAL from failure-condition severity 🟩; ASIL from severity × exposure × controllability 🟨 | Derive tier A/B/C from a named input (what a wrong number costs, who quotes it) instead of judgment | 🟨 |
| Requirements information items | ISO/IEC/IEEE 29148:2018 specifies required requirement processes, their information items and required contents 🟩 | Line-by-line check of our Spec shape (ids, non-goals, open questions, pass/fail) against 29148's required item contents. Not done | 🟩 scope, ⬜ the check |
| Separate CM + information-management processes | SEBoK lists Configuration Management and Information Management as 15288 processes 🟩 (stub page; holds no content) | We rely on git + ledger hashes. No baseline / configuration-item vocabulary, no problem-reporting process | ⬜ specifics |
| Structural coverage (MC/DC), independence tables, hazard analysis (HARA), ISO 26262 tool confidence (TI/TD/TCL), problem reporting | **No surviving claim.** The ISO 26262 TCL claim failed verification 1-2 | Check primary text before acting; these rest on general knowledge only | ⬜ |

## 5. Our additions: what the standards lack or only imply (Q4)

| Addition | Nearest standard idea | Grade |
|---|---|---|
| Hash-pinned trail element ↔ requirement ↔ claim ↔ test ↔ commit, tamper-evident, in both directions (M1) | JPL / Buede & Miller "bidirectional chain" between requirements and evidence; ASPICE bidirectional traceability (blog-grade) | 🟩 chain idea; pinning ours |
| Locked tests + handoff JSON before Build | tests designed on the left leg | ours |
| Red fixture per claim (I3) | none verified | ours |
| Different-model non-author inspector before each box (I2) | V-Modell XT: exactly one responsible role per product 🟩; IV&V independence | ours |
| Formulas pinned to live systems via read-only MCP | none | ours |
| Status pills generated from results, never hand-edited | none verified | ours |
| Rings rule: a ring opens only after the inner ring closes green; red drops inward | NASA iterative + recursive application 🟩; V-Modell XT decision points may recur 🟩 | sharper than both; see §6 |
| Three machine-run gates for the human pass/fail (sign-off, staging, demo) | ⚠️ the claim "NASA validates at every layer" was **refuted 0-3**; our V5 "run three times" has no verified standard twin | ours |

## 6. Iteration and feedback (Q5)
- NASA: the SE engine applies **iteratively** (re-run on the same product to fix a discrepancy) and
  **recursively** (down a layer, then back up through integration, verification, validation) 🟩.
  It never says where an outer failure lands.
- V-Modell XT: decision points behave like milestones but may occur more than once; V-Modell 97
  gained an iterative / object-oriented variant in 1997 🟩 (secondary deck).
- Ours: an explicit ordered escalation. Inner ring first, outer ring once, red drops inward, a Demo
  "no" returns to Design Docs. The standards permit this; none require it.
- ⬜ Not covered: Forsberg & Mooz original Vee, INCOSE Dual Vee, incremental-V, agile-V.

## 7. Terminology map (Q6)

| Standard word | Ours | Note |
|---|---|---|
| Verification ("realized right", vs specified requirements) | *verified* pill = tests green | ours = test-only form; NASA allows four methods 🟩 |
| Validation ("right product", vs stakeholder intent, in the environment of use) | *validated* pill = stakeholders said yes at Demo | 🟩 |
| IV&V independence (separate organisation) | I2: non-author agent, different model | open question |
| Traceability matrix | the trail (ledger links, `claims_check`, `orphans`) | hash-pinned, generated |
| Derived requirement | claim (hash-pinned to a requirement) | nearest fit |
| Baseline / configuration item | handoff JSON + locked test hashes + merge commit | we hold the mechanism, not the vocabulary |
| Verification criteria per requirement (ASPICE SWE.1 BP5, secondary) | one human-verifiable pass/fail per element | 🟨 |
| Decision point (V-Modell XT) | box gate; human gates at Design Docs, Owner test, Demo | 🟩 |
| Tailoring / project profile / DAL / ASIL | tiers A / B / C in `pipeline.toml` | intent like DAL/ASIL, mechanism like V-Modell |

## 8. Caveats from the run
- Well evidenced: NASA V&V definitions + methods, NASA iterative/recursive language, the JPL V&V
  preprint (Sept 2026), 29148 scope, V-Modell 200x/XT tailoring + decision points, DAL A–E, DO-330 TQL.
- Refuted (5): NASA validates at every layer (0-3); NASA "shall"-compliance wording (1-2); validation
  traces to ConOps in every phase (1-2); ISO 26262-8 TI/TD/TCL (1-2); "the V is gone in XT 2.3" (0-3).
- Weak or secondary sources: a vendor white paper, a lecture deck, a 2004 pre-XT German draft, an
  explainer page. Cite DO-178C §2.3.3 and §12.2 / Table 12-1 directly before quoting DAL or TQL.
- Not covered: INCOSE Handbook, Forsberg & Mooz, ISO 26262 Parts 3/6/8, DO-178C coverage and
  independence tables, ASPICE primary text, agile / dual / incremental V.

## 9. Open questions the run left
1. Which ISO 26262 / DO-178C items (HARA, MC/DC, independence tables, tool confidence) apply at which tier? No verified source here.
2. Does any Vee source state "red drops inward" or an ordered-ring rule? Forsberg & Mooz, Dual Vee, agile-V unread.
3. Does a line-by-line 29148 check of our Spec show gaps in baselines, problem reporting, derived requirements?
4. Can a different-model AI inspector stand as "independent" in the IV&V sense, and what text would a reviewer cite?

## Sources (surviving claims only)
- NASA SE Handbook, NASA/SP-2016-6105 Rev 2 — https://www.nasa.gov/wp-content/uploads/2018/09/nasa_systems_engineering_handbook_0.pdf (primary)
- NASA SE Handbook supplement / NPR 7123.1 definitions — https://ntrs.nasa.gov/api/citations/20170007238/downloads/20170007238.pdf (primary)
- JPL V&V paper, arXiv 2609.28600 (preprint, 2026) — https://arxiv.org/pdf/2609.28600
- ISO/IEC/IEEE 29148:2018 scope — https://webstore.iec.ch/publication/64315 (primary)
- SEBoK: ISO/IEC/IEEE 15288 — https://sebokwiki.org/wiki/ISO/IEC/IEEE_15288 (stub, secondary)
- Kuhrmann & Ternité 2009, V-Modell XT 1.3 — https://wwwbroy.in.tum.de/publ/papers/kt09a.pdf (primary, German)
- V-Modell 200x draft 2004 — https://wwwbroy.in.tum.de/publ/papers/vmodell04.pdf (primary, pre-XT, German)
- FU Berlin lecture deck on V-Modell — https://www.inf.fu-berlin.de/inst/ag-se/teaching/V-SWT2-2023/02_vmodell.pdf (secondary)
- LDRA, tool qualification white paper — https://ldra.com/wp-content/uploads/ldra/Test-tool-qualification-for-functional-safety-White-Paper-v2.0-1.pdf (vendor)
- Validas DAL explainer — https://www.validas.de/@/page/adk0io42sdvrwy0q (secondary; prefer DO-178C §2.3.3)
- UL, Automotive SPICE SWE.1 — https://ul.com/sis/insights/software-requirements-analysis-swe1-automotive-spice (secondary)
