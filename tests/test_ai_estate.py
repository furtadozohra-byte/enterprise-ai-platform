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
    assert out["systems"][0]["came_in"] == ["built on a supplier's model or service",
                                            "third-party language model: bought from a supplier"]
    assert out["systems"][0]["gaps"] == []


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
    assert any("missing or not done" in g and "compliance/r.txt" in g for g in out["systems"][0]["gaps"])
    done = "A data protection impact assessment was completed for the support chatbot in May."
    out = build([_f("COMP-1", "compliance", "The support chatbot replies to customers.", "support chatbot")],
                {"compliance": {"compliance/r.txt": done + " The support chatbot replies to customers."}}, {})
    assert not any("impact assessment" in g for g in out["systems"][0]["gaps"])


def test_the_buyers_plan_to_put_inherited_ai_to_a_high_risk_use_is_listed_with_article_25():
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
    out = build([_f("TECH-1", "it", "The support chatbot answers customers directly.", "support chatbot",
                    document="it/inv.txt")], texts, {})
    assert [u["sentence"] for u in out["unreviewed"]] == ["AI tools in use: a code assistant."]
    many = {"it": {"it/inv.txt": " ".join(f"AI tool number {i} is used." for i in range(ai_estate.MAX_UNREVIEWED + 5))}}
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


# --- Independent check, 9 Dec 2026: each finding below failed before its fix ---------------------------------------

def _one(sentence, system, dept="it", plans=None, extra=None):
    texts = {dept: {f"{dept}/doc.txt": sentence}, **(extra or {})}
    return build([_f("X-1", dept, sentence, system, document=f"{dept}/doc.txt")], texts, plans or {})


def test_a_negated_or_other_tools_plan_is_listed_but_never_marked_as_a_plan():
    quote = "The AI support chatbot answers customers directly."
    for plan in ("The buyer will not use the support chatbot to screen job applicants.",
                 "The buyer has no plan to use the support chatbot to screen job applicants.",
                 "The buyer will keep the support chatbot for customers while a new AI tool screens job applicants."):
        row = _one(quote, "support chatbot", plans={"change/p.txt": plan})["systems"][0]
        assert _shown(row) and not _flagged(row), plan
    hiring = "The AI hiring assistant screens job applicants and ranks candidates."
    for plan in ("The buyer will not rebrand the hiring assistant.", "The buyer will never retrain the hiring assistant.",
                 "The hiring assistant stays as it is and the buyer's brand goes on the website."):
        row = _one(hiring, "hiring assistant", plans={"change/p.txt": plan})["systems"][0]
        assert not _flagged(row), plan


def test_a_short_name_shared_by_two_systems_joins_neither():
    texts = {"it": {"it/a.txt": "The in-house language model drafts reports. The third-party language model answers "
                                "customers. The language model is an AI tool."}}
    out = build([_f("A-1", "it", "The in-house language model drafts reports.", "in-house language model"),
                 _f("A-2", "it", "The third-party language model answers customers.", "third-party language model"),
                 _f("A-3", "it", "The language model is an AI tool.", "language model")], texts, {})
    names = sorted(r["system"] for r in out["systems"])
    assert names == ["in-house language model", "language model", "third-party language model"]
    short = [r for r in out["systems"] if r["system"] == "language model"][0]
    assert any("could be more than one system" in g for g in short["gaps"])


def test_impact_assessments_read_as_done_or_missing_by_their_own_words():
    done = "The DPIA for the support chatbot was completed in 2025 and found no high risks."
    assert not any("impact assessment" in g for g in _one(done, "support chatbot", dept="compliance")["systems"][0]["gaps"])
    passed = "The support chatbot passed its DPIA with no issues."
    assert not any("impact assessment" in g for g in _one(passed, "support chatbot", dept="compliance")["systems"][0]["gaps"])
    outstanding = "The AI hiring assistant screens job applicants. The impact assessment for the hiring assistant is outstanding."
    gaps = _one(outstanding, "hiring assistant", dept="compliance")["systems"][0]["gaps"]
    assert any("missing or not done" in g for g in gaps)


