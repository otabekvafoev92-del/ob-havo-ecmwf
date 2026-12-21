"""📺 TV-style forecast videos of Uzbekistan from the ECMWF fields of the globe video (e7p.npz + e7w.npz), four formats (20.12.2026, the owner:
«the map and colours, the cities' weather not seen, boring» → «as on TV (BBC), map + a city's chart, by days, vertical 9:16»):

  tv     1920×1080  the 14 regions with animated symbols and temperatures in coloured circles, 3-hour steps grouped as night · morning · day · evening
                    for 3 days, rain and snow drifting softly underneath; a lower-third with the day and the time of day
  chart  1920×1080  the map above, Tashkent's 72-hour chart below (temperature, rain and snow, symbols); the time runs on both together
  days   1920×1080  one picture per day for 7 days: a symbol, the day's high and low for each region; a strip of the days along the bottom
  vert   1080×1920  the tv format for phones: the map in the middle, the 14 regions as a list below, big type

Usage: python tools/tv_video.py OUT e7p.npz e7w.npz [--fixture] [--formats tv,chart,days,vert] [--langs ru,uz] [--stills 3,10] [--procs 2]
→ OUT/tv_<format>_<lang>.mp4 (or OUT/still_<format>_<lang>_<sec>.jpg)"""
import sys, os, json, math, pathlib, argparse, subprocess, datetime as dt
import numpy as np, cv2
import cairocffi as cairo
import sys as _sb, pathlib as _pb; _sb.path.insert(0, str(_pb.Path(__file__).resolve().parents[1])); import prob.brand as BR_  # 21.12.2026: the Osmon logo and seal (assets/brand)
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import globe_video as G

ROOT = G.ROOT; TZ = G.TZ; FPS = 25
LANGI = {'uz': 0, 'ru': 1, 'en': 2}
# the 14 regional centres; the tag says the region (Tashkent city and Tashkent region apart)
CITY = [(la, lo, G.UZR[uz]) for la, lo, uz, ru, en in G.UZB]
TX = {
    'ru': dict(title='Прогноз погоды', uzb='Узбекистан', slot=['Ночь', 'Утро', 'День', 'Вечер'], days=['Понедельник', 'Вторник', 'Среда', 'Четверг', 'Пятница', 'Суббота', 'Воскресенье'],
               dshort=['Пн', 'Вт', 'Ср', 'Чт', 'Пт', 'Сб', 'Вс'], mon=['января', 'февраля', 'марта', 'апреля', 'мая', 'июня', 'июля', 'августа', 'сентября', 'октября', 'ноября', 'декабря'],
               d3='на 3 дня', d7='на 7 дней', tash='Ташкент', temp='Температура, °C', prec='Осадки, мм за 3 ч', rain='дождь', snow='снег', src='Данные: ECMWF', hi='макс', lo='мин',
               next='Главное', today='Сегодня', tmr='Завтра'),
    'uz': dict(title='Ob-havo ma’lumoti', uzb='O‘zbekiston', slot=['Tun', 'Ertalab', 'Kunduz', 'Kechqurun'], days=['Dushanba', 'Seshanba', 'Chorshanba', 'Payshanba', 'Juma', 'Shanba', 'Yakshanba'],
               dshort=['Du', 'Se', 'Ch', 'Pa', 'Ju', 'Sh', 'Ya'], mon=['yanvar', 'fevral', 'mart', 'aprel', 'may', 'iyun', 'iyul', 'avgust', 'sentabr', 'oktabr', 'noyabr', 'dekabr'],
               d3='3 kunga', d7='7 kunga', tash='Toshkent', temp='Harorat, °C', prec='Yog‘in, mm (3 soatda)', rain='yomg‘ir', snow='qor', src='Ma’lumot: ECMWF', hi='eng yuqori', lo='eng past',
               next='Asosiysi', today='Bugun', tmr='Ertaga'),
}
INK = (0.11, 0.15, 0.22); MUTED = (0.38, 0.43, 0.52); WHITE = (1, 1, 1)
NAVY = (0.07, 0.16, 0.33); ACCENT = (0.96, 0.55, 0.17)


# ---------------------------------------------------------------- colours
T_STOPS = [(-20, (0.24, 0.18, 0.55)), (-10, (0.18, 0.36, 0.78)), (-4, (0.27, 0.58, 0.92)), (0, (0.42, 0.74, 0.93)), (4, (0.36, 0.72, 0.55)),
           (10, (0.62, 0.78, 0.26)), (15, (0.98, 0.78, 0.18)), (20, (0.98, 0.6, 0.15)), (27, (0.93, 0.34, 0.15)), (35, (0.75, 0.13, 0.2))]


def tcol(t):
    for (a, ca), (b, cb) in zip(T_STOPS, T_STOPS[1:]):
        if t <= b: w = min(1, max(0, (t - a) / (b - a))); return tuple(x * (1 - w) + y * w for x, y in zip(ca, cb))
    return T_STOPS[-1][1]


def font(c, size, bold=True):
    c.select_font_face('Inter', cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_BOLD if bold else cairo.FONT_WEIGHT_NORMAL); c.set_font_size(size)


def text(c, s, x, y, size, rgb=INK, bold=True, align='l', a=1.0):
    font(c, size, bold); e = c.text_extents(s)[4]; xx = x - (e if align == "r" else e / 2 if align == "c" else 0)
    c.set_source_rgba(*rgb, a); c.move_to(xx, y); c.show_text(s); return e


def rrect(c, x, y, w, h, r):
    r = min(r, w / 2, h / 2); c.new_sub_path(); c.arc(x + w - r, y + r, r, -math.pi / 2, 0); c.arc(x + w - r, y + h - r, r, 0, math.pi / 2)
    c.arc(x + r, y + h - r, r, math.pi / 2, math.pi); c.arc(x + r, y + r, r, math.pi, 1.5 * math.pi); c.close_path()


