"""The inherited AI estate: every AI system the buyer would take on with the company, joined up across departments.

Code, not AI. Each department agent reports the AI it finds in its own area, and may name the AI system its finding is
about; a name is kept only if those exact words appear in the finding's document (as with where the AI came from).
This module then:
  - joins findings about the same system across departments (the same name, or a longer form of it, leaving out
    generic words such as "AI"; a short name that two different systems share joins neither, and is shown for a
    person to check), and shows a model a document says runs behind or under a system as its part;
  - reads the data room's own sentences about each system, as the shield passed them to the agents (never the raw
    file, and never an HR document), to say how it came into the company: built by the company, bought from a
    supplier, built into another product, or brought in by staff on their own accounts (the three ways AI enters a
    business described by Akerman LLP, plus the company's own build);
  - lists what the data room lacks for it: supplier terms for AI that came from outside the company or whose
    origin the data room does not give, an impact assessment the data room says is missing or the AI-law register
    calls for, or how it came in at all;
  - reads the buyer's own integration plan and value case: a planned use of a system that the EU AI Act lists as
    high-risk, or a plan to rebrand or retrain a high-risk one, would make the buyer's group its provider (EU AI Act
    Article 25(1)); the use must be written next to the system's name, with no other tool named between them, and a
    negative sentence ("will not", "no plan") is shown for a person to read, never flagged as a plan. A value target
    that counts on a system is shown against it;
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

AKERMAN = "https://www.akerman.com/en/perspectives/ai-risk-and-the-governance-maturity-gap-in-ma-transactions.html"
ARTICLE_25 = "https://ai-act-service-desk.ec.europa.eu/en/ai-act/article-25"
MAX_SYSTEM_CHARS = 60
MAX_UNREVIEWED = 20
# areas never scanned: HR documents stay in the HR clean team; the buyer's own plans are read separately
NOT_SCANNED = ("hr", "change", "value")
PLAN_AREAS = ("change", "value")

BOUGHT = "bought from a supplier"
ON_SUPPLIER = "built on a supplier's model or service"
SHADOW = "brought in by staff on their own accounts (shadow AI)"
BUILT = "built by the company"
EMBEDDED = "built into another product"
ENTRY = (  # how an AI system came into the company, from the words of a sentence about it
    (BUILT, re.compile(
        r"\b(?:written|developed|built|created|designed) (?:in-house|by (?:the )?(?:company|founders?|its own|"
        r"its engineers|the company's))|\bin-house\b|\bthe company's (?:own|core)\b|\bcompany's core\b", re.I)),
    (BOUGHT, re.compile(
        r"\bthird-party\b|\bsuppliers?\b|\bbought\b|\bpurchased\b|\blicensed from\b|\bsubscription\b|"
        r"\bmonthly plan\b|\bannual plan\b|\bstandard terms\b", re.I)),
    (EMBEDDED, re.compile(
        r"\bbuilt into\b|\bembedded in\b|\b(?:a |the )?feature of\b|\bincluded in\b|\bcomes with\b", re.I)),
    (SHADOW, re.compile(
        r"\bpersonal accounts?\b|\bfree (?:version|plan|tier)\b|\bnot (?:on the )?(?:list of )?approved\b|"
        r"\bunapproved\b|\bwithout (?:IT )?approval\b|\bnot (?:been )?approved\b", re.I)),
)
FROM_OUTSIDE = (BOUGHT, ON_SUPPLIER, EMBEDDED, SHADOW)
# "a chatbot built on a third-party model": the system was built on what a supplier sells, not bought itself
ON_THIRD_PARTY = re.compile(r"\b(?:built on|runs on|running on|based on|uses|using) (?:a |an |the )?third-party\b[\w -]*",
                            re.I)
OFFERED = re.compile(r"\bcustomer (?:contracts?|agreements?)\b|\bsold to (?:its )?customers\b|\bsells? (?:it|the)\b", re.I)
TERMS = re.compile(r"\bterms\b|\bagreement\b|\blicen[cs]e\b|\bcontract\b|\bplan\b|\bsubscription\b", re.I)
NO_TERMS = re.compile(r"\b(?:no|without|not)\b[^.]{0,30}\b(?:terms|agreement|licen[cs]e|contract)\b", re.I)
_ASSESS = r"(?:impact assessments?|bias audits?|DPIA)"
ASSESSMENT = re.compile(r"\b" + _ASSESS + r"\b", re.I)
MISSING = re.compile(r"\b(?:no|without)\b[^.]{0,40}\b" + _ASSESS + r"\b|\b" + _ASSESS + r"\b[^.]{0,50}\b(?:not (?:yet )?"
                     r"(?:been )?(?:done|carried out|completed|recorded|made|started)|outstanding|missing|pending|"
                     r"overdue|not yet)\b", re.I)
DONE = re.compile(r"\b" + _ASSESS + r"\b[^.]{0,60}\b(?:completed|carried out|done|recorded|signed off|approved|passed|"
                  r"in place)\b|\b(?:completed|carried out|passed)\b[^.]{0,20}\b" + _ASSESS + r"\b", re.I)
NEEDS_ASSESSMENT = ("data protection impact assessment", "high-risk, impact assessment required", "bias audit required")
REBRAND = re.compile(r"\brebrand\w*\b|\brelaunch\w*\b[^.]{0,30}\bunder\b|\bunder the buyer's (?:own )?(?:name|brand|"
                     r"trademark)\b|\bput (?:its|the buyer's) (?:own )?(?:name|brand|trademark) on\b|"
                     r"\bcarr\w+ the buyer's (?:own )?(?:name|brand|trademark)\b", re.I)
MODIFY = re.compile(r"\bretrain\w*\b|\bfine-tun\w*\b|\brebuil\w*\b|\bsubstantial(?:ly)? modif\w*\b", re.I)
NEGATIVE = re.compile(r"\b(?:not|never|no|nor)\b|n't\b|\bno longer\b", re.I)
DENIED = re.compile(r"\b(?:not|never|nor)\b|n't\b|\bno longer\b", re.I)  # for joins: "with no agreed service levels" still joins
# words that name another tool: a planned use joined to a system only if none of them stand between the two
OTHER_TOOL = re.compile(r"\b(?:AI|tools?|systems?|assistants?|bots?|chatbots?|models?|software|platforms?|apps?)\b", re.I)
NEAR = 60
_CLAUSE = re.compile(r",\s+and\s+|;\s+|,\s+but\s+|:\s+")
_SENTENCE = re.compile(r"(?<=[.!?])\s+|\n+")
_PART_FIRST = r"(?:behind|powering|that powers|which powers)"  # "the model behind the chatbot": the model is the part
_SYSTEM_FIRST = r"(?:built on|runs on|running on|based on|uses|using)"  # "the chatbot built on the model"
_TITLE = re.compile(r"^[A-Z]{3,}[A-Z'&-]*,?\s+(?:[A-Z]{2,}|OF|AND|&)\b")
SEVERITY_RANK = {"HIGH": 0, "MEDIUM": 1, "LOW": 2, "GOOD": 3}


def _words(text: str) -> list:
    return re.findall(r"[a-z0-9][a-z0-9'.-]*", str(text).lower())


def _core(name: str) -> list:
    """A name's words without generic ones ("AI forecasting engine" and "forecasting engine" are the same name)."""
    words = _words(name)
    return [w for w in words if w not in _GENERIC] or words


