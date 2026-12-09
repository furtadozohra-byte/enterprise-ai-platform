"""The inherited AI estate: every AI system the buyer would take on with the company, joined up across departments.

Code, not AI. Each department agent reports the AI it finds in its own area, and may name the AI system its finding is
about; a name is kept only if those exact words appear in the finding's document (as with where the AI came from).
This module then:
  - joins findings about the same system across departments (the same name, a longer form of it, or a document
    sentence that says one runs behind or on another), so legal, finance, commercial and compliance findings on
    one system read as one row;
  - reads the data room's own sentences about each system, as the shield passed them to the agents (never the raw
    file, and never an HR document), to say how it came into the company: built by the company, bought from a
    supplier, built into another product, or brought in by staff on their own accounts (the three ways AI enters a
    business described by Akerman LLP, plus the company's own build);
  - lists what the data room lacks for it: supplier terms for AI the company bought, the impact assessment a law
    in the AI-law register calls for, or how it came in at all;
  - reads the buyer's own integration plan and value case: a planned use that the EU AI Act lists as high-risk
    would make the buyer's group the provider of that system (EU AI Act Article 25(1)), and a value target that
    counts on a system is shown against it;
  - lists every data room sentence that mentions AI but that no finding quotes, so AI no agent reported is not
    lost (the sentence itself stays in the run record; the pack names the document).
Every test is a fixed word pattern on the documents' own words. A person confirms each row; the register can miss a
system the documents do not name, and its word patterns can misread a sentence.

Sources, read on 9 Dec 2026:
  Akerman LLP, "AI risk and the governance maturity gap in M&A transactions": AI enters a target as known and
  vetted AI, AI embedded in vendor platforms, or shadow AI that staff adopt before policy catches up.
  EU AI Act Article 25 (AI Act Service Desk, consolidated text as at 27 July 2026): a deployer or other third party
  is considered the provider of a high-risk AI system if it puts its name or trademark on it, substantially modifies
  it so that it stays high-risk, or changes the intended purpose of an AI system so that it becomes high-risk.
This is a checklist for the people advising on the deal, not legal advice.
"""
import re

from src.diligence.ai_law import AI_WORDS, RULES
from src.diligence.shield import _GENERIC, HR_HELD_BACK, NOT_IN_DOCUMENTS, ORIGIN_FIELDS

AKERMAN = ("https://www.akerman.com/en/perspectives/ai-risk-and-the-governance-maturity-gap-in-ma-transactions.html")
ARTICLE_25 = "https://ai-act-service-desk.ec.europa.eu/en/ai-act/article-25"
MAX_SYSTEM_CHARS = 60
MAX_UNREVIEWED = 20
# areas never scanned: HR documents stay in the HR clean team; the buyer's own plans are read separately
NOT_SCANNED = ("hr", "change", "value")
PLAN_AREAS = ("change", "value")

ENTRY = (  # how an AI system came into the company, from the words of a sentence about it
    ("built by the company", re.compile(
        r"\b(?:written|developed|built|created|designed) (?:in-house|by (?:the )?(?:company|founders?|its own|"
        r"its engineers|the company's))|\bin-house\b|\bthe company's (?:own|core)\b|\bcompany's core\b", re.I)),
    ("bought from a supplier", re.compile(
        r"\bthird-party\b|\bsuppliers?\b|\bbought\b|\bpurchased\b|\blicensed from\b|\bsubscription\b|"
        r"\bmonthly plan\b|\bannual plan\b|\bstandard terms\b", re.I)),
    ("built into another product", re.compile(
        r"\bbuilt into\b|\bembedded in\b|\b(?:a |the )?feature of\b|\bincluded in\b|\bcomes with\b", re.I)),
    ("brought in by staff on their own accounts (shadow AI)", re.compile(
        r"\bpersonal accounts?\b|\bfree (?:version|plan|tier)\b|\bnot (?:on the )?(?:list of )?approved\b|"
        r"\bunapproved\b|\bwithout (?:IT )?approval\b|\bnot (?:been )?approved\b", re.I)),
)
OFFERED = re.compile(r"\bcustomer (?:contracts?|agreements?)\b|\bsold to (?:its )?customers\b|\bsells? (?:it|the)\b", re.I)
TERMS = re.compile(r"\bterms\b|\bagreement\b|\blicen[cs]e\b|\bcontract\b|\bplan\b|\bsubscription\b", re.I)
ASSESSMENT = re.compile(r"\bimpact assessments?\b|\bbias audits?\b|\bDPIA\b", re.I)
NEGATED = re.compile(r"\bno\b|\bnot\b|\bwithout\b|\bnever\b|\bnone\b", re.I)
NEEDS_ASSESSMENT = ("data protection impact assessment", "high-risk, impact assessment required", "bias audit required")
REBRAND = re.compile(r"\brebrand\w*\b|\brelaunch\w*\b[^.]{0,30}\bunder\b|\bunder the buyer's (?:own )?(?:name|brand)\b|"
                     r"\bbuyer's (?:own )?(?:name|brand|trademark)\b", re.I)
