"""Osmon ob-havo · the air temperature map of Uzbekistan (the owner's brief, 24.12.2026). One PNG per language (uz, ru, en), 2880 × 2034.

  python3 tools/tempmap/make.py OUTDIR [--valid 2026-12-24T03:00] [--fields f.npz]
  → OUTDIR/temp_<uz|ru|en>.png, OUTDIR/temp_meta.json (run, valid time, resolution, the 14 centres' values), OUTDIR/log.txt

The field: ECMWF IFS 2 m temperature (2t) on the model's full 0.1° grid (0.25° only when 0.1° is not published), ONE valid time for the
whole map — the 3-hourly model step nearest to now, from the newest published run that has it. Isotherms are drawn from the whole grid;
the numbers in the cards are the same field read at the 14 centres (bilinear). Nothing is filled in where data are missing.
Geography: the one Osmon border set (geoBoundaries ADM1 + Natural Earth, fitted), Natural Earth lakes and reservoirs, relief from the AWS
Terrain Tiles (SRTM / GMTED2010 composite), hillshaded. Projection: Lambert conformal conic (Cartopy).
Palette: the fixed 2 °C classes of tools/radar/render.py (_tpal) — the same colours as the temperature videos."""
import argparse, datetime as dt, io, json, math, pathlib, sys, time
import numpy as np

HERE = pathlib.Path(__file__).resolve().parent; ROOT = HERE.parents[1]
sys.path[:0] = [str(ROOT / 'tools' / 'ecmwf'), str(ROOT / 'tools' / 'radar'), str(ROOT / 'tools' / 'osmon')]
WPX, HPX, DPI = 2880, 2034, 100
BOX = (50.0, 33.0, 80.0, 49.0)                     # the data / relief box (lon0, lat0, lon1, lat1)
VIEW = (55.4, 36.1, 75.4, 46.4)                    # what the map shows
LCC = dict(central_longitude=64.5, central_latitude=41.3, standard_parallels=(37, 45))

# the 14 territories in the order of the car-plate codes (01 Tashkent city … 95 Karakalpakstan); the codes are never shown
TERR = [  # (key, city lon, lat, {lang: (territory, city)})
    ('tc', 69.2401, 41.2995, {'uz': ('Toshkent shahri', 'Toshkent'), 'ru': ('г. Ташкент', 'Ташкент'), 'en': ('Tashkent City', 'Tashkent')}),
    ('to', 69.3500, 41.0450, {'uz': ('Toshkent viloyati', 'Nurafshon'), 'ru': ('Ташкентская область', 'Нурафшан'), 'en': ('Tashkent Region', 'Nurafshon')}),
    ('si', 68.7842, 40.4897, {'uz': ('Sirdaryo viloyati', 'Guliston'), 'ru': ('Сырдарьинская область', 'Гулистан'), 'en': ('Syrdarya Region', 'Gulistan')}),
    ('ji', 67.8422, 40.1158, {'uz': ('Jizzax viloyati', 'Jizzax'), 'ru': ('Джизакская область', 'Джизак'), 'en': ('Jizzakh Region', 'Jizzakh')}),
    ('sa', 66.9597, 39.6542, {'uz': ('Samarqand viloyati', 'Samarqand'), 'ru': ('Самаркандская область', 'Самарканд'), 'en': ('Samarkand Region', 'Samarkand')}),
    ('fe', 71.7864, 40.3864, {'uz': ('Farg‘ona viloyati', 'Farg‘ona'), 'ru': ('Ферганская область', 'Фергана'), 'en': ('Fergana Region', 'Fergana')}),
    ('na', 71.6726, 40.9983, {'uz': ('Namangan viloyati', 'Namangan'), 'ru': ('Наманганская область', 'Наманган'), 'en': ('Namangan Region', 'Namangan')}),
    ('an', 72.3442, 40.7821, {'uz': ('Andijon viloyati', 'Andijon'), 'ru': ('Андижанская область', 'Андижан'), 'en': ('Andijan Region', 'Andijan')}),
    ('qa', 65.7900, 38.8606, {'uz': ('Qashqadaryo viloyati', 'Qarshi'), 'ru': ('Кашкадарьинская область', 'Карши'), 'en': ('Kashkadarya Region', 'Karshi')}),
    ('su', 67.2783, 37.2242, {'uz': ('Surxondaryo viloyati', 'Termiz'), 'ru': ('Сурхандарьинская область', 'Термез'), 'en': ('Surkhandarya Region', 'Termez')}),
    ('bu', 64.4231, 39.7747, {'uz': ('Buxoro viloyati', 'Buxoro'), 'ru': ('Бухарская область', 'Бухара'), 'en': ('Bukhara Region', 'Bukhara')}),
    ('nv', 65.3792, 40.1039, {'uz': ('Navoiy viloyati', 'Navoiy'), 'ru': ('Навоийская область', 'Навои'), 'en': ('Navoiy Region', 'Navoiy')}),
    ('xo', 60.6333, 41.5500, {'uz': ('Xorazm viloyati', 'Urganch'), 'ru': ('Хорезмская область', 'Ургенч'), 'en': ('Khorezm Region', 'Urgench')}),
    ('qq', 59.6103, 42.4531, {'uz': ('Qoraqalpog‘iston Respublikasi', 'Nukus'), 'ru': ('Республика Каракалпакстан', 'Нукус'), 'en': ('Republic of Karakalpakstan', 'Nukus')}),
]
COUNTRIES = [((65.5, 45.6), {'uz': 'QOZOG‘ISTON', 'ru': 'КАЗАХСТАН', 'en': 'KAZAKHSTAN'}),
             ((74.4, 42.15), {'uz': 'QIRG‘IZISTON', 'ru': 'КЫРГЫЗСТАН', 'en': 'KYRGYZSTAN'}),
             ((71.6, 38.75), {'uz': 'TOJIKISTON', 'ru': 'ТАДЖИКИСТАН', 'en': 'TAJIKISTAN'}),
             ((64.9, 37.05), {'uz': 'AFG‘ONISTON', 'ru': 'АФГАНИСТАН', 'en': 'AFGHANISTAN'}),
             ((59.8, 39.4), {'uz': 'TURKMANISTON', 'ru': 'ТУРКМЕНИСТАН', 'en': 'TURKMENISTAN'})]
