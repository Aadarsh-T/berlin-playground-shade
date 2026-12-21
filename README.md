# Shade on the playground?

Tree canopy over Berlin's 1,886 public playgrounds, compared with the Umweltatlas bioclimate rating and with where children
under 10 live. Entry to the Berlin Open-Data-Ideenwettbewerb 2026/27. Open `story/index.html` (single file, works offline) or
`story/shade-on-the-playground.pdf`.

## Re-run (about 6 minutes)
    pip install geopandas
    scripts/01_download.sh             # Geoportal Berlin WFS -> data_raw/ (~350 MB, ~5 min)
    python3 scripts/02_analyse.py      # -> data_out/ (summary.json, playgrounds.csv, by_district.csv, districts.geojson)
    python3 scripts/03_build_story.py  # -> story/index.html
    node scripts/04_export_pdf.js      # -> story/*.pdf + screenshot (needs Playwright)

## Data (all open, Geoportal Berlin / daten.berlin.de)
- Grünanlagenbestand Berlin incl. öffentliche Spielplätze (WFS gruenanlagen:spielplaetze) - dl-de-zero-2.0
- Baumbestand Berlin, street + park trees (WFS baumbestand:strassenbaeume, :anlagenbaeume) - dl-de-zero-2.0
- Einwohnerdichte 2025 (Umweltatlas), age bands per block - CC BY 3.0 DE, "Amt für Statistik Berlin-Brandenburg / Einwohnerdichte 2025 (Umweltatlas)"
- Klimabewertungskarten 2022 (Umweltatlas), bioclimate of settlement areas (bj_ua_phk_biokl_siedl_2022) - dl-de-zero-2.0
- LOR 2021 planning areas - CC BY 3.0 DE, Amt für Statistik Berlin-Brandenburg

## Method in brief
Crowns = discs of the recorded crown diameter (missing for 32.5 % of trees: imputed by genus x age-class median; hold-out
MAE 2.2 m), union clipped to each playground polygon (trees inside or within 5 m). Children <10 from blocks whose interior
point is within 300 m. Heat = class of the nearest residential block. Limits: idealised crowns, building shade and shade sails
not covered, private playgrounds not in the register. See the Method section of the story.

## Licences
Code: MIT (LICENSE). Text and graphics: CC BY 4.0 (LICENSE-CONTENT.md). AI: Claude (Anthropic) helped write code and draft text;
the author decided question, data and method, spot-checked figures and approved the result.
