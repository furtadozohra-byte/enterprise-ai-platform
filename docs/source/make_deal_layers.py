"""Writes docs/source/deal_layers.html: the layered deal map for any deal parties file (the fictional US sample by
default), straight from the code's own output (src/diligence/deal_layers.py), so the page can never say something the
code does not. Open it in a browser and switch layers with the tabs; a layer not yet built shows grey, never clean.

Run from the repository root:
  python3 docs/source/make_deal_layers.py <folder with node_modules for project_map.mjs> [deal parties file]
Then render it (Playwright, full page, device scale 2) to docs/deal_layers.png and shrink it, as for the other
pictures. The picture shows the "What can stop the deal" layer; the page opens on it too.
"""
import datetime
import html
import json
import shutil
import subprocess  # nosec B404: runs one fixed local script, no input from outside
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from src.diligence import deal_layers as dl  # noqa: E402
from src.diligence import sector_packs as sp  # noqa: E402
from src.diligence import deal_map as dm  # noqa: E402

DEFAULT = ROOT / "data" / "deal_parties_us.yaml"
OUT = ROOT / "docs" / "source" / "deal_layers.html"
DAY = datetime.date(2026, 12, 11)
W, H = 1088, 470
# a business centre for the countries in the samples (longitude, latitude); any other country is placed at the centre
# of its outline, and one the outline does not know is listed under the map instead of guessed
PLACES = {"Netherlands": (4.9, 52.37), "Germany": (8.68, 50.11), "Switzerland": (8.54, 47.37),
          "Brazil": (-46.63, -23.55), "Nigeria": (3.38, 6.52), "Kenya": (36.82, -1.29), "South Africa": (28.05, -26.2),
          "India": (77.59, 12.97), "Singapore": (103.82, 1.35), "China": (114.06, 22.54), "Japan": (139.69, 35.69),
          dm.UK: (-0.13, 51.51), "Ireland": (-6.26, 53.35), dm.US: (-74.0, 40.71), "Mexico": (-99.13, 19.43)}
NATURAL_EARTH = {dm.US: "United States of America", "Czech Republic": "Czechia", "Republic of Korea": "South Korea",
                 "Democratic Republic of the Congo": "Dem. Rep. Congo", "Bosnia and Herzegovina": "Bosnia and Herz.",
                 "Central African Republic": "Central African Rep.", "Dominican Republic": "Dominican Rep.",
                 "North Macedonia": "Macedonia", "Eswatini": "eSwatini"}
LABEL = {"Germany": (12, -8), "Ireland": (-12, -6), dm.UK: (-12, 12), "Singapore": (12, 10), "India": (0, 24),
         "China": (12, 4), "Japan": (12, 4), "Brazil": (12, 4), "Mexico": (-12, 4), dm.US: (-12, -12)}
TAB_HINT = {"data": "built", "stoppers": "built"}


def arc(a, b, bend):
    (x1, y1), (x2, y2) = a, b
    mx, my = (x1 + x2) / 2, (y1 + y2) / 2
    dx, dy = x2 - x1, y2 - y1
    return f"M{x1},{y1} Q{mx - dy * bend:.1f},{my + dx * bend:.1f} {x2},{y2}"


def project(places, node_dir):
    lons = [PLACES[c][0] for c in places if c in PLACES] or [-20, 40]
    lats = [PLACES[c][1] for c in places if c in PLACES] or [0, 50]
    box = [[max(-180, min(lons) - 22), max(-58, min(lats) - 16)], [min(180, max(lons) + 22), min(80, max(lats) + 14)]]
    ask = {"width": W, "height": H, "box": box, "points": {c: list(PLACES[c]) for c in places if c in PLACES},
           "find": {c: NATURAL_EARTH.get(c, c) for c in places if c not in PLACES}}
    node = shutil.which("node")
    if not node:
        raise SystemExit("node is needed to draw the map outline")
    return json.loads(subprocess.run([node, str(ROOT / "docs/source/project_map.mjs")], input=json.dumps(ask),  # nosec B603
                                     capture_output=True, text=True, check=True, cwd=node_dir).stdout)