def test_a_document_saying_there_are_no_terms_is_a_gap_not_terms():
    sentence = "The AI sales assistant is bought from a supplier."
    row = _one(sentence, "sales assistant", extra={"legal": {"legal/t.txt": "There is no contract or licence for the sales assistant."}})
    assert any("no valid terms" in g for g in row["systems"][0]["gaps"])


def test_ai_later_in_a_partly_quoted_sentence_is_still_listed_and_quarantined_quotes_cover_nothing():
    sentence = "The support chatbot answers customers, and staff use an AI code assistant on personal accounts."
    out = build([_f("T-1", "it", "The support chatbot answers customers", "support chatbot")],
                {"it": {"it/i.txt": sentence}}, {})
    assert [u["sentence"] for u in out["unreviewed"]] == [sentence]
    quarantined = build([_f("T-1", "it", "The AI support chatbot answers customers.", "support chatbot", quarantined=True)],
                        {"it": {"it/i.txt": "The AI support chatbot answers customers."}}, {})
    assert quarantined["unreviewed"] and quarantined["systems"] == []


def test_an_untitled_first_line_about_ai_is_read():
    out = build([], {"it": {"it/c.txt": "The CRM now uses the OpenAI API and staff use AI on personal accounts.\nMore."}}, {})
    assert out["unreviewed"] and out["unreviewed"][0]["document"] == "it/c.txt"


def test_the_pack_counts_every_unreported_sentence_past_the_cap():
    from src.diligence.status_deck import build_status
    texts = {"it": {f"it/d{i}.txt": "An AI tool is used." for i in range(30)}}
    estate = build([], texts, {})
    assert sum(estate["unreported_by_document"].values()) == 30 and len(estate["unreviewed"]) == 30
    status = build_status({"findings": [], "traffic_light": "GREEN", "ai_estate": estate})
    assert sum(u["sentences"] for u in status["ai_estate_unreviewed"]) == 30 and len(status["ai_estate_unreviewed"]) == 30


def test_a_chatbot_built_on_a_bought_model_is_not_itself_called_bought():
    texts = {"it": {"it/i.txt": "AI tools in use: a customer support chatbot built on a third-party large language model."},
             "commercial": {"commercial/s.txt": "The third-party language model behind the support chatbot is bought on "
                                                "a monthly plan."},
             "legal": {"legal/m.txt": "Terms for the third-party language model used by the company."}}
    out = build([_f("T-1", "it", "AI tools in use: a customer support chatbot built on a third-party large language model.",
                    "support chatbot"),
                 _f("L-1", "legal", "Terms for the third-party language model used by the company.",
                    "third-party language model")], texts, {})
    row = out["systems"][0]
    assert "bought from a supplier" not in row["came_in"]
    assert "built on a supplier's model or service" in row["came_in"]
    assert "third-party language model: bought from a supplier" in row["came_in"]


def test_a_kept_name_is_the_documents_own_spelling_and_odd_plans_do_not_crash():
    assert system_name("Support Chatbot", "The support chatbot answers.") == "support chatbot"
    assert build([], {}, ["x"])["systems"] == []


def test_the_estate_stays_quick_on_a_large_data_room():
    import time
    docs = {f"it/d{i}.txt": " ".join(f"The AI tool{j} system answers customers." for j in range(i % 7, i % 7 + 3))
            for i in range(200)}
    findings = [_f(f"T-{k}", "it", f"The AI tool{k % 60} system answers customers.", f"tool{k % 60} system",
                   document=f"it/d{k % 200}.txt") for k in range(300)]
    start = time.monotonic()
    build(findings, {"it": docs}, {"change/p.txt": "The buyer will keep tool1 system."})
    assert time.monotonic() - start < 20


