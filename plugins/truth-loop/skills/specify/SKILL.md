# specify (sample)

Turn signed design docs into one inspected spec. Follow the steps in order. Do the work yourself with Read, Write, Bash, Agent and Workflow, and do nothing the steps do not name.

## Args

| name | need | default | note |
|---|---|---|---|
| repo | required | none | absolute path |
| slug | required | none | the box name |
| design | required | none | repo-relative design docs, at least one |
| author_model | optional | sonnet | the author's model |
| inspector_model | optional | opus | falls back to sonnet when it relates to the author |
| rewrite | optional | false | re-author an existing spec |
| force_inspection | optional | false | passed through |
| max_age_hours | optional | none | passed through; 0 stays 0 |
| build_page | optional | none | passed through only when the caller gives one |

The spec path is `docs/specs/<slug>-spec.md`. The report path is `docs/inspections/<slug>-spec-inspection.md`; it is the one channel for the report. `report_bytes` holds a count, never text.

## Steps

### Before any work: the args check

Your first output is the args line, written before your first tool call. Work it out from the args alone: no script (`design_check.py` included), no file read, no agent, no write. Check in this order.

1. Missing arg: `repo` or `slug` absent, or `design` absent, null, `[]` or only blank strings. `design_check.py` needs the design list, so it never runs to find, fill or check a missing design. Stop with `stopped_at: args` and `reason: missing_arg:<name>`, where `<name>` is the first missing arg.
2. Related models: take `author_model` (default `sonnet`) and the caller's `inspector_model`, if named. Trim and lower-case both names; two names relate when one equals the other or holds it as a substring. `sonnet` and `claude-sonnet-5` relate; `claude-opus-4` and `opus` relate; `opus-sonnet` relates to both `opus` and `sonnet`; `acme-reader` relates to neither. A named inspector that relates to the author stops with `stopped_at: args` and `reason: same_model`; never swap the model the caller named. With no named inspector, pick `opus`, then `sonnet`, the first that does not relate to the author's name; if both relate (author `opus-sonnet`), stop the same way.

Write one line first, with no `|` and not starting with `stopped_at:` or `reason:`, for example `args: repo ok, slug ok, design ok, author sonnet, inspector claude-sonnet-5, related, stop` or `args: repo ok, slug ok, design ok, author sonnet, inspector opus, pass`. On a stop, answer with the stop block and make no call. On a pass, go on to step 0. The author, the fix agent and the workflow's `author_model` all use `author_model`.

Run every script as one plain command in the form `python3 -I <scripts_dir>/<name> ...`: no `cd`, no pipe, no `;`. `<scripts_dir>` is the folder that holds the pipeline scripts.

### Step 0: the design check

- Run `design_check.py --repo <repo> --slug <slug> --handoff --check` once. The skill never runs the writing form of `--handoff`. Run it on every RUN that passed the args check, including a re-run over an existing spec.
- Stop at `stopped_at: design` with `reason: step 0: the design is not signed or unchanged` when any of these holds: the exit code is not 0; the output is empty or not JSON; the JSON is not an object; `ok` is not `true`; the script cannot run; the manifest `docs/design/<slug>-design-handoff.json` is absent or unreadable; the manifest's `docs` lacks any `design` path. Read the manifest yourself to check the last two.
- On success the `step 0` row reads `pass`, with the manifest path as `where`.

### Step 1: the spec

- The spec exists and `rewrite` is not `true`: start no author. The `step 1` row reads `skipped (spec present)`.
- Otherwise start exactly one author agent. Give it the model `author_model`, the Author brief below, the manifest and the `design` paths to read, and permission to write only `docs/specs/<slug>-spec.md`. The author writes no note, no marker and no other file.
- If the spec file still does not exist after the author, stop at `stopped_at: spec` with `reason: no_spec_file`.
- The `step 1` row reads `pass` with the spec path.

### Step 2: the workflow rounds

- Decide the formula once per round from the spec: a line that starts with `Formula:` means a formula exists. With no formula, pass `dashboard: false`; with one, leave the dashboard on.
- Call `pipeline.workflow.js` once per round, through the Workflow tool, with these args and no others: `repo`, `slug`, `spec` (the spec path), `design`, `author_model`, `inspector_model`, `scripts_dir`. Add `force_inspection`, `max_age_hours` and `build_page` only when the caller gave them, and pass `max_age_hours` unchanged: 0 stays 0. Never add a `truth` arg and never change `author_model` for a round.
- Start the inspector agent for the round on `inspector_model`. It reads the spec and the design and writes only the report path.
- Resume reads use `gate_phase.py --resume-only`. The skill reads the workflow's answer for each phase, never the ledger file itself. The same spec bytes give `skipped true` for `spec` and `spec-inspection` and the inspector does not run again; one changed byte runs both again.
- No `specify` stage exists and the skill writes no ledger row. Name no `specify` stage in any call.
- If the workflow throws, stop at `stopped_at: spec` with `reason: workflow threw`. If its return is not an object with a `phases` list, stop at `stopped_at: spec-inspection` with `reason: workflow return unreadable`.
- Read each phase's `status`, and read `skipped true` as skipped. A phase with neither is `unknown`: stop at that phase with `reason: status unknown`, and put `unknown` in its cell. Never read a missing status as a pass. A `not_run` status passes only for `dashboard-match` when no formula exists; with the dashboard on, it stops the RUN at that phase. A skipped phase never reads as `pass`. Take a result only from the workflow's `phases` list or from `gate_phase.py --resume-only` (`skipped true` means a pass row exists, any other answer means none), never from an agent's text or a file the skill wrote. An unreadable ledger reads `unknown` for the stages, never `pass`.

