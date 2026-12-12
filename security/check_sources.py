"""Re-checks every outside source the README links to, from the register in SOURCES.md. Standard library only.

For each source it fetches the page and looks for the phrases the register lists, so a page that moves, disappears
or stops saying what the README relies on fails the check. A paper's DOI is checked against its Crossref record
(its title), because publishers often refuse automated readers. A PDF is checked only for being there and still
a PDF: its phrases were checked by hand, on the date the register gives.

FAIL (exit 1): the page is gone (404 or 410), its site no longer exists, its certificate fails, it redirects away
from https, or the page loads but a phrase is missing.
BLOCKED (reported, not a failure): the site refused an automated reader (401, 403, 429, a server error, a timeout,
a passing network fault), or the site is showing a holding page in place of its pages: two or more of its addresses
answer, at their own address, with word for word the same short notice that it is down for maintenance, carrying
none of their phrases and none of the words of a page that has gone ("not found", "withdrawn", "moved" and the like).
A real page, a "page not found" page, a page that redirects elsewhere, or a lone page on its site still fails.
Run: python security/check_sources.py   Offline self-test: python security/check_sources.py --self-test"""
# Bandit B310 reviewed 8 Dec 2026: the opener is only given https URLs, checked below, and follows only https redirects.
import html
import http.client
import json
import re
import socket
import ssl
import sys
import unicodedata
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
REGISTER = ROOT / "SOURCES.md"
AGENT = "Mozilla/5.0 (compatible; source-check; +https://github.com/furtadozohra-byte/enterprise-ai-platform)"
GONE, BLOCKED = (404, 410), (202, 401, 403, 406, 429)  # 202: a bot challenge page, not the page
HOLDING = re.compile(r"\b(maintenance|temporarily unavailable|available again|back online|back shortly)\b")
GONE_WORDS = re.compile(r"(not|n't) (be )?found|(can|could)(no|n'|')t find|\b404\b|no longer|withdrawn|\bmoved\b|"
                        r"replaced|removed|(does not|doesn't) exist|no such page")
SHORT = 1500  # characters of words: the ICO notice of 12 Dec 2026 was about 600
_ROW = re.compile(r"^\|\s*\d+\s*\|\s*\[[^\]]+\]\((https://[^)\s]+)\)\s*\|[^|]*\|([^|]*)\|([^|]*)\|\s*$", re.M)


def register(text: str) -> list:
    """[{"url", "phrases", "pdf", "there"}] from the SOURCES.md table: phrases are the `backticked` parts of the
    check column. "still a PDF" or "still there" (a page that builds its words in the browser) means the words were
    checked by hand, and the weekly check confirms only that the source is still there."""
    rows = []
    for url, check, _hand in _ROW.findall(text):
        rows.append({"url": url, "phrases": re.findall(r"`([^`]+)`", check), "pdf": "still a PDF" in check,
                     "there": "still there" in check})
    return rows


def norm(text: str) -> str:
    """Lower case, every kind of space made one space, curly quotes and dashes made plain, accents kept."""
    text = unicodedata.normalize("NFKC", html.unescape(text))
    text = text.translate({0x2018: "'", 0x2019: "'", 0x201C: '"', 0x201D: '"', 0x2010: "-", 0x2011: "-",
                           0x2013: "-", 0x2014: "-", 0x00AD: None})
    return re.sub(r"\s+", " ", text).lower().strip()


def page_text(body: bytes) -> str:
    """The words of an HTML page or JSON record, tags and scripts left out."""
    text = body.decode("utf-8", "replace")
    text = re.sub(r"(?is)<(script|style|noscript)\b.*?</\1>", " ", text)
    text = re.sub(r"(?i)</?(a|abbr|b|code|em|i|mark|small|span|strong|sub|sup|u)\b[^>]*>", "", text)  # inside a word
    return norm(re.sub(r"(?s)<[^>]+>", " ", text))


