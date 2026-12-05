"""Forecast maps of Uzbekistan by regions in the broadcast (Fox-Weather) look: colour zones with a scale strip on top, a name + value chip on every region.
Temperature, precipitation (rain mm / snow cm) and wind (gusts) for 48 hours, 72 hours, 7 days and 15 days (ECMWF IFS via Open-Meteo, 14 regions).
Photos (1920x1080 JPEG) for every horizon; videos (1920x1080 MP4) for 72 h (6-hour steps), 7 and 15 days (day by day): temperature → precipitation → wind.
Usage: python tools/fox_maps.py out [--fixture] [--langs ru,uz,en]  →  out/{h}_{v}_{lang}.jpg (h 48|72|7|15, v t|p|w), out/{h}_{lang}.mp4 (h 72|7|15), out/meta.json"""
import sys, os, io, json, math, shutil, subprocess, tempfile, pathlib, datetime as dt, concurrent.futures as cf
import numpy as np
from PIL import Image, ImageDraw, ImageFont, ImageFilter

ROOT = pathlib.Path(__file__).resolve().parent.parent
W, H = 1920, 1080
FD = '/usr/share/fonts/opentype/inter/'
ARGS = [a for a in sys.argv[1:] if not a.startswith('--')]
OUT = pathlib.Path(ARGS[0]); OUT.mkdir(parents=True, exist_ok=True)
FIX = '--fixture' in sys.argv
LANGS = (sys.argv[sys.argv.index('--langs') + 1] if '--langs' in sys.argv else 'ru,uz,en').split(',')
TASH = 5
LAT0, LAT1 = 36.9, 45.9; TOP = 165                        # the map under the header
SC = 0.86 * (H - TOP - 20) / (LAT1 - LAT0);  # the map a bit smaller: room around the republic for the labels
YOFF = 26; COSL = math.cos(math.radians(41)); LONC = 64.6
LON0, LON1 = LONC - W / 2 / (SC * COSL), LONC + W / 2 / (SC * COSL)


def F(w, s):
    for p in (f'{FD}Inter-{w}.otf', f'/usr/share/fonts/truetype/inter/Inter-{w}.ttf', '/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf'):
        if os.path.exists(p): return ImageFont.truetype(p, s)
    return ImageFont.load_default()


def px(lon, lat): return ((lon - LON0) * SC * COSL, TOP + YOFF + (LAT1 - lat) * SC)


# ---------- scales (edges → colours, one chip per bin) ----------
SCALES = {
    't': dict(edges=[-20, -10, -5, 0, 5, 10, 15, 20, 25, 30, 35, 40], unit='°',
              cols=['#5b3fd0', '#3b6cf0', '#2f9bf5', '#35c3f0', '#43d6b4', '#7fdc5a', '#d6e84a', '#fbc531', '#f7931e', '#ef5a28', '#d3262f', '#a2124f', '#6b0b3d']),
    'p': dict(edges=[0.5, 1, 3, 5, 10, 20, 40, 80], unit='',
              cols=['#8fa3c0', '#7ec8f2', '#38a0f0', '#2f6fe0', '#7a46d8', '#b13fd0', '#e0449c', '#ff6b6b', '#ffd166']),
    'w': dict(edges=[3, 6, 9, 12, 15, 20, 25], unit='',
              cols=['#8fa3c0', '#43c6c0', '#7fdc5a', '#e5e04a', '#fbae2f', '#ef6a28', '#d3262f', '#8f1a6b']),
}


def binof(v, sc): return sum(v >= e for e in sc['edges'])


def fmt_edge(e, v):
    return ('−' if e < 0 else '') + (f'{abs(e):g}')


