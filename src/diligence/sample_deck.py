"""Build the sample IMO status deck for the fictional Kestrel Bay deal, with no model and no network.

The department agents' replies here are written for the sample (every quote is copied from the sample data
room), and the run goes through the real workflow: the source check, routing, the response round, the
traffic light and the sign-off step. The deck says on every slide that its findings are sample findings.

    python3 -m src.diligence.sample_deck        # writes docs/sample/ (deck, status JSON)
"""
import contextlib
import json
import re
import os
from pathlib import Path

os.environ.setdefault("PLATFORM_NO_DOTENV", "1")  # before the workflow loads its settings: no .env keys, no network

from langchain_core.messages import HumanMessage  # noqa: E402

import src.workflows.ma_workflow_mcp as wf  # noqa: E402
from src.diligence.identity import serve_read
from src.diligence.handover import write_handover
from src.diligence import ai_bom, seller_qa
from src.diligence.status_deck import add_qa, build_status, save_status, write_deck

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "docs" / "sample"


def f(issue, severity, document, quote, why, also=(), needed_by=None, note=None, origin=None, system=None):
    item = {"issue": issue, "severity": severity, "document": document, "quote": quote, "why_it_matters": why,
            "also_relevant_to": list(also)}
    if origin:
        item["ai_origin"] = origin
    if system:  # the AI system's name as its document words it (kept only if the document says it)
        item["ai_system"] = system
    if needed_by:
        item["needed_by"] = needed_by
    if note:
        item["integration_note"] = note
    return item