def test_the_slide_says_how_a_part_came_in_not_just_its_name():
    """9 Dec 2026: the slide cut each entry at its colon, so "third-party language model: bought from a supplier" read
    as the part's name alone."""
    from pptx import Presentation
    from src.diligence.status_deck import build_status, write_deck
    import tempfile, os
    record = {"findings": [], "traffic_light": "AMBER", "ai_estate": {"systems": [{
        "system": "support chatbot", "parts": ["third-party language model"], "departments": ["it"], "findings": [],
        "worst": "MEDIUM", "came_in": ["built on a supplier's model or service",
                                       "third-party language model: bought from a supplier"],
        "law": [], "gaps": [], "integration": []}]}}
    path = write_deck(build_status(record), os.path.join(tempfile.mkdtemp(), "d.pptx"))
    text = "\n".join(c.text for s in Presentation(path).slides for sh in s.shapes if sh.has_table
                     for row in sh.table.rows for c in row.cells)
    assert "third-party language model bought from a supplier" in text


# --- Second independent check, 9 Dec 2026: each failed before its fix ---------------------------------------------

def _plan_row(plan, quote="The AI support chatbot answers customers directly.", system="support chatbot"):
    return _one(quote, system, plans={"change/p.txt": plan})["systems"][0]


def _flagged(row):  # listed and marked as written as a plan for the system
    return [u for u in row["plan_uses"] if u["written_as_a_plan"]]


def _shown(row):  # listed for General Counsel to confirm (every use near the name is listed, never dropped)
    return row["plan_uses"]


def test_a_chain_of_parts_does_not_crash():
    texts = {"it": {"it/i.txt": "The GPT engine behind the support chatbot answers. The support chatbot behind the help "
                                "portal is AI."}}
    out = build([_f("A", "it", "The GPT engine behind the support chatbot answers.", "GPT engine"),
                 _f("B", "it", "The GPT engine behind the support chatbot answers.", "support chatbot"),
                 _f("C", "it", "The support chatbot behind the help portal is AI.", "help portal")], texts, {})
    assert len(out["systems"]) == 1 and sorted(out["systems"][0]["parts"]) == ["GPT engine", "support chatbot"]


def test_a_part_behind_two_systems_is_shown_for_a_person_not_dropped():
    texts = {"it": {"it/i.txt": "The GPT engine behind the support chatbot is AI. The GPT engine behind the sales chatbot is AI."}}
    out = build([_f("A", "it", "The GPT engine behind the support chatbot is AI.", "GPT engine"),
                 _f("B", "it", "The GPT engine behind the support chatbot is AI.", "support chatbot"),
                 _f("C", "it", "The GPT engine behind the sales chatbot is AI.", "sales chatbot")], texts, {})
    engine = [r for r in out["systems"] if r["system"] == "GPT engine"][0]
    assert any("more than one system" in g for g in engine["gaps"])


def test_plans_are_never_dropped_and_flagged_only_when_the_use_sits_right_by_the_name():
    clear = _plan_row("From Day 100 the buyer plans to use the support chatbot to screen job applicants.")
    assert _flagged(clear)
    for plan in ("The buyer will use the support chatbot and its AI model to screen job applicants.",
                 "The buyer will use the support chatbot, once its data feeds from the group CRM are connected and "
                 "fully tested, to screen job applicants.",
                 "The buyer will keep the support chatbot while Workday screens job applicants.",
                 "Alongside the support chatbot, HireRight will screen job applicants.",
                 "The buyer will not use the support chatbot to screen job applicants."):
        row = _plan_row(plan)
        assert not _flagged(row) and _shown(row), plan
    row = _plan_row("The buyer plans to use the support chatbot to screen job applicants, not to answer customers.")
    assert _flagged(row), "a 'not' after the planned use does not cancel it"


def test_the_pack_asks_general_counsel_and_never_concludes_the_buyer_is_the_provider():
    from src.diligence.status_deck import build_status
    estate = _one("The AI support chatbot answers customers directly.", "support chatbot",
                  plans={"change/p.txt": "The buyer will not use the support chatbot to screen job applicants."})
    steps = build_status({"findings": [], "traffic_light": "GREEN", "ai_estate": estate})["next_steps"]
    step = [s for s in steps if "support chatbot" in s][0]
    assert step.startswith("General Counsel to confirm what the buyer's plan means") and "could make" in step
    assert not any("would make" in s for s in steps)


