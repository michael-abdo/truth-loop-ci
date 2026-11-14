# Handoff fixtures — claims (truth-loop v2, build step 4)

> source: ../../skills/truth-telling/references/TRUTH-TELLING-DESIGN.md sha256:7b77eef2d8a768f636027a2ac8467ae8ec55a081001638f1c82b9470f78b5196
> source: ../../skills/truth-telling/scripts/claims_check.py sha256:e660de6d462a9e0909115b7cc8baa6c20485e51f54e6ed3714ed2aa73a29861b
> source: ../../skills/execute/scripts/execute.workflow.js sha256:68ea3c6f4173db01f64351d28255a3f71b130ef83f8ae23d3971fce1d7befe43

Written against the doctrine pinned above (★ The Loop; §2.2; §2.7 T1, T2, T3, T4, T10, T12, T13, T15; R1, R2,
R4, R6, R7, R9, R10, R12, R13, R14, R17, R18; §4 rows 5, 6, 10, 11, 13, 25, 28), against `claims_check.py`, pinned
because its `known_bad()` rule decides which fixture file belongs to which claim id and 0.2 restates that rule, and
against `execute.workflow.js`, pinned because its tamper guard (lines 12, 35 and 37-41) is the consumer C-HFX-09 keeps
working. The change request, quoted so the words stay frozen:
- PIPELINE.md, build order, step 4: "`write_handoff` hashes `fixtures/known-bad/**`; `check_handoff` re-checks them".
- PIPELINE.md, I4 Gate: "Before merge, a fresh run re-hashes the locked tests and fixtures and turns every handoff
  test id green." Status: "Tests + claims map hashed; fixtures join in v2."
- PIPELINE.md, cut list, builder file scope: "Fixture tampering falls under I4 once fixtures join the hash set."
- CONFORMANCE.md: INV-I4 "Fixtures (known-bad files) are not hashed or re-checked, so editing or deleting one passes
  the guard"; INV-I3 "Fixtures are also not hash-locked, so deleting or editing one after the handoff goes unseen";
  BOX-06 "Known-bad fixtures sit outside the handoff hashes."; BOX-08 "Fixtures are outside the hash set".

**Reference build ("today").** Base `77778c3` of `truth-loop/v2`: `skills/truth-telling/scripts/write_handoff.py` (98
lines, sha256 `605d3b9aed93b627cbbd33eaefd36184cb38c0e3cf3a6f2a193f143f87c953ce`) and `skills/execute/scripts/check_handoff.py`
(69 lines, `d0b09c91fa0563815b05c84b0bc036909aa289818c20a743e28a601ec1964223`). Named, not pinned, as the build rewrites
both; so too `skills/truth-telling/scripts/truth-loop.workflow.js` (`b108f2ca35f1ecebcfee67b35d2c6a52460f17dfb13c6685e6b3085808696ee4`;
the build changes two lines, C-HFX-11), PIPELINE.md (`18049151ddfaf74d7e1b56ac9ac256f238cb89327f7e435b69c9d837072fab70`)
and CONFORMANCE.md (`883653daa77b52cc46028a8f500a9be62d6a922e21d16912ccd61e9a05d0013c`), which other sessions edit in
place (the rows used sit quoted above). Two existing locked tests stay byte-identical and green:
`skills/execute/scripts/test_check_handoff.py` (`ea511ca1154079e2891c8ff70df5d6717bc7396a9af500bb0446c6d12aab208e`) and
`skills/truth-telling/scripts/test_write_handoff.py` (`b3ce1071f4bd6981441f8d4578a89554e1bedd44039cfa3055b1c5d0f2629092`).

**Scope.** A new `--fixtures` flag of write_handoff.py and the version-2 handoff it writes; how check_handoff.py reads
version 2 and every older handoff; the one argument the truth-loop handoff stage adds. **Tests:** three new files (§6).
**Known-bad fixtures:** `fixtures/known-bad/C-HFX-NN.json` (§6). **Claim ↔ test map:**
`docs/specs/handoff-fixtures-claims-map.json`, written by the workflow, never by hand.

**The gap, observed today** (2026-11-13, scratch copies, root R of 0.6). H1 over R reads exit 0 and
`{"ok": true, "edited": [], "missing": [], "checked": 1, "claims_map": "ok"}` after a byte lands on `C-V-01.json`,
after `C-V-02.json` goes, after `C-V-01.zz.json` arrives. A hand-built version-2 handoff prints the same line after a
fixture edit, with its block set to `"garbage"`, with the block removed, and with `"version": 7`: today's checker
reads neither field. `write_handoff.py … --fixtures fixtures/known-bad` exits 2 with an empty stdout, no file, and
stderr ending `write_handoff.py: error: unrecognized arguments: --fixtures fixtures/known-bad`. So a builder can
weaken, delete or add a known-bad fixture, and the tamper guard still reads ok.

---

## 0 · Shared definitions (every claim uses these words with exactly these meanings)

### 0.1 Words
- **root**: the `--root` folder of either script. Every recorded path sits relative to it, `/`-separated, in normal
  form, never absolute, never starting with `..`.
- **normal form** of a relative path p: `posixpath.normpath(p)` (so `./a//b/` reads `a/b`, and the root itself `.`).
- **folder D**: the fixtures folder, as `--fixtures` names it (write) or `fixtures.dir` records it (check), relative
  to root.
