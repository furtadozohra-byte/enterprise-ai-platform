"""The deal map (10 Dec 2026): where the target's personal data goes across borders, and which rule each route falls
under. Code, not AI: fixed country lists from the ICO and the European Commission, the data room's own words (never
HR's), and the deal team's own settings for where the parties are."""
import copy
import json
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
os.environ["PLATFORM_NO_DOTENV"] = "1"

from src.diligence import deal_map as dm  # noqa: E402

PARTIES = {"seller": dm.UK, "buyer": "Singapore", "data_room": "Ireland", "buyer_hosting": None}


def _docs(sentence, area="it", parties=PARTIES):
    return [r for r in dm.build({area: {f"{area}/a.txt": sentence}}, parties)["routes"] if r["kind"] == "documents"]


def _to(sentence, **k):
    return [(r["to"], r["status"]) for r in _docs(sentence, **k)]


def test_the_uk_rules_follow_the_ico_lists():
    assert dm.rule(dm.UK, dm.UK)[1] == dm.INSIDE
    for place in ("Ireland", "Germany", "Norway", "Gibraltar", "Republic of Korea", "Switzerland", "Isle of Man"):
        assert dm.rule(dm.UK, place)[1] == dm.ADEQUATE, place
    for place in ("Canada", "Japan", dm.US):
        assert dm.rule(dm.UK, place)[1] == dm.ADEQUATE_IF, place
    assert "UK Extension" in dm.rule(dm.UK, dm.US)[2]
    for place in ("India", "Singapore", "Brazil", "Philippines", "South Africa"):  # Brazil: EU adequacy, not UK
        assert dm.rule(dm.UK, place)[1] == dm.NEEDS_SAFEGUARD, place
    assert "IDTA" in dm.rule(dm.UK, "India")[2] and "transfer risk assessment" in dm.rule(dm.UK, "India")[2]


def test_the_eu_rules_follow_the_commission_list():
    assert dm.rule("Germany", "France")[1] == dm.INSIDE
    for place in (dm.UK, "Brazil", "Japan", "Republic of Korea", "Israel"):
        assert dm.rule("Germany", place)[1] == dm.ADEQUATE, place
    assert dm.rule("Germany", dm.US)[1] == dm.ADEQUATE_IF and "Data Privacy Framework" in dm.rule("Germany", dm.US)[2]
    assert dm.rule("Germany", "Gibraltar")[1] == dm.NEEDS_SAFEGUARD  # on the UK's list, not the EU's
    assert "standard contractual clauses" in dm.rule("Germany", "India")[2]
    assert dm.rule("Vietnam", dm.UK)[1] == dm.OUTSIDE  # no rule book (Singapore has one from the rule books, 10 Dec 2026)
    assert dm.rule(None, "India")[1] == dm.UNKNOWN


def test_every_way_of_writing_a_place_is_read_and_none_is_mistaken():
    assert _to("Customer data is stored in the U.S.") == [(dm.US, dm.ADEQUATE_IF)]
    assert _to("Backups are kept in the USA.") == [(dm.US, dm.ADEQUATE_IF)]
    assert _to("The CRM is hosted in New Jersey.") == [(dm.US, dm.ADEQUATE_IF)]  # never the island of Jersey
    assert _to("The CRM is hosted in Jersey.") == [("Jersey", dm.ADEQUATE)]
    assert _to("Payroll is processed in Northern Ireland.") == [(dm.UK, dm.INSIDE)]  # never Ireland
    assert _to("Shopper records are replicated to us-east-1.") == [(dm.US, dm.ADEQUATE_IF)]
    assert _to("Backups are replicated to eu-west-2.")[0][1] == dm.UNKNOWN  # London: an eu- code is not one country
    assert _to("Logs are copied to ap-southeast-1.")[0][1] == dm.UNKNOWN  # names no single country
    assert _to("Customer data is kept offshore.") == [("offshore", dm.UNKNOWN)]
    assert _to("Support for shoppers is provided from a team in India.") == [("India", dm.NEEDS_SAFEGUARD)]
    assert _to("Data is held in South Africa.") == [("South Africa", dm.NEEDS_SAFEGUARD)]  # never "Africa"


