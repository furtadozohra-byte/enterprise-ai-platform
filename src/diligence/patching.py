"""Known exploited flaws and patching: what the target's own documents say about keeping its systems patched.

Code, not AI. Reads the data room text the shield passed to the agents (never an HR document, and never the buyer's
own plans) and lists:
  - whether the data room describes how security updates are installed, admits a gap (updates or findings left open,
    overdue or not applied, software out of support), or does not mention patching at all; a patching window longer
    than the 14 days Cyber Essentials sets for high-risk and critical updates is shown against it;
  - every product the documents name whose maker's support has ended or ends within a year, from a fixed list read
    from Microsoft's lifecycle pages;
  - every CVE number the documents name, for a person to check against CISA's Known Exploited Vulnerabilities
    catalogue (the code does not hold the catalogue, so it never says a flaw is or is not on it);
and turns each gap into a question for the seller. A buyer inherits the target's unpatched systems on completion, so
a data room that says nothing about patching is never read as clean. The code concludes nothing: a person reads the
documents. The run record keeps documents, products and CVE numbers, never a sentence's words.

Sources, read on 10 and 11 Dec 2026:
  CISA, Known Exploited Vulnerabilities (cisa.gov/known-exploited-vulnerabilities): every organisation is urged to
  prioritise fixing the flaws in the catalogue; US federal civilian agencies must fix them by each one's due date
  (Binding Operational Directive 22-01).
  NCSC, Cyber Essentials: Requirements for IT Infrastructure v3.3 (April 2026): high-risk and critical security
  updates installed within 14 days of release; software that is no longer supported removed.
  Microsoft lifecycle: Windows 10, Office 2016 and 2019 and Exchange Server 2016 and 2019 reached end of support on
  14 Oct 2025; Windows Server 2016 and Windows 10 Enterprise LTSC 2021 end on 12 Jan 2027, and SQL Server 2014's paid
  Extended Security Updates on 12 Jul 2027 (Ending Support in 2027); Windows Server 2012 and 2012 R2's paid Extended
  Security Updates ended on 13 Oct 2026 (Microsoft Tech Community, End of lifecycle for Windows Server 2012 and 2012
  R2; KB5071505).
  Tenable, CVE-2026-105519 FAQ: Microsoft fixed an exploited IIS flaw in out-of-band updates on 10 Dec 2026.
This is a checklist for the people advising on the deal, not legal or security advice.
"""
import datetime
import re

from src.diligence.ai_estate import NEGATIVE, NOT_SCANNED
from src.diligence.deal_map import area_of, hr_path, hr_words, label
from src.guardrails.guardrails import clean_text

KEV = "https://www.cisa.gov/known-exploited-vulnerabilities"
CYBER_ESSENTIALS_DAYS = 14

GAP = "the data room admits a gap"
NAMED = "described in the data room"
NOT_MENTIONED = "not mentioned in the data room"
STATES = (GAP, NAMED, NOT_MENTIONED)

