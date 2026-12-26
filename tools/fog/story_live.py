"""Osmon «Qor va tuman · hozir» — a vertical story (1080×1920) of what is OBSERVED now (the owner, 26.12.2026 12:31: «сблизить карту и
показать, в каких регионах идёт снег — в таком формате, только цвета поменять»).

Scenes: the whole country (tilted relief map, the gold border) → the camera flies to each region where an airport (METAR) or an Uzhydromet
station (SYNOP) reports snow / fog / freezing rain now (the worst first, at most 4): the region lights up in the phenomenon's colour, snow
falls / fog drifts inside it, a card says what is observed and where → back to the country. Our own palette (deep teal night, gold border,
lavender snow, warm silver fog), not anyone else's look. Observations only; the region is lit because a point in it reports the phenomenon
(the card names that point), not because the whole region was measured.

  python story_live.py OUT [--hours 3]      → OUT/story_uz.mp4, OUT/story.json (captions uz / ru), stills
"""
import argparse, datetime as dt, json, math, pathlib, subprocess, sys
import numpy as np

HERE = pathlib.Path(__file__).resolve().parent; ROOT = HERE.parents[1]
sys.path[:0] = [str(HERE), str(ROOT / 'tools' / 'radar'), str(ROOT / 'tools' / 'osmon')]
import obs_live as OL, fog_now as FN
import render as R
import render_arctic as A
import cairocffi as cairo
import cv2
from matplotlib.path import Path as MPath

SW, SH, FPS, TZ = 1080, 1920, 30, 5
K = 2.5                                   # the base map: R.Map pixels × K
BW, BH = int(R.W * K), int(R.H * K)
hexc = FN.hexc
LAND, SEA = hexc('#10232C'), hexc('#071319')
GOLD = hexc('#E8B84B')
COL = {'snow': hexc('#B9A6FF'), 'fog': hexc('#EDE6D8'), 'mist': hexc('#A9B6C3'), 'frz': hexc('#FF6B6B')}
WORD = {'uz': {'snow': 'Qor', 'fog': 'Tuman', 'mist': 'G‘ubor', 'frz': 'Muzli yomg‘ir'}, 'ru': {'snow': 'Снег', 'fog': 'Туман', 'mist': 'Дымка', 'frz': 'Ледяной дождь'}}
RANK = {'frz': 0, 'fog': 1, 'snow': 2, 'mist': 3}
MOUNTAIN = {'38818', '38816'}   # Akrabat, Minchukur: high stations (their «fog» is the cloud on the mountain)


def rgba(draw, w, h):
    S = cairo.ImageSurface(cairo.FORMAT_ARGB32, w, h); c = cairo.Context(S); draw(c); S.flush()
    a = np.frombuffer(S.get_data(), np.uint8).reshape(h, w, 4); return np.dstack([a[..., 2], a[..., 1], a[..., 0], a[..., 3]]).copy()


def over(dst, src):   # premultiplied RGBA over RGB
    a = src[..., 3:4].astype(np.float32) / 255; dst[:] = (src[..., :3] + dst * (1 - a)).clip(0, 255).astype(np.uint8)


def veil(dst, alpha, col):
    a = alpha[..., None].astype(np.float32); dst[:] = (np.array(col, np.float32) * 255 * a + dst * (1 - a)).clip(0, 255).astype(np.uint8)


