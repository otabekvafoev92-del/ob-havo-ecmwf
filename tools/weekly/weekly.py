"""Osmon · the weekly forecast for Uzbekistan: two maps (the week's mean 2 m temperature, the week's total precipitation) in Uzbek and Russian,
and the analytical comment in both languages (22.12.2026, the owner's brief «недельный прогноз»; stage 1 — test pictures, no bot, no posts).

The week: the CURRENT calendar week, Monday 00:00 – Sunday 24:00 Tashkent (UTC+5), never «the next 7 days». In UTC it is taken as
Sunday 18:00 – Sunday 18:00 (the 3-hour steps of the model; one hour earlier than Tashkent's midnight).
Data: ECMWF IFS HRES 0.25°, open data (the same files ECMWF publishes at data.ecmwf.int; read from the Google Cloud mirror), parameters 2t and tp.
  - the days already past: each 12 hours from the run that started then (steps 0–12: the freshest forecast for those hours);
  - the rest of the week: the latest run.
  tp is accumulated from the start of a run: each piece is tp(end) − tp(start) of ONE run, the pieces are added — nothing is summed twice.
  2t: every available step (3 h; 6 h after +144 h), averaged over time (trapezoids).
  A piece that cannot be read makes the week incomplete: then the maps and the comment say so («incomplete», the hours missing).
Climate: ERA5 1991–2020 (Open-Meteo archive) for the same calendar dates at the 14 regional centres — the deviation is given only where both exist.

    python tools/weekly/weekly.py OUT            → OUT/week_temp_uz.png, week_precip_uz.png, week_temp_ru.png, week_precip_ru.png, week.json
"""
import concurrent.futures as cf, datetime as dt, json, math, pathlib, sys, time

import numpy as np, requests

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent / 'geo')); import osmon_geo as GEO
HERE = pathlib.Path(__file__).resolve().parent; ROOT = HERE.parents[1]
ECM = 'https://storage.googleapis.com/ecmwf-open-data'; ECM_ALT = 'https://ecmwf-forecasts.s3.eu-central-1.amazonaws.com'
BOX = (54.0, 76.0, 35.0, 47.0)   # lon0, lon1, lat0, lat1 — the crop kept from the global 0.25° grid
S = requests.Session(); S.headers['User-Agent'] = 'osmon-weekly/1.0 (open-data weather maps)'
TZ = 5


def log(*a): print(dt.datetime.utcnow().strftime('%H:%M:%S'), *a, flush=True)


def get(url, rng=None, tries=6):
    for a in range(tries):
        if a == tries // 2 and url.startswith(ECM): url = ECM_ALT + url[len(ECM):]
        try:
            r = S.get(url, headers={'Range': f'bytes={rng[0]}-{rng[1]}'} if rng else {}, timeout=90)
            if r.status_code in (200, 206): return r.content
            if r.status_code == 404: return None
        except requests.RequestException as e: log('net', e)
        time.sleep(2 * (a + 1))
    return None


def decode(buf):
    import eccodes
    h = eccodes.codes_new_from_message(buf)
    try:
        Ni, Nj = eccodes.codes_get(h, 'Ni'), eccodes.codes_get(h, 'Nj'); lo1 = eccodes.codes_get(h, 'longitudeOfFirstGridPointInDegrees'); la1 = eccodes.codes_get(h, 'latitudeOfFirstGridPointInDegrees')
        di = eccodes.codes_get(h, 'iDirectionIncrementInDegrees'); v = eccodes.codes_get_values(h).astype(np.float32).reshape(Nj, Ni)
    finally: eccodes.codes_release(h)
    if la1 < 0: v = v[::-1]; la1 = -la1
    lons = (lo1 + np.arange(Ni) * di + 180) % 360 - 180; lats = la1 - np.arange(Nj) * di
    jx = np.where((lons >= BOX[0] - 1e-6) & (lons <= BOX[1] + 1e-6))[0]; jy = np.where((lats >= BOX[2] - 1e-6) & (lats <= BOX[3] + 1e-6))[0]
    o = np.argsort(lons[jx]); jx = jx[o]
    return v[np.ix_(jy, jx)], lats[jy], lons[jx]


def field(run, step, params=('2t', 'tp', 'tcc')):
    """{param: array} of one run and step, only the needed GRIB messages (byte ranges from the .index); None when the file is not there"""
    d, h = run.strftime('%Y%m%d'), run.strftime('%H'); base = f'{ECM}/{d}/{h}z/ifs/0p25/oper/{d}{h}0000-{step}h-oper-fc'
    idx = get(base + '.index')
    if not idx: return None
    out = {}
    for line in idx.decode().strip().split('\n'):
        x = json.loads(line); k = x.get('param')
        if k in params and k not in out:
            buf = get(base + '.grib2', (x['_offset'], x['_offset'] + x['_length'] - 1))
            if buf: out[k] = decode(buf)
    return out if all(p in out for p in params) else None


def steps_of(s0, s1):
    """the steps a run publishes between s0 and s1 (3-hourly to +144 h, then 6-hourly)"""
    return [s for s in range(s0, s1 + 1) if (s <= 144 and s % 3 == 0) or (s > 144 and s % 6 == 0)]


def week_of(now_utc, ahead=0):
    """a calendar week in Tashkent time: Monday 00:00 – Sunday 24:00 UTC+5 = Sunday 19:00 UTC – Sunday 19:00 UTC; ahead=0 the current one, 1 the next"""
    loc = now_utc + dt.timedelta(hours=TZ); mon = (loc - dt.timedelta(days=loc.weekday())).date() + dt.timedelta(days=7 * ahead); sun = mon + dt.timedelta(days=6)
    start = dt.datetime.combine(mon, dt.time(0)) - dt.timedelta(hours=TZ)
    return mon, sun, start, start + dt.timedelta(days=7)


def latest_run(now, need_to):
    for k in range(0, 8):
        r = (now - dt.timedelta(hours=12 * k)).replace(minute=0, second=0, microsecond=0); r = r.replace(hour=0 if r.hour < 12 else 12)
        s = (need_to - r).total_seconds() / 3600; up = next((x for x in steps_of(0, 240) if x >= s), None)
        if up is not None and get(f'{ECM}/{r:%Y%m%d}/{r:%H}z/ifs/0p25/oper/{r:%Y%m%d}{r:%H}0000-{up}h-oper-fc.index', tries=2): return r
    first = need_to - dt.timedelta(hours=240); first = (first + dt.timedelta(hours=(12 - first.hour % 12) % 12)).replace(minute=0)
    raise SystemExit(f'no ECMWF run reaches the end of the week yet ({need_to:%d.%m %H:%M} UTC): HRES runs reach 240 h, the first one that covers it is {first:%d.%m %H} UTC '
                     f'(on the open-data mirror ~7–8 h later). Nothing invented: the maps wait for it.')


def bracket(h):
    """the published steps around hour h of a run (equal when h is a step)"""
    st = steps_of(0, 240); lo = max(x for x in st if x <= h + 1e-9); hi = min(x for x in st if x >= h - 1e-9); return lo, hi


