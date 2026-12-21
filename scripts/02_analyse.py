"""Entry 2 - Shade on Berlin's public playgrounds. Reads data_raw/, writes data_out/.
Steps: (1) load ~960k trees, impute missing crown diameters (genus x age class median of trees with a known crown);
(2) per playground: trees inside/within 5 m, canopy share = union of crown discs clipped to the playground polygon;
(3) children <10 living in blocks whose representative point is within 300 m; (4) heat rating of the nearest settlement block;
(5) priority ranking and district / planning-area aggregates."""
import geopandas as gpd, pandas as pd, numpy as np, glob, json, os
D = os.path.join(os.path.dirname(__file__), '..'); R = f'{D}/data_raw'; O = os.environ.get('OUTDIR', f'{D}/data_out')
BUF = float(os.environ.get('BUF', 5))  # tree search buffer around playgrounds (m); sensitivity: BUF=10
os.makedirs(O, exist_ok=True)
S = {'buffer_m': BUF}
# ---- 1 trees + crown imputation
parts = []
for f in sorted(glob.glob(f'{R}/*baeume_*.json')):
    if os.path.getsize(f) < 2000: continue  # empty page past the end of the layer
    g = gpd.read_file(f)
    if len(g): g['layer'] = os.path.basename(f).split('_')[0]; parts.append(g)
t = pd.concat(parts, ignore_index=True).drop_duplicates('gisid')
t = gpd.GeoDataFrame(t, geometry='geometry', crs=parts[0].crs).to_crs(25833)
for c in ['kronedurch', 'pflanzjahr', 'standalter']: t[c] = pd.to_numeric(t[c], errors='coerce')
t['age'] = t.standalter.where(t.standalter > 0, 2025 - t.pflanzjahr.where(t.pflanzjahr > 1700))
t['ageclass'] = pd.cut(t.age, [-1, 10, 20, 40, 60, 500], labels=['0-10', '10-20', '20-40', '40-60', '60+']).astype(str)
t['genus'] = t.gattung.fillna('').str.upper().str.strip().replace('', 'UNBEKANNT')
known = (t.kronedurch > 0) & (t.kronedurch < 40)
S['trees'] = int(len(t)); S['trees_by_layer'] = t.layer.value_counts().to_dict()
S['crown_known_share'] = round(float(known.mean()), 4)
S['crown_known_share_by_layer'] = t.groupby('layer').apply(lambda d: round(float(((d.kronedurch > 0) & (d.kronedurch < 40)).mean()), 4)).to_dict()
k = t[known]
m_ga = k.groupby(['genus', 'ageclass']).kronedurch.agg(['median', 'size']); m_ga = m_ga[m_ga['size'] >= 20]['median']
m_g = k.groupby('genus').kronedurch.agg(['median', 'size']); m_g = m_g[m_g['size'] >= 20]['median']
m_a = k.groupby('ageclass').kronedurch.median(); m_all = float(k.kronedurch.median())
t['crown'] = t.kronedurch.where(known); t['crown_src'] = np.where(known, 'known', '')
for name, fill in [('genus_age', pd.Series([m_ga.get((g, a), np.nan) for g, a in zip(t.genus, t.ageclass)], index=t.index)),
                   ('genus', t.genus.map(m_g)), ('age', t.ageclass.map(m_a)), ('global', pd.Series(m_all, index=t.index))]:
    sel = t.crown.isna() & fill.notna(); t.loc[sel, 'crown'] = fill[sel]; t.loc[sel, 'crown_src'] = name