WATER = [((60.25, 45.05), {'uz': 'Orol dengizi', 'ru': 'Аральское море', 'en': 'Aral Sea'}),
         ((66.75, 40.86), {'uz': 'Aydarko‘l', 'ru': 'Айдаркуль', 'en': 'Aydarkul'})]
WD = {'uz': ['dushanba', 'seshanba', 'chorshanba', 'payshanba', 'juma', 'shanba', 'yakshanba'],
      'ru': ['понедельник', 'вторник', 'среда', 'четверг', 'пятница', 'суббота', 'воскресенье'],
      'en': ['Monday', 'Tuesday', 'Wednesday', 'Thursday', 'Friday', 'Saturday', 'Sunday']}
MON = {'uz': ['yanvar', 'fevral', 'mart', 'aprel', 'may', 'iyun', 'iyul', 'avgust', 'sentabr', 'oktabr', 'noyabr', 'dekabr'],
       'ru': ['января', 'февраля', 'марта', 'апреля', 'мая', 'июня', 'июля', 'августа', 'сентября', 'октября', 'ноября', 'декабря'],
       'en': ['January', 'February', 'March', 'April', 'May', 'June', 'July', 'August', 'September', 'October', 'November', 'December']}
TX = {
    'uz': dict(kicker='O‘ZBEKISTON / MARKAZIY OSIYO', title='O‘zbekiston — havo harorati (model prognozi)', h2='2 m balandlikda',
               date=lambda d: f"{d.year}-yil {d.day}-{MON['uz'][d.month - 1]}, {WD['uz'][d.weekday()]}", leg='Harorat, °C',
               legr='Izotermalar oralig‘i: 2 °C · kartochkalarda — ma’muriy markazlardagi model qiymatlari',
               src=lambda res, run, made: f"Meteoma’lumot: ECMWF Open Data, ECMWF IFS modeli, to‘r {res} · hisob {run.day}-{MON['uz'][run.month - 1]} {run:%H:%M} UTC · yangilandi {made.day}-{MON['uz'][made.month - 1]} {made:%H:%M} (UTC+5)",
               geo='Chegaralar: geoBoundaries (CC BY 4.0), Natural Earth · ko‘llar: Natural Earth · relyef: AWS Terrain Tiles (SRTM, GMTED2010)',
               note='Material Osmon tomonidan sonli meteorologik model asosida tayyorlangan va O‘zgidrometning rasmiy prognozi hisoblanmaydi.',
               km='km', north='Sh', upd='Yangilandi', ftitle='O‘zbekiston — havo harorati', fwhen=lambda d: f"{d.year}-yil {d.day}-{MON['uz'][d.month - 1]}, soat {d:%H:%M} dagi kuzatuv (UTC+5)", fsrc='Raqamlar: O‘zgidromet meteostansiyalarida kuzatilgan harorat (WMO GTS xabarlari, Ogimet orqali)', fmod=lambda res, run: f"Rang: ECMWF IFS modelining shu vaqtdagi 2 m harorat maydoni, to‘r {res}, hisob {run.day}-{MON['uz'][run.month - 1]} {run:%H:%M} UTC", fnone='—', fleg='Rang — model maydoni · raqamlar — meteostansiyalar kuzatuvi'),
    'ru': dict(kicker='УЗБЕКИСТАН / ЦЕНТРАЛЬНАЯ АЗИЯ', title='Узбекистан — температура воздуха (модельный прогноз)', h2='на высоте 2 м',
               date=lambda d: f"{d.day} {MON['ru'][d.month - 1]} {d.year} г., {WD['ru'][d.weekday()]}", leg='Температура, °C',
               legr='Интервал изотерм: 2 °C · в карточках — модельные значения в административных центрах',
               src=lambda res, run, made: f"Метеоданные: ECMWF Open Data, модель ECMWF IFS, сетка {res} · прогон {run.day} {MON['ru'][run.month - 1]} {run:%H:%M} UTC · обновлено {made.day} {MON['ru'][made.month - 1]} {made:%H:%M} (UTC+5)",
               geo='Границы: geoBoundaries (CC BY 4.0), Natural Earth · водоёмы: Natural Earth · рельеф: AWS Terrain Tiles (SRTM, GMTED2010)',
               note='Материал подготовлен Osmon на основе численной метеорологической модели и не является официальным прогнозом Узгидромета.',
               km='км', north='С', upd='Обновлено', ftitle='Узбекистан — температура воздуха', fwhen=lambda d: f"Наблюдения {d.day} {MON['ru'][d.month - 1]} {d.year} г. в {d:%H:%M} (UTC+5)", fsrc='Цифры: температура, измеренная на метеостанциях Узгидромета (сводки ГСТ ВМО, через Ogimet)', fmod=lambda res, run: f"Цвет: поле температуры на 2 м модели ECMWF IFS на тот же срок, сетка {res}, прогон {run.day} {MON['ru'][run.month - 1]} {run:%H:%M} UTC", fnone='—', fleg='Цвет — поле модели · цифры — наблюдения метеостанций'),
    'en': dict(kicker='UZBEKISTAN / CENTRAL ASIA', title='Uzbekistan — air temperature (model forecast)', h2='at 2 m',
               date=lambda d: f"{WD['en'][d.weekday()]}, {d.day} {MON['en'][d.month - 1]} {d.year}", leg='Temperature, °C',
               legr='Isotherm interval: 2 °C · cards: model values at the administrative centres',
               src=lambda res, run, made: f"Weather data: ECMWF Open Data, ECMWF IFS model, {res} grid · run {run.day} {MON['en'][run.month - 1]} {run:%H:%M} UTC · updated {made.day} {MON['en'][made.month - 1]} {made:%H:%M} (UTC+5)",
               geo='Borders: geoBoundaries (CC BY 4.0), Natural Earth · water: Natural Earth · relief: AWS Terrain Tiles (SRTM, GMTED2010)',
               note='Prepared by Osmon from a numerical weather model; not an official forecast of Uzhydromet.',
               km='km', north='N', upd='Updated', ftitle='Uzbekistan — air temperature', fwhen=lambda d: f"Observations of {d.day} {MON['en'][d.month - 1]} {d.year}, {d:%H:%M} (UTC+5)", fsrc='Numbers: temperature measured at Uzhydromet weather stations (WMO GTS reports, via Ogimet)', fmod=lambda res, run: f"Colour: the ECMWF IFS 2 m temperature field for the same time, {res} grid, run {run.day} {MON['en'][run.month - 1]} {run:%H:%M} UTC", fnone='—', fleg='Colour — the model field · numbers — station observations')}


