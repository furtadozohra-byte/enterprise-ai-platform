"""IMO status deck: the weekly deal status pack, built from one run of the workflow.

No AI writes this. It only arranges what the run already holds (sourced findings, responses, flags and the
traffic light), so every line on a slide traces to a finding, and each finding's source sits in the speaker
notes. Needed-by stages and integration actions are the agents' own proposals, shown as proposed. Owners are proposed role titles, not people. HR findings that may carry personal data appear only
as a gist (the same rule as routing between departments).

A cover and twelve slides: status at a glance (with what is in good shape), decisions needed, the action
tracker (urgency score, needed-by stage and proposed owner for every open item), Day 1 and integration actions
(proposed by the agents), the integration roadmap and readiness for change (the change agent), value tracking and what each owner
takes on (the value agent), the AI-law register for the AI found in the company (code, from a fixed rulebook),
the AI the buyer inherits (code, src/diligence/ai_estate.py), the encryption the buyer inherits (code,
src/diligence/quantum.py), questions and answers with the seller (code, src/diligence/seller_qa.py), risks and disputes, what changed and next steps.
"""
import copy
import json
import os
from datetime import date, timedelta
from pathlib import Path

from src.diligence.agents import MAX_NOTE_CHARS, agent_text_flags, hr_safe_to_route
from src.diligence.ai_law import COVERAGE as AI_LAW_COVERAGE, register as ai_law_register
from src.diligence.change import REGULATORY_DATES, build_roadmap, readiness_rows
from src.diligence import deal_map as dmap
from src.diligence import deal_types as dtypes
from src.diligence import filings as stop_check
from src.diligence import patching as patch_check
from src.diligence.quantum import DISAGREE, NAMED, NCSC_MILESTONES, NOT_MENTIONED, SAYS_NONE
from src.diligence.value import CONFLICT, STATUSES, owner_handover, pounds, value_rows, value_summary
from src.diligence import deal_memory
from src.diligence.dataroom import DEPARTMENTS
from src.diligence.file_reader import tidy_evidence
from src.diligence.shield import HR_HELD_BACK, NOT_IN_DOCUMENTS, ORIGIN_FIELDS, origin_line, seller_questions, shown_name

PROPOSED_OWNER = {"legal": "General Counsel", "finance": "CFO", "commercial": "Chief Commercial Officer",
                  "tax": "Head of Tax", "compliance": "Chief Compliance Officer", "hr": "HR Director", "it": "CTO"}
SEVERITY_ORDER = {"HIGH": 0, "MEDIUM": 1, "LOW": 2, "GOOD": 3}
WORKSTREAM = {"legal": "Legal", "finance": "Finance", "commercial": "Commercial", "tax": "Tax",
              "compliance": "Compliance & privacy", "hr": "HR", "it": "Technology"}
# Urgency score = how serious x how soon it is needed: a fixed rule, shown on the slide, so "urgent" means the same
# thing every week. 1 (low, can wait) to 9 (high, before signing). "not stated" counts as the middle.
SEVERITY_WEIGHT = {"HIGH": 3, "MEDIUM": 2, "LOW": 1}
# The first phase in which each stage has passed: an item still open then is overdue.
PAST_FROM = {"before signing": 1, "before completion": 2, "before Day 1": 2, "first 100 days": 3}
STAGE_WEIGHT = {"before signing": 3, "before completion": 2, "before Day 1": 2, "first 100 days": 1, "not stated": 2}
SCORE_RULE = ("Urgency score = seriousness (High: 3, Medium: 2, Low: 1) x how soon (before signing: 3; before completion "
              "or Day 1: 2; first 100 days: 1; not stated: 2)")


def urgency(f: dict) -> int:
    return SEVERITY_WEIGHT.get(f["severity"], 1) * STAGE_WEIGHT.get(f.get("needed_by", "not stated"), 2)


def flags_for(department: str, flags: list) -> list:
    """The run's flags that belong to one department's agent, in every format the workflow writes them."""
    d = department
    return [fl for fl in flags if isinstance(fl, str) and
            (fl.startswith(f"{d}:") or f"the {d} agent" in fl or fl.startswith(f"{d} agent"))]


def _hr_gist(text: str) -> bool:
    return not hr_safe_to_route(text)


CLEAN_TEAM_QUOTE = "[kept in the clean team until completion: competitively sensitive]"


def _safe(f: dict, before_completion: bool = True) -> dict:
    """The finding as the steering committee may see it: the same rule as routing between departments.
    HR document names never appear; HR wording appears only if it passes the personal-data check; and
    an HR agent's response on any finding is held back the same way. Before completion, a finding labelled
    competitively sensitive goes upwards as its headline only: the quote stays in the clean team."""
    out = dict(f)
    from src.diligence.routing import code_labels  # code's own labels count even if routing never saw the finding
    if before_completion and ("competitively sensitive" in str(f.get("sensitivity", ""))
                              or "competitively sensitive" in code_labels(f)):
        out["quote"] = CLEAN_TEAM_QUOTE
    if f["department"] == "hr":
        out["document"] = "hr/[held back]"
        if isinstance(f.get("provenance"), dict):  # the stamp names the document too
            out["provenance"] = dict(f["provenance"], document="hr/[held back]")
        if "ai_origin" in f:  # words from an HR document stay in the HR clean team
            out["ai_origin"] = {k: HR_HELD_BACK for k in ORIGIN_FIELDS}
        if "ai_system" in f:  # an AI system's name, in the HR document's own words
            out["ai_system"] = HR_HELD_BACK
        text = ". ".join(str(f.get(k, "")).strip().rstrip(".") for k in ("issue", "quote", "why_it_matters", "integration_note"))
        if _hr_gist(text):
            out.update(issue="HR finding that may involve personal data (detail with the HR reviewer)",
                       quote="[held back: HR clean team]", why_it_matters="",
                       integration_note="Ask the HR reviewer" if f.get("integration_note") not in (None, "", "not stated") else "not stated")
    responses = []
    for r in f.get("responses", []):
        r = dict(r)
        if r.get("from") == "hr":
            r["document"] = "hr/[held back]" if r.get("document") else r.get("document")
            if _hr_gist(f"{r.get('comment', '')}. {r.get('quote', '')}"):
                r.update(comment="[held back: HR clean team]", quote="")
        responses.append(r)
    if responses:
        out["responses"] = responses
    return out


def clean_previous(previous) -> tuple:
    """Last week's status file is the platform's only memory between runs (OWASP ASI06; Attack Lab A17). Only
    what this code would itself have written is used: known departments, colours, severities and statuses, and
    text with no wording aimed at an agent or the reviewer. Anything else is left out and reported."""
    if not isinstance(previous, dict) or not previous:
        return None, []
    problems, keep = [], {"findings": [], "workstreams": [], "value": []}

    def ok_text(t, limit):
        return isinstance(t, str) and 0 < len(t) <= limit and not agent_text_flags([{"issue": t}])
    for f in previous.get("findings") or []:
        if (isinstance(f, dict) and f.get("department") in DEPARTMENTS and f.get("severity") in SEVERITY_ORDER
                and ok_text(f.get("issue"), 240)):
            keep["findings"].append({"department": f["department"], "issue": f["issue"], "severity": f["severity"]})
        else:
            problems.append("a finding that is not in the form this platform writes, or tries to instruct")
    for w in previous.get("workstreams") or []:
        if isinstance(w, dict) and w.get("department") in DEPARTMENTS and w.get("rag") in RAG_COLOUR:
            keep["workstreams"].append({"department": w["department"], "rag": w["rag"]})
        else:
            problems.append("a workstream colour that is not red, amber or green")
    for v in previous.get("value") or []:
        if (isinstance(v, dict) and ok_text(v.get("benefit"), 60)
                and v.get("status") in STATUSES + (CONFLICT, "not yet reported")):
            keep["value"].append({"benefit": v["benefit"], "status": v["status"]})
        else:
            problems.append("a value status that is not one this platform writes")
    return keep, sorted(set(problems))


def _key(f: dict) -> str:
    return f"{f['department']}|{f['issue']}"


PHASES = ("Due diligence", "Signing to completion", "Day 1 to 100 days", "Post-integration")