def collect(now, ahead=0):
    """the week's mean 2t (°C) and total tp (mm) on the crop.
    Pieces: each past 12 hours from the run that started then (its steps 0–12), the rest from the latest run; the week's ends (19:00 UTC) fall between
    two steps: there 2t and the accumulated tp are interpolated linearly in time inside the same run (no value is invented beyond the two steps)."""
    mon, sun, ws, we = week_of(now, ahead); L = latest_run(now, we)
    pieces = []   # (run, hour_from, hour_to) — hours after the run's start, maybe fractional only at the week's ends
    b = (ws - dt.timedelta(hours=ws.hour % 12)).replace(minute=0)
    while b < L:
        a, z = max(ws, b), min(b + dt.timedelta(hours=12), L, we)
        if z > a: pieces.append((b, (a - b).total_seconds() / 3600, (z - b).total_seconds() / 3600))
        b += dt.timedelta(hours=12)
    a = max(ws, L)
    while a < we:
        z = min(a + dt.timedelta(hours=12) - dt.timedelta(hours=(a - L).total_seconds() / 3600 % 12), we)
        pieces.append((L, (a - L).total_seconds() / 3600, (z - L).total_seconds() / 3600)); a = z
    def hours_in(h0, h1): return [h0] + [x for x in steps_of(0, 240) if h0 < x < h1] + [h1]
    need = set()
    for r, h0, h1 in pieces:
        for h in hours_in(h0, h1): need.update((r, x) for x in bracket(h))
    need = sorted(need); log('week', mon, sun, 'UTC', ws, '→', we, 'latest run', L, len(pieces), 'pieces', len(need), 'fields')
    with cf.ThreadPoolExecutor(8) as ex: got = dict(zip(need, ex.map(lambda rs: field(*rs), need)))
    missing = [f'{r:%d.%m %H}z+{s}h' for (r, s), v in got.items() if v is None]
    def at(r, h, k):
        lo, hi = bracket(h); A, B = got.get((r, lo)), got.get((r, hi))
        if A is None or B is None: return None
        if hi == lo: return A[k][0]
        f = (h - lo) / (hi - lo); return A[k][0] * (1 - f) + B[k][0] * f
    any_ = next(v for v in got.values() if v is not None); lat, lon = any_['2t'][1], any_['2t'][2]
    tp = np.zeros_like(any_['tp'][0]); acc = np.zeros_like(tp); wsum = 0.0; parts = []; hours = 0.0; cacc = np.zeros_like(tp); cw = 0.0; samples = []
    for r, h0, h1 in pieces:
        A, Z = at(r, h0, 'tp'), at(r, h1, 'tp')
        if A is None or Z is None: continue
        d = np.maximum(Z - A, 0) * 1000.0; tp += d; hours += h1 - h0   # metres → mm; one run per piece: never summed twice
        hs = hours_in(h0, h1); vals = [at(r, h, '2t') for h in hs]
        if any(v is None for v in vals): continue
        vals = [v - 273.15 for v in vals]
        for k in range(1, len(hs)): w = hs[k] - hs[k - 1]; acc += (vals[k] + vals[k - 1]) / 2 * w; wsum += w   # trapezoids over time
        parts.append((d, sum(vals) / len(vals)))
        cs = [at(r, h, 'tcc') for h in hs]   # total cloud cover, the same pieces and the same trapezoids as the temperature
        if all(c is not None for c in cs):
            cs = [np.clip(c * (100.0 if np.nanmax(c) <= 1.01 else 1.0), 0, 100) for c in cs]   # 0–1 or %: always %
            for k in range(1, len(hs)): w = hs[k] - hs[k - 1]; cacc += (cs[k] + cs[k - 1]) / 2 * w; cw += w
            for h, c in zip(hs, cs): samples.append((r + dt.timedelta(hours=h), c))
    t2 = acc / max(wsum, 1e-9); tcc = cacc / max(cw, 1e-9)
    # the days: each local day's DAYTIME cloud (08:00–17:00 UTC+5 = 03–12 UTC) — a day is sunny when the sky is mostly clear while the sun is up
    days = []
    for i in range(7):
        d0 = ws + dt.timedelta(days=i, hours=8); d1 = d0 + dt.timedelta(hours=9)
        sel = [c for t, c in samples if d0 <= t <= d1]
        days.append(sum(sel) / len(sel) if sel else None)
    log('check: hours of cloud', round(cw, 2), 'days with daytime cloud', sum(d is not None for d in days))
    complete = not missing and abs(hours - 168) < 0.01 and abs(wsum - 168) < 0.01 and abs(cw - 168) < 0.01
    log('check: hours of precipitation', round(hours, 2), 'of temperature', round(wsum, 2), '(168 = the whole week)')
    return dict(mon=mon, sun=sun, run=L, t2=t2, tp=tp, tcc=tcc, days=days, lat=lat, lon=lon, missing=missing, complete=complete, parts=parts, ws=ws, hours=hours)


# ---------- the regions ----------
CENTRES = {'Andijon': (72.344, 40.783), 'Namangan': (71.673, 40.998), 'Farg‘ona': (71.784, 40.384), 'Qoraqalpog‘iston': (59.611, 42.461), 'Xorazm': (60.631, 41.55),
           'Navoiy': (65.374, 40.103), 'Surxondaryo': (67.278, 37.224), 'Samarqand': (66.976, 39.655), 'Toshkent viloyati': (69.36, 41.0), 'Sirdaryo': (68.78, 40.49),
           'Jizzax': (67.842, 40.116), 'Buxoro': (64.421, 39.768), 'Qashqadaryo': (65.79, 38.861), 'Toshkent shahri': (69.279, 41.311)}
NAMES = {'Andijon': ('Andijon', 'Андижан'), 'Namangan': ('Namangan', 'Наманган'), 'Farg‘ona': ('Farg‘ona', 'Фергана'), 'Qoraqalpog‘iston': ('Qoraqalpog‘iston', 'Каракалпакстан'),
         'Xorazm': ('Xorazm', 'Хорезм'), 'Navoiy': ('Navoiy', 'Навои'), 'Surxondaryo': ('Surxondaryo', 'Сурхандарья'), 'Samarqand': ('Samarqand', 'Самарканд'),
         'Toshkent viloyati': ('Toshkent vil.', 'Ташкентская обл.'), 'Sirdaryo': ('Sirdaryo', 'Сырдарья'), 'Jizzax': ('Jizzax', 'Джизак'), 'Buxoro': ('Buxoro', 'Бухара'),
         'Qashqadaryo': ('Qashqadaryo', 'Кашкадарья'), 'Toshkent shahri': ('Toshkent', 'Ташкент')}
ZONES = {'north': ['Qoraqalpog‘iston'], 'west': ['Xorazm', 'Buxoro'], 'centre': ['Navoiy', 'Samarqand', 'Jizzax', 'Sirdaryo'],
         'east': ['Toshkent shahri', 'Toshkent viloyati', 'Andijon', 'Namangan', 'Farg‘ona'], 'south': ['Qashqadaryo', 'Surxondaryo']}


