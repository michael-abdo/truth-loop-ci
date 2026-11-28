---
name: design-docs
description: Take one design from its first source to a signed-off handoff in seven fixed steps (intake, people, revision rounds, ready, stakeholder review, sign-off, handoff), with five scripts that each check the step before they write.
---

# Design docs

Take one design from the first source to a signed-off handoff, one step at a time. Each step has its own scripts and its own closing check, and a script refuses to write when the step before it stands open.

The owner answers in the session: the owner speaks to you in the live conversation, and that session is a pinned source the owner may cite. A stakeholder never speaks through a session. A stakeholder's words come from a pinned transcript.

No step is a workflow script. Each call runs by hand, one act at a time, and you read its one-line Answer before the next act.

The five scripts (`source_pin.py`, `design_cos.py`, `design_check.py`, `design_round.py` and `design_review.py`) live in `scripts/`, and each was added through the claims, tests, review and handoff loop.

After each act (each pin, each owner act and each write that cites a source), rerun `design_check.py --only sources` and read its Answer before the next act, so the step gates read a fresh result. A red Answer stops the work until the cause sits fixed.

Every script runs as `python3 -I scripts/<script> --repo <dir> [--slug <slug>] <sub-command or mode> [flags]`, takes strict flags and prints one JSON line. Exit 0 means done, exit 1 means a check or a refusal that names what failed, and exit 2 means a usage fault, a bad config or a step gate: one stderr line, no stdout, and no write. The config lives in `.truth/design-docs.toml`.

## 1. Intake

Pin every source before anyone cites it. Ask `source_pin.py next-id` for the next source id, place the captured file, then run `source_pin.py add` with that id, its kind, its locator, the captured file and the model that read it.
Close the step with `design_check.py --only sources`: the source index holds at least one line and the sources group reads ok on the bytes now on disk.

## 2. People

Record who cares and what they fear, each entry cited to a pinned source. Start with `design_cos.py open`. Then add each value with `design_cos.py value`, each concern with `design_cos.py concern` and each dimension record with `design_cos.py dim`. Turn the concerns into intents with `design_cos.py decision`, set aside what the design will not carry with `design_cos.py park`, and log every clash between two people with `design_cos.py conflict`.
Close the step with `design_check.py --only register`: every concern rolled up or parked, no open decision cited, and the dimension record or its waived line present.

## 3. Revision rounds

Draft the design in the docs, then test it by asking questions of it. Open a round with `design_round.py start`, with one cause for any change since the last round. Open each question with `design_round.py question add --round N --kind restate|predict|break --text T` and exactly one of `--element E`, `--picture ID` or `--conflict CFL-NN`; it prints the question id. Put the question to the draft and record the reply with `design_round.py answer --round N --question Q --kind answer|redirect --text T`, where `Q` holds the id that `question add` printed. Record each grader run with `design_round.py call`, grade each reply with `design_round.py grade`, and ask whether the loop may stop with `design_round.py stop-check`. Keep the picture of the design current with `design_round.py page`.
Close the step with `design_check.py --only rounds`: the latest round file passes the rounds group.

## 4. Ready

When every element and picture holds a match at its current hash, mark the design with `design_round.py ready`. The ready mark `docs/design/rounds/<slug>-ready.json`, holding the hashes now on disk, closes the step.

## 5. Stakeholder review

Send the design to the people who must agree. Release the packet with `design_review.py release`: it writes one packet `docs/design/review/<slug>-pNN.json`, one file per stakeholder and a draft note, and sends nothing. The packet for the hashes now on disk closes the step.

## 6. Sign-off

Collect each stakeholder's verdict on the bytes they saw. Record a reply with `design_review.py record`, answer a no with `design_review.py decide` (or drop the element with `design_review.py withdraw`), and look for edits after a yes with `design_review.py reopen-scan`. A no sends the element back to the rounds, or to the people step when it states a concern the register lacks, and a yes on old bytes does not count.
Close the step with `design_check.py --signoff`: every element holds a yes from every required stakeholder at its current hash.

## 7. Handoff

Pin the result for the build. Run `design_check.py --handoff-dashboard` to lint, fill and check the build page and print its `build_page` argument line, then `design_check.py --handoff` to write the manifest of ids, handles and hashes. Verify it later with `design_check.py --handoff --check`.
The step closes when `design_check.py --handoff --check` exits 0.
