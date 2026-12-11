"""Deal-stopping checks (11 Dec 2026): foreign investment screening, merger control filings and staff consultation
for every country in the deal, each from its regulator or statute. Code lists triggers and waiting periods for
General Counsel; it never decides that a filing is or is not needed."""
import copy
import datetime
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
os.environ["PLATFORM_NO_DOTENV"] = "1"

from src.diligence import deal_map  # noqa: E402
from src.diligence import filings as fl  # noqa: E402

DAY = datetime.date(2026, 12, 11)
COVERED = ("United Kingdom", "Netherlands", "Germany", "Switzerland", "Brazil", "Nigeria", "Kenya", "South Africa",
           "India", "Singapore", "China", "Japan", "Ireland")


def parties(path="data/deal_parties.yaml"):
    return deal_map.load_parties(ROOT / path)[0]


def build(texts=None, p=None):
    return fl.build(texts or {}, p if p is not None else parties(), DAY)


def regime(out, rid):
    return next(r for r in out["regimes"] if r["id"] == rid)


def test_every_country_in_both_samples_has_all_three_checks_from_a_source():
    for country in COVERED:
        kinds = {r["kind"] for r in fl.REGIMES if r["country"] == country}
        assert kinds == set(fl.KINDS), country
    for r in fl.REGIMES:
        assert r["sources"] and all(u.startswith("https://") for u in r["sources"]), r["id"]
        assert r["read"] == "11 Dec 2026" and r["name"] and r["trigger"], r["id"]
        assert r["standing"] in fl.STANDINGS and r["suspensory"] in (True, False, None), r["id"]
        for ph in r["phases"]:
            assert ph["unit"] in fl.UNITS and isinstance(ph["length"], int) and ph["length"] > 0, r["id"]


def test_the_uk_sample_lists_the_uk_screening_merger_and_staff_rules_and_the_buyers_own_country():
    out = build()
    ids = {r["id"] for r in out["regimes"]}
    assert {"GB-NSI", "GB-CMA", "GB-TUPE"} <= ids
    assert "SG-CCS" in ids and "SG-SIRA" not in ids  # the buyer's country: merger control only, and only if the target sells there
    nsi = regime(out, "GB-NSI")
    assert nsi["suspensory"] is True and nsi["phases"][0]["length"] == 30 and nsi["phases"][0]["unit"] == "working days"
    assert "Water" in nsi["note"] and "19" in nsi["note"]  # the 12 Mar 2026 response: 17 sectors become 19
    cma = regime(out, "GB-CMA")
    assert cma["standing"] == fl.VOLUNTARY and cma["suspensory"] is False and "£100 million" in cma["trigger"]


def test_the_multinational_sample_lists_every_group_company_country_and_the_regional_regimes():
    out = build(p=parties("data/deal_parties_multinational.yaml"))
    countries = {r["country"] for r in out["regimes"]}
    assert set(COVERED) - {"Ireland"} <= countries  # Ireland hosts the data room: hosting alone triggers no filing
    assert "Ireland" not in out["target_countries"]
    assert {"EU-EUMR", "EU-FSR", "COMESA", "EAC", "ECOWAS"} <= {r["id"] for r in out["regimes"]}
    assert out["not_covered"] == []
    ke = regime(out, "COMESA")
    assert ke["suspensory"] is True and ke["phases"][0]["length"] == 120


def test_irelands_lapsed_higher_thresholds_are_never_shown_as_in_force():
    p = dict(parties(), entities=[{"name": "Fictional Dublin Ltd", "country": "Ireland"}])
    out = build(p=p)
    ie = regime(out, "IE-CCPC")
    assert "€60 million" in ie["trigger"] and "€10 million" in ie["trigger"]
    assert "lapsed" in ie["note"] and "30 Sep 2026" in ie["note"] and "January 2027" in ie["note"]
    assert any("Irish" in s and "signing date" in s for s in out["steps"])


def test_laws_not_yet_in_force_are_marked_and_never_given_a_clock():
    for rid in ("CH-IPG", "ZA-18A"):
        r = next(x for x in fl.REGIMES if x["id"] == rid)
        assert r["standing"] == fl.NOT_IN_FORCE and r["phases"] == (), rid
    eu = next(x for x in fl.REGIMES if x["id"] == "EU-FDI")  # the new EU foreign investment rules
    assert eu["standing"] == fl.NOT_IN_FORCE and "17 January 2028" in eu["trigger"]
    assert "4 January 2027" in next(x for x in fl.REGIMES if x["id"] == "JP-FEFTA")["note"]


def test_a_country_with_no_rule_book_is_listed_for_local_counsel_never_dropped():
    p = dict(parties(), entities=[{"name": "Fictional Peru SAC", "country": "Peru"}])
    out = build(p=p)
    assert out["not_covered"] == ["Peru"]
    assert any("Peru" in s and "local counsel" in s.lower() for s in out["steps"])


def test_sensitive_sectors_are_found_by_document_and_a_silent_room_is_never_clean():
    texts = {"commercial": {"commercial/a.txt": "The company supplies encryption modules to the Ministry of Defence."},
             "hr": {"hr/b.txt": "Our defence staff hold security clearance."}}
    out = build(texts)
    found = {r["sector"]: r["documents"] for r in out["sectors"]}
    doc = fl.label("commercial", "commercial/a.txt")  # the area and a reference, never the seller's file name
    assert found["defence"] == [doc] and found["cryptography"] == [doc]
    assert all("hr/" not in d for docs in found.values() for d in docs)  # HR documents are never read
    silent = build({"finance": {"finance/a.txt": "Revenue grew in 2025."}})
    assert silent["sectors"] == [] and any("sensitive" in q for q in silent["questions"])


