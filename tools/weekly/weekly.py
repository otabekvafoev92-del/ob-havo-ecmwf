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


def field(run, step, params=('2t', 'tp')):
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


def week_of(now_utc):
    loc = now_utc + dt.timedelta(hours=TZ); mon = (loc - dt.timedelta(days=loc.weekday())).date(); sun = mon + dt.timedelta(days=6)
    start = dt.datetime.combine(mon, dt.time(0)) - dt.timedelta(hours=6)   # Monday 00 Tashkent ≈ Sunday 18 UTC (one hour earlier)
    return mon, sun, start, start + dt.timedelta(days=7)


def latest_run(now, need_to):
    for k in range(0, 8):
        r = (now - dt.timedelta(hours=12 * k)).replace(minute=0, second=0, microsecond=0); r = r.replace(hour=0 if r.hour < 12 else 12)
        s = int((need_to - r).total_seconds() // 3600)
        if s <= 240 and get(f'{ECM}/{r:%Y%m%d}/{r:%H}z/ifs/0p25/oper/{r:%Y%m%d}{r:%H}0000-{max(s, 0)}h-oper-fc.index', tries=2): return r
    raise SystemExit('no ECMWF run reaching the end of the week')


def collect(now):
    """the week's mean 2t (°C) and total tp (mm) on the crop; the plan of pieces and what was missing"""
    mon, sun, ws, we = week_of(now); L = latest_run(now, we)
    pieces = []   # (run, step_from, step_to)
    b = ws.replace(hour=0 if ws.hour < 12 else 12)
    while b < L:
        a, z = max(ws, b), min(b + dt.timedelta(hours=12), L, we)
        if z > a: pieces.append((b, int((a - b).total_seconds() // 3600), int((z - b).total_seconds() // 3600)))
        b += dt.timedelta(hours=12)
    a = max(ws, L)   # the rest of the week from the latest run, in 12-hour pieces of that one run (the precipitation type needs the time; still one run per piece)
    while a < we:
        z = min(a + dt.timedelta(hours=12), we); pieces.append((L, int((a - L).total_seconds() // 3600), int((z - L).total_seconds() // 3600))); a = z
    need = sorted({(r, s) for r, s0, s1 in pieces for s in steps_of(s0, s1)})
    log('week', mon, sun, 'latest run', L, len(pieces), 'pieces', len(need), 'fields')
    with cf.ThreadPoolExecutor(8) as ex: got = dict(zip(need, ex.map(lambda rs: field(*rs), need)))
    missing = [f'{r:%d.%m %H}z+{s}h' for (r, s), v in got.items() if v is None]
    lat = lon = None; tp = None; samples = []; parts = []
    for r, s0, s1 in pieces:
        A, Z = got.get((r, s0)), got.get((r, s1))
        if A is None or Z is None: continue
        d = np.maximum(Z['tp'][0] - A['tp'][0], 0) * 1000.0; tp = d if tp is None else tp + d   # metres → mm, one run per piece
        tm = [got[(r, s)]['2t'][0] - 273.15 for s in steps_of(s0, s1) if got.get((r, s)) is not None]; parts.append((d, np.mean(tm, 0)))
        for s in steps_of(s0, s1):
            v = got.get((r, s))
            if v is not None: samples.append((r + dt.timedelta(hours=s), v['2t'][0] - 273.15)); lat, lon = v['2t'][1], v['2t'][2]
    samples.sort(key=lambda x: x[0]); ts = np.array([(t - ws).total_seconds() / 3600 for t, _ in samples]); vs = np.stack([v for _, v in samples])
    # the time-weighted mean (trapezoids; duplicates at a piece boundary weigh nothing)
    w = np.zeros(len(ts)); dtv = np.diff(ts); w[:-1] += dtv / 2; w[1:] += dtv / 2
    t2 = (vs * w[:, None, None]).sum(0) / max(w.sum(), 1e-9)
    cover = (ts.max() - ts.min()) / 168 if len(ts) else 0
    return dict(mon=mon, sun=sun, run=L, t2=t2, tp=tp, lat=lat, lon=lon, missing=missing, complete=not missing and cover > 0.99, samples=samples, parts=parts, ws=ws)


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
    A = json.load(open(HERE / 'uz_regions.json'))['adm1']; out = []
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
    a, b = W['mon'], W['sun']
    if L == 'uz': return f'{a.day}-{MON["uz"][a.month - 1]} – {b.day}-{MON["uz"][b.month - 1]} {b.year}'
    return f'{a.day} {MON["ru"][a.month - 1]} – {b.day} {MON["ru"][b.month - 1]} {b.year}'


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
    mins = {k: min(sample(f, W['lat'], W['lon'], *CENTRES[k]) for _, f in W['samples']) for k in CENTRES}
    kmin = min(mins, key=mins.get)
    if mins[kmin] <= -15: risks.append(('frost', kmin, mins[kmin]))
    if wet and RP[wet[0]] >= 20: risks.append(('wet', wet[0], RP[wet[0]]))
    return dict(zones=z, cold=cold, warm=warm, wet=wet[:3], dry=dry, kinds=kinds, mean_p=tot, dev=dev, risks=risks)


def comment(W, A, RT, RP, L):
    n = lambda k: NAMES[k][0 if L == 'uz' else 1]; Z = A['zones']; z = ZN[L]
    order = sorted(Z, key=Z.get)
    if L == 'uz':
        t = (f"Haftaning o‘rtacha harorati {z[order[0]]} {deg(Z[order[0]], 1)} dan {z[order[-1]]} {deg(Z[order[-1]], 1)} gacha. "
             f"Eng sovuq — {n(A['cold'])} ({deg(RT[A['cold']], 1)}), eng iliq — {n(A['warm'])} ({deg(RT[A['warm']], 1)}).")
        if A['dev']: t += f" Iqlim me’yoriga (1991–2020) nisbatan o‘rtacha {deg(abs(A['dev']['t']), 1).lstrip('+')} {'iliqroq' if A['dev']['t'] > 0 else 'sovuqroq'}." if abs(A['dev']['t']) >= 0.5 else ' Harorat iqlim me’yoriga yaqin (1991–2020).'
        for r in A['risks']:
            if r[0] == 'frost': t += f" Kuchli sovuq: {n(r[1])}da {deg(r[2])} gacha."
        if A['mean_p'] < 1: p = 'Hafta davomida yog‘ingarchilik deyarli kutilmaydi.'
        else:
            kind = max(A['kinds'], key=A['kinds'].get); kn = {'snow': 'qor', 'sleet': 'qor aralash yomg‘ir', 'rain': 'yomg‘ir'}[kind]
            p = f"Eng ko‘p yog‘in — {', '.join(f'{n(k)} ({mm(RP[k])} mm)' for k in A['wet'] if RP[k] >= 1)}; asosan {kn} ko‘rinishida."
            if A['dry']: p += f" {len(A['dry'])} ta hududda yog‘in deyarli bo‘lmaydi."
        if A['dev'] and A['mean_p'] >= 1: p += f" Iqlim me’yorining taxminan {round(A['dev']['p'] * 100)}%."
        for r in A['risks']:
            if r[0] == 'wet': p += f" {n(r[1])}da ko‘p yog‘in: haftada {mm(r[2])} mm."
    else:
        t = (f"Средняя температура недели — от {deg(Z[order[0]], 1)} {z[order[0]]} до {deg(Z[order[-1]], 1)} {z[order[-1]]}. "
             f"Холоднее всего — {n(A['cold'])} ({deg(RT[A['cold']], 1)}), теплее всего — {n(A['warm'])} ({deg(RT[A['warm']], 1)}).")
        if A['dev']: t += f" Относительно климатической нормы 1991–2020 в среднем на {deg(abs(A['dev']['t']), 1).lstrip('+')} {'теплее' if A['dev']['t'] > 0 else 'холоднее'}." if abs(A['dev']['t']) >= 0.5 else ' Температура около климатической нормы 1991–2020.'
        for r in A['risks']:
            if r[0] == 'frost': t += f" Сильные морозы: {n(r[1])} — до {deg(r[2])}."
        if A['mean_p'] < 1: p = 'Существенных осадков на неделе не ожидается.'
        else:
            kind = max(A['kinds'], key=A['kinds'].get); kn = {'snow': 'снег', 'sleet': 'мокрый снег', 'rain': 'дождь'}[kind]
            p = f"Больше всего осадков — {', '.join(f'{n(k)} ({mm(RP[k])} мм)' for k in A['wet'] if RP[k] >= 1)}; преимущественно {kn}."
            if A['dry']: p += f" В {len(A['dry'])} регионах осадков почти не будет."
        if A['dev'] and A['mean_p'] >= 1: p += f" Это около {round(A['dev']['p'] * 100)}% климатической нормы."
        for r in A['risks']:
            if r[0] == 'wet': p += f" Обильные осадки: {n(r[1])} — {mm(r[2])} мм за неделю."
    return dict(t=t, p=p)


def post_text(W, C):
    """the bilingual comment under the album (a message of its own: with the information block it is longer than a caption may be — 1024)"""
    import html
    e = html.escape
    uz = f"🇺🇿 <b>Haftalik ob-havo tahlili</b>\n📅 {period(W, 'uz')}\n<blockquote>🌡 {e(C['uz']['t'])}</blockquote>\n<blockquote>🌧 {e(C['uz']['p'])}</blockquote>"
    ru = f"🇷🇺 <b>Анализ погоды на неделю</b>\n📅 {period(W, 'ru')}\n<blockquote>🌡 {e(C['ru']['t'])}</blockquote>\n<blockquote>🌧 {e(C['ru']['p'])}</blockquote>"
    note = '' if W['complete'] else '\n⚠️ Ma’lumotlar to‘liq emas · Данные неполные: ' + ', '.join(W['missing'][:4])
    return f"{uz}\n\n{ru}{note}\n\n<i>{e(INFO['uz'].format(src=SRC))}</i>\n<i>{e(INFO['ru'].format(src=SRC))}</i>\n\n{FOOT}"


# ---------- the maps ----------
TX = {'uz': dict(t='Haftaning o‘rtacha havo harorati', p='Haftalik yog‘in miqdori', tu='°C', pu='mm', src='Manba', upd='Yangilandi', run='ECMWF IFS sikli', inc='to‘liq emas'),
      'ru': dict(t='Средняя температура воздуха за неделю', p='Сумма осадков за неделю', tu='°C', pu='мм', src='Источник', upd='Обновлено', run='цикл ECMWF IFS', inc='неполные данные')}
LBL_OFF = {'Toshkent shahri': (-1.35, 0.8), 'Toshkent viloyati': (1.0, 1.05), 'Sirdaryo': (0.35, -1.05), 'Jizzax': (-0.95, 0.85), 'Samarqand': (0.35, -0.95), 'Buxoro': (-0.5, -1.0),
           'Namangan': (0.3, 0.95), 'Andijon': (1.25, -0.15), 'Farg‘ona': (-0.2, -1.05), 'Navoiy': (0.0, 0.6), 'Qashqadaryo': (-0.6, -0.95), 'Surxondaryo': (0.9, 0.35)}   # apart, never on one another


def tcmap():
    from matplotlib.colors import LinearSegmentedColormap
    st = [(-30, '#2a0a5e'), (-20, '#3d2c8d'), (-12, '#2f63b6'), (-6, '#5fa4df'), (-2, '#a9d3f2'), (0, '#eef5fb'), (2, '#fbe7b5'), (6, '#f9c26b'), (12, '#f08a3e'), (20, '#d9472b'), (30, '#a3172d'), (40, '#5c0a24')]
    lo, hi = st[0][0], st[-1][0]
    return LinearSegmentedColormap.from_list('osmon_t', [((v - lo) / (hi - lo), c) for v, c in st]), lo, hi


def pcmap():
    from matplotlib.colors import LinearSegmentedColormap
    return LinearSegmentedColormap.from_list('osmon_p', [(0, '#ffffff'), (0.04, '#eef7e9'), (0.12, '#c7e9c0'), (0.25, '#7fcdbb'), (0.42, '#41b6c4'), (0.6, '#1d91c0'), (0.78, '#225ea8'), (1, '#3b1c71')])


def draw(W, F, kind, L, R, vals, out):
    import matplotlib; matplotlib.use('Agg'); import matplotlib.pyplot as plt
    plt.rcParams['font.family'] = ['Inter', 'DejaVu Sans']   # the Osmon font
    from matplotlib.path import Path as MP
    from matplotlib.patches import PathPatch
    from matplotlib import patheffects as PE
    from scipy.ndimage import zoom
    X = TX[L]; fig = plt.figure(figsize=(19.2, 10.8), dpi=100, facecolor='#f7f8fa')
    ax = fig.add_axes([0.0, 0.115, 1.0, 0.78]); ax.set_facecolor('#eef1f4'); ky = 1 / math.cos(math.radians(41.3))
    ax.set_xlim(55.6, 73.4); ax.set_ylim(36.9, 46.0); ax.set_aspect(ky); ax.axis('off')
    # the field: smooth (cubic ×8), only inside Uzbekistan (the clip is the union of the 14 regions: one source for every line)
    Z = zoom(F, 8, order=3); lat, lon = W['lat'], W['lon']; ext = (lon[0], lon[-1], lat[-1], lat[0])
    from shapely.geometry import Point
    from shapely.ops import unary_union as UU
    UZG = UU([r['geom'] for r in R]); LO, LA = np.meshgrid(lon, lat); inside = np.array([UZG.contains(Point(x, y)) for x, y in zip(LO.ravel(), LA.ravel())]).reshape(LO.shape)
    Fi = F[inside] if inside.any() else F.ravel()   # the scale covers Uzbekistan's own values, not the mountains around it
    if kind == 't':
        cm, lo, hi = tcmap(); vmin = math.floor((Fi.min() - 1) / 2) * 2; vmax = math.ceil((Fi.max() + 1) / 2) * 2
        im = ax.imshow(Z, extent=ext, origin='upper', cmap=cm, vmin=lo, vmax=hi, interpolation='bilinear', zorder=2)
    else:
        from matplotlib.colors import PowerNorm
        vmax = max(10.0, math.ceil(Fi.max() / 5) * 5); im = ax.imshow(np.clip(Z, 0, None), extent=ext, origin='upper', cmap=pcmap(), norm=PowerNorm(0.5, 0, vmax), interpolation='bilinear', zorder=2)
    verts, codes = [], []
    for r in R:
        for ring in r['rings']: v = np.asarray(ring, float); verts += list(v); codes += [MP.MOVETO] + [MP.LINETO] * (len(v) - 2) + [MP.CLOSEPOLY]
    clip = PathPatch(MP(verts, codes), transform=ax.transData, fc='none', ec='none'); ax.add_patch(clip); im.set_clip_path(clip)
    for r in R:   # the regions' borders: thin; the country's outline a little stronger (the same rings)
        for ring in r['rings']: v = np.asarray(ring, float); ax.plot(v[:, 0], v[:, 1], color='#33415a', lw=0.7, alpha=0.75, zorder=3)
    from shapely.ops import unary_union
    U = unary_union([r['geom'].buffer(0.003) for r in R]).buffer(-0.003)
    for g in ([U] if U.geom_type == 'Polygon' else list(U.geoms)):
        x, y = g.exterior.xy; ax.plot(x, y, color='#1d2a40', lw=1.6, zorder=4)
    # the neighbours, quiet
    for nm, x, y in ({'uz': [('QOZOG‘ISTON', 66.5, 45.2), ('TURKMANISTON', 59.2, 38.6), ('QIRG‘IZISTON', 72.6, 42.55), ('TOJIKISTON', 70.2, 38.4), ('AFG‘ONISTON', 66.0, 37.15)],
                      'ru': [('КАЗАХСТАН', 66.5, 45.2), ('ТУРКМЕНИСТАН', 59.2, 38.6), ('КЫРГЫЗСТАН', 72.6, 42.55), ('ТАДЖИКИСТАН', 70.2, 38.4), ('АФГАНИСТАН', 66.0, 37.15)]}[L]):
        ax.text(x, y, nm, fontsize=13, color='#9aa5b4', ha='center', va='center', fontweight='bold', zorder=3)
    # the values at the regional centres, the regions' names
    halo = [PE.withStroke(linewidth=4, foreground='white')]
    for k, (x, y) in CENTRES.items():
        v = vals[k]; ox, oy = LBL_OFF.get(k, (0, 0.38)); ax.plot([x], [y], 'o', ms=6, mfc='#1d2a40', mec='white', mew=1.5, zorder=6)
        if ox or oy != 0.38: ax.plot([x, x + ox * 0.8], [y, y + oy * 0.8], color='#1d2a40', lw=0.8, zorder=5)
        txt = deg(v, 1) if kind == 't' else f'{mm(v)} {X["pu"]}'
        ax.text(x + ox, y + oy + 0.13, NAMES[k][0 if L == 'uz' else 1], fontsize=14, color='#1d2a40', ha='center', va='bottom', fontweight='bold', path_effects=halo, zorder=7)
        ax.text(x + ox, y + oy + 0.1, txt, fontsize=19, color='#0e1726', ha='center', va='top', fontweight='bold', zorder=7,
                bbox=dict(boxstyle='round,pad=0.25', fc='white', ec='#1d2a40', lw=0.8, alpha=0.92))
    # the header: the Osmon mark, the parameter, the dates
    fig.patches.append(plt.Rectangle((0, 0.9), 1, 0.1, transform=fig.transFigure, fc='#14233a', zorder=0))
    mk = ROOT / 'assets' / 'brand' / 'horizon' / 'mark.png'   # the brand «Горизонт»
    if mk.exists():
        im2 = plt.imread(mk); a2 = fig.add_axes([0.012, 0.91, 0.045, 0.08], zorder=10); a2.imshow(im2); a2.axis('off')
    fig.text(0.062, 0.95, 'osmon', fontsize=30, fontweight='bold', color='white', va='center')
    fig.text(0.16, 0.95, (X['t'] if kind == 't' else X['p']) + f", {X['tu'] if kind == 't' else X['pu']}", fontsize=26, fontweight='bold', color='white', va='center')
    fig.text(0.985, 0.95, f"{W['mon']:%d.%m.%Y}–{W['sun']:%d.%m.%Y}", fontsize=26, fontweight='bold', color='#ffd29c', va='center', ha='right')
    # the colour scale with its unit
    cax = fig.add_axes([0.25, 0.075, 0.5, 0.022]); import matplotlib as mpl
    if kind == 't':
        norm = mpl.colors.Normalize(vmin, vmax); cb = mpl.colorbar.ColorbarBase(cax, cmap=mpl.colors.ListedColormap(cm(np.linspace((vmin - lo) / (hi - lo), (vmax - lo) / (hi - lo), 256))), norm=norm, orientation='horizontal')
        st = 2 if vmax - vmin <= 20 else 4; cb.set_ticks(np.arange(vmin, vmax + 0.1, st)); cb.set_ticklabels([deg(v) for v in np.arange(vmin, vmax + 0.1, st)])
    else:
        cb = mpl.colorbar.ColorbarBase(cax, cmap=pcmap(), norm=mpl.colors.PowerNorm(0.5, 0, vmax), orientation='horizontal'); tk = [t for t in [0, 1, 2, 5, 10, 15, 20, 30, 50, 75, 100] if t <= vmax]; cb.set_ticks(tk)
    cb.ax.tick_params(labelsize=14, colors='#1d2a40'); cb.outline.set_edgecolor('#9aa5b4'); fig.text(0.245, 0.086, X['tu'] if kind == 't' else X['pu'], fontsize=18, fontweight='bold', color='#1d2a40', ha='right', va='center')   # the unit, left of the scale
    # the footer: the source and the update time
    now = dt.datetime.utcnow() + dt.timedelta(hours=TZ); run = W['run'] + dt.timedelta(hours=TZ)
    fig.text(0.015, 0.018, f"{X['src']}: {SRC}, {X['run']} {W['run']:%d.%m.%Y %H} UTC · {X['upd']}: {now:%d.%m.%Y %H:%M} (UTC+5)" + ('' if W['complete'] else f" · ⚠ {X['inc']}"), fontsize=13, color='#4d6079')
    sl = ROOT / 'assets' / 'brand' / 'horizon' / 'seal.png'
    if sl.exists(): a3 = fig.add_axes([0.905, 0.125, 0.085, 0.15], zorder=10); a3.imshow(plt.imread(sl)); a3.axis('off')   # the seal, lower right, over the neighbours' quiet land
    fig.text(0.985, 0.018, 'Osmon ob havo', fontsize=13, color='#4d6079', ha='right', fontweight='bold')
    fig.savefig(out, dpi=100, facecolor=fig.get_facecolor()); plt.close(fig)


def main():
    out = pathlib.Path(sys.argv[1]); out.mkdir(parents=True, exist_ok=True); now = dt.datetime.utcnow()
    W = collect(now); R = regions(); log('complete', W['complete'], 'missing', W['missing'][:6])
    RT, RP = region_means(W['t2'], W['lat'], W['lon'], R), region_means(W['tp'], W['lat'], W['lon'], R)
    CT = {k: sample(W['t2'], W['lat'], W['lon'], *CENTRES[k]) for k in CENTRES}; CP = {k: sample(W['tp'], W['lat'], W['lon'], *CENTRES[k]) for k in CENTRES}
    NT = normals(W['mon']); A = analyse(W, RT, RP, NT, CT, CP); C = {L: comment(W, A, RT, RP, L) for L in ('uz', 'ru')}
    for L in ('uz', 'ru'):
        draw(W, W['t2'], 't', L, R, CT, out / f'week_temp_{L}.png'); draw(W, W['tp'], 'p', L, R, CP, out / f'week_precip_{L}.png')
    txt = post_text(W, C); (out / 'post.html').write_text(txt)
    json.dump(dict(week=[str(W['mon']), str(W['sun'])], run=W['run'].strftime('%Y-%m-%dT%HZ'), complete=W['complete'], missing=W['missing'], made=now.strftime('%Y-%m-%dT%H:%MZ'),
                   centres_t=CT, centres_p=CP, regions_t=RT, regions_p=RP, normals=NT, analysis={k: v for k, v in A.items() if k != 'kinds'} | {'kinds': A['kinds']}, comment=C, post=txt, post_len=len(txt)),
              open(out / 'week.json', 'w'), ensure_ascii=False, indent=1, default=str)
    log('done', len(txt), 'chars in the comment')


if __name__ == '__main__':
    main()