MODIFY = re.compile(r"\bretrain\w*\b|\bfine-tun\w*\b|\brebuil\w*\b|\bsubstantial(?:ly)? modif\w*\b", re.I)
_CLAUSE = re.compile(r",\s+and\s+|;\s+|,\s+but\s+|:\s+")
_SENTENCE = re.compile(r"(?<=[.!?])\s+|\n+")
_PART_FIRST = r"(?:behind|powering|that powers|which powers)"  # "the model behind the chatbot": the model is the part
_SYSTEM_FIRST = r"(?:built on|runs on|running on|based on|uses|using)"  # "the chatbot built on the model"
SEVERITY_RANK = {"HIGH": 0, "MEDIUM": 1, "LOW": 2, "GOOD": 3}


def _words(text: str) -> list:
    return re.findall(r"[a-z0-9][a-z0-9'.-]*", str(text).lower())


def system_name(proposed, document_text: str):
    """The AI system's name as the finding's document words it, or None. Kept only if those exact words appear in
    the document and at least one word is more than a generic word ("AI tool", "the system" are not names)."""
    if not isinstance(proposed, str):
        return None
    value = re.sub(r"\s+", " ", proposed).strip().strip(".,;:\"'")
    if value.lower().startswith(("the ", "a ", "an ")):
        value = value.split(" ", 1)[1]
    words = _words(value)
    if not (3 <= len(value) <= MAX_SYSTEM_CHARS and any(w not in _GENERIC and re.search(r"[a-z]", w) for w in words)):
        return None
    if not re.search(r"(?<!\w)" + re.escape(value.lower()) + r"(?!\w)", re.sub(r"\s+", " ", str(document_text)).lower()):
        return None
    return value


def _sentences(text: str) -> list:
    return [s.strip() for s in _SENTENCE.split(str(text)) if s.strip()]


def _clauses(sentence: str) -> list:
    return [c.strip() for c in _CLAUSE.split(sentence) if c.strip()]


def _mentions(name: str, text: str) -> bool:
    return bool(re.search(r"(?<!\w)" + re.escape(name.lower()) + r"(?!\w)", str(text).lower()))


def _same(a: str, b: str) -> bool:
    """The same system: the same words, or one name inside the other as whole words, the shorter of two words or more."""
    wa, wb = _words(a), _words(b)
    if wa == wb:
        return True
    short, long_ = (wa, wb) if len(wa) <= len(wb) else (wb, wa)
    if len(short) < 2:
        return False
    return any(long_[i:i + len(short)] == short for i in range(len(long_) - len(short) + 1))


def _body(text: str) -> str:
    """The document without its title line (two or more different words of three or more capitals, such as "SYSTEMS INVENTORY")."""
    first, _, rest = str(text).lstrip().partition("\n")
    return rest if len(set(re.findall(r"\b[A-Z]{3,}\b", first))) >= 2 else str(text)


