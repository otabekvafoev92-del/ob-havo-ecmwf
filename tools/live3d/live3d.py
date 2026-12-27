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

LON0, LON1, LAT0, LAT1 = 50.5, 79.5, 34.0, 48.5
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
        d = np.hypot(gx[y0:y1, x0:x1] - i, gy[y0:y1, x0:x1] - j) / R; w = np.clip((1.35 - d) / 0.45, 0, 1); w = w * w * (3 - 2 * w)
        nz = NOISE[y0:y1, x0:x1]
        lvl = (floor + thick * (0.85 + 0.3 * nz)) * ZX / 1000 - (1 - w) * 0.6
        ftop[y0:y1, x0:x1] = np.maximum(ftop[y0:y1, x0:x1], np.where(w > 0, lvl, -9))
        sg = VIS_SIG(vis) * (0.30 if e['kind'] != 'mist' else 0.12)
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


def tcol(t): return (0.40, 0.70, 1.0) if t < 0 else (1.0, 0.62, 0.25) if t > 0 else (0.95, 0.95, 0.95)
def tstr(t): r = round(t); return ('+' if r > 0 else '−' if r < 0 else '') + f'{abs(r)}°'


def main():
    ap = argparse.ArgumentParser(); ap.add_argument('out'); ap.add_argument('--scenario', required=True); ap.add_argument('--fmt', default='v')
    ap.add_argument('--scale', type=float, default=0.67); ap.add_argument('--cache', default=''); ap.add_argument('--stills', action='store_true'); ap.add_argument('--peek', default=''); ap.add_argument('--fast', action='store_true'); ap.add_argument('--timing', default='')
    a = ap.parse_args(); out = pathlib.Path(a.out); out.mkdir(parents=True, exist_ok=True)
    SC = json.load(open(a.scenario)); EV = SC['events']; name = SC['name']
    FW, FH = (1080, 1920) if a.fmt == 'v' else (1920, 1080); OW, OH = int(FW * a.scale) // 2 * 2, int(FH * a.scale) // 2 * 2
    H0 = dem(a.cache or None); wm = water(H0.shape); H0[wm] = np.minimum(H0[wm], H0[wm].min() + 1)
    HZ = (H0 * ZX / 1000).astype(np.float32); ALB = albedo(H0, wm)
    UZ = country(H0.shape)[..., None]                          # the neighbours: quieter (greyer, darker), the country: warm and bright
    grey = ALB.astype(np.float32).mean(-1, keepdims=True)
    nb = np.array([128, 136, 148], np.float32) * 0.86 + grey * 0.14 * np.array([1.0, 1.02, 1.06], np.float32)   # the neighbours: one quiet grey-blue (the relief shows by its light only)
    ALB = np.clip(ALB * (1.04 * UZ + 0) + nb * (1 - UZ), 0, 255).astype(np.uint8)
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
    for key, col, lw in (('neighbours', (1, 1, 1, 0.30), 1.3), ('adm1', (1, 1, 1, 0.55), 1.3), ('state', (*GOLD, 1.0), 3.0)):
        for l in B['lines'][key]:
            arr = np.asarray(l); X, Y = xy(arr[:, 0], arr[:, 1])       # every point: skipping points cut the corners of the straight border sections
            ii = np.clip((X / DX).astype(int), 0, GW - 1); jj = np.clip((Y / DX).astype(int), 0, GH - 1)
            BL.append((X, Y, H0[jj, ii] * ZX / 1000 + 0.05, col, lw))
    t_loc = dt.datetime.fromisoformat(SC['time']); night = t_loc.hour >= 18 or t_loc.hour < 7
    sun_el = 22 if night else 28; sun = np.array([math.cos(math.radians(sun_el)) * -0.6, math.cos(math.radians(sun_el)) * 0.8, math.sin(math.radians(sun_el))], np.float32); sun /= np.linalg.norm(sun)
    LIB.bake.argtypes = [ctypes.c_int, ctypes.c_int, ctypes.c_float] + [ctypes.c_void_p] * 4
    import time as _t0; _b = _t0.time(); LIT = np.zeros_like(ALB); LIB.bake(GW, GH, DX, P(HZ), P(ALB), P(sun), P(LIT))
    print('bake s', round(_t0.time() - _b, 2), flush=True)
    zmax = float(HZ.max()); 
    if CS is not None and (CS > 0).any(): zmax = max(zmax, float(CT[CS > 0].max()))
    sun = np.array(list(sun) + [1.0, zmax + 0.2], np.float32)
    # the shots: the country, each event, the country again
    cx_, cy_ = xy(64.6, 41.3)
    EVS = 4.6 if a.fast else 6.4
    ov = [64.2, 41.0] if SC.get('others') else SC.get('overview', [64.6, 41.3]); cx_, cy_ = xy(*ov)
    shots = [dict(t=(float(cx_), float(cy_)), dist=(2350 if SC.get('others') else SC.get('ov_dist', 2300)) * (1.0 if a.fmt == 'v' else 0.72), pitch=64, yaw=0, fov=38, secs=SC.get('secs_open', 3.0 if a.fast else 3.6), ev=None)]
    for e in EV:
        X, Y = xy(e.get('look_lon', e['lon']), e.get('look_lat', e['lat'])); shots.append(dict(t=(float(X), float(Y + 8)), dist=e.get('dist', 150 if e['kind'] != 'snow_heavy' else 120), pitch=34, yaw=e.get('yaw', 20), fov=40, secs=e.get('secs', EVS), ev=e))
    if SC.get('others'):   # the other regions: cloud and the real temperature of every reporting airport
        oX, oY = xy(64.2, 41.0)
        shots.append(dict(t=(float(oX), float(oY)), dist=2350 * (1.0 if a.fmt == 'v' else 0.72), pitch=64, yaw=0, fov=38, secs=SC.get('secs_others', 4.2 if a.fast else 5.0), ev='others'))
    shots.append(dict(t=shots[-1]['t'], dist=shots[-1]['dist'], pitch=64, yaw=0, fov=38, secs=1.3 if a.fast else 3.4, ev='end'))
    FPS = 30; frames = []
    for si, s in enumerate(shots):
        prev = shots[si - 1] if si else s; n = int(s['secs'] * FPS)
        for k in range(n): frames.append((si, k, n, prev, s))
    mp4 = out / f'{name}_{a.fmt}.mp4'; tmp = out / f'.{name}_{a.fmt}.tmp.mp4'
    peek = [int(float(x) * FPS) for x in a.peek.split(',') if x]
    if peek: frames = [(fi, f) for fi, f in enumerate(frames) if fi in peek]
    else: frames = list(enumerate(frames))
    pr = None if peek else subprocess.Popen(['ffmpeg', '-y', '-loglevel', 'error', '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-s', f'{FW}x{FH}', '-r', str(FPS), '-i', '-',
                           '-c:v', 'libx264', '-preset', 'veryfast', '-crf', '20', '-pix_fmt', 'yuv420p', '-movflags', '+faststart', str(tmp)], stdin=subprocess.PIPE)
    rgb = np.zeros((OH, OW, 3), np.float32); dep = np.zeros((OH, OW), np.float32)
    TAS = xy(69.24, 41.30); SHADE = None; PT = {}; LASTKEY = None; BASEKEY = None; BASEIM = None; RT = []; import time as _T; T0 = _T.time()
    CITIES = SC.get('cities', [])
    for fi, (si, k, n, prev, s) in frames:
        _f0 = _T.time(); tt = fi / FPS; q = ease(k / (FPS * (1.3 if a.fast else 2.2)))
        L_ = lambda key: prev[key] + (s[key] - prev[key]) * q
        tx_ = prev['t'][0] + (s['t'][0] - prev['t'][0]) * q; ty_ = prev['t'][1] + (s['t'][1] - prev['t'][1]) * q
        dist = math.exp(math.log(prev['dist']) + (math.log(s['dist']) - math.log(prev['dist'])) * q) * (1 - 0.04 * k / n if isinstance(s['ev'], dict) else 1.0)   # the slow push-in only at the places: the country views stand still
        yaw = L_('yaw') + (6 * k / n if isinstance(s['ev'], dict) else 0)
        cam = Cam(tx_, ty_, dist, L_('pitch'), yaw, L_('fov'), OW, OH, hgt)
        drift = np.array([tt * 0.25, tt * 0.08], np.float32)
        ckey = (round(tx_, 3), round(ty_, 3), round(dist, 3), round(L_('pitch'), 4), round(yaw, 4), round(L_('fov'), 4))
        _r = _T.time()
        if ckey == LASTKEY and not isinstance(s['ev'], dict): RT.append(0.0)   # the same view as the frame before: the relief is not drawn again (fast)
        else: LASTKEY = ckey; LIB.render(GW, GH, DX, P(HZ), P(LIT), P(FT), P(FS), P(CB), P(CT), P(CS) if CS is not None else None, P(cam.arr()), P(sun), P(drift), 0.00018 if dist > 800 else 0.0009 if dist > 300 else 0.0020, OW, OH, P(rgb), P(dep))
        if ckey == LASTKEY and RT and RT[-1] == 0.0: pass
        else: RT.append(_T.time() - _r)
        img = rgb
        if night: img = img * np.array([0.80, 0.83, 0.92], np.float32)
        lay, rain = SN.draw(cam, dep, tt, a.scale)
        img = img * (1 - lay[..., None] * 0.95) + lay[..., None] * 0.97
        if rain.any(): img = img * (1 - rain[..., None] * 0.5) + rain[..., None] * np.array([0.75, 0.82, 0.95])
        still = (not isinstance(s['ev'], dict)) and ckey == BASEKEY and BASEIM is not None
        if not still:
            im = cv2.resize(cv2.convertScaleAbs(img, alpha=255), (FW, FH), interpolation=cv2.INTER_LINEAR if a.fast else cv2.INTER_CUBIC)
        camF = Cam(tx_, ty_, dist, L_('pitch'), yaw, L_('fov'), FW, FH, hgt)
        sc = FW / 1080 if a.fmt == 'v' else FH / 1080
        def borders(c):
            for X, Y, Z, col, lw in BL:
                sx, sy, zc = camF.project(X, Y, Z); ok = (zc > 0.5) & (np.abs(sx) < 4 * FW) & (np.abs(sy) < 4 * FH)
                if not ok.any(): continue
                started = False
                for p_, q_, o_ in zip(sx.tolist(), sy.tolist(), ok.tolist()):
                    if not o_: started = False; continue
                    (c.line_to if started else c.move_to)(p_, q_); started = True
                c.set_line_join(cairo.LINE_JOIN_ROUND); c.set_line_cap(cairo.LINE_CAP_ROUND)
                if lw >= 3:                                   # the state border: a soft dark halo, the gold line, a light core
                    c.set_source_rgba(0.05, 0.08, 0.12, 0.30); c.set_line_width(9 * sc); c.stroke_preserve()
                    c.set_source_rgba(*GOLD, 0.35); c.set_line_width(6 * sc); c.stroke_preserve()
                    c.set_source_rgba(*col); c.set_line_width(lw * sc); c.stroke_preserve()
                    c.set_source_rgba(1, 0.95, 0.80, 0.85); c.set_line_width(1.0 * sc); c.stroke()
                else:
                    c.set_source_rgba(*col); c.set_line_width(lw * sc); c.stroke()
        def lines(c):
            # the cities: Tashkent named; the others yellow dots; the event's place named; temperatures blue / orange
            ev = s['ev'] if isinstance(s['ev'], dict) and q > 0.6 else None
            if ev and not any(abs(c_['lon'] - ev['lon']) < 0.25 and abs(c_['lat'] - ev['lat']) < 0.25 for c_ in CITIES):
                X, Y = xy(ev['lon'], ev['lat']); sx, sy, zc = camF.project(X, Y, hgt(X, Y) * ZX / 1000 + 0.05)
                if zc > 0 and 20 < sx < FW - 20:
                    c.new_path(); c.arc(sx, sy, 5.5 * sc, 0, 6.283); c.set_source_rgb(*GOLD); c.fill()
                    text(c, ev['place_uz'], sx + 10 * sc, sy - 6 * sc, 24 * sc, (1, 1, 1))
                    if ev.get('temp') is not None: text(c, tstr(ev['temp']), sx + 10 * sc, sy + 22 * sc, 22 * sc, tcol(ev['temp']))
            if s['ev'] is None and k > FPS * 0.5:          # the opening: where the fog and the snow are
                A_ = ease((k - FPS * 0.5) / (FPS * 0.5)); pul = 0.5 + 0.5 * math.sin(tt * 5)
                for e_ in EV:
                    X, Y = xy(e_['lon'], e_['lat']); sx, sy, zc = camF.project(X, Y, hgt(X, Y) * ZX / 1000 + 0.05)
                    if zc <= 0: continue
                    snow = e_['kind'] in ('snow', 'snow_heavy', 'mix'); colr = (0.80, 0.72, 1.0) if snow else (0.92, 0.95, 1.0)
                    c.new_path(); c.arc(sx, sy, (14 + 10 * pul) * sc, 0, 6.283); c.set_source_rgba(*colr, 0.35 * A_); c.fill()
                    c.new_path(); c.arc(sx, sy, 7 * sc, 0, 6.283); c.set_source_rgba(*colr, A_); c.fill()
                    lab = {'fog': 'tuman', 'frz_fog': 'muzli tuman', 'snow': 'qor', 'snow_heavy': 'kuchli qor', 'mix': 'qor, yomg‘ir'}[e_['kind']]
                    PG(c, A_); w1 = text(c, e_['place_uz'], sx + 16 * sc, sy - 4 * sc, 26 * sc, (1, 1, 1)); text(c, lab, sx + 16 * sc, sy + 24 * sc, 22 * sc, colr)
                    PP(c, A_)
                return
            if s['ev'] in ('others', 'end'):
                A_ = 1.0 if s['ev'] == 'end' else ease((k - FPS * 0.6) / (FPS * 0.5))
                for cty in CITIES:
                    X, Y = xy(cty['lon'], cty['lat']); sx, sy, zc = camF.project(X, Y, hgt(X, Y) * ZX / 1000 + 0.05)
                    if zc <= 0 or not (30 < sx < FW - 30): continue
                    a2 = A_ * (0.0 if s['ev'] == 'end' and k > FPS * 0.8 else 1.0)
                    if a2 <= 0.001: continue
                    PG(c, a2); icon(c, sx, sy - 26 * sc, 1.25 * sc, cty)
                    text(c, cty['name_uz'], sx, sy + 18 * sc, 22 * sc, (1, 1, 1), True, 'c')
                    if cty.get('temp') is not None: text(c, tstr(cty['temp']), sx, sy + 48 * sc, 28 * sc, tcol(cty['temp']), True, 'c')
                    PP(c, a2)
                return
            for cty in CITIES:
                X, Y = xy(cty['lon'], cty['lat']); sx, sy, zc = camF.project(X, Y, hgt(X, Y) * ZX / 1000 + 0.05)
                if zc <= 0 or not (20 < sx < FW - 20 and 200 * sc < sy < FH - 300 * sc): continue
                c.new_path(); c.arc(sx, sy, 5.5 * sc, 0, 6.283); c.set_source_rgb(*GOLD); c.fill_preserve(); c.set_source_rgba(0, 0, 0, 0.5); c.set_line_width(1.2); c.stroke()
                named = cty['name_uz'] == 'Toshkent' or (ev and abs(cty['lon'] - ev['lon']) < 0.25 and abs(cty['lat'] - ev['lat']) < 0.25) or (s['ev'] == 'end' and False)
                if named: text(c, cty['name_uz'], sx + 10 * sc, sy - 6 * sc, 24 * sc, (1, 1, 1))
                if cty.get('temp') is not None and (named or dist < 400): text(c, tstr(cty['temp']), sx + 10 * sc, sy + (22 if named else 8) * sc, 22 * sc, tcol(cty['temp']))
        # the cards: the title at the top; the event (place, phenomenon, visibility, temperature, time) — the source small at the bottom
        def card(c):
            text(c, 'OSMON LIVE · Joriy ob-havo', FW / 2, 70 * sc, 22 * sc, (0.95, 0.85, 0.55), True, 'c')
            text(c, f"{t_loc.day}-{['yanvar','fevral','mart','aprel','may','iyun','iyul','avgust','sentabr','oktabr','noyabr','dekabr'][t_loc.month - 1]} · {t_loc:%H:%M}", FW / 2, 104 * sc, 22 * sc, (0.92, 0.94, 0.97), False, 'c')
            if SC.get('demo'):
                text(c, 'NAMUNA · demo ma’lumotlar', FW / 2, FH - 60 * sc, 20 * sc, (1, 0.55, 0.45), True, 'c')
            e = s['ev']
            if isinstance(e, dict):
                al = ease((k - FPS * (0.9 if a.fast else 1.6)) / (FPS * 0.5))
                if al > 0:
                    word = {'fog': 'Tuman', 'frz_fog': 'Muzli tuman', 'snow': 'Qor yog‘moqda', 'snow_heavy': 'Kuchli qor', 'mix': 'Qor aralash yomg‘ir', 'mist': 'G‘ubor'}[e['kind']]
                    PG(c, al)
                    text(c, e['region_uz'], FW / 2, 190 * sc, 40 * sc, (1, 1, 1), True, 'c')
                    text(c, word, FW / 2, 280 * sc, 78 * sc, (1, 1, 1) if 'fog' in e['kind'] else (0.82, 0.76, 1.0), True, 'c')
                    bits = []
                    if e.get('vis') is not None: bits.append(f"ko‘rinish {e['vis'] if e['vis'] < 1000 else str(round(e['vis'] / 1000, 1)).replace('.', ',') + ' km'}{' m' if e['vis'] < 1000 else ''}")
                    w_ = text(c, ' · '.join(bits), FW / 2 - 40 * sc, 340 * sc, 30 * sc, (0.92, 0.94, 0.97), True, 'c') if bits else 0
                    if e.get('temp') is not None: text(c, tstr(e['temp']), FW / 2 + w_ / 2 + 10 * sc, 340 * sc, 30 * sc, tcol(e['temp']), True, 'l')
                    text(c, f"Ma’lumot: {e['src_uz']}, {e.get('time', t_loc.strftime('%H:%M'))}", FW / 2, FH - 100 * sc, 20 * sc, (0.85, 0.88, 0.92), False, 'c')
                    PP(c, al)
            elif e == 'others':
                al = ease((k - FPS * 0.3) / (FPS * 0.5))
                if al > 0:
                    PG(c, al); text(c, 'Boshqa hududlarda', FW / 2, 200 * sc, 40 * sc, (1, 1, 1), True, 'c')
                    text(c, SC.get('others_line', ''), FW / 2, 262 * sc, 34 * sc, (0.95, 0.85, 0.55), True, 'c')
                    text(c, f"Ma’lumot: aeroportlar (METAR), {t_loc:%H:%M}", FW / 2, FH - 100 * sc, 20 * sc, (0.85, 0.88, 0.92), False, 'c')
                    PP(c, al)
            elif e is None:
                kinds = sorted({ev_['kind'] for ev_ in EV}); lab = 'Bugun O‘zbekistonda'
                text(c, lab, FW / 2, 200 * sc, 40 * sc, (1, 1, 1), True, 'c')
                text(c, f"{t_loc:%H:%M} holatiga · " + SC.get('title_uz', '') if not SC.get('demo') else SC.get('title_uz', ''), FW / 2, 270 * sc, 46 * sc, (0.95, 0.85, 0.55), True, 'c')
            elif e == 'end' and k > FPS * 0.8:
                A_ = min(1, (k - FPS * 0.8) / (FPS * 0.6)); PG(c, A_)
                c.rectangle(0, 0, FW, FH); c.set_source_rgba(0.03, 0.06, 0.10, 0.55); c.fill()
                import render_arctic as AR
                AR.rrect(c, FW / 2 - 170 * sc, FH / 2 - 90 * sc, 340 * sc, 140 * sc, 26 * sc); c.set_source_rgb(1, 1, 1); c.fill(); AR.logo(c, FW / 2, FH / 2 - 84 * sc, 0.95 * sc)
                text(c, 'Osmon ob-havo', FW / 2, FH / 2 + 110 * sc, 40 * sc, (1, 1, 1), True, 'c')
                text(c, '@osmon_obhavo · @ObHavo_ECMWF_bot', FW / 2, FH / 2 + 160 * sc, 24 * sc, (0.85, 0.88, 0.92), False, 'c')
                PP(c, A_)
        # a soft shade under the text
        if SHADE is None:
            yv, xv = np.mgrid[0:FH, 0:FW].astype(np.float32)
            sh = np.clip((360 * sc - yv) / (360 * sc), 0, 1) * 0.50 + np.clip((yv - (FH - 200 * sc)) / (200 * sc), 0, 1) * 0.45
            vig = 1 - 0.28 * np.clip((((xv - FW / 2) / (FW / 2)) ** 2 + ((yv - FH / 2) / (FH / 2)) ** 2 - 0.35) / 1.2, 0, 1)
            SHADE = np.repeat(((1 - sh) * vig * 255)[..., None], 3, 2).astype(np.uint8)
        if not still:
            im[:] = cv2.multiply(im, SHADE, scale=1 / 255)
            bg = cv2.cvtColor(im, cv2.COLOR_RGB2BGRA)                      # cairo draws straight onto the frame (premultiplied, opaque)
            SF = cairo.ImageSurface.create_for_data(memoryview(bg.reshape(-1)), cairo.FORMAT_ARGB32, FW, FH, FW * 4); cc = cairo.Context(SF)
            borders(cc); SF.flush(); del cc, SF
            if not isinstance(s['ev'], dict): BASEKEY, BASEIM = ckey, bg.copy()   # a still view: kept for the next frames
        else: bg = BASEIM.copy()
        SF = cairo.ImageSurface.create_for_data(memoryview(bg.reshape(-1)), cairo.FORMAT_ARGB32, FW, FH, FW * 4); cc = cairo.Context(SF)
        lines(cc); card(cc); SF.flush(); del cc, SF
        im = cv2.cvtColor(bg, cv2.COLOR_BGRA2RGB)
        if os.environ.get('PROF'): PT.setdefault(str(s['ev'])[:12] if not isinstance(s['ev'], dict) else 'event', []).append(_T.time() - _f0)
        if peek: cv2.imwrite(str(out / f'{name}_{a.fmt}_t{fi / FPS:05.1f}.jpg'), im[..., ::-1], [cv2.IMWRITE_JPEG_QUALITY, 88]); continue
        pr.stdin.write(im.tobytes())
        if a.stills and k == n - 1: cv2.imwrite(str(out / f'{name}_{a.fmt}_{si}.png'), im[..., ::-1])
        if fi % 60 == 0: print('frame', fi, flush=True)
    print('render C mean', round(float(np.mean(RT)), 3), 'total frame mean', round((_T.time() - T0) / max(1, len(frames)), 3))
    if os.environ.get('PROF'): print({k_: (len(v_), round(float(np.mean(v_)), 3)) for k_, v_ in PT.items()})
    if peek: return
    T_render = _T.time() - T0
    pr.stdin.close(); pr.wait()
    if pr.returncode == 0: tmp.rename(mp4)
    # the narration (Uzbek), from the scenario's facts
    NAR = []; t0 = shots[0]['secs']
    W_ = {'fog': 'tuman tushgan', 'frz_fog': 'muzli tuman kuzatilmoqda', 'snow': 'qor yog‘moqda', 'snow_heavy': 'kuchli qor yog‘moqda', 'mix': 'qor aralash yomg‘ir yog‘moqda', 'mist': 'g‘ubor kuzatilmoqda'}
    ks = {e['kind'] for e in EV}; has_s = bool(ks & {'snow', 'snow_heavy', 'mix'}); has_f = bool(ks & {'fog', 'frz_fog'})
    NAR.append((0.4, 'Bugun O‘zbekistonda ayrim hududlarda ' + ('qor yog‘ishi va tuman kuzatilmoqda.' if has_s and has_f else 'qor yog‘moqda.' if has_s else 'tuman kuzatilmoqda.')))
    for e in EV:
        s_ = f"{e['place_uz']}da {W_[e['kind']]}"
        if e.get('vis') is not None and e['kind'] in ('fog', 'frz_fog', 'snow_heavy'): s_ += f", ko‘rinish {e['vis']} metrgacha qisqargan" if e['vis'] < 1000 else ''
        if e.get('temp') is not None:
            tv = round(e['temp']); s_ += f", havo harorati {abs(tv)} daraja {'sovuq' if tv < 0 else 'iliq'}" if tv else ', havo harorati nol daraja'
        NAR.append((t0 + 0.9, s_ + '.')); t0 += 6.4
    json.dump(dict(name=name, demo=SC.get('demo', False), seconds=round(len(frames) / FPS, 1) if not peek else 0, narration=[dict(t=round(t_, 2), text=x) for t_, x in NAR]), open(out / f'{name}.json', 'w'), ensure_ascii=False, indent=1)
    print('film', mp4, 'render s', round(T_render, 1))
    if a.timing: json.dump(dict(render_s=round(T_render, 1), frames=len(frames)), open(a.timing, 'w'))


if __name__ == '__main__':
    main()
