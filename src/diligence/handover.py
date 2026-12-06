"""Handover note for each workstream: what a person taking over from the agent needs to know.

No AI writes this either. It arranges what the run holds: the documents the agent read, its open items
with proposed owners and stages, the integration actions the agent proposed, disputes, strengths, and how
many of its findings were rejected or flagged. HR document names and HR wording that may carry personal
data are held back, as in the status deck.
"""
from src.diligence.agents import CHECKLISTS
from src.diligence.status_deck import PROPOSED_OWNER, flags_for, ws_name


def _strings(value) -> list:
    return [v for v in value if isinstance(v, str)] if isinstance(value, (list, tuple)) else []


def build_handover(status: dict, record: dict) -> str:
    """Markdown: one section per workstream, in the order of the status deck."""
    read = record.get("documents_read") if isinstance(record.get("documents_read"), dict) else {}
    rejected = [r for r in _list(record.get("rejected_findings")) if isinstance(r, dict)]
    flags = _strings(record.get("security_flags"))
    lines = [f"# Workstream handover notes: {status['deal']}", "",
             f"Run date {status['date']}. Phase: {status.get('phase', 'Due diligence')}. "
             + (f"{status['source_label']}. " if status.get("source_label") else "")
             + "Nothing here is final until a person signs off the run. Owners are proposed role titles; "
             "stages and integration actions are the agents' proposals.", ""]
    for w in status["workstreams"]:
        d = w["department"]
        open_items = [t for t in status["tracker"] if ws_name(d) == t["workstream"]]
        good = [g for g in status["strengths"] if g["department"] == d]
        disputes = [x for x in status["disputes"] if x["raised_by"] == d]
        docs = _strings(read.get(d))
        docs = [f"{len(docs)} HR document(s) (names held back: HR clean team)"] if d == "hr" and docs else docs
        lines += [f"## {w['name']}: {w['rag']}", "",
                  f"- **Proposed owner:** {PROPOSED_OWNER.get(d, 'Steering committee')}",
                  "- **What the agent read:** " + ("; ".join(docs) if docs else "no documents recorded for this run"),
                  "- **What the agent was asked to check:** " + "; ".join(CHECKLISTS.get(d, [])),
                  "- **Still to confirm:** the agent read only the documents above. A checklist item with no finding "
                  "may simply not be covered by them, so a person should confirm each one."]
        lines += ["", "**Open items, most urgent first**", ""]
        lines += [f"- {t['id']} (score {t['urgency']}, {t['severity']}, {t['needed_by']}, {t['status']}): "
                  f"{t['issue'].rstrip('.')}. Proposed integration action: {t['integration_note'].rstrip('.')}."
                  for t in open_items] or ["- None"]
        if disputes:
            lines += ["", "**Disputed by another department**", ""]
            lines += [f"- {x['id']}: {x['finding'].rstrip('.')}. " + " ".join(
                f"{ws_name(c.get('from', ''))} challenges: {c.get('comment', '')}"
                for c in x["challenges"]) for x in disputes]
        lines += ["", "**In good shape**", ""] + ([f"- {g.get('id', '')} {g['issue'].rstrip('.')}".replace("-  ", "- ")
                                                  for g in good] or ["- Nothing reported"])
        mine_rejected = sum(r.get("department") == d for r in rejected)
        lines += ["", f"**For the reviewer:** {mine_rejected} rejected finding(s) or response(s), "
                  f"{len(flags_for(d, flags))} flag(s) from this workstream's agent. Each is listed with its reason "
                  "in the run record.", ""]
    change_rows = status.get("readiness") or []
    if change_rows:
        docs = _strings(read.get("change"))
        lines += ["## Readiness for change (change agent)", "",
                  "- **What the agent read:** " + ("; ".join(docs) if docs else "no documents recorded for this run"),
                  "- Five readiness questions, this project's own method built on research by Armenakis and colleagues "
                  "(1993) and Holt and colleagues (2007). A rating appears only with a quote from the change area; otherwise "
                  "it is not yet known. A person checks each rating against its quote.", ""]
        lines += [f"- **{r['factor']}** ({r['question']}): {r['rating']}. {r['evidence'].rstrip('.')}."
                  + (f" Source: {r['document']}: \"{r['quote']}\"" if r.get("quote") else "") for r in change_rows]
        stops = (status.get("roadmap") or {}).get("stops") or []
        if stops:
            lines += ["", "**Milestones**", ""]
            lines += [f"- {x['milestone']}: {x['date']}, {x['open']} open item(s)"
                      + (f". Source: {x['source']['document']}: \"{x['source']['quote']}\"" if x.get("source") else "")
                      for x in stops]
        lines += ["", f"**For the reviewer:** {sum(r.get('department') == 'change' for r in rejected)} rejected item(s), "
                  f"{len(flags_for('change', flags))} flag(s) from the change agent.", ""]
    return "\n".join(lines).rstrip() + "\n"


def _list(value) -> list:
    return list(value) if isinstance(value, (list, tuple)) else []


def write_handover(status: dict, record: dict, path: str) -> str:
    with open(path, "w", encoding="utf-8") as f:
        f.write(build_handover(status, record))
    return path
