"""Deal-stopping checks: foreign investment screening, merger control filings, and staff information and
consultation, for every country in the deal.

Code, not AI. From the deal team's own settings (where the seller's group companies are, and where the buyer is) it
lists, country by country, the rules that can stop or delay a deal: each with what triggers it, who reviews it,
whether the deal must wait for clearance, and the statutory waiting periods. It adds the EU rules for a deal
touching an EU member state, and the regional African merger regimes (COMESA, the East African Community, ECOWAS)
for a group company in a member state. From the data room text the shield passed to the agents (never an HR
document, never a sentence's words) it lists which documents name a sector that screening laws treat as sensitive,
and which name a works council, a trade union or a collective agreement.

The code concludes nothing. Whether a rule applies turns on turnover, market shares, sector activities, the
buyer's identity and the deal's structure, which General Counsel decides with local counsel. A country with no rule
book here is listed for local counsel, never dropped, and a data room that names no sensitive sector or staff body
is never read as clean: the seller is asked. The waiting periods are kept in each rule's own units (working days,
business days, calendar days, weeks or months) for the close-date forecast, which shows its own assumptions.

Every rule below was read on 11 Dec 2026 from the regulator, the statute or a recognised report of it, linked in
"sources". Three things moved in 2026 and are flagged: Ireland's higher merger thresholds lapsed on 30 Sep 2026;
the UK's mandatory screening areas are being changed from 17 to 19; and new laws are adopted but not yet in force in
Switzerland, Japan (from 4 January 2027) and the EU (from 17 January 2028); Germany's new screening law is still a draft.
This is a checklist for the people advising on the deal, not legal advice.
"""
import datetime
import re

from src.diligence.dataroom import HR_FOLDER_NAMES

from src.diligence.ai_estate import NEGATIVE
from src.diligence.deal_map import AREAS, EEA, area_of, country, hr_path, hr_words, label
from src.guardrails.guardrails import clean_text

READ = "11 Dec 2026"
FDI, MERGER, STAFF = "investment screening", "merger control", "staff consultation"
KINDS = (FDI, MERGER, STAFF)
MANDATORY = "mandatory where triggered"
VOLUNTARY = "voluntary"
NOT_IN_FORCE = "adopted, not yet in force"
NO_GENERAL = "no general rule"
STANDINGS = (MANDATORY, VOLUNTARY, NOT_IN_FORCE, NO_GENERAL)
UNITS = ("working days", "business days", "calendar days", "weeks", "months")
NOT_READ = HR_FOLDER_NAMES  # the HR clean team's: never read here
EU_MEMBERS = tuple(c for c in EEA if c not in ("Iceland", "Norway", "Liechtenstein", "the EEA (country not named)"))
LEGAL_FIELDS = ("country", "kind", "name", "body", "standing", "suspensory", "trigger", "phases", "note", "sources",
                "read")


def _ph(name, length, unit, start, optional=False):
    p = {"name": name, "length": length, "unit": unit, "from": start}
    if optional:
        p["optional"] = True
    return p


def _r(rid, where, kind, name, body, standing, suspensory, trigger, phases=(), note="", sources=()):
    return {"id": rid, "country": where, "kind": kind, "name": name, "body": body, "standing": standing,
            "suspensory": suspensory, "trigger": trigger, "phases": tuple(phases), "note": note,
            "sources": tuple(sources), "read": READ}


