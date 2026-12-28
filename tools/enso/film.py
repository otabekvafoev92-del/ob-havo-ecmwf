"""OSMON · El Niño, La Niña va Sibir antisikloni — the educational film v2 (animated).
  python3 tools/enso/film.py ENSODIR JANDIR LANG OUT.mp4 [--part i/n | --join PARTDIR | --peek t1,…]
ENSODIR: sst_now.npz, sst_nina.npz, sst_weeks.npz (NOAA OISST), weekly.json (NOAA CPC), facts.json, script.json, voice/, base/;
JANDIR: daily.npz (GEFS), jan.json. The ocean–atmosphere cross-section is a scheme and says so; everything else is data."""
import datetime as dt, json, math, pathlib, sys
import numpy as np, cv2
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / 'synoptic')); sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]))
from render import FW, FH, FPS, INK, GREY, GOLD, BLUE, WARM, WD, Cam
from film import camera, mp3len
from fx import Globe, Particles, Draw, centres, encoder, sample, grid_xy, ramp, seq, CY

TEAL = (0.05, 0.62, 0.52); VIOL = (0.27, 0.32, 0.86)
V = dict(intro=((200, 6, 400), (206, 4, 420)), walker=((200, 0, 420), (202, 0, 425)), now=((232, -2, 820), (234, -2, 850)), chart=((234, -2, 850), (235, -2, 860)),
         nina=((200, 0, 640), (202, 0, 660)), asia=((62, 37, 1100), (63, 37, 1140)), sh=((80, 45, 1000), (82, 45, 1030)), shjan=((82, 45, 1030), (83, 45, 1040)), end=((83, 45, 1040), (83, 45, 1045)))
MON = {'uz': ['yanvar', 'fevral', 'mart', 'aprel', 'may', 'iyun', 'iyul', 'avgust', 'sentabr', 'oktabr', 'noyabr', 'dekabr'], 'ru': ['января', 'февраля', 'марта', 'апреля', 'мая', 'июня', 'июля', 'августа', 'сентября', 'октября', 'ноября', 'декабря']}
X_ = {'uz': dict(show='El Niño va Sibir antisikloni', sst='Okean yuzasi harorati me’yordan farqi, °C', norm='Odatdagi holat', nino='El Niño', scheme='sxema', box='Niño-3.4 hududi',
                 strong='Kuchli El Niño', idx='Niño-3.4 nisbiy indeksi (noyabr)', prob='Kuchli yoki juda kuchli El Niño (yanvar–mart)', src='Manba: NOAA CPC, 10.12.2026', week='Niño-3.4 (haftalik)',
                 chart='Niño-3.4 · haftalik, °C (NOAA OISST, 1991–2020 me’yori)', fc=['Yanvar–mart: El Niño saqlanadi', 'Aprel–avgust: neytral holat', 'Iyul–sentabr: La Niña ehtimoli biroz yuqori'],
                 fct='Prognoz (NOAA CPC)', moist='Nam havo oqimi · 700 gPa', gpa='gPa', dec=['1–10-yanvar', '11–20-yanvar', '21–31-yanvar'],
                 shp='Antisiklon markazida bosim, gPa (GEFS)', shd='Sibir antisikloni markazida bosim, gPa', nrm='me’yor', data='Ma’lumotlar: NOAA OISST, NOAA CPC, NOAA GEFS · me’yor: NCEP/NCAR 1991–2020',
                 nina2010='La Niña · dekabr 2010', west='G‘arb · Indoneziya', east='Sharq · Janubiy Amerika', trade='passat shamollari', warm='iliq suv', cold_w='sovuq suv', rain='bulutlar, kuchli yomg‘ir',
                 thermo='termoklin', pr='Yog‘in, 11–20-yanvar, mm', date=lambda d: f"{d.day}-{MON['uz'][d.month - 1]}"),
      'ru': dict(show='Эль-Ниньо и сибирский антициклон', sst='Отклонение температуры поверхности океана от нормы, °C', norm='Обычное состояние', nino='Эль-Ниньо', scheme='схема', box='Район Ниньо-3.4',
                 strong='Сильное Эль-Ниньо', idx='Относительный индекс Ниньо-3.4 (ноябрь)', prob='Сильное или очень сильное Эль-Ниньо (январь–март)', src='Источник: NOAA CPC, 10.12.2026', week='Ниньо-3.4 (за неделю)',
                 chart='Ниньо-3.4 · по неделям, °C (NOAA OISST, норма 1991–2020)', fc=['Январь–март: Эль-Ниньо сохранится', 'Апрель–август: нейтральная фаза', 'Июль–сентябрь: Ла-Нинья немного вероятнее'],
                 fct='Прогноз (NOAA CPC)', moist='Влажный поток · 700 гПа', gpa='гПа', dec=['1–10 января', '11–20 января', '21–31 января'],
                 shp='Давление в центре антициклона, гПа (GEFS)', shd='Давление в центре сибирского антициклона, гПа', nrm='норма', data='Данные: NOAA OISST, NOAA CPC, NOAA GEFS · норма: NCEP/NCAR 1991–2020',
                 nina2010='Ла-Нинья · декабрь 2010', west='Запад · Индонезия', east='Восток · Южная Америка', trade='пассаты', warm='тёплая вода', cold_w='холодная вода', rain='облака, ливни',
                 thermo='термоклин', pr='Осадки, 11–20 января, мм', date=lambda d: f"{d.day} {MON['ru'][d.month - 1]}")}
