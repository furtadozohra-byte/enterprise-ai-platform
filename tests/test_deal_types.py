"""Build D: deal types, the integration approach, TSA exits and the forecasts (src/diligence/deal_types.py)."""
import copy
import datetime
from pathlib import Path

from src.diligence import deal_map, deal_types as dt, filings

ROOT = Path(__file__).resolve().parent.parent
DAY = datetime.date(2026, 12, 12)
ROWS = [{"benefit": "Forecasting engine sales", "target": "sell the forecasting engine to 10 grocery clients, worth "
         "£1,200,000 a year in new revenue", "yearly_value": 1_200_000, "status": "not yet reported", "due": "31 December 2027",
         "delivered": None},
        {"benefit": "Cloud hosting saving", "target": "save £400,000 a year by moving cloud hosting", "yearly_value": 400_000,
         "status": "on track", "due": "30 September 2027", "delivered": None}]


def _filings():
    parties, problems = deal_map.load_parties(ROOT / "data" / "deal_parties.yaml")
    return filings.build({}, parties, problems=problems, today=DAY)


def _record(path="deal_terms.yaml", rows=ROWS):
    terms, problems = dt.load_terms(ROOT / "data" / path)
    return dt.build(terms, problems, _filings(), rows, today=DAY)


def test_every_deal_type_has_plain_words_and_a_known_source():
    assert set(dt.DEAL_TYPES) == {"acquisition", "merger", "tuck-in", "minority stake", "joint venture", "trade sale",
                                  "carve-out sale", "spin-off", "split-off", "equity carve-out"}
    for d in dt.DEAL_TYPES.values():
        assert d["what"] and d["source"] in dt.SOURCES and d["side"] in (dt.BUY, dt.SELL)
        assert "—" not in d["what"] and "–" not in d["what"]
    for title, url in dt.SOURCES.values():
        assert url.startswith("https://") and title


def test_the_four_approaches_follow_haspeslagh_and_jemison():
    ask = {"deal_type": "acquisition"}
    assert dt.integration_approach({**ask, "interdependence": "high", "autonomy_need": "low"})["approach"] == "absorption"
    assert dt.integration_approach({**ask, "interdependence": "high", "autonomy_need": "high"})["approach"] == "symbiosis"
    assert dt.integration_approach({**ask, "interdependence": "low", "autonomy_need": "high"})["approach"] == "preservation"
    assert dt.integration_approach({**ask, "interdependence": "low", "autonomy_need": "low"})["approach"] == "holding"
    assert dt.integration_approach(ask)["approach"] == dt.NOT_SET  # never guessed from the deal type
    assert dt.integration_approach({"deal_type": "spin-off", "interdependence": "high", "autonomy_need": "low"})[
        "approach"].startswith("none")
    assert dt.integration_approach({"deal_type": "minority stake"})["approach"] == "not for a minority holder"
    assert dt.integration_approach({"deal_team": "seller", "deal_type": "trade sale"})["approach"] == "not for the seller"


def test_settings_the_platform_does_not_know_are_named_and_never_guessed(tmp_path):
    p = tmp_path / "terms.yaml"
    p.write_text("deal_type: hostile takeover\nstructre: share purchase\nfiling_date: next week\n"
                 "tsa_services:\n  - {service: Payroll, start: 2027-04-01, months: 99, exit_plan: true}\n", encoding="utf-8")
    terms, problems = dt.load_terms(p)
    assert terms["deal_type"] is None and terms["filing_date"] is None and terms["tsa_services"] == []
    text = " ".join(problems)
    assert "deal type a value the platform does not know" in text and "structre" in text
    assert "not a date" in text and "TSA service 1" in text
    terms, problems = dt.load_terms(tmp_path / "missing.yaml")
    assert problems and "not set" in problems[0]
    rec = dt.build(terms, problems, _filings(), ROWS, today=DAY)
    assert rec["deal_type"]["type"] == dt.NOT_SET and any("Set the deal type" in c["change"] for c in rec["changes"])


