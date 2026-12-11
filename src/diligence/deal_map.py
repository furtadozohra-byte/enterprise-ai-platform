"""The deal map: where the target's personal data goes across borders, and which rule each route falls under.

Code, not AI. It reads the data room text the shield passed to the agents (never an HR document) for sentences that
name a country, a region or a cloud region together with storing, hosting, sending or accessing data, and adds the
routes the deal itself creates: the seller's room disclosed to the buyer's reviewers, the room's own provider, the
employee data the HR clean team receives (never read here: its route is shown, its words stay with HR), and the
buyer's own plans to move the target's systems. Where the seller, the buyer and the data room provider are comes
from the deal team's own settings (data/deal_parties.yaml for the fictional sample deal), never from the seller.

For each route it says which rule applies, from fixed lists:
  - from the UK (UK GDPR Chapter V): no restricted transfer inside the UK; covered by UK adequacy regulations for the
    countries the ICO lists as fully adequate; covered only in part for Canada, Japan and the United States; otherwise
    a safeguard is needed (the IDTA, the Addendum or binding corporate rules) with a transfer risk assessment, or an
    exception;
  - from the EEA (EU GDPR Chapter V): no restricted transfer inside the EEA; covered by an EU adequacy decision for
    the countries the European Commission lists, with the United States covered only for organisations in the
    EU-US Data Privacy Framework and Canada for commercial organisations; otherwise a safeguard such as the EU
    standard contractual clauses, or an exception;
  - from Switzerland, Brazil, India, China, Singapore, Japan, South Africa, Nigeria, Kenya or the United States: that
    country's own rule book (RULEBOOKS below), read on 10 Dec 2026 (the United States on 11 Dec 2026) from its
    regulator or statute,
    or a law firm's report of it; one country's adequacy finding is never
    borrowed for another;
  - from anywhere else: outside this check (local law applies).
A multinational seller's group companies (seller_entities in the settings) each get their own routes to the buyer,
the data room provider and the HR clean team.
The code concludes nothing about whether a transfer is lawful: each route is listed for General Counsel, with the
documents behind it and the questions for the seller. A place it cannot tie to one country ("overseas", "Asia",
"us-east-1" is tied, "ap-southeast-1" is not) is listed as a place a person checks, never dropped. A sentence that may
say the data is not there ("is not stored in the United States") is still listed, marked for a person.

Sources, read on 10 Dec 2026:
  European Commission, Adequacy decisions (the list of recognised countries, territories and organisations):
  https://commission.europa.eu/law/law-topic/data-protection/international-dimension-data-protection/adequacy-decisions_en
  ICO, Is the restricted transfer covered by adequacy regulations? (full and partial UK adequacy, 15 Jan 2026):
  https://ico.org.uk/for-organisations/uk-gdpr-guidance-and-resources/international-transfers/adequacy-regulations/is-the-restricted-transfer-covered-by-adequacy-regulations
  ICO, What are standard data protection clauses (the UK IDTA and the Addendum)?, and the ICO glossary (appropriate
  safeguards need a transfer risk assessment)
  European Commission, Standard Contractual Clauses (SCC)
  Rule books (each read on 10 Dec 2026; the links are in RULEBOOKS): Swiss Federal Office of Justice, Annex 1 to the
  Data Protection Ordinance, and the FDPIC; ANPD Resolutions CD/ANPD 32/2026 and 19/2024 (Baker McKenzie); Japan's PPC
  (Baker McKenzie, 15 Jan 2026); Singapore PDPC, the Transfer Limitation Obligation; Cyberspace Administration of China,
  Provisions on Promoting and Regulating Cross-Border Data Flows (2024); India's DPDP Act and Rules (Hogan Lovells);
  POPIA sections 57 and 72 (CMS); Nigeria NDPC, GAID 2025; Kenya ODPC, Guidance Note on Cross-border Data Transfers;
  US Department of Justice, Data Security Program, and 28 CFR Part 202 (read 11 Dec 2026).
  Taylor Wessing, Dealing with cross-border transfers and other data protection issues in M&A deals: during due
  diligence personal data may flow to parties outside the EEA; put a transfer safeguard in place for any recipient
  outside the UK or the EU/EEA, and do not assume the data room terms cover it.
This is a checklist for the people advising on the deal, not legal advice.
"""
import hashlib
import re
import unicodedata
from pathlib import Path

import yaml

from src.diligence.ai_estate import NEGATIVE
from src.diligence.countries import WORLD, WORLD_ALIASES
from src.diligence.dataroom import DEPARTMENTS, HR_FOLDER_NAMES
from src.guardrails.guardrails import clean_text

NOT_READ = HR_FOLDER_NAMES  # employee data is the HR clean team's: its route is shown, its words are never read here
# The areas a document can be listed under: the workflow's own department names. Any other key (only a direct
# caller can pass one) is listed as "other", so no text but the deal team's own area names reaches the pack.
AREAS = tuple(d for d in DEPARTMENTS if d != "hr") + ("change", "value", "other")


def label(area: str, name: str) -> str:
    """How a document is named in the pack: the deal team's own area and a short reference (the first 8
    characters of the SHA-256 of its path in the data room), never the seller's file or folder name, which is the
    seller's own text and can say anything."""
    return f"{area} document {hashlib.sha256(name.encode('utf-8')).hexdigest()[:8]}"


def area_of(dept):
    """The department key as the pack may show it ("other" for any key the workflow does not use), or None for a
    key that is not text."""
    if not isinstance(dept, str):
        return None
    a = re.sub(r"[\s_\-]+", " ", unicodedata.normalize("NFKC", dept).replace(".", "")).strip().lower()
    return a if a in AREAS or hr_words(a) else "other"


def hr_words(text: str) -> bool:
    """A name that means HR (HR, Human Resources, People, Personnel and the other names in HR_FOLDER_NAMES)."""
    t = re.sub(r"[\s_\-]+", " ", unicodedata.normalize("NFKC", text).replace(".", "")).strip().lower()
    return any(re.search(rf"(?:^| ){w}(?: |$)", t) for w in NOT_READ)


def hr_path(name: str) -> bool:
    """An HR folder (or an HR file) anywhere in a document's path, such as Legal/1.4 HR/policy.txt."""
    parts = name.split("/")
    return any(hr_words(re.sub(r"^[\d.\s]+", "", part.rsplit(".", 1)[0] if i == len(parts) - 1 else part))
               for i, part in enumerate(parts))