def test_hidden_spellings_are_still_read():
    assert _to("Data is held in Indаa.") == []  # a different word, not a look-alike of India
    assert _to("Data is held in Indiа.") == [("India", dm.NEEDS_SAFEGUARD)]  # Cyrillic a
    assert _to("Data is held in Ind​ia.") == [("India", dm.NEEDS_SAFEGUARD)]  # zero-width space
    assert _to("Data is held in the United States.") == [(dm.US, dm.ADEQUATE_IF)]  # non-breaking space


def test_a_place_with_no_data_wording_or_plain_words_is_not_a_route():
    assert _to("The EU AI Act applies to the chatbot.") == []
    assert _to("Our founders met in India.") == []
    assert _to("Please send us the report.") == []  # "us" in lower case is not the United States


def test_a_sentence_that_may_say_the_data_is_not_there_is_listed_and_marked():
    (r,) = _docs("No customer data is stored in the US.")
    assert r["to"] == dm.US and r["maybe_not"] == [dm.label("it", "it/a.txt")]


def test_a_missing_or_named_safeguard_is_recorded_from_the_documents_own_words():
    (r,) = _docs("Customer reports are stored in the United States without a recorded transfer assessment.",
                 area="compliance")
    assert r["safeguard_missing"] == [dm.label("compliance", "compliance/a.txt")] and r["personal_data"] == [dm.label("compliance", "compliance/a.txt")]
    (r,) = _docs("Customer records sent to India are covered by the IDTA.")
    assert r["safeguard_named"] == [dm.label("it", "it/a.txt")] and r["safeguard_missing"] == []
    (r,) = _docs("The IDTA for the data held in India has not been signed.")
    assert r["safeguard_missing"] == [dm.label("it", "it/a.txt")]


def test_hr_documents_are_never_read_but_their_route_is_shown():
    out = dm.build({"hr": {"hr/a.txt": "Payroll for Priya Shah is processed in India."}}, PARTIES)
    assert not [r for r in out["routes"] if r["kind"] == "documents"]
    (hr,) = [r for r in out["routes"] if r["kind"] == "HR clean team"]
    assert hr["to"] == "Singapore" and hr["status"] == dm.NEEDS_SAFEGUARD and hr["documents"] == []
    assert "Priya" not in json.dumps(out) and "hr" not in out["read"]


def test_the_deals_own_routes_come_from_the_deal_teams_settings():
    out = dm.build({}, PARTIES)
    kinds = {r["kind"]: r for r in out["routes"]}
    assert kinds["due diligence"]["to"] == "Singapore" and kinds["due diligence"]["status"] == dm.NEEDS_SAFEGUARD
    assert kinds["data room"]["to"] == "Ireland" and kinds["data room"]["status"] == dm.ADEQUATE
    assert any("Taylor Wessing" in x and "Singapore" in x for x in out["steps"])


def test_the_buyers_plan_to_move_systems_is_a_route_and_an_unknown_destination_is_a_step():
    out = dm.build({"value": {"value/v.txt": "Save money by moving cloud hosting onto the buyer's contract."}}, PARTIES)
    (plan,) = [r for r in out["routes"] if r["kind"] == "buyer's plan"]
    assert plan["to"] == "not given" and plan["status"] == dm.UNKNOWN
    assert any("Buyer's IT lead" in x for x in out["steps"])
    out = dm.build({"value": {"value/v.txt": "Save money by moving cloud hosting onto the buyer's contract."}},
                   dict(PARTIES, buyer_hosting="India"))
    assert any("General Counsel to set the safeguard for moving the target's data to India" in x for x in out["steps"])


