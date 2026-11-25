# Infra-proof and codebase phases — design elements (build step 7, third slice)

Design doc for the third slice of build step 7 (`pipeline.workflow.js`, "each behind `resume`"): the
phases **infra-proof** and **codebase**, which join the spec-box phases of slice 1
(`gate-phase-design.md`) and the truth phases of slice 2 (`truth-phases-design.md`) behind the same
driver, `gate_phase.py`. Build, staging, mike-test, demo, trail and design-signoff stay later slices.
PIPELINE.md decisions cited: D-PIPE-STAGES = the stage table (row "Codebase": "merged commit + ledger
`gate` row", I4, "on the runner `.truth/pipeline.toml` names for the tier"), D-PIPE-LEDGER = the ledger
section (`resume` skips a box only when its latest gate passed on the bytes now on disk; the `gate`
row's stage `infra:<runner>`), D-PIPE-BUILD = build order step 7, D-PIPE-INVARIANTS = I3 (canaries =
known-bad fixtures for the runner), I4 (fresh run, locked tests and fixtures re-hashed, every handoff
id green), M1 (runner ↔ proof ↔ gate rows linked), D-PIPE-INFRA = "Where gates run: test infra"
(rule 1 infra is a product, rule 2 proof rows pin the infra hash, rule 3 one shard means nothing,
rule 4 tier picks the runner), D-PIPE-AGNOSTIC = CLAUDE.md §1. Closes the gaps CONFORMANCE.md names
in BOX-08 (no codebase phase, no id-to-green checker, fixtures outside the hash set, no ledger row,
no runner-proof check), BOX-12 (no phase writes the stage the `verified` pill reads), INFRA-02 (no
canary runner, no phase that re-runs a proof after an infra edit, no refusal of a green from a
runner with a stale proof), the Codebase and infra-proof half of RULE, and the runner-canary half of
INFRA-04. Signed 2026-11-18 by the owner with all ten defaults (revision 2); nothing here builds yet.

Every element below hangs on a new optional arg of `pipeline.workflow.js` (`infra`, `codebase`) or on
a new optional flag or key. With every new arg, flag and key absent, each prompt, schema, label, log
line, throw and result stays byte for byte today's, and `gate_phase.py`, `ledger.py` and
`pipeline_config.py` keep their output (the rule of C-TRUTH-34 and C-GLUE-04; slices 1 and 2 follow
it). Two exceptions, both named where they happen: the `verified` pill reads a renamed stage
(E-CODE-07), and `pipeline_config.py` accepts one new optional runner key (E-INFRA-02).

## What exists, what stays, what changes

| Piece | Today | This slice |
|---|---|---|
| `pipeline_config.py` | hashes the runner's files, reads the latest `infra:<runner>` row per proof name, reports `PROOF_MISSING`, `PROOF_FAILED`, `PROOF_STALE`, `PROOF_OPEN_FINDING` and a verdict per gate and tier | stays the only reader of proof rows; gains one optional key, `adapter` |
| `gate_phase.py` | runs one checker, writes one row, names the row's checker from argv, accepts stage `infra:<runner>` | gains one optional flag, `--checker-name`, for `infra:` stages only |
| `ledger.py` | `resume` is per stage; `pills()` reads stage `ship` | `pills()` reads stage `codebase` (E-CODE-07) |
| `check_handoff.py` | re-hashes locked tests, the claims map and (version 2) the known-bad fixtures | unchanged; the codebase checker calls it |
| `truth_gate.py` | claim, test, review, handoff checkers, `adopt` | unchanged; `adopt` serves the optional build branch (E-CODE-05) |
| new | none | `infra_gate.py`, `codebase_gate.py`, a runner adapter contract, two workflow args |

#### E-INFRA-01 · One infra-proof phase, one script, one row per proof name
Cites decision D-PIPE-BUILD (step 7: "infra-proof … each behind `resume`") and D-PIPE-INFRA rule 1
(the canaries = the runner's known-bad fixtures; the proof run = its Codebase gate). A new script,
`infra_gate.py`, takes the repo, the config path, a tier and a gate name (`codebase`), asks
`pipeline_config.py` which runner the config maps to that gate and tier, and runs that runner's
canaries one at a time. Each canary leaves one ledger `gate` row through `gate_phase.py`. No model
judges a canary: a mechanical relay agent runs one command and answers with the JSON it printed (the
`RELAY` pattern of slices 1 and 2), and the exit code decides the row (E-GATE-02). The row's `model`
column stays blank, as the handoff row's does (E-TRUTH-07). Why a script and not agent work: a canary
asks the runner a yes-or-no question the runner can answer by itself; an agent's report of success
would break the doctrine rule "no agent-reported success".
Pass/fail: run the phase against the stub runner with its adapter set to answer "no" to the
`red-canary` canary; the row for `red-canary` reads `fail`, and no later canary of that runner runs.

#### E-INFRA-02 · The runner adapter: one file per runner, in the hash, written by the project
Cites decision D-PIPE-INFRA rules 1 and 2 (proof rows pin the infra hash) and D-PIPE-AGNOSTIC (the
plugin holds no cloud account, command or runner product). The plugin cannot know how a project's
runner answers a canary or runs a test, so each non-local runner may name one adapter file in the
config: `adapter = "<repo-relative path>"`. The key is optional, so the schema string stays
`truth-pipeline-config/1` and a config without it reads as today. `runner_files` adds the adapter to
the runner's hash set when the key exists, so an adapter edit counts as an infra edit (E-INFRA-04).
The adapter takes a verb as its first argument, runs with no shell, and holds two verbs:
- `canary <proof-name>`: runs that proof against the runner. Exit 0 only when the runner behaved as the
  proof demands (a red canary turned the check red, a killed shard read as missing). Any other exit
  fails the row. Stdout, if any, becomes the row's report.
- `run --commit <sha> --test-command <cmd> --ids-file <path>`: runs the test command on the runner for
  that commit and prints one `truth-run-result/1` object (E-CODE-04).
The plugin ships no adapter for a real runner. Tests use a stub adapter whose behaviour sits in its own
bytes (invented names such as `runner-a`), so editing the stub also tests the hash rule. A runner with
`kind = "local"` needs no proof (`pipeline_config.py` already says so) and, for the codebase gate,
needs an adapter only when the project wants one (open question 3).
Pass/fail: add `adapter = "ci/adapter.sh"` to a runner whose files list lacks it; the runner's
`current_hash` changes and every proof row of that runner reads `stale`.

#### E-INFRA-03 · The row shape: stage `infra:<runner>`, checker = proof name, slug = project slug
Cites decision D-PIPE-LEDGER (gate row, stage `infra:<runner>`) and D-PIPE-INFRA rule 2. Three facts
`pipeline_config.py` already requires decide the shape:
1. The stage reads `infra:<runner>`. The stage pattern of `gate_phase.py` already allows it.
2. The row's `checker` column equals the proof name (`read_proof` matches `checker == proof`). The
   driver names a row's checker from its argv (R-GATE-11), which would give the adapter's file name.
   So `gate_phase.py` gains one optional flag, `--checker-name N`, accepted only on a checker run whose
   stage starts with `infra:`, `N` matching the stage pattern's name part; anything else refuses (exit 2)
   and writes nothing. Absent, the name comes from argv exactly as today.
3. The row's `slug` equals the config's `project.slug`, not the feature slug (`read_proof` filters on
   the config's slug). `infra_gate.py` reads that slug from the `pipeline_config.py` report, never
   from an argument, so a proof row can never land under the wrong slug.
The row's inputs equal the file list the config report prints for that runner
(`runners.<name>.files`), so the row's `input_hash` equals the report's `current_hash` by the same
`ledger.input_hash` call that wrote it. The script takes the list from the report and never builds it
a second way.
Pass/fail: after a passing canary, `pipeline_config.py` reads that proof as `pass`; edit one runner
file and the same proof reads `stale`, with `proof_hash` and `current_hash` both shown.

#### E-INFRA-04 · Resume per proof: re-run after an infra edit, never skip a proof that has no row
Cites decision D-PIPE-LEDGER (`resume` skips only on a passed gate on the same bytes) and D-PIPE-INFRA
rule 2 (`resume` re-runs the proof before the runner serves a gate again). `ledger.resume` and the
driver's `--resume-only` answer per stage, and every proof of a runner shares one stage. A stage-level
answer would hide a gap: with proofs A and B passed and proof C never run, the latest row of the stage
passed on the current hash, so the stage answers "skip" for C. So the infra phase never asks the
stage-level question. Its resume question per proof comes from the one reader that already answers it,
the proof verdict in the `pipeline_config.py` report (`pass`, `missing`, `failed`, `stale`, `open`):
- verdict `pass` → the proof counts as skipped; no row, no run;
- any other verdict → the proof runs through `gate_phase.py --force`, so a row lands even where the
  stage-level answer would say skip;
- one edit to any runner file (workflow, shard plan, merge script, infra folder, adapter) changes the
  hash, so every proof reads `stale` and every proof runs again, in the order of the config's `proof`
  list;
- the first proof that fails ends the run of that runner; later proofs keep their old verdicts
  (cloud canaries cost money; a red runner needs no more evidence);
- a `--resume-only` call of `infra_gate.py` prints the verdicts and writes nothing, so the workflow can
  probe before it spends.
Why not change `ledger.resume`: a `--checker` filter there touches the module every phase shares and
every locked ledger test. Open question 1 names it as the alternative.
Pass/fail: with all proofs `pass`, a second run writes no row; edit the stub adapter and run again:
every proof gets a new row, in list order, each on the new hash.

#### E-INFRA-05 · Which runner, and when the phase has nothing to prove
Cites decision D-PIPE-INFRA rule 4 (tier picks the runner) and D-PIPE-STAGES. The phase proves the
runner that `[gates].codebase` maps to the run's tier, and only that one; a runner no gate uses needs
no proof here (`pipeline_config.py` already raises the proof findings only for a used runner). Cases:
- kind `local`: nothing to prove; the phase records no row and reports `runner: local, proofs: none`.
  A tier A run on `local` still stops later, at the codebase gate (E-CODE-02).
- a used runner with an empty `proof` list: the config report carries `PROOF_VACUOUS`; the phase
  fails with that code and writes no row (there is nothing to run).
- no gate mapping for the tier, an unknown runner, or a config that does not parse: exit 2, one
  token, no row, no later phase.
The phase runs after the truth phases and before the codebase phase (PIPELINE.md build order:
handoff → build → infra-proof → codebase). The workflow returns `stopped_at: "infra-proof"` on a
failure, as E-GATE-06 and E-TRUTH-08 do for theirs.
Pass/fail: map tier A to a runner with an empty `proof` list; the phase fails with `PROOF_VACUOUS`
and the codebase phase never starts.

#### E-INFRA-06 · The `infra` arg
Cites decision D-PIPE-BUILD (each phase behind `resume`; absent arg = today's run). `pipeline.workflow.js`
takes an optional `infra` object: required `tier` (`A`, `B` or `C`), optional `config_path` (default
`.truth/pipeline.toml`, repo-relative, no `..` segment, checked before any agent runs, names only,
collapsed as R-GATE-10 does). Absent, the run has the same phases, prompts, labels, return keys and
`phases` entries as today. Present, the result gains one `phases` entry, `infra-proof`, shaped like
every entry (`row_id`, `status`, `skipped`, `error`) plus one `proofs` list
(`{proof, verdict_before, row_id, status, skipped}`); `row_id` and `status` come from the last proof
that ran, `skipped` is true when every proof read `pass`. The arg works with or without the `truth`
arg: it runs after the truth phases when both exist, after dashboard-match when only it exists.
Pass/fail: run the workflow with no `infra` and no `codebase`; the result object equals today's, key
for key.

#### E-INFRA-07 · Canaries run against a stub runner in tests; the runner's own fixtures come later
Cites decision D-PIPE-INVARIANTS (I3: the proof has a known-bad case that turns it red) and
D-PIPE-AGNOSTIC. No real runner comes up in this slice. The truth round for this slice tests the
phase with a stub adapter in a scratch repo, one stub variant per behaviour: all canaries answer yes;
one answers no; one hangs past the timeout; one exits 0 but prints nothing; the adapter file edited
between two runs. Each claim gets a known-bad fixture under `fixtures/known-bad/` (invented names
only), as every claim family has. What the phase cannot prove: that a canary can say no on a real
runner. A canary that always exits 0 passes this phase. That proof belongs to the project's own
mutant proof (the `leak-mutant` name in the example config) and to the first real bring-up; open
question 4.
Pass/fail: replace the stub's "answer no" variant with "always exit 0"; the phase passes. The doc says
so, and no test claims otherwise.

#### E-CODE-01 · One codebase phase, one script, the steps in a fixed order
Cites decision D-PIPE-STAGES (row "Codebase": I4, a fresh run, locked tests and fixtures unchanged,
every handoff id green, on the configured runner) and D-PIPE-INVARIANTS (I4). A new script,
`codebase_gate.py`, holds the gate; `gate_phase.py` records its row. Steps, in order; the first failing
step names its token in the row's report and the later steps do not run:
1. read the config report for the `codebase` gate at the run's tier (E-CODE-02);
2. re-hash the locked tests, the claims map and the known-bad fixtures (E-CODE-03);
3. prove the commit under gate (E-CODE-05);
4. run the handoff's test command on the runner and read the result (E-CODE-04).
Exit 0 pass · 1 findings · 2 refusal (usage, no config, no handoff, no gate mapping); a refusal writes
no row, as in slices 1 and 2. One JSON answer per run, with the failing step and token, so the
workflow can name `stopped_at` without reading prose. The row's `model` stays blank.
Pass/fail: with every step green the row reads `pass`; plant a failure at each step in turn and the
row reads `fail` naming that step, never a later one.

#### E-CODE-02 · The proof read comes first, before resume, and a stale proof makes the green red
Cites decision D-PIPE-INFRA rule 2 ("a green from a runner with a stale or missing proof row = red")
and rule 4 (tier picks the runner) and D-PIPE-STAGES. Before it asks resume and before it runs a test,
`codebase_gate.py drive` runs `pipeline_config.py` and reads the verdict of `gates.codebase.<tier>`:

| Verdict in the report | Tier A | Tier B | Tier C |
|---|---|---|---|
| `pass` (runner proven on the current hash) | go on | go on | go on |
| `advisory` (local runner) | fail `ADVISORY_RUNNER` | fail `ADVISORY_RUNNER` | go on; the report says `advisory` |
| `fail` (a config or proof finding) | fail, naming the finding codes | same | same |
| `unknown` (no ledger, no proof row read) | fail `PROOF_UNREAD` | same | same |

A failing read forces the checker to run (`--force`), so the row lands as `fail` even when an older
passing `codebase` row still matches the inputs. This closes the hole E-INFRA-04's order cannot close
alone: a proof row re-run to red on the same hash leaves the old `codebase` row resumable; the read
before resume stops it. A finding on another runner or another gate does not fail this row; each
gate reads its own mapping, and `pipeline_config.py` run alone stays the whole-config check. A
non-zero exit 2 from the config checker (no config, no parse) is a refusal.
Pass/fail: pass the infra phase, then edit one runner file; the codebase phase fails with
`PROOF_STALE` for tier A, and the test command never runs.

#### E-CODE-03 · Locked tests, the claims map and the fixtures re-hash on the merged bytes
Cites decision D-PIPE-INVARIANTS (I4: "a fresh run re-hashes the locked tests and fixtures") and
D-PIPE-STAGES. The checker runs `check_handoff.py <handoff> --root <repo>` and reads its JSON. Pass
needs all of: exit 0; `claims_map` reads `ok`; `fixtures` reads `ok` (a version 1 handoff reads
`unlocked` and fails here, as it fails the handoff phase, E-TRUTH-05). `check_handoff.py` keeps its
bytes. The fixtures also sit in the row's inputs (E-CODE-06), so an edit to a locked fixture changes
the row's hash even before `check_handoff.py` runs: the hash set and the re-hash check agree on one list,
and the list comes from the handoff's own `fixtures.files`, never from a directory scan alone.
Why run it again after the handoff phase and the execute guard both ran it: the build and the merge
move bytes after both; I4 asks for the fresh run at the merge.
Pass/fail: edit one byte of a locked fixture after the build; the row reads `fail` with the fixture's
path in `edited`.

#### E-CODE-04 · Every handoff test id reads green on the configured runner, by script
Cites decision D-PIPE-STAGES (the checker the table names: `check_handoff` + the repo's ship-test
command on a proven runner) and D-PIPE-INFRA rule 3 (one shard means nothing). Today the "every id
green" step lives in `execute/SKILL.md` prose and one lens prompt. The checker replaces it with code:
1. it writes the handoff's `test_ids` to a scratch file under the system temp folder (deleted after);
2. it calls the runner's adapter, `run --commit <HEAD> --test-command <handoff.test_command>
   --ids-file <scratch>`; a runner with no adapter runs the handoff's test command locally and reads
   the result through the adapter contract's shape (open question 3);
3. it reads one `truth-run-result/1` object: `commit` (the sha the runner ran), `results` (id →
   `pass`, `fail`, `skip` or `error`), `env_error` (boolean), and for a sharded runner `merged: true`
   and `shards` (a count).
Rules, each its own token; the id strings stay opaque (the adapter maps its runner's names onto the
handoff's strings; the plugin parses no runner's output):
- `RESULT_UNREADABLE`: no object, wrong `schema`, a missing key, a status outside the four words on
  any `results` entry, an id the handoff does not list included;
- `RUN_OF_OTHER_COMMIT`: `commit` differs from the commit under gate (E-CODE-05);
- `ENV_ERROR`: `env_error` true. The row reads `fail`; the phase never retries inside one run, and the
  next run re-runs from scratch (D-PIPE-INFRA rule 3: an environment error means red and one clean
  full re-run, never retry-to-green);
- `EMPTY_RESULT`: no ids in `results`;
- `ID_MISSING`: a handoff id absent from `results` (absent = not green);
- `ID_NOT_GREEN`: a handoff id whose status reads anything but `pass` (`skip` too);
- `UNMERGED_SHARD_RESULT`: a runner of kind `ci-hosted` whose object lacks `merged: true`.
Ids in `results` that the handoff does not list, each with one of the four words, change nothing. The equality check against a serial
anchor, the dropped-test count and the shard-missing detection (INFRA-03, build step 4) stay with
the merge script and out of this slice; this slice only refuses a result that does not say a merge
check ran.
Pass/fail: a stub result with one handoff id marked `skip` reads `fail` naming `ID_NOT_GREEN` and that
id; a result that omits it reads `ID_MISSING`.

#### E-CODE-05 · The commit under gate: clean, descended from the tests, never merged by the phase
Cites decision D-PIPE-STAGES (output "merged commit + ledger `gate` row") and D-PIPE-LEDGER. The
checker proves three facts about the checkout, then puts them in the report:
- the tracked code paths and the untracked files under them match HEAD (`git status --porcelain` on the
  code paths, E-CODE-06, holds nothing); the files the earlier phases own (`.truth/`, the inspection
  report, the facts, handoff and map files, all named by the workflow's own args) do not count, since
  each gate writes one of them;
- HEAD descends from the handoff's `tests_worktree_head` (`git merge-base --is-ancestor`), so the
  locked tests reached this commit through history; a handoff whose head reads null refuses
  (`head_unknown`; no fail-open default);
- the report names `commit` (HEAD) and `tree` (`HEAD^{tree}`) so a later reader can find the bytes.
The phase never merges into a shared branch. When the build lands on its own branch, an optional
`codebase.build_branch` arg runs `truth_gate.py adopt` with the same ff-only rule slice 2 uses for the
review branch (adopt the branch into the checkout under gate; refuse when a fast-forward cannot
happen; protect the spec and design files). Merging into the project's trunk stays a human or caller
step outside the pipeline (irreversible, outward; open question 2).
Pass/fail: leave one edited tracked file under a code path and the row reads `fail` with
`tree_dirty` and the path; reset the file and add a commit, and the row passes.

#### E-CODE-06 · The row's inputs, and what one edit re-runs
Cites decision D-PIPE-LEDGER (inputs are file bytes on disk; each row's inputs hold the rows above
it) and E-TRUTH-06's rule that a script expands every list, sorted, never an agent. The `codebase`
row's inputs:

| Input bytes | From |
|---|---|
| the handoff file, the claims map it names | the handoff |
| every locked test file, every locked fixture file | the handoff (`test_files`, `fixtures.files`) |
| the config file | `codebase.config_path` |
| the runner's files, adapter included | the config report (`runners.<name>.files`) |
| the code paths | `codebase.code_paths` when given, else every tracked file except `.truth/` and the files the earlier phases own |

So an edit to code, a locked test, a locked fixture, the runner's workflow or adapter, or the config
re-runs `codebase`, and a spec, claims or test edit re-runs the truth phases first and this one
after (the handoff's bytes change). The stage name is `codebase`, one row per slug per run, so the
driver's `--resume-only` works as in slices 1 and 2: four truth hits plus a codebase hit end the run
with no agent.
Pass/fail: run twice on unchanged bytes and the second run writes no row; change one line of code and
the second run writes a new row.

#### E-CODE-07 · The stage the `verified` pill reads: write `codebase`, rename the read
Cites decision D-PIPE-STAGES (row "(loop)": *verified* = the Codebase gate) and D-PIPE-INVARIANTS
(M1: the pill comes from test results, never from hand edits). `ledger.py` `pills()` reads the latest
gate with stage `ship` for the slug (`ledger.py` line 164, claim C-LEDGER-05, test `test_ledger.py`
line 120). No phase and no hand-run command writes that stage. Decision: the phase writes stage
`codebase`, and `pills()` reads `codebase`. Reasons:
1. Every other phase writes its own name (`spec`, `claim`, `test`, `handoff`); a second name for the
   Codebase box would break the one rule that lets `ledger.py log`, resume and the pill agree.
2. `ship` has no writer anywhere (the plugin's own ledger holds 0 rows with that stage), so the
   rename strands no real row; the 21 text hits for "ship" in `.truth/ledger.jsonl` are report words.
3. The cost sits in one string, one claim sentence (C-LEDGER-05), one locked test line and one
   fixture, which the test author's retire commit (R-TRUTH-14) re-pins, then the ledger handoff
   relocks. Writing `ship` instead would cost nothing in the ledger but leaves a box named for one
   command; open question 5 holds that alternative.
Not in this slice: the pill still reads the latest row, with no freshness check against the bytes now
on disk (CONFORMANCE.md BOX-12, M1). The `codebase` row's inputs hold the code and the runner files, so
the phase refuses to resume a stale row; a pill reader outside the phase can still read an old pass.
Pass/fail: after a passing `codebase` row for slug `s`, `ledger.py pills` shows `verified: true` for
an element linked under `s`; with only a `fail` row, or a hand-written row at stage `ship`, it shows
`false`.

#### E-CODE-08 · The `codebase` arg, the order, the stop rule
Cites decision D-PIPE-BUILD (each phase behind `resume`; absent arg = today's run) and E-GATE-06,
E-TRUTH-08 (the first failing phase ends the run and names itself in `stopped_at`). `pipeline.workflow.js`
takes an optional `codebase` object: required `handoff_path` and `tier` (`A`, `B` or `C`); optional
`config_path`, `code_paths` (list of repo-relative paths) and `build_branch`. All checked before any
agent runs: repo-relative, no `..` segment, no line break, `tier` in `A B C`, and when `infra` also
exists the two `tier` values and `config_path` values must agree (else the run throws). The order:
spec → spec-inspection → dashboard-match → (truth: claim, test, review, handoff) → infra-proof →
codebase. Each step runs only when the step before it left `stopped_at` empty. Calls, each one relay
agent and nothing else: `infra_gate.py drive --resume-only`, `infra_gate.py drive`,
`codebase_gate.py drive --resume-only`, optionally `truth_gate.py adopt`, `codebase_gate.py drive`. The
relay answer passes the cross-check every slice uses (`exit` equals `process_exit`; slug, stage and
mode match); a void answer stops the run with `no_driver_answer`. A `codebase` arg with no `infra` arg
still runs the proof read of E-CODE-02, so a proof can never be skipped by leaving an arg out.
Absent `codebase`, nothing in this element runs. Result: one more `phases` entry, `codebase`, with
the usual keys plus `commit` and `tree` when the row came from a run.
Pass/fail: give a handoff with one failing id; the result names `stopped_at: "codebase"`, the
`codebase` entry reads `fail`, and the ledger holds that one row and no row after it.

## How the slice enters the truth loop
`CLAUDE.md` §2 asks for claims, locked tests, a different-model review, a handoff and the execute
loop. The claims for `infra_gate.py`, `codebase_gate.py`, the `--checker-name` flag, the `adapter`
key and the pill rename arrive in one truth round (claims C-INFRA-NN and C-CODE-NN, the stub runner
in the tests, a known-bad fixture per claim). The gate-phase, truth-phase and config claims that these
changes touch get a retire commit by the test author, never the builder (R-TRUTH-14), and the owner
picks nothing the defaults below already settle. This doc cites no claim id yet.

## Non-goals
- Staging (the openclaw run), mike-test, demo, trail and design-signoff: later slices.
- A build phase. The execute loop still runs by hand; this slice gates its output (`build_branch` only
  adopts a branch by fast-forward).
- A real runner bring-up: no cloud account, image, network rule or canary against real infrastructure.
  The phase runs canaries against a stub runner in tests; a real adapter arrives with the first
  adopting project's hosted runner (build order step 9).
- The sharded merge check of INFRA-03 (shard-missing, coverage-gap, empty-sample, equality with the
  serial anchor), and writing an equality record. This slice refuses an unmerged shard result only.
- Merging into the project's trunk, pushing, and any outward step.
- Approvals as `signoff` rows (the config's `approvals` key) and the admin read-back: V5 for infra
  waits with design-signoff and demo.
- Changing `check_handoff.py`, `write_handoff.py`, `claims_check.py` or `truth_gate.py` output.
- A freshness check inside `pills()` (BOX-12, M1).
- Any real-data runner gate: no real data enters this slice.

## Open questions
Each default states what the build does until the owner decides.

1. **Per-proof resume (E-INFRA-04):** take the verdict from the config report (default), or add an
   optional `--checker` filter to `ledger.resume` and the driver's `--resume-only`? Default: the config
   report; the filter changes the module every phase shares and its locked tests. Revisit when a second
   caller needs per-checker resume.
2. **Merging the build (E-CODE-05):** adopt a build branch by fast-forward into the checkout under gate
   (default, the slice 2 pattern), or require the caller to merge first and offer no `build_branch` arg
   at all? Default: the optional arg, absent by default. Merging into the trunk stays outside the
   pipeline in both cases.
3. **The local runner (E-INFRA-02, E-CODE-04):** may a `local` runner run the codebase gate with no
   adapter? Default: it runs the handoff's test command itself and reads a result file the command
   writes in the `truth-run-result/1` shape, which a project makes with a few lines around its own
   runner; the plugin ships no parser for any runner's output. Alternative: ship one reference adapter
   for a common runner as an example outside the claims. Default: no in this slice.
4. **Canaries with teeth (E-INFRA-07):** should the phase also run each canary once with the runner
   deliberately broken, to prove the canary can say no? Default: no; the project lists its own mutant
   proof in `proof` (as the example config's `leak-mutant` does), and the first real bring-up shows
   it. Revisit after the first adopting project's runner exists.
5. **Stage name (E-CODE-07):** write `codebase` and rename the pill's read (default), or write `ship` and
   leave `ledger.py` alone? Default: rename. The cost is one retire commit and one relock; the benefit is
   one name per box.
6. **Tier C advisory greens (E-CODE-02):** may a tier C `local` run write a `pass` row that turns
   *verified* true, with `advisory` in the report? Default: yes (PIPELINE.md: tier C may stop at
   `local`); the report line keeps the label visible. Alternative: write a `fail` row or no row, which
   makes tier C unable to turn the pill without a proven runner.
7. **Whole-tree hashing (E-CODE-06):** hash every tracked file by default, or require `code_paths`?
   Default: every tracked file except the files earlier phases own; a project with a large tree narrows
   it with `code_paths`. Read cost grows with the tree, so revisit when a run takes longer than the test
   command.
8. **Findings outside the gate (E-CODE-02):** a finding on a runner the codebase gate does not use
   leaves this row green (default; `pipeline_config.py` run alone remains the whole-config check).
   Alternative: any config finding fails the phase.
9. **A failed proof's rows (E-INFRA-04):** stop at the first failing proof (default) or run every proof
   and write every row? Default: stop; a red runner needs no more evidence and a real canary costs
   money. Revisit when a project wants every red at once.
10. **`--checker-name` outside `infra:` stages (E-INFRA-03):** refuse (default) or allow for any
    stage? Default: refuse; the flag exists only so a row can carry a proof's name.

## Revision notes
- Revision 1, 2026-11-18: first draft for sign-off. Read: PIPELINE.md (Codebase and infra rows, "Where
  gates run", the ledger section, build order step 7 slices 1, 2 and loop glue A, B), CONFORMANCE.md
  (BOX-08, BOX-12, INFRA-02, INFRA-04, RULE), `gate_phase.py`, `ledger.py`, `pipeline_config.py`
  (`runner_files`, `read_proof`), `check_handoff.py`, `truth_gate.py`, `pipeline.workflow.js`.
  Findings that shaped the draft: the driver's resume answers per stage while proofs sit under one stage
  with many checkers (E-INFRA-04); proof rows carry the config's slug and the proof name as checker,
  which the driver cannot write today (E-INFRA-03); a passing `codebase` row would resume past a proof
  that later turned red unless the proof read comes first (E-CODE-02); every gate writes a committed
  file, so a plain clean-tree check would fail the second run (E-CODE-05). Nothing built.
- Revision 2, 2026-11-18: signed by the owner through one selector: the design with all ten defaults;
  the three weighty defaults asked on their own and kept: the pill read renames `ship` to `codebase`
  (open question 5, E-CODE-07), a tier C run may turn verified true labeled advisory (open question 6),
  and the optional fast-forward-only `build_branch` arg (open question 2). No element text changed.
- Revision 3, 2026-11-21: the owner picked the strict reading through one selector (a claims recheck
  found E-CODE-04 read two ways): a status outside the four words on any `results` entry, an unlisted
  id included, reads `RESULT_UNREADABLE`; an unlisted id with one of the four words changes nothing.