def test_share_and_asset_purchases_raise_different_staff_and_contract_questions():
    f = _filings()
    share = dt.staff_and_contracts({"deal_type": "acquisition", "structure": "share purchase"}, f)
    asset = dt.staff_and_contracts({"deal_type": "acquisition", "structure": "asset purchase"}, f)
    undecided = dt.staff_and_contracts({"deal_type": "acquisition"}, f)
    assert any("not likely to apply" in q["question"] and q["source"] == "acas" for q in share)
    assert any("change of control" in q["question"] for q in share)
    assert any("may move with the business under TUPE" in q["question"] for q in asset)
    assert any("consent" in q["question"] for q in asset)
    assert undecided[0]["topic"] == "structure"
    no_uk = dt.staff_and_contracts({"deal_type": "acquisition", "structure": "share purchase"}, {"regimes": []})
    assert not any("TUPE" in q["question"] for q in no_uk)  # the UK rule only where the deal touches the UK


def test_tsa_exits_are_dated_and_flagged_against_the_published_range():
    rec = _record("deal_terms_carve_out.yaml")
    tsa = rec["tsa"]
    by = {s["service"]: s for s in tsa["services"]}
    assert by["Payroll"]["exit"] == "2028-03-31" and by["Payroll"]["flags"] == []
    assert "no exit plan" in by["IT hosting and email"]["flags"]
    assert any("longer than the usual 12 to 18 months" in fl for fl in by["IT hosting and email"]["flags"])
    assert any("shorter than the usual" in fl for fl in by["Finance and accounting"]["flags"])
    assert tsa["last_exit"] == "2029-03-31" and tsa["flagged"] == 2 and "Deloitte (2024)" in tsa["benchmark"]
    near = dt.tsa_register({"tsa_services": [{"service": "Email", "start": datetime.date(2026, 10, 2), "months": 3,
                                              "exit_plan": True}]}, DAY)
    assert near["services"][0]["flags"] == ["exit within 90 days"]
    assert dt._add_months(datetime.date(2027, 1, 31), 1) == datetime.date(2027, 2, 28)


def test_the_close_date_forecast_counts_working_days_from_the_filing_date():
    rec = _record()
    close = rec["close"]
    assert close["start"] == "2027-01-11"
    # NSI: 30 working days, then 30 and 45 more if called in; the voluntary rules run alongside
    assert close["review_ends"] == "2027-02-22" and close["latest"] == "2027-06-07"
    assert "National Security and Investment Act 2021" in close["longest"]
    assert any("Enterprise Act 2002" in a for a in close["alongside"])
    assert "Forecast, not fact" in close["note"] and "bank holidays" in close["note"] and "decide sooner" in close["note"]
    assert dt._add_working_days(datetime.date(2027, 1, 8), 1) == datetime.date(2027, 1, 11)  # Friday to Monday
    unset = dt.close_forecast(_filings(), {"filing_date": None})
    assert unset["review_ends"] is None and "has not set a planned filing date" in unset["note"]


def test_the_value_forecast_uses_the_benchmark_rule_and_never_adds_up_unquoted_money():
    vf = _record()["value"]
    rev, cost = vf["benefits"]
    assert (rev["kind"], rev["downside"], rev["at_stake"]) == ("revenue", 0, 1_200_000)
    assert (cost["kind"], cost["downside"], cost["at_stake"]) == ("cost", 300_000, 100_000)
    assert (vf["plan"], vf["downside"], vf["at_stake"]) == (1_600_000, 300_000, 1_300_000)
    assert "Forecast, not fact" in vf["sentence"]
    delivered = dt.value_forecast([dict(ROWS[0], delivered=500_000, status="on track")])
    assert delivered["benefits"][0]["downside"] == 500_000
    behind = dt.value_forecast([dict(ROWS[1], status="behind", delivered=100_000)])
    assert behind["benefits"][0]["downside"] == 100_000
    assert dt.value_forecast([dict(ROWS[0], yearly_value=None)])["plan"] is None
    assert dt.synergy_kind("save on hosting costs") == "cost" and dt.synergy_kind("keep 21 contracts") == "other"