UK = "United Kingdom"
US = "United States"
EEA_UNNAMED = "the EEA (country not named)"
EEA = ("Austria", "Belgium", "Bulgaria", "Croatia", "Cyprus", "Czech Republic", "Denmark", "Estonia", "Finland",
       "France", "Germany", "Greece", "Hungary", "Ireland", "Italy", "Latvia", "Lithuania", "Luxembourg", "Malta",
       "Netherlands", "Poland", "Portugal", "Romania", "Slovakia", "Slovenia", "Spain", "Sweden",
       "Iceland", "Norway", "Liechtenstein", EEA_UNNAMED)
# The ICO's list of full UK adequacy, beyond the EEA (read 10 Dec 2026)
UK_FULL = ("Andorra", "Argentina", "Faroe Islands", "Gibraltar", "Guernsey", "Isle of Man", "Israel", "Jersey",
           "New Zealand", "Switzerland", "Uruguay", "Republic of Korea")
UK_PARTIAL = {
    "Canada": "only if the information is subject to Canada's PIPEDA",
    "Japan": "only for private sector organisations within Japan's APPI",
    US: "only for personal information transferred under the UK Extension to the EU-US Data Privacy Framework",
}
# The European Commission's list (read 10 Dec 2026); the UK is on it
EU_FULL = ("Andorra", "Argentina", "Brazil", "Faroe Islands", "Guernsey", "Israel", "Isle of Man", "Japan", "Jersey",
           "New Zealand", "Republic of Korea", "Switzerland", UK, "Uruguay")
EU_PARTIAL = {
    "Canada": "only for commercial organisations",
    US: "only for commercial organisations participating in the EU-US Data Privacy Framework",
}
OTHER = ("India", "Philippines", "South Africa", "China", "Hong Kong", "Singapore", "Australia", "Mexico", "Ukraine",
         "Russia", "United Arab Emirates", "Vietnam", "Malaysia", "Egypt", "Turkey", "Serbia", "Pakistan", "Sri Lanka",
         "Bangladesh", "Nigeria", "Kenya", "Morocco", "Colombia", "Chile", "Indonesia", "Thailand", "Taiwan",
         "Saudi Arabia", "Qatar", "Belarus")
# every country and territory in ISO 3166-1 (src/diligence/countries.py): one the map does not know would be missed
COUNTRIES = tuple(dict.fromkeys((UK, US, "Canada", "Japan", "Brazil") + EEA[:-1] + UK_FULL + OTHER + WORLD))

# Other names for a country, matched whole and in any case (longest first, so "Northern Ireland" is never Ireland
# and "New Jersey" is never Jersey)
ALIASES = {
    "great britain": UK, "britain": UK, "england": UK, "scotland": UK, "wales": UK, "northern ireland": UK,
    "united states of america": US, "new jersey": US, "czechia": "Czech Republic", "the netherlands": "Netherlands",
    "holland": "Netherlands", "south korea": "Republic of Korea", "korea, republic of": "Republic of Korea",
    "türkiye": "Turkey", "turkiye": "Turkey", "uae": "United Arab Emirates", "faroes": "Faroe Islands",
    "european union": EEA_UNNAMED, "european economic area": EEA_UNNAMED, "slovak republic": "Slovakia",
    "dubai": "United Arab Emirates", "abu dhabi": "United Arab Emirates",
    # places that share a name with a country, read as the right one (independent check, 10 Dec 2026)
    "new england": US, "jersey city": US, "new mexico": US, "new south wales": "Australia",
}
# Names that could be either of two places: listed for a person, never guessed
AMBIGUOUS = {"georgia": "Georgia (the country or the US state)", "korea": "Korea (North or South)",
             "congo": "Congo (the Republic or the Democratic Republic)"}
# Countries that are also people's names ("Chad sent the files") count only after a place word ("in Jordan"), and
# ones that are also ordinary words ("china plates") only when written with a capital letter
PERSON_NAMES = {"chad", "jordan"}
ORDINARY_WORDS = {"china", "turkey", "jersey", "chile", "guinea"}
# Short forms, matched only in capitals ("us" and "uk" in ordinary text are not countries)
ACRONYMS = re.compile(r"(?<![\w.])(US|U\.S\.(?:A\.)?|USA|UK|U\.K\.|EU|EEA|UAE)(?![\w-])")
# The name of a law, a safeguard or a body is not a place ("the EU SCCs", "the UK GDPR", "the EU-US Data Privacy
# Framework", "the EU AI Act"); "EU" and "EEA" count only after a place word ("in the EU", "to the EEA")
LEGAL_AFTER = re.compile(r"\s*(?:-|GDPR|SCCs?\b|standard contractual|AI Act|Act\b|Extension|IDTA|Addendum|law|"
                         r"Data Protection|adequacy|Commission|rules?\b|regulations?\b|representative|Directive|"
                         r"Data Privacy|Data Act|data protection)", re.I)
PLACE_BEFORE = re.compile(r"\b(?:in|into|to|within|inside|across|from|throughout|on)\s+(?:the\s+)?$", re.I)
_ACRONYM = {"US": US, "U.S.": US, "U.S.A.": US, "USA": US, "UK": UK, "U.K.": UK, "EU": EEA_UNNAMED,
            "EEA": EEA_UNNAMED, "UAE": "United Arab Emirates"}
# Cloud regions: the provider's own codes (us-east-1, eu-west-2, uksouth); one that names no single country is a
# place a person checks
CLOUD = re.compile(r"\b(us|eu|uk|ca|ap|sa|me|af|il|mx)-(?:gov-)?(?:east|west|north|south|central|northeast|"
                   r"southeast|northwest|southwest)-\d\b|\b(uksouth|ukwest)\b")
_CLOUD = {"us": US, "uksouth": UK, "ukwest": UK}  # an eu- code can be London or Zurich: a person checks
OUTSIDE_OF = re.compile(r"\boutside (?:of )?(?:the )?(?:UK|EU|EEA|United Kingdom|European Union|European Economic "
                        r"Area|US|United States|[A-Z][a-z]+)\b")
VAGUE = re.compile(r"\b(?:overseas|offshore|abroad|Asia[- ]Pacific|APAC|Asia|Middle East|Africa|Latin America|"
                   r"the Americas|North America|South America|Europe)\b")
def _usual_spellings(names: dict) -> dict:
    """Other usual spellings of each name: without accents ("Curacao"), without a bracketed part ("Saint Martin"),
    "St" or "St." for "Saint", and a straight or curly apostrophe (independent check, 10 Dec 2026)."""
    import unicodedata
    out = {}
    for low, canon in names.items():
        forms = {low, re.sub(r"\s*\(.*?\)", "", low).strip()}
        forms |= {unicodedata.normalize("NFKD", f).encode("ascii", "ignore").decode() for f in list(forms)}
        forms |= {re.sub(r"^saint ", p, f) for f in list(forms) for p in ("st ", "st. ")}
        forms |= {f.replace("'", "\u2019") for f in list(forms)} | {f.replace("\u2019", "'") for f in list(forms)}
        for f in forms:
            if f and f not in out and f not in AMBIGUOUS:
                out[f] = canon
    return out


