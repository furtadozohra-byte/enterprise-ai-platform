"""E2 (11 Dec 2026): the sanctions, money laundering and bribery layer of the deal map. Red where the FATF lists the
country (its call for action, or its increased monitoring "grey list", as at 30 October 2026) or where its 2025
Corruption Perceptions Index score is below 50, the line Transparency International says signals widespread
public-sector corruption; amber otherwise, and amber with local counsel where the platform holds no score. Never green:
every party is still screened against the sanctions lists by a person, which the code cannot do."""
import datetime
from pathlib import Path
from urllib.parse import urlparse

import pytest

from src.diligence import deal_map as dm

ROOT = Path(__file__).resolve().parents[1]
DAY = datetime.date(2026, 12, 11)
SAMPLES = ("data/deal_parties.yaml", "data/deal_parties_multinational.yaml", "data/deal_parties_us.yaml")


def cells():
    from src.diligence import deal_layers as dl
    for path in SAMPLES:
        for c in dl.build(dm.load_parties(ROOT / path)[0], today=DAY)["countries"]:
            yield c["country"], c["layers"]["sanctions"]


def test_every_layer_is_built_now_and_the_crime_layer_is_never_green():
    from src.diligence import deal_layers as dl
    assert all(x[2] for x in dl.LAYERS)
    layer = next(x for x in dl.LAYERS if x[0] == "sanctions")
    assert "crime_books.py" in layer[3]
    for country, cell in cells():
        assert cell["colour"] in ("red", "amber"), country


@pytest.mark.parametrize("country,colour", [
    ("Kenya", "red"), ("Nigeria", "red"), ("Mexico", "red"), ("India", "red"), ("China", "red"), ("Brazil", "red"),
    ("South Africa", "red"), ("United Kingdom", "amber"), ("United States", "amber"), ("Germany", "amber"),
    ("Netherlands", "amber"), ("Ireland", "amber"), ("Switzerland", "amber"), ("Japan", "amber"), ("Singapore", "amber")])
def test_each_country_gets_the_colour_its_listing_and_score_give(country, colour):
    seen = {cell["colour"] for c, cell in cells() if c == country}
    assert seen == {colour}, country


def test_the_lists_and_scores_carry_their_dates_and_sources():
    from src.diligence import crime_books as cb
    assert cb.FATF_AS_AT == "30 October 2026" and cb.CPI_YEAR == 2025
    assert "Kenya" in cb.GREY and "Vietnam" in cb.GREY and "Nigeria" not in cb.GREY and "South Africa" not in cb.GREY
    assert {"Iran", "North Korea", "Myanmar"} <= set(cb.CALL_FOR_ACTION)
    assert cb.CPI["United Kingdom"] == 70 and cb.CPI["United States"] == 64 and cb.CPI["Nigeria"] == 26
    for u in cb.SOURCES:
        assert urlparse(u).scheme == "https" and urlparse(u).hostname, u


def test_a_listed_country_is_red_even_without_a_score_and_an_unknown_one_goes_to_local_counsel():
    from src.diligence import crime_books as cb
    from src.diligence import filings as fl
    assert "Vietnam" not in cb.CPI
    assert cb.cell("Vietnam")["colour"] == "red" and "grey list" in cb.cell("Vietnam")["words"]
    unknown = cb.cell("Atlantis")
    assert unknown["colour"] == "amber" and "local counsel" in unknown["words"]
    assert fl  # the layer needs no EU book: the lists are by country


def test_every_cell_sends_a_person_to_screen_the_parties_and_never_reads_as_clear():
    for country, cell in cells():
        assert "sanctions lists" in cell["words"] and "a person" in cell["words"].lower(), country
        for bad in ("clean", "no sanctions", "cleared", "compliant", "low risk"):
            assert bad not in cell["words"].lower(), (country, bad)


def test_the_uk_and_us_cells_name_the_laws_that_reach_the_whole_group():
    words = {c: cell["words"] for c, cell in cells()}
    assert "failure to prevent fraud" in words["United Kingdom"] and "1 September 2025" in words["United Kingdom"]
    assert "Foreign Corrupt Practices Act" in words["United States"] and "9 June 2025" in words["United States"]


def test_softening_the_crime_layer_is_damage():
    from src.diligence import deal_layers as dl
    out = dl.build(dm.load_parties(ROOT / SAMPLES[1])[0], today=DAY)
    soft = dict(out, countries=[dict(c, layers=dict(c["layers"], sanctions=dict(c["layers"]["sanctions"], colour="amber")))
                                if c["country"] == "Kenya" else c for c in out["countries"]])
    assert dl.tampered(soft)


def test_a_layer_added_later_still_starts_grey_and_never_clean(monkeypatch):
    from src.diligence import deal_layers as dl
    monkeypatch.setattr(dl, "LAYERS", dl.LAYERS + (("esg", "ESG and supply chain", False, ""),))
    monkeypatch.setattr(dl, "LAYER_IDS", dl.LAYER_IDS + ("esg",))
    out = dl.build(dm.load_parties(ROOT / SAMPLES[2])[0], today=DAY)
    assert all(c["layers"]["esg"] == {"colour": "grey", "status": dl.NOT_BUILT, "words": dl.NOT_CHECKED}
               for c in out["countries"])


def test_the_readme_carries_the_us_sample_crime_count_from_the_code():
    from src.diligence import deal_layers as dl
    out = dl.build(dm.load_parties(ROOT / SAMPLES[2])[0], today=DAY)
    n = len(out["countries"])
    red = sum(c["layers"]["sanctions"]["colour"] == "red" for c in out["countries"])
    readme = (ROOT / "README.md").read_text(encoding="utf-8")
    assert f"In the US sample, {red} of the {n} countries are on a FATF list or score below 50 for corruption" in readme


def test_every_fatf_name_is_one_the_map_uses_so_none_can_be_missed():
    from src.diligence import crime_books as cb
    for name in cb.GREY + cb.CALL_FOR_ACTION:
        assert dm.country(name) == name, name
    assert cb.cell("British Virgin Islands")["colour"] == "red" and cb.cell("Laos")["colour"] == "red"


def test_a_red_cell_says_it_is_a_signal_about_the_country_not_a_finding_about_the_company():
    from src.diligence import crime_books as cb
    for country in ("Kenya", "India", "Vietnam"):
        assert cb.SIGNAL in cb.cell(country)["words"]
