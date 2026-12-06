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


def f(issue, severity, document, quote, why, also=()):
    return {"issue": issue, "severity": severity, "document": document, "quote": quote, "why_it_matters": why,
            "also_relevant_to": list(also)}


FINDINGS = {
    "legal": [
        f("Largest customer can terminate on a change of control", "HIGH", "legal/customer_agreement_brightwell.txt",
          "Either party may terminate this Agreement on 30 days' written notice if the other party undergoes a Change of Control.",
          "Brightwell could leave after completion.", ["finance"]),
        f("Core forecasting engine may not belong to the company", "HIGH", "legal/ip_assignment_founders.txt",
          "Nothing in this deed assigns rights in software created before 1 March 2022",
          "The engine was first written in 2021, before the assignment date."),
        f("Exclusivity limits growth with other UK grocers", "MEDIUM", "legal/customer_agreement_brightwell.txt",
          "The Supplier shall not provide analytics services to any other grocery retailer in the United Kingdom",
          "Restricts the buyer's plans in the same market."),
    ],
    "finance": [
        f("Loan must be repaid in full on completion", "HIGH", "finance/loan_facility.txt",
          "The Facility, with all accrued interest, becomes immediately due and repayable if a Change of Control occurs.",
          "The facility (£2.5m) and interest fall due at completion, with a 2% fee if repaid before 31 March 2027."),
        f("Revenue depends heavily on one customer", "MEDIUM", "finance/management_accounts_fy2026.txt",
          "Largest customer: Brightwell Retail plc, 38% of revenue.", "Losing one customer would cut revenue by over a third.",
          ["legal"]),
        f("Profit includes £0.4m of one-off costs added back", "LOW", "finance/management_accounts_fy2026.txt",
          "EBITDA: £1.2m, after adding back £0.4m of one-off costs", "Underlying profit may be lower."),
    ],
    "hr": [
        f("Key engineers have no restrictive covenants", "MEDIUM", "hr/employee_terms_summary.txt",
          "None of the four senior engineers has a non-compete or non-solicitation clause in their contract.",
          "They could leave for a competitor straight after the sale."),
        f("Retention bonuses fall due on the sale", "LOW", "hr/retention_bonus_letters.txt",
          "Six employees will receive a bonus totalling £180,000, payable within 30 days of completion",
          "Cash needed at completion.", ["finance"]),
        f("Pay of the head of engineering", "LOW", "hr/employee_terms_summary.txt",
          "Annual salary of the head of engineering, Dana Okafor: £128,000.", "Key person cost."),
    ],
    "it": [
        f("Administrator accounts lack multi-factor authentication", "HIGH", "it/systems_inventory.txt",
          "Administrator accounts for the cloud platform do not require multi-factor authentication.",
          "An easy route for attackers into customer data."),
        f("Two high-severity security findings are still open", "HIGH", "it/security_review_2026.txt",
          "Two high-severity findings remain open: an exposed storage bucket containing customer reports, and shared administrator passwords.",
          "Known weaknesses the buyer would inherit."),
        f("Customer chatbot replies with no human review", "MEDIUM", "it/systems_inventory.txt",
          "The support chatbot answers customers directly, with no human review of its replies.",
          "Customer harm and complaints risk.", ["legal"]),
    ],
}
RESPONSES = {
    "legal": [{"id": "FINANCE-2", "response": "challenge",
               "comment": "Should be HIGH: that customer can terminate on a change of control.",
               "document": "legal/customer_agreement_brightwell.txt",
               "quote": "Either party may terminate this Agreement on 30 days' written notice if the other party undergoes a Change of Control."},
              {"id": "IT-3", "response": "agree", "comment": "Customer-facing replies with no review need a contract and consumer-law check."}],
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
