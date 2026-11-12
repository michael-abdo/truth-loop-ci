**Verdict: fail.** Item 2 (precise predicates) fails, and so does item 5 (no contradictions). Item 4 slips on one Pass/fail line (finding 9). Items 1, 3 and 6 hold. Findings run most severe first. Paths start at the plugin root. I changed no file.

- **1. R-GATE-13 × E-GATE-03: the in-step test compares ids only, so resume can give a false skip (items 2, 5).**
  - Fails: E-GATE-03 lets a resume answer count only while the index "holds the same rows as the committed record". R-GATE-13 checks only that each kind's ids match. The gitignored `ledger.db` survives `git checkout`. Two branches that each added rows to one shared record end up with the same ids but different content.
    - Example: on branch B the index can hold branch A's `spec-inspection` pass (id 5) on the same bytes where B's record holds a fail (id 5). R-GATE-13 calls that "in step", resume answers `skip: true`, and the inspector never runs. The I2 gate fails open.
    - The same gap lets an `item_close` that only the index holds hide a finding the record keeps open. So the open question's "never a false skip" fails too.
  - Fix: define "in step" as: replaying the record the way `ledger.py rebuild` does (with `item_close` lines applied) gives exactly the index's rows, every column equal, kind by kind. Keep the `duplicate <kind> id <n>` detail.
    - Pass/fail: record a pass. In `ledger.jsonl`, change that gate line's `status` to `fail` (same id). Rerun the same stage on the same bytes. Expect `ledger_stale`, no checker, no row. Under today's text the driver answers `"skipped": true`.

- **2. R-GATE-03 × R-GATE-04 (and E-GATE-02 × E-GATE-04): two rules for one report (item 5).**
  - Fails: R-GATE-03 covers every outcome, "a timeout, a failure to start" included. It says the report holds the stdout part, then the stderr part, "and nothing else is added or removed". R-GATE-04 puts `TIMEOUT after <n>s` in front of that text, and makes a failed start read `CANNOT START: <reason>`. Both can't hold. The design repeats the clash: "nothing else is added" (E-GATE-02) vs "the reason in the report" (E-GATE-04).
  - Fix: scope R-GATE-03's rule to a checker that ran and exited. Say that R-GATE-04 alone sets the report for a timeout (one prefix line, then the R-GATE-03 rule on the partial output) and for a failed start. Amend E-GATE-02 to match.

- **3. R-GATE-05: a fault after the checker started has no single answer (items 2, 5).**
  - Fails: `internal_error` covers "any other fault between argument parsing and the row's append". That includes an append that fails after the child ran (a locked db, a full disk).
    - That run started a child, so `checker` must hold the R-GATE-04 object. It also ends in a refusal, so `checker` must read `null`.
    - Token 5's words ("cannot be ... written") fit the same failed append, yet "Tokens 1 to 6 stop the run before any checker starts".
    - So the spec fixes neither the token nor `checker` for this case.
  - Fix: give a fault after the child started one token (`internal_error`, or name token 5). Keep the R-GATE-04 `checker` object in that answer. Limit `checker: null` to refusals that happen before any child starts.
    - Pass/fail: in a scratch copy, make `ledger.py`'s gate write raise. Expect exit 2, `checker.exit` filled, no row.

- **4. R-GATE-12 × R-DASH-03: wrong checker codes, and a pin outside the repo can pass without its record (item 5).**
  - Fails: R-GATE-12 says that whenever a reading adds no file, the checker "reports `PULL_UNPINNED` or `PULL_MISSING` itself". R-DASH-03 gives `PULL_PIN_DUPLICATE` for two pin lines and `PULL_PIN_MALFORMED` for a malformed one.
    - R-DASH-03 also has no repo boundary and no control-character rule. So for `outside`, and for a control character in `<path>`, the checker can find the file, match the hash and pass. The row then holds the spec alone, not the `--input <spec> --input <record>` shape R-DASH-09 sets.
    - R-GATE-12 also says its line rule "is also R-DASH-03's", while its own open question names the control-character difference.
  - Fix: name the code per row:
    - unpinned → `PULL_UNPINNED`
    - multiple → `PULL_PIN_DUPLICATE`
    - malformed → `PULL_PIN_MALFORMED`
    - missing and unreadable → `PULL_MISSING`
    - Then drop the control-character clause, or add it to R-DASH-03 in the same commit.
    - For `outside`, add a repo-boundary finding to R-DASH-03. Or add an open question with a default that says such a row can pass without its record.

