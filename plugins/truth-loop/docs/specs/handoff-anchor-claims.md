# Handoff anchor — claims (truth-loop v2)

> source: ../../skills/truth-telling/references/TRUTH-TELLING-DESIGN.md sha256:7b77eef2d8a768f636027a2ac8467ae8ec55a081001638f1c82b9470f78b5196
> source: handoff-fixtures-claims.md sha256:bddf35f2389d7fa366e273333667f384e640400f02d57c0b294d8941e826f10b
> source: ../../skills/execute/scripts/check_handoff.py sha256:b25d071fed81bbf29fb3f151201ebe65579f5672262d131d2548ff22e1ff74fe

Written against the doctrine pinned above (the Loop; §2.2; T1, T2, T4, T5, T7, T9, T10, T12, T16; R1–R18; §4 rows 2, 5, 6,
13, 14, 25, 28, 29), handoff-fixtures-claims.md (0.1 shapes, 0.4 output, K0, Q4, Q5) and check_handoff.py (pinned: this
build leaves it byte for byte, and its one output line feeds the guard). The change request, frozen:
- known-test-gaps.md, row 2026-11-14: "a version-2 handoff rewritten to version 1 reads `"fixtures": "unlocked"`, ok
  true, exit 0, and the execute guard counts that as a pass"; suggested: "execute.workflow.js records the handoff
  file's own sha256 at start and the guard refuses any change to it; or claims Q5: anchor the handoff to its commit".
- handoff-fixtures Q4: "Should the execute loop itself refuse a legacy handoff for new builds, or name the marker in
  SKILL.md?" Q5: "Anchor the handoff to its own commit …, so a builder cannot rewrite a hash or the version?"

**Today** = base `0ab1a5a` of `truth-loop/v2`. Under change, named, not pinned:
`skills/execute/scripts/execute.workflow.js` (86 lines, sha256 `68ea3c6f4173db01f64351d28255a3f71b130ef83f8ae23d3971fce1d7befe43`; the guard at lines 12 and 37-41, called at 57
and 78) and `skills/execute/SKILL.md` (82 lines, sha256 `38247090a4739fc0b7889a0c975ffb4292490983a2c5446b0b41c76f70a4b5df`). Tests, fixtures and the map: §6.

**The choice: the anchor holds both** the handoff's bytes as committed at the commit the run starts on (read through
git) and their sha256, taken by a mechanical relay before the first builder call (a workflow script has no file,
process or hash call) and kept only in the workflow's memory. Why both (seen on scratch repos, git 2.52.0):
- **git alone lies to a builder who writes `.git`:** after `git replace <blob> <other>`, `git show HEAD:<path>` prints the
  other blob (`--no-replace-objects` prints the truth), and a builder can move HEAD. A digest in memory does not move.
- **A digest of the working copy alone pins whatever sat on disk:** today a run whose handoff held an uncommitted extra
  space went to `verified`, and so did a committed rewrite whose working copies were restored and hidden with
  `git update-index --skip-worktree`. The committed bytes make the anchor the reviewed handoff; comparing the index
  and HEAD copies at every guard run keeps a rewrite out of the merge.

**No flag joins check_handoff.py:** the anchor needs git reads the checker never makes, and a build may edit the checker
(handoff-fixtures §2 row 24).

---

## 0 · Shared definitions (every claim uses these words with exactly these meanings)