def system_name(proposed, document_text: str):
    """The AI system's name as the finding's document words it, or None. Kept only if those words appear in the
    document (returned in the document's own spelling) and at least one is more than a generic word ("AI tool",
    "the system" are not names)."""
    if not isinstance(proposed, str):
        return None
    value = re.sub(r"\s+", " ", proposed).strip().strip(".,;:\"'")
    if value.lower().startswith(("the ", "a ", "an ")):
        value = value.split(" ", 1)[1]
    words = _words(value)
    if not (3 <= len(value) <= MAX_SYSTEM_CHARS and any(w not in _GENERIC and re.search(r"[a-z]", w) for w in words)):
        return None
    doc = re.sub(r"\s+", " ", str(document_text))
    found = re.search(r"(?<!\w)" + re.escape(value) + r"(?!\w)", doc, re.I)
    return found.group(0) if found else None


def _sentences(text: str) -> list:
    return [s.strip() for s in _SENTENCE.split(str(text)) if s.strip()]


def _clauses(sentence: str) -> list:
    return [c.strip() for c in _CLAUSE.split(sentence) if c.strip()]


def _body(text: str) -> str:
    """The document without its title line (it begins with two words in capitals, such as "SYSTEMS INVENTORY")."""
    first, _, rest = str(text).lstrip().partition("\n")
    return rest if _TITLE.match(first) else str(text)


