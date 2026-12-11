"""Quantum readiness: where the target's encryption must change, and by when.

Code, not AI. Reads the data room text the shield passed to the agents (never an HR document, and never the buyer's
own plans) and lists:
  - every public-key method a document names (RSA, elliptic-curve, Diffie-Hellman, DSA), with NIST's dates: deprecated
    after 2030 and disallowed after 2035; SHA-1, disallowed after 2030; and DSA, no longer approved for new signatures since February 2023
    (FIPS 186-5). A mention is never dropped: one in a
    sentence that may say the method is retired is marked for a person to confirm;
  - whether the data room shows an inventory of where encryption is used, and a plan to move to post-quantum
    cryptography: the data room says there is none, names one, disagrees with itself, or does not mention one; a
    plan date after 2035 is shown against the NCSC's milestone;
  - post-quantum methods the documents name, and claims of being "quantum-safe" that name no standard;
  - documents that say how long data is kept, and documents that say a supplier handles encryption;
and turns each gap into a question for the seller. How the purchase agreement should allocate the risk is listed for
General Counsel to confirm; the code concludes nothing. The run record keeps each sentence; the questions and next
steps name only documents and methods, never a sentence's words. It can miss a method named in words it does not
know, or in a file the shield withheld: a person checks with the seller.

Sources, read on 10 Dec 2026:
  NIST IR 8547, Transition to Post-Quantum Cryptography Standards (final, 27 Oct 2026), Tables 2 and 4: ECDSA, EdDSA,
  RSA, finite field and elliptic curve Diffie-Hellman and MQV are "deprecated after 2030" and "disallowed after
  2035"; Table 8: SHA-1 is disallowed in validated cryptographic modules after 2030. FIPS 186-5, Digital Signature
  Standard (effective 3 Feb 2023): DSA is retained only for verifying existing signatures. Replacements: ML-KEM (FIPS 203),
  ML-DSA (FIPS 204), SLH-DSA (FIPS 205).
  NCSC, Timelines for migration to post-quantum cryptography: by 2028 a full discovery exercise and an initial plan;
  by 2031 the early, highest-priority migration activities; by 2035 migration of all systems, services and products.
  Freshfields, Quantum disentangled #2 (26 Feb 2026): data taken before a deal may only become readable after it has
  closed; diligence asks whether there is a complete inventory of cryptographic assets and a documented plan to
  migrate; buyers may seek cybersecurity warranties, quantum-specific indemnities, a covenant to carry out further
  post-quantum measures, or upgrades before closing.
  Clifford Chance, Do we know where our cryptography is? (7 Dec 2026): ask whether a cryptographic inventory or
  cryptographic bill of materials exists, how complete it is, and who is responsible for keeping it current.
  Australian Signals Directorate, Post-quantum questions to ask your vendors (with CISA and NSA): where cryptography
  is implemented, whether third-party dependencies introduce it, what is assumed about how long data lives, and
  which products will be ready before the end of 2030.
This is a checklist for the people advising on the deal, not legal or security advice.
"""
import re

from src.diligence.ai_estate import NEGATIVE, NOT_SCANNED
from src.diligence.deal_map import area_of, hr_path, hr_words, label
from src.guardrails.guardrails import clean_text

NIST = "https://csrc.nist.gov/pubs/ir/8547/final"
NCSC = "https://www.ncsc.gov.uk/guidance/pqc-migration-timelines"
DEPRECATED, DISALLOWED, NCSC_COMPLETE = 2030, 2035, 2035
# DSA is not in NIST IR 8547's tables: NIST's signature standard already retired it for new signatures
DSA_NOTE = "no longer approved for new signatures since February 2023 (FIPS 186-5)"
NCSC_MILESTONES = ("discovery and an initial plan by 2028", "the highest-priority moves by 2031",
                   "all systems, services and products by 2035")

SAYS_NONE = "the data room says there is none"
NAMED = "named in the data room"
DISAGREE = "the documents disagree: a person checks"
NOT_MENTIONED = "not mentioned in the data room"

