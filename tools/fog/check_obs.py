"""Fog: the model against what the airports report (METAR, aviationweather.gov — public, no key). Read-only check.
  python check_obs.py DATA_DIR   (DATA_DIR = fog_data.py output for the same morning) → a table: airport, observed visibility / weather, model T−Td, RH, wind, estimate."""
import json, sys, datetime as dt, numpy as np, requests
AP = {'UTFN': ('Наманган', 40.984, 71.557), 'UTFA': ('Андижан', 40.727, 72.294), 'UTFF': ('Фергана', 40.359, 71.745), 'UTKF': ('Коканд', 40.555, 70.920),
      'UTTT': ('Ташкент', 41.258, 69.281), 'UTSS': ('Самарканд', 39.700, 66.984), 'UTSB': ('Бухара', 39.775, 64.483), 'UTSA': ('Навои', 40.117, 65.171),
      'UTSK': ('Карши', 38.803, 65.774), 'UTST': ('Термез', 37.287, 67.310), 'UTNU': ('Ургенч', 41.584, 60.642), 'UTNN': ('Нукус', 42.488, 59.623)}
r = requests.get('https://aviationweather.gov/api/data/metar', params=dict(ids=','.join(AP), format='json', hours=8), headers={'User-Agent': 'osmon-check'}, timeout=60)
print('METAR http', r.status_code, len(r.text)); M = r.json() if r.ok and r.text.strip() else []
raw = requests.get('https://aviationweather.gov/api/data/metar', params=dict(ids=','.join(AP), hours=8), headers={'User-Agent': 'osmon-check'}, timeout=60)
print('raw http', raw.status_code); print(raw.text[:4000])
print('METAR rows:', len(M))
for m in sorted(M, key=lambda x: (x['icaoId'], x.get('obsTime', 0))):
    print(m['icaoId'], AP.get(m['icaoId'], ('?',))[0], dt.datetime.utcfromtimestamp(m['obsTime']).strftime('%d %H:%MZ'), 'vis', m.get('visib'), 'wx', m.get('wxString'), '|', m.get('rawOb'))
D = sys.argv[1]; meta = json.load(open(f'{D}/fog_meta.json')); z = np.load(f'{D}/fog_fields.npz'); V, RH, W = z['V'], z['RH'], z['W']
LON = np.arange(55.8, 73.31, 0.1); LAT = np.arange(37.0, 45.71, 0.1)
print('model run', meta['run'], 'start', meta['start'])
for k, (n, la, lo) in AP.items():
    i, j = int(round((la - LAT[0]) / 0.1)), int(round((lo - LON[0]) / 0.1))
    print(k, n, ' '.join(f"h{h}:vis{V[h, i, j]:.0f}/rh{RH[h, i, j]:.0f}/w{W[h, i, j]:.1f}" for h in (0, 1, 2, 3, 6)))
