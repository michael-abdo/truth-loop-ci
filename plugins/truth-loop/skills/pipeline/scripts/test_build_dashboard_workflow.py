"""Tests for the build-dashboard workflow claims C-DASH-48, C-DASH-49, C-DASH-50 and C-DASH-51 (`build_page` in pipeline.workflow.js).

Claims: docs/specs/build-dashboard-claims.md. C-DASH-48 (R-DASH-18): the `build_page` argument is checked before any agent
runs and rides every command as one shell word. C-DASH-49 (R-DASH-19): a page refresh after every row-writing phase and
at every return, and one log line per failed refresh. C-DASH-50 (R-DASH-20): the Dashboard lint phase, its strip call,
its gate call and its order. C-DASH-51 (R-DASH-21): without `build_page` the workflow behaves byte for byte as before
(WF0, fixtures/known-bad-build-dashboard/C-DASH-51.base-workflow.js) and the eight pinned scripts stay as they were.
Every test names its claim in its name and opens its docstring with the claim id.

How it runs (claims 0.1, 0.12, 0.13):
- T = one fresh temp root per test holding R (`T/acme`), S (a copy of skills/pipeline/scripts without tests) and a work
  folder; spy files (the stub `python3` of the argv probe, the wrapper log) live in a second temp folder. Every test
  first asserts that the eight pinned scripts in S hash to pins 5 to 12.
- The workflow runs under `node` in a `vm` context with stub `agent()`, `phase()`, `log()` and `workflow()` that record
  every call in order (the house pattern of test_gate_phase_workflow.py: `export` dropped before a declaration, body
  wrapped in an async function, `Date.now` and `Math.random` disabled). One long-lived node process serves many runs,
  each in a fresh context; the scenario's answers come from this file, by label, over a pipe.
- A scenario answers every `gate:` and `truth:` call by its label; a call it cannot answer FAILS the test. The live
  checks run the prompt's last line with `sh -c` in R through the real scripts of S (the live relay stub), and the
  ledger-backed driver writes real rows with the real `ledger.py`.
- The argv probe runs the last prompt line with `sh -c` from R, `PATH` led by a stub `python3` that prints each
  argument followed by a NUL byte; a claim about a command's words compares that list, never the prompt text.
- Expected values come from the claims' words (literals in tables here), never from the workflow's own helpers (T10).

Layers, per claim: the real file (red today: the workflow ignores `build_page`), SAMPLE (a build written here from the
claims' text by patching WF0 at anchors that must each occur exactly once; green on every check, so no expectation is
one a workflow cannot meet), SAMPLE mutants (B_o: one-line faults that still parse, each of which must turn a named
check red for the reason it names) and the known-bad fixtures (B_f: static recordings in
fixtures/known-bad-build-dashboard/<claim id>.workflow.json that a verdict must FAIL for the reason named). The live
checks of C-DASH-49 (items 6 and 7) and C-DASH-50 (item 5) need `dashboard.py` and the starter page, which do not exist
yet: they fail today ("absent, red by design until the build step lands"), and their verdicts are proven on stored
observations: hand-made ones for C-DASH-49; for C-DASH-50, ones captured once from a scratch stand-in for `dashboard.py` and
the starter page (the sample build's seven live cases as controls, two seeded builds as B_f cases p and q, and case m with
the lint row's checker overwritten). No stand-in for `dashboard.py` or the starter page lives in the repo.

Stated limits: the order of a `phase()` call against a refresh is not claimed and not asserted; a `workflow()` call is
part of a recording as its name and args (the child truth loop's inputs), but its answer is a stub object, so the child
run itself is not observed; the live checks cannot run green before the build step lands.
"""
import hashlib  # noqa: F401  (pins are computed through sha256_path; kept for the fixture builders)
import itertools  # noqa: F401
import json
import os
import re
import shlex
import shutil
import subprocess
import sys
import threading

import pytest

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)
from test_gate_phase import (  # noqa: E402
    EXPORT_DECL,
    TIMEOUT,
    node_check_text,
    read_text,
    sha256_bytes,
    sha256_path,
)

PLUGIN = os.path.abspath(os.path.join(HERE, "..", "..", ".."))
FIX_BD = os.path.join(PLUGIN, "fixtures", "known-bad-build-dashboard")
WF_PATH = os.path.join(HERE, "pipeline.workflow.js")  # the checkout's workflow, read from its path (T7): no env override
WF0_PATH = os.path.join(FIX_BD, "C-DASH-51.base-workflow.js")
TEMPLATES = os.path.abspath(os.path.join(HERE, "..", "templates"))

# ---- pins: claim 51, written here as literals (T12) --------------------------------------------------------------
WF0_SHA256 = "17822cee4b3899b6015ec706fb7321c00bcb2e548122ca53b139f84a871210ef"
WF0_SIZE = 34781
WF0_OLD_SHA256 = "10febf10adf2b4d594583d3570a7de162371a4aa8a20c4cf0b53d218331e439a"  # the earlier file, no longer WF0 (claim 51)
WF0_OLD_SIZE = 23486
PINS = {  # pins 5 to 12, in the claims' order
    "ledger.py": "5bb638888434213731a6e7bfb685abe73b417d1863eca5a81d261fd230d66dcc",
    "gate_phase.py": "e086657ba8f0ec78153c706715bc7a3ab794de751f147f034a84113bb5e353d0",
    "truth_gate.py": "7e644d323346693bbe2cef88fa6a6f4edf72056f6d8bf3095da6a3ea9ec6578b",
    "pipeline_config.py": "e807eb6bf08389df997d54611c824ba8400bb6c6357da1b775533a8b3e7adc21",
    "spec_check.py": "a090a9d871b6931b0507bc7a79f6237f38d851fdfcd093dd0e20efaa3f5dd827",
    "dashboard_match.py": "16924d1593df49b4ac4fe3ba129f837dc76ffb7edf738bb8fd24ccd5c21b0396",
    "pin_pull.py": "d6149190915882e79c36c1dbcc676298bff738a2bccfa5d5d94115c4ddcd8a2f",
    "agnostic_check.py": "2ed5b030e8d1d4ac23c5e290e89afd4cfb30647a4ca3ff9e62626593b9c8e54d",
}

SAFE_RE = re.compile(r"[A-Za-z0-9_@%+=:,./-]+")  # claims 0.12: one shell word unquoted
M48 = ("pipeline: build_page must be a repo-relative path inside the repo, not under .truth, "
       "and not the spec, a design doc or the report file")
STRIP_OUT = ".truth/dashboard-lint/page-stripped.html"
SLUG = "acme"
SPEC = "docs/specs/acme-spec.md"
DESIGNS = ["docs/design/acme-design.md", "docs/design/acme-extra.md"]
REPORT_REL = f"docs/inspections/{SLUG}-spec-inspection.md"
PAGE = "docs/design/build-dashboard.html"  # P (claims 0.3)


def sh(s):
    """Claims 0.12: the quoting the truth phases use."""
    if SAFE_RE.fullmatch(s):
        return s
    return "'" + s.replace("'", "'\"'\"'") + "'"


def last_line(prompt):
    return prompt.split("\n")[-1]


# ---- the node stub runtime -----------------------------------------------------------------------------------------
HARNESS_JS = r"""
'use strict';
const fs = require('fs');
const vm = require('vm');
let buf = '';
const lines = [];
const waiters = [];
process.stdin.setEncoding('utf8');
process.stdin.on('data', (d) => {
  buf += d;
  for (;;) {
    const i = buf.indexOf('\n');
    if (i < 0) break;
    const line = buf.slice(0, i);
    buf = buf.slice(i + 1);
    if (waiters.length) waiters.shift()(line); else lines.push(line);
  }
});
process.stdin.on('end', () => process.exit(0));
const nextLine = () => new Promise((res) => { if (lines.length) res(lines.shift()); else waiters.push(res); });
const out = (s) => process.stdout.write(s + '\n');
const BOOT = `(function (host) {
  const J = JSON;
  Date.now = () => { throw new Error('Date.now is disabled in a workflow'); };
  Math.random = () => { throw new Error('Math.random is disabled in a workflow'); };
  const ask = async (msg) => {
    const r = J.parse(await host.ask(J.stringify(msg)));
    if ('throw' in r) throw new Error(r.throw);
    return 'undefined' in r ? undefined : r.answer;
  };
  globalThis.agent = (prompt, opts) => ask({ t: 'agent', prompt, opts });
  globalThis.workflow = (name, a) => ask({ t: 'workflow', name, args: a });
  globalThis.phase = (title) => { host.send(J.stringify({ t: 'phase', title })); };
  globalThis.log = (msg) => { host.send(J.stringify({ t: 'log', msg })); };
})`;
(async () => {
  for (;;) {
    const header = JSON.parse(await nextLine());
    const ctx = vm.createContext({}, { codeGeneration: { strings: false, wasm: false } });
    const host = { send: (s) => out(s), ask: (s) => { out(s); return nextLine(); } };
    vm.runInContext(BOOT, ctx)(host);
    ctx.args = vm.runInContext('(' + header.args + ')', ctx);
    let threw = null;
    let returned = null;
    let rtype = 'undefined';
    try {
      const fn = vm.runInContext(fs.readFileSync(header.file, 'utf8'), ctx, { filename: 'workflow.js' });
      const v = await fn();
      rtype = v === undefined ? 'undefined' : (v === null ? 'null' : typeof v);
      returned = v === undefined ? null : vm.runInContext('(function (v) { return JSON.stringify(v) })', ctx)(v);
    } catch (e) {
      threw = (e !== null && typeof e === 'object' && typeof e.message === 'string') ? e.message : String(e);
    }
    out(JSON.stringify({ t: 'end', threw, returned, rtype }));
  }
})().catch((e) => { process.stderr.write(String((e && e.stack) || e) + '\n'); process.exit(4); });
"""

META_JS = r"""
'use strict';
const fs = require('fs');
const vm = require('vm');
const lit = fs.readFileSync(process.argv[2], 'utf8');
const v = vm.runInNewContext('(' + lit + ')', {}, { timeout: 5000 });
process.stdout.write(JSON.stringify(v));
"""


class _Undef:
    def __repr__(self):
        return "UNDEF"


UNDEF = _Undef()  # a key that is present with the value `undefined`


def js_lit(v):
    """A JS source literal for the args object (UNDEF gives `undefined`)."""
    if v is UNDEF:
        return "undefined"
    if v is None:
        return "null"
    if v is True:
        return "true"
    if v is False:
        return "false"
    if isinstance(v, (int, float)):
        return repr(v)
    if isinstance(v, str):
        return json.dumps(v)
    if isinstance(v, (list, tuple)):
        return "[" + ",".join(js_lit(x) for x in v) + "]"
    if isinstance(v, dict):
        return "{" + ",".join(json.dumps(k) + ":" + js_lit(x) for k, x in v.items()) + "}"
    raise TypeError(f"no JS literal for {v!r}")


def wrapped_text(text):
    """The house wrapping (test_gate_phase.node_check_text): shebang dropped, `export` dropped before a declaration."""
    if text.startswith("#!"):
        text = text.split("\n", 1)[1] if "\n" in text else ""
    return "(async function () {\n" + EXPORT_DECL.sub("", text) + "\n})\n"


class Rec:
    """One recorded run: every call in order (`calls`, with `raws` the request lines node wrote), then the thrown
    message or the returned object."""

    def __init__(self, calls, raws, threw, returned, rtype):
        self.calls, self.raws, self.threw, self.returned, self.rtype = calls, raws, threw, returned, rtype
        self.ret = json.loads(returned) if returned is not None else None

    def agents(self):
        return [c for c in self.calls if c["t"] == "agent"]

    def labels(self):
        return [(c.get("opts") or {}).get("label") for c in self.agents()]

    def of(self, label):
        return [c for c in self.agents() if (c.get("opts") or {}).get("label") == label]

    def logs(self):
        return [c["msg"] for c in self.calls if c["t"] == "log"]

    def phases_called(self):
        return [c["title"] for c in self.calls if c["t"] == "phase"]

    def canon(self):
        """The recording as one text, key order kept (claim 51): agent prompts and options with schemas, phase titles,
        log texts and workflow() calls (the child's name and args) in call order, then the thrown message or the
        returned object."""
        assert len(self.raws) == len(self.calls), "a recording whose raw texts and calls do not line up"
        return "\n".join(self.raws) + "\nTHREW " + json.dumps(self.threw) + "\nRETURNED " + str(self.returned)

    def to_json(self):
        """The compact stored form (fixtures): calls with their replies, then the end."""
        return {"calls": self.calls, "threw": self.threw, "returned": self.returned}

    @staticmethod
    def from_json(d):
        calls = d["calls"]
        raws = []
        for c in calls:
            body = {k: v for k, v in c.items() if k not in ("reply", "raw")}
            raws.append(c.get("raw") or json.dumps(body, separators=(",", ":"), ensure_ascii=False))
        return Rec(calls, raws, d.get("threw"), d.get("returned"), "object" if d.get("returned") else "undefined")


A_ = lambda obj: {"answer": obj}  # noqa: E731  an agent answer
NOREPLY = {"undefined": True}  # an answer of `undefined`


def THROW(msg):  # noqa: N802  an agent call that throws
    return {"throw": msg}


class Runner:
    """One long-lived node process serving many runs, each in a fresh vm context."""

    def __init__(self, folder):
        self.folder = str(folder)
        self.harness = os.path.join(self.folder, "harness.js")
        with open(self.harness, "w", encoding="utf-8") as f:
            f.write(HARNESS_JS)
        self.meta_js = os.path.join(self.folder, "meta.js")
        with open(self.meta_js, "w", encoding="utf-8") as f:
            f.write(META_JS)
        self.proc = None
        self.cache = {}

    def _start(self):
        node = shutil.which("node")
        assert node, "node is absent from PATH: a check that cannot run FAILS (claims 0.14)"
        self.proc = subprocess.Popen([node, self.harness], stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                                     stderr=subprocess.PIPE, text=True, encoding="utf-8", bufsize=1)

    def close(self):
        if self.proc is not None:
            self.proc.kill()
            self.proc.wait()
            for s in (self.proc.stdin, self.proc.stdout, self.proc.stderr):
                try:
                    s.close()
                except OSError:
                    pass
            self.proc = None

    def file_for(self, text):
        key = sha256_bytes(text.encode("utf-8"))
        path = self.cache.get(key)
        if path is None:
            path = os.path.join(self.folder, f"wf-{key[:16]}.js")
            with open(path, "w", encoding="utf-8") as f:
                f.write(wrapped_text(text))
            self.cache[key] = path
        return path

    def run(self, text, args_src, answer):
        """Run the workflow text with the args literal; `answer(call, rec_calls)` returns the reply for an agent() or
        workflow() call (A_(obj), NOREPLY or THROW(msg)) and raises AssertionError for a call it cannot answer."""
        path = self.file_for(text)
        if self.proc is None or self.proc.poll() is not None:
            self.close()
            self._start()
        proc = self.proc
        timer = threading.Timer(TIMEOUT, proc.kill)
        timer.start()
        calls, raws = [], []
        try:
            proc.stdin.write(json.dumps({"args": args_src, "file": path}) + "\n")
            proc.stdin.flush()
            while True:
                line = proc.stdout.readline()
                if not line:
                    err = ""
                    try:
                        proc.kill()
                        err = proc.stderr.read()[-800:]
                    except (OSError, ValueError):
                        pass
                    self.close()
                    raise AssertionError(f"the node run ended with no end line (hung past {TIMEOUT} s or crashed): {err}")
                msg = json.loads(line)
                if msg["t"] == "end":
                    return Rec(calls, raws, msg["threw"], msg["returned"], msg["rtype"])
                raws.append(line.rstrip("\n"))
                calls.append(msg)
                if msg["t"] in ("agent", "workflow"):
                    try:
                        reply = answer(msg, calls)
                    except BaseException:
                        self.close()
                        raise
                    msg["reply"] = reply
                    proc.stdin.write(json.dumps(reply) + "\n")
                    proc.stdin.flush()
        finally:
            timer.cancel()

    def meta_of(self, text):
        lit = meta_literal(text)
        path = os.path.join(self.folder, f"meta-{sha256_bytes(lit.encode('utf-8'))[:16]}.txt")
        with open(path, "w", encoding="utf-8") as f:
            f.write(lit)
        node = shutil.which("node")
        assert node, "node is absent from PATH: a check that cannot run FAILS (claims 0.14)"
        p = subprocess.run([node, self.meta_js, path], capture_output=True, timeout=TIMEOUT)
        assert p.returncode == 0, f"the meta literal does not evaluate: {p.stderr.decode(errors='replace')[:300]}"
        return json.loads(p.stdout.decode("utf-8"))


def meta_literal(text):
    """The text of the object literal after `export const meta = ` (a string-aware brace match)."""
    m = re.search(r"^export const meta = ", text, re.M)
    assert m, "no `export const meta = ` line"
    i = m.end()
    assert text[i] == "{", "the meta literal does not start with {"
    depth, j, n = 0, i, len(text)
    while j < n:
        ch = text[j]
        if ch in "'\"`":
            j += 1
            while j < n and text[j] != ch:
                j += 2 if text[j] == "\\" else 1
        elif text.startswith("//", j):
            k = text.find("\n", j)
            j = n if k < 0 else k
            continue
        elif text.startswith("/*", j):
            k = text.find("*/", j)
            assert k >= 0, "unterminated comment in the meta literal"
            j = k + 2
            continue
        elif ch == "{":
            depth += 1
        elif ch == "}":
            depth -= 1
            if depth == 0:
                return text[i:j + 1]
        j += 1
    raise AssertionError("the meta literal never closes")


@pytest.fixture(scope="session")
def runner(tmp_path_factory):
    r = Runner(tmp_path_factory.mktemp("bdwf-node"))
    yield r
    r.close()


# ---- the scratch repo ------------------------------------------------------------------------------------------------
def check_pins(s_dir):
    """Every test first asserts that the eight pinned scripts in S hash to pins 5 to 12 (claims 0.1)."""
    bad = []
    for name, pin in PINS.items():
        path = os.path.join(s_dir, name)
        if not os.path.isfile(path):
            bad.append(f"{name} missing")
        elif sha256_path(path) != pin:
            bad.append(f"{name} differs from its pin")
    assert not bad, "the pinned scripts in S moved: " + "; ".join(bad)


def tree(root):
    """A sorted listing of every path under root, folders included, links not followed (the canary)."""
    out = []
    for dp, dns, fns in os.walk(root, followlinks=False):
        for n in dns + fns:
            out.append(os.path.relpath(os.path.join(dp, n), root))
    return sorted(out)


class Env:
    """T (R, S, a work folder) plus the second temp folder for spy files (claims 0.1)."""

    def __init__(self, tmp_path, spy_dir, runner, templates=False):
        self.T = os.path.realpath(str(tmp_path))
        self.spy = os.path.realpath(str(spy_dir))
        self.runner = runner
        self.R = os.path.join(self.T, "acme")
        self.S = os.path.join(self.T, "skills", "pipeline", "scripts")
        self.work = os.path.join(self.T, "work")
        assert SAFE_RE.fullmatch(self.R), f"R must be one shell word unquoted, a test that cannot build such a path FAILS: {self.R}"
        assert SAFE_RE.fullmatch(self.S), f"S must be one shell word unquoted: {self.S}"
        os.makedirs(os.path.join(self.R, "docs", "design"))
        os.makedirs(self.work)
        shutil.copytree(HERE, self.S, ignore=shutil.ignore_patterns("__pycache__", "test_*", "*.pyc", ".pytest_cache"))
        if templates:
            assert os.path.isdir(TEMPLATES), "skills/pipeline/templates is absent (red by design until the build step lands)"
            shutil.copytree(TEMPLATES, os.path.join(self.T, "skills", "pipeline", "templates"))
        check_pins(self.S)

    # -- the argv probe (claims 0.12) --
    def stub_dir(self):
        d = os.path.join(self.spy, "stub")
        if not os.path.isdir(d):
            os.makedirs(d)
            p = os.path.join(d, "python3")
            with open(p, "w", encoding="utf-8") as f:
                f.write("#!/bin/sh\nfor a in \"$@\"; do printf '%s\\000' \"$a\"; done\nexit 0\n")
            os.chmod(p, 0o755)
        return d

    def probe(self, prompt):
        """The argv probe: (the arguments the stub `python3` gets from the last line of the prompt, run with sh -c from R, None)
        or (None, why) when the shell refuses the line."""
        p = subprocess.run(["sh", "-c", last_line(prompt)], cwd=self.R, capture_output=True, timeout=TIMEOUT,
                           env={"PATH": self.stub_dir() + os.pathsep + "/usr/bin:/bin"})
        if p.returncode != 0:
            return None, f"the shell ran the last line with exit {p.returncode}: {p.stderr.decode(errors='replace')[:200]}"
        out = p.stdout
        assert out == b"" or out.endswith(b"\0"), "the stub's output does not end in NUL"
        return [a.decode("utf-8") for a in out.split(b"\0")[:-1]], None

    def argv(self, prompt):
        """The probe's arguments; a line the shell refuses FAILS the test that needs them."""
        got, why = self.probe(prompt)
        assert got is not None, f"the argv probe failed: {why}"
        return got

    def base_args(self, **over):
        a = {"repo": self.R, "slug": SLUG, "spec": SPEC, "design": list(DESIGNS), "author_model": "fable",
             "scripts_dir": self.S}
        a.update(over)
        return a

    def run(self, text, args, stub):
        return self.runner.run(text, js_lit(args), stub)


TRUTH_ARGS = {"target": "acme-target", "claims_path": "docs/specs/acme-claims.md", "test_command": "python3 -m pytest -q",
              "scripts_dir": "skills/truth-telling/scripts", "review_model": "sonnet"}
TRUTH_FULL = dict(TRUTH_ARGS, author_models=["fable", "opus"], map_path="docs/specs/acme-map.json",
                  handoff_path="docs/specs/acme-handoff.json", facts_path="docs/specs/acme-facts.json",
                  fixtures_dir="fixtures/known-bad", id_pattern="C-ACME-[0-9]+", context_paths=["docs/design/acme-design.md"],
                  constraints="no network")


@pytest.fixture
def env(tmp_path, tmp_path_factory, runner):
    return Env(tmp_path, tmp_path_factory.mktemp("spy"), runner)


@pytest.fixture
def env_tpl(tmp_path, tmp_path_factory, runner):
    return Env(tmp_path, tmp_path_factory.mktemp("spy"), runner, templates=True)


# ---- the scenario stub: answers by label (claims 0.13) ---------------------------------------------------------------
INFRA_STAGE = "infra:runner-a"
INFRA_A = {"tier": "A"}
INFRA_B = {"tier": "B", "config_path": "ci/pipeline.toml"}
CODE_A = {"handoff_path": "docs/handoff.md", "tier": "A"}
CODE_B = {"handoff_path": "docs/handoff.md", "tier": "B", "config_path": "ci/pipeline.toml", "code_paths": ["src", "lib"],
          "build_branch": "build/acme"}


class Stub:
    """Answers each agent() call by its label from the scenario's keys; a call it cannot answer FAILS.

    Keys (each with its default): spec pass|fail|void|skip - insp_resume miss|hit|exit2|void - inspector pass|fail|none -
    insp_gate pass|void - strip good|exit1|ok_false|other_out|out_missing|null - lint pass|skip|fail|exit2|void_null|
    void_stage|void_mode|void_slug|void_exit - match pass|fail|void - probe miss|void - truth_probe {phase: miss|hit|void|
    exit2} - plan ok|fail|void - child ok|throw - adopt ok|fail|void - drive {phase: pass|fail|void} - refresh a kind for
    every gate:build-page call, or a list of kinds by call order (the last one repeats) - any `*_answer` key gives the
    literal answer for that label. Refresh kinds: good|exit1|exit2|ok_false|out_missing|changed_yes|null|string|throw.
    """

    def __init__(self, slug=SLUG, page="p.html", rows_start=101, **sc):
        self.slug, self.page, self.sc = slug, page, sc
        self.rid = rows_start
        self.nrefresh = 0
        self.verdict = None
        self.seen = []

    def next_row(self):
        self.rid += 1
        return self.rid - 1

    def drv(self, stage, mode, exit=0, status="pass", skipped=False, row=True, ok=None, resume=None, error=None, **extra):
        a = {"process_exit": exit, "ok": (exit == 0) if ok is None else ok, "exit": exit, "slug": self.slug, "stage": stage,
             "mode": mode, "skipped": skipped, "status": None if skipped else status,
             "row_id": self.next_row() if row else None,
             "input_hash": f"h-{stage}", "input_stamp": f"s-{stage}"}
        if resume is not None:
            a["resume"] = resume
        if error is not None:
            a["error"] = error
        a.update(extra)
        return a

    def idrv(self, mode, exit=0, status="pass", skipped=False, row=True, kind="ci", proofs=None, **extra):
        """An infra_gate.py drive answer (the shapes the pre-build text accepts, claims 0.13)."""
        a = {"process_exit": exit, "ok": exit == 0, "exit": exit, "phase": "drive", "slug": self.slug, "stage": INFRA_STAGE,
             "mode": mode, "skipped": skipped, "status": None if skipped or status is None else status,
             "row_id": self.next_row() if row else None, "input_hash": "h-infra", "input_stamp": "s-infra",
             "tier": self.sc.get("infra_tier") or (self.sc.get("infra_arg") or {}).get("tier", "A"), "gate": "codebase", "runner": "runner-a", "kind": kind,
             "proofs": [{"name": "proof-1"}] if proofs is None else proofs}
        a.update(extra)
        return a

    def infra_answer(self, label):
        """Keys: infra pass|skip|local|probe_stop|fail|void_probe|void_drive_stage|void_drive_mode|void_drive_tier."""
        k = self.sc.get("infra", "pass")
        if label == "infra-proof:probe":
            if k == "void_probe":
                return {"process_exit": 1}
            if k == "skip":
                return self.idrv("resume-only", status=None, skipped=True, row=False)
            if k == "local":
                return self.idrv("resume-only", status=None, row=False, kind="local", proofs=[])
            if k == "probe_stop":
                return self.idrv("resume-only", exit=1, status=None, row=False)
            return self.idrv("resume-only", status=None, row=False)
        if k == "fail":
            return self.idrv("checker", exit=1, status="fail")
        if k == "void_drive_stage":
            return self.idrv("checker", stage="infra:other")
        if k == "void_drive_mode":
            return self.idrv("inspection")
        if k == "void_drive_tier":
            return self.idrv("checker", tier="C")
        return self.idrv("checker")

    def cdrv(self, mode, exit=0, status=None, skipped=False, row=False, ok=None, resume=None, **extra):
        """A codebase_gate.py answer: the phase driver's JSON plus the gate's own keys."""
        a = {"process_exit": exit, "ok": (exit == 0) if ok is None else ok, "exit": exit, "slug": self.slug, "stage": "codebase",
             "mode": mode, "skipped": skipped, "status": None if skipped else status,
             "row_id": self.next_row() if row else None, "input_hash": "h-codebase", "input_stamp": "s-codebase"}
        if resume is not None:
            a["resume"] = resume
        a.update(extra)
        return a

    def code_answer(self, label):
        """Keys: codebase hit|miss_drive|drive_fail|exit2|adopt_fail|adopt_void|void_probe|void_drive."""
        k = self.sc.get("codebase", "miss_drive")
        if label == "codebase:probe":
            if k == "void_probe":
                return None
            if k == "exit2":
                return self.cdrv("resume-only", exit=2, error="inputs_missing: docs/handoff.md")
            if k == "hit":
                return self.cdrv("resume-only", skipped=True, ok=True, resume={"skip": True}, proof_ok=True, commit_ok=True)
            return self.cdrv("resume-only", skipped=False, ok=False, resume={"skip": False})
        if label == "codebase:adopt":
            ad = {"phase": "adopt", "exit": 0, "process_exit": 0, "adopted": True}
            return {"adopt_fail": dict(ad, exit=2, process_exit=2, error="adopt_refused: x"), "adopt_void": None}.get(k, ad)
        if k == "void_drive":
            return None
        if k == "drive_fail":
            return self.cdrv("checker", exit=1, status="fail", row=True, commit="c0ffee", tree="t0ffee")
        return self.cdrv("checker", status="pass", row=True, commit="c0ffee", tree="t0ffee")

    def refresh_kind(self):
        k = self.sc.get("refresh", "good")
        if isinstance(k, (list, tuple)):
            k = k[min(self.nrefresh, len(k) - 1)]
        return k

    def refresh_answer(self, kind):
        good = {"process_exit": 0, "ok": True, "out": self.page, "changed": False}
        table = {"good": good, "exit1": {"process_exit": 1}, "exit2": {"process_exit": 2}, "ok_false": dict(good, ok=False),
                 "out_missing": {"process_exit": 0, "ok": True, "changed": False},
                 "changed_yes": dict(good, changed="yes"), "null": None, "string": "ok"}
        if kind == "throw":
            return THROW("the relay agent failed")
        return A_(table[kind])

    def __call__(self, call, calls):
        if call["t"] == "workflow":
            self.seen.append("workflow")
            if self.sc.get("child", "ok") == "throw":
                return THROW(self.sc.get("child_msg", "child failed"))
            return A_({"ok": True})
        label = (call.get("opts") or {}).get("label")
        self.seen.append(label)
        if label + "_answer" in self.sc:
            return A_(self.sc[label + "_answer"])
        sc, slug = self.sc, self.slug
        if label == "gate:build-page":
            kind = self.refresh_kind()
            self.nrefresh += 1
            return self.refresh_answer(kind)
        if label == "gate:formula-probe":
            kind = sc.get("probe", "miss")
            if kind == "miss":
                return A_({"process_exit": 2, "exit": 2, "error": "no_formulas: the spec holds none"})
            return A_({"process_exit": 0, "exit": 0})
        if label == "gate:spec":
            k = sc.get("spec", "pass")
            return A_({"pass": lambda: self.drv("spec", "checker"),
                       "fail": lambda: self.drv("spec", "checker", exit=1, status="fail"),
                       "void": lambda: {"process_exit": 1},
                       "skip": lambda: self.drv("spec", "checker", skipped=True, row=False)}[k]())
        if label == "gate:spec-inspection:resume":
            k = sc.get("insp_resume", "miss")
            return A_({"miss": lambda: self.drv("spec-inspection", "resume-only", ok=False, status=None, row=False,
                                                resume={"skip": False}),
                       "hit": lambda: self.drv("spec-inspection", "resume-only", row=False, skipped=True,
                                               resume={"skip": True}),
                       "exit2": lambda: self.drv("spec-inspection", "resume-only", exit=2, status=None, row=False,
                                                 error="inputs_missing: docs/specs/acme-spec.md"),
                       "void": lambda: None}[k]())
        if label == "inspect:spec":
            k = sc.get("inspector", "pass")
            self.verdict = None if k == "none" else k
            return A_(None if k == "none" else {"verdict": k})
        if label == "gate:spec-inspection":
            if sc.get("insp_gate", "pass") == "void":
                return A_(None)
            if self.verdict == "fail":
                return A_(self.drv("spec-inspection", "inspection", exit=1, status="fail"))
            return A_(self.drv("spec-inspection", "inspection", status="pass"))
        if label == "gate:dashboard-lint:strip":
            good = {"process_exit": 0, "ok": True, "out": STRIP_OUT}
            k = sc.get("strip", "good")
            return A_({"good": good, "exit1": dict(good, process_exit=1), "ok_false": dict(good, ok=False),
                       "other_out": dict(good, out=".truth/dashboard-lint/other.html"),
                       "out_missing": {"process_exit": 0, "ok": True}, "null": None}[k])
        if label == "gate:dashboard-lint":
            k = sc.get("lint", "pass")
            return A_({"pass": lambda: self.drv("dashboard-lint", "checker"),
                       "skip": lambda: self.drv("dashboard-lint", "checker", skipped=True, row=False),
                       "fail": lambda: self.drv("dashboard-lint", "checker", exit=1, status="fail"),
                       "exit2": lambda: self.drv("dashboard-lint", "checker", exit=2, status=None, row=False,
                                                 error="bad_page: x"),
                       "void_null": lambda: None,
                       "void_stage": lambda: self.drv("dashboard-match", "checker"),
                       "void_mode": lambda: self.drv("dashboard-lint", "inspection"),
                       "void_slug": lambda: dict(self.drv("dashboard-lint", "checker"), slug="other"),
                       "void_exit": lambda: dict(self.drv("dashboard-lint", "checker"), process_exit=1)}[k]())
        if label == "gate:dashboard-match":
            k = sc.get("match", "pass")
            return A_({"pass": lambda: self.drv("dashboard-match", "checker"),
                       "fail": lambda: self.drv("dashboard-match", "checker", exit=1, status="fail"),
                       "void": lambda: {"process_exit": 3}}[k]())
        if label in ("infra-proof:probe", "infra-proof:drive"):
            return A_(self.infra_answer(label))
        if label in ("codebase:probe", "codebase:adopt", "codebase:drive"):
            return A_(self.code_answer(label))
        m = re.fullmatch(r"truth:(claim|test|review|handoff):probe", label or "")
        if m:
            ph = m.group(1)
            k = sc.get("truth_probe", {}).get(ph, "miss")
            return A_({"miss": lambda: self.drv(ph, "resume-only", ok=False, status=None, row=False, skipped=False,
                                                resume={"skip": False}),
                       "hit": lambda: self.drv(ph, "resume-only", row=False, skipped=True, resume={"skip": True}),
                       "void": lambda: None,
                       "exit2": lambda: self.drv(ph, "resume-only", exit=2, status=None, row=False,
                                                 error="inputs_missing: x")}[k]())
        if label == "truth:plan":
            k = sc.get("plan", "ok")
            plan = {"phase": "plan", "exit": 0, "process_exit": 0, "branch": "truth/acme-claims", "head": "abc123",
                    "child_slug": "acme-t1", "claims_model": "fable"}
            return A_({"ok": plan, "fail": dict(plan, exit=2, process_exit=2, error="plan_refused: x"), "void": None}[k])
        if label == "truth:adopt":
            k = sc.get("adopt", "ok")
            ad = {"phase": "adopt", "exit": 0, "process_exit": 0, "adopted": True}
            return A_({"ok": ad, "fail": dict(ad, exit=2, process_exit=2, error="adopt_refused: x"), "void": None}[k])
        m = re.fullmatch(r"truth:(claim|test|review|handoff)", label or "")
        if m:
            ph = m.group(1)
            k = sc.get("drive", {}).get(ph, "pass")
            return A_({"pass": lambda: self.drv(ph, "checker"),
                       "fail": lambda: self.drv(ph, "checker", exit=1, status="fail"),
                       "void": lambda: None}[k]())
        raise AssertionError(f"the scenario cannot answer the call labelled {label!r} (a call it cannot answer FAILS)")