GOVUK = "https://www.gov.uk/"
REGIMES = (
    # United Kingdom
    _r("GB-NSI", "United Kingdom", FDI, "National Security and Investment Act 2021", "the UK government",
       MANDATORY, True,
       "Gaining control (shares or votes rising past 25%, past 50%, or to 75% or more) of an entity active in one of "
       "the 17 sensitive areas, such as defence, artificial intelligence, data infrastructure, energy, communications "
       "and cryptographic authentication; mandatory notification covers entities, not assets",
       [_ph("review", 30, "working days", "the notification is accepted (acceptance took a median of 11 working days "
            "in 2025-26)"),
        _ph("assessment, if called in", 30, "working days", "the call-in notice", True),
        _ph("additional period", 45, "working days", "the end of the assessment period", True)],
       "Completing a notifiable acquisition without approval makes it void, and civil penalties reach 5% of global "
       "turnover or £10 million, whichever is greater. On 12 Mar 2026 the government confirmed the 17 areas become "
       "19 (Water added; Critical Minerals and Semiconductors on schedules of their own): a person checks which "
       "areas are in force on the signing date. Outside the mandatory areas notification is voluntary, but the government can call in an acquisition up to 5 years after it took place (6 months from becoming aware of it)",
       [GOVUK + "guidance/national-security-and-investment-act-guidance-on-acquisitions",
        "https://www.legislation.gov.uk/ukpga/2021/25/section/14",
        GOVUK + "government/publications/national-security-and-investment-act-2021-annual-report-2025-26/"
                "national-security-and-investment-act-2021-annual-report-2025-26-html",
        "https://kpmg.com/uk/en/insights/legal/what-is-in-what-is-out.html"]),
    _r("GB-CMA", "United Kingdom", MERGER, "Enterprise Act 2002, as amended by the DMCC Act 2024",
       "Competition and Markets Authority (CMA)", VOLUNTARY, False,
       "The target's UK turnover is at least £100 million; or the businesses together supply at least 25% of a good "
       "or service in the UK (or a region), the merger increases it, and one has UK turnover of at least £10 million; "
       "or one supplies at least 33% and has UK turnover over £350 million",
       [_ph("phase 1", 40, "working days", "the CMA launches its formal investigation"),
        _ph("phase 2, if referred", 24, "weeks", "the phase 2 reference", True),
        _ph("phase 2 extension, special circumstances", 8, "weeks", "the end of phase 2", True)],
       "Voluntary: the parties need not tell the CMA, but the CMA says there are significant benefits to telling it "
       "before completion where the businesses overlap. A safe harbour removes the share of supply test where each "
       "party's UK turnover is under £10 million",
       [GOVUK + "government/publications/mergers-how-they-are-investigated/mergers-how-they-are-investigated",
        "https://assets.publishing.service.gov.uk/media/64464da7529eda00123b02c1/annex_3-reforms_to_merger_control.pdf"]),
    _r("GB-TUPE", "United Kingdom", STAFF, "TUPE 2006 regulation 13; Information and Consultation of Employees "
       "Regulations 2004", "employee representatives", MANDATORY, None,
       "On a transfer of a business or part of it: inform the affected staff's representatives long enough before "
       "the transfer to allow consultation, and consult them with a view to seeking their agreement to any measures "
       "planned. A company with an agreement under the 2004 Regulations informs and consults under its terms",
       note="Whether TUPE reaches this deal turns on its structure, which General Counsel decides",
       sources=["https://www.legislation.gov.uk/uksi/2006/246/regulation/13"]),
    # Netherlands
    _r("NL-VIFO", "Netherlands", FDI, "Investment, Mergers and Acquisitions Security Screening Act (Wet Vifo), in "
       "force 1 June 2023", "Investment Screening Bureau (BTI), Ministry of Economic Affairs", MANDATORY, True,
       "A change of control of a vital provider (such as heat transport, nuclear energy, or key financial and "
       "energy infrastructure) or of a company with sensitive technology, or gaining significant influence in a "
       "company with highly sensitive technology; notified to the BTI before completion",
       [_ph("notification", 8, "weeks", "the notification is received (paused while the BTI waits for information)"),
        _ph("further investigation", 6, "months", "the end of the eight weeks", True)],
       "If the BTI says nothing within the period, the deal is allowed by law; a review decision, where needed, has "
       "its own eight weeks. Gas, electricity and telecommunications have sector screening of their own",
       ["https://www.stibbe.com/nl/publications-and-insights/wet-veiligheidstoets-investeringen-fusies-en-overnames-0",
        "https://www.bureautoetsinginvesteringen.nl/het-stelsel-van-toetsen/wet-veiligheidstoets-investeringen-fusies-en-overnames"]),
    _r("NL-ACM", "Netherlands", MERGER, "Competition Act (Mededingingswet) article 29",
       "Authority for Consumers and Markets (ACM)", MANDATORY, True,
       "Combined worldwide annual turnover of €150 million or more, and at least two of the businesses each with "
       "€30 million or more in the Netherlands",
       [_ph("notification phase", 4, "weeks", "the ACM receives the notification (time to answer its questions is "
            "added)"),
        _ph("licence phase, if needed", 13, "weeks", "the ACM receives the licence application", True)],
       "The deal must wait until the ACM decides. A bill giving the ACM power to call in deals below the "
       "thresholds was before the Dutch Parliament in 2025-26 (Kamerstuk 36 774): a person checks",
       ["https://www.acm.nl/nl/onderwerpen/concurrentie-en-marktwerking/concentraties-van-bedrijven/"
        "vergunning-aanvragen-voor-fusie-overname-of-joint-venture",
        "https://zoek.officielebekendmakingen.nl/kst-36774-4.pdf"]),
    _r("NL-WOR", "Netherlands", STAFF, "Works Councils Act (WOR) article 25; SER Merger Code 2015",
       "works council (ondernemingsraad) and the trade unions involved",
       MANDATORY, None,
       "A proposed decision to transfer control of the company or part of it (including a sale of a majority of the "
       "shares) needs the works council's advice, asked at a time when it can still have a real influence on the "
       "decision: concrete and worked out, but not yet final. Under the SER Merger Code 2015, where 50 or more "
       "people normally work in the Netherlands, the trade unions involved must be told in time, while they can "
       "still have a real influence, and the SER secretariat told at the same time",
       note="The Enterprise Chamber can order a decision taken without a proper advice process to be withdrawn. The Merger Code is the SER's code of conduct, with its own disputes committee",
       sources=["https://www.loyensloeff.com/nl/insights/news--events/news/uitspraak-ok-bevestigt-het-belang-van-een-zorgvuldig-or-adviestraject/",
                "https://www.dirkzwager.nl/kennis/artikelen/de-overnamepraktijk-de-rol-van-de-ondernemingsraad-ii",
                "https://www.officielebekendmakingen.nl/stcrt-2015-31544.pdf",
                "https://www.accountant.nl/nieuws/2015/9/ser-herziet-fusiegedragsregels/",
                "https://www.dirkzwager.nl/kennis/artikelen/valerie-sijberden"]),
    # Germany
    _r("DE-AWV", "Germany", FDI, "Foreign Trade and Payments Act and Ordinance (AWG and AWV)",
       "Federal Ministry for Economic Affairs and Energy (BMWE)", MANDATORY, True,
       "Any buyer from outside Germany reaching 10% of the votes in a company in a sector-specific area (such as "
       "defence and IT security for classified information); a buyer from outside the EU and EFTA reaching 10% in "
       "critical infrastructure and the other areas in AWV section 55a(1) numbers 1 to 7, or 20% in the further "
       "areas in numbers 8 to 27 (such as artificial intelligence, robotics and semiconductors): all of these must "
       "be notified. Elsewhere 25% for a buyer from outside the EU and EFTA, which the ministry can review on its "
       "own initiative",
       [_ph("review opening", 2, "months", "the ministry learns of the signed deal or receives the notification"),
        _ph("review, if opened", 4, "months", "the full set of documents is submitted", True)],
       "Every deal that must be notified is provisionally ineffective until cleared (AWG section 15(3)); a deal the "
       "ministry reviews only on its own initiative takes effect, but can be prohibited. A new Investment Screening "
       "Act (IPG) was out in draft for consultation from 15 Oct 2026 and is not in force: a person checks",
       ["https://www.gesetze-im-internet.de/awg_2013/__15.html",
        "https://www.gesetze-im-internet.de/awv_2013/__56.html",
        "https://www.gesetze-im-internet.de/awv_2013/__60.html",
        "https://www.nortonrosefulbright.com/en-de/knowledge/publications/665f6155/foreign-investment-screening-germany",
        "https://www.bundeswirtschaftsministerium.de/Redaktion/DE/Artikel/Service/Gesetzesvorhaben/2026/"
        "20261022-investitionspruefungsrecht.html"]),
    _r("DE-BKARTA", "Germany", MERGER, "Act against Restraints of Competition (GWB) sections 35, 40 and 41",
       "Bundeskartellamt", MANDATORY, True,
       "Combined worldwide turnover over €500 million, with one business over €50 million and another over "
       "€17.5 million in Germany; or a deal worth over €400 million where the target is active in Germany to a "
       "significant extent",
       [_ph("first phase", 1, "months", "the complete notification is received"),
        _ph("main examination, if opened (in all)", 5, "months", "the complete notification is received", True)],
       "A merger may not be completed before clearance or the end of the time limits; a deal completed in breach is "
       "void",
       ["https://www.gesetze-im-internet.de/gwb/__35.html", "https://www.gesetze-im-internet.de/gwb/__40.html",
        "https://www.gesetze-im-internet.de/gwb/__41.html"]),
    _r("DE-BETRVG", "Germany", STAFF, "Works Constitution Act (BetrVG) section 106; Civil Code (BGB) section 613a(5) and (6)",
       "economic committee of the works council; the affected employees", MANDATORY, None,
       "In a company with more than 100 permanent staff, the economic committee must be told in good time and in "
       "full of a takeover that brings control, with details of the buyer, its plans for the business and the "
       "effect on staff. On a transfer of a business or part of it, each affected employee must be told in text form, "
       "before the transfer, of its date, its reason, its consequences for them and the measures planned, and may "
       "object in writing within one month",
       sources=["https://www.gesetze-im-internet.de/betrvg/__106.html",
                "https://www.gesetze-im-internet.de/bgb/__613a.html"]),
    # Switzerland
    _r("CH-IPG", "Switzerland", FDI, "Investment Screening Act (IPG), adopted 19 Dec 2025",
       "State Secretariat for Economic Affairs (SECO)", NOT_IN_FORCE, None,
       "Once in force (expected 2027): prior approval for takeovers of Swiss companies in especially critical "
       "sectors by foreign state-controlled investors; no applications can yet be made",
       sources=["https://www.seco.admin.ch/en/investment-screening"]),
    _r("CH-LEXKOLLER", "Switzerland", FDI, "Federal Act on the Acquisition of Real Estate by Persons Abroad (Lex "
       "Koller)", "the cantonal authority where the property is", MANDATORY, None,
       "A person abroad (including a foreign company, or a Swiss company under foreign control) acquiring Swiss "
       "residential or other non-commercial real estate, including through shares in a company that holds it, "
       "generally needs authorisation; property used for the business is the main exception",
       note="In force, unlike the new screening act: a person checks what property the target holds",
       sources=["https://www.bj.admin.ch/en/acquisition-of-property-by-foreign-non-residents",
                "https://chambers.com/content/item/6642"]),
    _r("CH-COMCO", "Switzerland", MERGER, "Cartel Act article 9", "Competition Commission (COMCO)", MANDATORY, True,
       "Combined turnover of at least CHF 2 billion worldwide or CHF 500 million in Switzerland, and at least two "
       "businesses each with at least CHF 100 million in Switzerland",
       [_ph("preliminary examination", 1, "months", "the complete notification is received"),
        _ph("in-depth examination, if opened", 4, "months", "the decision to open it", True)],
       "Parliament adopted a revised Cartel Act on 19 Dec 2025, replacing the dominance test with the SIEC test "
       "(a significant impediment to effective competition); it is expected in force no earlier than 2027: a person "
       "checks which applies",
       ["https://www.droit-bilingue.ch/en-de/2/25/251-9-12.html",
        "https://gpg-pdf.chambers.com/Merger-Control-2026/624/",
        "https://insightplus.bakermckenzie.com/bm/antitrust-competition_1/switzerland-parliament-passes-revised-cartel-act"]),
    _r("CH-OR333A", "Switzerland", STAFF, "Code of Obligations article 333a", "employee representatives, or the staff",
       MANDATORY, None,
       "On a transfer of the business or part of it: inform the employees' representatives (or the staff, where "
       "there are none) in good time before the transfer",
       sources=["https://lawbrary.ch/law/art/OR-v2023.02-en-art-333a"]),
    # Brazil
    _r("BR-NONE", "Brazil", FDI, "No single screening law", "sector regulators", NO_GENERAL, None,
       "No single review authority or test: security scrutiny arises in specific contexts such as rural land, "
       "border areas, media, telecommunications and financial institutions",
       sources=["https://gpg-pdf.chambers.com/investing-in-2026/72/"]),
    _r("BR-CADE", "Brazil", MERGER, "Law 12,529/2011 article 88", "Administrative Council for Economic Defence (CADE)",
       MANDATORY, True,
       "One group with gross turnover in Brazil of R$750 million or more, and another with R$75 million or more, in "
       "the year before the deal",
       [_ph("review", 240, "calendar days", "the filing, or its amendment"),
        _ph("extension", 90, "calendar days", "the end of the 240 days (60 at the parties' request, 90 by the "
            "Tribunal)", True)],
       "Deals may not close before CADE clears them. CADE consulted until 6 Nov 2026 on revising its merger review "
       "rules (Resolution 33/2022); the revision does not change the article 88 turnover thresholds: a person "
       "checks the outcome",
       ["https://www.gov.br/pt-br/servicos/solicitar-aprovacao-para-ato-de-concentracao-economica-sob-o-procedimento-ordinario",
        "https://cdn.cade.gov.br/Portal/centrais-de-conteudo/publicacoes/guias-e-manuais-administrativos-e-procedimentais/"
        "manual-interno-da-sg-para-casos-ordinarios.pdf",
        "https://www.mattosfilho.com.br/unico/cade-atos-concentracao/"]),
    _r("BR-STAFF", "Brazil", STAFF, "No general consultation duty", "unions only in a mass dismissal", NO_GENERAL, None,
       "No general duty to consult staff or a works council before a share or asset deal; the union is told only in "
       "a mass dismissal, unless a contract, collective agreement or internal rule says otherwise",
       sources=["https://cms.law/en/int/expert-guides/cms-expert-guide-to-employment-issues-in-m-a-transactions/brazil"]),
    # Nigeria
    _r("NG-NONE", "Nigeria", FDI, "No general screening law", "sector regulators", NO_GENERAL, None,
       "No general standalone national security review; sector rules apply, such as at least 51% Nigerian ownership "
       "in oil and gas",
       sources=["https://gpg-pdf.chambers.com/Energy-Infrastructure-M-and-A-25/309/"]),
    _r("NG-FCCPC", "Nigeria", MERGER, "Federal Competition and Consumer Protection Act 2018 section 93",
       "Federal Competition and Consumer Protection Commission (FCCPC)", MANDATORY, True,
       "Combined annual turnover of the buyer and target in, into or from Nigeria of ₦1 billion or more, or the "
       "target's own of ₦500 million or more (Notice of Threshold for Merger Notification)",
       [_ph("large merger review", 60, "business days", "the notification requirements are met"),
        _ph("extension", 60, "business days", "the end of the first 60", True)],
       "Nigeria is also an ECOWAS member: see the regional rule",
       ["https://mergers.fccpc.gov.ng/faqs/GEN/how-long-does-it-take-to-process-a-merger",
        "https://www.mondaq.com/nigeria/antitrust-eu-competition/1779678/merger-control-and-notification-obligations-"
        "under-the-fccpa-2018-a-legal-analysis-and-emerging-enforcement-trends"]),
    _r("NG-STAFF", "Nigeria", STAFF, "FCCPC merger notice to unions; Labour Act", "registered trade unions or "
       "employees", MANDATORY, None,
       "The FCCPC requires the parties to give a copy of the merger notice to any registered trade union, or to the "
       "employees or their representatives where there is none; in an asset sale, moving staff needs their consent",
       note="Nigeria has no statutory works council system",
       sources=["https://gpg-pdf.chambers.com/corporate-m-and-a-2026/948/",
                "https://gpg-pdf.chambers.com/Energy-Infrastructure-M-and-A-25/310/"]),
    # Kenya
    _r("KE-NONE", "Kenya", FDI, "No general screening law", "sector regulators", NO_GENERAL, None,
       "Restrictions on foreign investment are sector-specific (such as mining, private security and engineering); "
       "there is no specific rule requiring security reviews",
       sources=["https://gpg-pdf.chambers.com/corporate-m-and-a-2026/706/",
                "https://gpg-pdf.chambers.com/private-equity-2025/354/"]),
    _r("KE-CAK", "Kenya", MERGER, "Competition Act 2010 sections 42 to 44", "Competition Authority of Kenya (CAK)",
       MANDATORY, True,
       "Combined turnover or assets in Kenya (whichever is higher) of KES 1 billion with the target's above KES 500 "
       "million; or the buyer's above KES 10 billion where the parties are in the same or a vertically linked "
       "market (unless the COMESA thresholds are met)",
       [_ph("determination", 60, "calendar days", "the notification is received, or any further information asked "
            "for"),
        _ph("extension, if complex", 60, "calendar days", "the end of the first 60", True)],
       "No one may implement the merger before the CAK approves it; the CAK weighs the effect on jobs (section "
       "46(2)). Kenya is also in COMESA and the East African Community: see the regional rules",
       ["https://www.policyvault.africa/wp-content/uploads/policy/KEN177.pdf",
        "https://gpg-pdf.chambers.com/corporate-m-and-a-2026/707/"]),
    _r("KE-STAFF", "Kenya", STAFF, "No law on transferring staff in M&A", "none set by law", NO_GENERAL, None,
       "No law regulates transferring employees in an M&A deal; the CAK can make approval conditional on keeping "
       "staff",
       sources=["https://gpg-pdf.chambers.com/corporate-m-and-a-2026/708/",
                "https://www.cliffedekkerhofmeyr.com/en/news/publications/2025/Practice/Employment-Law/"
                "employment-law-alert-25-september-Employment-considerations-in-Kenyan-merger-control"]),
    # South Africa
    _r("ZA-18A", "South Africa", FDI, "Competition Act section 18A (national security)", "a committee the President "
       "constitutes", NOT_IN_FORCE, None,
       "Mergers involving a foreign acquiring firm in sectors on a published list of national security interests; "
       "enacted, but no list has been published and the provision is not in force",
       sources=["https://www.acts.co.za/competition/18a__intervention_in_merger_pr",
                "https://gpg-pdf.chambers.com/corporate-m-and-a-2026/1197/"]),
    _r("ZA-COMP", "South Africa", MERGER, "Competition Act 1998 sections 11, 13A, 14 and 14A",
       "Competition Commission and Competition Tribunal", MANDATORY, True,
       "As at 1 May 2026: an intermediate merger at combined turnover or assets of R1 billion with the target's of "
       "R200 million; a large merger at R9.5 billion with the target's of R280 million",
       [_ph("intermediate merger", 20, "business days", "all notification requirements are met"),
        _ph("intermediate extension", 40, "business days", "the end of the 20", True),
        _ph("large merger recommendation to the Tribunal", 40, "business days", "all notification requirements are "
            "met", True)],
       "The Tribunal decides a large merger after the Commission's recommendation, and may extend that period 15 "
       "business days at a time",
       ["https://www.compcom.co.za/merger-thresholds/",
        "https://www.acts.co.za/competition/14_competition_commission_intermediate_merger_proceedings",
        "https://www.acts.co.za/competition/14a_competition_commission_large_merger_proceedings"]),
    _r("ZA-13A", "South Africa", STAFF, "Competition Act section 13A(2); Labour Relations Act section 197",
       "registered trade unions or employee representatives", MANDATORY, None,
       "A party to an intermediate or large merger must give its merger notice to any registered trade union "
       "representing a substantial number of its employees, or to the employees or their representatives where "
       "there is none. On a transfer of a business as a going concern, the employment contracts move to the new "
       "employer automatically (Labour Relations Act section 197)",
       sources=["https://www.internationalcompetitionnetwork.org/wp-content/uploads/2021/10/MWGTemplate2021SouthAfrica.pdf",
                "https://werksmans.com/automatic-transfers-of-employment-the-strength-of-section-197/"]),
    # India
    _r("IN-PN3", "India", FDI, "Press Note 3 (2020), as amended by Press Note 2 (2026)", "Government of India",
       MANDATORY, True,
       "Investment by an entity of a country sharing a land border with India, or whose beneficial owner (as defined "
       "in the anti-money-laundering rules) is a citizen of one, needs Government approval; an investor whose "
       "beneficial ownership from those countries is non-controlling and up to 10% may use the automatic route, "
       "with reporting. Other investment follows each sector's cap and route",
       note="Press Note 2 (2026), dated 15 Mar 2026 after the Cabinet's approval on 10 Mar 2026, set these "
            "tests: a person checks the buyer's owners",
       sources=["https://nishithdesai.com/default.aspx?ev=v&id=15555",
                "https://cms.law/en/int/legal-updates/decoding-investment-into-india-for-land-border-countries",
                "https://www.pmindia.gov.in/?p=16809824",
                "https://www.barandbench.com/view-point/looking-through-the-faade-the-pn3-update-and-beneficial-ownership-debate"]),
    _r("IN-CCI", "India", MERGER, "Competition Act 2002 sections 5 and 6, as amended in 2023",
       "Competition Commission of India (CCI)", MANDATORY, True,
       "Asset and turnover thresholds for the parties or their groups, in India and worldwide; or a deal worth over "
       "₹2,000 crore. A target with assets of ₹450 crore or less, or turnover of ₹1,250 crore or less, in India is "
       "exempt, unless the deal value test is met",
       [_ph("prima facie view", 30, "calendar days", "the notice is filed"),
        _ph("overall limit", 150, "calendar days", "the notice is filed", True)],
       "If the CCI forms no prima facie view within 30 days the deal is deemed approved",
       ["https://cci.gov.in/combination/combination/filing-of-combination-notice/introduction",
        "https://pib.gov.in/PressReleasePage.aspx?PRID=2012821",
        "https://barandbench.com/news/mca-notifies-2000-crore-deal-value-threshold-mergers-combinations"]),
    _r("IN-IRC", "India", STAFF, "Industrial Relations Code 2020 section 73, in force 21 Nov 2025", "the workers",
       MANDATORY, None,
       "When an establishment is transferred, workers with more than one year's service are entitled to notice and "
       "compensation as if retrenched, unless the conditions in the proviso are met",
       sources=["https://future.indiankanoon.org/doc/195261148/",
                "https://www.indiacode.nic.in/bitstream/123456789/22040/1/aa202035.pdf"]),
    # Singapore
    _r("SG-SIRA", "Singapore", FDI, "Significant Investments Review Act 2024", "Ministry of Trade and Industry",
       MANDATORY, True,
       "Only for entities designated as critical to national security (an initial list of nine was published on "
       "31 May 2024): approval is needed before becoming a 12%, 25% or 50% controller",
       note="Transactions completed without approval are void",
       sources=["https://nortonrosefulbright.com/en-sg/knowledge/publications/c4df8db7/"
                "statutory-developments-in-singapores-foreign-direct-investment-regime-commencement",
                "https://www.allenandgledhill.com/perspectives/articles/27132/sgkh-significant-investments-review-bill-"
                "passed-to-regulate-significant-investments-in-entities-critical-to-s-national-security-interests-"
                "including-calling-in-powers"]),
    _r("SG-CCS", "Singapore", MERGER, "Competition Act 2004 section 54", "Competition and Consumer Commission of "
       "Singapore (CCS)", VOLUNTARY, False,
       "Indicators only: the merged firm would have a market share of 40% or more, or 20% to 40% where the three "
       "largest firms together hold 70% or more",
       [_ph("phase 1", 30, "working days", "a complete Form M1 is received (25 on the streamlined track)"),
        _ph("phase 1 extension", 20, "working days", "the end of phase 1", True),
        _ph("phase 2, if opened", 100, "working days", "a complete Form M2 is received", True)],
       "Singapore has no statutory filing thresholds; parties are generally encouraged to notify before completion",
       ["https://www.ccs.gov.sg/get-in-touch/for-businesses/notify-a-merger/merger-notification-procedures/",
        "https://gpg-pdf.chambers.com/Doing-Business-In-2026/946/"]),
    _r("SG-EA18A", "Singapore", STAFF, "Employment Act section 18A", "the affected employees or their union",
       MANDATORY, None,
       "On a transfer of a business: notify the affected employees or their union of the transfer within a "
       "reasonable time before it, and tell them its terms so that consultation can take place",
       sources=["https://www.mom.gov.sg/employment-practices/transfer-of-employment"]),
    # China
    _r("CN-FISR", "China", FDI, "Measures for the Security Review of Foreign Investment (2021)", "the working "
       "mechanism office at the NDRC and MOFCOM", MANDATORY, True,
       "Foreign investment in military and defence-related areas, or gaining actual control of a business in "
       "important areas such as energy, infrastructure, key technologies and important information services",
       [_ph("initial review", 15, "working days", "the complete declaration is received"),
        _ph("general review", 30, "working days", "the general review starts", True),
        _ph("special review", 60, "working days", "the special review starts", True)],
       "An investment that should have been declared may be ordered unwound",
       ["https://www.chinalawtranslate.com/foreigninvestmentsecurityreview/",
        "https://www.ndrc.gov.cn/xwdt/xwfb/202012/t20201219_1255024.html"]),
    _r("CN-SAMR", "China", MERGER, "Anti-Monopoly Law (2022) and State Council thresholds (2024)",
       "State Administration for Market Regulation (SAMR)", MANDATORY, True,
       "Combined worldwide turnover over RMB 12 billion with at least two businesses each over RMB 800 million in "
       "China; or combined turnover in China over RMB 4 billion with at least two each over RMB 800 million",
       [_ph("preliminary review", 30, "calendar days", "the complete filing is accepted"),
        _ph("further review", 90, "calendar days", "the decision to review further", True),
        _ph("extension", 60, "calendar days", "the end of the further review", True)],
       "A deal meeting the thresholds may not be implemented before clearance; since 2022 SAMR can stop the clock",
       ["https://www.gov.cn/zhengce/content/202401/content_6928387.htm", "https://junhe.com/legal-updates/1872"]),
    _r("CN-CL17", "China", STAFF, "Company Law (2023 revision) article 17", "the company's trade union", MANDATORY,
       None,
       "When a company studies and decides on a restructuring, dissolution or major operating issue, it must hear "
       "the opinions of its trade union",
       sources=["https://yct.sh.gov.cn/portal_yct/images/files/s_20240531_2.pdf"]),
    # Japan
    _r("JP-FEFTA", "Japan", FDI, "Foreign Exchange and Foreign Trade Act (FEFTA) article 27",
       "Ministry of Finance and the ministries for each sector", MANDATORY, True,
       "A foreign investor investing in a Japanese company in a designated business sector (from 1% of a listed "
       "company) files a prior notification",
       [_ph("investment prohibition period", 30, "calendar days", "the notification is accepted")],
       "The period can be shortened or extended. The amended FEFTA and its regulations generally take effect on "
       "4 January 2027, with revised designated sectors and indirect investment rules applying to investments from "
       "3 February 2027: a person checks",
       ["https://www.mof.go.jp/english/policy/international_policy/fdi/Overview/outline2.pdf",
        "https://www.orrick.com/zh-CN/Insights/2026/11/Japan-Finalizes-Implementing-Regulations-for-Revised-FEFTA-"
        "Foreign-Investment-Screening-Regime-Pt-2"]),
    _r("JP-JFTC", "Japan", MERGER, "Antimonopoly Act", "Japan Fair Trade Commission (JFTC)", MANDATORY, True,
       "For a share acquisition crossing 20% or 50% of the votes: the buyer group's sales in Japan over JPY 20 "
       "billion and the target group's over JPY 5 billion",
       [_ph("waiting period", 30, "calendar days", "the notification is accepted"),
        _ph("phase 2, if opened", 120, "calendar days", "the notification is accepted (or 90 days from receiving "
            "all reports asked for, if later)", True)],
       "Closing is prohibited during the waiting period unless the JFTC shortens it",
       ["https://www.jftc.go.jp/en/policy%5Fenforcement/mergers/ICNmerger%5Ffiles/ICN%5Fmerger%5Ftemplate%5FJapan%5Fv2%5Fclean.2015.pdf",
        "https://chambers.com/articles/merger-control-regulations-in-japan"]),
    _r("JP-STAFF", "Japan", STAFF, "Labor Contract Succession Act (company splits)", "the labour union, where there "
       "is a labour agreement", MANDATORY, None,
       "Applies to company splits only: the split company must notify, in writing, the affected workers and the "
       "labour union it has a labour agreement with by the notice deadline (where shareholder approval is needed, the day before the date two weeks "
       "before the meeting; otherwise as the Act sets). Japan has no works council system, and a share sale has no statutory consultation "
       "duty",
       note="A union's collective agreement may give it a right to be consulted first: a person checks",
       sources=["https://www.mhlw.go.jp/file/06-Seisakujouhou-12600000-Seisakutoukatsukan/0000146989.pdf",
                "https://www.japaneselawtranslation.go.jp/en/laws/view/3808",
                "https://gpg-pdf.chambers.com/Energy-Infrastructure-M-and-A-25/251/"]),
    # Ireland
    _r("IE-STCT", "Ireland", FDI, "Screening of Third Country Transactions Act 2023, in force 6 Jan 2025",
       "Minister for Enterprise, Tourism and Employment", MANDATORY, True,
       "A third-country investor (from outside the EU, the EEA and Switzerland, so including the UK and the US) "
       "acquiring control of or a stake in an Irish business in a sensitive area, where the deal is worth at least "
       "€2 million",
       [_ph("notice before completion", 10, "calendar days", "the notification (it is due at least this long before "
            "completion)"),
        _ph("screening decision", 90, "calendar days", "the screening notice", True),
        _ph("extension", 45, "calendar days", "the end of the 90 days", True)],
       "There is no voluntary filing. The Minister can call in a deal that is not notifiable up to 15 months after "
       "it completes, and a notifiable deal that was not notified up to 5 years after completion or 6 months after "
       "becoming aware of it, whichever is later",
       ["https://www.irishstatutebook.ie/2023/en/act/pub/0028/sec0010.html",
        "https://enterprise.gov.ie/en/publications/publication-files/inward-investment-screening-guidance-for-"
        "stakeholders-and-investors.pdf",
        "https://www.algoodbody.com/files/uploads/news_insights_pub/FDI_screening_act_2023.pdf",
        "https://www.irishstatutebook.ie/2023/en/act/pub/0028/sec0012.html"]),
    _r("IE-CCPC", "Ireland", MERGER, "Competition Act 2002 section 18",
       "Competition and Consumer Protection Commission (CCPC)", MANDATORY, True,
       "Aggregate turnover in the State of €60 million or more, and at least two of the businesses each with "
       "€10 million or more in the State",
       [_ph("phase 1", 30, "working days", "the appropriate date (45 if proposals are made)"),
        _ph("phase 2, if opened", 120, "working days", "the appropriate date (135 if proposals are made)", True)],
       "Higher thresholds (€100 million and €15 million) took effect on 1 July 2026 but lapsed on 30 Sep 2026 after a "
       "procedural issue, so the €60 million and €10 million thresholds apply again; the Department intends to "
       "bring back the higher thresholds in early January 2027. A media merger, as Part 3A of the "
       "Competition Act 2002 defines it, must be notified even below these thresholds, with a separate media review; the Media Regulation Act 2026 will move "
       "the specified media merger functions to Coimisiún na Meán from a date set by Ministerial order: a person checks which body applies",
       ["https://www.ccpc.ie/business/mergers/when-to-notify/",
        "https://www.lawsociety.ie/gazette/top-stories/2026/october/procedural-issue-affects-merger-thresholds/",
        "https://www.ccpc.ie/enforcement-and-regulation/mergers/merger-review-process",
        "https://www.gov.ie/en/department-of-culture-communications-and-sport/publications/media-mergers-your-questions-answered/",
        "https://www.algoodbody.com/insights-publications/media-regulation-act-2026-a-new-media-merger-system-for-ireland"]),
    _r("IE-TUPE", "Ireland", STAFF, "European Communities (Protection of Employees on Transfer of Undertakings) "
       "Regulations 2003, regulation 8", "employees' representatives", MANDATORY, None,
       "On a transfer of an undertaking: inform the employees' representatives, where reasonably practicable not "
       "later than 30 days before the transfer, and consult them on any measures planned",
       [_ph("information before the transfer", 30, "calendar days", "the transfer (where reasonably practicable)")],
       sources=["https://www.workplacerelations.ie/en/what_you_should_know/employer-obligations/"
                "transfer-of-undertakings/trans_undertakings.html"]),
    # European Union
    _r("EU-EUMR", "European Union", MERGER, "EU Merger Regulation (Regulation 139/2004)", "European Commission",
       MANDATORY, True,
       "An EU dimension: combined worldwide turnover over €5,000 million and EU-wide turnover of at least two of the "
       "businesses over €250 million each (or the second, lower test)",
       [_ph("phase I", 25, "working days", "notification"),
        _ph("phase II, if opened", 90, "working days", "the opening of phase II (extensions of 15 or 20 working "
            "days)", True)],
       "Where it applies, the Commission reviews the deal instead of the national authorities in the EU (a one-stop "
       "shop), so the Dutch, German and Irish merger filings fall away",
       ["https://competition-policy.ec.europa.eu/mergers/procedures_en"]),
    _r("EU-FSR", "European Union", MERGER, "Foreign Subsidies Regulation (Regulation 2022/2560)",
       "European Commission", MANDATORY, True,
       "The target, a merging party or the joint venture has EU turnover of at least €500 million, and the parties "
       "were granted foreign financial contributions of more than €50 million in the last three years",
       [_ph("preliminary review", 25, "working days", "a complete notification"),
        _ph("in-depth investigation, if opened", 90, "working days", "the opening (15 more if commitments are "
            "offered)", True)],
       "Pending the Commission's review, the deal cannot be completed",
       ["https://competition-policy.ec.europa.eu/foreign-subsidies-regulation/about_en",
        "https://www.nortonrosefulbright.com/en/knowledge/publications/bcb8011d/"
        "the-eu-foreign-subsidies-regulation-explained-what-business-should-know"]),
    _r("EU-FDI", "European Union", FDI, "Foreign Investment Screening Regulation (Regulation 2026/1386)",
       "each member state, with the Commission", NOT_IN_FORCE, None,
       "In force since 16 July 2026 and applying from 17 January 2028: every member state must then screen foreign "
       "investment in a common minimum set of sensitive sectors, including through EU subsidiaries of foreign "
       "investors; until then each country's own screening law applies",
       sources=["https://www.hsfkramer.com/notes/crt/2026-07/the-new-eu-fdi-screening-regulation-key-changes-and-"
                "implementation-timeline"]),
    _r("EU-EWC", "European Union", STAFF, "European Works Councils Directive (Directive 2009/38/EC)",
       "the European Works Council, or the agreed information and consultation procedure", MANDATORY, None,
       "A group with at least 1,000 employees in the member states and at least 150 in each of two of them: where "
       "it has a European Works Council or an agreed procedure, that body is informed and consulted on "
       "transnational matters, which a sale can be, under the agreement's terms",
       note="Directive (EU) 2025/2450, in force since 31 December 2025, amends it, with two years to transpose and "
            "a further year before national rules bind businesses: a person checks the national law in force",
       sources=["https://employment-social-affairs.ec.europa.eu/policies-and-activities/rights-work/labour-law/"
                "employee-involvement/european-works-councils_en",
                "https://eur-lex.europa.eu/eli/dir/2025/2450/oj/eng",
                "https://www.lewissilkin.com/insights/2025/12/18/navigating-the-new-european-works-council-directive-"
                "essential-insights-for-multinational-employers"]),
    # United States (read on 11 Dec 2026: the statute or regulation, and the regulator's own pages)
    _r("US-CFIUS", "United States", FDI, "Defense Production Act section 721; 31 CFR Part 800 (CFIUS)",
       "Committee on Foreign Investment in the United States (CFIUS), chaired by the Treasury", MANDATORY, False,
       "A foreign person's investment in a US business. A declaration is mandatory (31 CFR 800.401) where a foreign "
       "government would gain a substantial interest in a business dealing in critical technologies, critical "
       "infrastructure or sensitive personal data, or where the business makes critical technologies that would need "
       "a US export licence for the buyer; it is due 30 days before completion. Elsewhere a filing is voluntary",
       [_ph("declaration assessment", 30, "calendar days", "CFIUS accepts the declaration"),
        _ph("notice review", 45, "calendar days", "CFIUS accepts the notice", True),
        _ph("investigation, if opened", 45, "calendar days", "the end of the review", True),
        _ph("extension, extraordinary circumstances", 15, "calendar days", "the end of the investigation", True),
        _ph("President's decision, if referred", 15, "calendar days", "the end of the investigation", True)],
       "Missing a mandatory declaration can cost up to $5,000,000 or the value of the transaction, whichever is "
       "greater (31 CFR 800.901). A declaration can end with a request for a full notice, which then has its own 45-day "
       "review. A Known Investor fast track was in a pilot in 2026; it does not change what CFIUS can review: a person "
       "checks. Real estate near sensitive US sites has its own rules (31 CFR Part 802)",
       ["https://home.treasury.gov/policy-issues/international/the-committee-on-foreign-investment-in-the-united-states-cfius/cfius-overview",
        "https://www.ecfr.gov/current/title-31/subtitle-B/chapter-VIII/part-800/subpart-D/section-800.401",
        "https://www.ecfr.gov/current/title-31/subtitle-B/chapter-VIII/part-800/subpart-I/section-800.901",
        "https://cfius.gov/initiatives/known-investor-program/",
        "https://www.govinfo.gov/content/pkg/FR-2019-09-24/html/2019-20099.htm"]),
    _r("US-ITAR", "United States", FDI, "International Traffic in Arms Regulations (ITAR) section 122.4(b)",
       "Directorate of Defense Trade Controls (DDTC), State Department", MANDATORY, False,
       "A company registered with the DDTC (it makes or exports defence articles or services) that is to be sold to, "
       "or come under the ownership or control of, a foreign person must tell the DDTC at least 60 days in advance",
       [_ph("notice before the sale", 60, "calendar days", "the sale or transfer of control (the notice is due at least "
            "this long before it)")],
       "The notice does not replace any licence needed to export defence articles or services, or to share technical "
       "data with the buyer: a person checks before the buyer's reviewers see it",
       ["https://www.ecfr.gov/current/title-22/chapter-I/subchapter-M/part-122/section-122.4"]),
    _r("US-OUTBOUND", "United States", FDI, "Outbound Investment Security Program (31 CFR Part 850)",
       "US Treasury", MANDATORY, False,
       "A US person investing in, or acquiring, a business in a country of concern (China, including Hong Kong and "
       "Macau) that works in semiconductors and microelectronics, quantum information technologies or artificial "
       "intelligence systems: some deals are prohibited, and a notifiable one must be notified to the Treasury within "
       "30 calendar days after it completes",
       note="Congress wrote the program into law in the COINS Act (Dec 2025). The Treasury's proposed rule of Oct 2026 "
            "would add Cuba, Iran, North Korea, Russia and Venezuela under the Maduro regime (which the Treasury says no "
            "longer meets the definition), and more technologies; it is proposed, not in force, and "
            "until a final rule Part 850 applies: a person checks on the signing date",
       sources=["https://home.treasury.gov/policy-issues/international/outbound-investment-program",
                "https://home.treasury.gov/news/press-releases/jy2690",
                "https://www.federalregister.gov/documents/2026/10/26/2026-21786/outbound-investment-security-program-regulations",
                "https://www.kslaw.com/Insights/Articles/Treasury-Proposes-Expanded-Outbound-Investment-Rules-Under-the-COINS-Act"]),
    _r("US-HSR", "United States", MERGER, "Hart-Scott-Rodino Act (Clayton Act section 7A)",
       "Federal Trade Commission and the Department of Justice Antitrust Division", MANDATORY, True,
       "For deals closing from 17 Feb 2026: the buyer will hold voting securities, assets or non-corporate interests "
       "of the target worth more than $133.9 million; up to $535.5 million, the size-of-person test (figures of "
       "$26.8 million and $267.8 million) must also be met",
       [_ph("initial waiting period", 30, "calendar days", "the agencies receive both complete filings (15 for a cash "
            "tender offer)"),
        _ph("after a request for more information", 30, "calendar days", "the parties comply with the request (10 for "
            "a cash tender offer)", True)],
       "The parties may not close until the waiting period ends, unless the agencies end it early. A court vacated the "
       "2025 filing form (Chamber of Commerce v. FTC, 12 Feb 2026) and the appeal court refused a stay on 19 Mar 2026, "
       "so the agencies accept filings on the form in place before 10 Feb 2025 (the 2025 form may still be used). Filing fees run from $35,000 to $2,460,000 by deal size",
       ["https://www.law.cornell.edu/uscode/text/15/18a",
        "https://www.ftc.gov/enforcement/competition-matters/2026/01/new-hsr-thresholds-filing-fees-2026",
        "https://www.ftc.gov/enforcement/premerger-notification-program",
        "https://www.whitecase.com/insight-alert/hsr-rewind-new-hsr-rules-are-vacated-and-parties-return-old-hsr-form"]),
    _r("US-WARN", "United States", STAFF, "Worker Adjustment and Retraining Notification (WARN) Act",
       "the affected employees or their union, the state dislocated worker unit and the local government",
       MANDATORY, None,
       "An employer with 100 or more employees (part-time staff aside), or 100 or more who together work at least "
       "4,000 hours a week (overtime aside), must give 60 calendar days' written notice before a plant closing (a site, "
       "or a facility or operating unit in it, shut down so that 50 or more lose their jobs within 30 days) or a mass "
       "layoff (at least 50 and a third of a site, or 500, within 30 days). On a sale, the seller gives notice for job losses up to and including the date the sale takes "
       "effect, and the buyer for those after; the seller's staff count as the buyer's from that moment",
       [_ph("notice before a plant closing or mass layoff", 60, "calendar days", "the closing or layoff")],
       "WARN asks for notice of job losses, not consultation on the sale: where the sale brings no closing or layoff, "
       "no notice is needed. A union's rights are a separate question. States can add their own laws: New York's covers "
       "employers with 50 or more full-time employees and asks for 90 days' notice: a person checks each state where "
       "the target has staff",
       ["https://www.law.cornell.edu/uscode/text/29/2101",
        "https://www.law.cornell.edu/cfr/text/20/639.4",
        "https://webapps.dol.gov/elaws/eta/warn/faqs.asp",
        "https://www.pa.gov/agencies/dli/programs-services/workforce-development-home/warn-requirements.html",
        "https://dol.ny.gov/worker-adjustment-and-retraining-notification-warn"]),
    # Regional African regimes
    _r("COMESA", "COMESA", MERGER, "COMESA Competition and Consumer Protection Regulations 2025, in force 5 Dec 2025",
       "COMESA Competition and Consumer Commission", MANDATORY, True,
       "Combined turnover or assets in the COMESA market of USD 60 million or more, and at least two parties each "
       "with USD 10 million, unless each makes two-thirds of it in one and the same member state",
       [_ph("review", 120, "calendar days", "a complete notification (the clock can be stopped)")],
       "Fully suspensory since 5 Dec 2025; gun-jumping can cost up to 10% of COMESA turnover. The 120 days can be "
       "extended, and the 2025 Regulations set no outer limit on extensions: a person checks. A member state can also "
       "be in the East African Community, whose rule can apply too",
       ["https://www.dlapiper.com/en-gl/insights/publications/2026/01/comesa-merger-control-reforms-under-the-2025-regulations",
        "https://www.comesa.int/members/",
        "https://www.hsfkramer.com/notes/africa/2025-posts/new-comesa-competition-and-consumer-regulations-adopted-"
        "with-immediate-effect-key-changes-highlighted"]),
    _r("EAC", "East African Community", MERGER, "East African Community Competition Act and Mergers and "
       "Acquisitions Regulations 2025", "East African Community Competition Authority (EACCA)", MANDATORY, True,
       "Parties operating in two or more EAC states; combined turnover or assets in the EAC of USD 35 million or "
       "more, and at least two parties with combined turnover or assets of USD 20 million in the EAC, unless each "
       "makes two-thirds of it in one and the same member state",
       [_ph("decision", 120, "working days", "the notification (the Act says 120 days; the authority reads them as "
            "working days)")],
       "Receiving notifications since 1 Nov 2025; the forecast uses the authority's longer reading: a person checks",
       ["https://www.cliffedekkerhofmeyr.com/en/news/publications/2025/Practice/Competition-Law/competition-law-alert-"
        "17-september-regulation-of-competition-in-east-africa-by-the-east-african-community-competition-authority",
        "https://www.mondaq.com/antitrust-eu-competition/1686860/the-east-african-community-ushers-in-a-new-"
        "competition-and-mergers-regulatory-regime",
        "https://lexafrica.com/2025/10/eacca-merger-notification-regime/"]),
    _r("ECOWAS", "ECOWAS", MERGER, "ECOWAS Regulation C/REG.23/12/21 and Implementing Regulation 1/01/24",
       "ECOWAS Regional Competition Authority (ERCA)", MANDATORY, None,
       "Thresholds on ECOWAS-wide turnover and presence in member states, set in Implementing Regulation 1/01/24: a "
       "person checks the figures",
       note="Accepting and reviewing merger notices since January 2025; whether the regime is suspensory is not "
            "settled: a person checks",
       sources=["https://www.hsfkramer.com/zh/insights/2026-05/africa-in-focus-first-edition/ecowas-merger-control-regime",
                "https://bowmanslaw.com/insights/ecowas-africas-newest-regional-competition-regulator-becomes-fully-operational/"]),
)
REGIME_BY_ID = {r["id"]: r for r in REGIMES}
# Rules whose own trigger reaches only a buyer from outside a place (each trigger above says so): with a buyer from
# that place the rule is still listed, worded so it reads as applying only if the buyer counts as foreign (such as
# through who controls it), which a person checks. Never dropped: the code does not decide who controls the buyer.
FOREIGN_ONLY = {
    "US-CFIUS": (("United States",), "a foreign person"),
    "US-ITAR": (("United States",), "a foreign person"),
    "DE-AWV": (("Germany",), "a buyer from outside Germany"),
    "IE-STCT": (EU_MEMBERS + ("Iceland", "Norway", "Liechtenstein", "Switzerland"), "a third-country investor"),
    "JP-FEFTA": (("Japan",), "a foreign investor"),
    "CN-FISR": (("China",), "a foreign investor"),
    "CH-LEXKOLLER": (("Switzerland",), "a person abroad"),
    "CH-IPG": (("Switzerland",), "a foreign state-controlled investor"),
}
# The US outbound rule: a US buyer of a group company in a country of concern (31 CFR Part 850: China, including
# Hong Kong and Macau)
OUTBOUND = ("China", "Hong Kong", "Macao")
COVERED = tuple(dict.fromkeys(r["country"] for r in REGIMES if r["country"] not in
                              ("European Union", "COMESA", "East African Community", "ECOWAS")))
