"""🏔 The mountains of Uzbekistan, Kyrgyzstan and Kazakhstan in 3D, BBC style (20.12.2026, the owner): the relief with its heights, the camera flying
from resort to resort; at each one the weather at its base and at its top for 3 days in 3-hour steps, snow, wind, the freezing level; the advice for
skiers and for walkers. The terrain is drawn by tools/voxel.c (the voxel-space way); the colours: relief tints, hill shading, the snow line from the forecast,
fresh snow (violet-white) and rain (blue) of each 3-hour step, a cloud veil.
Data: the relief — tools/dem_fetch.py (dem.npz); the weather — tools/mtn3d_data.py (mtn3d.json, ECMWF IFS 0.25°).
Usage: python tools/mtn3d.py dem.npz mtn3d.json OUT [--langs uz,ru] [--stills 3,12] → OUT/mtn3d_<lang>.mp4, OUT/mtn3d_<lang>.txt (the channel's text)"""
import sys, os, json, math, ctypes, pathlib, argparse, subprocess, datetime as dt
import numpy as np, cv2
import cairocffi as cairo
import sys as _sb, pathlib as _pb; _sb.path.insert(0, str(_pb.Path(__file__).resolve().parents[1])); import prob.brand as BR_  # 21.12.2026: the Osmon logo and seal (assets/brand)

ROOT = pathlib.Path(__file__).resolve().parents[1]; HERE = pathlib.Path(__file__).resolve().parent
W, H, FPS = 1920, 1080, 25
NAVY = (0.07, 0.16, 0.33); ACC = (0.96, 0.55, 0.17); WHITE = (1, 1, 1); INK = (0.1, 0.13, 0.2); MUT = (0.4, 0.45, 0.55)
VEX = 2.2            # the heights drawn 2.2× (as on TV: the mountains read as mountains)
KM = 1.11            # the size of a grid cell, km (after the longitude is squeezed by cos 41°)


def lib():
    so = pathlib.Path('/tmp/voxel.so')
    if not so.exists(): subprocess.run(['gcc', '-O3', '-march=native', '-ffast-math', '-shared', '-fPIC', '-o', str(so), str(HERE / 'voxel.c')], check=True)
    L = ctypes.CDLL(str(so)); f = ctypes.c_float; p = ctypes.c_void_p; i = ctypes.c_int
    L.render.argtypes = [p, p, i, i, p, p, i, i, f, f, f, f, f, f, f, f, f, f, f, f, f]; return L


# ---------------------------------------------------------------- the relief and its colours
HYPS = [(-100, (88, 140, 190)), (0, (126, 156, 96)), (400, (146, 170, 104)), (900, (178, 182, 120)), (1500, (196, 178, 126)), (2200, (176, 144, 102)),
        (2900, (150, 124, 98)), (3500, (138, 132, 128)), (4200, (205, 212, 220)), (5200, (246, 248, 252))]


class Relief:
    def __init__(s, path, tex=None):
        global KM
        d = np.load(path); z = d['z'].astype(np.float32); s.lon0, s.lat0, s.d = float(d['lon0']), float(d['lat0']), float(d['d']); KM = s.d * 111.0
        s.kx = math.cos(math.radians(41.0)); w = int(round(z.shape[1] * s.kx)); s.z = cv2.resize(z, (w, z.shape[0]), interpolation=cv2.INTER_AREA)
        s.z = cv2.GaussianBlur(s.z, (0, 0), 0.6); s.H, s.W = s.z.shape
        s.water = s._water(); s.border = s._borders()
        gy, gx = np.gradient(s.z * VEX / (KM * 1000)); s.slope = np.hypot(gx, gy)
        az, alt = math.radians(315), math.radians(38)   # the light from the north-west, as on every relief map
        s.shade = np.clip(math.sin(alt) + math.cos(alt) * (gx * math.sin(az) * -1 + gy * math.cos(az)) / np.sqrt(1 + gx * gx + gy * gy), 0.25, 1.25).astype(np.float32)
        s.shade = (np.cos(np.arctan(s.slope)) * math.sin(alt) - np.sin(np.arctan(s.slope)) * math.cos(alt) * np.cos(np.arctan2(-gy, gx) - (math.pi / 2 - az)) * -1)
        s.shade = np.clip(0.35 + 0.85 * s.shade, 0.35, 1.25).astype(np.float32)
        lv = np.array([h for h, _ in HYPS], np.float32); cs = np.array([c for _, c in HYPS], np.float32)
        s.tint = np.stack([np.interp(s.z, lv, cs[:, k]) for k in range(3)], -1).astype(np.float32)
        if tex is not None and pathlib.Path(tex).exists():   # the real Earth (NASA Blue Marble NG): its colours, a little brighter, our own shading on top
            T = cv2.imread(str(tex))[..., ::-1].astype(np.float32); T = cv2.resize(T, (s.W, s.H), interpolation=cv2.INTER_AREA)
            s.tint = np.clip(T * 1.12 + 6, 0, 255); s.real = True
        else: s.real = False

    def xy(s, lon, lat): return (lon - s.lon0) / s.d * s.kx, (s.lat0 - lat) / s.d

    def _poly(s, rings, img, val, line=0):
        for r in rings:
            pts = np.array([[(lo - s.lon0) / s.d * s.kx * 4, (s.lat0 - la) / s.d * 4] for lo, la in r], np.int32)
            if line: cv2.polylines(img, [pts], True, val, line, cv2.LINE_AA, shift=2)
            else: cv2.fillPoly(img, [pts], val, cv2.LINE_AA, shift=2)

    def _water(s):
        m = np.zeros((s.H, s.W), np.uint8); Wt = json.load(open(ROOT / 'prob' / 'geo_water.json'))
        for L in Wt['lakes']:
            r = L['r']
            if max(p[0] for p in r) < 58 or min(p[0] for p in r) > 82 or max(p[1] for p in r) < 35.5 or min(p[1] for p in r) > 46.5: continue
            s._poly([r], m, 255)
        return cv2.GaussianBlur(m, (0, 0), 1.0).astype(np.float32) / 255

    def _borders(s):
        m = np.zeros((s.H, s.W), np.uint8); C = json.load(open(ROOT / 'prob' / 'geo_casia.json'))['countries']
        for iso, cc in C.items(): s._poly(cc['rings'], m, 255, line=1)
        return m.astype(np.float32) / 255

    def colours(s, snowline, fresh, rain, cloud):
        """the colour map for one moment: tints × shading, snow above the snow line, fresh snow and rain, the cloud veil, lakes, borders"""
        c = s.tint.copy()
        sn = np.clip((s.z - snowline) / 350, 0, 1)[..., None] * np.clip(1.2 - s.slope * 0.35, 0.35, 1)[..., None]   # steep rock keeps less snow
        c = c * (1 - sn) + np.array([244, 247, 252], np.float32) * sn
        if fresh is not None: f = np.clip(fresh, 0, 1)[..., None]; c = c * (1 - 0.75 * f) + np.array([226, 214, 255], np.float32) * 0.75 * f
        if rain is not None: r = np.clip(rain, 0, 1)[..., None]; c = c * (1 - 0.6 * r) + np.array([70, 130, 220], np.float32) * 0.6 * r
        c = c * s.shade[..., None]
        w = s.water[..., None]; c = c * (1 - w) + np.array([62, 126, 186], np.float32) * w
        b = s.border[..., None] * 0.55; c = c * (1 - b) + np.array([40, 52, 80], np.float32) * b
        if cloud is not None: k = np.clip(cloud, 0, 1)[..., None] * 0.55; c = c * (1 - k) + np.array([236, 240, 246], np.float32) * k
        return np.clip(c, 0, 255).astype(np.uint8)


