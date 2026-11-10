# Thesis — the pipeline moves work down the cost-to-verify slope (2026-11-09)

Status: the thesis the pipeline serves and the metric it measures. Owner's statement, 2026-11-09.
Companions: `rings.md` (the loops), `v-fold.md` (the pairs), `v-model-compare.md` (the standards).
Canonical pipeline: `../../PIPELINE.md`.

## The thesis
**Cost to verify** = human time × wait time × fuzziness of the answer. A stakeholder's "yes" costs
days, a human, and a judgment call. A locked test costs seconds, a machine, and a binary answer.

```
 cost to verify
 ▲
 │ stakeholders say yes ........ days, humans, fuzzy          ring 3
 │ owner runs it by hand ....... hours, one human             ring 2
 │ openclaw on staging ......... minutes, machine, real UI    ring 1
 │ locked tests ................ seconds, machine, binary     ring 0
 └──────────────────────────────────────────────────────────────►
      IN: translate down the slope          OUT: climb it, cheapest first
```

The pipeline's two halves do two different things with that cost:

| Half | What it does | Why |
|---|---|---|
| **In** (write) | **Translates** each costly-to-verify thing into a cheaper one: stakeholder words → decision → design element → requirement with a pass/fail → claim → test | the fuzzy human judgment becomes a machine yes/no before anyone builds |
| **Out** (check) | **Spends** verification cheapest first: tests → staging → owner → stakeholders | the expensive check runs once, after every cheap check passed |

Three rules follow:
1. **A ring opens only after the ring inside it closed green.** Never pay the expensive check before the cheap ones pass.
2. **Red drops inward.** A failure caught at a costly ring means the cheap rings missed it. The fix adds the claim and test that would have caught it (ring 0), then climbs again. Never pay for the same finding twice at the expensive ring.
3. **What cannot be translated stays expensive forever.** An element with no pass/fail a machine or openclaw can run gets verified by humans at every cycle. That is why Spec demands one human-verifiable pass/fail per element: it is the translation step.

## The metric
Two numbers, both read from the ledger, never hand-edited.

| Metric | Definition | Direction | Source rows |
|---|---|---|---|
| **Catch depth** | for each red finding, the ring where it was caught (0–3), weighted by that ring's cost | lower over time; share caught at ring 0 rises | gate rows (ring 0), staging rows (ring 1), owner-test rows (ring 2), signoff rows (ring 3) |
| **Translation depth** | for each design element, the innermost ring holding a falsifiable check for it: 0 = locked test with red fixture, 1 = openclaw pass/fail, 2 = owner pass/fail only, 3 = stakeholder judgment only | every Tier A element reaches ring 0; no element stays at 3 | trail: element → requirement → claim → test (M1) |

A cycle improves the pipeline when catch depth falls or translation depth deepens. A cycle that
ships green with neither moving taught the pipeline nothing.

## Falsifiability — the rule for the claim / test / pass-fail side of the V
The inward half only works if each translated thing can be shown **false**. A statement nothing could
contradict verifies nothing and costs the same forever.

| Artifact | Counts only if | Proof it is falsifiable |
|---|---|---|
| **Pass/fail per element** (Spec) | a "fail" exists, someone can observe it, and the doc names who looks and at what | the fail case written next to the pass case |
| **Claim** | it names the observation that would make it false | the known-bad fixture: the negation made concrete |
| **Test** | a known-bad input turns it red (I3) | the red run recorded in the ledger before the green one |
| **Formula** (Spec, "matches current dashboards") | a wrong number would mismatch the live read | the hash-pinned MCP read it must reproduce |
| **Design element** | it cites a decision that could have gone the other way | the decision record names the rejected option |

Unfalsifiable wording ("robust", "handles errors well", "fast enough", "users like it") stays at
ring 3 and fails Spec review. The fix is always the same: name the observation that would prove it
wrong, then write that observation as the fixture.

I3 Red is this rule as a gate: a test that no fixture turns red has not shown it can fail, so it
has not shown it can verify.

## One line
**Translate every intent into something cheap to falsify; then spend verification cheapest first,
and every escape mints a cheaper check.**
