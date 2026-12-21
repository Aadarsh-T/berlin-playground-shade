"""Build the single-file, dependency-free data story story/index.html for entry 2 from data_out/.
Inline SVG only (no external scripts, fonts or tiles); every chart has a title, a text description and a data table."""
import csv, html, json, math, os, statistics as st
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent; OUT = ROOT / "data_out"; STORY = ROOT / "story"; STORY.mkdir(exist_ok=True)
REPO_URL = os.environ.get("BERLIN_REPO_URL2", "https://github.com/Aadarsh-T/berlin-playground-shade")
S = json.load(open(OUT / "summary.json"))
S10 = json.load(open(OUT / "sensitivity_buffer10_summary.json"))  # BUF=10 OUTDIR=... run of 02_analyse.py
P = list(csv.DictReader(open(OUT / "playgrounds.csv", encoding="utf-8")))
DIST = list(csv.DictReader(open(OUT / "by_district.csv", encoding="utf-8")))
GEO = json.load(open(OUT / "districts.geojson"))
f = lambda x, d=0: f"{float(x):,.{d}f}"; esc = html.escape; pct = lambda x, d=0: f(100 * float(x), d) + " %"
num = lambda r, k: float(r[k]) if r[k] not in ("", None) else None
HEAT = [(1, "favourable", "günstig"), (2, "less favourable", "weniger günstig"), (3, "unfavourable", "ungünstig"), (4, "very unfavourable", "sehr ungünstig")]
hc = {}
for h, en, de in HEAT:
    rs = [r for r in P if r["heat"] and float(r["heat"]) == h]
    hc[h] = dict(n=len(rs), med=st.median(float(r["canopy_share"]) for r in rs), low=sum(r["low_shade"] == "True" for r in rs) / len(rs))

def table(rows, cols, cap, cls=""):
    h = [f'<table class="{cls}"><caption>{cap}</caption><thead><tr>' + "".join(f'<th scope="col">{c[0]}</th>' for c in cols) + "</tr></thead><tbody>"]
    h += ["<tr>" + "".join(f"<td>{c[1](r)}</td>" for c in cols) + "</tr>" for r in rows]
    return "".join(h) + "</tbody></table>"

def hbars(items, title, tid, unit_fmt, mx=None):
    """items: list of (label, sublabel, value 0..1)."""
    W, row, left = 640, 34, 210; mx = mx or max(v for _, _, v in items) * 1.15
    sc = lambda v: (W - left - 70) * v / mx
    out = [f'<svg viewBox="0 0 {W} {row*len(items)+20}" role="img" aria-labelledby="{tid}t {tid}d" class="chart">', f'<title id="{tid}t">{esc(title)}</title>',
           f'<desc id="{tid}d">' + "; ".join(f"{esc(l)}: {unit_fmt(v)}" for l, _, v in items) + "</desc>"]
    for i, (l, sub, v) in enumerate(items):
        y = 10 + i * row
        out += [f'<text x="{left-10}" y="{y+17}" text-anchor="end" class="lbl">{esc(l)}{(" <tspan class=sub>"+esc(sub)+"</tspan>") if sub else ""}</text>',
                f'<rect x="{left}" y="{y+4}" width="{sc(v):.1f}" height="20" class="b-all"/>', f'<text x="{left+sc(v)+6:.1f}" y="{y+19}" class="val">{unit_fmt(v)}</text>']
    return "\n".join(out + ["</svg>"])

