"""Osmon · the geography of the world / Europe / Asia films, built once from open data and kept in tools/world/geo/ (run in GitHub Actions).

  python3 tools/world/geo_build.py OUTDIR

Sources (all open):
  · Natural Earth 5 (public domain): admin-0 countries (50 m world, 10 m Europe / Asia), land borders, lakes, populated places,
    marine areas (ocean names) — github.com/nvkelso/natural-earth-vector
  · Wikidata (CC0): the official Uzbek and Russian names of the countries and cities (by Natural Earth's WIKIDATAID), and the full
    list of cities of Uzbekistan's neighbours (Kazakhstan, Kyrgyzstan, Tajikistan, Turkmenistan, Afghanistan)
  · AWS Terrain Tiles (Mapzen terrarium, open): the relief, one mosaic per territory
Nothing is drawn by hand: every line and point comes from these files."""
import os, io, json, math, pathlib, sys, time
import numpy as np
import requests
from shapely.geometry import shape, mapping, box
from shapely import simplify

NE = 'https://raw.githubusercontent.com/nvkelso/natural-earth-vector/master/geojson/'
WD = 'https://query.wikidata.org/sparql'
UA = {'User-Agent': 'OsmonObHavo/1.0 (https://t.me/osmon_obhavo)'}
HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE)); import profiles as P

NEIGH = {'KAZ': 'Q232', 'KGZ': 'Q813', 'TJK': 'Q863', 'TKM': 'Q874', 'AFG': 'Q889'}


def get(url, **kw):
    for k in range(5):
        try:
            r = requests.get(url, timeout=180, headers=UA, **kw)
            if r.ok: return r
        except requests.RequestException: pass
        time.sleep(5 * (k + 1))
    raise RuntimeError(url)


def ne(name): print('NE', name, flush=True); return get(NE + name + '.geojson').json()['features']


def sparql(q):
    r = get(WD, params={'query': q, 'format': 'json'}); return r.json()['results']['bindings']


def labels(qids):
    """uz / ru labels of Wikidata items, in batches"""
    out = {}; qids = sorted({q for q in qids if q})
    for i in range(0, len(qids), 250):
        vals = ' '.join('wd:' + q for q in qids[i:i + 250])
        for b in sparql(f'SELECT ?x ?uz ?ru WHERE {{ VALUES ?x {{ {vals} }} OPTIONAL {{ ?x rdfs:label ?uz FILTER(lang(?uz)="uz") }} OPTIONAL {{ ?x rdfs:label ?ru FILTER(lang(?ru)="ru") }} }}'):
            q = b['x']['value'].rsplit('/', 1)[1]; o = out.setdefault(q, {})
            if 'uz' in b: o['uz'] = b['uz']['value']
            if 'ru' in b: o['ru'] = b['ru']['value']
        time.sleep(1)
    return out


def geoms(feats, clip, tol):
    out = []
    for f in feats:
        g = shape(f['geometry'])
        if not g.intersects(clip): continue
        g = simplify(g.intersection(clip), tol, preserve_topology=True)
        if not g.is_empty: out.append((f['properties'], g))
    return out


def lines_of(g):
    if g.geom_type == 'LineString': return [list(map(list, np.round(np.asarray(g.coords), 4)))]
    if g.geom_type in ('MultiLineString', 'GeometryCollection'): return sum((lines_of(x) for x in g.geoms), [])
    if g.geom_type == 'Polygon': return [list(map(list, np.round(np.asarray(r.coords), 4))) for r in [g.exterior, *g.interiors]]
    if g.geom_type == 'MultiPolygon': return sum((lines_of(x) for x in g.geoms), [])
    return []


def polys_of(g):
    if g.geom_type == 'Polygon': return [[list(map(list, np.round(np.asarray(r.coords), 4))) for r in [g.exterior, *g.interiors]]]
    if g.geom_type in ('MultiPolygon', 'GeometryCollection'): return sum((polys_of(x) for x in g.geoms), [])
    return []