# every scenario of claim 49's scope (the 23 + the two resumed ones), each with the args it needs
SCENARIOS = {
    "all_pass": {},
    "all_pass_truth": {"truth": True},
    "all_resumed_dash_false": {"spec": "skip", "insp_resume": "hit", "lint": "skip", "dashboard": False},
    "all_resumed_dash_true_nomatch": {"spec": "skip", "insp_resume": "hit", "lint": "skip"},
    "spec_fail": {"spec": "fail"},
    "spec_void": {"spec": "void"},
    "insp_exit2": {"insp_resume": "exit2"},
    "insp_no_verdict": {"inspector": "none"},
    "insp_void_resume": {"insp_resume": "void"},
    "insp_void_gate": {"insp_gate": "void"},
    "insp_fail": {"inspector": "fail"},
    "strip_fail": {"strip": "exit1"},
    "lint_void": {"lint": "void_null"},
    "lint_fail": {"lint": "fail"},
    "match_fail": {"match": "fail"},
    "match_void": {"match": "void"},
    "truth_void_probe": {"truth": True, "truth_probe": {"claim": "void"}},
    "truth_plan_failed": {"truth": True, "plan": "fail"},
    "truth_adopt_failed": {"truth": True, "adopt": "fail"},
    "truth_child_throw": {"truth": True, "child": "throw"},
    "truth_fail_claim": {"truth": True, "drive": {"claim": "fail"}},
    "truth_fail_test": {"truth": True, "drive": {"test": "fail"}},
    "truth_fail_review": {"truth": True, "drive": {"review": "fail"}},
    "truth_fail_handoff": {"truth": True, "drive": {"handoff": "fail"}},
    # the infra and codebase phases (claim 49's scope): `infra_arg` and `codebase_arg` are the args, `infra` and `codebase` the answers
    "infra_pass": {"infra_arg": INFRA_A},
    "infra_pass_truth": {"infra_arg": INFRA_A, "truth": True},
    "infra_skip": {"infra_arg": INFRA_A, "infra": "skip"},
    "infra_local": {"infra_arg": INFRA_A, "infra": "local"},
    "infra_probe_exit1": {"infra_arg": INFRA_A, "infra": "probe_stop"},
    "infra_fail": {"infra_arg": INFRA_A, "infra": "fail"},
    "infra_void_probe": {"infra_arg": INFRA_A, "infra": "void_probe"},
    "infra_void_drive_stage": {"infra_arg": INFRA_A, "infra": "void_drive_stage"},
    "infra_void_drive_mode": {"infra_arg": INFRA_A, "infra": "void_drive_mode"},
    "infra_void_drive_tier": {"infra_arg": INFRA_A, "infra": "void_drive_tier"},
    "code_pass": {"codebase_arg": CODE_A},
    "code_pass_truth": {"codebase_arg": CODE_A, "truth": True},
    "code_hit": {"codebase_arg": CODE_A, "codebase": "hit"},
    "code_exit2": {"codebase_arg": CODE_A, "codebase": "exit2"},
    "code_void_probe": {"codebase_arg": CODE_A, "codebase": "void_probe"},
    "code_drive_fail": {"codebase_arg": CODE_A, "codebase": "drive_fail"},
    "code_void_drive": {"codebase_arg": CODE_A, "codebase": "void_drive"},
    "code_branch_hit": {"codebase_arg": CODE_B, "codebase": "hit"},
    "code_adopt_fail": {"codebase_arg": CODE_B, "codebase": "adopt_fail"},
    "code_adopt_void": {"codebase_arg": CODE_B, "codebase": "adopt_void"},
    "both_pass": {"infra_arg": INFRA_A, "codebase_arg": CODE_A},
    "both_pass_truth": {"infra_arg": INFRA_A, "codebase_arg": CODE_A, "truth": True},
    "both_pass_b": {"infra_arg": INFRA_B, "codebase_arg": CODE_B},
    "both_skip_hit_dash_false": {"infra_arg": INFRA_A, "codebase_arg": CODE_A, "infra": "skip", "codebase": "hit", "spec": "skip",
                                 "insp_resume": "hit", "lint": "skip", "dashboard": False},
    "both_skip_hit_dash_true": {"infra_arg": INFRA_A, "codebase_arg": CODE_A, "infra": "skip", "codebase": "hit", "spec": "skip",
                                "insp_resume": "hit", "lint": "skip"},
    "both_local_hit": {"infra_arg": INFRA_A, "codebase_arg": CODE_A, "infra": "local", "codebase": "hit"},
    "both_infra_fail": {"infra_arg": INFRA_A, "codebase_arg": CODE_A, "infra": "fail"},
    "both_void_infra": {"infra_arg": INFRA_A, "codebase_arg": CODE_A, "infra": "void_probe"},
    "both_code_exit2": {"infra_arg": INFRA_A, "codebase_arg": CODE_A, "codebase": "exit2"},
    "both_adopt_fail": {"infra_arg": INFRA_B, "codebase_arg": CODE_B, "codebase": "adopt_fail"},
    "both_adopt_hit_drive": {"infra_arg": INFRA_B, "codebase_arg": CODE_B, "infra": "skip", "codebase": "hit", "spec": "skip",
                             "insp_resume": "hit", "lint": "skip", "dashboard": False},
    "both_lint_fail": {"infra_arg": INFRA_A, "codebase_arg": CODE_A, "lint": "fail"},
    "both_strip_fail": {"infra_arg": INFRA_A, "codebase_arg": CODE_A, "strip": "exit1"},
    "both_match_fail": {"infra_arg": INFRA_A, "codebase_arg": CODE_A, "match": "fail"},
}


# ---- running a scenario ----------------------------------------------------------------------------------------------
def scenario_args(a, sc):
    """Put a scenario's args into `a`: `dashboard`, `truth`, `infra_arg` as `infra` and `codebase_arg` as `codebase`."""
    if "dashboard" in sc:
        a["dashboard"] = sc["dashboard"]
    if sc.get("truth"):
        a["truth"] = dict(TRUTH_ARGS)
    if sc.get("infra_arg"):
        a["infra"] = json.loads(json.dumps(sc["infra_arg"]))
    if sc.get("codebase_arg"):
        a["codebase"] = json.loads(json.dumps(sc["codebase_arg"]))
    return a


def scen_args(env, name, **over):
    """The args a scenario needs: `dashboard` and `truth` are args, every other scenario key is a stub answer."""
    sc = SCENARIOS[name]
    a = scenario_args(env.base_args(), sc)
    a.update(over)
    return a


def run_scn(env, text, name, args=None, page="p.html", **stub_over):
    """Run workflow `text` on scenario `name`: (recording, stub)."""
    sc = dict(SCENARIOS[name])
    sc.update(stub_over)
    stub = Stub(slug=SLUG, page=page, **sc)
    rec = env.run(text, args if args is not None else scen_args(env, name), stub)
    return rec, stub


def count_k(ret):
    """K: the phases entries of a returned object whose row_id is a number and no bool (claims 0.2)."""
    return sum(1 for e in ret["phases"] if isinstance(e.get("row_id"), (int, float)) and not isinstance(e.get("row_id"), bool))


# ---- SAMPLE: a build written here from the claims' text, by patching WF0 at anchors that occur exactly once -------------
LINT_DETAIL = ("the page the build refreshes is linted: a stripped copy of it, then the lint checker through the phase "
               "driver, before the dashboard match")
K5_LINE = ("for (const p of [A.spec, ...A.design]) if (namesReport(p)) throw new Error(`pipeline: ${p} names the report file "
           "the inspector writes (K-5)`)\n")
JS_HEAD = r"""// build_page (R-DASH-18): a repo-relative path checked before any agent runs; names only, collapsed as the K-5 check does
const HAS_PAGE = 'build_page' in A
const BP = A.build_page
"""
JS_CHECK = r"""if (HAS_PAGE) {
  const bpq = typeof BP === 'string' && BP.trim() !== '' && !BP.startsWith('/') ? collapse(`${A.repo}/${BP}`) : null
  const root = collapse(A.repo)
  const bnamed = [A.spec, ...A.design, REPORT].filter((p) => typeof p === 'string').map((p) => collapse(p.startsWith('/') ? p : `${A.repo}/${p}`))
  if (bpq === null || @@INSIDE@@ || @@TRUTHSEG@@ || bnamed.includes(bpq)) throw new Error('pipeline: build_page must be a repo-relative path inside the repo, not under .truth, and not the spec, a design doc or the report file')
}
"""
JS_HELPERS = r"""// R-DASH-19 / R-DASH-20: the page refresh, the strip and the lint; the page path rides every command as one shell word
const bshq = (s) => (/^[A-Za-z0-9_@%+=:,./-]+$/.test(s) ? s : `'${s.split("'").join(`'"'"'`)}'`)
const PAGEQ = HAS_PAGE ? @@PAGEQ@@ : ''
const REFRESH_SCHEMA = { type: 'object', properties: { process_exit: { type: 'integer' }, ok: { type: 'boolean' }, out: { type: 'string' }, changed: { type: 'boolean' } }, required: ['process_exit'] }
const STRIP_SCHEMA = { type: 'object', properties: { process_exit: { type: 'integer' }, ok: { type: 'boolean' }, out: { type: 'string' } }, required: ['process_exit'] }
@@PRELUDE@@const refresh = async (after) => {
@@REFRESH@@
  if (!(@@GOOD@@)) { @@BAD@@ }@@ELSE@@
}
const keepR = async (name, r) => { keep(name, r); if (@@ROWCOND@@) await refresh(name) }
"""
JS_BAD_LOG = "log(`build_page: exit ${!!r && typeof r === 'object' && Number.isInteger(r.process_exit) ? r.process_exit : 'unknown'} after ${after}`)"
JS_CMD = "python3 -I ${S}/dashboard.py --repo ${A.repo} --page ${PAGEQ}"


def refresh_js(mut):
    """The refresh statements of the sample (claim 49): one relay call whose answer is caught, or a seeded fault of it."""
    cmd = JS_CMD + (" --slug ${A.slug}" if "refresh_slug" in mut else "")
    if "refresh_relay_schema" in mut:
        call = "relay('build-page', `" + cmd + "`)"
    elif "refresh_effort" in mut:
        call = ("agent(`${RELAY}\n\n" + cmd + "`, { label: 'gate:build-page', phase: 'build-page', model: 'sonnet', effort: 'high', "
                "schema: REFRESH_SCHEMA })")
    elif "refresh_prompt" in mut:
        call = ("agent(`" + cmd + "`, { label: 'gate:build-page', phase: 'build-page', model: 'sonnet', effort: 'low', "
                "schema: REFRESH_SCHEMA })")
    else:
        call = "relay('build-page', `" + cmd + "`, '', REFRESH_SCHEMA)"
    if "no_try" in mut:
        return "  const r = await " + call
    return "  let r = null\n  try { r = await " + call + " } catch (e) { r = null }"
JS_GOOD = "!!r && typeof r === 'object' && r.process_exit === 0 && r.ok === true && typeof r.out === 'string' && typeof r.changed === 'boolean'"
JS_LINT = r"""// R-DASH-20: the Dashboard lint phase: a stripped copy of the page, then the lint checker through the phase driver
@@PHASEOUT@@@@HEAD@@
@@PHASEIN@@  const st = await relay('dashboard-lint:strip', `python3 -I ${S}/dashboard.py --repo ${A.repo} --page ${PAGEQ}@@STRIPSLUG@@ --emit-stripped`, '', STRIP_SCHEMA)
  if (@@STRIPBAD@@) @@STRIPRET@@stop('dashboard-lint', '@@STRIPERR@@')
  const lt = await relay('dashboard-lint', `python3 -I ${S}/gate_phase.py --repo ${A.repo} --slug ${A.slug} --stage dashboard-lint@@FORCE@@ --input @@LINTIN@@ @@LINTDOCS@@-- python3 -I ${S}/dashboard.py --repo ${A.repo} --page ${PAGEQ} --lint`)
  if (isVoid(lt, @@VOIDSTAGE@@, 'checker')) return stop('dashboard-lint', 'no_driver_answer')
  await keepR('dashboard-lint', lt)
@@LINTEXIT@@}

"""
DOCS_FRAGMENT = """$(for f in docs/design/*.md; do [ -f "$f" ] && printf '%s ' "--input $f"; done)"""
FRAG_NO_FILE_TEST = """$(for f in docs/design/*.md; do printf '%s ' "--input $f"; done)"""
FRAG_REVERSE = """$(for f in docs/design/[b-z]*.md docs/design/a.md; do [ -f "$f" ] && printf '%s ' "--input $f"; done)"""


def frag_of(mut):
    """The design-doc fragment of the sample's lint command, or a seeded fault of it (claim 50 cases i and j)."""
    return FRAG_NO_FILE_TEST if "frag_no_file_test" in mut else FRAG_REVERSE if "frag_reverse" in mut else DOCS_FRAGMENT


STRIP_BAD = "!st || typeof st !== 'object' || st.process_exit !== 0 || st.ok !== true || st.out !== '.truth/dashboard-lint/page-stripped.html'"
ISVOID_LINE = ("const isVoid = (r, stage, mode) => !r || typeof r !== 'object' || !('exit' in r) || r.exit !== r.process_exit || "
               "r.slug !== A.slug || r.stage !== stage || r.mode !== mode\n")
KEEPT_LINE = ("  const keepT = (ph, r) => entry(ph, { phase: ph, row_id: r.row_id === undefined ? null : r.row_id, status: r.status === "
              "undefined ? null : r.status, skipped: r.skipped === true, error: r.error === undefined ? null : r.error })\n")
STOP_LINE = ("const stop = (name, error) => { phases.push({ phase: name, row_id: null, status: null, skipped: false, error }); "
             "return done(name) }\n")
TRUTH_COMMENT = "// ---- the four truth phases (R-TRUTH-11, R-TRUTH-13)"
MATCH_COMMENT = "// 3. dashboard-match: forced past resume"
CHILD_LINE = "  for (const k of ['id_pattern', 'context_paths', 'constraints', 'author_models']) if (k in T) childArgs[k] = T[k]\n"
SAMPLE_MUTANTS = ("check_after_probe", "raw_truth_prefix", "no_slash", "unquoted", "pass_only", "no_end_on_stop", "every_phase",
                  "good_exit_only", "no_try", "phase_after_match", "only_dashboard", "force", "design_inputs", "page_input",
                  "strip_exit_only", "relay_schema_keys", "lint_phase_arg_absent", "done_key_order", "meta_index3",
                  "meta_two_entries", "meta_description", "end_always", "end_needs_row", "end_label", "no_log", "double_log",
                  "log_title", "phases_entry", "stop_on_bad", "log_after_good", "refresh_slug", "refresh_relay_schema",
                  "refresh_effort", "refresh_prompt", "no_spec_refresh", "spec_page_input", "strip_slug", "strip_error_name",
                  "strip_no_return", "void_ignores_stage", "lint_exit_ignored", "lint_always_stops", "frag_no_file_test", "frag_reverse",
                  "copy_not_input", "checker_sh", "design_first_only", "child_args_key", "check_after_infra_probe",
                  "infra_call_dropped", "codebase_entry_key", "infra_codebase_end_refresh", "done_refresh", "keep_only_refresh",
                  "lint_in_tail")


def _once(text, old, new):
    n = text.count(old)
    assert n == 1, f"the anchor occurs {n} times, not once: {old[:80]!r}"
    return text.replace(old, new)


def build_sample(base, mut=()):
    """WF0 patched into a build that meets claims 48 to 51 (the green control), or one seeded fault of it (B_o)."""
    mut = set(mut)
    assert mut <= set(SAMPLE_MUTANTS), f"unknown mutant {mut - set(SAMPLE_MUTANTS)}"
    entry = "    { title: 'Dashboard lint', detail: '" + LINT_DETAIL + "' },\n"
    if "meta_index3" in mut:
        t = _once(base, "    { title: 'Truth',", entry + "    { title: 'Truth',")
    else:
        t = _once(base, "    { title: 'Dashboard match',", (entry * 2 if "meta_two_entries" in mut else entry) + "    { title: 'Dashboard match',")
    if "meta_description" in mut:
        t = _once(t, "description: 'Product Development Pipeline: the Spec-box gates", "description: 'Product Development Pipeline, build: the Spec-box gates")
    inside = "!bpq.startsWith(root)" if "no_slash" in mut else "!bpq.startsWith(`${root}/`)"
    truthseg = ("BP.startsWith('.truth')" if "raw_truth_prefix" in mut
                else "bpq === `${root}/.truth` || bpq.startsWith(`${root}/.truth/`)")
    check = JS_CHECK.replace("@@INSIDE@@", inside).replace("@@TRUTHSEG@@", truthseg)
    if "design_first_only" in mut:  # the named-file test reads only the first design entry (claim 48, a design entry's path)
        check = _once(check, "[A.spec, ...A.design, REPORT]", "[A.spec, A.design[0], REPORT]")
    if "child_args_key" in mut:  # the child truth loop gets a build_page key with the arg absent (claim 51, case n)
        t = _once(t, CHILD_LINE, CHILD_LINE + "  childArgs.build_page = HAS_PAGE ? BP : null\n")
    if "check_after_infra_probe" in mut:  # with `infra` present the check waits for the infra probe (claim 48, case m)
        t = _once(t, K5_LINE, K5_LINE + JS_HEAD + check.replace("if (HAS_PAGE) {", "if (HAS_PAGE && !HAS_INFRA) {", 1))
        t = _once(t, "  const probe = await relayWith('infra-proof:probe', 'Infra proof', INFRA_SCHEMA, infraCmd(true))\n",
                  "  const probe = await relayWith('infra-proof:probe', 'Infra proof', INFRA_SCHEMA, infraCmd(true))\n" + check)
    elif "check_after_probe" in mut:
        t = _once(t, K5_LINE, K5_LINE + JS_HEAD)
        t = _once(t, TRUTH_COMMENT, check + "\n" + TRUTH_COMMENT)
    else:
        t = _once(t, K5_LINE, K5_LINE + JS_HEAD + check)
    t = _once(t, "const relay = (title, cmd, note = '') => agent(", "const relay = (title, cmd, note = '', schema = RELAY_SCHEMA) => agent(")
    t = _once(t, "phase: title, model: 'sonnet', effort: 'low', schema: RELAY_SCHEMA })", "phase: title, model: 'sonnet', effort: 'low', schema })")
    rowcond = ("HAS_PAGE" if "every_phase" in mut else
               "HAS_PAGE && typeof r.row_id === 'number' && r.status === 'pass'" if "pass_only" in mut else
               "HAS_PAGE && typeof r.row_id === 'number'")
    bad_log = ("" if "no_log" in mut else
               JS_BAD_LOG + "; " + JS_BAD_LOG if "double_log" in mut else
               JS_BAD_LOG.replace("after ${after}", "after ${after.charAt(0).toUpperCase()}${after.slice(1)}") if "log_title" in mut else
               JS_BAD_LOG + "; phases.push({ phase: 'build-page', row_id: null, status: null, skipped: false, error: 'refresh_failed' })"
               if "phases_entry" in mut else
               JS_BAD_LOG + "; BADHIT = true" if "stop_on_bad" in mut else JS_BAD_LOG)
    helpers = (JS_HELPERS.replace("@@PAGEQ@@", "BP" if "unquoted" in mut else "bshq(BP)")
               .replace("@@PRELUDE@@", "let BADHIT = false\n" if "stop_on_bad" in mut else "")
               .replace("@@REFRESH@@", refresh_js(mut))
               .replace("@@GOOD@@", "!!r && typeof r === 'object' && r.process_exit === 0" if "good_exit_only" in mut else JS_GOOD)
               .replace("@@BAD@@", bad_log)
               .replace("@@ELSE@@", " else { log(`build_page: exit 0 after ${after}`) }" if "log_after_good" in mut else "")
               .replace("@@ROWCOND@@", rowcond))
    t = _once(t, ISVOID_LINE, ISVOID_LINE + helpers)
    if "no_end_on_stop" in mut:
        t = _once(t, STOP_LINE, "let STOPPED = false\n" + STOP_LINE.replace("=> { phases.push", "=> { STOPPED = true; phases.push"))
    for old, new in (("{ keep('spec-inspection', q); return done('spec-inspection') }", "{ await keepR('spec-inspection', q); return done('spec-inspection') }"),
                     ("if (hit && !FORCE_INSPECTION) keep('spec-inspection', q)", "if (hit && !FORCE_INSPECTION) await keepR('spec-inspection', q)"),
                     ("keep('spec-inspection', r2)", "await keepR('spec-inspection', r2)"),
                     ("keep('dashboard-match', r3)", "await keepR('dashboard-match', r3)"),
                     ("keep('spec', r1)", "keep('spec', r1)" if "no_spec_refresh" in mut else "await keepR('spec', r1)")):
        t = _once(t, old, new)
    t = _once(t, KEEPT_LINE, KEEPT_LINE + "  const keepTR = async (ph, r) => { keepT(ph, r); if (" + rowcond + ") await refresh(ph) }\n")
    for old, new in (("      keepT(ph, r)\n      return done(ph)", "      await keepTR(ph, r)\n      return done(ph)"),
                     ("    if (h) keepT(ph, r)", "    if (h) await keepTR(ph, r)"),
                     ("    keepT(ph, r)\n    if (r.exit !== 0) return done(ph)", "    await keepTR(ph, r)\n    if (r.exit !== 0) return done(ph)")):
        t = _once(t, old, new)
    if "spec_page_input" in mut:  # the page rides the Spec box as one more input (C-DASH-50 item 4, case n)
        t = _once(t, "const inputs = [A.spec, ...A.design].map(", "const inputs = [A.spec, ...A.design, ...(HAS_PAGE ? [A.build_page] : [])].map(")
    lint = (JS_LINT.replace("@@PHASEOUT@@", "phase('Dashboard lint')\n" if "lint_phase_arg_absent" in mut else "")
            .replace("@@HEAD@@", "if (HAS_PAGE && DASHBOARD) {" if "only_dashboard" in mut else "if (HAS_PAGE) {")
            .replace("@@PHASEIN@@", "" if "lint_phase_arg_absent" in mut else "  phase('Dashboard lint')\n")
            .replace("@@STRIPBAD@@", "!st || typeof st !== 'object' || st.process_exit !== 0" if "strip_exit_only" in mut else STRIP_BAD)
            .replace("@@FORCE@@", " --force" if "force" in mut else "")
            .replace("@@LINTIN@@", "${PAGEQ}" if "page_input" in mut else "${A.spec}" if "copy_not_input" in mut
                     else ".truth/dashboard-lint/page-stripped.html")
            .replace("@@LINTDOCS@@", "${A.design.map((p) => `--input ${p}`).join(' ')} " if "design_inputs" in mut else frag_of(mut) + " ")
            .replace("@@STRIPSLUG@@", " --slug ${A.slug}" if "strip_slug" in mut else "")
            .replace("@@STRIPRET@@", "" if "strip_no_return" in mut else "return ")
            .replace("@@STRIPERR@@", "no_driver_answer" if "strip_error_name" in mut else "strip_failed")
            .replace("@@VOIDSTAGE@@", "lt && lt.stage" if "void_ignores_stage" in mut else "'dashboard-lint'")
            .replace("@@LINTEXIT@@", "" if "lint_exit_ignored" in mut else
                     "  return done('dashboard-lint')\n" if "lint_always_stops" in mut else "  if (lt.exit !== 0) return done('dashboard-lint')\n"))
    if "checker_sh" in mut:  # the checker word of the lint row becomes `sh` (claim 50, live case b)
        lint = _once(lint, "-- python3 -I ${S}/dashboard.py --repo ${A.repo} --page ${PAGEQ} --lint`",
                     "-- sh -c \"python3 -I ${S}/dashboard.py --repo ${A.repo} --page ${PAGEQ} --lint\"`")
    if "phase_after_match" in mut:
        t = _once(t, "phase('Dashboard match')\nif (!DASHBOARD) {", "phase('Dashboard match')\n" + lint + "if (!DASHBOARD) {")
    elif "lint_in_tail" not in mut:
        t = _once(t, MATCH_COMMENT, lint + MATCH_COMMENT)
    t = _once(t, "// 1. spec\nphase('Spec')\n", "const main = async () => {\n// 1. spec\nphase('Spec')\n")
    end = ("await Promise.all(PEND)" if "done_refresh" in mut else
           "await refresh('run end')" if "end_always" in mut else
           "if (HAS_PAGE && !STOPPED) await refresh('run end')" if "no_end_on_stop" in mut else
           "if (HAS_PAGE && phases.some((e) => typeof e.row_id === 'number')) await refresh('run end')" if "end_needs_row" in mut else
           "if (HAS_PAGE) await refresh('review')" if "end_label" in mut else "if (HAS_PAGE) await refresh('run end')")
    tail = "if (BADHIT && result && typeof result === 'object') result.stopped_at = 'build-page'\n" if "stop_on_bad" in mut else ""
    tailcall = "\nreturn await afterTruth(HAS_TRUTH ? await truthPhases() : done(null))\n"
    if "lint_in_tail" in mut:  # the lint phase runs after the truth, infra and codebase phases, at the very end (claim 50, cases a and t)
        late = "let result = await main()\nif (HAS_PAGE && result.stopped_at === null) { const lr = await (async () => {\n" + lint + "})(); if (lr) result = lr }\n"
    else:
        late = "const result = await main()\n"
    t = _once(t, tailcall, tailcall + "}\n" + late + end + "\n" + tail + "return result\n")
    if "keep_only_refresh" not in mut:  # the infra and codebase entries are pushed straight to phases: each numeric row_id gets a refresh (claim 49 item 9)
        t = _once(t, "  if (r.kind === 'local') log('infra-proof: runner: local, proofs: none; no row written')\n}\n",
                  "  if (r.kind === 'local') log('infra-proof: runner: local, proofs: none; no row written')\n  if (" + rowcond + ") await refresh('infra-proof')\n}\n")
        t = _once(t, "const infraEntry = (r) => {", "const infraEntry = async (r) => {")
        t = _once(t, "  phases.push(e)\n}\nconst codeStop", "  phases.push(e)\n  if (" + rowcond + ") await refresh('codebase')\n}\nconst codeStop")
        t = _once(t, "const codeEntry = (r) => {", "const codeEntry = async (r) => {")
        for old2, new2 in (("{ infraEntry(probe); return done('infra-proof') }", "{ await infraEntry(probe); return done('infra-proof') }"),
                           ("{ infraEntry(probe); return done(null) }", "{ await infraEntry(probe); return done(null) }"),
                           ("  infraEntry(drv)\n", "  await infraEntry(drv)\n"),
                           ("{ codeEntry(probe); return done('codebase') }", "{ await codeEntry(probe); return done('codebase') }"),
                           ("    codeEntry(probe)\n    return done(null)", "    await codeEntry(probe)\n    return done(null)"),
                           ("  codeEntry(drv)\n", "  await codeEntry(drv)\n")):
            t = _once(t, old2, new2)
    if "infra_call_dropped" in mut:  # with the arg absent the infra drive call is dropped (claim 51, case p)
        t = _once(t, "  const drv = await relayWith('infra-proof:drive', 'Infra proof', INFRA_SCHEMA, infraCmd(false))\n",
                  "  const drv = HAS_PAGE ? await relayWith('infra-proof:drive', 'Infra proof', INFRA_SCHEMA, infraCmd(false)) : probe\n")
    if "codebase_entry_key" in mut:  # with the arg absent the codebase entry gains a key (claim 51, case q)
        t = _once(t, "e.tree = typeof r.tree === 'string' ? r.tree : null }\n", "e.tree = typeof r.tree === 'string' ? r.tree : null }\n  if (!HAS_PAGE) e.extra = 1\n")
    if "infra_codebase_end_refresh" in mut:  # with the arg absent the codebase phase ends with a refresh call (claim 51, case r)
        t = _once(t, "\n  return done(drv.exit === 0 ? null : 'codebase')", "\n  if (!HAS_PAGE) await refresh('codebase')\n  return done(drv.exit === 0 ? null : 'codebase')")
    if "done_refresh" in mut:  # every call of `done` refreshes, so the early done(null) calls of the pre-build text refresh at no return (claim 49 cases q, s)
        t = _once(t, "const done = (stopped_at) => (HAS_TRUTH ?", "const PEND = []\nconst done = (stopped_at) => (HAS_PAGE && PEND.push(refresh('run end')), HAS_TRUTH ?")
    if "relay_schema_keys" in mut:
        t = _once(t, "resume: { type: 'object' }, error: { type: 'string' },", "resume: { type: 'object' }, error: { type: 'string' }, out: { type: 'string' }, changed: { type: 'boolean' },")
    if "done_key_order" in mut:
        t = _once(t, ": { slug: A.slug, spec: A.spec, stopped_at, phases, models })", ": { slug: A.slug, spec: A.spec, stopped_at, models, phases })")
    return t


