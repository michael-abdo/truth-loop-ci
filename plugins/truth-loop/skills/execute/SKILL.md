---
name: execute
description: >-
  Execution loop that builds AGAINST locked tests from a truth-telling handoff file
  (docs/specs/<slug>-handoff.json). Per unit: a builder turns the listed test ids green, a script
  re-hashes the test files (any edit fails the unit), three adversarial lenses (spec, rules, tests; a
  fourth blind lens on request) try to refute, a fixer closes blockers (max 2 rounds), then the orchestrator validates
  independently. Use after `truth-telling` when the user says "execute the handoff", "build against
  the locked tests", "run the execute loop", or "now build it".
---

# Execute: build against locked tests

Prime directive (from `truth-telling`): **the worst outcome is a false positive.** The tests came
first, from other agents. The builder's job is to make the code earn the green, never to change what
green means.

## Input: the handoff file

`docs/specs/<slug>-handoff.json`, written at the end of `truth-telling`: `claims_path`,
`claims_commit_sha`, `test_command`, `test_files[]` (`path` + `sha256`), `test_ids[]`,
`baseline.failing`, `authored_by`. Step 0: run the guard once, before any agent.

```
python3 <this skill dir>/scripts/check_handoff.py <handoff.json> --root <repo>
```

Exit 0 = tests untouched. Anything else: stop and tell Mike. Do not build on tests that already drifted.

The handoff must sit **committed** in the repo, and its three copies (working file, index, HEAD) must hold the same
bytes. At start the workflow anchors it: before any builder call it records HEAD, the handoff's path, its sha256 and its
version; the index and HEAD copies and the commit come through git, the working copy by a plain file read. A start
that cannot anchor throws `execute: handoff anchor refused: <code>` (`no_answer`, `no_head`, `handoff_untracked`,
`handoff_missing`, `handoff_dirty`, `bad_version`, `legacy_handoff`, `legacy_flag_on_v2`, `check_failed`,
`fixtures_marker`) and runs nothing. A legacy version-1 handoff locks no
fixtures: the workflow refuses it unless the orchestrator passes `legacy_handoff: true`, and every row then says
`fixtures: "unlocked"`. A version-2 handoff with `legacy_handoff: true` is refused too.

## Step 1 — Split into units (you)

Each unit: `key`, `spec` (files it may touch, claim ids it cites), `test_ids` (a non-empty subset of
the handoff's `test_ids`). Together the units cover every id in `baseline.failing`. Units run in order.
The test command runs every id, so a later unit's ids read red while an earlier unit runs: each prompt of unit i gets one rule line naming the ids only later units list, and the unit must keep its own and every earlier unit's ids green.

## Step 2 — Run the workflow

```
Workflow({
  scriptPath: "<this skill dir>/scripts/execute.workflow.js",
  args: { repo, handoff, check_script: "<this skill dir>/scripts/check_handoff.py",
          units: [{ key, spec, test_ids }], legacy_handoff?, model?, reviewModel?, trailer?, build_commands?, blind_lens? }
})
```

Rules the script enforces:

| Rule | How |
|---|---|
| Test files READ-ONLY | builder and fixer prompts forbid edits; after every implement and every fix the guard compares the handoff's three copies and HEAD's line with the anchor and runs `check_handoff.py` isolated; any change, a missing or garbled answer, or a marker that does not fit the anchored version fails the unit as `failed_test_tamper` (the row names `guard.reason`, plus `anchor` and `fixtures`) and stops the run |
| Done = every id green | builder must run `test_command` and show it; the tests lens re-runs it and checks each id appears green (absent = not green). While a unit runs, ids that only later units list may read red; its own ids and every earlier unit's ids must read green, and after the last unit every id reads green |
| Three adversarial lenses | spec (Opus), rules (Sonnet), tests (Opus); default `passed=false`; a lens that returns nothing counts as a block. With `blind_lens: true` (absent or false keeps three lenses), one relay reads the handoff's `authored_by`, and a fourth lens runs after tests on the first of opus, fable, sonnet that no test author names (a run with none left, with no readable authors, or with no answer from the relay is refused before any builder). It reads the claims doc and the diff, never a test or fixture file before its findings sit in a scratch file, probes the build with its own stubs and tags each finding FAIL-OPEN, FAIL-CLOSED or GAP. A FAIL-OPEN finding blocks like any lens; the other tags become minor notes |
| Max 2 fix rounds | then the unit is `blocked` and the run stops |
| Agents commit, never push | one commit per unit, no `--no-verify`, no amend |
| Never send email | in every builder and fixer prompt; the rules lens checks for it |

Builders and fixers run on Sonnet 5.5 (`model` default `sonnet`). Escalate a stuck unit to Opus
deliberately, not by default. Do not fan out units in parallel; they share a repo.

## Step 3 — Orchestrator validation (you, never delegated)

A subagent's "done" is a claim. Before reporting green:
1. `git log` / `git show --stat`: commits exist and touch what they say.
2. Compare the handoff file's sha256 with the `anchor.sha256` the rows carry, then re-run `check_handoff.py` yourself (exit 0; when the handoff carries a `claims_map`, its status must read `ok`), then run typecheck + `test_command` + build once. Every id in `test_ids` must be green. The claims map is a T0 static scan: a builder who adds a test with no claim id, or deletes a known-bad fixture, fails here before any unit ships.
3. `git status --porcelain` is empty.
4. One mutation probe: in a separate worktree, break a guarded behavior and confirm its test goes red.
5. Secret scan on the diff, without printing values.

Only then report. Push only if Mike has authorized pushes for this repo.

## Blocked or failed units

- `failed_test_tamper`: the agent changed a locked test or the handoff itself. `guard.reason` names why. Restore the handoff from `anchor.commit` (`git checkout <anchor.commit> -- <anchor.path>`) and revert the test change from git, then relaunch the unit. Never re-hash the handoff to match edited tests. If a test truly looks wrong, that returns to `truth-telling` review and Mike confirms.
- `blocked` after 2 rounds, every blocking item naming the test author (a gap only a test author can close, since the tests stay locked): send it to a test-author round, then a relock of the handoff, then the orchestrator's own run; no new status.
- `blocked` after 2 rounds: judge it yourself. A design call goes to Mike as one question with a reply word. A real defect: fix inline if small, relaunch if large.

## Report to Mike

9th-grade English, E-Prime, tables. Lead with ids green / total, units verified / blocked, tamper
count. Asks last, each with the exact reply word. Nothing needed from him means say so.

## Adapting to a project

A project may wrap this loop in its own day harness (units per day from a build plan) and an hourly `/loop` tick with a state file. Those wrappers live in the project's repo, never in this plugin.