def regions():
    from shapely.geometry import Polygon
    from shapely.ops import unary_union
    A = GEO.load()['regions']; out = []   # the regions of the shared borders module (consistent with the state border)
    for a in A:
        key = next(k for k in CENTRES if a['name']['uz'].startswith(k) or a['name']['uz'] == k)
        ps = [Polygon(r) for r in a['r']]; g = unary_union([p if p.is_valid else p.buffer(0) for p in ps])
        out.append(dict(key=key, geom=g, rings=a['r']))
    return out


def sample(F, lat, lon, x, y):
    """bilinear value at (lon x, lat y)"""
    fy = (lat[0] - y) / (lat[0] - lat[1]); fx = (x - lon[0]) / (lon[1] - lon[0]); j0, i0 = int(fy), int(fx); dy, dx = fy - j0, fx - i0
    return float(F[j0, i0] * (1 - dy) * (1 - dx) + F[j0, i0 + 1] * (1 - dy) * dx + F[j0 + 1, i0] * dy * (1 - dx) + F[j0 + 1, i0 + 1] * dy * dx)


def region_means(F, lat, lon, R):
    from shapely.geometry import Point
    LO, LA = np.meshgrid(lon, lat); out = {}
    for r in R:
        m = np.array([r['geom'].contains(Point(x, y)) for x, y in zip(LO.ravel(), LA.ravel())]).reshape(LO.shape)
        out[r['key']] = float(np.average(F[m], weights=np.cos(np.radians(LA[m])))) if m.any() else sample(F, lat, lon, *CENTRES[r['key']])
    return out


def normals(mon):
    """ERA5 1991–2020 at the regional centres, the same calendar dates: the week's mean temperature and total precipitation (None if not available)"""
    keys = list(CENTRES); q = dict(latitude=','.join(str(CENTRES[k][1]) for k in keys), longitude=','.join(str(CENTRES[k][0]) for k in keys),
                                    start_date='1991-01-01', end_date='2020-12-31', daily='temperature_2m_mean,precipitation_sum', timezone='Asia/Tashkent')
    for k in range(4):
        try:
            r = requests.get('https://archive-api.open-meteo.com/v1/archive', params=q, timeout=300)
            if r.ok: J = r.json(); break
            log('era5', r.status_code, r.text[:120])
        except Exception as e: log('era5', e)
        time.sleep(30 * (k + 1))
    else: return None
    J = J if isinstance(J, list) else [J]; md = [(mon + dt.timedelta(days=i)).strftime('%m-%d') for i in range(7)]; out = {}
    for k, j in zip(keys, J):
        d = j['daily']; T = {}; P = {}
        for t, a, b in zip(d['time'], d['temperature_2m_mean'], d['precipitation_sum']):
            if t[5:] in md and a is not None: T.setdefault(t[:4], []).append(a); P.setdefault(t[:4], []).append(b or 0)
        yrs = [y for y in T if len(T[y]) == 7]
        out[k] = dict(t=float(np.mean([np.mean(T[y]) for y in yrs])), p=float(np.mean([np.sum(P[y]) for y in yrs])), years=len(yrs)) if len(yrs) >= 25 else None
    return out


# ---------- the comment ----------
MON = {'uz': ['yanvar', 'fevral', 'mart', 'aprel', 'may', 'iyun', 'iyul', 'avgust', 'sentabr', 'oktabr', 'noyabr', 'dekabr'], 'ru': ['января', 'февраля', 'марта', 'апреля', 'мая', 'июня', 'июля', 'августа', 'сентября', 'октября', 'ноября', 'декабря']}
ZN = {'uz': dict(north='shimolda (Qoraqalpog‘iston)', west='g‘arbda (Xorazm, Buxoro)', centre='markazda', east='sharqda (Toshkent, Farg‘ona vodiysi)', south='janubda (Qashqadaryo, Surxondaryo)'),
      'ru': dict(north='на севере (Каракалпакстан)', west='на западе (Хорезм, Бухара)', centre='в центре', east='на востоке (Ташкент, Ферганская долина)', south='на юге (Кашкадарья, Сурхандарья)')}
INFO = {'uz': 'ℹ️ Manba: {src}. Osmon ob havo — mustaqil axborot loyihasi. Ushbu ma’lumotlar O‘zgidrometning rasmiy prognozi hisoblanmaydi. Rasmiy prognoz va ogohlantirishlar uchun O‘zgidrometga murojaat qiling.',
        'ru': 'ℹ️ Источник: {src}. Osmon ob havo — независимый информационный проект. Представленные данные не являются официальным прогнозом Узгидромета. За официальными прогнозами и предупреждениями обращайтесь в Узгидромет.'}
SRC = 'ECMWF Open Data (IFS HRES 0.25°)'   # the data are the open-data files, so this — not charts.ecmwf.int — is named (the brief: «указывай фактический источник»)
FOOT = '📣 @osmon_obhavo · 🤖 @ObHavo_ECMWF_bot'


def deg(v, d=0): v = round(v, d); s = f'{abs(v):.{d}f}'.replace('.', ','); return ('+' if v > 0 else '−' if v < 0 else '') + s + '°'
def mm(v): return f'{v:.0f}' if v >= 10 else f'{v:.1f}'.replace('.', ',')


def period(W, L):
    a, b = W['mon'], W['sun']; M = MON[L]
    if a.month == b.month: return f'{a.day}–{b.day}-{M[b.month - 1]} {b.year}' if L == 'uz' else f'{a.day}–{b.day} {M[b.month - 1]} {b.year}'
    if a.year == b.year: return f'{a.day}-{M[a.month - 1]} – {b.day}-{M[b.month - 1]} {b.year}' if L == 'uz' else f'{a.day} {M[a.month - 1]} – {b.day} {M[b.month - 1]} {b.year}'
    return f'{a.day}-{M[a.month - 1]} {a.year} – {b.day}-{M[b.month - 1]} {b.year}' if L == 'uz' else f'{a.day} {M[a.month - 1]} {a.year} – {b.day} {M[b.month - 1]} {b.year}'