_HYPHENS = re.compile("[‐‑‒–—―−﹣－]")
_SENTENCE = re.compile(r"(?<=[.!?])\s+|\n+")
_B, _E = r"(?<![A-Za-z0-9])", r"(?![A-Za-z])"  # "_" and digits separate words: TLS_ECDHE_RSA_WITH, id_rsa, RSA2048
# (method, pattern, NIST deprecated after, NIST disallowed after). DSA is not in NIST IR 8547's tables: no dates.
METHODS = (
    ("RSA", re.compile(r"(?<![A-Za-z])(?:RSA|rsa|Rsa)(?:[-_ ]?\d{3,5}(?!\d))?(?![a-z])|(?i:WithRSAEncryption|rsaEncryption)"),
     DEPRECATED, DISALLOWED),
    ("Elliptic-curve cryptography", re.compile(
        _B + r"(?:ECDSA|ECDHE?|ECMQV|EdDSA|Ed25519|Ed448|X25519|X448|Curve25519|Curve448|ECC|secp\d{3}[rk]1|prime256v1|"
        r"brainpoolP\d+[rt]1|(?:NIST )?P-?(?:256|384|521))" + _E + r"|\belliptic[- ]curves?\b", re.I), DEPRECATED, DISALLOWED),
    ("Diffie-Hellman", re.compile(r"\bDiffie[- ]Hellman\b|" + _B + r"(?:FFDHE?\d*|DHE|MODP|MQV)" + _E + r"|" + _B + r"(?-i:DH)" + _E,
                                  re.I), DEPRECATED, DISALLOWED),
    ("DSA", re.compile(r"(?<![A-Za-z0-9-])(?<!ML )(?<!SLH )(?<!ML_)(?<!SLH_)DSA" + _E + r"|\bssh-dss\b"), None, None),
    ("SHA-1", re.compile(_B + r"SHA-?1(?!\d)", re.I), None, DEPRECATED),
)
# a name that may not be about encryption at all ("ECC memory", "the RSA subsidiary", "part P-256"): marked for a
# person when nothing else in the sentence is about encryption, never dropped
AMBIGUOUS = re.compile(r"(?i:rsa|ecc|(?:nist )?p-?\d{3}|dh|dsa|mqv)")
CONTEXT = re.compile(r"encrypt|cryptograph|\bcrypto\b|\bkeys\b|\b(?:encryption|signing|private|public|cryptographic|ssh|"
                     r"host|session) keys?\b|\bkey (?:management|exchange|pairs?|lengths?|sizes?|agreement)\b|certificat|"
                     r"\balgorithms?\b|\bciphers?\b|\bTLS\b|\bSSL\b|\bVPN\b|\bSSH\b|\bIKE\b|\bIPsec\b|\bHTTPS\b|\bPKI\b|"
                     r"\bHSMs?\b|\bsign(?:s|ed|ing|atures?)?\b|\bhash\w*|\bCBOMs?\b", re.I)
POST_QUANTUM = re.compile(r"\bML-KEM(?:-\d+)?\b|\bML-DSA(?:-\d+)?\b|\bSLH-DSA\b|\bFIPS[- ]?20[345]\b|"
                          r"\bCRYSTALS-(?:Kyber|Dilithium)\b|\bKyber\b|\bDilithium\b|\bSPHINCS\+?|\bHQC\b|\bXMSS\b", re.I)
CLAIM = re.compile(r"\bquantum[- ](?:safe|resistant|resilient|proof|secure|ready|immune|protected)\b|\bpost-quantum[- ](?:ready|safe|secure)\b|"
                   r"\bPQC[- ]ready\b", re.I)
INVENTORY = re.compile(r"\binventor(?:y|ies)\b|\bCBOMs?\b|\bcryptographic bills? of materials?\b", re.I)
# an inventory of encryption itself: never a list of laptops, encrypted or not
_CRYPTO_NOUN = r"(?:encryption|cryptograph\w*|crypto|keys?|certificates?|algorithms?|ciphers?)"
ENCRYPTION_INVENTORY = re.compile(r"\bCBOMs?\b|\bcryptographic bills? of materials?\b|"
                                  r"\b" + _CRYPTO_NOUN + r"\s+(?:\w+\s+)?inventor(?:y|ies)\b|"
                                  r"\binventor(?:y|ies)\s+of\s+(?:\w+\s+){0,3}?" + _CRYPTO_NOUN + r"\b", re.I)
