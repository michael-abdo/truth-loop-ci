# The V — the pipeline folded in the middle (temporary note, 2026-11-09)

Status: discussion draft. Source: owner's description, 2026-11-09 ("a vortex getting tighter; once
ring 0 validates, it unwinds"). Canonical pipeline stays in `../../PIPELINE.md`. Companion: `rings.md`.

## The idea
The eleven boxes of the pipeline form one line, but the line folds. The front half writes the
documents; the back half checks the built thing against those documents, one level at a time. Each
inward step has a twin on the way out, and the twin's gate = the document the inward step produced.

Systems engineering draws the same shape as the V-model. The addition here: ring 0 must close green
before anything unwinds, and a red at any outward step drops back to ring 0, never to the matching
inward step.

## Picture

```
 IN (write the doc)                                             OUT (check against that doc)
 ══════════════════                                             ══════════════════════════

 RING 3 ─ Stakeholders / existing systems ─────────────────────── Demo "yes" → lands in systems
   days    what they said; sign Design Docs             ◄──────── V5: same people, same numbers
            │                                                                ▲
            ▼                                                                │
 RING 2 ─ Owner: decision record ─────────────────────────────── Owner test
   hours    Design Docs, L3 intents (owner loop)         ◄──────── runs the pass/fail by hand
            │                                                                ▲
            ▼                                                                │
 RING 1 ─ Spec: requirements + pass/fail per element ──────────── Staging: openclaw
   mins     formulas match today's dashboards           ◄──────── runs that exact pass/fail on the real UI
            │                                                                ▲
            ▼                                                                │
 RING 0 ─ Claims → locked Tests → red fixtures ────────────────── Build → Codebase
   secs     handoff.json pins the test hashes           ◄──────── I4: every handoff id green, hashes unchanged
            │                                                                ▲
            └──────────────────────► ⟲ build ⟲ test ⟲ fix ────────────────────┘
                                    the vortex floor: closes, then unwinds
```

## The pairs

| Ring | Inward box (writes) | Outward box (checks) | The check |
|---|---|---|---|
| 3 | Stakeholders · MCPs (Read) → what they said, what the systems show; their sign-off on the Design Docs | Demo to stakeholders → integrated into outside systems | V5: the same people say yes to the same numbers |
| 2 | Owner · Process · Research → decision record; Design Docs written in the `design-docs` skill's owner revision loop | Owner test | the pass/fail per element, by hand |
| 1 | Agents · Spec → requirements, non-goals, pass/fail per element; formulas match | Staging | openclaw runs the exact pass/fail on the real UI |
| 0 | Agents · Claim → Agents · Test → locked tests, red fixtures, handoff | Agents · Build → Codebase | I4: every handoff id green, locked hashes unchanged; I2 lenses find no blocker |

## What the fold buys

| Before | After |
|---|---|
| 11 boxes in a line + 3 loops bolted on | 4 pairs; each loop derives from a pair (sign-off = ring 3, formulas match = ring 1, openclaw UI = ring 1) |
| "which gate checks what?" asked per box | one answer: the outward twin checks the inward doc |
| build packet defined by hand | build packet = everything written on the way in: spec + claims + locked tests + rules |
| unwind order unstated | unwind = inward order reversed, inner ring first |

Same boxes, so nothing changes in what gets built. The fold changes how the chart reads and lets the
three loops stop being special cases.

## Open questions
- Answered (2026-11-21): where does the Design Docs box sit? In two rings, one per loop of the
  `design-docs` skill. The skill's owner revision loop runs in ring 2 (hours), and the owner test is
  its outward twin. The stakeholder sign-off runs in ring 3 (days), and the Demo checks the same signed
  docs again. A stakeholder "no" returns to the owner revision loop.
- Rings 1 and 2 leave no ledger mark today (*verified* = ring 0, *validated* = ring 3). Add one each?
