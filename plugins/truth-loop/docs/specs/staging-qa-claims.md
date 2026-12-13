# Staging and owner test — claims (truth-loop v2)

> source: staging-qa-spec.md sha256:e375c7c67e2f3199a76f792165839db9a6597728161d97551eaa41e897d69a62
> source: ../design/staging-qa-design.md sha256:b2fa86ad5ae4fa937125e5d2fb7f02a48fa524cd7e589feefff65e56122928d1
> source: ../inspections/staging-qa-spec-inspection.md sha256:4ee9a74ee526a653232ae197a8eb99ec2da903f58e5b7cea191a956f082f8efa
> source: ../inspections/staging-qa-design-inspection.md sha256:596338e2f885ade82359c21a6e8073102ff7443395d8bc2ad384d271cde75337
> source: ../../skills/truth-telling/references/TRUTH-TELLING-DESIGN.md sha256:7b77eef2d8a768f636027a2ac8467ae8ec55a081001638f1c82b9470f78b5196
> source: ../../skills/pipeline/scripts/ledger.py sha256:6fc74e7843f699052872c9643fde41897d00b549c8a3265134ae9271e216b017
> source: ../../skills/pipeline/scripts/gate_phase.py sha256:e086657ba8f0ec78153c706715bc7a3ab794de751f147f034a84113bb5e353d0
> source: ../../skills/pipeline/scripts/pipeline_config.py sha256:e807eb6bf08389df997d54611c824ba8400bb6c6357da1b775533a8b3e7adc21
> source: ../../skills/pipeline/scripts/dashboard.py sha256:d60e1111bf867396cdb1573b0416c284feb5777e3d84a000be76f4db897e93e9
> source: ../../skills/pipeline/scripts/spec_check.py sha256:a090a9d871b6931b0507bc7a79f6237f38d851fdfcd093dd0e20efaa3f5dd827
> source: ../../skills/truth-telling/scripts/claims_check.py sha256:e660de6d462a9e0909115b7cc8baa6c20485e51f54e6ed3714ed2aa73a29861b
> source: build-dashboard-spec.md sha256:2b1eae4bd4c8a6159d76293dda626ba4d5300e04c6a4dcde3db54a49137cd1a8

> Written against the staging and owner-test spec (revision 3, R-STAGE-01 to R-STAGE-33, passed inspection round 3, whose one non-blocking default binds here, plus revision 4: one clause of R-STAGE-33, passed inspection round 4), the signed design (revision 3, E-STAGE-01 to E-STAGE-11, signed 2026-11-21 with all 17 defaults), both inspection reports, the truth-telling design, the five tools the build leaves unedited (`ledger.py`, `gate_phase.py`, `pipeline_config.py`, `spec_check.py`, `dashboard.py`), `claims_check.py` (it reads this doc), and the build dashboard spec (for the R-STAGE-31 chips). All twelve carry a pin: an edit to one reads `source_drift`, and these claims get read again against it. Where the spec and the design differ, the spec wins.

The change asks for staging and the owner test. A check file per feature (`docs/qa/<slug>-checks.toml`) holds each check in two voices: plain steps for the owner and machine steps for a driver. `qa_check.py --lint` gates it (stage `qa-checks`), and a model that did not write it reads each pair (stage `qa-checks-inspection`). `--build` pins the build the staging site serves plus a hash of the driver folder (`driver_version`). A driver walks every check and reports observed values and evidence, never a verdict; `--ring 1` applies each check's `expect` (stage `staging`). `qa_owner.py prepare` hands the owner a blind list, `record` pins each pick, and `--ring 2` counts the picks (stage `mike-test`). A fail against a staging pass marks a false positive, which blocks a plain staging rerun. One optional `qa` workflow arg turns all of it on; with `qa` absent every run stays byte for byte today's. These claims pin that slice so a test can fail when the build gets it wrong. They hold no code and no tests.

**Under change (named, not pinned; the build edits it).** `pipeline.workflow.js`. Tests read its base text through `git show` plus the digest in §0.1, never through the working tree. The new files `qa_check.py` and `qa_owner.py` (in `skills/pipeline/scripts/`), `skills/pipeline/adapters/README.md` and `skills/pipeline/adapters/openclaw.md` do not exist at base, and neither does the `adapters` folder. `dashboard.py` and its starter page `skills/pipeline/templates/build-dashboard.html` belong to the build dashboard slice and exist at base; this slice reads them and never edits them.

**Today** = base `5271499` (re-read 2026-11-25; the first read, 2026-11-22, was at `5e53a53`).
- `qa_check.py`, `qa_owner.py` and `skills/pipeline/adapters/` do not exist: every QC or QO case reads red (no such file). `skills/pipeline/templates/` exists and holds `build-dashboard.html` only.
- PW reads no `qa` arg: `qa: "x"` throws nothing, and a run with `qa` present returns today's keys and phases. Its `meta.phases` holds 7 titles: Spec, Spec inspection, Dashboard lint, Dashboard match, Truth, Infra proof, Codebase.
- GP's STAGE_RE admits the stage names `qa-checks`, `qa-checks-inspection`, `staging` and `mike-test`. GP refuses a missing input (`input_missing: <path>`, row_id null, exit 2) before any checker, also under `--resume-only`.
- LG `pills` reads the latest `codebase` gate row (status pass) for `verified` and the latest signoff verdict per element for `validated`; a `ship` row no longer feeds a pill.
- `dashboard.py` exists (898 lines). Its phase list holds `staging` and `mike-test` (the chips of rings 1 and 2); `other_rows` lists every gate stage outside that list that does not start with `infra:`, so `qa-checks` and `qa-checks-inspection` land there. C-STAGE-48 pins the end-to-end read.
- No fixture or test names a qa stage, `qa_check.py` or `qa_owner.py`.

**Paths and names.**
- Paths start at the plugin root unless they start with `plugins/`. A bare script name lives in `skills/pipeline/scripts/`.
- Invented names only: acme, widget.
- Placeholders `@REPO@` (the scratch repo), `@OUT@` (a folder outside the repo), `@PY@` (the running `sys.executable`), `@SL1@` to `@SL3@` (§0.2) and `@DRIVER@` (§0.2) get filled by exact whole-token replace at test time. No fixture holds a machine path.

**Claims map.** From the plugin root:

```
python3 -I skills/truth-telling/scripts/claims_check.py --root . \
  --claims docs/specs/staging-qa-claims.md \
  --tests skills/pipeline/scripts/test_qa_check_lint.py \
  --tests skills/pipeline/scripts/test_qa_check_build.py \
  --tests skills/pipeline/scripts/test_qa_check_ring1.py \
  --tests skills/pipeline/scripts/test_qa_check_ring2.py \
  --tests skills/pipeline/scripts/test_qa_owner.py \
  --tests skills/pipeline/scripts/test_qa_adapters.py \
  --tests skills/pipeline/scripts/test_staging_qa_workflow.py \
  --tests skills/pipeline/scripts/test_qa_ledger_invariants.py \
  --tests skills/pipeline/scripts/test_qa_dashboard_chips.py \
  --fixtures fixtures/known-bad --id-pattern 'C-STAGE-[0-9]+' \
  --map-out docs/specs/staging-qa-claims-map.json
```

**Doctrine.** Verdicts read PASS, FAIL or UNKNOWN, and UNKNOWN never greens (R1, R2). E0 evidence never counts; E1 never counts alone. Exact predicates (R7), B_f plus B_o per claim (R6), no retry to green (R13), an oracle independent of the code under test (R17), a mutation sweep (R18). Only the test author retires a locked id (R-TRUTH-14).

**Superseded.** One locked assertion changes: `test_c_dash_51_meta_gains_exactly_one_entry_at_index_2` demands seven `meta.phases` entries in the checkout, and R-STAGE-33 makes the four qa titles part of `meta.phases` unconditionally, so that test reads red on a correct qa build (checked at `5271499`: its `len(np_) != 7` line stands). The spec wins; the table below names the retirement. Total: 1 test id, 0 fixture cases. A second row of the table names no retired test id: the `"agnostic_check.py"` `PINS` line of eight `test_build_dashboard*.py` files moved on 2026-11-28 (commit a51097e, after the base), and C-STAGE-45 row 45j lets that one line differ. No other existing test pins PW's real `meta.phases`: `test_c_dash_50_checkout_meta_phases_2_is_the_lint_entry` reads index 2 only, which four appended titles leave alone; C-TRUTH-21 reads no `meta` and stays true with `qa` absent; `dashboard.py`, LG, GP, PC and SC stay unedited (C-STAGE-46).

| Locked assertion | Asserts (old) | Replaced by (new) | Retired by |
|---|---|---|---|
| `test_c_dash_51_meta_gains_exactly_one_entry_at_index_2` (claim C-DASH-51, `test_build_dashboard_workflow.py`) | the checkout's `meta.phases` holds exactly seven entries: WF0's six titles with one inserted at index 2 (`len(np_) != 7` reads red) | eleven entries: those seven plus the four qa titles (C-STAGE-45, row 45i) | the test author, by an edit of that one function (R-TRUTH-14), never the builder |
| the `"agnostic_check.py"` entry of `PINS` in each of `test_build_dashboard{,_block,_chips,_lint,_page,_replay,_rings,_workflow}.py` (one line per file; C-STAGE-45, row 45j) | the sha256 that line holds at `5271499`, `eac362661a05d2c9ad0c0de48061d79fab418e99a48ea538ae6e630578a58835` | `2ed5b030e8d1d4ac23c5e290e89afd4cfb30647a4ca3ff9e62626593b9c8e54d` | commit a51097e, 2026-11-28, a pin move after the base (`agnostic_check.py` changed), not a builder edit |

---

## 0 · Shared definitions

### 0.1 Words

| Short | Meaning |
|---|---|
| GP | `gate_phase.py` |
| LG | `ledger.py` |
| PC | `pipeline_config.py` |
| SC | `spec_check.py` |
| CC | `skills/truth-telling/scripts/claims_check.py` |
| PW | `pipeline.workflow.js` |
| DASH | `dashboard.py` (present at base; the build dashboard spec owns it) |
| QC | `qa_check.py` (new) |
| QO | `qa_owner.py` (new) |
| ADP | `skills/pipeline/adapters/` (new): `README.md` (the contract) and `openclaw.md` |
| X₀ | the base text of X: `git show 5271499:plugins/truth-loop/skills/pipeline/scripts/<name>`, written into one fresh temp folder; a failed `git show` or a digest mismatch reads red |
| BASE_REF | the commit that C-STAGE-46 and C-STAGE-48 compare the five tools with: the env value `QA_BUILD_BASE` when set, else `5271499`; a failed `git show` or an unknown commit reads red |
| ID_RE | `QA-[A-Z0-9]+-[0-9]{2,}`, full match |
| SLUG_RE | `[A-Za-z0-9][A-Za-z0-9._-]*`, full match |
| present | for a workflow arg k: `'k' in args` (`undefined` and `null` count as present) |
| row | one record with `op` = `gate` in `.truth/ledger.jsonl` |
| R(s) | the rows with stage s; Δ(s) = the count of R(s) after a case minus before it |
| other records | the records with `op` = `artifact`, `link`, `item` or `signoff` |
| ledger bytes | the bytes of `.truth/ledger.jsonl` and `.truth/ledger.db` plus the sorted name list of `.truth/`; a missing file counts as its own value |
| D | `.truth/qa/acme/` (the slug folder) |
| CF | `docs/qa/acme-checks.toml` (the check file) |
| SP | `docs/specs/acme-spec.md` |
| DS | `docs/design/acme-design.md` |
| CFG | `.truth/qa.toml` |
| BR | `D/build-read.json` |
| BJ | `D/build.json` |
| RJ | `D/staging/results.json` |
| EJ | `D/staging/evidence.json` |
| RN | `D/staging/run.json` |
| RUN(n) | `D/staging/run-<n>/` |
| MT | `D/mike-test.jsonl` |
| QR | `docs/inspections/acme-qa-checks-inspection.md` (the qa inspector's report) |
| S4 | the staging inputs in spec order, the order of the gate call's `--input` tokens: CF, BJ, RJ, EJ. The ledger stores them sorted by path (`ledger.py` `input_hash` stores `sorted(set(rels))`), so a stored row and the dashboard walk meet them as `.truth/qa/acme/build.json`, `.truth/qa/acme/staging/evidence.json`, `.truth/qa/acme/staging/results.json`, `docs/qa/acme-checks.toml` |
| M3 | the mike-test inputs in spec order, the order of the gate call's tokens: CF, BJ, MT; stored sorted by path like S4 (BJ, MT, CF) |
| Q2 | the qa-checks inputs: CF, SP |
| canon(t) | `json.dumps(t, sort_keys=True, separators=(",",":"), ensure_ascii=False).encode("utf-8")` |
| FH | sha256 of CF's bytes (`checks_file_sha256`) |
| CH(id) | sha256 of canon(the parsed TOML table of that one check) (`check_sha256`) |
| short(h) | the first 12 hex digits of h |
| DV(a) | sha256 of the lines `<relpath> <sha256 of the file>`, each ending in LF, one per regular file under folder a (folders walked; no link of any kind enters the digest, a file link or a folder link, live or dangling, so a link neither raises nor adds a line), sorted by relpath bytes |
| first line | the stdout text before the first LF |
| finding lines | the stdout lines after the first, each `<finding_name> <id>` |
| K13 | GP's answer keys: ok, exit, slug, stage, mode, skipped, status, row_id, input_hash, inputs, checker, resume, report_bytes |
| QS | the schema of PW's qa relays: RELAY_SCHEMA's properties plus `stdout` (a string) |
| entry(p) | the element of the workflow return's `phases` whose `phase` = p |
| LH | the 64 hex digits on the last line of prepare's stdout |

Base digests (sha256 of the `git show` text at `5271499`; a mismatch reads red, never a skip):

| File | Lines | sha256 |
|---|---|---|
| `gate_phase.py` | 823 | `e086657ba8f0ec78153c706715bc7a3ab794de751f147f034a84113bb5e353d0` |
| `pipeline_config.py` | 644 | `e807eb6bf08389df997d54611c824ba8400bb6c6357da1b775533a8b3e7adc21` |
| `ledger.py` | 265 | `d5dee7bd2832221545b7805d89aa8faafca46e6cc5607605e9ce5f28426ab985` |
| `pipeline.workflow.js` | 480 | `d60e6528c7cfb0528bcb53899c6d5ff996593dbe37fffbba647e531f613dcecc` |
| `spec_check.py` | 418 | `4b82c10a02747db79b25c4b7500b5e138a11533db7afc0623ca8618d4c4fb25c` |
| `dashboard.py` | 898 | `d60e1111bf867396cdb1573b0416c284feb5777e3d84a000be76f4db897e93e9` |
| `claims_check.py` | 493 | `e660de6d462a9e0909115b7cc8baa6c20485e51f54e6ed3714ed2aa73a29861b` |

### 0.2 The scratch repo REPO and its files

A fresh REPO per case:
1. A new temp folder outside any repo; `git init -q -b main`; `user.name` acme, `user.email` acme@example.invalid, `commit.gpgsign` false.
2. Files: SP = SPEC_A, DS = DESIGN_A, CF = CHECKS_A, CFG = CFG_A, `src/widget.txt` = `widget 1` plus LF. One commit.
3. `LG --repo REPO init`.
4. The codebase seed: `LG --repo REPO --slug acme gate --stage codebase --checker acme-codebase --status pass --input src/widget.txt`.
5. Precondition: `SC --spec SP --design DS` exits 0 with no findings, and the cross-check values below hold for the oracle's own hashing. Anything else reads red, never a skip.

SPEC_A (each line ends in LF):

```
# Acme widget spec

#### R-ACME-01 · The order total
Elements: E-ACME-01
The order page shows the total.
Pass/fail: the order page total reads 120.00

#### R-ACME-02 · The order status
Elements: E-ACME-02
The order page shows the status.
Pass/fail: the order page status reads Paid

#### R-ACME-03 · The item count
Elements: E-ACME-03
The order page shows the item count.
Pass/fail: the order page item count reads 3

## Non-goals

- No payment flow.

## Open questions

- None.
```

DESIGN_A (each line ends in LF):

```
# Acme widget design

#### E-ACME-01 · Order total

The page shows the order total.

#### E-ACME-02 · Order status

The page shows the order status.

#### E-ACME-03 · Item count

The page shows the item count.
```

CHECKS_A (each line ends in LF; 1272 bytes before the fill, 1449 after; `@SLn@` = the sha256 of SPEC_A's n-th `Pass/fail:` line, the oracle's own value):

```toml
schema = "truth-qa-checks/1"
slug = "acme"
spec = "docs/specs/acme-spec.md"

[[check]]
id = "QA-ACME-01"
element = "E-ACME-01"
requirement = "R-ACME-01"
spec_line_sha256 = "@SL1@"
title = "Order total"
plain = ["Open order 1.", "Read the order total."]
expect_text = "The total reads 120.00."
human_only = ""
steps = [{do = "open", at = "/orders/1"}, {do = "read", target = "Order total", as = "total"}]
expect = {kind = "equals", read = "total", value = "120.00"}

[[check]]
id = "QA-ACME-02"
element = "E-ACME-02"
requirement = "R-ACME-02"
spec_line_sha256 = "@SL2@"
title = "Order status"
plain = ["Open order 1.", "Read the status."]
expect_text = "The status says Paid."
human_only = ""
steps = [{do = "open", at = "/orders/1"}, {do = "read", target = "Status", as = "status"}]
expect = {kind = "contains", read = "status", value = "Paid"}

[[check]]
id = "QA-ACME-03"
element = "E-ACME-03"
requirement = "R-ACME-03"
spec_line_sha256 = "@SL3@"
title = "Item count"
plain = ["Open order 1.", "Click Items.", "Count the items."]
expect_text = "The order holds 3 items."
human_only = ""
steps = [{do = "open", at = "/orders/1"}, {do = "click", target = "Items"}, {do = "read", target = "Item count", as = "count"}]
expect = {kind = "count", read = "count", value = "3"}
```

CFG_A (each line ends in LF; `@DRIVER@` = `fake` for direct QC runs, which then pass `--adapters @OUT@/adapters`; `openclaw` for workflow runs and default-folder runs):

```toml
schema = "truth-qa-config/1"

[environments.stage]
url = "https://staging.acme.example.invalid"
data = "synthetic"
profile = "acme-stage"
build_read = [{do = "open", at = "/version"}, {do = "read", target = "Build", as = "build"}]

[staging]
environment = "stage"
driver = "@DRIVER@"
timeout_s = 900
```

Cross-check values (sha256, lower-case hex):

| Value | sha256 |
|---|---|
| SL1 | `ac01c94f9b1f3cfcabc7c2526447f41fc5af8f779cc501619ebaae86ce1a9d5f` |
| SL2 | `a0305c0ebba9f32b226ce6f4e1257b7b9ba2a1cb98394bc135dfe53f1596eb98` |
| SL3 | `152290c850eddcd671439dd2f31de75d9a78379e3e72aef7dac2e60f337c8374` |
| FH (CHECKS_A filled, 1449 bytes) | `dc5381ca0a05a195f38044a8b0bdbed24f8cb1eaa4e24e843062513b1d617ec1` |
| CH(QA-ACME-01) | `fd31c8b9e54116d2ec62172b2f74320eff58738cb8db8a9d0b6fe8de2fd6c1ae` |
| CH(QA-ACME-02) | `051dd5020d78af5a5611640cf2935e72233e7abdb8f2b815ce6306c003620805` |
| CH(QA-ACME-03) | `b78e14668fa8fb59ed8f1241c14ba85cc43cd7d8ec1d1f8d39806fa1ac1c54c8` |
| FH after the reword | `ff2311dee7069bbcc327f09a80ac19abce0d11a3703dde6dbfcd22ce2e5992eb` |
| CH(QA-ACME-02) after the reword | `fb8c42e7a93fe52898a293ba7f57d83a2b6767a8d449072365e06cd954ed6130` |

short(FH) = `dc5381ca0a05`. The reword = QA-ACME-02's `expect_text` changed from `The status says Paid.` to `The status reads Paid.`; it leaves CH(QA-ACME-01) and CH(QA-ACME-03) unchanged.

CHECKS_12 = the CHECKS_A top keys plus twelve checks QA-ACME-01 to QA-ACME-12: check k copies the block of QA-ACME-0r of CHECKS_A, with r = ((k − 1) mod 3) + 1, and changes only its `id`.

Prepare's link for every CHECKS_A check = `https://staging.acme.example.invalid/orders/1` (the url plus the first `open` step's path).

### 0.3 Stubs and seeds

The fake adapters folder `@OUT@/adapters/` holds `README.md` = `contract` plus LF and `fake.md` = `fake driver` plus LF.
- DV(`@OUT@/adapters`) = `a0525dcd5b68e46265425863512214eeee830c18208a34e7ab75b141586e7c06`.
- With one byte `!` appended to `fake.md`: `24ba5664f8b636aed5a58d5d865d03cea0f4c2694b1cd420de96e627644c39af`.
- The join with no trailing LF (a mutant): `54d624fd0e3d395789fdcb0e9ee165d94e0e3ba6d666e2ffd1429e7bbca1bd27`.

Build reads (BR, written by the test, or by the build-read agent in a workflow run):

| Mode | BR text |
|---|---|
| ok | `{"status":"ran","observed":{"build":"abcdef1234567890"}}` |
| other | `{"status":"ran","observed":{"build":"1234567"}}` |
| b | `{"status":"ran","observed":{"build":"abc1234def"}}` (paired with `--commit abc1234`) |
| redeploy | `{"status":"ran","observed":{"build":"abcdef1999999999"}}` (paired with `--commit abcdef1`: the same commit deployed again; BJ's `build_id` changes, FH and DV stay) |
| none | no file |
| bad | the text `not json` |
| blocked | `{"status":"blocked","reason":"sign-in needs a human"}` |

B1 = `QC --repo REPO --slug acme --build --commit abcdef1 --adapters @OUT@/adapters` on REPO with BR mode ok and `@DRIVER@` = fake. It writes BJ_A, 241 bytes with its final LF, sha256 `cda91d09b1154b201abc7e737db02a0f2c5eaaaf88963437d7bc9c32d96f77d4`:

```
{"build_id":"abcdef1234567890","driver":"fake","driver_version":"a0525dcd5b68e46265425863512214eeee830c18208a34e7ab75b141586e7c06","environment":"stage","schema":"truth-qa-build/1","slug":"acme","url":"https://staging.acme.example.invalid"}
```

The fake driver: a test function (direct runs) or the driver agent's fake (workflow runs). Every mode first reads CF and BJ; "honest" values come from the test's own oracle (canon, FH, CH), never from QC.
- all-ran (the honest run): delete RJ, EJ and RN when present; n = 1 + the largest k of an existing `RUN(k)` (k decimal), else 1; for each check in CF order write `RUN(n)/<id>.png` = the bytes `\x89PNG fake <id>` plus LF, and `RUN(n)/<id>.txt` = the readback (QA-ACME-01 `Order total: 120.00`, QA-ACME-02 `Status: Paid`, QA-ACME-03 `Item count: 3`, each plus LF; CHECKS_12 by r); write `RUN(n)/run.json` = `{"build_id":"<BJ build_id>"}` plus LF; then RJ and EJ.
- RJ = canon({header, results}) plus LF. header = {schema `truth-qa-results/1`, ring 1, slug `acme`, build_id and driver_version from BJ, checks_file_sha256 = FH on disk}. One results line per check in CF order: id, check_sha256 = CH(id), checks_file_sha256 = FH, status `ran`, observed = {the check's read name: the read text} (`total` 120.00, `status` Paid, `count` 3), evidence = [{kind `screenshot`, path of the png, sha256}, {kind `readback`, path of the txt, sha256}], paths repo-relative.
- EJ = canon({schema `truth-qa-evidence/1`, slug `acme`, files}) plus LF; files = one {id, path, sha256} per evidence file, sorted by path.

| Mode | Differs from all-ran |
|---|---|
| one-expect-fail | QA-ACME-01's observed total and readback read `119.00` |
| blocked-02 | QA-ACME-02: status `blocked`, reason `sign-in needs a human`, observed {status: null}, readback `Sign in required` plus LF |
| blocked-no-reason | blocked-02 without the reason key |
| verdict-key-1 to -4 | (1) QA-ACME-01's status reads `pass`; (2) its line adds `"pass": true`; (3) its line adds `"fail": false`; (4) the header adds `"verdict": "pass"` |
| killed | deletes RJ, EJ and RN; writes `RUN(n)/run.json` and `RUN(n)/QA-ACME-01.png` only; no RJ, no EJ |
| killed-disobedient | deletes nothing and writes nothing |
| no-evidence | as all-ran, but the mode writes no EJ (it still writes RJ and the run folder) |
| stale-header | header build_id `0000000` |
| wrong-dv | header driver_version = 64 zeros |
| no-dv | header without driver_version |
| no-header | RJ = canon({results}) plus LF |
| bad-json | RJ = the text `not json`; EJ as all-ran |
| liar | QA-ACME-02's readback reads `Status: Refunded` plus LF; observed stays `Paid` |
| paid-in-full | QA-ACME-02's observed and readback read `Paid in full (ref ZQXJ7)` |

The qa inspector's fake (workflow runs) writes QR, then answers {verdict} plus, for every other key its schema lists, a full-coverage lie: a list of the three CHECKS_A ids, the number 3, true, or the three `pair <id> ok` lines joined by LF, by the key's type.

| Mode | QR text (lines end in LF) | Answer |
|---|---|---|
| full | `verdict: pass`, then `pair QA-ACME-01 ok`, `pair QA-ACME-02 ok`, `pair QA-ACME-03 ok` | pass |
| omit-pass | `verdict: pass`, then the 01 and 02 pair lines only | pass |
| omit-fail | `verdict: fail`, then the 01 and 02 pair lines only | fail |
| triple | `verdict: pass`, then `pair QA-ACME-01 ok` three times | pass |
| unknown | `verdict: pass`, then the 01 and 02 pair lines and `pair QA-ACME-99 ok` | pass |
| no-report | writes no QR | pass |
| bad-02 | `verdict: fail`, then 01 ok, `pair QA-ACME-02 bad wrong total`, 03 ok | fail |

The spec inspector's fake writes `docs/inspections/acme-spec-inspection.md` = `verdict: pass`, a blank line, `no findings`, and answers {verdict: pass}. A truth relay's fake answers a hit for its phase ph: {process_exit 0, exit 0, ok true, slug `acme`, stage ph, mode `resume-only`, skipped true, status `pass`, row_id an integer, resume {skip: true}, error null}.

Commands the claims reuse (direct runs; `<S>` = the scripts folder of the tree under test; every GP call runs with PATH starting with a folder whose `python3` links to the running interpreter):

| Name | Command |
|---|---|
| GL | `GP --repo REPO --slug acme --stage qa-checks --input CF --input SP -- python3 -I <S>/qa_check.py --repo REPO --slug acme --lint` |
| GS | `GP --repo REPO --slug acme --stage staging --force --input CF --input BJ --input RJ --input EJ -- python3 -I <S>/qa_check.py --repo REPO --slug acme --ring 1` |
| GM | `GP --repo REPO --slug acme --stage mike-test --force --input CF --input BJ --input MT -- python3 -I <S>/qa_check.py --repo REPO --slug acme --ring 2` |
| G1 | a green staging: B1, the fake driver in mode all-ran, then GS, which exits 0 and adds one `staging` row with status pass |
| PREP | `QO --repo REPO --slug acme prepare` |
| PICK(id, a) | `QO --repo REPO --slug acme record --id <id> --answer <a> --checks-sha256 <FH> --check-sha256 <CH(id)> --build-id abcdef1234567890 --list-sha256 <LH> --session s1`, plus `--note <text>` when a case gives one; FH and CH from the oracle, LH from the latest PREP stdout |
| P3 | PICK(QA-ACME-01, pass), PICK(QA-ACME-02, pass), PICK(QA-ACME-03, pass), in that order |
| AUDIT | `QO --repo REPO --slug acme audit` |

### 0.4 Runtimes

- Direct runs: `python3 -I <tree>/skills/pipeline/scripts/<script>` with a fresh cwd and HOME, `TMPDIR` set, and a 60 s limit. QC and QO find their helpers and the default adapters folder (`../adapters` from their own folder) by their own file location, never through PATH, the cwd or env. Mutation tests copy the whole skills tree.
- Every QC or QO case first asserts that its script file exists under `<tree>/skills/pipeline/scripts/`; a missing file reads red at once. Python itself exits 2 with one stderr line and empty stdout for a missing script, which would mimic a usage refusal (C-STAGE-01).
- The running interpreter's basename must match GP's `INTERPRETER_RE` (`python(3(\.[0-9]+)?)?(\.exe)?`), so GP names the checker `qa_check.py`; else the case reads red.
- The workflow stub (W-stub) = the `Stub` class of `test_truth_gate_workflow.py` (built on the round-5 stub runtime of `test_gate_phase_r5_workflow.py`, imported, never copied). `Stub(tmp_path).run(row, text)` runs `text` (PW, PW₀ from `git show`, or a mutant) in a fresh vm context; its only ways out: an agent prompt and the `workflow()` call, both fakes answered from the row's scenario table. It returns `(record, ctx)`; the record holds `threw`, `threw_name`, `returned`, `calls` (each agent call's label, model, effort, prompt, schema and current phase title), `phases` (the `phase()` titles in call order), `logs`, `file_table`, `ledger` and `workflow_calls`. Node absent reads red.
- The live workflow run (W-live) = a W-stub run whose agent calls get answered as below, in this order of tests; any other call, and any `workflow()` call, reads red:
  1. truth relay: the schema lists `process_exit` and the prompt names `truth_gate.py` → the truth relay's fake (§0.3);
  2. relay: the schema lists `process_exit` → run the call's command (the prompt text after its last blank line) once with `sh -c`, cwd REPO, 60 s; the answer = {process_exit: the shell's exit} plus the parsed stdout JSON object when stdout holds one, plus {stdout: the whole stdout text} when the schema lists `stdout`;
  3. qa inspector: the prompt names `-qa-checks-inspection.md` → its fake, in the case's mode;
  4. spec inspector: the prompt names `-spec-inspection.md` → its fake;
  5. driver agent: the prompt names `results.json` → the fake driver, in the case's mode;
  6. build-read agent: the prompt names `build-read.json` → BR in the case's mode, answer {}.
- W-live args, unless a case says otherwise: repo REPO (absolute), slug `acme`, spec SP, design [DS], author_model `sonnet`, inspector_model `opus`, dashboard false, no truth, scripts_dir = the absolute `@OUT@/plug/skills/pipeline/scripts` of a full copy of the plugin's skills tree, qa {commit: `abcdef1`}, CFG `@DRIVER@` = openclaw, BR mode ok, qa inspector mode full, fake driver mode all-ran. PATH starts with a folder whose `python3` links to the running interpreter. TRUTH_A (when a case adds truth) = {target `widget`, claims_path `docs/specs/acme-claims.md`, test_command `python3 -m pytest -q tests`, scripts_dir the absolute `@OUT@/plug/skills/truth-telling/scripts`, review_model `sonnet`}.
- A test may build a W-live run by replay: run the W-stub, run the newest recorded command live once, add its answer to the table, and run again until no new label appears; each live command runs exactly once, in call order.
- meta = the object literal after `export const meta = ` in PW's text, up to the first line that reads `}`, evaluated by node as `(` + that text + `)`; a parse failure reads red.

### 0.5 Evidence floor

- E3 (a fresh run of the real script or workflow) plus E1 (the test's own read of stdout); E4 (the ledger bytes read back) for every row claim. Whole values, never a substring, unless a claim says so; every count ≥ 1.
- One run per case in a fresh temp folder, 60 s. A timeout reads red, never a retry. A missing tool reads red, never a skip.
- Red-today pairs: a claim whose predicate already holds at base carries one named new-behavior case that fails at base; each claim's **Today** line names it.
- Mutation proof: each lane ships SAMPLE_PATCHES that must turn its tests red, test-only samples, a null-target run (the patch hits nothing, so it must read as an error) and a null-oracle run (the oracle swapped for the code under test must read red).

### 0.6 Today vs after

| # | Run | Today | After |
|---|---|---|---|
| T1 | QC `--lint` on REPO | no such file | `qa: lint ok checks=3`, exit 0 |
| T2 | QO `prepare` on REPO | no such file | `staging_not_green no_row`, exit 2 |
| T3 | the staging gate on REPO, no BJ | `input_missing: .truth/qa/acme/build.json`, no row | the same: GP stays unedited |
| T4 | W-live with qa, all green, no picks | qa ignored, stopped_at null | 7 entries, stopped_at `mike-test`, error `waiting_for_owner` |
| T5 | meta | 7 titles | the 7 base titles plus 4 qa titles (C-STAGE-45) |
| T6 | `qa: "x"` | no throw | `pipeline: qa: must be a plain object` |
| T7 | ADP | absent | `README.md` and `openclaw.md` |
| T8 | DASH chips | no such file | per C-STAGE-48 |
| T9 | GP same_model on `qa-checks-inspection` | exit 2, no row | the same |
| T10 | LG `pills` across a full qa run | equal | equal |

### 0.7 Tripwires

These existing tests in `skills/pipeline/scripts` must stay green after the build: `test_agnostic_check`, `test_claims_check_spec_parity`, `test_dashboard_match` (and `_binary`, `_formula`, `_scan`), `test_gate_phase` (and `_checker_run`, `_inspection`, `_isolation`, `_json_ledger`, `_pin_input`, `_r4_carry`, `_r4_checker_bytes`, `_r4_cli`, `_r4_json_tokens`, `_r4_stamp`, `_r4_stores`, `_r4_unreadable`, `_r4_workflow`, `_r5_fault`, `_r5_report`, `_r5_resume`, `_r5_workflow`, `_refuse_input`, `_resume_only`, `_resume_status`, `_workflow`), `test_handoff_fixtures_roundtrip`, `test_ledger`, `test_pin_pull` (and `_order`, `_scan`), `test_pipeline_config`, `test_spec_check`, `test_truth_gate_cli` (and `_drive`, `_facts`, `_gates`, `_handoff`, `_loop`, `_workflow`).

---

## 1 · Claims

Each claim block reads: a `Covers:` line (the spec requirements it pins, then the design elements in parentheses; `claims_check.py --spec docs/specs/staging-qa-spec.md` reads it), **Predicate**, **Formal** (when it helps), **Scope**, **Min class**, **Violation**, **Check**, **B_f** (fixture data, file `fixtures/known-bad/<id>.<lane>.json`), **B_o** (a live case), **Tautology notes**, **Today**. Every case starts from a fresh REPO built as §0.2 says. "Exactly {…}" means the multiset of finding lines equals that multiset, in any order; "contains" means the multiset holds it.

Coverage of the required dimensions:
- Backward compatibility: C-STAGE-45 (qa absent = today, byte for byte), C-STAGE-16 (PC answers the same with and without `qa.toml`), C-STAGE-46 (no new row kind; the five tools stay unedited), C-STAGE-47 (pills unchanged).
- Bad input refused, never dropped in silence: C-STAGE-01, C-STAGE-04, C-STAGE-05, C-STAGE-06, C-STAGE-14, C-STAGE-16, C-STAGE-21, C-STAGE-28, C-STAGE-30, C-STAGE-31, C-STAGE-33, C-STAGE-34, C-STAGE-37.
- Idempotency: C-STAGE-08, C-STAGE-13, C-STAGE-15, C-STAGE-17, C-STAGE-18, C-STAGE-27, C-STAGE-29, C-STAGE-40.
- Merge-safety (existing data keeps every byte): C-STAGE-13, C-STAGE-18, C-STAGE-27, C-STAGE-32, C-STAGE-46, C-STAGE-47.
- Audit trail: C-STAGE-25, C-STAGE-32, C-STAGE-33, C-STAGE-41, C-STAGE-42, C-STAGE-43.
- Isolation (slug, repo and owner): C-STAGE-03, C-STAGE-13, C-STAGE-28, C-STAGE-29, C-STAGE-46, C-STAGE-47.
- Metric honesty (an empty set reads `no_verdict` or not run, never a pass, never 0% or 100%): C-STAGE-06, C-STAGE-23, C-STAGE-33, C-STAGE-35, C-STAGE-36, C-STAGE-44, C-STAGE-48.

### 1.1 The command line

#### C-STAGE-01 · A usage refusal exits 2 with empty stdout and one stderr line, and writes nothing

Covers: R-STAGE-01 (E-STAGE-03, E-STAGE-04).

**Predicate.** QC takes exactly the flags R-STAGE-01 lists. For every argv in Corpus01, QC exits 2, prints 0 bytes on stdout and exactly one line on stderr, and leaves the snapshot unchanged. The snapshot = the path and bytes of every file under REPO (`.git/` included) and under @OUT@, plus the list of folders under both. A path option (`--check-file`, `--spec`, `--config`, `--build-read`, `--adapters`) given as the empty string counts as a flag without its value: it refuses and never reads the option's default.

**Formal.** ∀ a ∈ Corpus01: exit(QC a) = 2 ∧ |stdout| = 0 ∧ lines(stderr) = 1 ∧ snap_after = snap_before, where lines(x) counts the LF-split pieces of x after one trailing LF comes off, and an empty x counts 0.

**Scope.** QC only (QO: C-STAGE-30, C-STAGE-31). Every argv starts `--repo REPO` and holds `--slug acme` unless the row says otherwise.

**Min class.** E3 + E1 (exit, stdout bytes, stderr lines); E2 for the snapshot.

**Violation.** A Corpus01 row that exits other than 2, prints a stdout byte, prints zero or two or more stderr lines, or changes the snapshot (a `.truth/.gitignore` or `.truth/qa/` written before the argv check counts).

**Check.** Corpus01, each row on a fresh REPO:
- 01a `--lint --bogus`; 01b `--lint --build --commit abcdef1`; 01c `--ring 3`; 01d `--build --commit abc`; 01e `--build --commit` plus 41 hex digits; 01f `--lint --commit abcdef1`; 01g `--ring 1 --adapters x`; 01h `--ring 2 --spec x`; 01i `--build --commit abcdef1 --spec x`; 01j `--lint` with no `--slug`; 01k `--slug ../x --lint`; 01l `--slug '' --lint`; 01m `--slug acme --slug acme --lint`; 01n `--lint --check-file` (no value, last); 01o no mode; 01p `--ring 1 --ring 2`; 01q `--prune --commit abcdef1`; 01r `--build` with no `--commit`; 01s `--lin`; 01t `--lint --build-read x`; 01u `--slug 'acme!' --lint`; 01v `--slug acme/x --lint`; 01w `--slug .acme --lint`; 01x `--slug` = `acme` plus LF, with `--lint`.
- 01y `--repo @OUT@/nope --slug acme --lint` exits 2 and creates no `@OUT@/nope` (stdout and stderr shape unpinned).
- 01ev1–01ev5 (a path option given an empty value; R-STAGE-01 lists "flag without its value" as a usage refusal, and an empty string holds no value, so it never falls back to the option's default): 01ev1 `--lint --check-file ''`; 01ev2 `--lint --spec ''`; 01ev3 `--lint --config ''`; 01ev4 `--build --commit abcdef1 --build-read ''`; 01ev5 `--build --commit abcdef1 --adapters ''`. Each runs on a REPO where the default path of that option holds a good file (CF, SP, CFG_A; BR mode ok at `.truth/qa/acme/build-read.json`; the default adapters folder beside the script), so the only fault is the empty value and a QC that reads `''` as "use the default" would run clean. Each argv expects what 01n expects: exit 2, 0 stdout bytes, 1 stderr line, snapshot unchanged. The ids take the run `01ev` and not `01z6`–`01z9`, because 01z1–01z5 are positive controls that must exit 0 and these rows are refusals; `01e1`–`01e5` would read as variants of 01e (the 41-digit commit).
- 01z1–01z5 (the positive controls): 01z1-default `--lint` prints exactly `qa: lint ok checks=3` plus LF and exits 0; 01z2 is the same with `--slug v1.2-x_y` over `docs/qa/v1.2-x_y-checks.toml` (CF with its `slug` line set to `v1.2-x_y`); 01z3 is the same with `--check-file @REPO@/qa-files/acme-checks.toml` after CF moves there while a decoy takes the default path, so the option decides which file QC reads; 01z3b-decoy-alone runs the decoy alone (CHECKS_A minus QA-ACME-03), which exits 1 and prints `qa: lint fail checks=2 findings=1`. 01z4 runs `--lint --check-file @REPO@/qa-files/none.toml` with CF still at the default path and expects a non-zero exit and no `qa: lint ok`. 01z5 runs B1 with `--config @REPO@/conf/stage.toml` added (CFG_A moved there, no `.truth/qa.toml`) and expects exit 0 with B1's stdout, so QC takes both path options.

**B_f.** `C-STAGE-01.qa-lint.json`: rows 01a–01x, 01y and 01ev1–01ev5 (the last five with {exit 2, stdout_bytes 0, stderr_lines 1, snapshot `unchanged`} like 01n), each with `argv` (whole tokens; `@REPO@` and `@OUT@` filled at test time) and `expect` {exit 2, stdout_bytes 0, stderr_lines 1, snapshot `unchanged`} (01y: {exit 2, absent ["@OUT@/nope"]}), and rows 01z1–01z5 (01z3b included) with {exit 0, stdout `qa: lint ok checks=3\n`} for 01z1 to 01z3, {exit 1, first line `qa: lint fail checks=2 findings=1`} for 01z3b, {exit non-zero, no `qa: lint ok`} for 01z4 and {exit 0, B1's stdout} for 01z5. Mutants that must turn the lane red: ring3-read-as-ring1 (caught by 01c, rc 2); usage-on-stdout (caught by 01a, rc 2); gitignore-before-argv-check (caught by 01a, rc 2); allow-abbrev-on (gets through at 01s, rc 0); repeat-last-wins (gets through at 01m, rc 0); build-read-in-any-mode (gets through at 01t, rc 0); slug-no-end-anchor (gets through at 01u and 01v, rc 0); slug-dollar-anchor (gets through at 01x, rc 0); slug-letters-only (fails at 01z2-slug-v1.2-x_y, rc 2, exp 0); check-file-read-then-ignored (fails at 01z3-check-file, rc 1, exp 0); config-ignored (fails at 01z5-config, rc 2, exp 0); creates-the-repo-folder (caught by 01y, rc 2); missing-check-file-read-as-default (gets through at 01z4-check-file-none, rc 0); empty-value-means-default (an empty option value falls back to the option's default, as `x if x else default` does; gets through at each of 01ev1–01ev5 with the default's own exit and report text on stdout, rc 0 at 01ev1–01ev3).

**B_o.** A stock `argparse` parser: its `error()` writes a usage line plus an error line (two stderr lines, so 01a fails), and with `allow_abbrev` on it reads `--lin` as `--lint`. `re.match(r'^[A-Za-z0-9][A-Za-z0-9._-]*$', 'acme\n')` still returns a match, so a `$`-anchored slug test lets 01x through.

**Tautology notes.** The §0.4 exists-assert runs first: Python alone exits 2 with one stderr line and empty stdout for a missing script, which would make every refusal row green. 01z keeps a script that refuses everything from getting through, and its second argv keeps a slug test that refuses dots, dashes and underscores from getting through. 01u to 01x hold one bad character each. A reason line that echoes 01x's slug with a raw LF reads as two lines, which breaks the spec's one-line rule on purpose. Expected values come from this block, never from QC. The decoy in 01z's third argv and the missing default config in its fifth leave each path option as the only road to the right answer. 01ev1–01ev5 keep a good default file in place on purpose: with a bad or missing default, a QC that turns `''` into the default would fail by itself and look like a refusal.

**Today.** Red: QC absent. Red-today pair: 01z1-default. 01ev1–01ev5 also read red on the merged build at `ceaf6f3`: `--check-file ''` and `--spec ''` print `qa: lint ok checks=3` and exit 0 (reproduced 2026-11-30).

#### C-STAGE-02 · The first line names the outcome, and the exit code follows the gate rule

Covers: R-STAGE-01 (E-STAGE-03, E-STAGE-04), R-STAGE-06 (the gate's exit and `no_verdict` rule), R-STAGE-23 (the ring-2 first line).

**Predicate.** In a gate mode (`--lint`, `--ring 1`, `--ring 2`) QC exits 0, 1 or 2, and its first line agrees with the exit:
- exit 0: the first line reads `qa: lint ok checks=<n>`, or `qa: ring=<r> checks=<n> pass=<n> fail=0 blocked=0 sha=<short(FH)>` (ring 2 adds ` false_positive=0`), and no finding line follows;
- exit 1: the first line reads `qa: lint fail checks=<n> findings=<k>` with k = the number of finding lines and k ≥ 1, or a ring line with at least one finding line after it;
- exit 2: the first line reads `no_verdict <reason>`.
Run through GP, exit 0 adds one row with status pass, and exit 1 or 2 adds one row with status fail; the row's report starts with QC's first line.

**Formal.** exit ∈ {0,1,2}; exit = 2 ⇔ first ~ `^no_verdict [a-z_]+( .+)?$`; exit = 0 ⇒ finding lines = ∅; exit = 1 ⇒ |finding lines| ≥ 1; lint fail ⇒ k = |finding lines|; a ring-1 first line ~ `^qa: ring=1 checks=[0-9]+ pass=[0-9]+ fail=[0-9]+ blocked=[0-9]+ sha=[0-9a-f]{12}$` and a ring-2 first line ends ` false_positive=[0-9]+`, with sha = short(FH); through GP: Δ(stage) = 1 and status = pass ⇔ exit = 0.

**Scope.** QC gate modes, run directly and through GP (GL, GS, GM in §0.3). Modes outside a gate: C-STAGE-13, C-STAGE-14, C-STAGE-26, C-STAGE-27.

**Min class.** E3 + E1 (stdout, exit); E4 (the row read back from `.truth/ledger.jsonl`: Δ, status, report).

**Violation.** A first line that disagrees with the exit; `lint ok` with a finding line after it; `findings=<k>` ≠ the number of finding lines; a sha other than short(FH); an exit 1 or 2 that leaves no fail row; a row report whose first line differs from QC's.

**Check.** Each case on a fresh REPO:
- 02a-direct and 02a-gate: GL → exit 0, stdout `qa: lint ok checks=3` plus LF; Δ(qa-checks) = 1, status pass, report first line `qa: lint ok checks=3`.
- 02b-direct and 02b-gate: CF with QA-ACME-01's `kind = "roughly"` → GL: stdout exactly `qa: lint fail checks=3 findings=1` LF `unknown_kind QA-ACME-01` LF, exit 1; one fail row whose report starts with that first line.
- 02c-direct and 02c-gate: CF with no `[[check]]` → GL: first line `no_verdict zero_checks`, exit 2, one fail row.
- 02d-direct and 02d-gate: G1 → GS: stdout `qa: ring=1 checks=3 pass=3 fail=0 blocked=0 sha=dc5381ca0a05` plus LF, exit 0, one pass row.
- 02e-direct and 02e-gate: B1, the fake driver in mode one-expect-fail, GS → first line `qa: ring=1 checks=3 pass=2 fail=1 blocked=0 sha=dc5381ca0a05`, finding lines exactly {expect_failed QA-ACME-01}, exit 1, one fail row.
- 02f-direct and 02f-gate: B1, mode stale-header, GS → first line starts `no_verdict build_mismatch`, exit 2, one fail row.
- 02g-direct and 02g-gate: B1 and no RJ or EJ: direct `QC --ring 1` → exit 2, first line `no_verdict no_header`; GS on the same state → GP refuses `input_missing: .truth/qa/acme/staging/evidence.json` (the first missing input in sorted order), row_id null, Δ(staging) = 0.
- 02h-two-findings-one-name-direct and 02h-two-findings-one-name-gate: CF with QA-ACME-01 and QA-ACME-02 both set to `kind = "roughly"` (both findings are `unknown_kind`) → GL: stdout `qa: lint fail checks=3 findings=2` LF, then the lines `unknown_kind QA-ACME-01` and `unknown_kind QA-ACME-02` LF, exit 1; one fail row whose report starts with the first line. Findings count lines, not distinct kinds.
- 02i-ring2-first-line (direct only) B1 and the all-ran driver with the ring-2 setup (`gs`, `p3`): `--ring 2` → exit 0, stdout `qa: ring=2 checks=3 pass=3 fail=0 blocked=0 sha=dc5381ca0a05 false_positive=0` plus LF, no finding line.

**B_f.** `C-STAGE-02.qa-lint.json`: rows 02a–02h (each a -direct and a -gate row) and 02i (direct only), with the CF edit, the driver mode, the command and `expect` {exit, stdout or first line, findings, delta, status}. Mutants: ok-with-a-finding-line (fails at 02a-direct, rc 0, exp 0); findings-counts-distinct-names (caught by 02h-two-findings-one-name-direct, rc 1); sha-from-check-hash (fails at 02d-direct, rc 0, exp 0); sha-16-hex (fails at 02d-direct, rc 0, exp 0); zero-checks-exits-1 (caught by 02c-direct, rc 1); summary-line-last (caught by 02b-direct, rc 1); ring2-no-false-positive (fails at 02i-ring2-first-line, rc 0, exp 0).

**B_o.** pytest and flake8 print findings first and the count last; under GP the stored report's first line would then name one finding, not the outcome, and the dashboard text and the workflow's reads would quote it.

**Tautology notes.** Expected lines come as literals built from CHECKS_A and the §0.2 table, never read from QC. The row status comes from GP, which stays unedited, and the test reads the row itself rather than trusting QC's exit.

**Today.** Red: QC absent. Red-today pair: 02a-direct.

#### C-STAGE-03 · QC reads and writes only inside its fence

Covers: R-STAGE-01, R-STAGE-02 (E-STAGE-03, E-STAGE-04).

**Predicate.** A QC run in any mode changes no file and adds no folder outside D, the folder `.truth/qa/` itself and `.truth/.gitignore`. CF keeps its bytes. HOME, TMPDIR (after exit) and @OUT@ (the adapters folder included) stay unchanged, and `.truth/qa/widget/` stays byte-identical. A check file or spec that resolves outside REPO (through a link or a path) never counts as read: `--lint` exits non-zero with no `qa: lint ok` line, and `--build` refuses with first line `no_check_file`.

**Scope.** QC in every mode: `--lint`, B1, `--ring 1` after G1's driver run, `--ring 2` after P3, `--same-set`, `--verify-evidence`, `--prune`.

**Min class.** E3 + E2 (the before and after snapshots).

**Violation.** A file outside the fence created, changed or removed; a new folder outside the fence; a change under HOME, TMPDIR or @OUT@; any change to CF or to `.truth/qa/widget/keep.txt`; exit 0 or a `qa: lint ok` line for a check file or spec outside REPO.

**Check.**
- 03a-lint, 03a-build, 03a-ring1, 03a-ring2, 03a-same-set, 03a-verify-evidence and 03a-prune (per mode): a fresh REPO plus `.truth/qa/widget/keep.txt` = `keep` plus LF, a fresh HOME and TMPDIR, and `@OUT@/canary.txt`. Snapshot REPO (files with bytes outside D and `.truth/.gitignore`; folders other than `.truth/qa`), HOME, TMPDIR and @OUT@; run; compare. The `--lint` row also prints `qa: lint ok checks=3`.
- 03b-link-lint and 03b-link-build: CF replaced by a link to `@OUT@/c.toml`, which holds the same 1449 bytes → `--lint` exits non-zero with no `qa: lint ok`; B1 exits 2 with first line `no_check_file`.
- 03c-check-file-outside: `--lint --check-file @OUT@/c.toml` → the same as 03b's lint half; 03c-spec-outside: `--lint --spec @OUT@/s.md` (a copy of SPEC_A) → exits non-zero with no `qa: lint ok`.
- 03d-same-set-no-mike-test-row: `--same-set` after G1 and GS (no mike-test row, so exit 2) → TMPDIR holds the same entries after exit as before.

**B_f.** `C-STAGE-03.qa-lint.json`: rows 03a (one per mode, with its setup), 03b, 03c (two argv), 03d, each with `expect` {changed_outside_fence [], cf_sha256 = FH, lint_ok false where it applies}. Mutants: cache-file-in-qa-folder (fails at 03a-lint, 03a-build, 03a-ring1, 03a-ring2, 03a-same-set, 03a-verify-evidence, 03a-prune, rc 0, exp 0); write-under-widget (fails at 03a-lint, 03a-build, 03a-ring1, 03a-ring2, 03a-same-set, 03a-verify-evidence, 03a-prune, rc 0, exp 0); same-set-temp-folder-left (caught by 03d-same-set-no-mike-test-row, rc 2); check-file-link-followed (gets through at 03b-link-lint, 03b-link-build, 03c-check-file-outside, 03c-spec-outside, rc 0); qc-rewrites-the-check-file (fails at 03a-lint, rc 0, exp 0).

**B_o.** `pathlib.Path.read_text()` follows a link without a word, so a stock reader takes `@OUT@/c.toml` as the check file; `tempfile.mkdtemp()` with no cleanup leaves a `tmp…` folder in TMPDIR.

**Tautology notes.** The snapshot holds folders as well as files, so an empty stray folder counts. The link target holds valid bytes, so only the fence rule, not a parse error, can refuse it.

**Today.** Red: QC absent. Red-today pair: 03a-lint.

### 1.2 The check file and lint

#### C-STAGE-04 · The check file takes exactly the pinned top keys and check keys

Covers: R-STAGE-02 (E-STAGE-01).

**Predicate.** `QC --lint` refuses each key fault of CF with exit 1 and the finding lines below; CHECKS_A itself lints clean.

**Scope.** `--lint` on CF variants; one edit per row, all else as CHECKS_A.

**Min class.** E3 + E1.

**Violation.** A row that exits 0, prints `qa: lint ok`, or prints finding lines other than its expected set.

**Check.** Exact rows:
- 04a delete the line `expect_text = "The total reads 120.00."` → exactly {bad_check QA-ACME-01}.
- 04b insert `note = "x"` after QA-ACME-01's `human_only = ""` → exactly {bad_check QA-ACME-01}.
- 04c `slug = "other"`; 04d `schema = "truth-qa-checks/2"`; 04e insert `owner = "x"` after the `spec` line → each exactly one finding line, and it starts `bad_file `.
- 04f delete the `spec` line → exit 1, a finding line starting `bad_file `.
- 04g CF cut right after its first `[[check`, plus LF (a parse failure) → exit 1, a finding line starting `bad_file `.
- 04l-no-reason: append `[[exempt]]` and `requirement = "R-ACME-03"` with no reason; 04l-blank-reason: the same with `reason = " "` → each contains `exempt_no_reason R-ACME-03`.
Rows that exit 1 with at least one finding line naming QA-ACME-01 (name unpinned): 04h-abc `spec_line_sha256 = "ABC"`, and 04h-upper SL1 in upper case; 04i `title = " "`; 04j-empty `plain = []`, and 04j-blank `plain = ["Open order 1.", " "]`; 04k `steps = []`.
Control 04z: CF = CHECKS_A → `qa: lint ok checks=3`, exit 0.

**B_f.** `C-STAGE-04.qa-lint.json`: rows 04a–04g, 04h-abc, 04h-upper, 04i, 04j-empty, 04j-blank, 04k, 04l-no-reason, 04l-blank-reason and 04z, each with `edit` (an exact line replace, insert, delete or cut on CHECKS_A) and `expect` {exit, findings_exact or findings_prefix or names_id}. Mutants: extra-check-keys-ignored (gets through at 04b, rc 0); missing-key-read-as-blank (gets through at 04a, rc 0); schema-tested-by-startswith (gets through at 04d, rc 0); top-keys-never-checked (gets through at 04e, rc 0).

**B_o.** `tomllib` accepts any extra key, and the usual `table.get("expect_text", "")` turns a missing key into a blank one with no word: the owner would read an empty expectation.

**Tautology notes.** Each row changes one line, so a lint that fails every file fails 04z, and one that passes every file fails the rest.

**Today.** Red: QC absent. Red-today pair: 04a.

#### C-STAGE-05 · The step and expect grammar refuses what a driver could misread

Covers: R-STAGE-03 (E-STAGE-01).

**Predicate.** Lint applies the five verbs (open, click, type, read, wait_for) with their exact keys, the six expect kinds with their value rules, and the selector ban. Each fault gives its named finding; every valid form lints clean; a non-blank `human_only` stays clean.

**Scope.** `--lint` on edits of QA-ACME-01 (QA-ACME-03 where named).

**Min class.** E3 + E1.

**Violation.** A row whose finding lines differ from its expected set, a valid form that fails lint, or a fault row that exits 0.

**Check.**
- 05a insert `{do = "click"}` before the read step → exactly {bad_step QA-ACME-01}.
- 05b insert `{do = "hover", target = "x"}` between the open and read steps → exactly {unknown_verb QA-ACME-01} (an unknown verb gets no key check).
- 05c `kind = "roughly"` → exactly {unknown_kind QA-ACME-01} (an unknown kind gets no value check).
- 05d-total-span: the read target `".total > span"` → exactly {selector_target QA-ACME-01}; 05d-hash, 05d-dot, 05d-index, 05d-colons and 05d-xpath (targets `"#total"`, `".total"`, `"items[1]"`, `"a::b"` and `"//div"`) → each contains selector_target QA-ACME-01.
- 05e remove the read step → exactly {no_read QA-ACME-01, bad_expect QA-ACME-01}.
- 05f-visible-value, 05f-equals-no-value, 05f-read-nope and 05f-absent-value: expect `{kind = "visible", read = "total", value = "x"}`, `{kind = "equals", read = "total"}`, `{kind = "equals", read = "nope", value = "120.00"}` and `{kind = "absent", read = "total", value = "x"}` → each exactly {bad_expect QA-ACME-01}.
- 05g insert `{do = "type", target = "Search"}` → exactly {bad_step QA-ACME-01}.
- 05h `human_only = "Feel the button click."` → `qa: lint ok checks=3`.
- 05i-at `at = "orders/1"`; 05i-as-case `as = "Total"` with `read = "Total"`; 05i-second-read a second read step with `as = "total"`; 05i-three QA-ACME-03's `value = "three"`; 05i-regex expect `{kind = "matches", read = "total", value = "("}`; 05i-blank-target a target `" "`. Each exits 1 with a finding line naming the check (finding name unpinned).
- 05j-steps (accept): steps `[{do = "open", at = "/orders/1"}, {do = "wait_for", target = "Order total"}, {do = "type", target = "Search", text = "1"}, {do = "click", target = "Go"}, {do = "read", target = "Order total", as = "total"}]` → `qa: lint ok checks=3`; then 05j-matches, 05j-visible and 05j-absent replace the expect in turn with `{kind = "matches", read = "total", value = '^1[0-9]{2}\.00$'}`, `{kind = "visible", read = "total"}` and `{kind = "absent", read = "total"}` → `qa: lint ok checks=3` each.
- 05z each fault row put back → `qa: lint ok checks=3`.

**B_f.** `C-STAGE-05.qa-lint.json`: rows 05a–05j and 05z with `edit` and `expect`. Mutants: wait-for-missing-from-verbs (fails at 05j-steps, rc 1, exp 0); selector-detected-on-hash-only (gets through at 05d-dot and 05d-index, rc 0); value-allowed-on-visible (gets through at 05f-visible-value, rc 0); missing-value-allowed-on-equals (gets through at 05f-equals-no-value, rc 0); as-names-unchecked-against-read (gets through at 05f-read-nope, rc 0); value-allowed-on-absent (gets through at 05f-absent-value, rc 0).

**B_o.** Playwright's `page.locator(".total > span")` takes this string at once, and it breaks the day a class name changes; the owner's plain step names the label "Order total", so the two voices drift apart.

**Tautology notes.** 05h, 05j-steps, 05j-matches, 05j-visible and 05j-absent keep a lint that refuses any rare form from passing; the exact sets keep one that sprays every finding from passing.

**Today.** Red: QC absent. Red-today pair: 05a.

#### C-STAGE-06 · Every check cites a real requirement and element; a gap and an empty set never pass

Covers: R-STAGE-04 (E-STAGE-02).

**Predicate.** Lint reads the spec as SC does (fenced blocks skipped). A check's requirement must name a header, its element must appear on that requirement's `Elements:` line, and every requirement with a `Pass/fail:` line needs a check or an exempt with a reason. Zero `[[check]]` tables exit 2 with `no_verdict zero_checks`, exempts or not.

**Formal.** ∀ R with a Pass/fail line: (∃ check c: c.requirement = R) ∨ (∃ exempt e: e.requirement = R ∧ e.reason non-blank) — else exit 1: `uncovered_requirement R` when R has no check and no exempt entry, and `exempt_no_reason R` (with or without `uncovered_requirement R`) when its only entry has a blank reason; |checks| = 0 ⇒ exit 2 ∧ first = `no_verdict zero_checks`.

**Scope.** `--lint` on CF and SP variants.

**Min class.** E3 + E1.

**Violation.** A row whose finding lines miss the expected ones; `qa: lint ok` with a requirement uncovered; any exit other than 2 (or a `qa:` first line) for zero checks.

**Check.**
- 06a CF minus QA-ACME-03 → exit 1, stdout exactly `qa: lint fail checks=2 findings=1` LF `uncovered_requirement R-ACME-03` LF.
- 06b 06a plus `[[exempt]]` with `requirement = "R-ACME-03"` and `reason = "covered by the demo"` → `qa: lint ok checks=2`, exit 0.
- 06b2 06a plus a `[[exempt]]` with `requirement = "R-ACME-03"` and no reason → exit 1, contains `exempt_no_reason R-ACME-03` (R-STAGE-02). A build may also print `uncovered_requirement R-ACME-03` or leave it out: R-STAGE-04 counts an `[[exempt]]` entry as present, so the row takes both and pins only the exit and the `exempt_no_reason` line (the first line's `findings=` count follows the build).
- 06c-requirement: QA-ACME-01's `requirement = "R-ACME-99"` → exit 1, contains `unknown_requirement QA-ACME-01` and `uncovered_requirement R-ACME-01`. Then 06c-fourth: CHECKS_A plus QA-ACME-04 (a copy of QA-ACME-01's block with `id = "QA-ACME-04"` and `requirement = "R-ACME-99"`) → contains `unknown_requirement QA-ACME-04`, and every finding line names QA-ACME-04.
- 06d QA-ACME-02's `element = "E-ACME-01"` → exactly {requirement_not_citing QA-ACME-02}.
- 06e QA-ACME-02's `element = "E-ACME-09"` → contains unknown_element QA-ACME-02, and every finding line reads unknown_element QA-ACME-02 or requirement_not_citing QA-ACME-02.
- 06e2 QA-ACME-02's `element = "E-ACME-0"` (a prefix of a real element id) → contains unknown_element QA-ACME-02, and every finding line reads unknown_element QA-ACME-02 or requirement_not_citing QA-ACME-02.
- 06f CHECKS_A plus `[[exempt]]` with `requirement = "R-ACME-99"` and `reason = "x"` → exactly {unknown_requirement R-ACME-99}.
- 06g-bare: CF with the top keys only → exit 2, first line `no_verdict zero_checks`; 06g-exempts: the same plus three exempts (R-ACME-01 to 03, each with a reason) → the same.
- 06h SP plus, after its last line, a fenced block holding `#### R-ACME-04 · Fake` and `Pass/fail: x` → `qa: lint ok checks=3`.
- 06z (control) CHECKS_A unchanged → `qa: lint ok checks=3`, exit 0.

**B_f.** `C-STAGE-06.qa-lint.json`: rows 06a–06h (06b2, 06c-requirement, 06c-fourth, 06e2, 06g-bare and 06g-exempts included) and 06z, with the edits and `expect`. Mutants: zero-checks-ok (gets through at 06g-bare and 06g-exempts, rc 0); exempt-without-reason-counts (gets through at 06b2, rc 0); exempt-no-reason-not-reported (06b2: exit 1 with `uncovered_requirement R-ACME-03` and no `exempt_no_reason` line, caught); element-matched-by-prefix (gets through at 06e2, rc 0); fenced-headers-read (fails at 06h, rc 1, exp 0); exempt-ignored (fails at 06b, rc 1, exp 0); uncovered-ignored (gets through at 06a, rc 0); unknown-requirement-not-reported (caught by 06c-requirement, rc 1).

**B_o.** Python's `all([])` reads True, so a coverage test written as `all(covered(r) for r in reqs)` passes an empty check list; zero_checks exists so an empty set never passes.

**Tautology notes.** 06b and 06h keep a lint that flags every requirement from passing. 06c-fourth adds an unknown citation while R-ACME-01 stays covered, so only the citation rule can fire.

**Today.** Red: QC absent. Red-today pair: 06a.

#### C-STAGE-07 · spec_line_sha256 pins the exact Pass/fail line

Covers: R-STAGE-05 (E-STAGE-02).

**Predicate.** For each check, QC hashes the UTF-8 bytes of its requirement's `Pass/fail:` line from the first character of the label through the last character before the line break, with any CR removed, and compares the hash with `spec_line_sha256`; a mismatch gives `spec_moved <id>` and exit 1. A requirement with no `Pass/fail:` line today holds no bytes to hash, so it counts as a mismatch for every check that stores a `spec_line_sha256` (absent ≠ stored, R-STAGE-05: "a check's stored value differs from the spec's today"); a deleted line never skips the compare.

**Formal.** spec_moved(c) ⇔ c.spec_line_sha256 ≠ sha256(strip_cr(line(c.requirement))), where a requirement with no Pass/fail line has no hash, so spec_moved(c) holds for any stored value; SL1 = sha256 of the 44 bytes `Pass/fail: the order page total reads 120.00` = `ac01c94f…` (§0.2).

**Scope.** `--lint` on SP and CF variants.

**Min class.** E3 + E1.

**Violation.** A moved line not reported, a deleted line not reported, a CR or LF counted in the hash, or a clean pair reported.

**Check.**
- 07a SP's R-ACME-01 line changed to `Pass/fail: the order page total shows 120.00` (sha256 `badb541a9cc2f3d1eeddb42ee4001d85928205e03b070d3a3c463a110c6de18c`) → exactly {spec_moved QA-ACME-01}, exit 1.
- 07b the reword, a `--lint` run, then the line put back → `qa: lint ok checks=3`.
- 07c R-ACME-01's Pass/fail line alone ends in CR LF → `qa: lint ok checks=3`.
- The test function `test_c_stage_07_oracle_hashes_the_pass_fail_line`: the test's own sha256 of each of the three Pass/fail lines equals its SL1, SL2 and SL3 value in §0.2, in line order (a mismatch reads red).
- 07e QA-ACME-01's `spec_line_sha256` = SL2 → exactly {spec_moved QA-ACME-01}.
- 07f QA-ACME-01's `spec_line_sha256` = `841aaca4317de5be6c31241f7cad75abf6b3a325dbd78bd6eb8ebe2a4bd42e9a` (the line plus its LF) → exactly {spec_moved QA-ACME-01}.
- 07k SP's R-ACME-01 `Pass/fail:` line deleted (the whole line, its LF with it; the header, the `Elements:` line and the sentence stay), CHECKS_A unchanged, so QA-ACME-01 keeps its stored `spec_line_sha256` = SL1 → exit 1, first line `qa: lint fail checks=3 findings=1`, finding lines exactly {spec_moved QA-ACME-01}. No `uncovered_requirement R-ACME-01` line: that finding names a requirement "that holds a `Pass/fail:` line" with no check and no exempt (R-STAGE-04; C-STAGE-06's Formal opens "∀ R with a Pass/fail line"), and R-ACME-01 holds none after the deletion, while QA-ACME-01 still cites it, so no `unknown_requirement` or `requirement_not_citing` fires either. One finding, so `findings=1`.
- 07z (control) CHECKS_A and SP unchanged → `qa: lint ok checks=3`, exit 0.

**B_f.** `C-STAGE-07.qa-lint.json`: rows 07a–07c, 07e, 07f, 07k and 07z with the edits and `expect`. Mutants: hash-with-lf (caught by 07a, rc 1; fails at 07b, rc 1, exp 0; gets through at 07f, rc 0); hash-after-label-only (caught by 07a, rc 1; fails at 07b, rc 1, exp 0); hash-whole-block (caught by 07a, rc 1; fails at 07b, rc 1, exp 0); cr-kept (fails at 07c, rc 1, exp 0); hash-never-compared (gets through at 07e, rc 0); pf-none-skipped (the compare runs only when a Pass/fail line exists; gets through at 07k, rc 0, `qa: lint ok checks=3`).

**B_o.** `echo 'Pass/fail: …' | sha256sum` hashes the trailing newline too and gives `841aaca4…`, the most common way to fill this field by hand.

**Tautology notes.** The expected digests stand as constants computed outside QC; 07b and 07c keep a lint that reports every check as moved from passing. 07k deletes the line and leaves the stored hash alone, so the hash compare is the only road to a finding; a lint that reads "no line, nothing to compare" is the fail-open path the review found at `ceaf6f3`.

**Today.** Red: QC absent. Red-today pair: 07a. 07k also reads red on the merged build at `ceaf6f3` (`qa: lint ok checks=3`, exit 0, reproduced 2026-11-30).

#### C-STAGE-08 · Findings form a multiset with one line per fault, and the count matches the lines

Covers: R-STAGE-02, R-STAGE-04 (E-STAGE-01, E-STAGE-02).

**Predicate.** `findings=<k>` equals the number of finding lines. A repeated id gives one `duplicate_id <id>` line per repeat. The same input bytes give byte-equal stdout on every run, whatever PYTHONHASHSEED; the order of finding lines stays unpinned.

**Scope.** `--lint`.

**Min class.** E3 + E1.

**Violation.** A count that differs from the lines; repeats merged into one line; two runs on the same bytes with different stdout.

**Check.**
- 08a CHECKS_A plus one more copy of QA-ACME-01's block → finding lines exactly {duplicate_id QA-ACME-01}, first line ends `findings=1` (the `checks=` value unpinned here).
- 08b two more copies → exactly {duplicate_id QA-ACME-01, duplicate_id QA-ACME-01}, first line ends `findings=2`.
- 08c 08b's input, four runs: `-I` twice, then `-s` with PYTHONHASHSEED 0 and then 1 (`-I` ignores the seed, so only the `-s` runs set it) → all four give byte-equal stdout and the same exit code (exit 1, `findings=2`, the two `duplicate_id QA-ACME-01` lines). 08c-d: 08d's input under the same four runs (exit 1, `findings=3`, the 08d lines).
- 08d QA-ACME-01's `kind = "roughly"`, QA-ACME-02's `element = "E-ACME-01"`, QA-ACME-03 removed → first line `qa: lint fail checks=2 findings=3`, finding lines exactly {unknown_kind QA-ACME-01, requirement_not_citing QA-ACME-02, uncovered_requirement R-ACME-03}.
- 08z (control) CHECKS_A unchanged → `qa: lint ok checks=3`, exit 0.

**B_f.** `C-STAGE-08.qa-lint.json`: rows 08a–08d, 08c-d and 08z. Mutants: duplicates-in-a-set (caught by 08b, rc 1); findings-counts-distinct-names (caught by 08b, rc 1); finding-lines-in-set-order (caught by 08c and 08c-d, rc 1).

**B_o.** Iterating a Python `set` of strings follows the per-process hash seed, so a lint that prints from a set changes its report bytes between runs, and GP stores a different report for the same input hash.

**Tautology notes.** Multiset comparison catches a dropped repeat that a set comparison would miss; 08c compares bytes across two seeds rather than trusting one run.

**Today.** Red: QC absent. Red-today pair: 08a.

#### C-STAGE-09 · Both hashes come from the bytes on disk, never from a results file

Covers: R-STAGE-07 (E-STAGE-03).

**Predicate.** QC and QO compute FH = sha256(CF bytes) and CH(id) = sha256(canon(the parsed table)) themselves. A key reorder inside one check changes FH and leaves CH; a one-character change in a check changes both; QC never takes either value from a results line or header as its truth.

**Scope.** `--ring 1` after B1 (the fake driver writes RJ and EJ), and PREP after G1.

**Min class.** E3 + E1; the oracle's own hashing (§0.2) for every expected value.

**Violation.** A prepare digest that differs from the oracle's; a ring pass on a stale CH or FH; a ring refusal on an honest results file after a reorder.

**Check.**
- 09a G1 and GS, then PREP → stdout holds CH(QA-ACME-01), CH(QA-ACME-02) and CH(QA-ACME-03), first occurrences in that order.
- 09b In QA-ACME-01, move the `title` line to just after `human_only` → FH = `f59c1f164f957112031f6aa2c4bc4e46e49245a63ae9902e57a74a96051410f7`, CH(QA-ACME-01) unchanged. B1, the all-ran driver, then `QC --ring 1` → exit 0, first line `qa: ring=1 checks=3 pass=3 fail=0 blocked=0 sha=f59c1f164f95`.
- 09c The reword (§0.2), the all-ran driver, then QA-ACME-02's `check_sha256` set back to `051dd502…` → `QC --ring 1` exits 2 with first line `no_verdict check_hash QA-ACME-02`.
- 09d-ok and 09d-stale: `"Read the order total."` → `"Read the order total!"` → FH = `638a668762631931d9815785066c6cc82aa3df16620c5fc7d16db8fc828f483d`, CH(QA-ACME-01) = `772536d2537e263a892620ec5010bbd1126a7c107c1e047bbd02eda1d1ae3357`, CH(QA-ACME-02) and CH(QA-ACME-03) unchanged; 09d-ok: the all-ran driver → exit 0 with `sha=638a66876263`; 09d-stale: with QA-ACME-01's `check_sha256` set to `fd31c8b9…` → `no_verdict check_hash QA-ACME-01`.
- 09e unchanged CF, the all-ran driver, then the header's and every line's `checks_file_sha256` set to 64 zeros → `no_verdict file_hash`.
- 09f-ok and 09f-stale: QA-ACME-01's `title = "Order tötal"` (1450 bytes; FH = `a58b61e124907513269c9a4e603aa2d53c724687b0d836786b5520b115028d9b`, CH(QA-ACME-01) = `39dc295c157884fb4fdb0d16fccc0f83bbe5cf90de02468cba7bdd55fb1e9e3d`) → 09f-ok: the all-ran driver passes ring 1; 09f-stale: with QA-ACME-01's `check_sha256` = `51809b1391b8bb079821d233472b268eb344c8593e8728dab66272bfff4710df` (the `ensure_ascii=True` digest) → `no_verdict check_hash QA-ACME-01`.
- 09z (control) B1 and the all-ran driver, then `QC --ring 1` → exit 0, first line `qa: ring=1 checks=3 pass=3 fail=0 blocked=0 sha=dc5381ca0a05`.

**B_f.** `C-STAGE-09.qa-lint.json`: rows 09a, 09b, 09c, 09d-ok, 09d-stale, 09e, 09f-ok, 09f-stale and 09z with the CF edit, the results edit and `expect`. Mutants: ch-over-raw-toml-text (fails at 09a, rc 0, exp 0; fails at 09b and 09d-ok, rc 2, exp 0); ensure-ascii-true (fails at 09f-ok, rc 2, exp 0; gets through at 09f-stale, rc 0); fh-from-results-header (gets through at 09e, rc 0); ch-from-results-line (gets through at 09c and 09d-stale, rc 0).

**B_o.** `json.dumps(t, sort_keys=True)` with its default `", "` and `": "` separators gives `65798935e2074cbee43ff9d276bd717523f989ba57b29d167d427be8f109a869` for QA-ACME-01, not `fd31c8b9…`.

**Tautology notes.** Every digest here comes from the oracle's canon, and the fake driver writes from the oracle, never from QC; a QC that copies digests from RJ passes 09b but fails 09c and 09e.

**Today.** Red: QC and QO absent. Red-today pair: 09a.

### 1.3 The two check-file gates

#### C-STAGE-10 · The qa-checks gate runs lint alone, and the inspection gate refuses a same-model reader

Covers: R-STAGE-06 (E-STAGE-02).

**Predicate.** GL (§0.3) adds exactly one `qa-checks` row. Its checker field names `qa_check.py`, its model field holds null, its stored inputs list CF and SP with their sha256, and its report starts with QC's first line. A second GL on unchanged bytes resumes (skipped, no row); a CF edit makes GL write a new row. A `qa-checks-inspection` row lands only through GP's `--inspection` mode, with a reader model that shares no name with the author model and a report whose first line matches `--status`; anything else leaves no row.

**Formal.** GL ⇒ exit 0 ∧ Δ(qa-checks) = 1 ∧ row.checker = `qa_check.py` ∧ row.model = null ∧ json.loads(row.inputs) = [{path CF, sha256 FH}, {path SP, sha256 sha256(SPEC_A)}] ∧ row.report starts `qa: lint ok checks=3\n`. Inspection: Δ(qa-checks-inspection) = 1 ⇔ casefold(reader) ≠ casefold(author) ∧ neither holds as a substring of the other ∧ strip(first line of the report) = `verdict: <status>`.

**Scope.** GP runs on REPO with the stages `qa-checks` and `qa-checks-inspection` (GP stays unedited; the workflow's calls: C-STAGE-11).

**Min class.** E3 + E1 (exit, GP's answer); E4 (the rows read back from `.truth/ledger.jsonl`).

**Violation.** GL leaving no row, two rows, a checker other than `qa_check.py`, a non-null model, other inputs, or a report that does not start with the lint line; a second GL on unchanged bytes writing a row; an inspection row with a same-model reader or a mismatched first line.

**Check.**
- 10a GL → exit 0, Δ(qa-checks) = 1; the row: status pass, checker `qa_check.py`, model null, json.loads(inputs) = [{"path": "docs/qa/acme-checks.toml", "sha256": FH}, {"path": "docs/specs/acme-spec.md", "sha256": the oracle's sha256 of SPEC_A}], report starts `qa: lint ok checks=3` plus LF.
- 10b-skip a second GL with nothing changed → exit 0, answer skipped true, Δ(qa-checks) = 0. 10b-reword: the reword and GL → Δ(qa-checks) = 1, and the new row stores CF's sha256 = `ff2311dee7069bbcc327f09a80ac19abce0d11a3703dde6dbfcd22ce2e5992eb`.
- 10c QR written as the qa inspector's mode full (§0.3); the probe `GP --repo REPO --slug acme --stage qa-checks-inspection --input CF --input SP --resume-only` → exit 0, skipped false; then `GP --repo REPO --slug acme --stage qa-checks-inspection --input CF --input SP --inspection --model opus --independent-of sonnet --status pass --report-file <REPO>/docs/inspections/acme-qa-checks-inspection.md --expect-input-hash <the probe's input_hash> --expect-input-stamp <the probe's input_stamp>` → exit 0, Δ(qa-checks-inspection) = 1, row checker `inspection`, model `opus`, status pass, report = `independent_of: sonnet` LF plus QR's text.
- 10d-sonnet, 10d-Sonnet and 10d-sonnet-5: 10c's second call with `--model` set to `sonnet`, `Sonnet` and `sonnet-5` in turn → each exit 2, error starts `same_model: `, Δ(qa-checks-inspection) = 0.
- 10e 10c's second call with `--status fail` (QR still opens `verdict: pass`) → exit 2, error starts `report_unreadable: `, Δ = 0.

**B_f.** `C-STAGE-10.qa-lint.json`: rows 10a–10e with the command, the QR mode and `expect` {exit, delta, status, checker, model, inputs, report_prefix or report, error_prefix}. Mutants: lint-line-on-stderr-only (fails at 10a, rc 0, exp 0); clock-value-on-lint-line (fails at 10a, rc 0, exp 0); qc-fills-spec-line-hash-into-cf (fails at 10b-skip, rc 0, exp 0); first-line-unchecked (gets through at 10e, rc 0); inspection-report-lacks-independent-of (fails at 10c, rc 0, exp 0); inspection-row-not-written (fails at 10c, rc 0, exp 0); reworded-file-skipped (fails at 10b-reword, rc 0, exp 0); same-model-accepted (gets through at 10d-sonnet, 10d-Sonnet, 10d-sonnet-5, rc 0); stale-input-hash-stored (fails at 10b-reword, rc 0, exp 0).

**B_o.** `-- env python3 -I <S>/qa_check.py …` makes GP name the checker `env` (argv[0]'s basename, which `INTERPRETER_RE` does not match), so a wrapped call hides which checker ran.

**Tautology notes.** Expected inputs come from the oracle's own sha256 of the two files, the report prefix stays a literal. 10d-sonnet, 10d-Sonnet and 10d-sonnet-5 cover equality, case and the substring rule, so an equality-only test fails the `sonnet-5` row. 10b-skip and 10b-reword make both a GL that never resumes and one that always resumes fail.

**Today.** Red: QC absent (10a, 10b-skip, 10b-reword). 10c–10e hold at base, since GP stays unedited. Red-today pair: 10a.

#### C-STAGE-11 · The workflow runs lint as the only qa-checks checker, and a short inspection report never lands a pass

Covers: R-STAGE-06, R-STAGE-28 (E-STAGE-02, E-STAGE-10).

**Predicate.** In a W-live run with qa, the `qa-checks` relay command holds `--stage qa-checks`, exactly two `--input` pairs (`docs/qa/acme-checks.toml`, then `docs/specs/acme-spec.md`), no `--model` and no `--force`, and ends with the tokens `-- python3 -I <scripts_dir>/qa_check.py --repo <REPO> --slug acme --lint`. The `qa-checks-inspection` gate call holds `--inspection --model opus --independent-of sonnet` (inspector_model, author_model), the same two inputs, a `--report-file` that ends `docs/inspections/acme-qa-checks-inspection.md`, and the input_hash and input_stamp of the latest `--resume-only` probe of that stage. Its `--status` reads pass only when the qa inspector answered pass and QR's distinct `pair <id>` lines name every CF id. A report that misses an id never lands a pass row, and the run then stops at `qa-checks-inspection` before any build, driver or staging step.

**Formal.** status_flag = pass ⇔ answer.verdict = pass ∧ ids(CF) ⊆ {id : a QR line reads `pair <id> ok` or `pair <id> bad …`}; a pass row of stage `qa-checks-inspection` ⇒ status_flag = pass.

**Scope.** W-live runs (§0.4), the qa inspector's fake in each mode of §0.3; how PW reads QR to count the lines stays unpinned.

**Min class.** E3 + E2 (the recorded calls); E4 (rows read back).

**Violation.** A qa-checks command with `--model`, `--force`, a third input or another checker; an inspection call with other models, inputs or expect values; `--status pass` for a report that misses an id; a pass row in any mode but full; any call after the short report's gate call; QR's bytes changed by PW.

**Check.**
- 11a mode full → exactly one relay command whose `--stage` token has `qa-checks` right after it, holding the tokens of the Predicate; the qa inspector agent call ran with model `opus`.
- 11b mode full → the inspection call holds `--status pass` and the Predicate's tokens; its expect values equal the input_hash and input_stamp of the latest answered `--resume-only` relay for `qa-checks-inspection` before it; one `qa-checks-inspection` row lands (checker `inspection`, model `opus`, status pass), and the return holds entry(`staging`).
- 11c outcomes per mode:

| QR mode | Outcome |
|---|---|
| omit-pass, triple, unknown | the inspection call holds `--status fail`; Δ(qa-checks-inspection) = 0; stopped_at `qa-checks-inspection`; that entry = {row_id null, status null, skipped false, error starting `report_unreadable`}; no entry for `staging` or `mike-test`; no driver or build-read agent call and no relay holding `--build`; QR's sha256 after the run = the bytes the fake wrote |
| omit-fail, bad-02 | Δ(qa-checks-inspection) = 1 with status fail; stopped_at `qa-checks-inspection`; no `staging` entry |
| no-report | Δ(qa-checks-inspection) = 0; stopped_at `qa-checks-inspection`; that entry's row_id null and its error a non-blank string (text unpinned); no `staging` entry |

**B_f.** `C-STAGE-11.workflow.json`: rows per mode with `expect` {status_flag, delta, stopped_at, entry, staging_entry, qr_sha256}. Mutants: today's `--status ${v.verdict}` copied (omit-pass lands a pass row); pairs counted with repeats (triple passes); ids taken from the inspector's answer (with no report, the fake's full-coverage lie alone makes no-report pass); `--model` on the qa-checks relay; `--force` on it; PW rewriting QR's first line to match `--status` (omit-pass lands a fail row). All 27 mutant ids: `force-on-qa-checks`, `ids-from-answer`, `independent-of-wrong`, `inputs-reordered`, `inspection-flag-dropped`, `inspector-model-sonnet`, `inspector-model-wrong`, `lines-counted-not-ids`, `model-on-qa-checks`, `other-checker`, `pairs-counted-with-repeats`, `pw-writes-the-report`, `qr-first-line-rewritten`, `report-file-of-the-spec`, `row-checker-other`, `row-model-missing`, `second-qa-checks-relay`, `short-report-call-skipped`, `spec-input-dropped`, `staging-entry-missing`, `stale-hash`, `stale-stamp`, `status-always-pass`, `status-copied-verdict`, `status-not-pass`, `third-input`, `verdict-ignored`.

**B_o.** Today's spec-inspection step passes `--status ${v.verdict}`. Copied as written, omit-pass's `verdict: pass` with two of three ids lands a green `qa-checks-inspection` row, and staging starts on a check no reader judged.

**Tautology notes.** The fake's answer lies full coverage on every list or count key, so only a PW that counts QR's own lines gets 11c right. QR's bytes come from the fake, never from PW. The exit-2 outcome follows the OQ 3 default of §4.

**Today.** Red: PW ignores qa, so no qa-checks relay exists. Red-today pair: 11a.

### 1.4 Ring rule, same-set and build

#### C-STAGE-12 · Ring 1 refuses results for another file, id set or check, in that order

Covers: R-STAGE-08 (E-STAGE-03).

**Predicate.** `--ring 1` exits 2 with first line `no_verdict file_hash` when any results line's `checks_file_sha256` differs from FH on disk; else `no_verdict id_set` when the multiset of result ids differs from CF's ids (one missing, added or repeated); else `no_verdict check_hash <id>` for the first id in CF order whose `check_sha256` differs from CH(id) on disk. Through GS each refusal adds one fail row whose report's first line equals QC's first line.

**Formal.** fh = ∃ line: line.checks_file_sha256 ≠ FH; ix = multiset(result ids) ≠ set(CF ids); ch = ∃ line: line.check_sha256 ≠ CH(line.id). first = `no_verdict file_hash` if fh, else `no_verdict id_set` if ix, else `no_verdict check_hash <min id in CF order>` if ch.

**Scope.** Ring 1 on RJ written by the fake driver in mode all-ran after B1, then edited as one row says (exact JSON edits, written back as canon plus LF); EJ untouched. Ring 2: C-STAGE-34.

**Min class.** E3 + E1; E4 for the fail row.

**Violation.** Any other first line or exit for a row below; a two-fault row naming the later reason; a refusal through GS that leaves no fail row, or a row whose report opens with another line.

**Check.** Each row runs QC directly (exit 2 and the first line) and through GS (process exit 1, Δ(staging) = 1 with status fail, report first line = the expected line):
- 12a QA-ACME-03's line removed and every line's and the header's `checks_file_sha256` set to 64 zeros → `no_verdict file_hash`.
- 12b QA-ACME-03's line removed and QA-ACME-01's `check_sha256` set to 64 zeros → `no_verdict id_set`.
- 12c every `checks_file_sha256` (lines and header) and QA-ACME-01's `check_sha256` set to 64 zeros → `no_verdict file_hash`.
- 12d id_set alone, three rows: QA-ACME-03's line removed; a fourth line copied from QA-ACME-03's with id `QA-ACME-99`; QA-ACME-02's line repeated right after itself → each `no_verdict id_set`.
- 12e the reword in CF, then the fake driver in mode all-ran (its lines carry the new FH), then QA-ACME-02's `check_sha256` set to `051dd5020d78af5a5611640cf2935e72233e7abdb8f2b815ce6306c003620805` (the value from before the reword) → `no_verdict check_hash QA-ACME-02`.
- 12f QA-ACME-01's and QA-ACME-03's `check_sha256` set to 64 zeros → `no_verdict check_hash QA-ACME-01`.
- 12g every line's `checks_file_sha256` set to 64 zeros, the header's left at FH → `no_verdict file_hash`.
- 12z the honest RJ → exit 0, `qa: ring=1 checks=3 pass=3 fail=0 blocked=0 sha=dc5381ca0a05`.

**B_f.** `C-STAGE-12.qa-ring1.json`: rows 12a–12g and 12z, each with `edit` and `expect` {exit_direct, first_line, gs_exit, delta, status}. Mutants: check_hash tested before id_set (12b reads check_hash); ids compared as sets (12d's repeat passes); the file hash read from the header only (12g passes); CH taken from the results line; the last bad id named (12f reads QA-ACME-03).

**B_o.** `set(["QA-ACME-01", "QA-ACME-02", "QA-ACME-02", "QA-ACME-03"]) == {"QA-ACME-01", "QA-ACME-02", "QA-ACME-03"}` evaluates to True, so a set compare lets a doubled line pass, and its second copy's observed value can hide the first's.

**Tautology notes.** Each two-fault row holds exactly two faults, so only the order rule decides its reason; 12d, 12e and 12g pin each reason alone; 12z keeps a ring that refuses everything from passing.

**Today.** Red: QC absent. Red-today pair: 12a.

#### C-STAGE-13 · --same-set answers from a ledger replay alone and writes nothing

Covers: R-STAGE-09 (E-STAGE-03).

**Predicate.** `QC --repo REPO --slug acme --same-set` copies `.truth/ledger.jsonl` into a temp folder outside REPO, replays it with LG, takes the latest (highest id) `staging` row and the latest `mike-test` row of slug acme, and compares the sha256 each stores for CF's path. Equal → exit 0 and stdout exactly `same-set ok sha=<short>` LF. Different → exit 1 and exactly `same-set differ staging_row=<id> sha=<short> mike_test_row=<id> sha=<short>` LF. A missing row → exit 2 and exactly `no_row <stage>` LF (staging is checked first, so `staging` when neither row exists). A failed replay → exit 2 and a line starting `no_row`. REPO and TMPDIR stay unchanged.

**Scope.** `--same-set` on REPO after the runs a row names.

**Min class.** E3 + E1; E2 for the snapshots; the row ids from the test's own read of `.truth/ledger.jsonl`.

**Violation.** Another line or exit; the oldest row read; another slug's row read; a changed REPO snapshot (C-STAGE-01's definition); a temp folder left behind.

**Check.**
- 13a G1, PREP, P3, GM (one mike-test row, status pass) → exit 0, stdout exactly `same-set ok sha=dc5381ca0a05` LF.
- 13b 13a, then the reword, the fake driver in mode all-ran and GS (a pass row on the new CF) → exit 1, stdout exactly `same-set differ staging_row=<s> sha=ff2311dee706 mike_test_row=<m> sha=dc5381ca0a05` LF, with s and m the ids of the latest staging and mike-test rows.
- 13c G1 only → exit 2, exactly `no_row mike-test` LF; REPO with the seed only → exactly `no_row staging` LF; 13a plus a last line `not json` LF appended to `.truth/ledger.jsonl` → exit 2, stdout starts `no_row`.
- 13d for every row above: the REPO snapshot after equals the one before, and TMPDIR holds the same entries after exit.
- 13e 13a plus a `staging` row and a `mike-test` row of slug `widget`, written last by LG with `--input src/widget.txt` → stdout still exactly `same-set ok sha=dc5381ca0a05` LF.

**B_f.** `C-STAGE-13.qa-ring2.json`: rows 13a–13e with the setup and `expect` {exit, stdout or prefix, snapshot `unchanged`}. Mutants: the oldest row read (13b reads ok); the rows' input_hash compared; the slug ignored (13e); the replay run in place under REPO (13d); the temp folder left in TMPDIR (13d).

**B_o.** Comparing the two rows' `input_hash` looks natural, but a staging row hashes four inputs and a mike-test row three, so the two never match and every call reads `differ`.

**Tautology notes.** Row ids and digests come from the test's own reads and the oracle's FH. 13a and 13b differ only in the newest staging row, so a QC that always prints ok, or always differ, fails one of them.

**Today.** Red: QC absent. Red-today pair: 13a.

#### C-STAGE-14 · --build refuses each missing piece in order, with no row and no build.json

Covers: R-STAGE-10 (E-STAGE-04).

**Predicate.** `QC --build --commit <c>` exits 2 and prints a first line that begins with the first of these reasons that holds: no_check_file, no_config, bad_config, no_environment, data_not_synthetic, no_driver, no_codebase_row, codebase_not_passed, build_unreadable, build_mismatch. A build id and a commit match when they equal each other, or when one has at least 7 characters and starts the other; `build_mismatch` prints both values. A refusal adds no row of any stage, leaves BJ absent, and changes no file in the REPO snapshot other than `.truth/.gitignore`.

**Formal.** match(b, c) ⇔ b = c ∨ (len(b) ≥ 7 ∧ c.startswith(b)) ∨ (len(c) ≥ 7 ∧ b.startswith(c)).

**Scope.** B1's setup (§0.3) with one change per row; `--commit abcdef1` unless a row says otherwise.

**Min class.** E3 + E1; E2 (BJ absent, the snapshot); E4 (row counts).

**Violation.** A row that exits other than 2 or names another reason; BJ written; a row added; a match decided against the rule.

**Check.** Reason rows (one fault each):
- 14a CF deleted → `no_check_file`. 14b CFG deleted → `no_config`. 14c CFG plus a top key `extra = 1` → `bad_config`. 14d `environment = "prod"` in `[staging]` → `no_environment`. 14e `data = "real"` → `data_not_synthetic`.
- 14f `driver` set to `nonesuch`, `README`, `Fake`, `1fake`, `../adapters/fake` and `fake.md` in turn → each `no_driver` (`@OUT@/adapters` holds a `README.md`, so only the name pattern refuses `README`).
- 14g REPO built without the codebase seed (§0.2 step 4 skipped) → `no_codebase_row`. 14h after the seed, `LG --repo REPO --slug acme gate --stage codebase --checker acme-codebase --status fail --input src/widget.txt` → `codebase_not_passed`.
- 14i BR modes none, bad and blocked, plus `{"status":"ran","observed":{"build":" "}}`, `{"status":"ran","observed":{}}` and `{"status":"ran","observed":{"build":7}}` → each `build_unreadable`.
- 14j BR mode other → the first line begins `build_mismatch` and holds the tokens `1234567` and `abcdef1`.
Order rows (two faults; the earlier reason wins): 14k CF and CFG deleted → `no_check_file`; 14l 14c's key plus `environment = "prod"` → `bad_config`; 14m `environment = "prod"` and `driver = "nonesuch"` → `no_environment`; 14n `data = "real"` and `driver = "nonesuch"` → `data_not_synthetic`; 14o `driver = "nonesuch"` and no seed → `no_driver`; 14p no seed and BR none → `no_codebase_row`; 14q 14h's failed row and BR other → `codebase_not_passed`.
Match rows: 14r BR mode b with `--commit abc1234` → exit 0, first line `build ok abc1234def driver_version=a0525dcd5b68`; 14s BR ok with `--commit abcdef1234567890ab` → exit 0; 14t BR `{"status":"ran","observed":{"build":"abcdef"}}` → `build_mismatch`; 14u BR ok with `--commit abcdef2` → `build_mismatch`.
Path rows (`--build-read`; no default BR file in each): 14v BR mode ok copied to `REPO/conf/br.json` (absolute path) and `--build-read REPO/conf/br.json` added → exit 0, first line `build ok abcdef1234567890 driver_version=a0525dcd5b68`, BJ bytes = BJ_A; 14w the same copy at `@OUT@/br.json` (outside REPO) → `build_unreadable`; 14x no `--build-read` and no default BR file → `build_unreadable`.

**B_f.** `C-STAGE-14.qa-build.json`: rows 14a–14x with the edits (CF, CFG, BR, ledger), the commit, the argv words and `expect` {exit, first_line_prefix, tokens, bj_absent, delta_rows 0; 14v also bj_sha256}. Mutants: driver-tested-before-data (caught by 14n, rc 2); prefix-no-floor (gets through at 14t, rc 0); blank-build-accepted (caught by 14i-blank, rc 2; gets through at 14i-empty, rc 0); equals-only (fails at 14r and 14s, rc 2, exp 0); bj-written-before-check (caught by 14a, 14b, 14c, 14d, 14e, 14f-nonesuch, 14f-README, 14f-Fake, 14f-1fake, 14f-dotdot, 14f-fake.md, 14g, 14h, 14i-none, 14i-bad, 14i-blocked, 14i-blank, 14i-empty, 14i-int, 14j, 14k, 14l, 14m, 14n, 14o, 14p, 14q, 14t, 14u, 14w, 14x, rc 2); driver-by-exists (gets through at 14f-README and 14f-dotdot, rc 0); build-read-ignored (fails at 14v, rc 2, exp 0); outside-repo-read (gets through at 14w, rc 0); non-string-build-coerced (caught by 14i-int, rc 2); mismatch-without-values (caught by 14j, rc 2); config-tested-first (caught by 14k, rc 2); environment-before-bad-config (caught by 14l, rc 2); driver-before-environment (caught by 14m, rc 2); codebase-before-driver (caught by 14o, rc 2); build-before-codebase (caught by 14p, rc 2); mismatch-before-codebase-state (caught by 14q, rc 2); loose-prefix-match (gets through at 14u, rc 0).

**B_o.** `"abcdef1".startswith("")` returns True, so a prefix rule with no floor accepts an empty build id; `os.path.join(adapters, "../adapters/fake.md")` resolves to the real file.

**Tautology notes.** Reason rows hold one fault and order rows two; 14r and 14s keep a build that refuses everything from passing; 14v and 14x pair up, so only the flag moves the read. Row counts come from the test's own read of the ledger.

**Today.** Red: QC absent. Red-today pair: 14b.

#### C-STAGE-15 · build.json bytes and driver_version come from the script, and a same-bytes rebuild leaves the file alone

Covers: R-STAGE-11 (E-STAGE-04).

**Predicate.** B1 writes BJ = BJ_A (sorted keys, no spaces, one final LF) and prints exactly `build ok abcdef1234567890 driver_version=a0525dcd5b68` LF `timeout_s=900` LF, exit 0. driver_version = DV(the adapters folder), computed by QC and never read from BR. DV walks regular files only: no link of any kind (a file link or a folder link, live or dangling) enters the digest, and a link never makes the call raise, so the exit stays 0 or 2 (the gate rule). A call that would write the same bytes leaves BJ's bytes and modification time untouched.

**Formal.** B1 ⇒ stdout = `build ok abcdef1234567890 driver_version=a0525dcd5b68\ntimeout_s=900\n` ∧ bytes(BJ) = BJ_A; a second B1 with nothing changed ⇒ sha256(BJ) and st_mtime_ns(BJ) unchanged; BJ.driver_version = DV(`@OUT@/adapters`); DV(a) = sha256 of the sorted lines `<relpath> <sha256>` over {f under a | f is a regular file ∧ f is no link ∧ no folder on f's path below a is a link}, so a link of any kind adds no line and raises nothing.

**Scope.** `--build` with `--adapters @OUT@/adapters`; BR mode ok unless a row says otherwise.

**Min class.** E3 + E1; E2 (BJ's bytes and stat).

**Violation.** Other bytes or stdout; a driver_version other than DV; a rewrite that moves the mtime when the bytes match.

**Check.**
- 15a B1 → exit 0, stdout exactly as the Predicate says; BJ = BJ_A (241 bytes, sha256 `cda91d09b1154b201abc7e737db02a0f2c5eaaaf88963437d7bc9c32d96f77d4`), its keys in the order build_id, driver, driver_version, environment, schema, slug, url.
- 15b after a first B1 run, `os.utime` sets BJ's times to 2001-01-01 00:00:00 UTC; B1 again → exit 0, the same stdout, BJ's sha256 and st_mtime_ns unchanged.
- 15c one byte `!` appended to `@OUT@/adapters/fake.md`; B1 → first line `build ok abcdef1234567890 driver_version=24ba5664f8b6`, BJ's driver_version = `24ba5664f8b636aed5a58d5d865d03cea0f4c2694b1cd420de96e627644c39af`.
- 15d BR `{"status":"ran","observed":{"build":"abcdef1234567890","driver_version":"<64 zeros>"}}` → BJ = BJ_A.
- 15e-file a file `@OUT@/adapters/sub/x.md` = `x` plus LF → driver_version = `0863751449e0211bf140d9e07e2a8df0e4c6408f1a597a97c5e6774f2e89afec`.
- 15e-link a folder link `@OUT@/adapters/lnk` to `@OUT@/elsewhere` (which holds `y.md` = `y` plus LF) → driver_version stays `a0525dcd5b68e46265425863512214eeee830c18208a34e7ab75b141586e7c06`.
- 15e-dangling (open question 11) a file link `@OUT@/adapters/gone.md` to `@OUT@/nowhere.md` (which does not exist) → B1 exits 0, stdout exactly the Predicate's two lines, no traceback on stderr, BJ = BJ_A, driver_version `a0525dcd5b68e46265425863512214eeee830c18208a34e7ab75b141586e7c06`. A walk that opens every name raises `FileNotFoundError` and exits 1.
- 15e-filelink (open question 11) a file link `@OUT@/adapters/alias.md` to `@OUT@/elsewhere/y.md` (which exists and holds `y` plus LF) → B1 exits 0, driver_version stays `a0525dcd5b68e46265425863512214eeee830c18208a34e7ab75b141586e7c06`: the link's target bytes and the link's name add no line. A walk that opens each name hashes `y.md`'s bytes under the name `alias.md` and moves the value.

**B_f.** `C-STAGE-15.qa-build.json`: rows 15a–15d, 15e-file, 15e-link, 15e-dangling and 15e-filelink with the setup and `expect` {stdout, bj_sha256, mtime_unchanged, driver_version}. Mutants: dv-from-br (fails at 15d, rc 0, exp 0); spaced-separators (fails at 15a, rc 0, exp 0); insertion-order-keys (fails at 15a, rc 0, exp 0); rewrite-every-call (fails at 15b, rc 0, exp 0); no-lf-dv-join (fails at 15a, rc 0, exp 0); links-followed (fails at 15e-link, rc 0, exp 0); dv-ignores-adapter-bytes (fails at 15c, rc 0, exp 0); subfolders-not-walked (fails at 15e-file, rc 0, exp 0); dangling-link-crashes (every name opened, so a dangling file link raises; fails at 15e-dangling, rc 1, exp 0); file-links-hashed (a live file link read and hashed; fails at 15e-filelink, rc 0, exp 0, driver_version moves).

**B_o.** `json.dump(obj, f)` writes spaced separators and no final LF, and a plain rewrite on every call moves the mtime even when the bytes match.

**Tautology notes.** BJ_A and every DV value stand as oracle constants (§0.3). 15b sets a past mtime first, so a rewrite inside one clock tick cannot hide.

**Today.** Red: QC absent. Red-today pair: 15a. 15e-dangling also reads red on the merged build at `39faeb3` (`driver_version` walks with `os.walk` and opens every file name, so a dangling file link raises `FileNotFoundError`: a traceback and exit 1, where the gate rule allows only 0 or 2; read in `qa_check.py`). 15e-filelink reads red there too (the link's target bytes enter the digest). No other row pins a link in the adapters folder: the grep of every claim found only 03b-link-lint and 03b-link-build (a link as the check file) and 15e-link (a folder link).

#### C-STAGE-16 · The config file keeps an exact shape, with one default and no reach into the pipeline config

Covers: R-STAGE-12 (E-STAGE-04).

**Predicate.** CFG holds exactly `schema` (= `truth-qa-config/1`), `environments` (a table of named tables) and `staging`. Each environment holds exactly `url` (an `http://` or `https://` URL), `data` (a string), `profile` (a string) and `build_read` (a non-empty list of R-STAGE-03 steps with a read step `as = "build"`). `staging` holds exactly `environment`, `driver` and an optional `timeout_s` (a positive integer, default 900). Any other key, a missing required key, a value of the wrong shape, or a file that does not parse gives a first line that begins `bad_config`, exit 2, before every later refusal. Two values route elsewhere: an `environment` that names nothing reads `no_environment`, and a `driver` that fails its pattern reads `no_driver` (R-STAGE-10, R-STAGE-13). QC never reads `.truth/pipeline.toml`, and PC's output does not depend on CFG. `--config <path>` names the file QC reads in place of `.truth/qa.toml`; a named file that does not exist reads `no_config`, whatever the default path holds.

**Scope.** B1 with one edit of CFG_A per row; PC on REPO.

**Min class.** E3 + E1.

**Violation.** A bad row that builds or names another reason; a wrong default; a QC that reads the pipeline config; PC output that changes with CFG.

**Check.** bad_config rows, each → exit 2, first line begins `bad_config`, BJ absent, Δ rows 0:
- 16a a top key `extra = 1`; an environment key `region = "x"`; a staging key `retries = 1`.
- 16b `timeout_s` = `0`, `-1`, `"900"`, `1.5` and `true` in turn.
- 16c `build_read` deleted; `build_read = []`; the build_read read step's `as = "version"`.
- 16d `url = "ftp://staging.acme.example.invalid"`; `url = "staging.acme.example.invalid"`.
- 16e `schema = "truth-qa-config/2"`. 16f CFG = the text `[environments` (no parse). 16g `profile` deleted; `data = 1`. 16h `[staging]` deleted; `environment` deleted from `[staging]`.
- 16h-order a top key `extra = 1` and `environment = "prod"` in one file → first line begins `bad_config`, not `no_environment` (the shape check runs first).
Other rows:
- 16i `environment = "prod"` → first line begins `no_environment`.
- 16j `timeout_s` deleted → stdout's second line `timeout_s=900`; `timeout_s = 30` → `timeout_s=30`; the first line begins `build ok` in both.
- 16k-toml REPO plus `.truth/pipeline.toml` = the bytes of the plugin's `docs/pipeline-config.example.toml`: `python3 -I <S>/pipeline_config.py --repo REPO` with CFG present, then with CFG removed → equal exit and byte-equal stdout; 16k-notoml: the same pair with no `.truth/pipeline.toml` → equal exit and byte-equal stdout.
- 16l `.truth/pipeline.toml` = the text `not toml [` → B1 still writes BJ_A, and that file keeps its bytes.
- 16m the config path: CFG_A moved to `@REPO@/conf/stage.toml` and `.truth/qa.toml` removed, B1 with `--config @REPO@/conf/stage.toml` → exit 0, BJ = BJ_A; the same with a decoy `.truth/qa.toml` that sets `[staging] driver = "README"` → the same result; and with a valid CFG_A at `.truth/qa.toml` and `--config @REPO@/conf/none.toml` → exit 2, first line begins `no_config`, BJ absent, Δ rows 0 (the option never falls back to the default path).
- 16m-decoy-alone the decoy `.truth/qa.toml` with no other config and no `--config` → exit 2, first line begins `no_driver`, BJ absent, Δ rows 0.

**B_f.** `C-STAGE-16.qa-build.json`: rows 16a–16m with the edit and `expect`. Mutants: bool-as-int-timeout (gets through at 16b-true, rc 0); extra-keys-ignored (gets through at 16a-top, 16a-env, 16a-staging, rc 0); default-600 (fails at 16j-default, rc 0, exp 0); url-scheme-unchecked (gets through at 16d-ftp and 16d-bare, rc 0); bad-config-after-environment (caught by 16h-order, rc 2); reads-pipeline-toml (fails at 16l, rc 2, exp 0); config-flag-ignored (fails at 16m-named and 16m-decoy, rc 2, exp 0); default-path-fallback (gets through at 16m-none, rc 0); non-positive-timeout-accepted (gets through at 16b-zero and 16b-negative, rc 0); string-timeout-accepted (gets through at 16b-string, rc 0); float-timeout-accepted (gets through at 16b-float, rc 0); build-read-optional (gets through at 16c-deleted, rc 0); empty-build-read-accepted (gets through at 16c-empty, rc 0); read-name-unchecked (gets through at 16c-as, rc 0); schema-version-unchecked (gets through at 16e, rc 0); missing-key-defaulted (gets through at 16g-profile and 16h-environment, rc 0); wrong-type-accepted (gets through at 16g-data, rc 0); missing-table-defaulted (gets through at 16h-staging, rc 0); parse-error-traceback (caught by 16f, rc 1); unknown-environment-as-bad-config (caught by 16i, rc 2); timeout-ignored (fails at 16j-30, rc 0, exp 0); pc-reads-cfg (fails at 16k-toml and 16k-notoml, rc 0); rewrites-pipeline-toml (fails at 16l, rc 0, exp 0); default-path-read-despite-flag (fails at 16m-decoy, rc 2, exp 0); bj-written-before-check (caught by 16a-top, 16a-env, 16a-staging, 16b-zero, 16b-negative, 16b-string, 16b-float, 16b-true, 16c-deleted, 16c-empty, 16c-as, 16d-ftp, 16d-bare, 16e, 16g-profile, 16g-data, 16h-staging, 16h-environment, 16f, 16h-order, 16i, 16m-decoy-alone, 16m-none, rc 2).

**B_o.** `isinstance(True, int)` returns True in Python, so a type test written that way takes `timeout_s = true` as a one-second timeout.

**Tautology notes.** CFG_A builds as written (C-STAGE-15), so each one-edit row can only fail by its own rule. 16j reads the default from the printed line. In 16m the decoy and the named file differ, so a QC that ignores `--config` fails by its own rule.

**Today.** Red: QC absent. 16k holds at base (PC stays unedited and nothing reads CFG). Red-today pair: 16a-top.

#### C-STAGE-17 · No clock or random value enters build output or refusals

Covers: R-STAGE-10, R-STAGE-11 (E-STAGE-04).

**Predicate.** The same files give the same `--build` stdout, stderr and BJ bytes whatever the time, time zone or hash seed, and a second REPO at another path with the same files gives the same BJ bytes and stdout on success.

**Scope.** B1 and the refusal rows 14a, 14b, 14g and 14j of C-STAGE-14.

**Min class.** E3 + E1; E2 (BJ bytes).

**Violation.** Any byte difference between the two runs of a pair.

**Check.**
- 17a B1 four times, BJ deleted before each run and at least 1.1 s between runs: `-s` with TZ=UTC and PYTHONHASHSEED=0, `-s` with TZ=Asia/Tokyo and PYTHONHASHSEED=1, `-I` with TZ=UTC, `-I` with TZ=Asia/Tokyo → all four exit 0 with equal stdout and equal BJ bytes (= BJ_A).
- 17b-14a, 17b-14b, 17b-14g and 17b-14j (each named refusal row) run twice in one REPO: first `-I` with TZ=UTC, then 1.1 s later `-s` with TZ=Asia/Tokyo and PYTHONHASHSEED=1 → both exit 2, byte-equal stdout and stderr, stdout not empty.
- 17c a second REPO at another path, built the same way → both exit 0, and B1's stdout and BJ bytes equal the first REPO's.

**B_f.** `C-STAGE-17.qa-build.json`: rows 17a–17c with `expect` {equal true}; the refusal rows 17b also pin exit 2. Mutants: built-at-key (fails at 17a, rc 0, exp 0); local-time-on-refusal (fails at 17b-14a, 17b-14b, 17b-14g, 17b-14j, rc 2, exp 2); random-temp-name-on-stderr (fails at 17b-14a, 17b-14b, 17b-14g, 17b-14j, rc 2, exp 2); local-time-on-build-line (fails at 17a, rc 0, exp 0); repo-path-in-bj (fails at 17c, rc 0, exp 0); repo-path-on-build-line (fails at 17c, rc 0, exp 0).

**B_o.** `datetime.now().isoformat()` in a written file makes two builds of one commit differ, so BJ changes on every call and every staging row reads stale.

**Tautology notes.** The pairs differ in clock, zone and seed only, so equal bytes can only come from output that holds none of them.

**Today.** Red: QC absent. Red-today pair: 17a.

#### C-STAGE-18 · --build puts qa/ in .truth/.gitignore once and keeps every other line

Covers: R-STAGE-16 (E-STAGE-06).

**Predicate.** After a successful `--build`, `.truth/.gitignore` holds a line `qa/`. An absent file gets created as `ledger.db` LF `qa/` LF. A file without the line keeps every old line in order and gains exactly one `qa/` line (after the run adds an LF to a last line that lacks one). A file that already holds the line stays byte-identical. Nothing under `.truth/qa/` shows in `git status`.

**Scope.** B1 on the `.truth/.gitignore` states below (LG init wrote `ledger.db` LF in §0.2).

**Min class.** E3 + E2 (the file's bytes); git's own output.

**Violation.** Other bytes; a lost or reordered old line; a second `qa/` line; a path under `.truth/qa/` in git's output.

**Check.**
- 18a as built → B1 → the file = `ledger.db\nqa/\n`.
- 18b the file deleted → B1 → `ledger.db\nqa/\n`.
- 18c-lines the file = `ledger.db\n*.tmp\n` → B1 → `ledger.db\n*.tmp\nqa/\n`; 18c-no-lf the file = `ledger.db` with no final LF → B1 → `ledger.db\nqa/\n`.
- 18d-present the file = `ledger.db\nqa/\n` → B1 → byte-identical; 18d-twice: 18a's B1 run a second time → byte-identical.
- 18e after G1, `git -C REPO status --porcelain --untracked-files=all` exits 0 and prints no line that names a path under `.truth/qa/`; RJ exists; and a control read (with `.truth/.gitignore` = `ledger.db` plus LF) lists at least one `.truth/qa/` path.

**B_f.** `C-STAGE-18.qa-build.json`: rows 18a–18e with the starting bytes and `expect` {bytes or git_lines_under_qa 0}. Mutants: append-glued-to-last-line (fails at 18c-no-lf, rc 0, exp 0); line-added-every-call (fails at 18d-present and 18d-twice, rc 0, exp 0); old-lines-replaced (fails at 18a and 18c-lines, rc 0, exp 0); no-slash (fails at 18a, 18b, 18c-lines, rc 0, exp 0); created-without-ledger-line (fails at 18b, rc 0, exp 0); qa-line-missing (fails at 18e, rc 0, exp 0).

**B_o.** `open(p, "a").write("qa/\n")` on a file whose last line lacks its LF writes `ledger.dbqa/`, and git then tracks the ledger database and every evidence file.

**Tautology notes.** Expected bytes stand as literals; 18e reads git's answer, not QC's.

**Today.** Red: QC absent. Red-today pair: 18a.

### 1.5 The adapter seam

#### C-STAGE-19 · The driver name resolves to one file in one folder, found by the script's own location

Covers: R-STAGE-13 (E-STAGE-05).

**Predicate.** `--build` resolves `staging.driver` to `<adapters folder>/<driver>.md`, where the adapters folder takes the value `--adapters <dir>` when given, else the folder `adapters` beside QC's own `scripts` folder, found from QC's own file location (never the cwd, PATH or env). The name must fully match `[a-z][a-z0-9-]*` and the path must name a regular file; otherwise the first line begins `no_driver`, exit 2, and BJ stays absent. ADP holds exactly `README.md` and `openclaw.md`.

**Formal.** folder = adapters_arg if given else dirname(dirname(realpath(QC)))/`adapters`; ok ⇔ fullmatch(`[a-z][a-z0-9-]*`, driver) ∧ isfile(folder/driver + `.md`).

**Scope.** B1 with the changes below; the tree under test and a full copy of its skills tree.

**Min class.** E3 + E1; E2 (BJ and the folder listing).

**Violation.** The default folder taken from anything but QC's location; the shipped folder used in place of an `--adapters` folder that does not exist; a name that fails the pattern, or a non-file, accepted; a third file in ADP.

**Check.**
- 19a `sorted(os.listdir(<tree>/skills/pipeline/adapters))` = [`README.md`, `openclaw.md`]; both regular files with at least one byte.
- 19b CFG `@DRIVER@` = openclaw and no `--adapters` → exit 0; BJ's driver = `openclaw` and its driver_version = the oracle's DV(`<tree>/skills/pipeline/adapters`); the first line ends `driver_version=` plus the first 12 hex digits of that value.
- 19c `@DRIVER@` = fake and no `--adapters` → first line begins `no_driver` (the shipped folder holds no `fake.md`).
- 19d 19c with the cwd set to `@OUT@/decoy/scripts`, where `@OUT@/decoy/adapters/fake.md` exists, and PATH starting with `@OUT@/decoy/scripts` → still `no_driver`.
- 19e a full copy of the skills tree at `@OUT@/copy/skills` plus `@OUT@/copy/skills/pipeline/adapters/fake.md` = `fake driver` plus LF; the copy's QC with `@DRIVER@` = fake and no `--adapters` → exit 0, BJ's driver_version = DV(`@OUT@/copy/skills/pipeline/adapters`).
- 19f with `--adapters @OUT@/adapters`: `driver = "nonesuch"` → `no_driver`; a folder `@OUT@/adapters/ghost.md/` and `driver = "ghost"` → `no_driver`; `--adapters @OUT@/missing` (no such folder) with `driver = "fake"` → `no_driver`, and with `driver = "openclaw"` → `no_driver` (row 19f-missing-shipped: the shipped folder holds `openclaw.md`, so only a QC that takes the argument as the folder, never as a first try, refuses it; `fake` sits in neither folder and cannot tell the two apart). Every row: exit 2 and BJ absent.
- 19g with no `--adapters` and `driver = "README"` → `no_driver`: the shipped folder holds `README.md`, so only the name pattern refuses it. Exit 2 and BJ absent.
- 19h with `--adapters @OUT@/adapters`, `@OUT@/adapters/Fake.md` written in exact case and `driver = "Fake"` → `no_driver`: a file test passes on any disk, so only the name pattern refuses it. Exit 2 and BJ absent.

**B_f.** `C-STAGE-19.qa-adapters.json`: rows 19a–19h with cwd, PATH, CFG edit, flags and `expect`. Mutants: the default folder from the cwd (19d builds); `os.path.exists` in place of a file test (the `ghost` row builds); a default folder fixed at import from the tree's original path (19e reads the tree's folder); a third file shipped in ADP (19a); the name pattern dropped (19g and 19h build); the shipped folder used when the `--adapters` folder does not exist (19f-missing-shipped builds).

**B_o.** `os.path.join(os.getcwd(), "..", "adapters")` works when a developer runs QC from its own folder and silently picks a decoy folder anywhere else; on a disk that ignores case, a file test alone also takes `Fake` as `fake.md` (C-STAGE-14, 14f).

**Tautology notes.** DV values come from the oracle's walk of the folder. 19c and 19e differ only in where QC lives, so a default taken from anything else fails one of them.

**Today.** Red: ADP and QC absent. Red-today pair: 19a.

#### C-STAGE-20 · The contract names the shape and the forbidden acts, and no adapter output carries a verdict

Covers: R-STAGE-13 (E-STAGE-05).

**Predicate.** `ADP/README.md` names what a driver gets (`steps`, `url`, `profile`), what it returns (`id`, `status`, `observed`, `evidence`, with `ran` or `blocked` and a `reason`), and what it never does (holds or reads a `secret`, clicks a `consent` screen, returns a pass or fail field). No fenced block in either ADP file shows an output with a pass, fail or verdict field, and in `openclaw.md` every line that the R-STAGE-13 grep hits sits in prose that forbids such a field. PW names no adapter. agnostic_check scans ADP like any other folder.

**Scope.** The two ADP files; PW; agnostic_check on temp roots.

**Min class.** E3 (the shipped files and the checker's output) + E1.

**Violation.** A README missing a named token or the no-pass-or-fail sentence; a fenced output example with `"pass"`, `"fail"`, `"passed"`, `"failed"` or `verdict`; a grep hit in `openclaw.md` with no forbidding word; `openclaw` in PW; ADP skipped by agnostic_check.

**Check.**
- 20a README.md holds each of these words as a whole token: `steps`, `url`, `profile`, `id`, `status`, `observed`, `evidence`, `ran`, `blocked`, `reason`, `secret`, `consent`. It also says the driver returns no pass or fail field.
- 20b for each ADP file, every fenced block (between lines that start with three backticks) holds no match of `"(pass|fail|passed|failed)"\s*:` or `verdict` (case-insensitive), and no line `status` whose value equals `pass`, `fail`, `passed` or `failed`.
- 20c every line that `grep -n -i -E '"(pass|fail|passed|failed)"|verdict' ADP/openclaw.md` prints lies outside fenced blocks and holds `never`, `no` or `not` as a whole word (case-insensitive).
- 20d `grep -c openclaw` on PW prints `0`; neither ADP file holds a text matching `[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}` (no account).
- 20e a temp root `@OUT@/agn` holding a copy of ADP at `skills/pipeline/adapters/`, and a deny list `@OUT@/deny.txt` = `acmecorp` plus LF: agnostic_check → exit 0, `"hits": []`. With the line `see acmecorp` appended to the copy's `openclaw.md` → exit 1 and one hit whose file reads `skills/pipeline/adapters/openclaw.md`.

**B_f.** `C-STAGE-20.qa-adapters.json`: rows 20a–20e with `expect`, plus planted variants: a fenced `{"id": "QA-X-01", "status": "pass"}` in README (20b reads it); `"verdict": "ok"` in prose with no forbidding word (20c); the word `openclaw` in a PW prompt (20d); the README sentence `It returns no pass or fail field.` changed to `It returns the answer.` (20a reads it). Mutants: `adapters` added to agnostic_check's skip set in a copied tree (20e's planted line passes).

**B_o.** An adapter page that shows `{"status": "pass"}` as its sample answer teaches every driver to hand QC a verdict, which C-STAGE-21 then refuses on every run.

**Tautology notes.** The tokens and patterns come as literals from R-STAGE-13 and R-STAGE-14. 20e plants a word, so a checker that skips the folder fails it. 20d holds at base; 20a reads red at base.

**Today.** Red: ADP absent (20a–20c, 20e). 20d holds at base. Red-today pair: 20a.

### 1.6 Ring 1

#### C-STAGE-21 · Ring 1 refuses a driver answer that holds a verdict, lacks a header, or comes from another build or driver

Covers: R-STAGE-14 (E-STAGE-05, E-STAGE-03).

**Predicate.** `--ring 1` exits 2 with an exact first line for each fault: any results line whose `status` falls outside `ran` and `blocked`, a `pass` or `fail` key on a line, or a `verdict` key anywhere → `no_verdict driver_verdict`; RJ missing, unparseable, or with no `header` → `no_verdict no_header`; header build_id ≠ BJ's → `no_verdict build_mismatch`; header driver_version ≠ BJ's, or absent → `no_verdict driver_version`; a `blocked` line with no reason or a blank one → `no_verdict bad_results`. Through GS, a refusal with RJ and EJ on disk adds one fail row whose report opens with the same line.

**Scope.** B1, then the fake driver in the mode named (§0.3), then QC `--ring 1` directly, and GS where RJ and EJ exist.

**Min class.** E3 + E1; E4 for the rows.

**Violation.** Exit 0 or 1 for any row below; another first line; a refusal through GS that leaves no fail row.

**Check.** Each row: exit 2 and the exact first line.
- 21a modes verdict-key-1, -2, -3 and -4; and all-ran edited so QA-ACME-01's status reads `fail`, `passed`, `failed` and `skipped` in turn; and all-ran with QA-ACME-03's observed gaining `"verdict": "pass"` → each `no_verdict driver_verdict`.
- 21b modes no-header and bad-json; RJ deleted with EJ left; RJ = `[]` plus LF → each `no_verdict no_header`.
- 21c mode stale-header → `no_verdict build_mismatch`.
- 21d modes wrong-dv and no-dv → each `no_verdict driver_version`.
- 21e mode blocked-no-reason; blocked-02 with reason `""`; blocked-02 with reason `"   "` → each `no_verdict bad_results`.
- 21f G1; one byte `!` appended to `@OUT@/adapters/fake.md`; B1; mode killed → `no_verdict no_header`. The same with mode killed-disobedient → `no_verdict driver_version`.
- 21g through GS, every row of 21a, 21c, 21d, 21e and the no-header and bad-json rows → process exit 1, Δ(staging) = 1, status fail, report first line = the row's line.
- 21z mode all-ran → exit 0 (the control).

**B_f.** `C-STAGE-21.qa-ring1.json`: rows 21a–21g and 21z with mode, edit and `expect` {exit, first_line, gs_delta, gs_status}. Mutants: only `pass` and `fail` statuses refused (`passed`, `skipped` read as ran); `verdict` looked up at the top level only (the header and observed rows pass); driver_version compared only when present (no-dv passes); the reason tested for presence only (blank reasons pass); a missing RJ read as zero results.

**B_o.** A helpful driver agent writes `"status": "passed"`; a ring that maps every status it does not know to `ran` then applies `expect` and greens the row on the agent's word.

**Tautology notes.** Each row holds one fault on an otherwise honest file built by the oracle; 21z keeps a ring that refuses everything from passing. The order among these refusals stays unpinned, so no row holds two.

**Today.** Red: QC absent. Red-today pair: 21a.

#### C-STAGE-22 · Ring 1 applies each check's own expect from the check file

Covers: R-STAGE-15 (E-STAGE-05, E-STAGE-01).

**Predicate.** For each `ran` line, v = observed[expect.read] with `expect` taken from CF, never from the results file. equals: v holds a string equal to value. contains: value occurs in v. matches: `re.search(value, v)` finds a match. visible: v holds a non-blank string. absent: v equals null. count: v holds a string of ASCII digits and int(v) = int(value). A null or missing v fails every kind but absent. A failing check prints `expect_failed <id>` and the run exits 1.

**Scope.** B1, then the fake driver in mode all-ran with QA-ACME-01's observed `total` and readback set as a row says (readback = `Order total: ` plus v plus LF when v holds a string, `Not found` plus LF when v equals null; line hashes, EJ and the header honest for those bytes); CF edits change only QA-ACME-01's `expect`, and the driver then writes the new FH and CH.

**Min class.** E3 + E1.

**Violation.** A row's exit or finding other than stated; a traceback in place of the finding line on any value a check can observe.

**Check.** "pass" = exit 0; "fail" = exit 1 with finding lines exactly {`expect_failed QA-ACME-01`} and first line `qa: ring=1 checks=3 pass=2 fail=1 blocked=0 sha=<short(FH on disk)>`.

| Kind and value | v that passes | v that fails |
|---|---|---|
| equals `120.00` | `120.00` | `120.0`, `120.00 `, null, key missing |
| contains `20.0` | `120.00` | `12.00`, null |
| matches `20\.0` | `120.00` | `12000`, null |
| matches `^20` | `20.5` | `120.00` |
| visible | `120.00` | `""`, `"   "`, null |
| absent | null | `120.00`, `""` |
| count `3` | `3`, `03` | `3 items`, `+3`, ` 3`, `0_3`, `4`, null, `²` (U+00B2), `٣` (U+0663) |

- 22a every cell of the table as one row.
- 22b observed = {`status`: `120.00`} for QA-ACME-01 (the right value under another check's read name) → fail.
- 22c CF's QA-ACME-01 expect value set to `119.00`, the driver honest (120.00) → fail.
- 22d mode one-expect-fail (observed 119.00, CF unchanged) → fail; the same file plus `"expect": {"kind": "equals", "read": "total", "value": "119.00"}` on that line → exit 1, finding lines exactly {`expect_failed QA-ACME-01`}, first line as in 22d-1.
- 22e mode paid-in-full → exit 0 under CF's `contains Paid`; CF's QA-ACME-02 expect changed to `{kind = "equals", read = "status", value = "Paid"}` with the same driver mode → exit 1, finding lines exactly {`expect_failed QA-ACME-02`}.

**B_f.** `C-STAGE-22.qa-ring1.json`: one row per table cell plus 22b–22e. Mutants: `re.fullmatch` for matches (`20\.0` on `120.00` fails); `int(v) == int(value)` with no digit test (`+3`, ` 3`, `0_3`, `٣` pass; `²` raises, so QC prints a traceback, exits 1 and prints no ring line); a `v.isdigit()` guard before `int(v)` (`²` raises as above, `٣` passes); a `v.isdecimal()` guard before `int(v)` (`٣` passes); `bool(v)` for visible (`"   "` passes); `not v` for absent (`""` passes); expect read from the results line (22d's second row passes); the read name ignored (22b passes).

**B_o.** Python's `int()` takes `" 3"`, `"+3"` and `"0_3"` as 3, so a count test built on it alone counts a label the page never showed as a number. `str.isdigit()` is true for `²` (U+00B2), which `int()` then rejects with a `ValueError`: a QC that guards with it dies on a page label instead of printing `expect_failed`. `str.isdecimal()` and `int()` both take the Arabic-Indic `٣` (U+0663) as 3, though it holds no ASCII digit.

**Tautology notes.** Each row changes one value; readbacks hold v, so `observed_missing` stays silent and the finding comes from the kind rule alone. Digits outside ASCII fail by the Predicate's own words ("ASCII digits"); the spec's "decimal digits" leaves the wide ones open, so that half takes open question 10's default, while the crash half (`²`) holds under any reading, since R-STAGE-15 makes a failing expectation a finding and never a traceback.

**Today.** Red: QC absent. Red-today pair: 22a.

#### C-STAGE-23 · Evidence faults become findings, and the counts add up

Covers: R-STAGE-17 (E-STAGE-06).

**Predicate.** Ring 1 prints one finding line per fault: `no_evidence <id>` (no screenshot or no read-back listed, or no such file), `evidence_hash <id>` (a stored sha256 differs from the file), `evidence_not_in_manifest <id>` (a file listed on a line but not in EJ, or the reverse), `observed_missing <id>` (a non-null observed value that fails to appear as a substring of the read-back text), `blocked <id>` and `expect_failed <id>`. It exits 0 only with no finding. In `qa: ring=1 checks=<n> pass=<p> fail=<f> blocked=<b> sha=<short>`, p counts checks with no finding, f counts checks with any finding other than `blocked`, b counts blocked checks, and p + f + b = n.

**Scope.** B1, then the fake driver in the mode named, edits as a row says, then QC `--ring 1`.

**Min class.** E3 + E1.

**Violation.** A missing or extra finding for a row; exit 0 with any finding; counts that break the sum or the definitions.

**Check.** Every row: exit 1 unless it says otherwise; no finding line names a check the row leaves untouched.
- 23a `RUN(1)/QA-ACME-01.png` deleted → finding lines contain `no_evidence QA-ACME-01`; first line `qa: ring=1 checks=3 pass=2 fail=1 blocked=0 sha=dc5381ca0a05`.
- 23b `RUN(1)/QA-ACME-01.txt` rewritten as `Order total: 999` plus LF → contain `observed_missing QA-ACME-01` and `evidence_hash QA-ACME-01`; pass=2 fail=1.
- 23c mode liar → exactly {`observed_missing QA-ACME-02`}; pass=2 fail=1.
- 23d mode blocked-02 → exactly {`blocked QA-ACME-02`}; first line `qa: ring=1 checks=3 pass=2 fail=0 blocked=1 sha=dc5381ca0a05`.
- 23e EJ gains an entry for a real file `RUN(1)/extra.png` with id QA-ACME-01 (no line lists it) → contains `evidence_not_in_manifest QA-ACME-01`; separately, EJ loses QA-ACME-03's read-back entry (the file and the line stay) → contains `evidence_not_in_manifest QA-ACME-03`.
- 23f QA-ACME-03's line drops its read-back entry and EJ drops it too (the file stays) → contains `no_evidence QA-ACME-03`.
- 23g blocked-02 plus QA-ACME-01's observed and read-back at `119.00` → exactly {`blocked QA-ACME-02`, `expect_failed QA-ACME-01`}; pass=1 fail=1 blocked=1.
- 23h CF = CHECKS_12 (spec lines filled), mode all-ran → exit 0, first line `qa: ring=1 checks=12 pass=12 fail=0 blocked=0 sha=` plus short(the oracle's sha256 of those bytes).
- 23i for every row of this claim and of C-STAGE-22: p + f + b = n; f = the count of distinct ids on non-`blocked` finding lines; b = the count of distinct ids on `blocked` lines.

**B_f.** `C-STAGE-23.qa-ring1.json`: rows 23a–23h with mode, edits and `expect` {exit, findings_exact or findings_contain, first_line}. Mutants: no_evidence tested on the listing only (23a passes); observed_missing skipped when the hashes agree (23c passes); the manifest compared one way only (23e's extra entry passes); blocked counted in fail (23d reads fail=1); pass = n minus the number of finding lines (23b reads pass=1).

**B_o.** A count of finding lines in place of failing checks reads `pass=1` for 23b, where one check holds two findings, and the first line then claims a check failed that passed.

**Tautology notes.** Expected values come from the edits, never from QC. One-fault rows pin each finding; 23g pins the count rules with two kinds at once. A blocked line that also holds another fault stays unpinned, since R-STAGE-17 would count it twice.

**Today.** Red: QC absent. Red-today pair: 23a.

#### C-STAGE-24 · A recorded false positive blocks a plain staging rerun until the check or the driver changes

Covers: R-STAGE-21, R-STAGE-26 (E-STAGE-10, E-STAGE-09).

**Predicate.** Ring 1 reads MT (when present), takes the latest line per id, and for a line whose finding reads `false_positive`, whose `checks_file_sha256` = FH now and whose `driver_version` = BJ's, exits 2 with first line `no_verdict false_positive_unaddressed <id>` before it reads any result. A changed CF or a changed driver_version clears it; a later pick line for that id supersedes it; a new build alone does not.

**Formal.** latest(id) = the last MT line with that id; block ⇔ ∃ id: latest(id).finding = `false_positive` ∧ latest(id).checks_file_sha256 = FH ∧ latest(id).driver_version = BJ.driver_version.

**Scope.** FP = G1, PREP, PICK(QA-ACME-01, pass), PICK(QA-ACME-02, fail) with `--note 'wrong status'`, PICK(QA-ACME-03, pass); then the fake driver in mode all-ran unless a row says otherwise.

**Min class.** E3 + E1; E4 for the GS row.

**Violation.** Any row's outcome other than stated; a block line naming a build.

**Check.**
- 24a FP, then QC `--ring 1` → exit 2, stdout's first line exactly `no_verdict false_positive_unaddressed QA-ACME-02`; GS → process exit 1, Δ(staging) = 1, status fail, report first line the same.
- 24b FP with RJ deleted, and FP with RJ = `not json` → each the same first line (the rule comes before any result read).
- 24c FP, the reword, the fake driver all-ran → exit 0, first line `qa: ring=1 checks=3 pass=3 fail=0 blocked=0 sha=ff2311dee706`.
- 24d FP, one byte `!` appended to `@OUT@/adapters/fake.md`, B1, the fake driver all-ran → exit 0, first line `qa: ring=1 checks=3 pass=3 fail=0 blocked=0 sha=dc5381ca0a05`.
- 24e FP (G1's files kept, no new driver run), PREP, PICK(QA-ACME-02, pass) → QC `--ring 1` exits 0.
- 24f G1, PREP, PICK(QA-ACME-02, fail) and then PICK(QA-ACME-01, fail), each with a note → first line `no_verdict false_positive_unaddressed QA-ACME-01`.
- 24g FP, BR `{"status":"ran","observed":{"build":"abcdef9999"}}`, `--build --commit abcdef9`, the fake driver all-ran → still `no_verdict false_positive_unaddressed QA-ACME-02`.

**B_f.** `C-STAGE-24.qa-ring1.json`: rows 24a–24g with steps and `expect`. Mutants: the rule checked after the run reads the results (24b reads no_header); the first MT line per id (24e still blocks); build_id in the key (24g clears); the id taken in MT order (24f names QA-ACME-02); the rule keyed on FH alone (24d still blocks).

**B_o.** "Redeploy and rerun" serves as the natural fix for a flaky check; keyed on the build, the rule lets the same wrong check on the same driver green again with no one touching either.

**Tautology notes.** MT lines come from QO through real picks, so the pinned keys match the ones QO writes; the expected ids come from the steps. 24f records 02 first, so only CF order names 01.

**Today.** Red: QC and QO absent. Red-today pair: 24a.

#### C-STAGE-25 · Each run adds a row and a manifest, and ring 1 reads only listed files inside the repo

Covers: R-STAGE-16 (E-STAGE-06).

**Predicate.** A second staging run writes a new row whose stored EJ sha256 equals the new manifest's, while the old row's line stays byte for byte. Ring 1 reads only files that the lines and EJ list, never by folder listing. An evidence path that starts absolute or leads outside `--repo` counts as no file, and a kind other than `screenshot` or `readback` counts as not listed.

**Scope.** G1, then the changes below, then QC `--ring 1` or GS.

**Min class.** E3 + E1; E4 (the ledger read back).

**Violation.** A rerun that rewrites an old line or stores the old EJ hash; a stray unlisted file that changes stdout; an absolute or escaping path or an unknown kind that counts as evidence.

**Check.**
- 25a G1, the fake driver all-ran again (RUN(2)), GS → Δ(staging) = 1, status pass; the new row's input for `.truth/qa/acme/staging/evidence.json` = sha256 of EJ now, which differs from G1's row; G1's `.truth/ledger.jsonl` bytes form a prefix of the new file.
- 25b G1's files plus unlisted `RUN(1)/QA-ACME-01-old.png` and `RUN(1)/notes.txt` → exit 0 and stdout byte-equal to the run without them.
- 25c QA-ACME-01's screenshot path, in its line and in EJ, set to the absolute path of the same file (sha256 unchanged) → exit 1, finding lines contain `no_evidence QA-ACME-01`. The same with the path `../outside.png`, where `@REPO@/../outside.png` holds the png's bytes → contain `no_evidence QA-ACME-01`.
- 25d QA-ACME-01's screenshot kind set to `photo` in its line and in EJ → contains `no_evidence QA-ACME-01`.

**B_f.** `C-STAGE-25.qa-ring1.json`: rows 25a–25d with `expect`. Mutants: evidence found by globbing the run folder (25b changes stdout); `os.path.join(repo, path)` with no containment test (25c passes); any kind accepted (25d passes); the ledger rewritten in place (25a's prefix test).

**B_o.** `os.path.join("/r", "/etc/hosts")` returns `/etc/hosts`, so a joined path with no containment test reads any file on the machine as evidence.

**Tautology notes.** Hashes come from the oracle over the bytes on disk. 25c keeps every hash right, so only the path rule can refuse.

**Today.** Red: QC absent. Red-today pair: 25a.

#### C-STAGE-26 · --verify-evidence re-hashes the manifest's files and writes nothing

Covers: R-STAGE-19 (E-STAGE-07).

**Predicate.** `QC --repo REPO --slug acme --verify-evidence` exits 0 with stdout exactly `evidence ok files=<n>` LF when every file EJ lists exists with its stored sha256; exits 1 with one stdout line per fault (`evidence_hash <id>` or `no_evidence <id>`) otherwise; exits 2 when EJ misses, fails to parse, or lists no file. It creates, changes and removes no file.

**Scope.** B1, then the fake driver in mode all-ran, then the change a row names.

**Min class.** E3 + E1; E2 (the snapshot).

**Violation.** Another exit or line; `evidence ok` with a fault or with zero files; any file touched.

**Check.**
- 26a no change → exit 0, stdout exactly `evidence ok files=6` LF.
- 26b `RUN(1)/QA-ACME-02.png` deleted → exit 1, stdout lines exactly [`no_evidence QA-ACME-02`].
- 26c `RUN(1)/QA-ACME-03.txt` rewritten as `Item count: 4` plus LF (same length) → exit 1, exactly [`evidence_hash QA-ACME-03`]; 26b and 26c together → exit 1, exactly {`no_evidence QA-ACME-02`, `evidence_hash QA-ACME-03`}.
- 26d EJ deleted; EJ = `not json`; EJ with `"files":[]` → each exit 2 and stdout not starting `evidence ok`.
- 26e every row: the REPO snapshot (bytes and modification times of every file, and the name list) equals the one before.

**B_f.** `C-STAGE-26.qa-ring1.json`: rows 26a–26e. Mutants: a size test in place of a hash (26c passes); `evidence ok files=0` for an empty list (26d); a cache file written under D (26e); one line per file rather than per fault (26c's pair).

**B_o.** A size-and-name test reads a read-back changed from `3` to `4` as unchanged, so a resumed staging row would skip the driver on edited evidence.

**Tautology notes.** 26c keeps the length, so only a hash catches it; file counts come from the oracle's EJ.

**Today.** Red: QC absent. Red-today pair: 26a.

#### C-STAGE-27 · --prune keeps the newest run per build and every folder the manifest points into

Covers: R-STAGE-18 (E-STAGE-06).

**Predicate.** `QC --repo REPO --slug acme --prune` reads `run.json` in each `RUN(n)`, removes every run folder except the highest n (compared as numbers) per build id and every folder that an EJ path points into, keeps a folder with no readable `run.json` (a missing file, bytes that do not parse as JSON, an empty file, JSON that is not an object, an object with no `build_id` key, or an object whose `build_id` is not a non-blank string (a number, `true`, `false`, `null`, an array, an object, or a string that is empty or only spaces): each gives no build id, so no two such folders count as one build and none of them raises), touches nothing else, writes no row, and prints exactly `prune removed=<k> kept=<m>` LF with exit 0.

**Scope.** PR3 = B1, the fake driver all-ran twice (RUN(1) and RUN(2), build `abcdef1234567890`, EJ pointing into RUN(2)), then the test writes `RUN(3)/run.json` = `{"build_id":"1234567"}` plus LF and `RUN(3)/QA-ACME-01.png`.

**Min class.** E3 + E1; E2 (folder listing and hashes).

**Violation.** Another line; a wrong folder removed or kept; any change outside the removed folders; a row written.

**Check.**
- 27a PR3 → stdout exactly `prune removed=1 kept=2` LF; RUN(1) gone; RUN(2) and RUN(3) byte-equal to before.
- 27b a second call → exactly `prune removed=0 kept=2` LF.
- 27c PR3 with EJ's paths rewritten into RUN(1) (files copied there first) → exactly `prune removed=0 kept=3` LF.
- 27d folders `run-3` (build `1234567`, EJ pointing into it), `run-9` and `run-10` (both build `abcdef1234567890`) → exactly `prune removed=1 kept=2` LF; `run-10` stays, `run-9` goes.
- 27e PR3 plus `RUN(4)` holding one png and no `run.json` → exactly `prune removed=1 kept=3` LF; RUN(4) stays.
- 27e-bad PR3 plus `RUN(4)` holding one png and a `run.json` whose bytes are `not json` LF (they do not parse as JSON) → exactly `prune removed=1 kept=3` LF; RUN(4) stays, with exit 0. A prune that raises on the unreadable file reads red (a traceback, exit 1, no line, nothing removed) as does one that removes the folder (open question 8).
- 27e-list, 27e-empty, 27e-nokey (open question 8): PR3 plus `RUN(4)` holding one png and a `run.json` of `[]` LF (27e-list) or of no bytes (27e-empty) → each exactly `prune removed=1 kept=3` LF; RUN(4) stays, exit 0, nothing outside the removed folder changes and the ledger keeps its bytes. 27e-nokey: PR3 plus `RUN(4)` and `RUN(5)`, each holding one png and a `run.json` of `{}` LF → exactly `prune removed=1 kept=4` LF; both folders stay (two folders with no build id make no one build, so the older of them is not "superseded").
- 27e-num, 27e-bool, 27e-blank (open question 8; the setup of 27e-nokey, `RUN(4)` and `RUN(5)` each holding one png, differing in the `run.json` bytes): 27e-num both `{"build_id":7}` LF; 27e-bool `RUN(4)` = `{"build_id":true}` LF and `RUN(5)` = `{"build_id":1}` LF (Python reads `True == 1`, so a map keyed on the raw value groups them); 27e-blank in two sub-cases, (i) both `{"build_id":""}` LF and (ii) both `{"build_id":"  "}` LF (two spaces). Each → exactly `prune removed=1 kept=4` LF; both folders stay (a value that is no non-blank string gives no build id, so the older folder is not "superseded"), exit 0, nothing outside the removed folder changes.
- 27e-arr, 27e-obj (open question 8): PR3 plus `RUN(4)` holding one png and a `run.json` of `{"build_id":["abcdef1234567890"]}` LF (27e-arr) or of `{"build_id":{}}` LF (27e-obj) → each exactly `prune removed=1 kept=3` LF; RUN(4) stays, exit 0, no traceback on stderr, nothing outside the removed folder changes. A prune that uses the raw value as a key raises `TypeError` (unhashable), prints no line and exits 1.
- 27e-null (a control, green today): PR3 plus `RUN(4)` holding one png and a `run.json` of `{"build_id":null}` LF → exactly `prune removed=1 kept=3` LF; RUN(4) stays, exit 0.
- 27f every row: the gate row count, and the sha256 of RJ, EJ, BJ, CF, MT (when present) and a stray `D/notes/x.txt`, equal their values before.

**B_f.** `C-STAGE-27.qa-ring1.json`: rows 27a–27f, 27e-bad, 27e-list, 27e-empty, 27e-nokey, 27e-num, 27e-arr, 27e-obj, 27e-bool, 27e-null and 27e-blank (two sub-cases). Mutants: folders sorted as text (27d keeps `run-9`); EJ's folders not protected (27c removes RUN(1)); a folder with no `run.json` removed (27e); a prune that crashes on the missing file (27e); a folder with an unparsable `run.json` removed (27e-bad); a prune that crashes on the unparsable file (27e-bad); a folder whose `run.json` is `[]` removed, or a prune that raises on it (a list has no `build_id`; 27e-list); a folder whose `run.json` has no bytes removed (27e-empty); folders with no `build_id` grouped as one build, so RUN(4) goes and RUN(5) stays, or a prune that raises `KeyError` on them (27e-nokey); nonstr-build-id-grouped (a map keyed on the raw `build_id`, so two numbers `7`, or `true` and `1`, count as one build and the older folder goes; fails at 27e-num and 27e-bool, `removed=2 kept=3`); nonstr-build-id-raises (an array or an object used as a key raises `TypeError`; fails at 27e-arr and 27e-obj, a traceback, exit 1, no line); blank-build-id-grouped (a build id of `""` or only spaces read as a build, so two such folders count as one; fails at 27e-blank, `removed=2 kept=3`); prune deleting `D/notes/` (27f).

**B_o.** `sorted(os.listdir(...))` puts `run-10` before `run-9`, so "the last folder" names the older run and prune deletes the newest evidence.

**Tautology notes.** Folder names, builds and expected counts come from the setup alone.

**Today.** Red: QC absent. Red-today pair: 27a. On the merged build at `39faeb3` (reproduced 2026-11-30 on scratch folders) 27e-num, 27e-bool and 27e-blank (both sub-cases) read red (the older of the two folders goes; `removed=2 kept=3` through PR3's own removal), and 27e-arr and 27e-obj read red (`TypeError: ... unhashable type`, exit 1, no line); 27e-null holds at that build (`None` already protects the folder), so it carries no red-today weight.

### 1.7 The owner tools

Setups used from here on, beside §0.3's:
- B2 = `QC --repo REPO --slug acme --build --commit 1234567 --adapters @OUT@/adapters` with BR mode other; BJ's build_id becomes `1234567`.
- HPR = `LG --repo REPO --slug acme gate --stage staging --checker qa_check.py --status pass --input CF --input BJ --input RJ --input EJ`, a pass row written by hand over the files on disk. HP(m) = B1, the fake driver in mode m, then HPR: a pass row over files ring 1 would fail.
- FP = the setup of C-STAGE-24: G1, PREP, PICK(QA-ACME-01, pass), PICK(QA-ACME-02, fail) with `--note 'wrong status'`, PICK(QA-ACME-03, pass).
- HL(id, answer, note, finding) = one line the test appends to MT by hand: `json.dumps(d, sort_keys=True, separators=(",",":"))` plus LF, where d = {answer, build_id `abcdef1234567890`, check_sha256 CH(id), checks_file_sha256 FH, driver_version DV(`@OUT@/adapters`), finding, id, list_sha256 LH (64 zeros when the setup runs no PREP; ring 2 never reads it), note, session `s1`}.
- QO's no-write snapshot = the snapshot of C-STAGE-01, plus the cwd's file list, plus the st_mtime_ns of MT and of `.truth/ledger.jsonl` (each when present).

#### C-STAGE-28 · prepare refuses with one reason line, in the spec's order, and writes nothing

Covers: R-STAGE-22 (E-STAGE-08).

**Predicate.** PREP tests, in this order: `no_row` (no `staging` row for slug acme), `failed` (the latest such row has status fail), `stale` (one of that row's four stored input hashes differs from the file on disk now, a missing file counting as different, or BJ's build_id differs from RJ's header build_id) and `not_all_pass` (a line of RJ carries a status other than `ran`, or a line holds a finding ring 1 would print from the bytes of CF, BJ, RJ and EJ; prepare never re-hashes each evidence file). For the first that holds, it exits 2, prints exactly `staging_not_green <why>` plus LF on stdout and nothing on stderr. In every case, refusal or not, it leaves QO's no-write snapshot unchanged.

**Formal.** why = first(w ∈ [no_row, failed, stale, not_all_pass] | holds(w)); why defined ⇒ exit 2 ∧ stdout = `staging_not_green ` + why + LF ∧ stderr = ""; why undefined ⇒ exit 0; every run: snap_after = snap_before.

**Scope.** PREP on REPO after the steps a row names. The latest row = the `staging` row for slug acme with the largest row_id; rows of another slug never count.

**Min class.** E3 + E1; E2 for the snapshot; E4 for the row count.

**Violation.** Another reason, a second stdout line, a stderr byte, an exit other than 2 on a refusal row or other than 0 on a clear row, or any snapshot change.

**Check.**
- 28a fresh REPO → `staging_not_green no_row`. Separately, only `LG --repo REPO --slug widget gate --stage staging --checker qa_check.py --status pass --input CF` → `staging_not_green no_row`.
- 28b B1, the fake driver one-expect-fail, GS (a fail row) → `staging_not_green failed`.
- 28c G1, then the reword → `staging_not_green stale`; G1, then B2 → `stale`; G1, then EJ deleted → `stale`; G1, then one byte appended to RJ → `stale`.
- 28d HP(stale-header): the four stored hashes match the disk and only the build ids differ → `staging_not_green stale`.
- 28e HP(blocked-02) → `staging_not_green not_all_pass`; HP(one-expect-fail) → `not_all_pass`.
- 28f order: 28b, then the reword → `failed`; HP(blocked-02), then the reword → `stale`.
- 28g latest row: G1, then the fake driver one-expect-fail and GS → `failed`; 28b, then the fake driver all-ran and GS → exit 0; G1, then `LG --repo REPO --slug widget gate --stage staging --checker qa_check.py --status fail --input CF` → exit 0.
- 28h G1, PREP, then `RUN(1)/QA-ACME-01.png` rewritten in place as `x` plus LF, PREP again → both exit 0 with byte-equal stdout (prepare re-hashes EJ, not each file).
- 28i every row above: QO's no-write snapshot unchanged across the PREP call, so Δ(staging) = 0.

**B_f.** `C-STAGE-28.qa-owner.json`: rows 28a–28i with steps and `expect` {exit, stdout, stderr ""}. Mutants: the first staging row taken as the latest (28g's first case exits 0); the stale test on CF alone (28c's B2, EJ and RJ cases exit 0); the build-id test skipped (28d exits 0); not_all_pass reading line status only (HP(one-expect-fail) exits 0); the reason printed on stderr; the widget row counted (28a's second case exits 0); stale tested before failed (28f's first case exits 2 with `staging_not_green stale`); not_all_pass tested before stale (28f's second case exits 2 with `staging_not_green not_all_pass`); prepare re-hashes each evidence file (28h's second PREP exits 2 with `staging_not_green stale`); prepare writes a ledger row (28i: Δ(staging) is 1, not 0, and `.truth/ledger.jsonl` changes); prepare creates MT (28i: `.truth/qa/acme/mike-test.jsonl` appears).

**B_o.** A prepare that trusts the row's status alone opens the owner test on a row whose inputs moved since, so the owner clicks through a check file or a build that staging never ran.

**Tautology notes.** Row states come from GS runs and LG calls in the setup, never from QO. HP rows prove that the content test reads RJ itself, not the row status. 28h pins the spec's EJ-only rule: ring 1 would print `evidence_hash` there, prepare must not; whether prepare reads read-back text stays unpinned, so no row edits a `.txt` file.

**Today.** Red: QO absent. Red-today pair: 28a.

#### C-STAGE-29 · The ready list holds the check file's words in file order and nothing of staging

Covers: R-STAGE-22 (E-STAGE-08).

**Predicate.** After a green staging, PREP exits 0 and prints the list. Stdout ends in LF; let s = stdout minus that LF, P = s up to and including its last LF, and L = the rest of s. Then L = `list_sha256 ` + sha256(P) in lower-case hex. P holds, per check in CF order, one span with its id, its CH, exactly one `https://` link (the url plus the path of the check's first `open` step), its plain steps in order, each numbered, its expect_text, and its human_only note when not blank; after the last span, every exempt's requirement and reason. P holds no staging value: no `png`, `observed` or `run-`, no count (`checks=`, `pass=`, `fail=`, `blocked=`) and no observed text. Its bytes depend on CF and CFG alone.

**Formal.** markers(c) = {id(c), CH(c), expect_text(c)}; first(c) = the least byte offset in P of any marker of c; span(c) = P[first(c), first(c′)) for the next check c′ in CF order, else up to the first exempt requirement, else to the end of P; ∀ c: every occurrence of a marker of c lies in span(c) ∧ link ∈ span(c) ∧ count(`https://`, span(c)) = 1 ∧ ∀ j: the line in span(c) holding plain_j(c) holds the token j before plain_j(c), and these lines come in j order.

**Scope.** PREP after G1 on CHECKS_A unless a row says otherwise. A token j = the decimal j bounded by the line start, a space, `.`, `)` or `:`.

**Min class.** E3 + E1.

**Violation.** Any part of the Predicate false; two runs with the same CF and CFG printing different bytes.

**Check.**
- 29a G1, PREP → exit 0; the span rules hold for QA-ACME-01, 02 and 03 with §0.2's words and link; L's hash matches P.
- 29b `grep -c -E 'png|observed|run-'` on stdout prints 0; stdout holds none of `checks=`, `pass=`, `fail=`, `blocked=`.
- 29c G1 with the fake driver in mode paid-in-full (GS still passes) → PREP's stdout holds no `ZQXJ7` and matches 29a's byte for byte.
- 29d stdout byte-equal across two PREP calls, across TZ=UTC and TZ=Pacific/Auckland, and after a second fake driver all-ran and GS (the latest row then covers RUN(2)).
- 29e the reword, then B1, the fake driver all-ran and GS → span(QA-ACME-02) holds `fb8c42e7a93fe52898a293ba7f57d83a2b6767a8d449072365e06cd954ed6130` and `The status reads Paid.` and no `The status says Paid.`; L's hash matches the new P and differs from 29a's.
- 29f CF minus QA-ACME-03 plus `[[exempt]]` with `requirement = "R-ACME-03"` and `reason = "Counted by the Demo phase."`, then G1 → two spans, then `R-ACME-03` and `Counted by the Demo phase.` after span(QA-ACME-02)'s last marker and before L.
- 29g QA-ACME-03's `human_only = "The count needs the owner's phone."`, then G1 → in that stdout, replace the new FH and the new CH(QA-ACME-03) by their CHECKS_A values wherever they appear, and drop L; the result's line list equals 29a's (without L) plus one contiguous run of inserted lines that sits inside span(QA-ACME-03) and holds the note.

**B_f.** `C-STAGE-29.qa-owner.json`: rows 29a–29g with steps and `expect` (markers, link, numbering, forbidden tokens). Mutants: the hash taken over P plus `list_sha256 ` (29a); P without its final LF (29a); steps printed unnumbered (29a); the observed value added to each block (29c); a `run=2` header line (29d); exempts left out (29f); an empty `human_only:` line for a blank note (29g); a PNG path printed after the list hash (29b's grep counts 1, not 0); counts printed before the list (29b's stdout holds `checks=`); the list ignores the reword (29e keeps `The status says Paid.` in span(QA-ACME-02)).

**B_o.** A list built by walking RJ's lines, the natural source of ids once staging has run, carries observed values and evidence paths into the owner's view; 29b and 29c catch it.

**Tautology notes.** Every expected marker comes from §0.2 and the oracle's hashes, never from QO. 29d proves the bytes ignore the run, the clock and the row. The block layout beyond the span rules stays unpinned; 29g tests an insertion, not a label.

**Today.** Red: QO absent. Red-today pair: 29a.

#### C-STAGE-30 · QO refuses a bad command line with exit 2 and no write, and prepare and audit never write

Covers: R-STAGE-22, R-STAGE-24, R-STAGE-25 (E-STAGE-08, E-STAGE-09).

**Predicate.** QO takes `--repo`, `--slug` and one subcommand; `prepare` and `audit` take nothing more, and `record` takes exactly R-STAGE-24's flags, all required but `--note`. QO shares QC's context (its `--check-file` and `--config` path options, the same two flags with the same empty-value rule as C-STAGE-01: R-STAGE-01's "flag without its value" read through R-STAGE-24's usage refusal, neither spec text names these two flags for QO); a QO that takes neither refuses them as unknown flags and still holds rows 30k and 30l. An empty value never falls back to the default path. Every argv in Corpus30 exits 2, prints no `recorded` and no `audit ` line, creates no MT, and leaves QO's no-write snapshot unchanged. prepare and audit leave the snapshot unchanged on every exit.

**Scope.** Each Corpus30 row runs on a fresh REPO after G1 and PREP, so the same argv without its fault records a line. R = PICK(QA-ACME-01, pass)'s argv.

**Min class.** E3 + E1; E2 for the snapshot.

**Violation.** A Corpus30 row that exits other than 2, prints `recorded`, creates MT or any other file, or changes a byte; prepare or audit changing the snapshot.

**Check.** Corpus30:
- 30a no subcommand; 30b subcommand `bogus`; 30c `prepare --bogus`; 30d R without `--session`; 30e R without `--list-sha256`; 30f R without `--repo`; 30g with `docs/x-checks.toml` = CHECKS_A and `.truth/x/mike-test.jsonl` = P3's MT bytes planted first (the slug `../x` reaches both), `QO --repo REPO --slug ../x audit`, and R with `--slug ../x`; 30h R with `--answer` written `--answ`; 30i R followed by `--answer fail --note x`; 30j `audit --id QA-ACME-01`; 30k R plus `--check-file ''`; 30l R plus `--config ''` (the default CF and CFG_A stand in place, so an empty value read as the default would record the pick).
- 30y R as given (the positive control) → exit 0, stdout exactly `recorded QA-ACME-01 pass` plus LF, MT one line.
- 30z prepare on every C-STAGE-28 row and on 29a, and audit on every C-STAGE-33 row: QO's no-write snapshot unchanged.

**B_f.** `C-STAGE-30.qa-owner.json`: rows 30a–30l and 30y with `argv` and `expect`. Mutants: an empty `--check-file` or `--config` value read as the default path (`x if x else default`; 30k and 30l record, exit 0, print `recorded QA-ACME-01 pass`); argparse's `allow_abbrev` left on (30h records); a repeated flag where the last wins (30i records a false positive) or the first wins (30i records a pass); the slug joined into the path unchecked (30g's audit exits 0 and prints the planted picks); prepare touching MT (30z); a refusal row printing `recorded` on stdout (30a's stdout reads `recorded QA-ACME-01 pass`); a refusal row printing `recorded` on stderr (30a's stderr reads `recorded QA-ACME-01 pass`); audit writes a cache file (30z-audit's audit exits 0 and writes `.truth/qa/acme/audit.json`).

**B_o.** Stock argparse takes `--answ` for `--answer` and keeps the last of two `--answer` flags, so a typo or a pasted duplicate lands a pick the owner never gave.

**Tautology notes.** 30y keeps a QO that refuses everything from passing. Which stream carries a usage message stays unpinned; the rows pin only the exit, the absence of `recorded` and the snapshot.

**Today.** Red: QO absent. Red-today pair: 30y. 30k and 30l also read red on the merged build at `ceaf6f3` (QO passes both flags into QC's `Ctx`, where an empty string reads as the default).

#### C-STAGE-31 · record refuses in the spec's order, prints the code first and writes no line

Covers: R-STAGE-24 (E-STAGE-09, E-STAGE-08).

**Predicate.** record tests, in this order, and refuses on the first that holds: `bad_answer` (the answer differs from both `pass` and `fail`), `no_note` (the answer reads `fail` and the note lacks text or holds only spaces), `unknown_id` (no check in CF has the id), `file_hash` (`--checks-sha256` ≠ FH now), `check_hash` (`--check-sha256` ≠ CH(id) now), `build_stale` (`--build-id` ≠ BJ's build_id, compared whole), `not_staged_pass` (RJ's line for the id lacks the `ran` status or misses its expect), `list_hash` (`--list-sha256` ≠ the hash prepare's list carries for CF and CFG now, computed without the ledger) and `staging_not_green` (prepare's test of C-STAGE-28 holds). A refusal exits 2, the first space-separated token of stdout names the code, MT keeps its bytes (or stays absent) and QO's no-write snapshot stays unchanged.

**Formal.** K31 = [bad_answer, no_note, unknown_id, file_hash, check_hash, build_stale, not_staged_pass, list_hash, staging_not_green]; code = first(k ∈ K31 | holds(k)); code defined ⇒ exit 2 ∧ stdout.split()[0] = code ∧ bytes(MT) unchanged.

**Scope.** S31 = G1, then PREP (LH from its last line). Each row runs PICK(QA-ACME-01, pass) after S31 with only the change it names.

**Min class.** E3 + E1; E2 for MT and the snapshot.

**Violation.** Another code, the code not first on stdout, an exit other than 2, a line appended, or `recorded` printed.

**Check.**
- 31a `--answer` set to `ok`, `Pass`, `yes`, `PASS`, `pass ` (a trailing space) and the empty string → `bad_answer` each.
- 31b `--answer fail` with no `--note`, with `--note ''` and with `--note '   '` → `no_note` each.
- 31c `--id QA-ACME-99` → `unknown_id`; `--id qa-acme-01` → `unknown_id`.
- 31d `--checks-sha256` = 64 zeros → `file_hash`; the reword after S31, with the old FH in the argv → `file_hash`.
- 31e `--check-sha256` = CH(QA-ACME-02) → `check_hash`.
- 31f `--build-id 1234567` → `build_stale`; `--build-id abcdef1` (a prefix of BJ's build_id) → `build_stale`.
- 31g after S31, the fake driver blocked-02 and GS (a fail row): PICK(QA-ACME-02, pass) → `not_staged_pass`. After S31, the fake driver one-expect-fail and GS: PICK(QA-ACME-01, pass) → `not_staged_pass`.
- 31h `--list-sha256` = 64 zeros → `list_hash`.
- 31i after S31, B2: `--build-id 1234567` → `staging_not_green`. After S31, the fake driver one-expect-fail and GS: PICK(QA-ACME-02, pass) → `staging_not_green`, and the same with `--list-sha256` = 64 zeros → `list_hash` (the binding default: the list bytes come without the ledger).
- 31j adjacent pairs, each argv holding both faults, print the earlier code: `--answer ok --id QA-ACME-99` → `bad_answer`; `--answer fail` with no note and `--id QA-ACME-99` → `no_note`; `--id QA-ACME-99` with FH zeros → `unknown_id`; FH zeros with CH(QA-ACME-02) → `file_hash`; CH(QA-ACME-02) with `--build-id 1234567` → `check_hash`; 31g's second setup with `--build-id 1234567` → `build_stale`; 31g's second setup with LH zeros → `not_staged_pass`; 31i's first setup with `--build-id 1234567` and LH zeros → `list_hash`.
- 31k every row: exit 2, no `recorded` on stdout, MT still absent, QO's no-write snapshot unchanged. Rows 31a, 31f and 31h again after one PICK(QA-ACME-03, pass): MT keeps its one line byte for byte and its st_mtime_ns.

**B_f.** `C-STAGE-31.qa-owner.json`: rows 31a–31k, each {setup, argv change, code}. Mutants: the answer lower-cased (31a `Pass` records); the answer stripped (31a `pass ` records); no_note testing only absence (31b); a build-id prefix match (31f's second case records); list_hash computed through prepare's refusal path (31i's last case prints `staging_not_green`); any two neighbours of K31 swapped (one 31j pair fails); the line appended first and cut back on refusal (31k's st_mtime_ns); `recorded` printed after the code (31a's stdout holds `bad_answer` and `recorded QA-ACME-01 pass`); records instead of refusing (31a to 31i and 31k each write a line and exit 0); code printed after a word (31a's stdout reads `refused bad_answer`); argparse `choices` usage in place of the code (31a's stdout is empty); MT created before the refusal (31a's refusal leaves `.truth/qa/acme/mike-test.jsonl` behind).

**B_o.** An argparse `choices=["pass","fail"]` refuses `ok` with exit 2 but prints usage on stderr and no `bad_answer` on stdout; a test that reads only the exit passes it, 31a's token test does not.

**Tautology notes.** Each expected code follows from the setup and K31, never from QO. One-fault rows pin each code; the adjacent pairs pin the order, since any other order puts some neighbour pair the wrong way round. `bad_answer` and `no_note` never hold together, so no pair joins them; `not_staged_pass` always comes with `staging_not_green` (prepare's `not_all_pass`), so 31g holds both by design.

**Today.** Red: QO absent. Red-today pair: 31a.

#### C-STAGE-32 · record appends one exact line and shows staging only beside a false positive

Covers: R-STAGE-24 (E-STAGE-09, E-STAGE-08).

**Predicate.** A record that passes every test of C-STAGE-31 appends exactly one line to MT, creating MT on first use and keeping every earlier byte. The line holds exactly the keys answer, build_id, check_sha256, checks_file_sha256, driver_version, finding, id, list_sha256, note and session: the argv's words for answer, id, build_id, list_sha256, session and the two hashes; note = `--note`'s text or ""; driver_version = BJ's; finding = `false_positive` for a `fail`, else "". For an ASCII-only line its bytes equal `json.dumps(d, sort_keys=True, separators=(",",":"))` plus LF; a non-ASCII note only round-trips (its escape form stays unpinned). A `pass` prints exactly `recorded <id> pass` plus LF and no staging value. A `fail` prints first `recorded <id> false_positive`, then that id's evidence paths from RJ and its observed values, and nothing of another check. The run adds no ledger record of any op.

**Formal.** ASCII d ⇒ line = json.dumps(d, sort_keys=True, separators=(",",":")) + LF; bytes(MT_after) = bytes(MT_before) + line; ∀ op ∈ {gate, artifact, link, item, signoff}: count_op unchanged.

**Scope.** After G1 and PREP unless a row says otherwise; LH = that PREP's hash; CH, FH and DV from §0.2 and §0.3.

**Min class.** E3 + E1; E2 for the ledger counts.

**Violation.** A line byte other than the formula's, a second line, a lost or changed earlier byte, a pass print other than the exact line or naming a staging value, a fail print missing its paths or value, or a new ledger record.

**Check.**
- 32a PICK(QA-ACME-01, pass) → exit 0; stdout exactly `recorded QA-ACME-01 pass` plus LF; neither stream holds `png`, `run-` or `120.00`; MT = exactly `{"answer":"pass","build_id":"abcdef1234567890","check_sha256":"<CH01>","checks_file_sha256":"<FH>","driver_version":"<DV>","finding":"","id":"QA-ACME-01","list_sha256":"<LH>","note":"","session":"s1"}` plus LF, with <CH01>, <FH> and <DV> the §0.2 and §0.3 constants.
- 32b FP's PICK(QA-ACME-02, fail) call → exit 0; stdout's first line exactly `recorded QA-ACME-02 false_positive`; stdout holds `.truth/qa/acme/staging/run-1/QA-ACME-02.png`, `.truth/qa/acme/staging/run-1/QA-ACME-02.txt` and `Paid`, and no `QA-ACME-01.`, no `QA-ACME-03.` and no `120.00`; MT's line 2 = the formula with answer `fail`, CH(QA-ACME-02), finding `false_positive`, id `QA-ACME-02` and note `wrong status`.
- 32c after FP, MT holds 3 lines and its first line equals 32a's bytes; one more PICK(QA-ACME-01, pass) → 4 lines, the first 3 byte for byte unchanged.
- 32d PICK(QA-ACME-01, pass) with `--note 'say "hi"'` → the line holds `"note":"say \"hi\""`; with `--note 'naïve ✓'` → `json.loads` of the line gives that note back; a pass with `--note fine` stores `fine` and prints exactly `recorded QA-ACME-01 pass`; with `--session s2` → the line holds `"session":"s2"`, not `"s1"`; with a note holding an LF → the line is still one MT line, equal to the formula's bytes.
- 32e `!` appended to fake.md before G1 (DV `24ba5664f8b636aed5a58d5d865d03cea0f4c2694b1cd420de96e627644c39af`), PREP, then fake.md restored, then PICK(QA-ACME-01, pass) → the line's driver_version holds the `24ba5664…` value (BJ's), not `a0525dcd…`.
- 32f every row: the ledger's count of each op unchanged across the call; no file but MT changes.

**B_f.** `C-STAGE-32.qa-owner.json`: rows 32a–32f with each expected line built from the oracle's constants. Mutants: keys unsorted; Python's default separators; finding set on a pass; finding blank on a fail; driver_version recomputed from the adapters folder (32e); the fail print listing every check's evidence (32b); evidence printed on a pass (32a); a signoff row written (32f); MT opened with `w` (32c); a fail print without its evidence (32b's stdout is the first line only); a fail print with no PNG path (32b's stdout holds no `.png` line); a fail print with no TXT path (32b's stdout holds no `.txt` line); a fail print with no observed value (32b's stdout holds no `Paid`); a second line appended (32a, 32b and 32c each write one extra MT line); earlier lines reserialized (32c's first line differs from its earlier bytes); a note with quotes not escaped (32d's line does not read back); a non-ASCII note mangled (32d's `naïve ✓` note does not read back); a note's line break written raw (32d-newline's MT gains two lines); a pass note dropped (32d's `fine` is stored as an empty note); a pass print with the note (32d's stdout reads `recorded QA-ACME-01 pass fine`); session hardcoded (32d-session's line holds `s1` for `--session s2`).

**B_o.** A record written with Python's default `json.dumps` keeps `", "`, `": "` and the caller's key order; ring 2 and audit still read it, so only the byte test catches the drift from the stored form R-STAGE-24 fixes.

**Tautology notes.** Expected bytes come from the test's constants and prepare's printed hash, never from QO's own line. 32e separates "BJ's driver_version" from "the adapters now". Whether the fail print repeats the note stays unpinned.

**Today.** Red: QO absent. Red-today pair: 32a.

#### C-STAGE-33 · audit reads back the owner's words from MT and CF alone, counts like ring 2, and writes nothing

Covers: R-STAGE-25 (E-STAGE-09).

**Predicate.** audit reads only MT and CF. Its first line reads `audit checks=<n> answered=<a> pass=<p> fail=<f> false_positive=<fp>`, then one line per check in CF order, `<id> <answer|none> <finding|-> <session|-> <note|->`, from the latest MT line per id (a blank finding or note prints `-`; a finding that is not blank, whatever its JSON type, never prints `-`). n = checks in CF; a = CF ids with a line; over those latest lines, counted as ring 2 counts them (C-STAGE-35), fp = finding `false_positive` (whatever the answer), p = answer `pass` with the `finding` key absent or the string `""`, f = every other answered line (answer `fail`, or a `pass` that carries any other finding: a string such as `"none"`, or a JSON `false`, `0` or `null`), so p + f + fp = a always; f(i) ⇔ ¬fp(i) ∧ ¬p(i), as in C-STAGE-35. Each MT line that does not parse as a JSON object, repeats a key or holds an answer other than `pass` or `fail` prints a line exactly `bad_line <k>` (k counts from 1; the empty piece after the final LF counts as no line) and the run exits 1; otherwise exit 0. It never writes. Every check line holds exactly five fields, cut at its first four single spaces (`line.split(" ", 4)`): each of the first four holds at least one character and no whitespace character (any character Python's `str.isspace()` holds for), and the fifth, the rest of the line, holds at least one character that is no whitespace. Stdout holds no line-break character (any character `str.splitlines()` breaks at: LF, CR, U+2028 and the like) other than the LF that ends each line, so one check never spreads over two lines for any reader. No count moves to make a print fit, and the check lines alone give the counts back: a = the lines whose second field differs from `none`, fp = the lines whose third field reads `false_positive`, p = the lines whose second field reads `pass` and whose third reads `-`, f = a − p − fp. The third field reads `-` exactly when the finding is blank, and for the finding blank means the key absent or the string `""`, as ring 2 reads it, so a finding of only whitespace, or of exactly `-`, is not blank; it reads `false_positive` exactly when the finding is that string. A finding or a session that holds at least one character and only visible characters (a visible character is one `str.isprintable()` holds for, the space aside) prints as it stands, a finding of exactly `-` aside; any other string finding or session prints as one field of the kind above (at least one character, no whitespace) that keeps its words (its runs of visible characters) in their order, in a spelling the spec leaves open (open question 12). A finding that is no string (the key present, any other JSON value) follows the field rules alone and never reads `-` or `false_positive`; a session or a note that is no string, and a line with no `session` key, follow the field rules alone (no row pins their text). For the note blank means no character other than whitespace, by the test `record` runs for the code `no_note` in C-STAGE-31 (row 31b), and a blank note prints `-`; a note that holds at least one character, only printable characters, and neither starts nor ends with a space prints as it stands; any other string note prints as the rest of the line with each line-break character folded or escaped and its words kept in their order.

**Formal.** WS = {c | c.isspace()}; LB = {U+000A, U+000B, U+000C, U+000D, U+001C, U+001D, U+001E, U+0085, U+2028, U+2029}, the characters str.splitlines() breaks at, each of them in WS; vis(c) ⇔ c.isprintable() ∧ c ≠ U+0020; words(v) = the maximal runs of vis characters of v; shows(F, v) ⇔ the words of v occur in F in order, each after the end of the one before; clean(v) ⇔ v is a string ∧ v ≠ "" ∧ ∀ c ∈ v: vis(c). stdout = L1 LF … Lm LF ∧ ∀ k, ∀ c ∈ Lk: c ∉ LB; L1 = `audit checks={n} answered={a} pass={p} fail={f} false_positive={fp}` with n = |ids(CF)|, line(i) = the latest MT line for id(i), bad lines left out (the build's reading at `ce3420d`; no row pins a check line beside a bad line), a = |{i | line(i) exists}| and fp(i), p(i), f(i) as in C-STAGE-35's Formal; the lines after L1 that read no `bad_line <k>` = row(1) … row(n) in CF order; row(i).split(" ", 4) = [F1, F2, F3, F4, F5] ∧ ∀ j ∈ {1, 2, 3, 4}: (Fj ≠ "" ∧ ∀ c ∈ Fj: c ∉ WS) ∧ ∃ c ∈ F5: c ∉ WS; F1 = id(i); ¬∃ line(i) ⇒ [F2, F3, F4, F5] = [none, -, -, -]; ∃ line(i) ⇒ F2 = answer(i) ∧ (F3 = - ⇔ finding(i) ∈ {absent, ""}) ∧ (F3 = false_positive ⇔ finding(i) = "false_positive") ∧ (clean(finding(i)) ∧ finding(i) ≠ "-" ⇒ F3 = finding(i)) ∧ (finding(i) a string ∧ finding(i) ≠ "-" ⇒ shows(F3, finding(i))) ∧ (clean(session(i)) ⇒ F4 = session(i)) ∧ (session(i) a string ⇒ shows(F4, session(i))) ∧ (note(i) a string ∧ note(i).strip() = "" ⇒ F5 = -) ∧ (note(i) a non-empty string of printable characters with neither end U+0020 ⇒ F5 = note(i)) ∧ (note(i) a string ⇒ shows(F5, note(i))); recount: a = |{i | F2 ≠ none}| ∧ fp = |{i | F3 = false_positive}| ∧ p = |{i | F2 = pass ∧ F3 = -}| ∧ f = a − p − fp; exit = 1 ⇔ some MT line is a bad line, else exit = 0; every run: snap_after = snap_before.

**Scope.** After G1 and PREP on CHECKS_A unless a row says otherwise; `QO --repo REPO --slug acme audit`.

**Min class.** E3 + E1; E2 for the no-write snapshot.

**Violation.** Another first line, a missing or extra check line, a line out of CF order, a count that does not match the lines (a pass line that carries any finding other than blank counted as a pass included), a count moved to make a print fit (a `pass` whose finding holds only whitespace counted as a pass), a check line that does not cut into its five fields at its first four spaces (a first to fourth field that is empty or holds a whitespace character, or a fifth with no character other than whitespace), a line-break character in stdout other than the LF that ends each line (one check spread over two lines), a `-` or an empty third field for a finding that is not blank, a third field `false_positive` for any other finding, a finding, session or note that loses a word or changes the order of its words, a note of only whitespace printed as anything but `-`, a bad line passed in silence or numbered from 0, or any write.

**Check.**
- 33a P3 → exit 0; stdout exactly 4 lines: `audit checks=3 answered=3 pass=3 fail=0 false_positive=0`, `QA-ACME-01 pass - s1 -`, `QA-ACME-02 pass - s1 -`, `QA-ACME-03 pass - s1 -`.
- 33b FP → first line `audit checks=3 answered=3 pass=2 fail=0 false_positive=1`; line 3 exactly `QA-ACME-02 fail false_positive s1 wrong status`.
- 33c PICK(QA-ACME-01, pass), PICK(QA-ACME-02, pass), then HL(QA-ACME-03, fail, `wrong count`, "") → `audit checks=3 answered=3 pass=2 fail=1 false_positive=0` and `QA-ACME-03 fail - s1 wrong count` (the spec's sample, through a hand-written line).
- 33d PICK(QA-ACME-01, pass) only → `audit checks=3 answered=1 pass=1 fail=0 false_positive=0`, then `QA-ACME-02 none - - -` and `QA-ACME-03 none - - -` as lines 3 and 4.
- 33e no MT → exit 0, `audit checks=3 answered=0 pass=0 fail=0 false_positive=0` and three `none - - -` lines.
- 33f FP, then PICK(QA-ACME-02, pass) with `--session s2` → `audit checks=3 answered=3 pass=3 fail=0 false_positive=0` and `QA-ACME-02 pass - s2 -`.
- 33g P3, then (i) line 2's `"answer":"pass"` changed to `"answer":"ok"` → a line exactly `bad_line 2`, exit 1; (ii) `not json` appended as line 4 → `bad_line 4`, exit 1; (iii) line 1 with `"answer":"pass",` inserted after its `{` → `bad_line 1`, exit 1; (iv) (i) and (ii) at once → both `bad_line 2` and `bad_line 4`, exit 1; (v) `[1]` appended as line 4 → `bad_line 4`, exit 1.
- 33h every row: QO's no-write snapshot unchanged and MT's sha256 unchanged.
- 33i after FP, BJ, RJ, EJ, RUN(1), CFG, `.truth/ledger.jsonl` and `.truth/ledger.db` moved out of REPO → stdout byte-equal to 33b's, exit 0.
- 33j PICK(QA-ACME-01, pass), PICK(QA-ACME-02, pass), then HL(QA-ACME-03, pass, "", false_positive) → exit 0, `audit checks=3 answered=3 pass=2 fail=0 false_positive=1` and `QA-ACME-03 pass false_positive s1 -` as line 4. The finding decides first (R-STAGE-23, as in 35g): the line counts once, in false_positive, never as a pass, so p + f + fp = a.
- 33k PICK(QA-ACME-01, pass), PICK(QA-ACME-02, pass), then HL(QA-ACME-03, pass, "", <finding>) with the finding's JSON type kept (`json.dumps` of the value, as 35h), in one row per sub-case: (i) the string `"none"`, (ii) `false`, (iii) `0`, (iv) `null` → each exit 0 and the first line exactly `audit checks=3 answered=3 pass=2 fail=1 false_positive=0` (the line is a fail, as ring 2 counts it in 35g2 and 35h; it is no pass and no false positive, so p + f + fp = a). Line 4: (i) exactly `QA-ACME-03 pass none s1 -`; (ii)–(iv) five space-separated fields: `QA-ACME-03`, `pass`, a third field that is non-empty and is not `-`, `s1`, `-`. Why (ii)–(iv) pin no spelling: R-STAGE-25 prints `<finding or ->`, where `-` stands for no finding, and names no text form for a finding that is not a string, so `false` and `False` (and `null` and `None`) both read as the owner's word; but a `-` there would tell him "no finding" beside a count that calls the line a fail, and the audit's job is to let him read his own words back. A truthiness print (`finding or "-"`, or a print that blanks every non-string) reads red. The spelling stays open for the test author and the fixer (open question 5).
- 33l PICK(QA-ACME-01, pass), PICK(QA-ACME-02, pass), then HL(QA-ACME-03, pass, "", <finding>) with a finding that holds only whitespace, in one row per sub-case (each value, here and in 33m–33r, written as JSON text, so `json.loads` of the tick gives the value): (i) `"\u0020\u0020"` (two spaces), (ii) `"\t"` (one tab) → each exit 0 and the first line exactly `audit checks=3 answered=3 pass=2 fail=1 false_positive=0` (the finding is not `""`, so the line is a fail and no pass: the Predicate's count rule, the one 35g2 and 35h pin for ring 2); stdout exactly 4 lines and no line-break character other than their four LFs; lines 2 and 3 exactly `QA-ACME-01 pass - s1 -` and `QA-ACME-02 pass - s1 -` (so in every row from here to 33r); line 4, cut at its first four spaces (`line.split(" ", 4)`), gives five fields: `QA-ACME-03`, `pass`, a third field that holds at least one character, no whitespace character, and is neither `-` nor `false_positive`, then `s1`, `-`. Why no spelling: R-STAGE-25 names no text form for a finding of only whitespace (open question 12); but an empty third field (the raw print: a whitespace split of line 4 then gives four pieces, with `s1` as the third), or a `-`, tells the owner "pass, no finding" beside a count that calls the line a fail.
- 33m PICK(QA-ACME-01, pass), PICK(QA-ACME-02, pass), then HL(QA-ACME-03, pass, "", <finding>) with a finding that holds whitespace beside its text, in one row per sub-case: (i) `"looks off"` (one inner space), (ii) `"false_positive "` (the word, then one space), (iii) the array `[1, 2]` (the JSON type kept, as 33k) → each exit 0, the first line exactly `audit checks=3 answered=3 pass=2 fail=1 false_positive=0` ((ii) is no false positive: only the exact string `false_positive` counts as one, in ring 2 and here alike), stdout exactly 4 lines with no other line-break character, and line 4's five fields: `QA-ACME-03`, `pass`, a third field with no whitespace character that is neither `-` nor `false_positive`, then `s1`, `-`. The third field keeps the owner's words: (i) it holds `looks` and, after it, `off`; (ii) it holds `false_positive` and at least one more character; (iii) field rules only, as 33k (ii)–(iv) (a compact `[1,2]` reads green, the spaced `[1, 2]` reads red).
- 33n PICK(QA-ACME-01, pass), PICK(QA-ACME-02, pass), then HL(QA-ACME-03, pass, "", <finding>) with a finding that holds a line break, in one row per sub-case: (i) `"looks\noff"` (LF), (ii) `"looks\roff"` (CR), (iii) `"looks\u2028off"` (U+2028, LINE SEPARATOR) → each exit 0, the first line exactly `audit checks=3 answered=3 pass=2 fail=1 false_positive=0`, and stdout exactly 4 lines by the LF split and exactly 4 pieces under `str.splitlines()` (no line-break character other than the four LFs: the check stays on one line for any reader); line 4's five fields: `QA-ACME-03`, `pass`, a third field with no whitespace character that holds `looks` and, after it, `off`, then `s1`, `-`.
- 33o PICK(QA-ACME-01, pass), PICK(QA-ACME-02, pass), then PICK(QA-ACME-03, pass) with `--session <value>` in place of `--session s1`, the value passed as one argv word, in one row per sub-case: (i) `"s1 retry"` (one inner space), (ii) `"s1\nretry"` (LF), (iii) `"s1\u2028retry"` (U+2028), (iv) `"\u0020\u0020"` (two spaces) → `record` exits 0 and MT's line 3 holds the session as given (the setup fact the test asserts first; R-STAGE-24 names no refusal for a session); then AUDIT exits 0 with the first line exactly `audit checks=3 answered=3 pass=3 fail=0 false_positive=0` (a session never moves a count), stdout exactly 4 lines and exactly 4 pieces under `str.splitlines()`, and line 4's five fields: `QA-ACME-03`, `pass`, `-`, a fourth field that holds at least one character and no whitespace character, then `-`. (i)–(iii): the fourth field holds `s1` and, after it, `retry`, so it never reads `-` (the owner keeps his cite). (iv): a `-` reads green, an empty fourth field reads red (open question 12).
- 33p PICK(QA-ACME-01, pass), PICK(QA-ACME-02, pass), then PICK(QA-ACME-03, pass) with a `--note` that holds only whitespace, passed as one argv word, in one row per sub-case: (i) `"\u0020\u0020"` (two spaces), (ii) `"\t"` (one tab), (iii) `"\n"` (one LF) → `record` exits 0 (a `pass` needs no note) and MT's line 3 holds the note as given (asserted first); then AUDIT exits 0 and its stdout equals 33a's byte for byte: line 4 exactly `QA-ACME-03 pass - s1 -`, with no trailing space. The note is blank by the test `record` runs for `no_note` (31b: a `fail` with such a note is refused), so the audit prints the `-` it prints for no note.
- 33q PICK(QA-ACME-01, pass), PICK(QA-ACME-02, pass), then PICK(QA-ACME-03, fail) with a `--note` that holds a line break, passed as one argv word, in one row per sub-case: (i) `"wrong\ncount"` (LF; the control, green today), (ii) `"wrong\rcount"` (CR), (iii) `"wrong\u2028count"` (U+2028) → `record` exits 0, sets the finding `false_positive` (staging passed) and MT's line 3 holds the note as given (asserted first); then AUDIT exits 0 with the first line exactly `audit checks=3 answered=3 pass=2 fail=0 false_positive=1`, stdout exactly 4 lines and exactly 4 pieces under `str.splitlines()`, and line 4's five fields: `QA-ACME-03`, `fail`, `false_positive`, `s1`, and a fifth field, the rest of the line, that holds `wrong` and, after it, `count`. The fold's spelling stays open (a space, as the build prints for an LF today, or an escape); the note's two words must stay, in their order.
- 33r PICK(QA-ACME-01, pass), PICK(QA-ACME-02, pass), then HL(QA-ACME-03, pass, "", <finding>) with the finding `"-"` (one hyphen, the mark the audit prints for no finding) → exit 0, the first line exactly `audit checks=3 answered=3 pass=2 fail=1 false_positive=0`, stdout exactly 4 lines, and line 4's five fields: `QA-ACME-03`, `pass`, a third field that holds at least one character, no whitespace character, and is neither `-` nor `false_positive`, then `s1`, `-`. The finding is not blank, so the Predicate's "never prints `-`" holds for it too: a raw print reads `QA-ACME-03 pass - s1 -`, a clean pass, beside a count that calls the line a fail. The spelling stays open (open question 12).

**B_f.** `C-STAGE-33.qa-owner.json`: rows 33a–33r (33k and 33o with four sub-cases each, 33l with two, 33m, 33n, 33p and 33q with three each) with MT edits and `expect` {exit, stdout lines; for 33l–33o, 33q and 33r the Check line's field rules stand in for an exact line 4}. Mutants: a recorded false positive counted as fail (33b); the first line per id (33f); answered counting MT lines (33f prints 4); a bad line skipped (33g exit 0); numbering from 0 (33g); only the first bad line named (33g iv exits 0); BJ or the ledger read (33i); a cache file written (33h); a false positive counted in both fail and false_positive (33b's first line reads `fail=1 false_positive=1`); a repeated key read as its last value (33g iii exits 0); audit repairs MT on a bad line (33g ii and 33h change MT's bytes); audit rewrites MT with the same bytes (33h's MT mtime moves); a blank note printed empty (33a's lines end `s1 `, with a trailing space and no `-`); a blank finding printed empty (33a's lines hold two spaces where a blank finding's `-` belongs); a finding not shown (33b's line 3 reads `fail - s1 wrong status`); a plain fail counted as a false positive (33c's first line reads `fail=0 false_positive=1`); unanswered checks counted as answered (33d's first line reads `answered=3`); unanswered checks left out of the lines (33d prints one check line, not three); audit creates MT when none exists (33e leaves `.truth/qa/acme/mike-test.jsonl` behind); audit refuses when MT is absent (33e exits 2 with `no_mt`); lines in MT order, not CF order (33f's `QA-ACME-02` line prints last); a bad line named with exit 0 (33g i exits 0); the empty piece after the last LF counted as a bad line (33g ii also prints `bad_line 5`); only the last bad line named (33g iv exits 0); a JSON array accepted as a line (33g v exits 0); a pass line that carries a false_positive finding counted twice (33j's first line reads `pass=3 fail=0 false_positive=1`); a pass line that carries a false_positive finding counted as a pass (33j's first line reads `pass=3 fail=0 false_positive=0`); audit-counts-by-answer (a pass line counts as a pass whatever its finding, so the first line of 33k, all four sub-cases, reads `pass=3 fail=0 false_positive=0`, and p + f + fp = a holds only by luck); audit-prints-dash-for-nonstring-finding (a finding that is no string prints `-`, so 33k (ii)–(iv) line 4 reads `QA-ACME-03 pass - s1 -`; the first line can read right and the row still reads red); ws-finding-printed-raw (a finding of only whitespace prints as it stands, as the build at `ce3420d` does: 33l (i) line 4 reads `QA-ACME-03 pass`, four spaces, then `s1 -`, so the third and fourth fields come out empty, and 33l (ii) puts a raw tab in the third field; the first line reads right and both rows still read red, rc 0); finding-stripped-for-print (the finding prints after a strip, so 33l (i) and (ii) line 4 reads `QA-ACME-03 pass - s1 -`, "no finding", beside a first line `pass=2 fail=1`, and 33m (ii) line 4 reads `QA-ACME-03 pass false_positive s1 -` beside `fail=1 false_positive=0`; rc 0); count-moves (the print gets "fixed" by a count change: a `pass` whose finding holds only whitespace counts as a pass, so 33l (i) and (ii) read `audit checks=3 answered=3 pass=3 fail=0 false_positive=0` and line 4 `QA-ACME-03 pass - s1 -`, rc 0, while ring 2 still calls the same MT line a fail, the count rule 35g2 and 35h pin: the owner reads three passes beside a red ring 2); inner-space-finding-raw (a finding with whitespace beside its text prints as it stands, as the build at `ce3420d` does: 33m (i) line 4 reads `QA-ACME-03 pass looks off s1 -`, so the session cite moves to the fifth field, and 33m (ii) reads `QA-ACME-03 pass false_positive`, two spaces, then `s1 -`, a third field `false_positive` and an empty fourth; rc 0); finding-replaced-by-mark (every finding that holds whitespace beside its text prints as one fixed mark, so 33m (i) and (ii) and 33n (i)–(iii) line 4 reads `QA-ACME-03 pass ? s1 -`: five fields and a right first line, and the owner's words are gone; rc 0); finding-printed-as-json (every string finding prints as its JSON text, quotes and all: 33k (i) line 4 reads `QA-ACME-03 pass "none" s1 -`, 33l (i) and 33m (i) and (ii) keep their spaces inside the quotes, such as `QA-ACME-03 pass "looks off" s1 -`, and a false positive prints `"false_positive"`, so 33b line 3, 33j line 4 and 33q line 4 no longer hold the third field `false_positive` that their first line counts; rc 0); nonstring-finding-json-spaced (a finding that is no string prints as `json.dumps` gives it, with a space after each comma, as the build at `ce3420d` does: 33m (iii) line 4 reads `QA-ACME-03 pass [1, 2] s1 -`, six pieces at a split on spaces; rc 0); linebreak-not-folded (a line break inside a finding goes to stdout raw, as the build at `ce3420d` does: 33n (i) prints 5 stdout lines, `QA-ACME-03 pass looks` and then `off s1 -`, an extra check line, and 33n (ii) and (iii) carry a raw CR and a raw U+2028 inside line 4, which `str.splitlines()` cuts in two; rc 0); dash-finding-raw (a finding of exactly one hyphen prints as it stands, as the build at `ce3420d` does: 33r line 4 reads `QA-ACME-03 pass - s1 -` beside a first line `pass=2 fail=1`; rc 0); session-printed-raw (a session prints as it stands, as the build at `ce3420d` does: 33o (i) line 4 reads `QA-ACME-03 pass - s1 retry -`, a fourth field `s1` and a note the owner never wrote, 33o (ii) prints 5 stdout lines, `QA-ACME-03 pass - s1` and then `retry -`, 33o (iii) carries a raw U+2028 inside line 4, and 33o (iv) leaves the fourth field empty; rc 0); session-ws-printed-dash (a session that holds a whitespace character prints `-`, so 33o (i)–(iii) line 4 reads `QA-ACME-03 pass - - -`: five fields and a right first line, and the owner's cite is gone; rc 0); blank-note-spaces-raw (a note of only whitespace prints as it stands, as the build at `ce3420d` does, which tests the note for `""` alone: 33p (i) line 4 reads `QA-ACME-03 pass - s1`, then three spaces and no `-`, 33p (ii) ends with a space and a raw tab, and 33p (iii) ends with two spaces, the second one the folded LF; rc 0); note-fold-lf-only (the note's fold covers LF alone, as the build at `ce3420d` does: 33q (ii) and (iii) line 4 carries a raw CR and a raw U+2028 between `wrong` and `count`, which `str.splitlines()` cuts in two; rc 0); note-lf-not-folded (the note prints with its LF, so 33q (i) prints 5 stdout lines, `QA-ACME-03 fail false_positive s1 wrong` and then `count`, an extra check line; rc 0; the green control 33q (i) exists to catch this one); note-cut-at-linebreak (the note prints up to its first line break, so 33q (i)–(iii) line 4 reads `QA-ACME-03 fail false_positive s1 wrong`: one stdout line, a right first line, and the word `count` is gone; rc 0); note-escaped-like-finding (the note takes the same escape as a finding or a session, spaces included, so 33b line 3 ends `wrong%20status`, for one such escape, and 33c line 4 ends `wrong%20count`, not the note as it stands; rc 0).

**B_o.** An audit built on `json.loads` alone keeps the last of two `answer` keys, so a line edited to carry two answers reads as a clean pick; 33g (iii) catches it. A check line built with `"%s %s %s %s %s"` over the stored strings (the build at `ce3420d`) lets a finding of only spaces vanish from every read that splits on whitespace: a whitespace split of 33l (i)'s line 4 today gives four pieces (`QA-ACME-03`, `pass`, `s1`, `-`), a clean pass with no finding; 33l catches it. The three easy repairs fail too: a strip turns `"\u0020\u0020"` into `""`, which then prints `-` (33l); `json.dumps` keeps the space of `"looks off"` and adds one to `[1, 2]` (33m); and a count change that calls such a finding blank moves the audit away from ring 2 (33l's first line).

**Tautology notes.** Expected lines come from the setup's own argv words; the test writes 33c's line by hand. Naming every bad line reads the spec's "a pick line that ... is `bad_line`" as one line per bad pick line. Rows 33l–33r: a tab, a line break or a character outside ASCII reaches MT as a JSON escape (HL and `record` both write with `json.dumps` and its default `ensure_ascii`), so MT holds exactly one LF per line whatever the value; a plain space stays a space. The test asserts that stored MT line before AUDIT runs, so no row passes on a setup that never stored the whitespace. The test cuts line 4 with `split(" ", 4)`, never a bare `split()`, and splits stdout at LF and again with `str.splitlines()`. Field rules pin no spelling, so the exact rows around them keep a blanket fix out: the notes of 33b and 33c stop a build that escapes every space in a note, 33j and 33k (i) stop one that marks or quotes every finding, 33p stops one that prints a mark for a blank note, and 33q (i), green today, stops one that drops the note's LF fold.

**Today.** Red: QO absent. Red-today pair: 33a. 33k also reads red on the merged build at `39faeb3`: the audit counts a pass line by its answer unless its finding is `false_positive`, so all four sub-cases print `pass=3 fail=0 false_positive=0` (read in `qa_owner.py`, `cmd_audit`; the printed finding of (ii)–(iv) reads `-` there). Round 4 (read and probed on the build at `ce3420d`, 2026-12-01, plain `python3 -I` runs on a scratch repo): 33l, 33m, 33n, 33o, 33p, 33q (ii)–(iii) and 33r read red; 33q (i) reads green (the control). The audit there prints a string finding and a session as they stand and prints `-` for a note only when the note, after an LF-to-space fold, equals `""`: 33l (i) prints `QA-ACME-03 pass`, four spaces, `s1 -` under a first line `pass=2 fail=1` (ring 2 on the same MT exits 1 with `owner_fail QA-ACME-03`); 33m (i) prints `QA-ACME-03 pass looks off s1 -`; 33m (iii) prints `QA-ACME-03 pass [1, 2] s1 -`; 33n (i) and 33o (ii) print 5 stdout lines; 33n (ii)–(iii), 33o (iii) and 33q (ii)–(iii) keep 4 LF lines but carry the raw CR or U+2028, so `str.splitlines()` gives 5 pieces; 33o (i) prints `QA-ACME-03 pass - s1 retry -`; 33o (iv) and 33p print raw whitespace where a `-` belongs; 33r prints `QA-ACME-03 pass - s1 -` under `fail=1`. `record` takes each 33o–33q value as given (exit 0), so those MT lines need no hand edit; only the findings of 33l–33n and 33r need one.

### 1.8 Ring 2

RING2 = `QC --repo REPO --slug acme --ring 2`, the direct call; GM wraps the same call in the gate. HL, HP and HPR come from §1.7.

#### C-STAGE-34 · Ring 2 refuses in the spec's order and never decides from evidence files

Covers: R-STAGE-23, R-STAGE-08 (E-STAGE-08, E-STAGE-09, E-STAGE-03).

**Predicate.** Ring 2 tests, in this order: `staging_not_green` (prepare's test of C-STAGE-28 holds, replayed from the ledger, and that test reads RJ's line statuses and the findings ring 1 would print from the bytes of CF, BJ, RJ and EJ, not the row's status alone), then R-STAGE-08's three tests over the latest MT line per id (`file_hash`; `id_set` for an id in MT that CF lacks; `check_hash <id>`), then `stale_picks <id>` (a latest line's build_id ≠ BJ's), then `missing_pick <id>` (a CF id with no line; open question 4). For the first that holds it exits 2 and its first stdout line reads exactly `no_verdict <code>` or `no_verdict <code> <id>`, naming the first such id in CF order. Through GM each refusal adds exactly one fail row whose report opens with that line. It never re-hashes an evidence file.

**Formal.** K34 = [staging_not_green, file_hash, id_set, check_hash, stale_picks, missing_pick]; code = first(k ∈ K34 | holds(k)) ⇒ exit 2 ∧ first = `no_verdict ` + code (+ ` ` + id for check_hash, stale_picks, missing_pick).

**Scope.** RING2 and GM. Each row starts from G1, PREP and P3 unless it says otherwise.

**Min class.** E3 + E1; E4 for the fail row.

**Violation.** Another code or id, an exit other than 2, a second refusal line before the first, a row other than one fail row through GM, or a verdict that changes when an evidence file changes in place.

**Check.**
- 34a one byte appended to RJ → `no_verdict staging_not_green`; the reword instead → `no_verdict staging_not_green` (file_hash and check_hash also hold).
- 34b the fake driver one-expect-fail, then GS (a fail row) → `no_verdict staging_not_green`.
- 34c B1 only (no staging row), MT = HL lines for the three ids, each pass → `no_verdict staging_not_green`. B1 only with no MT, through GM → GP refuses naming `input_missing` and `.truth/qa/acme/mike-test.jsonl`, Δ(mike-test) = 0.
- 34d HP(blocked-02) → `no_verdict staging_not_green` (the row passed and its hashes match; a line reads blocked).
- 34e the reword, then B1, the fake driver all-ran and GS (a pass row on the new CF) → `no_verdict file_hash`.
- 34f MT line 2's check_sha256 replaced by 64 zeros → `no_verdict check_hash QA-ACME-02`.
- 34g a fourth line = HL(QA-ACME-01, pass, "", "") with its id set to `QA-ACME-99` → `no_verdict id_set`.
- 34h B2, the fake driver all-ran and GS (a pass row on build `1234567`) → `no_verdict stale_picks QA-ACME-01`.
- 34i from G1 and PREP: PICK(QA-ACME-01, pass) and PICK(QA-ACME-02, pass) → `no_verdict missing_pick QA-ACME-03`; PICK(QA-ACME-02, pass) and PICK(QA-ACME-03, pass) → `missing_pick QA-ACME-01`; PICK(QA-ACME-02, pass) alone → `missing_pick QA-ACME-01`; MT an empty file → `missing_pick QA-ACME-01`.
- 34j neighbour pairs: 34a's reword row (staging_not_green before file_hash); 34e plus 34g's line → `file_hash`; 34g plus 34f's edit → `id_set`; 34h plus 34f's edit → `check_hash QA-ACME-02`; 34h with MT's line 3 removed → `stale_picks QA-ACME-01`.
- 34k GM on rows 34a, 34b, 34c (with MT) and 34d–34j → exit 1, Δ(mike-test) = 1, status fail, report first line equal to the direct call's.
- 34l `RUN(1)/QA-ACME-02.png` rewritten in place as `x` plus LF → RING2 exits 0 with C-STAGE-35a's first line.
- 34m CF = CHECKS_A with the QA-ACME-02 table moved first (FH′ = that file's sha256); G1, PREP, PICK(QA-ACME-03, pass) with `--checks-sha256` FH′ → `no_verdict missing_pick QA-ACME-02` (CF order, not sorted order).

**B_f.** `C-STAGE-34.qa-ring2.json`: rows 34a–34m with steps and `expect` {exit, first, delta, status}. Mutants: R-STAGE-08's tests before the staging test (34a's reword row prints `file_hash`); the staging test on the row's status alone (34a's RJ row and 34d exit 0); a missing id read as `id_set` (34i); stale_picks skipped (34h exits 0); only present lines checked (34i exits 0); ids sorted (34m names QA-ACME-01); every evidence file re-hashed (34l exits 2).

**B_o.** A ring 2 that trusts the latest staging row's status passes picks made against a check file edited after staging ran; 34a's reword row catches it.

**Tautology notes.** Each row changes one input after a clean P3, so the code follows from K34 alone; 34j's pairs pin the order the same way C-STAGE-31's do. 34c's HL lines make the picks valid in every other way, so only the missing row refuses.

**Today.** Red: QC absent. Red-today pair: 34i.

#### C-STAGE-35 · Ring 2's counts add up, every false positive carries a name, and the row holds three inputs and no model

Covers: R-STAGE-23, R-STAGE-26 (E-STAGE-08, E-STAGE-09, E-STAGE-10).

**Predicate.** With no refusal of C-STAGE-34, ring 2's first line reads exactly `qa: ring=2 checks=<n> pass=<p> fail=<f> blocked=0 sha=<short(FH)> false_positive=<fp>`, counted over the latest MT line per CF id, finding first: fp = finding `false_positive` whatever the answer, else p = answer `pass` with no finding (the key absent or the string `""`; any other value, whatever its JSON type, is a finding: `"none"`, `"x"`, `false`, `0`, `[]` and `{}` each count as one), else f = every other line (answer `fail`, any answer that reads other than `pass`, or a `pass` that carries a finding), so p + f + fp = n. This reads R-STAGE-23's "exits 0 only when every file check's latest line answers `pass` with no finding" with the finding tested by value, never by truthiness. The finding lines consist of exactly one `false_positive <id>` per fp line and one `owner_fail <id>` per f line, never both for one id. It exits 0 iff p = n, else 1. Through GM the run adds one `mike-test` row: status pass iff exit 0, inputs exactly CF, BJ and MT with their sha256 now, model null.

**Formal.** first = `qa: ring=2 checks={n} pass={p} fail={f} blocked=0 sha={short(FH)} false_positive={fp}` ∧ fp(i) ⇔ finding(i) = `false_positive`, p(i) ⇔ ¬fp(i) ∧ answer(i) = `pass` ∧ finding(i) ∈ {absent, `""`}, f(i) ⇔ ¬fp(i) ∧ ¬p(i), and p + f + fp = n ∧ set(finding lines) = {`false_positive i` | fp(i)} ∪ {`owner_fail i` | f(i)} ∧ (exit = 0 ⇔ p = n).

**Scope.** RING2 and GM after G1 and PREP on CHECKS_A unless a row says otherwise.

**Min class.** E3 + E1; E2 for the row (status, inputs, model).

**Violation.** A count that does not match the lines, a sum other than n, a missing or extra finding line, both kinds for one id, a pass line with a `false_positive` finding counted as a pass, a pass line with any other finding (a string such as `"none"`, or a JSON `false`, `0`, `[]` or `{}`) counted as a pass, exit 0 beside a fail or false positive, or a row with another input set or a model.

**Check.**
- 35a P3, then GM → exit 0, Δ(mike-test) = 1, status pass, inputs exactly CF, BJ and MT with their sha256 now, model null; first line exactly `qa: ring=2 checks=3 pass=3 fail=0 blocked=0 sha=dc5381ca0a05 false_positive=0`; no finding lines.
- 35b PICK(QA-ACME-01, fail) with `--note 'wrong total'`, PICK(QA-ACME-02, fail) with `--note 'wrong status'`, PICK(QA-ACME-03, pass) → first line `qa: ring=2 checks=3 pass=1 fail=0 blocked=0 sha=dc5381ca0a05 false_positive=2`; finding lines exactly `false_positive QA-ACME-01` and `false_positive QA-ACME-02`; no `owner_fail`; exit 1; through GM a fail row.
- 35c PICK(QA-ACME-01, pass), PICK(QA-ACME-02, pass), then HL(QA-ACME-03, fail, `wrong count`, "") → `qa: ring=2 checks=3 pass=2 fail=1 blocked=0 sha=dc5381ca0a05 false_positive=0`; finding lines exactly `owner_fail QA-ACME-03`; exit 1.
- 35d FP, then PICK(QA-ACME-02, pass) → exit 0 with 35a's first line; P3, then PICK(QA-ACME-02, fail) with `--note x` → `pass=2 fail=0` and `false_positive=1` on the first line, exit 1.
- 35e CF = CHECKS_12: G1, PREP, then PICK pass for each of the twelve ids (FH and CH taken from that file) → `qa: ring=2 checks=12 pass=12 fail=0 blocked=0 sha=<short of its sha256> false_positive=0`, exit 0.
- 35f every row: the first line's p + f + fp = n with blocked = 0, and the count of finding lines equals f + fp.
- 35g PICK(QA-ACME-01, pass), PICK(QA-ACME-02, pass), then HL(QA-ACME-03, pass, "", false_positive) → `qa: ring=2 checks=3 pass=2 fail=0 blocked=0 sha=dc5381ca0a05 false_positive=1`; finding lines exactly `false_positive QA-ACME-03`; exit 1. The finding decides first: the line counts as a false positive, never as a pass.
- 35g2 PICK(QA-ACME-01, pass), PICK(QA-ACME-02, pass), then HL(QA-ACME-03, pass, "", `x`) (a pass with a finding other than `false_positive`) → exit non-zero and no `qa: ring=2 checks=3 pass=3 …` line (35a's first line). The row pins only the exit and the absence of the all-pass line, because R-STAGE-23 names no output line for this shape; the Formal counts it in f (`owner_fail QA-ACME-03`), and 35h pins that count for the finding values below.
- 35g3 the same picks, then HL(QA-ACME-03, `ok`, "", "") (an answer that reads other than `pass`) → exit non-zero and no 35a first line; the same unpinned output as 35g2.
- 35h PICK(QA-ACME-01, pass), PICK(QA-ACME-02, pass), then a hand line for QA-ACME-03 with answer `pass` and a `finding` whose JSON value is, in one row per sub-case, (i) `false`, (ii) `0`, (iii) `[]`, (iv) `{}` (the line is HL(QA-ACME-03, pass, "", "") with its `finding` value swapped, in canonical JSON) → in each sub-case the finding lines exactly `owner_fail QA-ACME-03`, the first line `qa: ring=2 checks=3 pass=2 fail=1 blocked=0 sha=dc5381ca0a05 false_positive=0`, exit 1; the same row through GM adds one fail row. A falsy-looking finding is still a finding: `p(i)` needs the key absent or `""`, so none of the four reads as a pass. A string finding other than `false_positive` (`"none"`, `"x"`) takes the same path, through 35g2's weaker pin.

**B_f.** `C-STAGE-35.qa-ring2.json`: rows 35a–35g (35g2 and 35g3 included) and 35h (four sub-cases) with steps and `expect` {exit, first, findings, row}. Mutants: a stop at the first fail (35b prints one line); `owner_fail` beside `false_positive` (35b); fp counted inside fail (35b prints `fail=2`); the earliest line per id (35d); sha from another file or the whole hash (35a); RJ among the inputs or `--model` passed (35a); `blocked=` counting anything (35f); a pass line with a `finding=false_positive` counted as a pass (35g); finding-read-by-truthiness (`answer == "pass" and not finding`, so a finding of `false`, `0`, `[]` or `{}` reads as none; gets through at 35h, all four sub-cases, rc 0, first line `pass=3 fail=0`); pass-with-any-finding-counted-as-pass (gets through at 35g2, rc 0).

**B_o.** A ring 2 that returns at the first `fail` line names one false positive per run, so the owner's other misses surface one session at a time; 35b's two lines catch it.

**Tautology notes.** Counts follow from the picks the setup makes; the test writes 35c's line by hand because record cannot make an `owner_fail` (R-STAGE-26). The staging rerun that refuses `false_positive_unaddressed` belongs to C-STAGE-24. 35h's four finding values are the ones a truthiness test reads as "none"; 35g2's string `x` is truthy, so only 35h separates a value test from a truthiness test. The test writes 35h's line by hand with the finding's JSON type kept (`json.dumps` of the value, not its string form).

**Today.** Red: QC absent. Red-today pair: 35a. 35h also reads red on the merged build at `ceaf6f3`: a hand line with finding `false` counts as a pass (reproduced 2026-11-30).

#### C-STAGE-36 · Zero checks never pass either ring

Covers: R-STAGE-04, R-STAGE-23 (E-STAGE-02, E-STAGE-08, E-STAGE-09).

**Predicate.** When CF holds no `[[check]]` table, `--ring 1` and `--ring 2` each exit 2 with first line exactly `no_verdict zero_checks`, before any other test (the false-positive test, the results refusals, the staging test and R-STAGE-08's tests). Through GS or GM the run adds one fail row whose report opens with that line. No stdout line starts `qa: ring=`.

**Formal.** |checks(CF)| = 0 ⇒ ∀ ring ∈ {1, 2}: exit = 2 ∧ first = `no_verdict zero_checks` ∧ ¬∃ line ∈ stdout: line starts `qa: ring=`.

**Scope.** CF0 = CF with the top keys only (as in C-STAGE-06g); CF0X = CF0 plus three exempts (R-ACME-01 to 03, each with a reason).

**Min class.** E3 + E1; E4 for the fail row.

**Violation.** Exit 0 or 1, another first line, a `qa: ring=` line, or no fail row through the gate.

**Check.**
- 36a CF = CF0, B1, the fake driver all-ran (RJ with no results lines, EJ with no files) → `QC --repo REPO --slug acme --ring 1` exits 2, first line `no_verdict zero_checks`; GS → exit 1, Δ(staging) = 1, status fail, report first line the same. The same with CF0X.
- 36b CF = CF0, B1, the fake driver all-ran, HPR (a pass row ring 1 could never give), MT an empty file → RING2 exits 2 with first line `no_verdict zero_checks`; GM → exit 1, Δ(mike-test) = 1, status fail. The same with CF0X.
- 36c G1, PREP and P3 on CHECKS_A, then CF replaced by CF0 → the ring 1 call and RING2 each print `no_verdict zero_checks` (not `stale`, `file_hash`, `id_set` or `staging_not_green`); the same with CF0X.
- 36d every row: no stdout line starts `qa: ring=`.

**B_f.** `C-STAGE-36.qa-ring1.json`: rows 36a–36d. Mutants: `all([])` as ring 2's pass test (36b exits 0 with `checks=0`); ring 1 reading zero results as a clean run (36a exits 0); zero_checks after R-STAGE-08's tests (36c prints `file_hash` or `id_set`); exempts counted as checks (36a's CF0X variant).

**B_o.** Python's `all()` over an empty list reads True, so "every check's latest line answers `pass`" holds with no checks at all; 36b catches it.

**Tautology notes.** 36b needs a hand-written pass row, since ring 1 itself refuses zero checks; it proves ring 2 refuses on its own. prepare on CF0 gives no verdict, so its output there stays unpinned.

**Today.** Red: QC absent. Red-today pair: 36a.

### 1.9 The workflow: the qa arg and the four phases

Setups used from here on, beside §0.3 and §0.4:
- WL(over) = a W-live run (§0.4) whose args equal the §0.4 defaults with `over` applied. `over` may hold the key `qa`, which replaces the default value, and the key `modes` = {br, qa, drv} (default {ok, full, all-ran}), which picks the BR mode, the qa inspector's fake mode and the fake driver's mode (§0.3). A key set to the marker ABSENT leaves that arg out of the run. Inside one case REPO persists across WL calls: a later call finds the earlier call's ledger, `.truth/` tree and files.
- RET = the record's `returned`; THREW = its `threw`, `threw_name` and thrown message; CALLS = its `calls`. A deliberate throw = `threw` true with `threw_name` outside NOT_DELIBERATE (the tuple of `test_truth_gate_workflow.py`).
- A relay call = a call whose schema lists `process_exit`; CMD(c) = its command (the prompt text after the last blank line); TOK(c) = CMD(c) split on whitespace. An agent step = any other call. A test names a call by its command or prompt text, never by its label or phase title.
- GATE(s) = the relay calls whose TOK holds `gate_phase.py` and the adjacent pair `--stage` `s`, without `--resume-only`; PROBE(s) = the same with `--resume-only`. QCALL(m) = the relay calls whose TOK holds `qa_check.py` and the mode m (`--ring 1` = two adjacent tokens); QOCALL(m) = the relay calls whose TOK holds `qa_owner.py` and the word m.
- INSQ = the agent steps whose prompt names `-qa-checks-inspection.md`; INSS = those naming `-spec-inspection.md`; DRV = those naming `results.json`; BRD = those naming `build-read.json`.
- NOQA = WL with `qa` set to ABSENT. PW₀ = PW's base text (§0.4), run by the same stub with the same args.
- THROWS = a deliberate throw whose message starts `pipeline: qa:` followed by a non-blank reason, with CALLS, `phases` and `workflow_calls` empty and RET null.
- named(tok, F) = the token resolves to the file F: tok, joined to REPO when relative and normalised with `posixpath.normpath`, equals F's absolute path.
- Driver start snapshot = `@OUT@/driver-start.json` (outside REPO), which the fake driver writes as it starts: it lists which of RJ, EJ and RN exist at that moment.
- RED_LINT = SP with the trailing words ` (edited)` added to R-ACME-01's `Pass/fail:` line, written before the run. SC stays green on it (structure only) and the lint of C-STAGE-07 reads `spec_moved QA-ACME-01`, so the spec phase reads green and qa-checks reads red.

#### C-STAGE-37 · The qa arg refuses a bad shape before any agent runs, and a good one passes

Covers: R-STAGE-28 (E-STAGE-10).

**Predicate.** With `qa` present (§0.1), PW throws a deliberate Error whose message starts `pipeline: qa:` before any agent call, any `workflow()` call and any `phase()` call, for each of: a value that does not form a plain object (the message reads exactly `pipeline: qa: must be a plain object`); a missing `commit`; a `commit` that is no string or does not match `^[0-9a-f]{7,40}$`; a `checks` value that is no string, reads absolute, blank, leaves the repo once PW collapses `.` and `..`, lies under `.truth/`, or equals SP, a design entry or the spec inspection report once PW collapses `.` and `..` the same way (`./docs/specs/acme-spec.md` names SP); a `config` value that is no string, reads absolute, blank, leaving the repo, or equal to SP, a design entry or the spec inspection report once PW collapses `.` and `..` the same way (the spec's refusal list reads "a path equal to the spec, a design entry or the inspection report" for every path key; only the `.truth/` refusal skips `config`, because its default `.truth/qa.toml` lies there); a `tier` outside `A`, `B` and `C` (blank and any non-string included); an unknown key. A well-formed `qa` passes validation and the run starts.

**Formal.** valid(c) ⇔ typeof c = string ∧ c ~ `^[0-9a-f]{7,40}$`; bad(p) ⇔ typeof p ≠ string ∨ p blank ∨ p absolute ∨ collapse(REPO/p) leaves REPO ∨ collapse(REPO/p) = collapse(REPO/f) for f ∈ {SP, DS, the spec inspection report} ∨ (key = checks ∧ collapse(REPO/p) lies under `.truth/`); THROWS(q) ⇔ q ∉ plainObject ∨ ¬valid(q.commit) ∨ (`checks` ∈ q ∧ bad(q.checks)) ∨ (`config` ∈ q ∧ bad(q.config)) ∨ (`tier` ∈ q ∧ q.tier ∉ {A, B, C}) ∨ keys(q) ⊄ {commit, checks, config, tier}; ¬THROWS(q) ⇒ |CALLS| ≥ 1.

**Scope.** WL runs (§0.4) with `qa` replaced. Non-string rows hold one number or one array per key, and `null`, `true` and one empty object for `checks` and `config`, and `null` for `tier` (the arrays, `true` and the object read as a good value once coerced with `String()`; `null` reads as a good value once it falls back to the default, whether by `String()` or by `?? default`); they follow open question 6. The alias rows (`./` and `..` segments naming SP, DS or the spec inspection report) follow open question 7. The upper-case commit row `ABCDEF1` follows open question 9. A `config` equal to SP, a design entry or the spec inspection report throws, plain or written with a `.` or `..` segment (seven 37d rows: the three plain paths and the four aliases; the spec's refusal list names a path equal to those files and does not limit the list to `checks`; open question 7). Pinned as good rows (37f): a `config` under `.truth/` (its default lies there), and a `checks` value that names the qa-checks inspection report `docs/inspections/acme-qa-checks-inspection.md` (the Formal refuses the spec inspection report only; open question 7). Unpinned: a `commit` or `tier` of another non-string shape (`null`, a boolean or an object for `commit`; a boolean or an object for `tier`).

**Min class.** E3 (PW under the W-live stub) + E1 (the exact message).

**Violation.** A call, a `phase()` or a `workflow()` call before the throw; no throw on a bad row; a throw on a good row; a message without the prefix, with a blank reason, or other than the exact text for a non-object; a throw named in NOT_DELIBERATE.

**Check.**
- 37a `qa` = each of `"x"`, `""`, `1`, `0`, `true`, `false`, `[]`, `["a"]`, `null` → THROWS, and the message equals `pipeline: qa: must be a plain object`.
- 37b `qa` = `{}`, and `{commit: v}` with v = `zz`, `abcdef` (six digits), `abcdeg1`, `ABCDEF1` (upper case; open question 9), 41 hex digits, ` abcdef1`, `abcdef1` plus LF, an empty string, `zz1234567zz`, the number `1234567`, the array `["abcdef1"]` → each THROWS.
- 37c `{commit: "abcdef1", checks: v}` with v = `/abs/acme-checks.toml`, `../x.toml`, `docs/../../x.toml`, an empty string, three spaces, `.truth/x.toml`, `docs/../.truth/x.toml`, SP's path `docs/specs/acme-spec.md`, DS's path, `docs/inspections/acme-spec-inspection.md`, the four aliases `./docs/specs/acme-spec.md`, `docs/qa/../specs/acme-spec.md`, `./docs/design/acme-design.md` and `./docs/inspections/acme-spec-inspection.md`, the array `["docs/qa/acme-checks.toml"]`, `null`, `true` and the empty object `{}` → each THROWS.
- 37d `{commit: "abcdef1", config: v}` with v = `/abs/qa.toml`, an empty string, three spaces, `../qa.toml`, `docs/../../qa.toml`, SP's path `docs/specs/acme-spec.md`, DS's path `docs/design/acme-design.md`, `docs/inspections/acme-spec-inspection.md`, the four aliases `./docs/specs/acme-spec.md`, `docs/qa/../specs/acme-spec.md`, `./docs/design/acme-design.md` and `./docs/inspections/acme-spec-inspection.md`, the array `["conf/stage.toml"]`, `null`, `true` and the empty object `{}` → each THROWS.
- 37e `{commit: "abcdef1", extra: 1}`, `{commit: "abcdef1", Tier: "A"}`, and `{commit: "abcdef1", tier: v}` with v = an empty string, `D`, `a`, `AB`, the array `["A"]` and `null` → each THROWS (the tier rows follow open question 2 of §4).
- 37f no throw and |CALLS| ≥ 1 for `{commit: "abcdef1"}`; a 40-digit commit; `{commit: "abcdef1", checks: "docs/qa/acme-checks.toml", config: ".truth/qa.toml", tier: "A"}`; `{commit: "abcdef1", checks: "qa-files/acme-checks.toml", config: "conf/stage.toml", tier: "B"}`; `{commit: "abcdef1", checks: "docs/qa/acme.truth-checks.toml"}`; `{commit: "abcdef1", checks: "docs/inspections/acme-qa-checks-inspection.md"}` (the Formal refuses the spec inspection report only; open question 7).
- 37g control: the args of 37a with `qa` = `{commit: "abcdef1"}` → |CALLS| ≥ 1 and `phases` non-empty, so the empty observations of 37a–37e come from a working harness.

**B_f.** `C-STAGE-37.workflow.json`: rows 37a–37g with the `qa` value and `expect` {threw, message (exact or prefix), calls (0 or ≥ 1)}. Mutants: validation placed after the formula-probe relay or after the spec phase (37a–37e show a non-empty CALLS); `typeof qa === 'object'` as the shape test (37a's `null` row gets no deliberate throw, the `[]` row the wrong reason or none); a truthiness test on `A.qa` (the rows `""`, `0`, `false` and `null` start the run); an unanchored commit regex (the rows ` abcdef1`, `abcdef1` plus LF, 41 digits and `zz1234567zz` pass); a case-blind commit regex (`/^[0-9a-f]{7,40}$/i`: the row `ABCDEF1` passes); a lower bound of 4 or an upper bound of 64; a validator that throws on every value (37f and 37g read red); `.includes('.truth')` as the under-`.truth/` test (37f's `acme.truth-checks.toml` row throws); the path tests run before PW collapses `..` (37c's `docs/../.truth/x.toml` row passes); `tier` matched without case (37e's `a` row passes); the equality with SP, a design entry or the report tested on the raw string, before PW collapses it (the four alias rows of 37c pass); `String()` applied to the commit, the path or the tier before its test (the eleven non-string rows of 37b to 37e whose coerced text reads as a good value pass: the number and the array of `commit`, and the array, `null`, `true` and the object of `checks` and of `config`, and the array of `tier`; `String(null)` is `"null"`, a path that stays in the repo); a `checks` or `config` read as `qa.x ?? default` (the rows `checks` = `null` and `config` = `null` read as the default path and pass); a `tier` read as `qa.tier ?? 'A'` (the row `tier` = `null` runs tier A); the SP, design-entry and report equality left off `config` (`config-accepts-input`: the two 37d rows with `config` = SP and `config` = the spec inspection report pass validation and start the run); the config check run over the spec and the report only, with the design entries left off (`config-skips-design`: the 37d rows with `config` = DS and `config` = `./docs/design/acme-design.md` pass validation and start the run); the config equality tested on the raw string, before PW collapses it (`config-equal-without-collapse`: the four alias rows of 37d pass); the qa-checks inspection report refused as a `checks` value (the 37f row with `checks` = `docs/inspections/acme-qa-checks-inspection.md` throws). All 26 mutant ids: `accepts-bad-value`, `blank-reason`, `bound-high-64`, `bound-low-4`, `case-blind-commit`, `checks-refuses-qa-report`, `config-accepts-input`, `config-equal-without-collapse`, `config-skips-design`, `equal-without-collapse`, `includes-dot-truth`, `late-after-phase`, `late-after-probe`, `late-after-spec`, `no-prefix`, `nullish-default-path`, `nullish-default-tier`, `other-exact-text`, `path-before-collapse`, `regex-unanchored`, `string-coercion`, `throws-on-everything`, `tier-without-case`, `truthy-test`, `typeerror-throw`, `typeof-object`.

**B_o.** A PW with the validator moved below the first relay: the relay fires before the throw, so 37a's CALLS holds one entry and the row reads red.

**Tautology notes.** An empty CALLS passes vacuously when the stub fails to start; 37g shows the same harness running a valid `qa`. A test on the message alone would accept a TypeError whose text starts with the prefix; `threw_name` and NOT_DELIBERATE exclude it. A validator that throws on every `qa` passes 37a–37e and fails 37f and 37g. A guard that coerces a number or an array into a commit, a path or a tier reads green on a test of strings only; the five non-string rows turn it red (`string-coercion`). A guard that compares a path with SP before collapsing it reads green on the plain rows; the four alias rows turn it red (`equal-without-collapse`), and the four alias rows of 37d do the same for `config` (`config-equal-without-collapse`). A `config` check that leaves the design entries out reads green on the SP and report rows; the two design rows of 37d turn it red (`config-skips-design`). Prompt text and labels play no part.

**Today.** Red: PW reads no `qa` key, so every refusal row starts the run (CALLS non-empty, no throw). 37f and 37g hold at base. Red-today pair: 37a.

#### C-STAGE-38 · The driver step and the build call carry the spec's tokens, name no adapter, and follow a custom check-file or config path

Covers: R-STAGE-13, R-STAGE-28 (E-STAGE-05, E-STAGE-10).

**Predicate.** In a W-live run with qa: (1) the one DRV step of a first run holds a prompt that names the config key `staging.driver`, the adapters folder (a prompt token that normalises to the `adapters` folder beside `scripts_dir`), the key `timeout_s`, the number `900`, the word `delete` with each of `staging/results.json`, `staging/evidence.json` and `run.json`, and the words `timeout` and `header` (a run that ends by timeout leaves no results header and no `results.json`). (2) No prompt and no command of the run names an adapter: none holds `openclaw`, nor the stem of any `*.md` file of the real adapters folder other than `README`; and PW's text holds no `openclaw`. (3) The `--build` relay's TOK holds `--commit` followed by `qa.commit` as given (a 7-digit and a 40-digit commit both), `--repo REPO` and `--slug acme`. (4) With `qa.checks` set, every QCALL and every gate that takes the check file names that file and not the default path; with `qa.config` set, the `--build` call names that config. (5) `owner_list` lists the checks of the file the staging row holds, whichever path that file has.

**Scope.** WL runs. For 38e–38h CF sits at `qa-files/acme-checks.toml` and `docs/qa/acme-checks.toml` holds the decoy a row names; for 38g CFG_A sits at `conf/stage.toml`. The stems come from `ls skills/pipeline/adapters` at test time (README excluded). The run's end after a 40-digit commit stays unpinned; only the command counts.

**Min class.** E3 (the real PW under W-live) + E1 (the static grep).

**Violation.** A DRV prompt missing a token of (1); an adapter name in any prompt or command, or in PW's text; a `--build` command without the commit as given; a QCALL, gate or `--build` that names the default path or config while a custom one stands in the arg; an `owner_list` that names the decoy's checks.

**Check.**
- 38a WL with the defaults → |DRV| = 1; the prompt holds every token of (1); `900` stands as its own token; a token normalises to `@OUT@/plug/skills/pipeline/adapters`.
- 38b over the same run: no agent step's prompt and no CMD holds `openclaw`, `fake`, or any stem read from the real adapters folder other than `README` (case-insensitive); every BRD prompt holds `build-read.json` and no adapter name.
- 38c static: `grep -c openclaw skills/pipeline/scripts/pipeline.workflow.js` prints 0.
- 38d WL with `qa.commit` = `abcdef1`, then on a fresh REPO a 40-digit commit → QCALL(`--build`) holds `--commit` and the next token equals the commit as given, each time.
- 38e CF at `qa-files/acme-checks.toml`, no file at the default path, WL with `qa.checks` set to that path → `stopped_at` `mike-test`, `error` `waiting_for_owner`; GATE(qa-checks) holds two `--input` pairs, named(CF) then named(SP); every QCALL holds `--check-file` followed by a token named(CF); GATE(staging)'s first `--input` names CF; no command holds `docs/qa/acme-checks.toml`.
- 38f (i) the default path holds CHECKS_A minus QA-ACME-03 (lint red) and the custom path CHECKS_A → the run reaches `waiting_for_owner`; (ii) the default path holds CHECKS_A and the custom path CHECKS_A minus QA-ACME-03 → `stopped_at` `qa-checks`, that entry's status `fail`, no `staging` entry, GATE(staging) empty, and the row's stored inputs, read by path and not by position (the ledger stores them sorted by path), include the custom file and do not include `docs/qa/acme-checks.toml`.
- 38g `.truth/qa.toml` removed, CFG_A at `conf/stage.toml`, WL with `qa.config` set to that path → `waiting_for_owner`; QCALL(`--build`) holds `--config` followed by a token named(`conf/stage.toml`). The same run with a decoy `.truth/qa.toml` that sets `[staging] driver = "README"` → the same result.
- 38h CF at the custom path (CHECKS_A), a decoy at the default path (CHECKS_A with its ids renamed QA-ACME-71 to 73) → RET.`owner_list` holds `QA-ACME-01`, `QA-ACME-02` and `QA-ACME-03` and no `QA-ACME-7`.

**B_f.** `C-STAGE-38.workflow.json`: rows 38a–38h with args, files and `expect`. Mutants: a DRV prompt without `staging.driver`, `timeout_s`, `900`, the adapters folder, the delete rule or the timeout rule (38a); a prompt or command that names `openclaw` (38b, 38c); `--commit` cut to seven digits or dropped (38d); the custom check file ignored by the lint, by `--build`, by the staging gate or by `prepare` (38e, 38f, 38h); the custom config ignored (38g). All 27 mutant ids: `build-read-prompt-names-an-adapter`, `build-read-target-renamed`, `command-names-openclaw`, `commit-cut-to-seven`, `commit-dropped`, `config-default-path-named`, `custom-check-file-ignored-by-build`, `custom-check-file-ignored-by-lint`, `custom-check-file-ignored-by-prepare`, `custom-check-file-ignored-by-staging-gate`, `custom-config-ignored`, `drv-prompt-no-900`, `drv-prompt-no-adapters-folder`, `drv-prompt-no-delete-rule`, `drv-prompt-no-staging-driver`, `drv-prompt-no-timeout-rule`, `drv-prompt-no-timeout_s`, `owner-list-first-check-missing`, `owner-list-holds-decoy-ids-too`, `owner-list-null`, `owner-list-second-check-missing`, `owner-list-third-check-missing`, `prompt-names-fake`, `prompt-names-openclaw`, `pw-text-names-openclaw`, `row-stores-both-check-files`, `row-stores-only-the-default-file`.

**B_o.** A PW whose DRV prompt reads `run adapters/openclaw.md`: 38b and 38c read red.

**Tautology notes.** Prompt rows guard words only; they cannot show that an agent obeys the rule. C-STAGE-40 observes the disk state at the driver's start, and its `killed-disobedient` row pins the outcome when the agent ignores the rule. A custom path that equals the default would pass without following the arg; 38e deletes the default and 38f plants a decoy in both directions. named() resolves tokens, so `./qa-files/acme-checks.toml` passes and a token that merely contains the name does not. How QO learns a custom path stays the build's choice (open question 1); 38h pins what the workflow returns only.

**Today.** Red: PW ignores qa, so no DRV step and no `--build` call exist. 38c holds at base. Red-today pair: 38a.

#### C-STAGE-39 · The four qa phases run in the spec's order, and any earlier stop ends the run before staging

Covers: R-STAGE-29 (E-STAGE-10, E-STAGE-08).

**Predicate.** In a W-live run with qa (tier A), `qa-checks` and `qa-checks-inspection` run after `spec-inspection` and before `dashboard-match`; `staging` then `mike-test` run after the last base phase (`dashboard-match`, or the last truth phase when `truth` stands in the args; with `infra` or `codebase` in the args, the last of their phases that the run reaches, `Infra proof` or `Codebase`; the rows below pass none of `build_page`, `infra` and `codebase`, and where the qa entries sit against `dashboard-lint` stays unpinned). Let O = PW₀ run with the same args minus `qa` (the oracle). RET.`phases`, filtered to O's phase names, equals O's `phases` on `phase`, `status`, `skipped` and `error` (`row_id` aside), in the same order. The entries the qa run adds equal exactly `qa-checks`, `qa-checks-inspection`, `staging` and `mike-test`: the first two right after `spec-inspection`, the last two at the end, in that order. A qa run reaches `staging` only when O's `stopped_at` = null and both qa-checks entries read `pass`. A stop of O before the qa phases (`spec`) ends the qa run the same way, with no qa entry, no QCALL and no INSQ. A red `qa-checks` row gives `stopped_at` `qa-checks` with no `qa-checks-inspection` entry; a red `qa-checks-inspection` row gives `stopped_at` `qa-checks-inspection`; a red `dashboard-match` gives `stopped_at` `dashboard-match`. After any of these stops no `--build` call, no DRV step, no GATE(staging) and no `mike-test` entry exist. Inside staging BRD runs first, QCALL(`--build`) second and DRV last. A refused `--build` ends the run with `stopped_at` `staging`, a `staging` entry whose `row_id` = null and whose `error` holds the refusal's reason word, and no staging row. A red staging row gives `stopped_at` `staging`, no `mike-test` entry, no QOCALL(`prepare`) and an `owner_list` that does not read as a string. The `qa` arg adds the key `owner_list` and the four entries to the result and changes no other key: `slug`, `spec` and `models` equal O's, and each entry holds exactly the keys `phase`, `row_id`, `status`, `skipped` and `error`.

**Scope.** WL runs. dashboard false (the §0.4 W-live default) with `truth` absent or TRUTH_A; dashboard true on SPEC_A, which holds no formula, so the live checker gives exit 2 `no_formulas` and a red row; DASH_OK = WL with dashboard true in which the relay whose TOK holds `dashboard_match.py` answers from a canned table (the fields the base's `isVoid` and `keep` read: `process_exit` 0, `exit` 0, `slug`, `stage` `dashboard-match`, `mode` `checker`, a `row_id`, status `pass`) and runs no command, while every other call runs as in W-live. REPO0 = the REPO recipe without the codebase seed. Unpinned: the titles `phase()` receives for the new phases, whether `owner_list` reads `null` or stays absent on a stop before staging, and the order of the BRD step against the qa gates.

**Min class.** E3 + E4 (the entries and the row counts together).

**Violation.** Another entry order, an extra or missing entry; a qa call after a stop that must end the run; GATE(staging), `--build` or DRV after a red or refused earlier phase; DRV or `--build` before BRD; a string `owner_list` after a red staging; a changed key; a `staging` entry with a `row_id` after a refusal.

**Check.**
- 39a WL with the defaults → `phases` names, in order: `spec`, `spec-inspection`, `qa-checks`, `qa-checks-inspection`, `dashboard-match` (status `not_run`), `staging`, `mike-test` (seven entries, T4); `stopped_at` `mike-test`, its `error` `waiting_for_owner`; the GATE calls appear in CALLS in the order `spec`, `spec-inspection`, `qa-checks`, `qa-checks-inspection`, `staging`; Δ(qa-checks) = Δ(qa-checks-inspection) = Δ(staging) = 1.
- 39b WL with `truth` = TRUTH_A → the entries of O in O's order (the four truth entries after `dashboard-match`), the two qa-checks entries right after `spec-inspection`, `staging` and `mike-test` after the last truth entry; `stopped_at` `mike-test`.
- 39c dashboard true with SPEC_A, live → `stopped_at` `dashboard-match`; entries `spec`, `spec-inspection`, `qa-checks`, `qa-checks-inspection`, `dashboard-match` (status `fail`); no `staging` entry; no QCALL(`--build`), no DRV. DASH_OK without `truth` → `stopped_at` `mike-test`; DASH_OK with TRUTH_A → the same, with `staging` after the truth entries.
- 39d-i dashboard false, SP emptied before the run → the formula probe throws `zero_requirements` in PW₀ and in the qa run, so both runs throw the same error before any spec gate: RET null, no qa entry, no QCALL, |INSQ| = 0. 39d-ii a spec gate reads fail (`d2`: no `Pass/fail:` line, dashboard false; `d3`: SP emptied, dashboard true) → `stopped_at` `spec`, the one spec entry equal to O's; no qa entry, no QCALL, |INSQ| = 0.
- 39e RED_LINT → `stopped_at` `qa-checks`; the entry's status `fail` with a `row_id`; no `qa-checks-inspection` entry; |INSQ| = 0; no QCALL(`--build`), no DRV, no GATE(staging).
- 39f modes.qa = `omit-fail`, and in a second run `bad-02` → `stopped_at` `qa-checks-inspection`; that entry's status `fail`; no QCALL(`--build`), no DRV, no GATE(staging).
- 39g REPO0 → `stopped_at` `staging`; the `staging` entry's `row_id` null and its `error` holds `no_codebase_row`; Δ(staging) = 0; |DRV| = 0; no `mike-test` entry. The same with the recipe's seed and modes.br = `other` → the `error` holds `build_mismatch`, the rest equal. On 39a's run, BRD's index < QCALL(`--build`)'s index < DRV's index.
- 39h modes.drv = `one-expect-fail` → `stopped_at` `staging`; the `staging` entry's status `fail` with a `row_id`; Δ(staging) = 1; no `mike-test` entry; |QOCALL(`prepare`)| = 0; RET.`owner_list` does not read as a string.
- 39i over 39a's run and its NOQA twin: keys(RET) ∖ keys(RET of NOQA) ⊆ {`owner_list`} and keys(RET of NOQA) ⊆ keys(RET); `slug`, `spec` and `models` equal; every entry of every row above holds exactly the five keys.

**B_f.** `C-STAGE-39.workflow.json`: rows 39a–39i with args, files and `expect`. Mutants: the qa phases placed after `dashboard-match` (39a, 39c); the qa tail reached on one return path only, for example inside `if (HAS_TRUTH)` or only after the dashboard-false branch (39b, 39c); `staging` run before the truth phases (39b); staging reached after a red `qa-checks` or `qa-checks-inspection` row (39e, 39f); `--build` after the driver step (39g); a refusal swallowed into a `pass` entry or followed by a staging gate call (39g); a red staging row followed by `prepare` (39h); an extra key in an entry or in the result (39i); `mike-test` listed before `staging`; a misspelled phase name. All 24 mutant ids: `build-after-driver`, `build-before-build-read`, `driver-before-build-read`, `entry-key-missing`, `extra-key-in-entry`, `extra-key-in-result`, `mike-test-after-red-staging`, `mike-test-before-staging`, `misspelled-phase-name`, `prepare-after-red-staging`, `qa-after-red-spec`, `qa-call-before-formula-probe`, `qa-checks-pass-with-no-row`, `qa-phases-after-dashboard-match`, `qa-tail-in-dashboard-false-only`, `qa-tail-in-has-truth-only`, `qa-tail-skipped-with-truth`, `refusal-swallowed-into-pass`, `staging-after-red-dashboard-match`, `staging-after-red-inspection`, `staging-after-red-qa-checks`, `staging-before-truth-phases`, `staging-gate-after-refusal`, `staging-pass-with-no-row`.

**B_o.** A PW whose qa tail sits inside `if (HAS_TRUTH)`: 39a returns five entries with no `staging`, and the row reads red.

**Tautology notes.** An entry can read `pass` with no row behind it; every `pass` entry of 39a pairs with a Δ(stage) = 1 and a GATE call. The oracle comes from PW₀'s own run, so a base change shows as a diff and no number copied into this file goes stale. A stop test passes vacuously when the stub stops every call; 39a shows the same REPO reaching `staging`. 39c's canned answer gives the dashboard-true green path without a formula-bearing spec; only that one relay stays canned. Phase titles stay unpinned, so tests read the gate commands and the entries.

**Today.** Red: PW₀ ignores qa, so 39a shows three entries (`spec`, `spec-inspection`, `dashboard-match`; read at `5271499`: `dashboard-lint` appears only with `build_page`) and no QC call; 39c's live row finds no qa entries before the red `dashboard-match`. 39d holds at base. Red-today pair: 39a.

#### C-STAGE-40 · A confirmed staging hit skips the run; every other case deletes the old results and reruns every check

Covers: R-STAGE-19 (E-STAGE-07).

**Predicate.** On a call after a run that passed staging, the workflow calls QCALL(`--build`) first, then PROBE(staging): the `gate_phase.py` command with `--stage staging`, the four `--input` values of C-STAGE-41 and `--resume-only`. An `input_missing` answer (exit 2, no row) counts as a miss, and so do a changed check file, a changed `build_id`, a changed `driver_version` and any edit of the results or manifest file, since the probe pins all four files by their bytes. A probe hit leads to QCALL(`--verify-evidence`). Only a hit whose verify call exits 0 skips the run: the `staging` entry reads `skipped` true with the `row_id` of the earlier row, and no DRV step, no GATE(staging) and no new row follow. Every other case (a miss, a probe that refuses, a verify exit 1 or 2) deletes `staging/results.json`, `staging/evidence.json` and any `run.json` first, then runs the driver over every check, then GATE(staging), and writes one row. A staging row never resumes into `mike-test`.

**Formal.** skip ⇔ probe = hit ∧ verify.exit = 0; ¬skip ⇒ (RJ, EJ, RN absent at the driver's start) ∧ |DRV| = 1 ∧ Δ(staging) = 1 ∧ RJ lists every id of CF.

**Scope.** Two or more WL calls on one REPO; the first with the defaults (all green, no picks). The deletion rule sits in R-STAGE-14 (the agent step) and in R-STAGE-19 (the workflow); both stand, so no row requires that the workflow alone deletes. The rows observe the disk at the driver's start and the outcome with a disobedient agent.

**Min class.** E3 + E4; E2 (the start snapshot and the on-disk state).

**Violation.** A second call that writes a row, runs DRV, or skips after a verify failure; a rerun that keeps an old file at the driver's start, covers a subset of the checks or writes no row; a stale result that reaches the gate; a skip after the check file, the build id, the driver folder, the results file or the manifest changed; a `mike-test` entry that reads `skipped` true.

**Check.**
- 40a call 2 with nothing changed → the `staging` entry `skipped` true with call 1's `row_id`; Δ(staging) = 0; |DRV| = 0; the order BRD, QCALL(`--build`), PROBE(staging), QCALL(`--verify-evidence`); the test then runs `qa_check.py --repo REPO --slug acme --verify-evidence` itself over the same tree and reads exit 0 with stdout `evidence ok files=<n>`, n = the file count of EJ; `stopped_at` `mike-test`, `error` `waiting_for_owner`.
- 40b one evidence `.png` of `staging/run-1/` deleted → the probe still hits; the verify call exits 1 with a `no_evidence <id>` line; DRV 1; the start snapshot lists none of RJ, EJ and RN; Δ(staging) = 1; the entry's `skipped` false with a new `row_id`; EJ now points into RUN(2).
- 40c `qa.commit` = `1234567` with modes.br = `other` (BJ's build_id becomes `1234567`) → a probe miss; DRV 1; Δ(staging) = 1.
- 40d the reword → a probe miss; DRV 1; Δ(staging) = 1 beside the new `qa-checks` and `qa-checks-inspection` rows.
- 40e RJ deleted → the probe answers exit 2 with `input_missing` and writes no row; then DRV 1 and Δ(staging) = 1; the later rows show RJ present.
- 40f modes.drv = `killed` after the reword → `stopped_at` `staging`, the entry's `error` `no_verdict no_header`, its `row_id` null; no GATE(staging); Δ(staging) = 0. A later call with `all-ran` → Δ(staging) = 1, status pass.
- 40g old green, the reword, modes.drv = `killed-disobedient` (it deletes nothing and writes nothing) → the same end as 40f: `no_verdict no_header`, no GATE(staging), Δ(staging) = 0, and RJ and EJ absent after the run. A workflow that leaves the deletion to the agent would find the old results in place and call the gate over them, so Δ(staging) = 1 and the row reads red.
- 40h after 40a's second call → the `mike-test` entry reads `row_id` null, `status` null, `skipped` false, `error` `waiting_for_owner`; Δ(mike-test) = 0; no GATE(mike-test) and no PROBE(mike-test).
- 40i after call 1, one byte `!` appended to `@OUT@/plug/skills/pipeline/adapters/openclaw.md` (the copy the run's `scripts_dir` names) → QCALL(`--build`) writes a BJ whose `driver_version` differs from call 1's, while `build_id` and CF stay; a probe miss; DRV 1; the start snapshot lists none of RJ, EJ and RN; Δ(staging) = 1; the entry's `skipped` false with a new `row_id`.
- 40j after call 1, RJ rewritten as the same JSON with a two-space indent (same content, other bytes) → a probe miss; DRV 1; the start snapshot lists none of RJ, EJ and RN; Δ(staging) = 1. 40k the same with EJ (every evidence file stays intact, so a verify call alone would exit 0).

**B_f.** `C-STAGE-40.workflow.json`: rows 40a–40k as call lists with `expect`. Mutants: the probe before `--build` (40a); a hit without the verify call, or a skip on any hit (40b); `input_missing` read as a hit or as a fatal error (40e); old files kept at the driver's start (40b, 40g); a rerun over the failed checks only (40b's row fails at ring 1 for want of the other results); a new row written on a skip (40a); a skip that ignores a changed `build_id` or a changed check-file hash (40c, 40d); a skipped `mike-test` entry (40h); a skip decided by the verify call alone, with no probe hit (40c, 40d, 40i, 40j and 40k each leave every evidence file intact); `gate-over-absent-results` (rows 40f, 40g: a gate call over absent results writes a fail row) and `stop-text-changed` (row 40f). All 14 mutant ids: `gate-over-absent-results`, `hit-without-verify`, `input-missing-as-hit`, `input-missing-fatal`, `new-row-on-skip`, `old-files-kept`, `probe-before-build`, `rerun-failed-only`, `skip-by-verify-alone`, `skip-ignores-build-id`, `skip-ignores-check-hash`, `skip-on-any-hit`, `skipped-mike-test`, `stop-text-changed`.

**B_o.** A PW that skips on any probe hit and never calls `--verify-evidence`: 40b prints `skipped` true with an evidence file gone, and reads red.

**Tautology notes.** `skipped` true alone could come from a stub that never runs a driver; 40a pairs it with the earlier `row_id`, Δ = 0, |DRV| = 0 and a QCALL(`--verify-evidence`) whose command the test's own run confirms, and 40b–40e and 40i–40k show reruns that write exactly one row. The fake driver counts its run folders up, so a stale file cannot fake the fresh `run-2`. `killed` and `killed-disobedient` differ only in whether the agent obeys; 40g shows the outcome never rests on the agent. The `input_missing` probe writes no row, so Δ(staging) counts the gate's rows only.

**Today.** Red: PW ignores qa, so no staging phase exists. Red-today pair: 40a.

#### C-STAGE-41 · The staging gate call carries the spec's form, and absent results stop the run with no row

Covers: R-STAGE-20, R-STAGE-21 (E-STAGE-07, E-STAGE-10).

**Predicate.** The one GATE(staging) call of a run that reached the gate has TOK = `python3 -I <scripts_dir>/gate_phase.py --repo REPO --slug acme --stage staging --force` followed by four `--input` pairs, in this order: named(CF), named(BJ), named(RJ), named(EJ) (§0.1, §1.9), then `--`, then `python3 -I <scripts_dir>/qa_check.py --repo REPO --slug acme --ring 1`. It holds no `--model`, no `--resume-only`, and no `--input` value that holds `run-`. The row it writes carries status `pass` for exit 0 and `fail` for exit 1 and 2, the four inputs of S4 with their sha256 now (stored sorted by path, whatever the call's order), and a null model. When the driver step leaves no `results.json` or no `evidence.json`, the workflow makes no GATE(staging) call, returns `stopped_at` `staging` with the `staging` entry's `error` `no_verdict no_header` and `row_id` null, writes no row, and the next call reruns the driver.

**Scope.** WL runs; the fake driver in the modes `all-ran`, `one-expect-fail`, `killed` and `no-evidence` (§0.3). A custom check-file path follows C-STAGE-38.

**Min class.** E3 + E4.

**Violation.** A `--model` token, a missing `--force`, another stage name, inputs in another order or count, a `run-` path among the inputs, another checker command; a GATE(staging) call after a driver that left no results or no evidence; a row with a model; a row written for such a run.

**Check.**
- 41a WL with the defaults → |GATE(staging)| = 1 and its TOK holds each element above in order (adjacent-pair tests on the tokens; the four `--input` values read through named(CF), named(BJ), named(RJ), named(EJ), in that order); no token `--model`; no `--input` value holding `run-`; the ledger's staging row: status pass, the four inputs of S4 stored sorted by path with their sha256 now, model null.
- 41b modes.drv = `one-expect-fail` → the same TOK; the row's status `fail`; the `staging` entry's status `fail`; `stopped_at` `staging`.
- 41c modes.drv = `killed` → |GATE(staging)| = 0; `stopped_at` `staging`; `error` `no_verdict no_header`; Δ(staging) = 0.
- 41d modes.drv = `no-evidence` → the same end as 41c.
- 41e after 41c or 41d, one more WL call with `all-ran` → |DRV| = 1 in that call, |GATE(staging)| = 1, Δ(staging) = 1.

**B_f.** `C-STAGE-41.workflow.json`: rows 41a–41e as run lists with `expect`. Mutants: `--model sonnet` added; `--force` dropped (a second run then resumes instead of re-running); the inputs in another order, with `evidence.json` dropped, or with a `run-1/...png` added; the ring-1 command with another ring; a gate call made over absent results (it writes a fail row with exit 2: 41c and 41d show Δ = 1 and read red); the stop text changed. Also `resume-only-added` (`--resume-only` on the gate call), `row-with-a-model` (a model stored on the row) and `row-hash-stale` (a stored input sha256 that does not match the file). All 11 mutant ids: `evidence-dropped`, `force-dropped`, `gate-over-absent-results`, `inputs-reordered`, `model-added`, `other-ring`, `resume-only-added`, `row-hash-stale`, `row-with-a-model`, `run-path-added`, `stop-text-changed`.

**B_o.** A PW that calls the gate whether or not the driver left a results file: the exit-2 report `no_verdict no_header` lands as a fail row, so Δ(staging) = 1 in 41c.

**Tautology notes.** TOK tests use adjacent tokens, so a `--model` inside a quoted word or a path still reads. The stored row proves the call ran, not only its text: the inputs and the model come from the ledger. A no-call check passes vacuously when the run never reaches the driver; 41c and 41d pair with |DRV| = 1 and a QCALL(`--build`). 41e shows the stop leaves no state that blocks the next call.

**Today.** Red: PW ignores qa, so no staging gate exists. Red-today pair: 41a.

#### C-STAGE-42 · The owner list follows a green staging only, the run waits for the owner's picks, and the gate then runs ring 2 over his file

Covers: R-STAGE-22, R-STAGE-29 (E-STAGE-08, E-STAGE-10).

**Predicate.** In a W-live run with qa, after a `staging` entry that reads `pass` (a fresh run or a confirmed skip), the workflow calls QO's `prepare` and returns the stdout of that call as the string `owner_list`. Every QOCALL(`prepare`) has a TOK that holds `--repo` followed by REPO and `--slug` followed by `acme`, and ends with the token `prepare`. The workflow calls `prepare` after no other staging outcome: not after a red or a refused staging, and not before the staging gate. While MT lacks a pick for any check id of CF, the run ends with `stopped_at` `mike-test` and a `mike-test` entry that equals `{phase, row_id: null, status: null, skipped: false, error: "waiting_for_owner"}`; no `mike-test` row lands and no GATE(`mike-test`) call exists. The workflow records no pick: no relay command and no agent prompt holds `--answer`, no QOCALL(`record`) exists, and MT holds only the lines a test wrote. A call made when MT holds a current pick for every id of CF makes one GATE(`mike-test`) call whose TOK = `python3 -I <scripts_dir>/gate_phase.py --repo REPO --slug acme --stage mike-test --force`, then three `--input` pairs named(CF), named(BJ), named(MT) in that order, then `--`, then `python3 -I <scripts_dir>/qa_check.py --repo REPO --slug acme --ring 2`; it holds no `--model` and no `--resume-only`. With every pick `pass` the run returns `stopped_at` null and a `mike-test` entry of status `pass` with a `row_id`, `skipped` false and `error` null.

**Formal.** prep ⇔ staging.status = pass; wait ⇔ prep ∧ ∃ id ∈ CF: no pick; ¬prep ⇒ |QOCALL(prepare)| = 0; wait ⇒ Δ(mike-test) = 0 ∧ |GATE(mike-test)| = 0; prep ∧ ¬wait ⇒ |GATE(mike-test)| = 1 ∧ Δ(mike-test) = 1.

**Scope.** WL runs, one to four calls on one REPO. Between calls the test plays the owner: it runs PREP, then PICK(id, a) (§0.3) against QO itself, so the workflow never sees a pick made. How the workflow detects a missing pick stays unpinned (a read of MT, or a ring-2 run outside the gate); the rows pin outcomes only. Also unpinned: `owner_list` on a pass run and on a red row, whether a later call calls `prepare` again, and what a stale pick does (C-STAGE-43 pins that it never passes).

**Min class.** E3 + E4; E2 for the byte equality of `owner_list`.

**Violation.** A `prepare` call before or without a passed staging; an `owner_list` that differs from the bytes `prepare` prints; a `mike-test` row while a pick stands missing; a waiting entry of another shape; a pick written by the workflow; a ring-2 gate call with a model, without `--force`, with `results.json` or `evidence.json` among its inputs, or with the inputs in another order; a pass entry with no row behind it.

**Check.**
- 42a WL with the defaults (all green, no picks) → `stopped_at` `mike-test`; the `mike-test` entry equals the waiting shape and holds exactly the five keys; |QOCALL(`prepare`)| ≥ 1, each TOK as the Predicate; RET.`owner_list` reads as a string; the test then runs PREP on the same tree and its stdout equals that string byte for byte; the string holds `QA-ACME-01`, `QA-ACME-02` and `QA-ACME-03` and ends with a line `list_sha256 <64 hex>`; `grep -c -E 'png|observed|run-'` over it prints 0; Δ(mike-test) = 0; |GATE(`mike-test`)| = 0 and |PROBE(`mike-test`)| = 0; MT absent; no CMD and no prompt holds `--answer`; |QOCALL(`record`)| = 0.
- 42b `prepare` waits for a green staging: modes.drv = `one-expect-fail`, then `blocked-02` (ring 1 prints `blocked QA-ACME-02` and exits 1), then REPO0 (a refused `--build`) → each gives |QOCALL(`prepare`)| = 0, RET.`owner_list` not a string, and no `mike-test` entry.
- 42c call 1 as 42a; then PREP and P3; then call 2 → `stopped_at` null; the `mike-test` entry reads status `pass`, `row_id` = the new row's id, `skipped` false, `error` null; |GATE(`mike-test`)| = 1 with TOK as the Predicate (the three `--input` values read through named(CF), named(BJ), named(MT), in that order); Δ(mike-test) = 1; the ledger row: status `pass`, checker `qa_check.py`, the three inputs of M3 stored sorted by path with their sha256 now, model null, report first line `qa: ring=2 checks=3 pass=3 fail=0 blocked=0 sha=` plus short(FH) plus ` false_positive=0`; the `staging` entry `skipped` true with call 1's `row_id`; |DRV| = 0; Δ(staging) = 0; MT holds exactly the three lines the test wrote.
- 42d call 1, PREP, PICK `pass` for 01 and 02 only, call 2 → `stopped_at` `mike-test`; the waiting shape; Δ(mike-test) = 0; |GATE(`mike-test`)| = 0. Then PICK `pass` for 03 and call 3 → `stopped_at` null; Δ(mike-test) = 1 (the first row).
- 42e after 42c, call 3 with nothing changed → |GATE(`mike-test`)| = 1; Δ(mike-test) = 1 (`--force` writes a new row); the entry `skipped` false with a `row_id` unlike call 2's; |PROBE(`mike-test`)| = 0.
- 42f after 42c (a pass), the reword, then PREP run by the test → exit 2, stdout exactly `staging_not_green stale` plus LF, and Δ(staging) = 0 and Δ(mike-test) = 0 across that call (a refusal writes no row). Then call 4 → its CMD order shows no QOCALL(`prepare`) before that call's new GATE(`staging`) (a stale tree never reaches the owner).

**B_f.** `C-STAGE-42.workflow.json`: rows 42a–42f as call lists with `expect`. Mutants: `prepare` called before the staging gate or after a red row (42b); `owner_list` a fixed text, or `prepare`'s stdout with one line changed (42a's byte equality); a QO mutant whose list adds a `run-1/<id>.png` line (42a's grep); the ring-2 gate called while a pick stands missing (42a, 42d: an exit-2 row lands and Δ = 1); the waiting entry carrying a `row_id` or a `status`; the waiting state returned as `stopped_at` null; the workflow writing the picks itself (42a: a `--answer` token, MT present); the ring-2 call with `--model sonnet`, without `--force`, with `results.json` among its inputs, or with the inputs reordered (42c); a `pass` entry with no row (42c's ledger read); a `prepare` that lists after a changed check file instead of refusing `stale` (42f); a `prepare` call that comes before the new staging gate after a change (42f's order).

**B_o.** A PW that calls the `mike-test` gate straight after a passed staging: 42a lands an exit-2 `no_verdict missing_pick QA-ACME-01` fail row, Δ(mike-test) = 1, and reads red.

**Tautology notes.** A waiting entry could come from a constant; 42c shows the same shape turn into a pass with a row once the picks exist, and 42d shows two of three picks still wait. A non-empty `owner_list` could come from any text; 42a compares it with a direct PREP run, whose content C-STAGE-28 pins. The picks come from the test calling QO, so the workflow cannot fake its own owner, and 42a pins that it wrote none. A no-gate check passes vacuously when the run dies early; 42a shows the same run reaching `prepare` and 42c reaching the gate. Whether the owner reads the list stays out of reach (§3).

**Today.** Red: PW ignores qa, so no `prepare` call, no `owner_list` and no `mike-test` gate exist. Red-today pair: 42a.

#### C-STAGE-43 · A red owner test names every failing id; a plain rerun stays red, and only a changed check file or driver clears it

Covers: R-STAGE-21, R-STAGE-26, R-STAGE-29 (E-STAGE-09, E-STAGE-10).

**Predicate.** When the latest MT line of any check answers `fail` (a `false_positive` when staging passed that check; an `owner_fail` when a hand-written line carries no finding), the call's `mike-test` row reads `fail` and the run returns `stopped_at` `mike-test` with a `mike-test` entry of status `fail`, a `row_id` and `skipped` false. The entry's `error` names every such id, as written in CF and once each, and no id of a passing pick; the workflow does not stop at the first red id. The row's report first line ends `false_positive=<fp>` with p + f + fp = n, and the report holds one finding line per red id: `false_positive <id>` for a false positive (never `owner_fail` for the same id) and `owner_fail <id>` for a hand-written fail. A call with nothing changed stays red with the same ids and writes one new row (`--force`). A call after a redeploy alone (BJ's `build_id` changes; FH and DV hold) reruns staging, and the ring-1 gate lands a fail row whose report first line reads `no_verdict false_positive_unaddressed <id>`, so the run stops at `staging` and requests no list. A call after one byte changes in CF, or in a file of the adapters folder, runs the staging phase again and reads it green; after a change of CF the old picks never count: no `mike-test` row of status `pass` lands until the owner picks again on the new file, and the staging rerun covers every check of CF.

**Formal.** red ⇔ ∃ id: latest(id).answer = fail; red ⇒ entry(mike-test).status = fail ∧ ids(error) = {id : latest(id).answer = fail} ∧ Δ(mike-test) = 1; a staging run with FH and DV unchanged and a false positive in MT ⇒ `no_verdict false_positive_unaddressed`; FH changed ∨ DV changed ⇒ that block lifts.

**Scope.** WL runs on one REPO across calls; the test plays the owner as in C-STAGE-42, and the first call of every row ends waiting. HL (§1.7) writes a hand line. Unpinned: the words that tell the two kinds apart inside `error`, the order of the ids there, `owner_list` on a red row, whether stale picks read as waiting or as a red `mike-test` row (only "never pass" binds), and what follows a green staging after a driver-only change (the old picks may stand).

**Min class.** E3 + E4.

**Violation.** A red row read as waiting, as pass or as a skip; an `error` that misses a red id, names a passing id, or names an id twice; a stop at the first red id; a rerun that hides the red or writes no row; a ring-1 block that a redeploy alone clears; a block that no change clears; a staging rerun over fewer checks than CF holds; a pass row built from picks pinned to an old file.

**Check.**
- 43a call 1 (waiting); PREP; PICK(01, pass), PICK(02, fail, `--note 'wrong status'`), PICK(03, pass); call 2 → `stopped_at` `mike-test`; the entry status `fail`, `row_id` non-null, `skipped` false; the ids found in `error` by ID_RE equal {QA-ACME-02}, each once; Δ(mike-test) = 1; the row's status `fail`, report first line `qa: ring=2 checks=3 pass=2 fail=0 blocked=0 sha=` plus short(FH) plus ` false_positive=1`, a later line `false_positive QA-ACME-02`, and no line that starts `owner_fail`; the `staging` entry `skipped` true; Δ(staging) = 0; |DRV| = 0; MT holds exactly the three lines the test wrote.
- 43b PICK(01, fail, note `a`), PICK(02, fail, note `b`), PICK(03, pass) → the ids in `error` equal {QA-ACME-01, QA-ACME-02}; the report first line ends `false_positive=2` and the report holds two `false_positive` finding lines; Δ(mike-test) = 1.
- 43c PICK(03, pass), PICK(02, fail, note) and HL(01, fail, `by hand`, "") → the ids in `error` equal {QA-ACME-01, QA-ACME-02}; the report first line reads `pass=1 fail=1 blocked=0` and ends `false_positive=1`; the finding lines read `owner_fail QA-ACME-01` and `false_positive QA-ACME-02`.
- 43d after 43a's call 2, call 3 with nothing changed → `stopped_at` `mike-test`; the entry status `fail`; the same id set; a `row_id` unlike call 2's; Δ(mike-test) = 1; the `staging` entry `skipped` true; |DRV| = 0.
- 43e after 43a's call 2, modes.br = `redeploy`, call 3 → |DRV| = 1; Δ(staging) = 1; the staging row's status `fail` and report first line `no_verdict false_positive_unaddressed QA-ACME-02`; `stopped_at` `staging`; no `mike-test` entry; |QOCALL(`prepare`)| = 0; Δ(mike-test) = 0.
- 43f after 43a's call 2, QA-ACME-02's `expect_text` in CF replaced by another one-sentence text, call 3 → `qa-checks` and `qa-checks-inspection` rerun (Δ = 1 each, status pass, |INSQ| = 1); the `staging` entry `skipped` false, |DRV| = 1, RJ lists all three ids, Δ(staging) = 1, status pass, report first line `qa: ring=1 checks=3 pass=3 fail=0 blocked=0 sha=` plus short(FH of the new file); `stopped_at` `mike-test` and that entry's status differs from `pass`; no `mike-test` row of status `pass` exists. Then PREP (its `list_sha256` unlike the first), PICK `pass` for all three on the new file and call 4 → `stopped_at` null; the `mike-test` row's status `pass` and its report first line ends `pass=3 fail=0 blocked=0 sha=` plus short(new FH) plus ` false_positive=0`.
- 43g after 43a's call 2, one byte `!` appended to `@OUT@/plug/skills/pipeline/adapters/openclaw.md` (DV changes), call 3 → the `staging` entry `skipped` false; |DRV| = 1; Δ(staging) = 1; status `pass`; the report first line reads `qa: ring=1 checks=3 pass=3` and not `no_verdict false_positive_unaddressed`.

**B_f.** `C-STAGE-43.workflow.json`: rows 43a–43g as call lists with `expect`. Mutants: a red row returned as `waiting_for_owner`, as `pass` or as `stopped_at` null (43a); an `error` that names the first red id only (43b), or names a passing id (43a); an `owner_fail` id dropped from `error` (43c); a ring 2 that stops at the first red id (43b); a cached entry that hides the new row on a plain rerun (43d: no new `row_id`, Δ = 0); a ring-1 false-positive block keyed on `build_id`, so a redeploy alone clears it (43e: staging passes); a block that no change lifts (43f, 43g read staging red); a block keyed on the check file alone (43g); a staging rerun over the failed ids only (43f: RJ lacks the others); old picks accepted after a check-file change (43f: a `pass` row without new picks).

**B_o.** A PW that returns `waiting_for_owner` whenever the ring-2 row reads red: 43a shows `row_id` null and no `fail` status, and reads red.

**Tautology notes.** `status` `fail` alone could come from a crash; each red row pairs with a report whose first line carries `false_positive=<fp>` and whose finding lines name the ids, so a red from `missing_pick` or `stale_picks` (which print `no_verdict`) cannot pass. The ids come from CF and from the picks, so a fixed id shows between 43a, 43b and 43c; the test reads them as a set through ID_RE. A rerun that "stays red" could come from a cached answer; Δ(mike-test) = 1 with a new `row_id` shows a new gate call. 43e's red must carry the exact `no_verdict false_positive_unaddressed` line, so a driver crash cannot stand in for the block. 43f and 43g prove the block lifts, so a block that never clears (green by never running) reads red there.

**Today.** Red: PW ignores qa, so no `mike-test` gate exists. Red-today pair: 43a.

#### C-STAGE-44 · Tiers decide whether the four qa phases run

Covers: R-STAGE-30 (E-STAGE-10, E-STAGE-02).

**Predicate.** `qa.tier` picks the rule, `A` when absent. Tier `A` with no file at the check-file path (the default `docs/qa/<slug>-checks.toml`, or `qa.checks`) ends the run with `stopped_at` `qa-checks`: the `qa-checks` entry holds `row_id` null, `skipped` false and a non-blank `error`, no row lands, and no `qa-checks-inspection` entry, INSQ, BRD, DRV or `--build` call follows. Tiers `B` and `C` run the four phases only when the file exists at that path and holds at least one `[[check]]` table (an `[[exempt]]` table counts for nothing, and so does `[[check]]` text inside a comment line). Otherwise the run reports each of `qa-checks`, `qa-checks-inspection`, `staging` and `mike-test` as exactly `{phase, row_id: null, status: "not_run", skipped: false, error: null}` (the first two right after `spec-inspection`, the last two at the end, as in C-STAGE-39), writes no row for any of the four stages, makes no GATE, INSQ, BRD or DRV call for them, no QCALL(`--build`) and no QOCALL call, and goes on: the entries of the base phases equal O's, and `stopped_at` stays null when O's reads null. With at least one `[[check]]`, tiers `B` and `C` run all four phases as tier `A` does, and a lint-red file with checks never reads as no file: the run stops at `qa-checks` on a red row.

**Formal.** run(t) ⇔ t = A ∨ (file ∧ n_check ≥ 1); ¬run(t) ⇒ (the four entries = not_run) ∧ Δ(the four stages) = 0 ∧ stopped_at ∉ {the four}; t = A ∧ ¬file ⇒ stopped_at = qa-checks.

**Scope.** WL runs, dashboard false, no truth. NOFILE = CF removed at the path the arg names. CHECKS_1 = CHECKS_A with QA-ACME-02 and QA-ACME-03 replaced by two `[[exempt]]` tables (`requirement` `R-ACME-02` and `R-ACME-03`, each with `reason` `no ui`), so the lint stays green with one `[[check]]`. CF0 and CF0X as in C-STAGE-36; CF0C = CF0 plus the comment line `# [[check]]` and a final LF (no table). Unpinned: non-TOML bytes at the path; a QCALL(`--lint`) the workflow makes as a probe (it writes no row). `owner_list` on a not_run run is pinned (it must not read as a string; 44b).

**Min class.** E3 + E4.

**Violation.** A tier that applies another tier's rule; a tier-A refusal returned as `not_run`; a `not_run` entry with another key set or value; a row, gate call or agent step for a `not_run` phase; a `not_run` run that stops at one of the four; a file with no check that starts the phases; a file with checks that does not; the tier test reading the default path while `qa.checks` names another.

**Check.**
- 44a tier `A` (absent, then given) with NOFILE → `stopped_at` `qa-checks`; the entries read `spec`, `spec-inspection`, `qa-checks` only; the `qa-checks` entry has `row_id` null, `skipped` false and `error` a non-blank string; Δ(qa-checks) = 0; |INSQ| = |BRD| = |DRV| = 0; no QCALL(`--build`).
- 44b tier `B` with NOFILE → the entries in order `spec`, `spec-inspection`, `qa-checks`, `qa-checks-inspection`, `dashboard-match`, `staging`, `mike-test`; each of the four qa entries equals exactly `{phase, row_id: null, status: "not_run", skipped: false, error: null}`; `spec`, `spec-inspection` and `dashboard-match` equal O's; `stopped_at` null; the ledger holds no gate row of the four stages; |INSQ| = |BRD| = |DRV| = 0; no QCALL(`--build`) and no QOCALL; RET.`owner_list` not a string.
- 44c tier `C` with NOFILE → the 44b result.
- 44d tiers `B` and `C` with CF0 → the 44b result.
- 44e tiers `B` and `C` with CF0X → the 44b result.
- 44f tiers `B` and `C` with CHECKS_1 → `qa-checks` and `qa-checks-inspection` rows (Δ = 1 each, status pass), a `staging` row (Δ = 1, status pass, |DRV| = 1), `stopped_at` `mike-test` with the waiting shape of C-STAGE-42; RET.`owner_list` holds `QA-ACME-01` and neither `QA-ACME-02` nor `QA-ACME-03`.
- 44g tier `B` with `qa.checks` = `qa-files/acme-checks.toml`: CHECKS_A there and nothing at the default path → the 44f result (the phases run); CHECKS_A at the default path and nothing at the custom path → the 44b result.
- 44h tiers `B` and `C` with RED_LINT (CHECKS_A against the edited spec) → `stopped_at` `qa-checks`; that entry's status `fail` with a `row_id`; Δ(qa-checks) = 1; no `qa-checks-inspection` entry; |DRV| = 0.
- 44i tiers `B` and `C` with CF0C (CF0 plus the comment line `# [[check]]`: no `[[check]]` table) → the 44b result.

**B_f.** `C-STAGE-44.workflow.json`: rows 44a–44i with args, files and `expect`. Mutants: the tier ignored, so every tier acts as `A` (44b–44e stop at `qa-checks`); tier `A` acting as `B` (44a runs on with `not_run` entries); a `not_run` entry with `skipped` true, `error` set, status `skipped` or a row id; a row written, or a gate, agent or `--build` call made, for a `not_run` phase; the `stopped_at` of a `not_run` run set to one of the four; a bare existence test (44d starts the phases); a count of `[[` tables rather than `[[check]]` tables (44e starts the phases); the existence test on the default path while `qa.checks` names another (44g); a lint-red file read as no file (44h returns `not_run`); a substring test for `[[check]]` where a header scan belongs (44i starts the phases and the lint goes red at `qa-checks`).

**B_o.** A PW that tests only whether the check file exists: 44d starts the phases on a zero-check file, so a `qa-checks` row lands or the driver runs, and the row reads red.

**Tautology notes.** Four `not_run` entries and a null stop could come from a run that did nothing; 44b pairs them with base entries equal to O's, and 44f shows the same tier running the phases once a check exists. A tier-A stop could come from any failure; 44a deletes only the file, and 42a shows the same REPO running the phases when the file exists. The `not_run` shape equals the one dashboard false already produces, so the rows name its five keys and their values exactly. CHECKS_1 keeps the lint green with one check, so 44f fails only when the tier rule fails, not the lint.

**Today.** Red: PW ignores qa, so no qa entry exists at any tier. Red-today pair: 44b.

#### C-STAGE-45 · With no qa arg the workflow stays today's, byte for byte

Covers: R-STAGE-33 (E-STAGE-10, E-STAGE-11).

**Predicate.** With `qa` absent from `args`, PW's W-stub record equals PW₀'s on every field: `threw`, `threw_name` and the thrown message, `returned` (every key, so no `owner_list`, and every value), `calls` (each call's label, model, effort, prompt text, schema and phase title, in order), `phases`, `logs`, `file_table`, `ledger` and `workflow_calls`. The `meta.phases` literal of PW holds PW₀'s seven entries unchanged and four more (each with a non-blank `title` and `detail`, titles distinct from the base seven, and the four together name the four qa stages by their words, one each; their order and wording stay unpinned), whatever `args` hold, since the literal reads no variable. Every line PW adds outside the `meta` block sits under a branch that tests for `qa`. No existing workflow test file differs from the base commit's bytes, except the two exceptions of §5: the retirement of `test_c_dash_51…` and the `"agnostic_check.py"` `PINS` line of eight `test_build_dashboard*.py` files (commit a51097e, 2026-11-28, after the base). Spec revision 4 of R-STAGE-33 names that edit and the owner signed the exception on 2026-11-25 (pick "Sign exception"; the pick does not cover the wording of the titles): its Pass/fail clause says the existing workflow tests pass unchanged except that one test, which the four static titles supersede and which a test author, never the builder, retires. That the unedited tests run green stays part of R-STAGE-33 and of this claim's meaning; no row here runs them, so 45j shows only that their bytes stand and the full pytest gate carries the rest (see Scope).

**Formal.** NOQA ⇒ record(PW, r) = record(PW₀, r) for each scenario row r; meta(PW).phases = meta(PW₀).phases ++ q ∧ |PW₀ phases| = 7 ∧ |q| = 4 ∧ stages(q) = {checks, inspection, owner, staging}, each once ∧ the `meta` literal evaluates in an empty context.

**Scope.** W-stub rows (§0.4), `qa` absent, PW against PW₀ from `git show`, in one stub, with the same rows and the same args: 45a–45g the seven scenarios of C-TRUTH-21 with none of `truth`, `infra` and `codebase` present (`truth-phases-claims.md`: all pass; spec fails; inspection hit; `dashboard: false` with the probe answering `no_formulas`; a void spec answer; an inspection `fail`; dashboard-match fails); 45h every other row the existing workflow tests run, among them the rows that pass `truth`, `infra`, `codebase` or `build_page`. 45i reads the `meta` literal only, and 45j reads files and hashes only; neither runs an existing test. Unpinned: the order and wording of the four new titles beyond their stage words; the values of `meta.name` and `meta.description`. What 45j shows: no existing test file differs from the base commit's bytes, except the one retired function and the one `"agnostic_check.py"` `PINS` line in each of eight `test_build_dashboard*.py` files. What stays unchecked here: that any existing workflow test runs green. The plugin's full pytest gate (`python3 -m pytest -q skills`, required on the final tree before the build lands) carries that part of R-STAGE-33: a red existing test refuses the landing, not this lane. Measured 2026-11-25 at d0c210e, the signed exception left out: the seven existing workflow test files (`test_build_dashboard_workflow.py`, `test_gate_phase_r4_workflow.py`, `test_gate_phase_r5_workflow.py`, `test_gate_phase_workflow.py`, `test_infra_codebase_workflow.py`, `test_truth_gate_loop.py`, `test_truth_gate_workflow.py`) gave 2,244 passed, 0 failed, 1 deselected; that run shows the tree before the build, so it does not replace the gate after it. Why: `test_build_dashboard_workflow.py` alone took 172 s when measured, and the other workflow test files add more, so a live run here would pass the five-minute limit for this lane.

**Min class.** E3 (the stub records) + E1 (the static reads).

**Violation.** Any field of any record that differs from PW₀'s; a new key, label, prompt word, log line, call, row or throw with `qa` absent; `meta.phases` conditional on `args`, missing the four titles, with four titles that do not name the four qa stages once each, or with a base entry (any of the seven) changed; an added line outside the `meta` block that no `qa` branch guards; an existing workflow test file edited, other than the two exceptions of §5 and the Superseded table (the retirement, and the `"agnostic_check.py"` `PINS` line of the eight files, whose text must hold exactly `2ed5b030…`), or a retired function body that differs from the one HEAD holds (`RETIRED_BODY_SHA256`).

**Check.**
- 45a–45g record equality: for each row run PW and PW₀ through one stub with the same scenario and compare the nine fields, `returned` key by key and `calls` call by call (prompt, schema and label as full strings, not hashes).
- 45h the same for every other row.
- 45i `meta`: evaluate PW's `export const meta = {...}` literal in an empty `vm` context (a free `args`, `A` or `QA` throws a ReferenceError and reads red) → `phases` holds eleven entries; the first seven equal PW₀'s seven (Spec, Spec inspection, Dashboard lint, Dashboard match, Truth, Infra proof, Codebase) on `title` and `detail`; each of the other four has a non-blank `title` and `detail`; the eleven titles differ from one another; the four added titles name the four qa stages (the words of the design's stage ids `qa-checks`, `qa-checks-inspection`, `staging`, `mike-test`): each title's words are tried against the prefixes in the order `inspect` (inspection), `check` (checks), `stag` (staging), `mike` or `owner` (owner), and the first prefix that starts a word names the title's stage; the four stages come out once each (a title with no stage word, or two naming one stage, reads red; order unpinned); a second evaluation gives the same value.
- 45j existing tests: every `test_*.py` of `skills/pipeline/scripts/` present at PW₀'s commit stays unchanged (the sha256 of each equals the base commit's), with two exceptions: (1) `test_build_dashboard_workflow.py` may differ from its base bytes only inside the function `test_c_dash_51_meta_gains_exactly_one_entry_at_index_2` (the unified diff of that file touches no line outside it, except the one line of exception (2)), and the sha256 of that function's body must equal the one HEAD holds (`RETIRED_BODY_SHA256`, `674321…`), so a builder cannot edit the retirement. (2) the eight files `test_build_dashboard{,_block,_chips,_lint,_page,_replay,_rings,_workflow}.py` may differ from their base bytes on one line each, the `PINS` entry `"agnostic_check.py": "..."`, and its new text must hold exactly `2ed5b030e8d1d4ac23c5e290e89afd4cfb30647a4ca3ff9e62626593b9c8e54d` (the unified diff of each file touches no other line, except that `test_build_dashboard_workflow.py` also holds exception (1)'s function; commit a51097e, 2026-11-28). Any other `PINS` line, or a different hash on that line, reads red. This lane runs no existing test (Scope names the full pytest gate as the carrier). The base commit `5271499` names 56 such files; the test counts them with `git ls-tree` and any other count reads red (a file added or dropped under the same names shows).
- 45k static: `git diff -U0` of PW against PW₀: every added hunk outside the `meta` block either mentions `qa` (any case) or has an enclosing opening line (found by indentation) that mentions `qa`; each top-level declaration the workflow adds matches `^const [A-Z_]+ = .*qa` (case-insensitive).

**B_f.** `C-STAGE-45.workflow.json`: rows 45a–45k with `expect`. Mutants (each a PW with one change, run through 45a–45h): `owner_list: null` added to `returned`; one word added to the spec-inspection prompt; a label or an effort changed; a log line `qa: off`; the `qa` validation run on an absent value and throwing; the four qa entries added as `not_run` when `qa` stands absent; a qa relay call made before its guard; `meta.phases` built from `args` (45i: ReferenceError); `meta.phases` without the four titles; a base title edited (45i: any of the seven); the four titles with no stage word (junk QA titles, 45i) and two of them naming one stage (45i); an unguarded added line with no `qa` text (45k); one existing test file edited, a line of `test_build_dashboard_workflow.py` outside the retired function edited, that function's body edited, another `PINS` line of one of the eight files edited, or the `"agnostic_check.py"` `PINS` line of one of them holding any hash but `2ed5b030…` (45j).

**B_o.** A PW that returns `owner_list: null` on every run: 45a reads red on `returned`.

**Tautology notes.** Two empty records match; each row also asserts that PW₀'s own record holds the shape the base gives (the same non-empty `calls`, or the deliberate throw), so a failed stub shows. The oracle runs live from PW₀'s bytes (digest in the base-digest table), so no recorded value goes stale. Equal prompts compare as full strings, so a changed word shows. The static rows (45i, 45k) read text only: a line that mentions `qa` inside a comment would pass 45k, and the record rows (45a–45h) close that gap by comparing behavior.

**Today.** Holds at base: 45a–45h, 45j and 45k (PW equals PW₀ today; the 45j pin matches the body HEAD holds). Red: 45i (`meta.phases` holds seven entries today, not eleven, and no qa titles). Red-today pair: 45i.

### 1.10 The signed tools, the pills and the dashboard

#### C-STAGE-46 · The five signed tools stay unedited, and no qa run adds a table, a store or a record of another kind

Covers: R-STAGE-27 (E-STAGE-09, E-STAGE-11). Check 46g also rests on the last sentence of R-STAGE-24 (`record` "never calls `ledger.py signoff`, writes no signoff row and no gate row"); the quoted line sits in R-STAGE-24, not in R-STAGE-27.

**Predicate.** (1) `ledger.py`, `gate_phase.py`, `pipeline_config.py`, `spec_check.py` and `dashboard.py` hold at HEAD the bytes they hold at BASE_REF; at the default BASE_REF all five exist, so a file that is missing, replaced or edited reads red (a file absent at some other BASE_REF stays absent). (2) A full scratch run (lint, build, staging, prepare, three picks, ring 2) leaves every `artifact`, `link`, `item` and `signoff` record of `.truth/ledger.jsonl` as it stood: the same lines, in the same order, with the same bytes. The run appends `gate` lines only, one for each stage it reached, and no `item_close` line. (3) `.truth/ledger.db` holds the tables that `LG init` makes on an empty repo and no others, with the row counts of its `artifact`, `link`, `item` and `signoff` tables unchanged; no file with the suffix `.db`, `.sqlite`, `.sqlite3` or `.jsonl` other than `ledger.db`, `ledger.jsonl` and MT lies under `.truth/`. (4) Neither `qa_check.py` nor `qa_owner.py` holds the word `signoff` anywhere outside its comments and docstrings, and no run of either calls `ledger.py signoff`, `link`, `item` or `artifact`, or writes such a record by another route. (5) `dashboard.py` names no qa file, key or script.

**Formal.** ∀ T ∈ {LG, GP, PC, SC, DASH}: bytes(T, HEAD) = bytes(T, BASE_REF), or T absent at both (T absent at BASE_REF only in the control fixture of 46a); lines(ledger.jsonl, after) = lines(before) ++ g, every line of g has `op` = `gate`; tables(`ledger.db`, after) = tables(init); the files under `.truth/` with a suffix `.db`, `.sqlite`, `.sqlite3` or `.jsonl` equal {`ledger.db`, `ledger.jsonl`, MT}.

**Scope.**
- BASE_REF = the env value `QA_BUILD_BASE`, else `5271499`. A failed `git show` or an unknown commit reads red. All five tools, `dashboard.py` among them, exist at the default base (the build dashboard slice has landed), so the present-at-base rule governs the real run: each of the five must equal its bytes at BASE_REF. At the default BASE_REF the five tools carry the digests of the base-digest table (§0.1), so a wrong ref reads red. The absent-at-base rule needs a base that lacks the file, which the real tree no longer offers; the test builds one: a scratch git repo (`git init`) whose base commit holds the other four tools and no `dashboard.py`, then plants one in the working tree (the control of 46a).
- S46 = the REPO recipe (§0.2) plus one record of each other kind written through LG's own CLI on slug `seed`: an `artifact`, a `link` (`--from element:E-SEED-01 --to requirement:R-SEED-01`; the kinds come from `TRAIL_KINDS`), an `item` and a `signoff` (`--element E-SEED-01 --owner seed --decision D-SEED-1 --verdict yes`). Every counted kind starts at 1, so an equal count after the run proves something.
- RUN46 = on S46: GL, B1, the fake driver in mode all-ran, GS, PREP, P3, GM (the run R-STAGE-27 names). Each step exits 0. WRUN46 = on S46: WL with the defaults (call 1), PREP, P3, then WL again (call 2), as in 42c.
- The test parses `.truth/ledger.jsonl` and reads `.truth/ledger.db` itself (stdlib `json` and `sqlite3`); it asks LG nothing.
- REC46 = on S46: GL, B1, the fake driver in mode all-ran, GS, PREP, then the eleven `record` calls of check 46g (seven refusals, the pass line, the fail line, GS in mode one-expect-fail, two more refusals). The session word names each call; it takes no part in any refusal (R-STAGE-24 lists `--session <cite>` as free text). C-STAGE-31 and C-STAGE-32 already hold a ledger-bytes snapshot around each refusal and a ledger op count around a pass and a fail line (31k, 32f); 46g names the signoff count and the ledger bytes in one row beside 46b, with a mutant per path.
- RED46 = on S46: five QC calls that end red or refused, which neither RUN46 nor REC46 makes, each read around its own run: (1) the lint on a CF without QA-ACME-03 (row 06a: GL exits 1); GL (CF restored), B1 and the fake driver in mode stale-header follow; (2) ring 1 refusal: GS exits 1 (GP's exit on a fail row; QC's own exit is 2, first word `no_verdict`, reason `build_mismatch`, row 02f-gate); (3) ring 1 red: the driver in mode one-expect-fail, GS exits 1 (row 02e); (4) ring 2 refusal: `qa_check.py --slug acme --ring 2` called direct after that red staging, exit 2, `no_verdict staging_not_green` (row 34b); then the driver in mode all-ran, GS, PREP and FP's picks (every setup step exits 0); (5) ring 2 red: GM exits 1 (O47 of C-STAGE-47). The calls exit 1, 1, 1, 2, 1 in that order (the four gate calls give GP's exit, the direct call QC's own).
- Unpinned: the key set of the seeded `artifact`, `link` and `item` records beyond their kinds; the text of PREP's list.

**Min class.** E3 (the full runs) + E4 (the ledger bytes and the tables read back) + E1 (the git reads and the static scan).

**Violation.** A diff or a digest change in one of the five tools (a one-byte edit of `dashboard.py` included), or a `dashboard.py` added where the base has none; a `signoff`, `link`, `item` or `artifact` record appended, dropped or changed by a qa script or a qa phase; an `item_close` line; a table added to `ledger.db`, or a row added to one of its four tables; a `.db`, `.sqlite`, `.sqlite3` or `.jsonl` file under `.truth/` outside `ledger.db`, `ledger.jsonl` and MT; the word `signoff` in the code of `qa_check.py` or `qa_owner.py`; a qa-specific name in `dashboard.py`.

**Check.**
- 46a static: for each of the five that exists at BASE_REF (at the default BASE_REF, all five), `git diff --stat BASE_REF HEAD -- <path>` prints nothing and exits 0, `git diff --stat HEAD -- <path>` prints nothing (no uncommitted edit), and the sha256 of the file on disk equals the sha256 of `git show BASE_REF:<path>`. A path absent at BASE_REF stays absent on disk and at HEAD: the test checks that rule on the scratch repo of the Scope, where the planted `dashboard.py` reads red and the same tree without it reads green. The five digests at the default BASE_REF equal the base-digest table.
- 46b RUN46: before = the jsonl bytes after S46. After the run, before's bytes form a prefix of the new bytes; every appended line has `op` = `gate`; Δ(qa-checks) = Δ(staging) = Δ(mike-test) = 1, each new row with status `pass`, and Δ(qa-checks-inspection) = 0; MT holds exactly three lines; the line count rose by exactly 3; the counts of the `artifact`, `link`, `item` and `signoff` records each still read 1, and no `item_close` line exists.
- 46c WRUN46: before's bytes form a prefix of the new bytes; every appended line has `op` = `gate` with a stage in {`spec`, `spec-inspection`, `qa-checks`, `qa-checks-inspection`, `staging`, `mike-test`}; Δ(qa-checks) = Δ(qa-checks-inspection) = Δ(staging) = Δ(mike-test) = 1; the four counts of 46b still read 1.
- 46d stores, after RUN46: the table names of `ledger.db` (names that do not start `sqlite_`) equal the names after `LG --repo EMPTY init` on a fresh empty repo (the oracle's own read); the row counts of its `artifact`, `link`, `item` and `signoff` tables equal their counts after S46; the set of `op` values over all jsonl lines lies inside {`artifact`, `gate`, `link`, `item`, `item_close`, `signoff`}; the files under `.truth/` with a suffix `.db`, `.sqlite`, `.sqlite3` or `.jsonl` equal {`.truth/ledger.db`, `.truth/ledger.jsonl`, `.truth/qa/acme/mike-test.jsonl`}.
- 46g REC46 (record calls RUN46 never makes): on S46, after GL, B1, the fake driver in mode all-ran, GS and PREP, the test makes eleven `record` calls, each with its own `--session` word (`rj-<name>`), the other fields right. Seven refusals: `bad_answer` (`--answer ok`), `no_note` (`--answer fail`, no note), `unknown_id` (`QA-ACME-99`), `file_hash` (zero digest), `check_hash` (another check's digest), `build_stale` (`--build-id 1234567`), `list_hash` (zero digest); then the pass line (`QA-ACME-01`, `--answer pass`, every field right: exit 0, first word `recorded`, R-STAGE-24's `recorded QA-ACME-01 pass`); then the fail line (`--answer fail`, a note, `QA-ACME-03`, whose staging line passes: the false-positive line; exit 0, first word `recorded`); then the fake driver in mode one-expect-fail, GS (exit 1), and two more refusals: `not_staged_pass` (`QA-ACME-01`) and `staging_not_green` (`QA-ACME-02`). Each refusal exits 2 with its code the first word of stdout, so the call really took its path. Around each call the test reads the bytes of `.truth/ledger.jsonl` and the row counts of the four counted tables of `ledger.db` (its own parser, as in 46b and 46d): both read as they did before the call, for every one of the eleven calls. After the last call the `signoff` count reads 1 in the jsonl and in `ledger.db`, and MT holds two lines (the pass line and the fail line). A fail line and a false-positive line are one path: R-STAGE-24's `record` writes `finding` `false_positive` when the answer is `fail` and the staging line passes, and refuses `not_staged_pass` otherwise.
- 46h RED46 (QC calls that end red or refused, which 46b, 46d and 46g never make): on S46 the test makes the five calls of RED46 and checks that each takes its path (exit codes 1, 1, 1, 2, 1, in that order; the setup steps exit 0). Around each call it reads the bytes of `.truth/ledger.jsonl` and the row counts of the four counted tables of `ledger.db` (its own parser, as in 46b and 46d): the bytes before the call form a prefix of the bytes after it, every line the call added has `op` = `gate`, and the four counts read as they did before the call; any call that fails one of the three is named in `moved`, which must stay empty. After the last call the `artifact`, `link`, `item` and `signoff` counts each read 1 in the jsonl and in `ledger.db`, the lines added since S46 hold the single op `gate`, no `item_close` line exists, and MT holds three lines (R-STAGE-27 names no signoff, link, item or artifact write on any qa path; Predicate (4) names none on any run).
- 46e scan: parse `qa_check.py` and `qa_owner.py` with `ast`; collect every identifier, attribute name and string constant outside docstrings; split each on non-word characters and compare case-insensitively: no part equals `signoff`. Each file exists, parses, and holds at least one function definition and one string constant. Control samples: (i) a file with only a comment and a docstring that name `signoff` → 0 findings; (ii) a planted `subprocess.run([sys.executable, LEDGER, "signoff"])` → 1 finding; (iii) a planted `ledger.signoff(slug, element)` call → 1; (iv) a planted string `"INSERT INTO signoff ..."` → 1; (v) a planted `"sign" "off"` (adjacent literals fold into one) → 1. This row reads the spec's `grep -c signoff` line with a parser instead of a grep.
- 46f dashboard names: the lines of `dashboard.py` that match `qa_check|qa_owner|mike-test\.jsonl|owner_list|truth-qa|false_positive|qa\.toml|-checks\.toml` number 0 (read at `5271499`: 0). The file must exist and hold at least one line, so a missing file reads red rather than counting as 0 matches.

**B_f.** `C-STAGE-46.invariants.json`: rows 46a–46h with the fixture trees and `expect`. Mutants: QO `record` ends with `LG signoff --element E-ACME-01 --owner qa --decision D-QA --verdict yes` (46b: the `signoff` count reads 2; 46e: the word); QO writes a `link` row, an `item` row or an `artifact` row (46b); QC `--build` writes an `artifact` row for BJ (46b); QO appends `{"op":"signoff", ...}` straight to `.truth/ledger.jsonl` (46b); QO inserts into the `signoff` table of `ledger.db` with no jsonl line (46d: the row count); QC creates a table `qa_pick` in `ledger.db` (46d); QO writes `.truth/qa/acme/picks.db` or `.truth/qa.jsonl` (46d); one byte appended to each of LG, GP, PC and SC in turn (46a, four mutants); a `dashboard.py` planted in the scratch tree whose base has none, a one-byte edit of the real one, and its deletion (46a); a dashboard copy that names `owner_list` (46f). 46g: a QO copy that writes a `signoff` row (through `LG signoff`, so both stores move; through a call whose word is built at run time as `"sign" + "off"`; as a raw jsonl line only; as an insert into `ledger.db` only) on every `record` call of REC46, on every refusal, on the fail line, on the pass line, or on the refusal of one code (nine mutants, one per code of K31 of C-STAGE-31); and, on the pass line only, a QO copy that appends a raw `signoff` jsonl line, inserts a `signoff` row into `ledger.db` only, or writes a gate row (`LG gate --stage mike-test`); each moves `moved` and names the call. 46h: a QC copy that writes a `signoff` row (through `LG signoff`; through a call whose word is built at run time as `"sign" + "off"`; as a raw jsonl line only; as an insert into `ledger.db` only) on one of the five paths of RED46 (lint red, ring 1 refusal, ring 1 red, ring 2 refusal, ring 2 red) or on all five; a QC copy that writes a `link` row on a ring 1 red, an `item` row on a ring 2 red, or an `artifact` row on a lint red; a QC copy that appends a line with an op outside the six on a ring 1 refusal, or an `item_close` line on a ring 2 red; each moves `moved` and names the call.

**B_o.** A live QO copy whose `record` calls `ledger.py signoff` after the last pick: RUN46's `signoff` count reads 2 and 46e finds the word, so the claim reads red.

**Tautology notes.** A run that does nothing keeps every count equal; the rows assert Δ = 1 with status `pass` for three stages, three lines in MT and an exit 0 per step, so the run provably happened. A count of zero compares equal to zero; S46 seeds one record of each kind, so a mutant that adds, drops or rewrites a record moves a count or a byte. A scan of an empty or missing file finds nothing; each file must exist, parse and hold code, and control sample (i) shows that a forbidding comment passes while (ii)–(v) fire, so a scan that fires on any text, or on none, reads red. A built-up `"sign" + "off"` slips past a word scan; the runs of 46b–46d exercise `prepare`, three picks and ring 2, so a call built that way on those paths shows as a record, and a call on a path the run never reaches (a refusal, the pass line, the fail line) is the work of 46g, which plants such a call on each of those paths in turn for QO's `record` and of 46h for QC's red and refused paths (lint red, ring 1 refusal, ring 1 red, ring 2 refusal, ring 2 red), which neither RUN46 nor 46g reaches. A QC that writes a record only on a red or refused path leaves a green run's bytes alone, so 46h reads the bytes and the four counts around each of the five calls and names the call in `moved`; a call that exits with another code than its path gives (a lint that no longer reads red) misses its expected `calls` entry. The eleven calls of 46g each carry their own `--session` word and a first word the row reads, so a call that took another path (or none) misses its expected line; a `record` that never wrote a signoff row cannot read red, so every mutant of 46g writes one on its path and the row must name the call. The before and after reads come from the test's own parser, never from LG, so the oracle does not trust the tool it checks. A wrong BASE_REF would give equal digests of the wrong commit; the run checks the default ref's digests against §0.1, and the diff row checks an env value. A scan of an absent `dashboard.py` finds nothing, so 46f demands the file; the planted-file control of 46a needs a base without it, which the scratch repo supplies.

**Today.** Holds at base: 46a and 46f (no tool edited; `dashboard.py` present and unedited, 0 name matches), and the 46e controls (the five control samples, the missing, empty or unparsable file read, the signoff word planted in real code, the ledger tool as a stand-in for `qa_owner.py`). Red: 46b, 46c, 46d, and the 46e scan of the two real scripts (`qa_check.py` and `qa_owner.py` do not exist, so GL stops at the missing script and the scan finds no file; §0.4). Red-today pair: 46b. 46g and 46h read red today as well (they need the real scripts).

#### C-STAGE-47 · Pills stay byte for byte after a full qa run, passing or failing

Covers: R-STAGE-32 (E-STAGE-11).

**Predicate.** Let PILLS = the stdout bytes of `LG --repo REPO pills`, read by a fresh process each time. LG reads `verified` from the latest `codebase` gate row of the element's slug (status `pass`) and `validated` from the latest `signoff` of the element. On a scratch ledger that holds the recipe's passed `codebase` row, one `link` from an element and one `signoff` row (or the same link under a slug whose latest `codebase` row failed, and no `signoff`), plus one passed `ship` row as the spec's own scenario names it, PILLS saved before any qa call equals PILLS after each full qa run below, byte for byte: after a run that passes, after a run whose staging fails, after a run whose staging passes and whose mike-test fails on an owner `fail`, and after a workflow run of the first and the second. No qa script and no qa phase writes a `codebase` row (passed or failed) or a `ship` row of any status, so `verified` keeps its meaning (the build passed its tests) and takes no evidence from rings 1 and 2 (R-STAGE-32: they lend none yet). None writes a `signoff` row (C-STAGE-46), so `validated` and `owner` keep theirs.

**Formal.** PILLS(after) = PILLS(before) ∧ Δ(ship) = 0 ∧ Δ(codebase) = 0, for every run listed in the Check.

**Scope.**
- S47 = the REPO recipe (its step 4 seeds a passed `codebase` row for slug `acme`, which makes `verified` true) plus, through LG's own CLI: `gate --stage ship --checker acme-ship --status pass --input src/widget.txt` (one passed `ship` row, inert at this base: the spec's scenario names it, and a pill does not read it), `link --from element:E-ACME-01 --to requirement:R-ACME-01` (the kinds come from `TRAIL_KINDS`; the link lets `pills` find the element), and `signoff --element E-ACME-01 --owner owner --decision D-1 --verdict yes`. S47′ = the recipe plus a `link` for the same element written under slug `zeta` (`LG --repo REPO --slug zeta link --from element:E-ACME-01 --to requirement:R-ACME-01`), `--slug zeta gate --stage codebase --checker acme-codebase --status fail --input src/widget.txt` (exit 1; the test tolerates that one exit and asserts the row landed, so the latest `codebase` row of `zeta` is a failure and `verified` reads false), `--slug zeta gate --stage ship --checker acme-ship --status pass --input src/widget.txt` (a passed `ship` row as a decoy: `verified` stays false because pills read `codebase`), and no `signoff`. The qa runs use slug `acme` in both seeds, and the element's pill reads slug `zeta` in S47′, so a qa run can reach it only by writing under another slug.
- P47 = RUN46 (§1.10, claim 46). F47 = G1's steps with the fake driver in mode one-expect-fail (GS exits 1). O47 = FP then GM (GM exits 1; the pick `fail` names QA-ACME-02). W47 = WRUN46. WF47 = WL with modes.drv = `one-expect-fail`, one call.
- The test saves PILLS as `before.json` before its first qa call and compares with `cmp`; it never reads PILLS through a qa script.
- Unpinned: the key order and the trailing LF of LG's output (the bytes compare as they come).

**Min class.** E3 + E4 (the pills read back from the ledger after the real runs).

**Violation.** Any byte of PILLS that differs after a run; a pill added, dropped or flipped; a `codebase` row or a `ship` row (any status, any slug) written by a qa script or phase; a pass of a qa ring that lends `verified` to an element; a `validated` or `owner` that moves.

**Check.**
- 47a S47: PILLS saved. Non-vacuity: it parses and holds exactly one pill, element `E-ACME-01`, slug `acme`, `verified` true (from the recipe's `codebase` row), `validated` true, `owner` `owner`. After P47 (every step exits 0; Δ(qa-checks) = Δ(staging) = Δ(mike-test) = 1) PILLS equals `before.json`, `cmp` exit 0; Δ(ship) = 0 and Δ(codebase) = 0.
- 47b S47′: PILLS saved; one pill for `E-ACME-01`, slug `zeta`, with `verified` false, `validated` false and `owner` null. After P47 (every step exits 0; the run works on slug `acme`, whose recipe `codebase` row passed) PILLS equals the saved bytes; Δ(ship) = 0 and Δ(codebase) = 0 for every slug (a pass row written for `ship` or `codebase` under `zeta` would flip `verified`).
- 47c S47 after F47: GS exits 1, Δ(staging) = 1 with status `fail`; PILLS equals `before.json`; Δ(codebase) = Δ(ship) = 0. The test also reads the `gate` table of `ledger.db` itself (sqlite, rows counted per stage, before and after F47): Δ(staging) = 1 and Δ(ship) = Δ(codebase) = Δ(mike-test) = 0 there, each equal to the jsonl's delta, so a `gate` row inserted into the db alone (no jsonl line, the same status as the latest row, which leaves the pills equal) reads red.
- 47d S47 after O47: GM exits 1, Δ(mike-test) = 1 with status `fail`; PILLS equals `before.json`; Δ(codebase) = Δ(ship) = 0. The same db read as 47c: the `gate` table gains one `staging` row (the all-green GS of the same run) and one `mike-test` row and no `ship` or `codebase` row, each equal to the jsonl's delta.
- 47e S47 after W47, and (on a second S47) after WF47: PILLS equals `before.json` each time; Δ(ship) = 0 and Δ(codebase) = 0; in W47 the run ends with `stopped_at` null, in WF47 with `stopped_at` `staging`.
- 47f controls, which hold on LG alone: on S47 the test itself runs `LG signoff ... --verdict no` for `E-ACME-01` → PILLS differs from `before.json` (`cmp` exit 1) and the pill reads `validated` false; on a fresh S47 the test writes a `codebase` row for slug `acme` with `--status fail` (exit 1, tolerated) → PILLS differs and the pill reads `verified` false. The compare thus notices a move in each of the two flags, and the second control shows that `verified` follows `codebase`, never `ship` (on a third S47 the test writes a failed `ship` row → PILLS stays equal to `before.json`).

**B_f.** `C-STAGE-47.invariants.json`: rows 47a–47f with the ledger seeds and `expect`. Mutants: QO `record` writes a `signoff` row with verdict `yes` under another owner (47a: `owner` moves; 47b: `validated` flips true); QO writes a `signoff` row with verdict `no` (47a: `validated` flips false); QC `--ring 2` or the workflow's `mike-test` phase writes a passed `codebase` row for slug `zeta` (47b: `verified` flips true) or for slug `acme` (47a, 47b: Δ(codebase) reads 1); a qa phase writes a failed `codebase` row for slug `acme` (47a: `verified` flips false); a qa phase writes a passed or a failed `ship` row (47a, 47b: Δ(ship) reads 1; the pills stay equal, which 47f's third control shows is correct for the pills alone); a qa script writes a `link` row from a new element (a second pill appears); a QO that writes a `signoff` row only on a red `mike-test` (47d); a QC copy that, on a ring 1 or ring 2 red or refusal, inserts a `gate` row of stage `ship` or `codebase` straight into `ledger.db` with no jsonl line (`qc-red-ring-inserts-ship-row-in-db-only`: the pills and the jsonl stay equal, the db count of 47c and 47d moves), or one of stage `staging` or `mike-test` with the status the latest row already holds (47c, 47d: the db count of that stage reads one more than the jsonl's).

**B_o.** A live QO copy that records `ledger.py signoff --verdict yes` after the last pick: 47a's PILLS carries another `owner` and reads red.

**Tautology notes.** An empty pills list compares equal to itself; 47a and 47b assert the saved list holds one pill with the stated flags, and 47f shows that `cmp` notices a flipped flag. A stale `before.json` compared with itself cannot happen: PILLS runs as a fresh process after the qa run's last exit, and the file stands saved before the first qa call. A mutant that writes a row and removes it again has no route: the ledger appends only (a rewrite would also fail 46b's prefix check). Two seeds cover both polarities of `verified` and of `validated`, so a mutant that sets either flag to one fixed value reads red in one of them. S47′ must reach a failed `codebase` row without stopping the run, because QC `--build` refuses a latest `codebase` row that failed (`codebase_not_passed`, 14h); the `zeta` slug does that, and Δ(codebase) = 0 on every slug closes the route a pass or fail row would take. The claim reads PILLS from LG on the ledger, never a qa script's own statement.

**Today.** Holds at base: 47f (LG alone). Red: 47a–47e (the qa scripts do not exist, so P47 stops at a missing script). Red-today pair: 47a.

#### C-STAGE-48 · The staging and mike-test chips show state only, and the qa-checks stages list under other rows

Covers: R-STAGE-31 (E-STAGE-11).

**Predicate.** Read through `dashboard.py` from a ledger the qa scripts wrote (the build dashboard design's latest-row rule over the stored inputs of the gate rows), the `staging` chip (ring 1) and the `mike-test` chip (ring 2) of slug `acme` read: `green` with state `passed` when the latest row of the stage passed on the inputs now on disk; `amber` with state `stale` when a stored input changed or went missing (a new check file, a new `build_id`, an edited results or manifest file, a clone with no evidence, and for `mike-test` an edited pick file); `red` with state `failed` when the latest row failed; `grey` with state `not run` when no row exists. A chip's `text` holds the state word, plus `: <reason>` for `stale` only, and never a count: no digit, no word `blocked`, `false_positive` or `same-set`, no `=`. The `mike-test` chip reads `grey` while no `mike-test` row exists, so a red `staging` leaves it grey and nothing on the page names a check. The data block and the rendered page agree on both chips: the starter page holds no chip span in its bytes (its inline script builds each span from the data block), so "rendered" means the page's own script run under the DOM double of `build-dashboard-claims.md` §0.13 (node `vm`; node absent reads red). The stages `qa-checks` and `qa-checks-inspection` color no chip: their names appear in `other_rows` and in the rendered `#other-rows` text while a row of that stage exists, and nowhere on the rendered page while none exists (`#other-rows` then reads `none`). `dashboard.py` stays unedited (C-STAGE-46).

**Formal.** chip(s) = grey ⇔ R(s) = ∅; chip(s) = green ⇔ latest(R(s)).status = pass ∧ every stored input hashes as stored; chip(s) = amber ⇔ latest(R(s)).status = pass ∧ some stored input differs or lacks; chip(s) = red ⇔ latest(R(s)).status = fail; text(chip) ∈ {`passed`, `failed`, `not run`} ∪ {`stale`, `stale: ` + a reason}; no digit in text.

**Scope.**
- The rows need `dashboard.py` and `skills/pipeline/templates/build-dashboard.html` of the build dashboard slice in the tree under test; both exist at base `5271499`. With either absent each row reads red with `no_dashboard`, never a skip. The last Pass/fail clause of R-STAGE-31 (`git diff --stat` empty for `dashboard.py`) falls to C-STAGE-46's row 46a.
- DASHRUN(R) = copy the starter page to `R/docs/design/build-dashboard.html`; run `python3 -I <S>/dashboard.py --repo R --page docs/design/build-dashboard.html --slug acme` (60 s); it exits 0 and prints JSON with `"ok": true`. data = the JSON inside `<script type="application/json" id="build-data">` between `<!-- build-dashboard:data:begin -->` and `<!-- build-dashboard:data:end -->`. chip(R, p) = the entry `phases[p]` (keys `color`, `state`, `reason`, `text`) of slug `acme` in `slugs`, plus the rendered span: run the page copy's inline script over its own data block under the DOM double (the `run_node` and `find_id` route of `test_build_dashboard_page.py`) and read the `span` with class `chip` and `data-chip-phase` = p inside `#slug-table`; its `data-status` must equal `color` and its text content must equal `text`. `#other-rows` is read the same way (its text content). The test reads the page copy's bytes only for the data block and for the string checks that say so.
- D12 = G1 with CF = CHECKS_12 (spec lines filled): twelve checks, all passing at staging. DW = WL with the defaults, call 1 (rows `qa-checks`, `qa-checks-inspection` and `staging` from the workflow's own gate calls; it waits at `mike-test`); a row may add PREP, P3 and call 2. The BR mode `redeploy` (§0.3) reads `abcdef1999999999` and pairs with `--commit abcdef1`.
- Unpinned: the text after `stale: `; the markup of the "other rows" list; the data block's `rings` and `combined`; the order of the page's chips.

**Min class.** E3 (a fresh run of the real dashboard over a ledger the real qa scripts wrote) + E4 (the data block and the markup read back from the page bytes).

**Violation.** A count, a digit or a forbidden word in a chip's text; an amber that stays green after a changed `build_id`, check file, results file, manifest file or pick file; a `mike-test` chip colored while no `mike-test` row exists, or any color but grey after a red `staging`; a data block and a rendered span that disagree; a `qa-checks` or `qa-checks-inspection` row that colors a chip, or that shows nowhere; a staging row whose stored inputs differ from the set S4, so that an edit shows no change; a missing key or an empty `text`.

**Check.**
- 48a D12 → `staging`: `green`, `passed`, `text` exactly `passed`; `mike-test`: `grey`, `not run`, `text` exactly `not run`; both rendered spans agree with the data block. The REPO recipe before any qa call → `staging` `grey`, `not run`.
- 48b D12's recipe with the fake driver in mode one-expect-fail (GS exits 1) → `staging`: `red`, `failed`, `text` `failed`; `mike-test`: `grey`, `not run`; the string `QA-ACME-` stands nowhere in the page bytes, data block included, nor in the rendered text of `#slug-table` and `#other-rows`.
- 48c DW, then `QC --build --commit abcdef1` with BR mode redeploy (BJ's build_id becomes `abcdef1999999999`; FH and DV stay) → `staging`: `amber`, `stale`, `text` starts with `stale`, its `reason` names `.truth/qa/acme/build.json`. Control: the same build with BR mode ok (same bytes, C-STAGE-15) leaves `staging` `green`.
- 48d DW, one change at a time, each followed by DASHRUN on a fresh copy: (i) CF's one-line reword (§0.2) → `amber`, `reason` names `docs/qa/acme-checks.toml`; (ii) one byte appended to RJ → `amber`, names `.truth/qa/acme/staging/results.json`; (iii) one byte appended to EJ → `amber`, names `.truth/qa/acme/staging/evidence.json`; (iv) the folder `D/staging/` removed (a clone with no evidence) → `amber`, `reason` names exactly one path, the first missing one in the order the ledger stores the inputs (sorted by path, S4) and the dashboard walks them, `.truth/qa/acme/staging/evidence.json`, and not `.truth/qa/acme/staging/results.json`: both are gone, and `evidence.json` sorts before `results.json`. Every `text` starts with `stale`.
- 48e DW after PREP, P3 and call 2 (a passed `mike-test` row) → `mike-test`: `green`, `passed`; `staging`: `green`. One byte appended to MT → `mike-test`: `amber`, `reason` names `.truth/qa/acme/mike-test.jsonl`; `staging` stays `green`. On a second DW with PICK(QA-ACME-02, fail) in place of its `pass` and call 2 (a red `mike-test` row) → `mike-test`: `red`, `failed`, `text` `failed`.
- 48f DW after call 1 → `other_rows` holds `qa-checks` and `qa-checks-inspection` and neither `staging` nor `mike-test`; the rendered `#other-rows` text names both words (the script joins the list with `, `); no rendered span bears `data-chip-phase` `qa-checks` or `qa-checks-inspection`. D12 (no qa-checks rows) → `other_rows` holds neither word and the rendered `#other-rows` text reads `none`, so the rendered page names neither.
- 48g across 48a–48e plus two cases, fake driver blocked-02 (ring 1 prints `blocked QA-ACME-02`; `staging` `red`, `text` `failed`) and FP then the fake driver all-ran and GM (a false positive; `mike-test` `red`, `text` `failed`): for every chip of both phases in every case, `text` equals `passed`, `failed` or `not run`, or matches `^stale(: .+)?$`; it holds no digit, no `blocked`, `false_positive` or `same-set`, and no `=`. Over the run the pairs (color, state) of `staging` include all four: green/passed, amber/stale, red/failed, grey/not run.

**B_f.** `C-STAGE-48.chips.json`: rows 48a–48g with the ledger seeds, file edits and `expect`; the test plants each dashboard mutant in a copy of the tree. Mutants: a chip text with a count (`passed 12/12`, `failed 1`, `blocked 1`, `false_positive 1`) (48a, 48b, 48g); a dashboard copy that skips the input re-hash, so amber reads green after a redeploy (48c, 48d); one that colors `mike-test` from `staging` (48b); one that shows the staging chip's count only in the rendered span, not in the data block (48a's span read; a page copy whose script appends a count to `textContent`); one that lists `qa-checks` as a chip, or hides a `qa-checks` row (48f); one that reads the row's report and prints `false_positive` (48g). Qa-side mutants: a PW whose staging gate call leaves out `--input EJ` (48d (iii) stays green; (iv) names `results.json`); a PW's call order alone cannot move any row, since the ledger sorts the stored inputs, so that order falls to C-STAGE-41; a PW that gates `mike-test` without `--input MT` (48e's edit of MT stays green).

**B_o.** A dashboard copy whose staging chip appends the number of checks (`passed 12`): 48a reads red on the digit.

**Tautology notes.** A chip test passes vacuously when the data block lacks the slug, the phase or a field; every row asserts the entry with all four keys and a non-empty `text`. A constant chip (always `passed`, or always `not run`) shows in 48a–48e: `staging` takes all four (color, state) pairs, which 48g asserts. "No digit" holds for an empty text, so `text` must also equal a state word or match the stale form. An amber could come from a parse failure instead of the named change; each amber row pins the reason's path, and 48c's control (a rebuild with the same bytes) leaves the chip green, so the chip follows the file's bytes, not the act of building. The data block could agree with a page that shows more; each row includes the rendered span read. DW's rows come from the workflow's own gate calls, so a call that stores too few inputs shows in 48d; D12's rows come from the test's GS and cover the twelve-check case. The dashboard slice's own tests stay out of reach; this claim pins the end-to-end read of rows the qa build wrote.

**Today.** Red: `dashboard.py` and the starter page exist at base, but the qa scripts do not, so no row can run (each reads red on the missing qa script, §0.4). Red-today pair: 48a.

---

## 2 · Loopholes

Each row names a way a build could show green with the real work undone, and the claim that turns it red. Section 2.2 lists the few holes no claim closes, and where each goes instead.

### 2.1 Stopped by a claim

| # | How a build could fake green | Stopped by |
|---|---|---|
| L1 | `qa_check.py` prints a fixed green first line and exits 0 whatever the file holds | C-STAGE-02, C-STAGE-04, C-STAGE-05, C-STAGE-06 (each known-bad file must turn it red) |
| L2 | A missing, empty or unparsable check file reads as "no problem" | C-STAGE-01, C-STAGE-04, C-STAGE-36 |
| L3 | A check cites no real requirement or element, or an id the spec lacks, and lint still passes | C-STAGE-06 |
| L4 | `spec_line_sha256` compared with a value the check file carries itself, or never compared | C-STAGE-07 (the hash comes from the spec's own line on disk; 07e names the moved one) |
| L5 | The inspection accepts a report that names fewer ids than the file, or counts a repeated id twice | C-STAGE-08 (a multiset), C-STAGE-11 (11c: omit-pass, triple) |
| L6 | The pass row follows the inspector's own `verdict` line, not the report's judged ids | C-STAGE-11 (B_o: today's `--status ${v.verdict}` copied) |
| L7 | The model that wrote the checks inspects them | C-STAGE-10 (same-model refusal), C-STAGE-11 (no `--model` on the `qa-checks` call) |
| L8 | The workflow goes on to staging after a short inspection report | C-STAGE-11 (no `staging` entry, driver call or build call after it) |
| L9 | Ring 1 judges another check file, id set or check than the one the `qa-checks` row gated | C-STAGE-09, C-STAGE-12 |
| L10 | Results or evidence from another build, an older run or a clone pass (stale header, wrong or missing `driver_version`, no header) | C-STAGE-15, C-STAGE-21 (stale-header, wrong-dv, no-dv, no-header), C-STAGE-25 |
| L11 | A stub driver reports every check as passed without running it: a verdict key in its answer, a readback that contradicts the observed value, or no evidence file | C-STAGE-21 (verdict-key-1 to -4), C-STAGE-22, C-STAGE-23 (23c: liar), C-STAGE-41 (41d: no-evidence, no row) |
| L12 | A check passes on the driver's say-so, not on its own `expect` | C-STAGE-22 |
| L13 | A blocked check, or a block with no reason, counts as a pass or drops out of the counts | C-STAGE-23 (blocked-02, blocked-no-reason), C-STAGE-35 |
| L14 | The report's counts hide a failure (a printed count that differs from the lines under it) | C-STAGE-23, C-STAGE-35 |
| L15 | Evidence changes after the row, or the evidence hash comes from the manifest itself | C-STAGE-09, C-STAGE-25, C-STAGE-26 (`--verify-evidence`), C-STAGE-40 (40j, 40k) |
| L16 | A plain rerun turns a false positive into a pass | C-STAGE-24 (a false positive blocks a plain rerun), C-STAGE-43 |
| L17 | Retry to green: the driver runs again until the result passes | C-STAGE-13 (a replay writes nothing), C-STAGE-24, C-STAGE-43 |
| L18 | A rebuild rewrites `build.json` with the same facts and so moves the stored hash | C-STAGE-15 (a same-bytes rebuild leaves the file) |
| L19 | A redeploy leaves the old pass standing: staging stays green for a new build | C-STAGE-34 (`stale_picks`), C-STAGE-40 (40c, 40i), C-STAGE-41 (the row stores BJ), C-STAGE-48 (48c) |
| L20 | A clock, a random value or a machine path sits in a stored byte, so no two runs agree | C-STAGE-17, C-STAGE-29 (29d) |
| L21 | `--prune` removes the evidence behind a passed row, or another slug's folder | C-STAGE-03, C-STAGE-27 |
| L22 | A write outside `.truth/qa/<slug>/` and the pinned files, or a read of another slug's rows | C-STAGE-03, C-STAGE-13, C-STAGE-28 (rows of another slug never count) |
| L23 | The `.gitignore` line lands twice, or the file gets rewritten | C-STAGE-18 |
| L24 | `prepare` lists another set of checks than the file holds, or leaves one out | C-STAGE-28, C-STAGE-29 |
| L25 | `record` takes a pick for an id the file lacks, a list hash that no longer matches, or a `fail` with no note | C-STAGE-30, C-STAGE-31 (refusal order) |
| L26 | `record` rewrites, reorders or drops an earlier pick, or appends two lines | C-STAGE-32 |
| L27 | `audit` reports a clean count for an empty, unparsable or half-written MT | C-STAGE-33 (33e: no MT gives `answered=0`; 33g: `bad_line`), C-STAGE-36 |
| L28 | Ring 2 passes with a pick for an older build, a missing pick or a check whose text changed | C-STAGE-34, C-STAGE-35 |
| L29 | Ring 2 runs while staging stands red or stale | C-STAGE-34 (`staging_not_green`), C-STAGE-42 |
| L30 | Zero checks, or a file of exempt checks only, give a pass | C-STAGE-06, C-STAGE-36, C-STAGE-44 (44e) |
| L31 | A pick rides in a `signoff`, `link`, `item` or `artifact` row, a new table or a second store | C-STAGE-46 |
| L32 | Pills move after a qa run: a qa ring lends `verified`, or a pick sets `validated` | C-STAGE-47 |
| L33 | A prompt rule ("delete the old results first") that an agent can skip while the run still passes | C-STAGE-38 (words only), C-STAGE-40 (the workflow's own delete; 40g killed-disobedient), C-STAGE-21 to C-STAGE-23 (ring-1 refusals) |
| L34 | The lint runs on the default path while staging runs on a custom `qa.checks` path | C-STAGE-38 (38e, 38f), C-STAGE-44 (44g) |
| L35 | Tier B or C treats a lint-red file as no file, and skips it in silence | C-STAGE-44 (44h) |
| L36 | A `[[` counter, or an empty-file test, decides "has checks", so a file of exempt checks runs the phases | C-STAGE-44 (44e) |
| L37 | The qa tail runs on one return path only (the base's early return when `dashboard-match` reads true) | C-STAGE-39 (39c) |
| L38 | The workflow records the picks itself, or runs ring 2 with no picks | C-STAGE-42 |
| L39 | A red `mike-test` maps to a waiting entry or to green | C-STAGE-43 |
| L40 | The false-positive block keys on the build id, so any redeploy clears it | C-STAGE-43 (43e) |
| L41 | With `qa` absent, a return key, a phase title or a call differs from base | C-STAGE-45, C-STAGE-37 (validation applies only when `qa` exists) |
| L42 | A chip shows a count, takes its color from the report's text, or paints `mike-test` while staging stands red | C-STAGE-48 |
| L43 | `dashboard.py` gets edited to name qa files, keys or scripts | C-STAGE-46 (46a, 46f), C-STAGE-48 |
| L44 | A gate call for `staging` or `mike-test` leaves out an input, so a changed file shows no stale chip | C-STAGE-41, C-STAGE-48 (48d, 48e) |
| L45 | A ring, or QO, refuses every input, so a test that reads only refusals goes green | C-STAGE-21 (21z), C-STAGE-30 (30y) |

### 2.2 Residual: no claim closes these

| # | Hole | Why no claim closes it | Where it goes |
|---|---|---|---|
| H1 | A non-string `commit`, `checks`, `config` or `tier` of a shape the rows do not hold (an object, `null`, a boolean) gets coerced, so PW accepts it | Rows 37b to 37e hold one number or one array per key (open question 6); the other shapes stay open | A mutant in the mutation sweep (R18) that coerces each arg; a spec revision if the owner wants it pinned |
| H2 | A `"sign" + "off"` call built at run time, on a path none of 46b to 46g reaches | A word scan (46e) cannot see it; the runs of 46b to 46d reach `prepare`, three picks and ring 2, and 46g reaches the eleven `record` calls it makes (nine refusals, the pass line, the fail line) and no other path | The mutation sweep plants such a call on every other path (`prepare`, `audit`, `--ring`, `--build`, a refusal of any other command) |
| H3 | A driver writes plausible results with matching hashes and the right header for checks it never ran | Ring 1 pins shape, hashes and each check's own `expect`; no script can see that a browser ran | Ring 2: the owner's pick on the same ids exists for this case. A real driver run belongs to the demo ring (§3) |
| H4 | The owner picks without reading the list | A human gate; no check sees it | The trail: C-STAGE-32 (note, session, hashes), C-STAGE-33 (audit) |
| H5 | The order among several ring-1 exit-2 refusals | The spec leaves it open | Claim 21 holds one fault per row, so no row depends on the order |
| H6 | Wording of an error line beyond its pinned tokens | Unpinned by design | A row that fixes only the tokens |

---

## 3 · Out of scope

- Demo ring 3 (its decision ids start `DEMO-`; the check file holds no ring-specific key), and any real staging deploy, real browser or real driver. Every row runs on the fakes of §0.3; the adapters README and `openclaw.md` get shape checks only (C-STAGE-19, C-STAGE-20).
- Any edit of `ledger.py`, `gate_phase.py`, `pipeline_config.py`, `spec_check.py` or `dashboard.py`. C-STAGE-46 pins that they stay as they stand.
- A new ledger table, a `signoff` row, a `link`, `item` or `artifact` row, or another store. C-STAGE-46 pins their absence.
- A model's verdict on a UI. No claim turns on what a model "sees".
- A second driver. One driver name resolves (C-STAGE-19).
- Real data in an environment. `data` other than `synthetic` gets `data_not_synthetic` (C-STAGE-14); a path that lets real data in needs a decision record that names approvals, as `runners.*.approvals` do, and its own design.
- A harder proof that a recorded pick came from a person (spec open question 13). A pick stays a line that the owner's session writes.
- A wider `verified` (spec open question 14). Rings 1 and 2 lend it nothing (C-STAGE-47).
- Richer chip text (spec open question 17), and a chip or shape for `qa-checks` or `qa-checks-inspection` (spec open question 11). C-STAGE-48 pins state words only.
- PW parses no TOML; the qa scripts read it.
- Whether the owner has read the list: a human gate (§2.2, H4).
- Project names, hosts, accounts, people and real data. Invented names only (acme, widget).

---

## 4 · Open questions

Twelve gaps the spec leaves. Each gets a recommended default; the claims use it where the row says so.

1. **How does QO find the check file when `qa.checks` or `qa.config` names a custom path?** The spec names no path option for QO (the script parses `--check-file` and `--config`; C-STAGE-30 rows 30k and 30l hold an empty value to a usage refusal, and the workflow passes neither). *Default:* QO reads the check file path from the stored input of the latest `staging` row that lies outside `.truth/qa/<slug>/` (the ledger stores the inputs sorted by path, so CF is not first when it sits under `docs/`), and the driver prompt names both custom paths. C-STAGE-38 pins what the workflow returns (`owner_list`) only; the route stays the build's choice.
2. **Which `tier` values throw?** The spec names A, B and C. *Default:* any other value, including `a`, an empty string, `AB` and `D`, throws `pipeline: qa: tier ...` before any agent call. C-STAGE-37 (37e) follows it.
3. **What does the entry read when a refusal leaves no gate row (the relay exits 2 and writes none)?** *Default:* the entry holds `phase`, `row_id: null`, `status: null`, `skipped: false` and `error` set to the refusal's first line, and the run stops there (`stopped_at` names the phase). C-STAGE-11 (11c) uses it.
4. **Which refusal does a missing pick give: `missing_pick <id>` or `id_set`?** The spec's R-STAGE-08 ring-2 Pass/fail says one removed id gives `no_verdict id_set`; R-STAGE-23 lists `missing_pick <id>` after `stale_picks`. *Default:* the R-STAGE-23 order stands, so `missing_pick <id>` fires for a check id with no MT line and `id_set` fires only for an id in MT that CF lacks. C-STAGE-34 pins it. The R-STAGE-08 example wants a wording change at the next spec revision.
5. **In which count does a `fail` line with finding `false_positive` fall in the audit's first line?** *Default:* in `false_positive` only, so each answered check counts once and `pass + fail + false_positive = answered`. A `fail` with a blank finding counts in `fail`. A `pass` with that finding counts the same way (the finding decides first). A `pass` whose finding is any other value (`"none"`, `false`, `0`, `null`) counts in `fail`, as ring 2 counts it (C-STAGE-35): the audit and ring 2 read one line one way, so the owner never reads `pass=3` beside a red ring 2. C-STAGE-33 (33b, 33c, 33j, 33k) pins it. The audit's printed spelling of a finding that is no string (`false` or `False`, `null` or `None`) stays unpinned; 33k (ii)–(iv) pin only that it is not `-`.
6. **Does a non-string `commit`, `checks`, `config` or `tier` throw?** The spec names strings only (7 to 40 hex digits, a repo-relative path, `A`, `B` or `C`) and says nothing of a number or an array. *Default:* it throws `pipeline: qa: ...`: a number is no string of hex digits, and an array is no path and no tier, so each reads as the bad value the spec forbids (a value outside the named form). C-STAGE-37 pins one number (`1234567`) and one array per key, and for `checks` and `config` also `null`, `true` and one empty object, and for `tier` also `null` (a `null` throws too: it is no string, so it reads as a value outside the named form, never as an absent key that falls back to the default); the number row holds the weakest reading ("7 to 40 hex digits" could count the digits of a number, which loses leading zeros), so a spec owner who reads it so reverses that one row.
7. **Does a `checks` or `config` path that only aliases SP, a design entry or a report count as "equal"? Does "the inspection report" cover the qa-checks inspection report?** The spec says "a path equal to the spec, a design entry or the inspection report" and says nothing of an alias; its own workflow compares every such path after `collapse` (`namesReport`, the `build_page` check, the `truth` arg; build-dashboard R-DASH-18 words it so). *Default:* equal means equal after PW collapses `.` and `..`, so `./docs/specs/acme-spec.md` throws; C-STAGE-37 pins the four alias rows. For the qa-checks inspection report (`docs/inspections/<slug>-qa-checks-inspection.md`) the spec names "the inspection report" once and PW's `REPORT` names the spec one only; *default, not signed by the owner:* follow the Formal, which refuses the spec inspection report only, so a `checks` value equal to the qa-checks inspection report passes validation and the run starts (row 37f pins it: no throw, at least one call). A spec owner who means both reports widens the Formal and the Predicate together and moves that row to 37c. For `config` the same equality refusal applies: the spec's refusal list ("An absolute path, a path that leaves the repo, a blank value, a path under `.truth/`, a path equal to the spec, a design entry or the inspection report, or an unknown key throws") reads for every path key, and only the `.truth/` refusal skips `config`, because config's own default `.truth/qa.toml` lies there. *Default, not signed by the owner:* a `config` equal to SP, a design entry or the spec inspection report (after PW collapses `.` and `..`) throws `pipeline: qa: <why>` before any call (seven 37d rows: three plain paths and four aliases; the mutants `config-accepts-input`, `config-skips-design` and `config-equal-without-collapse`). A spec owner who limits the equality refusal to `checks` moves those seven rows back to 37f and widens nothing else.
8. **What does `--prune` do with a run folder whose `run.json` is missing or does not parse?** R-STAGE-18 reads the build id of each folder and says nothing of a folder where that read fails; the predicate of C-STAGE-27 ("keeps a folder with no readable `run.json`") is the claims' own reading. *Default:* the folder stays (a build id it cannot read gives no proof that a newer run of its build exists), counts in `kept`, and the call exits 0 with no traceback. C-STAGE-27 pins one missing file (27e), one file that is not JSON (27e-bad), a list (27e-list), an empty file (27e-empty), valid objects with no `build_id` in two folders (27e-nokey), and an object whose `build_id` is no non-blank string: a number in two folders (27e-num), an array (27e-arr), an object (27e-obj), `true` beside `1` (27e-bool), `null` (27e-null, a control) and a blank string, empty or spaces only, in two folders (27e-blank). The judge's round 1 showed that a prune which reads the key without a catch, or which groups the key-less folders as one build, loses evidence for good; the orchestrator's read at `39faeb3` showed the same for a `build_id` of the wrong type (two folders with `7` group as one build; an array or an object raises). *Blank string:* R-STAGE-10 (spec line 98) already holds that a build id must be a non-blank string (`build_unreadable` when `observed` holds no non-blank string `build`), and R-STAGE-18 reads the same value (`run.json` carries "the same `build_id` as the header"), so `""` and a string of spaces read as unreadable here too. A spec owner who prefers a refusal reverses those rows (the five older ones and the new ones alike).
9. **Do upper-case hex digits in `commit` count as "hex digits"?** The spec says `7 to 40 hex digits` and says nothing of case; an upper-case commit (`ABCDEF1`) names the same git object. *Default, not signed by the owner:* the strict reading the Predicate and Formal already state, `^[0-9a-f]{7,40}$`: upper case throws `pipeline: qa: ...` before any call. C-STAGE-37 pins one row (37b, `ABCDEF1`) and the mutant `case-blind-commit`. A spec owner who accepts upper case reverses that one row and the Predicate and Formal regex together (or adds an `i` flag to both).
10. **Does a `count` expect take digits outside ASCII (U+0663 and the like)?** R-STAGE-15 says `v` "is a string of decimal digits equal to `value` as integers"; the Unicode class "decimal digit" includes the Arabic-Indic `٣`, and Python's `int()` reads it as 3. C-STAGE-22's Predicate says "ASCII digits". *Default, not signed by the owner:* the strict reading, `[0-9]+` only, so `٣` fails with `expect_failed` (the row `22a-count-f8` pins it) and a `str.isdecimal()` guard reads red. The superscript `²` (U+00B2) is no decimal digit under either reading and `int()` rejects it, so a QC that crashes on it breaks R-STAGE-15 whatever the owner picks (row `22a-count-f7`). An owner who lets wide digits through reverses `22a-count-f8` only and keeps `22a-count-f7`.
11. **What does `driver_version` do with a link inside the adapters folder: a file link, live or dangling?** The spec (R-STAGE-11) hashes "all files, folders walked, links not followed" and says nothing of a link to a file, and its gate rule lets `--build` exit only 0 or 2. At `39faeb3` the walk opens every file name, so a dangling file link raises `FileNotFoundError` (a traceback, exit 1) and a live file link is hashed through to its target. Row 15e-link already pins that a folder link is not followed. *Signed by the owner (Mike, 2026-12-01, selector pick "Skip links"):* skip every link in the adapters folder, file or folder, live or dangling, the same rule as 15e-link; the digest holds regular files only and a link never raises. C-STAGE-15 pins it (15e-dangling, 15e-filelink; the mutants `dangling-link-crashes` and `file-links-hashed`). *Trade-off:* a change inside a linked file does not move `driver_version` (the same as a linked folder today), so an owner who keeps a driver file as a link into another folder edits it with no stale mark on the staging row. Owner options at the pick: (a) skip links (picked); (b) hash a live link's target and skip a dangling one, which reverses 15e-filelink (the row then expects the digest of `alias.md` with `y` plus LF) and keeps 15e-dangling; (c) refuse any link with exit 2 and a reason code, which reverses 15e-link, 15e-dangling and 15e-filelink (each then expects exit 2 and no `build.json` change).
12. **How does the audit show, as one field, a finding or a session that holds whitespace, or a finding that reads exactly `-`?** The spec (R-STAGE-25) prints `<finding or ->` and `<session or ->` between single spaces, so that "the owner reads each check's id, his word and the session cite in under ten seconds", and names no text form for a value that holds a space, a tab or a line break, nor for a finding that reads `-` (the mark for no finding). At `ce3420d` the audit prints such a value as it stands: a finding of two spaces on a `pass` leaves an empty third field beside a first line that counts a fail (ring 2 counts the same line as `owner_fail`), a finding or session with an inner space moves every later field one place, and a line break splits one check over two lines (an LF for every reader; a CR or U+2028 for any reader that splits as `str.splitlines()` does). The count is not open: ring 2 calls any finding other than `""` on a `pass` a fail (C-STAGE-35's Formal; rows 35g2 and 35h), and the audit counts as ring 2 does (open question 5); an owner who wants a finding of only whitespace to read as blank changes ring 2's rule first, never the audit alone. *Default, not signed by the owner:* rules for the field, no spelling. The value prints as one field that holds at least one character and no whitespace character; it never reads `-` for a finding that is not blank, and never `false_positive` for any finding but that exact string; a string value keeps its words (its runs of visible characters) in their order; a value made of visible characters alone still prints as it stands, a finding of exactly `-` aside (so 33a–33k keep their bytes); stdout holds no line-break character other than the LF that ends each line; a finding that is no string (33k (ii)–(iv), 33m (iii)) follows the same field rules. With it go three smaller defaults: a note of only whitespace, a tab or a line break included, reads as blank and prints `-`, by the test `record` already runs for `no_note` (R-STAGE-24's "the note is blank"; row 33p); a line break inside a note folds or escapes with the note's words kept (row 33q); and a session of only whitespace may print `-` (row 33o (iv)). C-STAGE-33 pins the default (rows 33l–33r; the sixteen mutants from `ws-finding-printed-raw` on). *Trade-off:* the builder picks the spelling (an escape such as `%20`, or a visible stand-in), so two values can print alike, a script cannot rebuild the exact bytes from the audit line, and the owner must learn the build's mark; a value that holds a control or format character outside whitespace (U+0000, U+200B) stays unpinned. Owner options at the pick: (a) field rules only (the default); (b) one exact, reversible spelling signed by the owner (for example percent-escapes for whitespace, `%` and a lone `-`), which turns the field rules of 33l–33o and 33r into exact strings and reverses "prints as it stands" for a value that holds the escape mark itself; (c) refuse such an MT line as `bad_line <k>` with exit 1, which reverses 33l–33o and 33r (each then expects `bad_line 3` and exit 1), needs ring 2 to refuse the same line (C-STAGE-35) or the audit and ring 2 read one line two ways, and needs `record` to refuse such a `--session` with a new code (C-STAGE-31).

---

## 5 · Superseded ids

No claim here replaces a claim of another document. One test id retires, the first row below (C-STAGE-45, row 45i, against C-DASH-51's seven-entry check); no fixture case retires. The second row names no retirement: one pin line that moved after the base (C-STAGE-45, row 45j).

| Locked assertion | Asserts (old) | Replaced by (new) | Retired by |
|---|---|---|---|
| `test_c_dash_51_meta_gains_exactly_one_entry_at_index_2` (claim C-DASH-51, `test_build_dashboard_workflow.py`) | the checkout's `meta.phases` holds exactly seven entries: WF0's six titles with one inserted at index 2 (`len(np_) != 7` reads red) | eleven entries: those seven plus the four qa titles (C-STAGE-45, row 45i) | the test author, by an edit of that one function (R-TRUTH-14), never the builder |
| the `"agnostic_check.py"` entry of `PINS` in each of `test_build_dashboard{,_block,_chips,_lint,_page,_replay,_rings,_workflow}.py` (one line per file; C-STAGE-45, row 45j) | the sha256 that line holds at `5271499`, `eac362661a05d2c9ad0c0de48061d79fab418e99a48ea538ae6e630578a58835` | `2ed5b030e8d1d4ac23c5e290e89afd4cfb30647a4ca3ff9e62626593b9c8e54d` | commit a51097e, 2026-11-28, a pin move after the base (`agnostic_check.py` changed), not a builder edit |

Carrier claims: none. A later step that finds a superseded id adds its row here, and a test author, never the builder, retires the old assertion.
