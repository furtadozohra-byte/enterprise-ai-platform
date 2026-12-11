"""Country rule books (10 Dec 2026, each read that day): data transfer rules for sellers outside the UK and
the EU, each from that country's own regulator or statute, and a fictional multinational seller whose group companies
each send personal data to the buyer and the data room. Code, not AI: fixed lists, read and dated; General Counsel
decides."""
import copy
import json
import os
import re
from urllib.parse import urlparse
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
os.environ["PLATFORM_NO_DOTENV"] = "1"

from src.diligence import deal_map as dm  # noqa: E402

MULTI = ROOT / "data" / "deal_parties_multinational.yaml"


def _status(r):
    return dm.rule(*r)[1]


def test_every_rule_book_names_its_law_its_source_and_the_day_it_was_read():
    assert set(dm.RULEBOOKS) == {"Switzerland", "Brazil", "India", "China", "Singapore", "Japan", "South Africa",
                                 "Nigeria", "Kenya", dm.US}
    for origin, book in dm.RULEBOOKS.items():
        read = "11 Dec 2026" if origin in (dm.US, "Singapore") else "10 Dec 2026"  # US added, Singapore re-read
        assert origin in dm.COUNTRIES and book["law"] and book["read"] == read, origin
        assert all(dm.country(c) == c for c in book.get("restricted", ())), origin
        assert all(s.startswith("https://") for s in book["sources"]) and book["sources"], origin
        assert all(dm.country(c) == c for c in book["adequate"]), origin  # every listed country is one the map knows
        assert all(dm.country(c) == c for c in book["partial"]), origin


def test_switzerland_follows_annex_1_of_its_data_protection_ordinance():
    assert dm.rule("Switzerland", "Switzerland")[1] == dm.INSIDE
    for place in ("Germany", "Iceland", "Liechtenstein", "Norway", dm.UK, "Monaco", "Gibraltar", "Uruguay"):
        assert _status(("Switzerland", place)) == dm.ADEQUATE, place
    assert _status(("Switzerland", dm.US)) == dm.ADEQUATE_IF
    assert "Swiss-US Data Privacy Framework" in dm.rule("Switzerland", dm.US)[2]
    assert _status(("Switzerland", "Canada")) == dm.ADEQUATE_IF
    for place in ("Japan", "Republic of Korea", "Brazil", "India"):  # on the EU's list, or nobody's: not on Annex 1
        assert _status(("Switzerland", place)) == dm.NEEDS_SAFEGUARD, place
    assert "FDPIC" in dm.rule("Switzerland", "Japan")[2] and dm.rule("Switzerland", "Japan")[0].startswith("Swiss")


def test_brazil_recognises_the_eea_and_nothing_else_yet():
    for place in ("Germany", "Ireland", "Norway", "Iceland"):  # Resolution CD/ANPD 32/2026 covers the EEA
        assert _status(("Brazil", place)) == dm.ADEQUATE, place
    for place in (dm.UK, dm.US, "Switzerland", "Japan", "Argentina"):  # adequate for the EU is not adequate for Brazil
        assert _status(("Brazil", place)) == dm.NEEDS_SAFEGUARD, place
    assert "standard contractual clauses" in dm.rule("Brazil", dm.UK)[2] and "19/2024" in dm.rule("Brazil", dm.UK)[2]


def test_japan_recognises_the_eea_and_the_uk():
    for place in ("France", "Norway", dm.UK):
        assert _status(("Japan", place)) == dm.ADEQUATE, place
    for place in (dm.US, "Singapore", "Switzerland"):
        assert _status(("Japan", place)) == dm.NEEDS_SAFEGUARD, place
    condition = dm.rule("Japan", dm.US)[2]
    assert "consent" in condition and "PPC" in condition and "CBPR" in condition


