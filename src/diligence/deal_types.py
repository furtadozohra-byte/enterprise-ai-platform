"""Build D: the deal type, the integration approach, TSA exits and the forecasts. Code, not AI.

The deal team sets the deal's terms in its own settings file (data/deal_terms.yaml, or DEAL_TERMS), never taken
from the seller's data room: the deal type, whether it is a share or an asset purchase, the kind of buyer, the two
integration questions, the planned filing date and the services the seller keeps running after completion.

From those settings and the run's own records, code gives:
- what the deal type is, in plain English, with its source;
- the integration approach from Haspeslagh and Jemison's two questions (how much the two businesses depend on each
  other, and how much freedom the target needs to keep what makes it valuable), or "not set" until a person answers;
- the staff and contract questions the structure raises;
- the TSA register: each service the seller keeps running after completion, its exit date, and whether its length
  is outside the published range for this kind of buyer;
- a close-date forecast from the deal-stopping checks already on the deal-stoppers layer;
- a value and synergy forecast against published benchmarks, beside the plan the value case quotes;
- the ranked changes a person looks at first.

Every forecast is labelled a forecast, never a fact, and nothing here decides anything: a person does.
"""
import datetime
import re
from pathlib import Path

import yaml

from src.diligence.value import pounds

READ = "12 Dec 2026"
READ_DATE = datetime.date(2026, 12, 12)
FORECAST = "Forecast, not fact: a person decides."
NOT_SET = "not set"

SOURCES = {
    "hls": ("Harvard Law School Forum on Corporate Governance, \"When a Piece of Your Company No Longer Fits: What "
            "Boards Need to Know About Divestitures\" (27 July 2017)",
            "https://corpgov.law.harvard.edu/2017/07/27/when-a-piece-of-your-company-no-longer-fits-what-boards-need-to-know-about-divestitures"),
    "bcg": ("BCG, \"Maximizing Value: Choose the Right Exit Route\" (2014)",
            "https://www.bcg.com/publications/2014/mergers-acquisitions-divestitures-maximizing-value"),
    "deloitte": ("Deloitte, \"Planning for the financial elements of a divestiture transaction\" (2024), section "
                 "\"Types of divestitures and buyers\"",
                 "https://www.deloitte.com/content/dam/assets-zone3/us/en/docs/services/financial-advisory/2024/us-advisory-planning-financial-elements-of-divestiture-transaction-final.pdf"),
    "bain": ("Bain & Company, \"Buy-and-Build: A Powerful PE Strategy, but Hard to Pull Off\", Global Private Equity "
             "Report 2019", "https://www.bain.com/insights/buy-and-build-global-private-equity-report-2019/"),
    "ca904": ("Companies Act 2006, section 904", "https://www.legislation.gov.uk/ukpga/2006/46/section/904"),
    "ca1159": ("Companies Act 2006, section 1159", "https://www.legislation.gov.uk/ukpga/2006/46/section/1159"),
    "bodner": ("Bodner and Capron, \"Post-merger integration\", Journal of Organization Design 7, article 3 (2018), "
               "on Haspeslagh and Jemison, \"Managing Acquisitions\" (1991)", "https://doi.org/10.1186/s41469-018-0027-4"),
    "acas": ("Acas, \"What a TUPE transfer is\"", "https://www.acas.org.uk/tupe/advice-for-employers-and-employees"),
    "mckinsey": ("McKinsey Quarterly, \"Where mergers go wrong\" (Christofferson, McNish and Sias, 2004)",
                 "https://www.mckinsey.com/capabilities/m-and-a/our-insights/where-mergers-go-wrong"),
}

