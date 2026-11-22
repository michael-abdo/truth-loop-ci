# Pipeline config claims — where each gate runs and what proves the runner (truth-loop v2, build step 5)

> source: ../../PIPELINE.md sha256:dffda16d6f620801247306596742f27e1280ebd6f9540cb9d05b5ef6939235e8
> source: ../pipeline-config.example.toml sha256:946c70aef5b719a7614ef9414140e21735a7bb57c20cb6ba42781b819eef2a1b
> source: ../../skills/pipeline/scripts/ledger.py sha256:99569646161704bbbafed61fea01ecea373dd11560e937ed6cdb0a2afb418c70
> source: ledger-claims.md sha256:b3e10a69f45750dc2131477f4dcf9d9b4edabadca5a282997ba68ef6708070ce

Written against `PIPELINE.md` → "Where gates run: test infra" (runner table, rules 1–5), the layer knob
("A layer may move up the table, never down, without a decision record"), "The ledger", and "Build order
(v2)" step 5. Scope: `skills/pipeline/scripts/pipeline_config.py` — **the script does not exist yet; every
test written from this file must fail today** (a missing target = FAIL, never skip). Tests:
`skills/pipeline/scripts/test_pipeline_config.py`. Known-bad fixtures: `fixtures/known-bad/C-CFG-NN.json`.
Claim ↔ test map: `docs/specs/pipeline-config-claims-map.json`, written by this exact command, run from the
plugin root (`plugins/truth-loop/`). Every path stays relative to `--root .` (never prefixed twice), and
`--id-pattern` keeps the scan to this family: `fixtures/known-bad/` also holds the C-AGN-NN and
C-LEDGER-NN fixtures, which this file does not define, so without the flag they read as `unknown_ids`.

```
python3 -I skills/truth-telling/scripts/claims_check.py --root . \
  --claims docs/specs/pipeline-config-claims.md \
  --tests skills/pipeline/scripts/test_pipeline_config.py \
  --fixtures fixtures/known-bad --id-pattern 'C-CFG-[0-9]+' \
  --map-out docs/specs/pipeline-config-claims-map.json
```

Doctrine: `TRUTH-TELLING-DESIGN.md` — R1 fail closed, R2 UNKNOWN never greens, R6 every check carries a
B_f, R7 exact predicates, R9 scope from the source, R10 iterate the registry, R13 no retry-to-green,
R17 oracle independence, R18 mutants; §2.7 T1–T16; §4 loopholes.

The plugin names no project. Every name here comes from the example config (`my-repo`) or stands
invented: `acme`, `example-ci`, `runner-a`.

## 0 · The contract the claims pin

### 0.1 Call

```
python3 -I skills/pipeline/scripts/pipeline_config.py --repo <repo root> [--config <path>]
```

- `--config` defaults to `<repo>/.truth/pipeline.toml`. Paths inside the config resolve against `--repo`.
- Python 3.11+ standard library only (`tomllib`, `hashlib`, `json`, `tempfile`); runs under `python3 -I`.
- The ledger: `<repo>/.truth/ledger.jsonl` (the record, committed) read **only** through `ledger.py`
  (§0.6). `<repo>/.truth/ledger.db` never gets read: a gitignored index that any hand can edit.
- Stdout: exactly one JSON object, on every exit code. Stderr: free text, never the verdict.

### 0.2 Exit codes

