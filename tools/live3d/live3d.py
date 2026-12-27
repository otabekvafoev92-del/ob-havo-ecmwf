"""OSMON LIVE · Joriy ob-havo — the 3D film of the weather observed now (the owner's brief, 26.12.2026 20:47).

The real relief (terrain tiles: SRTM and other open DEMs, ~600 m), our own renderer (terrain.c: ray marching over the heights, sun and
shadows, aerial perspective, a volumetric fog layer that fills the valleys up to its top and flows round the slopes), 3D snow particles
occluded by the mountains, the borders and the cities projected from the same camera. No paid services, no neural-network geography.

  python live3d.py OUT --scenario demo1.json [--fmt v|h] [--scale 0.67]     → OUT/<name>_<fmt>.mp4, OUT/<name>.json (captions, narration)

A scenario: {"name", "title_uz", "time": "2026-12-26T08:30", "demo": true, "events": [{"kind": fog|snow|snow_heavy|mix|frz_fog,
  "lon", "lat", "place_uz", "place_ru", "region_uz", "src_uz", "vis": m, "temp": °C, "radius": km}], "cities": [{"name_uz", "lon", "lat", "temp", "kind"}]}
"""
import argparse, ctypes, datetime as dt, io, json, math, os, pathlib, subprocess, sys
import numpy as np, cv2

HERE = pathlib.Path(__file__).resolve().parent; ROOT = HERE.parents[1]
sys.path[:0] = [str(ROOT / 'tools' / 'radar'), str(ROOT / 'tools' / 'osmon')]
os.environ.setdefault('OMP_NUM_THREADS', str(os.cpu_count() or 2))
import cairocffi as cairo

LON0, LON1, LAT0, LAT1 = 50.5, 79.5, 30.5, 51.0   # wider north–south: the vertical film's country view stays on the relief
LATC = 41.0; KX = 111.32 * math.cos(math.radians(LATC)); KY = 110.57; DX = 0.5
GW, GH = int((LON1 - LON0) * KX / DX), int((LAT1 - LAT0) * KY / DX)
ZX = 1.9                                     # the vertical exaggeration (the relief reads in a film)
GOLD = (0xE8 / 255, 0xB8 / 255, 0x4B / 255)
hexc = lambda h: tuple(int(h[i:i + 2], 16) / 255 for i in (1, 3, 5))


def xy(lon, lat): return (np.asarray(lon) - LON0) * KX, (LAT1 - np.asarray(lat)) * KY


# ── the relief ─────────────────────────────────────────────────────────────────────────────────────────────────────────────────────
def dem(cache):
    """heights (m) on the film's grid from the open terrain tiles (AWS Terrain Tiles, terrarium PNG, zoom 9 ≈ 230 m; SRTM and other open
    DEMs), kept in cache. Local runs can pass a ready cache."""
    if cache and pathlib.Path(cache).exists(): return np.load(cache)['h']
    import requests
    from PIL import Image
    from concurrent.futures import ThreadPoolExecutor
    z = 9; n = 2 ** z
    tx = lambda lo: (lo + 180) / 360 * n
    ty = lambda la: (1 - np.log(np.tan(np.radians(la)) + 1 / np.cos(np.radians(la))) / math.pi) / 2 * n
    x0, x1, y0, y1 = int(tx(LON0)), int(tx(LON1)), int(ty(LAT1)), int(ty(LAT0))
    M = np.zeros(((y1 - y0 + 1) * 256, (x1 - x0 + 1) * 256), np.float32)
    def one(XY):
        X, Y = XY
        for k in range(5):
            try:
                r = requests.get(f'https://s3.amazonaws.com/elevation-tiles-prod/terrarium/{z}/{X}/{Y}.png', timeout=60)
                if r.ok:
                    a = np.asarray(Image.open(io.BytesIO(r.content)).convert('RGB')).astype(np.float32)
                    return X, Y, a[..., 0] * 256 + a[..., 1] + a[..., 2] / 256 - 32768
            except Exception: pass
        return X, Y, None
    miss = 0
    for X, Y, a in ThreadPoolExecutor(16).map(one, [(X, Y) for X in range(x0, x1 + 1) for Y in range(y0, y1 + 1)]):
        if a is None: miss += 1; continue
        M[(Y - y0) * 256:(Y - y0 + 1) * 256, (X - x0) * 256:(X - x0 + 1) * 256] = a
    if miss: raise SystemExit(f'terrain tiles missing: {miss}')
    gx, gy = np.meshgrid(np.arange(GW) * DX, np.arange(GH) * DX)
    lon = LON0 + gx / KX; lat = LAT1 - gy / KY
    px = ((lon + 180) / 360 * n - x0) * 256; py = (ty(lat) - y0) * 256
    h = cv2.remap(M, px.astype(np.float32), py.astype(np.float32), cv2.INTER_AREA if False else cv2.INTER_LINEAR)
    h = np.maximum(h, -30).astype(np.float32)
    if cache: np.savez_compressed(cache, h=h)
    return h


def albedo(h, water_mask):
    """the ground's colour (no shading — the renderer lights it): plains, foothills, rock, the high snow and ice (above ~3600 m), water"""
    stops = [(-50, '#B7B48C'), (150, '#D2C59B'), (450, '#D9C99C'), (900, '#C2A77D'), (1600, '#A08465'), (2400, '#8B7765'), (3200, '#8F8A86'), (3900, '#B9BEC4'), (4600, '#DDE3E9'), (5400, '#F1F4F7')]
    zs = np.array([a for a, _ in stops], np.float32); cs = np.array([hexc(c) for _, c in stops], np.float32) * 255
    col = np.stack([np.interp(h, zs, cs[:, k]) for k in range(3)], -1)
    col[water_mask] = np.array(hexc('#3F7FB0')) * 255
    rng = np.random.default_rng(2); nz = cv2.GaussianBlur(rng.random(h.shape).astype(np.float32), (0, 0), 1.2)
    col *= (0.94 + 0.12 * nz)[..., None]
    return np.clip(col, 0, 255).astype(np.uint8)


def country(shape):
    """Uzbekistan on the film's grid (1 inside, soft edge): the country bright, the neighbours quieter"""
    B = json.load(open(ROOT / 'tools' / 'geo' / 'osmon_borders.json'))
    S = cairo.ImageSurface(cairo.FORMAT_A8, shape[1], shape[0]); c = cairo.Context(S)
    for ring in B['uz']:
        r = np.asarray(ring); X, Y = xy(r[:, 0], r[:, 1]); X, Y = X / DX, Y / DX; c.move_to(X[0], Y[0])
        for p, q in zip(X[1:], Y[1:]): c.line_to(p, q)
        c.close_path()
    c.fill(); S.flush()
    m = (np.frombuffer(S.get_data(), np.uint8).reshape(shape[0], S.get_stride())[:, :shape[1]] / 255.0).astype(np.float32)
    return cv2.GaussianBlur(m, (0, 0), 3)