# (product, pattern, the day its maker's security updates stop, what the maker says)
END_OF_SUPPORT = (
    ("Windows Server 2012", re.compile(r"\bWindows Server 2012(?: ?R2)?\b", re.I), datetime.date(2026, 10, 13),
     "Microsoft's paid Extended Security Updates ended on 13 Oct 2026"),
    ("Windows Server 2016", re.compile(r"\bWindows Server 2016\b", re.I), datetime.date(2027, 1, 12),
     "Microsoft's support ends on 12 Jan 2027"),
    ("Windows 10 Enterprise LTSC 2021", re.compile(r"\bWindows 10 (?:Enterprise )?LTSC 2021\b", re.I),
     datetime.date(2027, 1, 12), "Microsoft's support ends on 12 Jan 2027"),
    # every other Windows 10: long-term editions (LTSB, LTSC, IoT) have their own dates, so they are left to a person
    ("Windows 10", re.compile(r"\bWindows 10\b(?! (?:Enterprise |IoT Enterprise |IoT )?LTS[BC])", re.I),
     datetime.date(2025, 10, 14), "Microsoft's support ended on 14 Oct 2025 (paid extended updates differ: a person "
                                  "checks)"),
    ("SQL Server 2014", re.compile(r"\bSQL Server 2014\b", re.I), datetime.date(2027, 7, 12),
     "Microsoft's paid Extended Security Updates end on 12 Jul 2027"),
    ("Exchange Server 2016 or 2019", re.compile(r"\bExchange(?: Server)? 201[69]\b", re.I), datetime.date(2025, 10, 14),
     "Microsoft's support ended on 14 Oct 2025"),
    ("Office 2016 or 2019", re.compile(r"\bOffice 201[69]\b", re.I), datetime.date(2025, 10, 14),
     "Microsoft's support ended on 14 Oct 2025"),
)
SOON_DAYS = 365
CVE = re.compile(r"\bCVE-(?:19|20)\d{2}-\d{4,7}\b", re.I)
CVE_ID = re.compile(r"CVE-(?:19|20)\d{2}-\d{4,7}")  # as the record keeps it

_SENTENCE = re.compile(r"(?<=[.!?])\s+|\n+")
_HYPHENS = re.compile("[‐‑‒–—―−﹣－]")
# a sentence about keeping systems patched: patch or update words, or security findings and flaws ("findings" alone
# could be an audit's, so it needs a security word beside it)
PATCH_WORDS = re.compile(r"\b(?:un)?patch\w*|\bsecurity updates?\b|\bhot ?fix\w*|\bupdates? (?:are|is|were|was) (?:installed|"
                         r"applied|deployed)\b", re.I)
SECURITY = re.compile(r"\bsecurity\b|\bvulnerab\w*|\bpenetration\b|\bpen ?test\w*|\bCVE-|\bexploit\w*|"
                      r"\b(?:high|critical|medium)[- ]severity\b|\bfirewall|\bmalware\b", re.I)
FINDINGS = re.compile(r"\bfindings?\b|\bvulnerabilit(?:y|ies)\b|\bremediat\w*|\bflaws?\b", re.I)


def _about(sentence: str) -> bool:
    return bool(PATCH_WORDS.search(sentence) or (FINDINGS.search(sentence) and SECURITY.search(sentence)))


# a sentence that admits a gap: updates or findings left open, late or not applied, or software out of support
ADMITS = re.compile(
    r"\bunpatched\b|\bnot (?:yet )?(?:been )?(?:patched|updated|applied|installed|fixed|closed|remediated)\b|"
    r"\b(?:remain|remains|remained|still|left) (?:open|unpatched|outstanding|unresolved|unfixed)\b|\boverdue\b|"
    r"\bbacklog\b|\boutstanding\b|\bbehind\b|\bdeferred\b|\bdelayed\b|\bmissed\b|\bopen past\b|"
    r"\bpast (?:its |their |the )?(?:SLA|deadline|due date|target)\b|"
    r"\b(?:neither|none) (?:had|has|have) been (?:closed|fixed|patched|applied|resolved)\b|"
    r"\b(?:vendor |maker'?s |manufacturer'?s |mainstream |extended )?support (?:has )?(?:ended|expired|lapsed)\b|"
    r"\bout of (?:vendor )?support\b|\bunsupported\b|\bend[- ]of[- ](?:life|support)\b|\bEOL\b|\bno longer supported\b", re.I)
# "out of support" and its kin also count without a patching word: the software gets no more security updates
OUT_OF_SUPPORT = re.compile(r"\b(?:vendor |maker'?s |manufacturer'?s |extended |mainstream )?support (?:has )?"
                            r"(?:ended|expired|lapsed)\b|\bout of (?:vendor )?support\b|\bunsupported\b|"
                            r"\bend[- ]of[- ](?:life|(?:extended |mainstream )?support)\b|\bEOL\b|\bno longer supported\b",
                            re.I)
