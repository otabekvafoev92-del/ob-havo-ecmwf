"""Fog: what the Uzhydromet stations see — their own reports (WMO SYNOP, block 38, every 3 h, some hourly), via OGIMET.
Each station: name (ru, uz — from our places directory, the nearest within 20 km), position, the time of the report, visibility (m), present weather.
Only Uzbekistan's stations (WMO 383xx–389xx inside the country).

  latest(now_utc) → [dict(id, ru, uz, lat, lon, time, vis, ww, kind)]   kind: 'fog' (ww 40–49, 11, 12) · 'mist' (ww 10) · None
"""
import datetime as dt, json, math, pathlib, re, time
import requests

HERE = pathlib.Path(__file__).resolve().parent
GEO = HERE.parent / 'geo'
UA = {'User-Agent': 'OsmonObHavo/1.0 (https://t.me/osmon_obhavo)'}


def vis_code(vv):
    v = int(vv)
    if v <= 50: return v * 100
    if 56 <= v <= 80: return (v - 50) * 1000
    if 81 <= v <= 88: return (v - 74) * 5000
    return {89: 70000, 90: 25, 91: 50, 92: 200, 93: 500, 94: 1000, 95: 2000, 96: 4000, 97: 10000, 98: 20000, 99: 50000}.get(v)


def stations():
    """WMO stations of Uzbekistan with positions (NOAA's station list)"""
    t = requests.get('https://tgftp.nws.noaa.gov/data/nsd_bbsss.txt', headers=UA, timeout=60).text; out = {}
    for l in t.splitlines():
        f = l.split(';')
        if len(f) > 8 and f[0] == '38' and 'Uzbekistan' in f[5]:
            def deg(s):
                m = re.match(r'(\d+)-(\d+)(?:-(\d+))?([NSEW])', s.strip())
                if not m: return None
                v = int(m[1]) + int(m[2]) / 60 + (int(m[3] or 0)) / 3600; return -v if m[4] in 'SW' else v
            la, lo = deg(f[7]), deg(f[8])
            if la and lo: out[f[0] + f[1]] = dict(en=f[3], lat=la, lon=lo)
    return out


def latest(now=None, hours=6, series=False):
    now = now or dt.datetime.utcnow(); B = now - dt.timedelta(hours=hours); S = stations()
    P = json.load(open(GEO / 'osmon_places.json'))['places']
    rows = {}; ALL = {}
    for blk in ('383', '384', '385', '386', '387', '388', '389'):
        for k in range(3):
            try:
                r = requests.get('https://www.ogimet.com/cgi-bin/getsynop', params=dict(block=blk, begin=B.strftime('%Y%m%d%H%M'), end=now.strftime('%Y%m%d%H%M')), headers=UA, timeout=60)
                if r.ok: break
            except requests.RequestException: pass
            time.sleep(5)
        for l in r.text.splitlines():
            p = l.split(',')
            if len(p) < 7 or p[0] not in S: continue
            g = ','.join(p[6:]).split()
            try: i = g.index(p[0])
            except ValueError: continue
            ir = g[i + 1]; v = vis_code(ir[3:5]) if len(ir) == 5 and ir[3:5].isdigit() else None
            end = g.index('333') if '333' in g else len(g)
            ww = next((x[1:3] for x in g[i + 3:end] if re.fullmatch(r'7\d{4}', x)), None)
            t = dt.datetime(int(p[1]), int(p[2]), int(p[3]), int(p[4]), int(p[5]))
            nd = g[i + 2] if len(g) > i + 2 else ''; n8 = int(nd[0]) if len(nd) == 5 and nd[0].isdigit() and nd[0] != '9' else None   # total cloud, oktas
            tg = next((x for x in g[i + 3:end] if re.fullmatch(r'1[01]\d{3}', x)), None); tc = (-1 if tg[1] == '1' else 1) * int(tg[2:]) / 10 if tg else None
            ALL.setdefault(p[0], {})[t] = dict(t=t, vis=v, ww=ww, n8=n8, temp=tc)
            if p[0] not in rows or t > rows[p[0]]['t']: rows[p[0]] = dict(t=t, vis=v, ww=ww)
    out = []
    for sid, x in rows.items():
        s = S[sid]
        km = lambda q: math.hypot(q['lat'] - s['lat'], (q['lon'] - s['lon']) * math.cos(math.radians(s['lat']))) * 111
        ALIAS = {'tashkent': 'toshkent', 'shirabad': 'sherobod', 'buzaubaj': 'buzaubo', 'dzizak': 'jizzax', 'syr-darja': 'guliston', 'andizan': 'andijon', 'buhara': 'buxoro', 'karshi': 'qarshi', 'termez': 'termiz', 'kokand': 'qoqon', 'fergana': 'fargona', 'denau': 'denov', 'guzar': 'guzor', 'samarkand': 'samarqand', 'urgench': 'urganch', 'nukus': 'nukus', 'navoi': 'navoiy', 'nurata': 'nurota', 'pskem': 'pskom', 'tamdy': 'tomdi', 'dzangeldy': 'jangeldi', 'jangier': 'yangiyer', 'ayakagitma': 'ayoqogitma', 'minchukur': 'minchuqur', 'akrabat': 'oqrabot'}
        key = re.sub(r'[^a-z]', '', ALIAS.get(s['en'].lower().strip(), s['en'].lower()))[:5]
        same = [q for q in P if km(q) <= 35 and re.sub(r'[^a-z]', '', q['name']['uz'].lower().replace('‘', ''))[:5] == key]   # the station's own town (Namangan → Наманган)
        near = same[0] if same else min(P, key=km)
        FIX = {'tashkent': ('Ташкент', 'Toshkent'), 'shirabad': ('Шерабад', 'Sherobod'), 'buzaubaj': ('Бузаубай', 'Buzaubay'), 'ayakagitma': ('Аякагитма', 'Ayoqog‘itma'), 'dzangeldy': ('Джангельды', 'Jangeldi')}
        f = FIX.get(s['en'].lower().strip())
        nm = {'ru': f[0], 'uz': f[1]} if f else near['name'] if same or km(near) <= 20 else {'ru': s['en'].title(), 'uz': s['en'].title()}
        kind = 'fog' if x['ww'] and (40 <= int(x['ww']) <= 49 or x['ww'] in ('11', '12')) else 'mist' if x['ww'] == '10' else None
        o_ = dict(id=sid, ru=nm['ru'], uz=nm['uz'], lat=s['lat'], lon=s['lon'], time=x['t'].strftime('%Y-%m-%dT%H:%MZ'), vis=x['vis'], ww=x['ww'], kind=kind)
        if series:   # every report of the period (the fog «fact» hours, 25.12.2026)
            kd = lambda w: 'fog' if w and (40 <= int(w) <= 49 or w in ('11', '12')) else 'mist' if w == '10' else None
            o_['series'] = [dict(time=r['t'].strftime('%Y-%m-%dT%H:%MZ'), vis=r['vis'], ww=r['ww'], kind=kd(r['ww']), n8=r.get('n8'), temp=r.get('temp')) for _, r in sorted(ALL.get(sid, {}).items())]
        out.append(o_)
    return sorted(out, key=lambda o: o['vis'] if o['vis'] is not None else 1e9)


if __name__ == '__main__':
    for o in latest(): print(o)