def build_status(record: dict, previous: dict | None = None, deal: str = "Kestrel Bay Analytics (fictional)",
                 source_label: str = "", run_date: str | None = None, phase: str = "Due diligence",
                 decisions: tuple | None = None, deal_terms=None) -> dict:
    """Everything the deck shows, as plain data (also saved as JSON for next week's comparison). `decisions` is the
    reviewer's memory from earlier runs, as (decisions, problems) from deal_memory.load: applied by code here,
    after the agents have finished, so it never reaches a model."""
    # Only the four known severities are shown; anything else (a hand-edited record) is left out, as the agents' own
    # source check would have rejected it.
    valid = [f for f in (record.get("findings") or []) if isinstance(f, dict)
             and all(isinstance(f.get(k), str) and f.get(k) for k in ("department", "issue", "severity", "document"))
             and f["severity"] in SEVERITY_ORDER]
    before_completion = (phase if phase in PHASES else PHASES[0]) in PHASES[:2]
    remembered, decision_problems = decisions if isinstance(decisions, tuple) and len(decisions) == 2 else ([], [])
    shield_prints = (record.get("shield") or {}).get("fingerprints") if isinstance(record.get("shield"), dict) else {}
    memory = deal_memory.apply(valid, remembered, shield_prints if isinstance(shield_prints, dict) else {})
    closed = [_safe(dict(f, quote=str(f.get("quote", ""))), before_completion) for f in memory["closed"]]
    findings = sorted((_safe(dict(f, quote=str(f.get("quote", ""))), before_completion) for f in memory["findings"]),
                      key=lambda f: (SEVERITY_ORDER.get(f["severity"], 3), f["department"]))
    # The AI-law register reads each finding's own quote (rules need the document's words), but shows only what
    # the pack may show: HR wording held back and competitively sensitive quotes kept in the clean team as above.
    ai_law = []
    for f in valid:
        raw = dict(f, quote=str(f.get("quote", "")))
        for row in ai_law_register([raw]):
            safe = _safe(raw, before_completion)
            row.update(quote=safe["quote"], document=safe["document"], use=safe["issue"][:140],
                       # where this AI came from: vendor, model and licence, each kept only if its document says it
                       # (an HR document's words stay in the HR clean team, as everywhere else)
                       origin={k: HR_HELD_BACK for k in ORIGIN_FIELDS} if f.get("department") == "hr"
                       else {k: str(f["ai_origin"].get(k) or NOT_IN_DOCUMENTS) for k in ORIGIN_FIELDS}
                       if isinstance(f.get("ai_origin"), dict) else {k: NOT_IN_DOCUMENTS for k in ORIGIN_FIELDS})
            ai_law.append(row)
    # The inherited AI estate, built by code during the run: each system's findings are shown as the pack may show
    # them (HR wording held back, competitively sensitive quotes in the clean team); the data room sentences no
    # finding quotes are named by document only, the sentences themselves staying in the run record.
    estate_record = record.get("ai_estate") if isinstance(record.get("ai_estate"), dict) else {}
    safe_by_id = {f.get("id"): _safe(dict(f, quote=str(f.get("quote", ""))), before_completion) for f in valid}
    ai_estate_rows = []
    systems = estate_record.get("systems") if isinstance(estate_record.get("systems"), list) else []
    # a damaged list or row is marked, so the AI bill of materials is not written from what is left (10 Dec 2026)
    estate_damaged = bool(estate_record) and not isinstance(estate_record.get("systems"), list)
    for row in systems:
        if not isinstance(row, dict) or not isinstance(row.get("system"), str) or not row["system"].strip():
            estate_damaged = True
            continue  # a hand-edited or damaged row is left out, never allowed to break the pack
        row = dict(row)
        for key in ("also_called", "parts", "departments", "findings", "came_in", "law", "statuses", "gaps",
                    "integration", "integration_short", "value_case", "documents"):  # lists of plain words only
            row[key] = [x for x in row.get(key) or [] if isinstance(x, str)] if isinstance(row.get(key), list) else []
        row["plan_uses"] = ([u for u in row.get("plan_uses") or [] if isinstance(u, dict)]
                            if isinstance(row.get("plan_uses"), list) else [])
        row["origin"] = ({k: str(v) for k, v in row["origin"].items() if isinstance(k, str)}
                         if isinstance(row.get("origin"), dict) else {})
        row["worst"] = row["worst"] if isinstance(row.get("worst"), str) else ""
        row["evidence"] = [f"{i} ({ws_name(safe_by_id[i]['department'])}): {safe_by_id[i]['issue']}"
                           for i in row.get("findings") or [] if i in safe_by_id]
        row["high"] = [i for i in row.get("findings") or [] if i in safe_by_id and safe_by_id[i]["severity"] == "HIGH"]
        ai_estate_rows.append(row)
    unreviewed_docs = {}
    counted = estate_record.get("unreported_by_document")
    if isinstance(counted, dict):  # every unreported sentence, past the cap on the sentences kept in the record
        unreviewed_docs = {d: n for d, n in counted.items() if isinstance(d, str) and isinstance(n, int) and n > 0}
    else:
        for u in estate_record.get("unreviewed") if isinstance(estate_record.get("unreviewed"), list) else []:
            if isinstance(u, dict) and isinstance(u.get("document"), str):
                unreviewed_docs[u["document"]] = unreviewed_docs.get(u["document"], 0) + 1
    # Strengths never change a colour on their own. One another department challenges stays with the risks as a dispute.
    strengths = [f for f in findings if f["severity"] == "GOOD" and f.get("status") != "DISPUTED"]
    findings = [f for f in findings if not (f["severity"] == "GOOD" and f.get("status") != "DISPUTED")]
    phase = phase if phase in PHASES else PHASES[0]
    now = PHASES.index(phase)
    for f in findings:
        f["needed_by"] = f.get("needed_by") if f.get("needed_by") in STAGE_WEIGHT else "not stated"
        f["urgency"] = urgency(f)
        note = f.get("integration_note")
        f["integration_note"] = note.strip()[:MAX_NOTE_CHARS] if isinstance(note, str) and note.strip() else "not stated"
        if agent_text_flags([f]):  # wording that tries to instruct an agent is never shown as an action
            f["integration_note"] = "[held back: flagged for the reviewer]"
    flags = record.get("security_flags") or []
    workstreams = []
    for d in list(DEPARTMENTS) + sorted({f["department"] for f in findings} - set(DEPARTMENTS)):
        mine = [f for f in findings if f["department"] == d]
        dept_flags = flags_for(d, flags)
        if any(f["severity"] == "HIGH" for f in mine) or dept_flags:
            rag = "RED"
        elif any(f["severity"] == "MEDIUM" or f.get("status") == "DISPUTED" for f in mine):
            rag = "AMBER"
        else:
            rag = "GREEN"
        counts = {s: sum(f["severity"] == s for f in mine) for s in ("HIGH", "MEDIUM", "LOW")}
        workstreams.append({"department": d, "name": ws_name(d), "rag": rag, "counts": counts,
                            "headline": mine[0]["issue"] if mine else "No findings", "flags": len(dept_flags)})
    decisions = []
    for f in findings:
        if f["severity"] == "HIGH" or f.get("status") == "DISPUTED":
            disputed = f.get("status") == "DISPUTED"
            owner = "Steering committee" if disputed else PROPOSED_OWNER.get(f["department"], "Steering committee")
            decisions.append({"id": f.get("id", ""), "decision": f["issue"], "why": f.get("why_it_matters", ""),
                              "owner": owner, "severity": f["severity"], "disputed": disputed,
                              "needed_by": f["needed_by"], "urgency": f["urgency"],
                              "overdue": now >= PAST_FROM.get(f["needed_by"], 99)})
    decisions.sort(key=lambda d: -d["urgency"])
    tracker = sorted(({"id": f.get("id", ""), "issue": f["issue"], "severity": f["severity"], "needed_by": f["needed_by"],
                       "urgency": f["urgency"], "workstream": ws_name(f["department"]),
                       "owner": "Steering committee" if f.get("status") == "DISPUTED" else PROPOSED_OWNER.get(f["department"], "Steering committee"),
                       "status": "Quarantined" if f.get("quarantined") else "Disputed" if f.get("status") == "DISPUTED"
                       else ("Overdue" + (f" (accepted {f['memory']['decided_on']})" if (f.get("memory") or {}).get("applied") else ""))
                       if now >= PAST_FROM.get(f["needed_by"], 99)
                       else f"Accepted {f['memory']['decided_on']}" if (f.get("memory") or {}).get("applied") else "Open",
                       "integration_note": f["integration_note"]} for f in findings),
                     key=lambda t: (-t["urgency"], SEVERITY_ORDER.get(t["severity"], 3)))
    disputes = [{"id": f.get("id", ""), "finding": f["issue"], "raised_by": f["department"],
                 "challenges": [r for r in f.get("responses", []) if r["response"] == "challenge"]}
                for f in findings if f.get("status") == "DISPUTED"]
    changes = []
    value = value_rows(record.get("value"))
    previous, memory_problems = clean_previous(previous)
    if previous:
        old = [f for f in (previous.get("findings") or []) if isinstance(f, dict)]
        for label, was, is_now in (("", [f for f in old if f.get("severity") != "GOOD"], findings),
                                   ("strength ", [f for f in old if f.get("severity") == "GOOD"], strengths)):
            before = {f"{f.get('department')}|{f.get('issue')}" for f in was}
            now = {_key(f) for f in is_now}
            before -= {_key(f) for f in closed}  # a finding the reviewer closed has its own line, below
            changes += [f"New{' strength' if label else ''}: {k.split('|', 1)[1]} ({k.split('|')[0]})" for k in sorted(now - before)]
            changes += [f"No longer reported{' as a strength' if label else ''}: {k.split('|', 1)[1]} ({k.split('|')[0]})"
                        for k in sorted(before - now)]
        old_rag = {w.get("department"): w.get("rag") for w in (previous.get("workstreams") or []) if isinstance(w, dict) and w.get("rag")}
        changes += [f"{w['name']}: {old_rag[w['department']]} to {w['rag']}" for w in workstreams
                    if w["department"] in old_rag and old_rag[w["department"]] != w["rag"]]
        old_value = {v.get("benefit"): v.get("status") for v in (previous.get("value") or []) if isinstance(v, dict)}
        changes += [f"Value: {v['benefit']} is now {v['status']}" + (f" (was {old_value[v['benefit']]})"
                    if v["benefit"] in old_value else " (new in the value case)")
                    for v in value if old_value.get(v["benefit"]) != v["status"]]
        if not changes:
            changes = ["No change since the last report"]
    else:
        changes = ["First report: nothing earlier to compare with"]
    next_steps = [f"{d['owner']} to decide ({d['needed_by']}{', now overdue' if d['overdue'] else ''}): {d['decision']}"
                  for d in decisions
                  if d["severity"] == "HIGH" and not d["disputed"]]
    next_steps += [f"Steering committee to settle the dispute on {d['id']}" for d in disputes]
    next_steps += [f"General Counsel to confirm whether {r['id'] or 'an AI finding'} is used in the EU: AI that infers "
                   "emotions at work is prohibited there" for r in ai_law
                   if any(x["status"] == "prohibited" for x in r["rules"])]
    # the buyer's plans: every use named near an inherited system goes to General Counsel as a question, never a verdict
    for r in ai_estate_rows:
        plan_uses = [u for u in r.get("plan_uses") or [] if isinstance(u, dict)]
        if plan_uses:
            register_uses = [u for u in plan_uses if u.get("kind") in ("prohibited", "high-risk")]
            plan_changes = [u for u in plan_uses if u.get("kind") not in ("prohibited", "high-risk")]
            next_steps.append(
                f"General Counsel to confirm what the buyer's plan means for the {r['system']}: it mentions "
                + " and ".join(([f"{len(register_uses)} use(s) the AI-law register lists"] if register_uses else [])
                               + (["a rebrand or a change"] if plan_changes else []))
                + " near it"
                + (", including a use the EU prohibits (Article 5)" if any(u.get("kind") == "prohibited" for u in plan_uses) else "")
                + "; a new intended purpose, a rebrand or a substantial change could make the buyer's group its provider "
                  "(EU AI Act Article 25)")
    if unreviewed_docs:
        next_steps.append(f"Reviewer to read {sum(unreviewed_docs.values())} data room sentence(s) mentioning AI that no "
                          f"finding covers ({', '.join(sorted(unreviewed_docs))})")
    quantum = quantum_status(record.get("quantum"))
    next_steps += quantum["steps"]
    if not quantum["checked"]:
        next_steps.append("Technology lead to check the target's encryption with the seller: the encryption check is "
                          "missing or its record is damaged")
    if quantum["questions"]:
        next_steps.append(f"Deal team to send the seller {len(quantum['questions'])} encryption question(s) "
                          "(listed in the handover notes)")
    patched = patching_status(record.get("patching"))
    next_steps += patched["steps"]
    if not patched["checked"]:
        next_steps.append("Technology lead to check patching with the seller: the patching check is missing or its "
                          "record is damaged")
    if patched["questions"]:
        next_steps.append(f"Deal team to send the seller {len(patched['questions'])} patching question(s) "
                          "(listed in the handover notes)")
    stops = filings_status(record.get("filings"), record.get("deal_map"), need_map=True)
    if isinstance(record.get("filings"), dict) and not (isinstance(record.get("deal_map"), dict)
                                                          and record["deal_map"].get("checked") is True):
        next_steps.append("Deal team to rerun the deal map: without a checked deal map from the same settings the "
                          "deal-stopping checks' group companies cannot be confirmed")
    next_steps += stops["steps"]
    if not stops["checked"]:
        next_steps.append(FILINGS_DAMAGED_STEP)
    if stops["checked"]:
        named = [q for q in stops["questions"] if q.startswith("The data room names ")]
        next_steps.append("Deal team to send the seller the deal-stopping questions in the seller request list: the "
                          "standard set" + (f", plus {len(named)} naming what the data room shows" if named else ""))
    crossing = deal_map_status(record.get("deal_map"))
    next_steps += crossing["steps"]
    if not crossing["checked"]:
        next_steps.append("Data protection lead to map where the target's personal data goes across borders: the deal "
                          "map is missing or its record is damaged")
    next_steps += [f"Reviewer to check last week's status file: left out {p}" for p in memory_problems]
    next_steps += [f"Reviewer to look again at {'an HR finding' if x['finding'].get('department') == 'hr' else x['finding'].get('issue')}: "
                   f"its document or severity has changed since the {'HR reviewer' if x['finding'].get('department') == 'hr' else x['memory']['decided_by']} decided \"{x['memory']['decision']}\" on "
                   f"{x['memory']['decided_on']}" for x in memory["look_again"]]
    next_steps += [f"Reviewer to check the decisions file: left out {p}" for p in decision_problems]
    if memory["unmatched"]:
        next_steps.append(f"Reviewer to check {len(memory['unmatched'])} decision(s) that matched no finding this run "
                          "(kept in the next decisions file)")
    if closed:
        changes.append(f"Closed by the reviewer in an earlier run and still closed: {len(closed)} finding(s), listed in the handover notes")
    routing = record.get("routing") if isinstance(record.get("routing"), dict) else {}
    held = {}
    for h in routing.get("held") or []:
        if isinstance(h, dict) and isinstance(h.get("id"), str) and isinstance(h.get("department"), str):
            held.setdefault((h["id"], str(h.get("gatekeeper", "The gatekeeper")), str(h.get("why", ""))), []).append(
                ws_name(h["department"]))
    next_steps += [f"{gk} to decide whether {fid} may go to {', '.join(depts)}"
                   + (" (deal-critical)" if why.startswith("deal-critical") else " (outside the protocol)")
                   for (fid, gk, why), depts in held.items()]
    if record.get("rejected_findings"):
        next_steps.append(f"Reviewer to check {len(record['rejected_findings'])} rejected finding(s) or response(s)")
    if flags:
        next_steps.append(f"Reviewer to check {len(flags)} flag(s) raised during the run")
    shield = shield_summary(record.get("shield"))
    if shield["changed"]:
        next_steps.append(f"Reviewer to compare {len(shield['changed'])} changed document(s) with the version first reviewed")
    if shield["withheld"]:
        next_steps.append(f"Reviewer to read {len(shield['withheld'])} document(s) withheld from the agents")
    if shield["hidden"]:
        next_steps.append(f"Reviewer to read the hidden text in {len(shield['hidden'])} document(s)")
    next_steps += [f"Integration lead to propose how to recover {v['benefit']} (behind target)" for v in value
                   if v["status"] == "behind"]
    next_steps += [f"Integration lead to settle the conflicting reports on {v['benefit']}" for v in value
                   if v["status"] == "conflicting reports"]
    next_steps.append("Person signing off to approve or return this run: nothing is final until then")
    return {"deal": deal, "date": run_date or date.today().isoformat(), "source_label": source_label,
            "phase": phase,
            "overall": record.get("traffic_light", "RED"), "workstreams": workstreams, "decisions": decisions,
            "risks": findings[:5], "disputes": disputes, "changes": changes, "next_steps": next_steps,
            "tracker": tracker, "strengths": strengths, "score_rule": SCORE_RULE,
            "roadmap": build_roadmap(tracker, record.get("change"), phase),
            "readiness": readiness_rows(record.get("change")),
            "value": value, "value_summary": value_summary(value), "handover": owner_handover(tracker),
            "ai_law_coverage": AI_LAW_COVERAGE,
            "ai_law": sorted(ai_law, key=lambda r: (0 if any(x["status"] == "prohibited" for x in r["rules"]) else
                                                    1 if any(x["status"].startswith("high-risk") for x in r["rules"]) else
                                                    2 if r["rules"] else 3, str(r["id"]))),
            "seller_questions": seller_questions(ai_law),
            "ai_estate": ai_estate_rows,
            "ai_estate_unreviewed": [{"document": d, "sentences": n} for d, n in sorted(unreviewed_docs.items())],
            "ai_estate_unnamed": [i for i in (estate_record.get("ai_findings_without_a_system")
                                              if isinstance(estate_record.get("ai_findings_without_a_system"), list) else [])
                                  if isinstance(i, str)],
            "ai_estate_coverage": str(estate_record.get("coverage") or ""),
            "ai_estate_damaged": estate_damaged,
            "quantum": quantum,
            "patching": patched,
            "deal_map": crossing,
            "filings": stops,
            "deal_type": deal_type_status(record.get("deal_type"), value if "value" in record else None,
                                          (record.get("filings") or {}).get("timeline")
                                          if isinstance(record.get("filings"), dict) else None,
                                          deal_terms if deal_terms is not None else deal_terms_file(), phase,
                                          _uk_staff(record.get("filings"))),
            "shield": shield,
            "routing": {"held": [h for h in routing.get("held") or [] if isinstance(h, dict)],
                        "log": [e for e in routing.get("log") or [] if isinstance(e, dict)]},
            "regulatory": [dict(r) for r in REGULATORY_DATES],
            "findings": findings + strengths, "flags": len(flags),
            # the reviewer's memory: findings closed in an earlier run (with who, when and why) and decisions that
            # matched nothing this run, kept for the next decisions file
            "closed_by_reviewer": [{"id": f.get("id", ""), "issue": f["issue"], "severity": f["severity"],
                                    "workstream": ws_name(f["department"]), "decision": f["memory"]["decision"],
                                    "decided_on": f["memory"]["decided_on"],
                                    # an HR reviewer's words and role stay in the HR clean team, as everywhere else
                                    **({"reason": HR_HELD_BACK, "decided_by": HR_HELD_BACK} if f["department"] == "hr"
                                       else {k: f["memory"][k] for k in ("reason", "decided_by")})} for f in closed],
            "memory": {"decisions_used": len(remembered) - len(memory["unmatched"]),
                       "matched_nothing": len(memory["unmatched"]), "look_again": len(memory["look_again"])}}


def shield_summary(shield) -> dict:
    """What the data room shield found, with HR document names held back as everywhere else."""
    shield = shield if isinstance(shield, dict) else {}
    names = lambda key: [shown_name(n) for n in (shield.get(key) or []) if isinstance(n, str)]  # noqa: E731
    prints = shield.get("fingerprints") if isinstance(shield.get("fingerprints"), dict) else {}
    hidden = shield.get("hidden") if isinstance(shield.get("hidden"), dict) else {}
    return {"documents": len(prints), "baseline_compared": bool(shield.get("baseline_compared")),
            "changed": names("changed"), "added": names("added"), "removed": names("removed"),
            "withheld": [shown_name(n) for n in (shield.get("quarantined") or {}) if isinstance(n, str)],
            # text a person would not see on the page, as evidence; an HR document's words stay in its clean team
            "hidden": [{"document": shown_name(n),
                        "evidence": [dict(e, text=HR_HELD_BACK) if str(n).startswith("hr/") else e
                                     for e in (tidy_evidence(h) for h in items if isinstance(h, dict))]}
                       for n, items in hidden.items() if isinstance(n, str) and isinstance(items, list)],
            # pages read from a picture by OCR (a scan, or text in an image): figures there may be misread
            "read_by_ocr": [{"document": shown_name(n), "pages": [p for p in pages if isinstance(p, int)][:50]}
                            for n, pages in (shield.get("read_by_ocr") if isinstance(shield.get("read_by_ocr"), dict)
                                             else {}).items() if isinstance(n, str) and isinstance(pages, list)]}


def regulatory_line(r: dict) -> str:
    """The one line shown on the roadmap for a regulatory date; the full condition and source go in the notes."""
    return (f"Regulatory date: {r['date']}. {r['what']}, if used in the EU. A person confirms whether and when it "
            "applies; details in the notes")