def test_changes_are_ranked_money_first_then_by_date():
    ch = _record("deal_terms_carve_out.yaml")["changes"]
    assert [c["rank"] for c in ch] == list(range(1, len(ch) + 1))
    assert "Forecasting engine sales" in ch[0]["change"] and "£1.2m" in ch[0]["change"]
    assert "Cloud hosting saving" in ch[1]["change"]
    dated = [c["change"] for c in ch[2:]]
    assert dated[0].startswith("Plan completion") and dated[1].startswith("TSA, Finance")
    assert dated[2].startswith("TSA, IT hosting")


def test_a_hand_edited_record_shows_as_damaged():
    rec = _record("deal_terms_carve_out.yaml")
    assert dt.tampered(rec) == []
    for edit in (lambda r: r["value"].update(downside=0),
                 lambda r: r["value"]["benefits"][0].update(at_stake=0),
                 lambda r: r["tsa"]["services"][0].update(exit="2030-01-01"),
                 lambda r: r["tsa"]["services"][-1].update(flags=[]),
                 lambda r: r["deal_type"].update(what="A friendly little deal."),
                 lambda r: r["approach"].update(why="No integration is needed."),
                 lambda r: r.update(run_date="2026-12-01"),
                 lambda r: r.update(extra=True)):
        bad = copy.deepcopy(rec)
        edit(bad)
        assert dt.tampered(bad), edit
    assert dt.tampered("not a record")


def test_the_deck_page_shows_the_record_or_says_it_is_damaged(tmp_path):
    from pptx import Presentation
    from src.diligence.status_deck import build_status, deal_type_status, write_deck

    rec = _record("deal_terms_carve_out.yaml")
    assert deal_type_status(rec)["checked"] is True
    bad = copy.deepcopy(rec)
    bad["value"]["downside"] = 0
    assert deal_type_status(bad)["checked"] is False and deal_type_status(bad)["damaged"]
    record = {"findings": [], "traffic_light": "AMBER", "deal_type": rec}
    carve = ROOT / "data" / "deal_terms_carve_out.yaml"
    deck = Presentation(write_deck(build_status(record, run_date="2026-12-12", deal_terms=carve), str(tmp_path / "d.pptx")))
    page = next(s for s in deck.slides if any(sh.has_text_frame and "Deal type, TSA exits and forecasts" in sh.text_frame.text
                                              for sh in s.shapes))
    words = " ".join(sh.text_frame.text for sh in page.shapes if sh.has_text_frame)
    words += " ".join(c.text for sh in page.shapes if sh.has_table for r in sh.table.rows for c in r.cells)
    notes = page.notes_slide.notes_text_frame.text
    assert "Carve-out sale" in words and "IT hosting and email" in words and "signs off" in words
    assert "Deloitte" in notes and "McKinsey" in notes and "doi.org/10.1186/s41469-018-0027-4" in notes
    damaged = Presentation(write_deck(build_status(dict(record, deal_type=bad), run_date="2026-12-12", deal_terms=carve),
                                      str(tmp_path / "bad.pptx")))
    assert any("record is damaged" in sh.text_frame.text for s in damaged.slides for sh in s.shapes if sh.has_text_frame)


def test_the_workflow_carries_the_record_and_samples_read_cleanly():
    for name in ("deal_terms.yaml", "deal_terms_carve_out.yaml"):
        terms, problems = dt.load_terms(ROOT / "data" / name)
        assert problems == [] and terms["deal_type"] in dt.DEAL_TYPES
    src = (ROOT / "src" / "workflows" / "ma_workflow_mcp.py").read_text(encoding="utf-8")
    assert '"deal_type": deal_types.build(' in src and 'os.environ.get("DEAL_TERMS")' in src


