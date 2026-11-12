Inspects revision 8 (commit `e6a6514`) of `docs/specs/gate-phase-spec.md` against `docs/design/gate-phase-design.md`. Result: 0 blocking findings and 6 non-blocking ones (L-1…L-6). Paths start at the plugin root. I edited no file. Scratch runs used copies in the session scratchpad.

## Blocking

- None.
  - No two rules clash in a way a normal build must hit.
  - No rule on its own lets the driver or the workflow pass, skip or record a wrong verdict.
  - Every requirement has an id, one Pass/fail line and a test.
  - Every open question has a default, and the spec names no project.
  - L-1 and L-2 fail open only through a relay slip, or through a ledger write from outside the driver. The sixth and seventh reports logged that class as non-blocking (J-4, N-9, K-7).
  - L-3 needs a fault that the spec's fault model leaves out. J-9 treated that family as wording.
  - L-5 is design wording, the class K-3 set.

## Non-blocking

Each item ends with the default an open question should carry.

- **L-1 · R-GATE-07 with R-GATE-09 phase 2 and J-4's default. K-7 still leaves the second half of J-4 open.**
  - One mechanical agent writes both the `verdict:` line and `--status`. So the token-4 test only catches a mismatch between the two.
  - A consistent slip lands a `pass` row. Example: the agent takes the verdict as `pass` and uses it in both places.
  - J-4's default says N-1's status test "sees that once the row exists, and the run ends there as void". But the row stays.
  - The next run's probe then answers `skipped: true` on those bytes, and phase 2 skips I2 on a verdict no inspector gave. This is the path the sixth report named (J-4 (2)).
  - Default: the inspector writes the report file itself, with line 1 `verdict: <its verdict>`. The workflow sends `--status` from the inspector's own answer, and no mechanical agent writes the file. A relay that flips the flag then meets R-GATE-07's refusal before any row lands. Every gate rule stays in the driver (E-GATE-01).

- **L-2 · N-9's default ("so only inspection mode writes those rows").**
  - The default closes only the checker-mode half of N-9.
  - A `ledger.py gate --stage spec-inspection --status pass` row with no `--model` still turns the R-GATE-09 probe into a hit. A test or a person makes that call to plant a pass.
  - The reason: resume-only mode copies `ledger.py resume`, which never reads `checker` or `model`.
  - Phase 2 then skips I2 on a row that no inspection made.
  - Default: on a stage that ends in `-inspection`, resume-only mode counts a hit only when the latest pass row reads `checker: inspection` with a non-blank `model`. Any other pass row reads as a miss (`skipped: false`), so the inspector runs. R-GATE-02 points to this default.

- **L-3 · R-GATE-03 and token 8 of R-GATE-05: two edges of the catch-all.**
  - (a) A fault while the child still runs.
    - R-GATE-03 excuses the one row only for "a fault after the child ended".
    - Token 8 answers with a refusal for any fault "after a checker child started".
    - Example: a `MemoryError` while the driver buffers a huge stdout, after which `subprocess.run` kills the child. R-GATE-03 wants a row; token 8 forbids one.
  - (b) A fault after the record gained the whole line. Four statements meet here:
    - H-9: a run "appended a row exactly when the record gained that row's line".
    - `row_id` reads `null` "exactly when it appended none".
    - Exit 2 means "a refusal, which appended none".
    - Token 8: the next run refuses as `ledger_stale`.
    - Causes: a `close()` that fails on a network disk, or a fault planted after the write.
    - Then the record holds the row and the JSON names none.
    - The built `ledger.py` commits the db row before it appends the line. So both stores hold the row and sit in step, and no `ledger_stale` follows. All four statements fail.
  - Neither edge lets a gate pass wrongly: the run stops, and any row holds a real exit code or the relayed verdict. But a claim on "exactly one row" or "exactly when" cannot hold there.
  - Default:
    - R-GATE-03 reads "unless a fault after the child started stops the run as `internal_error`".
    - A fault after the record gained the whole line still answers `internal_error`, with `status`, `row_id` and `report_bytes` set to `null`.
    - The "exactly when" and "appended none" clauses make an exception for that one case, as token 8 already does for the index.
    - The next run reads that row as written.

