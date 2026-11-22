# Staging and owner test — design elements (one QA check set, run twice)

Signed off by the owner 2026-11-21 on revision 3 (commit 690f9f2), all 17 open-question defaults as written. Nothing here builds yet.

Revision 3 (2026-11-21).

Revision 2 note. An independent inspection failed revision 1. Fixes:
- B1: staging evidence now rides in one fixed-path manifest; the resume probe and the row use the same four inputs (E-STAGE-06, E-STAGE-07).
- B2: chips stay on the plain latest-row rule of the signed dashboard design; the extra chip text moves to a named follow-up dashboard revision that needs its own sign-off (E-STAGE-11, open question 17).
- B3: the staging chip shows state only; per-check counts stay in the report, so the owner sees no partial staging result (E-STAGE-11).
- B4: a gate checker that cannot decide exits 2, and the phase driver (`gate_phase.py`) records a fail row with `no_verdict` leading the report. Checks outside the gate (`--build`, `qa_owner.py prepare`) refuse with no row (gate exit rule below).
- Revision 3 (round 2 passed; non-blocking): the `mike-test` chip reads grey only with no staging pass and no earlier `mike-test` row; `driver_version` is the script's sha256 of the adapter files, never the driver's word; E-STAGE-03 refusals exit 2 with a fail row and `no_verdict` first; E-STAGE-06 puts `blocked=1` in the `qa:` line.
- Also: pills wording and the `validated` rule; `--ring 2` needs the staging row green on the same hashes; `driver_version` in the build record; the driver timeout lives in the workflow step; the dashboard open question number; where the new phases land in PIPELINE.md; `--build` refuses until a `codebase` row exists; a driver could fake agreeing values and the owner pass is the control.

Design doc for two pipeline phases that PIPELINE.md draws as boxes with no code behind them:
`staging` (ring 1, minutes: a UI driver, openclaw first, runs the Spec's human-verifiable pass/fail on
the real UI of the deployed build) and `mike-test` (ring 2, hours: the owner runs the same checks).
PIPELINE.md names both in the box table, in the 🟣 "Openclaw validate UI" loop, in V5 and in build
order step 7. `CONFORMANCE.md` rates BOX-09, BOX-10 and LOOP-PURPLE as missing. This design closes
that gap on paper. The Demo (ring 3) will reuse the same checks in a later slice; this design only
leaves room for it (non-goals).

Decisions cited:
D-QA-01 = the owner's words, 2026-11-21: "these will be the same QA tests that both openclaw and
owner run." One check set, written once, read by both rings. Neither ring may add, drop or reword a
check.
D-QA-02 = the owner's house rule: the owner's hands do two things only, make a decision and approve a
draft. Any click, page read or key press that an agent can do, an agent does. One exception stands, D-QA-03.
D-QA-03 = the owner's words, 2026-11-21, on the owner test: "click through the page yourself. Basically,
I don't want to see anything until openclaw passes all and I'm just making sure openclaw didn't have any
false positives." So the owner test opens only after a full staging pass, the owner clicks the real UI
himself, and its job is to catch staging false positives. He chose this as an exception to D-QA-02 for
this phase only.
D-PIPE-STAGES = the PIPELINE.md box table (rows Spec, Staging, Mike Test). D-PIPE-INVARIANTS = V5
(every element names its human-verifiable pass/fail; it runs three times: sign-off, Staging, Demo),
M1 (a trail; pills come from results, never from hand edits), I2 (a different model inspects).
D-PIPE-RINGS = `docs/symmetry/rings.md` (ring 1 closes before ring 2 opens; red drops inward, never
sideways). D-PIPE-LEDGER = the ledger section (`resume` skips a box only on the same bytes).
D-PIPE-BUILD = build order step 7 (phases, each behind `resume`). D-PIPE-AGNOSTIC = CLAUDE.md §1.

## The idea in one picture

```
 Spec ── pass/fail per element ──► QA check file (written once, hashed)
                                        │
   codebase gate green ─────────────────┤
                                        ▼
 ring 1  staging   : driver (openclaw first) runs every check → observed value + evidence
                     checker compares observed with expected → row `staging`   ── red ──► ring 0
                                        │ green
                                        ▼
 ring 2  mike-test : opens only when staging = all pass on this build and this file
                     owner clicks the real UI by the plain steps, one pass/fail per check
                     → row `mike-test`; a fail on a staging pass = false positive ── red ──► ring 1
                     (and the check and the driver come under review)
                                        │ green
                                        ▼
 ring 3  demo      : next slice, reuses the same check file (out of scope)
```

## Phase table (the new rows and where they sit)