def dem(bx, z):
    """terrarium tiles at zoom z over the lon/lat box, resampled to a regular lon/lat grid (int16 m)"""
    from PIL import Image
    from scipy.ndimage import map_coordinates
    n = 2 ** z; lat_cap = 84.9
    tx = lambda lo: (lo + 180) / 360 * n
    ty = lambda la: (1 - math.log(math.tan(math.radians(la)) + 1 / math.cos(math.radians(la))) / math.pi) / 2 * n
    b0, b1, b2, b3 = bx[0], max(bx[1], -lat_cap), bx[2], min(bx[3], lat_cap)
    x0, x1 = int(tx(b0)), min(n - 1, int(tx(b2 - 1e-9))); y0, y1 = int(ty(b3)), min(n - 1, int(ty(b1)))
    print('dem', bx, 'z', z, (x1 - x0 + 1) * (y1 - y0 + 1), 'tiles', flush=True)
    M = np.zeros(((y1 - y0 + 1) * 256, (x1 - x0 + 1) * 256), np.float32)
    from concurrent.futures import ThreadPoolExecutor
    def one(xy):
        x, y = xy; r = get(f'https://s3.amazonaws.com/elevation-tiles-prod/terrarium/{z}/{x}/{y}.png')
        a = np.asarray(Image.open(io.BytesIO(r.content)).convert('RGB')).astype(np.float32)
        return x, y, a[..., 0] * 256 + a[..., 1] + a[..., 2] / 256 - 32768
    for x, y, a in ThreadPoolExecutor(16).map(one, [(x, y) for x in range(x0, x1 + 1) for y in range(y0, y1 + 1)]):
        M[(y - y0) * 256:(y - y0 + 1) * 256, (x - x0) * 256:(x - x0 + 1) * 256] = a
    step = (b2 - b0) / 2400
    lon = np.arange(b0, b2 + 1e-9, step); lat = np.arange(b1, b3 + 1e-9, step)
    LO, LA = np.meshgrid(lon, lat)
    px = (tx(LO) - x0) * 256; py = (np.vectorize(ty)(LA) - y0) * 256
    return lon, lat, np.maximum(map_coordinates(M, [py, px], order=1), 0).astype(np.int16)


