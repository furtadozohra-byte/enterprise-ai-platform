"""The US rule books and the deal-driven, layered map (11 Dec 2026). The US gets investment screening (CFIUS, and the
ITAR notice for defence registrants), merger control (HSR), staff notice (WARN), the outbound investment rule for a
US buyer of a business in China, and a data rule book (the DOJ Data Security Program), each from its statute or
regulator. The map follows whatever deal the deal team loads (UK, EU or US buyer), with layers a person switches
between; a layer not yet built is never shown as clean. Code lists rules; General Counsel decides."""
import datetime
import os
from urllib.parse import urlparse
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
os.environ["PLATFORM_NO_DOTENV"] = "1"

from src.diligence import deal_map as dm  # noqa: E402
from src.diligence import filings as fl  # noqa: E402

DAY = datetime.date(2026, 12, 11)
SAMPLES = ("data/deal_parties.yaml", "data/deal_parties_multinational.yaml", "data/deal_parties_us.yaml")
US_SAMPLE = "data/deal_parties_us.yaml"


def parties(path=US_SAMPLE):
    p, problems = dm.load_parties(ROOT / path)
    assert problems == [], problems
    return p


def ids(out):
    return {r["id"] for r in out["regimes"]}


def rule(out, rid):
    return next(r for r in out["regimes"] if r["id"] == rid)


# ---- the US rule books, each from its statute or regulator -------------------------------------------------------

def test_the_us_has_screening_merger_control_and_staff_notice_from_its_own_statute_or_regulator():
    by = {r["id"]: r for r in fl.REGIMES}
    us = {r["kind"] for r in fl.REGIMES if r["country"] == "United States"}
    assert us == set(fl.KINDS)
    cfius, hsr, warn = by["US-CFIUS"], by["US-HSR"], by["US-WARN"]
    assert cfius["kind"] == fl.FDI and "800.401" in cfius["name"] + cfius["trigger"]
    assert [p["length"] for p in cfius["phases"]][:2] == [30, 45] and cfius["phases"][0]["unit"] == "calendar days"
    assert "$5,000,000" in cfius["note"] or "$5 million" in cfius["note"]
    assert hsr["suspensory"] is True and hsr["standing"] == fl.MANDATORY
    assert "$133.9 million" in hsr["trigger"] and "17 Feb 2026" in hsr["trigger"]
    assert hsr["phases"][0]["length"] == 30 and hsr["phases"][0]["unit"] == "calendar days"
    assert "vacated" in hsr["note"] and "19 Mar 2026" in hsr["note"]  # the old form is back since the appeal court's refusal
    assert warn["kind"] == fl.STAFF and "100 or more" in warn["trigger"] and "60 calendar days" in warn["trigger"]
    assert "seller" in warn["trigger"] and "buyer" in warn["trigger"]  # 29 USC 2101(b)(1): who gives notice on a sale
    assert "New York" in warn["note"] and "90" in warn["note"]
    for rid in ("US-CFIUS", "US-HSR", "US-WARN", "US-ITAR", "US-OUTBOUND"):
        r = by[rid]
        assert r["read"] == "11 Dec 2026" and r["sources"], rid
        hosts = {urlparse(u).hostname for u in r["sources"]}
        assert hosts & {"home.treasury.gov", "cfius.gov", "www.ftc.gov", "webapps.dol.gov", "www.ecfr.gov",
                        "www.law.cornell.edu", "www.federalregister.gov"}, rid


def test_the_itar_notice_and_the_outbound_rule_are_listed_as_a_general_counsel_expects():
    by = {r["id"]: r for r in fl.REGIMES}
    itar, out = by["US-ITAR"], by["US-OUTBOUND"]
    assert "122.4" in itar["name"] and itar["phases"][0]["length"] == 60
    assert "850" in out["name"] and "30 calendar days" in out["trigger"] and "after" in out["trigger"]
    assert "COINS" in out["note"] and "proposed" in out["note"]  # the Oct 2026 proposal is not yet in force
    assert out["phases"] == ()  # a notice after completion is never a waiting period before it


