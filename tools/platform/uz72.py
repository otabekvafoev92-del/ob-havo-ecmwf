"""OSMON Platform 5.0 · Uzbekistan 72 hours — three films from ONE downloaded IFS run (UZ only; the texts UZ + RU are separate).
  python3 tools/platform/uz72.py RUN.npz BASEDIR KIND OUT.mp4 [--peek t,…]      KIND: harorat | yogin | shamol
RUN.npz: tools/radar/fetch.py output (2t, tp, sf, ptype, tcc, 10u, 10v, 10fg if published; 3-hourly).
The master timeline shows every hour, uniformly and strictly forward (Asia/Tashkent). The model steps are 3 h: the instantaneous fields
(temperature, wind, cloud) between two steps are interpolated in time for the hours in between — marked on screen; the 3-hour
precipitation totals are shown as totals of their own interval with its start and end, never blended with the next interval."""
import datetime as dt, json, math, pathlib, sys
import numpy as np, cv2
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / 'synoptic')); sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]))
from render import FW, FH, FPS, INK, GREY, GOLD, BLUE, WARM, YEL, WD, MON, CENTRES, Cam, lut_temp
from film import camera
from fx import Globe, Particles, Draw, encoder, sample, ramp, seq, CY

TZ = dt.timedelta(hours=5)
UZV = (64.6, 41.2, 4300); CAV = (66.0, 42.0, 1500)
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
    h0 = 6; H = list(range(h0, h0 + 73)); SEC_PER_H = 0.5; INTRO = 3.0; total = INTRO + len(H) * SEC_PER_H + 3.0; nf = int(total * FPS)
    def clock(t): return h0 + min(72.0, max(0.0, (t - INTRO) / SEC_PER_H))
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
    tk_t = [city('2t', h) for h in H]
    tk_w = [math.hypot(city('10u', h), city('10v', h)) for h in H]; tk_g = [city('10fg', h) for h in H] if '10fg' in F else None
    uz_p = []
    for e in range(h0 + 3, h0 + 73, 3):
        A = F['tp'][SI[e]] - F['tp'][SI[e - 3]]; uz_p.append(float(np.mean([sample(A, [c[1]], [c[2]], *GR)[0] for c in CENTRES])))
    for fi in frames:
        t = fi / FPS; h = clock(t); lo0, la0, R_ = cam_at(t); C = Cam(lo0, la0, R_, cy=CY); ok, base, LON, LAT = G.ground(C); img = base.copy()
        gx = ((LON - GR[2]) / GR[3]).astype(np.float32); gy = ((LAT - GR[0]) / GR[1]).astype(np.float32); edge = np.minimum(np.minimum(gx, len(lon) - 1 - gx), np.minimum(gy, len(lat) - 1 - gy)) * abs(GR[3]); inb = ok * np.clip(edge / 1.5, 0, 1).astype(np.float32)   # the data edge fades out over 1.5° — no hard rectangle
        lay = lambda A: cv2.remap(np.ascontiguousarray(A, np.float32), gx, gy, cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE)
        if kind == 'harorat':
            T2 = lay(at('2t', h)); col = LT[np.clip((T2 - tlo) / (thi - tlo) * 255, 0, 255).astype(np.uint8)].astype(np.float32); al = (0.72 * inb)[..., None]; img = img * (1 - al) + col * al
        if kind == 'yogin':
            if 'tcc' in F:   # cloud: white and grey-blue translucent layers, under the precipitation
                cl = np.clip(lay(at('tcc', h)) / 100, 0, 1)[..., None] * inb[..., None]; a1 = cl ** 1.2 * 0.62
                img = img * (1 - a1) + (np.array([246, 248, 251], np.float32) * (1 - cl * 0.35) + np.array([176, 190, 208], np.float32) * cl * 0.35) * a1
            s0, s1 = interval(h); v = (h - s0) / 3.0; da = (ramp(v, 0, 0.12) if s0 > h0 else 1) * (1 - ramp(v, 0.88, 1.0) if s1 < h0 + 72 else 1)
            P3 = lay(F['tp'][SI[s1]] - F['tp'][SI[s0]]); ib = np.digitize(P3, PB) - 1; m = (ib >= 0) & inb; ib = np.clip(ib, 0, 5)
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
                PS.step(Cam(*cam_at(pf / FPS), cy=CY), lambda x, y: sample(U_, x, y, *GR), lambda x, y: sample(V_, x, y, *GR), lambda x, y: [(0.10, 0.16, 0.24, 0.55)] * len(x), 1800.0 * 0.5, draw=fi - pf < 30, width=1.6, decay=0.88)
            PS.over(bgra, 1.0)
        D = Draw(bgra, C); c = D.c; D.borders(G, min(1.0, max(0.0, (R_ - 700) / 1500)))
        if kind == 'harorat':   # isotherms every 2 °C, 0 °C bold
            import contourpy
            Tm = at('2t', h); gen = contourpy.contour_generator(z=Tm, name='serial')
            for lev in range(-30, 32, 2):
                for seg in gen.lines(lev):
                    if len(seg) > 6: D.poly(np.stack([GR[2] + seg[:, 0] * GR[3], GR[0] + seg[:, 1] * GR[1]], 1), (0.05, 0.30, 0.65, 0.95) if lev == 0 else (0.25, 0.25, 0.25, 0.28), 2.8 if lev == 0 else 0.8)
        # the 14 centres with their value at this hour
        ca_ = ramp(R_, 2800, 4000)
        for nm, lo_, la_ in CENTRES:
            xs, ys, vs = C.fwd([lo_], [la_])
            if not vs[0] or ca_ <= 0.01: continue
            c.new_path(); c.arc(xs[0], ys[0], 6.5, 0, 6.283); c.set_source_rgba(*YEL, ca_); c.fill_preserve(); c.set_source_rgba(*INK, 0.75 * ca_); c.set_line_width(1.4); c.stroke()
            if kind == 'harorat': val = fmt_t(float(sample(at('2t', h), [lo_], [la_], *GR)[0]))
            elif kind == 'shamol': val = f"{math.hypot(float(sample(at('10u', h), [lo_], [la_], *GR)[0]), float(sample(at('10v', h), [lo_], [la_], *GR)[0])):.0f} m/s"
            else:
                s0, s1 = interval(h); v_ = float(sample(F['tp'][SI[s1]] - F['tp'][SI[s0]], [lo_], [la_], *GR)[0]); val = f"{v_:.1f}".replace('.', ',') + ' mm' if v_ >= 0.1 else ''
            dx, dy, al_ = OFF[nm]; lab = nm + (f"  {val}" if val else '')
            D.halo(lab, xs[0] + dx, ys[0] + dy, 20 if nm != 'Toshkent' else 24, INK, ca_, al=al_, hw=5)
        # ---- fixed graphics ----
        c.rectangle(0, 0, FW, 80); c.set_source_rgba(1, 1, 1, 0.95); c.fill(); c.rectangle(0, 77, FW, 3); c.set_source_rgb(*GOLD); c.fill()
        x = 34 + D.text('OSMON', 34, 52, 30, INK) + 16; c.rectangle(x, 24, 2, 32); c.set_source_rgba(*INK, .2); c.fill(); D.text(X['title'], x + 18, 52, 26, BLUE, False)
        D.text(f"ECMWF IFS {str(Z['res']).replace('0p1', '0,1°').replace('0p25', '0,25°')} · hisob {run:%d.%m %H:%M} UTC", FW - 34, 52, 20, GREY, False, 'r')
        vt = run + dt.timedelta(hours=int(h)) + TZ
        D.panel(34, 96, 700, 96, 1.0); D.text(f"{WD['uz'][vt.weekday()]}, {vt.day}-{MON['uz'][vt.month - 1]} {vt.year}", 62, 138, 32, INK); D.text(f"{vt:%H}:00 · Toshkent vaqti (UTC+5)", 62, 174, 22, GREY, False)
        if kind == 'yogin':
            s0, s1 = interval(h); a0_, b0_ = run + dt.timedelta(hours=s0) + TZ, run + dt.timedelta(hours=s1) + TZ; D.text(f"{X['acc']}: {a0_:%H:%M}–{b0_:%H:%M}", 420, 174, 22, BLUE, True)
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
        # the chart (bottom right): the series drawn up to the current hour
        x0, y0, w, hh = FW - 34 - 430, 590, 430, 300; D.panel(x0, y0, w, hh, 1.0, accent=None); D.text(X['chart'], x0 + 20, y0 + 32, 17, INK)
        px0, px1, py0, py1 = x0 + 50, x0 + w - 20, y0 + 56, y0 + hh - 44; n = len(H); m_ = max(0, min(n - 1, int(round(h - h0))))
        if kind in ('harorat', 'shamol'):
            ser = tk_t if kind == 'harorat' else tk_w; ser2 = tk_g if kind == 'shamol' else None
            lo_, hi_ = math.floor(min(ser + (ser2 or [])) - 1), math.ceil(max(ser + (ser2 or [])) + 1); lo_, hi_ = (lo_, hi_) if hi_ > lo_ else (lo_ - 1, hi_ + 1)
            Xp = lambda i: px0 + (px1 - px0) * i / (n - 1); Yp = lambda v: py1 - (py1 - py0) * (v - lo_) / (hi_ - lo_)
            for v in range(lo_, hi_ + 1, max(1, (hi_ - lo_) // 5)): c.move_to(px0, Yp(v)); c.line_to(px1, Yp(v)); c.set_source_rgba(*GREY, 0.18); c.set_line_width(1); c.stroke(); D.text(str(v), px0 - 8, Yp(v) + 5, 13, GREY, False, 'r')
            for i in range(n):
                if (run + dt.timedelta(hours=H[i]) + TZ).hour == 0: c.move_to(Xp(i), py0); c.line_to(Xp(i), py1); c.set_source_rgba(*GREY, 0.35); c.set_line_width(1); c.stroke(); D.text(WD['uz'][(run + dt.timedelta(hours=H[i]) + TZ).weekday()], Xp(i) + 3, py1 + 22, 13, GREY, False, 'l')
            for s_, col in ((ser, WARM if kind == 'harorat' else BLUE), (ser2, (0.85, 0.25, 0.20))):
                if not s_: continue
                c.move_to(Xp(0), Yp(s_[0]))
                for i in range(1, m_ + 1): c.line_to(Xp(i), Yp(s_[i]))
                c.set_source_rgb(*col); c.set_line_width(3); c.stroke(); c.new_path(); c.arc(Xp(m_), Yp(s_[m_]), 6, 0, 6.283); c.fill()
            if kind == 'harorat':   # the day's highs and lows marked once the day has passed
                mids = [i for i in range(n) if (run + dt.timedelta(hours=H[i]) + TZ).hour == 0]; bounds = [0] + mids + [n]
                for d_, e_ in zip(bounds, bounds[1:]):
                    seg = ser[d_:e_]
                    if e_ - d_ >= 12 and m_ >= e_ - 1 and seg: i1 = d_ + int(np.argmax(seg)); i2 = d_ + int(np.argmin(seg)); D.text(fmt_t(ser[i1]), Xp(i1), Yp(ser[i1]) - 8, 14, WARM, True, 'c'); D.text(fmt_t(ser[i2]), Xp(i2), Yp(ser[i2]) + 18, 14, BLUE, True, 'c')
            if kind == 'shamol' and ser2: D.text(f"— {X['mean']}   — {X['gl']}", x0 + w - 20, y0 + 32, 14, GREY, False, 'r')
        else:
            mx = max(1.0, max(uz_p)); bw = (px1 - px0) / len(uz_p); cur = min(len(uz_p) - 1, int(max(0, h - h0 - 1e-6) // 3))
            for i, v in enumerate(uz_p[:cur + 1]):
                hb = (py1 - py0) * v / mx; c.rectangle(px0 + i * bw + 1, py1 - hb, bw - 2, hb); c.set_source_rgba(*((0.03, 0.57, 0.70) if i == cur else (0.55, 0.78, 0.85))); c.fill()
            D.text(f"maks. {mx:.1f}".replace('.', ',') + ' mm', px1, py0 - 4, 13, GREY, False, 'r')
            for i in range(len(uz_p)):
                if (run + dt.timedelta(hours=h0 + 3 * i) + TZ).hour < 3: D.text(WD['uz'][(run + dt.timedelta(hours=h0 + 3 * i) + TZ).weekday()], px0 + i * bw, py1 + 22, 13, GREY, False, 'l')
        # the 72-hour timeline (bottom): full weekday names, a marker moving every hour
        ty, th = FH - 92, 54; tw = FW - 68 - 470; t0l = run + dt.timedelta(hours=h0) + TZ; d0 = dt.datetime(t0l.year, t0l.month, t0l.day)
        for d_ in range(4):   # calendar days (local), each cell as wide as its hours inside the 72-hour window
            a_ = max(0.0, (d0 + dt.timedelta(days=d_) - t0l).total_seconds() / 3600); b_ = min(72.0, (d0 + dt.timedelta(days=d_ + 1) - t0l).total_seconds() / 3600)
            if b_ <= a_: continue
            xa, xb = 34 + tw * a_ / 72, 34 + tw * b_ / 72; vd = d0 + dt.timedelta(days=d_); D.rr(xa + 2, ty, xb - xa - 4, th, 10); c.set_source_rgba(1, 1, 1, 0.92); c.fill()
            lab = f"{WD['uz'][vd.weekday()]}, {vd.day}-{MON['uz'][vd.month - 1]}"
            if D.width(lab, 20) > xb - xa - 16: lab = WD['uz'][vd.weekday()] if D.width(WD['uz'][vd.weekday()], 20) < xb - xa - 12 else ''
            D.text(lab, (xa + xb) / 2, ty + 35, 20, INK, True, 'c')
        xm = 34 + tw * (h - h0) / 72; c.rectangle(xm - 2.5, ty - 8, 5, th + 8); c.set_source_rgb(*GOLD); c.fill(); c.move_to(xm - 9, ty - 18); c.line_to(xm + 9, ty - 18); c.line_to(xm, ty - 6); c.close_path(); c.fill()
        D.text('Soatlar orasidagi kadrlar — interpolyatsiya; yog‘in — 3 soatlik model yig‘indilari', 34, FH - 14, 14, GREY, False)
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