def log(*a):
    print(time.strftime('%H:%M:%S'), *a, flush=True)


# ── data ────────────────────────────────────────────────────────────────────────────────────────────────────────────────────────────
def fetch(valid):
    """the 2t field at `valid` from the newest published run that has that step (0.1°, else 0.25°)"""
    import ifs
    from fetch import decode
    last = None
    for attempt in range(4):   # the open-data server sometimes drops connections: retry with pauses, never fall back to old data silently
        for res in ('0p1', '0p25'):
            try: return _fetch(valid, res)
            except Exception as ex: last = ex; log(res, 'attempt', attempt + 1, 'failed:', repr(ex)[:160])
        time.sleep(30 * (attempt + 1))
    raise RuntimeError(f'no IFS 2t for {valid}: {last!r}')


def _fetch(valid, res):
    import ifs
    from fetch import decode
    for _ in (0,):
        run, st = ifs.latest_run(valid, res=res, from_utc=valid); s = st[-1]
        if run + dt.timedelta(hours=s) != valid: raise RuntimeError('the step does not match the valid time')
        e = ifs._index(run, s, res)['2t']; lat, lon, v = decode(ifs._field(run, s, res, e), BOX)
        return dict(run=run, step=s, res=res, lat=lat, lon=lon, t=v - 273.15)


def dem():
    """the relief: AWS Terrain Tiles (terrarium, zoom 7 ≈ 1 km) mosaicked once and kept in tools/tempmap/cache/dem.npz"""
    f = HERE / 'cache' / 'dem.npz'
    if f.exists(): d = np.load(f); return d['lon'], d['lat'], d['z'].astype(np.float32)
    import requests
    from PIL import Image
    from scipy.ndimage import map_coordinates
    z = 7; n = 2 ** z
    tx = lambda lo: (lo + 180) / 360 * n
    ty = lambda la: (1 - math.log(math.tan(math.radians(la)) + 1 / math.cos(math.radians(la))) / math.pi) / 2 * n
    x0, x1 = int(tx(BOX[0])), int(tx(BOX[2])); y0, y1 = int(ty(BOX[3])), int(ty(BOX[1]))
    M = np.zeros(((y1 - y0 + 1) * 256, (x1 - x0 + 1) * 256), np.float32)
    for x in range(x0, x1 + 1):
        for y in range(y0, y1 + 1):
            for k in range(4):
                try:
                    r = requests.get(f'https://s3.amazonaws.com/elevation-tiles-prod/terrarium/{z}/{x}/{y}.png', timeout=60)
                    if r.ok: break
                except requests.RequestException: pass
                time.sleep(3)
            a = np.asarray(Image.open(io.BytesIO(r.content)).convert('RGB')).astype(np.float32)
            M[(y - y0) * 256:(y - y0 + 1) * 256, (x - x0) * 256:(x - x0 + 1) * 256] = a[..., 0] * 256 + a[..., 1] + a[..., 2] / 256 - 32768
    lon = np.arange(BOX[0], BOX[2] + 1e-9, 0.01); lat = np.arange(BOX[1], BOX[3] + 1e-9, 0.01)
    LO, LA = np.meshgrid(lon, lat)
    px = (tx(LO) - x0) * 256; py = (np.vectorize(ty)(LA) - y0) * 256
    Z = map_coordinates(M, [py, px], order=1).astype(np.int16)
    (HERE / 'cache').mkdir(exist_ok=True); np.savez_compressed(f, lon=lon, lat=lat, z=Z)
    log('relief cached', Z.shape); return lon, lat, Z.astype(np.float32)


# The observations: the SYNOP reports of Uzhydromet's stations as exchanged on the WMO GTS (read through Ogimet). Airport METARs of
# Uzbekistan are not distributed (NIL) and are not used. Station list and coordinates: NOAA ISD history (WMO index, 2025).
STATIONS = {'tc': ('38457', 'Toshkent', 69.281, 41.258), 'si': ('38583', 'Sirdaryo', 68.683, 40.817), 'ji': ('38579', 'Jizzax', 67.833, 40.117),
            'sa': ('38696', 'Samarqand', 66.984, 39.701), 'fe': ('38618', 'Farg‘ona', 71.750, 40.367), 'na': ('38611', 'Namangan', 71.583, 40.983),
            'an': ('38475', 'Andijon', 72.333, 40.733), 'qa': ('38812', 'Qarshi', 65.717, 38.800), 'su': ('38927', 'Termiz', 67.310, 37.287),
            'bu': ('38683', 'Buxoro', 64.617, 39.717), 'nv': ('38567', 'Navoiy', 65.350, 40.133), 'xo': ('38396', 'Urganch', 60.633, 41.567),
            'qq': ('38264', 'Nukus', 59.617, 42.450)}
