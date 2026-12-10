"""Writes docs/source/dealmap_world.html: the fictional multinational seller's routes on a moving world map, straight
from the code's own output (src/diligence/deal_map.py), so the picture can never say something the code does not.

Run from the repository root: python3 docs/source/make_dealmap_world.py <folder with node_modules for project_map.mjs>
Then film it (Playwright stepping the page's animations) and shrink it, as for the other pictures.
"""
import html
import json
import shutil
import subprocess  # nosec B404: runs one fixed local script, no input from outside
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from src.diligence import deal_map as dm  # noqa: E402

PARTIES = ROOT / "data" / "deal_parties_multinational.yaml"
OUT = ROOT / "docs" / "source" / "dealmap_world.html"
W, H = 1000, 500
BOX = [[-58, -36], [150, 63]]
# a business centre in each country, for the dots (longitude, latitude)
PLACES = {"Netherlands": (4.9, 52.37), "Germany": (8.68, 50.11), "Switzerland": (8.54, 47.37),
          "Brazil": (-46.63, -23.55), "Nigeria": (3.38, 6.52), "Kenya": (36.82, -1.29),
          "South Africa": (28.05, -26.2), "India": (77.59, 12.97), "Singapore": (103.82, 1.35),
          "China": (121.47, 31.23), "Japan": (139.69, 35.69), dm.UK: (-0.13, 51.51), "Ireland": (-6.26, 53.35)}
ORDER = ("Netherlands", "Germany", "Switzerland", "Nigeria", "Kenya", "South Africa", "Brazil", "India", "Singapore",
         "China", "Japan")
LABEL = {"Nigeria": (0, 22), "Kenya": (14, 4), "South Africa": (14, 5), "Brazil": (14, 5), "India": (0, 24),
         "Singapore": (14, 5), "China": (14, 5), "Japan": (-14, -10)}
COLOUR = {dm.NEEDS_SAFEGUARD: "red", dm.ADEQUATE_IF: "amber", dm.UNKNOWN: "amber", dm.ALLOWED: "amber",
          dm.OUTSIDE: "amber", dm.ADEQUATE: "green", dm.INSIDE: "green"}
WORDS = {0: "no", 1: "one", 2: "two", 3: "three", 4: "four", 5: "five", 6: "six", 7: "seven", 8: "eight", 9: "nine",
         10: "ten", 11: "eleven"}
START, STEP = 1.0, 0.95


def arc(a, b, bend):
    (x1, y1), (x2, y2) = a, b
    mx, my = (x1 + x2) / 2, (y1 + y2) / 2
    dx, dy = x2 - x1, y2 - y1
    return f"M{x1},{y1} Q{mx - dy * bend:.1f},{my + dx * bend:.1f} {x2},{y2}"


