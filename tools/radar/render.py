"""Osmon Weather Radar · the precipitation and cloud videos (the owner's brief, 23.12.2026).

  python3 tools/radar/render.py fields.npz OUTDIR [--layers precip,cloud] [--periods 72h,7d,14d] [--langs uz,ru] [--terr uz]
  → OUTDIR/<terr>/<layer>_<period>_<L>.mp4   1920×1080, 30 fps, H.264, and OUTDIR/<terr>/check/*.png (frames to look at)

Rules kept here:
  · stepped classes only: matplotlib contourf + ListedColormap + BoundaryNorm on FIXED levels; the legend is drawn from the SAME hex list;
    no per-frame normalisation, no transparency of the classes, no blur of class borders, no blending between frames (each model step is
    held, then cut to the next one); only the time marker moves smoothly.
  · real ECMWF steps only: 72 h → 3-hour totals, 7 and 14 days → 6-hour totals (tp(t) − tp(t − Δ) inside one run); cloud = total cloud cover
    at the step's time. Missing values stay missing (not drawn), never 0.
  · precipitation type from the model's ptype (WMO 4.201), drawn as hatching over the colour (the colour scale is not changed); not from 2 m
    temperature. Thunderstorms: the open-data IFS has no thunderstorm field, so none is drawn.
  · the map, its layers and the legend never move; geography is drawn once per video set and reused.
"""
import argparse, datetime as dt, math, os, pathlib, subprocess, sys
from concurrent.futures import ProcessPoolExecutor
import numpy as np

HERE = pathlib.Path(__file__).resolve().parent; ROOT = HERE.parents[1]
sys.path[:0] = [str(ROOT / 'tools' / 'osmon'), str(ROOT / 'tools' / 'geo')]
W, H, FPS = 1920, 1080, 30

# ── the classes: ONE source of colours for the map and the legend ────────────────────────────────────────────────────────────────────
HEX = ['#A8DDF8', '#6FBCEB', '#399BDD', '#1975AC', '#0E4C92', '#F4CB43', '#F08A35', '#CF383D']    # rain: blues, then yellow → red
SHEX = ['#EADCF7', '#D3B6EE', '#B98FE2', '#9C66D2', '#7E44BC', '#62289F', '#4A1880', '#330C5E']   # snow: purples (the same classes)
LEV = {3: [0.1, 0.5, 1, 2, 5, 10, 20, 30], 6: [0.2, 1, 2, 4, 10, 20, 40, 60]}          # lower bounds (included); the last class open
def _tpal():
    """the Osmon temperature palette (the owner's brief, 24.12.2026): 2 °C classes inside ten fixed ranges — dark purple −40…−30, purple −30…−20,
    blue −20…−10, light blue −10…0, light yellow 0…10, yellow 10…20, orange 20…30, red 30…40, burgundy 40…50, dark burgundy above 50.
    The same value always gets the same colour; only the shown part of the legend adapts to the map."""
    R = [(-40, '#24093F', '#3F1870'), (-30, '#4E2185', '#7350B0'), (-20, '#2A47B0', '#3D7ED0'), (-10, '#4E9FDE', '#BFE4F2'),
         (0, '#FFF7CF', '#FCE79C'), (10, '#FADB6E', '#F4BF3D'), (20, '#F2A33B', '#EB772B'), (30, '#E0522C', '#C42B2C'),
         (40, '#A31F36', '#7D1630')]
    def mix(a, b, q): return '#%02X%02X%02X' % tuple(round(int(a[i:i + 2], 16) * (1 - q) + int(b[i:i + 2], 16) * q) for i in (1, 3, 5))
    cols = ['#1A0630']
    for lo, ca, cb in R:
        for i in range(5): cols.append(mix(ca, cb, i / 4))
    cols.append('#4E0C20')
    lev = [-100] + list(range(-40, 52, 2)) + [TOP]
    return lev, cols
CHEX = ['#E1E8F0', '#B9C9D9', '#92A8BF', '#6D88A5', '#435E7A']
CLEV = [10, 25, 50, 75, 90]                                                            # 0–10 % transparent; 90–100 % the last class
TOP = 1e6                                                                              # the upper edge of the open last class
LAND, SEA, BORDER = '#F8FAFC', '#DDEAF3', '#698091'
TLEV, THEX = None, None
TRANGE = (-20, 20)
PTYPE = {'frz': (3, 12)}                                                               # freezing rain from ptype; snow / rain from sf / tp
HATCH = {'snow': '..', 'mix': '//', 'frz': 'xx', 'tstm': '+'}
TX0, TX1, CH_Y0, CH_Y1 = 56, W - 56, 908, 984                                         # the live chart (px)
TLEV, THEX = _tpal()
PER = {'72h': dict(dt=3, n=24, hold=1.0), '7d': dict(dt=6, n=28, hold=1.1), '14d': dict(dt=6, n=56, hold=0.8)}

WD = {'uz': ['Dushanba', 'Seshanba', 'Chorshanba', 'Payshanba', 'Juma', 'Shanba', 'Yakshanba'],
      'ru': ['Понедельник', 'Вторник', 'Среда', 'Четверг', 'Пятница', 'Суббота', 'Воскресенье']}
MON = {'uz': ['yanvar', 'fevral', 'mart', 'aprel', 'may', 'iyun', 'iyul', 'avgust', 'sentabr', 'oktabr', 'noyabr', 'dekabr'],
       'ru': ['января', 'февраля', 'марта', 'апреля', 'мая', 'июня', 'июля', 'августа', 'сентября', 'октября', 'ноября', 'декабря']}
