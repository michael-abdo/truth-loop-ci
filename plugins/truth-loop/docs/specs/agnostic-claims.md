# Agnostic claims — the plugin names no project (truth-loop v2)

Written against this plugin's `PIPELINE.md` → "Where gates run" (the project-agnostic sentence, 2026-11-09).
Scope: `skills/pipeline/scripts/agnostic_check.py`. Tests: `skills/pipeline/scripts/test_agnostic_check.py`.
Known-bad fixtures: `fixtures/known-bad/C-AGN-NN.json`.

The deny list (the company, repo, account and command names a user forbids) names the very words the plugin
may not hold, so it lives OUTSIDE the plugin, in the user's own config, and the checker takes its path.

#### C-AGN-01 · Deny words never appear
The checker reads every text file under `--root` (skipping `.git`, `__pycache__`, `node_modules` and binary
files) and exits 1 listing `file`, `line` and the matched entry for any case-insensitive match of a deny
entry bounded by non-alphanumerics (`acme` hits `ACME`, `acme/`, `(acme)`; never `acmes`). One hit per
(file, line, entry). No hit → exit 0 with the counts of files scanned and entries checked. B_f: a tree with
one planted entry on one line.
Tautology closed: the test plants the word and asserts the exact file:line comes back, not only the exit code.

#### C-AGN-02 · The deny list lives outside the scanned tree
A `--deny` path whose real path sits under `--root` → exit 2 and no scan (a list inside the plugin would
itself leak the names). B_f: a deny file written inside the root.

#### C-AGN-03 · Nothing checked never passes
A deny file with zero entries (blank lines and `#` comments only), a missing deny file, a missing root, or a
root with zero text files → exit 2, never 0. B_f: an empty deny file against a clean tree.
