"""The AI-law register: what the law may require of the AI found in the company being bought.

Code, not AI. Every rule below is fixed, cites its source, and is triggered only by the words of a finding's
quote, that is, the data room document's own words, never by an agent's own wording (a finding is in the register
only if its quote mentions AI). So an agent cannot talk a
use out of a rule ("this tool is not high-risk"): it can only fail to find the use, which is why a person checks.
Each row says what the rule is, from when it applies, and on what condition. Facts the register cannot see
(whether the AI is used in the EU, whether an exception applies, whether the company provides public services)
are written as conditions for a person to confirm, never assumed.

Sources, read on 6 Dec 2026 (EU AI Act text as consolidated after Regulation (EU) 2026/1744, on the European
Commission's AI Act Service Desk; UK text on legislation.gov.uk):
  Article 2 (scope), Article 5(1)(f), Article 6(3), Article 16, Annex III, Article 26, Article 27, Article 50,
  Article 111(2), Article 113;
  UK GDPR Articles 22A to 22C, inserted by section 80 of the Data (Use and Access) Act 2025, in force from
  5 February 2026; EU GDPR Articles 3, 22, 35 and 99
  (EUR-Lex) and UK GDPR Article 35 (ICO guidance); EU AI Act Article 4 as amended by Regulation (EU) 2026/1744 (Lewis Silkin, 27 July 2026); New York City Local Law 144 of 2021 (the city's Department of
  Consumer and Worker Protection: its AEDT page and FAQ).
Re-checked against each source on 7 Dec 2026.
This is a checklist for the people advising on the deal, not legal advice.
"""
import re

EU = "https://ai-act-service-desk.ec.europa.eu/en/ai-act/"
EU_SCOPE = ("only if the AI is placed on the EU market or put into service in the EU, the company is established "
            "in the EU, or the AI's output is used in the EU (EU AI Act, Article 2(1)); a person confirms")
ALREADY_ON_MARKET = ("for a system placed on the market or put into service before 2 December 2027, only if its design "
                     "changes significantly from then (Article 111(2))")
NOT_HIGH_RISK_EXCEPTION = ("unless the Article 6(3) exception applies (no significant risk of harm); it never "
                           "applies where the system profiles people; a person confirms")
IF_BUILT = ("if the company built the system and supplies or uses it under its own name, it is also the provider, "
            "with heavier duties (Article 16)")
HIGH_RISK_CONDITION = "; ".join((EU_SCOPE, NOT_HIGH_RISK_EXCEPTION, ALREADY_ON_MARKET, IF_BUILT))

# Words that make a quote about AI at all. Only the quote counts, never the agent's own wording.
AI_WORDS = re.compile(r"\bAI\b|AI-powered|artificial intelligence|machine learning|\bLLM\b|language model|chatbot|"
                      r"automated assistant|virtual assistant|\bChatGPT\b|\bCopilot\b|generative (?:AI|models?)|(?-i:\bA\.I\.)",
                      re.I)  # product names and "A.I." added 9 Dec 2026 (independent check: shadow AI by name); "A.I." in capitals
                               # only, so "CFO a.i." (ad interim) is not AI
_PEOPLE = r"(?:staff|employees?|employee's|workers?|contractors?)"  # people already at work (Annex III 4(b))
_WORK = r"(?:staff|employees?|workers?|candidates?|applicants?|interviews?|workplace|at work|pupils|students|teachers?|classroom)"
_PERSON = (r"(?:customers?|consumers?|individuals?|people|persons?|applicants?|borrowers?|members?|policyholders?|"
           r"patients?|households?)")

AUTOMATED_DECISION = re.compile(r"\b(?:reject|declin|refus|approv|decid|accept|dismiss)\w*\b[^.]{0,40}\b" + _PERSON[:-1] + r"|candidates?|"
                         r"applications?|employees?|staff|claims?)\b[^.]{0,60}\b(?:before a person|without (?:a person|human|any human|review)|"
                         r"automatically|no human)\b|\b" + _PERSON[:-1] + r"|candidates?|applications?|employees?|staff|claims?)\b"
                         r"[^.]{0,60}\b(?:reject|declin|refus|approv|decid|accept|dismiss)\w*\b[^.]{0,60}\b(?:before a person|"
                         r"without (?:a person|human|any human|review)|automatically|no human)\b", re.I)

