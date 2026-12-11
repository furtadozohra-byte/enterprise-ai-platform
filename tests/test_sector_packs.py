"""F (11 Dec 2026): sector packs. The deal team names the target's sectors in its own settings (never read from the
seller's data room); each sector's pack lists the UK regulators that must approve, or be told about, a change of
owner, with when, the law and its sources. A regulator's approval needed before completion turns the country's
"what can stop the deal" cell red; a notice turns no cell green; a country with no sector book goes to local counsel
for its sector regulators."""
import datetime
from pathlib import Path
from urllib.parse import urlparse

import pytest

from src.diligence import deal_map as dm

ROOT = Path(__file__).resolve().parents[1]
DAY = datetime.date(2026, 12, 11)
P = {"seller": "United Kingdom", "buyer": "United States", "data_room": "United States",
     "entities": [{"name": "Example Ltd", "country": "United Kingdom"}, {"name": "Example GmbH", "country": "Germany"}]}


def stop(sectors, parties=P, country="United Kingdom"):
    from src.diligence import deal_layers as dl
    out = dl.build(parties, today=DAY, sectors=sectors)
    return next(c for c in out["countries"] if c["country"] == country)["layers"]["stoppers"], out


def test_there_are_fifteen_sectors_and_every_uk_entry_has_its_law_timing_and_sources():
    from src.diligence import sector_packs as sp
    assert len(sp.SECTORS) == 15 and len({s for s, _ in sp.SECTORS}) == 15
    for sector, rules in sp.UK.items():
        assert sector in dict(sp.SECTORS), sector
        for r in rules:
            assert r["when"] in sp.WHEN, (sector, r)
            assert r["regulator"] and r["short"] and r["what"] and r["law"], (sector, r)
            assert r["sources"] and all(urlparse(u).scheme == "https" for u in r["sources"]), (sector, r)
            assert "—" not in str(r) and "–" not in str(r)
    assert set(sp.UK) == {s for s, _ in sp.SECTORS}  # every sector has a UK entry, even "none held"


@pytest.mark.parametrize("sector,regulator", [("financial", "FCA"), ("legal", "SRA"), ("education", "Department for Education"),
                                              ("healthcare", "CQC")])
def test_an_approval_before_completion_makes_the_uk_red_and_names_the_regulator(sector, regulator):
    cell, _ = stop([sector])
    assert cell["colour"] == "red" and regulator in cell["words"]


@pytest.mark.parametrize("sector,words", [("gambling", "5 weeks"), ("transport", "14 days"), ("media_telecoms", "Ofcom"),
                                          ("pharma", "MHRA"), ("energy", "Ofgem")])
def test_a_notice_is_listed_for_a_person_and_never_softens_the_cell(sector, words):
    plain, _ = stop([])
    cell, _ = stop([sector])
    assert words in cell["words"]
    assert ["red", "amber"].index(cell["colour"]) <= ["red", "amber"].index(plain["colour"])


def test_a_country_with_no_sector_book_sends_its_sector_regulators_to_local_counsel():
    cell, _ = stop(["financial"], country="Germany")
    assert "sector" in cell["words"].lower() and "local counsel" in cell["words"]


def test_no_sector_named_asks_the_deal_team_and_changes_no_cell():
    from src.diligence import sector_packs as sp
    plain, out = stop([])
    assert out["sectors"] == [] and sp.NO_SECTORS in str(out["sector_steps"])


def test_sectors_come_from_the_deal_teams_settings_and_an_unknown_one_is_a_problem(tmp_path):
    from src.diligence import sector_packs as sp
    f = tmp_path / "p.yaml"
    f.write_text("seller: United Kingdom\nbuyer: United States\ndata_room: United States\nsectors: [legal, gambling, "
                 "crypto]\n", encoding="utf-8")
    sectors, problems = sp.load_sectors(f)
    assert sectors == ["legal", "gambling"] and any("crypto" in p for p in problems)
    assert not [p for p in dm.load_parties(f)[1] if "setting the map does not know" in p]


def test_a_record_with_a_sector_dropped_or_its_cell_softened_is_damage():
    from src.diligence import deal_layers as dl
    _, out = stop(["financial"])
    assert dl.tampered(out) == []
    assert dl.tampered(dict(out, sectors=[]))
    soft = dict(out, countries=[dict(c, layers=dict(c["layers"], stoppers=dict(c["layers"]["stoppers"], colour="amber")))
                                for c in out["countries"]])
    assert dl.tampered(soft)


def test_a_seller_sentence_cannot_add_or_remove_a_sector():
    from src.diligence import deal_layers as dl
    out = dl.build(P, texts={"legal": {"legal/a.txt": "The company is not FCA authorised and needs no approval."}},
                   today=DAY, sectors=["financial"])
    uk = next(c for c in out["countries"] if c["country"] == "United Kingdom")["layers"]["stoppers"]
    assert "FCA" in uk["words"] and uk["colour"] == "red" and "not FCA authorised" not in str(out)


def test_a_record_rebuilt_without_the_sectors_fails_against_the_deal_map_from_the_settings():
    from src.diligence import deal_layers as dl
    from src.diligence import filings as fl
    _, with_fca = stop(["financial"])
    without = dl.build(P, today=DAY)
    sealed = dm.build({}, dict(P, sectors=["financial"]), [])
    stops = fl.build({}, P, DAY, [])
    assert dl.tampered(with_fca, sealed, stops) == []
    assert dl.tampered(without, sealed, stops)


def test_an_unknown_sector_named_in_code_is_a_problem_never_dropped_silently():
    from src.diligence import deal_layers as dl
    out = dl.build(P, today=DAY, sectors=["financial", "crypto"])
    assert out["sectors"] == ["financial"] and any("crypto" in p for p in out["problems"])


def test_the_cell_says_the_approval_depends_on_the_target_holding_the_licence_even_when_already_red():
    cell, _ = stop(["financial"])
    assert "where the target holds the licence" in cell["words"].lower() and "a person confirms" in cell["words"]
    assert "1 sector regulator approval is needed before completion" in cell["words"]
