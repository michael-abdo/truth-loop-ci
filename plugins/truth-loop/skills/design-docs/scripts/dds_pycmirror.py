"""Test-side helper: the folder the dds tests spawn the five scripts from.

A script that runs as __main__ never gets a cached .pyc, so each of the thousands of child starts in the dds suite
compiles the script again.  CPython decides "this file holds bytecode" from the magic number, not the extension
(`maybe_pyc_file`, and runpy's `read_code`), so a file named `design_check.py` that holds the .pyc bytes runs under
`python -I` exactly like the source.  This helper builds such a mirror once, and `spawn_dir()` returns its folder.

The mirror copies the plugin tree with symlinks for every entry except the five compiled files, so everything a script
reaches from its own `__file__` (the sibling checker, `../../pipeline/templates/build-dashboard.html`) still resolves.
The folder name holds a sha256 over the five sources, the real folder, `sys.version` and `sys.executable`: one changed
byte, a new Python or another checkout builds a new mirror and no old one serves stale bytes.

Before any use the helper runs `--help` of all five scripts from the source and from the mirror and compares exit code,
stdout and stderr.  A build error or a mismatch returns the real folder AND raises a RuntimeWarning, so a lost speedup
shows up in the pytest warning summary.  DDS_PYC_MIRROR=off returns the real folder without a warning.
The scripts and their tests stay as written: the mirror only changes which file the test spawns.
"""
import fcntl
import hashlib
import os
import py_compile
import shutil
import subprocess
import sys
import tempfile
import time
import warnings
from pathlib import Path

HERE = Path(__file__).resolve().parent
SCRIPTS = ("design_check.py", "design_cos.py", "design_review.py", "design_round.py", "source_pin.py")
READY = ".ready"
KEEP_SECONDS = 3 * 24 * 3600
_CACHE = {}


def mirror_root():
    """Where mirrors live: DDS_PYC_MIRROR_ROOT, else the outputs disk, else a private folder under the temp dir."""
    env = os.environ.get("DDS_PYC_MIRROR_ROOT")
    if env:
        return Path(env)
    base = Path("/Volumes/EXTENDED/outputs")
    if base.is_dir():
        return base / "truth-loop" / "dds-pyc-mirror"
    return Path(tempfile.gettempdir()) / ("dds-pyc-mirror-%d" % os.getuid())


def mirror_key(real):
    """Hex key of one mirror: the five sources, the real folder and the interpreter."""
    real = Path(real)
    h = hashlib.sha256()
    for name in SCRIPTS:
        h.update(name.encode() + b"\0" + (real / name).read_bytes() + b"\0")
    for part in (str(real), sys.version, sys.executable):
        h.update(part.encode("utf-8", "surrogateescape") + b"\0")
    return h.hexdigest()[:24]


def _scripts_of(mirror, real):
    """The folder inside a mirror that holds the compiled five (same relative place as the real one)."""
    return Path(mirror) / Path(real).relative_to(Path(real).parents[2])


def _build(real, dest):
    """Fill `dest` with the plugin tree as symlinks, except the five scripts, which become compiled copies."""
    real = Path(real)
    plugin = real.parents[2]
    chain = list(real.relative_to(plugin).parts)
    src, dst = plugin, Path(dest)
    for part in chain + [None]:
        dst.mkdir(exist_ok=True)
        for entry in sorted(os.listdir(src)):
            if entry == part or entry == "__pycache__":
                continue
            if part is None and entry in SCRIPTS:
                continue
            os.symlink(src / entry, dst / entry)
        if part is None:
            break
        src, dst = src / part, dst / part
    for name in SCRIPTS:
        py_compile.compile(str(real / name), cfile=str(dst / name), dfile=str(real / name), doraise=True,
                           optimize=0, invalidation_mode=py_compile.PycInvalidationMode.UNCHECKED_HASH)


def _prune(root, keep):
    now = time.time()
    for entry in os.listdir(root):
        if entry.startswith("m-") and entry != keep:
            p = root / entry
            try:
                if now - os.stat(p / READY).st_mtime > KEEP_SECONDS:
                    shutil.rmtree(p, ignore_errors=True)
            except OSError:
                pass


def ensure_mirror(real, root=None):
    """Path of the mirror for `real`; builds it under a file lock when no ready one exists."""
    real = Path(real)
    root = Path(root) if root is not None else mirror_root()
    root.mkdir(parents=True, exist_ok=True)
    key = mirror_key(real)
    final = root / ("m-" + key)
    if (final / READY).exists():
        return final
    with open(root / ".lock", "a+") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        if not (final / READY).exists():
            tmp = root / (".b-%d-%s" % (os.getpid(), key))
            shutil.rmtree(tmp, ignore_errors=True)
            _build(real, tmp)
            (tmp / READY).write_text(key)
            shutil.rmtree(final, ignore_errors=True)
            os.rename(tmp, final)
            _prune(root, final.name)
    return final


def _help_run(script):
    cp = subprocess.run([sys.executable, "-I", str(script), "--help"], cwd=tempfile.gettempdir(),
                        capture_output=True, timeout=60)
    return cp.returncode, cp.stdout, cp.stderr


def probe_equal(real, mirrored):
    """True when `--help` of all five scripts gives the same exit code, stdout and stderr from both folders."""
    for name in SCRIPTS:
        a = _help_run(Path(real) / name)
        if not (a[1] or a[2]):
            return False
        if a != _help_run(Path(mirrored) / name):
            return False
    return True


def resolve(real, root=None, probe=None):
    """(folder, reason): the mirror folder and "", or the real folder and why the mirror did not serve."""
    real = Path(real)
    try:
        mirror = ensure_mirror(real, root)
        mirrored = _scripts_of(mirror, real)
        ok = (probe or probe_equal)(real, mirrored)
    except Exception as e:  # any failure keeps the suite running on the real sources
        return real, "%s: %s" % (type(e).__name__, e)
    if not ok:
        return real, "the --help probe of the mirror differs from the real scripts"
    return mirrored, ""


def spawn_dir(real=None):
    """The folder to spawn the five scripts from: the compiled mirror, else `real` (default: this file's folder)."""
    real = Path(real or HERE).resolve()
    if real in _CACHE:
        return _CACHE[real]
    if os.environ.get("DDS_PYC_MIRROR") == "off" or real != HERE:
        out = real
    else:
        out, why = resolve(real)
        if why:
            warnings.warn("dds pyc mirror not used, spawning the real sources (the suite runs slower): " + why,
                          RuntimeWarning, stacklevel=2)
    _CACHE[real] = out
    return out