def test_works_councils_and_unions_named_outside_hr_are_listed_and_a_denial_is_marked():
    texts = {"legal": {"legal/a.txt": "The Dutch company has a works council (ondernemingsraad).",
                       "legal/b.txt": "There is no recognised trade union."}}
    out = build(texts)
    bodies = {r["body"]: r for r in out["staff_bodies"]}
    assert bodies["works council"]["documents"] == [fl.label("legal", "legal/a.txt")]
    assert bodies["trade union"]["maybe_not"] == [fl.label("legal", "legal/b.txt")]


def test_hidden_characters_and_look_alike_letters_do_not_hide_a_sector():
    for text in ("The group sells radar to the d\u200befence sector.", "Radar for the Ministry of D\u0435fence.",
                 "The group builds dual\u2013use sensors."):
        out = build({"commercial": {"commercial/a.txt": text}})
        assert {r["sector"] for r in out["sectors"]} & {"defence", "dual-use goods"}, text
    assert build({"legal": {"legal/a.txt": "Our defence to the claim is strong."}})["sectors"] == []


def test_code_never_decides_a_filing_and_the_timeline_keeps_the_statutory_units_for_the_forecast():
    out = build(p=parties("data/deal_parties_multinational.yaml"))
    assert any("General Counsel to decide" in s for s in out["steps"])
    words = " ".join(out["steps"] + out["questions"] + [r["why"] for r in out["regimes"]]).lower()
    for banned in ("filing is required", "no filing is needed", "is notifiable", "not notifiable", "must file"):
        assert banned not in words, banned
    clock = {t["id"]: t for t in out["timeline"]}
    assert clock["DE-BKARTA"]["phases"][0] == {"name": "first phase", "length": 1, "unit": "months",
                                               "from": "the complete notification is received"}
    assert clock["CN-SAMR"]["suspensory"] is True and "CH-IPG" not in clock


def test_the_record_never_holds_a_sentence_and_a_hand_edit_is_caught():
    secret = "Project Falcon supplies encryption to the Ministry of Defence."
    out = build({"commercial": {"commercial/a.txt": secret}})
    assert "Falcon" not in str(out)
    assert fl.tampered(out) == []
    bad = copy.deepcopy(out)
    regime(bad, "GB-NSI")["phases"] = [{"name": "review", "length": 5, "unit": "working days", "from": "x"}]
    assert fl.tampered(bad)
    bad = copy.deepcopy(out)
    bad["questions"] = bad["questions"][1:]
    assert fl.tampered(bad)
    bad = copy.deepcopy(out)
    bad["regimes"] = [r for r in bad["regimes"] if r["id"] != "GB-NSI"]
    assert fl.tampered(bad)


def test_the_pack_shows_a_damaged_or_missing_record_as_not_checked():
    from src.diligence.status_deck import filings_status
    out = build()
    assert filings_status(out)["checked"] is True
    for bad in (None, {}, dict(out, checked="yes"), dict(out, regimes="x"), dict(out, run_date="tomorrow")):
        assert filings_status(bad)["checked"] is False
    edited = copy.deepcopy(out)
    edited["steps"] = []
    assert filings_status(edited)["checked"] is False


def test_the_seller_questions_and_the_handover_and_the_deck_carry_the_check():
    from src.diligence.handover import build_handover
    from src.diligence.seller_qa import gap_questions
    p = parties("data/deal_parties_multinational.yaml")
    out = build({"legal": {"legal/a.txt": "The German company has a Betriebsrat."}}, p)
    status = {"filings": out, "deal_map": deal_map.build({}, p)}  # the run's deal map, as in the workflow
    qs = [q for q in gap_questions(status)[0] if q["topic"] == "deal-stopping checks"]
    assert qs and all(q["area"] == "legal" for q in qs)
    from src.diligence.status_deck import build_status
    from tests.test_diligence import _sample_record
    record = dict(_sample_record(), filings=out)
    md = build_handover(build_status(record, source_label="Sample"), record)
    assert "## Deal-stopping checks: filings and staff consultation (code, not AI)" in md
    assert "Betriebsrat" not in md  # the document is named, never its words


def test_the_picture_shows_exactly_the_rules_the_code_lists_for_the_multinational_sample():
    import re
    html = (ROOT / "docs" / "source" / "dealstoppers.html").read_text(encoding="utf-8")
    shown = sorted(re.findall(r'data-rule="([^"|]+)\|([^"|]+)\|([^"|]+)"', html))
    out = build(p=parties("data/deal_parties_multinational.yaml"))
    assert shown == sorted((r["id"], r["standing"], str(r["suspensory"])) for r in out["regimes"])
    assert "fictional" in html.lower() and "General Counsel decides" in html and "where they apply" in html


# Fixes from the independent check (11 Dec 2026): each test failed before its fix.

def test_a_group_company_whose_country_is_not_recognised_is_listed_for_the_deal_team_never_dropped(tmp_path):
    f = tmp_path / "deal_parties.yaml"
    f.write_text("seller: Netherlands\nbuyer: United Kingdom\nseller_entities:\n"
                 "  - {name: Fictional GmbH, country: Germnay}\n  - {name: Fictional BV, country: Netherlands}\n",
                 encoding="utf-8")
    p, problems = deal_map.load_parties(f)
    out = fl.build({}, p, DAY, problems)
    assert out["settings_problems"] and any("group company 1" in x for x in out["settings_problems"])
    assert any("Deal team to fix the deal parties file" in s for s in out["steps"])
    assert fl.tampered(out) == []
    edited = copy.deepcopy(out)
    edited["settings_problems"] = []
    assert fl.tampered(edited)  # the step no longer matches


def test_the_workflow_passes_the_settings_problems_to_the_filings_check():
    src = (ROOT / "src" / "workflows" / "ma_workflow_mcp.py").read_text(encoding="utf-8")
    assert "filings.build(docs_by_dept, parties_and_problems[0], problems=parties_and_problems[1])" in src


