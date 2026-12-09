"""The inherited AI estate (9 Dec 2026): every AI system the buyer would take on, joined across departments, by code."""
from src.diligence import ai_estate
from src.diligence.ai_estate import build, system_name


def _f(fid, dept, quote, system=None, severity="MEDIUM", document="x/doc.txt", **extra):
    f = {"id": fid, "department": dept, "quote": quote, "severity": severity, "document": document, "issue": f"Issue {fid}"}
    if system:
        f["ai_system"] = system
    return dict(f, **extra)


def test_a_system_name_is_kept_only_in_the_documents_own_words():
    doc = "The support chatbot answers customers. AI tools in use: a code assistant."
    assert system_name("support chatbot", doc) == "support chatbot"
    assert system_name("the support chatbot", doc) == "support chatbot"
    assert system_name("customer helpdesk bot", doc) is None  # not in the document
    assert system_name("AI tool", "An AI tool screens job applications.") is None  # generic words name nothing
    assert system_name(None, doc) is None and system_name(["support chatbot"], doc) is None
    assert system_name("x" * 70, "x" * 70) is None


def test_findings_on_one_system_are_joined_across_departments_however_many_steps_apart():
    texts = {"legal": {"legal/ip.txt": "The company's core forecasting engine was first written by the founders."},
             "finance": {"finance/notes.txt": "The AI forecasting engine cuts waste by 30%."}}
    out = build([_f("LEGAL-1", "legal", "The company's core forecasting engine was first written by the founders.",
                    "core forecasting engine"),
                 _f("FINANCE-1", "finance", "The AI forecasting engine cuts waste by 30%.", "AI forecasting engine"),
                 _f("COMMERCIAL-1", "commercial", "The forecasting engine runs on one cloud.", "forecasting engine")],
                texts, {})
    assert len(out["systems"]) == 1
    row = out["systems"][0]
    assert sorted(row["findings"]) == ["COMMERCIAL-1", "FINANCE-1", "LEGAL-1"]
    assert row["departments"] == ["commercial", "finance", "legal"]
    assert row["came_in"] == ["built by the company"]


def test_a_model_behind_a_system_is_shown_as_its_part_not_a_second_system():
    texts = {"commercial": {"commercial/terms.txt": "The third-party language model behind the support chatbot is "
                                                    "bought on a monthly plan."},
             "it": {"it/inv.txt": "The support chatbot answers customers directly."},
             "legal": {"legal/terms.txt": "Terms for the third-party language model used by the company."}}
    out = build([_f("TECH-1", "it", "The support chatbot answers customers directly.", "support chatbot"),
                 _f("LEGAL-1", "legal", "Terms for the third-party language model used by the company.",
                    "third-party language model")], texts, {})
    assert [r["system"] for r in out["systems"]] == ["support chatbot"]
    assert out["systems"][0]["parts"] == ["third-party language model"]
    assert out["systems"][0]["came_in"] == ["bought from a supplier"] and out["systems"][0]["gaps"] == []


def test_how_ai_came_in_is_read_from_the_documents_and_a_silent_room_is_a_gap():
    def came_in(sentence):
        texts = {"it": {"it/inv.txt": sentence}}
        row = build([_f("TECH-1", "it", sentence, "sales assistant")], texts, {})["systems"][0]
        return row["came_in"], row["gaps"]
    assert came_in("The AI sales assistant is used by staff on personal accounts.")[0] == [
        "brought in by staff on their own accounts (shadow AI)"]
    assert came_in("The AI sales assistant is a feature of the CRM software.")[0] == ["built into another product"]
    assert came_in("The AI sales assistant was developed in-house.")[0] == ["built by the company"]
    entry, gaps = came_in("The AI sales assistant drafts emails.")
    assert entry == [] and any("does not say how it came into the company" in g for g in gaps)
    assert any("No supplier terms" in g for g in gaps)


def test_ai_the_company_bought_with_no_terms_in_the_room_is_a_gap_and_terms_close_it():
    sentence = "The AI sales assistant is bought from a supplier."
    bare = build([_f("TECH-1", "it", sentence, "sales assistant")], {"it": {"it/inv.txt": sentence}}, {})
    assert any("No supplier terms" in g for g in bare["systems"][0]["gaps"])
    texts = {"it": {"it/inv.txt": sentence}, "legal": {"legal/t.txt": "The sales assistant licence runs to 2028."}}
    assert not any("No supplier terms" in g for g in build([_f("TECH-1", "it", sentence, "sales assistant")], texts,
                                                             {})["systems"][0]["gaps"])