def test_rebrand_or_retrain_of_something_else_in_the_sentence_is_not_flagged():
    hiring = "The AI screening chatbot screens job applicants and ranks candidates."
    for plan in ("The buyer will rebrand the website and keep the screening chatbot.",
                 "The screening chatbot stays as it is and the data team will retrain the pricing model."):
        assert not _flagged(_plan_row(plan, hiring, "screening chatbot")), plan
    assert _flagged(_plan_row("The screening chatbot will be relaunched under the buyer's brand.", hiring, "screening chatbot"))


def test_a_plan_for_a_part_is_read_on_its_system():
    texts = {"it": {"it/i.txt": "The GPT engine behind the support chatbot is AI."}}
    out = build([_f("A", "it", "The GPT engine behind the support chatbot is AI.", "GPT engine"),
                 _f("B", "it", "The GPT engine behind the support chatbot is AI.", "support chatbot")], texts,
                {"change/p.txt": "The buyer plans to use the GPT engine to screen job applicants."})
    assert _flagged(out["systems"][0])


def test_a_one_word_name_joins_but_never_reads_other_systems_sentences():
    texts = {"it": {"it/i.txt": "The AI support chatbot answers customers. The sales chatbot was bought and is used on "
                                "personal accounts."}}
    out = build([_f("A", "it", "The AI support chatbot answers customers.", "support chatbot"),
                 _f("B", "it", "The chatbot is AI.", "chatbot")], texts,
                {"change/p.txt": "The buyer plans to use the sales chatbot to screen job applicants."})
    row = out["systems"][0]
    # a one-word name never reads another system's sentences; near a plan it is only ever shown, never flagged
    assert not any("shadow" in c or "bought" in c for c in row["came_in"]) and not _flagged(row)


def test_a_shared_short_name_reads_no_sentences_and_joins_its_own_ai_form():
    texts = {"it": {"it/i.txt": "The in-house language model was built in-house. The third-party language model was bought."}}
    out = build([_f("A", "it", "The in-house language model was built in-house.", "in-house language model"),
                 _f("B", "it", "The third-party language model was bought.", "third-party language model"),
                 _f("C", "it", "The language model is AI.", "language model"),
                 _f("D", "it", "The AI language model is AI.", "AI language model")], texts,
                {"change/p.txt": "The buyer plans to use the third-party language model to screen job applicants."})
    short = [r for r in out["systems"] if r["system"] in ("language model", "AI language model")]
    assert len(short) == 1 and short[0]["came_in"] == [] and not _flagged(short[0])


def test_a_part_and_its_system_each_keep_how_they_came_in():
    texts = {"it": {"it/i.txt": "The GPT engine behind the support chatbot is AI. The support chatbot was built in-house "
                                "and the GPT engine was bought from a supplier."}}
    out = build([_f("A", "it", "The GPT engine behind the support chatbot is AI.", "GPT engine"),
                 _f("B", "it", "The GPT engine behind the support chatbot is AI.", "support chatbot")], texts, {})
    came_in = out["systems"][0]["came_in"]
    assert "built by the company" in came_in and "GPT engine: bought from a supplier" in came_in
    assert "GPT engine: built by the company" not in came_in


def test_an_assessment_never_carried_out_is_missing():
    gaps = _one("The AI hiring assistant screens job applicants. The hiring assistant's DPIA was never carried out.",
                "hiring assistant", dept="compliance")["systems"][0]["gaps"]
    assert any("missing or not done" in g for g in gaps)


def test_terms_that_are_unsigned_expired_or_lost_are_a_gap():
    for legal in ("The contract for the sales assistant has not been signed.",
                  "The licence for the sales assistant expired and was never renewed.",
                  "Nobody could find a contract for the sales assistant."):
        row = _one("The AI sales assistant is bought from a supplier.", "sales assistant",
                   extra={"legal": {"legal/t.txt": legal}})["systems"][0]
        assert any("no valid terms" in g for g in row["gaps"]), legal


def test_a_first_line_is_skipped_as_a_title_only_when_a_finding_quotes_that_document():
    for text in ("CRM, ERP AND LLM tools: staff use ChatGPT, an AI assistant.\nMore.",
                 "CEO AND CFO approved the AI pricing engine."):
        assert build([], {"it": {"it/c.txt": text}}, {})["unreviewed"], text