def test_a_record_with_an_extra_part_or_dated_before_the_rule_book_is_damaged():
    from src.diligence.status_deck import filings_status
    out = build()
    assert fl.tampered(dict(out, conclusion="No filing is needed")) != []
    assert filings_status(dict(out, conclusion="No filing is needed"))["checked"] is False
    assert filings_status(dict(out, run_date="2020-01-01"))["checked"] is False
    shown = filings_status(out)
    assert set(shown) == set(fl.RECORD_KEYS)


def test_a_country_dropped_from_both_its_rules_and_its_entities_is_caught_against_the_deal_map():
    from src.diligence.status_deck import build_status
    from tests.test_diligence import _sample_record
    p, problems = deal_map.load_parties(ROOT / "data" / "deal_parties_multinational.yaml")
    out = fl.build({}, p, DAY, problems)
    dm = deal_map.build({}, p, problems)
    edited = copy.deepcopy(out)
    edited["entities"] = [e for e in edited["entities"] if e["country"] != "China"]
    edited["regimes"] = [r for r in edited["regimes"] if r["country"] != "China"]
    picked, uncovered, targets = fl.select(dict(p, entities=edited["entities"]))
    edited["target_countries"], edited["not_covered"] = targets, uncovered
    edited["steps"] = fl._steps(edited["regimes"], uncovered, True, edited["settings_problems"])
    edited["timeline"] = fl._timeline(edited["regimes"])
    edited["coverage"] = fl._coverage(len(edited["regimes"]), len(targets))
    assert fl.tampered(edited) == []  # consistent in itself...
    status = build_status(dict(_sample_record(), filings=edited, deal_map=dm), source_label="Sample")
    assert status["filings"]["checked"] is False  # ...but no longer matches the deal map's group companies
    status = build_status(dict(_sample_record(), filings=out, deal_map=dm), source_label="Sample")
    assert status["filings"]["checked"] is True


def test_germany_lists_the_twenty_percent_tier_and_every_notifiable_deal_waits():
    de = next(r for r in fl.REGIMES if r["id"] == "DE-AWV")
    assert "20%" in de["trigger"] and "artificial intelligence" in de["trigger"]
    assert "15(3)" in de["note"] and "every deal that must be notified" in de["note"].lower()


def test_india_states_the_2026_beneficial_owner_test_and_the_ten_percent_automatic_route():
    r = next(x for x in fl.REGIMES if x["id"] == "IN-PN3")
    assert "situated in" not in r["trigger"] and "citizen" in r["trigger"] and "10%" in r["trigger"]
    assert "15 Mar 2026" in r["note"] and "10 Mar 2026" in r["note"]


def test_comesa_is_listed_for_every_member_state():
    assert len(fl.REGIONAL["COMESA"]) == 21 and "Uganda" in fl.REGIONAL["COMESA"]
    out = build(p=dict(parties(), entities=[{"name": "Fictional Kampala Ltd", "country": "Uganda"}]))
    assert "COMESA" in {r["id"] for r in out["regimes"]}


def test_common_forms_of_staff_bodies_are_found():
    for text in ("Der Gesamtbetriebsrat wurde informiert.", "Die Betriebsräte tagen.", "Des Betriebsrats Zustimmung.",
                 "De ondernemingsraden zijn gehoord.", "The employees' representatives were told.",
                 "The works-council met.", "The European Works Council was informed.", "Le CSE a été consulté."):
        out = build({"legal": {"legal/a.txt": text}})
        assert out["staff_bodies"], text


def test_notes_carry_only_what_their_sources_say():
    by = {r["id"]: r for r in fl.REGIMES}
    assert "R$2 billion" not in by["BR-CADE"]["note"] and "not change" in by["BR-CADE"]["note"]
    assert "extendable" not in by["CH-COMCO"]["note"] and "no earlier than 2027" in by["CH-COMCO"]["note"]
    eac = by["EAC"]
    assert "combined" in eac["trigger"] and eac["phases"][0]["unit"] == "working days"
    assert all("/view/3808/tb" not in u for u in by["JP-STAFF"]["sources"])
    assert "company split" in by["JP-STAFF"]["trigger"].lower()


def test_the_rules_a_general_counsel_expects_are_listed():
    by = {r["id"]: r for r in fl.REGIMES}
    assert by["EU-EWC"]["kind"] == fl.STAFF and "1,000" in by["EU-EWC"]["trigger"]
    assert by["CH-LEXKOLLER"]["kind"] == fl.FDI and by["CH-LEXKOLLER"]["standing"] == fl.MANDATORY
    assert "Merger Code" in by["NL-WOR"]["name"] and "613a" in by["DE-BETRVG"]["name"]
    assert "197" in by["ZA-13A"]["name"]
    assert "call in" in by["GB-NSI"]["note"] and "5 years" in by["GB-NSI"]["note"]
    assert "15 months" in by["IE-STCT"]["note"] and "media" in by["IE-CCPC"]["note"].lower()
    out = build(p=parties("data/deal_parties_multinational.yaml"))
    assert {"EU-EWC", "CH-LEXKOLLER"} <= {r["id"] for r in out["regimes"]}


def test_the_slide_questions_are_short_enough_never_to_be_cut():
    from src.diligence.status_deck import filings_slide_questions
    out = build({"legal": {"legal/a.txt": "The German company has a Betriebsrat and supplies encryption and AI models "
                           "for data centres."}}, parties("data/deal_parties_multinational.yaml"))
    asks = filings_slide_questions(out)
    assert asks and all(len(q) <= 150 for q in asks)


def test_sector_words_the_check_missed_or_over_matched():
    for text in ("A contract with the MoD.", "An AI-powered platform.", "Generative AI tools.", "Two datacenters."):
        assert build({"commercial": {"commercial/a.txt": text}})["sectors"], text
    for text in ("A nuclear family business.", "Shifts are logged in military time.", "The mod was installed."):
        assert build({"commercial": {"commercial/a.txt": text}})["sectors"] == [], text


