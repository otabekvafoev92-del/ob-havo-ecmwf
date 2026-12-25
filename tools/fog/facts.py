"""Fog: the FACTS — what is observed, kept apart from any model.
  · airports: METAR (aviationweather.gov, public), every 30 min — visibility (m) and the weather group (FG/FZFG = fog, BR = mist, HZ/DU = haze/dust)
  · Uzhydromet stations: SYNOP via OGIMET (obs.py) — visibility and ww
  · satellite: Meteosat-9 IODC «Fog» RGB from EUMETSAT EUMETView WMS (no fees, no access constraints) — fog OR low cloud, never confirmed fog
All with their own times; nothing later than `until` (UTC) is taken.
"""
import datetime as dt, io, re, time
import numpy as np, requests

UA = {'User-Agent': 'OsmonObHavo/1.0 (https://t.me/osmon_obhavo)'}
AIRPORTS = {   # ICAO (since 2025: UZ**), ru, uz, lat, lon
    'UZTT': ('Ташкент (аэропорт)', 'Toshkent (aeroport)', 41.258, 69.281), 'UZFN': ('Наманган (аэропорт)', 'Namangan (aeroport)', 40.984, 71.557),
    'UZFA': ('Андижан (аэропорт)', 'Andijon (aeroport)', 40.727, 72.294), 'UZFF': ('Фергана (аэропорт)', 'Farg‘ona (aeroport)', 40.359, 71.745),
    'UZSS': ('Самарканд (аэропорт)', 'Samarqand (aeroport)', 39.700, 66.984), 'UZSB': ('Бухара (аэропорт)', 'Buxoro (aeroport)', 39.775, 64.483),
    'UZSA': ('Навои (аэропорт)', 'Navoiy (aeroport)', 40.117, 65.171), 'UZSK': ('Карши (аэропорт)', 'Qarshi (aeroport)', 38.803, 65.774),
    'UZST': ('Термез (аэропорт)', 'Termiz (aeroport)', 37.287, 67.310), 'UZNU': ('Ургенч (аэропорт)', 'Urganch (aeroport)', 41.584, 60.642),
    'UZNN': ('Нукус (аэропорт)', 'Nukus (aeroport)', 42.488, 59.623)}
BBOX = (36.0, 55.0, 46.5, 75.0)   # lat0, lon0, lat1, lon1 — a little wider than Uzbekistan (the valley's east edge)


def metar(until, hours=4):
    r = requests.get('https://aviationweather.gov/api/data/metar', params=dict(ids=','.join(AIRPORTS), hours=hours + 8, format='raw'), headers=UA, timeout=60)
    best = {}
    for l in r.text.splitlines():
        g = l.split()
        if len(g) < 4: continue
        i = 1 if g[0] in ('METAR', 'SPECI') else 0; icao = g[i]
        if icao not in AIRPORTS: continue
        m = re.fullmatch(r'(\d\d)(\d\d)(\d\d)Z', g[i + 1])
        if not m: continue
        t = until.replace(day=int(m[1]), hour=int(m[2]), minute=int(m[3]), second=0, microsecond=0)
        if t > until + dt.timedelta(minutes=1) or t < until - dt.timedelta(hours=hours): continue
        vis = 10000 if 'CAVOK' in g else next((int(x) for x in g[i + 2:] if re.fullmatch(r'\d{4}', x)), None)
        wx = next((x for x in g[i + 2:] if re.fullmatch(r'[-+]?(VC)?(MI|BC|PR|FZ)?(FG|BR|HZ|DU|FU|SA|DZ|RA|SN)+', x)), '')
        kind = 'fog' if 'FG' in wx and not wx.startswith(('MI', 'BC', 'PR', 'VC')) else 'mist' if 'BR' in wx else 'haze' if re.search('HZ|DU|FU|SA', wx) else None
        if icao not in best or t > best[icao]['t']:
            n = AIRPORTS[icao]; best[icao] = dict(id=icao, src='METAR', ru=n[0], uz=n[1], lat=n[2], lon=n[3], t=t, vis=vis, wx=wx, kind=kind, raw=l.strip())
    return [dict(o, time=o.pop('t').strftime('%Y-%m-%dT%H:%MZ')) for o in best.values()]


