"""Shared base resolver of the loop-glue tests (one copy; the execute tests import it too).

A pin is (commit, plugin_tree): the full commit id the claims header names, and the tree hash of the plugin folder at that
commit. A scrubbed copy of the repo keeps every tree but gives its commits new ids, so the named id may be absent there.
resolve() gives the named commit when git has it, else the first commit of `git rev-list --all` whose plugin tree equals
plugin_tree (the same bytes under the plugin), else it raises AssertionError: red with a clear message, never a skip.

Every git call here drops all GIT_* variables from its env and names its cwd.
"""
import os
import subprocess

HERE = os.path.dirname(os.path.abspath(__file__))
PLUGIN = os.path.normpath(os.path.join(HERE, "..", "..", ".."))
TIMEOUT = 120

TREE_F9A7988 = "9b089aee098aef39f51bcce6d740a983ec95aeab"  # plugins/truth-loop at f9a7988a52cb1e225893e8a00451b9519a1bc4bf
TREE_09EE981 = "1d9d5e0b48ad25d9183b894418931be68a39c599"  # plugins/truth-loop at 09ee981b3116bc5b6eb94227a89be8586c3dd5c4
PLUGIN_TREES = {
    "f9a7988a52cb1e225893e8a00451b9519a1bc4bf": TREE_F9A7988,
    "09ee981b3116bc5b6eb94227a89be8586c3dd5c4": TREE_09EE981,
}

_CACHE = {}


def _env():
    return {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}


def _git(args, cwd, stdin=None):
    feed = {"input": stdin} if stdin is not None else {"stdin": subprocess.DEVNULL}
    return subprocess.run(["git", "--no-replace-objects", *args], cwd=str(cwd), env=_env(), capture_output=True,
                          timeout=TIMEOUT, **feed)


def resolve(commit, tree=None, cwd=None, why=None):
    """The commit to read the base from. `why` (a list, optional) gets 'direct' or 'tree-match'."""
    tree = tree or PLUGIN_TREES.get(commit)
    assert tree, f"no plugin tree pinned for base {commit[:12]}: add it to PLUGIN_TREES"
    cwd = os.path.realpath(cwd or PLUGIN)
    key = (commit, tree, cwd)
    if key in _CACHE:
        found, how = _CACHE[key]
    else:
        found, how = None, None
        p = _git(["cat-file", "-e", commit + "^{commit}"], cwd)
        if p.returncode == 0:
            sp = _git(["rev-parse", "--show-prefix"], cwd)
            assert sp.returncode == 0, f"git rev-parse --show-prefix failed in {cwd}: {sp.stderr[-200:]!r}"
            pre = sp.stdout.decode().strip().rstrip("/")
            tp = _git(["rev-parse", f"{commit}:{pre}"], cwd)
            got = tp.stdout.decode().strip()
            assert tp.returncode == 0 and got == tree, (f"base {commit[:12]} holds plugin tree {got[:12]!r}, not the "
                                                        f"pinned {tree[:12]}: the pin and the commit disagree")
            found, how = commit, "direct"
        else:
            sp = _git(["rev-parse", "--show-prefix"], cwd)
            assert sp.returncode == 0, f"git rev-parse --show-prefix failed in {cwd}: {sp.stderr[-200:]!r}"
            pre = sp.stdout.decode().strip().rstrip("/")
            rl = _git(["rev-list", "--all"], cwd)
            assert rl.returncode == 0, f"git rev-list --all failed in {cwd}: {rl.stderr[-200:]!r}"
            revs = rl.stdout.decode().split()
            q = "".join(f"{c}:{pre}\n" for c in revs).encode()
            bc = _git(["cat-file", "--batch-check"], cwd, stdin=q)
            for c, line in zip(revs, bc.stdout.decode().splitlines()):
                if line.split(" ")[0] == tree:
                    found, how = c, "tree-match"
                    break
        _CACHE[key] = (found, how)
    assert found, (f"base {commit[:12]} is not in this repo and no commit has the pinned plugin tree {tree[:12]}: "
                   "red, never a skip")
    if why is not None:
        why.append(how)
    return found