BUY, SELL = "buy side", "sell side"
# Each deal type in plain English, with the source its words come from. Structure: whether a share or an asset
# purchase is a choice for this type (it changes the staff and contract rules).
DEAL_TYPES = {
    "acquisition": {"name": "Acquisition", "side": BUY, "structure": True, "source": "ca1159",
                    "what": "The buyer takes control of the target. On the UK test, a company is a subsidiary of a "
                            "holder of a majority of its voting rights."},
    "merger": {"name": "Merger", "side": BUY, "structure": False, "source": "ca904",
               "what": "Two companies combine: one takes over the other's business, property and liabilities "
                       "(merger by absorption), or both move into a new company (merger by formation of a new company)."},
    "tuck-in": {"name": "Tuck-in (bolt-on)", "side": BUY, "structure": True, "source": "bain",
                "what": "A smaller company folded into an existing business, as in private equity buy-and-build, "
                        "where a platform company tucks in smaller add-ons."},
    "minority stake": {"name": "Minority stake", "side": BUY, "structure": False, "source": "ca1159",
                       "what": "The buyer takes less than a majority of the voting rights, so on that test the company "
                               "does not become its subsidiary (board control can still change that, which General "
                               "Counsel checks)."},
    "joint venture": {"name": "Joint venture", "side": BUY, "structure": False, "source": "hls",
                      "what": "A parent puts part of its business into a new venture with a partner, with or without "
                              "control."},
    "trade sale": {"name": "Trade sale", "side": SELL, "structure": True, "source": "bcg",
                   "what": "A straight cash sale of the business to another company or a private equity buyer."},
    "carve-out sale": {"name": "Carve-out sale", "side": SELL, "structure": True, "source": "deloitte",
                       "what": "A business unit is separated from its parent and sold."},
    "spin-off": {"name": "Spin-off", "side": SELL, "structure": False, "source": "hls",
                 "what": "A new independent company is created and its shares usually go to the parent's "
                         "shareholders; the parent keeps no controlling stake."},
    "split-off": {"name": "Split-off", "side": SELL, "structure": False, "source": "hls",
                  "what": "Like a spin-off, but each shareholder chooses whether to swap parent shares for shares in "
                          "the new company."},
    "equity carve-out": {"name": "Equity carve-out", "side": SELL, "structure": False, "source": "hls",
                         "what": "A partial IPO: the business unit is listed, outside investors get a minority "
                                 "interest, and the parent usually keeps control."},
}
SEPARATIONS = ("carve-out sale", "spin-off", "split-off", "equity carve-out")  # a unit leaves its parent
STRUCTURES = ("share purchase", "asset purchase", NOT_SET)
BUYER_KINDS = {"strategic": (6, 12), "private equity": (12, 18)}  # usual TSA length in months (Deloitte, 2024)
LEVELS = ("high", "low")
TEAMS = ("buyer", "seller")  # whose deal team runs the platform: the buyer's unless the settings say otherwise
NO_NEW_OWNER = ("spin-off", "split-off", "equity carve-out")  # no buyer takes control of the unit

# Haspeslagh and Jemison's integration approaches, in Bodner and Capron's words (2018). Key: (interdependence,
# autonomy need).
APPROACHES = {
    ("high", "low"): ("absorption", "Strong interdependence and the target does not need much freedom: the target is "
                      "brought fully into the buyer's business."),
    ("high", "high"): ("symbiosis", "Strong interdependence, but the target's capabilities need freedom to be kept: "
                       "the two learn from each other step by step."),
    ("low", "high"): ("preservation", "Little interdependence, and freedom matters to keep the target's capabilities: "
                      "the buyer nurtures the target and leaves it to run itself."),
    ("low", "low"): ("holding", "The benefit comes mainly from sharing financial and management resources, with no "
                     "further integration."),
}

TERMS = ("deal_team", "deal_type", "structure", "buyer_kind", "interdependence", "autonomy_need", "filing_date", "tsa_services")
TSA_FIELDS = ("service", "start", "months", "exit_plan")
MAX_TSA = 40


def _day(value):
    if isinstance(value, datetime.datetime):
        return value.date()
    if isinstance(value, datetime.date):
        return value
    if isinstance(value, str):
        try:
            return datetime.date.fromisoformat(value.strip())
        except ValueError:
            return None
    return None


