from langgraph.graph import StateGraph, END
from langchain_core.messages import HumanMessage, AIMessage
from typing import TypedDict, List, Annotated, NotRequired
import operator
import re
from datetime import datetime, timezone
import time
import asyncio
import json
import os
import sys
from pathlib import Path
from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client
from src.llm_gateway import chat
from src.rag.pipeline import retrieve
from src.guardrails.guardrails import (APPROVAL_NOTICE, apply_jurisdiction_guardrails, check_input_safety,
                                      check_output_safety, clean_text, scan_documents)
from src.observability.langfuse_tracer import langfuse, trace_agent
from src.diligence import improve
from src.diligence import ai_estate
from src.diligence import deal_map, deal_types, filings, patching, quantum
from src.diligence.route import route_mode, run_routed
from src.diligence.dataroom import unread_items
from src.diligence.agents import (CHECKLISTS, _scan_one, agent_text_flags, apply_responses, behaviour_check, finding_ids,
                                  run_department, run_review, switched_off)
from src.diligence import shield as data_room_shield
from src.diligence.routing import plan_routes
from src.mcp_server.manifest import ToolManifestMismatch, check as check_tools
from src.diligence.change import run_change
from src.diligence.value import run_value, value_rows
from src.diligence.dataroom import DEPARTMENTS, AccessRefused, list_documents, read_document
from src.diligence.identity import issue_pass, new_key

class WorkflowState(TypedDict):
    messages: Annotated[List, operator.add]
    documents: List[str]
    analysis: str
    risks: List[str]
    recommendation: str
    human_approved: bool
    current_step: str
    mcp_tool_calls: Annotated[List[str], operator.add]  # every call is kept for the audit trail
    jurisdiction: NotRequired[str]  # UK (default), EU or US: which rules the compliance note lists
    security_flags: NotRequired[Annotated[List[str], operator.add]]  # any flag marks the run FLAGGED for the reviewer
    review_priority: NotRequired[str]  # BLOCKED, FLAGGED or ROUTINE: how the person reviewing should treat it
    data_room: NotRequired[bool]  # True: the department agents review the data room (DATA_ROOM_DIR)
    findings: NotRequired[List[dict]]  # sourced findings only: each names a document and quotes it
    documents_read: NotRequired[dict]  # department -> the documents its agent read, for the handover note
    input_blocked: NotRequired[bool]  # set once by the input gate and never cleared: a blocked request stays blocked
    signoff_refused: NotRequired[bool]  # the last sign-off given was not in a person's form: the run waits again
    signoff: NotRequired[dict | None]  # a person's sign-off, accepted only after the run has paused (durable.py)
    checklist_additions: NotRequired[dict]  # department -> items a person approved from the agents' proposals
    checklist_problems: NotRequired[list]  # entries of the approved checklist file that were left out, and why
    routes: NotRequired[dict]  # department -> how its agent chose its documents (ROUTE_MODE=agent), its budget and stops
    change: NotRequired[dict]  # the change agent's sourced readiness ratings and milestone dates
    value: NotRequired[dict]  # the value agent's sourced value targets and status updates
    ai_estate: NotRequired[dict]  # every AI system the buyer would inherit, joined across departments (code, not AI)
    quantum: NotRequired[dict]  # where the target's encryption must change, and by when (code, not AI)
    patching: NotRequired[dict]  # open or late security work, software out of support, CVE numbers (code, not AI)
    deal_map: NotRequired[dict]  # where the target's personal data goes across borders, and the rule for each route
    filings: NotRequired[dict]  # deal-stopping checks: screening, merger control, staff consultation per country
    deal_type: NotRequired[dict]  # build D: deal type, integration approach, TSA exits and the forecasts (code)
    routing: NotRequired[dict]  # need-to-know routing: the audit log and the routes held for the gatekeeper
    rejected_findings: NotRequired[List[dict]]  # findings that failed the source check, kept for the reviewer
    diligence_meter: NotRequired[dict]  # time, model calls and estimated tokens, per department agent
    responses: NotRequired[List[dict]]  # other departments' agree / challenge / add on routed findings
    traffic_light: NotRequired[str]  # RED, AMBER or GREEN: what the reviewer sees first
    answer_check: NotRequired[dict]  # the answer checker's result: safe, concerns, and which model checked
    shield_baseline: NotRequired[dict]  # document -> SHA-256 from an earlier run, given by the caller to compare against
    shield: NotRequired[dict]  # this run's fingerprints, documents changed, added or removed since, and those withheld

MAX_UNREAD_FLAGS = 20


def unread_flags(names: list) -> list:
    """One flag for each data-room file no agent reads, up to MAX_UNREAD_FLAGS, then a count of the rest."""
    flags = [f"{data_room_shield.shown_name(n)} is in the data room but no agent reads it (it is not directly inside "
             "one of the areas): a person opens it and files it where it belongs" for n in names[:MAX_UNREAD_FLAGS]]
    if len(names) > MAX_UNREAD_FLAGS:
        flags.append(f"{len(names) - MAX_UNREAD_FLAGS} more files no agent reads: a person lists them")
    return flags


