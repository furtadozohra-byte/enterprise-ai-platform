"""The AI-law rule books: one per country (and one for the EU, which every EU member reads), for the AI-law layer of
the deal map.

Code, not AI. Each book says what AI law the country has today, what it asks and from when, what is still moving, the
sources and the day they were read. The layer reads only the book's standing:
  - BINDING: binding AI rules are in force there now. Red: General Counsel decides whether they reach the company's AI;
  - NOT_BINDING: no binding AI law yet (guidance, a promotion law with no penalties, or a bill). Amber, never green:
    a person checks the book's "watch" line before signing, because each of these is moving;
  - a country with no book here: amber, and local counsel checks. Never dropped, never clear.
Whether the company's own AI is caught (where it is used, by whom, for what) is for the AI-law register
(ai_law.py), which reads the data room's own words, and for the people advising on the deal. Not legal advice.

Read on 11 Dec 2026, each from the sources listed in its book.
"""
BINDING, NOT_BINDING = "binding rules in force", "no binding AI law yet"
STANDINGS = (BINDING, NOT_BINDING)
FIELDS = ("standing", "short", "law", "asks", "watch", "sources", "read")
READ = "11 Dec 2026"


def _b(standing, short, law, asks, watch, sources):
    return {"standing": standing, "short": short, "law": law, "asks": asks, "watch": watch, "sources": tuple(sources), "read": READ}