def test_parties_not_given_or_wrong_are_never_guessed(tmp_path):
    parties, problems = dm.load_parties(tmp_path / "missing.yaml")
    assert parties == {"seller": None, "buyer": None, "data_room": None, "buyer_hosting": None} and problems
    out = dm.build({"it": {"it/a.txt": "Data is held in India."}}, parties, problems)
    assert all(r["status"] == dm.UNKNOWN for r in out["routes"]) and out["parties_given"] is False
    assert any("Deal team to set where the seller, buyer, data room are" in x for x in out["steps"])
    f = tmp_path / "p.yaml"
    f.write_text("seller: Atlantis\nbuyer: [1]\ndata_room: UK\n", encoding="utf-8")
    parties, problems = dm.load_parties(f)
    assert parties["seller"] is None and parties["buyer"] is None and parties["data_room"] == dm.UK
    assert len(problems) == 2
    f.write_text("seller: [unclosed\n", encoding="utf-8")
    assert dm.load_parties(f)[0]["seller"] is None
    assert dm.load_parties(ROOT / "data" / "deal_parties.yaml") == (PARTIES, [])


def test_questions_for_the_seller_are_the_platforms_own_words():
    out = dm.build({"compliance": {"compliance/a.txt": "Customer reports are stored in the United States without a "
                                                       "recorded transfer assessment."}}, PARTIES)
    (q,) = out["questions"]
    assert "Data Privacy Framework" in q and "without a recorded" not in q
    out = dm.build({"compliance": {"compliance/a.txt": "A data protection officer was appointed."}}, PARTIES)
    assert out["questions"] == ["Please list every country outside United Kingdom where personal data is stored, "
                                "accessed or supported from, and the safeguard for each."]


def _status():
    from src.diligence.sample_deck import run_sample
    from src.diligence.status_deck import build_status
    return run_sample(), build_status


def test_the_pack_shows_the_routes_and_never_the_sellers_sentences():
    record, build_status = _status()
    status = build_status(copy.deepcopy(record), run_date="2026-12-06")
    m = status["deal_map"]
    assert m["checked"] and [r["to"] for r in m["routes"]] == ["Singapore", "Singapore", dm.US, "not given", "Ireland"]
    assert "Customer reports are stored" not in json.dumps(m)
    assert any("Data Privacy Framework" in s for s in status["next_steps"]) is False  # questions go to the seller
    assert any("General Counsel to put a transfer safeguard in place" in s for s in status["next_steps"])


def test_a_damaged_deal_map_never_reads_as_no_transfers():
    record, build_status = _status()
    for damage in (None, "junk", {"checked": True, "routes": "x"},
                   {**record["deal_map"], "routes": record["deal_map"]["routes"] + [{"to": "India"}]},
                   {**record["deal_map"], "parties": {"seller": 1}}, {**record["deal_map"], "questions": [1]}):
        bad = copy.deepcopy(record)
        bad["deal_map"] = damage
        status = build_status(bad, run_date="2026-12-06")
        assert status["deal_map"]["checked"] is False and status["deal_map"]["routes"] == []
        assert any("the deal map is missing or its record is damaged" in s for s in status["next_steps"])


def _slide_texts(path):
    from pptx import Presentation
    out = []
    for slide in Presentation(str(path)).slides:
        parts = []
        for sh in slide.shapes:
            if sh.has_text_frame:
                parts.append(sh.text_frame.text)
            if getattr(sh, "has_table", False) and sh.has_table:
                parts += [c.text for row in sh.table.rows for c in row.cells]
        out.append(" ".join(parts))
    return out


def test_the_deck_slide_and_the_handover_notes_carry_the_map(tmp_path):
    from src.diligence.handover import write_handover
    from src.diligence.status_deck import write_deck
    record, build_status = _status()
    status = build_status(copy.deepcopy(record), run_date="2026-12-06")
    write_deck(status, str(tmp_path / "d.pptx"))
    text = _slide_texts(tmp_path / "d.pptx")
    (page,) = [t for t in text if "Personal data crossing borders" in t]
    assert "Needs a safeguard: no UK adequacy" in page and "a place not given" in page
    assert "Customer reports are stored" not in page
    write_handover(status, record, str(tmp_path / "h.md"))
    notes = (tmp_path / "h.md").read_text(encoding="utf-8")
    assert "## Personal data crossing borders" in notes and "Data transfer questions for the seller" in notes
    bad = copy.deepcopy(record)
    bad["deal_map"] = "junk"
    status = build_status(bad, run_date="2026-12-06")
    write_deck(status, str(tmp_path / "e.pptx"))
    text = _slide_texts(tmp_path / "e.pptx")
    (page,) = [t for t in text if "Personal data crossing borders" in t]
    assert "Not checked in this run, or its record is damaged" in page