def test_a_us_buyer_of_a_group_company_in_china_gets_the_outbound_rule_and_no_one_else_does():
    us = fl.build({}, parties(), DAY)
    assert "US-OUTBOUND" in ids(us)
    assert "China" in rule(us, "US-OUTBOUND")["why"]
    uk_buyer = dict(parties(), buyer="United Kingdom")
    assert "US-OUTBOUND" not in ids(fl.build({}, uk_buyer, DAY))
    no_china = dict(parties(), entities=[e for e in parties()["entities"] if e["country"] != "China"])
    assert "US-OUTBOUND" not in ids(fl.build({}, no_china, DAY))
    hk = {"seller": "Hong Kong", "buyer": "United States", "entities": []}
    assert "US-OUTBOUND" in ids(fl.build({}, hk, DAY))  # Part 850 covers Hong Kong and Macau too


def test_a_foreign_buyer_only_rule_with_a_buyer_from_the_same_country_is_listed_but_never_as_a_plain_filing():
    out = fl.build({}, parties(), DAY)  # a US buyer and a US group company
    cfius = rule(out, "US-CFIUS")
    assert "applies only if the buyer counts as" in cfius["why"]
    assert fl.foreign_only(cfius, "United States") and not fl.foreign_only(cfius, "United Kingdom")
    uk = fl.build({}, dict(parties(), buyer="United Kingdom"), DAY)
    assert "applies only if" not in rule(uk, "US-CFIUS")["why"]
    assert fl.tampered(out) == []  # the wording is the rule book's own, so a good record stays good


def test_the_us_sample_lists_every_country_and_sends_the_one_with_no_rule_book_to_local_counsel():
    p = parties()
    assert p["buyer"] == "United States" and len(p["entities"]) >= 8
    out = fl.build({}, p, DAY)
    assert "Mexico" in out["not_covered"] and any(s.startswith("Local counsel in Mexico") for s in out["steps"])
    assert {"US-HSR", "US-WARN", "GB-NSI", "DE-AWV", "CN-SAMR", "EU-EUMR"} <= ids(out)
    assert fl.tampered(out) == []


# ---- the US data rule book --------------------------------------------------------------------------------------

def test_us_data_to_a_country_of_concern_needs_a_route_and_elsewhere_is_allowed_for_a_person_to_check():
    law, status, cond = dm.rule("United States", "China")
    assert law.startswith("DOJ Data Security Program") and status == dm.NEEDS_SAFEGUARD and "bulk" in cond
    for place in ("Hong Kong", "Macao", "Russia", "Iran", "North Korea", "Cuba", "Venezuela"):
        assert dm.rule("United States", place)[1] == dm.NEEDS_SAFEGUARD, place
    law, status, cond = dm.rule("United States", "United Kingdom")
    assert status == dm.ALLOWED and "a person checks" in cond
    assert dm.rule("United States", "United States")[1] == dm.INSIDE
    assert dm.short("United States", "China", *dm.rule("United States", "China")[1:]) != \
        dm.short("United States", "Germany", *dm.rule("United States", "Germany")[1:])


def test_the_handover_counts_the_data_rule_books_from_the_code():
    from src.diligence import handover
    src = Path(handover.__file__).read_text(encoding="utf-8")
    assert "nine more seller countries" not in src


# ---- no seller file name and no HR document in the deal map ------------------------------------------------------

def test_the_deal_map_never_carries_a_seller_file_or_folder_name():
    name = "legal/Project Falcon - Board Only/Kestrel secret plan.docx"
    out = dm.build({"legal": {name: "Customer records are hosted in India without a transfer risk assessment."}},
                   parties("data/deal_parties.yaml"))
    text = str(out)
    for word in ("Falcon", "Board Only", "Kestrel secret", ".docx"):
        assert word not in text, word
    india = next(r for r in out["routes"] if r["kind"] == "documents" and r["to"] == "India")
    assert india["documents"] == [dm.label("legal", name)] and india["safeguard_missing"] == india["documents"]
    assert fl.label("legal", name) == dm.label("legal", name)  # one naming rule across the pack