BOOKS = {
    "European Union": _b(
        BINDING, "the EU AI Act",
        "EU AI Act (Regulation (EU) 2024/1689), as amended by Regulation (EU) 2026/1744 (in force 27 July 2026)",
        "Prohibited practices banned from 2 February 2025; transparency duties (Article 50) from 2 August 2026, with "
        "machine-readable marking for generative systems already on the market by 2 December 2026; high-risk duties "
        "for Annex III uses (such as hiring, credit and education) from 2 December 2027, and for AI in Annex I "
        "products from 2 August 2028",
        "Each member state's own rules naming its authorities and penalties also apply: a person checks the national "
        "rules of each EU country in the deal",
        ("https://ai-act-service-desk.ec.europa.eu/en/ai-act/article-113",
         "https://www.whitecase.com/insight-alert/eu-ai-omnibus-enters-force-amending-ai-act",
         "https://www.goodwinlaw.com/en/insights/publications/2026/08/alerts-technology-dpc-eu-ai-act-transparency-obligations-now-in-force")),
    "United Kingdom": _b(
        NOT_BINDING, "UK GDPR Articles 22A to 22C govern solely automated decisions",
        "No AI-specific Act. UK GDPR Articles 22A to 22C (Data (Use and Access) Act 2025, section 80), in "
                     "force from 5 February 2026, set safeguards for solely automated significant decisions",
        "Through data protection law, not an AI law: safeguards for significant decisions made solely by automated means",
        "A private member's AI bill in the House of Lords has not progressed: a person checks for a government AI bill "
        "before signing",
        ("https://www.legislation.gov.uk/ukpga/2025/18/section/80", "https://bills.parliament.uk/bills/3942")),
    "United States": _b(
        BINDING, "state and city AI laws (Texas, Illinois, California, New York City)",
        "No federal AI statute. State and city AI laws in force: Texas Responsible AI Governance Act (from "
                 "1 January 2026), Illinois Human Rights Act amendment on AI in employment decisions (HB 3773, from "
                 "1 January 2026), California Transparency in Frontier AI Act (SB 53, from 1 January 2026) and New York "
                 "City Local Law 144 on automated hiring tools (enforced from 5 July 2023)",
        "Each law asks different things of developers and deployers, such as notice to job applicants (Illinois), "
        "bias audits (New York City) and bans on certain intended uses (Texas); each reaches business connected to "
        "its own state or city",
        "Colorado's replacement law (SB 26-189, on automated decision-making technology) is due from 1 January 2027; "
        "in a federal case brought by xAI, Colorado's Attorney General agreed to stay enforcement of the old law or any "
        "replacement until the court rules on a preliminary injunction motion; Executive Order 14365 "
        "(11 December 2025) set up a Justice Department task force to challenge state AI laws: a person checks which "
        "state laws reach the company and whether any has been struck down",
        ("https://www.govinfo.gov/content/pkg/DCPD-202501186/html/DCPD-202501186.htm",
         "https://www.texasattorneygeneral.gov/consumer-protection/file-consumer-complaint/consumer-ai-rights",
         "https://natlawreview.com/article/client-alert-new-ai-laws-will-prompt-changes-how-companies-do-business",
         "https://www.dlapiper.com/en/insights/publications/2026/05/colorado-pulls-back-on-ai-regulation",
         "https://chambers.com/practice-guides/guides/artificial-intelligence-2026/usa-colorado/trends-and-developments",
         "https://www.kelleydrye.com/viewpoints/blogs/ad-law-access/ai-regulatory-roundup-recent-developments-in-colorado-connecticut-and-california",
         "https://www.nyc.gov/site/dca/about/automated-employment-decision-tools.page")),
    "China": _b(
        BINDING, "the AI labelling measures and the amended Cybersecurity Law",
        "Measures for Labelling AI-Generated Synthetic Content and the mandatory national standard "
                 "GB 45438-2025 (both in force from 1 September 2025), built on the rules on algorithmic "
                 "recommendation, deep synthesis and generative AI services; and the amended Cybersecurity Law, with "
                 "a new article on AI (Article 20), in force from 1 January 2026",
        "Service providers add visible and hidden labels to AI-generated text, images, audio, video and virtual "
        "scenes; platforms check for labels and flag synthetic content",
        "Further AI rules and standards may follow: a person checks the current rules for each AI service the "
        "company offers in China",
        ("https://www.chinalawtranslate.com/en/ai-labeling/",
         "https://www.loc.gov/item/global-legal-monitor/2026-01-08/china-amended-cybersecurity-law-takes-effect/",
         "https://www.hsfkramer.com/notes/tmt/2025-posts/China-Releases-Laws-to-Mandate-Labelling-of-AIGC")),
    "India": _b(
        BINDING, "the 2026 IT Rules on synthetic content",
        "No AI Act. The Information Technology (Intermediary Guidelines and Digital Media Ethics Code) "
                 "Amendment Rules, 2026, notified 10 February 2026 and in force from 20 February 2026, bring "
                 "synthetically generated information within the intermediary rules",
        "Significant social media intermediaries ask users to declare synthetic content and verify it; intermediaries "
        "label permitted synthetic content prominently and take unlawful synthetic content down faster",
        "Binding only on intermediaries (platforms and services that host or pass on content): a person checks "
        "whether the company is one",
        ("https://chambers.com/articles/who-must-label-ai-content-in-india-it-rules-2026",
         "https://www.nishithdesai.com/research-and-articles/hotline/technology-law-analysis/ai-generated-content-and-combating-deepfakes-what-indias-new-rules-mean-for-global-platforms-15532")),
    "Japan": _b(
        NOT_BINDING, "the AI Promotion Act, which carries no penalties",
        "Act on the Promotion of Research, Development and Utilisation of AI-Related Technologies "
                     "(Act No. 53 of 2025), fully in force from 1 September 2025: it promotes AI and carries no "
                     "penalties",
        "Promotes AI research, development and use; no penalties",
        "Government AI guidelines and the AI Basic Plan are updated over time: a person checks them",
        ("https://www.japaneselawtranslation.go.jp/en/laws/view/5066/en",)),
    "Singapore": _b(
        NOT_BINDING, "AI governance frameworks that are guidance only",
        "No legislation specifically governing the use of AI. The IMDA's Model AI Governance Framework for "
                     "Agentic AI (22 January 2026, updated 20 May 2026) and earlier model frameworks are guidance",
        "Guidance on managing the risks of AI agents and other AI",
        "Sector regulators may set binding AI rules for their own sectors: a person checks the company's sectors",
        ("https://www.mayerbrown.com/en/insights/publications/2026/04/singapores-agentic-ai-framework-practical-guidance-for-market-entry",
         "https://www.mddi.gov.sg/newsroom/singapore-launches-new-model-ai-governance-framework-for-agentic-ai--/",
         "https://www.bakermckenzie.com/en/insight/publications/2026/06/singapore-imda-updates-model-ai-governance-framework-for-agentic-ai")),
    "Switzerland": _b(
        NOT_BINDING, "no overarching AI law; existing laws apply",
        "No overarching AI law. The Federal Council plans to ratify the Council of Europe AI Convention, "
                     "with a consultation draft due in spring 2027",
        "No AI-specific duties",
        "A consultation draft is due in spring 2027: a person checks for it",
        ("https://www.bakom.admin.ch/en/artificial-intelligence",)),
    "Brazil": _b(
        NOT_BINDING, "AI bill PL 2338/2023 is still before the Chamber of Deputies",
        "No AI law yet. Bill PL 2338/2023 passed the Senate and was sent to the Chamber of Deputies on "
                     "17 March 2025, where a special committee is considering it with no vote date set",
        "If passed as sent: a risk-based regime with duties for high-risk AI and a national AI system of regulators",
        "A person checks whether the Chamber has voted, and whether the text goes back to the Senate",
        ("https://www25.senado.leg.br/web/atividade/materias/-/materia/157233",
         "https://agenciabrasil.ebc.com.br/en/node/1698507")),
    "Nigeria": _b(
        NOT_BINDING, "the AI chapter of the Digital Economy and E-Governance Bill is not yet law",
        "No AI law yet. The National Digital Economy and E-Governance Bill, which has a chapter regulating "
                     "AI, was still awaiting enactment when last reported; the National AI Strategy (2025) is not "
                     "binding",
        "If enacted: duties on AI operators, a classification of AI systems and powers for the regulator",
        "A person checks whether it has been signed into law",
        ("https://digitalpolicyalert.org/report/nigeria-ai-governance-approach",
         "https://nass.gov.ng/documents/billdownload/11219.pdf")),
    "Kenya": _b(
        NOT_BINDING, "the Artificial Intelligence Bill, 2026 is not yet law",
        "No AI law yet. The Artificial Intelligence Bill, 2026 (Senate Bills No. 4 of 2026) had its first "
                     "reading on 2 April 2026",
        "If passed: an AI Commissioner, a risk-based framework and fines for breaches",
        "The Senate ICT committee recommended on 7 October 2026 that the Senate not proceed with the bill, and the "
        "Senate has not decided; the Data Commissioner issued a Guidance Note on AI on 11 November 2026: a person "
        "checks both",
        ("https://www.parliament.go.ke/sites/default/files/2026-04/Bill%20Digest%20-%20The%20Artificial%20Intelligence%20Bill%2C%20No.4%20of%202026.pdf",
         "https://tech-ish.com/state-of-kenyan-tech-2026/ai-law/",
         "https://techweez.com/2026/10/16/kenya-ai-bill-2026-rejected/")),
    "South Africa": _b(
        NOT_BINDING, "the draft National AI Policy was withdrawn",
        "No AI law. The Draft National AI Policy, published for comment on 10 April 2026, has been "
                     "withdrawn to be redrafted; Cabinet's approval of the withdrawal was announced on 5 June 2026",
        "No AI-specific duties",
        "A redrafted policy is expected: a person checks for it",
        ("https://www.sanews.gov.za/south-africa/cabinet-approves-withdrawal-ai-policy",
         "https://www.gov.za/sites/default/files/gcis_document/202604/54477gen3880.pdf")),
}


def book_for(country: str, eu_members) -> tuple:
    """(the name of the book a country reads, the book), or (None, None) when the platform holds none."""
    if country in BOOKS:
        return country, BOOKS[country]
    if country in eu_members and "European Union" in BOOKS:
        return "European Union", BOOKS["European Union"]
    return None, None


def cell(country: str, eu_members) -> dict:
    """The AI-law cell for one country: red where binding AI rules are in force, amber otherwise, never green."""
    name, b = book_for(country, eu_members)
    if b is None:
        return {"colour": "amber", "status": "no rule book",
                "words": "No AI-law book here yet: local counsel checks what AI law applies"}
    eu = (" and the country's own national rules naming its authorities and penalties, which a person checks"
          if name != country else "")
    if b["standing"] == BINDING:
        return {"colour": "red", "status": BINDING,
                "words": f"Binding AI rules in force: {b['short']}{eu}. General Counsel decides whether they reach "
                         "the company's AI"}
    return {"colour": "amber", "status": NOT_BINDING,
            "words": f"No binding AI-specific law yet: {b['short']}. {b['watch']}"}