def water(shape):
    Ly = json.load(open(ROOT / 'tools' / 'radar' / 'layers_uz.json'))
    S = cairo.ImageSurface(cairo.FORMAT_A8, shape[1], shape[0]); c = cairo.Context(S)
    for g in Ly['water']:
        for poly in (g['coordinates'] if g['type'] == 'MultiPolygon' else [g['coordinates']]):
            for ring in poly:
                r = np.asarray(ring); X, Y = xy(r[:, 0], r[:, 1]); X, Y = X / DX, Y / DX; c.move_to(X[0], Y[0])
                for p, q in zip(X[1:], Y[1:]): c.line_to(p, q)
                c.close_path()
    c.set_fill_rule(cairo.FILL_RULE_EVEN_ODD); c.fill(); S.flush()
    return np.frombuffer(S.get_data(), np.uint8).reshape(shape[0], S.get_stride())[:, :shape[1]] > 128


# ── the camera ─────────────────────────────────────────────────────────────────────────────────────────────────────────────────────
class Cam:
    def __init__(self, tx_, ty_, dist, pitch, yaw, fov, OW, OH, hgt):
        """looking at the ground point (tx_, ty_) (km), from dist km away, pitch degrees down, yaw from north (clockwise)"""
        tz = hgt(tx_, ty_) * ZX / 1000
        p, y = math.radians(pitch), math.radians(yaw)
        fwd = np.array([math.sin(y) * math.cos(p), -math.cos(y) * math.cos(p), -math.sin(p)])   # (east, south, up)
        self.pos = np.array([tx_, ty_, tz]) - fwd * dist
        self.f = fwd / np.linalg.norm(fwd); r = np.cross([0, 0, 1], self.f); self.r = r / np.linalg.norm(r); self.u = np.cross(self.f, self.r)
        self.tf = math.tan(math.radians(fov / 2)); self.OW, self.OH = OW, OH
    def arr(self): return np.array(list(self.pos) + list(self.f) + list(self.r) + list(self.u) + [self.tf], np.float32)
    def project(self, X, Y, Z):
        v = np.stack([np.asarray(X) - self.pos[0], np.asarray(Y) - self.pos[1], np.asarray(Z) - self.pos[2]], -1)
        zc = v @ self.f; xc = v @ self.r; yc = v @ self.u
        sx = ((xc / np.maximum(zc, 1e-3)) / (self.tf * self.OW / self.OH) + 1) * self.OW / 2; sy = (1 - (yc / np.maximum(zc, 1e-3)) / self.tf) * self.OH / 2
        return sx, sy, zc


def ease(t): t = min(1.0, max(0.0, t)); return t * t * (3 - 2 * t)


# ── the weather in the scene ───────────────────────────────────────────────────────────────────────────────────────────────────────
VIS_SIG = lambda vis: float(np.clip(3.912 / max(0.03, vis / 1000.0), 0.4, 40.0))   # Koschmieder: the extinction (1/km) of a visibility


