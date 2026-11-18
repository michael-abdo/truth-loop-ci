---
name: truth-telling
description: >-
  Run Mike's Truth-Telling loop (references/TRUTH-TELLING-DESIGN.md) on any feature or backend:
  three SEPARATE agents in sequence — (1) a Fable max-effort agent writes the invariant CLAIMS,
  (2) a NEW Fable max-effort agent writes TESTS from those claims that fail today and pass only when
  every claim holds (known-bad fixtures + mutation proof), (3) a third agent on a DIFFERENT model
  REVIEWS claims + tests and fixes any problems. Falls back to Opus when Fable is out of credits.
  Use this skill whenever the user asks for invariant claims, "claims then tests", tests that "only
  pass when the claims are validated", a truth-telling / tell-the-truth pass, a spec that can't fake
  green, or says "run the truth loop / truth-telling on X" — even if they don't name the skill.
---

# Truth-Telling loop: claims → tests → independent review

This skill turns Mike's doctrine into a repeatable, three-agent run. The doctrine's prime directive:
**the worst outcome is a false positive** — a check says PASS while reality says FAIL. Every step
below exists to stop one way a green light could lie.

**Doctrine:** `references/TRUTH-TELLING-DESIGN.md` (the copy bundled with this skill; pass
`doctrine: <path>` to the workflow to point at another). The agents read it themselves; you
only need ★ The Loop, §3 (rules R1–R18), §4 (loophole register) and §7 (Design → Build → Harden).

## Why three separate agents

- **Claims and tests by different authors.** When one mind writes both, a misreading of the spec
  shows up in both and the tests pass anyway (R5, R17). A fresh agent writing tests from the claims
  doc alone catches claims too vague to test.
- **Review on a different model.** The doctrine asks for review by a non-author — Mike or a
  different model (G1.5). If the authors ran on Fable, review on Opus; if both authors fell back to
  Opus, review on Fable. When no unused model answers, the review still runs and the result says
  `independence_ok: false`, so the report flags the weaker independence instead of hiding it.
- **Max effort on the authors.** Claims and tests are where a subtle gap becomes a silent false
  green later; this is worth the most thinking.

## Step 0 — Scope it (you, before any agent)

Collect, from the conversation and a quick look at the repo (don't interview Mike for what you can
find in 60 seconds):

| Field | Example |
|---|---|
| `target` | "backend that persists per-part review labels (`metadata.qa.parts`)" |
| `repo` | `/path/to/the/repo` (absolute) |
| `base` | the live branch, e.g. `feat/framing-health` |
| `context_paths` | the code, specs and UI files the claims must cover |
| `claims_path` | `docs/specs/<slug>-claims.md` |
| `test_hint` | the repo's test runner + where tests live (vitest / pytest …) |
| `constraints` | repo rules that bind (e.g. writes only via `executeAction`, no new tables) |
| `slug` | short kebab id, used for branch + worktree names |

Rules that hold for the whole run: work only in worktrees off `base`; never touch the main checkout,
live services or prod config; no DB writes (SELECT only); no merges; no pushes unless Mike asks.

## Step 1 — Run the loop

**Preferred: the bundled workflow** (real `effort: "max"` per agent, automatic Fable→Opus fallback,
different-model reviewer). Invoking this skill is the opt-in for it:

```
Workflow({
  scriptPath: "<this skill dir>/scripts/truth-loop.workflow.js",   // absolute path of this skill's scripts/
  args: { target, repo, base, context_paths, claims_path, test_hint, constraints, slug, scripts_dir: "<this skill dir>/scripts",
          units_regression_files?, review_resume?, kill_sha?, kill_note?, judge_round?, judge_cap?, judge_base_sha?, judge_runs_dir? }
})
```

Eight optional args serve re-runs, later-unit rounds and judge rounds. Absent, `[]` or `false` leaves every prompt and result as before; a bad value throws before any agent call and names the arg.