QUANTUM = re.compile(r"post-quantum|\bquantum\b|\bPQC\b", re.I)
PLAN = re.compile(r"\bplans?\b|\broadmaps?\b|\bmigrat\w*|\btransition\w*|\bprogramme\b|\bprogram\b|\bstrategy\b", re.I)
# none: a negative word close before the first inventory or plan word ("no inventory", "not started a plan") ...
NONE_WORDS = re.compile(r"\bnobody\b|\bnone\b|\black(?:s|ing)?\b|\bwithout\b|\babsent\b|\bmissing\b", re.I)
NONE_REACH = 40
IDIOMS = re.compile(r"\bno doubt\b|\bnot only\b|\bno later than\b|\bnone other than\b", re.I)
# ... or wording just after it that says it does not exist yet ("has not been started", "does not exist", "is
# planned for 2027", "does not mention quantum"); "the plan does not yet cover suppliers" is still a plan
NONE_AFTER = re.compile(
    r"^[^.;]{0,50}?\b(?:(?:has|have|had)(?: still)? (?:not|never) (?:yet )?(?:been )?(?:started|begun|created|built|"
    r"written|drawn up|done|carried out|prepared)|(?:is|are|was|were) not (?:yet )?(?:in place|available|started)|"
    r"do(?:es)?(?:n't| not) (?:exist|mention quantum|cover quantum|include quantum)|(?:is|are) (?:only )?planned\b|"
    r"planned for\b|(?:will|is to|are to) be (?:created|built|started|written|drawn up|prepared)|yet to be\b)", re.I)
CLAIM_DENIED_REACH = 30
RETIRED = re.compile(r"\breplac\w*|\bretir\w*|\bphas(?:e|ed|ing) out\b|\bmigrat\w* (?:away )?from\b|\bmoved away from\b|"
                     r"\bdecommission\w*|\bdeprecat\w*|\bupgraded from\b|\bremoved\b", re.I)
SUPPLIER = re.compile(r"\bsuppliers?\b|\bvendors?\b|\bproviders?\b|\bthird[- ]part(?:y|ies)\b|\bcloud\b|"
                      r"\bmanaged service\b|\boutsourc\w*", re.I)
_NUMBER_WORDS = {"one": 1, "two": 2, "three": 3, "four": 4, "five": 5, "six": 6, "seven": 7, "eight": 8, "nine": 9,
                 "ten": 10, "eleven": 11, "twelve": 12, "fifteen": 15, "twenty": 20, "twenty-five": 25, "thirty": 30,
                 "forty": 40, "fifty": 50}
_KEPT = r"\b(?:kept|retained|stored|held|archived|preserved|retains?|keeps?)\b"
RETENTION = re.compile(_KEPT + r"[^.;]{0,60}?\bfor (?:up to |at least |a minimum of |over |more than )?(\d{1,3}|"
                       + "|".join(_NUMBER_WORDS) + r") years?\b|\bretention period of (\d{1,3}|" + "|".join(_NUMBER_WORDS)
                       + r") years?\b|" + _KEPT + r"[^.;]{0,30}?\b(indefinitely|permanently|forever)\b", re.I)
YEAR = re.compile(r"(?<!\d)(20[2-9]\d)(?!\d)")  # "2040", "FY2040"
WHEN = re.compile(r"\b(?:complet\w*|finish\w*|scheduled|due|deadline|end(?:s|ing)?|by)\b", re.I)
MAX_SENTENCES = 20  # kept per row in the run record


def _sentences(text: str) -> list:
    """Sentences with invisible characters removed and look-alike letters made Latin (the input gate's own routine)."""
    return [clean_text(s.strip())[0] for s in _SENTENCE.split(_HYPHENS.sub("-", text)) if s.strip()]


def _says_none(sentence: str, topic: re.Pattern) -> bool:
    """A negative word within a short reach before the first topic word ("there is no inventory", "not started a
    post-quantum migration plan"), or wording just after it that says it does not exist yet ("the inventory has not
    been started"). A negative about something else ("the plan does not yet cover suppliers") is not an absence."""
    m = topic.search(sentence)
    if not m:
        return False
    before = IDIOMS.sub(" ", sentence[max(0, m.start() - NONE_REACH):m.start()])  # "no doubt" is not a "no"
    return bool(NEGATIVE.search(before) or NONE_WORDS.search(before) or NONE_AFTER.search(sentence[m.end():]))


def _status(said_none: list, named: list) -> str:
    if said_none and named:
        return DISAGREE
    return SAYS_NONE if said_none else NAMED if named else NOT_MENTIONED


def _years(word: str):
    """A number of years, or None for "indefinitely", "permanently" or "forever"."""
    word = word.lower()
    return int(word) if word.isdigit() else _NUMBER_WORDS.get(word)