# Tashkent region (Nurafshon) has no SYNOP station of its own: its card says so, nothing is borrowed. Syrdarya: the station «Sirdaryo»,
# 25 km from Gulistan, named on the card.


def synop_t(msg):
    """the air temperature (°C) of a SYNOP (FM 12) message, from group 1snTTT of section 1; None if absent"""
    g = msg.replace('=', ' ').split()
    if len(g) < 6 or g[0] != 'AAXX': return None
    i = 5                                   # AAXX YYGGi IIiii iRiXhVV Nddff
    if g[4][3:5] == '99' and i < len(g) and g[i].startswith('00'): i += 1
    for x in g[i:]:
        if x == '333' or x.startswith('222'): break
        if len(x) == 5 and x[0] == '1' and x[1] in '01' and x[2:].isdigit(): return (-1 if x[1] == '1' else 1) * int(x[2:]) / 10
        if x[0] in '23456789': break        # past the temperature group
    return None


def metar(now):
    """the latest SYNOP temperature of each station, not older than 3 hours 15 minutes"""
    import requests
    begin = (now - dt.timedelta(hours=3, minutes=15)).strftime('%Y%m%d%H%M'); last = None
    for k in range(4):
        try:
            r = requests.get('https://www.ogimet.com/cgi-bin/getsynop', params=dict(block='38', begin=begin), timeout=90, headers={'user-agent': 'osmon-ob-havo'})
            if r.ok and r.text.strip(): break
        except Exception as ex: last = ex
        time.sleep(30 * (k + 1))
    else: raise RuntimeError(f'SYNOP not available: {last!r}')
    best = {}
    for line in r.text.splitlines():
        p = line.split(',', 6)
        if len(p) < 7: continue
        t = synop_t(p[6]); tm = dt.datetime(*map(int, p[1:6]))
        if t is None: continue
        if p[0] not in best or tm > best[p[0]]['time']: best[p[0]] = dict(t=t, time=tm)
    out = {}
    for k, (wmo, nm, lo, la) in STATIONS.items():
        if wmo in best: out[k] = dict(best[wmo], icao=wmo, station=nm, lon=lo, lat=la)
    return out


def bilinear(lon, lat, v, lo, la):
    i = np.interp(la, lat, np.arange(len(lat))); j = np.interp(lo, lon, np.arange(len(lon)))
    i0, j0 = int(i), int(j); di, dj = i - i0, j - j0
    q = v[i0:i0 + 2, j0:j0 + 2]
    return float(q[0, 0] * (1 - di) * (1 - dj) + q[0, 1] * (1 - di) * dj + q[1, 0] * di * (1 - dj) + q[1, 1] * di * dj)


# ── drawing ─────────────────────────────────────────────────────────────────────────────────────────────────────────────────────────
def logo_png():
    import cairocffi as cairo
    import render_arctic as A
    S = cairo.ImageSurface(cairo.FORMAT_ARGB32, 420, 200); c = cairo.Context(S)
    A.logo(c, 100, 30, 1.0)
    c.select_font_face('Inter', cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_NORMAL); c.set_font_size(30); c.set_source_rgb(0.12, 0.42, 0.70)
    c.move_to(205, 150); c.show_text('ob-havo')
    buf = io.BytesIO(); S.write_to_png(buf); buf.seek(0)
    from PIL import Image
    return np.asarray(Image.open(buf).convert('RGBA'))


