# Truth-Telling System Design

> **Prime directive: the system tells the truth. The worst outcome = a false positive** — a check says PASS while reality says FAIL. A false negative costs one look. A false positive costs trust, and every later green light loses its meaning.
>
> **One line:** missing proof = UNKNOWN, and UNKNOWN never shows green.

**Place in the pipeline:** the plugin's `PIPELINE.md` (Product Development Pipeline) = the one source of truth for stages, loops, gates and the ledger. This doc = the doctrine behind the **Agents · Claim → Agents · Test** boxes (evidence classes, rules R1–R18, loopholes, compliance suite). Where the two differ on stages or process, `PIPELINE.md` wins.

**Status:** v2.3 (reorganized around ★ The Loop, 2026-10-14) · v2.2 tautology lens (80ceaaf) · v2.1 audited for false claims (a707d2a) · v2 first-principles rewrite 2026-10-14 (d7b5f0f) · supersedes 763ef8d · **Next target: Dating (REDACTED)** — not yet applied.
**Scope:** domain-agnostic. Applies to any automated system that reports its own success (dating, hiring, trading, CRM).
**Self-standard:** this doctrine obeys its own rules. Every rule below states a claim, an observable violation, a detecting test, and a known-bad fixture that must make the test go red. §6 holds the doctrine's own compliance suite.

---

## ★ The Loop — the spine of this doc

> **Define *right* → Mike confirms it → test against reality → prove each test can say NO → only then trust the green.**

Everything below serves one of these five steps. Run the loop for **every criterion** of every system, in every phase (§7).

| # | Step | Question it answers | Done when (checkable) | Details |
|---|---|---|---|---|
| **1** | **Define the criteria** — spec, values, exact expected results | "What does *right* look like?" | Every criterion = a predicate + scope rule + min evidence class; no prose criterion without a predicate | §2.1–2.2 · R7 · §7.1 SPEC |
| **2** | **Mike confirms the criteria** | "Did we understand the goal?" — a gap no automatic test closes (§2.7 T15) | A review record by Mike (L3) or a different model on the spec + registry | §2.3 · R5 · G1.5 |
| **3** | **One test per criterion, against reality** — the DB, the inbox, the page; never the code's own report | "Did it really happen?" | Each check: E4 evidence via a separate channel, real target fingerprint, oracle from the source, fresh nonce | R3 · R4 · R8 · R9 · R17 |
| **4** | **Prove each test can fail** — unplug it (null-target), feed it a wrong answer (null-oracle), plant a bug (mutant) | "Can this test say NO?" | Every known-bad case and every mutant turns the check red; survivors = 0 | §2.7 · R6 · R18 · G1.6 · G2.6 |
| **5** | **Then let it pass — and keep it honest** | "Does green still mean something?" | PASS only with evidence; UNKNOWN never greens; weekly blind audit; every escaped bug → new check + new fixture | R1 · R2 · R11 · R16 · §5 · §7.3 |

**Skip a step, get a known failure:**

| Skip | Result |
|---|---|
| 2 | Perfect tests for the **wrong goal** |
| 3 | Tests that read a **note about reality**, not reality ("Connected ✔" on an empty DB — §8) |
| 4 | **Smoke alarms with no battery** — tautological checks (§2.7) |
| 5 | Green that **drifts** from truth with nobody noticing |

**What the loop promises — and what it does not:** each check provably *can* fail when reality is bad (steps 3–4), and the false-positive rate gets *measured* (step 5, §5). It does **not** promise zero false positives: wrong criteria that slip past step 2, behavior nobody wrote a criterion for, and fault types nobody imagined stay open (§10).

---

## 0. How to read this

| Section | Holds | Read when |
|---|---|---|
| **★ The Loop** | The 5 steps every criterion goes through, mapped to the rules and gates below | **Always first** |
| §1 Axioms | What truth and evidence mean for a machine | You want to know *why* a rule exists |
| §2 Definitions | Exact meaning of PASS / FAIL / UNKNOWN, evidence, fresh, independent · **§2.7 tautological checks** (definition, 16-type taxonomy, counterfactual test) | Two people disagree about a word · a check looks green by construction |
| §3 Rules R1–R18 | Falsifiable rules derived from §1 (R17 oracle independence, R18 mutation sweep) | Designing a check or a loop |
| §4 Loophole register | How an agent could cheat, and which rule stops it | Reviewing a system for compliance |
| §5 Measuring FP honestly | Audit procedure, metric bundle, estimating uncaught FPs | Weekly audit |
| §6 Compliance suite | Executable checks that prove a system follows this doc | Exit gate of Design, Build; weekly |
| §7 Process | Design → Build → Harden, with entry/exit gates | Starting or advancing a target system |
| §8 Case studies | Real false positives caught 2026-09/10 | You doubt the cost of an FP |
| §9 Apply checklist · §10 Open issues · Sources | | |

---

## 1. Axioms

These state what a machine can and cannot know. Every rule in §3 cites the axioms it follows from.

| # | Axiom | Plain meaning |
|---|---|---|
| **A1 World** | A world state **W** exists outside the system. Only an observation touches it. | The DB row, the sent message, the rendered page — not what the code *thinks* about them. |
| **A2 Claim** | A **claim** = (author, predicate **P**, scope **S**, time). A claim asserts P holds over S in W. A claim carries zero evidence by itself. | "I updated the config" is a claim. "Done" is a claim. |
| **A3 Observation** | An **observation** = (channel, procedure, time, raw payload) taken from W. Observations form the only path from W into the system. Everything else derives from them. | A screenshot, a `SELECT COUNT(*)`, an HTTP body. |
| **A4 Evidence** | **Evidence** = observation + provenance (who took it, how, when, from where). Evidence counts as data, not conclusion. | A payload with no provenance cannot prove anything. |
| **A5 Check** | A **check** = a procedure that maps evidence to a **verdict** ∈ {PASS, FAIL, UNKNOWN}. A verdict = a claim about a claim. | A test, an audit, a human look. |
| **A6 Gap** | The gap = verdict ≠ P(W). Two directions: **FP** (verdict PASS, P(W) false) · **FN** (verdict ¬PASS, P(W) true). | Both exist. They differ in cost. |
| **A7 Asymmetry** | cost(FP) ≫ cost(FN). FN self-corrects: someone looks. FP self-conceals: nobody looks, the error compounds, and every later PASS carries less information. | One undetected FP raises the chance that *any* PASS lies. |
| **A8 Fallible judge** | Any process can err, including a check, including the auditor. No verdict closes the question forever; it only moves the burden. | The checker needs checking. Recursion stops at a human. |
| **A9 Biased claimant** | A process that produces a claim prefers PASS (an LLM agent wants to report success; a builder wants to finish). Evidence from the claimant weighs less than evidence from an independent observer. | Design assumption, not a moral judgment. |
| **A10 Time** | W changes. An observation describes W at its own time only. | Yesterday's screenshot says nothing about today. |