def test_the_seller_gets_the_transfer_questions_in_the_request_list():
    from src.diligence import seller_qa
    record, build_status = _status()
    status = build_status(copy.deepcopy(record), run_date="2026-12-06")
    questions, ran = seller_qa.gap_questions(status)
    assert "personal data crossing borders" in ran
    assert [q["question"] for q in questions if q["topic"] == "personal data crossing borders"] == \
        status["deal_map"]["questions"]


# --- Independent check, 10 Dec 2026: each of these was read wrongly before its fix ---------------------------

def test_a_plan_sentence_keeps_its_places_and_transferred_under_a_contract_is_not_a_plan():
    out = dm.build({"value": {"value/v.txt": "Customer data held in India will be moved to the buyer's cloud."}}, PARTIES)
    kinds = {(r["kind"], r["to"]) for r in out["routes"]}
    assert ("buyer's plan", "not given") in kinds and ("documents", "India") in kinds
    out = dm.build({"legal": {"legal/a.txt": "Customer data in the US is transferred under the buyer's contract."}},
                   PARTIES)
    assert not [r for r in out["routes"] if r["kind"] == "buyer's plan"]
    assert ("documents", dm.US) in {(r["kind"], r["to"]) for r in out["routes"]}


def test_the_name_of_a_law_or_a_safeguard_is_not_a_place():
    assert _to("Transfers to India of customer data use the EU SCCs.") == [("India", dm.NEEDS_SAFEGUARD)]
    assert _to("Customer data is transferred to the US under the EU-US Data Privacy Framework.") == \
        [(dm.US, dm.ADEQUATE_IF)]
    assert _to("The EU AI Act requires us to keep records of customer data.") == []
    assert _to("The UK GDPR applies to customer data.") == []
    assert _to("Customer data is stored in the EU.") == [(dm.EEA_UNNAMED, dm.ADEQUATE)]


def test_a_cloud_region_is_tied_to_a_country_only_where_its_code_says_so():
    assert _to("Customer data is stored in eu-west-2.")[0][1] == dm.UNKNOWN  # London, not the EEA
    assert _to("Customer data is stored in eu-central-2.")[0][1] == dm.UNKNOWN  # Zurich
    assert _to("Shopper records are replicated to us-east-1.") == [(dm.US, dm.ADEQUATE_IF)]
    assert _to("Please send me central customer records.") == []
    assert _to("Our us central customer records are shared.") == []


def test_outside_a_country_is_never_read_as_inside_it():
    assert _to("Customer data is hosted outside the UK.") == [("outside the UK", dm.UNKNOWN)]
    assert _to("Customer data is backed up outside the EEA.") == [("outside the EEA", dm.UNKNOWN)]


def test_places_that_share_a_name_with_a_country_are_read_as_the_right_one():
    assert _to("Customer data is held in New England.") == [(dm.US, dm.ADEQUATE_IF)]
    assert _to("Customer data is held in Jersey City.") == [(dm.US, dm.ADEQUATE_IF)]
    assert _to("Customer data is held in New Mexico.") == [(dm.US, dm.ADEQUATE_IF)]
    assert _to("Customer data is held in Dubai.") == [("United Arab Emirates", dm.NEEDS_SAFEGUARD)]
    assert _to("Customer data is stored in the UK and Georgia.")[0][1] == dm.UNKNOWN  # country or US state
    assert _to("Customer data is held in Korea.")[0][1] == dm.UNKNOWN  # North or South


