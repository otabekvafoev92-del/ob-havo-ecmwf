"""OSMON · El Niño, La Niña va Sibir antisikloni — the educational film (UZ / RU).
  python3 tools/enso/film.py ENSODIR JANDIR LANG OUT.mp4 [--part i/n | --join PARTDIR | --peek t1,…]
ENSODIR: sst_now.npz, sst_nina.npz (NOAA OISST), weekly.json (NOAA CPC), facts.json, script.json, voice/, base/;
JANDIR: daily.npz (GEFS), jan.json. The scheme of the trade winds is drawn as a scheme and says so; everything else is data."""
import datetime as dt, json, math, pathlib, subprocess, sys
import numpy as np, cv2
import cairocffi as cairo
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / 'synoptic'))
from render import FW, FH, FPS, INK, GREY, GOLD, BLUE, WARM, YEL, Cam, q5
from film import camera, mp3len

CY = FH / 2 + 20; TEAL = (0.05, 0.62, 0.52); VIOL = (0.27, 0.32, 0.86)
V = dict(intro=((200, 8, 390), (206, 6, 410)), walker=((195, 0, 640), (197, 0, 660)), now=((232, -2, 820), (234, -2, 850)), chart=((234, -2, 850), (235, -2, 860)),
         nina=((200, 0, 640), (202, 0, 660)), asia=((64, 38, 950), (65, 38, 980)), sh=((86, 46, 860), (88, 46, 890)), shjan=((88, 46, 890), (89, 46, 900)), end=((89, 46, 900), (89, 46, 905)))
X_ = {'uz': dict(show='El Niño va Sibir antisikloni', sst='Okean yuzasi harorati me’yordan farqi, °C', norm='Odatdagi holat', nino='El Niño', trade='passat shamollari', cloud='bulutlar, kuchli yomg‘ir',
                 warm='iliq suv', scheme='sxema', box='Niño-3.4 hududi', strong='Kuchli El Niño', idx='Niño-3.4 nisbiy indeksi (noyabr)', prob='Kuchli yoki juda kuchli El Niño (yanvar–mart)',
                 src='Manba: NOAA CPC, 10.12.2026', chart='Niño-3.4 · haftalik, °C (NOAA OISST, 1991–2020 me’yori)', fc=['Yanvar–mart: El Niño saqlanadi', 'Aprel–avgust: neytral holat', 'Iyul–sentabr: La Niña ehtimoli biroz yuqori'],
                 fct='Prognoz (NOAA CPC)', moist='Nam havo', cold='Sovuq havo', iso='Izobarlar: 1–10-yanvar o‘rtachasi (GEFS), har 4 gPa', gpa='gPa', dec=['1–10-yanvar', '11–20-yanvar', '21–31-yanvar'],
                 shp='Antisiklon markazida bosim, gPa (GEFS)', nrm='me’yor', data='Ma’lumotlar: NOAA OISST, NOAA CPC, NOAA GEFS · me’yor: NCEP/NCAR 1991–2020', nina2010='La Niña · dekabr 2010',
                 sstday='Okean · {d}'),
      'ru': dict(show='Эль-Ниньо и сибирский антициклон', sst='Отклонение температуры поверхности океана от нормы, °C', norm='Обычное состояние', nino='Эль-Ниньо', trade='пассаты', cloud='облака, ливни',
                 warm='тёплая вода', scheme='схема', box='Район Ниньо-3.4', strong='Сильное Эль-Ниньо', idx='Относительный индекс Ниньо-3.4 (ноябрь)', prob='Сильное или очень сильное Эль-Ниньо (январь–март)',
                 src='Источник: NOAA CPC, 10.12.2026', chart='Ниньо-3.4 · по неделям, °C (NOAA OISST, норма 1991–2020)', fc=['Январь–март: Эль-Ниньо сохранится', 'Апрель–август: нейтральная фаза', 'Июль–сентябрь: Ла-Нинья немного вероятнее'],
                 fct='Прогноз (NOAA CPC)', moist='Влажный воздух', cold='Холодный воздух', iso='Изобары: среднее за 1–10 января (GEFS), через 4 гПа', gpa='гПа', dec=['1–10 января', '11–20 января', '21–31 января'],
                 shp='Давление в центре антициклона, гПа (GEFS)', nrm='норма', data='Данные: NOAA OISST, NOAA CPC, NOAA GEFS · норма: NCEP/NCAR 1991–2020', nina2010='Ла-Нинья · декабрь 2010',
                 sstday='Океан · {d}')}
