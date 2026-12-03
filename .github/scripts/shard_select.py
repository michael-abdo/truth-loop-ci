"""pytest plugin for .github/workflows/verify-shards.yml: run only this shard's chunks of the big test files.

Loaded with `-p shard_select` (PYTHONPATH = this folder). Reads two environment variables:
  SHARD_CHUNKS     "path@J/K,..." as printed by `verify_report.py split` (empty = do nothing)
  SHARD_DURATIONS  the durations file (its "items" give seconds per test)
Every shard (and every xdist worker) collects the same tests of a chunked file and splits them with the same
function (verify_report.chunk_buckets), so each test lands in exactly one chunk. A test with no recorded seconds
gets the file's mean. Nothing here picks tests by node id on the command line, so ids with brackets stay safe.
"""
import os

import pytest

import verify_report


def _key(item):
    """(file path relative to the working folder, test key after the file) of one collected test."""
    path = getattr(item, "path", None) or item.fspath
    rel = os.path.relpath(os.path.realpath(str(path)), os.path.realpath(os.getcwd())).replace(os.sep, "/")
    _, _, key = item.nodeid.partition("::")
    return rel, key


def pytest_collection_modifyitems(config, items):
    spec = os.environ.get("SHARD_CHUNKS", "")
    if not spec.strip():
        return
    try:
        chunks = verify_report.parse_chunks(spec)
        known = verify_report.load_item_durations(os.environ["SHARD_DURATIONS"])
        drop = verify_report.select_keys([_key(i) for i in items], chunks, known)
    except (ValueError, KeyError, OSError) as exc:
        raise pytest.UsageError(f"shard_select: {exc}")
    kept, dropped = [], []
    for item in items:
        (dropped if _key(item) in drop else kept).append(item)
    items[:] = kept
    if dropped:
        config.hook.pytest_deselected(items=dropped)