def dotmap():
    W, H = 640, 520; xs, ys = [], []
    def walk(c):
        if isinstance(c[0], (int, float)): xs.append(c[0]); ys.append(c[1])
        else: [walk(k) for k in c]
    for ft in GEO["features"]: walk(ft["geometry"]["coordinates"])
    k = math.cos(math.radians(52.5)); x0, x1, y0, y1 = min(xs), max(xs), min(ys), max(ys)
    s = min((W - 20) / ((x1 - x0) * k), (H - 20) / (y1 - y0)); T = lambda x, y: (10 + (x - x0) * k * s, 10 + (y1 - y) * s)
    out = [f'<svg viewBox="0 0 {W} {H+40}" role="img" aria-labelledby="m1t m1d" class="chart map">',
           '<title id="m1t">Map of Berlin\'s public playgrounds by tree canopy share; dot size = children under 10 living within 300 m</title>',
           f'<desc id="m1d">{S["n_low_shade"]} of {S["playgrounds"]} playgrounds have less than 10 % canopy (orange). They cluster in the outer districts, especially Spandau, Marzahn-Hellersdorf and Treptow-Köpenick. The priority table below lists the top 20.</desc>']
    for ft in GEO["features"]:
        g = ft["geometry"]; polys = g["coordinates"] if g["type"] == "MultiPolygon" else [g["coordinates"]]
        d = " ".join("M" + " L".join("%.1f,%.1f" % T(*pt[:2]) for pt in ring) + "Z" for poly in polys for ring in poly)
        out.append(f'<path d="{d}" class="area"><title>{esc(ft["properties"]["bez"][5:])}</title></path>')
    for r in sorted(P, key=lambda r: -float(r["kids300"])):
        x, y = T(float(r["lon"]), float(r["lat"])); c = float(r["canopy_share"])
        cls = "d-low" if c < 0.1 else ("d-mid" if c < 0.25 else "d-high"); rad = 1.5 + math.sqrt(float(r["kids300"])) / 8
        out.append(f'<circle cx="{x:.1f}" cy="{y:.1f}" r="{rad:.1f}" class="{cls}"><title>{esc(r["namenr"])} ({esc(r["bezirkname"])}): canopy {pct(c)}, {f(r["kids300"])} children &lt;10 within 300 m</title></circle>')
    for i, (cls, lab) in enumerate([("d-low", "under 10 % canopy"), ("d-mid", "10-25 %"), ("d-high", "25 % or more")]):
        out.append(f'<circle cx="{26+i*170}" cy="{H+15}" r="6" class="{cls}"/><text x="{38+i*170}" y="{H+20}" class="sub">{lab}</text>')
    return "\n".join(out + ["</svg>"])

dec = [(int(float(k)), v) for k, v in S["canopy_median_by_build_decade"].items()]
dist_sorted = sorted(DIST, key=lambda r: float(r["canopy_share"]))
top = P[:20]
pcols = [("Playground", lambda r: esc(r["namenr"])), ("District", lambda r: esc(r["bezirkname"])), ("Planning area", lambda r: esc(r["plr_name"])),
         ("Canopy", lambda r: pct(r["canopy_share"])), ("Trees", lambda r: f(r["n_trees"])), ("Children &lt;10 within 300 m", lambda r: f(r["kids300"])),
         ("Heat", lambda r: dict((h, en) for h, en, _ in HEAT).get(int(float(r["heat"])), "-") if r["heat"] else "-")]