# Regional members this rule book holds (sources in each rule)
REGIONAL = {
    "COMESA": ("Burundi", "Comoros", "Democratic Republic of the Congo", "Djibouti", "Egypt", "Eritrea",
               "Eswatini", "Ethiopia", "Kenya", "Libya", "Madagascar", "Malawi", "Mauritius", "Rwanda",
               "Seychelles", "Somalia", "Sudan", "Tunisia", "Uganda", "Zambia", "Zimbabwe"),
    "EAC": ("Burundi", "Democratic Republic of the Congo", "Kenya", "Rwanda", "Somalia", "South Sudan", "Tanzania",
            "Uganda"),
    "ECOWAS": ("Benin", "Cape Verde", "Côte d'Ivoire", "Gambia", "Ghana", "Guinea", "Guinea-Bissau", "Liberia",
               "Nigeria", "Senegal", "Sierra Leone", "Togo"),
}

# Sectors that screening laws treat as sensitive (the UK's 17 areas and the EU's common minimum), matched whole and
# in any case. A match lists the document for General Counsel; it decides nothing.
SECTORS = {
    # "defence" alone is also a legal word ("our defence to the claim"), so it counts only as a sector or a ministry
    # (a flood, sea, coastal, immune, insurance or legal defence is not the sector)
    "defence": r"(?<!flood )(?<!flood-)(?<!immune )(?<!insurance )(?<!legal )"
               r"(?:defen[cs]e (?:sector|industry|contracts?|contractors?|customers?|equipment|systems?|technology|"
               r"suppliers?|forces|division|revenue|sales|business|primes?|segment|market|electronics|ministry|"
               r"procurement|programmes?)|defen[cs]e[- ]related|defen[cs]e and (?:aerospace|security))|"
               r"aerospace and defen[cs]e|(?-i:DoD)(?=[ -](?:contracts?|contractors?|suppliers?|customers?|programmes?|"
               r"programs?|funded)\b)|(?-i:(?:[Ff]rom|[Bb]y|[Ww]ith|[Ff]or) the DoD)\b|"
               r"(?-i:[Tt]he DoD (?:funded|awarded|contracted|paid|buys))|Department of Defen[cs]e|"
               r"(?-i:NATO)|Bundeswehr|"
               r"Ministry of Defen[cs]e|(?-i:MoD)|military(?! time)|armed forces|munitions?|weapons?",
    "dual-use goods": r"dual[- ]use|export[- ]controll?ed",
    "cryptography": r"encrypt\w*|cryptograph\w*",
    "artificial intelligence": r"artificial intelligence|machine learning|AI models?|AI systems?|AI[- ]powered|"
                               r"generative AI",
    "semiconductors": r"semiconductors?|microchips?|chip design",
    "quantum": r"quantum (?:comput\w*|technolog\w*|sens\w*|communication\w*)",
    "satellites and space": r"satellites?|space (?:technology|systems?|launch\w*)",
    "energy and nuclear": r"electricity|power grid|gas (?:network|supply|pipelines?)|energy (?:network|supply|"
                          r"generation)|nuclear(?![- ]famil)",
    "communications": r"telecom\w*|mobile networks?|5G|fibre networks?|broadband networks?",
    "data infrastructure": r"data[- ]?cent(?:re|er)s?|cloud (?:hosting|infrastructure)",
    "transport": r"airports?|railways?|air traffic|seaports?",
    "water": r"water (?:supply|utility|company|treatment)|sewerage",
    "critical minerals": r"critical minerals?|rare earths?|lithium|cobalt",
    "health": r"hospitals?|medical devices?|pharmaceutical\w*|vaccines?",
    "government and emergency services": r"Ministry of \w+|government (?:contracts?|customers?|suppliers?)|"
                                         r"emergency services",
    "financial infrastructure": r"payment systems?|clearing house|stock exchange",
}
_SECTORS = {k: re.compile(r"\b(?:" + v + r")\b", re.I) for k, v in SECTORS.items()}
STAFF_BODIES = {
    "works council": r"(?:European )?works?[- ]councils?|ondernemingsra(?:ad|den)|personeelsvertegenwoordiging|"
                     r"(?:Gesamt|Konzern)?betriebsr(?:at|äte|aete)\w*|comit[eé] social et [eé]conomique|"
                     r"comit[eé] d'entreprise|comit[eé] de empresa|staff councils?|employee forums?|"
                     r"(?-i:(?:[Ll]es?|[Dd]u|[Aa]u|[Uu]n|[Dd]es) CSE)|"
                     r"(?-i:(?:[Dd]e|[Oo]nze|[Zz]ijn|[Hh]et) C?OR(?:-advies)?)|Betriebsvereinbarung\w*|"
                     r"comit[eé] de groupe",
    "economic committee": r"Wirtschaftsausschuss|economic committee",
    "trade union": r"trade unions?(?! membership)|labou?r unions?|union recognition|recognition agreements?|Gewerkschaft\w*|sindicatos?|syndicats? de (?:salari[eé]s|"
                   r"travailleurs)|organisations? syndicales?|vakbond(?:en)?|recogni[sz]ed unions?|"
                   r"recogni[sz]es (?:the )?(?:union|Unite|Unison|GMB)|syndicats? (?:CFDT|CGT|FO|CFTC|CFE-CGC)|"
                   r"d[eé]l[eé]gu[eé]s? syndica(?:l|ux)",
    "collective agreement": r"collective (?:bargaining |labou?r )?agreements?|collective bargaining|"
                            r"\w*tarifvertr(?:ag|äge|aege)\w*|(?<![.@\w-])(?-i:cao)(?![@.-]\w)|collectieve arbeidsovereenkomst|"
                            r"conventions? collectives?|accords? collectifs?|convenios? colectivos?|"
                            r"conven[çc][aã]o coletiva",
    "employee representatives": r"(?:employees?'?|staff|workers'?) representatives?|repr[eé]sentants? du personnel|"
                                r"representantes (?:legales )?de los trabajadores|representaci[oó]n legal de los trabajadores|"
                                r"d[eé]l[eé]gu[eé]s du personnel|comiss[aã]o de trabalhadores",
}
# Words in scripts without spaces between words, matched without word edges
# (the Chinese for trade union, 工会, is left out: it sits inside everyday words such as 施工会社; the standard
# staff question always goes to the seller)
_STAFF_CJK = {"trade union": "労働組合", "employee representatives": "[职職]工代表大会|過半数代表"}
_STAFF = {k: re.compile(r"\b(?:" + v + r")\b" + (f"|{_STAFF_CJK[k]}" if k in _STAFF_CJK else ""), re.I)
          for k, v in STAFF_BODIES.items()}
