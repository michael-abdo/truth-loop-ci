**Verdict: pass.** This inspects revision 7 and found 0 blocking findings and 7 non-blocking ones (K-1…K-7). Paths start at the plugin root. I edited no file. Scratch runs used copies in the session scratchpad.

## Blocking

- None. J-1 holds closed. On scratch (APFS), each of these moved the stamp while the bytes still matched: an in-place edit then undo, a rename away and back, and a link pointed away and back. What still slips past needs a deliberate swap or an unusual file system: a folder swapped above an input, a middle link of a chain swapped, or a file system with no rename stamp or no fine change time. The spec logs that residual with a default and reasons. K-2 asks for a better reason, not a new rule.

## Non-blocking

Each item ends with the default an open question should carry.

- **K-1 · R-GATE-02 Pass/fail (the J-1 step).** The step cannot tell the right stamp from two wrong ones.
  - A plain `cp` both ways moves `mtime` too, so a build that stamps `st_mtime_ns` passes. But `cp -p`, `touch -r` or `rsync -t` puts the old `mtime` back, and that build would then land the verdict. On scratch, after `cp -p` both ways, `ctime` moved and `mtime` did not.
  - No step uses a symlinked input, so a build that stamps with `os.stat` alone passes. But a link pointed away and back moves only the `os.lstat` half (checked on scratch).
  - Default: the J-1 step copies with `cp -p` both ways. One more step makes a design input a symlink inside the repo, points it at another file and back between the probe and the row call, and expects `inputs_changed`, exit 2, no new line.
- **K-2 · Open question "Should the inspector read only a frozen copy…".** The third reason ("the Pass/fail lines already need POSIX") does not cover the file-system residual. POSIX lets a file system skip the change-time stamp on a rename, and it leaves the stamp's precision open. The residual list also leaves out a middle link of a link chain inside the repo. Neither half of the stamp reads that link, and on scratch a middle link pointed away and back left the stamp unchanged.
  - Default: the reason names the platform fact: "the file systems this pipeline runs on keep nanosecond change times and stamp a renamed file (APFS here, checked on scratch); on any other, the residual stands as logged". The list adds "a middle link of a chain".
- **K-3 · R-GATE-02 ("The rule guarantees this much…") and R-GATE-09 phase 2 ("so an input whose bytes or change times differ…").** Both sentences read as absolute. A write can land in the instant after the token-7 check and before `ledger.py` hashes at the append. That run still writes a row, and the row carries the new bytes' hash. The "In checker mode…" open question accepts that instant, but neither sentence points to it.
  - Default: "a write between the probe and the row call's token-7 check …; the instant after that check stays an open question".
- **K-4 · E-GATE-03 against N-3's default (J-9).** The design still says the driver "names `ledger.py rebuild` as the repair" for every out-of-step pair. N-3's default names restoring `ledger.jsonl` for a missing record beside a non-empty index, since a rebuild there would empty the index. J-9's default only says how to read E-GATE-03. Revision 7 edited that same paragraph for J-1 but left this sentence alone.
  - Default: change the design sentence to "names the repair that works", so the design and the spec say the same thing.
- **K-5 · R-GATE-09 with R-GATE-02.** A caller may put the last report, `<repo>/docs/inspections/<slug>-spec-inspection.md`, in `design` so the inspector sees it. The mechanical agent then rewrites that input between the probe and the row call, so every row call refuses with `inputs_changed`. No inspection row can ever land, and the error points at the inputs instead of the setup. This fails closed.
  - Default: the workflow throws before any agent runs when `spec` or a `design` entry normalizes to the report path.
- **K-6 · R-GATE-02 and R-GATE-05.** The spec does not say whether the stamp comes before or after the hash. Suppose it comes after, and stamping faults because an input vanished between the two. Then "`input_stamp` null exactly when `input_hash` is" and "`input_hash` null only before hashing" cannot both hold for that run.
  - Default: the driver reads each input's two change times in the same pass as its bytes, before them. A fault there counts as a fault before hashing (`inputs: []`, both values null).
- **K-7 · J-4's default (the `verdict:` line).** The driver refuses only a first line that reads `verdict: ` plus the other status. So a report with that line dropped, plus a flipped `--status`, still lands a row. "Followed by the other status" also leaves open whether trailing text counts. The sixth report's default refused any `--status` that differs from the line.
  - Default: in inspection mode the driver refuses with `report_unreadable` unless the report file's first line, trimmed, reads exactly `verdict: <--status>`. Tests and direct calls write that line too.

## Confirmed

- Item 1: each of E-GATE-01…06 appears on an `Elements:` line (01 → R-GATE-01/05/10/12; 02 → 03/05/06/11; 03 → 02/06/10/13; 04 → 04/08; 05 → 07; 06 → 09/12). `spec_check.py` on scratch copies gave exit 0, 13 requirements, 6 elements defined and cited, 0 findings.
- Item 2: 13 ids, each with exactly one `Pass/fail:` line. The new R-GATE-02 steps tell a stamp build from a hash-only build (the same-bytes copy back) and from a stamp-only build (sixty-four `0`s).
- Item 3: 10 non-goals and 39 open questions, each with a `Default:`.
- Item 4: the rules state behavior you can observe. The stamp has an exact value a test can compute.
- Item 5: every requirement has a test. The one place where a rule and its design say different things (K-4) has a default that settles it.
- Item 6: `agnostic_check.py` on copies of the spec and the design gave exit 0, 26 entries, 0 hits. The only names in them: models (`opus`, `fable`), tools and file names.
- J-2…J-9 each landed as an open question with the sixth report's default (J-4 in a narrower form, see K-7). Each default that widens a requirement has a pointer from that requirement: R-GATE-01 → N-9, J-2; R-GATE-07 → N-7, N-2/J-6, J-4; R-GATE-09 → N-1, J-4, N-2, N-5; R-GATE-13 → N-3, N-4, J-8.
- The shared pin line rule still matches R-DASH-03 word for word (19 lines, diffed).
- `ledger.py` matches the "as built" claims R-GATE-13 relies on: `rebuild` stamps its own clock on a falsy `at`, it replays explicit ids (so a duplicate id fails), and `Ledger()` cannot open an index file that holds no database.

## Next steps

| Step | Risk (U×I×D×T) | Who |
|---|---|---|
| Log K-1…K-7 with the defaults above, or fix them | 1 = U1 (each checked on scratch or against quoted text) × I1 (spec text only) × D1 (`spec_check.py` and the next inspection catch a slip) × T1 (git revert) | spec author |
| Next box: truth round 4 on revision 7, then build the driver and workflow to match it | 1 = U1 (PIPELINE.md step 7 names this order) × I1 (worktree only) × D1 (locked tests turn red on a slip) × T1 (git revert) | pipeline workflow |

Nothing blocking you now: 7 open items, all non-blocking, all with the spec author.