| Arg | Value | Effect |
|---|---|---|
| `units_regression_files` | array of repo-relative test file paths (lane mode: each also in `units_test_files`, never a lane's `new_test_file`) | The files drop out of the three `claims_check` calls, the handoff's `test_files` and the run command the handoff derives. The lanes, a given `test_command` and the returned lists keep them. |
| `review_resume` | `true` (lane mode only, never with `kill_sha`) or `false` | Each lane's review prompt swaps its worktree-creation line for a line that resumes the lane's existing worktree and branch. |
| `kill_sha` | 7 to 40 lower-case hex characters | Ends the final claims check, the spec check, the claims re-check and the equivalents judge with one `KILL` line, so a re-run never replays their cached answers. The handoff's claims commit and the returned `review.sha` take this value. |
| `kill_note` | one line of text, only with `kill_sha` | Follows the sha on that `KILL` line, verbatim. |
| `judge_round` | integer from 1 up to `judge_cap` | Puts the equivalents judge into round mode (the next three rows only work with it). Its prompt gains a block chosen by the round: round 1 plants fresh faults; a middle round re-plants the last round's survivors and plants new faults only on the lines the diff from `judge_base_sha` to `kill_sha` adds; the last round (`judge_cap`) confirms only, re-plants every earlier survivor and plants nothing new. Each survivor carries a `fail` tag, and the judge reports coverage per lane. A relay then counts the saved runs, and a lane whose counts do not check out adds one open survivor. The round number never enters the review-facts file. |
| `judge_cap` | integer 2 or more, only with `judge_round` (default 3) | The round that confirms only. |
| `judge_base_sha` | 7 to 40 lower-case hex characters, required from round 2 | The last judged head. `kill_sha` is then required too. |
| `judge_runs_dir` | absolute path outside every repo, required with `judge_round`, fresh each round | Where the judge saves a patch and a run output for every fault it plants, one folder per lane. |

In round mode the end of the review splits the survivors. Before the cap, an open one throws with its kill row, as before; a closed one, and every survivor at the cap, goes under `owner picks:` with no kill row. Either way the child still throws and writes no handoff while any survivor remains. Record each pick, with its default, in the claims doc's section 4, then re-run the same `judge_round` with a new `kill_sha`.

It runs the three phases in order (each waits for the previous), then a Handoff step, and returns a JSON summary.

**Handoff (end of loop).** `scripts/write_handoff.py` writes `docs/specs/<slug>-handoff.json` on the review branch and commits it. SHA-256 hashes come from the files on disk, never from an agent's report. Fields: `claims_path`, `claims_commit_sha`, `test_command`, `test_files[]` (`path` + `sha256`), `test_ids[]`, `baseline` (`failing` = ids red today, `passing`), `authored_by` (models for claims/tests/review). The `execute` skill runs against this file and treats the tests as read-only. Fallback without Workflow: run `write_handoff.py` yourself after the review agent finishes.

**Claims map (the tension, kept by a tool).** `scripts/claims_check.py --claims <registry> --tests <dir> --fixtures fixtures/known-bad --map-out docs/specs/<slug>-claims-map.json` computes the claim↔test map from the files, never from an author's report: orphan claims (no test cites the id), orphan tests (no id cited), unknown ids, missing known-bad (nothing can turn the test red), duplicate definitions, malformed ids (a near-miss inside a defined area), and source drift (the registry header pins `> source: <path> sha256:<hex>`; the spec or page snapshot changed under the claims). Any finding = exit 1. The workflow runs it after the tests phase (the reviewer receives the report as tool output) and again after review; findings block the handoff. `write_handoff.py --claims-map` embeds the map's hash, and the `execute` skill's `check_handoff.py` refuses a map that drifted or grew a finding. Conventions the prompts enforce: ids defined once as `#### C-<AREA>-NN · title`; every test file cites its ids literally; B_f at `fixtures/known-bad/<id>.<ext>`. Self-test: `pytest scripts/test_claims_check.py` (each planted defect turns one finding red). Live proof 2026-11-06: a 144-claim data warehouse (24 test files, 144 known-bad) reports 0 findings; planted mutants (dropped fixture, untested claim, untagged test, typo id) each turned it red.

**Resume from existing claims** (claims already written and committed): also pass `claims_branch`, `claims_sha` (and optionally `claims_model`, `claim_ids`) — the workflow skips phase 1 and runs tests + review only.

**Fallback if the Workflow tool isn't available:** run the same three prompts (copy them from
`scripts/truth-loop.workflow.js` — `claimsPrompt`, `testsPrompt`, `reviewPrompt`) as three sequential
`Agent` calls, `model: "fable"` for steps 1–2, re-running a step with `model: "opus"` if Fable fails
with a quota / credit / overloaded error. Pick the reviewer model per "Review on a different model"
above. Add "Use your maximum reasoning depth" to each prompt, since `Agent` has no effort setting.

## Step 2 — Verify before you report (you)

A subagent's "done" is a claim, not a verdict (R15). Before telling Mike anything is green:
1. `git log` / `git show --stat` the three commits on the branch — they exist and touch what they say.
2. Run the test suite yourself once. Expected today: the new claim tests **FAIL** wherever the
   feature isn't built yet (red = the tests can see reality). A claim test that passes before the
   feature exists is a red flag — find out why (the claim may already hold, or the test is vacuous).
3. Spot-check one known-bad fixture: break the thing it guards, confirm the test goes red.

## Step 3 — Report to Mike

9th-grade English, E-Prime, tables. Lead with what he must decide:

| Section | Content |
|---|---|
| Claims | count by area · the 3–5 that matter most, one line each |
| Tests | count · which fail today (expected) · mutation/known-bad proof that each can say NO |
| Review | problems found → fixed (by the reviewer) |
| Models used | which steps ran on Fable vs the Opus fallback |
| 🙋 Asks | the doctrine's step 2 — **"Mike confirms"** the claims: the open questions, each with a default and the exact reply word |

Add a row: Handoff file path + test count + baseline failing count. Then stop. Building the feature to turn the tests green is a separate step Mike starts (`execute` skill, pointed at the handoff file).
