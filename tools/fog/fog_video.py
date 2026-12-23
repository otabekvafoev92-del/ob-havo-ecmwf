"""Osmon «Tuman va ko‘rinish / Туман и видимость» — the fog video: Uzbekistan → each fog zone (camera to the zone itself, zoom by its size) → back.

Drawn as vectors in 3840×2160 every frame (the map is re-drawn at every zoom, never an enlarged picture), encoded to Full HD 1920×1080, 60 fps.
Geometry: tools/geo (one consistent set: state, regions, districts fitted to the regions; GeoNames settlements; OSM main roads).
Fog: the visibility field (m) on its own grid (0.1°), drawn as a soft semi-transparent field in the 4 classes of the legend, clipped to the country:
    500–999 m light blue · 200–499 m blue · 50–199 m deep blue · < 50 m dark blue.  No class is drawn finer than the data grid.

  python fog_video.py out --data DIR [--langs ru,uz] [--workers 4]   ← the forecast: DIR = fog_data.py's output (ECMWF IFS 0.1°)
  python fog_video.py out --demo                                     ← invented zones, marked «DEMO» on every frame
Real data: the run's time is on every frame and in the caption; a calculated visibility is called a fog-risk ESTIMATE. No fog → no film:
fog.json says fog=false and carries a short text for the channel.
"""
import argparse, datetime as dt, json, math, os, pathlib, subprocess, sys, time
import numpy as np
import cairocffi as cairo

HERE = pathlib.Path(__file__).resolve().parent
ROOT = HERE.parents[1]
GEO = ROOT / 'tools' / 'geo'
W, H, FPS = 3840, 2160, 60
TOP, BOT = 150, 250                       # the navy bar, the timeline band (4K px)
F = 'Inter'
NAVY = (0.078, 0.137, 0.227)
CLS = [(50, (0.05, 0.20, 0.48)), (200, (0.13, 0.42, 0.78)), (500, (0.36, 0.66, 0.91)), (1000, (0.68, 0.86, 0.97))]   # upper bound (m), colour
TX = {
    'ru': dict(title='Туман и видимость', demo='ДЕМО · условные данные', zone='Зона тумана', dist='Районы', places='Населённые пункты', vis='Видимость',
               form='Образование', peak='Максимум', diss='Рассеивание', m='м', legend=['< 50 м', '50–199 м', '200–499 м', '500–999 м'], more='и ещё',
               src='Источник: демонстрационные данные (не прогноз) · модель для продукта: ECMWF IFS', run='ECMWF IFS 0,1° · прогон {r}', src_est='Источник: ECMWF Open Data, IFS 0,1° · видимость — расчётная оценка риска тумана (температура, точка росы, ветер) · не официальный прогноз Узгидромета', src_vis='Источник: ECMWF Open Data, IFS 0,1° · видимость по модели · не официальный прогноз Узгидромета', none='Туман не прогнозируется', upd='Обновлено',
               mon=['января', 'февраля', 'марта', 'апреля', 'мая', 'июня', 'июля', 'августа', 'сентября', 'октября', 'ноября', 'декабря'], night='ночь', tl='Площадь тумана, ближайшие 24 ч (UTC+5)'),
    'uz': dict(title='Tuman va ko‘rinish', demo='DEMO · shartli ma’lumotlar', zone='Tuman hududi', dist='Tumanlar', places='Aholi punktlari', vis='Ko‘rinish',
               form='Paydo bo‘lishi', peak='Eng kuchli', diss='Tarqalishi', m='m', legend=['< 50 m', '50–199 m', '200–499 m', '500–999 m'], more='va yana',
               src='Manba: namoyish uchun ma’lumotlar (prognoz emas) · mahsulot modeli: ECMWF IFS', run='ECMWF IFS 0,1° · {r} hisobi', src_est='Manba: ECMWF Open Data, IFS 0,1° · ko‘rinish — tuman xavfining hisoblangan bahosi (harorat, shudring nuqtasi, shamol) · O‘zgidrometning rasmiy prognozi emas', src_vis='Manba: ECMWF Open Data, IFS 0,1° · ko‘rinish model bo‘yicha · O‘zgidrometning rasmiy prognozi emas', none='Tuman kutilmaydi', upd='Yangilandi',
               mon=['yanvar', 'fevral', 'mart', 'aprel', 'may', 'iyun', 'iyul', 'avgust', 'sentabr', 'oktabr', 'noyabr', 'dekabr'], night='tun', tl='Tuman maydoni, keyingi 24 soat (UTC+5)'),
}


def log(*a): print(time.strftime('%H:%M:%S'), *a, flush=True)