# ---------------------------------------------------------------- the camera
class Cam:
    def __init__(s, x, y, h, yaw, pitch=0.32, fov=1.05): s.x, s.y, s.h, s.yaw, s.pitch, s.fov = x, y, h, yaw, pitch, fov

    @staticmethod
    def mix(a, b, u):
        dy = ((b.yaw - a.yaw + math.pi) % (2 * math.pi)) - math.pi
        return Cam(a.x + (b.x - a.x) * u, a.y + (b.y - a.y) * u, a.h + (b.h - a.h) * u, a.yaw + dy * u, a.pitch + (b.pitch - a.pitch) * u, a.fov + (b.fov - a.fov) * u)

    @staticmethod
    def look(R, lon, lat, dist_km, yaw_deg, alt_m, pitch=0.30):
        """a camera dist_km before the point (lon, lat), looking at it along yaw_deg (0 = north), alt_m high"""
        x, y = R.xy(lon, lat); yw = math.radians(yaw_deg); d = dist_km / KM
        return Cam(x - d * math.sin(yw), y + d * math.cos(yw), alt_m, yw, pitch)


SS = 1.5   # rendered 1.5× and shrunk: smooth edges


def render(L, R, col, cam, sky=True):
    out = _render(L, R, col, cam, sky, int(W * SS), int(H * SS))
    return cv2.resize(out[0], (W, H), interpolation=cv2.INTER_AREA), cv2.resize(out[1], (W, H), interpolation=cv2.INTER_NEAREST)


def _render(L, R, col, cam, sky, W, H):
    img = np.empty((H, W, 3), np.uint8); hor = H * cam.pitch
    if sky:  # the sky: deep blue at the top → pale at the horizon
        t = np.clip(np.arange(H, dtype=np.float32) / max(1, hor + 60), 0, 1)[:, None]
        top, low = np.array([58, 108, 178], np.float32), np.array([206, 226, 242], np.float32)
        img[:] = (top * (1 - t) + low * t).astype(np.uint8)[:, None, :]
    depth = np.full((H, W), 1e9, np.float32); z = np.ascontiguousarray(R.z); col = np.ascontiguousarray(col)
    scale = (W / 2) / math.tan(cam.fov / 2)
    L.render(z.ctypes.data, col.ctypes.data, R.W, R.H, img.ctypes.data, depth.ctypes.data, W, H, cam.x, cam.y, cam.h, cam.yaw, hor, scale,
             VEX / (KM * 1000), 520.0 / KM, cam.fov, 206.0, 226.0, 242.0, 0.0)
    return img, depth


def project(R, cam, lon, lat, el):
    """the screen point of (lon, lat, el) for the camera; None behind it or out of view"""
    x, y = R.xy(lon, lat); dx, dy = x - cam.x, y - cam.y; sy, cy = math.sin(cam.yaw), math.cos(cam.yaw)
    fwd = dx * sy - dy * cy; side = dx * cy + dy * sy
    if fwd < 2: return None
    scale = (W / 2) / math.tan(cam.fov / 2); sx = W / 2 + side / fwd * scale; syy = (cam.h - el) * VEX / (KM * 1000) * scale / fwd + H * cam.pitch
    return (sx, syy, fwd) if -200 < sx < W + 200 else None


