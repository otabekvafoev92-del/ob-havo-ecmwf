"""OSMON — Atmosfera tahlili · the full episode (3–5 min) on the CINEMATIC MOTION ENGINE 2.0.

  python3 tools/synoptic/film.py DATADIR LANG OUT.mp4 --plan              → OUT.plan.json (the master timeline, for QC)
  python3 tools/synoptic/film.py DATADIR LANG PART.mp4 --part i/n         → frames of part i of n (parallel rendering)
  python3 tools/synoptic/film.py DATADIR LANG OUT.mp4 --join PARTDIR       → the parts joined (-c copy) + the narration
  python3 tools/synoptic/film.py DATADIR LANG OUT.mp4 --peek t1,t2,…      → stills (JPEG) at those seconds

The approved engine kept: one continuous camera (Hermite spline, Catmull-Rom tangents, made monotone so it never overshoots), mip-mapped
textures, layers that never cut. The master timeline: each scene has one forecast clock that runs strictly forward and at a constant speed
over the whole scene; the map, the title, the legend, the 7-day timeline and the narration all read that clock. A scene whose clock starts
again at the beginning of the week says so on screen. Titles change one after the other (the old one leaves, then the new one comes).
Over Uzbekistan the camera holds one view (the whole country with margins, no push). Precipitation: the model's 24-hour totals, one interval
at a time with its exact start and end — two intervals are never blended; the phase is the model's own (snowfall / total precipitation)."""
import datetime as dt, json, math, pathlib, subprocess, sys
import numpy as np, cv2
import cairocffi as cairo
sys.path.insert(0, str(pathlib.Path(__file__).parent))
from render import FW, FH, FPS, INK, GREY, GOLD, BLUE, WARM, YEL, TZ, WD, MON, CENTRES, Cam, lut_temp, lut_jet, q5
from motion_demo import RU

CY = FH / 2 + 20  # the camera's screen centre: the globe and Uzbekistan clear the title (top) and the 7-day timeline (bottom)
UZ_VIEW = (64.6, 41.2, 4300)   # Uzbekistan whole: 56.0–73.2° E, 37.2–45.6° N → x ≈ 476…1444, y ≈ 215…845 px (safe margins all round)
VIEW = dict(globe=((38.0, 28.0, 380), (50.0, 32.0, 400)), msl=((62.0, 46.0, 1150), (64.0, 45.0, 1220)), t850=((64.0, 44.0, 1450), (65.0, 43.5, 1520)),
            upper=((68.0, 45.0, 1000), (69.0, 45.0, 1050)), uz=(UZ_VIEW, UZ_VIEW))
LAYER = dict(globe='msl', msl='msl', t850='t850', upper='upper', uz_t='t2', uz_p='tp', uz_c='tcc', models=None, end=None)
VIEWOF = lambda k: k if k in ('globe', 'msl', 't850', 'upper') else 'uz'
X_ = {'uz': dict(show='Atmosfera tahlili', run='ECMWF IFS · hisob', step='Prognoz', acc='Yig‘indi', reset='Prognoz boshiga qaytdik',
                 lt='Havo harorati, 2 m · °C (har 2 °C)', l850='850 gPa harorati · °C', l850b='oqim chiziqlari — 850 gPa shamoli', zero='0 °C izotermasi',
                 ljet='250 gPa shamol tezligi · m/s', lz='chiziqlar — 500 gPa balandligi, dam', iso='Izobarlar har 4 gPa', hi='Yuqori bosim', lo='Past bosim',
                 lp='Yog‘ingarchilik · mm / 24 soat', rain='Yomg‘ir', mix='Qor bilan yomg‘ir', snow='Qor', ph='Yog‘in turi: model (ECMWF IFS qor ulushi)',
                 pha='Yog‘in turi taxminiy (2 m harorat bo‘yicha)', lc='Umumiy bulutlilik · %', smooth='oraliq kadrlar — faqat silliq animatsiya uchun',
                 note='Material ochiq meteorologik modellar ma’lumotlari asosida Osmon tomonidan mustaqil tayyorlangan', gpa='gPa',
                 ens='Ansambl 10–90 %', median='Ansambl medianasi', prev='IFS kechagi hisob', tk='Toshkent · kunduzgi eng yuqori harorat, °C'),
      'ru': dict(show='Анализ атмосферы', run='ECMWF IFS · расчёт', step='Прогноз', acc='Сумма', reset='Снова начало прогноза',
                 lt='Температура воздуха, 2 м · °C (шаг 2 °C)', l850='Температура на 850 гПа · °C', l850b='линии тока — ветер на 850 гПа', zero='Изотерма 0 °C',
                 ljet='Скорость ветра на 250 гПа · м/с', lz='линии — высота 500 гПа, дам', iso='Изобары через 4 гПа', hi='Высокое давление', lo='Низкое давление',
                 lp='Осадки · мм / 24 ч', rain='Дождь', mix='Дождь со снегом', snow='Снег', ph='Тип осадков: модель (доля снега ECMWF IFS)',
                 pha='Тип осадков оценочный (по температуре 2 м)', lc='Общая облачность · %', smooth='промежуточные кадры — только для плавности',
                 note='Материал самостоятельно подготовлен Osmon на основе открытых данных численных метеорологических моделей', gpa='гПа',
                 ens='Ансамбль 10–90 %', median='Медиана ансамбля', prev='IFS вчерашний расчёт', tk='Ташкент · максимальная температура днём, °C')}
MONU = MON['uz']
PB = [0.5, 1, 2, 5, 10, 15, 20, 30]   # mm / 24 h
RAIN = [(186, 230, 253), (125, 211, 252), (56, 189, 248), (34, 197, 94), (250, 204, 21), (249, 115, 22), (220, 38, 38), (153, 27, 27)]
MIX = [(252, 231, 243), (251, 207, 232), (249, 168, 212), (244, 114, 182), (236, 72, 153), (219, 39, 119), (190, 24, 93), (157, 23, 77)]
SNOW = [(233, 213, 255), (216, 180, 254), (192, 132, 252), (168, 85, 247), (147, 51, 234), (126, 34, 206), (107, 33, 168), (88, 28, 135)]


def ramp(t, a, b): return q5((t - a) / max(1e-6, b - a))


def fdate(lang, v, hm=True):
    s = f"{v.day}-{MONU[v.month - 1]}" if lang == 'uz' else f"{v.day} {MON['ru'][v.month - 1]}"
    return s + (f" {v:%H:%M}" if hm else '')