# ---------------------------------------------------------------- geometry (projected once, km)
class Geo:
    def __init__(self):
        import pyproj
        self.P = pyproj.Transformer.from_crs('EPSG:4326', '+proj=lcc +lat_1=38 +lat_2=44 +lat_0=41 +lon_0=64.5 +datum=WGS84 +units=km', always_xy=True)
        pr = lambda a: np.column_stack(self.P.transform(np.asarray(a)[:, 0], np.asarray(a)[:, 1]))
        B = json.load(open(GEO / 'osmon_borders.json')); D = json.load(open(GEO / 'osmon_districts.json'))
        self.uz = [pr(r) for r in B['uz']]
        self.state = [pr(l) for l in B['lines']['state']]; self.adm1 = [pr(l) for l in B['lines']['adm1']]; self.nb = [pr(l) for l in B['lines']['neighbours']]
        self.adm2 = [pr(l) for l in D['lines']]
        self.regions = [dict(id=r['id'], name=r['name'], rings=[pr(x) for x in r['r']]) for r in B['regions']]
        self.districts = [dict(id=d['id'], region=d['region'], name=d['name'], rings=[pr(x) for x in d['r']], c=pr([d['c']])[0]) for d in D['districts']]
        P = json.load(open(GEO / 'osmon_places.json'))['places']
        self.places = [dict(p, xy=pr([[p['lon'], p['lat']]])[0]) for p in P]
        R = json.load(open(GEO / 'osmon_roads.json'))['roads']
        self.roads = [(r['r'], pr(r['c'])) for r in R]
        self.road_bb = [(c[:, 0].min(), c[:, 1].min(), c[:, 0].max(), c[:, 1].max()) for _, c in self.roads]
        allxy = np.vstack(self.uz); self.bb = (allxy[:, 0].min(), allxy[:, 1].min(), allxy[:, 0].max(), allxy[:, 1].max())
        from matplotlib.path import Path as MP
        self.paths = {r['id']: [MP(x) for x in r['rings']] for r in self.regions}
        self.dpaths = [[MP(x) for x in d['rings']] for d in self.districts]
        self.uzpaths = [MP(x) for x in self.uz]


# ---------------------------------------------------------------- the DEMO fog (invented; marked on every frame)
LON = np.arange(55.8, 73.31, 0.1); LAT = np.arange(37.0, 45.71, 0.1)
ZONES_DEMO = [   # centre lon/lat, radii (deg), rotation, minimum visibility (m), formation, peak start, peak end, dissipation (hours after 18:00)
    dict(c=(71.55, 40.62), r=(0.95, 0.32), rot=8, vmin=40, form=5.0, p0=10.0, p1=14.0, diss=16.5),     # the Fergana valley
    dict(c=(68.95, 40.72), r=(0.55, 0.28), rot=-25, vmin=150, form=7.0, p0=11.0, p1=13.0, diss=15.0),  # Syrdarya – the south of Tashkent region
    dict(c=(60.75, 41.62), r=(0.62, 0.38), rot=30, vmin=320, form=9.0, p0=12.0, p1=14.0, diss=16.0),   # Khorezm
]


def demo_fields():
    """visibility (m) per hour, 25 steps from 18:00 to 18:00 next day, on the 0.1° grid"""
    rng = np.random.default_rng(7); LO, LA = np.meshgrid(LON, LAT)
    from scipy.ndimage import gaussian_filter
    noise = gaussian_filter(rng.standard_normal(LO.shape), 3.0); noise /= np.abs(noise).max()
    fine = gaussian_filter(rng.standard_normal(LO.shape), 1.2); fine = (fine - fine.min()) / (fine.max() - fine.min())
    V = []
    for h in range(25):
        I = np.zeros_like(LO)
        for z in ZONES_DEMO:
            if h <= z['form'] - 1 or h >= z['diss'] + 1: a = 0.0
            elif h < z['p0']: a = max(0, (h - z['form'] + 1) / (z['p0'] - z['form'] + 1))
            elif h <= z['p1']: a = 1.0
            else: a = max(0, (z['diss'] + 1 - h) / (z['diss'] + 1 - z['p1']))
            if a <= 0: continue
            t = math.radians(z['rot']); dx, dy = LO - z['c'][0], LA - z['c'][1]
            u = (dx * math.cos(t) + dy * math.sin(t)) / z['r'][0]; v = (-dx * math.sin(t) + dy * math.cos(t)) / z['r'][1]
            core = (4 - math.log10(z['vmin'])) / 2.4
            I = np.maximum(I, core * a * np.exp(-(u * u + v * v) ** 1.4 * (1.3 - 0.35 * a)) * (0.62 + 0.62 * fine) * (1 + 0.2 * noise))
        V.append(np.clip(10 ** (4 - 2.4 * I), 20, 20000))
    return np.array(V)