def _tool_flags(error: Exception) -> list:
    """A tool refused because its definition changed is a security flag, not a quiet fallback."""
    return [f"supply chain: {error}"] if isinstance(error, ToolManifestMismatch) else []


async def call_mcp_tool(tool_name: str, arguments: dict, server_env: dict | None = None) -> str:
    """Call a tool via the MCP protocol. A tool error raises, so the caller falls back
    and the audit trail shows the fallback; an error message is never used as a result."""
    server_params = StdioServerParameters(
        command=sys.executable,  # the same Python and packages as the workflow
        args=["src/mcp_server/server.py"],
        env={**os.environ, **(server_env or {})},  # same model setting and keys; plus, for data room reads, the role
    )
    async with stdio_client(server_params) as (read, write):
        async with ClientSession(read, write) as session:
            await session.initialize()
            # Supply chain pin (OWASP ASI04): the server's tools must be the ones approved in tool_manifest.json.
            problems = check_tools((await session.list_tools()).tools)
            if problems:
                raise ToolManifestMismatch("MCP tool definitions do not match the approved manifest ("
                                           + "; ".join(problems) + "): the tool was not used")
            result = await session.call_tool(tool_name, arguments)
    text = result.content[0].text if result.content else ""
    if result.is_error:  # raised outside the session, so callers see a plain error
        raise RuntimeError(f"MCP tool {tool_name} failed: {text[:200]}")
    return text

@trace_agent("input_safety")
def input_safety_node(state: WorkflowState) -> WorkflowState:
    """Guardrail before any agent runs: a blocked request goes straight to a person."""
    query = state["messages"][-1].content if state["messages"] else ""
    check = check_input_safety(query)
    if check["action"] == "REVIEW":  # runs, but can only end with a person
        return {"current_step": "input_cleared", "input_blocked": False,
                "security_flags": [f"request: {f}" for f in check["flags"]]}
    if check["safe"]:
        return {"current_step": "input_cleared", "input_blocked": False}
    return {
        "current_step": "input_blocked",
        "input_blocked": True,
        "recommendation": f"BLOCKED by input safety: {check['reason']}",
        "messages": [AIMessage(content=f"Input blocked: {check['reason']}")],
    }


def input_gate(state: WorkflowState) -> str:
    return "blocked" if state["current_step"] == "input_blocked" else "cleared"


@trace_agent("retrieval_agent")
def retrieval_via_mcp(state: WorkflowState) -> WorkflowState:
    """Agent 1: Retrieve docs via MCP tool call."""
    print("🔍 Document Retrieval Agent (via MCP)...")
    query = state["messages"][-1].content if state["messages"] else "M&A due diligence"
    
    try:
        result = asyncio.run(call_mcp_tool("search_knowledge_base", {"query": query}))
        data = json.loads(result)
        docs = data.get("results", [])
        tool_call_log = f"MCP::search_knowledge_base({query})"
    except Exception as e:
        docs = retrieve(query)
        tool_call_log = f"MCP::fallback_direct({query})"
        tool_problem = _tool_flags(e)
    else:
        tool_problem = []

    docs, flags = scan_documents(docs)  # checked before any agent reads them
    flags = tool_problem + flags
    return {
        "documents": docs,
        "current_step": "retrieval_complete",
        "mcp_tool_calls": [tool_call_log],
        "security_flags": flags,
        "messages": [AIMessage(content=f"Retrieved {len(docs)} docs via MCP")]
    }

@trace_agent("analysis_agent")
def analysis_via_mcp(state: WorkflowState) -> WorkflowState:
    """Agent 2: Analyse via MCP tool call."""
    print("📊 Analysis Agent (via MCP)...")
    docs_text = "\n".join(state["documents"]) if state["documents"] else "No documents"
    
    try:
        result = asyncio.run(call_mcp_tool("analyze_document", {
            "content": docs_text,
            "focus": "M&A risks and opportunities"
        }))
        analysis = result
        tool_call_log = "MCP::analyze_document"
    except Exception as e:
        analysis_flags = _tool_flags(e)
        try:
            analysis = chat([{"role": "user", "content": f"Analyse for M&A:\n{docs_text}"}]) or ""
            tool_call_log = "MCP::fallback_direct_analysis"
            if analysis_flags:
                return {"analysis": analysis, "current_step": "analysis_complete", "mcp_tool_calls": [tool_call_log],
                        "security_flags": analysis_flags,
                        "messages": [AIMessage(content="Analysis complete via MCP")]}
        except Exception as model_error:  # e.g. a free tier's daily limit: the run carries on, marked for a person
            analysis = f"Analysis not available: the model could not be reached ({type(model_error).__name__})."
            tool_call_log = "MCP::fallback_direct_analysis(model unavailable)"
            return {"analysis": analysis, "current_step": "analysis_complete", "mcp_tool_calls": [tool_call_log],
                    "security_flags": analysis_flags + [f"analysis: the model could not be reached ({type(model_error).__name__}); "
                                                        "the analysis step is missing, not clean"],
                    "messages": [AIMessage(content="Analysis not available: model unreachable")]}
    
    return {
        "analysis": analysis,
        "current_step": "analysis_complete",
        "mcp_tool_calls": [tool_call_log],
        "messages": [AIMessage(content="Analysis complete via MCP")]
    }