# ---------- text ----------
TX = {
    'ru': dict(t='ТЕМПЕРАТУРА', p='ОСАДКИ', w='ПОРЫВЫ ВЕТРА', uz='УЗБЕКИСТАН', mm='мм', cm='см', ms='м/с', hr={'48': '48 ЧАСОВ', '72': '72 ЧАСА', '7': '7 ДНЕЙ', '15': '15 ДНЕЙ'},
               wd=['ПН', 'ВТ', 'СР', 'ЧТ', 'ПТ', 'СБ', 'ВС'], mo=['ЯНВ', 'ФЕВ', 'МАР', 'АПР', 'МАЯ', 'ИЮН', 'ИЮЛ', 'АВГ', 'СЕН', 'ОКТ', 'НОЯ', 'ДЕК'], dry='без осадков', rng='макс/мин', now='ГОРЫ', src='ECMWF · Open-Meteo', upd='обновлено', night='ночь', day='день',
               neigh={'KZ': 'КАЗАХСТАН', 'KG': 'КЫРГЫЗСТАН', 'TJ': 'ТАДЖИКИСТАН', 'TM': 'ТУРКМЕНИСТАН', 'AF': 'АФГАНИСТАН'}),
    'uz': dict(t='HARORAT', p='YOG‘IN', w='SHAMOL SHIDDATI', uz='O‘ZBEKISTON', mm='mm', cm='sm', ms='m/s', hr={'48': '48 SOAT', '72': '72 SOAT', '7': '7 KUN', '15': '15 KUN'},
               wd=['DU', 'SE', 'CH', 'PA', 'JU', 'SH', 'YA'], mo=['YAN', 'FEV', 'MAR', 'APR', 'MAY', 'IYN', 'IYL', 'AVG', 'SEN', 'OKT', 'NOY', 'DEK'], dry='yog‘insiz', rng='maks/min', now='', src='ECMWF · Open-Meteo', upd='yangilandi', night='tun', day='kun',
               neigh={'KZ': 'QOZOG‘ISTON', 'KG': 'QIRG‘IZISTON', 'TJ': 'TOJIKISTON', 'TM': 'TURKMANISTON', 'AF': 'AFG‘ONISTON'}),
    'en': dict(t='TEMPERATURE', p='PRECIPITATION', w='WIND GUSTS', uz='UZBEKISTAN', mm='mm', cm='cm', ms='m/s', hr={'48': '48 HOURS', '72': '72 HOURS', '7': '7 DAYS', '15': '15 DAYS'},
               wd=['MON', 'TUE', 'WED', 'THU', 'FRI', 'SAT', 'SUN'], mo=['JAN', 'FEB', 'MAR', 'APR', 'MAY', 'JUN', 'JUL', 'AUG', 'SEP', 'OCT', 'NOV', 'DEC'], dry='no precipitation', rng='high/low', now='', src='ECMWF · Open-Meteo', upd='updated', night='night', day='day',
               neigh={'KZ': 'KAZAKHSTAN', 'KG': 'KYRGYZSTAN', 'TJ': 'TAJIKISTAN', 'TM': 'TURKMENISTAN', 'AF': 'AFGHANISTAN'}),
}
SHORT = {'ru': {13: 'Ташкент', 3: 'Каракалпакстан'}, 'uz': {13: 'Toshkent sh.', 3: 'Qoraqalpog‘iston'}, 'en': {13: 'Tashkent', 3: 'Karakalpakstan'}}
CUT = {'ru': [' обл.', ' область'], 'uz': [' viloyati', ' shahri'], 'en': [' Region', ' Province', ' City']}
PRI = {13: 0, 8: 1, 1: 2, 0: 3, 2: 4, 9: 5, 10: 6, 7: 7}
# (unused) where the label sits relative to the region's centre (px) — the Fergana valley and Tashkent are crowded
OFF = {0: (95, 30), 1: (-40, -92), 2: (-130, 58), 3: (0, 0), 4: (0, 0), 5: (0, 0), 6: (0, 0), 7: (0, 0), 8: (112, -62), 9: (30, 34), 10: (0, 18), 11: (0, 0), 12: (0, 0), 13: (-132, -18)}


# ---------- data ----------
G = json.load(open(ROOT / 'prob' / 'geo_admin.json'))['UZ']['adm1']
GP = json.load(open(ROOT / 'prob' / 'geo_prob.json'))