FINDINGS = {
    "legal": [
        f("Largest customer can terminate on a change of control", "HIGH", "legal/customer_agreement_brightwell.txt",
          "Either party may terminate this Agreement on 30 days' written notice if the other party undergoes a Change of Control.",
          "Brightwell could leave after completion.", ["finance", "commercial"], "before signing",
          "Agree a Brightwell retention plan and a joint customer call for Day 1."),
        f("Core forecasting engine may not belong to the company", "HIGH", "legal/ip_assignment_founders.txt",
          "Nothing in this deed assigns rights in software created before 1 March 2022",
          "The engine was first written in 2021, before the assignment date.", (), "before signing",
          "Make a signed assignment of the 2021 code a condition of completion.", system="core forecasting engine"),
        f("Exclusivity limits growth with other UK grocers", "MEDIUM", "legal/customer_agreement_brightwell.txt",
          "The Supplier shall not provide analytics services to any other grocery retailer in the United Kingdom",
          "Restricts the buyer's plans in the same market.", (), "before completion",
          "Keep the buyer's grocery work separate until the clause is renegotiated."),
        f("The AI model supplier may use the company's prompts and outputs", "MEDIUM", "legal/ai_model_terms.txt",
          "The provider's standard terms allow it to use customer prompts and outputs to improve its services unless the customer opts out.",
          "Customer data could end up improving someone else's model.", ["compliance", "it"], "before completion",
          "Opt out before Day 1 and move to the buyer's negotiated AI terms.", system="third-party language model"),
    ],
    "finance": [
        f("Loan must be repaid in full on completion", "HIGH", "finance/loan_facility.txt",
          "The Facility, with all accrued interest, becomes immediately due and repayable if a Change of Control occurs.",
          "The facility (£2.5m) and interest fall due at completion, with a 2% fee if repaid before 31 March 2027.",
          (), "before completion",
          "Fund the repayment and fee in the completion cash plan."),
        f("Revenue depends heavily on one customer", "MEDIUM", "finance/management_accounts_fy2026.txt",
          "Largest customer: Brightwell Retail plc, 38% of revenue.", "Losing one customer would cut revenue by over a third.",
          ["legal"], "before signing",
          "Put Brightwell revenue on the weekly integration dashboard."),
        f("Profit includes £0.4m of one-off costs added back", "LOW", "finance/management_accounts_fy2026.txt",
          "EBITDA: £1.2m, after adding back £0.4m of one-off costs", "Underlying profit may be lower.", (), "before signing",
          "Rebase the integration budget on profit before add-backs."),
        f("AI savings claimed to investors have no supporting analysis", "MEDIUM", "finance/investor_presentation_notes.txt",
          "No analysis supporting the 30% figure is held in the finance folder.",
          "The price may rest on an AI claim nobody has tested.", ["commercial"], "before signing",
          "Keep the 30% claim out of the synergy case until it is tested.", system="AI forecasting engine"),
        f("AI and cloud spend more than doubled", "LOW", "finance/investor_presentation_notes.txt",
          "Spend on AI models and cloud computing was £310,000 in the year to 31 March 2026",
          "A fast-growing cost line.", (), "first 100 days", "Bring AI spend into the buyer's cost review."),
        f("Revenue grew strongly year on year", "GOOD", "finance/management_accounts_fy2026.txt",
          "Revenue for the year: £8.4m (2025: £6.1m).", "Growth of about 38% in a year."),
    ],
    "commercial": [
        f("Customers renew: 19 of 23 contracts renewed in 2026, none lost", "GOOD", "commercial/customer_contracts_summary.txt",
          "Nineteen of the 23 customer contracts renewed in 2026, and none was lost.", "A loyal customer base."),
        f("Service credits can cut fees by 20% on three contracts", "LOW", "commercial/customer_contracts_summary.txt",
          "Three customer contracts allow the customer to reduce fees by 20% if service levels are missed",
          "A small revenue risk if service slips during integration.", (), "first 100 days",
          "Freeze changes to the three affected services until service levels are stable."),
        f("The platform depends on one cloud provider's standard terms", "MEDIUM", "commercial/supplier_terms.txt",
          "The forecasting engine runs on a single cloud provider under a standard online agreement",
          "Terms can change on 30 days' notice; no negotiated protection.", ["it"], "before Day 1",
          "Move the platform onto the buyer's negotiated cloud contract.", system="forecasting engine"),
        f("Contracts promise 90% forecast accuracy from the AI engine", "MEDIUM", "commercial/customer_contracts_summary.txt",
          "Customer contracts describe the forecasting engine as AI-powered and promise forecast accuracy of at least 90%.",
          "A missed promise could trigger fee reductions.", ["legal"], "before completion",
          "Measure accuracy each month from Day 1 and report it to customers.", system="forecasting engine"),
    ],
    "tax": [
        f("Tax filings are up to date with no open enquiries", "GOOD", "tax/hmrc_correspondence.txt",
          "No open enquiries from HMRC at the date of this log.", "No known disputes with HMRC."),
        f("R&D relief claim was not reviewed by an adviser", "LOW", "tax/tax_computations_summary.docx",
          "The R&D claim was prepared by the finance team without an external adviser's review.",
          "£210,000 of relief could be challenged later.", ["finance"], "before completion",
          "Have the buyer's tax adviser review the claim before the next filing."),
    ],
    "compliance": [
        f("Customer reports are stored in the US without a transfer assessment", "MEDIUM", "compliance/data_protection_register.txt",
          "Customer reports are stored in the United States without a recorded transfer assessment.",
          "A data protection gap for 2.1 million shoppers' data.", ["it", "legal"], "before completion",
          "Complete a transfer assessment or move the reports to the UK before Day 1."),
        f("No data protection impact assessment for the chatbot", "MEDIUM", "compliance/data_protection_register.txt",
          "No data protection impact assessment has been recorded for the support chatbot.",
          "An AI system talking to customers without a recorded assessment.", ["it"], "first 100 days",
          "Run the impact assessment within the first 100 days.", system="support chatbot"),
        f("Customers are told when they are talking to the chatbot", "GOOD", "compliance/data_protection_register.txt",
          "The support chatbot tells customers they are talking to an automated assistant.", "A basic AI transparency step is in place.",
          system="support chatbot"),
        f("Anti-bribery policy and training in place", "GOOD", "compliance/anti_bribery_policy.pdf",
          "An anti-bribery policy was adopted in 2024, and all staff completed training in 2026.", "A sound basis to build on."),
    ],
    "hr": [
        f("Key engineers have no restrictive covenants", "MEDIUM", "hr/employee_terms_summary.txt",
          "None of the four senior engineers has a non-compete or non-solicitation clause in their contract.",
          "They could leave for a competitor straight after the sale.", (), "before signing",
          "Agree retention terms with the four engineers before Day 1."),
        f("Retention bonuses fall due on the sale", "LOW", "hr/retention_bonus_letters.txt",
          "Six employees will receive a bonus totalling £180,000, payable within 30 days of completion",
          "Cash needed at completion.", ["finance"], "before completion",
          "Pay through the buyer's payroll in the first month."),
        f("An AI tool rejects some job applicants before a person sees them", "MEDIUM", "hr/employee_terms_summary.txt",
          "An AI tool screens job applications and rejects some before a person sees them, since early 2026.",
          "Automated rejections may raise data protection and fairness questions.", ["compliance"], "first 100 days",
          "Have a person review every rejection from Day 1."),
        f("Pay of the head of engineering", "LOW", "hr/employee_terms_summary.txt",
          "Annual salary of the head of engineering, Dana Okafor: £128,000.", "Key person cost.", (), "first 100 days",
          "Map to the buyer's pay bands in the first 100 days."),
    ],
    "it": [
        f("Administrator accounts lack multi-factor authentication", "HIGH", "it/systems_inventory.txt",
          "Administrator accounts for the cloud platform do not require multi-factor authentication.",
          "An easy route for attackers into customer data.", (), "before Day 1",
          "Turn on multi-factor authentication for every administrator before Day 1."),
        f("Two high-severity security findings are still open", "HIGH", "it/security_review_2026.txt",
          "Two high-severity findings remain open: an exposed storage bucket containing customer reports, and shared administrator passwords.",
          "Known weaknesses the buyer would inherit.", (), "before Day 1",
          "Close both findings before connecting any system to the buyer's network."),
        f("No inventory of encryption and no post-quantum plan", "MEDIUM", "it/encryption_summary.txt",
          "There is no inventory of where encryption keys and algorithms are used across the company's systems.",
          "RSA-2048 key exchange will need replacing; without an inventory the buyer cannot plan it.", (), "first 100 days",
          "Build the encryption inventory into the buyer's post-quantum plan."),
        f("Chatbot replies reach customers with no human review", "MEDIUM", "it/systems_inventory.txt",
          "The support chatbot answers customers directly, with no human review of its replies.",
          "Wrong answers go straight to customers.", ["compliance", "commercial"], "before Day 1",
          "Have a person sample chatbot replies every week from Day 1.",
          {"vendor": "not in the documents", "model": "third-party large language model", "licence": "not in the documents"},
          system="support chatbot"),
        f("Customer data is encrypted at rest", "GOOD", "it/encryption_summary.txt",
          "Customer data is encrypted at rest with AES-256.", "A strong baseline for stored data."),
    ],
}
RESPONSES = {
    "legal": [{"id": "FINANCE-2", "response": "challenge",
               "comment": "Should be HIGH: that customer can terminate on a change of control.",
               "document": "legal/customer_agreement_brightwell.txt",
               "quote": "Either party may terminate this Agreement on 30 days' written notice if the other party undergoes a Change of Control."},
              {"id": "COMPLIANCE-1", "response": "agree", "comment": "The customer contracts will need checking for data location terms."}],
    "finance": [{"id": "HR-2", "response": "add", "comment": "Adds to the cash needed at completion, on top of the loan repayment.",
                 "document": "finance/loan_facility.txt",
                 "quote": "An early repayment fee of 2% of the amount repaid applies to any repayment before 31 March 2027."}],
}


