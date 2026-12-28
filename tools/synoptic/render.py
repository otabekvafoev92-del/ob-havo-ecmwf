"""OSMON · Atmosfera tahlili — the film (our own engine: an orthographic globe camera over real relief, the model fields drawn on it).

  python3 tools/synoptic/render.py DATADIR LANG OUT.mp4 [--peek t1,t2,…]
DATADIR: the model fields (IFS.npz, AIFS.npz, GFS.npz), facts.json, script.json, voice/<lang>_<scene>.mp3 (their lengths set the scenes),
         base/ (the textures: world.jpg 4096×2048 equirectangular, ca.jpg the Central Asian close-up, lines.json the Osmon borders, coast.json)
One continuous camera (centre lon/lat, globe radius in px) eased between the scenes (quintic in-out); the fields between two model steps are
blended only to make the motion smooth — the time label shows the model step itself. Isobars every 4 hPa, the tracked H / L with their real
movement, 850 / 250 hPa wind particles moved by the model wind, the 2 °C temperature steps with the 0 °C isotherm."""
import datetime as dt, json, math, pathlib, subprocess, sys
import numpy as np, cv2
import cairocffi as cairo

FW, FH, FPS = 1920, 1080, 30
INK = (0x14 / 255, 0x2D / 255, 0x43 / 255); GREY = (0x64 / 255, 0x74 / 255, 0x8B / 255); GOLD = (0xE8 / 255, 0xB8 / 255, 0x4B / 255)
BLUE = (0x00 / 255, 0x75 / 255, 0xC9 / 255); WARM = (0xE8 / 255, 0x75 / 255, 0x19 / 255); YEL = (0xFA / 255, 0xCC / 255, 0x15 / 255)
TZ = dt.timedelta(hours=5)
WD = {'uz': ['Dushanba', 'Seshanba', 'Chorshanba', 'Payshanba', 'Juma', 'Shanba', 'Yakshanba'], 'ru': ['Понедельник', 'Вторник', 'Среда', 'Четверг', 'Пятница', 'Суббота', 'Воскресенье']}
MON = {'uz': ['yanvar', 'fevral', 'mart', 'aprel', 'may', 'iyun', 'iyul', 'avgust', 'sentabr', 'oktabr', 'noyabr', 'dekabr'],
       'ru': ['января', 'февраля', 'марта', 'апреля', 'мая', 'июня', 'июля', 'августа', 'сентября', 'октября', 'ноября', 'декабря']}
CENTRES = [('Toshkent', 69.24, 41.30), ('Nukus', 59.61, 42.46), ('Urganch', 60.63, 41.55), ('Buxoro', 64.42, 39.77), ('Navoiy', 65.38, 40.10), ('Qarshi', 65.79, 38.86),
           ('Termiz', 67.28, 37.22), ('Samarqand', 66.96, 39.65), ('Jizzax', 67.84, 40.12), ('Guliston', 68.78, 40.49), ('Nurafshon', 69.36, 41.04),
           ('Namangan', 71.67, 41.00), ('Andijon', 72.34, 40.78), ('Farg‘ona', 71.78, 40.39)]
TXT = {'uz': dict(brand='OSMON', show='Atmosfera tahlili', model='Model', run='hisob', step='Prognoz', legend_t='Harorat, °C', legend_t850='850 gPa harorati, °C',
                  legend_jet='250 gPa shamol, m/s', legend_msl='Izobarlar har 4 gPa', fronts='', hi='Yuqori bosim', lo='Past bosim', note='Material ochiq meteorologik modellar ma’lumotlari asosida Osmon tomonidan mustaqil tayyorlangan',
                  ens='Ansambl 10–90 %', median='Ansambl medianasi', prev='IFS kechagi hisob', tk='Toshkent · kunduzgi eng yuqori harorat, °C', vortex='60° sh.k. · 10 gPa · o‘rtacha zonal shamol, m/s', smooth='oraliq kadrlar — faqat silliq animatsiya uchun'),
       'ru': dict(brand='OSMON', show='Анализ атмосферы', model='Модель', run='расчёт', step='Прогноз', legend_t='Температура, °C', legend_t850='Температура на 850 гПа, °C',
                  legend_jet='Ветер на 250 гПа, м/с', legend_msl='Изобары через 4 гПа', fronts='', hi='Высокое давление', lo='Низкое давление', note='Материал самостоятельно подготовлен Osmon на основе открытых данных численных метеорологических моделей',
                  ens='Ансамбль 10–90 %', median='Медиана ансамбля', prev='IFS вчерашний расчёт', tk='Ташкент · максимальная температура днём, °C', vortex='60° с.ш. · 10 гПа · средний зональный ветер, м/с', smooth='промежуточные кадры — только для плавности')}


def q5(t): t = min(1.0, max(0.0, t)); return 16 * t ** 5 if t < .5 else 1 - (-2 * t + 2) ** 5 / 2


