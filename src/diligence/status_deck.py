"""IMO status deck: the weekly deal status pack, built from one run of the workflow.

No AI writes this. It only arranges what the run already holds (sourced findings, responses, flags and the
traffic light), so every line on a slide traces to a finding, and each finding's source sits in the speaker
notes. Owners are proposed role titles, not people. HR findings that may carry personal data appear only
as a gist (the same rule as routing between departments).

Four slides: status at a glance, decisions needed, risks and disputes, what changed and next steps.
"""
import json
from datetime import date

from src.diligence.agents import hr_safe_to_route
from src.diligence.dataroom import DEPARTMENTS

PROPOSED_OWNER = {"legal": "General Counsel", "finance": "CFO", "hr": "HR Director", "it": "CIO"}
SEVERITY_ORDER = {"HIGH": 0, "MEDIUM": 1, "LOW": 2}
WORKSTREAM = {"legal": "Legal", "finance": "Finance", "hr": "HR", "it": "IT"}


def _hr_gist(text: str) -> bool:
    return not hr_safe_to_route(text)


def _safe(f: dict) -> dict:
    """The finding as the steering committee may see it: the same rule as routing between departments.
    HR document names never appear; HR wording appears only if it passes the personal-data check; and
    an HR agent's response on any finding is held back the same way."""
    out = dict(f)
    if f["department"] == "hr":
        out["document"] = "hr/[held back]"
        text = ". ".join(str(f.get(k, "")).strip().rstrip(".") for k in ("issue", "quote", "why_it_matters"))
        if _hr_gist(text):
            out.update(issue="HR finding that may involve personal data (detail with the HR reviewer)",
                       quote="[held back: HR clean team]", why_it_matters="")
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


def _key(f: dict) -> str:
    return f"{f['department']}|{f['issue']}"


def build_status(record: dict, previous: dict | None = None, deal: str = "Kestrel Bay Analytics (fictional)",
                 source_label: str = "", run_date: str | None = None) -> dict:
    """Everything the deck shows, as plain data (also saved as JSON for next week's comparison)."""
    valid = [f for f in (record.get("findings") or []) if isinstance(f, dict)
             and all(isinstance(f.get(k), str) and f.get(k) for k in ("department", "issue", "severity", "document"))]
    findings = sorted((_safe(dict(f, quote=str(f.get("quote", "")))) for f in valid),
                      key=lambda f: (SEVERITY_ORDER.get(f["severity"], 3), f["department"]))
    flags = record.get("security_flags") or []
    workstreams = []
    for d in list(DEPARTMENTS) + sorted({f["department"] for f in findings} - set(DEPARTMENTS)):
        mine = [f for f in findings if f["department"] == d]
        dept_flags = [fl for fl in flags if fl.startswith(f"{d}:") or f"the {d} agent" in fl or fl.startswith(f"{d} agent")]
        if any(f["severity"] == "HIGH" for f in mine) or dept_flags:
            rag = "RED"
        elif any(f["severity"] == "MEDIUM" or f.get("status") == "DISPUTED" for f in mine):
            rag = "AMBER"
        else:
            rag = "GREEN"
        counts = {s: sum(f["severity"] == s for f in mine) for s in ("HIGH", "MEDIUM", "LOW")}
        workstreams.append({"department": d, "name": WORKSTREAM.get(d, d.title()), "rag": rag, "counts": counts,
                            "headline": mine[0]["issue"] if mine else "No findings", "flags": len(dept_flags)})
    decisions = []
    for f in findings:
        if f["severity"] == "HIGH" or f.get("status") == "DISPUTED":
            disputed = f.get("status") == "DISPUTED"
            owner = "Steering committee" if disputed else PROPOSED_OWNER.get(f["department"], "Steering committee")
            decisions.append({"id": f.get("id", ""), "decision": f["issue"], "why": f.get("why_it_matters", ""),
                              "owner": owner, "severity": f["severity"], "disputed": disputed})
    disputes = [{"id": f.get("id", ""), "finding": f["issue"], "raised_by": f["department"],
                 "challenges": [r for r in f.get("responses", []) if r["response"] == "challenge"]}
                for f in findings if f.get("status") == "DISPUTED"]
    changes = []
    if previous:
        before = {f"{f.get('department')}|{f.get('issue')}" for f in previous.get("findings", []) if isinstance(f, dict)}
        now = {_key(f) for f in findings}
        changes += [f"New: {k.split('|', 1)[1]} ({k.split('|')[0]})" for k in sorted(now - before)]
        changes += [f"No longer reported: {k.split('|', 1)[1]} ({k.split('|')[0]})" for k in sorted(before - now)]
        old_rag = {w.get("department"): w.get("rag") for w in previous.get("workstreams", []) if isinstance(w, dict) and w.get("rag")}
        changes += [f"{w['name']}: {old_rag[w['department']]} to {w['rag']}" for w in workstreams
                    if w["department"] in old_rag and old_rag[w["department"]] != w["rag"]]
        if not changes:
            changes = ["No change since the last report"]
    else:
        changes = ["First report: nothing earlier to compare with"]
    next_steps = [f"{d['owner']} to decide: {d['decision']}" for d in decisions if d["severity"] == "HIGH" and not d["disputed"]]
    next_steps += [f"Steering committee to settle the dispute on {d['id']}" for d in disputes]
    if record.get("rejected_findings"):
        next_steps.append(f"Reviewer to check {len(record['rejected_findings'])} rejected finding(s) or response(s)")
    if flags:
        next_steps.append(f"Reviewer to check {len(flags)} flag(s) raised during the run")
    next_steps.append("Person signing off to approve or return this run: nothing is final until then")
    return {"deal": deal, "date": run_date or date.today().isoformat(), "source_label": source_label,
            "overall": record.get("traffic_light", "RED"), "workstreams": workstreams, "decisions": decisions,
            "risks": findings[:5], "disputes": disputes, "changes": changes, "next_steps": next_steps,
            "findings": findings, "flags": len(flags)}


