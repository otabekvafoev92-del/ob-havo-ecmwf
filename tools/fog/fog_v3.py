"""Osmon «Tuman va ko‘rinish / Туман и видимость» — version 3 (the owner's brief of 23.12.2026, 08:37).

24 hours in EIGHT 3-hour intervals (08:00–11:00 … 05:00–08:00), time only forward. Each interval's fog field comes from the two model steps
that bound it (ECMWF IFS 0.1°, steps every 3 h): a cell counts as foggy in the interval if the model gives fog risk at its start OR its end
(the lower visibility of the two) — the panel says «possible in the interval», never «all three hours». No minutes are invented: the clock
shows the interval, the field only cross-fades between intervals.

For every interval: the overview of Uzbekistan with the fog → the camera flies to the first region with fog, framed on the FOG CELLS and the
districts they touch (not on the region's centre) → its districts, labelled on the map (the foggy ones bold) → the next region of the same
interval → the next interval. Fog that stays in the same region in the next interval is shown in place (no new zoom). An interval without fog
says so. The information panel sits beside the map (never over it) and changes with the map; the bottom panel shows, per interval, the share of
Uzbekistan under fog risk and the current region's share, with a moving pointer.

Visibility from 2 m T, Td and 10 m wind is an ESTIMATE: it is shown as three levels of fog risk (high / elevated / moderate), not in metres.
Lines: the state, the regions, the districts (only close up; a district edge lying on a region or state border is not drawn twice). No roads.
Drawn in 3840×2160 (vectors, every frame), encoded 1920×1080, 30 fps, H.264, yuv420p.

  python fog_v3.py out --data DIR [--langs ru,uz] [--workers 4]       (DIR = fog_data.py's output)
"""
import argparse, datetime as dt, json, math, os, pathlib, re, subprocess, sys, time
import numpy as np
import cairocffi as cairo

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from fog_video import Geo, LON, LAT, ROOT, NAVY, F, demo_fields   # the same geometry and grid as before

W, H, FPS = 3840, 2160, 30
HIGH = 2000   # m: no fog shown above it (cloud on the slopes)
TOP, BOT, PANEL = 150, 430, 1180            # the navy bar, the bottom panel, the information panel (right) — 4K px
MAPW = W - PANEL                             # the map: x 0 … MAPW, y TOP … H − BOT
RISK = [(200, (0.06, 0.22, 0.52), 0.80), (500, (0.16, 0.45, 0.80), 0.68), (1000, (0.50, 0.76, 0.95), 0.55)]   # upper bound (m), colour, alpha: high, elevated, moderate
TX = {
    'ru': dict(title='Туман и видимость', run='ECMWF IFS 0,1° · прогон {r}', risk='Риск тумана', lv=['высокий', 'повышенный', 'умеренный'],
               dist='Районы с риском тумана', form='Образование', peak='Максимум', diss='Рассеивание', none='В этом интервале туман не ожидается',
               nofog='Туман в ближайшие 24 часа не ожидается', poss='возможен в интервале', share='Доля территории Узбекистана с риском тумана, %', reg='в области',
               src='Источник: ECMWF Open Data, IFS 0,1° · риск тумана — расчётная оценка по температуре, точке росы и ветру · наблюдения: станции Узгидромета (WMO SYNOP) · не официальный прогноз Узгидромета',
               more='и ещё {n}', mon=['января', 'февраля', 'марта', 'апреля', 'мая', 'июня', 'июля', 'августа', 'сентября', 'октября', 'ноября', 'декабря'],
               zone='Зона тумана', until='сохраняется после {t}', intervals='интервалы', now='Наблюдения станций, {t}', fogw='туман', mist='дымка',
               obs='👁 Наблюдения аэропортов и станций, {t}: {s}.', src_obs='наблюдения — аэропорты (METAR) и станции Узгидромета (WMO SYNOP)'),
    'uz': dict(title='Tuman va ko‘rinish', run='ECMWF IFS 0,1° · {r} hisobi', risk='Tuman xavfi', lv=['yuqori', 'oshgan', 'o‘rtacha'],
               dist='Tuman xavfi bor tumanlar', form='Paydo bo‘lishi', peak='Eng kuchli', diss='Tarqalishi', none='Bu oraliqda tuman kutilmaydi',
               nofog='Yaqin 24 soatda tuman kutilmaydi', poss='oraliqda ehtimol', share='O‘zbekiston hududining tuman xavfi bor qismi, %', reg='viloyatda',
               src='Manba: ECMWF Open Data, IFS 0,1° · tuman xavfi — harorat, shudring nuqtasi va shamol bo‘yicha hisoblangan baho · kuzatuvlar: O‘zgidromet stansiyalari (WMO SYNOP) · O‘zgidrometning rasmiy prognozi emas',
               more='va yana {n}', mon=['yanvar', 'fevral', 'mart', 'aprel', 'may', 'iyun', 'iyul', 'avgust', 'sentabr', 'oktabr', 'noyabr', 'dekabr'],
               zone='Tuman hududi', until='{t} dan keyin ham saqlanadi', intervals='oraliqlar', now='Stansiyalar kuzatuvi, {t}', fogw='tuman', mist='g‘ubor',
               obs='👁 Aeroportlar va stansiyalar kuzatuvi, {t}: {s}.', src_obs='kuzatuvlar — aeroportlar (METAR) va O‘zgidromet stansiyalari (WMO SYNOP)'),
}
SHORT = re.compile(r' (viloyati|tumani|shahri|район|область|обл\.|Respublikasi|Республика)$')
ease = lambda x: 0 if x <= 0 else 1 if x >= 1 else x * x * x * (x * (6 * x - 15) + 10)


def log(*a): print(time.strftime('%H:%M:%S'), *a, flush=True)


def level(v): return 0 if v < 200 else 1 if v < 500 else 2 if v < 1000 else None