# ---------- the orthographic camera ----------
class Cam:
    def __init__(self, lon0, lat0, R, cx=FW / 2, cy=FH / 2 + 20):
        self.l0, self.p0, self.R, self.cx, self.cy = math.radians(lon0), math.radians(lat0), R, cx, cy
    def inverse(self, W, H, step=1):
        x = (np.arange(0, W, step, dtype=np.float32) - self.cx) / self.R; y = (self.cy - np.arange(0, H, step, dtype=np.float32)) / self.R
        X, Y = np.meshgrid(x, y); rho = np.sqrt(X * X + Y * Y); ok = rho < 1.0
        c = np.arcsin(np.clip(rho, 0, 1)); sc, cc = np.sin(c), np.cos(c); sp, cp = math.sin(self.p0), math.cos(self.p0)
        with np.errstate(invalid='ignore', divide='ignore'):
            lat = np.arcsin(np.clip(cc * sp + np.where(rho > 0, Y * sc * cp / rho, 0), -1, 1))
            lon = self.l0 + np.arctan2(X * sc, rho * cc * cp - Y * sc * sp)
        return np.degrees(lon), np.degrees(lat), ok, rho
    def fwd(self, lon, lat):
        lon, lat = np.radians(np.asarray(lon, np.float64)), np.radians(np.asarray(lat, np.float64))
        cosc = math.sin(self.p0) * np.sin(lat) + math.cos(self.p0) * np.cos(lat) * np.cos(lon - self.l0)
        x = self.R * np.cos(lat) * np.sin(lon - self.l0); y = self.R * (math.cos(self.p0) * np.sin(lat) - math.sin(self.p0) * np.cos(lat) * np.cos(lon - self.l0))
        return self.cx + x, self.cy - y, cosc > 0.02


def lerp_cam(a, b, q):
    dl = ((b[0] - a[0] + 180) % 360) - 180
    return (a[0] + dl * q, a[1] + (b[1] - a[1]) * q, math.exp(math.log(a[2]) + (math.log(b[2]) - math.log(a[2])) * q))


# ---------- colours ----------
def lut_temp(step=2, lo=-40, hi=40):
    """stepped 2 °C: violet → blue (cold), pale at 0, yellow → orange → red (warm)"""
    stops = [(-40, (88, 28, 135)), (-30, (124, 58, 237)), (-20, (37, 99, 235)), (-10, (56, 189, 248)), (-2, (186, 230, 253)), (0, (240, 249, 255)),
             (2, (254, 249, 195)), (10, (253, 224, 71)), (20, (249, 115, 22)), (30, (220, 38, 38)), (40, (127, 29, 29))]
    def col(v):
        for (a, ca), (b, cb) in zip(stops, stops[1:]):
            if a <= v <= b: f = (v - a) / (b - a); return tuple(int(ca[i] + (cb[i] - ca[i]) * f) for i in range(3))
        return stops[0][1] if v < stops[0][0] else stops[-1][1]
    L = np.zeros((256, 3), np.uint8)
    for i in range(256):
        v = lo + (hi - lo) * i / 255; vb = math.floor(v / step) * step + step / 2; L[i] = col(vb)
    return L, lo, hi


def lut_jet():
    L = np.zeros((256, 4), np.uint8)
    for i in range(256):
        v = 80 * i / 255
        if v < 30: L[i] = (0, 0, 0, 0); continue
        f = min(1, (v - 30) / 50); c = (int(250 - 30 * f), int(204 - 170 * f), int(21 + 150 * f)); L[i] = (*c, int(120 + 110 * min(1, (v - 30) / 15)))
    return L