def quantum_status(q) -> dict:
    """The quantum-readiness record as the pack may show it: methods, documents, dates and questions, never a
    sentence's words (those stay in the run record). A record that is missing, damaged in any part, or from a run in
    which no technology document was read is never shown as "nothing found"."""
    q = q if isinstance(q, dict) else {}
    known = (SAYS_NONE, NAMED, DISAGREE, NOT_MENTIONED)

    def strings(v):
        return [x for x in v if isinstance(x, str)] if isinstance(v, list) else []

    def year(v):
        return v if isinstance(v, int) and not isinstance(v, bool) else None

    def row_ok(r):
        return (isinstance(r, dict) and isinstance(r.get("method"), str) and r["method"].strip()
                and isinstance(r.get("documents"), list) and r["documents"] and all(isinstance(d, str) for d in r["documents"])
                and all(r.get(k) is None or year(r.get(k)) for k in ("deprecated_after", "disallowed_after"))
                and (r.get("deprecated_after") is None or year(r.get("disallowed_after")))
                and (r.get("status_note") is None or isinstance(r.get("status_note"), str)))

    def part_ok(key):
        v = q.get(key)
        return isinstance(v, dict) and v.get("status") in known
    raw = q.get("methods")
    checked = (isinstance(raw, list) and all(row_ok(r) for r in raw) and part_ok("inventory") and part_ok("plan")
               and isinstance(q.get("it_read"), bool))
    methods = [{"method": r["method"], "named_as": strings(r.get("named_as")), "documents": strings(r.get("documents")),
                "deprecated_after": year(r.get("deprecated_after")), "disallowed_after": year(r.get("disallowed_after")),
                "maybe_retired": r.get("maybe_retired") is True, "maybe_not_encryption": r.get("maybe_not_encryption") is True,
                "status_note": r.get("status_note")}
               for r in raw if row_ok(r)] if checked else []

    def part(key):
        v = q.get(key) if checked else {}
        return {"status": v["status"] if checked else "not checked in this run", "documents": strings(v.get("documents")),
                "after_2035": [y for y in v.get("after_2035") or [] if year(y)] if isinstance(v.get("after_2035"), list) else []}
    return {"checked": checked, "it_read": checked and q.get("it_read") is True, "methods": methods,
            "inventory": part("inventory"), "plan": part("plan"),
            "claims": strings(q.get("claims")) if checked else [], "suppliers": strings(q.get("suppliers")) if checked else [],
            "questions": strings(q.get("questions")) if checked else [], "steps": strings(q.get("steps")) if checked else [],
            "coverage": q.get("coverage") if checked and isinstance(q.get("coverage"), str) else ""}


def patching_status(p) -> dict:
    """The patching record as the pack may show it: documents, products, dates and CVE numbers, never a sentence's
    words. A record that is missing, damaged in any part, or whose questions and steps no longer match its own parts
    (a hand edit) is never shown as "no gap found"."""
    p = p if isinstance(p, dict) else {}
    products = {name: (ends.isoformat(), said) for name, _, ends, said in patch_check.END_OF_SUPPORT}

    def strings(v, need=False):
        return isinstance(v, list) and all(isinstance(x, str) and x.strip() for x in v) and (bool(v) or not need)

    def run_day():
        try:
            return date.fromisoformat(p.get("run_date"))
        except (TypeError, ValueError):
            return None
    day = run_day()
    proc = p.get("process")
    checked = (p.get("checked") is True and isinstance(p.get("it_read"), bool) and day is not None
               and isinstance(proc, dict) and proc.get("status") in patch_check.STATES
               and strings(proc.get("documents")) and strings(proc.get("gap_documents"))
               and (proc["status"] == patch_check.GAP) == bool(proc["gap_documents"])
               and set(proc["gap_documents"]) <= set(proc["documents"])
               and (proc["status"] != patch_check.NAMED or bool(proc["documents"]))
               and (proc["status"] != patch_check.NOT_MENTIONED or not proc["documents"])
               and isinstance(p.get("slow"), list)
               and all(isinstance(r, dict) and isinstance(r.get("document"), str) and r["document"].strip()
                       and isinstance(r.get("days"), int)
                       and not isinstance(r.get("days"), bool) and r["days"] > patch_check.CYBER_ESSENTIALS_DAYS
                       for r in p["slow"])
               and isinstance(p.get("end_of_support"), list) and isinstance(p.get("supported_later"), list)
               and all(isinstance(r, dict) and r.get("product") in products
                       and (r.get("ends"), r.get("said")) == products[r["product"]] and isinstance(r.get("ended"), bool)
                       and strings(r.get("documents"), need=True) for r in p["end_of_support"] + p["supported_later"])
               and isinstance(p.get("cves"), list)
               and all(isinstance(r, dict) and isinstance(r.get("id"), str) and patch_check.CVE_ID.fullmatch(r["id"])
                       and strings(r.get("documents"), need=True) for r in p["cves"])
               and isinstance(p.get("coverage"), str))
    if checked:  # the questions and steps must be the ones its own parts give: a hand edit is damage
        checked = not patch_check.tampered(p)
    if not checked:
        return {"checked": False, "it_read": False, "process": {"status": "not checked in this run", "documents": [],
                                                                "gap_documents": []},
                "slow": [], "end_of_support": [], "cves": [], "questions": [], "steps": [], "coverage": "",
                "run_date": "", "as_at": ""}
    # whether support has ended is shown against today (or the run date, if later), never the stored mark: an old
    # record never shows a date that has passed as still to come
    shown_day = max(day, date.today())
    soon = shown_day + timedelta(days=patch_check.SOON_DAYS)
    rows = [dict(r, ended=date.fromisoformat(r["ends"]) < shown_day) for r in p["end_of_support"] + p["supported_later"]
            if date.fromisoformat(r["ends"]) <= soon]
    return {"checked": True, "it_read": p["it_read"], "process": proc, "slow": p["slow"], "end_of_support": rows,
            "cves": p["cves"], "questions": p["questions"], "steps": p["steps"], "coverage": p["coverage"],
            "run_date": p["run_date"], "as_at": shown_day.isoformat()}


def filings_status(f, deal_map=None, need_map=False) -> dict:
    """The deal-stopping checks as the pack may show them: rules from the rule book, documents, sectors and staff
    bodies, never a sentence's words. A record that is missing, damaged in any part, or hand-edited (a waiting period
    changed, a rule added or dropped, questions or steps that its own parts no longer give) is never shown as
    "nothing to file". With the run's deal map, the seller, the buyer, the group companies and the settings that
    could not be read must also match it, so a country cannot be dropped from both its rules and its group
    companies; the pack (need_map) shows the check only when the run's deal map is there and checked."""
    f = f if isinstance(f, dict) else {}

    def strings(v):
        return isinstance(v, list) and all(isinstance(x, str) and x.strip() for x in v)

    def day():
        try:
            return date.fromisoformat(f.get("run_date"))
        except (TypeError, ValueError):
            return None
    rows_ok = (isinstance(f.get("sectors"), list)
               and all(isinstance(r, dict) and r.get("sector") in stop_check.SECTORS and strings(r.get("documents"))
                       and r["documents"] for r in f["sectors"])
               and isinstance(f.get("staff_bodies"), list)
               and all(isinstance(r, dict) and r.get("body") in stop_check.STAFF_BODIES and strings(r.get("documents"))
                       and r["documents"] and strings(r.get("maybe_not")) and set(r["maybe_not"]) <= set(r["documents"])
                       for r in f["staff_bodies"]))
    checked = (f.get("checked") is True and day() is not None and stop_check.READ_DATE <= day() <= date.today() + timedelta(days=2)
               and isinstance(f.get("regimes"), list)
               and all(isinstance(r, dict) and isinstance(r.get("why"), str) and strings(r.get("group_companies"))
                       for r in f["regimes"])
               and rows_ok and strings(f.get("not_covered")) and strings(f.get("target_countries"))
               and strings(f.get("questions")) and strings(f.get("steps")) and isinstance(f.get("timeline"), list)
               and isinstance(f.get("parties_given"), bool) and isinstance(f.get("coverage"), str))
    if checked:
        checked = not stop_check.tampered(f)
    map_ok = isinstance(deal_map, dict) and deal_map.get("checked") is True
    if checked and need_map and not map_ok:
        checked = False
    if checked and map_ok:
        dm_parties = deal_map.get("parties") if isinstance(deal_map.get("parties"), dict) else {}
        checked = (f.get("entities") == deal_map.get("entities")
                   and f.get("settings_problems") == deal_map.get("problems")
                   and all((f.get("parties") or {}).get(k) == dm_parties.get(k) for k in ("seller", "buyer")))
    if not checked:
        return {"checked": False, "regimes": [], "sectors": [], "staff_bodies": [], "not_covered": [],
                "target_countries": [], "questions": [], "steps": [], "timeline": [], "coverage": "", "run_date": "",
                "parties": {}, "parties_given": False, "settings_problems": []}
    return copy.deepcopy({k: f[k] for k in stop_check.RECORD_KEYS})  # the record and nothing more, as its own copy


DEAL_TERMS_FILE = Path(__file__).resolve().parents[2] / "data" / "deal_terms.yaml"


def deal_terms_file():
    """The deal team's terms file, the same one the workflow reads (DEAL_TERMS, or data/deal_terms.yaml)."""
    return os.environ.get("DEAL_TERMS") or DEAL_TERMS_FILE


def deal_type_status(rec, value_rows=None, timeline=None, terms_file=None, phase=None, uk_staff_rule=None) -> dict:
    """Build D's record as the pack shows it: only a record that still matches itself and, where given, this run's own
    value tracker, deal-stoppers timeline, the deal team's terms file, the pack's phase and the deal-stoppers layer's
    UK staff rule; anything else is damaged."""
    if not isinstance(rec, dict):
        return {"checked": False, "damaged": []}
    problems = dtypes.tampered(rec, value_rows, timeline, terms_file, phase, uk_staff_rule)
    if problems:
        return {"checked": False, "damaged": problems}
    return copy.deepcopy(rec)


def _uk_staff(filings_rec):
    regimes = filings_rec.get("regimes") if isinstance(filings_rec, dict) else None
    return any(isinstance(r, dict) and r.get("id") == "GB-TUPE" for r in regimes) if isinstance(regimes, list) else None


def pack_filings(status: dict) -> dict:
    """The deal-stopping record as any part of the pack may show it, from a status in memory or saved: checked again
    against the status's own deal map, so a record rewritten to agree with itself still shows as damaged."""
    status = status if isinstance(status, dict) else {}
    dm = deal_map_status(status.get("deal_map")) if isinstance(status.get("deal_map"), dict) else None
    return filings_status(status.get("filings"), dm, need_map=True)


def filings_slide_questions(fs) -> list:
    """The seller questions in a form short enough for the slide (in full in the notes and the request list)."""
    out = ["Each group company's turnover and assets in its own country, and the group's turnover by country"]
    for r in fs.get("sectors") or []:
        n = len(r["documents"])
        out.append(f"{r['sector'][0].upper() + r['sector'][1:]} work named in {n} document{'s' if n != 1 else ''}: "
                   "which group companies, where, and for which customers?")
    if not fs.get("sectors"):
        out.append("Any work that screening laws treat as sensitive? The word list found none in the data room")
    bodies = [r["body"] for r in fs.get("staff_bodies") or []]
    out.append(f"Staff bodies named ({', '.join(bodies)}): which must be informed or consulted before signing?"
               if bodies else "Which works councils, unions or collective agreements, by country? The word list "
               "found none in the data room")
    return out


def deal_map_status(m) -> dict:
    """The deal map as the pack may show it: places, documents, rules and questions, never a sentence's words. A
    record that is missing or damaged in any part is never shown as "no personal data crosses a border"."""
    m = m if isinstance(m, dict) else {}

    def strings(v):
        return isinstance(v, list) and all(isinstance(x, str) for x in v)

    def row_ok(r):
        return (isinstance(r, dict) and all(isinstance(r.get(k), str) and r[k].strip() for k in ("from", "to", "what",
                                                                                                  "short"))
                and isinstance(r.get("rule"), str) and isinstance(r.get("condition"), str)
                and r.get("status") in dmap.STATUSES and r.get("kind") in dmap.KINDS
                and all(strings(r.get(k)) for k in ("documents", "personal_data", "safeguard_named",
                                                     "safeguard_missing", "maybe_not", "entities")))

    def entity_ok(e):
        return (isinstance(e, dict) and isinstance(e.get("name"), str) and e["name"].strip()
                and isinstance(e.get("country"), str) and dmap.country(e["country"]) == e["country"])
    parties = m.get("parties")
    entities = m.get("entities")
    checked = (m.get("checked") is True and isinstance(m.get("routes"), list) and all(row_ok(r) for r in m["routes"])
               and isinstance(parties, dict) and all(isinstance(parties.get(k), str) for k in
                                                     ("seller", "buyer", "data_room", "buyer_hosting"))
               and all(strings(m.get(k)) for k in ("questions", "steps", "problems", "read"))
               and isinstance(m.get("compliance_read"), bool) and isinstance(m.get("hr_present"), bool)
               and isinstance(m.get("parties_given"), bool) and isinstance(m.get("coverage"), str)
               and isinstance(entities, list) and all(entity_ok(e) for e in entities))
    if checked:  # each route's rule is worked out again from its two ends, and the deal's own routes must be there
        def known(place):
            return dmap.country(place) or None
        for r in m["routes"]:
            dest = known(r["to"]) if r["to"] != "not given" else None
            is_country = dest is not None or r["to"] == "not given"
            law, status, condition = dmap.rule(known(r["from"]), dest, is_country)
            if (status, condition, law) != (r["status"], r["condition"], r["rule"]):
                checked = False
        kinds = {r["kind"] for r in m["routes"]} if checked else set()
        if not {"due diligence", "data room"} <= kinds or (m["hr_present"] and "HR clean team" not in kinds):
            checked = False
        # every group company of a multinational seller keeps its own routes to the buyer and the data room
        if checked and dmap.tampered(m):  # hand-edited: wording, destinations, group companies, questions, steps
            checked = False
    if not checked:
        return {"checked": False, "routes": [], "parties": {}, "questions": [], "steps": [], "problems": [],
                "read": [], "compliance_read": False, "hr_present": False, "parties_given": False, "coverage": "",
                "entities": []}
    keep = ("from", "to", "what", "rule", "status", "condition", "short", "kind", "documents", "personal_data",
            "safeguard_named", "safeguard_missing", "maybe_not", "entities")
    return {"checked": True, "routes": [{k: r[k] for k in keep} for r in m["routes"]],
            "parties": {k: parties[k] for k in ("seller", "buyer", "data_room", "buyer_hosting")},
            "entities": [{"name": e["name"], "country": e["country"]} for e in entities],
            **{k: list(m[k]) for k in ("questions", "steps", "problems", "read")},
            **{k: m[k] for k in ("compliance_read", "hr_present", "parties_given", "coverage")}}