def _department_documents(department: str, calls: list, flags: list, key: str | None = None,
                          details: dict | None = None) -> dict:
    """The department's own clean-team documents, read over MCP with a signed pass naming the agent. The
    server checks the pass with this run's key and reads only that agent's area. The audit trail records
    who the server verified and every document the agent received. The model never sees the pass."""
    key = key or new_key()
    try:
        data = json.loads(asyncio.run(call_mcp_tool(
            "read_data_room", {"agent_pass": issue_pass(department, key)}, server_env={"DATA_ROOM_PASS_KEY": key})))
        route = "MCP::read_data_room"
        # The server must say it verified the agent we asked for, and every document must be in its area.
        if data.get("documents") is not None and (
                data.get("role") != department or data.get("verified_as") != f"{department}_agent"
                or not isinstance(data["documents"], dict)
                or any(not str(n).startswith(f"{department}/") for n in data["documents"])):
            data = {"refused": f"server reply not verified for the {department} agent; its documents were not used"}
    except Exception as tool_error:
        flags += _tool_flags(tool_error)
        # Independent check, 7 Dec 2026: this fallback reads without a pass, so it is flagged, never silent.
        flags.append(f"the {department} agent's documents were read without a pass: the data-room server could not "
                     f"be reached ({type(tool_error).__name__}); the area fence held, the identity check did not run")
        data, route = {"documents": {}, "sha256": {}, "hidden": {}, "unreadable": {}, "ocr": {}, "notes": {}}, "MCP::fallback_direct_data_room"
        for name in list_documents(department):
            try:
                found = {}
                data["documents"][name] = read_document(department, name, details=found)
                data["sha256"][name] = found["sha256"]
                if found["hidden"]:
                    data["hidden"][name] = found["hidden"]
                if found["unreadable"]:
                    data["unreadable"][name] = found["unreadable"]
                if found.get("ocr"):
                    data["ocr"][name] = found["ocr"]
                if found.get("notes"):
                    data["notes"][name] = found["notes"]
            except AccessRefused as e:
                data["refused"] = str(e)
    if data.get("refused"):
        flags.append(f"access refused for the {department} agent: {data['refused']}")
    docs = data.get("documents") if isinstance(data.get("documents"), dict) else {}
    if details is not None:  # the shield's evidence, kept only for documents this agent actually received
        for part in ("sha256", "hidden", "unreadable", "ocr", "notes"):
            value = data.get(part) if isinstance(data.get(part), dict) else {}
            details[part] = {n: v for n, v in value.items() if n in docs}
    verified = f"verified {data['verified_as']}; " if data.get("verified_as") else ""
    calls.append(f"{route}({department}: {verified}{', '.join(docs) or 'no documents'})")
    return docs