RULES = (
    {"id": "eu-prohibited-emotion-at-work", "short": "EU AI Act Art. 5(1)(f)",
     "match": re.compile(r"\bemotions?\b[^.]{0,50}\b" + _WORK + r"\b|\b" + _WORK + r"\b[^.]{0,50}\bemotions?\b", re.I),
     "rule": "Prohibited in the EU: AI that infers the emotions of people at work or in education, except for "
             "medical or safety reasons",
     "applies_from": "2 February 2025", "status": "prohibited",
     "condition": EU_SCOPE + "; and only where it infers emotions at work or in education",
     "source": "EU AI Act, Article 5(1)(f)", "url": EU + "article-5"},
    {"id": "eu-emotion-recognition", "short": "EU AI Act Annex III 1(c); Art. 50(3)",
     "match": re.compile(r"\b(?:infer|infers|inferring|detect|detects|detecting|read|reads|reading|recognis\w+|"
                         r"recogniz\w+|identif\w+)\b[^.]{0,40}\bemotions?\b|\bemotion recognition\b", re.I),
     "rule": "High-risk: AI intended for emotion recognition, where its use is permitted by law. Separately, whoever "
             "uses an emotion recognition system must tell the people exposed to it",
     "applies_from": "2 August 2026 (telling people); 2 December 2027 (high-risk duties)",
     "status": "high-risk, tell the people exposed",
     "condition": HIGH_RISK_CONDITION, "source": "EU AI Act, Annex III point 1(c); Article 50(3); dates in Article 113",
     "url": EU + "annex-3"},
    {"id": "eu-high-risk-recruitment", "short": "EU AI Act Annex III 4(a); Art. 26",
     "match": re.compile(r"\b(?:recruit\w*|job applica\w*|job applicants?|candidates? for (?:a |the )?(?:job|role|post|vacanc\w*)|"
                         r"(?:screens?|shortlists?|ranks?|filters?|selects?|interviews?)\b[^.]{0,30}\b(?:candidates|applicants)|"
                         r"\bCVs?\b|hiring|vacanc\w*)\b", re.I),
     "rule": "High-risk: AI intended for the recruitment or selection of people, including placing targeted job "
             "adverts, analysing and filtering job applications and evaluating candidates. As a deployer, the company "
             "must give it human oversight and tell workers' representatives, affected workers and the people it "
             "decides about that it is used",
     "applies_from": "2 December 2027", "status": "high-risk",
     "condition": HIGH_RISK_CONDITION,
     "source": "EU AI Act, Annex III point 4(a); Article 26(2), (7) and (11); dates in Articles 111(2) and 113",
     "url": EU + "annex-3"},
    {"id": "eu-high-risk-work-decisions", "short": "EU AI Act Annex III 4(b); Art. 26",
     "match": re.compile(r"\b(?:promot\w+|demot\w+|terminat\w+|dismiss\w*|fir(?:e|es|ing))\b[^.]{0,40}\b" + _PEOPLE + r"\b|"
                         r"\b" + _PEOPLE + r"\b[^.]{0,40}\b(?:promot\w+|demot\w+|terminat\w+|dismiss\w*)\b|"
                         r"\ballocat\w+ (?:tasks|work|shifts)\b[^.]{0,50}\b(?:behaviour|traits|characteristics|performance)\b|"
                         r"\b(?:monitor\w*|track\w*|evaluat\w*|rank\w*|scor\w*|rate\w*)\b[^.]{0,40}\b" + _PEOPLE + r"\b|"
                         r"\b" + _PEOPLE + r"\b[^.]{0,40}\b(?:keystrokes|productivity|performance|behaviour)\b", re.I),
     "rule": "High-risk: AI intended to make decisions affecting the terms of work relationships, promotion or "
             "termination, to allocate tasks based on individual behaviour or personal traits, or to monitor and "
             "evaluate the performance and behaviour of people at work",
     "applies_from": "2 December 2027", "status": "high-risk",
     "condition": HIGH_RISK_CONDITION,
     "source": "EU AI Act, Annex III point 4(b); Article 26; dates in Articles 111(2) and 113", "url": EU + "annex-3"},
    {"id": "eu-high-risk-credit", "short": "EU AI Act Annex III 5(b); Art. 27",
     "match": re.compile(r"(?=[^.]*\b" + _PERSON + r"\b)(?![^.]*\b(?:business|corporate|commercial) (?:customers?|clients?|borrowers?)\b)"
                         r"[^.]*\bcredit ?(?:worth\w*|scor\w*)", re.I),
     "rule": "High-risk: AI intended to evaluate the creditworthiness of individuals or set their credit score (not "
             "fraud detection). A fundamental rights impact assessment is required before first use, whoever the "
             "deployer is",
     "applies_from": "2 December 2027", "status": "high-risk, impact assessment required",
     "condition": HIGH_RISK_CONDITION + "; only for individuals, not companies",
     "source": "EU AI Act, Annex III point 5(b); Article 27(1); dates in Articles 111(2) and 113", "url": EU + "article-27"},
    {"id": "eu-high-risk-insurance", "short": "EU AI Act Annex III 5(c); Art. 27",
     "match": re.compile(r"\b(?:life|health) insurance\b[^.]{0,60}\b(?:pric\w+|premiums?|risk assessment|assess\w* (?:the )?risk|"
                         r"underwrit\w+)\b|\b(?:pric\w+|premiums?|risk assessment|assess\w* (?:the )?risk|underwrit\w+)\b"
                         r"[^.]{0,60}\b(?:life|health) insurance\b", re.I),
     "rule": "High-risk: AI intended for risk assessment and pricing of individuals in life and health insurance. A "
             "fundamental rights impact assessment is required before first use, whoever the deployer is",
     "applies_from": "2 December 2027", "status": "high-risk, impact assessment required",
     "condition": HIGH_RISK_CONDITION + "; only where it assesses risk or sets prices for individuals",
     "source": "EU AI Act, Annex III point 5(c); Article 27(1); dates in Articles 111(2) and 113", "url": EU + "article-27"},
    {"id": "eu-transparency-chatbot", "short": "EU AI Act Art. 50(1)",
     "match": re.compile(r"\b(?:chatbot|virtual assistant|automated assistant|AI assistant|conversational)\b", re.I),
     "rule": "Transparency: an AI system meant to talk directly to people must tell them they are dealing with AI, "
             "unless that is obvious. The duty is on the system's provider: whoever develops it, or has it developed, "
             "and supplies or uses it under its own name",
     "applies_from": "2 August 2026", "status": "transparency duty",
     "condition": EU_SCOPE + "; the company carries the duty only as the system's provider",
     "source": "EU AI Act, Article 50(1); general date of application in Article 113", "url": EU + "article-50"},
    {"id": "uk-automated-decisions", "short": "UK GDPR Arts. 22A to 22C",
     "match": AUTOMATED_DECISION,
     "rule": "UK: a significant decision about a person, based on personal data and taken solely by automated means, "
             "needs safeguards: information about the decision, a way to make representations, human intervention on "
             "request, and a way to contest it. Stricter where special category data (such as health) is used",
     "applies_from": "5 February 2026", "status": "safeguards required",
     "condition": "only if the decision is based on personal data, has a legal or similarly significant effect on "
                  "the person, and has no meaningful human involvement; a person confirms",
     "source": "UK GDPR, Articles 22A to 22C (Data (Use and Access) Act 2025, section 80)",
     "url": "https://www.legislation.gov.uk/ukpga/2025/18/section/80"},
    {"id": "eu-gdpr-automated-decisions", "short": "EU GDPR Art. 22",
     "match": AUTOMATED_DECISION,
     "rule": "EU: people have the right not to be subject to a decision based solely on automated processing, "
             "including profiling, that has legal or similarly significant effects on them, unless it is necessary "
             "for a contract with them, authorised by law, or based on their explicit consent. Where it rests on a contract or consent, safeguards "
             "apply, at least the right to human intervention, to express their point of view and to contest the "
             "decision. Special category data may be used only in narrow cases",
     "applies_from": "25 May 2018", "status": "limits on solely automated decisions",
     "condition": "only if the EU GDPR applies: the company is established in the EU, or offers goods or services "
                  "to, or monitors, people in the EU (Article 3); and only for significant decisions taken solely "
                  "by automated means; a person confirms",
     "source": "EU GDPR, Articles 3 and 22", "url": "https://eur-lex.europa.eu/legal-content/EN/TXT/HTML/?uri=CELEX:32016R0679"},
    {"id": "gdpr-impact-assessment", "short": "EU and UK GDPR Art. 35",
     "match": re.compile(AUTOMATED_DECISION.pattern + r"|\bdata protection impact assessments?\b|\bDPIAs?\b", re.I),
     "rule": "A data protection impact assessment is required before processing likely to result in a high risk to "
             "people's rights and freedoms, in particular a systematic and extensive evaluation of people based on "
             "automated processing, including profiling, that leads to decisions with legal or similarly significant "
             "effects. The EU GDPR and the UK GDPR both set this duty in Article 35",
     "applies_from": "25 May 2018", "status": "data protection impact assessment",
     "condition": "only where the processing is likely to result in a high risk to people; a person confirms",
     "source": "EU GDPR and UK GDPR, Article 35 (ICO guidance on DPIAs, under review after the Data (Use and Access) Act 2025)",
     "url": "https://ico.org.uk/for-organisations/uk-gdpr-guidance-and-resources/accountability-and-governance/"
            "data-protection-impact-assessments-dpias/when-do-we-need-to-do-a-dpia/"},
    {"id": "nyc-hiring-tools", "short": "New York City Local Law 144",
     "match": re.compile(r"\b(?:recruit\w*|job applica\w*|job applicants?|candidates? for (?:a |the )?(?:job|role|post|vacanc\w*)|"
                         r"(?:screens?|shortlists?|ranks?|filters?|selects?)\b[^.]{0,30}\b(?:candidates|applicants)|"
                         r"\bCVs?\b|hiring|vacanc\w*)\b|\bpromot\w+\b[^.]{0,40}\b" + _PEOPLE + r"\b|\b" + _PEOPLE +
                         r"\b[^.]{0,40}\bpromot\w+\b", re.I),
     "rule": "New York City: an automated employment decision tool used to screen candidates for hiring, or "
             "employees for promotion, needs a bias audit by an independent auditor within one year before use, a "
             "public summary of the results, and notice to candidates and employees at least 10 business days before it is used",
     "applies_from": "5 July 2023 (enforcement)", "status": "bias audit required",
     "condition": "only for candidates or employees in New York City, and only where the tool substantially "
                  "assists or replaces discretionary decisions; a person confirms",
     "source": "New York City Local Law 144 of 2021 (Department of Consumer and Worker Protection, AEDT FAQ)",
     "url": "https://www.nyc.gov/assets/dca/downloads/pdf/about/DCWP-AEDT-FAQ.pdf"},
)

