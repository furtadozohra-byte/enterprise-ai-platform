"""E1 (11 Dec 2026): the tech and cyber law layer of the deal map. One rule book per country (the EU's for every EU
member): whether a binding rule keeps some data in the country (which can stop the buyer moving systems after
completion), and the cyber incident-reporting duties a buyer inherits. Red where a binding rule keeps some data in the
country; amber where none does (the cyber duties still listed), and amber with local counsel where the platform holds
no book. Never green."""
import datetime
from pathlib import Path
from urllib.parse import urlparse

import pytest

from src.diligence import deal_map as dm

ROOT = Path(__file__).resolve().parents[1]
DAY = datetime.date(2026, 12, 11)
SAMPLES = ("data/deal_parties.yaml", "data/deal_parties_multinational.yaml", "data/deal_parties_us.yaml")


def every_cell():
    from src.diligence import deal_layers as dl
    for path in SAMPLES:
        for c in dl.build(dm.load_parties(ROOT / path)[0], today=DAY)["countries"]:
            yield path, c


def test_every_book_has_what_stays_its_cyber_duties_sources_and_read_date():
    from src.diligence import tech_books as tb
    for country, b in tb.BOOKS.items():
        assert set(b) == set(tb.FIELDS), country
        assert b["standing"] in tb.STANDINGS, country
        assert b["short"] and b["cyber"] and b["watch"], country
        assert b["read"] == "11 Dec 2026", country
        assert b["sources"] and all(urlparse(u).scheme == "https" and urlparse(u).hostname for u in b["sources"]), country
        assert "\u2014" not in str(b) and "\u2013" not in str(b), country


def test_the_tech_layer_is_built_and_never_green():
    from src.diligence import deal_layers as dl
    layer = next(x for x in dl.LAYERS if x[0] == "tech")
    assert layer[2] is True and "tech_books.py" in layer[3]
    for path, c in every_cell():
        assert c["layers"]["tech"]["colour"] in ("red", "amber"), (path, c["country"])


@pytest.mark.parametrize("country,colour", [
    ("China", "red"), ("India", "red"), ("Kenya", "red"), ("Nigeria", "red"), ("Germany", "amber"),
    ("Ireland", "amber"), ("Netherlands", "amber"), ("United Kingdom", "amber"), ("United States", "amber"),
    ("Japan", "amber"), ("Singapore", "amber"), ("Switzerland", "amber"), ("Brazil", "amber"),
    ("South Africa", "amber"), ("Mexico", "amber")])
def test_each_country_gets_the_colour_its_book_gives(country, colour):
    seen = [c["layers"]["tech"]["colour"] for _, c in every_cell() if c["country"] == country]
    assert seen and set(seen) == {colour}, country


def test_red_says_what_must_stay_and_sends_a_person_to_check_before_systems_move():
    for _, c in every_cell():
        cell = c["layers"]["tech"]
        if cell["colour"] == "red":
            assert cell["status"] == "some data must stay"
            assert "before" in cell["words"] and "a person checks" in cell["words"].lower(), c["country"]


def test_every_cell_names_a_cyber_duty_or_local_counsel_and_never_reads_as_clear():
    for _, c in every_cell():
        words = c["layers"]["tech"]["words"]
        assert "Cyber:" in words or "local counsel" in words, c["country"]
        for bad in ("clean", "no rules", "nothing to do", "compliant", "not regulated"):
            assert bad not in words.lower(), (c["country"], bad)


def test_a_country_without_a_book_goes_to_local_counsel():
    from src.diligence import tech_books as tb
    assert "Mexico" not in tb.BOOKS
    cell = next(c for _, c in every_cell() if c["country"] == "Mexico")["layers"]["tech"]
    assert cell["status"] == "no rule book" and "local counsel" in cell["words"]


def test_the_books_keep_their_deadlines_and_pending_rules():
    from src.diligence import tech_books as tb
    assert "6 hours" in tb.BOOKS["India"]["cyber"]
    assert "24 hours" in tb.BOOKS["Switzerland"]["cyber"]
    assert "11 September 2026" in tb.BOOKS["European Union"]["cyber"]
    assert "three working days" in tb.BOOKS["Brazil"]["cyber"]
    assert "three calendar days" in tb.BOOKS["Singapore"]["cyber"]
    assert "Bill" in tb.BOOKS["United Kingdom"]["watch"]
    assert "CIRCIA" in tb.BOOKS["United States"]["watch"]


def test_softening_the_tech_layer_in_a_record_is_damage():
    from src.diligence import deal_layers as dl
    out = dl.build(dm.load_parties(ROOT / SAMPLES[1])[0], today=DAY)
    assert dl.tampered(out) == []
    soft = dict(out, countries=[dict(c, layers=dict(c["layers"], tech=dict(c["layers"]["tech"], colour="amber")))
                                if c["country"] == "Kenya" else c for c in out["countries"]])
    assert dl.tampered(soft)
