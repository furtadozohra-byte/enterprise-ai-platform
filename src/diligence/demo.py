"""Run the deal workflow on the sample data room and print what the department agents found.

Needs a model key (by default Gemini's free tier, through the Diligence workflow in GitHub Actions).
Writes diligence_run.json: every sourced finding, every rejected one, the flags and the meter.
"""
import json
import os
import sys

from langchain_core.messages import HumanMessage

from src.diligence import ai_bom, deal_memory, improve, seller_qa
from src.llm_gateway import chat
from src.diligence.handover import write_handover
from src.diligence.status_deck import add_qa, build_status, save_status, write_deck
from src.workflows.ma_workflow_mcp import build_mcp_workflow


HELD_BACK = "[HR wording and document held back: HR clean team]"


def _is_hr(text) -> bool:
    return str(text).lower().startswith("hr") or "hr/" in str(text).lower()


def review_chat(messages: list) -> str:
    """The checking model (ANSWER_CHECK_MODEL), for work that reviews the agents' output: one model does the work and
    a different one checks it, each with its own free daily requests (run of 9 Dec 2026)."""
    return chat(messages, model=os.getenv("ANSWER_CHECK_MODEL") or None)


def same_model_flag() -> list:
    """A flag when the checking model is not set, or is the same model as the agents' (run of 9 Dec 2026)."""
    check, work = os.getenv("ANSWER_CHECK_MODEL") or "", os.getenv("LLM_MODEL") or ""
    if not check or check == work:
        return ["answer check and improvement proposals: run on the same model as the agents' work (set "
                "ANSWER_CHECK_MODEL to a different model)"]
    return []


def summary_lines(out: dict) -> list:
    """What the run log shows. The log is public on a public repo, so, as in the deck and the handover notes, HR
    wording and HR document names are held back, and the answer check shows only whether it held the answer and how
    many concerns it gave (independent check, 7 Dec 2026). From 7 Dec it also shows every other flag: the saved
    results are not always downloaded, so the log must say why a run was FLAGGED."""
    findings, rejected = out.get("findings") or [], out.get("rejected_findings") or []
    lines = [f"Sourced findings: {len(findings)}. Rejected (not sourced): {len(rejected)}. "
             f"Priority for the reviewer: {out.get('review_priority')}. Step: {out.get('current_step')}."]
    lines += [f"- [{f['severity']}] hr: {HELD_BACK}" if f.get("department") == "hr" else
              f"- [{f['severity']}] {f['department']}: {f['issue']} ({f['document']})" for f in findings]
    lines += [f"- REJECTED hr: {HELD_BACK}" if r.get("department") == "hr" else
              f"- REJECTED {r['department']}: {r['reason']}" for r in rejected]
    lines += [f"- FLAG: hr: {HELD_BACK}" if _is_hr(flag) else f"- FLAG: {str(flag)[:200]}"
              for flag in out.get("security_flags") or []]
    check = out.get("answer_check")
    if isinstance(check, dict):
        concerns = [c for c in str(check.get("concerns") or "").split("; ") if c]
        lines.append(f"- answer check: {'cleared' if check.get('safe') else f'held ({len(concerns)} concern(s), listed for the reviewer)'} "
                     f"(model: {check.get('model')})")
    lines += [f"- meter {d}: {m['seconds']}s, {m['model_calls']} model call, about {m['estimated_tokens']} tokens (estimate)"
              for d, m in (out.get("diligence_meter") or {}).items()]
    return lines