class Base:
    """the whole map once, K× the film engine's map: land, seas, relief, the region lines, the gold border; the region masks"""
    def __init__(self):
        self.M = R.Map(); B = json.load(open(ROOT / 'tools' / 'geo' / 'osmon_borders.json')); Ly = json.load(open(ROOT / 'tools' / 'radar' / 'layers_uz.json'))
        self.B = B; pxk = lambda lon, lat: tuple(np.asarray(v) * K for v in self.M.px(lon, lat))
        self.pxk = pxk
        import os
        cache = os.environ.get('OSMON_STORY_BASE')
        if cache and pathlib.Path(cache).exists():   # the template: the map as drawn before (same projection, same scale)
            self.im = cv2.imread(cache)[..., ::-1].copy(); self._regions(B); print('base: the cached template'); return
        im = np.zeros((BH, BW, 3), np.uint8); im[:] = (np.array(hexc('#EFE8D6')) * 255).astype(np.uint8)
        self.peaks = []
        try:   # the scheme (the owner, 26.12.2026 13:43): flat tints by height, the mountains drawn as peaks — no photographic relief
            import importlib.util as iu
            from scipy.ndimage import map_coordinates, maximum_filter
            sp = iu.spec_from_file_location('tm', ROOT / 'tools' / 'tempmap' / 'make.py'); TM = iu.module_from_spec(sp); sp.loader.exec_module(TM)
            lon, lat, Z = TM.dem()
            gx, gy = np.meshgrid(np.arange(0, BW, 4) + 2, np.arange(0, BH, 4) + 2)
            lo, la = self.M.tr.transform(self.M.X0 + gx.ravel() / K * self.M.s, self.M.Y1 - gy.ravel() / K * self.M.s, direction='INVERSE')
            ii = (np.asarray(la) - lat[0]) / (lat[1] - lat[0]); jj = (np.asarray(lo) - lon[0]) / (lon[1] - lon[0])
            z4 = map_coordinates(Z, [ii, jj], order=1, cval=0).reshape(gy.shape).astype(np.float32)
            zz = cv2.resize(cv2.GaussianBlur(z4, (0, 0), 2), (BW, BH))
            for lim, colr in ((700, '#E6DCC4'), (1400, '#DCCDAE'), (2400, '#CDBB98')):   # flat steps, soft edges
                m = cv2.GaussianBlur((zz > lim).astype(np.float32), (0, 0), 3)[..., None]; im[:] = (im * (1 - m) + np.array(hexc(colr)) * 255 * m).astype(np.uint8)
            mx = maximum_filter(z4, size=17); cand = np.argwhere((z4 == mx) & (z4 > 1500))
            cand = sorted(cand, key=lambda q: -z4[q[0], q[1]]); keep = []
            for y_, x_ in cand:
                X, Y = x_ * 4 + 2, y_ * 4 + 2
                if all((X - a_) ** 2 + (Y - b_) ** 2 > 70 ** 2 for a_, b_, _ in keep): keep.append((X, Y, float(z4[y_, x_])))
                if len(keep) >= 420: break
            self.peaks = keep
        except Exception as e: print('relief unavailable:', e)
        def water(c):
            for g in Ly['water']:
                for poly in (g['coordinates'] if g['type'] == 'MultiPolygon' else [g['coordinates']]):
                    for ring in poly:
                        r = np.asarray(ring); x, y = pxk(r[:, 0], r[:, 1]); c.move_to(x[0], y[0])
                        for p, q in zip(x[1:], y[1:]): c.line_to(p, q)
                        c.close_path()
            c.set_fill_rule(cairo.FILL_RULE_EVEN_ODD); c.set_source_rgb(*hexc('#A9CDE3')); c.fill_preserve(); c.set_source_rgba(0.35, 0.55, 0.70, 0.6); c.set_line_width(2.5); c.stroke()
        over(im, rgba(water, BW, BH))
        def peaks(c):   # a peak: two faces (lit / shaded), a snow cap above 2500 m; the far ones first
            for X, Y, zp in sorted(self.peaks, key=lambda q: q[1]):
                h = 26 + 46 * min(1.0, (zp - 1500) / 3000); w = h * 1.15
                c.move_to(X - w / 2, Y + h * 0.35); c.line_to(X, Y - h * 0.65); c.line_to(X, Y + h * 0.35); c.close_path(); c.set_source_rgb(*hexc('#B49E7C')); c.fill()
                c.move_to(X, Y - h * 0.65); c.line_to(X + w / 2, Y + h * 0.35); c.line_to(X, Y + h * 0.35); c.close_path(); c.set_source_rgb(*hexc('#8E7A5E')); c.fill()
                if zp > 2500:
                    k_ = 0.30 + 0.2 * min(1.0, (zp - 2500) / 2000)
                    c.move_to(X - w / 2 * k_, Y - h * 0.65 + h * k_); c.line_to(X, Y - h * 0.65); c.line_to(X + w / 2 * k_, Y - h * 0.65 + h * k_)
                    c.line_to(X + w * 0.12 * k_, Y - h * 0.65 + h * k_ * 0.8); c.line_to(X - w * 0.05 * k_, Y - h * 0.65 + h * k_ * 1.05); c.close_path(); c.set_source_rgb(1, 1, 1); c.fill()
        if self.peaks: over(im, rgba(peaks, BW, BH))
        def lines(c):
            def seq(L_, col, lw):
                for l in L_:
                    a = np.asarray(l); x, y = pxk(a[:, 0], a[:, 1]); c.move_to(x[0], y[0])
                    for p, q in zip(x[1:], y[1:]): c.line_to(p, q)
                c.set_source_rgba(*col); c.set_line_width(lw); c.set_line_join(cairo.LINE_JOIN_ROUND); c.stroke()
            seq(B['lines']['neighbours'], (0.45, 0.42, 0.38, 0.55), 2.4); seq(B['lines']['adm1'], (0.55, 0.52, 0.47, 0.45), 2.0)
        over(im, rgba(lines, BW, BH))
        over(im, rgba(lambda c: self._gold(c, 9.0, (0.06, 0.10, 0.16)), BW, BH)); over(im, rgba(lambda c: self._gold(c, 6.0), BW, BH))   # gold, a thin dark edge
        self.im = im
        if cache: cv2.imwrite(cache, im[..., ::-1]); print('base: drawn and kept as the template', cache)
        self._regions(B)

    def _regions(self, B):
        # the regions: pixel masks (half size) and their polygons (lon/lat) for the point-in-region test
        self.reg = []
        for r in B['regions']:
            rings = rings_of(r['r'])
            if not rings:   # Tashkent city: no polygon in the set — a disc of ~14 km around its centre
                lo, la = r['c']; ang = np.linspace(0, 2 * np.pi, 48)
                rings = [np.c_[lo + 0.17 * np.cos(ang), la + 0.125 * np.sin(ang)]]
            m = rgba(lambda c, rings=rings: self._fill(c, rings), BW // 2, BH // 2)[..., 3].astype(np.float32) / 255
            self.reg.append(dict(name=r['name'], c=r['c'], mask=m, paths=[MPath(x) for x in rings]))

    def _gold(self, c, lw, col=None):
        for l in self.B['lines']['state']:
            a = np.asarray(l); x, y = self.pxk(a[:, 0], a[:, 1]); c.move_to(x[0], y[0])
            for p, q in zip(x[1:], y[1:]): c.line_to(p, q)
        c.set_source_rgb(*(col or GOLD)); c.set_line_width(lw); c.set_line_join(cairo.LINE_JOIN_ROUND); c.stroke()

    def _fill(self, c, rr):
        for a in rings_of(rr):
            x, y = self.pxk(a[:, 0], a[:, 1]); x, y = x / 2, y / 2; c.move_to(x[0], y[0])
            for p, q in zip(x[1:], y[1:]): c.line_to(p, q)
            c.close_path()
        c.set_source_rgb(1, 1, 1); c.fill()

    def region_of(self, lon, lat):
        for i, r in enumerate(self.reg):   # the city first (it lies inside its region)
            if r['name'].get('en') == 'Tashkent' and any(p.contains_point((lon, lat)) for p in r['paths']): return i
        for i, r in enumerate(self.reg):
            if any(p.contains_point((lon, lat)) for p in r['paths']): return i
        return None


def homography(cx, cy, z, tilt=0.16):
    """base px → screen: scale z about (cx, cy) to the screen point (540, 1010), then a gentle perspective tilt (the top further away)"""
    Aff = np.array([[z, 0, SW / 2 - cx * z], [0, z, 1010 - cy * z], [0, 0, 1]], np.float64)
    src = np.float32([[0, 0], [SW, 0], [SW, SH], [0, SH]]); i = SW * tilt
    dst = np.float32([[i, SH * 0.06], [SW - i, SH * 0.06], [SW + i * 0.3, SH], [-i * 0.3, SH]])
    return cv2.getPerspectiveTransform(src, dst) @ Aff


def rings_of(rr):
    """every ring (n×2) of a polygon or multipolygon, however nested"""
    out = []
    def walk(x):
        if isinstance(x, np.ndarray):
            if x.ndim == 2: out.append(x.astype(float))
            return
        if not x: return
        if isinstance(x[0], (int, float)): return
        if isinstance(x[0][0], (int, float)): out.append(np.asarray(x, float)); return
        for y in x: walk(y)
    walk(rr); return [r for r in out if len(r) >= 3]


def ease(t): return t * t * (3 - 2 * t)


def card(L, top, big, mid, line, accent, note=''):
    def d(c):
        text = R._ctx_text(c)
        text(top, SW / 2, 120, 26, (0.78, 0.86, 0.90), True, 'c')
        text(big, SW / 2, 175, 44, (1, 1, 1), True, 'c')
        c.select_font_face('Inter', cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_BOLD); fs = 112
        while True:
            c.set_font_size(fs)
            if c.text_extents(mid)[4] < SW - 120 or fs < 60: break
            fs -= 6
        text(mid, SW / 2, 330, fs, accent, True, 'c')
        text(line, SW / 2, 395, 30, (0.88, 0.92, 0.95), True, 'c')
        if note: text(note, SW / 2, SH - 300, 22, (0.80, 0.85, 0.90), False, 'c')   # where the observation comes from — small, at the bottom
    return rgba(d, SW, SH)


def foot(L):
    def d(c):
        text = R._ctx_text(c)
        A.rrect(c, SW / 2 - 140, SH - 250, 280, 90, 18); c.set_source_rgba(1, 1, 1, 0.95); c.fill(); A.logo(c, SW / 2, SH - 246, 0.62)
        text('Manba: aeroportlar (METAR), O‘zgidromet stansiyalari (SYNOP)' if L == 'uz' else 'Источник: аэропорты (METAR), станции Узгидромета (SYNOP)', SW / 2, SH - 120, 24, (0.70, 0.78, 0.84), True, 'c')
        text('@osmon_obhavo · @ObHavo_ECMWF_bot', SW / 2, SH - 80, 24, (0.70, 0.78, 0.84), False, 'c')
    return rgba(d, SW, SH)


# ── the weather of the cities (observed now): an icon and the temperature ────────────────────────────────────────────────────────────
def city_weather(pts, now, loc):
    out = []
    night = loc.hour < 7 or loc.hour >= 18
    for k, lo, la, uz, ru, *_ in R.CENTRES:
        best = None
        for p in pts:
            d = math.hypot((p['lon'] - lo) * math.cos(math.radians(la)), p['lat'] - la) * 111
            if d > 35: continue
            o = OL.frame_obs(p, now)
            if not o or (o.get('temp') is None and o.get('n8') is None and not o['cls']): continue
            key = (p['src'] != 'METAR', d)
            if best is None or key < best[0]: best = (key, p, o)
        if not best: continue
        _, p, o = best; g = {OL.GRP[c] for c in o['cls']}
        kind = 'snow' if 'snow' in g else 'frz' if 'frz' in g else 'fog' if 'fog' in g else 'mist' if 'mist' in g else \
            None if o.get('n8') is None else ('moon' if night else 'sun') if o['n8'] <= 2 else ('partly_n' if night else 'partly') if o['n8'] <= 5 else 'cloud'
        out.append(dict(k=k, lon=lo, lat=la, uz=uz, ru=ru, kind=kind, temp=o.get('temp')))
    return out


def _cloud(c, x, y, s, col=(0.96, 0.97, 0.99)):
    c.new_path()
    for dx, dy, r in ((-0.45, 0.10, 0.36), (0.0, -0.12, 0.48), (0.48, 0.10, 0.34)): c.new_sub_path(); c.arc(x + dx * s, y + dy * s, r * s, 0, 6.283)
    c.rectangle(x - 0.45 * s, y + 0.02 * s, 0.93 * s, 0.42 * s); c.set_source_rgb(*col); c.fill()


def icon(c, kind, x, y, s=30):
    if kind in ('sun', 'partly', 'mist'):
        sx, sy = (x - 0.25 * s, y - 0.25 * s) if kind == 'partly' else (x, y)
        c.set_source_rgb(1.0, 0.80, 0.20)
        for i in range(8):
            a = i * math.pi / 4; c.move_to(sx + math.cos(a) * 0.42 * s, sy + math.sin(a) * 0.42 * s); c.line_to(sx + math.cos(a) * 0.62 * s, sy + math.sin(a) * 0.62 * s)
        c.set_line_width(0.09 * s); c.set_line_cap(cairo.LINE_CAP_ROUND); c.stroke()
        c.new_path(); c.arc(sx, sy, 0.32 * s, 0, 6.283); c.fill()
    if kind in ('moon', 'partly_n'):
        mx, my = (x - 0.25 * s, y - 0.25 * s) if kind == 'partly_n' else (x, y)
        c.new_path(); c.arc(mx, my, 0.40 * s, 0, 6.283); c.set_source_rgb(0.98, 0.93, 0.70); c.fill()
        c.new_path(); c.arc(mx + 0.18 * s, my - 0.12 * s, 0.34 * s, 0, 6.283); c.set_source_rgb(0.10, 0.14, 0.22); c.fill()
    if kind in ('partly', 'partly_n'): _cloud(c, x + 0.12 * s, y + 0.12 * s, 0.75 * s)
    if kind in ('cloud', 'snow', 'frz'): _cloud(c, x, y - 0.12 * s, 0.85 * s, (0.86, 0.89, 0.93) if kind != 'cloud' else (0.93, 0.95, 0.97))
    if kind == 'snow':
        c.set_source_rgb(0.80, 0.74, 1.0)
        for fx in (-0.32, 0.0, 0.32):
            cx_, cy_ = x + fx * s, y + 0.50 * s
            for i in range(3):
                a = i * math.pi / 3; c.move_to(cx_ - math.cos(a) * 0.11 * s, cy_ - math.sin(a) * 0.11 * s); c.line_to(cx_ + math.cos(a) * 0.11 * s, cy_ + math.sin(a) * 0.11 * s)
        c.set_line_width(0.06 * s); c.stroke()
    if kind == 'frz':
        c.set_source_rgb(1.0, 0.45, 0.45)
        for fx in (-0.3, 0.0, 0.3): c.move_to(x + fx * s, y + 0.38 * s); c.line_to(x + fx * s - 0.08 * s, y + 0.62 * s)
        c.set_line_width(0.07 * s); c.stroke()
    if kind in ('fog', 'mist'):
        c.set_source_rgb(0.90, 0.92, 0.95) if kind == 'fog' else c.set_source_rgba(0.90, 0.92, 0.95, 0.85)
        for i, w in enumerate((0.9, 0.7, 0.9)): yy = y + (0.05 if kind == 'mist' else -0.25) * s + i * 0.24 * s; c.move_to(x - w / 2 * s, yy); c.line_to(x + w / 2 * s, yy)
        c.set_line_width(0.10 * s); c.set_line_cap(cairo.LINE_CAP_ROUND); c.stroke()


def city_layer(L, cw, Hm, zoomed, tt=0.0):
    """the cities on the screen: a dark pill with the icon, the temperature and (zoomed in) the name"""
    def d(c):
        text = R._ctx_text(c); boxes = []
        for w in cw:
            bx, by = w['bx'], w['by']; v = Hm @ np.array([bx, by, 1.0]); x, y = v[0] / v[2], v[1] / v[2]
            if not (40 < x < SW - 40 and 470 < y < SH - 330): continue
            t = '' if w['temp'] is None else ('+' if round(w['temp']) > 0 else '−' if round(w['temp']) < 0 else '') + f"{abs(round(w['temp']))}°"
            nm = (w['uz'] if L == 'uz' else w['ru']) if zoomed else ''
            c.select_font_face('Inter', cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_BOLD); c.set_font_size(30); tw = c.text_extents(t)[4]
            c.set_font_size(22); nw = c.text_extents(nm)[4] if nm else 0
            wd = 16 + (44 if w['kind'] else 0) + tw + (12 + nw if nm else 0) + 16; hh = 58
            b = (x - wd / 2, y - hh / 2, x + wd / 2, y + hh / 2)
            if any(not (b[2] < q[0] or b[0] > q[2] or b[3] < q[1] or b[1] > q[3]) for q in boxes): continue
            boxes.append(b); A.rrect(c, b[0], b[1], wd, hh, 29); c.set_source_rgba(0.05, 0.09, 0.15, 0.78); c.fill()
            xx = b[0] + 16
            if w['kind'] in ('sun', 'partly'):   # the sun: a warm glow that breathes and rays that turn slowly (clear and bright)
                gx_, gy_ = (xx + 20, y) if w['kind'] == 'sun' else (xx + 12, y - 8); rr = 46 + 6 * math.sin(tt * 2.2 + bx * 0.01)
                gl = cairo.RadialGradient(gx_, gy_, 4, gx_, gy_, rr); gl.add_color_stop_rgba(0, 1.0, 0.86, 0.35, 0.65); gl.add_color_stop_rgba(1, 1.0, 0.80, 0.20, 0.0)
                c.new_path(); c.arc(gx_, gy_, rr, 0, 6.283); c.set_source(gl); c.fill()
                c.save(); c.translate(gx_, gy_); c.rotate(tt * 0.6); c.translate(-gx_, -gy_); icon(c, w['kind'], xx + 20, y, 34); c.restore()
            elif w['kind']: icon(c, w['kind'], xx + 20, y, 34)
            if w['kind']: xx += 44
            text(t, xx, y + 11, 30, (1, 1, 1), True); xx += tw + 12
            if nm: text(nm, xx, y + 8, 22, (0.85, 0.90, 0.95), True)
    return rgba(d, SW, SH)


def _puff(c, x, y, w, top, bottom, alpha=1.0):
    """a drawn cloud: overlapping puffs, a lighter top and a shaded underside, its soft shadow on the ground"""
    sh = cairo.RadialGradient(x, y + 0.75 * w, 2, x, y + 0.75 * w, 0.6 * w); sh.add_color_stop_rgba(0, 0.20, 0.22, 0.28, 0.22 * alpha); sh.add_color_stop_rgba(1, 0.20, 0.22, 0.28, 0)
    c.save(); c.translate(x, y + 0.75 * w); c.scale(1, 0.35); c.translate(-x, -(y + 0.75 * w)); c.new_path(); c.arc(x, y + 0.75 * w, 0.6 * w, 0, 6.283); c.set_source(sh); c.fill(); c.restore()
    P = [(-0.38, 0.05, 0.26), (-0.14, -0.14, 0.34), (0.16, -0.10, 0.30), (0.38, 0.06, 0.24), (0.0, 0.08, 0.30)]
    c.new_path()
    for dx, dy, r in P: c.new_sub_path(); c.arc(x + dx * w, y + dy * w, r * w, 0, 6.283)
    g = cairo.LinearGradient(0, y - 0.45 * w, 0, y + 0.35 * w); g.add_color_stop_rgba(0, *top, alpha); g.add_color_stop_rgba(1, *bottom, alpha)
    c.set_source(g); c.fill()   # one silhouette: no outlines between the puffs


def weather_layer(items, tt):
    """over each lit region: snow — a cloud above the valley and snow falling from it to the ground; fog — a low cloud lying in the valley,
    its bands drifting; mist — a thin veil of the same"""
    def d(c):
        for cx, cy, size, allg, ri in items:
            w = size * 0.62
            if 'fog' in allg or (allg == ['mist']):
                k_ = 1.0 if 'fog' in allg else 0.55
                for j in range(4):   # the bands lie on the ground and drift
                    yy = cy + (j - 1.5) * w * 0.10; ph = math.sin(tt * 0.5 + j * 1.7) * w * 0.10; ww = w * (1.25 - 0.12 * abs(j - 1.5))
                    c.new_path(); A.rrect(c, cx - ww / 2 + ph, yy - w * 0.035, ww, w * 0.07, w * 0.035); c.set_source_rgba(0.97, 0.98, 1.0, 0.78 * k_); c.fill()
                _puff(c, cx + math.sin(tt * 0.3) * w * 0.05, cy - w * 0.16, w * 0.95, (0.97, 0.98, 1.0), (0.80, 0.84, 0.90), 0.82 * k_)
            if 'snow' in allg:
                ycl = cy - w * 0.55; yg = cy + w * 0.05; D = yg - ycl
                rng = np.random.default_rng(ri)
                xs0 = rng.random(140) * w * 0.85 - w * 0.42; ph0 = rng.random(140); v = 0.30 + rng.random(140) * 0.25; r0 = 2.2 + rng.random(140) * 2.2
                for x0, p0, vv, rr in zip(xs0, ph0, v, r0):
                    q = (p0 + tt * vv) % 1.0; y = ycl + q * D; x = cx + x0 + math.sin(tt * 1.5 + p0 * 9) * 6
                    a = min(1.0, q * 6) * min(1.0, (1 - q) * 5)
                    c.new_path(); c.arc(x, y, rr, 0, 6.283); c.set_source_rgba(1, 1, 1, a); c.fill_preserve(); c.set_source_rgba(0.42, 0.36, 0.70, 0.75 * a); c.set_line_width(1.1); c.stroke()
                _puff(c, cx + math.sin(tt * 0.4) * w * 0.04, ycl - w * 0.05, w, (0.93, 0.94, 0.97), (0.66, 0.70, 0.79), 0.96)
    return rgba(d, SW, SH)


def main():
    ap = argparse.ArgumentParser(); ap.add_argument('out'); ap.add_argument('--hours', type=int, default=3); ap.add_argument('--lang', default='uz')
    a = ap.parse_args(); out = pathlib.Path(a.out); out.mkdir(parents=True, exist_ok=True); L = a.lang
    utc, pts = OL.collect(max(3, a.hours))
    lastm = max((FN.P_(o['time']) for p in pts if p['src'] == 'METAR' for o in p['rep']), default=utc)
    now = lastm.replace(minute=0 if lastm.minute < 30 else 30, second=0, microsecond=0); loc = now + dt.timedelta(hours=TZ)
    Bm = Base()
    # what is observed now, per region: the worst phenomenon, its point, the visibility
    regs = {}
    seen = []
    # the freshest word wins: a region whose airport reported in this half hour does not take an older (≥ 90 min) station report
    fresh_regions = {Bm.region_of(p['lon'], p['lat']) for p in pts if p['src'] == 'METAR' and not p.get('neigh') and OL.frame_obs(p, now)}
    for p in pts:
        o = OL.frame_obs(p, now)
        if not o or not o['cls']: continue
        if p['src'] == 'SYNOP' and FN.P_(o['time']) < now - dt.timedelta(minutes=90) and Bm.region_of(p['lon'], p['lat']) in fresh_regions: continue
        if p['id'] in MOUNTAIN and set(o['cls']) <= {'fog', 'fogd', 'mist'}:   # a high station in fog = in the cloud on the mountain, not fog in the valley
            seen.append((p, dict(o, cls=[], mountain=True))); continue
        seen.append((p, o)); g = sorted({OL.GRP[k] for k in o['cls']}, key=RANK.get)[0]
        ri = None if p.get('neigh') else Bm.region_of(p['lon'], p['lat'])
        if p.get('neigh'):   # a neighbour's city: a disc of ~35 km around its airport, named after the city
            X, Y = (float(v) for v in Bm.pxk(p['lon'], p['lat']))
            if not (0 < X < BW and 0 < Y < BH): continue
            def disc(c, X=X, Y=Y): c.arc(X / 2, Y / 2, 0.30 / 360 * 2 * math.pi * 6371000 / Bm.M.s * K / 2 * math.cos(math.radians(p['lat'])) if False else 34000 / Bm.M.s * K / 2, 0, 6.283); c.set_source_rgb(1, 1, 1); c.fill()
            m = rgba(disc, BW // 2, BH // 2)[..., 3].astype(np.float32) / 255
            Bm.reg.append(dict(name={'uz': p['uz'], 'ru': p['ru']}, c=[p['lon'], p['lat']], mask=m, paths=[])); ri = len(Bm.reg) - 1
        if ri is None: continue
        cur = regs.get(ri)
        if cur is None or (RANK[g], o.get('vis') or 1e9) < (RANK[cur['g']], cur['o'].get('vis') or 1e9):
            regs[ri] = dict(g=g, p=p, o=o, all=sorted({OL.GRP[k] for k in o['cls']} | (set(cur['all']) if cur else set()), key=RANK.get))
        else: cur['all'] = sorted(set(cur['all']) | {OL.GRP[k] for k in o['cls']}, key=RANK.get)
    for ri, r in regs.items():
        past = [OL.frame_obs(r['p'], now - dt.timedelta(minutes=m_)) for m_ in (60, 90)]
        r['onset'] = all(not o_ or r['g'] not in {OL.GRP[k] for k in o_['cls']} for o_ in past)
    order = sorted([ri for ri in regs if regs[ri]['g'] != 'mist'], key=lambda ri: (RANK[regs[ri]['g']], regs[ri]['o'].get('vis') or 1e9))[:4]
    # the cameras (base px): the country, then each region
    xs_, ys_ = Bm.pxk(np.array([56.0, 73.2]), np.array([37.2, 45.6])); C0 = (float(np.mean(xs_)), float(np.mean(ys_)) + 60, SW / (xs_[1] - xs_[0]) * 1.02)
    cams = [C0]
    for ri in order:
        m = Bm.reg[ri]['mask']; yy, xx = np.nonzero(m > 0.5); x0, x1, y0, y1 = xx.min() * 2, xx.max() * 2, yy.min() * 2, yy.max() * 2
        z = min((SW - 140) / max(60, x1 - x0), 900 / max(60, y1 - y0), 3.2 * C0[2] * 2); cams.append(((x0 + x1) / 2, (y0 + y1) / 2, max(z, C0[2] * 1.6)))
    cams.append(C0)
    # the scenes: (camera from, camera to, seconds, the region index lit or None)
    scenes = [(0, 0, 3.0, None)] + [(i, i + 1, 4.6, order[i]) for i in range(len(order))] + [(len(order), len(order) + 1, 3.4, 'all')]
    rng = np.random.default_rng(3)
    LAYERS = [(rng.random(n) * SW, rng.random(n) * SH, v + rng.random(n) * dv, sz, al, bl) for n, v, dv, sz, al, bl in
              ((5200, 55, 30, 1, 0.55, 0.5), (1800, 130, 60, 3, 0.85, 0.8), (260, 300, 120, 7, 0.95, 1.8))]
    CW = city_weather(pts, now, loc)
    for p in pts:   # the neighbours' cities (their airports) with their own weather
        if not p.get('neigh'): continue
        o_ = OL.frame_obs(p, now)
        if not o_ or (o_.get('temp') is None and o_.get('n8') is None): continue
        g_ = {OL.GRP[k] for k in o_['cls']}; night = loc.hour < 7 or loc.hour >= 18
        kind = 'snow' if 'snow' in g_ else 'frz' if 'frz' in g_ else 'fog' if 'fog' in g_ else 'mist' if 'mist' in g_ else None if o_.get('n8') is None else \
            ('moon' if night else 'sun') if o_['n8'] <= 2 else ('partly_n' if night else 'partly') if o_['n8'] <= 5 else 'cloud'
        CW.append(dict(k=p['id'], lon=p['lon'], lat=p['lat'], uz=p['uz'], ru=p['ru'], kind=kind, temp=o_.get('temp')))
    for w in CW: w['bx'], w['by'] = (float(v) for v in Bm.pxk(w['lon'], w['lat']))
    from fog_cine import noise
    tex = noise(SW * 2, SH, 13).astype(np.float32)
    F = foot(L); MON = R.MON
    dstr = (f"{loc.day}-{MON['uz'][loc.month - 1].upper()}, {FN.WD['uz'][loc.weekday()].upper()} · {loc:%H:%M}" if L == 'uz' else f"{loc.day} {MON['ru'][loc.month - 1].upper()}, {loc:%H:%M}")
    cards = {}
    def card_of(si):
        if si in cards: return cards[si]
        lit = scenes[si][3]
        if lit is None:
            nsnow = sum(1 for ri in regs if 'snow' in regs[ri]['all']); nfog = sum(1 for ri in regs if 'fog' in regs[ri]['all'])
            mid = ('Qor va tuman' if L == 'uz' else 'Снег и туман') if (nsnow and nfog) else WORD[L]['snow'] if nsnow else WORD[L]['fog'] if nfog else ('Qor va tuman yo‘q' if L == 'uz' else 'Снега и тумана нет')
            line = (f"{nsnow + nfog} ta viloyatda kuzatilmoqda" if L == 'uz' else f"наблюдается в {nsnow + nfog} регионах") if (nsnow or nfog) else ''
            cards[si] = card(L, dstr, ('Hozir' if L == 'uz' else 'Сейчас'), mid, line, GOLD)
        elif lit == 'all':
            cards[si] = card(L, dstr, ('Batafsil — postda' if L == 'uz' else 'Подробно — в посте'), 'osmon ob-havo', ('Har 30 daqiqada yangilanadi' if L == 'uz' else 'Обновляется каждые 30 минут'), GOLD)
        else:
            r = regs[lit]; p, o = r['p'], r['o']; t_ = FN.P_(o['time']) + dt.timedelta(hours=TZ)
            vis = FN.vtxt(o.get('vis'), L) if o.get('vis') is not None and o['vis'] < 10000 else ''
            nm = p[L].replace(' (aeroport)', ' aeroporti').replace(' (аэропорт)', ', аэропорт')
            src = ('aeroporti' if p['src'] == 'METAR' else 'meteostansiyasi') if L == 'uz' else ('аэропорт' if p['src'] == 'METAR' else 'метеостанция')
            nm0 = p[L].replace(' (aeroport)', '').replace(' (аэропорт)', '')
            note = (f"Ma’lumot: {nm0} {src}, {t_:%H:%M}" if L == 'uz' else f"Данные: {src} {nm0}, {t_:%H:%M}")
            line = (('Boshlandi' if L == 'uz' else 'Начался') if r.get('onset') else '')
            mid = WORD[L][r['g']] + (' va ' + WORD[L]['fog'].lower() if (r['g'] == 'snow' and 'fog' in r['all'] and L == 'uz') else ' и ' + WORD[L]['fog'].lower() if (r['g'] == 'snow' and 'fog' in r['all']) else '')
            cards[si] = card(L, dstr, Bm.reg[lit]['name'][L], mid, line, COL[r['g']], note)
        return cards[si]
    mp4 = out / f'story_{L}.mp4'; tmp = out / f'.story_{L}.tmp.mp4'
    pr = subprocess.Popen(['ffmpeg', '-y', '-loglevel', 'error', '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-s', f'{SW}x{SH}', '-r', str(FPS), '-i', '-',
                          '-c:v', 'libx264', '-preset', 'veryfast', '-crf', '21', '-pix_fmt', 'yuv420p', '-movflags', '+faststart', str(tmp)], stdin=subprocess.PIPE)
    f = 0; stills = []
    for si, (ca, cb, secs, lit) in enumerate(scenes):
        n = int(secs * FPS); cardim = card_of(si)
        for j in range(n):
            q = ease(min(1.0, j / (FPS * 1.6)))                    # the flight: the first 1.6 s of the scene
            cx = cams[ca][0] + (cams[cb][0] - cams[ca][0]) * q; cy = cams[ca][1] + (cams[cb][1] - cams[ca][1]) * q
            z = math.exp(math.log(cams[ca][2]) + (math.log(cams[cb][2]) - math.log(cams[ca][2])) * q) * (1 + 0.015 * j / n)
            Hm = homography(cx, cy, z)
            im = cv2.warpPerspective(Bm.im, Hm, (SW, SH), flags=cv2.INTER_LINEAR, borderValue=(int(SEA[2] * 255), int(SEA[1] * 255), int(SEA[0] * 255)))
            im = np.ascontiguousarray(im)
            Hh = Hm @ np.diag([2.0, 2.0, 1.0])                     # the half-size masks
            lits = list(regs) if lit == 'all' else ([lit] if lit is not None else [])
            tt = f / FPS; ov_ = []
            for ri in lits:
                g = regs[ri]['g']; mk = cv2.warpPerspective(Bm.reg[ri]['mask'][::2, ::2].copy(), np.diag([0.5, 0.5, 1.0]) @ Hh @ np.diag([2.0, 2.0, 1.0]), (SW // 2, SH // 2), flags=cv2.INTER_LINEAR)   # quarter mask → half screen
                mm = cv2.moments(mk, binaryImage=False)
                if mm['m00'] < 50: continue
                cx_, cy_ = mm['m10'] / mm['m00'] * 2, mm['m01'] / mm['m00'] * 2; size = math.sqrt(mm['m00']) * 2
                soft = cv2.resize(cv2.GaussianBlur(mk, (0, 0), 6), (SW, SH))
                veil(im, soft * 0.12, COL['snow'] if 'snow' in regs[ri]['all'] else (0.55, 0.60, 0.68))
                ov_.append((cx_, cy_, float(np.clip(size, 160, 520)), regs[ri]['all'], ri))
            if ov_: over(im, weather_layer(ov_, tt))
            over(im, city_layer(L, CW, Hm, z > C0[2] * 1.3, tt))
            # the shades top and bottom (the text sits on them)
            if f == 0:
                gr = np.zeros((SH, SW), np.float32); yv = np.arange(SH)[:, None]
                gr[:] = np.clip((520 - yv) / 520, 0, 1) * 0.92 + np.clip((yv - (SH - 420)) / 420, 0, 1) * 0.88
            veil(im, gr, SEA)
            al = min(1.0, max(0.0, (j - FPS * 1.2) / (FPS * 0.5))) if si > 0 else min(1.0, j / (FPS * 0.6))
            if al > 0:
                ci = cardim.astype(np.float32) * al; over(im, ci.astype(np.uint8))
            over(im, F)
            pr.stdin.write(im.tobytes()); f += 1
            if j == n - 1: cv2.imwrite(str(out / f'story_{si}.png'), im[..., ::-1])
    pr.stdin.close(); pr.wait()
    if pr.returncode == 0: tmp.rename(mp4)
    since = {}
    cap = {Lc: OL.caption(Lc, loc, seen, since, None) for Lc in ('uz', 'ru')}
    def loc6(nm):   # «Farg‘ona viloyati» → «Farg‘ona viloyatida»; a city → «Olmaotada»
        return nm + 'da' if not nm.endswith('viloyati') else nm + 'da'
    NAR = []; t0 = 0.0
    for si, (ca, cb, secs, lit) in enumerate(scenes):
        if lit is None:
            n_ = len([ri for ri in regs if regs[ri]['g'] != 'mist'])
            ns_ = any('snow' in regs[ri]['all'] for ri in regs); nf_ = any('fog' in regs[ri]['all'] for ri in regs)
            what = 'qor va tuman kuzatilmoqda' if (ns_ and nf_) else 'qor yog‘moqda' if ns_ else 'tuman kuzatilmoqda' if nf_ else 'muzli yomg‘ir kuzatilmoqda'
            NAR.append((t0 + 0.4, f"Hozir {n_} ta hududda {what}." if n_ else "Hozir qor va tuman kuzatilmayapti."))
        elif lit == 'all': NAR.append((t0 + 0.6, "Ma’lumotlar har o‘ttiz daqiqada yangilanadi."))
        else:
            r = regs[lit]; nm = Bm.reg[lit]['name']['uz']; g = r['g']
            verb = {'snow': ('qor yog‘a boshladi' if r['onset'] else 'qor yog‘moqda'), 'fog': ('tuman tushdi' if r['onset'] else 'tuman saqlanmoqda'),
                    'frz': 'muzli yomg‘ir yog‘moqda', 'mist': 'g‘ubor kuzatilmoqda'}[g]
            extra = ' va tuman bor' if (g == 'snow' and 'fog' in r['all']) else ''
            NAR.append((t0 + 1.4, f"{loc6(nm)} {verb}{extra}."))
        t0 += secs
    json.dump(dict(now=f'{now:%Y-%m-%dT%H:%MZ}', seconds=round(f / FPS, 1), regions={Bm.reg[ri]['name']['uz']: dict(g=r['g'], all=r['all'], point=r['p']['uz'], vis=r['o'].get('vis'), time=r['o']['time'])
                                                                                       for ri, r in regs.items()}, order=[Bm.reg[ri]['name']['uz'] for ri in order], made=dt.datetime.utcnow().strftime('%Y-%m-%dT%H:%MZ'), onset=[Bm.reg[ri]['name']['uz'] for ri, r in regs.items() if r.get('onset') and r['g'] != 'mist'], caption_one=cap, narration=[dict(t=round(t_, 2), text=x) for t_, x in NAR]),
              open(out / 'story.json', 'w'), ensure_ascii=False, indent=1)
    print('story', mp4, round(f / FPS, 1), 's', [Bm.reg[ri]['name']['uz'] for ri in order])


if __name__ == '__main__':
    main()
