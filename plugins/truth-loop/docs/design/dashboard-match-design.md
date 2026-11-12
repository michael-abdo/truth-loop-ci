# Dashboard match — design elements (build step 6)

Design doc for the 🟢 loop "Validate formulas match current dashboards" (PIPELINE.md: diagram edge
`SP → SH`, loop table row 🟢, stage table row "Agents · Spec", build order step 6). Every element
cites the decision that created it. Decision ids point at PIPELINE.md sections, not at a person or a
project: D-PIPE-LOOPS = the three-loops table, D-PIPE-STAGES = the stage table, D-PIPE-BUILD = the
build order, D-PIPE-AGNOSTIC = the project-agnostic rule (CLAUDE.md §1).

#### E-DASH-01 · Pull record (what the systems show, pinned)
Cites decision D-PIPE-STAGES (row "Stakeholders · MCPs (Read)": read-only MCP pulls, hash-pinned,
sources named). One JSON file, schema `truth-dashboard-pull/1`: when it was pulled, which sources
answered, through which read-only tool, and the numbers. An agent fills it through read-only MCP
tools; a script computes its hash. The plugin never names a dashboard, a tool vendor or a project.

#### E-DASH-02 · Formula line in the spec
Cites decision D-PIPE-STAGES (row "Agents · Spec": the spec's formulas reproduce today's dashboard
numbers). A requirement states a formula as one line, like its `Pass/fail:` line: the dashboard
number on the left, an arithmetic expression over pull-record keys on the right, an optional
tolerance. Formulas live in the spec, so the spec stays the one blueprint.

#### E-DASH-03 · Pull pin in the spec
Cites decision D-PIPE-LOOPS (row 🟢: "read by MCP and pinned by hash"). The spec names the pull
record it was validated against and that record's SHA-256, the same way a claims file pins its
source. A record that changed under the spec turns the gate red until the spec re-pins it.

#### E-DASH-04 · The checker `dashboard_match.py`
Cites decision D-PIPE-BUILD (step 6: "spec formulas must reproduce them"). Reads the spec and the
pinned pull record, evaluates each formula with a closed arithmetic grammar, compares to the pulled
number within the stated tolerance, prints one JSON object, exits 0 / 1 / 2 under the same contract
as `spec_check.py`: 0 = every formula ran clean, 1 = findings, 2 = nothing checked. Standard
library only, `python3 -I`, read-only, no network, no MCP call of its own.

#### E-DASH-05 · The pin writer `pin_pull.py`
Cites decision D-PIPE-AGNOSTIC and the doctrine rule "hashes come from the files on disk, never
from an agent's report" (truth-telling handoff). One script writes or replaces the pull pin line in
a spec from the record's bytes, so no agent retypes a hash. It touches only that one line.

#### E-DASH-06 · Gate row in the ledger
Cites decision D-PIPE-STAGES (every box ends with one gate; the ledger holds the proof row). A
dashboard-match run that a pipeline phase trusts is recorded as a ledger `gate` row, stage
`dashboard-match`, inputs = the spec and, when it lies inside the repo, the pull record (the pin's
sha256 in the spec fixes the record's bytes either way; amended 2026-11-12, gate-phase fifth spec
inspection, finding B-2), so `resume` can skip a box whose inputs
did not change and `orphans` can find a spec without a passed match.