# ---------------------------------------------------------------- the analysis: intervals × regions × districts
def analyse(G, V, obs=None, Z=None):
    """V: hourly visibility (25 × lat × lon) starting at the period's first hour; only the model's 3-hourly steps (0, 3, … 24) are used.
    obs: the stations' latest reports — where a station SEES fog (visibility < 1000 m), the first interval takes its visibility within 12 km
    (the model often misses valley fog), and the second interval half of it (≤ 1000 m only if it stays under); marked as observed."""
    from scipy.ndimage import label
    S = V[0::3][:9]; Fi = np.minimum(S[:-1], S[1:]).copy()     # 8 intervals: the lower of the two bounding steps
    if Z is not None and Z.ndim == 2: Fi[:, Z > HIGH] = 20000      # above 2000 m (the model's terrain) it is cloud on the mountains, not fog
    for o in (obs or []):
        if o.get('vis') is None or o['vis'] >= 1000: continue
        d = np.hypot((LAT[:, None] - o['lat']) * 111, (LON[None, :] - o['lon']) * 111 * math.cos(math.radians(o['lat'])))
        m = d <= 12; Fi[0][m] = np.minimum(Fi[0][m], max(30, o['vis'])); Fi[1][m] = np.minimum(Fi[1][m], max(30, o['vis']) * 2)
    LO, LA = np.meshgrid(LON, LAT); X, Y = G.P.transform(LO, LA); pts = np.column_stack([X.ravel(), Y.ravel()])
    inside = np.zeros(LO.shape, bool)
    for p in G.uzpaths: inside |= p.contains_points(pts).reshape(LO.shape)
    reg = np.full(LO.shape, -1); dis = np.full(LO.shape, -1)
    for rid, paths in G.paths.items():
        for p in paths: reg[p.contains_points(pts).reshape(LO.shape)] = rid
    for i, paths in enumerate(G.dpaths):
        for p in paths: dis[p.contains_points(pts).reshape(LO.shape)] = i
    I = []
    for k in range(8):
        fog = (Fi[k] < 1000) & inside
        lab, n = label(fog); keep = np.zeros_like(fog)
        for j in range(1, n + 1):
            m = lab == j
            if m.sum() >= 3: keep |= m                                  # single cells are noise, not a fog area
        regs = []
        for rid in range(len(G.regions)):
            m = keep & (reg == rid)
            if m.sum() < 4: continue                                    # ≥ 4 cells (≈ 40 km²) in the region
            ds = {}
            for d in dis[m]:
                if d >= 0: ds[int(d)] = ds.get(int(d), 0) + 1
            lv = min(level(v) for v in Fi[k][m])
            regs.append(dict(r=rid, cells=int(m.sum()), lv=int(lv), districts=[d for d, _ in sorted(ds.items(), key=lambda x: -x[1])],
                             xy=np.column_stack([X[m], Y[m]]).tolist()))
        regs.sort(key=lambda x: -x['cells'])
        I.append(dict(k=k, share=float(100 * keep.sum() / inside.sum()), regions=regs[:3], all=regs, cells={x['r']: x['cells'] for x in regs}))
    # per region over the 24 h: first interval, the interval of most fog, the end of the last one
    life = {}
    for it in I:
        for x in it['regions']:
            L = life.setdefault(x['r'], dict(first=it['k'], last=it['k'], peak=it['k'], pc=0))
            L['last'] = it['k']
            if x['cells'] > L['pc']: L['peak'], L['pc'] = it['k'], x['cells']
    return Fi, I, life


# ---------------------------------------------------------------- the camera
def fit_map(bb, pad=14, minw=95, minh=60):
    x0, y0, x1, y1 = bb; x0 -= pad; x1 += pad; y0 -= pad; y1 += pad
    if x1 - x0 < minw: c = (x0 + x1) / 2; x0, x1 = c - minw / 2, c + minw / 2
    if y1 - y0 < minh: c = (y0 + y1) / 2; y0, y1 = c - minh / 2, c + minh / 2
    mw, mh = MAPW - 140, H - TOP - BOT - 120
    return ((x0 + x1) / 2, (y0 + y1) / 2, min(mw / (x1 - x0), mh / (y1 - y0)))


def cam_region(G, x):
    """framed on the fog cells and the centres of the districts they touch — the fog in the middle, every touched district in view"""
    P = np.array(x['xy'] + [G.districts[d]['c'].tolist() for d in x['districts'][:12]])
    return fit_map((P[:, 0].min(), P[:, 1].min(), P[:, 0].max(), P[:, 1].max()))


def lerp_cam(a, b, f):
    cx = a[0] + (b[0] - a[0]) * f; cy = a[1] + (b[1] - a[1]) * f
    d = math.hypot(b[0] - a[0], b[1] - a[1]); ls = math.log(a[2]) + (math.log(b[2]) - math.log(a[2])) * f
    rise = min(0.8, d * min(a[2], b[2]) / W * 0.45) * math.sin(math.pi * f)
    return (cx, cy, math.exp(ls - rise))


# ---------------------------------------------------------------- the script: segments in time order (time never goes back)
def script(G, I):
    ov = fit_map(G.bb, pad=10); seq = []; cam = ov; cur = None   # cur: the region the camera is on (None = the overview)
    add = lambda dur, **d: seq.append(dict(dur=dur, **d))
    any_fog = any(it['regions'] for it in I)
    add(3.5, kind='hold', cam=ov, k=0, f0=0, f1=0, reg=None, note=None if I[0]['regions'] else ('none' if any_fog else 'nofog'))
    if not any_fog:
        add(3.0, kind='hold', cam=ov, k=7, f0=0, f1=7, reg=None, note='nofog'); return seq, ov
    visited = set()   # each region is zoomed into ONCE: later its fog is followed in place (while the camera is on it) or on the overview
    for it in I:
        k = it['k']; R = it['regions']; here = next((x for x in R if x['r'] == cur), None)
        new = [x for x in R if x['r'] not in visited][:2 if here is None else 1]
        if k > 0:
            if here is not None:                                            # the camera is on a region that still has fog: the time moves on in place
                add(1.5, kind='hold', cam=cam, k=k, f0=k - 1, f1=k, reg=here); add(3.5, kind='hold', cam=cam, k=k, f0=k, f1=k, reg=here)
            else:
                if cur is not None: add(2.0, kind='fly', a=cam, b=ov, k=k, f0=k - 1, f1=k, reg=None); cam = ov; cur = None
                else: add(1.2, kind='hold', cam=ov, k=k, f0=k - 1, f1=k, reg=None)
                add(2.6 if new else (3.2 if R else 2.2), kind='hold', cam=ov, k=k, f0=k, f1=k, reg=None, note=None if R else 'none')
        for x in new:
            c = cam_region(G, x)
            add(2.2 if cur is None else 2.0, kind='fly', a=cam, b=c, k=k, f0=k, f1=k, reg=None)
            add(5.0, kind='hold', cam=c, k=k, f0=k, f1=k, reg=x); cam = c; cur = x['r']; visited.add(x['r'])
    if cur is not None: add(2.2, kind='fly', a=cam, b=ov, k=7, f0=7, f1=7, reg=None)
    add(3.0, kind='hold', cam=ov, k=7, f0=7, f1=7, reg=None, end=True)
    return seq, ov


