"""Sector packs: the regulators that must approve, or be told about, a change of owner in the target's sectors.

Code, not AI. The deal team names the target's sectors in its own settings file ("sectors:"), never read from the
seller's data room, so a seller cannot talk a sector, or its regulator, out of the deal. For each sector the UK book
says which regulator acts, when, under which law, with its sources:
  - BEFORE: the regulator's approval is needed before the change of owner (or before the new owner carries on the
    activity). On the map, the country's "what can stop the deal" cell turns red;
  - AFTER: a notice or application after the change, by a deadline (the licence can be lost if it is missed);
  - NOTICE: a notice to the regulator, which may review the change or ask for a licence to be re-approved.
A notice never turns a cell green. A sector with no UK change-of-owner approval held here says so, and a person
checks the company's licences. Countries other than the UK have no sector book yet: local counsel checks their sector
regulators. Whether the target actually holds the licence, and whether the deal changes its owner or the licence
holder, is for a person. Not legal advice.

UK book read on 11 Dec 2026, each entry from the sources listed beside it.
"""
from pathlib import Path

import yaml

READ = "11 Dec 2026"
BEFORE, AFTER, NOTICE = "approval before", "after, by a deadline", "notice"
WHEN = (BEFORE, AFTER, NOTICE)
NO_SECTORS = ("Deal team to name the target's sectors in the deal settings (sectors:), so the sector regulators that "
              "must approve or be told about a change of owner are listed")

SECTORS = (
    ("legal", "Legal services"), ("ecommerce", "E-commerce and consumer"), ("pharma", "Pharma and life sciences"),
    ("real_estate", "Real estate"), ("financial", "Financial services and insurance"),
    ("media_telecoms", "Media and telecoms"), ("healthcare", "Healthcare and care"), ("energy", "Energy and utilities"),
    ("defence", "Defence and aerospace"), ("tech_data", "Tech and data centres"), ("gambling", "Gambling and gaming"),
    ("transport", "Transport and aviation"), ("education", "Education"), ("mining", "Mining and critical minerals"),
    ("food", "Food and agriculture"),
)
SECTOR_IDS = tuple(s for s, _ in SECTORS)
NSI = ("no UK sector approval held here; the National Security and Investment Act is already in the deal-stopping "
       "checks")
NONE_HELD = "no UK sector approval for a change of owner held here: a person checks the company's licences"


def _rule(regulator, when, short, what, law, sources):
    return {"regulator": regulator, "when": when, "short": short, "what": what, "law": law, "sources": tuple(sources)}


UK = {
    "financial": [_rule(
        "the FCA (or the PRA for a bank or insurer it regulates)", BEFORE,
        "FCA or PRA approval before completion, up to 60 working days from a complete notice plus any interruption",
        "anyone acquiring or increasing control of an authorised firm gives notice and gets approval first; the "
        "regulator has up to 60 working days from a complete notice, plus any interruption period while it asks for "
        "more information, and acquiring control without approval is a criminal offence",
        "Financial Services and Markets Act 2000, sections 178 and 191F",
        ("https://www.fca.org.uk/firms/change-control",
         "https://www.bankofengland.co.uk/prudential-regulation/authorisations/change-in-control"))],
    "legal": [_rule(
        "the SRA", BEFORE,
        "SRA approval of every owner of 10% or more before the interest is acquired",
        "every owner of an SRA-regulated firm (a holder of 10% or more, directly or through a parent) is approved before "
        "the interest is acquired; for a licensed body, a non-authorised owner who does not notify the SRA may commit "
        "an offence",
        "Legal Services Act 2007, Schedule 13; SRA Authorisation of Firms Rules",
        ("https://www.sra.org.uk/solicitors/guidance/authorisation-approval-role-holders/",
         "https://www.sra.org.uk/solicitors/guidance/interest-licensed-body-require-approval"))],
    "education": [_rule(
        "the Department for Education", BEFORE,
        "Department for Education approval of a new school proprietor first, up to six months",
        "an independent school needs the Secretary of State's prior approval for a change of proprietor, applied for "
        "by the proposed proprietor; allow up to six months, and an unapproved change can lead to deregistration",
        "Education Act 2002, section 162",
        ("https://www.gov.uk/guidance/independent-schools-making-a-material-change",
         "https://assets.publishing.service.gov.uk/media/684aa630a3c112ee2996ff1d/Independent_schools_applying_for_approval_to_make_a_material_change.pdf"))],
    "healthcare": [_rule(
        "CQC", BEFORE,
        "where a care service moves to a new provider, CQC registers the new provider before it takes over",
        "where a service moves to a new provider, the incoming provider applies to register for the regulated "
        "activities through CQC's sale and transfer process; where the registered company stays the same (a share "
        "sale), a person checks what CQC must be told",
        "CQC sale and transfer process",
        ("https://www.cqc.org.uk/guidance-regulation/registration/sale-and-transfer/buy-sell-and-transfer-registered-service",))],
    "gambling": [_rule(
        "the Gambling Commission", AFTER,
        "Gambling Commission: notice within 5 working days, application within 5 weeks",
        "a change of corporate control (a new holder of 10% or more) is reported as a key event within 5 working days, "
        "and an application for the licence to continue is made within 5 weeks, or the licence is revoked",
        "Gambling Act 2005, section 102",
        ("https://www.gamblingcommission.gov.uk/licensees-and-businesses/guide/change-of-corporate-control",
         "https://www.legislation.gov.uk/ukpga/2005/19/section/102"))],
    "transport": [_rule(
        "the CAA", NOTICE,
        "CAA notice before a merger and within 14 days of a 10% change; the licence may need re-approval",
        "an airline with an operating licence tells the CAA in advance of an intended merger or acquisition, and within "
        "14 days of any change in a shareholding of 10% or more; the CAA decides whether the licence is resubmitted "
        "for approval, and UK ownership and control must be kept",
        "Regulation (EC) 1008/2008 as it applies in the UK, article 8",
        ("https://www.legislation.gov.uk/eur/2008/1008/chapter/II/data.html",
         "https://caa.co.uk/commercial-industry/airlines/licensing/licence-types/operating-licences"))],
    "media_telecoms": [_rule(
        "Ofcom", NOTICE,
        "Ofcom advance notice and review of a Channel 3 change of control",
        "a Channel 3 licence holder gives Ofcom advance notice of proposals that may change its control, and Ofcom "
        "reviews the change and may vary the licence",
        "Communications Act 2003, sections 351 and 352",
        ("https://www.legislation.gov.uk/ukpga/2003/21/section/351",
         "https://www.legislation.gov.uk/ukpga/2003/21/section/352/data.pdf"))],
    "pharma": [_rule(
        "the MHRA", BEFORE,
        "where a product licence moves to a new owner, the MHRA grants a change of ownership first",
        "where a marketing authorisation (product licence) moves to a new owner, a change of ownership application is "
        "made and granted, which can take up to 42 days to process",
        "MHRA change of ownership process",
        ("https://www.gov.uk/guidance/medicines-marketing-authorisation-transfer-ownership",))],
    "energy": [_rule(
        "Ofgem", BEFORE,
        "an energy supplier tells Ofgem ahead (at least 40 working days for a trade sale) and signs no binding "
        "agreement until Ofgem's assessment is complete",
        "a gas or electricity supplier notifies Ofgem at least 40 working days before a trade sale or purchase, and "
        "as far ahead as possible of a relevant merger or a change in the persons with significant control over it, "
        "and does not enter a binding agreement for it until Ofgem says its assessment is complete",
        "Standard licence condition 19AA of the supply licences; Ofgem guidance on significant commercial developments",
        ("https://www.ofgem.gov.uk/sites/default/files/2022-02/Significant%20commercial%20developments%20and%20senior%20personnel%20changes%20guidance.pdf",
         "https://www.ofgem.gov.uk/sites/default/files/2022-02/For%20Decision%20-%20Elec%20SLC%20modifications.pdf"))],
    "defence": [], "tech_data": [], "mining": [],
    "ecommerce": [], "real_estate": [], "food": [],
}
NSI_SECTORS = ("defence", "tech_data", "mining")
BOOKS = {"United Kingdom": UK}


