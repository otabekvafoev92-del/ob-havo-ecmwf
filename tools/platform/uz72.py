"""OSMON Platform 5.0 · Uzbekistan 72 hours — three films from ONE downloaded IFS run (UZ only; the texts UZ + RU are separate).
  python3 tools/platform/uz72.py RUN.npz BASEDIR KIND OUT.mp4 [--peek t,…]      KIND: harorat | yogin | shamol
RUN.npz: tools/radar/fetch.py output (2t, tp, sf, ptype, tcc, 10u, 10v, 10fg if published; 3-hourly).
The forecast is shown in 3-hour model steps (the owner, 28.12.2026): every step is held on screen, the clock, the city values and the
bottom dynamics chart show only the model's own 3-hourly times and values; between two steps the map changes by a short dissolve (no
invented intermediate hours). The 3-hour precipitation totals are shown with their interval and never blended with the next one."""
import datetime as dt, json, math, pathlib, sys
import numpy as np, cv2
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / 'synoptic')); sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]))
from render import FW, FH, FPS, INK, GREY, GOLD, BLUE, WARM, YEL, WD, MON, CENTRES, Cam, lut_temp
from film import camera
from fx import Globe, Particles, Draw, encoder, sample, ramp, seq, CY

TZ = dt.timedelta(hours=5)
UZV = (64.6, 41.0, 3750); CAV = (66.0, 42.0, 1500); CYM = 455   # the map centre sits higher: the dynamics chart takes the bottom
# label offsets (px) so that all 14 centres stay readable (the Fergana valley and the Tashkent cluster are dense)
OFF = {'Toshkent': (-12, -12, 'r'), 'Nurafshon': (12, 24, 'l'), 'Guliston': (0, 28, 'c'), 'Jizzax': (-14, 6, 'r'), 'Samarqand': (-12, 26, 'r'), 'Navoiy': (-12, -12, 'r'),
       'Buxoro': (-14, 22, 'r'), 'Qarshi': (14, 22, 'l'), 'Termiz': (14, 8, 'l'), 'Urganch': (-14, 20, 'r'), 'Nukus': (14, -10, 'l'), 'Namangan': (0, -16, 'c'),
       'Andijon': (14, -8, 'l'), 'Farg‘ona': (-10, 28, 'r')}
T = dict(harorat=dict(title='Havo harorati · 72 soat', leg='Havo harorati, 2 m · °C (har 2 °C)', chart='Toshkent · harorat, °C', zero='0 °C izotermasi', iso='izotermalar har 2 °C'),
         yogin=dict(title='Yog‘in va bulutlilik · 72 soat', lc='Bulutlilik, %', lp='Yog‘in, mm / 3 soat', rain='Yomg‘ir', mix='Qor bilan yomg‘ir', snow='Qor', chart='O‘zbekiston · yog‘in, mm / 3 soat',
                    acc='Yig‘indi', phase='Yog‘in turi: model (ECMWF IFS)'),
         shamol=dict(title='Yer sathidagi shamol · 72 soat', leg='Shamol tezligi, 10 m · m/s', gust='bo‘ron (shamol zarbi)', chart='Toshkent · shamol, m/s', mean='o‘rtacha', gl='zarba', part='zarrachalar — model shamoli (U/V)'))
PB = [0.2, 0.5, 1, 2, 5, 10]
RAIN = [(165, 243, 252), (103, 232, 249), (34, 211, 238), (6, 182, 212), (8, 145, 178), (21, 94, 117)]
MIX = [(252, 231, 243), (249, 168, 212), (244, 114, 182), (236, 72, 153), (219, 39, 119), (157, 23, 77)]
SNOW = [(237, 233, 254), (221, 214, 254), (196, 181, 253), (167, 139, 250), (139, 92, 246), (109, 40, 217)]
WB = [0, 2, 4, 6, 8, 10, 12, 15, 20]
WCOL = [(240, 249, 255), (204, 236, 245), (153, 216, 201), (102, 194, 164), (65, 174, 118), (254, 224, 139), (253, 174, 97), (244, 109, 67), (165, 0, 38)]


def fmt_t(v): r = round(v); return ('−' if r < 0 else '+' if r > 0 else '') + f"{abs(r)}°"