def _contains(short: list, long_: list) -> bool:
    return len(short) < len(long_) and any(long_[i:i + len(short)] == short for i in range(len(long_) - len(short) + 1))


def _near(clause: str, name_spans: list, match) -> bool:
    """A planned use belongs to the system only if it is written next to its name, with no other tool between."""
    for start, end in name_spans:
        between = clause[end:match.start()] if match.start() >= end else clause[match.end():start] if match.end() <= start else ""
        if len(between) <= NEAR and not OTHER_TOOL.search(between) and not AI_WORDS.search(between):
            return True
    return False


def build(findings, texts: dict, plans: dict) -> dict:
    """The estate: one row per AI system, joined across departments. `findings` are the department findings (each
    may carry "ai_system", kept only as its document words it); `texts` maps each department to its documents' text
    as the shield passed it; `plans` maps the buyer's own planning documents (integration plan, value case) to text."""
    findings = [f for f in findings if isinstance(f, dict)] if isinstance(findings, list) else []
    texts = texts if isinstance(texts, dict) else {}
    plans = {n: str(t) for n, t in plans.items() if isinstance(n, str)} if isinstance(plans, dict) else {}
    scanned = {name: str(text) for dept, docs in texts.items() if dept not in NOT_SCANNED and isinstance(docs, dict)
               for name, text in docs.items() if isinstance(name, str)}
    live = [f for f in findings if not f.get("quarantined")]

    named, hr_rows, unnamed = {}, [], []
    for f in live:
        name = f.get("ai_system") if isinstance(f.get("ai_system"), str) else None
        ai_quote = bool(AI_WORDS.search(str(f.get("quote", ""))))
        if f.get("department") == "hr":  # an HR finding's words stay in the HR clean team: its own row, unnamed
            if ai_quote or name:
                hr_rows.append(f)
        elif name:
            named.setdefault(name.lower(), []).append(f)
        elif ai_quote:  # AI in the quote but no system named: listed on its own, not counted as a system
            unnamed.append(f)

    # join names: the same core words, or a shorter name inside a longer one, unless the shorter one sits inside two
    # different systems' names (then it could be either, and it joins neither)
    names = sorted(named)
    core = {n: _core(n) for n in names}
    parent = {n: n for n in names}

    def root(n):
        while parent[n] != n:
            parent[n] = parent[parent[n]]
            n = parent[n]
        return n
    ambiguous = {}
    for n in names:
        longer = [m for m in names if _contains(core[n], core[m])]
        families = []  # the different systems the longer names describe ("core forecasting engine" and a longer
        for m in sorted(longer, key=lambda m: (len(core[m]), m)):  # form of it are one family)
            if not any(core[x] == core[m] or _contains(core[x], core[m]) for x in families):
                families.append(m)
        if len(families) > 1:
            ambiguous[n] = families
            continue
        for m in longer:
            parent[root(m)] = root(n)
        for m in names:
            if m != n and core[m] == core[n]:
                parent[root(m)] = root(n)
    groups = {}
    for n in names:
        groups.setdefault(root(n), []).append(n)

    # each clause of the data room, once, with the names it mentions (patterns compiled once per name)
    patterns = {n: re.compile(r"(?<!\w)" + re.escape(n) + r"(?!\w)", re.I) for n in names}
    clauses = []
    for doc, text in scanned.items():
        for sentence in _sentences(text):
            for c in _clauses(sentence):
                present = [n for n in names if patterns[n].search(c)]
                clauses.append((doc, sentence, c, present))

    # a document clause that says one system runs behind or on another makes the first a part of the second
    parts_of = {}
    for doc, sentence, c, present in clauses:
        if len(present) < 2 or DENIED.search(c):
            continue
        low = c.lower()
        for a in present:
            for b in present:
                if a == b or root(a) == root(b):
                    continue
                if (re.search(re.escape(a) + r"\s+" + _PART_FIRST + r"\s+(?:the |a |an )?" + re.escape(b), low)
                        or re.search(re.escape(b) + r",?\s+" + _SYSTEM_FIRST + r"\s+(?:the |a |an )?" + re.escape(a), low)):
                    parts_of.setdefault(root(b), set()).add(root(a))
    for outer, inners in parts_of.items():
        for inner in inners:
            if inner in groups and outer in groups and inner != outer:
                groups[outer] = groups[outer] + [("part", n) for n in groups.pop(inner)]

    rows = []
    for key, members in groups.items():
        own = [m for m in members if isinstance(m, str)]
        part_names = [m[1] for m in members if isinstance(m, tuple)]
        all_names = own + part_names
        group_findings = [f for n in all_names for f in named[n]]
        own_mentions = [(doc, c) for doc, s, c, present in clauses if any(n in present for n in own)]
        part_mentions = [(doc, c) for doc, s, c, present in clauses if any(n in present for n in part_names)]
        if not any(AI_WORDS.search(str(f.get("quote", ""))) for f in group_findings) and not any(
                AI_WORDS.search(s) for doc, s, c, present in clauses if any(n in present for n in all_names)):
            continue  # a name is an AI system only if a quote or a data room sentence about it mentions AI
        came_in = []
        for doc, c in own_mentions:
            if part_names and any(patterns[p].search(c) for p in part_names):
                continue  # a sentence about its part speaks for the part
            rest = c
            if ON_THIRD_PARTY.search(rest):
                came_in.append(ON_SUPPLIER)
                rest = ON_THIRD_PARTY.sub(" ", rest)
            came_in += [label for label, pattern in ENTRY if pattern.search(rest)]
        for doc, c in part_mentions:
            for p in part_names:
                if patterns[p].search(c):
                    came_in += [f"{named[p][0]['ai_system']}: {label}" for label, pattern in ENTRY if pattern.search(c)]
        if not any(":" not in e for e in came_in) and any(e.split(": ", 1)[-1] in FROM_OUTSIDE for e in came_in):
            came_in.insert(0, ON_SUPPLIER)  # its part came from outside, so it was built on what a supplier sells
        came_in = list(dict.fromkeys(came_in))
        offered = sorted({doc for doc, c in own_mentions if OFFERED.search(c)})
        rules = {}
        for f in group_findings:
            if AI_WORDS.search(str(f.get("quote", ""))):
                for r in RULES:
                    if r["match"].search(str(f.get("quote", ""))):
                        rules[r["id"]] = r
        statuses = sorted({r["status"] for r in rules.values()})
        high_risk = any(st.startswith("high-risk") or st == "prohibited" for st in statuses)
        origin = {}
        for field in ORIGIN_FIELDS:
            values = sorted({str(f["ai_origin"].get(field)) for f in group_findings if isinstance(f.get("ai_origin"), dict)
                             and f["ai_origin"].get(field) not in (None, "", NOT_IN_DOCUMENTS)})
            origin[field] = "; ".join(values) if values else NOT_IN_DOCUMENTS
        mentions = own_mentions + part_mentions
        gaps = []
        own_entry = [e for e in came_in if ":" not in e]
        if not own_entry and not offered:
            gaps.append("The data room does not say how it came into the company: built there, bought, built into "
                        "another product, or brought in by staff")
        legal = [(doc, c) for doc, c in mentions if doc.split("/", 1)[0] in ("legal", "commercial")]
        no_terms = sorted({doc for doc, c in legal if NO_TERMS.search(c)})
        if no_terms:
            gaps.append(f"The data room says there are no terms for it ({', '.join(no_terms)})")
        elif (any(e in FROM_OUTSIDE for e in own_entry) or not (own_entry or offered)) and not any(
                TERMS.search(c) for doc, c in legal):
            gaps.append("No supplier terms or licence for it in the legal or commercial documents")
        said_missing = sorted({doc for doc, c in mentions if MISSING.search(c)})
        has_one = any(DONE.search(c) and not MISSING.search(c) for _, c in mentions)
        if said_missing:
            gaps.append(f"The data room says an impact assessment for it is missing or not done ({', '.join(said_missing)})")
        elif any(st in NEEDS_ASSESSMENT for st in statuses) and not has_one:
            gaps.append("The AI-law register calls for an impact assessment and none is in the data room")
        if own and ambiguous.get(own[0]) and len(own) == 1:
            gaps.append(f"Named only as \"{named[own[0]][0]['ai_system']}\", which could be more than one system "
                        f"({', '.join(named[m][0]['ai_system'] for m in ambiguous[own[0]])}): a person checks")
        integration, short, value_case = [], [], []
        for doc, text in sorted(plans.items()):
            for sentence in _sentences(text):
                for c in _clauses(sentence):
                    spans = [m.span() for n in own for m in patterns[n].finditer(c)]
                    if not spans:
                        continue
                    if doc.split("/", 1)[0] == "value":
                        value_case.append(doc)
                    planned = [r for r in RULES if (r["status"].startswith("high-risk") or r["status"] == "prohibited")
                               and any(_near(c, spans, m) for m in r["match"].finditer(c))]
                    rebrand = high_risk and any(_near(c, spans, m) for m in REBRAND.finditer(c))
                    modify = high_risk and any(_near(c, spans, m) for m in MODIFY.finditer(c))
                    if not ((planned and not high_risk) or rebrand or modify):
                        continue
                    if NEGATIVE.search(c):
                        integration.append(f"The buyer's plan ({doc}) mentions a high-risk use, a rebrand or a retrain "
                                           "for it in a negative sentence: a person reads it")
                        short.append(f"{doc} mentions a high-risk use in a negative sentence: a person reads it")
                        continue
                    if planned and not high_risk:
                        short.append(f"{doc} plans a high-risk use: the buyer's group would become its provider (Art. 25(1)(c))")
                        integration.append(
                            f"The buyer's plan ({doc}) would put it to a use the EU AI Act lists as high-risk "
                            f"({'; '.join(r['short'] for r in planned)}): the buyer's group would then be its provider, "
                            "with the provider's duties (EU AI Act Article 25(1)(c)); a person confirms the EU applies")
                    if rebrand:
                        short.append(f"{doc} puts the buyer's name on it: the buyer's group would become its provider (Art. 25(1)(a))")
                        integration.append(f"The buyer's plan ({doc}) puts its own name on a high-risk system: the buyer's "
                                           "group would then be its provider (EU AI Act Article 25(1)(a)); a person confirms")
                    if modify:
                        short.append(f"{doc} changes it: if substantial, the buyer's group would become its provider (Art. 25(1)(b))")
                        integration.append(f"The buyer's plan ({doc}) changes a high-risk system: if the change is "
                                           "substantial, the buyer's group would be its provider (EU AI Act Article "
                                           "25(1)(b)); a person confirms")
        worst = min((SEVERITY_RANK.get(str(f.get("severity")), 3) for f in group_findings), default=3)
        spelled = {n: named[n][0]["ai_system"] for n in all_names}
        display = sorted(own, key=lambda n: (-len(named[n]), len(n), n))[0] if own else all_names[0]
        rows.append({
            "system": spelled[display], "also_called": [spelled[n] for n in own if n != display],
            "parts": [spelled[n] for n in part_names], "named": True,
            "departments": sorted({str(f.get("department")) for f in group_findings}),
            "findings": [str(f.get("id", "")) for f in group_findings],
            "worst": {v: k for k, v in SEVERITY_RANK.items()}[worst],
            "came_in": came_in + (["offered to customers: the company is likely its provider, the role with the most "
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

    # data room sentences that mention AI where no live finding's quote covers the AI words
    quoted = [re.sub(r"\s+", " ", str(f.get("quote", ""))).strip().lower() for f in live]
    unreported = []
    for doc, text in scanned.items():
        for sentence in _sentences(_body(text)):
            if not AI_WORDS.search(sentence):
                continue
            rest = re.sub(r"\s+", " ", sentence).strip().lower()
            for q in quoted:
                if q and q in rest:
                    rest = rest.replace(q, " ")
                elif rest.rstrip(". ") and rest.rstrip(". ") in q:
                    rest = ""
            if AI_WORDS.search(rest):
                unreported.append({"document": doc, "sentence": sentence})
    by_document = {}
    for u in unreported:
        by_document[u["document"]] = by_document.get(u["document"], 0) + 1
    return {"systems": rows, "unreviewed": unreported[:MAX_UNREVIEWED],
            "unreviewed_more": max(0, len(unreported) - MAX_UNREVIEWED), "unreported_by_document": by_document,
            "ai_findings_without_a_system": [str(f.get("id", "")) for f in unnamed],
            "coverage": ("AI systems the findings name or quote, joined across departments; how each came in, what the "
                         "data room lacks for it, and what the buyer's own plans would change, all from the documents' "
                         "own words by fixed rules. A system no document names, and wording the rules do not know, can be "
                         "missed: a person checks")}