# ---------------------------------------------------------------- analysis of the field (the same for real data)
def zones_of(G, V, t0):
    from scipy.ndimage import label, binary_dilation
    LO, LA = np.meshgrid(LON, LAT); X, Y = G.P.transform(LO, LA)
    inside = np.zeros(LO.shape, bool)
    for p in G.uzpaths: inside |= p.contains_points(np.column_stack([X.ravel(), Y.ravel()])).reshape(LO.shape)
    fog = (V < 1000) & inside[None]
    lab, n = label(binary_dilation(fog.any(0), iterations=1)); Z = []   # neighbouring cells only: scattered dots are not one zone
    for k in range(1, n + 1):
        m = (lab == k) & fog.any(0)
        if m.sum() < 3: continue
        hours = [h for h in range(V.shape[0]) if (fog[h] & m).sum() >= 2]   # an hour counts when ≥ 2 cells of the zone are foggy
        if not hours or max((fog[h] & m).sum() for h in hours) < 4: continue   # at its peak the fog covers ≥ 4 cells (≈ 40 km²) at once
        mins = [float(np.percentile(V[h][m & fog[h]], 10)) for h in hours]; vmin = min(mins)   # the zone's visibility: its 10th percentile, not one cell
        peak = [h for h, x in zip(hours, mins) if x <= vmin * 1.35]
        pts = np.column_stack([X[m], Y[m]])
        regs = {}
        for rid, paths in G.paths.items():
            c = sum(p.contains_points(pts).sum() for p in paths)
            if c: regs[rid] = c
        dist = []
        for i, paths in enumerate(G.dpaths):
            c = sum(p.contains_points(pts).sum() for p in paths)
            if c: dist.append((c, i))
        dist.sort(reverse=True)
        # settlements under fog at the peak (visibility < 1000 m at their place)
        from scipy.ndimage import map_coordinates
        Vp = V[peak[len(peak) // 2]]; pl = []
        for p in G.places:
            fi, fj = (p['lat'] - LAT[0]) / 0.1, (p['lon'] - LON[0]) / 0.1
            ii, jj = int(round(fi)), int(round(fj))
            if 0 <= ii < len(LAT) and 0 <= jj < len(LON) and m[ii, jj] and map_coordinates(Vp, [[fi], [fj]], order=1)[0] < 1000: pl.append(p)   # in THIS zone
        x0, y0 = pts.min(0); x1, y1 = pts.max(0)
        Z.append(dict(bb=(x0 - 6, y0 - 6, x1 + 6, y1 + 6), regions=sorted(regs, key=lambda r: -regs[r]), districts=[i for _, i in dist], places=pl[:12],
                      vmin=float(vmin), form=hours[0], peak=(peak[0], min(peak[-1] + 1, V.shape[0] - 1)), diss=min(hours[-1] + 1, V.shape[0] - 1), area=int(m.sum()),
                      already=hours[0] == 0, persists=hours[-1] >= V.shape[0] - 1))   # fog at the start / still there at the end of the 24 hours
    Z.sort(key=lambda z: -z['area'])
    return Z


# ---------------------------------------------------------------- the camera
def fit(bb, side=0):
    """the camera that shows bb (km) in the map area; side = −1/+1 leaves room for the card on that side"""
    x0, y0, x1, y1 = bb; mw = W - (1150 if side else 160); mh = H - TOP - BOT - 140
    s = min(mw / (x1 - x0), mh / (y1 - y0)); cx = (x0 + x1) / 2; cy = (y0 + y1) / 2
    if side: cx += side * 575 / s   # the zone sits in the free part of the frame, the card beside it (never over the fog)
    return (cx, cy, s)


def lerp_cam(a, b, f):
    """a smooth flight: the centre glides, the zoom goes through the log scale, a slight rise in the middle for long flights"""
    cx = a[0] + (b[0] - a[0]) * f; cy = a[1] + (b[1] - a[1]) * f
    d = math.hypot(b[0] - a[0], b[1] - a[1]); ls = math.log(a[2]) + (math.log(b[2]) - math.log(a[2])) * f
    rise = min(0.9, d * min(a[2], b[2]) / W * 0.5) * math.sin(math.pi * f)
    return (cx, cy, math.exp(ls - rise))


ease = lambda x: 0 if x <= 0 else 1 if x >= 1 else x * x * x * (x * (6 * x - 15) + 10)


# ---------------------------------------------------------------- one frame
class Painter:
    def __init__(self, G, V, Z, L, start, badge=None, src=None, demo=True):
        self.G, self.V, self.Z, self.L, self.X, self.start = G, V, Z, L, TX[L], start
        self.badge, self.src, self.demo = badge or TX[L]['demo'], src or TX[L]['src'], demo
        # the fog raster in the projected plane (2 km), sampled from the 0.1° grid: built per frame from the hour-interpolated field
        x0, y0, x1, y1 = G.bb; self.rx = np.arange(x0 - 10, x1 + 10, 2.0); self.ry = np.arange(y1 + 10, y0 - 10, -2.0)
        RX, RY = np.meshgrid(self.rx, self.ry); lo, la = G.P.transform(RX, RY, direction='INVERSE')
        self.fi, self.fj = (la - LAT[0]) / 0.1, (lo - LON[0]) / 0.1
        import cairocffi as c
        self.mark = c.ImageSurface.create_from_png(str(ROOT / 'assets/brand/horizon/mark.png'))
        self.seal = c.ImageSurface.create_from_png(str(ROOT / 'assets/brand/horizon/seal.png'))
        # coverage per hour for the timeline
        self.cov = [float(((V[h] < 1000)).sum()) for h in range(V.shape[0])]; self.vmin_h = [float(V[h].min()) for h in range(V.shape[0])]

    def fog_rgba(self, hour):
        from scipy.ndimage import map_coordinates
        hour = min(max(hour, 0.0), self.V.shape[0] - 1.0)
        h0 = min(int(math.floor(hour)), self.V.shape[0] - 1); h1 = min(h0 + 1, self.V.shape[0] - 1); f = hour - h0
        Vg = np.log10(self.V[h0]) * (1 - f) + np.log10(self.V[h1]) * f          # in log space: the classes move smoothly
        lv = map_coordinates(Vg, [self.fi, self.fj], order=1, mode='nearest')
        # colour: a plateau inside each class, a short blend at the class edges; alpha grows with density (none at ≥ 1000 m)
        edges = np.log10([50, 200, 500, 1000]); cols = np.array([c for _, c in CLS]); alph = np.array([0.80, 0.70, 0.60, 0.48])
        k = np.clip(np.searchsorted(edges, lv), 0, 3); rgb = cols[k]; a = alph[k]
        for j, e in enumerate(edges[:-1]):   # blend ±0.05 decades around each inner edge
            w = np.clip((lv - (e - 0.05)) / 0.1, 0, 1)[..., None]; near = (np.abs(lv - e) < 0.05)[..., None]
            rgb = np.where(near, cols[j] * (1 - w) + cols[j + 1] * w, rgb)
        a = np.where(lv >= edges[-1], np.clip((edges[-1] + 0.06 - lv) / 0.06, 0, 1) * alph[3], a)
        A = (a * 255).astype(np.uint8); out = np.zeros(lv.shape + (4,), np.uint8)
        out[..., 0] = (rgb[..., 2] * A).astype(np.uint8); out[..., 1] = (rgb[..., 1] * A).astype(np.uint8); out[..., 2] = (rgb[..., 0] * A).astype(np.uint8); out[..., 3] = A
        return np.ascontiguousarray(out)

    def frame(self, cam, hour, card, card_a, note=None, title_a=1.0):
        cx, cy, s = cam; S = cairo.ImageSurface(cairo.FORMAT_ARGB32, W, H); c = cairo.Context(S)
        my = TOP + (H - TOP - BOT) / 2
        sx = lambda x: W / 2 + (x - cx) * s; sy = lambda y: my - (y - cy) * s
        c.set_source_rgb(0.905, 0.922, 0.937); c.paint()
        def path(xy, close=False):
            c.move_to(sx(xy[0, 0]), sy(xy[0, 1]))
            for x, y in xy[1:]: c.line_to(sx(x), sy(y))
            if close: c.close_path()
        vis = lambda xy: not (xy[:, 0].max() * s + W / 2 - cx * s < 0 or xy[:, 0].min() * s + W / 2 - cx * s > W)
        # the land of Uzbekistan: light, the base of the map
        for r in self.G.uz: path(r, True)
        c.set_source_rgb(0.985, 0.985, 0.98); c.fill_preserve(); c.new_path()
        # the fog (clipped to the country)
        c.save()
        for r in self.G.uz: path(r, True)
        c.clip()
        img = self.fog_rgba(hour); fs = cairo.ImageSurface.create_for_data(bytearray(img.tobytes()), cairo.FORMAT_ARGB32, img.shape[1], img.shape[0], img.shape[1] * 4)
        c.translate(sx(self.rx[0] - 1), sy(self.ry[0] + 1)); c.scale(2 * s, 2 * s); c.set_source_surface(fs, 0, 0); c.get_source().set_filter(cairo.FILTER_BILINEAR); c.paint()
        c.restore()
        # roads (only when close enough), under the borders
        km_per_px = 1 / s
        if km_per_px < 0.32:   # only the main roads, light, only close up: the borders stay the clear lines of the map
            a = min(1, (0.32 - km_per_px) / 0.12)
            vx0, vx1 = cx - W / 2 / s, cx + W / 2 / s; vy0, vy1 = cy - (H / 2) / s, cy + (H / 2) / s
            for (rk, xy), (bx0, by0, bx1, by1) in zip(self.G.roads, self.G.road_bb):
                if bx1 < vx0 or bx0 > vx1 or by1 < vy0 or by0 > vy1: continue
                if rk == 2: continue
                path(xy); c.set_source_rgba(0.86, 0.74, 0.56, 0.55 * a); c.set_line_width(3.0 if rk == 0 else 2.0); c.set_line_cap(cairo.LINE_CAP_ROUND); c.stroke()
        # the borders: districts (thin, only when close), neighbours, regions, the state (once each)
        if km_per_px < 0.9:
            a = min(1, (0.9 - km_per_px) / 0.4)
            for l in self.G.adm2: path(l)
            c.set_source_rgba(0.55, 0.60, 0.66, 0.65 * a); c.set_line_width(1.5); c.set_line_join(cairo.LINE_JOIN_ROUND); c.stroke()   # districts: one thin solid line
        for l in self.G.nb: path(l)
        c.set_source_rgba(0.70, 0.73, 0.77, 1); c.set_line_width(1.4); c.stroke()
        for l in self.G.adm1: path(l)
        c.set_source_rgba(0.38, 0.43, 0.51, 0.95); c.set_line_width(2.6); c.set_line_join(cairo.LINE_JOIN_ROUND); c.stroke()
        for l in self.G.state: path(l)
        c.set_source_rgb(*NAVY); c.set_line_width(3.8); c.set_line_join(cairo.LINE_JOIN_ROUND); c.stroke()
        # settlements: more of them as the camera comes closer; no label on another
        self.labels(c, sx, sy, s, self.card_box(card) if card and card_a > 0 else None)
        # the overlays
        self.overlay(c, hour, card, card_a, note, title_a)
        return S

    def text(self, c, s, x, y, size, weight=cairo.FONT_WEIGHT_NORMAL, rgb=(1, 1, 1), align=0, halo=None, a=1.0):
        c.select_font_face(F, cairo.FONT_SLANT_NORMAL, weight); c.set_font_size(size); e = c.text_extents(s)
        x0 = x - (e[4] if align == 1 else e[4] / 2 if align == 0.5 else 0)
        if halo:
            c.move_to(x0, y); c.text_path(s); c.set_source_rgba(*halo, 0.92 * a); c.set_line_width(size * 0.22); c.set_line_join(cairo.LINE_JOIN_ROUND); c.stroke()
        c.move_to(x0, y); c.set_source_rgba(*rgb, a); c.show_text(s); return e[4]

    def card_box(self, z):
        w = 1040; x = 60 if z['side'] < 0 else W - 1040 - 60
        return (x - 20, TOP + 40, x + w + 20, TOP + 60 + 760)

    def labels(self, c, sx, sy, s, avoid=None):
        L = self.L; km = 1 / s; taken = [avoid] if avoid else []
        lim = 2_000_000 if km > 1.2 else 250_000 if km > 0.8 else 60_000 if km > 0.5 else 25_000 if km > 0.3 else 8_000
        for p in self.G.places:
            if p['pop'] < lim and p['kind'] not in ('capital',) and not (p['kind'] == 'region_centre' and km < 1.6): continue
            x, y = sx(p['xy'][0]), sy(p['xy'][1])
            if x < 40 or x > W - 40 or y < TOP + 40 or y > H - BOT - 40: continue
            if avoid and avoid[0] - 30 < x < avoid[2] + 30 and avoid[1] - 30 < y < avoid[3] + 30: continue
            big = p['kind'] in ('capital', 'region_centre'); size = 46 if big else 38; name = p['name'][L]
            c.select_font_face(F, cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_BOLD if big else cairo.FONT_WEIGHT_NORMAL); c.set_font_size(size)
            w = c.text_extents(name)[4]; box = (x + 14, y - size * 0.85, x + 20 + w, y + size * 0.25)
            if any(not (box[2] < b[0] or box[0] > b[2] or box[3] < b[1] or box[1] > b[3]) for b in taken): continue
            taken.append((box[0] - 10, box[1] - 6, box[2] + 10, box[3] + 6))
            c.new_path(); c.arc(x, y, 9 if big else 7, 0, 2 * math.pi); c.set_source_rgb(1, 1, 1); c.fill_preserve(); c.set_source_rgb(*NAVY); c.set_line_width(3.5); c.stroke()
            self.text(c, name, x + 18, y + size * 0.32, size, cairo.FONT_WEIGHT_BOLD if big else cairo.FONT_WEIGHT_NORMAL, rgb=(0.10, 0.15, 0.24), halo=(1, 1, 1))

    def clock(self, hour):
        return self.start + dt.timedelta(hours=hour)

    def overlay(self, c, hour, card, card_a, note, title_a):
        X = self.X
        # the navy bar: the brand, the title, the DEMO mark, the time shown
        c.new_path(); c.rectangle(0, 0, W, TOP); c.set_source_rgb(*NAVY); c.fill()
        c.save(); c.translate(40, 22); c.scale(106 / self.mark.get_width(), 106 / self.mark.get_height()); c.set_source_surface(self.mark, 0, 0); c.paint(); c.restore()
        self.text(c, 'osmon', 166, 102, 72, cairo.FONT_WEIGHT_BOLD)
        self.text(c, X['title'], 470, 100, 62, cairo.FONT_WEIGHT_BOLD)
        t = self.clock(hour); ts = f"{t:%H:%M} · {t.day} {X['mon'][t.month - 1]}"
        self.text(c, ts, W - 50, 100, 62, cairo.FONT_WEIGHT_BOLD, rgb=(1.0, 0.82, 0.61), align=1)
        c.select_font_face(F, cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_BOLD); c.set_font_size(40); dw = c.text_extents(self.badge)[4]
        bx = 1330; c.rectangle(bx, 42, dw + 50, 66); c.set_source_rgb(*((0.86, 0.33, 0.13) if self.demo else (0.16, 0.30, 0.50))); c.fill()
        self.text(c, self.badge, bx + 25, 89, 40, cairo.FONT_WEIGHT_BOLD)   # DEMO, or the model run the data comes from
        # the timeline: 24 hours of fog area, the cursor, the hours
        y0 = H - BOT; c.rectangle(0, y0, W, BOT); c.set_source_rgba(1, 1, 1, 0.94); c.fill()
        c.move_to(0, y0); c.line_to(W, y0); c.set_source_rgba(*NAVY, 0.18); c.set_line_width(2); c.stroke()
        x0, x1, base, top = 720, W - 420, y0 + 150, y0 + 52; mx = max(self.cov) or 1
        self.text(c, X['tl'], x0, y0 + 40, 30, rgb=(0.30, 0.36, 0.45))
        c.move_to(x0, base)
        for h, v in enumerate(self.cov): c.line_to(x0 + (x1 - x0) * h / 24, base - (base - top) * v / mx)
        c.line_to(x1, base); c.close_path(); c.set_source_rgba(*CLS[2][1], 0.55); c.fill()
        for h in range(0, 25, 3):
            x = x0 + (x1 - x0) * h / 24; c.move_to(x, base); c.line_to(x, base + 12); c.set_source_rgba(*NAVY, 0.6); c.set_line_width(2); c.stroke()
            self.text(c, f"{self.clock(h):%H}:00", x, base + 52, 30, rgb=(0.25, 0.31, 0.40), align=0.5)
        c.move_to(x0, base); c.line_to(x1, base); c.set_source_rgba(*NAVY, 0.5); c.set_line_width(2); c.stroke()
        cxp = x0 + (x1 - x0) * hour / 24; c.move_to(cxp, top - 10); c.line_to(cxp, base + 6); c.set_source_rgb(0.86, 0.33, 0.13); c.set_line_width(5); c.stroke()
        c.new_path(); c.arc(cxp, top - 10, 11, 0, 2 * math.pi); c.fill()
        # the legend (compact, left of the timeline)
        self.text(c, X['vis'], 50, y0 + 56, 32, cairo.FONT_WEIGHT_BOLD, rgb=(0.10, 0.15, 0.24))
        for i, (lab, (_, col)) in enumerate(zip(X['legend'], CLS)):
            x = 50 + (i % 2) * 320; y = y0 + 100 + (i // 2) * 62
            c.rectangle(x, y - 30, 56, 36); c.set_source_rgb(*col); c.fill(); self.text(c, lab, x + 72, y, 32, rgb=(0.15, 0.20, 0.30))
        self.text(c, self.src, x0, H - 18, 26, rgb=(0.38, 0.44, 0.52))
        c.save(); c.translate(W - 250, y0 + 14); c.scale(220 / self.seal.get_width(), 220 / self.seal.get_height()); c.set_source_surface(self.seal, 0, 0); c.paint_with_alpha(0.9); c.restore()
        if card and card_a > 0: self.card(c, card, card_a)
        if note: self.text(c, note, W / 2, TOP + 120, 54, cairo.FONT_WEIGHT_BOLD, rgb=(0.10, 0.15, 0.24), align=0.5, halo=(1, 1, 1))

    def card(self, c, z, a):
        X, L = self.X, self.L; side = z['side']; w = 1040; x = 60 if side < 0 else W - w - 60; y = TOP + 60
        reg = ', '.join(self.G.regions[r]['name'][L] for r in z['regions'][:2])
        c.select_font_face(F, cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_BOLD); c.set_font_size(54); rs = min(54, 54 * (w - 80) / max(1, c.text_extents(reg)[4]))   # the title fits the card
        ds = [self.G.districts[i]['name'][L] for i in z['districts']]
        dtxt = ', '.join(ds[:4]) + (f" {X['more']} {len(ds) - 4}" if len(ds) > 4 else '')
        ps = [p['name'][L] for p in z['places']]; ptxt = ', '.join(ps[:6]) + (f" {X['more']} {len(ps) - 6}" if len(ps) > 6 else '')
        vcls = next(i for i, (b, _) in enumerate(CLS) if z['vmin'] < b); vtxt = X['legend'][vcls]
        rows = [(X['dist'], dtxt), (X['places'], ptxt or '—')]
        hh = lambda h: f"{self.clock(h):%H}:00"
        times = [(X['form'], ('≤ ' if z.get('already') else '') + hh(z['form'])), (X['peak'], f"{hh(z['peak'][0])}–{hh(z['peak'][1])}"),
                 (X['diss'], ('> ' if z.get('persists') else '') + hh(z['diss']))]   # ≤: already there when the period begins; >: not gone by its end
        # height by the wrapped text
        def wrap(s, size, maxw):
            c.select_font_face(F, cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_NORMAL); c.set_font_size(size); out, cur = [], ''
            for wd in s.split(' '):
                t = (cur + ' ' + wd).strip()
                if c.text_extents(t)[4] > maxw and cur: out.append(cur); cur = wd
                else: cur = t
            return out + [cur]
        wr = [(k, wrap(v, 36, w - 80)) for k, v in rows]; h = 250 + sum(48 + 46 * len(v) for _, v in wr) + 190
        c.save(); c.push_group()
        r = 28; c.new_path(); c.new_sub_path(); c.arc(x + w - r, y + r, r, -math.pi / 2, 0); c.arc(x + w - r, y + h - r, r, 0, math.pi / 2); c.arc(x + r, y + h - r, r, math.pi / 2, math.pi); c.arc(x + r, y + r, r, math.pi, 1.5 * math.pi); c.close_path()
        c.set_source_rgba(1, 1, 1, 0.93); c.fill_preserve(); c.set_source_rgba(*NAVY, 0.14); c.set_line_width(2); c.stroke()
        c.rectangle(x, y + 24, 10, 80); c.set_source_rgb(*CLS[vcls][1]); c.fill()
        self.text(c, X['zone'].upper(), x + 40, y + 62, 30, cairo.FONT_WEIGHT_BOLD, rgb=(0.40, 0.46, 0.55))
        self.text(c, reg, x + 40, y + 122, rs, cairo.FONT_WEIGHT_BOLD, rgb=(0.08, 0.14, 0.23))
        c.rectangle(x + 40, y + 152, 50, 34); c.set_source_rgb(*CLS[vcls][1]); c.fill()
        self.text(c, f"{X['vis']}: {vtxt}", x + 106, y + 182, 40, cairo.FONT_WEIGHT_BOLD, rgb=(0.08, 0.14, 0.23))
        yy = y + 250
        for k, lines in wr:
            self.text(c, k, x + 40, yy, 30, cairo.FONT_WEIGHT_BOLD, rgb=(0.40, 0.46, 0.55)); yy += 48
            for ln in lines: self.text(c, ln, x + 40, yy, 36, rgb=(0.12, 0.17, 0.26)); yy += 46
        yy += 20; cw = (w - 80) / 3
        for i, (k, v) in enumerate(times):
            self.text(c, k, x + 40 + i * cw, yy, 28, rgb=(0.40, 0.46, 0.55)); self.text(c, v, x + 40 + i * cw, yy + 56, 44 if i != 1 else 40, cairo.FONT_WEIGHT_BOLD, rgb=(0.08, 0.14, 0.23))
        c.pop_group_to_source(); c.paint_with_alpha(a); c.restore()


# ---------------------------------------------------------------- the script of the film
def script(G, Z, hmax=11.0):
    ov = fit(G.bb); seq = []   # (duration s, kind, data); the overview shows the hour of most fog
    h0 = max(0.0, hmax - 1.0)
    seq.append((3.0, 'hold', dict(cam=ov, h0=h0, h1=h0 + 1.0, card=None)))
    prev = ov
    for z in Z:
        x0, y0, x1, y1 = z['bb']; w, h = x1 - x0, y1 - y0
        if w < 110: x0, x1 = (x0 + x1) / 2 - 55, (x0 + x1) / 2 + 55
        if h < 70: y0, y1 = (y0 + y1) / 2 - 35, (y0 + y1) / 2 + 35
        # the card goes to the side away from the zone's place in the overview
        z['side'] = -1 if (x0 + x1) / 2 > (G.bb[0] + G.bb[2]) / 2 else 1
        cam = fit((x0, y0, x1, y1), z['side'])
        f0, f1 = max(0.0, z['form'] - 0.5), min(24.0, z['diss'] + 0.5)   # the zone's life, inside the 24 hours shown
        seq.append((2.4, 'fly', dict(a=prev, b=cam, h0=None, h1=f0)))
        seq.append((6.5, 'hold', dict(cam=cam, h0=f0, h1=f1, card=z)))
        prev = cam
    seq.append((2.4, 'fly', dict(a=prev, b=ov, h0=None, h1=hmax)))
    seq.append((2.6, 'hold', dict(cam=ov, h0=hmax, h1=min(24.0, hmax + 0.5), card=None)))
    return seq


def frames_of(seq):
    out = []; last_h = seq[0][2]['h0']
    for dur, kind, d in seq:
        n = int(round(dur * FPS))
        for k in range(n):
            f = k / max(1, n - 1)
            if kind == 'hold':
                cam = d['cam']; h = d['h0'] + (d['h1'] - d['h0']) * f
                ca = min(1, k / 20, (n - 1 - k) / 20) if d['card'] else 0
                out.append((cam, h, d['card'], max(0, ca))); last_h = h
            else:
                e = ease(f); cam = lerp_cam(d['a'], d['b'], e); h = last_h + (d['h1'] - last_h) * e
                out.append((cam, h, None, 0))
        last_h = out[-1][1]
    return out


def render(args):
    lang, idx0, idx1, path, data = args
    G = Geo(); V = np.load(data['V']); Z = json.loads(json.dumps(data['Z']))
    P = Painter(G, V, Z, lang, dt.datetime.fromisoformat(data['start']), data.get('badge', {}).get(lang), data.get('src', {}).get(lang), data.get('demo', True))
    fr = frames_of(script(G, Z, data.get('hmax', 11.0)))[idx0:idx1]
    enc = subprocess.Popen(['ffmpeg', '-y', '-v', 'error', '-f', 'rawvideo', '-pix_fmt', 'bgra', '-s', f'{W}x{H}', '-r', str(FPS), '-i', '-',
                            '-vf', 'scale=1920:1080:flags=lanczos,format=yuv420p', '-c:v', 'libx264', '-preset', 'medium', '-crf', '20', '-profile:v', 'high', '-g', '120', '-an',
                            '-color_primaries', 'bt709', '-color_trc', 'bt709', '-colorspace', 'bt709', '-x264-params', 'colorprim=bt709:transfer=bt709:colormatrix=bt709',
                            path], stdin=subprocess.PIPE)
    t0 = time.time()
    for i, (cam, h, card, ca) in enumerate(fr):
        S = P.frame(cam, h, card, ca); S.flush(); enc.stdin.write(bytes(S.get_data()))
        if i % 300 == 0: log(lang, idx0 + i, f'{(time.time() - t0) / (i + 1):.2f} s/frame')
    enc.stdin.close(); enc.wait(); return path


def main():
    ap = argparse.ArgumentParser(); ap.add_argument('out'); ap.add_argument('--demo', action='store_true'); ap.add_argument('--data', help="fog_data.py's output folder")
    ap.add_argument('--langs', default='ru,uz'); ap.add_argument('--workers', type=int, default=2); ap.add_argument('--day0', default='2026-12-23'); a = ap.parse_args()
    out = pathlib.Path(a.out).resolve(); out.mkdir(parents=True, exist_ok=True); G = Geo()
    if a.data:
        D = pathlib.Path(a.data); meta = json.load(open(D / 'fog_meta.json')); npz = np.load(D / 'fog_fields.npz'); V = npz['V']
        start = dt.datetime.fromisoformat(meta['start']); demo = False
        rl = dt.datetime.fromisoformat(meta['run_local']); rs = {L: (f"{rl.day}-{TX[L]['mon'][rl.month - 1]} {rl:%H:%M}" if L == 'uz' else f"{rl.day} {TX[L]['mon'][rl.month - 1]} {rl:%H:%M}") for L in TX}   # months in full
        badge = {L: TX[L]['run'].format(r=rs[L]) for L in TX}; src = {L: TX[L]['src_vis' if meta['direct'] else 'src_est'] for L in TX}
    else:
        V = demo_fields(); start = dt.datetime.combine(dt.date.fromisoformat(a.day0), dt.time(18)); demo = True; meta = {}; npz = None
        badge = {L: TX[L]['demo'] for L in TX}; src = {L: TX[L]['src'] for L in TX}
    np.save(out / 'V.npy', V)
    Z = [z for z in zones_of(G, V, 0) if z['area'] >= 6 and len(set(range(z['form'], z['diss']))) >= 3][:5]   # real zones only: ≥ 6 cells (≈ 60 km²), ≥ 3 hours
    log(len(Z), 'zones:', [(round(z['vmin']), z['form'], z['peak'], z['diss'], z['area']) for z in Z])
    for z in Z: z['places'] = [dict(name=p['name'], lat=p['lat'], lon=p['lon']) for p in z['places']]
    import fog_text
    info = fog_text.build(G, Z, V, npz, meta, start, demo)
    files = {}
    if Z:
        cov = [(V[h] < 1000).sum() for h in range(V.shape[0])]; hmax = float(int(np.argmax(cov)))
        data = dict(V=str(out / 'V.npy'), Z=Z, start=start.isoformat(), badge=badge, src=src, demo=demo, hmax=hmax)
        n = len(frames_of(script(G, Z, hmax))); log(n, 'frames', round(n / FPS, 1), 's')
        from multiprocessing import Pool
        for L in a.langs.split(','):
            k = a.workers; cut = [n * i // k for i in range(k + 1)]; parts = [str(out / f'part_{L}_{i}.mp4') for i in range(k)]
            with Pool(k) as pool: pool.map(render, [(L, cut[i], cut[i + 1], parts[i], data) for i in range(k)])
            (out / 'list.txt').write_text(''.join(f"file '{p}'\n" for p in parts))
            name = f"fog_{'demo_' if demo else ''}{L}.mp4"
            subprocess.run(['ffmpeg', '-y', '-v', 'error', '-f', 'concat', '-safe', '0', '-i', str(out / 'list.txt'), '-c', 'copy', '-movflags', '+faststart', str(out / name)], check=True)
            for p in parts: os.remove(p)
            files[L] = name; log('done', L, (out / name).stat().st_size // 1024, 'KB')
        (out / 'list.txt').unlink(missing_ok=True)
    (out / 'V.npy').unlink(missing_ok=True)
    slot = 'am' if start.hour < 14 else 'pm'
    json.dump(dict(info, key=f"{start:%Y-%m-%d}_{slot}", slot=slot, start=start.isoformat(timespec='minutes'), demo=demo, fog=bool(Z), files=files,
                   run=meta.get('run'), run_local=meta.get('run_local'), method=meta.get('method'), made=dt.datetime.utcnow().strftime('%Y-%m-%dT%H:%MZ')),
              open(out / 'fog.json', 'w'), ensure_ascii=False, indent=1)


if __name__ == '__main__':
    main()
