"""Direct check of a point's forecast against ECMWF's own open data (IFS HRES, oper 0.25°): daily max/min of 2 m temperature (local time) and the day's precipitation.
Usage: python tools/verify_ecmwf_point.py LAT LON UTC_OFFSET"""
import sys, json, datetime as dt, numpy as np, requests
sys.path.insert(0, 'prob'); import fetch as F, eccodes
lat, lon, off = float(sys.argv[1]), float(sys.argv[2]), float(sys.argv[3])
run = F.pick_run(); d, h = run.strftime('%Y%m%d'), run.strftime('%H'); print('run', run)
def pt(g):
    fx = ((lon - g['lo1']) % 360) / g['di']; fy = (g['la1'] - lat) / g['dj']; ix, iy = int(fx), int(fy); ax, ay = fx - ix, fy - iy; v = g['v']
    return float((v[iy, ix] * (1 - ax) + v[iy, (ix + 1) % g['Ni']] * ax) * (1 - ay) + (v[iy + 1, ix] * (1 - ax) + v[iy + 1, (ix + 1) % g['Ni']] * ax) * ay)
T, P = {}, {}
for step in range(0, 241, 3):
    base = f'{F.ECM}/{d}/{h}z/ifs/0p25/oper/{d}{h}0000-{step}h-oper-fc'
    idx = F.get(base + '.index')
    if not idx: continue
    for line in idx.decode().strip().split('\n'):
        x = json.loads(line)
        if x.get('param') in ('2t', 'tp'):
            b = F.get(base + '.grib2', (x['_offset'], x['_offset'] + x['_length'] - 1)); g = F.decode(b)
            (T if x['param'] == '2t' else P)[step] = pt(g) - 273.15 if x['param'] == '2t' else pt(g) * 1000
valid = lambda s: run + dt.timedelta(hours=s + off)
days = {}
for s, v in T.items(): days.setdefault(valid(s).date(), {}).setdefault('t', []).append(v)
st = sorted(P)
for a, b in zip(st, st[1:]):  # tp is accumulated since the start
    days.setdefault(valid(b).date(), {}).setdefault('p', 0); days[valid(b).date()]['p'] += max(0, P[b] - P[a])
print('ECMWF IFS HRES (open data) at', lat, lon)
for k in sorted(days):
    t = days[k].get('t', [0]); print(k, f"max {max(t):+.1f}  min {min(t):+.1f}  precip {days[k].get('p', 0):.1f} mm")