def ease(x): x = min(1, max(0, x)); return x * x * (3 - 2 * x)


def pop(x):  # 0→1 with a small overshoot: the symbols «arrive»
    x = min(1, max(0, x)); return 1 + 2.2 * (x - 1) ** 3 + 1.2 * (x - 1) ** 2 if x < 1 else 1.0


# ---------------------------------------------------------------- the map
class Map:
    """an equirectangular map of Uzbekistan and its neighbours fitted into a rectangle; the base drawn once"""

    def __init__(s, W, H, rect, lon_c=64.4, lat_c=41.25, span=(56.0, 73.4, 36.9, 45.8)):
        s.W, s.H, s.rect = W, H, rect; x, y, w, h = rect; s.kc = math.cos(math.radians(lat_c)); s.lon_c, s.lat_c = lon_c, lat_c
        s.k = min(w / ((span[1] - span[0]) * s.kc), h / (span[3] - span[2])); s.cx, s.cy = x + w / 2, y + h / 2
        s.base = s._base()

    def xy(s, lon, lat): return s.cx + (lon - s.lon_c) * s.kc * s.k, s.cy - (lat - s.lat_c) * s.k

    def lonlat(s, x, y): return s.lon_c + (x - s.cx) / (s.kc * s.k), s.lat_c - (y - s.cy) / s.k

    def _ring(s, c, r):
        for i, (lo, la) in enumerate(r):
            x, y = s.xy(lo, la); (c.move_to if i == 0 else c.line_to)(x, y)
        c.close_path()

    def _base(s):
        surf = cairo.ImageSurface(cairo.FORMAT_ARGB32, s.W, s.H); c = cairo.Context(surf); x, y, w, h = s.rect
        c.rectangle(x, y, w, h); c.clip()
        c.set_source_rgb(0.86, 0.85, 0.79); c.paint()  # outside the countries drawn: land (the real seas and lakes are drawn blue below)
        Cn = json.load(open(ROOT / 'prob' / 'geo_casia.json'))['countries']
        for iso, cc in Cn.items():
            if iso == 'UZ': continue
            for r in cc['rings']: s._ring(c, r)
            c.set_source_rgb(0.86, 0.85, 0.79); c.fill_preserve(); c.set_source_rgba(0.55, 0.55, 0.5, 0.8); c.set_line_width(1.4); c.stroke()
        A = json.load(open(ROOT / 'prob' / 'geo_admin.json'))['UZ']['adm1']; shades = [(0.56, 0.72, 0.44), (0.6, 0.75, 0.47), (0.53, 0.7, 0.42)]
        for i, a in enumerate(A):
            for r in a['r']: s._ring(c, r)
            c.set_source_rgb(*shades[i % 3]); c.fill()
        W_ = json.load(open(ROOT / 'prob' / 'geo_water.json'))
        for L in W_['lakes']:
            r = L['r']; lo = [p[0] for p in r]; la = [p[1] for p in r]
            if max(lo) < 46 or min(lo) > 80 or max(la) < 33 or min(la) > 50: continue
            s._ring(c, r); c.set_source_rgb(0.62, 0.78, 0.9); c.fill()
        c.set_source_rgba(0.42, 0.62, 0.82, 0.9); c.set_line_width(2.0)
        for R in W_['rivers']:
            r = R.get('c') or R.get('r') or []
            if not r or max(p[0] for p in r) < 55 or min(p[0] for p in r) > 76 or max(p[1] for p in r) < 36 or min(p[1] for p in r) > 47: continue
            for i, (lo, la) in enumerate(r):
                px, py = s.xy(lo, la); (c.move_to if i == 0 else c.line_to)(px, py)
            c.stroke()
        for a in A:  # the region borders: white
            for r in a['r']: s._ring(c, r)
        c.set_source_rgba(1, 1, 1, 0.85); c.set_line_width(1.6); c.stroke()
        for r in Cn['UZ']['rings']: s._ring(c, r)
        c.set_source_rgb(*NAVY); c.set_line_width(3.2); c.stroke()
        return np.ndarray((s.H, s.W, 4), np.uint8, surf.get_data()).copy()

    def remap(s, step=4):
        """screen (every step-th pixel) → model grid indices, for cv2.remap of the fields"""
        x, y, w, h = s.rect; xs = np.arange(x, x + w, step, dtype=np.float32); ys = np.arange(y, y + h, step, dtype=np.float32)
        X, Y = np.meshgrid(xs, ys); lo, la = s.lonlat(X, Y); g = s.g
        return (((lo - g['lon0']) % 360) / g['d']).astype(np.float32), ((g['lat0'] - la) / g['d']).astype(np.float32)