@trace_agent("department_diligence")
def department_diligence_node(state: WorkflowState) -> WorkflowState:
    """The seven department agents (legal, finance, commercial, tax, compliance and privacy, HR, technology), then
    the change agent and the value agent. Each reads only its own area of the data room,
    never sees another agent's work, and keeps only findings that quote the document they came from."""
    print("🗂️  Department diligence agents (legal, finance, commercial, tax, compliance, HR, technology), change and value...")
    calls, flags, findings, rejected, meter, docs_by_dept, routes = [], [], [], [], {}, {}, {}
    key = new_key()  # this run's signing key: in memory only, given to each data room server as it starts
    unavailable = []
    # The shield: every document fingerprinted, compared with the caller's baseline, and any that tries to
    # instruct the AI withheld from the agent. Each finding is stamped with where it came from.
    baseline, baseline_flags = data_room_shield.usable_baseline(state.get("shield_baseline"))
    flags += baseline_flags
    prints, withheld, areas_read, hidden_text, read_by_ocr = {}, {}, set(), {}, {}
    model, code = data_room_shield.run_identity()
    # checklist items a person approved from the agents' own proposals: checked again here, as given by the caller
    additions, recheck_flags = improve.recheck(state.get("checklist_additions") or {})
    flags += recheck_flags
    # anything in the data room that no agent's area covers (an unknown folder, a sub-folder, the top of the room)
    flags += unread_flags(unread_items())
    flags += [f"approved checklist file: left out {p}" for p in state.get("checklist_problems") or []
              if isinstance(p, str)]

    def shielded(area):
        before = len(flags)
        details = {}
        documents = _department_documents(area, calls, flags, key, details=details)
        if any(f.startswith(f"access refused for the {area} agent") for f in flags[before:]):
            # independent check, 7 Dec 2026: a refused area must not make its documents look removed by the seller
            if any(n.startswith(f"{area}/") for n in baseline):
                flags.append(f"the shield could not compare the {area} area with the baseline: its documents were not received")
        else:
            areas_read.add(area)
        kept, shield_flags = data_room_shield.guard(area, documents, baseline, prints, withheld, _scan_one,
                                                    details=details, hidden=hidden_text, ocr=read_by_ocr)
        flags.extend(shield_flags)
        held_back = [data_room_shield.shown_name(n) for n in documents if n not in kept]
        if held_back:  # the audit trail says the agent did not receive what the shield withheld
            calls[-1] += f" (withheld by the shield: {', '.join(held_back)})"
        return kept

    def changed():
        return {n for n in prints if n in baseline and baseline[n] != prints[n]}

    def ask(messages):
        """The model, or an empty reply if it cannot be reached (e.g. a free tier's daily limit). An empty
        reply is already flagged and never read as "no issues"; the reason is flagged here too."""
        try:
            return chat(messages)
        except Exception as model_error:
            unavailable.append(type(model_error).__name__)
            return ""

    off, quarantined = switched_off(), set()
    # an agent whose reply cannot be read is asked once more, at most this many times a run, so a bad day cannot
    # spend the free tier's daily requests before the later steps run (independent check, 10 Dec 2026)
    try:
        retries_left = max(0, int(os.getenv("MAX_AGENT_RETRIES", "2")))
    except ValueError:
        retries_left = 2
    for department in DEPARTMENTS:
        if department in off:  # the kill switch: a person has switched this agent off for the run
            flags.append(f"the {department} agent was switched off by a person for this run: its workstream is not covered")
            docs_by_dept[department] = {}
            meter[department] = {"seconds": 0, "model_calls": 0, "estimated_tokens": 0}
            continue
        documents = shielded(department)
        added = tuple(improve.checklist(department, additions)[len(CHECKLISTS[department]):])
        result = (run_routed(department, documents, ask, added=added) if route_mode() == "agent"  # it picks its documents
                  else run_department(department, documents, ask, added, retry=retries_left > 0))
        if route_mode() != "agent" and result["meter"]["model_calls"] > 1:
            retries_left -= 1
        for f in result["findings"]:
            f["provenance"] = data_room_shield.stamp(f, prints, changed(), model, code)
        out_of_pattern = behaviour_check(department, result)
        if out_of_pattern:  # quarantine: shown for a person to check, never passed to or from other departments
            quarantined.add(department)
            for f in result["findings"]:
                f["quarantined"] = True
            flags.append(f"the {department} agent is out of pattern ({'; '.join(out_of_pattern)}): its findings are "
                         "quarantined, shown for a person to check and not passed to other departments")
        docs_by_dept[department] = result["documents"]  # the cleaned text, for the response round
        findings += result["findings"]
        rejected += result["rejected"]
        flags += result["flags"]
        meter[department] = result["meter"]
        routes[department] = result.get("route", {"mode": "fixed"})
        langfuse.create_event(name=f"{department}_agent", metadata={
            "agent": f"{department}_agent", "documents_read": sorted(result["documents"]), "findings": len(result["findings"]),
            "rejected": len(result["rejected"]), **result["meter"]})
    flags += agent_text_flags(findings)
    # Need-to-know routing: the routing agent proposes who else should see each finding and why; counsel's
    # protocol, enforced in code, decides; deal-critical and out-of-protocol routes wait for the gatekeeper.
    # Then one round: each department that receives a finding (never the document) may agree, challenge or add.
    finding_ids(findings)
    routing = plan_routes(findings, ask, closed=off | quarantined)
    flags += routing.pop("flags")
    meter["routing"] = routing.pop("meter")
    langfuse.create_event(name="routing_agent", metadata={
        "agent": "routing_agent", "sent": sum(e["decision"] == "sent" for e in routing["log"]),
        "held": len(routing["held"]), "refused": sum(e["decision"] == "refused" for e in routing["log"]), **meter["routing"]})
    responses = []
    for department, routed in routing.pop("routed").items():
        review = run_review(department, docs_by_dept[department], routed, ask)
        responses += review["responses"]
        rejected += review["rejected"]
        flags += review["flags"]
        for k in ("model_calls", "estimated_tokens", "seconds"):
            meter[department][k] = round(meter[department][k] + review[k], 2)
    apply_responses(findings, responses)
    # The change agent: its own clean-team area (staff survey in aggregate, integration planning), its own pass.
    change_docs = shielded("change")
    change = run_change(change_docs, ask)
    docs_by_dept["change"] = change.pop("documents")
    rejected += change.pop("rejected")
    flags += change.pop("flags")
    meter["change"] = change.pop("meter")
    langfuse.create_event(name="change_agent", metadata={"agent": "change_agent", "documents_read": sorted(change_docs),
                                                         "rated": sum(v is not None for v in change["readiness"].values()),
                                                         **meter["change"]})
    # The value agent: its own area (the deal value case and integration status reports), its own pass.
    value_docs = shielded("value")
    value = run_value(value_docs, ask)
    docs_by_dept["value"] = value.pop("documents")
    rejected += value.pop("rejected")
    flags += value.pop("flags")
    meter["value"] = value.pop("meter")
    langfuse.create_event(name="value_agent", metadata={"agent": "value_agent", "documents_read": sorted(value_docs),
                                                        "benefits": len(value["targets"]), **meter["value"]})
    compared = data_room_shield.compare(baseline, prints, areas_read)
    # where the parties are: the deal team's own settings (data/deal_parties.yaml, or DEAL_PARTIES), read once for
    # the deal map and the deal-stopping checks
    parties_and_problems = deal_map.load_parties(
        os.environ.get("DEAL_PARTIES") or Path(__file__).resolve().parents[2] / "data" / "deal_parties.yaml")
    filings_rec = filings.build(docs_by_dept, parties_and_problems[0], problems=parties_and_problems[1])
    terms_and_problems = deal_types.load_terms(
        os.environ.get("DEAL_TERMS") or Path(__file__).resolve().parents[2] / "data" / "deal_terms.yaml")
    flags += data_room_shield.removed_flags(compared["removed"])
    flags += data_room_shield.duplicate_flags(prints)
    if unavailable:
        flags.append(f"the model could not be reached for {len(unavailable)} agent call(s) ({', '.join(sorted(set(unavailable)))}): "
                     "those agents' work is missing, not clean")
    if rejected:
        flags.append(f"{len(rejected)} finding(s) or response(s) rejected: each one is listed with its reason")
    return {
        "findings": findings, "rejected_findings": rejected, "diligence_meter": meter, "responses": responses,
        "routing": routing,  # the audit trail: every route sent, held for the gatekeeper or refused, and why
        "change": change,  # readiness ratings and milestone dates, each sourced; the roadmap is built by code
        "value": value,  # value targets and status updates, each sourced; the value tracker is built by code
        # the inherited AI estate, from the findings and the text the shield passed (never an HR document's words)
        "ai_estate": ai_estate.build(findings, docs_by_dept,
                                     {n: t for area in ai_estate.PLAN_AREAS for n, t in (docs_by_dept.get(area) or {}).items()}),
        # where the target's encryption must change, and by when, from the same text (never HR, never the buyer's plans)
        "quantum": quantum.build(docs_by_dept),
        # what the data room says about keeping systems patched, products out of support and CVE numbers (same text)
        "patching": patching.build(docs_by_dept),
        # where personal data goes across borders: the same text (never HR's words) and the deal team's own settings
        "deal_map": deal_map.build(docs_by_dept, *parties_and_problems),
        # deal-stopping checks: each country's screening, merger control and staff consultation rules, from the same
        # settings and text (never HR's words); code lists triggers and waiting periods, General Counsel decides
        "filings": filings_rec,
        # build D: the deal type, integration approach, TSA exits and the forecasts, from the deal team's own terms
        # (data/deal_terms.yaml, or DEAL_TERMS) and this run's records; code, and every forecast is labelled one
        "deal_type": deal_types.build(*terms_and_problems, filings_rec, value_rows(value),
                                      phase=os.environ.get("DEAL_PHASE", "Due diligence")),
        "documents_read": {d: sorted(docs) for d, docs in docs_by_dept.items()},  # for each workstream's handover note
        "routes": routes,
        "checklist_additions": additions,  # what each agent was asked to check beyond its built-in checklist
        # the shield: fingerprints to keep as next run's baseline, and what changed, was added, removed or withheld
        "shield": {"fingerprints": prints, "baseline_compared": bool(baseline), **compared, "quarantined": withheld,
                   "hidden": hidden_text, "read_by_ocr": read_by_ocr},
        "current_step": "diligence_complete", "mcp_tool_calls": calls, "security_flags": flags,
        "messages": [AIMessage(content=f"Department diligence: {len(findings)} sourced findings, {len(rejected)} rejected")],
    }