def mp3len(p):
    if not p.exists(): return 0.0
    r = subprocess.run(['ffprobe', '-v', 'error', '-show_entries', 'format=duration', '-of', 'csv=p=0', str(p)], capture_output=True, text=True)
    return float(r.stdout.strip() or 0)


# ---------------- the master timeline ----------------
def plan(d, lang):
    SCR = json.load(open(d / 'script.json')); I = np.load(d / 'IFS.npz'); steps = [int(s) for s in I['steps']]
    run = dt.datetime.fromisoformat(str(I['run']).replace('Z', '')); days = SCR['days']
    day0 = dt.datetime.fromisoformat(days[0]); runl = run + TZ
    hA = max(0.0, (day0 - runl).total_seconds() / 3600); hB = min(float(steps[-1]), (day0 + dt.timedelta(days=7) - runl).total_seconds() / 3600)
    p0 = int(math.ceil(hA / 6) * 6); IV = [(p0 + 24 * i, p0 + 24 * (i + 1)) for i in range(7) if p0 + 24 * (i + 1) <= steps[-1]]   # 24-h totals on model steps
    sc = []
    for s in SCR['scenes']:
        mp3 = d / 'voice' / f"{lang}_{s['id']}.mp3"; dur = mp3len(mp3)
        k = s['kind']; mapscene = k in ('globe', 'msl', 't850', 'upper', 'uz_t', 'uz_p', 'uz_c')
        secs = max(7.0, dur + (3.5 if mapscene else 2.2))
        if k == 'uz_p': secs = max(secs, 7 * 2.4)
        sc.append(dict(id=s['id'], kind=k, title=s['title_' + lang], text=s[lang], dur=dur, secs=secs, mp3=str(mp3) if mp3.exists() else None))
    tot = sum(s['secs'] for s in sc)
    if tot < 185:   # the episode is 3–5 minutes: the rest of the time goes to the map scenes (more time to watch the processes, no new words)
        ms = [s for s in sc if s['kind'] in ('msl', 't850', 'upper', 'uz_t', 'uz_c')]
        for s in ms: s['secs'] += min(7.0, (185 - tot) / max(1, len(ms)))
    t0 = 0.0; prev_end = None
    for s in sc:
        s['t0'] = t0; s['t1'] = t0 + s['secs']; t0 = s['t1']; k = s['kind']
        clk = dict(globe=(hA, hA + 24), msl=(hA + 24, hB), t850=(hA, hB), upper=(hA, hB), uz_t=(hA, hB), uz_c=(hA, hB)).get(k)
        if k == 'uz_p' and IV: clk = (IV[0][0], IV[-1][1])
        s['clk'] = clk; s['reset'] = bool(clk and prev_end is not None and clk[0] < prev_end - 1)
        if clk: prev_end = clk[1]
    total = t0
    # the camera keys: each scene arrives at its first view, then drifts slowly to its second; Uzbekistan holds one view
    keys = []
    for i, s in enumerate(sc):
        v0, v1 = VIEW[VIEWOF(s['kind'])]
        if i == 0: keys.append((0.0, v0))
        else:
            far = VIEWOF(sc[i - 1]['kind']) != VIEWOF(s['kind'])
            arr = (5.0 if VIEWOF(s['kind']) == 'uz' else 3.8) if far else 0.4 * s['secs']
            keys.append((s['t0'] + min(arr, 0.6 * s['secs']), v0))
        keys.append((s['t1'] if i < len(sc) - 1 else total, v1))
    return dict(run=run, steps=steps, days=days, day0=day0, hA=hA, hB=hB, IV=IV, sc=sc, total=total, keys=keys, nf=int(round(total * FPS)))


def camera(keys):
    """Hermite spline through the keys in (lon, lat, log R) with Catmull-Rom tangents, made monotone (a tangent is zero where a coordinate
    turns, and limited so the camera never overshoots a view): continuous position, speed and no stop-and-go between distinct views"""
    T_ = [k[0] for k in keys]; V = [(k[1][0], k[1][1], math.log(k[1][2])) for k in keys]; n = len(keys); tan = []
    for i in range(n):
        if i == 0 or i == n - 1: tan.append((0.0, 0.0, 0.0)); continue
        tc = []
        for c in range(3):
            a = (V[i][c] - V[i - 1][c]) / (T_[i] - T_[i - 1]); b = (V[i + 1][c] - V[i][c]) / (T_[i + 1] - T_[i])
            if a * b <= 0: tc.append(0.0); continue
            m = (V[i + 1][c] - V[i - 1][c]) / (T_[i + 1] - T_[i - 1]); tc.append(math.copysign(min(abs(m), 3 * abs(a), 3 * abs(b)), m))
        tan.append(tuple(tc))
    def at(s):
        s = min(max(s, T_[0]), T_[-1]); i = max(j for j in range(n - 1) if T_[j] <= s) if s < T_[-1] else n - 2
        h = T_[i + 1] - T_[i]; u = (s - T_[i]) / h
        h00, h10, h01, h11 = 2 * u ** 3 - 3 * u ** 2 + 1, u ** 3 - 2 * u ** 2 + u, -2 * u ** 3 + 3 * u ** 2, u ** 3 - u ** 2
        r = [h00 * V[i][c] + h10 * h * tan[i][c] + h01 * V[i + 1][c] + h11 * h * tan[i + 1][c] for c in range(3)]
        return r[0], r[1], math.exp(r[2])
    return at


def scene_at(P, t): return max(i for i, s in enumerate(P['sc']) if s['t0'] <= t + 1e-9)


def clock(s, t):
    if not s['clk']: return None
    u = min(1.0, max(0.0, (t - s['t0']) / s['secs'])); return s['clk'][0] + (s['clk'][1] - s['clk'][0]) * u


def weights(P, t):
    """the map layers: {layer: (alpha, scene index whose clock drives it)} — neighbouring layers cross-fade over 1.2 s around the cut;
    the same layer in two scenes in a row is one layer whose clock simply continues"""
    sc = P['sc']; si = scene_at(P, t); W = {si: 1.0}
    if si + 1 < len(sc) and t > sc[si]['t1'] - 0.6: r = ramp(t, sc[si]['t1'] - 0.6, sc[si]['t1'] + 0.6); W = {si: 1 - r, si + 1: r}
    elif si > 0 and t < sc[si]['t0'] + 0.6: r = ramp(t, sc[si]['t0'] - 0.6, sc[si]['t0'] + 0.6); W = {si - 1: 1 - r, si: r}
    L = {}
    for j, a in W.items():
        lk = LAYER[sc[j]['kind']]
        if lk is None or a <= 0.003: continue
        if lk in L: L[lk] = (min(1.0, L[lk][0] + a), si)
        else: L[lk] = (a, j)
    return L


