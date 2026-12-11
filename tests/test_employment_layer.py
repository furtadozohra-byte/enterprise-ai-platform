"""E1 (11 Dec 2026): the employment and pensions layer of the deal map. It reads the staff rules the deal-stopping
record already lists for each country (filings.py: who must be told or consulted, where triggered), so the two layers
can never disagree, and adds the pension powers that can reach the parties to a deal. Red where a staff rule applies
where triggered; amber where no general duty is listed or no rule book is held (local counsel); hub for a country with
none of the group's staff. Never green."""
import datetime
from pathlib import Path
from urllib.parse import urlparse

import pytest

from src.diligence import deal_map as dm
from src.diligence import filings as fl

ROOT = Path(__file__).resolve().parents[1]
DAY = datetime.date(2026, 12, 11)
SAMPLES = ("data/deal_parties.yaml", "data/deal_parties_multinational.yaml", "data/deal_parties_us.yaml")


def built(path):
    from src.diligence import deal_layers as dl
    return dl.build(dm.load_parties(ROOT / path)[0], today=DAY)


def test_the_employment_layer_is_built_and_never_green():
    from src.diligence import deal_layers as dl
    layer = next(x for x in dl.LAYERS if x[0] == "employment")
    assert layer[2] is True and "filings.py" in layer[3] and "employment_books.py" in layer[3]
    for path in SAMPLES:
        for c in built(path)["countries"]:
            assert c["layers"]["employment"]["colour"] in ("red", "amber", "hub"), (path, c["country"])


def test_the_layer_counts_exactly_the_staff_rules_the_deal_stopping_record_lists():
    for path in SAMPLES:
        out = built(path)
        regimes = out["records"]["filings"]["regimes"]
        for c in out["countries"]:
            cell = c["layers"]["employment"]
            from src.diligence import deal_layers as dl
            staff = [r for r in dl._rules_for(c["country"], regimes) if r["kind"] == fl.STAFF]
            has_staff = any(r.startswith("group company") or r == "seller" for r in c["roles"])
            if not has_staff:
                assert cell["colour"] == "hub", (path, c["country"])  # the EU's rule lists for a data room country
            elif any(r["standing"] == fl.MANDATORY for r in staff):
                assert cell["colour"] == "red", (path, c["country"])
                assert cell["words"].startswith(f"{sum(r['standing'] == fl.MANDATORY for r in staff)} staff rule")


@pytest.mark.parametrize("path,country,colour", [
    ("data/deal_parties_us.yaml", "United Kingdom", "red"), ("data/deal_parties_us.yaml", "United States", "red"),
    ("data/deal_parties_us.yaml", "Germany", "red"), ("data/deal_parties_us.yaml", "Mexico", "amber"),
    ("data/deal_parties_multinational.yaml", "Kenya", "amber"), ("data/deal_parties_multinational.yaml", "Brazil", "amber"),
    ("data/deal_parties_multinational.yaml", "Netherlands", "red"), ("data/deal_parties.yaml", "Singapore", "hub")])
def test_each_country_gets_the_colour_its_staff_rules_give(path, country, colour):
    cell = next(c for c in built(path)["countries"] if c["country"] == country)["layers"]["employment"]
    assert cell["colour"] == colour, (country, cell)


def test_no_rule_book_goes_to_local_counsel_and_no_general_duty_still_sends_a_person_to_check():
    mexico = next(c for c in built(SAMPLES[2])["countries"] if c["country"] == "Mexico")["layers"]["employment"]
    assert mexico["status"] == "no rule book" and "local counsel" in mexico["words"]
    kenya = next(c for c in built(SAMPLES[1])["countries"] if c["country"] == "Kenya")["layers"]["employment"]
    assert "a person checks" in kenya["words"]


def test_pension_powers_that_reach_a_deal_are_named_where_the_group_has_staff():
    from src.diligence import employment_books as eb
    assert set(eb.PENSIONS) >= {"United Kingdom", "United States"}
    for country, p in eb.PENSIONS.items():
        assert p["read"] == "11 Dec 2026" and p["words"] and p["sources"], country
        assert all(urlparse(u).scheme == "https" for u in p["sources"]), country
    uk = next(c for c in built(SAMPLES[2])["countries"] if c["country"] == "United Kingdom")["layers"]["employment"]
    assert "contribution notice" in uk["words"] and "financial support direction" in uk["words"]
    us = next(c for c in built(SAMPLES[2])["countries"] if c["country"] == "United States")["layers"]["employment"]
    assert "controlled group" in us["words"]
    de = next(c for c in built(SAMPLES[2])["countries"] if c["country"] == "Germany")["layers"]["employment"]
    assert "a person checks occupational pension promises" in de["words"]


def test_words_never_read_as_clear_and_red_leaves_the_decision_to_general_counsel():
    for path in SAMPLES:
        for c in built(path)["countries"]:
            cell = c["layers"]["employment"]
            for bad in ("clean", "no issues", "nothing to do", "compliant"):
                assert bad not in cell["words"].lower(), (c["country"], bad)
            if cell["colour"] == "red":
                assert "General Counsel decides which apply" in cell["words"]


def test_softening_the_employment_layer_is_damage():
    from src.diligence import deal_layers as dl
    out = built(SAMPLES[2])
    soft = dict(out, countries=[dict(c, layers=dict(c["layers"], employment=dict(c["layers"]["employment"],
                                                                               colour="amber")))
                                if c["country"] == "United States" else c for c in out["countries"]])
    assert dl.tampered(soft)