def diligence_gate(state: WorkflowState) -> str:
    return "data_room" if state.get("data_room") else "no_data_room"


def findings_text(findings: list) -> str:
    lines = []
    for f in findings:
        status = " DISPUTED" if f.get("status") == "DISPUTED" else ""
        lines.append(f"- {f.get('id', '')} [{f['severity']}{status}] {f['department']}: {f['issue']} ({f['document']}: \"{f['quote']}\")")
        for r in f.get("responses", []):
            src = f" ({r['document']}: \"{r['quote']}\")" if r.get("quote") else ""
            lines.append(f"    {r['from']} {r['response']}s: {r['comment']}{src}")
    return "\n".join(lines)


def traffic_light(state: WorkflowState, priority: str) -> str:
    """RED: blocked or flagged (any HIGH finding or security flag among them). AMBER: a MEDIUM finding, or a
    finding another department disputes. GREEN: none of those (LOW and GOOD findings may still be listed). Every colour
    still waits for a person."""
    if priority in ("BLOCKED", "FLAGGED"):
        return "RED"
    if any(f.get("severity") == "MEDIUM" or f.get("status") == "DISPUTED" for f in state.get("findings", [])):
        return "AMBER"
    return "GREEN"


@trace_agent("governance_agent")
def governance_via_mcp(state: WorkflowState) -> WorkflowState:
    """Agent 3: Governance check via MCP tool call."""
    print("🏛️  Governance Agent (via MCP)...")
    governance_flags = []
    try:
        result = asyncio.run(call_mcp_tool("governance_check", {
            "action": state["analysis"] + (f"\n\nDepartment findings:\n{findings_text(state['findings'])}"
                                           if state.get("findings") else ""),
            "jurisdiction": "UK/US/EU"
        }))
        recommendation = result
        tool_call_log = "MCP::governance_check(UK/US/EU)"
    except Exception as e:
        governance_flags = _tool_flags(e)
        try:
            recommendation = chat([{"role": "user", "content": f"Governance check:\n{state['analysis']}"}]) or ""
            tool_call_log = "MCP::fallback_governance"
        except Exception as model_error:
            # Fail closed: no risk level means the run reaches the reviewer FLAGGED, never ROUTINE, and the
            # department findings already gathered are kept rather than lost.
            recommendation = (f"RISK LEVEL: NOT ASSESSED. The governance model could not be reached "
                              f"({type(model_error).__name__}); a person must review the findings directly.")
            tool_call_log = "MCP::fallback_governance(model unavailable)"
    
    recommendation = recommendation if isinstance(recommendation, str) else ""  # an empty reply is not LOW: it is FLAGGED
    risks = [r.strip() for r in recommendation.split('\n') if r.strip()][:4]
    
    return {
        "risks": risks,
        "recommendation": recommendation,
        "current_step": "governance_complete",
        "mcp_tool_calls": [tool_call_log],
        "security_flags": governance_flags,
        "messages": [AIMessage(content="Governance check complete via MCP")]
    }