# ---- shared helpers for the sweeps -------------------------------------------------------------------------------------
ABSENT = object()  # an args key that is left out


def apply_over(args, over):
    a = dict(args)
    for k, v in over.items():
        if v is ABSENT:
            a.pop(k, None)
        else:
            a[k] = v
    return a


@pytest.fixture(autouse=True)
def pins_guard():
    """Claims 0.1: every test first asserts that the eight pinned scripts hash to pins 5 to 12."""
    check_pins(HERE)


def checkout_text():
    return read_text(WF_PATH)


def wf0_text():
    return read_text(WF0_PATH)


def read_bytes_strict(path):
    """The bytes of a file the claims need; an absent file FAILS the test (claims 0.14)."""
    assert os.path.isfile(path), f"{path} is absent: a check that cannot run FAILS"
    with open(path, "rb") as f:
        return f.read()


# ---- C-DASH-51: verdicts (each a pure function of observations; the list it returns holds the faults) ----------------
def v51_wf0(blob):
    bad = []
    if sha256_bytes(blob) != WF0_SHA256:
        bad.append("the stored WF0 fixture does not hash to the pinned sha256")
    if len(blob) != WF0_SIZE:
        bad.append(f"the stored WF0 fixture holds {len(blob)} bytes, not {WF0_SIZE}")
    if len(blob) == WF0_OLD_SIZE or sha256_bytes(blob) == WF0_OLD_SHA256:
        bad.append(f"the stored WF0 fixture is the earlier file of {WF0_OLD_SIZE} bytes, which no longer counts as WF0")
    return bad


def v51_pins(listing):
    return [f"{n} hashes to {listing.get(n)!r}, not its pin" for n, pin in PINS.items() if listing.get(n) != pin]


WF0_TITLES = ["Spec", "Spec inspection", "Dashboard match", "Truth", "Infra proof", "Codebase"]  # claim 51: WF0's six meta entries


def v51_meta(new, old):
    bad = []
    if sorted(new) != sorted(old):
        bad.append(f"the meta keys differ: {sorted(new)} against {sorted(old)}")
    for k in ("name", "description"):
        if new.get(k) != old.get(k):
            bad.append(f"meta.{k} differs")
    np_, op_ = new.get("phases"), old.get("phases")
    if not (isinstance(np_, list) and isinstance(op_, list)):
        bad.append("meta.phases is not a list")
    else:
        if [e.get("title") for e in op_] != WF0_TITLES:
            bad.append(f"WF0's meta.phases holds the titles {[e.get('title') for e in op_]}, not the six of the claim")
        if len(np_) != 7:
            bad.append(f"meta.phases holds {len(np_)} entries, not seven")
        if not (len(np_) == len(op_) + 1 and np_[:2] == op_[:2] and np_[3:] == op_[2:]):
            bad.append("meta.phases is not WF0's list with exactly one entry inserted at index 2 "
                       f"(titles now {[e.get('title') for e in np_]})")
    return bad


def what_line(line):
    """Name one line of a canon() text: the agent call's label, the phase title, the log text, the workflow() call's
    name or the line's start."""
    m = re.search(r'"label":"([^"]*)"', line) if line.startswith('{"t":"agent"') else None
    if m:
        return f"the agent call {m.group(1)}"
    m = re.match(r'\{"t":"phase","title":"([^"]*)"', line)
    if m:
        return f"phase('{m.group(1)}')"
    m = re.match(r'\{"t":"log","msg":"([^"]*)"', line)
    if m:
        return f"the log {m.group(1)!r}"
    m = re.match(r'\{"t":"workflow","name":"([^"]*)"', line)
    if m:
        return f"the workflow('{m.group(1)}') call"
    return line[:40]


def first_diff(a, b):
    """Where two recordings part: the line (named), the character and the text around it on both sides."""
    la, lb = a.split("\n"), b.split("\n")
    for i, (x, y) in enumerate(zip(la, lb)):
        if x != y:
            k = next((j for j, (p, q) in enumerate(zip(x, y)) if p != q), min(len(x), len(y)))
            lo = max(0, k - 30)
            return (f"line {i}: {what_line(x)} against {what_line(y)}; first difference at char {k}: "
                    f"{x[lo:k + 80]!r} against {y[lo:k + 80]!r}")
    return f"one recording ends early ({len(la)} lines against {len(lb)})"


def v51_pair(new, old):
    """The recording of the checkout workflow equals WF0's as JSON text, key order kept."""
    a, b = new.canon(), old.canon()
    return [] if a == b else [f"the recordings differ: {first_diff(a, b)}"]


THROW_SITES = [  # (site, args over, literal message start) - every throw, badTruth(, badInfra( and badCode( site of WF0, named by its line in WF0's bytes (v2)
    ("l30", {"repo": ABSENT}, "pipeline: missing arg repo"),
    ("l30", {"slug": ABSENT}, "pipeline: missing arg slug"),
    ("l30", {"spec": ABSENT}, "pipeline: missing arg spec"),
    ("l30", {"design": ABSENT}, "pipeline: missing arg design"),
    ("l30", {"author_model": ABSENT}, "pipeline: missing arg author_model"),
    ("l30", {"scripts_dir": ABSENT}, "pipeline: missing arg scripts_dir"),
    ("l31", {"repo": "acme"}, "pipeline: repo must be an absolute path"),
    ("l32", {"design": []}, "pipeline: design must be a non-empty list of paths"),
    ("l33", {"slug": "-x"}, "pipeline: slug fails [A-Za-z0-9][A-Za-z0-9._-]*"),
    ("l34", {"scripts_dir": 5}, "pipeline: scripts_dir must be a path"),
    ("l35", {"dashboard": "yes"}, "pipeline: dashboard must be true or false"),
    ("l35", {"force_inspection": 1}, "pipeline: force_inspection must be true or false"),
    ("l36", {"max_age_hours": -1}, "pipeline: max_age_hours must be a finite number of hours, 0 or more"),
    ("l42", {"author_model": "   "}, "pipeline: the author model name is blank after trimming"),
    ("l43", {"inspector_model": "  "}, "pipeline: the inspector model name is blank after trimming"),
    ("l45", {"author_model": "fable", "inspector_model": "Fable "},
     "pipeline: the inspector model (Fable ) and the author model (fable) name one model; I2 needs two models"),
    ("l54", {"spec": REPORT_REL}, f"pipeline: {REPORT_REL} names the report file the inspector writes (K-5)"),
    ("t63", {"truth": 5}, "pipeline: truth: must be a plain object"),
    ("t64", {"truth": {k: v for k, v in TRUTH_ARGS.items() if k != "target"}}, "pipeline: truth: target is required: a non-blank string"),
    ("t68", {"truth": dict(TRUTH_ARGS, author_models="x")}, "pipeline: truth: author_models must be a list of non-blank strings"),
    ("t71", {"truth": dict(TRUTH_ARGS, review_model="fable")}, "pipeline: truth: review_model fable names the same model as the author model fable"),
    ("t72", {"truth": dict(TRUTH_ARGS, id_pattern=5)}, "pipeline: truth: id_pattern must be a string"),
    ("t73", {"truth": dict(TRUTH_ARGS, context_paths="x")}, "pipeline: truth: context_paths must be a list of strings"),
    ("t79", {"truth": dict(TRUTH_ARGS, claims_path="/abs/claims.md")}, "pipeline: truth: claims_path must be a repo-relative path"),
    ("t80", {"truth": dict(TRUTH_ARGS, map_path="docs/../map.json")}, "pipeline: truth: map_path holds a .. segment"),
    ("t81", {"truth": dict(TRUTH_ARGS, test_command="a\nb")}, "pipeline: truth: test_command holds a line break"),
    ("t83", {"truth": dict(TRUTH_ARGS, claims_path=SPEC)},
     "pipeline: truth: two of spec, claims_path, map_path, handoff_path and facts_path name one path"),
    ("i98", {"infra": 5}, "pipeline: infra: must be a plain object"),
    ("i99", {"infra": {"tier": "A", "bogus": 1}}, "pipeline: infra: unknown key bogus"),
    ("i100", {"infra": {"tier": "D"}}, "pipeline: infra: tier must be A, B or C"),
    ("i101", {"infra": {"tier": "A", "config_path": "/abs.toml"}}, "pipeline: infra: config_path must be a repo-relative path"),
    ("c104", {"codebase": 5}, "pipeline: codebase: must be a plain object"),
    ("c105", {"codebase": dict(CODE_A, bogus=1)}, "pipeline: codebase: unknown key bogus"),
    ("c106", {"codebase": {"tier": "A"}}, "pipeline: codebase: handoff_path must be a repo-relative path"),
    ("c107", {"codebase": dict(CODE_A, tier="D")}, "pipeline: codebase: tier must be A, B or C"),
    ("c108", {"codebase": dict(CODE_A, config_path="../c.toml")}, "pipeline: codebase: config_path must be a repo-relative path"),
    ("c109", {"codebase": dict(CODE_A, code_paths=[])}, "pipeline: codebase: code_paths must be a non-empty list of repo-relative paths"),
    ("c110", {"codebase": dict(CODE_A, build_branch="a/../b")}, "pipeline: codebase: build_branch must be a branch name"),
    ("c112", {"infra": INFRA_A, "codebase": dict(CODE_A, tier="B")}, "pipeline: codebase: tier B differs from the infra tier A"),
    ("c115", {"infra": INFRA_A, "codebase": dict(CODE_A, config_path="ci/pipeline.toml")},
     "pipeline: codebase: config_path names another file than the infra config_path"),
]
SITE_IDS = sorted({s for s, _, _ in THROW_SITES} | {"l133"})
EXTRA_SCENARIOS = {"formula_probe_throw": {"dashboard": False, "probe": "void"}}
L133_MSG = "pipeline: dashboard: false needs a spec with no formula; the formula probe did not answer no_formulas"
ALL_SCENARIOS = dict(SCENARIOS, **EXTRA_SCENARIOS)
CROSS = list(itertools.product((ABSENT, TRUTH_ARGS, TRUTH_FULL), (ABSENT, True, False), (ABSENT, False, True),
                               (ABSENT, "acme-judge"), (ABSENT, 0, 12.5)))
# the infra and codebase axes, paired so that their tiers and config paths agree; each cross row takes the next pair
IC_PAIRS = ((ABSENT, ABSENT), (INFRA_A, ABSENT), (ABSENT, CODE_A), (INFRA_A, CODE_A), (INFRA_B, ABSENT), (ABSENT, CODE_B), (INFRA_B, CODE_B))


def v51_floor(pairs):
    """At least 48 pairs that make an agent call, every scenario once, every throw site reached."""
    bad = []
    n = sum(1 for p in pairs if p["agent_calls"] > 0)
    if n < 48:
        bad.append(f"only {n} pairs make an agent call (the floor is 48)")
    n_ic = sum(1 for p in pairs if p["agent_calls"] > 0 and p.get("has_ic"))
    if n_ic < 24:
        bad.append(f"only {n_ic} pairs with infra or codebase make an agent call (the floor is 24)")
    for name in ALL_SCENARIOS:
        if not any(p["scenario"] == name for p in pairs):
            bad.append(f"the scenario {name} runs in no pair")
    for site in SITE_IDS:
        if not any(p.get("site") == site for p in pairs):
            bad.append(f"the throw site {site} is reached by no pair")
    return bad


def stub_for(name, args=None, **over):
    """The stub of scenario `name`; with the run's `args`, an infra answer carries that run's tier."""
    sc = dict(ALL_SCENARIOS[name])
    if args is not None and isinstance(args.get("infra"), dict) and "tier" in args["infra"]:
        sc["infra_arg"] = args["infra"]
    sc.update(over)
    return Stub(slug=SLUG, **sc)


def pair_args(env, name, over):
    return apply_over(scenario_args(env.base_args(), ALL_SCENARIOS[name]), over)


def sweep_pairs(env, new_text, old_text):
    """Run (scenario, args) pairs on both texts, `build_page` absent: the cross sample, every scenario with its own
    args, every throw site. Returns the pair summaries; each holds the two recordings."""
    pairs = []

    def one(name, over, site=None, expect=None):
        args = pair_args(env, name, over)
        rn = env.run(new_text, args, stub_for(name, args))
        ro = env.run(old_text, args, stub_for(name, args))
        if expect is not None:
            assert rn.threw is not None and rn.threw.startswith(expect), f"site {site}: threw {rn.threw!r}, wanted {expect!r}"
            assert ro.threw is not None and ro.threw.startswith(expect), f"site {site}: WF0 threw {ro.threw!r}, wanted {expect!r}"
        pairs.append({"scenario": name, "over": over, "site": site, "agent_calls": len(ro.agents()), "new": rn, "old": ro,
                      "has_ic": "infra" in args or "codebase" in args})

    names = list(SCENARIOS)
    for name in ALL_SCENARIOS:
        one(name, {})
    for j, (tr, da, fo, im, ma) in enumerate(CROSS):
        ia, cb = IC_PAIRS[j % len(IC_PAIRS)]
        over = {"truth": tr, "dashboard": da, "force_inspection": fo, "inspector_model": im, "max_age_hours": ma,
                "infra": ia, "codebase": cb}
        one(names[j % len(names)], over)
    for site, over, msg in THROW_SITES:
        one("all_pass", over, site=site, expect=msg)
    one("formula_probe_throw", {}, site="l133", expect=L133_MSG)
    return pairs


@pytest.fixture(scope="session")
def sweep_checkout(tmp_path_factory, runner):
    env = Env(tmp_path_factory.mktemp("sw51a"), tmp_path_factory.mktemp("sw51as"), runner)
    return sweep_pairs(env, checkout_text(), wf0_text())


@pytest.fixture(scope="session")
def sweep_sample(tmp_path_factory, runner):
    env = Env(tmp_path_factory.mktemp("sw51b"), tmp_path_factory.mktemp("sw51bs"), runner)
    return sweep_pairs(env, build_sample(wf0_text()), wf0_text())


def faults_of_sweep(pairs):
    bad = v51_floor(pairs)
    for p in pairs:
        for f in v51_pair(p["new"], p["old"]):
            bad.append(f"[{p['scenario']} {p['site'] or ''} {sorted(k for k in p['over'])}] {f}")
    return bad


# ---- C-DASH-51: the tests ----------------------------------------------------------------------------------------------
def test_c_dash_51_wf0_fixture_is_pinned():
    """C-DASH-51: the stored WF0 fixture is the pinned file (sha256 and size literals, T12); a changed fixture FAILS."""
    assert v51_wf0(read_bytes_strict(WF0_PATH)) == []


def test_c_dash_51_pinned_scripts_unchanged():
    """C-DASH-51: the eight scripts of the plugin copy hash to pins 5 to 12."""
    listing = {n: sha256_path(os.path.join(HERE, n)) for n in PINS if os.path.isfile(os.path.join(HERE, n))}
    assert v51_pins(listing) == []


def test_c_dash_51_meta_gains_exactly_one_entry_at_index_2(runner):
    """C-DASH-51 (body retired by the test author for C-STAGE-45i, claims section 5): meta (read by evaluating its literal in a
    fresh vm, never by import) keeps its keys, name and description, and its first seven phases are WF0's list with exactly one
    entry inserted at index 2; five more entries follow (the last one titled Trail), each with a non-blank title and detail, titles apart from the seven."""
    new = runner.meta_of(checkout_text())
    phases = new.get("phases")
    assert isinstance(phases, list) and len(phases) == 12, f"meta.phases holds {phases if not isinstance(phases, list) else len(phases)} entries, not twelve (seven plus five)"
    extra = phases[7:]
    assert all(isinstance(e, dict) and isinstance(e.get("title"), str) and e["title"].strip() and isinstance(e.get("detail"), str) and e["detail"].strip() for e in extra), f"an added entry has a blank or missing title or detail: {extra}"
    assert phases[-1]["title"] == "Trail", f"the last meta entry is {phases[-1].get('title')!r}, not Trail"
    titles = [e["title"] for e in phases]
    assert len(set(titles)) == len(titles), f"the twelve titles do not differ from one another: {titles}"
    assert v51_meta(dict(new, phases=phases[:7]), runner.meta_of(wf0_text())) == []


def test_c_dash_51_recordings_equal_wf0_without_build_page(sweep_checkout):
    """C-DASH-51: with build_page absent the checkout workflow and WF0 give the same recording (agent prompts and options with
    schemas, phase titles, log texts and workflow() calls with the child's name and args in call order, then the thrown
    message or the returned object), over the sample of the arg cross, every scenario and every throw site; the floor of
    the sample holds."""
    assert faults_of_sweep(sweep_checkout) == []


# ---- C-DASH-51: the sample control and the seeded variants --------------------------------------------------------------
def test_c_dash_51_control_sample_build_equals_wf0(sweep_sample, runner):
    """C-DASH-51: green control. A build written from the claims (the sample: WF0 plus build_page) gives WF0's recording for
    every pair of the sweep with build_page absent and a meta with exactly one entry at index 2, so the verdict can say yes."""
    assert faults_of_sweep(sweep_sample) == []
    assert v51_meta(runner.meta_of(build_sample(wf0_text())), runner.meta_of(wf0_text())) == []


B_O_51 = {  # seeded variant -> a text the sweep faults must hold: the line the variant changes
    "relay_schema_keys": '"changed":{"type":"boolean"}',
    "lint_phase_arg_absent": "phase('Dashboard lint') against phase('Dashboard match')",
    "done_key_order": ": RETURNED {",
    "child_args_key": "the workflow('truth-telling-loop') call",
    "infra_call_dropped": "the agent call infra-proof:drive",
    "codebase_entry_key": '"extra":1',
    "infra_codebase_end_refresh": "the agent call gate:build-page",
}


@pytest.mark.parametrize("mutant", list(B_O_51))
def test_c_dash_51_seeded_workflow_variants_fail(mutant, tmp_path, tmp_path_factory, runner):
    """C-DASH-51: B_o. A build whose RELAY_SCHEMA gains keys (case c), that calls phase('Dashboard lint') with the arg absent
    (case m), whose done() builds its keys in another order (case d) or whose child truth loop gets a build_page key with
    the arg absent (case n), that drops an infra-proof: call with the arg absent (case p), whose codebase entry gains a key
    (case q) or whose codebase phase ends with a refresh call (case r) turns the pair sweep red on the line it changes."""
    env = Env(tmp_path, tmp_path_factory.mktemp("spy"), runner)
    pairs = sweep_pairs(env, build_sample(wf0_text(), (mutant,)), wf0_text())
    faults = faults_of_sweep(pairs)
    assert faults, f"the variant {mutant} passed the sweep"
    assert any("the recordings differ" in f and B_O_51[mutant] in f for f in faults), f"{mutant}: {faults[:1]}"


@pytest.mark.parametrize("mutant", ["meta_index3", "meta_two_entries", "meta_description"])
def test_c_dash_51_seeded_meta_variants_fail(mutant, runner):
    """C-DASH-51: B_o for the meta clause (cases e, f, g): the new entry at index 3, two new entries or a changed
    description turn the meta verdict red."""
    faults = v51_meta(runner.meta_of(build_sample(wf0_text(), (mutant,))), runner.meta_of(wf0_text()))
    assert faults, f"the variant {mutant} passed the meta check"


def test_c_dash_51_seeded_script_byte_fails(tmp_path):
    """C-DASH-51: B_o (case i). A plugin copy whose gate_phase.py gains one comment byte moves off pin 6: the pin verdict and
    the per-test pin guard both turn red."""
    s_dir = os.path.join(str(tmp_path), "scripts")
    shutil.copytree(HERE, s_dir, ignore=shutil.ignore_patterns("__pycache__", "test_*", "*.pyc"))
    check_pins(s_dir)  # the copy starts on its pins
    with open(os.path.join(s_dir, "gate_phase.py"), "ab") as f:
        f.write(b"#")
    listing = {n: sha256_path(os.path.join(s_dir, n)) for n in PINS}
    assert any("gate_phase.py" in f for f in v51_pins(listing))
    with pytest.raises(AssertionError, match="gate_phase.py"):
        check_pins(s_dir)


# ---- the stored fixtures (B_f): compact recordings with placeholders <RELAY>, <R>, <S> ------------------------------------
def fixture_path(claim):
    return os.path.join(FIX_BD, f"{claim}.workflow.json")


def load_fixture(claim):
    path = fixture_path(claim)
    assert os.path.isfile(path), f"{path} is absent: a check that cannot run FAILS (claims 0.14)"
    with open(path, encoding="utf-8") as f:
        d = json.load(f)
    assert d.get("claim") == claim, f"the fixture holds claim {d.get('claim')!r}, not {claim}"
    assert isinstance(d.get("cases"), list) and d["cases"], "the fixture holds no cases"
    assert isinstance(d.get("controls"), list) and d["controls"], "the fixture holds no controls"
    return d


def expand(obj, rep):
    if isinstance(obj, str):
        for k, v in rep:
            obj = obj.replace(k, v)
        return obj
    if isinstance(obj, list):
        return [expand(x, rep) for x in obj]
    if isinstance(obj, dict):
        return {k: expand(v, rep) for k, v in obj.items()}
    return obj


def fixture_cases(claim, env=None):
    """(cases, controls, schemas) with the placeholders expanded; <R> and <S> only when an Env is given."""
    d = load_fixture(claim)
    rep = [("<RELAY>", d["relay"])]
    if env is not None:
        rep += [("<R>", env.R), ("<S>", env.S)]
    return expand(d["cases"], rep), expand(d["controls"], rep), d["schemas"]


def fixture_extra(claim, key, env=None):
    """A top-level fixture key other than cases and controls (the twins of claim 49), with the placeholders expanded."""
    d = load_fixture(claim)
    assert key in d, f"the fixture holds no {key!r}"
    rep = [("<RELAY>", d["relay"])]
    if env is not None:
        rep += [("<R>", env.R), ("<S>", env.S)]
    return expand(d[key], rep)


def rec_from_compact(rc, schemas):
    """A stored recording: calls as ["phase", t] | ["log", m] | ["workflow", name, args] | ["agent", label, prompt, reply,
    {opts?}], then the end."""
    calls = []
    for item in rc["calls"]:
        kind = item[0]
        if kind == "phase":
            calls.append({"t": "phase", "title": item[1]})
        elif kind == "log":
            calls.append({"t": "log", "msg": item[1]})
        elif kind == "workflow":
            calls.append({"t": "workflow", "name": item[1], "args": item[2]})
        elif kind == "agent":
            label, prompt, reply = item[1], item[2], item[3]
            over = item[4] if len(item) > 4 else {}
            opts = over.get("opts")
            if opts is None:
                assert label.startswith("gate:"), f"a stored {label} call needs its opts"
                sch = {"gate:build-page": "refresh", "gate:dashboard-lint:strip": "strip"}.get(label, "relay")
                opts = {"label": label, "phase": label[5:], "model": "sonnet", "effort": "low", "schema": "@" + sch}
            opts = dict(opts)
            if isinstance(opts.get("schema"), str) and opts["schema"].startswith("@"):
                opts["schema"] = json.loads(json.dumps(schemas[opts["schema"][1:]]))
            if isinstance(reply, dict) and "$throw" in reply:
                rep = {"throw": reply["$throw"]}
            elif isinstance(reply, dict) and "$undefined" in reply:
                rep = {"undefined": True}
            else:
                rep = {"answer": reply}
            calls.append({"t": "agent", "prompt": prompt, "opts": opts, "reply": rep})
        else:
            raise AssertionError(f"a stored call of kind {kind!r}")
    end = rc.get("end") or {}
    ret = end.get("returned")
    text = None if ret is None else json.dumps(ret, separators=(",", ":"), ensure_ascii=False)
    return Rec.from_json({"calls": calls, "threw": end.get("threw"), "returned": text})


CLAIMS_DOC = os.path.join(PLUGIN, "docs", "specs", "build-dashboard-claims.md")