ALIASES = {**{k: v for k, v in WORLD_ALIASES.items() if k not in AMBIGUOUS}, **ALIASES,
           "macau": "Macao", "macedonia": "North Macedonia", "timor leste": "Timor-Leste", "new guinea": "Papua New Guinea"}
ALIASES = {**_usual_spellings({**{c.lower(): c for c in COUNTRIES}, **ALIASES}), **ALIASES}
LOWER = {c.lower(): c for c in COUNTRIES}
_NAMES = sorted(set([c.lower() for c in COUNTRIES] + list(ALIASES) + list(AMBIGUOUS)), key=len, reverse=True)
NAMES = re.compile(r"\b(" + "|".join(re.escape(n) for n in _NAMES) + r")\b", re.I)

DATA = re.compile(r"\b(?:stor\w*|host\w*|held|hold\w*|process\w*|back(?:ed)?[- ]?ups?|backed up|replicat\w*|"
                  r"transferr?\w*|sent|send\w*|access\w*|kept|keeps?|located|servers?|data cent(?:re|er)s?|"
                  r"support(?:ed)? (?:team|from|desk)|outsourc\w*|offshor\w*|copied|copies|export\w*|shared|"
                  r"moved?|moving|migrat\w*|region|support\w*|provided from|based in|operated from|run from|"
                  r"managed from|team in)\b", re.I)
PERSONAL = re.compile(r"\b(?:personal (?:data|information)|customers?|shoppers?|employees?|staff|users?|patients?|"
                      r"consumers?|purchase histor\w*|contact details|names|e-?mail addresses|members?|subscribers?|"
                      r"candidates?|applicants?|individuals|people)\b", re.I)
SAFEGUARD = (r"transfer (?:risk |impact )?assessments?|\bTRAs?\b|\bTIAs?\b|safeguards?|standard contractual clauses|"
             r"\bSCCs?\b|\bIDTA\b|(?:international data transfer |UK )?addendum|binding corporate rules|\bBCRs?\b|"
             r"data transfer agreements?|Data Privacy Framework|\bDPF\b|UK Extension")
_SAFEGUARD = re.compile(SAFEGUARD, re.I)
MISSING = re.compile(r"(?:\bwithout\b|\bno\b|\bnot\b|\bnever\b|\bmissing\b|\black\w*|\babsent\b|n[\'’]t\b)"
                     r"[^.;]{0,60}?(?:" + SAFEGUARD + r")|(?:" + SAFEGUARD + r")[^.;]{0,40}?\b(?:has not|have not|"
                     r"was not|were not|is not|are not|not yet|never|missing|outstanding|to be (?:signed|done|agreed))\b",
                     re.I)
PLAN = re.compile(r"\b(?:mov\w*|migrat\w*|consolidat\w*|bring\w*|switch\w*)\b[^.;]{0,80}?\bbuyer'?s?\b"
                  r"[^.;]{0,40}?\b(?:contract|cloud|hosting|systems?|platform|data cent(?:re|er)s?|servers?|tenancy)\b"
                  r"|\bbuyer'?s?\b[^.;]{0,40}?\b(?:cloud|hosting|systems?|platform)\b[^.;]{0,60}?\b(?:mov\w*|migrat\w*)\b",
                  re.I)
_SENTENCE = re.compile(r"(?<![Ss]t\.)(?<!\bU\.S\.)(?<!\bU\.K\.)(?<=[.!?])\s+|\n+")  # "St. Lucia" stays whole
NEGATIVE_REACH = 40

# What each route's status means, shown on the slide
INSIDE = "no restricted transfer"
ADEQUATE = "covered by adequacy"
ADEQUATE_IF = "covered only in part"
NEEDS_SAFEGUARD = "needs a safeguard or an exception"
OUTSIDE = "outside this check"
UNKNOWN = "a person checks"
ALLOWED = "allowed unless restricted"
STATUSES = (NEEDS_SAFEGUARD, ADEQUATE_IF, UNKNOWN, ALLOWED, OUTSIDE, ADEQUATE, INSIDE)  # the order rows are shown in
UK_RULE = "UK GDPR Chapter V"
EU_RULE = "EU GDPR Chapter V"
KINDS = ("documents", "due diligence", "data room", "HR clean team", "buyer's plan")

