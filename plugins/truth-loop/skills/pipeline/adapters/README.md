# Staging driver contract

A driver is the one part of the staging phase that touches a live page. It reads what the page shows and reports it. It decides nothing: the script `qa_check.py` applies each check's `expect` to what the driver reports.

## What a driver gets

For one check, a driver gets:

- the check's `steps`, in order (verbs: `open`, `click`, `type`, `read`, `wait_for`);
- the environment's `url`;
- the environment's `profile`, a browser sign-in alias taken from `.truth/qa.toml`.

## What a driver returns

One JSON object per check, in file order:

```json
{
  "id": "QA-ACME-01",
  "status": "ran",
  "observed": {"total": "120.00"},
  "evidence": [
    {"kind": "screenshot", "path": ".truth/qa/acme/staging/run-1/QA-ACME-01.png", "sha256": "<64 hex>"},
    {"kind": "readback", "path": ".truth/qa/acme/staging/run-1/QA-ACME-01.txt", "sha256": "<64 hex>"}
  ]
}
```

| Key | Holds |
|---|---|
| `id` | the check's id |
| `status` | `ran` or `blocked`, nothing else |
| `observed` | an object: each `as` name of the check's `read` steps maps to the text read, or to `null` when the target sat nowhere on the page |
| `reason` | a non-blank string when `status` is `blocked`; absent when `ran` |
| `evidence` | a list of `{kind, path, sha256}`: one screenshot (`<id>.png`) and one read-back text file (`<id>.txt`) |

The driver returns no pass or fail field. It never adds a field that rates the page. A `status` other than `ran` or `blocked` makes the script refuse the whole file.

## Hard limits

- A driver holds no `secret`, reads none and never types one. The `profile` alias already carries the sign-in.
- A driver never clicks a `consent` screen (allow, authorize, install, continue).
- A step that needs a human (a phone code, a CAPTCHA, a consent screen) returns `blocked` with a `reason`. It never guesses a value and never skips the step.
- A driver reads real text from the page. It never invents, rounds or repairs a value.
- The build text a page shows comes from the running deployment, never from a tracked file: a page that prints its own commit cannot match the commit that contains it.

## The results file

The agent step that runs the driver writes `.truth/qa/<slug>/staging/results.json` only after every check has run:

- `header`: `schema` (`truth-qa-results/1`), `ring` (1), `slug`, `build_id`, `driver_version`, `checks_file_sha256`;
- `results`: the list of per-check objects above, plus `check_sha256` and `checks_file_sha256` on each.

The `build_id` in the header comes from `build.json`, which `qa_check.py --build` writes. The run folder holds its own `run-<n>/run.json` (`build_id` only). The write order is `run-<n>/run.json`, then `staging/evidence.json`, then `staging/results.json` last. Before it starts, it deletes any old top-level `results.json` and `evidence.json`, and never a `run-<n>/run.json`. A run that ends early leaves no results file, so no header exists and the phase stops.

## Adding a driver

1. Add one file `<driver>.md` to this folder. The name matches `[a-z][a-z0-9-]*`.
2. Set `driver = "<driver>"` under `staging` in `.truth/qa.toml`.

No check changes. The script resolves the driver to this folder and hashes every file in it into `driver_version`, so a changed adapter makes the old staging row stale.
