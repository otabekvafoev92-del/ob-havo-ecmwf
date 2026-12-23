"""Fog NOW from the Uzhydromet stations' own reports (WMO SYNOP, block 38, every 3 h; via OGIMET) — visibility and present weather.
  python synop_now.py → a table of the latest report per station: name, time, visibility, weather (fog = ww 40–49, mist = 10)."""
import datetime as dt, re, requests
def vis(vv):
    v = int(vv)
    if v <= 50: return v * 100
    if 56 <= v <= 80: return (v - 50) * 1000
    if 81 <= v <= 88: return (v - 74) * 5000
    return {89: 70000, 90: 25, 91: 50, 92: 200, 93: 500, 94: 1000, 95: 2000, 96: 4000, 97: 10000, 98: 20000, 99: 50000}.get(v)
names = {}
t = requests.get('https://tgftp.nws.noaa.gov/data/nsd_bbsss.txt', timeout=60).text
for l in t.splitlines():
    f = l.split(';')
    if len(f) > 5 and f[0] == '38': names[f[0] + f[1]] = (f[3], f[5])
E = dt.datetime.utcnow(); B = E - dt.timedelta(hours=6); rows = {}
for blk in ('383', '384', '385', '386', '387', '388', '389'):
    r = requests.get('https://www.ogimet.com/cgi-bin/getsynop', params=dict(block=blk, begin=B.strftime('%Y%m%d%H%M'), end=E.strftime('%Y%m%d%H%M')), timeout=60)
    for l in r.text.splitlines():
        p = l.split(',')
        if len(p) < 7: continue
        st, t0, body = p[0], f"{p[4]}:{p[5]}Z", ','.join(p[6:])
        g = body.split()
        try: i = g.index(st)
        except ValueError: continue
        ir = g[i + 1]; v = vis(ir[3:5]) if ir[3:5].isdigit() else None
        ww = next((x[1:3] for x in g[i + 3:] if re.fullmatch(r'7\d{4}', x) and g.index(x) < (g.index('333') if '333' in g else 99)), None)
        rows[st] = (t0, v, ww)
fog = {'10': 'дымка', **{str(k): 'туман' for k in range(40, 50)}, '11': 'туман клочьями', '12': 'туман клочьями', '28': 'туман (был)'}
for st, (t0, v, ww) in sorted(rows.items(), key=lambda x: (x[1][1] or 1e9)):
    n = names.get(st, ('?', '?'))
    print(f"{st} {n[0][:24]:24} {t0}  vis {v if v is not None else '?':>6} m  ww {ww or '--'} {fog.get(ww or '', '')}")