# Country rule books (read on 10 Dec 2026): where personal data may go FROM a seller outside the UK and the EU, each from
# that country's own regulator or statute, or a law firm's report of it. "adequate" lists the places its law recognises; "partial" the places it
# recognises only in part; "otherwise" what is needed for anywhere else. A country not here is outside this check.
EEA_ONLY = EEA[:-1]
RULEBOOKS = {
    "Switzerland": {
        "law": "Swiss FADP Article 16", "adj": "Swiss", "read": "10 Dec 2026",
        "adequate": EEA + ("Andorra", "Argentina", "Faroe Islands", "Gibraltar", "Guernsey", "Isle of Man",
                                "Israel", "Jersey", "Monaco", "New Zealand", UK, "Uruguay"),
        "partial": {"Canada": "only where PIPEDA, or a provincial act much like it, applies",
                    US: "only for organisations certified under the Swiss-US Data Privacy Framework"},
        "otherwise": ("not on Annex 1 of the Swiss Data Protection Ordinance: standard data protection clauses "
                      "recognised by the FDPIC (the EU clauses with Swiss changes), binding corporate rules, or an "
                      "exception in Article 17"),
        "ask": "standard data protection clauses recognised by the FDPIC, or binding corporate rules",
        "short": "Needs a safeguard: no Swiss adequacy",
        "sources": ["https://www.bj.admin.ch/en/recognition-by-switzerland-of-states-that-guarantee-an-adequate-level-of-data-protection",
                    "https://www.edoeb.admin.ch/en/cross-border-transfer-of-personal-data"]},
    "Brazil": {
        "law": "LGPD Article 33", "adj": "Brazilian", "read": "10 Dec 2026",
        "adequate": EEA,  # Resolution CD/ANPD 32/2026 (26 Jan 2026): the EU, with Iceland, Liechtenstein, Norway
        "partial": {},
        "otherwise": ("no Brazilian adequacy decision (the ANPD recognises only the EU and the EEA, Resolution CD/ANPD "
                      "32/2026): the ANPD standard contractual clauses (Resolution CD/ANPD 19/2024), adopted without "
                      "change, specific clauses or binding corporate rules approved by the ANPD, or another basis in "
                      "Article 33"),
        "ask": "the ANPD standard contractual clauses, or clauses or binding corporate rules the ANPD approved",
        "short": "Needs a safeguard: no Brazilian adequacy",
        "sources": ["https://www.bakermckenzie.com/en/insight/publications/2026/01/brazil-and-european-union-mutual-data-protection-adequacy-decision",
                    "https://www.gov.br/anpd/pt-br/assuntos/assuntos-internacionais/international-affairs"]},
    "Japan": {
        "law": "APPI Article 28", "adj": "Japanese", "read": "10 Dec 2026",
        "adequate": EEA + (UK,),  # the countries the PPC has designated
        "partial": {},
        "covered_note": ("for the overseas transfer rule (Article 28) only: giving data to any third party still needs "
                         "consent or an exception under Article 27"),
        "otherwise": ("not a country the PPC recognises (only the EEA and the UK): the person's consent after being told "
                      "the country, its protection system and the recipient's measures, or a recipient with a system "
                      "meeting the PPC's standards (a data transfer agreement, or APEC or Global CBPR certification)"),
        "ask": "the people's informed consent, or a data transfer agreement or CBPR certification meeting the PPC's "
               "standards",
        "short": "Needs consent or PPC-standard measures",
        "sources": ["https://www.bakermckenzie.co.jp/wp/wp-content/uploads/20260115_Client-Alert_IPTech_ENG.pdf"]},
    "Singapore": {
        # re-read on 11 Dec 2026: the PDPC guidelines page cited on 10 Dec was gone. Sources: the statute; the
        # Regulations' amendment history on Singapore Statutes Online; IMDA (it recognises the Global CBPR and PRP
        # certifications under the PDPA); and Drew & Napier's June 2026 note (the APEC split by recipient role)
        "law": "PDPA section 26", "adj": "Singapore", "read": "11 Dec 2026", "adequate": (), "partial": {},
        "otherwise": ("Singapore lists no country: the recipient must be bound by legally enforceable obligations giving "
                      "comparable protection (a law, a contract, binding corporate rules) or hold a specified "
                      "certification (for the APEC systems, CBPR for a recipient receiving the data as an "
                      "organisation, CBPR or PRP for a data intermediary; IMDA says Singapore also recognises the Global "
                      "CBPR and PRP certifications), unless an exception such as consent applies (PDP Regulations 2021, "
                      "amended on 2 March 2026 by S 86/2026 and on 1 September 2026 by S 580/2026: a person checks "
                      "which certifications the current text names)"),
        "ask": "a contract or binding corporate rules giving comparable protection, or the recipient's APEC or Global "
               "CBPR or PRP certification",
        "short": "Needs enforceable obligations",
        "sources": ["https://sso.agc.gov.sg/Act/PDPA2012?ProvIds=pr26-",
                    "https://sso.agc.gov.sg/SL/PDPA2012-S63-2021",
                    "https://www.imda.gov.sg/how-we-can-help/globalcbpr",
                    "https://www.drewnapier.com/DrewNapier/media/DrewNapier/"
                    "OneTrust-DataGuidance-Singapore-Data-Protection-2026-Overview-Guidance-Note.pdf"]},
    "China": {
        "law": "PIPL Article 38", "adj": "Chinese", "read": "10 Dec 2026", "adequate": (), "partial": {},
        "otherwise": ("China lists no country: a CAC security assessment is required for a critical operator, for "
                      "important data, or for more than 1 million people's non-sensitive or 10,000 people's sensitive "
                      "personal information a year; otherwise the CAC standard contract filed with the provincial CAC, "
                      "or certification; unless an exemption in the CAC's 2024 provisions applies (such as cross-border "
                      "HR management strictly necessary under lawful labour rules or collective contracts, a contract "
                      "with the person, or fewer than 100,000 people's non-sensitive personal information since 1 "
                      "January, with no important data, by a company that is not a critical operator); the PIPL's own "
                      "duties to inform and get separate consent (Article 39) and to assess the impact (Article 55) "
                      "still apply"),
        "ask": "the CAC security assessment, the filed CAC standard contract or certification, or the exemption relied on",
        "short": "Needs a CAC route or an exemption",
        "sources": ["https://www.cac.gov.cn/2024-03/22/c_1712776625820516.htm",
                    "https://digichina.stanford.edu/work/translation-personal-information-protection-law-of-the-peoples-republic-of-china-effective-nov-1-2021/"]},
    "India": {
        "law": "DPDP Act 2023 section 16", "adj": "Indian", "read": "10 Dec 2026", "adequate": (), "partial": {},
        "allowed": ("India's DPDP Act allows transfers except to countries the Government restricts, under any "
                    "conditions it sets (section 16, Rule 15); none is restricted yet; as notified, the rule starts on "
                    "13 May 2027 (a 2026 proposal to bring it forward had not been notified when this was read: a "
                    "person checks the Gazette); until then the older IT Act rules on sensitive personal data may still "
                    "apply, a Significant Data Fiduciary may be told to keep some data in India (Rule 13(4)), and "
                    "sector rules may apply: a person checks"),
        "ask": "any Indian sector rule that keeps this data in India",
        "short": "Allowed: DPDP transfer rule from May 2027",
        "sources": ["https://www.hlc.com/en/publications/indias-digital-personal-data-protection-act-2023-brought-into-force-"]},
    "South Africa": {
        "law": "POPIA section 72", "adj": "South African", "read": "10 Dec 2026", "adequate": (), "partial": {},
        "otherwise": ("the Information Regulator lists no country: under section 72 the recipient must be bound by a "
                      "law, binding corporate rules or an agreement giving adequate protection, or the person consents, "
                      "or another ground applies; special or children's information sent to a country without adequate "
                      "protection needs the Regulator's prior authorisation (section 57)"),
        "ask": "the agreement or binding corporate rules relied on under section 72, and any prior authorisation",
        "short": "Needs a section 72 ground",
        "sources": ["https://cms.law/en/zaf/legal-updates/Managing-cross-border-data-transfers"]},
    "Nigeria": {
        "law": "Nigeria Data Protection Act 2023 sections 41 to 43", "adj": "Nigerian", "read": "10 Dec 2026",
        "adequate": (), "partial": {},
        "otherwise": ("no adequacy decision under the NDPA (GAID Schedule 2 mentions an older adequacy whitelist: a "
                      "person checks whether it still applies): an instrument the NDPC approves (binding corporate "
                      "rules, standard contractual clauses, a code of conduct or a certification) or another basis in "
                      "section 43, such as informed consent (GAID 2025, Article 45 and Schedule 5)"),
        "ask": "the NDPC-approved instrument relied on, or the section 43 basis",
        "short": "Needs an NDPC-approved route",
        "sources": ["https://ndpc.gov.ng/wp-content/uploads/2025/07/NDP-ACT-GAID-2025-MARCH-20TH.pdf"]},
    "Kenya": {
        "law": "Kenya Data Protection Act 2019 sections 48 to 50", "adj": "Kenyan", "read": "10 Dec 2026",
        "adequate": (), "partial": {},
        "otherwise": ("the Data Commissioner has made no adequacy decision: appropriate safeguards the company can prove "
                      "to the Data Commissioner on request, necessity, or consent (Regulation 40); sensitive data needs "
                      "consent and confirmed safeguards (section 49), and data processed for the state's strategic "
                      "interests must go through a server and data centre in Kenya, or keep at least one serving copy "
                      "there (section 50, Regulation 26)"),
        "ask": "the safeguards the company can prove to the Data Commissioner, and consent for any sensitive data",
        "short": "Needs provable safeguards",
        "sources": ["https://www.odpc.go.ke/wp-content/uploads/2026/04/Guidance-Note-on-Cross-border-Data-Transfers.pdf"]},
    # read on 11 Dec 2026: the DOJ's own page and the rule's text (eCFR)
    "United States": {
        "law": "DOJ Data Security Program (28 CFR Part 202)", "adj": "US", "read": "11 Dec 2026",
        "adequate": (), "partial": {},
        # 28 CFR 202.601 (countries of concern) and 202.208 (China includes Hong Kong and Macau)
        "restricted": ("China", "Hong Kong", "Macao", "Cuba", "Iran", "North Korea", "Russia", "Venezuela"),
        "restricted_when": ("a country of concern under the DOJ Data Security Program (28 CFR 202.601; China includes "
                            "Hong Kong and Macau): giving it, or a covered person, access to bulk US sensitive personal "
                            "data or US government-related data is prohibited or restricted: a person checks the data's "
                            "type and volume against the rule's bulk thresholds, and what the rule allows"),
        "allowed": ("the DOJ Data Security Program, in force since 8 April 2025, prohibits or restricts access by "
                    "countries of concern and covered persons linked to them, not transfers in general: a person "
                    "checks that no covered person could reach bulk US sensitive personal data or government-related "
                    "data this way, and any state or sector rule"),
        "ask": "the exemption, licence or volume test relied on under the DOJ Data Security Program",
        "ask_allowed": "the DOJ Data Security Program (a covered person's access), or a state or sector rule,",
        "short": "A person checks covered persons: DOJ rule",
        "short_restricted": "Needs a DOJ route: a country of concern",
        "sources": ["https://www.justice.gov/nsd/data-security",
                    "https://www.ecfr.gov/current/title-28/chapter-I/part-202/subpart-F",
                    "https://www.ecfr.gov/current/title-28/chapter-I/part-202/subpart-B/section-202.208"]},
}
# Where each country in the rule books sits, for the world map's legend
REGION = {**{c: "Europe" for c in EEA_ONLY + (UK, "Switzerland")}, "Brazil": "South America", "India": "South Asia",
          "China": "East Asia", "Japan": "East Asia", "Singapore": "South-East Asia", "South Africa": "Africa",
          "Nigeria": "Africa", "Kenya": "Africa", US: "North America"}