def frames_of(seq):
    """per frame: camera, field position (float between intervals), interval, region entry, note, pointer (interval + fraction)"""
    out = []; per_k = {}
    for s in seq: per_k[s['k']] = per_k.get(s['k'], 0) + int(round(s['dur'] * FPS))
    done = {}
    for s in seq:
        n = int(round(s['dur'] * FPS))
        for i in range(n):
            f = i / max(1, n - 1); e = ease(f)
            cam = s['cam'] if s['kind'] == 'hold' else lerp_cam(s['a'], s['b'], e)
            fld = s['f0'] + (s['f1'] - s['f0']) * ease(min(1, i / max(1, min(n, FPS) - 1)))   # the field moves within the first second
            ra = 1.0
            if s['reg'] is not None and s['kind'] == 'hold': ra = min(1, i / 12, (n - 1 - i) / 12) if s['dur'] >= 4 else 1.0
            dk = done.get(s['k'], 0); done[s['k']] = dk + 1
            out.append(dict(cam=cam, fld=fld, k=s['k'], reg=s['reg'], ra=max(0.0, ra), note=s.get('note'), ptr=s['k'] + dk / max(1, per_k[s['k']])))
    return out


# ---------------------------------------------------------------- the painter
class Painter:
    def __init__(self, G, Fi, I, life, L, start, run_label, obs=None):
        from shapely.geometry import LineString, MultiLineString
        from shapely.ops import unary_union
        self.G, self.Fi, self.I, self.life, self.L, self.X, self.start, self.run = G, Fi, I, life, L, TX[L], start, run_label
        # the district lines without the parts lying on a region or state border (≤ 1.5 km): every border once
        top = unary_union([LineString(l) for l in G.adm1 + G.state if len(l) > 1]).buffer(1.5)
        inner = MultiLineString([l for l in G.adm2 if len(l) > 1]).difference(top)
        geoms = getattr(inner, 'geoms', [inner])
        self.adm2 = [np.array(g.coords) for g in geoms if g.length > 0.8]
        x0, y0, x1, y1 = G.bb; self.rx = np.arange(x0 - 30, x1 + 30, 1.5); self.ry = np.arange(y1 + 30, y0 - 30, -1.5)
        RX, RY = np.meshgrid(self.rx, self.ry); lo, la = G.P.transform(RX, RY, direction='INVERSE')
        self.fi, self.fj = (la - LAT[0]) / 0.1, (lo - LON[0]) / 0.1
        self.mark = cairo.ImageSurface.create_from_png(str(ROOT / 'assets/brand/horizon/mark.png'))
        self.seal = cairo.ImageSurface.create_from_png(str(ROOT / 'assets/brand/horizon/seal.png'))
        self.cache = {}; self.bcache = {}; self.obs = [o for o in (obs or []) if o.get('vis') is not None and o['vis'] < 5000]
        self.dname = [SHORT.sub('', d['name'][L]) for d in G.districts]
        self.rname = [r['name'][L] for r in G.regions]
        from shapely.geometry import Polygon
        self.rlab = []
        for r in G.regions:
            if r['rings']: big = max(r['rings'], key=lambda a: Polygon(a).area); p = Polygon(big).representative_point(); self.rlab.append((p.x, p.y))
            else: cs = [d['c'] for d in G.districts if d['region'] == r['id']]; self.rlab.append(tuple(np.mean(cs, axis=0)) if cs else (0, 0))

    # times
    def t(self, h): return self.start + dt.timedelta(hours=h)
    def day(self, d): return f"{d.day}-{self.X['mon'][d.month - 1]}" if self.L == 'uz' else f"{d.day} {self.X['mon'][d.month - 1]}"
    def span(self, k):   # «08:00–11:00 · 23 декабря», or both dates across midnight
        a, b = self.t(3 * k), self.t(3 * k + 3)
        return f"{a:%H:%M}–{b:%H:%M} · {self.day(a)}" if a.date() == b.date() else f"{a:%H:%M} {self.day(a)} – {b:%H:%M} {self.day(b)}"

    def fog_bands(self, fld):
        """the risk classes as vector polygons: the log-visibility field, smoothed ×4 by a cubic spline (no new values beyond the grid's), contoured"""
        key = round(fld, 2)
        if key in self.bcache: return self.bcache[key]
        from scipy.ndimage import zoom
        import matplotlib; matplotlib.use('Agg'); import matplotlib.pyplot as plt
        k0 = min(int(math.floor(fld)), 7); k1 = min(k0 + 1, 7); f = fld - k0
        lv = np.log10(self.Fi[k0]) * (1 - f) + np.log10(self.Fi[k1]) * f
        z = 4; lvz = zoom(lv, z, order=3); lo = LON[0] + np.arange(lvz.shape[1]) * 0.1 / z; la = LAT[0] + np.arange(lvz.shape[0]) * 0.1 / z
        fig = plt.figure(); cs = plt.contourf(lo, la, lvz, levels=[-9, math.log10(200), math.log10(500), math.log10(1000)]); plt.close(fig)
        out = []
        for lvl, paths in enumerate(cs.get_paths() if hasattr(cs, 'get_paths') else []):
            polys = paths.to_polygons() if hasattr(paths, 'to_polygons') else []
            out.append([np.column_stack(self.G.P.transform(p[:, 0], p[:, 1])) for p in polys if len(p) > 2])
        if len(self.bcache) > 60: self.bcache.clear()
        self.bcache[key] = out; return out

    def fog_rgba(self, fld):
        key = round(fld, 3)
        if key in self.cache: return self.cache[key]
        from scipy.ndimage import map_coordinates
        k0 = min(int(math.floor(fld)), 7); k1 = min(k0 + 1, 7); f = fld - k0
        lv = np.log10(self.Fi[k0]) * (1 - f) + np.log10(self.Fi[k1]) * f
        lv = map_coordinates(lv, [self.fi, self.fj], order=1, mode='nearest')
        edges = np.log10([200, 500, 1000]); cols = np.array([c for _, c, _ in RISK]); al = np.array([a for _, _, a in RISK])
        k = np.clip(np.searchsorted(edges, lv), 0, 3)
        rgb = cols[np.minimum(k, 2)]; a = np.where(k <= 2, al[np.minimum(k, 2)], 0.0)
        a = np.where((k == 3) & (lv < edges[2] + 0.015), al[2] * (edges[2] + 0.015 - lv) / 0.015, a)   # a one-pixel edge, no blur
        A = (a * 255).astype(np.uint8); out = np.zeros(lv.shape + (4,), np.uint8)
        for c, j in ((0, 2), (1, 1), (2, 0)): out[..., c] = (rgb[..., j] * A).astype(np.uint8)
        out[..., 3] = A; out = np.ascontiguousarray(out)
        if len(self.cache) > 40: self.cache.clear()
        self.cache[key] = out; return out

    def text(self, c, s, x, y, size, bold=False, rgb=(1, 1, 1), align=0, halo=None, a=1.0, maxw=None):
        c.select_font_face(F, cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_BOLD if bold else cairo.FONT_WEIGHT_NORMAL); c.set_font_size(size)
        w = c.text_extents(s)[4]
        if maxw and w > maxw: size = size * maxw / w; c.set_font_size(size); w = maxw
        x0 = x - (w if align == 1 else w / 2 if align == 0.5 else 0)
        if halo: c.move_to(x0, y); c.text_path(s); c.set_source_rgba(*halo, 0.92 * a); c.set_line_width(size * 0.22); c.set_line_join(cairo.LINE_JOIN_ROUND); c.stroke()
        c.move_to(x0, y); c.set_source_rgba(*rgb, a); c.show_text(s); return w

    def wrap(self, c, s, size, maxw, bold=False):
        c.select_font_face(F, cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_BOLD if bold else cairo.FONT_WEIGHT_NORMAL); c.set_font_size(size); out, cur = [], ''
        for wd in s.split(' '):
            t = (cur + ' ' + wd).strip()
            if c.text_extents(t)[4] > maxw and cur: out.append(cur); cur = wd
            else: cur = t
        return out + ([cur] if cur else [])

    def frame(self, fr):
        cx, cy, s = fr['cam']; S = cairo.ImageSurface(cairo.FORMAT_ARGB32, W, H); c = cairo.Context(S)
        mx, my = MAPW / 2, TOP + (H - TOP - BOT) / 2
        sx = lambda x: mx + (x - cx) * s; sy = lambda y: my - (y - cy) * s
        c.set_source_rgb(*getattr(self, 'BG', (0.905, 0.922, 0.937))); c.paint()
        c.save(); c.rectangle(0, TOP, MAPW, H - TOP - BOT); c.clip()
        def path(xy, close=False):
            c.move_to(sx(xy[0, 0]), sy(xy[0, 1]))
            for x, y in xy[1:]: c.line_to(sx(x), sy(y))
            if close: c.close_path()
        for r in self.G.uz: path(r, True)
        c.set_source_rgb(*getattr(self, 'LAND', (0.985, 0.985, 0.98))); c.fill()
        if hasattr(self, 'under'): self.under(c, sx, sy, s)   # v5: the relief
        # the fog (inside Uzbekistan)
        c.save()
        for r in self.G.uz: path(r, True)
        c.clip()
        c.set_fill_rule(cairo.FILL_RULE_EVEN_ODD)
        for lvl, polys in enumerate(self.fog_bands(fr['fld'])):
            if lvl > 2 or not polys: continue
            for p in polys: path(p, True)
            _, col, al = RISK[lvl]; c.set_source_rgba(*col, al); c.fill_preserve()
            if getattr(self, 'SOFT', False):   # a soft veil with a fine edge: light fog stays visible on the light map
                c.set_source_rgba(*col, al * 0.35); c.set_line_width(10); c.set_line_join(cairo.LINE_JOIN_ROUND); c.stroke_preserve()
                c.set_source_rgba(*getattr(self, 'EDGE', col), 0.55 if lvl == 2 else 0.0); c.set_line_width(1.6); c.stroke()
            else: c.new_path()
        c.set_fill_rule(cairo.FILL_RULE_WINDING)
        c.restore()
        km = 1 / s; zr = s / self.ov_s
        if zr > 1.6:   # districts: only close up, one thin line, never over a region or state border
            a = min(1, (zr - 1.6) / 0.8)
            for l in self.adm2: path(l)
            c.set_source_rgba(0.50, 0.55, 0.62, 0.75 * a); c.set_line_width(2.0); c.set_line_join(cairo.LINE_JOIN_ROUND); c.stroke()
        for l in self.G.nb: path(l)
        c.set_source_rgba(0.70, 0.73, 0.77, 1); c.set_line_width(1.6); c.stroke()
        for l in self.G.adm1: path(l)
        c.set_source_rgba(0.33, 0.38, 0.47, 0.95); c.set_line_width(3.0); c.set_line_join(cairo.LINE_JOIN_ROUND); c.stroke()
        for l in self.G.state: path(l)
        c.set_source_rgb(*NAVY); c.set_line_width(4.2); c.set_line_join(cairo.LINE_JOIN_ROUND); c.stroke()
        self.labels(c, sx, sy, km, fr, zr)
        self.stations(c, sx, sy, fr, zr)
        c.restore()
        self.top(c, fr); self.panel(c, fr); self.bottom(c, fr)
        return S

    def stations(self, c, sx, sy, fr, zr=1.0):   # what the stations see now (the first interval): a marker with the visibility
        if fr['k'] > 0 or not self.obs: return
        for o in self.obs:
            x, y = self.G.P.transform(o['lon'], o['lat']); X, Y = sx(x), sy(y)
            if not (30 < X < MAPW - 30 and TOP + 30 < Y < H - BOT - 30): continue
            v = o['vis']; col = RISK[0][1] if v < 200 else RISK[1][1] if v < 500 else (0.42, 0.30, 0.62) if v < 1000 else (0.55, 0.45, 0.70)
            lab = f"{v} м" if v < 1000 and self.L == 'ru' else f"{v} m" if v < 1000 else (f"{v / 1000:.1f} км" if self.L == 'ru' else f"{v / 1000:.1f} km").replace('.', ',')
            fs = 32 if zr <= 1.6 else 38; lab = f"{o[self.L]} {lab}" if zr > 1.6 else lab
            c.new_path(); c.arc(X, Y, 14, 0, 2 * math.pi); c.set_source_rgb(*col); c.fill_preserve(); c.set_source_rgb(1, 1, 1); c.set_line_width(4); c.stroke()
            c.select_font_face(F, cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_BOLD); c.set_font_size(fs); w = c.text_extents(lab)[4]
            lx = X + 22 if X + 22 + w + 22 < MAPW - 10 else X - 22 - w - 22   # near the right edge: the label to the left of the dot
            c.rectangle(lx, Y - fs * 0.8, w + 22, fs * 1.3); c.set_source_rgb(*col); c.fill(); self.text(c, lab, lx + 11, Y + fs * 0.3, fs, True)

    def labels(self, c, sx, sy, km, fr, zr):
        taken = []; it = self.I[fr['k']]
        def put(x, y, name, size, bold, rgb, dot=False):
            c.select_font_face(F, cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_BOLD if bold else cairo.FONT_WEIGHT_NORMAL); c.set_font_size(size)
            w = c.text_extents(name)[4]; bx = (x + 16, y - size * 0.8, x + 22 + w, y + size * 0.3) if dot else (x - w / 2 - 8, y - size * 0.8, x + w / 2 + 8, y + size * 0.3)
            if bx[0] < 20 or bx[2] > MAPW - 20 or bx[1] < TOP + 20 or bx[3] > H - BOT - 20: return
            if any(not (bx[2] < b[0] or bx[0] > b[2] or bx[3] < b[1] or bx[1] > b[3]) for b in taken): return
            taken.append((bx[0] - 10, bx[1] - 8, bx[2] + 10, bx[3] + 8))
            if dot:
                c.new_path(); c.arc(x, y, 8, 0, 2 * math.pi); c.set_source_rgb(1, 1, 1); c.fill_preserve(); c.set_source_rgb(*NAVY); c.set_line_width(3.5); c.stroke()
                self.text(c, name, x + 20, y + size * 0.32, size, bold, rgb=rgb, halo=(1, 1, 1))
            else: self.text(c, name, x, y + size * 0.32, size, bold, rgb=rgb, align=0.5, halo=(1, 1, 1))
        if zr <= 1.6:   # the overview: the 14 regions (those with fog in this interval bold)
            foggy = {x['r'] for x in it['regions']}
            for rid in sorted(range(len(self.rname)), key=lambda r: r not in foggy):
                x, y = self.rlab[rid]; put(sx(x), sy(y), SHORT.sub('', self.rname[rid]), 44 if rid in foggy else 36, rid in foggy, (0.08, 0.14, 0.26) if rid in foggy else (0.33, 0.38, 0.46))
            return
        # close up: the districts (the foggy ones bold), then the settlements (a dot) where there is room
        hot = set(fr['reg']['districts']) if fr['reg'] else set(d for x in it['regions'] for d in x['districts'])
        order = sorted(range(len(self.dname)), key=lambda d: d not in hot)
        for d in order:
            x, y = self.G.districts[d]['c']; X, Y = sx(x), sy(y)
            if not (0 < X < MAPW and TOP < Y < H - BOT): continue
            put(X, Y, self.dname[d], 46 if d in hot else 36, d in hot, (0.06, 0.12, 0.30) if d in hot else (0.40, 0.45, 0.53))
        for p in self.G.places:
            if p['kind'] not in ('capital', 'region_centre') and (zr < 3.0 or p['pop'] < 20000): continue
            put(sx(p['xy'][0]), sy(p['xy'][1]), p['name'][self.L], 34, False, (0.12, 0.17, 0.26), dot=True)

    def top(self, c, fr):
        X = self.X
        c.rectangle(0, 0, W, TOP); c.set_source_rgb(*NAVY); c.fill()
        c.save(); c.translate(40, 22); c.scale(106 / self.mark.get_width(), 106 / self.mark.get_height()); c.set_source_surface(self.mark, 0, 0); c.paint(); c.restore()
        self.text(c, 'osmon', 166, 102, 72, True)
        self.text(c, X['title'], 470, 100, 62, True)
        c.select_font_face(F, cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_BOLD); c.set_font_size(36); dw = c.text_extents(self.run)[4]
        c.rectangle(1240, 44, dw + 44, 62); c.set_source_rgb(0.16, 0.30, 0.50); c.fill(); self.text(c, self.run, 1262, 88, 36, True)
        self.text(c, self.span(fr['k']), W - 50, 100, 62, True, rgb=(1.0, 0.82, 0.61), align=1)

    def panel(self, c, fr):   # the information panel, beside the map
        X, L = self.X, self.L; x0 = MAPW; c.rectangle(x0, TOP, PANEL, H - TOP - BOT); c.set_source_rgb(1, 1, 1); c.fill()
        c.move_to(x0, TOP); c.line_to(x0, H - BOT); c.set_source_rgba(*NAVY, 0.15); c.set_line_width(3); c.stroke()
        x = x0 + 60; y = TOP + 90; w = PANEL - 120; k = fr['k']; it = self.I[k]
        self.text(c, self.span(k), x, y, 44, True, rgb=(0.86, 0.33, 0.13), maxw=w); y += 76
        # the interval's regions: all of them, the current one highlighted
        z = fr['reg']; a = fr['ra'] if z else 1.0
        if not it['regions']:
            for ln in self.wrap(c, X['none'], 48, w, True): self.text(c, ln, x, y + 20, 48, True, rgb=(0.10, 0.15, 0.24)); y += 64
            return
        if z is None and k == 0 and self.obs:   # first: what the stations see now
            t = dt.datetime.fromisoformat(self.obs[0]['time'].replace('Z', '')) + dt.timedelta(hours=5)
            self.text(c, X['now'].format(t=f"{t:%H:%M}").upper(), x, y, 30, True, rgb=(0.40, 0.46, 0.55)); y += 58
            for o in self.obs[:5]:
                v = o['vis']; vs = (f"{v} м" if self.L == 'ru' else f"{v} m") if v < 1000 else (f"{v / 1000:.1f} км" if self.L == 'ru' else f"{v / 1000:.1f} km").replace('.', ',')
                wx = X['fogw'] if o['kind'] == 'fog' else X['mist'] if o['kind'] == 'mist' else ''
                self.text(c, f"{o[self.L]} — {vs}" + (f", {wx}" if wx else ''), x, y, 38, rgb=(0.12, 0.17, 0.26), maxw=w); y += 54
            y += 30
        if z is None:   # the overview: the list of regions with fog in this interval
            self.text(c, X['zone'].upper(), x, y, 30, True, rgb=(0.40, 0.46, 0.55)); y += 64
            for e in it['regions']:
                self.text(c, self.rname[e['r']], x + 60, y, 44, True, rgb=(0.08, 0.14, 0.23), maxw=w - 60)
                c.rectangle(x, y - 34, 38, 38); c.set_source_rgb(*RISK[e['lv']][1]); c.fill(); y += 70
            return
        c.push_group()
        self.text(c, X['zone'].upper(), x, y, 30, True, rgb=(0.40, 0.46, 0.55)); y += 70
        for ln in self.wrap(c, self.rname[z['r']], 58, w, True)[:2]: self.text(c, ln, x, y, 58, True, rgb=(0.08, 0.14, 0.23)); y += 70
        y += 10; c.rectangle(x, y - 38, 52, 44); c.set_source_rgb(*RISK[z['lv']][1]); c.fill()
        self.text(c, f"{X['risk']}: {X['lv'][z['lv']]}", x + 72, y, 44, True, rgb=(0.08, 0.14, 0.23)); y += 54
        self.text(c, X['poss'], x + 72, y, 32, rgb=(0.40, 0.46, 0.55)); y += 78
        self.text(c, X['dist'], x, y, 32, True, rgb=(0.40, 0.46, 0.55)); y += 56
        ds = [self.dname[d] for d in z['districts']]
        txt = ', '.join(ds[:10]) + (' ' + X['more'].format(n=len(ds) - 10) if len(ds) > 10 else '')
        for ln in self.wrap(c, txt, 40, w)[:7]: self.text(c, ln, x, y, 40, rgb=(0.12, 0.17, 0.26)); y += 54
        y += 40; lf = self.life[z['r']]
        hh = lambda kk: f"{self.t(3 * kk):%H:%M}"
        rows = [(X['form'], self.span(lf['first']) if lf['first'] > 0 else f"≤ {hh(0)}"), (X['peak'], self.span(lf['peak'])),
                (X['diss'], (X['until'].format(t=f"{self.t(24):%H:%M} {self.day(self.t(24))}") if lf['last'] == 7 else self.span(lf['last'] + 1).split('–')[0].strip() if lf['last'] < 7 else hh(lf['last'] + 1)))]
        for kname, v in rows:
            self.text(c, kname, x, y, 30, rgb=(0.40, 0.46, 0.55)); y += 50
            self.text(c, v, x, y, 40, True, rgb=(0.08, 0.14, 0.23), maxw=w); y += 70
        c.pop_group_to_source(); c.paint_with_alpha(a)

    def bottom(self, c, fr):   # 3-hour bars: Uzbekistan's share under fog risk; the current region's share inside; the pointer
        X = self.X; y0 = H - BOT; c.rectangle(0, y0, W, BOT); c.set_source_rgb(0.97, 0.975, 0.98); c.fill()
        c.move_to(0, y0); c.line_to(W, y0); c.set_source_rgba(*NAVY, 0.18); c.set_line_width(3); c.stroke()
        # the legend
        self.text(c, X['risk'], 60, y0 + 80, 40, True, rgb=(0.10, 0.15, 0.24))
        for i, (_, col, al) in enumerate(RISK):
            yy = y0 + 150 + i * 72; c.rectangle(60, yy - 40, 70, 46); c.set_source_rgba(*col, al + 0.15); c.fill()
            self.text(c, X['lv'][i], 150, yy, 40, rgb=(0.15, 0.20, 0.30))
        x0, x1 = 620, W - 330; base, topy = y0 + 320, y0 + 110; bw = (x1 - x0) / 8
        self.text(c, X['share'], x0, y0 + 62, 36, True, rgb=(0.25, 0.31, 0.40))
        mx = max(0.5, max(it['share'] for it in self.I) * 1.2)   # the scale follows the day's fog: small shares stay readable
        zr = fr['reg']['r'] if fr['reg'] else None
        for it in self.I:
            k = it['k']; bx = x0 + k * bw
            if k == fr['k']: c.rectangle(bx + 4, topy - 20, bw - 8, base - topy + 20); c.set_source_rgba(1.0, 0.82, 0.61, 0.35); c.fill()
            h = (base - topy) * it['share'] / mx; c.rectangle(bx + 24, base - h, bw - 48, h); c.set_source_rgba(*RISK[1][1], 0.85); c.fill()
            if zr is not None and zr in it['cells']:   # the current region's part of it
                hr = (base - topy) * (100 * it['cells'][zr] / max(1, self.cells_uz)) / mx; c.rectangle(bx + 24, base - hr, bw - 48, hr); c.set_source_rgb(*RISK[0][1]); c.fill()
            self.text(c, f"{it['share']:.1f}".replace('.', ','), bx + bw / 2, base - h - 14, 30, True, rgb=(0.15, 0.20, 0.30), align=0.5)
            self.text(c, f"{self.t(3 * k):%H:%M}", bx, base + 52, 32, rgb=(0.25, 0.31, 0.40), align=0.5)
        self.text(c, f"{self.t(24):%H:%M}", x1, base + 52, 32, rgb=(0.25, 0.31, 0.40), align=0.5)
        c.move_to(x0, base); c.line_to(x1, base); c.set_source_rgba(*NAVY, 0.5); c.set_line_width(3); c.stroke()
        if zr is not None:
            c.select_font_face(F, cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_NORMAL); c.set_font_size(32); lt = f"{self.rname[zr]} — {X['reg']}"; lw = c.text_extents(lt)[4]
            c.rectangle(x1 - lw - 50, y0 + 36, 34, 30); c.set_source_rgb(*RISK[0][1]); c.fill(); self.text(c, lt, x1, y0 + 62, 32, rgb=(0.25, 0.31, 0.40), align=1)
        px = x0 + bw * fr['ptr']; c.move_to(px, topy - 30); c.line_to(px, base + 8); c.set_source_rgb(0.86, 0.33, 0.13); c.set_line_width(6); c.stroke()
        c.new_path(); c.arc(px, topy - 30, 13, 0, 2 * math.pi); c.fill()
        self.text(c, X['src'], x0, H - 16, 24, rgb=(0.40, 0.45, 0.53))
        c.save(); c.translate(W - 290, y0 + 40); c.scale(250 / self.seal.get_width(), 250 / self.seal.get_height()); c.set_source_surface(self.seal, 0, 0); c.paint_with_alpha(0.9); c.restore()