def claim_bf_letters(claim):
    """The letters of one claim's B_f list, read from the claims doc, so a case the claim gains or drops with no matching
    fixture case FAILS; a doc that cannot be read, or a claim with no section in it, FAILS too (claims 0.14)."""
    assert os.path.isfile(CLAIMS_DOC), f"{CLAIMS_DOC} is absent: a check that cannot run FAILS (claims 0.14)"
    with open(CLAIMS_DOC, encoding="utf-8") as f:
        text = f.read()
    for sec in re.split(r"(?m)^#### (?=C-DASH-)", text)[1:]:
        if re.match(rf"{claim}\b", sec):
            start = sec.index("**B_f")
            return "".join(re.findall(r"(?m)^([a-z])\. ", sec[start:sec.index("\nB_o", start)]))
    raise AssertionError(f"{claim} has no section in the claims doc")


def check_fixture_cases(claim, cases, controls, verdict, letters):
    """Every B_f case must FAIL the verdict, for the reason it names; every control must pass; the fixture holds one case per
    letter, in order, and those letters are the claim's B_f list in the claims doc."""
    doc = claim_bf_letters(claim)
    assert letters == doc, f"the B_f list of {claim} in the claims doc has the letters {doc!r}, the test {letters!r}"
    held = "".join(c["name"].split("_")[0] for c in cases)
    assert held == letters, f"the fixture holds the case letters {held!r}, not {letters!r}"
    for c in controls:
        got = verdict(c)
        assert got == [], f"control {c['name']} fails the verdict: {got}"
    for c in cases:
        got = verdict(c)
        assert got, f"B_f case {c['name']} passed the verdict"
        assert any(c["why"] in f for f in got), f"B_f case {c['name']} failed for another reason: {got} (wanted {c['why']!r})"


# ---- C-DASH-48: the values, the verdicts, the sweeps ---------------------------------------------------------------------
LABELS3 = ("gate:build-page", "gate:dashboard-lint:strip", "gate:dashboard-lint")
REFUSED_48 = [  # (case name, value): written from the claim's Scope, T13; every verdict is a literal, T10
    ("int", 5), ("null", None), ("true", True), ("object", {}), ("array", []), ("undefined", UNDEF),
    ("empty", ""), ("blank", "   "), ("abs", "/abs/p.html"), ("up", "../p.html"), ("up_in", "a/../../p.html"),
    ("dot", "."), ("dot_slash", "./"), ("docs_dotdot", "docs/.."),
    ("truth", ".truth"), ("truth_slash", ".truth/"), ("truth_file", ".truth/p.html"), ("truth_via_dotdot", "docs/../.truth/p.html"),
    ("spec", SPEC), ("design", DESIGNS[0]), ("design_second", DESIGNS[1]), ("report", REPORT_REL),
    ("spec_respelled", "docs/./specs/../specs/acme-spec.md"), ("sibling", "../acme2/p.html"),
]
ACCEPTED_48 = [
    ("plain", "docs/design/p.html"), ("truthy", ".truthy/p.html"), ("nested_truth", "docs/.truth/p.html"),
    ("space", "docs/my page.html"), ("quote", "docs/it's.html"), ("subshell", "docs/$(touch pwned).html"),
]


def v48_refused(rec):
    bad = []
    if rec.threw != M48:
        bad.append(f"the run threw {rec.threw!r}, not the build_page message")
    if rec.calls:
        first = [f"{c['t']}:{(c.get('opts') or {}).get('label') or c.get('title') or ''}" for c in rec.calls[:3]]
        bad.append(f"{len(rec.calls)} call(s) came before the throw (agent, phase or log): {first}")
    return bad


def gate_calls(rec):
    return [c for c in rec.agents() if (c.get("opts") or {}).get("label") in LABELS3]


def v48_accepted(rec, v, probes, before, after):
    bad = []
    if rec.threw is not None:
        bad.append(f"the run threw {rec.threw!r} for a good value")
    if not rec.agents():
        bad.append("the run made no agent call")
    cmds = gate_calls(rec)
    for lab in LABELS3:
        if not any(c["opts"]["label"] == lab for c in cmds):
            bad.append(f"no {lab} call was recorded, so the quoting checks cannot run (T2)")
    if len(probes) != len(cmds):
        bad.append(f"{len(probes)} argv probes for {len(cmds)} commands")
    word = " --page " + sh(v)
    for c, argv in zip(cmds, probes):
        lab = c["opts"]["label"]
        if word not in last_line(c["prompt"]):
            bad.append(f"the last line of a {lab} prompt does not hold ` --page ` + sh(v)")
        if isinstance(argv, str):
            bad.append(f"the argv probe of a {lab} command failed: {argv}")
            continue
        i = argv.index("--page") if "--page" in argv else -1
        got = argv[i + 1] if 0 <= i < len(argv) - 1 else None
        if got != v:
            bad.append(f"the argument after --page in a {lab} probe is {got!r}, not {v!r}")
    if list(before) != list(after):
        bad.append(f"the probes changed T's listing: new paths {sorted(set(after) - set(before))}")
    return bad


IC_PREFIXES = {"infra": ("infra-proof:",), "code": ("codebase:",), "both": ("infra-proof:", "codebase:")}


def ic_calls(rec):
    """The agent calls whose label starts `infra-proof:` or `codebase:`, in call order."""
    return [c for c in rec.agents() if ((c.get("opts") or {}).get("label") or "").startswith(("infra-proof:", "codebase:"))]


def v48_ic(rec, v, probes, want):
    """Claim 48's accepted list with `infra` or `codebase` present: each wanted label prefix has a recorded call, and the argv
    words of every such prompt hold no `--page` and no word equal to v."""
    bad = []
    cs = ic_calls(rec)
    for pre in want:
        if not any(c["opts"]["label"].startswith(pre) for c in cs):
            bad.append(f"no {pre} call was recorded, so the word check cannot run (T2)")
    if len(probes) != len(cs):
        bad.append(f"{len(probes)} argv probes for {len(cs)} infra-proof or codebase commands")
    for c, argv in zip(cs, probes):
        lab = c["opts"]["label"]
        if isinstance(argv, str):
            bad.append(f"the argv probe of a {lab} command failed: {argv}")
            continue
        if "--page" in argv:
            bad.append(f"the argv words of a {lab} prompt hold the word --page")
        if v in argv:
            bad.append(f"the argv words of a {lab} prompt hold a word equal to v")
    return bad


IC_ARGS_48 = {"infra": {"infra": INFRA_A}, "code": {"codebase": CODE_A}, "both": {"infra": INFRA_A, "codebase": CODE_A}}


def dash_name(d):
    return "absent" if d is ABSENT else str(d)


def args_48(env, v, dashboard, truth, **over):
    a = env.base_args()
    a["build_page"] = v
    if dashboard is not ABSENT:
        a["dashboard"] = dashboard
    if truth:
        a["truth"] = dict(TRUTH_ARGS)
    return apply_over(a, over)


def sweep_48(env, text):
    """{case: faults} for every refused and accepted run of the claim's Scope on workflow `text`."""
    out = {}
    for name, v in REFUSED_48:
        for dash in (ABSENT, True, False):
            for truth in (False, True):
                rec = env.run(text, args_48(env, v, dash, truth), Stub(slug=SLUG, **({"truth": True} if truth else {})))
                out[f"{name}|dashboard={dash_name(dash)}|truth={truth}"] = v48_refused(rec)
    for name, v in REFUSED_48:  # the refused list again with a valid infra, a valid codebase and both (claim 48 Scope)
        for icn, ic in IC_ARGS_48.items():
            rec = env.run(text, args_48(env, v, ABSENT, False, **ic), Stub(slug=SLUG, infra_arg=INFRA_A))
            out[f"{name}|dashboard=absent|ic={icn}"] = v48_refused(rec)
    absolute = {"spec": env.R + "/" + SPEC, "design": [env.R + "/" + d for d in DESIGNS]}
    for name, v in (("spec", SPEC), ("design", DESIGNS[0]), ("design_second", DESIGNS[1]),
                    ("spec_respelled", "docs/./specs/../specs/acme-spec.md")):
        rec = env.run(text, args_48(env, v, ABSENT, False, **absolute), Stub(slug=SLUG))
        out[f"{name}|absolute_spec_and_design"] = v48_refused(rec)
    slash = args_48(env, ".truth/p.html", ABSENT, False, repo=env.R + "/")
    out["truth_file|repo_trailing_slash"] = v48_refused(env.run(text, slash, Stub(slug=SLUG)))
    cases = [(f"{n}|dashboard={dash_name(d)}", v, args_48(env, v, d, False)) for n, v in ACCEPTED_48 for d in (True, False)]
    cases.append(("plain|repo_trailing_slash", "docs/design/p.html", args_48(env, "docs/design/p.html", ABSENT, False, repo=env.R + "/")))
    for key, v, args in cases:
        rec, _ = run_scn(env, text, "all_pass", args=args, page=v)
        before = tree(env.T)
        probes = [(lambda g, why: g if g is not None else why)(*env.probe(c["prompt"])) for c in gate_calls(rec)]
        out[key] = v48_accepted(rec, v, probes, before, tree(env.T))
    for n, v in ACCEPTED_48:  # the accepted list again with each valid arg present
        for icn, ic in IC_ARGS_48.items():
            args = args_48(env, v, ABSENT, False, **ic)
            rec, _ = run_scn(env, text, {"infra": "infra_pass", "code": "code_pass", "both": "both_pass"}[icn], args=args, page=v)
            before = tree(env.T)
            probes = [(lambda g, why: g if g is not None else why)(*env.probe(c["prompt"])) for c in gate_calls(rec)]
            ic_probes = [(lambda g, why: g if g is not None else why)(*env.probe(c["prompt"])) for c in ic_calls(rec)]
            out[f"{n}|dashboard=absent|ic={icn}"] = (v48_accepted(rec, v, probes, before, tree(env.T))
                                                    + v48_ic(rec, v, ic_probes, IC_PREFIXES[icn]))
    return out


def flat(result):
    return [f"[{k}] {f}" for k, fs in result.items() for f in fs]


B_O_48 = {  # seeded variant -> the case names (prefixes) it must turn red
    "check_after_probe": ["int|dashboard=False"],
    "raw_truth_prefix": ["truth_via_dotdot", "truthy"],
    "unquoted": ["space", "subshell"],
    "no_slash": ["sibling"],
    "design_first_only": ["design_second|dashboard=absent", "design_second|absolute_spec_and_design"],
    "check_after_infra_probe": ["int|dashboard=absent|ic=infra", "int|dashboard=absent|ic=both"],
}


# ---- C-DASH-48: the tests ------------------------------------------------------------------------------------------------
def test_c_dash_48_bad_values_throw_the_one_message_before_any_call(env):
    """C-DASH-48: every refused value of the claim's Scope (with dashboard absent, true and false, truth absent and present,
    absolute spec and design, a trailing-slash repo) throws exactly the build_page message with zero agent, phase and log
    calls. Red until the build step adds the check."""
    res = sweep_48(env, checkout_text())
    names = {n for n, _ in REFUSED_48}
    refused = {k: v for k, v in res.items()
               if (k.split("|")[0] in names and "|dashboard=" in k) or k.endswith("|absolute_spec_and_design")
               or k == "truth_file|repo_trailing_slash"}
    assert flat(refused) == []


def test_c_dash_48_good_values_reach_every_command_as_one_quoted_word(env):
    """C-DASH-48: every accepted value records a refresh, a strip and a lint command whose last line holds ` --page ` + sh(v),
    whose argv probe gives exactly v after --page, and whose probes leave T's listing unchanged. Red until the build step."""
    res = sweep_48(env, checkout_text())
    accepted = {k: v for k, v in res.items() if k.split("|")[0] in {n for n, _ in ACCEPTED_48} or k == "plain|repo_trailing_slash"}
    assert flat(accepted) == []


def test_c_dash_48_control_sample_build_passes_every_case(env):
    """C-DASH-48: green control. The sample build (WF0 plus the claims' build_page) passes every refused and accepted case,
    so the verdicts can say yes."""
    assert flat(sweep_48(env, build_sample(wf0_text()))) == []


@pytest.mark.parametrize("mutant", sorted(B_O_48))
def test_c_dash_48_seeded_variants_fail(mutant, env):
    """C-DASH-48: B_o. A build that checks after the formula probe (a), tests the typed value with a raw startsWith('.truth')
    (b, c), puts the value into the commands unquoted (i, l), leaves the trailing / out of its inside test (k) or tests
    only the first design entry (the second design doc, relative and absolute) turns the sweep red on the named cases."""
    res = sweep_48(env, build_sample(wf0_text(), (mutant,)))
    red = [k for k, fs in res.items() if fs]
    for want in B_O_48[mutant]:
        assert any(k.startswith(want) for k in red), f"{mutant} did not turn red on {want}: red cases {red[:8]}"


def verdict_48_case(c, schemas):
    rec = rec_from_compact(c["rec"], schemas)
    if c["kind"] == "refused":
        return v48_refused(rec)
    bad = v48_accepted(rec, c["v"], c.get("probes", []), c["listing"]["before"], c["listing"]["after"])
    if "ic_want" in c:
        bad += v48_ic(rec, c["v"], c.get("ic_probes", []), c["ic_want"])
    return bad


def test_c_dash_48_known_bad_fixture_cases_all_fail(env):
    """C-DASH-48: B_f (fixtures/known-bad-build-dashboard/C-DASH-48.workflow.json), cases a to t: every stored recording and
    argv record fails the verdict for the reason it names, and the stored controls pass."""
    cases, controls, schemas = fixture_cases("C-DASH-48", env)
    check_fixture_cases("C-DASH-48", cases, controls, lambda c: verdict_48_case(c, schemas), "abcdefghijklmn")


# ---- C-DASH-51: the stored B_f cases -------------------------------------------------------------------------------------
def verdict_51_case(c, schemas):
    """kind pair: a stored (new, old) recording pair; meta: a (new, old) meta pair; wf0: the stored WF0 text with one byte
    changed; pins: a hash listing; floor: [scenario, agent calls, site, holds infra or codebase] summaries of a sample."""
    kind = c["kind"]
    if kind == "pair":
        return v51_pair(rec_from_compact(c["new"], schemas), rec_from_compact(c["old"], schemas))
    if kind == "meta":
        return v51_meta(c["new"], c["old"])
    if kind == "wf0":
        blob = bytearray(read_bytes_strict(WF0_PATH))
        if c.get("offset") is not None:
            blob[c["offset"]] ^= c["xor"]
        if c.get("truncate") is not None:  # a fixture of the earlier file's size: the first n bytes of the stored one
            blob = blob[:c["truncate"]]
        return v51_wf0(bytes(blob))
    if kind == "pins":
        return v51_pins(c["listing"])
    if kind == "floor":
        return v51_floor([{"scenario": p[0], "agent_calls": p[1], "site": p[2], "has_ic": bool(p[3]) if len(p) > 3 else False}
                          for p in c["pairs"]])
    raise AssertionError(f"a stored case of kind {kind!r}")


def test_c_dash_51_known_bad_fixture_cases_all_fail():
    """C-DASH-51: B_f (fixtures/known-bad-build-dashboard/C-DASH-51.workflow.json), cases a to t: every stored recording
    pair, meta pair, changed WF0, hash listing and sample fails the verdict for the reason it names, and the stored
    controls pass."""
    cases, controls, schemas = fixture_cases("C-DASH-51")
    check_fixture_cases("C-DASH-51", cases, controls, lambda c: verdict_51_case(c, schemas), "abcdefghijklmnopqrst")


def test_c_dash_51_known_bad_letters_follow_the_claims_doc(tmp_path, monkeypatch):
    """C-DASH-51, and the B_f tests of C-DASH-48 to 50, which share the guard: a B_f test's letters must be the claim's B_f
    list in the claims doc and the fixture's case letters, in order. A doc copy whose C-DASH-51 list drops case t, and a
    case list that drops case t, each FAIL the guard before any verdict runs."""
    cases, controls, schemas = fixture_cases("C-DASH-51")
    with open(CLAIMS_DOC, encoding="utf-8") as f:
        text = f.read()
    line = next(x for x in text.splitlines(keepends=True) if x.startswith("t. a sample of 48 pairs of which 23"))
    copy = tmp_path / "claims.md"
    copy.write_text(text.replace(line, "", 1), encoding="utf-8")
    monkeypatch.setattr(sys.modules[__name__], "CLAIMS_DOC", str(copy))
    with pytest.raises(AssertionError, match="claims doc has the letters 'abcdefghijklmnopqrs',"):
        check_fixture_cases("C-DASH-51", cases, controls, lambda c: verdict_51_case(c, schemas), "abcdefghijklmnopqrst")
    monkeypatch.undo()
    fewer = [c for c in cases if not c["name"].startswith("t_")]
    with pytest.raises(AssertionError, match="holds the case letters 'abcdefghijklmnopqrs',"):
        check_fixture_cases("C-DASH-51", fewer, controls, lambda c: verdict_51_case(c, schemas), "abcdefghijklmnopqrst")


# ---- C-DASH-49: the refresh (items 1 to 5 and 8 run on the stub runtime; items 6 and 7 run live, below) -----------------
BP = "gate:build-page"
BAD_KINDS = ("exit1", "exit2", "ok_false", "out_missing", "changed_yes", "null", "string", "throw")
REFRESH_KEYS = {"process_exit", "ok", "out", "changed"}
EXTRA_49 = {"spec_resumed": ("all_pass", {"spec": "skip"})}  # spec resumed, the rest pass: K is 3, a refresh after the spec would make K + 2
SWEEP_49 = list(SCENARIOS)  # the 24 scenarios of the claim's Scope
ALL_16 = ("design-signoff", "spec", "spec-inspection", "dashboard-match", "claim", "test", "review", "handoff", "build",
          "infra-proof", "codebase", "staging", "mike-test", "demo", "dashboard-lint", "trail")
GREEN_6 = ("spec", "spec-inspection", "dashboard-lint", "dashboard-match", "claim", "test")


def is_num(x):
    return isinstance(x, (int, float)) and not isinstance(x, bool)


def label_of(call):
    return (call.get("opts") or {}).get("label")


def reply_of(call):
    """(kind, value) of the reply a recorded agent call got: answer, throw or undefined."""
    r = call.get("reply")
    if isinstance(r, dict) and "throw" in r:
        return "throw", r["throw"]
    if isinstance(r, dict) and "answer" in r:
        return "answer", r["answer"]
    return "undefined", None


def refresh_good(call):
    """A refresh answer is good when it is an object whose process_exit is the number 0, ok is true, out is a string and
    changed is a bool (item 5)."""
    kind, a = reply_of(call)
    return (kind == "answer" and isinstance(a, dict) and is_num(a.get("process_exit")) and a["process_exit"] == 0
            and a.get("ok") is True and isinstance(a.get("out"), str) and isinstance(a.get("changed"), bool))


def refresh_n(call):
    """The <n> of the log text: the decimal process_exit of an integer; `unknown` for no object, no process_exit or a throw;
    None for a process_exit of any other kind (out of the claim's scope, so no scenario holds one)."""
    kind, a = reply_of(call)
    if kind != "answer" or not isinstance(a, dict) or "process_exit" not in a:
        return "unknown"
    pe = a["process_exit"]
    if is_num(pe) and float(pe).is_integer():
        return str(int(pe))
    return None


def row_of(call):
    """The numeric row_id the answer of a recorded agent call holds, else None."""
    kind, a = reply_of(call)
    rid = a.get("row_id") if kind == "answer" and isinstance(a, dict) else None
    return rid if is_num(rid) else None


def canon_minus_bp_logs(rec):
    """canon() (claim 51) without the build_page log lines: the recording (0.13, the workflow() call included) a refresh
    log is added to."""
    parts = [r for c, r in zip(rec.calls, rec.raws)
             if not (c["t"] == "log" and str(c.get("msg", "")).startswith("build_page:"))]
    return "\n".join(parts) + "\nTHREW " + json.dumps(rec.threw) + "\nRETURNED " + str(rec.returned)


def bp_where(rec):
    """[(call, p)] for each gate:build-page call in order: p is the `phase` of the K-counted phases entry whose answer the call
    follows at once (item 2), `run end` for the last agent call when it follows no entry (item 3), else None."""
    agents = rec.agents()
    ret = rec.ret if isinstance(rec.ret, dict) else {}
    after = {}
    for e in ret.get("phases") or []:
        if not isinstance(e, dict) or not is_num(e.get("row_id")):
            continue
        hits = [i for i, c in enumerate(agents) if row_of(c) == e["row_id"]]
        if len(hits) == 1 and hits[0] + 1 < len(agents) and label_of(agents[hits[0] + 1]) == BP:
            after[hits[0] + 1] = e.get("phase")
    out = []
    for i, c in enumerate(agents):
        if label_of(c) == BP:
            p = after.get(i)
            if p is None and i == len(agents) - 1:
                p = "run end"
            out.append((c, p))
    return out


def v49_schema(s):
    """Why a refresh schema fails item 1 ('' when it holds): type object, exactly the four property keys, required [process_exit]."""
    if not isinstance(s, dict):
        return "it is no object"
    bad = []
    if s.get("type") != "object":
        bad.append(f"type is {s.get('type')!r}, not 'object'")
    props = s.get("properties")
    if not isinstance(props, dict) or set(props) != REFRESH_KEYS:
        bad.append(f"properties are {sorted(props) if isinstance(props, dict) else props!r}, not {sorted(REFRESH_KEYS)}")
    if s.get("required") != ["process_exit"]:
        bad.append(f"required is {s.get('required')!r}, not ['process_exit']")
    return "; ".join(bad)


def log_matches(msg, n, p):
    """True when `msg` reads `build_page: exit <n> after <p>`. For p = `infra-proof` (the entry whose phase and ledger stage names
    differ, item 9, section 4 question 6) the claim fixes only a non-empty string after `after `, so any such text passes."""
    if p == "infra-proof":
        return re.fullmatch(rf"build_page: exit {re.escape(n)} after .+", msg, re.S) is not None
    return msg == f"build_page: exit {n} after {p}"


def v49_run(rec, twin, v, R, S, probes):
    """The faults of one run of claim 49, items 1 to 5; [] when it holds. `twin` = the same scenario with every refresh answered
    good; `probes` = one argv list (or a why string) per gate:build-page call."""
    if rec.threw is not None:
        return [f"item 5: the run threw {rec.threw!r}: a bad refresh must leave a run that returns"]
    ret = rec.ret
    if not isinstance(ret, dict) or not isinstance(ret.get("phases"), list):
        return ["item 5: the run returned no object with a phases list"]
    bad = []
    agents = rec.agents()
    bps = [c for c in agents if label_of(c) == BP]
    k = count_k(ret)
    where = bp_where(rec)
    # item 1: options, prompt and words
    spec_calls = [c for c in agents if label_of(c) == "gate:spec"]
    if bps and not spec_calls:
        bad.append("item 1: the run makes no gate:spec call, so the refresh options and words have no source")
    elif bps:
        so, sp = spec_calls[0]["opts"], spec_calls[0]["prompt"]
        relay = sp.rsplit("\n\n", 1)[0]
        want_opts = {a: b for a, b in dict(so, label=BP, phase="build-page").items() if a != "schema"}
        want_argv = ["-I", S + "/dashboard.py", "--repo", R, "--page", v]
        if len(probes) != len(bps):
            bad.append(f"item 1: {len(probes)} argv probes for {len(bps)} refresh calls")
        for j, c in enumerate(bps):
            o = c.get("opts") or {}
            got = {a: b for a, b in o.items() if a != "schema"}
            if got != want_opts:
                diff = {a: (got.get(a, "<absent>"), want_opts.get(a, "<absent>")) for a in sorted(set(got) | set(want_opts))
                        if got.get(a, "<absent>") != want_opts.get(a, "<absent>")}
                bad.append(f"item 1: refresh {j} options differ from the gate:spec options (label, phase and schema aside): {diff}")
            why = v49_schema(o.get("schema"))
            if why:
                bad.append(f"item 1: the refresh schema of refresh {j} is wrong: {why}")
            pr = c.get("prompt", "")
            if not pr.startswith(relay + "\n\n"):
                bad.append(f"item 1: refresh {j} prompt does not start with RELAY and a blank line")
            elif "\n" in pr[len(relay) + 2:]:
                bad.append(f"item 1: refresh {j} prompt holds more than RELAY, a blank line and one command line")
            if j < len(probes):
                if isinstance(probes[j], str):
                    bad.append(f"item 1: the argv probe of refresh {j} failed: {probes[j]}")
                elif probes[j] != want_argv:
                    bad.append(f"item 1: the argv of refresh {j} is {probes[j]}, not {want_argv}")
    # item 2: after each row
    for e in ret["phases"]:
        if not isinstance(e, dict) or not is_num(e.get("row_id")):
            continue
        hits = [i for i, c in enumerate(agents) if row_of(c) == e["row_id"]]
        if len(hits) != 1:
            bad.append(f"item 2: the entry {e.get('phase')!r} records row_id {e['row_id']}, which {len(hits)} agent answers hold (one is needed)")
            continue
        nxt = agents[hits[0] + 1] if hits[0] + 1 < len(agents) else None
        if nxt is None or label_of(nxt) != BP:
            bad.append(f"item 2: after the call whose answer holds row {e['row_id']} ({e.get('phase')}) the next agent call is "
                       f"{label_of(nxt) if nxt is not None else 'none'}, not {BP}")
    # item 3: at every return
    if not agents or label_of(agents[-1]) != BP:
        bad.append(f"item 3: the run's last agent call is {label_of(agents[-1]) if agents else 'none'}, not {BP}")
    # item 4: the count
    if len(bps) != k + 1:
        bad.append(f"item 4: the run makes {len(bps)} {BP} calls, K + 1 = {k + 1} (K = {k})")
    # item 5: bad refreshes and the returned object
    if any(isinstance(e, dict) and e.get("phase") == "build-page" for e in ret["phases"]):
        bad.append("item 5: a build-page entry sits in phases")
    if ret.get("stopped_at") == "build-page":
        bad.append("item 5: stopped_at is build-page")
    gap, cur = {}, None
    for c in rec.calls:
        if c["t"] == "agent":
            cur = id(c) if label_of(c) == BP else None
            if cur is not None:
                gap[cur] = []
        elif c["t"] == "log" and cur is not None:
            gap[cur].append(c["msg"])
    nbad = 0
    for j, (c, p) in enumerate(where):
        logs = [m for m in gap.get(id(c), []) if m.startswith("build_page:")]
        if refresh_good(c):
            if logs:
                bad.append(f"item 5: a good refresh ({j}) is followed by the log {logs[0]!r}")
            continue
        nbad += 1
        n = refresh_n(c)
        if n is None:
            bad.append(f"item 5: refresh {j} holds a process_exit of another kind (out of the claim's scope: no scenario holds one)")
        elif len(logs) != 1:
            bad.append(f"item 5: the bad refresh {j} is followed by {len(logs)} build_page log(s), exactly one is needed")
        elif p is not None and not log_matches(logs[0], n, p):
            bad.append(f"item 5: the log after refresh {j} reads {logs[0]!r}, not 'build_page: exit {n} after {p}'")
        elif p is None and not re.fullmatch(rf"build_page: exit {n} after \S+", logs[0]):
            bad.append(f"item 5: the log after refresh {j} reads {logs[0]!r}, not 'build_page: exit {n} after <phase>'")
    allbp = [m for m in rec.logs() if m.startswith("build_page:")]
    if len(allbp) != nbad:
        bad.append(f"item 5: {len(allbp)} build_page log line(s) in the run for {nbad} bad refresh(es)")
    a, b = canon_minus_bp_logs(rec), canon_minus_bp_logs(twin)
    if a != b:
        bad.append(f"item 5: the recording without its build_page logs differs from the all-good recording: {first_diff(a, b)}")
    return bad


def v49_absent(rec):
    """Item 8: with build_page absent the run makes no gate:build-page call."""
    n = len(rec.of(BP))
    return [f"item 8: {n} {BP} call(s) with build_page absent"] if n else []


SHAPES_49 = ("infra_pass", "infra_skip", "infra_local", "infra_fail", "infra_void_probe", "infra_void_drive_stage", "infra_void_drive_mode",
             "code_pass", "code_hit", "code_exit2", "code_adopt_fail", "code_void_drive", "code_void_probe", "code_drive_fail",
             "both_pass", "both_pass_truth", "both_skip_hit_dash_false", "both_local_hit", "both_infra_fail")  # the infra and codebase shapes of the Scope


def v49_floor(runs):
    """T2: at least 28 scenarios, K = 0, 1, 8 and 10 reached, every infra and codebase shape run, every bad kind at the first
    refresh, the end refresh and the refreshes that follow the infra-proof and the codebase entry."""
    bad = []
    names = {r["scenario"] for r in runs}
    if len(names) < 28:
        bad.append(f"only {len(names)} scenarios run (the floor is 28)")
    ks = {r["k"] for r in runs}
    for want in (0, 1, 8, 10):
        if want not in ks:
            bad.append(f"no scenario reaches K = {want}")
    for shape in SHAPES_49:
        if shape not in names:
            bad.append(f"the infra or codebase shape {shape} never runs")
    for kind in BAD_KINDS:
        for pos in ("first", "end", "infra", "codebase"):
            if not any(r.get("kind") == kind and r.get("pos") == pos for r in runs):
                bad.append(f"the bad kind {kind} never runs at the {pos} refresh")
    return bad


