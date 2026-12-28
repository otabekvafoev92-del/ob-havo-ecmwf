"""OSMON · Yanvar prognozi — the film: the January decades with arrows (where the moist air and the cold air come from).
  python3 tools/jan/film.py DIR LANG OUT.mp4 [--part i/n | --join PARTDIR | --peek t1,t2,…]
DIR: daily.npz, normals.npz, jan.json, script.json, voice/<lang>_<scene>.mp3, base/ (textures, Osmon borders).
The approved engine: one continuous camera (Hermite spline), mip-mapped relief, sequential titles. Every value drawn is from jan.json or
the model / normal arrays; the arrows are the computed trajectories (not drawn by hand)."""
import datetime as dt, json, math, pathlib, subprocess, sys
import numpy as np, cv2
import cairocffi as cairo
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / 'synoptic'))
from render import FW, FH, FPS, INK, GREY, GOLD, BLUE, WARM, YEL, CENTRES, Cam, q5
from film import camera, mp3len
from motion_demo import RU

CY = FH / 2 + 20
V = dict(globe=(40.0, 30.0, 380), circ=(68.0, 45.5, 1000), circ2=(68.5, 45.5, 1040), uz=(70.6, 41.2, 3300))
TEAL = (0.05, 0.62, 0.52); VIOL = (0.27, 0.32, 0.86)
X_ = {'uz': dict(show='Yanvar prognozi', dec=['1–10-yanvar', '11–20-yanvar', '21–31-yanvar'], moist='Nam havo', cold='Sovuq havo', sib='Sibir antisikloni',
                 iso='Izobarlar: dekada o‘rtachasi, har 4 gPa', ta='Harorat me’yordan farqi, °C · o‘rtacha sutkalik', temp='Harorat', pr='Yog‘ingarchilik', conf='Ishonchlilik',
                 tk='Toshkent', day='kunduzi', night='kechasi', norm='me’yorning', models='Modellar', src='Ma’lumotlar: NOAA GEFS (35 kun), ECMWF ansambli · me’yor 1991–2020: NOAA CPC',
                 note='Taxminiy uzoq muddatli prognoz. O‘zgidrometning rasmiy prognozi hisoblanmaydi.', gpa='gPa', vs='me’yordan', tab=['Dekada', 'Harorat', 'Toshkent', 'Yog‘in', 'Ishonchlilik']),
      'ru': dict(show='Прогноз на январь', dec=['1–10 января', '11–20 января', '21–31 января'], moist='Влажный воздух', cold='Холодный воздух', sib='Сибирский антициклон',
                 iso='Изобары: среднее за декаду, через 4 гПа', ta='Отклонение от нормы, °C · среднесуточная', temp='Температура', pr='Осадки', conf='Надёжность',
                 tk='Ташкент', day='днём', night='ночью', norm='от нормы', models='Модели', src='Данные: NOAA GEFS (35 дней), ансамбль ECMWF · норма 1991–2020: NOAA CPC',
                 note='Ориентировочный долгосрочный прогноз. Не является официальным прогнозом Узгидромета.', gpa='гПа', vs='от нормы', tab=['Декада', 'Температура', 'Ташкент', 'Осадки', 'Надёжность'])}
sys.path.insert(0, str(pathlib.Path(__file__).parent))
from jtext import origin, tcat, pcat, CONF


def ramp(t, a, b): return q5((t - a) / max(1e-6, b - a))
def seq(a): return max(0.0, 2 * a - 1)   # a panel in a cross-fade: the old one leaves first, then the new one comes
def sg(v): r = round(v); return ('−' if r < 0 else '+' if r > 0 else '') + f"{abs(r)}°"
def sg1(v): return ('−' if v < -0.05 else '+' if v > 0.05 else '±') + f"{abs(v):.1f}".replace('.', ',') + '°'


