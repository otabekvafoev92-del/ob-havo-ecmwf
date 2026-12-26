"""Uzhydromet's WMO stations for OSMON LIVE: position (NOAA list), Uzbek name (our places directory, as tools/fog/obs.py names them),
the region (inside which region polygon). Also the Fergana-valley stations missing from NOAA's list (positions from OGIMET, 26.12.2026).
  python make_stations.py tools/live3d/stations_uz.json"""
import json, math, pathlib, re, sys
import requests
from matplotlib.path import Path as MP
HERE = pathlib.Path(__file__).resolve().parent; ROOT = HERE.parents[1]
sys.path.insert(0, str(ROOT / 'tools' / 'fog'))
import obs as OB
S = OB.stations()
P = json.load(open(ROOT / 'tools' / 'geo' / 'osmon_places.json'))['places']
B = json.load(open(ROOT / 'tools' / 'geo' / 'osmon_borders.json'))
def rings(x):
    if x and isinstance(x[0], (int, float)): return None
    if x and isinstance(x[0], list) and x[0] and isinstance(x[0][0], (int, float)): return [x]
    return [r for y in x for r in (rings(y) or [])]
REG = [(r['name']['uz'], [MP(ring) for ring in rings(r['r']) if len(ring) > 2]) for r in B['regions']]
ALIAS = {'tashkent': 'toshkent', 'shirabad': 'sherobod', 'buzaubaj': 'buzaubo', 'dzizak': 'jizzax', 'syr-darja': 'guliston', 'andizan': 'andijon', 'buhara': 'buxoro', 'karshi': 'qarshi', 'termez': 'termiz', 'kokand': 'qoqon', 'fergana': 'fargona', 'denau': 'denov', 'guzar': 'guzor', 'samarkand': 'samarqand', 'urgench': 'urganch', 'navoi': 'navoiy', 'nurata': 'nurota', 'pskem': 'pskom', 'tamdy': 'tomdi', 'dzangeldy': 'jangeldi', 'jangier': 'yangiyer', 'ayakagitma': 'ayoqogitma', 'minchukur': 'minchuqur', 'akrabat': 'oqrabot'}
FIX = {'minchukur': 'Minchuqur', 'akrabat': 'Oqrabot', 'tashkent': 'Toshkent', 'shirabad': 'Sherobod', 'buzaubaj': 'Buzaubay', 'ayakagitma': 'Ayoqog‘itma', 'dzangeldy': 'Jangeldi'}
out = {}
for sid, s in S.items():
    km = lambda q: math.hypot(q['lat'] - s['lat'], (q['lon'] - s['lon']) * math.cos(math.radians(s['lat']))) * 111
    key = re.sub(r'[^a-z]', '', ALIAS.get(s['en'].lower().strip(), s['en'].lower()))[:5]
    same = [q for q in P if km(q) <= 35 and re.sub(r'[^a-z]', '', q['name']['uz'].lower().replace('‘', ''))[:5] == key]
    near = same[0] if same else min(P, key=km)
    nm = FIX.get(s['en'].lower().strip()) or (near['name']['uz'] if same or km(near) <= 20 else s['en'].title())
    reg = 'Toshkent shahri' if math.hypot(s['lat'] - 41.31, (s['lon'] - 69.27) * 0.75) * 111 < 14 else next((n for n, ps in REG if any(p.contains_point((s['lon'], s['lat'])) for p in ps)), None)
    if reg is None: continue          # outside Uzbekistan
    if nm == 'Toshkent' or math.hypot(s['lat'] - 41.31, (s['lon'] - 69.27) * 0.75) * 111 < 14: reg = 'Toshkent shahri'
    out[sid] = dict(uz=nm, region=reg, lat=round(s['lat'], 4), lon=round(s['lon'], 4))
json.dump(out, open(sys.argv[1], 'w'), ensure_ascii=False, indent=1)
print(len(out), 'stations')