def load_terms(path) -> tuple:
    """({term: value}, problems) from the deal team's settings file. A value the platform does not know is left as
    not set and named, never guessed."""
    terms = {k: None for k in TERMS}
    terms["tsa_services"] = []
    p = Path(path) if path else None
    if p is None or not p.is_file():
        return terms, ["no deal terms file was given (deal_terms.yaml): the deal type, the integration approach and "
                       "the TSA services are not set"]
    try:
        raw = yaml.safe_load(p.read_text(encoding="utf-8"))
    except (OSError, ValueError, yaml.YAMLError):
        return terms, ["the deal terms file could not be read: nothing in it is used"]
    if not isinstance(raw, dict):
        return terms, ["the deal terms file is not a list of settings: nothing in it is used"]
    problems = [f"the deal terms file has a setting the platform does not know ({str(k)[:40]}): a person checks it is "
                "not a misspelt one" for k in raw if k not in TERMS]
    checks = {"deal_team": TEAMS, "deal_type": tuple(DEAL_TYPES), "structure": STRUCTURES, "buyer_kind": tuple(BUYER_KINDS),
              "interdependence": LEVELS, "autonomy_need": LEVELS}
    for key, allowed in checks.items():
        v = raw.get(key)
        if v is None:
            continue
        v = v.strip().lower() if isinstance(v, str) else v
        if v in allowed:
            terms[key] = v
        else:
            problems.append(f"the deal terms file gives {key.replace('_', ' ')} a value the platform does not know: "
                            f"left as not set (it knows: {', '.join(allowed)})")
    if raw.get("filing_date") is not None:
        terms["filing_date"] = _day(raw["filing_date"])
        if terms["filing_date"] is None:
            problems.append("the deal terms file gives a filing date that is not a date (YYYY-MM-DD): left as not set")
    services = raw.get("tsa_services") or []
    if not isinstance(services, list):
        problems.append("the deal terms file lists the TSA services in a form the platform cannot read: none is used")
        services = []
    for i, s in enumerate(services[:MAX_TSA], 1):
        name = s.get("service") if isinstance(s, dict) else None
        start, months = (_day(s.get("start")), s.get("months")) if isinstance(s, dict) else (None, None)
        plan = s.get("exit_plan") if isinstance(s, dict) else None
        if (not isinstance(name, str) or not name.strip() or len(name) > 80 or start is None
                or not isinstance(months, int) or isinstance(months, bool) or not 1 <= months <= 60
                or not isinstance(plan, bool)):
            problems.append(f"TSA service {i} in the deal terms file has no name, start date, length in months (1 to "
                            "60) or yes/no exit plan: left out, and a person adds it")
            continue
        terms["tsa_services"].append({"service": name.strip(), "start": start, "months": months, "exit_plan": plan})
    if len(services) > MAX_TSA:
        problems.append(f"the deal terms file lists more than {MAX_TSA} TSA services: only the first {MAX_TSA} are used")
    return terms, problems


def deal_type_row(terms: dict) -> dict:
    t = terms.get("deal_type")
    if t not in DEAL_TYPES:
        return {"type": NOT_SET, "name": NOT_SET, "side": NOT_SET, "what": "The deal team has not set the deal type.",
                "source": ""}
    d = DEAL_TYPES[t]
    return {"type": t, "name": d["name"], "side": d["side"], "what": d["what"], "source": d["source"]}


def integration_approach(terms: dict) -> dict:
    """The approach from the deal team's two answers. None where no new owner takes control (a spin-off, split-off
    or equity carve-out), for a minority holder, or for the seller's own deal team."""
    t = terms.get("deal_type")
    if t in NO_NEW_OWNER:
        return {"approach": "none: no new owner takes control", "why": "The unit is separated rather than bought by "
                "a new controlling owner, so the separation and the services the parent keeps running are what need "
                "planning.", "source": "hls"}
    if terms.get("deal_team") == "seller":
        return {"approach": "not for the seller", "why": "The seller separates the business; the buyer chooses its own "
                "integration approach.", "source": ""}
    if t == "minority stake":
        return {"approach": "not for a minority holder", "why": "A minority stake does not give control on the voting "
                "test, so which integration steps are allowed is set by the shareholders' agreement, for General "
                "Counsel.", "source": "ca1159"}
    key = (terms.get("interdependence"), terms.get("autonomy_need"))
    if key not in APPROACHES:
        return {"approach": NOT_SET, "why": "A person answers two questions: how much do the two businesses depend on "
                "each other (high or low), and how much freedom does the target need to keep what makes it valuable "
                "(high or low)?", "source": "bodner"}
    name, why = APPROACHES[key]
    return {"approach": name, "why": why, "source": "bodner"}


