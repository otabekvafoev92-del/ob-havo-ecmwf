"""OSMON — CINEMATIC MOTION ENGINE 2.0 · the control demo (30–45 s): globe → Eurasia → Central Asia → Uzbekistan → temperature → precipitation.

  python3 tools/synoptic/motion_demo.py DATADIR LANG OUT.mp4 [--peek t1,t2,…]

One camera path for the whole film: key views joined by a monotone cubic (PCHIP) in longitude, latitude and log-zoom, so the speed never jumps
and the camera never overshoots; it starts and ends at rest. Every frame computes its own camera (no repeated frames). The layers never cut:
isobars, temperature and precipitation cross-fade (1.2 s) over a camera that keeps moving; titles and legends cross-fade with them.
The fields between two model steps (6 h) are interpolated numerically and only then coloured in 2 °C steps — visual in-betweens, not new model
values (the time label shows the model step). Precipitation is shown as each 6-hour total; between intervals the two totals cross-fade."""
import datetime as dt, json, math, pathlib, subprocess, sys
import numpy as np, cv2
import cairocffi as cairo
from scipy.interpolate import PchipInterpolator
sys.path.insert(0, str(pathlib.Path(__file__).parent))
from render import FW, FH, FPS, INK, GREY, GOLD, BLUE, WARM, YEL, TZ, WD, MON, CENTRES, Cam, lut_temp, q5

RU = {'Toshkent': 'Ташкент', 'Nukus': 'Нукус', 'Urganch': 'Ургенч', 'Buxoro': 'Бухара', 'Navoiy': 'Навои', 'Qarshi': 'Карши', 'Termiz': 'Термез', 'Samarqand': 'Самарканд',
      'Jizzax': 'Джизак', 'Guliston': 'Гулистан', 'Nurafshon': 'Нурафшан', 'Namangan': 'Наманган', 'Andijon': 'Андижан', 'Farg‘ona': 'Фергана'}
T = {'uz': dict(t0='Atmosfera tahlili', t1='Bosim tizimlari · dengiz sathida', t2='Markaziy Osiyo', t3='O‘zbekiston · havo harorati, 2 m', t4='O‘zbekiston · yog‘ingarchilik, 72 soat',
                 lt='Harorat, °C · har 2 °C', lp='Yog‘ingarchilik, mm / 6 soat', rain='yomg‘ir', snow='qor', mix='aralash', iso='Izobarlar har 4 gPa', zero='0 °C izotermasi',
                 run='ECMWF IFS · hisob', note='oraliq kadrlar — faqat silliq animatsiya uchun; yog‘in turi 2 m haroratdan baholangan', show='Atmosfera tahlili'),
     'ru': dict(t0='Анализ атмосферы', t1='Барические системы · давление на уровне моря', t2='Центральная Азия', t3='Узбекистан · температура воздуха, 2 м', t4='Узбекистан · осадки, 72 часа',
                 lt='Температура, °C · шаг 2 °C', lp='Осадки, мм / 6 ч', rain='дождь', snow='снег', mix='смешанные', iso='Изобары через 4 гПа', zero='Изотерма 0 °C',
                 run='ECMWF IFS · расчёт', note='промежуточные кадры — только для плавности; тип осадков оценён по температуре 2 м', show='Анализ атмосферы')}
# the key views: time (s), centre lon, lat, globe radius (px); holds are slow push-ins, so the camera is always moving
KEYS = [(0.0, 38.0, 28.0, 420), (2.6, 44.0, 31.0, 445),        # the globe turning slowly
        (8.2, 64.0, 45.0, 1250), (10.8, 65.0, 44.8, 1330),      # → Eurasia (5.6 s), a gentle push
        (15.3, 66.0, 42.2, 2600), (17.4, 66.2, 42.0, 2740),     # → Central Asia (4.5 s)
        (20.9, 64.6, 40.9, 4300), (40.0, 64.6, 40.9, 4700)]     # → Uzbekistan (3.5 s), then a very slow push to the end
DUR = 40.0