def analyse(W, RT, RP, NT, CT, CP):
    """the facts the comment is written from (all from the maps' data): zone means, extremes, totals, the precipitation type, the deviation, the risks"""
    z = {k: float(np.mean([RT[r] for r in v])) for k, v in ZONES.items()}
    cold, warm = min(RT, key=RT.get), max(RT, key=RT.get); wet = sorted(RP, key=RP.get, reverse=True); dry = [k for k in RP if RP[k] < 1]
    # the precipitation type at each sample where it falls, weighted by the amount: snow ≤ 0 °C, sleet 0…2 °C, rain above (2 m temperature at the regional centres)
    kinds = {'snow': 0.0, 'sleet': 0.0, 'rain': 0.0}
    for d, tm in W['parts']:   # each 12-hour piece: its precipitation at the centre, typed by the piece's mean 2 m temperature there
        for k in CENTRES:
            pr = sample(d, W['lat'], W['lon'], *CENTRES[k]); tt = sample(tm, W['lat'], W['lon'], *CENTRES[k])
            if pr > 0.1: kinds['snow' if tt <= 0 else 'sleet' if tt <= 2 else 'rain'] += pr
    tot = sum(RP.values()) / len(RP)
    dev = None
    if NT and all(NT.get(k) for k in CENTRES):
        dT = np.mean([CT[k] - NT[k]['t'] for k in CENTRES]); dP = np.mean([CP[k] for k in CENTRES]) / max(np.mean([NT[k]['p'] for k in CENTRES]), 0.1)
        dev = dict(t=float(dT), p=float(dP))
    risks = []
    mins = {k: min(sample(tm, W['lat'], W['lon'], *CENTRES[k]) for _, tm in W['parts']) for k in CENTRES}   # the coldest 12 hours (their mean)
    kmin = min(mins, key=mins.get)
    if mins[kmin] <= -15: risks.append(('frost', kmin, mins[kmin]))
    if wet and RP[wet[0]] >= 20: risks.append(('wet', wet[0], RP[wet[0]]))
    return dict(zones=z, cold=cold, warm=warm, wet=wet[:3], dry=dry, kinds=kinds, mean_p=tot, dev=dev, risks=risks)


def comment(W, A, RT, RP, L):
    n = lambda k: NAMES[k][0 if L == 'uz' else 1]; Z = A['zones']; z = ZN[L]
    order = sorted(Z, key=Z.get)
    if L == 'uz':
        t = f"Haftalik o‘rtacha harorat {deg(RT[A['cold']], 1)} ({n(A['cold'])}) dan {deg(RT[A['warm']], 1)} ({n(A['warm'])}) gacha."   # the same numbers as the map
        if A['dev']: t += f" Iqlim me’yoriga (1991–2020) nisbatan o‘rtacha {deg(abs(A['dev']['t']), 1).lstrip('+')} {'iliqroq' if A['dev']['t'] > 0 else 'sovuqroq'}." if abs(A['dev']['t']) >= 0.5 else ' Harorat iqlim me’yoriga yaqin (1991–2020).'
        for r in A['risks']:
            if r[0] == 'frost': t += f" Kuchli sovuq: {n(r[1])}da {deg(r[2])} gacha."
        if A['mean_p'] < 1: p = 'Hafta davomida yog‘ingarchilik deyarli kutilmaydi.'
        else:
            kind = max(A['kinds'], key=A['kinds'].get); kn = {'snow': 'qor', 'sleet': 'qor aralash yomg‘ir', 'rain': 'yomg‘ir'}[kind]
            p = f"Eng ko‘p yog‘in — {', '.join(f'{n(k)} ({mm(RP[k])} mm)' for k in A['wet'] if RP[k] >= 1)}; asosan {kn} ko‘rinishida."
            if A['dry']: p += f" {len(A['dry'])} ta hududda yog‘in deyarli bo‘lmaydi."
        if A['dev'] and A['mean_p'] >= 1: p += f" Bu iqlim me’yorining taxminan {round(A['dev']['p'] * 100)} %."
        for r in A['risks']:
            if r[0] == 'wet': p += f" {n(r[1])}da ko‘p yog‘in: haftada {mm(r[2])} mm."
    else:
        t = f"Средняя температура за неделю — от {deg(RT[A['cold']], 1)} ({n(A['cold'])}) до {deg(RT[A['warm']], 1)} ({n(A['warm'])})."   # the same numbers as the map
        if A['dev']: t += f" Относительно климатической нормы 1991–2020 в среднем на {deg(abs(A['dev']['t']), 1).lstrip('+')} {'теплее' if A['dev']['t'] > 0 else 'холоднее'}." if abs(A['dev']['t']) >= 0.5 else ' Температура около климатической нормы 1991–2020.'
        for r in A['risks']:
            if r[0] == 'frost': t += f" Сильные морозы: {n(r[1])} — до {deg(r[2])}."
        if A['mean_p'] < 1: p = 'Существенных осадков на неделе не ожидается.'
        else:
            kind = max(A['kinds'], key=A['kinds'].get); kn = {'snow': 'снег', 'sleet': 'мокрый снег', 'rain': 'дождь'}[kind]
            p = f"Больше всего осадков — {', '.join(f'{n(k)} ({mm(RP[k])} мм)' for k in A['wet'] if RP[k] >= 1)}; преимущественно {kn}."
            if A['dry']: p += f" В {len(A['dry'])} регионах осадков почти не будет."
        if A['dev'] and A['mean_p'] >= 1: p += f" Это около {round(A['dev']['p'] * 100)} % климатической нормы."
        for r in A['risks']:
            if r[0] == 'wet': p += f" Обильные осадки: {n(r[1])} — {mm(r[2])} мм за неделю."
    return dict(t=t, p=p)


WD = {'uz': ['dushanba', 'seshanba', 'chorshanba', 'payshanba', 'juma', 'shanba', 'yakshanba'], 'ru': ['понедельник', 'вторник', 'среда', 'четверг', 'пятница', 'суббота', 'воскресенье']}   # in full (owner, 23.12)


def cloud_comment(W, RC, UZD, SUN, L):
    """the clouds in two sentences: the week's range, and which days are mostly sunny / overcast across the country (daytime cloud, by area)"""
    n = lambda k: NAMES[k][0 if L == 'uz' else 1]; lo, hi = min(RC, key=RC.get), max(RC, key=RC.get)
    day = lambda i: f"{WD[L][i]} {(W['mon'] + dt.timedelta(days=i)).day}"
    sunny = [day(i) for i, v in enumerate(UZD) if v is not None and v < 30]; grey = [day(i) for i, v in enumerate(UZD) if v is not None and v >= 70]
    if L == 'uz':
        t = f"Haftalik o‘rtacha bulutlilik {RC[lo]:.0f} % ({n(lo)}) dan {RC[hi]:.0f} % ({n(hi)}) gacha. "
        t += (f"Asosan quyoshli kunlar: {', '.join(sunny)}." if sunny else "Butun mamlakat bo‘yicha aniq quyoshli kun kutilmaydi.")
        if grey: t += f" Qovog‘i soliq: {', '.join(grey)}."
    else:
        t = f"Средняя облачность за неделю — от {RC[lo]:.0f} % ({n(lo)}) до {RC[hi]:.0f} % ({n(hi)}). "
        t += (f"Преимущественно солнечные дни: {', '.join(sunny)}." if sunny else "Явно солнечных дней по всей стране не ожидается.")
        if grey: t += f" Пасмурно: {', '.join(grey)}."
    return t


CAP = 1024   # Telegram's caption limit, counted in UTF-16 units of the text without the HTML tags


def tg_len(html_text):
    import html, re
    return len(html.unescape(re.sub(r'<[^>]+>', '', html_text)).encode('utf-16-le')) // 2