# ---------------------------------------------------------------- drawing
def font(c, size, bold=True): c.select_font_face('Inter', cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_BOLD if bold else cairo.FONT_WEIGHT_NORMAL); c.set_font_size(size)


def text(c, s, x, y, size, rgb=INK, bold=True, align='l', a=1.0):
    font(c, size, bold); w = c.text_extents(s)[4]; xx = x - (w if align == 'r' else w / 2 if align == 'c' else 0)
    c.set_source_rgba(*rgb, a); c.move_to(xx, y); c.show_text(s); return w


def rrect(c, x, y, w, h, r):
    r = min(r, w / 2, h / 2); c.new_sub_path(); c.arc(x + w - r, y + r, r, -math.pi / 2, 0); c.arc(x + w - r, y + h - r, r, 0, math.pi / 2)
    c.arc(x + r, y + h - r, r, math.pi / 2, math.pi); c.arc(x + r, y + r, r, math.pi, 1.5 * math.pi); c.close_path()


def ease(x): x = min(1, max(0, x)); return x * x * (3 - 2 * x)


# ---------------------------------------------------------------- the forecast: words, symbols, verdicts
TX = {
    'ru': dict(title='Погода в горах', sub='Узбекистан · Кыргызстан · Казахстан · 3 дня', base='База', top='Вершина', m='м', snow='снег', rainw='дождь', cm='см', wind='ветер', ms='м/с',
               fz='Нулевая изотерма', pss='Перевал', appr='Подъезд', road='Дорога', rv=['свободно', 'осторожно', 'сложно', 'опасно'], days=['Пн', 'Вт', 'Ср', 'Чт', 'Пт', 'Сб', 'Вс'], ski='Лыжи и сноуборд', walk='Прогулка', best='Для кого какой день',
               v=['отлично', 'хорошо', 'так себе', 'не советуем'], src='Прогноз ECMWF IFS · шаг 3 часа', fresh='свежий снег', none='без осадков',
               country={'🇺🇿': 'Узбекистан', '🇰🇬': 'Кыргызстан', '🇰🇿': 'Казахстан'}),
    'uz': dict(title='Tog‘larda ob-havo', sub='O‘zbekiston · Qirg‘iziston · Qozog‘iston · 3 kun', base='Pastki', top='Yuqori', m='m', snow='qor', rainw='yomg‘ir', cm='sm', wind='shamol', ms='m/s',
               fz='Nol izotermasi', pss='Dovon', appr='Yo‘lda', road='Yo‘l', rv=['ochiq', 'ehtiyot bo‘ling', 'qiyin', 'xavfli'], days=['Du', 'Se', 'Ch', 'Pa', 'Ju', 'Sh', 'Ya'], ski='Chang‘i va snoubord', walk='Sayr', best='Kimga qaysi kun',
               v=['a’lo', 'yaxshi', 'o‘rtacha', 'tavsiya etmaymiz'], src='ECMWF IFS prognozi · har 3 soat', fresh='yangi qor', none='yog‘insiz',
               country={'🇺🇿': 'O‘zbekiston', '🇰🇬': 'Qirg‘iziston', '🇰🇿': 'Qozog‘iston'}),
}
LI = {'uz': 0, 'ru': 1, 'en': 2}


def kind(code, night=False):
    c = int(code or 0)
    if c >= 95: return 'thunder'
    if c in (71, 73, 75, 77, 85, 86): return 'snow'
    if c in (51, 53, 55, 56, 57, 61, 63, 65, 66, 67, 80, 81, 82): return 'rain'
    if c in (45, 48): return 'fog'
    if c == 3: return 'cloud'
    if c in (1, 2): return 'partly'
    return 'sun'


def day_verdicts(S, k0, k1):
    """the skiing and the walking verdict (0 best … 3 not advised) for the daytime steps k0..k1 of a spot"""
    T, B = S['top'], S['base']; rng = range(k0, min(k1, len(T['t'])))
    if not rng: return 3, 3
    gust = max((T['gust'][k] or 0) for k in rng) / 3.6; pr = sum((T['prec'][k] or 0) for k in rng); cl = np.mean([(T['cloud'][k] or 0) for k in rng])
    tt = np.mean([T['t'][k] for k in rng]); fresh48 = sum((T['snow'][k] or 0) for k in range(max(0, k0 - 16), k0 + 1))
    ski = 0 if gust < 10 and pr < 1 and cl < 60 and -18 < tt < -1 else 1 if gust < 14 and pr < 3 and tt > -22 else 2 if gust < 18 else 3
    if ski <= 1 and fresh48 >= 5: ski = 0
    if B['t'] and np.mean([B['t'][k] for k in rng]) > 4 and fresh48 < 2: ski = max(ski, 2)   # wet, thin snow at the base
    bt = np.mean([B['t'][k] for k in rng]); bg = max((B['gust'][k] or 0) for k in rng) / 3.6; bp = sum((B['prec'][k] or 0) for k in rng); bc = np.mean([(B['cloud'][k] or 0) for k in rng])
    walk = 0 if bp < 0.3 and bg < 8 and bt > -6 and bc < 50 else 1 if bp < 1 and bg < 12 and bt > -10 else 2 if bp < 4 and bg < 15 else 3
    return ski, walk


