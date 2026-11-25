# Parallel test runs (pytest-xdist) — spec

## Goal

Run the plugin's pytest suite four processes at a time with the same result per test id as a serial
run, so builds, gates and truth runs finish faster. xdist stays an optional runner: nothing in the
plugin imports it, no runtime dependency is added, and a plain serial `python3 -m pytest -q skills`
keeps working with no change.

## How to run in parallel

```sh
python3 -m venv --system-site-packages <scratch>/xdist-venv      # outside the plugin tree
<scratch>/xdist-venv/bin/pip install pytest-xdist                # the one extra package
cd plugins/truth-loop
nice -n 19 <scratch>/xdist-venv/bin/python -m pytest -q skills -n 4 --dist loadgroup \
    -p no:cacheprovider --basetemp=<own tmp dir>
```

- `-n 4` is the cap. A bigger count is off limits while other runs share the machine.
- `--dist loadgroup` is required: tests marked `xdist_group` stay on one worker, in file order.
- Each run takes its own `--basetemp` (xdist gives every worker a sub-folder of it) and deletes it after.
  The folder must sit outside any git repository: several tests assert that their scratch folder has
  no repo above it, and a basetemp inside a repo turns hundreds of them red (serial and parallel alike).
- Serial stays the reference: omit `-n` and `--dist`.

## Pass rule

Over the whole `skills` suite, the parallel run's outcome per test id (passed, failed, skipped,
error) equals the serial run's outcome per test id. The set of red tests today stays the set of red
tests: a parallel run must not turn one red test green or one green test red.

- Proof: one serial run and three parallel runs, each with its own junit file; the comparison lists
  every test id whose outcome differs. The list must stay empty.
- Order: the first parallel run keeps the file order and lets xdist hand out work as workers free up;
  the other two shuffle the collected tests with a fixed seed each (a tiny runner-side plugin loaded
  with `-p` on the outer run only). Do not install `pytest-randomly` in the runner's environment:
  several tests start their own inner `pytest` with the same interpreter and expect the inner
  collection in file order, so the plugin turns them red for a reason that has nothing to do with xdist.
- A differing id counts as a collision, not as flakiness: find the shared state and fix it (below).

## Shared-state audit

Each item names what to look for and the rule that settles it.

| # | Shared state | Rule |
|---|---|---|
| 1 | Fixed paths outside pytest's temp folders (`/tmp/<name>`, a fixed name under the temp dir) | every test writes under `tmp_path` or an own `mkdtemp`; a fixed path moves into one |
| 2 | Writes inside the plugin tree or its `.truth/` folder | none allowed; tests work on copies under `tmp_path`; a tree hash before and after a run must match |
| 3 | Fixed network ports, sockets, lock files | none allowed; a port comes from the OS (port 0) |
| 4 | Working directory changes (`os.chdir`) | none, or monkeypatched and restored |
| 5 | Environment changes outside `monkeypatch` | none; subprocesses take an `env=` copy |
| 6 | Module globals and import caches that a test mutates | per process only; a test that edits `sys.path` or `sys.modules` restores them |
| 7 | Git state (a shared repo index, hooks, config) | each test inits its own repo under `tmp_path`; the plugin repo is read only |
| 8 | Files shared between tests through `__file__` paths (scripts, fixtures, docs) | read only |
| 9 | Timing: sleeps and timeouts that load changes | a timeout must hold under four workers on a busy machine, else the test goes serial-only |

A test that cannot be made safe carries `@pytest.mark.xdist_group("serial-only")` and is listed in
the build report. A fix lives in a test helper or a conftest, never in an assertion, and never in a
test that is red by design, a claims doc, a spec, a fixture, a handoff or a claims-map file.

## Non-goals

- Fixing any of the tests that are red today.
- A faster or smaller suite (no test is dropped, merged or skipped).
- Making xdist a requirement, a plugin dependency or a gate rule.
- Parallelism inside one test, or above four workers.

## Audit result (first run of this spec)

- A grep of every `test_*.py` under `skills` found no fixed `/tmp` path, no `os.chdir`, no
  `os.environ` writes outside `monkeypatch`, no sockets or ports, and no writes into the plugin
  tree: tests write under `tmp_path` or their own `mkdtemp`. No fix to any test, helper or conftest
  was needed, and no test needed a serial-only mark.
- Measured: one serial run and three parallel runs (`-n 4`, file order, then two seeded shuffles) over
  the whole `skills` suite gave the same outcome for all 10,571 test ids (all passed), and the tree
  hash before and after stayed equal. Wall time: serial about 64 minutes, parallel about 15 to 16
  minutes each (all runs shared a busy machine, so read the ratio, about 4 times, not the minutes).
- Hazards found while measuring, both on the runner side: a `--basetemp` inside a git repository turns
  about 1,400 tests red in any mode; `pytest-randomly` in the runner's environment turns about 220
  tests red (the inner `pytest` runs shuffle). Neither touches the plugin.