def build(findings, texts: dict, plans: dict) -> dict:
    """The estate: one row per AI system, joined across departments. `findings` are the department findings (each
    may carry "ai_system", kept only as its document words it); `texts` maps each department to its documents' text
    as the shield passed it; `plans` maps the buyer's own planning documents (integration plan, value case) to text."""
    findings = [f for f in findings if isinstance(f, dict)] if isinstance(findings, list) else []
    texts = texts if isinstance(texts, dict) else {}
    scanned = {name: str(text) for dept, docs in texts.items() if dept not in NOT_SCANNED and isinstance(docs, dict)
               for name, text in docs.items() if isinstance(name, str)}
    plans = {n: str(t) for n, t in (plans or {}).items() if isinstance(n, str)}
    all_sentences = [(doc, s) for doc, text in scanned.items() for s in _sentences(text)]

    systems, hr_rows, unnamed = [], [], []
    for f in findings:
        if f.get("quarantined"):
            continue
        ai_quote = bool(AI_WORDS.search(str(f.get("quote", ""))))
        name = f.get("ai_system") if isinstance(f.get("ai_system"), str) else None
        if f.get("department") == "hr":  # an HR finding's words stay in the HR clean team: its own row, unnamed
            if ai_quote or name:
                hr_rows.append(f)
            continue
        if not (ai_quote or name):
            continue
        if not name:  # AI in the quote but no system named: listed on its own, not counted as a system
            unnamed.append(f)
            continue
        systems.append({"names": {name}, "findings": [f]})
    # join every pair of names that are the same system, however many steps apart ("AI forecasting engine" and
    # "core forecasting engine" both contain "forecasting engine")
    joined = True
    while joined:
        joined = False
        for i, a in enumerate(systems):
            for b in systems[i + 1:]:
                if any(_same(x, y) for x in a["names"] for y in b["names"]):
                    a["names"] |= b["names"]
                    a["findings"] += b["findings"]
                    systems.remove(b)
                    joined = True
                    break
            if joined:
                break

    # a document sentence that says one system runs behind or on another joins them (the outer system keeps the name)
    named = [s for s in systems if s["names"]]
    for doc, sentence in all_sentences:
        for clause in _clauses(sentence):
            for a in named:
                for b in named:
                    if a is b or a.get("merged") or b.get("merged"):
                        continue
                    for na in sorted(a["names"]):
                        for nb in sorted(b["names"]):
                            if a.get("merged"):
                                break
                            low = clause.lower()
                            part_first = re.search(r"(?<!\w)" + re.escape(na.lower()) + r"\s+" + _PART_FIRST
                                                   + r"\s+(?:the |a |an )?" + re.escape(nb.lower()) + r"(?!\w)", low)
                            system_first = re.search(r"(?<!\w)" + re.escape(nb.lower()) + r",?\s+" + _SYSTEM_FIRST
                                                     + r"\s+(?:the |a |an )?" + re.escape(na.lower()) + r"(?!\w)", low)
                            if part_first or system_first:  # a is the part, b the system it runs
                                b["names"] |= a["names"]
                                b["parts"] = sorted(set(b.get("parts", [])) | a["names"])
                                b["findings"] += a["findings"]
                                a["merged"] = True
    systems = [s for s in systems if not s.get("merged")]

    rows = []
    quoted = [re.sub(r"\s+", " ", str(f.get("quote", ""))).strip().lower() for f in findings]
    for s in systems:
        names = sorted(s["names"], key=lambda n: (-sum(1 for f in s["findings"] if f.get("ai_system") == n), len(n), n))
        parts = s.get("parts", [])
        display = next((n for n in names if n not in parts), names[0]) if names else None
        # a name is an AI system only if a quote or a data room sentence about it mentions AI
        mentions = [(doc, c) for doc, sentence in all_sentences for c in _clauses(sentence)
                    if any(_mentions(n, c) for n in names)] if names else []
        if names and not any(AI_WORDS.search(str(f.get("quote", ""))) for f in s["findings"]) and not any(
                AI_WORDS.search(sentence) for doc, sentence in all_sentences if any(_mentions(n, sentence) for n in names)):
            continue
        entry = [label for label, pattern in ENTRY if any(pattern.search(c) for _, c in mentions)]
        offered = sorted({doc for doc, c in mentions if OFFERED.search(c)})
        rules = {}
        for f in s["findings"]:
            for r in RULES:
                if r["match"].search(str(f.get("quote", ""))) and AI_WORDS.search(str(f.get("quote", ""))):
                    rules[r["id"]] = r
        statuses = sorted({r["status"] for r in rules.values()})
        high_risk = any(st.startswith("high-risk") or st == "prohibited" for st in statuses)
        origin = {}
        for field in ORIGIN_FIELDS:
            values = sorted({str(f["ai_origin"].get(field)) for f in s["findings"] if isinstance(f.get("ai_origin"), dict)
                             and f["ai_origin"].get(field) not in (None, "", NOT_IN_DOCUMENTS)})
            origin[field] = "; ".join(values) if values else NOT_IN_DOCUMENTS
        gaps = []
        if not entry and not offered:
            gaps.append("The data room does not say how it came into the company: built there, bought, built into "
                        "another product, or brought in by staff")
        if (any(e != "built by the company" for e in entry) or not (entry or offered)) and not any(
                TERMS.search(c) for doc, c in mentions if doc.split("/", 1)[0] in ("legal", "commercial")):
            gaps.append("No supplier terms or licence for it in the legal or commercial documents")
        said_none = sorted({doc for doc, c in mentions if ASSESSMENT.search(c) and NEGATED.search(c)})
        has_one = any(ASSESSMENT.search(c) and not NEGATED.search(c) for _, c in mentions)
        if said_none:
            gaps.append(f"The data room records no impact assessment for it ({', '.join(said_none)})")
        elif any(st in NEEDS_ASSESSMENT for st in statuses) and not has_one:
            gaps.append("The AI-law register calls for an impact assessment and none is in the data room")
        integration, short, value_case = [], [], []
        for doc, text in sorted(plans.items()):
            for sentence in _sentences(text):
                for c in _clauses(sentence):
                    if not any(_mentions(n, c) for n in names):
                        continue
                    if doc.split("/", 1)[0] == "value":
                        value_case.append(doc)
                    planned = [r for r in RULES if r["match"].search(c)
                               and (r["status"].startswith("high-risk") or r["status"] == "prohibited")]
                    if planned and not high_risk:
                        short.append(f"{doc} plans a high-risk use: the buyer's group would become its provider (Art. 25(1)(c))")
                        integration.append(
                            f"The buyer's plan ({doc}) would put it to a use the EU AI Act lists as high-risk "
                            f"({'; '.join(r['short'] for r in planned)}): the buyer's group would then be its provider, "
                            "with the provider's duties (EU AI Act Article 25(1)(c)); a person confirms the EU applies")
                    if high_risk and REBRAND.search(c):
                        short.append(f"{doc} puts the buyer's name on it: the buyer's group would become its provider (Art. 25(1)(a))")
                        integration.append(f"The buyer's plan ({doc}) puts its own name on a high-risk system: the buyer's "
                                           "group would then be its provider (EU AI Act Article 25(1)(a)); a person confirms")
                    if high_risk and MODIFY.search(c):
                        short.append(f"{doc} changes it: if substantial, the buyer's group would become its provider (Art. 25(1)(b))")
                        integration.append(f"The buyer's plan ({doc}) changes a high-risk system: if the change is "
                                           "substantial, the buyer's group would be its provider (EU AI Act Article "
                                           "25(1)(b)); a person confirms")
        worst = min((SEVERITY_RANK.get(str(f.get("severity")), 3) for f in s["findings"]), default=3)
        rows.append({
            "system": display or NOT_IN_DOCUMENTS, "also_called": [n for n in names if n != display and n not in parts],
            "parts": parts, "named": bool(names),
            "departments": sorted({str(f.get("department")) for f in s["findings"]}),
            "findings": [str(f.get("id", "")) for f in s["findings"]],
            "worst": {v: k for k, v in SEVERITY_RANK.items()}[worst],
            "came_in": entry + (["offered to customers: the company is likely its provider, the role with the most "
                                 f"duties under the EU AI Act ({', '.join(offered)})"] if offered else []),
            "origin": origin, "law": [r["short"] for r in rules.values()], "statuses": statuses,
            "gaps": gaps, "integration": list(dict.fromkeys(integration)),
            "integration_short": list(dict.fromkeys(short)),
            "value_case": sorted(set(value_case)), "documents": sorted({doc for doc, _ in mentions})})
    for f in hr_rows:
        rules = [r for r in RULES if r["match"].search(str(f.get("quote", ""))) and AI_WORDS.search(str(f.get("quote", "")))]
        rows.append({"system": "An AI system (" + HR_HELD_BACK + ")", "also_called": [], "parts": [],
                     "named": False, "departments": ["hr"], "findings": [str(f.get("id", ""))],
                     "worst": str(f.get("severity", "")), "came_in": [], "origin": {k: HR_HELD_BACK for k in ORIGIN_FIELDS},
                     "law": [r["short"] for r in rules], "statuses": sorted({r["status"] for r in rules}),
                     "gaps": ["How it came in, its terms and any assessment: with the HR reviewer"],
                     "integration": [], "integration_short": [], "value_case": [], "documents": []})
    rows.sort(key=lambda r: (0 if any(st.startswith("high-risk") or st == "prohibited" for st in r["statuses"]) or r["integration"]
                             else 1, SEVERITY_RANK.get(r["worst"], 3), r["system"]))

    unreviewed = []
    for doc, sentence in [(doc, s) for doc, text in scanned.items() for s in _sentences(_body(text))]:
        flat = re.sub(r"\s+", " ", sentence).strip().lower()
        if AI_WORDS.search(sentence) and not any(q and (q in flat or flat.rstrip(".") in q) for q in quoted):
            unreviewed.append({"document": doc, "sentence": sentence})
    more = max(0, len(unreviewed) - MAX_UNREVIEWED)
    return {"systems": rows, "unreviewed": unreviewed[:MAX_UNREVIEWED], "unreviewed_more": more,
            "ai_findings_without_a_system": [str(f.get("id", "")) for f in unnamed],
            "coverage": ("AI systems the findings name or quote, joined across departments; how each came in, what the "
                         "data room lacks for it, and what the buyer's own plans would change, all from the documents' "
                         "own words by fixed rules. A system no document names, and wording the rules do not know, can be "
                         "missed: a person checks")}