class _HttpsOnly(urllib.request.HTTPRedirectHandler):
    """Follows a redirect only to another https address; anything else is refused and counts as a failure."""
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        if not newurl.startswith("https://"):
            raise urllib.error.HTTPError(newurl, 400, "redirect away from https", headers, fp)
        return super().redirect_request(req, fp, code, msg, headers, newurl)


def reason(error: Exception) -> str:
    """Why a request got no reply: "dns" only when the name is confirmed not to exist, "tls" for a certificate or
    encryption problem (both fail), otherwise "timeout" (reported, not failed)."""
    cause = getattr(error, "reason", error)
    if isinstance(cause, socket.gaierror) and cause.errno in (socket.EAI_NONAME, getattr(socket, "EAI_NODATA", -5)):
        return "dns"
    if isinstance(cause, ssl.SSLError):
        return "tls"
    return "timeout"


def fetch(url: str, timeout: int = 30):
    """(status, body). status is an HTTP code, or "dns" when the site no longer exists, "tls", or "timeout".
    fetch.final holds the address the last reply came from, after any redirect."""
    fetch.final = url
    if not url.startswith("https://"):
        raise ValueError(f"only https sources are checked: {url}")
    request = urllib.request.Request(url, headers={"User-Agent": AGENT, "Accept": "text/html,application/pdf,*/*"})
    try:
        with urllib.request.build_opener(_HttpsOnly()).open(request, timeout=timeout) as reply:  # nosec B310
            fetch.final = reply.geturl()
            return reply.status, reply.read(20_000_000)
    except urllib.error.HTTPError as e:
        return e.code, b""
    except (urllib.error.URLError, TimeoutError, socket.timeout, ConnectionError, http.client.HTTPException,
            ssl.SSLError) as e:
        return reason(e), b""


def where(url: str) -> str:
    """Where a source is read from: a DOI from its Crossref record, anything else from itself."""
    if url.startswith("https://doi.org/"):
        return "https://api.crossref.org/works/" + urllib.parse.quote(url[len("https://doi.org/"):], safe="/")
    project = re.fullmatch(r"https://pypi\.org/project/([A-Za-z0-9._-]+)/?", url)
    if project:  # PyPI's page needs a browser; its JSON record carries the same description
        return f"https://pypi.org/pypi/{project.group(1)}/json"
    return url


def notice(text: str) -> bool:
    """Short words that say the site is down for maintenance, and nothing that says a page has gone."""
    return len(text) < SHORT and bool(HOLDING.search(text)) and not GONE_WORDS.search(text)


def same_holding(pages: list) -> set:
    """pages: [(url, final_url, words)] of pages that loaded but carried none of their phrases. Two or more different
    addresses on one site, each answered at its own address with word for word the same maintenance notice, are
    the site being away, not the pages. A redirect elsewhere, a lone page or a "not found" page is never one."""
    groups = {}
    for url, final, text in pages:
        if final == url and notice(text):
            groups.setdefault((urllib.parse.urlsplit(url).hostname, text), set()).add(url)
    return {url for urls in groups.values() if len(urls) >= 2 for url in urls}


def judge(row: dict, status, body: bytes) -> tuple:
    """("ok" | "fail" | "blocked", why) for one source."""
    if status in GONE or status == "dns":
        return "fail", f"gone ({status})"
    if status == "tls":
        return "fail", "its certificate or encryption failed"
    if status in BLOCKED or status == "timeout" or (isinstance(status, int) and status >= 500):
        return "blocked", f"the site refused an automated reader ({status})"
    if status != 200:
        return "fail", f"unexpected reply ({status})"
    if row.get("there"):
        return "ok", "still there"
    if row["pdf"]:
        return ("ok", "still a PDF") if body[:1024].find(b"%PDF-") >= 0 else ("fail", "no longer a PDF")
    if row["url"].startswith("https://doi.org/"):
        try:
            text = norm(" ".join(json.loads(body)["message"].get("title", [])))
        except (ValueError, KeyError, TypeError):
            return "fail", "no Crossref record"
    else:
        text = page_text(body)
    missing = [p for p in row["phrases"] if norm(p) not in text]
    return ("fail", "missing: " + "; ".join(missing)) if missing else ("ok", f"{len(row['phrases'])} phrase(s) found")


