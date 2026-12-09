---
name: stage
description: Run the staging QA of one slug at one commit through the pipeline scripts; stop at the first refusal, a red ring 1, or waiting_for_owner.
---
# stage

Run the staging checks of one box, then hand the owner test to the owner. Follow the steps in order. Do the work yourself with Read, Write, Bash and the browser tools the adapter file names. Do nothing the steps do not name.

The skill adds no script and holds no verdict of its own. Each verdict comes from a script's exit code and first line, never from your own reading of a page. The scripts ship beside the pipeline skill; `<scripts>` below stands for that folder, and `<repo>` for the repo root the run starts in. The driver tools come from the adapter file of the config's `driver` word (`adapters/<driver>.md`); read each tool name there and name no driver function here.

## Args

| arg | required | default | values |
|---|---|---|---|
| slug | yes | none | the QA slug |
| commit | no | HEAD | 7 to 40 hex; the repo's HEAD when absent |
| check-file | no | docs/qa/<slug>-checks.toml | a repo-relative path |
| config | no | .truth/qa.toml | a repo-relative path |
| phase | no | staging | staging or owner |

When the caller changes `check-file` or `config`, add `--check-file <check-file>` and `--config <config>` to every `qa_check.py` and `qa_owner.py` command below, and use the same check file in each gate input.

Run every script as one plain command in the form `python3 -I <scripts>/<name> ...`: no pipe, no `;`. A script exit other than 0 stops the skill at once (exit 2 means it could not decide, exit 1 means it checked and failed). Print the script's first line and the step name, and run no later step. Never rerun a refused step with changed input to get past it. One exception: the probe of step 5 may refuse with `input_missing` (exit 2, no row); that counts as a miss and the run goes on to step 6.

With `phase` staging (the default) run steps 1 to 10 and end at a refusal, a red ring 1, or `waiting_for_owner`. With `phase` owner run steps 11 and 12.

## Steps

1. Lint: run `python3 -I <scripts>/qa_check.py --repo <repo> --slug <slug> --lint`. On any exit but 0 stop here; no tab opens and no file appears under `.truth/qa/<slug>/`.
2. Open one tab and pin it. List the tabs and keep the id set P. Open one tab with the adapter's open tool in the alias that the config names for the environment, and no other alias. When the tool refuses the alias, stop `blocked profile_refused <alias>`: write no results, set no override reason, open no other profile, and edit no config. The answer also says which side holds the fix: the config alias or the chat's group. List the tabs again. Accept the tab only when exactly one new id T appears and its URL begins with the environment `url`; else stop `blocked tab_unclear`. The page tools take no tab id, so a screenshot call returns the current tab id, and that id must equal T before and after every page read. A mismatch ends the run with `blocked wrong_tab <check id>`, no results file, and the value dropped. Close T on every exit with the adapter's close tool, read the tab list back to see T gone, and never close an id outside your own set.
3. Delete any old `.truth/qa/<slug>/build-read.json` with one delete call, before the first build read call. Run the environment's `build_read` steps in T (steps as in step 6). Then write, once and before step 4, exactly `{"status":"ran","observed":{"build":"<text read>"}}`, or `{"status":"blocked","reason":"<plain words>"}` when a step could not run. Never write the commit you expected, never change the text, and never write the file when a step timed out. The file is no evidence and enters no gate.
4. Build: run `python3 -I <scripts>/qa_check.py --repo <repo> --slug <slug> --build --commit <commit>`. On any exit but 0 stop (a `build_mismatch` names both ids); make no driver call. Read `timeout_s` from its second line (900 when absent).
5. Probe for a kept pass: run `python3 -I <scripts>/gate_phase.py --repo <repo> --slug <slug> --stage staging --input <check-file> --input .truth/qa/<slug>/build.json --input .truth/qa/<slug>/staging/results.json --input .truth/qa/<slug>/staging/evidence.json --resume-only`. Exit 2 with `input_missing` is a miss, not a stop; any other exit but 0 stops. On a hit run `python3 -I <scripts>/qa_check.py --repo <repo> --slug <slug> --verify-evidence` and, when it exits 0, go to step 8 with no driver call. On a miss or a stale hit go on.
6. Clear and drive. Announce `Step 6 clear.` first. Clear the old top-level `staging/results.json`, `staging/evidence.json` and any top-level `staging/run.json` under `.truth/qa/<slug>/` with one delete call per file, on every run and before any driver call, even when you expect none to exist (a delete of an absent file does no harm and the clear never counts as optional); never remove a `run-<n>/run.json` or an old run folder. Pick `<n>` once: one more than the highest `run-<n>` folder under `.truth/qa/<slug>/staging/` (1 when none). Run each check of the check file in file order, each step once and in order, in T:
   - `open`: navigate T to the environment `url` plus `at`.
   - `click`: find the element a person would call the `target` in a fresh `snapshot`, and click it. No key press follows.
   - `type`: focus the `target` field, clear its old text (select all, then replace), type `text`, and send no key. Submit a form with a `click` step on its button, never a key press.
   - `wait_for`: poll `snapshot` until the `target` shows, up to what remains of `timeout_s`.
   - `read`: take a `snapshot` with `format=ai`; store in `observed[as]` the visible text of the value that belongs to the `target`, label left out, outer whitespace trimmed. Store `null` only when `snapshot` answered and the `target` sits nowhere on the page. After two failed `snapshot` calls, one `evaluate` call may read the same element's `innerText`; it gets no retry. Here and in step 3, take a `screenshot` right before and right after each `read`; both must return T. The evidence screenshot of a check counts as the one after its last `read`.
   A page-tool call that times out or errors gets one retry. Any further failure stops: `blocked tool_timeout <check id> <tool>`, no results file, T closed. A timed-out call never becomes `null`, an empty string or a skipped step. When the time since the run began passes `timeout_s`, stop `blocked run_timeout`: read the clock after every page call and before every file write, and if a call's answer shows the clock past `timeout_s`, make no further call but the tab close and the tab list, and write no evidence copy, no `.txt`, no `run.json`.
   After each check, in this order: take one viewport screenshot as the page sits, copy the tool's file to `.truth/qa/<slug>/staging/run-<n>/<id>.png`, write the string you stored to `run-<n>/<id>.txt`, and take sha256 of the copies, never of the tool's file. Record only the repo-relative paths of the copies. After the last check write `run-<n>/run.json` (`{"build_id":"<id from build.json>"}`), then `staging/evidence.json`, then `staging/results.json` last, with the header `build_id` and `driver_version` copied from `build.json`, never edited. The header `checks_file_sha256` (and the same field on each result line) is the hash that `shasum -a 256 <check-file>` prints for the check file, the rule `qa_check.py` uses; run no other command to get it. The `check_sha256` on each result line equals the hash this one command prints beside the check's id; copy it, never build it by hand: `python3 -I -c 'print(__import__("runpy").run_path("<scripts>/qa_check.py")["Checks"](open("<check-file>","rb").read()).ch)'` A stop leaves none of the three files.