def v49_block6(block, slug):
    """Item 6: for A.slug spec, spec-inspection, dashboard-lint, dashboard-match, claim and test green, review red, every other
    phase grey. The block comes from read_block (claims 0.4)."""
    entries = [s for s in (block.get("slugs") or []) if isinstance(s, dict) and s.get("slug") == slug] if isinstance(block, dict) else []
    if len(entries) != 1:
        return [f"item 6: the block lists {len(entries)} entries for {slug}, one is needed"]
    ph = entries[0].get("phases")
    if not isinstance(ph, dict):
        return ["item 6: the slug entry holds no phases object"]
    bad = []
    for name in ALL_16:
        want = "green" if name in GREEN_6 else "red" if name == "review" else "grey"
        chip = ph.get(name)
        got = chip.get("color") if isinstance(chip, dict) else None
        if got != want:
            bad.append(f"item 6: {name} is {got!r} in the block, not {want!r}")
    return bad


def v49_dead(rec1, rec2):
    """Item 6, second half: the dead refresh run (every gate:build-page answered {process_exit: 1}) returns the same stopped_at and
    phases as the first run, and its log calls are the first run's plus one `build_page: exit 1 after <p>` per refresh."""
    bad = []
    if not (isinstance(rec1.ret, dict) and isinstance(rec2.ret, dict)):
        return ["item 6: a run returned no object"]
    if not rec2.of(BP):
        return [f"item 6: the dead refresh run makes no {BP} call, so nothing was answered {{process_exit: 1}}"]
    if rec1.ret.get("stopped_at") != "review":
        bad.append(f"item 6: the first run returned stopped_at {rec1.ret.get('stopped_at')!r}, not 'review'")
    if rec2.ret.get("stopped_at") != rec1.ret.get("stopped_at"):
        bad.append(f"item 6: the dead refresh run returned stopped_at {rec2.ret.get('stopped_at')!r}, the first run {rec1.ret.get('stopped_at')!r}")
    if rec2.ret.get("phases") != rec1.ret.get("phases"):
        bad.append("item 6: the dead refresh run returned other phases than the first run")
    l1, l2 = rec1.logs(), rec2.logs()
    mine = [m for m in l2 if m.startswith("build_page:")]
    rest = [m for m in l2 if not m.startswith("build_page:")]
    if rest != l1:
        bad.append(f"item 6: the other log calls of the dead refresh run {rest} differ from the first run's {l1}")
    want = []
    for c, p in bp_where(rec2):
        want.append(f"build_page: exit 1 after {p}" if p is not None else None)
    if None not in want and len(mine) == len(want) and all(log_matches(m, "1", p) for m, (_, p) in zip(mine, bp_where(rec2))):
        want = mine
    if None in want or mine != want:
        bad.append(f"item 6: the dead refresh run logs {mine}, one `build_page: exit 1 after <p>` per refresh wants {want}")
    return bad


def v49_counts7(rec, n, block, slug):
    """Item 7: exactly n gate:build-page calls; with a block given, it lists A.slug."""
    bad = []
    got = len(rec.of(BP))
    if got != n:
        bad.append(f"item 7: {got} {BP} call(s), exactly {n} wanted")
    if block is not None:
        if not isinstance(block, dict) or not any(isinstance(s, dict) and s.get("slug") == slug for s in (block.get("slugs") or [])):
            bad.append(f"item 7: the block on disk does not list {slug}")
    return bad


# ---- the block helpers (claims 0.4), coded here from the claim's text ---------------------------------------------------
BEGIN = b"<!-- build-dashboard:data:begin -->"
END = b"<!-- build-dashboard:data:end -->"
W_HEAD = b'\n<script type="application/json" id="build-data">'
W_TAIL = b"</script>\n"


def region(b):
    """The bytes strictly between the one BEGIN and the one END; a page with another count or order FAILS the test."""
    assert b.count(BEGIN) == 1, f"the page holds {b.count(BEGIN)} BEGIN markers, one is needed"
    assert b.count(END) == 1, f"the page holds {b.count(END)} END markers, one is needed"
    i, j = b.index(BEGIN) + len(BEGIN), b.index(END)
    assert b.index(BEGIN) < j, "BEGIN does not come before END"
    return b[i:j]


def strip(b):
    """b with its region replaced by a line feed."""
    region(b)
    i, j = b.index(BEGIN) + len(BEGIN), b.index(END)
    return b[:i] + b"\n" + b[j:]


def W(block):
    """The region a data block `block` (bytes) makes."""
    return W_HEAD + block + W_TAIL


def E(obj):
    """The block text of an object: sorted keys, no whitespace, ASCII only, and < > & written as escapes (R-DASH-10)."""
    s = json.dumps(obj, sort_keys=True, separators=(",", ":"), ensure_ascii=True)
    return s.replace("<", "\\u003c").replace(">", "\\u003e").replace("&", "\\u0026")


def read_block(b):
    """The parsed data block of a page: one BEGIN, one END, BEGIN first, region == W(block) for a block with no `<`; else the test FAILS."""
    r = region(b)
    assert r.startswith(W_HEAD) and r.endswith(W_TAIL), "the region between the markers is not W(block)"
    block = r[len(W_HEAD):len(r) - len(W_TAIL)]
    assert b"<" not in block, "the block holds a raw <"
    assert r == W(block), "the region is not W(block)"
    return json.loads(block.decode("utf-8"))


def mk_chip(color):
    state = {"green": "passed", "amber": "stale", "red": "failed", "grey": "not run"}[color]
    return {"color": color, "state": state, "reason": None, "text": state}


def mk_block(colors, slug=SLUG):
    """A hand-made data block: `colors` maps phase names to colors (missing = grey)."""
    return {"schema": "truth-build-dashboard/1", "ledger_time": "2026-01-01T00:00:00Z", "phases": list(ALL_16),
            "slugs": [{"slug": slug, "phases": {n: mk_chip(colors.get(n, "grey")) for n in ALL_16},
                       "rings": {"0": "grey", "1": "grey", "2": "grey", "3": "grey"}}],
            "combined": {"phases": {n: colors.get(n, "grey") for n in ALL_16}, "rings": {"0": "grey", "1": "grey", "2": "grey", "3": "grey"},
                         "elements": {}}, "other_rows": []}


def mk_page(block_obj):
    return b"<!doctype html>\n<title>acme</title>\n<p>before</p>\n" + BEGIN + W(E(block_obj).encode("ascii")) + END + b"\n<p>after</p>\n"


GOOD_COLORS_6 = dict({n: "green" for n in GREEN_6}, review="red")


# ---- the sweeps -----------------------------------------------------------------------------------------------------------
def run49(env, text, name, kinds="good"):
    """One run of scenario `name` (a SCENARIOS key or an EXTRA_49 key) with build_page = PAGE and the refresh answers `kinds`."""
    base, over = EXTRA_49.get(name, (name, {}))
    args = scen_args(env, base, build_page=PAGE)
    rec, _ = run_scn(env, text, base, args=args, page=PAGE, refresh=kinds, **over)
    return rec


def probes_of(env, rec, cache):
    out = []
    for c in rec.of(BP):
        key = last_line(c["prompt"])
        if key not in cache:
            got, why = env.probe(c["prompt"])
            cache[key] = got if got is not None else why
        out.append(cache[key])
    return out


def case49(env, text, name, kinds, cache, goods):
    """(summary, faults) of scenario `name` answered with the refresh kinds `kinds` ('good', a kind or a list by call order, the last
    repeating); `goods` caches each scenario's all-good run, the twin."""
    if name not in goods:
        goods[name] = run49(env, text, name, "good")
    twin = goods[name]
    rec = twin if kinds == "good" else run49(env, text, name, kinds)
    faults = v49_run(rec, twin, PAGE, env.R, env.S, probes_of(env, rec, cache))
    ok = isinstance(rec.ret, dict) and isinstance(rec.ret.get("phases"), list)
    summary = {"case": f"{name}|{kinds if isinstance(kinds, str) else ','.join(kinds)}", "scenario": name,
               "k": count_k(rec.ret) if ok else None}
    return summary, faults


def sweep_49(env, text):
    """[(summary, faults)]: every scenario of the Scope all good, every scenario with every refresh {process_exit: 1}, and each bad
    kind at the first and at the end refresh of all-pass."""
    cache, goods, out = {}, {}, []

    def add(name, kinds, kind=None, pos=None):
        s, f = case49(env, text, name, kinds, cache, goods)
        s.update(kind=kind, pos=pos)
        out.append((s, f))

    for name in SWEEP_49:
        add(name, "good")
    for name in SWEEP_49:
        add(name, "exit1")
    for kind in BAD_KINDS:
        add("all_pass", [kind, "good"], kind, "first")
        add("all_pass", ["good"] * 4 + [kind], kind, "end")
        add("both_pass", ["good"] * 4 + [kind, "good"], kind, "infra")  # the refresh that follows the infra-proof entry
        add("both_pass", ["good"] * 5 + [kind, "good"], kind, "codebase")  # the refresh that follows the codebase entry
    return out


def targeted_49(env, text, targets):
    cache, goods = {}, {}
    return [case49(env, text, name, kinds, cache, goods) for name, kinds in targets]


def faults_49(out):
    """The run faults first (they name what the workflow does wrong), the floor faults last (they name what the sweep missed)."""
    bad = []
    for s, fs in out:
        bad += [f"[{s['case']}] {f}" for f in fs]
    return bad + v49_floor([s for s, _ in out])


def brief(faults, n=6):
    """A short failure message: the first n faults and the count of the rest."""
    more = f" ... and {len(faults) - n} more" if len(faults) > n else ""
    return f"{len(faults)} fault(s): " + " | ".join(faults[:n]) + more


def sweep_absent(env, text):
    """[(scenario, faults, agent calls)] with build_page absent: the Scope's scenarios and the formula-probe throw."""
    out = []
    for name in ALL_SCENARIOS:
        rec = env.run(text, pair_args(env, name, {}), stub_for(name))
        out.append((name, v49_absent(rec), len(rec.agents())))
    return out


def faults_absent(out):
    bad = [f"[{n}] {f}" for n, fs, _ in out for f in fs]
    n_calls = sum(1 for *_, n in out if n > 0)
    if n_calls < 20:
        bad.append(f"only {n_calls} scenarios make an agent call (the floor is 20)")
    return bad


@pytest.fixture(scope="session")
def sweep49_checkout(tmp_path_factory, runner):
    env = Env(tmp_path_factory.mktemp("sw49a"), tmp_path_factory.mktemp("sw49as"), runner)
    return sweep_49(env, checkout_text())


@pytest.fixture(scope="session")
def sweep49_sample(tmp_path_factory, runner):
    env = Env(tmp_path_factory.mktemp("sw49b"), tmp_path_factory.mktemp("sw49bs"), runner)
    return sweep_49(env, build_sample(wf0_text()))


B_O_49 = {  # seeded variant -> (the runs it must turn red on, a stable part of the fault text)
    "pass_only": ([("spec_fail", "good")], "item 4:"),
    "no_end_on_stop": ([("insp_void_gate", "good"), ("spec_void", "good")], "item 3:"),
    "every_phase": ([("spec_resumed", "good")], "item 4:"),
    "good_exit_only": ([("all_pass", ["changed_yes", "good"])], "followed by 0 build_page log(s)"),
    "no_try": ([("all_pass", ["throw", "good"])], "the run threw"),
    "no_spec_refresh": ([("all_pass", "good")], "item 2:"),
    "no_log": ([("all_pass", ["exit1", "good"])], "followed by 0 build_page log(s)"),
    "double_log": ([("all_pass", ["exit1", "good"])], "followed by 2 build_page log(s)"),
    "log_title": ([("all_pass", ["exit1", "good"])], "reads 'build_page: exit 1 after Spec'"),
    "phases_entry": ([("all_pass", ["exit1", "good"])], "item 5: a build-page entry sits in phases"),
    "stop_on_bad": ([("all_pass", ["exit1", "good"])], "item 5: stopped_at is build-page"),
    "log_after_good": ([("all_pass", "good")], "item 5: a good refresh"),
    "end_label": ([("truth_fail_review", ["good"] * 7 + ["exit1"])], "reads 'build_page: exit 1 after review'"),
    "end_needs_row": ([("all_resumed_dash_false", "good")], "item 4:"),
    "refresh_slug": ([("all_pass", "good")], "item 1: the argv of refresh"),
    "refresh_relay_schema": ([("all_pass", "good")], "item 1: the refresh schema"),
    "refresh_effort": ([("all_pass", "good")], "options differ from the gate:spec options"),
    "refresh_prompt": ([("all_pass", "good")], "prompt does not start with RELAY"),
    "done_refresh": ([("both_pass", "good"), ("infra_local", "good")], "item 4:"),
    "keep_only_refresh": ([("both_pass", "good"), ("infra_pass", "good")], "item 2:"),
}


# ---- C-DASH-49: the stub-runtime tests ----------------------------------------------------------------------------------
def test_c_dash_49_checkout_refreshes_after_each_row_and_at_every_return(sweep49_checkout):
    """C-DASH-49: items 1 to 5. With build_page given, the checkout workflow makes a gate:build-page call after each phases entry that
    holds a numeric row_id and one at every return (exactly K + 1), with the options, prompt, words and log lines of the claim,
    over the 24 scenarios of the Scope, every scenario answered {process_exit: 1}, and each bad kind at the first and at the end
    refresh. Red until the build step adds the refresh."""
    faults = faults_49(sweep49_checkout)
    assert not faults, brief(faults)


def test_c_dash_49_control_sample_build_passes_every_run(sweep49_sample):
    """C-DASH-49: green control. The sample build (WF0 plus the claims' build_page) passes every run of the sweep, floor included,
    so the verdict can say yes."""
    faults = faults_49(sweep49_sample)
    assert not faults, brief(faults)


@pytest.mark.parametrize("mutant", sorted(B_O_49))
def test_c_dash_49_seeded_variants_fail(mutant, env):
    """C-DASH-49: B_o. A build that refreshes only after passing rows (pass_only, case a), refreshes in done but not in stop
    (no_end_on_stop, b), refreshes after every phase (every_phase, c), tests only process_exit (good_exit_only, n) or has
    no try around the refresh (no_try, k), and the further faults of cases d to m, turn the named runs red, for the named reason."""
    targets, why = B_O_49[mutant]
    out = targeted_49(env, build_sample(wf0_text(), (mutant,)), targets)
    for s, fs in out:
        assert fs, f"the variant {mutant} passed the run {s['case']}"
    assert any(why in f for _, fs in out for f in fs), f"the variant {mutant} failed for another reason than {why!r}: {out[0][1]}"


def test_c_dash_49_absent_build_page_makes_no_refresh(env):
    """C-DASH-49: item 8. With build_page absent the checkout workflow makes no gate:build-page call, for every scenario of the Scope
    and the formula-probe throw. Green today: WF0 has no refresh; it stays green only while a build keeps build_page opt-in."""
    assert faults_absent(sweep_absent(env, checkout_text())) == []


def test_c_dash_49_absent_control_and_seeded_variant(env):
    """C-DASH-49: item 8, B_o. The sample build makes no refresh with build_page absent; a build that refreshes once at every
    return, the arg given or not (end_always), turns the sweep red."""
    assert faults_absent(sweep_absent(env, build_sample(wf0_text()))) == []
    red = faults_absent(sweep_absent(env, build_sample(wf0_text(), ("end_always",))))
    assert red and any("item 8:" in f for f in red)


def verdict_49_case(c, env, schemas, twins):
    """kind run: a stored (recording, the all-good twin, one argv probe per refresh call) triple through v49_run; kind block: a
    stored page whose data block item 6 reads back with read_block (claims 0.4)."""
    if c["kind"] == "block":
        return v49_block6(read_block(c["page"].encode("utf-8")), SLUG)
    rec = rec_from_compact(c["rec"], schemas)
    twin = rec_from_compact(twins[c["twin"]], schemas)
    return v49_run(rec, twin, c["v"], env.R, env.S, c["probes"])


def test_c_dash_49_known_bad_fixture_cases_all_fail(env):
    """C-DASH-49: B_f (fixtures/known-bad-build-dashboard/C-DASH-49.workflow.json), cases a to w: every stored recording and
    block fails the verdict for the reason it names, and the stored controls pass."""
    cases, controls, schemas = fixture_cases("C-DASH-49", env)
    twins = fixture_extra("C-DASH-49", "twins", env)
    check_fixture_cases("C-DASH-49", cases, controls, lambda c: verdict_49_case(c, env, schemas, twins), "abcdefghijklmnopqrstuvw")


# ---- the live driver (claims 0.2, 0.13): the real scripts of S, real rows from the real ledger.py -----------------------
STRIP_LABEL = "gate:dashboard-lint:strip"
LINT_LABEL = "gate:dashboard-lint"
RELAY_LIVE = (BP, STRIP_LABEL, LINT_LABEL)  # the labels the live relay stub answers (claims 0.13)
DB_FREE = (BP, STRIP_LABEL)  # dashboard.py never opens the db (R-DASH-03): these relays run with `.truth/ledger.db` deleted
ABSENT_MSG = "dashboard.py is absent from S (red by design until the build step lands)"
CLAIMS_REL = "docs/specs/acme-claims.md"
TESTS_REL = "tests/test_acme.py"
LIVE_ROWS = {  # stage -> (checker, the paths its row hashes, model): a row the ledger-backed driver writes for a phase
    "spec": ("spec_check.py", [SPEC, *DESIGNS], None),
    "spec-inspection": ("inspection", [SPEC, REPORT_REL], "sonnet"),
    "dashboard-match": ("dashboard_match.py", [SPEC, *DESIGNS], None),
    "claim": ("claims_check.py", [CLAIMS_REL], None),
    "test": ("pytest", [CLAIMS_REL, TESTS_REL], None),
    "review": ("review", [CLAIMS_REL, TESTS_REL], None),
    "handoff": ("handoff", [CLAIMS_REL, TESTS_REL], None),
}


def clean_env(path_head=None):
    """The environment of every child the live checks start: PATH only (claims 0.1)."""
    base = "/usr/bin:/bin"
    return {"PATH": (path_head + os.pathsep + base) if path_head else base}


def py_wrapper(env, log=False):
    """(folder, log path): a folder whose `python3` runs the real interpreter, first appending one record per call (the word CALL,
    then each argument, each followed by a NUL byte) to the log file when `log` is true."""
    d = os.path.join(env.spy, "py-log" if log else "py-plain")
    lg = os.path.join(env.spy, "py-calls.log")
    if not os.path.isdir(d):
        os.makedirs(d)
        body = "#!/bin/sh\n"
        if log:
            body += "{ printf 'CALL\\000'; for a in \"$@\"; do printf '%s\\000' \"$a\"; done; } >> " + shlex.quote(lg) + "\n"
        body += "exec " + shlex.quote(sys.executable) + " \"$@\"\n"
        p = os.path.join(d, "python3")
        with open(p, "w", encoding="utf-8") as f:
            f.write(body)
        os.chmod(p, 0o755)
    return d, lg


def wrapper_calls(lg):
    """[[argument, ...]]: one list per `python3` call the wrapper logged, in order; [] when none ran."""
    if not os.path.isfile(lg):
        return []
    with open(lg, "rb") as f:
        toks = f.read().split(b"\0")
    if toks and toks[-1] == b"":
        toks = toks[:-1]
    out = []
    for t in toks:
        s = t.decode("utf-8")
        if s == "CALL":
            out.append([])
        else:
            out[-1].append(s)
    return out


def run_child(env, argv, path_head=None):
    """A child of a live check: from the work folder, env PATH only, stdin closed, 60 s (claims 0.1); a timeout FAILS the test."""
    return subprocess.run(argv, cwd=env.work, capture_output=True, timeout=TIMEOUT, stdin=subprocess.DEVNULL, env=clean_env(path_head))


def ledger(env, *argv, ok=(0,)):
    """`ledger.py --repo R <argv>` from S's copy of the real script; an exit outside `ok` FAILS the test."""
    p = run_child(env, [sys.executable, "-I", os.path.join(env.S, "ledger.py"), "--repo", env.R, *argv])
    assert p.returncode in ok, f"ledger.py {' '.join(argv[:3])} exited {p.returncode}: {p.stderr.decode(errors='replace')[:300]}"
    return p


def write_row(env, stage, status="pass"):
    """One real row of A.slug for `stage` through the real ledger.py CLI (inputs, checker and model as LIVE_ROWS says); the row it printed."""
    checker, ins, model = LIVE_ROWS[stage]
    argv = ["--slug", SLUG, "gate", "--stage", stage, "--checker", checker, "--status", status]
    for i in ins:
        argv += ["--input", i]
    if model:
        argv += ["--model", model]
    p = ledger(env, *argv, ok=(0, 1))
    row = json.loads(p.stdout.decode("utf-8"))
    assert isinstance(row, dict) and isinstance(row.get("id"), int), f"ledger.py gate printed no row with an id: {p.stdout[:200]!r}"
    return row


def read_rows(env):
    """Every row of the jsonl ledger of R in order (the replay source, claims 0.2); [] when none."""
    p = os.path.join(env.R, ".truth", "ledger.jsonl")
    if not os.path.isfile(p):
        return []
    with open(p, encoding="utf-8") as f:
        return [json.loads(line) for line in f if line.strip()]


def read_page(env, rel=PAGE):
    with open(os.path.join(env.R, rel), "rb") as f:
        return f.read()


def page_block(env):
    """(block, why): the data block of the page on disk, read back as claims 0.4 says, or (None, the reason it cannot be read back)."""
    try:
        return read_block(read_page(env)), None
    except AssertionError as e:
        return None, str(e)


def relay_answer(env, prompt, db_free, pydir):
    """The live relay stub (claims 0.13): the last line of the prompt run with `sh -c` in R through the real python3 and the real
    scripts of S; the answer is the JSON object its stdout holds with `process_exit` (the exit code) added, `{process_exit}` alone
    when stdout holds no JSON object (empty, not JSON, or JSON of another type). With `db_free`, `.truth/ledger.db` is deleted
    first and rebuilt from the jsonl after (claims 0.2: the run finds no db)."""
    db = os.path.join(env.R, ".truth", "ledger.db")
    if db_free and os.path.exists(db):
        os.remove(db)
    p = subprocess.run(["sh", "-c", last_line(prompt)], cwd=env.R, capture_output=True, timeout=TIMEOUT, stdin=subprocess.DEVNULL,
                       env=clean_env(pydir))
    if db_free:
        ledger(env, "rebuild")
    try:
        obj = json.loads(p.stdout.decode("utf-8"))
    except ValueError:
        obj = None
    ans = dict(obj) if isinstance(obj, dict) else {}
    ans["process_exit"] = p.returncode
    return ans


class Live(Stub):
    """The ledger-backed driver (claims 0.13). A call whose label is in `relay` is answered by the live relay stub. With `write_rows`,
    an answer of the scenario that records a row for a phase of LIVE_ROWS is replaced by a real row written with ledger.py in R
    (status as the scenario says) and the id the CLI printed; every other answer comes from the scenario as it stands."""

    def __init__(self, env, relay=RELAY_LIVE, write_rows=True, log_calls=False, **sc):
        super().__init__(slug=SLUG, page=PAGE, **sc)
        self.env, self.relay, self.write_rows = env, tuple(relay), write_rows
        self.pydir, self.pylog = py_wrapper(env, log_calls)
        self.relayed = []  # (label, answer) of each relayed call

    def __call__(self, call, calls):
        label = (call.get("opts") or {}).get("label") if call["t"] == "agent" else None
        if label in self.relay:
            self.seen.append(label)
            ans = relay_answer(self.env, call["prompt"], label in DB_FREE, self.pydir)
            self.relayed.append((label, ans))
            return A_(ans)
        rep = super().__call__(call, calls)
        if self.write_rows and call["t"] == "agent":
            a = rep.get("answer") if isinstance(rep, dict) else None
            if isinstance(a, dict) and is_num(a.get("row_id")) and a.get("stage") in LIVE_ROWS and a.get("skipped") is not True:
                row = write_row(self.env, a["stage"], a.get("status") or "pass")
                rep = A_(dict(a, row_id=row["id"]))
        return rep


def prep_files(env):
    """The ledger of R and a real file under every path a live row names (claims 0.2): the spec, two design docs with no element
    heading, the claims file, a tests file and the inspection report."""
    ledger(env, "init")
    files = {SPEC: "acme spec\n", CLAIMS_REL: "acme claims\n", TESTS_REL: "acme tests\n", REPORT_REL: "acme report\n"}
    for d in DESIGNS:
        files[d] = "acme design doc\n"
    for rel, text in files.items():
        p = os.path.join(env.R, rel)
        os.makedirs(os.path.dirname(p), exist_ok=True)
        with open(p, "w", encoding="utf-8") as f:
            f.write(text)


def lint_exit(env, page=PAGE):
    """(exit, stdout, stderr) of `dashboard.py --lint` over the page, as claims 0.1 runs it."""
    p = run_child(env, [sys.executable, "-I", os.path.join(env.S, "dashboard.py"), "--repo", env.R, "--page", page, "--lint"])
    return p.returncode, p.stdout.decode(errors="replace"), p.stderr.decode(errors="replace")


def prep_repo(env, seed=()):
    """R for a live run (claims 0.2, 0.3, 0.13): prep_files, then the starter page copied to P; `--lint` over that copy exits 0
    (asserted first); then one real passing row for each stage in `seed`. A missing dashboard.py or starter FAILS the test."""
    assert os.path.isfile(os.path.join(env.S, "dashboard.py")), ABSENT_MSG
    starter = os.path.join(env.T, "skills", "pipeline", "templates", "build-dashboard.html")
    assert os.path.isfile(starter), "the starter page skills/pipeline/templates/build-dashboard.html is absent (red by design until the build step lands)"
    prep_files(env)
    shutil.copyfile(starter, os.path.join(env.R, PAGE))
    code, out, err = lint_exit(env)
    assert code == 0, f"`--lint` over the starter copy exits {code}, not 0 (the precondition of the live runs): {out[:200]} {err[:200]}"
    for stage in seed:
        write_row(env, stage)


def run_live(env, text, name, relay=RELAY_LIVE, write_rows=True, log_calls=False, args_over=None, **over):
    """One run of scenario `name` with build_page = P over the live driver: (recording, driver). `args_over` changes args of the run."""
    sc = dict(SCENARIOS[name])
    sc.update(over)
    drv = Live(env, relay=relay, write_rows=write_rows, log_calls=log_calls, **sc)
    return env.run(text, scen_args(env, name, build_page=PAGE, **(args_over or {})), drv), drv


def fresh_env(tpf, runner, tag, templates=True):
    """A new T (R, S, work folder, spy folder) for one live run."""
    return Env(tpf.mktemp(tag), tpf.mktemp(tag + "s"), runner, templates=templates)


# ---- C-DASH-49 items 6 and 7, live ---------------------------------------------------------------------------------------
def live6(env, env2, text):
    """The faults of item 6 over two fresh repos: a review failure with every refresh live leaves the block of the claim on disk, and the
    same run with every refresh answered {process_exit: 1} returns the same stopped_at and phases (v49_dead)."""
    prep_repo(env)
    rec1, _ = run_live(env, text, "truth_fail_review")
    if rec1.threw is not None:
        return [f"item 6: the first run threw {rec1.threw!r}"]
    block, why = page_block(env)
    bad = v49_block6(block, SLUG) if block is not None else [f"item 6: the page on disk reads back no data block: {why}"]
    prep_repo(env2)
    rec2, _ = run_live(env2, text, "truth_fail_review", relay=(STRIP_LABEL, LINT_LABEL), refresh="exit1")
    if rec2.threw is not None:
        return bad + [f"item 6: the dead refresh run threw {rec2.threw!r}"]
    return bad + v49_dead(rec1, rec2)


def live7(env, text, name, n, with_block, args_over=None):
    """The faults of item 7 over one fresh repo whose ledger holds the spec and spec-inspection rows of A.slug and whose page is the
    starter copy: exactly n gate:build-page calls, each answered by the live relay stub; with `with_block` the block on disk lists A.slug."""
    prep_repo(env, seed=("spec", "spec-inspection"))
    rec, _ = run_live(env, text, name, relay=(BP,), args_over=args_over)
    if rec.threw is not None:
        return [f"item 7: the run threw {rec.threw!r}"]
    block, why = page_block(env) if with_block else (None, None)
    faults = v49_counts7(rec, n, block, SLUG)
    if with_block and block is None:
        faults.append(f"item 7: the page on disk reads back no data block: {why}")
    return faults


LIVE_7 = {  # key -> (scenario, the count of gate:build-page calls, whether the block on disk must list A.slug, args changed)
    "dash_false": ("all_resumed_dash_false", 1, True, None),
    "dash_true": ("all_resumed_dash_true_nomatch", 2, False, None),
    # with `infra` and `codebase` present and every one of their phases resumed (a skipped infra answer, a codebase probe that hits)
    "ic_false": ("both_skip_hit_dash_false", 1, True, None),
    "ic_true": ("both_skip_hit_dash_true", 2, False, None),
    # with build_branch set the codebase drive always runs; its answer carries a numeric row_id, so the counts become two and three
    "ic_branch_false": ("both_adopt_hit_drive", 2, True, None),
    "ic_branch_true": ("both_adopt_hit_drive", 3, False, {"dashboard": True}),
}
IC_KEYS = ("ic_false", "ic_true", "ic_branch_false", "ic_branch_true")