# --- The deck -----------------------------------------------------------------------------------------

NAVY, CREAM, GOLD, INK, GREY = "0F1F3D", "F7F3EA", "B8913A", "1B2533", "6B7280"
RAG_COLOUR = {"RED": "B3261E", "AMBER": "C77700", "GREEN": "2E7D32"}


def write_deck(status: dict, path: str) -> str:
    from pptx import Presentation
    from pptx.dml.color import RGBColor
    from pptx.util import Inches, Pt

    prs = Presentation()
    prs.slide_width, prs.slide_height = Inches(13.333), Inches(7.5)
    from datetime import datetime
    prs.core_properties.author = prs.core_properties.last_modified_by = "enterprise-ai-platform status deck"
    prs.core_properties.created = prs.core_properties.modified = datetime.now()
    prs.core_properties.title = f"Deal status: {status['deal']}"
    blank = prs.slide_layouts[6]
    rgb = RGBColor.from_string

    def text(slide, x, y, w, h, value, size=14, bold=False, colour=INK, font="Calibri"):
        box = slide.shapes.add_textbox(Inches(x), Inches(y), Inches(w), Inches(h))
        frame = box.text_frame
        frame.word_wrap = True
        lines = value if isinstance(value, list) else [value]
        for i, line in enumerate(lines):
            p = frame.paragraphs[0] if i == 0 else frame.add_paragraph()
            run = p.add_run()
            run.text = line
            run.font.size, run.font.bold, run.font.name = Pt(size), bold, font
            run.font.color.rgb = rgb(colour)
            p.space_after = Pt(6)
        return box

    def pill(slide, x, y, label, w=1.3):
        from pptx.enum.shapes import MSO_SHAPE
        shape = slide.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE, Inches(x), Inches(y), Inches(w), Inches(0.42))
        shape.fill.solid()
        shape.fill.fore_color.rgb = rgb(RAG_COLOUR.get(label, GREY))
        shape.line.fill.background()
        tf = shape.text_frame
        tf.text = label
        tf.paragraphs[0].runs[0].font.size = Pt(13)
        tf.paragraphs[0].runs[0].font.bold = True
        tf.paragraphs[0].runs[0].font.color.rgb = rgb("FFFFFF")

    def page(title, kicker):
        slide = prs.slides.add_slide(blank)
        slide.background.fill.solid()
        slide.background.fill.fore_color.rgb = rgb(CREAM)
        band = slide.shapes.add_shape(1, 0, 0, prs.slide_width, Inches(1.25))
        band.fill.solid()
        band.fill.fore_color.rgb = rgb(NAVY)
        band.line.fill.background()
        text(slide, 0.6, 0.18, 11, 0.6, title, size=26, colour=CREAM, font="Georgia")
        text(slide, 0.6, 0.78, 12, 0.4, kicker, size=12, colour=GOLD)
        foot = f"{status['deal']}  |  {status['date']}  |  Each finding's source is in the speaker notes"
        if status.get("source_label"):
            foot += f"  |  {status['source_label']}"
        text(slide, 0.6, 7.0, 12.2, 0.35, foot, size=9, colour=GREY)
        return slide

    def notes(slide, lines):
        slide.notes_slide.notes_text_frame.text = "\n".join(lines) if lines else "No findings on this slide."

    def source_lines(fs):
        return [f"{f.get('id', '')} [{f['severity']}] {f['issue']}: {f['document']}: \"{f['quote']}\"" for f in fs]

    # 1. Status at a glance
    s = page("Deal status at a glance", "IMO weekly status: overall and by workstream")
    text(s, 0.6, 1.55, 3, 0.4, "Overall", size=16, bold=True)
    pill(s, 2.0, 1.52, status["overall"])
    y = 2.3
    text(s, 0.6, y, 2, 0.4, "Workstream", size=12, bold=True, colour=GREY)
    text(s, 2.3, y, 1.4, 0.4, "Status", size=12, bold=True, colour=GREY)
    text(s, 3.8, y, 2.2, 0.4, "High / Med / Low", size=12, bold=True, colour=GREY)
    text(s, 6.2, y, 6.5, 0.4, "Headline", size=12, bold=True, colour=GREY)
    for w in status["workstreams"]:
        y += 0.8
        text(s, 0.6, y, 2, 0.5, w["name"], size=16, bold=True)
        pill(s, 2.3, y, w["rag"], w=1.2)
        c = w["counts"]
        text(s, 3.8, y, 2.2, 0.5, f"{c['HIGH']} / {c['MEDIUM']} / {c['LOW']}", size=15)
        text(s, 6.2, y, 6.5, 0.7, w["headline"], size=13)
    notes(s, ["RED: a HIGH finding or a flag. AMBER: a MEDIUM finding or a dispute. GREEN: none of those.",
              "Every colour still waits for a person to sign off.", ""] + source_lines(status["findings"]))

    # 2. Decisions needed
    s = page("Decisions needed", "Each with a proposed owner; nothing is decided by the system")
    rows = status["decisions"]
    y = 1.6
    if not rows:
        text(s, 0.6, y, 9, 0.5, "No decision needed this week", size=14)
    for d in rows[:6]:
        text(s, 0.6, y, 1.3, 0.5, d["id"], size=12, colour=GREY)
        pill(s, 1.8, y - 0.02, {"HIGH": "RED", "MEDIUM": "AMBER"}.get(d["severity"], "GREEN"), w=1.1)
        label = ("DISPUTED: " if d["disputed"] else "") + d["decision"]
        text(s, 3.1, y, 6.6, 0.9, [label] + ([d["why"]] if d["why"] else []), size=14)
        text(s, 9.9, y, 3, 0.5, d["owner"], size=13, bold=True, colour=NAVY)
        y += 0.9
    if len(rows) > 6:
        text(s, 3.1, y, 9, 0.4, f"+{len(rows) - 6} more decision(s): listed in the notes", size=12, bold=True, colour=GOLD)
    notes(s, ["Owners are proposed role titles. Disputed findings go to the steering committee.", "All decisions:"] +
          [f"{d['id']} [{d['severity']}{' DISPUTED' if d['disputed'] else ''}] {d['decision']} (owner: {d['owner']})" for d in rows] +
          [""] + source_lines([f for f in status["findings"] if f.get("id") in {d["id"] for d in rows}]))

    # 3. Risks and disputes
    s = page("Top risks and disputes", "Highest first; both sides shown where departments disagree")
    text(s, 0.6, 1.55, 7, 0.4, "Top risks", size=16, bold=True, colour=NAVY)
    y = 2.1
    for f in status["risks"] or []:
        pill(s, 0.6, y, "RED" if f["severity"] == "HIGH" else "AMBER" if f["severity"] == "MEDIUM" else "GREEN", w=1.1)
        text(s, 1.9, y, 5.9, 0.8, [f"{WORKSTREAM.get(f['department'], f['department'])}: {f['issue']}"] + ([f["why_it_matters"]] if f.get("why_it_matters") else []), size=13)
        y += 0.9
    if not status["risks"]:
        text(s, 0.6, y, 7, 0.5, "No risks found", size=14)
    dispute_lines = []
    for d in status["disputes"]:
        dispute_lines.append(f"{d['id']} raised by {WORKSTREAM.get(d['raised_by'], d['raised_by'])}: {d['finding']}")
        dispute_lines += [f"  {WORKSTREAM.get(c['from'], c['from'])} challenges: {c['comment']}" for c in d["challenges"]]
    text(s, 8.3, 1.55, 4.5, 0.4, "Disputes", size=16, bold=True, colour=NAVY)
    text(s, 8.3, 2.1, 4.5, 4.7, dispute_lines or ["None this week"], size=13)
    notes(s, source_lines(status["risks"]) + [
        f"{c['from']} challenge to {d['id']}: {c.get('document', '')}: \"{c.get('quote', '')}\""
        for d in status["disputes"] for c in d["challenges"]])

    # 4. What changed and next steps
    s = page("What changed and next steps", "Compared with the last report")
    text(s, 0.6, 1.55, 6, 0.4, "What changed", size=16, bold=True, colour=NAVY)
    text(s, 6.9, 1.55, 6, 0.4, "Next steps", size=16, bold=True, colour=NAVY)
    steps = status["next_steps"]
    shown = steps if len(steps) <= 8 else steps[:6] + [f"+{len(steps) - 7} more step(s): listed in the notes", steps[-1]]
    text(s, 6.9, 2.05, 6, 4.8, shown, size=13)  # the sign-off step is always the last line shown
    changes = status["changes"]
    text(s, 0.6, 2.05, 6, 4.8, changes if len(changes) <= 8 else changes[:7] + [f"+{len(changes) - 7} more: listed in the notes"], size=13)
    notes(s, ["Changes compare findings and workstream colours with the previous report's saved status.",
              f"Flags raised in this run: {status['flags']}.", "All changes:"] + changes + ["All next steps:"] + steps)

    prs.save(path)
    return path


def save_status(status: dict, path: str) -> None:
    with open(path, "w", encoding="utf-8") as f:
        json.dump(status, f, indent=2, ensure_ascii=False)
