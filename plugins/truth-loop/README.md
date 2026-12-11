# Product Development Pipeline (plugin `truth-loop`, v2.0.0)

Stakeholders → Mike → Design Docs → Agents (Spec · Claim · Test · Build) → Codebase → Staging →
Mike Test → Demo. **`PIPELINE.md` in this folder = the one source of truth**: the diagram, the three
validation loops, the COS-layer table (which layer each phase serves, and who owns it), the five
invariants, the stage table, the ledger, the build order.

The first three boxes (Stakeholders → Mike → Design Docs) belong to one standalone skill,
`design-docs`. It walks the owner and each stakeholder from L1 Value through L2 Concern, L2.5
Dimensions and L3 Intent, and ends at sign-off. Its output is the signed design docs (elements = the
L3 intents) plus the tagged pictures, which is the Design Docs input the pipeline expects. The pictures
then track build status. From L3 check down, the pipeline owns every phase.

## Skills

| Skill | Pipeline boxes | Status |
|---|---|---|
| `truth-telling` | Agents · Claim → Agents · Test (+ different-model review, handoff file) | v1 ✅ installed |
| `execute` | Agents · Build → Codebase, against the locked handoff | v1 ✅ installed |
| `design-docs` | Stakeholders · Mike · Design Docs: owner revision loop, stakeholder sign-off, tagged pictures | design signed (revision 3), spec next ⏳ |
| `pipeline` | the whole chain as one resumable workflow over the ledger | v2 🛠 ledger done |
| `specify`, `stage`, `trail` | Spec + inspection · Staging + openclaw · orphans + pills | v2 ⏳ |

## The contract: `docs/specs/<slug>-handoff.json`

`claims_path`, `claims_commit_sha`, `test_command`, `test_files[]` (path + sha256), `test_ids[]`,
`baseline` (ids failing today), `authored_by` (models), `claims_map` (path, sha256, map_hash).
Hashes come from `write_handoff.py` reading disk, never from agent reports. Test files stay
read-only; `check_handoff.py` re-hashes them, and any edit or missing file fails the unit. A unit
finishes only when every listed test id runs green. Agents commit, never push, never send email.

## The ledger: `<repo>/.truth/`

`ledger.db` (SQLite index, gitignored) + `ledger.jsonl` (append-only record, committed).
`skills/pipeline/scripts/ledger.py --repo R --slug S resume --stage ST --input …` says whether a
box may skip. Details and claims in `PIPELINE.md`.

## Install

Directory marketplace `<plugins dir>/.claude-plugin/marketplace.json`, where `<plugins dir>` is the
folder that holds this plugin. In `~/.claude/settings.json` (merge into existing objects):

```json
"extraKnownMarketplaces": { "<marketplace>": { "source": { "source": "directory", "path": "<plugins dir>" } } },
"enabledPlugins": { "truth-loop@<marketplace>": true }
```

Then `/plugin install truth-loop@<marketplace>` or restart. The plugin carries the display name
Product Development Pipeline at version 2.0.0; its id stays `truth-loop`.

## Tests

```
python3 -m pytest skills/truth-telling/scripts/test_claims_check.py skills/execute/scripts/test_check_handoff.py skills/pipeline/scripts/test_ledger.py
python3 skills/truth-telling/scripts/claims_check.py --root . --claims docs/specs/ledger-claims.md --tests skills/pipeline/scripts --fixtures fixtures/known-bad --id-pattern 'C-LEDGER-[0-9]+'
```
