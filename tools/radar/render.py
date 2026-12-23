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
HEX = ['#A8DDF8', '#399BDD', '#1975AC', '#31AC74', '#13824E', '#F4CB43', '#F08A35', '#CF383D']
LEV = {3: [0.1, 0.5, 1, 2, 5, 10, 20, 30], 6: [0.2, 1, 2, 4, 10, 20, 40, 60]}          # lower bounds (included); the last class open
CHEX = ['#E1E8F0', '#B9C9D9', '#92A8BF', '#6D88A5', '#435E7A']
CLEV = [10, 25, 50, 75, 90]                                                            # 0–10 % transparent; 90–100 % the last class
TOP = 1e6                                                                              # the upper edge of the open last class
LAND, SEA, BORDER = '#F8FAFC', '#DDEAF3', '#698091'
PTYPE = {'snow': (5, 6), 'mix': (7, 8), 'frz': (3, 12)}                                # rain (1) has no hatching
HATCH = {'snow': '..', 'mix': '//', 'frz': 'xx', 'tstm': '+'}
PER = {'72h': dict(dt=3, n=24, hold=1.0), '7d': dict(dt=6, n=28, hold=1.1), '14d': dict(dt=6, n=56, hold=0.8)}

WD = {'uz': ['Dushanba', 'Seshanba', 'Chorshanba', 'Payshanba', 'Juma', 'Shanba', 'Yakshanba'],
      'ru': ['Понедельник', 'Вторник', 'Среда', 'Четверг', 'Пятница', 'Суббота', 'Воскресенье']}
MON = {'uz': ['yanvar', 'fevral', 'mart', 'aprel', 'may', 'iyun', 'iyul', 'avgust', 'sentabr', 'oktabr', 'noyabr', 'dekabr'],
       'ru': ['января', 'февраля', 'марта', 'апреля', 'мая', 'июня', 'июля', 'августа', 'сентября', 'октября', 'ноября', 'декабря']}