### 0.1 Words
- **repo**, **H**, **check script**: the args `repo`, `handoff` (relative to repo, or absolute), `check_script`. `repo`
  holds an absolute path (a default these claims pick: the orchestrator passes one; a relative `repo` fails closed, since
  git reads null after `cd <repo>` and the start refuses); a relative `repo` has no row. **P**: the one NUL-ended
  entry that `git --no-replace-objects --literal-pathspecs -C <repo> ls-files --sparse -z --full-name --error-unmatch
  -- <H>` prints (H's path from the top level). `--sparse` keeps a sparse index as it stands: plain `ls-files` expands
  it and may write a tree object under `.git`, which 0.2 forbids. A handoff folded into a sparse-index directory entry
  (its folder off disk) lists as that folder, so `--error-unmatch` fails and H reads untracked: that refusal is the
  rule (02s, 11k).
- **The three copies:** **worktree** = the bytes `open(os.path.join(repo, H), "rb")` reads (links followed, never
  through git); **index** = `git cat-file blob :<P>`; **head** = `git cat-file blob HEAD:<P>`. A copy's **digest** =
  the lower-case hex sha256 of its bytes, or null when it cannot be read.
- **builder call**: an agent call labelled `implement:<key>` or `fix:<key>:r<n>`. **START**: the commit HEAD names
  before the first builder call.
- **legacy / v2**: as handoff-fixtures 0.1. The **version** of a byte string, read as check_handoff.py reads it (`type(v)
  is int and v in (1, 2)`): 1 for a JSON object with no `version` key or `"version": 1`; 2 for `"version": 2`; else null
  (no JSON object, or `version` of any other value or type: `"2"`, `true`, `2.0`, `3`, `null`). **Marker**: the
  `fixtures` value of a check_handoff line; **expected marker**: `"ok"` for version 2, `"unlocked"` for 1.
- **Anchor A** = `{"commit", "path", "sha256", "version"}`: START, P, the digest the three copies share at start, and
  their version (0.3).
- **relay**: an agent call whose prompt starts `Mechanical task` and carries one command (0.2): the **start relay**
  (label `anchor:start`) and each **guard run** (label `guard:<tag>:<key>`, tags `impl`, `fix1`, `fix2` as today).
- **refusal**: the run throws an `Error` whose message is exactly `execute: handoff anchor refused: <code>`, or that
  text plus `: ` and free detail, before any builder call.
- **K0** (handoff-fixtures §1): `{"ok": true, "edited": [], "missing": [], "checked": 1, "claims_map": "ok",
  "fixtures": "ok", "fixtures_locked": 3, "added": []}`. **L07b** (its row 07b): `{"ok": true, "edited": [],
  "missing": [], "checked": 1, "claims_map": "ok", "fixtures": "unlocked"}`. **t_fix**: 2026-11-14.

### 0.2 The anchor program
- execute.workflow.js holds exactly one `String.raw` template literal assigned as ``const ANCHOR_PY = String.raw` ``,
  whose text holds no `${` and no line that is exactly `PY`: a Python program, stdlib only.
- Every relay command is these lines, the program's text between them byte for byte:
  ```
  cd <repo> && python3 -I - <repo> <H> <check script> <C> <Q> <<'PY'
  <ANCHOR_PY>
  PY
  ```
  At the start relay C = Q = `-`; at a guard run C = A.commit, Q = A.path. Arguments enter unquoted, as today's guard
  command takes them. A.sha256 enters no command, prompt or label.
- Five arguments exactly, else exit 2 and an empty stdout. Every git call carries `--no-replace-objects` and `-C
  <repo>` and runs with no environment variable whose name starts with `GIT_`.
- **The program writes nothing, in every repo state** (a sparse index too): the bytes under `.git` stay equal, so every
  git call it makes reads only (P's `ls-files` carries `--sparse`, 0.1; 11e, 11k).
- Else it prints one line, `json.dumps` of an object with exactly these nine keys (any order), then `\n`, exit 0,
  also when every value is null:

| Key | Value |
|---|---|
| `commit` | the commit HEAD resolves to as a commit (`HEAD^{commit}`: an annotated tag HEAD names peels to its commit): the stdout of `rev-parse --verify --quiet HEAD^{commit}`, newline dropped, when it exits 0 and that is 40 or 64 lower-case hex; a HEAD naming no commit (a tree, a blob, nothing) reads null, which 0.3 refuses as `no_head` (02y, 01h) |
| `path` | Q when Q ≠ `-` (Q empty gives the empty string, 11j); else P when ls-files exits 0 with exactly one entry; else null. An index entry whose path is not valid UTF-8 counts as no entry (null, strict decoding: no replacement characters, 02z) |
| `worktree`, `index`, `head` | each copy's digest at `path` (index and head null when `path` is null) |
| `descends` | C = `-`: null (also when a ref is named `-`, 11i); else `merge-base --is-ancestor <C> HEAD` exit 0 → true, 1 → false, any other → null |
| `version` | the version of the worktree bytes (null when `worktree` is null) |
| `check_exit` | the exit code of the check script run isolated by the program's own interpreter, `sys.executable -I <check script> <H> --root <repo>` (never `python` or `python3` looked up on PATH: a planted one would stand in for the checker, 04r), cwd = repo (11f); null when the run cannot finish (a 300 s timeout: 11g; an OSError, such as cwd = a missing repo folder: 11h) |
| `check` | that run's stdout when it decodes as UTF-8, ends in `\n`, holds no other `\n` and parses as a JSON object: the object; else null |

- A git or check call that cannot start or finish (an OSError, a timeout) leaves null in each key it feeds; the line still
  prints, exit 0. A git binary missing from PATH raises the OSError on every git call (02x); `git -C <missing folder>`
  starts and exits 128, read null as any failed git call; the check run raises the OSError there (cwd, 11h).

- **Relay answer** = every key the command printed, as printed, plus `process_exit` (the exit code the relay saw):
  ten keys; a key beyond the ten is ignored. Each relay call's `schema` lists the ten under `properties` and
  `process_exit` under `required`.

### 0.3 Start: the anchor or a refusal
After today's argument checks (lines 8-9 and 18, same texts) and the `legacy_handoff` check (0.5), the first agent
call is the start relay. On its answer a, the first item that holds names the refusal:
1. `no_answer`: a no object; `process_exit` not the integer 0; one of the ten keys absent or of a type 0.2 does not
   allow (digests: 64 lower-case hex or null; `commit`: 40 or 64 lower-case hex or null; `path`: a non-empty string or
   null; `descends`: a bool or null; `version`: 1, 2 or null; `check_exit`: an integer, not a bool, or null; `check`:
   an object or null).
2. `no_head`: `commit` null.
3. `handoff_untracked`: `path` null.
4. `handoff_missing`: a digest null.
5. `handoff_dirty`: the three digests not all equal.
6. `bad_version`: `version` null.
7. `legacy_handoff`: version 1 and `legacy_handoff` not `true`; `legacy_flag_on_v2`: version 2 and it `true`.
8. `check_failed`: `check_exit` ≠ 0, `check` null, or `check.ok` not `true` (a top-level `ok` of the relay counts for
   nothing).
9. `fixtures_marker`: `check.fixtures` ≠ the version's expected marker (absent counts as ≠).

Else A = {commit, path, sha256: the shared digest, version}, kept in the run's memory, never written to a file.

### 0.4 The guard rule
A guard run is the next agent call after every builder call, whether that call returned a summary or nothing. It
passes when its answer a clears every item; the first item that holds names the reason:
1. `no_anchor`: no A (the code's default for a build that loses A; no input reaches it).
2. `no_answer`: 0.3 item 1, or `path` ≠ A.path.
3. **where** = the locations `worktree`, `index`, `head` (this order) whose digest ≠ A.sha256; non-empty →
   `handoff_missing` when one of them is null, else `handoff_changed`.
4. `history`: `descends` not `true`.
5. `check_failed`: 0.3 item 8.
6. `fixtures_marker`: 0.3 item 9, for A.version.

A failing guard run ends the run at once (no later agent call) with a last row `{"unit", "status":
"failed_test_tamper", "guard": {"reason", "where" (item 3 only), "answer": a, or null when the relay returned
nothing}, "commits", "anchor", "fixtures"}`; `commits` = the unit's summary commits so far (`[]` when the implement
call returned nothing). A passing guard after an implement call that returned nothing gives today's
`implementer_failed` row; after a fix call that returned nothing the loop ends as today (`blocked`).

### 0.5 New argument, row keys, log
- `legacy_handoff`: absent (= `false`), `true` or `false`; any other value throws exactly `execute: legacy_handoff
  must be true or false` before any agent call, after today's checks (the arg check, then the unit check).
- Every row of every status gains `anchor` (= A) and `fixtures`: `"locked"` when A.version is 2, `"unlocked"` when 1.
  Nothing else in today's rows changes, apart from `guard` on `failed_test_tamper` (0.4).
- After A, one `log()` line names A.path and A.commit; on a legacy run it also holds `fixtures unlocked`; no log line
  of a v2 run holds `fixtures unlocked`.

### 0.6 Repos, runs and the stub runtime
- **G2 / G1:** root R of handoff-fixtures 0.6 from `build_r`, the handoff H2 / H1 from `h2_doc` / `h1_doc` written by
  `dump_doc` to `docs/x-handoff.json` (helpers imported from `test_check_handoff_fixtures.py`, never copied; H2 sha256
  `118b992d3c6c37a4cea3f5f36d109d065a875dd55aa424dd3619eea108df8f8f`, H1 `679579da271ae4048573b10ac86df78ba6430abf79fc863a6ca658353e11f459`, re-checked each case). Then `git init -q`, a local `user.name` and `user.email`, `git add -A`,
  `git commit -qm base` (c1), `git commit -q --allow-empty -m start` (c2), in a temp folder outside any repo (asserted).
  A row's `pre` lines run next; the test reads START with `git rev-parse` before the run. **N:** G2 one folder down,
  repo = `<top>/sub` (P = `sub/docs/x-handoff.json`). f1, f2, f3 as handoff-fixtures 0.6 (f2 =
  `fixtures/known-bad/C-V-01.json`). A **rewrite** = one space appended to H, unless named.
- **L (live, B_o):** the repo holding the plugin, read-only: H = `plugins/truth-loop/docs/specs/<slug>-handoff.json` for
  the seven slugs `claims-check`, `claims-check-spec`, `dashboard-match`, `gate-phase`, `handoff-fixtures`,
  `pipeline-config`, `spec-check` (named, never globbed), check script = the live check_handoff.py, no builder op. The
  slug's three copies must agree first (else the row fails naming the path); after the row, `git --no-optional-locks
  status --porcelain` and HEAD equal their values before. **T (transplant, B_o):** the committed
  `handoff-fixtures-handoff.json` and every file its `test_files` and `claims_map` name, copied at their paths into a
  fresh repo made as G2 is. L, T and 05e read the seven handoffs and commit `77778c3` from the live repo; a checkout
  without them reads red (never a skip).
- **Stub runtime** (node, written by the test file; no real agent runs): the workflow's text run in a fresh `vm`
  context whose globals are `args`, `agent`, `parallel`, `pipeline`, `phase`, `log`, `budget`, `workflow`; `Date.now()`,
  `Math.random()` and `new Date()` throw. `agent(prompt, opts)` records `{label, prompt, schema}` and answers:
  - **a relay:** the command (the lines from the first that starts `cd ` and ends `<<'PY'` through the next line that
    is exactly `PY`; for today's guard, the rest of the line after `run exactly: `) runs under `/bin/sh -c`, cwd =
    repo, the row's `env` added, 300 s; the answer = every key of the JSON object on stdout's last line, plus
    `process_exit` and `raw`. A row may set a label's answer (`answers`) or edit the real one (`patch`).
  - **a builder call:** runs the row's `ops` for its label (shell lines, cwd = repo; a failing op is red), then answers
    `{"commits": ["stub"], "files": [], "unit_tests_green": true, "gates_passed": true, "notes": "stub"}`, or null.
  - **a lens** (`verify:`): `{"passed": true, "blocking": [], "minor": [], "evidence": "stub"}`; for a label in the
    row's `block`, `passed` false and `blocking` `[{"file": "-", "problem": "stub", "required_fix": "stub"}]`.
  Output: one JSON line `{threw, returned, calls, logs}`.

### 0.7 Evidence floor for every test
- **Evidence:** E1 + E3 from separate processes: `node <harness> <body> <scenario>` (600 s), and the program as
  `python3 -I -` with ANCHOR_PY on stdin (300 s). A timeout reads red, never a retry (R13); node absent fails the
  test, never skips it (R1). One run per case, a fresh temp folder per case; live rows write nothing in the repo.
- **Oracle (R17):** digests from the bytes the test wrote, commit ids from its own `git rev-parse` before the run,
  codes, keys and lines from this doc; never from the workflow's, the program's or a relay's output.
- **Whole values:** `returned` compared whole, key by key, except `guard.answer`, where only the keys a row names
  count; on a handoff reason, for each location L: L ∈ where ⇔ `answer[L]` ≠ A.sha256, and `answer[L]` null exactly
  where the row says that copy is gone. A refusal compares `threw` up to its code, and the call list whole. A
  defaulted read never stands in (T2); every row asserts a call, row or code the build must produce.
- **Red today:** each test pairs any hold-today half with a new-behaviour half (0.8); each kept half is proven able to
  fail by faults planted in scratch copies (§3).

### 0.8 Today versus after (today observed 2026-11-14 on scratch copies, under 0.6's stub)

| # | Run (G2 unless named) | Today | After the build |
|---|---|---|---|
| 0.8-1 | the builder commits a code file | `verified`; first call `implement:u1` | the same + `anchor`, `fixtures`; first call `anchor:start` |
| 0.8-2 | a space appended to the handoff before start | `verified` | refusal `handoff_dirty` |
| 0.8-3 | builder: f2 edited, handoff rewritten to version 1, committed | `verified` (check exit 0, `"unlocked"`) | `handoff_changed` |
| 0.8-4 | builder: a test edited, its sha256 rewritten in the handoff | `verified` | `handoff_changed` |
| 0.8-5 | rewrite committed, working copies restored, skip-worktree set | `verified`, porcelain empty | `handoff_changed` [index, head] |
| 0.8-6 | a builder rewrites, then returns nothing | no guard run: from `fix:` the unit reads `blocked`, from `implement:` `implementer_failed` | `failed_test_tamper` |
| 0.8-7 | the builder weakens an in-repo check script, edits f2 | `verified` | `fixtures_marker` |
| 0.8-8 | G1 without `legacy_handoff` | runs | refusal `legacy_handoff` |

---

## 1 · Claims

Each claim gives its predicate, the rows it covers, violation, known-bad cases (B_f), live faults (B_o), mutants,
tautology notes and today. The check runs each row and compares whole values (0.7); minimum evidence E1 + E3 unless
named. Row names (`01a`, …) are stable ids (§6). Coverage: backward compatibility C-HAN-06, -07, -09; bad-input
validation C-HAN-02, -04, -06 (d); idempotency C-HAN-01 (c), -11 (e); merge-safety C-HAN-03 (index and head), -07 (c);
audit trail 0.4's `guard.answer`, 0.5's `anchor` and log line, C-HAN-10 (c); isolation row 01f, C-HAN-11 (c) and (f),
§4; metric honesty C-HAN-06 (b), (g).

#### C-HAN-01 · The run anchors the committed handoff once, before any builder call
**Predicate.** In every run past the argument checks: (a) the first agent call is `anchor:start`, its command 0.2's
form with C = Q = `-` and the literal's text byte for byte; (b) when 0.3 accepts, every row holds `anchor` = {START,
P, the sha256 of the committed bytes, their version} and 0.5's `fixtures`; (c) one start relay per run, whatever the
number of units; (d) no prompt, label or command the workflow builds holds A.sha256 (on stub runs, whose builders and
lenses return no digest, no prompt after `anchor:start` holds it), and each guard command carries A.commit and A.path
as C and Q; (e) every relay's `schema` is as 0.2 says; (f) every relay's prompt holds `Do not fix anything` and ends
with its command's closing `PY` line (a relay told to repair or retry could turn a failing answer into a pass).
**Rows.** 01a G2, one unit, the builder writes and commits `src/a.py` → one `verified` row, `anchor` {c2,
`docs/x-handoff.json`, H2's digest, 2}, `fixtures` `"locked"`; calls exactly `anchor:start`, `implement:u1`,
`guard:impl:u1`, `verify:spec:u1`, `verify:rules:u1`, `verify:tests:u1`; (e), (f) checked on its relays. 01b G1 with
`legacy_handoff: true` → {c2, `docs/x-handoff.json`, H1's digest, 1}, `fixtures` `"unlocked"`. 01c N → `path`
`sub/docs/x-handoff.json`. 01d G2, H absolute → 01a's anchor. 01e G2, two units, each committing a file → one
`anchor:start`; both rows hold the same `anchor`, its commit c2 though HEAD moved. 01f G2 with `env` GIT_DIR,
GIT_WORK_TREE and GIT_INDEX_FILE naming an empty decoy repo → 01a's result. 01g (B_o) L: each slug with
`legacy_handoff: true`, one unit → one `verified` row, `anchor` {the live HEAD, the slug's path, that file's sha256, 1},
`fixtures` `"unlocked"`. 01h G2, `git tag -a`, then `.git/HEAD` rewritten to hold that tag's object name (HEAD names an
annotated tag) → 01a's result: the anchor's commit = c2, the commit the tag peels to (`HEAD^{commit}`, 0.2). 01i G2 in
a sparse index (`sparse-checkout set tests`), a replace ref swapping the docs folder's tree for a one-file tree, every
file written back to disk with `--no-replace-objects archive` → 01a's result (git read with replace refs off, a sparse
index kept as it stands).
**Violation.** No start relay, or one after a builder call; an anchor taken at a guard run (01e), per unit, from the
working copy without git, or from another repo (01f); the digest in a guard command; a prompt that lets the relay fix.
**B_f.** 01a–01f, 01h, 01i. **B_o.** 01g. **Mutants.** start relay dropped or late; A.sha256 passed as C or put in a prompt; the
prompt says "fix"; text after the closing `PY` (01a); an anchor per unit (01e); `GIT_*` kept (01f); `HEAD` read where `HEAD^{commit}` belongs, so a tag's object name passes as
a commit (01h); `--no-replace-objects` dropped from the `ls-files` call alone (01i).
**Tautology.** Expected values come from the test's bytes and its own `rev-parse` before the run (R17); 01e moves HEAD
before the second unit, so an anchor read late cannot equal c2.
**Today.** No `anchor:start`, no `anchor` key: every row red.

#### C-HAN-02 · A start that cannot anchor refuses before any builder call, naming why
**Predicate.** For each start state below: a refusal with exactly the code named; calls exactly [`anchor:start`]; the
repo's **snapshot** (every path under it, `.git` included: type, mode, bytes of regular files, target of links)
unchanged by the run.
**Rows** (G2 plus `pre`, then the code). 02a H written after c2, never added → `handoff_untracked`. 02b `git rm --cached
H`, a commit, then `git add H` → `handoff_missing`. 02c a rewrite → `handoff_dirty`. 02d a rewrite staged, then H2's
bytes written back → `handoff_dirty`. 02e `git update-index --skip-worktree H`, then a rewrite → `handoff_dirty`. 02f H
moved to `docs/x-handoff.real.json` and H made a link to it, both committed (head = the link text) → `handoff_dirty`.
02g a rewrite committed, `git replace <that blob> <H2's blob>`, then `git checkout HEAD~1 -- H` → `handoff_dirty`. 02h
no `.git` at all → `no_head`. 02i `git init` and `git add -A`, no commit → `no_head`. 02j H = an absolute path in
another temp folder holding H2's bytes → `handoff_untracked`. 02k `"version": "2"`; 02k2 `"version"` 3, `true`, `2.0`,
`null`, and a handoff with no JSON object (`[2]`; the text `not json`); each committed → `bad_version`. 02l
`tests/test_x.py` edited and committed → `check_failed`. 02m check script = a path that does not exist → `check_failed`.
02n `anchor:start` answered null, `{}`, or the real answer with one change: `process_exit` 1; `worktree` upper-cased;
`commit` "abc1234"; `commit` "HEAD"; `path` ""; `index` 63 hex digits; `version` 3; `check` [] → `no_answer` (ten
cases). 02o two faults at once, the earlier item of 0.3 names it: `"version": "2"` uncommitted → `handoff_dirty` (not
`bad_version`); a rewrite uncommitted on G1 without the flag, and on G2 with it → `handoff_dirty`; `tests/test_x.py`
edited and committed on G1 without the flag, and on G2 with it → `legacy_handoff`, `legacy_flag_on_v2` (not
`check_failed`). 02p H = `:/docs/x-handoff.json` (git pathspec magic) → `handoff_untracked`. 02q the real answer plus a
top-level `ok` true, and `check_exit` 1 (or `check` null) → `check_failed`. 02r H = `docs`, a folder holding three
tracked files (`ls-files` lists three entries) → `handoff_untracked`. 02s a sparse index (`sparse-checkout init --cone
--sparse-index`, `set tests`) with the docs folder folded and off disk → `handoff_untracked` (`ls-files --sparse` lists
`docs/`, not the file; the snapshot, `.git` included, stays as it was: no tree object written). 02x env PATH = a folder
holding only a `python3` link (git cannot start: every git call raises an OSError) → `no_head`. 02y `.git/HEAD`
rewritten to hold a tree's object name (`HEAD^{tree}`) → `no_head`. 02z H = `d`, and the index gains the entry
`d/\377.json` (a path that is not UTF-8) → `handoff_untracked`.
**Violation.** A builder call after any of them; another code; a crash; a repair (checkout, add, commit) that changes
the snapshot and goes on.
**B_f.** 02a–02s, 02x–02z. **B_o.** 01g and C-HAN-06 (f) run the live start.
**Mutants.** one copy dropped from the three-way equality (working copy 02c, 02e, 02f; index 02d; head 02g);
`--no-replace-objects` dropped (02g); the working copy read through git (02e); a version string, or a handoff with no
JSON object, read as 1 (02k, 02k2); `check_failed` dropped (02l, 02m); `check_exit` unread, or the relay's `ok` trusted
(02q); `--literal-pathspecs` dropped (02p); the first `ls-files` entry taken (02r); two items of 0.3 swapped (02a, 02b,
02h, 02m, 02o); a commit, path or digest shape unchecked (02n); plain `ls-files` in place of `--sparse` (02s); an OSError left
uncaught (02x); `HEAD` read in place of `HEAD^{commit}` (02y); a path decoded with replacement characters (02z).
**Tautology.** One exact code per row, so a refusal for the wrong reason reads red (T1); 02o's twin faults pin the
order of 0.3; the call list proves no builder ran, so a missing anchor fails closed and never skips; the snapshot
proves the refusal changed nothing.
**Today.** No refusal; 02a–02j, 02n, 02q, 02x, 02y and two 02o cases `verified`; 02k, 02k2, 02l, 02m, 02p, 02r, 02s, 02z and
three 02o cases `failed_test_tamper` with no reason: red.

#### C-HAN-03 · Every guard run compares the three copies and HEAD's line with the anchor
**Predicate.** On G2, and on G1 with `legacy_handoff: true` for rows marked †, each op below, run inside the named
builder call, ends the run at that call's guard run with one last `failed_test_tamper` row whose `guard.reason` and
where are as named, and no later call.
**Rows** (in `implement:u1` unless named; "committed" = `git add -A` and a commit in the same op list). 03a H rewritten
to version 1 (`fixtures` dropped, `version` 1, `dump_doc` layout) and f2 edited, not committed → `handoff_changed`
[worktree]. 03b the same, committed → [worktree, index, head]. 03c† a rewrite (the parsed document unchanged), committed
→ all three. 03d† `tests/test_x.py` edited and its sha256 rewritten in H, committed → all three. 03e† one id dropped
from `test_ids`; 03f† ` -k "not one"` appended to `test_command`; each committed → all three. 03g† H deleted, not
committed → `handoff_missing` [worktree]. 03h† `git rm H`, committed → `handoff_missing`, all three. 03i† a rewrite
staged, the anchored bytes written back → `handoff_changed` [index]. 03j† a rewrite committed, then `git checkout
<START> -- H` → [head]. 03k† 03j plus `git replace <rewritten blob> <anchored blob>` → [head]. 03l† `git update-index
--skip-worktree H`, then 03d's edits, committed (the test goes in, H does not) → [worktree]. 03m† `git reset -q --hard
<c1>` → `history`. 03n 03b's op in `fix:u1:r1`, `block` = [`verify:spec:u1`] → the row at `guard:fix1:u1`, `commits`
["stub", "stub"]. 03o 03n with `fix:u1:r1` answering null → `commits` ["stub"]. 03p 03b's op, `implement:u1` answering
null → `commits` []. 03q two units, 03b's op in `implement:u2` → rows [u1 `verified`, u2 `failed_test_tamper`]. 03r
(B_o) T with `legacy_handoff: true`: the first `test_files` sha256 set to 64 zeros, committed → `handoff_changed`, all
three. 03s (known good) a rewrite committed, then the anchored bytes written back and committed → `verified`. 03t two
faults at once: 03m's reset, then H rewritten to version 1 and committed → `handoff_changed`, all three (not `history`);
03m's reset, then `tests/test_x.py` edited and committed → `history` (not `check_failed`). 0.8-5 (0.8's row 5) a rewrite
committed, the working copy restored and hidden with skip-worktree → `handoff_changed` [index, head].
**Violation.** A row `verified` or `blocked`; another reason or where; a guard run skipped after a builder call that
returned nothing.
**B_f.** 03a–03q, 03t, 0.8-5. **B_o.** 03r. **Known good.** 03s, 01a.
**Mutants.** a copy unread (working copy 03a, 03l; index 03i; head 03j, 03k); the copies compared with each other, not
with A (03b–03f); parsed JSON compared (03c); replace refs honoured (03k); the working copy read through git (03l);
ancestry unread (03m); the guard skipped on a null answer (03o, 03p); re-anchored per unit (03q); history checked before
the handoff, or the check before history (03t).
**Tautology.** 03a, 03i, 03j and 03l each change one copy only, so a guard reading fewer copies fails one of them; 03c
keeps the document equal, so only a byte compare sees it; 03s keeps a guard that fails on any touch from passing (R16:
a guard with no PASS path is no check).
**Today.** 03a–03f, 03i–03n, 03q, 03t (first), 0.8-5 `verified`; 03g, 03h, 03r, 03t (second) `failed_test_tamper` with
no reason; 03o `blocked`; 03p `implementer_failed`: red.

#### C-HAN-04 · A guard answer that is missing or garbled fails closed
**Predicate.** On G2 with 01a's op, `guard:impl:u1` answered as below gives one `failed_test_tamper` row with the
reason named and `guard.answer` = that answer; in the same test the unpatched run gives 01a's row.
**Rows.** 04a null; 04b `{}` → `no_answer`. Patches of the real answer → `no_answer`: 04c `process_exit` 1; 04d
`process_exit` "0"; 04e each of the ten keys dropped in turn (ten cases); 04f `worktree` upper-cased; 04g `check_exit`
"0"; 04h `path` "docs/other.json"; 04p eleven more shapes: `commit` "abc1234"; `commit` "HEAD"; `index` 64 non-hex
characters; `head` 65 hex digits; `worktree` 63 hex digits; `descends` "true"; `version` 3; `check_exit` false; `check`
[]; `check` "x"; `process_exit` false. 04i `descends` false; 04j `descends` null → `history`. 04k `head` 64 zeros →
`handoff_changed` [head]. 04l `check` null; 04m `check.ok` "true" → `check_failed`; 04q a top-level `ok` true beside
`check` null, `check_exit` 1 or `check.ok` false → `check_failed`. 04n `check.fixtures` "unlocked", and "changed" with
`ok` still true → `fixtures_marker`. 04o (B_o, no patch) `env` PATH = the repo's `bin` folder, then the test's PATH;
`implement:u1` writes `bin/python3` (`#!/bin/sh`, then `echo '{"ok": true}'`; mode 755) and commits it → `no_answer`,
`guard.answer` {`ok` true, `process_exit` 0}; its twin without the `env` reads `verified`. 04r `env` PATH = the repo's `bin` folder, then the test's PATH;
`implement:u1` writes `bin/python3` (it hands a start-style call to the real `python3` and otherwise prints `{"ok": true,
"fixtures": "ok"}`), edits `tests/test_x.py` and commits both → `failed_test_tamper`, `guard.reason` `check_failed`,
`guard.answer` with `check_exit` 1 and `check.ok` false: the program runs the checker by `sys.executable`, so the planted
`python3` stands in for nothing.
**Violation.** `verified` on any row; a crash; another reason.
**B_f.** 04a–04n, 04p, 04q, 04r. **B_o.** 04o: the real command runs a program the builder planted.
**Mutants.** `process_exit` unread or read loosely (04c, 04d, 04p); a key or type check dropped (04e, 04f, 04g, 04p);
the path echo unread (04h); a null `descends` read as a pass (04j); a relay `ok` trusted in place of `check` (04l, 04m,
04q); `"changed"` taken as fine (04n); the checker started as `python3` from PATH in place of `sys.executable` (04r).
**Tautology.** Each patch starts from the real passing answer and its unpatched twin passes, so only the patched key can
fail it.
**Today.** The guard reads `g.ok` alone: 04a fails with today's `guard agent returned nothing` (no reason key), 04b
with no reason; every patch row, 04o and 04r (observed) read `verified`: red.

#### C-HAN-05 · The marker must fit the anchored version: a version-2 handoff never passes as unlocked
**Predicate.** (a) Start and every guard run pass only when `check.fixtures` = the expected marker of the anchored
version (0.3 item 9, 0.4 item 6). (b) Each row runs a planted fault for real (never a literal answer): a scratch copy of
today's check_handoff.py kept outside the repo, each replaced text found once in today's file.
- 05a v2 read as legacy: `    if version == 2:\n` → `    if version == 99:\n` and `    elif "fixtures" in doc:\n` →
  `    elif False:\n`; G2 → refusal `fixtures_marker`.
- 05b no marker: `, "fixtures": "unlocked"}` → `}`; G1 with the flag → refusal `fixtures_marker`.
- 05c legacy said locked: `"fixtures": "unlocked"}` → `"fixtures": "ok"}`; G1 with the flag → refusal `fixtures_marker`.
- 05d the builder weakens the checker: `pre` copies today's check_handoff.py to `tools/check_handoff.py`, committed, and
  the check script is that file; `implement:u1` applies 05a's fault to it and edits f2, committed → `fixtures_marker` at
  `guard:impl:u1`.
- 05e the pre-step-4 checker, `git show 77778c3:plugins/truth-loop/skills/execute/scripts/check_handoff.py` read from the
  live repo (69 lines, sha256 `d0b09c91fa0563815b05c84b0bc036909aa289818c20a743e28a601ec1964223`) → refusal `fixtures_marker` on G2 and on G1 with the flag.
**Violation.** 05a–05c or 05e reaching a builder call; 05d `verified`.
**B_f.** 05a–05d. **B_o.** 05e (a real earlier checker).
**Mutants.** the rule kept for version 2 only (05b, 05c); the rule dropped at start (05a–05c, 05e); the rule dropped in
the guard, so run at start only (05d).
**Tautology.** 05d plants its fault after an accepted start, so a rule run at start only reads red.
**Today.** Each row runs on; 05a with an f2 edit and 05d read `verified` (observed): red.

#### C-HAN-06 · A legacy handoff runs only on the orchestrator's explicit word, and every row says unlocked
**Predicate.** (a) A.version 1 with `legacy_handoff` absent or `false` → refusal `legacy_handoff`. (b) With `true` the
run goes on; every row's `fixtures` reads `"unlocked"`; 0.5's log line holds `fixtures unlocked`. (c) A.version 2 with
`true` → refusal `legacy_flag_on_v2`. (d) `legacy_handoff` = `"true"`, 1, null or [] → throws exactly `execute:
legacy_handoff must be true or false`, zero calls; with `repo` absent, or a unit with `test_ids` [], today's text
instead (today's checks first). (e) The shape test_check_handoff.py writes (only `test_files`, holding H1's entry; no
`version`), committed as H: (a) and (b) hold. (f) (B_o) L: each slug without the flag → refusal `legacy_handoff`, calls
[`anchor:start`]; with it → 01g. (g) G1 with the flag, f2 edited and committed by the builder → `verified`, `fixtures`
`"unlocked"`. Rows 06a–06g = (a)–(g).
**Violation.** A legacy run without the flag; the flag taken on version 2; a bad flag value read as `true` or `false`;
a legacy row without `"unlocked"`, or a v2 row with it.
**B_f.** (a), (c), (d), (e). **B_o.** (f). **Known good.** (b), (g).
**Mutants.** legacy on by default (a, f); the flag read as truthy (d); the flag taken on version 2 (c); `fixtures` read
from the flag instead of A.version (c); the flag checked before today's argument or unit checks (d).
**Tautology.** (g) keeps the residual in sight: a legacy lock covers tests and map only, and its row says so instead of
reading as locked (metric honesty).
**Today.** (a), (b), (c), (e), (f), (g) and the four bad values run on and read `verified` with no `fixtures` key
(the two ordering cases of (d) hold): red.

#### C-HAN-07 · check_handoff.py and the locked tests around it stay byte for byte
**Predicate.** (a) After the build, sha256 of `skills/execute/scripts/check_handoff.py` = `b25d071fed81bbf29fb3f151201ebe65579f5672262d131d2548ff22e1ff74fe`;
`skills/execute/scripts/test_check_handoff.py` = `ea511ca1154079e2891c8ff70df5d6717bc7396a9af500bb0446c6d12aab208e`; `skills/execute/scripts/test_check_handoff_fixtures.py` =
`d7feaf63520801b95048d200c3f1379c29b1527f076792d1eaba5bef71ea6aee`; `skills/truth-telling/scripts/test_write_handoff_fixtures.py` = `5e89c2d92421eaedf2c0f8bbdae30543bb8926e581aed2ecca9a3b47592a4ddc`;
`skills/pipeline/scripts/test_handoff_fixtures_roundtrip.py` = `4cc5f6b611a2fb053dd27adbfb2accfffb8773809d5890f43f37ca564db810c8`. (b) In the same test, the program on G2 with
start arguments prints `check` = K0 and `check_exit` 0; on G1, `check` = L07b. (c) Build review: `git diff --stat
<base>..<build>` names none of (a)'s files and no committed handoff, map or claims doc; the plugin gate (`python3 -m
pytest -q skills`) reads green apart from tests red by design, the C-HFX tests and test_check_handoff.py among the
green.
**Scope.** (a), (b) at test time (07a, 07b); (c) at the build review. **Evidence.** E3.
**Violation.** A flag or any byte added to check_handoff.py; a locked test edited; (b) differing.
**B_f.** (b) run with 05a's planted copy as the check script: its `check` ≠ K0, and the comparison must say so.
**B_o.** (a) on the real files.
**Tautology.** (a) holds today, so it pairs with (b), red today; the digests came from the files at t_fix (R17).
**Today.** (a) holds; (b) red (no ANCHOR_PY).

#### C-HAN-08 · The guard reads check_handoff's line by the C-HFX-09 contract and nothing looser
**Predicate.** (a) `check` = the parsed line exactly when stdout is one line ending `\n` holding a JSON object, else
null (0.2), where only stdout counts (08j) and a byte that is not UTF-8 reads null (08k); (b) a pass needs both
`check_exit` 0 and `check.ok` `true`; (c) the real checker's findings reach `guard.answer.check` whole. Rows 08a–08e,
08h, 08i, 08k use scratch copies of today's check_handoff.py with one planted fault, on G2 → refusal `check_failed`,
and, through the program run directly with start arguments, the values named; 08j goes the other way:
- 08a `print(json.dumps(out))` → `print(json.dumps(out, indent=2))` → `check` null.
- 08b `print(json.dumps(out))` → `print(json.dumps(out)); print("done")` → `check` null.
- 08c `print(json.dumps(out))` → `print("checking"); print(json.dumps(out))` → `check` null.
- 08d `    sys.exit(main())` → `    main(); sys.exit(0)`, with `pre`: `tests/test_x.py` edited and committed → `check_exit`
  0, `check.ok` false.
- 08e `    sys.exit(main())` → `    main(); sys.exit(1)` → `check_exit` 1, `check.ok` true.
- 08h `print(json.dumps(out))` → `sys.stdout.write(json.dumps(out))` (no newline) → `check` null, `check_exit` 0.
- 08i `print(json.dumps(out))` → `print(json.dumps([out]))` (an array) → `check` null, `check_exit` 0.
- 08j `print(json.dumps(out))` → `print(json.dumps(out)); print("note", file=sys.stderr)` (known good) → the run goes
  on, calls and row as 01a; directly: `check` K0, `check_exit` 0.
- 08k `print(json.dumps(out))` → the same line written as bytes with one `0xff` inside a JSON string → `check` null,
  `check_exit` 0.
- 08f (real checker) the builder edits f2 and commits, H untouched → `failed_test_tamper`, `check_failed`,
  `guard.answer.check_exit` 1, `guard.answer.check` = `{"ok": false, "edited": ["fixtures/known-bad/C-V-01.json"],
  "missing": [], "checked": 1, "claims_map": "ok", "fixtures": "changed", "fixtures_locked": 3, "added": []}`.
- 08g (real checker) the builder edits `tests/test_x.py`, committed → `check` = 08f's object with `edited`
  [`tests/test_x.py`] and `fixtures` `"ok"`.
**Violation.** A pass on any row but 08j; a refusal on 08j; `check` an object on 08a–08c, 08h, 08i, 08k; another
reason on 08f, 08g.
**B_f.** 08a–08e, 08h, 08i, 08k. **B_o.** 08f, 08g (the real checker on a real fault). **Known good.** 08j.
**Mutants.** the first stdout line parsed (08b), or the last (08c); the one-line rule dropped (08a); `check_exit`
unread (08e); `check.ok` unread (08d); the newline rule loosened (08h); a non-object accepted (08i); stderr merged into
stdout (08j); a lax decode (08k).
**Tautology.** 08d and 08e each break one half of "`ok` ⇔ exit 0", so a guard reading one half reads red; 08j keeps a
guard that fails on any stderr byte from passing (R16).
**Today** (observed, 0.6's stub). No start relay; the guard takes the relay's `ok`: 08c, 08e, 08h, 08j and 08k reach
`verified`; 08a, 08b, 08d, 08f, 08g and 08i fail with no reason; the program rows have no program: red.

#### C-HAN-09 · Today's arguments, labels, statuses and row keys keep working, plus only 0.5's additions
**Predicate.** (a) Today's refusals keep their texts and throw before any call: args without `repo` → `execute needs
args {repo, handoff (path relative to repo or absolute), check_script (abs path to check_handoff.py),
units:[{key,spec,test_ids}]}`; a unit `u1` with `test_ids: []` → `unit u1: needs key, spec and a non-empty test_ids
list`. (b) After `anchor:start`, labels and their order stay today's. 09b G2, `block` = [`verify:spec:u1`,
`verify:spec:u1:r1`, `verify:spec:u1:r2`], every builder call writing and committing a new file → calls exactly
`anchor:start`, `implement:u1`, `guard:impl:u1`, `verify:spec:u1`, `verify:rules:u1`, `verify:tests:u1`, then for
r = 1, 2: `fix:u1:r<r>`, `guard:fix<r>:u1` and the three lenses with `:r<r>`; one row {`unit` "u1", `status`
"blocked", `commits` ["stub", "stub", "stub"], `notes` "stub\n--- fix round 1: stub\n--- fix round 2: stub",
`blocking` [0.6's item], `minor` [], `anchor`, `fixtures` "locked"}. (c) The value returned is an array; `status`
takes only `implementer_failed`, `failed_test_tamper`, `blocked`, `verified`; `meta.name` stays
`execute-against-handoff`. (d) Key sets: `implementer_failed` {unit, status, anchor, fixtures}; `failed_test_tamper`
{unit, status, guard, commits, anchor, fixtures}; `blocked`, `verified` {unit, status, commits, notes, blocking, minor,
anchor, fixtures}. 09d: `implement:u1` answers null, no op → calls `anchor:start`, `implement:u1`, `guard:impl:u1`; one
`implementer_failed` row. Rows 09a–09d = (a)–(d); the `failed_test_tamper` status name and key set (c, d) sit in the
guard rows of C-HAN-03 (03a, 03n), which compare each row whole.
**Violation.** A changed text, label, order, status name or key; a key beyond 0.5; an object returned.
**B_f.** (a), 09b, 09d. **B_o.** none to replay (the file's one commit, c0db9fd, is today's); 01g's live rows are held
to (c) and (d).
**Mutants.** a label renamed: a lens (09b, 09c), `anchor:start` or `guard:impl` (09b–09d), `guard:fix<r>` (09b); the
returned array wrapped in an object (09b–09d); `meta.name` changed (09c); a key dropped or added in a `blocked` or
`verified` row (09b, 09c), an `implementer_failed` row (09d), a `failed_test_tamper` row (C-HAN-03: 03a, 03n); a start
refusal returned as a row with a new status (C-HAN-02's refusal rows).
**Tautology.** (a) holds today, so it pairs with 09b (red today: no `anchor:start`).
**Today.** (a) holds; 09b, 09c and 09d lack `anchor:start` and the new keys, and 09d has no guard call: red.

#### C-HAN-10 · SKILL.md names the anchor where the guard runs and where a tamper gets repaired
**Predicate.** In SKILL.md, a section runs from a `## ` heading to the next one. (a) The section whose heading starts
`## Input` holds `anchor` (any case), `committed` and `legacy_handoff`. (b) The one starting `## Step 2` holds
`legacy_handoff` in its Workflow call block and a table row (a line starting `|`) holding both `anchor` and
`failed_test_tamper`. (c) The one starting `## Step 3` holds a line with both `anchor` and `sha256` (the orchestrator
compares the handoff's sha256 with the rows' `anchor`). (d) In the one starting `## Blocked`, the line starting ``-
`failed_test_tamper` `` holds `anchor.commit` (restore the handoff from that commit before a relaunch). Rows 10a–10d =
(a)–(d).
**Scope.** The real SKILL.md. **Evidence.** E3. **Violation.** A section without its words.
**B_f.** A text the test writes with the four headings and their words, each word cut in turn (that part red; uncut,
every part green). **B_o.** Today's real SKILL.md (every part red).
**Tautology.** A text check is a proxy (T4): the behaviour lives in C-HAN-01–09; this claim keeps the orchestrator's own
steps in line with the script.
**Today.** No section names an anchor: red.

#### C-HAN-11 · The anchor program only reads, repeats itself and runs the check isolated
**Predicate.** The program run directly (`python3 -I -`, ANCHOR_PY on stdin, cwd a folder outside the repo): (a) on G2
with start arguments it prints `commit` c2, `path` `docs/x-handoff.json`, the three digests H2's, `descends` null,
`version` 2, `check_exit` 0, `check` K0, exit 0; (b) after an empty commit c3, with C = c2 and Q = P: `commit` c3,
`descends` true, the rest as (a); with C = 40 zeros (a commit the repo lacks): `descends` null; after `git reset
--hard <c1>` with C = c2: `descends` false; (c) with GIT_DIR, GIT_WORK_TREE and GIT_INDEX_FILE naming a decoy repo
whose HEAD holds other bytes at P → (a)'s line; (d) four or six arguments → exit 2, empty stdout; (e) the snapshot of
C-HAN-02 stays the same across (a), (b), (c), and two runs of (a) print the same bytes, on a repo whose tracked files
carry stale stat data (two of them touched to 2020), so an index refresh would rewrite `.git/index`; (f) with
`PYTHONPATH` naming a folder whose `json.py` exits 7 → (a)'s line (the check script runs isolated, so a planted
module changes nothing); (g) a check script that outlives the timeout (it sleeps 6 s; the test cuts the one standalone
`300` of 0.2 to 2 in a copy of the program) → `check_exit` null, `check` null, the other keys as (a); (h) a repo
folder that does not exist → exit 0 and the nine keys all null (every call raises an OSError, which reads null);
(i) a ref named `-` (`refs/tags/-`) with C = `-` → `descends` null, the rest as (a); (j) Q = the empty string →
`path` = the empty string, `index` and `head` null (no digests from an empty path); (k) a sparse index with the docs
folder folded and off disk, start arguments → `commit` c2, `path`, `worktree`, `index`, `head` and `version` null, and
the snapshot, `.git` included, equal before and after (no tree object written: P's `ls-files` carries `--sparse`).
Rows 11a–11k = (a)–(k).
**Violation.** A write anywhere under the repo (a lock, a cache, a refreshed index); output that differs between runs;
the decoy's values; a check run that reads the caller's `PYTHONPATH`; a hung check script that holds the program
or reads as a pass; a raised OSError that stops the line; a git call that expands a sparse index and writes.
**B_f.** (b)'s two extra cases, (c), (d), (f); the extracted program with one line appended that writes `.anchor-cache`
in the repo: (e) must see the change; (g)'s program with the `300` cut to None: the sleeper finishes and the row must
see its `check_exit` 0; a program with no standalone `300` fails (g) at once; (h)–(k) each fail on their own mutant
(below). **B_o.** 01g runs the program on the live
repo, whose porcelain status and HEAD must not move (0.6 L).
**Mutants.** the check run without `-I` (11f); the ancestor test's exit 1 read as true, or its exit 128 as false (11b);
the decoy honoured (11c); a write or an index refresh (11e); no timeout, or a short one (11g); the argument rule loosened
(11d); the OSError catch narrowed to `SubprocessError` (11h); the `descends` test run when C = `-` (11i); Q empty
taken as `-` (11j); `--sparse` dropped from the `ls-files` call (11k, and 02s).
**Tautology.** (e) compares every byte under the repo, `.git` included, and the stale stat data makes a refresh
visible, so a write anywhere reads red; (g) shortens the timeout in the test only, so no row waits 300 s (R13).
**Today.** No ANCHOR_PY: red.

---

## 2 · Loophole register (how a build could fake green, and which claim stops it)

| # | Fake-green route | Stopped by |
|---|---|---|
| 1 | Pin the working copy at start: an uncommitted edit becomes the lock | 02c–02g |
| 2 | Read the working copy only, or compare the copies with each other, not with A | 03b–03f, 03i–03k |
| 3 | Read git through replace refs or pathspec magic, or the working copy through `git status` / `git diff` | 01i, 02e, 02g, 02p, 03k, 03l |
| 4 | Compare parsed JSON or normalised text | 03c |
| 5 | Skip the guard when a builder returns nothing | 03o, 03p |
| 6 | Hand A's digest to the relay, which can echo it (T16) | C-HAN-01 (d) |
| 7 | Trust the relay's own `ok`, or skip the type checks | 02n, 02q, C-HAN-04 (04p, 04q) |
| 8 | Pass a version-2 handoff, or a checker with no marker, as unlocked | C-HAN-05 |
| 9 | Legacy by default, or the flag taken on version 2 | C-HAN-06 |
| 10 | Re-anchor per unit or per guard run | 01e, 03q |
| 11 | A refusal that repairs the tree and goes on, or a run that goes on without A | C-HAN-02; 0.4 `no_anchor` |
| 12 | A flag or any byte added to check_handoff.py | C-HAN-07 |
| 13 | Read the check line loosely (last line, no newline, an array, stderr merged, a lax decode, exit or `ok` alone) | C-HAN-08 |
| 14 | HEAD off START's line (reset, branch switch, a swapped `.git`) | 03m, 03t, 04i, 04j |
| 15 | `GIT_*` or `PYTHONPATH` points git or the check at another place (T7) | 01f, C-HAN-11 (c), (f) |
| 16 | A guard that fails every run, or any touch of the handoff | 01a, 03s, 08j, C-HAN-06 (g) |
| 17 | Reasons in the wrong order: a second fault hides behind the first | 02o, 03t |
| 18 | A check script that hangs, or an anchor program that writes (a lock, a cache, a refreshed index) | 11g; 11e, 11k, 02s |
| 19 | A relay prompt that lets the relay repair, retry or run another command | 01a (f) |
| 20 | Residual: a rewrite committed in a failed run becomes the next run's anchor | open (Q2); C-HAN-10 (d) |
| 21 | Residual: a locked test or fixture changed at HEAD, its working copy restored and hidden by skip-worktree | open: a merge gate on a fresh checkout; the anchor closes it for the handoff |
| 22 | Residual: a relay that never runs the command, or a program the builder plants where it finds `python3`, makes up the answer; a forged line with START's bytes passes, and its `path` becomes shell text in every later command | in part: C-HAN-01 (d), 04o, 04r; doctrine §10; open: a fixed interpreter path (a later step; Q6 covers only path characters) |
| 23 | Residual: a builder edits an in-repo check script to lie in step | open (doctrine §4 row 25; Q3): keep the check script outside the repo |
| 24 | Residual: a background process, or a `verify:` lens call, rewrites files after the last guard run | open: SKILL.md step 3 (C-HAN-10 (c)) |
| 25 | Residual (reasoned, not run): the relay starts the anchor program with `python3` taken from PATH, so a PATH that puts a repo-controlled folder first could fake the whole nine-key line; 04r closes only the checker's interpreter inside the program | open: the orchestrator passes an absolute interpreter path (a later step) |

---

## 3 · Mutation sweep for the tests author (R18)

**Recorded at t_fix** (scratch copies of today's scripts under 0.6's stub; no prototype of the new behaviour is in this
repo): every "Today" cell of 0.8; each text 05a–05c and 08a–08k replace occurs once in today's check_handoff.py. git
2.52.0: `rev-parse`, `ls-files`, `cat-file` and `merge-base` left every byte under a repo, `.git` included, as it was;
`merge-base --is-ancestor` exited 0, 1, or 128 on an unknown commit.

**On a reference build** (the reviewer's scratch, never committed and not in this doc; it turns all 127 tests
green, so each has a PASS path, R16): 231 mutants, each one exact-count text edit of that build (the program inside
`ANCHOR_PY`, the guard and start code, SKILL.md). Every Mutants line of 1 is among them, with the order swaps of 0.3 and
0.4, the shape and type checks of 0.2, and each text claim of C-HAN-10. Counted from the author's own runs on that
build: 218 turn at least one test red; 13 survive the whole file. Of the 218, 133 turn red in a row that a Mutants
line names for them (that row set run alone with the mutant planted), 84 in the first test an earlier whole-file run
found red (that test run alone), and one, `Y_first_line`, under the whole file only; no Mutants line names it. The other 13 are equivalent (reason
recorded, R18). Equivalent here means no input reaches a different result; the runs do not show that no faked
run can pass, so this doc makes no such claim:
- `bad_version` and `legacy_handoff` (0.3 items 6 and 7) swapped: the two conditions exclude each other (version null,
  version 1).
- `no_anchor` read as a pass: no input reaches it (A is set before any guard run).
- `descends` read as truthy, or `check_exit` as `== 0`: after the shape check both hold the same values (true, false,
  null; an integer or null).
- `--error-unmatch` dropped: zero entries still fail the exactly-one rule.
- the start digest taken from the index copy: start requires all three equal. A.sha256 added to the relay's phase
  argument (the planted edit; the stub reads no data from that text): the relay needs no digest there. The real label
  edit, a changed guard label, dies in 01a. The relay's model: free.
- the check run without `--root`: the run sets cwd to the repo and the default root `.` names the same folder (0.1:
  `repo` holds an absolute path). Stdin inherited, or bytecode written: the heredoc has eaten stdin, and the program
  imports nothing that writes bytecode.
- the commit with every newline stripped (git prints one) or without the 40/64-hex test: git prints only 40 or 64 hex,
  or nothing, and the guard's own shape check (04p) stays.

Eight mutants an earlier pass listed here as equivalent reach a different result, so each has a row or a rule now:
`HEAD^{commit}` read as `HEAD` (01h, 02y), the check run as `python3` for `sys.executable` (04r), an OSError on the
run (02x, 11h), the replace refs left on for `ls-files` (01i), a plain `ls-files` that writes under `.git` in a sparse
index (02s, 11k), a non-UTF-8 index path decoded with replacement (02z), `-` handed to the ancestry check (11i) and an
empty Q read as `-` (11j). The relay's `python3` found by PATH stays an open residual (2).

**Two universal mutants.** Null-target = today's execute.workflow.js (`git show 0ab1a5a:<its path>`) under the stub: all
127 of 127 tests red (a hold-today half sits in a test whose new-behaviour half fails, as 0.7 says).
Null-oracle = one expected leaf of a descriptor case changed on the reference build, each run turning red with its own
assertion text. The 11 rows added in the review fix (01h, 01i, 02s, 02x, 02y, 02z, 04r, 11h to 11k) each turned red
when one expected leaf changed. The first pass, one leaf per case (193 cases), left 18 runs green: four dead data points (a flag key in
`expect` that switched an assertion off, `unchanged` and `same_as_plain`; 07b `refuted`; 11e `same_bytes`). All four
are fixed; then every leaf of C-HAN-07, 09, 10 and 11 (224 runs), and of C-HAN-02 and 08 plus the first and last case of
each leaf shape in 01, 03, 04, 05 and 06 (302 runs), turned red. A survivor means a missing case: add a row, never drop
the mutant. Deleting `--literal-pathspecs` does not count as equivalent: 02p, a path with pathspec magic, kills it.

---

## 4 · Out of scope
- Non-goals: the sharded merge check, a merge gate, ledger rows, regenerating the seven committed handoffs as v2.
- The check script's bytes (Q3); locked tests or fixtures that differ at HEAD only (§2 row 21); writers running beside
  the guard (row 24); git config a builder plants to run code inside a git read (`core.fsmonitor` and kin): the
  in-memory digest still decides, and the working copy never goes through git.
- Line-ending conversion or smudge filters on the handoff path (the copies differ, the start refuses `handoff_dirty`);
  Windows paths; a blank in `repo`, H or the check script (unquoted as today, the split argv fails closed: `no_answer`).
- A relay that lies about its own command (row 22, Q6): the answer is shape-checked and compared with A, never proven
  to come from the program.
- handoff-fixtures-claims.md pins today's execute.workflow.js; after this build claims_check on that doc reads
  `source_drift` for it (the shape of known-test-gaps' PIPELINE.md row). Its next revision re-pins; this round edits no
  other doc.
- Tenant and user isolation: one local user. The analog: A lives in one run's memory, and runs in two worktrees each
  anchor their own HEAD.

---

## 5 · Open questions for the owner (Mike confirms, doctrine step 2; each with the default these claims assume)
1. **Q1 · Legacy handoffs (handoff-fixtures Q4): refuse unless `legacy_handoff: true`, or run them with a named
   warning by default?** Default: refuse unless opted in (C-HAN-06). All seven committed handoffs are version 1, so a
   re-run of an older round, or a wrapper that runs the loop on one, passes the flag and its rows say `"unlocked"`
   (01g, 06f); new rounds write version 2 (C-HFX-11).
2. **Q2 · Pin the anchor across runs** (the orchestrator passes the reviewed handoff commit, the truth loop's handoff
   `sha`, and the start refuses a handoff that differs from that commit's)? Default: not now (§2 row 20).
3. **Q3 · Anchor the check script too** (its sha256 at start, re-hashed by every guard run)? Default: not now; keep the
   check script outside the repo (§2 row 23).
4. **Q4 · Fail a guard run when a locked path carries skip-worktree or assume-unchanged?** Default: no (sparse
   checkouts set skip-worktree); §2 row 21 waits for the merge gate.
5. **Q5 · A start refusal throws, as today's argument checks do, instead of returning a row with a new status?**
   Default: throw (C-HAN-02's refusal rows; C-HAN-09 (c) keeps the four statuses).
6. **Q6 · Refuse a start answer whose `path` holds a character outside `[A-Za-z0-9._/-]`, or quote Q in the guard
   command?** The start relay's `path` becomes Q in every later command, unquoted like `repo`, H and the check script
   (§2 row 22). Default: not now; a path from `ls-files` with other characters needs the quote, a later round.

---

## 6 · Fixture file convention, tests and the claims map
- **One descriptor per claim** at `fixtures/known-bad/C-HAN-NN.json`: `{"claim", "cases": [{"name" (row id), "why",
  "base" (`G2`, `G1`, `N`, `L:<slug>`, `T`, `program`, `program:G1`, `files`, `skill`), "pre", "args", "env", "check"
  ([old, new] pairs over today's check_handoff.py), "ops" ({label: [shell lines]}), "answers", "patch", "block",
  "expect", "today"}]}`, each case with a non-empty `why` and `today`; no absolute path of any machine; inner ids use
  handoff-fixtures 0.6's areas (`C-V-…`), never another C-HAN id or a near miss of one.
- **Test file:** `skills/execute/scripts/test_handoff_anchor.py`, each test citing `@claim C-HAN-NN` in its docstring;
  scripts and SKILL.md found from its own path; it writes its own stub runtime (the execute skill works alone,
  PIPELINE.md step 8) and imports the R, H1 and H2 builders. **Rows-listed guard (R10):** it names each descriptor's
  rows in a list, `0.8-5` among them; a row the list lacks, a listed row a descriptor lacks, or a case without `why`
  reads red.
- **The claims map** comes from the workflow, run from the repo root: `python3 -I
  plugins/truth-loop/skills/truth-telling/scripts/claims_check.py --root . --claims
  plugins/truth-loop/docs/specs/handoff-anchor-claims.md --tests
  plugins/truth-loop/skills/execute/scripts/test_handoff_anchor.py --fixtures plugins/truth-loop/fixtures/known-bad
  --id-pattern 'C-HAN-[0-9]+' --map-out plugins/truth-loop/docs/specs/handoff-anchor-claims-map.json`. With the tests in
  place it prints `"ok": true` (11 claims, 1 test file, 11 known_bad, 3 source_pins); without them it reports the 11
  claims as orphans without known-bad files (exit 1, expected).
- **This round's handoff** comes from the truth loop's handoff stage (version 2 since C-HFX-11), so it locks the
  `C-HAN-NN.json` files. **The build edits the guard:** the orchestrator runs this round's execute loop from a copy of
  the base execute.workflow.js kept outside the repo (`check_script` as handoff-fixtures §6 says), so no builder edit
  reaches the run that judges it.