_SENTENCE = re.compile(r"(?<=[.!?])\s+|\n+")
_HYPHENS = re.compile("[\u2010-\u2015\u2212]")  # "dual\u2013use" reads as "dual-use"
NEGATIVE_REACH = 40
RECORD_KEYS = ("checked", "run_date", "read", "parties", "entities", "target_countries", "parties_given",
               "settings_problems", "regimes", "sectors", "staff_bodies", "not_covered", "areas_read",
               "questions", "steps", "timeline", "coverage")
READ_DATE = datetime.date(2026, 12, 11)
# How every step this check writes begins: a status whose record no longer checks out loses these steps
STEP_PREFIXES = ("Deal team to fix the deal parties file", "Deal team to set where the seller's group companies",
                 "General Counsel to decide, country by country", "General Counsel and the deal team to make each "
                 "approval", "General Counsel to check which Irish merger thresholds", "General Counsel to check, on "
                 "the signing date", "HR lead and General Counsel to plan staff information", "Local counsel in ",
                 "Deal team to confirm where the buyer's group sells", "Deal team to confirm whether a US person",
                 "Deal team to send the seller the "
                 "deal-stopping questions")
THE = ("United Kingdom", "Netherlands", "United States", "Philippines", "United Arab Emirates", "Czech Republic",
       "Democratic Republic of the Congo", "Gambia", "Bahamas")