# ---------------------------------------------------------------- the text under the film (ru, uz; the channel: both ≤ 1024)
def texts(G, I, life, start, run_local, obs=None):
    sys.path.insert(0, str(HERE)); import fog_text as T
    e = T.e; out = {}
    t = lambda h: start + dt.timedelta(hours=h)
    for L in ('ru', 'uz'):
        X = TX[L]; dn = [SHORT.sub('', d['name'][L]) for d in G.districts]
        day = lambda d: f"{d.day}-{X['mon'][d.month - 1]}" if L == 'uz' else f"{d.day} {X['mon'][d.month - 1]}"
        head = ('🌫 Туман и видимость · ' + ('утро и день' if start.hour < 14 else 'ночь и утро') + f", {day(start.date())}") if L == 'ru' else \
               ('🌫 Tuman va ko‘rinish · ' + ('ertalab va kunduzi' if start.hour < 14 else 'tun va ertalab') + f", {day(start.date())}")
        full, short = [], []
        for r, lf in sorted(life.items(), key=lambda kv: -kv[1]['pc']):
            ks = [it['k'] for it in I if r in {x['r'] for x in it['regions']}]
            ds = []
            for it in I:
                for x in it['regions']:
                    if x['r'] == r: ds += [d for d in x['districts'] if d not in ds]
            lv = min(x['lv'] for it in I for x in it['regions'] if x['r'] == r)
            a, b = t(3 * ks[0]), t(3 * ks[-1] + 3)
            when = (('весь период' if L == 'ru' else 'butun davr') if ks[0] == 0 and ks[-1] == 7 else f"{a:%H:%M}–{b:%H:%M}") + ('' if len(ks) == ks[-1] - ks[0] + 1 else (' (с перерывами)' if L == 'ru' else ' (uzilishlar bilan)'))
            rn = SHORT.sub('', G.regions[r]['name'][L]) if L == 'uz' else G.regions[r]['name'][L]
            dl = ', '.join(dn[d] for d in ds[:4]) + (f" {X['more'].format(n=len(ds) - 4)}" if len(ds) > 4 else '')
            pk = t(3 * lf['peak'])
            if L == 'ru':
                full.append(f"• {rn}: {dl}. Риск тумана {X['lv'][lv]}, {when}, сильнее всего около {pk:%H:%M}–{t(3 * lf['peak'] + 3):%H:%M}.")
                short.append(f"• {rn} ({', '.join(dn[d] for d in ds[:2])}{' +' + str(len(ds) - 2) if len(ds) > 2 else ''}): {when}, риск {X['lv'][lv]}.")
            else:
                full.append(f"• {rn}: {dl}. Tuman xavfi {X['lv'][lv]}, {when}, eng kuchli {pk:%H:%M}–{t(3 * lf['peak'] + 3):%H:%M} atrofida.")
                short.append(f"• {rn} ({', '.join(dn[d] for d in ds[:2])}{' +' + str(len(ds) - 2) if len(ds) > 2 else ''}): {when}, xavf {X['lv'][lv]}.")
        if not full: full = short = [X['nofog'] + '.']
        ob = [o for o in (obs or []) if o.get('vis') is not None and o['vis'] < 5000][:4]
        if ob:
            tt = dt.datetime.fromisoformat(ob[0]['time'].replace('Z', '')) + dt.timedelta(hours=5)
            vs = lambda v: (f"{v} м" if L == 'ru' else f"{v} m") if v < 1000 else (f"{v / 1000:.1f} км" if L == 'ru' else f"{v / 1000:.1f} km").replace('.', ',')
            line = X['obs'].format(t=f"{tt:%H:%M}", s=', '.join(f"{o[L]} {vs(o['vis'])}" + (f" ({X['fogw'] if o['kind'] == 'fog' else X['mist'] if o['kind'] == 'mist' else ('мгла' if L == 'ru' else 'quruq g‘ubor')})" if o['kind'] else '') for o in ob))
            full = [line] + full; short = [line] + short
        rl = dt.datetime.fromisoformat(run_local) if run_local else None
        src = (f"ECMWF Open Data, IFS 0,1° (прогон {rl.day} {X['mon'][rl.month - 1]} {rl:%H:%M} по Ташкенту); риск тумана — расчётная оценка по температуре, точке росы и ветру; наблюдения — аэропорты (METAR) и станции Узгидромета (WMO SYNOP)" if L == 'ru'
               else f"ECMWF Open Data, IFS 0,1° ({rl.day}-{X['mon'][rl.month - 1]} {rl:%H:%M}, Toshkent vaqti hisobi); tuman xavfi — harorat, shudring nuqtasi va shamol bo‘yicha hisoblangan baho; kuzatuvlar — aeroportlar (METAR) va O‘zgidromet stansiyalari (WMO SYNOP)") if rl else 'demo'
        srs = (f"ECMWF IFS 0,1°, прогон {rl.day} {X['mon'][rl.month - 1]} {rl:%H:%M}; риск тумана — расчётная оценка" if L == 'ru'
               else f"ECMWF IFS 0,1°, {rl.day}-{X['mon'][rl.month - 1]} {rl:%H:%M} hisobi; tuman xavfi — hisoblangan baho") if rl else 'demo'
        period = f"{t(0):%H:%M} {day(t(0).date())} – {t(24):%H:%M} {day(t(24).date())}"
        out[L] = dict(head=head, full=full, short=short, src=src, srs=srs, period=period)
    one = {}
    for L in ('ru', 'uz'):
        o = out[L]
        for n in range(len(o['full']), 0, -1):
            one[L] = f"<b>{e(o['head'])}</b>\n🕒 {e(o['period'])}\n<blockquote>{e(chr(10).join(o['full'][:n]))}</blockquote>\n<blockquote expandable>{e(T.INFO[L].format(src=o['src']))}</blockquote>\n{T.FOOT}"
            if T.tg_len(one[L]) <= 1024: break
    for n in range(3, 0, -1):
        both = '\n\n'.join(f"<b>{e(out[L]['head'])}</b>\n<blockquote>{e(chr(10).join(out[L]['short'][:n]))}</blockquote>" for L in ('uz', 'ru')) + \
               '\n\n<blockquote expandable>' + '\n\n'.join(e(T.INFO[L].format(src=out[L]['srs'])) for L in ('uz', 'ru')) + '</blockquote>\n' + T.FOOT
        if T.tg_len(both) <= 1024: break
    return dict(caption=both, caption_len=T.tg_len(both), caption_one=one, comment={L: dict(head=out[L]['head'], text='\n'.join(out[L]['full'])) for L in out})