S['crown_imputed_by'] = t.crown_src.value_counts().to_dict()
# hold-out check of the imputation: hide 10 % of known crowns, impute with the genus x age medians, report MAE
rng = np.random.default_rng(1); ho = k.sample(frac=0.1, random_state=1)
pred = pd.Series([m_ga.get((g, a), m_g.get(g, m_a.get(a, m_all))) for g, a in zip(ho.genus, ho.ageclass)], index=ho.index)
S['imputation_holdout_mae_m'] = round(float((pred - ho.kronedurch).abs().mean()), 2)
S['imputation_holdout_median_crown_m'] = round(float(ho.kronedurch.median()), 1)
# ---- 2 playgrounds
sp = gpd.read_file(f'{R}/spielplaetze.json').to_crs(25833)
sp['area_m2'] = sp.geometry.area
j = gpd.sjoin(t[['gisid', 'crown', 'crown_src', 'geometry']], sp[['pitid', 'geometry']].assign(geometry=sp.buffer(BUF)), predicate='within')
g = j.groupby('pitid').agg(n_trees=('gisid', 'nunique'), share_imputed=('crown_src', lambda s: float((s != 'known').mean())))
sp = sp.merge(g, on='pitid', how='left').fillna({'n_trees': 0})
def canopy(jj):
    jj = jj.copy(); jj['geometry'] = jj.buffer(jj.crown / 2); disc = jj.dissolve(by='pitid')
    x = sp[['pitid', 'geometry']].merge(disc[['geometry']].rename(columns={'geometry': 'cg'}), left_on='pitid', right_index=True)
    return pd.Series([a.intersection(b).area for a, b in zip(x.geometry, x.cg)], index=x.pitid)
