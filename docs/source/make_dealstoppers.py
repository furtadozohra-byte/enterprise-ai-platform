"""Writes docs/source/dealstoppers.html: the deal-stopping checks for the fictional multinational seller, country by
country, straight from the code's own output (src/diligence/filings.py), so the picture can never say something the
code does not.

Run from the repository root: python3 docs/source/make_dealstoppers.py
Then render it (Playwright, full page, device scale 2) to docs/dealstoppers.png and shrink it, as for the other
pictures.
"""
import datetime
import html
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from src.diligence import deal_map as dm  # noqa: E402
from src.diligence import filings as fl  # noqa: E402

PARTIES = ROOT / "data" / "deal_parties_multinational.yaml"
OUT = ROOT / "docs" / "source" / "dealstoppers.html"
WIDER = {"European Union": "EU", "COMESA": "COMESA", "East African Community": "EAC", "ECOWAS": "ECOWAS"}


def chip(r):
    """(colour, words) for one rule, from its standing and whether completion waits."""
    first = r["phases"][0] if r["phases"] else None
    unit = (first["unit"][:-1] if first and first["length"] == 1 else first["unit"]) if first else ""
    clock = f"{first['length']} {unit}" if first else ""
    if r["standing"] == fl.MANDATORY and r["kind"] == fl.STAFF:
        return "teal", "Duty"
    if r["standing"] == fl.MANDATORY:
        if r["suspensory"] is True:
            return "red", "Files and waits" + (f" · {clock}" if clock else "")
        if r["suspensory"] is None and r["kind"] == fl.FDI:
            return "amber", "Needs approval: a person checks"
        return "amber", "Files: waiting not settled" if r["suspensory"] is None else "Files" + (f" · {clock}" if clock else "")
    if r["standing"] == fl.VOLUNTARY:
        return "amber", "Voluntary" + (f" · {clock}" if clock else "")
    if r["standing"] == fl.NOT_IN_FORCE:
        return "amber", "Adopted, not yet in force"
    return "grey", "No general rule"


def cell(rules, empty):
    if not rules:
        return f'<td><span class="none">{html.escape(empty)}</span></td>'
    parts = []
    for r in rules:
        colour, words = chip(r)
        prefix = (WIDER.get(r["country"], "") + (" FSR" if r["id"] == "EU-FSR" else "") + ": ") if r["country"] in WIDER else ""
        parts.append(f'<div class="rl {colour}" data-rule="{r["id"]}|{r["standing"]}|{r["suspensory"]}">'
                     f'<i></i><span><b>{html.escape(prefix + words)}</b>'
                     f'<em>{html.escape(r["name"])}</em></span></div>')
    return "<td>" + "".join(parts) + "</td>"


