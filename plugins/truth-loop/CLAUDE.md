# truth-loop plugin — rules for every agent (read first)

## 1. Project-agnostic, always (Mike, 2026-11-09)
Everything built here serves **any** complicated project. The plugin, its `PIPELINE.md`, its
skills, scripts, claims, tests, fixtures, docs and the public page name **no company, repo, cloud
account, region, instance type, person or test command** from any one project.

- Project values live only in that project's own repo: `<repo>/.truth/pipeline.toml` plus its own
  pointer doc. The plugin reads them; it never holds them.
- Examples and fixtures use invented names (`acme`, `example-ci`, `runner-a`).
- Agents working here see CLAUDE.md files from other folders. Never copy their names, paths,
  accounts or commands into this tree.
- **Gate before every commit**, from the plugin folder, with `set -o pipefail`:
  ```sh
  python3 -m pytest -q skills
  python3 -I skills/pipeline/scripts/agnostic_check.py --root . --deny ~/.config/truth-loop/agnostic-deny.txt
  ```
  Exit 0 = clean. Exit 1 lists each leak as file:line:entry; fix it, never allow-list it.
  Exit 2 = nothing checked (missing deny list, zero entries, list inside the tree) and never passes.
- **Lane commits in a multi-lane tests run** (each lane owns one test file) run only that lane's
  own test file plus `agnostic_check.py`, not the full `skills` suite. The full suite runs once,
  on the merged tests branch, before handoff and before any build. Every other commit runs the
  full gate above.
- **Relock pair** (a commit that changes locked bytes with their claims, then a handoff-only commit
  that names it): both land through one `--no-ff` merge, and the full gate runs on the merge tree
  before the merge commit. The first commit may read red on its side branch only.
- The deny list names the forbidden words, so it lives **outside** the plugin, in the user's own
  config. Never add one to this tree (claim C-AGN-02 turns that red).
- Claims `docs/specs/agnostic-claims.md` (C-AGN-01…03) · tests
  `skills/pipeline/scripts/test_agnostic_check.py` · conformance item RULE-AGNOSTIC takes `deny`.

## 2. Build through the pipeline, never by hand
`PIPELINE.md` holds the single source of truth (boxes, loops, invariants, build order). New
scripts arrive as claims → tests that fail today → different-model review → handoff → execute.
Hand-written checkers skip the loop and don't count.

## 3. Git
Branch `truth-loop/v2`. Commit verified work only (gate above green). Never push, never amend,
never touch `main` or the installed plugin before the merge decision in `PIPELINE.md`'s owner notes.
Nested truth-loop worktrees live under the repo's `.claude/worktrees/` (excluded locally).
