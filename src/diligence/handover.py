"""Handover note for each workstream: what a person taking over from the agent needs to know.

No AI writes this either. It arranges what the run holds: the documents the agent read, its open items
with proposed owners and stages, the integration actions the agent proposed, disputes, strengths, and how
many of its findings were rejected or flagged. HR document names and HR wording that may carry personal
data are held back, as in the status deck.
"""
import re

from src.diligence.agents import CHECKLISTS
from src.diligence.status_deck import (PROPOSED_OWNER, _uk_staff, deal_terms_file, deal_type_status, flags_for,
                                       pack_filings, ws_name)
from src.diligence.shield import origin_line
from src.guardrails.guardrails import APPROVAL_NOTICE


_MARKDOWN = re.compile(r"([\\`*_\[\]()#!<>|~])")
RAW_KEYS = {"url"}  # code-written links from the AI-law rulebook stay clickable


def _md(text: str) -> str:
    """Model-written and document text, made inert in Markdown (independent check, 7 Dec 2026): one line, and every
    character Markdown or HTML acts on escaped, so it cannot add a link, an image, a heading or a tag."""
    return _MARKDOWN.sub(r"\\\1", " ".join(text.split()))


def _safe(value, key=None):
    """Every string in the run's status and record, made inert, except the rulebook's own links."""
    if isinstance(value, str):
        return value if key in RAW_KEYS else _md(value)
    if isinstance(value, dict):
        return {k: _safe(v, k) for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return [_safe(v, key) for v in value]
    return value


def _strings(value) -> list:
    return [v for v in value if isinstance(v, str)] if isinstance(value, (list, tuple)) else []


def build_handover(status: dict, record: dict) -> str:
    """Markdown: one section per workstream, in the order of the status deck. Everything from the run is escaped."""
    # the deal-stopping record is checked as it came, before escaping changes its text for display
    stops_ok = isinstance(status, dict) and isinstance(status.get("filings"), dict) \
        and pack_filings(status)["checked"] is True
    # build D's record too: a status saved and edited by hand shows as damaged, not as written
    deal_ok = isinstance(status, dict) and isinstance(status.get("deal_type"), dict) \
        and deal_type_status(status["deal_type"],
                             status.get("value") if isinstance(status.get("value"), list) else None,
                             status["filings"].get("timeline") if isinstance(status.get("filings"), dict)
                             and status["filings"].get("checked") is True else None,
                             deal_terms_file(), status.get("phase", "Due diligence"),
                             _uk_staff(status["filings"]) if isinstance(status.get("filings"), dict)
                             and status["filings"].get("checked") is True else None).get("checked") is True
    status, record = _safe(status), _safe(record)
    read = record.get("documents_read") if isinstance(record.get("documents_read"), dict) else {}
    rejected = [r for r in _list(record.get("rejected_findings")) if isinstance(r, dict)]
    flags = _strings(record.get("security_flags"))
    lines = [f"# Workstream handover notes: {status['deal']}", "",
             f"Run date {status['date']}. Phase: {status.get('phase', 'Due diligence')}. "
             + (f"{status['source_label']}. " if status.get("source_label") else "")
             + "Nothing here is final until a person signs off the run. Owners are proposed role titles; "
             "stages and integration actions are the agents' proposals.", "", APPROVAL_NOTICE, ""]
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
                  "- **What the agent was asked to check:** " + "; ".join(CHECKLISTS.get(d, []) + [
                      f"{a.get('item')} (added {a.get('decided_on')}, approved by {a.get('decided_by')})"
                      for a in ((record.get("checklist_additions") or {}).get(d) or []) if isinstance(a, dict)]),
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
        closed = [c for c in status.get("closed_by_reviewer") or [] if isinstance(c, dict) and c.get("workstream") == ws_name(d)]
        if closed:
            lines += ["", "**Closed by the reviewer in an earlier run** (found again, in the same unchanged document)", ""]
            lines += [f"- {c['id']} ({c['severity']}): {str(c['issue']).rstrip('.')}. {str(c['decision']).capitalize()}, "
                      f"{c['decided_by']}, {c['decided_on']}: {str(c['reason']).rstrip('.')}." for c in closed]
        lines += ["", "**In good shape**", ""] + ([f"- {g.get('id', '')} {g['issue'].rstrip('.')}".replace("-  ", "- ")
                                                  for g in good] or ["- Nothing reported"])
        stamped = [f for f in status.get("findings") or [] if isinstance(f, dict) and f.get("department") == d
                   and isinstance(f.get("provenance"), dict)]
        if stamped:
            lines += ["", "**Where each finding came from** (set by code, never by the agent)", ""]
            lines += [_provenance_line(f) for f in stamped]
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
    routing = status.get("routing") if isinstance(status.get("routing"), dict) else {}
    log = [e for e in routing.get("log") or [] if isinstance(e, dict)]
    if log:
        lines += ["## Need-to-know routing (routing agent and counsel's protocol)", "",
                  "- The routing agent proposes who else needs to know each finding and why. Counsel's protocol, enforced "
                  "in code, decides. Deal-critical findings, and anything outside the protocol, wait for the gatekeeper. "
                  "This is the audit trail: every route sent, held or refused, and why.", ""]
        lines += [f"- {e.get('id', '')} to {ws_name(e.get('department', '')) if e.get('department') else '(nowhere)'}: "
                  f"{e.get('decision', '')}. Decided by: {e.get('by', '')}. Why: {str(e.get('why', '')).rstrip('.')}." for e in log]
        lines += [""]
    law = [r for r in status.get("ai_law") or [] if isinstance(r, dict)]
    if law:
        lines += ["## AI in the company: what the law may require (code, from a fixed rulebook)", "",
                  "- Each rule is fixed, cites its source and is triggered only by the words of the finding's quote. "
                  "Conditions are for a person to confirm. It covers only the AI the agents found. Not legal advice.",
                  "- " + str(status.get("ai_law_coverage") or "") + ".", ""]
        for r in law:
            lines.append(f"- **{r.get('id', '')} {str(r.get('use', '')).rstrip('.')}.** Source: {r.get('document', '')}: "
                         f"\"{r.get('quote', '')}\"")
            lines += [f"  - {x['rule']}. {x['source']}, from {x['applies_from']}. Condition: {x['condition']}. {x['url']}"
                      for x in r.get("rules") or []] or ["  - No rule in the register matched: a person checks."]
            lines.append(f"  - Where this AI came from: {origin_line(r.get('origin'))} (each kept only if the "
                         "quoted document says it).")
            if r.get("fria"):
                lines.append(f"  - Impact assessment (Article 27): {r['fria']}.")
        lines += [""]
        questions = _strings(status.get("seller_questions"))
        if questions:
            lines += ["**Questions for the seller** (where the data room does not say where an AI system came from)", ""]
            lines += [f"- {q}" for q in questions] + [""]
    estate = [r for r in status.get("ai_estate") or [] if isinstance(r, dict)]
    if estate:
        lines += ["## The AI the buyer inherits (code, not AI)", "",
                  "- Every AI system the findings name, joined across departments: how it came into the company, what "
                  "the data room lacks for it, and what the buyer's own integration plan and value documents name near it, for "
                  "General Counsel to confirm. "
                  "Each test is a fixed rule on the documents' own words; a person confirms each row. Not legal advice.",
                  "- " + str(status.get("ai_estate_coverage") or "") + ".", ""]
        for r in estate:
            lines.append(f"- **{r.get('system', '')}**" + (f" (also called {', '.join(_strings(r.get('also_called')))})"
                                                           if r.get("also_called") else "")
                         + (f" (runs on {', '.join(_strings(r.get('parts')))})" if r.get("parts") else "")
                         + f": found by {', '.join(ws_name(d) for d in _strings(r.get('departments')))}.")
            lines += [f"  - Finding: {e}" for e in _strings(r.get("evidence"))]
            lines.append(f"  - How it came in: {'; '.join(_strings(r.get('came_in'))) or 'not in the documents'}.")
            lines.append(f"  - Where it came from: {origin_line(r.get('origin'))}.")
            lines.append(f"  - Law that may apply: {'; '.join(_strings(r.get('law'))) or 'no rule matched'}.")
            lines += [f"  - Missing: {g}." for g in _strings(r.get("gaps"))]
            lines += [f"  - {x}." for x in _strings(r.get("integration"))]
            if r.get("value_case"):
                lines.append(f"  - The deal's value documents name it ({', '.join(_strings(r.get('value_case')))}).")
        unnamed = _strings(status.get("ai_estate_unnamed"))
        if unnamed:
            lines.append(f"- AI findings not tied to a named system: {', '.join(unnamed)}.")
        for u in status.get("ai_estate_unreviewed") or []:
            if isinstance(u, dict):
                lines.append(f"- Read {u.get('document', '')}: {u.get('sentences', 0)} sentence(s) mention AI that no finding quotes.")
        lines += [""]
    pc = status.get("patching") if isinstance(status.get("patching"), dict) else {}
    if "patching" in status:
        lines += ["## Known exploited flaws and patching (code, not AI)", ""]
        if not pc.get("checked"):
            lines += ["- Not checked in this run, or its record is damaged: a person checks with the seller.", ""]
        else:
            proc = pc.get("process") if isinstance(pc.get("process"), dict) else {}
            lines += ["- What the data room says about keeping the target's systems patched, products whose maker's "
                      "support has ended, and CVE numbers for a person to check against CISA's Known Exploited "
                      "Vulnerabilities catalogue (the code does not hold the catalogue). Cyber Essentials v3.3 sets 14 "
                      "days for high-risk and critical updates. Not legal or security advice.",
                      "- " + str(pc.get("coverage") or "") + "."]
            if not pc.get("it_read"):
                lines.append("- **The technology area was not read in this run:** the check is incomplete; a person "
                             "checks with the seller.")
            lines.append(f"- **How updates are installed:** {proc.get('status')}"
                         + (f" ({', '.join(_strings(proc.get('documents')))})" if proc.get("documents") else "") + ".")
            for r in pc.get("slow") or []:
                if isinstance(r, dict):
                    lines.append(f"- **Patching window:** {r.get('days')} days in {r.get('document')}.")
            for r in pc.get("end_of_support") or []:
                if isinstance(r, dict):
                    lines.append(f"- **{r.get('product')}** in {', '.join(_strings(r.get('documents')))}: {r.get('said')}.")
            for r in pc.get("cves") or []:
                if isinstance(r, dict):
                    lines.append(f"- **{r.get('id')}** in {', '.join(_strings(r.get('documents')))}: a person checks it "
                                 "against CISA's catalogue.")
            questions = _strings(pc.get("questions"))
            if questions:
                lines += ["", "Questions for the seller from this check:"] + [f"- {x}" for x in questions]
            lines.append("")
    q = status.get("quantum") if isinstance(status.get("quantum"), dict) else {}
    if "quantum" in status and not q.get("checked"):
        lines += ["## The encryption the buyer inherits (code, not AI)", "",
                  "- Not checked in this run, or its record is damaged: a person checks with the seller.", ""]
    if q.get("checked"):
        lines += ["## The encryption the buyer inherits (code, not AI)", "",
                  "- Where the target's encryption must change, and by when: every method the data room names, against "
                  "NIST's dates (NIST IR 8547, final: public-key methods deprecated after 2030 and disallowed after 2035), "
                  "and the NCSC milestones (discovery and an initial plan by 2028, the highest-priority moves by 2031, "
                  "all systems by 2035). A person confirms each line. Not legal or security advice.",
                  "- " + str(q.get("coverage") or "") + ".", ""]
        if not q.get("it_read"):
            lines.append("- **The technology area was not read in this run:** the check is incomplete; a person checks "
                         "with the seller.")
        for r in q.get("methods") or []:
            if isinstance(r, dict):
                lines.append(f"- **{r.get('method', '')}** (named as {', '.join(_strings(r.get('named_as'))) or r.get('method', '')}) "
                             f"in {', '.join(_strings(r.get('documents')))}: "
                             + (f"NIST deprecated after {r['deprecated_after']}, disallowed after {r['disallowed_after']}."
                                if r.get("deprecated_after") else
                                f"NIST disallowed in validated modules after {r['disallowed_after']}."
                                if r.get("disallowed_after") else
                                f"{r.get('status_note') or 'not in NIST IR 8547 tables: a person confirms its status'}.")
                             + (" A sentence may say it is retired: a person confirms." if r.get("maybe_retired") else "")
                             + (" The name may not be about encryption: a person confirms."
                                if r.get("maybe_not_encryption") else ""))
        if not q.get("methods") and q.get("it_read"):
            lines.append("- No public-key method named in the data room: a person checks with the seller.")
        for label, key in (("Encryption inventory", "inventory"), ("Post-quantum plan", "plan")):
            v = q.get(key) if isinstance(q.get(key), dict) else {}
            lines.append(f"- **{label}:** {v.get('status', 'not checked in this run')}"
                         + (f" ({', '.join(_strings(v.get('documents')))})" if v.get("documents") else "")
                         + (f"; date(s) after 2035: {', '.join(str(y) for y in v.get('after_2035') or [])}"
                            if v.get("after_2035") else "") + ".")
        if q.get("claims"):
            lines.append(f"- **Quantum-safe claim naming no standard:** {', '.join(_strings(q.get('claims')))}.")
        questions = _strings(q.get("questions"))
        if questions:
            lines += ["", "**Encryption questions for the seller**", ""] + [f"- {x}" for x in questions]
        lines += [""]
    dm = status.get("deal_map") if isinstance(status.get("deal_map"), dict) else {}
    if "deal_map" in status and not dm.get("checked"):
        lines += ["## Personal data crossing borders (code, not AI)", "",
                  "- Not checked in this run, or its record is damaged: a person maps the routes with the seller.", ""]
    if dm.get("checked"):
        p = dm.get("parties") if isinstance(dm.get("parties"), dict) else {}
        lines += ["## Personal data crossing borders (code, not AI)", "",
                  "- Where the target's personal data goes across borders, and which rule each route falls under (UK and "
                  "EU GDPR Chapter V: adequacy, a safeguard such as the IDTA, the Addendum or standard contractual "
                  f"clauses, or an exception; and the rule books for {_books()} more seller countries). The code concludes nothing about whether a transfer is lawful: General "
                  "Counsel decides. Not legal advice.",
                  f"- Where the parties are (set by the deal team): seller {p.get('seller')}, buyer {p.get('buyer')}, data "
                  f"room provider {p.get('data_room')}, buyer's hosting after completion {p.get('buyer_hosting')}.",
                  *([f"- The seller's group companies (each sends its own people's data): "
                     + "; ".join(f"{e.get('name')} ({e.get('country')})" for e in dm.get("entities")
                                 if isinstance(e, dict)) + "."] if dm.get("entities") else []),
                  "- " + str(dm.get("coverage") or "") + ".", ""]
        for r in dm.get("routes") or []:
            if isinstance(r, dict):
                lines.append(f"- **{r.get('from')} to {r.get('to')}** ({r.get('kind')}): {r.get('what')}"
                             + (f" ({', '.join(_strings(r.get('entities')))})" if r.get("entities") else "") + ". "
                             f"{r.get('rule') or 'No rule book'}: {r.get('status')} ({r.get('condition')})."
                             + (f" Documents: {', '.join(_strings(r.get('documents')))}." if r.get("documents") else "")
                             + (f" Says a safeguard is missing: {', '.join(_strings(r.get('safeguard_missing')))}."
                                if r.get("safeguard_missing") else "")
                             + (f" A sentence may say it is not there: {', '.join(_strings(r.get('maybe_not')))}."
                                if r.get("maybe_not") else ""))
        lines += [f"- Problem: {x}" for x in _strings(dm.get("problems"))]
        questions = _strings(dm.get("questions"))
        if questions:
            lines += ["", "**Data transfer questions for the seller**", ""] + [f"- {x}" for x in questions]
        lines += [""]
    fs = status.get("filings") if stops_ok else {}  # checked again above, on the record as it came
    if True:  # always shown: a missing record reads as not checked, never as nothing to file
        lines += ["## Deal-stopping checks: filings and staff consultation (code, not AI)", ""]
        if not fs.get("checked"):
            lines += ["- Not checked in this run, or its record is damaged: General Counsel lists the filings and the "
                      "staff consultation country by country.", ""]
        else:
            lines += ["- Foreign investment screening, merger control and staff information and consultation for each "
                      "country a group company is in, the buyer's own merger control, and the EU and regional rules, each "
                      "from its regulator or statute. The code lists triggers and waiting periods; it never decides "
                      "that a filing applies. Not legal advice.",
                      *([] if fs.get("parties_given") and not fs.get("settings_problems") else
                        ["- The deal parties file is missing or incomplete, or has settings that could not be read, so "
                         "where the seller's group companies and the buyer are is not fully known: rules may be missing. "
                         "Deal team to set it; General Counsel lists the filings."]),
                      *[f"- Deal parties file: {x}." for x in fs.get("settings_problems") or []],
                      "- " + str(fs.get("coverage") or "") + ".", ""]
            for r in fs.get("regimes") or []:
                if not isinstance(r, dict):
                    continue
                clock = "; ".join(f"{ph.get('name')}: {ph.get('length')} {ph.get('unit')} from {ph.get('from')}"
                                  for ph in r.get("phases") or [] if isinstance(ph, dict))
                wait = {True: "completion waits for clearance", False: "completion need not wait"}.get(
                    r.get("suspensory"), "whether completion must wait: a person checks")
                lines.append(f"- **{r.get('country')}, {r.get('kind')}: {r.get('name')}** ({r.get('body')}; "
                             f"{r.get('standing')}; {wait}). {r.get('why')}. Trigger: {r.get('trigger')}."
                             + (f" Clock: {clock}." if clock else "")
                             + (f" {r.get('note')}." if r.get("note") else "")
                             + f" Source: {', '.join(_strings(r.get('sources')))} (read {r.get('read')}).")
            for r in fs.get("sectors") or []:
                if isinstance(r, dict):
                    lines.append(f"- **Sensitive sector named:** {r.get('sector')} in "
                                 f"{', '.join(_strings(r.get('documents')))}.")
            for r in fs.get("staff_bodies") or []:
                if isinstance(r, dict):
                    lines.append(f"- **Staff body named:** {r.get('body')} in {', '.join(_strings(r.get('documents')))}"
                                 + (f" (a sentence may say there is none: {', '.join(_strings(r.get('maybe_not')))})"
                                    if r.get("maybe_not") else "") + ".")
            if fs.get("not_covered"):
                lines.append(f"- **No rule book here yet:** {', '.join(_strings(fs.get('not_covered')))}: local counsel "
                             "checks.")
            questions = _strings(fs.get("questions"))
            if questions:
                lines += ["", "**Deal-stopping questions for the seller**", ""] + [f"- {x}" for x in questions]
            lines += [""]
    qd = status.get("qa") if isinstance(status.get("qa"), dict) else {}
    if qd.get("checked"):
        lines += ["## Questions and answers with the seller (code, not AI)", "",
                  "- Code builds the request list, reads the seller's answers from the Q&A export, and asks follow-ups for "
                  "answers that are missing, declined or point to a document not in the data room, up to three rounds. It "
                  "says only what kind of answer came back; each workstream lead reads the answers.", ""]
        for t in qd.get("topics") or []:
            if isinstance(t, dict):
                lines.append(f"- **{t.get('topic', '')}** ({t.get('area', '')}): asked {t.get('asked', 0)}, answered "
                             f"{t.get('answered', 0)}, flagged {t.get('flagged', 0)}, not answered or declined "
                             f"{t.get('not_answered', 0)}, withdrawn {t.get('withdrawn', 0)}, open {t.get('open', 0)}.")
        if qd.get("escalated"):
            lines.append(f"- **Still open after three rounds** (a person takes it up with the seller): "
                         f"{', '.join(_strings(qd.get('escalated')))}.")
        open_qs = [q for q in qd.get("open_questions") or [] if isinstance(q, dict)]
        if open_qs:
            lines += ["", "**Open questions for the seller, by clean team**", ""]
            for area in sorted({q.get("area", "") for q in open_qs}):
                lines.append(f"- *{area}*")
                lines += [f"  - {q.get('id', '')} (round {q.get('round', '')}): {q.get('question', '')}"
                          for q in open_qs if q.get("area") == area]
        lines += [""]
    shield = status.get("shield") if isinstance(status.get("shield"), dict) else {}
    if shield.get("documents"):
        def listed(key):
            return "; ".join(_strings(shield.get(key))) or "none"
        lines += ["## Data room shield (code, not AI)", "",
                  f"- **Documents fingerprinted:** {shield['documents']} (SHA-256 of each document as the data room served it). "
                  "Keep this run's fingerprints as the baseline for the next run.",
                  "- **Compared with an earlier run:** " + ("yes" if shield.get("baseline_compared") else
                                                         "no baseline given: this run becomes the first review"),
                  f"- **Changed since first reviewed:** {listed('changed')}",
                  f"- **Removed since first reviewed:** {listed('removed')}",
                  f"- **Added since first reviewed:** {listed('added')}",
                  f"- **Withheld from the agents (text that tries to instruct the AI, or a file not read: unsafe, or a "
                  f"type the reader does not check):** {listed('withheld')}"]
        hidden = [h for h in shield.get("hidden") or [] if isinstance(h, dict)]
        lines.append("- **Text a person would not see on the page (the agents read only the visible text):** "
                     + ("" if hidden else "none"))
        for h in hidden:
            for e in h.get("evidence") or []:
                if isinstance(e, dict):
                    lines.append(f"  - {h.get('document', '')}: {e.get('kind', '')}, {e.get('where', '')}: {e.get('text', '')}")
        ocr = [o for o in shield.get("read_by_ocr") or [] if isinstance(o, dict)]
        if ocr:
            lines.append("- **Read from a picture of the page by OCR (figures there may be misread; check against the "
                         "page):** " + "; ".join(f"{o.get('document', '')}, page {', '.join(str(p) for p in o.get('pages') or [])}"
                                                for o in ocr))
        lines.append("")
    value_rows = [v for v in status.get("value") or [] if isinstance(v, dict)]
    if value_rows or read.get("value"):
        docs = _strings(read.get("value"))
        lines += ["## Value tracking (value agent)", "",
                  "- **What the agent read:** " + ("; ".join(docs) if docs else "no documents recorded for this run"),
                  "- Each benefit, target and due date is quoted from the deal value case. A status appears only where an "
                  "integration status report quotes it; otherwise it is not yet reported. Where two reports disagree, "
                  "both are shown and a person decides.",
                  "- **Money, in plain English:** " + str((status.get("value_summary") or {}).get("sentence") or
                                                         "no value case yet") + " Only sums quoted from the documents are added up.", ""]
        lines += [f"- **{v['benefit']}**: {v['target'].rstrip('.')}, due {v['due']}. Status: {v['status']}."
                  + (f" {v['evidence'].rstrip('.')}." if v.get("evidence") else "")
                  + (f" Target source: {v['document']}: \"{v['quote']}\"" if v.get("quote") else "")
                  + (f" Status source: {v['status_document']}: \"{v['status_quote']}\"" if v.get("status_quote") else "")
                  + (f" Conflicting source: {v['other_document']}: \"{v['other_quote']}\"" if v.get("other_quote") else "")
                  for v in value_rows]
        owners = [o for o in status.get("handover") or [] if isinstance(o, dict)]
        if owners:
            lines += ["", "**Handover to business as usual: what each proposed owner takes on**", ""]
            lines += [f"- {o['owner']}: {o['open']} open item(s), {o['high']} high, top score {o['top']} "
                      f"({', '.join(o['ids'])})" for o in owners]
        lines += ["", f"**For the reviewer:** {sum(r.get('department') == 'value' for r in rejected)} rejected item(s), "
                  f"{len(flags_for('value', flags))} flag(s) from the value agent.", ""]
    dt = status.get("deal_type") if isinstance(status.get("deal_type"), dict) else None
    if dt is not None:
        lines += ["## Deal type, TSA exits and forecasts (code, from the deal team's terms)", ""]
        if not deal_ok or not dt.get("checked"):
            lines += ["- Not built in this run, or its record is damaged: the deal team sets its terms and a rerun "
                      "rebuilds it." + (" Damaged: " + "; ".join(str(x) for x in dt.get("damaged") or [])
                                        if dt.get("damaged") else ""), ""]
        else:
            d, a, close, vf, tsa = dt["deal_type"], dt["approach"], dt["close"], dt["value"], dt["tsa"]
            lines += [f"- **Deal type:** {d['name']} ({d['side']}), {dt['structure']}. {d['what']}",
                      f"- **Integration approach:** {a['approach']}. {a['why']}",
                      f"- **Value forecast:** {vf['sentence']}",
                      f"- **Close-date forecast:** " + (f"standard review ends {close['review_ends']}, or {close['latest']} "
                                                         f"if every extra phase runs, set by {close['longest']}. " if close.get("longest") else "")
                      + close["note"],
                      f"- **TSA:** {tsa['benchmark']}"]
            lines += [f"  - {r['service']}: exit {r['exit']}" + (f"; {'; '.join(r['flags'])}" if r["flags"] else "")
                      for r in tsa["services"]]
            lines += [f"- **Question ({q['topic']}):** {q['question']}" for q in dt["questions"]]
            lines += ["", "**Ranked changes for a person to decide**", ""]
            lines += [f"{c['rank']}. {c['change']}" for c in dt["changes"]] or ["- None on this run's figures."]
            lines += [""]
    return "\n".join(lines).rstrip() + "\n"


def _provenance_line(f: dict) -> str:
    p = f["provenance"]
    sha = str(p.get("document_sha256", ""))
    return (f"- {f.get('id', '')}: {p.get('agent', '')}; model: {p.get('model', '')}; code: {str(p.get('code', ''))[:12]}; "
            f"document: {p.get('document', '')} (SHA-256 {sha[:12]})"
            + (". **Changed since first reviewed: a person compares the two versions.**"
               if p.get("document_changed_since_first_review") else ""))


def _list(value) -> list:
    return list(value) if isinstance(value, (list, tuple)) else []


def write_handover(status: dict, record: dict, path: str) -> str:
    with open(path, "w", encoding="utf-8") as f:
        f.write(build_handover(status, record))
    return path


def _books() -> str:
    """How many seller countries have their own data rule book, from the deal map's own list."""
    from src.diligence.deal_map import RULEBOOKS
    n = len(RULEBOOKS)
    return {9: "nine", 10: "ten", 11: "eleven", 12: "twelve"}.get(n, str(n))
