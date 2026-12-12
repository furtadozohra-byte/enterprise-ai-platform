"""E1 (11 Dec 2026): the AI-law layer of the deal map. One rule book per country (the EU's for every EU member), each
with its law, what it asks, its dates, its sources and the day it was read. Red where binding AI rules are in force;
amber where there are none yet (guidance, a promotion law or a bill), and amber with local counsel where the platform
holds no book. Never green: the code lists the law, General Counsel decides whether it reaches the company's AI."""
import datetime
from pathlib import Path
from urllib.parse import urlparse

import pytest

from src.diligence import deal_map as dm

ROOT = Path(__file__).resolve().parents[1]
DAY = datetime.date(2026, 12, 11)
SAMPLES = ("data/deal_parties.yaml", "data/deal_parties_multinational.yaml", "data/deal_parties_us.yaml")


def parties(path):
    return dm.load_parties(ROOT / path)[0]


def every_cell():
    from src.diligence import deal_layers as dl
    for path in SAMPLES:
        for c in dl.build(parties(path), today=DAY)["countries"]:
            yield path, c


def test_every_book_has_its_law_dates_sources_and_read_date():
    from src.diligence import ai_books as ab
    assert ab.BOOKS, "no AI-law books"
    for country, b in ab.BOOKS.items():
        assert set(b) == set(ab.FIELDS), country
        assert b["standing"] in ab.STANDINGS, country
        assert b["law"] and b["asks"] and b["watch"], country
        assert b["read"] == "11 Dec 2026", country
        assert b["sources"] and all(urlparse(u).scheme == "https" and urlparse(u).hostname for u in b["sources"]), country
        assert "\u2014" not in str(b) and "\u2013" not in str(b), country  # no em or en dashes


def test_the_ai_layer_is_built_and_never_green():
    from src.diligence import deal_layers as dl
    layer = next(x for x in dl.LAYERS if x[0] == "ai")
    assert layer[2] is True and "ai_books.py" in layer[3]
    for path, c in every_cell():
        assert c["layers"]["ai"]["colour"] in ("red", "amber"), (path, c["country"])


@pytest.mark.parametrize("country,colour", [
    ("China", "red"), ("India", "red"), ("United States", "red"), ("Germany", "red"), ("Ireland", "red"),
    ("Netherlands", "red"), ("United Kingdom", "amber"), ("Japan", "amber"), ("Singapore", "amber"),
    ("Switzerland", "amber"), ("Brazil", "amber"), ("Nigeria", "amber"), ("Kenya", "amber"),
    ("South Africa", "amber"), ("Mexico", "amber")])
def test_each_country_gets_the_colour_its_book_gives(country, colour):
    seen = [c["layers"]["ai"]["colour"] for _, c in every_cell() if c["country"] == country]
    assert seen and set(seen) == {colour}, country


def test_an_eu_member_reads_the_eu_book_and_is_told_to_check_its_national_rules():
    for _, c in every_cell():
        if c["country"] in ("Germany", "Ireland", "Netherlands"):
            words = c["layers"]["ai"]["words"]
            assert "EU AI Act" in words and "national" in words, c["country"]


def test_a_country_without_a_book_goes_to_local_counsel_never_reads_as_clear():
    from src.diligence import ai_books as ab
    assert "Mexico" not in ab.BOOKS  # deliberately: the sample shows the local-counsel path
    cell = next(c for _, c in every_cell() if c["country"] == "Mexico")["layers"]["ai"]
    assert cell["status"] == "no rule book" and "local counsel" in cell["words"]


def test_amber_never_says_no_ai_law_applies_and_always_sends_a_person_to_check():
    for _, c in every_cell():
        words = c["layers"]["ai"]["words"].lower()
        assert "a person checks" in words or "local counsel" in words or "general counsel" in words, c["country"]
        for bad in ("no ai rules apply", "clean", "nothing to do", "not regulated", "compliant"):
            assert bad not in words, (c["country"], bad)


def test_red_names_the_law_and_leaves_the_decision_to_general_counsel():
    for _, c in every_cell():
        cell = c["layers"]["ai"]
        if cell["colour"] == "red":
            assert cell["status"] == "binding rules in force" and "General Counsel decides" in cell["words"]


def test_books_keep_the_dates_that_are_still_coming():
    from src.diligence import ai_books as ab
    assert "2 December 2027" in ab.BOOKS["European Union"]["asks"]
    assert "2 August 2028" in ab.BOOKS["European Union"]["asks"]
    assert "1 January 2027" in ab.BOOKS["United States"]["watch"]  # Colorado's replacement law
    assert "Executive Order 14365" in ab.BOOKS["United States"]["watch"]
    assert "recommended" in ab.BOOKS["Kenya"]["watch"] and "has not decided" in ab.BOOKS["Kenya"]["watch"]
    assert "withdr" in ab.BOOKS["South Africa"]["law"]


def test_softening_or_cleaning_the_ai_layer_in_a_record_is_damage():
    from src.diligence import deal_layers as dl
    out = dl.build(parties("data/deal_parties_multinational.yaml"), today=DAY)
    assert dl.tampered(out) == []
    soft = dict(out, countries=[dict(c, layers=dict(c["layers"], ai=dict(c["layers"]["ai"], colour="amber")))
                                if c["country"] == "China" else c for c in out["countries"]])
    assert dl.tampered(soft)
    clean = dict(out, countries=[dict(c, layers=dict(c["layers"], ai={"colour": "green", "status": "clean",
                                                                       "words": "No AI law"}))
                                 for c in out["countries"]])
    assert dl.tampered(clean)


def test_the_layers_still_not_built_stay_grey():
    from src.diligence import deal_layers as dl
    for _, c in every_cell():
        for lid in [x[0] for x in dl.LAYERS if not x[2]]:
            assert c["layers"][lid]["colour"] == "grey" and c["layers"][lid]["words"] == dl.NOT_CHECKED


def test_an_eu_member_without_the_eu_book_goes_to_local_counsel_and_never_breaks(monkeypatch):
    from src.diligence import ai_books as ab
    from src.diligence import filings as fl
    from src.diligence import tech_books as tb
    monkeypatch.setattr(ab, "BOOKS", {k: v for k, v in ab.BOOKS.items() if k != "European Union"})
    monkeypatch.setattr(tb, "BOOKS", {k: v for k, v in tb.BOOKS.items() if k != "European Union"})
    assert "local counsel" in ab.cell("Germany", fl.EU_MEMBERS)["words"]
    assert "local counsel" in tb.cell("Germany", fl.EU_MEMBERS)["words"]


def test_the_readme_carries_the_us_sample_counts_for_the_wider_layers_from_the_code():
    from src.diligence import deal_layers as dl
    out = dl.build(parties("data/deal_parties_us.yaml"), today=DAY)
    n = len(out["countries"])
    ai, tech, staff = (sum(c["layers"][lid]["colour"] == "red" for c in out["countries"])
                       for lid in ("ai", "tech", "employment"))
    readme = (ROOT / "README.md").read_text(encoding="utf-8")
    assert (f"In the US sample, {ai} of the {n} countries have binding AI rules in force, {tech} keep some data in the "
            f"country, and {staff} have staff rules that apply where triggered") in readme
    page = (ROOT / "docs" / "source" / "deal_layers.html").read_text(encoding="utf-8")
    assert f"{ai} countries have binding AI rules in force" in page and f"{tech} keep some data" in page