SST_ST = [(-3, (30, 64, 175)), (-2, (59, 130, 246)), (-1, (147, 197, 253)), (0, (245, 245, 245)), (1, (254, 215, 170)), (2, (251, 146, 60)), (3, (234, 88, 12)), (4, (185, 28, 28)), (5, (127, 29, 29))]
LAYER = dict(intro='weeks', walker='sst', now='sst', chart='sst', nina='nina', asia='asia', sh='sh', shjan='msl', end=None)
PRB = [5, 10, 20, 40, 60]; PRC = [(165, 243, 252), (34, 211, 238), (8, 145, 178), (37, 99, 235), (91, 33, 182)]


def scol(v):
    for (a, ca), (b, cb) in zip(SST_ST, SST_ST[1:]):
        if a <= v <= b: f = (v - a) / (b - a); return np.array([ca[i] + (cb[i] - ca[i]) * f for i in range(3)], np.float32)
    return np.array(SST_ST[0][1] if v < 0 else SST_ST[-1][1], np.float32)
LUT = np.array([scol(-3 + i * 0.05) for i in range(161)], np.float32)


def shday(sj, tt): return min(29.99, max(0.0, (tt - sj['t0'] - 0.8) / (sj['secs'] - 1.6) * 30))


def plan(d, lang):
    S = json.load(open(d / 'script.json'))['scenes']; sc = []; t0 = 0.0
    for s in S:
        mp3 = d / 'voice' / f"{lang}_{s['id']}.mp3"; dur = mp3len(mp3); secs = max(7.0, dur + 2.6)
        if s['kind'] == 'sh': secs = max(secs, 24.0)
        sc.append(dict(s, title=s['title_' + lang], text=s[lang], dur=dur, secs=secs, t0=t0, t1=t0 + secs, mp3=str(mp3) if mp3.exists() else None)); t0 += secs
    keys = [(0.0, V['intro'][0])]
    for i, s in enumerate(sc):
        v0, v1 = V[s['kind']]
        if i: keys.append((s['t0'] + min(3.6, 0.5 * s['secs']), v0))
        keys.append((s['t1'] if i < len(sc) - 1 else t0, v1))
    return dict(sc=sc, total=t0, keys=keys, nf=int(round(t0 * FPS)))