def test_an_impact_assessment_the_room_says_is_missing_is_a_gap_and_one_it_records_is_not():
    none = "No data protection impact assessment has been recorded for the support chatbot."
    out = build([_f("COMP-1", "compliance", none, "support chatbot")], {"compliance": {"compliance/r.txt": none}}, {})
    assert any("records no impact assessment" in g and "compliance/r.txt" in g for g in out["systems"][0]["gaps"])
    done = "A data protection impact assessment was completed for the support chatbot in May."
    out = build([_f("COMP-1", "compliance", "The support chatbot replies to customers.", "support chatbot")],
                {"compliance": {"compliance/r.txt": done + " The support chatbot replies to customers."}}, {})
    assert not any("impact assessment" in g for g in out["systems"][0]["gaps"])


def test_the_buyers_plan_to_put_inherited_ai_to_a_high_risk_use_makes_the_buyer_its_provider():
    """EU AI Act Article 25(1)(c): changing a system's intended purpose so it becomes high-risk."""
    quote = "The support chatbot answers customers directly."
    plan = {"change/plan.txt": "From Day 100 the buyer plans to use the support chatbot to screen job applicants."}
    row = build([_f("TECH-1", "it", quote, "support chatbot")], {"it": {"it/inv.txt": quote}}, plan)["systems"][0]
    assert row["integration"] and "Article 25(1)(c)" in row["integration"][0] and "change/plan.txt" in row["integration"][0]
    quiet = {"change/plan.txt": "The buyer plans to keep the support chatbot for customer questions."}
    assert build([_f("TECH-1", "it", quote, "support chatbot")], {"it": {"it/inv.txt": quote}}, quiet)["systems"][0][
        "integration"] == []


def test_rebranding_or_retraining_a_high_risk_system_is_flagged_and_a_low_risk_one_is_not():
    hiring = "The AI hiring assistant screens job applicants and ranks candidates for each vacancy."
    texts = {"it": {"it/inv.txt": hiring}}
    rebrand = {"change/plan.txt": "The hiring assistant will be relaunched under the buyer's brand."}
    row = build([_f("TECH-1", "it", hiring, "hiring assistant")], texts, rebrand)["systems"][0]
    assert any("Article 25(1)(a)" in x for x in row["integration"])
    retrain = {"change/plan.txt": "The buyer will retrain the hiring assistant on its own data."}
    row = build([_f("TECH-1", "it", hiring, "hiring assistant")], texts, retrain)["systems"][0]
    assert any("Article 25(1)(b)" in x for x in row["integration"])
    chat = "The AI support chatbot answers customers."
    row = build([_f("TECH-1", "it", chat, "support chatbot")], {"it": {"it/inv.txt": chat}},
                {"change/plan.txt": "The support chatbot will be relaunched under the buyer's brand."})["systems"][0]
    assert row["integration"] == []  # not high-risk: Article 25(1)(a) does not reach it


def test_hr_ai_stays_in_the_hr_clean_team_and_hr_documents_are_never_read():
    hr_quote = "An AI tool screens job applications for Dana Okafor's team."
    texts = {"hr": {"hr/terms.txt": "Dana Okafor runs the support chatbot rota. " + hr_quote},
             "it": {"it/inv.txt": "The support chatbot answers customers directly."}}
    out = build([_f("HR-1", "hr", hr_quote, "support chatbot"),
                 _f("TECH-1", "it", "The support chatbot answers customers directly.", "support chatbot")], texts, {})
    text = str(out)
    assert "Okafor" not in text and "hr/terms.txt" not in text
    hr_rows = [r for r in out["systems"] if r["departments"] == ["hr"]]
    assert len(hr_rows) == 1 and "HR clean team" in hr_rows[0]["system"] and hr_rows[0]["findings"] == ["HR-1"]
    chatbot = [r for r in out["systems"] if r["system"] == "support chatbot"][0]
    assert chatbot["findings"] == ["TECH-1"]  # the HR finding is not joined to a named system