T = {'uz': dict(terr={'uz': 'O‘zbekiston'}, precip='Yog‘in', cloud='Umumiy bulutlilik', per={'72h': '72 soatlik prognoz', '7d': '7 kunlik prognoz', '14d': '14 kunlik prognoz'},
                radar='Modelning radarga o‘xshash animatsiyasi — haqiqiy radar kuzatuvi emas', model='Model prognozi',
                unit_p=lambda h: f'mm / {h} soat', unit_c='%', tot=lambda h: f'{h} soatlik yog‘in miqdori', cc='bulutlilik, %',
                kinds={'mix': 'qor aralash yomg‘ir', 'frz': 'muzli yomg‘ir', 'tstm': 'momaqaldiroq'}, rainL='Yomg‘ir', snowL='Qor', cloudL='Bulut', temp='Havo harorati', tt='2 m balandlikda havo harorati, °C', chart_t='O‘zbekiston bo‘yicha o‘rtacha harorat, °C',
                tstmL='momaqaldiroq (konvektiv yog‘in, model bahosi)',
                snowNote='Qor va yomg‘ir ulushi — modelning qor yog‘ishi (sf) bo‘yicha', chart_p='O‘zbekiston bo‘yicha o‘rtacha yog‘in, mm (ko‘k — yomg‘ir, binafsha — qor)', chart_c='O‘zbekiston bo‘yicha o‘rtacha bulutlilik, %',
                unc='Noaniqlik yuqoriroq', unc_note='Birinchi haftadan keyin noaniqlik oshadi',
                src=lambda res, run: f"Manba: ECMWF IFS {res} · hisob {run.day}-{MON['uz'][run.month - 1]} {run:%H} UTC",
                note='Sonli model prognozi, O‘zgidrometning rasmiy prognozi emas', at='holat'),
     'ru': dict(terr={'uz': 'Узбекистан'}, precip='Осадки', cloud='Общая облачность', per={'72h': 'Прогноз на 72 часа', '7d': 'Прогноз на 7 дней', '14d': 'Прогноз на 14 дней'},
                radar='Модельная радароподобная анимация — не наблюдения реального радара', model='Модельный прогноз',
                unit_p=lambda h: f'мм / {h} ч', unit_c='%', tot=lambda h: f'количество осадков за {h} ч', cc='облачность, %',
                kinds={'mix': 'снег с дождём', 'frz': 'ледяной дождь', 'tstm': 'гроза'}, rainL='Дождь', snowL='Снег', cloudL='Облака', temp='Температура воздуха', tt='температура воздуха на высоте 2 м, °C', chart_t='Средняя температура по Узбекистану, °C',
                tstmL='гроза (конвективные осадки, оценка модели)',
                snowNote='Доля снега и дождя — по снегопаду модели (sf)', chart_p='Средние осадки по Узбекистану, мм (синий — дождь, фиолетовый — снег)', chart_c='Средняя облачность по Узбекистану, %',
                unc='Повышенная неопределённость', unc_note='После первой недели неопределённость прогноза повышается',
                src=lambda res, run: f"Источник: ECMWF IFS {res} · прогон {run.day} {MON['ru'][run.month - 1]} {run:%H} UTC",
                note='Численный модельный прогноз, не официальный прогноз Узгидромета', at='на')}


def num(x): s = f'{x:g}'.replace('.', ','); return s


def dname(d, L): return f"{d.day}-{MON['uz'][d.month - 1]}" if L == 'uz' else f"{d.day} {MON['ru'][d.month - 1]}"


# ── the map frame: Lambert conformal, Uzbekistan in the middle band between the header and the footer ────────────────────────────────
class Map:
    def __init__(self):
        from pyproj import Transformer
        self.tr = Transformer.from_crs('EPSG:4326', '+proj=lcc +lat_1=37 +lat_2=45 +lat_0=41 +lon_0=64 +datum=WGS84 +units=m', always_xy=True)
        import json
        st = np.concatenate([np.asarray(l) for l in json.load(open(ROOT / 'tools' / 'geo' / 'osmon_borders.json'))['lines']['state']])
        xs, ys = self.p(st[:, 0], st[:, 1])                                       # the whole state border fits the band
        top, bot = 158, 776                                                       # the band left between the panels (px)
        self.s = max((ys.max() - ys.min()) / (bot - top), (xs.max() - xs.min()) / (W - 260))
        cx = (xs.max() + xs.min()) / 2; self.X0 = cx - W / 2 * self.s; self.Y1 = ys.max() + top * self.s
        self.ext = (self.X0, self.X0 + W * self.s, self.Y1 - H * self.s, self.Y1)

    def p(self, lon, lat): return self.tr.transform(lon, lat)

    def px(self, lon, lat):
        x, y = self.p(lon, lat); return (np.asarray(x) - self.X0) / self.s, (self.Y1 - np.asarray(y)) / self.s


def fig_ax(M, transparent):
    import matplotlib; matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    f = plt.figure(figsize=(W / 100, H / 100), dpi=100); ax = f.add_axes([0, 0, 1, 1]); ax.set_axis_off()
    ax.set_xlim(M.ext[0], M.ext[1]); ax.set_ylim(M.ext[2], M.ext[3])
    if transparent: f.patch.set_alpha(0); ax.patch.set_alpha(0)
    return f, ax


def grab(f):
    import matplotlib.pyplot as plt
    f.canvas.draw(); a = np.asarray(f.canvas.buffer_rgba()).copy(); plt.close(f); return a


def base_layer(M):
    """the land, the seas and big lakes (from the cached layers), drawn once"""
    import json
    from matplotlib.patches import PathPatch
    from matplotlib.path import Path as MP
    f, ax = fig_ax(M, False); f.patch.set_facecolor(LAND); ax.patch.set_facecolor(LAND)
    for g in json.load(open(HERE / 'layers_uz.json'))['water']:
        polys = g['coordinates'] if g['type'] == 'MultiPolygon' else [g['coordinates']]
        for poly in polys:
            verts, codes = [], []
            for ring in poly:
                r = np.asarray(ring); x, y = M.p(r[:, 0], r[:, 1]); verts += list(zip(x, y)); codes += [MP.MOVETO] + [MP.LINETO] * (len(r) - 2) + [MP.CLOSEPOLY]
            ax.add_patch(PathPatch(MP(verts, codes), facecolor=SEA, edgecolor='#C6D8E6', lw=0.6, zorder=1))
    return grab(f)[..., :3]