def _copy(r: dict) -> dict:
    out = {k: r[k] for k in ("id",) + LEGAL_FIELDS}
    out["phases"] = [dict(p) for p in r["phases"]]
    out["sources"] = list(r["sources"])
    return out


def _list(items) -> str:
    items = list(items)
    return items[0] if len(items) == 1 else ", ".join(items[:-1]) + " and " + items[-1]


def named(c: str) -> str:
    """"the United Kingdom", "the Netherlands": a country as a sentence names it."""
    return ("the " + c) if c in THE else c


def foreign_only(r: dict, buyer) -> bool:
    """True where the rule's own trigger reaches only a foreign buyer and the buyer is from the same place."""
    places, _ = FOREIGN_ONLY.get(r.get("id"), ((), ""))
    return bool(buyer) and buyer in places


def select(parties: dict) -> tuple:
    """([(regime id, why, group companies)], not covered countries, target countries) from the deal team's
    settings: every rule of each country a group company is in, the buyer's own merger control, the EU rules for a
    deal touching an EU member state, and the regional rules for a group company in a member state."""
    parties = parties if isinstance(parties, dict) else {}
    entities = [e for e in parties.get("entities") or [] if isinstance(e, dict) and isinstance(e.get("name"), str)
                and country(e.get("country")) == e.get("country")]
    seller, buyer = country(parties.get("seller")), country(parties.get("buyer"))
    where = {}
    for e in entities:
        where.setdefault(e["country"], []).append(e["name"])
    if seller and seller not in where:
        where[seller] = []
    picked, uncovered = [], []

    def add(rid, why, names=()):
        if rid not in [p[0] for p in picked]:
            picked.append((rid, why, list(names)))
    for c, names in where.items():
        rules = [r for r in REGIMES if r["country"] == c and r["id"] != "US-OUTBOUND"]  # the buyer's rule: below
        if not rules:
            uncovered.append(c)
        who = (_list(names) + (" is" if len(names) == 1 else " are")) if names else "The seller is"
        for r in rules:
            why = f"{who} in {named(c)}"
            if foreign_only(r, buyer):
                why += (f"; the buyer is in {named(buyer)} too, so this applies only if the buyer counts as "
                        f"{FOREIGN_ONLY[r['id']][1]}, which a person checks")
            add(r["id"], why, names)
    if buyer and buyer not in where:
        rules = [r for r in REGIMES if r["country"] == buyer and r["kind"] == MERGER]
        if not rules:
            uncovered.append(buyer)
        for r in rules:
            add(r["id"], f"The buyer is in {named(buyer)}: listed in case the target also sells there, which a person checks")
    held = [c for c in where if c in OUTBOUND]
    if buyer == "United States" and held:
        add("US-OUTBOUND", f"The buyer is in the United States and {_list(held)} "
            f"{'is a country' if len(held) == 1 else 'are places'} the outbound rule covers: a person checks the "
            "group company's work", [n for c in held for n in where[c]])
    eu = [c for c in list(where) + ([buyer] if buyer else []) if c in EU_MEMBERS]
    if eu:
        for rid in ("EU-EUMR", "EU-FSR", "EU-FDI", "EU-EWC"):
            add(rid, f"{_list(dict.fromkeys(eu))} {'is an EU member state' if len(set(eu)) == 1 else 'are EU member states'}")
    for rid, members in REGIONAL.items():
        inside = [c for c in where if c in members]
        if inside:
            add(rid, f"{_list(inside)} {'is a member' if len(inside) == 1 else 'are members'}",
                [n for c in inside for n in where[c]])
    return picked, list(dict.fromkeys(uncovered)), list(where)