| Order | Phase | Ring | Ledger stage | Checker (exit code decides the row) | Who gives the verdict |
|---|---|---|---|---|---|
| after spec-inspection | qa-checks | 1 | `qa-checks` | `qa_check.py --lint` | the script |
| after qa-checks | qa-checks-inspection | 1 | `qa-checks-inspection` | `gate_phase.py --inspection` | a different model (I2) |
| after codebase | staging | 1 | `staging` | `qa_check.py --ring 1` | the script, on what the driver saw |
| after staging | mike-test | 2 | `mike-test` | `qa_check.py --ring 2` | the owner's own pass/fail per check, counted by the script |

Gate exit rule. `gate_phase.py` records a fail row on any non-zero checker exit. So inside a gate
(`qa_check.py --lint`, `--ring 1`, `--ring 2`) exit 1 means "checked and failed" and exit 2 means "could
not decide"; both record a fail row, and a row from exit 2 opens its report with `no_verdict <reason>`
where an exit 1 row opens with the `qa:` count line (E-STAGE-03). Work done before a gate and outside it
(`qa_check.py --build`, `qa_owner.py prepare` and `record`) refuses with no row, and the dashboard shows
the phase unchanged.

Landing. After sign-off, PIPELINE.md's step 7 phase list and box table gain `qa-checks` and
`qa-checks-inspection`. `CONFORMANCE.md` puts BOX-09 and LOOP-PURPLE in step 8. The purple loop's
"Staging → Spec" arrow means Spec receives only check-text blame and false positives; build reds go to
ring 0 per `docs/symmetry/rings.md`. No `codebase` row exists yet (that phase has not landed), so
`--build` refuses until it does (E-STAGE-04).

`staging` and `mike-test` already sit in the build dashboard's phase table (rings 1 and 2, both grey
today). `qa-checks` and `qa-checks-inspection` do not; E-STAGE-11 and open question 11 cover them.

## Today's behaviour (read from the code, 2026-11-21)

- No staging or owner-test code exists. `pipeline.workflow.js` runs Spec, Spec inspection, Dashboard
  match and, with the `truth` arg, Truth (claim, test, review, handoff). No phase after handoff runs.
  `CONFORMANCE.md` BOX-09, BOX-10 and LOOP-PURPLE read "missing".
- `gate_phase.py` runs one checker as a subprocess with no shell, in the repo, under a timeout. The row
  status follows the checker's exit code and nothing else. Stage names match
  `[a-z][a-z0-9-]*(:[a-z0-9][a-z0-9._-]*)?`, so `staging`, `mike-test` and `qa-checks` pass today. A stage
  ending in `-inspection` takes a reader's verdict with a model name. Inputs must be files in the repo;
  their bytes make the row's input hash. A subprocess cannot call a browser tool, so an agent has to
  drive the page, and a script has to judge what the agent returns.
- `ledger.py` has five tables: artifact, gate, link, item, signoff. A signoff row holds an element, an
  owner, a decision id and a yes or no; it holds no hash of what was seen. `pills` derives `verified`
  from the latest passed gate with stage `ship` and `validated` from the latest signoff verdict of any
  decision id. Today `pills` reads `ship`. A parallel build moves it to `codebase`, the stage PIPELINE.md
  and the dashboard design name. This design reads neither; its test compares `pills` output before and
  after on an unchanged ledger. Rings 1 and 2 leave no mark on a pill.
- The build dashboard design colors a phase chip from the latest gate row of its stage (green, amber,
  red, grey) and counts every signoff row whose decision id does not start `DEMO-` as design sign-off.
  So an owner pick written as a signoff row would color the wrong phase.
- `pipeline_config.py` accepts the top keys `schema`, `project`, `tests`, `runners` and `gates`; any
  other key exits 1. It holds no environment, no URL and no driver name.
- `spec_check.py` gives each requirement an id `R-<AREA>-NN`, cited elements `E-<AREA>-NN` and exactly
  one `Pass/fail:` line. That line holds the human-verifiable check; it has no machine form.
- The design-docs skill drafts a `Confirms (draft)` line per element and writes no binding Pass/fail
  (E-DDS-09). The Spec phase writes the binding line. This design reads that line.

## The check file (shared by both rings)

Format sketch, invented names. One TOML file per slug, `docs/qa/<slug>-checks.toml`, read with the
standard library (`tomllib`, as `pipeline_config.py` does).