def road(S, k0, k1):
    """the road over a pass for steps k0..k1: 0 open … 3 dangerous (snow, ice on a wet road below freezing, storm wind)"""
    T = S['top']; rng = range(k0, min(k1, len(T['t'])))
    if not rng: return 3
    sn = sum((T['snow'][k] or 0) for k in rng); pr = sum((T['prec'][k] or 0) for k in rng); g = max((T['gust'][k] or 0) for k in rng) / 3.6; tm = min(T['t'][k] for k in rng)
    if sn >= 10 or g >= 22 or (pr >= 3 and tm < 0): return 3
    if sn >= 3 or g >= 16 or (pr >= 0.5 and tm < 0.5): return 2
    if sn > 0.2 or pr > 0.2 or tm < -12 or g >= 11: return 1
    return 0


def days_of(S):
    """the steps of each day: [(date, first daytime step, last+1)] for the next 3 days (daytime 08–17)"""
    out = {}
    for k, t in enumerate(S['times']):
        d = t[:10]; h = int(t[11:13])
        if 8 <= h <= 17: out.setdefault(d, []).append(k)
    return [(d, ks[0], ks[-1] + 1) for d, ks in sorted(out.items())][:3]


def post_text(J, L):
    """the channel post: for each resort, three days, the skiing and the walking verdict and why"""
    X = TX[L]; out = [f"🏔 <b>{X['title']} · {X['sub'].split(' · ')[-1]}</b>", f"<i>{X['src']}</i>", '']
    mark = ['🟢', '🟡', '🟠', '🔴']
    for S in J['spots']:
        nm = S['names'][LI[L]]; T, B = S['top'], S['base']
        out.append(f"{S['flag']} <b>{nm}</b> · {S['base_m']}–{S['top_m']} {X['m']}")
        for d, k0, k1 in days_of(S):
            ski, walk = day_verdicts(S, k0, k1); D = dt.date.fromisoformat(d)
            if S.get('kind') == 'pass':
                rv = road(S, max(0, k0 - 2), k1 + 2); sn = sum((S['top']['snow'][k] or 0) for k in range(k0, k1)); tt = [S['top']['t'][k] for k in range(k0, k1)]
                out.append((f"  {X['days'][D.weekday()]} {D.day}: {min(tt):+.0f}…{max(tt):+.0f}°" + (f" · ❄️ {sn:.0f} {X['cm']}" if sn >= 1 else '') + f" — 🚗 {mark[rv]} {X['rv'][rv]}").replace('-', '−')); continue
            sn = sum((T['snow'][k] or 0) for k in range(k0, k1)); tt = [T['t'][k] for k in range(k0, k1)]; bt = [B['t'][k] for k in range(k0, k1)]
            gust = max((T['gust'][k] or 0) for k in range(k0, k1)) / 3.6
            extra = f" · ❄️ {sn:.0f} {X['cm']}" if sn >= 1 else ''
            out.append(f"  {X['days'][D.weekday()]} {D.day}: {X['top'].lower()} {min(tt):+.0f}…{max(tt):+.0f}°, {X['base'].lower()} {min(bt):+.0f}…{max(bt):+.0f}°, "
                       f"💨 {gust:.0f} {X['ms']}{extra} — 🎿 {mark[ski]} {X['v'][ski]} · 🚶 {mark[walk]} {X['v'][walk]}".replace('+-', '−').replace('-', '−'))
        out.append('')
    tip = {'ru': '🎿 — для лыжников (снег, ветер на вершине, видимость), 🚶 — для прогулки у подножия (сухо, тихо, не слишком холодно).',
           'uz': '🎿 — chang‘ichilar uchun (qor, cho‘qqidagi shamol, ko‘rinish), 🚶 — tog‘ etagida sayr uchun (quruq, shamolsiz, juda sovuq emas).'}[L]
    out.append(tip); return '\n'.join(out)


