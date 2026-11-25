# Rings — the pipeline as concentric feedback loops (temporary note, 2026-11-09)

Status: discussion draft. Source: owner's description, 2026-11-09. Canonical pipeline stays in
`../../PIPELINE.md`; this note explores one reading of it. Delete or fold in once decided.

## The idea
Work enters from outside (stakeholders, existing systems), passes to the owner, then to agents.
The agents build and test in a tight machine loop until it closes. Only then does the work break out
to the next loop: spec checks on staging, then the owner's own test, then stakeholders, then back
into the outside systems. Each ring inward closes faster; each ring outward closes once.

## Four rings

| Ring | Loop | Who closes it | Latency | Red sends work to |
|---|---|---|---|---|
| 0 · innermost | build ↔ locked tests: builder, re-hash, three lenses, fixer, repeat | machine | seconds–minutes | ring 0 again |
| 1 | spec ↔ staging: openclaw runs the pass/fail written at Spec on the real UI | machine | minutes–hour | ring 0 |
| 2 | owner's hours: the `design-docs` skill's revision loop, then the owner's test: the same checks by hand | owner | hours | ring 0 or 1 (a revision loop red stays in the loop) |
| 3 · outermost | stakeholders + existing systems: sign-off (the skill's review loop), formulas match, demo, "yes" → the build lands in the outside systems | others | days | Design Docs revision loop → ring 0 |

## The one rule
A ring opens only after the ring inside it closes green. Red drops inward, never sideways.
Inner rings run many times; outer rings run once.

What ships becomes the "existing system" the next cycle reads through MCPs, so the outermost ring
closes the circle.

## Picture

```
 ┌──────────────────── RING 3 · others / outside systems · days ────────────────────┐
 │  Stakeholders + existing systems (MCPs read)                                     │
 │  sign-off on Design Docs · formulas match dashboards · demo "yes"                │
 │   ┌──────────────────── RING 2 · owner · hours ───────────────────────┐           │
 │   │  Owner: design revision loop · test by hand                       │           │
 │   │   ┌──────────────── RING 1 · machine · minutes ──────────────┐    │           │
 │   │   │  Spec ↔ Staging: openclaw runs the pass/fail             │    │           │
 │   │   │  written at Spec on the real UI                          │    │           │
 │   │   │   ┌────── RING 0 · machine · seconds ──────┐             │    │           │
 │   │   │   │  Build ↔ locked Tests                  │             │    │           │
 │   │   │   │  builder → re-hash → 3 lenses → fixer  │             │    │           │
 │   │   │   │        ↻ until every id green          │             │    │           │
 │   │   │   └────────────────┬───────────────────────┘             │    │           │
 │   │   │                    │ green                               │    │           │
 │   │   └────────────────────┼───────────────────────────────────┘    │           │
 │   │                        │ green                                    │           │
 │   └────────────────────────┼──────────────────────────────────────────┘           │
 │                            │ green                                                │
 └────────────────────────────┼──────────────────────────────────────────────────────┘
                              │ "yes" → lands in the outside systems
                              ▼
                becomes the "existing system" the next cycle reads
```

## Same cycle as a line

```
 others / existing systems ──► owner ──► Design Docs ──► Spec
                                                          │
   ┌──────────────────────────────────────────────────────┘
   ▼
 ┌─ RING 0 ────────────────────────────────┐
 │ Claim → Test → Build ⟲ (machine, secs)  │──red──► stays in ring 0
 └─────────────────────┬───────────────────┘
                  green│
 ┌─ RING 1 ────────────▼───────────────────┐
 │ Staging: openclaw runs Spec's pass/fail │──red──► back to ring 0
 └─────────────────────┬───────────────────┘
                  green│
 ┌─ RING 2 ────────────▼───────────────────┐
 │ Owner test (by hand, hours)             │──red──► back to ring 0 / 1
 └─────────────────────┬───────────────────┘
                    ok │
 ┌─ RING 3 ────────────▼───────────────────┐
 │ Demo → stakeholders say yes → integrated│──no───► back to Design Docs → ring 0
 └─────────────────────┬───────────────────┘
                   yes │
                       ▼
          outside systems (next cycle starts here)
```

## Gaps against PIPELINE.md today

| Gap | Today |
|---|---|
| Nesting + order | three loops drawn as separate back-edges, no "inner before outer" rule |
| Latency | no column; nothing says ring 0 should run in seconds |
| Return path | the Demo box ends the chart; no edge back to Stakeholders ("integrated into outside systems") |
| Pills | *verified* = ring 0, *validated* = ring 3; rings 1 and 2 leave no mark |
| Red routing | no rule for where a red at ring N sends the work |