def _sentences(text: str) -> list:
    return [re.sub(r"\s+", " ", _HYPHENS.sub("-", clean_text(s.strip())[0])) for s in _SENTENCE.split(text)
            if s.strip()]


def _scan(texts) -> tuple:
    """({sector: [documents]}, {body: {"documents": [...], "maybe_not": [...]}}, departments read)."""
    sectors, bodies, read = {}, {}, set()
    for dept, documents in (texts.items() if isinstance(texts, dict) else []):
        area = area_of(dept)
        if area is None or not isinstance(documents, dict) or hr_words(area):
            continue
        read.add(area)
        for name, text in sorted(documents.items(), key=lambda kv: str(kv[0])):
            if not isinstance(text, str) or not isinstance(name, str) or hr_path(name):
                continue
            name = label(area, name)
            for s in _sentences(text):
                for sector, pat in _SECTORS.items():
                    if pat.search(s) and name not in sectors.setdefault(sector, []):
                        sectors[sector].append(name)
                for body, pat in _STAFF.items():
                    m = pat.search(s)
                    if not m:
                        continue
                    row = bodies.setdefault(body, {"documents": [], "maybe_not": []})
                    if name not in row["documents"]:
                        row["documents"].append(name)
                    if NEGATIVE.search(s[max(0, m.start() - NEGATIVE_REACH):m.start()]) and name not in row["maybe_not"]:
                        row["maybe_not"].append(name)
    return sectors, bodies, read