# ---------------------------------------------------------------- the film
class Film:
    def __init__(s, R, L, J, D, lang):
        s.R, s.L, s.J, s.D, s.lang, s.X = R, L, J, D, lang, TX[lang]
        S = J['spots']; s.spots = S; s.t0 = dt.datetime.fromisoformat(S[0]['times'][0])
        # the stops: Chimgan–Amirsoy–Beldersay as one, then Zaamin, Kashka-Suu, Karakol, Shymbulak
        grp = [['amirsoy', 'chimgan', 'beldersay'], ['kamchik'], ['takhta'], ['zomin'], ['tooashuu'], ['kashkasuu'], ['karakol'], ['shymbulak']]
        by = {x['id']: x for x in S}; s.stops = [[by[i] for i in g if i in by] for g in grp]; s.stops = [g for g in s.stops if g]
        yaws = [60, 120, 30, 40, 200, 150, 200, 170]
        s.cams = [Cam.look(R, g[0]['lon'], g[0]['lat'], 95, yaws[k % len(yaws)], 9000, 0.34) for k, g in enumerate(s.stops)]
        s.wide0 = Cam.look(R, 72.5, 41.8, 520, 62, 42000, 0.30); s.wide1 = Cam.look(R, 72.5, 41.8, 380, 72, 30000, 0.31)
        s.TL = []; t = 0.0
        s.TL.append(('intro', t, t + 6.0)); t += 6.0
        for k in range(len(s.stops)):
            s.TL.append(('fly', t, t + 2.2, k)); t += 2.2; s.TL.append(('stop', t, t + 9.0, k)); t += 9.0
        s.TL.append(('fly_out', t, t + 2.0)); t += 2.0; s.TL.append(('summary', t, t + 8.0)); t += 8.0
        s.T = t; s.nsteps = len(S[0]['times'])
        # the weather grid → the relief grid
        ys, xs = np.mgrid[0:R.H:4, 0:R.W:4].astype(np.float32); lon = R.lon0 + xs * R.d / R.kx; lat = R.lat0 - ys * R.d
        g = D.g; s.mx = (((lon - g['lon0']) % 360) / g['d']).astype(np.float32); s.my = ((g['lat0'] - lat) / g['d']).astype(np.float32)
        s.col_cache = {}

    def hour_of(s, k):  # step k (Tashkent time) → hours after the ECMWF run
        t = dt.datetime.fromisoformat(s.spots[0]['times'][0]) + dt.timedelta(hours=3 * k) - dt.timedelta(hours=5)
        return (t.replace(tzinfo=dt.timezone.utc) - s.D.run).total_seconds() / 3600

    def colours(s, kf):
        """the colour map at step kf (float): fresh snow / rain / clouds from the ECMWF grid, the snow line from the freezing level at the resorts"""
        key = round(kf * 4) / 4
        if key in s.col_cache: return s.col_cache[key]
        h = s.hour_of(key); D = s.D; import globe_video as G
        R3 = G.rain_at(D, h) * 3; T = G.at(D, D.T, D.ts, h); C = G.at(D, D.C, D.ts, h)
        up = lambda A: cv2.resize(cv2.remap(A.astype(np.float32), s.mx, s.my, cv2.INTER_LINEAR, borderMode=cv2.BORDER_WRAP), (s.R.W, s.R.H), interpolation=cv2.INTER_CUBIC)
        R3, T, C = up(R3), up(T), up(C)
        cold = (T - (s.R.z - 0) * 0.0) < 0.5   # T is at the model's ground; on the high ground it is colder still: snow where it is cold
        cold = cold | (s.R.z > 2400)
        inten = np.clip(np.log1p(np.maximum(R3 - 0.1, 0)) / math.log1p(6), 0, 1)
        k0 = int(key); fz = np.nanmean([x['top']['fz'][min(k0, len(x['top']['fz']) - 1)] or 3000 for x in s.spots]); snowline = max(1900.0, min(4000.0, fz + 500))   # the lasting snow cover: high ground only; fresh snow is drawn apart
        col = s.R.colours(snowline, inten * cold, inten * ~cold, np.clip((C - 60) / 40, 0, 1) * 0.45)
        if len(s.col_cache) > 6: s.col_cache.clear()
        s.col_cache[key] = col; return col

    def seg(s, t):
        for g in s.TL:
            if g[1] <= t < g[2]: return g
        return s.TL[-1]

    def frame(s, t):
        g = s.seg(t); kind, a, b = g[0], g[1], g[2]; u = (t - a) / (b - a)
        if kind == 'intro': cam = Cam.mix(s.wide0, s.wide1, ease(u)); kf = 0
        elif kind == 'fly':
            k = g[3]; src = s.wide1 if k == 0 else s.orbit(k - 1, 1.0); cam = Cam.mix(src, s.cams[k], ease(u)); kf = s.step_at(k, 0)
        elif kind == 'stop': k = g[3]; cam = s.orbit(k, u); kf = s.step_at(k, u)
        elif kind == 'fly_out': cam = Cam.mix(s.orbit(len(s.stops) - 1, 1.0), s.wide1, ease(u)); kf = s.nsteps - 1
        else: cam = s.wide1; kf = s.nsteps - 1
        img, dep = render(s.L, s.R, s.colours(kf), cam)
        bgra = np.dstack([img[..., ::-1], np.full((H, W), 255, np.uint8)]).copy()
        surf = cairo.ImageSurface.create_for_data(memoryview(bgra.reshape(-1)), cairo.FORMAT_ARGB32, W, H); c = cairo.Context(surf)
        if kind == 'intro': s.d_intro(c, cam, u, t)
        elif kind == 'stop': s.d_stop(c, cam, g[3], u, kf, t)
        elif kind == 'summary': s.d_summary(c, u, t)
        s.brand(c, t, kf, kind)
        surf.flush(); return bgra[..., :3]

    def orbit(s, k, u):
        c0 = s.cams[k]; yaw = c0.yaw + math.radians(10) * u; S0 = s.stops[k][0]; x, y = s.R.xy(S0['lon'], S0['lat']); d = 95 / KM * (1 - 0.12 * u)
        return Cam(x - d * math.sin(yaw), y + d * math.cos(yaw), c0.h * (1 - 0.1 * u), yaw, c0.pitch)

    def step_at(s, k, u):  # at each stop the 3 days run through: all the 3-hour steps
        return min(s.nsteps - 1.0, max(0.0, (s.nsteps - 1) * min(1, max(0, (u - 0.08) / 0.84))))

    # ---- overlays
    def brand(s, c, t, kf, kind):
        rrect(c, 34, 30, 412, 66, 14); c.set_source_rgba(*NAVY, 0.94); c.fill(); BR_.cairo_png(c, cairo, 'mark.png', 66, 63, 46); text(c, 'osmon', 98, 75, 34, WHITE, True); text(c, s.X['title'], 224, 73, 22, (0.85, 0.9, 1.0), True)
        if kind not in ('intro', 'summary'):
            k = int(round(kf)); tt = dt.datetime.fromisoformat(s.spots[0]['times'][min(k, s.nsteps - 1)])
            lab = f"{s.X['days'][tt.weekday()]} {tt.day:02d}.{tt.month:02d} · {tt.hour:02d}:00"
            rrect(c, W - 400, 30, 366, 66, 14); c.set_source_rgba(*NAVY, 0.94); c.fill(); text(c, lab, W - 217, 75, 32, WHITE, True, 'c')
        text(c, s.X['src'] + ' · @osmon_obhavo', W - 36, H - 22, 18, WHITE, False, 'r', 0.9); BR_.cairo_png(c, cairo, 'seal.png', W - 100, H - 125, 120, 0.95)

    def pin(c, x, y, label, sub, temp=None, a=1.0):
        pass

    def label(s, c, p, name, h_m, a=1.0, big=False):
        """a summit: a dot and a tag with its name and height"""
        x, y, _ = p; sz = 22 if big else 18; font(c, sz, True); w = max(c.text_extents(name)[4], 0) + 24; hh = sz + 30
        c.set_source_rgba(*NAVY, 0.85 * a); c.set_line_width(2); c.move_to(x, y); c.line_to(x, y - 46); c.stroke()
        c.set_source_rgba(1, 1, 1, a); c.arc(x, y, 5, 0, 2 * math.pi); c.fill()
        rrect(c, x - w / 2, y - 46 - hh, w, hh, 10); c.set_source_rgba(1, 1, 1, 0.92 * a); c.fill()
        text(c, name, x, y - 46 - hh + sz + 4, sz, INK, True, 'c', a); text(c, f"{h_m} {s.X['m']}", x, y - 54, 15, MUT, True, 'c', a)

    def d_intro(s, c, cam, u, t):
        a = ease(u / 0.25) * (1 - ease((u - 0.82) / 0.18))
        done = []
        for nm, la, lo, hm in sorted(s.J['peaks'], key=lambda q: -q[3]):
            p = project(s.R, cam, lo, la, hm)
            if p and all(abs(p[0] - q[0]) > 260 or abs(p[1] - q[1]) > 70 for q in done): done.append(p); s.label(c, p, nm[LI[s.lang]], hm, a * ease((u - 0.3) / 0.3))
        rrect(c, W / 2 - 520, H - 300, 1040, 170, 26); c.set_source_rgba(*NAVY, 0.9 * a); c.fill()
        text(c, s.X['title'], W / 2, H - 222, 68, WHITE, True, 'c', a); text(c, s.X['sub'], W / 2, H - 162, 32, (1.0, 0.8, 0.5), True, 'c', a)

    def d_stop(s, c, cam, k, u, kf, t):
        G = s.stops[k]; S0 = G[0]; X = s.X; ki = int(round(kf)); a = ease(u / 0.12) * (1 - ease((u - 0.93) / 0.07)); import globe_video as GV
        pk = S0.get('peak')
        if pk: p = project(s.R, cam, pk[2], pk[1], pk[3]); p and s.label(c, p, pk[0][LI[s.lang]], pk[3], a, True)
        for S in G[:1]:   # the resort: its top and its base as tags on the slope, the temperature in a coloured square
            for lv, el in ((('top', S['top_m']),) if S.get('kind') == 'pass' else (('top', S['top_m']), ('base', S['base_m']))):
                p = project(s.R, cam, S['lon'], S['lat'], el)
                if not p: continue
                tv = S[lv]['t'][min(ki, s.nsteps - 1)]; x, y = p[0], p[1]
                font(c, 18, True); nm = f"{S['names'][LI[s.lang]]} · {el} {X['m']}" if lv == 'top' else f"{el} {X['m']}"; w = c.text_extents(nm)[4] + 74
                rrect(c, x + 10, y - 20, w, 40, 10); c.set_source_rgba(1, 1, 1, 0.92 * a); c.fill()
                bg = GV.tbox_rgb(tv); rrect(c, x + 14, y - 16, 52, 32, 8); c.set_source_rgba(*bg[0], a); c.fill()
                text(c, f"{round(tv):d}°".replace('-', '−'), x + 40, y + 7, 20, bg[1], True, 'c', a); text(c, nm, x + 72, y + 7, 18, INK, True, 'l', a)
                c.set_source_rgba(1, 1, 1, a); c.arc(x, y, 6, 0, 2 * math.pi); c.fill(); c.set_source_rgba(*NAVY, a); c.arc(x, y, 3.5, 0, 2 * math.pi); c.fill()
        s.panel(c, S0, kf, a, t)

    def panel(s, c, S, kf, a, t):
        """the right card: the resort, now (this step) at its top and base, and the 3 days as a strip of 3-hour columns"""
        import globe_video as GV
        X = s.X; ki = min(s.nsteps - 1, int(round(kf))); x0, y0, w, h = W - 640, 130, 600, 520; x0 += 700 * (1 - ease(a * 1.2))
        rrect(c, x0, y0, w, h, 24); c.set_source_rgba(1, 1, 1, 0.94 * a); c.fill()
        rrect(c, x0, y0, w, 92, 24); c.set_source_rgba(*NAVY, a); c.fill(); c.rectangle(x0, y0 + 60, w, 32); c.fill()
        cw = text(c, X['country'][S['flag']], x0 + w - 28, y0 + 52, 22, (0.8, 0.87, 1.0), True, 'r', a); nm = S['names'][LI[s.lang]]; fs = 38
        font(c, fs); 
        while fs > 22 and c.text_extents(nm)[4] > w - 80 - cw: fs -= 2; font(c, fs)
        text(c, nm, x0 + 28, y0 + 52, fs, WHITE, True, 'l', a)
        tt = dt.datetime.fromisoformat(S['times'][ki]); night = tt.hour < 6 or tt.hour >= 18
        for r, (lv, el) in enumerate((('top', S['top_m']), ('base', S['base_m']))):
            V = S[lv]; yy = y0 + 150 + r * 112; kd = kind(V['code'][ki]); kd = 'snow' if kd == 'rain' and V['t'][ki] < 0.5 else kd; GV.icon(c, kd if not (night and kd in ('sun', 'partly')) else 'cloud' if kd == 'partly' else kd, x0 + 70, yy, 74, t)
            isp = S.get('kind') == 'pass'; text(c, f"{(X['pss'] if isp else X['top']) if lv == 'top' else (X['appr'] if isp else X['base'])} · {el} {X['m']}", x0 + 130, yy - 18, 22, MUT, True, 'l', a)
            tv = V['t'][ki]; bg = GV.tbox_rgb(tv); rrect(c, x0 + 130, yy - 6, 104, 54, 12); c.set_source_rgba(*bg[0], a); c.fill()
            text(c, f"{round(tv):+d}°".replace('-', '−').replace('+0', '0'), x0 + 182, yy + 34, 34, bg[1], True, 'c', a)
            sn = V['snow'][ki] or 0; pr = V['prec'][ki] or 0; gs = (V['gust'][ki] or 0) / 3.6
            cold = tv < 0.5; sn = max(sn, pr * 1.0) if cold else sn   # below freezing it falls as snow (≈ 1 cm per mm)
            info = f"{X['wind']} {gs:.0f} {X['ms']} · " + (f"{X['snow']} {sn:.1f} {X['cm']}" if sn >= 0.1 else f"{X['rainw']} {pr:.1f} mm" if pr >= 0.1 else X['none'])
            text(c, info, x0 + 252, yy + 30, 22, INK, True, 'l', a)
        fz = S['top']['fz'][ki]
        if fz is not None: text(c, f"{X['fz']}: {fz:.0f} {X['m']}", x0 + 28, y0 + 380, 22, (0.2, 0.4, 0.75), True, 'l', a)
        if S.get('kind') == 'pass':   # the road now (this step ± 3 h)
            rv = road(S, max(0, ki - 1), ki + 2); RC = [(0.2, 0.65, 0.3), (0.85, 0.7, 0.1), (0.95, 0.5, 0.15), (0.85, 0.2, 0.2)]
            rrect(c, x0 + w - 250, y0 + 352, 222, 40, 12); c.set_source_rgba(*RC[rv], a); c.fill(); text(c, f"{X['road']}: {X['rv'][rv]}", x0 + w - 139, y0 + 379, 20, WHITE, True, 'c', a)
        # the 3-day strip: the top's temperature as coloured columns, fresh snow as violet bars, the cursor
        sx0, sy0, sw, sh = x0 + 28, y0 + 400, w - 56, 96; n = s.nsteps; bw = sw / n; T = S['top']['t']; SN = S['top']['snow']
        for k in range(n):
            bg = GV.tbox_rgb(T[k])[0]; c.set_source_rgba(*bg, 0.9 * a); c.rectangle(sx0 + k * bw + 1, sy0 + 40, bw - 2, 22); c.fill()
            if (SN[k] or 0) >= 0.1: hgt = min(38, 8 + SN[k] * 6); c.set_source_rgba(0.55, 0.42, 0.9, a); c.rectangle(sx0 + k * bw + 2, sy0 + 38 - hgt, bw - 4, hgt); c.fill()
            tk = dt.datetime.fromisoformat(S['times'][k])
            if tk.hour == 14: text(c, f"{X['days'][tk.weekday()]} {tk.day}", sx0 + k * bw + bw / 2, sy0 + 86, 17, MUT, True, 'c', a)
        cx = sx0 + (kf + 0.5) * bw; c.set_source_rgba(*ACC, a); c.set_line_width(4); c.move_to(cx, sy0 + 4); c.line_to(cx, sy0 + 66); c.stroke()

    def d_summary(s, c, u, t):
        X = s.X; a = ease(u / 0.2); c.set_source_rgba(0.95, 0.96, 0.98, 0.93 * a); c.paint()
        text(c, X['best'], 80, 150, 56, NAVY, True, 'l', a); mark = [(0.2, 0.65, 0.3), (0.85, 0.7, 0.1), (0.95, 0.5, 0.15), (0.85, 0.2, 0.2)]
        D0 = days_of(s.spots[0])
        for i, (d, _, _) in enumerate(D0):
            Dd = dt.date.fromisoformat(d); text(c, f"{X['days'][Dd.weekday()]} {Dd.day}", 900 + i * 330, 150, 30, MUT, True, 'c', a)
        text(c, f"{X['ski']} · {X['walk']}", W - 80, 196, 22, MUT, True, 'r', a)
        for r, S in enumerate(s.spots):
            y = 200 + r * 82; ar = ease((u - 0.1 - r * 0.04) / 0.2) * a
            rrect(c, 60, y, W - 120, 74, 16); c.set_source_rgba(1, 1, 1, ar); c.fill()
            text(c, f"{S['names'][LI[s.lang]]}", 90, y + 49, 32, INK, True, 'l', ar); text(c, X['country'][S['flag']], 560, y + 47, 22, MUT, True, 'l', ar)
            for i, (d, k0, k1) in enumerate(days_of(S)):
                ski, walk = day_verdicts(S, k0, k1); xx = 900 + i * 330
                if S.get('kind') == 'pass':
                    rv = road(S, max(0, k0 - 2), k1 + 2); rrect(c, xx - 140, y + 9, 280, 56, 14); c.set_source_rgba(*mark[rv], ar); c.fill()
                    text(c, f"{X['road']}: {X['rv'][rv]}", xx, y + 45, 19, WHITE, True, 'c', ar); continue
                for j, (v, lab) in enumerate(((ski, X['ski']), (walk, X['walk']))):
                    rrect(c, xx - 140 + j * 145, y + 9, 135, 56, 14); c.set_source_rgba(*mark[v], ar); c.fill()
                    text(c, X['v'][v], xx - 72 + j * 145, y + 45, 19, WHITE, True, 'c', ar)