def short_lines(W, A, RT, RP, UZD, L, level):
    """the analysis in three short quoted lines; level 0 = the fullest, higher = shorter (used only if the caption would not fit)"""
    n = lambda k: NAMES[k][0 if L == 'uz' else 1]; ru = L == 'ru'
    dv = A['dev']['t'] if A['dev'] else None; fr = next((r for r in A['risks'] if r[0] == 'frost'), None)
    t = (f"🌡 {deg(RT[A['cold']], 1)} ({n(A['cold'])}) … {deg(RT[A['warm']], 1)} ({n(A['warm'])})" if level < 2 else f"🌡 {deg(RT[A['cold']], 1)} … {deg(RT[A['warm']], 1)}")
    if dv is not None and abs(dv) >= 0.5: t += (f", на {abs(dv):.1f}° {'выше' if dv > 0 else 'ниже'} нормы" if ru else f", me’yordan {abs(dv):.1f}° {'yuqori' if dv > 0 else 'past'}").replace('.', ',')
    if fr and level < 1: t += f"; мороз до {deg(fr[2])}" if ru else f"; sovuq {deg(fr[2])} gacha"
    t += '.'
    if A['mean_p'] < 1: p = '🌧 Существенных осадков нет.' if ru else '🌧 Sezilarli yog‘in yo‘q.'
    else:
        k = A['wet'][0]; kind = max(A['kinds'], key=A['kinds'].get)
        kn = ({'snow': 'снег', 'sleet': 'мокрый снег', 'rain': 'дождь'} if ru else {'snow': 'qor', 'sleet': 'qor aralash yomg‘ir', 'rain': 'yomg‘ir'})[kind]
        p = (f"🌧 Больше всего — {n(k)}, {mm(RP[k])} мм; {kn}" if ru else f"🌧 Eng ko‘p — {n(k)}, {mm(RP[k])} mm; {kn}")
        if A['dry'] and level < 3: p += f"; почти сухо в {len(A['dry'])} регионах" if ru else f"; {len(A['dry'])} ta hududda deyarli quruq"
        p += '.'
    day = lambda i: f"{WD[L][i]} {(W['mon'] + dt.timedelta(days=i)).day}"
    sunny = [day(i) for i, v in enumerate(UZD) if v is not None and v < 30]; grey = [day(i) for i, v in enumerate(UZD) if v is not None and v >= 70]
    c = (f"☀️ Солнечно: {', '.join(sunny)}" if ru else f"☀️ Quyoshli: {', '.join(sunny)}") if sunny else ('☀️ Солнечных дней мало' if ru else '☀️ Quyoshli kunlar kam')
    if grey and level < 2: c += f"; пасмурно: {', '.join(grey)}" if ru else f"; bulutli: {', '.join(grey)}"
    return t, p, c + '.'


def caption(W, A, RT, RP, UZD, langs=('uz', 'ru')):
    """the ONE caption under the album (owner, 22.12): both languages as quotes, the information block as a quote under every post, the footer —
    all within Telegram's 1024; if it would not fit, the lines get shorter (never the information block)"""
    import html
    e = html.escape
    for level in range(4):
        parts = []
        for L, head in [x for x in (('uz', 'Haftalik prognoz'), ('ru', 'Прогноз на неделю')) if x[0] in langs]:   # no flags (owner, 22.12)
            t, p, c = short_lines(W, A, RT, RP, UZD, L, level)
            parts.append(f"<b>{head} · {e(period(W, L))}</b>\n<blockquote>{e(t)}\n{e(p)}\n{e(c)}</blockquote>")
        info = '<blockquote expandable>' + '\n\n'.join(e(INFO[L].format(src=SRC)) for L in langs) + '</blockquote>'
        cap = '\n\n'.join(parts) + '\n\n' + info + '\n' + FOOT
        if tg_len(cap) <= CAP: return cap, level
    return cap, level


def post_text(W, C):
    """the bilingual comment under the album (a message of its own: with the information block it is longer than a caption may be — 1024)"""
    import html
    e = html.escape
    uz = f"<b>Haftalik ob-havo tahlili</b>\n📅 {period(W, 'uz')}\n<blockquote>🌡 {e(C['uz']['t'])}</blockquote>\n<blockquote>🌧 {e(C['uz']['p'])}</blockquote>\n<blockquote>☀️ {e(C['uz'].get('c', ''))}</blockquote>"
    ru = f"<b>Анализ погоды на неделю</b>\n📅 {period(W, 'ru')}\n<blockquote>🌡 {e(C['ru']['t'])}</blockquote>\n<blockquote>🌧 {e(C['ru']['p'])}</blockquote>\n<blockquote>☀️ {e(C['ru'].get('c', ''))}</blockquote>"
    note = '' if W['complete'] else '\n⚠️ Ma’lumotlar to‘liq emas · Данные неполные: ' + ', '.join(W['missing'][:4])
    return f"{uz}\n\n{ru}{note}\n\n<i>{e(INFO['uz'].format(src=SRC))}</i>\n<i>{e(INFO['ru'].format(src=SRC))}</i>\n\n{FOOT}"


# ---------- the maps ----------
TX = {'uz': dict(t='Haftalik o‘rtacha havo harorati, °C', p='Haftalik jami yog‘in miqdori, mm', c='Haftalik o‘rtacha bulutlilik, %', u_t='°C', u_p='mm', u_c='%',
                 card_c='Qiymatlar — viloyat bo‘yicha o‘rtacha bulutlilik; ☀ — quyoshli kunlar soni (kunduzi bulutlilik 30 % dan kam)',
                 cl_names=['ochiq', 'kam bulutli', 'qisman', 'o‘zgaruvchan', 'bulutli', 'qovog‘i soliq'], src='Manba', run='prognoz sikli', upd='yangilandi',
                 card_t='Qiymatlar — viloyat hududi bo‘yicha o‘rtacha', card_p='Qiymatlar — viloyat hududi bo‘yicha o‘rtacha yig‘indi', inc='ma’lumotlar to‘liq emas'),
      'ru': dict(t='Средняя температура за неделю, °C', p='Суммарные осадки за неделю, мм', c='Средняя облачность за неделю, %', u_t='°C', u_p='мм', u_c='%',
                 card_c='Значения — средняя облачность области; ☀ — число солнечных дней (днём облачность меньше 30 %)',
                 cl_names=['ясно', 'малооблачно', 'перем.', 'с прояснен.', 'облачно', 'пасмурно'], src='Источник', run='прогнозный цикл', upd='обновлено',
                 card_t='Значения — среднее по площади области', card_p='Значения — средняя по площади области сумма', inc='данные неполные')}
NAMEC = {k: v for k, v in NAMES.items()}; NAMEC['Toshkent viloyati'] = ('Toshkent viloyati', 'Ташкентская обл.')

# the ONE temperature palette of every weekly map (fixed, −30…+40 °C): violet frost, blue and light blue below zero, a light neutral at 0,
# then green, yellow, orange and red; the colour of a value is the same on the map, in the card and on the scale
T_LO, T_HI = -30, 40
T_STOPS = [(-30, '#3f0d6e'), (-22, '#6a3fa0'), (-16, '#3b4fb8'), (-10, '#2f7fd0'), (-5, '#6fb4ea'), (-1.5, '#c4e2f7'), (0, '#f4f4ef'), (1.5, '#dcefc6'),
           (6, '#9fd38a'), (12, '#f2e27a'), (20, '#f7b34f'), (28, '#ec6f36'), (34, '#c9302c'), (40, '#7f1022')]
