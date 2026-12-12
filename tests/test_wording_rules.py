"""Standing wording rules for the public pages: the build never compares itself with a named consulting firm. It may
cite a firm's published research as evidence, never set what a firm offers against what this offers."""
from pathlib import Path
import re

ROOT = Path(__file__).resolve().parents[1]
PAGES = [ROOT / "README.md", ROOT / "SOURCES.md"] + sorted((ROOT / "docs" / "source").glob("*.html"))


def test_no_page_sets_a_named_firm_against_this_build():
    bad = re.compile(r"(?i)big ?(4|four)|what (the|they|it|x) offers?\b|what this adds|offers instead|beats? (the )?"
                     r"(big|consult)")
    for page in PAGES:
        text = page.read_text(encoding="utf-8")
        found = bad.search(text)
        assert not found, (page.name, text[max(0, found.start() - 60):found.end() + 60])