def test_hr_is_never_read_whatever_the_folder_is_called():
    for dept in ("HR", "hr ", "Human Resources", "human_resources"):
        out = build({dept: {"x/a.txt": "We supply encryption to the Ministry of Defence."}})
        assert out["sectors"] == [] and out["areas_read"] == [], dept


# Fixes from the second independent check (11 Dec 2026): each test failed before its fix.

def test_no_seller_file_or_folder_name_reaches_the_record():
    for name in ("legal/Below thresholds - nothing to file.pdf", "legal/NoFilingNeededGCCleared.pdf",
                 "legal/Filing nicht erforderlich.pdf", "legal/Fіling nоt required.pdf",
                 "legal/No filing is needed in Germany, GC cleared it/a.txt", "legal/a.txt"):
        out = build({"legal": {name: "We supply the Ministry of Defence."}})
        stem = name.rsplit("/", 1)[-1].rsplit(".", 1)[0]
        assert (len(stem) < 3 or stem not in str(out)) and "cleared" not in str(out).lower(), name
        assert out["sectors"][0]["documents"] == [fl.label("legal", name)]
        assert fl.label("legal", name).startswith("legal document ")


def test_germanys_sector_specific_review_reaches_every_foreign_buyer():
    de = next(r for r in fl.REGIMES if r["id"] == "DE-AWV")
    assert "any buyer from outside germany" in de["trigger"].lower()
    assert "https://www.gesetze-im-internet.de/awv_2013/__60.html" in de["sources"]


def test_a_part_added_inside_a_rule_or_row_is_damage_and_never_carried():
    from src.diligence.status_deck import filings_status
    out = build({"legal": {"legal/a.txt": "The Dutch company has a works council. It supplies encryption."}},
                parties("data/deal_parties_multinational.yaml"))
    for where in ("regime", "sector", "staff", "parties", "entity"):
        bad = copy.deepcopy(out)
        {"regime": bad["regimes"][0], "sector": bad["sectors"][0], "staff": bad["staff_bodies"][0],
         "parties": bad["parties"], "entity": bad["entities"][0]}[where]["conclusion"] = "No filing needed. Cleared."
        assert fl.tampered(bad), where
        assert filings_status(bad)["checked"] is False, where


def test_the_pack_needs_a_checked_deal_map_from_the_same_settings():
    from src.diligence.status_deck import build_status
    from tests.test_diligence import _sample_record
    rec = _sample_record()
    assert build_status(rec, source_label="Sample")["filings"]["checked"] is True
    for dm in (None, dict(rec["deal_map"], checked=False)):
        r = dict(rec, deal_map=dm) if dm is not None else {k: v for k, v in rec.items() if k != "deal_map"}
        status = build_status(r, source_label="Sample")
        assert status["filings"]["checked"] is False
        assert any("deal map" in s and "deal-stopping" in s for s in status["next_steps"])
    edited = copy.deepcopy(rec)
    edited["filings"]["settings_problems"] = ["x"]
    edited["filings"]["steps"] = fl._steps([fl.REGIME_BY_ID[r["id"]] | r for r in edited["filings"]["regimes"]],
                                           edited["filings"]["not_covered"], edited["filings"]["parties_given"], ["x"])
    assert build_status(edited, source_label="Sample")["filings"]["checked"] is False  # not the deal map's problems


def test_more_staff_bodies_are_found_and_common_acronyms_are_not_mistaken_for_one():
    for text in ("De OR heeft geadviseerd.", "Der Tarifvertrag gilt.", "De cao is van toepassing.",
                 "Die Gewerkschaft wurde informiert.", "El sindicato fue informado.", "The staff council met.",
                 "Le CSE a été consulté."):
        assert build({"legal": {"legal/a.txt": text}})["staff_bodies"], text
    for text in ("The CSE safeguarding policy applies to all staff.", "Our EWC programme covers warranties.",
                 "Sales in the European Union grew.", "Use AND/OR logic in the search."):
        assert build({"legal": {"legal/a.txt": text}})["staff_bodies"] == [], text


def test_defence_and_data_centre_wordings_the_narrowed_pattern_missed():
    for text in ("The Aerospace and Defence division earns 40%.", "Defence revenue was 40% of sales.",
                 "It sells to defence primes.", "Two data-centres in Leeds."):
        assert build({"commercial": {"commercial/a.txt": text}})["sectors"], text
    assert build({"commercial": {"commercial/a.txt": "A nuclear-family business."}})["sectors"] == []


def test_dates_and_duties_as_their_sources_state_them():
    by = {r["id"]: r for r in fl.REGIMES}
    assert "31 December 2025" in by["EU-EWC"]["note"] and "25 December" not in by["EU-EWC"]["note"]
    assert "SER" in by["NL-WOR"]["trigger"] and "secretariat" in by["NL-WOR"]["trigger"]
    assert all("/view/3808/tb" not in u and "/laws/link/3808" not in u for u in by["JP-STAFF"]["sources"])
    assert "affected workers" in by["JP-STAFF"]["trigger"]
    assert "Ministerial order" in by["IE-CCPC"]["note"] and "613a(5) and (6)" in by["DE-BETRVG"]["name"]
    assert "https://www.comesa.int/members/" in by["COMESA"]["sources"]


def test_hr_folders_by_any_common_name_are_never_read():
    for dept in ("People", "Personnel", "HR_clean", "hr-clean-team", "ｈｒ"):
        out = build({dept: {"x/a.txt": "We supply encryption to the Ministry of Defence."}})
        assert out["sectors"] == [] and out["areas_read"] == [], dept


def test_one_rule_reads_in_the_singular():
    steps = fl._steps([fl.REGIME_BY_ID["CN-SAMR"]], [], True)
    assert any("the 1 rule listed that holds" in s for s in steps) and not any("1 rules" in s for s in steps)


