# Gate phase driver — design elements (build step 7, first slice)

Design doc for the part of build step 7 (`pipeline.workflow.js`, "each behind `resume`") that every
phase shares: run one checker, record one ledger `gate` row from the checker's real exit code, skip
the phase when the ledger already holds a pass on exactly these inputs. PIPELINE.md decisions cited:
D-PIPE-STAGES = the stage table ("Gate before the next box" + "Checker" columns; the Codebase row's
"merged commit + ledger `gate` row"), D-PIPE-LEDGER = the ledger section (`resume` skips a box only
when its latest gate passed on the inputs now on disk), D-PIPE-BUILD = build order step 7,
D-PIPE-INVARIANTS = I2 (a different model inspects), D-PIPE-AGNOSTIC = CLAUDE.md §1.

#### E-GATE-01 · One driver for every phase
Cites decision D-PIPE-BUILD (step 7: phases "each behind `resume`"). A single script,
`gate_phase.py`, takes the repo, slug, stage name, the input files and a checker command. Every
pipeline phase calls it the same way, so the workflow JS holds no gate logic of its own beyond the
formula probe of E-GATE-06 (revision 5, 2026-11-12, closing fourth-inspection finding 10), and the
ledger row shape stays identical across stages.

#### E-GATE-02 · Status comes from the exit code, never from a report
Cites decision D-PIPE-STAGES (the checker column: each gate has one checker whose exit decides).
The driver maps the checker's exit code to the row's status: 0 → `pass`, anything else → `fail`.
No flag, environment variable or parsed field can turn a non-zero exit into a pass. The checker's
stdout is stored as the row's report text, verbatim, for humans and for `orphans`. "Verbatim" means
the one fixed rule of R-GATE-03: stdout decoded as UTF-8 with replacement, cut at a cap counted in raw
bytes with a note of the bytes dropped, then the head of stderr behind a separator when stderr is not
empty; nothing else is added, removed or rewritten (revision 3, 2026-11-11, closing second-inspection
finding 7). That rule covers a checker that ran to its end. For a timeout or a failed start
(E-GATE-04) the reason leads the report: one line ahead of the partial output on a timeout, the whole
report when the checker never started (revision 4, 2026-11-12, closing third-inspection finding 2).

#### E-GATE-03 · Resume before run
Cites decision D-PIPE-LEDGER (`resume` answers skip only on a passed gate with the same input
hashes). Before running the checker the driver asks the ledger; a `skip: true` answer ends the phase
with exit 0 and writes no new row. A stale or failed latest row runs the checker. `--force` runs the
checker even when resume says skip, and still records a row. An inspection row (E-GATE-05) never
resumes: the verdict already exists when the driver runs, so dropping it would lose a model's answer;
the caller asks resume first, through a resume-only mode, and spawns the inspector only on a miss, or
when the caller asks for a fresh inspection (`force_inspection`; revision 5, 2026-11-12, closing
fourth-inspection finding 3). The caller hands the hash from that resume-only answer to the row call,
and the driver refuses, writing no row, when the inputs on disk hash otherwise, so an inspection row
lands only on the bytes that answer hashed, up to the instant after the row call's own reading, which
the spec logs as an open question (revision 6, 2026-11-12, closing fifth-inspection finding B-1; the
"up to" clause since revision 9, 2026-11-12, closing eighth-inspection finding L-5). The answer also
carries a stamp of each input's file change times, and the row call hands it
back: the driver refuses the same way when a stamp moved, equal bytes included, so an input
rewritten while the inspector read gets no row, undone or not; what a change time cannot show stays an
open question of the spec (revision 7, 2026-11-12, closing sixth-inspection finding J-1). On an
inspection stage that resume-only answer counts as a hit only for a row an inspection wrote, one that
names its model (E-GATE-05); any other pass row reads as a miss, so the inspector runs (revision 9,
2026-11-12, closing eighth-inspection finding L-2).
A resume answer counts only while the index resume reads holds the same rows as the committed record.
When the two are out of step (a fresh clone has the record and no index) the driver refuses, runs no
checker, writes no row and names the repair that works (for a fresh clone, `ledger.py rebuild`), so it
never answers "no gate yet" from an empty index and never reuses a row id (revision 3, 2026-11-11,
closing second-inspection finding 1; "the repair that works" since revision 8, 2026-11-12, closing
seventh-inspection finding K-4). "The same rows" means every column of every row, as a replay of the
record gives them, not the ids alone: an index that another branch left behind under the same ids is
out of step too (revision 4, 2026-11-12, closing third-inspection finding 1). A record that will not
replay refuses the same way, but the driver names the bad line and no rebuild, since a rebuild cannot
mend the record (revision 5, 2026-11-12, closing fourth-inspection finding 1).

#### E-GATE-04 · The checker runs sandboxed from the driver
Cites decision D-PIPE-AGNOSTIC and the doctrine rule "no agent-reported success": the driver runs the
checker as a subprocess with a fixed argument list (no shell), cwd = the repo, a timeout, and captures
stdout and stderr separately. The driver never imports the checker. A checker that cannot start or is
killed by the timeout still yields a row (status `fail`) with the reason in the report. A checker that
exits 0 and prints nothing records `pass` with an empty report: the exit code stays the only status
source (E-GATE-02; revision 2, 2026-11-10, closing inspection finding 9).

#### E-GATE-05 · Model-inspection gates carry the model name
Cites decision D-PIPE-INVARIANTS (I2: a different model inspects the spec and the build). A gate row
produced from an agent's inspection (status given to the driver, not computed from a subprocess) must
name the model in the row's `model` column and must name the model it was independent from, so the
ledger can show that two different models touched the box. The driver refuses an inspection row whose
inspecting model equals the author model, and refuses one whose inspecting or author model name is
blank, so no row can claim an inspection that names no model (revision 3, 2026-11-11, closing
second-inspection finding 3).

#### E-GATE-06 · The pipeline workflow is the only caller of the Spec-box gates
Cites decision D-PIPE-STAGES (row "Agents · Spec": `dashboard_match.py` + `spec_check.py` + spec
inspection) and D-PIPE-BUILD (step 7). `pipeline.workflow.js` runs, in order and each through the
driver: `spec` (spec_check.py), `spec-inspection` (a different-model agent reads the spec against the
design doc), `dashboard-match` (dashboard_match.py). A failed row stops the workflow before the Claim
box. Later phases (claim → test → review → handoff → build → …) join in later slices. A driver call
that refuses, or that returns no answer the workflow can read, stops the workflow the same way; it
never reads as a pass. The `dashboard-match` phase may be left out only for a spec that holds no
formula (revision 3, 2026-11-11, closing second-inspection findings 2, 6 and 8). To learn that, the
workflow makes its one check outside the driver: it asks the dashboard-match checker, read-only,
whether the spec holds a formula. That answer passes the same exit-code cross-check as a driver
answer and writes no row; it can only stop the run or leave the phase marked not run, and it never
records or implies a pass (revision 4, 2026-11-12, closing third-inspection finding 6). In the
`spec-inspection` phase the inspecting agent writes its own report file, verdict line first, and the
workflow hands the driver the verdict from that agent's own answer; the agents that only run commands
write no file, so one slipped relay cannot make the file and the flag agree on a verdict the
inspector did not give, and the driver, which holds the test, refuses the mismatch (revision 9,
2026-11-12, closing eighth-inspection finding L-1).