def main(node_dir, parties_path):
    parties, problems = dm.load_parties(parties_path)
    if problems:
        raise SystemExit(f"the sample has problems: {problems}")
    sectors, sector_problems = sp.load_sectors(parties_path)
    if sector_problems:
        raise SystemExit(f"the sample has sector problems: {sector_problems}")
    out = dl.build(parties, problems, today=DAY, sectors=sectors)
    if dl.tampered(out):
        raise SystemExit("the layers record does not check out")
    routes = dm.build({}, parties)["routes"]
    places = [c["country"] for c in out["countries"]]
    geo = project(places, node_dir)
    pt = geo["points"]
    missing = [c for c in places if c not in pt]
    buyer, room = out["parties"]["buyer"], out["parties"]["data_room"]

    tabs, groups, cards_html = [], [], []
    for layer in out["layers"]:
        lid = layer["id"]
        state = "on" if layer["built"] else "off"
        tabs.append(f'<button class="tab {state}" data-go="{lid}" data-layer-status="{lid}|{layer["status"]}">'
                    f'<b>{html.escape(layer["name"])}</b><span>{"switch on" if layer["built"] else "not yet built"}</span>'
                    "</button>")
        parts = []
        if lid == "data":  # the routes themselves, coloured by their own rule
            for i, r in enumerate(x for x in routes if x["kind"] in ("due diligence", "data room") and x["from"] in pt
                                  and x["to"] in pt and x["from"] != x["to"]):
                dash = r["kind"] == "data room"
                d = arc(pt[r["from"]], pt[r["to"]], (0.22 if dash else 0.12) * (1 if i % 2 else -1))
                parts.append(f'<path class="arc {dl.DATA_COLOUR[r["status"]]}{" dash" if dash else ""}" d="{d}"/>')
        for c in out["countries"]:
            if c["country"] not in pt:
                continue
            x, y = pt[c["country"]]
            cell = c["layers"][lid]
            hub = " ring" if c["country"] in (buyer, room) else ""
            parts.append(f'<circle class="mk {cell["colour"]}{hub}" cx="{x}" cy="{y}" r="7.5" '
                         f'data-cell="{html.escape(c["country"])}|{lid}|{cell["colour"]}"/>')
        groups.append(f'<g class="L L-{lid}">{"".join(parts)}</g>')
        cards = []
        for c in out["countries"]:
            cell = c["layers"][lid]
            role = "; ".join(c["roles"])
            cards.append(f'<div class="card {cell["colour"]}"><span class="where">{html.escape(c["country"])}</span>'
                         f'<em>{html.escape(role)}</em><div class="ln {cell["colour"]}"><i></i>'
                         f'<span>{html.escape(cell["words"])}</span></div></div>')
        banner = "" if layer["built"] else (
            f'<p class="banner">{html.escape(layer["name"])} is not built yet, so every country shows grey: '
            "not yet checked, never clean. It joins the map when its rule books are built.</p>")
        cards_html.append(f'<div class="L L-{lid}">{banner}<div class="cards">{"".join(cards)}</div>'
                          + ("" if not layer["built"] else f'<p class="from">From {html.escape(layer["source"])}.</p>')
                          + "</div>")
    labels = []
    for c in places:
        if c in pt:
            dx, dy = LABEL.get(c, (12, 4))
            anchor = "end" if dx < 0 else "middle" if dx == 0 else "start"
            labels.append(f'<text class="lab" x="{pt[c][0] + dx}" y="{pt[c][1] + dy}" text-anchor="{anchor}">'
                          f'{html.escape(c)}</text>')
    stop_red = sum(c["layers"]["stoppers"]["colour"] == "red" for c in out["countries"])
    data_red = sum(c["layers"]["data"]["colour"] == "red" for c in out["countries"])
    ai_red = sum(c["layers"]["ai"]["colour"] == "red" for c in out["countries"])
    tech_red = sum(c["layers"]["tech"]["colour"] == "red" for c in out["countries"])
    staff_red = sum(c["layers"]["employment"]["colour"] == "red" for c in out["countries"])
    crime_red = sum(c["layers"]["sanctions"]["colour"] == "red" for c in out["countries"])
    local = [c["country"] for c in out["countries"] if c["layers"]["stoppers"]["status"] == "no rule book"]
    n = len(out["countries"])
    sample = parties_path.relative_to(ROOT) if parties_path.is_relative_to(ROOT) else parties_path.name
    page = TEMPLATE.format(
        n=n, buyer_in=html.escape(dm._in(buyer)), stop_red=stop_red, data_red=data_red, ai_red=ai_red,
        tech_red=tech_red, staff_red=staff_red, crime_red=crime_red,
        target=html.escape(f"a group headed in {dm._in(out['parties']['seller'])} with {len(out['entities'])} companies"
                           if out["entities"] else f"a seller in {dm._in(out['parties']['seller'])}"),
        tabs="".join(tabs), groups="".join(groups), cards="".join(cards_html), W=W, H=H, land=geo["land"],
        grat=geo["grat"], labels="".join(labels),
        missing=("" if not missing else f'<p class="from">Not drawn (no outline to place it on), listed here so it is '
                 f'never dropped: {html.escape(", ".join(missing))}.</p>'),
        local=html.escape(", ".join(local) or "none here"), sample=html.escape(str(sample)))
    OUT.write_text(page, encoding="utf-8")
    print(f"{OUT.relative_to(ROOT)}: {n} countries, {stop_red} red for deal-stoppers, {data_red} red for data; "
          f"not drawn: {missing or 'none'}")


