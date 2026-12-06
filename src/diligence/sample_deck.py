"""Build the sample IMO status deck for the made-up Kestrel Bay deal, with no model and no network.

The department agents' replies here are written for the sample (every quote is copied from the sample data
room), and the run goes through the real workflow: the source check, routing, the response round, the
traffic light and the sign-off step. The deck says on every slide that its findings are sample findings.

    python3 -m src.diligence.sample_deck        # writes docs/sample/ (deck, status JSON)
"""
import json
import os
from pathlib import Path

os.environ.setdefault("PLATFORM_NO_DOTENV", "1")  # before the workflow loads its settings: no .env keys, no network

from langchain_core.messages import HumanMessage  # noqa: E402

import src.workflows.ma_workflow_mcp as wf  # noqa: E402
from src.diligence.identity import serve_read
from src.diligence.status_deck import build_status, save_status, write_deck

OUT = Path(__file__).resolve().parents[2] / "docs" / "sample"


def f(issue, severity, document, quote, why, also=(), needed_by=None):
    item = {"issue": issue, "severity": severity, "document": document, "quote": quote, "why_it_matters": why,
            "also_relevant_to": list(also)}
    if needed_by:
        item["needed_by"] = needed_by
    return item


FINDINGS = {
    "legal": [
        f("Largest customer can terminate on a change of control", "HIGH", "legal/customer_agreement_brightwell.txt",
          "Either party may terminate this Agreement on 30 days' written notice if the other party undergoes a Change of Control.",
          "Brightwell could leave after completion.", ["finance", "commercial"], "before signing"),
        f("Core forecasting engine may not belong to the company", "HIGH", "legal/ip_assignment_founders.txt",
          "Nothing in this deed assigns rights in software created before 1 March 2022",
          "The engine was first written in 2021, before the assignment date.", (), "before signing"),
        f("Exclusivity limits growth with other UK grocers", "MEDIUM", "legal/customer_agreement_brightwell.txt",
          "The Supplier shall not provide analytics services to any other grocery retailer in the United Kingdom",
          "Restricts the buyer's plans in the same market.", (), "before completion"),
    ],
    "finance": [
        f("Loan must be repaid in full on completion", "HIGH", "finance/loan_facility.txt",
          "The Facility, with all accrued interest, becomes immediately due and repayable if a Change of Control occurs.",
          "The facility (£2.5m) and interest fall due at completion, with a 2% fee if repaid before 31 March 2027.",
          (), "before completion"),
        f("Revenue depends heavily on one customer", "MEDIUM", "finance/management_accounts_fy2026.txt",
          "Largest customer: Brightwell Retail plc, 38% of revenue.", "Losing one customer would cut revenue by over a third.",
          ["legal"], "before signing"),
        f("Profit includes £0.4m of one-off costs added back", "LOW", "finance/management_accounts_fy2026.txt",
          "EBITDA: £1.2m, after adding back £0.4m of one-off costs", "Underlying profit may be lower.", (), "before signing"),
        f("Revenue grew strongly year on year", "GOOD", "finance/management_accounts_fy2026.txt",
          "Revenue for the year: £8.4m (2025: £6.1m).", "Growth of about 38% in a year."),
    ],
    "commercial": [
        f("Customers renew: 19 of 23 contracts renewed in 2026, none lost", "GOOD", "commercial/customer_contracts_summary.txt",
          "Nineteen of the 23 customer contracts renewed in 2026, and none was lost.", "A loyal customer base."),
        f("Service credits can cut fees by 20% on three contracts", "LOW", "commercial/customer_contracts_summary.txt",
          "Three customer contracts allow the customer to reduce fees by 20% if service levels are missed",
          "A small revenue risk if service slips during integration.", (), "first 100 days"),
        f("The platform depends on one cloud provider's standard terms", "MEDIUM", "commercial/supplier_terms.txt",
          "The forecasting engine runs on a single cloud provider under a standard online agreement",
          "Terms can change on 30 days' notice; no negotiated protection.", ["it"], "before Day 1"),
    ],
    "tax": [
        f("Tax filings are up to date with no open enquiries", "GOOD", "tax/hmrc_correspondence.txt",
          "No open enquiries from HMRC at the date of this log.", "No known disputes with HMRC."),
        f("R&D relief claim was not reviewed by an adviser", "LOW", "tax/tax_computations_summary.txt",
          "The R&D claim was prepared by the finance team without an external adviser's review.",
          "£210,000 of relief could be challenged later.", ["finance"], "before completion"),
    ],
    "compliance": [
        f("Customer reports are stored in the US without a transfer assessment", "MEDIUM", "compliance/data_protection_register.txt",
          "Customer reports are stored in the United States without a recorded transfer assessment.",
          "A data protection gap for 2.1 million shoppers' data.", ["it", "legal"], "before completion"),
        f("No data protection impact assessment for the chatbot", "MEDIUM", "compliance/data_protection_register.txt",
          "No data protection impact assessment has been recorded for the support chatbot.",
          "An AI system talking to customers without a recorded assessment.", ["it"], "first 100 days"),
        f("Anti-bribery policy and training in place", "GOOD", "compliance/anti_bribery_policy.txt",
          "An anti-bribery policy was adopted in 2024, and all staff completed training in 2026.", "A sound basis to build on."),
    ],
    "hr": [
        f("Key engineers have no restrictive covenants", "MEDIUM", "hr/employee_terms_summary.txt",
          "None of the four senior engineers has a non-compete or non-solicitation clause in their contract.",
          "They could leave for a competitor straight after the sale.", (), "before signing"),
        f("Retention bonuses fall due on the sale", "LOW", "hr/retention_bonus_letters.txt",
          "Six employees will receive a bonus totalling £180,000, payable within 30 days of completion",
          "Cash needed at completion.", ["finance"], "before completion"),
        f("Pay of the head of engineering", "LOW", "hr/employee_terms_summary.txt",
          "Annual salary of the head of engineering, Dana Okafor: £128,000.", "Key person cost.", (), "first 100 days"),
    ],
    "it": [
        f("Administrator accounts lack multi-factor authentication", "HIGH", "it/systems_inventory.txt",
          "Administrator accounts for the cloud platform do not require multi-factor authentication.",
          "An easy route for attackers into customer data.", (), "before Day 1"),
        f("Two high-severity security findings are still open", "HIGH", "it/security_review_2026.txt",
          "Two high-severity findings remain open: an exposed storage bucket containing customer reports, and shared administrator passwords.",
          "Known weaknesses the buyer would inherit.", (), "before Day 1"),
        f("No inventory of encryption and no post-quantum plan", "MEDIUM", "it/encryption_summary.txt",
          "There is no inventory of where encryption keys and algorithms are used across the company's systems.",
          "RSA-2048 key exchange will need replacing; without an inventory the buyer cannot plan it.", (), "first 100 days"),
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


def scripted(messages):
    prompt = messages[0]["content"]
    for dept in FINDINGS:
        if f"You are the {dept} due diligence agent" in prompt:
            if "Other departments flagged these findings" in prompt:
                return json.dumps(RESPONSES.get(dept, []))
            return json.dumps(FINDINGS[dept])
    return "[]"


def run_sample() -> dict:
    async def tools(name, args, server_env=None):
        if name == "read_data_room":
            return json.dumps(serve_read(args.get("agent_pass"), args.get("document", ""), key=server_env["DATA_ROOM_PASS_KEY"]))
        return {"search_knowledge_base": json.dumps({"results": ["sample"], "count": 1}),
                "analyze_document": "Sample analysis.",
                "governance_check": "RISK LEVEL: HIGH\nSeveral HIGH findings need decisions before signing."}[name]

    original = wf.call_mcp_tool, wf.chat
    wf.call_mcp_tool, wf.chat = tools, scripted  # stand-ins for this run only, put back afterwards
    try:
        return wf.build_mcp_workflow().invoke({
            "messages": [HumanMessage(content="Weekly status: Kestrel Bay Analytics data room")], "documents": [],
            "analysis": "", "risks": [], "recommendation": "", "human_approved": False, "current_step": "starting",
            "mcp_tool_calls": [], "data_room": True})
    finally:
        wf.call_mcp_tool, wf.chat = original


def main() -> None:
    record = run_sample()
    OUT.mkdir(parents=True, exist_ok=True)
    status = build_status(record, source_label="Sample findings written for the sample, not a live model run",
                          run_date="2026-12-06")
    save_status(status, str(OUT / "status_sample.json"))
    write_deck(status, str(OUT / "status_deck_sample.pptx"))
    print(f"Overall {status['overall']}; decisions {len(status['decisions'])}; disputes {len(status['disputes'])}; "
          f"written to {OUT}")


if __name__ == "__main__":
    main()