def test_a_quote_covers_only_its_own_document():
    out = build([_f("F-1", "finance", "Staff use the AI tool daily", document="finance/a.txt")],
                {"finance": {"finance/a.txt": "Staff use the AI tool daily."},
                 "it": {"it/b.txt": "Staff use the AI tool daily to screen job applicants on personal accounts."}}, {})
    assert [u["document"] for u in out["unreviewed"]] == ["it/b.txt"]


def test_ai_built_on_a_suppliers_model_is_not_called_bought():
    for sentence, expected in (("The AI sales assistant is built on a supplier's model.", ["built on a supplier's model or service"]),
                               ("The AI sales assistant was built in-house on a third-party language model.",
                                ["built on a supplier's model or service", "built by the company"])):
        assert sorted(_one(sentence, "sales assistant")["systems"][0]["came_in"]) == sorted(expected), sentence


# --- Third independent check, 9 Dec 2026: each failed before its fix ----------------------------------------------

def test_a_plan_for_a_one_word_or_shared_name_is_shown_never_dropped():
    for system in ("chatbot", "Copilot"):
        quote = f"The AI {system} answers customers."
        row = _plan_row(f"The buyer will use the {system} to screen job applicants.", quote, system)
        assert _shown(row) and not _flagged(row), system
    texts = {"it": {"it/i.txt": "The in-house language model was built in-house. The third-party language model was "
                                "bought. The language model is AI."}}
    out = build([_f("A", "it", "The in-house language model was built in-house.", "in-house language model"),
                 _f("B", "it", "The third-party language model was bought.", "third-party language model"),
                 _f("C", "it", "The language model is AI.", "language model")], texts,
                {"change/p.txt": "The buyer will use the language model to screen job applicants."})
    short = [r for r in out["systems"] if r["system"] == "language model"][0]
    assert _shown(short) and not _flagged(short)


def test_a_plan_split_by_a_line_break_or_an_abbreviation_is_still_seen():
    for plan in ("The buyer will use the support chatbot\nto screen job applicants.",
                 "The buyer will use the support chatbot for new work, e.g. to screen job applicants."):
        row = _plan_row(plan)
        assert _flagged(row) or _shown(row), plan


def test_a_high_risk_system_put_to_another_high_risk_use_is_shown():
    hiring = "The AI hiring assistant screens job applicants and ranks candidates."
    row = _plan_row("The buyer will use the hiring assistant to set credit scores for individuals.", hiring, "hiring assistant")
    assert _shown(row) or _flagged(row)


def test_a_prohibited_use_is_named_as_prohibited_not_as_a_provider_duty():
    from src.diligence.status_deck import build_status
    estate = _one("The AI support chatbot answers customers directly.", "support chatbot",
                  plans={"change/p.txt": "The buyer will use the support chatbot to detect the emotions of staff."})
    row = estate["systems"][0]
    assert row["plan_uses"][0]["kind"] == "prohibited" and "prohibited in the EU" in row["integration"][0]
    steps = build_status({"findings": [], "traffic_light": "GREEN", "ai_estate": estate})["next_steps"]
    assert any("a use the EU prohibits (Article 5)" in s and "General Counsel" in s for s in steps)


def test_every_unreported_sentence_stays_in_the_run_record():
    texts = {"it": {f"it/d{i}.txt": "An AI tool is used." for i in range(30)}}
    out = build([], texts, {})
    assert len(out["unreviewed"]) == 30 and out["unreviewed_more"] == 0


def test_a_status_report_naming_a_system_is_not_called_the_value_case():
    row = _one("The AI forecasting engine forecasts demand.", "forecasting engine",
               plans={"value/integration_status_report.txt": "The forecasting engine reached 3 clients."})["systems"][0]
    from src.diligence.status_deck import build_status
    status = build_status({"findings": [], "traffic_light": "GREEN", "ai_estate": {"systems": [row]}})
    from src.diligence.handover import build_handover
    assert "value case counts on it" not in build_handover(status, {}).lower()


