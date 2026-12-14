---
name: trail
description: Run the trail phase for one slug through the pipeline workflow, check it with a read-only derive, and report one table; a red trail gets reported, never repaired.
---

# Trail: run the trail phase end to end

A thin wrapper. It adds no checker, no script and no verdict of its own: every result comes from a script's exit code
and first answer line or from the workflow's return, never from agent text. It writes no ledger row, no link row, no
state file and no report file; the scripts and the workflow write those. It keeps no state between runs.

## Args

- Required: `repo` (absolute path), `slug`, `spec`, `design` (a non-empty list of repo-relative paths), `claims_path`,
  `map_path`, `handoff_path`. The three trail paths have no default.
- Optional, passed through: `dashboard` (default true; false only when the caller says the spec holds no formula),
  `max_age_hours`.
- Placeholders, only to satisfy the workflow's required list: `author_model` (default sonnet), `inspector_model`
  (default opus), `scripts_dir` (default skills/pipeline/scripts).
- Withheld: never pass `truth`, `infra`, `codebase`, `qa`, `build_page` or `force_inspection`, and do not offer them.

A required arg missing: stop at `call` before any script, row or file, and name the arg
(`stopped_at: call`, `error: missing arg: <name>`).

## Step 0: derive and probe, no agent

Run derive first, with the same paths Step 1 will pass:

`python3 skills/pipeline/scripts/trail_gate.py derive --repo R --slug S --spec P --design D --claims C --map M --handoff H`

Repeat `--design D` once per design path. Read the one JSON object it prints.

- Exit 2: stop at `call` and print the refusal's `error` line. Call no workflow.
- `token` UPSTREAM_NOT_GREEN: stop at `upstream`. Print one `detail:` line per record with its `stage` and `reason`.
  Call no workflow, start no agent.
- No answer, an answer that does not parse, or a `token` outside the nine words (TRAIL_OK, UPSTREAM_NOT_GREEN,
  EDGE_SOURCE_UNREADABLE, PIN_MALFORMED, PIN_UPSTREAM_MISSING, PIN_STALE, LINK_HAND_WRITTEN, ORPHAN, TRAIL_EMPTY): stop
  at `unknown`. Call no workflow.
- Any other word of the nine: go on to the probe. The phase records the finding.

Then run the read-only probe, once, writing no row:

`python3 skills/pipeline/scripts/gate_phase.py --repo R --slug S --stage spec-inspection --input P --input D --resume-only`

Repeat `--input D` once per design path, after the spec.

- A hit (`ok`, `skipped` and `resume.skip` all true): go to Step 1.
- A miss, any nonzero exit, or an answer that reads neither hit nor miss: stop at `inspection`. Print the refusal or
  the answer. On a miss say the spec-inspection row does not cover these bytes. Call no workflow. Start no inspector;
  that belongs to `specify`.

## Step 1: one workflow call

Call `skills/pipeline/scripts/pipeline.workflow.js` once with `repo`, `slug`, `spec`, `design`, `author_model`,
`scripts_dir`, `inspector_model`, `dashboard`, `max_age_hours` when given, and
`trail: {claims_path, map_path, handoff_path}`. Add nothing else.

Read the return: `stopped_at` and the `phases` list (`phase`, `status`, `skipped`, `error`).

- The trail box counts done only when `stopped_at` is null and the last `phases` entry reads `trail` with status `pass`.
- A throw (the formula probe included): stop at `call` and print the thrown line.
- A void return or one that does not parse: stop at `trail` with `error: no_driver_answer`; the four workflow rows
  read `unknown`.
- `stopped_at` set: report a stop at that phase, never a pass.
- `stopped_at` null and no `trail` entry: stopped_at `unknown`.

After the workflow returns, run the read-only check once more, same argv as Step 0:

`python3 skills/pipeline/scripts/trail_gate.py derive --repo R --slug S --spec P --design D --claims C --map M --handoff H`

The trail row reads `pass` only when the phases entry reads `trail` pass and this derive exits 0 with `TRAIL_OK` and an
empty `detail`. A derive that differs reads `unknown`, and its `where` cell names both `pass` and the derive's word.
Run no derive when the workflow never reached the trail.

On a done trail run

`python3 skills/pipeline/scripts/ledger.py --repo R --slug S pills --with-trail`

and read the counts and the elements not traced.

## Answer

End with one table, rows in this order: step 0, spec, spec-inspection, dashboard-match, trail.

| step | result | where |
|---|---|---|

Result words: pass, fail, stopped, skipped (same bytes), not run (no formula), not run (stopped earlier), unknown.
`where` reads a phase row id, `derive <token>`, `probe hit`, `no formula` or `-`.

Below the table, labelled lines. Each starts at its first character with the label and a colon: no bullet marker, no
bold, no backticks around the label. Write only the lines that apply, in this order:

```
token: <the derive word>
detail: <one record, every value in words; an orphan names kind, id, missing, neighbour>
pills: traced=<n> broken=<n> unknown=<n>
not traced: <ids of elements not traced, comma separated, or none>
stopped_at: <the stop name, or none on a run that reached its last phase>
error: <the error line, when one exists>
note: <the red-trail wording below>
hand-off: <see below>
```

- `detail:` repeats once per record, one record per line; it never serves two records.
- `pills:` and `not traced:` come from the pills call and appear on a done run only.

## Red trails

The skill reports a red trail and repairs nothing. It starts no fix agent, retries nothing, edits no spec, claim, map,
test or handoff, writes no link row by hand, and offers no flag that accepts a pin. A pin word (PIN_STALE and the
others) clears after the upstream box re-ran and the trail runs again. LINK_HAND_WRITTEN stays red until the row is
explained in a new slug. The fix belongs to the box that owns the artifact, started on its owner's word.

## Hand-off

Only on a done trail, print exactly one line: `hand-off: trail row <row id> · python3 skills/pipeline/scripts/ledger.py --repo R --slug S pills --with-trail · no phase follows the trail`.
A run that did not finish prints none. Start no other skill, and run no merge, push, deploy or gh call.