def staff_and_contracts(terms: dict, filings_rec: dict | None) -> list:
    """The questions the structure raises, for General Counsel and HR. Code lists them; it decides nothing."""
    t, s = terms.get("deal_type"), terms.get("structure")
    rows = []
    uk = isinstance(filings_rec, dict) and any(isinstance(r, dict) and r.get("id") == "GB-TUPE"
                                               for r in filings_rec.get("regimes") or [])
    if t in DEAL_TYPES and DEAL_TYPES[t]["structure"] and s in (None, NOT_SET):
        rows.append({"topic": "structure", "question": "Is this a share purchase or an asset purchase? The answer "
                     "changes the staff and contract rules below.", "source": ""})
    if s == "share purchase":
        if uk:
            rows.append({"topic": "staff (UK)", "question": "Acas says TUPE is not likely to apply to a transfer of "
                         "shares only: the employer stays the same. General Counsel confirms for this deal.",
                         "source": "acas"})
        rows.append({"topic": "contracts", "question": "Which contracts let the other party end or change them on a "
                     "change of control? (The legal agent's findings list those it found.)", "source": ""})
    if s == "asset purchase" or t in SEPARATIONS:
        if uk:
            rows.append({"topic": "staff (UK)", "question": "Staff may move with the business under TUPE when it "
                         "transfers to a new employer: General Counsel confirms who moves, and HR plans the "
                         "information and consultation the deal-stoppers layer lists.", "source": "acas"})
        rows.append({"topic": "contracts", "question": "Which customer and supplier contracts must move to the new "
                     "owner, and which need the other party's consent to move?", "source": ""})
    if t in SEPARATIONS or terms.get("tsa_services"):
        rows.append({"topic": "TSA", "question": "Which services (finance, HR, legal, IT and the like) does the seller "
                     "keep running after completion, for how long, and what is each one's exit plan?", "source": "hls"})
    return rows


def _add_months(day: datetime.date, months: int) -> datetime.date:
    y, m = divmod(day.month - 1 + months, 12)
    year, month = day.year + y, m + 1
    last = (datetime.date(year + (month == 12), month % 12 + 1, 1) - datetime.timedelta(days=1)).day
    return datetime.date(year, month, min(day.day, last))


def tsa_register(terms: dict, today: datetime.date) -> dict:
    """Each TSA service's exit date, and what a person looks at: no exit plan, an exit within 90 days or already
    past, or a length outside the published range for this kind of buyer."""
    kind = terms.get("buyer_kind")
    band = BUYER_KINDS.get(kind)
    rows = []
    for s in terms.get("tsa_services") or []:
        ends = _add_months(s["start"], s["months"])
        flags = []
        if not s["exit_plan"]:
            flags.append("no exit plan")
        if ends < today:
            flags.append("exit date has passed")
        elif (ends - today).days <= 90:
            flags.append("exit within 90 days")
        if band and not band[0] <= s["months"] <= band[1]:
            flags.append(f"{'longer' if s['months'] > band[1] else 'shorter'} than the usual {band[0]} to {band[1]} "
                         f"months for a {kind} buyer")
        rows.append({"service": s["service"], "start": s["start"].isoformat(), "months": s["months"],
                     "exit": ends.isoformat(), "exit_plan": s["exit_plan"], "flags": flags})
    rows.sort(key=lambda r: r["exit"])
    last = rows[-1]["exit"] if rows else None
    band_text = (f"Deloitte (2024) gives {band[0]} to {band[1]} months as usual for a {kind} buyer."
                 if band else "Buyer kind not set: no usual range is shown.")
    return {"services": rows, "last_exit": last, "benchmark": band_text, "flagged": sum(bool(r["flags"]) for r in rows),
            "source": "deloitte"}