def fetch():
    """Hourly ECMWF IFS at the 14 region centres for 15 days: temperature, precipitation, snowfall, gusts (local time)."""
    import requests
    n = len(G); lat = ','.join(f"{a['c'][1]:.3f}" for a in G); lon = ','.join(f"{a['c'][0]:.3f}" for a in G)
    r = requests.get('https://api.open-meteo.com/v1/forecast', params=dict(latitude=lat, longitude=lon, hourly='temperature_2m,precipitation,snowfall,wind_gusts_10m', models='ecmwf_ifs025',
                                                                           timezone='Asia/Tashkent', forecast_days=16, wind_speed_unit='ms'), timeout=90)
    r.raise_for_status(); J = r.json(); J = J if isinstance(J, list) else [J]
    t = [dt.datetime.fromisoformat(x) for x in J[0]['hourly']['time']]
    g = lambda k: np.array([[np.nan if v is None else v for v in p['hourly'][k]] for p in J], float)   # region × hour
    return t, g('temperature_2m'), g('precipitation'), g('snowfall'), g('wind_gusts_10m')


def fixture():
    rng = np.random.default_rng(5); t = [dt.datetime.now().replace(minute=0, second=0, microsecond=0, hour=0) + dt.timedelta(hours=i) for i in range(16 * 24)]
    n, m = len(G), len(t); base = np.array([a['c'][1] for a in G])[:, None]; hh = np.arange(m)[None, :]
    T = 24 - (base - 37) * 2.6 - 14 + 6 * np.sin(hh / 24 * 6.28 - 2) + rng.normal(0, 1, (n, m)) + np.sin(hh / 90 + np.arange(n)[:, None]) * 4
    P = np.clip(rng.normal(-0.15, 0.4, (n, m)), 0, None) * (np.sin(hh / 40 + np.arange(n)[:, None]) > 0.2) * 3
    S = np.where(T < 1, P * 0.9, 0) * 1.0; Wd = np.clip(5 + 6 * np.abs(np.sin(hh / 30 + np.arange(n)[:, None])) + rng.normal(0, 1.5, (n, m)), 0, None)
    return t, T, P, S, Wd


def windows(t, hrs):
    """The spans to draw: 'h' → list of (label, slice) — one for the photo (the whole period) and the steps of the video."""
    i0 = 0  # the first midnight of today (the arrays begin there)
    day = lambda k: slice(i0 + 24 * k, i0 + 24 * (k + 1))
    return day


def region_val(var, T, P, S, Wd, sl):
    """Per region: for the photo — the period's value; the values in 'v' (number), 'txt2' (extra)."""
    out = []
    for i in range(len(G)):
        if var == 't': out.append((float(np.nanmax(T[i, sl])), float(np.nanmin(T[i, sl]))))
        elif var == 'p':
            mm = float(np.nansum(P[i, sl])); sn = float(np.nansum(S[i, sl]))  # Open-Meteo snowfall is in cm
            out.append((mm, sn))
        else: out.append((float(np.nanmax(Wd[i, sl])), 0.0))
    return out


# ---------- drawing ----------
def hexc(h): h = h.lstrip('#'); return tuple(int(h[i:i + 2], 16) for i in (0, 2, 4))


def base_layer():
    """Dark map: the neighbours, the 14 regions' outlines (filled later), a vignette."""
    im = Image.new('RGB', (W, H), (104, 144, 196)); d = ImageDraw.Draw(im, 'RGBA')
    for k in range(0, H, 6): d.line((0, k, W, k), fill=(255, 255, 255, 3))
    for iso, c in GP['countries'].items():
        for ring in c['rings']:
            if any(LON0 - 3 < p[0] < LON1 + 3 and LAT0 - 3 < p[1] < LAT1 + 3 for p in ring):
                pts = [px(*p) for p in ring]
                if len(pts) > 2: d.polygon(pts, fill=(146, 178, 220, 255)); d.line(pts + [pts[0]], fill=(214, 228, 248, 255), width=2)
    return im


BASE = None
RELIEF = None


def chip(d, xy, text, font, fill, fg=(255, 255, 255), pad=(12, 5), r=9, outline=(8, 16, 34)):
    w = d.textlength(text, font=font); a = font.size
    x, y = xy; box = (x - w / 2 - pad[0], y - a / 2 - pad[1], x + w / 2 + pad[0], y + a / 2 + pad[1] + 2)
    d.rounded_rectangle(box, r, fill=fill, outline=outline, width=3)
    d.text((x, y + 1), text, font=font, fill=fg, anchor='mm')
    return box