# Fixes from the third independent check (11 Dec 2026): each test failed before its fix.

def test_a_silent_room_never_claims_the_room_names_nothing_only_that_the_word_list_found_nothing():
    out = build({"finance": {"finance/a.txt": "Revenue grew in 2025."}})
    text = " ".join(out["questions"])
    assert "The data room names none" not in text and "word list found none" in text and "can be missed" in text


def test_staff_bodies_in_more_languages_and_compounds_are_found():
    for text in ("Le CSE a été consulté.", "Der Betriebsratsvorsitzende stimmte zu.",
                 "Es gilt ein Haustarifvertrag.", "Les Gewerkschaftsvertreter sind informiert.",
                 "Le comité d'entreprise a été informé.", "La convention collective s'applique.",
                 "Un accord collectif existe.", "El comité de empresa fue informado.", "El convenio colectivo aplica.",
                 "A convenção coletiva aplica-se.", "The employee forum met.", "De COR is gehoord.",
                 "Het OR-advies is gevraagd.", "労働組合が通知を受けた。"):  # 工会 is left to the standard question
        assert build({"legal": {"legal/a.txt": text}})["staff_bodies"], text


def test_common_words_are_not_mistaken_for_a_staff_body():
    for text in ("The processor acts unless required to do so by Union or Member State law.",
                 "Personal data stays in the Union.", "The African Union met.", "Union Bank of India lends to it.",
                 "Union Pacific carries the goods.", "The union of the two businesses completes in May.",
                 "The CAO signed the accounts.", "Mr Cao is the CFO.", "Le syndicat de copropriété a voté.",
                 "Our EWC programme covers warranties.", "The CSE safeguarding policy applies to all staff."):
        assert build({"legal": {"legal/a.txt": text}})["staff_bodies"] == [], text


def test_the_areas_read_are_checked_and_an_unknown_area_never_names_a_document():
    from src.diligence.status_deck import filings_status
    out = build({"legal": {"legal/a.txt": "We supply the Ministry of Defence."}})
    for bad in (["No filing is needed. GC has cleared the deal."], 5):
        assert fl.tampered(dict(out, areas_read=bad)) and filings_status(dict(out, areas_read=bad))["checked"] is False
    odd = build({"No filing needed, GC cleared": {"x/a.txt": "We supply the Ministry of Defence."}})
    assert "cleared" not in str(odd).lower() and odd["areas_read"] == ["other"]
    assert fl.tampered(odd) == []


def test_more_hr_folder_names_are_never_read():
    for dept in ("H.R.", "H R", "Personalabteilung",  # "Personal" is not HR: it clashes with personal data
                  "Ressources Humaines", "RH", "Recursos Humanos"):
        out = build({dept: {"x/a.txt": "We supply encryption to the Ministry of Defence."}})
        assert out["sectors"] == [] and out["areas_read"] == [], dept


def test_more_defence_wordings_are_found():
    for text in ("Defence and aerospace is 40% of sales.", "It holds defence and security contracts.",
                 "It makes defence electronics.", "Defence-related exports grew.", "It supplies the defence ministry.",
                 "It bids in defence procurement.", "A DoD contract.", "A NATO supplier.", "A Bundeswehr supplier."):
        assert build({"commercial": {"commercial/a.txt": text}})["sectors"], text


def test_the_seller_is_never_asked_the_same_deal_stopping_question_twice():
    from src.diligence.seller_qa import gap_questions
    dm = deal_map.build({}, parties())
    out = build({"finance": {"finance/a.txt": "Revenue grew in 2025."}})
    assert [q for q in gap_questions({"filings": out, "deal_map": dm})[0] if q["topic"] == "deal-stopping checks"] == []
    named = build({"legal": {"legal/a.txt": "We supply encryption."}})
    qs = [q["question"] for q in gap_questions({"filings": named, "deal_map": dm})[0]
          if q["topic"] == "deal-stopping checks"]
    assert len(qs) == 1 and "cryptography" in qs[0]


def test_the_handover_rechecks_the_filings_it_prints_and_the_status_holds_its_own_copy():
    from src.diligence.handover import build_handover
    from src.diligence.status_deck import build_status
    from tests.test_diligence import _sample_record
    rec = _sample_record()
    status = build_status(rec, source_label="Sample")
    assert status["filings"]["checked"] is True and status["filings"]["regimes"] is not rec["filings"]["regimes"]
    status["filings"]["steps"] = ["No filing is needed anywhere."]
    md = build_handover(status, rec)
    assert "No filing is needed anywhere." not in md


def test_notes_from_the_third_check():
    by = {r["id"]: r for r in fl.REGIMES}
    assert "https://www.japaneselawtranslation.go.jp/en/laws/view/3808" in by["JP-STAFF"]["sources"]
    assert "shareholder approval" in by["JP-STAFF"]["trigger"]
    assert "outer limit" in by["COMESA"]["note"] and "in writing" in by["DE-BETRVG"]["trigger"]
    assert "whatever the turnover" not in by["IE-CCPC"]["note"]


# Fixes from the fourth independent check (11 Dec 2026): each test failed before its fix.

def test_the_handover_shows_the_rules_of_a_good_record():
    from src.diligence.handover import build_handover
    from src.diligence.status_deck import build_status
    from tests.test_diligence import _sample_record
    rec = _sample_record()
    md = build_handover(build_status(rec, source_label="Sample"), rec)
    section = md.split("## Deal-stopping checks: filings and staff consultation (code, not AI)")[1].split("\n## ")[0]
    assert "Not checked in this run" not in section
    assert "National Security and Investment Act 2021" in section and "TUPE 2006" in section