def draw(F, L, out, relief, made, obs=None):
    import matplotlib; matplotlib.use('Agg')
    import matplotlib.pyplot as plt, matplotlib.patheffects as pe
    from matplotlib.colors import ListedColormap, BoundaryNorm
    from matplotlib.patches import FancyBboxPatch, Polygon
    import cartopy.crs as ccrs
    from scipy.ndimage import zoom
    import importlib.util as iu   # the radar renderer (its palette), by path: tools/osmon has another render.py
    sp = iu.spec_from_file_location('radar_render', ROOT / 'tools' / 'radar' / 'render.py'); R = iu.module_from_spec(sp); sp.loader.exec_module(R)
    X = TX[L]; PC = ccrs.PlateCarree(); P = ccrs.LambertConformal(**LCC)
    plt.rcParams['font.family'] = 'Inter'
    fig = plt.figure(figsize=(WPX / DPI, HPX / DPI), dpi=DPI); fig.patch.set_facecolor('#F7F9FC')
    # the map frame: its aspect fits the view box exactly
    ax = fig.add_axes([60 / WPX, 1 - 1640 / HPX, 2760 / WPX, (1640 - 250) / HPX], projection=P)
    xs, ys = P.transform_points(PC, np.array([VIEW[0], VIEW[2], VIEW[0], VIEW[2], 64.5]), np.array([VIEW[1], VIEW[1], VIEW[3], VIEW[3], VIEW[3]]))[:, :2].T
    cx, cy = (xs.min() + xs.max()) / 2, (ys.min() + ys.max()) / 2; hh = (ys.max() - ys.min()) / 2 * 0.98; ww = hh * 2760 / 1390
    ax.set_extent([cx - ww, cx + ww, cy - hh, cy + hh], crs=P); ax.set_facecolor('#F2F4F7')
    for sp in ax.spines.values(): sp.set_edgecolor('#9AAABB'); sp.set_linewidth(1.0)
    # the field: the fixed 2 °C classes; 2× cubic refinement for smooth class outlines
    lon, lat, T = F['lon'], F['lat'], F['t']; fin = np.isfinite(T)
    Tz = zoom(np.where(fin, T, np.nanmean(T)), 2, order=3); Fm = zoom(fin.astype(np.float32), 2, order=1) > 0.5; Tz = np.where(Fm, Tz, np.nan)
    lonz, latz = np.linspace(lon[0], lon[-1], Tz.shape[1]), np.linspace(lat[0], lat[-1], Tz.shape[0])
    cm = ListedColormap(R.THEX); nm = BoundaryNorm(R.TLEV, cm.N)
    ax.contourf(lonz, latz, Tz, levels=R.TLEV, cmap=cm, norm=nm, transform=PC, zorder=1, antialiased=True)
    if True:
        ax.contour(lonz, latz, Tz, levels=[v for v in R.TLEV[1:-1] if v != 0], colors='#22374B', linewidths=0.4, alpha=0.30, transform=PC, zorder=1.2)
        ax.contour(lonz, latz, Tz, levels=[0], colors='#14233A', linewidths=1.6, linestyles=[(0, (5, 3))], transform=PC, zorder=1.3)
    # the relief: hillshade — shadows darken, sunny slopes lighten, the flat lowlands untouched
    if relief is not None:
        from matplotlib.colors import LightSource
        rl, ra, Z = relief; hs = LightSource(azdeg=315, altdeg=45).hillshade(Z, vert_exag=0.02, dx=1, dy=1)
        flat = 0.71; mt = np.clip((Z - 600) / 900, 0, 1)                 # relief only in the hills and mountains; the plains stay flat colour
        sh = np.clip((flat - hs) * 0.45, 0, 0.14) * mt; hl = np.clip((hs - flat) * 0.35, 0, 0.08) * mt
        rgba = np.zeros(Z.shape + (4,), np.float32); w = sh > hl
        rgba[w, 3] = sh[w]; rgba[~w, :3] = 1.0; rgba[~w, 3] = hl[~w]
        ax.imshow(rgba, extent=[rl[0], rl[-1], ra[0], ra[-1]], origin='lower', transform=PC, zorder=1.5, interpolation='bilinear', regrid_shape=2400)
    # water
    for g in json.load(open(ROOT / 'tools' / 'tempmap' / 'water.json'))['water']:
        for poly in (g['coordinates'] if g['type'] == 'MultiPolygon' else [g['coordinates']]):
            ax.add_patch(Polygon(np.asarray(poly[0]), closed=True, fc='#D6E8F3', ec='#8FB2CB', lw=0.7, transform=PC, zorder=2))
    # borders: neighbours, the regions of Uzbekistan, the state border as a double contrasting line (white under navy)
    B = json.load(open(ROOT / 'tools' / 'geo' / 'osmon_borders.json'))
    def lines(seq, **kw):
        for l in seq: a = np.asarray(l); ax.plot(a[:, 0], a[:, 1], transform=PC, solid_capstyle='round', solid_joinstyle='round', **kw)
    # the Osmon border standard (tools/geo, 22.12.2026), widths scaled to the 2880 px page: neighbours #b4bcc8, regions #7d8796,
    # the state border #14233a — here doubled with a white line under it, as the brief asks
    # every border is a dark line on a light halo: it stays visible on the darkest purple and on the palest yellow (the owner, 24.12 01:05)
    lines(B['lines']['neighbours'], color='white', lw=3.4, alpha=0.75, zorder=3); lines(B['lines']['neighbours'], color='#1B2A3A', lw=1.5, zorder=3.05)
    lines(B['lines']['adm1'], color='white', lw=3.0, alpha=0.8, zorder=3.1); lines(B['lines']['adm1'], color='#2B3B4D', lw=1.3, zorder=3.15)
    lines(B['lines']['state'], color='white', lw=6.5, zorder=3.2); lines(B['lines']['state'], color='#0B1A2C', lw=3.0, zorder=3.3)
    # graticule (semi-transparent), countries, water names
    gl = ax.gridlines(crs=PC, xlocs=range(50, 81, 2), ylocs=range(32, 50, 2), color='#14233A', alpha=0.13, lw=0.7, zorder=2.5)
    halo = [pe.withStroke(linewidth=5, foreground='white', alpha=0.85)]
    for (lo, la), nm_ in COUNTRIES:
        ax.text(lo, la, nm_[L], transform=PC, fontsize=19, fontweight='bold', color='#33485C', ha='center', va='center', path_effects=halo, zorder=6, alpha=0.9)
    for (lo, la), nm_ in WATER:
        ax.text(lo, la, nm_[L], transform=PC, fontsize=14, style='italic', color='#2B6A92', ha='center', va='center', path_effects=halo, zorder=6)
    # the 14 cards: placed OFF Uzbekistan where they can be (over the neighbours, the seas, the margins), close to their dot, never over
    # another card, dot, leader or country name; a thin leader line from the dot (the owner, 24.12.2026: «названия не должны закрывать карту»)
    fig.canvas.draw()
    def to_px(lo, la):
        x, y = P.transform_point(lo, la, PC); return ax.transData.transform((x, y))
    items = []
    for k, lo, la, nm_ in TERR:
        terr, city = nm_[L]
        if obs is None: items.append(dict(k=k, lo=lo, la=la, terr=terr, city=city, v=bilinear(lon, lat, T, lo, la)))
        else:
            o = obs.get(k)
            if o: items.append(dict(k=k, lo=lo, la=la, terr='', city=city, v=o['t'], dec=True))
            else: items.append(dict(k=k, lo=lo, la=la, terr='', city=city, v=None, tv=None))
    vals = {it['k']: (round(it['v'], 1) if it['v'] is not None else None) for it in items}
    place_cards(fig, ax, P, PC, to_px, items, B, L)
    a0 = ax.get_window_extent(); AX = (a0.x0 + 14, a0.y0 + 14, a0.x1 - 14, a0.y1 - 14)
    # north arrow and scale bar (km, measured in the projection at the bar's latitude)
    nx, ny = AX[0] + 70, AX[3] - 130; inv = fig.transFigure.inverted()
    (ax0, ay0), (ax1, ay1) = inv.transform((nx, ny)), inv.transform((nx, ny + 70))
    fig.add_artist(matplotlib.patches.FancyArrow(ax0, ay0, 0, ay1 - ay0, width=0.0016, head_width=0.007, head_length=0.012, color='#0F2238', zorder=20, length_includes_head=True))
    fig.text(ax0, ay0 - 30 / HPX, X['north'], ha='center', fontsize=20, fontweight='bold', color='#0F2238', zorder=20)
    lo_s, la_s = 56.4, 36.9; x_a, y_a = P.transform_point(lo_s, la_s, PC)
    k_ = 1.0 / np.cos(np.radians(la_s - 41.3)) if False else 1.0
    (p0x, p0y) = ax.transData.transform((x_a, y_a)); (p1x, _) = ax.transData.transform((x_a + 200000, y_a))
    (q0x, q0y), (q1x, _) = inv.transform((p0x, p0y)), inv.transform((p1x, p0y))
    fig.add_artist(FancyBboxPatch((q0x - 14 / WPX, q0y - 18 / HPX), (q1x - q0x) + 70 / WPX, 70 / HPX, boxstyle='round,pad=0,rounding_size=0.003', fc='white', ec='#C3CEDA', alpha=0.92, zorder=19))
    for i in range(4):
        fig.add_artist(matplotlib.patches.Rectangle((q0x + (q1x - q0x) * i / 4, q0y), (q1x - q0x) / 4, 9 / HPX, fc='#0F2238' if i % 2 == 0 else 'white', ec='#0F2238', lw=1, zorder=20))
    for d_ in (0, 100, 200):
        fig.text(q0x + (q1x - q0x) * d_ / 200, q0y + 18 / HPX, f"{d_}" + (f" {X['km']}" if d_ == 200 else ''), ha='center', fontsize=13, color='#0F2238', zorder=20)
    # header
    vl = F['valid'] + dt.timedelta(hours=5)
    fig.text(60 / WPX, 1 - 70 / HPX, X['kicker'], fontsize=20, fontweight='bold', color='#1E6F8C')
    fig.text(60 / WPX, 1 - 150 / HPX, X['ftitle'] if obs is not None else X['title'], fontsize=46, fontweight='bold', color='#0F2238')
    fig.text(60 / WPX, 1 - 210 / HPX, X['fwhen'](vl) if obs is not None else f"{X['date'](vl)} · {vl:%H:%M} (UTC+5) · {X['h2']}", fontsize=24, color='#3A5068', fontweight='bold' if obs is not None else 'normal')
    lg = logo_png(); fig.figimage(lg, xo=WPX - 60 - lg.shape[1] + 30, yo=HPX - 40 - lg.shape[0], zorder=30)
    mm = MON[L][made.month - 1]; ms = f"{made.day}-{mm}" if L == 'uz' else f"{made.day} {mm}"   # the update time, on the picture itself
    fig.text((WPX - 60) / WPX, 1 - 240 / HPX, f"{X['upd']}: {ms}, {made:%H:%M} (UTC+5)", fontsize=21, fontweight='bold', color='#1E6F8C', ha='right')
    # the legend: the classes of the map's own range, pointed ends, values at the class edges
    lo_ = max(-40, 2 * math.floor(np.nanmin(T[(lat[:, None] > VIEW[1]) & (lat[:, None] < VIEW[3]) & (lon[None, :] > VIEW[0]) & (lon[None, :] < VIEW[2])]) / 2) - 2)
    hi_ = min(50, 2 * math.ceil(np.nanmax(T[(lat[:, None] > VIEW[1]) & (lat[:, None] < VIEW[3]) & (lon[None, :] > VIEW[0]) & (lon[None, :] < VIEW[2])]) / 2) + 2)
    lo_ = min(lo_, hi_ - 20)
    li, hi_i = R.TLEV.index(lo_), R.TLEV.index(hi_)
    cols = [R.THEX[li - 1]] + R.THEX[li:hi_i] + [R.THEX[hi_i]]
    lx0, lx1, ly, lh = 160, WPX - 160, HPX - 290, 46; tri = 70
    def fx(x): return x / WPX
    def fy(y): return (HPX - y) / HPX
    fig.text(60 / WPX, fy(ly - 22), X['leg'], fontsize=22, fontweight='bold', color='#0F2238')
    fig.text((WPX - 60) / WPX, fy(ly - 22), X['fleg'] if obs is not None else X['legr'], fontsize=16, color='#4A5D70', ha='right')
    n_in = len(cols) - 2; bw = (lx1 - lx0 - 2 * tri) / n_in
    fig.add_artist(Polygon([(fx(lx0 + tri), fy(ly)), (fx(lx0), fy(ly + lh / 2)), (fx(lx0 + tri), fy(ly + lh))], closed=True, fc=cols[0], ec='#14233A', lw=0.8))
    fig.add_artist(Polygon([(fx(lx1 - tri), fy(ly)), (fx(lx1), fy(ly + lh / 2)), (fx(lx1 - tri), fy(ly + lh))], closed=True, fc=cols[-1], ec='#14233A', lw=0.8))
    for i, cc in enumerate(cols[1:-1]):
        x = lx0 + tri + i * bw
        fig.add_artist(matplotlib.patches.Rectangle((fx(x), fy(ly + lh)), bw / WPX, lh / HPX, fc=cc, ec='white', lw=0.8))
    fig.add_artist(matplotlib.patches.Rectangle((fx(lx0 + tri), fy(ly + lh)), (lx1 - lx0 - 2 * tri) / WPX, lh / HPX, fc='none', ec='#14233A', lw=0.8))
    for i, e in enumerate(R.TLEV[li:hi_i + 1]):
        x = lx0 + tri + i * bw
        fig.text(fx(x), fy(ly + lh + 30), ('+' if e > 0 else '−' if e < 0 else '') + str(abs(e)), ha='center', fontsize=16, color='#0F2238', fontweight='bold' if e == 0 else 'normal')
    # sources
    res = '0,1°' if F['res'] == '0p1' else '0,25°'
    if L == 'en': res = res.replace(',', '.')
    if obs is not None:   # the merged map: the numbers' source, then the colour's
        fig.text(60 / WPX, 150 / HPX, X['fsrc'], fontsize=16, color='#3A5068'); fig.text(60 / WPX, 118 / HPX, X['fmod'](res, F['run']), fontsize=16, color='#3A5068')
    else: fig.text(60 / WPX, 120 / HPX, X['src'](res, F['run'], made), fontsize=16, color='#3A5068')
    fig.text(60 / WPX, 80 / HPX, X['geo'], fontsize=16, color='#3A5068')
    fig.text(60 / WPX, 38 / HPX, X['note'], fontsize=16, fontweight='bold', color='#3A5068')
    fig.text((WPX - 60) / WPX, 38 / HPX, '@osmon_obhavo · @ObHavo_ECMWF_bot', fontsize=16, color='#3A5068', ha='right')
    fig.savefig(out, dpi=DPI, facecolor=fig.get_facecolor()); plt.close(fig)
    return vals


