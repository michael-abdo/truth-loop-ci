# Our pipeline vs software engineering practice (research note, 2026-11-09)

Status: temporary note. Source: deep-research run `wf_aaa49d17-4cf` (5 search angles, 22 sources
fetched, 89 extracted claims, 25 verified by three-vote adversarial check: 16 confirmed, 9 refuted).
Companions: `rings.md`, `v-fold.md`, `v-model-compare.md` (standards), `thesis.md` (cost slope).
Canonical pipeline: `../../PIPELINE.md`.

Every "ours" column below = the synthesizer's mapping, not a source statement. Evidence grades:
🟩 verified 3-0 · 🟨 verified but flagged interpretive · ⬜ no surviving claim (general knowledge only).

## 1. One-line verdict
The pipeline's ordered, gated shape matches mainstream delivery practice: Fowler's CI and
Humble/Farley's deployment pipeline put a fast commit stage first, slower stages after, and fix red
at once 🟩. Spec-driven AI tools (Spec Kit, OpenSpec) share spec-before-build 🟩. Nothing verified
holds locked tests, a red fixture per claim, a hash-pinned trail, or a different-model reviewer.
No verified source states the rings rule (inner closes green before outer opens; red drops inward).
The sources imply it; our strictness counts as an addition.

## 2. Practice ↔ box map (Q1)

| Ring | Software practice | Ours: inward box | Ours: outward check | Grade |
|---|---|---|---|---|
| 3 | story acceptance criteria → acceptance tests (Farley 2007); release only when all pass | Stakeholders · MCPs (Read); Design Docs signed | Demo → "yes" → lands in outside systems (V5) | 🟩 gate idea; human ring ours |
| 2 | OpenSpec: a human reviews the AI-written proposal, specs, design, tasks before any code | Owner: decision record | Owner test, by hand | 🟩 review-before-code; test-by-hand ours |
| 1 | OpenSpec SHALL + WHEN/THEN scenarios per requirement; Farley's acceptance stage | Agents · Spec: one pass/fail per element, formulas match | Staging: openclaw runs the pass/fail on the real UI | 🟨 one-per-element = our analogy; OpenSpec allows several scenarios |
| 0 | Fowler commit build (~10 min, quick tests); Humble/Farley commit stage ("a few minutes"); Meyer assertions; QuickCheck properties | Agents · Claim → locked Test → red fixture | Build → Codebase merge gate (I4) | 🟩 fast-first; locking ours |

Fowler's second-stage build (real database, end-to-end) sits between our ring 0 and ring 1 🟩. We hold
no box for it; Staging covers the UI, not a slow integration suite.

## 3. Where our rules match a source (Q2)

| Ours | Source statement | Grade |
|---|---|---|
| I4 Gate: any red fails the merge, no partial green | Fowler: "any test failing is enough to fail the build, 99.9% green is still red" | 🟩 |
| I4 Gate: release candidate may not pass without every acceptance test | Farley 2007: deploy only candidates "that have passed all acceptance tests" | 🟩 |
| I3 Red: a planted fault must turn a test red | Fowler's "mischievous imp": a sound suite turns red when the imp comments out lines or flips conditionals, and the imp may not touch the tests | 🟩 as analogy (the imp = mutation; the untouchable tests = our lock) |
| I3 Red motive: green on trivial cases proves nothing | QuickCheck: "false sense of security" from passing many trivial tests, named their most serious pitfall | 🟩 (their word: *trivial*, not *vacuous*) |
| Claims as executable invariants | Meyer 1992: assertions "call the developer's bluff by checking what the software does against what its author thinks it does" | 🟩 |
| Spec before Build | Spec Kit: "Define what to build before building it" (Specify → Plan → Tasks → Implement → Converge) | 🟩 |
| Fast ring first, slow ring after | Fowler commit build + secondary stage; Humble/Farley commit stage "optimized so that it takes only a few minutes"; "every passing commit stage triggers the next step" | 🟩 |
| Red drops inward / stop-and-fix | Fowler: a failed build "needs to be fixed right away"; Humble/Farley: "nobody should check in more work on a broken commit stage" | 🟨 scope differs, see §4 |

## 4. Where our rules differ (Q2)