def test_ai_in_the_data_room_that_no_finding_quotes_is_listed_and_quoted_ai_is_not():
    texts = {"it": {"it/inv.txt": "SYSTEMS INVENTORY, Example Ltd. Fictional sample about AI.\n"
                                  "The support chatbot answers customers directly. AI tools in use: a code assistant."}}
    out = build([_f("TECH-1", "it", "The support chatbot answers customers directly.", "support chatbot")], texts, {})
    assert [u["sentence"] for u in out["unreviewed"]] == ["AI tools in use: a code assistant."]
    many = {"it": {"it/inv.txt": " ".join(f"AI tool number {i} is used." for i in range(25))}}
    out = build([], many, {})
    assert len(out["unreviewed"]) == ai_estate.MAX_UNREVIEWED and out["unreviewed_more"] == 5


def test_a_named_thing_with_no_ai_anywhere_is_not_an_ai_system_and_quarantined_findings_are_left_out():
    texts = {"commercial": {"commercial/t.txt": "The cloud contract renews in May."}}
    assert build([_f("COMMERCIAL-1", "commercial", "The cloud contract renews in May.", "cloud contract")], texts,
                 {})["systems"] == []
    sentence = "The AI support chatbot answers customers."
    assert build([_f("TECH-1", "it", sentence, "support chatbot", quarantined=True)], {"it": {"it/i.txt": sentence}},
                 {})["systems"] == []


def test_an_ai_finding_that_names_no_system_is_listed_on_its_own():
    out = build([_f("FINANCE-5", "finance", "Spend on AI models was £310,000.")], {}, {})
    assert out["systems"] == [] and out["ai_findings_without_a_system"] == ["FINANCE-5"]


def test_the_sample_deal_shows_the_inherited_estate_in_the_pack_and_the_handover():
    from src.diligence import sample_deck as sd
    from src.diligence.handover import build_handover
    from src.diligence.status_deck import build_status
    record = sd.run_sample()
    sentences = [u["sentence"] for u in record["ai_estate"]["unreviewed"]]
    assert any("code assistant" in s for s in sentences)  # the AI no agent reported is not lost
    status = build_status(record)
    systems = {r["system"]: r for r in status["ai_estate"]}
    assert {"support chatbot", "forecasting engine"} <= set(systems)
    assert systems["support chatbot"]["parts"] == ["third-party language model"]
    assert any("Article 25(1)(c)" in x for x in systems["support chatbot"]["integration"])
    assert systems["forecasting engine"]["value_case"] == ["value/deal_value_case.txt"]
    assert any("provider" in n and "support chatbot" in n for n in status["next_steps"])
    text = str(status["ai_estate"]) + str(status["ai_estate_unreviewed"])
    assert "Okafor" not in text and "code assistant" not in text  # the pack names documents, not their sentences
    assert "The AI the buyer inherits" in build_handover(status, record)


def test_an_hr_findings_system_name_never_reaches_the_pack_or_the_handover():
    """9 Dec 2026: the system name is an HR document's own words, so it is held back like the HR document's name."""
    from src.diligence.handover import build_handover
    from src.diligence.status_deck import build_status
    record = {"findings": [{"id": "HR-1", "department": "hr", "issue": "AI screens applicants", "severity": "MEDIUM",
                            "document": "hr/terms.txt", "quote": "The Okafor screening bot rejects job applicants.",
                            "ai_system": "Okafor screening bot"}], "traffic_light": "AMBER"}
    status = build_status(record)
    assert "Okafor screening bot" not in str(status) and "Okafor screening bot" not in build_handover(status, record)


def test_the_slide_names_only_the_high_findings_as_the_worst():
    """9 Dec 2026: the cell named every finding on the system as its worst, medium ones included."""
    from src.diligence.status_deck import build_status
    record = {"findings": [{"id": "LEGAL-2", "department": "legal", "issue": "Engine may not belong", "severity": "HIGH",
                            "document": "legal/ip.txt", "quote": "x"},
                           {"id": "FINANCE-4", "department": "finance", "issue": "Claim untested", "severity": "MEDIUM",
                            "document": "finance/n.txt", "quote": "y"}], "traffic_light": "RED",
              "ai_estate": {"systems": [{"system": "forecasting engine", "departments": ["finance", "legal"],
                                         "findings": ["LEGAL-2", "FINANCE-4"], "worst": "HIGH", "came_in": [],
                                         "law": [], "gaps": [], "integration": []}]}}
    assert build_status(record)["ai_estate"][0]["high"] == ["LEGAL-2"]