# ---------------------------------------------------------------- render
def render(args):
    L, i0, i1, path, data = args
    G = Geo(); V = np.load(data['V']); Z = np.load(data['Z']) if data.get('Z') else None; Fi, I, life = analyse(G, V, data.get('obs'), Z)
    P = Painter(G, Fi, I, life, L, dt.datetime.fromisoformat(data['start']), data['run'][L], data.get('obs'))
    P.cells_uz = data['cells_uz']
    seq, ov = script(G, I); P.ov_s = ov[2]; fr = frames_of(seq)[i0:i1]
    enc = subprocess.Popen(['ffmpeg', '-y', '-v', 'error', '-f', 'rawvideo', '-pix_fmt', 'bgra', '-s', f'{W}x{H}', '-r', str(FPS), '-i', '-',
                            '-vf', 'scale=1920:1080:flags=lanczos,format=yuv420p', '-c:v', 'libx264', '-preset', 'medium', '-crf', '20', '-profile:v', 'high', '-g', '60', '-an',
                            '-color_primaries', 'bt709', '-color_trc', 'bt709', '-colorspace', 'bt709', '-x264-params', 'colorprim=bt709:transfer=bt709:colormatrix=bt709', path],
                           stdin=subprocess.PIPE)
    t0 = time.time()
    for j, f in enumerate(fr):
        S = P.frame(f); S.flush(); enc.stdin.write(bytes(S.get_data()))
        if j % 300 == 0: log(L, i0 + j, f'{(time.time() - t0) / (j + 1):.2f} s/frame')
    enc.stdin.close(); enc.wait(); return path