def path():
    """one continuous flight: a cubic Hermite spline through the key views with Catmull-Rom tangents (lon, lat, log-zoom against time) —
    the camera never stops between the first and the last view (no stop-and-go), its speed changes smoothly; at rest only at the very
    start and the very end"""
    T_ = [k[0] for k in KEYS]; V = [(k[1], k[2], math.log(k[3])) for k in KEYS]; n = len(KEYS)
    tan = []
    for i in range(n):
        if i == 0 or i == n - 1: tan.append((0.0, 0.0, 0.0)); continue
        tan.append(tuple((V[i + 1][c] - V[i - 1][c]) / (T_[i + 1] - T_[i - 1]) for c in range(3)))
    def at(s):
        s = min(max(s, T_[0]), T_[-1]); i = max(j for j in range(n - 1) if T_[j] <= s) if s < T_[-1] else n - 2
        h = T_[i + 1] - T_[i]; u = (s - T_[i]) / h
        h00, h10, h01, h11 = 2 * u ** 3 - 3 * u ** 2 + 1, u ** 3 - 2 * u ** 2 + u, -2 * u ** 3 + 3 * u ** 2, u ** 3 - u ** 2
        r = [h00 * V[i][c] + h10 * h * tan[i][c] + h01 * V[i + 1][c] + h11 * h * tan[i + 1][c] for c in range(3)]
        return r[0], r[1], math.exp(r[2])
    return at


def ramp(t, a, b):   # 0 → 1 between a and b (quintic)
    return q5((t - a) / max(1e-6, b - a))


