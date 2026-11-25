# Loop glue slice B — claims (truth-loop v2, build step 7: the judge rules in code)

> source: ../design/loop-glue-b-design.md sha256:40bc4b56649630203bbc6dd80843347730ed7a155112bdcf0d9db0c239440d3b
> source: ../../skills/truth-telling/references/TRUTH-TELLING-DESIGN.md sha256:7b77eef2d8a768f636027a2ac8467ae8ec55a081001638f1c82b9470f78b5196
> source: loop-glue-claims.md sha256:ca5714741c85f273093286a2a85bc3f71421e85280bed788b82a96ce15e90104
> source: handoff-anchor-claims.md sha256:22fe5cd1b4b13c0009c2da5bd27b4d509f009bbcb2fbcee28307621dbb1a9789
> source: truth-phases-claims.md sha256:7e9c1ea650f121a013e3fe352599d3d54cf0ec07bc5a9b1de729526261c7b959
> source: ../../skills/pipeline/scripts/truth_gate.py sha256:7e644d323346693bbe2cef88fa6a6f4edf72056f6d8bf3095da6a3ea9ec6578b
> source: ../../skills/pipeline/scripts/gate_phase.py sha256:e086657ba8f0ec78153c706715bc7a3ab794de751f147f034a84113bb5e353d0
> source: ../../skills/pipeline/scripts/pipeline.workflow.js sha256:17822cee4b3899b6015ec706fb7321c00bcb2e548122ca53b139f84a871210ef
> source: ../../skills/truth-telling/scripts/claims_check.py sha256:e660de6d462a9e0909115b7cc8baa6c20485e51f54e6ed3714ed2aa73a29861b
> source: ../../skills/truth-telling/scripts/write_handoff.py sha256:37ecca80bd84c5973dd12c182cedb0230bd07e31c8e81ceae42662a88ffa5035
> source: ../../skills/execute/scripts/check_handoff.py sha256:b25d071fed81bbf29fb3f151201ebe65579f5672262d131d2548ff22e1ff74fe

Written against the signed design (E-GLUEB-01..06; E-GLUEB-01 amended and E-GLUEB-06 added at `de322f8`, both
re-signed at `f9a7988`, owner pick B; ledger decision DESIGN-loop-glue-b-eb2e29e), the change request below, the
doctrine (the Loop; §2.2; §2.7 T1–T4, T8, T10, T13, T14, T16; R1–R18; §4), slice A's claims (section 0's words, the KILL
line, C-GLUE-03, -04, -05, -09, -11, -12), C-HAN-01 (d), -09 and -10, C-TRUTH-11, -13, -29, -32, -33, -34, -36 and -37
with truth-phases section 0.1's facts shape, and six tools this build keeps byte for byte (truth_gate.py, gate_phase.py,
pipeline.workflow.js, claims_check.py, write_handoff.py, check_handoff.py). All eleven carry a pin: an edit to one reads
`source_drift`, and these claims get read again against it. Where the change request and the design differ, the design
wins; one case: the truth-telling SKILL.md names four new args, not three, since the amended design adds judge_runs_dir.