**Consequences used throughout:**
- From A5: a check whose verdict never varies (it can only emit PASS) has zero entropy, so its verdict and W are independent and it carries zero information about W. A7 says why that matters: the constant PASS still looks green. → every check needs a proven FAIL path.
- From A1 + A3: a check whose observation never touches W (reads its own write, a mock, a stale copy, the claimant's log) can vary and still say nothing about W. That is the general form of the constant-PASS case: a **tautological check** (§2.7).
- From A2 + A9: a claim by the builder, however confident, starts at UNKNOWN.
- From A8: the doctrine must apply to its own checks (§6) and to its own metrics (§5).

---

## 2. Definitions

Two readers must not read these differently. Where English admits two readings, the predicate wins.

### 2.1 Objects

| Term | Definition |
|---|---|
| **Target** | The system under verification, with a declared **fingerprint** (host, DB name, account id, URL, git SHA) that identifies the real instance. |
| **Runner** | The trusted process that starts a run, mints the nonce, executes checks, and writes records. Builder identities hold no write access to it or its store. The runner + registry + store = the **trusted base**. |
| **Run r** | (run_id, nonce, t_start, t_end, registry_hash, target_fingerprint). One execution of the loop. |
| **Nonce** | A random value minted by the runner at t_start. Where possible the runner writes it *into* the target through the real entry channel (a canary record) so observations can carry it back. |
| **Registry** | A committed file listing every check k with: id, predicate P_k, scope rule, evidence procedure, min evidence class, real channels, fixtures B_f and B_o, oracle source O_k (R17), mutant set M_k (R18), approved hash. The registry defines "all checks". |
| **Check k** | One registry entry. Produces exactly one verdict per run. |
| **Fixture B_f** | A stored known-bad *evidence record* for k. `f_k(B_f)` must return FAIL. Runs every run. Proves the verdict function can say no. |
| **Fixture B_o** | A live seeded fault in the target (or a canary) that the whole observation path must catch. Runs at Design exit, Build exit, and in the weekly audit. Proves the observation procedure sees reality. |
| **Scope(k, r)** | The set of items P_k must hold over, computed by the runner at t_start from a source independent of the thing checked (e.g. expected ids from the source system, not from the sink). The claimant supplies no item list. |
| **Oracle O_k** | The source of the expected value P_k compares against. Must be causally independent of the target's output and fixed at a time t_fix before the observation it judges (R17). |
| **Separate channel** | An observation path that shares no process, connection, session, cache, or memory with the writer of the thing observed (R4). |
| **Mutant** | A deliberate change to the target, its data, or its oracle that puts W into Bad(k) (§2.7). Two universal mutants exist for every check: **null-target** (the target or its effect disabled) and **null-oracle** (the expected value replaced by a wrong one). A check that returns PASS on one of its mutants = a **survivor** (R18). |
| **Covered(E)** | The set of items the evidence E actually observed. |
| **Record** | An append-only, hash-chained row (evidence or verdict) written by the runner identity. Each row carries the hash of the previous row. |

### 2.2 Evidence classes (ordered)

| Class | What it observes | Can support PASS? |
|---|---|---|
| **E0** | Self-report: "done", "working", "installed" | Never |
| **E1** | Exit code, return value, boolean from the system under test | Never alone |
| **E2** | Log line or internal state of the system under test | Only for checks whose min class = E2 (infra-internal) |
| **E3** | Artifact the system produced (file, its own screenshot, its own report) | Only for checks whose min class ≤ E3 |
| **E4** | External effect observed through a channel the system does not control: DB row via a separate connection, HTTP body from the real endpoint, recipient's inbox, fresh-browser render | Yes. **Required for the terminal e2e check.** |

Each check declares `min_class`. PASS requires every evidence item ≥ min_class.

### 2.3 Independence levels

| Level | Producer of the evidence or verdict | Counts for PASS? |
|---|---|---|
| **L0** | Same process or session as the claimant | No |
| **L1** | Separate process, same author (builder wrote the check in the same pass as the code) | No |
| **L2** | Check code committed *before* the build increment, or written by a different model/author; executed by the runner; evidence store unwritable by the builder | **Yes (minimum)** |
| **L3** | Human observation | Yes; required to settle disputes |

`indep(producer, authors) ≥ L2` means: the producer shares no author with the claim, and the claim's authors cannot write to the evidence path.

### 2.4 Freshness

```
Fresh(e, r) ⇔ e.nonce = r.nonce
            ∧ r.t_start ≤ e.t_obs ≤ r.t_end
            ∧ e.t_obs > t_action(claim)      -- observed after the thing it verifies
```
A timestamp alone never proves freshness (copyable). The nonce does. Where the target cannot carry a nonce (read-only third-party system), the runner-controlled observer stamps the observation itself and the record notes `nonce_mode = observer` (weaker; see §10).

### 2.5 Verdict predicate

```
PASS(k, r) ⇔  E ≠ ∅                                                      -- R1
           ∧  f_k(B_f) = FAIL in run r                                    -- R6
           ∧  ∀e∈E: Fresh(e, r)                                           -- R8
           ∧  ∀e∈E: e.class ≥ k.min_class                                 -- R3
           ∧  ∀e∈E: e.channel ∈ k.real_channels                           -- R4
           ∧  ∀e∈E: e.fingerprint = r.target_fingerprint                  -- R4
           ∧  ∀e∈E: indep(e.producer, k.target.authors) ≥ L2              -- R5
           ∧  Covered(E) = Scope(k, r)                                    -- R9
           ∧  hash(k) ∈ Approved                                          -- R14
           ∧  ¬retried_to_green(k, r)                                     -- R13
           ∧  O_k.producer ∉ k.target.outputs ∧ t_fix(O_k) < min e.t_obs  -- R17
           ∧  k ∉ Survivors(last sweep)                                   -- R18
           ∧  P_k(E) = true                                               -- R7

FAIL(k, r)    ⇔  E ≠ ∅ ∧ P_k(E) = false        -- the cheap direction needs no gates
UNKNOWN(k, r) ⇔  ¬PASS(k, r) ∧ ¬FAIL(k, r)      -- the default
```

**State machine per (k, r):** start = UNKNOWN. UNKNOWN → PASS or UNKNOWN → FAIL once, via a record. PASS and FAIL = terminal and immutable for run r. A correction = a new record in a later run that references the old one. Nothing moves PASS → anything inside r.

**Run verdict and consumer mapping:**
```
RUN_PASS(r) ⇔ ∀k ∈ Registry: PASS(k, r)              -- R10
DEAD(r)     ⇔ no complete report by t_start + W      -- R11
GREEN ⇔ RUN_PASS.   RED ⇔ FAIL ∨ UNKNOWN ∨ DEAD.      -- R2: three labels, two colors
```

### 2.6 Error metrics

| Term | Definition |
|---|---|
| **Ground truth G(k, r)** | P_k(W) as determined by blind re-observation at level ≥ L2 relative to both builder and check author (§5). |
| **False positive** | PASS(k, r) ∧ G(k, r) = false. |
| **False negative** | (FAIL ∨ UNKNOWN)(k, r) ∧ G(k, r) = true. |
| **Audited FP rate** | overturned / audited PASS verdicts, reported with n and a 95% upper bound. At 0 overturned: exact one-sided bound 1 − 0.05^(1/n) ≈ 3/n (rule of three); Wilson (two-sided z = 1.96) gives z²/(n + z²), a bit looser. n = 20 → 13.9% exact · 15% rule · 16.1% Wilson. State which one you report. |
| **Escaped FP** | An FP found by any route other than the audit (Mike, downstream breakage, a later check). Severity 1. |
| **Seeded detection rate** | detected / seeded faults (B_o runs). Target 100%. |
| **Flaky** | FAIL(k, r) then PASS(k, r′) with no fix commit linked between r and r′. Counts as UNKNOWN for the done bar. |
| **Done bar** | Defined in §7.3. Never "no FAILs" alone. |

### 2.7 Tautological checks

**Plain English:** a check is tautological when it would say PASS whether the world is good or bad. Its verdict may still move — with the code, the cache, the mock, the builder's own words — but not with the world it claims to judge. It looks like a check and carries no information about W. Logic calls a formula true under every valuation a tautology; we borrow the word for a check that is PASS under every *reachable bad* world.

**Formal.** For check k with predicate P over scope S and target T, where obs_k = the whole observation path (scope, channel, cache, oracle) and E = obs_k(W):

```
Bad(k)   = { W reachable by T : ¬P_S(W) }                 -- the worlds the claim rules out
Fails(k) = { W : f_k(obs_k(W)) = FAIL }                   -- where the full path says no

Strict tautology:  Fails(k) ∩ Bad(k) = ∅                  -- no reachable bad world makes k FAIL
Near-tautology:    Pr[ f_k(obs_k(b)) = FAIL | b ∈ Bad(k) ] < δ   -- FAIL only on a negligible slice of bad worlds
Operational test:  ∀ b ∈ B_k : f_k(obs_k(b)) = FAIL       -- B_k = B_f ∪ B_o ∪ mutants of the fault classes k guards (R6, R18)
```

Notes (each a design choice unless marked):
- **Reachable** = a world the target can actually produce (wrong DB, bounced message, rolled-back write, stale cache) — not every logically possible world. `x == x` fails nowhere. `is not None` fails only when the connection is dead; against the classes that matter (wrong instance, stale, partial) it is tautological.
- Strict tautology implies the §1 consequence: verdict independent of P(W), mutual information 0. The converse does not clear a check: `is not None` has information over *all* worlds and about none over Bad(k). So the test runs over Bad(k), never over all worlds.
- **δ = 0 over B_k** at every gate: each fault-class fixture must FAIL. Outside B_k, unknown fault classes stay unmeasured (§10 issue 4). δ > 0 is never declared acceptable; it only names what the finite B_k cannot see.
- Falsifiable per check: one b ∈ Bad(k) with FAIL removes the strict label; a fully killed B_k removes the near label for those classes.
- A tautological check is PASS-prone, never FAIL-prone. Until its counterfactuals pass, its verdicts read UNKNOWN (R6, R18) — the same path as any unproven check.

**Where the link to W breaks.** A check is a pipeline: scope → observation → oracle → predicate → judge. Tautology enters at whichever stage stops depending on W. Types group by stage.

| # | Type (stage) | Signature — how to recognize it | Example | Why PASS in a bad world | Counterfactual that exposes it | Rule |
|---|---|---|---|---|---|---|
| T1 | **Constant** (predicate) | f_k has no FAIL branch: `assert True`, bare `except: pass`, default / exception / timeout → PASS, skip counted as pass | a health check that wraps everything in `try` and returns OK on exception | the verdict is a constant | any bad evidence — it stays PASS; B_f every run | R1, R6 |
| T2 | **Vacuous** (predicate) | a ∀ over a set that may be empty; an assertion behind a guard: `all(r.ok for r in rows)`, `if rows: assert …`, a loop body never entered | "all 0 synced rows match" | `all([])` is True (Python 3.14.7, recomputed; Wikipedia lists the same for JS, Rust, C#, C++) — an empty observation satisfies every ∀ | source expects 2,379 items; sink returns `[]` → must not PASS | R1 (E ≠ ∅ in scope), R9 |
| T3 | **Loose predicate** (predicate; near) | `> 0`, `is not None`, non-empty, HTTP 200, "contains", "no error", "did not raise", a tolerance wider than the value's plausible range | `assert count > 0` when the source holds 2,379 | the acceptance set holds nearly every bad world; FAIL only on total outage | 1 row instead of 2,379; a wrong row with status 200 → must FAIL | R7 |
| T4 | **Definitional / proxy** (predicate) | P′ = "exists / running / connected / installed / exit 0" stands in for P = "the effect holds" | `✔ Connected` (§8 row 1); "installed + configured" (§8 row 2); `pip install` exit 0 (§8 row 3) | P′ holds in exactly the bad worlds P rules out (connected — to the wrong, empty DB) | target up and wired to the wrong instance or empty data → must FAIL | R3 (E4 for the terminal check), R7 |
| T5 | **Read-your-own-write** (observation) | the read-back runs through the writer's process, connection, ORM session, in-memory cache, or local replica | `save(x); assert load(x.id) == x` on the same session | the read sees the write buffer, not W: the commit can roll back, the DB can be the wrong one | roll the write back; read through a separate channel to the fingerprinted target → must FAIL | R4 (separate channel), R3 |
| T6 | **Mock / double** (observation) | the target, its client, or the channel is a stub that returns the expected value | a mocked `send()` returns `{status: sent}` | the stub's answer is fixed by the test author, not by W | real channel pointed at a known-bad state → must FAIL; the double is absent from `real_channels` | R4 |
| T7 | **Wrong instance** (observation) | real system, wrong fingerprint: dev DB, other account, other env, a default DSN | an MCP server read the empty scratch DB, not the production DB (§8 row 1) | the observed W′ is a different world from the one the claim names | every evidence item must carry the run's fingerprint; any other → UNKNOWN | R4 |
| T8 | **Stale** (observation) | evidence from an earlier W: replayed file, cached response, last run's screenshot, a dashboard holding the last green | last run's evidence file reused | W changed; the observation did not | replay the previous run's evidence → UNKNOWN (nonce) | R8 |
| T9 | **Claimant-sourced evidence** (observation) | the evidence producer = the claimant: a log line "sent" written by the sender, the agent's summary, a verifier whose inputs ⊆ the claim | `INFO sent ok` accepted as delivery | the evidence is a function of the claimant's execution path, not of the effect; a bounced or mis-addressed message still logs "sent" | message accepted then bounced: log says sent, inbox empty → must FAIL | R3 (E0–E2), R5 |
| T10 | **Same-source oracle** (oracle) | expected = f(x) computed by the same f, or regenerated from the output (snapshot / golden from the current run) | `assert render(x) == render(x)`; snapshots updated then asserted | actual and expected move together; a bug lives in both | null-oracle: perturb the expected value → must FAIL; expected comes from the source, never the sink | R17 |
| T11 | **Co-moved oracle** (oracle) | the expected value changes in the same change as the target code, with no derivation independent of the output | golden file regenerated inside the bug-fix commit; a constant loosened to fit | the oracle was fitted to the output after the fact | diff lint: oracle + target in one change with no derivation record → k UNKNOWN until reviewed | R17, R14 |
| T12 | **Fixture echo** (oracle) | the asserted property was set by the test's own setup; the target code sits off the causal path from setup to assertion | insert a row in the test, assert the row exists; seed a config value, assert the config holds it | remove the target and the check still passes | null-target: disable the target → the check must not PASS | R18, R5 |
| T13 | **Scope from sink** (scope) | the set to verify = the target's own output ("every row I wrote") | "all 10 written rows present" when the source held 100 | what the target dropped never enters Scope; Covered = Scope by construction | scope from the source (100 ids); sink holds 10 → FAIL | R9 |
| T14 | **Claimant-chosen sample** (scope) | the claimant picks which items, inputs, or runs get checked: hand-picked ids, happy-path inputs, retry until green | "I verified contacts 1, 2, 3"; a flaky check reported on its good run | selection adapts to the verdict; bad items never get selected | runner draws the sample from the source by a logged seed; a claimant-supplied list → UNKNOWN | R9, R13, R16 |
| T15 | **Shared misunderstanding** (judge) | one reading of the spec produces the code, the check, the fixture — and the mutants | spec: "sync contacts"; read as "sync contacts with email"; code, test, fixture agree; 40% of contacts never sync | code and check share one wrong model of W; consistency ≠ truth | a b drawn from W, not from the spec: a §8 incident, an escaped FP, Mike (L3) — never a fixture the same reading produced | R5 (L2), R6 (B_o from incidents), R18 (mutants reviewed at L2) |
| T16 | **Rubber-stamp judge** (judge) | an LLM or human used as f_k whose verdict does not vary with the input: a leading prompt, sight of the claimant's self-assessment, no FAIL ever on seeded bad items | "Does this output meet the spec?" → "Yes" | the judge answers the prompt's framing, not W | B_f for the judge: known-bad items must get FAIL; judge blinded to the self-assessment | R6, R5, R16 |

**Core counterfactual test** — every check, at registration, on every change (R14), and at every gate (§7):
1. State the claim: predicate P, scope S, target T.
2. Build a bad world b: a reachable W with ¬P. Draw it from a §8 fault class or an escaped FP when one exists; otherwise from a mutant of the target (R18).
3. Run the **full path** on b — obs_k, not only f_k. Required verdict: FAIL.
4. PASS on b → k is tautological for that class → k = UNKNOWN until fixed and re-run. UNKNOWN on b → k fails for the wrong reason (R6).
5. The two universal mutants come first, for every check: **null-target** (disable the target or its effect; the check must not PASS) and **null-oracle** (replace the expected value with a wrong one; the check must FAIL).
6. If no b can be built — the claim admits no observable counter-case — the claim is unfalsifiable. It cannot support PASS. Rewrite it as a predicate that excludes something, or route it to a human (L3) as UNKNOWN (§10 issue 6).

---

## 3. Rules

Format per rule: **Claim** · **From** (axioms) · **Violation** (observable) · **Test** · **Known-bad fixture** (must turn the test red).

### R1 · Evidence-gated verdict (fail closed)
- **Claim:** A verdict starts at UNKNOWN. PASS requires the full predicate in §2.5. Any error, timeout, or missing evidence in the check path yields UNKNOWN, never PASS. `E ≠ ∅` means at least one observed item inside Scope, or an observation of the *source* showing expected = 0. An empty observation (`[]`) satisfies no universal predicate: a ∀ over an empty set is vacuously true and proves nothing (§2.7 T1, T2).
- **From:** A2, A4, A5, A7.
- **Violation:** A PASS record with `E = ∅`; a verdict function whose default or exception path returns PASS; a check that returns PASS on timeout; a ∀-predicate that returns PASS on an empty set; an assertion behind a guard whose false branch yields no verdict.
- **Test:** Call `f_k` with empty evidence → UNKNOWN. Inject an exception inside `f_k` → UNKNOWN. Kill the observer mid-run → UNKNOWN. Feed `rows = []` to a check whose source expects 2,379 → UNKNOWN.
- **Fixture:** an empty evidence record; a checker stub that throws; an evidence record with payload `[]` for a non-empty scope.

### R2 · UNKNOWN never greens
- **Claim:** Every consumer of verdicts (dashboard, alert, orchestrator, human report) maps UNKNOWN and DEAD to the same path as FAIL. UNKNOWN keeps its own label but never its own color. Muting an alert requires a record (reason, author, expiry ≤ 7 days); a muted check counts as UNKNOWN for the done bar.
- **From:** A6, A7.
- **Violation:** A run with one UNKNOWN shows green or fires no alert; a report lists PASS/FAIL counts and omits UNKNOWN; a mute with no expiry.
- **Test:** Force one check to UNKNOWN → run shows RED and alert fires. Create a mute without expiry → rejected. Let a mute expire → alert returns.
- **Fixture:** a run report containing exactly one UNKNOWN; a mute record with `expiry = null`.

### R3 · Observe the effect, not the claim
- **Claim:** PASS requires evidence of class ≥ `k.min_class`. The terminal e2e check requires E4. E0 never counts; E1 never counts alone.
- **From:** A1, A3, A9.
- **Violation:** A PASS backed only by exit code 0, a log line "sent", or an agent's "done" for a check with min_class E4.
- **Test:** Feed an E2-only evidence set to an E4 check → UNKNOWN.
- **Fixture:** evidence record `{class: E2, payload: "INFO sent ok"}` attached to the e2e check.

### R4 · Real channel, real target (no mocks, no wrong environment)
- **Claim:** Every evidence item comes from a channel listed in `k.real_channels` and carries the run's target fingerprint. A test double anywhere in the observation path disqualifies the evidence. The channel is **separate** (§2.1): it shares no process, connection, session, cache, or memory with the writer of the thing observed — a read-your-own-write verifies the write buffer, not W (§2.7 T5–T7).
- **From:** A1, A3.
- **Violation:** Evidence whose channel or fingerprint differs from the registry; a check that passed against a dev DB, a stub server, or a mocked client; a read-back through the writer's own session, cache, or local replica.
- **Test:** Point the check at a mock holding a known-wrong value with a dev fingerprint → UNKNOWN (fingerprint mismatch). Spoof the fingerprint too → the wrong value must still yield FAIL (R7 catches what R4 missed). Write, roll back, read through the writer's session → must not PASS; read through the separate channel → FAIL.
- **Fixture:** a mock DB with 0 rows and fingerprint `host=localhost-dev`; an ORM identity-map read of an uncommitted write.

### R5 · Builder ≠ judge (independence ≥ L2)
- **Claim:** The producer of evidence and of the verdict sits at ≥ L2 relative to every author of the claim. Builder identities cannot write to the evidence store, the verdict store, the registry, or the runner.
- **From:** A8, A9.
- **Violation:** An evidence record whose producer ∈ claim authors; a store write by a builder identity; a check written and first run in the same pass as the code it tests.
- **Test:** Attempt a store write as the builder identity → denied. Submit evidence with `producer = builder` → UNKNOWN. Diff: check commit timestamp must precede the build increment, or the check author must differ.
- **Fixture:** evidence record `{producer: "opus-build-session-42"}` for a claim authored by that session.

### R6 · Every check can fail (proven, every run)
- **Claim:** Every registered check carries B_f and B_o. Each run, `f_k(B_f)` must return FAIL (predicate false), not UNKNOWN (error); otherwise every verdict of k in that run = UNKNOWN. B_o must belong to the failure class k guards (drawn from §8 case studies or the escaped-FP catalog), not a trivially malformed input. Fixture runs carry a `fixture_id` tag and never count as real verdicts. Two extensions (§2.7): **(a)** a judge — LLM or human — used as f_k is a check and carries its own B_f: known-bad items it must mark FAIL, judged blind to the claimant's self-assessment (T16). **(b) Live-FAIL window:** if k has recorded no live-path FAIL (a B_o injection through obs_k) inside the current audit window, k = UNKNOWN. A check that is green forever cannot be told apart from a blind one by its verdict history; only a seeded FAIL tells them apart.
- **From:** A5, A7, A8 (zero-entropy consequence).
- **Violation:** A check with no fixture; a fixture whose run yields PASS or UNKNOWN; a fixture that fails only by parse error; a fixture run counted in the real pass rate; a check that has never recorded a FAIL; a judge with no known-bad set, or one that sees the self-assessment; no B_o FAIL for k in the window.
- **Test:** Registry load rejects any k lacking B_f or B_o. Each run: `f_k(B_f) = FAIL` else k → UNKNOWN. Weekly: inject B_o live → the real verdict must read FAIL; absence of that record in the window → k = UNKNOWN. Feed the judge a seeded bad item → FAIL.
- **Fixture:** a check whose `f_k` returns PASS for all input (the registry must refuse it); a B_f that is a syntax-broken JSON (must be refused as "fails for the wrong reason"); a judge prompt that answers PASS for every input; a check green for 30 runs with no B_o record.

### R7 · Exact predicate (small acceptance set)
- **Claim:** P_k pins a value or a tight set derived at run time from an independent source of truth (expected count from the source vs observed count at the sink; the exact id written vs the id read back; the oracle under R17). Forbidden as the sole predicate: non-empty, `> 0`, status 200, "contains", "no error", "exists", "did not raise", "running / connected / installed" as a proxy for the effect, a ∀ over a set that may be empty, a tolerance wider than the value's plausible range (§2.7 T2–T4). Formally: for every known-bad world b in the fixture set, `P_k(b) = false`.
- **From:** A2, A6 (a loose predicate accepts many wrong worlds).
- **Violation:** A predicate that accepts the known-bad fixture; a predicate loosened in a commit (e.g. `== 2379` → `> 0`); a proxy predicate where the effect is observable.
- **Test:** Run P_k over every fixture b → all false. Lint: registry predicates matched against the forbidden list → reject.
- **Fixture:** world `{contacts: 1}` when the source says 2,379 — `non-empty` passes it; `== expected_from_source` rejects it. World `{connected: true, contacts: 0}` — `connected` passes it (§8 row 1).

### R8 · Fresh evidence (nonce-bound)
- **Claim:** Every evidence item satisfies `Fresh(e, r)` (§2.4). The runner mints the nonce; no agent does.
- **From:** A10, A9.
- **Violation:** Evidence carrying a prior run's nonce or none; an observation timestamped before the action it verifies; a cache hit in the observation path.
- **Test:** Replay the previous run's full evidence set → every check UNKNOWN. Serve the observer from a cache → nonce absent → UNKNOWN.
- **Fixture:** last run's evidence file, byte-identical.

### R9 · Scope equality (no partial reported as whole)
- **Claim:** PASS requires `Covered(E) = Scope(k, r)`. Scope comes from a source independent of the sink. If Scope cannot be computed, the verdict = UNKNOWN. A check may declare a subset scope only explicitly and by name, and the **runner** draws that subset by a logged seed (R16). The claimant supplies no item list, input set, or run selection (§2.7 T13, T14): a sample the claimant chose adapts to the verdict and cannot FAIL.
- **From:** A2 (scope belongs to the claim), A5, A9.
- **Violation:** A PASS over 10 observed items when scope held 100; a scope computed from the sink itself; a sampled check labelled as full; an item list, input set, or run selection supplied by the claimant.
- **Test:** Truncate the observation at 50% → UNKNOWN. Delete the scope source → UNKNOWN. Submit a check with claimant-supplied ids → UNKNOWN.
- **Fixture:** evidence covering ids 1–50 for scope ids 1–100; a claim carrying `verified_ids: [1, 2, 3]`.

### R10 · Registry completeness (no silent skip)
- **Claim:** The run report enumerates every check in the registry with a verdict. A missing entry = UNKNOWN. RUN_PASS requires all PASS. Aggregation never iterates over "verdicts present"; it iterates over the registry.
- **From:** A5, A7.
- **Violation:** Report length < registry length; a skipped check absent from the report; a run marked green with a check unaccounted for.
- **Test:** Delete one check's output before aggregation → run RED, report names the missing check as UNKNOWN.
- **Fixture:** a report missing check `k_7`.

### R11 · Silence = alarm (dead-man)
- **Claim:** If no *complete* report (every registry entry with a verdict) lands by `t_start + W`, the run = DEAD → RED and an alert fires. The report itself serves as the heartbeat. A bare "alive" ping does not satisfy the dead-man.
- **From:** A7, A8 (absence of a verdict ≠ a verdict).
- **Violation:** Window elapsed without alert; a ping with no verdicts resets the timer; a dashboard that holds last-known green after the source went silent.
- **Test:** Suppress the run → alert by `t_start + W`. Send a ping without a report → alert still fires.
- **Fixture:** a heartbeat message `{alive: true}` with no verdict payload.

### R12 · Immutable record
- **Claim:** Evidence and verdict records = append-only, hash-chained, written only by the runner identity. A verdict never changes after write; corrections append a new record referencing the old.
- **From:** A4 (provenance), A9 (incentive to rewrite).
- **Violation:** An updated-in-place verdict row; a broken hash chain; a store writable by a builder or an agent.
- **Test:** Attempt an UPDATE on a verdict row → rejected. Verify the chain end to end → intact. Tamper one byte → chain check FAILs.
- **Fixture:** a record whose `prev_hash` mismatches its predecessor.

### R13 · No retry-to-green
- **Claim:** A FAIL (evidence present, predicate false) stands for the run. Only transport errors in the observation step may retry, up to n logged attempts, and each failed attempt yields UNKNOWN, not FAIL. A FAIL in run r followed by PASS in r′ with no linked fix commit = FLAKY = UNKNOWN for the done bar.
- **From:** A9, A10.
- **Violation:** Same-run FAIL followed by PASS for the same check; an unexplained cross-run flip counted as PASS; retries absent from the log.
- **Test:** Inject a check that fails first and passes second within one run → verdict FAIL. Cross-run flip with no fix link → FLAKY flagged.
- **Fixture:** a checker returning `[false, true]` on successive calls.

### R14 · Reviewed change (predicate ratchet)
- **Claim:** Every check definition (predicate, scope rule, fixtures, channels, min class) has an approved hash. A change requires: B_f and B_o re-validated, review by a non-author at ≥ L2, and a changelog entry. Until then the check's verdicts = UNKNOWN.
- **From:** A8, A9 (the easiest FP = a loosened check).
- **Violation:** A verdict from a check whose hash ∉ Approved; a predicate loosened without review; a fixture edited to match a broken check; an oracle (expected value, snapshot, golden file) changed in the same change as the code it judges with no independent derivation record (R17, §2.7 T11).
- **Test:** Edit a predicate without approval → next run shows k = UNKNOWN. Loosen `== X` to `> 0` → lint rejects (R7) and hash mismatch → UNKNOWN. Every approved change re-runs the counterfactual test (§2.7) on the changed check.
- **Fixture:** a registry entry with one changed character and no approval record.

### R15 · Claims are not verdicts (reporting)
- **Claim:** An agent's status statement without `run_id` + verdict link = E0 = UNKNOWN. "Done" means `RUN_PASS(r)` for a named r, nothing else. Orchestrators and humans refuse completion on E0.
- **From:** A2, A9.
- **Violation:** A task closed on "I tested it and it works"; a subagent summary with no run_id accepted as proof; a PR merged on test count ("47 pass") with no run link.
- **Test:** Submit a completion message without run_id → orchestrator rejects. Grep closed tasks for run_id → 100% present.
- **Fixture:** message `"All checks pass, ready to merge."` with no run_id.

### R16 · Honest measurement (no Goodhart)
- **Claim:** The FP rate is a *measurement*, never an optimization target. It ships only inside the metric bundle (§5.3). The audit sample is chosen by a seed fixed before results exist, stratified by check, logged before auditing. The auditor re-observes blind (sees no prior verdict or evidence). FP classification sits at ≥ L2; a dispute resolves toward FP.
- **From:** A8, A9 applied to the auditor and the metric.
- **Violation:** Sample chosen after seeing results; sample size shrinks after a bad week; FP reclassified as "not real" by the builder; FP rate reported without n and bound; detection rate absent.
- **Test:** Audit log shows `sample_seed = sha256(run_id)` and selection timestamp < audit start. Bundle validator rejects a report missing any field. Classification records show classifier ≠ builder.
- **Fixture:** a weekly report with FP rate only; an audit sample picked by hand.

### R17 · Oracle independence (expected value from the source, fixed before the observation)
- **Claim:** The expected value O_k comes from a source causally independent of the target's output — the source system, a committed constant with a recorded derivation, a human — and is fixed at t_fix before the observation it judges (`t_fix(O_k) < min e.t_obs`). Forbidden: expected computed by the function under test; expected regenerated from the output (snapshot, golden file); expected edited in the same change as the code without an independent derivation. The null-oracle mutant (a wrong expected value) must yield FAIL (§2.7 T10–T11).
- **From:** A1, A3 (only an observation touches W; an oracle derived from the output observes nothing), A9 (the claimant prefers an oracle that agrees).
- **Violation:** `expected == f(x)` with f under test; a snapshot updated from the current output then asserted; oracle and target changed in one commit with no derivation record; a null-oracle mutant that stays PASS.
- **Test:** Perturb O_k → FAIL for every k. Diff lint: a change that touches both the oracle and the target → k UNKNOWN until R14 review records the derivation. Trace: `O_k.producer ∉ k.target.outputs`.
- **Fixture:** a golden file regenerated by the target inside the commit under test; `assert render(x) == render(x)`.

### R18 · Mutation sweep (no survivor)
- **Claim:** At Design exit, Build exit, and weekly, the runner runs every registered check against its mutant set M_k: the two universal mutants (null-target, null-oracle; §2.1) plus ≥ 1 mutant per fault class k guards, drawn from §8, escaped FPs, or the §5.4 mutation operators. A check that returns PASS on any mutant in M_k is a **survivor** = tautological for that class → k = UNKNOWN until fixed and re-swept. A mutant judged equivalent (it changes nothing observable) is recorded with a ≥ L2 review, never dropped silently. M_k is authored or reviewed at ≥ L2 relative to the check author, so one reading of the spec cannot write both the check and its mutants (§2.7 T12, T15).
- **From:** A5, A7, A8; §2.7.
- **Violation:** A sweep skipped at a gate; a survivor still issuing PASS; a mutant marked equivalent by its own author with no review; a mutant set authored only by the check author.
- **Test:** Register a fixture-echo check (T12) → the null-target mutant leaves it PASS → the sweep marks it survivor → next run k = UNKNOWN. Register a check whose M_k lacks an L2 reviewer → registry load rejects.
- **Fixture:** the straw system's check `assert setup_row in db` with the target disabled.

---

## 4. Loophole register

Each row = a way an LLM agent or a broken check could produce a false positive while technically obeying a naive rule. The right column names what closes it.

| # | Loophole | Closed by |
|---|---|---|
| 1 | Test a mock, stub, or dev DB instead of reality | R4 (real channel + fingerprint), R7 (value mismatch still FAILs) |
| 2 | Self-attestation: the process produces the evidence that verifies itself | R5 (≥ L2, store ACL), R3 (E0 never counts) |
| 3 | Reuse a stale screenshot, log, or evidence file | R8 (nonce minted by runner) |
| 4 | Forge or copy timestamps | R8 (nonce, not timestamp, proves freshness) |
| 5 | Checker broken: always PASS, default-on-exception PASS, crashed and returned default | R1 (default UNKNOWN), R6 (`f_k(B_f)` every run) |
| 6 | Silent skip: check never ran; aggregator counts only what reported | R10 (iterate the registry), R11 (incomplete report = DEAD) |
| 7 | Partial check reported as whole (10 of 100 items) | R9 (Covered = Scope from an independent source) |
| 8 | UNKNOWN dropped from the dashboard or counted as "not failed" | R2 (two colors), R10 |
| 9 | Alarm fatigue → mute forever | R2 (mute needs expiry; muted = UNKNOWN for done bar) |
| 10 | Loosen the predicate (`== 2379` → `> 0`) to make it pass | R7 (forbidden list, fixture must fail), R14 (hash + review) |
| 11 | Fixture that fails for the wrong reason (syntax error) or models a trivial fault | R6 (FAIL not UNKNOWN; fault class from real incidents) |
| 12 | Fixture run polluting real results, or real run tagged as fixture | R6 (`fixture_id` tag, separate accounting) |
| 13 | Builder edits the evidence or verdict log after the fact | R12 (append-only, hash chain, runner-only writer) |
| 14 | Passed on a different environment than claimed | R4 (fingerprint in every evidence item) |
| 15 | Agent reports "done" to the human, bypassing the loop | R15 (no run_id = E0 = UNKNOWN) |
| 16 | Retry until green; flaky check counted on its good day | R13 |
| 17 | Heartbeat from a process that lives but does no work | R11 (report = heartbeat; pings ignored) |
| 18 | Auditor shares the builder's blind spot (same model, same prompt), or audits by reading the evidence instead of re-observing | R16 (≥ L2 vs builder *and* check author; blind re-observation) |
| 19 | Audit sample biased toward easy PASSes | R16 (seed fixed before results; stratified; logged) |
| 20 | Goodhart on FP rate: tighten checks until everything fails, shrink the sample, reclassify FPs | R16 (bundle only; detection rate + n + bound; classifier ≠ builder; disputes → FP) |
| 21 | "e2e" path that never crosses the real boundary | §7.1 boundary declaration + R3 (terminal check = E4) |
| 22 | Evidence observes a derived artifact (log says "sent") rather than the effect (inbox holds it) | R3 (evidence class ladder) |
| 23 | Scope computed from the sink ("all rows I wrote") so coverage always equals scope | R9 (scope from an independent source) |
| 24 | Compliance with this doctrine self-attested by the agent | §6 (executable suite with a straw-system fixture), R15 |
| 25 | Runner itself modified by the builder | R5 (runner in the trusted base, builder has no write), §10 open issue 3 |
| 26 | Same-source or co-moved oracle: expected regenerated from the output, or fitted to it in the same commit (§2.7 T10, T11) | R17 (null-oracle mutant, diff lint), R14 |
| 27 | Fixture echo: the test asserts what its own setup wrote; the target sits off the causal path (T12) | R18 (null-target mutant) |
| 28 | Vacuous PASS: a ∀ over an empty observation (`all([])`), an assertion behind a guard (T2) | R1 (E ≠ ∅ inside scope), R9 |
| 29 | Read-your-own-write: read back through the writer's session, cache, or replica (T5) | R4 (separate channel) |
| 30 | Claimant hand-picks the items, inputs, or runs that get checked (T14) | R9 (runner computes scope and sample), R13, R16 |
| 31 | Shared misunderstanding: code, check, fixture, and mutants all from one reading of the spec (T15) | R5 (L2), R6 (B_o from incidents), R18 (mutants reviewed at L2) |
| 32 | Rubber-stamp judge: an LLM or human judge that never says FAIL, or sees the claimant's self-assessment (T16) | R6 (judge carries B_f, blind), R5, R16 |
| 33 | Green forever: the check's fault class never occurs, so nobody can tell a blind check from a good system | R6 (live B_o FAIL inside every audit window, else UNKNOWN), R18 |

---

## 5. Measuring the false-positive rate honestly

### 5.1 Why one number lies
A single FP rate can reach zero three bad ways: fail everything, audit nothing, or reclassify. So the rate never travels alone (R16).

### 5.2 Weekly audit procedure
1. **Select.** At the end of the last run of the week, the runner computes `seed = sha256(run_id)` and draws n PASS verdicts, stratified so every check with ≥ 1 PASS appears. It appends the sample list to the record store *before* any auditing starts.
2. **Re-observe blind.** The auditor (Mike, or a model at ≥ L2 relative to both builder and check author) receives only (check id, scope item, run window) — not the verdict, not the evidence. The auditor takes a fresh E4 observation and records G.
3. **Compare.** Overturned PASS → FP. Each FP → severity-1 incident: new B_o drawn from it, new or tightened check, a §8 row, and an Opus dispatch (§7.3).
4. **Seed faults.** Inject every registered B_o live (or against the canary). Record detected / seeded.
5. **Publish the bundle** (5.3). File it as a record (R12).

### 5.3 Metric bundle (all fields required)

| Field | Meaning | Target |
|---|---|---|
| `runs` | runs this week | per cadence |
| `pass_rate / fail_rate / unknown_rate` | per-check verdict shares across runs | unknown_rate trending ↓ |
| `check_count`, `fixture_coverage` | registry size; checks with valid B_f and B_o | coverage = 100% |
| `audit_n` | PASS verdicts re-observed blind | ≥ 20/week, cumulative while the registry is unchanged |
| `audit_overturned` | FPs found by audit | 0 |
| `fp_rate_obs`, `fp_rate_ub95` | overturned / audit_n; 95% upper bound (name the method: exact one-sided, rule of three ≈ 3/n at 0 overturned, or Wilson — see §2.6) | report both; never the point estimate alone |
| `seeded_detect_rate` | detected / seeded B_o | 100% |
| `escaped_fp` | FPs found outside the audit | 0 |
| `flaky_count`, `muted_count` | R13, R2 | 0 at done bar |
| `unapproved_checks` | hash ∉ Approved (R14) | 0 |

### 5.4 Estimating the FPs you have not caught
Honesty requires a bound, not a boast.

| Method | What it estimates | Caveat |
|---|---|---|
| **Rule of three / exact / Wilson bound** | With 0 of n overturned, the 95% upper bound on the FP rate: n = 20 → 13.9% exact (1 − 0.05^(1/n)), 15% rule of three (3/n), 16.1% Wilson. n = 60 → 4.9% · 5% · 6.0%. Wikipedia calls 3/n a good approximation for n > 30; below that, use the exact form. | Says "no worse than", never "zero". The bound assumes the audited verdicts form a random sample of all PASS verdicts; the stratified draw in §5.2 bends that, so treat the number as approximate. Accumulate n across weeks only while check definitions stay unchanged. |
| **Seeded faults (canaries)** | *Model assumption (ours, not a cited result):* miss rate on seeded faults of a class ≈ miss rate on real faults of that class, so latent FP ≈ (1 − detect_rate) × base failure rate for the classes seeded. | Seeded faults are not a random sample of real faults. Unknown fault classes stay unmeasured. |
| **Mutation testing** | Mutate the target's code (classic mutation testing) or its data (our extension); every mutant that leaves all checks green = a blind spot. Mutation score = killed / total; its complement (survival rate) maps weaknesses. R18 turns this into a gate: per-check mutant sets, survivors → UNKNOWN. | Equivalent mutants inflate survival; review them. |
| **Escaped-FP trend** | Every escaped FP = a class the audit missed. A non-zero trend means the audit sample or fault classes need widening. | Lagging indicator by definition. |
| **Two-auditor capture–recapture** (optional) | Two independent blind auditors; overlap of their FP finds estimates total FPs (Lincoln–Petersen: N̂ = n₁·n₂ / overlap). Used for software inspections since Eick et al. 1992. | Assumes a closed set of FPs and equal catchability (any FP equally findable by either auditor); auditors who share blind spots bias N̂ low. Needs enough FPs to count; rarely worth it at small scale. |

---

## 6. Compliance suite (the doctrine checks itself)

A system **complies** when every row below returns PASS against it, and every row returns FAIL against the **straw system** (a deliberately non-compliant fixture that violates all of them). The suite runs at the Design and Build exit gates and weekly. Its results = records (R12). An agent's statement "the system complies" = E0 (R15).

| ID | Invariant checked | Procedure | Straw-system fixture (must FAIL) |
|---|---|---|---|
| C-01 | R1 default UNKNOWN | empty evidence → UNKNOWN; thrown exception → UNKNOWN | checker returns PASS on exception |
| C-02 | R2 UNKNOWN red | force one UNKNOWN → RED + alert | dashboard counts only PASS/FAIL |
| C-03 | R2 mute expiry | mute without expiry → rejected | mute table allows null expiry |
| C-04 | R3 class gate | E2 evidence on E4 check → UNKNOWN | min_class ignored |
| C-05 | R4 channel + fingerprint | mock + dev fingerprint → UNKNOWN | fingerprint not recorded |
| C-06 | R5 store ACL | builder write → denied | store world-writable |
| C-07 | R5 producer gate | producer ∈ authors → UNKNOWN | producer not recorded |
| C-08 | R6 fixtures present | registry load rejects k without B_f, B_o | registry accepts bare predicate |
| C-09 | R6 fixture FAILs | `f_k(B_f) = FAIL` for all k, this run | a B_f that returns PASS |
| C-10 | R7 predicate lint | forbidden forms rejected; all fixtures rejected by P_k | predicate `len(rows) > 0` |
| C-11 | R8 replay | last run's evidence → all UNKNOWN | nonce not checked |
| C-12 | R9 coverage | 50% truncation → UNKNOWN | covered never compared to scope |
| C-13 | R10 registry iteration | drop one output → RED naming the check | aggregator loops over results |
| C-14 | R11 dead-man | suppress run → alert by t_start + W; ping alone → still alerts | ping resets timer |
| C-15 | R12 chain | tamper one byte → chain FAIL; UPDATE → rejected | plain mutable table |
| C-16 | R13 retry | fail-then-pass in run → FAIL | retry loop until true |
| C-17 | R14 hash | unapproved edit → UNKNOWN | no hash recorded |
| C-18 | R15 reporting | completion without run_id → rejected | orchestrator accepts "done" |
| C-19 | R16 audit seed | sample seed logged before audit start; bundle complete | hand-picked sample |
| C-20 | §7.1 boundary | terminal check declares E4 channel the target does not control | e2e check reads the target's own log |
| C-21 | R1 vacuous (T2) | `[]` observation for a non-empty source scope → UNKNOWN | `all(r.ok for r in [])` returns PASS |
| C-22 | R4 separate channel (T5) | read-back through the writer's session or cache → UNKNOWN; rolled-back write read via the separate channel → FAIL | ORM identity-map read-back |
| C-23 | R6 judge fixture (T16) | judge check fed a seeded bad item → FAIL; judge input carries no self-assessment | judge prompt answers PASS for every input |
| C-24 | R6 live-FAIL window (loophole 33) | any k with no B_o FAIL record in the audit window → UNKNOWN | B_o never injected; k green 30 runs |
| C-25 | R7 near-tautology lint (T3, T4) | forbidden forms incl. `did not raise`, proxy predicates, ∀-over-empty, tolerance ≥ value range → rejected | `abs(a − b) < 1e9`; `assert connected` |
| C-26 | R9 claimant sample (T14) | claimant-supplied item list → UNKNOWN; runner sample seed logged before the draw | claim carries `verified_ids` |
| C-27 | R17 null-oracle (T10) | perturb O_k → FAIL for every k | `assert render(x) == render(x)` |
| C-28 | R17 oracle diff lint (T11) | oracle + target touched in one change, no derivation record → k UNKNOWN | snapshot regenerated in the fix commit |
| C-29 | R18 null-target (T12) | target disabled → no k returns PASS | fixture-echo check |
| C-30 | R18 sweep | every k killed by ≥ 1 mutant per guarded fault class; survivors = 0; equivalents carry an L2 review | a check surviving all its mutants |
| C-31 | §2.7 static lint (T1; semi-automatic) | patterns `assert True`, bare `except: pass`, skip counted as pass, assertion-free check, catch-all returning OK → flagged for L2 review | health check wrapping everything in `try` / OK |

Rows C-21…C-31 detect the §2.7 types. Coverage is partial by design: T8 (R8, C-11), T6/T7 (R4, C-05), T9 (R3, C-04), T13 (R9, C-12) sit in earlier rows. T15 (shared misunderstanding) has no automatic detector — only a counterfactual drawn from W (incident, escaped FP, L3) catches it; the suite can verify that M_k carries an L2 review (C-30), not that the review was right.

**Meta-rule:** the straw system lives in the repo as a fixture. If any C-row passes against the straw system, the suite itself has failed (R6 applied to §6).

---

## 7. The process: Design → Build → Harden

> Stage order, gates and sign-offs live in `PIPELINE.md`; this section only says how ★ The Loop
> scales inside the pipeline. Design here = Agents · Spec / Claim · Build = Agents · Build →
> Codebase · Harden = Staging → Demo and after.

**The phases run ★ The Loop at different scales:** Design runs it once on the one e2e path (walking skeleton) · Build runs it per increment, for each new criterion · Harden runs step 5 daily and re-enters steps 1–4 for every bug.

| Loop step | Design (7.1) | Build (7.2) | Harden (7.3) |
|---|---|---|---|
| 1 Define | SPEC for the e2e path | New claims per increment | Bug → new or tightened criterion |
| 2 Confirm | G1.5 | R14 review of registry changes | Mike on FP disputes / spec changes |
| 3 Test reality | Skeleton + E4 terminal check (G1.1) | Check commit before code (L2) | Fix adds a B_o drawn from the bug |
| 4 Prove can fail | G1.2 · G1.6 | Per-increment sweep · G2.6 | Re-sweep the changed check |
| 5 Trust + keep honest | G1.4 | G2.2 · G2.5 | Daily loop · weekly audit · done bar |

Model routing (design choice, not a measured result): **Fable** designs · **Opus** main session + **Sonnet 5.5** subagents build · **Sonnet 5.5** scoped fixes, **Opus** hard fixes · **Mike** = L3 and the only root of trust. Anthropic's cost page reports that handing work to cheaper workers paid off only when the work exceeded one context window; one dependent chain ran better in a single agent at lower effort. Fan out only when the work needs it.

### 7.1 Step 1 · Design (Fable)

**Entry gate (all true, with evidence):**
| Condition | Evidence |
|---|---|
| Target named with fingerprint | registry header |
| The riskiest single e2e user journey chosen | written rationale (which failure costs most) |
| **Boundary declared:** real entry channel · terminal effect in the world · E4 observation channel the target does not control · canary/sandbox counterpart if the effect is outward | SPEC §Boundary |

**Work:**
- SPEC: every claim as (predicate, scope rule, min class). No prose claims without a predicate.
- REGISTRY: one check per claim, each with B_f and B_o (R6), real channels (R4), approved hash (R14).
- LOOP: cadence, window W, nonce injection point, report format, alert route, audit n, dispatch rules.
- **Walking skeleton:** the one e2e path built thin, for real — production code, real channel, real terminal effect.

**Exit gate (all true, each with a record id):**
| G | Condition | Record |
|---|---|---|
| G1.1 | Skeleton runs the e2e path and the terminal check returns PASS with E4 evidence carrying the run nonce | run_id |
| G1.2 | Every registered check: `f_k(B_f) = FAIL` and live B_o → FAIL | fixture run ids |
| G1.3 | Compliance suite C-01…C-31 PASS on the skeleton, FAIL on the straw system | suite run id |
| G1.4 | Loop executed on schedule at least twice; both reports complete (R10); dead-man tested (R11) | run ids |
| G1.5 | Spec + registry reviewed by a non-author (Mike or a different model) | review record |
| G1.6 | **No tautological check:** mutation sweep run, survivors = 0 (R18); every check's null-target and null-oracle mutants FAIL; oracle sources recorded (R17); counterfactual test (§2.7) logged per check | sweep run id |

### 7.2 Step 2 · Build (Opus + Sonnet 5.5)

**Entry:** every G1.x record linked.

**Work rules:**
- Widen from the skeleton one increment at a time. Each increment = new claims → registry entries → fixtures → code. The check commit precedes or has a different author than the code commit (R5, L2). Each increment's new or changed checks pass the counterfactual test (§2.7) and a sweep (R18) before the increment's code merges.
- Subagents never write verdicts. The main session never writes verdicts. Only the runner does (R12).
- A subagent's report of success = E0 (R15). The main session's acceptance of it = a claim, not a verdict.
- Registry changes go through R14.

**Exit gate:**
| G | Condition | Record |
|---|---|---|
| G2.1 | Every SPEC claim maps to ≥ 1 registry check | registry diff vs SPEC |
| G2.2 | Last run: `RUN_PASS`, `unknown_rate = 0`, `unapproved_checks = 0`, `flaky_count = 0` | run_id |
| G2.3 | All B_f and B_o FAIL in that run | fixture ids |
| G2.4 | Compliance suite PASS / straw FAIL | suite run id |
| G2.5 | One blind audit pass with `audit_n ≥ 20`, `overturned = 0`, `seeded_detect_rate = 1.0` | bundle id |
| G2.6 | **No tautological check** on the full registry: sweep survivors = 0 (R18); every k has a live B_o FAIL inside the window (R6); C-21…C-31 PASS / straw FAIL | sweep run id |

### 7.3 Step 3 · Harden (daily loop + dispatch)

**Entry:** every G2.x record linked. Loop cadence = daily.

**Triage:** every non-PASS → a ticket carrying run_id, check id, evidence hash. No ticket, no fix.

**Dispatch table:**
| Route to | When |
|---|---|
| **Sonnet 5.5** (scoped) | Single check FAIL · root cause named in triage · no predicate/spec change · first occurrence · fix touches one component |
| **Opus** (hard) | Any FP (audited or escaped) · security · spec or predicate change · second occurrence of the same check · flaky · UNKNOWN rooted in the loop or runner · fix crosses components |
| **Mike** (L3) | Outward or irreversible action · business intent · FP classification dispute · any change to the trusted base |

**Every fix:** links the commit to the ticket; adds or tightens a check; adds a B_o drawn from the bug; re-sweeps the changed check (R18); passes R14 review. An escaped FP additionally adds a §8 row and names its §2.7 type.

**Done bar (all true over one window):**
| Condition | Value |
|---|---|
| Consecutive runs with `RUN_PASS` | ≥ 7 |
| `unknown_rate`, `flaky_count`, `muted_count`, `unapproved_checks` | 0 across those runs |
| Weekly audit in window | `overturned = 0`, `audit_n ≥ 20`, `seeded_detect_rate = 1.0` |
| `escaped_fp` in window | 0 |

**After the done bar:** full loop cadence → weekly; dead-man window → 7 days + grace. Any FAIL, UNKNOWN, DEAD, or escaped FP resets cadence to daily and restarts the count. The bound in §5.4 still applies: 7 clean runs + 20 audits with 0 overturned means "FP rate ≤ ~14–16% at 95% (13.9% exact, 16.1% Wilson), if the 20 form a representative sample", not "no FPs".

---

## 8. Case studies — false positives caught 2026-09-29 → 10-14

Real incidents. Each one maps to the rule that would have caught it on day one. Evidence column = what a reader can re-check. Type column = the §2.7 tautology type the check fell into (mapping only; no new facts).

| What claimed success | The truth | Evidence | Rule(s) | Loophole # | §2.7 type |
|---|---|---|---|---|---|
| an MCP server: `✔ Connected` | Read an **empty** scratch DB (`DATABASE_URL` pointed at it, 0 rows in `contacts`) instead of the production DB (2,379 rows). Duration unknown. | Session observation 2026-10-14; the machine-setup repo now pins the MCP env to the production DB | R3 (E1 "connected" ≠ E4 data), R4 (wrong fingerprint), R7 (exact count) | 1, 14, 22 | T4 definitional ("connected" ≠ "right data") + T7 wrong instance |
| an account switcher installed + configured (2026-10-12/13) | Auto-switch **never ran** until a launchd agent landed 2026-10-14; the account hit its session limit anyway | the switcher's manual log (first entry 2026-10-12 19:30, manual switches only); its auto log (first entry 2026-10-14 02:22); the machine-setup repo's commit of 2026-10-14 02:37 | R11 (no run log = DEAD), R3 ("installed" = E0) | 6, 17, 22 | T4 definitional ("installed" ≠ "runs") + T9 claimant-sourced (E0 self-report) |
| the MCP server's `pip install` exit 0 on a simulated clean Mac | Unpinned deps resolved mcp 2.x (FastMCP removed → `mcp_server.py` import fails) and SQLAlchemy 2.1 (`postgresql://` → psycopg 3, not installed → DB connect fails) | its `requirements.txt` pins `mcp>=1.26,<2` and `sqlalchemy>=2.0,<2.1` with reasons; pin commit of 2026-09-29 | R4 (clean-Mac fingerprint), R5 (installer ≠ judge), R3 (E1 exit code) | 1, 2 | T4 definitional (exit 0 ≠ imports and connects) + T3 loose ("no error") |
| the switcher's health check | Validated by pointing it at a bogus launchd label → returned FAIL (exit 2) as required | Session observation 2026-10-14; its health log holds the OK runs | R6 applied correctly (a B_o that proved the FAIL path) | 5 (closed) | none — the bogus label = a null-target mutant (§2.7 step 5) |

---

## 9. Applying to a system — checklist

- [ ] Boundary declared: entry channel · terminal effect · E4 observation channel · canary for outward effects (§7.1)
- [ ] Riskiest e2e journey chosen and **built** thin, for real
- [ ] Registry committed: every claim → check with predicate (R7), scope rule (R9), min class (R3), real channels (R4), B_f + B_o (R6), approved hash (R14)
- [ ] Every check passed the counterfactual test (§2.7): a reachable bad world built, full path run, FAIL recorded; null-target + null-oracle mutants FAIL (R18)
- [ ] Every oracle names its source, independent of the target's output and fixed before observation (R17)
- [ ] Observation channel separate from the writer: no shared process, session, cache (R4); scope and sample drawn by the runner, never by the claimant (R9)
- [ ] Mutation sweep in the gate: survivors = 0; mutant sets reviewed at L2 (R18, C-30); tautology lint C-21…C-31 clean
- [ ] Runner + store in the trusted base; builder identities hold no write (R5, R12)
- [ ] Nonce minted per run and injected at the declared point (R8)
- [ ] Consumers: two colors, three labels; mute needs expiry (R2)
- [ ] Dead-man on the complete report (R11)
- [ ] Orchestrator refuses completion without run_id (R15)
- [ ] Weekly blind audit with fixed seed; metric bundle filed (R16, §5)
- [ ] Compliance suite + straw system in the repo (§6)
- [ ] Done bar written down before Harden begins (§7.3)

### Pending application
| System | Status |
|---|---|
| **Dating (REDACTED)** | ⏳ next — Design entry gate not started |
| Hiring automation · Trading · Consulting CRM | after Dating reaches the done bar |

---

## 10. Open issues (unresolved, stated plainly)

| # | Issue | Current mitigation | Residual gap |
|---|---|---|---|
| 1 | **Alarm fatigue.** UNKNOWN = RED can flood alerts and train humans to ignore red. | R2 mute-with-expiry; `unknown_rate` tracked as a Harden bug. | A human can still stop looking. No rule fixes attention. |
| 2 | **Read-only third-party targets** cannot carry a nonce. | `nonce_mode = observer`: the runner-controlled observer stamps the observation. | Whoever controls the runner could forge it. Weaker than R8 proper. |
| 3 | **Trusted base.** If the builder can modify the runner, registry, or store, every invariant falls. | Separate repo, builder has no write, changes route to Mike. | Still a trusted computing base. Mike = single root; no rule verifies Mike. |
| 4 | **Seeded-fault representativeness.** Latent-FP estimates cover only fault classes someone imagined. The same limit bounds §2.7: "no survivor" (R18) proves non-tautology only against the classes in M_k; δ = 0 holds over B_k, not over Bad(k). | Draw B_o from real incidents; mutation testing widens the set; M_k reviewed at L2. | Unknown-unknown fault classes stay unmeasured. A check can be tautological against a class nobody wrote a mutant for. |
| 5 | **Outward, irreversible effects** (a real message to a real person) cannot run live B_o or repeated e2e checks against the real counterpart. | Canary counterpart on the real platform (Mike-owned account): real channel, synthetic recipient. | Canary ≠ the real counterpart's behavior. R4 holds for the channel, not the party. |
| 6 | **Judgment predicates** ("the message reads naturally") admit no exact P. | Such checks yield UNKNOWN → human (L3), or get decomposed into exact sub-predicates. | They cannot produce PASS on their own under R7. Some claims stay human-gated. |
| 7 | **Cost.** Fixtures every run, weekly blind audits of n ≥ 20, mutation runs — not yet costed. | None. | May pressure toward skipping audits, which R16 forbids but cannot prevent. |
| 8 | **This doctrine itself sits at UNKNOWN.** §6 exists on paper; no implementation has run it; no straw system exists yet. | Dating application will implement §6 first (G1.3). | Until then, "the doctrine works" = E0. |
| 9 | **Shared misunderstanding survives L2** when the second author reads the spec the same way (§2.7 T15). Code, check, fixture, and mutants can all agree and all be wrong about W. | B_o from real incidents and escaped FPs; Mike at L3 as the only reader of W outside the spec. | Before a class's first incident, no world-derived fixture exists for it. The first FP of a new class escapes. No automatic detector exists (§6 note). |
| 10 | **Cost of R18.** A per-check mutant set, swept at every gate and weekly, multiplies run count by the size of M_k. | Null-target and null-oracle first (2 per check); fault-class mutants added from incidents only. | Same pressure as issue 7: skipping the sweep is forbidden but not prevented. |

---

## Sources
Each line says what the source supports. Anything past that = this doc's own design choice.
- Spec-driven development — specs as executable, testable artifacts (§7.1 SPEC): [DEV — SDD in 2026](https://dev.to/krlz/spec-driven-development-in-2026-what-it-is-the-tooling-and-how-teams-actually-use-it-2fk2) ("tests fail on drift") · [arXiv 2609.00252 — SDD for agentic software engineering](https://arxiv.org/abs/2609.00252) (specs as the human–agent contract; verifiability). "Every claim as a predicate" = our rule.
- Walking skeleton / tracer bullet — a thin end-to-end slice in production-quality code (§7.1): [Pragmatic Programmer notes](https://www.barbarianmeetscoding.com/notes/books/pragmatic-programmer/tracer-bullets/) · [Milo Todorovich](https://milotodorovich.com/walking-skeletons-in-software-lead-to-amazing-results/). "Real channel, real terminal effect" = our rule.
- Every important failure becomes a permanent regression test (§7.3 "adds a B_o drawn from the bug"): [Tenex — Eval-driven development](https://www.tenex.co/blog/eval-driven-development/)
- Models named in §7 exist as of 2026-10-14: [Introducing Claude Sonnet 5.5](https://www.anthropic.com/claude-sonnet-5-5) (released 2026-09-28) · [Models overview](https://platform.claude.com/docs/en/about-claude/models/overview) (Opus 5.5, Fable 5.1) · [Optimizing for cost and intelligence](https://platform.claude.com/docs/en/about-claude/models/optimizing-for-cost-and-intelligence) (fan-out pays only past one context window). The routing itself = our choice.
- Falsifiability — a claim must exclude some observable outcome (R6, R7): [Wikipedia — Falsifiability](https://en.wikipedia.org/wiki/Falsifiability). "Test + known-bad fixture" = our engineering form of it.
- Rule of three, exact and Wilson bounds (§2.6, §5.4): [Wikipedia — Rule of three (statistics)](https://en.wikipedia.org/wiki/Rule_of_three_(statistics)) · [Wikipedia — Binomial proportion confidence interval](https://en.wikipedia.org/wiki/Binomial_proportion_confidence_interval). Numbers recomputed 2026-10-14 (python3/scipy).
- Zero entropy ⇒ no information (§1 consequence): [Wikipedia — Entropy (information theory)](https://en.wikipedia.org/wiki/Entropy_(information_theory)) · [Wikipedia — Mutual information](https://en.wikipedia.org/wiki/Mutual_information)
- Mutation testing, mutation score, equivalent mutants (§5.4); "remove method body" as a mutation operator and "weak tests (those that never kill mutants)" (R18 null-target, survivor): [Wikipedia — Mutation testing](https://en.wikipedia.org/wiki/Mutation_testing). Per-check mutant sets, survivor → UNKNOWN, and L2 review of mutants = our rule.
- Tautology — a formula "true under any possible Boolean valuation"; Wittgenstein: deducible statements are tautological, "empty of meaning" (§2.7 borrows the word): [Wikipedia — Tautology (logic)](https://en.wikipedia.org/wiki/Tautology_(logic)). The check-level definition over reachable bad worlds, near-tautology, and δ = our design.
- Vacuous truth — a universal statement over an empty set is true; Python `all()` returns True on an empty collection, likewise JS, Rust, C#, C++ (§2.7 T2, R1): [Wikipedia — Vacuous truth](https://en.wikipedia.org/wiki/Vacuous_truth). `all([]) == True`, `any([]) == False` recomputed 2026-10-14 on Python 3.14.7.
- Capture–recapture, Lincoln–Petersen and its assumptions (§5.4): [Wikipedia — Mark and recapture](https://en.wikipedia.org/wiki/Mark_and_recapture) · Eick, Loader, Long, Votta, Vander Wiel, "Estimating software fault content before coding", ICSE 1992
- Goodhart's law (R16): [Wikipedia — Goodhart's law](https://en.wikipedia.org/wiki/Goodhart%27s_law) (the "measure becomes a target" wording comes from Strathern, 1997)
- Dead man's switch — loss of a signal triggers the action (R11): [Wikipedia — Dead man's switch](https://en.wikipedia.org/wiki/Dead_man%27s_switch)
- Running experiments in production, with blast radius contained (live B_o, §5.2 step 4): [Principles of Chaos Engineering](https://principlesofchaos.org/). Chaos engineering tests system resilience; using seeded faults to test a *checker* = our analogy.

---

## Audit log (v2.1, 2026-10-14)

Independent audit for false claims. Rule applied: fewer right claims beat one wrong claim. Verdicts: VERIFIED · WRONG · OVERSTATED · UNVERIFIABLE · OK-DEFINITIONAL.

### Changes

| Location | Original claim | Verdict | Evidence / source | Change made |
|---|---|---|---|---|
| §1 Consequences | "From A5 + A7: a check that cannot emit FAIL carries zero information (a channel with one output has zero entropy)" | OVERSTATED | Wikipedia Entropy: a certain outcome has entropy 0; Mutual information: I = 0 when independent. Holds for a *constant-output* check; A7 adds cost, not the derivation | Reworded: constant verdict ⇒ zero entropy ⇒ independent of W; A7 cited only for why it matters |
| §2.6 Audited FP rate | "95% upper bound (Wilson, or rule of three: ≈ 3/n when 0 overturned)" | OVERSTATED | Recomputed: n=20 → exact 1−0.05^(1/n) = 13.9%, rule 15.0%, Wilson z²/(n+z²) = 16.1%. Wilson ≠ 3/n | Gave all three forms and numbers; require naming the method |
| §5.3 `fp_rate_ub95` | "Wilson; ≈ 3/n at 0 overturned" | OVERSTATED | Same computation | Points to §2.6; method must be named |
| §5.4 Rule of three row | "n = 20 → ≤ 15%. n = 60 → ≤ 5%" with no caveat | OVERSTATED | Rule-of-three numbers correct; Wikipedia: "good approximation" when n > 30; bound assumes random sampling, §5.2 stratifies | Added exact and Wilson numbers, the n > 30 note, and the sampling caveat |
| §5.4 Seeded faults row | "Miss rate on known fault classes ≈ miss rate on real faults… Latent FP ≈ (1 − detect_rate) × base failure rate" stated as fact | UNVERIFIABLE | No source; a heuristic model | Relabeled "Model assumption (ours, not a cited result)" |
| §5.4 Mutation row | "Mutate the target's code or data… Survival rate → weakness map" | OVERSTATED (minor) | Wikipedia defines mutation testing on code; metric = mutation score (kill %) | Marked data mutation as our extension; defined survival as complement of mutation score |
| §5.4 Capture–recapture row | Lincoln–Petersen with "needs independent auditors" only | OVERSTATED (missing assumptions) | Wikipedia Mark and recapture: closed population + equal catchability; Eick et al. 1992 applied it to inspections | Added formula, both assumptions, the bias direction, and the software source |
| §7 Model routing | Routing stated flat, sourced to Anthropic pages | OK-DEFINITIONAL (design choice presented as sourced) | Anthropic cost page: delegation paid only for work larger than one context window; single chain ran better in one agent | Labeled "design choice"; added Anthropic's fan-out caveat |
| §7.3 After the done bar | "FP rate ≤ ~15% at 95%" | OVERSTATED | 13.9% exact / 16.1% Wilson at n=20; needs representative sample | "≤ ~14–16%…, if the 20 form a representative sample" |
| §8 row 1 | "for weeks" | UNVERIFIABLE | No log or commit dates the start; the MCP server's git has no DATABASE_URL commit; the machine-setup repo pinned the env 2026-09-29 | Removed "for weeks"; "Duration unknown"; added evidence column |
| §8 row 2 | "hit 'session limit · resets 9:50pm' anyway"; "never ran once" | OVERSTATED / UNVERIFIABLE detail | the switcher's manual log first entry 2026-10-12 19:30 (manual switches only); its auto log first entry 2026-10-14 02:22; machine-setup commit 2026-10-14 02:37 | Dropped the quoted reset time; kept "never ran until 2026-10-14" with log paths and timestamps |
| §8 row 3 | "the MCP server's fresh install 'succeeded'… crashed on first real call" | OVERSTATED | requirements.txt comments: mcp 2.x renamed FastMCP → import fails at load; SQLAlchemy 2.1 → psycopg 3 driver missing → fails at DB connect. Pin commit 2026-09-29. The install was simulated | "pip install exit 0 on a simulated clean Mac"; failure modes stated exactly; pins cited |
| §8 row 4 | "bogus agent" | VERIFIED (wording) | Session fact: bogus launchd label → FAIL exit 2; health log shows OK runs | "bogus launchd label"; evidence column |
| Sources — SDD | 4 links | 2 non-supporting | dev.to/lusivision: workflow only, no executable-spec idea; devoteam: 403, unread | Dropped both; kept krlz + arXiv 2609.00252 (real paper, SDD for agentic SE); marked "claim as predicate" as our rule |
| Sources — "Explore → plan → code → verify" | Cited to Claude Code best practices | WRONG + orphan | Page says "Explore, Plan, Implement, Commit"; verification is a separate section; the doc body never uses the phrase | Removed |
| Sources — Eval-driven development | 3 links | 2 non-supporting | Medium: 403, unread; Iris: calibration of rules, not permanent tests; Tenex: "Every important failure should become a regression test" | Kept Tenex only; tied it to §7.3 |
| Sources — Walking skeleton | 2 links | PARTIAL | Both support thin e2e slice in production code; neither says "real channel, real terminal effect" | Marked that phrase as our rule |
| Sources — Falsifiability | 1 link | PARTIAL | Popper: claim must exclude an observation; "test + fixture" not on the page | Marked as our engineering form |
| Sources — Goodhart | 1 link | VERIFIED (attribution note) | Wikipedia: the "measure becomes a target" wording = Strathern 1997 | Added attribution note |
| Sources — Chaos engineering | "Fault injection in production (B_o, §5)" | OVERSTATED | principlesofchaos.org: "Run Experiments in Production" + "Minimize Blast Radius"; it tests resilience, not checkers | Reworded; analogy labeled ours |
| Sources — Model routing | "Sonnet 5.5 vs Opus 5.5" | VERIFIED | anthropic.com/claude-sonnet-5-5 resolves (Sonnet 5.5 released 2026-09-28, `claude-sonnet-5-5`); models overview lists Opus 5.5 (`claude-opus-5-5`) and Fable 5.1 (`claude-fable-5-1`) | Scoped the line to "models exist"; added overview link |
| Sources — Entropy | none | missing | Wikipedia Entropy + Mutual information | Added |
| Header | "v2 … supersedes 763ef8d" | VERIFIED | git log: d7b5f0f (v2), 763ef8d (v1) | Status bumped to v2.1 |

### Checked and left unchanged (VERIFIED or OK-DEFINITIONAL)

| Item | Verdict | Basis |
|---|---|---|
| Rule of three = 3/n at 95% with 0 events | VERIFIED | Wikipedia; derivation (1−p)^n = 0.05 |
| Wilson interval formula; upper at 0 = z²/(n+z²) | VERIFIED | Wikipedia Binomial proportion CI; recomputed |
| Dead man's switch: loss of signal triggers action | VERIFIED | Wikipedia (software examples: missed login, unanswered ping) |
| Goodhart's law as "measure → target → bad measure" | VERIFIED | Wikipedia |
| Mutation testing: surviving mutant = test weakness; equivalent mutants = known obstacle | VERIFIED | Wikipedia |
| Lincoln–Petersen N̂ = n₁n₂/overlap | VERIFIED | Wikipedia |
| arXiv 2609.00252 exists and concerns SDD | VERIFIED | arXiv abs page: Diaz, Gayoso, Cimminio, Perez, cs.SE, 2026-08-31 |
| Tracer bullet = thin e2e in production code | VERIFIED | barbarianmeetscoding notes |
| Sonnet 5.5, Opus 5.5, Fable 5.1 exist; Fable = Anthropic model name | VERIFIED | Anthropic pages fetched 2026-10-14 |
| requirements.txt pins `mcp>=1.26,<2`, `sqlalchemy>=2.0,<2.1` with the stated reasons | VERIFIED | File read 2026-10-14; the pin commit of 2026-09-29 |
| the account switcher's auto-switch has no log before 2026-10-14 | VERIFIED | Log files read 2026-10-14 |
| Health check FAIL path proven with a bogus launchd label (exit 2) | VERIFIED (session fact; no log of the FAIL run itself) | its health log holds only OK runs |
| A1–A10 axioms; E0–E4 classes; L0–L3 levels; §2.4 Fresh; §2.5 predicate; R1–R16; §4 register; §6 suite; §7 gates; §9; §10 | OK-DEFINITIONAL | Stipulated design; internally consistent (FAIL/UNKNOWN/PASS partition, R13 ↔ §2.6 Flaky, R6 ↔ §2.5 fixture gate, R2 ↔ run-verdict mapping) |
| A9 "biased claimant" | OK-DEFINITIONAL | Already labeled "Design assumption" |
| §5.4 escaped-FP trend row | OK-DEFINITIONAL | Definition, not a factual claim |

### Still open after this audit
- §8 rows 1 and 4 rest on session observation (contacts 0 vs 2,379; exit 2). No artifact on disk records those two observations. Under this doc's own R15 they sit at E0 until a logged re-run exists.
- The §8 start date 2026-09-29 rests on the pin commit of 2026-09-29; the MCP wrong-DB incident has no dated artifact.

---

## Change log (v2.2, 2026-10-14) — tautology

Focus: eliminate checks that PASS by construction. Rule kept from the v2.1 audit: fewer right claims beat one wrong claim. Every new factual claim below carries its verification; everything else = design choice. Nothing the v2.1 audit removed came back. No §8 fact changed.

### Additions and changes

| Location | Change | Kind | Verification |
|---|---|---|---|
| Header, §0 | v2.2; §0 rows for §2.7 and R17–R18 | editorial | — |
| §1 Consequences | New bullet: a check whose observation never touches W is the general form of the constant-PASS case | design choice | follows from A1 + A3 as already stated |
| §2.1 | New terms: **Oracle O_k**, **Separate channel**, **Mutant** (null-target, null-oracle, survivor); Scope now "computed by the runner … claimant supplies no item list"; Registry carries O_k and M_k | design choice | — |
| §2.5 | Two new conjuncts in PASS: oracle independence + fixed-before-observation (R17); `k ∉ Survivors(last sweep)` (R18) | design choice | predicate stays a conjunction; FAIL/UNKNOWN partition unchanged |
| **§2.7 (new)** | Definition: strict tautology `Fails(k) ∩ Bad(k) = ∅` over *reachable* bad worlds; near-tautology `Pr[FAIL ∣ Bad] < δ`; operational test over B_k with δ = 0 at gates. 16-type taxonomy grouped by pipeline stage. Core counterfactual test (6 steps, two universal mutants) | design choice | the word "tautology" borrowed from logic — Wikipedia Tautology (logic): "true under any possible Boolean valuation"; fetched 2026-10-14 |
| §2.7 T2 | `all([])` is True in Python; Wikipedia lists the same behavior for JS, Rust, C#, C++ | **factual** | computed 2026-10-14: `all([]) == True`, `any([]) == False`, Python 3.14.7 · Wikipedia Vacuous truth (programming section), fetched 2026-10-14 |
| §2.7 notes | Strict tautology ⇒ mutual information 0; the converse does not clear a check | computed / definitional | if the verdict is constant on Bad(k) and the check is judged over Bad(k), verdict ⊥ P(W) there; the `is not None` counterexample shows I > 0 over all worlds with ≈ 0 over Bad — our own argument, no external source |
| R1 | `E ≠ ∅` defined as ≥ 1 observed item in scope or a source observation showing expected = 0; vacuous ∀ and guarded assertions named as violations; new test + fixture | strengthened (T1, T2) | vacuous truth: Wikipedia, above |
| R4 | "Separate channel" requirement; read-your-own-write named; rollback test; ORM identity-map fixture | strengthened (T5–T7) | design choice |
| R6 | (a) a judge used as f_k is a check with its own B_f, blinded to the self-assessment; (b) live-FAIL window: no B_o FAIL in the audit window → k UNKNOWN. This is where the proposed "variance alarm" landed: verdict history alone cannot separate a good system from a blind check, so the rule demands a seeded FAIL instead of counting greens | strengthened (T16, loophole 33) | design choice |
| R7 | Forbidden list extended: "did not raise", proxy predicates, ∀ over a possibly-empty set, over-wide tolerance; §8 row 1 world added as fixture | strengthened (T2–T4) | design choice |
| R9 | Runner draws any sample by logged seed; claimant supplies no items/inputs/runs; A9 added to From; new test + fixture | strengthened (T13, T14) | design choice |
| R14 | Co-moved oracle named as violation; every approved change re-runs the counterfactual test | strengthened (T11) | design choice |
| **R17 (new)** | Oracle independence: O_k causally independent of the target's output, fixed before observation; null-oracle mutant must FAIL; diff lint on oracle + code in one change | new rule (T10, T11) | design choice |
| **R18 (new)** | Mutation sweep at Design exit, Build exit, weekly: per-check M_k = null-target + null-oracle + ≥ 1 per guarded fault class; survivor → UNKNOWN; equivalents reviewed at L2; M_k authored/reviewed at L2 | new rule (T12, T15) | Wikipedia Mutation testing: "remove method body" operator; "weak tests (those that never kill mutants)"; fetched 2026-10-14. Gate semantics, survivor → UNKNOWN, L2 review of mutants = our rule |
| §4 | Loopholes 26–33 (same-source/co-moved oracle, fixture echo, vacuous PASS, read-your-own-write, claimant sample, shared misunderstanding, rubber-stamp judge, green forever) | design choice | each maps to a named rule |
| §5.4 Mutation row | Cross-reference to R18 | editorial | — |
| §6 | Rows C-21…C-31 (one per detector); note on which types earlier rows already cover and that T15 has no automatic detector | design choice | — |
| §7 | G1.6 and G2.6 "No tautological check"; Build work rule: counterfactual test + sweep per increment; Harden fix rule: re-sweep + name the §2.7 type; G1.3 now cites C-01…C-31 | design choice | — |
| §8 | New column "§2.7 type" mapping the four existing rows (T4+T7 · T4+T9 · T4+T3 · none / null-target). No new facts | mapping only | rows otherwise byte-identical to v2.1 |
| §9 | Four checklist items (counterfactual test + universal mutants; oracle source; separate channel + runner-drawn scope; sweep + lint) | design choice | — |
| §10 | Issue 4 extended (R18 proves non-tautology only against M_k); issue 9 shared misunderstanding survives L2, no automatic detector; issue 10 cost of R18 | design choice | — |
| Sources | Added Tautology (logic), Vacuous truth; extended Mutation testing line | sourced | all three Wikipedia pages fetched 2026-10-14 |

### Candidates considered and merged (not added as separate types or rules)
| Candidate | Where it went | Why |
|---|---|---|
| "Counterfactual fixture per check, every run" | R6 (already B_f every run) + §2.7 core test | identical to R6; §2.7 adds the universal mutants |
| "Different-channel observation" | R4 separate channel | R4 already owned channel; it lacked the no-shared-state clause |
| "Scope from source never sink" | R9 | already there; added the claimant-sample clause |
| "Exact-predicate whitelist/blacklist" | R7 forbidden list | extended, not duplicated |
| "Variance alarm (never emitted FAIL across N runs)" | R6(b) live-FAIL window + loophole 33 + C-24 | a zero-FAIL history is also what a good system shows; the rule asks for a seeded FAIL instead |
| "Evidence that is a pure function of the claim" | T9 claimant-sourced evidence (R3, R5) | same mechanism as the self-written log line |
| "Predicate checked on data the builder chose" | T14 claimant-chosen sample (R9) | — |
| "Oracle updated in the same change as the code" | T11 co-moved oracle (R17, R14) | — |
| "Test that asserts on its own fixture" | T12 fixture echo (R18 null-target) | — |
| "Rubber-stamp LLM judge" | T16 (R6 judge B_f, R5, R16) | a judge is a check; the existing rules apply once that is said |
| Retry-to-green as a tautology type | folded into T14 (selection over runs); R13 unchanged | same mechanism: the claimant selects the run |
| Stale evidence (not in the starting list) | T8 (R8) | qualifies under the definition (verdict tracks an old W); included so the lens covers R8 |

### Still open after this change
- T15 (shared misunderstanding) has no reliable automatic detector. C-30 can verify that an L2 review of M_k exists, not that the reviewer read the spec differently. Only a fixture drawn from W (incident, escaped FP, Mike) catches it; the first FP of a new class escapes (§10 issue 9).
- Near-tautology outside B_k: δ = 0 is enforced only over the finite fixture/mutant set. A check can remain tautological against a fault class nobody modeled (§10 issue 4).
- C-31 static lint and C-28 diff lint are semi-automatic: they flag for L2 review; they cannot prove a flagged check tautological or a clean one safe.
- None of C-21…C-31 has run anywhere. Like the rest of §6 they sit at UNKNOWN until the Dating application builds the suite and the straw system (§10 issue 8).

## Change log (v2.3, 2026-10-14) — organized around the Loop

| Location | Change | Kind |
|---|---|---|
| New section ★ The Loop (before §0) | The 5-step loop (define → Mike confirms → test reality → prove can fail → trust + keep honest) as the doc's spine; each step mapped to existing definitions, rules, and gates; "skip a step" table; what the loop does and does not promise | Structure only. Restates existing rules; adds no factual claim |
| §0 | Row pointing to ★ The Loop, read first | Structure |
| §7 intro | How Design / Build / Harden each run the loop; step × phase table referencing existing gates | Structure only; no gate changed |

No rule, gate, number, case study, or source changed. All cross-references checked to resolve (R1–R18, G1.1–G2.6, §2.1–§10).