def test_the_deal_map_never_reads_an_hr_folder_inside_another_area():
    out = dm.build({"legal": {"legal/1.4 Human Resources/pay.txt": "Payroll for Priya Shah is processed in India."}},
                   parties("data/deal_parties.yaml"))
    assert not [r for r in out["routes"] if r["kind"] == "documents"]
    assert out["hr_present"] is True and any(r["kind"] == "HR clean team" for r in out["routes"])
    assert "Priya" not in str(out)


# ---- the layered map ---------------------------------------------------------------------------------------------

def test_the_map_follows_whatever_deal_is_loaded():
    from src.diligence import deal_layers as dl
    for path in SAMPLES:
        p = parties(path)
        out = dl.build(p, today=DAY)
        assert out["parties"]["buyer"] == p["buyer"] and out["parties"]["seller"] == p["seller"]
        places = {c["country"] for c in out["countries"]}
        want = {e["country"] for e in p.get("entities") or []} | {p["seller"], p["buyer"], p["data_room"]}
        assert places == want, path
        assert [l["id"] for l in out["layers"]] == list(dl.LAYER_IDS)


def test_a_layer_not_yet_built_is_never_shown_as_clean():
    from src.diligence import deal_layers as dl
    for path in SAMPLES:
        out = dl.build(parties(path), today=DAY)
        for layer in out["layers"]:
            if layer["built"]:
                continue
            assert layer["status"] == dl.NOT_BUILT
            for c in out["countries"]:
                cell = c["layers"][layer["id"]]
                assert cell["colour"] == "grey" and cell["words"] == dl.NOT_CHECKED, (path, layer["id"])


def test_the_deal_stoppers_layer_is_never_green_and_a_country_with_no_rule_book_goes_to_local_counsel():
    from src.diligence import deal_layers as dl
    out = dl.build(parties(), today=DAY)
    for c in out["countries"]:
        assert c["layers"]["stoppers"]["colour"] in ("red", "amber"), c["country"]
    mexico = next(c for c in out["countries"] if c["country"] == "Mexico")
    assert "local counsel" in mexico["layers"]["stoppers"]["words"].lower()
    us = next(c for c in out["countries"] if c["country"] == "United States")
    assert us["layers"]["stoppers"]["colour"] == "red"  # HSR files and waits


def test_the_data_layer_shows_the_worst_route_out_of_each_country_and_never_drops_one():
    from src.diligence import deal_layers as dl
    p = parties()
    out = dl.build(p, today=DAY)
    routes = dm.build({}, p)["routes"]
    rank = {s: i for i, s in enumerate(dm.STATUSES)}
    for c in out["countries"]:
        mine = [r for r in routes if r["from"] == c["country"]]
        cell = c["layers"]["data"]
        if not mine:
            assert cell["colour"] == "hub", c["country"]  # only receives: the buyer or the data room
            continue
        worst = min(mine, key=lambda r: rank[r["status"]])
        assert cell["status"] == worst["status"], c["country"]
    assert next(c for c in out["countries"] if c["country"] == "China")["layers"]["data"]["colour"] == "red"


def test_the_layers_record_is_checked_and_a_hand_edit_is_damage():
    from src.diligence import deal_layers as dl
    out = dl.build(parties(), today=DAY)
    assert dl.tampered(out) == []
    bad = dict(out, countries=[dict(c, layers=dict(c["layers"], ai={"colour": "green", "words": "Clean",
                                                                      "status": "clean"}))
                               for c in out["countries"]])
    assert dl.tampered(bad)
    bad = dict(out, countries=[dict(c, layers=dict(c["layers"], stoppers=dict(c["layers"]["stoppers"], colour="green")))
                               for c in out["countries"]])
    assert dl.tampered(bad)
    assert dl.tampered(dict(out, countries=out["countries"][1:]))