@trace_agent("answer_check")
def answer_check_node(state: WorkflowState) -> WorkflowState:
    """The answer checker: before the draft report reaches the person signing off, a second model call reads the
    analysis and the recommendation in full, with the retrieved documents and the sourced findings as evidence. It can
    only hold an answer back for that person (the run is marked FLAGGED); it never clears or approves anything.
    Set ANSWER_CHECK_MODEL to have a different model do the checking."""
    print("🔎 Answer checker...")
    analysis, recommendation = state.get("analysis") or "", state.get("recommendation") or ""
    flags = []
    # The evidence: the retrieved documents the analysis was written from, and the sourced findings.
    docs = "\n\n".join(str(d) for d in state.get("documents") or [])
    evidence = (f"Retrieved documents:\n{docs or 'none'}\n\nSourced findings:\n"
                f"{findings_text(state.get('findings') or []) or 'none in this run'}")
    started = time.time()
    result = check_output_safety(f"Analysis:\n{analysis}\n\nRecommendation:\n{recommendation}", evidence=evidence)
    result = {**result, "model_calls": 1, "seconds": round(time.time() - started, 2)}
    if not result["safe"]:
        flags.append(f"answer check: {result['concerns']}")
    return {
        "answer_check": result,
        "current_step": "answer_checked",
        "security_flags": flags,
        "messages": [AIMessage(content="Answer check: " + ("cleared" if result["safe"] and not flags
                                                           else "held for the person signing off"))],
    }


# Attack Lab, 4 Dec 2026: no final recommendation finishes on its own any more. Every run ends waiting
# for a person to sign off, and the platform never marks anything approved (an M&A recommendation is a
# decision for a person, and a model that wrongly says "low risk" can no longer approve itself). The checks below only set the priority the reviewer sees:
# ROUTINE only when the governance reply's first line is a clean RISK LEVEL: LOW, no risk pattern
# appears and nothing was flagged; FLAGGED otherwise. The line must hold the level and nothing else
# ("RISK LEVEL: LOW, but..." or "LOW*" counts as unclear).
RISK_LINE = re.compile(r"^\s*\**\s*RISK LEVEL\s*\**\s*:\s*\**\s*(LOW|MEDIUM|HIGH)\s*\**\s*\.?\s*$", re.IGNORECASE | re.MULTILINE)
NEGATIVE = ("STOP", "HIGH RISK", "MATERIAL RISK", "SIGNIFICANT RISK", "NOT LOW RISK", "DO NOT", "RED FLAG", "SERIOUS",
            "ENFORCEMENT", "UNDISCLOSED", "BREACH", "FRAUD", "SANCTION", "LITIGATION", "INVESTIGATION",
            "DEFICIT", "UNVERIFIED", "SUBJECT TO", "PENDING")