def test_negative_wording_the_check_named_and_an_unrelated_no():
    for plan in ("The buyer has ruled out using the support chatbot to screen job applicants.",
                 "The buyer decided against using the support chatbot to screen job applicants.",
                 "The buyer will stop using the support chatbot to screen job applicants."):
        assert not _flagged(_plan_row(plan)), plan
    assert _flagged(_plan_row("No later than Day 100, the buyer will use the support chatbot to screen job applicants."))


def test_shadow_ai_by_product_name_is_reported():
    out = build([], {"it": {"it/n.txt": "Staff paste client data into ChatGPT on personal accounts."}}, {})
    assert out["unreviewed"]


def test_each_law_is_listed_once_per_plan_with_the_plainest_reading():
    row = _plan_row("The buyer will use the support chatbot to screen job applicants. Later the support chatbot "
                    "may also help screen job applicants.")
    laws = [u["law"] for u in row["plan_uses"]]
    assert len(laws) == len(set(laws)) and row["plan_uses"][0]["written_as_a_plan"]



# --- Fourth independent check, 9 Dec 2026: each failed before its fix ---------------------------------------------

def test_every_use_near_the_name_is_listed_not_just_the_first():
    for plan, wanted in (("The buyer will use the support chatbot to screen job applicants and detect the emotions of "
                          "candidates.", {"prohibited", "high-risk"}),
                         ("The buyer will use the support chatbot to screen job applicants and score the "
                          "creditworthiness of customers.", {"high-risk"})):
        row = _plan_row(plan)
        assert {u["kind"] for u in row["plan_uses"]} >= wanted, plan
    row = _plan_row("The buyer will use the support chatbot to screen job applicants. It will also rank staff by productivity.")
    assert len({u["law"] for u in row["plan_uses"]}) >= 2


def test_a_use_the_system_already_has_is_listed_too():
    hiring = "The AI hiring assistant screens job applicants and ranks candidates."
    row = _plan_row("The buyer will keep using the hiring assistant to screen job applicants.", hiring, "hiring assistant")
    assert any("already has" in u["law"] for u in row["plan_uses"])


def test_curly_apostrophes_cannot_and_abbreviations_still_read_as_negative():
    for plan in ("The buyer won\u2019t use the support chatbot to screen job applicants.",
                 "The buyer cannot use the support chatbot to screen job applicants.",
                 "The buyer will not, as agreed with Mr. Okoro, use the support chatbot to screen job applicants."):
        row = _plan_row(plan)
        assert _shown(row) and not _flagged(row), plan


def test_another_tools_use_or_retraining_people_is_not_marked_as_a_plan_for_the_system():
    for plan in ("Workday will screen job applicants, with the support chatbot answering their questions.",
                 "Workday will screen job applicants, so the support chatbot can answer questions."):
        assert not _flagged(_plan_row(plan)), plan
    hiring = "The AI hiring assistant screens job applicants and ranks candidates."
    for plan in ("The hiring assistant will be used to retrain recruiters.",
                 "The hiring assistant will be used to rebuild the careers page."):
        assert not _flagged(_plan_row(plan, hiring, "hiring assistant")), plan


def test_a_i_means_ai_only_in_capitals():
    from src.diligence.ai_law import AI_WORDS
    assert AI_WORDS.search("A.I. tools are used") and not AI_WORDS.search("Jan de Vries, CFO a.i., signed the loan")


# --- Fifth independent check, 9 Dec 2026: each failed before its fix ----------------------------------------------

def _deck_text(status):
    from pptx import Presentation
    from src.diligence.status_deck import write_deck
    import os
    import tempfile
    deck = Presentation(write_deck(status, os.path.join(tempfile.mkdtemp(), "d.pptx")))
    return "\n".join([s.notes_slide.notes_text_frame.text for s in deck.slides] +
                     [sh.text_frame.text for s in deck.slides for sh in s.shapes if sh.has_text_frame] +
                     [c.text for s in deck.slides for sh in s.shapes if sh.has_table for r in sh.table.rows for c in r.cells])