| Exit | Meaning | Rule |
|---|---|---|
| 0 | every mapping checked, none failed, none unknown, at least one mapping | `findings == [] and unknown == 0 and mappings ≥ 1` |
| 1 | at least one finding (a defect in the config or in a runner's proof) | `findings != []` |
| 2 | no verdict: nothing checked, or a mapping that cannot reach a verdict | `findings == [] and (mappings == 0 or unknown > 0)`; also config missing / unparsable; also any internal error |

Findings win: a config with an unknown key **and** zero gates exits 1 (the defect shows), and exits 2 only
once the defect goes. Exit 2 never passes; no caller may treat it as 0.

### 0.3 Mappings and verdicts

A **mapping** = one `[gates].<gate>.<tier>` entry (gate × tier → runner name). The registry the checker
iterates = every mapping in the config, every runner any mapping names, and every proof name those
runners list (R10: computed from the config, never from "what reported").

| Verdict | When |
|---|---|
| `fail` | a finding attaches to the mapping (path `gates.<g>.<t>`) or to its runner (path `runners.<r>` or below it) |
| `advisory` | runner kind `local`, tier B or C, no finding on the mapping or the runner (a local green stays advisory: it proves itself by nothing) |
| `unknown` | runner kind ≠ `local`, no finding on the mapping or the runner, and the proof cannot be read: the ledger file does not exist, its replay through `ledger.py` raised (§0.6 step 2), or `[project].slug` failed the registry so no row can match it (C-CFG-01 (i)) |
| `pass` | runner kind ≠ `local`, no finding on the mapping or the runner, and `runners.<r>.proven == true` (§0.4, C-CFG-05) — never "no finding" alone |

Each gate yields exactly three mappings, `A`, `B`, `C`. A tier absent from a gate table still counts as a
mapping and reads `{runner: null, verdict: "fail", findings: ["MISSING_KEY"]}` (C-CFG-02 (d)). A mapping's
`findings` = the sorted unique codes of the findings at its own path or at its runner's paths. A finding
anywhere else (`schema`, `project.*`, `tests.*`, another runner's table) never lands in a mapping's
`findings`; it still decides the exit (findings win, §0.2).

### 0.4 Report shape (every exit)

```json
{"ok": false, "exit": 1, "schema": "truth-pipeline-config/1",
 "repo": "/abs/repo", "config": "/abs/repo/.truth/pipeline.toml",
 "ledger": {"jsonl": "/abs/repo/.truth/ledger.jsonl", "present": true, "gate_rows": 12},
 "runners": {"ci": {"kind": "ci-hosted", "data": "synthetic", "used_by": ["codebase.A", "codebase.B", "nightly.B", "nightly.C", "release.B", "release.C"],
                    "files": [".github/workflows/ci.yml", "ci/merge-check.sh", "ci/shard-plan.json"],
                    "current_hash": "<hex64 or null>",
                    "proofs": {"red-canary": {"verdict": "stale", "gate_id": 7, "status": "pass", "input_hash": "<hex64>", "at": "<copied from the row>"}},
                    "proven": false},
             "local": {"kind": "local", "data": "synthetic", "used_by": ["codebase.C"], "files": [], "current_hash": null, "proofs": {}, "proven": null}},
 "gates": {"codebase": {"A": {"runner": "ci", "verdict": "fail", "findings": ["PROOF_STALE"]},
                        "B": {"runner": "ci", "verdict": "fail", "findings": ["PROOF_STALE"]},
                        "C": {"runner": "local", "verdict": "advisory", "findings": []}}},
 "tier_moves": {"checked": false, "reason": "no previous_tiers"},
 "counts": {"gates": 3, "mappings": 9, "pass": 0, "advisory": 1, "fail": 8, "unknown": 0, "findings": 6},
 "findings": [{"code": "PROOF_STALE", "path": "runners.ci", "runner": "ci", "proof": "red-canary", "gate_id": 7,
               "proof_hash": "<hex64>", "current_hash": "<hex64>", "message": "proof row 7 hashed other bytes"}],
 "reason": null}
```

- `ok` ⇔ `exit == 0`. `counts` holds integers only: no ratio, no percentage, no "N% proven".
- Each finding: `code`, `path` (dotted config path, `tier_decisions[2]` for array items), `message`, plus
  the fields its code names in §0.5. Findings sort by (`path`, `code`, `proof`) — deterministic.
- Exit 2 sets `reason` (string) and keeps every other field it could compute (`{}` for `runners` and
  `gates` when the config never parsed). An uncaught exception → exit 2, `reason: "internal error: …"`,
  still one JSON object (R1: a crashed checker returns UNKNOWN, never a bare traceback that happens to
  exit 1).
- The checker generates no wall-clock value; the only timestamps are `at` values copied from ledger rows.
- `runners.<r>.proofs` maps each unique name in `r.proof` (the config's list, never the rows found) to
  `{verdict, gate_id, status, input_hash, at}`. **Proof verdicts — six words, one per proof:** for the
  latest row (§0.6 step 3), checked in this order, the first hit decides: `missing` (no row; the other four
  fields `null`) → `failed` (`status != "pass"`) → `stale` (`input_hash != current_hash`) → `open` (open
  items on that row) → `pass`. `unknown` = the proof never got read (`current_hash == null`, the ledger
  absent, its replay raised, or the slug failed the registry). For the four row verdicts, `gate_id`,
  `status`, `input_hash` and `at` copy the latest row verbatim.
- On a runner a mapping names, each proof whose verdict reads `missing`, `failed`, `stale` or `open` yields
  exactly one finding, the code of that verdict (`PROOF_MISSING`, `PROOF_FAILED`, `PROOF_STALE`,
  `PROOF_OPEN_FINDING`) — never two codes for one proof. An `unknown` proof yields no `PROOF_*` finding
  (the finding that made it unreadable, or exit 2, already speaks). A runner no mapping names yields none.
- `proven`: `null` for `local` (its `proofs` = `{}`); otherwise `true` ⇔ `current_hash != null`, `r.proof`
  holds ≥ 1 name with no repeat, and every proof verdict reads `pass`; else `false`.
- `ledger.gate_rows` = the count of replayed gate rows; `null` when the ledger is absent or its replay raised.
- `tier_moves` when checked: `{"checked": true, "moves": [{"layer", "from", "to", "direction", "decision"}],
  "unused_decisions": [i, …]}` — every layer whose letter changed, once (unchanged layers left out);
  `direction` ∈ `up` / `down` / `new` (`new` = `from: "none"`); `decision` = the matching record's id, or
  `null` (an up or new move never takes one); `unused_decisions` = the ascending indexes into
  `tier_decisions` that matched no move.

### 0.5 Finding codes

| Code | Claim | Extra fields | Meaning |
|---|---|---|---|
| `SCHEMA_ID` | C-CFG-01 | `expected`, `got` | `schema` missing (`got: null`) or not the exact string `truth-pipeline-config/1`; path `schema` |
| `UNKNOWN_KEY` | C-CFG-01 | `key` | a key outside the registry at that level (kind-aware for runner tables) |
| `MISSING_KEY` | C-CFG-01 | `key` | a required key absent at that level |
| `BAD_TYPE` | C-CFG-01 | `expected`, `got` | right key, wrong TOML type (no coercion) |
| `BAD_VALUE` | C-CFG-01, 03, 07 | `got` | right type, value outside the allowed set (empty slug, repeated proof name, `proof` ≠ `[]` on `local`, empty `approvals` with real data, a decision record without an id) |
| `UNKNOWN_RUNNER` | C-CFG-02 | `gate`, `tier`, `runner` | a mapping names a runner `[runners]` does not define |
| `UNKNOWN_KIND` | C-CFG-03 | `got` | `kind` outside `local` / `ci-hosted` / `self-hosted-ephemeral` |
| `UNKNOWN_DATA` | C-CFG-04 | `got` | `data` outside `synthetic` / `real` |
| `REAL_DATA_ON_HOSTED` | C-CFG-04 | `runner` | `data = "real"` on kind `ci-hosted` |
| `REAL_DATA_ON_LOCAL` | C-CFG-04 | `runner` | `data = "real"` on kind `local` |
| `RUNNER_FILE_MISSING` | C-CFG-05 | `runner`, `file` | a file the runner names does not exist, or its `infra` directory holds zero regular files; path `runners.<r>.<key>`, the key that names it (`workflow`, `shards`, `merge`, `infra`) |
| `PROOF_VACUOUS` | C-CFG-05 | `runner` | a non-local runner with `proof = []` serves a mapping: nothing can prove it |
| `PROOF_MISSING` | C-CFG-05 | `runner`, `proof` | no gate row for (project slug, `infra:<runner>`, proof name) |
| `PROOF_FAILED` | C-CFG-05 | `runner`, `proof`, `gate_id` | the latest such row has `status != "pass"`, whatever bytes it hashed |
| `PROOF_STALE` | C-CFG-05 | `runner`, `proof`, `gate_id`, `proof_hash`, `current_hash` | the latest such row passed on other bytes (open items on it add no second finding) |
| `PROOF_OPEN_FINDING` | C-CFG-05 | `runner`, `proof`, `gate_id`, `open_items` | the latest such row carries open `item` rows; `open_items` = their ids, ascending (closed items never count) |
| `ADVISORY_RUNNER` | C-CFG-06 | `gate`, `tier`, `runner` | a tier-A mapping onto a `local` runner |
| `TIER_MOVED_DOWN` | C-CFG-07 | `layer`, `from`, `to` | a layer sits lower than `previous_tiers` placed it, with no matching decision record |
| `LAYER_IN_TWO_TIERS` | C-CFG-07 | `layer`, `tiers` | a layer name repeats across (or inside) the tier lists |

### 0.6 Reading the ledger (the one path)

1. `jsonl = <repo>/.truth/ledger.jsonl`. **Ledger present ⇔ that regular file exists.** A `ledger.db`
   without the jsonl = no ledger (the db is a disposable index; `PIPELINE.md` → "The ledger").
2. Copy the jsonl to `<scratch>/.truth/ledger.jsonl` in a fresh temporary directory outside the repo;
   `L = ledger.Ledger(scratch)`; `L.rebuild()`; rows = `L.dump()["gate"]` and `L.dump()["item"]`.
   Nothing under `--repo` changes (C-CFG-08). **A replay that raises reads as no ledger read at all:** when
   the copy, `Ledger(scratch)`, `rebuild()` or `dump()` raises (a merge-conflict marker, a line that fails
   to parse as JSON, a missing or unknown `op`, a duplicate id), no row counts — `ledger.gate_rows: null`, every proof
   `unknown`, every non-local mapping without a finding `unknown`, exit 2 with a `reason` that names the
   ledger (C-CFG-09 (h)). The checker never skips, repairs or re-orders a line to get a partial replay
   (R1, R2: a partial read never stands in for the whole).
3. For a runner `r` and proof name `p`: candidates = gate rows with `slug == [project].slug`,
   `stage == "infra:" + r`, `checker == p`. **Latest = highest `id`** (the ledger's own order,
   C-LEDGER-04). Open items = item rows with `gate_id == latest.id and status == "open"`.
4. Current hash = `ledger.input_hash(repo, runner_files(r))`, bytes on disk now (C-LEDGER-03). The config
   carries no hash; a key named like one reads `UNKNOWN_KEY`.

`runner_files(r)` = sorted unique relative paths: `workflow`; `shards` and `merge` when present; and for
`infra`: every regular file under that directory, recursively, in sorted relative-path order, symlinks
skipped (terraform, packer, launcher, allow-list, AMI id and the like live there) — or the file itself
when `infra` names a file. A directory with zero regular files = `RUNNER_FILE_MISSING` (an empty
observation never counts as "hashed", R1). Nothing gets excluded: keep generated caches out of the infra
directory; the hash stays exact on purpose. The proof run that writes `infra:<runner>` rows must hash
this same list — the digest covers `path sha256` lines, so a different list never matches.

### 0.7 Schema `truth-pipeline-config/1` — key registry

Known keys per level. Anything else at that level = `UNKNOWN_KEY`. Required keys absent = `MISSING_KEY`.
Runner and gate names stay free identifiers (not registry keys); every other key is fixed.

| Path | Type | Required | Rule |
|---|---|---|---|
| `schema` | string | yes | exactly `truth-pipeline-config/1` |
| `project` | table | yes | keys: `slug`, `tiers`, `previous_tiers`, `tier_decisions` |
| `project.slug` | string | yes | ≥ 1 character; the `slug` proof rows must carry |
| `project.tiers` | table | yes | keys exactly `A`, `B`, `C`, each required, each an array of strings (may be empty); a layer name appears once across the three |
| `project.previous_tiers` | table | no | same shape and rules as `tiers` (C-CFG-07) |
| `project.tier_decisions` | array of tables | no | each table: `layer` (string), `from` (`A`/`B`/`C`), `to` (`A`/`B`/`C`/`none`), `decision` (string, ≥ 1 character); all four required; no other key |
| `tests` | table | yes | keys: `command`, `anchor` |
| `tests.command` | string | yes | the project's test command; the plugin never names one |
| `tests.anchor` | string | no | serial junit path; existence not checked here (INFRA-03) |
| `runners` | table | yes | each entry a runner table |
| `runners.<r>.kind` | string | yes | enum (C-CFG-03) |
| `runners.<r>.data` | string | yes | enum (C-CFG-04) |
| `runners.<r>.proof` | array of strings | yes | no repeated name; must equal `[]` on `local`; non-empty to serve a mapping on other kinds (C-CFG-05) |
| `runners.<r>.workflow` | string | `ci-hosted`, `self-hosted-ephemeral`: yes · `local`: not a key | a file under the repo |
| `runners.<r>.shards` | string | `ci-hosted`: optional · others: not a key | a file under the repo |
| `runners.<r>.merge` | string | `ci-hosted`: optional · others: not a key | a file under the repo |
| `runners.<r>.infra` | string | `self-hosted-ephemeral`: yes · others: not a key | a directory (or file) under the repo |
| `runners.<r>.result_schema` | string | `self-hosted-ephemeral`: yes · others: not a key | the result file's schema id |
| `runners.<r>.approvals` | array of strings | `self-hosted-ephemeral`: yes · others: not a key | ≥ 1 name when `data = "real"` (`BAD_VALUE` otherwise); signoff rows themselves: out of scope |
| `gates` | table | see C-CFG-09 | each entry a gate table; absent or empty = zero gates = exit 2 |
| `gates.<g>.A`, `.B`, `.C` | string | all three yes | a key of `[runners]` (C-CFG-02) |

"Not a key" for a kind = `UNKNOWN_KEY` with `message` naming the kind. When `kind` itself fails the enum,
keys get checked against the union of all runner keys (so `retries` still reads `UNKNOWN_KEY`) and the
per-kind required/forbidden rules stay silent: the `UNKNOWN_KIND` finding already decides the exit.

### 0.8 The known-good harness H0 (every fixture = H0 + one change)

| Part | Content |
|---|---|
| repo | a fresh temporary directory |
| config | `docs/pipeline-config.example.toml` **verbatim** at `<repo>/.truth/pipeline.toml` |
| files | `.github/workflows/ci.yml`, `ci/shard-plan.json`, `ci/merge-check.sh`, `.github/workflows/realdata.yml`, `infra/realdata/main.tf`, `infra/realdata/allowlist.txt`, `infra/realdata/ami.txt` — one line of any text each |
| ledger | written **through `ledger.py`** (import or CLI), slug `my-repo`, after the files exist: six `pass` rows, stage `infra:ci`, one per name in `runners.ci.proof`, inputs = the three `ci` files; six `pass` rows, stage `infra:realdata`, one per name in `runners.realdata.proof`, inputs = `realdata.yml` plus the three `infra/realdata` files. 12 gate rows, zero items. |
| expected | exit 0 · `ok: true` · `counts = {gates: 3, mappings: 9, pass: 8, advisory: 1, fail: 0, unknown: 0, findings: 0}` · `runners.ci.proven == true`, `runners.realdata.proven == true`, `runners.local.proven == null` · `gates.codebase.C.verdict == "advisory"` |

The test suite asserts H0 first. A fixture that fails against a broken H0 fails for the wrong reason
(§4 loophole 11); every B_f below asserts its **exact finding codes**, never the exit code alone.

### 0.9 Fixture conventions

One file per claim, `fixtures/known-bad/C-CFG-NN.json`: `{"claim", "base": "H0", "variants": [...],
"why"}`. Each variant: `name`; the change — `config_toml` (the full config text) or `config_edits [{old,
new}]` (anchors verbatim from the example, exactly one hit each), `files_create [{file, text}]`, `append
{file, text}`, `delete [paths]`, `no_ledger`, `ledger_rows [...]` (replaces the 12 H0 rows),
`ledger_append [gate rows via ledger.py]`, `ledger_item {stage, checker, text, close?}` (`close: true` =
closed through `ledger.py`), `jsonl_raw_append [records]`, `jsonl_text_append "raw text"` (a line the
replay must refuse), `db_raw_insert [rows]`, `config_arg "missing"|"dir"`, `tree_identical`,
`compare_runs`, or `kind: "static"` with `plant {line_no, text}` and `expect_violation` (the static rule's
own mutant); then `expect_exit`, `expect_codes` (the exact multiset of codes), and optional
`expect_findings` (partial dicts matched one-to-one; a key ending in `~` = substring),
`expect_finding_keys`, `expect_verdicts {"gate.tier": verdict}`, `expect_report {dotted.path: value}`,
`expect_reason_contains`, `expect_proof_verdicts` (a §0.4 proof verdict, or `"!<verdict>"`),
`expect_proofs_listed`, `stale_hash_files` (the test recomputes the hash from disk through `ledger.py`),
`expect_moves_contains`, `expect_count_sums`, `skip_enumeration`. Every run variant also passes the §0.4
shape check, including the verdict ↔ runner-state rules of §0.3. The test iterates **every** variant
(R10) — one test per variant or a parametrised test that names the variant in its id.

---

## 1 · Claims

#### C-CFG-01 · Schema id and key registry: unknown, missing, mistyped — all named, none dropped

- **Predicate.** `schema` equals the exact string `truth-pipeline-config/1`. At every table level (top,
  `project`, `project.tiers`, `project.previous_tiers`, each `project.tier_decisions[i]`, `tests`, each
  `runners.<r>` by kind, `gates`, each `gates.<g>`), the key set ⊆ the registry (§0.7; `adapter` joins the registry as an optional string key of a runner table, so it no longer reads `UNKNOWN_KEY`, per C-INFRA-04 and C-INFRA-05), every required
  key exists, every value has the registry type. The checker reports **every** violation it finds in
  one run, each with its dotted `path`; it never stops at the first, never coerces (`"3"` ≠ 3,
  `"red-canary"` ≠ `["red-canary"]`), never drops or ignores a key, never stores a value it rejected.
- **Scope.** Every key present in the parsed config (source = the file), checked against the registry
  (source = this spec), not against "keys the code happens to read" (T13 scope-from-sink).
- **Min class.** E3: the JSON report's `findings` + the exit code read together (an exit code alone =
  E1, never enough).
- **Violation.** A config with an unrecognised key, a missing required key, a wrong type, or another
  schema id exits 0 or 2, or exits 1 without the exact finding (`code` + `path`), or lists only the first
  of several defects.
- **Check.** Run the checker on H0 + the planted edit; assert `exit == 1` and `findings` holds exactly the
  expected `(code, path)` pairs, with every other mapping still enumerated in `gates`.
- **B_f** (`C-CFG-01.json` variants): (a) `retries = 3` inside `[runners.ci]` → `UNKNOWN_KEY
  runners.ci.retries` ← the task's named case; (b) `codebase = { A = "ci", B = "ci", C = "local", D =
  "ci" }` → `UNKNOWN_KEY gates.codebase.D` (depth 2); (c) `tiers = { A = ["core"], B = ["collection"], C
  = ["interfaces"], D = [] }` → `UNKNOWN_KEY project.tiers.D`; (d) `schema = "truth-pipeline-config/2"` →
  `SCHEMA_ID`; (e) `[tests]` without `command` → `MISSING_KEY tests.command`; (f) `tiers = { A = ["core"],
  B = ["collection"] }` → `MISSING_KEY project.tiers.C`; (g) `proof = "red-canary"` in `[runners.ci]` →
  `BAD_TYPE runners.ci.proof`; (h) `infra = "infra/x"` inside `[runners.ci]` → `UNKNOWN_KEY
  runners.ci.infra` (not a key of kind `ci-hosted`); (i) `slug = ""` → `BAD_VALUE project.slug`, `got:
  ""`; no proof row can match an empty slug, so all twelve proofs read `unknown`, `proven == false` on
  `ci` and `realdata`, and the eight non-local mappings read `unknown`, never `pass` (exit 1: the finding
  wins); (j) two edits at once, (a) + (e) → both findings in one report; (k) `version = 2` at the top
  level → `UNKNOWN_KEY version`, every H0 verdict unchanged; (l) `owner = "x"` in `[project]` →
  `UNKNOWN_KEY project.owner`; (m) `timeout = 5` in `[tests]` → `UNKNOWN_KEY tests.timeout`; (n) a
  64-zero `input_hash` in `[runners.ci]` → `UNKNOWN_KEY runners.ci.input_hash` (a hash handed in through
  the config, loophole 3); (o) the `schema` line removed → `SCHEMA_ID{expected:
  "truth-pipeline-config/1", got: null}`; (p) `"red-canary"` listed twice in `runners.ci.proof` →
  `BAD_VALUE runners.ci.proof` with `got`, `runners.ci.proofs` lists the six unique names, `proven ==
  false`; (q)–(t) **non-finite float** (round 2): `schema = nan` → `SCHEMA_ID{expected: "truth-pipeline-config/1",
  got: "nan"}` and `schema = -inf` → `got: "-inf"` — the text form, never a float, so stdout stays one strict JSON
  object (§0.1: no bare `NaN`/`Infinity` token); `command = inf` in `[tests]` → `BAD_TYPE tests.command{expected:
  "string", got: "float"}`; `shards = inf` in `[runners.ci]` → `BAD_TYPE runners.ci.shards{got: "float"}`,
  `current_hash == null`, the six `ci` proofs `unknown`, every `ci` mapping `fail`.
- **B_o.** A project's config after a schema bump upstream: the v1 checker on a `truth-pipeline-config/2`
  file → `SCHEMA_ID`, exit 1, never a best-effort parse (backward compatibility = refuse, loudly).
- **Tautology notes.** T3 loose predicate ("parses" ≠ "valid"): closed by the registry comparison. T13:
  a checker that validates only keys it reads would miss (a), (b), (c) — the planted keys sit at three
  depths, and (k), (l), (m) cover the top level, `[project]` and `[tests]`. Partial report (loophole 7):
  closed by (j). A schema check that runs only when the key exists: closed by (o). A proof list deduped
  in silence (a repeat hidden, then "every proof passed"): closed by (p). An empty slug that matches no
  row and still reads `pass`: closed by (i) plus the §0.3 rule `pass` ⇒ `proven`. Fixture echo (T12): the
  test does not seed the registry; the expected codes come from this spec (R17).

#### C-CFG-02 · Every mapping names a defined runner

- **Predicate.** For every gate `g` in `[gates]` and every tier `t ∈ {A, B, C}`, `gates.g.t` equals a key
  of `[runners]`. A gate table missing a tier reads `MISSING_KEY gates.g.t` (C-CFG-01), and that mapping
  still shows in the report as `{runner: null, verdict: "fail", findings: ["MISSING_KEY"]}` (§0.3: three
  mappings per gate, never fewer); a tier naming an undefined runner reads `UNKNOWN_RUNNER` with `gate`,
  `tier`, `runner`, and that mapping's verdict = `fail`. Runner names match exactly (case, no trimming).
- **Scope.** All 3 × |gates| mappings, enumerated from the config (R10), not only tier A, not only the
  first gate.
- **Min class.** E3 (report + exit).
- **Violation.** A mapping onto an undefined runner exits 0 or 2, or lacks the `UNKNOWN_RUNNER` finding, or
  the report omits the mapping.
- **Check.** H0 + one tier re-pointed at a name `[runners]` lacks → `exit == 1`,
  `findings == [UNKNOWN_RUNNER{gate, tier, runner}]`, `gates.<g>.<t>.verdict == "fail"`, the other eight
  mappings unchanged from H0.
- **B_f** (`C-CFG-02.json`): (a) `nightly = { A = "realdata", B = "ci", C = "staging" }` with no
  `[runners.staging]` ← the task's named case, planted on tier C of the second gate; (b) `codebase = { A =
  "CI", B = "ci", C = "local" }` (case) → `UNKNOWN_RUNNER` for `codebase.A`; (c) `[runners]` present but
  empty, gates unchanged → nine `UNKNOWN_RUNNER` findings, exit 1 (not 2: defects outrank "nothing"); (d)
  `release = { A = "realdata", B = "ci" }` (tier C dropped) → `MISSING_KEY gates.release.C`,
  `gates.release.C == {runner: null, verdict: "fail", findings: ["MISSING_KEY"]}`, `counts = {gates: 3,
  mappings: 9, pass: 7, advisory: 1, fail: 1, unknown: 0, findings: 1}`.
- **B_o.** A runner renamed in `[runners]` while `[gates]` still cites the old name after a config merge.
- **Tautology notes.** T2 vacuous: a check that iterates `[runners]` and asks "does some gate use me?"
  passes an empty `[runners]` — closed by (c), which iterates gates. A tier-A-only scan misses (a). A
  scan over the tiers present (a dropped tier just vanishes from the report): closed by (d).

#### C-CFG-03 · Runner kind: three exact values, each with its own key rules

- **Predicate.** `runners.<r>.kind ∈ {"local", "ci-hosted", "self-hosted-ephemeral"}` byte-exact: no
  case folding, no aliases (`hosted`, `ci`, `ephemeral`, `CI-hosted` all read `UNKNOWN_KIND`). Per kind,
  the registry's required/forbidden keys hold (§0.7). A `local` runner has `proof == []` (it proves
  itself by nothing); any name listed reads `BAD_VALUE runners.<r>.proof`.
- **Scope.** Every runner table in `[runners]`, used by a mapping or not.
- **Min class.** E3.
- **Violation.** An unknown kind exits 0 or 2; a `local` runner carries `workflow` or a proof list without a
  finding; a `self-hosted-ephemeral` runner lacks `infra`, `result_schema` or `approvals` without a
  finding.
- **Check.** H0 + the edit → `exit == 1` and the exact codes; mappings onto that runner read `fail`.
- **B_f** (`C-CFG-03.json`): (a) `kind = "hosted"` in `[runners.ci]` → `UNKNOWN_KIND runners.ci.kind`,
  `got: "hosted"`; (b) `kind = "CI-hosted"` → `UNKNOWN_KIND`; (c) `[runners.local]` with `proof =
  ["smoke"]` → `BAD_VALUE runners.local.proof`; (d) `[runners.local]` plus `workflow = "ci.yml"` →
  `UNKNOWN_KEY runners.local.workflow`; (e) `[runners.realdata]` without `approvals` → `MISSING_KEY
  runners.realdata.approvals`; (f) `approvals = []` on `[runners.realdata]` (data `real`) → `BAD_VALUE
  runners.realdata.approvals`, `got: []`; (g) `kind = "hosted"` plus `retries = 3` in `[runners.ci]` →
  `UNKNOWN_KIND runners.ci.kind` **and** `UNKNOWN_KEY runners.ci.retries` (keys checked against the
  union, §0.7). Plain test: an extra runner `runner-a` with `kind = "hosted"` that no mapping names →
  exit 1, exactly `UNKNOWN_KIND runners.runner-a.kind`, the nine H0 verdicts unchanged (scope: used or
  not).
- **B_o.** A config written from memory of the runner table with `kind = "self-hosted"`.
- **Tautology notes.** T3 (`kind.lower().startswith("ci")`): closed by (b). T2: an empty `[runners]`
  trivially satisfies "every kind valid" — C-CFG-02 (c) turns that config red anyway, and H0 proves the
  positive path with three kinds present. "Has `approvals`" read as "has approvers": closed by (f). An
  unknown kind that silences every key check: closed by (g). A kind check run only on used runners:
  closed by the plain test.

#### C-CFG-04 · Real data only on the ephemeral runner

- **Predicate.** `runners.<r>.data ∈ {"synthetic", "real"}` byte-exact (`UNKNOWN_DATA` otherwise:
  `Synthetic`, `synth`, `prod`, `""`). `data == "real"` requires `kind == "self-hosted-ephemeral"`:
  on `ci-hosted` → `REAL_DATA_ON_HOSTED`; on `local` → `REAL_DATA_ON_LOCAL`. So **anything other than the
  exact string `synthetic` on a `ci-hosted` or `local` runner exits 1** (either as `UNKNOWN_DATA` or as a
  `REAL_DATA_*` code). Every mapping onto that runner reads `fail`.
- **Scope.** Every runner table.
- **Min class.** E3.
- **Violation.** `data = "real"` on a hosted runner exits 0 or 2, or exits 1 under a code other than
  `REAL_DATA_ON_HOSTED`; a misspelt `data` value passes as synthetic.
- **Check.** H0 + the edit → exact code, exit 1.
- **B_f** (`C-CFG-04.json`): (a) `data = "real"` in `[runners.ci]` → `REAL_DATA_ON_HOSTED runners.ci.data`
  ← the task's named case; (b) `data = "Synthetic"` in `[runners.ci]` → `UNKNOWN_DATA`; (c) `data =
  "real"` in `[runners.local]` → `REAL_DATA_ON_LOCAL`; (d) `data = "production"` in `[runners.realdata]`
  → `UNKNOWN_DATA` (even the ephemeral runner takes only the two words); (e) an extra runner `runner-a`
  (kind `ci-hosted`, `data = "real"`) that no mapping names → `REAL_DATA_ON_HOSTED
  runners.runner-a.data`, `used_by: []`, the nine H0 verdicts and counts unchanged except `findings: 1`.
- **B_o.** A nightly moved to the shared hosted runner "temporarily" with `data = "real"` to debug a
  real-data failure.
- **Tautology notes.** T3 (`data != "real"` as the whole check) lets `"prod"` through — closed by (b) and
  (d). T4 proxy ("kind is ci-hosted, so data must be synthetic — skip reading it"): closed by (a), which
  reads the value. A data rule run only on runners some gate uses (real data parked on a hosted runner
  "for later"): closed by (e).

#### C-CFG-05 · A runner serves a mapping only with proof at the current hash — stale or missing = red, never advisory

- **Predicate.** For every runner `r` with `kind ≠ "local"` that at least one mapping names: (1) every
  file in `runner_files(r)` (which also holds the optional `adapter` file, per C-INFRA-04) exists (else `RUNNER_FILE_MISSING` at `runners.<r>.<key>`, one finding per
  path; `current_hash` then reads `null` and every proof `unknown`); (2) `proof` holds ≥ 1 name (else
  `PROOF_VACUOUS`); (3) with the ledger readable (§0.6), `H = ledger.input_hash(repo, runner_files(r))`
  computed **now, from disk**, and for **every** proof name `p` in `r.proof` the latest gate row with
  `(slug == project.slug, stage == "infra:" + r, checker == p)` decides one verdict, in this order (§0.4):
  no row → `missing` (`PROOF_MISSING`); `status != "pass"` → `failed` (`PROOF_FAILED`, even when the
  bytes changed too); `input_hash != H` → `stale` (`PROOF_STALE`, both hashes in the finding, even when
  the row carries open items); open `item` rows on it → `open` (`PROOF_OPEN_FINDING`; closed items never
  count); else `pass`. Exactly one finding per non-`pass` proof, never two. `runners.r.proven` = true iff
  (1)–(3) all hold; **every tier's** mapping onto an unproven non-local runner reads `fail` (tier A, B and
  C alike: a green from a runner with a stale or missing proof row = red, `PIPELINE.md` rule 2). Rows
  under another slug, another stage, another checker name, or an older id never count. A runner no
  mapping names gets its proof status reported (`used_by: []`) with no C-CFG-05 finding (C-CFG-01, -03
  and -04 still check its table: C-CFG-03 plain test, C-CFG-04 (e)).
- **Scope.** Runners from `[gates]` (the mappings), proof names from `r.proof` (the config), rows from the
  jsonl replay (§0.6), bytes from `--repo` — the scope comes from the config, never from "rows present
  in the ledger" (T13).
- **Min class.** E3 for the report; the hash comparison itself reads E4 against the ledger (the file bytes
  observed by the checker through `input_hash`, a channel the proof row did not control).
- **Violation.** A mapping onto a runner whose proof row hashed other bytes, or whose latest row failed,
  or which lacks a row for one of its proof names, or which lists no proof names, exits 0 — or reads
  `advisory`/`pass` in the report.
- **Check.** Build H0 (exit 0), apply the change, re-run: `exit == 1`, the exact code(s),
  `runners.<r>.proven == false`, every mapping onto `r` `fail`, and for `PROOF_STALE` the finding's
  `proof_hash != current_hash` with `current_hash == ledger.input_hash(repo, files)[0]` recomputed by the
  test through `ledger.py` (the oracle comes from the source files, R17).
- **B_f** (`C-CFG-05.json` variants): (a) **stale**: H0, then append one byte to `ci/merge-check.sh` → six
  `PROOF_STALE` on `runners.ci` (one per proof name), `codebase.A`, `codebase.B`, `nightly.B`, `nightly.C`,
  `release.B`, `release.C` all `fail`; `realdata` mappings still `pass` ← the task's named case; (b)
  **re-pointed**: `workflow = ".github/workflows/other.yml"` (file created) → `PROOF_STALE` (the digest
  covers paths); (c) **one name missing**: H0 minus the `coverage-gap` row (write the other five) →
  exactly one `PROOF_MISSING{proof: "coverage-gap"}`, the other five proofs `pass`, `proven == false`,
  `ledger.gate_rows == 11`, `proofs.coverage-gap.gate_id == null` and `.at == null`; (d) **latest
  failed**: H0 plus one later `fail` row for `red-canary` on the same inputs → `PROOF_FAILED{gate_id:
  13}`, `proofs.red-canary.verdict == "failed"`, `.status == "fail"`, the other five `pass` (latest wins,
  C-LEDGER-04); (e) **other slug**: H0's `ci` rows written under slug `acme` instead of `my-repo` → six
  `PROOF_MISSING`, all six `ci` proofs `missing`, `realdata` still proven (isolation: another slug's rows
  prove nothing here); (f) **other stage**: rows written with stage `infra:example-ci` for runner `ci` →
  six `PROOF_MISSING`, all six `missing`; (g) **vacuous**: `proof = []` in `[runners.ci]` →
  `PROOF_VACUOUS runners.ci`, every `ci` mapping `fail`; (h) **file missing**: delete
  `ci/shard-plan.json` → `RUNNER_FILE_MISSING{file: "ci/shard-plan.json", path: "runners.ci.shards"}`,
  `current_hash == null`, all six `ci` proofs `unknown`, exit 1 — a JSON finding, never a traceback;
  (i) **empty infra dir**: delete the three `infra/realdata` files → `RUNNER_FILE_MISSING{file:
  "infra/realdata", path: "runners.realdata.infra"}`, all six `realdata` proofs `unknown`; (j) **open
  item**: H0 plus `ledger.py item --gate <id of red-canary> --text "…"` → `PROOF_OPEN_FINDING{gate_id: 2,
  open_items: [1]}`, `proofs.red-canary.verdict == "open"`; (k) **tier B alone**: variant (a) on a config
  whose only gate reads `{ A = "realdata", B = "ci", C = "ci" }` → still exit 1 (B and C mappings onto a
  stale runner read red); (l) **nested infra file**: create `infra/realdata/modules/net.tf` → six
  `PROOF_STALE` on `runners.realdata`, `runners.realdata.files` = the five sorted paths with the new one,
  `nightly.A` and `release.A` `fail` (the digest walks the whole tree, not the top level); (m) **infra
  edit**: append `x` to `infra/realdata/ami.txt` → six `PROOF_STALE` on `runners.realdata`; (n) **closed
  item**: variant (j) with the item closed → exit 0, `proofs.red-canary.verdict == "pass"`, `counts.pass
  == 8`; (o) **failed and stale**: variant (d) plus variant (a)'s edit → `PROOF_FAILED{gate_id: 13}`
  plus five `PROOF_STALE`, `red-canary` reads `failed` (precedence; never two findings for one proof);
  (p) **stale with an open item**: variant (j) plus variant (a)'s edit → six `PROOF_STALE`, no
  `PROOF_OPEN_FINDING`. Plain tests: `…_proof_hash_follows_the_bytes_on_disk_not_the_row_or_the_clock`
  (H0's `current_hash` equals `ledger.input_hash` over the files on disk; one appended byte gives six
  `PROOF_STALE` with `proof_hash` = the H0 hash and `current_hash` = the new disk hash; the H0 bytes
  written back under a new mtime pass again) and
  `…_unused_runner_reported_with_empty_used_by_and_no_finding` (a fourth runner no gate names:
  `used_by == []`, its proof `missing` with `gate_id == null`, `proven == false`, exit 0, H0 counts, no
  finding). Round 2 (q)–(t) **blank path**: `workflow = ""` or `shards = ""` in `[runners.ci]`, `infra = ""` in
  `[runners.realdata]`, `workflow = "  "` (whitespace only) → the key exists, so never `MISSING_KEY`:
  `RUNNER_FILE_MISSING{file: <the blank value>, path: "runners.<r>.<key>"}`, `current_hash == null`, the blank
  never listed in `runners.<r>.files`, every proof of that runner `unknown`, every mapping onto it `fail`, exit 1.
  Review (round 2) (u): the same holds for `merge = ""` in `[runners.ci]` — `merge` is optional, yet a present
  blank value names no file, so `RUNNER_FILE_MISSING{file: "", path: "runners.ci.merge"}` and `files` = the
  other two `ci` files; read as an absent key, it would hash two files and turn the six proofs `stale` instead.
- **B_o.** A workflow file edited in a hotfix commit after the last proof run; the next merge expects the
  old proof to carry it.
- **Tautology notes.** T2 `all([])`: an empty `proof` list makes "every proof passed" true — closed by
  (g). T5 read-your-own-write: a checker that recomputes `H` from the proof row's recorded `inputs`
  instead of disk compares the row to itself — closed by (a), where disk changed and the row did not. T8
  stale / "any passing row ever": closed by (d). T7 wrong instance: closed by (e), (f). "Latest row for
  the stage" instead of per proof name: closed by (c), where the stage's latest row passes while a
  sibling is absent. T4 proxy ("a proof row exists"): closed by (a) and (d). A hash handed in through the
  config: no registry key takes one (C-CFG-01). A missing file that crashes the checker (exit 1 by
  accident, no JSON): closed by (h), which asserts the finding object. Two findings for one proof, or
  the wrong one (stale before failed, open before stale): closed by (o), (p). A digest that reads only
  the top level of `infra`: closed by (l). An "open item" test that reads every item row, closed or not:
  closed by (n).

#### C-CFG-06 · Tier A never runs advisory: a tier-A mapping onto `local` = exit 1

- **Predicate.** For every gate `g`, `gates.g.A` names a runner with `kind ≠ "local"`; otherwise
  `ADVISORY_RUNNER{gate: g, tier: "A", runner}` and that mapping reads `fail`. A `local` runner serves
  tiers B and C with verdict `advisory` (never `pass`): its green stays advisory because it proves itself
  by nothing, and "advisory" cannot carry tier A (PII, money, the numbers people quote). *(Default for
  open question Q1; flip = drop this claim and let tier A on `local` read `advisory` with exit 0.)*
- **Scope.** Every gate's tier-A mapping, from the config.
- **Min class.** E3.
- **Violation.** A tier-A gate on `local` exits 0 or 2, or its verdict reads `advisory` or `pass`; a tier-C
  mapping onto `local` reads `pass`.
- **Check.** H0 + the edit → `exit == 1`, `findings == [ADVISORY_RUNNER{gate, tier: "A", runner:
  "local"}]`; and in H0 itself `gates.codebase.C.verdict == "advisory"`, `counts.advisory == 1`,
  `counts.pass == 8` (advisory never folds into pass).
- **B_f** (`C-CFG-06.json`): (a) `codebase = { A = "local", B = "ci", C = "local" }` → one
  `ADVISORY_RUNNER` for `codebase.A`, exit 1; (b) the same with no ledger at all (`.truth/ledger.jsonl`
  absent) → still exit 1 with `ADVISORY_RUNNER` (a defect outranks "unknown"); (c) `codebase = { A =
  "ci", B = "local", C = "local" }` → exit 0, `codebase.B` and `codebase.C` both `advisory`, `counts =
  {pass: 7, advisory: 2, fail: 0, …}`, `runners.local.used_by == ["codebase.B", "codebase.C"]`,
  `runners.local.proven == null` (tier B on `local` reads advisory too, never pass).
- **B_o.** A new project that maps everything to `local` to "get started" and keeps a tier-A gate there.
- **Tautology notes.** T3: a check that only requires "some runner named" passes (a). Counting advisory as
  pass (loophole 8, UNKNOWN counted as not-failed): closed by the H0 count assertion. A checker that
  reads `local` as advisory on tier C only and `pass` on tier B: closed by (c).

#### C-CFG-07 · Tiers move up only; a down-move needs a decision record

- **Predicate.** With `project.previous_tiers` present: for every layer named in `previous_tiers` or
  `tiers`, let `prev` = its letter in `previous_tiers` (or `none`), `cur` = its letter in `tiers` (or
  `none`), ordered `A < B < C < none` (down = toward `none`). `cur` lower than `prev` = a down-move; it
  passes only when some `tier_decisions` entry equals `{layer, from: prev, to: cur}` exactly and carries a
  `decision` of ≥ 1 character; otherwise `TIER_MOVED_DOWN{layer, from, to}` with `path: "project.tiers"`.
  Up-moves and new layers need nothing. A layer repeated across or inside the lists of `tiers` or of `previous_tiers` reads
  `LAYER_IN_TWO_TIERS`. Without `previous_tiers` the report says `tier_moves: {checked: false, reason:
  "no previous_tiers"}` — never `checked: true` with zero moves. With it, `tier_moves` holds exactly
  `{checked: true, moves, unused_decisions}` (§0.4): every move `{layer, from, to, direction:
  up|down|new, decision: id|null}`, and the 0-based indexes of the `tier_decisions` entries that cleared
  no move.
- **Scope.** The union of layer names in both tables (source = the config), not only the layers in `tiers`
  (a dropped layer must appear).
- **Min class.** E3.
- **Violation.** A layer moved from B to C (or dropped) with no matching decision exits 0; a decision with
  an empty id counts; the report claims the check ran when `previous_tiers` was absent.
- **Check.** H0 + `previous_tiers` + the edit → `exit == 1`, exact findings; the positive: `previous_tiers`
  equal to `tiers` → `tier_moves.checked == true`, zero moves, exit 0.
- **B_f** (`C-CFG-07.json`): (a) `previous_tiers = { A = ["core"], B = ["collection"], C =
  ["interfaces"] }` with `tiers = { A = ["core"], B = [], C = ["interfaces", "collection"] }` →
  `TIER_MOVED_DOWN{layer: "collection", from: "B", to: "C"}` and `tier_moves == {checked: true, moves:
  [{layer: "collection", from: "B", to: "C", direction: "down", decision: null}], unused_decisions: []}`;
  (b) same, plus `tier_decisions = [{ layer = "collection", from = "B", to = "C", decision = "D-7" }]` →
  exit 0, `tier_moves.moves` holds that one move with `decision: "D-7"`, `unused_decisions == []`; (c)
  same as (b) with `decision = ""` → `BAD_VALUE project.tier_decisions[0].decision` and
  `TIER_MOVED_DOWN`; (d) `tiers = { A = ["core"], B = [], C = ["interfaces"] }` (collection dropped) →
  `TIER_MOVED_DOWN{to: "none"}`; (e) `tiers = { A = ["core", "collection"], B = ["collection"], C =
  ["interfaces"] }` → `LAYER_IN_TWO_TIERS{layer: "collection"}`; (f) a decision citing `{ from = "C", to
  = "B" }` for the B→C move → `TIER_MOVED_DOWN` (the record must match the move exactly) and
  `unused_decisions == [0]`; (g) **up-move**: `interfaces` C → B → exit 0, one move `{direction: "up",
  decision: null}`; (h) **new layer**: `billing` added to C → exit 0, one move `{from: "none", to: "C",
  direction: "new", decision: null}`; (i)–(k) **partial match** (round 2): a decision record that agrees with the
  `collection` B→C move on two of its three fields — (i) `{ layer = "collection", from = "B", to = "none" }`, (j)
  `{ layer = "interfaces", from = "B", to = "C" }`, (k) `{ layer = "collection", from = "A", to = "C" }`, each
  with `decision = "D-7"` — clears nothing: `TIER_MOVED_DOWN{layer: "collection", from: "B", to: "C"}`,
  `moves[0].decision == null`, `unused_decisions == [0]`, exit 1 (the three break `to`, `layer` and `from` in turn).
- **B_o.** A layer quietly demoted to C to skip the spec inspection before a release.
- **Tautology notes.** T2: "no down-moves" over a config without `previous_tiers` holds vacuously — closed
  by the `checked: false` field and (a). T12 fixture echo: the decision record must name the exact move;
  (f) stops a decision entry that merely exists from clearing any move. A checker that flags every move
  (or reads the order backwards, `none < C < B < A`): closed by (g), (h), which must exit 0. A report
  that hides a stray decision entry: closed by (f)'s `unused_decisions`.

#### C-CFG-08 · Read-only, deterministic, through the ledger's own replay

- **Predicate.** The checker (1) reads the ledger only by the §0.6 path: `ledger.py` imported as a module
  (or its CLI), `Ledger.rebuild()` on a scratch copy of `<repo>/.truth/ledger.jsonl`, then `dump()` /
  `latest_gate()`; `pipeline_config.py` contains no `import sqlite3`, no `sqlite3.` and no SQL text;
  (2) writes nothing under `--repo` nor beside `--config`: the recursive listing of every path under the
  repo with its sha256 reads byte-identical before and after a run, and a repo with no `.truth/` has none
  after (`Ledger(repo)` on the real repo is forbidden: it creates `.truth/`, `ledger.db` and
  `.gitignore`); (3) treats the jsonl as the record: a `ledger.db` without the jsonl = no ledger; a row
  present only in the jsonl counts; a row present only in the db does not; (4) depends on nothing but
  `--repo`, `--config` and the jsonl: no environment variable, home-directory file or network changes
  the report; (5) runs idempotently: two consecutive runs on identical inputs print byte-identical stdout
  and the same exit.
- **Scope.** The repo tree (observed by the test, not by the checker), the checker's source text, and the
  report.
- **Min class.** E4 for (2) and (5) (filesystem and stdout observed by the test, a channel the checker
  does not control); E3 for (3); E1-static for (1), which stands only together with (3).
- **Violation.** A `.truth/` directory appears, `ledger.db` gets created or rewritten, `.gitignore`
  appears; a planted db row changes the verdict; two runs differ; the source imports `sqlite3`.
- **Check.** Snapshot the tree, run, snapshot again, compare; run twice and compare stdout; plant rows on
  one side only and assert the verdict follows the jsonl.
- **B_f** (`C-CFG-08.json`): (a) H0, then delete `.truth/ledger.jsonl` and keep `ledger.db` with its 12
  pass rows → `ledger.present == false`, every non-local mapping `unknown`, exit 2 — a db reader would
  print exit 0; (b) H0, then hand-append to the jsonl one `fail` record for `red-canary` (op `gate`, id
  13, the current `input_hash` computed via `ledger.input_hash`, `at = "2026-01-01T00:00:00"`), leaving
  the db untouched → `PROOF_FAILED{gate_id: 13}`, exit 1, and `proofs.red-canary == {verdict: "failed",
  gate_id: 13, status: "fail", at: "2026-01-01T00:00:00", …}` (the row's own `at`, never the clock) — a
  db reader would print exit 0; (b2) one `fail` row inserted into `ledger.db` only → exit 0,
  `proofs.red-canary.status == "pass"`, `gate_id == 2` (the db never decides); (c) a repo holding only the
  example config and the runner files, no `.truth/ledger.jsonl`, no `ledger.db`: after the run the tree
  equals the tree before (no `ledger.db`, no `.gitignore`), exit 2; (d) H0 run twice → identical stdout,
  identical exit; (e) a copy of `pipeline_config.py` with `import sqlite3` planted on line 1 → the static
  assertion fails (the test's own null-target mutant, R18).
- **B_o.** A developer "fixes" a red config check by editing `ledger.db` with a SQLite browser; a fresh
  clone (no db) that must still read its committed jsonl.
- **Tautology notes.** T5 read-your-own-write / T7 wrong instance: a checker reading the db reads an index
  a hand can edit — closed by (a) and (b), which disagree on purpose. Loophole 13 (builder edits the
  record): the jsonl stays append-only and committed; forging it falls to git review (out of scope here),
  but the db never gets the final word. A static grep alone (1) would pass a reader that imports under
  another name — hence (3) carries the behavioural weight. The static rule scans the whole source,
  comments and docstrings included: SQL-shaped prose (`SELECT … FROM`, `INSERT INTO`) trips it on
  purpose, so the builder keeps such words out of the file. A report `at` taken from the clock instead
  of the row: closed by (b), which pins a date no clock prints.

#### C-CFG-09 · Nothing checked never passes

- **Predicate.** Exit 2 — never 0 — when the config file does not exist; when it does not parse as TOML
  (`tomllib.TOMLDecodeError`, a duplicate key, a non-UTF-8 file, a directory); when `[gates]` holds zero
  gate tables or does not exist (zero mappings, with zero other findings); when any mapping reads
  `unknown` (a non-local runner named by a mapping while `<repo>/.truth/ledger.jsonl` does not exist —
  the task's "a tier-A gate present but no ledger at all" — or while its replay raises, §0.6 step 2: no
  row counts, `ledger.gate_rows == null`); and on any internal error. Each exit-2 report sets `ok:
  false` and a `reason`. Findings outrank exit 2 (§0.2).
- **Scope.** The three "nothing" inputs plus the ledger's absence, each in isolation and combined with a
  finding.
- **Min class.** E3 (report + exit).
- **Violation.** Any of the listed states exits 0; `ok: true` with `counts.mappings == 0`; a missing ledger
  turns tier-A mappings into `pass` or `advisory`; an unparsable config exits 1 with a traceback.
- **Check.** Each variant → `exit == 2`, `ok == false`, `reason` names the state; combined with a planted
  unknown key → `exit == 1`.
- **B_f** (`C-CFG-09.json`): (a) H0 config with the `[gates]` section emptied (header kept, no entries) →
  exit 2, `reason` holds `zero gates`, `counts.mappings == 0` ← the task's named case; (b) `[gates]`
  removed entirely → exit 2; (c) `--config` pointing at a path that does not exist → exit 2; (d) a config
  whose first line reads `schema = "truth-pipeline-config/1` (unterminated) → exit 2, `reason` holds
  `parse`; (e) H0 minus `.truth/ledger.jsonl` and minus `ledger.db` → `ledger.present == false`, eight
  `unknown` mappings, `codebase.C` `advisory`, exit 2; (f) variant (e) plus `retries = 3` in
  `[runners.ci]` → exit 1 (findings win), the report still showing eight `unknown`; (g) `--config`
  pointing at a directory → exit 2 with one JSON object on stdout; (h) **replay raises**: H0 with the
  text `<<<<<<< HEAD\n` appended to `.truth/ledger.jsonl` (a merge-conflict line) → `ledger.present ==
  true`, `ledger.gate_rows == null`, all twelve proofs `unknown`, eight `unknown` mappings, exit 2,
  `reason` holds `ledger`, the tree byte-identical after the run; (i) **flag prefix** (round 2, plain test
  `…_cli_abbreviation_refused`): `--rep <repo>`, `--re <repo>`, `--conf <cfg>` before or after `--repo`, and
  `--conf=<cfg>` → exit 2 (a prefix of a flag is not the flag: a usage refusal, never a silent match), one JSON
  object on stdout, `ok: false`, `reason` starting `usage:`, `counts.mappings == 0`, `runners == {}`, `gates ==
  {}`; the full spelling on the same H0 exits 0.
- **B_o.** A fresh checkout that never ran the pipeline, wired into CI as "config check passed".
- **Tautology notes.** T1 constant: "exit 0 unless an exception" passes (a), (b), (e) — closed. T2:
  `all(verdict == pass for m in [])` is True — closed by (a). Loophole 8 (unknown counted as
  not-failed): closed by (e). Loophole 5 (crash = default): closed by (d), (g), which demand JSON and 2.
  A partial replay (skip the bad line, keep the rows before it, read `pass`): closed by (h), where every
  row before the bad line would still prove H0.

#### C-CFG-10 · Exit 0 only when every mapping passed; the report enumerates the whole registry

- **Predicate.** Exit 0 ⇔ `findings == []`, `counts.unknown == 0`, `counts.mappings ≥ 1`; `ok == (exit ==
  0)`. The report lists **every** gate in the config with all three tiers, each with `runner`, `verdict`
  and the finding codes that drove it; **every** runner any mapping names with `kind`, `data`, `used_by`,
  `files`, `current_hash`, per-proof status (`verdict`, `gate_id`, `status`, `input_hash`, `at`) and
  `proven` (`true`/`false`, `null` for `local`); `counts` with the seven integers of §0.4 where `pass +
  advisory + fail + unknown == mappings` and `len(findings) == counts.findings`; `findings` in
  deterministic order. One defect anywhere flips `ok` — the aggregate never derives from the first gate,
  the first tier, or "whatever reported".
- **Scope.** All mappings and runners from the config (R9: Covered = Scope, from the source).
- **Min class.** E3.
- **Violation.** Exit 0 with a failed or unknown mapping; a gate, tier or runner absent from the report; the
  counts not summing; `ok: true` on exit 1 or 2; a report that holds a percentage.
- **Check.** H0 → exit 0 and the full enumeration (9 mappings, 3 runners, 12 proofs); H0 + the last gate's
  last tier broken → exit 1, `ok: false`, the other eight mappings still listed with their H0 verdicts.
- **B_f** (`C-CFG-10.json`): (a) `release = { A = "realdata", B = "ci", C = "nope" }` → exit 1, `ok:
  false`, `counts = {gates: 3, mappings: 9, pass: 7, advisory: 1, fail: 1, unknown: 0, findings: 1}`; (b) a config
  with five gates, the defect on the fifth → the report lists five gates × three tiers; (c) H0 with a
  seventh proof name `extra` appended to `runners.ci.proof` and no row for it → `PROOF_MISSING{proof:
  "extra"}` while `runners.ci.proofs` lists all seven names (the registry comes from the config).
- **B_o.** A CI step that greps the output for `"ok": true` and merges — with one gate quietly broken.
- **Tautology notes.** Loophole 7 partial-as-whole: closed by (a), (b). T13 scope-from-sink: closed by (c)
  (the proof list drives the enumeration, not the rows found). Metric honesty: no ratio exists to read
  100% on an empty set; `ok` can never read true with zero mappings (C-CFG-09).

---

## 2 · Loophole register — fake green → which claim stops it

| # | Fake green | Stopped by |
|---|---|---|
| 1 | Edit a workflow, shard plan, merge script or terraform file after the proof; keep the old row | C-CFG-05 (a): `PROOF_STALE`, every tier |
| 2 | Re-point `workflow`/`infra` at another path after the proof | C-CFG-05 (b): the digest covers paths |
| 3 | Hand a hash to the checker through the config | C-CFG-01 (n): no registry key takes one (`input_hash` in a runner table = `UNKNOWN_KEY`); `ledger.input_hash` reads disk only |
| 4 | Insert a passing row into `ledger.db` with a SQLite tool | C-CFG-08 (a), (b): the jsonl replay decides |
| 5 | Record the proof under another slug, stage, or checker name | C-CFG-05 (e), (f) |
| 6 | Keep an old pass after a newer fail on the same bytes | C-CFG-05 (d): latest id wins |
| 7 | Prove five of six canaries | C-CFG-05 (c): one row per proof name |
| 8 | `proof = []` on the hosted runner so "every proof passed" holds vacuously | C-CFG-05 (g): `PROOF_VACUOUS` |
| 9 | Map a tier-A gate to `local` | C-CFG-06: `ADVISORY_RUNNER` |
| 10 | Spell the kind `hosted`/`CI-hosted` to dodge the data rule | C-CFG-03 (a), (b): no aliases |
| 11 | `data = "prod"` or `"Synthetic"` | C-CFG-04 (b), (d): two exact words |
| 12 | Drop `[gates]` so nothing can fail | C-CFG-09 (a), (b): exit 2 |
| 13 | Delete the ledger so no proof can read stale | C-CFG-09 (e): `unknown` → exit 2, never 0 |
| 14 | Demote a layer B → C before a release | C-CFG-07 (a), (d) |
| 15 | Add a decision record with an empty id, or one for a different move | C-CFG-07 (c), (f) |
| 16 | Hide an unknown key deep in a gate table or in `tiers` | C-CFG-01 (b), (c) |
| 17 | A checker that crashes on a missing file and "exits 1" with no JSON | C-CFG-05 (h), C-CFG-09 (g): JSON on every exit |
| 18 | A CI step reading only the first gate, or grepping for `ok` | C-CFG-10 (a), (b) |
| 19 | Count `advisory` or `unknown` as passed | C-CFG-06 (H0 counts), C-CFG-09 (e), C-CFG-10 |
| 20 | Run the checker on a repo without `.truth/` and let it create an empty ledger that "has no failures" | C-CFG-08 (c), C-CFG-09 (e) |
| 21 | A proof row that passed but carries an open inspection item | C-CFG-05 (j) |
| 22 | Forge a line in `ledger.jsonl` | out of scope here: the jsonl stays committed and reviewed (R12 lives in git + the ledger); the checker can only refuse the db |
| 23 | Leave a merge-conflict line in `ledger.jsonl`, or read the jsonl with a reader that skips bad lines | C-CFG-09 (h): a replay that raises reads `unknown`, exit 2 |
| 24 | Drop a tier from a gate so its mapping never gets checked | C-CFG-02 (d): `MISSING_KEY`, the mapping reads `fail` |
| 25 | Add a file deep inside the `infra` dir after the proof | C-CFG-05 (l): the digest walks the whole tree |
| 26 | Map `local` to tier B and read its green as `pass` | C-CFG-06 (c): `advisory` on every tier |
| 27 | Keep `data = "real"` on a hosted runner no gate names yet | C-CFG-04 (e): the data rule checks every runner table |
| 28 | Hide an unknown key at the top level, in `[project]` or in `[tests]` | C-CFG-01 (k)–(m) |
| 29 | List one proof name twice and let the checker dedupe it in silence | C-CFG-01 (p): `BAD_VALUE runners.ci.proof` |
| 30 | Remove the `schema` line so no version gets checked | C-CFG-01 (o): `SCHEMA_ID` with `got: null` |
| 31 | Report `pass` for a mapping onto a runner that `proven` calls false | §0.3 (`pass` needs `proven == true`), C-CFG-01 (i) |
| 32 | Fill a proof's `at` from the clock so the report looks fresh | §0.4 (`at` = the row's), C-CFG-08 (b) |