def overlay(D, M, h, mx, my):
    """rain and snow (soft, translucent) and a light cloud veil at hour h, as a BGRA layer over the map's rectangle"""
    x, y, w, h_ = M.rect
    R = cv2.remap(G.rain_at(D, h).astype(np.float32), mx, my, cv2.INTER_LINEAR, borderMode=cv2.BORDER_WRAP) * 3
    T = cv2.remap(G.at(D, D.T, D.ts, h).astype(np.float32), mx, my, cv2.INTER_LINEAR, borderMode=cv2.BORDER_WRAP)
    C = cv2.remap(G.at(D, D.C, D.ts, h).astype(np.float32), mx, my, cv2.INTER_LINEAR, borderMode=cv2.BORDER_WRAP)
    R, T, C = (cv2.resize(cv2.GaussianBlur(A, (0, 0), 1.2), (w, h_), interpolation=cv2.INTER_CUBIC) for A in (R, T, C))
    ca = np.clip((C - 45) / 55, 0, 1) * 0.30                                   # clouds: a white veil from 45 %
    ra = np.clip(np.log1p(np.maximum(R - 0.1, 0)) / math.log1p(6), 0, 1) ** 0.7 * 0.78   # precipitation from 0.1 mm / 3 h
    snow = (T < 0.5)[..., None]
    rc = np.where(snow, np.array([0.98, 0.96, 1.0]), np.array([0.2, 0.47, 0.92]))  # snow white-lilac, rain blue
    rc = np.where(snow & (ra[..., None] > 0.45), np.array([0.82, 0.78, 1.0]), rc)
    a = ra + ca * (1 - ra); col = (rc * ra[..., None] + np.array([1.0, 1.0, 1.0]) * (ca * (1 - ra))[..., None]) / np.maximum(a, 1e-6)[..., None]
    return col.astype(np.float32), a.astype(np.float32)


def compose(base, rect, col, a):
    img = base[..., :3].astype(np.float32) / 255; x, y, w, h = rect   # BGRA (cairo) → we keep BGR order: col is RGB → flip
    sub = img[y:y + h, x:x + w]; sub[:] = sub * (1 - a[..., None]) + col[..., ::-1] * a[..., None]
    return img


# ---------------------------------------------------------------- the forecast at the points
def slot_hours(D, n_days=3):
    """the 3-hour steps at local 02 / 08 / 14 / 20 from now on, for n_days (as hours after the run)"""
    now = dt.datetime.now(dt.timezone.utc); out = []; t0 = (now + dt.timedelta(hours=TZ)).replace(minute=0, second=0, microsecond=0)
    for k in range(0, 24 * n_days + 12):   # the model's steps are 00/03/…Z = 02/05/08/…, Tashkent: night 02, morning 08, day 14, evening 20
        t = t0 + dt.timedelta(hours=k)
        if t.hour % 6 != 2: continue
        h = (t - dt.timedelta(hours=TZ) - D.run).total_seconds() / 3600
        if h < 0 or h > D.ts[-1]: continue
        out.append((h, t))
        if len(out) >= 4 * n_days: break
    return out


def at_point(D, h, la, lo):
    Tf = G.at(D, D.T, D.ts, h); Rf = G.rain_at(D, h); Cf = G.at(D, D.C, D.ts, h); Kf = G.at(D, D.K, D.ts, h) if D.K is not None else None
    return float(G.point(D, Tf, la, lo)), G.wx_kind(D, Tf, Rf, Cf, Kf, la, lo), float(G.point(D, Rf, la, lo)) * 3


def layout(M, bw, bh, lift=0, top=20, bottom=20):
    """the cards of the 14 places placed so that none covers another: start at the place, push apart, a weak pull back home (once per film)"""
    A = np.array([M.xy(lo, la) for la, lo, _ in CITY], float); A[:, 1] -= lift; P = A.copy()
    for _ in range(400):
        for i in range(len(P)):
            for j in range(i + 1, len(P)):
                dx, dy = P[j] - P[i]; ox, oy = bw - abs(dx), bh - abs(dy)
                if ox > 0 and oy > 0:
                    if ox / bw < oy / bh: m = np.array([math.copysign(ox / 2 + 1, dx if dx else (j - i)), 0])
                    else: m = np.array([0, math.copysign(oy / 2 + 1, dy if dy else (j - i))])
                    P[i] -= m * 0.5; P[j] += m * 0.5
        P += (A - P) * 0.02
        x, y, w, h = M.rect; P[:, 0] = np.clip(P[:, 0], x + bw / 2 + 12, x + w - bw / 2 - 12); P[:, 1] = np.clip(P[:, 1], y + top + bh / 2, y + h - bottom - bh / 2)
    return [tuple(p) for p in P], [tuple(a) for a in np.array([M.xy(lo, la) for la, lo, _ in CITY], float)]


def leader(c, a, p, alpha=1.0):
    if math.hypot(p[0] - a[0], p[1] - a[1]) > 30:
        c.set_source_rgba(*NAVY, 0.7 * alpha); c.set_line_width(2); c.move_to(*a); c.line_to(*p); c.stroke()
    c.set_source_rgba(1, 1, 1, alpha); c.arc(a[0], a[1], 6, 0, 2 * math.pi); c.fill(); c.set_source_rgba(*NAVY, alpha); c.arc(a[0], a[1], 3.5, 0, 2 * math.pi); c.fill()


# ---------------------------------------------------------------- drawing pieces
def badge(c, x, y, t, s=1.0, a=1.0):
    """the temperature in a coloured circle"""
    r = 31 * s; c.set_source_rgba(0, 0, 0, 0.22 * a); c.arc(x + 2, y + 3, r, 0, 2 * math.pi); c.fill()
    c.set_source_rgba(*tcol(t), a); c.arc(x, y, r, 0, 2 * math.pi); c.fill(); c.set_source_rgba(1, 1, 1, a); c.set_line_width(3 * s); c.arc(x, y, r, 0, 2 * math.pi); c.stroke()
    v = f"{round(t):d}".replace('-', '−'); text(c, v, x + 1, y + 11 * s, 30 * s, WHITE, True, 'c', a)


def tag(c, x, y, s, size=17, a=1.0):
    font(c, size, True); w = c.text_extents(s)[4] + 16
    rrect(c, x - w / 2, y - size + 1, w, size + 9, 8); c.set_source_rgba(1, 1, 1, 0.88 * a); c.fill(); text(c, s, x, y + 2, size, INK, True, 'c', a)


