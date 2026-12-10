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
  - from anywhere else: outside this check (local law applies).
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
  Taylor Wessing, Dealing with cross-border transfers and other data protection issues in M&A deals: during due
  diligence personal data may flow to parties outside the EEA; put a transfer safeguard in place for any recipient
  outside the UK or the EU/EEA, and do not assume the data room terms cover it.
This is a checklist for the people advising on the deal, not legal advice.
"""
import re
from pathlib import Path

import yaml

from src.diligence.ai_estate import NEGATIVE
from src.diligence.countries import WORLD, WORLD_ALIASES
from src.guardrails.guardrails import clean_text

NOT_READ = ("hr",)  # employee data is the HR clean team's: its route is shown, its words are never read here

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
STATUSES = (NEEDS_SAFEGUARD, ADEQUATE_IF, UNKNOWN, OUTSIDE, ADEQUATE, INSIDE)  # the order rows are shown in
UK_RULE = "UK GDPR Chapter V"
EU_RULE = "EU GDPR Chapter V"
KINDS = ("documents", "due diligence", "data room", "HR clean team", "buyer's plan")
TAYLOR_WESSING = ("https://www.taylorwessing.com/en/global-data-hub/2021/april---data-exports/"
                  "dealing-with-cross-border-transfers-and-other-data-protection-issues-in-ma-deals")


def country(text) -> str | None:
    """One country (or the EEA unnamed) for a whole value such as a setting, or None."""
    if not isinstance(text, str) or not text.strip():
        return None
    t = clean_text(text.strip())[0]
    if t == EEA_UNNAMED or t in COUNTRIES:
        return t
    if t in _ACRONYM:
        return _ACRONYM[t]
    m = NAMES.fullmatch(t)
    if m:
        low = m.group(0).lower()
        return ALIASES.get(low) or LOWER.get(low)  # an ambiguous name ("Congo", "Korea") is never guessed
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


def rule(origin, destination, is_country=True) -> tuple:
    """(law, status, condition) for one route, from the fixed lists above."""
    if origin is None:
        return "", UNKNOWN, "where the seller is was not given"
    if destination is None:
        return (UK_RULE if origin == UK else EU_RULE if origin in EEA else ""), UNKNOWN, "where it goes was not given"
    if not is_country:
        return (UK_RULE if origin == UK else EU_RULE if origin in EEA else ""), UNKNOWN, \
            "not one country: a person checks where it is"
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
    return "", OUTSIDE, f"data leaving {origin}: local law applies, outside this UK and EU check"


SHORT_PARTIAL = {(UK, "Canada"): "only if PIPEDA applies", (UK, "Japan"): "only private sector, under the APPI",
                 (UK, US): "only under the UK Extension to the Data Privacy Framework",
                 ("EEA", "Canada"): "only commercial organisations",
                 ("EEA", US): "only Data Privacy Framework participants"}


def short(origin, destination, status, condition) -> str:
    """The rule in a few words, for the slide (the full wording is in the notes and the handover notes)."""
    side = "UK" if origin == UK else "EU"
    if status == INSIDE:
        return "No restricted transfer: " + condition
    if status == ADEQUATE:
        return f"Covered: {side} adequacy"
    if status == ADEQUATE_IF:
        return "In part: " + SHORT_PARTIAL.get((UK if origin == UK else "EEA", destination), "a person checks")
    if status == NEEDS_SAFEGUARD:
        return f"Needs a safeguard: no {side} adequacy"
    if status == OUTSIDE:
        return "Outside this check: local law"
    return "A person checks: " + condition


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
    for key in parties:
        value = raw.get(key)
        if value is None:
            continue
        c = country(value) if isinstance(value, str) else None
        if c is None:
            problems.append(f"the deal parties file gives {key.replace('_', ' ')} a value the map does not know as a "
                            "country: left as not given")
        parties[key] = c
    return parties, problems


def _sentences(text: str) -> list:
    """Sentences with invisible characters removed, look-alike letters made Latin (the input gate's own routine) and
    every kind of space made one plain space, so "United\u00a0States" still reads as the United States."""
    return [re.sub(r"\s+", " ", clean_text(s.strip())[0]) for s in _SENTENCE.split(text) if s.strip()]


def _route(routes, origin, place, is_country, kind, what):
    law, status, condition = rule(origin, place, is_country)
    key = (kind, origin, place)
    r = routes.get(key)
    if r is None:
        r = routes[key] = {"from": origin or "not given", "to": place or "not given", "kind": kind, "what": what,
                           "rule": law, "status": status, "condition": condition,
                           "short": short(origin, place, status, condition), "documents": [],
                           "personal_data": [], "safeguard_named": [], "safeguard_missing": [], "maybe_not": []}
    return r


def _add(r, key, doc):
    if doc and doc not in r[key]:
        r[key].append(doc)


def build(texts: dict, parties: dict | None = None, problems=()) -> dict:
    """texts: {department: {document name: text}}, as the shield passed them to the agents.
    parties: from load_parties (where the seller, the buyer, the data room provider and the buyer's hosting are)."""
    parties = {k: (parties or {}).get(k) for k in ("seller", "buyer", "data_room", "buyer_hosting")}
    seller = parties["seller"]
    routes, read, hr_present = {}, set(), False
    for dept, documents in (texts.items() if isinstance(texts, dict) else []):
        if not isinstance(dept, str) or not isinstance(documents, dict):
            continue
        if dept.lower() in NOT_READ:
            hr_present = hr_present or bool(documents)
            continue
        read.add(dept.lower())
        for name, text in sorted(documents.items(), key=lambda kv: str(kv[0])):
            if not isinstance(text, str):
                continue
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
    # the routes the deal itself creates, from the deal team's settings
    _route(routes, seller, parties["buyer"], True, "due diligence",
           "the data room's personal data disclosed to the buyer's reviewers")
    _route(routes, seller, parties["data_room"], True, "data room",
           "documents uploaded to the data room provider")
    if hr_present:
        _route(routes, seller, parties["buyer"], True, "HR clean team",
               "employee data for the buyer's HR clean team (its documents are not read here)")
    rows = sorted(routes.values(), key=lambda r: (STATUSES.index(r["status"]), KINDS.index(r["kind"]), r["to"]))
    return {"checked": True, "parties": {k: v or "not given" for k, v in parties.items()},
            "parties_given": all(parties[k] for k in ("seller", "buyer", "data_room")),
            "problems": [p for p in problems if isinstance(p, str)], "routes": rows, "read": sorted(read),
            "compliance_read": "compliance" in read, "hr_present": hr_present,
            "questions": _questions(rows, "compliance" in read, seller),
            "steps": _steps(rows, parties),
            "coverage": ("Every data room sentence (HR documents left out) that names a country, a cloud region or a "
                         "place together with storing, sending or accessing data, plus the routes the deal creates. "
                         "A place written in a way the lists do not know can be missed: a person checks")}


THE = {UK, US, "Netherlands", "Philippines", "United Arab Emirates", "Czech Republic", "Republic of Korea",
       "Faroe Islands", "Isle of Man"}


def _in(place: str) -> str:
    return "the " + place if place in THE else place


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
        elif r["status"] in (NEEDS_SAFEGUARD, ADEQUATE_IF):
            out.append(f"Which safeguard covers the personal data held in or sent to {_where(r)}: standard contractual "
                       "clauses, the UK IDTA or Addendum, or binding corporate rules? Please share it and its transfer "
                       "risk assessment.")
    if compliance_read and not any(r["kind"] == "documents" for r in rows):
        out.append(f"Please list every country outside {seller or 'the seller country'} where personal data is "
                   "stored, accessed or supported from, and the safeguard for each.")
    return out


def _steps(rows, parties) -> list:
    out = []
    if not all(parties[k] for k in ("seller", "buyer", "data_room")):
        missing = [k.replace("_", " ") for k in ("seller", "buyer", "data_room") if not parties[k]]
        out.append(f"Deal team to set where the {', '.join(missing)} {'is' if len(missing) == 1 else 'are'} "
                   "(deal_parties.yaml), so the deal's own routes can be checked")
    for r in rows:
        if r["kind"] == "due diligence" and r["status"] in (NEEDS_SAFEGUARD, ADEQUATE_IF):
            out.append(f"General Counsel to put a transfer safeguard in place before the buyer's reviewers in {_in(r['to'])} "
                       f"see personal data in the data room ({r['condition']}); the data room terms may not cover it "
                       "(Taylor Wessing)")
        elif r["kind"] == "data room" and r["status"] in (NEEDS_SAFEGUARD, ADEQUATE_IF):
            out.append(f"General Counsel to check the data room provider's contract covers its hosting in {_in(r['to'])} "
                       f"({r['condition']})")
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