# the classic accumulated-precipitation classes (fixed): 0 · 0,5 · 1 · 2 · 5 · 10 · 20 · 30 · 50+ mm
P_EDGES = [0, 0.5, 1, 2, 5, 10, 20, 30, 50, 1000]
P_COLS = ['#f3f4f6', '#d6efd0', '#9fd89a', '#4fb7a6', '#62b3e3', '#2a7fd0', '#1f3e99', '#6d4bb3', '#3d0f6e']


C_EDGES = [0, 10, 30, 50, 70, 90, 100]   # total cloud cover classes, %: clear · few · scattered · broken · cloudy · overcast
C_COLS = ['#fff1bf', '#fbe7a6', '#eef0f2', '#d3d8df', '#aeb7c3', '#86909f']


def classes(kind):
    if kind == 't':
        lev = list(range(T_LO, T_HI + 1, 2)); cm = tcmap()
        return lev, [cm(((a + b) / 2 - T_LO) / (T_HI - T_LO)) for a, b in zip(lev[:-1], lev[1:])]
    if kind == 'p': return P_EDGES, P_COLS
    return C_EDGES, C_COLS


def tcmap():
    from matplotlib.colors import LinearSegmentedColormap
    return LinearSegmentedColormap.from_list('osmon_t', [((v - T_LO) / (T_HI - T_LO), c) for v, c in T_STOPS], N=1024)


def proj():
    """Lambert conformal conic for Uzbekistan (standard parallels 38° and 44°, central meridian 64.5°): true shapes, no stretching"""
    import pyproj
    return pyproj.Transformer.from_crs('EPSG:4326', '+proj=lcc +lat_1=38 +lat_2=44 +lat_0=41 +lon_0=64.5 +datum=WGS84 +units=km', always_xy=True)


DENSE = {'Toshkent', 'Toshkent viloyati', 'Sirdaryo', 'Jizzax', 'Namangan', 'Andijon', 'Farg‘ona'}   # the crowded east: their labels always go outside Uzbekistan


def place_labels(anchors, sizes, bounds, uzpoly, hard, dense):
    """the automatic placement of the region labels (pixels, y down).
    Each label: the nearest good place around its point. The crowded east goes outside Uzbekistan (with a thin leader); a large region may keep
    its label inside, next to its point, if that costs less than a long leader. Never: a label on another label, on a point, on a neighbour's name,
    outside the picture; a leader across another leader or a label. A few passes, each label re-placed against all the others."""
    from shapely.geometry import box as B, LineString, Point
    from shapely.prepared import prep
    from shapely.ops import nearest_points
    U = prep(uzpoly); pts = {k: Point(v) for k, v in anchors.items()}; HB = [B(*h) for h in hard]
    def cands(k):
        px, py = anchors[k]; w, h = sizes[k]; out = []
        for r in range(0, 640, 8):
            for a in range(0, 360, 10 if r else 360):
                cx, cy = px + r * math.cos(math.radians(a)), py - r * math.sin(math.radians(a))
                out.append(B(cx - w / 2, cy - h / 2, cx + w / 2, cy + h / 2))
        return out
    pool = {k: cands(k) for k in anchors}
    def leader(k, b):
        if b.distance(pts[k]) < 7: return None
        return LineString([pts[k], nearest_points(b, pts[k])[0]])
    def cost(k, b, placed):
        x0, y0, x1, y1 = b.bounds
        if x0 < bounds[0] or y0 < bounds[1] or x1 > bounds[2] or y1 > bounds[3]: return None
        ln = leader(k, b); gb = b.buffer(5)
        for q, (bq, lq) in placed.items():
            if q == k: continue
            if gb.intersects(bq) or (ln is not None and (ln.intersects(bq) or (lq is not None and ln.intersects(lq)))) or (lq is not None and gb.intersects(lq)): return None
        if any(gb.intersects(h) for h in HB): return None
        if any(q != k and b.buffer(8).contains(pts[q]) for q in pts): return None
        if ln is not None and any(q != k and ln.distance(pts[q]) < 6 for q in pts): return None
        ov = b.intersection(uzpoly).area / b.area if U.intersects(b) else 0.0
        if ov > 0.02: return None   # every label outside Uzbekistan: the map stays clear
        L_ = 0 if ln is None else ln.length
        inside = 0 if ln is None else ln.intersection(uzpoly).length   # a leader over the map costs more than one over the neighbours
        return L_ * 1.0 + inside * 0.8 + (0 if ln is None or L_ > 14 else 40)
    order = sorted(anchors, key=lambda k: (k not in dense, -sum(1 for q in anchors.values() if math.dist(q, anchors[k]) < 220)))
    placed = {}
    for it in range(3):
        for k in order:
            best = None
            for b in pool[k]:
                c = cost(k, b, placed)
                if c is not None and (best is None or c < best[0]): best = (c, b)
                if best is not None and best[0] < 1: break
            if best is None and k not in placed: best = (0, pool[k][0])
            if best is not None: placed[k] = (best[1], leader(k, best[1]))
    return {k: (b.bounds, ln) for k, (b, ln) in placed.items()}