def main():
    parties, problems = dm.load_parties(PARTIES)
    if problems:
        raise SystemExit(f"the multinational sample has problems: {problems}")
    out = fl.build({}, parties, datetime.date(2026, 12, 11))
    regimes = out["regimes"]
    places = list(dict.fromkeys(r["country"] for r in regimes if r["country"] not in WIDER))
    buyer = parties["buyer"]
    waits = sum(1 for r in regimes if r["standing"] == fl.MANDATORY and r["suspensory"] is True)
    group = len(out["target_countries"])
    rows = []
    for c in places:
        label = c + (" (the buyer)" if c == buyer else "")
        empty = "Not listed: the buyer's country" if c == buyer else "No rule at this level"
        rows.append(f'<tr><th>{html.escape(label)}</th>'
                    + "".join(cell([r for r in regimes if r["country"] == c and r["kind"] == k], empty) for k in fl.KINDS)
                    + "</tr>")
    above = [r for r in regimes if r["country"] in WIDER]
    rows.append('<tr class="wide"><th>EU and African regional</th>'
                + "".join(cell([r for r in above if r["kind"] == k], "No rule at this level") for k in fl.KINDS) + "</tr>")
    page = f"""<!DOCTYPE html>
<html lang="en-GB"><head><meta charset="utf-8"><link rel="stylesheet" href="story.css">
<!-- Written by docs/source/make_dealstoppers.py from the code's own output: do not edit by hand. -->
<style>
  table.stops{{width:100%;border-collapse:separate;border-spacing:0 5px;margin-top:22px;table-layout:fixed}}
  .stops thead th{{font:600 12px "DM Sans",sans-serif;letter-spacing:.12em;text-transform:uppercase;color:var(--teal);
    text-align:left;padding:0 10px 4px}}
  .stops tbody th{{font:600 14px "DM Sans",sans-serif;color:var(--paper);text-align:left;padding:7px 10px;width:170px;
    background:var(--navy2);border-left:3px solid var(--teal);vertical-align:top}}
  .stops td{{background:var(--navy3);padding:6px 10px;vertical-align:top;border-left:1px solid var(--line)}}
  .stops tr.wide th{{border-left-color:var(--muted)}}
  .rl{{display:flex;gap:8px;align-items:baseline;margin:1px 0 3px}}
  .rl i{{flex:none;width:9px;height:9px;border-radius:50%;transform:translateY(-1px)}}
  .rl.red i{{background:var(--red)}} .rl.amber i{{background:var(--amber)}} .rl.teal i{{background:var(--teal)}}
  .rl.grey i{{background:var(--muted)}}
  .rl b{{display:block;font-size:13px;font-weight:600;color:var(--paper)}}
  .rl em{{display:block;font-style:normal;font-size:11px;color:var(--muted);line-height:1.3}}
  .none{{font-size:12px;color:var(--muted)}}
  .key{{display:flex;gap:24px;font-size:13px;color:var(--muted);margin-top:12px;align-items:center;flex-wrap:wrap}}
  .key span{{display:inline-flex;align-items:center;gap:8px}}
  .key b{{display:inline-block;width:10px;height:10px;border-radius:50%}}
  .key b.red{{background:var(--red)}} .key b.amber{{background:var(--amber)}} .key b.teal{{background:var(--teal)}}
  .key b.grey{{background:var(--muted)}} .key b.gold{{background:var(--gold);border-radius:0;transform:rotate(45deg)}}
  .how{{display:grid;grid-template-columns:1fr 1fr 1fr;gap:16px;margin-top:20px}}
  .how div{{border-top:1px solid var(--line);padding-top:10px}}
  .how b{{display:block;font-size:13.5px;margin-bottom:4px;color:var(--paper)}}
  .how b.gold{{color:var(--gold)}}
  .how p{{font-size:12.3px;line-height:1.45;color:var(--muted)}}
  .src{{font-size:12px;color:var(--muted);margin-top:14px;line-height:1.55}}
</style></head>
<body>
  <div class="rule"></div>
  <div class="eyebrow">Deal-stopping checks · a multinational seller, country by country</div>
  <h1>A group in {group} countries sold to a UK buyer: {len(regimes)} rules, {waits} of which, where they apply, hold completion until a regulator clears the deal</h1>
  <p class="lede"><b>Before a deal can close, each country it touches may want a say.</b> Code lists every investment
    screening, merger control and staff consultation rule the fictional seller's group companies carry, with what
    triggers it and its waiting period, each from the regulator or the statute. Whether a rule applies turns on
    turnover, sector and deal structure: General Counsel decides.</p>
  <table class="stops"><thead><tr><th></th><th>Investment screening</th><th>Merger control</th>
    <th>Staff information and consultation</th></tr></thead><tbody>
    {chr(10).join("    " + r for r in rows)}
  </tbody></table>
  <div class="key"><span><b class="red"></b>Where triggered: files and waits for clearance</span><span><b class="amber"></b>Voluntary, approval only,
    not yet in force, or waiting not settled: a person checks</span><span><b class="teal"></b>Where triggered: a duty
    to inform or consult</span><span><b class="grey"></b>No general rule</span></div>
  <div class="how">
    <div><b>Every rule from its own source</b><p>Rule books for {len(fl.COVERED)} countries, the EU, COMESA, the East African
      Community and ECOWAS, read on {fl.READ} from the regulator, the statute or a recognised report of it. A country
      with no rule book is listed for local counsel, never dropped.</p></div>
    <div><b>What moved in 2026</b><p>Ireland's higher merger thresholds lapsed on 30 Sep 2026, so the lower ones
      apply again. The UK's 17 mandatory screening areas are becoming 19. New screening rules are coming in
      Switzerland (expected in 2027), Japan (from 4 January 2027) and the EU (from 17 January 2028).</p></div>
    <div><b class="gold">A person decides</b><p>The code lists triggers and waiting periods and asks the seller for
      turnover by country, sensitive work and staff bodies. It never decides that a filing applies, and a seller's
      word that none is needed changes nothing.</p></div>
  </div>
  <p class="src">Fictional sample: data/deal_parties_multinational.yaml, eleven group companies selling to a UK buyer.
    Written by code from src/diligence/filings.py. A checklist for the deal's advisers, not legal advice.</p>
</body></html>
"""
    OUT.write_text(page, encoding="utf-8")
    print(f"wrote {OUT.relative_to(ROOT)}: {len(regimes)} rules, {waits} that hold completion")


if __name__ == "__main__":
    main()