def _list(items) -> str:
    items = list(items)
    return items[0] if len(items) == 1 else ", ".join(items[:-1]) + " and " + items[-1]


def build(texts: dict) -> dict:
    """texts: {department: {document name: text}}, as the shield passed them to the agents."""
    rows, pq, claims, long_life, suppliers = {}, {}, [], [], []
    inventory = {"none": [], "named": []}
    plan = {"none": [], "named": [], "after": set()}
    docs, read = 0, set()
    for dept, documents in (texts.items() if isinstance(texts, dict) else []):
        area = area_of(dept)
        if area is None or dept.lower() in NOT_SCANNED or hr_words(area) or not isinstance(documents, dict):
            continue
        for name, text in sorted(documents.items(), key=lambda kv: str(kv[0])):
            if not isinstance(name, str) or not isinstance(text, str) or hr_path(name):
                continue  # an HR folder filed under another area is the HR clean team's: never read here
            name = label(area, name)  # never the seller's own file or folder name, which can say anything
            docs += 1
            read.add(dept.lower())
            sentences = _sentences(text)
            for i, s in enumerate(sentences):
                about_encryption = bool(CONTEXT.search(s))
                for method, pattern, deprecated, disallowed in METHODS:
                    found = [m.group(0) for m in pattern.finditer(s)]
                    if not found:
                        continue
                    row = rows.setdefault(method, {"method": method, "named_as": [], "documents": [], "sentences": [],
                                                   "deprecated_after": deprecated, "disallowed_after": disallowed,
                                                   "maybe_retired": False, "maybe_not_encryption": True,
                                                   "status_note": DSA_NOTE if method == "DSA" else None})
                    row["named_as"] += [w for w in found if w not in row["named_as"]]
                    if name not in row["documents"]:
                        row["documents"].append(name)
                    if len(row["sentences"]) < MAX_SENTENCES:
                        row["sentences"].append(s)
                    row["maybe_retired"] |= bool(NEGATIVE.search(s) or RETIRED.search(s))
                    # one clear mention ("RSA-2048", "ECDSA", or "RSA" beside "keys") settles it for the whole row
                    if about_encryption or any(not AMBIGUOUS.fullmatch(w) for w in found):
                        row["maybe_not_encryption"] = False
                named_pq = [m.group(0) for m in POST_QUANTUM.finditer(s)]
                for w in named_pq:
                    pq.setdefault(w, name)
                claim = CLAIM.search(s)
                if (claim and not named_pq and not NEGATIVE.search(s[max(0, claim.start() - CLAIM_DENIED_REACH):claim.start()])
                        and name not in claims):
                    claims.append(name)
                if ENCRYPTION_INVENTORY.search(s):
                    inventory["none" if _says_none(s, INVENTORY) else "named"].append(name)
                if QUANTUM.search(s) and PLAN.search(s):
                    if _says_none(s, PLAN):
                        plan["none"].append(name)
                    else:
                        plan["named"].append(name)
                        # its dates, and those of the next sentence when it says when ("Completion is due in 2040")
                        nxt = sentences[i + 1] if i + 1 < len(sentences) and WHEN.search(sentences[i + 1]) else ""
                        plan["after"] |= {int(y) for y in YEAR.findall(s + " " + nxt) if int(y) > NCSC_COMPLETE}
                for m in RETENTION.finditer(s):
                    years = _years(m.group(1) or m.group(2) or m.group(3))
                    entry = {"document": name, "years": years}
                    if (years is None or years > 1) and entry not in long_life:
                        long_life.append(entry)
                if SUPPLIER.search(s) and about_encryption and name not in suppliers:
                    suppliers.append(name)
    methods = [rows[m] for m, *_ in METHODS if m in rows]
    inv = {"status": _status(inventory["none"], inventory["named"]),
           "documents": sorted(set(inventory["none"] + inventory["named"]))}
    pln = {"status": _status(plan["none"], plan["named"]), "documents": sorted(set(plan["none"] + plan["named"])),
           "after_2035": sorted(plan["after"])}
    return {"methods": methods, "inventory": inv, "plan": pln, "it_read": "it" in read,
            "post_quantum_named": [{"name": w, "document": d} for w, d in pq.items()],
            "claims": claims, "long_life": long_life, "suppliers": suppliers,
            "questions": _questions(methods, inv, pln, claims, long_life, suppliers),
            "steps": _steps(methods, inv, pln, claims, "it" in read),
            "coverage": (f"Read {docs} document(s) the agents received (HR documents and the buyer's own plans are not "
                         "read)" + ("" if "it" in read else "; no technology document was read in this run") +
                         ". It finds RSA, elliptic-curve, Diffie-Hellman, DSA and SHA-1 by name, and post-quantum "
                         "methods by their standard names; a method named in other words, or in a file the shield "
                         "withheld, can be missed")}