def main():
    a = sys.argv; Z = np.load(a[1]); G = Globe(a[2]); kind = a[3]; out = pathlib.Path(a[4]); X = T[kind]
    peek = [float(x) for x in a[a.index('--peek') + 1].split(',')] if '--peek' in a else None
    run = dt.datetime.fromisoformat(str(Z['run']).replace('Z', '')); steps = [int(s) for s in Z['steps']]; lat = Z['lat'].astype(float); lon = Z['lon'].astype(float)
    GR = (float(lat[0]), float(lat[1] - lat[0]), float(lon[0]), float(lon[1] - lon[0]))   # ascending latitude
    F = {k: np.nan_to_num(Z[k].astype(np.float32), nan=0.0) for k in ('2t', 'tp', 'sf', 'ptype', 'tcc', '10u', '10v', '10fg') if k in Z.files and np.isfinite(Z[k]).any()}
    if F['2t'].mean() > 150: F['2t'] -= 273.15
    for k in ('tp', 'sf'):
        if k in F: F[k] *= 1000.0
    # the episode: 72 hours from the first full local hour after the run's first 3 hours
    h0 = 6; K = list(range(h0, h0 + 73, 3)); NK = len(K); HOLD, TRS = 1.6, 0.5; INTRO = 3.0; total = INTRO + NK * HOLD + 2.0; nf = int(total * FPS)
    def kw(t):   # (step index, dissolve weight 0..1 towards the next step)
        u = max(0.0, (t - INTRO) / HOLD); k = int(u)
        if k >= NK - 1: return NK - 1, 0.0
        f = (u - k) * HOLD; w = min(1.0, max(0.0, (f - (HOLD - TRS)) / TRS)); return k, w * w * (3 - 2 * w)
    def clock(t): k, w = kw(t); return K[k] + 3 * w
    def kdisp(t): k, w = kw(t); return min(NK - 1, k + (1 if w >= 0.5 else 0))
    def at(name, h):
        i = max(0, min(len(steps) - 2, int(h // 3))); w = min(1.0, max(0.0, (h - steps[i]) / (steps[i + 1] - steps[i]))); return F[name][i] * (1 - w) + F[name][i + 1] * w
    SI = {s: i for i, s in enumerate(steps)}
    def interval(h):   # the 3-hour accumulation interval that contains hour h: (start, end) steps
        e = min(steps[-1], 3 * math.ceil(max(h, 0.001) / 3)); return e - 3, e
    cam_at = camera([(0.0, CAVv := CAV), (INTRO, UZV), (total, UZV)])
    LT, tlo, thi = lut_temp(); ff = None if peek else encoder(out)
    PS = Particles(2400, (55, 74, 36, 46.5), 5) if kind == 'shamol' else None; pf = -1
    frames = [int(x * FPS) for x in peek] if peek else range(nf)
    # the city series for the chart (hourly, from the same interpolation as the map)
    def city(name, h, nm='Toshkent'):
        lo_, la_ = next((c[1], c[2]) for c in CENTRES if c[0] == nm); return float(sample(at(name, h), [lo_], [la_], *GR)[0])
    H = K
    tk_t = [city('2t', h) for h in K]
    tk_w = [math.hypot(city('10u', h), city('10v', h)) for h in K]; tk_g = [city('10fg', h) for h in K] if '10fg' in F else None
    uz_p = []
    for e in K:
        A = F['tp'][SI[e]] - F['tp'][SI[e - 3]]; uz_p.append(float(np.mean([sample(A, [c[1]], [c[2]], *GR)[0] for c in CENTRES])))
    for fi in frames:
        t = fi / FPS; h = clock(t); lo0, la0, R_ = cam_at(t); C = Cam(lo0, la0, R_, cy=CYM); ok, base, LON, LAT = G.ground(C); img = base.copy()
        gx = ((LON - GR[2]) / GR[3]).astype(np.float32); gy = ((LAT - GR[0]) / GR[1]).astype(np.float32); edge = np.minimum(np.minimum(gx, len(lon) - 1 - gx), np.minimum(gy, len(lat) - 1 - gy)) * abs(GR[3]); inb = ok * np.clip(edge / 1.5, 0, 1).astype(np.float32)   # the data edge fades out over 1.5° — no hard rectangle
        lay = lambda A: cv2.remap(np.ascontiguousarray(A, np.float32), gx, gy, cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE)
        if kind == 'harorat':
            T2 = lay(at('2t', h)); col = LT[np.clip((T2 - tlo) / (thi - tlo) * 255, 0, 255).astype(np.uint8)].astype(np.float32); al = (0.72 * inb)[..., None]; img = img * (1 - al) + col * al
        if kind == 'yogin':
            if 'tcc' in F:   # cloud: white and grey-blue translucent layers, under the precipitation
                cl = np.clip(lay(at('tcc', h)) / 100, 0, 1)[..., None] * inb[..., None]; a1 = cl ** 1.2 * 0.62
                img = img * (1 - a1) + (np.array([246, 248, 251], np.float32) * (1 - cl * 0.35) + np.array([176, 190, 208], np.float32) * cl * 0.35) * a1
            k_, w_ = kw(t); s1 = K[kdisp(t)]; s0 = s1 - 3; da = abs(1 - 2 * w_)
            P3 = lay(F['tp'][SI[s1]] - F['tp'][SI[s0]]); ib = np.digitize(P3, PB) - 1; m = (ib >= 0) * inb; ib = np.clip(ib, 0, 5)
            if 'sf' in F: fr = np.clip(lay(F['sf'][SI[s1]] - F['sf'][SI[s0]]) / np.maximum(P3, 1e-3), 0, 1)
            else: fr = np.clip((1.5 - lay(at('2t', s1))) / 2, 0, 1)
            k3 = np.where(fr >= 0.7, 2, np.where(fr >= 0.3, 1, 0)); pal = np.stack([np.array(RAIN, np.float32), np.array(MIX, np.float32), np.array(SNOW, np.float32)])
            al = (0.85 * da * m)[..., None]; img = img * (1 - al) + pal[k3, ib] * al
        if kind == 'shamol':
            Wsp = np.hypot(lay(at('10u', h)), lay(at('10v', h))); ib = np.clip(np.digitize(Wsp, WB) - 1, 0, 8); al = (0.62 * inb)[..., None]; img = img * (1 - al) + np.array(WCOL, np.float32)[ib] * al
        img = np.clip(img, 0, 255).astype(np.uint8); bgra = cv2.cvtColor(img, cv2.COLOR_RGB2BGRA)
        if PS is not None:
            if pf < 0 or pf > fi: PS.__init__(2400, (55, 74, 36, 46.5), 5); pf = max(0, fi - 40)
            while pf < fi:
                pf += 1; hh = clock(pf / FPS); U_, V_ = at('10u', hh), at('10v', hh)
                PS.step(Cam(*cam_at(pf / FPS), cy=CYM), lambda x, y: sample(U_, x, y, *GR), lambda x, y: sample(V_, x, y, *GR), lambda x, y: [(0.10, 0.16, 0.24, 0.55)] * len(x), 1800.0 * 0.5, draw=fi - pf < 30, width=1.6, decay=0.88)
            PS.over(bgra, 1.0)
        D = Draw(bgra, C); c = D.c; D.borders(G, min(1.0, max(0.0, (R_ - 700) / 1500)))
        if kind == 'harorat':   # isotherms every 2 °C, 0 °C bold
            import contourpy
            Tm = at('2t', h); gen = contourpy.contour_generator(z=Tm, name='serial')
            for lev in range(-30, 32, 2):
                for seg in gen.lines(lev):
                    if len(seg) > 6: D.poly(np.stack([GR[2] + seg[:, 0] * GR[3], GR[0] + seg[:, 1] * GR[1]], 1), (0.05, 0.30, 0.65, 0.95) if lev == 0 else (0.25, 0.25, 0.25, 0.28), 2.8 if lev == 0 else 0.8)
        # the 14 centres with their value at this hour
        ca_ = ramp(R_, 2600, 3600); sd = K[kdisp(t)]; iv = SI[sd]
        for nm, lo_, la_ in CENTRES:
            xs, ys, vs = C.fwd([lo_], [la_])
            if not vs[0] or ca_ <= 0.01: continue
            c.new_path(); c.arc(xs[0], ys[0], 6.5, 0, 6.283); c.set_source_rgba(*YEL, ca_); c.fill_preserve(); c.set_source_rgba(*INK, 0.75 * ca_); c.set_line_width(1.4); c.stroke()
            if kind == 'harorat': val = fmt_t(float(sample(F['2t'][iv], [lo_], [la_], *GR)[0]))
            elif kind == 'shamol': val = f"{math.hypot(float(sample(F['10u'][iv], [lo_], [la_], *GR)[0]), float(sample(F['10v'][iv], [lo_], [la_], *GR)[0])):.0f} m/s"
            else:
                s1 = sd; s0 = s1 - 3; v_ = float(sample(F['tp'][SI[s1]] - F['tp'][SI[s0]], [lo_], [la_], *GR)[0]); val = f"{v_:.1f}".replace('.', ',') + ' mm' if v_ >= 0.1 else ''
            dx, dy, al_ = OFF[nm]; lab = nm + (f"  {val}" if val else '')
            D.halo(lab, xs[0] + dx, ys[0] + dy, 20 if nm != 'Toshkent' else 24, INK, ca_, al=al_, hw=5)
        # ---- fixed graphics ----
        c.rectangle(0, 0, FW, 80); c.set_source_rgba(1, 1, 1, 0.95); c.fill(); c.rectangle(0, 77, FW, 3); c.set_source_rgb(*GOLD); c.fill()
        x = 34 + D.text('OSMON', 34, 52, 30, INK) + 16; c.rectangle(x, 24, 2, 32); c.set_source_rgba(*INK, .2); c.fill(); D.text(X['title'], x + 18, 52, 26, BLUE, False)
        D.text(f"ECMWF IFS {str(Z['res']).replace('0p1', '0,1°').replace('0p25', '0,25°')} · hisob {run:%d.%m %H:%M} UTC", FW - 34, 52, 20, GREY, False, 'r')
        vt = run + dt.timedelta(hours=sd) + TZ
        D.panel(34, 96, 760 if kind == "yogin" else 640, 96, 1.0); D.text(f"{WD['uz'][vt.weekday()]}, {vt.day}-{MON['uz'][vt.month - 1]} {vt.year}", 62, 138, 32, INK); l2 = f"{vt:%H}:00 · Toshkent vaqti (UTC+5) · har 3 soat"; D.text(l2, 62, 174, 22, GREY, False); l2w = D.width(l2, 22, False)
        if kind == 'yogin':
            s1 = sd; s0 = s1 - 3; a0_, b0_ = run + dt.timedelta(hours=s0) + TZ, run + dt.timedelta(hours=s1) + TZ; D.text(f"· {X['acc']}: {a0_:%H:%M}–{b0_:%H:%M}", 70 + l2w, 174, 22, BLUE, True)
        lx, ly = FW - 34 - 640, 96
        if kind == 'harorat':
            D.panel(lx, ly, 640, 120, 1.0, accent=None); D.text(X['leg'], lx + 22, ly + 30, 19, INK)
            for i, v in enumerate(range(-30, 32, 2)):
                rgb = LT[int(np.clip((v + 1 - tlo) / (thi - tlo) * 255, 0, 255))] / 255.0; c.rectangle(lx + 22 + i * 19, ly + 42, 19, 24); c.set_source_rgb(*rgb); c.fill()
            for v in (-30, -20, -10, 0, 10, 20, 30): D.text(f"{v}", lx + 22 + (v + 30) / 2 * 19 + 9.5, ly + 88, 17, INK, False, 'c')
            c.set_source_rgba(0.05, 0.30, 0.65, 0.95); c.set_line_width(3); c.move_to(lx + 360, ly + 108); c.line_to(lx + 392, ly + 108); c.stroke(); D.text(X['zero'] + ' · ' + X['iso'], lx + 398, ly + 113, 14, GREY, False)
        if kind == 'yogin':
            D.panel(lx, ly, 640, 196, 1.0, accent=None); D.text(X['lc'], lx + 22, ly + 28, 18, INK)
            for i in range(20):
                v = (i + 0.5) / 20; a1 = v ** 1.2 * 0.62; g_ = (1 - a1) * np.array([0.78, 0.74, 0.62]) + a1 * (np.array([0.965, 0.973, 0.984]) * (1 - v * 0.35) + np.array([0.69, 0.745, 0.816]) * v * 0.35)
                c.rectangle(lx + 22 + i * 29, ly + 38, 29, 18); c.set_source_rgb(*g_); c.fill()
            for v in (0, 50, 100): D.text(str(v), lx + 22 + v / 100 * 580, ly + 74, 14, INK, False, 'c')
            D.text(X['lp'], lx + 22, ly + 100, 18, INK)
            for row, (pal, nm) in enumerate(((RAIN, X['rain']), (MIX, X['mix']), (SNOW, X['snow']))):
                D.text(nm, lx + 22, ly + 126 + row * 20, 15, INK, False)
                for i, rgb in enumerate(pal): c.rectangle(lx + 200 + i * 68, ly + 112 + row * 20, 68, 17); c.set_source_rgb(*(np.array(rgb) / 255)); c.fill()
            for i, v in enumerate(PB): D.text(f"{v:g}".replace('.', ','), lx + 200 + i * 68, ly + 188, 13, INK, False, 'c')
        if kind == 'shamol':
            D.panel(lx, ly, 640, 120, 1.0, accent=None); D.text(X['leg'], lx + 22, ly + 30, 19, INK)
            for i, rgb in enumerate(WCOL): c.rectangle(lx + 22 + i * 66, ly + 42, 66, 24); c.set_source_rgb(*(np.array(rgb) / 255)); c.fill(); D.text(str(WB[i]), lx + 22 + i * 66, ly + 88, 16, INK, False, 'c')
            D.text(X['part'], lx + 618, ly + 112, 14, GREY, False, 'r')
        # ---- the bottom dynamics chart: one bar per 3-hour model step, lit up to the shown step, marker + value; days under it ----
        bx0, bx1, by0, by1 = 34, FW - 34, FH - 262, FH - 22; D.panel(bx0, by0, bx1 - bx0, by1 - by0, 1.0, accent=None)
        cx0, cx1, cy0, cy1 = bx0 + 70, bx1 - 24, by0 + 62, by1 - 62; kd = kdisp(t); bw = (cx1 - cx0) / NK
        D.text(X['chart'] + ' · har 3 soat (model qadami)', bx0 + 22, by0 + 30, 18, INK)
        if kind == 'harorat': ser, ser2 = tk_t, None
        elif kind == 'shamol': ser, ser2 = tk_w, tk_g
        else: ser, ser2 = uz_p, None
        if kind == 'harorat':
            rg = max(ser) - min(ser) + 4; st_ = 2 if rg <= 10 else 4 if rg <= 20 else 5 if rg <= 25 else 10
            lo_ = min(0, st_ * math.floor((min(ser) - 1) / st_)); hi_ = max(0, st_ * math.ceil((max(ser) + 1) / st_))
        else:
            top = max(ser + (ser2 or [])) if kind == 'shamol' else max(ser); lo_ = 0
            st_ = 2 if kind == 'shamol' and top <= 10 else 5 if kind == 'shamol' else (0.2 if top <= 1 else 0.5 if top <= 3 else 1 if top <= 6 else 2)
            hi_ = max(st_ * 2, st_ * math.ceil(top * 1.15 / st_))
        Yb = lambda v: cy1 - (cy1 - cy0) * (v - lo_) / (hi_ - lo_)
        v_ = lo_
        while v_ <= hi_ + 1e-9:
            c.move_to(cx0, Yb(v_)); c.line_to(cx1, Yb(v_)); c.set_source_rgba(*GREY, 0.6 if abs(v_) < 1e-9 else 0.18); c.set_line_width(1); c.stroke()
            D.text((fmt_t(v_).replace('°', '') if kind == 'harorat' else f"{v_:g}".replace('.', ',')), cx0 - 10, Yb(v_) + 5, 14, GREY, False, 'r'); v_ += st_
        for i, v in enumerate(ser):
            xa = cx0 + i * bw + bw * 0.16; ww_ = bw * 0.68; yv, yz = Yb(v), Yb(max(lo_, 0))
            if kind == 'harorat': col = LT[int(np.clip((v - tlo) / (thi - tlo) * 255, 0, 255))] / 255.0
            elif kind == 'shamol': col = np.array(WCOL[int(np.clip(np.digitize(v, WB) - 1, 0, 8))]) / 255.0 * 0.8
            else: col = np.array([0.03, 0.57, 0.70])
            al_ = 1.0 if i <= kd else 0.22
            D.rr(xa, min(yv, yz), ww_, max(2.0, abs(yz - yv)), 3); c.set_source_rgba(*col, al_); c.fill()
            if i <= kd: c.set_source_rgba(*INK, 0.35); c.set_line_width(0.8); D.rr(xa, min(yv, yz), ww_, max(2.0, abs(yz - yv)), 3); c.stroke()
            if ser2:
                c.new_path(); c.arc(xa + ww_ / 2, Yb(ser2[i]), 4.5, 0, 6.283); c.set_source_rgba(0.85, 0.20, 0.18, al_); c.fill()
            vti = run + dt.timedelta(hours=K[i]) + TZ
            D.text(f"{vti:%H}", xa + ww_ / 2, cy1 + 20, 14, INK if i == kd else GREY, i == kd, 'c')
        # day separators and full day names under the hours
        for i in range(NK):
            vti = run + dt.timedelta(hours=K[i]) + TZ
            if i == 0 or vti.hour < 3:
                xs_ = cx0 + i * bw
                if i: c.move_to(xs_, cy0 - 6); c.line_to(xs_, cy1 + 44); c.set_source_rgba(*INK, 0.35); c.set_line_width(1.2); c.stroke()
                j = i + 1
                while j < NK and (run + dt.timedelta(hours=K[j]) + TZ).hour >= 3: j += 1
                lab = f"{WD['uz'][vti.weekday()]}, {vti.day}-{MON['uz'][vti.month - 1]}"; span = (j - i) * bw
                if D.width(lab, 16) > span - 10: lab = WD['uz'][vti.weekday()] if D.width(WD['uz'][vti.weekday()], 16) < span - 6 else ''
                D.text(lab, xs_ + span / 2, cy1 + 44, 16, INK, True, 'c')
        # the marker and the value of the shown step
        xm = cx0 + (kd + 0.5) * bw; c.rectangle(xm - 1.5, cy0 - 4, 3, cy1 - cy0 + 8); c.set_source_rgb(*GOLD); c.fill()
        vv = ser[kd]; pl = fmt_t(vv) if kind == 'harorat' else (f"{vv:.0f} m/s" + (f" · zarba {ser2[kd]:.0f}" if ser2 else '')) if kind == 'shamol' else f"{vv:.1f} mm".replace('.', ',')
        pw = D.width(pl, 17) + 24; px_ = min(cx1 - pw, max(cx0, xm - pw / 2)); py_ = max(cy0 - 30, min(Yb(vv), Yb(max(lo_, 0)), Yb(ser2[kd]) if ser2 else 1e9) - 36); D.rr(px_, py_, pw, 28, 8); c.set_source_rgb(*GOLD); c.fill(); D.text(pl, px_ + pw / 2, py_ + 20, 17, INK, True, 'c')
        if kind == 'shamol' and ser2: D.text('ustun — o‘rtacha shamol · nuqta — shamol zarbi', bx1 - 24, by0 + 30, 15, GREY, False, 'r')
        D.done(); im = cv2.cvtColor(bgra, cv2.COLOR_BGRA2RGB)
        if peek: cv2.imwrite(str(out.parent / f"{out.stem}_{t:05.1f}.jpg"), im[..., ::-1], [cv2.IMWRITE_JPEG_QUALITY, 90]); continue
        ff.stdin.write(im.tobytes())
    if ff:
        ff.stdin.close(); ff.wait(); out.with_suffix('.tmp.mp4').rename(out)
    json.dump(dict(kind=kind, run=str(Z['run']), res=str(Z['res']), first=str(run + dt.timedelta(hours=h0) + TZ), last=str(run + dt.timedelta(hours=h0 + 72) + TZ), seconds=round(total, 1),
                   tashkent_t=[round(x, 1) for x in tk_t], tashkent_w=[round(x, 1) for x in tk_w], tashkent_g=[round(x, 1) for x in tk_g] if tk_g else None, uz_p3=[round(x, 2) for x in uz_p]),
              open(out.with_suffix('.json'), 'w'))


if __name__ == '__main__':
    main()