def metar_series(until, hours=4):
    """every METAR / SPECI of the 11 airports in the last `hours` (the fog «fact» hours, 25.12.2026)"""
    r = requests.get('https://aviationweather.gov/api/data/metar', params=dict(ids=','.join(AIRPORTS), hours=hours + 2, format='raw'), headers=UA, timeout=60)
    out = {}
    for l in r.text.splitlines():
        g = l.split()
        if len(g) < 4: continue
        i = 1 if g[0] in ('METAR', 'SPECI') else 0; icao = g[i]
        if icao not in AIRPORTS: continue
        m = re.fullmatch(r'(\d\d)(\d\d)(\d\d)Z', g[i + 1])
        if not m: continue
        t = until.replace(day=int(m[1]), hour=int(m[2]), minute=int(m[3]), second=0, microsecond=0)
        if t > until + dt.timedelta(minutes=1): t -= dt.timedelta(days=28) if t - until > dt.timedelta(days=20) else dt.timedelta(0)
        if t > until + dt.timedelta(minutes=1) or t < until - dt.timedelta(hours=hours, minutes=40): continue
        vis = 10000 if 'CAVOK' in g else next((int(x) for x in g[i + 2:] if re.fullmatch(r'\d{4}', x)), None)
        wx = next((x for x in g[i + 2:] if re.fullmatch(r'[-+]?(VC)?(MI|BC|PR|FZ)?(FG|BR|HZ|DU|FU|SA|DZ|RA|SN)+', x)), '')
        kind = 'fog' if 'FG' in wx and not wx.startswith(('MI', 'BC', 'PR', 'VC')) else 'mist' if 'BR' in wx else 'haze' if re.search('HZ|DU|FU|SA', wx) else None
        out.setdefault(icao, []).append(dict(time=t.strftime('%Y-%m-%dT%H:%MZ'), vis=vis, wx=wx, kind=kind, raw=l.strip()))
    return {k: sorted(v, key=lambda o: o['time']) for k, v in out.items()}


def synop(until):
    import obs as OB
    return [dict(o, src='SYNOP', wx=o.get('ww') or '', kind=('fog' if o['kind'] == 'fog' else 'mist' if o['kind'] == 'mist' else None)) for o in OB.latest(until)]


def satellite(until, layer='msg_iodc:rgb_fog', w=1750, h=870):
    """the latest image at or before `until` (15-minute slots), as an RGBA array on the lat/lon frame BBOX"""
    from PIL import Image
    t = until.replace(minute=until.minute // 15 * 15, second=0, microsecond=0)
    for k in range(6):
        tt = t - dt.timedelta(minutes=15 * k)
        try:
            r = requests.get('https://view.eumetsat.int/geoserver/wms', headers=UA, timeout=90, params=dict(
                service='WMS', version='1.3.0', request='GetMap', layers=layer, styles='', crs='EPSG:4326', bbox=','.join(map(str, BBOX)),
                width=w, height=h, format='image/png', transparent='true', time=tt.strftime('%Y-%m-%dT%H:%M:%SZ')))
            if r.ok and r.headers.get('content-type', '').startswith('image'):
                a = np.array(Image.open(io.BytesIO(r.content)).convert('RGBA'))
                if a[..., 3].max() > 0 and a[..., :3].std() > 2: return a, tt.strftime('%Y-%m-%dT%H:%MZ')
        except requests.RequestException: pass
        time.sleep(2)
    return None, None


def collect(until):
    out = dict(until=until.strftime('%Y-%m-%dT%H:%MZ'), metar=[], synop=[], sat_time=None)
    try: out['metar'] = metar(until)
    except Exception as e: print('METAR unavailable:', e)
    try: out['synop'] = synop(until)
    except Exception as e: print('SYNOP unavailable:', e)
    try:
        a, t = satellite(until)
        if a is not None: np.save('sat.npy', a); out['sat_time'] = t
    except Exception as e: print('satellite unavailable:', e)
    return out