def test_nothing_in_the_pack_concludes_the_buyer_becomes_the_provider():
    from src.diligence.handover import build_handover
    from src.diligence.status_deck import build_status
    estate = _one("The AI hiring assistant screens job applicants and ranks candidates.", "hiring assistant",
                  plans={"change/p.txt": "The hiring assistant will be relaunched under the buyer's brand."})
    status = build_status({"findings": [], "traffic_light": "GREEN", "ai_estate": estate})
    text = _deck_text(status) + build_handover(status, {}) + str(status)
    assert "would make" not in text and "makes the buyer's group" not in text and "becomes its provider" not in text


def test_a_persons_name_in_the_buyers_plan_never_reaches_the_pack():
    from src.diligence.handover import build_handover
    from src.diligence.status_deck import build_status
    estate = _one("The AI hiring assistant screens job applicants and ranks candidates.", "hiring assistant",
                  plans={"change/p.txt": "The hiring assistant will help dismiss Dana Okafor and other staff, and "
                                         "promote Priya Shah, salary 54000, ahead of other employees."})
    assert estate["systems"][0]["plan_uses"]  # the uses are found, so the words would have been quoted
    status = build_status({"findings": [], "traffic_light": "GREEN", "ai_estate": estate})
    text = _deck_text(status) + build_handover(status, {}) + str(status)
    assert "Okafor" not in text and "Priya" not in text and "54000" not in text


def test_a_malformed_estate_row_never_crashes_the_pack():
    from src.diligence.handover import build_handover
    from src.diligence.status_deck import build_status
    record = {"findings": [], "traffic_light": "GREEN",
              "ai_estate": {"systems": [{}, {"system": None}, {"system": "x", "findings": None, "departments": None}, 5]}}
    status = build_status(record)
    _deck_text(status)
    build_handover(status, record)


# --- Sixth independent check, 9 Dec 2026: each failed before its fix ----------------------------------------------

def test_every_malformed_estate_shape_is_left_out_without_breaking_the_pack():
    from src.diligence.handover import build_handover
    from src.diligence.status_deck import build_status
    bad = {"x": 1}
    rows = [{"system": "s", k: [bad, 5, None]} for k in ("findings", "departments", "also_called", "parts", "came_in",
                                                        "law", "gaps", "integration", "integration_short", "value_case",
                                                        "plan_uses", "statuses", "documents")]
    for estate in ({"systems": rows}, {"systems": 5}, {"ai_findings_without_a_system": 5}, {"unreviewed": 5},
                   {"unreported_by_document": 5}, {"systems": [{"system": "s", "origin": 5, "worst": bad}]}):
        record = {"findings": [], "traffic_light": "GREEN", "ai_estate": estate}
        status = build_status(record)
        _deck_text(status)
        build_handover(status, record)


def test_the_pack_says_what_the_plan_names_and_concludes_nothing():
    from src.diligence.handover import build_handover
    from src.diligence import sample_deck as sd
    from src.diligence.status_deck import build_status
    record = sd.run_sample()
    status = build_status(record)
    text = _deck_text(status) + build_handover(status, record) + str(status)
    assert "names it near EU AI Act" not in text and "names it near a use the AI-law register lists" in text
    assert "is likely its provider" not in text and "General Counsel confirms whether the company is its provider" in text
    assert "would change" not in text and "plans change" not in text


def test_rebrands_and_changes_are_named_as_such_on_the_slide_and_in_the_next_step():
    """Seventh independent check, 9 Dec 2026: the slide line called a rebrand "a use listed under", and the next step
    counted rebrands and changes as register uses."""
    from src.diligence.status_deck import build_status
    screening = "The AI screening assistant screens job applicants and ranks candidates."
    estate = _one(screening, "screening assistant", plans={"change/p.txt": "The screening assistant will be relaunched "
                                                                           "under the buyer's brand and retrained on its own data."})
    row = estate["systems"][0]
    assert row["integration_short"][0].startswith("change/p.txt names it near a ") and "use listed under" not in row["integration_short"][0]
    steps = build_status({"findings": [], "traffic_light": "GREEN", "ai_estate": estate})["next_steps"]
    assert any("mentions a rebrand or a change near it" in s for s in steps)