def _noise(shape, seed=5):
    rng = np.random.default_rng(seed); out = np.zeros(shape, np.float32)
    for k, amp in ((14, 0.5), (40, 0.3), (110, 0.2)):
        g = rng.random((max(2, shape[0] // k), max(2, shape[1] // k))).astype(np.float32); out += amp * cv2.resize(g, (shape[1], shape[0]), interpolation=cv2.INTER_CUBIC)
    return np.clip((out - out.min()) / (out.max() - out.min()), 0, 1)


NOISE = NOISE2 = None


def fog_fields(h, events):
    """the fog layer: around each fog report a level surface (the valley floor + a thickness that grows as the visibility drops) — the fog
    fills the ground below it; the extinction follows the observed visibility; the edge of the area fades (not a whole region)"""
    ftop = np.full(h.shape, -9.0, np.float32); fsig = np.zeros(h.shape, np.float32)
    hs = cv2.GaussianBlur(h, (0, 0), 6)
    gy, gx = np.mgrid[0:h.shape[0], 0:h.shape[1]].astype(np.float32)
    for e in events:
        if e['kind'] not in ('fog', 'frz_fog', 'mist') and not e.get('fog'): continue
        X, Y = xy(e['lon'], e['lat']); i, j = int(X / DX), int(Y / DX); R = e.get('radius', 35) / DX
        y0, y1, x0, x1 = max(0, int(j - R * 1.3)), min(h.shape[0], int(j + R * 1.3)), max(0, int(i - R * 1.3)), min(h.shape[1], int(i + R * 1.3))
        floor = float(np.percentile(hs[y0:y1, x0:x1], 8))
        hst = float(h[min(max(j, 0), h.shape[0] - 1), min(max(i, 0), h.shape[1] - 1)])
        if hst - floor > 400: floor = hst - 150; R = min(R, 18 / DX)     # a mountain station in fog = the cloud on the mountain, round the station
        else: floor = max(floor, hst - 60)                                  # the observing station is always inside its fog
        vis = e.get('vis') or 800; thick = 90 + 260 * float(np.clip((1000 - vis) / 900, 0, 1)) if e['kind'] != 'mist' else 70
        nz = NOISE[y0:y1, x0:x1]
        d = np.hypot(gx[y0:y1, x0:x1] - i, gy[y0:y1, x0:x1] - j) / R * (0.75 + 0.5 * nz); w = np.clip((1.35 - d) / 0.55, 0, 1); w = w * w * (3 - 2 * w)   # a ragged natural edge, not a disc
        lvl = (floor + thick * (0.85 + 0.3 * nz)) * ZX / 1000 - (1 - w) * 0.6
        ftop[y0:y1, x0:x1] = np.maximum(ftop[y0:y1, x0:x1], np.where(w > 0, lvl, -9))
        sg = VIS_SIG(vis) * (0.55 if e['kind'] != 'mist' else 0.12)
        fsig[y0:y1, x0:x1] = np.maximum(fsig[y0:y1, x0:x1], sg * w * (0.55 + 0.7 * nz))
    return ftop, fsig


def cloud_fields(h, events):
    """the snow cloud: a patchy deck above each snow report (its base ~0.9 km above the ground, ~1.6 km thick; heavy snow: lower, denser)"""
    cs = np.zeros(h.shape, np.float32); cb = np.full(h.shape, 99.0, np.float32); ct = np.full(h.shape, 99.0, np.float32)
    gy, gx = np.mgrid[0:h.shape[0], 0:h.shape[1]].astype(np.float32); hs = cv2.GaussianBlur(h, (0, 0), 20)
    any_ = False
    for e in events:
        if e['kind'] not in ('snow', 'snow_heavy', 'mix'): continue
        any_ = True; X, Y = xy(e['lon'], e['lat']); i, j = int(X / DX), int(Y / DX); R = e.get('radius', 30) * 1.5 / DX
        y0, y1, x0, x1 = max(0, int(j - R * 1.3)), min(h.shape[0], int(j + R * 1.3)), max(0, int(i - R * 1.3)), min(h.shape[1], int(i + R * 1.3))
        d = np.hypot(gx[y0:y1, x0:x1] - i, gy[y0:y1, x0:x1] - j) / R; w = np.clip((1.3 - d) / 0.5, 0, 1); w = w * w * (3 - 2 * w)
        nz = NOISE2[y0:y1, x0:x1]; heavy = e['kind'] == 'snow_heavy'
        dens = (0.40 if heavy else 0.16) * w * np.clip((nz - 0.42) / 0.4, 0, 1) ** 1.2
        base = (np.maximum(hs[y0:y1, x0:x1], float(np.percentile(h[y0:y1, x0:x1], 40))) + (900 if heavy else 1300)) * ZX / 1000
        cs[y0:y1, x0:x1] = np.maximum(cs[y0:y1, x0:x1], dens)
        cb[y0:y1, x0:x1] = np.where(dens > 0, np.minimum(cb[y0:y1, x0:x1], base), cb[y0:y1, x0:x1])
        ct[y0:y1, x0:x1] = np.where(dens > 0, cb[y0:y1, x0:x1] + (0.9 + 0.9 * nz) * ZX, ct[y0:y1, x0:x1])
    return cb, ct, (cs if any_ else None)


class Snow:
    """3D snow: flakes in a column round each snow report (the intensity sets their number), falling, drifting with the wind"""
    def __init__(self, events, hgt, CB=None):
        self.P = []
        rng = np.random.default_rng(9)
        for e in events:
            if e['kind'] not in ('snow', 'snow_heavy', 'mix'): continue
            n = {'snow': 7000, 'snow_heavy': 15000, 'mix': 6000}[e['kind']]; X, Y = xy(e['lon'], e['lat']); R = e.get('radius', 30)
            a = rng.random(n) * 2 * math.pi; r = R * 0.55 * np.abs(rng.standard_normal(n)); px = X + r * np.cos(a); py = Y + r * np.sin(a)
            base = np.array([hgt(x_, y_) for x_, y_ in zip(px, py)]) * ZX / 1000
            cbase = np.array([CB[int(np.clip(y_ / DX, 0, GH - 1)), int(np.clip(x_ / DX, 0, GW - 1))] for x_, y_ in zip(px, py)]) if CB is not None else base + 2.5
            cbase = np.where(cbase > 90, base + 2.0, cbase)
            self.P.append(dict(x=px, y=py, base=base, top=cbase, ph=rng.random(n), v=0.25 + rng.random(n) * 0.15,
                               sz=0.6 + rng.random(n) ** 3 * 2.4, mix=e['kind'] == 'mix', wind=e.get('wind', (0.6, 0.2))))
    def draw(self, cam, depth, t, scale):
        H_, W_ = depth.shape; lay = np.zeros((H_, W_), np.float32); rain = np.zeros((H_, W_), np.float32)
        for S in self.P:
            q = (S['ph'] + t * S['v'] * 0.35) % 1.0; z = S['top'] - q * (S['top'] - S['base'])
            x = S['x'] + S['wind'][0] * q * 3 + np.sin(t * 1.4 + S['ph'] * 20) * 0.15; y = S['y'] + S['wind'][1] * q * 3
            sx, sy, zc = cam.project(x, y, z)
            ok = (zc > 0.2) & (sx >= 0) & (sx < W_ - 1) & (sy >= 0) & (sy < H_ - 1)
            sx, sy, zc, sz = sx[ok].astype(int), sy[ok].astype(int), zc[ok], S['sz'][ok]
            vis = zc < depth[sy, sx] + 0.05          # behind a mountain: hidden
            sx, sy, zc, sz = sx[vis], sy[vis], zc[vis], sz[vis]
            size = np.clip(sz * 240.0 / zc * scale, 0.7, 6); al = np.clip(1.3 - zc / 500, 0.45, 0.95)
            for lo, hi in ((0, 1.6), (1.6, 3.2), (3.2, 99)):
                m = (size >= lo) & (size < hi)
                if not m.any(): continue
                l = np.zeros((H_, W_), np.float32); np.maximum.at(l, (sy[m], sx[m]), al[m])
                k = int(max(1, (lo + min(hi, 7)) / 2))
                l = cv2.dilate(l, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (max(1, k), max(2, int(k * 2.4)))))
                (rain if S['mix'] and lo == 0 else lay)[:] = np.maximum(rain if S['mix'] and lo == 0 else lay, cv2.GaussianBlur(l, (0, 0), 0.7 + k * 0.35))
        return lay, rain


# ── the overlays (cairo) ───────────────────────────────────────────────────────────────────────────────────────────────────────────
def rgba(draw, W, H):
    S = cairo.ImageSurface(cairo.FORMAT_ARGB32, W, H); c = cairo.Context(S); draw(c); S.flush()
    a = np.frombuffer(S.get_data(), np.uint8).reshape(H, W, 4); return np.dstack([a[..., 2], a[..., 1], a[..., 0], a[..., 3]]).copy()


def over(dst, src):
    a = src[..., 3:4].astype(np.float32) / 255; dst[:] = (src[..., :3] + dst * (1 - a)).clip(0, 255).astype(np.uint8)


def text(c, s, x, y, size, col, bold=True, align='l', shadow=True):
    c.select_font_face('Inter', cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_BOLD if bold else cairo.FONT_WEIGHT_NORMAL); c.set_font_size(size)
    e = c.text_extents(s); xx = x if align == 'l' else x - e[4] if align == 'r' else x - e[4] / 2
    if shadow:
        c.set_source_rgba(0, 0, 0, 0.45); c.move_to(xx + 1.5, y + 1.5); c.show_text(s)
    c.set_source_rgb(*col); c.move_to(xx, y); c.show_text(s); return e[4]


def icon(c, x, y, s, cty):
    """the observed sky of an airport: clear (sun / moon at night), partly cloudy, cloudy, overcast; mist as lines"""
    n8 = cty.get('n8'); night = cty.get('night', False); mist = cty.get('mist', False)
    def cloud(cx, cy, k, col):
        c.new_path()
        for dx_, dy_, r_ in ((-14, 4, 11), (0, -4, 15), (15, 3, 11), (0, 8, 11)):
            c.new_sub_path(); c.arc(cx + dx_ * k, cy + dy_ * k, r_ * k, 0, 6.283)
        c.set_source_rgb(*col); c.fill()
    def sun(cx, cy, k):
        if night:
            c.new_path(); c.arc(cx, cy, 11 * k, 0, 6.283); c.set_source_rgb(0.93, 0.93, 0.82); c.fill()
            c.new_path(); c.arc(cx + 6 * k, cy - 4 * k, 9.5 * k, 0, 6.283); c.set_source_rgb(0.20, 0.24, 0.32); c.fill()
        else:
            c.set_source_rgb(1.0, 0.78, 0.25)
            for i in range(8):
                a_ = i * math.pi / 4; c.move_to(cx + math.cos(a_) * 14 * k, cy + math.sin(a_) * 14 * k); c.line_to(cx + math.cos(a_) * 19 * k, cy + math.sin(a_) * 19 * k)
            c.set_line_width(2.4 * k); c.stroke(); c.new_path(); c.arc(cx, cy, 10 * k, 0, 6.283); c.fill()
    if n8 is None and not mist: return
    if n8 is not None and n8 <= 1: sun(x, y, s)
    elif n8 is not None and n8 <= 5: sun(x - 9 * s, y - 7 * s, s * 0.9); cloud(x + 4 * s, y + 3 * s, s * 0.85, (0.95, 0.96, 0.98))
    elif n8 is not None: cloud(x, y, s, (0.80, 0.83, 0.88) if n8 >= 8 else (0.90, 0.92, 0.95))
    if mist:
        c.set_source_rgba(0.92, 0.94, 0.97, 0.95); c.set_line_width(2.6 * s)
        for i, w_ in enumerate((22, 16, 22)): c.move_to(x - w_ * s, y + (20 + i * 6) * s); c.line_to(x + w_ * s, y + (20 + i * 6) * s)
        c.stroke()


def PG(c, a):
    """a layer with its own opacity only while it fades (a full-frame group costs ~10 ms; at full opacity it is drawn straight)"""
    if a < 0.999: c.push_group()


def PP(c, a):
    if a < 0.999: c.pop_group_to_source(); c.paint_with_alpha(max(0.0, a))


# ── Broadcast 3.0 (the owner's brief, 27.12.2026 22:27): a light natural map, a thin gold border, lower thirds, one scene per group ──
INK = (0x14 / 255, 0x2B / 255, 0x45 / 255); BLUE = (0x16 / 255, 0x76 / 255, 0xC5 / 255); WARM = (0xD9 / 255, 0x6A / 255, 0x10 / 255)
NEIGH = [('QOZOG‘ISTON', 66.0, 45.9), ('QIRG‘IZISTON', 75.0, 41.75), ('TOJIKISTON', 71.2, 38.75), ('TURKMANISTON', 58.8, 39.4), ('AFG‘ONISTON', 66.6, 35.9)]
CENTRES = [('Toshkent', 69.24, 41.30), ('Nukus', 59.61, 42.46), ('Urganch', 60.63, 41.55), ('Buxoro', 64.42, 39.77), ('Navoiy', 65.38, 40.10), ('Qarshi', 65.79, 38.86),
           ('Termiz', 67.28, 37.22), ('Samarqand', 66.96, 39.65), ('Jizzax', 67.84, 40.12), ('Guliston', 68.78, 40.49), ('Nurafshon', 69.36, 41.04),
           ('Namangan', 71.67, 41.00), ('Andijon', 72.34, 40.78), ('Farg‘ona', 71.78, 40.39)]
WORDS = {'fog': 'Tuman', 'frz_fog': 'Muzlovchi tuman', 'snow': 'Qor yog‘moqda', 'snow_heavy': 'Kuchli qor', 'mix': 'Qor aralash yomg‘ir', 'mist': 'G‘ubor'}
MON = ['yanvar', 'fevral', 'mart', 'aprel', 'may', 'iyun', 'iyul', 'avgust', 'sentabr', 'oktabr', 'noyabr', 'dekabr']
def tcol(t): return BLUE if round(t) < 0 else WARM if round(t) > 0 else INK
def tstr(t): r = round(t); return ('+' if r > 0 else '−' if r < 0 else '') + f'{abs(r)}°'
def ease2(t): t = min(1.0, max(0.0, t)); return t * t * t * (t * (6 * t - 15) + 10)   # smoother start and stop than smoothstep


def rr(c, x, y, w, h, r):
    c.new_path(); c.arc(x + w - r, y + r, r, -math.pi / 2, 0); c.arc(x + w - r, y + h - r, r, 0, math.pi / 2); c.arc(x + r, y + h - r, r, math.pi / 2, math.pi); c.arc(x + r, y + r, r, math.pi, 1.5 * math.pi); c.close_path()


def font(c, size, w='bold'):
    c.select_font_face('Inter', cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_BOLD if w == 'bold' else cairo.FONT_WEIGHT_NORMAL); c.set_font_size(size)


def tw(c, s, size, w='bold'): font(c, size, w); return c.text_extents(s)[4]


def put(c, s, x, y, size, col, w='bold', align='l', a=1.0):
    font(c, size, w); e = c.text_extents(s); xx = x if align == 'l' else x - e[4] if align == 'r' else x - e[4] / 2
    c.set_source_rgba(*col, a); c.move_to(xx, y); c.show_text(s); return e[4]


def halo(c, s, x, y, size, col=(1, 1, 1), w='bold', align='l', a=1.0, hcol=(0.08, 0.12, 0.18)):
    """a map label: the text with a soft dark outline (reads on any ground)"""
    font(c, size, w); e = c.text_extents(s); xx = x if align == 'l' else x - e[4] if align == 'r' else x - e[4] / 2
    c.move_to(xx, y); c.text_path(s); c.set_source_rgba(*hcol, 0.55 * a); c.set_line_width(size * 0.16); c.set_line_join(cairo.LINE_JOIN_ROUND); c.stroke()
    c.set_source_rgba(*col, a); c.move_to(xx, y); c.show_text(s); return e[4]


def marker(c, x, y, kind, s, a=1.0, pulse=0.0):
    """an airport: a square; a weather station: a circle (the brief); gold with a dark rim"""
    if pulse > 0:
        c.new_path(); c.arc(x, y, (11 + 12 * pulse) * s, 0, 6.283); c.set_source_rgba(*GOLD, 0.30 * (1 - pulse) * a); c.fill()
    if kind == 'metar': c.new_path(); c.rectangle(x - 6.5 * s, y - 6.5 * s, 13 * s, 13 * s)
    else: c.new_path(); c.arc(x, y, 7 * s, 0, 6.283)
    c.set_source_rgba(*GOLD, a); c.fill_preserve(); c.set_source_rgba(0.08, 0.12, 0.18, 0.85 * a); c.set_line_width(1.8 * s); c.stroke()


LBC = {}   # the side each label took in a shot: kept for the whole shot, so a label never jumps (the camera brief, 27.12.2026)


class Labels:
    """greedy placement: each label takes the first free side of its point (right, left, above, below) inside the safe area — once per shot"""
    def __init__(self, safe, shot=None): self.box = []; self.safe = safe; self.shot = shot
    def place(self, x, y, w, h, gap, key=None):
        k = (self.shot, key) if key else None
        if k in LBC:
            dx, dy = LBC[k]; self.box.append((x + dx, y + dy - h * 0.75, x + dx + w, y + dy + h * 0.35)); return x + dx, y + dy
        for dx, dy in ((gap, -h * 0.25), (-gap - w, -h * 0.25), (-w / 2, -gap - h * 0.9), (-w / 2, gap + h * 0.55)):
            b = (x + dx, y + dy - h * 0.75, x + dx + w, y + dy + h * 0.35)
            s = self.safe
            if b[0] < s[0] or b[2] > s[2] or b[1] < s[1] or b[3] > s[3]: continue
            if any(not (b[2] < q[0] or b[0] > q[2] or b[3] < q[1] or b[1] > q[3]) for q in self.box): continue
            self.box.append(b)
            if k: LBC[k] = (dx, dy)
            return x + dx, y + dy
        return None
    def block(self, b): self.box.append(b)


def sky(c, x, y, s, cty):
    n8 = cty.get('n8'); night = cty.get('night', False)
    def cloud(cx, cy, k, col):
        c.new_path()
        for dx_, dy_, r_ in ((-6, 2, 5), (0, -2, 7), (7, 2, 5), (0, 4, 5)): c.new_sub_path(); c.arc(cx + dx_ * k, cy + dy_ * k, r_ * k, 0, 6.283)
        c.set_source_rgb(*col); c.fill()
    def sun(cx, cy, k):
        if night:
            c.new_path(); c.arc(cx, cy, 7 * k, 0, 6.283); c.set_source_rgb(0.30, 0.40, 0.62); c.fill()
            c.new_path(); c.arc(cx + 4 * k, cy - 3 * k, 6 * k, 0, 6.283); c.set_source_rgb(1, 1, 1); c.fill()
        else:
            c.new_path(); c.arc(cx, cy, 6.5 * k, 0, 6.283); c.set_source_rgb(0.98, 0.66, 0.10); c.fill()
    if n8 is None: return
    if n8 <= 1: sun(x, y, s)
    elif n8 <= 5: sun(x - 3 * s, y - 3 * s, s * 0.8); cloud(x + 2 * s, y + 2 * s, s * 0.75, (0.55, 0.60, 0.68))
    else: cloud(x, y, s * 0.9, (0.50, 0.55, 0.62))


def groups(EV, km=170):
    """events closer than ~170 km share one scene (e.g. Andijon and Farg‘ona: the Fergana valley, two cards)"""
    G = []
    for e in EV:
        for g in G:
            if any(math.hypot((e['lon'] - f['lon']) * 84, (e['lat'] - f['lat']) * 111) < km for f in g): g.append(e); break
        else: G.append([e])
    return G


def main():
    ap = argparse.ArgumentParser(); ap.add_argument('out'); ap.add_argument('--scenario', required=True); ap.add_argument('--fmt', default='h')
    ap.add_argument('--scale', type=float, default=0.67); ap.add_argument('--cache', default=''); ap.add_argument('--peek', default=''); ap.add_argument('--fast', action='store_true'); ap.add_argument('--timing', default='')
    ap.add_argument('--stills', action='store_true')
    a = ap.parse_args(); out = pathlib.Path(a.out); out.mkdir(parents=True, exist_ok=True)
    SC = json.load(open(a.scenario)); EV = SC['events']; name = SC['name']; V = a.fmt == 'v'
    FW, FH = (1080, 1920) if V else (1920, 1080); OW, OH = int(FW * a.scale) // 2 * 2, int(FH * a.scale) // 2 * 2
    sc = FW / 1080 if V else FH / 1080
    H0 = dem(a.cache or None); wm = water(H0.shape); H0[wm] = np.minimum(H0[wm], H0[wm].min() + 1)
    HZ = (H0 * ZX / 1000).astype(np.float32); ALB = albedo(H0, wm).astype(np.float32)
    UZ = country(H0.shape)[..., None]
    # the natural palette everywhere (the brief: no grey-blue neighbours); the neighbours a little paler, Uzbekistan as it is
    grey = ALB.mean(-1, keepdims=True); pale = (ALB * 0.70 + grey * 0.30) * 0.92 + 255 * 0.08
    ALB = np.clip(ALB * UZ + pale * (1 - UZ), 0, 255).astype(np.uint8)
    def hgt(X, Y):
        i = int(np.clip(X / DX, 0, GW - 1)); j = int(np.clip(Y / DX, 0, GH - 1)); return float(H0[j, i])
    global NOISE, NOISE2; NOISE = _noise(H0.shape); NOISE2 = _noise(H0.shape, 11)
    FT, FS = fog_fields(H0, EV); CB, CT, CS = cloud_fields(H0, EV); SN = Snow(EV, hgt, CB)
    so = str(HERE / 'libterrain.so')
    if not pathlib.Path(so).exists() or pathlib.Path(so).stat().st_mtime < (HERE / 'terrain.c').stat().st_mtime:
        subprocess.run(['gcc', '-O3', '-march=native', '-ffast-math', '-shared', '-fPIC', '-fopenmp', str(HERE / 'terrain.c'), '-o', so], check=True)
    LIB = ctypes.CDLL(so); P = lambda x: x.ctypes.data_as(ctypes.c_void_p)
    LIB.render.argtypes = [ctypes.c_int, ctypes.c_int, ctypes.c_float] + [ctypes.c_void_p] * 10 + [ctypes.c_float, ctypes.c_int, ctypes.c_int, ctypes.c_void_p, ctypes.c_void_p]
    B = json.load(open(ROOT / 'tools' / 'geo' / 'osmon_borders.json'))
    BL = []
    for key, col, lw in (('neighbours', (0.30, 0.30, 0.32, 0.55), 1.1), ('adm1', (1, 1, 1, 0.60), 1.1), ('state', (*GOLD, 1.0), 2.2)):
        for l in B['lines'][key]:
            arr = np.asarray(l); X, Y = xy(arr[:, 0], arr[:, 1])
            ii = np.clip((X / DX).astype(int), 0, GW - 1); jj = np.clip((Y / DX).astype(int), 0, GH - 1)
            BL.append((X, Y, H0[jj, ii] * ZX / 1000 + 0.05, col, lw))
    t_loc = dt.datetime.fromisoformat(SC['time'])
    sun_el = 38; sun = np.array([-0.62, -0.78, 0], np.float32) * math.cos(math.radians(sun_el)); sun[2] = math.sin(math.radians(sun_el)); sun /= np.linalg.norm(sun)   # the map light from the north-west
    LIB.bake.argtypes = [ctypes.c_int, ctypes.c_int, ctypes.c_float] + [ctypes.c_void_p] * 4
    LIT = np.zeros_like(ALB); LIB.bake(GW, GH, DX, P(HZ), P(ALB), P(sun), P(LIT))
    zmax = float(HZ.max())
    if CS is not None and (CS > 0).any(): zmax = max(zmax, float(CT[CS > 0].max()))
    sun = np.array(list(sun) + [1.0, zmax + 0.2], np.float32)

    # ---------- the shots: the country (where) → each group (the cards) → the other regions → the end ----------
    G = groups(EV)
    ovX, ovY = xy(64.3, 40.9)
    OV = dict(t=(float(ovX + (0 if not V else -30)), float(ovY + (60 if not V else 260))), dist=(3950 if V else 1700), pitch=(62 if not V else 70), yaw=0, fov=38)
    shots = [dict(OV, secs=SC.get('secs_open', 3.0), kind='open', ev=None)]
    gsecs = SC.get('group_secs') or [6.0] * len(G)
    for gi, g in enumerate(G):
        lo = [e['lon'] for e in g]; la = [e['lat'] for e in g]; span = max((max(lo) - min(lo)) * 84, (max(la) - min(la)) * 111, 1.0)
        X, Y = xy((max(lo) + min(lo)) / 2, (max(la) + min(la)) / 2)
        d = max(150.0, span * (2.6 if not V else 3.6)) * (1.0 if not V else 1.25)
        shots.append(dict(t=(float(X), float(Y + d * (0.20 if not V else 0.10))), dist=d, pitch=42, yaw=0, fov=40, secs=gsecs[gi] if gi < len(gsecs) else 6.0, kind='group', ev=g))
    if SC.get('others'): shots.append(dict(OV, secs=SC.get('secs_others', 4.0), kind='others', ev=None))
    PUSH = lambda sh: 0.035 if sh['kind'] == 'group' else 0.018
    for sh in shots: sh['dist_end'] = sh['dist'] * (1 - PUSH(sh))
    shots.append(dict(shots[-1], dist=shots[-1]['dist_end'], secs=2.0, kind='end', ev=None)); shots[-1]['dist_end'] = shots[-1]['dist'] * (1 - PUSH(shots[-1]))
    FPS = 30; frames = []
    for si, s_ in enumerate(shots):
        prev = shots[si - 1] if si else s_; n = int(round(s_['secs'] * FPS))
        for k in range(n): frames.append((si, k, n, prev, s_))
    mp4 = out / f'{name}_{a.fmt}.mp4'; tmp = out / f'.{name}_{a.fmt}.tmp.mp4'
    peek = [int(float(x) * FPS) for x in a.peek.split(',') if x]
    frames = [(fi, f) for fi, f in enumerate(frames) if not peek or fi in peek]
    pr = None if peek else subprocess.Popen(['ffmpeg', '-y', '-loglevel', 'error', '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-s', f'{FW}x{FH}', '-r', str(FPS), '-i', '-',
                           '-c:v', 'libx264', '-preset', 'veryfast', '-crf', '19', '-pix_fmt', 'yuv420p', '-movflags', '+faststart', str(tmp)], stdin=subprocess.PIPE)
    rgb = np.zeros((OH, OW, 3), np.float32); dep = np.zeros((OH, OW), np.float32)
    VIG = None; LASTKEY = None; BASEKEY = None; BASEIM = None; RT = []; import time as _T; T0 = _T.time()
    CITIES = SC.get('cities', [])
    TOP = 92 * sc                                                 # the top bar's height
    PANEL_H = (270 if not V else 600) * sc                         # the lower third's height (the map is framed above it)
    SAFE = (24 * sc, TOP + 18 * sc, FW - 24 * sc, FH - PANEL_H - 40 * sc)
    TR = 3.8                                                      # seconds of every camera move (the brief: 3–5 s, ease in-out quint)
    for fi, (si, k, n, prev, s) in frames:
        tt = fi / FPS; moving = s is not prev and (prev['t'] != s['t'] or prev['dist'] != s['dist'])
        q = ease2(k / (FPS * TR)) if moving else 1.0
        tx_ = prev['t'][0] + (s['t'][0] - prev['t'][0]) * q; ty_ = prev['t'][1] + (s['t'][1] - prev['t'][1]) * q
        d0 = prev['dist_end'] if moving else s['dist']   # a move starts exactly where the previous shot's slow push-in ended (no jump at the cut)
        dist = math.exp(math.log(d0) + (math.log(s['dist']) - math.log(d0)) * q)
        hold_s = max(0.0, k / FPS - (TR if moving else 0.0)); span_s = max(1.0, s['secs'] - (TR if moving else 0.0))
        # a continuous slow push-in in every hold (no frozen frames); it starts from rest, the move's quintic end has zero speed too
        dist *= 1 - PUSH(s) * ease2(hold_s / span_s) * (hold_s / span_s)
        pitch = prev['pitch'] + (s['pitch'] - prev['pitch']) * q; fov = prev['fov'] + (s['fov'] - prev['fov']) * q
        cam = Cam(tx_, ty_, dist, pitch, 0.0, fov, OW, OH, hgt)       # north stays up (the brief: the geographic orientation is kept)
        drift = np.array([tt * 0.25, tt * 0.08], np.float32)
        ckey = (round(tx_, 3), round(ty_, 3), round(dist, 3), round(pitch, 4), round(fov, 4))
        weather = s['kind'] == 'group' or (moving and prev['kind'] == 'group')
        if ckey != LASTKEY:
            LASTKEY = ckey; _r = _T.time()
            LIB.render(GW, GH, DX, P(HZ), P(LIT), P(FT), P(FS), P(CB), P(CT), P(CS) if CS is not None else None, P(cam.arr()), P(sun), P(drift), 0.00006 if dist > 800 else 0.00035 if dist > 300 else 0.0008, OW, OH, P(rgb), P(dep))
            RT.append(_T.time() - _r)
        img = rgb
        lay, rain = SN.draw(cam, dep, tt, a.scale)
        img = img * (1 - lay[..., None] * 0.95) + lay[..., None] * 0.97
        if rain.any(): img = img * (1 - rain[..., None] * 0.5) + rain[..., None] * np.array([0.75, 0.82, 0.95])
        camF = Cam(tx_, ty_, dist, pitch, 0.0, fov, FW, FH, hgt)
        still = ckey == BASEKEY and BASEIM is not None
        if not still:
            im = cv2.resize(cv2.convertScaleAbs(img, alpha=255 * 0.97, beta=0), (FW, FH), interpolation=cv2.INTER_LINEAR)
            if VIG is None:
                yv, xv = np.mgrid[0:FH, 0:FW].astype(np.float32)
                VIG = np.repeat(((1 - 0.12 * np.clip((((xv - FW / 2) / (FW / 2)) ** 2 + ((yv - FH / 2) / (FH / 2)) ** 2 - 0.5) / 1.0, 0, 1)) * 255)[..., None], 3, 2).astype(np.uint8)
            im[:] = cv2.multiply(im, VIG, scale=1 / 255)
            bg = cv2.cvtColor(im, cv2.COLOR_RGB2BGRA)
            SF = cairo.ImageSurface.create_for_data(memoryview(bg.reshape(-1)), cairo.FORMAT_ARGB32, FW, FH, FW * 4); c = cairo.Context(SF)
            for X, Y, Z, col, lw in BL:
                sx, sy, zc = camF.project(X, Y, Z); ok = (zc > 0.5) & (np.abs(sx) < 4 * FW) & (np.abs(sy) < 4 * FH)
                if not ok.any(): continue
                started = False
                for p_, q_, o_ in zip(sx.tolist(), sy.tolist(), ok.tolist()):
                    if not o_: started = False; continue
                    (c.line_to if started else c.move_to)(p_, q_); started = True
                c.set_line_join(cairo.LINE_JOIN_ROUND); c.set_line_cap(cairo.LINE_CAP_ROUND)
                if lw >= 2:   # the state border: a thin gold line on a faint dark edge, no glow (the brief)
                    c.set_source_rgba(0.10, 0.10, 0.10, 0.28); c.set_line_width((lw + 1.6) * sc); c.stroke_preserve()
                c.set_source_rgba(*col); c.set_line_width(lw * sc); c.stroke()
            # the neighbours' names (the country views only)
            if dist > 900:
                for nm, lo_, la_ in NEIGH:
                    X, Y = xy(lo_, la_); sx, sy, zc = camF.project(X, Y, hgt(X, Y) * ZX / 1000)
                    if zc > 0 and SAFE[0] + 60 * sc < sx < SAFE[2] - 60 * sc and SAFE[1] < sy < SAFE[3]:
                        font(c, 19 * sc); c.set_source_rgba(0.25, 0.27, 0.30, 0.75); ww = c.text_extents(nm)[4]
                        # letter-spaced capitals
                        x0 = sx - (ww + len(nm) * 3 * sc) / 2
                        for ch in nm: c.move_to(x0, sy); c.show_text(ch); x0 += c.text_extents(ch)[4] + 3 * sc
            SF.flush(); del c, SF
            if not weather: BASEKEY, BASEIM = ckey, bg.copy()
        else: bg = BASEIM.copy()
        SF = cairo.ImageSurface.create_for_data(memoryview(bg.reshape(-1)), cairo.FORMAT_ARGB32, FW, FH, FW * 4); c = cairo.Context(SF)
        LB = Labels(SAFE, si)
        def P2(lon, lat):
            X, Y = xy(lon, lat); sx, sy, zc = camF.project(X, Y, hgt(X, Y) * ZX / 1000 + 0.05); return sx, sy, zc
        hold = (k / FPS - (TR if moving else 0))                   # seconds since the camera stopped
        # ----- the map marks (each shot's marks and cards fade out in its last 0.45 s: nothing vanishes in one frame) -----
        FO = 1.0 if s['kind'] == 'end' else ease2((n - 1 - k) / (FPS * 0.45))
        c.push_group()
        if s['kind'] in ('open', 'end') or (s['kind'] == 'others' and hold < 0.3):
            A_ = 1.0
            for nm, lo_, la_ in CENTRES:
                sx, sy, zc = P2(lo_, la_)
                if zc <= 0: continue
                c.new_path(); c.arc(sx, sy, 4.6 * sc, 0, 6.283); c.set_source_rgb(*GOLD); c.fill_preserve(); c.set_source_rgba(0.1, 0.1, 0.1, 0.6); c.set_line_width(1.1 * sc); c.stroke()
                if nm == 'Toshkent':
                    w_ = tw(c, nm, 24 * sc); pos = LB.place(sx, sy, w_, 24 * sc, 10 * sc, nm)
                    if pos: halo(c, nm, pos[0], pos[1], 24 * sc)
            if s['kind'] == 'open':
                pul = (tt * 0.8) % 1.0
                for e_ in EV:
                    sx, sy, zc = P2(e_['lon'], e_['lat'])
                    if zc <= 0: continue
                    marker(c, sx, sy, e_.get('src_kind', 'metar'), sc * 1.15, ease2(k / (FPS * 0.4)), pul)
                for e_ in EV:
                    sx, sy, zc = P2(e_['lon'], e_['lat'])
                    if zc <= 0: continue
                    w_ = tw(c, e_['place_uz'], 24 * sc); pos = LB.place(sx, sy, w_, 24 * sc, 14 * sc, 'e' + e_['place_uz'])
                    if pos: halo(c, e_['place_uz'], pos[0], pos[1], 24 * sc)
        elif s['kind'] == 'others':
            A_ = ease2((hold - 0.2) / 0.5)
            for cty in sorted(CITIES, key=lambda c_: c_['name_uz'] != 'Toshkent'):
                sx, sy, zc = P2(cty['lon'], cty['lat'])
                if zc <= 0: continue
                lab = f"{cty['name_uz']}"; tl = tstr(cty['temp']) if cty.get('temp') is not None else '—'
                w1 = tw(c, lab, 21 * sc); w2 = tw(c, tl, 23 * sc); W = 36 * sc + w1 + 8 * sc + w2 + 14 * sc; Hh = 36 * sc
                c.new_path(); c.arc(sx, sy, 4 * sc, 0, 6.283); c.set_source_rgba(*GOLD, A_); c.fill()
                pos = LB.place(sx, sy, W, Hh * 0.8, 10 * sc, 'c' + cty['name_uz'])
                if not pos: continue
                x0, y0 = pos[0], pos[1] - Hh * 0.62
                rr(c, x0, y0, W, Hh, Hh / 2); c.set_source_rgba(1, 1, 1, 0.92 * A_); c.fill()
                sky(c, x0 + 18 * sc, y0 + Hh / 2, sc, cty)
                put(c, lab, x0 + 34 * sc, y0 + Hh / 2 + 7.5 * sc, 21 * sc, INK, a=A_)
                put(c, tl, x0 + 34 * sc + w1 + 8 * sc, y0 + Hh / 2 + 8 * sc, 23 * sc, tcol(cty['temp']) if cty.get('temp') is not None else INK, a=A_)
        elif s['kind'] == 'group':
            g = s['ev']; A_ = ease2((hold - 0.1) / 0.5) if moving else 1.0
            for e_ in g:
                sx, sy, zc = P2(e_['lon'], e_['lat'])
                if zc <= 0: continue
                marker(c, sx, sy, e_.get('src_kind', 'metar'), sc * 1.25, 1.0)
            for e_ in g:
                sx, sy, zc = P2(e_['lon'], e_['lat'])
                if zc <= 0: continue
                nm = e_['place_uz'] + (' aeroporti' if e_.get('src_kind', 'metar') == 'metar' else ' meteostansiyasi')
                w_ = tw(c, nm, 26 * sc); pos = LB.place(sx, sy, w_, 26 * sc, 16 * sc, 'g' + nm)
                if pos: halo(c, nm, pos[0], pos[1], 26 * sc, a=max(0.0, A_))
        c.pop_group_to_source(); c.paint_with_alpha(FO)
        # ----- the top bar: OSMON LIVE | Joriy ob-havo | the date and time (UTC+5) -----
        c.rectangle(0, 0, FW, TOP); c.set_source_rgba(1, 1, 1, 0.94); c.fill()
        c.rectangle(0, TOP - 3 * sc, FW, 3 * sc); c.set_source_rgb(*GOLD); c.fill()
        x = 34 * sc; yb = TOP / 2 + 9 * sc
        c.new_path(); c.arc(x + 8 * sc, TOP / 2, 8 * sc, 0, 6.283); c.set_source_rgba(0.86, 0.15, 0.15, 0.6 + 0.4 * abs(math.sin(tt * 2.2))); c.fill()
        x += 26 * sc; x += put(c, 'OSMON LIVE', x, yb, 27 * sc, INK) + 16 * sc
        c.rectangle(x, TOP * 0.3, 2 * sc, TOP * 0.4); c.set_source_rgba(*INK, 0.25); c.fill(); x += 16 * sc
        put(c, 'Joriy ob-havo', x, yb, 25 * sc, BLUE, 'normal')
        when = f"{t_loc.day}-{MON[t_loc.month - 1]}, {t_loc:%H:%M}"
        if V: put(c, when, FW - 34 * sc, yb, 24 * sc, INK, 'normal', 'r')
        else: put(c, when + '  (UTC+5)', FW - 34 * sc, yb, 24 * sc, INK, 'normal', 'r')
        # ----- the lower third -----
        def panel(x0, y0, w, h):
            rr(c, x0, y0, w, h, 18 * sc); c.set_source_rgba(1, 1, 1, 0.95); c.fill()
            rr(c, x0, y0, 8 * sc, h, 4 * sc); c.set_source_rgb(*GOLD); c.fill()
        px0 = 34 * sc; pw = FW - 68 * sc; py0 = FH - PANEL_H - 24 * sc
        c.push_group()
        if s['kind'] == 'open':
            A_ = ease2((k / FPS - 0.25) / 0.45)
            if A_ > 0:
                c.push_group()
                h = 150 * sc; y0 = FH - h - 34 * sc; panel(px0, y0, pw, h)
                put(c, 'Bugun O‘zbekistonda', px0 + 34 * sc, y0 + 58 * sc, 30 * sc, (0.35, 0.42, 0.50), 'normal')
                put(c, SC.get('headline', ''), px0 + 34 * sc, y0 + 112 * sc, (44 if not V else 40) * sc, INK)
                c.pop_group_to_source(); c.paint_with_alpha(A_)
        elif s['kind'] == 'group':
            g = s['ev']; A_ = ease2((hold - 0.25) / 0.45) if moving else ease2((k / FPS - 0.25) / 0.45)
            if A_ > 0:
                c.push_group()
                n_ = len(g); cols = 1 if V else min(n_, 3); rows = math.ceil(n_ / cols)
                gap = 18 * sc; cw = (pw - gap * (cols - 1)) / cols; chh = (PANEL_H - 44 * sc - gap * (rows - 1)) / rows
                for i_, e_ in enumerate(g):
                    cx0 = px0 + (i_ % cols) * (cw + gap); cy0 = py0 + (i_ // cols) * (chh + gap); panel(cx0, cy0, cw, chh)
                    x = cx0 + 32 * sc; big = (64 if cols == 1 else 58) * sc; GRY = (0.38, 0.44, 0.51)
                    nm = e_['place_uz'] + (' aeroporti' if e_.get('src_kind', 'metar') == 'metar' else ' meteostansiyasi')
                    wn = put(c, nm, x, cy0 + 48 * sc, 30 * sc, INK)
                    word = WORDS.get(e_['kind'], e_['kind']); fc = (0.42, 0.33, 0.85) if e_['kind'] in ('snow', 'snow_heavy', 'mix') else BLUE
                    tw_ = tw(c, word, 23 * sc); tx0 = x + wn + 16 * sc
                    if tx0 + tw_ + 26 * sc > cx0 + cw - 20 * sc: tx0 = x; ty0 = cy0 + 62 * sc
                    else: ty0 = cy0 + 22 * sc
                    rr(c, tx0, ty0, tw_ + 26 * sc, 36 * sc, 18 * sc); c.set_source_rgb(*fc); c.fill()
                    put(c, word, tx0 + 13 * sc, ty0 + 25 * sc, 23 * sc, (1, 1, 1))
                    yb2 = cy0 + chh - 58 * sc; xx = x
                    if e_.get('temp') is not None:
                        put(c, 'HARORAT', xx, yb2 - big - 4 * sc, 17 * sc, GRY); xx += put(c, tstr(e_['temp']), xx, yb2, big, tcol(e_['temp'])) + 48 * sc
                    if e_.get('vis') is not None:
                        vs = f"{e_['vis']} m" if e_['vis'] < 1000 else (f"{e_['vis'] / 1000:.1f}".replace('.', ',') + ' km')
                        put(c, 'KO‘RINISH', xx, yb2 - big - 4 * sc, 17 * sc, GRY); xx += put(c, vs, xx, yb2, big, INK) + 48 * sc
                    if e_['kind'] in ('snow', 'snow_heavy', 'mix') and e_.get('intensity'):
                        put(c, 'INTENSIVLIK', xx, yb2 - big - 4 * sc, 17 * sc, GRY); put(c, e_['intensity'], xx, yb2 - 6 * sc, 36 * sc, INK)
                    put(c, f"Manba: {e_.get('src_short', 'METAR')}, {e_.get('time', '')}  ·  " + ('tuman maydoni — taxminiy tasvir' if 'fog' in e_['kind'] else 'qor maydoni — taxminiy tasvir'),
                        x, cy0 + chh - 20 * sc, 18 * sc, GRY, 'normal')
                c.pop_group_to_source(); c.paint_with_alpha(A_)
        elif s['kind'] == 'others':
            A_ = ease2((hold - 0.2) / 0.45)
            if A_ > 0:
                c.push_group(); h = 120 * sc; y0 = FH - h - 34 * sc; panel(px0, y0, pw, h)
                put(c, 'Boshqa hududlarda', px0 + 34 * sc, y0 + 50 * sc, 26 * sc, (0.35, 0.42, 0.50), 'normal')
                put(c, SC.get('others_line', ''), px0 + 34 * sc, y0 + 94 * sc, 34 * sc, INK)
                put(c, f"Aeroportlar kuzatuvi · {t_loc:%H:%M}", px0 + pw - 30 * sc, y0 + 50 * sc, 20 * sc, (0.40, 0.46, 0.53), 'normal', 'r')
                c.pop_group_to_source(); c.paint_with_alpha(A_)
        elif s['kind'] == 'end':
            A_ = ease2(k / (FPS * 0.5))
            c.push_group()
            c.rectangle(0, 0, FW, FH); c.set_source_rgba(1, 1, 1, 0.80); c.fill()
            try:
                import render_arctic as AR
                AR.logo(c, FW / 2, FH / 2 - 150 * sc, 1.25 * sc)
            except Exception: put(c, 'Osmon ob-havo', FW / 2, FH / 2, 46 * sc, INK, 'bold', 'c')
            put(c, '@osmon_obhavo · @ObHavo_ECMWF_bot', FW / 2, FH / 2 + 110 * sc, 28 * sc, BLUE, 'normal', 'c')
            c.pop_group_to_source(); c.paint_with_alpha(A_)
        c.pop_group_to_source(); c.paint_with_alpha(FO)
        SF.flush(); del c, SF
        im = cv2.cvtColor(bg, cv2.COLOR_BGRA2RGB)
        if peek: cv2.imwrite(str(out / f'{name}_{a.fmt}_t{fi / FPS:05.1f}.jpg'), im[..., ::-1], [cv2.IMWRITE_JPEG_QUALITY, 90]); continue
        pr.stdin.write(im.tobytes())
        if fi % 90 == 0: print('frame', fi, flush=True)
    print('render C mean', round(float(np.mean(RT)) if RT else 0, 3), 'frames', len(frames), 'C renders', len(RT))
    if peek: return
    T_render = _T.time() - T0
    pr.stdin.close(); pr.wait()
    if pr.returncode == 0: tmp.rename(mp4)
    print('film', mp4, 'render s', round(T_render, 1))
    if a.timing: json.dump(dict(render_s=round(T_render, 1), frames=len(frames)), open(a.timing, 'w'))


if __name__ == '__main__':
    main()