def main():
    ap = argparse.ArgumentParser(); ap.add_argument('out'); ap.add_argument('--data'); ap.add_argument('--demo', action='store_true')
    ap.add_argument('--langs', default='ru,uz'); ap.add_argument('--workers', type=int, default=2); ap.add_argument('--stills', help='test: frame numbers → PNG'); ap.add_argument('--no-obs', action='store_true')
    a = ap.parse_args(); out = pathlib.Path(a.out).resolve(); out.mkdir(parents=True, exist_ok=True); G = Geo()
    if a.data:
        D = pathlib.Path(a.data); meta = json.load(open(D / 'fog_meta.json')); npz = np.load(D / 'fog_fields.npz'); V = npz['V']; Z = npz['Z'] if 'Z' in npz and npz['Z'].ndim == 2 else None
        start = dt.datetime.fromisoformat(meta['start']); rl = dt.datetime.fromisoformat(meta['run_local'])
    else:
        V = demo_fields(); start = dt.datetime(2026, 12, 23, 18); rl = None; meta = {}; Z = None
    run = {L: TX[L]['run'].format(r=(f"{rl.day}-{TX[L]['mon'][rl.month - 1]} {rl:%H:%M}" if L == 'uz' else f"{rl.day} {TX[L]['mon'][rl.month - 1]} {rl:%H:%M}") if rl else 'DEMO') for L in TX}
    np.save(out / 'V.npy', V)
    obs = []
    if a.data and not a.no_obs:
        try:
            import obs as OB   # the reports up to the period's start (+ 1 h), never later ones
            obs = OB.latest(min(dt.datetime.utcnow(), start - dt.timedelta(hours=4))); log('stations:', len(obs), [(o['ru'], o['vis'], o['ww']) for o in obs[:8]])
        except Exception as e: log('observations unavailable:', e)   # the film is made without them, never with old ones
    Fi, I, life = analyse(G, V, obs, Z)
    if Z is not None: np.save(out / 'Z.npy', Z)
    LO, LA = np.meshgrid(LON, LAT); X, Y = G.P.transform(LO, LA); pts = np.column_stack([X.ravel(), Y.ravel()])
    cells_uz = int(sum(p.contains_points(pts).sum() for p in G.uzpaths))
    for it in I: log('interval', it['k'], f"{it['share']:.2f}%", [(G.regions[x['r']]['name']['ru'], x['cells'], x['lv'], len(x['districts'])) for x in it['regions']])
    seq, _ = script(G, I); frames = frames_of(seq); n = len(frames); log(n, 'frames', round(n / FPS, 1), 's')
    data = dict(V=str(out / 'V.npy'), Z=str(out / 'Z.npy') if Z is not None else None, start=start.isoformat(), run=run, cells_uz=cells_uz, obs=obs)
    if a.stills:
        for L in a.langs.split(','):
            P = Painter(G, Fi, I, life, L, start, run[L], obs); P.cells_uz = cells_uz; P.ov_s = script(G, I)[1][2]
            for k in map(int, a.stills.split(',')):
                if k < n: P.frame(frames[k]).write_to_png(str(out / f'still_{L}_{k:04d}.png'))
        return
    info = texts(G, I, life, start, meta.get('run_local'), obs)
    files = {}
    fog = any(it['regions'] for it in I)
    if fog:
        from multiprocessing import Pool
        for L in a.langs.split(','):
            k = a.workers; cut = [n * i // k for i in range(k + 1)]; parts = [str(out / f'part_{L}_{i}.mp4') for i in range(k)]
            with Pool(k) as pool: pool.map(render, [(L, cut[i], cut[i + 1], parts[i], data) for i in range(k)])
            (out / 'list.txt').write_text(''.join(f"file '{p}'\n" for p in parts))
            name = f'fog_{L}.mp4'
            subprocess.run(['ffmpeg', '-y', '-v', 'error', '-f', 'concat', '-safe', '0', '-i', str(out / 'list.txt'), '-c', 'copy', '-movflags', '+faststart', str(out / name)], check=True)
            for p in parts: os.remove(p)
            files[L] = name; log('done', L, (out / name).stat().st_size // 1024, 'KB')
        (out / 'list.txt').unlink(missing_ok=True)
    (out / 'V.npy').unlink(missing_ok=True); (out / 'Z.npy').unlink(missing_ok=True)
    slot = 'am' if start.hour < 14 else 'pm'
    zones = [dict(regions=[G.regions[r]['name']['ru']], first=lf['first'], peak=lf['peak'], last=lf['last']) for r, lf in life.items()]
    json.dump(dict(info, key=f"{start:%Y-%m-%d}_{slot}", slot=slot, start=start.isoformat(timespec='minutes'), demo=not a.data, fog=fog, files=files, zones=zones, version=3, obs=obs,
                   run=meta.get('run'), run_local=meta.get('run_local'), method=meta.get('method'), made=dt.datetime.utcnow().strftime('%Y-%m-%dT%H:%MZ')),
              open(out / 'fog.json', 'w'), ensure_ascii=False, indent=1)


if __name__ == '__main__':
    main()