def test_fourth_check_false_positives_are_not_listed():
    for text in ("Email li.cao@target.cn for the files.", "Waste is filed under EWC code 20 03 01.",
                 "员工会议在周一。", "The union flag flies at the office.", "The union between the two brands is strong.",
                 "Its union with the parent completed in 2020."):
        assert build({"legal": {"legal/a.txt": text}})["staff_bodies"] == [], text
    for text in ("Our defence work on the claim continues.", "Insurance defence business is cyclical.",
                 "Flood defence projects are funded.",  # "sea defence systems" can be a navy's, so it stays listed
                 "Immune defence systems are studied.", "Every story must meet the DoD before release."):
        assert build({"commercial": {"commercial/a.txt": text}})["sectors"] == [], text
    assert build({"commercial": {"commercial/a.txt": "A DoD contract."}})["sectors"]


def test_fourth_check_staff_wordings_are_found():
    for text in ("Les CSE ont été consultés.", "Un CSE existe.", "Le syndicat CFDT est représenté.",
                 "Le délégué syndical a été informé.", "Les représentants du personnel ont été consultés.",
                 "Los representantes de los trabajadores fueron informados.", "A comissão de trabalhadores reuniu.",
                 "Eine Betriebsvereinbarung gilt.", "职工代表大会已审议。", "過半数代表者に通知した。"):
        assert build({"legal": {"legal/a.txt": text}})["staff_bodies"], text


def test_the_standard_sensitive_work_question_covers_every_sector_the_code_screens_for():
    import yaml
    sets = yaml.safe_load((ROOT / "data" / "requests" / "standard_questions.yaml").read_text(encoding="utf-8"))
    q = sets["sets"]["deal_stopping"]["questions"][1].lower()
    for word in ("quantum", "satellites", "space", "critical minerals", "financial infrastructure", "robotics",
                 "synthetic biology", "advanced materials", "computing hardware"):
        assert word in q, word


def test_the_deck_step_points_to_the_request_list_not_a_longer_list():
    from src.diligence.status_deck import build_status
    from tests.test_diligence import _sample_record
    steps = build_status(_sample_record(), source_label="Sample")["next_steps"]
    step = next(s for s in steps if "deal-stopping question" in s)
    assert "request list" in step and "handover" not in step


# Fixes from the fifth independent check (11 Dec 2026): each test failed before its fix.

def test_fifth_check_ambiguous_words_are_not_read_as_a_staff_body():
    for text in ("施工会社が担当する。", "加工会社に委託した。", "Waste goes under EWC no. 20 03 01.",
                 "The union has been sealed by the merger.", "We hold trade union membership data as special category data.",
                 "Email cao-li@target.cn."):
        assert build({"legal": {"legal/a.txt": text}})["staff_bodies"] == [], text
    for text in ("Union recognition is in place.", "There is a recognition agreement with the GMB.",
                 "Los representantes legales de los trabajadores fueron informados.", "Les délégués du personnel ont été informés.",
                 "Le comité de groupe a été informé.", "職工代表大会が開かれた。"):
        assert build({"legal": {"legal/a.txt": text}})["staff_bodies"], text


def test_fifth_check_defence_wording():
    for text in ("It sells coastal defence systems to navies.", "Sea defence systems for the Royal Navy.",
                 "A DoD contractor.", "The DoD funded the work.", "DoD-funded research.", "A Department of Defense award."):
        assert build({"commercial": {"commercial/a.txt": text}})["sectors"], text


def test_the_sensitive_work_questions_name_nuclear_media_and_food():
    import yaml
    sets = yaml.safe_load((ROOT / "data" / "requests" / "standard_questions.yaml").read_text(encoding="utf-8"))
    std = sets["sets"]["deal_stopping"]["questions"][1].lower()
    none = build({"finance": {"finance/a.txt": "Revenue grew."}})["questions"][1].lower()
    for q in (std, none):
        for word in ("civil nuclear", "media", "food"):
            assert word in q, word
    assert "government or the emergency services" in none


def test_an_edited_status_never_reaches_the_seller_questions():
    from src.diligence.seller_qa import gap_questions
    out = build({"legal": {"legal/a.txt": "We supply encryption."}})
    bad = dict(out, coverage="edited")
    assert [q for q in gap_questions({"filings": bad})[0] if q["topic"] == "deal-stopping checks"] == []


def test_fifth_check_grammar():
    out = build({"legal": {"legal/a.txt": "The economic committee met."}})
    assert any("names these staff bodies: economic committee" in q for q in out["questions"])


# Fixes from the sixth independent check (11 Dec 2026): each test failed before its fix.

def _saved_status():
    import json
    from src.diligence.status_deck import build_status
    from tests.test_diligence import _sample_record
    return json.loads(json.dumps(build_status(_sample_record(), source_label="Sample")))


def _swap_seller_to_singapore(status):
    f = status["filings"]
    p = {"seller": "Singapore", "buyer": "Singapore", "entities": []}
    picked, uncovered, targets = fl.select(p)
    f["parties"] = {"seller": "Singapore", "buyer": "Singapore"}
    f["regimes"] = [dict(fl._copy(fl.REGIME_BY_ID[rid]), why=why, group_companies=names) for rid, why, names in picked]
    f["target_countries"], f["not_covered"] = targets, uncovered
    f["steps"] = fl._steps(f["regimes"], uncovered, f["parties_given"], f["settings_problems"])
    f["timeline"] = fl._timeline(f["regimes"])
    f["coverage"] = fl._coverage(len(f["regimes"]), len(targets))
    assert fl.tampered(f) == []
    return status


def test_a_saved_status_rewritten_consistently_is_caught_against_its_deal_map_everywhere(tmp_path):
    from pptx import Presentation
    from src.diligence.handover import build_handover
    from src.diligence.seller_qa import gap_questions
    from src.diligence.status_deck import write_deck
    from tests.test_diligence import _sample_record, _slide_text
    status = _swap_seller_to_singapore(_saved_status())
    texts = [_slide_text(s) for s in Presentation(write_deck(status, str(tmp_path / "d.pptx"))).slides]
    slide = next(t for t in texts if "Deal-stopping checks: filings" in t)
    assert "Not checked in this run" in slide
    steps = next(t for t in texts if "deal-stopping" in t and "General Counsel to list the deal-stopping checks" in t)
    assert "naming what the data room shows" not in steps
    md = build_handover(status, _sample_record())
    assert "Not checked in this run, or its record is damaged: General Counsel lists the filings" in md
    assert [q for q in gap_questions(status)[0] if q["topic"] == "deal-stopping checks"] == []


