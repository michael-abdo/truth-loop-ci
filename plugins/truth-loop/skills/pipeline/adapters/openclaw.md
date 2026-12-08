# openclaw adapter

Config word: `driver = "openclaw"`. It follows the contract in `README.md` and adds only the tools below.

## Tools

The driver uses the `openclaw_browser_*` tools (open, navigate, snapshot, click, type, screenshot, evaluate, tabs, close) and nothing else that touches the web.

## Run

1. Open a tab in the environment's `profile` alias (leave the tool's own `profile` choice to that alias; never pick another one). When the tool refuses the alias (another group, unknown, not started), stop with `profile_refused <alias>`: write no results, set no override reason, open no other profile and edit no config. The page tools take no tab id and act on the current page, so list the tabs before and after the open: exactly one new tab becomes the run tab, and its URL must begin with the environment `url`; otherwise stop `tab_unclear`. A screenshot returns the tab id; it must equal the run tab before and after every read. Close the run tab on every exit.
2. For each check, in file order, do its `steps` one at a time:
   - `open`: navigate to the environment `url` plus the step's path.
   - `click`: find the element a person would call the `target` in a fresh snapshot and click it once. No key press follows.
   - `type`: focus the `target` field, clear its old text (select all, then replace), type the step's `text` and press nothing. A form that needs a submit uses a `click` step on its button.
   - `wait_for`: poll the snapshot until the `target` shows, up to the run's `timeout_s`.
   - `read`: take a `snapshot` with `format=ai` (never `format=aria`). Copy the visible text of the value that belongs to the `target` (label left out, outer whitespace trimmed) into `observed` under the step's `as` name: `"total": "120.00"`. When `snapshot` answered and the `target` sits nowhere on the page, store `null`. When `snapshot` times out twice, `evaluate` may read the same element's `innerText` once, with no retry; when that fails too, stop and store nothing. A timed-out call never becomes `null`.
3. Take one viewport screenshot of the page as it sits. The tool saves its file outside the run folder, so copy it to `<id>.png`, and write the text read to `<id>.txt`. Both copies go in `.truth/qa/<slug>/staging/run-<n>/`, where `<n>` is picked once per run: one more than the highest run folder there (1 when none). Hash the copies with sha256, never the tool's own file, and list only their repo-relative paths.
4. Return the object of the contract: `id`, `status`, `observed`, `reason` when blocked, `evidence`.
5. After the last check, write in this order: `staging/run-<n>/run.json` (`build_id` only, taken from `build.json`), then `staging/evidence.json`, then `staging/results.json` last, as the contract says. A run that ends early leaves none of the three.

## Blocked

Return `status` `blocked` and a plain `reason` when:

- a sign-in page, a phone code, a CAPTCHA or a `consent` screen shows (the driver stops on it and never clicks it);
- a step finds no element after the wait;
- the tool or the profile fails to start.

The driver never retries a human step and never guesses what the page would have shown.

## Never

- This adapter returns no pass or fail field, no rating and no score. Its only words for a check are `ran` and `blocked`.
- It holds no `secret`, never reads the vault and never types a password. The `profile` alias carries the sign-in.
- It never writes outside `.truth/qa/<slug>/staging/`.
- It never edits `.truth/qa.toml` or any check file.
