"""Weather station observations for «Bu kun tarixda» (instead of the ERA5 grid): Uzhydromet's synoptic stations as NOAA keeps them —
GHCN-Daily (true daily max/min, precipitation, snow depth; public domain), with NOAA GSOD (daily summaries of the synoptic reports) to fill gaps.
For each of the 14 places the nearest station within 40 km with recent data. Daily series from 1979 in the cache (branch "climate", stations.json):
{id: {st, name, km, src, start, tx, tn, pr, sd}} — °C, mm, snow depth cm, None where missing.
Usage: python3 tools/stations.py probe | update CACHE.json"""
import csv, io, json, math, pathlib, sys, time, datetime as dt
import requests

ROOT = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))
from climate import P, PD, FROM  # noqa: E402  (id, ru, uz, lat, lon, iso)

GHCN_ST = 'https://www.ncei.noaa.gov/pub/data/ghcn/daily/ghcnd-stations.txt'
GHCN_INV = 'https://www.ncei.noaa.gov/pub/data/ghcn/daily/ghcnd-inventory.txt'
GHCN = 'https://www.ncei.noaa.gov/data/global-historical-climatology-network-daily/access/{id}.csv'
ISD = 'https://www.ncei.noaa.gov/pub/data/noaa/isd-history.csv'
GSOD = 'https://www.ncei.noaa.gov/data/global-summary-of-the-day/access/{y}/{id}.csv'
UA = {'User-Agent': 'osmon-obhavo (weather channel; github.com/otabekvafoev92-del/ob-havo-ecmwf)'}


def get(url, tries=4, ok404=False):
    for n in range(tries):
        try:
            r = requests.get(url, headers=UA, timeout=180)
            if r.status_code == 404 and ok404: return None
            r.raise_for_status(); return r.text
        except requests.RequestException as e:
            print('retry', url, e, flush=True); time.sleep(10 * (n + 1))
    if ok404: return None
    raise RuntimeError('failed ' + url)


def km(a, b, c, d):
    return 6371 * 2 * math.asin(math.sqrt(math.sin(math.radians(c - a) / 2) ** 2 + math.cos(math.radians(a)) * math.cos(math.radians(c)) * math.sin(math.radians(d - b) / 2) ** 2))


def ghcn_stations():
    """Uzbekistan's GHCN-Daily stations with TMAX/TMIN reaching recent years: {id: (lat, lon, name, first, last)}."""
    st = {}
    for ln in get(GHCN_ST).splitlines():
        if ln.startswith('UZ'): st[ln[:11]] = (float(ln[12:20]), float(ln[21:30]), ln[41:71].strip())
    inv = {}
    for ln in get(GHCN_INV).splitlines():
        if ln[:11] in st and ln[31:35] in ('TMAX', 'TMIN'):
            a, b = int(ln[36:40]), int(ln[41:45]); f, l = inv.get(ln[:11], (9999, 0)); inv[ln[:11]] = (min(f, a), max(l, b))
    return {k: (*v, *inv[k]) for k, v in st.items() if k in inv}


def isd_stations():
    """Uzbekistan's synoptic stations in GSOD: {USAF+WBAN: (lat, lon, name, first year, last year)}."""
    out = {}
    for r in csv.DictReader(io.StringIO(get(ISD))):
        if r['CTRY'] != 'UZ' or not r['LAT'] or not r['LON']: continue
        try: out[r['USAF'] + r['WBAN']] = (float(r['LAT']), float(r['LON']), r['STATION NAME'].strip(), int(r['BEGIN'][:4]), int(r['END'][:4]))
        except ValueError: pass
    return out


def nearest(p, cands, taken=(), r=40):
    best = None
    for sid, (la, lo, name, a, b) in cands.items():
        if b < dt.date.today().year - 1 or sid in taken: continue
        d = km(p[3], p[4], la, lo)
        if d <= r and (best is None or d < best[1]): best = (sid, d, name, a, b)
    return best


def ghcn_series(sid):
    """{date: [tx, tn, pr, sd]} from the station's GHCN-Daily file (tenths of °C, tenths of mm, snow depth mm); flagged values dropped."""
    txt = get(GHCN.format(id=sid), ok404=True)
    if not txt: return {}
    out = {}
    for r in csv.DictReader(io.StringIO(txt)):
        d = r['DATE']
        if d[:4] < str(FROM): continue
        def v(k, sc):
            x = (r.get(k) or '').strip(); a = (r.get(k + '_ATTRIBUTES') or '').split(',')
            if not x or (len(a) > 1 and a[1].strip()): return None  # a quality flag: not used
            return float(x) / sc
        out[d] = [v('TMAX', 10), v('TMIN', 10), v('PRCP', 10), (v('SNWD', 10))]  # SNWD mm → cm
    return out


