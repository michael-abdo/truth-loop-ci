# Pipeline skill - design elements (draft, NOT signed)

Draft written 2026-12-10 for build step 8's `pipeline` skill (`PIPELINE.md:279`: "skills `specify`, `pipeline`,
`stage`, `trail` as thin wrappers"). No design defines it: `ls skills/pipeline` shows adapters, scripts, templates,
recordings and `conformance.workflow.js`, but no `SKILL.md`; `stage-skill-design.md` and `specify-skill-design.md`
cover their own skills only, and `trail-design.md:237` defers the `trail` skill. Nothing here builds until the owner signs.

What exists and stays unchanged: `skills/pipeline/scripts/pipeline.workflow.js` (phases Spec, Spec inspection, Dashboard
lint, Dashboard match, Truth, Infra proof, Codebase, QA checks, QA inspection, Staging, Mike test, Trail; args listed in
its header, lines 20-36), `gate_phase.py`, `ledger.py`, and the sibling skills `specify`, `stage`, `design-docs`,
`truth-telling`, `execute`. This skill adds one file, `skills/pipeline/SKILL.md`, plus a text test. No script, no gate, no ring changes.

## Elements

| id | Rule | Pass / fail (who confirms, how) |
|---|---|---|
| E-PSK-01 | The skill file starts with front matter `name: pipeline` and a one-line description, and holds one section per workflow phase, in the workflow's order. | Pass: a text test reads the phase titles from `meta.phases` and finds each in the skill, in order. Fail: one missing or out of order. (Test run by the builder; owner reads the file once.) |
| E-PSK-02 | An Args table lists every workflow arg (required: repo, slug, spec, design, author_model, scripts_dir; the optional objects truth, infra, codebase, qa, trail, build_page, and the scalars) with its default, copied from the workflow code (its header comment omits qa and trail). | Pass: the test extracts arg names from the header and finds each in the table; no arg in the table lacks a header line. Fail: any drift. |
| E-PSK-03 | The skill runs the workflow and nothing else: it holds no verdict of its own; each verdict comes from a script exit code or a `stopped_at` return, never from the agent's reading. | Pass: the file holds the sentence and no step that sets a status by hand (text test searches for a status write outside the scripts). Fail: any such step. |
| E-PSK-04 | On `stopped_at` the skill stops, names the phase and its `reason`, and starts no later phase. | Pass: a recorded replay of a stopped run (like `recordings/stage`) shows no later phase row. Fail: a later row. |
| E-PSK-05 | Hand-run boxes route to their own skills: sign-off to `design-docs`, staging and Mike test to `stage`, spec authoring to `specify`, truth and build to `truth-telling` and `execute`. The skill never copies their steps. | Pass: each routed box names the sibling skill; the text test finds no run of 8 words shared with a sibling SKILL.md. Fail: a copy. |
| E-PSK-06 | The skill names no project value (CLAUDE.md section 1 agnostic rule): no repo, host, model-vendor list or path of one adopter. | Pass: `agnostic_check.py --root . --deny <list>` reports 0 hits. Fail: any hit. |
| E-PSK-07 | The skill adds no script and does not change `pipeline.workflow.js`. | Pass: the diff of the build commit holds `SKILL.md`, its test, and that test's claims files (claims doc, map, known-bad fixtures) only; a squashed CI snapshot reads not applicable. Fail: any other file. |

## Open questions (each with a default; the default applies if the owner signs without a pick)

| # | Question | Default |
|---|---|---|
| 1 | Does one skill run the whole workflow, or only point to it? | Run it: the skill tells the agent to start the workflow with the args and relay `stopped_at`. |
| 2 | Is the `trail` skill part of this one? | No. `trail` stays its own later skill (`trail-design.md:237`); this skill only runs the workflow's Trail phase. |
| 3 | Do boxes with no workflow phase yet (design-signoff, build, demo; `PIPELINE.md:278`) appear? | Yes, as one row each that says "no phase yet; run <sibling skill> by hand", so the skill never claims they ran. |
| 4 | Recorded replay (E-PSK-04) or text test only? | Text test only for the first build; a replay only if the owner asks (replays cost seat runs). |
| 5 | Same cap of runs as stage and specify? | No model runs at all in this build; text tests only. |

## Not covered

The sign-off box (`design-docs` skill, steps 5-6) already ships and sits outside this design.