def overlay_layer(M, L):
    """the borders (one Osmon set) and the cities with a white halo, drawn once per language"""
    import json
    import matplotlib.patheffects as pe
    f, ax = fig_ax(M, True); B = json.load(open(ROOT / 'tools' / 'geo' / 'osmon_borders.json')); pt = 0.72
    def lines(seq, **kw):
        for l in seq:
            a = np.asarray(l); x, y = M.p(a[:, 0], a[:, 1]); ax.plot(x, y, solid_capstyle='round', solid_joinstyle='round', **kw)
    # visible on every colour (the owner, 24.12.2026): a dark line on a light halo; the state border doubled, white under navy
    lines(B['lines']['neighbours'], color='white', lw=3.0 * pt, alpha=0.7, zorder=3); lines(B['lines']['neighbours'], color='#1B2A3A', lw=1.3 * pt, zorder=3.05)
    lines(B['lines']['adm1'], color='white', lw=2.6 * pt, alpha=0.75, zorder=3.1); lines(B['lines']['adm1'], color='#2B3B4D', lw=1.1 * pt, zorder=3.15)
    lines(B['lines']['state'], color='white', lw=5.5 * pt, zorder=3.2); lines(B['lines']['state'], color='#0B1A2C', lw=2.6 * pt, zorder=3.3)
    halo = [pe.withStroke(linewidth=3.2, foreground='white')]
    P = json.load(open(ROOT / 'tools' / 'geo' / 'osmon_places.json'))['places']
    FIXN = {'Tashkent': 'Toshkent'}                                               # the Uzbek spelling; «Amir Timur» is a wrong region centre in the source
    C = [(FIXN.get(p['name'][L], p['name'][L]), p['lon'], p['lat'], p['kind'] == 'capital') for p in P
         if p['kind'] in ('capital', 'region_centre') and p['name']['uz'] != 'Amir Timur']
    C += [(c[L], c['lon'], c['lat'], c['cap']) for c in json.load(open(HERE / 'layers_uz.json'))['cities'] if c['uz'] not in ('O‘sh', 'Xo‘jand', 'Turkiston', 'Chimkent')]
    # every label tries 8 places around its dot (right, left, above, below, the diagonals) and takes the first that overlaps no other label,
    # no dot and no panel; the capitals and region centres are placed first. The Fergana valley is the hard case.
    from matplotlib.font_manager import FontProperties
    from matplotlib.textpath import TextPath
    pts = []
    for nm, lo, la, cap in C:
        x, y = M.p(lo, la); px, py = float((x - M.X0) / M.s), float((M.Y1 - y) / M.s)
        if 40 < px < W - 40 and 170 < py < 770: pts.append((nm, x, y, px, py, cap))
    pts.sort(key=lambda t: (not t[5], t[3]))
    boxes = [(px - 4, py - 4, px + 4, py + 4) for _, _, _, px, py, _ in pts]
    def hit(b): return any(not (b[2] < o[0] or b[0] > o[2] or b[3] < o[1] or b[1] > o[3]) for o in boxes) or b[1] < 150 or b[3] > 790 or b[0] < 8 or b[2] > W - 8
    for nm, x, y, px, py, cap in pts:
        fs = 13.5 if cap else 12; fp = FontProperties(family='Inter', weight='bold' if cap else 'semibold', size=fs)
        tb = TextPath((0, 0), nm, prop=fp).get_extents(); tw_, th_ = tb.width * 100 / 72, fs * 100 / 72 * 0.8
        ax.plot(x, y, 'o', ms=6 if cap else 4.5, mfc='#14233A', mec='white', mew=1.3, zorder=5)
        cand = [(10, 0, 'left'), (-10, 0, 'right'), (0, -15, 'center'), (0, 15, 'center'), (8, -13, 'left'), (8, 13, 'left'), (-8, -13, 'right'), (-8, 13, 'right')]
        for dx, dy, ha in cand:
            x0 = px + dx - (tw_ if ha == 'right' else tw_ / 2 if ha == 'center' else 0); yc = py + dy
            b = (x0 - 1, yc - th_ / 2 - 2, x0 + tw_ + 2, yc + th_ / 2 + 2)
            if not hit(b): break
        else: continue                                                           # no free place: the dot stays, the name is left out
        boxes.append(b)
        ax.annotate(nm, (x, y), xytext=(dx, -dy), textcoords='offset pixels', fontproperties=fp, color='#14233A', path_effects=halo, zorder=6, ha=ha, va='center')
    return grab(f)