def _questions(methods, inv, pln, claims, long_life, suppliers) -> list:
    """Questions for the seller. They name documents and methods only, never a sentence's words."""
    out = []
    if inv["status"] in (NAMED, DISAGREE):
        out.append(f"The encryption inventory ({_list(inv['documents'])}): how complete is it, and who keeps it current?")
    else:
        out.append("Is there an inventory of where the company uses encryption (a cryptographic bill of materials)? "
                   "If so, how complete is it, and who keeps it current?")
    if pln["status"] in (NAMED, DISAGREE):
        out.append(f"The post-quantum plan ({_list(pln['documents'])}): which systems does it cover, how is it being "
                   f"carried out and monitored, and do its dates meet the NCSC milestones ({_list(NCSC_MILESTONES)})?")
    else:
        out.append("Is there a documented plan to move to post-quantum cryptography, with dates against the NCSC "
                   f"milestones ({_list(NCSC_MILESTONES)})?")
    for r in methods:
        when = (f"NIST deprecates it after {r['deprecated_after']} and disallows it after {r['disallowed_after']}"
                if r["deprecated_after"] else f"NIST disallows it in validated modules after {r['disallowed_after']}"
                if r["disallowed_after"] else f"NIST's signature standard: {r.get('status_note') or DSA_NOTE}")
        out.append(f"{r['method']} ({_list(r['documents'])}): which systems use it, what data does each protect, is any "
                   f"of it hardcoded or tied to hardware, and when will each move to a replacement? {when}.")
    if claims:
        out.append(f"What evidence supports the quantum-safe claim in {_list(claims)}: which standard does it use?")
    out.append("Which suppliers provide or manage encryption for the company's systems"
               + (f" (named in {_list(suppliers)})" if suppliers else "")
               + ", and which of their products will be ready for post-quantum cryptography before the end of 2030?")
    out.append("Which data must stay confidential beyond 2030, and how is it encrypted in transit and at rest?"
               + (" The data room says some data is kept for more than a year or indefinitely ("
                  + _list(sorted({e['document'] for e in long_life})) + ")." if long_life else ""))
    return out


def _steps(methods, inv, pln, claims, it_read=True) -> list:
    out = []
    if not it_read:
        out.append("Technology lead to check the target's encryption with the seller: no technology document was read "
                   "in this run, so the encryption check is incomplete")
    if methods:
        public = [r["method"] for r in methods if r["deprecated_after"]]
        sha = [r["method"] for r in methods if not r["deprecated_after"] and r["disallowed_after"]]
        undated = [r["method"] for r in methods if not r["deprecated_after"] and not r["disallowed_after"]]
        out.append("Technology lead to confirm where the target's encryption must change: "
                   + "; ".join(([f"{_list(public)} named in the data room (NIST: deprecated after {DEPRECATED}, "
                                 f"disallowed after {DISALLOWED})"] if public else [])
                               + ([f"{_list(sha)} (NIST: disallowed in validated modules after {DEPRECATED})"] if sha else [])
                               + ([f"{_list(undated)} ({DSA_NOTE})"] if undated else []))
                   + (" (a sentence may say it is retired: confirm)" if any(r["maybe_retired"] for r in methods) else "")
                   + (" (a name may not be about encryption: confirm)"
                      if any(r.get("maybe_not_encryption") for r in methods) else ""))
    if pln["after_2035"]:
        out.append(f"Technology lead to check the date(s) named with the post-quantum plan "
                   f"({_list([str(y) for y in pln['after_2035']])}): later than the NCSC's milestone to complete "
                   f"migration by {NCSC_COMPLETE}")
    if methods or claims or inv["status"] != NAMED or pln["status"] != NAMED:
        out.append("General Counsel to confirm how the purchase agreement should allocate post-quantum risk: for "
                   "example cybersecurity warranties, an indemnity for quantum and cyber risk, a covenant to carry out "
                   "further post-quantum measures, or upgrades before closing")
    return out