def moon(c, x, y, s, a=1.0):
    c.save(); c.new_path(); c.set_fill_rule(cairo.FILL_RULE_EVEN_ODD); c.arc(x, y, 0.24 * s, 0, 2 * math.pi); c.new_sub_path(); c.arc(x + 0.12 * s, y - 0.08 * s, 0.2 * s, 0, 2 * math.pi)
    c.set_source_rgba(1.0, 0.9, 0.55, a); c.fill(); c.restore()


def symbol(c, kind, x, y, s, t, a=1.0, night=False):
    if a <= 0: return
    if a < 1: c.push_group()
    if night and kind == 'sun': moon(c, x, y, s * 1.3)
    elif night and kind == 'partly': moon(c, x + 0.16 * s, y - 0.14 * s, s); G.cloud(c, x - 0.06 * s, y + 0.10 * s, s * 0.78)
    else: G.icon(c, kind, x, y, s, t)
    if a < 1: c.pop_group_to_source(); c.paint_with_alpha(a)


def header(c, W, L, sub, a=1.0):
    X = TX[L]; rrect(c, 34, 30, 380 if W > 1500 else 350, 66, 14); c.set_source_rgba(*NAVY, 0.94 * a); c.fill()
    BR_.cairo_png(c, cairo, 'mark.png', 66, 63, 46, a); text(c, 'osmon', 98, 75, 34, WHITE, True, 'l', a); text(c, X['uzb'], 224, 75, 22, (0.85, 0.9, 1.0), True, 'l', a)
    BR_.cairo_png(c, cairo, 'seal.png', W - 92, 178, 110, 0.95 * a)   # 21.12.2026: the seal (top right, under the date)
    if sub: tag(c, (W - 34) - 220 if W > 1500 else W / 2, 70, sub, 24, a)


def lower_third(c, x, y, w, big, small, prog, nprog, cur):
    rrect(c, x, y, w, 96, 16); c.set_source_rgba(*NAVY, 0.95); c.fill()
    c.set_source_rgb(*ACCENT); rrect(c, x, y, 12, 96, 6); c.fill()
    text(c, big, x + 34, y + 46, 36, WHITE, True); text(c, small, x + 34, y + 80, 22, (0.78, 0.85, 0.98), False)
    if nprog:  # the steps as dots
        d = min(26, (w * 0.42) / nprog); x0 = x + w - 30 - d * (nprog - 1)
        for k in range(nprog):
            on = k <= cur; c.set_source_rgba(*(ACCENT if k == cur else (1, 1, 1)), 1.0 if on else 0.3); c.arc(x0 + k * d, y + 48, 7 if k == cur else 5, 0, 2 * math.pi); c.fill()


def legend(c, x, y, L, a=1.0):
    X = TX[L]; rrect(c, x, y, 300, 44, 12); c.set_source_rgba(1, 1, 1, 0.85 * a); c.fill()
    c.set_source_rgba(0.2, 0.47, 0.92, 0.85 * a); rrect(c, x + 14, y + 12, 30, 20, 5); c.fill(); text(c, X['rain'], x + 52, y + 29, 19, INK, True, 'l', a)
    c.set_source_rgba(0.82, 0.78, 1.0, a); rrect(c, x + 150, y + 12, 30, 20, 5); c.fill(); c.set_source_rgba(0.5, 0.45, 0.8, a); c.set_line_width(1); rrect(c, x + 150, y + 12, 30, 20, 5); c.stroke()
    text(c, X['snow'], x + 188, y + 29, 19, INK, True, 'l', a)


def when(L, t, slot=None):
    X = TX[L]; s = f"{X['days'][t.weekday()]}, {t.day} {X['mon'][t.month - 1]}"
    return s if slot is None else s