def add_qa(status: dict, ledger) -> dict:
    """Adds the round's questions and answers with the seller to the status: counts by topic and status, what is
    still open after three rounds, and the next steps. Question wording is the platform's own; no answer text is
    ever shown (the ledger holds none)."""
    from src.diligence import seller_qa as qa
    reqs = [r for r in (ledger.get("requests") if isinstance(ledger, dict) else None) or []
            if isinstance(r, dict) and r.get("status") in qa.STATUSES and type(r.get("round")) is int
            and all(isinstance(r.get(k), str) for k in ("id", "area", "topic", "question"))]
    topics = {}
    for r in reqs:
        t = topics.setdefault(r["topic"], {"topic": r["topic"], "area": r["area"], "asked": 0, "answered": 0,
                                           "flagged": 0, "not_answered": 0, "withdrawn": 0, "open": 0})
        t["asked"] += r["round"] == 1
        t["answered"] += r["status"] == qa.ANSWERED
        t["flagged"] += r["status"] == qa.FLAGGED
        t["withdrawn"] += r["status"] == qa.WITHDRAWN
        t["not_answered"] += r["status"] in qa.NEEDS_FOLLOW_UP
        t["open"] += r["status"] in qa.OPEN
    rounds = [r["round"] for r in reqs if r["status"] in qa.OPEN]
    status["qa"] = {"checked": bool(reqs), "run_date": str(ledger.get("run_date", "")) if isinstance(ledger, dict) else "",
                    "topics": sorted(topics.values(), key=lambda t: (-t["open"], t["topic"])),
                    "open": sum(r["status"] in qa.OPEN for r in reqs), "round": max(rounds) if rounds else 0,
                    "escalated": [x for x in (ledger.get("escalated") or []) if isinstance(x, str)] if isinstance(ledger, dict) else [],
                    "problems": [x for x in (ledger.get("problems") or []) if isinstance(x, str)] if isinstance(ledger, dict) else [],
                    "open_questions": [{"id": r["id"], "area": r["area"], "topic": r["topic"], "round": r["round"],
                                        "question": r["question"]} for r in reqs if r["status"] in qa.OPEN]}
    steps = [x for x in (ledger.get("steps") or []) if isinstance(x, str)] if isinstance(ledger, dict) else []
    status["next_steps"] = list(status.get("next_steps") or []) + steps + (
        [f"Deal team to check the Q&A files: {p}" for p in status["qa"]["problems"]])
    return status


# --- The deck -----------------------------------------------------------------------------------------
# House style: navy text and headers, a teal hairline, white pages; gold only where a person decides.

NAVY, TEAL, GOLD, INK, GREY, RULE = "0B1F3A", "2BB3A6", "B8913A", "1B2533", "6B7280", "D9DEE5"
PAPER, BAND, ZEBRA = "FFFFFF", "EEF1F5", "F7F8FA"
RAG_COLOUR = {"RED": "B3261E", "AMBER": "A38800", "GREEN": "2E7D32"}  # amber drawn as a deep yellow
RAG_TINT = {"RED": "F8E1DF", "AMBER": "FBF3CF", "GREEN": "E3F1E4"}
SEVERITY_RAG = {"HIGH": "RED", "MEDIUM": "AMBER", "LOW": "GREEN", "GOOD": "GREEN"}
CONTENT_BOTTOM = 6.62  # inches: tables and lists stop here so the "+N more" line and the footer stay clear


def clip(text: str, n: int) -> str:
    """Shorten text for a slide cell; the full wording stays in the speaker notes."""
    text = str(text)
    return text if len(text) <= n else text[: n - 3].rstrip(" ,;:.") + "..."