def title_alpha(s, t, first):
    a = ramp(t, s['t0'] + (0.3 if first else 0.1), s['t0'] + (1.0 if first else 0.7)); b = 1 - ramp(t, s['t1'] - 0.7, s['t1'] - 0.1)
    return a * b   # the old title has gone before the cut, the new one comes after it: never two titles at once


def write_plan(P, out, lang):
    fr = []
    for fi in range(P['nf']):
        t = fi / FPS; si = scene_at(P, t); L = weights(P, t)
        fr.append(dict(t=round(t, 4), scene=P['sc'][si]['id'], clocks={k: [round(a, 4), P['sc'][j]['id'], clock(P['sc'][j], t)] for k, (a, j) in L.items()},
                       titles=[round(title_alpha(s, t, i == 0), 4) for i, s in enumerate(P['sc']) if s['t0'] - 1 <= t <= s['t1'] + 1 and title_alpha(s, t, i == 0) > 0.001],
                       cam=[round(x, 5) for x in camera(P['keys'])(t)]))
    json.dump(dict(lang=lang, total=P['total'], fps=FPS, scenes=[{k: v for k, v in s.items() if k != 'text'} for s in P['sc']], frames=fr), open(out, 'w'), default=str)


# ---------------- the frames ----------------
def render(d, lang, out, frames, P, peek=False):
    X = X_[lang]; F = json.load(open(d / 'facts.json')); steps = P['steps']; run = P['run']; sc = P['sc']
    I = np.load(d / 'IFS.npz')
    fld = {k: np.nan_to_num(I[k].astype(np.float32), nan=float(np.nanmean(I[k].astype(np.float32)))) for k in ('msl', 't2', 'tp', 'sf', 'tcc', 't850', 'u850', 'v850', 'u250', 'v250', 'z500') if k in I.files}
    WORLD = cv2.imread(str(d / 'base' / 'world.jpg'))[..., ::-1].copy(); CA = cv2.imread(str(d / 'base' / 'ca.jpg'))[..., ::-1].copy(); CAB = json.load(open(d / 'base' / 'ca.json'))
    LN = json.load(open(d / 'base' / 'lines.json')); CO = json.load(open(d / 'base' / 'coast.json'))
    LT, tlo, thi = lut_temp(); LJ = lut_jet(); cam_at = camera(P['keys'])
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
    def field(name, h):
        a = fld[name]; i = max(0, min(len(steps) - 2, int(h // 6))); f = min(1.0, max(0.0, (h - steps[i]) / 6.0)); return a[i] * (1 - f) + a[i + 1] * f
    def sample(A, lon, lat):
        x = (np.mod(lon, 360) / 0.5).astype(np.float32); y = ((90 - lat) / 0.5).astype(np.float32)
        return cv2.remap(A, x.reshape(1, -1), y.reshape(1, -1), cv2.INTER_LINEAR, borderMode=cv2.BORDER_WRAP).ravel()
    SI = {s: i for i, s in enumerate(steps)}
    # 24-h totals and the model's snow share per interval (exact model accumulations: tp(b) − tp(a))
    IVF = []
    for a, b in P['IV']:
        tp = np.maximum(fld['tp'][SI[b]] - fld['tp'][SI[a]], 0)
        if 'sf' in fld: fr = np.clip(np.maximum(fld['sf'][SI[b]] - fld['sf'][SI[a]], 0) / np.maximum(tp, 1e-3), 0, 1); model_phase = True
        else:
            tm = np.mean(fld['t2'][SI[a]:SI[b] + 1], 0); fr = np.clip((1.5 - tm) / 2.0, 0, 1); model_phase = False
        IVF.append((tp, fr))
    MPH = 'sf' in fld
    # the pressure centres: one H / L per centre for the whole film
    def mpos(tr): return np.mean([p['lat'] for p in tr['pts']]), np.mean([p['lon'] for p in tr['pts']])
    SYS = []
    for tr in sorted(F['systems'][:40], key=lambda t_: -len(t_['pts'])):
        la, lo = mpos(tr)
        if any(o['kind'] == tr['kind'] and abs(la - mpos(o)[0]) < 8 and abs(((lo - mpos(o)[1] + 180) % 360) - 180) < 11 and not (tr['end'] < o['start'] or tr['start'] > o['end']) for o in SYS): continue
        SYS.append(tr)
    # particles (850 hPa wind): their state depends only on the scene's start, so any part of the film can be rendered on its own
    PS = {}
    def particles_reset(j):
        rng = np.random.default_rng(11 + j)
        def seed(n): return np.stack([rng.uniform(25, 115, n), rng.uniform(22, 66, n), rng.uniform(0, 60, n)], 1).astype(np.float32)
        PS.clear(); PS.update(j=j, P=seed(4200), seed=seed, trail=np.zeros((FH, FW, 4), np.float32), f=int(round(sc[j]['t0'] * FPS)) - 18)
    def particles_step(C, h, j, draw):
        Pp = PS['P']; dt_s = (sc[j]['clk'][1] - sc[j]['clk'][0]) * 3600 / sc[j]['secs'] / FPS * 0.55
        u = sample(field('u850', h), Pp[:, 0], Pp[:, 1]); v = sample(field('v850', h), Pp[:, 0], Pp[:, 1])
        nlon = Pp[:, 0] + u * dt_s / (111e3 * np.maximum(np.cos(np.radians(Pp[:, 1])), 0.2)); nlat = Pp[:, 1] + v * dt_s / 111e3
        tr_ = PS['trail']
        if draw:
            X0, Y0, v0 = C.fwd(Pp[:, 0], Pp[:, 1]); X1, Y1, v1 = C.fwd(nlon, nlat); tr_ *= 0.86
            TS = cairo.ImageSurface(cairo.FORMAT_ARGB32, FW, FH); tc = cairo.Context(TS); tc.set_line_width(1.7); tc.set_line_cap(cairo.LINE_CAP_ROUND)
            tt = sample(field('t850', h), nlon, nlat)
            for i in np.where(v0 & v1)[0]:
                x = tt[i]; cc_ = (0.42, 0.22, 0.80, .9) if x < -12 else (0.12, 0.40, 0.92, .9) if x < -2 else (0.95, 0.50, 0.10, .9) if x > 4 else (0.96, 0.96, 0.96, .85)
                tc.set_source_rgba(*cc_); tc.move_to(X0[i], Y0[i]); tc.line_to(X1[i], Y1[i]); tc.stroke()
            TS.flush(); a4 = np.ndarray((FH, FW, 4), np.uint8, TS.get_data()).astype(np.float32) / 255.0; np.maximum(tr_, a4, out=tr_)
        Pp[:, 0], Pp[:, 1] = nlon, nlat; Pp[:, 2] += 1
        dead = (Pp[:, 2] > 90) | (Pp[:, 1] > 75) | (Pp[:, 1] < 12) | (Pp[:, 0] < 10) | (Pp[:, 0] > 130); Pp[dead] = PS['seed'](int(dead.sum()))
    ff = None
    if not peek:
        ff = subprocess.Popen(['ffmpeg', '-y', '-loglevel', 'error', '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-s', f'{FW}x{FH}', '-r', str(FPS), '-i', '-',
            '-c:v', 'libx264', '-preset', 'veryfast', '-crf', '23', '-g', '60', '-pix_fmt', 'yuv420p', '-color_primaries', 'bt709', '-color_trc', 'bt709', '-colorspace', 'bt709',
            '-movflags', '+faststart', str(out.with_suffix('.tmp.mp4'))], stdin=subprocess.PIPE)
    import contourpy, time as _t; T0 = _t.time(); MAPK = None; MAPV = None
    for fi in frames:
        t = fi / FPS; si = scene_at(P, t); s = sc[si]; lo0, la0, R = cam_at(t); C = Cam(lo0, la0, R, cy=CY); L = weights(P, t)
        key = (round(lo0, 5), round(la0, 5), round(R, 3))
        if key != MAPK:   # the ground: cached while the camera holds (Uzbekistan)
            lon, lat, ok, rho = C.inverse(FW, FH); MAPK = key
            wx = (np.mod(lon + 180, 360) / 360 * WORLD.shape[1]).astype(np.float32); wy = ((90 - lat) / 180 * WORLD.shape[0]).astype(np.float32)
            g = sample_tex(WP, wx, wy, WORLD.shape[1] / (2 * math.pi * R)); wca = min(1.0, max(0.0, (R - 1500) / 900))
            if wca > 0:
                cx_ = ((lon - CAB[0]) / (CAB[1] - CAB[0]) * CA.shape[1]).astype(np.float32); cy_ = ((CAB[3] - lat) / (CAB[3] - CAB[2]) * CA.shape[0]).astype(np.float32)
                inside = ((cx_ >= 0) & (cx_ < CA.shape[1] - 1) & (cy_ >= 0) & (cy_ < CA.shape[0] - 1))[..., None]
                gc = sample_tex(CP, cx_, cy_, CA.shape[1] / ((CAB[1] - CAB[0]) / 360 * 2 * math.pi * R * math.cos(math.radians(42))))
                g = np.where(inside, g * (1 - wca) + gc * wca, g)
            shade = np.clip(1.08 - 0.18 * rho ** 4, 0.75, 1.05)[..., None]; ring = (np.clip(1 - np.abs(rho - 1.0) / 0.035, 0, 1) * (~ok))[..., None]
            base = np.where(ok[..., None], g * shade, np.array([231, 237, 243], np.float32)); base = base * (1 - ring * 0.6) + np.array([173, 206, 235], np.float32) * ring * 0.6
            fx = (np.mod(lon, 360) / 0.5).astype(np.float32); fy = ((90 - lat) / 0.5).astype(np.float32)
            MAPV = (ok, base.astype(np.float32), fx, fy)
        ok, base, fx, fy = MAPV; img = base.copy(); okm = ok[..., None]
        lay = lambda a: cv2.remap(a, fx, fy, cv2.INTER_LINEAR, borderMode=cv2.BORDER_WRAP)
        H = {k: clock(sc[j], t) for k, (a, j) in L.items()}
        if 't2' in L:
            T2 = lay(field('t2', H['t2'])); col = LT[np.clip((T2 - tlo) / (thi - tlo) * 255, 0, 255).astype(np.uint8)].astype(np.float32)
            a = 0.70 * L['t2'][0] * okm; img = img * (1 - a) + col * a
        if 't850' in L:
            T8 = lay(field('t850', H['t850'])); col = LT[np.clip((T8 - tlo) / (thi - tlo) * 255, 0, 255).astype(np.uint8)].astype(np.float32)
            a = 0.62 * L['t850'][0] * okm; img = img * (1 - a) + col * a
        if 'upper' in L:
            J = lay(np.hypot(field('u250', H['upper']), field('v250', H['upper']))); c4 = LJ[np.clip(J / 80 * 255, 0, 255).astype(np.uint8)].astype(np.float32)
            a = c4[..., 3:4] / 255.0 * L['upper'][0] * okm; img = img * (1 - a) + c4[..., :3] * a
        ivi, iva = None, 0.0
        if 'tp' in L and IVF:   # one 24-h interval at a time; between two intervals the layer dips to the ground (no blending of totals)
            j = L['tp'][1]; u = min(0.99999, max(0.0, (t - sc[j]['t0']) / sc[j]['secs'])) * len(IVF); ivi = int(u); v = u - ivi
            dp = min(0.17, 0.55 / max(0.1, sc[j]['secs'] / len(IVF)))   # ≈0.55 s out, 0.55 s in
            iva = (ramp(v, 0.0, dp) if ivi > 0 else 1.0) * (1 - ramp(v, 1 - dp, 1.0) if ivi < len(IVF) - 1 else 1.0)
            tp, fr = IVF[ivi]; pr = lay(tp); ph = lay(fr); ib = np.digitize(pr, PB) - 1; m = ib >= 0; ib = np.clip(ib, 0, 7)
            kind = np.where(ph >= 0.7, 2, np.where(ph >= 0.3, 1, 0)); pal = np.stack([np.array(RAIN, np.float32), np.array(MIX, np.float32), np.array(SNOW, np.float32)])
            a = (0.80 * L['tp'][0] * iva * (m & ok))[..., None]; img = img * (1 - a) + pal[kind, ib] * a
        if 'tcc' in L and 'tcc' in fld:
            cl = np.clip(lay(field('tcc', H['tcc'])) / 100.0, 0, 1)[..., None]; a = (cl ** 1.15) * 0.82 * L['tcc'][0] * okm
            img = img * (1 - a * 0.15) * (1 - a) + np.array([246, 248, 251], np.float32) * a
        img = np.clip(img, 0, 255).astype(np.uint8); bgra = cv2.cvtColor(img, cv2.COLOR_RGB2BGRA)
        # the wind particles (850 hPa) over the colours, under the lines
        if 't850' in L:
            j = L['t850'][1]
            if PS.get('j') != j or PS['f'] > fi: particles_reset(j)
            while PS['f'] < fi:
                PS['f'] += 1; particles_step(Cam(*cam_at(PS['f'] / FPS), cy=CY), clock(sc[j], PS['f'] / FPS), j, fi - PS['f'] < 40)
            tr_ = PS['trail']; al = tr_[..., 3:4] * L['t850'][0]
            bgra[..., :3] = np.clip(bgra[..., :3].astype(np.float32) * (1 - al) + tr_[..., :3] * 255 * L['t850'][0], 0, 255).astype(np.uint8)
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
        def font(sz, b=True): c.select_font_face('Inter', cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_BOLD if b else cairo.FONT_WEIGHT_NORMAL); c.set_font_size(sz)
        def text(s_, x, y, sz, col, b=True, al='l', a=1.0):
            font(sz, b); e = c.text_extents(s_); xx = x if al == 'l' else x - e[4] if al == 'r' else x - e[4] / 2
            c.move_to(xx, y); c.set_source_rgba(*col, a); c.show_text(s_); return e[4]
        def halo(s_, x, y, sz, col, a=1.0, al='c', hw=5):
            font(sz, True); e = c.text_extents(s_); xx = x - e[4] / 2 if al == 'c' else x
            c.move_to(xx, y); c.text_path(s_); c.set_source_rgba(1, 1, 1, 0.92 * a); c.set_line_width(hw); c.stroke_preserve(); c.set_source_rgba(*col, a); c.fill()
        def rr(x, y, w, hh, r): c.new_path(); c.arc(x + w - r, y + r, r, -1.571, 0); c.arc(x + w - r, y + hh - r, r, 0, 1.571); c.arc(x + r, y + hh - r, r, 1.571, 3.142); c.arc(x + r, y + r, r, 3.142, 4.712); c.close_path()
        for l in CO: poly(l, (0.36, 0.48, 0.60, 0.55), 1.0)
        zw = min(1.0, max(0.0, (R - 700) / 1500))
        for key_, col, w in (('nb', (0.52, 0.57, 0.62, 0.8), 1.0 + 0.3 * zw), ('adm1', (1, 1, 1, 0.65 * zw), 1.0), ('state', (*GOLD, 1.0), 1.6 + 1.2 * zw)):
            if col[3] <= 0.01: continue
            for l in LN[key_]: poly([(l[i] / 1000, l[i + 1] / 1000) for i in range(0, len(l), 2)], col, w)
        def contours(M, levels, lat_top, lat_bot, style, lab, alpha):
            """lines + numeric labels where the lines cross fixed screen columns (labels slide with the lines, never jump around)"""
            sub = M[int((90 - lat_top) / .5):int((90 - lat_bot) / .5)]; gen = contourpy.contour_generator(z=sub, name='serial'); placed = []
            for lev in levels:
                colr, w, labelled = style(lev)
                for seg in gen.lines(lev):
                    if len(seg) < 6: continue
                    ll = np.stack([seg[:, 0] * 0.5, lat_top - seg[:, 1] * 0.5], 1); poly(ll, (*colr, colr_a(alpha, labelled)), w)
                    if not labelled: continue
                    Xs, Ys, vis = C.fwd(ll[:, 0], ll[:, 1])
                    for ax in (FW * 0.16, FW * 0.36, FW * 0.56, FW * 0.76):
                        cr = np.where(vis[:-1] & vis[1:] & ((Xs[:-1] - ax) * (Xs[1:] - ax) < 0))[0]
                        for i in cr[:1]:
                            f = (ax - Xs[i]) / (Xs[i + 1] - Xs[i]); y = Ys[i] + f * (Ys[i + 1] - Ys[i])
                            if not (240 < y < FH - 150) or any(abs(px - ax) < 90 and abs(py - y) < 34 for px, py in placed): continue
                            placed.append((ax, y)); halo(lab(lev), ax, y + 7, 19, (0.16, 0.22, 0.30), alpha, hw=5)
        colr_a = lambda a, b: (0.62 if b else 0.38) * a
        if 'msl' in L:
            A, h = L['msl'][0], H['msl']
            contours(field('msl', h), range(960, 1064, 4), 80, 10, lambda lev: ((0.20, 0.27, 0.36), 1.5 if lev % 8 == 0 else 0.9, lev % 8 == 0), lambda lev: f"{lev}", A)
            for tr in SYS:
                pts = tr['pts']; ss = [p['step'] for p in pts]
                if not (ss[0] <= h <= ss[-1]): continue
                j = max(i for i, x in enumerate(ss) if x <= h); j2 = min(j + 1, len(pts) - 1); f = 0 if j2 == j else (h - ss[j]) / max(1, ss[j2] - ss[j])
                la_ = pts[j]['lat'] * (1 - f) + pts[j2]['lat'] * f; lo_ = pts[j]['lon'] * (1 - f) + pts[j2]['lon'] * f; p_ = pts[j]['p'] * (1 - f) + pts[j2]['p'] * f
                fa = min(1.0, 1.0 if ss[0] <= steps[0] else (h - ss[0]) / 4.0, 1.0 if ss[-1] >= steps[-1] else (ss[-1] - h) / 4.0)
                if fa <= 0.01: continue
                xs, ys, vs = C.fwd([lo_], [la_])
                if not vs[0] or not (60 < xs[0] < FW - 60 and 230 < ys[0] < FH - 150): continue
                colr = (0.10, 0.36, 0.80) if tr['kind'] == 'H' else (0.84, 0.16, 0.16)
                halo(tr['kind'], xs[0], ys[0] + 18, 62, colr, A * fa, hw=8); halo(f"{p_:.0f} {X['gpa']}", xs[0], ys[0] + 48, 23, INK, A * fa, hw=6)
        if 'upper' in L:
            contours(field('z500', H['upper']), range(480, 600, 8), 80, 10, lambda lev: ((0.30, 0.18, 0.45), 1.6 if lev % 16 == 0 else 1.1, lev % 16 == 0), lambda lev: f"{lev}", L['upper'][0])
        if 't2' in L:
            M = field('t2', H['t2'])[int(20 / .5):int(60 / .5), int(40 / .5):int(100 / .5)]
            for seg in contourpy.contour_generator(z=M, name='serial').lines(0.0):
                if len(seg) > 4: poly(np.stack([40 + seg[:, 0] * 0.5, 70 - seg[:, 1] * 0.5], 1), (0.05, 0.30, 0.65, 0.9 * L['t2'][0]), 2.4)
        # Uzbekistan: Tashkent named (with the current model temperature on the temperature layer), the other centres as yellow dots
        ca_ = ramp(R, 2600, 3900)
        if ca_ > 0.01:
            for nm, lo_, la_ in CENTRES:
                xs, ys, vs = C.fwd([lo_], [la_])
                if not vs[0]: continue
                c.new_path(); c.arc(xs[0], ys[0], 6.5, 0, 6.283); c.set_source_rgba(*YEL, ca_); c.fill_preserve(); c.set_source_rgba(*INK, 0.75 * ca_); c.set_line_width(1.4); c.stroke()
                if nm == 'Toshkent':
                    lab = RU[nm] if lang == 'ru' else nm
                    font(30, True); c.move_to(xs[0] + 14, ys[0] - 10); c.text_path(lab); c.set_source_rgba(0.08, 0.12, 0.18, 0.6 * ca_); c.set_line_width(5); c.stroke_preserve(); c.set_source_rgba(1, 1, 1, ca_); c.fill()
                    if 't2' in L:
                        tv = float(sample(field('t2', H['t2']), np.array([lo_]), np.array([la_]))[0]); tl = ('−' if tv < -0.5 else '+' if tv > 0.5 else '') + f"{abs(round(tv))}°"
                        font(42, True); c.move_to(xs[0] + 14, ys[0] + 36); c.text_path(tl); c.set_source_rgba(1, 1, 1, 0.92 * L['t2'][0] * ca_); c.set_line_width(7); c.stroke_preserve()
                        c.set_source_rgba(*(BLUE if tv < -0.5 else WARM if tv > 0.5 else GREY), L['t2'][0] * ca_); c.fill()
        # ---- the fixed graphics ----
        c.rectangle(0, 0, FW, 80); c.set_source_rgba(1, 1, 1, 0.95); c.fill(); c.rectangle(0, 77, FW, 3); c.set_source_rgb(*GOLD); c.fill()
        x = 34 + text('OSMON', 34, 52, 30, INK) + 16; c.rectangle(x, 24, 2, 32); c.set_source_rgba(*INK, .2); c.fill(); text(X['show'], x + 18, 52, 26, BLUE, False)
        text(f"{X['run']} {run:%d.%m %H:%M} UTC", FW - 34, 52, 21, GREY, False, 'r')
        # the title panel: one title at a time; under it the time that the map shows (from the same clock)
        for i, s_ in enumerate(sc):
            ta = title_alpha(s_, t, i == 0)
            if ta <= 0.003: continue
            c.push_group(); rr(34, 96, 800, 100, 16); c.set_source_rgba(1, 1, 1, 0.94); c.fill(); rr(34, 96, 8, 100, 4); c.set_source_rgb(*GOLD); c.fill()
            text(s_['title'], 62, 140, 34, INK)
            lk = LAYER[s_['kind']]
            if lk == 'tp' and ivi is not None and IVF:
                a, b = P['IV'][ivi]; text(f"{X['acc']}: {fdate(lang, run + dt.timedelta(hours=a) + TZ)} — {fdate(lang, run + dt.timedelta(hours=b) + TZ)}", 62, 178, 22, GREY, False)
            elif lk:
                hh = clock(s_, t); k_ = min(range(len(steps)), key=lambda i_: abs(steps[i_] - hh)); vt = run + dt.timedelta(hours=steps[k_]) + TZ
                text(f"{X['step']}: {WD[lang][vt.weekday()]}, {fdate(lang, vt)}", 62, 178, 22, GREY, False)
            c.pop_group_to_source(); c.paint_with_alpha(ta)
        # the legends (top right), each with its layer's alpha, in one place
        lx, ly = FW - 34 - 640, 96
        def lbox(a, fn, hh=112):
            if a <= 0.01: return
            c.push_group(); rr(lx, ly, 640, hh, 16); c.set_source_rgba(1, 1, 1, 0.94); c.fill(); fn(); c.pop_group_to_source(); c.paint_with_alpha(a)
        def tbar(title, sub=None):
            text(title, lx + 22, ly + 32, 20, INK)
            for i, v in enumerate(range(-30, 32, 2)):
                rgb = LT[int(np.clip((v + 1 - tlo) / (thi - tlo) * 255, 0, 255))] / 255.0; c.rectangle(lx + 22 + i * 19, ly + 44, 19, 24); c.set_source_rgb(*rgb); c.fill()
            for v in (-30, -20, -10, 0, 10, 20, 30): text(f"{v}", lx + 22 + (v + 30) / 2 * 19 + 9.5, ly + 90, 18, INK, False, 'c')
            if sub: text(sub, lx + 618, ly + 32, 16, GREY, False, 'r')
        if 'msl' in L:
            def f_():
                text(X['iso'], lx + 22, ly + 34, 21, INK); halo('H', lx + 48, ly + 88, 40, (0.10, 0.36, 0.80), hw=5); text(X['hi'], lx + 80, ly + 82, 19, INK, False)
                halo('L', lx + 340, ly + 88, 40, (0.84, 0.16, 0.16), hw=5); text(X['lo'], lx + 372, ly + 82, 19, INK, False)
            lbox(L['msl'][0], f_)
        if 't850' in L: lbox(L['t850'][0], lambda: tbar(X['l850'], X['l850b']))
        if 't2' in L:
            def f_():
                tbar(X['lt']); w_ = text(X['zero'], lx + 618, ly + 132, 17, INK, False, 'r')
                c.set_source_rgba(0.05, 0.30, 0.65, 0.9); c.set_line_width(3); c.move_to(lx + 618 - w_ - 44, ly + 126); c.line_to(lx + 618 - w_ - 10, ly + 126); c.stroke()
            lbox(L['t2'][0], f_, 146)
        if 'upper' in L:
            def f_():
                text(X['ljet'], lx + 22, ly + 32, 20, INK)
                for i, v in enumerate(range(30, 82, 4)):
                    cc_ = LJ[int(min(255, (v + 2) / 80 * 255))]; c.rectangle(lx + 22 + i * 44, ly + 44, 44, 24); c.set_source_rgb(*(cc_[:3] / 255)); c.fill()
                    if v % 10 == 0: text(f"{v}", lx + 22 + i * 44, ly + 90, 18, INK, False, 'c')
                w_ = text(X['lz'], lx + 618, ly + 132, 17, INK, False, 'r')
                c.set_source_rgba(0.30, 0.18, 0.45, 0.9); c.set_line_width(2.4); c.move_to(lx + 618 - w_ - 44, ly + 126); c.line_to(lx + 618 - w_ - 10, ly + 126); c.stroke()
            lbox(L['upper'][0], f_, 146)
        if 'tp' in L:
            def f_():
                text(X['lp'], lx + 22, ly + 32, 20, INK)
                for row, (pal, nm) in enumerate(((RAIN, X['rain']), (MIX, X['mix']), (SNOW, X['snow']))):
                    text(nm, lx + 22, ly + 66 + row * 28, 18, INK, False)
                    for i, rgb in enumerate(pal): c.rectangle(lx + 210 + i * 51, ly + 48 + row * 28, 51, 24); c.set_source_rgb(*(np.array(rgb) / 255)); c.fill()
                for i, v in enumerate(PB): text(f"{v:g}", lx + 210 + i * 51, ly + 152, 17, INK, False, 'c')
                text(X['ph'] if MPH else X['pha'], lx + 618, ly + 176, 16, GREY, False, 'r')
            lbox(L['tp'][0], f_, 190)
        if 'tcc' in L:
            def f_():
                text(X['lc'], lx + 22, ly + 32, 20, INK)
                for i in range(20):
                    v = (i + 0.5) / 20; g_ = (1 - v ** 1.15 * 0.82) * np.array([0.55, 0.62, 0.55]) + v ** 1.15 * 0.82 * np.array([0.965, 0.973, 0.984])
                    c.rectangle(lx + 22 + i * 29, ly + 44, 29, 24); c.set_source_rgb(*g_); c.fill()
                for v in (0, 25, 50, 75, 100): text(f"{v}", lx + 22 + v / 100 * 580, ly + 90, 18, INK, False, 'c')
            lbox(L['tcc'][0], f_)
        # ---- the models chart and the summary card (they read the same days as the timeline) ----
        if s['kind'] == 'models':
            a2 = ramp(t, s['t0'] + 0.2, s['t0'] + 1.6) * (1 - ramp(t, s['t1'] - 1.4, s['t1']))
            if a2 > 0.01:
                c.push_group(); x0, y0, w, hh = 120, 220, FW - 240, 700; rr(x0, y0, w, hh, 20); c.set_source_rgba(1, 1, 1, .97); c.fill()
                text(X['tk'], x0 + 40, y0 + 54, 28, INK)
                cen = F['centres'].get('Toshkent', {}); E = (F.get('ens') or {}).get('centres', {}).get('Toshkent', {}); days = P['days']
                vals = [E[dd]['hi'][j] for dd in days if dd in E for j in (0, 2)] + [cen[m][dd]['hi'] for m in ('IFS', 'AIFS', 'GFS', 'IFS_prev') if m in cen for dd in days if dd in cen[m]]
                lo_, hi_ = math.floor(min(vals) - 2), math.ceil(max(vals) + 2); px0, px1, py0, py1 = x0 + 90, x0 + w - 300, y0 + 90, y0 + hh - 80
                Xp = lambda i: px0 + (px1 - px0) * i / max(1, len(days) - 1); Yp = lambda v: py1 - (py1 - py0) * (v - lo_) / (hi_ - lo_)
                for v in range(int(lo_), int(hi_) + 1, 2):
                    c.move_to(px0, Yp(v)); c.line_to(px1, Yp(v)); c.set_source_rgba(*GREY, .25 if v else .7); c.set_line_width(1); c.stroke(); text(f"{v}°", px0 - 14, Yp(v) + 6, 18, GREY, False, 'r')
                for i, dd in enumerate(days):
                    dte = dt.date.fromisoformat(dd); text(WD[lang][dte.weekday()], Xp(i), py1 + 32, 18, INK, False, 'c')
                ii = [i for i, dd in enumerate(days) if dd in E]
                if ii:
                    c.move_to(Xp(ii[0]), Yp(E[days[ii[0]]]['hi'][2]))
                    for i in ii: c.line_to(Xp(i), Yp(E[days[i]]['hi'][2]))
                    for i in ii[::-1]: c.line_to(Xp(i), Yp(E[days[i]]['hi'][0]))
                    c.close_path(); c.set_source_rgba(0.0, 0.46, 0.79, 0.18); c.fill()
                    for i in ii: (c.line_to if i != ii[0] else c.move_to)(Xp(i), Yp(E[days[i]]['hi'][1]))
                    c.set_source_rgb(*BLUE); c.set_line_width(4); c.stroke()
                LINES = [('IFS', (0.85, 0.47, 0.10), 'ECMWF IFS'), ('AIFS', (0.55, 0.25, 0.80), 'ECMWF AIFS'), ('GFS', (0.15, 0.60, 0.35), 'NOAA GFS'), ('IFS_prev', (0.45, 0.45, 0.45), X['prev'])]
                yy = py0
                for m, colr, nm in LINES:
                    if m not in cen: continue
                    jj = [i for i, dd in enumerate(days) if dd in cen[m]]
                    if m == 'IFS_prev': c.set_dash([8, 6])
                    for n_, i in enumerate(jj): (c.line_to if n_ else c.move_to)(Xp(i), Yp(cen[m][days[i]]['hi']))
                    c.set_source_rgb(*colr); c.set_line_width(2.8); c.stroke(); c.set_dash([])
                    c.move_to(px1 + 30, yy + 8); c.line_to(px1 + 64, yy + 8); c.set_source_rgb(*colr); c.set_line_width(3); c.stroke(); text(nm, px1 + 74, yy + 15, 19, INK, False); yy += 38
                if ii:
                    c.rectangle(px1 + 30, yy, 34, 16); c.set_source_rgba(0.0, 0.46, 0.79, 0.25); c.fill(); text(X['ens'], px1 + 74, yy + 15, 19, INK, False); yy += 38
                    c.move_to(px1 + 30, yy + 8); c.line_to(px1 + 64, yy + 8); c.set_source_rgb(*BLUE); c.set_line_width(4); c.stroke(); text(X['median'], px1 + 74, yy + 15, 19, INK, False)
                text(f"ECMWF IFS / AIFS {run:%d.%m %H} UTC · GFS {F['runs'].get('GFS', '')[5:16].replace('T', ' ')} UTC · ENS {F.get('ens', {}).get('members', 0)}", x0 + 40, y0 + hh - 26, 17, GREY, False)
                c.pop_group_to_source(); c.paint_with_alpha(a2)
        if s['kind'] == 'end':
            a2 = ramp(t, s['t0'] + 0.2, s['t0'] + 1.6)
            c.push_group(); x0, y0, w, hh = 240, 240, FW - 480, 600; rr(x0, y0, w, hh, 22); c.set_source_rgba(1, 1, 1, .97); c.fill(); rr(x0, y0, 10, hh, 5); c.set_source_rgb(*GOLD); c.fill()
            words = s['text'].split(' '); line = ''; yy = y0 + 80
            for wd_ in words:
                font(32, False)
                if c.text_extents(line + ' ' + wd_)[4] > w - 110: text(line, x0 + 55, yy, 32, INK, False); yy += 50; line = wd_
                else: line = (line + ' ' + wd_).strip()
            text(line, x0 + 55, yy, 32, INK, False); text(X['note'], x0 + 55, y0 + hh - 40, 18, GREY, False)
            c.pop_group_to_source(); c.paint_with_alpha(a2)
        # ---- the 7-day TV timeline (bottom): full weekday and date, a moving marker driven by the scene's clock ----
        days = P['days']; cw = (FW - 68 - 6 * 8) / 7; ty = FH - 112; th = 72
        for i, dd in enumerate(days[:7]):
            x0 = 34 + i * (cw + 8); rr(x0, ty, cw, th, 12); c.set_source_rgba(1, 1, 1, 0.93); c.fill()
            dte = dt.date.fromisoformat(dd); text(WD[lang][dte.weekday()], x0 + cw / 2, ty + 32, 22, INK, True, 'c'); text(fdate(lang, dte, False), x0 + cw / 2, ty + 58, 18, GREY, False, 'c')
        tx = lambda vt: 34 + min(7.0, max(0.0, (vt - P['day0']).total_seconds() / 86400)) * (cw + 8)
        for k, (a, j) in L.items():
            if k == 'tp' and ivi is not None:
                a0, b0 = P['IV'][ivi]; x1, x2 = tx(run + dt.timedelta(hours=a0) + TZ), tx(run + dt.timedelta(hours=b0) + TZ)
                c.rectangle(x1, ty - 4, x2 - x1, 4); c.set_source_rgba(*GOLD, a * iva); c.fill(); rr(x1, ty, x2 - x1, th, 6); c.set_source_rgba(*GOLD, 0.16 * a * iva); c.fill()
                continue
            vt = run + dt.timedelta(hours=clock(sc[j], t)) + TZ; xm = tx(vt)
            c.rectangle(xm - 2, ty - 6, 4, th + 6); c.set_source_rgba(*GOLD, a); c.fill()
            c.move_to(xm - 9, ty - 16); c.line_to(xm + 9, ty - 16); c.line_to(xm, ty - 5); c.close_path(); c.set_source_rgba(*GOLD, a); c.fill()
        # a scene whose clock starts the week again says so (2.6 s)
        if s['reset']:
            ra = ramp(t, s['t0'] + 0.1, s['t0'] + 0.6) * (1 - ramp(t, s['t0'] + 2.6, s['t0'] + 3.1))
            if ra > 0.01:
                vt = run + dt.timedelta(hours=s['clk'][0]) + TZ; msg = f"{X['reset']} · {WD[lang][vt.weekday()]}, {fdate(lang, vt)}"
                font(21, True); w_ = c.text_extents(msg)[4] + 44
                c.push_group(); rr(34, ty - 62, w_, 42, 12); c.set_source_rgba(1, 1, 1, 0.96); c.fill(); rr(34, ty - 62, 7, 42, 3); c.set_source_rgb(*GOLD); c.fill()
                text(msg, 56, ty - 34, 21, INK); c.pop_group_to_source(); c.paint_with_alpha(ra)
        if any(k in L for k in ('msl', 't850', 'upper', 't2', 'tcc')): text(X['smooth'], FW - 34, FH - 14, 15, GREY, False, 'r')
        text(X['note'], 34, FH - 14, 15, GREY, False)
        SF.flush(); del c, SF
        im = cv2.cvtColor(bgra, cv2.COLOR_BGRA2RGB)
        if peek: cv2.imwrite(str(out.parent / f"{out.stem}_{t:05.1f}.jpg"), im[..., ::-1], [cv2.IMWRITE_JPEG_QUALITY, 90]); continue
        ff.stdin.write(im.tobytes())
        if fi % 150 == 0: print('frame', fi, round(_t.time() - T0, 1), 's', flush=True)
    if ff:
        ff.stdin.close(); ff.wait()
        if ff.returncode == 0: out.with_suffix('.tmp.mp4').rename(out)
        else: sys.exit('ffmpeg failed')
    print('rendered', len(frames), 'frames in', round(_t.time() - T0, 1), 's')


def join(d, lang, out, partdir, P):
    parts = sorted(pathlib.Path(partdir).glob(f'part_{lang}_*.mp4'))
    lst = out.with_suffix('.txt'); lst.write_text(''.join(f"file '{p.resolve()}'\n" for p in parts))
    v = out.with_suffix('.v.mp4')
    subprocess.run(['ffmpeg', '-y', '-loglevel', 'error', '-f', 'concat', '-safe', '0', '-i', str(lst), '-c', 'copy', str(v)], check=True)
    inputs, filt = [], []
    for i, s in enumerate([s for s in P['sc'] if s['mp3']]):
        inputs += ['-i', s['mp3']]; ms = int((s['t0'] + 0.5) * 1000); filt.append(f"[{i + 1}:a]adelay={ms}|{ms}[a{i}]")
    na = len(filt)
    if na:
        mix = ';'.join(filt) + ';' + ''.join(f'[a{i}]' for i in range(na)) + f'amix=inputs={na}:normalize=0,loudnorm=I=-16:TP=-1.5,aresample=48000,apad[a]'
        cmd = ['ffmpeg', '-y', '-loglevel', 'error', '-i', str(v)] + inputs + ['-filter_complex', mix, '-map', '0:v', '-map', '[a]', '-c:v', 'copy', '-c:a', 'aac', '-b:a', '160k', '-shortest', '-movflags', '+faststart', str(out)]
    else: cmd = ['ffmpeg', '-y', '-loglevel', 'error', '-i', str(v), '-c:v', 'copy', '-movflags', '+faststart', str(out)]
    subprocess.run(cmd, check=True); v.unlink(); lst.unlink()
    print('film', out, round(P['total'], 1), 's', len(parts), 'parts')


def main():
    a = sys.argv; d = pathlib.Path(a[1]); lang = a[2]; out = pathlib.Path(a[3]); P = plan(d, lang)
    if '--plan' in a: write_plan(P, out.with_suffix('.plan.json'), lang); print('plan', lang, round(P['total'], 1), 's', [(s['id'], round(s['secs'], 1), s['reset']) for s in P['sc']]); return
    if '--join' in a: join(d, lang, out, a[a.index('--join') + 1], P); return
    if '--peek' in a: render(d, lang, out, [int(float(x) * FPS) for x in a[a.index('--peek') + 1].split(',')], P, peek=True); return
    i, n = (int(x) for x in a[a.index('--part') + 1].split('/')) if '--part' in a else (0, 1)
    f0, f1 = P['nf'] * i // n, P['nf'] * (i + 1) // n
    render(d, lang, out, range(f0, f1), P)


if __name__ == '__main__':
    main()