# ---------------------------------------------------------------- the formats
class Film:
    def __init__(s, D, L, fmt):
        s.D, s.L, s.fmt = D, L, fmt; s.X = TX[L]
        s.W, s.H = (1080, 1920) if fmt == 'vert' else (1920, 1080)
        if fmt == 'chart': rect = (0, 0, 1240, 700)
        elif fmt == 'vert': rect = (0, 250, 1080, 780)
        else: rect = (0, 0, 1920, 1080)
        span = (56.0, 73.4, 37.0, 45.7) if fmt != 'chart' else (56.0, 73.4, 37.2, 45.6)
        s.M = Map(s.W, s.H, rect, span=span); s.M.g = D.g; s.mx, s.my = s.M.remap(4 if fmt != 'vert' else 3)
        s.slots = slot_hours(D, 3); s.cache = {}
        s.pos, s.anc = {'tv': layout(s.M, 150, 118, 10, 150, 150), 'days': layout(s.M, 160, 128, 10, 120, 180), 'vert': layout(s.M, 104, 64, 0, 10, 10), 'chart': layout(s.M, 96, 58, 0, 170, 10)}[fmt]
        if fmt == 'tv': s.seg = 3.6; s.t_in = 2.6; s.T = s.t_in + len(s.slots) * s.seg + 5.0
        elif fmt == 'vert': s.seg = 2.8; s.t_in = 2.0; s.T = s.t_in + len(s.slots) * s.seg + 4.0
        elif fmt == 'chart':
            s.h0 = s.slots[0][0] - 3; s.hours = 72; s.t_in = 2.0; s.rate = 0.5; s.T = s.t_in + s.hours * s.rate + 3.0   # 0.5 s per hour
            s.series = s._series(41.31, 69.28)
        else:
            now = dt.datetime.now(dt.timezone.utc) + dt.timedelta(hours=TZ); days = [(now + dt.timedelta(days=k)).date() for k in range(8)]
            s.daily = {k: G.daily(D, la, lo, days) for k, (la, lo, _) in enumerate(CITY)}; s.ndays = min(7, min(len(v) for v in s.daily.values()))
            s.seg = 3.4; s.t_in = 2.0; s.T = s.t_in + s.ndays * s.seg + 1.5

    def points(s, h):
        k = round(h, 3)
        if k not in s.cache: s.cache[k] = [at_point(s.D, h, la, lo) for la, lo, _ in CITY]
        return s.cache[k]

    def _series(s, la, lo):
        hs = np.arange(s.h0, s.h0 + s.hours + 0.01, 3.0)
        return hs, [at_point(s.D, h, la, lo) for h in hs]

    def frame(s, t):
        return getattr(s, 'f_' + s.fmt)(t)

    # the map with the moving rain and snow at hour h
    def mapimg(s, h):
        col, a = overlay(s.D, s.M, h, s.mx, s.my); img = compose(s.M.base, s.M.rect, col, a)
        return (np.clip(img, 0, 1) * 255).astype(np.uint8)

    def surface(s, img):
        bgra = np.dstack([img, np.full(img.shape[:2], 255, np.uint8)]).copy(); surf = cairo.ImageSurface.create_for_data(memoryview(bgra.reshape(-1)), cairo.FORMAT_ARGB32, s.W, s.H)
        return bgra, surf, cairo.Context(surf)

    def slot_at(s, t):
        k = int((t - s.t_in) // s.seg); k = min(max(k, 0), len(s.slots) - 1); return k, (t - s.t_in) - k * s.seg

    def hour_at(s, t):  # the rain moves through the slot's 6 hours while the slot is shown, so it is never still
        k, u = s.slot_at(t); h, _ = s.slots[k]; return h - 3 + 6 * min(1, max(0, u / s.seg))

    def f_tv(s, t):
        intro = t < s.t_in; h = s.slots[0][0] if intro else s.hour_at(t)
        img = s.mapimg(h); bgra, surf, c = s.surface(img); X = s.X
        if intro:  # the title card over the map
            a = ease(t / 0.6) * (1 - ease((t - s.t_in + 0.5) / 0.5)); c.set_source_rgba(*NAVY, 0.55 * a); c.paint()
            text(c, X['title'], s.W / 2, s.H / 2 - 10, 78, WHITE, True, 'c', a); text(c, f"{X['uzb']} · {X['d3']}", s.W / 2, s.H / 2 + 60, 38, (0.85, 0.9, 1.0), True, 'c', a)
        elif t < s.T - 5.0:
            k, u = s.slot_at(t); hk, tk = s.slots[k]; P = s.points(hk); P0 = s.points(s.slots[k - 1][0]) if k else P
            night = tk.hour < 6 or tk.hour >= 18; night0 = (s.slots[k - 1][1].hour < 6 or s.slots[k - 1][1].hour >= 18) if k else night
            for j in range(len(CITY)): leader(c, s.anc[j], s.pos[j])
            for j, ((la, lo, names), (tt, kind, r3)) in enumerate(zip(CITY, P)):
                x, y = s.pos[j]; d = (j % 5) * 0.04; ap = ease((u - d) / 0.45); sc = pop((u - d) / 0.5)
                rrect(c, x - 76, y - 48, 152, 82, 20); c.set_source_rgba(1, 1, 1, 0.55); c.fill()
                if k and u < 0.5 + d:  # the old symbol leaves as the new one arrives
                    symbol(c, P0[j][1], x - 42, y - 8, 64 * (1 - 0.3 * ease((u - d) / 0.4)), t, 1 - ease((u - d) / 0.4), night0)
                symbol(c, kind, x - 42, y - 8, 64 * max(0.2, sc), t, ap, night)
                tv = P0[j][0] + (tt - P0[j][0]) * ease((u - d) / 0.6) if k else tt
                badge(c, x + 34, y - 6, tv, 0.92, 1.0); tag(c, x, y + 52, names[LANGI[s.L]].replace(' viloyati', '').replace(' обл.', ''), 15)
            header(c, s.W, s.L, None); legend(c, 40, 118, s.L)
            sl = s.X['slot'][[2, 8, 14, 20].index(tk.hour)] if tk.hour in (2, 8, 14, 20) else f'{tk.hour:02d}:00'
            lower_third(c, 40, s.H - 136, 860, f"{sl} · {tk.hour:02d}:00", when(s.L, tk), None, len(s.slots), k)
            text(c, X['src'], s.W - 40, s.H - 30, 18, WHITE, False, 'r', 0.9)
        else:
            s.summary(c, t - (s.T - 5.0))
        surf.flush(); return bgra[..., :3]

    def summary(c_s, c, u):
        """the last 5 s: the next three days for the 14 regions in one table"""
        s = c_s; a = ease(u / 0.5); c.set_source_rgba(0.97, 0.97, 0.99, 0.94 * a); c.paint()
        now = dt.datetime.now(dt.timezone.utc) + dt.timedelta(hours=TZ); days = [(now + dt.timedelta(days=k)).date() for k in range(3)]
        text(c, s.X['next'] + ' · ' + s.X['uzb'], 60, 84, 44, NAVY, True, 'l', a)
        for i, d in enumerate(days): text(c, f"{s.X['dshort'][d.weekday()]} {d.day}", 820 + i * 360, 84, 30, MUTED, True, 'c', a)
        rows = [(names[LANGI[s.L]], G.daily(s.D, la, lo, days)) for la, lo, names in CITY]
        for j, (nm, dd) in enumerate(rows):
            y = 130 + j * 66; aj = ease((u - 0.2 - j * 0.04) / 0.4) * a
            if j % 2 == 0: c.set_source_rgba(0.07, 0.16, 0.33, 0.05 * aj); c.rectangle(40, y - 6, s.W - 80, 62); c.fill()
            text(c, nm, 60, y + 36, 26, INK, True, 'l', aj)
            for i, row in enumerate(dd[:3]):
                _, tx, tn, ic, p, _w = row; x = 820 + i * 360; symbol(c, ic, x - 110, y + 26, 50, u, aj)
                text(c, f"{round(tx):+d}°".replace('+0', '0').replace('-', '−'), x + 10, y + 38, 30, tcol(tx), True, 'c', aj)
                text(c, f"{round(tn):+d}°".replace('+0', '0').replace('-', '−'), x + 100, y + 38, 26, MUTED, True, 'c', aj)

    def f_vert(s, t):
        intro = t < s.t_in; h = s.slots[0][0] if intro else s.hour_at(t)
        img = np.full((s.H, s.W, 3), 246, np.uint8); m = s.mapimg(h); img[:] = m; bgra, surf, c = s.surface(img); X = s.X
        c.set_source_rgb(0.96, 0.97, 0.99); c.rectangle(0, 0, s.W, 250); c.fill(); c.rectangle(0, 1030, s.W, s.H - 1030); c.fill()
        k, u = s.slot_at(t); hk, tk = s.slots[0 if intro else k]; P = s.points(hk)
        text(c, X['title'], 54, 120, 62, NAVY, True); sl = X['slot'][[2, 8, 14, 20].index(tk.hour)] if tk.hour in (2, 8, 14, 20) else ''
        text(c, f"{sl} · {when(s.L, tk)}", 54, 190, 38, ACCENT, True)
        night = tk.hour < 6 or tk.hour >= 18
        for j in range(len(CITY)): leader(c, s.anc[j], s.pos[j])
        for j, ((la, lo, names), (tt, kind, r3)) in enumerate(zip(CITY, P)):
            x, y = s.pos[j]; ap = 1.0 if intro else ease((u - 0.03 * j) / 0.4)
            symbol(c, kind, x - 26, y - 4, 46, t, ap, night); badge(c, x + 24, y - 4, tt, 0.7)
        for j, ((la, lo, names), (tt, kind, r3)) in enumerate(zip(CITY, P)):  # the list: 2 columns × 7
            col, row = j % 2, j // 2; x = 40 + col * 510; y = 1060 + row * 118; aj = 1.0 if intro else ease((u - 0.05 * row) / 0.4)
            rrect(c, x, y, 490, 104, 18); c.set_source_rgba(1, 1, 1, aj); c.fill()
            symbol(c, kind, x + 58, y + 52, 64, t, aj, night); text(c, names[LANGI[s.L]].replace(' viloyati', '').replace(' обл.', ''), x + 110, y + 62, 28, INK, True, 'l', aj)
            text(c, f"{round(tt):+d}°".replace('+0', '0').replace('-', '−'), x + 470, y + 66, 40, tcol(tt), True, 'r', aj)
        for q in range(len(s.slots)):  # the steps
            c.set_source_rgba(*(ACCENT if q == k else NAVY), 1 if q <= k else 0.25); c.arc(s.W / 2 - (len(s.slots) - 1) * 14 + q * 28, 1880, 8 if q == k else 6, 0, 2 * math.pi); c.fill()
        text(c, X['src'], s.W - 40, 236, 20, MUTED, False, 'r')
        surf.flush(); return bgra[..., :3]

    def f_chart(s, t):
        h = s.h0 + max(0, min(s.hours, (t - s.t_in) / s.rate)); img = np.full((s.H, s.W, 3), 246, np.uint8); img[:700] = s.mapimg(h)[:700]
        bgra, surf, c = s.surface(img); X = s.X; P = s.points(round(h / 3) * 3 if True else h)
        lt = s.D.run + dt.timedelta(hours=h + TZ); night = lt.hour < 6 or lt.hour >= 18
        for j in range(len(CITY)): leader(c, s.anc[j], s.pos[j])
        for j, ((la, lo, names), (tt, kind, r3)) in enumerate(zip(CITY, P)):
            x, y = s.pos[j]; symbol(c, kind, x - 22, y - 2, 44, t, 1.0, night); badge(c, x + 24, y - 2, tt, 0.66)
        header(c, s.W, s.L, None); legend(c, 40, 118, s.L)
        px = 1240; c.set_source_rgb(*NAVY); c.rectangle(px, 0, s.W - px, 700); c.fill()   # the «now» panel: Tashkent
        tv_, kd, r3_ = s.points(round(h / 3) * 3)[0]
        text(c, f"{X['days'][lt.weekday()]}", px + 60, 110, 40, WHITE, True); text(c, f"{lt.day} {X['mon'][lt.month - 1]} · {lt.hour:02d}:00", px + 60, 160, 34, (0.78, 0.85, 0.98), True)
        text(c, X['tash'], px + 60, 270, 34, ACCENT, True); symbol(c, kd, px + 170, 420, 180, t, 1.0, night)
        text(c, f"{round(tv_):+d}°".replace('-', '−').replace('+0', '0'), px + 500, 470, 120, WHITE, True, 'c')
        text(c, (f"{X['snow'] if tv_ < 0.5 else X['rain']}: {r3_:.1f} мм" if s.L == 'ru' else f"{X['snow'] if tv_ < 0.5 else X['rain']}: {r3_:.1f} mm") if r3_ >= 0.1 else '', px + 60, 620, 30, (0.78, 0.85, 0.98), True)
        # the chart: Tashkent
        x0, x1, y0, y1 = 150, s.W - 60, 760, 1040; c.set_source_rgb(1, 1, 1); c.rectangle(0, 700, s.W, 380); c.fill()
        hs, ser = s.series; T = np.array([p[0] for p in ser]); R = np.array([p[2] for p in ser]); tlo, thi = math.floor(T.min() / 2) * 2 - 2, math.ceil(T.max() / 2) * 2 + 2
        X_ = lambda hh: x0 + (hh - s.h0) / s.hours * (x1 - x0); Y_ = lambda v: y1 - 40 - (v - tlo) / max(1, thi - tlo) * (y1 - y0 - 80)
        for k in range(len(hs)):  # the nights shaded
            lh = (s.D.run + dt.timedelta(hours=float(hs[k]) + TZ)).hour
            if lh < 6 or lh >= 21: c.set_source_rgba(0.07, 0.16, 0.33, 0.06); c.rectangle(X_(hs[k]) - (x1 - x0) / len(hs) / 2, y0, (x1 - x0) / len(hs), y1 - y0); c.fill()
        text(c, X['tash'], 40, 742 + 8, 30, NAVY, True); text(c, X['temp'] + ' · ' + X['prec'], 260, 750, 20, MUTED, False)
        for v in range(int(tlo), int(thi) + 1, 4 if thi - tlo > 14 else 2):
            c.set_source_rgba(0, 0, 0, 0.08); c.rectangle(x0, Y_(v), x1 - x0, 1); c.fill(); text(c, f"{v}°".replace('-', '−'), x0 - 14, Y_(v) + 7, 18, MUTED, False, 'r')
        bw = (x1 - x0) / len(hs) * 0.6
        for hh, r in zip(hs, R):
            if r >= 0.1: bh = min(1, math.log1p(r) / math.log1p(10)) * 120; c.set_source_rgba(0.2, 0.47, 0.92, 0.75); rrect(c, X_(hh) - bw / 2, y1 - 30 - bh, bw, bh, 4); c.fill()
        c.set_line_width(5); c.set_line_cap(cairo.LINE_CAP_ROUND); c.set_line_join(cairo.LINE_JOIN_ROUND)
        for k in range(len(hs) - 1):
            g = cairo.LinearGradient(X_(hs[k]), 0, X_(hs[k + 1]), 0); g.add_color_stop_rgb(0, *tcol(T[k])); g.add_color_stop_rgb(1, *tcol(T[k + 1]))
            c.set_source(g); c.move_to(X_(hs[k]), Y_(T[k])); c.line_to(X_(hs[k + 1]), Y_(T[k + 1])); c.stroke()
        for k in range(0, len(hs), 2):
            lh_ = (s.D.run + dt.timedelta(hours=float(hs[k]) + TZ)).hour; symbol(c, ser[k][1], X_(hs[k]), y0 + 30, 40, t, 1.0, lh_ < 6 or lh_ >= 18)
        for k in range(len(hs)):
            lt_ = s.D.run + dt.timedelta(hours=float(hs[k]) + TZ)
            if lt_.hour in (2, 14): text(c, f"{X['dshort'][lt_.weekday()]} {lt_.hour:02d}", X_(hs[k]), y1 + 30, 17, MUTED, True, 'c')
        cx = X_(h); c.set_source_rgba(*ACCENT, 0.9); c.set_line_width(3); c.move_to(cx, y0 - 6); c.line_to(cx, y1 - 20); c.stroke()
        tv = float(np.interp(h, hs, T)); c.arc(cx, Y_(tv), 10, 0, 2 * math.pi); c.set_source_rgb(1, 1, 1); c.fill_preserve(); c.set_source_rgb(*ACCENT); c.set_line_width(4); c.stroke()
        rrect(c, cx - 40, Y_(tv) - 58, 80, 38, 10); c.set_source_rgb(*tcol(tv)); c.fill(); text(c, f"{round(tv):+d}°".replace('-', '−').replace('+0', '0'), cx, Y_(tv) - 30, 24, WHITE, True, 'c')
        if t < s.t_in:
            a = 1 - ease((t - s.t_in + 0.6) / 0.6); c.set_source_rgba(*NAVY, 0.6 * a); c.paint(); text(c, X['title'], s.W / 2, s.H / 2 - 10, 72, WHITE, True, 'c', a)
            text(c, f"{X['uzb']} · {X['tash']} · 72 h", s.W / 2, s.H / 2 + 56, 34, (0.85, 0.9, 1.0), True, 'c', a)
        surf.flush(); return bgra[..., :3]

    def f_days(s, t):
        k = int(max(0, t - s.t_in) // s.seg); k = min(k, s.ndays - 1); u = max(0, t - s.t_in) - k * s.seg
        d0 = s.daily[0][k][0]; noon = (dt.datetime(d0.year, d0.month, d0.day, 12) - dt.timedelta(hours=TZ)).replace(tzinfo=dt.timezone.utc)
        h = min(s.D.ts[-1], max(0, (noon - s.D.run).total_seconds() / 3600 - 6 + 12 * min(1, u / s.seg)))
        bgra, surf, c = s.surface(s.mapimg(h)); X = s.X
        for j in range(len(CITY)): leader(c, s.anc[j], s.pos[j])
        for j, (la, lo, names) in enumerate(CITY):
            d, tx, tn, ic, p, _w = s.daily[j][k]; x, y = s.pos[j]; ap = ease((u - 0.03 * j) / 0.4)
            rrect(c, x - 80, y - 52, 160, 100, 20); c.set_source_rgba(1, 1, 1, 0.55 * ap); c.fill()
            symbol(c, ic, x - 44, y - 8, 64 * max(0.2, pop((u - 0.03 * j) / 0.5)), t, ap); badge(c, x + 28, y - 16, tx, 0.86, ap)
            rrect(c, x + 6, y + 18, 46, 30, 9); c.set_source_rgba(1, 1, 1, 0.9 * ap); c.fill(); text(c, f"{round(tn):d}°".replace('-', '−'), x + 29, y + 41, 20, (0.18, 0.36, 0.78), True, 'c', ap)
            tag(c, x, y + 66, names[LANGI[s.L]].replace(' viloyati', '').replace(' обл.', ''), 15, ap)
        header(c, s.W, s.L, None); legend(c, 40, 118, s.L)
        bw = 200; x0 = s.W / 2 - bw * s.ndays / 2; y0 = s.H - 150  # the strip of days
        rrect(c, x0 - 14, y0 - 12, bw * s.ndays + 28, 132, 18); c.set_source_rgba(*NAVY, 0.94); c.fill()
        for i in range(s.ndays):
            d, tx, tn, ic, p, _w = s.daily[0][i]; x = x0 + i * bw
            if i == k: rrect(c, x + 4, y0 - 4, bw - 8, 116, 14); c.set_source_rgb(*ACCENT); c.fill()
            text(c, f"{X['dshort'][d.weekday()]} {d.day}", x + bw / 2, y0 + 30, 24, WHITE, True, 'c'); symbol(c, ic, x + 52, y0 + 70, 44, t)
            text(c, f"{round(tx):d}°".replace('-', '−'), x + 130, y0 + 80, 28, WHITE, True, 'c'); text(c, f"{round(tn):d}°".replace('-', '−'), x + 172, y0 + 80, 20, (0.78, 0.85, 0.98), True, 'c')
        text(c, X['tash'] + ' ↓', x0, y0 - 24, 20, WHITE, True); dd = s.daily[0][k][0]
        rrect(c, s.W - 560, 30, 526, 66, 14); c.set_source_rgba(*NAVY, 0.94); c.fill(); text(c, f"{X['days'][dd.weekday()]}, {dd.day} {X['mon'][dd.month - 1]}", s.W - 297, 75, 30, WHITE, True, 'c')
        if t < s.t_in:
            a = 1 - ease((t - s.t_in + 0.6) / 0.6); c.set_source_rgba(*NAVY, 0.6 * a); c.paint(); text(c, X['title'], s.W / 2, s.H / 2 - 10, 72, WHITE, True, 'c', a)
            text(c, f"{X['uzb']} · {X['d7']}", s.W / 2, s.H / 2 + 56, 34, (0.85, 0.9, 1.0), True, 'c', a)
        surf.flush(); return bgra[..., :3]


# ---------------------------------------------------------------- the video
def render(F, path, t0=0.0, t1=None):
    t1 = F.T if t1 is None else t1; n = int(round((t1 - t0) * FPS))
    p = subprocess.Popen(['ffmpeg', '-loglevel', 'error', '-y', '-f', 'rawvideo', '-pix_fmt', 'bgr24', '-s', f'{F.W}x{F.H}', '-r', str(FPS), '-i', '-',
                          '-c:v', 'libx264', '-preset', 'veryfast', '-crf', '21', '-pix_fmt', 'yuv420p', '-movflags', '+faststart', str(path)], stdin=subprocess.PIPE)
    for i in range(n): p.stdin.write(np.ascontiguousarray(F.frame(t0 + i / FPS)).tobytes())
    p.stdin.close(); p.wait()


_JOB = {}


def _seg(a):
    F = _JOB['F']; render(F, a[2], a[0], a[1]); return a[2]


def main():
    ap = argparse.ArgumentParser(); ap.add_argument('out'); ap.add_argument('npz', nargs='*'); ap.add_argument('--fixture', action='store_true')
    ap.add_argument('--formats', default='tv,chart,days,vert'); ap.add_argument('--langs', default='ru,uz'); ap.add_argument('--stills', default=''); ap.add_argument('--procs', type=int, default=2)
    a = ap.parse_args(); out = pathlib.Path(a.out); out.mkdir(parents=True, exist_ok=True)
    D = G.fixture() if a.fixture else G.load(a.npz[0], a.npz[1])
    if getattr(D, 'K', None) is None: D.K = None
    G.warm_flows(D)
    import multiprocessing as mp
    for fmt in a.formats.split(','):
        for L in a.langs.split(','):
            F = Film(D, L, fmt); print(fmt, L, f'{F.T:.1f} s', flush=True)
            if a.stills:
                for sec in a.stills.split(','):
                    tt = min(F.T - 0.05, float(sec) if float(sec) >= 0 else F.T + float(sec)); cv2.imwrite(str(out / f'still_{fmt}_{L}_{sec}.jpg'), F.frame(tt), [cv2.IMWRITE_JPEG_QUALITY, 88])
                continue
            k = max(1, a.procs); bounds = [(F.T * j / k, F.T * (j + 1) / k, str(out / f'_seg_{fmt}_{L}_{j}.mp4')) for j in range(k)]
            _JOB['F'] = F
            with mp.get_context('fork').Pool(k) as pool: parts = pool.map(_seg, bounds)
            lst = out / f'_l_{fmt}_{L}.txt'; lst.write_text(''.join(f"file '{pathlib.Path(p).name}'\n" for p in parts)); dst = out / f'tv_{fmt}_{L}.mp4'
            import music
            wav = out / f'_m_{fmt}_{L}.wav'; music.make(str(wav), F.T + 1)
            cmd = ['ffmpeg', '-loglevel', 'error', '-y', '-f', 'concat', '-safe', '0', '-i', str(lst)] + (['-i', str(wav), '-map', '0:v', '-map', '1:a', '-c:a', 'aac', '-b:a', '96k', '-shortest'] if wav.exists() else []) + ['-c:v', 'copy', '-movflags', '+faststart', str(dst)]
            subprocess.run(cmd, check=True)
            for p_ in parts: os.remove(p_)
            lst.unlink(); wav.unlink(missing_ok=True); print('done', dst.name, dst.stat().st_size, flush=True)


if __name__ == '__main__':
    main()