# "out of support" counts on its own only beside a word for software or systems ("support has ended" for a help desk
# shift is not a patching gap)
SOFTWARE = re.compile(r"\b(?:system|server|software|version|database|operating|application|app|firewall|router|"
                      r"device|laptop|desktop|platform|windows|linux|unix|product|firmware|release|licen[cs]e|"
                      r"vendor|machine|appliance|browser|java|php|sql)s?\b", re.I)
# a negative close before a gap word ("no security updates are outstanding", "none remain open") is not a gap; "not
# all" and "not every" do not cancel it
NOT_ALL = re.compile(r"\bnot (?:all|every|always|only)\b", re.I)
NONE = re.compile(r"\bnone\b", re.I)
NEGATION_REACH = 40
_NUM = (r"(\d{1,3}|one|two|three|four|five|six|seven|eight|nine|ten|eleven|twelve|thirteen|fourteen|fifteen|"
        r"twenty|thirty|forty|forty-five|sixty|ninety)")
_WORDS = {"one": 1, "two": 2, "three": 3, "four": 4, "five": 5, "six": 6, "seven": 7, "eight": 8, "nine": 9, "ten": 10,
          "eleven": 11, "twelve": 12, "thirteen": 13, "fourteen": 14, "fifteen": 15, "twenty": 20, "thirty": 30,
          "forty": 40, "forty-five": 45, "sixty": 60, "ninety": 90}
_UNIT = r"(calendar days?|working days?|business days?|days?|weeks?|months?)"
# "within 30 days", "within thirty days", "within 6 weeks", "60 days after release", "on a 90-day cycle", "quarterly"
_WINDOW = re.compile(r"\b(?:within|after|in|every)\s+" + _NUM + r"\s+" + _UNIT + r"\b|"
                     r"\b" + _NUM + r"\s+" + _UNIT + r"\s+(?:after|of|from)\s+(?:release|publication|disclosure)\b|"
                     r"\b" + _NUM + r"[- ](day|week|month)\s+(?:\w+\s+)?(?:window|cycle|target|sla|timeline)\b|"
                     r"\b(quarterly)\b", re.I)
MAX_LIST = 30


def _sentences(text: str) -> list:
    """Sentences with invisible characters removed and look-alike letters made Latin (the input gate's own routine)."""
    return [clean_text(s.strip())[0] for s in _SENTENCE.split(_HYPHENS.sub("-", text)) if s.strip()]


def _list(items) -> str:
    items = list(items)
    return items[0] if len(items) == 1 else ", ".join(items[:-1]) + " and " + items[-1]