SST_ST = [(-3, (30, 64, 175)), (-2, (59, 130, 246)), (-1, (147, 197, 253)), (0, (245, 245, 245)), (1, (254, 215, 170)), (2, (251, 146, 60)), (3, (234, 88, 12)), (4, (185, 28, 28)), (5, (127, 29, 29))]


def ramp(t, a, b): return q5((t - a) / max(1e-6, b - a))
def seq(a): return max(0.0, 2 * a - 1)
LAYER = dict(intro='sst', walker='walker', now='sst', chart='sst', nina='nina', asia='asia', sh='msl', shjan='msl', end=None)


def plan(d, lang):
    S = json.load(open(d / 'script.json'))['scenes']; sc = []; t0 = 0.0
    for s in S:
        mp3 = d / 'voice' / f"{lang}_{s['id']}.mp3"; dur = mp3len(mp3); secs = max(7.0, dur + 2.6)
        sc.append(dict(s, title=s['title_' + lang], text=s[lang], dur=dur, secs=secs, t0=t0, t1=t0 + secs, mp3=str(mp3) if mp3.exists() else None)); t0 += secs
    keys = [(0.0, V['intro'][0])]
    for i, s in enumerate(sc):
        v0, v1 = V[s['kind']]
        if i: keys.append((s['t0'] + min(3.6, 0.5 * s['secs']), v0))
        keys.append((s['t1'] if i < len(sc) - 1 else t0, v1))
    return dict(sc=sc, total=t0, keys=keys, nf=int(round(t0 * FPS)))


