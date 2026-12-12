"""The layered deal map: one map for whatever deal the deal team loads (any seller and buyer, UK, EU or US), with
layers a person switches between.

Code, not AI. Every country in the deal (each group company's country, the seller's, the buyer's and the data room
provider's) gets one cell per layer:
  - "data": where personal data flows, from the deal map (deal_map.py). A country's colour is the worst route out of
    it (to the buyer's reviewers, the data room, the HR clean team, or wherever the documents say), so one red route
    is never hidden behind green ones. A country that only receives data is shown as a hub;
  - "stoppers": what can stop the deal, from the deal-stopping checks (filings.py). Red where a rule listed for that
    country can hold completion until clearance; amber where rules are listed but none holds completion by itself,
    or where the platform holds no rule book and local counsel checks. Never green: the code lists rules, General
    Counsel decides which apply;
  - "ai": what AI law binds there now, from the AI-law rule books (ai_books.py). Red where binding AI rules are in
    force; amber where there are none yet (guidance, a promotion law or a bill, each with what a person checks) or
    where the platform holds no book and local counsel checks. Never green;
  - "tech": whether a binding rule keeps some data in the country (which can stop the buyer moving systems after
    completion) and the cyber reporting duties, from the tech and cyber law rule books (tech_books.py). Red where a
    binding rule keeps some data in the country; amber where none does or no book is held. Never green;
  - "employment": the staff rules the deal-stopping record lists for the country (so the two layers never disagree)
    and the pension powers that can reach a deal (employment_books.py). Red where a staff rule applies where
    triggered; amber where only "no general rule" is listed or no book is held; hub where none of the group's staff
    are. Never green;
  - "sanctions": the FATF's lists and the 2025 Corruption Perceptions Index (crime_books.py). Red where the FATF lists
    the country or its score is below 50; amber otherwise. Never green: a person screens every party.
Every layer is built now; a layer added later starts grey, "not yet checked", never clean.
The record is checked again from its own settings, so a hand edit (a softer colour, a country dropped, a layer
marked clean) is damage, never clean. A checklist for the people advising on the deal, not legal advice.
"""
import datetime

from src.diligence import ai_books as ab
from src.diligence import crime_books as cb
from src.diligence import deal_map as dm
from src.diligence import employment_books as eb
from src.diligence import filings as fl
from src.diligence import sector_packs as sp
from src.diligence import tech_books as tb

BUILT_LAYER, NOT_BUILT = "built", "not yet built"
NOT_CHECKED = "Not yet checked: this layer is not built yet"
# (id, name, built, where it comes from)
LAYERS = (
    ("data", "Where personal data flows", True, "the deal map (deal_map.py): each route out of a country and its rule"),
    ("stoppers", "What can stop the deal", True, "the deal-stopping checks (filings.py): investment screening, merger "
                                                 "control and staff rules; and the sector packs (sector_packs.py)"),
    ("ai", "AI law", True, "the AI-law rule books (ai_books.py): binding AI rules in force, read 11 Dec 2026"),
    ("tech", "Tech and cyber law", True, "the tech and cyber law rule books (tech_books.py): data that must stay in the "
                                         "country, and cyber reporting duties, read 11 Dec 2026"),
    ("employment", "Employment and pensions", True, "the staff rules the deal-stopping checks list (filings.py) and the "
                                                    "pension powers that reach a deal (employment_books.py)"),
    ("sanctions", "Sanctions and anti-bribery", True, "the FATF's lists (30 October 2026) and Transparency International's "
                                                      "2025 Corruption Perceptions Index (crime_books.py)"),
)
LAYER_IDS = tuple(x[0] for x in LAYERS)
COLOURS = ("red", "amber", "green", "hub", "grey")
DATA_COLOUR = {dm.NEEDS_SAFEGUARD: "red", dm.ADEQUATE_IF: "amber", dm.UNKNOWN: "amber", dm.ALLOWED: "amber",
               dm.OUTSIDE: "amber", dm.ADEQUATE: "green", dm.INSIDE: "green"}
_RANK = {s: i for i, s in enumerate(dm.STATUSES)}  # the deal map's own order: worst first
RECORD_KEYS = ("checked", "run_date", "parties", "entities", "problems", "layers", "countries", "records", "books",
               "sectors", "sector_steps")