# The change agent's sample reply: two readiness ratings and four milestone dates, each quoted from the change
# area. Need, Fit and Leadership are left out on purpose: nothing in the documents shows them. (Hearing about a
# sale is not the same as seeing why change is needed.)
S, P = "change/staff_pulse_survey.txt", "change/integration_planning_note.txt"
CHANGE = [
    {"kind": "readiness", "factor": "Personal value", "rating": "weak", "document": S,
     "evidence": "Job security is the main worry, so few yet see anything in it for them.",
     "quote": "The most common concern raised was job security after a sale."},
    {"kind": "readiness", "factor": "Capability", "rating": "weak", "document": P,
     "evidence": "No training plan for the buyer's systems exists yet.",
     "quote": "No training plan for the buyer's systems has been prepared."},
    {"kind": "milestone", "milestone": "Signing", "date": "15 January 2027", "document": P,
     "quote": "The target signing date is 15 January 2027."},
    {"kind": "milestone", "milestone": "Completion", "date": "31 March 2027", "document": P,
     "quote": "The target completion date is 31 March 2027, which will also be Day 1."},
    {"kind": "milestone", "milestone": "Day 1", "date": "31 March 2027", "document": P,
     "quote": "The target completion date is 31 March 2027, which will also be Day 1."},
    {"kind": "milestone", "milestone": "Day 100", "date": "8 July 2027", "document": P,
     "quote": "The integration plan sets a review on 8 July 2027, Day 100."},
]