def render(d, jd, lang, out, frames, P, peek=False):
    X = X_[lang]; sc = P['sc']; F = json.load(open(d / 'facts.json')); W = json.load(open(d / 'weekly.json')); jan = json.load(open(jd / 'jan.json'))
    SN = np.load(d / 'sst_now.npz'); SA = np.nan_to_num(SN['anom'].astype(np.float32), nan=-99); SNI = np.nan_to_num(np.load(d / 'sst_nina.npz')['anom'].astype(np.float32), nan=-99); sday = str(SN['day'])
    Dy = np.load(jd / 'daily.npz'); la = Dy['lat'].astype(float); lo = Dy['lon'].astype(float); days = [dt.date.fromisoformat(x) for x in Dy['days']]
    MSL = {}
    for k, (a, b) in {1: (1, 10), 2: (11, 20), 3: (21, 31)}.items():
        ii = [i for i, x in enumerate(days) if x.year == 2027 and x.month == 1 and a <= x.day <= b]
        if ii: MSL[k] = Dy['msl'][ii].astype(np.float32).mean(0)
    DEC = {R['k']: R for R in jan['decades']}
    WORLD = cv2.imread(str(d / 'base' / 'world.jpg'))[..., ::-1].copy(); CA = cv2.imread(str(d / 'base' / 'ca.jpg'))[..., ::-1].copy(); CAB = json.load(open(d / 'base' / 'ca.json'))
    LN = json.load(open(d / 'base' / 'lines.json')); CO = json.load(open(d / 'base' / 'coast.json')); cam_at = camera(P['keys'])
    def pyr(img, n):
        L = [img.astype(np.float32)]
        for _ in range(n): L.append(cv2.pyrDown(L[-1]))
        return L
    WP, CP = pyr(WORLD, 3), pyr(CA, 4)
    def sample_tex(Lv, u, v, tpp):
        lev = max(0.0, min(len(Lv) - 1.001, math.log2(max(tpp, 1.0)))); k = int(lev); f = lev - k
        a = cv2.remap(Lv[k], u / 2 ** k, v / 2 ** k, cv2.INTER_LINEAR, borderMode=cv2.BORDER_WRAP)
        if f < 0.02: return a
        b = cv2.remap(Lv[k + 1], u / 2 ** (k + 1), v / 2 ** (k + 1), cv2.INTER_LINEAR, borderMode=cv2.BORDER_WRAP); return a * (1 - f) + b * f
    def scol(v):
        for (a, ca), (b, cb) in zip(SST_ST, SST_ST[1:]):
            if a <= v <= b: f = (v - a) / (b - a); return np.array([ca[i] + (cb[i] - ca[i]) * f for i in range(3)], np.float32)
        return np.array(SST_ST[0][1] if v < 0 else SST_ST[-1][1], np.float32)
    LUT = np.array([scol(-3 + i * 0.05) for i in range(161)], np.float32)
    ff = None
    if not peek:
        ff = subprocess.Popen(['ffmpeg', '-y', '-loglevel', 'error', '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-s', f'{FW}x{FH}', '-r', str(FPS), '-i', '-', '-c:v', 'libx264', '-preset', 'veryfast',
                               '-crf', '23', '-g', '60', '-pix_fmt', 'yuv420p', '-color_primaries', 'bt709', '-color_trc', 'bt709', '-colorspace', 'bt709', '-movflags', '+faststart', str(out.with_suffix('.tmp.mp4'))], stdin=subprocess.PIPE)
    import contourpy, time as _t; T0 = _t.time(); MAPK = None; MAPV = None
    for fi in frames:
        t = fi / FPS; si = max(i for i, s in enumerate(sc) if s['t0'] <= t + 1e-9); s = sc[si]
        lo0, la0, R_ = cam_at(t); C = Cam(lo0, la0, R_, cy=CY); key = (round(lo0, 5), round(la0, 5), round(R_, 3))
        if key != MAPK:
            lon, lat, ok, rho = C.inverse(FW, FH); MAPK = key
            wx = (np.mod(lon + 180, 360) / 360 * WORLD.shape[1]).astype(np.float32); wy = ((90 - lat) / 180 * WORLD.shape[0]).astype(np.float32)
            g = sample_tex(WP, wx, wy, WORLD.shape[1] / (2 * math.pi * R_)); wca = min(1.0, max(0.0, (R_ - 1500) / 900))
            if wca > 0:
                cx_ = ((lon - CAB[0]) / (CAB[1] - CAB[0]) * CA.shape[1]).astype(np.float32); cy_ = ((CAB[3] - lat) / (CAB[3] - CAB[2]) * CA.shape[0]).astype(np.float32)
                ins = ((cx_ >= 0) & (cx_ < CA.shape[1] - 1) & (cy_ >= 0) & (cy_ < CA.shape[0] - 1))[..., None]
                gc = sample_tex(CP, cx_, cy_, CA.shape[1] / ((CAB[1] - CAB[0]) / 360 * 2 * math.pi * R_ * math.cos(math.radians(42)))); g = np.where(ins, g * (1 - wca) + gc * wca, g)
            shade = np.clip(1.08 - 0.18 * rho ** 4, 0.75, 1.05)[..., None]; ring = (np.clip(1 - np.abs(rho - 1.0) / 0.035, 0, 1) * (~ok))[..., None]
            base = np.where(ok[..., None], g * shade, np.array([231, 237, 243], np.float32)); base = base * (1 - ring * 0.6) + np.array([173, 206, 235], np.float32) * ring * 0.6
            fx = (np.mod(lon, 360) / 0.5 - 0.5).astype(np.float32); fy = ((90 - lat) / 0.5 - 0.5).astype(np.float32)
            MAPV = (ok, base.astype(np.float32), fx, fy)
        ok, base, fx, fy = MAPV; img = base.copy()
        Wt = {si: 1.0}
        if si + 1 < len(sc) and t > s['t1'] - 0.6: r = ramp(t, s['t1'] - 0.6, s['t1'] + 0.6); Wt = {si: 1 - r, si + 1: r}
        elif si > 0 and t < s['t0'] + 0.6: r = ramp(t, s['t0'] - 0.6, s['t0'] + 0.6); Wt = {si - 1: 1 - r, si: r}
        L = {}
        for j, a in Wt.items():
            lk = LAYER[sc[j]['kind']]
            if lk == 'walker': lk = 'sst'; a = a * ramp(t - sc[j]['t0'], 0.48 * sc[j]['secs'], 0.48 * sc[j]['secs'] + 1.5)   # the El Niño ocean appears in the second half
            if lk: L[lk] = L.get(lk, 0) + a
        for lk, arr in (('sst', SA), ('nina', SNI)):
            a = min(1.0, L.get(lk, 0))
            if a <= 0.003: continue
            A = cv2.remap(arr, fx, fy, cv2.INTER_LINEAR, borderMode=cv2.BORDER_WRAP); m = (A > -50) & ok
            col = LUT[np.clip(((A + 3) / 0.05).astype(int), 0, 160)]; al = (0.78 * a * m)[..., None]; img = img * (1 - al) + col * al
        for j, a in Wt.items():
            if sc[j]['kind'] in ('chart', 'end'): img = img * (1 - 0.45 * a) + 255 * 0.45 * a
        img = np.clip(img, 0, 255).astype(np.uint8); bgra = cv2.cvtColor(img, cv2.COLOR_RGB2BGRA)
        SF = cairo.ImageSurface.create_for_data(memoryview(bgra.reshape(-1)), cairo.FORMAT_ARGB32, FW, FH, FW * 4); c = cairo.Context(SF)
        c.set_line_join(cairo.LINE_JOIN_ROUND); c.set_line_cap(cairo.LINE_CAP_ROUND)
        def pth(pts):
            a_ = np.asarray(pts, np.float64); Xs, Ys, vis = C.fwd(a_[:, 0], a_[:, 1]); return [(x_, y_) for x_, y_, v_ in zip(Xs, Ys, vis) if v_]
        def poly(pts, col, w):
            a_ = np.asarray(pts, np.float64)
            if not len(a_): return
            Xs, Ys, vis = C.fwd(a_[:, 0], a_[:, 1]); st = False
            for x_, y_, v_ in zip(Xs, Ys, vis):
                if not v_ or not (-300 < x_ < FW + 300 and -300 < y_ < FH + 300): st = False; continue
                (c.line_to if st else c.move_to)(x_, y_); st = True
            c.set_source_rgba(*col); c.set_line_width(w); c.stroke()
        def font(sz, b=True): c.select_font_face('Inter', cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_BOLD if b else cairo.FONT_WEIGHT_NORMAL); c.set_font_size(sz)
        def text(s_, x, y, sz, col, b=True, al='l', a=1.0):
            font(sz, b); e = c.text_extents(s_); xx = x if al == 'l' else x - e[4] if al == 'r' else x - e[4] / 2; c.move_to(xx, y); c.set_source_rgba(*col, a); c.show_text(s_); return e[4]
        def halo(s_, x, y, sz, col, a=1.0, al='c', hw=6):
            font(sz, True); e = c.text_extents(s_); xx = x - e[4] / 2 if al == 'c' else x
            c.move_to(xx, y); c.text_path(s_); c.set_source_rgba(1, 1, 1, 0.92 * a); c.set_line_width(hw); c.stroke_preserve(); c.set_source_rgba(*col, a); c.fill()
        def rr(x, y, w, hh, r): c.new_path(); c.arc(x + w - r, y + r, r, -1.571, 0); c.arc(x + w - r, y + hh - r, r, 0, 1.571); c.arc(x + r, y + hh - r, r, 1.571, 3.142); c.arc(x + r, y + r, r, 3.142, 4.712); c.close_path()
        def arrow(pts, col, a, w=12, grow=1.0):
            Pp = pth(pts)
            if len(Pp) < 2 or a <= 0.01: return None
            Lc = np.concatenate([[0], np.cumsum(np.hypot(np.diff([p[0] for p in Pp]), np.diff([p[1] for p in Pp])))]); Q = [p for p, l_ in zip(Pp, Lc) if l_ <= grow * Lc[-1] + 1e-6]
            if len(Q) < 2: return None
            for wdt, cc, al in ((w + 10, (1, 1, 1), 0.85), (w, col, 1.0)):
                c.move_to(*Q[0])
                for q in Q[1:]: c.line_to(*q)
                c.set_source_rgba(*cc, al * a); c.set_line_width(wdt); c.stroke()
            (x1, y1), (x2, y2) = Q[max(0, len(Q) - 4)], Q[-1]; ang = math.atan2(y2 - y1, x2 - x1); hs = 2.4 * w
            c.move_to(x2 + hs * math.cos(ang), y2 + hs * math.sin(ang)); c.line_to(x2 + 0.8 * hs * math.cos(ang + 2.4), y2 + 0.8 * hs * math.sin(ang + 2.4)); c.line_to(x2 + 0.8 * hs * math.cos(ang - 2.4), y2 + 0.8 * hs * math.sin(ang - 2.4)); c.close_path()
            c.set_source_rgba(1, 1, 1, 0.9 * a); c.set_line_width(5); c.stroke_preserve(); c.set_source_rgba(*col, a); c.fill(); return Q
        for l in CO: poly(l, (0.36, 0.48, 0.60, 0.55), 1.0)
        for key_, col, w in (('nb', (0.52, 0.57, 0.62, 0.8), 1.1), ('state', (*GOLD, 1.0), 2.2)):
            for l in LN[key_]: poly([(l[i] / 1000, l[i + 1] / 1000) for i in range(0, len(l), 2)], col, w)
        for j, a in Wt.items():
            sj = sc[j]; ts = t - sj['t0']; k = sj['kind']
            if k == 'walker':   # the scheme: the trade winds and the rain clouds, normal → El Niño (labelled as a scheme)
                h = ramp(ts, 0.45 * sj['secs'], 0.45 * sj['secs'] + 2.0)   # 0 normal → 1 El Niño
                for n_, y in enumerate((-4, 4)):
                    L0 = 265 - 10 * n_; L1 = L0 - (95 * (1 - h) + 25 * h)
                    arrow([(x, y) for x in np.linspace(L0, L1, 30)], (0.10, 0.36, 0.80), a * (1 - 0.35 * h), w=14 - 6 * h, grow=ramp(ts, 0.6 + 0.4 * n_, 2.6 + 0.4 * n_))
                if h > 0.05: arrow([(x, 1) for x in np.linspace(150, 185, 20)], (0.85, 0.25, 0.15), a * h, w=10)
                cxl = 128 + (220 - 128) * h
                for dx_, dy_, r_ in ((0, 0, 1.0), (-4, 1.5, 0.75), (4, 1.2, 0.8), (-1, 3, 0.6)):
                    xs, ys, vs = C.fwd([cxl + dx_], [6 + dy_])
                    if vs[0]: c.new_path(); c.arc(xs[0], ys[0], 38 * r_, 0, 6.283); c.set_source_rgba(0.97, 0.98, 1.0, 0.9 * a); c.fill_preserve(); c.set_source_rgba(0.55, 0.6, 0.7, 0.6 * a); c.set_line_width(2); c.stroke()
                xs, ys, vs = C.fwd([cxl], [14])
                if vs[0]: halo(X['cloud'], xs[0], ys[0], 24, INK, a)
                xs, ys, vs = C.fwd([230], [-9])
                if vs[0]: halo(X['trade'], xs[0], ys[0], 24, (0.10, 0.36, 0.80), a)
                halo((X['norm'] if h < 0.5 else X['nino']) + f"  ·  {X['scheme']}", FW / 2, FH - 150, 30, INK, a)
            if k in ('now', 'chart') and a > 0.01:   # the Niño-3.4 box
                poly([(190, -5), (240, -5), (240, 5), (190, 5), (190, -5)], (0.1, 0.1, 0.1, 0.9 * a), 3)
                xs, ys, vs = C.fwd([215], [7.5])
                if vs[0]: halo(X['box'], xs[0], ys[0], 24, INK, a)
            if k == 'asia' and 2 in DEC and DEC[2].get('moist_path'):
                arrow(DEC[2]['moist_path'][::-1], TEAL, a, grow=ramp(ts, 1.0, 3.5))
                pp = pth([DEC[2]['moist_path'][-1]])
                if pp: halo(X['moist'], pp[0][0], pp[0][1] - 26, 28, TEAL, a * ramp(ts, 2.0, 3.0))
            if k in ('sh', 'shjan') and a > 0.01:
                dk = 1 if k == 'sh' else min(3, 1 + int(3 * ts / sj['secs'])); da = a if k == 'sh' else a * (ramp((ts * 3 / sj['secs']) % 1, 0, 0.1) if dk > 1 else 1) * (1 - ramp((ts * 3 / sj['secs']) % 1, 0.9, 1.0) if dk < 3 else 1)
                if dk in MSL:
                    gen = contourpy.contour_generator(z=MSL[dk], name='serial')
                    for lev in range(992, 1064, 4):
                        for seg in gen.lines(lev):
                            if len(seg) >= 8: poly(np.stack([lo[0] + seg[:, 0] * 0.5, la[0] - seg[:, 1] * 0.5], 1), (0.20, 0.27, 0.36, (0.6 if lev % 8 == 0 else 0.35) * da), 1.5 if lev % 8 == 0 else 1.0)
                    Hh = DEC[dk]['high']; xs, ys, vs = C.fwd([Hh['lon']], [Hh['lat']])
                    if vs[0]: halo('H', xs[0], ys[0] + 22, 72, (0.10, 0.36, 0.80), da, hw=9); halo(f"{Hh['p']:.0f} {X['gpa']}", xs[0], ys[0] + 56, 26, INK, da, hw=6)
                    if DEC[dk].get('cold_from_high'): arrow(DEC[dk]['cold_path'], VIOL, da, grow=ramp(ts, 1.5, 4.0) if k == 'sh' else 1.0)
                    if k == 'shjan': halo(X['dec'][dk - 1], FW / 2, FH - 150, 34, INK, da)
        # ---- fixed graphics ----
        c.rectangle(0, 0, FW, 80); c.set_source_rgba(1, 1, 1, 0.95); c.fill(); c.rectangle(0, 77, FW, 3); c.set_source_rgb(*GOLD); c.fill()
        x = 34 + text('OSMON', 34, 52, 30, INK) + 16; c.rectangle(x, 24, 2, 32); c.set_source_rgba(*INK, .2); c.fill(); text(X['show'], x + 18, 52, 26, BLUE, False)
        for i, s_ in enumerate(sc):
            ta = ramp(t, s_['t0'] + (0.3 if i == 0 else 0.1), s_['t0'] + (1.0 if i == 0 else 0.7)) * (1 - ramp(t, s_['t1'] - 0.7, s_['t1'] - 0.1))
            if ta <= 0.003: continue
            c.push_group(); rr(34, 96, 820, 70, 16); c.set_source_rgba(1, 1, 1, 0.94); c.fill(); rr(34, 96, 8, 70, 4); c.set_source_rgb(*GOLD); c.fill()
            text(s_['title'], 62, 142, 34, INK); c.pop_group_to_source(); c.paint_with_alpha(ta)
        lx, ly = FW - 34 - 640, 96
        for lk, sub in (('sst', X['sstday'].format(d=sday)), ('nina', X['nina2010'])):
            a = seq(min(1.0, L.get(lk, 0)))
            if a <= 0.01: continue
            c.push_group(); rr(lx, ly, 640, 120, 16); c.set_source_rgba(1, 1, 1, 0.94); c.fill(); text(X['sst'], lx + 22, ly + 32, 19, INK)
            for i in range(80):
                v = -3 + i * 0.1; c.rectangle(lx + 22 + i * 7.4, ly + 44, 7.5, 24); c.set_source_rgb(*(scol(v) / 255)); c.fill()
            for v in (-3, -2, -1, 0, 1, 2, 3, 4, 5): text(f"{v:+d}".replace('+0', '0').replace('-', '−'), lx + 22 + (v + 3) * 74, ly + 90, 17, INK, False, 'c')
            text(sub, lx + 618, ly + 112, 15, GREY, False, 'r'); c.pop_group_to_source(); c.paint_with_alpha(a)
        for j, a in Wt.items():
            sj = sc[j]; a = seq(a); k = sj['kind']; ts = t - sj['t0']
            if a <= 0.01: continue
            if k == 'now':
                x0, y0, w, hh = FW - 34 - 600, 250, 600, 430; c.push_group(); rr(x0, y0, w, hh, 20); c.set_source_rgba(1, 1, 1, 0.96); c.fill(); rr(x0, y0, 10, hh, 5); c.set_source_rgb(*WARM); c.fill()
                text(X['strong'], x0 + 40, y0 + 66, 40, (0.80, 0.20, 0.10)); text(X['idx'], x0 + 40, y0 + 130, 21, GREY, False); text('+2,3 °C', x0 + 40, y0 + 180, 46, INK)
                text(X['prob'], x0 + 40, y0 + 246, 21, GREY, False); text('> 81 %', x0 + 40, y0 + 296, 46, INK); text(X['src'], x0 + 40, y0 + hh - 30, 18, GREY, False)
                c.pop_group_to_source(); c.paint_with_alpha(a)
            if k == 'chart':
                x0, y0, w, hh = 110, 200, FW - 220, 700; c.push_group(); rr(x0, y0, w, hh, 20); c.set_source_rgba(1, 1, 1, 0.97); c.fill(); text(X['chart'], x0 + 40, y0 + 52, 26, INK)
                vals = [r['nino34'] for r in W]; n = len(vals); px0, px1, py0, py1 = x0 + 90, x0 + w - 50, y0 + 100, y0 + hh - 70
                lo_, hi_ = -3.0, 4.0; Xp = lambda i: px0 + (px1 - px0) * i / (n - 1); Yp = lambda v: py1 - (py1 - py0) * (v - lo_) / (hi_ - lo_)
                for v in range(-3, 5):
                    c.move_to(px0, Yp(v)); c.line_to(px1, Yp(v)); c.set_source_rgba(*GREY, 0.7 if v == 0 else 0.2); c.set_line_width(1.5 if v == 0 else 1); c.stroke(); text(f"{v:+d}".replace('+0', '0').replace('-', '−'), px0 - 14, Yp(v) + 6, 18, GREY, False, 'r')
                for v in (0.5, -0.5): c.set_dash([6, 6]); c.move_to(px0, Yp(v)); c.line_to(px1, Yp(v)); c.set_source_rgba(0.8, 0.2, 0.1, 0.5) if v > 0 else c.set_source_rgba(0.1, 0.3, 0.8, 0.5); c.stroke(); c.set_dash([])
                g_ = ramp(ts, 0.8, 0.8 + 0.55 * sj['secs']); m_ = max(2, int(g_ * n))
                for i in range(m_):   # bars: warm above 0, cold below
                    v = vals[i]; c.rectangle(Xp(i), Yp(max(v, 0)), max(1.0, (px1 - px0) / n), abs(Yp(v) - Yp(0))); c.set_source_rgba(*((0.85, 0.30, 0.15) if v > 0 else (0.20, 0.45, 0.85)), 0.85); c.fill()
                ys0 = int(W[0]['week'][-4:])
                for y in range(ys0, int(W[-1]['week'][-4:]) + 1, 4):
                    i = next((i for i, r in enumerate(W) if int(r['week'][-4:]) == y), None)
                    if i is not None: text(str(y), Xp(i), py1 + 30, 17, GREY, False, 'c')
                for tp in F['top'][:3]:
                    i = next((i for i, r in enumerate(W) if r['week'] == tp['week']), None)
                    if i is not None and i < m_: halo(f"{tp['season']}–{str(tp['season'] + 1)[-2:]} · {tp['max']:+.1f}°".replace('.', ','), Xp(i), Yp(tp['max']) - 14, 20, INK, ramp(ts, 0.8 + 0.55 * sj['secs'] * i / n, 1.4 + 0.55 * sj['secs'] * i / n))
                c.pop_group_to_source(); c.paint_with_alpha(a)
            if k == 'nina':
                x0, y0, w, hh = FW - 34 - 620, 250, 620, 360; c.push_group(); rr(x0, y0, w, hh, 20); c.set_source_rgba(1, 1, 1, 0.96); c.fill(); rr(x0, y0, 10, hh, 5); c.set_source_rgb(*BLUE); c.fill()
                text(X['fct'], x0 + 40, y0 + 60, 30, INK)
                for n_, (line, col) in enumerate(zip(X['fc'], ((0.80, 0.20, 0.10), GREY, BLUE))):
                    la_ = ramp(ts, 2.0 + 1.2 * n_, 2.8 + 1.2 * n_); c.new_path(); c.arc(x0 + 52, y0 + 122 + n_ * 70, 11, 0, 6.283); c.set_source_rgba(*col, la_); c.fill(); text(line, x0 + 78, y0 + 130 + n_ * 70, 25, INK, False, 'l', la_)
                text(X['src'], x0 + 40, y0 + hh - 30, 18, GREY, False); c.pop_group_to_source(); c.paint_with_alpha(a)
            if k == 'shjan':
                x0, y0, w, hh = FW - 34 - 560, 250, 560, 470; c.push_group(); rr(x0, y0, w, hh, 20); c.set_source_rgba(1, 1, 1, 0.96); c.fill(); text(X['shp'], x0 + 30, y0 + 50, 21, INK)
                ps = [DEC[q]['high']['p'] for q in (1, 2, 3) if q in DEC]; nrm = F.get('sh_normal'); lo_, hi_ = 1025, 1052
                Yb = lambda v: y0 + hh - 80 - (hh - 160) * (v - lo_) / (hi_ - lo_)
                for q, p_ in enumerate(ps):
                    xb = x0 + 70 + q * 160; on = min(3, 1 + int(3 * ts / sj['secs'])) == q + 1
                    c.rectangle(xb, Yb(p_), 100, Yb(lo_) - Yb(p_)); c.set_source_rgba(*((0.10, 0.36, 0.80) if on else (0.60, 0.70, 0.88))); c.fill()
                    text(f"{p_:.0f}", xb + 50, Yb(p_) - 12, 28, INK, True, 'c'); text(X['dec'][q], xb + 50, y0 + hh - 44, 18, INK, False, 'c')
                if nrm:
                    c.set_dash([8, 6]); c.move_to(x0 + 50, Yb(nrm)); c.line_to(x0 + w - 30, Yb(nrm)); c.set_source_rgb(*WARM); c.set_line_width(3); c.stroke(); c.set_dash([])
                    text(f"{X['nrm']} {nrm:.0f}", x0 + w - 30, Yb(nrm) - 10, 19, WARM, True, 'r')
                c.pop_group_to_source(); c.paint_with_alpha(a)
            if k == 'end':
                x0, y0, w, hh = 260, 260, FW - 520, 500; c.push_group(); rr(x0, y0, w, hh, 22); c.set_source_rgba(1, 1, 1, 0.97); c.fill(); rr(x0, y0, 10, hh, 5); c.set_source_rgb(*GOLD); c.fill()
                words = sj['text'].split(' '); line = ''; yy = y0 + 90
                for wd_ in words:
                    font(34, False)
                    if c.text_extents(line + ' ' + wd_)[4] > w - 110: text(line, x0 + 55, yy, 34, INK, False); yy += 54; line = wd_
                    else: line = (line + ' ' + wd_).strip()
                text(line, x0 + 55, yy, 34, INK, False); c.pop_group_to_source(); c.paint_with_alpha(a)
        text(X['data'], 34, FH - 18, 17, GREY, False)
        SF.flush(); del c, SF
        im = cv2.cvtColor(bgra, cv2.COLOR_BGRA2RGB)
        if peek: cv2.imwrite(str(out.parent / f"{out.stem}_{t:05.1f}.jpg"), im[..., ::-1], [cv2.IMWRITE_JPEG_QUALITY, 90]); continue
        ff.stdin.write(im.tobytes())
        if fi % 150 == 0: print('frame', fi, round(_t.time() - T0, 1), 's', flush=True)
    if ff:
        ff.stdin.close(); ff.wait()
        if ff.returncode: sys.exit('ffmpeg failed')
        out.with_suffix('.tmp.mp4').rename(out)


def main():
    a = sys.argv; d = pathlib.Path(a[1]); jd = pathlib.Path(a[2]); lang = a[3]; out = pathlib.Path(a[4]); P = plan(d, lang)
    print('plan', lang, round(P['total'], 1), 's', [(s['id'], round(s['secs'], 1)) for s in P['sc']])
    if '--join' in a:
        import importlib.util; spec = importlib.util.spec_from_file_location('jf', str(pathlib.Path(__file__).resolve().parents[1] / 'jan' / 'film.py')); jf = importlib.util.module_from_spec(spec); spec.loader.exec_module(jf)
        jf.join(lang, out, a[a.index('--join') + 1], P); return
    if '--peek' in a: render(d, jd, lang, out, [int(float(x) * FPS) for x in a[a.index('--peek') + 1].split(',')], P, peek=True); return
    i, n = (int(x) for x in a[a.index('--part') + 1].split('/')) if '--part' in a else (0, 1)
    render(d, jd, lang, out, range(P['nf'] * i // n, P['nf'] * (i + 1) // n), P)


if __name__ == '__main__':
    main()