TAYLOR_WESSING = ("https://www.taylorwessing.com/en/global-data-hub/2021/april---data-exports/"
                  "dealing-with-cross-border-transfers-and-other-data-protection-issues-in-ma-deals")


def country(text) -> str | None:
    """One country (or the EEA unnamed) for a whole value such as a setting, or None."""
    if not isinstance(text, str) or not text.strip():
        return None
    t = clean_text(text.strip())[0]
    if t.lower() in AMBIGUOUS:  # "Georgia", "Congo", "Korea": the country or another place, never guessed
        return None
    if t == EEA_UNNAMED or t in COUNTRIES:
        return t
    if t in _ACRONYM:
        return _ACRONYM[t]
    m = NAMES.fullmatch(t)
    if m:
        low = m.group(0).lower()
        if low in AMBIGUOUS:  # "Georgia", "Congo", "Korea": never guessed
            return None
        return ALIASES.get(low) or LOWER.get(low)
    return None


def places(sentence: str) -> list:
    """[(place, start, is_country)] for every country, cloud region and vague place the sentence names."""
    found, used = [], bytearray(len(sentence))  # which characters a match already holds: one look per character

    class _Taken:
        def append(self, span):
            used[span[0]:span[1]] = b"\x01" * (span[1] - span[0])
    taken = _Taken()

    def free(a, b):
        return not any(used[a:b])
    for m in OUTSIDE_OF.finditer(sentence):  # "outside the UK" is never the UK
        found.append((m.group(0), m.start(), False))
        taken.append(m.span())
    for m in NAMES.finditer(sentence):
        if not free(*m.span()):
            continue
        low = m.group(0).lower()
        if low in PERSON_NAMES and not PLACE_BEFORE.search(sentence[max(0, m.start() - 20):m.start()]):
            continue
        if low in ORDINARY_WORDS and m.group(0).islower():
            continue
        if low in AMBIGUOUS:
            found.append((AMBIGUOUS[low], m.start(), False))
        else:
            found.append((ALIASES.get(low) or LOWER[low], m.start(), True))
        taken.append(m.span())
    for m in ACRONYMS.finditer(sentence):
        if not free(*m.span()):
            continue
        taken.append(m.span())
        if LEGAL_AFTER.match(sentence[m.end():m.end() + 40]):
            continue
        if m.group(1) in ("EU", "EEA") and not PLACE_BEFORE.search(sentence[max(0, m.start() - 20):m.start()]):
            continue
        found.append((_ACRONYM[m.group(1)], m.start(), True))
    for m in CLOUD.finditer(sentence):
        if free(*m.span()):
            code = (m.group(1) or m.group(2)).lower()
            found.append((_CLOUD[code], m.start(), True) if code in _CLOUD
                         else (f"cloud region {m.group(0)}", m.start(), False))
            taken.append(m.span())
    for m in VAGUE.finditer(sentence):
        if free(*m.span()):
            found.append((m.group(0), m.start(), False))
            taken.append(m.span())
    return found


def _law(origin) -> str:
    return UK_RULE if origin == UK else EU_RULE if origin in EEA else RULEBOOKS[origin]["law"] \
        if origin in RULEBOOKS else ""


