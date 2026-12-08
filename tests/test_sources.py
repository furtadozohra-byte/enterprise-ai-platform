"""SOURCES.md (8 Dec 2026): every outside source the README links to is in the register, with phrases for the
weekly check or a note that it is a PDF checked by hand, and the register lists nothing the README no longer uses."""
import re
import urllib.request
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "security"))
from check_sources import register  # noqa: E402

NOT_SOURCES = ("https://github.com/furtadozohra-byte", "https://linkedin.com/in/zohrafurtado", "https://img.shields.io/")


def _readme_links() -> set:
    text = (ROOT / "README.md").read_text(encoding="utf-8")
    links = {u.rstrip(".,;") for u in re.findall(r"\]\((https?://[^)\s]+)\)", text)}
    return {u for u in links if not u.startswith(NOT_SOURCES)}


def test_every_readme_source_is_in_the_register_and_nothing_else():
    rows = register((ROOT / "SOURCES.md").read_text(encoding="utf-8"))
    listed = {r["url"] for r in rows}
    assert len(rows) == len(listed), "a source is listed twice"
    assert _readme_links() - listed == set(), "linked from the README but not in SOURCES.md"
    assert listed - _readme_links() == set(), "in SOURCES.md but no longer linked from the README"
    for r in rows:
        assert r["url"].startswith("https://"), r["url"]
        assert r["phrases"] or r["pdf"] or r["there"], f"{r['url']}: no phrase for the weekly check"
        assert not (r["phrases"] and (r["pdf"] or r["there"])), f"{r['url']}: checked by hand, not by phrase"


def test_the_source_check_passes_its_own_self_test():
    out = subprocess.run([sys.executable, str(ROOT / "security" / "check_sources.py"), "--self-test"],
                         capture_output=True, text=True, check=False)
    assert out.returncode == 0 and "passed" in out.stdout, out.stdout + out.stderr


def test_the_source_check_fails_closed_on_bad_replies():
    """Hostile check, 8 Dec 2026: a redirect to plain http was followed; a broken certificate was only reported;
    a cut-off reply crashed the run; a passing DNS hiccup failed the build; a tag inside a word broke a phrase."""
    import http.client
    import socket
    import ssl
    import urllib.error
    import check_sources as cs
    row = {"url": "https://example.org/a", "phrases": ["Agent Identity"], "pdf": False}
    assert cs.judge(row, 200, b"<p>Software and AI Ag<em>ent</em> Identity</p>")[0] == "ok"
    assert cs.reason(urllib.error.URLError(ssl.SSLError("certificate verify failed"))) == "tls"
    assert cs.judge(row, "tls", b"")[0] == "fail"
    assert cs.reason(urllib.error.URLError(socket.gaierror(socket.EAI_NONAME, "Name or service not known"))) == "dns"
    assert cs.reason(urllib.error.URLError(socket.gaierror(socket.EAI_AGAIN, "Temporary failure"))) == "timeout"
    assert cs.reason(http.client.IncompleteRead(b"")) == "timeout"
    handler = cs._HttpsOnly()
    req = urllib.request.Request("https://example.org/a")
    try:
        handler.redirect_request(req, None, 301, "Moved", {}, "http://example.org/a")
        assert False, "a redirect to http was followed"
    except urllib.error.HTTPError as e:
        assert e.code == 400
    assert cs.judge(row, 400, b"")[0] == "fail"


def test_pages_that_need_a_browser_are_not_failed_for_missing_words():
    """First live run, 8 Dec 2026: EUR-Lex answered 202 (a bot challenge) and was failed; the Commission's press
    corner and Google's guide build their words in the browser, so a plain read found no phrase; PyPI's page did
    not carry pip-audit's description. A challenge is a refusal; a browser-only page is checked for still being
    there; a PyPI project is read from PyPI's own JSON record."""
    import check_sources as cs
    row = {"url": "https://example.org/a", "phrases": ["x"], "pdf": False, "there": False}
    assert cs.judge(row, 202, b"")[0] == "blocked"
    there = {"url": "https://example.org/b", "phrases": [], "pdf": False, "there": True}
    assert cs.judge(there, 200, b"<html><app-root></app-root></html>")[0] == "ok"
    assert cs.judge(there, 404, b"")[0] == "fail"
    assert cs.where("https://pypi.org/project/pip-audit/") == "https://pypi.org/pypi/pip-audit/json"
    table = "| 1 | [A](https://example.org/b) | backs | still there (the page needs a browser) | 8 Dec 2026 |\n"
    assert cs.register(table)[0]["there"] is True