T = {'uz': dict(terr={'uz': 'O‘zbekiston'}, precip='Yog‘in', cloud='Umumiy bulutlilik', per={'72h': '72 soatlik prognoz', '7d': '7 kunlik prognoz', '14d': '14 kunlik prognoz'},
                radar='Modelning radarga o‘xshash animatsiyasi — haqiqiy radar kuzatuvi emas', model='Model prognozi',
                unit_p=lambda h: f'mm / {h} soat', unit_c='%', tot=lambda h: f'{h} soatlik yog‘in miqdori', cc='bulutlilik, %',
                kinds={'snow': 'qor', 'mix': 'aralash', 'frz': 'muzli yomg‘ir', 'tstm': 'momaqaldiroq'}, rain='yomg‘ir — rang bilan',
                unc='Noaniqlik yuqoriroq', unc_note='Birinchi haftadan keyin noaniqlik oshadi',
                src=lambda res, run: f"Manba: ECMWF IFS {res} · hisob {run.day}-{MON['uz'][run.month - 1]} {run:%H} UTC",
                note='Sonli model prognozi, O‘zgidrometning rasmiy prognozi emas', at='holat'),
     'ru': dict(terr={'uz': 'Узбекистан'}, precip='Осадки', cloud='Общая облачность', per={'72h': 'Прогноз на 72 часа', '7d': 'Прогноз на 7 дней', '14d': 'Прогноз на 14 дней'},
                radar='Модельная радароподобная анимация — не наблюдения реального радара', model='Модельный прогноз',
                unit_p=lambda h: f'мм / {h} ч', unit_c='%', tot=lambda h: f'количество осадков за {h} ч', cc='облачность, %',
                kinds={'snow': 'снег', 'mix': 'смешанные', 'frz': 'ледяной дождь', 'tstm': 'гроза'}, rain='дождь — цветом',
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
        top, bot = 158, 852                                                       # the band left between the panels (px)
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
    lines(B['lines']['neighbours'], color=BORDER, lw=1.3 * pt, zorder=3)
    lines(B['lines']['adm1'], color='#9AABBA', lw=0.9 * pt, zorder=3.1)
    lines(B['lines']['state'], color='#4F6577', lw=3.0 * pt, zorder=3.2)
    halo = [pe.withStroke(linewidth=3.2, foreground='white')]
    P = json.load(open(ROOT / 'tools' / 'geo' / 'osmon_places.json'))['places']
    FIXN = {'Tashkent': 'Toshkent'}                                               # the Uzbek spelling; «Amir Timur» is a wrong region centre in the source
    C = [(FIXN.get(p['name'][L], p['name'][L]), p['lon'], p['lat'], p['kind'] == 'capital') for p in P
         if p['kind'] in ('capital', 'region_centre') and p['name']['uz'] != 'Amir Timur']
    C += [(c[L], c['lon'], c['lat'], c['cap']) for c in json.load(open(HERE / 'layers_uz.json'))['cities'] if c['uz'] not in ('O‘sh', 'Xo‘jand', 'Turkiston', 'Chimkent')]
    NUDGE = {'Toshkent': (-9, 9), 'Ташкент': (-9, 9), 'Andijon': (8, -10), 'Андижан': (8, -10), 'Namangan': (-8, -12), 'Наманган': (-8, -12),
             'Farg‘ona': (8, 14), 'Фергана': (8, 14), 'Guliston': (-9, -2), 'Гулистан': (-9, -2), 'Jizzax': (-9, 4), 'Джизак': (-9, 4)}
    for nm, lo, la, cap in C:
        x, y = M.p(lo, la); px, py = (x - M.X0) / M.s, (M.Y1 - y) / M.s
        if not (40 < px < W - 40 and 150 < py < 860): continue
        ax.plot(x, y, 'o', ms=5.5 if cap else 4, mfc='#14233A', mec='white', mew=1.2, zorder=5)
        dx, dy = NUDGE.get(nm, (8, 6))
        ax.annotate(nm, (x, y), xytext=(dx, dy), textcoords='offset pixels', fontsize=12.5 if cap else 11, fontweight='bold' if cap else 'semibold',
                    family='Inter', color='#14233A', path_effects=halo, zorder=6, ha='right' if dx < 0 else 'left', va='center')
    return grab(f)


def field_layer(M, lon, lat, v, kind, h, types=None):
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
    Xz, Yz = zoom(X, 2, order=1), zoom(Y, 2, order=1); Z = np.where(Fm, np.clip(Z, 0, None), np.nan)
    if kind == 'precip': lev, hx = LEV[h] + [TOP], HEX
    else: lev, hx = CLEV + [TOP], CHEX
    cm = ListedColormap(hx); nm = BoundaryNorm(lev, cm.N)
    ax.contourf(Xz, Yz, Z, levels=lev, cmap=cm, norm=nm, antialiased=True, zorder=2)
    ax.contour(Xz, Yz, Z, levels=lev[:-1], colors='#22374B', linewidths=0.45, alpha=0.55, zorder=2.2)   # the class borders as thin isolines
    if kind == 'precip' and types is not None:
        mpl.rcParams['hatch.color'] = '#22374B'; mpl.rcParams['hatch.linewidth'] = 0.7
        wet = np.where(fin, v, 0) >= LEV[h][0]; ty, conv = types
        for k, codes in list(PTYPE.items()) + [('tstm', None)]:
            m = ((wet & conv) if codes is None else (wet & np.isin(np.round(np.nan_to_num(ty, nan=0)), codes))).astype(np.float32)
            if m.sum() < 3: continue
            mz = zoom(m, 2, order=1)
            ax.contourf(Xz, Yz, mz, levels=[0.5, 1.5], colors='none', hatches=[HATCH[k]], zorder=2.5)
    return grab(f)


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
        lay = X['precip'] if kind == 'precip' else X['cloud']
        text(f"{X['terr']['uz'].upper()} · {lay.upper()} · {X['per'][per].upper()}", 190, 54, 18, BLUE, True)
        la, lb = t_a + dt.timedelta(hours=5), t_b + dt.timedelta(hours=5)
        if kind == 'precip':
            when = f"{WD[L][lb.weekday()]}, {dname(lb.date(), L)} · {la:%H:%M}–{lb:%H:%M}"
        else:
            when = f"{WD[L][lb.weekday()]}, {dname(lb.date(), L)} · {lb:%H:%M}"
        w = text(when, 190, 98, 38, INK, True); text('UTC+5', 190 + w + 14, 98, 22, SUB, True)
        sub = (X['radar'] if per == '72h' else X['model']) + ' · ' + (X['tot'](h) if kind == 'precip' else X['cc'])
        text(sub, 190, 124, 17, SUB)
        a0, b0 = t0 + dt.timedelta(hours=5), t1 + dt.timedelta(hours=5)
        text(f"{dname(a0.date(), L)} {a0:%H:%M} — {dname(b0.date(), L)} {b0:%H:%M}", W - 56, 58, 20, SUB, True, 'r')
        if unc_from is not None and k >= unc_from:
            s_ = X['unc']; c.select_font_face('Inter', cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_BOLD); c.set_font_size(19); ww = c.text_extents(s_)[4] + 34
            A.rrect(c, W - 56 - ww, 70, ww, 36, 18); c.set_source_rgb(1.0, 0.93, 0.80); c.fill(); text(s_, W - 56 - ww / 2, 94, 19, (0.62, 0.38, 0.02), True, 'c')
            text(X['unc_note'], W - 56, 126, 15, (0.62, 0.38, 0.02), False, 'r')
        # footer: the legend (from the same hex list), the types, the timeline, the source
        card(24, 874, W - 48, 186)
        lev = LEV[h] if kind == 'precip' else CLEV; hx = HEX if kind == 'precip' else CHEX
        x = 56; bw = 134 if kind == 'precip' else 170; y = 902
        text(X['unit_p'](h) if kind == 'precip' else X['unit_c'], x, y - 4 + 0, 17, SUB, True)
        y += 10
        for i, hcol in enumerate(hx):
            c.rectangle(x + i * bw, y, bw - 4, 26); c.set_source_rgb(*hexrgb(hcol)); c.fill()
            lab = (f"{num(lev[i])}–{num(lev[i + 1])}" if i + 1 < len(lev) else f"≥ {num(lev[i])}") if kind == 'precip' else \
                  (f"{lev[i]}–{lev[i + 1]}" if i + 1 < len(lev) else f"{lev[i]}–100")
            text(lab, x + i * bw + (bw - 4) / 2, y + 50, 17, INK, True, 'c')
        xr = x + len(hx) * bw + 30
        if kind == 'precip':
            text(X['rain'], xr, y + 8, 16, SUB)
            for j, kk in enumerate(('snow', 'mix', 'frz', 'tstm')):
                xx = xr + j * 150 + (20 if kk == 'tstm' else 0); yy = y + 32
                c.rectangle(xx, yy, 34, 22); c.set_source_rgb(*hexrgb(HEX[1])); c.fill_preserve(); c.save(); c.clip()
                c.set_source_rgb(*INK); c.set_line_width(1.1)
                if kk == 'snow':
                    for gx in range(int(xx) + 3, int(xx) + 34, 7):
                        for gy in range(int(yy) + 3, int(yy) + 22, 7): c.arc(gx, gy, 1.2, 0, 2 * math.pi); c.fill()
                else:
                    for d in range(-30, 40, 7):
                        c.move_to(xx + d, yy + 22); c.line_to(xx + d + 22, yy); c.stroke()
                        if kk in ('frz',): c.move_to(xx + d, yy); c.line_to(xx + d + 22, yy + 22); c.stroke()
                if kk == 'tstm':
                    c.set_source_rgb(*hexrgb(HEX[1])); c.rectangle(xx, yy, 34, 22); c.fill(); c.set_source_rgb(*INK)
                    for gx in range(int(xx) + 4, int(xx) + 34, 9):
                        for gy in range(int(yy) + 4, int(yy) + 22, 9): c.move_to(gx - 3, gy); c.line_to(gx + 3, gy); c.move_to(gx, gy - 3); c.line_to(gx, gy + 3); c.stroke()
                c.restore(); text(X['kinds'][kk], xx + 42, yy + 17, 16, INK, True)
        # timeline track with day ticks
        tx0, tx1, ty = 56, W - 56, 990
        c.set_source_rgb(0.88, 0.91, 0.94); A.rrect(c, tx0, ty - 4, tx1 - tx0, 8, 4); c.fill()
        span = (t1 - t0).total_seconds()
        d = (t0 + dt.timedelta(hours=5)).date() + dt.timedelta(days=1)
        while True:
            tt = dt.datetime.combine(d, dt.time(0)) - dt.timedelta(hours=5)
            if tt >= t1: break
            xx = tx0 + (tt - t0).total_seconds() / span * (tx1 - tx0); c.set_source_rgb(0.62, 0.68, 0.75); c.rectangle(xx - 1, ty - 10, 2, 20); c.fill()
            lab = dname(d, L) if per != '14d' or d.day == 1 or d == (t0 + dt.timedelta(hours=5)).date() + dt.timedelta(days=1) else f"{d.day}"
            text(lab, xx + 6, ty + 26, 14, SUB)
            d += dt.timedelta(days=1)
        if unc_from is not None:
            xx = tx0 + (frames[unc_from][0] - t0).total_seconds() / span * (tx1 - tx0)
            c.set_source_rgba(1.0, 0.80, 0.45, 0.55); A.rrect(c, xx, ty - 4, tx1 - xx, 8, 4); c.fill()
        src = X['src']('0,1°' if res == '0p1' else '0,25°', run)
        text(src, 56, 1044, 16, INK, True)
        tail = X['note'] + ' · @osmon_obhavo · @ObHavo_ECMWF_bot'
        text(tail, W - 56, 1044, 16, SUB, False, 'r')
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
    def u8(x): x = np.log1p(np.nan_to_num(np.clip(x, 0, None))); return np.clip(x / max(1e-6, np.nanmax([x.max(), 1e-3])) * 255, 0, 255).astype(np.uint8)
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


def render_frame(job):
    """one video frame for every language: the moved field, the base, the borders and cities, the panels of the nearest real step"""
    k, q = job; C = CTX; n = len(C['F'])
    B = C['F'][k + 1] if k + 1 < n else None
    v = between(C['F'][k], B, C['FL'][k] if B is not None else None, q)
    near = k + 1 if (q >= 0.5 and B is not None) else k
    if C['kind'] == 'precip':
        lay = field_layer(C['M'], C['lon'], C['lat'], v, 'precip', C['h'], C['types'][near])
    else:
        lay = field_layer(C['M'], C['lon'], C['lat'], v, 'cloud', C['h'])
    m = over(C['base'], lay, False)
    return [over(m, C['top'][L][near], True) for L in C['langs']], near


def main():
    global NOW, CTX
    import multiprocessing as mp, cv2
    ap = argparse.ArgumentParser(); ap.add_argument('npz'); ap.add_argument('out'); ap.add_argument('--layers', default='precip,cloud')
    ap.add_argument('--periods', default='72h,7d,14d'); ap.add_argument('--langs', default='uz,ru'); ap.add_argument('--terr', default='uz')
    ap.add_argument('--workers', type=int, default=os.cpu_count() or 2); ap.add_argument('--now', default='')
    a = ap.parse_args(); langs = a.langs.split(',')
    NOW = dt.datetime.fromisoformat(a.now) if a.now else dt.datetime.now(dt.timezone.utc).replace(tzinfo=None)
    Dz = np.load(a.npz); res = str(Dz['res']); out = pathlib.Path(a.out) / a.terr; (out / 'check').mkdir(parents=True, exist_ok=True)
    have = set(map(str, Dz['params'])); print('fields:', ' '.join(sorted(have)), flush=True)
    M = Map(); base = base_layer(M); ovl = {L: overlay_layer(M, L) for L in langs}
    steps = list(map(int, Dz['steps']))
    for kind in a.layers.split(','):
        for per in a.periods.split(','):
            run, h, ends = build_steps(Dz, per, NOW); n = len(ends)
            if n < PER[per]['n']: print('WARNING', kind, per, 'only', n, 'steps', flush=True)
            F, TY = [], []
            for s in ends:
                i, j = steps.index(s), steps.index(s - h)
                if kind == 'precip':
                    v = (Dz['tp'][i] - Dz['tp'][j]) * 1000.0; v[v < 0] = 0
                    conv = np.zeros(v.shape, bool)
                    if 'cp' in have and 'mucape' in have:   # convective: most of the total from the convection scheme, with instability (a model diagnosis)
                        c = (Dz['cp'][i] - Dz['cp'][j]) * 1000.0; conv = (c >= 0.5 * np.maximum(v, 1e-6)) & (np.nan_to_num(Dz['mucape'][i]) >= 300) & (v >= 1)
                    F.append(smooth(v)); TY.append((Dz['ptype'][i], conv))
                else:
                    F.append(smooth(Dz['tcc'][i]))
            FL = [flow(F[k], F[k + 1]) for k in range(n - 1)]
            frames = [(run + dt.timedelta(hours=s - h), run + dt.timedelta(hours=s)) for s in ends] if kind == 'precip' else \
                     [(run + dt.timedelta(hours=s), run + dt.timedelta(hours=s)) for s in ends]
            t0, t1 = (frames[0][0], frames[-1][1]) if kind == 'precip' else (frames[0][1], frames[-1][1])
            unc_from = next((k for k, f in enumerate(frames) if (f[1] - frames[0][0]).total_seconds() > 7 * 86400), None) if per == '14d' else None
            top = {}
            for L in langs:
                top[L] = []
                for k in range(n):
                    pnl = panels(L, kind, per, h, run, res, t0, t1, frames, k, unc_from); o = ovl[L]
                    al = pnl[..., 3:4].astype(np.float32) / 255   # the borders/cities layer under the panels, merged once: premultiplied RGBA
                    oa = o[..., 3:4].astype(np.float32) / 255; orgb = o[..., :3].astype(np.float32) * oa
                    rgb = pnl[..., :3].astype(np.float32) + orgb * (1 - al); aa = al + oa * (1 - al)
                    top[L].append(np.dstack([np.clip(rgb, 0, 255), np.clip(aa * 255, 0, 255)]).astype(np.uint8))
            CTX = dict(F=F, FL=FL, types=TY, kind=kind, h=h, M=M, lon=Dz['lon'], lat=Dz['lat'], base=base, top=top, langs=langs)
            hold = PER[per]['hold']; total = (n - 1) * hold + 2.0; nf = int(round(total * FPS))
            jobs = []
            for f in range(nf):
                pos = min(n - 1, f / FPS / hold); k = min(n - 1, int(pos)); jobs.append((k, pos - k if k < n - 1 else 0.0))
            procs = {L: subprocess.Popen(['ffmpeg', '-y', '-loglevel', 'error', '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-s', f'{W}x{H}', '-r', str(FPS), '-i', '-',
                                          '-c:v', 'libx264', '-preset', 'veryfast', '-crf', '20', '-pix_fmt', 'yuv420p', '-movflags', '+faststart',
                                          str(out / f'{kind}_{per}_{L}.part.mp4')], stdin=subprocess.PIPE) for L in langs}
            tx0, tx1, ty = 56, W - 56, 990; span = (t1 - t0).total_seconds()
            # the time on the track: the real step times at the anchors, linear between them
            anchors = [frames[k][1] for k in range(n)]
            with mp.get_context('fork').Pool(a.workers) as pool:
                for f, (imgs, near) in enumerate(pool.imap(render_frame, jobs, chunksize=4)):
                    k, q = jobs[f]; tt = anchors[k] + (anchors[k + 1] - anchors[k]) * q if k + 1 < n else anchors[k]
                    x = tx0 + (tt - t0).total_seconds() / span * (tx1 - tx0)
                    for L, im in zip(langs, imgs):
                        cv2.rectangle(im, (tx0, ty - 4), (int(x), ty + 4), (25, 117, 172), -1, cv2.LINE_AA)
                        cv2.circle(im, (int(x), ty), 11, (255, 255, 255), -1, cv2.LINE_AA); cv2.circle(im, (int(x), ty), 8, (20, 35, 58), -1, cv2.LINE_AA)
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