| Software practice | Ours | Grade |
|---|---|---|
| Tests written by the developers who build (Farley argues for developer ownership) | Tests written by a separate agent, locked by hash before Build; Build may not edit them | 🟩 source; lock ours |
| Meyer: assertions monitored at runtime during development; author writes them; no proof one can fail | Claims live in a separate locked suite; non-author writes them; each must show red on a fixture | 🟩 |
| QuickCheck remedy for trivial passes: classify/collect the data distribution; no coverage measure; user must look | Remedy: one known-bad fixture per claim, recorded red before green, enforced at the gate | 🟩 |
| OpenSpec `/opsx:verify`: optional, advisory, search-based, "does not block archive" | Merge gate blocks; trail hash-pinned | 🟩 |
| Stop-and-fix freezes new check-ins on a broken mainline; Fowler: "not everyone has to stop"; secondary-stage red lacks the stop-everything quality | A failing element routes back to an inner ring; a Demo "no" routes to Design Docs | 🟨 analogous, not identical |
| Fowler's rule applies to the mainline commit build | Ours applies pre-merge | 🟩 |
| No runner choice by risk tier; no flaky-test policy on the pages checked | Tiers A/B/C pick rings and runners; flaky policy still ⬜ for us too | 🟩 absence on page |
| Stage order implied by pipeline structure | Rings rule stated as a hard rule | 🟩 no source states it |

## 5. Gaps: practices we lack, ranked for a small data-product team (Q3)
Only the first two rows rest on verified text. The rest come from the brief's own list and general
knowledge; the run left them ⬜. Treat as leads, not findings.

| Gap | Nearest practice | Closable how | Tier guess | Grade |
|---|---|---|---|---|
| Slow integration stage between ring 0 and Staging | Fowler second-stage build (real database, end-to-end) | A ring 0.5 or a Tier A runner that hits the warehouse, after the locked suite, before openclaw | A | 🟩 practice; placement ours |
| Developer-owned tests as a second opinion | Farley: developers write acceptance tests from story criteria | Let Build add tests; the gate counts only locked ones, but the extras feed the next cycle's claims | B | 🟩 |
| Property-based tests | QuickCheck | Generators for formula claims (sums, joins) beside the red fixture | A | 🟩 tool; use ours |
| Mutation score as a number | PIT / Stryker / Jia & Harman survey | A score row per handoff next to the I3 red run | A | ⬜ |
| Characterization tests on legacy code | Feathers | A claim type "today it does X", locked before any refactor | B | ⬜ |
| Post-ship ring: SLOs, error budgets, canary, rollback | Google SRE book, DORA | Ring 4 after Demo; "lands in outside systems" gets its own pass/fail | A | ⬜ |
| Flaky-test policy | test pyramid, Google testing blog | Rule: a flaky locked test = red, quarantine needs a ledger row | all | ⬜ |
| Merge queue / trunk-based development | industry practice | Serialize merges into the long-lived branch; the gate already re-hashes | B | ⬜ |
| Security lens | threat modeling, OWASP SAMM | A fourth I2 lens at Tier A | A | ⬜ |
| Decision records | Nygard ADR, Google design docs | Our decision record already fits; a line-by-line check against ADR fields not done | — | ⬜ |

## 6. Our additions: what the practices lack or only imply (Q4)

| Addition | Nearest practice idea | Grade |
|---|---|---|
| Locked tests + handoff JSON before Build | Fowler's imp cannot change the tests (thought experiment, not a mechanism) | 🟩 idea; mechanism ours |
| Red fixture per claim (I3) | QuickCheck's trivial-pass worry; Fowler's imp; mutation testing in general | 🟩 worry; per-claim fixture ours |
| Hash-pinned trail element ↔ requirement ↔ claim ↔ test ↔ commit (M1) | none verified (Spec Kit / OpenSpec pages use no "source of truth" or pinning language) | 🟩 absence |
| Different-model non-author inspector (I2) | OpenSpec human review before code; Google code review ⬜ | ours |
| Formulas pinned to live dashboards via read-only MCP | none | ours |
| Three machine-run gates for the human pass/fail (sign-off, staging, demo) | Farley's acceptance gate = one | ours |
| Rings rule, stated | implied by staged pipelines | 🟩 implied only |

## 7. Terminology map (Q6)