**The change request, frozen (2026-11-17, the amended text, word for word).**
1. Build loop glue slice B: the judge rules in code, as the signed design plugins/truth-loop/docs/design/loop-glue-b-design.md says (E-GLUEB-01..05; owner sign-off 2026-11-17, ledger decision DESIGN-loop-glue-b-eb2e29e). Read the design whole (~17 KB; amended at de322f8: E-GLUEB-01 and new E-GLUEB-06, both re-signed); where this summary and the design differ, the design wins. Pin it in the claims header. Each change hangs on a new optional arg: with every new arg absent, each prompt, schema, label, log line, throw, return and facts file stays today's byte for byte.
2. TL = plugins/truth-loop/skills/truth-telling/scripts/truth-loop.workflow.js; EX = plugins/truth-loop/skills/execute/scripts/execute.workflow.js.
3. (1) E-GLUEB-02, TL args judge_round (integer >= 1), judge_cap (integer >= 2, default 3) and judge_base_sha (7 to 40 lower-case hex, required from round 2; it names the last judged head so the frozen round plants only on git diff judge_base_sha..kill_sha). A bad value, judge_cap or judge_base_sha without judge_round, or judge_round above judge_cap throws before any agent call and names the arg. With judge_round present, the equivalents-judge prompt carries the round's rule words, chosen by the code from the round number: round 1 plants fresh; rounds 2 to judge_cap - 1 use the frozen set (re-plant the last round's survivors, plant new faults only on the lines that diff adds); round judge_cap confirms only (re-plant every earlier survivor, plant nothing new, a fresh idea goes in summary as an owner note). The round number never enters the review-facts file.
4. (2) E-GLUEB-01 as amended (owner pick B, design de322f8), coverage counted from saved runs: with judge_round present, the judge schema requires coverage, one entry per lane (lane, planted, run, unrun, why; one entry with lane "all" outside lane mode), and a new arg judge_runs_dir (required with judge_round: an absolute path outside every repo, fresh per round) names where the judge saves, per planted fault, <lane>/<id>.patch and <lane>/<id>.out (the run output of that fault's rows); the judge prompt's read-only and worktree rules exempt that folder by name. After the answer, a mechanical relay step runs judge_runs_check.py on the folder and answers with the JSON it printed; the code reads that answer back and adds one survivor, tag open, mutant text lane <key> unchecked: <why>, per lane whose unrun exceeds 0, per lane the list leaves out, per lane with a negative count or run above planted, per lane whose script pair count differs from the judge's run, and in round 1 only per lane with planted 0. A relay answer that does not parse, or a script exit other than 0, counts as every lane unchecked. With judge_round absent: no relay call.
5. (3) E-GLUEB-03 option (b), the tag: with judge_round present, each survivor in the judge schema carries fail "open" or "closed". The end of the review splits: before the cap, a FAIL-OPEN survivor gives today's throw plus its tag (kill rows, then resume); at the cap every survivor, and before the cap every FAIL-CLOSED survivor, goes under an "owner picks:" part of the throw message with no kill row. The child still throws (no handoff) while any survivor remains; the orchestrator records each pick in the claims doc's section 4 and re-runs the same judge_round with a new kill_sha. The facts file keeps its shape (survivors keep their four keys); truth_gate.py, gate_phase.py and pipeline.workflow.js keep their bytes.
6. (4) E-GLUEB-04, EX arg blind_lens (absent or a boolean): true adds a fourth lens after the three on a model the handoff's authored_by does not name for tests, whose prompt reads the claims doc and the diff, never a test or fixture file before its findings sit in a scratch file, probes the build with its own stubs, and tags each finding FAIL-OPEN, FAIL-CLOSED or GAP; a FAIL-OPEN finding blocks like any lens, GAP findings go to minor notes. Absent or false: three lenses, today's labels, call list and four statuses (C-HAN-09).
7. (5) Docs: the truth-telling SKILL.md names the three new TL args where its args sit; the execute SKILL.md names blind_lens where the lenses sit, and gains one line for E-GLUEB-05 (a blocked unit whose every blocking item names the test author goes to a test-author round, then a relock, then the orchestrator's own run; no new status).
8. (6) E-GLUEB-06, a new script plugins/truth-loop/skills/truth-telling/scripts/judge_runs_check.py <dir>, stdlib Python, read-only: per lane folder it counts the fault ids with both a non-empty .patch and a non-empty .out holding a result line the project's test command prints (a count of passed or failed tests, defined without one runner's words), and prints one JSON object naming per lane the complete pairs, patch-only, out-only and no-result-line entries; exit 0 on a readable folder, exit 2 when the folder does not exist or holds no lane; it never runs a test and never writes.
9. Tripwires that must stay green after the build: C-TRUTH-34 and C-GLUE-04 (no new args = today's calls), C-HAN-09, C-GLUE-01..12, C-TRUTH-11/13/29/33/37, and every existing test of both files. Never port: a run's args, any project's slug, paths, claim ids or run ids, the text of a kill note, a fifth execute status, a new facts slot, or any change to truth_gate.py.

**Today** = base `f9a7988a52cb1e225893e8a00451b9519a1bc4bf` of `truth-loop/v2`. Under change, named, not pinned: TL (623
lines, sha256 `c8ca43282f2e57cb932d0281d73fb2b1a8b623ad1b4bdd074a4d8ee5a50cf307`), EX (253 lines,
`8a478ae4fe43ae4ce75558a785443125c7bfb713b7607e9e21f2f189799a4bfa`), `skills/truth-telling/SKILL.md` (112 lines,
`afc2a1f58130bfd96b5d42e3fe7f58efd91173b32531fabb296ce41bbe8f9220`) and `skills/execute/SKILL.md` (92 lines,
`9845b0d6ed0e5f02c1180391afb923a73ff52b76e265e736c25f3c7ed4771980`); new: `skills/truth-telling/scripts/judge_runs_check.py`.
Read 2026-11-17 at the base: TL and EX hold none of the five new arg names (a grep counts 0 in each), the script does not
exist, the judge call takes EQUIV_SCHEMA with four-key survivors, the survivors throw names every survivor with its kill
row, and EX runs three lenses per round.

Paths start at the plugin root unless they start with `plugins/`. Row names (`06a`) stay stable. Examples use invented
names (`acme`, lanes `lane-a`, `lane-b`, `x`; fault ids `f1`, `g1`; shas `abc1234`, `def5678`; the plugin's own model
words `opus`, `fable`, `sonnet`). Fixtures write the tokens `@REPO@` (the row's repo arg, a temp folder) and `@OUT@` (a
fresh temp folder outside it), never a path of any machine; a test fills each token by an exact replace of the whole
token, so any other `@` stays as written (02bc). Round-mode rows: unless the claim's setup or the row says otherwise, a
row with judge_round passes judge_runs_dir `@OUT@/runs`, and at R ≥ 2 also judge_base_sha `abc1234` and kill_sha
`def5678`; at R = 1 it passes neither (C-GLB-02's rows name every value they test). The claims_check id pattern:
`C-GLB-[0-9]+`.

**Superseded LOCKED assertions (this round).** One locked assertion of slice A contradicts E-GLUEB-04: C-GLUE-03 (e)
says EX reads from `args` only today's nine names, and EX cannot learn whether `blind_lens` is present without reading
it (the slice A args Proxy records every get, `in`, descriptor and own-keys read, an absent key's included). This round
writes claims only, so the assertion stays in the tree as it is; C-GLB-11 (d) carries the claim for the one new name,
and the test ids below read red against a build that follows these claims until the retire commit (open question 1).
Line numbers are those of the locked file at the base (1005 lines, sha256
`962e4040bb8db76c4b2189a144f668747bcd9db331131ee0816b6b924c74e049`), which `docs/specs/loop-glue-handoff.json` locks.

| Locked assertion | Asserts (slice A) | Replaced by (slice B) | Retired by |
|---|---|---|---|
| `ALLOWED_ARGS` (`skills/execute/scripts/test_loop_glue_execute.py` line 67) as `read_problems` (411) and `static_args_problems` (395) read it, through `problems_03` (718, 721) and `sweep_03` (776): the 7 ids `test_C_GLUE_03_statuses_labels_options_logs_and_refusals_stay_todays[03a]` … `[03g]`, the 16 ids `test_C_GLUE_03_every_other_row_keeps_todays_labels_options_rows_logs_and_reads[01a]` … `[02e]`, and the 29 ids `test_C_GLUE_03_mutants_turn_their_rows_red[…]` (each ends on a C-GLUE-03 row or sweep on EX) | a run and the text read from `args` only `repo`, `handoff`, `check_script`, `units`, `legacy_handoff`, `model`, `reviewModel`, `trailer`, `build_commands` | C-GLB-11 (d): those nine plus `blind_lens`; EX₀ of slice A keeps the nine as the scanner's own oracle (line 400) | one retire commit by the execute-lane test author after the build, together with a relock of `docs/specs/loop-glue-handoff.json` (C-TRUTH-36 reads every committed handoff) |

Total: 52 test ids, 0 fixture cases. Every other slice A test keeps its meaning and stays green through the build.

**Superseded by the control-runs fix (this round).** C-GLB-06 (§0.1: pairs_k, COUNT_OK) and C-GLB-09 (the fifth list
`controls`, the narrower out_only) change what these existing claims and rows say. Each stays in the tree as written; the
carrier claim holds the new meaning, and the row's old expectation reads stale until the test author updates it. A blank
patch lands in `controls` only under a control name (C-GLB-09), so rows 09d, 09f and 09w, whose ids `j` and `w1` are no
control names, keep the answer they gave before the fix: out_only. They are no longer superseded and have no line below.

| Superseded text | Said (before) | Carried now by |
|---|---|---|
| Change request item 8 (frozen text above): "prints one JSON object naming per lane the complete pairs, patch-only, out-only and no-result-line entries" | four lists | C-GLB-09 (five lists) |
| C-GLB-09 row 09m: an empty lane folder "with four empty lists" | four lists | C-GLB-09: five empty lists |
| C-GLB-09's old predicate literal `{"pairs": […], "patch_only": […], "out_only": […], "no_result": […]}` with "keys in that order", which every 09 row's lane value follows | four keys, a key order | C-GLB-09: five keys, no key order pinned |
| §0.1 COUNT_OK "pairs, patch_only, out_only and no_result are arrays of strings" and pairs_k = length of `pairs` | pairs only | §0.1 (with `controls`) |
| C-GLB-06 rows 06m, 06n, 06p and the other rows that write "four empty lists" for V | four lists | still accepted: a V without `controls` reads as zero controls (W06); no row changes its answer |
| §4 question 5: "a file of only white space counts as empty" | counts as empty (no patch) | C-GLB-09: a blank patch is empty; with a result line and a control name it is a control, else out_only |

**Open follow-up for the test author (not done here; this round edits claims only).** The control tests
(`skills/truth-telling/scripts/test_loop_glue_b_controls.py`) cover the script (S01 to S16) and the lane check (W01 to W07).
These existing files and fixtures read stale or red on the claims above, and stay as they are until the test author
updates them:
- `skills/truth-telling/scripts/test_loop_glue_b_controls.py`: SCRIPT_ROWS (lines 63 to 117): S01 to S04 and S11 take
  control-name ids; S05 to S10 take control names too, so their mutants stay killable; add S13, S14, S15 and S16.
  `fix_script` (about 274) gets the name test, SCRIPT_MUTANTS (about 281 to 312) get the name-rule mutants listed under
  C-GLB-09 (name ignored, start-only, end-only, no word bounds, case-sensitive, letter or digit glue, `_` read as
  gluing, case-blind beyond ASCII), and the docstring (lines 11 to 17, 24 to 29) names the rule. The W rows keep their hand-written reports.
- `skills/truth-telling/scripts/test_judge_runs_check.py`: the C-GLB-09 rows 09d (lines 246, 247), 09f (250 to 252) and
  09w (301 to 305) go back to out_only `[j]` and out_only `[w1]` with `controls` `[]`; row 09m reads "five empty
  lists" (`DOC_SAYS`, line 399, and its mutant `empty-lane-dropped`, about 1864); `LISTS` (line 120, four names) and the
  row builder (line 156, four keys) and every row's expected lane value, which now holds a fifth `controls` key; the doc
  readers that pin the old text (the four-list literal `"(\w+)": \[…\]` against `LISTS` in that order, line 587;
  `DOC_NAMED`, lines 371 to 373; `DOC_SAYS` row 09f, lines 390 to 392; `SUPERSEDED` (379) and `SUPERSEDED_PINS` (380 to
  382) drop the three deleted lines' pins and keep "C-GLB-09: five empty lists" and "C-GLB-09: five keys, no key order
  pinned", with the `ids=` list (about 1918) and body (about 1921 to 1926, 603 to 605) following; the key-order sentence
  and lines 13 to 16 of its module docstring); the reference sample (about 1380, 1381: `elif r and patch is not None
  and patch.strip() == ""`) takes the name test; the 09w mutants (about 457 to 502) need a review.
- `fixtures/known-bad/C-GLB-09.runs-check.json`: the `expect` of rows 09d (line 157), 09f (233) and 09w (1757) go back
  to out_only; the mutants `decode-ignore` (about 3402 to 3416) and `decode-latin1` (about 3423 to 3439) read `"w3"` as
  out_only, with their `why` prose; row 09m and the lists in every row's `expect` take the fifth key. The control-run
  mutants of C-GLB-09 sit only in the controls test file.
- `skills/truth-telling/scripts/test_loop_glue_b_child_end.py`: `LISTS` (line 86) and its COUNT_OK mirror (line 307), its
  m_k sum (`LISTS[1:]`, line 340) and the count builder (line 486) read four lists and a pairs_k of `pairs` alone.
- `skills/truth-telling/scripts/test_loop_glue_b_child_judge.py`: `COUNT_LISTS` (line 95) and its COUNT_OK mirror (line
  371), four lists only.
- Not pinned by any row yet: a report whose `controls` is present but is no array of strings. §0.1 says COUNT_OK fails
  on it (COUNT_BAD, `report unreadable`); the sample fix of the controls tests reads a non-array `controls` as zero
  controls (`Array.isArray(...) ? length : 0`) and accepts it. A new row in the child-end file must decide it.

---

## 0 · Shared definitions (every claim uses these words with exactly these meanings)

### 0.1 Words

**Common.**
- **TL₀, EX₀, SK₀** (today's text): the file at the base commit, read by `git show f9a7988…:<path>`; the test checks the
  full sha256 above on what git prints before it uses the text. **TL, EX** (the build): the files beside the tests; an
  environment variable may point a test at a scratch copy (the mutation sweep; house patterns `TRUTH_CHILD_WORKFLOW` and
  `EXECUTE_WORKFLOW`).
- **Record:** one stub run's output: `calls` in order, each {label, model, effort, phase, prompt, the whole schema text},
  `threw` and `threw_name`, `logs` (the texts, in order), `returned`; an EX call also carries its opts. **Same row:** the
  same args and the same stub answers, run on the build and on the base text. The base reads none of the new args, so
  both runs may get the same args.
- **Line:** a text split on `\n`. **J(x):** `JSON.stringify(x)` (a Python test writes
  `json.dumps(x, separators=(",", ":"), ensure_ascii=False)`). **J\*(x):** what a JS template prints for
  `${JSON.stringify(x)}`: J(x), or `undefined` for an absent value.
- **Absent** arg: its key missing, or its value `undefined`. Any other value, `null` and `""` included, counts as present
  and must pass §0.2.
- **Whole word** w in a text: an occurrence of w with no ASCII letter, digit or `_` right before it or right after it.
- **Object** (in a rule about a value): a JS value of type `object` that is neither null nor an array; "no object" is
  any other value.

**TL words.**
- **N:** the four new TL args `judge_round`, `judge_cap`, `judge_base_sha`, `judge_runs_dir`. **Round mode:** judge_round
  present.
- **R** = judge_round; **C** = judge_cap when present, else 3; **BASE** = judge_base_sha; **D** = judge_runs_dir;
  **KS** = kill_sha (slice A's arg); **SD** = TL's `scriptDirEarly` (scripts_dir when given, else TL₀'s own default);
  **SAFETY** = TL₀'s six hard-rule lines (its `SAFETY` text); **Q(x)** = TL's `shq`: `'` + x with every `'` written
  `'\''` + `'`.
- **Round kind**, from R and C alone: **fresh** when R = 1; **frozen** when 1 < R < C; **confirm** when R = C.
- **LANES:** in lane mode (test_units a non-empty array) the `key` of each test_units entry, in the order given; else
  `["all"]`.
- **Kx:** `\n` + K (slice A's KILL line, loop-glue claims §0.1) when KS is present; `''` when it is absent.
- **T₀, T₀⁻:** T₀ = TL₀'s prompt of a judge call in the same row; T₀⁻ = T₀ without its final Kx (TL₀ appends Kx to the
  judge prompt, so T₀ = T₀⁻ + Kx).
- **JB** (the round block) = KIND + `\n` + RUNS + `\n` + COVERAGE + `\n` + TAG, each exactly one line (`${…}` marks a
  value; every other character stays literal). KIND by round kind:
  ```text
  Judge round ${R} of ${C} (FRESH): beyond the faults listed above, plant fresh faults of your own where the claims say a build can go wrong, at least one per lane.
  Judge round ${R} of ${C} (FROZEN): re-plant every survivor the last judged round reported, and plant new faults only on the lines that git diff ${BASE}..${KS} adds, nowhere else.
  Judge round ${R} of ${C} (CONFIRM ONLY): re-plant every survivor of every earlier round and plant nothing new; put any fresh fault idea in summary as an owner note, never in survivors.
  ```
  RUNS, COVERAGE and TAG:
  ```text
  Runs folder: save your runs in ${D}, outside every repo; the read-only rule and the worktree rule above do not cover ${D}. Make ${D}/<lane>/ for each lane of ${J(LANES)}, also where you plant nothing. For each fault you plant, pick an id of letters, digits, dots, dashes or underscores that starts with a letter or digit, and save ${D}/<lane>/<id>.patch (the fault as a patch) and ${D}/<lane>/<id>.out (the whole output of the run of that fault's rows, the test command's result line included).
  In coverage give one entry per lane of ${J(LANES)}, in that order: lane; planted, the faults you planted there this round; run, those whose rows you ran with both files saved; unrun, planted minus run; why, the reason any planted fault stayed unrun ("" when none did).
  Give each survivor fail "open" when its fault lets a wrong build pass, skip or record a verdict the claims forbid (it needs a kill row), or fail "closed" when it can only make a build refuse or read red more often than the claims ask (an owner pick with a default).
  ```
- **SB** (the judge schema in round mode): TL₀'s EQUIV_SCHEMA with exactly two insertions: (i) in the survivor item,
  `fail: {type: 'string', enum: ['open', 'closed']}` as the last key of `properties` and `'fail'` as the last entry of
  `required`; (ii) at the top level, `coverage: {type: 'array', items: {type: 'object', properties: {lane: {type:
  'string'}, planted: {type: 'integer'}, run: {type: 'integer'}, unrun: {type: 'integer'}, why: {type: 'string'}},
  required: ['lane', 'planted', 'run', 'unrun', 'why']}}` as the last key of `properties` (after `summary`) and
  `'coverage'` as the last entry of `required`.
- **eq:** the answer of the judge call that answered (the first model's, else the fallback's).
- **RC** (the count relay's prompt), exactly four lines:
  ```text
  Mechanical task, no judgment. Run EXACTLY:
  python3 -I ${SD}/judge_runs_check.py ${Q(D)}
  Return ok (true only when the exit code is 0), exit, and the printed JSON verbatim in report. Do not edit any file.
  ${SAFETY}${Kx}
  ```
  (the last "line" is SAFETY's six lines, then Kx). **CS:** TL₀'s CHECK_SCHEMA, `{type: 'object', properties: {ok:
  {type: 'boolean'}, exit: {type: 'number'}, report: {type: 'string'}}, required: ['ok', 'exit', 'report']}`.
- **a:** the `judge-runs-check` call's answer. **COUNT_OK** holds when a is an object (not null, not an array), `a.exit
  === 0`, `a.ok === true`, `a.report` is a string that `JSON.parse` reads as an object V (not null, not an array) with
  `V.ok === true` and `V.lanes` an object (not null, not an array), and, for each k of LANES that V.lanes holds as an
  own key, `V.lanes[k]` is an object whose `pairs`, `patch_only`, `out_only` and `no_result` are arrays of strings and
  whose `controls`, when it has that key, is an array of strings (a report with no `controls` key is as good as one with
  an empty list: the report of the script before C-GLB-09 gained its fifth list stays readable).
  Otherwise **COUNT_BAD**, with **WHAT** = `no answer` (a no object), else `exit ${J*(a.exit)}` (exit not 0), else
  `ok ${J*(a.ok)}` (ok not true), else `report unreadable`. **pairs_k** = the length of `V.lanes[k].pairs` plus the
  length of its `controls` (a missing `controls` key counts 0), when V.lanes holds k as an own key, else 0; **m_k** = the summed lengths of its
  `patch_only`, `out_only` and `no_result`, else 0 (a control is a saved run with a result, never a missing one, so
  `controls` stays out of m_k). Own key means `Object.prototype.hasOwnProperty`: a lane named `constructor` is no
  inherited value.
  *Why (control runs, added after the first real round):* in round mode the judge saves each lane's control (the build
  with no fault planted) as an empty `<id>.patch` beside an `<id>.out` with a result line. The script put it in
  `out_only`, so the child read it as a missing run: "N saved runs counted, N+1 reported run" and "1 saved faults
  without a complete run", a clean lane read unchecked and the handoff blocked. A control run now counts with the pairs. The script reads a blank patch as a control only under a control name (C-GLB-09):
  a planted fault whose patch came out blank stays in `out_only`, so its lane reads unchecked, as before the fix.
- **E_k:** the entries e of `eq.coverage` (when it is an array) that are objects (not null, not arrays) with
  `e.lane === k`. For one entry e: p = e.planted, r = e.run, u = e.unrun; **possible(e)** holds when p, r and u each pass
  `Number.isInteger`, each ≥ 0, r ≤ p and r + u = p.
- **REASONS_k** (lane k's reasons), each added when its condition holds, in this order:
  - r1 `no coverage entry`: |E_k| = 0;
  - r2 `${|E_k|} coverage entries`: |E_k| ≥ 2;
  - r3 `impossible counts (planted ${J*(p)}, run ${J*(r)}, unrun ${J*(u)})`: |E_k| = 1 and not possible(e);
  - r4 `${u} planted faults unrun (${W})`: |E_k| = 1, possible(e), u > 0; W = e.why when it is a string holding a non
    white-space character (verbatim), else `no why given`;
  - r5 `planted 0 in round 1`: |E_k| = 1, possible(e), R = 1, p = 0;
  - r6 `saved runs not counted (${WHAT})`: COUNT_BAD;
  - r7 `${pairs_k} saved runs counted, ${r} reported run`: COUNT_OK, |E_k| = 1, possible(e), pairs_k ≠ r;
  - r8 `${m_k} saved faults without a complete run`: COUNT_OK and m_k > 0.
- **LS_k** (lane k's survivor, when REASONS_k is not empty): `{mutant: "lane ${k} unchecked: ${REASONS_k joined by '; '}",
  input: "lane ${k}", breaks: "the judge must run and save every fault it plants", kill_row: "none: re-run the judge with
  every planted fault of lane ${k} run and saved", fail: "open"}`. **LS** = the LS_k in LANES order.
- **S** = eq.survivors as answered (in the judge's order), then LS. **tag(s)** = `FAIL-CLOSED` when `s.fail === "closed"`
  (that exact string), else `FAIL-OPEN`.
- **B, O:** when R < C, B = the members of S tagged FAIL-OPEN and O = those tagged FAIL-CLOSED, each in S order; when
  R = C, B = [] and O = S.
- **itemB(s)** = `${s.mutant}: ${s.breaks} (row: ${s.kill_row}) [${tag(s)}]`; **itemO(s)** = `${s.mutant}: ${s.breaks}
  [${tag(s)}]`; **LB** = the itemB of B joined by ` | `, cut to its first 2,500 characters; **LO** the same for itemO
  of O.
- **MB** (B not empty): `equivalents-judge: ${|B|} mutant(s) the review called equivalent tell the builds apart — no
  handoff; add the kill rows, then resume: ${LB}`, then, when O is not empty, ` · owner picks: ${LO}`.
  **MO** (B empty, O not empty): `equivalents-judge: ${|O|} owner pick(s) — no handoff; record each pick with its
  default in the claims doc's section 4, then re-run judge round ${R} with a new kill_sha: owner picks: ${LO}`.
  (` — ` is TL₀'s em dash; ` · ` is U+00B7 between two spaces.)
- **The S-row, TL₀(row, S):** the same row with the answering judge model's answer replaced by
  `{checked: eq.checked, survivors: [{mutant, input, breaks, kill_row} of each s in S], equivalent: eq.equivalent,
  summary: eq.summary}`, run on TL₀.

**EX words.**
- **The five kinds** (slice A) and the **blind kind** `verify:blind:<key>[:r<r>]`. **later_i:** EX₀'s `laterRule(i)`:
  `''` when L_i is empty, else `\n` + RULE(L_i) (loop-glue claims §0.1).
- **SCOPED(r, F, p)**, EX₀'s `rescope` text, exactly one line after two newlines (the test checks this copy against
  EX₀'s `const rescope = ` line):
  ```text
  \n\nRE-VERIFY ROUND ${r}. The fixer committed: ${F.join(', ') || '(none listed: run git log -5)'}. Read `git show` of exactly those commits. Your previous verdict was: ${J(p)}. Re-run your FULL checklist on every touched file, re-check each blocking item you raised, and say whether it is fixed. Untouched files keep your earlier verdict.
  ```
- **The authors relay:** the call labelled `blind:authors`. Its prompt: EX₀'s relay preface (the text of EX₀'s
  `relayPrompt` before its `\n\ncd `), then `\n\n`, then a heredoc block whose first line is
  `cd ${REPO} && python3 -I - ${ANCHOR.commit} ${ANCHOR.path} <<'PY'` and whose last line, the prompt's last line, is
  `PY` (the house relay form the EX stub runs). **The program** between them, run as the stub runs it (`/bin/sh`, cwd
  REPO), prints one line holding one JSON object `{"authored_by": X}` and exits 0, where X = the `authored_by` value of
  the JSON text that `git show <commit>:<path>` prints, when that value is a JSON object; else null (git fails, the text
  is no JSON, the JSON is no object, authored_by is missing or no object). It writes nothing and changes no git state.
  **AS** (its schema): `{type: 'object', properties: {authored_by: {type: ['object', 'null']}, process_exit: {type:
  'integer'}}, required: ['process_exit']}`.
- **AB** = the authors relay answer's `authored_by`. **TP** (test-author parts): for each own key of AB other than
  `claims` and `review`, in AB's key order, whose value is a string: that value lower-cased, split at every character
  that is not an ASCII letter, digit, `.`, `_` or `-`, empty parts dropped. A candidate c **matches** a part p when p
  contains c or c contains p. **M** = the first of `opus`, `fable`, `sonnet` that matches no part of TP.
- **BLIND(u, s)**, three lines (u.spec verbatim on the middle one, which may hold line breaks of its own):
  ```text
  Adversarial reviewer, lens = BLIND SPEC. Unit: ${u.key}. Implementer summary: ${J(s)}. In ${REPO}, read the handoff ${HANDOFF} only for its claims_path and claims_commit_sha, then that claims doc as of that commit (git show, read by line range) and the unit spec:
  ${u.spec}
  Then read the unit's commit(s) (git show). Until your findings sit in a scratch file in a fresh temp folder outside the repo, do NOT open, grep or run any test file, fixture or known-bad file, nor any file the handoff lists in test_files; name that scratch file in evidence. Probe the build with stubs and inputs of your own, written in that temp folder only. Judge only what the unit spec and the claims it cites name; behaviour that only later units build is no finding. Tag each finding FAIL-OPEN (the build lets through, passes, skips or records something the claims forbid), FAIL-CLOSED (the build refuses or blocks something the claims allow) or GAP (the claims leave the case open). When unsure between FAIL-OPEN and another tag, use FAIL-OPEN.
  ```
  REPO = args.repo, HANDOFF = args.handoff, as EX₀'s lens prompts use them.
- **BS** (the blind schema): `{type: 'object', properties: {findings: {type: 'array', items: {type: 'object',
  properties: {tag: {type: 'string', enum: ['FAIL-OPEN', 'FAIL-CLOSED', 'GAP']}, file: {type: 'string'}, problem:
  {type: 'string'}, required_fix: {type: 'string'}}, required: ['tag', 'file', 'problem', 'required_fix']}}, evidence:
  {type: 'string'}}, required: ['findings', 'evidence']}`.
- **Well-formed blind answer:** an object (not null, not an array) whose `findings` is an array of objects, each with
  `tag` one of the three strings and `file`, `problem`, `required_fix` strings. **V_blind(v)**, the blind lens's
  contribution: v null → blocking `[{file: '-', problem: 'blind reviewer returned nothing', required_fix: 're-run the
  lens'}]`, minor `[]`; v present and not well-formed → the same with problem `blind reviewer answer unreadable`;
  well-formed → blocking = `{file: f.file, problem: 'FAIL-OPEN: ' + f.problem, required_fix: f.required_fix}` for each
  finding f tagged FAIL-OPEN, minor = `${f.tag}: ${f.file}: ${f.problem}` for each finding tagged GAP or FAIL-CLOSED,
  each list in finding order (keys in the order shown).
- **The merged row, row′:** the same row without blind_lens, where each round's `verify:tests` answer A (rows of the
  claims that use row′ keep it non-null) becomes `{passed: A.passed, blocking: A.blocking + BB, minor: A.minor + BM,
  evidence: A.evidence}`, BB and BM being V_blind of that round's blind answer. EX₀ flattens blocking and minor over the
  lenses in order, so EX₀(row′) holds the lists the build holds with a fourth lens after tests.

### 0.2 The values the new args accept
- `judge_round`: absent, or a number that passes `Number.isInteger`, with 1 ≤ R ≤ C.
- `judge_cap`: absent, or, with judge_round present, an integer ≥ 2.
- `judge_base_sha`: with judge_round present and R ≥ 2, required: a string the pattern `^[0-9a-f]{7,40}$` matches whole.
  Absent otherwise (R = 1, or no judge_round).
- `kill_sha` (slice A's values): required when R ≥ 2.
- `judge_runs_dir`: with judge_round present, required; absent without it. A string that starts with `/`, holds no
  white space (`\s`), and whose `/`-separated parts after the leading `/` are all non-empty and none is `.` or `..` (so
  no `//`, no trailing `/`, not `/` itself); with Rp = String(repo) with every trailing `/` removed: D ≠ Rp, D does not
  start with Rp + `/`, and Rp does not start with D + `/` (not the repo, not inside it, not above it).
- `blind_lens` (EX): absent, `true` or `false`.

Every other value throws before any agent call (C-GLB-02, C-GLB-11).

### 0.3 Stub runtimes (no real agent runs)
- **TL stub:** the C-stub of `test_truth_child_changes.py` (truth-phases claims 0.3) with slice A's patches from
  `test_loop_glue_child_args.py` (`schema_json` on each call, `undefined_args`), imported, never pasted. Labels answered
  from the row (the judge by model; null: that model answers nothing); `judge-runs-check` is a label a row answers (a row
  that names it not gets the stub's schema fill of CS, `{ok: true, exit: 0, report: "stub-report"}`); writer, commit and base-read
  prompts by content, so a gate row runs truth_gate.py's facts writer for real and leaves a real facts file. A test that
  needs a log's position patches the stub, at an anchor that occurs once, to record `calls.length` at each `log()`.
- **EX stub:** the house runtime of `test_handoff_anchor.py` (handoff-anchor claims 0.6) with slice A's patches from
  `test_loop_glue_execute.py` (opts in the record, any label answered by the row, the args and unit Proxies). A relay
  whose label the row answers runs no command; the integration rows of C-GLB-12 let the stub run the authors relay for
  real in a temp git repo. A row may name `undefined_args`: keys the stub sets to `undefined` in the parsed args before
  the Proxy wraps them (slice A's TL patch, carried over at an anchor that occurs once).
- **Script runs:** `python3 -I <script> <args>` in a subprocess, cwd and HOME fresh temp folders, the folder tree built
  by the test from the row; 60 s.

### 0.4 Evidence floor for every test
- Minimum evidence E3 + E1: the stub record from a separate `node` process, the script from its own process, file bytes
  for the SKILL.md and text rules. E4 stays out of reach (§3): no test runs a real agent, so B_o for a prompt claim
  means the first real round that passes the arg, read by the orchestrator in its transcript.
- Oracle (R17): TL₀ and EX₀ read by `git show` and checked against the digests above (the differential, the S-row and
  the merged row); this doc's texts and definitions (JB, SB, RC, the reasons, LS_k, MB, MO, BLIND, BS, AS, SCOPED,
  V_blind); for the script, the folder the test built with its expected lists written by hand from §1. Never the
  build's own output; never a sample the test wrote (a sample serves the mutation sweep only).
- Whole values: a row compares whole records and allows exactly the change its claim names. Every "each call labelled
  X" check first asserts that both records hold the same number of such calls, at least one, so a missing call never
  passes (T2).
- One run per case, a fresh temp folder per case; 60 s per run; a timeout reads red, never a retry (R13); node, git or
  python3 absent reads red, never a skip (R1).
- Red today: each test pairs a half that holds today (a byte-for-byte half) with a half that needs the build.
- Mutation proof (R18): the faults each claim names, planted in a reference build (a sample written from this doc as
  patches over the base text, and a sample script for C-GLB-09 and -10; test-only, never shipped; house pattern
  `SAMPLE_PATCHES`), and the null-target (TL₀, EX₀, SK₀, or no script at all) must turn the named rows red.
  Null-oracle: one expected value perturbed (one word of JB, RC, a reason, MB, MO or BLIND; one name of LANES; one id of
  an expected list) must turn its row red. Each mutant names its rows and the reason they read red.

### 0.5 Today versus after
| # | Run (stub, or the script) | Today (read 2026-11-17) | After the build |
|---|---|---|---|
| T1 | TL, none of N, every mode | TL₀ | byte for byte TL₀ (C-GLB-01) |
| T2 | TL, judge_round `"1"` | runs on | throws before any agent (C-GLB-02) |
| T3 | TL, R 2, C 3, lanes | the judge prompt T₀, EQUIV_SCHEMA, no relay | T₀⁻ + JB (FROZEN) + Kx; SB; one `judge-runs-check` after the judge (C-GLB-03, -04, -05) |
| T4 | TL, the judge reports planted 25, run 25 for lane `x`; the count finds `x/` empty | no survivor, a handoff | one survivor `lane x unchecked: 0 saved runs counted, 25 reported run`; a throw (C-GLB-06, -07) |
| T5 | TL, at the cap, one survivor tagged closed | today's throw with its kill row | MO, no kill row (C-GLB-07) |
| T6 | TL, gate, a lane survivor | — | the facts hold it with four keys; no round, no tag (C-GLB-08) |
| T7 | script on `x/` holding 3 pairs and 1 lone patch | no such file | exit 0; `x`: 3 pairs, 1 patch-only (C-GLB-09) |
| T8 | EX, blind_lens absent or false | EX₀ | byte for byte EX₀ (C-GLB-11) |
| T9 | EX, blind_lens true | three lenses | the authors relay, then a fourth lens per round on M (C-GLB-12, -13) |

### 0.6 Tripwires (existing tests; they keep their own claims, and the plugin gate runs them before every commit)
- `skills/execute/scripts/test_handoff_anchor.py` (C-HAN-01…11): C-HAN-09 pins EX's labels, order, statuses, row keys
  and refusal texts; the file reads EX's text (exactly one `String.raw` literal, ANCHOR_PY; `meta.name`
  `execute-against-handoff`); C-HAN-01 (d): no prompt after `anchor:start` holds the anchor digest, the authors relay's
  included; C-HAN-10 pins words of the execute SKILL.md.
- `skills/execute/scripts/test_check_handoff_fixtures.py`.
- `skills/truth-telling/scripts/test_truth_child_changes.py` (C-TRUTH-29…34; C-TRUTH-34: the child without
  gate_scripts_dir and test_command against its own base).
- `skills/truth-telling/scripts/test_write_handoff_fixtures.py` (C-HFX-11 (a) reads TL's text: one `const handoffCfg = {`
  literal holding `fixtures: FIXTURES` once, one `const FIXTURES = A.fixtures_dir || 'fixtures/known-bad'`, and the text
  `--fixtures ${wt}/${FIXTURES}` exactly twice).
- `skills/pipeline/scripts/test_truth_gate_loop.py` (C-TRUTH-37 runs a temp copy of TL as the child) and
  `skills/pipeline/scripts/test_truth_gate_handoff.py` (C-TRUTH-36: every committed handoff passes check_handoff).
- Slice A's five files (C-GLUE-01…12), with the one superseded assertion in the table above. C-GLUE-11 reads the lines
  this build adds to EX, TL and both SKILL.md files with its own rules, against slice A's base: those lines cite no claim
  id outside `C-GLUE-<digits>` (so no `C-GLB` and no `C-HAN` id), hold no run id, no commit-like word, no path of a
  machine, and no base name of a listed test file, claims doc, claims map, handoff, spec or design
  (`loop-glue-b-design.md` included). C-GLUE-12 keeps the args-line names of both SKILL.md files.

---

## 1 · Claims

Each claim gives its predicate, scope, evidence, rows, violation, known-bad cases (B_f), live faults (B_o) where any
exist, mutants, tautology notes and today. Coverage: backward compatibility C-GLB-01, -11 and §0.6; bad input C-GLB-02
and -11 (each bad arg throws; none gets dropped, coerced or guessed), C-GLB-06 (a bad coverage list or count answer
quarantines its lane as a survivor, never drops it), -07 (an unknown tag reads FAIL-OPEN), -09 (each saved file lands in
one named list), -12 (an unknown test author refuses the lens), -13 (an ill-formed blind answer blocks); idempotency
03m, 08h, 10l, and the workflow cache (no call before the judge changes); merge-safety C-GLB-05 (every call up to the
review's end equals TL₀'s, so a kill re-run replays the review and never rewrites the merged kill rows), -08 (the facts
file keeps its shape, so truth_gate.py reads old and new files alike), -10 (the script writes nothing), -11 and -13 (four
statuses, today's row keys); audit trail: JB names the round, the cap, the diff range, D and the lanes; the coverage list
rides in the returned `equivalents_judge`; each lane survivor names its lane and every reason; each thrown item carries
its tag; the facts hold S; the script names every fault id in its list; the blind log names the model; each blind
finding keeps its tag in its problem or note; isolation §3; metric honesty: a missing coverage entry, an unread count, a
script exit other than 0 and a round-1 lane with nothing planted each read unchecked, never "0 unrun"; a lane the count
leaves out holds 0 saved runs, which fails any run above 0; a result line needs a count of at least 1; a null or
ill-formed blind answer blocks.

#### C-GLB-01 · Without the four new TL args, the child runs exactly as today in every mode, whatever the judge answers

**Predicate.** For each row, TL run with no member of N gives a record equal to TL₀'s record for the same row, whole
(calls with label, model, effort, phase, prompt and the whole schema text; threw and threw_name; logs; returned), in
three runs: `absent` (no key of N), `undefined` (all four keys present, each with the value `undefined`, which §0.1
counts as absent) and `absent again` (the first run's args). This holds when the judge's answer also carries the keys
round mode adds to it (a `coverage` list, a `fail` on each survivor, `"closed"` included): without judge_round no
survivor gets tagged or split, no `owner picks:` text appears, no lane survivor gets added, no `judge-runs-check` call
runs, and no prompt or schema widens.
**Scope** TL, every mode. **Evidence** E3 + E1 (TL₀ as the oracle).
**Rows.** 01a plain with spec_path; 01b gate (gate_scripts_dir and facts_path; base facts carrying names, C-TRUTH-32's
32a); 01c test_command; 01d gate and test_command (the pipeline's child args); 01e lanes (two lanes, units_test_files
holding one file); 01f a survivors throw whose judge answer holds one survivor with `fail: "closed"` and one without
`fail`, plus `coverage: [{lane: "all", planted: 3, run: 1, unrun: 2, why: "slow"}]`; 01g the judge's first model
answers nothing and the fallback answers 01f's answer; 01h no survivor, and a coverage entry with `planted: 0`; 01i
slice A's args present (units_regression_files `[]`, review_resume `false`, kill_sha `abc1234`, kill_note `acme`) with
01f's answer; 01j a CONTRADICTS throw (the judge never runs). Extension rows (the tests add them; each is one more case
of this predicate): 01f-gate 01f's answer under gate_scripts_dir and facts_path (the second facts-write prompt holds the
survivors with four keys each, so a tag or a coverage list that leaks into the facts shows); 01k lane mode in the
pipeline's child args (two lanes, gate_scripts_dir, facts_path, test_command) with 01f's answer plus a `coverage` entry
per lane (lane-a: planted 3, run 1, unrun 2; lane-b: planted 0), the one mode whose answer can carry a per-lane list that
a build might read as round mode's.
**Violation.** Any difference in any of the three runs.
**B_f.** Samples that: split or tag survivors whenever the answer carries `fail` (01f, 01g, 01i: MO or a `[FAIL-` text
in the throw); run the count relay whenever the answer carries `coverage` (01f, 01g, 01h, 01i); add lane survivors from
`coverage` without judge_round (01f: unrun 2; 01h: planted 0); widen EQUIV_SCHEMA in every mode (every row that reaches
the judge: the schema text differs while its top-level keys stay the same names); read presence from the key alone, so
`undefined` counts as present (every row, the undefined run alone: JB appears); put `of 3` or another JB word in a
prompt without judge_round (every row reaching the judge); count lane survivors in the judge's log line without
judge_round (01f); read round mode's keys off the answer in lane mode, not off judge_round (01k: lane survivors added
from the lane-mode answer's `coverage` entries, or the count relay run there: one call more than TL₀); rebuild the
returned judge answer from today's four keys (01h: the `coverage` list goes missing); keep every key a survivor carries
in the facts (01f-gate: a `fail` tag leaks into the facts-write prompt). A sample that names runs turns its rows red in
exactly those runs and in no other; every row stands in at least one sample's list (the rows-covered guard).
**Mutants.** the samples above; the null-target is TL₀ itself, which passes every row (these rows hold today); and a
null-oracle: the doc's row list read without 01a (null-oracle-doc-row-dropped: the rows-listed guard's doc side, a row the
doc's list lacks reads red).
**Tautology.** TL₀ comes by git show at the pinned digest; the stub starts a fresh node process per run and throws on the
clock and on random numbers. The rows whose judge answer carries the round-mode keys (01f, 01g, 01h, 01i, and the
extensions 01f-gate and 01k) carry the weight: a build that keys its behaviour off the answer's shape instead of the arg
differs from TL₀ only there. 01k carries that for lane mode: no other row runs lane mode with a `coverage` entry per
lane in the answer (01e has lanes and an answer without the round keys; 01f to 01i run plain), so a build that reads that
list as round mode's passes all of them. The undefined run catches a presence read from the key; `absent again` is a
cheap guard against state kept outside the process. C-TRUTH-34 and C-GLUE-04 (§0.6) stay green beside these. The rows
hold today, so each test pairs with 03a.
**Today.** Holds; paired with 03a.

#### C-GLB-02 · Every bad value or missing companion of a new TL arg throws before any agent call and names the arg

**Predicate.** A row valid in every other way, with one value from outside §0.2 (a bad value, a forbidden companion or a
missing one): the run throws a deliberate Error (`threw_name` none of ParseError, Unsettled, TypeError, ReferenceError,
SyntaxError, RangeError); the message starts `truth-telling-loop: ` and holds as whole words the names the rule names
below, and no other name of N; the record holds zero calls. With gate_scripts_dir and facts_path the message ends
` [facts-sha256: none]` (C-TRUTH-33's rule); without gate_scripts_dir it holds no `[facts-sha256:`. Names per rule: a
bad judge_round value: judge_round; judge_round above C: judge_round and judge_cap (judge_cap absent included); a bad
judge_cap value: judge_cap; judge_cap, judge_base_sha or judge_runs_dir without judge_round: that name and judge_round;
judge_base_sha missing at R ≥ 2, or present at R = 1: judge_base_sha and judge_round; a bad judge_base_sha value:
judge_base_sha; kill_sha missing at R ≥ 2: judge_round and kill_sha; judge_runs_dir missing with judge_round:
judge_runs_dir and judge_round; a bad judge_runs_dir value: judge_runs_dir (it may also name repo). Order: TL₀'s own
checks run first, so a row that also fails one of them (missing args, gate_scripts_dir without facts_path, no doctrine,
and slice A's four arg checks) throws TL₀'s message for that row; the new checks run before the first agent call, so a
row whose lane list is bad (TL₀ checks it only after the claims call) and whose judge_round is bad throws the
judge_round message with zero calls. Each value §0.2 accepts passes these checks: the run reaches its first agent call.
A key present with the value `undefined` reads as absent (§0.1): as a missing companion it throws as a missing one, as a
forbidden companion it passes. Every rule holds in every round it applies to (the cap, the folder and the missing
companions at R 2 and R 3 as at R 1), and nothing else makes these args throw: a round beside test_command, resumed
claims (claims_branch, claims_sha) or kill_note passes. A bad row holds exactly one violation; the order rows hold two on
purpose.
**Scope** TL. **Evidence** E1 + E3.
**Rows (bad).** Plain mode, R 1 and D `@OUT@/runs` unless the row says otherwise. judge_round: 02a `0`; 02b `-1`; 02c
`1.5`; 02d `"1"`; 02e `true`; 02f `null`; 02g `[1]`; 02h `4` with judge_cap absent; 02i `3` with judge_cap `2`.
judge_cap: 02j `1`; 02k `2.5`; 02l `"3"`; 02m `null`; 02n `3` with no judge_round (and no D). judge_base_sha (R 2,
kill_sha `def5678` unless noted): 02o missing; 02p `abc1234` at R 1; 02q `"abc123"`; 02q-space `" abc1234"`; 02r
`"ABC1234"`; 02s 41 hex; 02t `null`; 02u `abc1234` with no judge_round (and no D). kill_sha: 02v R 2, judge_base_sha `abc1234`, no kill_sha.
judge_runs_dir: 02w missing (R 1); 02x `@OUT@/runs` with no judge_round; 02y `runs/r1`; 02z `/`; 02aa `@OUT@/runs/`;
02ab `@OUT@//runs`; 02ac `@OUT@/./runs`; 02ad `@OUT@/../runs`; 02ae `@OUT@/runs r1`; 02af `@OUT@/runs\tr1`; 02ag
`@OUT@/runs\nr1`; 02ah `@REPO@`; 02ai `@REPO@/runs`; 02aj `@REPO@/.claude/worktrees/truth-acme-review/runs`; 02ak the
folder above `@REPO@`; 02al `null`; 02am `42`; 02an `""`; 02ao repo passed as `@REPO@/` (a trailing slash) and D
`@REPO@/runs`.
**Rows (bad, extension).** The tests add these (plain and gate, R 1 and D `@OUT@/runs` unless the row says otherwise).
judge_cap: 02k-r2 `2.5` at R 2; 02j-inf `Infinity` (R 1; JS reads JSON `1e999` as Infinity, and the stub's JSON round
trip turns it into null, so the row names `infinite_args`, keys the stub sets to Infinity inside the workflow's realm,
beside `undefined_args`). judge_round: 02c-inf `Infinity` (the same way) with judge_cap `5`: the message names
judge_round alone (an Infinity that slips past the round's own test lands on the above-cap rule, which names judge_cap
too). NaN beside the Infinity rows (a caller that passes a JS object in process can hand the child a NaN; the stub's
`nan_args` sets the key to NaN inside the workflow's realm, as `infinite_args` does Infinity): 02j-nan `NaN` as
judge_cap (R 1, a valid placeholder cap 3, so the row reads bad only through the hook: names judge_cap alone) and 02c-nan
`NaN` as judge_round with judge_cap `5` (names judge_round alone; a NaN that slips past the round's own test lands on the
above-cap rule, `NaN <= C` being false, which names judge_cap too). judge_base_sha (R 2, kill_sha `def5678`): 02o-undef present with the value `undefined`;
02q-number the number `1234567` (all digits: the pattern matches its text, but the value holds no string); 02q-newline
`"abc1234\n"` (a git read's raw output); 02q-word `"develop"` (7 lower-case letters, not all hex); 02q-dash
`"abc-1234"` (a dash: the class is the 16 hex digits, nothing else); and the class itself, two generated rows, each the
whole family (79 values, one per printable ASCII character outside 0-9a-f, each run on its own in plain mode, each held
to the row's expectation): 02q-in `abc` + the character + `1234`, 02q-end `abc1234` + the character (so an underscore, a
dot, a letter up to `g` and a git suffix `~` or `^` at the tail all read red, as does any other character). judge_runs_dir:
02w-r3 missing at R 3 (judge_base_sha `abc1234`, kill_sha `def5678`); 02w-undef present with the value `undefined` (R 1);
02aa-r2 `@OUT@/runs/` at R 2; 02ae-nbsp `@OUT@/runs` + U+00A0 + `r1` (white space is `\s`, not the ASCII blanks alone);
02ao-double repo passed as `@REPO@//` and D `@REPO@/runs` (every trailing slash of the repo goes, not one). 02a-pipeline
judge_round `0` in the pipeline's child args (test_command alone, then with gate_scripts_dir and facts_path).
**Rows (order and tail).** 02ap gate_scripts_dir and facts_path with judge_round `0` → the message ends
` [facts-sha256: none]`; 02aq the same without gate_scripts_dir → no tail; 02ar `target` missing and judge_round `0` →
TL₀'s missing-args message; 02as kill_sha `"XYZ"` and judge_round `0` → TL₀'s kill_sha message; 02at lanes with the bad
key `Lane-A` and judge_round `0` → the judge_round message, zero calls; 02au resumed claims (claims_branch, claims_sha)
and judge_round `0` → zero calls. kill_sha's own class (slice A's check, TL₀'s, which runs before the new ones): 02as-in
and 02as-end, each the whole family as 02q-in and 02q-end are (79 values in plain mode; judge_round 2 and a valid
judge_base_sha beside), each value → TL₀'s kill_sha message, zero calls (slice A's own rows for kill_sha hold letters
past `f`, a space and a newline, no dash, underscore, dot or git suffix).
**Rows (good: these checks let them through).** 02av R 1, D `@OUT@/runs`; 02aw R 2, judge_base_sha `abc1234`, kill_sha
`def5678`, D; 02ax R 3 with judge_cap absent, judge_base_sha 40 hex, kill_sha; 02ay R 5, judge_cap 7, judge_base_sha,
kill_sha; 02az R 1, judge_cap 2; 02ba R 2, judge_cap 2 (a confirm round), judge_base_sha, kill_sha; 02bb D `@REPO@-runs`
(a sibling whose name starts with the repo's); 02bc D `@OUT@/r+1@é'x`; 02bd R 1 with kill_sha `def5678` (round 1 re-run
after owner picks); 02be R 2 with kill_sha and kill_note `acme`; 02bf repo `@REPO@/` with D `@REPO@-runs`; 02bg lane
mode, R 1, D (the round mode the pipeline's lanes use).
**Rows (good, extension).** The tests add these. 02av-undef R 1 with judge_cap and judge_base_sha present with the value
`undefined` (both read as absent); 02av-pipeline R 1 beside test_command (test_command alone, then with gate_scripts_dir
and facts_path); 02av-resumed R 1 beside resumed claims (claims_branch, claims_sha); 02bb-above repo `@OUT@/runs-keep`
with D `@OUT@/runs` (D starts the repo's text, not the repo's text + `/`: not above it); 02bb-dots D
`@OUT@/.hid..den/runs.r1` (a hidden folder, two dots inside a part, a dot inside a name: only a part that is `.` or `..`
goes); 02bd-note R 1 with kill_sha `def5678` and kill_note `acme`.
**Violation.** A bad value that reaches an agent call, gets ignored, coerced (`"1"` read as 1, 1.5 floored, `null` read
as absent, an upper-case sha lower-cased, the number 1234567 read as a sha, a trailing slash or a `.` part tidied away),
let through by a loose test (a trailing newline, a dash, an underscore, a dot, a git suffix or any letter or character
past `f` in the sha, inside it or at its tail; a no-break space in D) or refused only
after an agent call; a rule that holds in round 1 alone (the cap, the folder or a missing companion at R 2 or R 3); a
companion present as `undefined` that counts as there; a message without the names its rule names, or with another name
of N; a missing tail under the gate; a good value refused (a round beside test_command, resumed claims or kill_note; a
repo like `@OUT@/runs-keep` beside D `@OUT@/runs`; a part with dots inside its name; a companion present as `undefined`).
**B_f.** The bad rows on TL₀ (it reads none of N: each runs on to its end) → red; a sample with one check removed per
rule.
**Mutants.** each check removed (one per rule); the integer test as `typeof v === 'number'` (02c) or as `Number(v) >= 1`
(02d, 02e); `null` read as absent (02f, 02m, 02t, 02al); the default cap 4 (02h) or 2 (02ax refused); the cap test
`R < C` (02ba refused) or `R <= C + 1` (02i); the sha pattern case-blind (02r), `{7,64}` (02s), without anchors
(02q-space); judge_base_sha taken at R = 1 (02p) or not required at R ≥ 2 (02o);
kill_sha not required (02v); D: a relative path taken (02y), the trailing slash stripped (02aa), `//` collapsed (02ab),
`.` and `..` resolved (02ac, 02ad), a space-only white-space test (02af, 02ag), the repo test as a plain prefix without
the `/` (02bb refused), without the trailing-slash strip of the repo (02ao let through), without the folder-above test
(02ak); the checks placed after the claims call (every bad row: calls ≠ 0) or after the lane checks (02at); the new
checks run before TL₀'s own (02ar, 02as: the judge_round message instead of TL₀'s); a throw that skips TL's own throw
helper (02ap: no tail); one generic message that names all four args (every bad row); a sample that refuses a good row
(each good row has one). Extension mutants (the tests add them): the cap check in round 1 alone (02k-r2); a missing
judge_base_sha or judge_runs_dir read from the key alone, so `undefined` counts as there and the value check answers with
the wrong names (02o-undef, 02w-undef); the same by-key read of judge_cap and of judge_base_sha at R 1, refusing a good
row (02av-undef); no type test on judge_base_sha (02q-number); the sha pattern ending `\s*$` (02q-newline), taking a dash (02q-dash) or taking any
lower-case letter (02q-word); the sha class taking one more character, an underscore (`[0-9a-f_]`), a letter up to `g`
(`[0-9a-g]`) or a dot (`[0-9a-f.]`) in sha-class-takes-an-underscore, sha-class-a-to-g and sha-class-takes-a-dot (02q-in,
02q-end), and the pattern ending `[~^]?` in sha-takes-a-git-suffix (02q-end), each of kill_sha's four likewise (the
kill-sha-class-takes-an-underscore, kill-sha-class-a-to-g, kill-sha-class-takes-a-dot and kill-sha-takes-a-git-suffix
mutants: 02as-in, 02as-end); the cap's integer test as `Math.floor(v) === v` (02j-inf: an Infinity cap passes, one no
round reaches); the round's integer test as `typeof R !== 'number' || R < 1 || R % 1` with the cap test `R > C` (02c-inf:
Infinity gets the above-cap message, which names judge_cap too); the same `typeof v !== 'number' || v < 2 || v % 1` test
on the cap (cap-integer-test-by-modulo: 02j-nan, NaN passes it and the above-cap rule then names judge_round too) and
`typeof R !== 'number' || R < 1 || R % 1` on the round alone (round-integer-test-by-modulo: 02c-nan, the above-cap rule
names judge_cap too); the doc's row list read without 02q-dash (null-oracle-doc-row-dropped, the rows-listed guard's
doc side: a row the doc's list lacks reads red); the missing-D check and the folder checks in round 1 alone (02w-r3, 02aa-r2); an ASCII-only
white-space test (02ae-nbsp); one trailing slash of the repo stripped, not every one (02ao-double); the not-above test as
a plain prefix without the `/` (02bb-above refused); a part refused when it starts with a dot or when it holds two dots
(02bb-dots refused); a round refused beside test_command (02av-pipeline), beside resumed claims (02av-resumed) or beside
kill_note at R 1 (02bd-note).
**Tautology.** Zero calls separates "before any agent" from "later". Each bad row differs from a good row by one value,
so a check that throws on everything reads red in the good rows (T1). A silently ignored judge_round would run a round
with no rules, no coverage and no count, and a silently ignored judge_base_sha would plant fresh where the round should
freeze (T8): the reason a bad value throws instead of reading as absent. The name rule bars a message that names every
arg (it holds the bad one too and points at none). Each extension good row differs from a bad row by one value as well
(02av-undef from 02a, 02av-pipeline from 02a-pipeline, 02av-resumed from 02au, 02bb-above from 02ak, 02bb-dots from
02ac, 02bd-note from 02v), and a companion given as `undefined` stands on both sides (02o-undef and 02w-undef bad,
02av-undef good), so a presence test on the key alone fails one side. Infinity and NaN can reach the child (JS reads JSON `1e999` as
Infinity; NaN has no JSON text, yet a caller that passes a JS object in process hands the child a NaN), so 02j-inf,
02c-inf, 02j-nan and 02c-nan name them: an integer test that lets one through leaves a cap no round reaches or a
refusal that names the wrong arg. The sha class holds 16 characters and a value is refused when it holds any other, so
the class gets a generated sweep (02q-in, 02q-end) and not one row per sample: a pattern that takes one more character
reads red whichever it is. The row list and this claim's ROWS stand equal both ways (a row the list lacks, or a listed
row the doc lacks, reads red).
**Today.** TL₀ reads none of N: every bad row runs on → red; the good rows hold, each paired with a bad row of the same
rule.

#### C-GLB-03 · In round mode, each judge prompt is today's prompt, then the round block chosen by the round kind, then the KILL line

**Predicate.** With judge_round present, for each `equivalents-judge` call (the first model's and the fallback's; equal
counts on both sides, at least one): P = T₀⁻ + `\n` + JB + Kx, with KIND chosen by the round kind of R and C alone, LANES
and D from the row. So SAFETY stays where T₀ holds it, JB follows it, and Kx stays last (C-TRUTH-32's carried text
before SAFETY, slice A's K at the end). JB names BASE, kill_sha, C and D whole, as the row gives them (nothing cut,
escaped or encoded), and LANES is `["all"]` unless test_units is a non-empty array. Two rows that differ only in R (BASE,
kill_sha and D fixed) give judge prompts that differ only in the KIND line.
**Scope** TL. **Evidence** E3 + E1.
**Rows.**
- 03a lanes [lane-a, lane-b], R 1, judge_cap absent → the FRESH line `Judge round 1 of 3 (FRESH): …`, LANES
  `["lane-a","lane-b"]`, Kx `''`.
- 03b plain, R 1 → LANES `["all"]`.
- 03c R 2, C 3, judge_base_sha `abc1234`, kill_sha `def5678` → the FROZEN line naming `git diff abc1234..def5678`, then
  Kx = `\nKILL def5678`.
- 03d R 3, C 3 → the CONFIRM ONLY line.
- 03e R 2, C 2 → CONFIRM ONLY (R = C, never FROZEN).
- 03f R 4, C 6 → FROZEN, `of 6`.
- 03g R 5, C 6 → FROZEN (the last frozen round).
- 03h the judge's first model answers nothing → both judge calls end with JB + Kx.
- 03i gate mode, base facts carrying names (C-TRUTH-32's 32a) → T₀⁻ holds the carried text, then SAFETY; then JB; then
  Kx last.
- 03j kill_note `acme kill rows: M7` with kill_sha → Kx `\nKILL def5678 acme kill rows: M7` after JB.
- 03k D `@OUT@/it's-r2` → the prompt names D verbatim in RUNS (prose, unquoted).
- 03l R 1 with kill_sha `def5678` (a round 1 re-run) → FRESH, then Kx.
- 03m 03c run twice → identical records.
- 03n lanes given as [lane-b, lane-a] → LANES `["lane-b","lane-a"]` (the order given, never sorted).
- 03o 03c as R 2 and as R 3 with C 4 (both FROZEN) → the two judge prompts differ only in `round 2` / `round 3`.
- 03p test_units `[]`, R 1 → LANES `["all"]` (an empty array holds no lanes; it never means lane mode).
- 03q one lane [lane-a], R 1 → LANES `["lane-a"]` (one lane is lane mode, never `["all"]`).
- 03r R 2, C 3, judge_base_sha `0123456789abcdef0123456789abcdef01234567`, kill_sha
  `fedcba9876543210fedcba9876543210fedcba98` → the FROZEN line names `git diff <BASE>..<kill_sha>` with both whole, then
  Kx = `\nKILL <kill_sha>`.
- 03s R 1, judge_cap 5 → `Judge round 1 of 5 (FRESH): …` (the cap given, never a default).
- 03t D `@OUT@/q"r$&s\t` (a double quote, `$&` and a backslash) → RUNS names D verbatim at every mention: not escaped,
  not encoded, `$&` not expanded.

**Violation.** JB missing, partial, reordered or doubled; a KIND line of the wrong kind (FROZEN at R = C, FRESH at
R ≥ 2, CONFIRM before the cap), or a FRESH line naming a cap other than C; BASE and kill_sha swapped or cut short; D
escaped, URL-encoded or filled by a replace pattern (`$&`); LANES sorted, from another list, not as J, read from an empty
test_units, or `["all"]` for one lane; JB before SAFETY, inside T₀⁻ or after Kx; JB on one of two judge calls only; a line
of T₀⁻ changed.
**B_f.** The rows on TL₀ (no JB) → red; samples with each fault below. **B_o.** The first real round that passes
judge_round: the orchestrator reads its judge prompt in the transcript and finds JB of its kind before the KILL line.
**Mutants.** frozen while `R <= C - 1` read as `R <= C` (03d, 03e); FROZEN only at R = 2 (03f, 03g, 03o); FRESH while
R ≤ 2 (03c); C hard-coded 3 (03f); the FRESH line's cap hard-coded 3 (03s); BASE and kill_sha swapped (03c); BASE cut to
7 digits, kill_sha cut to 7 digits (03r); D left out of RUNS (03b, 03k); D written through Q in RUNS (03k); D
JSON-escaped, URL-encoded or filled by a replace pattern (03t); LANES sorted (03n); LANES as `lane-a, lane-b` without J
(03a); LANES read from an empty test_units (03p); one lane read as `["all"]` (03q); JB on the fallback call only (03h) or
on the first call only (03h); Kx before JB (03c, 03j); JB before SAFETY (03i); the TAG line dropped (every row); the
COVERAGE line's `in that order` dropped (every row); the null-target: TL₀ itself (every row); null-oracle: one word of a
KIND line perturbed (03c, 03f), one lane name of LANES perturbed (03a).
**Tautology.** T₀⁻ comes from TL₀'s own record for the same row and JB from this doc; never the build's text. A whole
prompt compare, so JB anywhere else reads red. Rows 03d, 03e, 03f and 03g fix both sides of each kind boundary; 03o
shows the round number, and nothing else, picks the words; rows 03p to 03t put the args at their corners (an empty
test_units, one lane, 40-digit shas, a cap of 5, a D with a quote, `$&` and a backslash), so a build that cuts, escapes,
encodes or re-reads a value reads red.
**Today.** red.

#### C-GLB-04 · In round mode, the judge schema requires a coverage list and a fail tag on each survivor, and nothing else changes

**Predicate.** With judge_round present, each `equivalents-judge` call's schema text = J(SB), where the base of SB is
TL₀'s EQUIV_SCHEMA read from TL₀'s record for the same call; every other call's schema text equals TL₀'s (the count
relay's: J(CS), C-GLB-05).
**Scope** TL. **Evidence** E3 + E1.
**Rows.** 04a plain, R 1; 04b lanes, R 2; 04c the judge's first model answers nothing (both calls); 04d gate, R 3, C 3.
**Violation.** The counts typed `number`; the enum widened, reordered or upper-cased; `fail` or `coverage` not required;
`coverage` placed before `summary`, inside the survivor item, or with `why` dropped; any further key (a `round`); the
fallback call left with TL₀'s schema; the schema widened without judge_round (C-GLB-01).
**B_f.** The rows on TL₀ (its schema lacks both insertions) → red. **B_o.** The first real round that passes
judge_round: the judge's answer, read by the orchestrator in its transcript, holds a coverage list (one entry per lane)
and a fail tag on every survivor.
**Mutants.** each insertion missing (two); `fail` not required; `coverage` not required; the counts as `number`; the enum
`['OPEN', 'CLOSED']`, reordered or widened (04c); `coverage` inserted before `summary` or inside the survivor item; `why`
dropped; a key `round` added; the fallback call's schema left narrow (04c); another call's schema widened (04d); the
null-target: TL₀ itself (every row); null-oracle: one word of the SB enum perturbed (04a).
**Tautology.** SB is TL₀'s schema plus this doc's insertions; the key order counts because the whole schema text is
compared (C-GLUE-04's whole-schema rule), so a build cannot pass by matching top-level key names.
**Today.** red.

#### C-GLB-05 · In round mode, one count relay runs right after the judge answers, with an exact prompt; every other call stays today's

**Predicate.** With judge_round present (in every round, R = 1 up to R = C) and a judge call that answers (whatever it
answers), the record holds exactly one call labelled `judge-runs-check`, placed right after that answering judge call
(the first model's, else the fallback's), with model `sonnet`, effort `low`, phase `Review`, schema text J(CS) and prompt
RC. When no judge model answers, the run throws TL₀'s `equivalents-judge: no model answered — …` message and holds no
count relay. Each judge call keeps TL₀'s label, model, effort and phase. Every call before the first judge call equals
TL₀'s call for the same row, so every call up to the review's end replays from the workflow cache; every call after the
relay equals TL₀(row, S)'s call in the same place after its judge call (a facts-write prompt holds J of S, C-GLB-08, so
only a gate row shows S), and when S is empty the run goes on to the handoff call, the last call, which equals TL₀'s.
**Scope** TL. **Evidence** E3 + E1.
**Rows.** 05a plain, R 1, D `@OUT@/runs`; 05b gate (the relay sits before facts-write); 05c the judge's first model
answers nothing (the relay follows the second judge call); 05d no judge model answers → TL₀'s throw, no relay; 05e
kill_sha and kill_note `acme` → RC ends with Kx; 05f D `@OUT@/it's-r2` → RC's command line holds Q(D) =
`'@OUT@/it'\''s-r2'` with the token filled; 05g scripts_dir `acme-tools/truth` → the command line names
`acme-tools/truth/judge_runs_check.py`; 05h S empty → the handoff call follows the relay and equals TL₀'s; 05i gate,
lanes [lane-a, lane-b], R 2 → the second facts-write holds S, one survivor per lane in LANES order; 05j plain, R 3 of C
4 → the relay runs after round 2; 05k gate, R 3 of C 3 → the relay runs in the cap round, and the second facts-write
follows it; 05l gate, R 1, S empty → facts-write and facts-commit, then TL₀'s handoff call, the last call; 05m plain, R
1, the judge lists a survivor of its own (M7) → the relay still runs.
**Violation.** No relay, or two; the relay before the judge, before the fallback call, or after facts-write; no relay at
the cap, after round 2, or when the judge lists a survivor; another model, effort, phase, schema or label; the command
without `-I`, with D unquoted, or naming another script folder; K missing while kill_sha is present; a relay when no
judge answered; the second facts-write skipped (S empty, or the cap round); a lane survivor dropped, or the lane
survivors out of LANES order; a judge call changed in effort, phase, model or label; any other call changed.
**B_f.** The rows on TL₀ (no relay) → red; samples with each fault. **B_o.** The first real round that passes
judge_round: the orchestrator reads one `judge-runs-check` call right after the judge call in its transcript, with RC as
its prompt and the printed JSON in its answer.
**Mutants.** no relay (05a, 05h, 05i) or two; the relay before the judge; the relay after facts-write (05b); the relay
after the first judge call even when it answered nothing (05c); a relay on the no-answer branch (05d); a relay on another
model, label or phase; `python3` without `-I`; D unquoted (05f); Kx missing (05e); effort `medium`; schema RECHECK; the
script folder hard-coded (05g); the relay prompt naming the review worktree; a call between the two judge calls (05c); a
round run that always throws (05h); a call before the judge changed (05a, 05i); a facts-write without the lane survivors
(05b); no relay at the cap (05k), after round 2 (05j, 05k) or when the judge lists a survivor (05m); no second
facts-write when S is empty (05l) or in the cap round (05k); the second lane's survivor dropped or the lane survivors
reversed (05i); a judge call at effort `medium` (05a, 05c) or in another phase (05a); the null-target: TL₀ itself (every
row but 05d); null-oracle: one word of RC (05a) and one word of a reason in S (05b) perturbed.
**Tautology.** Position by index and equal counts; RC and Q from this doc; the calls before the judge and after the relay
compared whole, so a build that moves the relay or edits a neighbour reads red. The judge calls keep TL₀'s label, model,
effort and phase, compared call by call. Rows 05i, 05k and 05l run in gate mode because only the second facts-write shows
S; 05j and 05k fix the rounds after the second.
**Today.** red.

#### C-GLB-06 · In round mode, the code adds one open survivor per lane whose coverage or saved runs do not check out, with every reason in order

**Predicate.** With judge_round present and a judge answer, S = eq.survivors as answered, then LS (§0.1: the reasons r1
to r8 per lane, LS_k for each lane with at least one reason, in LANES order). S is observed in the throw (MB or MO of
C-GLB-07, built from this S), in the judge's log count and, in gate rows, in the facts-write prompt's J (C-GLB-08).
A saved control run counts with the pairs: r7 compares `pairs_k` (pairs plus controls, §0.1) with the judge's run, and r8
never counts a control as a missing fault. *Why:* a control read as a missing run blocked a clean lane (§0.1). A control
is what the script lists under `controls` (a blank patch under a control name, C-GLB-09); a blank patch under any other
id sits in `out_only` and r8 counts it missing.
**Scope** TL. **Evidence** E3 + E1; 06ah also E1 from the real script.
**Rows.** Each row runs plain and gate. Unless a row says otherwise: lanes [lane-a, lane-b], R 2, C 3, judge_base_sha
`abc1234`, kill_sha `def5678`, D `@OUT@/runs`; the judge's first model answers checked 3, survivors `[]`, equivalent
`[]`, summary `stub` and a coverage list (`{p, r, u, w}` below means planted p, run r, unrun u, why w); the relay
answers `{ok: true, exit: 0, report: J(V)}` with V = `{ok: true, lanes: …}`. Each lane stands as in 06a (its coverage
entry and its V lists, every list not named `[]`) unless the row names that lane; a row names only what it changes, and
a row at R 1 passes no judge_base_sha (C-GLB-02).
- 06a clean: lane-a {3,3,0,""}, lane-b {2,2,0,""}; V pairs lane-a [f1,f2,f3], lane-b [g1,g2] → S empty, the handoff.
- 06b unrun: lane-a {3,2,1,"the run timed out"}, V lane-a pairs [f1,f2] → LS lane-a, reasons
  [`1 planted faults unrun (the run timed out)`].
- 06c 06b with a why of two spaces → [`1 planted faults unrun (no why given)`]; 06b-pad 06b with a why of `"  slow  "` →
  [`1 planted faults unrun (  slow  )`] (verbatim, untrimmed).
- 06d left out: coverage holds lane-a only → LS lane-b [`no coverage entry`].
- 06e two entries for lane-a, both {3,3,0,""} → [`2 coverage entries`].
- 06f negative: lane-a {3,-1,4,""} → [`impossible counts (planted 3, run -1, unrun 4)`].
- 06g run above planted: lane-a {2,3,0,""} → [`impossible counts (planted 2, run 3, unrun 0)`].
- 06h faults gone: lane-a {5,3,0,""}, V pairs 3 → [`impossible counts (planted 5, run 3, unrun 0)`] (open question 2).
- 06i a fraction: lane-a {3,2.5,0.5,""} → [`impossible counts (planted 3, run 2.5, unrun 0.5)`].
- 06j a missing count: lane-a {lane, planted 3, run 3, why ""} (no unrun key) →
  [`impossible counts (planted 3, run 3, unrun undefined)`].
- 06k a string count: run `"3"` → [`impossible counts (planted 3, run "3", unrun 0)`].
- 06l pairs differ: lane-a {3,3,0,""}, V lane-a pairs [f1] → [`1 saved runs counted, 3 reported run`].
- 06m the design's case: lanes [x], x {25,25,0,""}, V lanes x with four empty lists → LS x
  [`0 saved runs counted, 25 reported run`].
- 06n round-1 floor: R 1 (no judge_base_sha), lane-b {0,0,0,""}, V lane-b with four empty lists → LS lane-b
  [`planted 0 in round 1`].
- 06o frozen zero: R 2, lane-b {0,0,0,""}, V without lane-b → no reason for lane-b; S empty.
- 06p confirm zero: R 3, C 3, both lanes {0,0,0,""}, V lanes with four empty lists each → S empty.
- 06q no answer: the relay answers null → every lane [`saved runs not counted (no answer)`].
- 06r exit 2: `{ok: false, exit: 2, report: "{\"ok\": false, \"error\": \"no_lane: acme\"}"}` → every lane
  [`saved runs not counted (exit 2)`].
- 06s ok false with exit 0 → [`saved runs not counted (ok false)`] in every lane.
- 06t a report that is no JSON (`3 pairs`) → [`saved runs not counted (report unreadable)`] in every lane.
- 06u report `{"ok": true}` (no lanes) → `report unreadable`.
- 06v report whose lane-a `pairs` is a string → `report unreadable`.
- 06w report `{"ok": false, "lanes": {}}` while a.ok is true and a.exit 0 → `report unreadable`.
- 06x the schema fill: the row names no answer for `judge-runs-check` (the stub answers `{ok: true, exit: 0, report:
  "stub-report"}`) → every lane [`saved runs not counted (report unreadable)`].
- 06y incomplete: lane-a {3,3,0,""}, V lane-a pairs [f1,f2,f3], patch_only [f4] →
  [`1 saved faults without a complete run`].
- 06z incomplete kinds: V lane-a out_only [f5], no_result [f6] beside 06a's pairs → [`2 saved faults without a complete
  run`].
- 06aa a lane named `constructor`: lanes [constructor, lane-b], constructor {0,0,0,""}, lane-b {1,1,0,""}, V lanes
  lane-b pairs [g1] only → S empty.
- 06ab reasons in order: R 1, lane-a {2,1,1,"slow"}, V lane-a pairs [f1,f2], patch_only [f3] →
  [`1 planted faults unrun (slow)`, `2 saved runs counted, 1 reported run`, `1 saved faults without a complete run`];
  06ab-bad: coverage holds lane-a {3,3,0,""} alone and the relay answers null → lane-a [`saved runs not counted (no
  answer)`], lane-b [`no coverage entry`, `saved runs not counted (no answer)`].
- 06ac S order: the judge answers survivors [J1 (fail open), J2 (fail closed)] and coverage `[]` → S = [J1, J2, LS
  lane-a, LS lane-b], each LS [`no coverage entry`].
- 06ad outside lane mode: LANES ["all"], coverage [{lane: "all", 2,2,0,""}], V lanes all pairs [f1,f2] → S empty; with
  coverage [{lane: "lane-a", …}] instead (row 06ad-lane) → LS all [`no coverage entry`].
- 06ae coverage null → every lane [`no coverage entry`].
- 06af an entry for a lane outside LANES (lane-z) and a V lane lane-z → nothing for lane-z; lane-a and lane-b as 06a →
  S empty.
- 06ag a coverage list holding `3` and `null` beside 06a's entries → S empty (non-objects never count as entries).
- 06ah integration: the test builds D with lane-a f1 (patch, out `2 failed, 5 passed`) and f2 (patch, out `1 failed`)
  and lane-b g1 (patch alone), runs judge_runs_check.py on it itself, and answers the relay with {ok: exit is 0, exit,
  report: stdout}; coverage lane-a {2,2,0,""}, lane-b {1,1,0,""} → LS lane-b [`0 saved runs counted, 1 reported run`,
  `1 saved faults without a complete run`].

Variant rows added in review, each beside a rule that a looser reading would still pass (each runs plain and gate):
- 06s-one the relay answers ok `1` with exit 0 and a readable report → [`saved runs not counted (ok 1)`] in every lane
  (ok must be exactly true); 06s-string ok `"true"` → [`saved runs not counted (ok "true")`] (WHAT prints through J*, the
  quotes kept); 06s-missing no ok key → [`saved runs not counted (ok undefined)`].
- 06r-string exit `"0"` → [`saved runs not counted (exit "0")`]; 06r-missing no exit key → [`saved runs not counted (exit
  undefined)`] (exit must be exactly the number 0).
- 06q-array the relay answers `[]` → [`saved runs not counted (no answer)`] (an array is no answer).
- 06u-array a report `{"ok": true, "lanes": []}` → [`saved runs not counted (report unreadable)`] (lanes must be an
  object); 06w-one a report `{"ok": 1, "lanes": …}` over valid lanes → `report unreadable` (the report's own ok must be
  exactly true).
- 06v-patch lane-a `patch_only` is the string `"f4"`; 06v-out lane-a `out_only` is the number 5; 06v-nores lane-a
  `no_result` is null; 06v-second lane-a `pairs` is `["f1", "f2", 3]` (the third item no string); 06v-last lane-b `pairs`
  is the string `"g1 g2"` (the last lane of LANES) → each [`saved runs not counted (report unreadable)`] in every lane.
- 06e-three lane-a has three different entries (unrun 1, 0 and 2) → lane-a [`3 coverage entries`] alone: r2 counts every
  entry, and no entry gets read as the lane's one entry (06e's two entries read alike, so it cannot show that).
- 06n-impossible R 1, lane-b {0,0,1,""} (planted 0, run 0, unrun 1) → lane-b [`impossible counts (planted 0, run 0,
  unrun 1)`] only: r5 needs possible counts, so `planted 0 in round 1` stays out.
- 06d-near coverage entries for `Lane-A`, `lane-b ` (a trailing space), `lane-a2` and the list `["lane-b"]` → both lanes
  [`no coverage entry`]: an entry belongs to lane k only when its lane is exactly the string k.
- 06m-absent V lists lane-a only while lane-b reports run 2 → lane-b [`0 saved runs counted, 2 reported run`] (a lane V
  lacks counts 0 saved runs; it never falls back to the reported run).
- 06l-dup lane-a {3,3,0,""}, V lane-a pairs [f1,f2,f2,f3], lane-b pairs [g1,g2] → lane-a [`4 saved runs counted, 3
  reported run`] alone: pairs_k is the length of the list, never a count of distinct ids. The real script never repeats
  an id (C-GLB-09: each list "without repeats"), but the relay agent hands the child whatever text it returns and
  COUNT_OK reads no id, so a repeated id can reach the child only through a relay that did not return the script's
  output verbatim; the row defends that edge (a build that counted distinct ids would read lane-a as checked).
- 06l-dupmany lane-a {3,3,0,""}, lane-b {2,2,0,""}, V lane-a pairs [f1,f2,f2,f3], lane-b pairs [g1,g1,g2] → lane-a [`4
  saved runs counted, 3 reported run`], lane-b [`3 saved runs counted, 2 reported run`]: the length of the list in every
  lane, not in the first lane alone; 06l-dupall the single-lane shape (LANES `["all"]`, entry all {3,3,0,""}, V all pairs
  [f1,f2,f2,f3]) → all [`4 saved runs counted, 3 reported run`]: the length of the list in single-lane mode too.
- 06z-dup m_k is the summed lengths of the three lists, never a count of distinct ids: in each of lane-a and lane-b
  (pairs as 06a's, entries {3,3,0,""}), `patch_only` is [x4,x4], `out_only` [x5,x5,x4] (x = f, g) and `no_result`
  [x6,x6] → each lane [`7 saved faults without a complete run`] alone (a list counted as a set reads 6, the three lists
  as one set read 3); 06z-dupall the single-lane shape (LANES `["all"]`, entry all {3,3,0,""}, V all pairs [f1,f2,f3]
  and the same three lists with f) → all [`7 saved faults without a complete run`]. The relay edge of 06l-dup holds here too.
- 06c-ws 06c with a why of a tab, a no-break space, an ideographic space, a byte order mark and a newline →
  [`1 planted faults unrun (no why given)`]. White space reads as JS `\s` reads it: U+0009 to U+000D, U+0020, U+00A0,
  U+1680, U+2000 to U+200A, U+2028, U+2029, U+202F, U+205F, U+3000 and U+FEFF.

Control rows (added for control runs; they live in `skills/truth-telling/scripts/test_loop_glue_b_controls.py`, which keeps
its own row names W01 to W07 and runs the real child in the round-mode stub of the child-end file; each runs plain only).
Base setup of 06a with lane-b {2,2,0,""} and V lane-b pairs [g1,g2], so lane-b reads clean in every row; the row names
lane-a's coverage {p,r,u,w} and its V lists (a list not named is `[]`; "no `controls` key" means the key is absent):
- W01 pairs plus controls equal the run: lane-a {3,3,0,""}, V pairs [f1], controls [control-unmutated, killrow-control]
  → lane-a clean (1 + 2 = 3).
- W02 a lane of controls only: lane-a {1,1,0,""}, V pairs [], controls [control-unmutated] → clean (0 + 1 = 1).
- W03 controls hide no gap: lane-a {4,4,0,""}, V pairs [f1], controls [c1,c2] → [`3 saved runs counted, 4 reported
  run`] alone.
- W04 controls beyond the run show: lane-a {3,3,0,""}, V pairs [f1,f2,f3], controls [c1] → [`4 saved runs counted, 3
  reported run`] alone.
- W05 a control is no missing fault: lane-a {3,3,0,""}, V pairs [f1,f2], controls [c1], out_only [x1] → [`1 saved
  faults without a complete run`] alone (the sum 2 + 1 = 3 matches, so no r7).
- W06 no `controls` key reads as no controls: lane-a {3,3,0,""}, V pairs [f1,f2,f3], no `controls` key → clean.
- W07 pairs alone below the run still show: lane-a {3,3,0,""}, V pairs [f1], controls [] → [`1 saved runs counted, 3
  reported run`] alone.
In W03, W04, W05 and W07 the throw names no lane-b survivor and no handoff call follows; in W01, W02 and W06 the review
ends clean with one handoff call and no throw.

**Violation.** A lane that should read unchecked gets no survivor, or a clean lane gets one; a reason missing, extra,
reworded or out of order; LS out of LANES order or ahead of the judge's survivors; a lane survivor without its four
texts or tagged closed; a count answer that fails COUNT_OK read as counted; an inherited value read as a lane; a control left out of pairs_k (a clean lane reads unchecked, W01, W02) or counted
in m_k (W05); a report with no `controls` key read as COUNT_BAD (W06).
**B_f.** The unchecked rows on TL₀ (it adds no lane survivor: 06m, the design's case, ends in a handoff) → red; samples:
trust the judge's counts and skip the relay (06l, 06m, 06ah); compare pairs with planted instead of run (06ab); the
floor in every round (06o red: a false survivor) or never (06n), or without the possible-counts test (06n-impossible);
take the first or the last of several entries, or stop r2 at exactly two (06e-three); floor or round a fraction (06i); read `"3"` as 3 (06k); skip r3's sum test (06h); accept exit 0 with ok false (06s); parse the
report leniently (06t, 06u, 06v, 06w, 06x); read `V.lanes[k]` without an own-key test (06aa: Object's constructor read as a
lane); count lanes outside LANES (06af); sort LS (06ac); r8 dropped (06y, 06z); the why trimmed (06b-pad); a why that
counts only the space as white space (06c-ws); a count part loosened: ok truthy or absent read as true (06s-one,
06s-missing), exit read with `!=` or `Number()` or absent read as 0 (06r-string, 06r-missing), an array read as the
answer (06q-array) or as V.lanes (06u-array), the report's ok truthy (06w-one); one list left unchecked (06v-patch,
06v-out, 06v-nores), the items past the first (06v-second) or the last lane (06v-last); WHAT printing ok or exit without
J* (06s-string, 06r-string); a lane matched by trim, case, `includes`, `startsWith` or `==` (06d-near); a lane V lacks
counted as its reported run (06m-absent); the pairs counted as a set of distinct ids (06l-dup), in the lanes after the first (06l-dupmany) or in single-lane mode
(06l-dupall); m_k counted with one list, or all three together, as a set (06z-dup, 06z-dupall), in the lanes after the first
(06z-dup) or in single-lane mode (06z-dupall). Control runs: controls counted as missing faults instead of with the pairs
(W01, W02); controls ignored (W01, W02); controls accepted without a sum, the count read as `pairs < r` (W04); controls
waiving the count whenever any exist (W03, W04); controls hiding a missing fault (W05); `lane.controls.length` read
without a test for an absent key (W06).
**Mutants.** the samples above, one per reason test (r1 to r8 each removed) and one per COUNT_OK part (each removed
and each loosened as listed); null-oracle: one reason text perturbed; the pairs counted as a set in the lanes after the first or in single-lane
mode; m_k with each of the three lists counted as a set, with the three together, in the lanes after the first and in
single-lane mode.
**Tautology.** Each reason has a row where it alone fires and a row where a near neighbour does not (06n and 06o; 06l and
06a; 06y and 06a), so a wider or narrower test reads red; 06ah reads the script's real output, so the code and the
script cannot agree on a private format; 06x proves the stub's schema fill never reads as counted. Each COUNT_OK part
has a row where only it fails (06q-array, 06r-string, 06r-missing, 06s-one, 06s-missing, 06u-array, 06v-patch, 06v-out,
06v-nores, 06v-second, 06v-last, 06w-one), and a row with a near-miss lane (06d-near), a hidden white-space why (06c-ws),
three entries (06e-three), an absent lane (06m-absent) and a repeated id (06l-dup, 06l-dupmany, 06l-dupall, 06z-dup,
06z-dupall) shows what an exact match changes.
Metric honesty: an unread count is UNKNOWN and reads unchecked in every lane, never "0 of 0".
**Today.** red (no lane survivor exists).

#### C-GLB-07 · The end of a round-mode review splits survivors into kill rows and owner picks, and the child throws while any remains

**Predicate.** With judge_round present: S empty → no throw; the run goes on to the handoff as TL₀ does. B not empty →
the run throws MB. B empty and O not empty → the run throws MO. Each throw goes through TL's throw helper, so under
gate_scripts_dir it ends ` [facts-sha256: <the sha the last facts write committed>]`, the same tail as TL₀(row, S)'s
throw. No handoff call follows a throw.
**Scope** TL. **Evidence** E3 + E1.
**Rows.** Base setup of C-GLB-06 with a clean count unless noted; A = a survivor with fail `"open"`, A2 another, Cl one
with fail `"closed"`.
- 07a R 2, C 3, survivors [A] → MB with `1 mutant(s)`, LB = itemB(A) ending ` [FAIL-OPEN]`, no owner part.
- 07b R 2, C 3, [Cl] → MO with `1 owner pick(s)`, LO = itemO(Cl) ending ` [FAIL-CLOSED]`, `re-run judge round 2`; no
  `(row: ` and no `add the kill rows`.
- 07c R 2, C 3, [A, Cl, A2] → MB with `2 mutant(s)`, LB = itemB(A) | itemB(A2), then ` · owner picks: ` itemO(Cl).
- 07d R 3, C 3, [A] → MO with itemO(A) tagged `[FAIL-OPEN]`, `re-run judge round 3`.
- 07e R 3, C 3, [A, Cl] → MO, both in S order.
- 07f R 2, C 3, a lane survivor only (06b's lane-a) → MB whose LB is `lane lane-a unchecked: 1 planted faults unrun (the
  run timed out): the judge must run and save every fault it plants (row: none: re-run the judge with every planted
  fault of lane lane-a run and saved) [FAIL-OPEN]`.
- 07g R 3, C 3, a lane survivor only → MO holding its itemO.
- 07h tags at R 2: fail missing, `"CLOSED"`, `""`, `"closed "`, `null`, `true` → each FAIL-OPEN (in B).
- 07i S empty → no throw; the handoff runs.
- 07j gate, 07c → the tail equals TL₀(row, S)'s tail.
- 07k R 2: 30 open and 30 closed survivors of 120-character texts → LB and LO each cut at 2,500 characters.
- 07l R 1, C 2, [Cl] → MO, `re-run judge round 1`; 07m R 2, C 2, [A] → MO (the cap).
- 07n R 1, C 3, [A] and a lane survivor → MB, A's item first.
- 07o a survivor whose breaks reads `owner picks: x | y` → verbatim inside its item (no escaping).
- 07h-array R 2, two survivors whose fail reads `["closed"]` and `[["closed"]]` → MB with `2 mutant(s)`, each FAIL-OPEN,
  no owner part (a tag is closed only for the string itself, never for a list that holds it).
- 07k-mo R 3, C 3, 30 open and 30 closed survivors of 120-character texts → MO whose LO holds 2,500 characters; LB is
  empty and no `(row: ` shows.
- 07k-astral R 2, C 3, one open and one closed survivor whose breaks hold 1,400 emoji (U+1F600, two UTF-16 code units
  each) → MB; LB ends after 1,245 emoji and LO after 1,246. A character here is a UTF-16 code unit, as `slice(0, 2500)`
  counts it (the cut TL₀'s own equivalents throw makes); a cut by code points reads red. Every other row holds ASCII
  texts, where both readings agree.
- 07a-default R 2 with no `judge_cap`, [A] → MB, no owner part; 07d-default R 3 with no `judge_cap`, [A] → MO, `re-run
  judge round 3` (C is 3 when judge_cap is absent, §0.1; the round is the cap at 3).

**Violation.** A handoff while S is not empty; a kill row named in MO; a FAIL-CLOSED survivor among the kill rows before
the cap; an open survivor among the kill rows at the cap; an unknown tag read as closed; a count, a tag, an item order,
the separator, the cut length or the round number off; the throw without TL's tail under the gate.
**B_f.** 07b, 07d and 07e on TL₀ (today's throw names a kill row for every survivor) → red; samples with each fault.
**Mutants.** the cap test `R >= C - 1` (07a red); closed survivors among the kill rows before the cap (07b); the cap
round still asking for kill rows (07d); a handoff at the cap with picks recorded in the result instead (07d, 07e: option
(a) built by mistake); `fail !== 'open'` read as closed (07h: missing reads closed); `fail.toLowerCase()` (07h:
`"CLOSED"`); the tag read with `==`, through `String()` or from the first item of a list (07h-array: `["closed"]` reads
closed); the count as |S| in MB (07c); no cut (07k) or a cut at 1,500 (07k); the owner-pick list of the cap message uncut
or cut at 2,000 (07k-mo); either list cut by code points, not code units (07k-astral); C taken as 2, 4 or 5 when judge_cap
is absent (07a-default, 07d-default); either list joined with a comma, not a bar (07c, 07e); the round number from
judge_cap (07b); the throw built with `new Error` instead of TL's helper (07j); LO built from itemB (07b: a kill row
shows); null-oracle: one word of MB or MO perturbed.
**Tautology.** MB and MO come from this doc and S from the row; every tag value outside the one exact string has a row
(07h), so a lax test cannot pass; the cap and pre-cap rows mirror each other (07a and 07d, 07b and 07l, 07m).
**Today.** red.

#### C-GLB-08 · The facts file keeps today's shape and holds S; the round never enters it; logs and the result stay today's

**Predicate.** With judge_round present: (a) under gate_scripts_dir, the facts-write call after the relay has the prompt
TL₀(row, S) gives at the same place (so its J holds `equivalents.survivors` = S with exactly the keys mutant, input,
breaks and kill_row, no `fail`, and `checked`, `equivalent` and the models from eq and its model), and the facts file the
stub's real writer leaves equals TL₀(row, S)'s; the first facts write (before the judge) equals TL₀'s. (b) The judge's
log line reads `equivalents-judge (${model}): ${eq.checked} checked, ${|S|} survivors` and comes after the relay call;
the logs, texts in order, equal TL₀(row, S)'s. (c) When S is empty, `returned` equals TL₀'s `returned` for the same row,
whole (its `equivalents_judge` spreads the judge's answer, coverage and tags included, plus the model). (d) Neither R,
C, BASE, D, LANES, the coverage list, a tag nor the relay's answer appears in any facts-write prompt.
**Scope** TL. **Evidence** E3 + E1 (the facts file read from disk).
**Rows.** 08a gate, R 2, C 3, survivors [A open, Cl closed], lane-b unchecked (06d) → facts survivors [A, Cl, LS lane-b],
four keys each; log `3 survivors`. 08b gate, S empty → equal to TL₀'s facts write and file for the same answer. 08c gate,
one row as R 2 and as R 3 with C 4, and as R 1 with C 4 (no judge_base_sha), the same answers → identical facts-write
prompts and files. 08d plain, R 2, 07c → logs equal TL₀(row, S)'s. 08e 06a (S empty) → `returned` equals TL₀'s. 08f the
first facts write of 08a equals TL₀'s. 08g a long `why` and a tag of `"closed"` in the answer → the facts-write prompt
holds neither. 08h 08a run twice → identical records and the same facts sha256. 08i gate, S empty, the judge's answer
calls one mutant equivalent (`{mutant, reason}`) → the facts hold `equivalent: [{mutant}]` (TL₀'s writer drops the
reason), and the file, the logs and `returned` equal TL₀'s. 08j 08a with the same equivalent entry → the facts keep that
one entry beside S (the round does not reach the equivalent list).
**Violation.** A round, cap, folder, tag or coverage value in the facts; a survivor with a fifth key or a key missing;
lane survivors left out of the facts (the review gate would then pass `judge_survivors` beside a throw); the log counting
only the judge's survivors; a returned key added or dropped.
**B_f.** 08a on TL₀ (its facts hold the judge's two survivors only) → red; samples that write `fail` into each survivor
(08a, 08g), add a `round` slot (08c), drop LS from the facts (08a), log the judge's count (08a: `2 survivors`), add the
count relay's answer to `returned` (08e), keep the equivalent entry's reason in the facts (08i, 08j) or drop the
judge's equivalent list in round mode (08i, 08j).
**Mutants.** the samples above; the first facts write moved after the relay (08f); null-oracle: one survivor of the
expected S dropped.
**Tautology.** The oracle is TL₀ itself on the S-row, so the shape truth_gate.py reads (C-TRUTH-11, -13) and the echo it
checks (C-TRUTH-29) hold by construction; truth_gate.py keeps its bytes (pinned above). 08c holds the answers fixed and
moves only the round, so any round-dependent byte reads red.
**Today.** red (08a: TL₀ writes no lane survivor).

#### C-GLB-09 · judge_runs_check.py sorts every saved fault of every lane folder into exactly one list, by a runner-neutral result line

**Predicate.** Run as `python3 -I judge_runs_check.py <dir>` on a folder that holds at least one lane, the script exits 0
and prints, as its whole stdout, one line holding one JSON object `{"ok": true, "lanes": {…}}`. Lanes: the direct
entries of `<dir>` that are folders (by `lstat`: a symbolic link is no folder) and whose name does not start with `.`,
each a key of `lanes`, in code-point order of the names. Each lane's value holds exactly five keys, `pairs`,
`patch_only`, `out_only`, `no_result` and `controls`, each a list in code-point order without repeats (the tests of the
fifth list compare the value as a whole object: they pin the five names and each list's ids, not the order of the keys,
and this claim sets no key order). Fault ids: the
names of the lane folder's direct entries that end in a lower-case `.patch` or `.out`, that suffix cut off the end and
nothing else (`a.out.b.out` gives `a.out.b`); an id that is empty or starts with `.` is ignored, and so is every other
entry. For an id: P when `<id>.patch` is a regular file (by `lstat`) the
script can read and whose text is not blank; O the same for `<id>.out`; Rl when O holds and the `.out` text holds a
result line. Text: the bytes decoded as UTF-8 with replacement; blank: Python's `str.strip()` leaves nothing. pairs = the
ids with P and Rl; no_result = O without Rl; patch_only = P without O; **controls** = Rl whose `<id>.patch` is a regular
file (by `lstat`: no symbolic link, no folder) whose text is blank (`str.strip()` leaves nothing, a file of 0 bytes
included) **and whose id is a control name**; out_only = Rl with no non-blank patch that is not a control (so:
`<id>.patch` missing, a symbolic link, a folder, a file the script cannot read, or a blank patch under an id that is no
control name); an id with neither P nor O lands in no list, and an id with a blank patch
beside an `.out` that is blank, or has no result line, is no control (the first lands in no list, the second in
no_result), whatever its name. A **control name** is an id that holds the ASCII word `control`, in any case, with no
ASCII letter or digit right before it or right after it (so the start or end of the id, or any other character,
`-`, `_` and `.` included, bounds it); sketch `(?<![A-Za-z0-9])control(?![A-Za-z0-9])`, ASCII, case-blind, searched in
the whole id. Case-blind here stays within ASCII: U+017F (long s) and U+212A (Kelvin sign), which a Unicode-aware
case-blind match would fold to `s` and `k`, count as non-ASCII and so bound the word. `control-unmutated`, `killrow-control`, `control`, `Control_2`, `a.control.b` and `controlé` are
control names; `f1`, `j`, `uncontrolled`, `controller`, `controls`, `control2`, `2control` and `xcontrol` are not.
*Why:* in round mode the judge saves a lane's unmutated control run as a blank patch beside an output with a
result line; out_only read it as a missing run, and the workflow counted it against the lane (C-GLB-06, §0.1). But a
planted fault whose patch came out blank (the change never applied, `f1.patch` empty beside `f1.out` `3 passed`) looks
the same on disk, and counting it as a run reads a lane clean that ran nothing. The id is the only mark the two differ
by, and the real saved controls of two judged rounds, in three lanes, carry `control-unmutated` and `killrow-control`;
no planted fault there carries the word. The judge prompt (the RUNS line of the round block, §0.1) asks only for an id of
letters, digits, dots, dashes or underscores and names no control, so a control the judge names otherwise reads
out_only, which fails closed as before the control-runs fix (the lane reads unchecked, a re-run settles it). **Limit:**
the rule trusts the name. A judge that gives a planted fault a control name and a blank patch gets it counted as a run;
the files cannot tell it from a control, and no row can pin more than what the script reads. A **result line** is a line (the text split on `\n`) holding a count N, a run of ASCII digits with
value ≥ 1, next to an outcome word W, one of pass, passed, passes, passing, fail, failed, fails, failing, failure,
failures, error, errors (ASCII, any case), in one of three forms: N, then spaces or tabs, then W (`12 passed`); W, then
optional spaces or tabs, `:` or `=`, optional spaces or tabs, then N (`failures=2`, `Failures: 1`); W, then spaces or
tabs, then N (`# pass 2`); neither N nor W glued to an ASCII letter, digit or `_` on its outer side. (Sketch:
`(?<![A-Za-z0-9_])(?:(\d+)[ \t]+(W)|(W)[ \t]*[:=][ \t]*(\d+)|(W)[ \t]+(\d+))(?![A-Za-z0-9_])`, W =
`pass(?:e[sd]|ing)?|fail(?:ed|s|ing|ures?)?|errors?`, ASCII, case-blind; a match whose count is below 1 counts for
nothing and uses up no word, so `0 failed 2` holds `failed 2`.)
**Scope** the new script. **Evidence** E1 (its own process) + E3 (the folder's bytes).
**Rows.** A tick spells a control or non-ASCII character with a backslash and stands for the character it names: `\n`,
`\r`, `\t`, `\f`, `\v`, `\xNN` (two hex digits), `\uNNNN` (four).
- 09a the design's case: lane x with f1, f2, f3 complete (each out `3 passed`) and f4.patch alone → x: pairs
  [f1,f2,f3], patch_only [f4], out_only [], no_result []; exit 0.
- 09b x/g.out `1 failed` alone → out_only [g].
- 09c x/h.patch with x/h.out `ran the rows`, and x/i.out `nothing here` alone → no_result [h, i].
- 09d x/j.patch of spaces and a newline with x/j.out `2 passed` → out_only [j]; 09e x/k.patch `@@ -1 +1 @@` with x/k.out of
  a tab and newlines → patch_only [k]; 09f the same two cases with files of 0 bytes.
- 09g result-line forms, one complete fault each (all in pairs): `===== 1 failed, 12 passed in 0.52s =====`, `12 passed`,
  `Tests:       1 failed, 2 passed, 3 total`, `FAILED (failures=2)`, `Failures: 1`, `# pass 2`, `  2 passing (10ms)`,
  `test result: FAILED. 1 passed; 1 failed; 0 ignored`, `3 examples, 1 failure`, `1 error`, `ERRORS: 3`, `4 Passed`,
  `0 failed, 2 passed`, `0 failed 2` (a count below 1 counts for nothing, and the line still holds a good one); the
  line inside other lines, last without a newline, and with `\r\n` endings.
- 09h lines that are no result line, one fault each (all in no_result): `0 passed`, `0 failed, 0 passed`, `passed`,
  `failed`, `3passed`, `bypassed 3 checks`, `13 passengers`, `pass_count 3`, `Ran 15 tests in 0.002s` with `OK`,
  `ok   acme/pkg   0.01s`.
- 09i ids out of order and in both suffixes: z, a, m complete → pairs [a, m, z]; 09j lanes `lane-b` and `lane-a` → keys
  in the order lane-a, lane-b.
- 09k ignored entries in lane x: `notes.txt`, `.patch`, `.hidden.patch` with `.hidden.out`, a folder `sub/`, and
  `l.patch` a symbolic link to a good patch outside `<dir>`, beside a good `l.out` → x: out_only [l], nothing else.
- 09l entries of `<dir>` that are no lane: a folder `.cache/`, a symbolic link `lane-s` to a folder outside `<dir>`, a
  file `readme`; beside them lane x → lanes holds x alone.
- 09m an empty lane folder beside lane x → both reported, the empty one with five empty lists.
- 09n an `.out` holding invalid UTF-8 bytes and the line `1 failed` → a pair.
- 09o an id with dots, `C-ACME-01.m2` → that id.
- 09p ids with neither file readable and non-blank, beside a complete a1: x/z1.patch of spaces and a newline with
  x/z1.out of two newlines, x/z2.patch of 0 bytes alone, x/z3.out of spaces alone → pairs [a1]; z1, z2 and z3 land in
  no list.
- 09q a file the script cannot read counts as absent: mode 000 on `u1.patch` (beside a good `u1.out`) and on `u2.out`
  (beside a good `u2.patch`), with a complete c1 → pairs [c1], patch_only [u2], out_only [u1] (a user that mode 000 does
  not shut out, such as root, reads the row red, never a skip).
- 09r a folder named like a file is no file: `d.patch` a folder beside a good `d.out`, and `e.out` a folder beside a good
  `e.patch`, with a complete c1 → pairs [c1], patch_only [e], out_only [d].
- 09s ids in code-point order, whatever the order the files were made or listed in: f2, a, f10 and B complete,
  `C-ACME-01.m2.patch` and `C-ACME-01.patch` alone (their file names sort the other way), o2 and o1 with `1 failed` and
  no patch, n2 and n1 with a patch and `nothing here` → pairs [B, a, f10, f2], patch_only [C-ACME-01, C-ACME-01.m2],
  out_only [o1, o2], no_result [n1, n2].
- 09t lane folders made as `lane.v2`, `l2`, `l10`, `a`, `B`, each with a complete p1 → keys in the order B, a, l10, l2,
  lane.v2.
- 09u more lines that are no result line, one fault each (all in no_result): an underscore, letter or digit glued to a
  count or a word on its outer side only: `x3 passed`, `_3 passed`, `3 passed_`, `3 passed7`, `xFailures: 1`,
  `7errors=2`, `_errors=2`, `errors=2x`, `errors=2_`, `7pass 3`, `_pass 3`, `pass 3x`, `pass 3_`; a line break or
  another white space where the doc allows spaces or tabs only: `12\npassed`, `Failures:\n1`, `3\rpassed`,
  `3\fpassed`, `3\u00a0passed`; letters or digits outside ASCII: `\u0663 passed` (an Arabic-Indic digit),
  `1 pa\u017f\u017fed` (long s, no ASCII s); a count of zeros: `000 failed`.
- 09v more result lines, one complete fault each (all in pairs): leading zeros `007 passed`; a letter outside ASCII,
  which glues to nothing, `\u00e93 passed`, `failed 3\u00e9`, `1 passed\u00e9`; tabs as separators `12\tpassed`,
  `failures\t=\t2`, `pass\t\t2`; the outcome words 09g leaves out `2 passes`, `1 fail`, `3 fails`, `1 failing`.
- 09w what blank means and how bytes read, each fault beside a good partner (a diff or `2 passed`): a patch of
  `\v\f\u00a0\u2003` and a newline → out_only [w1]; an output of `\r\n\v\f\u00a0` and a newline → patch_only [w2]; a
  patch of two bytes that are no UTF-8 and a newline (each byte reads as U+FFFD, so the patch holds text) and a patch of
  plain words, `swap the limit from 1 to 2`, with no diff mark → pairs [w3, w4].
- 09x ids cut by the suffix alone: `output.out` with `output.patch` → pairs [output]; `a.out.b.out` of `1 failed` alone
  → out_only [a.out.b]; `c.patch.d.patch` alone → patch_only [c.patch.d]; `q.PATCH` with `q.OUT` (upper case) → in no
  list.

Control rows (added for control runs; they live in `skills/truth-telling/scripts/test_loop_glue_b_controls.py`, which keeps
its own row names S01 to S16; each runs `python3 -I <script> <dir>` on a lane `x` and compares lane x's value as a whole
object; a list not named is `[]`):
- S01 `control-unmutated.patch` of 0 bytes with `control-unmutated.out` `1 passed` → controls [control-unmutated].
- S02 `p` complete (`2 passed`), `q.patch` with a diff alone, `killrow-control.patch` of 0 bytes with `killrow-control.out`
  `3 passed` → pairs [p], patch_only [q], controls [killrow-control].
- S03 a patch of spaces, tabs, `\r` and newlines with `control-w.out` `1 failed` → controls [control-w]; S04 a patch of
  `\v`, `\f`, a space and a newline with `control_u.out` `error: 1` → controls [control_u] (each id with its own `.patch`).
- S05 `control-m.out` `1 passed` and no `control-m.patch` → out_only [control-m] (no control without a patch file).
- S06 `control-n.patch` of 0 bytes with `control-n.out` `collected 3 items` → no_result [control-n].
- S07 `control-b.patch` of 0 bytes with `control-b.out` of a space and a newline, and `control-z.patch` of 0 bytes alone →
  no list.
- S08 `control-l.patch` a symbolic link to an empty file outside `<dir>`, beside `control-l.out` `1 failed` → out_only
  [control-l] (lstat).
- S09 `control-d.patch` a folder beside `control-d.out` `1 passed` → out_only [control-d].
- S10 `control-r.patch` of the one character `x` with `control-r.out` `1 passed` → pairs [control-r] (a patch with text is
  no control, whatever its size or its name).
- S11 controls `a.control`, `a-control`, `Control` and `control`, each a 0-byte patch with `1 passed` → controls
  [Control, a-control, a.control, control] (code-point order, each id once).
- S12 two controls (`control-unmutated`, `killrow-control`, each a 0-byte patch beside an output with `N passed`) beside
  four complete faults f1 to f4 → pairs [f1,f2,f3,f4], controls [control-unmutated, killrow-control], out_only [].
- S13 the planted fault whose patch came out blank: `f1.patch` of 0 bytes with `f1.out` `3 passed`, and `j.patch` of
  spaces and a newline with `j.out` `2 passed` → out_only [f1, j], controls [] (the lane check then counts both as missing
  faults, C-GLB-06 r8: `2 saved faults without a complete run`, as in W05: the lane reads unchecked).
- S14 names that only hold the letters, each a 0-byte patch beside `1 passed`: `uncontrolled`, `controller`, `controls`,
  `control2`, `2control`, `xcontrol` → out_only [2control, control2, controller, controls, uncontrolled, xcontrol],
  controls [].
- S15 names that hold the word, each a 0-byte patch beside `1 passed`: `CONTROL`, `Control_2`, `a.control.b`, `control.v2`,
  `x-control`, `control\u00e9` → controls [CONTROL, Control_2, a.control.b, control.v2, control\u00e9, x-control] (code-point
  order: case and the ASCII-only boundary; a letter outside ASCII glues to nothing, as in 09v).
- S16 names that hold the word beside U+017F (long s) or U+212A (Kelvin sign), each a 0-byte patch beside `1 passed`:
  `ſcontrol`, `controlſ`, `Kcontrol`, `controlK` → controls [controlſ, controlK,
  ſcontrol, Kcontrol] (code-point order). The two characters fold to `s` and `k` in a Unicode-aware case-blind
  match, but they are no ASCII letter, so each leaves the word bounded.

**Violation.** A fault in two lists or in the wrong one; a blank or result-less output counted as run; a symbolic link,
a dot name or another file counted; a file the script cannot read, or a folder named like a file, counted as a file or
thrown on; an id cut by anything but its suffix; a list unsorted or with repeats; a lane missing or extra; anything
else on stdout; a control listed in out_only, or in out_only as well as controls (S01); an id with a missing, linked,
folder or non-blank patch listed as a control (S05, S08, S09, S10); a blank patch with no result line or no output listed
as a control (S06, S07); controls out of code-point order or repeated (S11); a blank patch beside a result line listed as
a control under an id that is no control name (S13, S14), or left in out_only under one that is (S01 to S04, S11, S12,
S15, S16).
**B_f.** The rows with the script absent (today) → red; a sample script with each fault below. **B_o.** The first real
round's runs folder: the orchestrator runs the script on it and checks each lane's pairs against the judge's coverage by
hand (E4, outside the tests).
**Mutants.** non-empty read as `size > 0` (09d and 09e red; 09f's empty files read alike under both); a result line as any digit (09h), as any outcome
word without a count (09h `passed`), with N ≥ 0 (09h `0 passed`), case-sensitive (09g `4 Passed`, `ERRORS: 3`), without
the outer-side tests (09h `3passed`, `bypassed 3 checks`, `13 passengers`, `pass_count 3`), without the third form (09g
`# pass 2`) or without `:`/`=` (09g `failures=2`); symbolic links followed (09k, 09l); dot names kept (09k, 09l); lists in
file-system order (09i); lanes unsorted (09j); a strict decode that drops the file (09n); ids cut at the first dot
(09o); an id with neither file put in `no_result` or `patch_only` (09p); an uncaught error on an unreadable file (09q);
an unreadable file read as text (09q); an uncaught error on a folder named like a file (09r); a folder named like a file
read as a file (09r); ids sorted case-blind (09s); ids in natural order (09s); ids in file-name order (09s); lanes sorted
case-blind (09t); lanes in natural order (09t); a lane name cut at the first dot (09t); each outer-side test dropped
alone, by form and side (09u); an outer-side test without `_` (09u); an outer-side test without digits (09u); a
separator of any white space across lines (09u); a separator of any white space within a line (09u); a separator that
takes the no-break space (09u); Unicode flags (09u); Unicode digits as a count (09u); a zero run read as a count (09u); a
separator of spaces only (09v); a count without leading zeros (09v); a shorter outcome-word list (09v); outer sides
tested with Unicode word characters (09v); blank tested without the other white-space characters (09w); bytes dropped,
not replaced (09w); bytes read as Latin-1 (09w); a patch that must hold a diff mark (09w); ids cut by `rstrip` (09x); ids
cut by `replace` (09x); a suffix test blind to case (09x); null-oracle: one expected id moved to another list. Control
runs: a control for a missing patch too (S05); a control kept in out_only as well (S01); a symbolic link followed (S08);
only a 0-byte patch read as empty (S03, S04); a control without the pairs rule, so a non-blank patch reads as one (S10,
S02); a result line not needed for a control (S06); every blank patch with a result line a control, the name ignored (S13,
S14); a name test on the start of the id alone (S02, S12, S15), on its end alone (S01, S15), or without the word bounds
(S14); a name test that is case-sensitive (S15) or lets a letter or digit glue (S14); a case-blind match that folds beyond ASCII, so U+017F and U+212A glue to the word (S16);
`_` read as gluing (S04, S15).
**Tautology.** The expected lists come from the folder the test built and this section's rules, never from the
script's output; every form and every near-miss line has its own fault id, so a wider or narrower result-line rule
moves exactly that id. The result line is a weak signal by design (a fake file passes, R1 of §2); the claim pins what it
reads, not that a run was real.
**Today.** red (no script).

#### C-GLB-10 · judge_runs_check.py refuses a folder it cannot count with exit 2, and only reads

**Predicate.** (a) No argument, or more than one → exit 2. (b) `<dir>` missing, not a folder, or not readable → exit 2.
(c) `<dir>` readable with no lane (C-GLB-09's lane rule) → exit 2. (d) A lane folder the script cannot list → exit 2. On
exit 2 stdout is one line holding one JSON object `{"ok": false, "error": "<token>: <detail>"}`, token `usage`,
`no_dir`, `no_lane` and `unreadable_lane` for (a) to (d). The script never exits with another code than 0 or 2 on these
rows and never prints `Traceback`. (e) On exit 0 stderr is empty. (f) It reads only: after any run, every path under
`<dir>`, the cwd and HOME keeps its type, size, mode, mtime and bytes, and no path appears. (g) Two runs print the same
bytes; the output does not depend on the cwd. (h) Its text imports only standard-library modules (`sys.stdlib_module_names`);
names none of `subprocess`, `os.system`, `os.popen`, `os.exec`, `os.spawn`, `pty`, `multiprocessing`, `shutil`,
`tempfile`; and opens no file for writing (no `open(` with a `w`, `a`, `x` or `+` mode, no `.write(`, `os.remove`,
`os.unlink`, `os.rmdir`, `os.mkdir`, `os.makedirs`, `os.rename`, `os.replace`, `.write_text(`, `.write_bytes(`,
`.unlink(`, `.mkdir(`, `.touch(`). (i) Its lines hold no run data: no hit of C-GLUE-11's classes (a) to (e) (read with
the family `C-GLB-<digits>` in place of `C-GLUE-<digits>` and this doc's name in place of slice A's), and the agnostic
check (`agnostic_check.py --root . --deny <the user's list>`, from the plugin root) exits 0. Class (d) reads a shebang
line (`#!` and the env program under the usr root) as a machine path, so the script carries none; it runs as
`python3 -I <script>`.
**Scope** the new script. **Evidence** E1 + E3.
**Rows.** 10a no argument; 10b two arguments; 10c `<dir>` missing; 10d `<dir>` a file; 10e `<dir>` empty; 10f `<dir>`
holding only a file, a dot folder and a symbolic link to a folder; 10g `<dir>` with mode 000 (restored after; a user that
mode 000 does not shut out, such as root, reads the row red, never a skip); 10h lane x with mode 000 beside lane y
(restored after; same note); 10i 09a's folder → stderr empty, one stdout line; 10j each refusal row → its token, no
`Traceback`; 10k the tree, cwd and HOME before and after 09a and 10h → unchanged; 10l 09a twice → the same bytes; 10m
09a from two cwds → the same bytes; 10n the text rules of (h); 10o the run-data rules of (i); 10p every row of 09 that
exits 0 (09a to 09x) → stderr empty, one stdout line; 10q each refusal row (10a to 10h) run twice from two cwds → the
same bytes.
**Violation.** Exit 1, a traceback, stderr text on an exit 0, another token, a refusal line that changes between
runs or cwds, an exit 0 on a folder it cannot count, any change under the folder,
cwd or HOME, a process started, a non-stdlib import, a write call, a run-data hit, the agnostic check exiting other than
0 (a missing deny list exits 2: red, never a skip).
**B_f.** The rows with the script absent → red (`python3` exits 2 with a traceback-free "can't open file" message, so
10a to 10h read red on the missing JSON line); a sample with each fault.
**Mutants.** an empty `<dir>` printing `{"ok": true, "lanes": {}}` with exit 0 (10e); exit 1 on usage (10a, 10b); an
uncaught error on the unreadable lane (10h: a traceback); the folder test by `exists` alone (10d); a run log written next
to `<dir>` (10k); a `subprocess` import (10n); a planted run id, commit-like word and machine path (10o, one each);
stderr text on a row that exits 0 (10p); a refusal line that carries a clock or the cwd (10q); null-oracle: one token
perturbed.
**Tautology.** The tree snapshot covers bytes and stat data, so a write that restores the bytes still reads red on the
mtime; the text rules are a proxy (T4) that pairs with the snapshot (E1); each refusal has its own row, so one generic
exit code cannot pass; the quiet rule (e) and the same-bytes rule (g) read over every row that can break them (10p, 10q),
so a script that stays quiet or steady on 09a alone reads red.
**Today.** red (no script).

#### C-GLB-11 · Without blind_lens, or with false, execute runs exactly as today; a non-boolean throws first; the one new arg is the only new read

**Predicate.** (a) For each row, EX run with blind_lens absent, `false`, or present with the value `undefined` gives a
record equal to EX₀'s for the same row, whole (labels in order, each call's prompt and opts, threw and threw_name, logs,
`returned`). (b) blind_lens present and neither `true` nor `false` → the run throws `execute: blind_lens must be true or
false`, `threw_name` Error, with zero calls and no log line; a row that also fails one of EX₀'s checks (missing args, a
bad unit, a bad legacy_handoff) throws EX₀'s message for that row. (c) `blind_lens: true` passes the check: the first call is
`anchor:start`. (d) Every key a run reads from `args` (the args Proxy) is one of the nine names of C-GLUE-03 (e) or
`blind_lens`, and from a unit only `key`, `spec` and `test_ids`; EX's text reads `blind_lens` only as `args.blind_lens`
or `args["blind_lens"]` (or with single quotes), like the nine (no destructuring, alias or spread of args), with slice
A's scanner and EX₀'s nine names as its oracle.
**Scope** EX. **Evidence** E3 + E1; (d) also the text.
**Rows.** 11a C-HAN-09's 09b shape (u1 alone, spec blocked in three rounds) in the three runs; 11b slice A's 01a shape
(three units) with `false`; 11c a tamper row (`guard:impl:u1` answers another worktree digest) with `false`; 11d an
anchor refusal (`no_head`) with `false`. Bad: 11e `null`; 11f `"true"`; 11g `1`; 11h `0`; 11i `""`; 11j `[]`; 11k `{}`;
11l `"false"`. Order: 11m `repo` missing and `"x"` → EX₀'s missing-args message; 11n a unit without test_ids and `"x"` →
EX₀'s unit message; 11o `legacy_handoff: "yes"` and `"x"` → EX₀'s legacy message. Good: 11p `true`. Reads: 11q every row
of C-GLB-11, -12 and -13.
**Violation.** Any difference with blind_lens absent or false; a bad value that reaches a call, gets coerced (`"true"` or
`1` read as true, `null` as absent) or refused after a call or a log line; another message, or a thrown value that is no
Error; `true` refused; an absent value that runs the lens; a read of a key outside the ten.
**B_f.** The bad rows on EX₀ (it reads no blind_lens: each runs on) → red; samples that read `null` as absent (11e), read
truthiness (11f, 11g), put the check after anchor:start (every bad row), put it before EX₀'s checks (11m, 11n, 11o), add
a blind call for `false` (11a to 11d), read `args.blindLens` or a second new key (11q).
**Mutants.** the samples above; a destructured read `const { blind_lens } = args` (the text half); null-oracle: one
status of 11a's expected row perturbed. The edges: another message, a string thrown in place of an Error, or a log line
before the refusal (11e, 11l); `true` refused with the bad values (11p); an absent blind_lens that runs the lens (11a);
the check after the unit check or after the legacy check, so a row that fails one of EX₀'s checks gets the new message
(11n, 11o); a read of a unit key outside the three (in every run, or in a `true` run only), the own keys of args, a
spread or an alias of args, a second new key in a `true` run (11q).
**Tautology.** The halves of (a) hold today (EX₀ against EX₀), so the test pairs them with 13a (red today). The Proxy
records an absent key's read too, so a build that reads nothing new for absent rows but more for `true` rows still reads
red in 11q. This claim replaces C-GLUE-03 (e) for the one new name (the table near the header); C-HAN-09 stays green
beside it.
**Today.** (a), (c) and (d) hold (EX₀ reads no blind_lens at all); (b) red (every bad row runs on); the holding halves
pair with 13a.

#### C-GLB-12 · With blind_lens true, one authors relay picks the blind model from the handoff's authored_by, or the run refuses before any builder

**Predicate.** With `blind_lens: true` and an anchor that holds: right after `anchor:start` (and before any builder
call), the record holds one call labelled `blind:authors`, model `sonnet`, effort `low`, no phase, schema J(AS), prompt
the authors relay's (§0.1), holding no anchor digest (C-HAN-01 (d)); EX still holds exactly one `String.raw` literal. Then,
from its answer a: when a is no object, `a.process_exit !== 0` (strict: `false`, `"0"`, null and a missing key refuse) or
a holds no own key `authored_by` → the run throws an Error (`threw_name` Error, as EX₀'s own refusals do) with the message
`execute: blind lens refused: no_answer`; when AB is no object, or `AB.tests` is no string holding a non white-space
character → an Error with `execute: blind lens refused: no_authors`; when every candidate matches a part of TP → an
Error with `execute: blind lens refused: no_model`. When several refusals hold, the first listed wins. A refusal ends the run before any builder call (the record: `anchor:start`, `blind:authors`; the logs: EX₀'s anchor
line alone). Otherwise the logs gain `blind lens on ${M}` right after `handoff anchored: …`, and every blind call runs on
M (C-GLB-13). An anchor refusal throws EX₀'s message and runs no authors relay. A legacy v1 anchor under
`legacy_handoff: true` holds like a v2 anchor: it gets the relay and the lens, and its anchor line keeps EX₀'s legacy
suffix. The program reads as EX₀'s anchor reads (replace refs off, every `GIT_*` variable dropped from its env), so a replace ref or a caller's `GIT_*` variable changes nothing it prints.
**Scope** EX. **Evidence** E3 + E1; 12u to 12w, 12ac and 12ad also E1 from git.
**Rows.** The row answers `blind:authors` with `{authored_by: X, process_exit: 0}` unless noted.
- 12a X {claims opus, tests opus, review sonnet} → M fable; 12b {claims fable, tests fable, review opus} → opus; 12c 12a
  plus `kill_rows_after_build: "sonnet"` → fable; 12d tests `"claude-opus-5-5"` → fable; 12e tests opus,
  kill_rows_after_build fable → sonnet; 12f tests `"opus+fable"`, kill_rows_after_build sonnet → no_model; 12g tests
  `"OPUS"` → fable; 12h tests opus, review fable → fable (review names no test author); 12i claims fable, tests opus →
  fable; 12s tests opus and a key `tests_lane_b: "sonnet"` → fable; 12t tests opus and `notes: {"x": 1}` → fable (a
  value that is no string adds no part); 12t2 {claims opus, tests fable, review sonnet, notes: {"model": "opus"}} →
  opus; 12ab {claims opus, tests sonnet, review opus} → opus (only sonnet is taken). Edges of the match and the split,
  each read the way the rule reads it: 12d also tests `"opu"` → fable (a part inside a name matches too) and `"opus,
  sonnet"` → fable (the split leaves an empty part, which matches nothing); 12g also tests `"op.us"`, `"op_us"`,
  `"op-us"` and `"op5us"` → opus (a dot, an underscore, a dash and a digit stay inside a part) and `"opu:s"` → fable (a
  colon cuts the value); 12t also tests sonnet and `notes: ["opus"]` → opus (a list adds no part either).
- 12j tests `""` → no_authors; 12k no tests key → no_authors; 12l tests `7` → no_authors; 12m X null → no_authors; 12n X
  `["opus"]` → no_authors; 12j also tests holding only a no-break space and an em space → no_authors, and tests `""`
  with kill_rows_after_build `"opus fable sonnet"` (no model left) → no_authors (the first listed refusal wins).
- 12o the relay answers null → no_answer; 12p process_exit 1 → no_answer; 12q no authored_by key → no_answer; 12r the
  answer is a list → no_answer; 12o-err 12o's setup read as a thrown value: throws `execute: blind lens refused:
  no_answer`, `threw_name` Error, the value an instance of Error, labels `anchor:start`, `blind:authors`; 12p also process_exit `false`, `"0"`, null and no process_exit key (12a's authored_by
  each) → no_answer, and process_exit 1 with X null, with tests `""`, or with every candidate taken → no_answer (it
  comes before no_authors and no_model).
- Integration (the row answers `anchor:start` with a temp git repo's commit and path, and the stub runs the authors
  relay for real): 12u the commit holds the handoff with 12a's authored_by → the answer {authored_by: 12a's object,
  process_exit: 0}, M fable; 12u also with kill_rows_after_build fable and a `notes` object added → the whole object
  comes back, every key and the object included, M sonnet; 12v the handoff at that commit holds text that is no JSON →
  authored_by null → no_authors; 12w anchor:start names a path that does not exist at that commit → null → no_authors;
  12ac the repo holds a replace ref from the committed handoff's blob to a forged one (tests fable, so the pick would
  change) → 12u's answer, 12a's authored_by, M fable; 12ad the caller's environment holds one `GIT_*` variable per case
  (the answer stays 12a's authored_by, M fable, in each): `GIT_DIR` with `GIT_WORK_TREE` (a second repo holding a
  forged handoff at the same path and none of the real repo's objects), `GIT_OBJECT_DIRECTORY` (that repo's store),
  `GIT_ALTERNATE_OBJECT_DIRECTORIES` (that store added), `GIT_INDEX_FILE`, `GIT_NAMESPACE`, `GIT_CONFIG_PARAMETERS`
  and `GIT_CONFIG_COUNT` (each turning replace refs on, with a replace ref in the repo),
  `GIT_REPLACE_REF_BASE` (the replace ref under that base).
- 12x position and opts (12a) → labels `anchor:start`, `blind:authors`, `implement:u1`, …; 12x also a legacy v1 anchor
  (`legacy_handoff: true`) → the same labels, the anchor line with its legacy suffix; 12y a refusal (12f) → two calls,
  zero builder calls, the anchor log alone; 12z the log line `blind lens on fable` right after the anchor line (12a);
  12aa EX's text holds one `String.raw`.

**Violation.** No relay, two relays, the relay after a builder; the blind model named by a test author; a refusal after a
builder call, with another code, in another order than no_answer, no_authors, no_model, or none when the rule says so;
review or claims counted as a test author; a key whose value is no string (a list included) counted; a match or a split
that differs from the rule's at an edge (a part inside a name, an empty part, a character the split keeps or cuts); a
process_exit check looser than the number 0; a refusal thrown as no Error (a bare string, a TypeError, a plain object that only names itself
Error: a caller reads `e.message` off an Error); no relay for a legacy v1 anchor; a program that drops a key of the
committed authored_by; a program that reads through a replace ref or a caller's `GIT_*` variable; an anchor digest in the relay prompt; a second `String.raw`.
**B_f.** The rows on EX₀ (no relay, three lenses) → red; samples with each fault.
**Mutants.** the candidates as fable, opus, sonnet (12ab: fable instead of opus) or as sonnet, opus, fable (12a: sonnet
instead of fable); exact-name matching (12d, 12g: opus picked); the review key counted (12h: sonnet instead of fable);
the claims key counted (12i: sonnet instead of fable); `kill_rows_after_build` ignored (12c: no change, so 12e reads it:
fable instead of sonnet); a blank tests value taken (12j); a value that is no string read through J (12t2: sonnet
instead of opus); two refusal codes merged (12o and 12m read alike); the relay run with a phase; the relay after the
first builder call (12x); a second `String.raw` for the program (12aa); a refusal thrown as a bare string, as a TypeError or as a plain object named Error in place of an
Error, each of the three codes (12o-err, 12j, 12f); null-oracle: one expected model perturbed. The
edges: a match by prefix only or one that keeps empty parts (12d); a split that keeps no dot, no underscore, no dash or
no digit inside a part, or cuts at white space and a few marks only, at every non-word character, or keeps letters
alone (12g); a blank test that counts a no-break space or an em space as text, and the no_model check run before the
no_authors check (12j); a process_exit check that reads any falsy value, a loose zero, a positive number alone or a
missing key as passing, and the no_authors or the no_answer check run in another place in the order (12p); a list value
counted as a part (12t); no relay for a legacy v1 anchor (12x); a program that keeps string values only, or only claims,
tests and review (12u); a program whose git call lets replace refs on (12ac), one that keeps the caller's `GIT_*`
variables (12ad), one that drops only some of them (12ad: `GIT_OBJECT_DIRECTORY` stays).
**B_o.** The plugin's own committed handoffs, read at HEAD by the program the build writes:
`docs/specs/loop-glue-handoff.json` (tests opus, kill_rows_after_build sonnet) → M fable;
`docs/specs/pipeline-config-handoff.json` (tests fable) → M opus.
**Tautology.** Each candidate wins in some row and loses in another; each refusal code has rows that reach it and no
other; the integration rows read a real git object, so the program cannot fake its read; 12ac and 12ad plant the forged
copy where a program that trusts a replace ref or a caller variable would read it, with a pick that differs from 12a's.
Every refusal row checks the kind of thing thrown too (the Error: the name and an `instanceof Error` test, not the
text alone), so a build that throws the right text as a string, a TypeError or a look-alike object reads red in it;
the test file lists the mutants by name (a descriptor that drops one reads red). Each edge row (a part inside a
name, an empty part, a kept or cut character, a process_exit value, a pair of refusals, a list value, a legacy anchor,
an extra key of authored_by) gives a different answer under the nearest wrong rule, so a build with that rule reads red
there; the mutants above plant each one.
**Today.** red.

#### C-GLB-13 · With blind_lens true, a fourth lens runs after the three in every round; its FAIL-OPEN findings block, the rest become notes

**Predicate.** With `blind_lens: true` and M chosen (C-GLB-12): (a) in every lens round of every unit, right after the
`verify:tests:<key>[:r<r>]` call, one call labelled `verify:blind:<key>` plus `:r<r>` when the round r > 0, model M,
effort `high`, phase the unit's key, schema J(BS), prompt BLIND(u, s_r) + later_i + (when r > 0 and the blind lens
answered non-null for this unit before: SCOPED(r, F_r, this unit's last non-null blind answer, raw)), s_r and F_r being
the summary and the fixer's commits every lens of that round gets; later_i comes in every round, before SCOPED. (b) The
blind lens adds V_blind(v) of its answer to the round's
blocking and minor lists, after the three lenses' items. (c) Against EX₀(row′): every call other than the authors relay,
the blind calls and the `verify:tests` calls of rounds r > 0 equals EX₀(row′)'s call of the same label (the `fix:`
prompts with their blocking and minor lists included); a `verify:tests` prompt of round r > 0 equals EX₀(row′)'s with
`Your previous verdict was: ${J(A′)}.` read as `Your previous verdict was: ${J(A)}.` (A the tests lens's own answer of
the round before, A′ its merged form); the labels equal EX₀(row′)'s with `blind:authors` after `anchor:start` and each
blind call after its `verify:tests` call; `returned` equals EX₀(row′)'s whole (statuses only implementer_failed,
failed_test_tamper, blocked, verified); the logs equal EX₀(row′)'s with `blind lens on ${M}` after the anchor line and
each round line's `3 verdicts` read as `4 verdicts`. (d) A unit that stops before its lenses (implementer_failed,
failed_test_tamper after implement) holds no blind call.
**Scope** EX. **Evidence** E3 + E1.
**Rows.** The three lenses answer PASS, the blind lens `{findings: [], evidence: "stub"}` and the authors relay 12a's
answer (M fable) unless noted.
- 13a one unit; blind answers `{findings: [], evidence: "stub"}` → labels anchor:start, blind:authors, implement:u1,
  guard:impl:u1, verify:spec:u1, verify:rules:u1, verify:tests:u1, verify:blind:u1; `verified`; the round line `u1: round
  0 — 4 verdicts, 0 blocking`.
- 13b blind answers one FAIL-OPEN finding in every round → `blocked` after two fix rounds (twelve lens calls); blocking
  holds `{file, problem: "FAIL-OPEN: …", required_fix}`; each fix prompt equals EX₀(row′)'s.
- 13c a GAP and a FAIL-CLOSED finding only → `verified`; minor `["GAP: a.py: …", "FAIL-CLOSED: b.py: …"]`; 13c also an
  extra key on each finding and on the answer → the same notes, `verified` (an extra key changes nothing).
- 13d blind answers null in every round → `blocked`; the item `blind reviewer returned nothing`; 13d also two units,
  u1's blind lens finding nothing and u2's answering null in round 0 → u2's round 1 blind prompt holds no SCOPED (u1's
  answer never counts as u2's prior).
- 13e blind answers the stub's PASS verdict (no findings key) → `blind reviewer answer unreadable` (open question 3's
  route: a blind answer in the old shape never reads as a pass).
- 13f a tag `MAYBE`; 13g a finding without `file`; 13h findings `"none"` → each `blind reviewer answer unreadable`; 13f
  also a tag `fail-open` in lower case (a tag matches by its exact string); 13g also a finding without `problem` or
  without `required_fix` beside a good GAP finding, a null entry beside a good one, and a `file` that holds the number 7
  → the same item in every round (one bad entry spoils the answer), `blocked`.
- 13i three units (slice A's 01a: u1 [a1], u2 [b2, b1], u3 [c1]) → u1's blind prompt ends with `\n` + RULE([b2,b1,c1]),
  u2's with `\n` + RULE([c1]); u3's carries no rule; 13i also u1's blind FAIL-OPEN in round 0, then nothing → u1's round
  1 blind prompt keeps its rule and carries SCOPED after it.
- 13j blind FAIL-OPEN in round 0, then `{findings: []}` → round 1's blind prompt ends with SCOPED(1, F_1, round 0's raw
  answer); `verified`; 13j also FAIL-OPEN in round 0 and a second, different one in round 1, then nothing → round 2's
  SCOPED carries round 1's raw answer; FAIL-OPEN in round 0, null in round 1, then nothing → round 2's SCOPED carries
  round 0's raw answer (a null answer never replaces the prior).
- 13k `reviewModel: "acme-big"` → the blind model stays M (fable).
- 13l `implement:u1` answers null → `implementer_failed`, no blind call (the authors relay ran); 13m `guard:impl:u1`
  answers another digest → `failed_test_tamper`, no blind call.
- 13n spec BLOCK and a blind GAP → blocking holds the spec item only; minor ends with the GAP note.
- 13o two FAIL-OPEN findings and a GAP in one answer → blocking holds the two in finding order after the other lenses'
  items.

**Violation.** A round without the blind call, two, or one before tests; another model, effort, phase, schema or label;
the prompt off by a byte (BLIND, the later rule, SCOPED with another prior); a FAIL-OPEN finding as a note, a GAP or
FAIL-CLOSED finding as blocking; a null or ill-formed answer read as a pass; blind items before the other lenses'; a
fifth status; the round line counting 3.
**B_f.** The rows on EX₀ (three lenses) → red; samples with each fault.
**Mutants.** the blind lens before tests (13a); only in round 0 (13b); the tests prior in its SCOPED (13j); no later rule
(13i); FAIL-CLOSED blocking (13c); GAP blocking (13c, 13n); FAIL-OPEN as a note (13b); a null answer read as `[]` (13d);
the stub's PASS read as a pass (13e); an unknown tag read as GAP (13f); the problem without its `FAIL-OPEN: ` prefix
(13b); the blind items first (13o); a status `blocked_by_blind` (13b); the round line's count taken from the three
lenses alone (13a: `3 verdicts`); null-oracle: one word of BLIND perturbed. The reading and the prior: a tag matched
without its case, for blocking or for notes alone (13f); an answer with an extra key read as unreadable (13c); a check
dropped from the readable shape, whether the problem, the fix, the object test of a finding or the type of the file
(13g); one readable finding taken as enough for the whole list (13g); a prior shared by every unit (13d); the SCOPED
text placed before the later rule, or the later rule kept to round 0 (13i); a prior that keeps the first non-null
answer, or one that a null answer resets (13j).
**Tautology.** EX₀(row′) carries the same flattened lists through EX₀'s own code, so the fix prompts, the rows and the
statuses come from today's text, never from the build; the one place row′ differs (the tests lens's prior) has its own
exact rewrite. 13e closes the shape gap: the house stub's default lens answer has no findings, so a build that reads it
as a pass reads red. Each edge row (an extra key, a second unit, a lower-case tag, one bad entry in a good list, a
fix-round prompt with both rules, a prior that changes or goes null) has an answer that differs under the nearest wrong
rule, so a build with that rule reads red there; the mutants above plant each one.
**Today.** red.

#### C-GLB-14 · Both SKILL.md files name the change where their args and lenses sit, and the blocked section names the test-author route

**Predicate.** (a) In `skills/truth-telling/SKILL.md`, in the one section from `## Step 1` to the next `## ` heading, the
first fenced block that holds `truth-loop.workflow.js` holds, on its lines from the first one holding `args:` to the
block's end, each of `judge_round`, `judge_cap`, `judge_base_sha` and `judge_runs_dir` as a whole word. (b) In
`skills/execute/SKILL.md`, in the one section starting `## Step 2`: (b1) the first fenced block, from its first `args:`
line to the block's end, holds `blind_lens` as a whole word; (b2) a table row (a line starting `|`) holds `blind_lens` as
a whole word and a word starting `lens` in any case. (c) In the same file, in the one section whose heading starts
`## Blocked`, one line holds, as whole words in any case, `blocked`, `blocking`, `test author` or `test-author`,
`relock` or `re-lock`, and `orchestrator`. Step headings read as in C-GLUE-12: no digit may follow the step number, so
a Step 10 heading starts no section of step 1; the Blocked heading reads as a plain start. The sections and fenced
blocks come from test_handoff_anchor.py's readers (imported, never copied).
**Scope** the two SKILL.md files. **Evidence** E3.
**Rows.** 14a the live files after the build: (a), (b) and (c) hold. 14b SK₀ (git show at the base, full sha256 checked):
the checks say NO for exactly the four names, `blind_lens` twice and the line, and every word C-GLUE-12 and C-HAN-10 read
stays. 14c a copy of the built truth-telling file with `judge_runs_dir` renamed `judge_runs_dirs` (every occurrence) →
it misses exactly `judge_runs_dir`.
**Violation.** A name only in prose or another block; `blind_lens` only in the args line or only in the table; the
route line outside `## Blocked`, split over two lines, or missing a word; a second section of a name.
**B_f.** A text the test writes with the three sections and their words, each word cut in turn (that part red; uncut,
every part green). **B_o.** SK₀, today's real files (every part red).
**Mutants.** each of the four names missing; `blind_lens` missing from the block, from the table; the route line without
`relock`, without `orchestrator`, moved to `## Step 3`; a plural (`judge_caps`); null-oracle: one expected name
perturbed. Controls, each green: the line in capitals; `re-lock` and `test-author` spellings; `lenses` in the row.
The known-bad file adds faults of its own, one for each route the Violation paragraph names and the nulls of §0.4; the
test file lists them by name, so a file that drops one reads red (R10).
**Tautology.** A text check is a proxy (T4): the behaviour lives in C-GLB-01 to -13; this claim keeps the orchestrator's
own steps in line with the code. C-GLUE-11's class rules (§0.6) read the same added lines, so the route line cites no
claim id. The row on SK₀ holds today, so it pairs with 14a.
**Residual (open).** Three words in one line prove no meaning (E4). The same proxy (T4) passes a text where the words sit
but do no job: a name only in a comment line inside the args block, a route line inside a code fence of its section.
It also passes a stale line: the design (open question 3, E-GLUEB-04) says the build updates the lines that say three
adversarial lenses, and the prose that counts the optional args ("Four optional args", its table) can stay at its old
count; (b2) asks only for a row that names the new arg. Default: wording gaps stay open (the I2 severity rule), and the
hand scan of the added SKILL.md lines (section 4 item 13(b) of the loop-glue claims) reads them.
**Today.** red.

---

## 2 · Loophole register (how a build could fake green, and which claim stops it)

| # | Fake-green route | Stopped by |
|---|---|---|
| 1 | A judge skips a lane's faults and reports them run | C-GLB-06 r7 (06l, 06m, 06ah) |
| 2 | A judge plants nothing in round 1 and reports a clean lane | C-GLB-06 r5 (06n) |
| 3 | A judge leaves a lane out of coverage, or names it twice | C-GLB-06 r1, r2 (06d, 06e, 06ae) |
| 4 | A judge reports planted 5, run 3, unrun 0: two faults vanish | C-GLB-06 r3 (06h; open question 2) |
| 5 | An unread or failed count reads as "0 saved, 0 run: fine" | C-GLB-06 r6 (06q to 06x) |
| 6 | The build trusts the judge's counts and skips the relay | C-GLB-05; C-GLB-06 (06m, 06ah) |
| 7 | An unknown or mis-cased tag reads closed, so a fail-open fault becomes a pick | C-GLB-07 (07h) |
| 8 | The child hands off at the cap with picks in its result (option (a) built by mistake) | C-GLB-07 (07d, 07e) |
| 9 | A round, a tag or the coverage list leaks into the facts (a new slot) | C-GLB-08 (08c, 08g) |
| 10 | Lane survivors stay out of the facts, so the review gate passes `judge_survivors` beside a throw | C-GLB-08 (08a) |
| 11 | Absent args change a prompt or schema, so cached steps re-run or drift | C-GLB-01, C-GLB-11 |
| 12 | A bad judge_round reads as absent: a round with no rules, coverage or count | C-GLB-02 |
| 13 | A frozen round plants anywhere (the wrong kind's words) | C-GLB-03 (03c to 03g) |
| 14 | The script counts a blank or result-less output as a run | C-GLB-09 (09c to 09h) |
| 15 | The script follows links to an old round's files | C-GLB-09 (09k, 09l) |
| 16 | The script writes, runs tests or reads exit 0 on a folder it cannot count | C-GLB-10 |
| 17 | The blind lens runs on the test author's model | C-GLB-12 |
| 18 | A blind FAIL-OPEN finding filed as a note, or a null or old-shape blind answer read as a pass | C-GLB-13 (13b, 13d, 13e) |
| 19 | A fifth execute status for blind blocks | C-GLB-11, C-GLB-13 (four statuses) |
| 20 | Run data pasted into the plugin | C-GLUE-11 (§0.6) for EX, TL and SKILL.md; C-GLB-10 (i) for the script |
| 21 | Tests take the build's own prompts as the expected value | §0.4 (TL₀, EX₀, SK₀ by git show; the S-row; row′) |
| 22 | A check over zero calls, zero lanes or zero lines passes | §0.4 counts; LANES never empty; C-GLB-10 (c) |
| R1 | Residual: a judge that writes fake patch and output files reads clean | open: the design's accepted cost (owner pick B over C) |
| R2 | Residual: a reused judge_runs_dir counts an older round's pairs | open: "fresh per round" is the orchestrator's duty; the code cannot see the folder |
| R3 | Residual: a judge that plants nothing anywhere and makes no folder gets exit 2, so every lane reads unchecked | fails closed (a false red); RUNS asks for every lane's folder |
| R4 | Residual: a lane survivor at the cap cannot be picked away; it clears only when a re-run runs and saves the lane | fails closed (the code re-checks every lane) |
| R5 | Residual: a runner that prints no count (unittest's `OK`, go test's `ok`) reads no_result | fails closed (open question 5) |
| R6 | Residual: the blind lens's "tests last" order stays a prompt rule | open: the design's accepted cost |
| R7 | Residual: a blind lens that writes in the repo after the last rules lens | open: the orchestrator's `git status` (execute SKILL.md Step 3) |
| R8 | Residual: a lane survivor in the facts rides a later pipeline run's carried text (C-TRUTH-32) as a mutant to judge again | adds an instruction, never a pass: the code re-checks coverage |
| R9 | Residual: judge_runs_dir inside another repo, or under a link into this one | open: the code compares text with the one repo it knows |
| R10 | Residual: a relay agent that invents the script's JSON | open: every relay's limit (the writeFacts echo pattern) |
| R11 | Residual: a test author recorded under a name that shares no part with a candidate | open: the rule reads names by parts (open question 3) |

---

## 3 · Out of scope
- E-GLUEB-03's option (a), picks in the facts and the review gate: its own design and sign-off.
- Any edit to truth_gate.py, gate_phase.py, pipeline.workflow.js, claims_check.py, write_handoff.py or check_handoff.py
  (each pinned above). The build's diff touches EX, TL, the two SKILL.md files and the new script only: a build-review
  item (the rules lens and the orchestrator read `git diff --stat`), not a test-time row. The pipeline passes none of the
  new args, so its child call keeps the C-TRUTH-31, -34 and -37 shapes.
- A round counter kept by the plugin, an automatic kill-row author, the spec-box phases (the design's non-goals).
- What a real judge or blind lens does with the words (E4); re-running each fault by script (option C, not picked).
- The freshness of judge_runs_dir and paths in other repos (R2, R9).
- E-GLUEB-05's route itself (a test-author round, a relock): a SKILL.md line only, no code.
- The quoted-path hand scan of each build's added SKILL.md lines (loop-glue claims §4 item 13(b)): the orchestrator's
  step before the build ships.
- Tenant and user isolation: one local user. The analogs here: D sits outside the repo and only the judge prompt and the
  count relay name it; a lane survivor names only its own lane; the authors relay reads only the anchored handoff at the
  anchored commit; the blind lens writes only in its own temp folder.

---

## 4 · Open questions for Mike (doctrine step 2: "Mike confirms"; each with the default these claims assume)
1. **C-GLUE-03 (e) against `blind_lens`:** E-GLUEB-04 adds an execute arg, and C-GLUE-03 (e), a listed tripwire, says
   execute reads no new arg; any read of `blind_lens`, even of an absent key, turns 52 locked test ids red (the table
   near the header). Default: C-GLB-11 (d) supersedes C-GLUE-03 (e) for that one name; after the build the execute-lane
   test author makes one retire commit (the build side allows `blind_lens`, the scanner's oracle keeps EX₀'s nine names)
   and relocks `docs/specs/loop-glue-handoff.json` in the same commit, with your OK on that relock.
2. **Two more lane rules than the design lists:** run + unrun ≠ planted, and any saved fault without a complete run
   (patch-only, output-only, no result line), each make a lane unchecked; a lane the count leaves out holds 0 saved
   runs. Default: yes to both (without the first, planted 5, run 3, unrun 0 reads clean: a fail-open).
3. **The blind model:** the first of opus, fable, sonnet that no test author matches; test authors = the string values of
   every authored_by key except claims and review (tests, kill_rows_after_build, …), split into name parts and matched by
   substring either way in any case; `tests` must name a model; nothing left, or no readable authors → a refusal before
   any builder; an answer in another shape than the blind schema blocks. Default: this rule.
4. **FAIL-CLOSED blind findings:** minor notes beside GAP (the design names only FAIL-OPEN as blocking), or blocking?
   Default: minor notes, each with its tag.
5. **The result line:** a whole number ≥ 1 next to an outcome word (pass, passed, passes, passing, fail, failed, fails,
   failing, failure, failures, error, errors; any case), as `<n> <word>`, `<word>: <n>`, `<word>=<n>` or `<word> <n>`; a
   file of only white space counts as empty; a runner that prints no count reads no_result (a false red, R5). Default:
   this rule.

Choices that stand as defaults, listed for the owner, who may reopen any (each fails closed or follows the letter):
judge_round 1 refuses judge_base_sha (a value round 1 would ignore) and judge_round ≥ 2 needs kill_sha (the frozen
diff's head); judge_runs_dir must be absolute, free of white space, normal, and neither the repo, inside it nor above it
(the only repo the code knows); the count relay ends with the KILL line like the four kill prompts, so a same-round
re-run never replays a cached count; the reason texts, their order and the owner-picks text with its ` · ` separator; a
lane named twice in coverage, or with a count that is no whole number, reads unchecked (one entry per lane, integer
counts: the schema's own words); the judge's log line counts every survivor of S; the truth-telling SKILL.md names four
args (the change request says three; the amended design adds judge_runs_dir); a judge tag other than the exact string
`closed` reads FAIL-OPEN; the script ignores dot names, links and other files, and a lane folder it cannot list exits 2;
the authors relay runs once per run; review counts as no test author. Review choices the re-check marked INVENTED, each
with a planted fault that can say NO, also stand as defaults: white space in a `why` reads as the JS `\s` set (06c-ws);
a bad `blind_lens` refuses with zero calls and no log line (C-GLB-11 (b)); when several blind refusals hold, the first
listed wins, in the order no_answer, no_authors, no_model (C-GLB-12); a blind refusal throws exactly an Error, never a
string, another error type or a look-alike object (C-GLB-12, kill rounds 1 and 2).

6. **Stale SKILL.md lines (C-GLB-14 Residual):** the execute SKILL.md says "three adversarial lenses" and the
   truth-telling SKILL.md says "Four optional args"; no row checks that the build updates them (design open question 3
   gives the builder that update), so a build can ship green with both lines unchanged (a false pass on prose only; no
   run reads them). A row in the static lane that reads both lines, or no rule, with a hand scan of the build's SKILL.md
   lines before it ships? Default: the hand scan (as slice A's item 13(b)); wording gaps stay open questions under the
   I2 severity rule.

7. **Owner picks after the truth loop** (2026-11-18: three judge rounds under the round cap, 5 → 4 → 0 survivors;
   the owner picked three questions in one selector, with a before/after example each; every pick equals its
   default, so no row changes): (a) item 3, the order opus, fable, sonnet stands, and the blind lens runs only on a
   run that passes `blind_lens`; (b) item 6, a hand scan: before the build ships, the orchestrator greps both SKILL.md
   files for the two stale strings and shows the output, and no row checks it; (c) the judge's sha note: the sweep
   rows try printable ASCII only, so a build that took a non-ASCII look-alike (a full-width digit, an accented letter)
   or a control character other than newline would pass every row; this stays an open gap. Items 1, 2, 4 and 5 keep
   their defaults without a pick: each fails closed or follows the design's letter, and item 1's retire commit and
   relock run as a test-author step after the build. Open residuals the last judge named, left as they stand and not
   picked: the child-args doc tie reads the whole claim section, so a row id cut from Rows but still named in the
   Mutants or Tautology prose still counts as defined; row 02j-inf keeps the placeholder cap 1 (its mutant test
   proves the Infinity hook); the list guards have a floor, since a cut that removes a check line, its MUTANTS names
   and its descriptor entries together reads green, and only a review of the test-file diff catches it.

8. **After the build** (2026-11-18): the execute loop ran three units in order (the counting script, the truth child,
   then execute with both SKILL.md files). The first two read verified. The third read `blocked` after two fix rounds,
   and its one blocking item named the test author: the authors relay's two guards (replace refs off, every GIT_*
   variable dropped from its env) sat in the code, yet no row planted a replace ref or a caller's GIT_* variable. A
   test author added rows 12ac and 12ad to C-GLB-12 (the design's test-gap route), the handoff was relocked on the
   tests alone, and the build stays as committed. Item 1's retire commit and the relock of
   `docs/specs/loop-glue-handoff.json` ran as a test-author step. A blind review on another model, which read only
   the design, these claims and the diff before its findings sat in a file, found 0 fail-open and 0 fail-closed over
   about 4,000 inputs, and four gaps, left open for the next revision of these claims (each fails closed or sits in
   wording only): (a) the counting script answers a lane folder it may read but not enter (mode 0444) with exit 0 and
   empty lists, and a top folder of that mode with `unreadable_lane`; C-GLB-10's rows plant mode 000 only, and the
   empty lists then differ from the judge's count, so the lane reads unchecked; (b) a file system that gives no entry
   type could raise past the script's refusals (a traceback, exit other than 0, which the child reads as every lane
   unchecked); (c) C-GLB-02 says a message holds no other name of N, yet each new arg's message echoes the bad value,
   so a value that spells another arg's name (`judge_runs_dir` given `runs/judge_round`) puts that name in the
   message; the code still names the right arg and still throws before any call; (d) row r4 puts a lane's `why` word
   for word into the survivors and the facts, while row 08g says a long `why` never reaches the facts-write prompt;
   the build follows r4 and both rows read green, so the next revision words the pair as one rule.

---

## 5 · Tests, fixtures and the claims map
- **Fixtures:** one descriptor per claim at `fixtures/known-bad/C-GLB-NN.<lane key>.json` holding every row this doc
  names (a rows-listed guard, R10: a row the list lacks, or a listed row the descriptor lacks, reads red), each with
  `why`, `setup`, `expect` and `today`, plus the claim's mutants. No absolute path of any machine (the tokens `@REPO@`
  and `@OUT@`); inner ids use invented families (`C-ACME-…`), never another id of this family.
- **Tests** cite `@claim C-GLB-NN` and carry the id in the test name; they import the stubs from
  `test_truth_child_changes.py`, `test_handoff_anchor.py`, `test_loop_glue_child_args.py` and `test_loop_glue_execute.py`
  (never a pasted copy), and C-GLUE-11's class readers from `test_loop_glue_static.py` for C-GLB-10 (i).
- **Claims map**, run from the repo root: `python3 -I plugins/truth-loop/skills/truth-telling/scripts/claims_check.py
  --root . --claims plugins/truth-loop/docs/specs/loop-glue-b-claims.md --tests <each new test file> --fixtures
  plugins/truth-loop/fixtures/known-bad --id-pattern 'C-GLB-[0-9]+' --map-out
  plugins/truth-loop/docs/specs/loop-glue-b-claims-map.json`. Before any test exists (an empty `--tests` folder) it
  reports the 14 claims as orphans without known-bad files, 11 pins and no drift (exit 1, expected; run 2026-11-17).
- **Run note:** the child-end file reads green on its samples only with both `TRUTH_CHILD_WORKFLOW` and
  `JUDGE_RUNS_CHECK` set (each to its sample); with the first alone, row 06ah reads red, because it runs the counting
  script itself.
- **The build edits EX and TL:** the round's execute loop runs from a copy of EX₀ kept outside the repo, and the round's
  truth child from TL₀ (as slice A did), so no builder edit reaches the run that judges it. The round's lanes run the §0.6
  files beside their own; the 52 superseded ids read red on the build until the retire commit.

## 6 · Lane split (test lanes run at the same time, one author each; claim ids disjoint)
| Lane key | Claims | New test file |
|---|---|---|
| child-args | C-GLB-01, -02 | `skills/truth-telling/scripts/test_loop_glue_b_child_args.py` |
| child-judge | C-GLB-03, -04, -05 | `skills/truth-telling/scripts/test_loop_glue_b_child_judge.py` |
| child-end | C-GLB-06, -07, -08 | `skills/truth-telling/scripts/test_loop_glue_b_child_end.py` |
| runs-check | C-GLB-09, -10 | `skills/truth-telling/scripts/test_judge_runs_check.py` |
| execute | C-GLB-11, -12, -13 | `skills/execute/scripts/test_loop_glue_b_execute.py` |
| static | C-GLB-14 | `skills/truth-telling/scripts/test_loop_glue_b_static.py` |