def rule(origin, destination, is_country=True) -> tuple:
    """(law, status, condition) for one route, from the fixed lists above."""
    if origin is None:
        return "", UNKNOWN, "where the seller is was not given"
    if destination is None:
        return _law(origin), UNKNOWN, "where it goes was not given"
    if not is_country:
        return _law(origin), UNKNOWN, "not one country: a person checks where it is"
    if origin == UK:
        if destination == UK:
            return UK_RULE, INSIDE, "stays in the UK"
        if destination in EEA or destination in UK_FULL:
            return UK_RULE, ADEQUATE, "UK adequacy regulations"
        if destination in UK_PARTIAL:
            return UK_RULE, ADEQUATE_IF, "UK adequacy " + UK_PARTIAL[destination] + "; otherwise a safeguard"
        return UK_RULE, NEEDS_SAFEGUARD, ("no UK adequacy: the IDTA, the Addendum or binding corporate rules with a "
                                          "transfer risk assessment, or an exception")
    if origin in EEA:
        if destination in EEA:
            return EU_RULE, INSIDE, "stays in the EEA"
        if destination in EU_FULL:
            return EU_RULE, ADEQUATE, "an EU adequacy decision"
        if destination in EU_PARTIAL:
            return EU_RULE, ADEQUATE_IF, "EU adequacy " + EU_PARTIAL[destination] + "; otherwise a safeguard"
        return EU_RULE, NEEDS_SAFEGUARD, ("no EU adequacy: a safeguard such as the EU standard contractual clauses, "
                                          "or an exception")
    book = RULEBOOKS.get(origin)
    if book:
        if destination == origin:
            return book["law"], INSIDE, f"stays in {_in(origin)}"
        if destination in book.get("restricted", ()):
            return book["law"], NEEDS_SAFEGUARD, book["restricted_when"]
        if "allowed" in book:
            return book["law"], ALLOWED, book["allowed"]
        if destination in book["adequate"]:
            return book["law"], ADEQUATE, f"{book['adj']} law recognises {_in(destination)}" + (
                f", {book['covered_note']}" if book.get("covered_note") else "")
        if destination in book["partial"]:
            return book["law"], ADEQUATE_IF, (f"{book['adj']} recognition {book['partial'][destination]}; "
                                              "otherwise a safeguard")
        return book["law"], NEEDS_SAFEGUARD, book["otherwise"]
    return "", OUTSIDE, f"data leaving {origin}: local law applies, and this map has no rule book for it yet"


SHORT_PARTIAL = {(UK, "Canada"): "only if PIPEDA applies", (UK, "Japan"): "only private sector, under the APPI",
                 (UK, US): "only under the UK Extension to the Data Privacy Framework",
                 ("EEA", "Canada"): "only commercial organisations",
                 ("EEA", US): "only Data Privacy Framework participants",
                 ("Switzerland", "Canada"): "only where PIPEDA applies",
                 ("Switzerland", US): "only Swiss-US Data Privacy Framework members"}


def short(origin, destination, status, condition) -> str:
    """The rule in a few words, for the slide (the full wording is in the notes and the handover notes)."""
    book = RULEBOOKS.get(origin)
    side = "UK" if origin == UK else "EU" if origin in EEA else book["adj"] if book else ""
    if status == INSIDE:
        return "No restricted transfer: " + condition
    if status == ADEQUATE:
        return f"Covered: {side} adequacy" if not book else f"Covered: {side} law recognises it"
    if status == ADEQUATE_IF:
        return "In part: " + SHORT_PARTIAL.get((UK if origin == UK else "EEA" if origin in EEA else origin, destination),
                                               "a person checks")
    if status == NEEDS_SAFEGUARD:
        return book.get("short_restricted", book["short"]) if book else f"Needs a safeguard: no {side} adequacy"
    if status == ALLOWED:
        return book["short"] if book else "Allowed unless restricted"
    if status == OUTSIDE:
        return "Outside this check: no rule book yet"
    return "A person checks: " + condition


SETTINGS = ("seller", "buyer", "data_room", "buyer_hosting", "seller_entities", "sectors")  # sectors: sector_packs.py


def load_parties(path) -> tuple:
    """({seller, buyer, data_room, buyer_hosting}, problems) from the deal team's settings file. A missing file gives
    every party as not given; a value the map does not know as a country is not guessed."""
    parties = {"seller": None, "buyer": None, "data_room": None, "buyer_hosting": None}
    p = Path(path) if path else None
    if p is None or not p.is_file():
        return parties, ["no deal parties file was given (deal_parties.yaml): where the seller, the buyer and the "
                         "data room provider are is not known"]
    try:
        raw = yaml.safe_load(p.read_text(encoding="utf-8"))
    except (OSError, ValueError, yaml.YAMLError):
        return parties, ["the deal parties file could not be read: where the parties are is not known"]
    problems = []
    if not isinstance(raw, dict):
        return parties, ["the deal parties file is not a list of settings: where the parties are is not known"]
    for key in raw:
        if key not in SETTINGS:
            problems.append(f"the deal parties file has a setting the map does not know ({str(key)[:40]}): a person "
                            "checks it is not a misspelt one, and nothing in it is mapped")
    for key in list(parties):
        value = raw.get(key)
        if value is None:
            continue
        c = country(value) if isinstance(value, str) else None
        if c is None:
            problems.append(f"the deal parties file gives {key.replace('_', ' ')} a value the map does not know as a "
                            "country: left as not given")
        parties[key] = c
    if "seller_entities" in raw:  # a multinational seller: each group company and the country it is in
        listed = raw["seller_entities"]
        parties["entities"] = []
        if not isinstance(listed, list):
            problems.append("the deal parties file lists the seller's group companies in a form the map cannot read: "
                            "none is mapped")
            listed = []
        for i, e in enumerate(listed, 1):
            name = e.get("name") if isinstance(e, dict) else None
            c = country(e.get("country")) if isinstance(e, dict) and isinstance(e.get("country"), str) else None
            if not isinstance(name, str) or not name.strip() or len(name) > 120 or c is None:
                problems.append(f"group company {i} in the deal parties file has no name or a country the map does not "
                                "know: left out, and a person maps it")
                continue
            entity = {"name": clean_text(name.strip())[0], "country": c}
            if entity in parties["entities"]:
                problems.append(f"group company {i} in the deal parties file repeats an earlier one: listed once, and a "
                                "person checks the list")
                continue
            parties["entities"].append(entity)
    return parties, problems


def _sentences(text: str) -> list:
    """Sentences with invisible characters removed, look-alike letters made Latin (the input gate's own routine) and
    every kind of space made one plain space, so "United\u00a0States" still reads as the United States."""
    return [re.sub(r"\s+", " ", clean_text(s.strip())[0]) for s in _SENTENCE.split(text) if s.strip()]


