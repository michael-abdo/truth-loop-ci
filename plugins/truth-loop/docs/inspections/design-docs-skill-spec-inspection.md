verdict: pass (revision 2, commit e4f68c9)

# design-docs skill spec: inspection

Independent read-only inspection under the I2 severity rule, against the signed design
(revision 3) and the code the spec cites (ledger.py, gate_phase.py, pipeline_config.py,
pipeline.workflow.js) plus the build dashboard spec's dashboard.py CLI.

## Round 1 (revision 1, commit 29fb690): fail, 4 blockers
1. Contradiction with design defaults: no lower `dim_trigger` by config, no sources-folder rename, no register commit by config.
2. Fail-open: zero elements or no derivable signer let `ready`, `release` and `--signoff` pass with no yes row.
3. Fail-open / untestable: `release` needed "every group ok" with no fixed group set or merge rule.
4. Fail-open: cite-taking acts had no rule when the captured source file is absent.

## Round 2 (revision 2, commit e4f68c9): pass
All four fixed: three config keys with `trigger_off_unwaived`; `no_elements` / `no_required_signer`;
five named groups (sources, privacy, register, elements, rounds), merge by group, `group_missing` /
`group_not_ok` / `group_stale`; `source_not_here` on every cite-taking act. No new contradiction or fail-open.
Scope stays COS L1-L3; no binding Pass/fail for a project.

## Non-blocking (defaults)
- Open question 13: reword to "on a fresh clone no result file exists, so the gate exits 2 and design_check.py runs first".
- With `commit_register = true`, the committed people file stays a scanned committed file; it is only excluded as a private source.
- `release` records `scanned` and `skipped` counts in the packet, so an all-`not_here` fresh clone shows.
- `dim_trigger`: "int >= 0, where 0 means off (R-DDS-18)".
- `design_check.py --signoff` and `--handoff` write no check result file.
