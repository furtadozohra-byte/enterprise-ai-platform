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


def test_every_readme_picture_is_its_own_page_shown_once():
    """12 Dec 2026: the README showed the layered deal map twice, one layer after another, with the same headline and
    map, so it read as a duplicate. Each picture must be rendered from its own page in docs/source and shown once."""
    readme = (ROOT / "README.md").read_text(encoding="utf-8")
    pictures = re.findall(r"\]\((docs/[\w.-]+\.(?:png|gif))\)", readme)
    assert pictures, "no pictures found"
    assert len(pictures) == len(set(pictures)), "a picture is shown twice"
    headlines = {}
    for picture in pictures:
        page = ROOT / "docs" / "source" / (Path(picture).stem + ".html")
        assert page.exists(), f"{picture}: no page of its own"
        h1 = re.search(r"(?is)<h1[^>]*>(.*?)</h1>", page.read_text(encoding="utf-8"))
        if h1:
            words = " ".join(re.sub(r"<[^>]+>", " ", h1.group(1)).split()).lower()
            assert words not in headlines, f"{picture} has the same headline as {headlines.get(words)}"
            headlines[words] = picture