def test_singapore_china_and_the_african_rule_books_list_no_country_as_adequate():
    for origin, words in (("Singapore", ("legally enforceable obligations", "APEC")),
                          ("China", ("security assessment", "standard contract", "100,000")),
                          ("South Africa", ("section 72", "prior authorisation")),
                          ("Nigeria", ("NDPC", "section 43")),
                          ("Kenya", ("Data Commissioner", "section 49"))):
        assert dm.rule(origin, origin)[1] == dm.INSIDE, origin
        for place in (dm.UK, "Ireland", dm.US, "Japan"):
            law, status, condition = dm.rule(origin, place)
            assert status == dm.NEEDS_SAFEGUARD and law, (origin, place)
            assert all(w in condition for w in words), (origin, condition)


def test_india_allows_transfers_unless_restricted_and_says_when_its_rule_starts():
    law, status, condition = dm.rule("India", dm.UK)
    assert status == dm.ALLOWED and "section 16" in law
    assert "May 2027" in condition and "restrict" in condition
    assert dm.rule("India", "India")[1] == dm.INSIDE


def test_a_country_with_no_rule_book_is_never_guessed():
    assert dm.rule("Vietnam", dm.UK)[1] == dm.OUTSIDE
    assert dm.rule("United Arab Emirates", "Ireland")[1] == dm.OUTSIDE


def test_the_slide_wording_names_each_countrys_own_rule():
    for origin in dm.RULEBOOKS:
        for place in (dm.UK, "Ireland", dm.US, origin):
            law, status, condition = dm.rule(origin, place)
            text = dm.short(origin, place, status, condition)
            assert text and "UK adequacy" not in text and "EU adequacy" not in text, (origin, place, text)
    assert dm.short("Brazil", dm.UK, *dm.rule("Brazil", dm.UK)[1:]) == "Needs a safeguard: no Brazilian adequacy"
    assert dm.short(dm.UK, "India", *dm.rule(dm.UK, "India")[1:]) == "Needs a safeguard: no UK adequacy"


def test_questions_for_a_seller_outside_the_uk_and_eu_name_its_own_routes():
    out = dm.build({"it": {"it/a.txt": "Customer records are hosted in the United States."}},
                   {"seller": "China", "buyer": dm.UK, "data_room": "Ireland", "buyer_hosting": None})
    (q,) = out["questions"]
    assert "CAC" in q and "IDTA" not in q


def test_the_multinational_sample_gives_every_group_company_its_own_routes():
    parties, problems = dm.load_parties(MULTI)
    assert problems == [] and parties["buyer"] == dm.UK and parties["data_room"] == "Ireland"
    countries = [e["country"] for e in parties["entities"]]
    assert len(countries) == 11 and len(set(countries)) == 11
    us_sample = [e["country"] for e in dm.load_parties(ROOT / "data" / "deal_parties_us.yaml")[0]["entities"]]
    assert set(dm.RULEBOOKS) <= set(countries) | set(us_sample)  # every rule book is in use in a sample
    assert {"Europe", "Africa", "South Asia", "South-East Asia"} <= {dm.REGION[c] for c in countries}
    out = dm.build({"hr": {"hr/x.txt": "Payroll."}}, parties)
    for kind in ("due diligence", "data room", "HR clean team"):
        assert {r["from"] for r in out["routes"] if r["kind"] == kind} == set(countries), kind
    status = {(r["kind"], r["from"]): r["status"] for r in out["routes"]}
    assert status[("due diligence", "Brazil")] == dm.NEEDS_SAFEGUARD  # Brazil to the UK buyer: no adequacy
    assert status[("data room", "Brazil")] == dm.ADEQUATE              # Brazil to the Irish data room: covered
    assert status[("due diligence", "Japan")] == dm.ADEQUATE
    assert status[("due diligence", "India")] == dm.ALLOWED
    names = {r["from"]: r["entities"] for r in out["routes"] if r["kind"] == "due diligence"}
    assert all(len(v) == 1 and "(fictional)" not in v[0] for v in names.values())


def test_the_original_sample_is_unchanged_and_has_no_group_companies():
    parties, problems = dm.load_parties(ROOT / "data" / "deal_parties.yaml")
    assert problems == [] and "entities" not in parties and parties["seller"] == dm.UK
    assert dm.build({}, parties)["entities"] == []


