"""The sanctions, money laundering and bribery layer of the deal map.

Code, not AI. Two published lists, each with its date, decide the colour:
  - the FATF's lists (as at 30 October 2026): its call for action ("black list") and its jurisdictions under
    increased monitoring ("grey list"), which mean weaknesses in a country's defences against money laundering;
  - Transparency International's 2025 Corruption Perceptions Index, where a score below 50 is the line Transparency
    International itself says signals widespread public-sector corruption.
Red where the FATF lists the country or its score is below 50; amber otherwise; amber with local counsel where the
platform holds no score and the FATF does not list it. Never green: the code cannot screen the parties against the
UK, EU, US and UN sanctions lists, so every cell asks a person to. The UK and US cells also name the laws that reach a
whole group with a UK or US link. Not legal advice.

Read on 11 Dec 2026 from the sources below.
"""
READ = "11 Dec 2026"
FATF_AS_AT = "30 October 2026"
CPI_YEAR = 2025
CPI_LINE = 50

CALL_FOR_ACTION = ("Iran", "North Korea", "Myanmar")
GREY = ("Angola", "Bolivia", "Bosnia and Herzegovina", "Cameroon", "Haiti", "Iraq", "Kenya", "Kuwait", "Laos",
        "Lebanon", "Nepal", "Papua New Guinea", "South Sudan", "Syria", "Venezuela", "Vietnam", "British Virgin Islands",
        "Yemen")
CPI = {"Singapore": 84, "Switzerland": 80, "Netherlands": 78, "Germany": 77, "Ireland": 76, "Japan": 71,
       "United Kingdom": 70, "United States": 64, "China": 43, "South Africa": 41, "India": 39, "Brazil": 35,
       "Kenya": 30, "Mexico": 27, "Nigeria": 26}
GROUP_LAWS = {
    "United Kingdom": "UK law can reach a group with a UK link: the Bribery Act 2010's offence of failing to prevent "
                      "bribery, and, for large organisations, the failure to prevent fraud offence in force from 1 "
                      "September 2025, where the fraud has a UK nexus",
    "United States": "the Foreign Corrupt Practices Act still applies: the Justice Department resumed enforcement under "
                     "new guidelines of 9 June 2025, after a pause ordered on 10 February 2025",
}
SOURCES = (
    "https://www.fatf-gafi.org/en/publications/High-risk-and-other-monitored-jurisdictions/increased-monitoring-october-2026.html",
    "https://www.fatf-gafi.org/en/publications/High-risk-and-other-monitored-jurisdictions/call-for-action-october-2026.html",
    "https://www.fatf-gafi.org/en/publications/Fatfgeneral/outcomes-fatf-plenary-october-2026.html",
    "https://www.dia.govt.nz/AML-CFT-Jurisdictions-under-increased-monitoring-June-2026",
    "https://www.transparency.org/en/news/cpi-2025-findings-insights-corruption",
    "https://transparency.am/assets/documents/1770275534-28485-172.pdf",
    "https://www.gov.uk/government/news/new-measures-to-tackle-fraud-come-into-effect",
    "https://www.gov.uk/government/publications/offence-of-failure-to-prevent-fraud-introduced-by-eccta/economic-crime-and-corporate-transparency-act-2023-guidance-to-organisations-on-the-offence-of-failure-to-prevent-fraud-accessible-version",
    "https://www.legislation.gov.uk/ukpga/2010/23/section/7",
    "https://www.gtlaw.com/en/insights/2025/6/fcpa-enforcement-resumes-doj-outlines-new-investigative-priorities",
)
SCREEN = ("A person screens every party (the seller, its owners, the group companies, agents and intermediaries) "
          "against the UK, EU, US and UN sanctions lists before signing, and checks whether the country itself is under "
          "sanctions, which this layer does not hold")
SIGNAL = "A signal about the country, not a finding about the company"


def cell(country: str) -> dict:
    """The sanctions, money laundering and bribery cell for one country: never green."""
    flags = []
    if country in CALL_FOR_ACTION:
        flags.append(f"Subject to the FATF's call for action (as at {FATF_AS_AT})")
    elif country in GREY:
        flags.append(f"On the FATF grey list (as at {FATF_AS_AT})")
    score = CPI.get(country)
    if score is not None and score < CPI_LINE:
        flags.append(f"{CPI_YEAR} Corruption Perceptions Index score {score}, below the {CPI_LINE} that Transparency "
                     "International says signals widespread public-sector corruption")
    law = f" {GROUP_LAWS[country][0].upper()}{GROUP_LAWS[country][1:]}." if country in GROUP_LAWS else ""
    if flags:
        return {"colour": "red", "status": "listed or below the line",
                "words": f"{'; '.join(flags)}. {SIGNAL}. {SCREEN}; and checks anti-bribery and "
                         f"money laundering controls there.{law}"}
    if score is None:
        return {"colour": "amber", "status": "no score held",
                "words": f"Not on the FATF lists (as at {FATF_AS_AT}), and no corruption score is held here: local "
                         f"counsel checks bribery and money laundering risk. {SCREEN}.{law}"}
    return {"colour": "amber", "status": "screen the parties",
            "words": f"Not on the FATF lists (as at {FATF_AS_AT}); {CPI_YEAR} Corruption Perceptions Index score "
                     f"{score}. {SCREEN}.{law}"}