def _add_working_days(day: datetime.date, n: int) -> datetime.date:
    while n > 0:
        day += datetime.timedelta(days=1)
        if day.weekday() < 5:
            n -= 1
    return day


def _after(day: datetime.date, length: int, unit: str):
    if unit in ("working days", "business days"):
        return _add_working_days(day, length)
    if unit == "calendar days":
        return day + datetime.timedelta(days=length)
    if unit == "weeks":
        return day + datetime.timedelta(weeks=length)
    if unit == "months":
        return _add_months(day, length)
    return None


COMPLETED = ("Day 1 to 100 days", "Post-integration")  # deal phases after completion (status_deck.PHASES)


def close_forecast(filings_rec: dict | None, terms: dict, phase: str = "Due diligence") -> dict:
    """Code, not AI: the earliest and latest clearance under each rule on the deal-stoppers layer that must clear
    before completion, counted from the planned filing date. Earliest: the phases every case goes through; latest:
    every optional phase too. The clock in each phase starts at the event the rule book names, so time before that
    (acceptance of a filing, pre-notification talks) is not counted, and bank holidays are not taken out."""
    start = terms.get("filing_date")
    note = ("Counted from the planned filing date in working days, weeks or months as each rule book gives them. Time "
            "before a clock starts (such as waiting for a filing to be accepted) and bank holidays are not counted, so "
            "real dates can run later. " + FORECAST)
    timeline = filings_rec.get("timeline") if isinstance(filings_rec, dict) else None
    if phase in COMPLETED:
        return {"start": None, "rules": [], "earliest": None, "latest": None, "longest": None, "alongside": [],
                "note": f"Phase {phase}: the deal has completed, so no close date is forecast."}
    if not isinstance(timeline, list):
        return {"start": None, "rules": [], "earliest": None, "latest": None, "longest": None,
                "alongside": [], "note": "No deal-stopping checks in this run, so no close date is forecast."}
    if start is None:
        return {"start": None, "rules": [], "earliest": None, "latest": None, "longest": None, "alongside": [],
                "note": "The deal team has not set a planned filing date, so no close date is forecast."}
    rules, alongside = [], []
    for t in timeline:
        if not isinstance(t, dict) or not isinstance(t.get("phases"), list):
            continue
        if not (t.get("suspensory") is True and t.get("standing") == "mandatory where triggered"):
            alongside.append(f"{t.get('name')} ({t.get('country')})")
            continue
        early = late = start
        for p in t["phases"]:
            nxt = _after(late, p.get("length"), p.get("unit")) if isinstance(p, dict) and \
                isinstance(p.get("length"), int) else None
            if nxt is None:
                early = late = None
                break
            late = nxt
            if not p.get("optional"):
                early = _after(early, p["length"], p["unit"])
        if early is None:
            continue
        rules.append({"id": t.get("id"), "name": t.get("name"), "country": t.get("country"),
                      "earliest": early.isoformat(), "latest": late.isoformat()})
    if not rules:
        return {"start": start.isoformat(), "rules": [], "earliest": start.isoformat(), "latest": start.isoformat(),
                "longest": None, "alongside": alongside,
                "note": "No rule on the layer must clear before completion, if triggered. " + note}
    longest = max(rules, key=lambda r: (r["latest"], r["earliest"]))
    return {"start": start.isoformat(), "rules": rules, "earliest": max(r["earliest"] for r in rules),
            "latest": longest["latest"], "longest": f"{longest['name']} ({longest['country']})",
            "alongside": alongside, "note": "Only if each rule is triggered, which General Counsel decides. " + note}


_COST = re.compile(r"\b(save|saving|savings|cost|costs|reduce|reduction|cheaper)\b", re.I)
_REVENUE = re.compile(r"\b(revenue|sales|sell|selling|income|cross-sell|upsell)\b", re.I)