def _calendar_days(m) -> int:
    """A window in calendar days: weeks are 7 days, months 30, a quarter 90, and working days 7 for every 5."""
    if m.group(7):
        return 90
    number = m.group(1) or m.group(3) or m.group(5)
    unit = (m.group(2) or m.group(4) or m.group(6)).lower()
    n = int(number) if number.isdigit() else _WORDS[number.lower()]
    if unit.startswith(("working", "business")):
        return -(-n * 7 // 5)
    return n * 7 if unit.startswith("week") else n * 30 if unit.startswith("month") else n


def _admits(sentence: str) -> bool:
    """A gap the sentence admits, unless a negative just before it takes it back ("no security updates are
    outstanding"); out of support counts on its own only beside a word for software or systems."""
    if OUT_OF_SUPPORT.search(sentence) and SOFTWARE.search(sentence):
        return True
    if not _about(sentence):
        return False
    for m in ADMITS.finditer(sentence):
        if OUT_OF_SUPPORT.fullmatch(m.group(0)):
            continue  # handled above, with its software word
        before = NOT_ALL.sub(" ", sentence[max(0, m.start() - NEGATION_REACH):m.start()])
        if not (NEGATIVE.search(before) or NONE.search(before)):
            return True
    return False


def build(texts: dict, today=None) -> dict:
    """texts: {department: {document name: text}}, as the shield passed them to the agents."""
    today = today or datetime.date.today()
    gaps, named, slow, eos, cves = [], [], [], {}, {}
    docs, read = 0, set()
    for dept, documents in (texts.items() if isinstance(texts, dict) else []):
        area = area_of(dept)
        if area is None or dept.strip().lower() in NOT_SCANNED or hr_words(area) or not isinstance(documents, dict):
            continue
        for name, text in sorted(documents.items(), key=lambda kv: str(kv[0])):
            if not isinstance(name, str) or not isinstance(text, str) or hr_path(name):
                continue  # an HR folder filed under another area is the HR clean team's: never read here
            name = label(area, name)  # never the seller's own file or folder name, which can say anything
            docs += 1
            read.add(dept.strip().lower())
            for s in _sentences(text):
                about = _about(s)
                if _admits(s):
                    if name not in gaps:
                        gaps.append(name)
                elif about and name not in named:
                    named.append(name)
                if PATCH_WORDS.search(s):  # a window for installing updates, never a deadline for other work
                    for m in _WINDOW.finditer(s):
                        days = _calendar_days(m)
                        entry = {"document": name, "days": days}
                        if days > CYBER_ESSENTIALS_DAYS and entry not in slow:
                            slow.append(entry)
                for product, pattern, ends, said in END_OF_SUPPORT:
                    if pattern.search(s):
                        row = eos.setdefault(product, {"product": product, "ends": ends.isoformat(), "said": said,
                                                       "ended": ends < today, "documents": []})
                        if name not in row["documents"]:
                            row["documents"].append(name)
                for m in CVE.finditer(s):
                    ident = m.group(0).upper()
                    row = cves.setdefault(ident, {"id": ident, "documents": []})
                    if name not in row["documents"]:
                        row["documents"].append(name)
    soon = today + datetime.timedelta(days=SOON_DAYS)
    products = [r for r in eos.values() if r["ended"] or datetime.date.fromisoformat(r["ends"]) <= soon]
    later = [r for r in eos.values() if r not in products]  # named, with support still more than a year away
    process = {"status": GAP if gaps else NAMED if named else NOT_MENTIONED,
               "documents": sorted(set(gaps + named))[:MAX_LIST], "gap_documents": gaps[:MAX_LIST]}
    cve_rows = sorted(cves.values(), key=lambda r: r["id"])[:MAX_LIST]
    return {"checked": True, "it_read": "it" in read, "process": process, "slow": slow[:MAX_LIST],
            "end_of_support": products, "supported_later": later, "cves": cve_rows,
            "run_date": today.isoformat(),
            "questions": _questions(process, slow, products, cve_rows),
            "steps": _steps(process, slow, products, cve_rows, "it" in read),
            "coverage": _coverage(docs, "it" in read)}


COVERAGE_TAIL = (". It finds patching by plain words, products by name from Microsoft's lifecycle pages, and CVE "
                 "numbers; a gap described in other words, a product not on its list, or a file the shield withheld can "
                 "be missed")


def _coverage(docs: int, it_read: bool) -> str:
    return (f"Read {docs} document(s) the agents received (HR documents and the buyer's own plans are not read)"
            + ("" if it_read else "; no technology document was read in this run") + COVERAGE_TAIL)


COVERAGE = re.compile(r"Read \d{1,6} document\(s\) the agents received \(HR documents and the buyer's own plans are not "
                      r"read\)(?:; no technology document was read in this run)?" + re.escape(COVERAGE_TAIL))


def _questions(process, slow, products, cve_rows) -> list:
    """Questions for the seller, beyond the standard ones asked in every deal. They name documents, products and CVE
    numbers only, never a sentence's words."""
    out = []
    if process["status"] == GAP:
        out.append(f"The security work {_list(process['gap_documents'])} describe as open, late or out of support: which "
                   "systems does it affect, are any of them reachable from the internet, how long has each item been "
                   "open, and when will each be closed?")
    for r in slow:
        out.append(f"The patching window in {r['document']} (about {r['days']} calendar days) is longer than the "
                   f"{CYBER_ESSENTIALS_DAYS} days Cyber Essentials sets for high-risk and critical updates: how many "
                   "such updates were installed late in the last twelve months, and on which systems?")
    for r in products:
        out.append(f"{r['product']} ({_list(r['documents'])}): which systems still run it, are any reachable from the "
                   f"internet, and when will each be replaced? {r['said']}.")
    for r in cve_rows:
        out.append(f"{r['id']} ({_list(r['documents'])}): is it on CISA's Known Exploited Vulnerabilities catalogue, "
                   "which systems did it affect, and when was it fixed? Please share the record.")
    return out


def _steps(process, slow, products, cve_rows, it_read=True) -> list:
    out = []
    if not it_read:
        out.append("Technology lead to check patching with the seller: no technology document was read in this run, so "
                   "the patching check is incomplete")
    if process["status"] == NOT_MENTIONED:
        out.append("Technology lead to ask how the target installs security updates: the data room does not mention "
                   "patching, so its systems are not known to be patched")
    if process["status"] == GAP or slow or products:
        parts = ([f"open or late security work in {_list(process['gap_documents'])}"] if process["status"] == GAP else []) \
            + [f"patching window of about {r['days']} days in {r['document']}" for r in slow] \
            + [f"{r['product']} in {_list(r['documents'])}" for r in products]
        out.append("Technology lead to confirm, before signing, which systems the buyer would inherit unpatched or out "
                   "of support: " + "; ".join(parts))
    if cve_rows:
        out.append(f"Technology lead to check {len(cve_rows)} CVE number(s) the data room names against CISA's Known "
                   f"Exploited Vulnerabilities catalogue ({KEV}): {_list([r['id'] for r in cve_rows])}")
    return out


def tampered(p, today=None) -> list:
    """What in a patching record no longer matches its own parts or the day it was run: questions or steps that are
    not the ones its findings give, free text where the code's own wording belongs, a run date in the future, or a
    product's "ended" mark that is wrong for that run date. Any of these means a person edited it by hand. A hand edit
    that changes every part consistently cannot be caught without a signed record: a person reads the documents."""
    today = today or datetime.date.today()
    out = []
    try:
        run = datetime.date.fromisoformat(p["run_date"])
    except (KeyError, TypeError, ValueError):
        return ["the run date cannot be read"]
    if run > today:
        out.append("the run date is in the future")
    if not isinstance(p.get("coverage"), str) or not COVERAGE.fullmatch(p["coverage"]):
        out.append("the coverage line is not the code's own wording")
    elif ("no technology document was read" in p["coverage"]) == bool(p.get("it_read")):
        out.append("the coverage line and the technology flag disagree")
    for r in p["supported_later"]:
        if r["ended"] or datetime.date.fromisoformat(r["ends"]) <= run + datetime.timedelta(days=SOON_DAYS):
            out.append(f"{r['product']}: listed as supported later, but its date is within a year of the run")
    for r in p["end_of_support"]:
        if datetime.date.fromisoformat(r["ends"]) > run + datetime.timedelta(days=SOON_DAYS):
            out.append(f"{r['product']}: listed as out of support, but its date is more than a year after the run")
        if r["ended"] is not (datetime.date.fromisoformat(r["ends"]) < run):
            out.append(f"{r['product']}: its ended mark is wrong for the run date")
    if p.get("questions") != _questions(p["process"], p["slow"], p["end_of_support"], p["cves"]):
        out.append("the questions for the seller do not match the record")
    if p.get("steps") != _steps(p["process"], p["slow"], p["end_of_support"], p["cves"], p["it_read"]):
        out.append("the steps do not match the record")
    return out