def test_a_group_company_in_a_place_the_map_does_not_know_is_never_guessed(tmp_path):
    f = tmp_path / "p.yaml"
    f.write_text("seller: Netherlands\nbuyer: UK\ndata_room: Ireland\nseller_entities:\n"
                 "  - {name: Alpha BV, country: Netherlands}\n  - {name: Beta Ltd, country: Atlantis}\n"
                 "  - {name: Gamma, country: [1]}\n  - just a string\n", encoding="utf-8")
    parties, problems = dm.load_parties(f)
    assert [e["country"] for e in parties["entities"]] == ["Netherlands"] and len(problems) == 3
    out = dm.build({}, parties, problems)
    assert out["parties_given"] is False and any("group compan" in s for s in out["steps"])
    f.write_text("seller: Netherlands\nbuyer: UK\ndata_room: Ireland\nseller_entities: lots\n", encoding="utf-8")
    parties, problems = dm.load_parties(f)
    assert parties["entities"] == [] and problems


def _multi_status():
    from src.diligence.sample_deck import run_sample
    from src.diligence.status_deck import build_status
    record = run_sample()
    record["deal_map"] = dm.build({"hr": {"hr/x.txt": "x"}}, *dm.load_parties(MULTI))
    return record, build_status


def test_the_pack_shows_every_group_company_and_a_dropped_one_is_damage():
    record, build_status = _multi_status()
    m = build_status(copy.deepcopy(record), run_date="2026-12-10")["deal_map"]
    assert m["checked"] and len(m["entities"]) == 11
    good = record["deal_map"]
    for damage in ({**good, "routes": [r for r in good["routes"] if not (r["from"] == "Kenya" and r["kind"] == "due diligence")]},
                   {**good, "entities": good["entities"] + [{"name": "X", "country": "Atlantis"}]},
                   {**good, "entities": "x"},
                   {**good, "routes": [dict(r, entities=[1]) for r in good["routes"]]},
                   {**good, "routes": [dict(r, status=dm.ADEQUATE, short="Covered") if r["from"] == "China" else r
                                       for r in good["routes"]]}):
        bad = copy.deepcopy(record)
        bad["deal_map"] = damage
        assert build_status(bad, run_date="2026-12-10")["deal_map"]["checked"] is False


def test_the_deck_and_handover_notes_carry_the_group(tmp_path):
    from pptx import Presentation

    from src.diligence.handover import write_handover
    from src.diligence.status_deck import write_deck
    record, build_status = _multi_status()
    status = build_status(copy.deepcopy(record), run_date="2026-12-10")
    path = tmp_path / "d.pptx"
    write_deck(status, str(path))
    text = " ".join(sh.text_frame.text if sh.has_text_frame else " ".join(c.text for row in sh.table.rows for c in row.cells)
                    for s in Presentation(str(path)).slides for sh in s.shapes if sh.has_text_frame or sh.has_table)
    assert "11 group companies" in text and "Needs a safeguard: no Brazilian adequacy" in text
    write_handover(status, record, str(tmp_path / "h.md"))
    body = (tmp_path / "h.md").read_text(encoding="utf-8")
    assert "Brazil to United Kingdom" in body and "group companies" in body


def test_the_world_map_picture_shows_exactly_what_the_code_says():
    html = (ROOT / "docs" / "source" / "dealmap_world.html").read_text(encoding="utf-8")
    shown = sorted(re.findall(r'data-route="([^"]+)\|([^"]+)\|([^"]+)\|([^"]+)"', html))
    out = dm.build({}, *dm.load_parties(MULTI))
    code = sorted((r["kind"], r["from"], r["to"], r["status"]) for r in out["routes"]
                  if r["kind"] in ("due diligence", "data room"))
    assert shown == code and len(code) == 22
    assert "fictional" in html.lower() and "General Counsel decides" in html


def test_no_seller_sentence_reaches_the_map_record():
    parties, _ = dm.load_parties(MULTI)
    secret = "Customer ledgers for Lagos are copied nightly to a server in Germany."
    out = dm.build({"it": {"it/a.txt": secret}}, parties)
    assert secret not in json.dumps(out) and any(r["to"] == "Germany" for r in out["routes"])