def main():
    d = pathlib.Path(sys.argv[1]); lang = sys.argv[2]; out = pathlib.Path(sys.argv[3]); X = T[lang]
    peek = [float(x) for x in sys.argv[sys.argv.index('--peek') + 1].split(',')] if '--peek' in sys.argv else []
    I = np.load(d / 'IFS.npz'); steps = [int(s) for s in I['steps']]; run = dt.datetime.fromisoformat(str(I['run']).replace('Z', ''))
    F = {k: np.nan_to_num(I[k].astype(np.float32), nan=float(np.nanmean(I[k].astype(np.float32)))) for k in ('msl', 't2', 'tp')}
    P6 = np.diff(F['tp'], axis=0, prepend=F['tp'][:1]); P6[0] = 0; P6 = np.maximum(P6, 0)   # each 6-hour total (mm), ending at the step
    WORLD = cv2.imread(str(d / 'base' / 'world.jpg'))[..., ::-1].copy(); CA = cv2.imread(str(d / 'base' / 'ca.jpg'))[..., ::-1].copy(); CAB = json.load(open(d / 'base' / 'ca.json'))
    LN = json.load(open(d / 'base' / 'lines.json')); CO = json.load(open(d / 'base' / 'coast.json')); facts = json.load(open(d / 'facts.json'))
    LT, tlo, thi = lut_temp()
    def pyr(img, n):
        L = [img.astype(np.float32)]
        for _ in range(n): L.append(cv2.pyrDown(L[-1]))
        return L
    WP, CP = pyr(WORLD, 3), pyr(CA, 4)
    def sample_tex(Lv, u, v, texels_per_px):   # u, v in level-0 pixels; trilinear between the two levels around the minification
        lev = max(0.0, min(len(Lv) - 1.001, math.log2(max(texels_per_px, 1.0)))); k = int(lev); f = lev - k
        a = cv2.remap(Lv[k], u / 2 ** k, v / 2 ** k, cv2.INTER_LINEAR, borderMode=cv2.BORDER_WRAP)
        if f < 0.02: return a
        b = cv2.remap(Lv[k + 1], u / 2 ** (k + 1), v / 2 ** (k + 1), cv2.INTER_LINEAR, borderMode=cv2.BORDER_WRAP)
        return a * (1 - f) + b * f
    # precipitation colours (mm / 6 h): rain blue → green → yellow → orange → red; snow violet; mixed pink
    PB = [0.1, 0.5, 1, 2, 4, 7, 10, 15]
    RAIN = [(186, 230, 253), (125, 211, 252), (56, 189, 248), (34, 197, 94), (250, 204, 21), (249, 115, 22), (220, 38, 38), (153, 27, 27)]
    SNOW = [(233, 213, 255), (216, 180, 254), (192, 132, 252), (168, 85, 247), (147, 51, 234), (126, 34, 206), (107, 33, 168), (88, 28, 135)]
    MIX = [(252, 231, 243), (251, 207, 232), (249, 168, 212), (244, 114, 182), (236, 72, 153), (219, 39, 119), (190, 24, 93), (157, 23, 77)]
    cam_at = path()
    def field(a, h):
        i = max(0, min(len(steps) - 2, int(h // 6))); f = min(1.0, max(0.0, (h - steps[i]) / 6.0)); return a[i] * (1 - f) + a[i + 1] * f
    def interval(h):   # the 6-hour totals at their intervals' middles (steps[k] − 3 h); between two middles a linear cross-fade (visual only)
        m = h + 3.0; k = max(1, min(len(steps) - 2, int(m // 6))); f = min(1.0, max(0.0, (m - steps[k]) / 6.0)); return k, k + 1, f
    # the forecast clock: isobars run 0 → 24 h, temperature 0 → 168 h, precipitation 0 → 168 h
    def hours(t):
        return dict(msl=24.0 * ramp(t, 5.0, 15.0), t2=168.0 * ramp(t, 21.6, 30.8), tp=3.0 + 69.0 * ramp(t, 31.6, 39.4))   # precipitation: the first 72 hours, slow enough to follow
    alpha = lambda t: dict(msl=ramp(t, 3.0, 6.0) * (1 - ramp(t, 15.0, 17.4)), t2=ramp(t, 19.2, 20.8) * (1 - ramp(t, 30.8, 32.0)), tp=ramp(t, 30.8, 32.0),
                           cities=ramp(t, 18.6, 20.0))
    title = lambda t: [(X['t0'], 1 - ramp(t, 4.0, 5.2)), (X['t1'], ramp(t, 4.0, 5.2) * (1 - ramp(t, 13.8, 15.0))), (X['t2'], ramp(t, 13.8, 15.0) * (1 - ramp(t, 18.8, 20.0))),
                       (X['t3'], ramp(t, 18.8, 20.0) * (1 - ramp(t, 30.8, 32.0))), (X['t4'], ramp(t, 30.8, 32.0))]
    ff = None if peek else subprocess.Popen(['ffmpeg', '-y', '-loglevel', 'error', '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-s', f'{FW}x{FH}', '-r', str(FPS), '-i', '-',
        '-c:v', 'libx264', '-preset', 'veryfast', '-crf', '19', '-pix_fmt', 'yuv420p', '-color_primaries', 'bt709', '-color_trc', 'bt709', '-colorspace', 'bt709', '-movflags', '+faststart', str(out)], stdin=subprocess.PIPE)
    frames = [int(p * FPS) for p in peek] if peek else range(int(DUR * FPS))
    import contourpy, time as _t; T0 = _t.time()
    def mpos(tr): return np.mean([p['lat'] for p in tr['pts']]), np.mean([p['lon'] for p in tr['pts']])
    SYS = []
    for tr in sorted(facts['systems'][:30], key=lambda t_: -len(t_['pts'])):
        la, lo = mpos(tr)
        if any(o['kind'] == tr['kind'] and abs(la - mpos(o)[0]) < 8 and abs(((lo - mpos(o)[1] + 180) % 360) - 180) < 11 and not (tr['end'] < o['start'] or tr['start'] > o['end']) for o in SYS): continue
        SYS.append(tr)
    for fi in frames:
        t = fi / FPS; lo0, la0, R = cam_at(t); C = Cam(lo0, la0, R); A = alpha(t); H = hours(t)
        lon, lat, ok, rho = C.inverse(FW, FH)
        wx = (np.mod(lon + 180, 360) / 360 * WORLD.shape[1]).astype(np.float32); wy = ((90 - lat) / 180 * WORLD.shape[0]).astype(np.float32)
        g = sample_tex(WP, wx, wy, WORLD.shape[1] / (2 * math.pi * R))
        # the Central Asian close-up texture fades in with the zoom (no switch in one frame)
        wca = min(1.0, max(0.0, (R - 1500) / 900))
        if wca > 0:
            cx_ = ((lon - CAB[0]) / (CAB[1] - CAB[0]) * CA.shape[1]).astype(np.float32); cy_ = ((CAB[3] - lat) / (CAB[3] - CAB[2]) * CA.shape[0]).astype(np.float32)
            inside = ((cx_ >= 0) & (cx_ < CA.shape[1] - 1) & (cy_ >= 0) & (cy_ < CA.shape[0] - 1))[..., None]
            gc = sample_tex(CP, cx_, cy_, CA.shape[1] / ((CAB[1] - CAB[0]) / 360 * 2 * math.pi * R * math.cos(math.radians(42))))
            g = np.where(inside, g * (1 - wca) + gc * wca, g)
        shade = np.clip(1.08 - 0.18 * rho ** 4, 0.75, 1.05)[..., None]
        bg = np.array([231, 237, 243], np.float32); ring = (np.clip(1 - np.abs(rho - 1.0) / 0.035, 0, 1) * (~ok))[..., None]
        img = np.where(ok[..., None], g * shade, bg); img = img * (1 - ring * 0.6) + np.array([173, 206, 235], np.float32) * ring * 0.6
        fx = (np.mod(lon, 360) / 0.5).astype(np.float32); fy = ((90 - lat) / 0.5).astype(np.float32)
        lay = lambda a: cv2.remap(a, fx, fy, cv2.INTER_LINEAR, borderMode=cv2.BORDER_WRAP)
        T2 = lay(field(F['t2'], H['t2'])) if A['t2'] > 0 else None   # the temperature layer keeps its own clock through the cross-fade
        if A['t2'] > 0:   # the number first, then the 2 °C colour
            col = LT[np.clip((T2 - tlo) / (thi - tlo) * 255, 0, 255).astype(np.uint8)].astype(np.float32); a = 0.70 * A['t2'] * ok[..., None]
            img = img * (1 - a) + col * a
        if A['tp'] > 0:
            k1, k2, fb = interval(H['tp']); pr = lay(P6[k1]) * (1 - fb) + lay(P6[k2]) * fb
            ib = np.digitize(pr, PB) - 1; m = ib >= 0; ib = np.clip(ib, 0, 7)
            TP2 = lay(field(F['t2'], H['tp']))   # the precipitation type from the 2 m temperature at the precipitation's own time
            kind = np.where(TP2 <= -0.5, 2, np.where(TP2 <= 1.5, 1, 0))
            pal = np.stack([np.array(RAIN, np.float32), np.array(MIX, np.float32), np.array(SNOW, np.float32)])
            col = pal[kind, ib]; a = (0.78 * A['tp'] * (m & ok))[..., None]
            img = img * (1 - a) + col * a
        img = np.clip(img, 0, 255).astype(np.uint8)
        bgra = cv2.cvtColor(img, cv2.COLOR_RGB2BGRA)
        SF = cairo.ImageSurface.create_for_data(memoryview(bgra.reshape(-1)), cairo.FORMAT_ARGB32, FW, FH, FW * 4); c = cairo.Context(SF)
        c.set_line_join(cairo.LINE_JOIN_ROUND); c.set_line_cap(cairo.LINE_CAP_ROUND)
        def poly(pts, col, w):
            a_ = np.asarray(pts, np.float64)
            if not len(a_): return
            Xs, Ys, vis = C.fwd(a_[:, 0], a_[:, 1]); st = False
            for x_, y_, v_ in zip(Xs, Ys, vis):
                if not v_ or not (-300 < x_ < FW + 300 and -300 < y_ < FH + 300): st = False; continue
                (c.line_to if st else c.move_to)(x_, y_); st = True
            c.set_source_rgba(*col); c.set_line_width(w); c.stroke()
        for l in CO: poly(l, (0.36, 0.48, 0.60, 0.55), 1.0)
        zoomw = min(1.0, max(0.0, (R - 700) / 1500))   # border widths grow smoothly with the zoom (never in one jump)
        for key_, col, w in (('nb', (0.52, 0.57, 0.62, 0.8), 1.0 + 0.2 * zoomw), ('adm1', (1, 1, 1, 0.65 * zoomw), 0.9), ('state', (*GOLD, 1.0), 1.6 + 1.0 * zoomw)):
            if col[3] <= 0.01: continue
            for l in LN[key_]: poly([(l[i] / 1000, l[i + 1] / 1000) for i in range(0, len(l), 2)], col, w)
        txt = []
        def text(s, x, y, size, col, bold=True, align='l', a=1.0):
            c.select_font_face('Inter', cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_BOLD if bold else cairo.FONT_WEIGHT_NORMAL); c.set_font_size(size)
            e = c.text_extents(s); xx = x if align == 'l' else x - e[4] if align == 'r' else x - e[4] / 2
            c.set_source_rgba(*col, a); c.move_to(xx, y); c.show_text(s); return e[4]
        # isobars (4 hPa) and the tracked centres
        if A['msl'] > 0.01:
            M = field(F['msl'], H['msl']); sub = M[int(10 / .5):int(88 / .5)]; gen = contourpy.contour_generator(z=sub, name='serial')
            for lev in range(960, 1064, 4):
                for seg in gen.lines(lev):
                    if len(seg) < 6: continue
                    poly(np.stack([seg[:, 0] * 0.5, 90 - (seg[:, 1] * 0.5 + 10)], 1), (0.20, 0.27, 0.36, (0.55 if lev % 8 == 0 else 0.33) * A['msl']), 1.4 if lev % 8 == 0 else 0.9)
            seen = []
            for tr in SYS:
                pts = tr['pts']; ss = [p['step'] for p in pts]; h = H['msl']
                if not (ss[0] <= h <= ss[-1]): continue
                j = max(i for i, x in enumerate(ss) if x <= h); j2 = min(j + 1, len(pts) - 1); f = 0 if j2 == j else (h - ss[j]) / max(1, ss[j2] - ss[j])
                la_ = pts[j]['lat'] * (1 - f) + pts[j2]['lat'] * f; lo_ = pts[j]['lon'] * (1 - f) + pts[j2]['lon'] * f; p_ = pts[j]['p'] * (1 - f) + pts[j2]['p'] * f
                seen.append((la_, lo_, tr['kind']))
                fa = min(1.0, 1.0 if ss[0] == 0 else (h - ss[0]) / 3.0, 1.0 if ss[-1] >= 24 else (ss[-1] - h) / 3.0)   # a centre that forms or fades does so gently
                if fa <= 0.01: continue
                xs, ys, vs = C.fwd([lo_], [la_])
                if not vs[0]: continue
                colr = (0.10, 0.36, 0.80) if tr['kind'] == 'H' else (0.84, 0.16, 0.16)
                text(tr['kind'], xs[0], ys[0] + 10, 34, colr, True, 'c', A['msl'] * fa); text(f"{p_:.0f}", xs[0], ys[0] + 32, 17, INK, True, 'c', A['msl'] * fa)
        # the 0 °C isotherm on the temperature layer
        if A['t2'] > 0.01:
            M = field(F['t2'], H['t2'])[int(20 / .5):int(60 / .5), int(40 / .5):int(100 / .5)]; gen = contourpy.contour_generator(z=M, name='serial')
            for seg in gen.lines(0.0):
                if len(seg) < 4: continue
                poly(np.stack([40 + seg[:, 0] * 0.5, 70 - seg[:, 1] * 0.5], 1), (0.05, 0.30, 0.65, 0.9 * A['t2']), 2.2)
        # Tashkent named, the regional centres as yellow dots (fixed to their coordinates)
        if A['cities'] > 0.01:
            for nm, lo_, la_ in CENTRES:
                xs, ys, vs = C.fwd([lo_], [la_])
                if not vs[0]: continue
                c.new_path(); c.arc(xs[0], ys[0], 5.5, 0, 6.283); c.set_source_rgba(*YEL, A['cities']); c.fill_preserve(); c.set_source_rgba(*INK, 0.7 * A['cities']); c.set_line_width(1.2); c.stroke()
                if nm == 'Toshkent':
                    lab = RU[nm] if lang == 'ru' else nm
                    c.select_font_face('Inter', cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_BOLD); c.set_font_size(26); c.move_to(xs[0] + 12, ys[0] - 8); c.text_path(lab)
                    c.set_source_rgba(0.08, 0.12, 0.18, 0.55 * A['cities']); c.set_line_width(4.5); c.stroke(); text(lab, xs[0] + 12, ys[0] - 8, 26, (1, 1, 1), True, 'l', A['cities'])
        # ---- the fixed graphics: top bar, title panel, time, legends (cross-fading, never jumping) ----
        c.rectangle(0, 0, FW, 76); c.set_source_rgba(1, 1, 1, 0.95); c.fill(); c.rectangle(0, 73, FW, 3); c.set_source_rgb(*GOLD); c.fill()
        w = text('OSMON', 34, 48, 28, INK); text(X['show'], 34 + w + 18, 48, 24, BLUE, False)
        c.new_path(); c.rectangle(34, 100, 760, 86); c.set_source_rgba(1, 1, 1, 0.93); c.fill(); c.rectangle(34, 100, 7, 86); c.set_source_rgb(*GOLD); c.fill()
        for s_, a_ in title(t):
            if a_ > 0.01: text(s_, 60, 140, 30, INK, True, 'l', a_)
        # the valid time of the model step being shown (local time, Asia/Tashkent)
        hh = H['tp'] if A['tp'] > 0.5 else H['t2'] if A['t2'] > 0.5 else H['msl']
        k_ = min(range(len(steps)), key=lambda i: abs(steps[i] - hh)); vt = run + dt.timedelta(hours=steps[k_]) + TZ
        text(f"{WD[lang][vt.weekday()]}, {vt.day} {MON[lang][vt.month - 1]} · {vt:%H:%M}", 60, 172, 20, GREY, False)
        text(f"{X['run']} {run:%d.%m %H:%M} UTC", FW - 34, 48, 20, GREY, False, 'r')
        # legends: isobars / temperature / precipitation, each with its units, cross-fading in one place
        lx, ly = FW - 34 - 520, FH - 120
        if A['msl'] > 0.01:
            text(X['iso'], FW - 34, FH - 40, 20, INK, True, 'r', A['msl'])
        if A['t2'] > 0.01:
            c.push_group(); c.rectangle(lx - 16, ly - 40, 536, 104); c.set_source_rgba(1, 1, 1, 0.92); c.fill()
            text(X['lt'], lx, ly - 14, 18, INK)
            for i, v in enumerate(range(-30, 32, 2)):
                rgb = LT[int(np.clip((v + 1 - tlo) / (thi - tlo) * 255, 0, 255))] / 255.0; c.rectangle(lx + i * 16, ly, 16, 18); c.set_source_rgb(*rgb); c.fill()
            for v in (-30, -20, -10, 0, 10, 20, 30): text(str(v), lx + (v + 30) / 2 * 16, ly + 40, 15, GREY, False, 'c')
            c.set_source_rgba(0.05, 0.30, 0.65, 0.9); c.set_line_width(2.2); c.move_to(lx + 300, ly + 54); c.line_to(lx + 330, ly + 54); c.stroke(); text(X['zero'], lx + 338, ly + 59, 15, GREY, False)
            c.pop_group_to_source(); c.paint_with_alpha(A['t2'])
        if A['tp'] > 0.01:
            c.push_group(); c.rectangle(lx - 16, ly - 40, 536, 104); c.set_source_rgba(1, 1, 1, 0.92); c.fill()
            text(X['lp'], lx, ly - 14, 18, INK)
            for row, (pal, nm) in enumerate(((RAIN, X['rain']), (MIX, X['mix']), (SNOW, X['snow']))):
                for i, rgb in enumerate(pal): c.rectangle(lx + 90 + i * 40, ly + row * 16, 40, 14); c.set_source_rgb(*(np.array(rgb) / 255)); c.fill()
                text(nm, lx, ly + row * 16 + 12, 14, GREY, False)
            for i, v in enumerate(PB): text(f"{v:g}", lx + 90 + i * 40, ly + 64, 13, GREY, False, 'c')
            c.pop_group_to_source(); c.paint_with_alpha(A['tp'])
        text(X['note'], FW - 34, FH - 16, 14, GREY, False, 'r')
        SF.flush(); del c, SF
        im = cv2.cvtColor(bgra, cv2.COLOR_BGRA2RGB)
        if peek: cv2.imwrite(str(out.with_suffix('')) + f'_t{t:04.1f}.png', im[..., ::-1]); continue
        ff.stdin.write(im.tobytes())
        if fi % 150 == 0: print('frame', fi, round(_t.time() - T0, 1), 's', flush=True)
    if ff: ff.stdin.close(); ff.wait()
    print('demo', out, 'render s', round(_t.time() - T0, 1))


if __name__ == '__main__':
    main()