def test_the_handover_note_carries_the_record_and_rechecks_a_saved_one(monkeypatch):
    from src.diligence.handover import build_handover
    from src.diligence.status_deck import build_status

    f = _filings()
    terms, problems = dt.load_terms(ROOT / "data" / "deal_terms_carve_out.yaml")
    rec = dt.build(terms, problems, f, [], today=DAY)
    monkeypatch.setenv("DEAL_TERMS", str(ROOT / "data" / "deal_terms_carve_out.yaml"))
    status = build_status({"findings": [], "traffic_light": "AMBER", "deal_type": rec, "value": {}, "filings": f},
                          run_date="2026-12-12")
    note = build_handover(status, {"findings": []})
    part = note[note.index("## Deal type"):]
    assert "IT hosting and email: exit 2029-03-31; no exit plan" in part and "Ranked changes" in part
    assert "\\\\(" not in part  # escaped once, never twice
    edited = copy.deepcopy(status)
    edited["deal_type"]["value"]["downside"] = 0  # a saved status edited by hand
    part = build_handover(edited, {"findings": []})
    assert "record is damaged" in part[part.index("## Deal type"):]


def test_after_completion_no_close_date_is_forecast_and_behind_plan_is_named():
    terms, problems = dt.load_terms(ROOT / "data" / "deal_terms.yaml")
    rows = [dict(ROWS[0], status="behind", delivered=360_000)]
    rec = dt.build(terms, problems, _filings(), rows, today=DAY, phase="Post-integration")
    assert rec["close"]["review_ends"] is None and "has completed" in rec["close"]["note"]
    assert not any(c["change"].startswith("Plan completion") for c in rec["changes"])
    assert "reported behind plan" in rec["changes"][0]["change"] and "£840,000" in rec["changes"][0]["change"]
    assert dt.tampered(rec) == []


def test_every_favourable_hand_edit_shows_as_damaged():
    """12 Dec 2026, the independent check: edits that made a forecast look better passed the old check."""
    rec = _record("deal_terms_carve_out.yaml")
    edits = [lambda r: (r["value"]["benefits"][0].update(downside=1_200_000, at_stake=0),
                        r["value"].update(downside=1_500_000, at_stake=100_000)),
             lambda r: r["close"].update(latest="2027-03-01"),
             lambda r: r.update(changes=[]),
             lambda r: r["value"].update(sentence="All on track."),
             lambda r: r["approach"].update(approach="absorption", why=dt.APPROACHES[("high", "low")][1]),
             lambda r: r["approach"].update(approach="free text"),
             lambda r: r["tsa"]["services"][-1].update(flags=["no exit plan"]),
             lambda r: r["tsa"]["services"][-1].update(exit_plan=True, flags=[]),
             lambda r: r["value"].update(benefits=[]),
             lambda r: r.update(run_date="2099-01-01"),
             lambda r: r["inputs"]["value_rows"][0].update(yearly_value=-5),
             lambda r: r["questions"].pop()]
    for i, edit in enumerate(edits):
        bad = copy.deepcopy(rec)
        edit(bad)
        assert dt.tampered(bad), i
    # an edit to the inputs themselves is caught against the run's own value tracker and timeline
    bad = copy.deepcopy(rec)
    bad["inputs"]["value_rows"][0]["yearly_value"] = 2_000_000
    again = dt.build(dt.clean_terms(bad["inputs"]["terms"]), (), {"timeline": bad["inputs"]["timeline"]},
                     bad["inputs"]["value_rows"], today=DAY)
    assert dt.tampered(again, ROWS, _filings()["timeline"])  # rows differ from this run's tracker


