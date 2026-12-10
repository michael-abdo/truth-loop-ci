---
name: pipeline
description: Run the pipeline workflow for one slug and relay where it stopped; boxes with no phase yet show as run by hand.
---
# pipeline

Start the pipeline workflow once with the caller's args, then relay its return. Do nothing the sections below do not name.

The skill holds no verdict of its own. Each verdict comes from a script exit code recorded by the workflow, or from the `stopped_at` field of its return, never from your reading of a file or a page. Set no status by hand: write no ledger row, edit no check file, and never rerun a phase with changed input to get past a stop.

The workflow ships beside this skill as `scripts/pipeline.workflow.js`. Its header lists every arg; the table below copies them.

## Args

| arg | required | default | note |
|---|---|---|---|
| repo | yes | none | absolute path of the adopting repo; it holds the `.truth/` ledger |
| slug | yes | none | the feature slug |
| spec | yes | none | repo-relative path of the spec |
| design | yes | none | repo-relative list of the design docs the spec cites; at least one |
| author_model | yes | none | the model that wrote the spec |
| scripts_dir | yes | none | the folder with the phase driver and the checkers; a relative value resolves against repo |
| inspector_model | no | opus | must name another model than author_model |
| max_age_hours | no | 24 | 0 counts as a value |
| dashboard | no | true | false gives the dashboard match phase `not_run` |
| force_inspection | no | false | true inspects again although the gate would skip |
| build_page | no | none | repo-relative path of the build dashboard page; adds the Dashboard lint phase |
| truth | no | none | object; adds the four truth gates after the dashboard match |
| infra | no | none | object with `tier` (A, B or C) and optional `config_path`; adds the infra proof |
| codebase | no | none | object with `handoff_path` and `tier`, and optional `config_path`, `code_paths`, `build_branch`; adds the codebase phase |
| qa | no | none | object with `commit`, and optional `checks`, `config`, `tier`; adds the QA and staging phases |
| trail | no | none | object with `claims_path`, `map_path`, `handoff_path`; adds the trail phase, last |

A missing required arg stops the skill before any call: name the arg and run nothing. Pass no arg the caller did not give, and invent no default.

## Run

1. Check the required args against the table. Any missing: stop and name it.
2. Start the workflow with the Workflow tool, name `pipeline`, passing the caller's args as given.
3. Read the return. It holds `slug`, `spec`, `stopped_at`, `phases` and `models`. For each entry of `phases`, print the phase name, its `status` and its `error` when one stands there.
4. When `stopped_at` holds a phase name, stop. Print that name and the `error` of its row as the reason, and start no later phase. When `stopped_at` is null, print that every phase the args asked for ran, and that the boxes listed under By hand still wait.

A bad arg makes the workflow throw before any agent runs. Print the thrown message word for word; do not fix the arg and retry.

## Phases

The sections follow the workflow's order. Each runs inside the workflow; this skill starts none of them on its own.

### Spec

The spec checker runs through the phase driver. A passed gate on unchanged bytes counts as skipped.

### Spec inspection

A reader on another model inspects the spec and the driver records the verdict. To author the spec first, use the `specify` skill.

### Dashboard lint

Runs only with `build_page`. The page is a view, never a gate.

### Dashboard match

Runs unless `dashboard` is false. The driver joins the pinned pull record to its inputs.

### Truth

Runs only with `truth`. To write claims and tests by hand, use the `truth-telling` skill. To build the code, use the `execute` skill.

### Infra proof

Runs only with `infra`.

### Codebase

Runs only with `codebase`.

### QA checks

Runs only with `qa`: the check file is linted through the driver.

### QA inspection

Runs only with `qa`: a reader on another model pairs each check with the spec.

### Staging

Runs only with `qa`. To drive staging and the owner test through their own steps, use the `stage` skill.

### Mike test

Runs only with `qa`. The owner's picks come through the `stage` skill, never from you. A run that ends here with `waiting_for_owner` stopped on purpose; report it as a stop.

### Trail

Runs only with `trail`, last. The trail checker has its own later skill; this skill only reports the phase.

## By hand

These boxes have no workflow phase yet. Print one row each and never claim they ran.

| box | state | run by hand |
|---|---|---|
| design sign-off | no phase yet | the `design-docs` skill |
| build | no phase yet | the `execute` skill |
| demo | no phase yet | by hand, no skill |

## Out of bounds

- Add no script and edit no file of the pipeline. Write no file at all.
- Open no browser and call no driver tool; the stage skill owns those.
- Never answer for the owner, and never restate the steps of a sibling skill; name the skill instead.