def label_of(L, a):
    s = SHORT[L].get(a['id'])
    if s: return s
    n = a['name'][L]
    for c in CUT[L]: n = n.replace(c, '')
    return n.strip()


def draw(L, var, vals, title2, foot=None, snow_mode=None, part='full'):
    """One frame: header (title, scale strip, period), regions coloured by their value, name + value chips."""
    global BASE
    if BASE is None: BASE = base_layer()
    X = TX[L]; sc = SCALES[var]
    im = BASE.copy(); d = ImageDraw.Draw(im, 'RGBA')
    ov = Image.new('RGBA', (W, H), (0, 0, 0, 0)); od = ImageDraw.Draw(ov)
    cols = [hexc(c) for c in sc['cols']]
    for a, v in zip(G, vals):
        if var == 't': k = binof(0.5 * (v[0] + v[1]) if title2.get('mean') else v[0], sc)
        elif var == 'p': k = binof(max(v[0], v[1] * 0.9), sc)
        else: k = binof(v[0], sc)
        for ring in a['r']:
            pts = [px(*p) for p in ring]
            if len(pts) > 2: od.polygon(pts, fill=cols[k] + (232,))
    ov = ov.filter(ImageFilter.GaussianBlur(0.6)); im = Image.alpha_composite(im.convert('RGBA'), ov); d = ImageDraw.Draw(im, 'RGBA')
    for a in G:
        for ring in a['r']:
            pts = [px(*p) for p in ring]
            if len(pts) > 2: d.line(pts + [pts[0]], fill=(255, 255, 255, 235), width=3, joint='curve')
    base_im = im.convert('RGB'); lay = Image.new('RGBA', (W, H), (0, 0, 0, 0)); d = ImageDraw.Draw(lay)  # names, values and header go on their own layer: a cross-fade moves the colours only, the text never ghosts
    # labels: each as near to its region's centre as it can be without touching the others
    fl = F('Bold', 22); fv = F('ExtraBold', 34); fv2 = F('Bold', 26)
    texts = {}
    for a, v in zip(G, vals):
        if var == 't':
            hi, lo = v; txt = f"{hi:+.0f}°" if title2.get('single') else f"{hi:+.0f}° / {lo:+.0f}°"; txt = txt.replace('-', '−').replace('+0°', '0°').replace('−0°', '0°').replace('+0 ', '0 ').replace('−0 ', '0 ')
        elif var == 'p':
            mm, sn = v; snow = sn >= 0.5 and sn >= mm * 0.6
            txt = '—' if (mm < 0.5 and sn < 0.5) else (f"{sn:.0f} {X['cm']}" if sn >= 1 else f"{sn:.1f} {X['cm']}") if snow else (f"{mm:.0f} {X['mm']}" if mm >= 10 else f"{mm:.1f} {X['mm']}")
        else: txt = f"{v[0]:.0f} {X['ms']}"
        texts[a['id']] = txt
    boxes = [(28, 24, W - 28, 150)]
    REF = '+88°' if (var == 't' and title2.get('single')) else {'t': '+88° / −88°', 'p': f"88.8 {X['mm']}", 'w': f"88 {X['ms']}"}[var]
    def size(a):  # the same for every step of a video (the width of the longest possible value): the labels never jump from frame to frame
        wn = d.textlength(label_of(L, a), font=fl) + 24; wv = d.textlength(REF, font=fv2 if len(REF) > 7 else fv) + 28
        return max(wn, wv), 92
    hit = lambda b, o: not (b[2] < o[0] or b[0] > o[2] or b[3] < o[1] or b[1] > o[3])
    place = {}
    # names and values stand OUTSIDE the republic, in two columns (west and east of it); an arrow points to the region: the map itself stays open
    order = sorted(G, key=lambda a: px(*a['c'])[0]); half = len(order) // 2
    for side, grp in (('L', order[:half]), ('R', order[half:])):
        grp = sorted(grp, key=lambda a: px(*a['c'])[1])
        ys = [min(max(px(*a['c'])[1], TOP + 70), H - 140) for a in grp]
        for i in range(1, len(ys)): ys[i] = max(ys[i], ys[i - 1] + 96)             # not closer than one label
        over = ys[-1] - (H - 140)
        if over > 0:
            ys = [y - over for y in ys]
            for i in range(len(ys) - 2, -1, -1): ys[i] = min(ys[i], ys[i + 1] - 96)
        wmax = max(size(a)[0] for a in grp)
        x = 18 + wmax / 2 + 6 if side == 'L' else W - 18 - wmax / 2 - 6
        for a, y in zip(grp, ys):
            cx, cy = px(*a['c']); w, h = size(a); xx = x - wmax / 2 + w / 2 if side == 'L' else x + wmax / 2 - w / 2   # the labels touch the picture's edge side by side
            boxes.append((xx - w / 2 - 4, y - 48, xx + w / 2 + 4, y + 46)); place[a['id']] = (xx, y, cx, cy)
    fn = F('SemiBold', 26)
    for iso, (lo, la) in {'KZ': (62.0, 45.6), 'KG': (75.5, 42.3), 'TJ': (71.8, 37.2), 'TM': (58.5, 37.5), 'AF': (66.5, 36.95)}.items():
        x, y = px(lo, la); wn = d.textlength(X['neigh'][iso], font=fn); b = (x - wn / 2 - 6, y - 18, x + wn / 2 + 6, y + 18)
        if 0 < b[0] and b[2] < W - 20 and TOP < b[1] and b[3] < H - 70 and not any(hit(b, o) for o in boxes): d.text((x, y), X['neigh'][iso], font=fn, fill=(246, 250, 255, 255), anchor='mm')
    for a in G:  # the arrows first, the labels over their tails
        x, y, cx, cy = place[a['id']]; L_ = math.hypot(x - cx, y - cy)
        if L_ < 1: continue
        ux, uy = (cx - x) / L_, (cy - y) / L_; hx, hy = cx - ux * 4, cy - uy * 4; n_ = 15
        d.line((x, y, hx - ux * n_, hy - uy * n_), fill=(255, 255, 255, 255), width=7); d.line((x, y, hx - ux * n_, hy - uy * n_), fill=(14, 30, 60, 255), width=3)
        tri = [(hx, hy), (hx - ux * 24 - uy * 11, hy - uy * 24 + ux * 11), (hx - ux * 24 + uy * 11, hy - uy * 24 - ux * 11)]
        d.polygon(tri, fill=(255, 255, 255, 255)); d.polygon([(hx - ux * 3, hy - uy * 3), (hx - ux * 22 - uy * 8, hy - uy * 22 + ux * 8), (hx - ux * 22 + uy * 8, hy - uy * 22 - ux * 8)], fill=(14, 30, 60, 255))
    for a, v in zip(G, vals):
        x, y, cx, cy = place[a['id']]
        name = label_of(L, a); wn = d.textlength(name, font=fl)
        d.rounded_rectangle((x - wn / 2 - 12, y - 45, x + wn / 2 + 12, y - 11), 8, fill=(255, 255, 255, 245)); d.text((x, y - 28), name, font=fl, fill=(10, 22, 44), anchor='mm')
        if var == 't':
            hi, lo = v; k = binof(0.5 * (hi + lo) if title2.get('mean') else hi, sc); txt = f"{hi:+.0f}°".replace('-', '−') if title2.get('single') else f"{hi:+.0f}° / {lo:+.0f}°".replace('-', '−')
            txt = txt.replace('+0°', '0°').replace('−0°', '0°')
            col = cols[k]
        elif var == 'p':
            mm, sn = v; snow = sn >= 0.5 and sn * 1.0 >= mm * 0.6
            if mm < 0.5 and sn < 0.5: txt, col = X['dry'].split(' ')[0] if False else '—', cols[0]
            elif snow: txt, col = f"{sn:.0f} {X['cm']}" if sn >= 1 else f"{sn:.1f} {X['cm']}", cols[binof(sn * 0.9, sc)]
            else: txt, col = (f"{mm:.0f} {X['mm']}" if mm >= 10 else f"{mm:.1f} {X['mm']}"), cols[binof(mm, sc)]
        else:
            txt = f"{v[0]:.0f} {X['ms']}"; col = cols[binof(v[0], sc)]
        dark = sum(col) / 3 > 150
        chip(d, (x, y + 18), txt, fv2 if len(txt) > 7 else fv, col + (255,), fg=(10, 22, 44) if dark else (255, 255, 255), pad=(14, 5))
    # header: plaque with the title, the scale strip, the period line
    d.rounded_rectangle((28, 24, W - 28, 150), 18, fill=(8, 18, 40, 240), outline=(255, 255, 255, 70), width=2)
    ft = F('ExtraBold', 44); d.text((58, 38), f"{X[var]}  |  {X['uz']}", font=ft, fill=(255, 255, 255, 255))
    d.text((58, 100), title2['line'], font=F('SemiBold', 30), fill=(255, 196, 61, 255))
    # the scale strip (right half of the plaque)
    n = len(cols); sx0, sx1, sy0, sy1 = 880, W - 56, 38, 90; w = (sx1 - sx0) / n
    for k in range(n):
        x0 = sx0 + k * w; d.rectangle((x0, sy0, x0 + w - 2, sy1), fill=cols[k] + (255,))
        if k < n - 1 or True:
            e = sc['edges']
            lab = f"<{fmt_edge(e[0], 0)}" if k == 0 else fmt_edge(e[k - 1], 0) + ('+' if k == n - 1 else '')
            if var == 'p' and k == 0: lab = '0'
            dark = sum(cols[k]) / 3 > 150; d.text((x0 + w / 2, (sy0 + sy1) / 2), lab, font=F('Bold', 26), fill=(10, 22, 44) if dark else (255, 255, 255), anchor='mm')
    unit = {'t': '°C', 'p': f"{X['mm']} · {X['cm']}", 'w': X['ms']}[var]
    d.text((sx1, 112), unit, font=F('SemiBold', 24), fill=(190, 205, 230, 255), anchor='ra')
    # footer: logo + source
    d.rounded_rectangle((W - 360, H - 62, W - 28, H - 18), 12, fill=(8, 18, 40, 235))
    d.text((W - 194, H - 40), 'OSMON', font=F('ExtraBold', 26), fill=(255, 255, 255, 255), anchor='rm'); d.text((W - 188, H - 40), 'OB-HAVO', font=F('ExtraBold', 26), fill=(255, 196, 61, 255), anchor='lm')
    d.text((34, H - 38), foot or X['src'], font=F('Bold', 22), fill=(16, 32, 62, 255), anchor='lm')
    if part == 'base': return base_im
    if part == 'over': return lay
    return Image.alpha_composite(base_im.convert('RGBA'), lay).convert('RGB')