def _route(routes, origin, place, is_country, kind, what, entities=()):
    law, status, condition = rule(origin, place, is_country)
    key = (kind, origin, place)
    r = routes.get(key)
    if r is None:
        r = routes[key] = {"from": origin or "not given", "to": place or "not given", "kind": kind, "what": what,
                           "rule": law, "status": status, "condition": condition,
                           "short": short(origin, place, status, condition), "documents": [],
                           "personal_data": [], "safeguard_named": [], "safeguard_missing": [], "maybe_not": [],
                           "entities": []}
    for name in entities:
        _add(r, "entities", name)
    return r


def _add(r, key, doc):
    if doc and doc not in r[key]:
        r[key].append(doc)


def build(texts: dict, parties: dict | None = None, problems=()) -> dict:
    """texts: {department: {document name: text}}, as the shield passed them to the agents.
    parties: from load_parties (where the seller, the buyer, the data room provider and the buyer's hosting are)."""
    entities = [e for e in ((parties or {}).get("entities") or []) if isinstance(e, dict)
                and isinstance(e.get("name"), str) and country(e.get("country")) == e.get("country")]
    named = (parties or {}).get("sectors")
    parties = {k: (parties or {}).get(k) for k in ("seller", "buyer", "data_room", "buyer_hosting")}
    if isinstance(named, list) and named:  # the deal team's sectors (sector_packs.py), carried so the record seals them
        parties["sectors"] = [s for s in named if isinstance(s, str)]
    seller = parties["seller"]
    routes, read, hr_present = {}, set(), False
    for dept, documents in (texts.items() if isinstance(texts, dict) else []):
        area = area_of(dept)
        if area is None or not isinstance(documents, dict):
            continue
        if hr_words(area):
            hr_present = hr_present or bool(documents)
            continue
        read.add(area)
        for name, text in sorted(documents.items(), key=lambda kv: str(kv[0])):
            if not isinstance(name, str) or not isinstance(text, str):
                continue
            if hr_path(name):  # an HR folder filed under another area: the HR clean team's, never read here
                hr_present = True
                continue
            name = label(area, name)  # never the seller's file or folder name
            for s in _sentences(text):
                if PLAN.search(s):
                    r = _route(routes, seller, parties["buyer_hosting"], True, "buyer's plan",
                               "the target's systems moved onto the buyer's after completion")
                    _add(r, "documents", name)  # and its places are still read below
                found = places(s)
                if not found or not DATA.search(s):
                    continue
                personal, missing = bool(PERSONAL.search(s)), bool(MISSING.search(s))  # once a sentence, not
                named = not missing and bool(_SAFEGUARD.search(s))                     # once a place
                for place, start, is_country in found:
                    if is_country and place == seller and len(found) > 1:
                        continue  # "copied from the UK to India": the route is the other place
                    r = _route(routes, seller, place, is_country, "documents", "data the documents say is held, sent or reached there")
                    _add(r, "documents", name)
                    if personal:
                        _add(r, "personal_data", name)
                    if missing:
                        _add(r, "safeguard_missing", name)
                    elif named:
                        _add(r, "safeguard_named", name)
                    if NEGATIVE.search(s[max(0, start - NEGATIVE_REACH):start]):
                        _add(r, "maybe_not", name)
    # the routes the deal itself creates, from the deal team's settings: one set from the seller, and one from each
    # of a multinational seller's group companies (each discloses its own people's data)
    origins = {seller: []} if seller or not entities else {}
    for e in entities:
        origins.setdefault(e["country"], []).append(e["name"])
    for origin, names in origins.items():
        _route(routes, origin, parties["buyer"], True, "due diligence",
               "the data room's personal data disclosed to the buyer's reviewers", names)
        _route(routes, origin, parties["data_room"], True, "data room",
               "documents uploaded to the data room provider", names)
        if hr_present:
            _route(routes, origin, parties["buyer"], True, "HR clean team",
                   "employee data for the buyer's HR clean team (its documents are not read here)", names)
    rows = sorted(routes.values(), key=lambda r: (STATUSES.index(r["status"]), KINDS.index(r["kind"]), r["to"],
                                                 r["from"]))
    entity_problems, unknown_settings = _problem_counts(problems)
    return {"checked": True, "parties": {k: v or "not given" for k, v in parties.items()},
            "entities": [{"name": e["name"], "country": e["country"]} for e in entities],
            "parties_given": all(parties[k] for k in ("seller", "buyer", "data_room")) and not entity_problems
            and not unknown_settings,
            "problems": [p for p in problems if isinstance(p, str)], "routes": rows, "read": sorted(read),
            "compliance_read": "compliance" in read, "hr_present": hr_present,
            "questions": _questions(rows, "compliance" in read, seller),
            "steps": _steps(rows, parties, entity_problems, unknown_settings),
            "coverage": ("Every data room sentence (HR documents left out) that names a country, a cloud region or a "
                         "place together with storing, sending or accessing data, plus the routes the deal creates. "
                         "A place written in a way the lists do not know can be missed: a person checks")}


def missing_group_routes(routes, entities, hr_present) -> list:
    """The routes a multinational seller's group companies must each have (to the buyer, to the data room, and to the
    HR clean team when HR documents are in the room) that a record lacks: one dropped by hand is damage, never clean."""
    have = {(r.get("kind"), r.get("from")) for r in routes if isinstance(r, dict)}
    needed = ("due diligence", "data room") + (("HR clean team",) if hr_present else ())
    return [f"{e['name']} ({e['country']}): {k}" for e in entities for k in needed if (k, e["country"]) not in have]