REGIONAL_NAMES = {"COMESA": "COMESA", "EAC": "East African Community", "ECOWAS": "ECOWAS"}


def _places(parties: dict, entities: list) -> list:
    """Every country in the deal, in the settings' own order: group companies first, then the seller, the buyer and
    the data room provider."""
    out = [e["country"] for e in entities] + [parties.get(k) for k in ("seller", "buyer", "data_room")]
    return list(dict.fromkeys(c for c in out if c))


def _roles(c: str, parties: dict, entities: list) -> list:
    roles = [f"group company: {e['name']}" for e in entities if e["country"] == c]
    if parties.get("seller") == c and not roles:
        roles.append("seller")
    roles += [w for k, w in (("buyer", "buyer"), ("data_room", "data room provider")) if parties.get(k) == c]
    return roles


def _data(c: str, routes: list, roles: list) -> dict:
    mine = [r for r in routes if r["from"] == c]
    if not mine:
        return {"colour": "hub", "status": "receives only",
                "words": "Receives data only: " + " and ".join(r for r in roles if not r.startswith("group"))}
    worst = min(mine, key=lambda r: _RANK[r["status"]])
    return {"colour": DATA_COLOUR[worst["status"]], "status": worst["status"],
            "words": f"{len(mine)} route{'s' if len(mine) != 1 else ''} out; the worst: {worst['short']}"}


def _rules_for(c: str, regimes: list) -> list:
    """The rules listed for one country: its own, and the EU and regional rules of the groups it belongs to."""
    out = [r for r in regimes if r["country"] == c]
    if c in fl.EU_MEMBERS:
        out += [r for r in regimes if r["country"] == "European Union"]
    for rid, members in fl.REGIONAL.items():
        if c in members:
            out += [r for r in regimes if r["country"] == REGIONAL_NAMES[rid]]
    return out


def _stoppers(c: str, rec: dict, roles: list) -> dict:
    if c in rec["not_covered"]:
        return {"colour": "amber", "status": "no rule book",
                "words": "No rule book here yet: local counsel checks screening, merger control and staff rules"}
    rules = _rules_for(c, rec["regimes"])
    if not rules:
        return {"colour": "hub", "status": "not a party",
                "words": "No deal-stopping rule is listed for it: it is the "
                         + " and ".join(r for r in roles if not r.startswith("group"))}
    # a rule that reaches only a foreign buyer still counts with a buyer from the same country: whether the buyer
    # counts as foreign (such as through who controls it) is for a person, never decided here
    holds = [r for r in rules if r["standing"] == fl.MANDATORY and r["suspensory"] is True]
    if holds:
        return {"colour": "red", "status": "can hold completion",
                "words": f"{len(holds)} of {len(rules)} rule{'s' if len(rules) != 1 else ''} listed, where "
                         f"{'it applies, holds' if len(holds) == 1 else 'they apply, hold'} completion until clearance: "
                         "General Counsel decides which apply"}
    return {"colour": "amber", "status": "listed",
            "words": f"{len(rules)} rule{'s' if len(rules) != 1 else ''} listed, none of which holds completion by "
                     "itself: General Counsel decides which apply"}