def draw(W, F, kind, L, R, vals, out, sun=None):
    import matplotlib; matplotlib.use('Agg'); import matplotlib.pyplot as plt
    plt.rcParams['font.family'] = ['Inter', 'DejaVu Sans']
    from matplotlib.path import Path as MP
    from matplotlib.patches import PathPatch, FancyBboxPatch
    from matplotlib.colors import BoundaryNorm, ListedColormap, Normalize
    from shapely.geometry import LineString, Polygon
    from shapely.ops import unary_union
    X = TX[L]; P = proj(); fig = plt.figure(figsize=(19.2, 10.8), dpi=100, facecolor='#f6f7f9')
    # the map takes most of the picture: under the header (12 %), over the scale and the source (14 %)
    AX = [0.0, 0.135, 1.0, 0.758]; ax = fig.add_axes(AX); ax.set_facecolor('#eceff3'); ax.axis('off')
    SC = 0.82   # pixels per km (≈10 % larger than before); the view is centred on Uzbekistan
    VX = (9 - 1920 / SC / 2, 9 + 1920 / SC / 2); VY = (52.5 - AX[3] * 1080 / SC / 2, 52.5 + AX[3] * 1080 / SC / 2)
    # the field on the projected plane: a fine raster, each pixel's value read back from the 0.25° grid (bicubic, no extra smoothing)
    from scipy.ndimage import map_coordinates
    lat, lon = W['lat'], W['lon']; x0, y0 = P.transform(55.6, 36.9); x1, y1 = P.transform(73.4, 45.9)
    gx = np.linspace(-760, 780, 1500); gy = np.linspace(-470, 570, 1010); GX, GY = np.meshgrid(gx, gy[::-1])
    LO, LA = P.transform(GX, GY, direction='INVERSE'); fi = (lat[0] - LA) / (lat[0] - lat[1]); fj = (LO - lon[0]) / (lon[1] - lon[0])
    Z = map_coordinates(F.astype(np.float64), [fi, fj], order=3, mode='nearest')
    ext = (gx[0], gx[-1], gy[0], gy[-1])
    # the field in the LEGEND's classes (owner, 22.12): filled bands with a thin line on every class edge — the same edges as the scale
    lev, cols = classes(kind); Zs = Z[::2, ::2]; xs, ys = gx[::2], gy[::-1][::2]
    Zs = np.clip(Zs, lev[0] + 1e-6, lev[-1] - 1e-6)
    im = ax.contourf(xs, ys, Zs, levels=lev, colors=cols, zorder=2, antialiased=True)
    edges = [v for v in lev[1:-1] if not (kind == 't' and v == 0)]
    iso = ax.contour(xs, ys, Zs, levels=edges, colors='#26324a', linewidths=0.45, alpha=0.5, zorder=2.2)
    pr = lambda ring: np.column_stack(P.transform(np.asarray(ring)[:, 0], np.asarray(ring)[:, 1]))
    UZ = unary_union([Polygon(r) for r in GEO.load()['uz']]); UZp = [g for g in ([UZ] if UZ.geom_type == 'Polygon' else UZ.geoms)]   # the same outline clips the field and draws the border
    verts, codes = [], []
    for g in UZp: v = pr(np.asarray(g.exterior.coords)); verts += list(v); codes += [MP.MOVETO] + [MP.LINETO] * (len(v) - 2) + [MP.CLOSEPOLY]
    clip = PathPatch(MP(verts, codes), transform=ax.transData, fc='none', ec='none'); ax.add_patch(clip); im.set_clip_path(clip); iso.set_clip_path(clip); ax.add_patch(PathPatch(MP(verts, codes), fc='#e3e7ec', ec='none', zorder=1.5))
    if kind == 't':   # the 0 °C line, marked on the map
        cs = ax.contour(xs, ys, Zs, levels=[0], colors='#14233a', linewidths=1.1, linestyles='dashed', zorder=2.3); cs.set_clip_path(clip)
    # the neighbours: thin grey borders, kept off Uzbekistan's own border (another source: they would double it)
    # the borders: ONE consistent geometry for all Osmon maps (tools/geo/osmon_geo.py) — the state border once, the regions, the neighbours
    GEO.draw(ax, lambda lo, la: P.transform(lo, la), z=3)
    nb = {'uz': [('QOZOG‘ISTON', 66.8, 45.0), ('TURKMANISTON', 59.6, 38.9), ('QIRG‘IZISTON', 73.4, 42.3), ('TOJIKISTON', 70.6, 38.5), ('AFG‘ONISTON', 66.2, 37.05)],
          'ru': [('КАЗАХСТАН', 66.8, 45.0), ('ТУРКМЕНИСТАН', 59.6, 38.9), ('КЫРГЫЗСТАН', 73.4, 42.3), ('ТАДЖИКИСТАН', 70.6, 38.5), ('АФГАНИСТАН', 66.2, 37.05)]}[L]
    nbt = []
    for nm, a, b in nb: x_, y_ = P.transform(a, b); nbt.append(ax.text(x_, y_, nm, fontsize=14, color='#a3adba', ha='center', va='center', fontweight='bold', zorder=2.6))
    ax.set_xlim(*VX); ax.set_ylim(*VY); ax.set_aspect('equal')   # equal: a km is a km both ways — no stretching
    fig.canvas.draw()
    # the labels: the name over the value, compact text with a thin white halo; placed automatically (place_labels)
    import matplotlib.patheffects as pe
    from shapely.geometry import Polygon as SP
    T2D = ax.transData; H_ = fig.get_size_inches()[1] * fig.dpi; rend = fig.canvas.get_renderer()
    pix = lambda x, y: (T2D.transform((x, y))[0], H_ - T2D.transform((x, y))[1])
    anchors = {k: pix(*P.transform(*CENTRES[k])) for k in CENTRES}
    uzpix = unary_union([SP([pix(x, y) for x, y in pr(np.asarray(g.exterior.coords))]) for g in UZp]).buffer(4)
    bb = ax.get_window_extent(); bounds = (12, H_ - bb.y1 + 10, bb.x1 - 12, H_ - bb.y0 - 6)
    hard = [(e.x0 - 4, H_ - e.y1 - 2, e.x1 + 4, H_ - e.y0 + 2) for e in (t.get_window_extent(rend) for t in nbt)]
    halo = [pe.withStroke(linewidth=3.2, foreground=(1, 1, 1, 0.92))]
    fv = {'t': lambda k: deg(vals[k], 1), 'p': lambda k: f'{mm(vals[k])} {X["u_p"]}',
          'c': lambda k: f'{vals[k]:.0f} %' + (f'  ☀{sun[k]}' if sun else '')}[kind]
    txt = {k: (NAMEC[k][0 if L == 'uz' else 1], fv(k)) for k in CENTRES}
    sizes = {}
    for k, (nm, vv) in txt.items():
        a = fig.text(0, 0, nm, fontsize=12, fontweight='semibold'); b = fig.text(0, 0, vv, fontsize=18, fontweight='bold')
        e1, e2 = a.get_window_extent(rend), b.get_window_extent(rend); a.remove(); b.remove()
        sizes[k] = (max(e1.width, e2.width) + 8, e1.height + e2.height + 4)
    lab = place_labels(anchors, sizes, bounds, uzpix, hard, DENSE)
    F2 = lambda x, y: fig.transFigure.inverted().transform((x, H_ - y))
    for k, ((x0, y0, x1, y1), ln) in lab.items():
        px, py = anchors[k]; nm, vv = txt[k]
        if ln is not None:
            (ax_, ay_), (bx_, by_) = ln.coords
            fig.add_artist(plt.Line2D(*zip(F2(ax_, ay_), F2(bx_, by_)), transform=fig.transFigure, color='#33415a', lw=0.8, alpha=0.85, zorder=8,
                                      path_effects=[pe.withStroke(linewidth=2.2, foreground=(1, 1, 1, 0.7))]))
        fig.add_artist(plt.Line2D([F2(px, py)[0]], [F2(px, py)[1]], transform=fig.transFigure, marker='o', ms=5, mfc='#14233a', mec='white', mew=1.2, zorder=9))
        cx = (x0 + x1) / 2; fx, fy_top = F2(cx, y0); _, fy_bot = F2(cx, y1)
        fig.text(fx, fy_top, nm, fontsize=12, fontweight='semibold', color='#3b4a62', ha='center', va='top', zorder=11, path_effects=halo)
        fig.text(fx, fy_bot, vv, fontsize=18, fontweight='bold', color='#14233a', ha='center', va='bottom', zorder=11, path_effects=halo)
    # the header: the Osmon mark, the title, the period — balanced on one line
    fig.patches.append(plt.Rectangle((0, 0.895), 1, 0.105, transform=fig.transFigure, fc='#14233a', zorder=0))
    mk = ROOT / 'assets' / 'brand' / 'horizon' / 'mark.png'
    if mk.exists(): a2 = fig.add_axes([0.012, 0.905, 0.05, 0.085], zorder=10); a2.imshow(plt.imread(mk)); a2.axis('off')
    fig.text(0.066, 0.947, 'osmon', fontsize=30, fontweight='bold', color='white', va='center')
    fig.text(0.155, 0.947, X[kind], fontsize=27, fontweight='bold', color='white', va='center')
    fig.text(0.985, 0.947, period(W, L), fontsize=27, fontweight='bold', color='#ffd29c', va='center', ha='right')
    # the scale: fixed, both ends signed, 0 °C marked; the precipitation classes as equal steps with their limits
    import matplotlib as mpl
    cax = fig.add_axes([0.2, 0.083, 0.6, 0.024])
    lev, cols = classes(kind); n = len(cols)
    if kind == 't':   # 2-degree classes; labels every 10 °C, both ends signed, 0 °C marked
        cb = mpl.colorbar.ColorbarBase(cax, cmap=ListedColormap(cols), norm=BoundaryNorm(lev, n), orientation='horizontal', spacing='proportional')
        tk = list(range(T_LO, T_HI + 1, 10)); cb.set_ticks(tk); cb.set_ticklabels([deg(v) if v else '0°' for v in tk])
        cax.axvline(0, color='#14233a', lw=2.2); cax.text(0, 1.25, '0 °C', transform=cax.get_xaxis_transform(), ha='center', va='bottom', fontsize=13, fontweight='bold', color='#14233a')
    else:             # the classes as equal steps, each edge labelled
        cb = mpl.colorbar.ColorbarBase(cax, cmap=ListedColormap(cols), norm=Normalize(0, n), orientation='horizontal')
        if kind == 'p': cb.set_ticks(list(range(n))); cb.set_ticklabels(['0', '0,5', '1', '2', '5', '10', '20', '30', '50+'])
        else: cb.set_ticks(list(range(n + 1))); cb.set_ticklabels([f'{v}' for v in lev])
        for i in range(1, n): cax.axvline(i, color='#26324a', lw=0.6, alpha=0.5)
        if kind == 'c':
            for i, nm in enumerate(X['cl_names']): cax.text(i + 0.5, 1.25, nm, transform=cax.get_xaxis_transform(), ha='center', va='bottom', fontsize=11.5, color='#33415a')
    cb.ax.tick_params(labelsize=14, colors='#14233a', length=4); cb.outline.set_edgecolor('#9aa5b4')
    fig.text(0.19, 0.095, X['u_' + kind], fontsize=18, fontweight='bold', color='#14233a', ha='right', va='center')
    # the source, the cycle, the update — readable; what the cards show
    now = dt.datetime.utcnow() + dt.timedelta(hours=TZ)
    fig.text(0.015, 0.03, f"{X['src']}: ECMWF IFS HRES 0.25° (Open Data) · {X['run']} {W['run']:%d.%m.%Y %H} UTC" + ('' if W['complete'] else f" · ⚠ {X['inc']}"),
             fontsize=15, color='#33415a')
    fig.text(0.015, 0.006, X['card_' + kind], fontsize=13, color='#4d6079')
    sl = ROOT / 'assets' / 'brand' / 'horizon' / 'seal.png'
    if sl.exists(): a3 = fig.add_axes([0.915, 0.012, 0.075, 0.12], zorder=10); a3.imshow(plt.imread(sl), alpha=0.85); a3.axis('off')   # compact, half-transparent, lower right
    fig.savefig(out, dpi=100, facecolor=fig.get_facecolor()); plt.close(fig)