def line_of(L, t0, t1, hrs):
    X = TX[L]; f = lambda x: f"{X['wd'][x.weekday()]} {x.day} {X['mo'][x.month - 1]}"
    return f"{X['hr'][hrs]}  ·  {f(t0)} – {f(t1)}" if t1.date() != t0.date() else f"{X['hr'][hrs]}  ·  {f(t0)}"


def build():
    t, T, P, S, Wd = fixture() if FIX else fetch()
    d0 = t[0].replace(hour=0)
    day = lambda k: slice(24 * k, 24 * (k + 1)); span = lambda a, b: slice(24 * a, 24 * b)
    meta = {'run': dt.datetime.utcnow().isoformat() + 'Z', 'first': d0.isoformat()}
    jobs = []   # (path, L, var, vals, title2, foot)
    photos = {'48': (0, 2), '72': (0, 3), '7': (0, 7), '15': (0, 15)}
    for hrs, (a, b) in photos.items():
        for L in LANGS:
            for var in 'tpw':
                vals = region_val(var, T, P, S, Wd, span(a, b))
                jobs.append((OUT / f'{hrs}_{var}_{L}.jpg', L, var, vals, dict(line=line_of(L, d0 + dt.timedelta(days=a), d0 + dt.timedelta(days=b - 1), hrs), mean=(hrs in ('7', '15'))), None))
    # the video steps
    vids = []
    for hrs in ('72', '7', '15'):
        for L in LANGS:
            steps = []
            for var in 'tpw':
                if hrs == '72': sl = [(span_ := slice(6 * k, 6 * (k + 1)), d0 + dt.timedelta(hours=6 * k)) for k in range(12)]
                else: sl = [(day(k), d0 + dt.timedelta(days=k)) for k in range(int(hrs))]
                for s, tt in sl:
                    vals = region_val(var, T, P, S, Wd, s)
                    X = TX[L]
                    if hrs == '72': ln = f"{X['wd'][tt.weekday()]} {tt.day} {X['mo'][tt.month - 1]}  ·  {tt:%H:%M}–{(tt + dt.timedelta(hours=6)):%H:%M}"
                    else: ln = f"{X['hr'][hrs]}  ·  {X['wd'][tt.weekday()]} {tt.day} {X['mo'][tt.month - 1]}"
                    steps.append((L, var, vals, dict(line=ln, mean=False, single=(hrs == '72')), None))
            vids.append((hrs, L, steps))
    return jobs, vids, meta