def cross_section(D, X, ts, secs, a):
    """the scheme: a vertical section along the equator — the ocean's warm layer and thermocline, the trade winds, the rising air and
    its rain clouds; normal → El Niño in the second half (labelled as a scheme)"""
    c = D.c; x0, y0, w, hh = 110, 200, FW - 220, 640; h = ramp(ts, 0.45 * secs, 0.45 * secs + 2.5)
    c.push_group(); D.panel(x0, y0, w, hh, 1.0, accent=None)
    sea = y0 + 330; X0, X1 = x0 + 40, x0 + w - 40
    th = lambda u: sea + (40 + 170 * (1 - u)) * (1 - h) + (95 - 15 * u) * h   # the thermocline below the sea surface: tilted normally, flat in El Niño
    for top_fill, col in ((True, (0.93, 0.45, 0.20, 0.85)), (False, (0.25, 0.48, 0.85, 0.85))):
        c.move_to(X0, sea if top_fill else th(0))
        if top_fill: c.line_to(X0, th(0))
        for i in range(101): u = i / 100; c.line_to(X0 + (X1 - X0) * u, th(u))
        if top_fill: c.line_to(X1, sea)
        else: c.line_to(X1, y0 + hh - 30); c.line_to(X0, y0 + hh - 30)
        c.close_path(); c.set_source_rgba(*col); c.fill()
    c.move_to(X0, th(0))
    for i in range(101): u = i / 100; c.line_to(X0 + (X1 - X0) * u, th(u))
    c.set_source_rgb(1, 1, 1); c.set_line_width(3); c.set_dash([10, 7]); c.stroke(); c.set_dash([])
    D.halo(X['thermo'], X0 + (X1 - X0) * 0.55, th(0.55) + 28, 22, INK); D.halo(X['warm'], X0 + (X1 - X0) * (0.18 + 0.4 * h), sea + 40, 26, (0.55, 0.15, 0.05)); D.halo(X['cold_w'], X0 + (X1 - X0) * 0.8, y0 + hh - 60, 24, (0.05, 0.2, 0.55))
    cx = X0 + (X1 - X0) * (0.33 + 0.30 * h); rw = (X1 - X0) * (0.30 - 0.08 * h); top = y0 + 110; sp = 1 - 0.55 * h
    for n_ in range(26):   # the circulation cell: rising over the warm water, flowing aloft, sinking, and back along the surface
        ph = (n_ / 26 + ts * 0.12 * sp) % 1.0; ang = -2 * math.pi * ph
        px = cx + rw * math.cos(ang); py = (top + sea - 20) / 2 + (sea - 20 - top) / 2 * math.sin(ang)
        c.new_path(); c.arc(px, py, 7, 0, 6.283); c.set_source_rgba(1, 1, 1, 0.95); c.fill_preserve(); c.set_source_rgba(0.10, 0.36, 0.80, 0.9); c.set_line_width(2.5); c.stroke()
    for k_ in range(3):
        bx = cx - rw + 40 + k_ * 34; c.new_path(); c.arc(bx, top + 10 - k_ * 6, 34 - k_ * 4, 0, 6.283); c.set_source_rgba(0.95, 0.96, 0.98, 0.95); c.fill_preserve(); c.set_source_rgba(0.5, 0.55, 0.65, 0.7); c.set_line_width(2); c.stroke()
    D.halo(X['rain'], cx - rw + 80, top - 42, 22, INK)
    tw = 1 - 0.7 * h
    if tw > 0.05:
        y = sea - 40; xa, xb = X1 - 60, X1 - 60 - 520 * tw; c.move_to(xa, y); c.line_to(xb, y); c.set_source_rgb(0.10, 0.36, 0.80); c.set_line_width(10 * tw + 2); c.stroke()
        c.move_to(xb - 26, y); c.line_to(xb + 4, y - 16); c.line_to(xb + 4, y + 16); c.close_path(); c.fill(); D.halo(X['trade'], (xa + xb) / 2, y - 22, 22, (0.10, 0.36, 0.80))
    D.text(X['west'], X0, y0 + hh - 6, 18, INK, False); D.text(X['east'], X1, y0 + hh - 6, 18, INK, False, 'r')
    D.text((X['norm'] if h < 0.5 else X['nino']) + '  ·  ' + X['scheme'], x0 + 40, y0 + 46, 30, (0.80, 0.20, 0.10) if h >= 0.5 else INK)
    c.pop_group_to_source(); c.paint_with_alpha(a)


