"""Run the deal workflow on the sample data room and print what the department agents found.

Needs a model key (by default Gemini's free tier, through the Diligence workflow in GitHub Actions).
Writes diligence_run.json: every sourced finding, every rejected one, the flags and the meter.
"""
import json
import os
import sys

from langchain_core.messages import HumanMessage

from src.diligence.handover import write_handover
from src.diligence.status_deck import build_status, save_status, write_deck
from src.workflows.ma_workflow_mcp import build_mcp_workflow


def main() -> int:
    out = build_mcp_workflow().invoke({
        "messages": [HumanMessage(content="Review the Kestrel Bay Analytics data room for the buyer")],
        "documents": [], "analysis": "", "risks": [], "recommendation": "", "human_approved": False,
        "current_step": "starting", "mcp_tool_calls": [], "data_room": True})
    record = {k: out.get(k) for k in ("findings", "rejected_findings", "security_flags", "diligence_meter",
                                      "review_priority", "current_step", "mcp_tool_calls", "documents_read", "change", "value", "routing",
                                      "answer_check")}
    with open("diligence_run.json", "w", encoding="utf-8") as f:
        json.dump(record, f, indent=2, ensure_ascii=False)
    previous = None
    if os.path.exists("previous_status.json"):  # last week's saved status, if one is given: "what changed" compares with it
        with open("previous_status.json", encoding="utf-8") as f:
            previous = json.load(f)
    status = build_status(out, previous=previous, source_label="Live run on Gemini's free tier",
                          phase=os.environ.get("DEAL_PHASE", "Due diligence"))  # one of status_deck.PHASES
    save_status(status, "status.json")
    write_deck(status, "status_deck.pptx")  # the IMO weekly status deck for this run
    write_handover(status, record, "handover.md")  # one handover note per workstream, for the person taking over
    findings, rejected = out.get("findings", []), out.get("rejected_findings", [])
    print(f"Sourced findings: {len(findings)}. Rejected (not sourced): {len(rejected)}. "
          f"Priority for the reviewer: {out.get('review_priority')}. Step: {out.get('current_step')}.")
    for f in findings:
        print(f"- [{f['severity']}] {f['department']}: {f['issue']} ({f['document']})")
    for r in rejected:
        print(f"- REJECTED {r['department']}: {r['reason']}")
    for d, m in (out.get("diligence_meter") or {}).items():
        print(f"- meter {d}: {m['seconds']}s, {m['model_calls']} model call, about {m['estimated_tokens']} tokens (estimate)")
    return 0 if out.get("current_step") == "awaiting_human_approval" else 1


if __name__ == "__main__":
    sys.exit(main())
