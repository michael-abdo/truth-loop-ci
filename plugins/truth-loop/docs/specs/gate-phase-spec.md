# Gate phase driver — spec (build step 7, first slice)

Design: `docs/design/gate-phase-design.md` (E-GATE-01…06). Checked by
`skills/pipeline/scripts/spec_check.py --spec <this file> --design <that file>`. Builds one script,
`skills/pipeline/scripts/gate_phase.py`, and binds the first slice of
`skills/pipeline/scripts/pipeline.workflow.js` (phases `spec`, `spec-inspection`, `dashboard-match`).
Conventions mirror `spec_check.py` and `ledger.py`: standard library only, `python3 -I` from any
directory, one JSON object on stdout past argument parsing, free text on stderr. The driver's own exit
code means: 0 = a pass, a skip or a resume-only answer (hit or miss; only `skipped` tells those two
apart), 1 = this run wrote a `fail` row, 2 = refusal, no row reported (R-GATE-05); the checker's exit
code lives in the JSON, never in the driver's. The plugin names no project.

Revision 9 (2026-11-12) folds in the eighth spec inspection
(`docs/inspections/gate-phase-spec-inspection.md` as it stood on 2026-11-12 after revision 8): verdict
pass, 0 blocking findings and 6 non-blocking, tagged `(L-n)` as that report numbers them, each with
that report's default; and owner decision D17 of `docs/inspections/round4-reviewer-claims-audit.md`.
L-1 (one relay wrote both the verdict line and `--status`, so one slip made in both places landed a
`pass` row) → R-GATE-09 (the relay rule, phase 2 and two Pass/fail steps), with R-GATE-07; E-GATE-06
amended: the inspector writes the report file itself, the flag comes from its own answer, and no
mechanical agent writes a file. The last part of J-4's open question is settled, and a new one logs
what stays open (a report file the inspector did not rewrite). L-2 (a `pass` row that no inspection
made turned the probe into a hit) → R-GATE-02 and its Pass/fail line; E-GATE-03 amended; N-9's open
question keeps its checker-mode half. L-3 (two edges of the catch-all) → R-GATE-03 and R-GATE-05 (the
row keys, the exit rule, token 8 and one Pass/fail step); the open question on `ledger.py`'s write
order names the new case. L-4 (which text the row stores) → R-GATE-07 and token 4 of R-GATE-05, with
an open question for the reading check that stands in. L-5 → E-GATE-03 amended, wording only. L-6 →
R-GATE-02 and R-GATE-05 drop the read order; the K-6 open question is settled and removed. D17 (an
`id` that holds JSON `true`) → R-GATE-13 and its Pass/fail line, with an open question for two more
shapes of `id`.

Revision 8 (2026-11-12) folds in the seventh spec inspection
(`docs/inspections/gate-phase-spec-inspection.md` as it stood on 2026-11-12 after revision 7): verdict
pass, 0 blocking findings and 7 non-blocking, tagged `(K-n)` as that report numbers them, each with
that report's default. K-1 (the J-1 step let two wrong stamps pass) → R-GATE-02's Pass/fail line: the
copy keeps its modification time, and two new steps use a linked design input. K-2 (the reason given
for the residual; a middle link) → the frozen-copy open question, wording only. K-3 (two sentences
that read as absolute) → R-GATE-02 and R-GATE-09 phase 2, wording only, with the "In checker mode"
open question as their target; the instant they leave open starts at the row call's own reading of the
inputs, the values token 7 compares, a little before the check that report names. K-4 → E-GATE-03
amended ("names the repair that works"); the open question that J-9 left on that sentence is settled
and removed. K-5 (the report file given as an input) → one more throw in R-GATE-09. K-6 (where the
stamp falls beside the hash) → R-GATE-02 and R-GATE-05, with an open question for the one part no step
can show, the order of the two reads. K-7 (a dropped verdict line with a flipped status) → R-GATE-07,
with token 4 of R-GATE-05, R-GATE-09 phase 2 and the rule under Requirements: the verdict-line part of
J-4's default is a rule now, in the strict form K-7 names, and that open question keeps its other two
parts. The new case takes the token `report_unreadable`, no new one: R-GATE-07 already owns that token
and now defines this case under it, K-7 and J-4's default both name it, and its probe sits where the
report is read, before every ledger probe and any row, so the token order of R-GATE-05 stays as it
was.

Revision 7 (2026-11-12) answered the sixth spec inspection
(`docs/inspections/gate-phase-spec-inspection.md` as it stood on 2026-11-12 after revision 6): 1
blocking finding and 8 non-blocking, tagged `(J-n)` as that report numbers them. J-1 (an edit undone
before the row call lands a verdict on bytes no model read) → R-GATE-02 (`input_stamp`,
`--expect-input-stamp`), with R-GATE-01, R-GATE-05 (token 7), R-GATE-07 and R-GATE-09; E-GATE-03
amended. Of the two fixes offered it takes the driver's: every gate rule stays in the driver
(E-GATE-01) and the workflow gains one flag, where the frozen copy adds a copy step, a second probe
and a prompt rule. The frozen copy, with what the stamp cannot see, → an open question; the "under a
second" question keeps its checker-mode half. J-2…J-8 → one open question each, with the report's
default. J-9 → R-GATE-03 and R-GATE-09 (two wordings), N-8's default and an open question. R-GATE-01,
R-GATE-07, R-GATE-09 and R-GATE-13 point to the defaults that widen them.

Revision 6 (2026-11-12) answered the fifth spec inspection
(`docs/inspections/gate-phase-spec-inspection.md` as it stood on 2026-11-12 after revision 5), the
first under PIPELINE.md I2's severity rule: 2 blocking findings and 9 non-blocking, tagged `(B-n)` and
`(N-n)` as that report numbers them. B-1 (an inspection verdict on bytes no model read) → R-GATE-02
(`--expect-input-hash`), with R-GATE-01, token 7 `inputs_changed` of R-GATE-05, R-GATE-07 and
R-GATE-09; E-GATE-03 amended; its checker-mode half → an open question. B-2 (a pin outside the repo
against R-DASH-09) → R-GATE-12; R-DASH-09 and E-DASH-06 amended in the same commit, and the open
question that accepted the clash now asks only for a checker finding. N-1…N-9 → one open question
each, with the report's default (N-2 rewrites the model-alias question); R-GATE-01, R-GATE-07,
R-GATE-09 and R-GATE-13 point to the defaults that widen them. R-GATE-09 also states the inspector's
verdict rule.