TEMPLATE = """<!DOCTYPE html>
<html lang="en-GB"><head><meta charset="utf-8"><link rel="stylesheet" href="story.css">
<!-- Written by docs/source/make_deal_layers.py from the code's own output: do not edit by hand. -->
<style>
  .tabs{{display:grid;grid-template-columns:repeat(6,1fr);gap:8px;margin-top:22px}}
  .tab{{font:inherit;text-align:left;background:var(--navy2);border:1px solid var(--line);border-top:3px solid var(--teal);
    color:var(--paper);padding:9px 11px 8px;cursor:pointer}}
  .tab b{{display:block;font-size:13.5px;font-weight:600}} .tab span{{font-size:11.5px;color:var(--muted)}}
  .tab.off{{border-top:3px dashed var(--muted);background:transparent}} .tab.off b{{color:var(--muted)}}
  body[data-layer="data"] .tab[data-go="data"], body[data-layer="stoppers"] .tab[data-go="stoppers"],
  body[data-layer="ai"] .tab[data-go="ai"], body[data-layer="tech"] .tab[data-go="tech"],
  body[data-layer="employment"] .tab[data-go="employment"], body[data-layer="sanctions"] .tab[data-go="sanctions"]
    {{outline:2px solid var(--teal);outline-offset:2px}}
  .L{{display:none}}
  body[data-layer="data"] .L-data, body[data-layer="stoppers"] .L-stoppers, body[data-layer="ai"] .L-ai,
  body[data-layer="tech"] .L-tech, body[data-layer="employment"] .L-employment, body[data-layer="sanctions"] .L-sanctions
    {{display:block}}
  svg .L{{display:none}}
  body[data-layer="data"] svg .L-data, body[data-layer="stoppers"] svg .L-stoppers, body[data-layer="ai"] svg .L-ai,
  body[data-layer="tech"] svg .L-tech, body[data-layer="employment"] svg .L-employment,
  body[data-layer="sanctions"] svg .L-sanctions{{display:inline}}
  .mapbox{{margin-top:12px;background:var(--navy3);border:1px solid var(--line);padding:8px 10px 4px}}
  .mapbox svg{{display:block;width:100%;height:auto}}
  .land{{fill:#1B3456;stroke:#2A4468;stroke-width:.6}} .grat{{fill:none;stroke:#13294A;stroke-width:.6}}
  .arc{{fill:none;stroke-width:2.2;stroke-linecap:round;opacity:.9}} .arc.dash{{stroke-width:1.6;stroke-dasharray:5 4}}
  .arc.red{{stroke:var(--red)}} .arc.amber{{stroke:var(--amber)}} .arc.green{{stroke:var(--green)}}
  .mk{{stroke:var(--navy);stroke-width:2}} .mk.red{{fill:var(--red)}} .mk.amber{{fill:var(--amber)}}
  .mk.green{{fill:var(--green)}} .mk.hub{{fill:var(--paper)}} .mk.grey{{fill:#5B6880}}
  .mk.ring{{stroke:var(--teal);stroke-width:2.5}}
  .lab{{font:600 13px "DM Sans",sans-serif;fill:var(--paper)}}
  .key{{display:flex;gap:22px;font-size:12.5px;color:var(--muted);margin-top:10px;align-items:center;flex-wrap:wrap}}
  .key span{{display:inline-flex;align-items:center;gap:7px}}
  .key b{{display:inline-block;width:10px;height:10px;border-radius:50%}}
  .key b.red{{background:var(--red)}} .key b.amber{{background:var(--amber)}} .key b.green{{background:var(--green)}}
  .key b.hub{{background:var(--paper);box-shadow:0 0 0 2px var(--teal)}} .key b.grey{{background:#5B6880}}
  .cards{{display:grid;grid-template-columns:repeat(5,1fr);gap:9px;margin-top:14px}}
  .card{{background:var(--navy2);border:1px solid var(--line);border-top:3px solid var(--green);padding:8px 10px 8px}}
  .card.red{{border-top-color:var(--red)}} .card.amber{{border-top-color:var(--amber)}}
  .card.hub{{border-top-color:var(--paper)}} .card.grey{{border-top:3px dashed #5B6880}}
  .card .where{{font:600 11.5px "DM Sans",sans-serif;letter-spacing:.08em;text-transform:uppercase;color:var(--teal)}}
  .card em{{display:block;font-style:normal;font-size:11px;color:var(--muted);margin:2px 0 5px;line-height:1.3}}
  .ln{{display:flex;gap:7px;align-items:baseline;font-size:12px;line-height:1.35;color:var(--paper)}}
  .ln i{{flex:none;width:8px;height:8px;border-radius:50%;transform:translateY(-1px)}}
  .ln.red i{{background:var(--red)}} .ln.amber i{{background:var(--amber)}} .ln.green i{{background:var(--green)}}
  .ln.hub i{{background:var(--paper)}} .ln.grey i{{background:#5B6880}}
  .banner{{margin-top:14px;font-size:13.5px;color:var(--paper);border-left:3px dashed #5B6880;padding:6px 12px}}
  .from{{font-size:12px;color:var(--muted);margin-top:8px}}
  .how{{display:grid;grid-template-columns:1fr 1fr 1fr;gap:16px;margin-top:18px}}
  .how div{{border-top:1px solid var(--line);padding-top:10px}}
  .how b{{display:block;font-size:13.5px;margin-bottom:4px;color:var(--paper)}} .how b.gold{{color:var(--gold)}}
  .how p{{font-size:12.3px;line-height:1.45;color:var(--muted)}}
  .src{{font-size:12px;color:var(--muted);margin-top:14px;line-height:1.55}}
</style></head>
<body data-layer="stoppers">
  <div class="rule"></div>
  <div class="eyebrow">The layered deal map · a buyer in {buyer_in}, {n} countries</div>
  <h1>One deal, switchable layers: {stop_red} of {n} countries list a rule that, where it applies, holds completion; {data_red} send data on a route that needs a safeguard first</h1>
  <p class="lede"><b>The map follows the deal you load, whoever is buying.</b> Here a fictional buyer in {buyer_in} takes
    {target}. Switch between where personal data flows, what can stop the deal, AI law, tech and cyber law,
    employment and pensions, and sanctions and anti-bribery: {ai_red} countries have binding AI rules in force,
    {tech_red} keep some data in the country, {staff_red} have staff rules that apply where triggered, and {crime_red}
    are on a FATF list or score below 50 for corruption. General Counsel decides.</p>
  <div class="tabs">{tabs}</div>
  <div class="mapbox"><svg viewBox="0 0 {W} {H}" xmlns="http://www.w3.org/2000/svg"><path class="grat" d="{grat}"/><path class="land" d="{land}"/>{groups}{labels}</svg></div>
  <div class="key"><span><b class="red"></b>Data: needs a safeguard first. Deal-stoppers: a rule can hold completion.
    AI: binding rules in force. Tech: some data must stay. Staff: rules apply where triggered. Sanctions and bribery: on a FATF list
    or scoring below 50 (a signal about the country)</span>
    <span><b class="amber"></b>A person checks: in part, allowed for now, listed, or local counsel</span>
    <span><b class="green"></b>Data: covered</span><span><b class="hub"></b>The buyer or the data room (none of the group's staff)</span>
    <span><b class="grey"></b>Layer not built yet: not checked</span></div>
  {missing}
  {cards}
  <div class="how">
    <div><b>The map follows the deal</b><p>Any seller and buyer, UK, EU or US, read from the deal team's own settings,
      never from the seller. A country with no rule book yet ({local}) goes to local counsel, never dropped.</p></div>
    <div><b>Never shown as clean</b><p>Each country's data colour is its worst route out. Deal-stoppers are never green.
      Only the data layer can be green. A layer added later starts grey, and a record edited to soften a colour or drop
      a country is damage. Tested by attacks A38, A39, A40 and A41.</p></div>
    <div><b class="gold">A person decides</b><p>The code lists routes, rules, triggers, waiting periods and each
      country's AI, data and staff rules, each from the regulator, the statute or a named law firm. It never decides
      that a transfer is lawful, that a filing applies or that a law reaches the company's AI.</p></div>
  </div>
  <p class="src">Fictional sample: {sample}. Written by code from src/diligence/deal_layers.py, deal_map.py,
    filings.py, ai_books.py, tech_books.py, employment_books.py, crime_books.py and sector_packs.py; the AI, tech, pension, crime and UK sector
    books read on 11 Dec 2026, each with its own sources (FATF lists as at 30 October 2026; Transparency
    International's 2025 Corruption Perceptions Index). US rules read on 11 Dec 2026: CFIUS (Treasury, 31 CFR Part 800), HSR (15 USC 18a; FTC), WARN
    (29 USC 2101; Department of Labor), ITAR 122.4, the outbound rule (31 CFR Part 850) and the DOJ Data Security
    Program (28 CFR Part 202). Map outline: Natural Earth (public domain). Not legal advice.</p>
  <script>
    document.querySelectorAll(".tab").forEach(t => t.addEventListener("click", () => {{ document.body.dataset.layer = t.dataset.go; }}));
    if (location.hash.slice(1)) document.body.dataset.layer = location.hash.slice(1);
  </script>
</body></html>
"""

if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else ".", Path(sys.argv[2]).resolve() if len(sys.argv) > 2 else DEFAULT)