| Software word | Ours | Note |
|---|---|---|
| Commit stage / commit build | ring 0: Claim → Test → Build → gate | theirs ~10 min; ours seconds for the locked suite |
| Secondary / acceptance stage | ring 1 Staging (UI); no box for a slow integration suite | gap, §5 row 1 |
| Acceptance criteria per story | one pass/fail per element (Spec) | Farley: tests written by devs; ours locked by a separate agent |
| Self-testing build | locked tests + I4 fresh run | same rule, pre-merge |
| Assertion / contract (Meyer) | claim | ours live in tests, not in the routine |
| Property (QuickCheck) | claim with a generator | we hold fixtures, not generators, today |
| Spec-driven development (Spec Kit, OpenSpec) | Design Docs → Spec → Claims | we add claim, lock, inspection layers |
| Constitution (Spec Kit) | process rules in the build packet | nearest fit |
| Converge (Spec Kit) | gate / validate boxes | nearest fit; mechanics unverified |
| Stop the line / fix immediately | red drops inward | theirs freezes check-ins; ours routes the element |
| Mutation testing | I3 red fixture (one planted fault per claim) | survey ⬜ |

## 8. Caveats from the run
- Thin coverage: 16 claims survived, all from Spec Kit, OpenSpec, Meyer 1992, QuickCheck 2000,
  Fowler's CI article (rev. 2024-01-18), Humble/Farley's patterns page and Farley's 2007 paper.
- Refuted (9): Spec Kit "has no tests or checks" (0-3); Meyer blame-by-clause (0-3); Meyer "No Hidden
  Clauses" as scope rule (0-3); Humble "inflexible workflow" condemns strict ordering (0-3); "wide, not
  long" pipeline as a smell on our rings (1-2); Humble commit/acceptance split from the anti-pattern post
  (0-3); Farley pipeline "has no human ring" (0-3); fail-fast check-in gate framing (1-2); Farley on the
  independence weakness of developer tests as motive for I2 (1-2). Cite none of these.
- No verified claim for: ADR, Google design docs, Beck TDD, ATDD/BDD, Adzic, mutation testing papers,
  Cleanroom, Google code review, trunk-based development, merge queues, hermetic builds, SonarQube
  gates, test pyramid, flaky tests, Scrum Definition of Done, Feathers, coverage/MC-DC limits, SRE,
  DORA, threat modeling, OWASP SAMM, traceability tooling, 2025-2026 AI-code-verification papers.
- Spec Kit and OpenSpec change fast; Spec Kit added Converge recently. OpenSpec verify mechanics come
  from `docs/commands.md`, not the README.
- Most evidence dates 1992-2010. The least covered areas (AI agents writing code, held-out tests,
  different-model review) matter most to us.

## 9. Open questions the run left
1. Which primary source states an ordered inner-before-outer rule with red dropping inward? Humble/Farley
   book ch. 5 and 7 and Fowler's DeploymentPipeline bliki = likeliest, unread.
2. What does 2025-2026 work (arXiv, industry) say about different-model reviewers, test-first agents and
   held-out tests when AI writes the code, versus I2, I3, I4?
3. Which ⬜ practices in §5 pay off most for a small data-product team, and at which tier?
4. Does any source plant a known-bad fixture per requirement, as distinct from mutation testing in
   general? Jia & Harman and Fowler's imp = leads, unverified.

## Sources (surviving claims only)
- GitHub Spec Kit — https://github.github.io/spec-kit/ (primary)
- OpenSpec README — https://github.com/Fission-AI/OpenSpec (primary)
- OpenSpec conventions spec — https://raw.githubusercontent.com/Fission-AI/OpenSpec/main/openspec/specs/openspec-conventions/spec.md (primary)
- Meyer 1992, Applying Design by Contract — https://www.kth.se/social/files/59526bfb56be5b4f17000807/meyer-92-contracts.pdf (primary)
- Claessen & Hughes 2000, QuickCheck — https://www.cs.tufts.edu/comp/150FP/archive/john-hughes/quick.pdf (primary)
- Fowler, Continuous Integration (rev. 2024) — https://martinfowler.com/articles/continuousIntegration.html (primary)
- Humble & Farley, deployment pipeline patterns — https://continuousdelivery.com/implementing/patterns/ (primary)
- Farley 2007, The Deployment Pipeline — https://continuousdelivery.com/wp-content/uploads/2010/01/The-Deployment-Pipeline-by-Dave-Farley-2007.pdf (primary)

Fetched, no surviving claim: Google design docs (industrialempathy.com), Nygard ADR (cognitect.com),
Kiro (sdtimes.com), Specification by Example (infoq.com), Google eng-practices review standard,
Google testing blog 2016-05, arXiv 2610.01471, arXiv 2507.06920, Google SRE book part II.