def live_all(tpf, runner, text, which=("6", "dash_false", "dash_true") + IC_KEYS):
    """Every live check of items 6 and 7 for the workflow `text`: the faults."""
    bad = []
    if "6" in which:
        bad += live6(fresh_env(tpf, runner, "l6a"), fresh_env(tpf, runner, "l6b"), text)
    for key in LIVE_7:
        if key in which:
            name, n, wb, ao = LIVE_7[key]
            bad += live7(fresh_env(tpf, runner, "l7" + key.replace("_", "")), text, name, n, wb, ao)
    return bad


def test_c_dash_49_live_review_failure_leaves_the_block_and_a_dead_refresh_changes_nothing(tmp_path_factory, runner):
    """C-DASH-49: item 6 (E3, live). The ledger-backed driver, the starter copy at P, a repo whose `--lint` exits 0 and real rows: a run
    whose review gate fails returns stopped_at review and the block read back from the page on disk shows spec, spec-inspection,
    dashboard-lint, dashboard-match, claim and test green, review red and every other phase grey; the same scenario on a fresh repo
    with every gate:build-page answered {process_exit: 1} returns the same stopped_at and phases and logs one
    `build_page: exit 1 after <p>` line more per refresh. Fails today: no dashboard.py, no starter page, no refresh."""
    faults = live_all(tmp_path_factory, runner, checkout_text(), which=("6",))
    assert not faults, brief(faults)


def test_c_dash_49_live_dashboard_false_all_resumed_makes_one_refresh_that_lists_the_slug(tmp_path_factory, runner):
    """C-DASH-49: item 7, first count (E3, live). `dashboard` false with every phase resumed (the strip good, the lint gate a skip) over a
    ledger that holds rows of A.slug and the starter copy at P: exactly one gate:build-page call, answered by the live relay stub,
    leaves a block on disk that lists A.slug. Fails today: no dashboard.py, no starter page, no refresh."""
    faults = live_all(tmp_path_factory, runner, checkout_text(), which=("dash_false",))
    assert not faults, brief(faults)


def test_c_dash_49_live_dashboard_true_all_but_match_resumed_makes_two_refreshes(tmp_path_factory, runner):
    """C-DASH-49: item 7, second count (E3, live). `dashboard` true with every phase but dashboard-match resumed: exactly two
    gate:build-page calls (one after the match row, one at the end). Fails today: no dashboard.py, no starter page, no refresh."""
    faults = live_all(tmp_path_factory, runner, checkout_text(), which=("dash_true",))
    assert not faults, brief(faults)


def test_c_dash_49_live_infra_and_codebase_resumed_make_the_same_counts(tmp_path_factory, runner):
    """C-DASH-49: item 7, third and fourth counts (E3, live). With `infra` and `codebase` present and every one of their phases resumed
    (a skipped infra answer, a codebase probe that hits with proof_ok and commit_ok true and build_branch absent): one
    gate:build-page call with `dashboard` false (the block on disk lists A.slug) and two with `dashboard` true; with build_branch
    set the codebase drive runs and its numeric row_id makes the counts two and three. Fails today: no dashboard.py, no starter
    page, no refresh."""
    faults = live_all(tmp_path_factory, runner, checkout_text(), which=IC_KEYS)
    assert not faults, brief(faults)


def test_c_dash_49_live_control_sample_build_passes_items_6_and_7(tmp_path_factory, runner):
    """C-DASH-49: green control of the live checks. The sample build (WF0 plus the claims' build_page) passes items 6 and 7 through the
    real scripts, so the live verdicts can say yes. Fails today for the one reason the live checks fail: no dashboard.py and no
    starter page (red by design until the build step lands)."""
    faults = live_all(tmp_path_factory, runner, build_sample(wf0_text()))
    assert not faults, brief(faults)


LIVE_B_O = {  # seeded variant -> (the live checks it must turn red on, a stable part of the fault text)
    "stop_on_bad": (("6",), "stopped_at"),
    "phases_entry": (("6",), "other phases"),
    "no_log": (("6",), "the dead refresh run logs"),
    "end_needs_row": (("dash_false",), "item 7: 0 gate:build-page call(s)"),
    "every_phase": (("dash_false",), "item 7: 4 gate:build-page call(s)"),
    "done_refresh": (("ic_false",), "call(s), exactly 1 wanted"),
    "keep_only_refresh": (("ic_branch_false",), "item 7: 1 gate:build-page call(s)"),
}


@pytest.mark.parametrize("mutant", sorted(LIVE_B_O))
def test_c_dash_49_live_seeded_variants_fail(mutant, tmp_path_factory, runner):
    """C-DASH-49: B_o of the live checks. A build that turns a dead refresh into a stop (stop_on_bad) or a phases entry (phases_entry),
    drops its log (no_log), refreshes only when a row was written (end_needs_row) or after every phase (every_phase) turns item 6
    or 7 red for the reason named. Fails today for the one reason the live checks fail (no dashboard.py): red by design."""
    which, why = LIVE_B_O[mutant]
    faults = live_all(tmp_path_factory, runner, build_sample(wf0_text(), (mutant,)), which=which)
    assert faults, f"the variant {mutant} passed the live checks {which}"
    assert any(why in f for f in faults), f"the variant {mutant} failed for another reason than {why!r}: {brief(faults)}"


# ---- C-DASH-49: the verdicts of items 6 and 7 on hand-made observations (green today: they need no dashboard.py) ----------
def test_c_dash_49_block_verdict_on_hand_made_blocks():
    """C-DASH-49: item 6, the block verdict on hand-made pages (green today; each page goes through read_block, claims 0.4). The block
    of the claim passes; dashboard-lint grey (B_f case p), review green, spec amber, a missing slug, two entries for the slug and a
    phase with no chip each fail for the reason named."""
    good = v49_block6(read_block(mk_page(mk_block(GOOD_COLORS_6))), SLUG)
    assert good == [], good
    cases = [
        (dict(GOOD_COLORS_6, **{"dashboard-lint": "grey"}), "dashboard-lint is 'grey' in the block, not 'green'"),
        (dict(GOOD_COLORS_6, review="green"), "review is 'green' in the block, not 'red'"),
        (dict(GOOD_COLORS_6, spec="amber"), "spec is 'amber' in the block, not 'green'"),
        (dict(GOOD_COLORS_6, handoff="red"), "handoff is 'red' in the block, not 'grey'"),
        (dict(GOOD_COLORS_6, **{"infra-proof": "green"}), "infra-proof is 'green' in the block, not 'grey'"),
    ]
    for colors, why in cases:
        got = v49_block6(read_block(mk_page(mk_block(colors))), SLUG)
        assert any(why in f for f in got), f"{colors}: {got}"
    other = v49_block6(read_block(mk_page(mk_block(GOOD_COLORS_6, slug="other"))), SLUG)
    assert any("lists 0 entries" in f for f in other), other
    two = mk_block(GOOD_COLORS_6)
    two["slugs"] = two["slugs"] * 2
    assert any("lists 2 entries" in f for f in v49_block6(read_block(mk_page(two)), SLUG))
    nochip = mk_block(GOOD_COLORS_6)
    del nochip["slugs"][0]["phases"]["trail"]
    assert any("trail is None in the block, not 'grey'" in f for f in v49_block6(read_block(mk_page(nochip)), SLUG))


def test_c_dash_49_block_helpers_read_back_what_they_wrote():
    """C-DASH-49: the block helpers of claims 0.4 (green today). read_block returns the object W(E(obj)) holds; strip replaces the region
    by one line feed; a page with two BEGIN markers, BEGIN after END, a region that is not W(block), a raw `<` in the block or no
    marker at all FAILS the check (never reads as an empty block)."""
    obj = {"b": [1, 2], "a": "<x>&"}
    page = mk_page(obj)
    assert read_block(page) == obj
    assert b"<" not in region(page)[len(W_HEAD):-len(W_TAIL)] and b"\\u003c" in region(page)
    assert strip(page) == b"<!doctype html>\n<title>acme</title>\n<p>before</p>\n" + BEGIN + b"\n" + END + b"\n<p>after</p>\n"
    assert strip(strip(page)) == strip(page)
    bad_pages = {  # page -> a stable part of the message that names the fault
        "2 BEGIN markers": (BEGIN + page, "2 BEGIN markers"),
        "2 END markers": (page + END, "2 END markers"),
        "BEGIN after END": (END + b"x" + BEGIN, "BEGIN does not come before END"),
        "no marker": (b"<p>none</p>\n", "0 BEGIN markers"),
        "region not W(block)": (BEGIN + b"\n" + b"{}" + b"\n" + END, "not W(block)"),
        "raw <": (BEGIN + W_HEAD + b'{"a":"<"}' + W_TAIL + END, "holds a raw <"),
    }
    for b, part in bad_pages.values():
        with pytest.raises(AssertionError, match=re.escape(part)):
            read_block(b)


def test_c_dash_49_dead_refresh_verdict_on_sample_recordings(env):
    """C-DASH-49: item 6, the twin verdict on recordings of the stub runtime (green today). The sample build's review-fail run with every
    refresh good and the same run with every refresh {process_exit: 1} pass v49_dead; a run that stops on a bad refresh (stop_on_bad),
    adds a phases entry for it (phases_entry), logs nothing (no_log), logs twice (double_log) or names the phase title (log_title) fails
    for the reason named, and a first run that does not stop at review fails."""
    text = build_sample(wf0_text())
    first = run49(env, text, "truth_fail_review", "good")
    dead = run49(env, text, "truth_fail_review", "exit1")
    assert v49_dead(first, dead) == []
    for mut, why in (("stop_on_bad", "stopped_at"), ("phases_entry", "other phases"), ("no_log", "the dead refresh run logs"),
                     ("double_log", "the dead refresh run logs"), ("log_title", "the dead refresh run logs")):
        got = v49_dead(first, run49(env, build_sample(wf0_text(), (mut,)), "truth_fail_review", "exit1"))
        assert any(why in f for f in got), f"{mut}: {got}"
    other = run49(env, text, "all_pass", "good")
    assert any("not 'review'" in f for f in v49_dead(other, other))
    plain = wf0_text()  # WF0 ignores build_page (it has no refresh): no gate:build-page call, so no dead refresh was ever answered
    twin_a, twin_b = run49(env, plain, "truth_fail_review", "good"), run49(env, plain, "truth_fail_review", "exit1")
    assert any("makes no gate:build-page call" in f for f in v49_dead(twin_a, twin_b))


def test_c_dash_49_infra_entry_log_takes_any_non_empty_stage_name(env):
    """C-DASH-49: item 5 and item 9, the log of a bad refresh that follows the infra-proof entry (green today). Open question 6 leaves
    the stage name free, so `infra-proof` and `infra:local` both pass; an empty name, another n and the title-cased phase fail; the
    codebase entry takes its phase name `codebase` only."""
    text = build_sample(wf0_text())
    twin = run49(env, text, "both_pass", "good")
    for pos, kinds, own in (("infra", ["good"] * 4 + ["exit1", "good"], "infra-proof"), ("codebase", ["good"] * 5 + ["exit1", "good"], "codebase")):
        rec = run49(env, text, "both_pass", kinds)
        probes = probes_of(env, rec, {})
        assert v49_run(rec, twin, PAGE, env.R, env.S, probes) == [], pos
        hit = [c for c in rec.calls if c["t"] == "log" and c["msg"].startswith("build_page:")]
        assert [c["msg"] for c in hit] == [f"build_page: exit 1 after {own}"], pos
        want = {"infra": (("infra:local", True), ("infra-proof", True), ("", False), ("Infra-proof", True)),
                "codebase": (("codebase", True), ("infra-proof", False), ("", False), ("Codebase", False))}[pos]
        for tail, ok in want:
            hit[0]["msg"] = f"build_page: exit 1 after {tail}"
            got = v49_run(rec, twin, PAGE, env.R, env.S, probes)
            assert (got == []) == ok, f"{pos} {tail!r}: {got}"
        hit[0]["msg"] = f"build_page: exit 2 after {own}"
        assert any("reads" in f for f in v49_run(rec, twin, PAGE, env.R, env.S, probes)), pos


def test_c_dash_49_count_verdict_on_sample_recordings(env):
    """C-DASH-49: item 7, the count verdict on recordings of the stub runtime (green today). The sample build makes one refresh with
    `dashboard` false and every phase resumed and two with `dashboard` true and every phase but the match resumed; a build that
    refreshes only after a row (end_needs_row, 0 calls) or after every phase (every_phase, 4 calls) fails; a block that does not list
    A.slug fails."""
    text = build_sample(wf0_text())
    one = run49(env, text, "all_resumed_dash_false", "good")
    two = run49(env, text, "all_resumed_dash_true_nomatch", "good")
    listed = read_block(mk_page(mk_block(GOOD_COLORS_6)))
    assert v49_counts7(one, 1, listed, SLUG) == []
    assert v49_counts7(two, 2, None, SLUG) == []
    assert any("exactly 2 wanted" in f for f in v49_counts7(one, 2, None, SLUG))
    assert any("does not list acme" in f for f in v49_counts7(one, 1, read_block(mk_page(mk_block({}, slug="other"))), SLUG))
    for mut, got_n in (("end_needs_row", 0), ("every_phase", 4)):
        rec = run49(env, build_sample(wf0_text(), (mut,)), "all_resumed_dash_false", "good")
        assert any(f"item 7: {got_n} {BP} call(s)" in f for f in v49_counts7(rec, 1, listed, SLUG)), mut


def test_c_dash_49_live_relay_answers_follow_the_stdout(env):
    """C-DASH-49: the live relay stub of claims 0.13 (green today: the commands are plain python3 and sh). The answer is the JSON object
    stdout holds with process_exit (the exit code) added; empty stdout, text, JSON of another type and an exit with no object give
    {process_exit} alone; a failing exit is kept."""
    pydir, _ = py_wrapper(env)
    cases = [
        ("python3 -c 'import json; print(json.dumps({\"a\": 1}))'", {"a": 1, "process_exit": 0}),
        ("python3 -c 'import sys; print(\"{}\"); sys.exit(2)'", {"process_exit": 2}),
        ("exit 3", {"process_exit": 3}),
        ("echo not-json", {"process_exit": 0}),
        ("python3 -c 'print(\"[1, 2]\")'", {"process_exit": 0}),
    ]
    for cmd, want in cases:
        assert relay_answer(env, f"RELAY\n\n{cmd}", False, pydir) == want, cmd


def test_c_dash_49_live_driver_writes_real_rows_and_answers_with_their_ids(env):
    """C-DASH-49: the ledger-backed driver of claims 0.13 (green today: it needs ledger.py, not dashboard.py). Over the sample build and
    all_pass with no relayed label, each row-writing phase the driver writes (spec, spec-inspection, dashboard-match; the lint gate
    answers from the scenario here) holds a real row of the jsonl ledger (checker, status and the real input hashes as LIVE_ROWS
    says, the model on the inspection row), the answer carries the id the CLI printed, and the ids run 1, 2, 3."""
    prep_files(env)
    rec, _ = run_live(env, build_sample(wf0_text()), "all_pass", relay=())
    assert rec.threw is None, rec.threw
    rows = read_rows(env)
    assert [(r["id"], r["stage"], r["status"], r["checker"]) for r in rows] == [
        (1, "spec", "pass", "spec_check.py"), (2, "spec-inspection", "pass", "inspection"), (3, "dashboard-match", "pass", "dashboard_match.py")]
    assert rows[1]["model"] == "sonnet" and rows[0].get("model") in (None, "")
    ids = {e["phase"]: e["row_id"] for e in rec.ret["phases"]}
    assert (ids["spec"], ids["spec-inspection"], ids["dashboard-match"]) == (1, 2, 3)
    ins = json.loads(rows[0]["inputs"])
    assert [i["path"] for i in ins] == sorted([SPEC, *DESIGNS]) and all(len(i["sha256"]) == 64 for i in ins)


# ======================================================================================================================
# C-DASH-50: the `Dashboard lint` phase (R-DASH-20): placement, the strip, the gate, the Spec box, the live cases
# ======================================================================================================================
# The claim's own words, kept here as literals so the verdict never reads the sample's constants (T10).
LINT_FRAG = """$(for f in docs/design/*.md; do [ -f "$f" ] && printf '%s ' "--input $f"; done)"""
STRIP_KEYS = {"process_exit", "ok", "out"}
BOX_LABELS = ("gate:spec", "gate:spec-inspection:resume", "inspect:spec", "gate:spec-inspection")
BOX_GATES = ("gate:spec", "gate:spec-inspection:resume", "gate:spec-inspection")  # the Spec-box prompts that hold a command
BEFORE_LINT = ("gate:spec-inspection:resume", "inspect:spec", "gate:spec-inspection")
DOCS_50 = ["docs/design/a.md", "docs/design/b.md"]  # the files an R holding the claim's five entries lists
OUTSIDE_50 = ["docs/notes/acme-design.md"]  # A.design naming one file outside docs/design/


def is_void_50(r, slug):
    """isVoid(r, 'dashboard-lint', 'checker') of WF0, read from the claim: no object, no `exit`, exit != process_exit, another slug,
    stage or mode. JS strict equality, so a bool never equals a number."""
    if not isinstance(r, dict) or "exit" not in r or "process_exit" not in r:
        return True

    def same(a, b):
        if isinstance(a, bool) or isinstance(b, bool):
            return type(a) is type(b) and a == b
        if is_num(a) and is_num(b):
            return a == b
        return type(a) is type(b) and a == b

    return (not same(r["exit"], r["process_exit"]) or r.get("slug") != slug or r.get("stage") != "dashboard-lint"
            or r.get("mode") != "checker")


def kept_entry_50(a):
    """What WF0's keep(name, r) pushes for an answer, after the JSON round trip (an undefined value drops its key)."""
    e = {"phase": "dashboard-lint"}
    for k in ("row_id", "status", "skipped"):
        if k in a:
            e[k] = a[k]
    e["error"] = a.get("error")
    return e


def v50_strip_schema(s):
    """Why a strip schema fails item 2 ('' when it holds): type object, exactly the keys process_exit, ok and out, required
    [process_exit]."""
    if not isinstance(s, dict):
        return "it is no object"
    bad = []
    if s.get("type") != "object":
        bad.append(f"type is {s.get('type')!r}, not 'object'")
    props = s.get("properties")
    if not isinstance(props, dict) or set(props) != STRIP_KEYS:
        bad.append(f"properties are {sorted(props) if isinstance(props, dict) else props!r}, not {sorted(STRIP_KEYS)}")
    if s.get("required") != ["process_exit"]:
        bad.append(f"required is {s.get('required')!r}, not ['process_exit']")
    return "; ".join(bad)


def v50_meta(meta):
    """Item 1, last sentence: meta.phases[2] holds exactly the keys title and detail, title `Dashboard lint`, a non-empty string detail."""
    ph = meta.get("phases") if isinstance(meta, dict) else None
    if not isinstance(ph, list) or len(ph) < 3:
        return ["item 1: meta.phases holds no entry at index 2"]
    e = ph[2]
    bad = []
    if not isinstance(e, dict) or set(e) != {"title", "detail"}:
        bad.append(f"item 1: meta.phases[2] holds the keys {sorted(e) if isinstance(e, dict) else repr(e)}, not exactly title and detail")
    e = e if isinstance(e, dict) else {}
    if e.get("title") != "Dashboard lint":
        bad.append(f"item 1: meta.phases[2].title is {e.get('title')!r}, not 'Dashboard lint'")
    d = e.get("detail")
    if not isinstance(d, str) or d == "":
        bad.append("item 1: meta.phases[2].detail is no non-empty string")
    return bad


def pairs_of(rec, label):
    return [(c["prompt"], c["opts"]) for c in rec.calls if c["t"] == "agent" and label_of(c) == label]


def v50_command(c, relay, what, bad):
    """The prompt of a relay call = RELAY, a blank line and one command line; returns the command ('' when the prompt has no such
    shape, with the fault added to `bad`)."""
    pr = c.get("prompt", "")
    if not pr.startswith(relay + "\n\n"):
        bad.append(f"{what} prompt does not start with RELAY and a blank line")
        return ""
    cmd = pr[len(relay) + 2:]
    if "\n" in cmd:
        bad.append(f"{what} prompt holds more than RELAY, a blank line and one command line")
        return ""
    return cmd


def opts_diff(got, want):
    return {a: (got.get(a, "<absent>"), want.get(a, "<absent>")) for a in sorted(set(got) | set(want))
            if got.get(a, "<absent>") != want.get(a, "<absent>")}


def argv_fault(item, what, got, want):
    if isinstance(got, str):
        return f"{item}: the argv probe of {what} failed: {got}"
    if got is None:
        return f"{item}: no argv probe of {what} was taken"
    return None if got == want else f"{item}: the argv of {what} is {got}, not {want}"


def wants_lint(base):
    """Item 1: the build calls phase('Dashboard lint') exactly when WF0, run on the same args without build_page and given the same
    answers, calls phase('Dashboard match')."""
    return any(c["t"] == "phase" and c.get("title") == "Dashboard match" for c in base.calls)


def v50_run(rec, base, v, R, S, slug, probes):
    """The faults of one run of claim 50, items 1 to 4 and 6; [] when it holds (item 6 reads the run beside WF0's)."""
    return v50_items_1_to_4(rec, base, v, R, S, slug, probes) + v50_item6(rec, base)


def v50_items_1_to_4(rec, base, v, R, S, slug, probes):
    """The faults of one run of claim 50, items 1 to 4; [] when it holds. `base` = WF0 run on the same args without build_page
    and the same answers; `probes` = {strip, lint_docs, lint_empty: argv list or why, box: {label: argv list or why}}."""
    if rec.threw is not None:
        return [f"item 1: the run threw {rec.threw!r}"]
    ret = rec.ret
    if not isinstance(ret, dict) or not isinstance(ret.get("phases"), list):
        return ["item 1: the run returned no object with a phases list"]
    bad = []
    calls = rec.calls
    agents_at = lambda lab: [i for i, c in enumerate(calls) if c["t"] == "agent" and label_of(c) == lab]  # noqa: E731
    phase_at = lambda title: [i for i, c in enumerate(calls) if c["t"] == "phase" and c.get("title") == title]  # noqa: E731
    # ---- item 1: placement
    want = wants_lint(base)
    lints = phase_at("Dashboard lint")
    strips, lint_calls, matches, match_phases = agents_at(STRIP_LABEL), agents_at(LINT_LABEL), agents_at("gate:dashboard-match"), phase_at("Dashboard match")
    if want and not lints:
        bad.append("item 1: phase('Dashboard lint') is never called, though WF0 calls phase('Dashboard match') on the same args and answers")
    if lints and not want:
        bad.append("item 1: phase('Dashboard lint') is called, though WF0 never calls phase('Dashboard match') on the same args and answers")
    if len(lints) > 1:
        bad.append(f"item 1: phase('Dashboard lint') is called {len(lints)} times")
    if not lints and (strips or lint_calls):
        bad.append("item 1: the run makes strip or lint calls without calling phase('Dashboard lint')")
    il = lints[0] if lints else None
    if il is not None:
        for lab in BEFORE_LINT:
            for i in agents_at(lab):
                if i > il:
                    bad.append(f"item 1: phase('Dashboard lint') comes before the {lab} call")
        if strips:
            s0 = strips[0]
            if s0 < il:
                bad.append(f"item 1: the first {STRIP_LABEL} call comes before phase('Dashboard lint')")
            for j in matches:
                if j < s0:
                    bad.append(f"item 1: a gate:dashboard-match call comes before the {STRIP_LABEL} call")
            for j in match_phases:
                if j < s0:
                    bad.append(f"item 1: phase('Dashboard match') comes before the {STRIP_LABEL} call")
        else:
            for j in matches + match_phases:
                if j < il:
                    bad.append("item 1: phase('Dashboard lint') comes after a gate:dashboard-match call or phase('Dashboard match')")
    # ---- the Spec box (item 4), compared with WF0's recording
    for lab in BOX_LABELS:
        a, b = pairs_of(rec, lab), pairs_of(base, lab)
        if a != b:
            bad.append(f"item 4: the {lab} calls differ from WF0's: "
                       f"{first_diff(json.dumps(a, sort_keys=True, indent=0), json.dumps(b, sort_keys=True, indent=0))}")
    box = probes.get("box") or {}
    for lab in BOX_GATES:
        if not agents_at(lab):
            continue
        got = box.get(lab)
        if isinstance(got, str):
            bad.append(f"item 4: the argv probe of the {lab} prompt failed: {got}")
        elif got is None:
            bad.append(f"item 4: no argv probe of the {lab} prompt was taken")
        elif v in got:
            bad.append(f"item 4: an argv word of the {lab} prompt equals the page {v}: {got}")
    if il is None:
        if want and not strips:
            bad.append(f"item 2: the run makes no {STRIP_LABEL} call (it never calls phase('Dashboard lint'))")
        if want and not lint_calls:
            bad.append(f"item 3: the run makes no {LINT_LABEL} call (it never calls phase('Dashboard lint'))")
        return bad
    # ---- item 2: the strip
    spec_calls = [c for c in rec.agents() if label_of(c) == "gate:spec"]
    if not spec_calls:
        return bad + ["item 2: the run makes no gate:spec call, so the strip options and words have no source"]
    so, relay = spec_calls[0]["opts"], spec_calls[0]["prompt"].rsplit("\n\n", 1)[0]
    after = [c for c in calls[il + 1:] if c["t"] == "agent" and label_of(c) != BP]
    if len(strips) != 1:
        bad.append(f"item 2: the run makes {len(strips)} {STRIP_LABEL} calls, exactly one is needed")
    if not after or label_of(after[0]) != STRIP_LABEL:
        bad.append(f"item 2: the first agent call after phase('Dashboard lint'), refreshes aside, is "
                   f"{label_of(after[0]) if after else 'none'}, not {STRIP_LABEL}")
    if not strips:
        return bad
    si = strips[0]
    sc = calls[si]
    o = sc.get("opts") or {}
    got = {a: b for a, b in o.items() if a != "schema"}
    wanted = {a: b for a, b in dict(so, label=STRIP_LABEL, phase="dashboard-lint:strip").items() if a != "schema"}
    if got != wanted:
        bad.append(f"item 2: the strip options differ from the gate:spec options (label, phase and schema aside): {opts_diff(got, wanted)}")
    why = v50_strip_schema(o.get("schema"))
    if why:
        bad.append(f"item 2: the strip schema is wrong: {why}")
    v50_command(sc, relay, "item 2: the strip", bad)
    f = argv_fault("item 2", "the strip call", probes.get("strip"), ["-I", S + "/dashboard.py", "--repo", R, "--page", v, "--emit-stripped"])
    if f:
        bad.append(f)
    kind, ans = reply_of(sc)
    good = (kind == "answer" and isinstance(ans, dict) and is_num(ans.get("process_exit")) and ans["process_exit"] == 0
            and ans.get("ok") is True and ans.get("out") == STRIP_OUT)
    later = [c for c in calls[si + 1:] if c["t"] == "agent"]
    if not good:
        if ret.get("stopped_at") != "dashboard-lint":
            bad.append(f"item 2: a bad strip answer {ans!r} gives stopped_at {ret.get('stopped_at')!r}, not 'dashboard-lint'")
        last = ret["phases"][-1] if ret["phases"] else None
        want_e = {"phase": "dashboard-lint", "row_id": None, "status": None, "skipped": False, "error": "strip_failed"}
        if last != want_e:
            bad.append(f"item 2: after a bad strip answer {ans!r} the last phases entry is {last}, not {want_e}")
        extra = [label_of(c) for c in later if label_of(c) != BP]
        if extra:
            bad.append(f"item 2: after a bad strip answer the run makes the further agent call(s) {extra} (only the end refresh is allowed)")
        if len([c for c in later if label_of(c) == BP]) > 1:
            bad.append("item 2: after a bad strip answer the run makes more than the one end refresh")
        return bad
    # ---- item 3: the gate
    nxt = later[0] if later else None
    if len(lint_calls) != 1:
        bad.append(f"item 3: the run makes {len(lint_calls)} {LINT_LABEL} calls after a good strip, exactly one is needed")
    if nxt is None or label_of(nxt) != LINT_LABEL:
        bad.append(f"item 3: the next agent call after a good strip is {label_of(nxt) if nxt is not None else 'none'}, not {LINT_LABEL}")
    if not lint_calls:
        return bad
    li = lint_calls[0]
    lc = calls[li]
    want_l = dict(so, label=LINT_LABEL, phase="dashboard-lint")
    if lc.get("opts") != want_l:
        bad.append(f"item 3: the lint options differ from the gate:spec options (label and phase aside): {opts_diff(lc.get('opts') or {}, want_l)}")
    cmd = v50_command(lc, relay, "item 3: the lint", bad)
    if cmd:
        if cmd.count(LINT_FRAG) != 1:
            bad.append(f"item 3: the lint command holds the design-doc fragment {cmd.count(LINT_FRAG)} times, exactly once is needed")
        if "--force" in cmd:
            bad.append("item 3: the lint command holds --force")
    head = ["-I", S + "/gate_phase.py", "--repo", R, "--slug", slug, "--stage", "dashboard-lint", "--input", STRIP_OUT]
    tail = ["--", "python3", "-I", S + "/dashboard.py", "--repo", R, "--page", v, "--lint"]
    docs = [w for d in DOCS_50 for w in ("--input", d)]
    for key, mid, where in (("lint_docs", docs, "the lint call (an R with the claim's five entries)"), ("lint_empty", [], "the lint call (an R with no design doc)")):
        f = argv_fault("item 3", where, probes.get(key), head + mid + tail)
        if f:
            bad.append(f)
    lk, la = reply_of(lc)
    names = [e.get("phase") for e in ret["phases"] if isinstance(e, dict)]
    if lk != "answer" or is_void_50(la, slug):
        if ret.get("stopped_at") != "dashboard-lint":
            bad.append(f"item 3: a void lint answer {la!r} gives stopped_at {ret.get('stopped_at')!r}, not 'dashboard-lint'")
        last = ret["phases"][-1] if ret["phases"] else None
        if not isinstance(last, dict) or last.get("error") != "no_driver_answer":
            bad.append(f"item 3: a void lint answer {la!r} leaves the last phases entry {last}, whose error is not 'no_driver_answer'")
        if any(j > li for j in matches):
            bad.append("item 3: a gate:dashboard-match call follows a void lint answer")
        return bad
    ents = [e for e in ret["phases"] if isinstance(e, dict) and e.get("phase") == "dashboard-lint"]
    if ents != [kept_entry_50(la)]:
        bad.append(f"item 3: the dashboard-lint entries are {ents}, one entry {kept_entry_50(la)} is needed (the answer kept)")
    if "spec-inspection" in names and "dashboard-lint" in names and names.index("dashboard-lint") < names.index("spec-inspection"):
        bad.append("item 3: the dashboard-lint entry sits before the spec-inspection entry")
    if "dashboard-match" in names and "dashboard-lint" in names and names.index("dashboard-lint") > names.index("dashboard-match"):
        bad.append("item 3: the dashboard-lint entry sits after the dashboard-match entry")
    if la["exit"] != 0 or isinstance(la["exit"], bool):
        if ret.get("stopped_at") != "dashboard-lint":
            bad.append(f"item 3: a lint exit {la['exit']!r} gives stopped_at {ret.get('stopped_at')!r}, not 'dashboard-lint'")
        if matches:
            bad.append(f"item 3: a lint exit {la['exit']!r} is followed by {len(matches)} gate:dashboard-match call(s)")
    elif not any(j > li for j in match_phases):
        bad.append("item 3: a lint exit 0 is not followed by phase('Dashboard match')")
    return bad