Revision 5 (2026-11-12) answered the 12 findings of the fourth spec inspection
(`docs/inspections/gate-phase-spec-inspection.md` as it stood on 2026-11-12 after revision 4, numbered
H-1…H-12 here in that report's order); each requirement names the findings it closes as `(H-n)`. H-1
(a repair that cannot repair) → R-GATE-13, the `internal_error` token of R-GATE-05, a non-goal and
three open questions;
E-GATE-03 amended. H-2 (an "empty report" beside stderr) → R-GATE-03. H-3 (`force_inspection` on a
hit) → E-GATE-03 amended, tagged in R-GATE-09. H-4 (the probe's working folder and Pass/fail step, an
absolute `repo`, the `models` values) → R-GATE-09. H-5 (Pass/fail steps that resume skips) →
R-GATE-03, R-GATE-11 and, from a dry run of every Pass/fail line, the fresh-repo rule under
Requirements with R-GATE-05, R-GATE-06 and R-GATE-10. H-6 → R-GATE-09. H-7 (the replacement count) →
R-GATE-03. H-8 (the base of `--report-file`) → R-GATE-07. H-9 ("appended") → R-GATE-05. H-10 → E-GATE-01 amended, tagged in R-GATE-09. H-11 (the
path step) → R-GATE-12; R-DASH-03 amended in the same commit. H-12 → R-GATE-02. Where the built tools
already decide a case (what a rebuild repairs, Python's decoding, the report file's base, the
commands' working folder), the rule states that behaviour and adds none.

Revision 4 (2026-11-12) answered the 14 findings of the third spec inspection (an earlier content of
that same inspection file, kept in git history, numbered G-1…G-14 here in
that report's order); each requirement names the findings it closes as `(G-n)`. G-1 (the in-step test
compared ids only, so resume could give a false skip) → R-GATE-13. G-2 (two rules for one report) →
R-GATE-03, R-GATE-04, R-GATE-06; E-GATE-02 amended. G-3 (a fault after the checker started) →
R-GATE-05, R-GATE-03. G-4 (the checker's code per pin reading; a pin outside the repo) → R-GATE-12 and
an open question; R-DASH-03 amended. G-5 (the row count on a void call) → R-GATE-09 and an open
question. G-6 (the formula probe) → R-GATE-09 and an open question; E-GATE-06 amended. G-7 (the
inert-line rule) → R-GATE-12; R-DASH-02 and R-DASH-03 amended in the same commit. G-8 (UTF-8
replacement) → R-GATE-03, R-GATE-05. G-9 (a Pass/fail check on a call no rule requires) → R-GATE-05.
G-10 (token 5 against token 6; where hashing falls) → R-GATE-05, R-GATE-13. G-11 (`checker.exit` on a
signal death) → R-GATE-04. G-12 → R-GATE-01. G-13 (open values in the call lines and the return) →
R-GATE-09. G-14 (undefined terms) → R-GATE-07, R-GATE-09, R-GATE-10, R-GATE-12. The inspection's minor
note: the `(F-12)` and `(F-13)` tags now stand in R-GATE-10 and R-GATE-09. Where a finding asked for a
character set or an edge case that the built tools already decide one way, the rule states that
behaviour and adds none.

Revision 3 (2026-11-11) answered the 14 findings of the second spec inspection (an earlier content of
that same inspection file, kept in git history, numbered F-1…F-14 here in that report's order);
each requirement names the findings it closes as `(F-n)`. F-1 (a fresh clone cannot resume or rebuild)
→ R-GATE-13 (new), with R-GATE-05, R-GATE-06 and R-GATE-10. F-2 (a resume-only miss read as "green"
or "stop") → R-GATE-05, R-GATE-02, R-GATE-09. F-3 (blank model names) → R-GATE-07, R-GATE-01,
R-GATE-09. F-4 (`pin` and `checker` in the key set) → R-GATE-05, R-GATE-12. F-5 (the checker's name)
→ R-GATE-11. F-6 (no outcome for a run that prints no JSON) → R-GATE-05, R-GATE-09, with R-GATE-10 and
R-GATE-12 for the unreadable file. F-7 ("verbatim" against a capped report) → R-GATE-03, R-GATE-06;
E-GATE-02 and R-DASH-09 amended. F-8 (`dashboard: false` on any spec) → R-GATE-09 and the tier
non-goal. F-9 (open cases on the command line) → R-GATE-01, R-GATE-09. F-10 (bytecode check) →
R-GATE-08. F-11 (the pin line rule) → R-GATE-12; R-DASH-03 amended. F-12 → R-GATE-10. F-13 and F-14 →
R-GATE-09. Owner decisions D5, D7, D9, D10, D11, D12, D14 and D15 of
`docs/inspections/round3-reviewer-claims-audit.md` keep their defaults and are cited as `(D-n)`; the
defaults the claims doc assumed in its questions Q1, Q4 and Q14–Q17 become rules here, cited as
`(claims Q-n)`. Where a finding offered two fixes, the rule takes the one that fails closed and is
simplest to check, and the open-questions section keeps the other with its default.

Revision 2 (2026-11-10) answered the 19 findings of the first spec inspection (the earlier content of
that same inspection file, kept in git history); requirements name those findings as `(I-n)`.

## Requirements

Unless it says otherwise, each Pass/fail line starts from a fresh repo with no `.truth/` folder and
runs its steps in the order written, on that one repo and slug (H-5), and each inspection call in it
names a stage that ends in `-inspection`, carries `--expect-input-hash` and `--expect-input-stamp`
with the `input_hash` and `input_stamp` that a `--resume-only` call on the same stage and inputs
prints just before it (B-1, J-1), and names a report file whose first line reads `verdict: ` followed
by that call's `--status` (K-7).

#### R-GATE-01 · Command line and modes
Elements: E-GATE-01
The driver runs one gate for one stage, in exactly one of three modes:
- checker mode: `gate_phase.py <common> [--pin-input <spec path> …] [--timeout <seconds>] [--force]
  -- <checker argv…>` (R-GATE-03, R-GATE-04, R-GATE-12);
- inspection mode: `gate_phase.py <common> --inspection --model <inspector> --independent-of <author>
  --status pass|fail --report-file <path> --expect-input-hash <hex> --expect-input-stamp <hex>`
  (R-GATE-07, R-GATE-02);
- resume-only mode: `gate_phase.py <common> --resume-only` (R-GATE-02).

`<common>` is the four common flags, all required: `--repo <dir> --slug <slug> --stage <stage>
--input <path> [--input <path> …]`. The first `--` ends the driver's flags; everything after it is the
checker's argv, run as given, no shell. Four values must match a pattern in full (a trailing newline
fails, D9): `<stage>` matches `[a-z][a-z0-9-]*(:[a-z0-9][a-z0-9._-]*)?`, so `spec`, `dashboard-match`,
`infra:runner-a` and `tool:spec_check.py` pass and `Spec`, `spec:` and `:x` fail (I-7); `<slug>` matches
`[A-Za-z0-9][A-Za-z0-9._-]*`, so it holds no path separator and is safe inside a file name (R-GATE-09);
`<seconds>` matches `([0-9]+\.?[0-9]*|\.[0-9]+)([eE][+-]?[0-9]+)?` and its value is finite and greater
than 0 (default `600`), so `1`, `1.5`, `.5` and `1e0` pass and `0`, `-1`, `+1`, `inf`, `nan`, `1e999`
and `abc` fail; each `<hex>` matches `[0-9a-f]{64}` (B-1, J-1).

A usage refusal prints usage and one reason line on stderr, nothing on stdout, exits 2, and creates or
changes nothing under `--repo`, not even `.truth/` (I-13). This is the complete list (F-9; the
defaults of N-9 and J-2 add one each, open questions):
- (a) no mode, or more than one mode;
- (b) checker mode with nothing after `--`;
- (c) a missing common flag: no `--repo`, no `--slug`, no `--stage`, or no `--input`;
- (d) an unknown flag (an abbreviation such as `--rep` is unknown), a flag without its value, or a
  bare argument before `--`;
- (e) any flag other than `--input` and `--pin-input` given more than once;
- (f) a `--stage`, `--slug`, `--timeout`, `--expect-input-hash` or `--expect-input-stamp` value that
  fails its rule above;
- (g) a `--repo` that is not a directory;
- (h) an `--input` or `--pin-input` whose name or resolved target lies outside `--repo`, or that names
  `--repo` itself; stderr names the path as typed (R-GATE-10);
- (i) a flag of another mode: `--model`, `--independent-of`, `--status`, `--report-file`,
  `--expect-input-hash` or `--expect-input-stamp` outside inspection mode; `--timeout`, `--force` or
  `--pin-input` outside checker mode (so resume-only mode takes the four common flags alone);
- (j) inspection mode without all six of its flags, a `--status` other than `pass` or `fail`, or a
  model name that is empty after trimming or holds a line break (R-GATE-07; F-3, G-12);
- (k) `-h` or `--help`: the help text goes to stderr and the exit is 2, so a help run never reads as a
  pass.
Pass/fail: run with `--stage Spec` (capital) and a valid checker; stderr shows usage, stdout is empty, exit 2. Run with `--stage infra:runner-a`; stdout is one JSON object. Run with `--input ../outside.md` (a file one level above `--repo`); stderr names `../outside.md`, stdout is empty, exit 2. In a repo with no `.truth/` folder, run each of `--timeout inf`, `--slug a/b`, `--repo` given twice, `--bogus`, and `--resume-only --timeout 5`; each exits 2 with empty stdout, and no `.truth/` folder appears.

#### R-GATE-02 · Resume before a checker run; never before an inspection
Elements: E-GATE-03
In checker mode the driver asks the ledger the same question as `ledger.py --repo R --slug S resume
--stage ST --input …` (same answer for the same ledger and inputs, the two stores being in step,
R-GATE-13) before running anything. When the answer is `"skip": true` and `--force` is absent, the
driver prints the full R-GATE-05 object with `skipped: true`, `ok: true`, `status: null`,
`row_id: null`, `checker: null`, `input_hash` and `inputs` filled, `resume` = the answer,
`report_bytes: null`, exits 0, runs no checker and appends no row (I-12). When the answer is
`skip: false`, or `--force` is given, the checker runs. No ledger yet (no `.truth/` in the repo, or one
with no rows) counts as `skip: false`. Inspection mode (R-GATE-07) never consults resume: every verdict
the driver does not refuse (exit 2) becomes a row (H-12), because the model has already spent its answer by the time the driver runs
(I-1). The caller asks first through resume-only mode, which prints the same object with `skipped` =
the resume answer's `skip`, `ok` = that same value, `status: null`, `row_id: null`, `checker: null`,
writes no row, and exits 0 on a hit and on a miss alike: exit 0 there means "the question was
answered", and only `skipped` tells a hit from a miss (F-2, claims Q16). On a stage that ends in
`-inspection`, resume-only mode adds one test to the ledger's answer (L-2): a `skip: true` answer
counts as a hit only when the gate row it names (its `gate_id`, the latest `gate` row of that slug and
stage) reads `checker: inspection` and holds a `model` with at least one non-blank character (a blank
being what R-GATE-12 defines). Any other row turns the answer into a miss: the driver prints
`skipped: false`, `ok: false` and a `resume` that holds `skip: false`, the ledger's own `input_hash`
and `gate_id`, and a `reason` in free text; it exits 0 and writes no row. So a `pass` row that no
inspection made (a `ledger.py gate` call that names no model, a row under another checker's name)
never lets the caller skip the inspector (R-GATE-09). An inspection row lands only
when the inputs' bytes and change times read, in the row call's own pass over them (the values its
token-7 check compares, R-GATE-05), as they did at that probe (B-1, J-1, K-3).
Resume-only and inspection mode print `input_stamp`: the sha256 hex of the decimal `st_ctime_ns`
values, two per entry of `inputs` in order (of the input's own name by `os.lstat`, then of the file it
reaches by `os.stat`; the change time on POSIX systems), each followed by `\n`; `null` exactly when
`input_hash` is. In both modes the driver reads each input's two change times in the same pass as its
bytes; a fault in that pass counts as a fault before the inputs were hashed (R-GATE-05):
`inputs` is `[]` and `input_hash` and `input_stamp` are both `null`, so no answer carries one of the
two values without the other (K-6). Note, binding nothing: inside that pass the build may read the
change times and the bytes in either order, since no outcome depends on it (L-6). Inspection mode requires `--expect-input-hash <hex>` and
`--expect-input-stamp <hex>`, the caller passes the probe's `input_hash` and `input_stamp`, and when
the inputs on disk give another hash or another stamp the driver refuses with `inputs_changed`
(R-GATE-05), exit 2, no row, equal bytes included. The rule guarantees this much: a write to an input
between the probe and the row call's pass over the inputs moves its change time, undone or not, and so
does a rename or re-link of the input's own name or of the file it reaches, where the file system
stamps a renamed file, so the token-7 check refuses the call; the instant after that pass, and what a
change time cannot show, stay open questions (K-3). Apart from that one test on an inspection
stage (L-2), resume compares the
input bytes only, never the clock, the checker argv or the checker file (I-2); a stage whose checker
reads the clock (dashboard-match, `--max-age`) must run with `--force` (R-GATE-09).
Pass/fail: record a passing gate with `ledger.py gate` on a spec, then run the driver on the same stage and inputs with a checker command that exits 1; stdout shows `"skipped": true`, `"status": null`, exit 0, the ledger line count is unchanged. Run again with `--force`; a new row appears with status `fail`. Record a passing `spec-inspection` row, then run `--inspection … --status fail` on the same bytes; a new row with status `fail` appears, exit 1. Run `--resume-only` on those bytes; stdout shows `"skipped": false`, `"ok": false`, `"exit": 0` (the latest row failed), the process exits 0, no new line. Change one byte of the spec and run `--inspection … --status pass` with that probe's `input_hash` and `input_stamp`; `"error"` starts `inputs_changed`, exit 2, no new line, and `--resume-only` again shows `"skipped": false` (B-1). Copy the spec to a file outside the repo with `cp -p`, copy that file back over the spec with `cp -p` (the same bytes and the same modification time, K-1) and run that call with the last probe's two values; `"error"` starts `inputs_changed`, `"input_hash"` equals that probe's, exit 2, no new line (J-1). Probe again and run that call with the new `input_stamp` and sixty-four `0`s as `--expect-input-hash`; `"error"` starts `inputs_changed`, exit 2. Run it without `--expect-input-hash`, then without `--expect-input-stamp`; each time stdout is empty, exit 2. Put two design files with different bytes in the repo's `docs/` folder and make a third name there a symbolic link to the first; probe with the spec and that link as the inputs, remove the link and make it again pointing at the second file, remove it and make it again pointing at the first, and run `--inspection … --status pass` on those inputs with that probe's two values; `"error"` starts `inputs_changed`, `"input_hash"` equals that probe's, exit 2, no new line (K-1). Probe again, copy the first design file out of the repo and back over itself with `cp -p`, the link untouched, and run that call with this probe's two values; `"error"` starts `inputs_changed`, `"input_hash"` equals this probe's, exit 2, no new line (K-1). Record `ledger.py --repo <repo> --slug <slug> gate --stage spec-inspection --checker inspection --status pass --input <the spec>`, with no `--model`, the spec named as R-GATE-10 normalizes it, and run `--resume-only --stage spec-inspection` with the spec alone as the input; stdout shows `"skipped": false`, `"ok": false` and a `"resume"` whose `"skip"` is `false`, exit 0, no new line (L-2). Record the same `ledger.py gate` call with `--checker spec_check.py --model opus` and probe again; `"skipped": false` still. Record a pass on that probe's two values with the driver's `--inspection --model opus --independent-of fable --status pass` and probe again; `"skipped": true`, `"ok": true`.

#### R-GATE-03 · Status from the exit code only
Elements: E-GATE-02
For each checker run (a child that exited, died on a signal, hit the timeout or failed to start) the
driver appends exactly one `gate` row, unless a fault after the child started, or after its start
failed, stops the run as `internal_error` (R-GATE-05; G-3, J-9, L-3). The row holds `checker` = the checker's name (R-GATE-11),
`status` = `pass` when the checker exited 0 and `fail` for any other outcome (a non-zero code
including 2, a signal death, a timeout, a
failure to start), `inputs` = the input set, and a `report`. For a checker that ran to its end (an
exit code or a signal death) the report is built from its raw output by one fixed rule (I-15, F-7,
claims Q4):
- the stdout part: the first 65 536 raw bytes of stdout, decoded as UTF-8 with replacement as Python's
  `bytes.decode("utf-8", "replace")` does it: one U+FFFD per maximal subpart of an ill-formed
  subsequence (the Unicode term), so `\xff\xff` gives two and a character the cap cuts gives one
  (G-8, H-7);
  then the note `…[truncated N bytes]` when stdout was longer, where N counts the raw bytes dropped
  (the raw length minus 65 536);
- the stderr part, only when stderr is non-empty: the separator `\n--- stderr ---\n`, then the stderr
  head, which is its first 4 096 raw bytes decoded the same way, with no note.

That report is the stdout part followed by the stderr part, and nothing else is added or removed. For
a timeout and a failed start R-GATE-04 alone fixes the report (G-2). Both caps count raw bytes, not
report bytes: U+FFFD takes three bytes in UTF-8, so the stdout part can reach 196 608 UTF-8 bytes
before the note, and `report_bytes` (R-GATE-05) counts the report's UTF-8 bytes. This rule, with
R-GATE-04's two cases, is what E-GATE-02's "verbatim" means (design amended). A checker that exits 0
and writes nothing on either stream records `pass` and an empty report (I-9, H-2; E-GATE-04 amended to match). No command-line
flag, environment variable, config key or report field changes the status; `--force` only bypasses
resume.
Pass/fail: every run takes `--force` (H-5: after the third run's pass the next would skip). Run with checker `python3 -c "import sys; print('{}'); sys.exit(2)"`; the new row has status `fail`, the driver's JSON shows `checker.exit: 2`, the driver exits 1. Run with `python3 -c "print('{\"ok\": true, \"status\": \"pass\"}'); raise SystemExit(1)"`; status `fail`, exit 1. Run with `python3 -c "pass"`; status `pass`, report empty, exit 0. Run with `python3 -c "import sys; sys.stdout.buffer.write(b'\xff'*70000)"`; the row's report ends with `…[truncated 4464 bytes]` and the JSON shows `report_bytes: 196633`. Run with `python3 -c "import sys; sys.stdout.buffer.write(b'\xe2\x82A')"`; the row's report is U+FFFD followed by `A`, and the JSON shows `report_bytes: 4`.

#### R-GATE-04 · The checker runs as a sandboxed subprocess
Elements: E-GATE-04
The checker runs as a child process with the argv as given, no shell, working directory = `--repo`,
stdout and stderr captured apart, and the `--timeout` applied (I-8). The driver never imports, execs in
place or evaluates the checker. Two outcomes have a report of their own, and R-GATE-03's rule reaches
only the partial output named here (G-2). When the timeout passes the driver kills the child and the
row's report is `TIMEOUT after <n>s`, where `<n>` is the `--timeout` value as typed (`1`, `1.5`, `1e0`)
or `600` for the default, followed, when the child left any output, by `\n` and the R-GATE-03 report of
that partial output (D7); `checker.exit` is `null`. When the child cannot start for any reason (missing
file, no permission, bad executable format, a directory) the report is `CANNOT START: ` followed by
the fault's own message (free text, no fixed wording) and `checker.exit` is `null`. Both record status
`fail` and exit 1. For a child that exited, `checker.exit` is its exit code; for a child a signal
killed, it is minus the signal's number, `-9` for a kill signal (G-11). The driver's JSON carries
`checker: {name, argv, exit, stdout_bytes, stderr_bytes, seconds}` with `stdout_bytes` and
`stderr_bytes` = the raw byte counts before any cap, `seconds` = wall time to 3 decimals and `name` per
R-GATE-11.
Pass/fail: run with checker `sleep 5` and `--timeout 1`; the new row's report starts with `TIMEOUT after 1s`, status `fail`, `checker.exit` is `null`, exit 1, and the run finishes in under 3 seconds. Run with checker `./no-such-file`; the report starts with `CANNOT START:`, status `fail`, exit 1. Run with checker `python3 -c "import os, signal; os.kill(os.getpid(), signal.SIGKILL)"`; status `fail`, `checker.exit` is `-9`, exit 1.

#### R-GATE-05 · Driver JSON and exit contract
Elements: E-GATE-01, E-GATE-02
Past argument parsing the driver prints exactly one JSON object on stdout and nothing else. Its keys
are exactly the thirteen base keys below, plus `pin` exactly when `--pin-input` was given (R-GATE-12),
plus `error` exactly when the exit is 2 (I-11, I-12, F-4), plus `input_stamp` exactly in resume-only
and inspection mode (R-GATE-02, J-1):
- `ok: bool`: true if and only if `skipped` is true or `status` is `"pass"` (F-2, claims Q16); a fail
  row, a resume-only miss and every refusal carry `ok: false`;
- `exit: int`: always equal to the process exit code;
- `slug`, `stage`: as given; `mode`: `"checker"`, `"inspection"` or `"resume-only"`;
- `skipped: bool`: true only on a checker-mode skip and a resume-only hit (R-GATE-02);
- `status: "pass"|"fail"|null` and `row_id: int|null`: the status and id of the row this run appended,
  both `null` exactly when it appended none; a run appended a row exactly when the record
  (`ledger.jsonl`) gained that row's line (H-9); token 8 names the one exception, a row whose whole
  line the record holds and the answer does not report (L-3);
- `inputs: [{"path","sha256"}]` and `input_hash: hex|null`: the hashed input set (R-GATE-10);
  `input_hash` is `null` exactly when `inputs` is `[]`, which happens only when a refusal stopped the
  run before the inputs were hashed (D10): tokens 1 and 2 always, tokens 3 to 7 never, token 8 only
  when its fault came that early (G-10); a fault while the driver reads an input's change times or
  bytes counts as that early, and `input_stamp`, where printed, is `null` in exactly those runs
  (R-GATE-02, K-6);
- `checker: {…}|null`: the R-GATE-04 object exactly when this run started, or tried to start, a checker
  child, a refusal that came after that child included (token 8; G-3); `null` on a skip, a resume-only
  answer, an inspection and every refusal that came before any child (F-4);
- `resume: {…}|null`: the resume answer whenever resume was asked, on an inspection stage as
  R-GATE-02's one test leaves it (L-2), else `null` (inspection mode, and a refusal that stopped
  before resume);
- `report_bytes: int|null`: the UTF-8 byte length of the appended row's report text (the text itself,
  not its escaped form in the jsonl; G-8), `null` when no row was appended, and in the one exception
  token 8 names (L-3).

A skip and a resume-only answer print all thirteen base keys, nulls included, never a shorter object
(claims Q1). Exit 0 on a pass row, a skip or a resume-only answer; exit 1 exactly when this run
appended a `fail` row; exit 2 on a refusal, which appended none. Token 8 alone bends these two
clauses: after it the index may hold a row the record lacks, or both stores may hold a whole row,
`pass` or `fail`, that the answer does not report (I-17, H-9, L-3). No run past argument parsing leaves
stdout empty, and none exits 1 without a `fail` row (F-6).

A refusal past argument parsing prints the object (`ok: false`, `exit: 2`, `skipped: false`,
`status: null`, `row_id: null`, `report_bytes: null`, `checker` by its rule above) with
`error: "<token>: <detail>"`. Tokens 1 to 7 are probes, made in this order, before resume and before
any checker, and the token is that of the first probe that fails. The inputs are hashed after the
probes of tokens 1 and 2 and after the pin readings (R-GATE-12), before the probe of token 3 (G-10);
in resume-only and inspection mode that same pass reads the change times (R-GATE-02, K-6):
1. `input_missing`: an input that does not exist, or is not a regular file after following links
   (R-GATE-10; a `--pin-input` spec counts as an input);
2. `input_unreadable`: an input that is a regular file whose bytes cannot be read, such as one with no
   read permission (D12);
3. `same_model` (R-GATE-07);
4. `report_unreadable`: the report file cannot be read, or its first line does not state the
   `--status` given (R-GATE-07, K-7); this probe makes the driver's one reading of that file (L-4);
5. `ledger_unwritable`: a file-system fault on the ledger's own paths, and nothing else (G-10):
   `.truth` is absent and cannot be created, or exists and is not a folder; `.truth/ledger.jsonl` or
   `.truth/ledger.db` exists and is not a regular file after following links; or the driver lacks the
   permission to read or write one of the three. What a ledger file holds is never this token's
   business: an index file that holds no database is token 6;
6. `ledger_stale` (R-GATE-13, F-1, G-1);
7. `inputs_changed`, inspection mode only: the inputs hash to something other than
   `--expect-input-hash`, or their stamp differs from `--expect-input-stamp` (R-GATE-02, B-1, J-1);
   the object's `input_hash` and `input_stamp` hold the values found;
8. `internal_error`, the catch-all, tied to no probe and never chosen while a token above applies:
   any other fault from the end of argument parsing through the row's append, or after the append
   and before the driver prints its answer (L-3), prints the object with
   `error: "internal_error: <exception type>"` and exits 2, instead of a traceback with an empty
   stdout (F-6, D12). When the fault comes after a checker child started (an append that fails on a
   locked index or a full disk), the answer is still this refusal: `status: null`, `row_id: null`,
   `report_bytes: null`, and `checker`, `inputs`, `input_hash` and `resume` filled as for a run that
   reached its row (G-3). Such a fault inside `ledger.py`'s write can leave the index a row ahead of
   the record, or a half-written last line in the record; the next run refuses either as
   `ledger_stale` (H-1; open questions). A fault that comes after the record gained the row's whole
   line (a close that fails, a fault once the write has returned) gets this same answer, the three
   `null`s included, although the record holds the row: `ledger.py` stores the index row first (as
   built), so the two stores hold that row in step, no `ledger_stale` follows, and the next run reads
   the row as written, a `pass` resuming and a `fail` running again (L-3). Token 8 is the one refusal
   after which a store may have changed.

Tokens 1 to 7 stop the run before any checker starts. On a run given `--pin-input`, an error object
carries `pin` too: the reading or readings when the stop came after the pins were read (tokens 5 and 6
always; tokens 3, 4 and 7 belong to inspection mode, which takes no `--pin-input`), `null` when it came
before (tokens 1 and 2 always) (claims Q14).
Pass/fail: run the driver against a `--repo` whose `.truth/ledger.jsonl` is a directory, with checker `python3 -c "open('<an existing temp folder>/sentinel','w')"`; stdout is one JSON object with `"exit": 2`, `"checker": null`, an `"error"` starting `ledger_unwritable`, non-empty `"inputs"`, the key set equals the thirteen base keys plus `error`, and no `sentinel` file exists afterwards. As a non-root user, take read permission off one input (`chmod 000`) and run the same checker; `"error"` starts `input_unreadable`, `"inputs"` is `[]`, exit 2, no new row, no `sentinel`. In a scratch copy of the scripts folder, change the copy's `ledger.py` so its gate write, the path R-GATE-06 requires (G-9), raises `RuntimeError` before it stores anything, and run the copy's driver on a second fresh repo (H-5: the first still refuses) with checker `python3 -c "pass"`; stdout is one JSON object whose `"error"` starts `internal_error`, `checker.exit` is `0`, `"row_id"` is `null`, exit 2, and the ledger holds no new row. Run a passing checker there with the unchanged driver; the key set equals the thirteen base keys, without `error` or `pin`. In a second scratch copy, change the copy's `ledger.py` so that same gate write raises `RuntimeError` after it stored the row in both files, and run that copy's driver on a third fresh repo with checker `python3 -c "pass"`; `"error"` starts `internal_error`, `"status"`, `"row_id"` and `"report_bytes"` are `null`, `checker.exit` is `0`, exit 2, and `ledger.jsonl` holds one `gate` line with status `pass`; rerun that stage on that repo with the unchanged driver and a checker that exits 1; stdout shows `"skipped": true`, no new line (L-3). On another fresh repo run `--resume-only --stage spec-inspection --input docs/missing.md` (no such file); `"error"` starts `input_missing`, `"inputs"` is `[]`, `"input_hash"` and `"input_stamp"` are both `null`, the key set equals the thirteen base keys plus `error` and `input_stamp`, exit 2. As a non-root user, take read permission off a spec there (`chmod 000`) and run `--resume-only` with that spec as the input; `"error"` starts `input_unreadable`, `"inputs"` is `[]`, `"input_hash"` and `"input_stamp"` are both `null`, exit 2 (K-6).

#### R-GATE-06 · Row equivalence with ledger.py
Elements: E-GATE-02, E-GATE-03
A row the driver writes equals, in every key except `id` and `at`, the row `ledger.py --repo R --slug S
gate --stage ST --checker <name> --status <s> --input … --report <text> [--model M]` writes for the same
inputs, status and report text, where `<text>` is the run's report: R-GATE-03's for a checker that ran
to its end (the stdout part with its truncation note, then the stderr head; F-7), R-GATE-04's for a
timeout or a failed start, R-GATE-07's for an inspection (I-14, G-2). The driver reaches the ledger
only through `ledger.py`'s own write path, so `resume`, `orphans`, `log` and `rebuild` read its rows
without a special case. It writes a row only when the two stores are in step (R-GATE-13), so it never appends a
row whose id the record already holds; after `ledger.py rebuild`, `ledger.py log` shows the same gate
rows it showed before (I-8, F-1).
Pass/fail: write one row with the driver, then (H-5: the other order would skip) one with `ledger.py gate` for the same inputs, status and report text; `python3 -c` loading both jsonl lines shows equal values for every key except `id` and `at`. Run `ledger.py rebuild`; `ledger.py log` lists both rows unchanged.

#### R-GATE-07 · Inspection rows name two models
Elements: E-GATE-05
`gate_phase.py … --inspection --model <inspector> --independent-of <author> --status pass|fail
--report-file <path> --expect-input-hash <hex> --expect-input-stamp <hex>` records an I2 inspection
gate without running a checker, on the inputs the two `<hex>` values name (R-GATE-02, B-1, J-1). Both
names are trimmed
(leading and trailing blanks removed, a blank being what R-GATE-12 defines) before any use. A name
that is empty after trimming, or that holds a line break (`\n` or `\r`; N-7's default widens
this, open questions), is a usage refusal
(R-GATE-01): exit 2, nothing on stdout, no row, so an unset shell variable never yields a row that
names no model (F-3, G-14). The row's `checker` is `inspection`, `model` is the trimmed
`<inspector>`, and the report is one line `independent_of: <author>` holding the
trimmed author name, a newline, then the file's text (read as UTF-8 with replacement, with no size cap,
D5). The two trimmed names compare after case-folding (Unicode full case folding, Python's
`str.casefold()`, under which `ß` equals `ss`; G-14); when equal the driver refuses with exit 2,
`"error": "same_model: …"`, no row (I-5; for aliases of one model see N-2 and J-6, open
questions). The driver refuses with `report_unreadable`, exit 2, no row, in two cases. One: the report
file is missing, not a regular file or unreadable. Two: its first line does not state the verdict
given (K-7). The first line is the file's text, decoded as above, up to its first `\n`, or all of it
when it holds none. With the blanks at both ends removed (a blank being what R-GATE-12 defines) it
must read exactly `verdict: pass` under `--status pass` and `verdict: fail` under `--status fail`:
lower case, one space after the colon, nothing else. So a report with no such line, with the other
verdict, with the verdict on a later line or with text after it gets no row; the detail of this
second case holds the word `verdict`. The row's report keeps the file's text whole, that line
included. The driver reads and decodes the report file once, at the token-4 probe (R-GATE-05); that
one text feeds both the verdict test and the row's report, so no row stores a first line other than
the one tested (L-4; open questions). Whoever writes the report file writes the line: in the workflow
the inspector itself (R-GATE-09, L-1), in a direct call or a test the caller. A
relative `--report-file` resolves against the driver's working folder,
not against `--repo` (as built; H-8). In the workflow `--status` is the verdict word of the inspector's
own answer (R-GATE-09, L-1); the
driver exits 1 on `fail` and 0 on `pass`, and never consults resume (R-GATE-02). The inspection stage
name, inputs and report path the workflow uses are fixed in R-GATE-09.
Pass/fail: run with `--model opus --independent-of " OPUS "` `--status pass`; stdout `"error"` starts `same_model`, exit 2, ledger line count unchanged. Run with `--model opus --independent-of ""`; stdout is empty, exit 2, ledger line count unchanged. Write a report file whose first line is `verdict: fail` and run with `--model opus --independent-of fable --status pass`; `"error"` starts `report_unreadable` and holds `verdict`, exit 2, ledger line count unchanged (K-7). Delete that first line, so the file holds no `verdict:` line, and run the same call; `"error"` starts `report_unreadable` and holds `verdict`, exit 2, ledger line count unchanged. Make the first line `verdict: pass, with notes` and run it again, then make the first two lines `# Report` and `verdict: pass` and run it again; each time `"error"` starts `report_unreadable`, exit 2, ledger line count unchanged. Write a report file whose first line is `verdict: fail` followed by two spaces, and run from the folder above the repo, with `--repo` and `--report-file` typed relative to that folder (H-8), and `--model opus --independent-of "  fable  " --status fail`; a row appears with `model: "opus"`, `checker: "inspection"`, status `fail`, the report's first line exactly `independent_of: fable` and its second line that verdict line as written, the two spaces included, exit 1.

#### R-GATE-08 · Read-only except the ledger
Elements: E-GATE-04
The driver creates or modifies nothing outside `<repo>/.truth/`, and inside it only what `ledger.py`
itself writes: `ledger.jsonl`, `ledger.db` (plus its SQLite journal while open) and `.gitignore` (I-10).
It writes nothing into the folder that holds the driver and `ledger.py`, at any depth: no bytecode file
and no `__pycache__` folder appears there, whether or not one existed before the run (F-10). It never
touches the input files, the checker, or the report file; a checker that writes files is the checker's
own business and outside this requirement. Two runs with the same inputs and the same checker output
produce rows that differ only in `id` and `at`.
Pass/fail: copy the scripts folder to a fresh folder that holds no `__pycache__`; hash every file under `--repo` except `.truth/` and list the copy recursively; run the copy's driver twice with `--force` and checker `python3 -c "print('{}')"`; the hashes and the recursive listing are unchanged, the copy holds no `__pycache__` at any depth, `.truth/` holds only `ledger.jsonl`, `ledger.db` and `.gitignore`, and the two new rows differ only in `id` and `at`.

#### R-GATE-09 · The Spec-box phases in `pipeline.workflow.js`
Elements: E-GATE-06
`skills/pipeline/scripts/pipeline.workflow.js` takes the required args `repo`, `slug`, `spec`,
`design[]` (a non-empty list), `author_model` and `scripts_dir` (the folder that holds `gate_phase.py`
and the checkers; a relative value resolves against `repo`; required because no default fits a repo
other than the plugin's own, F-14), and the optional args `inspector_model` (default `opus`),
`max_age_hours` (default `24`; `0` is a value and reaches the checker as `--max-age 0`, D15),
`dashboard` (default `true`) and `force_inspection` (default `false`). It throws before any agent runs
when a required arg is missing, when `repo` does not start with `/` (H-4), when `design` is not a list
or holds no entry (G-13), when `slug` fails
R-GATE-01's slug pattern, when `author_model` or `inspector_model` is empty after trimming, when the
two names are equal after trimming and case-folding (I-5, F-3, F-9), or when `spec` or a `design`
entry names the report file the inspector writes in phase 2 (K-5): joined to `repo` unless it starts with `/`, then
with `.`, `..` and doubled separators collapsed by name alone as R-GATE-10 does it, the entry equals
`<repo>/docs/inspections/<slug>-spec-inspection.md` collapsed the same way. That test reads names
only; an input that reaches the report file some other way, through a link or a spelling the file
system folds, is rewritten between the probe and the row call, so that call still ends in
`inputs_changed`, with no row. The
defaults of N-2 and N-5 add throws (open questions). For the early model-name check the workflow
trims and folds with its own runtime's rules, JavaScript's `trim()` and `toLowerCase()`, which differ
from the driver's on a few characters. The driver's rule (R-GATE-07) stays the authority: it runs on
every name the workflow lets through, so the early check can only stop a run sooner and no name
the driver refuses reaches a row (G-14, H-6).

Every ledger row comes from a driver call: one mechanical agent runs one driver command and relays the
driver's stdout JSON together with the process exit code it saw (`process_exit`). A mechanical agent
(one that runs a driver command or the formula probe) does that and nothing more: its prompt tells it
to run that one command and, beyond what the command itself does, to create, change and remove no
file, and it gives the agent no file text to write, so no mechanical agent writes the report file
(L-1). Every driver command
starts `python3 -I <scripts>/gate_phase.py --repo <repo> --slug <slug>`, written `<driver>` below;
`<scripts>` is `scripts_dir`, `<inspector>` is `inspector_model` and `<author>` is `author_model`
(G-13). Every command, the formula probe included, runs with working folder `repo`, as a checker does under
the driver (R-GATE-04; H-4).
The workflow never calls `ledger.py` and never writes under `.truth/` (I-4). A driver call is
void when the relay answers nothing, carries no driver JSON (stdout was empty or did not parse), or
carries a JSON `exit` that differs from `process_exit` (F-6, D14; the defaults of N-1 and J-4 add void
cases, open questions). The phases run in this order:
1. `spec`. Row call: `<driver> --stage spec --input <spec> --input <each design> -- python3 -I
   <scripts>/spec_check.py --spec <spec> --design <each design>`.
2. `spec-inspection`. First the resume probe: `<driver> --resume-only --stage spec-inspection
   --input <spec> --input <each design>`. On `skipped: true` without `force_inspection` the phase
   entry reads `skipped: true`, no inspector spawns and nothing is written (G-13, H-3). Otherwise the model
   that `inspector_model` names reads the spec against the design docs and answers pass or fail with
   reasons. The workflow's prompt tells it to follow PIPELINE.md I2's severity rule: pass when no
   finding falls in one of five blocking classes (J-9): a contradiction; a fail-open gap; an
   untestable requirement; a missing id, Pass/fail line or default; a project name. The inspector
   writes its report itself (L-1): its prompt names `<repo>/docs/inspections/<slug>-spec-inspection.md`
   and tells it to write the report there, any earlier content replaced and the folder made when
   missing, with the first line `verdict: pass` or `verdict: fail`, the line R-GATE-07 requires (K-7),
   to change no other file, and to answer with that same verdict. The workflow takes `<verdict>` from
   that answer alone and reads no file. The prompt of the mechanical agent that makes the row call
   holds, of the inspector's answer, that one word, as the `--status` value of its command. So the
   verdict line and the flag come from two hands: a relay that types the other status, or an
   inspector whose answer and file disagree, meets R-GATE-07's refusal (`report_unreadable`) before
   any row lands, and the run ends there. The row call is `<driver> --stage
   spec-inspection --input <spec> --input <each design> --inspection --model <inspector>
   --independent-of <author> --status <verdict> --report-file <that path> --expect-input-hash <the
   probe's input_hash> --expect-input-stamp <the probe's input_stamp>` (I-16), so an input whose
   bytes or change times differ from the probe's when the row call reads them, for its token-7 check,
   ends the run on the refusal `inputs_changed`, with no row (R-GATE-02, B-1, J-1); the instant after
   that reading stays an open question (K-3).
3. `dashboard-match`. Row call: `<driver> --stage dashboard-match --force --input <spec>
   --pin-input <spec> -- python3 -I <scripts>/dashboard_match.py --spec <spec> --max-age <N>`, where
   `--pin-input` (R-GATE-12) adds the pinned pull record to the inputs and `--force` keeps a stale
   record from hiding behind an old pass (I-2). When `dashboard` is `false` the phase is `not_run` and
   writes no row (I-3).

`dashboard: false` is allowed only for a spec that holds no formula (F-8). When it is given, before
the `spec` phase, one mechanical agent runs the formula probe `python3 -I
<scripts>/dashboard_match.py --spec <spec>` (read-only, no row) and relays its stdout JSON together
with the `process_exit` it saw. The workflow goes on only when `process_exit` is 2, the JSON's `exit`
is 2 and its `error` starts with `no_formulas` (R-DASH-06); on any other answer, or none, it throws
before any ledger row appears (G-6). A caller therefore cannot switch the formula gate off for a spec
with a `Formula:` line; refusing fails closed and is one run to check. The probe is the one check the
workflow makes outside the driver: it can only throw or leave the phase `not_run` in the run's
return, it never yields a pass, and it leaves no ledger row (E-GATE-01 and E-GATE-06 as amended, H-10; open questions).

Stop rules (F-2, F-6, D11, D14). A void call ends the run at its phase. A row call that is not void
ends the run unless its `ok` is true. The resume probe ends the run only when it is void or its exit is
2; its `ok` is never read (J-4's default reads it for the void test alone), so a miss (`ok: false`,
exit 0) goes on to the inspector. An inspector that
answers nothing, or a verdict other than pass or fail, ends the run at `spec-inspection` with no row.
A run that ends starts no later phase and returns, instead of throwing (I-16), the same shape as a full
run: `{slug, spec, stopped_at: <phase name>|null, phases: [{phase, row_id, status, skipped, error}…],
models: {inspector, author}}`, the two names as given, untrimmed (H-4). `phases` lists, in order, the phases the run reached, the stopping
phase last; a phase after `stopped_at` has no entry (G-13). A phase entry copies `row_id`, `status` and
`skipped` from the last driver answer of its phase (the row call, or the resume probe when the phase
ends there), so a skipped inspection reads `skipped: true`, `status: null`, `row_id: null`. An entry
whose phase ended on a void call or a missing verdict reads `row_id: null`, `status: null`,
`skipped: false` (G-5). A `not_run` phase reads `status: "not_run"`, `row_id: null`, `skipped: false`,
never `pass`. `error` is `null`, or the driver's `error` string on a refusal, or `no_driver_answer` on
a void call, or `no_verdict` on a missing inspector verdict. For every phase entry with a `row_id`, its
`status` equals the status of the ledger row with that id. A run with no void call and no
`internal_error` refusal adds exactly as many ledger rows as it returns phase entries with a `row_id`;
a void call can hide a row the driver did append, and that case is an open question (G-5).
Pass/fail: read the inspector's prompt in `pipeline.workflow.js`; it names the five blocking classes above and says to answer pass when no finding is blocking, and it names the report path `<repo>/docs/inspections/<slug>-spec-inspection.md` and the first line `verdict: pass` or `verdict: fail` (L-1). Read the prompt each mechanical agent gets; it tells the agent to create, change and remove no file beyond what its command does, it holds no report text, and the report path stands in it only as the `--report-file` value of the `spec-inspection` row call (L-1). Run the workflow with `author_model` omitted, then with `scripts_dir` omitted, then with `inspector_model: " "`, then with `design: []`, then with a relative `repo`, then with `./docs//inspections/<slug>-spec-inspection.md` added to `design`, then with `spec` set to the absolute `<repo>/docs/inspections/<slug>-spec-inspection.md` (K-5); each throws and no ledger row appears. Take a fixture spec that passes `spec_check.py`, holds one `Formula:` line and no pull pin, start from an empty ledger and run; `ledger.py log` shows a `spec` row `pass` and a `spec-inspection` row naming `model` and `independent_of` (the probe's miss did not stop the run), and the first line of `docs/inspections/<slug>-spec-inspection.md` reads `verdict: ` followed by that row's status (K-7). Record a passing `spec-inspection` row on the same bytes with the driver's `--inspection … --status pass` (F-13: no live verdict needed) and run again; the second phase reads `skipped: true`, a `dashboard-match` row `fail` whose report holds `PULL_UNPINNED` appears, `stopped_at` is `dashboard-match`, and each phase entry with a `row_id` shows the status of the row it names. Run with `force_inspection: true`; a new `spec-inspection` row appears. Run with `dashboard: false`; it throws and no new row appears. On a second fixture spec that passes `spec_check.py`, holds no `Formula:` line and has a passing `spec-inspection` row recorded the same way, run with `dashboard: false`; the third phase reads `not_run`, `row_id: null`, and no new `dashboard-match` row appears (H-4). Run with `scripts_dir` set to an empty folder; `stopped_at` is `spec`, `phases` holds that one entry with `error: "no_driver_answer"`, `row_id: null`, `status: null` and `skipped: false`, and no row appears. On another fresh repo with the first fixture spec, run the workflow with two stand-ins for its agents: an inspector that writes the two lines `verdict: fail` and `one blocking finding` to that repo's report path and answers `fail`; and a relay that does all its prompt says, except that it puts `pass` wherever the prompt hands it the verdict (the `--status` value, and the verdict line of any file text the prompt has it write). `stopped_at` is `spec-inspection`, that entry's `error` starts `report_unreadable` and its `row_id` is `null`, `ledger.py log` shows a `spec` row and no `spec-inspection` row, and the report file still holds the inspector's two lines (L-1).

#### R-GATE-10 · Input paths
Elements: E-GATE-01, E-GATE-03
Each `--input` is a path relative to `--repo`, or absolute and inside it. The repo root, `<repo>`
below, is `--repo` as typed, made absolute, with no link resolved (H-5). The driver joins each input to the repo root and collapses
`.`, `..` and doubled separators by name alone; what is left below the repo root, with `/` separators,
is the input's normalized name (`./docs/x.md`, `docs//x.md`, `<repo>/docs/x.md` and
`../<repo basename>/docs/x.md` all become `docs/x.md`). The driver stores and hashes each input under
that name, so no home path reaches the committed jsonl and a clone on another machine, once
`ledger.py rebuild` has rebuilt its index (R-GATE-13), resumes the same rows (I-13, F-1). Two tests
refuse a name as a usage refusal (R-GATE-01): by name, a name that normalizes outside the repo root or
to the root itself; and by target, a name whose target, every link resolved, is not below the repo root
with its own links resolved (G-14). So an absolute input passes the first test only when it is spelled
under `--repo` as typed, and a link inside the repo that points out of it fails the second. A symlink
inside the repo is stored under the link's own normalized name and hashed through the link. The same
normalized name given twice counts once; a link and its target are two names and count as two inputs
(G-14). An input that does not exist, or is not a regular file after following links, refuses with
`input_missing`; a regular file whose bytes cannot be read refuses with `input_unreadable` (F-6, D12);
both come before resume and before any checker (R-GATE-05). The stored `inputs` list is sorted by path,
and `input_hash` is what `ledger.py gate --input` computes for the same normalized paths.
Pass/fail: run twice on one file with `--force` (F-12: without it the second run would skip) and checker `python3 -c "pass"`, once as `./docs/x.md` and once as `<repo>/docs/x.md`; two rows exist, both show `inputs[0].path` = `docs/x.md` and the same `input_hash`. Run with `--input docs/x.md --input ./docs/x.md --force`; the new row's `inputs` holds one entry. Run with `--input docs/missing.md`; stdout JSON has `"error"` starting `input_missing`, exit 2, no new row.

#### R-GATE-11 · The checker's name
Elements: E-GATE-02
The row's `checker` and the JSON's `checker.name` hold the checker's name, taken from the checker argv
alone, never from the checker's output. When the basename of the first argv element is not a Python
interpreter, the name is that basename (`./check.sh` names `check.sh`). The interpreter test is exact
and case-sensitive: `python`, `python3` or `python3.<digits>`, each with or without `.exe`, so `Python3`
and `python3.14t` name themselves. After an interpreter the driver reads the later elements left to
right, and the first rule that names ends the reading (I-6, F-5, claims Q17):
- the element `-c`: the name is the interpreter's basename (what follows is code, not a file);
- the element `-m`: the name is the next element as typed (the module), or the interpreter's basename
  when none follows;
- the element `-W`, `-X` or `--check-hash-based-pycs`: skipped together with the next element, which
  is its value;
- any other element that starts with `-`: skipped;
- any other element: the name is its basename.

When the elements run out, the name is the interpreter's basename. So `python3 -I
<scripts>/spec_check.py --spec x.md` names `spec_check.py`, `python3 -c "…"` and `python3 -W ignore -c
pass` name `python3`, `python3 -m pkg.tool` names `pkg.tool`, and `python3 -W ignore
<scripts>/spec_check.py` names `spec_check.py`.
Pass/fail: every run takes `--force` (H-5). Run with checker `python3 -I <scripts>/spec_check.py --spec <spec>`; the new row's `checker` reads `spec_check.py`. Run with `python3 -W ignore <scripts>/spec_check.py --spec <spec>`; `checker` reads `spec_check.py`. Run with `python3 -c "print('{}')"`; `checker` reads `python3`.

#### R-GATE-12 · Pull-pin input
Elements: E-GATE-01, E-GATE-06
`--pin-input <spec path>` (checker mode only, repeatable) makes the driver read the named spec (an
input under R-GATE-10's rules, added to the input set itself) and look for its pull pin by the line
rule written here. R-DASH-03 of the dashboard-match spec carries the same rule in the same words, so
the driver and the checker read every spec alike (I-4, F-11, G-4, G-7, G-14):

The spec is decoded as UTF-8 with replacement and split at `\n`, dropping one trailing `\r` per line.
A blank is any character Python's `str.isspace()` accepts (space and tab among them; the set
`str.strip()` removes). Two states, fenced and in-comment, start off. Each line, top to bottom, takes
the first of these five rules that fits:
1. in-comment is on: the line is inert; in-comment turns off when the line holds `-->` anywhere, and
   the line opens nothing new;
2. the line's first non-blank characters are three backticks or three tildes (a fence marker): the
   line is inert and fenced flips;
3. fenced is on: the line is inert (a fence that never closes runs to the end of the file);
4. the line holds `<!--`, and the text that follows the four characters of its last `<!--` holds no
   `-->`: the line is inert and in-comment turns on;
5. otherwise the line is live.

A pin line is a live line that starts, after optional blanks, with `>`, optional blanks, `pull`,
optional blanks and `:`. It is well-formed when the whole line reads, in this order and with nothing
else: optional blanks, `>`, optional blanks, `pull:`, optional blanks, `<path>`, one or more blanks,
`sha256:`, `<hex>`, optional blanks; where `<path>` is one or more non-blank characters and does not
start with `/`, and `<hex>` is 64 lower-case hex digits. `<path>` resolves against the spec's folder by
name (`.` and `..` collapsed).

That ends the shared words (H-11). For the driver the resolved name is repo-relative.

The driver puts one reading per flag into its JSON as `pin`: `{"spec", "path", "added", "reason"}`,
with `spec` = the spec's normalized name; one object for one flag, a list in argv order for several,
and no `pin` key without the flag (F-4, claims Q14). The first matching row decides (claims Q15):

| The spec holds | `added` | `reason` | `path` |
|---|---|---|---|
| no pin line | `false` | `unpinned` | `null` |
| two or more pin lines | `false` | `multiple` | `null` |
| one pin line, not well-formed | `false` | `malformed` | `null` |
| a pin whose repo-relative name fails either test of R-GATE-10 (by name, or by target) | `false` | `outside` | the `<path>` text as written |
| a pin naming no regular file | `false` | `missing` | the repo-relative name |
| a pin naming a regular file whose bytes cannot be read | `false` | `unreadable` | the repo-relative name |
| a pin naming a readable regular file | `true` | `null` | the repo-relative name |

Only the last row adds a file to the input set. In every other row nothing joins and the checker still
runs. For a spec that holds a formula, the checker then reports the case itself, under R-DASH-03
(G-4): `unpinned` as `PULL_UNPINNED`, `multiple` as `PULL_PIN_DUPLICATE`, `malformed` as
`PULL_PIN_MALFORMED`, `missing` and `unreadable` as `PULL_MISSING`. `outside` has no checker code:
R-DASH-03 tests no repo boundary, so the checker reads such a record like any other and can pass, and
the row then holds the spec alone, as R-DASH-09 and the dashboard-match design (both amended) allow:
the spec's pin fixes the record's bytes (B-2; open questions). The driver never fails or refuses a gate on its
own reading of the pin (F-6, D12): an unreadable `--pin-input` spec is an unreadable input (R-GATE-05),
an unreadable pinned record is only a reading.
Pass/fail: run with `--pin-input docs/specs/a.md` where `a.md` pins an existing `pulls/a.json`; the row's `inputs` holds `docs/specs/a.md` and `docs/specs/pulls/a.json`, JSON `pin.added` is `true` and `pin.path` is `docs/specs/pulls/a.json`. Run on a spec with no pin and checker `python3 -c "print('{}')"`; `pin.added` is `false`, `pin.reason` is `unpinned`, `pin.path` is `null`, the row holds the spec alone, status `pass`. Move the pin line of `a.md` inside an HTML comment and run again; `pin.reason` is `unpinned`. Put the pin line back and append ` <!-- todo` to it; `pin.reason` is `unpinned`. Replace that line with five lines (`<!--`, a line of three backticks, `-->`, the pin line, a line of three backticks); `pin.added` is `true`. Run with two `--pin-input` flags; `pin` is a list of two objects in the order typed.

#### R-GATE-13 · The record and the index must be in step
Elements: E-GATE-03
`.truth/ledger.jsonl` is the committed record; `.truth/ledger.db` is the gitignored index that resume
reads. The two are in step when replaying the record the way `ledger.py rebuild` does gives exactly
the index's rows, kind by kind (`artifact`, `gate`, `link`, `item`, `signoff`), every column equal
(G-1). The replay reads the record's lines in file order and skips blank ones. A line whose `op` is a
row kind becomes one row of that kind, with the line's other keys as its columns. A line whose `op` is
`item_close` sets `status` to `closed` and `closed_by` to the line's `closed_by` on the `item` row of
its `id`, when the replay holds that row by then, and adds no row. In step then means: each kind holds
the same ids on both sides, and under each id every column of the index's row equals what a
rebuild stores for that column of the replayed row (a number under a text column as its text), where a column the
line did not hold counts as null (`at` excepted: a rebuild stamps its own clock on an `at` that is
missing or false under Python's truth test, such as `null`, `""` or `0`, so that one column is not
compared for that line; H-1). A missing record counts as
no lines, a missing index or table as no rows.

In every mode, after the `ledger_unwritable` probe and before resume, before any checker and before
any row, the driver makes this comparison without changing either store. It refuses with
`ledger_stale` (R-GATE-05) in three cases, and the first that holds, in this order, gives the detail:
the record cannot be replayed (a line that is not a JSON object, holds no integer `id`, or names an
`op` that is neither a row kind nor `item_close`; a row-kind line with a key that is no column of its
kind, or with a list or an object as a value; an `item_close` line without `closed_by`; or one id
twice within a row kind); the index file holds no readable database (G-10); the two are not in step.
An `id` that is no JSON number is no integer: a JSON `true` or `false`, a string, `null`, a list or an
object. So a line with `"id": true` cannot be replayed here, although `ledger.py rebuild` would store
it under id 1 (as built), and a record line never matches an index row through a value that is no
number (D17; a default widens this to two shapes of number, open questions).
Each of the three cases ends in exit 2, no checker, no row, and `.truth/` left exactly as it was (no index is created).
The detail names a repair only where one works (H-1). For a record that cannot be replayed it names
none, because a rebuild leaves the record as it is; the first fault in file order gives it:
`unreplayable line <n>: <why>` (`<n>` counts the record's lines from 1, blank ones included; `<why>`
is free text that names no command), or `duplicate <kind> id <n>` at an id's second line. For an unreadable database it names removing
`.truth/ledger.db` and then `ledger.py rebuild`, which cannot open such a file by itself (as built).
For two stores not in step it names `ledger.py rebuild`. The defaults of N-3, N-4 and J-8 widen the
unreplayable list, change one hint and one detail and add the line to the duplicate detail (open
questions). So a fresh clone
(record present, index absent) never gets `skip: false` from an empty index, the driver never appends
a row whose id the record already holds (F-1), and an index left behind by another branch never
answers resume: rows that share the record's ids but differ in any column refuse, and so does an
`item_close` that only one side holds (G-1). The driver refuses and does not rebuild on its own: a
refusal fails closed, leaves R-GATE-08's write set alone, and is one command to check.
Pass/fail: record a pass with the driver, delete `.truth/ledger.db`, and rerun the same stage on the same bytes with checker `python3 -c "open('<an existing temp folder>/sentinel','w')"`; stdout `"error"` starts `ledger_stale` and names `rebuild`, exit 2, no `sentinel`, `ledger.jsonl` is byte-identical and no `ledger.db` exists. Run `ledger.py --repo <repo> rebuild`, then rerun; stdout shows `"skipped": true`, and no two `gate` lines of `ledger.jsonl` share an `id`. In `ledger.jsonl`, change that gate line's `"status"` from `pass` to `fail` (same id) and rerun; `"error"` starts `ledger_stale`, exit 2, no `sentinel`, no new line. Undo that change, append the half line `{"op":` to `ledger.jsonl` and rerun; `"error"` starts `ledger_stale: unreplayable line 2` and holds no `rebuild`, exit 2, no `sentinel` (H-1). Remove that line, change the gate line's `id` value from `1` to `true` and rerun; `"error"` starts `ledger_stale: unreplayable line 1` and holds no `rebuild`, exit 2, no `sentinel`, no new line (D17). Put the `1` back, write the text `not a database` over `.truth/ledger.db` and rerun; `"error"` starts `ledger_stale` and names `ledger.db`, exit 2, no `sentinel`.

## Non-goals
- Deciding what passes. The driver relays exit codes and verdicts; the checkers and the inspecting
  model decide.
- The later phases (claim → test → review → handoff → build → infra-proof → codebase → staging →
  owner test → demo → trail). They join `pipeline.workflow.js` in later slices and reuse this driver;
  the stage pattern already admits their `infra:<runner>` / `tool:<checker>` names.
- Design sign-off (`ledger.py signoff`) and the trail lint (every element reaches a requirement then a
  claim): separate slices of step 7 and build step 3.
- Running checkers in parallel, retries, or caching beyond `resume`.
- Putting the checker argv or the checker file's sha256 into the resume identity. This slice keeps
  resume = input bytes; a clock-bound stage runs with `--force` (R-GATE-02). The one test resume-only
  mode adds on an inspection stage reads the latest row's `checker` and `model`, never an argv or a
  file's hash (L-2).
- Honoring the pipeline tier knob (tier C skips the spec inspection). This slice starts the `spec` and
  `spec-inspection` phases on every run, and the `dashboard-match` phase on every spec that holds a
  formula (R-GATE-09); the tier knob joins with the later phases (I-18, F-8).
- Turning inspection findings into ledger `item` rows ("every finding closes", I2). The report file
  holds the findings; the item rows join in a later slice (I-18).
- Killing the checker's grandchildren on timeout. The driver kills the child it started.
- Repairing the ledger. The driver refuses a record and an index that are out of step (R-GATE-13);
  `ledger.py rebuild` repairs the index, and a record that cannot be replayed belongs to `ledger.py`'s
  own spec (H-1).
- Answering after a signal that kills the driver itself. The catch-all of R-GATE-05 covers the faults
  the driver can catch.

## Open questions
Each default states what the build does until the owner decides. Where a default tagged `(N-n)` or
`(J-n)` widens a requirement, the requirement points to it. A default that became a rule left this
list, or kept only the part still open, and the revision notes at the top say where it went.

- Should `--force` re-ask the inspecting model on `spec-inspection`? Default: yes, through the workflow
  arg `force_inspection`; the driver itself never resumes an inspection (R-GATE-02).
- Report size cap, and in which unit? Default: 65 536 raw bytes of stdout + 4 096 raw bytes of stderr,
  as R-GATE-03 states, so a report of undecodable bytes can store about three times the cap; the other
  fix F-7 offered (cut the decoded text at a character boundary within 65 536 stored bytes) is not
  taken, because the raw rule is one slice to check and the claims doc already assumes it.
- Should the driver refuse a checker argv whose first element is not an absolute path or `python3`?
  Default: no; the workflow passes `python3 -I <abs path>` and tests pass stub commands.
- Should a `skip` answer also re-verify that the recorded row's report parses as JSON? Default: no;
  `resume` already compares input hashes and status, and the report is for humans.
- Model aliases for `same_model`: a full model id as `author_model` beside `inspector_model: opus`
  passes both checks and records an inspection by the author's own model (N-2).
  Default: the workflow throws when one trimmed, lower-cased name contains the other (`opus` inside
  `x-opus-1`); still no alias table.
- Should an exit-0 checker that prints nothing record `fail` (E-GATE-04's old wording) or `pass`
  (E-GATE-02)? Default: `pass` with an empty report; the exit code stays the only status source and
  E-GATE-04 now says so (I-9).
- Should the workflow re-read each `row_id` from the ledger before the next phase, instead of trusting
  the mechanical agent's relay of the driver JSON? Default: not in this slice; `ledger.py log` is the
  record, the relay only orders the phases (I-16), revision 3 adds the cross-check of the JSON `exit`
  against `process_exit`, and revision 4 puts the formula probe under the same check (R-GATE-09).
- Should the driver pass through the checker's exit code instead of mapping to 0/1/2? Default: no; in
  checker and inspection mode a caller can read the code alone, a resume-only caller must read
  `skipped` as well (R-GATE-02, F-2), and `checker.exit` keeps the original (I-17).
- `ledger.py` commits the db row before it appends the jsonl line; a failed append after a successful
  commit leaves the index ahead, and one cut short leaves a half-written last line that no rebuild
  removes (H-1). Default: the repair stays out of scope here and belongs to
  `ledger.py`'s own spec; the driver probes `ledger_unwritable` before running anything, answers the
  failed write as `internal_error` with `row_id: null` (R-GATE-05), and the next run refuses with
  `ledger_stale` (R-GATE-13) instead of building on the gap. A fault after the whole line landed
  leaves no gap: both stores hold the row, the answer names none, and the next run reads the row as
  written (R-GATE-05, L-3).
- Should the driver run `ledger.py rebuild` by itself when the index lags the record, instead of
  refusing with `ledger_stale` (the other fix F-1 offered)? Default: no; the refusal fails closed, is
  one command to check, keeps the driver's write set, and a record that cannot be replayed could not be
  rebuilt anyway.
- Two branches that each append rows give the merged record two lines with one id, which
  `ledger.py rebuild` cannot replay; and an index kept across a branch switch can hold other rows
  under the record's ids, or an `item_close` the record lacks. Default: ids that survive a merge and a
  repair command stay out of scope here and logged for `ledger.py`'s own spec; the driver refuses each
  of these cases with `ledger_stale` (R-GATE-13, G-1), so none reaches resume, and `ledger.py rebuild`
  repairs every one but the duplicated id, whose detail names no repair (H-1).
- Should `dashboard: false` be allowed on a spec with `Formula:` lines, say with a ledger row that
  records the skip (the other fix F-8 offered)? Default: no; the workflow throws (R-GATE-09), and a
  caller who wants no formula gate removes the formulas from the spec.
- Should `scripts_dir` default to the folder that holds `pipeline.workflow.js` (the other fix F-14
  offered)? Default: no, the arg is required; a missing arg is one throw to check, and whether a
  workflow script can learn its own folder is a property of the runner, not of this plugin.
- Should R-GATE-11 parse clustered interpreter options such as `-Ic` or `-Im`? Default: no; a cluster
  is skipped as one flag and the next element names the checker, and the workflow never writes one.
- Should model names and paths follow a pattern so that each reaches the driver as one shell word?
  Default: not in this slice beyond the slug pattern and the blank-name refusal; callers pass plain
  model names and repo-relative paths without blanks.
- The pin line rule now stands in two specs (R-GATE-12 here, R-DASH-03 in the dashboard-match spec).
  Which governs when they drift? Default: each tool follows its own spec, and a change to the line
  rule must change both specs in one commit. Revision 4 writes the rule in the same words in both and
  drops the control-character clause that R-GATE-12 alone held (G-4, G-7).
- Should a pinned pull record that exists but cannot be read refuse the run (`input_unreadable`)
  instead of giving the reading `unreadable`? Default: no; R-GATE-12 never refuses on a pin, the
  checker runs and reports the unreadable record itself.
- A relay can die after the driver appended its row (a mechanical agent that times out on a long
  checker); the run then returns `no_driver_answer` with `row_id: null` for a row the ledger holds
  (G-5). Default: accepted in this slice; the workflow reads no ledger, `ledger.py log` shows the row,
  and the next run's resume reads it, so a pass skips and a fail runs again.
- Should the no-formula probe go through the driver, as a stage whose checker exits 0 only when the
  spec holds no live `Formula:` line, so a ledger row shows why `dashboard-match` did not run (the
  other fix G-6 offered)? Default: not in this slice; no such checker exists, the probe is read-only
  and under the void rule, it can only throw or leave `not_run` in the run's return, and the stage
  joins with the tier knob (non-goals).
- Should the checker report a pinned record outside the repo (`PULL_OUTSIDE`, the fail-closed choice
  B-2 offered), so no pass row lacks its record (G-4)? Default: not in this slice; R-DASH-09 and
  E-DASH-06 as amended name the spec alone for that row, the spec's pin fixes the record's bytes,
  `pin.reason: outside` in the driver JSON shows the case, the stage runs with `--force` so no later
  run skips on that row, and the finding is logged for the dashboard-match spec.
- Should the workflow's early model-name check and the driver's use one trim and case-fold rule
  (G-14)? Default: no; the driver's rule (R-GATE-07) decides, the workflow's own check can only stop a
  run sooner, and each difference (a name JavaScript trims to empty but Python does not, `ß` against
  `ss`) ends in a throw or a driver refusal, never in a row.
- In checker mode the JSON's `input_hash` comes from before the checker runs and the row's from
  `ledger.py` at the append, so an edit during the run ties the exit code to bytes the checker never
  saw; in inspection mode the same gap is the instant between the row call's pass over the inputs,
  whose values the `inputs_changed` probe compares, and the append (B-1): a write that lands in it
  still gets a row, and that row carries the new bytes' hash (K-3).
  Default: accepted in this slice: both checkers finish in under a second, and that instant lies
  inside one driver call, after the inspector's read ended (J-1).
- Should the relay cross-check cover more than `exit`? A relay that miscopies `ok`, or that runs
  another stage or mode, passes the void test (N-1).
  Default: a row call goes on only when its `exit` reads 0 (the same fact as `ok: true` under
  R-GATE-05); a call counts as void when its `slug`, `stage` or `mode` differs from the command's, or
  when an inspection row's `status` differs from the verdict sent.
- Which other records does `ledger.py rebuild` fail on, and what repairs a missing record (N-3)?
  Default: unreplayable also covers a line with no `op`, an `item_close` with a list or object value,
  bytes that do not decode as strict UTF-8, and a non-empty record whose last byte differs from `\n`
  (a write cut just before the newline leaves a valid last line, and the next append glues a second
  object onto it); a missing record next to a non-empty index names restoring `ledger.jsonl`, not
  `rebuild`.
- Should the duplicate-id detail name its line, as E-GATE-03's "names the bad line" says (N-4)?
  Default: yes, `duplicate <kind> id <n> at line <m>`.
- What happens when `dashboard` or `force_inspection` is no boolean (`0`, `null`, `"false"`), or
  `max_age_hours` no number (N-5)?
  Default: a `dashboard` or `force_inspection` given as anything but a boolean, or a `max_age_hours`
  that fails the checker's own `--max-age` rule, throws before any agent runs.
- The formula probe reads the spec once, before phase 1, and each phase hashes the inputs at its own
  moment, so one run can cover bytes that differ by phase (N-6).
  Default: accepted in this slice; the next run re-checks every phase whose bytes moved.
- Does R-GATE-07's line-break test read the raw name or the trimmed one, and which characters count
  (N-7)?
  Default: the test runs on the trimmed name, and a line break means any character `str.splitlines()`
  splits at.
- Two driver runs on one repo at once: a concurrent append, a `git checkout` of the record mid-run,
  two runs writing one `<slug>-spec-inspection.md` (N-8)?
  Default: a non-goal, one driver run per repo at a time; a clash of ledger writes shows up as
  `ledger_stale` or `internal_error` on the next run, a shared report file gets no flag of its own,
  and each row's status still comes from its own run's verdict (J-9): the row stores the one text
  its driver read, whose first line states that status, or the call ends in `report_unreadable`
  (R-GATE-07, L-4).
- A checker-mode run on a stage that ends in `-inspection` writes a row there that no inspection made
  (N-9). The probe half of N-9 has a rule since revision 9: resume-only mode counts a hit only on a
  row that reads `checker: inspection` and names a model (R-GATE-02, L-2).
  Default: checker mode refuses (usage refusal) a stage that ends in `-inspection`, so the driver
  writes those rows in inspection mode only. A row someone writes by hand with `ledger.py gate
  --checker inspection --model <name>` still reads as a hit: accepted in this slice, since every
  direct write to the ledger lies outside the driver's reach.
- Should the inspector read only a frozen copy of the inputs, whose `--resume-only` hash must equal
  the probe's (the workflow fix J-1 offered)? It would also cover what `input_stamp` cannot see: a
  folder or link above an input, or a middle link of a chain of links (K-2), swapped and swapped back
  inside one read, the input's own file and name untouched; a file system that keeps no fine change
  time or does not stamp a renamed file; and a clock set back.
  Default: no; the stamp keeps every gate rule in the driver (E-GATE-01). That residual is accepted
  in this slice for reasons of its own: each swap takes two renames or re-links of something other
  than the input's own name and file, which no write, restore or branch switch of the input makes; a
  stamp on those folders would refuse a run for any file made or removed in a folder above an input
  during the read (an editor's swap file, a first report folder); and the file systems this pipeline
  runs on keep nanosecond change times and stamp a renamed file (APFS, checked on scratch); on any
  other, the residual stands as logged (K-2).
- An inspection-mode `pass` row on a checker's stage, such as `spec`, makes that stage's checker skip:
  in checker mode resume reads slug and stage, never `checker` (J-2, the mirror of N-9).
  Default: inspection mode refuses (usage refusal) a stage that does not end in `-inspection`, so the
  two modes write to separate stages.
- No Pass/fail step checks that the workflow's row call carries the probe's own values, or that
  `dashboard-match` runs with `--force` (J-3).
  Default: a reading check stands in: the row call in `pipeline.workflow.js` passes the probe's
  `input_hash` and `input_stamp`, and the `dashboard-match` command includes `--force`.
- Two relay mistakes pass N-1's void test: a probe's `skipped` flipped to `true`, and a wrong
  `--status`, which that test sees only after the row exists; and `status: null` on a refusal reads
  as a difference (J-4).
  Default: a probe that exits 0 counts as a hit only when `skipped`, `ok` and `resume.skip` all read
  true and as a miss only when all three read false, any mix being void; and N-1's status test
  applies only when `row_id` holds a number. The wrong `--status` has rules of its own: R-GATE-07
  refuses, before any row, a report whose first line does not state the `--status` given (K-7), and
  since revision 9 the inspector writes that line while the flag comes from its answer, so no relay
  slip makes the two agree on a verdict the inspector did not give (R-GATE-09, L-1).
- E-DASH-06 as amended adds the pull record "when it lies inside the repo", yet a record inside the
  repo that the driver cannot read is not added (J-5).
  Default: E-DASH-06 reads as R-DASH-09 does, the record joining exactly when the driver adds it
  (`pin.added: true`); such a row is always a `fail` (`PULL_MISSING`), so no pass row lacks its
  record.
- A direct driver call with `--model opus --independent-of x-opus-1` records an inspection, since only
  the workflow runs N-2's containment test (J-6).
  Default: token 3 `same_model` applies that test to the trimmed, case-folded names, and the workflow
  keeps its copy as an early stop.
- No Pass/fail step checks a default that widens a requirement, so a build that skips one still
  passes every line (J-7).
  Default: the Claim box writes one claim, with a known-bad fixture, for each `(N-n)` or `(J-n)`
  default that widens a requirement.
- One appended newline mends a record whose last byte is not `\n`, yet N-3's default files it under a
  detail that names no repair (J-8).
  Default: that detail reads `no final newline after line <n>` and names appending one newline as the
  repair.
- The inspector may answer and leave the report file as an earlier run wrote it, or fail to replace
  it (L-1). A file whose first line states the other verdict, or no file, ends the row call in
  `report_unreadable`; a file whose first line states the same verdict gets a row with that old text
  as its report.
  Default: accepted in this slice; the row's status is still the inspector's own answer, a wrong
  `pass` needs two slips (a relay that flips the flag and an old file that says `pass`), and the
  workflow, which holds no gate logic (E-GATE-01), removes no file and reads none.
- No Pass/fail step can tell a driver that reads the report file once from one that reads it again
  for the row: the two differ only when a write lands on the file between the two reads (L-4).
  Default: a reading check stands in, as for J-3: `gate_phase.py` opens the report file in one place,
  before the ledger probes, and builds both the verdict test and the row's report from that one text.
- Which other `id` values count as no integer (the edge of D17)? Python's `json` reads `1.0` and `1e0`
  as numbers that are no `int`, and `ledger.py rebuild` cannot store an integer beyond the signed
  64-bit range.
  Default: a number written with a fraction or an exponent is no integer, whole or not, and an integer
  outside the signed 64-bit range cannot be replayed either; both refuse as `ledger_stale:
  unreplayable line <n>`, which fails closed.