def main(node_dir):
    parties, problems = dm.load_parties(PARTIES)
    if problems:
        raise SystemExit(f"the multinational sample has problems: {problems}")
    out = dm.build({}, parties)
    routes = {(r["kind"], r["from"]): r for r in out["routes"]}
    names = {e["country"]: e["name"] for e in parties["entities"]}
    if set(ORDER) != set(names):
        raise SystemExit("the picture's order must hold every group company")
    ask = {"width": W, "height": H, "box": BOX, "points": {k: list(v) for k, v in PLACES.items()}}
    node = shutil.which("node")
    if not node:
        raise SystemExit("node is needed to draw the map outline")
    geo = json.loads(subprocess.run([node, str(ROOT / "docs/source/project_map.mjs")], input=json.dumps(ask),  # nosec B603
                                    capture_output=True, text=True, check=True, cwd=node_dir).stdout)
    pt = geo["points"]
    buyer, room = pt[dm.UK], pt["Ireland"]

    masks, arcs, dots, cards, css = [], [], [], [], []
    for i, c in enumerate(ORDER):
        t = START + i * STEP
        dd, dr = routes[("due diligence", c)], routes[("data room", c)]
        bend = -0.14 if pt[c][0] > buyer[0] + 150 else 0.16 if pt[c][0] > buyer[0] else -0.18
        for k, (r, end, dash, delay) in enumerate(((dd, buyer, False, t), (dr, room, True, t + 0.3))):
            d = arc(pt[c], end, bend if not dash else bend * 1.6)
            masks.append(f'<mask id="m{i}{k}" maskUnits="userSpaceOnUse" x="0" y="0" width="{W}" height="{H}">'
                         f'<path class="draw" style="animation-delay:{delay:.2f}s" d="{d}" pathLength="1" fill="none" '
                         f'stroke="#fff" stroke-width="20" stroke-linecap="round"/></mask>')
            arcs.append(f'<path class="arc {COLOUR[r["status"]]}{" dash" if dash else ""}" mask="url(#m{i}{k})" d="{d}" '
                        f'data-route="{html.escape(r["kind"])}|{html.escape(r["from"])}|{html.escape(r["to"])}|'
                        f'{html.escape(r["status"])}"/>')
        x, y = pt[c]
        dots.append(f'<circle class="mk {COLOUR[dd["status"]]} pop" style="animation-delay:{t - 0.2:.2f}s" cx="{x}" '
                    f'cy="{y}" r="7"/>')
        if c in LABEL:
            lx, ly = LABEL[c]
            anchor = "end" if lx < 0 else "middle" if lx == 0 else "start"
            dots.append(f'<text class="lab pop" style="animation-delay:{t - 0.2:.2f}s" x="{x + lx}" y="{y + ly}" '
                        f'text-anchor="{anchor}">{html.escape(c)}</text>')
        book = dm.RULEBOOKS.get(c)
        law = book["law"] if book else dd["rule"]
        cards.append(f'<div class="card {COLOUR[dd["status"]]}" style="animation-delay:{t + 0.45:.2f}s">'
                     f'<span class="where">{html.escape(c)} · {html.escape(dm.REGION[c])}</span>'
                     f'<b>{html.escape(names[c])}</b>'
                     f'<div class="ln {COLOUR[dd["status"]]}"><i></i><span>Buyer: {html.escape(dd["short"])}</span></div>'
                     f'<div class="ln {COLOUR[dr["status"]]}"><i></i><span>Data room: {html.escape(dr["short"])}</span></div>'
                     f'<p>{html.escape(law)}</p></div>')
    to_buyer = [routes[("due diligence", c)]["status"] for c in ORDER]
    red = to_buyer.count(dm.NEEDS_SAFEGUARD)
    green = sum(s in (dm.ADEQUATE, dm.INSIDE) for s in to_buyer)
    amber = len(to_buyer) - red - green
    t = START + len(ORDER) * STEP
    cards.append(f'<div class="card sum" style="animation-delay:{t:.2f}s"><span class="where">To the UK buyer</span>'
                 f'<div class="tally"><span class="red">{red}</span><span class="amber">{amber}</span>'
                 f'<span class="green">{green}</span></div><p>need a safeguard · a person checks · covered. '
                 f'{len(out["steps"])} steps for General Counsel, in the pack.</p></div>')
    brazil = (routes[("due diligence", "Brazil")]["status"], routes[("data room", "Brazil")]["status"])
    if brazil != (dm.NEEDS_SAFEGUARD, dm.ADEQUATE):  # the lede's own claim, checked against the code
        raise SystemExit(f"the lede says Brazil is red to the buyer and green to the data room; the code says {brazil}")
    end = START + len(ORDER) * STEP + 0.6
    page = TEMPLATE.format(
        n=WORDS[len(ORDER)].capitalize(), n_low=WORDS[len(ORDER)], red=WORDS[red], W=W, H=H, masks="".join(masks), land=geo["land"],
        grat=geo["grat"], arcs="".join(arcs), dots="".join(dots), cards="\n    ".join(cards), end=f"{end:.2f}",
        bx=buyer[0], by=buyer[1], rx=room[0], ry=room[1])
    OUT.write_text(page, encoding="utf-8")
    print(f"{OUT.relative_to(ROOT)}: {len(arcs)} routes, {red} to the buyer need a safeguard; animation ends at {end:.2f}s")