- **map**: the file `--claims-map` names (claims_check.py's `--map-out` output). **claim ids I**: the keys of the
  map's `claims` object (write) or the list `fixtures.claim_ids` (check). **id pattern P**: the map's top-level
  `id_pattern` string (write) or `fixtures.id_pattern` (check).
- **entry**: one name that `os.listdir(root/D)` returns: top level only, files, folders, links and FIFOs alike.
- **readable regular file**: a path where `os.path.isfile` holds (links followed, as today for test files) and
  `open(path, "rb")` reads to the end with no OSError.
- **legacy handoff**: a handoff file with no `version` key, or `"version": 1` as a JSON integer (not `true`, not
  `1.0`). Every handoff today's writer and today's tests produce. **v2 handoff**: `"version": 2`, a JSON integer.
- **family**: the claim ids of one claims doc; the shared folder holds many families' files.
- **t_fix**: 2026-11-13, when these claims froze their oracles.

### 0.2 Which files a handoff locks (the lock set L)
**assigned(n)** for an entry name n = `m.group(0)` where `m = re.match(P, n)`, when m exists and either
`m.end() == len(n)` or `n[m.end()]` is one of `.`, `_`, `-`; otherwise none. This restates claims_check.py's
`known_bad()` (`id_re.match(fn)`, then `fn[len(m.group(0))] in "._-"`).
**L** = the sorted list (Python `str` order) of `normpath(D + "/" + n)` over every entry n with `assigned(n) ∈ I`.

Why this set (and not "every file under the folder"):
- **One rule with the map.** L holds the files claims_check counts toward I3 for these ids; the map keeps the first
  per id (`known_bad`), L keeps all, since a test may read any of them.
- **Other families never join.** Their files carry ids outside I, so a new family leaves every older handoff as it
  was (step 3's 14 `C-CKS-NN.json` files would have moved no other lock). A later id of the same family (`C-V-03`
  beside `C-V-01`, `C-V-02`) stays out too: it belongs to the round that defined it.
- **Top level only, as claims_check reads the folder** (184 entries, no folder at t_fix). A deeper file belongs to
  no claim id, so no handoff locks it (§2 row 21, Q3). An entry assigned to an id of I that is no readable regular
  file (a folder, a FIFO, a dangling link) gets refused at write time (C-HFX-03), never locked as nothing or skipped.

Live at t_fix (`plugins/truth-loop/fixtures/known-bad`, each committed map's own pattern and ids): claims-check 8
ids → 13 files, claims-check-spec 14 → 14, dashboard-match 12 → 21, gate-phase 32 → 101, pipeline-config 10 → 10,
spec-check 16 → 16, agnostic 3 → 3, ledger 6 → 6. Each map's `known_bad` path lies in its set; a narrow reading
(`n == i + ".json"` or `n.startswith(i + ".")`) gives the same eight sets.

### 0.3 The v2 file (write_handoff with `--fixtures`)
The file = `json.dump(doc, f, indent=2)` then `"\n"`, as today, where doc = today's doc for the same arguments
without `--fixtures`, with exactly two changes: `"version": 2` in place of `1`, and one more key, last:
```
"fixtures": {"dir": <normal form of D>, "id_pattern": <P as the map holds it>, "claim_ids": <sorted I>,
             "files": [{"path": <p>, "sha256": <lower-case hex sha256 of the raw bytes of root/p>} for p in L]}
```
Keys in exactly this order, nothing else. `files` follows L's order and never stays empty (C-HFX-03 refuses first).
stdout = the `--out` value as today plus `"\n"`, exit 0, stderr empty; a success replaces an older `--out` whole, as
today, and touches no other file (C-HFX-10 (d)). The block doubles as the audit trail: from it
alone a reader re-derives what got locked and re-checks it; check_handoff reads nothing else to find fixtures (05h).

### 0.4 What check_handoff prints (exit 0 or 1)
One line: `json.dumps(obj)` with default separators, then `"\n"`.
- **Legacy handoff:** today's object, computed as today, plus one key last: `"fixtures": "unlocked"`. Meaning: this
  handoff holds no fixture lock of its own; fixture files count only where `test_files` lists them.
- **v2 handoff:** keys in this order: `ok`, `edited`, `missing`, `checked`, `claims_map` (today's five, computed as
  today), then `"fixtures"` (`"ok"` or `"changed"`), `"fixtures_locked"` (= `len(fixtures.files)`), `"added"`.
  The fixture pass runs after today's test-file and claims-map passes:
  1. Each entry e of `fixtures.files`, in its order: root/e.path no readable regular file → e.path joins `missing`;
     else its sha256 differs from e.sha256 → `edited`. A path already in `edited` or `missing` does not join again.
  2. List root/D. The listing fails (absent, no folder, OSError) → D joins `missing`, after the fixture paths.
     Else every entry n with `assigned(n) ∈ fixtures.claim_ids` (P = `fixtures.id_pattern`) whose
     `normpath(D + "/" + n)` is no locked path joins `added`, sorted.
  `fixtures` = `"ok"` when step 1 finds no locked fixture edited or missing (listed before or not), step 2 lists D,
  and `added` stays empty; else `"changed"`. `ok` = `edited`, `missing` and `added` all empty (today's claims-map
  rule already puts a bad map in one of the first two). Exit 0 when `ok`, else 1.
- **Metric honesty:** `fixtures_locked` never prints 0 (E4 refuses an empty lock first), and a legacy handoff prints
  no count and no `added` list at all: no number and no empty list ever stands for a lock that does not exist.

### 0.5 Refusal texts
**write_handoff, new refusals:** exit 2, empty stdout, stderr exactly the text plus `"\n"`, no file at `--out`, no
new file under root or in `--out`'s folder, and an `--out` file that existed keeps its bytes. They run after every
check of today, in this order (today's checks keep their texts and exit 1, C-HFX-08); D below = the `--fixtures`
value, read relative to root:

| # | When | Text |
|---|---|---|
| F0 | `--fixtures` given twice or more (argparse) | last stderr line `write_handoff.py: error: --fixtures given more than once` |
| F1 | `--fixtures` without `--claims-map` | `--fixtures needs --claims-map` |
| F2 | the value is empty, absolute, or its normal form is `..` or starts with `../` | `fixtures folder must be relative and inside --root: <value as given>` |
| F3 | root/D no folder (absent, a file) | `fixtures folder missing: <value as given>` |
| F4 | listing root/D raises OSError | `fixtures folder unreadable: <value as given>` |
| F5 | map `id_pattern` no string or fails `re.compile`; `claims` no non-empty object, a value of it no object, or a `known_bad` neither a string nor null (absent reads null); or `report.fixtures_checked` not `true` | `claims map gives no fixture rule: <--claims-map value>` |
| F6 | an entry of L no readable regular file (first in L order) | `known-bad fixture not a readable file: <path>` |
| F7 | a map `claims[c].known_bad` string whose normal form is not in L (ids in sorted order, first) | `known-bad fixture missing: <the string as the map holds it>` |
| F8 | ids of I with no path in L | `claims without a known-bad fixture: <json.dumps of the sorted list>` |

**check_handoff, exit 2:** stdout exactly `{"ok": false, "error": "<text>"}` and `"\n"`, nothing hashed. Order:
today's reading (JSON, then `test_files`, today's texts) → E1 → E2 or E3 → E4 → E5.

| # | When | Text |
|---|---|---|
| E1 | `version` present and neither integer 1 nor integer 2 (`true`, `1.0`, `"2"`, `null`, `3`, `0`, `[]`) | `bad handoff: version must be 1 or 2` |
| E2 | v2 and `fixtures` absent or no JSON object | `bad handoff: version 2 needs a fixtures object` |
| E3 | legacy and a `fixtures` key present | `bad handoff: fixtures needs version 2` |
| E4 | v2 and `fixtures.files` absent, no list, or empty | `bad handoff: fixtures.files empty` |
| E5 | v2 and any other fault of the block (C-HFX-06 lists them) | `bad handoff: fixtures malformed` |

### 0.6 Fixture roots and handoffs
**Root R** (each file's exact bytes as a Python literal; `·` = U+00B7 in UTF-8):

| Path | Bytes | sha256 |
|---|---|---|
| `docs/x-claims.md` | `b"# x claims\n\n#### C-V-01 \xc2\xb7 first\nbody\n\n#### C-V-02 \xc2\xb7 second\nbody\n"` | `02724955c9baa36f022de4917c3b6fedb0e06f688b3853e67c13705419e39f4b` |
| `tests/test_x.py` | `b'def test_one():\n    """@claim C-V-01"""\n    assert False\n\n\ndef test_two():\n    """@claim C-V-02"""\n    assert True\n'` | `373f63319b57627b37aafb65797ea13cf4ef53361c6a5bca0a78392a9c51d618` |
| `fixtures/known-bad/C-V-01.json` (f2) | `b'{"claim": "C-V-01", "case": "a"}\n'` | `3f73ddd2662721857038a3cb0786588e91d7cee24a62bad1b73a5f1640aac41d` |
| `fixtures/known-bad/C-V-01.extra.json` (f1) | `b'{"claim": "C-V-01", "case": "b"}\n'` | `11ddc0f5d21647dbe86deffa7807669444f4c9c650c72df8a034af60387be001` |
| `fixtures/known-bad/C-V-02.json` (f3) | `b'{"claim": "C-V-02", "case": "a"}\n'` | `63d56d31ce60f9edd9afed6e11582299ae5de29ea2f227e46d588a74e7b117a2` |
| `fixtures/known-bad/C-W-01.json` | `b'{"claim": "C-W-01"}\n'` | `b2944ca4b4c52cf3e474438b1b364844ee84d39ba9651bd1bfebb9626c66e302` |
| `fixtures/known-bad/README.md` | `b"not a fixture\n"` | `0c93736acbbabd557d02495df5feebe3c07bb0c7ddef62d7d8f577dc241ce704` |
| `fixtures/known-bad/C-V-01x.json` | `b'{"near": "miss"}\n'` | `cf677bccba80b898e6dcc9f02a4a98d6129f4e5208e353cd56fa982e57f47b85` |
| `docs/x-claims-map.json` | pinned claims_check.py, run from outside R: `--root R --claims R/docs/x-claims.md --tests R/tests --fixtures R/fixtures/known-bad --id-pattern 'C-V-[0-9]+' --map-out R/docs/x-claims-map.json` | `0a8a3e6ab3511e906f633948f48ed31250ef8759c3ae9e2f1e34f2262c578131` |

The map's `hash` = `00de10e3564a81a942c10c52f4c9013a64e638d20c79c4179d4ef669777fd7a6`; its `known_bad` for C-V-01
= f1 (the first file claims_check keeps), for C-V-02 = f3. f1, f2, f3 below = these three paths.

**A_R** = today's command form, cwd = R, env `GIT_CEILING_DIRECTORIES` = R's parent (so `tests_worktree_head` reads
`null`): `--root . --slug x --claims-path docs/x-claims.md --claims-commit abc123 --test-command 'python3 -m pytest -q tests/test_x.py' --test-file tests/test_x.py --test-id tests/test_x.py::test_one --test-id tests/test_x.py::test_two --failing tests/test_x.py::test_one --authored-by '{"claims":"m1","tests":"m2","review":"m3"}' --claims-map docs/x-claims-map.json --expect-count 2 --out out.json`.
**H1** = the file A_R writes today: sha256 `679579da271ae4048573b10ac86df78ba6430abf79fc863a6ca658353e11f459`, stdout
`out.json\n`. Its doc, for tests that build it by hand: `{"version": 1, "slug": "x", "claims_path": "docs/x-claims.md",
"claims_commit_sha": "abc123", "test_command": "python3 -m pytest -q tests/test_x.py", "test_files": [{"path":
"tests/test_x.py", "sha256": <test_x.py>}], "test_ids": [test_one, test_two], "baseline": {"failing": [test_one],
"passing": [test_two]}, "authored_by": {"claims": "m1", "tests": "m2", "review": "m3"}, "tests_worktree_head": null,
"claims_map": {"path": "docs/x-claims-map.json", "sha256": <map>, "map_hash": <hash>, "counts": <the map's
report.counts, in the map file's key order>}}` (ids written in full as `tests/test_x.py::test_one`).
**H2** = 0.3 applied to H1 with D = `fixtures/known-bad`: files [f1, f2, f3]; sha256
`118b992d3c6c37a4cea3f5f36d109d065a875dd55aa424dd3619eea108df8f8f` (computed from this recipe at t_fix, by no build).
Check-side tests write H1 and H2 themselves and never run write_handoff.py (§6).

**Root T** (a pattern that is not `C-`): `docs/t-claims.md` = `b"# t\n\n#### T-VX-1 \xc2\xb7 one\n\n#### T-VX-2 \xc2\xb7 two\n"`,
`tests/test_t.py` citing `T-VX-1` and `T-VX-2`, fixtures `T-VX-1.json` and `T-VX-2.case.json`, decoy `C-V-01.json`; map
from claims_check with `--id-pattern 'T-[A-Z]+-[0-9]+'`. **Root MANY:** R and R's map plus 12 files `C-V-02.<s>.json`
(12 distinct random lower-case s; bytes `s + "\n"`), created in shuffled order: 15 locked files.

**Variants** (no fixture echo, T12). A row marked `variants: true` runs on its base and once more on a variant drawn
from `HANDOFF_FIXTURES_TEST_SEED` (random when unset, printed with the values drawn), with all three changes at
once: (1) `fixtures/known-bad` →
`<a>/<b>`, each 3 to 8 random lower-case letters, drawn again if it equals `fixtures`, `known-bad`, `docs`, `tests`
or `sub`; (2) area `V` → 2 to 5 random capitals other than `V`, `W`, `HFX`, in every file name, file text, pattern
and expected value; (3) the tree nested under `plugins/<c>/` with root = the outer folder, so every path carries
the prefix, as in the real layout. A write-side variant regenerates the map with the pinned claims_check.py; a
check-side test writes the map as literal text instead (check_handoff reads only its bytes, `report.ok` and `hash`),
so the execute skill's tests never run claims_check.py. Expected hashes come from the bytes the test wrote.

### 0.7 Evidence floor for every test
- **Evidence:** E1 (exit code) and E3 (stdout and stderr as text; the written file read back by the test with its
  own `open`) from a separate subprocess `[sys.executable, "-I", SCRIPT, …]` with a 120 s timeout: a hang reads red,
  never a retry (R13). Never an in-process import of either script.
- **Oracle (R17):** expected values come from this doc (0.2 to 0.6, the rows of §1, the frozen digests), from the
  bytes and names the test wrote (sha256 by `hashlib` over those bytes), or on live rows from the narrow reading of
  0.2. Never from the script's output and never from a handoff the script wrote.
- **Whole-output comparison:** check rows compare the full stdout line with the expected line; write rows compare
  the full file bytes or the parsed doc against the full expected doc, and stderr against the exact text. A defaulted
  read (`.get("fixtures", "unlocked")`) never stands in: today no new key exists, so a defaulted read would green a
  row today (T2).
- **Missing-script trap:** `python3 -I` on a missing script and today's argparse on `--fixtures` both exit 2 with an
  empty stdout. Every refusal row asserts the exact stderr text, so neither passes one (T1).
- **Permissions:** rows that chmod first assert the effective user id differs from 0; a root run fails such a row,
  never skips it. The test restores modes before cleanup.
- **One run per case, fresh temp folder per case.** Live rows read the repo and never write inside it.
- **Red today:** every test pairs any kept half with a new-behaviour half on the same root, so every test reads red
  on the reference build (0.8); each kept half alone gets proven able to fail by faults planted in a scratch copy of
  today's script (§3).

### 0.8 Today versus after the build (today observed 2026-11-13 on scratch copies)

| Run | Today | After the build |
|---|---|---|
| A_R | exit 0, H1 bytes | the same bytes |
| A_R + `--fixtures fixtures/known-bad` | exit 2, argparse `unrecognized arguments`, no file | exit 0, H2 bytes |
| check H1 on R | `{"ok": true, "edited": [], "missing": [], "checked": 1, "claims_map": "ok"}` | the same plus `"fixtures": "unlocked"` |
| check H1 after a fixture edit, delete or add | exit 0, the line above | exit 0, the line above plus `"fixtures": "unlocked"` |
| check H2 on R | exit 0, the H1 line (fixtures ignored) | exit 0, K0 (C-HFX-04) |
| check H2 after a fixture edit | exit 0, ok true | exit 1, the path in `edited` |
| the six committed handoffs | exit 0, `ok: true`, `claims_map: "ok"` | the same plus `"fixtures": "unlocked"` |
| the workflow's handoff stage | writes version 1 | writes version 2 |

---

## 1 · Claims

Each claim gives its predicate, scope, evidence (0.7 always applies on top), check, violation, known-bad cases
(B_f), live faults (B_o) where they exist, the mutants that must turn its tests red, its tautology notes and what
the reference build does today. Row names (`01a`, `04c`, …) serve as stable ids for the tests author (§6). A file a
row adds or edits holds any bytes the row does not name; "edited" means at least one byte differs.
**K0** = `{"ok": true, "edited": [], "missing": [], "checked": 1, "claims_map": "ok", "fixtures": "ok", "fixtures_locked": 3, "added": []}`.

#### C-HFX-01 · A v2 handoff locks every fixture its own claim ids own, and nothing else
**Predicate.** For every run that writes a file with `--fixtures D` and `--claims-map M`, the list
`[e["path"] for e in fixtures.files]` equals L (0.2) for root, D, M's pattern and M's ids: same members, same order.
**Rows** (A_R + `--fixtures fixtures/known-bad` unless said; files added after the map, before the write):
- 01a R → [f1, f2, f3]: both files of C-V-01, though the map names only f1. `variants: true`.
- 01b R + `C-V-010.json`, `C-V-03.json`, `C-V-01x2.json`, `C-W-02.json`, `.C-V-01.json`, `README2.md` and a folder
  `sub/` holding `C-V-01.json` → [f1, f2, f3]. `variants: true`.
- 01c R + `C-V-01` (no suffix), `C-V-02_b.json`, `C-V-02-c.json` → [`fixtures/known-bad/C-V-01`, f1, f2,
  `fixtures/known-bad/C-V-02-c.json`, f3, `fixtures/known-bad/C-V-02_b.json`].
- 01d T with `--fixtures fixtures/known-bad` → [`fixtures/known-bad/T-VX-1.json`, `fixtures/known-bad/T-VX-2.case.json`].
- 01e MANY → its 15 paths, sorted.
- 01f `--fixtures ./fixtures//known-bad/` → [f1, f2, f3].
- 01g cwd = a folder outside R holding its own `fixtures/known-bad/C-V-02.zz.json`; `--root` R absolute, `--out`
  absolute → [f1, f2, f3].
- 01h (B_o) for each of the six committed handoffs: root = the repo root (the folder holding `plugins/truth-loop`),
  `--fixtures plugins/truth-loop/fixtures/known-bad`, `--test-file` each path of its `test_files`, `--test-id` its
  first test id, `--claims-map` its `claims_map.path`, `--out` a temp file, the other required flags any well-formed
  values → the narrow reading of 0.2 for that map's ids, made at run time and prefixed with the folder (13, 14, 21,
  101, 10 and 16 files at t_fix); no file of another family.
- 01i (B_o) the agnostic map, root = the plugin folder, `--fixtures fixtures/known-bad`, `--claims-map
  docs/specs/agnostic-claims-map.json`, `--test-file skills/pipeline/scripts/test_agnostic_check.py` → the 3
  `fixtures/known-bad/C-AGN-0N.json`.
- 01j R with the map holding `./fixtures/known-bad/C-V-01.extra.json` for C-V-01 and `fixtures//known-bad/C-V-02.json`
  for C-V-02 (two spellings that are not normal form; F7 reads normal forms) → [f1, f2, f3], exit 0.
- 01k R with the map holding `null` for C-V-02 while f3 sits in the folder (L reads the folder, never the map's
  `known_bad`; F8 stays quiet) → [f1, f2, f3], exit 0.

**Scope.** Rows 01a–01k and their variants. **Evidence.** E1 + E3 (the file). **Check.** Run, parse the file, compare
the path list with the row's literal list (live rows: the narrow reading).
**Violation.** A path of L left out, or a path outside L kept; D read against cwd or hard-coded; the default
pattern used in place of the map's; ids taken from file names in place of the map.
**B_f.** 01a–01g, 01j, 01k and the variant runs. **B_o.** 01h, 01i (real maps, the real shared folder: 184 files at
t_fix).
**Mutants.** lock only the map-named file per id (01a, 01c, 01h); lock every entry of D (01a, 01b); prefix test
`n.startswith(id)` (01a for `C-V-01x.json`, 01b); hard-coded `fixtures/known-bad` (the variant runs, 01h); default id
pattern (01d); recursive walk (01b); ids from the names (01b `C-V-03.json`); F7 compares the map's raw string with L
(01j); F8 reads the map's `null` in place of L (01k).
**Tautology.** Each expected list is literal or comes from the narrow reading, never from the script's own listing
(R17, T10). Every row locks 2 or more files, so an empty `files` fails every row. 01b and 01c share a base: a rule too
loose fails 01b, too strict fails 01c. The variants stop a build keyed to `fixtures/known-bad` or `C-V` (T12).
**Today.** Every row: exit 2, argparse error, no file → red.

#### C-HFX-02 · The v2 file has one fixed shape and keeps every other byte of today's file
**Predicate.** (a) The file equals `json.dumps(doc2, indent=2) + "\n"` byte for byte, where doc2 = `json.loads` of
the file the same arguments write without `--fixtures`, with `version` set to 2 and `fixtures` appended last as 0.3
says. On R: sha256 `118b992d…f8f8f` (H2). (b) Each `sha256` = sha256 of the raw bytes of root/path at write time.
(c) `dir` = the normal form of the `--fixtures` value; `id_pattern` = the map's string; `claim_ids` = the map's ids,
sorted. (d) stdout = the `--out` value plus `"\n"`; exit 0; stderr empty.
**Rows.** 02a R (the digest; `variants: true` with the recipe recomputed). 02b `--fixtures ./fixtures//known-bad/` →
the 02a bytes. 02c f3's bytes `b'{"claim": "C-V-02"}\r\n'` → f3's sha256 of those raw bytes. Also 02c with f3 =
`b'\xef\xbb\xbf{"claim": "C-V-02"}\r\n\r\x00\xff\xfe\x80\x00\r\n'` (a BOM, CRLF, a lone CR, NULs and bytes that are
not UTF-8; `02c_odd`), f3 = a BOM before valid UTF-8 text (`02c_bom`), and f1 = 3 MiB, the 256 byte values repeated
12288 times (`02c_big`): each entry holds the digest of the whole raw file. 02d a literal map with
the same content but the `C-V-02` key before `C-V-01` in `claims` → `claim_ids` = [C-V-01, C-V-02]. 02e MANY →
`files` sorted. 02f the variant run → every path carries `plugins/<c>/`, none absolute. 02g `--fixtures .` (the root
as the folder), the root holding its own `C-V-01.json` and `C-V-02.json` and the map's two `known_bad` strings
repointed at them → `dir` `.`, `files` = those two paths with no `./` prefix; the nested `fixtures/known-bad/` files
stay out. Also 02g `--fixtures ..fx`, a folder whose name merely starts with two dots (it names no parent), holding
its own `C-V-01.json` and `C-V-02.json` and the same repointed map → `dir` `..fx`, F2 stays silent. 02h a link
`C-V-02.link.json` beside f3 pointing at the regular file `C-V-02.json` → it joins `files` after f3 with the digest of
the bytes it reads (0.1: links followed), f3's digest.
**Scope.** Rows 02a–02h. **Evidence.** E1 + E3. **Check.** Byte compare for (a); parse for (b)-(d).
**Violation.** Any byte off the recipe: a v1 field changed, the block misplaced, re-keyed or extended, a path absolute
or as typed, `files` unsorted, a hash of anything but the raw bytes.
**B_f.** 02a–02h. **B_o.** 01h's files on the real folder: every `sha256` equals the test's own hash of the real file.
**Mutants.** version stays 1; `fixtures` inserted before `claims_map`; `sort_keys=True`; `dir` as given (02b);
listdir order (02e); hash of `read_text()` with universal newlines (02c); hash of text read strictly, with
replacement, without its BOM, or with its NULs dropped (`02c_odd`, `02c_bom`); hash of a first block only
(`02c_big`); `os.path.join(root, …)` recorded (02f);
`--fixtures .` refused, or a joined path left as `./C-V-01.json` (02g); F2 read as `startswith("..")` or `".." in D`
(02g `..fx`); a link to a regular file refused, skipped, or hashed by its target text (02h).
**Tautology.** H2's digest comes from the recipe at t_fix, never from a build (R17). (a) compares against the
build's own v1 output too, so a build that changes a v1 field in both modes still fails C-HFX-08 (a).
**Today.** exit 2, no file → red.

#### C-HFX-03 · write_handoff refuses a fixture lock it cannot make: exit 2, no file
**Predicate.** For each row: exit 2, empty stdout, stderr exactly the row's text plus `"\n"` (F0: its last line),
no file at a fresh `--out` name, the out folder's listing unchanged; with `--out` naming an existing file of bytes
`b"OLD\n"`, those bytes unchanged.
**Rows** (R, A_R + `--fixtures fixtures/known-bad` unless said):
- 03a `--fixtures` twice → F0.
- 03b A_R without `--claims-map`, with `--fixtures` → F1.
- 03c values `/x`, `../x`, `..`, `fixtures/../../x` and the empty string → F2 with the value (for the empty value the
  text ends `--root: `, a blank and nothing after it).
- 03d values `fixtures/nope` and `docs/x-claims.md` → F3 with the value.
- 03e the folder at mode 0311 → `fixtures folder unreadable: fixtures/known-bad`.
- 03f each of these maps → `claims map gives no fixture rule: docs/x-claims-map.json`: a map claims_check writes
  over R with `--no-fixtures` (`fixtures_checked` false); literal R maps with `"claims": {}`, `claims` removed,
  `claims` a list, one claim's value `"x"`, one `known_bad` = 7, `id_pattern` = 7, `"C-V-["` or removed,
  `report.fixtures_checked` removed or = 1 (`1 == True` in Python). A map with `report.ok` false or no `report` never
  reaches F5: today's check fires first (C-HFX-08 (c)).
- 03g f2 at mode 000 → `known-bad fixture not a readable file: fixtures/known-bad/C-V-01.json`; f2 replaced by a
  folder → the same text; a FIFO `C-V-02.fifo` added → the text with `fixtures/known-bad/C-V-02.fifo` (no hang); a
  dangling link `C-V-02.link.json` → the text with its path; a folder `C-V-01.d/` holding one file → the text with
  `fixtures/known-bad/C-V-01.d`.
- 03h f3 deleted → `known-bad fixture missing: fixtures/known-bad/C-V-02.json`; `--fixtures other` where `other/`
  holds copies of f1, f2, f3 (the wrong folder) → `known-bad fixture missing: fixtures/known-bad/C-V-01.extra.json`,
  also when the map lists its claims as C-V-02, C-V-01 (sorted ids, the first one); a map whose `C-V-02` `known_bad`
  reads `./fixtures/known-bad/C-V-09.json` (not normal form, no such file) → `known-bad fixture missing:
  ./fixtures/known-bad/C-V-09.json`, the string as the map holds it.
- 03i a literal R map whose `C-V-02` `known_bad` reads `null` or has no such key, with f3 deleted → `claims without
  a known-bad fixture: ["C-V-02"]`; both claims' `known_bad` null, listed C-V-02 first, f1, f2, f3 deleted → `["C-V-01", "C-V-02"]`.
- 03j (B_o) the live agnostic map (plugin-folder paths) with root = the repo root and `--fixtures
  plugins/truth-loop/fixtures/known-bad` → `known-bad fixture missing: fixtures/known-bad/C-AGN-01.json`: a map and a
  handoff that disagree on the root never lock.
- 03k the `b"OLD\n"` sentinel at `--out` for 03b, 03g (mode 000) and 03h.
- 03l two faults at once, so the order of 0.5 shows: F0 over F1 (`--fixtures` twice, no `--claims-map`); F1 over F2
  (`/x`) and over F3 (`fixtures/nope`), both without `--claims-map`; F2 over F5 (`/x`), F3 over F5 (`fixtures/nope`)
  and F4 over F5 (mode 0311), each with a `--no-fixtures` map; F5 over F6 (f2 at mode 000, `--no-fixtures` map); F6 over
  F7 (f2 at mode 000, f3 deleted); F7 over F8 (f3 deleted, `C-V-02` `known_bad` null, `C-V-01` `known_bad`
  `fixtures/known-bad/C-V-09.json`: both fire, F7's text shows).

**Scope.** Rows 03a–03l. **Evidence.** E1 + E3 (stderr, the out folder listing, the sentinel bytes).
**Check.** One run per row; compare exit, stdout, stderr; list the out folder.
**Violation.** Exit 0 or 1; a file written (or written, then removed), a temp file left, the sentinel cut; an odd
entry skipped so the write succeeds; a FIFO opened; any other text.
**B_f.** 03a–03i, 03k, 03l. **B_o.** 03j.
**Mutants.** `sys.exit(text)` (exit 1); write before the checks; skip entries that fail to read; `open()` on every
entry (FIFO hang); drop F7; drop F8; accept F1 by locking every entry; last `--fixtures` wins; accept an absolute
folder; accept the bare `..` (03c); accept `fixtures_checked: false`, or test it with `== True` (03f); read the
map's other fields without a check, so a bad one raises or passes (03f); open `--out` for writing before the checks
(03k); list the F7 or F8 ids in map order (03h, 03i); swap two checks of 0.5, F7 and F8 included (03l); print the
normal form in place of the map's string in F7 (03h).
**Tautology.** The exact stderr text makes these rows red today and against a missing script (0.7). A fresh `--out`
name proves "no file" by absence of a name never created; the sentinel proves an existing file survives. The FIFO
row's timeout turns a hang red.
**Today.** exit 2 with argparse's usage text, no file → red on every row (text differs).

#### C-HFX-04 · check_handoff names every locked fixture that changed or vanished, as it names a locked test
**Predicate.** On v2 handoffs: stdout equals the row's line plus `"\n"`; exit 0 for K0 rows, else exit 1. A row
below lists only what differs from K0; each such row also has `"ok": false` and `"fixtures": "changed"`.
**Rows** (R with H2; tree changes after the handoff):
- 04a f2 plus one byte → `edited` [f2]. `variants: true`.
- 04b f3 with one byte changed, same length (`"a"` → `"z"`) → `edited` [f3].
- 04c f3 deleted → `missing` [f3]. `variants: true`.
- 04d f1 replaced by a folder → `missing` [f1].
- 04e f2 at mode 000 → `missing` [f2], printed as the JSON line (no traceback).
- 04f the lists follow the handoff's `files` order, never a sort: f3, f2, f1 edited in that order → `edited` [f1, f2, f3]
  (H2 lists them that way); a hand-built v2 handoff listing f3, f1, f2 with all three edited → `edited` [f3, f1, f2],
  with all three deleted → `missing` [f3, f1, f2] (`variants` false for that last one).
- 04g the folder renamed away → `missing` [f1, f2, f3, `fixtures/known-bad`].
- 04h the folder at mode 0311, files intact → `missing` [`fixtures/known-bad`].
- 04i `tests/test_x.py` and f2 edited → `edited` [`tests/test_x.py`, f2].
- 04j the map and f3 deleted → `missing` [`docs/x-claims-map.json`, f3], `claims_map` `"missing"`.
- 04k H2 with `test_files` [test_x.py, f2] (hand-built, `checked` 2), f2 edited → `edited` [f2] once.
- 04l cwd = a folder outside R holding its own `fixtures/known-bad/` (an edited copy of f2, plus `C-V-02.zz.json`);
  handoff path and `--root` absolute; R untouched → K0, exit 0.
- 04m (B_o) a temp copy of the live folder, the claims-check-spec map and its two test files at their repo paths; a
  hand-built v2 handoff over them (the narrow reading of 0.2, made at run time: 14 files at t_fix; hashes by the
  test); `C-CKS-03.json` edited → `edited` [`plugins/truth-loop/fixtures/known-bad/C-CKS-03.json`], `checked` 2,
  `fixtures_locked` = the number the test locked.
- 04n the root as the folder: a hand-built v2 handoff with `dir` `.` locking the root's own `C-V-01.json` and
  `C-V-02.json`; `C-V-01.json` plus one byte, a new root file `C-V-02.extra.json`, the nested `fixtures/known-bad/`
  files untouched → `edited` [`C-V-01.json`], `added` [`C-V-02.extra.json`] (normal form, no `./`), `checked` 1,
  `fixtures_locked` 2. Also 04n on a folder named `..fx` (`dir` `..fx`, the same edits under it): E5 takes the dir,
  `edited` [`..fx/C-V-01.json`], `added` [`..fx/C-V-02.extra.json`].
- 04o f1 replaced by a link to a regular file holding f1's exact bytes (links are followed, 0.1) → K0: exit 0, f1
  unchanged.
- 04p a fixture no text reading keeps, locked and left alone → K0: exit 0 (a hand-built H2 whose digest for that file
  comes from the very bytes the tree writes). Three cases: f3 = a BOM, CRLF, a lone CR, NULs and bytes that are not
  UTF-8 (`04p_odd`); f3 = a BOM before valid UTF-8 text (`04p_bom`); f1 = 3 MiB, the 256 byte values repeated 12288
  times (`04p_big`).
- 04q f3 changed in a way a text reading hides, valid UTF-8 both before and after, H2 as built → `edited` [f3]: LF to
  CRLF (`04q_crlf`); a BOM before the text (`04q_bom`).
- 04r f1 replaced by a FIFO (a named pipe) → `missing` [f1]: no readable regular file, and nothing opens it (an `exists`
  reading opens the pipe and blocks; the 120 s timeout reads that red). Skipped only where the platform cannot make a FIFO.
- 04s f1 replaced by a link to `/dev/null` → `missing` [f1]: the link is followed, but the target is no regular file (an
  `exists` reading opens it, reads it empty and reports `edited`).

**Scope.** Rows 04a–04s. **Evidence.** E1 + E3. **Check.** Whole-line compare.
**Violation.** Exit 0 on a fault row; a fault path absent from `edited`/`missing` (or only in a key the guard never
reads); a traceback; a path listed twice; any other byte.
**B_f.** 04a–04l, 04n–04s. **B_o.** 04m.
**Mutants.** today's code (block ignored); compare size; fixture faults in a separate key only; `ok` computed before
the fixture pass; no try around the hash (04e); no de-duplication (04k); cwd-relative folder (04l); sorted
`edited` and `missing` (04f); `fixtures_locked` = files found (04c); listing failure ignored (04h); `dir` `.` refused,
an `added` or locked-set path joined without its normal form, or a recursive listing (04n); `dir` read as malformed
when it starts with, or holds, two dots without being `..` or `../…` (04n `..fx`); a locked link read as missing (04o);
the fixture hashed as decoded text (universal newlines, strict, with replacement, without its BOM) or with its NULs
dropped or cut at a first block (04p); hashed as text only when it decodes, so a valid-text change hides (04q); `isfile` read as
`exists` in the fixture pass (04r: a FIFO in place of a locked fixture blocks the open; 04s: a link to `/dev/null` reads
empty and gives `edited`, where `isfile` gives `missing` for both). The try that 04e forces covers a folder alone, which
is why 04d does not tell the two apart.
**Tautology.** Whole-line comparison: a missing, extra or re-ordered key fails (T3). `fixtures_locked` stays exact
(3, 14). 04b stops a size test; 04l stops a cwd read. Expected hashes come from the test's bytes (R17): in 04p and
04q the test hashes the very base64 bytes (and `times`) it writes, never a number from this doc or a script.
**Today.** 04a–04h, 04l, 04m, 04n, 04o, 04p, 04q, 04r and 04s print today's ok line (`checked` 1; 04m: 2), exit 0 (the gap; 04n exits 0
where it should exit 1); 04i–04k exit 1 without the three new keys → every row red.

#### C-HFX-05 · A file added for the handoff's own claim ids counts as a change; nothing else does
**Predicate.** As in C-HFX-04, rows listing their difference from K0 (with `"ok": false`, `"fixtures": "changed"`,
exit 1), or K0 exactly (exit 0).
**Rows** (R with H2):
- 05a `C-V-02.new.json` added → `added` [`fixtures/known-bad/C-V-02.new.json`]. `variants: true`.
- 05b `C-V-01` (no suffix) added → `added` [`fixtures/known-bad/C-V-01`].
- 05c an empty folder `C-V-01.d/` → `added` [`fixtures/known-bad/C-V-01.d`].
- 05d a FIFO `C-V-02.fifo` → `added` [`fixtures/known-bad/C-V-02.fifo`], no hang.
- 05e f2 renamed `C-V-01.renamed.json` → `missing` [f2], `added` [`fixtures/known-bad/C-V-01.renamed.json`].
- 05f `C-V-02_b.json` then `C-V-01-b.json` added → `added` [`fixtures/known-bad/C-V-01-b.json`, `fixtures/known-bad/C-V-02_b.json`].
- 05g `C-V-03.json`, `C-V-010.json`, `C-V-01x2.json`, `C-W-02.json`, `README2.md`, `.C-V-01.json` and `sub/C-V-01.json`
  added → K0, exit 0. `variants: true`.
- 05h the map deleted and `C-V-02.new.json` added → `missing` [`docs/x-claims-map.json`], `claims_map` `"missing"`,
  `added` [`fixtures/known-bad/C-V-02.new.json`]: the ids come from the handoff, not from the map.
- 05i (B_o) a hand-built v2 handoff over the live folder for the claims-check-spec map (built as in 04m), checked
  against the live repo root → `{"ok": true, "edited": [], "missing": [], "checked": 2, "claims_map": "ok", "fixtures": "ok", "fixtures_locked": 14, "added": []}`
  (14 = the number the test locked, at t_fix), exit 0, though every other family's files (170 at t_fix) share the
  folder. On the 04m temp copy:
  `C-CKS-15.json` and `C-GATE-33.json` added → the same line; `C-CKS-03.extra.json` added → `added`
  [`plugins/truth-loop/fixtures/known-bad/C-CKS-03.extra.json`], exit 1.
- 05j two links added, `C-V-01.link.json` to the regular file `C-V-01.json` and `C-V-02.dangling.json` to nothing →
  `added` [`fixtures/known-bad/C-V-01.link.json`, `fixtures/known-bad/C-V-02.dangling.json`] (0.1: an entry is any
  kind).

**Why an added file counts.** It changes what the claim's known-bad set means: a test that reads every `<id>*` file
meets a case no reviewer saw, a test that reads the first file in sorted order can meet a new file in place of the
locked one, and claims_check's `known_bad` pointer for the id moves on the next map run. R14 treats a change to a
check's fixtures as a change to the check: it needs review, so the guard must stop it as it stops an edit.
**Scope.** Rows 05a–05j. **Evidence.** E1 + E3. **Check.** Whole-line compare.
**Violation.** An added file for a handoff id read as fine; a file outside the handoff's ids counted; `added`
unsorted; ids read from the map file.
**B_f.** 05a–05h, 05j. **B_o.** 05i.
**Mutants.** no listing; every new entry of D counted (05g, 05i); prefix test (05g `C-V-010.json`, `C-V-01x2.json`);
recursive listing (05g); added paths put in `edited` (05a); ids from the map file (05h); insertion order (05f); links
left out of the listing, or only live ones counted (05j). Not a
mutant (it behaves the same): telling "already locked" by base name in place of the path, because E5 keeps every locked
path inside `dir`.
**Tautology.** 05g and 05i hold K0 or exit 0, so a build that reads every change as tamper fails them, as a build
that ignores additions fails 05a–05f: the predicate pins both directions (T3). 05d's timeout turns a hang red.
**Today.** exit 0 without the new keys on every row → red.

#### C-HFX-06 · A malformed v2 handoff gets refused before anything gets hashed
**Predicate.** For each row: exit 2 and stdout exactly `{"ok": false, "error": "<text>"}` plus `"\n"` (0.5 E1–E5).
**Rows** (built from H2 on R unless said):
- 06a `fixtures` removed (the downgrade a hand edit makes); `fixtures` = `null`, `"garbage"`, `[]` → E2.
- 06b H1 plus H2's `fixtures` block; an unversioned copy of H1 plus the block → E3.
- 06c `version` = `3`, `0`, `"2"`, `"1"`, `2.0`, `1.0`, `true`, `false`, `null`, `[]` → E1; `3` with the block
  removed too → E1, never E2.
- 06d `fixtures.files` = `[]`, removed, `"x"` → E4.
- 06e one fault each, the rest of H2 kept → E5: an entry without `sha256`; a `sha256` of 63 characters, of 65, of 64
  hex digits and a newline, in upper case, or = 7; an entry without `path`; an entry that is the string `"x"`; `path`
  = 7; `path` = `/x/C-V-01.json`; `path` = `fixtures/known-bad/../known-bad/C-V-01.json`; `path` =
  `docs/C-V-01.json`; `path` = `fixtures/known-bad/sub/C-V-01.json`; `path` naming `C-W-01.json`, `README.md` or
  `C-V-01x.json` in the folder; one entry twice; an extra key in an entry; an extra key in `fixtures`; `dir`,
  `id_pattern` or `claim_ids` removed; `dir` = `/x`, `../x` or `..` (every path moved under it, so only the `dir`
  rule can fire), `fixtures/known-bad/`, or 7; `id_pattern` = `C-V-[` or 7; `claim_ids` = `[]`, `[1]`, the string
  `"C-V-01,C-V-02"` (every id of the three entries sits in it as a substring, so only the list rule can fire), the
  object `{"C-V-01": 1, "C-V-02": 1}` (an `in` test reads its keys), or a list that holds both real ids plus a `1` first
  or last (only the string rule can fire). `claim_ids` = `[]` has no observable effect of its own: E4 lets at least one
  entry through, and that entry's `assigned(basename) ∈ claim_ids` fails on an empty list, so the same E5 follows
  either way; the row stays as the plain B_f and a mutant that drops only the emptiness rule counts as equivalent.
- 06f 06a, 06c and 06e on a tree where f1, f2, f3 and the test file all got edited → still exit 2 with the same text.
- 06g order: H2 with `test_files` removed and `version` = 3 → today's `{"ok": false, "error": "bad handoff: 'test_files'"}`.
- 06h order of E1, E3, E4, E5, two faults at once: version 1 with a block whose `files` are `[]`, or that holds an extra
  key → E3; version 3 with those two blocks → E1; version 2 with `files` `[]` and an extra key, or `[]` and `id_pattern`
  = 7 → E4; version 2 with `files` `[]` and, all at once, an extra key, `dir` = `""`, `id_pattern` = 7 and `claim_ids`
  = `[]` → E4 (E4 comes before every block fault of E5).

E5 in full: the block holds exactly `dir`, `id_pattern`, `claim_ids`, `files`; `dir` is a non-empty string, not
absolute, equal to its normal form, whose normal form is neither `..` nor starts with `../`; `id_pattern` is a string
that compiles; `claim_ids` is a non-empty list of strings; each entry holds exactly `path` and `sha256`, `sha256`
matches `[0-9a-f]{64}` in full, `path` is a string equal to `normpath(dir + "/" + basename(path))` with
`assigned(basename(path)) ∈ claim_ids`; no two entries share a path.
**Scope.** Rows 06a–06h. **Evidence.** E1 + E3. **Check.** Whole-line compare.
**Violation.** A malformed v2 handoff read as legacy or as locked; an entry skipped; a bool or float version taken
(`True == 1` in Python); hashing before validation, of a fixture or of a test file (06f then prints exit 1).
**B_f.** 06a–06h. **B_o.** none: no v2 handoff exists at t_fix.
**Mutants.** unknown version read as legacy (06c); missing block read as legacy (06a); block ignored under version 1
(06b); `isinstance(v, int)` (06c `true`); empty `files` accepted (06d); entries outside the rule accepted (06e);
duplicates accepted (06e); validation after the hash pass, or skipped when a test file changed (06f); a `$`-anchored or unbounded digest rule (06e);
`dir` = `..` taken (06e); a `claim_ids` string, object or list with a stray non-string taken (06e); E4 and E5 swapped,
E4 moved behind the `dir`, `id_pattern` or `claim_ids` check, or the block validated before the version (06h).
**Tautology.** Each row asserts the exact text, so one generic refusal fails the rows of the other texts, and a crash
(no JSON) fails all of them (T1).
**Today.** exit 0, `ok: true` on every row but 06g → red; 06g holds today's bytes and pairs with 06c in one test.

#### C-HFX-07 · A legacy handoff keeps today's verdict and bytes, and says its fixtures are unlocked
**Predicate.** For every legacy handoff with no `fixtures` key (one with the key reads E3, C-HFX-06): exit code as
today; for exit 0 and 1, stdout = today's line with its final `}` replaced by `, "fixtures": "unlocked"}`; never
`"ok"` or `"changed"` for `fixtures`, never `fixtures_locked` or `added`. Every input that exits 2 today keeps
today's exit-2 bytes, whatever its `version` (today's reading runs first, 06g).
**Rows:**
- 07a (B_o) the six committed handoffs, run from the repo root with `--root .` → exit 0 and exactly
  `{"ok": true, "edited": [], "missing": [], "checked": N, "claims_map": "ok", "fixtures": "unlocked"}` with N = 2
  (claims-check), 2 (claims-check-spec), 7 (dashboard-match), 22 (gate-phase), 11 (pipeline-config), 18 (spec-check),
  each named by its slug, never found by a glob (later rounds add handoffs of their own).
  Precondition, asserted first: the test re-hashes each handoff's test files and map and finds them equal, the map's
  `report.ok` true and its `hash` equal to `map_hash` (true at t_fix). A failed precondition fails the row with the
  drifted path named: the fix is a new handoff, never a looser test.
- 07b H1 on R → `{"ok": true, "edited": [], "missing": [], "checked": 1, "claims_map": "ok", "fixtures": "unlocked"}`, exit 0.
- 07c H1, test_x.py edited, the map deleted → `{"ok": false, "edited": ["tests/test_x.py"], "missing": ["docs/x-claims-map.json"], "checked": 1, "claims_map": "missing", "fixtures": "unlocked"}`, exit 1.
- 07d H1, f2 edited, f3 deleted, `C-V-02.new.json` added → 07b's line, exit 0: no lock, so nothing to compare;
  the marker keeps that from reading as locked.
- 07e the shape of test_check_handoff.py (only `test_files`, no `version`) → `{"ok": true, "edited": [], "missing": [], "checked": 1, "claims_map": null, "fixtures": "unlocked"}`;
  and test_check_handoff.py itself, unedited, passes its 4 tests against the build.
- 07f today's exit-2 bytes: `{}` → `{"ok": false, "error": "bad handoff: 'test_files'"}`; the text `nope` →
  `{"ok": false, "error": "bad handoff: Expecting value: line 1 column 1 (char 0)"}`; `{"test_files": []}` and
  `{"test_files": "abc"}` → `{"ok": false, "error": "bad handoff: test_files empty"}`; `{"test_files": [{"path": "x"}]}`
  → `{"ok": false, "error": "bad handoff: 'sha256'"}`; a handoff name `nope.json` that does not exist, relative to cwd →
  `{"ok": false, "error": "bad handoff: [Errno 2] No such file or directory: 'nope.json'"}`.

**What the execute loop sees.** The guard (execute.workflow.js lines 37-41) keeps `{ok: true}` and drops the raw
output on a pass; on a fail it keeps the whole guard answer.

| Handoff | Tree after the handoff | check exit | Guard | Unit |
|---|---|---|---|---|
| legacy | tests untouched | 0 | ok | goes on; `"fixtures": "unlocked"` reaches only `raw`, dropped on a pass |
| legacy | a test edited or gone | 1 | not ok | `failed_test_tamper`, run stops |
| legacy | a fixture edited, gone or added | 0 | ok | goes on, as today (Q4) |
| v2 | untouched | 0 | ok | goes on |
| v2 | a fixture edited, gone, unreadable or added; the folder gone or unlistable | 1 | not ok; the path sits in `edited`, `missing` or `added` of `raw` | `failed_test_tamper`, run stops |
| v2 | malformed (C-HFX-06) | 2 | not ok | SKILL.md step 0 stops first; inside the loop `failed_test_tamper`, `raw` says `bad handoff: …` |

The orchestrator sees `"fixtures": "unlocked"` where it runs check_handoff itself (SKILL.md steps 0 and 3).
**Scope.** Rows 07a–07f. **Evidence.** E1 + E3; 07e also the pytest run of the unedited file; build review: `git
diff <base>..<build>` leaves test_check_handoff.py and every committed handoff, map and claims doc unchanged.
**Violation.** The marker missing, misplaced or another word (`"ok"` reads as locked); any other byte changed; a
key added to exit-2 output; an unversioned handoff refused (`test_match` turns red).
**B_f.** 07b–07f. **B_o.** 07a (six real handoffs over the real tree).
**Mutants** (07a, 07b, 07f also run against faults planted in a scratch copy of today's script, §3): `sort_keys`;
compact separators; the marker first; `"fixtures": "ok"`; the marker in exit-2 output; version-less read as v2.
**Tautology.** The expected lines sit in this doc (R17). The precondition of 07a keeps a drifted tree from passing or
failing for the build's sake. 07d pins the residual on purpose: a legacy handoff never claims a lock.
**Today.** every exit-0/1 row lacks the marker → red; 07f holds today's bytes and pairs with 07b in one test.

#### C-HFX-08 · Without `--fixtures`, write_handoff writes today's bytes
**Predicate.** (a) A_R → exit 0, stdout `out.json\n`, stderr empty, file sha256 `679579da…11f459` (H1; on a variant:
the H1 recipe of 0.6 filled with the variant's names and hashes), paired in the same test with (b) A_R +
`--fixtures fixtures/known-bad` → H2's bytes (on a variant: the recipe of 0.3). (c) Today's refusals keep text, exit 1 and "no
file", also with `--fixtures fixtures/known-bad` added (today's checks run first): `--test-file tests/nope.py` →
`test file missing: tests/nope.py`; `--claims-map docs/nope.json` → `claims map missing: docs/nope.json`; `--failing
tests/test_x.py::zzz` → `failing ids not in test_ids: ['tests/test_x.py::zzz']`; `--test-id tests/test_x.py::` →
`malformed test ids (blank name, whitespace, or unbalanced []): ['tests/test_x.py::']`; `--expect-count 3` →
`expected 3 distinct test ids, got 2; the shell dropped or split ids (zsh globs unquoted [...])`; a map whose `report`
holds `ok` false, findings `["x"]` and `fixtures_checked` false → `claims map reports findings; fix them before the
handoff: ["x"]`, the same text ending `: null` for a map with no `report` (each stderr = text plus `"\n"`). (d) test_write_handoff.py, unedited, passes its 5 tests (it imports `well_formed_id` from the
script). (e) A_R without `--claims-map` → version 1, `"claims_map": null`, no `fixtures` key.
**Scope.** A_R and its variants for (a), (b); every row of (c); the build commit for (d).
**Evidence.** E1 + E3; build review for (d) (`git diff`).
**Violation.** A version-2 file or any `fixtures` key (even `null`) without the flag; a folder taken from the map by
default; a changed byte of H1; today's refusals moved after the fixture checks or given exit 2.
**B_f.** (a) on R and its variants; (c). **B_o.** none needed: (a) runs today's command form.
**Mutants** (planted in a scratch copy of today's script, §3): `indent=4`, `sort_keys=True`, no final newline,
`"fixtures": None`, version 2 always: each moves H1's digest. On the build: `--fixtures` default on (a); fixture
checks first (c).
**Tautology.** H1's digest came from the reference build at t_fix (R17), never from a build's output. The pairing
with (b) keeps the test red today without weakening (a).
**Today.** (a), (c), (d), (e) hold; (b) reads red, so each test reads red.

#### C-HFX-09 · The execute guard's contract holds on both versions
**Predicate.** For every row of C-HFX-04, -05, -06 and -07, run as the guard runs it, `python3 <check_handoff.py>
<handoff> --root <repo>` with cwd = the repo and the handoff path relative to it (once more with both paths
absolute): (a) stdout = one line ending `"\n"` that parses as one JSON object; (b) `ok` is a bool and `ok` ⇔ exit 0;
(c) exit 0/1 rows hold `edited` and `missing` as lists of strings (v2 also `added`), and every path the row faulted
sits in `edited` ∪ `missing` ∪ `added`; (d) exit-2 rows hold `"ok": false`; (e) the bare form `check_handoff.py
<handoff>` with cwd = root (default `--root .`) gives the same bytes as `--root .`. No new required argument.
**Scope.** All rows named, both path forms. **Evidence.** E1 + E3.
**Violation.** A pretty-printed or multi-line output; exit 1 with `ok` true or exit 0 with `ok` false; a fault path in
no list; a new required flag.
**B_f.** The fault rows of C-HFX-04, -05, -07 (07c). **B_o.** 07a, 05i through the same command form.
**Mutants.** `indent=2` on stdout (a); exit taken from `edited` only (c on 05a); a required `--fixtures-dir` (e).
**Tautology.** (c) asserts membership of the row's own fault path, never "some list non-empty".
**Today.** v2 fault rows exit 0 with `ok` true → (b), (c) red; legacy rows red through C-HFX-07's line.

#### C-HFX-10 · Write then check agree, change nothing, and repeat byte for byte
**Predicate.** (a) write_handoff with `--fixtures` over R, MANY, T and the variants, then check_handoff over the same
tree → K0 (MANY: `fixtures_locked` 15; T: 2), exit 0. (b) (B_o) a v2 handoff written for the claims-check-spec map
over the live repo root (`--out` in a temp folder) and checked there → 05i's line, exit 0. (c) check_handoff twice →
the same stdout, and the tree's snapshot (every relative path under root with its mode, and its bytes for a regular
file; a folder, FIFO or link by type alone, never opened) and the handoff's bytes stay unchanged, also when the file
lies in another layout than write_handoff's (the same document, sorted keys, compact, no final newline). (d) write_handoff twice with the same arguments → the same file bytes; the snapshot of root
minus `--out` unchanged. (e) every refusal of C-HFX-03 and C-HFX-06 leaves the snapshot unchanged.
**Scope.** As listed. **Evidence.** E1 + E3, snapshots taken by the test.
**Violation.** check rewriting the handoff (re-hashing into it), writing a cache, a lock or a log under root;
write touching a fixture (bytes or mode); two runs that differ (set order).
**B_f.** (a), (c)–(e) on R. **B_o.** (b).
**Mutants.** check writes `fixtures` hashes back into the handoff (c); check rewrites the handoff in write_handoff's
own layout (c, the compact-layout case); a cache file under root (c); write normalises
newlines in a fixture in place (d); `files` from a set (d on MANY).
**Tautology.** The round trip proves the two scripts agree, not that either holds the truth: C-HFX-01 to -07 pin each
side against this doc's oracles, so a shared mistake in both still fails those claims (T10, T15).
**Today.** (a), (b) red (write refuses the flag); (c)–(e) pair with (a) in one test.

#### C-HFX-11 · The truth-loop handoff stage passes the folder claims_check read
**Predicate.** In `skills/truth-telling/scripts/truth-loop.workflow.js`: (a) the object literal `const handoffCfg =
{ … }` holds the property `fixtures: FIXTURES` exactly once, where `FIXTURES` is the one `const FIXTURES =
A.fixtures_dir || 'fixtures/known-bad'` and both claims_check command templates still read `--fixtures
${wt}/${FIXTURES}`; (b) the Python text between `const PY = String.raw\`` and the next backtick (exactly one such
literal, holding no `${`), run as the handoff prompt runs it (`python3 - <root> <run_cmd> <cfg json>`, cwd = root,
`run_cmd` = `<sys.executable> -m pytest -q tests/test_x.py`, cfg with every key handoffCfg sets plus `fixtures` =
`fixtures/known-bad`) on R, exits 0, and the handoff at `cfg["out"]` holds `version` 2 and exactly H2's `fixtures`
block; (c) the same on a variant tree, cfg `fixtures` = its folder → `fixtures.dir` = that folder; (d) the same with no
`fixtures` key in cfg → a non-zero exit and no file at `cfg["out"]` (never a silent version 1).
(e) Build review: `git diff <base>..<build> -- skills/truth-telling/scripts/truth-loop.workflow.js` changes exactly two
lines: base line 424 (the `cmd += ["--authored-by", …]` line) gains `"--fixtures", cfg["fixtures"],` after
`cfg["map"],`, and base line 436 gains `fixtures: FIXTURES,` after `map: MAP,`. Nothing else in that file changes.
**Scope.** The real workflow file for (a), (b), (e); R and a variant tree for (b)–(d).
**Evidence.** E3 (the workflow text, the handoff file the extracted text wrote); E1 (its exit).
**Violation.** The property missing or fed another value (`MAP`, a literal folder); the flag appended only when the key
exists; the PY passing a folder of its own; other lines of the workflow edited.
**B_f.** (c), (d); text mutants of the workflow (copies, never the real file): property removed, `fixtures: MAP`,
`fixtures: 'fixtures/known-bad'`, `cfg.get("fixtures")` with a guarded append. **B_o.** (a), (b) on the real file.
**Tautology.** (a) alone would be a text proxy (T4); (b)–(d) run the very Python the handoff agent runs, so a flag
that never reaches write_handoff fails them. The test passes `sys.executable` in `run_cmd` at run time and writes no
absolute path into any file it commits.
**Today.** (a) red (no property); (b), (c) write version 1 → red; (d) writes version 1 → red.

---

## 2 · Loophole register (how a build could fake green, and which claim stops it)

| # | Fake-green route | Stopped by |
|---|---|---|
| 1 | Keep today's checker: read no `fixtures` block | C-HFX-04, -05, -06 |
| 2 | Lock only the map's first file per claim | C-HFX-01 01a, 01c, 01h |
| 3 | Lock every file of the shared folder, so a new family turns older handoffs red, or `added` loses its meaning | C-HFX-01 01b; C-HFX-05 05g, 05i |
| 4 | A prefix test (`startswith(id)`) in place of the rule | C-HFX-01 01b; C-HFX-05 05g |
| 5 | Hard-code the folder or the id pattern | variants; C-HFX-01 01d, 01h; C-HFX-11 (c) |
| 6 | Compare size or mtime, hash decoded text (universal newlines, strict, with replacement, BOM or NULs dropped), or hash a first block only | C-HFX-04 04b, 04p, 04q; C-HFX-02 02c (`02c_odd`, `02c_bom`, `02c_big`) |
| 7 | Report a fixture fault in a key the guard does not read | C-HFX-04 (lists); C-HFX-09 (c) |
| 8 | Crash on an unreadable fixture | C-HFX-04 04e |
| 9 | Skip an unreadable, odd or id-named-folder entry at write time | C-HFX-03 03g |
| 10 | Write or read an empty lock as fine (vacuous, T2) | C-HFX-03 03f, 03i; C-HFX-06 06d |
| 11 | Downgrade: version 2 with no block read as legacy | C-HFX-06 06a |
| 12 | Call a legacy handoff locked (`"fixtures": "ok"`) | C-HFX-07 |
| 13 | Change a byte of today's outputs, or add a key to exit-2 output | C-HFX-07 07a, 07f; C-HFX-08 (a) |
| 14 | Switch the lock on by default so today's argv writes version 2 | C-HFX-08 (a) |
| 15 | Resolve paths against cwd | C-HFX-01 01g; C-HFX-04 04l |
| 16 | Write first and check after, or truncate an old `--out` | C-HFX-03 (no file), 03k |
| 17 | Re-hash into the handoff, rewrite it (in write_handoff's layout, which keeps the bytes on a file it wrote), or cache state | C-HFX-10 (c), the compact-layout case |
| 18 | Pass the flag only sometimes, or another folder | C-HFX-11 (a), (d) |
| 19 | Pass a refusal row by crashing or by argparse's exit 2 | exact stderr texts (0.7) |
| 20 | Count additions only for ids the map file still lists | C-HFX-05 05h |
| 21 | Residual: a test reads a fixture file no claim id owns (nested, shared, near-miss name) | open by design (0.2, Q3): claims_check counts none of them either; the tests lens should flag such a read |
| 22 | Residual: edit the handoff file itself (rewrite a hash, or rewrite version 2 as version 1) | open (Q5); a version-2 file with the block cut reads E2 (06a); a full rewrite to version 1 prints `"unlocked"`, never `"ok"` |
| 23 | Residual: legacy handoffs stay unlocked and the guard drops the marker on a pass | open (Q4); new rounds write version 2 once C-HFX-11 lands |
| 24 | Residual for this build: the guard runs the check_handoff.py the builder edits (doctrine §4 row 25) | §6: the orchestrator passes `check_script` = a copy of the base check_handoff.py kept outside the repo |
| 25 | Handle only the usual folder and the usual file: refuse or mangle `.` or `..fx` as the folder (`./C-V-01.json` in `files` or `added`), or treat a link as no entry (refuse a link to a regular file, skip it, hash its text, read it as missing, leave a new link out of `added`) | C-HFX-02 02g, 02h; C-HFX-04 04n, 04o; C-HFX-05 05j |

---

## 3 · Mutation sweep for the tests author (R18)

**Recorded at t_fix on the kept halves** (faults planted in scratch copies of today's scripts; no prototype of the new
behaviour exists): write_handoff with `indent=4`, `sort_keys=True`, no final newline, `"fixtures": None`, and
`"version": 2` each moved H1's digest (5 of 5 red under C-HFX-08 (a)); check_handoff with `sort_keys=True`, compact
separators, `"fixtures": "ok"` appended, and the marker placed first each turned all six 07a rows red (4 of 4), and
today's unmodified script turns them red too (no marker).

**For the tests author and the reviewer, on the build** (each planted in a scratch copy, never committed; every one
must turn at least the rows named red): the Mutants line of every claim in §1, plus the two universal ones, null-target
(the build's fixture code removed: every new-behaviour row red) and null-oracle (one expected path or hash in a
descriptor replaced by a wrong one: its row red). A mutant that survives means a missing case: add a row, never drop
the mutant.

**Recorded at the review** (a prototype of the new behaviour, written from this doc alone, kept in scratch and never
committed; every figure comes from a run):

- **Control.** The prototype turns all 185 tests green (181 at the first review run, plus the four of rows 04r and 04s),
  with the variant seed unset (a random draw) and with `HANDOFF_FIXTURES_TEST_SEED` set to 7, 12345 and 424242.
  Today's scripts turn the same 185 red (181 at the first run, every failure an `AssertionError`). That run is the null-target mutant (the build's fixture code absent).
- **Planted faults.** 193 faults, one at a time, each in a scratch copy: 98 in write_handoff (one of them a no-op
  control), 89 in check_handoff, 5 in the workflow stage, and today's check_handoff standing in for a checker that
  ignores the block. They hold the Mutants line of every claim in §1 and 24 digest shapes (12 in the writer, 12 in the
  checker): first 64 KiB or 1 MiB only, universal newlines, trailing or edge whitespace stripped, decode with
  replacement, BOM or NUL dropped, line by line, text when it decodes and bytes otherwise. 190 of the 193 turn at
  least one test red (189 at the first run; `isfile` → `exists` joined them once rows 04r and 04s existed).
- **The three that stay green**, each on purpose: the no-op control; the locked test matched by its base name (under E5
  every locked path sits directly in `dir`, so no input tells the two apart); an empty `claim_ids` accepted by the
  checker (the `files` rule refuses the same block with the same text).
- **`isfile` → `exists` is a real mutant** (the first run took it for an equivalent, on the ground that the `try` 04e
  forces reads a folder as missing either way; that holds for a folder only). The two builds differ when a locked
  fixture path becomes a FIFO (`isfile`: `missing` at once; `exists`: the open blocks) or a link to `/dev/null`
  (`isfile`: `missing`; `exists`: read empty, `edited`). Rows 04r and 04s kill it: planted in a scratch copy of the
  prototype checker, 04r goes red through the 120 s timeout and 04s through `edited` (each with its C-HFX-09 row),
  while 04d and 04o stay green; the unplanted prototype turns both green under the four seeds above.
- **The same kind of sweep on the first tests** left 7 faults green. Two were read as the equivalents above (`isfile` → `exists` was not
  an equivalent, see the bullet above). Five were real gaps and got rows: validation skipped when a test file changed (06f now edits one), a checker that rewrites
  the handoff in another layout (10c compact), F2 dropping a bare `..` (03c dotdot), F7 comparing the map's raw string
  (01j, 03h raw string), and F8 ids left unsorted (03h wrong folder reversed, 03i two ids, 03i absent).
- **Null-oracle.** 45 passes over 28 keys. Each pass sets one expected-value key to a wrong value in one row at a
  time (for a list: its first item, its last item, one extra item, or one missing item), 656 rows in all, and
  each perturbed row turned its own test red. The one count that reads otherwise belongs to the harness: a blank `why`
  in a C-HFX-10 row stops the roundtrip file at collection (the descriptor guard, exit 2), which the harness did
  not count as red; run by hand, each of those 7 rows stops the file that way.

---

## 4 · Out of scope
- A generic runner that runs each claim's test against its known-bad fixture and demands red (INV-I3, rest).
- The sharded merge check (INFRA-03).
- Ledger gate rows and a merge step (BOX-08, rest).
- The different-model fallback flag (BOX-06, rest).
- Rewriting the six committed handoffs as version 2, or regenerating any committed map: a new truth-loop round writes
  its own handoff.
- Locking the handoff file itself (Q5); changes to execute.workflow.js or skills/execute/SKILL.md (Q4).
- Unreadable test files: today's crash (exit 1, a traceback, no JSON) stays as today in both versions.
- Files below the folder's top level, and fixtures outside the folder claims_check reads (Q3).
- Links: paths read as `open()` reads them (followed), as test files today; where a link points stays unchecked.
- argparse abbreviations (`--fix` reaches `--fixtures`); stderr wording of argparse itself beyond F0's last line;
  files that change while a run reads them; an `--out` or a handoff file placed inside the fixtures folder; Windows
  paths.
- Tenant and user isolation: both scripts run locally for one user. The analog sits in claims: one family's lock
  never reaches another family's files (C-HFX-01, -05).

---

## 5 · Open questions for the owner (each with the recommended default these claims assume)
1. **Q1 · Legacy handoffs: keep exit 0 with `"fixtures": "unlocked"`, or refuse them?** Default: keep (C-HFX-07).
   Under refuse the execute loop would see exit 2 at SKILL.md step 0 (a stop) and, inside the loop, a failed guard
   that labels the first unit `failed_test_tamper` though nothing changed; test_check_handoff.py's `test_match`
   would turn red and the six committed handoffs would become a permanent stop.
2. **Q2 · Count a file added for the handoff's own claim ids as tamper?** Default: yes (C-HFX-05); a new family or a
   later id never counts.
3. **Q3 · Fixtures in sub-folders: refuse an id-named folder and ignore deeper files, or lock nested files too?**
   Default: refuse and ignore, one rule with claims_check's `known_bad()` (0.2). No family uses a folder at t_fix.
4. **Q4 · Should the execute loop itself refuse a legacy handoff for new builds, or name the marker in SKILL.md?**
   Default: not in this build; new rounds write version 2 once C-HFX-11 lands, and the orchestrator reads the marker
   at SKILL.md steps 0 and 3. (Step 3's "deletes a known-bad fixture, fails here" will hold for version 2 only.)
5. **Q5 · Anchor the handoff to its own commit** (the guard compares the handoff with `git show <handoff
   commit>:<path>`), so a builder cannot rewrite a hash or the version? Default: yes, as a later step; out of this one.

---

## 6 · Fixture file convention, tests and the claims map
- **One descriptor per claim** at `fixtures/known-bad/C-HFX-NN.json`: `{"claim": "C-HFX-NN", "cases": [{"name",
  "why", "base" ("R", "T", "MANY", "live:<slug>"), "handoff" ("H1", "H2", edits to H2, or null), "tree" (ordered ops:
  write, append, delete, mkdir, fifo, symlink, chmod, rename; bytes as base64; a write or append may carry `times`, the
  block repeated that often, for a file past any read size), "argv_extra", "argv_drop", "cwd",
  "variants", "expect_exit", "expect_stdout", "expect_stderr", "expect_paths", "expect_sha256", "today"}]}`. Every
  case carries a non-empty `why`; `today` records what the reference build printed (the red-today proof). No
  descriptor holds an absolute path of any machine.
- **Extra keys some rows carry** (each is read by a test; the review's null-oracle pass perturbs every expected-value
  key and needs the row red, see below): `row` (the label the rows-listed guard compares), `map` (edits to R's claims map before the run),
  `argv_set` (flag values replaced), `$sha_b64` (a value inside a handoff edit: the digest of the bytes a tree op writes
  later, with the same `times`), `live` (a committed slug and a real folder instead of R), `sentinel` (an existing
  `--out` file holding `OLD\n`), `expect_stderr_last` (only the last stderr line compared), `expect_block` (the v2
  block: dir, id_pattern, claim_ids), `expect_entry_sha256` (one digest per path, links followed), `expect_locked`
  (the count of locked files, roundtrip), `of`, `rows`, `forms` and `pairs` (the meta rules of C-HFX-09 and the
  roundtrip), `paired` (kept half against new half), `reformat` (`compact`: the handoff layout rewritten before the
  check, 10c), `cfg_fixtures` and `workflow` (C-HFX-11), `files_sha256` (frozen digests of fixed files).
- **What each test compares.** The write-side rows assert the exit code, stdout and stderr the descriptor names, the
  file bytes, the v2 block and every digest (a row cannot pass on the files alone). The check-side rows compare the
  exit code and the whole stdout line, never a substring. C-HFX-09 runs the relative, absolute and bare argv forms
  over every row of C-HFX-04..07, one test per row and form. The null-oracle pass: every expected-value key (`why`, the
  `expect_*` keys, `files_sha256`, `workflow`, `cfg_fixtures`, `paired`, `of`, `rows`, `forms`, `pairs`, `reformat`,
  `expect_locked`), set to a wrong value in one row at a time (the first or the last item of a list, an extra item, a
  missing item), turns that row's own test red; so does a wrong `times` or `$sha_b64` inside an input. The other input
  keys (`base`, `tree`, `handoff` edits, `argv_*`, `cwd`, `map`, `live`, `sentinel`, `variants`) hold no expected
  value: the Mutants line of each claim in §1 pins them.
- **Rows-listed guard.** Each test file names its descriptors' rows in a list; a row the list lacks, or a listed row a
  descriptor lacks, reads red (R10: no silent skip). A row on R marked `variants: true` that loses the flag reads red. The roundtrip test compares C-HFX-10 (e)'s `rows`
  with the rows C-HFX-03 and C-HFX-06 hold, so a refusal row that joins either descriptor runs in (e) or reads red;
  C-HFX-09 asserts its `pairs` exactly (the hold-today row and the new-behaviour row each pairs with, rule 0.7).
- **Test files.** `skills/truth-telling/scripts/test_write_handoff_fixtures.py` (C-HFX-01, -02, -03, -08, -11),
  `skills/execute/scripts/test_check_handoff_fixtures.py` (C-HFX-04, -05, -06, -07, -09; it writes H1 and H2 itself and
  never runs write_handoff.py), `skills/pipeline/scripts/test_handoff_fixtures_roundtrip.py` (C-HFX-10; it needs both
  scripts, and the pipeline skill may depend on both, while `truth-telling` and `execute` keep working alone,
  PIPELINE.md step 8). Each test cites its claim in its docstring as `@claim C-HFX-NN`; ids inside fixtures use the
  invented areas `V`, `W` and `T-VX`, never `C-HFX` and never a near miss of it. The scripts come from each test file's
  own path, never from an environment variable.
- **The claims map** comes from the workflow, run from the repo root: `python3 -I
  plugins/truth-loop/skills/truth-telling/scripts/claims_check.py --root . --claims
  plugins/truth-loop/docs/specs/handoff-fixtures-claims.md --tests <each of the three test files> --fixtures
  plugins/truth-loop/fixtures/known-bad --id-pattern 'C-HFX-[0-9]+' --map-out
  plugins/truth-loop/docs/specs/handoff-fixtures-claims-map.json`. Before the tests exist it reports the 11 claims as
  orphans without known-bad files (exit 1, expected). No `--spec`: the source holds a change request, not a
  `*-spec.md`, so no claim carries a Covers line.
- **This round's own handoff** comes from today's writer (version 1), so it cannot lock the `C-HFX-NN.json` files: the
  review lists each of them in `final_test_files`, so they land in `test_files` and get locked as tests, as the
  pipeline-config and spec-check handoffs did with theirs.
- **The build edits the guard.** During the execute loop for this round, `check_script` points at a copy of the base
  check_handoff.py kept outside the repo, never at the file the builder changes (§2 row 24).