- **L-4 · R-GATE-07 and token 4 (K-7): which text the row stores.**
  - The verdict test reads the report file at token 4, before the ledger probes.
  - Nothing says the row stores that same text.
  - A build that reads the file a second time at the append can store a report whose first line says `verdict: fail` under status `pass`. That happens when a write lands on the file between the two reads (N-8's shared report file).
  - Default: the driver reads and decodes the report file once, at the token-4 probe. That one text feeds both the verdict test and the row.

- **L-5 · E-GATE-03 ("so an inspection row lands only on the bytes that answer hashed") against the "In checker mode…" open question.**
  - The spec accepts a write in the instant after the row call's own read of the inputs and before `ledger.py` hashes them at the append.
  - That row lands with the new bytes' hash.
  - K-3 pointed R-GATE-02 and R-GATE-09 at that open question. This design sentence still reads as absolute.
  - Default: E-GATE-03 reads "so an inspection row lands only on the bytes that answer hashed, up to the instant after the row call's own reading, which the spec logs as an open question".

- **L-6 · R-GATE-02 (K-6): "before them" spells out how to build it (checklist item 4).**
  - No outcome depends on the read order.
  - The same sentence's next clause ("a fault in that pass counts as a fault before the inputs were hashed") already gives `inputs: []` and both values `null`, in either order.
  - Either order fails closed: a write between the two reads moves the stamp or the hash, so token 7 refuses.
  - The K-6 open question itself admits that no step can check the order.
  - Default: the build may read the change times and the bytes in either order inside the one pass. R-GATE-02 drops "before them", and the K-6 question drops its reading check.

## Confirmed

- **Item 1:** each of E-GATE-01…06 reaches a requirement whose `Elements:` line names it.
  - 01 → R-GATE-01/05/10/12; 02 → 03/05/06/11; 03 → 02/06/10/13; 04 → 04/08; 05 → 07; 06 → 09/12.
  - `spec_check.py` on scratch copies: exit 0, 13 requirements, 6 elements defined and cited, 0 findings.
- **Item 2:** 13 ids, each with exactly one `Pass/fail:` line. On scratch (APFS), the new steps tell right builds from wrong ones:
  - `cp -p` out and back keeps the `mtime` and the inode and moves the `ctime`. So the J-1 step now fails a build that stamps `mtime`.
  - A link pointed away and back moves only the `lstat` half. So the first link step fails a build that stamps with `os.stat` only.
  - The second link step fails a build that stamps with `lstat` only.
- **Item 3:** 10 non-goals and 39 open questions, each with a `Default:`.
- **Item 4:** the rules state behaviour a test can observe, except L-6.
- **Item 5:** every requirement has a test. No rule clashes with another, or with its design, in a way a normal build must hit. L-3 sits at a fault edge the spec leaves out; L-5 is design wording.
- **Item 6:** `agnostic_check.py` on copies of the spec and the design: exit 0, 26 entries, 0 hits. The only names in them: models (`opus`, `fable`), tool and file names, and one file-system type (APFS).
- K-1…K-7 each landed with the seventh report's default (K-7 in its strict form). The J-9 question went away with E-GATE-03's new "the repair that works".
- The shared pin rule still matches R-DASH-03 word for word (19 lines, diffed).
- The formula probe fits R-DASH-06 (`no_formulas`, exit 2). It needs no `--max-age`, which defaults to 24.
- The built `ledger.py` matches the spec's "as built" claims:
  - it commits the db row before it appends the jsonl line;
  - `rebuild` deletes and recreates the db, replays explicit ids and stamps a falsy `at`;
  - `Ledger()` runs the schema on open, so it cannot open a file that holds no database.
- K-5's link sentence holds on scratch:
  - a new report file leaves the stamps of nearby inputs alone;
  - replacing a hard-linked report path by rename still moves the linked input's change time (the link count drops), so that case also ends in `inputs_changed`.
- On scratch, a rename away and back moves the change time, and change times carry sub-microsecond digits. This matches the platform claim in the frozen-copy default.

## Next steps

| Step | Risk (U×I×D×T) | Who |
|---|---|---|
| Log L-1…L-6 with the defaults above, or fix them | 1 = U1 (each checked against quoted text, the built `ledger.py`, or on scratch) × I1 (spec and design text only) × D1 (`spec_check.py` and the next inspection catch a slip) × T1 (git revert) | spec author |
| Next box: round 4 claims and tests on revision 8, then build to match | 1 = U1 (PIPELINE.md step 7 names this order) × I1 (worktree only) × D1 (locked tests turn red on a slip) × T1 (git revert) | pipeline workflow |

Nothing blocking you now: 6 open items, all non-blocking, all with the spec author.