def place_cards(fig, ax, P, PC, to_px, items, B, L, obs=False):
    """the cards with a cost search: distance from the dot + a heavy price for covering Uzbekistan + no overlaps, no crossing leaders"""
    import matplotlib
    from matplotlib.patches import FancyBboxPatch
    from matplotlib.font_manager import FontProperties
    from matplotlib.textpath import TextPath
    from shapely.geometry import Polygon as SP, box as SB, LineString
    from shapely.ops import unary_union
    a0 = ax.get_window_extent(); AX = (a0.x0 + 16, a0.y0 + 16, a0.x1 - 16, a0.y1 - 16)
    uz = unary_union([SP([to_px(lo, la) for lo, la in ring]).buffer(0) for ring in B['uz'] if len(ring) > 3]).buffer(6)
    obst = []
    for it in items:
        it['px'], it['py'] = to_px(it['lo'], it['la']); obst.append(SB(it['px'] - 9, it['py'] - 9, it['px'] + 9, it['py'] + 9))
    for (lo, la), nm_ in COUNTRIES:
        px, py = to_px(lo, la); w = len(nm_[L]) * 8.5 + 20; obst.append(SB(px - w, py - 18, px + w, py + 18))
    fb = FontProperties(family='Inter', weight='bold', size=20); fs = FontProperties(family='Inter', size=12.5)
    def tw(t, fp): return TextPath((0, 0), t, prop=fp).get_extents().width * 100 / 72 if t else 0
    for it in items:
        tv = it.get('tv', int(round(it['v'])) if it['v'] is not None else None)
        if it.get('dec'): v_ = round(it['v'], 1); it['ts'] = ('+' if v_ > 0 else '−' if v_ < 0 else '') + f'{abs(v_):.1f}'.replace('.', '.' if L == 'en' else ',') + '°'; tv = v_
        else: it['ts'] = '—' if tv is None else ('+' if tv > 0 else '−' if tv < 0 else '') + f'{abs(tv)}°'
        it['col'] = '#5A6B7C' if tv is None else '#1F5FA8' if tv < 0 else '#C2531B' if tv > 0 else '#3A4A5C'
        it['w'] = max(tw(it['terr'], fs), tw(it['city'], fb) + 18 + tw(it['ts'], fb), tw(it.get('sub') or '', FontProperties(family='Inter', size=11.5))) + 28; it['h'] = (68 if it['terr'] else 48) + (20 if it.get('sub') else 0)
    # the crowded dots first: they need the free space most
    order = sorted(items, key=lambda it: -sum(1 for o in items if o is not it and math.hypot(it['px'] - o['px'], it['py'] - o['py']) < 300))
    cards, leaders = [], []
    for it in order:
        best = None
        for r in range(70, 820, 22):
            for ang in range(0, 360, 12):
                c_, s_ = math.cos(math.radians(ang)), math.sin(math.radians(ang)); ox, oy = it['px'] + r * c_, it['py'] + r * s_
                x0 = ox - it['w'] / 2 if abs(c_) < 0.35 else (ox if c_ > 0 else ox - it['w']); y0 = oy - it['h'] / 2
                bx = SB(x0, y0, x0 + it['w'], y0 + it['h'])
                if x0 < AX[0] or y0 < AX[1] or x0 + it['w'] > AX[2] or y0 + it['h'] > AX[3]: continue
                if any(bx.intersects(o) for o in obst) or any(bx.buffer(8).intersects(c) for c in cards): continue
                ex, ey = min(max(it['px'], x0), x0 + it['w']), min(max(it['py'], y0), y0 + it['h']); ld = LineString([(it['px'], it['py']), (ex, ey)])
                if any(ld.crosses(l) for l in leaders) or any(ld.intersects(c) for c in cards): continue
                cost = r + 3200 * bx.intersection(uz).area / bx.area
                if best is None or cost < best[0]: best = (cost, bx, ld)
            if best and best[0] < r: break          # nothing nearer can be cheaper
        if best is None: log('no free place for', it['k']); continue
        _, bx, ld = best; cards.append(bx); leaders.append(ld); it['box'] = bx.bounds; it['lead'] = list(ld.coords)
    inv = fig.transFigure.inverted(); W_, H_ = fig.bbox.width, fig.bbox.height
    for it in items:
        if 'box' not in it: continue
        x0, y0, x1, y1 = it['box']; (fx0, fy0), (fx1, fy1) = inv.transform((x0, y0)), inv.transform((x1, y1))
        (lx0, ly0), (lx1, ly1) = inv.transform(it['lead'][0]), inv.transform(it['lead'][1])
        fig.add_artist(matplotlib.lines.Line2D([lx0, lx1], [ly0, ly1], color='#14233A', lw=1.2, zorder=20))
        fig.add_artist(FancyBboxPatch((fx0, fy0), fx1 - fx0, fy1 - fy0, boxstyle='round,pad=0,rounding_size=0.004', fc='white', ec='#C3CEDA', lw=1.2, zorder=21))
        if it['terr']: fig.text(fx0 + 14 / W_, fy1 - 24 / H_, it['terr'], fontproperties=fs, color='#4A5D70', zorder=22)
        yb = fy0 + (16 + (20 if it.get('sub') else 0) - (2 if not it['terr'] else 0)) / H_
        fig.text(fx0 + 14 / W_, yb, it['city'], fontproperties=fb, color='#0F2238', zorder=22)
        fig.text(fx1 - 14 / W_, yb, it['ts'], fontproperties=fb, color=it['col'], zorder=22, ha='right')
        if it.get('sub'): fig.text(fx0 + 14 / W_, fy0 + 12 / H_, it['sub'], fontsize=11.5, color='#6A7B8C', zorder=22)
        ax.plot([it['lo']], [it['la']], 'o', ms=11, mfc='#D7263D', mec='white', mew=2.2, transform=PC, zorder=7)   # the centre: a red dot