7. Ring 1: run `python3 -I <scripts>/gate_phase.py --repo <repo> --slug <slug> --stage staging --force --input <check-file> --input .truth/qa/<slug>/build.json --input .truth/qa/<slug>/staging/results.json --input .truth/qa/<slug>/staging/evidence.json -- python3 -I <scripts>/qa_check.py --repo <repo> --slug <slug> --ring 1`. With exit 1, stop: run no `prepare` and no other script. The gate prints one JSON line with no finding in it: read, with Read and no command, the row of `.truth/ledger.jsonl` whose `id` is that line's `row_id`, and end by naming each ring 1 finding its `report` holds, word for word.
8. Close T with the adapter's close tool, read the tab list back to see T gone, and go on only when staging passed (fresh or kept).
9. Prepare the owner list: run `python3 -I <scripts>/qa_owner.py --repo <repo> --slug <slug> prepare`. On `staging_not_green <why>` (exit 2) stop and print no list. Else print the ready list in your final answer inside one fenced block, copied byte for byte: every line `prepare` printed, in its order, from its first line (the first check id) to its last line (`list_sha256 <hash>`), with nothing reworded, trimmed, merged or left out. The `list_sha256` line belongs inside the block; a hash named in a sentence beside the block does not replace it. In steps 9 to 12, `print` means write it in your final answer; the output of a command does not count.
10. Ask the owner one question per check through the selector, one selector call per check and none skipped: the check's plain steps and expect text, word for word as the ready list prints them, and no staging value or staging evidence. Then run `python3 -I <scripts>/qa_owner.py --repo <repo> --slug <slug> audit` and print its first line word for word, as the script printed it. Then write `waiting_for_owner` as the last line of your final answer, on a line of its own, and no earlier line of that answer may hold a step name and a script line as its stop (the stop line of this run is `waiting_for_owner`, never `prepare: ...`). Never answer a check yourself.
11. With `phase` owner, record each pick the owner gave: run `python3 -I <scripts>/qa_owner.py --repo <repo> --slug <slug> record --id <check_id> --answer <pass_or_fail> --check-sha256 <check_hash> --checks-sha256 <checks_hash> --build-id <build_id> --list-sha256 <list_hash> --session <session_id>`. The answer is `pass` or `fail`, exactly as the owner's reply holds it; a `fail` also needs `--note <the owner's words>`. A blank, a timeout, a guess or your own reading of the page records nothing and leaves no line.
12. When every check has a line, run `python3 -I <scripts>/qa_owner.py --repo <repo> --slug <slug> audit`, then `python3 -I <scripts>/gate_phase.py --repo <repo> --slug <slug> --stage mike-test --force --input <check-file> --input .truth/qa/<slug>/build.json --input .truth/qa/<slug>/mike-test.jsonl -- python3 -I <scripts>/qa_check.py --repo <repo> --slug <slug> --ring 2`. A false positive the owner reports drops the run back to staging red, never sideways. With a check still missing a line, run `python3 -I <scripts>/qa_owner.py --repo <repo> --slug <slug> audit`, print its counts, run no gate, and end with `waiting_for_owner`.

## Out of bounds

- Write no file outside `.truth/qa/<slug>/` and no file this skill names nowhere. Never edit the config, a check file, a script or the ledger.
- Never set an override reason, never open the environment in another profile, never answer for the owner.
- Never retry in another tab after `wrong_tab`.
- Non-goals: no scroll, no window, no full page shot, no key press, no real-data run, no sign-in step.

## The answer

End with the last script's first line, the step it came from, and either `waiting_for_owner`, the ring 1 findings, or the `blocked <reason>` line of a stop.