def test_other_benefits_share_purchase_carve_outs_and_bad_numbers():
    vf = dt.value_forecast([{"benefit": "Customer retention", "target": "keep 21 of 23 contracts", "yearly_value": 500_000,
                             "status": "on track", "due": "", "delivered": None}])
    ch = dt.ranked_changes(vf, {"services": []}, {}, {"approach": "x"}, {"type": "acquisition"})
    assert vf["benefits"][0]["kind"] == "other" and "neither a clear cost saving nor revenue" in ch[0]["change"]
    assert dt.synergy_kind("procurement and headcount savings") == "cost"
    bad = dt.value_forecast([dict(ROWS[1], status="behind", delivered=-50), dict(ROWS[0], yearly_value=True)])
    assert [b["downside"] for b in bad["benefits"]] == [0] and bad["plan"] == 400_000
    qs = dt.staff_and_contracts({"deal_type": "carve-out sale", "structure": "share purchase"}, _filings())
    text = " ".join(q["question"] for q in qs)
    assert "not likely to apply" in text and "may move with the business" not in text
    assert "moved into the unit's own company" in text and sum(q["topic"] == "contracts" for q in qs) == 1
    assert "public companies" in dt.DEAL_TYPES["merger"]["what"]


def test_a_direct_call_with_raw_values_never_crashes():
    rec = dt.build({"tsa_services": [{"service": "x"}], "filing_date": "2027-01-01", "deal_type": "takeover"}, (),
                   _filings(), ROWS, today=DAY)
    assert rec["tsa"]["services"] == [] and rec["close"]["start"] == "2027-01-01" and rec["deal_type"]["type"] == dt.NOT_SET
    assert dt.tampered(rec) == []
    assert "(forecast)" in next(c["change"] for c in rec["changes"] if c["change"].startswith("Plan completion"))


def test_an_edit_to_the_stored_inputs_rebuilt_to_match_still_shows():
    """12 Dec 2026, the re-check: inputs edited and every derived part rebuilt to match passed. The pack now checks the
    inputs against the deal team's terms file, the pack's phase and the deal-stoppers layer."""
    from src.diligence.status_deck import _uk_staff, deal_type_status
    f = _filings()
    carve = ROOT / "data" / "deal_terms_carve_out.yaml"
    terms, problems = dt.load_terms(carve)
    rec = dt.build(terms, problems, f, ROWS, today=DAY)
    honest = deal_type_status(rec, ROWS, f["timeline"], carve, "Due diligence", _uk_staff(f))
    assert honest["checked"] is True
    edits = [lambda i: [x.update(exit_plan=True) for x in i["terms"]["tsa_services"]],
             lambda i: [x.update(months=12) for x in i["terms"]["tsa_services"]],
             lambda i: i["terms"].update(buyer_kind=None),
             lambda i: i["terms"].update(filing_date="2026-12-14"),
             lambda i: i.update(phase="Post-integration"),
             lambda i: i.update(problems=["anything"]),
             lambda i: i["terms"].update(_uk_staff_rule=False),
             lambda i: i["terms"].update(interdependence="high", autonomy_need="low")]
    for n, edit in enumerate(edits):
        bad = copy.deepcopy(rec)
        edit(bad["inputs"])
        rebuilt = dt._derive(bad["inputs"], DAY)  # every derived part made to match the edited inputs
        assert dt.tampered(rebuilt) == []  # consistent with itself...
        assert deal_type_status(rebuilt, ROWS, f["timeline"], carve, "Due diligence", _uk_staff(f))["checked"] is False, n


def test_month_end_services_run_to_the_end_of_the_shorter_month():
    assert dt._last_day(datetime.date(2027, 1, 31), 1) == datetime.date(2027, 2, 28)
    assert dt._last_day(datetime.date(2028, 2, 29), 12) == datetime.date(2029, 2, 28)
    assert dt._last_day(datetime.date(2027, 4, 1), 12) == datetime.date(2028, 3, 31)