def plan(d, lang):
    S = json.load(open(d / 'script.json'))['scenes']; sc = []; t0 = 0.0
    for s in S:
        mp3 = d / 'voice' / f"{lang}_{s['id']}.mp3"; dur = mp3len(mp3)
        secs = max(6.0, dur + (3.0 if s['kind'] in ('circ', 'intro') else 2.2))
        sc.append(dict(s, title=s['title_' + lang], text=s[lang], dur=dur, secs=secs, t0=t0, t1=t0 + secs, mp3=str(mp3) if mp3.exists() else None)); t0 += secs
    keys = [(0.0, V['globe'])]
    for i, s in enumerate(sc):
        v0, v1 = (V['circ'], V['circ2']) if s['kind'] in ('intro', 'circ', 'end') else (V['uz'], V['uz'])
        if s['kind'] == 'intro': keys.append((s['t0'] + 0.62 * s['secs'], v0)); keys.append((s['t1'], v1)); continue
        prev = sc[i - 1]['kind']; far = (prev == 'uz') != (s['kind'] == 'uz')
        keys.append((s['t0'] + (3.2 if far else 0.4 * s['secs']), v0)); keys.append((s['t1'] if i < len(sc) - 1 else t0, v1))
    return dict(sc=sc, total=t0, keys=keys, nf=int(round(t0 * FPS)))