def field_layer(M, lon, lat, v, kind, h, types=None, snow=None):
    """one model step: the stepped classes (+ the type hatching), transparent elsewhere"""
    import matplotlib as mpl
    from matplotlib.colors import ListedColormap, BoundaryNorm
    from scipy.ndimage import zoom
    f, ax = fig_ax(M, True)
    LO, LA = np.meshgrid(lon, lat); X, Y = M.p(LO, LA)
    # a 2× cubic refinement of the grid gives natural zone outlines on a 1920 px map (no pixel steps, no circles); values are not invented
    # between steps in time, and the classes stay hard-edged
    fin = np.isfinite(v); vv = np.where(fin, v, 0)
    Z = zoom(vv, 2, order=3); Fm = zoom(fin.astype(np.float32), 2, order=1) > 0.5
    Xz, Yz = zoom(X, 2, order=1), zoom(Y, 2, order=1); Z = np.where(Fm, Z if kind == 'temp' else np.clip(Z, 0, None), np.nan)
    if kind == 'precip':
        lev = LEV[h] + [TOP]
        r = np.clip(zoom(np.nan_to_num(snow), 2, order=1), 0, 1) if snow is not None else np.zeros_like(Z)   # the snow share, 0…1
        for part, hx in ((np.where(r < 0.5, Z, np.nan), HEX), (np.where(r >= 0.5, Z, np.nan), SHEX)):
            cm = ListedColormap(hx); nm = BoundaryNorm(lev, cm.N)
            ax.contourf(Xz, Yz, part, levels=lev, cmap=cm, norm=nm, antialiased=True, zorder=2)
            ax.contour(Xz, Yz, part, levels=lev[:-1], colors='#22374B', linewidths=0.45, alpha=0.5, zorder=2.2)
    elif kind == 'temp':
        cm = ListedColormap(THEX); nm = BoundaryNorm(TLEV, cm.N)
        ax.contourf(Xz, Yz, Z, levels=TLEV, cmap=cm, norm=nm, antialiased=True, zorder=2)
        ax.contour(Xz, Yz, Z, levels=[x for x in TLEV[1:-1] if x != 0], colors='#22374B', linewidths=0.35, alpha=0.45, zorder=2.2)
        ax.contour(Xz, Yz, Z, levels=[0], colors='#14233A', linewidths=1.3, linestyles='--', zorder=2.3)   # 0 °C
    else:
        lev, hx = CLEV + [TOP], CHEX
        cm = ListedColormap(hx); nm = BoundaryNorm(lev, cm.N)
        ax.contourf(Xz, Yz, Z, levels=lev, cmap=cm, norm=nm, antialiased=True, zorder=2)
        ax.contour(Xz, Yz, Z, levels=lev[:-1], colors='#22374B', linewidths=0.45, alpha=0.55, zorder=2.2)   # the class borders as thin isolines
    if kind == 'precip' and types is not None:   # thunderstorms: a lightning mark over each convective cell (no stripes)
        from scipy.ndimage import label, center_of_mass
        wet = np.where(fin, v, 0) >= LEV[h][0]; conv = types[1] & wet
        lab, n = label(conv)
        if n:
            sizes = np.bincount(lab.ravel())[1:]; keep = [i + 1 for i in np.argsort(-sizes)[:20] if sizes[i] >= 3]
            for (cy, cx) in center_of_mass(conv, lab, keep):
                x0, y0 = np.interp(cx, np.arange(len(lon)), X[int(round(cy))]), np.interp(cy, np.arange(len(lat)), Y[:, int(round(cx))])
                ax.add_patch(bolt(x0, y0, M.s * 1.0))
    return grab(f)


def bolt(x, y, s):
    """a lightning mark ~30 px tall, centred on (x, y); s = map units per pixel"""
    from matplotlib.patches import Polygon
    P = [(2, 15), (-7, -1), (-1, -1), (-4, -15), (7, 3), (1, 3), (5, 15)]
    return Polygon([(x + a * s, y + b * s) for a, b in P], closed=True, fc='#F4CB43', ec='#14233A', lw=1.1, zorder=4)



# ── panels (cairo, Inter) ─────────────────────────────────────────────────────────────────────────────────────────────────────────────
def cairo_rgba(draw):
    import cairocffi as cairo
    s = cairo.ImageSurface(cairo.FORMAT_ARGB32, W, H); c = cairo.Context(s); draw(c)
    s.flush(); a = np.frombuffer(s.get_data(), np.uint8).reshape(H, W, 4)
    return np.dstack([a[..., 2], a[..., 1], a[..., 0], a[..., 3]])                # BGRA (premultiplied) → RGBA premultiplied


def over(dst, rgba, premult):
    a = rgba[..., 3:4].astype(np.float32) / 255
    src = rgba[..., :3].astype(np.float32) if premult else rgba[..., :3].astype(np.float32) * a
    return (src + dst.astype(np.float32) * (1 - a)).astype(np.uint8)


def hexrgb(h): return tuple(int(h[i:i + 2], 16) / 255 for i in (1, 3, 5))