def main():
    out = pathlib.Path(sys.argv[1]); out.mkdir(parents=True, exist_ok=True)
    C50, C10 = ne('ne_50m_admin_0_countries'), ne('ne_10m_admin_0_countries')
    B50, B10 = ne('ne_50m_admin_0_boundary_lines_land'), ne('ne_10m_admin_0_boundary_lines_land')
    L50, L10 = ne('ne_50m_lakes'), ne('ne_10m_lakes')
    PP = ne('ne_10m_populated_places'); MAR = ne('ne_10m_geography_marine_polys')
    # the full list of cities of Uzbekistan's neighbours (Wikidata: instances of «city» and its subclasses, with coordinates)
    ONLY = [x for x in os.environ.get('GEO_ONLY', '').split(',') if x]   # build only these profiles (platform5: the Asian sections)
    ca = []
    for a3, q in ([] if ONLY else NEIGH.items()):
        rows = sparql(f'''SELECT DISTINCT ?x ?uz ?ru ?en ?c ?pop WHERE {{ ?x wdt:P17 wd:{q}; wdt:P31/wdt:P279* wd:Q515; wdt:P625 ?c.
          OPTIONAL {{ ?x rdfs:label ?uz FILTER(lang(?uz)="uz") }} OPTIONAL {{ ?x rdfs:label ?ru FILTER(lang(?ru)="ru") }}
          OPTIONAL {{ ?x rdfs:label ?en FILTER(lang(?en)="en") }} OPTIONAL {{ ?x wdt:P1082 ?pop }} }}''')
        seen = {}
        for b in rows:
            qid = b['x']['value'].rsplit('/', 1)[1]; c = b['c']['value']
            if not c.startswith('Point('): continue
            lo, la = map(float, c[6:-1].split()); pop = float(b['pop']['value']) if 'pop' in b else 0
            o = seen.get(qid)
            if o and o['pop'] >= pop: continue
            seen[qid] = dict(q=qid, a3=a3, lon=round(lo, 4), lat=round(la, 4), pop=int(pop), ru=b.get('ru', {}).get('value'), uz=b.get('uz', {}).get('value'), en=b.get('en', {}).get('value'))
        ca += sorted(seen.values(), key=lambda r: -r['pop']); print('cities', a3, len(seen), flush=True); time.sleep(2)
    if not ONLY: json.dump(dict(source='Wikidata (CC0), instances of city (Q515) and its subclasses', cities=ca), open(out / 'ca_cities.json', 'w'), ensure_ascii=False, indent=0)
    # names: countries, cities, seas
    qs = [f['properties'].get('WIKIDATAID') for f in C10 + C50 + PP + MAR]
    LB = labels(qs)
    for name, pr in P.PROFILES.items():
        if ONLY and name not in ONLY: continue
        bx = pr['box']; clip = box(bx[0] - 2, bx[1] - 2, bx[2] + 2, bx[3] + 2); tol = pr['tol']
        C, B, L = (C50, B50, L50) if pr['ne'] == 50 else (C10, B10, L10)
        land, countries = [], []
        for p, g in geoms(C, clip, tol):
            q = p.get('WIKIDATAID'); lb = LB.get(q, {})
            countries.append(dict(a3=p.get('ADM0_A3'), cont=p.get('CONTINENT'), en=p.get('NAME'), uz=lb.get('uz') or p.get('NAME'), ru=lb.get('ru') or p.get('NAME_RU') or p.get('NAME'),
                                  lx=p.get('LABEL_X'), ly=p.get('LABEL_Y'), rank=p.get('LABELRANK'), area=round(g.area, 2), poly=polys_of(g)))
        borders = sum((lines_of(g) for _, g in geoms(B, clip, tol)), [])
        lakes = sum((polys_of(g) for p, g in geoms(L, clip, tol) if (p.get('scalerank') or p.get('SCALERANK') or 9) <= pr['lake_rank']), [])
        cities = []
        for f in PP:
            p = f['properties']; lo, la = p['LONGITUDE'], p['LATITUDE']
            if not (bx[0] <= lo <= bx[2] and bx[1] <= la <= bx[3]): continue
            cap = p['FEATURECLA'].startswith('Admin-0 capital'); pop = p.get('POP_MAX') or 0
            if not (cap or pop >= pr['min_pop'] or p.get('NAME') in pr.get('include', []) or (pr.get('ca_all') and p.get('ADM0_A3') in NEIGH and p['FEATURECLA'].startswith('Admin-1 capital'))): continue
            lb = LB.get(p.get('WIKIDATAID'), {})
            cities.append(dict(lon=round(lo, 4), lat=round(la, 4), cap=cap, pop=int(pop), a3=p.get('ADM0_A3'), rank=p.get('SCALERANK'),
                               en=p.get('NAME'), uz=lb.get('uz') or p.get('NAMEASCII') or p.get('NAME'), ru=lb.get('ru') or p.get('NAME_RU') or p.get('NAME')))
        seas = []
        for f in MAR:
            p = f['properties']
            if (p.get('scalerank') or 9) > pr['sea_rank'] or p.get('featurecla') not in ('ocean', 'sea', 'gulf', 'bay') : continue
            g = shape(f['geometry']); c = g.representative_point()
            if not (bx[0] <= c.x <= bx[2] and bx[1] <= c.y <= bx[3]): continue
            lb = LB.get(p.get('wikidataid'), {})
            seas.append(dict(lon=round(c.x, 3), lat=round(c.y, 3), rank=p.get('scalerank'), cla=p.get('featurecla'), en=p.get('name'), uz=lb.get('uz') or p.get('name'), ru=lb.get('ru') or p.get('name_ru') or p.get('name')))
        json.dump(dict(profile=name, countries=countries, borders=borders, lakes=lakes, cities=sorted(cities, key=lambda c: (not c['cap'], -c['pop'])), seas=seas),
                  open(out / f'{name}.json', 'w'), ensure_ascii=False)
        lon, lat, Z = dem(pr['box'], pr['dem_z']); np.savez_compressed(out / f'{name}_dem.npz', lon=lon, lat=lat, z=Z)
        print(name, len(countries), 'countries', len(borders), 'border lines', len(cities), 'cities', len(seas), 'seas', Z.shape, flush=True)


if __name__ == '__main__':
    main()