def _questions(sectors, bodies) -> list:
    out = ["What was each group company's turnover, and the value of its assets, in its own country in the last "
           "financial year, and the group's turnover by country? Merger control thresholds turn on these figures."]
    if sectors:
        for r in sectors:
            out.append(f"The data room names {r['sector']} work ({_list(r['documents'])}). Which group companies "
                       "carry it on, in which countries, and for which customers (government, defence or critical "
                       "infrastructure)?")
    else:
        out.append("Does any group company carry on activities that investment screening laws treat as sensitive "
                   "(defence, dual-use goods, artificial intelligence, cryptography, semiconductors, energy, civil "
                   "nuclear, communications, data infrastructure, transport, health, water, food, media, quantum, "
                   "satellites and space, robotics, synthetic biology, advanced materials, computing hardware, critical "
                   "minerals or financial infrastructure), or supply a government or the emergency services? This "
                   "check's word list found none "
                   "in the data room, and other wording can be missed.")
    if bodies:
        names = _list([r["body"] for r in bodies])
        docs = _list(dict.fromkeys(d for r in bodies for d in r["documents"]))
        out.append(f"The data room names these staff bodies: {names} ({docs}). Which works councils, trade unions or employee "
                   "representatives must be informed or consulted before signing, and what do the agreements "
                   "require?")
    else:
        out.append("Which group companies have a works council, a recognised trade union, a collective agreement or a "
                   "European Works Council? Please list them by country. This check's word list found none in the data "
                   "room, and other wording can be missed.")
    return out


def _china_without_us_buyer(targets, buyer) -> list:
    """The deal's countries the US outbound rule covers, where the buyer is not (or not known to be) in the US."""
    return [c for c in targets or [] if c in OUTBOUND] if buyer != "United States" else []