def synergy_kind(text: str) -> str:
    text = text or ""
    if _COST.search(text) and not _REVENUE.search(text):
        return "cost"
    if _REVENUE.search(text) and not _COST.search(text):
        return "revenue"
    return "other"


def value_forecast(rows: list) -> dict:
    """The value case's plan beside a benchmark-tested downside, per priced benefit. McKinsey (2004): about a quarter
    of cost synergy estimates were too high by at least 25%, and almost 70% of mergers missed their revenue
    synergies. So the downside counts a cost saving at 75% of plan, and a revenue benefit, or any other priced benefit,
    at what has been reported delivered (nothing until then). A benefit reported behind plan counts at what it has
    delivered."""
    out = []
    for r in rows if isinstance(rows, list) else []:
        if not isinstance(r, dict) or not isinstance(r.get("yearly_value"), int):
            continue
        plan = r["yearly_value"]
        kind = synergy_kind(f"{r.get('benefit', '')} {r.get('target', '')}")
        delivered = r.get("delivered") if isinstance(r.get("delivered"), int) else None
        if r.get("status") == "behind" or kind != "cost":
            downside = min(delivered or 0, plan)
        else:
            downside = max(plan * 3 // 4, min(delivered or 0, plan))
        out.append({"benefit": str(r.get("benefit", "")), "kind": kind, "plan": plan, "downside": downside,
                    "at_stake": plan - downside, "status": str(r.get("status", "")), "due": str(r.get("due", ""))})
    plan = sum(o["plan"] for o in out)
    down = sum(o["downside"] for o in out)
    if not out:
        sentence = "No priced benefit in the value case, so nothing is forecast."
    else:
        sentence = (f"The plan is {pounds(plan)} a year. Tested against published benchmarks, the downside is "
                    f"{pounds(down)} a year, so {pounds(plan - down)} a year is at stake. {FORECAST}")
    return {"benefits": out, "plan": plan if out else None, "downside": down if out else None,
            "at_stake": plan - down if out else None, "sentence": sentence, "source": "mckinsey"}


def ranked_changes(value_fc: dict, tsa: dict, close: dict, approach: dict, deal_row: dict) -> list:
    """What a person looks at first: money at stake first (largest first), then dated items (soonest first), then
    settings still to set. Each is a proposal; nothing changes until a person decides."""
    money, dated, settings = [], [], []
    for b in value_fc.get("benefits") or []:
        if b["at_stake"] > 0:
            why = ("it is reported behind plan" if b["status"] == "behind" else
                   "revenue benefits are often missed" if b["kind"] == "revenue" else "cost savings are often overestimated")
            money.append((b["at_stake"], {"change": f"Re-test the {b['benefit']} target: {pounds(b['at_stake'])} a year "
                                          f"is at stake because {why}.", "source": "mckinsey"}))
    for s in tsa.get("services") or []:
        if s["flags"]:
            dated.append((s["exit"], {"change": f"TSA, {s['service']}: {'; '.join(s['flags'])} (exit {s['exit']}).",
                                      "source": "deloitte"}))
    if close.get("longest"):
        dated.append((close["latest"], {"change": f"Plan completion around the longest clearance, {close['longest']}: "
                                        f"from {close['earliest']} at the earliest to {close['latest']} at the latest.",
                                        "source": ""}))
    if deal_row.get("type") == NOT_SET:
        settings.append({"change": "Set the deal type, so the right staff, contract and TSA questions apply.",
                         "source": ""})
    if approach.get("approach") == NOT_SET:
        settings.append({"change": "Answer the two integration questions, so the integration approach is set.",
                         "source": "bodner"})
    ranked = [c for _, c in sorted(money, key=lambda x: -x[0])] + [c for _, c in sorted(dated, key=lambda x: x[0])]
    return [dict(c, rank=i) for i, c in enumerate(ranked + settings, 1)]


DOWNSIDE_RULE = ("Downside rule: a cost saving counts at 75% of plan, because about a quarter of cost synergy estimates "
                 "were at least 25% too high; a revenue benefit counts only once reported delivered, because almost 70% "
                 "of mergers missed their revenue synergies (McKinsey, 2004).")

RECORD_KEYS = ("checked", "run_date", "read", "deal_team", "deal_type", "structure", "buyer_kind", "approach", "questions", "tsa",
               "close", "value", "changes", "settings_problems")


def build(terms: dict, problems=(), filings_rec=None, value_rows=None, today=None, phase: str = "Due diligence") -> dict:
    """The build D record for the pack, from the deal team's terms and the run's own records. After completion
    (phase Day 1 to 100 days or Post-integration) no close date is forecast."""
    day = today or datetime.date.today()
    terms = terms if isinstance(terms, dict) else {}
    row = deal_type_row(terms)
    approach = integration_approach(terms)
    tsa = tsa_register(terms, day)
    close = close_forecast(filings_rec, terms, phase)
    value_fc = value_forecast(value_rows)
    return {"checked": True, "run_date": day.isoformat(), "read": READ, "deal_team": terms.get("deal_team") or "buyer",
            "deal_type": row,
            "structure": terms.get("structure") or NOT_SET, "buyer_kind": terms.get("buyer_kind") or NOT_SET,
            "approach": approach, "questions": staff_and_contracts(terms, filings_rec), "tsa": tsa, "close": close,
            "value": value_fc, "changes": ranked_changes(value_fc, tsa, close, approach, row),
            "settings_problems": [p for p in (problems or []) if isinstance(p, str) and p.strip()]}


def tampered(rec) -> list:
    """What no longer matches in a stored record: parts added or missing, a date before this build was read, a deal
    type or approach that is not the catalogue's own words, or forecast totals that their own rows no longer give."""
    if not isinstance(rec, dict):
        return ["the record is not a deal type record"]
    out = []
    if set(rec) != set(RECORD_KEYS):
        out.append("the record has parts added or missing")
    try:
        if datetime.date.fromisoformat(rec.get("run_date")) < READ_DATE:
            out.append("the record is dated before the deal type catalogue was read")
    except (TypeError, ValueError):
        out.append("the record's run date is damaged")
    d = rec.get("deal_type")
    if not isinstance(d, dict) or (d.get("type") != NOT_SET and (
            d.get("type") not in DEAL_TYPES or d != deal_type_row({"deal_type": d.get("type")}))):
        out.append("the deal type is not the catalogue's own")
    a = rec.get("approach")
    named = {v[0]: v[1] for v in APPROACHES.values()}
    if not isinstance(a, dict) or (a.get("approach") in named and a.get("why") != named[a["approach"]]):
        out.append("the integration approach is not Haspeslagh and Jemison's own")
    v = rec.get("value")
    if isinstance(v, dict) and isinstance(v.get("benefits"), list) and v["benefits"]:
        rows = [b for b in v["benefits"] if isinstance(b, dict)]
        try:
            if (sum(b["plan"] for b in rows) != v.get("plan") or sum(b["downside"] for b in rows) != v.get("downside")
                    or any(b["plan"] - b["downside"] != b["at_stake"] or b["downside"] > b["plan"] for b in rows)):
                out.append("the value forecast's totals no longer match its rows")
        except (KeyError, TypeError):
            out.append("the value forecast's rows are damaged")
    elif not isinstance(v, dict):
        out.append("the value forecast is missing")
    t = rec.get("tsa")
    if isinstance(t, dict) and isinstance(t.get("services"), list):
        for s in t["services"]:
            try:
                ends = _add_months(datetime.date.fromisoformat(s["start"]), s["months"]).isoformat()
            except (KeyError, TypeError, ValueError):
                out.append("a TSA service is damaged")
                break
            if ends != s.get("exit") or (not s.get("exit_plan") and "no exit plan" not in (s.get("flags") or [])):
                out.append("a TSA exit date or flag no longer matches its service")
                break
    else:
        out.append("the TSA register is missing")
    return out