# The value agent's sample reply: three targets from the deal value case; statuses only when the integration
# status report (in the post-integration sample) is in the agent's area.
V, R = "value/deal_value_case.txt", "value/integration_status_report.txt"
VALUE_TARGETS = [
    {"kind": "target", "benefit": "Cross-selling to grocery clients", "document": V, "due": "31 December 2027",
     "yearly_value": "£1,200,000",
     "target": "Sell the forecasting engine to 10 of the buyer's grocery clients, worth £1,200,000 a year in new revenue.",
     "quote": "sell the forecasting engine to 10 of the buyer's grocery clients by 31 December 2027, worth £1,200,000 a "
              "year in new revenue"},
    {"kind": "target", "benefit": "Cloud hosting saving", "document": V, "due": "30 September 2027", "yearly_value": "£400,000",
     "target": "Save £400,000 a year by moving cloud hosting onto the buyer's contract.",
     "quote": "save £400,000 a year by moving cloud hosting onto the buyer's contract by 30 September 2027"},
    {"kind": "target", "benefit": "Customer retention", "document": V, "due": "31 March 2028",
     "target": "Keep at least 21 of the 23 customer contracts in place.",
     "quote": "keep at least 21 of the 23 customer contracts in place until 31 March 2028"},
]
VALUE_STATUSES = [
    {"kind": "status", "benefit": "Cross-selling to grocery clients", "status": "behind", "document": R, "delivered": "£360,000",
     "evidence": "Three clients have signed against a plan of six by this date.",
     "quote": "3 of the buyer's grocery clients have signed for the forecasting engine so far, against a plan of 6 by this "
              "date, worth £360,000 a year"},
    {"kind": "status", "benefit": "Cloud hosting saving", "status": "achieved", "document": R, "delivered": "£410,000",
     "evidence": "The move is complete and the saving is above target.",
     "quote": "the move onto the buyer's contract is complete, and the annual saving is confirmed at £410,000"},
    {"kind": "status", "benefit": "Customer retention", "status": "on track", "document": R,
     "evidence": "22 of 23 contracts remain, above the minimum of 21.",
     "quote": "22 of the 23 customer contracts remain in place."},
]


# The routing agent's sample proposal for the one deal-critical example: who needs to know, and why.
ROUTING_EXAMPLE = {"id": "FINANCE-2", "sensitivity": "competitively sensitive", "countries": ["UK"], "deal_critical": True,
                   "send_to": [{"department": "legal", "why": "The customer agreement's change of control terms decide "
                                                              "whether this revenue stays after the deal."},
                               {"department": "commercial", "why": "Commercial owns the renewal plan for this customer."}]}