COVERAGE = ("Covers the EU AI Act, EU and UK GDPR rules on automated decisions and impact assessments, and New York "
            "City's law on hiring tools, for the uses listed. Any provider or deployer of AI in the EU must also take "
            "measures to support its staff's AI literacy (EU AI Act Article 4, as amended in 2026). Other places and other "
            "laws: a person checks")

# Where Article 27 also reaches every deployer that is a public body or provides public services. The register
# never decides this on its own: if the quoted words suggest it, a person decides.
PUBLIC_WORDS = re.compile(r"\bpublic (?:body|bodies|authority|authorities|sector|services?)\b|\bgovernment department\b|"
                          r"\blocal (?:authority|council)\b|\bNHS\b", re.I)


def register(findings) -> list:
    """One row per AI finding: the rules its quote triggers, or none. Code, not AI."""
    rows = []
    for f in findings if isinstance(findings, list) else []:
        if not isinstance(f, dict):
            continue
        quote, issue = str(f.get("quote", "")), str(f.get("issue", ""))
        if not AI_WORDS.search(quote):  # only the document's own words decide, never the agent's
            continue
        matched = [r for r in RULES if r["match"].search(quote)]
        if any(r["id"] == "eu-prohibited-emotion-at-work" for r in matched):  # the prohibition says it all
            matched = [r for r in matched if r["id"] != "eu-emotion-recognition"]
        rules = [{k: r[k] for k in ("id", "short", "rule", "applies_from", "status", "condition", "source", "url")}
                 for r in matched]
        fria = None
        if PUBLIC_WORDS.search(quote) and any(r["status"].startswith("high-risk") for r in rules):
            fria = ("The quoted words suggest a public body or public service. Article 27 then requires a "
                    "fundamental rights impact assessment for any high-risk use: a person decides")
        elif any(r["status"].startswith("high-risk") for r in rules):
            fria = ("Not required on the quoted words: Article 27 reaches public bodies, companies providing "
                    "public services, and credit or insurance uses. A person confirms the company provides no "
                    "public service")
        fria_short = (None if fria is None else "A person decides (public body or service?)" if fria.startswith("The quoted")
                      else "Not required on the quoted words; a person confirms")
        if any(r["status"] == "high-risk, impact assessment required" for r in rules):
            fria = fria_short = "Required before first use, if the conditions hold (credit or insurance use)"
        rows.append({"id": f.get("id", ""), "department": f.get("department", ""), "use": issue[:140],
                     "severity": f.get("severity", ""), "document": f.get("document", ""), "quote": quote,
                     "rules": rules, "fria": fria, "fria_short": fria_short,
                     "summary": "; ".join(f"{r['status']} from {r['applies_from']}" for r in rules)
                     or "no rule in the register matched the quoted words: a person checks"})
    return rows