def main():
    ap = argparse.ArgumentParser(); ap.add_argument('dem'); ap.add_argument('data'); ap.add_argument('out'); ap.add_argument('--e7', nargs=2); ap.add_argument('--fixture', action='store_true'); ap.add_argument('--tex', default='')
    ap.add_argument('--langs', default='uz,ru'); ap.add_argument('--stills', default=''); ap.add_argument('--procs', type=int, default=2)
    a = ap.parse_args(); out = pathlib.Path(a.out); out.mkdir(parents=True, exist_ok=True)
    sys.path.insert(0, str(HERE)); import globe_video as G
    D = G.fixture() if a.fixture else G.load(a.e7[0], a.e7[1]); R = Relief(a.dem, a.tex or None); J = json.load(open(a.data)); L = lib()
    for lang in a.langs.split(','):
        F = Film(R, L, J, D, lang); (out / f'mtn3d_{lang}.txt').write_text(post_text(J, lang)); print(lang, f'{F.T:.1f} s', flush=True)
        if a.stills:
            for sec in a.stills.split(','): cv2.imwrite(str(out / f'still_mtn3d_{lang}_{sec}.jpg'), F.frame(float(sec)), [cv2.IMWRITE_JPEG_QUALITY, 88])
            continue
        n = int(F.T * FPS); k = max(1, a.procs); parts = []
        import multiprocessing as mp
        def seg(b):
            n0, n1, path = b
            p = subprocess.Popen(['ffmpeg', '-loglevel', 'error', '-y', '-f', 'rawvideo', '-pix_fmt', 'bgr24', '-s', f'{W}x{H}', '-r', str(FPS), '-i', '-', '-c:v', 'libx264', '-preset', 'veryfast', '-crf', '24', '-maxrate', '3200k', '-bufsize', '6400k', '-pix_fmt', 'yuv420p', path], stdin=subprocess.PIPE)   # ≤ 45 MB: under Telegram's 50 MB
            for i in range(n0, n1): p.stdin.write(np.ascontiguousarray(F.frame(i / FPS)).tobytes())
            p.stdin.close(); p.wait(); return path
        bounds = [(n * j // k, n * (j + 1) // k, str(out / f'_s_{lang}_{j}.mp4')) for j in range(k)]
        procs = [mp.get_context('fork').Process(target=seg, args=(b,)) for b in bounds]
        for p in procs: p.start()
        for p in procs: p.join()
        lst = out / f'_l_{lang}.txt'; lst.write_text(''.join(f"file '{pathlib.Path(b[2]).name}'\n" for b in bounds))
        import music; wav = out / f'_m_{lang}.wav'; music.make(str(wav), F.T + 1, bells=[g[1] for g in F.TL if g[0] == 'stop'])
        subprocess.run(['ffmpeg', '-loglevel', 'error', '-y', '-f', 'concat', '-safe', '0', '-i', str(lst), '-i', str(wav), '-map', '0:v', '-map', '1:a', '-c:v', 'copy', '-c:a', 'aac', '-b:a', '112k',
                        '-shortest', '-movflags', '+faststart', str(out / f'mtn3d_{lang}.mp4')], check=True)
        for b in bounds: os.remove(b[2])
        lst.unlink(); wav.unlink(); print('done', lang, flush=True)


if __name__ == '__main__' and not (len(sys.argv) > 1 and sys.argv[1] == '--test'):
    main()


if __name__ == '__main__' and len(sys.argv) > 1 and sys.argv[1] == '--test':
    R = Relief(sys.argv[2]); L = lib(); col = R.colours(3400, None, None, None)
    for k, (lo, la, dist, yaw, alt) in enumerate([(70.0, 41.5, 60, 45, 4200), (77.1, 43.1, 45, 170, 4800), (75.5, 42.2, 300, 70, 14000)]):
        cam = Cam.look(R, lo, la, dist, yaw, alt); import time; t0 = time.time(); img, dep = render(L, R, col, cam); print('frame', time.time() - t0)
        cv2.imwrite(f'{sys.argv[3]}/t{k}.jpg', img[..., ::-1])