def main():
    out = pathlib.Path(sys.argv[1]); out.mkdir(parents=True, exist_ok=True); now = dt.datetime.utcnow()
    ahead = 1 if len(sys.argv) > 2 and sys.argv[2] == 'next' else 0
    W = collect(now, ahead); R = regions(); log('complete', W['complete'], 'missing', W['missing'][:6])
    RT, RP = region_means(W['t2'], W['lat'], W['lon'], R), region_means(W['tp'], W['lat'], W['lon'], R)
    CT = {k: sample(W['t2'], W['lat'], W['lon'], *CENTRES[k]) for k in CENTRES}; CP = {k: sample(W['tp'], W['lat'], W['lon'], *CENTRES[k]) for k in CENTRES}
    NT = normals(W['mon']); A = analyse(W, RT, RP, NT, CT, CP); C = {L: comment(W, A, RT, RP, L) for L in ('uz', 'ru')}
    # clouds: the week's mean cloud cover; the sunny days — a day whose DAYTIME cloud is under 30 % (per region, and for the whole country by area)
    RC = region_means(W['tcc'], W['lat'], W['lon'], R); area = {r['key']: r['geom'].area for r in R}
    DR = [region_means(f, W['lat'], W['lon'], R) if f is not None else None for f in W['days']]
    SUN = {k: sum(1 for d in DR if d is not None and d[k] < 30) for k in CENTRES}
    UZD = [None if d is None else sum(d[k] * area[k] for k in area) / sum(area.values()) for d in DR]
    for L in ('uz', 'ru'): C[L]['c'] = cloud_comment(W, RC, UZD, SUN, L)
    for L in ('uz', 'ru'):
        draw(W, W['t2'], 't', L, R, RT, out / f'week_temp_{L}.png'); draw(W, W['tp'], 'p', L, R, RP, out / f'week_precip_{L}.png')   # the labels: area means (one method)
        draw(W, W['tcc'], 'c', L, R, RC, out / f'week_cloud_{L}.png', SUN)
    txt = post_text(W, C); (out / 'post.html').write_text(txt)
    cap, lvl = caption(W, A, RT, RP, UZD); (out / 'caption.html').write_text(cap); log('caption', tg_len(cap), 'of', CAP, 'level', lvl)
    one = {L: caption(W, A, RT, RP, UZD, (L,))[0] for L in ('uz', 'ru')}   # the bot: one language
    json.dump(dict(week=[str(W['mon']), str(W['sun'])], run=W['run'].strftime('%Y-%m-%dT%HZ'), complete=W['complete'], missing=W['missing'], made=now.strftime('%Y-%m-%dT%H:%MZ'),
                   centres_t=CT, centres_p=CP, regions_t=RT, regions_p=RP, regions_cloud=RC, sunny_days=SUN, uz_daytime_cloud=UZD, normals=NT, analysis={k: v for k, v in A.items() if k != 'kinds'} | {'kinds': A['kinds']}, comment=C, post=txt, post_len=len(txt), caption=cap, caption_len=tg_len(cap), caption_one=one, monday=str(W['mon']), files={L: [f'week_{x}_{L}.png' for x in ('temp', 'precip', 'cloud')] for L in ('uz', 'ru')}),
              open(out / 'week.json', 'w'), ensure_ascii=False, indent=1, default=str)
    log('done', len(txt), 'chars in the comment')


if __name__ == '__main__':
    main()