def _steps(regimes, uncovered, parties_given, problems=(), outbound_ask=()) -> list:
    out = []
    if problems:
        out.append(f"Deal team to fix the deal parties file: {len(problems)} setting(s) could not be read (in the "
                   "notes), so a group company or party left out has no rules listed here")
    if not parties_given:
        out.append("Deal team to set where the seller's group companies and the buyer are (the deal parties file): "
                   + ("until both are set, some rules may be missing" if regimes
                      else "without them no country's rules can be listed"))
    if regimes:
        out.append(f"General Counsel to decide, country by country, which of the {len(regimes)} "
                   f"rule{'s' if len(regimes) != 1 else ''} listed appl{'ies' if len(regimes) == 1 else 'y'} to "
                   "this deal: the code lists triggers and waiting periods, and never decides that a filing applies "
                   "or not")
    held = [r for r in regimes if r["suspensory"] is True and r["standing"] == MANDATORY]
    if held:
        out.append(f"General Counsel and the deal team to make each approval that applies, among the {len(held)} "
                   f"rule{'s' if len(held) != 1 else ''} listed that hold{'s' if len(held) == 1 else ''} completion "
                   "until clearance, a condition of completion, with a long-stop date that leaves room for its "
                   "waiting period")
    if any(r["id"] == "IE-CCPC" for r in regimes):
        out.append("General Counsel to check which Irish merger thresholds apply on the signing date: the higher ones "
                   "lapsed on 30 Sep 2026 and the Department intends to bring them back in early January 2027")
    pending = [r["name"] for r in regimes if r["standing"] == NOT_IN_FORCE]
    if pending:
        out.append(f"General Counsel to check, on the signing date, the laws listed as not yet in force: "
                   f"{_list(pending)}")
    staff = list(dict.fromkeys(named(r["country"]) for r in regimes
                               if r["kind"] == STAFF and r["standing"] == MANDATORY))
    if staff:
        out.append(f"HR lead and General Counsel to plan staff information and consultation in {_list(staff)}, timed "
                   "by each country's rule (in the notes), before the decision that triggers it is final")
    if uncovered:
        out.append(f"Local counsel in {_list([named(c) for c in uncovered])} to check investment screening, merger control and staff "
                   "consultation: this check holds no rule book for them yet")
    if outbound_ask:
        out.append(f"Deal team to confirm whether a US person controls the buyer or takes part in the deal: the US "
                   f"outbound rule (31 CFR Part 850) can then reach a group company in {_list(outbound_ask)}")
    if regimes:
        out.append("Deal team to confirm where the buyer's group sells and whether a state owns or controls it: merger "
                   "control can apply wherever both sides sell, and some screening rules turn on who the buyer is")
    return out


def _timeline(regimes) -> list:
    return [{"id": r["id"], "country": r["country"], "kind": r["kind"], "name": r["name"],
             "suspensory": r["suspensory"], "standing": r["standing"], "phases": [dict(p) for p in r["phases"]]}
            for r in regimes if r["phases"] and r["standing"] in (MANDATORY, VOLUNTARY)]


def _coverage(n_rules: int, n_places: int) -> str:
    return (f"{n_rules} rules listed for {n_places} country or countries where the seller's group companies are, the "
            "buyer's country, and the EU and regional regimes they belong to; rule books held for "
            f"{len(COVERED)} countries, the EU, COMESA, the East African Community and ECOWAS, read on {READ}. Merger "
            "control can also apply wherever the buyer or the target sells: a person checks the other countries")


def build(texts: dict, parties: dict | None = None, today=None, problems=()) -> dict:
    """texts: {department: {document: text}} as the shield passed them to the agents; parties and problems: from
    deal_map.load_parties (the deal team's settings, and what in them could not be read). Returns the record for
    the pack."""
    day = today or datetime.date.today()
    problems = [p for p in (problems or []) if isinstance(p, str) and p.strip()]
    parties = parties if isinstance(parties, dict) else {}
    picked, uncovered, targets = select(parties)
    regimes = [dict(_copy(REGIME_BY_ID[rid]), why=why, group_companies=names) for rid, why, names in picked]
    sectors, bodies, read = _scan(texts)
    sector_rows = [{"sector": k, "documents": sectors[k]} for k in SECTORS if k in sectors]
    body_rows = [{"body": k, "documents": v["documents"], "maybe_not": v["maybe_not"]} for k, v in bodies.items()]
    given = bool(targets) and bool(country(parties.get("seller"))) and bool(country(parties.get("buyer")))
    return {"checked": True, "run_date": day.isoformat(), "read": READ,
            "parties": {"seller": country(parties.get("seller")) or "not given",
                        "buyer": country(parties.get("buyer")) or "not given"},
            "entities": [{"name": e["name"], "country": e["country"]} for e in parties.get("entities") or []
                         if isinstance(e, dict) and isinstance(e.get("name"), str)
                         and country(e.get("country")) == e.get("country")],
            "target_countries": targets, "parties_given": given, "settings_problems": problems,
            "regimes": regimes, "sectors": sector_rows,
            "staff_bodies": body_rows, "not_covered": uncovered, "areas_read": sorted(read),
            "questions": _questions(sector_rows, body_rows), "steps": _steps(regimes, uncovered, given, problems,
                                                                                 _china_without_us_buyer(targets, country(parties.get("buyer")))),
            "timeline": _timeline(regimes),
            "coverage": _coverage(len(regimes), len(targets))}


def tampered(rec) -> list:
    """What no longer matches in a stored record: a part added or missing, a date before the rule book, a rule
    hand-edited away from the rule book, a rule added or taken away, or questions, steps or the timeline that its own
    parts no longer give. An edit that rewrites the data room rows and the questions together cannot be seen here
    (the record holds no text): the pack also checks the group companies against the deal map, and a rerun is the
    proof."""
    out = []
    if not isinstance(rec, dict) or not isinstance(rec.get("regimes"), list):
        return ["the record is not a filings record"]
    if set(rec) != set(RECORD_KEYS):
        out.append("the record has parts added or missing")
    shapes = [(rec.get("regimes"), {"id", "why", "group_companies"} | set(LEGAL_FIELDS)),
              (rec.get("sectors"), {"sector", "documents"}),
              (rec.get("staff_bodies"), {"body", "documents", "maybe_not"}),
              (rec.get("entities"), {"name", "country"}), ([rec.get("parties")], {"seller", "buyer"})]
    if any(not isinstance(rows, list) or any(not isinstance(x, dict) or set(x) != keys for x in rows)
           for rows, keys in shapes):
        out.append("a rule, row or party has parts added or missing")
    areas = rec.get("areas_read")
    if not isinstance(areas, list) or not all(isinstance(a, str) and a in AREAS for a in areas) \
            or areas != sorted(set(areas)):
        out.append("the areas read are damaged")
    else:
        docs = [d for rows in (rec.get("sectors"), rec.get("staff_bodies")) if isinstance(rows, list)
                for r in rows if isinstance(r, dict) for d in (r.get("documents") or []) if isinstance(d, str)]
        if not all(re.fullmatch(r"(?:" + "|".join(map(re.escape, areas)) + r") document [0-9a-f]{8}", d)
                   for d in docs) if areas else docs:
            out.append("a document is listed outside the areas read")
    try:
        if datetime.date.fromisoformat(rec.get("run_date")) < READ_DATE:
            out.append("the record is dated before the rule book was read")
    except (TypeError, ValueError):
        out.append("the record's run date is damaged")
    regs = rec["regimes"]
    for r in regs:
        book = REGIME_BY_ID.get(r.get("id")) if isinstance(r, dict) else None
        if book is None:
            out.append("a rule that is not in the rule book")
            continue
        shown = {k: r.get(k) for k in LEGAL_FIELDS}
        if shown != {k: v for k, v in _copy(book).items() if k != "id"}:
            out.append(f"{r['id']} no longer matches the rule book")
    p = rec.get("parties") if isinstance(rec.get("parties"), dict) else {}
    ents = rec.get("entities") if isinstance(rec.get("entities"), list) else []
    picked, uncovered, targets = select({"seller": p.get("seller"), "buyer": p.get("buyer"), "entities": ents})
    if [(x[0], x[1], x[2]) for x in picked] != [(r.get("id"), r.get("why"), r.get("group_companies"))
                                                for r in regs if isinstance(r, dict)]:
        out.append("the rules listed no longer match the deal's countries")
    if rec.get("not_covered") != uncovered or rec.get("target_countries") != targets:
        out.append("the countries no longer match the deal's settings")
    if rec.get("coverage") != _coverage(len(regs), len(targets)) or rec.get("read") != READ:
        out.append("the coverage line or the reading date no longer matches the record")
    sectors = rec.get("sectors") if isinstance(rec.get("sectors"), list) else []
    bodies = rec.get("staff_bodies") if isinstance(rec.get("staff_bodies"), list) else []
    try:
        if rec.get("questions") != _questions(sectors, bodies):
            out.append("the questions no longer match the record")
        good = [r for r in regs if isinstance(r, dict) and r.get("id") in REGIME_BY_ID]
        probs = rec.get("settings_problems")
        if not isinstance(probs, list) or not all(isinstance(x, str) for x in probs):
            out.append("the settings problems are damaged")
            probs = []
        given = bool(targets) and p.get("seller") not in (None, "not given") and p.get("buyer") not in (None, "not given")
        if rec.get("parties_given") is not given:
            out.append("whether the deal parties were given no longer matches the record")
        if rec.get("steps") != _steps(good, uncovered, rec.get("parties_given") is True, probs,
                                      _china_without_us_buyer(targets, p.get("buyer"))):
            out.append("the steps no longer match the record")
        if rec.get("timeline") != _timeline(good):
            out.append("the timeline no longer matches the rules listed")
    except (KeyError, TypeError, AttributeError):
        out.append("a part of the record is damaged")
    return out
