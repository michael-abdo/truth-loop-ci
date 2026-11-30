# openclaw adapter

Config word: `driver = "openclaw"`. It follows the contract in `README.md` and adds only the tools below.

## Tools

The driver uses the `openclaw_browser_*` tools (open, navigate, snapshot, click, type, screenshot, evaluate, tabs, close) and nothing else that touches the web.

## Run

1. Open a tab in the environment's `profile` alias (leave the tool's own `profile` choice to that alias; never pick another one).
2. For each check, in file order, do its `steps` one at a time:
   - `open`: navigate to the environment `url` plus the step's path.
   - `click`, `type`: find the element a person would call the `target` in a page snapshot; act once; read the page again.
   - `wait_for`: poll the snapshot until the `target` shows, up to the run's `timeout_s`.
   - `read`: copy the visible text of the `target` into `observed` under the step's `as` name. When the `target` sits nowhere on the page, store `null`.
3. Save one screenshot `<id>.png` of the page where the value sat, and one read-back file `<id>.txt` with the text read. Both go in `.truth/qa/<slug>/staging/run-<n>/`, where `<n>` is one more than the highest run folder there. Hash both with sha256.
4. Return the object of the contract: `id`, `status`, `observed`, `reason` when blocked, `evidence`.
5. After the last check, write `staging/results.json`, `staging/evidence.json` and `run.json` (`build_id` only) as the contract says.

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