```toml
schema = "truth-qa-checks/1"
slug   = "acme-billing"
spec   = "docs/specs/acme-billing-spec.md"

[[check]]
id               = "QA-ACME-01"
element          = "E-ACME-03"
requirement      = "R-ACME-07"
spec_line_sha256 = "<64 hex: the requirement's Pass/fail line>"
title            = "Total due shows on the summary page"
plain            = ["Open the summary page.", "Find the box labelled Total due."]
expect_text      = "The box reads 120.00 for the sample customer."
human_only       = ""            # a reason when only the owner's own device can do a step
steps  = [ { do = "open", at = "/summary" }, { do = "read", target = "Total due", as = "total" } ]
expect = { kind = "equals", read = "total", value = "120.00" }

[[exempt]]
requirement = "R-ACME-09"
reason      = "no UI: a nightly job; its pass/fail reads a log line"
```

#### E-STAGE-01 · One QA check file, written once at Spec, in two voices
Cites D-QA-01, D-PIPE-STAGES, D-PIPE-INVARIANTS (V5). Decision: the Spec phase writes the check file
from each requirement's `Pass/fail:` line, in the same pass that writes the spec. Each check holds two
voices that say one thing: `plain` and `expect_text` (what a person does and sees), and `steps` and
`expect` (what a driver does and compares). `steps` use a small closed set of verbs any driver can
implement: `open` a path, `click` a target, `type` text into a target, `read` a target into a named
value, `wait_for` a target. A target names what a person sees (a label, a button's words, a heading),
never a style selector, so the owner can find it too. `expect.kind` is one of `equals`, `contains`,
`matches`, `visible`, `absent`, `count`, and the script, not the driver, applies it. Nothing outside the
Spec phase writes this file: neither ring edits it, and a Spec revision rewrites it whole. Why this
one: one file means one set of ids and one hash for both rings, and a closed verb set keeps the plugin
free of any one driver. What the other costs: one file per ring (they drift apart, the failure D-QA-01
names); selectors in the file (the owner cannot follow them; the file breaks on every restyle). What
this one costs: the Spec writer authors two voices per check, and only a reader catches a pair that
disagree (E-STAGE-02). Pass/fail: the owner opens the file for a sample slug and sees, for each check,
a title, steps in plain words and one expected sentence, in under ten seconds; `qa_check.py --lint`
on it prints `qa: lint ok checks=<n>` and exits 0; a check with a `click` verb and no target, or an
unknown verb or kind, exits 1 naming the id; a second `[[check]]` with the same id exits 1.

#### E-STAGE-02 · Every check cites its element and requirement; coverage is complete; a second model reads the pairs
Cites D-PIPE-INVARIANTS (M1, I2, V5), D-QA-01. Decision: each check names one `element` and one
`requirement`, and holds `spec_line_sha256`, the hash of that requirement's `Pass/fail:` line. The
lint (`qa_check.py --lint --spec S --check-file F`, stage `qa-checks`) exits 1 when a cited requirement
or element does not exist in the spec, when the requirement does not cite the element, when the line's
hash differs from the spec's today (the spec moved; the check stales), or when a requirement with a
`Pass/fail:` line has neither a check nor an `[[exempt]]` entry with a reason. Zero checks exits 2 (a fail row
with `no_verdict`): an empty set never passes. Checks join the trail through the requirement id, so no new ledger link kind
is needed. Lint proves shape and reach; only a reader can prove that `plain` and `steps` describe the
same act. So stage `qa-checks-inspection` records a verdict from a model that did not write the file
(I2, as `spec-inspection` does), and its report lists each pair it judged. The exempt list shows to the
owner at ring 2 (E-STAGE-08), so an exemption cannot hide. Why this one: the trail from element to
check stays walkable, and a requirement cannot lose its check by silence. What the other costs: lint
only (a plain step that does not match its machine step passes); checks written with no spec cite (no
way to see a dropped one). What this one costs: one more short gate and one model call per spec
revision. Pass/fail: the owner confirms with one command. A spec with three requirements, two checks and
no exemption for the third exits 1 naming the third; editing the Pass/fail line of a covered
requirement exits 1 with `spec_moved <id>`; a check citing `R-ACME-99` exits 1; a verdict from the file's
author model is refused and no row lands.

#### E-STAGE-03 · The file's bytes are pinned in both rows; a script proves the sets equal
Cites D-QA-01, D-PIPE-LEDGER (M1: hashes pinned), D-PIPE-INVARIANTS (M1). Decision: the check file is
an `--input` of the `staging` row and of the `mike-test` row, so each row's stored `inputs` holds its
path and `sha256`. Each ring also writes one result line per check carrying `checks_file_sha256` and
`check_sha256` (the hash of that check's canonical JSON: sorted keys, no spaces, UTF-8). The checker
for each ring exits 2 (a fail row, `no_verdict` first) on results whose file hash differs from the file on disk, whose id
set differs from the file's (a dropped, added or duplicated id), or whose `check_sha256` differs from
the file's check (a reword). The row's report opens with one fixed line,
`qa: ring=<1|2> checks=<n> pass=<p> fail=<f> blocked=<b> sha=<first 12 hex of the file>`. A third mode,
`qa_check.py --same-set`, replays the ledger the way `pipeline_config.py` does (a temp copy, no write)
and exits 0 only when the latest `staging` row and the latest `mike-test` row store the same hash for
the check file. Why this one: "same checks" becomes something the ledger shows and a script re-proves,
and no agent's word counts. What the other costs: a hash only in the report (an agent can type any
text there); a signed copy of the file per ring (two copies, the drift again). What this one costs: a
canonical form to define and to keep stable. Pass/fail: the owner runs `--same-set` and reads one
line, `same-set ok sha=<12 hex>`; after a one-character edit to the file it exits 1 naming both rows;
a ring-2 results file that lacks one id exits 2, a fail row with `no_verdict` first; one that rewords an `expect_text` does the same.

## Staging (ring 1)

Config. A project's own `.truth/qa.toml` holds every value (open question 5); the plugin names no
project, host or account. Invented example:

```toml
schema = "truth-qa-config/1"

[environments.stage-a]
url        = "https://staging.example.test"
data       = "synthetic"
profile    = "stage-a-profile"                       # a browser sign-in the driver may use, by alias
build_read = [ { do = "open", at = "/version" }, { do = "read", target = "Build", as = "build" } ]

[staging]
environment = "stage-a"
driver      = "openclaw"
timeout_s   = 900                                    # read by the workflow's agent step, not by the gate
```

#### E-STAGE-04 · The deployed build and its environment come from config; a missing piece refuses
Cites D-PIPE-STAGES (Staging: "deployed build, on the environment the config names"), D-PIPE-RINGS,
D-PIPE-AGNOSTIC. Decision: before any check runs, `qa_check.py --build` (outside the gate, so a refusal writes no row) reads the config, finds the
named environment, runs its `build_read` steps through the driver, and writes
`.truth/qa/<slug>/build.json` (environment name, url, the build id it read, driver name, `driver_version`, which the script computes as the sha256 of the adapter files and never takes from the driver; no
clock value, so the same build and driver give the same bytes). The workflow passes the commit the codebase gate
passed on; a build id that differs exits 2 with `build_mismatch`: a result for another build says
nothing about this one. The script exits 2 and writes no row when the config file, the environment, the
driver name, the check file or the codebase row is missing, when the build id cannot be read, when
`data` is not `synthetic` (open question 6), or when the latest `codebase` row did not pass. No
`codebase` row exists yet, so `--build` refuses until that phase lands. A refusal
writes no row, so the dashboard shows the phase unchanged. Why this one: results for a build nobody
named, on an environment nobody chose, never reach a ledger row. What the other costs: a default
environment baked in (a silent run on the wrong host); trusting the build the workflow thinks it
deployed (the proof the owner wants is what the environment says about itself). What this one costs: a
project must expose its build id on a page. Pass/fail: the owner confirms from the refusal text. With
no `.truth/qa.toml`, `--build` exits 2 and prints `no_config`; with the environment's page showing a
commit other than the passed one it exits 2 and prints both; with `data = "real"` it exits 2; none of
these writes a row.

#### E-STAGE-05 · The UI driver sits behind an adapter seam and reports what it saw, never a verdict
Cites D-PIPE-AGNOSTIC, D-PIPE-INVARIANTS (I2: no agent-reported success), D-QA-01. Decision: the config
names the driver (`driver = "openclaw"`). The plugin ships one short adapter contract,
`skills/pipeline/adapters/README.md`, and one file per adapter; `openclaw` comes first, and the
workflow code names no adapter in a prompt or a check. A driver gets one check's `steps`, the
environment's `url` and `profile`, and returns one JSON object per check: `{id, status, observed,
evidence}`, with `status` either `ran` or `blocked` and a reason. It returns no pass or fail. The
script applies `expect` to `observed`. The driver uses the browser tool the project already routes
through its own profile map; it holds no secret, reads none and never clicks a consent screen. A step
that needs a human (a phone code, a CAPTCHA) reads `blocked`, never a guess. A second adapter adds one
file and one config word and changes no check. Why this one: the machine verdict cannot be an
agent's opinion, and the plugin stays agnostic of any one tool. What the other costs: a driver that
returns pass or fail (an optimistic agent flips a red); verbs tied to one tool (every project locked
to it). What this one costs: a small adapter per tool, and a `read` step in each check so there is
something to compare. Pass/fail: the owner reads one adapter file and finds no pass or fail field in its
output shape; a driver answer holding `pass` as a status exits 2 (a fail row, `no_verdict driver_verdict`); `observed` that
differs from `expect.value` makes the row fail whatever the driver said; with `driver = "nonesuch"`
the run refuses before the gate with `no_driver` and no row; `agnostic_check.py` finds 0 hits in the adapter folder.

#### E-STAGE-06 · Every check records evidence; a missing or false one fails closed
Cites D-PIPE-INVARIANTS (M1, I3 spirit: a gate that cannot say no is no gate), D-QA-01. Decision: for
each check the driver saves, under `.truth/qa/<slug>/staging/<run>/`, one screenshot of the page
where the value sat and one read-back text file holding the text it read from the page. The results
line lists both with their `sha256`. `qa_check.py --ring 1` exits 1 when a check has no screenshot or
no read-back, when a stored hash does not match the file, when `observed` does not occur inside the
read-back text (an invented value fails), when a check reads `blocked`, or when `expect` does not hold.
It exits 2 (a fail row, `no_verdict` first) when the results header is missing or the set of ids differs (E-STAGE-03).
A `blocked` check never counts as a pass; its row reads `fail` with `blocked` counted in the `qa:` line, so a
reader can tell a red page from a dead environment. One fixed-path manifest, `.truth/qa/<slug>/staging/evidence.json`, lists
every evidence file as `{id, path, sha256}`; the manifest and the results file, `results.json` beside
it, are inputs of the row, so the row pins the evidence through the manifest and the checker re-hashes
each listed file. A driver could write an observed value and a read-back that agree with each other and
both be false; the owner pass (E-STAGE-08) is the control for that. The folder stays out of git; only the hashes ride in the committed ledger (open question
7). Why this one: a green row always has a picture and a text a person can open, and a made-up result
cannot pass. What the other costs: a driver's own word as proof; a screenshot only (a value no one can
search or compare). What this one costs: disk for the evidence and a rule that old runs get pruned.
Pass/fail: the owner opens one check's folder and sees a screenshot and a text file in under ten
seconds; deleting the screenshot and re-running `--ring 1` exits 1 naming the id; editing the read-back so
the observed value no longer occurs exits 1; one `blocked` check turns the row red with `blocked=1` in the
`qa:` line.

#### E-STAGE-07 · Resume and stale rules for staging
Cites D-PIPE-LEDGER, D-PIPE-BUILD, D-PIPE-INVARIANTS (M1). Decision: the workflow first reads the
deployed build id (`--build`, which rewrites `build.json` to the same bytes when nothing deployed), then
asks `gate_phase.py --resume-only` with four inputs, always these four paths: the check file,
`build.json`, `results.json` and `evidence.json`. A hit (the latest `staging` row passed on exactly
those bytes) is confirmed by `qa_check.py --verify-evidence`, a read-only re-hash of every file the
manifest lists (exit 0 or 1), and then skips the run and writes no row; a mismatch forces a rerun. Any other
answer runs the driver over every check (never a subset: ring 1 costs minutes), then calls the gate with
`--force` and the same four inputs, so the row pins what ran. The probe and the row hash the same path
set, and the per-run evidence folders never enter it. A changed check
file, a changed build id or an edited results or manifest file changes the hash (an edited evidence file fails the re-hash), so the next resume
misses. A run the driver started and never finished leaves no results header, so the next call refuses
and runs again. A staging row never resumes into `mike-test`; the second phase asks its own question
(E-STAGE-10). Why this one: the same rule every other gate follows, with the build id as one more
byte-pinned input. What the other costs: trusting the workflow's belief about the deployed build; a
resume keyed on the commit alone (a redeploy of the same commit that changed behavior goes unseen).
What this one costs: a run that finished the driver but died before the gate call reruns the driver.
Pass/fail: the owner reads the workflow's returned phase list: a second run with nothing changed
shows `staging` skipped with the same row id; after a redeploy that changes the build id it shows a
new row; after a one-byte edit to the check file it shows a new row.

## Owner test (ring 2)

#### E-STAGE-08 · The owner test opens only after a full staging pass, and the owner clicks through the real UI himself
Cites D-QA-03, D-QA-01, D-QA-02, D-PIPE-INVARIANTS (V5), D-PIPE-RINGS. Decision: `mike-test` starts only
when the latest `staging` row passed on the same build id and the same check-file hash as now on disk,
with every check `pass` (no `blocked`, none skipped). Until then the owner gets nothing: no partial
result, no question, no dashboard prompt for him. `qa_owner.py prepare` (outside the gate) refuses with
`staging_not_green` otherwise, writes no row and sends nothing to him. `qa_check.py --ring 2` also
requires the latest `staging` row to pass on the same hashes (exit 2, `no_verdict`), and never reads
staging results to decide his picks. Once the gate opens, the agent hands him one
ready list: for each check, in file order, its id, one link to the page where the check starts, the
`plain` steps and the `expect_text`. It also lists the `[[exempt]]` entries with their reasons. The owner
clicks through the real UI himself, follows the plain steps of those same checks, and gives one `pass` or
`fail` per check. The agent records each answer (E-STAGE-09); it does his reading of the page for him in
no case. The owner adds, drops or rewords no check; the agent cannot either (E-STAGE-03). A step that
needs his own device (his phone, a code) falls to him by the same rule, and the check's `human_only`
note says why. This phase is the one exception to D-QA-02, set by the owner (D-QA-03) for this phase
only; every other step, here and in other phases, keeps the hands-off rule. The purpose reads in one
line: staging passed everything, and the owner checks that openclaw gave no false positive. Staging
shows him nothing on the way: by default he runs blind, and staging's evidence appears only for a check
where his result differs from staging's (open question 1). Why this one: a person's own eyes on the real
page catch what a driver reads wrong, and a full staging pass first means his hours go to confirming,
never to finding known reds. What the other costs: the agent walks the pages and he only judges (no
independent look at the page, so a driver blind spot hides twice); showing him partial or red staging
results (he spends hours on a build already known bad, and he reads with staging's answer in his
head). What this one costs: his clicking time, and a full rerun path after each fix (E-STAGE-10).
Pass/fail: the owner confirms by looking at his list: with one staging check red, he sees nothing at
all; with staging all green he sees one list holding, per check, an id, a link, plain steps and an
expected sentence, in under ten seconds, and no staging screenshot or value; `qa_owner.py prepare` run
with a stale staging row (changed build or file) refuses and sends nothing.

#### E-STAGE-09 · His pick lands as a pinned line, then a ledger row; a staging pass he fails files a false positive
Cites D-QA-03, D-QA-02, D-PIPE-LEDGER, D-PIPE-INVARIANTS (V5, M1, I3), D-PIPE-RINGS. Decision:
`qa_owner.py record` appends one line per pick to `.truth/qa/<slug>/mike-test.jsonl`: the check id,
`check_sha256`, `checks_file_sha256`, the build id, the hash of the list text he saw, his answer word
exactly as the decision surface returned it, a note when the answer is `fail`, and a `session` cite. It
refuses a word that is neither `pass` nor `fail`, a hash that differs from the file, a build that
differs from `build.json`, or a pick for a check whose staging line is not `pass`. A pick records a
decision plus his own eyes on the page, and no signoff row is written: the dashboard counts those as
design sign-off, and a signoff carries no hash. When he has answered every check, the workflow calls `gate_phase.py --stage mike-test --force` with inputs `{check file,
build.json, mike-test results}` and checker `qa_check.py --ring 2`. The row's status follows that exit
code: 0 only when every file check has a `pass` on the current hashes. The row carries no model (a
person decided). The pick counts as an independent check for three reasons: he sees the real page and
the expected sentence and not staging's answer, `qa_check.py` never reads staging's result to decide
his, and the words he gave sit in the row's inputs, so a row cannot say pass with no pick behind it.
A check that staging passed and the owner fails is a **false positive**: it gets its own finding kind,
`false_positive`, in the results file and as the first-line count `false_positive=<f>` in the row's
report, separate from an ordinary `fail` (which a check staging also failed can never be, since the
owner test never opens then). `qa_owner.py record` writes it as soon as his `fail` lands against a
staging `pass`, and only then shows him staging's evidence for that check, beside his note (open
question 2). A false positive sends the work back to ring 1 and also marks the check and the driver as
suspects: the Spec phase reads the finding to fix the check text, and the adapter's maintainer reads it to
fix the driver, so a rerun of the same check on the same driver cannot pass again by luck. The build
alone does not clear it. Why this one: the owner chose this phase to catch false positives, so it
must name them and route them to the check and the driver, not only the build. What the other costs: a
plain `fail` row (a staging miss hides inside a build bug and the check never improves); a signoff
row per check (wrong phase, no hash). What this one costs: his recorded words hold the same trust as
any recorded reply, and the agent could still misrecord them (open question 13). Pass/fail: the owner
runs `qa_owner.py audit` and reads each check's id, his word and the session cite in under ten seconds;
a `record` with the word `ok` exits 2 and writes no line; a pick pinned to an old build exits 2; one
`fail` against a staging `pass` turns the `mike-test` row red with `false_positive=1` leading the
report and the check id named; `ledger.py signoff` never runs in this phase.

## Order, stops and the dashboard

#### E-STAGE-10 · Order: codebase, staging, owner test; red drops inward; any change makes results stale
Cites D-PIPE-RINGS, D-PIPE-STAGES, D-PIPE-BUILD, D-QA-01, D-QA-03. Decision: `pipeline.workflow.js` takes
one new optional arg, `qa` (an object naming the check file path, the config path and the commit;
absent, every prompt, schema, label, log line, throw, row and result stays byte for byte today's). With
it, the order after Spec inspection runs `qa-checks`, then `qa-checks-inspection`, and after the
codebase gate `staging`, then `mike-test`, then the demo (not yet built). Stop rules: a red `staging`
row stops the run with `stopped_at: "staging"`, and `mike-test` never starts; the owner then receives
nothing (E-STAGE-08). A red `mike-test` row stops the run with `stopped_at: "mike-test"`. Red routing
follows the ring rule. A red at `staging` goes to ring 0: fix, codebase gate, new build, staging again.
A red at `mike-test` drops one ring in, to ring 1: the fix passes ring 0 first, the new build deploys,
staging runs every check again, and the owner reads his list again from the first check (open
question 3). A `false_positive` also routes to the Spec phase (the check text) and to the adapter (the
driver), and it blocks a plain rerun: the next staging row needs a changed check file or a changed
driver version recorded in `build.json`, else `qa_check.py --ring 1` exits 2 (a fail row,
`no_verdict false_positive_unaddressed <id>`). A red whose note blames the check text and not the build goes to
the Spec phase; the new check file stales both rings. A changed check file or a changed build id
changes the stored input hash, so the older `staging` and `mike-test` rows read stale, and
`qa_check.py --ring 2` exits 2 (a fail row, `no_verdict`) on picks pinned to a build or a file that moved. Why this one: red cannot
skip a ring, the owner never sees a build staging rejected, and a result never outlives the thing it
tested. What the other costs: letting the owner see a red staging (hours spent on a known fail);
reusing picks across builds (a pass on code that changed); rerunning the same driver on a known
false positive (it can pass by luck). What this one costs: a full rerun after each fix. Pass/fail: the
owner reads the workflow's return: with one failing check, the list ends at `staging` with
`stopped_at: "staging"` and no `mike-test` entry; after a false positive, a staging rerun with the
check file and the driver version unchanged records a fail row naming the id; a second owner-test session after a
one-byte change to the check file refuses with the stale reason and no row; a `qa`-less run returns the same keys
it returns today.

#### E-STAGE-11 · The dashboard shows the two phases as plain chips; the pills do not move
Cites D-PIPE-INVARIANTS (V5, M1), D-PIPE-RINGS, D-QA-03, E-DASH-02, R-DASH-04. Decision: the signed
dashboard design stands as written. One stage's latest row decides a chip, with the fixed reasons E-DASH-02
gives: the `staging` chip (ring 1) and the `mike-test` chip (ring 2) read green when the latest row
passed on the inputs now on disk, amber when a stored input changed or went missing (a new check file, a
new build id, a changed manifest), red when the latest row failed, grey with no row. The staging chip
shows state only (passed, stale, failed, not run). Per-check counts, `blocked` counts, `same-set` and
`false_positive` counts stay in the row's report and in `qa_owner.py audit`; no chip carries them, so
the owner sees no partial staging result before staging passes in full (D-QA-03). With no staging pass and no earlier `mike-test` row the
`mike-test` chip reads grey, the plain "no row" state, and nothing on the page asks him for anything.
`dashboard.py` stays as it is. Any richer chip text (counts, a same-checks line, a false-positive count)
needs a named follow-up dashboard revision with its own sign-off (open question 17). Pills keep V5's
meaning and do not move: `verified` stays "the build passed its tests" and `validated` reads the latest
signoff of any decision id, not only the Demo. This design writes no signoff row, so it never moves
`validated`. Staging and the owner test lend evidence to `verified`; neither says what a stakeholder
said. Open question 14 keeps the choice to widen `verified` later. Why this one: the chip carries the
phase's news in the vocabulary the owner already reads, with no change to a signed design and no
partial staging result in front of him. What the other costs: richer chip text now (it contradicts the
signed rule and shows him partial staging counts); a third pill (V5 names two); making `verified` wait
on ring 1 and 2 now (a pill that changes meaning under people who read it). What this one costs: a chip
tells him a phase failed, not which check; he reads the report for that. Ring 1 and ring 2 read amber
at best until both phases write rows; the legend already says so. Pass/fail: the owner opens the
rendered page and sees, for a repo with 12 checks all passing at staging, a green staging chip with no
count on it; with one staging check red, the staging chip reads red, the `mike-test` chip (no earlier row) reads grey and
nothing asks him for anything; after a redeploy the staging chip reads amber; the `verified` and
`validated` pills read the same as before the change on an unchanged ledger (a test compares the two
`pills` outputs).

## Non-goals
- No Demo (ring 3) here. The Demo will read the same check file, show stakeholders the same ids and
  expected sentences, and write its own rows (decision ids starting `DEMO-`). That slice comes next and
  needs its own design. Nothing here blocks it: the check file has no ring-specific field.
- No change to `ledger.py`, `gate_phase.py`, `pipeline_config.py`, `spec_check.py` or `dashboard.py`
  (the chip text follow-up in open question 17 would be its own signed revision).
  New code stands beside them: `qa_check.py`, `qa_owner.py`, the adapter contract and, in the workflow,
  the `qa` arg. Each arrives through claims, tests, review, handoff, never by hand (CLAUDE.md §2).
- No second UI verdict from a model. A model reads the check pairs (E-STAGE-02); it never judges a page.
- No new ledger table and no new link kind. The pick rides in a gate row and its inputs.
- No project names, hosts, accounts, people or tool commands in the plugin; the config holds them.
- No auto-pass for the owner test, no skipping it when staging looks perfect, and no owner picks for
  checks he has not seen.
- No test of stakeholders' values or the formulas; those are other loops (sign-off, dashboard match).

## Open questions (each with the default this design assumes)
1. **Staging evidence before his pick (E-STAGE-08, E-STAGE-09):** Default: no. He runs blind and sees staging's
   evidence only for a check where his result differs from staging's. The alternative (evidence beside the
   page from the start) may sway his pick and hides the false positives he came to find.
2. **Same driver after a false positive (E-STAGE-10):** Default: a rerun needs a changed check file or a
   changed driver version first. The alternative (rerun at once) can pass by luck and bury the finding.
3. **Rerun scope after a new build (E-STAGE-10):** Default: every check again at both rings; a fix can
   break a neighbor. Picks on the same build and the same file survive an interrupted session.
4. **Stop at the first owner `fail` (E-STAGE-08):** Default: no. He finishes the whole list, so every
   false positive surfaces in one pass and the fixer gets the full list.
5. **Where the config lives (staging section):** Default: `.truth/qa.toml`, a separate file with schema
   `truth-qa-config/1`, so `pipeline_config.py` (unknown key exits 1) stays untouched; adding
   `environments` and `staging` tables to `pipeline.toml` waits for a later bump.
6. **Real data on staging (E-STAGE-04):** Default: refused; staging runs on `synthetic` data until a
   decision record names approvals the way `runners.*.approvals` do.
7. **Evidence storage (E-STAGE-06):** Default: a gitignored folder under `.truth/qa/`; the ledger keeps
   hashes. A clone with no evidence reads amber, never green. Pruning keeps the latest run per build.
8. **Which tiers run these phases:** Default: tier A runs both; tiers B and C run them only when the
   file holds checks, and a tier with no UI records `not_run` and reads grey, never green.
9. **Check ids when the spec changes (E-STAGE-01):** Default: an id stays while its meaning stays; any
   byte change in a check still stales both rings through its hash.
10. **Who runs the owner test when the owner is away:** Default: nobody; the phase waits. A check never
    moves to a deputy without a decision record.
11. **Dashboard phase table (E-STAGE-11):** `qa-checks` and `qa-checks-inspection` color nothing today.
    Default: leave them under "other rows"; a later slice adds a phase.
12. **This design's own elements:** the dashboard lint wants a shape per element, E-STAGE-01..11 here.
    Default: yes, tracked with the build dashboard design's open question 13.
13. **Misrecorded picks (E-STAGE-09):** Default: the same trust as a recorded reply in the design-docs
    skill (words pinned, `audit` lists them); a harder proof waits for a way to read the selector's own
    log.
14. **Should `verified` wait for staging and the owner test (E-STAGE-11):** Default: no; the pill keeps
    today's meaning. Today `pills` reads `ship`; a parallel build moves it to `codebase`. This design
    reads neither and tests `pills` before and after on an unchanged ledger.
15. **Sign-in on the environment (E-STAGE-05):** Default: the driver uses the profile alias the config
    names; any step that needs a human reads `blocked` and the phase fails closed.
16. **Driver timeout (E-STAGE-04):** Default: 900 s per run, a config key that the workflow's agent step reads;
    `gate_phase.py --timeout` covers only the checker. A timeout leaves no results header, so the
    next call records `no_verdict` and reruns.
17. **Richer chip text (E-STAGE-11):** counts, a same-checks line and a false-positive count on the
    chips. Default: a named follow-up dashboard revision with its own sign-off, built after this
    design; until then chips stay on the plain latest-row rule, and the staging chip never shows counts
    while staging has not passed in full.
