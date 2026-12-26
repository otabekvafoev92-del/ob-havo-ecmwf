"""Osmon «Tuman» — the cinematic look (the owner, 26.12.2026 01:35): CONTROL FRAMES first (the brief's rule: demo before deployment).

Same data and the same honesty rules as fog_now.py:
  · the drifting white mist of the FACT act comes ONLY from the satellite's low cloud / fog signature (Meteosat-9 «Fog» RGB) — never spread
    from a station; the stations and airports are points with their own measured visibility;
  · the fog of the FORECAST act is the models' agreement on the 0.1° grid (IFS 0.1°, GFS 0.25° visibility, AIFS 0.25° at its own 6-hour
    steps): the more models give visibility < 1 km, the denser the fog; each model is also shown alone in its own small map; the 4th
    estimate (IFS corrected by the current observations) exists only at the points and is shown so.
The night map: deep navy land, light relief, the gold border glowing; the camera flies to where fog / mist is.

  python fog_cine.py OUT --data DIR      → OUT/cine_1_open.png, cine_2_fact.png, cine_3_forecast.png (+ cine.json)
"""
import argparse, datetime as dt, json, math, pathlib, sys
import numpy as np

HERE = pathlib.Path(__file__).resolve().parent; ROOT = HERE.parents[1]
sys.path[:0] = [str(HERE), str(ROOT / 'tools' / 'radar'), str(ROOT / 'tools' / 'osmon')]
import fog_now as FN
import render as R
import render_arctic as A
import cairocffi as cairo
import cv2

W, H = R.W, R.H
hexc = FN.hexc
NAVY, LANDC, SEAC = hexc('#0A1626'), hexc('#13243A'), hexc('#08111E')
GOLD = hexc('#E8B84B')
MODEL = {'IFS': ('ECMWF IFS 0,1°', hexc('#5FB4FF')), 'GFS': ('NOAA GFS', hexc('#FFB357')), 'AIFS': ('ECMWF AIFS', hexc('#C79BFF')), 'KUZ': ('IFS + kuzatuv', hexc('#5EE0C0'))}
MODEL_RU = {'IFS': 'ECMWF IFS 0,1°', 'GFS': 'NOAA GFS', 'AIFS': 'ECMWF AIFS', 'KUZ': 'IFS + наблюдения'}


class Cam:
    """screen = (map px − c) · z + centre; map px = R.Map() pixels of the full frame"""
    def __init__(self, cx, cy, z, ox=W / 2, oy=H / 2): self.cx, self.cy, self.z, self.ox, self.oy = cx, cy, z, ox, oy
    def s(self, x, y): return (np.asarray(x) - self.cx) * self.z + self.ox, (np.asarray(y) - self.cy) * self.z + self.oy
    def affine(self): return np.float32([[self.z, 0, self.ox - self.cx * self.z], [0, self.z, self.oy - self.cy * self.z]])


def rgba_of(draw, w=W, h=H):
    S = cairo.ImageSurface(cairo.FORMAT_ARGB32, w, h); c = cairo.Context(S); draw(c); S.flush()
    a = np.frombuffer(S.get_data(), np.uint8).reshape(h, w, 4); return np.dstack([a[..., 2], a[..., 1], a[..., 0], a[..., 3]]).copy()


def over(dst, rgba):   # premultiplied
    a = rgba[..., 3:4].astype(np.float32) / 255; dst[:] = (rgba[..., :3].astype(np.float32) + dst.astype(np.float32) * (1 - a)).clip(0, 255).astype(np.uint8)


def add_white(dst, alpha, col=(255, 255, 255)):   # a white veil of opacity alpha (0…1)
    a = alpha[..., None].astype(np.float32); dst[:] = (np.array(col, np.float32) * a + dst.astype(np.float32) * (1 - a)).clip(0, 255).astype(np.uint8)


