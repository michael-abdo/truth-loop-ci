"""judge_runs_check.py <dir>: sort a judge's saved faults, lane by lane, into five lists.

Each direct sub-folder of <dir> (not a link, name not starting with a dot) is a lane. In a lane, a fault id is the
name of a file ending .patch or .out with that suffix cut off. A fault lands in one list:
  pairs       a non-blank .patch and a non-blank .out that holds a result line
  patch_only  a non-blank .patch and no usable .out
  out_only    an .out with a result line and no usable .patch that is no control
  controls    an .out with a result line beside a regular, readable, blank .patch, under a control name: an id
              holding the word control (any case) with no ASCII letter or digit beside it. A blank patch under
              any other id stays out_only.
  no_result   a non-blank .out with no result line
A result line holds a whole count of 1 or more next to an outcome word (pass, fail or error, in their usual
forms), as "N word", "word: N", "word=N" or "word N". The script runs no test and changes nothing; it prints one
JSON line. Exit 0: the lists. Exit 2: a folder it cannot count, as {"ok": false, "error": "<token>: <detail>"}.
"""
import json
import os
import re
import stat
import sys

WORD = r"(?:pass(?:e[sd]|ing)?|fail(?:ed|s|ing|ures?)?|errors?)"
COUNT = r"0*[1-9][0-9]*"
LEFT = r"(?<![A-Za-z0-9_])"
RIGHT = r"(?![A-Za-z0-9_])"
FORMS = (
    COUNT + r"[ \t]+" + WORD,
    WORD + r"[ \t]*[:=][ \t]*" + COUNT,
    WORD + r"[ \t]+" + COUNT,
)
RESULT = re.compile(LEFT + "(?:" + "|".join(FORMS) + ")" + RIGHT, re.IGNORECASE | re.ASCII)
CONTROL = re.compile(r"(?<![A-Za-z0-9])control(?![A-Za-z0-9])", re.IGNORECASE | re.ASCII)
SUFFIXES = (".patch", ".out")
LISTS = ("pairs", "patch_only", "out_only", "no_result", "controls")


def refuse(token, detail):
    print(json.dumps({"ok": False, "error": token + ": " + detail}))
    sys.exit(2)


def text_of(path):
    """The text of a regular file (by lstat) this process can read, or None."""
    try:
        if not stat.S_ISREG(os.lstat(path).st_mode):
            return None
        with open(path, "rb") as handle:
            data = handle.read()
    except OSError:
        return None
    return data.decode("utf-8", "replace")


def has_result_line(text):
    return any(RESULT.search(line) for line in text.split("\n"))


def count_lane(path):
    try:
        names = os.listdir(path)
    except OSError:
        refuse("unreadable_lane", "a lane folder cannot be listed")
    ids = set()
    for name in names:
        for suffix in SUFFIXES:
            if name.endswith(suffix):
                fault = name[: -len(suffix)]
                if fault and not fault.startswith("."):
                    ids.add(fault)
    lists = {key: [] for key in LISTS}
    for fault in sorted(ids):
        patch = text_of(os.path.join(path, fault + ".patch"))
        run = text_of(os.path.join(path, fault + ".out"))
        has_patch = patch is not None and patch.strip() != ""
        has_run = run is not None and run.strip() != ""
        has_result = has_run and has_result_line(run)
        if has_patch and has_result:
            lists["pairs"].append(fault)
        elif has_run and not has_result:
            lists["no_result"].append(fault)
        elif has_patch:
            lists["patch_only"].append(fault)
        elif has_result and patch is not None and CONTROL.search(fault):
            lists["controls"].append(fault)
        elif has_result:
            lists["out_only"].append(fault)
    return lists


def main(argv):
    if len(argv) != 1:
        refuse("usage", "judge_runs_check.py <dir>")
    top = argv[0]
    if not os.path.isdir(top):
        refuse("no_dir", "no readable folder at the path given")
    try:
        entries = list(os.scandir(top))
    except OSError:
        refuse("no_dir", "the folder cannot be listed")
    lanes = sorted(e.name for e in entries if not e.name.startswith(".") and e.is_dir(follow_symlinks=False))
    if not lanes:
        refuse("no_lane", "no lane folder in the folder given")
    print(json.dumps({"ok": True, "lanes": {name: count_lane(os.path.join(top, name)) for name in lanes}}))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