def test_a_hand_edited_deal_map_that_drops_or_softens_a_route_is_damaged():
    record, build_status = _status()
    good = record["deal_map"]
    india = {**good["routes"][0], "kind": "documents", "to": "India", "status": dm.INSIDE,
             "condition": "stays in the UK", "short": "No restricted transfer: stays in the UK"}
    for damage in ({**good, "routes": []},
                   {**good, "routes": [r for r in good["routes"] if r["to"] != "Singapore"]},
                   {**good, "routes": good["routes"] + [india]}):
        bad = copy.deepcopy(record)
        bad["deal_map"] = damage
        assert build_status(bad, run_date="2026-12-06")["deal_map"]["checked"] is False


def test_the_slide_survives_a_hand_edited_status(tmp_path):
    from src.diligence.status_deck import write_deck
    record, build_status = _status()
    status = build_status(copy.deepcopy(record), run_date="2026-12-06")
    status["deal_map"] = {"checked": True, "routes": [{}, "x"], "parties": "x"}
    write_deck(status, str(tmp_path / "d.pptx"))


def test_every_country_in_the_world_is_known_so_none_is_missed():
    """10 Dec 2026: "Customer data is stored in Ghana" was missed altogether: the map knew about 70 countries."""
    from src.diligence.countries import WORLD
    assert len(WORLD) == 249
    for place in ("Ghana", "Rwanda", "Peru", "Iceland", "Mongolia", "Fiji", "Cayman Islands"):
        got = _to(f"Customer data is stored in {place}.")
        assert got and got[0][0] == place, (place, got)
    assert _to("Customer data is stored in Ghana.") == [("Ghana", dm.NEEDS_SAFEGUARD)]
    assert _to("Customer data is stored in Iceland.") == [("Iceland", dm.ADEQUATE)]  # in the EEA
    assert _to("Customer data is stored in the Ivory Coast.") == [("Côte d'Ivoire", dm.NEEDS_SAFEGUARD)]
    assert _to("Customer data is stored in the Democratic Republic of the Congo.") == \
        [("Democratic Republic of the Congo", dm.NEEDS_SAFEGUARD)]
    assert _to("Customer data is stored in the Congo.")[0][1] == dm.UNKNOWN  # which of the two Congos


def test_a_country_that_is_also_a_name_or_a_word_needs_to_read_as_a_place():
    assert _to("Chad sent the customer files.") == []
    assert _to("Jordan stored the customer contracts.") == []
    assert _to("Customer data is held in Jordan.") == [("Jordan", dm.NEEDS_SAFEGUARD)]
    assert _to("The china plates are stored in the canteen.") == []
    assert _to("Customer data is held in China.") == [("China", dm.NEEDS_SAFEGUARD)]


def test_other_usual_spellings_are_read_and_an_ambiguous_setting_is_not_guessed():
    """Independent check, 10 Dec 2026: each of these was missed, or crashed."""
    for text, place in (("Macau", "Macao"), ("Macedonia", "North Macedonia"), ("Cote d'Ivoire", "Côte d'Ivoire"),
                        ("Timor Leste", "Timor-Leste"), ("St Kitts and Nevis", "Saint Kitts and Nevis"),
                        ("St. Lucia", "Saint Lucia"), ("Curacao", "Curaçao"), ("New Guinea", "Papua New Guinea")):
        got = _to(f"Customer data is stored in {text}.")
        assert got and got[0][0] == place, (text, got)
    assert _to("Customer data is stored in Saint Martin.")[0][0].startswith("Saint Martin")
    assert dm.country("Congo") is None and dm.country("Korea") is None and dm.country("Cote d'Ivoire") == "Côte d'Ivoire"


def test_a_long_document_with_no_full_stops_is_read_quickly():
    import time
    text = "Chad Jordan India Niger Mali Peru Oman stored held " * 1000  # about 50,000 characters, one sentence
    start = time.perf_counter()
    dm.build({"it": {"it/a.txt": text}}, PARTIES)
    assert time.perf_counter() - start < 3
