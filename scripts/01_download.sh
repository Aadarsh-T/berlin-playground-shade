#!/usr/bin/env bash
# Entry 2 raw data download (Berlin GDI WFS, gdi.berlin.de). Re-runnable; skips files already present.
set -euo pipefail
cd "$(dirname "$0")/../data_raw"
W=https://gdi.berlin.de/services/wfs
Q="SERVICE=WFS&VERSION=2.0.0&REQUEST=GetFeature&OUTPUTFORMAT=application/json"
F="gisid,pflanzjahr,standalter,gattung,kronedurch,geom"
for layer in strassenbaeume anlagenbaeume; do
  for start in $(seq 0 50000 550000); do
    f=${layer}_$start.json
    [ -s "$f" ] || curl -sf --retry 3 -o "$f" "$W/baumbestand?$Q&TYPENAMES=baumbestand:$layer&COUNT=50000&STARTINDEX=$start&SORTBY=gisid&PROPERTYNAME=$F"
  done
done
[ -s spielplaetze.json ] || curl -sf -o spielplaetze.json "$W/gruenanlagen?$Q&TYPENAMES=gruenanlagen:spielplaetze"
[ -s ew2025.json ] || curl -sf -o ew2025.json "$W/ua_einwohnerdichte_2025?$Q&TYPENAMES=ua_einwohnerdichte_2025:ua_einwohnerdichte_2025"
[ -s lor.json ] || curl -sf -o lor.json "$W/lor_2021?$Q&TYPENAMES=lor_2021:a_lor_plr_2021"
[ -s klima_siedl.json ] || curl -sf -o klima_siedl.json "$W/ua_klimabewertung_2022?$Q&TYPENAMES=ua_klimabewertung_2022:bj_ua_phk_biokl_siedl_2022"
echo done