def fields(a, valid):
    if a.fields:
        d = np.load(a.fields, allow_pickle=True); F = {k: d[k] for k in d.files}; F['run'] = dt.datetime.fromisoformat(str(F['run'])); F['res'] = str(F['res']); return F
    return fetch(valid)


def main():
    ap = argparse.ArgumentParser(); ap.add_argument('out'); ap.add_argument('--valid', default=''); ap.add_argument('--fields', default='')
    ap.add_argument('--langs', default='uz,ru,en'); ap.add_argument('--fact', action='store_true', help='the observation map (METAR)'); a = ap.parse_args()
    out = pathlib.Path(a.out); out.mkdir(parents=True, exist_ok=True)
    now = dt.datetime.now(dt.timezone.utc).replace(tzinfo=None)
    if a.fact:   # the observed temperatures: nothing from the model on this picture
        obs = metar(now)
        if len(obs) < 6: raise SystemExit(f'only {len(obs)} stations reported in the last 3 hours: no map (the last good one stays)')
        from collections import Counter   # the observation time: the hour most stations reported (08:00, 20:00 …); only those reports are shown
        tmax = Counter(o['time'] for o in obs.values()).most_common(1)[0][0]; obs = {k: o for k, o in obs.items() if o['time'] == tmax}
        if tmax.hour % 3: raise SystemExit(f'observations at {tmax:%H:%M} UTC: no model step at that time')
        F = dict(fields(a, tmax), valid=tmax)
        try: relief = dem()
        except Exception as ex: relief = None; log('relief not available:', repr(ex)[:160])
        made = now + dt.timedelta(hours=5)
        for L in a.langs.split(','): draw(F, L, out / f'fact_{L}.png', relief, made, obs=obs); log('fact map', L)
        json.dump(dict(obs={k: dict(t=o['t'], wmo=o['icao'], time=f"{o['time']:%Y-%m-%dT%H:%MZ}") for k, o in obs.items()}, valid=f'{tmax:%Y-%m-%dT%H:%MZ}', run=f"{F['run']:%Y-%m-%dT%H:%MZ}", res=F['res'],
                       made=f'{now:%Y-%m-%dT%H:%MZ}'), open(out / 'fact_meta.json', 'w'), ensure_ascii=False, indent=1)
        return
    valid = dt.datetime.fromisoformat(a.valid) if a.valid else (now + dt.timedelta(minutes=90)).replace(minute=0, second=0, microsecond=0)
    if not a.valid: valid -= dt.timedelta(hours=valid.hour % 3)          # the 3-hourly step nearest to now
    F = fields(a, valid)
    F['valid'] = valid; log('field', F['run'], '+', F.get('step'), 'h', F['res'], np.nanmin(F['t']).round(1), '…', np.nanmax(F['t']).round(1), '°C')
    try: relief = dem()
    except Exception as ex: relief = None; log('relief not available:', repr(ex)[:160])
    made = now + dt.timedelta(hours=5); meta = None
    for L in a.langs.split(','):
        vals = draw(F, L, out / f'temp_{L}.png', relief, made); meta = vals; log('map', L)
    json.dump(dict(run=f"{F['run']:%Y-%m-%dT%H:%MZ}", valid=f'{valid:%Y-%m-%dT%H:%MZ}', res=F['res'], made=f'{now:%Y-%m-%dT%H:%MZ}', centres=meta),
              open(out / 'temp_meta.json', 'w'), ensure_ascii=False, indent=1)


if __name__ == '__main__':
    main()