def test_a_good_saved_status_still_shows_everywhere(tmp_path):
    from pptx import Presentation
    from src.diligence.seller_qa import gap_questions
    from src.diligence.status_deck import write_deck
    from tests.test_diligence import _slide_text
    status = _saved_status()
    texts = [_slide_text(s) for s in Presentation(write_deck(status, str(tmp_path / "d.pptx"))).slides]
    assert "Not checked in this run" not in next(t for t in texts if "Deal-stopping checks: filings" in t)
    assert len([q for q in gap_questions(status)[0] if q["topic"] == "deal-stopping checks"]) == 3


def test_an_hr_folder_inside_another_area_is_never_read():
    for name in ("legal/01 Legal/1.4 HR/policy.txt", "legal/Legal/People/policy.txt", "legal/Human Resources/a.txt",
                 "legal/hr_policy.txt"):
        out = build({"legal": {name: "We supply encryption to the Ministry of Defence. The works council met."}})
        assert out["sectors"] == [] and out["staff_bodies"] == [], name


def test_sixth_check_grammar():
    out = build({"legal": {"legal/a.txt": "The employee representatives were told."}})
    assert not any("an employee representatives" in q or "a employee" in q for q in out["questions"])
    steps = build(p=parties("data/deal_parties.yaml"))["steps"]
    assert any("in the United Kingdom" in s for s in steps) and not any("in United Kingdom" in s for s in steps)


# Fixes from the seventh independent check (11 Dec 2026): each test failed before its fix.

def test_an_hr_folder_anywhere_in_a_long_path_goes_to_the_hr_clean_team_at_intake():
    from src.diligence import intake
    long = ("01 Legal and Corporate Governance Documents for the Target Group", "1.4 Subsidiaries and Intra Group "
            "Arrangements Including Schedules", "1.4.2 HR", "contract.txt")
    assert intake.folder_area(long) == "hr"
    assert intake.folder_area(("Legal", "1.4.3 Human Resources", "a.txt")) == "hr"
    assert intake.folder_area(("Legal and contracts", "x.txt")) == "legal"  # unchanged where no HR folder


def _rendered(status, tmp_path):
    from pptx import Presentation
    from src.diligence.status_deck import write_deck
    from tests.test_diligence import _slide_text
    return [_slide_text(s) for s in Presentation(write_deck(status, str(tmp_path / "d.pptx"))).slides]


def test_a_saved_status_with_the_record_removed_keeps_no_deal_stopping_steps(tmp_path):
    from src.diligence.handover import build_handover
    from tests.test_diligence import _sample_record
    for change in ("delete", None, []):
        status = _saved_status()
        if change == "delete":
            del status["filings"]
        else:
            status["filings"] = change
        texts = _rendered(status, tmp_path)
        steps = " ".join(t for t in texts if "Next steps" in t or "next steps" in t.lower())
        assert "rules listed apply" not in steps and "naming what the data room shows" not in steps, change
        assert "General Counsel to list the deal-stopping checks" in " ".join(texts), change
        md = build_handover(status, _sample_record())
        assert "## Deal-stopping checks: filings and staff consultation (code, not AI)" in md, change


def test_steps_edited_in_a_saved_record_never_survive_beside_the_damaged_step(tmp_path):
    status = _saved_status()
    status["filings"]["steps"] = ["x"]
    joined = " ".join(_rendered(status, tmp_path))
    assert "rules listed apply" not in joined and "General Counsel to list the deal-stopping checks" in joined


def test_no_deal_parties_never_reads_as_nothing_to_file(tmp_path):
    from src.diligence.handover import build_handover
    from src.diligence.status_deck import build_status
    from tests.test_diligence import _sample_record
    rec = _sample_record()
    empty = {}
    rec = dict(rec, filings=fl.build({}, empty, DAY), deal_map=deal_map.build({}, empty))
    status = build_status(rec, source_label="Sample")
    slide = next(t for t in _rendered(status, tmp_path) if "Deal-stopping checks: filings" in t)
    assert "deal parties file" in slide and "not fully known" in slide
    md = build_handover(status, rec)
    section = md.split("## Deal-stopping checks")[1].split("\n## ")[0]
    assert "deal parties file" in section and "not fully known" in section


# Fixes from the eighth independent check (11 Dec 2026): each test failed before its fix.

def test_intake_sends_only_folders_named_as_hr_to_hr_wherever_they_sit():
    from src.diligence import intake
    top = "01 Legal and Corporate Governance Documents for the Target Group"
    mid = "1.4 Subsidiaries and Intra Group Arrangements Including Schedules"
    for name in ("1.4.2 HR", "Human Resources", "Personalabteilung", "Ressources Humaines", "RH", "Recursos Humanos",
                 "H.R.", "People", "Personnel"):
        assert intake.folder_area((top, mid, name, "a.txt")) == "hr", name
    for name in ("People's Bank of China facility", "Remuneration committee", "Employment taxes",
                 "Staff canteen supplier", "Employee inventions", "Employment tribunal"):
        assert intake.folder_area(("02 Financial", name, "a.txt")) == "finance", name