def panels(L, kind, per, h, run, res, t0, t1, frames, k, unc_from):
    """the header, the legend, the static part of the timeline and the source block for frame k"""
    import cairocffi as cairo
    import render_arctic as A
    X = T[L]; t_a, t_b = frames[k]

    def draw(c):
        def text(s, x, y, size, col, bold=False, align='l'):
            c.select_font_face('Inter', cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_BOLD if bold else cairo.FONT_WEIGHT_NORMAL); c.set_font_size(size)
            e = c.text_extents(s); xx = x if align == 'l' else x - e[4] if align == 'r' else x - e[4] / 2
            c.set_source_rgb(*col); c.move_to(xx, y); c.show_text(s); return e[4]
        def card(x, y, w, hh, r=22, a=0.95):
            A.rrect(c, x, y + 3, w, hh, r); c.set_source_rgba(0.08, 0.20, 0.35, 0.10); c.fill()
            A.rrect(c, x, y, w, hh, r); c.set_source_rgba(1, 1, 1, a); c.fill()
        INK, SUB, BLUE = A.INK, A.SUB, A.BLUE_T
        # header
        card(24, 18, W - 48, 118)
        A.logo(c, 104, 26, 0.62)
        lay = X['precip'] if kind == 'precip' else X['temp'] if kind == 'temp' else X['cloud']
        text(f"{X['terr']['uz'].upper()} · {lay.upper()} · {X['per'][per].upper()}", 190, 54, 18, BLUE, True)
        la, lb = t_a + dt.timedelta(hours=5), t_b + dt.timedelta(hours=5)
        if kind == 'precip':
            when = f"{WD[L][lb.weekday()]}, {dname(lb.date(), L)} · {la:%H:%M}–{lb:%H:%M}"
        else:
            when = f"{WD[L][lb.weekday()]}, {dname(lb.date(), L)} · {lb:%H:%M}"
        w = text(when, 190, 98, 38, INK, True); text('UTC+5', 190 + w + 14, 98, 22, SUB, True)
        sub = (X['radar'] if per == '72h' and kind != 'temp' else X['model']) + ' · ' + (X['tot'](h) if kind == 'precip' else X['tt'] if kind == 'temp' else X['cc'])
        text(sub, 190, 124, 17, SUB)
        a0, b0 = t0 + dt.timedelta(hours=5), t1 + dt.timedelta(hours=5)
        text(f"{dname(a0.date(), L)} {a0:%H:%M} — {dname(b0.date(), L)} {b0:%H:%M}", W - 56, 58, 20, SUB, True, 'r')
        if unc_from is not None and k >= unc_from:
            s_ = X['unc']; c.select_font_face('Inter', cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_BOLD); c.set_font_size(19); ww = c.text_extents(s_)[4] + 34
            A.rrect(c, W - 56 - ww, 70, ww, 36, 18); c.set_source_rgb(1.0, 0.93, 0.80); c.fill(); text(s_, W - 56 - ww / 2, 94, 19, (0.62, 0.38, 0.02), True, 'c')
            text(X['unc_note'], W - 56, 126, 15, (0.62, 0.38, 0.02), False, 'r')
        # footer (y 792–1060): the legend rows (from the same hex lists), the types, the live chart over the time axis, the source.
        # The chart sits above the bottom strip, where a phone player draws its own controls.
        card(24, 784, W - 48, 276)
        lev = LEV[h] if kind == 'precip' else CLEV
        x0l, bw, y = 190, 118, 790
        # the colour bars in the meteorological standard: classes touching, values at the class EDGES, pointed ends for open classes
        # (temperature both ends; precipitation the top class), the unit after the bar
        def cbar(x, yy, w, hh, cols, left_tri, right_tri):
            tri = hh * 0.9; n_ = len(cols); body0 = x + (tri if left_tri else 0); body1 = x + w - (tri if right_tri else 0); bw_ = (body1 - body0) / (n_ - left_tri - right_tri)
            xs = []; xc = body0
            for i, hcol in enumerate(cols):
                c.set_source_rgb(*hexrgb(hcol))
                if i == 0 and left_tri: c.move_to(body0, yy); c.line_to(x, yy + hh / 2); c.line_to(body0, yy + hh); c.close_path(); c.fill(); continue
                if i == n_ - 1 and right_tri: c.move_to(body1, yy); c.line_to(x + w, yy + hh / 2); c.line_to(body1, yy + hh); c.close_path(); c.fill(); continue
                c.rectangle(xc, yy, bw_ + 0.6, hh); c.fill(); xs.append(xc); xc += bw_
            xs.append(xc)
            c.set_source_rgba(0.08, 0.14, 0.23, 0.55); c.set_line_width(1)   # a thin outline round the whole bar
            c.move_to(body0, yy); c.line_to(body1, yy)
            if right_tri: c.line_to(x + w, yy + hh / 2)
            c.line_to(body1, yy + hh); c.line_to(body0, yy + hh)
            if left_tri: c.line_to(x, yy + hh / 2)
            c.close_path(); c.stroke()
            return xs                                                         # the x of every inner class edge, left to right
        if kind == 'temp':
            lo_i = max(0, TLEV.index(TRANGE[0])); hi_i = min(len(THEX) - 1, TLEV.index(TRANGE[1]))   # classes lo_i … hi_i − 1, plus the two open ends
            cols_ = [THEX[lo_i - 1] if lo_i > 0 else THEX[0]] + THEX[lo_i:hi_i] + [THEX[hi_i]]
            yy = y + 18; edges = cbar(150, yy, 1620, 28, cols_, True, True)
            for e, xe in zip(TLEV[lo_i:hi_i + 1], edges):
                if e % 4 == 0:
                    c.set_source_rgb(0.08, 0.14, 0.23); c.rectangle(xe - 0.6, yy + 28, 1.2, 6); c.fill()
                    text(('+' if e > 0 else '') + str(e).replace('-', '−'), xe, yy + 52, 15, INK, True, 'c')
            if TRANGE[0] < 0 < TRANGE[1]: c.set_source_rgb(0.08, 0.14, 0.23); c.rectangle(edges[TLEV[lo_i:hi_i + 1].index(0)] - 1.5, yy - 4, 3, 36); c.fill()
            text('°C', 1790, yy + 21, 18, INK, True)
        else:
            rows = [(X['rainL'], HEX), (X['snowL'], SHEX)] if kind == 'precip' else [(X['cloudL'], CHEX)]
            for r_, (nm, hx) in enumerate(rows):
                yy = y + 16 + r_ * 30
                text(nm, x0l - 14, yy + 19, 16, INK, True, 'r')
                edges = cbar(x0l, yy, 960, 24, hx, False, kind == 'precip')
            labs = [num(v_) for v_ in lev] if kind == 'precip' else [str(v_) for v_ in lev] + ['100']
            yl = y + 16 + len(rows) * 30 + 16
            for lab, xe in zip(labs, edges):
                c.set_source_rgb(0.08, 0.14, 0.23); c.rectangle(xe - 0.6, yl - 22, 1.2, 6); c.fill(); text(lab, xe, yl, 15, INK, True, 'c')
            text(X['unit_p'](h) if kind == 'precip' else X['unit_c'], x0l + 960 + 14, y + 16 + (len(rows) * 30) / 2 + 6, 17, INK, True)
        if kind == 'precip':
            xr = x0l + 960 + 170; yy = y + 22
            P = [(2, 15), (-7, -1), (-1, -1), (-4, -15), (7, 3), (1, 3), (5, 15)]   # the same lightning mark as on the map
            c.move_to(xr + 12 + P[0][0], yy + 14 - P[0][1])
            for a_, b_ in P[1:]: c.line_to(xr + 12 + a_, yy + 14 - b_)
            c.close_path(); c.set_source_rgb(*hexrgb('#F4CB43')); c.fill_preserve(); c.set_source_rgb(*INK); c.set_line_width(1.1); c.stroke()
            text(X['tstmL'], xr + 32, yy + 20, 16, INK, True)
            text(X['snowNote'], xr, y + 74, 15, SUB)
        # the chart: its title; the bars themselves are drawn by the video loop (they light up as time passes)
        text(X['chart_p'] if kind == 'precip' else X['chart_t'] if kind == 'temp' else X['chart_c'], 56, CH_Y0 - 8, 15, SUB, True)
        c.set_source_rgb(1, 1, 1); c.rectangle(TX0 - 4, CH_Y0, TX1 - TX0 + 8, CH_Y1 - CH_Y0 + 6); c.fill()
        span = (t1 - t0).total_seconds()
        d = (t0 + dt.timedelta(hours=5)).date() + dt.timedelta(days=1)
        while True:
            tt = dt.datetime.combine(d, dt.time(0)) - dt.timedelta(hours=5)
            if tt >= t1: break
            xx = TX0 + (tt - t0).total_seconds() / span * (TX1 - TX0)
            c.set_source_rgb(0.62, 0.68, 0.75); c.rectangle(xx - 0.75, CH_Y0 - 2, 1.5, CH_Y1 - CH_Y0 + 14); c.fill()
            lab = dname(d, L) if per != '14d' or d.day == 1 or d == (t0 + dt.timedelta(hours=5)).date() + dt.timedelta(days=1) else f"{d.day}"
            text(lab, xx + 5, CH_Y1 + 22, 14, SUB)
            d += dt.timedelta(days=1)
        src = X['src']('0,1°' if res == '0p1' else '0,25°', run)
        text(src, 56, 1046, 15, INK, True)
        tail = X['note'] + ' · @osmon_obhavo · @ObHavo_ECMWF_bot'
        text(tail, W - 56, 1046, 15, SUB, False, 'r')
    return cairo_rgba(draw)