def from_records(dmap: dict, stops: dict) -> dict:
    """The layers from a deal map record and a deal-stopping record built from the same settings (as the workflow
    builds them, so routes found in the data room text are on the map too)."""
    entities = [dict(e) for e in dmap["entities"]]
    p = {k: (None if dmap["parties"].get(k) in (None, "not given") else dmap["parties"][k])
         for k in ("seller", "buyer", "data_room")}
    stop_rec = {"parties": p, "not_covered": stops["not_covered"], "regimes": stops["regimes"]}
    # the target's sectors travel in the deal map record's own settings, so the record they came from seals them
    sectors = dmap["parties"].get("sectors")
    sectors = sectors if isinstance(sectors, list) else []
    countries = []
    for c in _places(p, entities):
        roles = _roles(c, p, entities)
        has_staff = any(r.startswith("group company") or r == "seller" for r in roles)
        cells = {"data": _data(c, dmap["routes"], roles),
                 "stoppers": sp.overlay(_stoppers(c, stop_rec, roles), c, sectors, has_staff),
                 "ai": ab.cell(c, fl.EU_MEMBERS), "tech": tb.cell(c, fl.EU_MEMBERS),
                 "employment": eb.cell(c, [r for r in _rules_for(c, stop_rec["regimes"]) if r["kind"] == fl.STAFF],
                                       roles, stop_rec["not_covered"], fl.MANDATORY),
                 "sanctions": cb.cell(c)}
        for lid, _, built, _ in LAYERS:
            if not built:
                cells[lid] = {"colour": "grey", "status": NOT_BUILT, "words": NOT_CHECKED}
        countries.append({"country": c, "roles": roles, "layers": {lid: cells[lid] for lid in LAYER_IDS}})
    return {"checked": True, "run_date": stops["run_date"],
            "parties": {k: v or "not given" for k, v in p.items()},
            "entities": entities, "problems": list(dmap["problems"]),
            "layers": [{"id": lid, "name": name, "built": built, "status": BUILT_LAYER if built else NOT_BUILT,
                        "source": source} for lid, name, built, source in LAYERS],
            "countries": countries,
            # the two records the layers came from, so the record can be checked on its own: routes found in the data
            # room text are in them, and each is checked by its own tampered()
            "records": {"deal_map": dmap, "filings": stops},
            # the day each rule book was read: a record built on an older book is out of date, never shown as damage
            "books": books(),
            # the target's sectors, from the deal team's settings only (never the data room), and the sector packs
            "sectors": list(sectors), "sector_steps": sp.steps(list(sectors))}


def books() -> dict:
    """The reading date of each rule book the wider layers come from."""
    return {"ai": ab.READ, "tech": tb.READ, "pensions": eb.READ, "crime": cb.READ, "sectors": sp.READ}


def build(parties: dict | None, problems=(), texts=None, today=None, sectors=()) -> dict:
    """parties and problems: from deal_map.load_parties (the deal team's settings). texts: the text the shield passed
    to the agents (optional: without it the map shows the routes and rules the deal's own settings create)."""
    day = today or datetime.date.today()
    parties = parties if isinstance(parties, dict) else {}
    problems = [p for p in (problems or []) if isinstance(p, str)]
    named = sectors if isinstance(sectors, (list, tuple)) else []
    sectors = [s for s in dict.fromkeys(x for x in named if isinstance(x, str)) if s in sp.SECTOR_IDS]
    problems += [f"a sector the platform does not know was named ({str(s)[:40]}): a person checks it"
                 for s in named if s not in sp.SECTOR_IDS]
    return from_records(dm.build(texts or {}, dict(parties, sectors=sectors), problems),
                        fl.build(texts or {}, parties, day, problems))


def tampered(rec, dmap=None, stops=None) -> list:
    """What no longer matches in a stored layers record. It is worked out again from the deal map and deal-stopping
    records it came from (given here, or else the copies it carries), each checked by its own tampered(): a softer
    colour, a dropped country or a layer marked clean is damage, never clean."""
    if not isinstance(rec, dict) or set(rec) != set(RECORD_KEYS) or rec.get("checked") is not True:
        return ["the record is not a layers record"]
    if rec.get("books") != books():
        return [f"built on rule books read {rec.get('books')}, not the current ones read {books()}: rebuild it from "
                "the deal's settings before relying on it"]
    try:
        carried = rec["records"]
        if dmap is None and stops is None:
            dmap, stops = carried["deal_map"], carried["filings"]
        elif carried != {"deal_map": dmap, "filings": stops}:
            return ["the records the layers carry are not the ones they came from"]
        if dm.tampered(dmap) or fl.tampered(stops):
            return ["the deal map or the deal-stopping record it came from is damaged"]
        if not sp.valid(rec["sectors"]):
            return ["the record's sectors are not ones the platform knows"]
        again = from_records(dmap, stops)
    except (KeyError, TypeError, ValueError, AttributeError):
        return ["a part of the record is damaged"]
    out = []
    if rec["layers"] != again["layers"]:
        out.append("the layers no longer match the platform's own list")
    if rec["countries"] != again["countries"]:
        out.append("the countries or their cells no longer match the deal's settings")
    if {k: rec[k] for k in ("parties", "entities", "problems", "run_date", "sectors", "sector_steps")} != \
            {k: again[k] for k in ("parties", "entities", "problems", "run_date", "sectors", "sector_steps")}:
        out.append("the deal's settings no longer match the record")
    return out