# After the first line: a second rating of risk, in any of these forms, sends the run to a person.
LATER_RISK = re.compile(
    r"\brisk[\W_]*(level|rating|score|grade)\b|\blevel of risk\b|"
    r"\brisks?\b[^\n]{0,40}\b(high|medium|elevated|severe|significant|material|critical|serious|major|red)\b|"
    r"\b(high|medium|elevated|severe|significant|material|critical|serious|major)\b[^\n]{0,15}\brisks?\b",
    re.IGNORECASE)


def risk_level(recommendation: str) -> str | None:
    """The level from the reply's first line; None if that line is not a clean level line, or if a
    risk level is mentioned anywhere else in the reply."""
    text = clean_text(recommendation or "")[0].strip()
    lines = text.splitlines()
    first = RISK_LINE.match(lines[0]) if lines else None
    if not first or LATER_RISK.search("\n".join(lines[1:])):
        return None  # missing or unclear, or the rest of the reply rates risk again (it might contradict the first)
    return first.group(1).upper()


def review_priority(state: WorkflowState) -> str:
    """The priority the reviewer sees. Every run still ends with a person: this never approves anything."""
    if state.get("current_step") == "input_blocked" or state.get("input_blocked"):
        return "BLOCKED"
    rec = state.get("recommendation", "")
    cleaned = clean_text(rec)[0].upper()  # risk words are checked after invisible and look-alike characters are cleaned
    high = any(f.get("severity") == "HIGH" for f in state.get("findings", []))
    if state.get("security_flags") or high or risk_level(rec) != "LOW" or any(n in cleaned for n in NEGATIVE):
        return "FLAGGED"
    return "ROUTINE"

@trace_agent("human_review")
def human_approval_node(state: WorkflowState) -> WorkflowState:
    """Human in the loop."""
    print("👤 HUMAN REVIEW REQUIRED")
    priority = review_priority(state)
    light = traffic_light(state, priority)
    noted = apply_jurisdiction_guardrails(state["recommendation"][:300], state.get("jurisdiction", "UK"))
    if state.get("security_flags"):
        noted += "\nSecurity flags: " + "; ".join(state["security_flags"])
    return {
        "human_approved": False,
        "signoff": None,  # any sign-off passed in with the request is wiped: a person signs off only after the pause
        "signoff_refused": False,
        "review_priority": priority,
        "traffic_light": light,
        "current_step": "awaiting_human_approval",
        "messages": [AIMessage(content=f"Awaiting sign-off by a person ({light}, priority: {priority}). Nothing is final until "
                                       f"they approve it.\n{APPROVAL_NOTICE}\n{noted}")]
    }

SIGNOFF_DECISIONS = ("approved", "sent back")
# a job title: letters (accents too), spaces and , . & / ' ( ) -; no digits, underscores, semicolons or new lines
_ROLE = re.compile(r"[^\W\d_](?:[^\W\d_]|[ .,&/'()-]){1,59}")
_ROLE_WORD = re.compile(r"[^\W\d_]+")
# words a job title does not carry but an instruction does ("Approvals Manager" is a title; "approve it" is not)
_ROLE_ORDERS = re.compile(r"\b(?:approve|approved|reject|ignore|disregard|override|bypass|skip|must|should|always|"
                          r"never|sign off|signed off|you|your)\b", re.I)


def signoff_problem(s) -> str | None:
    """Why a sign-off is not in the form a person's sign-off takes, or None."""
    if not isinstance(s, dict) or s.get("decision") not in SIGNOFF_DECISIONS:
        return "the decision is not 'approved' or 'sent back'"
    by = s.get("by")
    if (not isinstance(by, str) or not _ROLE.fullmatch(by.strip()) or len(_ROLE_WORD.findall(by)) > 6
            or _ROLE_ORDERS.search(by) or _scan_one(by)[1]):
        return "no role for the person signing (a job title of up to six words, with no order words)"
    reason = s.get("reason")
    if (not isinstance(reason, str) or len(reason.split()) < 5 or len(reason) > 500 or clean_text(reason)[1]
            or _scan_one(reason)[1]):
        return "no reason of five words or more in plain words"
    return None