## 3 · Out of scope (step 5 checks the config contract, nothing more)

- Writing `infra:<runner>` rows, running canaries, the merge check (`SHARD_MISSING`, `COVERAGE_GAP`,
  `EMPTY_SAMPLE`, the equality record) — INFRA-03/INFRA-04, build steps 7 and 9. This checker only
  reads the rows those produce.
- Whether `approvals` have matching ledger `signoff` rows before a real-data apply — the workflow's
  apply gate (step 7). The checker validates the list's shape only.
- Whether `tests.anchor` or `tests.command` exist or work; whether gate names match what
  `pipeline.workflow.js` reads (`codebase`, `nightly`, `release`) — step 7.
- Recording the config check itself as a ledger `gate` row — the caller (workflow) does that, with the
  config file and the runner files as inputs. The checker writes nothing.
- Runner down-moves per gate across config versions (`PIPELINE.md` rule 4 "a tier moves up only" read as
  "a gate's runner never moves down the runner table") — the config diff review (I2) covers it in v1.
- Merge conflicts inside `ledger.jsonl` (duplicate ids after a git merge) — `ledger.py`'s concern; the
  checker takes the replay as the ledger gives it. One rule stays in scope: a replay that raises (a
  conflict marker, a torn line) reads `unknown`, exit 2 (§0.6 step 2, C-CFG-09 (h)) — never a partial
  read of the lines before the bad one.