def load_sectors(path) -> tuple:
    """(the sectors the deal team named, problems). Only the deal team's settings are read; an unknown sector is a
    problem for a person, never guessed."""
    p = Path(path) if path else None
    if p is None or not p.is_file():
        return [], []
    try:
        raw = yaml.safe_load(p.read_text(encoding="utf-8"))
    except (OSError, ValueError, yaml.YAMLError):
        return [], ["the deal settings could not be read for sectors: none is applied"]
    listed = raw.get("sectors") if isinstance(raw, dict) else None
    if listed is None:
        return [], []
    if not isinstance(listed, list):
        return [], ["the deal settings list sectors in a form the platform cannot read: none is applied"]
    out, problems = [], []
    for s in listed:
        if isinstance(s, str) and s.strip() in SECTOR_IDS and s.strip() not in out:
            out.append(s.strip())
        else:
            problems.append(f"the deal settings name a sector the platform does not know ({str(s)[:40]}): a person "
                            f"checks it (known: {', '.join(SECTOR_IDS)})")
    return out, problems


def valid(sectors) -> bool:
    return isinstance(sectors, list) and all(s in SECTOR_IDS for s in sectors) and len(set(sectors)) == len(sectors)


def steps(sectors) -> list:
    return [] if sectors else [NO_SECTORS]


def overlay(cell: dict, country: str, sectors, has_staff: bool) -> dict:
    """The "what can stop the deal" cell with the sector regulators added. A country with none of the group there is
    left alone; a country with no sector book goes to local counsel for its sector regulators."""
    if not sectors or not has_staff:
        return cell
    names = ", ".join(dict(SECTORS)[s].lower() for s in sectors)
    book = BOOKS.get(country)
    if book is None:
        return dict(cell, words=f"{cell['words']}. Sector regulators ({names}): no sector book here yet, local counsel "
                                "checks who must approve or be told about the change of owner")
    parts, before = [], 0
    for s in sectors:
        rules = book.get(s, [])
        if not rules:
            parts.append(f"{dict(SECTORS)[s]}: {NSI if s in NSI_SECTORS else NONE_HELD}")
        for r in rules:
            before += r["when"] == BEFORE
            parts.append(f"{dict(SECTORS)[s]}: {r['short']} ({r['law']})")
    out = dict(cell, words=f"{cell['words']}. Sector regulators, where the target holds the licence: " + "; ".join(parts))
    if before:
        out["words"] += (f". Where the target holds the licence and the deal changes its owner, {before} sector "
                         f"regulator approval{'s are' if before != 1 else ' is'} needed before completion: a person "
                         "confirms")
        if cell["colour"] != "red":
            out.update(colour="red", status="can hold completion")
    return out