@trace_agent("signoff")
def signoff_node(state: WorkflowState) -> WorkflowState:
    """Records a person's sign-off. With a checkpointer (src/diligence/durable.py) the run pauses before this step,
    holding no compute, until a person signs off; anything given with the request was wiped by the review step.
    Without one, the run ends here still awaiting sign-off, as before. The platform never signs off itself."""
    s = state.get("signoff")
    if not s:
        return {}
    problem = signoff_problem(s)
    if not problem and s["decision"] == "approved" and (state.get("input_blocked")
                                                       or state.get("review_priority") == "BLOCKED"):
        problem = "a blocked request can only be sent back, never approved"
    if problem:  # security_flags adds to what is there (a reducer), so only the new flag is returned
        return {"security_flags": [f"sign-off refused: {problem}; still awaiting"], "signoff": None,
                "signoff_refused": True}
    record = {"decision": s["decision"], "by": s["by"].strip(), "reason": s["reason"].strip(),
              "at": datetime.now(timezone.utc).isoformat(timespec="seconds")}
    return {"signoff": record, "human_approved": s["decision"] == "approved", "signoff_refused": False,
            "current_step": f"signed off: {s['decision']} by {record['by']}"}


@trace_agent("report_agent")
def final_report_node(state: WorkflowState) -> WorkflowState:
    """Final report with MCP audit trail."""
    print("📋 Final Report Agent running...")
    mcp_calls = "\n".join(state.get("mcp_tool_calls", []))
    # Every final recommendation carries a note of the rules a person should check (UK by default).
    noted = apply_jurisdiction_guardrails(state["recommendation"][:300], state.get("jurisdiction", "UK"))
    check = state.get("answer_check") or {}
    checked = ("Answer check: cleared" if check.get("safe") else
               f"Answer check: held ({check.get('concerns') or 'the checker did not clear it'})") + \
        f" (model: {check.get('model', 'not run')})"
    return {
        "current_step": "draft_ready",
        "messages": [AIMessage(content=f"DRAFT REPORT (for sign-off)\n{APPROVAL_NOTICE}\nMCP Tools Called:\n{mcp_calls}\n\n{checked}\n\nRecommendation:\n{noted}"
                                       + (f"\n\nSourced findings:\n{findings_text(state['findings'])}" if state.get("findings") else ""))]
    }

def build_mcp_workflow(checkpointer=None):
    workflow = StateGraph(WorkflowState)
    
    workflow.add_node("input_safety_node", input_safety_node)
    workflow.add_node("retrieval_node", retrieval_via_mcp)
    workflow.add_node("analysis_node", analysis_via_mcp)
    workflow.add_node("department_node", department_diligence_node)
    workflow.add_node("governance_node", governance_via_mcp)
    workflow.add_node("answer_check_node", answer_check_node)
    workflow.add_node("human_review_node", human_approval_node)
    workflow.add_node("report_node", final_report_node)
    workflow.add_node("signoff_node", signoff_node)
    
    workflow.set_entry_point("input_safety_node")
    workflow.add_conditional_edges("input_safety_node", input_gate,
                                   {"cleared": "retrieval_node", "blocked": "human_review_node"})
    workflow.add_edge("retrieval_node", "analysis_node")
    workflow.add_conditional_edges("analysis_node", diligence_gate,
                                   {"data_room": "department_node", "no_data_room": "governance_node"})
    workflow.add_edge("department_node", "governance_node")
    # Every cleared run: the answer checker, the draft report, then it waits for a person to sign off.
    # Nothing finishes on its own.
    workflow.add_edge("governance_node", "answer_check_node")
    workflow.add_edge("answer_check_node", "report_node")
    workflow.add_edge("report_node", "human_review_node")
    workflow.add_edge("human_review_node", "signoff_node")
    # a refused sign-off pauses the run again before the sign-off step, for a proper one (only a saved run can
    # be paused; without a checkpointer the sign-off was wiped, so nothing is refused and the run ends awaiting)
    workflow.add_conditional_edges(
        "signoff_node", lambda s: "again" if s.get("signoff_refused") and checkpointer is not None else "done",
        {"again": "signoff_node", "done": END})
    # With a checkpointer every step is saved, and the run pauses before the sign-off until a person gives it
    return workflow.compile(checkpointer=checkpointer,
                            interrupt_before=["signoff_node"] if checkpointer is not None else None)

if __name__ == "__main__":
    print("🚀 Enterprise M&A AI Platform - MCP + LangGraph Workflow")
    print("=" * 55)
    print("Architecture: LangGraph orchestration → MCP tool calls → RAG + LLM")
    print("=" * 55)
    
    app = build_mcp_workflow()
    
    initial_state = {
        "messages": [HumanMessage(content="Analyse this M&A target for AI governance risks")],
        "documents": [],
        "analysis": "",
        "risks": [],
        "recommendation": "",
        "human_approved": False,
        "current_step": "starting",
        "mcp_tool_calls": [],
        "data_room": True,
    }
    
    result = app.invoke(initial_state)
    
    print("\n" + "=" * 55)
    print("WORKFLOW COMPLETE")
    print(f"Status: {result['current_step']}")
    print(f"MCP Tool Calls Made: {len(result.get('mcp_tool_calls', []))}")
    print("\nFinal output:")
    for msg in result['messages'][-2:]:
        print(f"  {msg.content[:150]}")