def self_test():
    row = {"url": "https://example.org/a", "phrases": ["£18.4 million", "Not what you've signed up for"], "pdf": False}
    page = "<p>A fine of £18.4&nbsp;million.</p><script>x</script><h1>Not what you’ve signed up for</h1>".encode()
    doi = {"url": "https://doi.org/10.1/x", "phrases": ["Readiness for Organizational Change"], "pdf": False}
    pdf = {"url": "https://example.org/a.pdf", "phrases": [], "pdf": True}
    table = "| 1 | [A](https://example.org/a) | backs | `one` and `two` | 8 Dec 2026 |\n"
    cases = [
        (judge(row, 200, page)[0] == "ok", "phrases found through entities, curly quotes and spaces"),
        (judge(row, 200, "<p>A fine of £9 million.</p>".encode())[0] == "fail", "a phrase missing fails"),
        (judge(row, 404, b"")[0] == "fail" and judge(row, "dns", b"")[0] == "fail", "a page or site gone fails"),
        (judge(row, 403, b"")[0] == "blocked" and judge(row, 503, b"")[0] == "blocked", "a refusal is reported"),
        (judge(doi, 200, json.dumps({"message": {"title": ["Creating Readiness for Organizational Change"]}})
               .encode())[0] == "ok", "a DOI is read from its Crossref title"),
        (where("https://doi.org/10.1/x") == "https://api.crossref.org/works/10.1/x", "a DOI goes to Crossref"),
        (same_holding([(u, u, "down for maintenance, back shortly.") for u in ("https://a.org/1", "https://a.org/2")])
         == {"https://a.org/1", "https://a.org/2"}, "one maintenance notice at two addresses is reported"),
        (judge(pdf, 200, b"%PDF-1.7 ...")[0] == "ok" and judge(pdf, 200, b"<html>")[0] == "fail", "a PDF stays a PDF"),
        (register(table) == [{"url": "https://example.org/a", "phrases": ["one", "two"], "pdf": False,
                                 "there": False}], "the table parses"),
    ]
    for ok, what in cases:
        if not ok:
            sys.exit(f"self-test failed: {what}")
    print(f"self-test: {len(cases)} of {len(cases)} passed")


def main() -> int:
    rows = register(REGISTER.read_text(encoding="utf-8"))
    results = {"ok": [], "fail": [], "blocked": []}
    judged, empty = [], []
    for row in rows:
        fetch.final = None
        status, body = fetch(where(row["url"]))
        verdict, why = judge(row, status, body)
        judged.append((row["url"], verdict, why))
        if verdict == "fail" and status == 200 and row["phrases"] and not row["url"].startswith("https://doi.org/"):
            text = page_text(body)
            if not any(norm(p) in text for p in row["phrases"]):
                empty.append((row["url"], getattr(fetch, "final", None), text))
    holding = same_holding(empty)
    for url, verdict, why in judged:
        if url in holding:
            host = urllib.parse.urlsplit(url).hostname
            n = sum(1 for u in holding if urllib.parse.urlsplit(u).hostname == host)
            verdict, why = "blocked", f"the site is showing one maintenance notice at {n} of its addresses"
        results[verdict].append(f"{url}: {why}")
    for verdict in ("fail", "blocked"):
        for line in results[verdict]:
            print(f"{verdict.upper()}  {line}")
    print(f"Sources: {len(rows)} checked; {len(results['ok'])} as the register says, {len(results['blocked'])} "
          f"could not be read (refused or down for maintenance), {len(results['fail'])} failed")
    return 1 if results["fail"] else 0


if __name__ == "__main__":
    if "--self-test" in sys.argv:
        self_test()
        sys.exit(0)
    sys.exit(main())
