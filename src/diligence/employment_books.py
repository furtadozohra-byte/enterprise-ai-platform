"""The employment and pensions layer of the deal map.

Code, not AI. Staff rules (who must be told or consulted about the deal, where triggered) are not kept here: the layer
reads the ones the deal-stopping record already lists for each country (filings.py), so the two layers can never
disagree. This file adds the pension powers that can reach the parties to a deal, country by country, and builds the
cell:
  - red: at least one staff rule applies where triggered. General Counsel decides which apply;
  - amber: only "no general rule" is listed (a person checks contracts and collective agreements), or the platform
    holds no rule book for the country (local counsel checks);
  - hub: none of the group's staff are there (the buyer's or the data room's country).
Never green. Not legal advice.

Pension powers read on 11 Dec 2026, each from the sources listed.
"""
READ = "11 Dec 2026"

PENSIONS = {
    "United Kingdom": {
        "words": "the Pensions Regulator can issue a contribution notice (a cash payment into the scheme) or a financial "
                 "support direction to parties to a deal that weakens a defined benefit scheme; clearance gives "
                 "assurance against both, and the Pension Schemes Act 2021 added criminal offences",
        "sources": ("https://www.thepensionsregulator.gov.uk/en/document-library/scheme-management-detailed-guidance/funding-and-investment-detailed-guidance/corporate-transactions",
                    "https://www.whitecase.com/publications/insight/uk-pensions-regulators-new-criminal-powers-are-wake-call-companies-planning"),
        "read": READ},
    "United States": {
        "words": "under ERISA, defined benefit and multiemployer plan liabilities are joint and several across the "
                 "employer's controlled group, and a buyer of the shares takes on the target's history; buyers of assets have been held liable "
                 "as successors for multiemployer withdrawal liability",
        "sources": ("https://legalsolutions.thomsonreuters.com/news-views/corporate-counsel/top-10-retirement-plan-issues-in-mergers-and-acquisitions",
                    "https://www.morganlewis.com/pubs/2015/09/asset-purchasers-may-be-found-liable-as-successors"),
        "read": READ},
}
NO_PENSIONS_BOOK = "no pensions book here: a person checks occupational pension promises"


def cell(country: str, staff_rules: list, roles: list, not_covered, mandatory: str) -> dict:
    """staff_rules: the staff-consultation rules the deal-stopping record lists for this country (its own, and the EU's
    and regional ones it belongs to). roles: the country's roles in the deal."""
    if country in not_covered:
        return {"colour": "amber", "status": "no rule book",
                "words": "No staff or pensions rule book here yet: local counsel checks who must be told or consulted, "
                         "and any pension promises"}
    if not any(r.startswith("group company") or r == "seller" for r in roles):
        return {"colour": "hub", "status": "no group staff",
                "words": "None of the group's staff are here: it is the "
                         + " and ".join(r for r in roles if not r.startswith("group"))}
    p = PENSIONS.get(country)
    pensions = f"Pensions: {p['words'] if p else NO_PENSIONS_BOOK}."
    must = [r for r in staff_rules if r["standing"] == mandatory]
    if must:
        n = len(must)
        return {"colour": "red", "status": "staff rules apply where triggered",
                "words": f"{n} staff rule{'s' if n != 1 else ''} listed: where triggered, staff, their representatives "
                         f"or a public body must be told or consulted. General Counsel decides which apply. {pensions}"}
    return {"colour": "amber", "status": "no general duty listed",
            "words": "No general duty to tell or consult staff about the deal is listed: a person checks contracts and "
                     f"collective agreements. {pensions}"}
