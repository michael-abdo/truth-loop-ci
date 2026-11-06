# Build-plan tick (run hourly: `/loop 1h /build-tick`)

ROOT = the workspace root: `git rev-parse --show-toplevel` from the folder Claude Code was started in (it contains `design/`, `loop/`, `REDACTED/`). Every path below is relative to ROOT.

Read first: `loop/state.json` (update it at the end of every tick), `design/16-build-plan.md` (day rows, tests per day, checkpoints, cut lines), `REDACTED/CLAUDE.md` (rules), the design docs in `design/` (00 IDs, 01 schema, 02 data rules + counts, 03 layout, 04 API, 05 PII, 06 UI, 08 tests with day tags, 09 decisions, 11 runbook, 14 origin, 17 handoff).

Each tick:
0. If `state.machine` names another machine and `state.last_tick` is under 2 h old, do nothing and report. Otherwise set `state.machine` to this machine's hostname.
1. If `state.running_workflow` is set and that workflow was launched in THIS session and is still running, write `last_tick` and stop with a one-line status. If it was launched by another session (unknown run id here), treat it as dead: units it did not finish stay in `state.next_units`.
2. If a workflow finished: read its results. For a unit left `blocked`, judge it against the design docs. A design call → record a D-xx in `design/09-decision-log.md` and fix the docs; a real defect → fix it (small: inline with a commit; large: relaunch that unit). Update `next_units`.
3. If `next_units` is non-empty and nothing is running: launch them with the Workflow tool: `Workflow({scriptPath: "<ROOT>/loop/day-harness.js", args: {root: "<ROOT>", model: state.agent_model, units: <the matching entries of loop/units/<day>.json>}})`. Record the run id in `state.running_workflow`.
4. If `next_units` is empty and nothing is running, validate the current day independently in `REDACTED/`: `npm run typecheck && npm test`, `git status --porcelain` empty, every band-A test tagged with this day in 08 exists and passes, and the day's checkpoint from 16 (Tue: live `/health` on workers.dev; Wed: a signed webhook event visible in lookup; Thu: the three brief questions answered via `/api/assistant`; Fri: all band-A tests green + README on a fresh clone).
5. If green: `git push origin main` in `REDACTED/`; create the checkpoint tag from `state.checkpoint_tags` if the day has one and push it; append the day to `completed_days`; advance `current_day`; write `loop/units/<next day>.json` (one unit per module group from 16's row, each spec citing the owning design sections with `{DESIGN}`/`{REPO}` placeholders and the 08 test IDs tagged with that day — follow the style of `loop/units/tue.json`); set `next_units`; launch as in step 3.
6. If not green: write a fix unit for exactly the failing items into the day's units file and launch it.
7. Operator steps (Workers Paid before the Tue remote seed; the rotated Anthropic key for the Thu assistant unit — `wrangler secret put ANTHROPIC_API_KEY` from `secrets/.dev.vars`; Loom recording and submission on Sun Oct 18): do everything else, add the blocker to `state.operator_blockers`, say so in the status.
8. End every tick: write `last_tick` and a `history` line, then in ROOT `git add loop design && git commit -m "loop: <day> tick" && git push`.
9. Status line every tick: day, workflow state, tests green/red, what was launched or what is blocking. Stop the loop when "Sun Oct 18" is in `completed_days` or when only the operator can act.

Never invent business data. Agents never push. Never squash or amend commits. Commit trailers come from the authoring agent's own system reminder.