def late_calls_50(rec):
    """(index, name) of every call of the phases WF0 runs after dashboard-match: the truth calls (a `truth:` label or a `workflow()`
    call), the `infra-proof:` calls and the `codebase:` calls."""
    out = []
    for i, c in enumerate(rec.calls):
        if c["t"] == "workflow":
            out.append((i, "workflow:" + str(c.get("name"))))
        elif c["t"] == "agent" and (label_of(c) or "").startswith(("truth:", "infra-proof:", "codebase:")):
            out.append((i, label_of(c)))
    return out


def v50_item6(rec, base):
    """Item 6 of claim 50: after a stop at dashboard-lint no infra-proof, codebase or truth call (only the end refresh follows); after a
    pass phase('Dashboard lint') comes before phase('Dashboard match') and every infra-proof and codebase call comes after
    phase('Dashboard match') and after every gate:dashboard-match call, in WF0's order."""
    ret = rec.ret
    if rec.threw is not None or not isinstance(ret, dict):
        return []
    calls = rec.calls
    late = late_calls_50(rec)
    ic = [(i, n) for i, n in late if n.startswith(("infra-proof:", "codebase:"))]
    bad = []
    if ret.get("stopped_at") == "dashboard-lint":
        if late:
            bad.append(f"item 6: after the stop at dashboard-lint the run makes the call(s) {[n for _, n in late]} "
                       "(no infra-proof, codebase or truth call may follow, only the end refresh)")
        return bad
    lints = [i for i, c in enumerate(calls) if c["t"] == "phase" and c.get("title") == "Dashboard lint"]
    mphases = [i for i, c in enumerate(calls) if c["t"] == "phase" and c.get("title") == "Dashboard match"]
    matches = [i for i, c in enumerate(calls) if c["t"] == "agent" and label_of(c) == "gate:dashboard-match"]
    if lints and mphases and lints[0] > mphases[0]:
        bad.append("item 6: phase('Dashboard lint') comes after phase('Dashboard match')")
    for i, n in ic:
        if not mphases or i < mphases[0]:
            bad.append(f"item 6: the {n} call comes before phase('Dashboard match')")
        if any(j > i for j in matches):
            bad.append(f"item 6: the {n} call comes before a gate:dashboard-match call")
        if lints and i < lints[0]:
            bad.append(f"item 6: the {n} call comes before phase('Dashboard lint')")
    want = [n for _, n in late_calls_50(base) if n.startswith(("infra-proof:", "codebase:"))]
    if [n for _, n in ic] != want:
        bad.append(f"item 6: the infra-proof and codebase calls are {[n for _, n in ic]}, WF0's on the same answers are {want}")
    return bad


# ---- C-DASH-50: the stub-runtime sweeps (items 1 to 4 and 6) ---------------------------------------------------------------
STOPS_50 = ("spec_fail", "spec_void", "insp_exit2", "insp_no_verdict", "insp_void_resume", "insp_void_gate", "insp_fail")  # WF0 never reaches the match phase
EXTRA_50 = {  # name -> (the scenario it starts from, the stub answers it changes, the args it changes): the rest of the claim's Scope
    "dash_true": ("all_pass", {}, {"dashboard": True}),
    "dash_false_pass": ("all_pass", {}, {"dashboard": False}),
    "dash_false_truth": ("all_pass_truth", {}, {"dashboard": False}),
    "strip_ok_false": ("all_pass", {"strip": "ok_false"}, {}),
    "strip_other_out": ("all_pass", {"strip": "other_out"}, {}),
    "strip_out_missing": ("all_pass", {"strip": "out_missing"}, {}),
    "strip_null": ("all_pass", {"strip": "null"}, {}),
    "lint_skip": ("all_pass", {"lint": "skip"}, {}),
    "lint_exit2": ("all_pass", {"lint": "exit2"}, {}),
    "lint_void_stage": ("all_pass", {"lint": "void_stage"}, {}),
    "lint_void_mode": ("all_pass", {"lint": "void_mode"}, {}),
    "lint_void_slug": ("all_pass", {"lint": "void_slug"}, {}),
    "lint_void_exit": ("all_pass", {"lint": "void_exit"}, {}),
    # item 6: the infra and codebase phases (and the truth phases) around the lint phase, at least one run per placement case with both
    "both_dash_true": ("both_pass", {}, {"dashboard": True}),
    "both_dash_false": ("both_pass", {}, {"dashboard": False}),
    "both_truth_dash_false": ("both_pass_truth", {}, {"dashboard": False}),
    "both_strip_null": ("both_pass", {"strip": "null"}, {}),
    "both_strip_ok_false": ("both_pass", {"strip": "ok_false"}, {}),
    "both_lint_void": ("both_pass", {"lint": "void_null"}, {}),
    "both_lint_void_stage": ("both_pass", {"lint": "void_stage"}, {}),
    "both_lint_exit2": ("both_pass", {"lint": "exit2"}, {}),
    "both_lint_skip": ("both_pass", {"lint": "skip"}, {}),
    "both_truth_lint_fail": ("both_pass_truth", {"lint": "fail"}, {}),
    "infra_lint_fail": ("infra_pass", {"lint": "fail"}, {}),
    "code_lint_fail": ("code_pass", {"lint": "fail"}, {}),
    "code_truth_strip_fail": ("code_pass_truth", {"strip": "exit1"}, {}),
}
CASES_50 = list(SCENARIOS) + list(EXTRA_50)
STRIP_KINDS_50 = ("good", "exit1", "ok_false", "other_out", "out_missing", "null")
LINT_KINDS_50 = ("pass", "skip", "fail", "exit2", "void_null", "void_stage", "void_mode", "void_slug", "void_exit")


def make_docs_50(env):
    """The claim's five entries under docs/design of R: the files a.md, b.md and e.txt, the folder c.md and the file sub/d.md."""
    d = os.path.join(env.R, "docs", "design")
    for rel in ("a.md", "b.md", "e.txt", os.path.join("sub", "d.md")):
        p = os.path.join(d, rel)
        os.makedirs(os.path.dirname(p), exist_ok=True)
        with open(p, "w", encoding="utf-8") as f:
            f.write("# a design note\n")
    os.makedirs(os.path.join(d, "c.md"))


def clear_docs_50(env):
    d = os.path.join(env.R, "docs", "design")
    shutil.rmtree(d)
    os.makedirs(d)


def probe_50(env, prompt, docs, cache):
    """The argv probe of a prompt's last line, run from R holding the claim's five design entries (docs) or none."""
    key = (last_line(prompt), docs)
    if key not in cache:
        if docs:
            make_docs_50(env)
        try:
            got, why = env.probe(prompt)
        finally:
            if docs:
                clear_docs_50(env)
        cache[key] = got if got is not None else why
    return cache[key]


def probes_50(env, rec, cache):
    """{box: {label: argv}, strip, lint_docs, lint_empty}: the argv of the Spec-box prompts the run made, of its strip call and of its
    lint call in an R with the five entries and in an R with none."""
    out = {"box": {}, "strip": None, "lint_docs": None, "lint_empty": None}
    for lab in BOX_GATES:
        cs = rec.of(lab)
        if cs:
            out["box"][lab] = probe_50(env, cs[0]["prompt"], False, cache)
    cs = rec.of(STRIP_LABEL)
    if cs:
        out["strip"] = probe_50(env, cs[0]["prompt"], False, cache)
    cs = rec.of(LINT_LABEL)
    if cs:
        out["lint_docs"] = probe_50(env, cs[0]["prompt"], True, cache)
        out["lint_empty"] = probe_50(env, cs[0]["prompt"], False, cache)
    return out


def run50(env, text, name, with_page=True):
    """One run of case `name` (a SCENARIOS key or an EXTRA_50 key): A.design names one file outside docs/design, build_page = PAGE
    unless `with_page` is false (the WF0 twin: the same args without build_page)."""
    start, over, argover = EXTRA_50.get(name, (name, {}, {}))
    kw = dict(design=list(OUTSIDE_50), **argover)
    if with_page:
        kw["build_page"] = PAGE
    rec, _ = run_scn(env, text, start, args=scen_args(env, start, **kw), page=PAGE, **over)
    return rec


def case50(env, text, name, cache, twins):
    """(summary, faults) of case `name`; `twins` caches each case's WF0 run (the claim's reference)."""
    if name not in twins:
        twins[name] = run50(env, wf0_text(), name, with_page=False)
    base = twins[name]
    rec = run50(env, text, name)
    faults = v50_run(rec, base, PAGE, env.R, env.S, SLUG, probes_50(env, rec, cache))
    start, over, argover = EXTRA_50.get(name, (name, {}, {}))
    sc = dict(SCENARIOS[start], **over)
    ok = isinstance(rec.ret, dict)
    summary = {"case": name, "want": wants_lint(base), "dashboard": argover.get("dashboard", sc.get("dashboard", "absent")),
               "truth": bool(sc.get("truth")), "strip": sc.get("strip", "good"), "lint": sc.get("lint", "pass"),
               "stopped_at": rec.ret.get("stopped_at") if ok else None}
    return summary, faults


def v50_floor(sums):
    """What the sweep must cover (the claim's Scope), read from the WF0 twins and the scenario table, so it reads the same for any build."""
    names = [s["case"] for s in sums]
    if sorted(names) != sorted(CASES_50):
        return [f"floor: the sweep ran the cases {sorted(set(names) ^ set(CASES_50))} off the Scope's {len(CASES_50)}"]
    bad = []
    want = [s for s in sums if s["want"]]
    if {s["case"] for s in sums if not s["want"]} != set(STOPS_50):
        bad.append(f"floor: the cases where WF0 never reaches the match phase are {sorted(s['case'] for s in sums if not s['want'])}, "
                   f"not {sorted(STOPS_50)}")
    if len(want) < 25:
        bad.append(f"floor: only {len(want)} cases reach the match phase in WF0 (the floor is 25)")
    for v, least in ((False, 3), (True, 1), ("absent", 20)):
        n = sum(1 for s in want if s["dashboard"] is v or (v == "absent" and s["dashboard"] == "absent"))
        if n < least:
            bad.append(f"floor: only {n} cases that reach the match phase give dashboard {v} (the floor is {least})")
    if sum(1 for s in want if s["truth"]) < 2:
        bad.append("floor: fewer than 2 cases that reach the match phase give the truth arg")
    miss = sorted(set(STRIP_KINDS_50) - {s["strip"] for s in want})
    if miss:
        bad.append(f"floor: no case that reaches the match phase answers the strip with {miss}")
    miss = sorted(set(LINT_KINDS_50) - {s["lint"] for s in want})
    if miss:
        bad.append(f"floor: no case that reaches the match phase answers the lint gate with {miss}")
    return bad


def sweep_50(env, text):
    """[(summary, faults)] for every case of the Scope."""
    cache, twins = {}, {}
    return [case50(env, text, name, cache, twins) for name in CASES_50]


def targeted_50(env, text, targets):
    cache, twins = {}, {}
    return [case50(env, text, name, cache, twins) for name in targets]


def faults_50(out, item=None):
    """The run faults first (they name what the workflow does wrong), the floor faults last (they name what the sweep missed); with
    `item`, only the run faults of that item of the claim."""
    bad = []
    for s, fs in out:
        bad += [f"[{s['case']}] {f}" for f in fs if item is None or f.startswith(f"item {item}:")]
    return bad + v50_floor([s for s, _ in out])


@pytest.fixture(scope="session")
def sweep50_checkout(tmp_path_factory, runner):
    env = Env(tmp_path_factory.mktemp("sw50a"), tmp_path_factory.mktemp("sw50as"), runner)
    return sweep_50(env, checkout_text())


@pytest.fixture(scope="session")
def sweep50_sample(tmp_path_factory, runner):
    env = Env(tmp_path_factory.mktemp("sw50b"), tmp_path_factory.mktemp("sw50bs"), runner)
    return sweep_50(env, build_sample(wf0_text()))


ARGV_50 = "item 3: the argv of the lint call (an R with the claim's five entries)"
B_O_50 = {  # seeded variant -> (the cases it must turn red on, a stable part of the fault text)
    "phase_after_match": (["all_pass"], "item 1: phase('Dashboard match') comes before the gate:dashboard-lint:strip call"),
    "only_dashboard": (["dash_false_pass", "all_resumed_dash_false", "dash_false_truth"], "item 1: phase('Dashboard lint') is never called"),
    "strip_slug": (["all_pass"], "item 2: the argv of the strip call"),
    "strip_exit_only": (["strip_ok_false", "strip_other_out", "strip_out_missing"], "item 2: a bad strip answer"),
    "strip_error_name": (["strip_fail"], "item 2: after a bad strip answer"),
    "strip_no_return": (["strip_fail"], "item 2: after a bad strip answer the run makes the further agent call"),
    "force": (["all_pass"], "item 3: the lint command holds --force"),
    "design_inputs": (["all_pass"], "item 3: the lint command holds the design-doc fragment 0 times"),
    "page_input": (["all_pass"], ARGV_50),
    "frag_no_file_test": (["all_pass"], ARGV_50),
    "frag_reverse": (["all_pass"], ARGV_50),
    "void_ignores_stage": (["lint_void_stage"], "item 3: a void lint answer"),
    "lint_exit_ignored": (["lint_fail"], "item 3: a lint exit 1 is followed by"),
    "lint_always_stops": (["all_pass"], "item 3: a lint exit 0 is not followed by phase('Dashboard match')"),
    "spec_page_input": (["all_pass"], "item 4: an argv word of the gate:spec prompt equals the page"),
    "copy_not_input": (["all_pass"], ARGV_50),
    "checker_sh": (["all_pass"], ARGV_50),
    "lint_in_tail": (["all_pass", "both_pass"], "item 1: a gate:dashboard-match call comes before the gate:dashboard-lint:strip call"),
}
ITEMS_50 = [pytest.param(1, id="item1_placement"), pytest.param(2, id="item2_the_strip"), pytest.param(3, id="item3_the_gate"),
            pytest.param(4, id="item4_the_spec_box_keeps_its_words"),
            pytest.param(6, id="item6_infra_and_codebase_keep_their_place")]


# ---- C-DASH-50: the stub-runtime tests -----------------------------------------------------------------------------------
@pytest.mark.parametrize("item", ITEMS_50)
def test_c_dash_50_checkout_runs_the_lint_phase_between_inspection_and_match(item, sweep50_checkout):
    """C-DASH-50: items 1 to 4 and 6. With build_page given, the checkout workflow calls phase('Dashboard lint') exactly when WF0 calls
    phase('Dashboard match'), makes the strip call and then the gate call with the options, prompts and argv of the claim, stops
    where it says and keeps the Spec box's words, over the 24 scenarios of the Scope and 26 more (dashboard true and false, every
    bad strip answer, every lint answer, the infra and codebase phases beside each). Items 1 to 3 are red until the build step adds the phase;
    item 6 reads the infra and codebase calls against the lint phase and is green on a run with no lint phase and no stop. Item 4 is green today: the
    checkout is WF0, so the Spec box keeps its words, and it stays green only while a build leaves that box alone."""
    faults = faults_50(sweep50_checkout, item)
    assert not faults, brief(faults)


def test_c_dash_50_control_sample_build_passes_every_run(sweep50_sample):
    """C-DASH-50: green control. The sample build (WF0 plus the claims' build_page) passes items 1 to 4 on every run of the sweep,
    floor included, so the verdict can say yes."""
    faults = faults_50(sweep50_sample)
    assert not faults, brief(faults)


@pytest.mark.parametrize("mutant", sorted(B_O_50))
def test_c_dash_50_seeded_variants_fail(mutant, env):
    """C-DASH-50: B_o. A build that runs the phase after dashboard-match (case a), only when dashboard is true (b), passes --force
    (g, p), adds the design entries as inputs (h), passes the page in place of the copy (q) or judges the strip by its exit alone
    (d), and the further faults of cases c, e, f, i, j, k, l, n and r, turn the named runs red, for the named reason."""
    targets, why = B_O_50[mutant]
    out = targeted_50(env, build_sample(wf0_text(), (mutant,)), targets)
    for s, fs in out:
        assert fs, f"the variant {mutant} passed the run {s['case']}"
    assert any(why in f for _, fs in out for f in fs), f"the variant {mutant} failed for another reason than {why!r}: {out[0][1]}"


def test_c_dash_50_checkout_meta_phases_2_is_the_lint_entry(runner):
    """C-DASH-50: item 1, last sentence. meta.phases[2] of the checkout workflow holds exactly the keys title and detail, title
    'Dashboard lint' and a non-empty string detail. Red until the build step adds the entry."""
    faults = v50_meta(runner.meta_of(checkout_text()))
    assert not faults, brief(faults)


def test_c_dash_50_meta_control_and_seeded_variant(runner):
    """C-DASH-50: item 1, last sentence, B_o. The sample build passes the meta check; the one that puts the entry at index 3
    (case o) fails it, for the title of phases[2]."""
    assert v50_meta(runner.meta_of(build_sample(wf0_text()))) == []
    faults = v50_meta(runner.meta_of(build_sample(wf0_text(), ("meta_index3",))))
    assert any("item 1: meta.phases[2].title is 'Dashboard match'" in f for f in faults), faults


def test_c_dash_50_verdict_meta_says_no():
    """C-DASH-50: item 1, the verdict itself. Hand-made meta objects: the entry with exactly title and detail passes; a missing
    entry, an extra key, a missing, empty or non-string detail and another title each fail."""
    ok = {"title": "Dashboard lint", "detail": "the lint phase"}
    mk = lambda e: {"phases": [{"title": "Spec", "detail": "s"}, {"title": "Spec inspection", "detail": "i"}, e,  # noqa: E731
                               {"title": "Dashboard match", "detail": "m"}, {"title": "Truth", "detail": "t"}]}
    assert v50_meta(mk(ok)) == []
    for name, bad in (("no meta", None), ("no phases", {}), ("two entries", {"phases": [ok, ok]}), ("extra key", mk(dict(ok, extra=1))),
                      ("no detail", mk({"title": "Dashboard lint"})), ("empty detail", mk(dict(ok, detail=""))),
                      ("detail 5", mk(dict(ok, detail=5))), ("detail null", mk(dict(ok, detail=None))),
                      ("title lower case", mk(dict(ok, title="dashboard lint"))), ("title match", mk(dict(ok, title="Dashboard match"))),
                      ("entry a string", mk("Dashboard lint"))):
        assert v50_meta(bad), f"the meta verdict passed {name}"


def test_c_dash_50_verdict_strip_schema_says_no():
    """C-DASH-50: item 2, the verdict itself. The strip schema must be type object with exactly the properties process_exit, ok
    and out and required ['process_exit']; hand-made schemas that miss one part each fail."""
    good = {"type": "object", "properties": {"process_exit": {"type": "integer"}, "ok": {"type": "boolean"}, "out": {"type": "string"}},
            "required": ["process_exit"]}
    assert v50_strip_schema(good) == ""
    props = good["properties"]
    for name, bad in (("none", None), ("a list", []), ("empty", {}), ("type array", dict(good, type="array")),
                      ("no out", dict(good, properties={k: v for k, v in props.items() if k != "out"})),
                      ("a changed key", dict(good, properties=dict(props, changed={"type": "boolean"}))),
                      ("required with ok", dict(good, required=["process_exit", "ok"])), ("required empty", dict(good, required=[])),
                      ("no required", {k: v for k, v in good.items() if k != "required"})):
        assert v50_strip_schema(bad), f"the strip schema verdict passed {name}"


def test_c_dash_50_verdict_void_and_kept_entry_say_no():
    """C-DASH-50: item 3, the verdict itself. isVoid for stage dashboard-lint and mode checker: a good answer is no void; no
    object, no exit, exit != process_exit (a bool counts as no number) and another slug, stage or mode each void it. A kept answer
    becomes one phases entry with null for a missing error."""
    ok = {"process_exit": 0, "exit": 0, "slug": SLUG, "stage": "dashboard-lint", "mode": "checker", "skipped": False, "status": "pass", "row_id": 7}
    assert not is_void_50(ok, SLUG)
    assert not is_void_50(dict(ok, exit=1, process_exit=1), SLUG)
    assert not is_void_50(dict(ok, exit=True, process_exit=True), SLUG)
    for name, bad in (("null", None), ("string", "x"), ("list", []), ("empty", {}), ("no exit", {k: v for k, v in ok.items() if k != "exit"}),
                      ("exit != process_exit", dict(ok, process_exit=1)), ("a bool for 1", dict(ok, exit=True, process_exit=1)),
                      ("another stage", dict(ok, stage="dashboard-match")), ("another mode", dict(ok, mode="inspection")),
                      ("another slug", dict(ok, slug="other"))):
        assert is_void_50(bad, SLUG), f"isVoid passed {name}"
    assert kept_entry_50(ok) == {"phase": "dashboard-lint", "row_id": 7, "status": "pass", "skipped": False, "error": None}
    assert kept_entry_50({"row_id": None, "status": None, "skipped": True, "error": "x"}) == {
        "phase": "dashboard-lint", "row_id": None, "status": None, "skipped": True, "error": "x"}


# ---- C-DASH-50 item 5: the live cases a to g (claims 0.1, 0.2, 0.13); E3: rows, the copy and the wrapper log read from disk ---------
LIVE_LETTERS_50 = "abcdefg"
TWO_RUN_50 = "cdef"  # the cases that run twice, with the edit of the case between the runs
ELEM_ID_50 = "Q-ELEM-9"  # an element id that no design doc holds; it matches [A-Z][A-Z0-9]*(-[A-Z0-9]+)+ (R-DASH-13)
NEW_DOC_50 = "docs/design/acme-new.md"  # a design doc that no `design` entry names and that holds no element heading
LIVE_IDS_50 = {"a": "a_unknown_element_stops_the_run", "b": "b_first_run_writes_a_dashboard_py_row", "c": "c_unchanged_second_run_skips",
               "d": "d_byte_outside_the_region_gives_a_new_row", "e": "e_data_only_refresh_still_skips",
               "f": "f_new_design_doc_gives_a_new_row", "g": "g_markers_removed_stops_with_strip_failed"}
LIVE_PARAMS_50 = [pytest.param(k, id=v) for k, v in LIVE_IDS_50.items()]
STRIP_FAILED_50 = {"phase": "dashboard-lint", "row_id": None, "status": None, "skipped": False, "error": "strip_failed"}
RUN_KEYS_50 = {"threw", "stopped_at", "entries", "last", "labels", "calls", "rows"}


def trim_row_50(r):
    """The keys of a ledger row that the live verdict reads (no timestamp, no hash: an observation reads the same from run to run)."""
    return {k: r.get(k) for k in ("op", "id", "slug", "stage", "checker", "status")}


def lint_rows_50(rows):
    """The dashboard-lint rows: `op` gate and `stage` dashboard-lint (claims 0.13)."""
    return [r for r in rows if r.get("op") == "gate" and r.get("stage") == "dashboard-lint"]


def lint_calls_50(calls, S):
    """The wrapper calls that run dashboard.py itself with --lint: the first two arguments are -I and S/dashboard.py (claim 50, item 5).
    The outer gate_phase.py call holds --lint too, but its first two arguments are -I and S/gate_phase.py, so it never counts."""
    return [c for c in calls if c[:2] == ["-I", S + "/dashboard.py"] and "--lint" in c]


def run_obs_50(env, rec, lg, n0):
    """What one live run leaves behind: the thrown message, stopped_at, the dashboard-lint entries, the last phases entry and the agent
    labels of the recording (E2); the wrapper calls after the first n0 and the ledger rows read from disk, trimmed (E3). No relay
    answer is stored (T5: rows and skips come from the ledger and the log, never from an answer)."""
    ret = rec.ret if isinstance(rec.ret, dict) else {}
    phases = ret.get("phases") if isinstance(ret.get("phases"), list) else []
    return {"threw": rec.threw, "stopped_at": ret.get("stopped_at"),
            "entries": [e for e in phases if isinstance(e, dict) and e.get("phase") == "dashboard-lint"],
            "last": phases[-1] if phases else None, "labels": rec.labels(),
            "calls": wrapper_calls(lg)[n0:], "rows": [trim_row_50(r) for r in read_rows(env)]}


def put_page(env, b):
    with open(os.path.join(env.R, PAGE), "wb") as f:
        f.write(b)


def add_shape_50(page):
    """The page with one shape added before BEGIN: an element with a data-element attribute that no design doc holds (R-DASH-13)."""
    assert page.count(BEGIN) == 1 and page.count(END) == 1, "the page holds no single marker pair"
    return page.replace(BEGIN, f'<div data-element="{ELEM_ID_50}"></div>\n'.encode("ascii") + BEGIN)


def flip_byte_50(page):
    """The page with one byte outside the data region changed (a line feed before BEGIN, else one after END, becomes a space); a page
    with no single marker pair or no line feed outside the region FAILS the test."""
    assert page.count(BEGIN) == 1 and page.count(END) == 1, "the page holds no single marker pair"
    i, j = page.index(BEGIN), page.index(END) + len(END)
    k = page.rfind(b"\n", 0, i)
    if k < 0:
        k = page.find(b"\n", j)
    assert k >= 0, "the page holds no line feed outside the data region to change"
    return page[:k] + b" " + page[k + 1:]


def drop_markers_50(page):
    """The page with both markers removed."""
    assert page.count(BEGIN) == 1 and page.count(END) == 1, "the page holds no single marker pair"
    return page.replace(BEGIN, b"").replace(END, b"")


def data_only_refresh_50(env):
    """A refresh that changes only the data block: one more real row of another slug, then `dashboard.py` in write mode over both slugs.
    The page changes, its strip does not (both asserted); a refresh that cannot run FAILS the test."""
    before = read_page(env)
    ledger(env, "--slug", "other", "gate", "--stage", "spec", "--checker", "spec_check.py", "--status", "pass", "--input", SPEC)
    p = run_child(env, [sys.executable, "-I", os.path.join(env.S, "dashboard.py"), "--repo", env.R, "--page", PAGE,
                        "--slug", SLUG, "--slug", "other"])
    assert p.returncode == 0, f"the refresh over two slugs exited {p.returncode}: {p.stderr.decode(errors='replace')[:300]}"
    after = read_page(env)
    assert after != before, "the refresh over two slugs left the page as it was (the case wants the data block to change)"
    assert strip(after) == strip(before), "the refresh over two slugs changed the page outside its data region"


def first_edit_50(env, letter):
    """The edit before run 1: a adds one shape that names an unknown element, g removes both markers; the other cases keep the copy."""
    if letter == "a":
        put_page(env, add_shape_50(read_page(env)))
    elif letter == "g":
        put_page(env, drop_markers_50(read_page(env)))


