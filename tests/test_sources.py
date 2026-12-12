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



def test_a_site_showing_a_maintenance_notice_is_reported_and_a_real_change_still_fails():
    """12 Dec 2026: the ICO site was down for maintenance and answered every page, with a 200, with one short notice
    (about 600 characters, pointing to an archived copy of the site), so four sources failed as "missing" and the
    build stopped. The same notice at two or more addresses on one site is the site being away, like a 503. The
    hostile check of that fix found holes, closed here: a "page not found" page at several addresses, retired pages
    redirected to one hub, a short real page that mentions maintenance, a lone page, and an untested main()."""
    import check_sources as cs
    ico = ("<p>Skip to main content</p><h1>Sorry</h1><p>We're sorry, but our website is currently unavailable while we "
           "carry out essential scheduled maintenance. We expect the site will be available again on Sunday evening. "
           "You can still view an archived version of our website on the UK Government Web Archive.</p>")
    register = ("| 1 | [A](https://ico.example/a) | x | `you must do a DPIA` | 8 Dec 2026 |\n"
                "| 2 | [B](https://ico.example/b) | x | `UK Extension` | 8 Dec 2026 |\n"
                "| 3 | [C](https://ico.example/c) | x | `glossary` | 8 Dec 2026 |\n"
                "| 4 | [D](https://good.example/d) | x | `fine words` | 8 Dec 2026 |\n")

    def run(tmp, pages, moved=()):
        reg = tmp / "SOURCES.md"
        reg.write_text(register, encoding="utf-8")
        old = cs.REGISTER, cs.fetch

        def fake(url, timeout=30):
            fake.final = "https://ico.example/hub" if url in moved else url
            return 200, pages.get(url, "<p>you must do a DPIA. UK Extension. glossary. fine words</p>").encode()
        cs.REGISTER, cs.fetch = reg, fake
        try:
            return cs.main()
        finally:
            cs.REGISTER, cs.fetch = old

    import tempfile
    tmp = Path(tempfile.mkdtemp())
    both = {"https://ico.example/a": ico, "https://ico.example/b": ico}
    assert run(tmp, {}) == 0, "every real page passes"
    assert run(tmp, both) == 0, "the ICO notice at two addresses is reported, not failed"
    assert run(tmp, {"https://ico.example/a": ico}) == 1, "a lone page on its site still fails"
    gone = "<h1>Page not found</h1><p>Sorry, this site is under maintenance or the page has moved.</p>"
    assert run(tmp, {"https://ico.example/a": gone, "https://ico.example/b": gone}) == 1, "not found still fails"
    for words in ("The page you requested could not be found. Our site is under maintenance.",
                  "We can't find that page. Scheduled maintenance is under way.",
                  "This page doesn't exist. Maintenance tonight.", "No such page. Back shortly after maintenance."):
        page = f"<p>{words}</p>"
        assert run(tmp, {"https://ico.example/a": page, "https://ico.example/b": page}) == 1, words
    assert run(tmp, both, moved=("https://ico.example/a", "https://ico.example/b")) == 1, "a redirect still fails"
    hub = "<h1>Guidance hub</h1><p>Our guidance, kept up to date. " + "More guidance. " * 120 + "maintenance</p>"
    assert run(tmp, {"https://ico.example/a": hub, "https://ico.example/b": hub}) == 1, "a long shared page fails"
    stub = "<p>Vehicle maintenance rules changed.</p>"
    assert run(tmp, {"https://ico.example/a": stub}) == 1, "a short real page that mentions maintenance fails"
    row = {"url": "https://ico.example/a", "phrases": ["you must do a DPIA"], "pdf": False, "there": False}
    assert cs.judge(row, 200, ico.encode())[0] == "fail", "judge alone never excuses a page"