def test_independent_check_findings_on_the_rule_books_are_closed():
    """Independent check, 10 Dec 2026: each of these was wrong or missing."""
    for origin in ("Switzerland", "Brazil", "Japan"):  # each recognises the whole EEA, so "the EU" unnamed is covered
        assert dm.rule(origin, dm.EEA_UNNAMED)[1] == dm.ADEQUATE, origin
    assert "Article 27" in dm.rule("Japan", dm.UK)[2]
    china = dm.rule("China", dm.UK)[2]
    assert all(w in china for w in ("1 million", "important data", "collective contracts", "Article 39"))
    assert "serving copy" in dm.rule("Kenya", dm.UK)[2] and "whitelist" in dm.rule("Nigeria", dm.UK)[2]
    india = dm.rule("India", dm.UK)[2]
    assert "13 May 2027" in india and "Gazette" in india and "IT Act" in india
    assert any("gov.br/anpd" in u for u in dm.RULEBOOKS["Brazil"]["sources"])


def test_a_settings_file_with_a_misspelt_ambiguous_or_repeated_entry_is_named(tmp_path):
    f = tmp_path / "p.yaml"
    f.write_text("seller: Netherlands\nbuyer: UK\ndata_room: Ireland\nseller_entity:\n  - {name: A, country: Kenya}\n",
                 encoding="utf-8")
    parties, problems = dm.load_parties(f)
    out = dm.build({}, parties, problems)
    assert problems and out["parties_given"] is False and any("seller_entity" in s for s in out["steps"])
    f.write_text("seller: Netherlands\nbuyer: UK\ndata_room: Ireland\nseller_entities:\n  - {name: A, country: Georgia}\n"
                 "  - {name: B, country: Kenya}\n  - {name: B, country: Kenya}\n", encoding="utf-8")
    parties, problems = dm.load_parties(f)
    assert [e["country"] for e in parties["entities"]] == ["Kenya"] and len(problems) == 2
    assert dm.country("Georgia") is None and dm.country("Kenya") == "Kenya"


def test_a_hand_edited_record_that_rewords_redirects_or_strips_is_damaged():
    record, build_status = _multi_status()
    good = record["deal_map"]

    def edit(kind, frm, **change):
        return {**good, "routes": [dict(r, **change) if (r["kind"], r["from"]) == (kind, frm) else r
                                   for r in good["routes"]]}
    kenya = {"name": "Corvane Meridian Kenya Ltd", "country": "Kenya"}
    law, status, condition = dm.rule("Brazil", "Ireland")
    redirected = dict(to="Ireland", rule=law, status=status, condition=condition,
                      short=dm.short("Brazil", "Ireland", status, condition))  # red turned green, consistently
    for damage in (edit("due diligence", "Nigeria", short="Covered: Nigerian law recognises it"),
                   edit("due diligence", "Brazil", **redirected),
                   edit("due diligence", "China", entities=[]),
                   {**good, "steps": []},
                   {**good, "entities": [e for e in good["entities"] if e != kenya],
                    "routes": [r for r in good["routes"] if r["from"] != "Kenya"]}):
        bad = copy.deepcopy(record)
        bad["deal_map"] = damage
        assert build_status(bad, run_date="2026-12-10")["deal_map"]["checked"] is False


def test_singapore_recognises_the_global_certifications_too():
    """Re-read 11 Dec 2026: Singapore recognises the Global CBPR and PRP certifications as well as the APEC ones
    (IMDA), and the Regulations were amended on 2 Mar and 1 Sep 2026, so a person checks the current text."""
    book = dm.RULEBOOKS["Singapore"]
    assert book["read"] == "11 Dec 2026"
    for text in (book["otherwise"], book["ask"]):
        assert "Global" in text and "APEC" in text, text
    assert "S 580/2026" in book["otherwise"] and "a person checks" in book["otherwise"]
    readme = (ROOT / "README.md").read_text(encoding="utf-8")
    assert "amended on 2 March and 1 September 2026" in readme  # the warning reaches the reader too
    assert any(urlparse(u).hostname == "www.imda.gov.sg" for u in book["sources"])