def main() -> int:
    # checklist items a person approved from earlier proposals, if a file is given (never from the data room)
    additions, problems = (improve.load_approved("approved_checklist.yaml") if os.path.exists("approved_checklist.yaml")
                           else ({}, []))
    out = build_mcp_workflow().invoke({
        "messages": [HumanMessage(content="Review the Kestrel Bay Analytics data room for the buyer")],
        "documents": [], "analysis": "", "risks": [], "recommendation": "", "human_approved": False,
        "current_step": "starting", "mcp_tool_calls": [], "data_room": True,
        "checklist_additions": additions, "checklist_problems": problems})
    record = {k: out.get(k) for k in ("findings", "rejected_findings", "security_flags", "diligence_meter",
                                      "review_priority", "current_step", "mcp_tool_calls", "documents_read", "routes", "checklist_additions",
                                      "change", "value", "routing",
                                      "answer_check")}
    with open("diligence_run.json", "w", encoding="utf-8") as f:
        json.dump(record, f, indent=2, ensure_ascii=False)
    previous = None
    if os.path.exists("previous_status.json"):  # last week's saved status, if one is given: "what changed" compares with it
        with open("previous_status.json", encoding="utf-8") as f:
            previous = json.load(f)
    # the reviewer's decisions from earlier runs, if a file is given (never from the data room): applied by code
    decisions = deal_memory.load("reviewer_decisions.yaml") if os.path.exists("reviewer_decisions.yaml") else ([], [])
    status = build_status(out, previous=previous, source_label="Live run on Gemini's free tier",
                          phase=os.environ.get("DEAL_PHASE", "Due diligence"),  # one of status_deck.PHASES
                          decisions=decisions)
    prints = ((out.get("shield") or {}).get("fingerprints") or {}) if isinstance(out.get("shield"), dict) else {}
    applied = deal_memory.apply(out.get("findings") or [], decisions[0], prints)
    with open("decisions_for_review.yaml", "w", encoding="utf-8") as f:  # for the reviewer to fill in for next run
        f.write(deal_memory.template(applied["findings"] + applied["closed"], prints,
                                     deal_memory.carry_forward(applied["unmatched"])))
    # questions and answers with the seller: last run's ledger and the seller's Q&A export, if given (never from
    # the data room); code reads them, never a model
    ledger_prev = None
    if os.path.exists("qa_ledger.json"):
        try:
            with open("qa_ledger.json", encoding="utf-8") as f:
                ledger_prev = json.load(f)
        except (OSError, ValueError):
            ledger_prev = {"requests": "unreadable"}
    present = seller_qa.room_documents()  # every document in the room, not only those an agent read
    ledger = seller_qa.build(status, ledger_prev, seller_qa.load_answers("qa_answers.csv"), present,
                             status.get("date") or "")
    add_qa(status, ledger)
    with open("qa_ledger.json", "w", encoding="utf-8") as f:
        json.dump(ledger, f, indent=2, ensure_ascii=False)
    with open("request_list.csv", "w", encoding="utf-8", newline="") as f:
        f.write(seller_qa.request_list_csv(ledger))
    # the inherited AI estate as a CycloneDX AI-BOM, for the buyer's own tools; none if the estate was not checked
    # or its record is damaged, and the reason is kept on the status record as well as printed
    bom, why_not = ai_bom.build(status)
    if os.path.exists("ai_bom.cdx.json"):
        os.remove("ai_bom.cdx.json")  # never leave an earlier run's bill beside this run's results
    if bom is None:
        status["ai_bom"] = why_not
        out["security_flags"] = list(out.get("security_flags") or []) + [why_not]
    else:
        status["ai_bom"] = "written: ai_bom.cdx.json"
        with open("ai_bom.cdx.json", "w", encoding="utf-8") as f:
            f.write(ai_bom.to_json(bom))
    save_status(status, "status.json")
    write_deck(status, "status_deck.pptx")  # the IMO weekly status deck for this run
    write_handover(status, record, "handover.md")  # one handover note per workstream, for the person taking over
    # the agents' proposals to improve their own checklists: one model call; nothing changes until a person approves
    if os.environ.get("PROPOSE_IMPROVEMENTS", "yes").strip().lower() != "no":
        try:
            proposed = improve.propose(out, review_chat)
        except Exception as e:  # the run's results stand without proposals
            proposed = {"proposals": [], "flags": [f"improvement proposals failed ({type(e).__name__}): none this run"]}
        with open("proposals_for_review.yaml", "w", encoding="utf-8") as f:
            f.write(improve.template(proposed["proposals"]))
        out["security_flags"] = list(out.get("security_flags") or []) + proposed["flags"]
        print(f"Checklist improvements proposed for a person to approve: {len(proposed['proposals'])}")
    out["security_flags"] = list(out.get("security_flags") or []) + same_model_flag()
    for line in summary_lines(out):
        print(line)
    return 0 if out.get("current_step") == "awaiting_human_approval" else 1


if __name__ == "__main__":
    sys.exit(main())