# ── one video ────────────────────────────────────────────────────────────────────────────────────────────────────────────────────────
def build_steps(Dz, per, now):
    run = dt.datetime.fromisoformat(str(Dz['run']).replace('Z', '')); steps = list(map(int, Dz['steps'])); P = PER[per]; h = P['dt']
    ends = [s for s in steps if s - h in steps and run + dt.timedelta(hours=s) > now and (h == 6 and s % 6 == 0 or h == 3)]
    ends = ends[:P['n']]
    return run, h, ends



# ── the motion between real steps ─────────────────────────────────────────────────────────────────────────────────────────────────
# The model steps are the anchors: the video shows step k exactly at its moment. Between two steps the zones are MOVED along the
# optical flow found between the two real fields (as radar loops are interpolated), then re-drawn on the same fixed classes — the classes
# never fade or mix colours; only their outlines travel. The header names the real step the picture is closest to.
def smooth(v):
    from scipy.ndimage import gaussian_filter
    fin = np.isfinite(v); a = gaussian_filter(np.where(fin, v, 0), 0.8); w = gaussian_filter(fin.astype(np.float32), 0.8)
    return np.where(fin, a / np.maximum(w, 1e-6), np.nan)


def flow(a, b):
    import cv2
    lo_, hi_ = np.nanmin([np.nanmin(a), np.nanmin(b)]), np.nanmax([np.nanmax(a), np.nanmax(b)])
    def u8(x): x = np.nan_to_num(x, nan=lo_); return np.clip((x - lo_) / max(1e-6, hi_ - lo_) * 255, 0, 255).astype(np.uint8)
    return cv2.calcOpticalFlowFarneback(u8(a), u8(b), None, 0.5, 4, 21, 3, 7, 1.5, 0)


def warp(a, f, q):
    import cv2
    hh, ww = a.shape; gx, gy = np.meshgrid(np.arange(ww, dtype=np.float32), np.arange(hh, dtype=np.float32))
    return cv2.remap(np.nan_to_num(a).astype(np.float32), gx - q * f[..., 0], gy - q * f[..., 1], cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE)


def between(A, B, F, q):
    if q <= 0 or B is None: return A
    import cv2
    a = warp(A, F, q); b = warp(B, -F, 1 - q); out = (1 - q) * a + q * b
    nan = np.isnan(A) if q < 0.5 else np.isnan(B)
    return np.where(nan, np.nan, out)


CTX = {}
UZ = None
_TAGS = {}