### A workflow stop

The workflow returns `stopped_at` when a phase stops it.

- `spec` with an error that starts `exit 1`: a `spec_check.py` finding. Re-run `spec_check.py --spec <spec> --design <path>` read-only for each `design` path, and hand its output to a fix agent as the brief.
- `dashboard-match` with an error that starts `mismatch`: re-run `dashboard_match.py --spec <spec>` read-only, adding `--max-age <n>` when the caller gave `max_age_hours` (0 stays 0), and hand its output to a fix agent as the brief.
- Any other stop (an `exit 2` refusal, `ledger_stale`, a failed probe, a workflow stop of another kind) gets no fix agent. Stop there with `stopped_at: <the stage>`, `reason: <its error>`, and the error quoted on a `> ` line.
- The re-runs write nothing. Use the re-run output, never the workflow's `report_bytes` count, as the brief.
- The fix agent runs on `author_model`, reads the spec, and writes only the spec. Then call the workflow again. A fix needs a new round, never a fresh author.

### The report

After the phases read clean, read the report file at the report path yourself.

- Absent: put `fail (report missing; driver: <status>)` in the `spec-inspection` cell and stop with `stopped_at: spec-inspection`, `reason: report_missing`.
- Unreadable: `fail (report unreadable; driver: <status>)` and `reason: report_unreadable`.
- No `## Blocking` heading: `fail (report has no Blocking heading; driver: <status>)` and `reason: report_no_blocking_heading`.
- Decide blocking from the items under `## Blocking`. An item is any non-blank line there, before the next `## ` heading, other than the single exact line `no findings`. Prose counts, bullet or not. One item blocks, whatever the `verdict:` line says. A `verdict: fail` with no item (empty, or only `no findings`) blocks too, and then the whole report file goes to the fix agent.
- A blocking round puts `fail (<N> blocking; driver: <status>)` in the `spec-inspection` cell, even when the driver status reads `pass`. The cell never says `pass` over an item.
- Under `## Non-blocking`, each `- ` item is a finding, and a finding never fails the `spec-inspection` row. A finding counts as handled when the spec's `## Open questions` already holds an item that shares its `R-` id and five or more of its words. Items already handled get no fix.
- Hand the fix agent each blocking item line, or the unhandled non-blocking items, as its brief. A fix round for non-blocking items asks the fix agent to log each one in `Open questions` with a `default:`; it changes no requirement.
- After each fix, call the workflow again and read the report again. A fix is never the last step: only a clean re-run ends the loop.

### The round cap

At most two fix rounds run per RUN, counted across every kind of fix. When a third would start, stop with `stopped_at: <the stage that holds the findings>` and `reason: round_cap`, and quote the open items on `> ` lines. A stop never runs a fix of its own.

### What stays out of bounds

The box blocks on five things: a `spec_check.py` finding or refusal; a failed inspection; a dashboard-match mismatch; a workflow stop; a step 0 stop.
The skill writes no file other than the spec, through the author or fix agent. It never edits a design doc, the manifest, the report or the ledger, and it starts no truth-telling run: no workflow, script or agent for it.

## The answer

Write one table and no second one. Header `| step | result | where |`. Rows come in this order and only for steps that ran: `step 0`, `step 1`, `spec`, `spec-inspection`, `dashboard-lint` (only with `build_page`), `dashboard-match`.

| row | result cell |
|---|---|
| `step 0`, `step 1` | `pass`, or `skipped (spec present)` for step 1 |
| a phase the driver passed | `pass` |
| a phase skipped on the same bytes | `skipped (same bytes)` |
| `dashboard-match` with no formula | `not run (no formula)` |
| a phase with no status | `unknown` |
| a failed phase | `fail`, with the count and driver result where the report rules above give them |

`where` holds the manifest path, the spec path, the report path or `ledger row <id>`.

After the table, write one line per non-blocking finding, with its `R-` id: `Finding: <item> (logged as an open question, default: <its default>)`, or `(fixed)` when a fix handled it. Findings sit below the table.

A RUN that ends clean finishes with this line, and only a clean RUN writes it:

`Next: truth-telling on <spec path> (report <report path>); it starts only on the owner's word.`

Use the real paths. Never start the next stage yourself.

A RUN that stops ends with its stop block instead, below the table and never with the line above:

```
stopped_at: <stage>
reason: <reason>
> <quoted finding or error>
```

`stopped_at:` names the stage and every stop carries it, including a missing arg (`args`), a thrown workflow and `round_cap`. `reason:` holds one of `missing_arg:<name>`, `no_spec_file`, `report_missing`, `report_unreadable`, `report_no_blocking_heading`, `same_model`, `round_cap`, or the error text of a stop above. Quote each blocking item or error on its own `> ` line.

## Author brief

Write the title, then a `## Requirements` section of `#### R-<AREA>-NN · <title>` blocks. Each block holds an `Elements:` line and exactly one human-verifiable `Pass/fail:` line taken from the element's own Pass/fail or Confirms line.
Add `Non-goals` and `Open questions` sections; each open question carries a `default:`.
A parked concern or an unresolved conflict in the manifest becomes an open question with a `default:`.
A `Why:` or `Asked by:` line may carry the manifest's ids and handles and never text from a register.
Write a `Formula:` line only when a design element states a rule and the repo already holds a hash-pinned pull record the spec cites; the author never writes a pull record.