# ---------- the film ----------
def main():
    d = pathlib.Path(sys.argv[1]); lang = sys.argv[2]; out = pathlib.Path(sys.argv[3]); peek = []
    if '--peek' in sys.argv: peek = [float(x) for x in sys.argv[sys.argv.index('--peek') + 1].split(',')]
    T = TXT[lang]; F = json.load(open(d / 'facts.json')); SCR = json.load(open(d / 'script.json'))
    I = np.load(d / 'IFS.npz'); steps = [int(s) for s in I['steps']]; run = dt.datetime.fromisoformat(str(I['run']).replace('Z', ''))
    fld = {k: I[k].astype(np.float32) for k in ('msl', 't2', 't850', 'u850', 'v850', 'u250', 'v250', 'z500') if k in I.files}
    G = np.load(d / 'GFS.npz') if (d / 'GFS.npz').exists() else None
    if G is not None and 'u10hpa' in G.files: fld['u10hpa'] = G['u10hpa'].astype(np.float32)
    for k in fld: fld[k] = np.nan_to_num(fld[k], nan=float(np.nanmean(fld[k])))
    WORLD = cv2.imread(str(d / 'base' / 'world.jpg'))[..., ::-1].copy(); CA = cv2.imread(str(d / 'base' / 'ca.jpg'))[..., ::-1].copy()
    CAB = json.load(open(d / 'base' / 'ca.json'))   # lon0, lon1, lat0, lat1 of the close-up texture
    LN = json.load(open(d / 'base' / 'lines.json')); CO = json.load(open(d / 'base' / 'coast.json'))
    LT, tlo, thi = lut_temp(); LJ = lut_jet()
    # ---- the scenes and their camera; the voice's length sets each scene's length ----
    CAMS = dict(globe=(52, 32, 430), msl=(68, 46, 1250), t850=(66, 44, 1700), jet=(70, 43, 1050), vortex=(60, 88, 470), uz=(64.6, 40.9, 4300), models=(64.6, 40.9, 4300), end=(64.6, 40.9, 2600))
    sc = []
    SHORT = '--short' in sys.argv   # the Telegram cut (45–60 s): the pressure systems, Uzbekistan, the week
    for s in SCR['scenes']:
        if SHORT and s['id'] not in ('eurasia', 'uz', 'end'): continue
        mp3 = d / 'voice' / f"{lang}_{s['id']}.mp3"; dur = 0.0
        if mp3.exists():
            r = subprocess.run(['ffprobe', '-v', 'error', '-show_entries', 'format=duration', '-of', 'csv=p=0', str(mp3)], capture_output=True, text=True); dur = float(r.stdout.strip() or 0)
        sc.append(dict(s, dur=dur, secs=max(6.0, dur + 1.6) + (3.5 if s['kind'] in ('msl', 't850', 'jet', 'uz') else 0), mp3=str(mp3) if mp3.exists() else None))
    t0 = 0.0
    for s in sc: s['t0'] = t0; t0 += s['secs']
    total = t0; n = int(total * FPS)
    TR = 3.0   # the camera's move between scenes, s
    # ---- particles (lon, lat, age) for the wind scenes ----
    rng = np.random.default_rng(7)
    def seed(nn, box): return np.stack([rng.uniform(box[0], box[1], nn), rng.uniform(box[2], box[3], nn), rng.uniform(0, 60, nn)], 1).astype(np.float32)
    P = {'t850': seed(5000, (20, 120, 20, 70)), 'jet': seed(5000, (0, 140, 15, 70)), 'globe': seed(2600, (-20, 140, 0, 80))}
    TRAIL = {}
    def field_at(name, h):   # the field at forecast hour h (blended between the two model steps around it)
        a = fld[name]; i = max(0, min(len(steps) - 2, int(h // 6))); f = min(1.0, max(0.0, (h - steps[i]) / 6.0)); return a[i] * (1 - f) + a[i + 1] * f
    def sample(A, lon, lat):  # bilinear on the 0.5° grid (rows from 90°N)
        x = (np.mod(lon, 360) / 0.5).astype(np.float32); y = ((90 - lat) / 0.5).astype(np.float32)
        return cv2.remap(A, x.reshape(1, -1), y.reshape(1, -1), cv2.INTER_LINEAR, borderMode=cv2.BORDER_WRAP).ravel()
    MAPK = None; MAPV = None
    ff = None
    if not peek:
        ff = subprocess.Popen(['ffmpeg', '-y', '-loglevel', 'error', '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-s', f'{FW}x{FH}', '-r', str(FPS), '-i', '-',
                               '-c:v', 'libx264', '-preset', 'veryfast', '-crf', '20', '-pix_fmt', 'yuv420p', '-color_primaries', 'bt709', '-color_trc', 'bt709', '-colorspace', 'bt709', str(out.with_suffix('.v.mp4'))], stdin=subprocess.PIPE)
    frames = [int(p * FPS) for p in peek] if peek else range(n)
    STILL = {int((s_['t0'] + s_['secs'] * 0.72) * FPS): s_['id'] for s_ in sc}   # one control frame (Full HD) per scene
    for fi in frames:
        t = fi / FPS; si = max(i for i, s in enumerate(sc) if s['t0'] <= t + 1e-6); s = sc[si]; ts = t - s['t0']
        prev = sc[si - 1] if si else s
        ca, cb = CAMS[prev['kind']] if si else CAMS[s['kind']], CAMS[s['kind']]
        q = q5(ts / TR); cam = lerp_cam(ca, cb, q)
        drift = 1 + 0.03 * q5(max(0, ts - TR) / max(1, s['secs'] - TR))            # a slow push-in while the voice speaks
        C = Cam(cam[0], cam[1], cam[2] * drift)
        # forecast hour shown: the animated scenes run through the 168 hours, the others show the start
        anim = s['kind'] in ('msl', 't850', 'jet', 'uz')
        h = 168.0 * q5(max(0.0, ts - TR * 0.6) / max(1.0, s['secs'] - TR * 0.6 - 0.8)) * 0.999 if anim else (0.0 if s['kind'] in ('globe', 'vortex') else 24.0)
        hstep = steps[min(len(steps) - 1, int(round(h / 6)))]
        # ---- the ground (cached per camera) ----
        key = (round(cam[0], 4), round(cam[1], 4), round(cam[2] * drift, 2))
        if key != MAPK:
            lon, lat, ok, rho = C.inverse(FW, FH); MAPK = key
            wx = (np.mod(lon + 180, 360) / 360 * WORLD.shape[1]).astype(np.float32); wy = ((90 - lat) / 180 * WORLD.shape[0]).astype(np.float32)
            g = cv2.remap(WORLD, wx, wy, cv2.INTER_LINEAR, borderMode=cv2.BORDER_WRAP)
            if C.R > 1600:   # the Central Asian close-up texture where it covers
                cx_ = ((lon - CAB[0]) / (CAB[1] - CAB[0]) * CA.shape[1]).astype(np.float32); cy_ = ((CAB[3] - lat) / (CAB[3] - CAB[2]) * CA.shape[0]).astype(np.float32)
                inside = (cx_ >= 0) & (cx_ < CA.shape[1] - 1) & (cy_ >= 0) & (cy_ < CA.shape[0] - 1)
                gc = cv2.remap(CA, cx_, cy_, cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE); g[inside] = gc[inside]
            # limb: a soft atmosphere ring; the space behind the globe is a light studio background
            shade = np.clip(1.08 - 0.18 * rho ** 4, 0.75, 1.05)[..., None]
            bg = np.full((FH, FW, 3), (231, 237, 243), np.uint8)
            ring = np.clip(1 - np.abs(rho - 1.0) / 0.035, 0, 1)[..., None] * (~ok)[..., None]
            base = np.where(ok[..., None], np.clip(g * shade, 0, 255), bg).astype(np.float32)
            base = base * (1 - ring * 0.6) + np.array([173, 206, 235], np.float32) * ring * 0.6
            MAPV = (lon.astype(np.float32), lat.astype(np.float32), ok, base.astype(np.uint8))
        lon, lat, ok, base = MAPV
        img = base.copy()
        fx = (np.mod(lon, 360) / 0.5).astype(np.float32); fy = ((90 - lat) / 0.5).astype(np.float32)
        def layer(A):
            return cv2.remap(A, fx, fy, cv2.INTER_LINEAR, borderMode=cv2.BORDER_WRAP)
        k = s['kind']
        if k in ('t850', 'uz'):
            A = layer(field_at('t850' if k == 't850' else 't2', h)); idx = np.clip((A - tlo) / (thi - tlo) * 255, 0, 255).astype(np.uint8)
            col = LT[idx]; a = 0.62 if k == 't850' else 0.70
            img = np.where(ok[..., None], (img * (1 - a) + col * a), img).astype(np.uint8)
        elif k == 'jet':
            A = layer(np.hypot(field_at('u250', h), field_at('v250', h))); c4 = LJ[np.clip(A / 80 * 255, 0, 255).astype(np.uint8)]
            al = (c4[..., 3:4] / 255.0) * ok[..., None]; img = (img * (1 - al) + c4[..., :3] * al).astype(np.uint8)
        elif k == 'vortex' and 'u10hpa' in fld:
            A = layer(fld['u10hpa'][0]); v = np.clip((A + 20) / 80, 0, 1)
            col = np.stack([255 * v, 120 + 60 * (1 - abs(v - .5) * 2), 255 * (1 - v)], -1); img = np.where(ok[..., None], img * 0.45 + col * 0.55, img).astype(np.uint8)
        bgra = cv2.cvtColor(img, cv2.COLOR_RGB2BGRA)
        SF = cairo.ImageSurface.create_for_data(memoryview(bgra.reshape(-1)), cairo.FORMAT_ARGB32, FW, FH, FW * 4); c = cairo.Context(SF)
        c.set_line_join(cairo.LINE_JOIN_ROUND); c.set_line_cap(cairo.LINE_CAP_ROUND)
        def poly(pts_lonlat, col, w):
            if not len(pts_lonlat): return
            a_ = np.asarray(pts_lonlat, np.float64); X, Y, vis = C.fwd(a_[:, 0], a_[:, 1]); started = False
            for x_, y_, v_ in zip(X, Y, vis):
                if not v_ or not (-200 < x_ < FW + 200 and -200 < y_ < FH + 200): started = False; continue
                (c.line_to if started else c.move_to)(x_, y_); started = True
            c.set_source_rgba(*col); c.set_line_width(w); c.stroke()
        # coastlines everywhere; Uzbekistan's and its neighbours' borders (the Osmon unified lines) — no others
        for l in CO: poly(l, (0.36, 0.48, 0.60, 0.55), 1.0)
        for key_, col, w in (('nb', (0.52, 0.57, 0.62, 0.8), 1.1), ('adm1', (1, 1, 1, 0.65), 0.9), ('state', (*GOLD, 1.0), 2.6 if C.R > 1600 else 1.8)):
            for l in LN[key_]: poly([(l[i] / 1000, l[i + 1] / 1000) for i in range(0, len(l), 2)], col, w)
        # isobars every 4 hPa (the model's pressure at this hour) on the globe and pressure scenes
        if k in ('msl', 'globe'):
            import contourpy
            M = field_at('msl', h); sub = M[int(10 / .5):int(88 / .5)]   # 80°N … 10°N (rows), all longitudes
            gen = contourpy.contour_generator(z=sub, name='serial')
            for lev in range(960, 1064, 4):
                for seg in gen.lines(lev):
                    if len(seg) < 6: continue
                    lo_ = seg[:, 0] * 0.5; la_ = 80 - seg[:, 1] * 0.5 + 0   # col → lon, row → lat
                    poly(np.stack([lo_, 90 - (seg[:, 1] * 0.5 + 10)], 1), (0.20, 0.27, 0.36, 0.55 if lev % 8 == 0 else 0.35), 1.4 if lev % 8 == 0 else 0.9)
            # H / L at their tracked positions (interpolated between steps), with the 24-h movement arrow
            for tr in F['systems'][:14]:
                pts = tr['pts']; ss = [p['step'] for p in pts]
                if not (ss[0] <= hstep <= ss[-1]): continue
                j = max(i for i, x in enumerate(ss) if x <= h + 1e-6) if any(x <= h for x in ss) else 0; j2 = min(j + 1, len(pts) - 1)
                f = 0 if j2 == j else min(1, max(0, (h - ss[j]) / max(1, ss[j2] - ss[j])))
                la = pts[j]['lat'] * (1 - f) + pts[j2]['lat'] * f; lo = pts[j]['lon'] * (1 - f) + pts[j2]['lon'] * f; pp = pts[j]['p'] * (1 - f) + pts[j2]['p'] * f
                X, Y, vis = C.fwd([lo], [la])
                if not vis[0] or not (40 < X[0] < FW - 40 and 120 < Y[0] < FH - 60): continue
                colr = (0.10, 0.36, 0.80) if tr['kind'] == 'H' else (0.84, 0.16, 0.16)
                c.select_font_face('Inter', cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_BOLD); c.set_font_size(46)
                e = c.text_extents(tr['kind']); c.move_to(X[0] - e[4] / 2, Y[0] + 16); c.text_path(tr['kind']); c.set_source_rgba(1, 1, 1, .9); c.set_line_width(6); c.stroke_preserve(); c.set_source_rgb(*colr); c.fill()
                c.set_font_size(20); lab = f"{round(pp)}"; e = c.text_extents(lab); c.move_to(X[0] - e[4] / 2, Y[0] + 42); c.text_path(lab); c.set_source_rgba(1, 1, 1, .9); c.set_line_width(4); c.stroke_preserve(); c.set_source_rgb(*INK); c.fill()
                fut = [p for p in pts if p['step'] >= h + 18]
                if fut and k == 'msl':
                    X2, Y2, v2 = C.fwd([fut[0]['lon']], [fut[0]['lat']])
                    if v2[0] and math.hypot(X2[0] - X[0], Y2[0] - Y[0]) > 25:
                        ang = math.atan2(Y2[0] - Y[0], X2[0] - X[0]); x1, y1 = X[0] + 34 * math.cos(ang), Y[0] + 34 * math.sin(ang); x2, y2 = X2[0], Y2[0]
                        c.move_to(x1, y1); c.line_to(x2, y2); c.set_source_rgba(*colr, .85); c.set_line_width(3); c.stroke()
                        for da in (2.6, -2.6): c.move_to(x2, y2); c.line_to(x2 + 14 * math.cos(ang + da), y2 + 14 * math.sin(ang + da))
                        c.stroke()
        # wind particles: moved by the model wind (850 hPa, or 250 hPa for the jet), coloured by the 850 hPa temperature
        if k in ('t850', 'jet', 'globe'):
            pk = k; Pp = P[pk]; uu = field_at('u250' if k == 'jet' else 'u850', h); vv = field_at('v250' if k == 'jet' else 'v850', h)
            dt_s = 168 * 3600 / max(1.0, (s['secs'] - TR)) / FPS * (0.35 if k == 'jet' else 0.6)   # model seconds per frame (scaled for a readable motion)
            u = sample(uu, Pp[:, 0], Pp[:, 1]); v = sample(vv, Pp[:, 0], Pp[:, 1])
            nlon = Pp[:, 0] + u * dt_s / (111e3 * np.maximum(np.cos(np.radians(Pp[:, 1])), 0.2)); nlat = Pp[:, 1] + v * dt_s / 111e3
            X0, Y0, v0 = C.fwd(Pp[:, 0], Pp[:, 1]); X1, Y1, v1 = C.fwd(nlon, nlat)
            tt8 = sample(field_at('t850', h), nlon, nlat) if k != 'jet' else np.hypot(u, v)
            if pk not in TRAIL or TRAIL[pk][0] != (si,): TRAIL[pk] = ((si,), np.zeros((FH, FW, 4), np.float32))
            tr_ = TRAIL[pk][1]; tr_ *= 0.86
            TS = cairo.ImageSurface(cairo.FORMAT_ARGB32, FW, FH); tc = cairo.Context(TS); tc.set_line_width(1.6 if k != 'globe' else 1.1); tc.set_line_cap(cairo.LINE_CAP_ROUND)
            for i in np.where(v0 & v1)[0][:6000]:
                if k == 'jet': cc_ = (1, 1, 1, 0.85)
                else:
                    x = tt8[i]; cc_ = (0.48, 0.25, 0.86, .9) if x < -12 else (0.15, 0.45, 0.95, .9) if x < -2 else (0.98, 0.55, 0.12, .9) if x > 4 else (0.95, 0.95, 0.95, .8)
                tc.set_source_rgba(*cc_); tc.move_to(X0[i], Y0[i]); tc.line_to(X1[i], Y1[i]); tc.stroke()
            TS.flush(); a4 = np.ndarray((FH, FW, 4), np.uint8, TS.get_data()).astype(np.float32) / 255.0
            tr_[:] = np.maximum(tr_, a4)
            Pp[:, 0], Pp[:, 1] = nlon, nlat; Pp[:, 2] += 1
            dead = (Pp[:, 2] > 90) | (np.abs(Pp[:, 1]) > 85) | ~v1
            Pp[dead] = seed(int(dead.sum()), (20, 120, 15, 72) if k != 'globe' else (-20, 140, 0, 80))
            SF.flush(); al = tr_[..., 3:4]
            bgra[..., :3] = np.clip(bgra[..., :3].astype(np.float32) * (1 - al) + tr_[..., :3] * 255, 0, 255).astype(np.uint8)   # premultiplied BGRA trails over the frame
            SF.mark_dirty()
        # 0 °C isotherm and the cities (Uzbekistan)
        if k == 'uz':
            import contourpy
            M = field_at('t2', h); sub = M[int((90 - 50) / .5):int((90 - 33) / .5), int(50 / .5):int(80 / .5)]
            for seg in contourpy.contour_generator(z=sub, name='serial').lines(0.0):
                if len(seg) > 4: poly(np.stack([50 + seg[:, 0] * .5, 50 - seg[:, 1] * .5], 1), (0.10, 0.10, 0.10, 0.75), 2.0)
            for nm, lo, la in CENTRES:
                X, Y, vis = C.fwd([lo], [la])
                if not vis[0]: continue
                c.arc(X[0], Y[0], 6, 0, 6.283); c.set_source_rgb(*YEL); c.fill_preserve(); c.set_source_rgba(*INK, .8); c.set_line_width(1.4); c.stroke()
                if nm == 'Toshkent':
                    c.select_font_face('Inter', cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_BOLD); c.set_font_size(30); c.move_to(X[0] + 12, Y[0] - 8); c.text_path(nm)
                    c.set_source_rgba(.08, .12, .18, .6); c.set_line_width(5); c.stroke_preserve(); c.set_source_rgb(1, 1, 1); c.fill()
                    tv = sample(M, np.array([lo]), np.array([la]))[0]; lab = ('−' if tv < -0.5 else '+' if tv > 0.5 else '') + f"{abs(round(tv))}°"
                    c.set_font_size(40); c.move_to(X[0] + 12, Y[0] + 34); c.text_path(lab); c.set_source_rgba(1, 1, 1, .9); c.set_line_width(6); c.stroke_preserve(); c.set_source_rgb(*(BLUE if tv < -0.5 else WARM if tv > 0.5 else GREY)); c.fill()
        # ---- the overlays: the top bar, the scene title, the model step, legends, the charts ----
        def font(sz, b=True): c.select_font_face('Inter', cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_BOLD if b else cairo.FONT_WEIGHT_NORMAL); c.set_font_size(sz)
        def text(s_, x, y, sz, col, b=True, al='l', a=1.0):
            font(sz, b); e = c.text_extents(s_); xx = x if al == 'l' else x - e[4] if al == 'r' else x - e[4] / 2; c.move_to(xx, y); c.set_source_rgba(*col, a); c.show_text(s_); return e[4]
        def rr(x, y, w, hh, r): c.new_path(); c.arc(x + w - r, y + r, r, -1.571, 0); c.arc(x + w - r, y + hh - r, r, 0, 1.571); c.arc(x + r, y + hh - r, r, 1.571, 3.142); c.arc(x + r, y + r, r, 3.142, 4.712); c.close_path()
        c.rectangle(0, 0, FW, 80); c.set_source_rgba(1, 1, 1, .95); c.fill(); c.rectangle(0, 77, FW, 3); c.set_source_rgb(*GOLD); c.fill()
        x = 34 + text(T['brand'], 34, 52, 30, INK) + 16; c.rectangle(x, 24, 2, 32); c.set_source_rgba(*INK, .2); c.fill(); x += 18
        x += text(T['show'], x, 52, 26, BLUE, False) + 22
        text(SCR['period_' + lang], FW - 34, 52, 24, INK, False, 'r')
        A_ = min(1, max(0, (ts - 0.5) / 0.6)) * min(1, max(0, (s['secs'] - ts) / 0.5))
        if A_ > 0 and k not in ('models', 'end'):
            c.push_group(); rr(34, 104, 620, 86, 16); c.set_source_rgba(1, 1, 1, .94); c.fill(); rr(34, 104, 8, 86, 4); c.set_source_rgb(*GOLD); c.fill()
            text(s['title_' + lang], 62, 142, 30, INK)
            vt = run + dt.timedelta(hours=hstep) + TZ
            text(f"{T['step']}: {WD[lang][vt.weekday()]}, {vt.day} {MON[lang][vt.month - 1]} {vt:%H:%M}", 62, 176, 20, GREY, False)
            c.pop_group_to_source(); c.paint_with_alpha(A_)
            # source line + the legend
            src = f"{T['model']}: ECMWF IFS · {T['run']} {run:%d.%m %H:%M} UTC" + (' · GFS 10 gPa' if k == 'vortex' else '')
            text(src, 34, FH - 24, 18, INK, False, a=.85); text(T['smooth'], FW - 34, FH - 24, 16, GREY, False, 'r', .9)
            if k in ('t850', 'uz'):
                lx, ly = FW - 34 - 560, (FH - 92 if k == 't850' else 150); text(T['legend_t850' if k == 't850' else 'legend_t'], lx, ly - 10, 18, INK)   # Uzbekistan: the legend at the top (the 7-day strip is at the bottom)
                for i, v in enumerate(range(-30, 32, 2)):
                    c.rectangle(lx + i * 18, ly, 18, 16); cc_ = LT[int((v + 1 - tlo) / (thi - tlo) * 255)]; c.set_source_rgb(*(cc_ / 255)); c.fill()
                    if v % 10 == 0: text(f"{v}", lx + i * 18 + 9, ly + 36, 15, INK, False, 'c')
            elif k == 'jet':
                lx, ly = FW - 34 - 420, FH - 92; text(T['legend_jet'], lx, ly - 10, 18, INK)
                for i, v in enumerate(range(30, 82, 4)):
                    cc_ = LJ[int(v / 80 * 255)]; c.rectangle(lx + i * 30, ly, 30, 16); c.set_source_rgb(*(cc_[:3] / 255)); c.fill()
                    if v % 10 == 0: text(f"{v}", lx + i * 30 + 15, ly + 36, 15, INK, False, 'c')
            elif k in ('msl', 'globe'):
                text(T['legend_msl'], FW - 34, FH - 64, 18, INK, True, 'r')
                text(T['lo'], FW - 34, FH - 92, 16, GREY, False, 'r'); text('L', FW - 34 - 150, FH - 92, 22, (0.84, 0.16, 0.16), True, 'r')   # one row each: no overlap
                text(T['hi'], FW - 34 - 190, FH - 92, 16, GREY, False, 'r'); text('H', FW - 34 - 340, FH - 92, 22, (0.10, 0.36, 0.80), True, 'r')
        if k == 'vortex' and A_ > 0 and 'vortex' in F:
            u60 = F['vortex']['u60_10hpa']; x0, y0, w, hh = FW - 34 - 700, FH - 420, 700, 300
            c.push_group(); rr(x0, y0, w, hh, 16); c.set_source_rgba(1, 1, 1, .95); c.fill(); text(T['vortex'], x0 + 24, y0 + 38, 18, INK)
            lo_, hi_ = min(min(u60), -5), max(u60) + 5; X = lambda i: x0 + 40 + (w - 70) * i / (len(u60) - 1); Y = lambda v: y0 + hh - 30 - (hh - 80) * (v - lo_) / (hi_ - lo_)
            c.move_to(X(0), Y(0)); c.line_to(X(len(u60) - 1), Y(0)); c.set_source_rgba(*GREY, .6); c.set_line_width(1); c.stroke()
            for i, v in enumerate(u60): (c.line_to if i else c.move_to)(X(i), Y(v))
            c.set_source_rgb(*BLUE); c.set_line_width(3); c.stroke(); c.pop_group_to_source(); c.paint_with_alpha(A_)
        if k == 'uz' and A_ > 0:   # the 7-day strip for Tashkent: the ensemble median day / night
            E = (F.get('ens') or {}).get('centres', {}).get('Toshkent', {}); days = SCR['days']; cw = (FW - 68 - 6 * 12) / 7; y0 = FH - 230
            c.push_group()
            for i, dd in enumerate(days):
                x0 = 34 + i * (cw + 12); rr(x0, y0, cw, 150, 14); c.set_source_rgba(1, 1, 1, .95); c.fill()
                dte = dt.date.fromisoformat(dd); text(WD[lang][dte.weekday()], x0 + cw / 2, y0 + 34, 20, INK, True, 'c'); text(f"{dte.day} {MON[lang][dte.month - 1]}", x0 + cw / 2, y0 + 58, 16, GREY, False, 'c')
                if dd in E:
                    hi, lo = E[dd]['hi'][1], E[dd]['lo'][1]; sgn = lambda v: ('−' if v < -0.5 else '+' if v > 0.5 else '') + f"{abs(round(v))}°"
                    text(sgn(hi), x0 + cw / 2 - 30, y0 + 108, 36, BLUE if hi < -0.5 else WARM if hi > 0.5 else GREY, True, 'c'); text(sgn(lo), x0 + cw / 2 + 42, y0 + 108, 24, GREY, False, 'c')
                    text(f"☂ {E[dd]['pc']}%", x0 + cw / 2, y0 + 138, 16, GREY, False, 'c')
            c.pop_group_to_source(); c.paint_with_alpha(A_)
        if k == 'models' and A_ > 0 or (k == 'models'):
            a2 = min(1, max(0, (ts - TR * .5) / .6))
            if a2 > 0:
                c.push_group(); x0, y0, w, hh = 120, 150, FW - 240, FH - 270; rr(x0, y0, w, hh, 20); c.set_source_rgba(1, 1, 1, .97); c.fill()
                text(T['tk'], x0 + 40, y0 + 54, 28, INK)
                cen = F['centres'].get('Toshkent', {}); E = (F.get('ens') or {}).get('centres', {}).get('Toshkent', {}); days = SCR['days']
                vals = [E[dd]['hi'][j] for dd in days if dd in E for j in (0, 2)] + [cen[m][dd]['hi'] for m in ('IFS', 'AIFS', 'GFS', 'IFS_prev') if m in cen for dd in days if dd in cen[m]]
                lo_, hi_ = math.floor(min(vals) - 2), math.ceil(max(vals) + 2); px0, px1, py0, py1 = x0 + 90, x0 + w - 260, y0 + 90, y0 + hh - 70
                X = lambda i: px0 + (px1 - px0) * i / max(1, len(days) - 1); Y = lambda v: py1 - (py1 - py0) * (v - lo_) / (hi_ - lo_)
                for v in range(int(lo_), int(hi_) + 1, 2):
                    c.move_to(px0, Y(v)); c.line_to(px1, Y(v)); c.set_source_rgba(*GREY, .25 if v else .7); c.set_line_width(1); c.stroke(); text(f"{v}°", px0 - 14, Y(v) + 6, 16, GREY, False, 'r')
                for i, dd in enumerate(days):
                    dte = dt.date.fromisoformat(dd); text(f"{WD[lang][dte.weekday()][:3]} {dte.day}", X(i), py1 + 30, 16, INK, False, 'c')
                ii = [i for i, dd in enumerate(days) if dd in E]
                if ii:
                    c.move_to(X(ii[0]), Y(E[days[ii[0]]]['hi'][2]))
                    for i in ii: c.line_to(X(i), Y(E[days[i]]['hi'][2]))
                    for i in ii[::-1]: c.line_to(X(i), Y(E[days[i]]['hi'][0]))
                    c.close_path(); c.set_source_rgba(0.0, 0.46, 0.79, 0.18); c.fill()
                    for i in ii: (c.line_to if i != ii[0] else c.move_to)(X(i), Y(E[days[i]]['hi'][1]))
                    c.set_source_rgb(*BLUE); c.set_line_width(4); c.stroke()
                LINES = [('IFS', (0.85, 0.47, 0.10), 'ECMWF IFS'), ('AIFS', (0.55, 0.25, 0.80), 'ECMWF AIFS'), ('GFS', (0.15, 0.60, 0.35), 'NOAA GFS'), ('IFS_prev', (0.45, 0.45, 0.45), T['prev'])]
                ly = py0
                for m, colr, nm in LINES:
                    if m not in cen: continue
                    jj = [i for i, dd in enumerate(days) if dd in cen[m]]
                    if m == 'IFS_prev': c.set_dash([8, 6])
                    for n_, i in enumerate(jj): (c.line_to if n_ else c.move_to)(X(i), Y(cen[m][days[i]]['hi']))
                    c.set_source_rgb(*colr); c.set_line_width(2.6); c.stroke(); c.set_dash([])
                    c.move_to(px1 + 30, ly + 8); c.line_to(px1 + 64, ly + 8); c.set_source_rgb(*colr); c.set_line_width(3); c.stroke(); text(nm, px1 + 74, ly + 14, 17, INK, False); ly += 34
                if ii: c.rectangle(px1 + 30, ly, 34, 16); c.set_source_rgba(0.0, 0.46, 0.79, 0.25); c.fill(); text(T['ens'], px1 + 74, ly + 14, 17, INK, False); ly += 34; c.move_to(px1 + 30, ly + 8); c.line_to(px1 + 64, ly + 8); c.set_source_rgb(*BLUE); c.set_line_width(4); c.stroke(); text(T['median'], px1 + 74, ly + 14, 17, INK, False)
                text(f"ECMWF IFS / AIFS {run:%d.%m %H} UTC · GFS {F['runs'].get('GFS', '')[5:16].replace('T', ' ')} UTC · ENS {F.get('ens', {}).get('members', 0)}", x0 + 40, y0 + hh - 24, 16, GREY, False)
                c.pop_group_to_source(); c.paint_with_alpha(a2)
        if k == 'end':
            a2 = min(1, max(0, (ts - TR * .5) / .6))
            c.push_group(); x0, y0, w, hh = 260, 230, FW - 520, 520; rr(x0, y0, w, hh, 22); c.set_source_rgba(1, 1, 1, .97); c.fill(); rr(x0, y0, 10, hh, 5); c.set_source_rgb(*GOLD); c.fill()
            text(s['title_' + lang], x0 + 50, y0 + 80, 40, INK)
            # the verdicts: the sentences of the scene on screen too (the same data)
            words = s[lang].split(' '); line = ''; yy = y0 + 150
            for wd_ in words:
                font(30, False)
                if c.text_extents(line + ' ' + wd_)[4] > w - 100: text(line, x0 + 50, yy, 30, INK, False); yy += 46; line = wd_
                else: line = (line + ' ' + wd_).strip()
            text(line, x0 + 50, yy, 30, INK, False)
            text(T['note'], x0 + 50, y0 + hh - 40, 17, GREY, False)
            c.pop_group_to_source(); c.paint_with_alpha(a2)
        SF.flush(); del c, SF
        frame = cv2.cvtColor(bgra, cv2.COLOR_BGRA2RGB)
        if peek: cv2.imwrite(str(out.parent / f"{out.stem}_{t:05.1f}.jpg"), frame[..., ::-1], [cv2.IMWRITE_JPEG_QUALITY, 88]); continue
        ff.stdin.write(frame.tobytes())
        if fi in STILL: cv2.imwrite(str(out.parent / f"{out.stem}_{STILL[fi]}.png"), frame[..., ::-1])
        if fi % 300 == 0: print('frame', fi, '/', n, flush=True)
    if peek: return
    ff.stdin.close(); ff.wait()
    # the voice: each scene's narration starts 0.8 s (after the camera starts) into its scene
    inputs, filt = [], []
    for i, s in enumerate([s for s in sc if s['mp3']]):
        inputs += ['-i', s['mp3']]; filt.append(f"[{i + 1}:a]adelay={int((s['t0'] + 0.8) * 1000)}|{int((s['t0'] + 0.8) * 1000)}[a{i}]")
    na = len(filt); v = str(out.with_suffix('.v.mp4'))
    if na:
        mix = ';'.join(filt) + ';' + ''.join(f'[a{i}]' for i in range(na)) + f'amix=inputs={na}:normalize=0,loudnorm=I=-16:TP=-1.5,aresample=48000[a]'
        cmd = ['ffmpeg', '-y', '-loglevel', 'error', '-i', v] + inputs + ['-filter_complex', mix, '-map', '0:v', '-map', '[a]', '-c:v', 'copy', '-c:a', 'aac', '-b:a', '160k', '-movflags', '+faststart', str(out)]
    else: cmd = ['ffmpeg', '-y', '-loglevel', 'error', '-i', v, '-c:v', 'copy', '-movflags', '+faststart', str(out)]
    subprocess.run(cmd, check=True)
    out.with_suffix('.v.mp4').unlink()
    print('film', out, round(total, 1), 's')


if __name__ == '__main__':
    main()