def cursor_tag(s):
    """a dark pill with the time in white (cached per text)"""
    if s in _TAGS: return _TAGS[s]
    import cairocffi as cairo
    import render_arctic as A
    m = cairo.ImageSurface(cairo.FORMAT_ARGB32, 10, 10); c = cairo.Context(m); c.select_font_face('Inter', cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_BOLD); c.set_font_size(15)
    w = int(c.text_extents(s)[4]) + 24; hh = 26
    S = cairo.ImageSurface(cairo.FORMAT_ARGB32, w, hh); c = cairo.Context(S)
    A.rrect(c, 0, 0, w, hh, 13); c.set_source_rgb(0.08, 0.14, 0.23); c.fill()
    c.select_font_face('Inter', cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_BOLD); c.set_font_size(15); c.set_source_rgb(1, 1, 1); c.move_to(12, 18); c.show_text(s)
    S.flush(); a = np.frombuffer(S.get_data(), np.uint8).reshape(hh, S.get_stride() // 4, 4)[:, :w]
    _TAGS[s] = np.dstack([a[..., 2], a[..., 1], a[..., 0], a[..., 3]]).copy(); return _TAGS[s]


def uz_mask(lon, lat):
    """the grid nodes inside Uzbekistan (the one Osmon border set)"""
    import json
    from matplotlib.path import Path as MP
    LO, LA = np.meshgrid(lon, lat); P = np.c_[LO.ravel(), LA.ravel()]; m = np.zeros(len(P), bool)
    for ring in json.load(open(ROOT / 'tools' / 'geo' / 'osmon_borders.json'))['uz']: m |= MP(np.asarray(ring)).contains_points(P)
    return m.reshape(LO.shape)


def chart(frames, t0, t1, tot, snow, kind):
    """the bars of the live chart as two pictures (lit and faded), CH_Y1 − CH_Y0 high, TX1 − TX0 wide"""
    import cv2
    hh, ww = CH_Y1 - CH_Y0, TX1 - TX0; img = np.full((hh, ww, 3), 255, np.uint8); span = (t1 - t0).total_seconds()
    top = max(0.5 if kind == 'precip' else 100, max(np.nan_to_num(tot)) * 1.15) if kind == 'precip' else 100
    if kind == 'temp':
        vals = np.nan_to_num(np.asarray(tot, float)); lo_, hi_ = min(0.0, vals.min() - 1), max(0.0, vals.max() + 1); yz = int((hi_ - 0) / (hi_ - lo_) * (hh - 4)) + 2
        cv2.line(img, (0, yz), (ww, yz), (120, 130, 145), 1)
        for k, (a_, b_) in enumerate(frames):
            d = (frames[1][1] - frames[0][1]) if len(frames) > 1 else dt.timedelta(hours=3); a_, b_ = b_ - d / 2, b_ + d / 2
            xa = int((max(a_, t0) - t0).total_seconds() / span * ww) + 1; xb = int((min(b_, t1) - t0).total_seconds() / span * ww) - 1
            v = float(vals[k]); yv = int((hi_ - v) / (hi_ - lo_) * (hh - 4)) + 2
            ci = int(np.searchsorted(TLEV, v, side='right') - 1); col = tuple(int(THEX[ci][i:i + 2], 16) for i in (1, 3, 5))
            cv2.rectangle(img, (xa, min(yv, yz)), (xb, max(yv, yz)), col, -1)
        faded = (img.astype(np.float32) * 0.30 + 255 * 0.70).astype(np.uint8)
        return img, faded
    cv2.line(img, (0, hh - 1), (ww, hh - 1), (200, 208, 218), 1)
    for k, (a_, b_) in enumerate(frames):
        if kind == 'cloud':
            d = (frames[1][1] - frames[0][1]) if len(frames) > 1 else dt.timedelta(hours=3); a_, b_ = b_ - d / 2, b_ + d / 2
        xa = int((max(a_, t0) - t0).total_seconds() / span * ww) + 1; xb = int((min(b_, t1) - t0).total_seconds() / span * ww) - 1
        v = float(np.nan_to_num(tot[k])); yv = int(hh - 1 - v / top * (hh - 4))
        if kind == 'precip':
            sv = float(np.nan_to_num(snow[k])) if snow is not None else 0.0; ys = int(hh - 1 - (v - sv) / top * (hh - 4))
            cv2.rectangle(img, (xa, ys), (xb, hh - 2), (25, 117, 172), -1)                  # rain (bottom)
            if sv > 0: cv2.rectangle(img, (xa, yv), (xb, ys), (126, 68, 188), -1)            # snow (on top)
        else:
            cv2.rectangle(img, (xa, yv), (xb, hh - 2), (109, 136, 165), -1)
    faded = (img.astype(np.float32) * 0.30 + 255 * 0.70).astype(np.uint8)
    return img, faded


def render_frame(job):
    """one video frame for every language: the moved field, the base, the borders and cities, the panels of the nearest real step"""
    k, q = job; C = CTX; n = len(C['F'])
    B = C['F'][k + 1] if k + 1 < n else None
    v = between(C['F'][k], B, C['FL'][k] if B is not None else None, q)
    near = k + 1 if (q >= 0.5 and B is not None) else k
    if C['kind'] == 'precip':
        sh = None
        if C['SF'] is not None:   # the snow water moves with the same flow; the share is taken after the move, so colour and zone travel together
            sw = between(C['SF'][k], C['SF'][k + 1] if B is not None else None, C['FL'][k] if B is not None else None, q)
            sh = np.where(np.nan_to_num(v) > 0.02, np.nan_to_num(sw) / np.maximum(np.nan_to_num(v), 1e-6), 0)
        lay = field_layer(C['M'], C['lon'], C['lat'], v, 'precip', C['h'], C['types'][near], sh)
    else:
        lay = field_layer(C['M'], C['lon'], C['lat'], v, C['kind'], C['h'])
    m = over(C['base'], lay, False)
    return [over(m, C['top'][L][near], True) for L in C['langs']], near


def main():
    global NOW, CTX
    import multiprocessing as mp, cv2
    ap = argparse.ArgumentParser(); ap.add_argument('npz'); ap.add_argument('out'); ap.add_argument('--layers', default='precip,cloud,temp')
    ap.add_argument('--periods', default='72h,7d,14d'); ap.add_argument('--langs', default='uz,ru'); ap.add_argument('--terr', default='uz')
    ap.add_argument('--workers', type=int, default=os.cpu_count() or 2); ap.add_argument('--now', default='')
    a = ap.parse_args(); langs = a.langs.split(',')
    NOW = dt.datetime.fromisoformat(a.now) if a.now else dt.datetime.now(dt.timezone.utc).replace(tzinfo=None)
    Dz = np.load(a.npz); res = str(Dz['res']); out = pathlib.Path(a.out) / a.terr; (out / 'check').mkdir(parents=True, exist_ok=True)
    have = set(map(str, Dz['params'])); print('fields:', ' '.join(sorted(have)), flush=True)
    M = Map(); base = base_layer(M); ovl = {L: overlay_layer(M, L) for L in langs}
    steps = list(map(int, Dz['steps']))
    global UZ
    UZ = uz_mask(Dz['lon'], Dz['lat'])
    for kind in a.layers.split(','):
        for per in a.periods.split(','):
            run, h, ends = build_steps(Dz, per, NOW); n = len(ends)
            if n < PER[per]['n']: print('WARNING', kind, per, 'only', n, 'steps', flush=True)
            F, TY, SF = [], [], []
            for s in ends:
                i, j = steps.index(s), steps.index(s - h)
                if kind == 'precip':
                    v = (Dz['tp'][i] - Dz['tp'][j]) * 1000.0; v[v < 0] = 0
                    conv = np.zeros(v.shape, bool)
                    if 'cp' in have and 'mucape' in have:   # convective: most of the total from the convection scheme, with instability (a model diagnosis)
                        c = (Dz['cp'][i] - Dz['cp'][j]) * 1000.0; conv = (c >= 0.5 * np.maximum(v, 1e-6)) & (np.nan_to_num(Dz['mucape'][i]) >= 300) & (v >= 1)
                    F.append(smooth(v)); TY.append((Dz['ptype'][i], conv))
                    if 'sf' in have: sw = (Dz['sf'][i] - Dz['sf'][j]) * 1000.0; sw[sw < 0] = 0; SF.append(smooth(np.minimum(sw, v)))
                elif kind == 'temp':
                    F.append(smooth(Dz['2t'][i] - 273.15))
                else:
                    F.append(smooth(Dz['tcc'][i]))
            FL = [flow(F[k], F[k + 1]) for k in range(n - 1)]
            frames = [(run + dt.timedelta(hours=s - h), run + dt.timedelta(hours=s)) for s in ends] if kind == 'precip' else \
                     [(run + dt.timedelta(hours=s), run + dt.timedelta(hours=s)) for s in ends]
            t0, t1 = (frames[0][0], frames[-1][1]) if kind == 'precip' else (frames[0][1], frames[-1][1])
            unc_from = next((k for k, f in enumerate(frames) if (f[1] - frames[0][0]).total_seconds() > 7 * 86400), None) if per == '14d' else None
            global TRANGE
            if kind == 'temp':   # the legend range of this video: its own minimum and maximum, to even 2 °C edges, at least 16 °C wide
                lo_ = 2 * math.floor(min(np.nanmin(f) for f in F) / 2) - 2; hi_ = 2 * math.ceil(max(np.nanmax(f) for f in F) / 2) + 2
                lo_ = max(-40, min(lo_, hi_ - 16)); hi_ = min(50, max(hi_, lo_ + 16)); TRANGE = (lo_, hi_)
            top = {}
            for L in langs:
                top[L] = []
                for k in range(n):
                    pnl = panels(L, kind, per, h, run, res, t0, t1, frames, k, unc_from); o = ovl[L]
                    al = pnl[..., 3:4].astype(np.float32) / 255   # the borders/cities layer under the panels, merged once: premultiplied RGBA
                    oa = o[..., 3:4].astype(np.float32) / 255; orgb = o[..., :3].astype(np.float32) * oa
                    rgb = pnl[..., :3].astype(np.float32) + orgb * (1 - al); aa = al + oa * (1 - al)
                    top[L].append(np.dstack([np.clip(rgb, 0, 255), np.clip(aa * 255, 0, 255)]).astype(np.uint8))
            # the live chart: one bar per real step, the mean over Uzbekistan (rain blue, snow purple / cloud grey-blue)
            full, faded = chart(frames, t0, t1, [np.nanmean(f[UZ]) for f in F],
                                [np.nanmean(f[UZ]) for f in SF] if (kind == 'precip' and SF) else None, kind)
            CTX = dict(SF=SF if SF else None, F=F, FL=FL, types=TY, kind=kind, h=h, M=M, lon=Dz['lon'], lat=Dz['lat'], base=base, top=top, langs=langs)
            hold = PER[per]['hold']; total = (n - 1) * hold + 2.0; nf = int(round(total * FPS))
            jobs = []
            for f in range(nf):
                pos = min(n - 1, f / FPS / hold); k = min(n - 1, int(pos)); jobs.append((k, pos - k if k < n - 1 else 0.0))
            procs = {L: subprocess.Popen(['ffmpeg', '-y', '-loglevel', 'error', '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-s', f'{W}x{H}', '-r', str(FPS), '-i', '-',
                                          '-c:v', 'libx264', '-preset', 'veryfast', '-crf', '23', '-pix_fmt', 'yuv420p', '-movflags', '+faststart',
                                          str(out / f'{kind}_{per}_{L}.part.mp4')], stdin=subprocess.PIPE) for L in langs}
            span = (t1 - t0).total_seconds()
            # the time on the track: the real step times at the anchors, linear between them
            anchors = [frames[k][1] for k in range(n)]
            with mp.get_context('fork').Pool(a.workers) as pool:
                for f, (imgs, near) in enumerate(pool.imap(render_frame, jobs, chunksize=4)):
                    k, q = jobs[f]; tt = anchors[k] + (anchors[k + 1] - anchors[k]) * q if k + 1 < n else anchors[k]
                    x = int(round(TX0 + (tt - t0).total_seconds() / span * (TX1 - TX0)))
                    for L, im in zip(langs, imgs):
                        im[CH_Y0:CH_Y1, TX0:TX1] = faded; im[CH_Y0:CH_Y1, TX0:x] = full[:, :x - TX0]    # passed time lit, the rest faded
                        cv2.line(im, (x, CH_Y0 - 6), (x, CH_Y1 + 2), (20, 35, 58), 2, cv2.LINE_AA)
                        cv2.circle(im, (x, CH_Y0 - 6), 8, (255, 255, 255), -1, cv2.LINE_AA); cv2.circle(im, (x, CH_Y0 - 6), 6, (20, 35, 58), -1, cv2.LINE_AA)
                        lt = tt + dt.timedelta(hours=5); lt = lt.replace(minute=0, second=0, microsecond=0) + dt.timedelta(hours=1 if lt.minute >= 30 else 0)
                        tag = cursor_tag(f"{dname(lt.date(), L)} · {lt:%H:%M}")      # the time under the cursor, to the hour
                        th, tw = tag.shape[:2]; xl = min(max(x - tw // 2, TX0 - 20), TX1 + 20 - tw); yl = CH_Y1 + 4
                        a_ = tag[..., 3:4].astype(np.float32) / 255; reg = im[yl:yl + th, xl:xl + tw]
                        im[yl:yl + th, xl:xl + tw] = (tag[..., :3].astype(np.float32) + reg * (1 - a_)).astype(np.uint8)
                        procs[L].stdin.write(im.tobytes())
                        if f in (0, nf // 3, nf // 2, nf - 1) or (q and abs(q - 0.5) < 1 / (FPS * hold) and k == n // 2):
                            import PIL.Image as I; I.fromarray(im).save(out / 'check' / f'{kind}_{per}_{L}_{f}.png')
            for L in langs:
                procs[L].stdin.close()
                if procs[L].wait() != 0: raise RuntimeError('ffmpeg failed')
                os.replace(out / f'{kind}_{per}_{L}.part.mp4', out / f'{kind}_{per}_{L}.mp4')
            print('video', kind, per, n, 'real steps,', nf, 'frames,', f'{total:.1f} s', flush=True)


NOW = None
if __name__ == '__main__':
    main()