def lines_needed(text: str, width_in: float, size: float = 10.5) -> int:
    """A cautious estimate of wrapped lines for Calibri at this size (fewer characters per line than real)."""
    per_line = max(8, int(width_in * 170 / size) - 2)
    return max(1, sum(-(-max(1, len(part)) // per_line) for part in str(text).split("\n")))


def ws_name(department: str) -> str:
    return WORKSTREAM.get(department, str(department).title())


FILINGS_DAMAGED_STEP = ("General Counsel to list the deal-stopping checks country by country: the check is missing "
                        "or its record is damaged")


def _filings_steps_rechecked(status: dict) -> dict:
    """A saved status whose deal-stopping record no longer checks out loses the steps that record wrote, and gets
    the damaged step instead, so the next steps never contradict slide 13."""
    if not isinstance(status, dict) or pack_filings(status)["checked"]:
        return status
    kept = [x for x in status.get("next_steps") or [] if not (isinstance(x, str)
                                                              and x.startswith(stop_check.STEP_PREFIXES))]
    if FILINGS_DAMAGED_STEP not in kept:  # first, where it is seen; never in the sign-off box, which closes the list
        kept = [FILINGS_DAMAGED_STEP] + kept
    return dict(status, next_steps=kept)


def write_deck(status: dict, path: str) -> str:
    status = _filings_steps_rechecked(status)
    from datetime import datetime

    from pptx import Presentation
    from pptx.dml.color import RGBColor
    from pptx.enum.shapes import MSO_SHAPE
    from pptx.enum.text import MSO_ANCHOR, PP_ALIGN
    from pptx.util import Inches, Pt

    prs = Presentation()
    prs.slide_width, prs.slide_height = Inches(13.333), Inches(7.5)
    prs.core_properties.author = prs.core_properties.last_modified_by = "enterprise-ai-platform status deck"
    prs.core_properties.created = prs.core_properties.modified = datetime.now()
    prs.core_properties.title = f"Deal status: {status['deal']}"
    blank = prs.slide_layouts[6]
    rgb = RGBColor.from_string
    pages = []

    def text(slide, x, y, w, h, value, size=14, bold=False, colour=INK, font="Calibri", align=None, anchor=None):
        box = slide.shapes.add_textbox(Inches(x), Inches(y), Inches(w), Inches(h))
        frame = box.text_frame
        frame.word_wrap = True
        frame.margin_left = frame.margin_right = Inches(0.02)
        if anchor:
            frame.vertical_anchor = anchor
        for i, line in enumerate(value if isinstance(value, list) else [value]):
            p = frame.paragraphs[0] if i == 0 else frame.add_paragraph()
            if align:
                p.alignment = align
            run = p.add_run()
            run.text = line
            run.font.size, run.font.bold, run.font.name = Pt(size), bold, font
            run.font.color.rgb = rgb(colour)
            p.space_after = Pt(5)
        return box

    def rect(slide, x, y, w, h, fill, line=None, shape=MSO_SHAPE.RECTANGLE):
        r = slide.shapes.add_shape(shape, Inches(x), Inches(y), Inches(w), Inches(h))
        r.fill.solid()
        r.fill.fore_color.rgb = rgb(fill)
        if line:
            r.line.color.rgb = rgb(line)
            r.line.width = Pt(1.25)
        else:
            r.line.fill.background()
        r.shadow.inherit = False
        return r

    def chip(slide, x, y, rag, label=None, w=1.05):
        """A small status chip: tinted fill, coloured dot and label."""
        r = rect(slide, x, y, w, 0.32, RAG_TINT.get(rag, BAND), shape=MSO_SHAPE.ROUNDED_RECTANGLE)
        tf = r.text_frame
        tf.margin_left = tf.margin_right = Inches(0.04)
        tf.margin_top = tf.margin_bottom = 0
        tf.vertical_anchor = MSO_ANCHOR.MIDDLE
        p = tf.paragraphs[0]
        p.alignment = PP_ALIGN.CENTER
        run = p.add_run()
        run.text = f"\u25CF {label or rag}"
        run.font.size, run.font.bold, run.font.name = Pt(10.5), True, "Calibri"
        run.font.color.rgb = rgb(RAG_COLOUR.get(rag, GREY))

    def table(slide, x, y, widths, header, rows, size=10.5, min_h=0.4, fills=None, bottom=CONTENT_BOTTOM):
        """A native, editable table: navy header text on a pale band, zebra rows, no heavy borders.
        Rows are added only while their estimated height fits above `bottom`; returns (rows shown, table bottom)."""
        def plain(v):
            return v[0] if isinstance(v, tuple) else v
        heights = [max(min_h, 0.12 + 0.2 * max(lines_needed(plain(v), w - 0.18, size) for v, w in zip(r, widths)))
                   for r in [header] + rows]
        shown, used = 0, heights[0]
        while shown < len(rows) and y + used + heights[shown + 1] <= bottom:
            used += heights[shown + 1]
            shown += 1
        if shown == 0:
            return 0, y
        frame = slide.shapes.add_table(shown + 1, len(widths), Inches(x), Inches(y), Inches(sum(widths)), Inches(used))
        t = frame.table
        t.first_row = True
        t.horz_banding = False
        for i, w in enumerate(widths):
            t.columns[i].width = Inches(w)
        for r in range(shown + 1):
            t.rows[r].height = Inches(heights[r])
        for r, values in enumerate([header] + rows[:shown]):
            for c, value in enumerate(values):
                cell = t.cell(r, c)
                colour, bold = (GREY, True) if r == 0 else (INK, False)
                if isinstance(value, tuple):  # (text, colour, bold)
                    value, colour, bold = value
                cell.text = ""
                tf = cell.text_frame
                tf.word_wrap = True
                cell.margin_left = cell.margin_right = Inches(0.08)
                cell.margin_top = cell.margin_bottom = Inches(0.04)
                cell.vertical_anchor = MSO_ANCHOR.MIDDLE
                run = tf.paragraphs[0].add_run()
                run.text = str(value)
                run.font.size, run.font.bold, run.font.name = Pt(size - (1 if r == 0 else 0)), bold, "Calibri"
                run.font.color.rgb = rgb(colour)
                cell.fill.solid()
                fill = BAND if r == 0 else (ZEBRA if r % 2 == 0 else PAPER)
                if fills and r > 0 and fills.get((r - 1, c)):
                    fill = fills[(r - 1, c)]
                cell.fill.fore_color.rgb = rgb(fill)
        return shown, y + used

    def listing(slide, x, y, w, items, label, size=11, bottom=CONTENT_BOTTOM, keep_last=None):
        """Bullet lines that stop before `bottom`, then a "+N more" line; `keep_last` is always shown at the end."""
        lines, used = [], 0.0
        for i, item in enumerate(items):
            h = 0.06 + 0.19 * lines_needed(item, w - 0.1, size) * size / 10.5
            if y + used + h + 0.32 > bottom and i < len(items):
                break
            lines.append(f"\u2022 {item}")
            used += h
        hidden = len(items) - len(lines)
        if hidden:
            lines.append(f"+{hidden} more {label}: listed in the notes")
        if lines:
            text(slide, x, y, w, max(0.3, used + 0.3), lines, size=size)
        return hidden

    def page(title, kicker):
        slide = prs.slides.add_slide(blank)
        slide.background.fill.solid()
        slide.background.fill.fore_color.rgb = rgb(PAPER)
        rect(slide, 0, 0, 13.333, 0.08, NAVY)
        text(slide, 0.6, 0.32, 9, 0.3, f"{status['deal']}  \u00B7  IMO weekly status", size=10, bold=True, colour=TEAL)
        text(slide, 0.6, 0.58, 12, 0.6, title, size=26, colour=NAVY, font="Georgia")
        rect(slide, 0.6, 1.2, 12.13, 0.025, TEAL)
        text(slide, 0.6, 1.27, 12.1, 0.35, kicker, size=11, colour=GREY)
        rect(slide, 0.6, 6.98, 12.13, 0.01, RULE)
        foot = f"{status['date']}  |  Phase: {status.get('phase', PHASES[0])}  |  Each finding's source is in the speaker notes"
        if status.get("source_label"):
            foot += f"  |  {status['source_label']}"
        text(slide, 0.6, 7.03, 11, 0.3, foot, size=8.5, colour=GREY)
        pages.append(slide)
        return slide

    def notes(slide, lines):
        slide.notes_slide.notes_text_frame.text = "\n".join(lines) if lines else "No findings on this slide."

    def source_lines(fs):
        return [f"{f.get('id', '')} [{f['severity']}] {f['issue']}: {f['document']}: \"{f['quote']}\"" for f in fs]

    def more(slide, y, label):
        text(slide, 0.6, min(y + 0.04, 6.66), 12, 0.3, label, size=10.5, bold=True, colour=TEAL)

    def sign_off(slide, x, y, w, h, words):
        """Gold is used only here: the point where a person decides."""
        rect(slide, x, y, w, h, "FBF6EC", line=GOLD)
        rect(slide, x, y, 0.09, h, GOLD)
        text(slide, x + 0.25, y + 0.1, w - 0.4, h - 0.15, words, size=12, bold=True, colour=NAVY, anchor=MSO_ANCHOR.MIDDLE)

    counts = {k: sum(f["severity"] == k for f in status["findings"]) for k in ("HIGH", "MEDIUM", "LOW")}

    # 0. Cover
    s = prs.slides.add_slide(blank)
    s.background.fill.solid()
    s.background.fill.fore_color.rgb = rgb(NAVY)
    rect(s, 0.8, 2.15, 0.9, 0.04, TEAL)
    text(s, 0.8, 1.6, 10, 0.4, "IMO weekly status", size=14, bold=True, colour=TEAL)
    text(s, 0.8, 2.35, 11.5, 1.2, status["deal"], size=40, colour="FFFFFF", font="Georgia")
    text(s, 0.8, 3.45, 11, 0.5, f"Phase: {status.get('phase', PHASES[0])}  \u00B7  {status['date']}", size=16, colour="C9D3E0")
    chip(s, 0.8, 4.25, status["overall"], f"Overall {status['overall']}", w=1.9)
    text(s, 2.95, 4.25, 9, 0.35, f"{counts['HIGH']} high, {counts['MEDIUM']} medium, {counts['LOW']} low risks  \u00B7  "
         f"{len(status['decisions'])} decision(s)  \u00B7  {len(status['disputes'])} dispute(s)", size=13, colour="C9D3E0")
    sign_off(s, 0.8, 5.35, 7.2, 0.75, "A person signs off this run: nothing in it is final until then.")
    if status.get("source_label"):
        text(s, 0.8, 6.75, 11.5, 0.35, status["source_label"], size=10, colour="9FB0C6")
    pages.append(s)
    notes(s, ["Cover. The overall colour is the run's traffic light; every colour waits for a person to sign off."])

    # 1. Status at a glance
    s = page("Deal status at a glance", "Overall and by workstream, with what is in good shape")
    tiles = [("Overall", status["overall"], RAG_COLOUR.get(status["overall"], NAVY)),
             ("High risks", str(counts["HIGH"]), RAG_COLOUR["RED"] if counts["HIGH"] else NAVY),
             ("Decisions needed", str(len(status["decisions"])), NAVY),
             ("Disputes", str(len(status["disputes"])), RAG_COLOUR["AMBER"] if status["disputes"] else NAVY),
             ("Open items", str(len(status["tracker"])), NAVY)]
    for i, (label, value, colour) in enumerate(tiles):
        x = 0.6 + i * 1.78
        rect(s, x, 1.75, 1.62, 0.95, BAND)
        rect(s, x, 1.75, 1.62, 0.04, colour)
        text(s, x + 0.12, 1.86, 1.45, 0.3, label, size=9.5, bold=True, colour=GREY)
        text(s, x + 0.12, 2.1, 1.45, 0.5, value, size=22, bold=True, colour=colour, font="Georgia")
    rows, fills = [], {}
    for i, w in enumerate(status["workstreams"]):
        c = w["counts"]
        rows.append([(clip(w["name"], 22), NAVY, True), (f"\u25CF {w['rag']}", RAG_COLOUR.get(w["rag"], GREY), True),
                     f"{c['HIGH']} / {c['MEDIUM']} / {c['LOW']}", clip(w["headline"], 70)])
    shown, bottom = table(s, 0.6, 2.95, [2.05, 1.05, 1.1, 4.5], ["Workstream", "Status", "High/Med/Low", "Headline"], rows,
                          size=10.5, min_h=0.42)
    if shown < len(rows):
        more(s, bottom, f"+{len(rows) - shown} more workstream(s): listed in the notes")
    rect(s, 9.55, 1.75, 3.18, 5.0, "F3F8F3")
    rect(s, 9.55, 1.75, 0.06, 5.0, RAG_COLOUR["GREEN"])
    text(s, 9.78, 1.85, 2.9, 0.35, "In good shape", size=13, bold=True, colour=RAG_COLOUR["GREEN"])
    good = [f"{ws_name(g['department'])}: {g['issue']}" for g in status["strengths"]] or ["Nothing reported yet"]
    text(s, 9.78, 2.3, 2.85, 3.85, [clip(g, 75) for g in good[:6]], size=10.5)
    if len(good) > 6:
        text(s, 9.78, 6.3, 2.85, 0.35, f"+{len(good) - 6} more: listed in the notes", size=10.5, bold=True, colour=TEAL)
    notes(s, ["RED: a HIGH finding or a flag. AMBER: a MEDIUM finding or a dispute. GREEN: none of those.",
              "Workstreams:"] + [f"{w['name']}: {w['rag']} ({w['headline']})" for w in status["workstreams"]] + [
              "'In good shape' items are sourced like findings and never change a colour unless another department disputes them.",
              "In good shape:"] + good + ["Every colour still waits for a person to sign off.", ""] + source_lines(status["findings"]))

    # 2. Decisions needed
    s = page("Decisions needed", "Each with a proposed owner; nothing is decided by the system")
    rows = status["decisions"]
    if not rows:
        text(s, 0.6, 1.8, 9, 0.5, "No decision needed this week", size=14)
    else:
        shown, bottom = table(s, 0.6, 1.8, [1.25, 1.15, 6.65, 1.85, 1.23],
                              ["ID", "Seriousness", "Decision, and why it matters", "Proposed owner", "Needed by"],
                              [[(d["id"], GREY, False), (f"\u25CF {d['severity']}", RAG_COLOUR[SEVERITY_RAG.get(d["severity"], "GREEN")], True),
                                (clip(("DISPUTED: " if d["disputed"] else "") + d["decision"] + (f". {d['why']}" if d["why"] else ""), 190), INK, False),
                                (d["owner"], NAVY, True),
                                (d["needed_by"] + (" (overdue)" if d.get("overdue") else ""),
                                 RAG_COLOUR["RED"] if d.get("overdue") else INK, bool(d.get("overdue")))] for d in rows],
                              size=11, min_h=0.6)
        if shown < len(rows):
            more(s, bottom, f"+{len(rows) - shown} more decision(s): listed in the notes")
    notes(s, ["Owners are proposed role titles. Disputed findings go to the steering committee.", "All decisions:"] +
          [f"{d['id']} [{d['severity']}{' DISPUTED' if d['disputed'] else ''}] {d['decision']} (owner: {d['owner']})" for d in rows] +
          [""] + source_lines([f for f in status["findings"] if f.get("id") in {d["id"] for d in rows}]))

    # 3. Action tracker
    s = page("Action tracker", status["score_rule"])
    items = status["tracker"]
    if not items:
        text(s, 0.6, 1.8, 9, 0.5, "No open items", size=14)
    else:
        band = lambda n: "RED" if n >= 7 else "AMBER" if n >= 4 else "GREEN"
        fills = {(i, 4): RAG_TINT[band(t["urgency"])] for i, t in enumerate(items)}
        shown, bottom = table(s, 0.6, 1.8, [1.35, 4.55, 1.2, 1.55, 0.75, 1.9, 0.83],
                              ["ID", "Issue", "Seriousness", "Needed by", "Score", "Proposed owner", "Status"],
                              [[(t["id"], GREY, False), clip(f"{t['workstream']}: {t['issue']}", 120),
                                (f"\u25CF {t['severity']}", RAG_COLOUR[SEVERITY_RAG.get(t["severity"], "GREEN")], True), t["needed_by"],
                                (str(t["urgency"]), NAVY, True), (t["owner"], NAVY, True),
                                (t["status"], RAG_COLOUR["AMBER"] if t["status"] == "Disputed" else RAG_COLOUR["RED"]
                                 if t["status"] == "Overdue" else INK, t["status"] != "Open")]
                               for t in items], size=10.5, fills=fills, min_h=0.42)
        if shown < len(items):
            more(s, bottom, f"+{len(items) - shown} more item(s): listed in the notes")
    notes(s, [status["score_rule"] + ". The needed-by stage is proposed by the agent; owners are proposed role titles.",
              "All items:"] + [f"{t['id']} score {t['urgency']} [{t['severity']}, {t['needed_by']}] {t['issue']} "
                               f"(owner: {t['owner']}, {t['status']})" for t in status["tracker"]])

    # 4. Day 1 and integration: what each open item asks of the integration team
    s = page("Day 1 and integration actions",
             "Proposed by the agents. Integration items first (before Day 1, then first 100 days), then deal items")
    order = {stage: i for i, stage in enumerate(("before Day 1", "first 100 days", "before completion", "before signing", "not stated"))}
    actions = sorted((t for t in status["tracker"] if t.get("integration_note", "not stated") != "not stated"),
                     key=lambda t: (order.get(t["needed_by"], 4), -t["urgency"]))
    if not actions:
        text(s, 0.6, 1.8, 9, 0.5, "No integration actions proposed yet", size=14)
    else:
        shown, bottom = table(s, 0.6, 1.8, [1.55, 4.35, 4.4, 1.83], ["Needed by", "Item", "Proposed integration action", "Proposed owner"],
                              [[(t["needed_by"], NAVY, True), clip(f"{t['id']} {t['workstream']}: {t['issue']}", 110),
                                clip(t["integration_note"], 110), (t["owner"], NAVY, True)] for t in actions], size=10.5, min_h=0.5)
        if shown < len(actions):
            more(s, bottom, f"+{len(actions) - shown} more action(s): listed in the notes")
    notes(s, ["Each action is proposed by the department agent, not decided. The integration team and the owner decide.",
              "Items with no proposed action are left off this slide; they are still on the action tracker.", "All actions:"] +
          [f"{t['id']} [{t['needed_by']}] {t['issue']}: {t['integration_note']} (owner: {t['owner']})" for t in actions])

    # 5. Integration roadmap and readiness for change (the change agent)
    s = page("Integration roadmap and readiness for change",
             "Open items placed at the milestone they are needed by; readiness rated only from quoted evidence")
    road = status.get("roadmap") or {"stops": [], "here": 0, "unplaced": 0}
    stops = road["stops"]
    x0, gap, w = 0.6, 0.18, 2.88
    for i, stop in enumerate(stops):
        x = x0 + i * (w + gap)
        rect(s, x, 1.85, w, 1.25, BAND)
        rect(s, x, 1.85, w, 0.05, NAVY)
        text(s, x + 0.15, 1.95, w - 0.3, 0.35, stop["milestone"], size=15, bold=True, colour=NAVY, font="Georgia")
        text(s, x + 0.15, 2.32, w - 0.3, 0.3, stop["date"], size=10.5, colour=INK if stop["source"] else GREY)
        text(s, x + 0.15, 2.65, w - 0.3, 0.35, f"{stop['open']} open item(s), {stop['high']} high", size=10.5, bold=True,
             colour=RAG_COLOUR["RED"] if stop["high"] else NAVY)
    if stops:  # "we are here": before the first milestone, between two, or after the last
        here = min(max(road["here"], 0), len(stops))
        if here == 0:
            hx = x0 - 0.24  # before the first card
        elif here >= len(stops):
            hx = x0 + len(stops) * (w + gap) - gap + 0.04  # after the last card, inside the slide margin
        else:
            hx = x0 + here * (w + gap) - gap / 2 - 0.05  # in the gap between two cards
        rect(s, hx, 1.7, 0.1, 1.55, TEAL)
        lx = min(max(0.2, hx + 0.05 - 0.65), 13.333 - 1.5)
        text(s, lx, 3.28, 1.3, 0.3, "We are here", size=10, bold=True, colour=TEAL, align=PP_ALIGN.CENTER)
    for i, r in enumerate(status.get("regulatory") or []):  # fixed, sourced and conditional
        text(s, 0.6, 3.58 + i * 0.26, 12.13, 0.26, regulatory_line(r), size=10, colour=GREY)
    if road.get("unplaced"):
        text(s, 6.0, 3.28, 6.73, 0.3, f"{road['unplaced']} open item(s) with no stage proposed: on the action tracker",
             size=10, colour=GREY, align=PP_ALIGN.RIGHT)
    text(s, 0.6, 3.95, 6, 0.35, "Readiness for change", size=14, bold=True, colour=NAVY)
    text(s, 3.3, 3.99, 9.43, 0.3, "Based on readiness research by Armenakis and colleagues; full credits in the notes",
         size=9.5, colour=GREY, align=PP_ALIGN.RIGHT)
    rating_rag = {"strong": "GREEN", "partial": "AMBER", "weak": "RED"}
    for i, row in enumerate(status.get("readiness") or []):
        x = 0.6 + i * 2.45
        rect(s, x, 4.4, 2.3, 2.25, ZEBRA)
        text(s, x + 0.12, 4.46, 2.1, 0.32, row["factor"], size=13, bold=True, colour=NAVY, font="Georgia")
        text(s, x + 0.12, 4.8, 2.1, 0.45, row["question"], size=9.5, colour=GREY)
        rag = rating_rag.get(row["rating"])
        if rag:
            chip(s, x + 0.12, 5.26, rag, row["rating"].capitalize(), w=1.15)
        else:
            text(s, x + 0.12, 5.26, 2.1, 0.32, "Not yet known", size=10.5, bold=True, colour=GREY)
        text(s, x + 0.12, 5.64, 2.1, 0.95, clip(row["evidence"], 100), size=10, colour=INK if rag else GREY)
    notes(s, ["Roadmap: built by code from the action tracker. Each open item sits at the milestone its 'needed by' stage points to.",
              "Dates appear only where the change agent quoted them from the data room."] +
          [f"{x['milestone']}: {x['date']}" + (f" ({x['source']['document']}: \"{x['source']['quote']}\")" if x["source"] else "")
           for x in stops] +
          ["", "Readiness questions: this project's own method and wording, built on published research on readiness for organisational change: Armenakis, Harris and Mossholder (1993), 'Creating readiness for organizational change', Human Relations 46(6), 681-703; Holt, Armenakis, Feild and Harris (2007), 'Readiness for organizational change: the systematic development of a scale', Journal of Applied Behavioral Science 43(2), 232-255. Evaluating readiness is also one of the five areas of ACMP's Standard for Change Management.", "A rating appears only with a quote; otherwise 'not yet known'. A person checks each rating."] +
          [f"{r['factor']} ({r['term']}): {r['rating']}" + (f" ({r['document']}: \"{r['quote']}\")" if r["quote"] else "")
           for r in status.get("readiness") or []] +
          ["", "Regulatory dates are fixed in code, each with its source, and shown with the condition under which they apply:"] +
          [f"{r['date']}: {r['what']} ({r['condition']}). Source: {r['source']}." for r in status.get("regulatory") or []])

    # 6. Value tracking and handover to business as usual (the value agent)
    s = page("Value tracking and handover to business as usual",
             "Benefits from the deal value case, with status only where a report quotes it; what each owner takes on")
    rows = status.get("value") or []
    status_rag = {"achieved": "GREEN", "on track": "GREEN", "behind": "RED", "conflicting reports": "AMBER"}
    money_line = (status.get("value_summary") or {}).get("sentence") or ""
    text(s, 0.6, 1.6, 12.13, 0.66, clip(money_line, 190), size=14, bold=True, colour=NAVY, font="Georgia")
    text(s, 0.6, 2.38, 8, 0.35, "Value tracker", size=14, bold=True, colour=NAVY)

    def money_cell(r):
        parts = ([f"{pounds(r['yearly_value'])} a year"] if r.get("yearly_value") is not None else []) + \
                ([f"{pounds(r['delivered'])} so far"] if r.get("delivered") is not None else [])
        return "\n".join(parts) if parts else ("Not given", GREY, False)
    if not rows:
        text(s, 0.6, 2.8, 8, 0.5, "No value case in the data room yet", size=12, colour=GREY)
    else:
        shown, bottom = table(s, 0.6, 2.76, [1.85, 2.7, 1.3, 1.2, 1.05],
                              ["Benefit", "Target", "Due", "Money", "Status"],
                              [[(clip(r["benefit"], 40), NAVY, True), clip(r["target"], 125), r["due"], money_cell(r),
                                (("\u25CF " + r["status"].capitalize()) if r["status"] in status_rag else "Not yet reported",
                                 RAG_COLOUR[status_rag[r["status"]]] if r["status"] in status_rag else GREY, True)]
                               for r in rows], size=10.5, min_h=0.5)
        if shown < len(rows):
            more(s, bottom, f"+{len(rows) - shown} more benefit(s): listed in the notes")
    text(s, 8.95, 2.38, 3.8, 0.35, "What each owner takes on", size=14, bold=True, colour=NAVY)
    owners = status.get("handover") or []
    if not owners:
        text(s, 8.95, 2.8, 3.8, 0.5, "No open items to hand over", size=12, colour=GREY)
    else:
        shown, bottom = table(s, 8.95, 2.76, [1.85, 0.55, 0.55, 0.83], ["Proposed owner", "Open", "High", "Top score"],
                              [[(clip(o["owner"], 30), NAVY, True), str(o["open"]), str(o["high"]), str(o["top"])]
                               for o in owners], size=10.5, min_h=0.4)
        if shown < len(owners):
            text(s, 8.95, min(bottom + 0.04, 6.66), 3.8, 0.3, f"+{len(owners) - shown} more owner(s): in the notes",
                 size=10.5, bold=True, colour=TEAL)
    notes(s, ["Value tracker: each benefit, target and due date is quoted from the deal value case; a status appears "
              "only where an integration status report quotes it, otherwise 'not yet reported'. The agent may not guess.",
              "The money line is added up by code, only from sums of money quoted from the documents: what each benefit is "
              "worth a year (from the value case) and what has been delivered so far (from status reports). "
              + (("Not counted in money terms, as the value case gives no figure: "
                  + ", ".join((status.get("value_summary") or {}).get("not_priced") or []) + ".")
                 if (status.get("value_summary") or {}).get("not_priced") else ""),
              "What each owner takes on: built by code from the action tracker (open items, high ones, most urgent score), "
              "for the handover from the integration team to business as usual. Owners are proposed role titles."] +
          [f"{r['benefit']}: {r['target']} Due {r['due']}. Status: {r['status']}."
           + (f" Target source: {r['document']}: \"{r['quote']}\"" if r["quote"] else "")
           + (f" Status source: {r['status_document']}: \"{r['status_quote']}\"" if r["status_quote"] else "")
           + (f" Conflicting source: {r['other_document']}: \"{r['other_quote']}\"" if r.get("other_quote") else "")
           for r in rows] +
          [f"{o['owner']}: {o['open']} open, {o['high']} high, top score {o['top']} ({', '.join(o['ids'])})" for o in owners])

    # 6b. Deal type, integration approach, TSA exits and the forecasts (code: the deal team's terms, build D)
    dt = status.get("deal_type") if isinstance(status.get("deal_type"), dict) else {}
    s = page("Deal type, TSA exits and forecasts",
             "What kind of deal this is, how the target is brought in, when the seller's services end, and what the "
             "plan looks like against published benchmarks")
    if not dt.get("checked"):
        text(s, 0.6, 1.85, 12, 0.5, "Not built in this run, or its record is damaged: the deal team sets the deal "
             "type and terms, and a rerun rebuilds this page", size=12, colour=RAG_COLOUR["RED"])
        notes(s, ["Damaged: " + "; ".join(dt.get("damaged") or [])] if dt.get("damaged") else [])
    else:
        d, a, close, vf, tsa = dt["deal_type"], dt["approach"], dt["close"], dt["value"], dt["tsa"]
        head = (f"{d['name']} ({d['side']})" + (f", {dt['structure']}" if dt["structure"] != dtypes.NOT_SET else "")
                + f"  ·  Integration approach: {a['approach']}")
        text(s, 0.6, 1.6, 12.13, 0.45, clip(head, 120), size=16, bold=True, colour=NAVY, font="Georgia")
        text(s, 0.6, 2.05, 12.13, 0.45, clip(d["what"] + " " + a["why"], 260), size=10.5, colour=INK)
        text(s, 0.6, 2.55, 7.3, 0.35, "Forecasts", size=14, bold=True, colour=NAVY)
        window = (f"Completion (forecast): standard review ends {close['review_ends']} (it can clear sooner), or "
                  f"{close['latest']} if every extra phase runs, set by {close['longest']}" if close.get("longest") else clip(close.get("note") or "", 150))
        tsa_line = (f"Seller's services end by {tsa['last_exit']}; {tsa['flagged']} of {len(tsa['services'])} flagged"
                    if tsa["services"] else "No TSA services listed by the deal team")
        listing(s, 0.6, 2.9, 7.3, [vf["sentence"].replace(" " + dtypes.FORECAST, ""), window, tsa_line], "forecast(s)",
                size=11, bottom=4.5)
        text(s, 0.6, 4.45, 7.3, 0.35, "Ranked changes for a person to decide", size=14, bold=True, colour=NAVY)
        ch = dt["changes"]
        if not ch:
            text(s, 0.6, 4.88, 7.3, 0.4, "Nothing to change on this run's figures", size=11, colour=GREY)
        else:
            top = [f"{c['rank']}. {clip(c['change'], 175)}" for c in ch[:4]]
            text(s, 0.6, 4.82, 7.3, 1.5, top + ([f"+{len(ch) - 4} more change(s): listed in the notes"]
                                               if len(ch) > 4 else []), size=10.5)
        text(s, 8.25, 2.55, 4.5, 0.35, "TSA exits", size=14, bold=True, colour=NAVY)
        if not tsa["services"]:
            text(s, 8.25, 2.93, 4.5, 0.5, "None listed", size=11, colour=GREY)
        else:
            shown, bottom = table(s, 8.25, 2.9, [1.6, 1.05, 1.83], ["Service", "Exit", "Look at"],
                                  [[(clip(r["service"], 30), NAVY, True), r["exit"],
                                    (clip("; ".join(r["flags"]), 80), RAG_COLOUR["AMBER"], True) if r["flags"]
                                    else ("Nothing", GREY, False)] for r in tsa["services"]], size=10, min_h=0.3,
                                  bottom=6.05)
            if shown < len(tsa["services"]):
                text(s, 8.25, min(bottom + 0.04, 6.04), 4.5, 0.3, f"+{len(tsa['services']) - shown} more: in the notes",
                     size=10, bold=True, colour=TEAL)
        sign_off(s, 0.6, 6.4, 12.13, 0.5, "Every forecast here is a proposal from published benchmarks and the deal "
                 "team's own terms, never a fact: a person signs off.")
        src = {k: f"{t} ({u})" for k, (t, u) in dtypes.SOURCES.items()}
        notes(s, [f"Deal type: {d['name']}, {d['side']}. {d['what']}" + (f" Source: {src[d['source']]}" if d["source"] else ""),
                  f"Integration approach: {a['approach']}. {a['why']}" + (f" Source: {src[a['source']]}" if a["source"] else ""),
                  "Set by the deal team in its own terms file, never taken from the seller's data room: deal team "
                  f"{dt['deal_team']}, structure {dt['structure']}, buyer kind {dt['buyer_kind']}."] +
              [f"Question ({q['topic']}): {q['question']}" + (f" Source: {src[q['source']]}" if q["source"] else "")
               for q in dt["questions"]] +
              [f"Value forecast: {vf['sentence']} {dtypes.DOWNSIDE_RULE} Source: {src['mckinsey']}"] +
              [f"{b['benefit']} ({b['kind']}): plan {pounds(b['plan'])} a year, downside {pounds(b['downside'])}, "
               f"at stake {pounds(b['at_stake'])}; status {b['status']}; due {b['due']}." for b in vf["benefits"]] +
              [f"Close-date forecast: {close['note']}"] +
              [f"{r['name']} ({r['country']}): standard review ends {r['review_ends']}; {r['latest']} if every extra "
               f"phase runs."
               for r in close["rules"]] +
              ([f"Can run alongside, not blocking completion unless the authority acts: {', '.join(close['alongside'])}."]
               if close["alongside"] else []) +
              [f"TSA: {tsa['benchmark']} Source: {src['deloitte']}"] +
              [f"{r['service']}: from {r['start']} for {r['months']} months, exit {r['exit']}, exit plan "
               f"{'yes' if r['exit_plan'] else 'no'}" + (f"; {'; '.join(r['flags'])}" if r["flags"] else "") + "."
               for r in tsa["services"]] +
              [f"Change {c['rank']}: {c['change']}" + (f" Source: {src[c['source']]}" if c["source"] else "")
               for c in ch] +
              [f"Settings problem: {p}" for p in dt["settings_problems"]])

    # 7. AI in the company: what the law may require (code, from a fixed rulebook)
    s = page("AI in the company: what the law may require",
             "Every AI finding, checked by code against a fixed rulebook, using only the document's own words")
    rows = status.get("ai_law") or []
    if not rows:
        text(s, 0.6, 1.85, 12, 0.5, "No AI found in the data room by the agents", size=12, colour=GREY)
    else:
        status_colour = {"prohibited": RAG_COLOUR["RED"], "high-risk": RAG_COLOUR["AMBER"]}
        def rule_cell(r):
            if not r["rules"]:
                return ("No rule matched: a person checks", GREY, False)
            first = r["rules"][0]["status"]
            colour = next((c for k, c in status_colour.items() if first.startswith(k)), INK)
            return (clip(r["summary"], 260), colour, first != "safeguards required")
        shown, bottom = table(s, 0.6, 1.8, [3.3, 3.3, 2.93, 2.6],
                              ["AI found", "What the law may require", "Source", "Impact assessment (Article 27)"],
                              [[(clip(f"{r['id']} {r['use']}", 85), NAVY, True), rule_cell(r),
                                "; ".join(x["short"] for x in r["rules"]) or "None",
                                r.get("fria_short") or "Not triggered"] for r in rows], size=10, min_h=0.44,
                              bottom=5.95)
        if shown < len(rows):
            more(s, bottom, f"+{len(rows) - shown} more AI finding(s): listed in the notes")
    text(s, 0.6, 6.22, 12.13, 0.46, AI_LAW_COVERAGE + ". Each rule's conditions are in the notes for a person to "
         "confirm. A checklist for the deal's advisers, not legal advice.", size=10, colour=GREY)
    notes(s, ["How this slide is built: code, not AI. Each rule is fixed, cites its source and is triggered only by "
              "the words of the finding's quote, never by an agent's own wording, so an agent cannot argue a use "
              "out of a rule. The register covers only the AI the agents found: a person checks for any they missed. "
              "Sources read on 6 Dec 2026: EU AI Act as consolidated after Regulation (EU) 2026/1744 (European "
              "Commission AI Act Service Desk); UK GDPR Articles 22A to 22C (legislation.gov.uk); EU GDPR (EUR-Lex); "
              "ICO guidance on impact assessments; New York City's Department of Consumer and Worker Protection. "
              + AI_LAW_COVERAGE + ". Not legal advice."] +
          [f"{r['id']} {r['use']}. Source: {r['document']}: \"{r['quote']}\". "
           + (" ".join(f"Rule: {x['rule']} ({x['source']}, applies from {x['applies_from']}; {x['url']}). "
                       f"Condition: {x['condition']}." for x in r["rules"]) or "No rule in the register matched.")
           + (f" Impact assessment: {r['fria']}." if r["fria"] else "")
           + f" Where this AI came from: {origin_line(r.get('origin'))} (kept only if the quoted document says it)."
           for r in rows] + [f"Question for the seller: {q}." for q in status.get("seller_questions") or []])

    # 7b. The AI the buyer inherits (code, from the findings and the data room's own words)
    s = page("The AI the buyer inherits",
             "Each AI system joined up across departments: how it came in, what is missing, what the buyer's plans name near it")
    rows = status.get("ai_estate") or []
    if not rows:
        text(s, 0.6, 1.85, 12, 0.5, "No AI system named in the findings", size=12, colour=GREY)
    else:
        def came_in_cell(r):
            # a part's own entry reads "<part>: <how>", shown as "<part> <how>"; other notes keep their first words
            cells = [c.replace(": ", " ", 1) if c.split(": ", 1)[0] in (r.get("parts") or []) else c.split(":")[0]
                     for c in r["came_in"]]
            text = "; ".join(cells) or "not in the documents"
            return text[:1].upper() + text[1:]

        def plan_cell(r):
            if r.get("integration"):
                plain = any(isinstance(u, dict) and (u.get("written_as_a_plan") or u.get("kind") == "prohibited")
                            for u in r.get("plan_uses") or [])
                return (clip("; ".join((r.get("integration_short") or r["integration"]) + r.get("gaps", [])), 260),
                        RAG_COLOUR["RED"] if plain else RAG_COLOUR["AMBER"], plain)
            if r.get("gaps"):
                return (clip("; ".join(r["gaps"]), 200), RAG_COLOUR["AMBER"], False)
            high = (r.get("high") or [])[:3]
            return (f"No gap the rules check for. Worst finding: {r.get('worst')}" + (f" ({', '.join(high)})" if high else ""),
                    RAG_COLOUR["RED"] if r.get("worst") == "HIGH" else GREY, r.get("worst") == "HIGH")
        shown, bottom = table(s, 0.6, 1.8, [3.0, 2.9, 2.4, 3.83],
                              ["AI system (found by)", "How it came in", "Law that may apply", "Missing, or named in the buyer's plans"],
                              [[(clip(f"{r['system'][:1].upper()}{r['system'][1:]} ({', '.join(ws_name(d) for d in r['departments'])})", 90), NAVY, True),
                                clip(came_in_cell(r), 120),
                                clip("; ".join(r["law"]) or "No rule matched", 120), plan_cell(r)] for r in rows],
                              size=10, min_h=0.5, bottom=5.95)
        if shown < len(rows):
            more(s, bottom, f"+{len(rows) - shown} more AI system(s): listed in the notes")
    unreviewed = status.get("ai_estate_unreviewed") or []
    text(s, 0.6, 6.22, 12.13, 0.46, (f"AI mentioned in the data room that no finding covers: {', '.join(u['document'] for u in unreviewed)}. "
                                     if unreviewed else "") + "A checklist for the deal's advisers, not legal advice.",
         size=10, colour=GREY)
    notes(s, ["How this slide is built: code, not AI. Each agent may name the AI system its finding is about; the name "
              "is kept only if its document uses those exact words. Code joins findings on the same system across "
              "departments, reads the data room's own sentences about it (as the shield passed them, never an HR "
              "document) to say how it came in and what is missing, and reads the buyer's integration plan and value "
              "case. A planned use the EU AI Act lists as high-risk could make the buyer's group the system's provider "
              "(EU AI Act Article 25(1), AI Act Service Desk, read 9 Dec 2026): each one is listed for General Counsel "
              "to confirm, and the code decides nothing. How AI enters a company: Akerman LLP, "
              "AI risk and the governance maturity gap in M&A transactions. " + str(status.get("ai_estate_coverage") or "")
              + ". Not legal advice."] +
          [f"{r['system']}" + (f" (also called {', '.join(r['also_called'])})" if r.get("also_called") else "")
           + (f" (runs on {', '.join(r['parts'])})" if r.get("parts") else "")
           + f". Found by: {', '.join(ws_name(d) for d in r['departments'])}. Findings: {'; '.join(r.get('evidence') or []) or ', '.join(r['findings'])}."
           + f" How it came in: {'; '.join(r['came_in']) or 'not in the documents'}."
           + f" Where it came from: {origin_line(r.get('origin'))}."
           + f" Law: {'; '.join(r['law']) or 'no rule matched'}."
           + "".join(f" Missing: {g}." for g in r.get("gaps") or [])
           + "".join(f" {x}." for x in r.get("integration") or [])
           + (f" The deal's value documents name it ({', '.join(r['value_case'])})." if r.get("value_case") else "")
           for r in rows]
          + ([f"AI findings not tied to a named system: {', '.join(status['ai_estate_unnamed'])}."]
             if status.get("ai_estate_unnamed") else [])
          + [f"Read {u['document']}: {u['sentences']} sentence(s) mention AI that no finding quotes." for u in unreviewed])

    # 7c. The encryption the buyer inherits (code, from the data room's own words)
    q = status.get("quantum") if isinstance(status.get("quantum"), dict) else {}
    s = page("The encryption the buyer inherits",
             "Where the target's encryption must change, and by when: every method the data room names, against NIST's dates")
    rows = q.get("methods") or []
    list_y = 2.45  # the inventory, plan and milestone lines sit just under the table, or under the empty-state line
    if not q.get("checked"):
        text(s, 0.6, 1.85, 12, 0.5, "Not checked in this run, or its record is damaged: a person checks with the seller",
             size=12, colour=RAG_COLOUR["RED"])
    elif not q.get("it_read"):
        text(s, 0.6, 1.85, 12, 0.5, "The technology area was not read in this run: the check is incomplete, and a person "
             "checks with the seller", size=12, colour=RAG_COLOUR["RED"])
    elif not rows:
        text(s, 0.6, 1.85, 12, 0.5, "No public-key method named in the data room: a person checks with the seller",
             size=12, colour=GREY)
    if rows:
        top = 1.8 if q.get("it_read") else 2.35
        def dates(r):
            if r["deprecated_after"]:
                return (f"Deprecated after {r['deprecated_after']}; disallowed after {r['disallowed_after']}", RAG_COLOUR["AMBER"], True)
            if r["disallowed_after"]:
                return (f"Disallowed in validated modules after {r['disallowed_after']}", RAG_COLOUR["AMBER"], True)
            note = r.get("status_note") or "not in NIST IR 8547's tables: a person confirms"
            return (clip(note[0].upper() + note[1:], 80), RAG_COLOUR["AMBER"], True)

        def note(r):
            return "; ".join((["A sentence may say it is retired"] if r["maybe_retired"] else [])
                             + (["May not be about encryption"] if r["maybe_not_encryption"] else [])) + ": a person confirms" \
                if r["maybe_retired"] or r["maybe_not_encryption"] else "Confirm with the seller"
        shown, bottom = table(s, 0.6, top, [3.0, 3.6, 3.0, 2.53],
                              ["Method named", "Where (document)", "NIST's dates", "Note"],
                              [[(clip(f"{r['method']} ({', '.join(r['named_as'])})" if r["named_as"] else r["method"], 80), NAVY, True),
                                clip(", ".join(r["documents"]), 120), dates(r), clip(note(r), 90)]
                               for r in rows], size=10, min_h=0.44, bottom=4.55)
        list_y = bottom + 0.3
        if shown < len(rows):
            more(s, bottom, f"+{len(rows) - shown} more method(s): listed in the notes")
            list_y += 0.3
    inv, pln = q.get("inventory") or {}, q.get("plan") or {}
    def state(label, v):
        where = f" ({', '.join(v.get('documents') or [])})" if v.get("documents") else ""
        late = f"; date(s) after 2035: {', '.join(str(y) for y in v['after_2035'])}" if v.get("after_2035") else ""
        return clip(f"{label}: {v.get('status', 'not checked in this run')}{where}{late}", 150)
    listing(s, 0.6, min(list_y, 4.95), 12.13, [state("Encryption inventory", inv), state("Post-quantum plan", pln),
                                  "NCSC milestones: " + "; ".join(NCSC_MILESTONES)], "line(s)", size=10.5, bottom=6.15)
    asks = q.get("questions") or []
    ask_y = min(list_y, 4.95) + 1.15
    if asks and ask_y <= 5.2:  # the questions fill the space left; all of them are in the notes and the handover notes
        text(s, 0.6, ask_y, 12.13, 0.3, "Questions for the seller", size=12, bold=True, colour=NAVY)
        listing(s, 0.6, ask_y + 0.35, 12.13, [clip(x, 150) for x in asks], "question(s)", size=10.5, bottom=6.15)
    text(s, 0.6, 6.22, 12.13, 0.46, f"{len(q.get('questions') or [])} question(s) for the seller, in the notes and the "
         "handover notes. A checklist for the deal's advisers, not legal or security advice.", size=10, colour=GREY)
    notes(s, ["How this slide is built: code, not AI, from the data room text the shield passed to the agents (never an HR "
              "document, never the buyer's own plans). Each method the documents name is listed with NIST's dates: "
              "NIST IR 8547, Transition to Post-Quantum Cryptography Standards (final, 27 Oct 2026), Tables 2 and 4: "
              "deprecated after 2030, disallowed after 2035; SHA-1 disallowed in validated modules after 2030 (Table 8). "
              "Milestones: NCSC, Timelines for migration to post-quantum cryptography. Diligence questions: Freshfields, "
              "Quantum disentangled #2; Clifford Chance, Do we know where our cryptography is?; Australian Signals "
              "Directorate, Post-quantum questions to ask your vendors. " + str(q.get("coverage") or "") + ". "
              "Not legal or security advice."] +
          [f"{r['method']}: named as {', '.join(r['named_as']) or r['method']} in {', '.join(r['documents'])}."
           + (" A sentence may say it is retired: a person confirms." if r["maybe_retired"] else "")
           + (" The name may not be about encryption: a person confirms." if r["maybe_not_encryption"] else "")
           + ("" if r["disallowed_after"] else f" {r.get('status_note') or 'not in NIST IR 8547 tables'}.") for r in rows] +
          [state("Encryption inventory", inv) + ".", state("Post-quantum plan", pln) + "."] +
          ([f"Quantum-safe claim naming no standard: {', '.join(q['claims'])}."] if q.get("claims") else []) +
          [f"Question for the seller: {x}" for x in q.get("questions") or []])

    # 7c2. Known exploited flaws and patching (code, from the data room's own words)
    pc = status.get("patching") if isinstance(status.get("patching"), dict) else {}
    s = page("Known exploited flaws and patching",
             "What the data room says about keeping the target's systems patched: the buyer inherits them on completion")
    proc = pc.get("process") or {}
    if not pc.get("checked"):
        text(s, 0.6, 1.85, 12, 0.5, "Not checked in this run, or its record is damaged: a person checks with the seller",
             size=12, colour=RAG_COLOUR["RED"])
    elif not pc.get("it_read"):
        text(s, 0.6, 1.85, 12, 0.5, "The technology area was not read in this run: the check is incomplete, and a person "
             "checks with the seller", size=12, colour=RAG_COLOUR["RED"])
    colour = {patch_check.GAP: RAG_COLOUR["RED"], patch_check.NOT_MENTIONED: RAG_COLOUR["AMBER"],
              patch_check.NAMED: RAG_COLOUR["AMBER"]}.get(proc.get("status"), RAG_COLOUR["RED"])
    rows = ([[("How updates are installed", NAVY, True), (str(proc.get("status")), colour, True),
              clip(", ".join(proc.get("documents") or []) or "No document", 140)]] if pc.get("checked") else [])
    rows += [[("Patching window", NAVY, True), (f"{r['days']} days: longer than Cyber Essentials' 14", RAG_COLOUR["AMBER"], True),
              clip(r["document"], 140)] for r in pc.get("slow") or []]
    rows += [[(clip(r["product"], 60), NAVY, True),
              (("Support ended " if r["ended"] else "Support ends ") + r["ends"] + f" (as at {pc.get('as_at')})",
               RAG_COLOUR["RED"] if r["ended"]
               else RAG_COLOUR["AMBER"], True), clip(", ".join(r["documents"]), 140)] for r in pc.get("end_of_support") or []]
    rows += [[(r["id"], NAVY, True), ("Check against CISA's catalogue", RAG_COLOUR["AMBER"], True),
              clip(", ".join(r["documents"]), 140)] for r in pc.get("cves") or []]
    ask_y = 2.45
    if rows:
        shown, bottom = table(s, 0.6, 1.8 if pc.get("it_read") else 2.35, [3.4, 4.0, 4.73],
                              ["What", "What the data room shows", "Where (document)"], rows, size=10, min_h=0.44,
                              bottom=4.6)
        ask_y = bottom + 0.3
        if shown < len(rows):
            more(s, bottom, f"+{len(rows) - shown} more line(s): listed in the notes")
            ask_y += 0.3
    asks = pc.get("questions") or []
    if asks and ask_y <= 5.2:
        text(s, 0.6, ask_y, 12.13, 0.3, "Questions for the seller", size=12, bold=True, colour=NAVY)
        listing(s, 0.6, ask_y + 0.35, 12.13, [clip(x, 150) for x in asks], "question(s)", size=10.5, bottom=6.15)
    text(s, 0.6, 6.22, 12.13, 0.46, f"{len(asks)} question(s) for the seller from this check, and the standard "
         "known-exploited-flaws questions asked in every deal. A checklist for the deal's advisers, not legal or security "
         "advice.", size=10, colour=GREY)
    notes(s, ["How this slide is built: code, not AI, from the data room text the shield passed to the agents (never an "
              "HR document, never the buyer's own plans). Sources: CISA, Known Exploited Vulnerabilities (every "
              "organisation urged to prioritise fixing the flaws in the catalogue; US federal agencies must fix them by "
              "each one's due date, BOD 22-01); NCSC, Cyber Essentials: Requirements for IT Infrastructure v3.3 (April "
              "2026): high-risk and critical updates within 14 days of release, unsupported software removed; "
              "Microsoft's lifecycle pages for the end-of-support dates. The code does not hold CISA's catalogue: each "
              "CVE number is for a person to check. " + str(pc.get("coverage") or "") + ". Not legal or security advice."]
          + [f"How updates are installed: {proc.get('status')}"
             + (f" ({', '.join(proc.get('documents') or [])})" if proc.get("documents") else "") + "."]
          + [f"Patching window: {r['days']} days in {r['document']}." for r in pc.get("slow") or []]
          + [f"{r['product']}: {r['said']}; named in {', '.join(r['documents'])}." for r in pc.get("end_of_support") or []]
          + [f"{r['id']}: named in {', '.join(r['documents'])}; a person checks it against CISA's catalogue."
             for r in pc.get("cves") or []]
          + [f"Question for the seller: {x}" for x in asks])

    # 7d. Personal data crossing borders (code: the data room's own words and the deal team's settings)
    dm = deal_map_status(status.get("deal_map")) if isinstance(status.get("deal_map"), dict) else {}
    s = page("Personal data crossing borders",
             "Where the target's personal data goes, and which rule each route falls under: UK, EU and nine more "
             "countries' transfer rules")
    routes = dm.get("routes") or []
    list_y = 2.45
    if not dm.get("checked"):
        text(s, 0.6, 1.85, 12, 0.5, "Not checked in this run, or its record is damaged: a person maps the routes with "
             "the seller", size=12, colour=RAG_COLOUR["RED"])
    else:
        p = dm.get("parties") or {}
        group = dm.get("entities") or []
        text(s, 0.6, 1.62, 12.13, 0.3, clip(f"Seller: {p.get('seller')}"
             + (f", with {len(group)} group companies in {len({e['country'] for e in group})} countries" if group else "")
             + f". Buyer: {p.get('buyer')}. Data room provider: "
             f"{p.get('data_room')}. Buyer's hosting after completion: {p.get('buyer_hosting')}. Set by the deal team, "
             "not the seller.", 190), size=10, colour=GREY)
        colour = {dmap.NEEDS_SAFEGUARD: RAG_COLOUR["RED"], dmap.ADEQUATE_IF: RAG_COLOUR["AMBER"],
                  dmap.UNKNOWN: RAG_COLOUR["AMBER"], dmap.OUTSIDE: RAG_COLOUR["AMBER"],
                  dmap.ALLOWED: RAG_COLOUR["AMBER"], dmap.ADEQUATE: RAG_COLOUR["GREEN"],
                  dmap.INSIDE: RAG_COLOUR["GREEN"]}

        def where(r):
            if not r["documents"]:
                return clip("The deal team's settings" + (f" ({', '.join(r['entities'])})" if r["entities"] else ""), 110)
            marks = (["says a safeguard is missing"] if r["safeguard_missing"] else []) \
                + (["a sentence may say it is not there"] if r["maybe_not"] else [])
            return clip(", ".join(r["documents"]) + (f" ({'; '.join(marks)})" if marks else ""), 110)
        shown, bottom = table(s, 0.6, 2.0, [2.45, 3.45, 3.2, 3.03],
                              ["Route", "What goes", "Rule", "Where it comes from"],
                              [[(clip(f"{r['from']} to " + (r["to"] if r["to"] != "not given" else "a place not given"), 60), NAVY, True),
                                clip(r["what"][0].upper() + r["what"][1:], 90),
                                (clip(r["short"], 80), colour[r["status"]], True), where(r)] for r in routes],
                              size=9.5, min_h=0.36, bottom=5.0)
        list_y = bottom + 0.25
        if shown < len(routes):
            more(s, bottom, f"+{len(routes) - shown} more route(s): listed in the notes")
            list_y += 0.3
        asks = dm.get("questions") or []
        if asks and list_y <= 5.2:
            text(s, 0.6, list_y, 12.13, 0.3, "Questions for the seller", size=12, bold=True, colour=NAVY)
            listing(s, 0.6, list_y + 0.35, 12.13, [clip(x, 260) for x in asks], "question(s)", size=10, bottom=6.15)
    text(s, 0.6, 6.22, 12.13, 0.46, f"{len(dm.get('questions') or [])} question(s) for the seller and "
         f"{len(dm.get('steps') or [])} step(s), in the notes and the handover notes. The code concludes nothing about "
         "whether a transfer is lawful: General Counsel decides. Not legal advice.", size=10, colour=GREY)
    notes(s, ["How this slide is built: code, not AI, from the data room text the shield passed to the agents (never "
              "an HR document: the HR clean team's route is shown, its documents are not read here) and the deal "
              "team's own settings for where the parties are. Rules: UK GDPR and EU GDPR Chapter V. UK adequacy: ICO, "
              "Is the restricted transfer covered by adequacy regulations? (full and partial). EU adequacy: European "
              "Commission, Adequacy decisions. Safeguards: ICO, the UK IDTA and the Addendum, with a transfer risk "
              "assessment; European Commission, Standard Contractual Clauses. Data room disclosure: Taylor Wessing, "
              "Dealing with cross-border transfers and other data protection issues in M&A deals. Rule books for a "
              "seller in Switzerland, Brazil, India, China, Singapore, Japan, South Africa, Nigeria or Kenya, each from "
              "that country's regulator or statute, or a law firm's report of it, read on 10 Dec 2026 (sources in the code and SOURCES.md); any other "
              "seller country is outside this check. "
              + str(dm.get("coverage") or "") + ". Not legal advice."]
          + [f"Group company: {e['name']} ({e['country']})." for e in dm.get("entities") or []]
          + [f"{r['kind']}: {r['from']} to {r['to']}, {r['what']}"
             + (f" ({', '.join(r['entities'])})" if r["entities"] else "")
             + f". {r['rule'] or 'No rule book'}: {r['status']} "
             f"({r['condition']})." + (f" Documents: {', '.join(r['documents'])}." if r["documents"] else "")
             + (f" Names personal data or the people it is about: {', '.join(r['personal_data'])}." if r["personal_data"] else "")
             + (f" Says a safeguard is missing: {', '.join(r['safeguard_missing'])}." if r["safeguard_missing"] else "")
             + (f" Names a safeguard: {', '.join(r['safeguard_named'])}." if r["safeguard_named"] else "")
             + (f" A sentence may say it is not there: {', '.join(r['maybe_not'])}." if r["maybe_not"] else "")
             for r in routes]
          + [f"Problem: {x}" for x in dm.get("problems") or []]
          + [f"Question for the seller: {x}" for x in dm.get("questions") or []]
          + [f"Step: {x}" for x in dm.get("steps") or []])

    # 7d2. Deal-stopping checks: filings and staff consultation (code: the deal team's settings and a rule book)
    fs = pack_filings(status) if isinstance(status.get("filings"), dict) else {}
    s = page("Deal-stopping checks: filings and staff consultation",
             "Who may need to file where, whether completion must wait, and whom to inform or consult: listed for "
             "General Counsel, never decided by code")
    ask_y = 2.45
    if not fs.get("checked"):
        text(s, 0.6, 1.85, 12, 0.5, "Not checked in this run, or its record is damaged: General Counsel lists the "
             "filings and the staff consultation country by country", size=12, colour=RAG_COLOUR["RED"])
    else:
        buyer_only = {r["country"] for r in fs["regimes"] if r["why"].startswith("The buyer is in")}

        def cell(rules, place):
            if not rules:
                return ("Not listed: the buyer's country" if place in buyer_only else "No rule at this level", GREY,
                        False)
            parts, worst = [], "GREEN"
            for r in rules:
                first = r["phases"][0] if r["phases"] else None
                clock = (f" ({first['length']} {first['unit'][:-1] if first['length'] == 1 else first['unit']})"
                         if first else "")
                if r["standing"] == stop_check.MANDATORY and r["kind"] == stop_check.STAFF:
                    label = "Duty: " + r["name"].split(";")[0]
                elif r["standing"] == stop_check.MANDATORY and r["suspensory"] is None and r["kind"] == stop_check.FDI:
                    label, worst = "Needs approval", worst if worst == "RED" else "AMBER"
                elif r["standing"] == stop_check.MANDATORY:
                    label = ("Files, waits" if r["suspensory"] is True else "Files") + clock
                    worst = "RED" if r["suspensory"] is True else ("AMBER" if worst != "RED" else worst)
                elif r["standing"] == stop_check.VOLUNTARY:
                    label, worst = "Voluntary" + clock, worst if worst == "RED" else "AMBER"
                elif r["standing"] == stop_check.NOT_IN_FORCE:
                    label, worst = "Not yet in force", worst if worst == "RED" else "AMBER"
                else:
                    label = "No general rule"
                parts.append(label)
            return (clip("; ".join(parts), 52), RAG_COLOUR[worst] if worst != "GREEN" else GREY, True)
        wider = {"European Union": "EU", "COMESA": "COMESA", "East African Community": "EAC", "ECOWAS": "ECOWAS"}
        order = list(dict.fromkeys(r["country"] for r in fs["regimes"] if r["country"] not in wider))
        rows = [[(clip(c, 24), NAVY, True)] + [cell([r for r in fs["regimes"] if r["country"] == c and r["kind"] == k], c)
                                               for k in stop_check.KINDS] for c in order]
        above = [r for r in fs["regimes"] if r["country"] in wider]  # one row: the EU and the regional regimes

        def wide(kind):
            got = [r for r in above if r["kind"] == kind]
            if not got:
                return ("No rule at this level", GREY, False)
            label, colour, bold = cell(got, "")
            names = ", ".join(dict.fromkeys(wider[r["country"]] + (" FSR" if r["id"] == "EU-FSR" else "") for r in got))
            return (clip(f"{names}: " + ("each in the notes" if len(got) > 1 else label.split(" (")[0].lower()), 48),
                    colour, bold)
        if above:
            rows.append([("EU and regional", NAVY, True)] + [wide(k) for k in stop_check.KINDS])
        nc = fs.get("not_covered") or []
        rows += [[(clip(c, 24), NAVY, True), ("No rule book: local counsel", RAG_COLOUR["AMBER"], True),
                  ("No rule book: local counsel", RAG_COLOUR["AMBER"], True),
                  ("No rule book: local counsel", RAG_COLOUR["AMBER"], True)] for c in nc]
        warn = ([] if fs.get("parties_given") and not fs.get("settings_problems") else
                [("The deal parties file is missing or incomplete" if not fs.get("parties_given") else
                  f"The deal parties file has {len(fs['settings_problems'])} setting(s) that could not be read")
                 + ", so where the group companies and the buyer are is not fully known: rules may be missing. "
                   "Deal team to set it"])
        shown, bottom = table(s, 0.6, 1.62, [2.3, 3.28, 3.28, 3.27],
                              ["Where", "Investment screening, if triggered", "Merger control, if triggered",
                               "Staff information and consultation, if triggered"],
                              rows, size=8.5, min_h=0.235, bottom=5.7 if warn else 6.15)
        ask_y = bottom + 0.12
        if shown < len(rows):
            more(s, bottom, f"+{len(rows) - shown} more place(s): listed in the notes")
            ask_y += 0.3
        found = ([f"Sensitive sectors named: {', '.join(r['sector'] for r in fs['sectors'])}"] if fs["sectors"]
                 else ["No sensitive sector found by the word list: the seller is asked"])
        found += ([f"Staff bodies named: {', '.join(r['body'] for r in fs['staff_bodies'])}"] if fs["staff_bodies"]
                  else ["No works council or union found by the word list: the seller is asked"])
        if warn:  # always drawn: room for it is kept under the table
            text(s, 0.6, ask_y, 12.13, 0.4, warn[0], size=10, bold=True, colour=RAG_COLOUR["RED"])
            ask_y += 0.45
        if ask_y <= 5.55:  # otherwise the lines are in the notes
            listing(s, 0.6, ask_y, 12.13, [clip(x, 150) for x in found], "line(s)", size=10, bottom=6.2)
            ask_y += 0.31 * len(found)  # short lines
        asks = filings_slide_questions(fs)
        if asks and ask_y + 0.2 <= 5.3:
            text(s, 0.6, ask_y + 0.1, 12.13, 0.3, "Questions for the seller (in full in the notes)", size=12,
                 bold=True, colour=NAVY)
            listing(s, 0.6, ask_y + 0.45, 12.13, asks, "question(s)", size=10.5, bottom=6.15)
    text(s, 0.6, 6.22, 12.13, 0.46, "Files, waits: where the rule applies, completion is held until clearance. Each rule read on "
         f"{stop_check.READ} from its regulator or statute (in the notes). A checklist for the deal's advisers, not "
         "legal advice.", size=10, colour=GREY)
    notes(s, ["How this slide is built: code, not AI, from the deal team's settings (where the seller's group companies "
              "and the buyer are) and a fixed rule book read on " + stop_check.READ + " from each regulator or statute; "
              "documents from the data room text the shield passed to the agents (never an HR document, never a "
              "sentence's words). The code lists triggers and waiting periods; General Counsel decides which apply."
              + (" " + str(fs["coverage"]) + "." if fs.get("coverage") else "") + " Not legal advice."]
          + [f"{r['country']}, {r['kind']}: {r['name']} ({r['body']}; {r['standing']}). {r['why']}. Trigger: "
             f"{r['trigger']}." + (" Clock: " + "; ".join(f"{ph['name']} {ph['length']} {ph['unit']} from {ph['from']}"
                                                         for ph in r["phases"]) + "." if r["phases"] else "")
             + (f" {r['note']}." if r["note"] else "") + f" Source: {', '.join(r['sources'])}."
             for r in fs.get("regimes") or []]
          + [f"Sensitive sector: {r['sector']} in {', '.join(r['documents'])}." for r in fs.get("sectors") or []]
          + [f"Staff body: {r['body']} in {', '.join(r['documents'])}." for r in fs.get("staff_bodies") or []]
          + [f"No rule book here yet: {c}." for c in fs.get("not_covered") or []]
          + [f"Deal parties file: {x}." for x in fs.get("settings_problems") or []]
          + ([] if fs.get("parties_given") else ["The deal parties file is missing or incomplete: rules may be missing."])
          + [f"Question for the seller: {x}" for x in fs.get("questions") or []]
          + [f"Step: {x}" for x in fs.get("steps") or []])

    # 7e. Questions and answers with the seller (code: the request list, the seller's answers, follow-ups)
    qd = status.get("qa") if isinstance(status.get("qa"), dict) else {}
    s = page("Questions and answers with the seller",
             "The request list and the seller's answers, round by round: code says what kind of answer came back, a person reads it")
    if not qd.get("checked") and status.get("phase") in PHASES[2:]:
        text(s, 0.6, 1.85, 12, 0.5, "Questions and answers with the seller are a due diligence step: none in this phase",
             size=12, colour=GREY)
    elif not qd.get("checked"):
        text(s, 0.6, 1.85, 12, 0.5, "No questions this run: a person checks the request list", size=12, colour=GREY)
    else:
        trows = qd.get("topics") or []
        shown, bottom = table(s, 0.6, 1.8, [2.9, 1.55, 0.95, 1.25, 1.1, 1.88, 1.25, 1.25],
                              ["Topic", "Clean team", "Asked", "Answered", "Flagged", "Not answered or declined",
                               "Withdrawn", "Open now"],
                              [[(t["topic"][0].upper() + t["topic"][1:], NAVY, True), {**WORKSTREAM, "change": "Change", "value": "Value"}.get(t["area"], t["area"]),
                                str(t["asked"]), str(t["answered"]),
                                (str(t["flagged"]), RAG_COLOUR["AMBER"] if t["flagged"] else GREY, bool(t["flagged"])),
                                (str(t["not_answered"]), RAG_COLOUR["AMBER"] if t["not_answered"] else GREY, bool(t["not_answered"])),
                                str(t["withdrawn"]), str(t["open"])] for t in trows], size=10, min_h=0.4, bottom=4.6)
        if shown < len(trows):
            more(s, bottom, f"+{len(trows) - shown} more topic(s): listed in the notes")
        lines = [f"{qd.get('open', 0)} question(s) open now, up to round {qd.get('round', 0)}. Follow-ups go to answers that are "
                 "missing, declined or point to a document not in the data room, up to three rounds."]
        lines += [f"Follow-up {q['id']}: {q['topic']}, round {q['round']}" for q in qd.get("open_questions") or []
                  if isinstance(q, dict) and q.get("round", 1) > 1]
        if qd.get("escalated"):
            lines.append(f"{len(qd['escalated'])} still open after three rounds: a person takes it up with the seller")
        lines += [f"Check: {p}" for p in qd.get("problems") or []]
        listing(s, 0.6, min(bottom + 0.35, 4.95), 12.13, [clip(x, 160) for x in lines], "line(s)", size=10.5, bottom=6.15)
    text(s, 0.6, 6.22, 12.13, 0.46, "The ledger keeps each answer's fingerprint, never its words. Key people questions ask "
         "for roles, and ask the seller to send names to the HR clean team only.", size=10, colour=GREY)
    notes(s, ["How this slide is built: code, not AI. The request list comes from the gaps this run found and from sourced "
              "standard questions (data/requests/standard_questions.yaml): shadow AI (Mayer Brown, AI: The Next Frontier of "
              "PE Deal Risk), culture (McKinsey, Why managing culture is critical for value creation in M&A) and key people "
              "(Bain, Human due diligence). After an answer, follow-up questions are asked (Intralinks, Q&A for buyers). "
              "Answers never reach a model."] +
          [f"{t['topic']}: asked {t['asked']}, answered {t['answered']}, flagged {t['flagged']}, not answered or declined "
           f"{t['not_answered']}, withdrawn {t['withdrawn']}, open {t['open']}." for t in qd.get("topics") or []] +
          [f"Open question {q['id']} ({q['area']}, round {q['round']}): {q['question']}" for q in qd.get("open_questions") or []])

    # 8. Risks and disputes
    s = page("Top risks and disputes", "Highest first; both sides shown where departments disagree")
    text(s, 0.6, 1.8, 7, 0.35, "Top risks", size=14, bold=True, colour=NAVY)
    y = 2.25
    for f in status["risks"] or []:
        rag = SEVERITY_RAG.get(f["severity"], "GREEN")
        rect(s, 0.6, y, 7.4, 0.8, ZEBRA)
        rect(s, 0.6, y, 0.06, 0.8, RAG_COLOUR[rag])
        chip(s, 0.8, y + 0.22, rag, f["severity"], w=1.0)
        text(s, 1.95, y + 0.06, 5.95, 0.75, [clip(f"{ws_name(f['department'])}: {f['issue']}", 85)] +
             ([clip(f["why_it_matters"], 85)] if f.get("why_it_matters") else []), size=11)
        y += 0.9
    if not status["risks"]:
        text(s, 0.6, y, 7, 0.5, "No risks found", size=14)
    text(s, 8.4, 1.8, 4.3, 0.35, "Disputes", size=14, bold=True, colour=NAVY)
    rect(s, 8.4, 2.25, 4.33, 4.45, ZEBRA)
    rect(s, 8.4, 2.25, 0.06, 4.45, RAG_COLOUR["AMBER"])
    entries = [clip(f"{d['id']} raised by {ws_name(d['raised_by'])}: {d['finding']}. " +
                    " ".join(f"{ws_name(c['from'])} challenges: {c['comment']}" for c in d["challenges"]), 170)
               for d in status["disputes"]]
    if entries:
        listing(s, 8.55, 2.38, 4.1, entries, "dispute(s)", size=10.5, bottom=6.6)
    else:
        text(s, 8.62, 2.38, 4.0, 0.4, "None this week", size=11)
    notes(s, source_lines(status["risks"]) + ["Disputes:"] + [
        f"{d['id']} raised by {ws_name(d['raised_by'])}: {d['finding']}. " + " ".join(
            f"{ws_name(c['from'])} challenges: {c['comment']}" for c in d["challenges"]) for d in status["disputes"]] + [
        f"{c['from']} challenge to {d['id']}: {c.get('document', '')}: \"{c.get('quote', '')}\""
        for d in status["disputes"] for c in d["challenges"]])

    # 9. What changed and next steps
    s = page("What changed and next steps", "Compared with the last report")
    text(s, 0.6, 1.8, 5.8, 0.35, "What changed", size=14, bold=True, colour=NAVY)
    text(s, 6.9, 1.8, 5.8, 0.35, "Next steps", size=14, bold=True, colour=NAVY)
    rect(s, 0.6, 2.2, 5.8, 0.02, RULE)
    rect(s, 6.9, 2.2, 5.83, 0.02, RULE)
    steps = status["next_steps"]
    body, final = steps[:-1], steps[-1]  # the sign-off step always closes the slide, in its own box
    listing(s, 6.9, 2.35, 5.8, [clip(x, 120) for x in body], "step(s)", bottom=5.75)
    sign_off(s, 6.9, 5.85, 5.83, 0.85, final)
    changes = status["changes"]
    listing(s, 0.6, 2.35, 5.8, [clip(x, 120) for x in changes], "change(s)", bottom=6.85)
    notes(s, ["Changes compare findings and workstream colours with the previous report's saved status.",
              f"Flags raised in this run: {status['flags']}.", "All changes:"] + changes + ["All next steps:"] + steps)

    for n, slide in enumerate(pages[1:], start=2):  # page numbers, cover excluded
        text(slide, 12.0, 7.03, 0.73, 0.3, str(n), size=8.5, colour=GREY, align=PP_ALIGN.RIGHT)
    prs.save(path)
    return path


def save_status(status: dict, path: str) -> None:
    with open(path, "w", encoding="utf-8") as f:
        json.dump(status, f, indent=2, ensure_ascii=False)