def render(d, jd, lang, out, frames, P, peek=False):
    X = X_[lang]; sc = P['sc']; F = json.load(open(d / 'facts.json')); W = json.load(open(d / 'weekly.json')); jan = json.load(open(jd / 'jan.json')); DEC = {R['k']: R for R in jan['decades']}
    SN = np.load(d / 'sst_now.npz'); SA = np.nan_to_num(SN['anom'].astype(np.float32), nan=-99); SNI = np.nan_to_num(np.load(d / 'sst_nina.npz')['anom'].astype(np.float32), nan=-99); sday = str(SN['day'])
    SW = np.load(d / 'sst_weeks.npz') if (d / 'sst_weeks.npz').exists() else None
    WK = np.nan_to_num(SW['anom'].astype(np.float32), nan=-99) if SW is not None else None; WKD = [dt.date.fromisoformat(x) for x in SW['dates']] if SW is not None else []
    wkv = {dt.datetime.strptime(r['week'].title(), '%d%b%Y').date(): r['nino34'] for r in W}
    Dy = np.load(jd / 'daily.npz'); days = [dt.date.fromisoformat(x) for x in Dy['days']]; GR = (float(Dy['lat'][0]), -0.5, float(Dy['lon'][0]), 0.5)
    f = {k: Dy[k].astype(np.float32) for k in ('msl', 'u850', 'v850', 't850', 'u700', 'v700', 'tp')}; jan_i = [i for i, x in enumerate(days) if x.year == 2027 and x.month == 1]
    MSL = {}
    for k, (a, b) in {1: (1, 10), 2: (11, 20), 3: (21, 31)}.items():
        ii = [i for i, x in enumerate(days) if x.year == 2027 and x.month == 1 and a <= x.day <= b]
        if ii: MSL[k] = f['msl'][ii].mean(0)
    wet = [days.index(dt.date.fromisoformat(x)) for x in DEC.get(2, {}).get('wet_days', [])] or jan_i[10:20]
    U7, V7 = f['u700'][wet].mean(0), f['v700'][wet].mean(0); P2 = f['tp'][jan_i[10:20]].sum(0); MO = jan.get('month', [])
    def day_field(name, p):
        q = p - 0.5; i0 = int(math.floor(q)); w = q - i0; a = jan_i[max(0, min(len(jan_i) - 1, i0))]; b = jan_i[max(0, min(len(jan_i) - 1, i0 + 1))]; return f[name][a] * (1 - w) + f[name][b] * w
    SHS = [round(r['sh']) for r in MO]   # the daily centre from the analysis (the same detection as the map)
    def weekpos(sj, tt): return min(len(WKD) - 1.0, max(0.0, (tt - sj['t0'] - 1.0) / (0.8 * sj['secs']) * (len(WKD) - 1)))
    G = Globe(d / 'base'); cam_at = camera(P['keys']); PS = {}; ff = None if peek else encoder(out)
    import time as _t; T0 = _t.time()
    for fi in frames:
        t = fi / FPS; si = max(i for i, s in enumerate(sc) if s['t0'] <= t + 1e-9); s = sc[si]
        lo0, la0, R_ = cam_at(t); C = Cam(lo0, la0, R_, cy=CY); ok, base, lon, lat = G.ground(C); img = base.copy()
        Wt = {si: 1.0}
        if si + 1 < len(sc) and t > s['t1'] - 0.6: r = ramp(t, s['t1'] - 0.6, s['t1'] + 0.6); Wt = {si: 1 - r, si + 1: r}
        elif si > 0 and t < s['t0'] + 0.6: r = ramp(t, s['t0'] - 0.6, s['t0'] + 0.6); Wt = {si - 1: 1 - r, si: r}
        L = {}
        for j, a in Wt.items():
            lk = LAYER[sc[j]['kind']]
            if lk: L[lk] = (min(1.0, L.get(lk, (0, j))[0] + a), j)
        def paint(A, a):
            nonlocal img
            m = (A > -50) & ok; al = (0.8 * a * m)[..., None]; img = img * (1 - al) + LUT[np.clip(((A + 3) / 0.05).astype(int), 0, 160)] * al
        fx_ = (np.mod(lon, 360) / 0.5 - 0.5).astype(np.float32); fy_ = ((89.75 - lat) / 0.5).astype(np.float32)
        if 'weeks' in L and WK is not None:
            q = weekpos(sc[L['weeks'][1]], t); i0 = int(q); w = q - i0; A = WK[i0] * (1 - w) + WK[min(i0 + 1, len(WK) - 1)] * w   # weekly maps blended only for smooth motion
            gx = ((np.mod(lon, 360) - 100.25) / 0.5).astype(np.float32); gy = ((39.75 - lat) / 0.5).astype(np.float32)
            paint(cv2.remap(A, gx, gy, cv2.INTER_LINEAR, borderMode=cv2.BORDER_CONSTANT, borderValue=-99), L['weeks'][0])
        if 'sst' in L: paint(cv2.remap(SA, fx_, fy_, cv2.INTER_LINEAR, borderMode=cv2.BORDER_WRAP), L['sst'][0])
        if 'nina' in L: paint(cv2.remap(SNI, fx_, fy_, cv2.INTER_LINEAR, borderMode=cv2.BORDER_WRAP), L['nina'][0])
        gx, gy = grid_xy(lon, lat, *GR); inb = ok & (gx >= 0) & (gx <= f['msl'].shape[2] - 1) & (gy >= 0) & (gy <= f['msl'].shape[1] - 1)
        if 'asia' in L:
            A = cv2.remap(P2, gx, gy, cv2.INTER_LINEAR); ib = np.digitize(A, PRB) - 1; m = (ib >= 0) & inb
            al = (0.72 * L['asia'][0] * m)[..., None]; img = img * (1 - al) + np.array(PRC, np.float32)[np.clip(ib, 0, 4)] * al
        for j, a in Wt.items():
            if sc[j]['kind'] in ('chart', 'end', 'walker'): img = img * (1 - 0.5 * a) + 255 * 0.5 * a
        img = np.clip(img, 0, 255).astype(np.uint8); bgra = cv2.cvtColor(img, cv2.COLOR_RGB2BGRA)
        for lk in ('asia', 'sh'):   # particles: the moist 700 hPa flow (asia), the 850 hPa air around the anticyclone day by day (sh)
            if lk not in L: continue
            a, j = L[lk]; sj = sc[j]; f0 = int(round(sj['t0'] * FPS))
            if PS.get('j') != j or PS['f'] > fi: PS.clear(); PS.update(j=j, p=Particles(4500 if lk == 'asia' else 5200, (30, 80, 25, 50) if lk == 'asia' else (45, 125, 30, 65), 7 + j), f=f0 - 30)
            while PS['f'] < fi:
                PS['f'] += 1; tt = PS['f'] / FPS; Ct = Cam(*cam_at(tt), cy=CY); dr = fi - PS['f'] < 36
                if lk == 'asia':
                    PS['p'].step(Ct, lambda x, y: sample(U7, x, y, *GR), lambda x, y: sample(V7, x, y, *GR), lambda x, y: [(0.04, 0.75, 0.62, 0.95)] * len(x), 900.0, draw=dr)
                else:
                    p = shday(sj, tt); U_, V_, T8 = day_field('u850', p), day_field('v850', p), day_field('t850', p)
                    def colf(x, y, T8=T8):
                        tv = sample(T8, x, y, *GR); return [(0.30, 0.40, 1.0, 0.95) if v_ <= -12 else (0.55, 0.70, 1.0, 0.85) if v_ <= -4 else (1, 1, 1, 0.7) for v_ in tv]
                    PS['p'].step(Ct, lambda x, y: sample(U_, x, y, *GR), lambda x, y: sample(V_, x, y, *GR), colf, 30 * 86400 / (sj['secs'] * FPS) * 0.35, draw=dr)
            PS['p'].over(bgra, a)
        D = Draw(bgra, C); c = D.c; D.borders(G, 0.0)
        for j, a in Wt.items():
            sj = sc[j]; ts = t - sj['t0']; k = sj['kind']
            if k in ('now', 'chart') and a > 0.01:
                pulse = 0.6 + 0.4 * math.sin(ts * 3.0) if k == 'now' else 1.0
                D.poly([(190, -5), (240, -5), (240, 5), (190, 5), (190, -5)], (0.1, 0.1, 0.1, 0.9 * a * pulse), 3)
                xs, ys, vs = C.fwd([215], [7.5])
                if vs[0]: D.halo(X['box'], xs[0], ys[0], 24, INK, a)
            if k == 'sh' and a > 0.01:
                p = shday(sj, t); M = day_field('msl', p); D.isobars(M, *GR, a)
                for lon_, lat_, pv, dep in [x for x in centres(M, *GR, (45, 120, 38, 66), 'H', depth=3.0) if not (70 <= x[0] <= 106 and x[1] <= 41)][:1]:
                    xs, ys, vs = C.fwd([lon_], [lat_])
                    if vs[0]: D.halo('H', xs[0], ys[0] + 22, 72, (0.10, 0.36, 0.80), a, hw=9); D.halo(f"{SHS[min(len(SHS) - 1, int(p))]} {X['gpa']}", xs[0], ys[0] + 56, 28, INK, a, hw=7)
            if k == 'shjan' and a > 0.01:
                dk = min(3, 1 + int(3 * ts / sj['secs'])); ph = (ts * 3 / sj['secs']) % 1; da = a * (ramp(ph, 0, 0.1) if dk > 1 else 1) * (1 - ramp(ph, 0.9, 1.0) if dk < 3 else 1)
                if dk in MSL:
                    D.isobars(MSL[dk], *GR, da); Hh = DEC[dk]['high']; xs, ys, vs = C.fwd([Hh['lon']], [Hh['lat']])
                    if vs[0]: D.halo('H', xs[0], ys[0] + 22, 72, (0.10, 0.36, 0.80), da, hw=9); D.halo(f"{(DEC[dk].get('sh_daily_mean') or Hh['p']):.0f} {X['gpa']}", xs[0], ys[0] + 56, 26, INK, da, hw=6)
                    if DEC[dk].get('cold_from_high'): D.arrow(DEC[dk]['cold_path'], VIOL, da)
                    D.halo(X['dec'][dk - 1], FW / 2 - 300, FH - 120, 34, INK, da)
        c.rectangle(0, 0, FW, 80); c.set_source_rgba(1, 1, 1, 0.95); c.fill(); c.rectangle(0, 77, FW, 3); c.set_source_rgb(*GOLD); c.fill()
        x = 34 + D.text('OSMON', 34, 52, 30, INK) + 16; c.rectangle(x, 24, 2, 32); c.set_source_rgba(*INK, .2); c.fill(); D.text(X['show'], x + 18, 52, 26, BLUE, False)
        for i, s_ in enumerate(sc):
            ta = ramp(t, s_['t0'] + (0.3 if i == 0 else 0.1), s_['t0'] + (1.0 if i == 0 else 0.7)) * (1 - ramp(t, s_['t1'] - 0.7, s_['t1'] - 0.1))
            if ta <= 0.003: continue
            c.push_group(); D.panel(34, 96, 820, 70, 1.0); D.text(s_['title'], 62, 142, 34, INK); c.pop_group_to_source(); c.paint_with_alpha(ta)
        lx, ly = FW - 34 - 640, 96
        for lk in ('weeks', 'sst', 'nina'):
            if lk not in L or (lk == 'weeks' and not WKD): continue
            a = seq(L[lk][0])
            if a <= 0.01: continue
            if lk == 'weeks' and WKD: q = weekpos(sc[L['weeks'][1]], t); sub = X['date'](WKD[int(round(q))]) + f" {WKD[int(round(q))].year}"
            else: sub = X['date'](dt.date.fromisoformat(sday)) + ' 2026' if lk == 'sst' else X['nina2010']
            c.push_group(); D.panel(lx, ly, 640, 120, 1.0, accent=None); D.text(X['sst'], lx + 22, ly + 32, 18, INK)
            for i in range(80): c.rectangle(lx + 22 + i * 7.4, ly + 44, 7.5, 24); c.set_source_rgb(*(scol(-3 + i * 0.1) / 255)); c.fill()
            for v in range(-3, 6): D.text(f"{v:+d}".replace('+0', '0').replace('-', '−'), lx + 22 + (v + 3) * 74, ly + 90, 17, INK, False, 'c')
            D.text(sub, lx + 618, ly + 112, 16, GREY, False, 'r'); c.pop_group_to_source(); c.paint_with_alpha(a)
        for j, a in Wt.items():
            sj = sc[j]; a = seq(a); k = sj['kind']; ts = t - sj['t0']
            if a <= 0.01: continue
            if k == 'intro' and WKD:
                q = weekpos(sj, t); wd_ = WKD[int(round(q))]; near = min(wkv, key=lambda x: abs((x - wd_).days)); v = wkv[near]
                c.push_group(); D.panel(34, FH - 250, 560, 160, 1.0, accent=WARM); D.text(X['date'](wd_) + f" {wd_.year}", 62, FH - 196, 40, INK); D.text(X['week'], 62, FH - 156, 22, GREY, False)
                D.text(f"{v:+.1f} °C".replace('.', ',').replace('-', '−'), 330, FH - 150, 40, (0.80, 0.20, 0.10) if v >= 0.5 else BLUE if v <= -0.5 else INK); c.pop_group_to_source(); c.paint_with_alpha(a)
            if k == 'walker': cross_section(D, X, ts, sj['secs'], a)
            if k == 'now':
                x0, y0, w, hh = FW - 34 - 600, 250, 600, 430; c.push_group(); D.panel(x0, y0, w, hh, 1.0, accent=WARM)
                D.text(X['strong'], x0 + 40, y0 + 66, 40, (0.80, 0.20, 0.10)); D.text(X['idx'], x0 + 40, y0 + 130, 21, GREY, False); D.text(f"+{2.3 * ramp(ts, 1.0, 3.0):.1f} °C".replace('.', ','), x0 + 40, y0 + 186, 50, INK)
                D.text(X['prob'], x0 + 40, y0 + 246, 21, GREY, False); D.text(f"> {round(81 * ramp(ts, 2.0, 4.0))} %", x0 + 40, y0 + 302, 50, INK)
                bw = w - 80; c.rectangle(x0 + 40, y0 + 330, bw, 14); c.set_source_rgba(*GREY, 0.2); c.fill(); c.rectangle(x0 + 40, y0 + 330, bw * 0.81 * ramp(ts, 2.0, 4.0), 14); c.set_source_rgb(0.80, 0.20, 0.10); c.fill()
                D.text(X['src'], x0 + 40, y0 + hh - 30, 18, GREY, False); c.pop_group_to_source(); c.paint_with_alpha(a)
            if k == 'chart':
                x0, y0, w, hh = 110, 200, FW - 220, 700; c.push_group(); D.panel(x0, y0, w, hh, 1.0, accent=None); D.text(X['chart'], x0 + 40, y0 + 52, 26, INK)
                vals = [r['nino34'] for r in W]; n = len(vals); px0, px1, py0, py1 = x0 + 90, x0 + w - 50, y0 + 100, y0 + hh - 70
                lo_, hi_ = -3.0, 4.0; Xp = lambda i: px0 + (px1 - px0) * i / (n - 1); Yp = lambda v: py1 - (py1 - py0) * (v - lo_) / (hi_ - lo_)
                for v in range(-3, 5):
                    c.move_to(px0, Yp(v)); c.line_to(px1, Yp(v)); c.set_source_rgba(*GREY, 0.7 if v == 0 else 0.2); c.set_line_width(1.5 if v == 0 else 1); c.stroke(); D.text(f"{v:+d}".replace('+0', '0').replace('-', '−'), px0 - 14, Yp(v) + 6, 18, GREY, False, 'r')
                g_ = ramp(ts, 0.8, 0.8 + 0.55 * sj['secs']); m_ = max(2, int(g_ * n))
                for i in range(m_):
                    v = vals[i]; c.rectangle(Xp(i), Yp(max(v, 0)), max(1.0, (px1 - px0) / n), abs(Yp(v) - Yp(0))); c.set_source_rgba(*((0.85, 0.30, 0.15) if v > 0 else (0.20, 0.45, 0.85)), 0.85); c.fill()
                y0s = int(W[0]['week'][-4:])
                for y in range(y0s + (4 - y0s % 4) % 4, int(W[-1]['week'][-4:]) + 1, 4):
                    i = next((i for i, r in enumerate(W) if int(r['week'][-4:]) == y), None)
                    if i is not None: D.text(str(y), Xp(i), py1 + 30, 17, GREY, False, 'c')
                for tp in F['top'][:3]:
                    i = next((i for i, r in enumerate(W) if r['week'] == tp['week']), None)
                    if i is not None and i < m_: D.halo(f"{tp['season']}–{str(tp['season'] + 1)[-2:]} · {tp['max']:+.1f}°".replace('.', ','), Xp(i), Yp(tp['max']) - 14, 20, INK, ramp(ts, 0.8 + 0.55 * sj['secs'] * i / n, 1.4 + 0.55 * sj['secs'] * i / n))
                c.pop_group_to_source(); c.paint_with_alpha(a)
            if k == 'nina':
                x0, y0, w, hh = FW - 34 - 620, 250, 620, 360; c.push_group(); D.panel(x0, y0, w, hh, 1.0, accent=BLUE); D.text(X['fct'], x0 + 40, y0 + 60, 30, INK)
                for n_, (line, col) in enumerate(zip(X['fc'], ((0.80, 0.20, 0.10), GREY, BLUE))):
                    la_ = ramp(ts, 2.0 + 1.2 * n_, 2.8 + 1.2 * n_); c.new_path(); c.arc(x0 + 52, y0 + 122 + n_ * 70, 11, 0, 6.283); c.set_source_rgba(*col, la_); c.fill(); D.text(line, x0 + 78, y0 + 130 + n_ * 70, 25, INK, False, 'l', la_)
                D.text(X['src'], x0 + 40, y0 + hh - 30, 18, GREY, False); c.pop_group_to_source(); c.paint_with_alpha(a)
            if k == 'asia':
                c.push_group(); D.panel(lx, ly, 640, 130, 1.0, accent=None); D.text(X['pr'], lx + 22, ly + 30, 19, INK)
                for i, (v, rgb) in enumerate(zip(PRB, PRC)): c.rectangle(lx + 22 + i * 110, ly + 42, 110, 24); c.set_source_rgb(*(np.array(rgb) / 255)); c.fill(); D.text(str(v), lx + 22 + i * 110, ly + 90, 17, INK, False, 'c')
                c.move_to(lx + 22, ly + 114); c.line_to(lx + 60, ly + 114); c.set_source_rgb(0.04, 0.75, 0.62); c.set_line_width(4); c.stroke(); D.text(X['moist'], lx + 70, ly + 120, 17, INK, False)
                c.pop_group_to_source(); c.paint_with_alpha(a)
            if k == 'sh' and MO:
                p = shday(sj, t); n = len(SHS); x0, y0, w, hh = FW - 34 - 640, 250, 640, 420; c.push_group(); D.panel(x0, y0, w, hh, 1.0, accent=None); D.text(X['shd'], x0 + 24, y0 + 40, 19, INK)
                vals = SHS; nrm = F.get('sh_normal'); lo_, hi_ = math.floor(min(vals + ([nrm] if nrm else [])) - 2), math.ceil(max(vals) + 2)
                px0, px1, py0, py1 = x0 + 70, x0 + w - 30, y0 + 70, y0 + hh - 60; Xp = lambda i: px0 + (px1 - px0) * i / (n - 1); Yp = lambda v: py1 - (py1 - py0) * (v - lo_) / (hi_ - lo_)
                for v in range(lo_ - lo_ % 4 + 4, hi_ + 1, 4): c.move_to(px0, Yp(v)); c.line_to(px1, Yp(v)); c.set_source_rgba(*GREY, 0.2); c.set_line_width(1); c.stroke(); D.text(str(v), px0 - 10, Yp(v) + 6, 15, GREY, False, 'r')
                for i in range(0, n, 5): D.text(str(i + 1), Xp(i), py1 + 26, 15, GREY, False, 'c')
                if nrm: c.set_dash([8, 6]); c.move_to(px0, Yp(nrm)); c.line_to(px1, Yp(nrm)); c.set_source_rgb(*WARM); c.set_line_width(2.5); c.stroke(); c.set_dash([]); D.text(f"{X['nrm']} {nrm:.0f}", px1, Yp(nrm) - 8, 16, WARM, True, 'r')
                m_ = min(n - 1, p - 0.5); pts = [(Xp(i), Yp(vals[i])) for i in range(n) if i <= m_]
                if len(pts) > 1:
                    c.move_to(*pts[0])
                    for q in pts[1:]: c.line_to(*q)
                    c.set_source_rgb(0.10, 0.36, 0.80); c.set_line_width(4); c.stroke()
                if pts: c.new_path(); c.arc(*pts[-1], 8, 0, 6.283); c.set_source_rgb(0.10, 0.36, 0.80); c.fill()
                c.pop_group_to_source(); c.paint_with_alpha(a)
                dd = dt.date(2027, 1, 1) + dt.timedelta(days=int(min(p, n - 0.01))); c.push_group(); D.panel(34, FH - 250, 520, 150, 1.0)
                D.text(X['date'](dd), 62, FH - 196, 42, INK); D.text(WD[lang][dd.weekday()], 62, FH - 156, 26, BLUE, False)
                D.text(f"{SHS[min(n - 1, int(p))]} {X['gpa']}", 330, FH - 196, 36, (0.10, 0.36, 0.80)); c.pop_group_to_source(); c.paint_with_alpha(a)
            if k == 'shjan':
                x0, y0, w, hh = FW - 34 - 560, 250, 560, 470; c.push_group(); D.panel(x0, y0, w, hh, 1.0, accent=None); D.text(X['shp'], x0 + 30, y0 + 50, 21, INK)
                ps = [DEC[q].get('sh_daily_mean') or DEC[q]['high']['p'] for q in (1, 2, 3) if q in DEC]; nrm = F.get('sh_normal'); lo_, hi_ = 1025, 1052; Yb = lambda v: y0 + hh - 80 - (hh - 160) * (v - lo_) / (hi_ - lo_)
                for q, p_ in enumerate(ps):
                    xb = x0 + 70 + q * 160; on = min(3, 1 + int(3 * ts / sj['secs'])) == q + 1; g_ = ramp(ts, 0.5 + 0.4 * q, 1.5 + 0.4 * q); top = lo_ + (p_ - lo_) * g_
                    c.rectangle(xb, Yb(top), 100, Yb(lo_) - Yb(top)); c.set_source_rgba(*((0.10, 0.36, 0.80) if on else (0.60, 0.70, 0.88))); c.fill()
                    D.text(f"{top:.0f}", xb + 50, Yb(top) - 12, 28, INK, True, 'c'); D.text(X['dec'][q], xb + 50, y0 + hh - 44, 18, INK, False, 'c')
                if nrm: c.set_dash([8, 6]); c.move_to(x0 + 50, Yb(nrm)); c.line_to(x0 + w - 30, Yb(nrm)); c.set_source_rgb(*WARM); c.set_line_width(3); c.stroke(); c.set_dash([]); D.text(f"{X['nrm']} {nrm:.0f}", x0 + w - 30, Yb(nrm) - 10, 19, WARM, True, 'r')
                c.pop_group_to_source(); c.paint_with_alpha(a)
            if k == 'end':
                x0, y0, w, hh = 260, 260, FW - 520, 500; c.push_group(); D.panel(x0, y0, w, hh, 1.0); words = sj['text'].split(' '); line = ''; yy = y0 + 90
                for wd_ in words:
                    if D.width(line + ' ' + wd_, 34, False) > w - 110: D.text(line, x0 + 55, yy, 34, INK, False); yy += 54; line = wd_
                    else: line = (line + ' ' + wd_).strip()
                D.text(line, x0 + 55, yy, 34, INK, False); c.pop_group_to_source(); c.paint_with_alpha(a)
        D.text(X['data'], 34, FH - 18, 17, GREY, False)
        D.done(); im = cv2.cvtColor(bgra, cv2.COLOR_BGRA2RGB)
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