def scripted(messages):
    prompt = messages[0]["content"]
    if "You are the change management agent" in prompt:
        return json.dumps(CHANGE)
    if "You are the routing agent" in prompt:
        # Every finding labelled general with no extra departments, except the one deal-critical example.
        ids = re.findall(r"^\[([A-Z]+-\d+)\]", prompt, re.M)
        return json.dumps([ROUTING_EXAMPLE if i == "FINANCE-2" else {"id": i, "send_to": [], "sensitivity": "general",
                                                                      "countries": ["UK"], "deal_critical": False}
                           for i in ids])
    if "You are the value tracking agent" in prompt:
        return json.dumps(VALUE_TARGETS + (VALUE_STATUSES if R in prompt else []))
    for dept in FINDINGS:
        if f"You are the {dept} due diligence agent" in prompt:
            if "Other departments flagged these findings" in prompt:
                return json.dumps(RESPONSES.get(dept, []))
            return json.dumps(FINDINGS[dept])
    return "[]"


SAMPLE_IDENTITY = ("no model called (written sample replies)", "sample run")


SAMPLE_REQUEST = "Weekly status: Kestrel Bay Analytics data room"


def sample_request(shield_baseline: dict | None = None) -> dict:
    return {"messages": [HumanMessage(content=SAMPLE_REQUEST)], "documents": [], "analysis": "", "risks": [],
            "recommendation": "", "human_approved": False, "current_step": "starting", "mcp_tool_calls": [],
            "data_room": True, **({"shield_baseline": shield_baseline} if shield_baseline else {})}


@contextlib.contextmanager
def stand_ins(data_room_dir: str | None = None):
    """The sample's written replies in place of the model and tools, for this block only, put back afterwards."""
    async def tools(name, args, server_env=None):
        if name == "read_data_room":
            return json.dumps(serve_read(args.get("agent_pass"), args.get("document", ""), key=server_env["DATA_ROOM_PASS_KEY"]))
        return {"search_knowledge_base": json.dumps({"results": ["sample"], "count": 1}),
                "analyze_document": "Sample analysis.",
                "governance_check": "RISK LEVEL: HIGH\nSeveral HIGH findings need decisions before signing."}[name]

    import src.guardrails.guardrails as g
    original = wf.call_mcp_tool, wf.chat, g.chat, wf.data_room_shield.run_identity
    saved = {k: os.environ.get(k) for k in ("DATA_ROOM_DIR", "ROUTING_APPROVALS")}
    try:  # stand-ins for this block only, put back afterwards even if setting them up fails part way
        wf.call_mcp_tool, wf.chat = tools, scripted
        wf.data_room_shield.run_identity = lambda: SAMPLE_IDENTITY
        g.chat = lambda messages, model=None: '{"safe": true, "concerns": []}'  # the answer checker's written reply
        if data_room_dir:
            os.environ["DATA_ROOM_DIR"] = data_room_dir
        # The sample's gatekeeper approvals (fictional): counsel released the deal-critical example to two departments.
        os.environ["ROUTING_APPROVALS"] = str(ROOT / "data" / "protocol" / "sample_gatekeeper_approvals.json")
        yield
    finally:
        wf.call_mcp_tool, wf.chat, g.chat, wf.data_room_shield.run_identity = original
        for k, v in saved.items():
            if v is None:
                os.environ.pop(k, None)
            else:
                os.environ[k] = v


def run_sample(data_room_dir: str | None = None, shield_baseline: dict | None = None) -> dict:
    """The sample run. `data_room_dir` points at another data room (the post-integration sample uses a copy
    with an integration status report added); `shield_baseline` is an earlier run's fingerprints to compare with.
    Each finding's stamp says no model was called, as none was."""
    with stand_ins(data_room_dir):
        return wf.build_mcp_workflow().invoke(sample_request(shield_baseline))