def test_the_layered_picture_shows_exactly_what_the_code_says_for_the_us_sample():
    import re
    from src.diligence import deal_layers as dl
    page = (ROOT / "docs" / "source" / "deal_layers.html").read_text(encoding="utf-8")
    out = dl.build(parties(), today=DAY)
    shown = set(re.findall(r'data-cell="([^"]+)"', page))
    want = {f"{c['country']}|{lid}|{c['layers'][lid]['colour']}" for c in out["countries"] for lid in dl.LAYER_IDS}
    assert shown == want
    for layer in out["layers"]:
        if not layer["built"]:
            assert f'data-layer-status="{layer["id"]}|{dl.NOT_BUILT}"' in page


def test_the_readme_carries_the_us_sample_counts_from_the_code():
    from src.diligence import deal_layers as dl
    out = dl.build(parties(), today=DAY)
    n = len(out["countries"])
    stop = sum(c["layers"]["stoppers"]["colour"] == "red" for c in out["countries"])
    data = sum(c["layers"]["data"]["colour"] == "red" for c in out["countries"])
    readme = (ROOT / "README.md").read_text(encoding="utf-8")
    assert (f"In the US sample, {stop} of the {n} countries list a rule that, where it applies, holds completion, and "
            f"{data} send data on a route that needs a safeguard first") in readme
    page = (ROOT / "docs" / "source" / "deal_layers.html").read_text(encoding="utf-8")
    assert f"{stop} of {n} countries list a rule" in page and f"{data} send data" in page


# ---- from the independent check, 11 Dec 2026 ---------------------------------------------------------------------

def test_a_foreign_buyer_only_rule_that_holds_completion_still_counts_on_the_map():
    from src.diligence import deal_layers as dl
    out = dl.build({"seller": "Japan", "buyer": "Japan", "data_room": "Japan", "entities": []}, today=DAY)
    japan = out["countries"][0]["layers"]["stoppers"]
    assert japan["words"].startswith("2 of 3")  # JP-FEFTA (foreign buyers only, a person checks) and JP-JFTC


def test_a_non_us_buyer_of_a_group_company_in_china_is_asked_about_us_control():
    out = fl.build({}, parties("data/deal_parties_multinational.yaml"), DAY)
    assert any("31 CFR Part 850" in s and "controls the buyer" in s for s in out["steps"])
    assert fl.tampered(out) == []
    us = fl.build({}, parties(), DAY)  # a US buyer has the rule itself listed, so no such step
    assert not any("controls the buyer" in s for s in us["steps"])


def test_us_data_allowed_for_now_never_reads_as_a_conclusion():
    short = dm.short("United States", "Germany", *dm.rule("United States", "Germany")[1:])
    assert not short.startswith("Allowed") and "person checks" in short


def test_a_layers_record_built_from_the_data_room_text_checks_out_on_its_own():
    from src.diligence import deal_layers as dl
    rec = dl.build(parties(), texts={"it": {"it/a.txt": "Customer data is backed up in Russia."}}, today=DAY)
    assert dl.tampered(rec) == []
    bad = dict(rec, countries=[dict(c, layers=dict(c["layers"], data=dict(c["layers"]["data"], colour="green")))
                               for c in rec["countries"]])
    assert dl.tampered(bad)


def test_us_rule_wording_matches_its_sources():
    by = {r["id"]: r for r in fl.REGIMES}
    cfius, hsr, warn, out = by["US-CFIUS"], by["US-HSR"], by["US-WARN"], by["US-OUTBOUND"]
    assert any(urlparse(u).path.endswith("2019-20099.htm") for u in cfius["sources"])  # the 15-day extension
    assert "no one filed" not in cfius["trigger"]
    assert "Venezuela" in out["note"]
    assert "may still be used" in hsr["note"]
    assert any(urlparse(u).hostname == "www.whitecase.com" for u in hsr["sources"])
    assert "4,000 hours" in warn["trigger"] and "30 days" in warn["trigger"] and "operating unit" in warn["trigger"]