TEMPLATE = """<!DOCTYPE html>
<html lang="en-GB"><head><meta charset="utf-8"><link rel="stylesheet" href="story.css">
<!-- Written by docs/source/make_dealmap_world.py from the code's own output: do not edit by hand. -->
<style>
  .mapbox{{margin-top:20px;background:var(--navy3);border:1px solid var(--line);padding:8px 10px 4px}}
  .mapbox svg{{display:block;width:100%;height:auto}}
  .land{{fill:#1B3456;stroke:#2A4468;stroke-width:.6}}
  .grat{{fill:none;stroke:#13294A;stroke-width:.6}}
  .arc{{fill:none;stroke-width:2.6;stroke-linecap:round;marker-end:url(#h)}}
  .arc.dash{{stroke-width:1.8;stroke-dasharray:5 4;opacity:.85}}
  .arc.red{{stroke:var(--red)}} .arc.amber{{stroke:var(--amber)}} .arc.green{{stroke:var(--green)}}
  .mk{{stroke:var(--navy);stroke-width:2}} .mk.red{{fill:var(--red)}} .mk.amber{{fill:var(--amber)}} .mk.green{{fill:var(--green)}}
  .pt{{fill:var(--paper);stroke:var(--navy);stroke-width:2}}
  .lab{{font:600 13.5px "DM Sans",sans-serif;fill:var(--paper)}} .hub{{font:600 13.5px "DM Sans",sans-serif;fill:var(--paper)}}
  .key{{display:flex;gap:26px;font-size:13px;color:var(--muted);margin-top:10px;align-items:center}}
  .key span{{display:inline-flex;align-items:center;gap:8px}}
  .key i{{display:inline-block;width:26px;height:0;border-top:3px solid var(--paper)}} .key i.dash{{border-top:2px dashed var(--paper)}}
  .key b{{display:inline-block;width:11px;height:11px;border-radius:50%}}
  .key b.red{{background:var(--red)}} .key b.amber{{background:var(--amber)}} .key b.green{{background:var(--green)}}
  .cards{{display:grid;grid-template-columns:repeat(4,1fr);gap:10px;margin-top:16px}}
  .card{{background:var(--navy2);border:1px solid var(--line);border-top:3px solid var(--green);padding:9px 11px 8px}}
  .card.red{{border-top-color:var(--red)}} .card.amber{{border-top-color:var(--amber)}}
  .card .where{{font:600 11.5px "DM Sans",sans-serif;letter-spacing:.08em;text-transform:uppercase;color:var(--teal)}}
  .card b{{display:block;font-size:13.5px;font-weight:600;margin:2px 0 5px;color:var(--paper)}}
  .ln{{display:flex;gap:7px;align-items:baseline;font-size:12px;line-height:1.35;color:var(--paper);margin-top:2px}}
  .ln i{{flex:none;width:8px;height:8px;border-radius:50%;transform:translateY(-1px)}}
  .ln.red i{{background:var(--red)}} .ln.amber i{{background:var(--amber)}} .ln.green i{{background:var(--green)}}
  .card p{{font-size:11.5px;color:var(--muted);margin-top:4px}}
  .card.sum{{border-top-color:var(--teal)}}
  .tally{{display:flex;gap:18px;margin:4px 0 0;font:600 34px "SS4",serif}}
  .tally .red{{color:var(--red)}} .tally .amber{{color:var(--amber)}} .tally .green{{color:var(--green)}}
  .how{{display:grid;grid-template-columns:1fr 1fr 1fr;gap:16px;margin-top:18px}}
  .how div{{border-top:1px solid var(--line);padding-top:10px}}
  .how b{{display:block;font-size:13.5px;margin-bottom:4px;color:var(--paper)}}
  .how p{{font-size:12.3px;line-height:1.45;color:var(--muted)}}
  .src{{font-size:12px;color:var(--muted);margin-top:14px;line-height:1.55}}

  .draw{{stroke-dasharray:1.2 2;stroke-dashoffset:1.2;animation:draw .9s ease-in-out forwards}}
  @keyframes draw{{to{{stroke-dashoffset:0}}}}
  .pop{{opacity:0;animation:pop .35s ease-out forwards}}
  @keyframes pop{{from{{opacity:0}}to{{opacity:1}}}}
  .mapbox{{opacity:0;animation:pop .6s ease-out .1s forwards}}
  .hubs{{opacity:0;animation:pop .4s ease-out .5s forwards}}
  .card,.how div{{opacity:0;animation:rise .45s ease-out forwards}}
  @keyframes rise{{from{{opacity:0;transform:translateY(8px)}}to{{opacity:1;transform:none}}}}
  .how div:nth-child(1){{animation-delay:{end}s}} .how div:nth-child(2){{animation-delay:{end}s}} .how div:nth-child(3){{animation-delay:{end}s}}
</style></head>
<body>
  <div class="rule"></div>
  <div class="eyebrow">The deal map · a multinational seller, country by country</div>
  <h1>{n} group companies, {n_low} countries: {red} need a safeguard before their people's data reaches the UK buyer</h1>
  <p class="lede"><b>A multinational deal moves personal data out of every country it touches.</b> Code maps each group
    company's own routes to the buyer and to the data room, and names that country's own rule. Brazil's data may go to the Irish data room, but needs a safeguard to reach the UK buyer. General Counsel decides.</p>

  <div class="mapbox"><svg viewBox="0 0 {W} {H}" xmlns="http://www.w3.org/2000/svg"><defs>{masks}<marker id="h" viewBox="0 0 10 10" refX="8" refY="5" markerWidth="5" markerHeight="5" orient="auto-start-reverse"><path d="M0,0 L10,5 L0,10 z" fill="context-stroke"/></marker></defs><path class="grat" d="{grat}"/><path class="land" d="{land}"/>{arcs}{dots}<g class="hubs"><circle class="pt" cx="{bx}" cy="{by}" r="7"/><circle class="pt" cx="{rx}" cy="{ry}" r="5.5"/><path d="M{bx},{by} l38,-34 h8" fill="none" stroke="#F2EFE8" stroke-width="1"/><text class="hub" x="{bx}" y="{by}" dx="50" dy="-30" text-anchor="start">Buyer (UK)</text><text class="hub" x="{rx}" y="{ry}" dx="-10" dy="10" text-anchor="end">Data room (Ireland)</text></g></svg></div>
  <div class="key"><span><i></i>To the buyer's reviewers</span><span><i class="dash"></i>To the data room</span>
    <span><b class="green"></b>Covered</span><span><b class="amber"></b>Allowed for now, or in part: a person checks</span>
    <span><b class="red"></b>Needs a safeguard, a filing or consent first</span></div>

  <div class="cards">
    {cards}
  </div>

  <div class="how">
    <div><b>Nine rule books, from each country's own law</b><p>Switzerland, Brazil, India, China, Singapore, Japan,
      South Africa, Nigeria and Kenya, read on 10 Dec 2026 from the regulator or statute, or a law firm's report of it, alongside the UK and EU lists. A seller anywhere else is
      outside this check, never given another country's rule.</p></div>
    <div><b>One country's yes is not another's</b><p>The EU finds Japan adequate; Switzerland does not. Japan
      recognises the EEA and the UK, nothing else. India's own transfer rule starts in May 2027, so it shows amber.</p></div>
    <div><b>Never guessed, never dropped</b><p>A group company in a place the map does not know is named as a problem.
      A record edited to drop, soften or redirect one company's route is treated as damaged. Tested by attack A35.</p></div>
  </div>

  <p class="src">Sources, read on 10 Dec 2026: Swiss Federal Office of Justice, Annex 1 to the Data Protection
    Ordinance, and FDPIC; ANPD Resolution CD/ANPD 32/2026 (Baker McKenzie) and the ANPD on Resolution 19/2024; Japan's PPC (Baker McKenzie,
    15 Jan 2026); Singapore PDPC, Transfer Limitation Obligation; Cyberspace Administration of China, 2024 provisions, and the PIPL (DigiChina translation);
    India's DPDP Act and Rules (Hogan Lovells); South Africa, POPIA sections 57 and 72 (CMS); Nigeria NDPC, GAID 2025;
    Kenya ODPC, Guidance Note on Cross-border Data Transfers. Map outline: Natural Earth (public domain). Fictional
    group. Not legal advice.</p>

  <div class="foot"><span>Fictional data. Code, not AI: no model call, no cost.<br>github.com/furtadozohra-byte/enterprise-ai-platform</span><span class="name">Zohra Furtado</span></div>
</body></html>
"""

if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else ".")