def noise(w, h, seed=7, octaves=5):
    """smooth fractal noise 0…1 (the mist's texture); drawn at quarter size, scaled up"""
    rng = np.random.default_rng(seed); out = np.zeros((h, w), np.float32); amp, tot = 1.0, 0.0
    for o in range(octaves):
        f = 2 ** o; g = rng.random((max(2, h * f // 64), max(2, w * f // 64))).astype(np.float32)
        out += amp * cv2.resize(g, (w, h), interpolation=cv2.INTER_CUBIC); tot += amp; amp *= 0.55
    out /= tot; return np.clip((out - out.min()) / (out.max() - out.min() + 1e-6), 0, 1)


# ── the night map ───────────────────────────────────────────────────────────────────────────────────────────────────────────────────
class Night:
    def __init__(self, M):
        self.M = M; self.B = json.load(open(ROOT / 'tools' / 'geo' / 'osmon_borders.json')); self.Lyr = json.load(open(ROOT / 'tools' / 'radar' / 'layers_uz.json'))
        self.rel = None
        try:
            r = R.relief_layer(M); self.rel = r   # straight RGBA on the full frame
        except Exception as e: print('relief unavailable:', e)

    def px(self, lon, lat): return self.M.px(lon, lat)

    def draw(self, cam, L, labels=True, dim=0.0):
        im = np.zeros((H, W, 3), np.uint8); im[:] = (np.array(LANDC) * 255).astype(np.uint8)
        def water(c):
            for g in self.Lyr['water']:
                polys = g['coordinates'] if g['type'] == 'MultiPolygon' else [g['coordinates']]
                for poly in polys:
                    for ring in poly:
                        r = np.asarray(ring); x, y = cam.s(*self.px(r[:, 0], r[:, 1])); c.move_to(x[0], y[0])
                        for a, b in zip(x[1:], y[1:]): c.line_to(a, b)
                        c.close_path()
            c.set_fill_rule(cairo.FILL_RULE_EVEN_ODD); c.set_source_rgb(*SEAC); c.fill_preserve(); c.set_source_rgba(0.35, 0.5, 0.65, 0.35); c.set_line_width(1); c.stroke()
        over(im, rgba_of(water))
        if self.rel is not None:   # the relief: its light side brightened, its shade darkened, on the navy
            r = cv2.warpAffine(self.rel, cam.affine(), (W, H), flags=cv2.INTER_LINEAR, borderValue=(0, 0, 0, 0)).astype(np.float32)
            a = r[..., 3:4] / 255 * 1.6; im[:] = (im.astype(np.float32) * (1 - a) + r[..., :3] * 0.55 * a + np.array([10, 20, 34]) * a * 0.2).clip(0, 255).astype(np.uint8)
        def lines(c, seq, col, lw):
            for l in seq:
                a = np.asarray(l); x, y = cam.s(*self.px(a[:, 0], a[:, 1])); c.move_to(x[0], y[0])
                for p, q in zip(x[1:], y[1:]): c.line_to(p, q)
            c.set_source_rgba(*col); c.set_line_width(lw); c.set_line_join(cairo.LINE_JOIN_ROUND); c.stroke()
        bl = rgba_of(lambda c: (lines(c, self.B['lines']['neighbours'], (0.55, 0.68, 0.82, 0.55), 1.1), lines(c, self.B['lines']['adm1'], (0.55, 0.68, 0.82, 0.30), 0.9)))
        over(im, bl)
        # the gold border with its glow
        g = rgba_of(lambda c: lines(c, self.B['lines']['state'], (*GOLD, 1.0), 3.0 * max(1, cam.z ** 0.5)))
        q = cv2.resize(g, (W // 4, H // 4), interpolation=cv2.INTER_AREA); q = cv2.GaussianBlur(q, (0, 0), 3); glow = cv2.resize(q, (W, H), interpolation=cv2.INTER_LINEAR)
        im[:] = np.clip(im.astype(np.int32) + (glow[..., :3].astype(np.int32) * 0.9).astype(np.int32), 0, 255).astype(np.uint8)
        over(im, g)
        if dim: im[:] = (im.astype(np.float32) * (1 - dim)).astype(np.uint8)
        if labels:
            def lab(c):
                text = R._ctx_text(c)
                for (lo, la), uz, ru in R.NEIGHBOURS:
                    x, y = cam.s(*self.px(lo, la))
                    if 0 < x < W and 140 < y < H - 120: text(uz if L == 'uz' else ru, float(x), float(y), 16 * min(1.3, cam.z ** 0.3), (0.55, 0.66, 0.78), True, 'c')
                for k, lo, la, uz, ru, *_ in R.CENTRES:
                    x, y = cam.s(*self.px(lo, la)); x, y = float(x), float(y)
                    if not (20 < x < W - 20 and 130 < y < H - 60): continue
                    c.new_path(); c.arc(x, y, 3.2, 0, 2 * math.pi); c.set_source_rgb(0.92, 0.95, 1); c.fill()
                    text(uz if L == 'uz' else ru, x + 8, y - 8, 15 * min(1.4, cam.z ** 0.35), (0.88, 0.92, 0.97), True)
            over(im, rgba_of(lab))
        return im


def vignette():
    y, x = np.mgrid[0:H, 0:W]; d = np.hypot((x - W / 2) / (W / 2), (y - H / 2) / (H / 2)); return np.clip((d - 0.65) / 0.7, 0, 1) ** 1.6 * 0.55


def title_card(L, t, act, sub, head=None):
    """the top-left glass title: the logo chip, the act, the time"""
    def d(c):
        text = R._ctx_text(c)
        A.rrect(c, 28, 24, 620, 112, 22); c.set_source_rgba(0.04, 0.09, 0.16, 0.72); c.fill()
        A.rrect(c, 44, 40, 120, 80, 16); c.set_source_rgba(1, 1, 1, 0.95); c.fill(); A.logo(c, 104, 44, 0.5)
        col = (0.55, 0.85, 1.0) if act == 'fc' else (1, 0.85, 0.45)
        text(head or (('TUMAN · ' + ('PROGNOZ' if act == 'fc' else 'FAKT' if act == 'fact' else 'FAKT VA PROGNOZ')) if L == 'uz' else ('ТУМАН · ' + ('ПРОГНОЗ' if act == 'fc' else 'ФАКТ' if act == 'fact' else 'ФАКТ И ПРОГНОЗ'))), 186, 62, 17, col, True)
        text(f"{FN.tdate(t, L)} · {t:%H:%M}", 186, 98, 30, (1, 1, 1), True)
        text(sub, 186, 124, 14, (0.70, 0.78, 0.88))
    return rgba_of(d)


def lower_third(L, line1, line2, x=60, y=H - 150, accent=(1, 0.85, 0.45)):
    def d(c):
        text = R._ctx_text(c)
        c.select_font_face('Inter', cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_BOLD); c.set_font_size(30); w = max(c.text_extents(line1)[4], 400) + 60
        A.rrect(c, x, y, w, 96, 14); c.set_source_rgba(0.04, 0.09, 0.16, 0.80); c.fill()
        c.rectangle(x, y + 14, 6, 68); c.set_source_rgb(*accent); c.fill()
        text(line1, x + 28, y + 44, 30, (1, 1, 1), True); text(line2, x + 28, y + 78, 18, (0.75, 0.82, 0.90), True)
    return rgba_of(d)


def timeline(L, now, k):
    def d(c):
        text = R._ctx_text(c); x0, x1, y = 700, W - 80, H - 54
        A.rrect(c, x0 - 30, y - 44, x1 - x0 + 60, 78, 16); c.set_source_rgba(0.04, 0.09, 0.16, 0.65); c.fill()
        xs = lambda q: x0 + (q + 4) / 10 * (x1 - x0)
        c.set_line_cap(cairo.LINE_CAP_ROUND); c.set_line_width(4)
        c.set_source_rgba(1, 0.85, 0.45, 0.9); c.move_to(x0, y); c.line_to(xs(min(k, 0)), y); c.stroke()
        if k > 0: c.set_source_rgba(0.55, 0.85, 1.0, 0.95); c.move_to(xs(0), y); c.line_to(xs(k), y); c.stroke()
        c.set_source_rgba(1, 1, 1, 0.25); c.move_to(xs(k), y); c.line_to(x1, y); c.stroke()
        for q in range(-4, 7):
            t = now + dt.timedelta(hours=q); c.set_source_rgba(1, 1, 1, 0.6); c.rectangle(xs(q) - 1, y - 6, 2, 12); c.fill()
            if q % 2 == 0 or q == 0: text(f'{t:%H:%M}', xs(q), y + 26, 13, (0.75, 0.82, 0.90), True, 'c')
        c.set_source_rgb(1, 1, 1); c.rectangle(xs(0) - 1.5, y - 18, 3, 36); c.fill(); text('HOZIR' if L == 'uz' else 'СЕЙЧАС', xs(0), y - 24, 13, (1, 1, 1), True, 'c')
        c.new_path(); c.arc(xs(k), y, 9, 0, 2 * math.pi); c.set_source_rgb(1, 1, 1); c.fill()
    return rgba_of(d)


def point_layer(L, cam, pts, xy, k, act, FC):
    """the stations and airports: pulsing rings, the measured value (fact) or the agreement (forecast)"""
    def d(c):
        text = R._ctx_text(c); boxes = []
        items = []
        for p in pts:
            x, y = cam.s(*xy[p['id']]); x, y = float(x), float(y)
            if not (30 < x < W - 30 and 150 < y < H - 120): continue
            if act == 'fact':
                o = p['obs'].get(str(k))
                if not o or o['vis'] is None: continue
                v = o['vis']; ci = FN.vclass(v); col = hexc(FN.VHEX[ci]) if v < 10000 else (0.85, 0.9, 0.95)
                strong = o['kind'] in ('fog', 'mist') or v < 2000
                r = 7 if strong else 4
                if strong:
                    for rr, aa in ((22, 0.10), (15, 0.22)): c.new_path(); c.arc(x, y, rr, 0, 2 * math.pi); c.set_source_rgba(*col, aa); c.fill()
                c.new_path()
                if p['src'] == 'METAR': c.rectangle(x - r, y - r, 2 * r, 2 * r)
                else: c.arc(x, y, r, 0, 2 * math.pi)
                c.set_source_rgb(*col); c.fill_preserve(); c.set_source_rgba(0, 0, 0, 0.6); c.set_line_width(1.2); c.stroke()
                if strong: items.append((x, y, f"{p[L].replace(' (aeroport)', ' aeroporti').replace(' (аэропорт)', ', аэропорт')} · {FN.vtxt(v, L)}" + (f" · {FN.KIND[L][o['kind']]}" if o['kind'] else ''), v))
            else:
                f = FC[p['id']][k]; m = f['models']
                if f['level'] is None: continue
                # four small dots around the point: one per estimate, lit when it gives fog
                for i, (nm, (_, col)) in enumerate(MODEL.items()):
                    a = i * math.pi / 2 + math.pi / 4; dx, dy = 9 * math.cos(a), 9 * math.sin(a)
                    on = nm in m and m[nm][1] is not None and m[nm][1] >= 2
                    c.new_path(); c.arc(x + dx, y + dy, 4.2 if on else 3, 0, 2 * math.pi)
                    c.set_source_rgba(*col, 1.0 if on else 0.28 if nm in m else 0.0); c.fill()
                if f['fog']: items.append((x, y, f"{p[L].replace(' (aeroport)', ' aeroporti').replace(' (аэропорт)', ', аэропорт')} · {f['fog']}/{f['n']}", -f['fog']))
        for x, y, s, pri in sorted(items, key=lambda t: t[3])[:8]:
            c.select_font_face('Inter', cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_BOLD); c.set_font_size(16); w = c.text_extents(s)[4] + 20
            for bx, by in ((x + 18, y - 14), (x - 18 - w, y - 14), (x - w / 2, y - 48), (x - w / 2, y + 20), (x + 30, y + 16), (x - 30 - w, y + 16)):
                b = (bx, by, bx + w, by + 28)
                if any(not (b[2] < o[0] or b[0] > o[2] or b[3] < o[1] or b[1] > o[3]) for o in boxes) or b[1] < 150 or b[3] > H - 120: continue
                boxes.append(b); A.rrect(c, bx, by, w, 28, 14); c.set_source_rgba(0.04, 0.09, 0.16, 0.82); c.fill()
                text(s, bx + 10, by + 20, 16, (1, 1, 1), True); break
    return rgba_of(d)


def main():
    ap = argparse.ArgumentParser(); ap.add_argument('out'); ap.add_argument('--data', required=True); ap.add_argument('--lang', default='uz')
    a = ap.parse_args(); D = pathlib.Path(a.data); out = pathlib.Path(a.out); out.mkdir(parents=True, exist_ok=True); L = a.lang
    J = json.load(open(D / 'now.json')); FC = FN.forecast(D, J); now = FN.P_(J['now'])
    MM = json.load(open(D / 'models.json')) if (D / 'models.json').exists() else {}; FM = json.load(open(D / 'fog_meta.json')) if (D / 'fog_meta.json').exists() else {}
    M = R.Map(); NM = Night(M)
    pts = [p for p in J['points'] if 55.8 <= p['lon'] <= 73.3 and 37.0 <= p['lat'] <= 45.7]
    xy = {p['id']: tuple(map(float, M.px(p['lon'], p['lat']))) for p in pts}
    VG = vignette(); tex = noise(W, H, 11)
    # the model fields on the map's pixels (visibility, m): IFS, GFS, AIFS at the forecast hour shown
    N_, S_ = FN.P_(J['now_utc']), FN.P_(J['start_utc']); off = int((N_ - S_).total_seconds() // 3600)
    gx, gy = np.meshgrid(np.arange(W) + 0.5, np.arange(H) + 0.5)
    lo, la = M.tr.transform(M.X0 + gx.ravel() * M.s, M.Y1 - gy.ravel() * M.s, direction='INVERSE'); lo = np.asarray(lo).reshape(H, W); la = np.asarray(la).reshape(H, W)
    ii = (la - FN.LAT[0]) / 0.1; jj = (lo - FN.LON[0]) / 0.1
    from scipy.ndimage import map_coordinates
    on_px = lambda F: map_coordinates(F, [ii, jj], order=1, mode='constant', cval=np.nan)
    V = np.load(D / 'fog_fields.npz')['V'] if (D / 'fog_fields.npz').exists() else None
    G = np.load(D / 'gfs.npz')['VIS'] if (D / 'gfs.npz').exists() else None
    Ai = np.load(D / 'aifs.npz')['V'] if (D / 'aifs.npz').exists() else None
    # where is the fog / mist now (the camera's goal): the points with a strong observation, else the forecast's agreement, else the valley
    hot = [xy[p['id']] for p in pts if '0' in p['obs'] and p['obs']['0']['vis'] is not None and (p['obs']['0']['kind'] in ('fog', 'mist') or p['obs']['0']['vis'] < 2000)]
    if hot:
        # the densest cluster: the point with the most neighbours within 200 px, then their mean
        best = max(hot, key=lambda q: sum(1 for r in hot if math.hypot(r[0] - q[0], r[1] - q[1]) < 200)); grp = [r for r in hot if math.hypot(r[0] - best[0], r[1] - best[1]) < 200]
        hx, hy = float(np.mean([r[0] for r in grp])), float(np.mean([r[1] for r in grp]))
    else: hx, hy = map(float, M.px(71.5, 40.7))
    xs_, ys_ = M.px(np.array([56, 73.2]), np.array([37.2, 45.6])); M.cx_uz, M.cy_uz = float(np.mean(xs_)), float(np.mean(ys_))
    runs = ' · '.join(x for x in [f"IFS {FM['run'][11:13]} UTC" if FM.get('run') else '', f"GFS {MM['gfs']['run'][11:13]} UTC" if 'gfs' in MM else '', f"AIFS {MM['aifs']['run'][11:13]} UTC" if 'aifs' in MM else ''] if x)

    # ── 1. the opening: the whole country at night, the camera about to fly in
    cam = Cam(M.cx_uz, M.cy_uz + 10, 1.0)
    im = NM.draw(cam, L); add_white(im, VG, (2, 6, 12))
    over(im, title_card(L, now, 'open', 'Kuzatuvlar va modellar · O‘zbekiston' if L == 'uz' else 'Наблюдения и модели · Узбекистан'))
    over(im, lower_third(L, 'Tuman va ko‘rinish' if L == 'uz' else 'Туман и видимость', ('Fakt: so‘nggi 4 soat · Prognoz: keyingi 6 soat' if L == 'uz' else 'Факт: последние 4 часа · Прогноз: следующие 6 часов')))
    cv2.imwrite(str(out / 'cine_1_open.png'), im[..., ::-1])

    # ── 2. the fact, now, close to the fog: the satellite's mist drifting, the points measured
    cam = Cam(hx, hy, 2.6)
    im = NM.draw(cam, L)
    if (D / 'sat_0.npy').exists():
        v, share = FN.sat_veil(M, np.load(D / 'sat_0.npy'))
        mask = cv2.warpAffine(v[..., 3], cam.affine(), (W, H), flags=cv2.INTER_LINEAR).astype(np.float32) / 255
        add_white(im, np.clip(mask * (0.55 + 0.75 * tex), 0, 0.85), (235, 242, 250))
    over(im, point_layer(L, cam, pts, xy, 0, 'fact', FC)); add_white(im, VG, (2, 6, 12))
    over(im, title_card(L, now, 'fact', ('Aeroportlar (METAR) · O‘zgidromet stansiyalari (SYNOP) · Meteosat-9' if L == 'uz' else 'Аэропорты (METAR) · станции Узгидромета (SYNOP) · Meteosat-9')))
    seen = sorted([(p, p['obs']['0']) for p in pts if '0' in p['obs'] and p['obs']['0']['vis'] is not None and (p['obs']['0']['kind'] in ('fog', 'mist') or p['obs']['0']['vis'] < 2000)], key=lambda t: (t[1]['kind'] not in ('fog', 'mist'), t[1]['vis']))   # the headline: an observed fog / mist first
    if seen:
        p, o = seen[0]; kind = FN.KIND[L].get(o['kind'], '') if o['kind'] else ''
        over(im, lower_third(L, f"{p[L]} · {FN.vtxt(o['vis'], L)}" + (f' · {kind}' if kind else ''), (f"{len(seen)} ta nuqtada ko‘rinish 2 km dan past yoki g‘ubor / tuman" if L == 'uz' else f"видимость ниже 2 км или дымка / туман в {len(seen)} точках")))
    over(im, timeline(L, now, 0))
    cv2.imwrite(str(out / 'cine_2_fact.png'), im[..., ::-1])

    # ── 3. the forecast: the models' agreement as fog on the map, each model alone in its small map, the agreement at the points
    k = 3; o = off + k
    F = {}
    if V is not None and o < len(V): F['IFS'] = on_px(V[o])
    if G is not None and o / 3 <= len(G) - 1: a_, q = int(o // 3), (o % 3) / 3; F['GFS'] = on_px(G[a_] * (1 - q) + G[min(a_ + 1, len(G) - 1)] * q)
    if Ai is not None and o % 3 == 0 and o // 3 < len(Ai) and np.isfinite(Ai[o // 3]).any(): F['AIFS'] = on_px(Ai[o // 3])
    n = max(1, len(F)); agree = sum((np.nan_to_num(f, nan=1e5) < 1000).astype(np.float32) for f in F.values()) / n
    cam = Cam(M.cx_uz + 40, M.cy_uz, 0.86, W / 2, 400)   # the country above the small maps
    im = NM.draw(cam, L, dim=0.08)
    fogm = cv2.warpAffine(cv2.GaussianBlur(agree, (0, 0), 3), cam.affine(), (W, H), flags=cv2.INTER_LINEAR)
    add_white(im, np.clip(fogm * (0.45 + 0.8 * tex), 0, 0.9), (225, 236, 248))
    over(im, point_layer(L, cam, pts, xy, k, 'fc', FC)); add_white(im, VG, (2, 6, 12))
    over(im, title_card(L, now + dt.timedelta(hours=k), 'fc', (f'Modellar kelishuvi · {runs}' if L == 'uz' else f'Согласие моделей · {runs}')))
    # the four small maps
    pw, ph, gap = 290, 170, 16; y0 = H - 120 - ph - 46; x_start = W - 4 * pw - 3 * gap - 40
    csm = Cam(M.cx_uz, M.cy_uz, pw / 1350, 0, 0)
    for i, nm in enumerate(MODEL):
        x0 = x_start + i * (pw + gap)
        def card(c, x0=x0, nm=nm):
            text = R._ctx_text(c); A.rrect(c, x0, y0, pw, ph + 46, 14); c.set_source_rgba(0.04, 0.09, 0.16, 0.88); c.fill()
            c.set_source_rgb(*MODEL[nm][1]); c.rectangle(x0, y0 + 12, 4, 22); c.fill(); text(MODEL[nm][0] if L == 'uz' else MODEL_RU[nm], x0 + 14, y0 + 29, 15, (1, 1, 1), True)
        over(im, rgba_of(card))
        # the small map: the navy land, the gold border, the model's fog area in its colour
        sub = np.zeros((ph, pw, 3), np.uint8); sub[:] = (np.array(LANDC) * 255 * 0.9).astype(np.uint8)
        A_ = np.float32([[csm.z, 0, -M.cx_uz * csm.z + pw / 2], [0, csm.z, -M.cy_uz * csm.z + ph / 2]])
        if nm in F:
            fm = cv2.warpAffine((np.nan_to_num(F[nm], nan=1e5) < 1000).astype(np.float32), A_, (pw, ph), flags=cv2.INTER_AREA)
            lowm = cv2.warpAffine(((np.nan_to_num(F[nm], nan=1e5) >= 1000) & (np.nan_to_num(F[nm], nan=1e5) < 3000)).astype(np.float32), A_, (pw, ph), flags=cv2.INTER_AREA)
            col = np.array(MODEL[nm][1]) * 255
            sub[:] = (sub * (1 - lowm[..., None] * 0.35) + col * lowm[..., None] * 0.35).astype(np.uint8)
            sub[:] = (sub * (1 - fm[..., None]) + col * fm[..., None]).astype(np.uint8)
        def subdraw(c, nm=nm):
            st = json.load(open(ROOT / 'tools' / 'geo' / 'osmon_borders.json'))['lines']['state']
            for l in st:
                arr = np.asarray(l); X_, Y_ = M.px(arr[:, 0], arr[:, 1]); X_ = (X_ - M.cx_uz) * csm.z + pw / 2; Y_ = (Y_ - M.cy_uz) * csm.z + ph / 2
                c.move_to(X_[0], Y_[0])
                for p_, q_ in zip(X_[1:], Y_[1:]): c.line_to(p_, q_)
            c.set_source_rgb(*GOLD); c.set_line_width(1.4); c.stroke()
            if nm == 'KUZ':   # the 4th estimate exists only at the points
                for p in pts:
                    f = FC[p['id']][k]['models'].get('KUZ')
                    if not f: continue
                    X_, Y_ = M.px(p['lon'], p['lat']); X_ = (X_ - M.cx_uz) * csm.z + pw / 2; Y_ = (Y_ - M.cy_uz) * csm.z + ph / 2
                    lv = f[1]; c.new_path(); c.arc(float(X_), float(Y_), 3.5 if lv >= 2 else 2.2, 0, 2 * math.pi)
                    c.set_source_rgba(*MODEL['KUZ'][1], 1.0 if lv >= 2 else 0.55 if lv == 1 else 0.22); c.fill()
        sb = rgba_of(subdraw, pw, ph); a_ = sb[..., 3:4].astype(np.float32) / 255; sub[:] = (sb[..., :3] + sub * (1 - a_)).astype(np.uint8)
        im[y0 + 46:y0 + 46 + ph, x0:x0 + pw] = sub
        if nm not in F and nm != 'KUZ':   # AIFS between its 6-hour steps: said on the small map (drawn after it)
            over(im, rgba_of(lambda c, x0=x0: R._ctx_text(c)(('bu soatda qadam yo‘q (6 soatda bir)' if L == 'uz' else 'нет шага в этот час (раз в 6 ч)'), x0 + pw / 2, y0 + 46 + ph / 2 + 5, 14, (0.85, 0.88, 0.95), True, 'c')))
    # the agreement legend
    def leg(c):
        text = R._ctx_text(c); x, y = 40, H - 300
        A.rrect(c, x, y, 470, 150, 14); c.set_source_rgba(0.04, 0.09, 0.16, 0.82); c.fill()
        text('Modellar kelishuvi' if L == 'uz' else 'Согласие моделей', x + 20, y + 32, 17, (1, 1, 1), True)
        for i, (lab, a_) in enumerate([('1 ta', 0.33), ('2 ta', 0.66), ('3 ta', 1.0)] if L == 'uz' else [('1', 0.33), ('2', 0.66), ('3', 1.0)]):
            A.rrect(c, x + 20 + i * 140, y + 50, 120, 26, 8); c.set_source_rgba(0.88, 0.93, 0.98, 0.25 + 0.65 * a_); c.fill()
            text(lab + (' model' if L == 'uz' else ' мод.'), x + 80 + i * 140, y + 70, 14, (0.04, 0.09, 0.16), True, 'c')
        text(('Oq tuman — ko‘rinish < 1 km beradigan modellar; nuqta atrofidagi' if L == 'uz' else 'Белый туман — модели с видимостью < 1 км; четыре огонька'), x + 20, y + 106, 13, (0.75, 0.82, 0.90))
        text(('to‘rt chiroq — har bir baho (yonsa — tuman)' if L == 'uz' else 'у точки — четыре оценки (горит — туман)'), x + 20, y + 126, 13, (0.75, 0.82, 0.90))
    over(im, rgba_of(leg))
    over(im, timeline(L, now, k))
    cv2.imwrite(str(out / 'cine_3_forecast.png'), im[..., ::-1])
    json.dump(dict(now=J['now'], hot=[hx, hy], models=MM, ifs=FM.get('run'), sat=J['sat'], fields=list(F)), open(out / 'cine.json', 'w'), ensure_ascii=False, indent=1)
    print('control frames', out)


if __name__ == '__main__':
    main()