def render(d, lang, out, frames, P, peek=False):
    X = X_[lang]; J = json.load(open(d / 'jan.json')); DEC = {R['k']: R for R in J['decades']}; sc = P['sc']
    Dy = np.load(d / 'daily.npz'); N = np.load(d / 'normals.npz'); la = Dy['lat'].astype(float); lo = Dy['lon'].astype(float); days = [dt.date.fromisoformat(x) for x in Dy['days']]
    MSL, TA = {}, {}
    for k, (a, b) in {1: (1, 10), 2: (11, 20), 3: (21, 31)}.items():
        ii = [i for i, x in enumerate(days) if x.year == 2027 and x.month == 1 and a <= x.day <= b]
        if not ii: continue
        MSL[k] = Dy['msl'][ii].astype(np.float32).mean(0)
        nm = (np.nanmean(N['tmax'][a - 1:b], 0) + np.nanmean(N['tmin'][a - 1:b], 0)) / 2   # the normal daily mean on the CPC grid, onto the model grid
        yy, xx = np.meshgrid((N['tmax_lat'][0] - la) / (N['tmax_lat'][0] - N['tmax_lat'][1]), (lo - N['tmax_lon'][0]) / (N['tmax_lon'][1] - N['tmax_lon'][0]), indexing='ij')
        nmg = cv2.remap(np.nan_to_num(nm, nan=0).astype(np.float32), xx.astype(np.float32), yy.astype(np.float32), cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE)
        ok_ = cv2.remap(np.isfinite(nm).astype(np.float32), xx.astype(np.float32), yy.astype(np.float32), cv2.INTER_LINEAR) > 0.99
        TA[k] = np.where(ok_, Dy['t2'][ii].astype(np.float32).mean(0) - nmg, np.nan).astype(np.float32)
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
    # temperature-departure colours, 1 °C steps
    STEPS = [(-4, (37, 99, 235)), (-3, (59, 130, 246)), (-2, (96, 165, 250)), (-1, (147, 197, 253)), (0, (241, 245, 249)), (1, (254, 215, 170)), (2, (253, 186, 116)), (3, (251, 146, 60)), (4, (234, 88, 12)), (5, (194, 65, 12))]
    def tcol(v): return np.array(STEPS[int(np.clip(math.floor(v + 0.5) + 4, 0, 9))][1], np.float32)
    LUT = np.array([tcol(-4.5 + i * 0.1) for i in range(100)], np.float32)
    def smooth(path):
        a = np.array(path, float)
        if len(a) < 5: return a
        k = 5; b = np.vstack([np.repeat(a[:1], k, 0), a, np.repeat(a[-1:], k, 0)]); c = np.stack([np.convolve(b[:, j], np.ones(2 * k + 1) / (2 * k + 1), 'valid') for j in range(2)], 1)
        return c
    ARR = {}
    for k, R in DEC.items():
        ARR[k] = []
        if R.get('moist_path') and len(R['moist_path']) > 20: ARR[k].append(('moist', smooth(R['moist_path'][::-1]), TEAL, origin(R['moist_path'][-1])))
        if R.get('cold_from_high'): ARR[k].append(('cold', smooth(R['cold_path']), VIOL, None))
    ff = None
    if not peek:
        ff = subprocess.Popen(['ffmpeg', '-y', '-loglevel', 'error', '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-s', f'{FW}x{FH}', '-r', str(FPS), '-i', '-', '-c:v', 'libx264', '-preset', 'veryfast',
                               '-crf', '23', '-g', '60', '-pix_fmt', 'yuv420p', '-color_primaries', 'bt709', '-color_trc', 'bt709', '-colorspace', 'bt709', '-movflags', '+faststart', str(out.with_suffix('.tmp.mp4'))], stdin=subprocess.PIPE)
    import contourpy, time as _t; T0 = _t.time(); MAPK = None; MAPV = None
    for fi in frames:
        t = fi / FPS; si = max(i for i, s in enumerate(sc) if s['t0'] <= t + 1e-9); s = sc[si]; ts = t - s['t0']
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
            gy = ((la[0] - lat) / 0.5).astype(np.float32); gx = ((lon % 360 - lo[0]) / 0.5).astype(np.float32); inb = ok & (gy >= 0) & (gy <= len(la) - 1) & (gx >= 0) & (gx <= len(lo) - 1)
            MAPV = (ok, base.astype(np.float32), gx, gy, inb)
        ok, base, gx, gy, inb = MAPV; img = base.copy()
        # the layers of the scene and its neighbour (1.2 s cross-fade at the cut)
        W = {si: 1.0}
        if si + 1 < len(sc) and t > s['t1'] - 0.6: r = ramp(t, s['t1'] - 0.6, s['t1'] + 0.6); W = {si: 1 - r, si + 1: r}
        elif si > 0 and t < s['t0'] + 0.6: r = ramp(t, s['t0'] - 0.6, s['t0'] + 0.6); W = {si - 1: 1 - r, si: r}
        for j, a in W.items():
            sj = sc[j]
            if sj['kind'] == 'end': img = img * (1 - 0.35 * a) + 255 * 0.35 * a
        img = np.clip(img, 0, 255).astype(np.uint8); bgra = cv2.cvtColor(img, cv2.COLOR_RGB2BGRA)
        SF = cairo.ImageSurface.create_for_data(memoryview(bgra.reshape(-1)), cairo.FORMAT_ARGB32, FW, FH, FW * 4); c = cairo.Context(SF)
        c.set_line_join(cairo.LINE_JOIN_ROUND); c.set_line_cap(cairo.LINE_CAP_ROUND)
        def path_(pts):
            a_ = np.asarray(pts, np.float64)
            if not len(a_): return []
            Xs, Ys, vis = C.fwd(a_[:, 0], a_[:, 1]); return [(x_, y_) for x_, y_, v_ in zip(Xs, Ys, vis) if v_]
        def poly(pts, col, w):
            st = False; Xs = path_(pts) if len(pts) else []
            a_ = np.asarray(pts, np.float64)
            if not len(a_): return
            Xs, Ys, vis = C.fwd(a_[:, 0], a_[:, 1])
            for x_, y_, v_ in zip(Xs, Ys, vis):
                if not v_ or not (-300 < x_ < FW + 300 and -300 < y_ < FH + 300): st = False; continue
                (c.line_to if st else c.move_to)(x_, y_); st = True
            c.set_source_rgba(*col); c.set_line_width(w); c.stroke()
        def font(sz, b=True): c.select_font_face('Inter', cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_BOLD if b else cairo.FONT_WEIGHT_NORMAL); c.set_font_size(sz)
        def text(s_, x, y, sz, col, b=True, al='l', a=1.0):
            font(sz, b); e = c.text_extents(s_); xx = x if al == 'l' else x - e[4] if al == 'r' else x - e[4] / 2; c.move_to(xx, y); c.set_source_rgba(*col, a); c.show_text(s_); return e[4]
        def halo(s_, x, y, sz, col, a=1.0, al='c', hw=6):
            font(sz, True); e = c.text_extents(s_); xx = x - e[4] / 2 if al == 'c' else x
            c.move_to(xx, y); c.text_path(s_); c.set_source_rgba(1, 1, 1, 0.92 * a); c.set_line_width(hw); c.stroke_preserve(); c.set_source_rgba(*col, a); c.fill(); return e[4]
        def rr(x, y, w, hh, r): c.new_path(); c.arc(x + w - r, y + r, r, -1.571, 0); c.arc(x + w - r, y + hh - r, r, 0, 1.571); c.arc(x + r, y + hh - r, r, 1.571, 3.142); c.arc(x + r, y + r, r, 3.142, 4.712); c.close_path()
        for l in CO: poly(l, (0.36, 0.48, 0.60, 0.55), 1.0)
        zw = min(1.0, max(0.0, (R_ - 700) / 1500))
        for key_, col, w in (('nb', (0.52, 0.57, 0.62, 0.8), 1.0 + 0.3 * zw), ('adm1', (1, 1, 1, 0.65 * zw), 1.0), ('state', (*GOLD, 1.0), 1.6 + 1.4 * zw)):
            if col[3] <= 0.01: continue
            for l in LN[key_]: poly([(l[i] / 1000, l[i + 1] / 1000) for i in range(0, len(l), 2)], col, w)
        for j, a in W.items():
            sj = sc[j]
            if sj['kind'] != 'circ' or sj['k'] not in MSL: continue
            k = sj['k']; R = DEC[k]; tsj = t - sj['t0']
            gen = contourpy.contour_generator(z=MSL[k], name='serial'); placed = []
            for lev in range(992, 1064, 4):
                for seg in gen.lines(lev):
                    if len(seg) < 8: continue
                    ll = np.stack([lo[0] + seg[:, 0] * 0.5, la[0] - seg[:, 1] * 0.5], 1); poly(ll, (0.20, 0.27, 0.36, (0.6 if lev % 8 == 0 else 0.35) * a), 1.5 if lev % 8 == 0 else 1.0)
                    if lev % 8: continue
                    Xs, Ys, vis = C.fwd(ll[:, 0], ll[:, 1])
                    for ax in (FW * 0.2, FW * 0.45, FW * 0.7):
                        cr = np.where(vis[:-1] & vis[1:] & ((Xs[:-1] - ax) * (Xs[1:] - ax) < 0))[0]
                        for i in cr[:1]:
                            yv = Ys[i] + (ax - Xs[i]) / (Xs[i + 1] - Xs[i]) * (Ys[i + 1] - Ys[i])
                            if 240 < yv < FH - 160 and not any(abs(px - ax) < 90 and abs(py - yv) < 34 for px, py in placed): placed.append((ax, yv)); halo(f"{lev}", ax, yv + 7, 19, (0.16, 0.22, 0.30), a, hw=5)
            H = R['high']; xs, ys, vs = C.fwd([H['lon']], [H['lat']])
            if vs[0]:
                halo('H', xs[0], ys[0] + 22, 72, (0.10, 0.36, 0.80), a, hw=9); halo(f"{H['p']:.0f} {X['gpa']}", xs[0], ys[0] + 56, 26, INK, a, hw=6)
            # the arrows: grow along the computed path (2.2 s), then a light runs along them
            for n_, (kind, pts, col, org) in enumerate(ARR[k]):
                g_ = ramp(tsj, 1.0 + n_ * 1.6, 3.4 + n_ * 1.6)
                if g_ <= 0.01: continue
                Pp = path_(pts)
                if len(Pp) < 3: continue
                L_ = np.concatenate([[0], np.cumsum(np.hypot(np.diff([p[0] for p in Pp]), np.diff([p[1] for p in Pp])))]); cut = g_ * L_[-1]
                Q = [p for p, l_ in zip(Pp, L_) if l_ <= cut]
                if len(Q) < 2: continue
                for wdt, cc, al in ((22, (1, 1, 1), 0.85), (12, col, 1.0)):
                    c.move_to(*Q[0])
                    for q in Q[1:]: c.line_to(*q)
                    c.set_source_rgba(*cc, al * a); c.set_line_width(wdt); c.stroke()
                # the head
                (x1, y1), (x2, y2) = Q[max(0, len(Q) - 6)], Q[-1]; ang = math.atan2(y2 - y1, x2 - x1)
                c.move_to(x2 + 30 * math.cos(ang), y2 + 30 * math.sin(ang)); c.line_to(x2 + 22 * math.cos(ang + 2.4), y2 + 22 * math.sin(ang + 2.4)); c.line_to(x2 + 22 * math.cos(ang - 2.4), y2 + 22 * math.sin(ang - 2.4)); c.close_path()
                c.set_source_rgba(1, 1, 1, 0.9 * a); c.set_line_width(5); c.stroke_preserve(); c.set_source_rgba(*col, a); c.fill()
                if g_ >= 0.999:   # a light moving along the arrow (the flow)
                    u = ((tsj - 3.4 - n_ * 1.6) * 0.35) % 1.0; ii_ = [i for i, l_ in enumerate(L_) if abs(l_ / L_[-1] - u) < 0.06]
                    if len(ii_) > 1:
                        c.move_to(*Pp[ii_[0]])
                        for i in ii_[1:]: c.line_to(*Pp[i])
                        c.set_source_rgba(1, 1, 1, 0.7 * a); c.set_line_width(5); c.stroke()
                lab = X['moist'] if kind == 'moist' else X['cold']
                sub = ((org[0] if lang == 'uz' else 'со стороны ' + org[1]) if (kind == 'moist' and org and org[0]) else X['sib'] if kind == 'cold' else '')
                if kind == 'moist' and org and org[0] and lang == 'uz': sub = org[0] + ' tomonidan'
                im_ = int(np.searchsorted(L_, (0.3 if kind == 'moist' else 0.5) * L_[-1])); x0_, y0_ = Pp[min(im_, len(Pp) - 1)]
                if kind == 'cold': y0_ += 80
                la_ = ramp(tsj, 1.6 + n_ * 1.6, 2.4 + n_ * 1.6) * a
                if 60 < x0_ < FW - 60 and 220 < y0_ < FH - 160:
                    halo(lab, x0_, y0_ - 40, 28, col, la_, hw=7)
                    if sub: halo(sub, x0_, y0_ - 12, 20, INK, la_, hw=6)
        # Uzbekistan: each centre a disc coloured by its departure from the normal, with the number (the same values as the card)
        ca_ = ramp(R_, 2400, 3200)
        if ca_ > 0.01:
            for j, a in W.items():
                sj = sc[j]; aa = seq(a) * ca_
                if sj['kind'] != 'uz' or aa <= 0.01: continue
                Pl = DEC[sj['k']]['places']; pos = {}
                for nm, lo_, la_ in CENTRES:
                    xs, ys, vs = C.fwd([lo_], [la_])
                    if not vs[0]: continue
                    pos[nm] = (xs[0], ys[0]); rgb = tcol(Pl[nm]['d_t']) / 255
                    c.new_path(); c.arc(xs[0], ys[0], 13, 0, 6.283); c.set_source_rgba(*rgb, aa); c.fill_preserve(); c.set_source_rgba(*INK, 0.55 * aa); c.set_line_width(2); c.stroke()
                for nm in ('Toshkent', 'Nukus', 'Urganch', 'Buxoro', 'Qarshi', 'Termiz', 'Samarqand', 'Andijon'):   # the numbers for well-spaced centres
                    if nm not in pos: continue
                    x_, y_ = pos[nm]; dxl = -18 if nm in ('Buxoro', 'Qarshi', 'Toshkent') else 18; al_ = 'r' if dxl < 0 else 'l'; y_ += 16 if nm == 'Samarqand' else -14 if nm == 'Toshkent' else 0
                    def hl(s_, yy, sz, col):
                        font(sz, True); e = c.text_extents(s_); xx = x_ + dxl - (e[4] if al_ == 'r' else 0)
                        c.move_to(xx, yy); c.text_path(s_); c.set_source_rgba(1, 1, 1, 0.92 * aa); c.set_line_width(6); c.stroke_preserve(); c.set_source_rgba(*col, aa); c.fill()
                    hl(sg1(Pl[nm]['d_t']), y_ + 2, 24, INK); hl(RU[nm] if lang == 'ru' else nm, y_ + 22, 17, GREY)
        # ---- the fixed graphics ----
        c.rectangle(0, 0, FW, 80); c.set_source_rgba(1, 1, 1, 0.95); c.fill(); c.rectangle(0, 77, FW, 3); c.set_source_rgb(*GOLD); c.fill()
        x = 34 + text('OSMON', 34, 52, 30, INK) + 16; c.rectangle(x, 24, 2, 32); c.set_source_rgba(*INK, .2); c.fill(); text(X['show'], x + 18, 52, 26, BLUE, False)
        text(f"GEFS {J['gefs_run'][:10]} · ECMWF ENS {(J.get('ens_run') or '')[:10]}", FW - 34, 52, 20, GREY, False, 'r')
        for i, s_ in enumerate(sc):
            ta = ramp(t, s_['t0'] + (0.3 if i == 0 else 0.1), s_['t0'] + (1.0 if i == 0 else 0.7)) * (1 - ramp(t, s_['t1'] - 0.7, s_['t1'] - 0.1))
            if ta <= 0.003: continue
            c.push_group(); rr(34, 96, 760, 70, 16); c.set_source_rgba(1, 1, 1, 0.94); c.fill(); rr(34, 96, 8, 70, 4); c.set_source_rgb(*GOLD); c.fill()
            text(s_['title'], 62, 142, 34, INK); c.pop_group_to_source(); c.paint_with_alpha(ta)
        # legends (top right)
        lx, ly = FW - 34 - 640, 96
        for j, a in W.items():
            sj = sc[j]; a = seq(a)
            if a <= 0.01: continue
            if sj['kind'] in ('circ', 'intro'):
                c.push_group(); rr(lx, ly, 640, 128, 16); c.set_source_rgba(1, 1, 1, 0.94); c.fill()
                for n_, (col, lab) in enumerate(((TEAL, X['moist']), (VIOL, X['cold'] + ' · ' + X['sib']))):
                    yy = ly + 34 + n_ * 36; c.move_to(lx + 24, yy - 6); c.line_to(lx + 80, yy - 6); c.set_source_rgb(*col); c.set_line_width(10); c.stroke()
                    c.move_to(lx + 96, yy - 6); c.line_to(lx + 80, yy - 16); c.line_to(lx + 80, yy + 4); c.close_path(); c.fill(); text(lab, lx + 110, yy, 21, INK, False)
                text(X['iso'], lx + 24, ly + 110, 18, GREY, False); c.pop_group_to_source(); c.paint_with_alpha(a)
            if sj['kind'] == 'uz':
                c.push_group(); rr(lx, ly, 640, 112, 16); c.set_source_rgba(1, 1, 1, 0.94); c.fill(); text(X['ta'], lx + 22, ly + 32, 20, INK)
                for i, (v, rgb) in enumerate(STEPS):
                    c.rectangle(lx + 22 + i * 59, ly + 44, 59, 24); c.set_source_rgb(*(np.array(rgb) / 255)); c.fill(); text(f"{v:+d}".replace('+0', '0').replace('-', '−'), lx + 22 + i * 59 + 29.5, ly + 92, 18, INK, False, 'c')
                c.pop_group_to_source(); c.paint_with_alpha(a)
        # the decade card (Uzbekistan scenes)
        for j, a in W.items():
            sj = sc[j]; a = seq(a)
            if sj['kind'] != 'uz' or a <= 0.01: continue
            R = DEC[sj['k']]; tk = R['places']['Toshkent']; tu, tr, tc_ = tcat(R['uz_d_t']); pu, pr_ = pcat(R['uz_pct'])
            x0, y0, w, hh = FW - 34 - 560, 236, 560, 690; c.push_group(); rr(x0, y0, w, hh, 20); c.set_source_rgba(1, 1, 1, 0.96); c.fill(); rr(x0, y0, 10, hh, 5); c.set_source_rgb(*GOLD); c.fill()
            text(X['dec'][sj['k'] - 1], x0 + 40, y0 + 62, 40, INK)
            ccol = BLUE if tc_.startswith('cold') else WARM if tc_.startswith('warm') else GREY
            text(X['temp'], x0 + 40, y0 + 122, 22, GREY, False); text(f"{sg1(R['uz_d_t'])} {X['vs']}", x0 + 40, y0 + 168, 40, ccol); text(tu if lang == 'uz' else tr, x0 + 40, y0 + 204, 24, ccol, False)
            text(X['tk'], x0 + 40, y0 + 262, 22, GREY, False); text(f"{X['day']} {sg(tk['hi'])}   ·   {X['night']} {sg(tk['lo'])}", x0 + 40, y0 + 302, 30, INK)
            text(X['pr'], x0 + 40, y0 + 360, 22, GREY, False)
            pct = R['uz_pct']; text(f"{X['norm']} {pct} %" if lang == 'uz' else f"{pct} % {X['norm']}", x0 + 40, y0 + 404, 36, TEAL if pct >= 120 else (0.70, 0.45, 0.15) if pct < 80 else INK)
            text(pu if lang == 'uz' else pr_, x0 + 40, y0 + 440, 24, INK, False)
            bw = w - 80; c.rectangle(x0 + 40, y0 + 462, bw, 16); c.set_source_rgba(*GREY, 0.18); c.fill(); c.rectangle(x0 + 40, y0 + 462, bw * min(1.0, pct / 200), 16); c.set_source_rgb(*TEAL); c.fill()
            c.rectangle(x0 + 40 + bw / 2 - 1.5, y0 + 456, 3, 28); c.set_source_rgb(*INK); c.fill(); text('100 %', x0 + 40 + bw / 2, y0 + 504, 16, GREY, False, 'c')
            text(X['conf'], x0 + 40, y0 + 562, 22, GREY, False); cf = R['conf']; n_on = {'high': 3, 'medium': 2, 'low': 1}[cf]
            for i in range(3): c.new_path(); c.arc(x0 + 52 + i * 34, y0 + 594, 11, 0, 6.283); c.set_source_rgba(*(GOLD if i < n_on else (0.85, 0.87, 0.9))); c.fill()
            text(CONF[cf][0 if lang == 'uz' else 1], x0 + 160, y0 + 602, 26, INK)
            text(f"{X['models']}: " + ('ECMWF ENS + NOAA GEFS' if R.get('ens') else 'NOAA GEFS'), x0 + 40, y0 + 656, 18, GREY, False)
            c.pop_group_to_source(); c.paint_with_alpha(a)
        # the summary table
        if s['kind'] == 'end':
            a2 = ramp(t, s['t0'] + 0.2, s['t0'] + 1.4); x0, y0, w, hh = 160, 230, FW - 320, 600
            c.push_group(); rr(x0, y0, w, hh, 22); c.set_source_rgba(1, 1, 1, 0.97); c.fill(); rr(x0, y0, 10, hh, 5); c.set_source_rgb(*GOLD); c.fill()
            cols = [x0 + 50, x0 + 400, x0 + 820, x0 + 1150, x0 + 1380]
            for xc, h_ in zip(cols, X['tab']): text(h_, xc, y0 + 70, 22, GREY, False)
            c.rectangle(x0 + 40, y0 + 92, w - 80, 2); c.set_source_rgba(*INK, 0.2); c.fill()
            for r_, R in enumerate(J['decades']):
                yy = y0 + 170 + r_ * 130; tk = R['places']['Toshkent']; tu, tr, tc_ = tcat(R['uz_d_t']); ccol = BLUE if tc_.startswith('cold') else WARM if tc_.startswith('warm') else GREY
                text(X['dec'][R['k'] - 1], cols[0], yy, 30, INK); text(sg1(R['uz_d_t']), cols[1], yy, 32, ccol); text(tu if lang == 'uz' else tr, cols[1], yy + 34, 19, ccol, False)
                text(f"{sg(tk['hi'])} / {sg(tk['lo'])}", cols[2], yy, 30, INK); text(f"{X['day']} / {X['night']}", cols[2], yy + 34, 17, GREY, False)
                text(f"{R['uz_pct']} %", cols[3], yy, 30, TEAL if R['uz_pct'] >= 120 else (0.70, 0.45, 0.15) if R['uz_pct'] < 80 else INK); text(X['norm'], cols[3], yy + 34, 17, GREY, False)
                n_on = {'high': 3, 'medium': 2, 'low': 1}[R['conf']]
                for i in range(3): c.new_path(); c.arc(cols[4] + 12 + i * 30, yy - 10, 10, 0, 6.283); c.set_source_rgba(*(GOLD if i < n_on else (0.85, 0.87, 0.9))); c.fill()
                text(CONF[R['conf']][0 if lang == 'uz' else 1], cols[4], yy + 34, 19, INK, False)
            text(X['note'], x0 + 50, y0 + hh - 36, 19, GREY, False); c.pop_group_to_source(); c.paint_with_alpha(a2)
        # the January timeline (bottom): three decades, the current one lit
        cw = (FW - 68 - 2 * 10) / 3; ty = FH - 112; th = 66; cur = s.get('k')
        for i in range(3):
            x0 = 34 + i * (cw + 10); on = cur == i + 1; rr(x0, ty, cw, th, 12); c.set_source_rgba(*(GOLD if on else (1, 1, 1)), 0.95 if on else 0.9); c.fill()
            text(X['dec'][i], x0 + cw / 2, ty + 43, 26, INK, True, 'c')
        text(X['src'], 34, FH - 16, 16, GREY, False); text(X['note'] if s['kind'] != 'end' else '', FW - 34, FH - 16, 16, GREY, False, 'r')
        SF.flush(); del c, SF
        im = cv2.cvtColor(bgra, cv2.COLOR_BGRA2RGB)
        if peek: cv2.imwrite(str(out.parent / f"{out.stem}_{t:05.1f}.jpg"), im[..., ::-1], [cv2.IMWRITE_JPEG_QUALITY, 90]); continue
        ff.stdin.write(im.tobytes())
        if fi % 150 == 0: print('frame', fi, round(_t.time() - T0, 1), 's', flush=True)
    if ff:
        ff.stdin.close(); ff.wait()
        if ff.returncode: sys.exit('ffmpeg failed')
        out.with_suffix('.tmp.mp4').rename(out)


