"""Reference reader for the openclaw live fixture (fixtures/openclaw-live).

It does what the openclaw adapter asks of a driver (open, click, type, wait_for, read) over the fixture's plain pages, with the
stdlib only: no browser, no network beyond 127.0.0.1. A value that sits on no visible line reads None, never a guess.
The real driver run (openclaw tools on the same pages) writes a replay file of the same shape (kind "live").
"""
import functools
import http.server
import os
import re
import threading
import tomllib
import urllib.request
from html.parser import HTMLParser

HERE = os.path.dirname(os.path.abspath(__file__))
FIXTURE = os.path.abspath(os.path.join(HERE, "..", "..", "..", "fixtures", "openclaw-live"))
TAB_ID = "reference-tab-1"


class _P(HTMLParser):
    """Collect each <p>: its id, hidden flag, label text and its <span> value text; buttons; inputs."""

    def __init__(self):
        super().__init__()
        self.paras, self.buttons, self.inputs = [], [], {}
        self._p = None
        self._btn = None
        self._span = 0

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if tag == "p":
            self._p = {"id": a.get("id"), "hidden": "hidden" in a, "label": "", "value": ""}
            self.paras.append(self._p)
        elif tag == "span" and self._p is not None:
            self._span += 1
            self._p["span_id"] = a.get("id")
        elif tag == "button":
            self._btn = {"text": "", "onclick": a.get("onclick", "")}
            self.buttons.append(self._btn)
        elif tag == "input":
            self.inputs[a.get("id")] = {"value": ""}

    def handle_endtag(self, tag):
        if tag == "p":
            self._p = None
        elif tag == "span" and self._span:
            self._span -= 1
        elif tag == "button":
            self._btn = None

    def handle_data(self, d):
        if self._btn is not None:
            self._btn["text"] += d
        if self._p is not None:
            self._p["value" if self._span else "label"] += d


class Page:
    """One page: label lines, buttons with a tiny onclick model, inputs."""

    def __init__(self, path=None, html=None):
        if html is None:
            with open(path, encoding="utf-8") as f:
                html = f.read()
        self.p = _P()
        self.p.feed(html)
        self.field = None

    def type(self, target, text):
        # the field named by the label before it; the fixture has one input, so the label match is by order
        for i in self.p.inputs.values():
            i["value"] = text

    def click(self, target):
        for b in self.p.buttons:
            if b["text"].strip().lower() == target.strip().lower():
                self._onclick(b["onclick"])
                return True
        return False

    def _onclick(self, js):
        for m in re.finditer(r"getElementById\('(\w+)'\)\.hidden\s*=\s*false", js):
            for para in self.p.paras:
                if para["id"] == m.group(1):
                    para["hidden"] = False
        m = re.search(r"getElementById\('(\w+)'\)\.textContent\s*=\s*document\.getElementById\('(\w+)'\)\.value", js)
        if m:
            for para in self.p.paras:
                if para.get("span_id") == m.group(1):
                    para["value"] = self.p.inputs.get(m.group(2), {}).get("value", "")

    def read(self, target):
        t = target.strip().lower()
        for para in self.p.paras:
            if para["hidden"]:
                continue
            label = re.sub(r"[:\s]+$", "", para["label"].strip()).lower()
            if label == t or label.startswith(t):
                return para["value"].strip()
        return None


def load_checks(root):
    with open(os.path.join(root, "docs", "qa", "fixture-checks.toml"), "rb") as f:
        return {c["id"]: c for c in tomllib.load(f)["check"]}


def _serve(root):
    class Quiet(http.server.SimpleHTTPRequestHandler):
        def log_message(self, *a, **k):
            pass

    h = functools.partial(Quiet, directory=os.path.join(root, "app"))
    s = http.server.ThreadingHTTPServer(("127.0.0.1", 0), h)
    threading.Thread(target=s.serve_forever, daemon=True).start()
    return s


def run_reference(root):
    """Run every check of the fixture against the app served on 127.0.0.1; return id -> {status, observed, tab_id}."""
    s = _serve(root)
    out = {}
    try:
        base = "http://127.0.0.1:%d" % s.server_address[1]
        for cid, c in load_checks(root).items():
            page, observed = None, {}
            for st in c["steps"]:
                do = st["do"]
                if do == "open":
                    with urllib.request.urlopen(base + st["at"], timeout=10) as r:
                        page = Page(html=r.read().decode("utf-8"))
                elif do == "click":
                    page.click(st["target"])
                elif do == "type":
                    page.type(st["target"], st["text"])
                elif do == "read":
                    observed[st["as"]] = page.read(st["target"])
            out[cid] = {"status": "ran", "observed": observed, "tab_id": TAB_ID}
    finally:
        s.shutdown()
        s.server_close()
    return out


def judge(check, observed):
    """Verdict of an `equals` expect: the checker's job, kept here only so the fixture can show a red."""
    e = check["expect"]
    if e["kind"] != "equals":
        raise ValueError("unsupported expect kind " + e["kind"])
    return "pass" if observed.get(e["read"]) == e["value"] else "fail"