- **5. R-GATE-09: "exactly as many rows" breaks on a void call the spec itself expects (items 2, 5).**
  - Fails: the rule says "a run adds exactly as many ledger rows as it returns phase entries with a `row_id`". A relay that "answers nothing" counts as void. Its likeliest cause comes after the driver added its row (the agent dies or times out on a long checker).
    - That run adds a row but returns no `row_id` for it. The workflow never reads the ledger (I-4), and the open question keeps trusting the relay, so nothing fixes the count.
    - The spec also never says what a void or `no_verdict` entry holds in `row_id`, `status` and `skipped`.
  - Fix: scope the count to runs with no void call. Say a void or `no_verdict` entry reads `row_id: null, status: null, skipped: false`. Add an open question with a default for a void call after an append (for example: `ledger.py log` shows the extra row, and the next run's resume reads it).

- **6. R-GATE-09 × E-GATE-01/E-GATE-02: the formula probe switches a gate off with no driver call and no record (item 5, spec vs design).**
  - Fails: with `dashboard: false`, the run goes on when a relayed, parsed field reads `no_formulas` (an exit-2 answer). Every driver call gets a `process_exit` cross-check; this relay gets none, and it leaves no ledger row.
    - E-GATE-01 keeps gate logic out of the workflow. E-GATE-02 keeps decisions off parsed output. The open question trusts relays because "`ledger.py log` is the record".
    - Here the record shows nothing, so one wrongly relayed answer can drop the formula gate without a trace.
  - Fix: route the probe through the driver, so an exit code decides and a row shows why `dashboard-match` did not run (for example, a stage whose checker exits 0 only when the spec holds no live `Formula:` line). At the least, apply the void rule (`process_exit` must equal the JSON `exit`, 2) and add an open question with a default.

- **7. R-GATE-12: the inert-line rule leaves four cases open (item 2).**
  - Fails: the text doesn't settle these cases:
    - (a) the line that opens a comment ("every line after it" leaves that line live);
    - (b) a fence marker inside a comment ("each marker flips");
    - (c) `<!--` on a fenced line, or on a comment's closing line;
    - (d) an unclosed fence ("between two fence markers" vs "the fenced state").
  - The driver and `dashboard_match.py` chose the same answer in each case, and the literal text gives a different one:
    - `> pull: pulls/a.json sha256:<hex> <!-- todo` reads `malformed` by the text, but unpinned in both tools.
    - Five lines (`<!--`, a fence line, `-->`, a pin line, a fence line) read `unpinned` by the text (line 2 flips the fence), but `added: true` in both tools.
  - Fix: write the scan as one ordered rule per line, matching both tools:
    - in a comment → inert; the comment ends on the first line that holds `-->`, and that line opens nothing new;
    - else a fence marker → inert, and it flips the fence;
    - else inside a fence → inert (an unclosed fence runs to the end of the file);
    - else a line whose last `<!--` has no `-->` after it → inert, and it opens a comment;
    - else live.
    - Change R-DASH-03 in the same commit. Its chain through R-DASH-02 ends at "as in `spec_check.py`", and that scan skips fences only.

- **8. R-GATE-03: "each byte that does not decode" doesn't match UTF-8 replacement (item 2).**
  - Fails: standard replacement (Unicode's "maximal subpart" practice, which Python's `errors="replace"` follows) gives one U+FFFD per bad sequence, not one per byte. `b'\xe2\x82A'` decodes to U+FFFD then `A`, not two U+FFFD (checked). So for such output the spec fixes neither the report text nor `report_bytes` (4 vs 7).
    - Also, "a replaced byte is stored as three bytes" holds for the db only. The committed jsonl writes U+FFFD as the six-byte escape `�`.
  - Fix: write "one U+FFFD per maximal ill-formed subsequence", and "UTF-8-encoded as three bytes". The `\xff` example stays right, since each `\xff` counts as its own bad sequence.

- **9. R-GATE-05 Pass/fail: the catch-all check tests a call no rule requires (items 4, 5).**
  - Fails: the check makes `ledger.py`'s `resume` raise. R-GATE-02 asks only for "the same answer" as `ledger.py resume`.
    - D8 (one subprocess call site, so no `ledger.py resume` child) appears only in an open question and in the audit doc. The preamble's list of adopted decisions leaves it out.
    - A driver that gets the same answer another way meets R-GATE-02 but fails this check.
  - Fix: state D8 as a rule: the checker runs as the driver's only child, and the resume answer comes from `ledger.py`'s own resume code inside the driver's process. Add D8 to the preamble's list. Or inject the fault on the write path, which R-GATE-06 does require (this merges with finding 3's Pass/fail).

- **10. R-GATE-05 × R-GATE-13: token 5 overlaps token 6, and hashing has no place in the order (item 2).**
  - Fails: token 5 (files that "cannot be ... read") gets checked first. An index file that holds no database "cannot be read" as one, which R-GATE-13 assigns to `ledger_stale`.
    - The spec also never places input hashing among the probes, so the build decides whether a `same_model` or `report_unreadable` answer carries filled `inputs`.
  - Fix: limit token 5 to file-system access (a missing permission, a folder where a file belongs, a folder the driver can't create). Say the inputs get hashed right after tokens 1-2 and the pin readings.

- **11. R-GATE-04: no `checker.exit` for a signal death (item 2).**
  - Fails: R-GATE-03 counts a signal death as `fail`, but R-GATE-04 sets `checker.exit: null` only for a timeout and a failed start. A raw negative code, `null` and 128+n all fit the text.
  - Fix: pick one and state it.

- **12. R-GATE-01 (j): the wording takes in `same_model` (item 5).**
  - Fails: "a model name R-GATE-07 refuses" also covers R-GATE-07's `same_model` refusal. R-GATE-07 and token 3 make that a JSON refusal on stdout, not a usage refusal.
  - Fix: "a model name that comes out empty after trimming or holds a line break (R-GATE-07)".

- **13. R-GATE-09: open values in the call lines and the return (item 2).**
  - Fails:
    - (a) the three driver call lines leave out `--repo <repo> --slug <slug>`, which R-GATE-01 (c) requires;
    - (b) `design[]` must hold an entry, but the throw list names only a missing arg;
    - (c) the spec doesn't say whether phases after `stopped_at` appear in `phases`, or with what `status`;
    - (d) "a model other than `author_model`" doesn't name `inspector_model`;
    - (e) "recorded as skipped" can read as a ledger write.
  - Fix: add the two flags, throw on an empty `design`, state what `phases` lists after a stop, name `inspector_model`, and write "the phase entry reads `skipped: true`".

- **14. R-GATE-07, R-GATE-10, R-GATE-12: undefined terms (item 2).**
  - Fails:
    - "whitespace" and "line break" (R-GATE-07) and "blank" (R-GATE-12) name no character set.
    - The workflow trims and case-folds in JS, the driver in Python, and the two differ. Python's `strip()` keeps U+FEFF, which JS `trim()` drops. `casefold()` maps `ß` to `ss`; `toLowerCase()` keeps `ß`. I checked the Python side. Each mismatch fails closed, but the spec still leaves the rule open.
    - R-GATE-10's "the same file named twice counts once" clashes with a symlink stored under its own name (one file, two names).
    - R-GATE-10 doesn't say whether `<repo>`, in the normalization and in "resolved target lies outside it", means `--repo` as typed or with links resolved. That matters when a temp folder sits behind a symlink.
  - Fix: define each set (for example: "blank" = space or tab; "line break" = `\n` or `\r`; whitespace = the set the workflow uses). Write "the same normalized name", and "against `--repo` with links resolved".

- **Minor (no checklist item):** the preamble says each requirement names the findings it closes, but F-12 and F-13 have no `(F-n)` tag in any requirement. Their fixes did land, in the R-GATE-10 and R-GATE-09 Pass/fail lines.

- **Confirmed:**
  - Item 1: each of E-GATE-01...06 reaches a requirement whose `Elements:` line names it. `spec_check.py --spec docs/specs/gate-phase-spec.md --design docs/design/gate-phase-design.md` exits 0: 13 requirements, 6 elements defined, 6 cited, 0 findings.
  - Item 2, structure: 13 ids, one `Pass/fail:` line each. R-GATE-03's numbers check out: 70 000 × `\xff` gives 196 608 + 25 = 196 633 bytes and `...[truncated 4464 bytes]`.
  - Item 3: 10 non-goals; 17 open questions, each with a Default.
  - Item 4: apart from finding 9, the rules state behavior, not code.
  - Item 6: `agnostic_check.py` on copies of the spec and the design found 0 hits against 26 deny entries. The only real names: the model names `opus` and `fable`, and the plugin's own `CLAUDE.md` file name in the design.
  - Revision 3 places each F-1...F-14 answer where its preamble says (two tags missing, above). Both checker command lines in R-GATE-09 fit the real parsers: `spec_check.py` takes repeated `--design`, and `dashboard_match.py` takes `--max-age` in hours, `0` allowed.

- **Fix order:** fix 1 first (a false skip on the I2 gate). Then 2-5 (contradictions), then 6-8, then the rest.