def gsod_series(sid, years):
    """{date: [tx, tn, pr, sd]} from GSOD (°F, inches → °C, mm, cm); missing markers and 'no report' precipitation dropped."""
    out = {}
    for y in years:
        txt = get(GSOD.format(y=y, id=sid), ok404=True)
        if not txt: continue
        for r in csv.DictReader(io.StringIO(txt)):
            def f(k, miss):
                try: x = float(r[k].strip())
                except (ValueError, KeyError): return None
                return None if x >= miss else x
            tx, tn, pr, sd = f('MAX', 9999), f('MIN', 9999), f('PRCP', 99.9), f('SNDP', 999)
            if (r.get('PRCP_ATTRIBUTES') or '').strip() == 'I': pr = None
            out[r['DATE']] = [None if tx is None else round((tx - 32) / 1.8, 1), None if tn is None else round((tn - 32) / 1.8, 1),
                              None if pr is None else round(pr * 25.4, 1), None if sd is None else round(sd * 2.54, 1)]
        time.sleep(0.3)
    return out


def series(G, S, start, end):
    """Day by day from start to end: GHCN-Daily first, GSOD where GHCN has nothing."""
    n = (end - start).days + 1; cols = {k: [None] * n for k in ('tx', 'tn', 'pr', 'sd')}
    for i in range(n):
        d = (start + dt.timedelta(days=i)).isoformat(); g, s = G.get(d), S.get(d)
        for j, k in enumerate(('tx', 'tn', 'pr', 'sd')):
            v = g[j] if g and g[j] is not None else (s[j] if s else None); cols[k][i] = v
    return cols


def choose():
    gh, isd = ghcn_stations(), isd_stations(); pick = {}; tg, ti = set(), set()
    for p in P:
        g = nearest(p, gh, tg) or nearest(p, gh, tg, 70); s = nearest(p, isd, ti) or nearest(p, isd, ti, 70)
        if g and s and g[0][-5:] != s[0][:5]: s = None  # never two stations mixed in one series: GSOD only where it is GHCN's own station
        if g: tg.add(g[0])
        if s: ti.add(s[0])
        pick[p[0]] = dict(ghcn=g, gsod=s)
    return pick


def probe():
    for pid, v in choose().items():
        g, s = v['ghcn'], v['gsod']
        print(f"{pid:10s} GHCN {g[0] if g else '—':12s} {g[2] if g else '':24s} {round(g[1]) if g else '':>3}km {g[3] if g else ''}-{g[4] if g else ''} | "
              f"GSOD {s[0] if s else '—':12s} {s[2] if s else '':24s} {round(s[1]) if s else '':>3}km {s[3] if s else ''}-{s[4] if s else ''}", flush=True)


def update(path):
    path = pathlib.Path(path); C = json.load(open(path)) if path.exists() else {}
    start, end = dt.date(FROM, 1, 1), dt.date.today() - dt.timedelta(days=1)
    for pid, v in choose().items():
        g, s = v['ghcn'], v['gsod']
        if not g and not s: print(pid, 'no station within 40 km', flush=True); C.pop(pid, None); continue
        old = C.get(pid); full = not old or old.get('st') != (g or s)[0]
        G = ghcn_series(g[0]) if g else {}
        yrs = range(FROM, end.year + 1) if full else range(end.year - (1 if end.month == 1 else 0), end.year + 1)
        S = gsod_series(s[0], yrs) if s else {}
        if not full and old:  # keep what was fetched before, add the new GSOD days
            o0 = dt.date.fromisoformat(old['start'])
            for i in range(len(old['tx'])):
                d = (o0 + dt.timedelta(days=i)).isoformat()
                if d not in S: S[d] = [old['tx'][i], old['tn'][i], old['pr'][i], old['sd'][i]]
        cols = series(G, S, start, end); main = g or s
        C[pid] = dict(st=main[0], name=main[2].title(), km=round(main[1], 1), src='GHCN-Daily' + (' + GSOD' if s else '') if g else 'GSOD', start=start.isoformat(), **cols)
        have = sum(x is not None for x in cols['tx']); print(pid, C[pid]['name'], C[pid]['km'], 'km', C[pid]['src'], 'days with Tmax:', have, flush=True)
    json.dump(C, open(path, 'w'), separators=(',', ':'))


if __name__ == '__main__':
    {'probe': lambda: probe(), 'update': lambda: update(sys.argv[2])}[sys.argv[1]]()