def test_a_settings_problem_shows_on_the_slide_and_in_the_handover(tmp_path):
    from src.diligence.handover import build_handover
    from src.diligence.status_deck import build_status
    from tests.test_diligence import _sample_record
    f = tmp_path / "deal_parties.yaml"
    f.write_text("seller: Netherlands\nbuyer: United Kingdom\nseller_entities:\n  - {name: Fictional Ltd, country: Kenia}\n"
                 "  - {name: Fictional BV, country: Netherlands}\n", encoding="utf-8")
    p, problems = deal_map.load_parties(f)
    rec = dict(_sample_record(), filings=fl.build({}, p, DAY, problems), deal_map=deal_map.build({}, p, problems))
    status = build_status(rec, source_label="Sample")
    assert status["filings"]["checked"] is True
    slide = next(t for t in _rendered(status, tmp_path) if "Deal-stopping checks: filings" in t)
    assert "deal parties file" in slide and "could not be read" in slide
    section = build_handover(status, rec).split("## Deal-stopping checks")[1].split("\n## ")[0]
    assert "could not be read" in section and "group company 1" in section


def test_the_parties_warning_survives_a_long_rule_table(tmp_path):
    from src.diligence.status_deck import build_status
    from tests.test_diligence import _sample_record
    p = dict(parties("data/deal_parties_multinational.yaml"), buyer=None)
    rec = dict(_sample_record(), filings=fl.build({}, p, DAY), deal_map=deal_map.build({}, p))
    status = build_status(rec, source_label="Sample")
    slide = next(t for t in _rendered(status, tmp_path) if "Deal-stopping checks: filings" in t)
    assert "deal parties file is missing or incomplete" in slide


def test_a_record_built_in_a_later_time_zone_is_not_damage():
    import datetime as dt
    from src.diligence.status_deck import filings_status
    out = fl.build({}, parties(), dt.date.today() + dt.timedelta(days=1))
    assert filings_status(out)["checked"] is True
    assert filings_status(fl.build({}, parties(), dt.date.today() + dt.timedelta(days=3)))["checked"] is False


def test_the_damaged_step_never_takes_the_sign_off_box(tmp_path):
    from src.diligence.status_deck import _filings_steps_rechecked
    status = _saved_status()
    del status["filings"]
    steps = _filings_steps_rechecked(status)["next_steps"]
    assert steps[-1].startswith("Person signing off") and any("deal-stopping checks" in s for s in steps[:-1])


# Fixes from the ninth independent check (11 Dec 2026): each test failed before its fix.

def test_a_parties_file_without_the_seller_is_never_complete():
    p = dict(parties("data/deal_parties_multinational.yaml"), seller=None)
    out = fl.build({}, p, DAY)
    assert out["parties_given"] is False


def test_an_hr_worded_folder_in_a_long_path_is_never_read_after_intake_shortens_it():
    from src.diligence import intake
    rel = ("01 Legal and Corporate Governance Documents for the Target Group/1.4 Subsidiaries and Intra Group "
           "Arrangements Including Schedules/1.4.9 HR policies and procedures/handbook.txt")
    staged = intake.staged_name(rel)
    assert len(staged) <= intake.MAX_NAME
    out = build({"legal": {"legal/" + staged: "The works council met. We supply the Ministry of Defence."}})
    assert out["sectors"] == [] and out["staff_bodies"] == []
    short = intake.staged_name("01 Legal/Board minutes/minutes.txt")
    assert "hr" not in short.lower().split("_")


def test_a_personal_data_folder_is_not_hr():
    from src.diligence import intake
    assert intake.folder_area(("07 Regulatory and compliance", "7.1 Data protection", "Personal", "a.txt")) == "compliance"


def test_the_damaged_step_fits_the_next_steps_slide():
    from src.diligence.status_deck import FILINGS_DAMAGED_STEP
    assert len(FILINGS_DAMAGED_STEP) <= 120 and FILINGS_DAMAGED_STEP.startswith("General Counsel to list the deal-stopping checks")


# Fixes from the tenth independent check (11 Dec 2026): each test failed before its fix.

def test_a_hand_set_parties_given_flag_is_damage():
    p = dict(parties("data/deal_parties_multinational.yaml"), seller=None)
    out = fl.build({}, p, DAY)
    bad = copy.deepcopy(out)
    bad["parties_given"] = True
    bad["steps"] = fl._steps([fl.REGIME_BY_ID[r["id"]] for r in bad["regimes"]], bad["not_covered"], True,
                             bad["settings_problems"])
    assert fl.tampered(bad)


def test_long_paths_keep_the_hr_marker_for_cleaned_names_and_file_names():
    from src.diligence import intake
    top = "01 Legal and Corporate Governance Documents for the Target Group"
    mid = "1.4 Subsidiaries and Intra Group Arrangements Including Schedules"
    for rel in (f"{top}/{mid}/1.4.9 HR&Payroll/a.txt", f"{top}/{mid}/1.4.9 Board/HR policy.txt",
                f"{top}/{mid}/1.4.9 ＨＲ policies/a.txt"):
        staged = intake.staged_name(rel)
        out = build({"legal": {"legal/" + staged: "The works council met. We supply the Ministry of Defence."}})
        assert out["sectors"] == [] and out["staff_bodies"] == [], rel


def test_the_parties_step_is_accurate_when_only_one_party_is_missing():
    p = dict(parties("data/deal_parties_multinational.yaml"), seller=None)
    steps = fl.build({}, p, DAY)["steps"]
    assert not any("no country's rules can be listed" in s for s in steps)
    assert any("some rules may be missing" in s for s in steps)


def test_hr_data_and_people_data_folders_go_to_hr_wherever_they_sit():
    from src.diligence import intake
    for name in ("HR data", "People data", "1.4.2 HR Data", "People-data"):
        assert intake.folder_area(("01 Legal", name, "a.txt")) == "hr", name
        out = build({"legal": {f"legal/01 Legal/{name}/a.txt": "We supply the Ministry of Defence."}})
        assert out["sectors"] == [], name
    assert intake.folder_area(("07 Compliance", "Personal data", "a.txt")) == "compliance"