kn = S["kids_nearest_playground_low_shade"]; knh = S["kids_nearest_playground_low_shade_and_hot"]
page = f"""<!doctype html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Shade on the playground?</title>
<meta name="description" content="Tree canopy over Berlin's {S['playgrounds']:,} public playgrounds, compared with heat and where young children live.">
<style>
:root{{--bg:#fdfdfc;--fg:#1d1d1f;--mut:#555;--line:#ddd;--all:#3b6e8f;--low:#d55e00;--mid:#e6b33d;--high:#0f7b5f;--acc:#54278f;--card:#f3f4f6;--land:#eceae4}}
@media (prefers-color-scheme:dark){{:root:not([data-theme=light]){{--bg:#16181b;--fg:#ececec;--mut:#b3b3b3;--line:#3a3d42;--all:#7fb3d5;--low:#ff8c42;--mid:#f0d070;--high:#4fd1a5;--acc:#c5b3ff;--card:#22252a;--land:#2a2d31}}}}
body{{background:var(--bg);color:var(--fg);font:17px/1.6 system-ui,-apple-system,"Segoe UI",sans-serif;margin:0}}
main{{max-width:760px;margin:0 auto;padding:24px 16px 64px}} h1{{font-size:2rem;line-height:1.2;margin:.2em 0}} h2{{margin-top:2.2em;font-size:1.35rem}}
.lead{{font-size:1.15rem;color:var(--mut)}} a{{color:var(--acc)}} a:focus,summary:focus,input:focus{{outline:3px solid var(--low);outline-offset:2px}}
.kpis{{display:grid;grid-template-columns:repeat(auto-fit,minmax(160px,1fr));gap:12px;margin:24px 0}} .kpi{{background:var(--card);border-radius:10px;padding:12px 14px}}
.kpi b{{display:block;font-size:1.6rem}} .kpi span{{font-size:.9rem;color:var(--mut)}}
.chart{{width:100%;height:auto;margin:8px 0}} .chart text{{fill:var(--fg);font-size:13px}} .chart .sub{{fill:var(--mut);font-size:11.5px}} .lbl,.val{{font-weight:600}}
.b-all{{fill:var(--all)}} .map .area{{fill:var(--land);stroke:var(--mut);stroke-width:.6}} .d-low{{fill:var(--low)}} .d-mid{{fill:var(--mid)}} .d-high{{fill:var(--high)}} circle{{fill-opacity:.8;stroke:var(--bg);stroke-width:.4}}
table{{border-collapse:collapse;width:100%;font-size:.88rem;margin:12px 0}} caption{{text-align:left;font-weight:600;padding:6px 0}}
th,td{{border-bottom:1px solid var(--line);padding:6px 4px;text-align:right}} th:nth-child(-n+3),td:nth-child(-n+3){{text-align:left}}
.scroll{{overflow-x:auto}} details{{margin:16px 0}} summary{{cursor:pointer;font-weight:600}} input{{font:inherit;padding:4px 8px;border:1px solid var(--mut);border-radius:6px;background:var(--bg);color:var(--fg)}}
.note{{background:var(--card);border-left:4px solid var(--low);padding:10px 14px;border-radius:6px}} footer{{margin-top:48px;font-size:.85rem;color:var(--mut)}}
@media print{{svg,tr,.kpis,.kpi,.note{{break-inside:avoid}} h2{{break-after:avoid}} .map{{break-before:page}}}}
</style></head><body><main>
<p class="lead"><small>Berlin Open Data story &middot; data from daten.berlin.de / Geoportal Berlin, retrieved December 2026</small></p>
<h1>Shade on the playground?</h1>
<p class="lead">How much tree canopy covers Berlin's {S['playgrounds']:,} public playgrounds, and does it follow the summer heat and the children?</p>
<p lang="de" class="lead"><small>Kurzfassung: Berlins öffentliche Spielplätze sind im Mittel zu {pct(S['canopy_share_median'])} von Baumkronen überschirmt. Spielplätze in Hitzequartieren sind nicht schattiger als andere, und die Außenbezirke haben die schattenärmsten Spielplätze. Für rund {round(kn/1000):,}.000 Kinder unter 10 Jahren ist der nächste Spielplatz fast schattenlos (unter 10 % Kronendach).</small></p>
<div class="kpis">
<div class="kpi"><b>{pct(S['canopy_share_median'])}</b><span>median share of a playground covered by tree crowns</span></div>
<div class="kpi"><b>{S['n_low_shade']:,}</b><span>playgrounds ({pct(S['n_low_shade']/S['playgrounds'])}) have under 10 % canopy; {S['n_no_tree']} have no tree at all</span></div>
<div class="kpi"><b>{f(kn)}</b><span>children under 10 whose nearest playground (within 300 m) has under 10 % canopy</span></div>
<div class="kpi"><b>{f(knh)}</b><span>of them have that nearest playground in an area the city climate model rates unfavourable or very unfavourable</span></div>
</div>
<h2>1. The heat does not steer the shade</h2>
<p>We rated each playground by the Umweltatlas bioclimate class of the nearest residential block (Klimabewertung 2022: modelled felt temperature on a summer afternoon and night-time cooling). If shade were planned for heat, hot playgrounds would be shadier. They are not: the median canopy is about the same in every class, and roughly one playground in three has almost no shade, hot or not.</p>
{hbars([(en, "", hc[h]["med"]) for h, en, _ in HEAT], "Median canopy share of playgrounds by bioclimate class of the surrounding blocks", "c1", lambda v: pct(v, 1), 0.3)}
{table(HEAT, [("Bioclimate class", lambda t: esc(t[1]) + f' <span lang="de">({esc(t[2])})</span>'), ("Playgrounds", lambda t: f(hc[t[0]]['n'])), ("Median canopy", lambda t: pct(hc[t[0]]['med'], 1)), ("Under 10 % canopy", lambda t: pct(hc[t[0]]['low']))], "Playground canopy by bioclimate class")}
<h2>2. The outer districts have the least shaded playgrounds</h2>
<p>Usually the dense inner city is said to lack green. For playgrounds it is the other way round: in Mitte and Friedrichshain-Kreuzberg tree crowns cover about a third of the play area, in Spandau only {pct(dist_sorted[0]['canopy_share'])}. One possible reason, not tested here: many outer-district playgrounds lie in open spaces of large housing estates with young or few trees.</p>
{hbars([(r['bezirkname'], '', float(r['canopy_share'])) for r in dist_sorted], "Share of playground area under tree canopy, by district", "c2", lambda v: pct(v, 1), 0.4)}
<div class="scroll">{table(dist_sorted, [("District", lambda r: esc(r['bezirkname'])), ("Playgrounds", lambda r: f(r['playgrounds'])), ("Canopy share", lambda r: pct(r['canopy_share'], 1)), ("Under 10 % canopy", lambda r: f(r['low_shade'])), ("…and in a hot area", lambda r: f(r['hot_low'])), ("Children whose nearest playground is under 10 %", lambda r: f(r['kids_nearest_low_shade'] or 0))], "Districts")}</div>
<h2>3. Where shade would help the most children</h2>
<p>Each dot is a public playground; orange ones have under 10 % canopy, and larger dots have more children under 10 living within 300 m. The table ranks playgrounds by <i>children within 300 m &times; uncovered share</i>, weighted 1.5&times; in hot areas: a short list for tree planting or shade sails. A park can contain several separately registered play areas (Nauener Platz has three), and "0 %" means under 0.5 %.</p>
{dotmap()}
<div class="scroll">{table(top, pcols, "Top 20 playgrounds where shade would reach the most children")}</div>
<details><summary>Show all {len(P):,} playgrounds</summary><p><label for="q">Find a playground or neighbourhood: </label><input id="q" type="search" placeholder="e.g. Wedding, Nauener Platz" autocomplete="off"> <span id="qn" aria-live="polite"></span></p><div class="scroll">{table(P, pcols, "All public playgrounds (sorted by priority)", "all")}</div></details>
<h2>4. New playgrounds start without shade</h2>
<p>Playgrounds built in the 1960s and 70s now have a third of their area under crowns; those built since 2020 have {pct(S['canopy_median_by_build_decade'].get('2020.0', 0))}. Young trees take decades, so new and renovated playgrounds need shade planned from day one (large trees kept, fast-growing trees, sails).</p>
{hbars([(f"built {d}s", "", v) for d, v in dec], "Median canopy share by decade the playground was built", "c3", lambda v: pct(v, 1), 0.4)}
<h2>What this means for Berlin</h2>
<ul><li>Give the {S['n_hot_low_shade']} playgrounds that are both hot and nearly shadeless a place in the Hitzeaktionsplan and in the tree-planting rounds of the districts.</li>
<li>Outer districts (Spandau, Marzahn-Hellersdorf, Treptow-Köpenick) need the most catching up.</li>
<li>Record shade sails and shade structures in the playground register, so the gap can be tracked; all scripts re-run in minutes.</li></ul>
<h2>Method and sources</h2>
<p>Playground polygons (Grünanlagenbestand, public playgrounds, {S['playgrounds']:,}) were combined with all {f(S['trees'])} trees of the Baumbestand register (street and park trees). For trees inside a playground or within 5 m of its edge, crowns were drawn as discs of the recorded crown diameter and their union was clipped to the playground; canopy share = covered area / playground area. The crown diameter is missing (0) for {pct(1-S['crown_known_share'])} of trees; we filled it with the median of trees of the same genus and age class (hold-out test: mean error {S['imputation_holdout_mae_m']} m against a median crown of {S['imputation_holdout_median_crown_m']} m). With recorded crowns only, the median canopy would be {pct(S['canopy_share_median_known_only'], 1)} and {S['n_low_shade_known_only']} playgrounds would fall under 10 %, so the findings above are the conservative (shadier) reading. With a 10 m instead of 5 m search radius around playgrounds the results barely move (median {pct(S10['canopy_share_median'], 1)}, {S10['n_low_shade']} playgrounds under 10 %). Children under 10 per block (Einwohnerdichte 2025) were counted for blocks whose interior point lies within 300 m (straight line) of a playground; "nearest" counts each child once. Heat = bioclimate class of the nearest residential block (within 200 m). Limits: crowns are idealised discs, not measured canopy; trees further than 5 m outside a playground and building shadows are ignored; shade sails are not in any dataset; private and housing-company playgrounds are not in the register.</p>
<p>Data (Geoportal Berlin WFS, via daten.berlin.de, retrieved 21 Dec 2026): Grünanlagenbestand Berlin incl. öffentliche Spielplätze (dl-de-zero-2.0); <a href="https://daten.berlin.de/datensaetze/baumbestand-berlin-wfs-48ad3a23">Baumbestand Berlin [WFS]</a> (dl-de-zero-2.0); <a href="https://daten.berlin.de/datensaetze/einwohnerdichte-2025-umweltatlas-wfs-b2654f6b">Einwohnerdichte 2025 (Umweltatlas) [WFS]</a> (CC BY 3.0 DE, "Amt f&uuml;r Statistik Berlin-Brandenburg / Einwohnerdichte 2025 (Umweltatlas)"); <a href="https://www.berlin.de/umweltatlas/klima/klimabewertung/2022/einleitung/">Klimabewertungskarten 2022 (Umweltatlas)</a> (dl-de-zero-2.0); <a href="https://daten.berlin.de/datensaetze/lebensweltlich-orientierte-raume-lor-01-01-2021-wfs-34c86848">LOR 2021 [WFS]</a> (CC BY 3.0 DE). Tools: Python (geopandas, pandas, shapely), headless Chromium for the PDF.
AI: Claude (Anthropic) was used to write code and draft text; the question, data choice and method were decided by the author, who spot-checked figures against the raw data and approved the final text and design; all figures are computed by the published scripts.</p>
<footer>Text and graphics: CC BY 4.0. Code: MIT. Source code and re-run instructions: <a href="{REPO_URL}">{REPO_URL}</a></footer>
</main>
<script>
(function(){{var q=document.getElementById('q'),n=document.getElementById('qn'),rows=document.querySelectorAll('table.all tbody tr');
q.addEventListener('input',function(){{var v=q.value.trim().toLowerCase(),k=0;rows.forEach(function(r){{var m=!v||r.textContent.toLowerCase().indexOf(v)>=0;r.hidden=!m;if(m)k++;}});n.textContent=v?k+' matching playgrounds':'';}});}})();
</script></body></html>"""
(STORY / "index.html").write_text(page, encoding="utf-8"); print("wrote", len(page) // 1024, "KB")
