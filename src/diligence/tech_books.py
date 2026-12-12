"""The tech and cyber law rule books: one per country (and one for the EU, which every EU member reads), for the tech
and cyber law layer of the deal map.

Code, not AI. Each book answers two questions a buyer needs before completion:
  - does a binding rule keep some data in the country? If so the buyer may not be able to move the company's systems
    or data to its own after completion, so it is planned before signing;
  - what cyber incident-reporting duties come with the company, and how fast?
The layer reads only the book's standing:
  - LOCALISES: a binding rule keeps some data in the country. Red: a person checks whether the company holds that data
    before any plan to move systems;
  - NO_GENERAL: no general rule keeps data in the country. Amber, never green: the cyber duties still apply, and
    sector rules can add more;
  - a country with no book here: amber, and local counsel checks. Never dropped, never clear.
Personal data leaving the country for due diligence is the data layer's job (deal_map.py), not this one. Not legal
advice.

Read on 11 Dec 2026, each from the sources listed in its book.
"""
LOCALISES, NO_GENERAL = "some data must stay", "no general localisation"
STANDINGS = (LOCALISES, NO_GENERAL)
FIELDS = ("standing", "short", "cyber", "watch", "sources", "read")
READ = "11 Dec 2026"


def _b(standing, short, cyber, watch, sources):
    return {"standing": standing, "short": short, "cyber": cyber, "watch": watch, "sources": tuple(sources),
            "read": READ}


