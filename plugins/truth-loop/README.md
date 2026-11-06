# truth-loop

Two skills. One contract between them.

| Skill | Does |
|---|---|
| `truth-telling` | Agent 1 writes invariant claims. A new agent writes tests that fail today. A third agent on a different model reviews. Last step writes the handoff file. |
| `execute` | Builds against that handoff, one unit at a time, with the tests locked. |

## The contract: `docs/specs/<slug>-handoff.json`

`claims_path`, `claims_commit_sha`, `test_command`, `test_files[]` (path + sha256), `test_ids[]`,
`baseline` (ids failing today), `authored_by` (models). Hashes come from `scripts/write_handoff.py`
reading disk, not from agent reports.

Rules: test files stay read-only. `scripts/check_handoff.py` re-hashes them. A change or a missing
file fails the unit. A unit finishes only when every listed test id runs green. Agents commit, never
push, never send email.

## Install

Mike's other plugins load from directory marketplaces (see `extraKnownMarketplaces` in
`~/.claude/settings.json`). This folder's parent holds a marketplace file:
`REDACTEDMike/2025-2030/Systems/claude/plugins/.claude-plugin/marketplace.json`.

Add to `~/.claude/settings.json`:

```json
"extraKnownMarketplaces": { "REDACTED": { "source": { "source": "directory", "path": "REDACTEDMike/2025-2030/Systems/claude/plugins" } } },
"enabledPlugins": { "truth-loop@REDACTED": true }
```

(Merge into the existing objects.) Then `/plugin install truth-loop@REDACTED` or restart.
The old `~/.claude/skills/truth-telling` and `truth-build-loop` stay untouched; disable them when
you pick the plugin, since the names `truth-telling` would clash.

## Tests

`python3 -m pytest skills/execute/scripts/test_check_handoff.py`