def join(lang, out, partdir, P):
    parts = sorted(pathlib.Path(partdir).glob(f'part_{lang}_*.mp4')); lst = out.with_suffix('.txt'); lst.write_text(''.join(f"file '{p.resolve()}'\n" for p in parts)); v = out.with_suffix('.v.mp4')
    subprocess.run(['ffmpeg', '-y', '-loglevel', 'error', '-f', 'concat', '-safe', '0', '-i', str(lst), '-c', 'copy', str(v)], check=True)
    inputs, filt = [], []
    for i, s in enumerate([s for s in P['sc'] if s['mp3']]):
        inputs += ['-i', s['mp3']]; ms = int((s['t0'] + 0.5) * 1000); filt.append(f"[{i + 1}:a]adelay={ms}|{ms}[a{i}]")
    mix = ';'.join(filt) + ';' + ''.join(f'[a{i}]' for i in range(len(filt))) + f'amix=inputs={len(filt)}:normalize=0,loudnorm=I=-16:TP=-1.5,aresample=48000,apad[a]'
    subprocess.run(['ffmpeg', '-y', '-loglevel', 'error', '-i', str(v)] + inputs + ['-filter_complex', mix, '-map', '0:v', '-map', '[a]', '-c:v', 'copy', '-c:a', 'aac', '-b:a', '160k', '-shortest', '-movflags', '+faststart', str(out)], check=True)
    v.unlink(); lst.unlink(); print('film', out, round(P['total'], 1), 's')


def main():
    a = sys.argv; d = pathlib.Path(a[1]); lang = a[2]; out = pathlib.Path(a[3]); P = plan(d, lang)
    print('plan', lang, round(P['total'], 1), 's', [(s['id'], round(s['secs'], 1)) for s in P['sc']])
    if '--join' in a: join(lang, out, a[a.index('--join') + 1], P); return
    if '--peek' in a: render(d, lang, out, [int(float(x) * FPS) for x in a[a.index('--peek') + 1].split(',')], P, peek=True); return
    i, n = (int(x) for x in a[a.index('--part') + 1].split('/')) if '--part' in a else (0, 1)
    render(d, lang, out, range(P['nf'] * i // n, P['nf'] * (i + 1) // n), P)


if __name__ == '__main__':
    main()