sp['canopy_m2'] = sp.pitid.map(canopy(j)).fillna(0)
sp['canopy_known_only_m2'] = sp.pitid.map(canopy(j[j.crown_src == 'known'])).fillna(0)
sp['canopy_share'] = (sp.canopy_m2 / sp.area_m2).clip(0, 1)
sp['canopy_share_known_only'] = (sp.canopy_known_only_m2 / sp.area_m2).clip(0, 1)
# ---- 3 children <10 within 300 m (block representative points)
ew = gpd.read_file(f'{R}/ew2025.json').to_crs(25833)
for c in ['ew2025', 'alter_u6', 'alter_6_u10']: ew[c] = pd.to_numeric(ew[c], errors='coerce').fillna(0)
ew['kids'] = ew.alter_u6 + ew.alter_6_u10
pt = ew[ew.kids > 0].copy(); pt['geometry'] = pt.representative_point()
kk = gpd.sjoin(pt[['kids', 'geometry']], sp[['pitid', 'geometry']].assign(geometry=sp.buffer(300)), predicate='within')
sp['kids300'] = sp.pitid.map(kk.groupby('pitid').kids.sum()).fillna(0)
# ---- 4 heat: nearest settlement block bioclimate rating phk_gesamt (text classes, Umweltatlas Klimabewertung 2022) -> 1..4
kl = gpd.read_file(f'{R}/klima_siedl.json').to_crs(25833)
HEAT = {'sehr günstig': 0, 'günstig': 1, 'weniger günstig': 2, 'ungünstig': 3, 'sehr ungünstig': 4}
S['phk_raw_values'] = kl['phk_gesamt'].value_counts().to_dict()
kl['phk'] = kl['phk_gesamt'].astype(str).str.strip().str.lower().map(HEAT)
c = sp[['pitid', 'geometry']].copy(); c['geometry'] = c.representative_point()
nn = gpd.sjoin_nearest(c, kl[['phk', 'geometry']], max_distance=200, distance_col='d').drop_duplicates('pitid')
sp['heat'] = sp.pitid.map(nn.set_index('pitid').phk)
S['heat_values'] = sp.heat.value_counts(dropna=False).to_dict()
# ---- 5 ranking + aggregates
sp['low_shade'] = sp.canopy_share < 0.10
sp['hot'] = sp.heat >= 3
sp['priority'] = sp.kids300 * (1 - sp.canopy_share) * np.where(sp.hot, 1.5, 1.0)
lor = gpd.read_file(f'{R}/lor.json').to_crs(25833)
c2 = sp[['pitid']].assign(geometry=sp.representative_point()); c2 = gpd.GeoDataFrame(c2, crs=25833)
pa = gpd.sjoin(c2, lor[['plr_id', 'plr_name', 'geometry']], predicate='within').drop_duplicates('pitid').set_index('pitid')
sp['plr_id'] = sp.pitid.map(pa.plr_id); sp['plr_name'] = sp.pitid.map(pa.plr_name)
S['playgrounds'] = int(len(sp)); S['play_area_m2'] = round(float(sp.area_m2.sum()))
S['canopy_share_all_m2_weighted'] = round(float(sp.canopy_m2.sum() / sp.area_m2.sum()), 3)
S['canopy_share_median'] = round(float(sp.canopy_share.median()), 3)
S['canopy_share_median_known_only'] = round(float(sp.canopy_share_known_only.median()), 3)
S['n_no_tree'] = int((sp.n_trees == 0).sum()); S['n_low_shade'] = int(sp.low_shade.sum())
S['n_low_shade_known_only'] = int((sp.canopy_share_known_only < 0.10).sum())
S['n_hot'] = int(sp.hot.sum()); S['n_hot_low_shade'] = int((sp.hot & sp.low_shade).sum())
S['median_canopy_hot_vs_not'] = [round(float(sp[sp.hot].canopy_share.median()), 3), round(float(sp[~sp.hot & sp.heat.notna()].canopy_share.median()), 3)]
S['kids300_at_low_shade_overlapping'] = int(sp.loc[sp.low_shade, 'kids300'].sum())
# children whose NEAREST playground (within 300 m) is low-shade - non-overlapping count
nk = gpd.sjoin_nearest(pt[['kids', 'geometry']], sp[['pitid', 'low_shade', 'hot', 'geometry']], max_distance=300, distance_col='d')
nk = nk[~nk.index.duplicated()]
S['kids_lt10_total'] = int(ew.kids.sum()); S['kids_with_playground_300m'] = int(nk.kids.sum())
S['kids_nearest_playground_low_shade'] = int(nk.loc[nk.low_shade, 'kids'].sum())
S['kids_nearest_playground_low_shade_and_hot'] = int(nk.loc[nk.low_shade & nk.hot.fillna(False), 'kids'].sum())
# area-age: older playgrounds have more shade?
sp['baujahr'] = pd.to_numeric(sp.baujahr, errors='coerce')
S['canopy_median_by_build_decade'] = sp.assign(dec=(sp.baujahr // 10 * 10)).query('dec>=1950').groupby('dec').canopy_share.median().round(3).to_dict()
bez = sp.groupby('bezirkname').agg(playgrounds=('pitid', 'size'), area_m2=('area_m2', 'sum'), canopy_m2=('canopy_m2', 'sum'),
                                    median_canopy=('canopy_share', 'median'), low_shade=('low_shade', 'sum'), hot_low=('hot', lambda s: int((s & sp.loc[s.index, 'low_shade']).sum())))
bez['canopy_share'] = bez.canopy_m2 / bez.area_m2
bez['kids_nearest_low_shade'] = nk[nk.low_shade].merge(sp[['pitid', 'bezirkname']], on='pitid').groupby('bezirkname').kids.sum()
bez.round(3).sort_values('canopy_share').to_csv(f'{O}/by_district.csv')
ll = sp.representative_point().to_crs(4326); sp['lon'] = ll.x.round(5); sp['lat'] = ll.y.round(5)
lor.dissolve(by='bez')[['geometry']].simplify(60).to_crs(4326).reset_index().rename(columns={0: 'geometry'}).set_geometry('geometry').to_file(f'{O}/districts.geojson', driver='GeoJSON')
cols = ['pitid', 'namenr', 'bezirkname', 'ortstlname', 'plr_name', 'baujahr', 'sanierjahr', 'area_m2', 'nettospfl', 'n_trees', 'share_imputed',
        'canopy_share', 'canopy_share_known_only', 'kids300', 'heat', 'low_shade', 'hot', 'priority', 'lon', 'lat']
sp.sort_values('priority', ascending=False)[cols].round(3).to_csv(f'{O}/playgrounds.csv', index=False)
sp[['pitid', 'canopy_share', 'kids300', 'heat', 'priority', 'geometry']].to_crs(4326).to_file(f'{O}/playgrounds.geojson', driver='GeoJSON')
json.dump(S, open(f'{O}/summary.json', 'w'), indent=1, default=str)
print(json.dumps(S, indent=1, default=str)); print(bez.round(3).sort_values('canopy_share').to_string())
print(sp.sort_values('priority', ascending=False)[cols].head(15).round(2).to_string())