- Excluding caches or generated files from the `infra` hash — a later schema id, once a project shows the
  need; v1 hashes every regular file under `infra`.
- Forged or rewritten jsonl history (R12) — git history and review, not this checker.

## 4 · Open questions for Mike (each with the default these claims assume)

| # | Question | Default assumed here |
|---|---|---|
| Q1 | A tier-A gate mapped to a `local` runner: `PIPELINE.md` says a local green "stays advisory for tier A". Exit 1, or exit 0 with verdict `advisory`? | **Exit 1**, `ADVISORY_RUNNER` (C-CFG-06). Tier A holds PII and money; advisory evidence cannot carry it. Flip = drop C-CFG-06 and let tier A on `local` read `advisory`. |
| Q2 | `local`'s proof requirement: `PIPELINE.md` says it "proves itself by nothing". Must `proof` equal `[]`, and does `local` ever get proof rows read? | **`proof = []` required** on `local` (`BAD_VALUE` otherwise, C-CFG-03); no ledger rows read for it; `proven: null`; it serves tiers B and C as `advisory`, never `pass`. |
| Q3 | Proof strictness: does every tier's mapping onto a non-local runner need proof at the current hash, or tier A only (step 5's wording names tier A)? And one row per proof name, or any one passing `infra:<runner>` row? | **Every tier, one row per proof name**, slug = `[project].slug` (C-CFG-05), per the example's unconditional comment and rule 2. Lenient alternative: tier A only, B/C read `advisory` on an unproven runner. |
| Q4 | Where does the config record a previous tier for the "never down without a decision record" rule? | Optional `[project].previous_tiers` (same shape as `tiers`) + `[project].tier_decisions = [{ layer, from, to, decision }]` (C-CFG-07). Alternatives: read the previous mapping from git history, or cite ledger `signoff` rows. |
| Q5 | `ledger.py` lacks a side-effect-free reader and a per-checker latest-row query (`Ledger()` creates `.truth/`, `ledger.db`, `.gitignore`; `latest_gate` keys on slug + stage only). Add helpers, or keep the workaround? | **Workaround for v1** (no edit to `ledger.py` in this step): replay the jsonl in a scratch directory via `Ledger.rebuild()`, filter `dump()["gate"]`/`["item"]` in the checker (C-CFG-08). Proposed later additions: `Ledger.from_jsonl(path)` (read-only), `latest_gate(slug, stage, checker=None)`, `open_items(gate_id)`. Known gap (review, 2026-11-09): `rebuild()` replays through `_write`, which fills a missing or empty `at` from the clock (`ledger.py:84`), so a hand-written jsonl row with no `at` makes two runs print different `at` values and breaks C-CFG-08 (5). No test plants such a row today. Proposed fix: the read-only reader keeps `at` as written (`null` when absent). |
| Q6 | Runner file paths that leave `--repo` (`../x`, an absolute path, a symlink that points out): what does v1 do? | **No check in v1**: §0.7 says "a file under the repo", but no claim and no test pins it, so the checker hashes whatever `ledger.input_hash` reads. Proposed later: `PATH_OUTSIDE_REPO` at `runners.<r>.<key>` (a new claim + fixture), since a proof over bytes outside the repo proves nothing the repo controls. |
