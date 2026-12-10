# Pipeline skill — invariant claims

> source: ../design/pipeline-skill-design.md sha256:8318ca0f22e4d7470773920ebdd0e7065ec260b899d10ded0a798aaae6fd6209
> source: ../../skills/pipeline/scripts/agnostic_check.py sha256:2ed5b030e8d1d4ac23c5e290e89afd4cfb30647a4ca3ff9e62626593b9c8e54d
> source: ../../skills/truth-telling/scripts/claims_check.py sha256:e660de6d462a9e0909115b7cc8baa6c20485e51f54e6ed3714ed2aa73a29861b

**Written against.** `../design/pipeline-skill-design.md` (draft of 2026-12-10, started on its five defaults as written by the owner's rule of 2026-12-07), elements E-PSK-01 to E-PSK-07. The design wins over this doc. Each claim restates one Pass/fail line.

**Change request.** One new file, `skills/pipeline/SKILL.md`, and its text test `skills/pipeline/scripts/test_pipeline_skill_text.py`. The claims doc, its map and the known-bad fixtures ride in a second commit, because the repo's claims check wants them and E-PSK-07 limits the build commit to the first two files. `pipeline.workflow.js` keeps every byte.

**Claims map.** From the plugin root:

```
python3 -I skills/truth-telling/scripts/claims_check.py --claims docs/specs/pipeline-skill-claims.md \
  --tests skills/pipeline/scripts --test-glob 'test_pipeline_skill_*.py' \
  --fixtures fixtures/known-bad-pipeline-skill --id-pattern 'C-PSK-[0-9]+' --map-out docs/specs/pipeline-skill-claims-map.json
```

**Gaps (default applies).**
- G1. E-PSK-02 reads arg names from the workflow header; the header (lines 20-36) names no `qa` or `trail` arg. The test reads names from the workflow code instead (`'x' in A` and the required list). Default: the table lists `qa` and `trail`.
- G2. E-PSK-04's replay stays out (open question 4 default). C-PSK-04 judges the stop rule in the text only.

## Claims

#### C-PSK-01 · The skill file has front matter `name: pipeline` with a one-line description, and one `###` section per workflow phase in the workflow's order

**Covers.** E-PSK-01.
**Kind.** L (text).
**Starts.** git and `agnostic_check.py` in the test's own calls; reads of the skill file and the workflow.
**False when.** A wrong name, a missing phase section, or two sections swapped.
**Known-bad (B_f).** `C-PSK-01.skill-text.json`: mutants no_name, phase_missing, phase_swapped.
**Today.** Red: no `SKILL.md`.

#### C-PSK-02 · The Args table lists every workflow arg, and no other, with the required flag and the defaults the workflow holds

**Covers.** E-PSK-02.
**Kind.** L (text).
**Starts.** git and `agnostic_check.py` in the test's own calls; reads of the skill file and the workflow.
**False when.** A dropped arg row, a row no workflow arg backs, another default, or a required arg marked optional.
**Known-bad (B_f).** `C-PSK-02.skill-text.json`: mutants arg_dropped, arg_extra, default_changed, required_flipped.
**Today.** Red: no `SKILL.md`.

#### C-PSK-03 · The skill holds no verdict of its own: each verdict comes from a script exit code or `stopped_at`, and no step sets a status by hand

**Covers.** E-PSK-03.
**Kind.** L (text).
**Starts.** git and `agnostic_check.py` in the test's own calls; reads of the skill file and the workflow.
**False when.** The no-verdict sentence gone, or a step that sets a status or writes a ledger row from the agent's reading.
**Known-bad (B_f).** `C-PSK-03.skill-text.json`: mutants no_sentence, hand_status, hand_ledger.
**Today.** Red: no `SKILL.md`.

#### C-PSK-04 · On `stopped_at` the skill stops, names the phase and its reason, and starts no later phase (text form; no replay in this build, open question 4)

**Covers.** E-PSK-04.
**Kind.** L (text).
**Starts.** git and `agnostic_check.py` in the test's own calls; reads of the skill file and the workflow.
**False when.** A Run section that goes on after a stop, or one that names no reason.
**Known-bad (B_f).** `C-PSK-04.skill-text.json`: mutants no_stop, no_reason.
**Today.** Red: no `SKILL.md`.

#### C-PSK-05 · Hand-run boxes route to their sibling skills by name, and the skill copies no 8-word run from a sibling SKILL.md

**Covers.** E-PSK-05.
**Kind.** L (text).
**Starts.** git and `agnostic_check.py` in the test's own calls; reads of the skill file and the workflow.
**False when.** A section with no sibling named, a By hand row missing or claiming a run, or an 8-word run lifted from a sibling.
**Known-bad (B_f).** `C-PSK-05.skill-text.json`: mutants stage_unrouted, truth_unrouted, by_hand_row_gone, by_hand_claims_run, copied_run.
**Today.** Red: no `SKILL.md`.

#### C-PSK-06 · The skill names no project value: `agnostic_check.py` reports no hit on it

**Covers.** E-PSK-06.
**Kind.** L (text).
**Starts.** git and `agnostic_check.py` in the test's own calls; reads of the skill file and the workflow.
**False when.** A deny-list entry in the skill text.
**Known-bad (B_f).** `C-PSK-06.skill-text.json`: mutants names_vendor, names_path.
**Today.** Red: no `SKILL.md`.

#### C-PSK-07 · The commit that adds the skill holds `SKILL.md` and its test only, and `pipeline.workflow.js` stays as that commit left it

**Covers.** E-PSK-07.
**Kind.** L (text).
**Starts.** git and `agnostic_check.py` in the test's own calls; reads of the skill file and the workflow.
**False when.** A build commit with a third file, or an edited workflow.
**Not applicable when.** The commit that adds the skill has no parent, or also adds files under another skill's folder (a squashed snapshot holds the whole tree, so the history check cannot run); the test then reads green and skips this check.
**Known-bad (B_f).** `C-PSK-07.skill-text.json`: mutants extra_file.
**Today.** Red: no `SKILL.md`.