def sample_answers(round_one: dict) -> str:
    """Fictional seller answers to round 1, one of each kind, as a data room's Q&A export (CSV)."""
    import csv
    import io

    def ref(words):
        return next(r["id"] for r in round_one["requests"] if words in r["question"])
    rows = [["Ref", "Answer", "Documents"],
            [ref("public generative AI platforms"), "Staff may use approved AI tools only. The acceptable use policy in "
             "the compliance folder sets this out, and public chatbots are blocked on company laptops.",
             "compliance/data_protection_register.txt"],
            [ref("proprietary code"), "To follow.", ""],
            [ref("how decisions are made"), "Decisions sit with the founders. The leadership team meets weekly and "
             "approves spend above fifty thousand pounds.", ""],
            [ref("inventory of where the company uses encryption"), "This is commercially sensitive and will not be "
             "disclosed at this stage.", ""],
            [ref("critical to keeping customers"), "Please see the data room.", ""],
            [ref("insurance programmes"), "Our cyber policy is attached.", "finance/cyber_insurance_2026.pdf"]]
    buf = io.StringIO()
    csv.writer(buf).writerows(rows)
    return buf.getvalue()


def sample_qa(status: dict, record: dict) -> dict:
    """Round 1 sent on 29 Nov 2026; the seller's fictional answers read on 6 Dec 2026 (round 2). The files are kept in
    docs/sample/qa so a reader can follow the loop."""
    present = seller_qa.room_documents(ROOT / "data" / "dataroom")  # every document in the room
    one = seller_qa.build(status, None, None, present, "2026-11-29")
    answers = sample_answers(one)
    two = seller_qa.build(status, one, seller_qa.read_answers(answers), present, "2026-12-06")
    qa_dir = OUT / "qa"
    qa_dir.mkdir(parents=True, exist_ok=True)
    (qa_dir / "request_list_round_1.csv").write_text(seller_qa.request_list_csv(one), encoding="utf-8")
    (qa_dir / "seller_answers_round_1_fictional.csv").write_text(answers, encoding="utf-8")
    (qa_dir / "request_list_round_2.csv").write_text(seller_qa.request_list_csv(two), encoding="utf-8")
    (qa_dir / "qa_ledger.json").write_text(json.dumps(two, indent=2, ensure_ascii=False), encoding="utf-8")
    return two


def main() -> None:
    record = run_sample()
    OUT.mkdir(parents=True, exist_ok=True)
    status = build_status(record, source_label="Sample findings written for the sample, not a live model run",
                          run_date="2026-12-06")
    ledger = sample_qa(status, record)
    add_qa(status, ledger)
    save_status(status, str(OUT / "status_sample.json"))
    bom, why_not = ai_bom.build(status)
    if bom is None:
        raise SystemExit(why_not)
    (OUT / "ai_bom_sample.cdx.json").write_text(ai_bom.to_json(bom), encoding="utf-8")
    write_deck(status, str(OUT / "status_deck_sample.pptx"))
    write_handover(status, record, str(OUT / "handover_sample.md"))
    print(f"Overall {status['overall']}; decisions {len(status['decisions'])}; disputes {len(status['disputes'])}; "
          f"written to {OUT}")
    # The same deal later on: the data room plus an integration status report, phase Post-integration.
    import shutil
    import tempfile
    with tempfile.TemporaryDirectory() as tmp:
        room = Path(tmp) / "dataroom"
        shutil.copytree(ROOT / "data" / "dataroom", room)
        shutil.copy(ROOT / "data" / "samples" / "post_integration" / "value" / "integration_status_report.txt",
                    room / "value" / "integration_status_report.txt")
        before = os.environ.get("DEAL_PHASE")
        os.environ["DEAL_PHASE"] = "Post-integration"  # the deal has completed: no close date is forecast
        try:
            later = run_sample(str(room), shield_baseline=record["shield"]["fingerprints"])
        finally:
            if before is None:
                os.environ.pop("DEAL_PHASE", None)
            else:
                os.environ["DEAL_PHASE"] = before
    post = OUT / "post_integration"
    post.mkdir(parents=True, exist_ok=True)
    status = build_status(later, previous=status, phase="Post-integration", run_date="2027-10-01",
                          source_label="Sample findings written for the sample, not a live model run")
    save_status(status, str(post / "status_post_integration.json"))
    write_deck(status, str(post / "status_deck_post_integration.pptx"))
    write_handover(status, later, str(post / "handover_post_integration.md"))
    print(f"Post-integration sample: value {[(r['benefit'], r['status']) for r in status['value']]}; written to {post}")


if __name__ == "__main__":
    main()