BOOKS = {
    "European Union": _b(
        NO_GENERAL, "no EU-wide rule keeps data in a member state",
        "manufacturers report actively exploited vulnerabilities and severe incidents in products with digital elements "
        "under the Cyber Resilience Act from 11 September 2026; personal data breaches go to the regulator within 72 "
        "hours (GDPR Article 33); each member state's NIS2 law sets duties for essential and important entities",
        "A person checks each member state's own NIS2 law and any sector rules (finance, health, government) for the "
        "company",
        ("https://digital-strategy.ec.europa.eu/en/policies/cra-reporting",
         "https://eur-lex.europa.eu/legal-content/EN/TXT/HTML/?uri=CELEX:32016R0679",
         "https://chambers.com/practice-guides/guides/cybersecurity-2026/uk/trends-and-developments")),
    "United Kingdom": _b(
        NO_GENERAL, "no general rule keeps data in the UK",
        "personal data breaches go to the ICO within 72 hours (UK GDPR Article 33); operators under the NIS "
        "Regulations 2018 report incidents to their regulator",
        "The Cyber Security and Resilience Bill (a first notice within 24 hours, a full report within 72) was in its "
        "final stages in Parliament on 10 December 2026: a person checks whether it has passed and whether the company is in "
        "scope",
        ("https://www.legislation.gov.uk/eur/2016/679/article/33",
         "https://www.gov.uk/government/publications/cyber-security-and-resilience-network-and-information-systems-bill-factsheets/incident-reporting",
         "https://bills.parliament.uk/bills/4035")),
    "United States": _b(
        NO_GENERAL, "no general rule keeps data in the US (bulk data to countries of concern is on the data layer)",
        "state breach-notification laws and sector rules apply",
        "CISA's CIRCIA final rule (72 hours for covered cyber incidents, 24 hours for a ransom payment) went to the "
        "White House for review on 1 October 2026: a person checks whether it is in force and whether the company is a "
        "covered entity",
        ("https://www.paubox.com/blog/circia-final-rule-white-house-deadlines-set-scope-open",
         "https://www.hunton.com/privacy-and-cybersecurity-law-blog/cisa-plans-to-finalize-cyber-incident-reporting-regulations-in-september-2026")),
    "China": _b(
        LOCALISES, "critical information infrastructure operators, and handlers of personal information above volumes "
                   "the regulator sets, store personal information collected in China in China; important data needs "
                   "a security assessment to leave",
        "the amended Cybersecurity Law, in force from 1 January 2026, raises the fines for serious breaches to up to "
        "RMB 10 million",
        "Sector rules (such as for credit, financial and map data) add more: a person checks which apply",
        ("https://prighter.com/resources/laws/chinese-pipl/articles/article-40",
         "https://www.freshfields.com/en/our-thinking/blogs/technology-quotient/chinas-restrictions-on-cross-border-data-transfer-102h60b",
         "https://www.arnoldporter.com/en/perspectives/advisories/2026/02/china-data-privacy-and-cybersecurity-2025-year-in-review")),
    "India": _b(
        LOCALISES, "payment system data is stored only in India (Reserve Bank of India direction of 6 April 2018), for "
                   "payment system providers and those in their payment chain",
        "cyber incidents of the listed kinds go to CERT-In within 6 hours (Directions of 28 April 2022)",
        "A person checks whether the company handles payment data",
        ("https://www.rbi.org.in/scripts/FS_FAQs.aspx?Id=130",
         "https://www.linklaters.com/en/insights/blogs/digilinks/2022/may/india-new-and-onerous-cyber-security-framework-and-breach-reporting-obligations",
         "https://www.hunton.com/privacy-and-cybersecurity-law-blog/2022/05/02/india-to-require-cybersecurity-incident-reporting-within-six-hours/")),
    "Japan": _b(
        NO_GENERAL, "no general rule keeps data in Japan",
        "reportable personal data breaches go to the PPC promptly (usually within three to five days), with a final "
        "report within 30 days (60 where the breach may have had an unlawful purpose)",
        "Sector rules (such as for telecoms carriers) add reports: a person checks the company's sectors",
        ("https://resourcehub.bakermckenzie.com/en/resources/global-data-and-cyber-handbook/asia-pacific/japan/topics/security-requirements-and-breach-notification",)),
    "Singapore": _b(
        NO_GENERAL, "no general rule keeps data in Singapore",
        "notifiable data breaches go to the PDPC within three calendar days of the assessment; owners of critical "
        "information infrastructure report incidents under the Cybersecurity Act, amended with effect from 31 October "
        "2025",
        "A person checks whether the company owns designated critical information infrastructure",
        ("https://www.pdpc.gov.sg/Report-Data-Breach/Before-You-Report-A-Data-Breach-3/Info",
         "https://resourcehub.bakermckenzie.com/en/resources/global-data-privacy-and-cybersecurity-handbook/asia-pacific/singapore/topics/breach-notification-requirements",
         "https://cms.law/en/sgp/legal-updates/key-amendments-to-singapore-s-cybersecurity-regime-to-come-into-effect-on-31-october-2025")),
    "Switzerland": _b(
        NO_GENERAL, "no general rule keeps data in Switzerland",
        "operators of critical infrastructure report cyberattacks to the NCSC within 24 hours of discovery (from 1 April "
        "2025, with fines from 1 October 2025)",
        "A person checks whether the company operates critical infrastructure",
        ("https://www.ncsc.admin.ch/ncsc/en/home/aktuell/im-fokus/2025/meldepflicht.html",
         "https://www.news.admin.ch/en/newnsb/gezctyF6KYR7UkCjXBC5s")),
    "Brazil": _b(
        NO_GENERAL, "no general rule keeps data in Brazil",
        "security incidents that may cause relevant risk or harm go to the ANPD within three working days (Resolution "
        "CD/ANPD 15/2024)",
        "Sector regulators (such as for banking) add their own rules: a person checks the company's sectors",
        ("https://www.gov.br/anpd/pt-br/centrais-de-conteudo/outros-documentos-e-publicacoes-institucionais/regulamento-de-comunicacao-de-incidente-de-seguranca-em-lingua-inglesa.pdf/@@download/file",
         "https://www.mattosfilho.com.br/en/unico/resolution-security-incident/")),
    "Nigeria": _b(
        LOCALISES, "government (sovereign) data is hosted in Nigeria unless NITDA approves otherwise, and NITDA's "
                   "guidelines require networking service companies to host subscriber and consumer data in Nigeria",
        "the Nigeria Data Protection Act 2023 applies to personal data, and sector rules add more",
        "NITDA's newer cloud and data classification documents link where data is hosted to how sensitive it is: a "
        "person checks the company's data and sector",
        ("https://digitalpolicyalert.org/digest/dpa-digital-digest-nigeria",
         "https://chambers.com/articles/data-localisation-in-nigeria-separating-myth-from-reality")),
    "Kenya": _b(
        LOCALISES, "personal data processed for strategic interests of the state (such as civil registration, elections, "
                   "public finances, protected computer systems, early childhood and basic education, and primary or "
                   "secondary health care) is processed through a server and data centre in Kenya, or keeps at least "
                   "one serving copy in a data centre there (Data Protection (General) Regulations 2021, "
                   "regulation 26)",
        "the Data Protection Act 2019 and its 2021 General Regulations set breach and transfer duties",
        "The regulator's 2026 guidance on cross-border transfers keeps the same localisation categories: a person "
        "checks whether the company processes data for any of them",
        ("https://www.odpc.go.ke/wp-content/uploads/2024/03/THE-DATA-PROTECTION-GENERAL-REGULATIONS-2021-1.pdf",
         "https://www.insideprivacy.com/cross-border-transfers/kenya-issues-new-cross-border-data-transfer-guidance-familiar-concepts-but-important-local-differences/")),
    "South Africa": _b(
        NO_GENERAL, "no general rule keeps data in South Africa; the 2024 National Policy on Data and Cloud points to "
                    "local storage for sensitive government data",
        "security compromises go to the Information Regulator and the people affected as soon as reasonably possible "
        "(POPIA section 22)",
        "The Cybercrimes Act's 72-hour reporting duty was not yet in force when last reported: a person checks it, and "
        "whether the company holds government data",
        ("https://resourcehub.bakermckenzie.com/en/resources/global-data-and-cyber-handbook/emea/south-africa/topics/key-data-and-cybersecurity-laws",
         "https://www.polity.org.za/article/data-breach-reporting-responsibilities-and-penalties-in-south-africa-what-businesses-need-to-know-2026-01-28",
         "https://www.michalsons.com/wp-content/uploads/2026/10/Lexing-Webinar-Infographics-South-Africa.pdf")),
}


def book_for(country: str, eu_members) -> tuple:
    if country in BOOKS:
        return country, BOOKS[country]
    if country in eu_members and "European Union" in BOOKS:
        return "European Union", BOOKS["European Union"]
    return None, None


def cell(country: str, eu_members) -> dict:
    """The tech and cyber law cell for one country: red where a binding rule keeps some data in the country, amber
    otherwise, never green."""
    name, b = book_for(country, eu_members)
    if b is None:
        return {"colour": "amber", "status": "no rule book",
                "words": "No tech and cyber law book here yet: local counsel checks what data must stay and the cyber "
                         "reporting duties"}
    cyber = f"Cyber: {b['cyber']}."
    if b["standing"] == LOCALISES:
        return {"colour": "red", "status": LOCALISES,
                "words": f"Some data must stay in the country: {b['short']}. A person checks whether the company holds "
                         f"that data before any plan to move its systems. {cyber} {b['watch']}"}
    if name != country:
        return {"colour": "amber", "status": NO_GENERAL,
                "words": f"No EU-wide rule keeps data in a member state; {country}'s own rules are not in a book here: "
                         f"a person checks them. {cyber} {b['watch']}"}
    return {"colour": "amber", "status": NO_GENERAL,
            "words": f"No general rule keeps data here. {cyber} {b['watch']}"}