def render_photo(j):
    p, L, var, vals, t2, foot = j; draw(L, var, vals, t2, foot).save(p, quality=91, optimize=True); return str(p)


def render_frame(args):
    path, step = args; draw(*step, part='base').save(path, quality=92); draw(*step, part='over').save(path.replace('.jpg', '.png')); return path


def make_video(hrs, L, steps, tmp):
    hold = {'72': 14, '7': 20, '15': 11}[hrs]; fade = 6; n = 0; prev = None; files = []
    d = pathlib.Path(tmp) / f'{hrs}_{L}'; d.mkdir(parents=True, exist_ok=True)
    keys = []
    with cf.ProcessPoolExecutor(os.cpu_count() or 2) as pool:
        paths = [str(d / f'k{i:03d}.jpg') for i in range(len(steps))]
        list(pool.map(render_frame, zip(paths, steps), chunksize=4))
    bases = [Image.open(p).convert('RGB') for p in paths]; o = d / 'v'; o.mkdir(exist_ok=True); cnt = [0]
    def put(base, ov):
        Image.alpha_composite(base.convert('RGBA'), ov).convert('RGB').save(o / f"{cnt[0]:05d}.jpg", quality=88); cnt[0] += 1
    for i, im in enumerate(bases):
        ov = Image.open(paths[i].replace('.jpg', '.png')).convert('RGBA')
        if i and steps[i][1] == steps[i - 1][1]:   # inside a section: a soft cross-fade of the colours (names and values stay sharp)
            for k in range(1, fade + 1): put(Image.blend(bases[i - 1], im, k / (fade + 1)), ov)
        for _ in range(hold): put(im, ov)
    for _ in range(18): put(bases[-1], ov)
    out = range(cnt[0])
    dest = OUT / f'{hrs}_{L}.mp4'
    subprocess.run(['ffmpeg', '-y', '-loglevel', 'error', '-framerate', '24', '-i', str(o / '%05d.jpg'), '-f', 'lavfi', '-i', 'anullsrc=r=44100:cl=mono', '-c:v', 'libx264', '-preset', 'veryfast', '-crf', '26', '-pix_fmt', 'yuv420p',
                    '-vf', 'scale=1920:1080', '-c:a', 'aac', '-b:a', '24k', '-shortest', '-movflags', '+faststart', str(dest)], check=True)
    shutil.rmtree(d, ignore_errors=True)
    return round(len(out) / 24)


if __name__ == '__main__':
    jobs, vids, meta = build()
    with cf.ProcessPoolExecutor(os.cpu_count() or 2) as pool: list(pool.map(render_photo, jobs, chunksize=3))
    print('photos', len(jobs), flush=True)
    meta['dur'] = {}
    tmp = tempfile.mkdtemp()
    for hrs, L, steps in vids:
        meta['dur'][f'{hrs}_{L}'] = make_video(hrs, L, steps, tmp); print('video', hrs, L, meta['dur'][f'{hrs}_{L}'], flush=True)
    json.dump(meta, open(OUT / 'meta.json', 'w'))
    shutil.rmtree(tmp, ignore_errors=True)