def tampered(m) -> list:
    """What in a deal map record no longer matches the map's own working: a route's slide wording, where the deal's own
    routes go, which group companies they carry, a group company's missing route, or the questions and steps. Any of
    these in a record means a person edited it by hand: the record is treated as damaged, never as clean."""
    out = []
    p = {k: (None if v == "not given" else v) for k, v in m["parties"].items()}
    entities = m.get("entities") or []
    names = {}
    for e in entities:
        names.setdefault(e["country"], set()).add(e["name"])
    origins = set(names) | ({p["seller"]} if p["seller"] or not entities else set())
    goes_to = {"due diligence": p["buyer"], "HR clean team": p["buyer"], "data room": p["data_room"],
               "buyer's plan": p["buyer_hosting"]}
    for r in m["routes"]:
        to = None if r["to"] == "not given" else r["to"]
        if r["short"] != short(country(r["from"]), country(to) if to else None, r["status"], r["condition"]):
            out.append(f"{r['kind']} {r['from']} to {r['to']}: its slide wording does not match its rule")
        if r["kind"] in goes_to and to != goes_to[r["kind"]]:
            out.append(f"{r['kind']} {r['from']} to {r['to']}: not where the deal team's settings say it goes")
        if r["kind"] in ("due diligence", "data room", "HR clean team"):
            frm = None if r["from"] == "not given" else r["from"]
            if frm not in origins or set(r["entities"]) != names.get(frm, set()):
                out.append(f"{r['kind']} from {r['from']}: not the seller's or one of its group companies' as listed")
    out += missing_group_routes(m["routes"], entities, m["hr_present"])
    entity_problems, unknown_settings = _problem_counts(m["problems"])
    if m["steps"] != _steps(m["routes"], p, entity_problems, unknown_settings):
        out.append("the steps do not match the routes")
    if m["questions"] != _questions(m["routes"], m["compliance_read"], p["seller"]):
        out.append("the questions for the seller do not match the routes")
    return out


THE = {UK, US, "Netherlands", "Philippines", "United Arab Emirates", "Czech Republic", "Republic of Korea",
       "Faroe Islands", "Isle of Man"}


def _in(place: str) -> str:
    return "the " + place if place in THE else place


def _from(r) -> str:
    """" from Brazil (Example Ltda)" for a group company's own route; nothing for a single seller."""
    return f" from {_in(r['from'])} ({', '.join(r['entities'])})" if r.get("entities") else ""


def _where(r) -> str:
    return f"{_in(r['to'])} ({', '.join(r['documents'])})" if r["documents"] else _in(r["to"])


def _questions(rows, compliance_read, seller) -> list:
    """Questions for the seller, worded by the platform (never the seller's words)."""
    out = []
    for r in rows:
        if r["kind"] != "documents" or r["status"] in (INSIDE,):
            continue
        if r["status"] == UNKNOWN and not r["to"].startswith("cloud region"):
            out.append(f"Which countries does \"{r['to']}\" cover in {', '.join(r['documents'])}, and what personal "
                       "data is stored or accessed there?")
        elif r["status"] == UNKNOWN:
            out.append(f"Which country is {r['to']} in ({', '.join(r['documents'])}), and what personal data is held "
                       "there?")
        elif r["status"] == ADEQUATE_IF and r["to"] == US:
            out.append(f"Is the recipient of the data held in the United States ({', '.join(r['documents'])}) "
                       "certified under the EU-US Data Privacy Framework and its UK Extension? If not, which safeguard "
                       "covers it? Please share it and its transfer risk assessment.")
        elif r["status"] in (NEEDS_SAFEGUARD, ADEQUATE_IF) and r["from"] in RULEBOOKS:
            out.append(f"Which route covers the personal data held in or sent to {_where(r)} from {_in(r['from'])}: "
                       f"{RULEBOOKS[r['from']]['ask']}? Please share it.")
        elif r["status"] in (NEEDS_SAFEGUARD, ADEQUATE_IF):
            out.append(f"Which safeguard covers the personal data held in or sent to {_where(r)}: standard contractual "
                       "clauses, the UK IDTA or Addendum, or binding corporate rules? Please share it and its transfer "
                       "risk assessment.")
        elif r["status"] == ALLOWED:
            book = RULEBOOKS.get(r["from"]) or {}
            out.append(f"Does {book.get('ask_allowed', book.get('ask', 'any local rule'))} apply to "
                       f"the personal data held in or sent to {_where(r)}?")
    if compliance_read and not any(r["kind"] == "documents" for r in rows):
        out.append(f"Please list every country outside {seller or 'the seller country'} where personal data is "
                   "stored, accessed or supported from, and the safeguard for each.")
    return out


def _problem_counts(problems) -> tuple:
    """(group companies the map could not read, settings it does not know) from the settings problems."""
    problems = [p for p in problems if isinstance(p, str)]
    return (sum("group compan" in p for p in problems),
            sum("setting the map does not know" in p for p in problems))


def _steps(rows, parties, entity_problems=0, unknown_settings=0) -> list:
    out = []
    if not all(parties[k] for k in ("seller", "buyer", "data_room")):
        missing = [k.replace("_", " ") for k in ("seller", "buyer", "data_room") if not parties[k]]
        out.append(f"Deal team to set where the {', '.join(missing)} {'is' if len(missing) == 1 else 'are'} "
                   "(deal_parties.yaml), so the deal's own routes can be checked")
    if entity_problems:
        out.append(f"Deal team to give a name and a country for {entity_problems} group compan"
                   f"{'y' if entity_problems == 1 else 'ies'} the map could not read (deal_parties.yaml), so their "
                   "routes can be checked")
    if unknown_settings:
        out.append(f"Deal team to check {unknown_settings} setting(s) in deal_parties.yaml the map does not know: a "
                   "misspelt one (such as seller_entity) means part of the deal is not mapped")
    for r in rows:
        if r["kind"] == "due diligence" and r["status"] in (NEEDS_SAFEGUARD, ADEQUATE_IF):
            out.append(f"General Counsel to put a transfer safeguard in place before the buyer's reviewers in {_in(r['to'])} "
                       f"see personal data in the data room{_from(r)} ({r['condition']}); the data room terms may not "
                       "cover it (Taylor Wessing)")
        elif r["kind"] == "due diligence" and r["status"] == ALLOWED:
            out.append(f"General Counsel to check no local rule stops personal data{_from(r)} reaching the buyer's "
                       f"reviewers in {_in(r['to'])} ({r['condition']})")
        elif r["kind"] == "data room" and r["status"] in (NEEDS_SAFEGUARD, ADEQUATE_IF):
            out.append(f"General Counsel to check the data room provider's contract covers its hosting in {_in(r['to'])}"
                       f"{_from(r)} ({r['condition']})")
        elif r["kind"] == "documents" and r["safeguard_missing"]:
            out.append(f"General Counsel to confirm the safeguard for data held in {_in(r['to'])}: "
                       f"{', '.join(r['safeguard_missing'])} says a transfer assessment or safeguard is missing")
        elif r["kind"] == "buyer's plan" and r["to"] == "not given":
            out.append("Buyer's IT lead to say where the target's systems will be hosted after the move in the buyer's "
                       f"plan ({', '.join(r['documents'])}), so the route can be checked")
        elif r["kind"] == "buyer's plan" and r["status"] in (NEEDS_SAFEGUARD, ADEQUATE_IF):
            out.append(f"General Counsel to set the safeguard for moving the target's data to {_in(r['to'])} "
                       f"({', '.join(r['documents'])}; {r['condition']})")
    return out
