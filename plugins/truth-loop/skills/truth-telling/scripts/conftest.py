"""Session setup shared by every test folder of the truth-loop plugin (the same text sits in each one).

Git auto-maintenance (`maintenance.auto`, `gc.auto`) can start in a scratch repo while a test copies it
(shutil.copytree vs maintenance.lock). This file switches both off for every `git` the tests start.

How: it wraps subprocess.Popen. A call whose program is `git` gets GIT_CONFIG_COUNT / GIT_CONFIG_KEY_n /
GIT_CONFIG_VALUE_n (git 2.31 and later) added to its env, appended after any entries already there. It
does this for an explicit env dict too, because several test helpers build a fresh env without os.environ.
os.environ stays as it was: some tests assert that no GIT_* name reaches a tool. Calls that start a
python tool (not git) keep their env untouched.
"""
import os
import subprocess

_SETTINGS = (("maintenance.auto", "false"), ("gc.auto", "0"))
_REAL_INIT = subprocess.Popen.__init__


def _is_git(args, shell):
    if isinstance(args, (str, bytes, os.PathLike)):
        if not shell:
            first = os.fsdecode(args)
        else:
            parts = os.fsdecode(args).split()
            first = parts[0] if parts else ""
    else:
        try:
            first = os.fsdecode(args[0])
        except (TypeError, IndexError):
            return False
    return os.path.basename(first) == "git"


def _with_maintenance_off(env):
    out = dict(os.environ if env is None else env)
    try:
        n = int(out.get("GIT_CONFIG_COUNT", "0"))
    except ValueError:
        n = 0
    for key, value in _SETTINGS:
        out["GIT_CONFIG_KEY_%d" % n] = key
        out["GIT_CONFIG_VALUE_%d" % n] = value
        n += 1
    out["GIT_CONFIG_COUNT"] = str(n)
    return out


def _popen_init(self, args, *rest, **kw):
    if not rest and _is_git(args, kw.get("shell", False)):
        kw["env"] = _with_maintenance_off(kw.get("env"))
    return _REAL_INIT(self, args, *rest, **kw)


if not getattr(subprocess.Popen.__init__, "_maintenance_off", False):
    _popen_init._maintenance_off = True
    subprocess.Popen.__init__ = _popen_init