def between_edit_50(env, letter):
    """The edit between run 1 and run 2: d changes one byte outside the region, e refreshes only the data block, f adds a design doc
    that no `design` entry names; c changes nothing."""
    if letter == "d":
        put_page(env, flip_byte_50(read_page(env)))
    elif letter == "e":
        data_only_refresh_50(env)
    elif letter == "f":
        with open(os.path.join(env.R, NEW_DOC_50), "w", encoding="utf-8") as f:
            f.write("acme design doc\n")


def live_obs_50(env, text, letter):
    """The observation of live case `letter` of item 5: a fresh R whose starter copy lints clean (prep_repo asserts it first), the edit
    of the case, then one run (a, b, g) or two (c to f) of the workflow `text` over the ledger-backed driver with a logging
    `python3` first on PATH. {copy_before, runs: [run_obs_50]}; copy_before is read before any edit."""
    prep_repo(env)
    lg = py_wrapper(env, True)[1]
    copy = os.path.join(env.R, ".truth", "dashboard-lint", "page-stripped.html")
    obs = {"copy_before": os.path.exists(copy), "runs": []}
    first_edit_50(env, letter)
    names = ["all_pass", "all_resumed_dash_true_nomatch"]
    for i in range(2 if letter in TWO_RUN_50 else 1):
        if i == 1:
            between_edit_50(env, letter)
        n0 = len(wrapper_calls(lg))
        rec, _ = run_live(env, text, names[i], log_calls=True)
        obs["runs"].append(run_obs_50(env, rec, lg, n0))
    return obs


def v50_live(letter, obs, S):
    """The faults of live case `letter` of item 5 over its observation; each starts `item 5 (<letter>):`."""
    tag = f"item 5 ({letter}):"
    runs = obs.get("runs") if isinstance(obs, dict) else None
    want = 2 if letter in TWO_RUN_50 else 1
    if not isinstance(runs, list) or len(runs) != want:
        return [f"{tag} the observation holds {len(runs) if isinstance(runs, list) else 'no'} run(s), {want} wanted"]
    for i, r in enumerate(runs, 1):
        if r.get("threw") is not None:
            return [f"{tag} run {i} threw {r['threw']!r}"]
    bad = []
    r1 = runs[0]
    rows1 = lint_rows_50(r1["rows"])
    st1 = [r.get("status") for r in rows1]
    if letter == "a":
        if r1.get("stopped_at") != "dashboard-lint":
            bad.append(f"{tag} the run returns stopped_at {r1.get('stopped_at')!r}, not 'dashboard-lint'")
        if st1 != ["fail"]:
            bad.append(f"{tag} the ledger holds the dashboard-lint rows {st1}, ['fail'] is wanted")
        n = sum(1 for r in r1["rows"] if r.get("op") == "gate" and r.get("stage") == "dashboard-match")
        if n:
            bad.append(f"{tag} the ledger holds {n} dashboard-match row(s), none is wanted")
    elif letter == "b":
        if obs.get("copy_before") is not False:
            bad.append(f"{tag} a copy sat on disk before the first run, the case wants none")
        if len(rows1) != 1:
            bad.append(f"{tag} the ledger holds {len(rows1)} dashboard-lint row(s), one is wanted")
        elif rows1[0].get("checker") != "dashboard.py":
            bad.append(f"{tag} the dashboard-lint row's checker is {rows1[0].get('checker')!r}, not 'dashboard.py'")
    elif letter == "g":
        if r1.get("stopped_at") != "dashboard-lint":
            bad.append(f"{tag} the run returns stopped_at {r1.get('stopped_at')!r}, not 'dashboard-lint'")
        if r1.get("last") != STRIP_FAILED_50:
            bad.append(f"{tag} the last phases entry is {r1.get('last')!r}, not {STRIP_FAILED_50!r}")
        labels = r1.get("labels") or []
        if STRIP_LABEL not in labels:
            bad.append(f"{tag} the run made no {STRIP_LABEL} call")
        else:
            extra = [x for x in labels[labels.index(STRIP_LABEL) + 1:] if x != BP]
            if extra:
                bad.append(f"{tag} the run makes the call(s) {extra} after the strip failed, only the end refresh {BP} is allowed")
        if LINT_LABEL in labels:
            bad.append(f"{tag} the run makes a {LINT_LABEL} call after the strip failed")
        if rows1:
            bad.append(f"{tag} the ledger holds {len(rows1)} dashboard-lint row(s), none is wanted")
    else:
        if st1 != ["pass"]:
            bad.append(f"{tag} run 1 leaves the dashboard-lint rows {st1}, ['pass'] is wanted")
        k = len(lint_calls_50(r1["calls"], S))
        if k != 1:
            bad.append(f"{tag} run 1 makes {k} dashboard.py --lint call(s), one is wanted")
        r2 = runs[1]
        es = r2.get("entries")
        n = len(lint_rows_50(r2["rows"]))
        k = len(lint_calls_50(r2["calls"], S))
        if letter in "ce":  # nothing that the lint reads changed: a skip, no new row, no checker call
            if not (isinstance(es, list) and len(es) == 1 and es[0].get("skipped") is True):
                bad.append(f"{tag} run 2 keeps the dashboard-lint entries {es!r}, one entry with skipped true is wanted")
            if n != 1:
                bad.append(f"{tag} run 2 leaves {n} dashboard-lint row(s), one is wanted")
            if k:
                bad.append(f"{tag} run 2 makes {k} dashboard.py --lint call(s), none is wanted")
        else:  # d, f: what the lint reads changed: a new row from a real checker call
            if not (isinstance(es, list) and len(es) == 1 and es[0].get("skipped") is False):
                bad.append(f"{tag} run 2 keeps the dashboard-lint entries {es!r}, one entry with skipped false is wanted")
            if n != 2:
                bad.append(f"{tag} run 2 leaves {n} dashboard-lint row(s), 2 are wanted")
            if k != 1:
                bad.append(f"{tag} run 2 makes {k} dashboard.py --lint call(s), one is wanted")
    return bad


def live_case_50(tpf, runner, text, letter):
    """The faults of live case `letter` over a fresh T (R, S, work folder, spy folder)."""
    env = fresh_env(tpf, runner, "l50" + letter)
    return v50_live(letter, live_obs_50(env, text, letter), env.S)


LIVE_B_O_50 = {  # seeded variant -> (the live case it must turn red, a stable part of the fault text)
    "force": ("c", "item 5 (c): run 2 makes"),
    "design_inputs": ("f", "item 5 (f): run 2 leaves"),
    "page_input": ("e", "item 5 (e): run 2 keeps the dashboard-lint entries"),
    "copy_not_input": ("d", "item 5 (d): run 2 leaves"),
    "lint_exit_ignored": ("a", "item 5 (a): the run returns stopped_at"),
    "strip_no_return": ("g", "item 5 (g): the last phases entry"),
    "strip_error_name": ("g", "item 5 (g): the last phases entry"),
    "checker_sh": ("b", "item 5 (b): the dashboard-lint row's checker"),
}


@pytest.mark.parametrize("letter", LIVE_PARAMS_50)
def test_c_dash_50_live_checkout(letter, tmp_path_factory, runner):
    """C-DASH-50: item 5, live cases a to g (E3). The checkout workflow, the ledger-backed driver, the real scripts of S, the starter
    copy at P and a fresh repo per case whose `--lint` over that copy exits 0 (asserted first): (a) one shape that names an element no
    design doc holds stops the run at dashboard-lint with a failed row and no dashboard-match row; (b) a first run with no copy on disk
    writes a dashboard-lint row whose checker is dashboard.py; (c) an unchanged second run skips with no checker call; (d) a changed
    byte outside the data region gives a new row; (e) a refresh that changes only the data block keeps the skip; (f) a new design doc
    that no `design` entry names gives a new row; (g) a page with its markers removed stops with strip_failed and no row. Fails today:
    no dashboard.py, no starter page, no lint phase (red by design until the build step lands)."""
    faults = live_case_50(tmp_path_factory, runner, checkout_text(), letter)
    assert not faults, brief(faults)


@pytest.mark.parametrize("letter", LIVE_PARAMS_50)
def test_c_dash_50_live_control_sample_build_passes_every_case(letter, tmp_path_factory, runner):
    """C-DASH-50: green control of the live cases. The sample build (WF0 plus the claims' build_page) passes live case a to g through
    the real scripts, so the live verdict can say yes. Fails today for the one reason the live cases fail: no dashboard.py and no
    starter page (red by design until the build step lands)."""
    faults = live_case_50(tmp_path_factory, runner, build_sample(wf0_text()), letter)
    assert not faults, brief(faults)


@pytest.mark.parametrize("mutant", sorted(LIVE_B_O_50))
def test_c_dash_50_live_seeded_variants_fail(mutant, tmp_path_factory, runner):
    """C-DASH-50: B_o of the live cases. A build that passes --force (c, p), adds the design entries as inputs in place of the
    fragment (f), passes the page in place of the copy (e, q), passes the spec in place of the copy (d), ignores a lint exit 1 (a),
    drops the stop after a bad strip or names its error otherwise (g) or runs the lint through `sh` (b, m) turns the named live
    case red, for the reason named. Fails today for the one reason the live cases fail (no dashboard.py): red by design."""
    letter, why = LIVE_B_O_50[mutant]
    faults = live_case_50(tmp_path_factory, runner, build_sample(wf0_text(), (mutant,)), letter)
    assert faults, f"the variant {mutant} passed the live case {letter}"
    assert any(why in f for f in faults), f"the variant {mutant} failed for another reason than {why!r}: {brief(faults)}"


# ---- C-DASH-50 item 5: the edits, the reader and the verdict on hand-made observations (green today: no dashboard.py needed) ----
S0 = "/abs/s"
R0 = "/abs/r"
COPY_50 = ".truth/dashboard-lint/page-stripped.html"
HEAD_LABELS_50 = ["gate:spec", BP, "gate:spec-inspection:resume", "inspect:spec", "gate:spec-inspection", BP]
DEFAULT_CHECKER_50 = {"spec": "spec_check.py", "spec-inspection": "inspection", "dashboard-lint": "dashboard.py",
                      "dashboard-match": "dashboard_match.py"}


def row_50(i, stage, status="pass", checker=None):
    return {"op": "gate", "id": i, "slug": SLUG, "stage": stage, "checker": checker or DEFAULT_CHECKER_50[stage], "status": status}


def entry_50(row_id, skipped=False, status="pass"):
    return {"phase": "dashboard-lint", "row_id": row_id, "status": status, "skipped": skipped, "error": None}


def calls_50(inner=True):
    """A wrapper log of one run: a refresh, the strip call, the outer gate_phase.py call (it holds --lint too), the inner dashboard.py
    --lint call (only when the checker ran) and the end refresh."""
    refresh = ["-I", S0 + "/dashboard.py", "--repo", R0, "--page", PAGE, "--slug", SLUG]
    strip_call = ["-I", S0 + "/dashboard.py", "--repo", R0, "--page", PAGE, "--emit-stripped"]
    outer = ["-I", S0 + "/gate_phase.py", "--repo", R0, "--slug", SLUG, "--stage", "dashboard-lint", "--input", COPY_50, "--",
             "python3", "-I", S0 + "/dashboard.py", "--repo", R0, "--page", PAGE, "--lint"]
    inner_call = ["-I", S0 + "/dashboard.py", "--repo", R0, "--page", PAGE, "--lint"]
    return [refresh, strip_call, outer] + ([inner_call] if inner else []) + [refresh]


def mkrun_50(rows, entries, calls, stopped=None, last=None, labels=None):
    return {"threw": None, "stopped_at": stopped, "entries": entries, "last": last,
            "labels": labels if labels is not None else HEAD_LABELS_50 + [STRIP_LABEL, LINT_LABEL, BP], "calls": calls, "rows": rows}


def good_obs_50(letter):
    """The observation of a correct build for live case `letter`."""
    head = [row_50(1, "spec"), row_50(2, "spec-inspection")]
    run1 = mkrun_50(head + [row_50(3, "dashboard-lint"), row_50(4, "dashboard-match")], [entry_50(3)], calls_50())
    if letter == "a":
        fail = entry_50(3, status="fail")
        return {"copy_before": False, "runs": [mkrun_50(head + [row_50(3, "dashboard-lint", "fail")], [fail], calls_50(),
                                                        stopped="dashboard-lint", last=fail)]}
    if letter == "b":
        return {"copy_before": False, "runs": [run1]}
    if letter in "ce":  # run 2: a skip, no new lint row, no dashboard.py --lint call (the outer call holds --lint and never counts)
        return {"copy_before": False, "runs": [run1, mkrun_50(run1["rows"] + [row_50(5, "dashboard-match")], [entry_50(3, skipped=True)],
                                                              calls_50(inner=False))]}
    if letter in "df":  # run 2: a new lint row from one real checker call
        return {"copy_before": False, "runs": [run1, mkrun_50(run1["rows"] + [row_50(5, "dashboard-lint"), row_50(6, "dashboard-match")],
                                                              [entry_50(5)], calls_50())]}
    calls = [calls_50()[0], calls_50()[1]]  # g: the refresh and the strip call only
    return {"copy_before": False, "runs": [mkrun_50(head, [STRIP_FAILED_50], calls, stopped="dashboard-lint", last=STRIP_FAILED_50,
                                                    labels=HEAD_LABELS_50 + [STRIP_LABEL, BP])]}


def _run(o, i):
    return o["runs"][i - 1]


BREAKS_50 = [  # (letter, name, an in-place edit of a copy of the good observation, a part of the fault text it must draw)
    ("a", "stopped_at none", lambda o: _run(o, 1).update(stopped_at=None), "item 5 (a): the run returns stopped_at None, not 'dashboard-lint'"),
    ("a", "a dashboard-match row", lambda o: _run(o, 1)["rows"].append(row_50(9, "dashboard-match")),
     "item 5 (a): the ledger holds 1 dashboard-match row(s), none is wanted"),
    ("a", "a passing lint row", lambda o: _run(o, 1)["rows"][-1].update(status="pass"),
     "item 5 (a): the ledger holds the dashboard-lint rows ['pass'], ['fail'] is wanted"),
    ("a", "no lint row", lambda o: _run(o, 1)["rows"].pop(),
     "item 5 (a): the ledger holds the dashboard-lint rows [], ['fail'] is wanted"),
    ("b", "checker gate_phase.py", lambda o: _run(o, 1)["rows"][2].update(checker="gate_phase.py"),
     "item 5 (b): the dashboard-lint row's checker is 'gate_phase.py', not 'dashboard.py'"),
    ("b", "checker sh", lambda o: _run(o, 1)["rows"][2].update(checker="sh"),
     "item 5 (b): the dashboard-lint row's checker is 'sh', not 'dashboard.py'"),
    ("b", "two lint rows", lambda o: _run(o, 1)["rows"].append(row_50(9, "dashboard-lint")),
     "item 5 (b): the ledger holds 2 dashboard-lint row(s), one is wanted"),
    ("b", "no lint row", lambda o: _run(o, 1)["rows"].pop(2), "item 5 (b): the ledger holds 0 dashboard-lint row(s), one is wanted"),
    ("b", "a copy before the run", lambda o: o.update(copy_before=True), "item 5 (b): a copy sat on disk before the first run"),
    ("b", "copy_before missing", lambda o: o.pop("copy_before"), "item 5 (b): a copy sat on disk before the first run"),
    ("c", "a lint call in run 2", lambda o: _run(o, 2).update(calls=calls_50()), "item 5 (c): run 2 makes 1 dashboard.py --lint call(s), none is wanted"),
    ("c", "run 2 not skipped", lambda o: _run(o, 2)["entries"][0].update(skipped=False), "item 5 (c): run 2 keeps the dashboard-lint entries"),
    ("c", "run 2 adds a row", lambda o: _run(o, 2)["rows"].append(row_50(9, "dashboard-lint")),
     "item 5 (c): run 2 leaves 2 dashboard-lint row(s), one is wanted"),
    ("c", "run 2 keeps no entry", lambda o: _run(o, 2).update(entries=[]), "item 5 (c): run 2 keeps the dashboard-lint entries []"),
    ("c", "run 2 keeps two entries", lambda o: _run(o, 2)["entries"].append(entry_50(3, skipped=True)),
     "item 5 (c): run 2 keeps the dashboard-lint entries"),
    ("c", "run 1 fails the lint", lambda o: _run(o, 1)["rows"][2].update(status="fail"),
     "item 5 (c): run 1 leaves the dashboard-lint rows ['fail'], ['pass'] is wanted"),
    ("c", "run 1 makes no checker call", lambda o: _run(o, 1).update(calls=calls_50(inner=False)),
     "item 5 (c): run 1 makes 0 dashboard.py --lint call(s), one is wanted"),
    ("d", "run 2 adds no row", lambda o: _run(o, 2)["rows"].pop(-2), "item 5 (d): run 2 leaves 1 dashboard-lint row(s), 2 are wanted"),
    ("d", "run 2 skipped", lambda o: _run(o, 2)["entries"][0].update(skipped=True), "item 5 (d): run 2 keeps the dashboard-lint entries"),
    ("d", "run 2 makes no checker call", lambda o: _run(o, 2).update(calls=calls_50(inner=False)),
     "item 5 (d): run 2 makes 0 dashboard.py --lint call(s), one is wanted"),
    ("e", "a lint call in run 2", lambda o: _run(o, 2).update(calls=calls_50()), "item 5 (e): run 2 makes 1 dashboard.py --lint call(s), none is wanted"),
    ("e", "run 2 not skipped", lambda o: _run(o, 2)["entries"][0].update(skipped=False), "item 5 (e): run 2 keeps the dashboard-lint entries"),
    ("e", "run 2 adds a row", lambda o: _run(o, 2)["rows"].append(row_50(9, "dashboard-lint")),
     "item 5 (e): run 2 leaves 2 dashboard-lint row(s), one is wanted"),
    ("f", "run 2 adds no row", lambda o: _run(o, 2)["rows"].pop(-2), "item 5 (f): run 2 leaves 1 dashboard-lint row(s), 2 are wanted"),
    ("f", "run 2 skipped", lambda o: _run(o, 2)["entries"][0].update(skipped=True), "item 5 (f): run 2 keeps the dashboard-lint entries"),
    ("f", "run 2 makes no checker call", lambda o: _run(o, 2).update(calls=calls_50(inner=False)),
     "item 5 (f): run 2 makes 0 dashboard.py --lint call(s), one is wanted"),
    ("g", "the last entry is a lint entry", lambda o: _run(o, 1).update(last=entry_50(3)), "item 5 (g): the last phases entry is"),
    ("g", "the error is no_driver_answer", lambda o: _run(o, 1).update(last=dict(STRIP_FAILED_50, error="no_driver_answer")),
     "item 5 (g): the last phases entry is"),
    ("g", "a lint call after the strip", lambda o: _run(o, 1)["labels"].insert(-1, LINT_LABEL),
     "item 5 (g): the run makes a gate:dashboard-lint call after the strip failed"),
    ("g", "another call after the strip", lambda o: _run(o, 1)["labels"].insert(-1, "gate:dashboard-match"),
     "item 5 (g): the run makes the call(s) ['gate:dashboard-match'] after the strip failed"),
    ("g", "a lint row", lambda o: _run(o, 1)["rows"].append(row_50(9, "dashboard-lint", "fail")),
     "item 5 (g): the ledger holds 1 dashboard-lint row(s), none is wanted"),
    ("g", "stopped_at none", lambda o: _run(o, 1).update(stopped_at=None), "item 5 (g): the run returns stopped_at None"),
    ("g", "no strip call", lambda o: _run(o, 1).update(labels=[x for x in HEAD_LABELS_50]), "item 5 (g): the run made no gate:dashboard-lint:strip call"),
]
BREAK_PARAMS_50 = [pytest.param(b, id=f"{b[0]}_{b[1].replace(' ', '_')}") for b in BREAKS_50]


def copy_obs_50(o):
    """A deep copy of an observation (the file imports no `copy`)."""
    return json.loads(json.dumps(o))


@pytest.mark.parametrize("letter", LIVE_PARAMS_50)
def test_c_dash_50_live_verdict_passes_the_good_observation(letter):
    """C-DASH-50: item 5, the verdict itself (green today: it needs no dashboard.py). The observation of a correct build passes live
    case a to g, outer gate_phase.py call included in the log of the skipping runs (it holds --lint and never counts as a checker call)."""
    got = v50_live(letter, good_obs_50(letter), S0)
    assert got == [], got


@pytest.mark.parametrize("brk", BREAK_PARAMS_50)
def test_c_dash_50_live_verdict_says_no_to_each_break(brk):
    """C-DASH-50: item 5, the verdict itself (green today). The good observation of the case with one break (a wrong stop, a wrong
    checker, a skip that makes a call, a new row that does not come, a late call after a bad strip, ...) fails with the fault named."""
    letter, name, edit, why = brk
    o = good_obs_50(letter)
    broken = copy_obs_50(o)  # the edit runs on a copy: the good observation stays untouched
    edit(broken)
    got = v50_live(letter, broken, S0)
    assert any(why in f for f in got), f"{letter}/{name}: {got}"
    assert v50_live(letter, o, S0) == []


@pytest.mark.parametrize("letter", LIVE_PARAMS_50)
def test_c_dash_50_live_verdict_says_no_to_a_wrong_run_count_and_a_thrown_run(letter):
    """C-DASH-50: item 5, the verdict itself (green today). An observation with a run too many or too few, none, no object at all or a
    run that threw fails with one fault that says so (a check that cannot run FAILS, it never passes)."""
    o = good_obs_50(letter)
    want = len(o["runs"])
    extra = copy_obs_50(o)
    extra["runs"].append(copy_obs_50(o["runs"][0]))
    short = copy_obs_50(o)
    short["runs"].pop()
    for name, bad in (("one run more", extra), ("one run less", short), ("no runs key", {}), ("not an object", None), ("runs not a list", {"runs": 3})):
        got = v50_live(letter, bad, S0)
        assert len(got) == 1 and "run(s)" in got[0] and f"{want} wanted" in got[0], f"{name}: {got}"
    thrown = copy_obs_50(o)
    thrown["runs"][-1]["threw"] = "boom"
    got = v50_live(letter, thrown, S0)
    assert got == [f"item 5 ({letter}): run {len(thrown['runs'])} threw 'boom'"], got


def test_c_dash_50_wrapper_log_reader_counts_only_dashboard_lint_calls():
    """C-DASH-50: item 5, the checker-call reader (green today). Of a run's wrapper calls only the one whose first two arguments are
    -I and S/dashboard.py and that holds --lint counts: not the outer gate_phase.py call (it holds --lint too), the strip call, a
    refresh, a dashboard.py of another folder, a call with no -I or an empty call."""
    assert len(lint_calls_50(calls_50(), S0)) == 1
    assert lint_calls_50(calls_50(inner=False), S0) == []
    others = [["-I", "/abs/other/dashboard.py", "--lint"], ["--lint"], [], ["-I"], ["dashboard.py", "--lint"], ["-I", S0 + "/dashboard.py"]]
    assert lint_calls_50(others, S0) == []
    assert lint_calls_50([["-I", S0 + "/dashboard.py", "--page", PAGE, "--lint"]], S0) != []


def test_c_dash_50_run_observation_reads_rows_and_calls_from_disk(tmp_path):
    """C-DASH-50: item 5, the reader of a live run (green today). The rows come from the jsonl ledger of R, trimmed to six keys; the
    calls from the wrapper log after the first n0; the entries, the last entry and the labels from the recording. No relay answer is
    stored (T5), a missing ledger gives no rows and a run that returned no object gives a null stop and no entries."""
    class FakeEnv:  # only R is read
        R = str(tmp_path / "acme")
    os.makedirs(os.path.join(FakeEnv.R, ".truth"))
    rows = [dict(row_50(1, "dashboard-lint"), at="t0", input_hash="h", inputs="[]", report="{}"), dict(row_50(2, "spec"), model=None)]
    with open(os.path.join(FakeEnv.R, ".truth", "ledger.jsonl"), "w", encoding="utf-8") as f:
        f.write("".join(json.dumps(r) + "\n" for r in rows) + "\n")
    lg = str(tmp_path / "calls.log")
    with open(lg, "wb") as f:
        f.write(b"CALL\0-I\0a\0CALL\0-I\0b\0--lint\0CALL\0-I\0c\0")
    last = dict(STRIP_FAILED_50)
    ret = {"stopped_at": "dashboard-lint", "phases": [{"phase": "spec", "row_id": 2}, {"phase": "dashboard-lint", "row_id": 1}, last]}
    calls = [{"t": "phase", "title": "x"}, {"t": "agent", "opts": {"label": STRIP_LABEL}, "prompt": "p"}, {"t": "agent", "opts": {"label": BP}}]
    rec = Rec(calls, ["{}"] * 3, None, json.dumps(ret), "object")
    got = run_obs_50(FakeEnv, rec, lg, 1)
    assert set(got) == RUN_KEYS_50
    assert got["rows"] == [row_50(1, "dashboard-lint"), row_50(2, "spec")]
    assert got["calls"] == [["-I", "b", "--lint"], ["-I", "c"]]
    assert got["labels"] == [STRIP_LABEL, BP] and got["last"] == last and got["stopped_at"] == "dashboard-lint"
    assert got["entries"] == [{"phase": "dashboard-lint", "row_id": 1}, last] and got["threw"] is None
    nothing = run_obs_50(type("E", (), {"R": str(tmp_path / "none")}), Rec([], [], "boom", None, "undefined"), str(tmp_path / "no.log"), 0)
    assert nothing == {"threw": "boom", "stopped_at": None, "entries": [], "last": None, "labels": [], "calls": [], "rows": []}


def test_c_dash_50_live_page_edits_change_what_the_cases_say():
    """C-DASH-50: item 5, the edits of the live cases (green today). add_shape_50 adds one shape that names an element id of the
    claim's shape before BEGIN and nothing else; flip_byte_50 changes exactly one byte outside the data region and keeps the length
    and the region; drop_markers_50 removes both markers and nothing else; a page with no single marker pair, or none to change,
    FAILS the edit (never passes it unchanged)."""
    page = mk_page({"a": 1})
    added = add_shape_50(page)
    shape = b'<div data-element="Q-ELEM-9"></div>\n'
    assert added.count(shape) == 1 and added.replace(shape, b"") == page and added.index(shape) < added.index(BEGIN)
    assert re.fullmatch(r"[A-Z][A-Z0-9]*(-[A-Z0-9]+)+", ELEM_ID_50)
    flipped = flip_byte_50(page)
    diff = [i for i in range(len(page)) if page[i] != flipped[i]]
    assert len(flipped) == len(page) and len(diff) == 1 and region(flipped) == region(page) and strip(flipped) != strip(page)
    assert diff[0] < page.index(BEGIN) or diff[0] >= page.index(END) + len(END)
    after_only = BEGIN + END + b"\n"
    assert flip_byte_50(after_only) == BEGIN + END + b" "
    dropped = drop_markers_50(page)
    assert BEGIN not in dropped and END not in dropped and len(dropped) == len(page) - len(BEGIN) - len(END)
    assert dropped == page.replace(BEGIN, b"").replace(END, b"")
    for fn in (add_shape_50, flip_byte_50, drop_markers_50):
        for bad in (b"<p>none</p>\n", BEGIN + page, page + END):
            with pytest.raises(AssertionError):
                fn(bad)
    with pytest.raises(AssertionError, match="no line feed"):
        flip_byte_50(BEGIN + END)


# ---- C-DASH-50: the verdict of every kind of stored case (B_f) ---------------------------------------------------------------
def verdict_50_case(c, env, schemas, bases):
    """The faults of one stored case: kind meta (a stored meta object), live (a stored observation of a live case) or run (a stored
    recording with its argv probes, judged against the WF0 run `bases[c["base"]]` of the same scenario without build_page)."""
    if c["kind"] == "meta":
        return v50_meta(c["meta"])
    if c["kind"] == "live":
        return v50_live(c["letter"], c["obs"], env.S)
    return v50_run(rec_from_compact(c["rec"], schemas), rec_from_compact(bases[c["base"]], schemas), c["v"], env.R, env.S, SLUG, c["probes"])


def test_c_dash_50_known_bad_fixture_cases_all_fail(env):
    """C-DASH-50: B_f. The stored recordings of the claim's cases a to t (a lint phase after the match phase, no lint phase with dashboard
    false, a strip argv with --slug, a bad strip taken as good or failed under another error or followed by a gate call, a lint
    command with --force, the design entries as inputs, a folder or a reversed pair in the fragment's list, a void answer kept, a
    lint exit 1 followed by the match phase, a lint row whose checker is gate_phase.py, a page word in a Spec-box prompt, the meta
    entry at index 3, a second run that calls the checker, a data-only refresh followed by a new row and a lint exit 0 followed by
    a stop, a lint failure followed by an infra probe call, a lint phase after a codebase probe call) each fail the verdict for the reason named, and every control (sample runs, meta and live observations) passes it."""
    cases, controls, schemas = fixture_cases("C-DASH-50", env)
    bases = fixture_extra("C-DASH-50", "bases", env)
    check_fixture_cases("C-DASH-50", cases, controls, lambda c: verdict_50_case(c, env, schemas, bases), "abcdefghijklmnopqrst")
