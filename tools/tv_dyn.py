"""🎬 A dynamic TV forecast of Uzbekistan (20.12.2026, the owner: «no dynamics and no presentation»): the camera moves.

  0–3 s     the camera dives from Central Asia into Uzbekistan, the title slides in
  overview  the whole country today: 14 symbols pop in one after another
  tour      the camera flies west → centre → east; the cards are big; in each region the day turns into the night
  main      the camera zooms on the day's main event (snow, a hard frost, the warmest place) with a banner
  tomorrow  the whole country tomorrow
  summary   three days for Tashkent, Samarkand and Nukus sliding in

The rain and snow drift under it all (ECMWF IFS HRES, 3-hour steps, moved along their own motion). Music: the pad with a soft beat.
Usage: python tools/tv_dyn.py OUT e7p.npz e7w.npz [--fixture] [--langs ru,uz] [--stills 2,9] [--procs 2]  → OUT/dyn_<lang>.mp4
"""
import sys, os, math, pathlib, argparse, subprocess, wave, datetime as dt
import numpy as np, cv2
import cairocffi as cairo
import sys as _sb, pathlib as _pb; _sb.path.insert(0, str(_pb.Path(__file__).resolve().parents[1])); import prob.brand as BR_  # 21.12.2026: the Osmon logo and seal (assets/brand)
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import globe_video as G
import tv_video as V
from tv_video import TX, CITY, LANGI, NAVY, ACCENT, WHITE, INK, MUTED, text, rrect, ease, pop, tcol, symbol, font

FPS = 25; W, H = 1920, 1080; S = 3   # the base map is drawn at S× and the camera crops it
TZ = G.TZ
WEST, CENTRE, EAST = [10, 11, 12, 13], [3, 4, 8, 9], [0, 1, 2, 5, 6, 7]
EXTRA = {'ru': dict(region=['Запад', 'Центр и юг', 'Ташкент и долина'], main='Главное', now='Сейчас', snowin='Снег', rainin='Дождь', frost='Мороз до', warm='Теплее всего',
                    mm='мм', night='Ночью', day='Днём', evening='Вечером', morning='Утром', overview='Сегодня', tmr='Завтра', week='3 дня'),
         'uz': dict(region=['G‘arb', 'Markaz va janub', 'Toshkent va vodiy'], main='Asosiysi', now='Hozir', snowin='Qor', rainin='Yomg‘ir', frost='Sovuq', warm='Eng iliq',
                    mm='mm', night='Kechasi', day='Kunduzi', evening='Kechqurun', morning='Ertalab', overview='Bugun', tmr='Ertaga', week='3 kun')}
PART = {2: 'night', 8: 'morning', 14: 'day', 20: 'evening'}


def sm(x): x = min(1, max(0, x)); return x * x * x * (x * (x * 6 - 15) + 10)   # smoother step: camera moves start and stop softly


def nm(L, j): return CITY[j][2][LANGI[L]].replace(' viloyati', '').replace(' обл.', '')


class Dyn:
    def __init__(s, D, L):
        s.D, s.L, s.X, s.E = D, L, TX[L], EXTRA[L]
        s.M = V.Map(W * S, H * S, (0, 0, W * S, H * S), span=(47.0, 82.0, 32.0, 51.5)); s.M.g = D.g
        s.mx, s.my = s.M.remap(4 * S)           # the fields on a 960×540 grid of the base
        s.base = s.M.base[..., :3].copy()
        sl = V.slot_hours(D, 3); s.sl = sl
        day0 = [x for x in sl if x[1].hour == 14][:2] or sl[:2]; night0 = [x for x in sl if x[1].hour == 2 and x[0] > day0[0][0]][:1] or sl[1:2]
        s.today, s.night = day0[0], night0[0]; s.tmr = day0[1] if len(day0) > 1 else sl[min(len(sl) - 1, 6)]
        s.cache = {}
        A = np.array([s.M.xy(lo, la) for la, lo, _ in CITY]); s.A = A
        zw = 0.86 * W * S / (A[:, 0].max() - A[:, 0].min() + 260 * S)   # the whole country fills the frame
        whole = ((A[:, 0].min() + A[:, 0].max()) / 2 + 30 * S, (A[:, 1].min() + A[:, 1].max()) / 2 - 20 * S, zw)
        def cam_of(ix, z): P = A[ix]; return ((P[:, 0].min() + P[:, 0].max()) / 2, (P[:, 1].min() + P[:, 1].max()) / 2, z)
        s.main = s._main()
        # the timeline: (start, end, kind, args)
        T = []; t = 0
        T.append((t, t + 3.0, 'intro', dict(c0=(whole[0], whole[1], zw * 0.72), c1=whole))); t += 3.0
        T.append((t, t + 4.5, 'over', dict(cam=whole, slot=s.today, title=s.E['overview']))); t += 4.5
        for k, (ix, z) in enumerate(((WEST, zw * 1.6), (CENTRE, zw * 1.9), (EAST, zw * 2.2))):
            T.append((t, t + 1.2, 'fly', dict(c0=T[-1][3].get('cam', T[-1][3].get('c1')), c1=cam_of(ix, z)))); t += 1.2
            T.append((t, t + 4.6, 'region', dict(cam=cam_of(ix, z), ix=ix, k=k))); t += 4.6
        mc = (A[s.main[0], 0], A[s.main[0], 1], zw * 2.5)
        T.append((t, t + 1.2, 'fly', dict(c0=T[-1][3]['cam'], c1=mc))); t += 1.2
        T.append((t, t + 4.2, 'main', dict(cam=mc))); t += 4.2
        T.append((t, t + 1.3, 'fly', dict(c0=mc, c1=whole))); t += 1.3
        T.append((t, t + 4.5, 'over', dict(cam=whole, slot=s.tmr, title=s.E['tmr']))); t += 4.5
        T.append((t, t + 3.0, 'outro', dict(cam=whole))); t += 3.0   # 20.12.2026 (the owner): no 3-day table at the end (it read as a meteogram)
        s.TL, s.T = T, t
        s.h0, s.h1 = s.today[0] - 3, s.tmr[0] + 3

    def pts(s, h):
        k = round(h, 2)
        if k not in s.cache: s.cache[k] = [V.at_point(s.D, h, la, lo) for la, lo, _ in CITY]
        return s.cache[k]

    def _main(s):
        """the main event of the next 24 h: the most snow / rain, else the hardest frost, else the warmest place"""
        hs = [x[0] for x in s.sl[:5]]; P = [s.pts(h) for h in hs]
        tot = [sum(p[j][2] for p in P) for j in range(len(CITY))]; j = int(np.argmax(tot))
        if tot[j] >= 1.0:
            snow = max(P, key=lambda p: p[j][2])[j][0] < 0.5   # snow or rain by the temperature when it falls hardest
            return j, (s.E['snowin'] if snow else s.E['rainin']) + f' · {nm(s.L, j)}', f"{tot[j]:.0f} {s.E['mm']}".replace('0 ', '<1 ') if tot[j] >= 1 else '', 'snow' if snow else 'rain'
        tn = [min(p[j][0] for p in P) for j in range(len(CITY))]; j = int(np.argmin(tn))
        if tn[j] <= -5: return j, f"{s.E['frost']} {round(tn[j])}° · {nm(s.L, j)}".replace('-', '−'), '', 'frost'
        tx = [max(p[j][0] for p in P) for j in range(len(CITY))]; j = int(np.argmax(tx))
        return j, f"{s.E['warm']}: {nm(s.L, j)} {round(tx[j]):+d}°".replace('-', '−'), '', 'warm'

    # ------------------------------------------------------------ the picture
    def affine(s, cam):
        cx, cy, z = cam; k = z / S
        return np.float32([[k, 0, W / 2 - cx * k], [0, k, H / 2 - cy * k]])

    def scr(s, cam, p):
        cx, cy, z = cam; k = z / S; return (W / 2 + (p[0] - cx) * k, H / 2 + (p[1] - cy) * k)

    def ground(s, cam, h):
        Mx = s.affine(cam); img = cv2.warpAffine(s.base, Mx, (W, H), flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_CONSTANT, borderValue=(201, 217, 219))
        col, a = s.field(h); M4 = Mx.copy(); M4[:, :2] *= 4 * S        # the field grid is 1/(4S) of the base
        a = cv2.warpAffine(a, M4, (W, H), flags=cv2.INTER_CUBIC); col = cv2.warpAffine(col, M4, (W, H), flags=cv2.INTER_LINEAR)
        f = img.astype(np.float32) / 255; f = f * (1 - a[..., None]) + col[..., ::-1] * a[..., None]
        return (np.clip(f, 0, 1) * 255).astype(np.uint8)

    def field(s, h):
        D = s.D; R = cv2.remap(G.rain_at(D, h).astype(np.float32), s.mx, s.my, cv2.INTER_LINEAR, borderMode=cv2.BORDER_WRAP) * 3
        T = cv2.remap(G.at(D, D.T, D.ts, h).astype(np.float32), s.mx, s.my, cv2.INTER_LINEAR, borderMode=cv2.BORDER_WRAP)
        C = cv2.remap(G.at(D, D.C, D.ts, h).astype(np.float32), s.mx, s.my, cv2.INTER_LINEAR, borderMode=cv2.BORDER_WRAP)
        R, T, C = (cv2.GaussianBlur(x, (0, 0), 2.6) for x in (R, T, C))   # no blocky 0.25° cells
        ca = np.clip((C - 45) / 55, 0, 1) * 0.32; ra = np.clip(np.log1p(np.maximum(R - 0.1, 0)) / math.log1p(6), 0, 1) ** 0.7 * 0.8
        snow = (T < 0.5)[..., None]; rc = np.where(snow, np.array([0.98, 0.96, 1.0]), np.array([0.2, 0.47, 0.92])); rc = np.where(snow & (ra[..., None] > 0.45), np.array([0.8, 0.76, 1.0]), rc)
        a = ra + ca * (1 - ra); col = (rc * ra[..., None] + (ca * (1 - ra))[..., None]) / np.maximum(a, 1e-6)[..., None]
        return col.astype(np.float32), a.astype(np.float32)

    def hour(s, t):  # the model time runs on through the film: today's day → tomorrow's day
        return s.h0 + (s.h1 - s.h0) * min(1, max(0, t / s.T))

    def frame(s, t):
        seg = next((x for x in s.TL if x[0] <= t < x[1]), s.TL[-1]); t0, t1, kind, a = seg; u = t - t0; du = t1 - t0
        if kind in ('intro', 'fly'): cam = tuple(p + (q - p) * sm(u / du) for p, q in zip(a['c0'], a['c1']))
        else: cam = a['cam']; cam = (cam[0], cam[1], cam[2] * (1 + 0.03 * u / du))    # a slow push-in while holding
        img = s.ground(cam, s.hour(t)); bgra = np.dstack([img, np.full((H, W), 255, np.uint8)]).copy()
        surf = cairo.ImageSurface.create_for_data(memoryview(bgra.reshape(-1)), cairo.FORMAT_ARGB32, W, H); c = cairo.Context(surf)
        getattr(s, 'd_' + kind)(c, cam, u, du, a, t); s.brand(c, t)
        surf.flush(); return bgra[..., :3]

    # ------------------------------------------------------------ the pieces
    def brand(s, c, t):
        a = ease((t - 2.4) / 0.5)
        if a <= 0: return
        rrect(c, 34, 30, 350, 62, 14); c.set_source_rgba(*NAVY, 0.94 * a); c.fill(); BR_.cairo_png(c, cairo, 'mark.png', 66, 61, 44, a); text(c, 'osmon', 96, 73, 32, WHITE, True, 'l', a); text(c, s.X['uzb'], 214, 73, 20, (0.85, 0.9, 1.0), True, 'l', a)
        text(c, s.X['src'], W - 36, H - 26, 18, WHITE, False, 'r', 0.85 * a); BR_.cairo_png(c, cairo, 'seal.png', W - 100, H - 125, 120, 0.95 * a)

    def title(s, c, big, small, u, du, y=H - 150, accent=ACCENT):
        """a lower-third that slides in from the left and out at the end"""
        a = ease(u / 0.45) * (1 - ease((u - du + 0.35) / 0.35)); x = 40 - 600 * (1 - sm(u / 0.5))
        font(c, 44, True); w = max(c.text_extents(big)[4], 0) + 90; font(c, 24, False); w = max(w, c.text_extents(small)[4] + 90)
        rrect(c, x, y, w, 108, 16); c.set_source_rgba(*NAVY, 0.95 * a); c.fill(); c.set_source_rgba(*accent, a); rrect(c, x, y, 14, 108, 7); c.fill()
        text(c, big, x + 38, y + 52, 44, WHITE, True, 'l', a); text(c, small, x + 38, y + 88, 24, (0.8, 0.87, 1.0), False, 'l', a)

    def card(s, c, x, y, kind, tt, name, a, sc, night, big=1.0, t=0):
        if a <= 0: return
        w, h = 230 * big, 132 * big; c.save(); c.translate(x, y); c.scale(sc, sc)
        c.set_source_rgba(0, 0, 0, 0.18 * a); rrect(c, -w / 2 + 4, -h / 2 + 6, w, h, 22 * big); c.fill()
        c.set_source_rgba(1, 1, 1, 0.93 * a); rrect(c, -w / 2, -h / 2, w, h, 22 * big); c.fill()
        symbol(c, kind, -w / 2 + 62 * big, -10 * big, 84 * big, t, a, night)
        c.set_source_rgba(*tcol(tt), a); rrect(c, 8 * big, -h / 2 + 14 * big, w / 2 - 22 * big, 74 * big, 16 * big); c.fill()
        text(c, f"{round(tt):+d}°".replace('-', '−').replace('+0', '0'), w / 4 - 3 * big, -h / 2 + 66 * big, 46 * big, WHITE, True, 'c', a)
        text(c, name, 0, h / 2 - 16 * big, 22 * big, INK, True, 'c', a); c.restore()

    def dot(s, c, p, a=1.0):
        c.set_source_rgba(1, 1, 1, a); c.arc(p[0], p[1], 7, 0, 2 * math.pi); c.fill(); c.set_source_rgba(*NAVY, a); c.arc(p[0], p[1], 4, 0, 2 * math.pi); c.fill()

    def place(s, cam, ix, bw, bh):
        """screen positions of the cards for these places, none covering another, all inside the frame"""
        A = np.array([s.scr(cam, s.A[j]) for j in ix]); A[:, 1] -= bh * 0.55; P = A.copy()
        for _ in range(300):
            for i in range(len(P)):
                for j in range(i + 1, len(P)):
                    d = P[j] - P[i]; ox, oy = bw - abs(d[0]), bh - abs(d[1])
                    if ox > 0 and oy > 0:
                        m = np.array([math.copysign(ox / 2 + 1, d[0] or 1), 0]) if ox / bw < oy / bh else np.array([0, math.copysign(oy / 2 + 1, d[1] or 1)])
                        P[i] -= m / 2; P[j] += m / 2
            P += (A - P) * 0.03; P[:, 0] = np.clip(P[:, 0], bw / 2 + 30, W - bw / 2 - 30); P[:, 1] = np.clip(P[:, 1], bh / 2 + 110, H - bh / 2 - 180)
        return P

    def slotname(s, x): return s.E[PART.get(x[1].hour, 'day')]

    def when(s, x): return f"{s.X['days'][x[1].weekday()]}, {x[1].day} {s.X['mon'][x[1].month - 1]} · {x[1].hour:02d}:00"

    # ------------------------------------------------------------ the scenes
    def d_intro(s, c, cam, u, du, a, t):
        k = ease(u / 0.5) * (1 - ease((u - du + 0.6) / 0.6))
        c.set_source_rgba(*NAVY, 0.45 * k); c.paint()
        x = W / 2 + 500 * (1 - sm(u / 0.7)); text(c, s.X['title'], x, H / 2 - 20, 96, WHITE, True, 'c', k)
        x2 = W / 2 - 500 * (1 - sm((u - 0.2) / 0.7)); text(c, f"{s.X['uzb']} · {s.E['week']}", x2, H / 2 + 60, 44, (1.0, 0.8, 0.5), True, 'c', k)
        c.set_source_rgba(*ACCENT, k); w = 420 * sm((u - 0.3) / 0.6); c.rectangle(W / 2 - w / 2, H / 2 + 90, w, 6); c.fill()

    def d_over(s, c, cam, u, du, a, t):
        x = a['slot']; P = s.pts(x[0]); night = x[1].hour in (2, 20); pos = s.place(cam, list(range(14)), 150, 96)
        for j in range(14):
            p = s.scr(cam, s.A[j]); d = 0.25 + j * 0.06; aj = ease((u - d) / 0.3) * (1 - ease((u - du + 0.3) / 0.3)); self_sc = pop((u - d) / 0.45)
            if aj > 0:
                c.set_source_rgba(*NAVY, 0.6 * aj); c.set_line_width(2); c.move_to(*p); c.line_to(*pos[j]); c.stroke(); s.dot(c, p, aj)
            s.card(c, pos[j][0], pos[j][1], P[j][1], P[j][0], nm(s.L, j), aj, max(0.3, self_sc), night, 0.62, t)
        s.title(c, f"{a['title']} · {s.slotname(x)}", s.when(x), u, du)

    def d_fly(s, c, cam, u, du, a, t): pass

    def d_region(s, c, cam, u, du, a, t):
        ix = a['ix']; half = du / 2; x = s.today if u < half else s.night; v = u if u < half else u - half
        P = s.pts(x[0]); night = x[1].hour in (2, 20); pos = s.place(cam, ix, 250, 150)
        for n, j in enumerate(ix):
            p = s.scr(cam, s.A[j]); d = 0.1 + n * 0.08; aj = ease((v - d) / 0.3)
            if u >= half: aj = 1.0  # at the turn the cards stay and flip
            out = 1 - ease((u - du + 0.3) / 0.3); flip = abs(math.cos(math.pi * min(1, max(0, (u - half) / 0.5)))) if half <= u < half + 0.5 else 1.0
            c.set_source_rgba(*NAVY, 0.6 * aj * out); c.set_line_width(2.5); c.move_to(*p); c.line_to(*pos[n]); c.stroke(); s.dot(c, p, aj * out)
            if half <= u < half + 0.25: P_ = s.pts(s.today[0]); kind, tt, nt = P_[j][1], P_[j][0], s.today[1].hour in (2, 20)
            else: kind, tt, nt = P[j][1], P[j][0], night
            c.save(); c.translate(pos[n][0], pos[n][1]); c.scale(1, max(0.05, flip)); c.translate(-pos[n][0], -pos[n][1])
            s.card(c, pos[n][0], pos[n][1], kind, tt, nm(s.L, j), aj * out, max(0.3, pop((v - d) / 0.45)) if u < half else 1.0, nt, 1.0, t); c.restore()
        s.title(c, f"{s.E['region'][a['k']]} · {s.slotname(x)}", s.when(x), u, du, accent=(0.4, 0.75, 1.0) if night else ACCENT)

    def d_main(s, c, cam, u, du, a, t):
        j, big, small, kind = s.main; p = s.scr(cam, s.A[j]); k = ease(u / 0.4) * (1 - ease((u - du + 0.3) / 0.3))
        for r in range(3):  # pulsing rings on the place
            q = ((u * 0.9 + r / 3) % 1); c.set_source_rgba(*ACCENT, (1 - q) * 0.8 * k); c.set_line_width(5); c.arc(p[0], p[1], 20 + q * 120, 0, 2 * math.pi); c.stroke()
        s.dot(c, p, k)
        x = W / 2; y = 200; w = 1100 * sm(u / 0.5)
        rrect(c, x - w / 2, y - 70, w, 140, 22); c.set_source_rgba(*NAVY, 0.95 * k); c.fill()
        if u > 0.3:
            text(c, s.E['main'].upper() if s.L == 'en' else s.E['main'], x, y - 22, 26, ACCENT, True, 'c', k)
            text(c, big, x, y + 38, 52, WHITE, True, 'c', k * ease((u - 0.3) / 0.3))
        if small: tg = f"{small}"; rrect(c, p[0] + 30, p[1] - 70, 190, 64, 16); c.set_source_rgba(1, 1, 1, 0.95 * k); c.fill(); text(c, tg, p[0] + 125, p[1] - 26, 38, NAVY, True, 'c', k)

    def d_outro(s, c, cam, u, du, a, t):
        k = ease(u / 0.6); c.set_source_rgba(*NAVY, 0.55 * k); c.paint()
        text(c, 'osmon', W / 2, H / 2 - 10, 96, WHITE, True, 'c', k); text(c, '@osmon_obhavo · @ObHavo_ECMWF_bot', W / 2, H / 2 + 60, 36, (1.0, 0.8, 0.5), True, 'c', k)

    def d_summary(s, c, cam, u, du, a, t):
        k = ease(u / 0.5); c.set_source_rgba(0.96, 0.97, 0.99, 0.95 * k); c.paint()
        now = dt.datetime.now(dt.timezone.utc) + dt.timedelta(hours=TZ); days = [(now + dt.timedelta(days=i)).date() for i in range(3)]
        text(c, f"{s.E['week']} · {s.X['uzb']}", 80, 140, 56, NAVY, True, 'l', k)
        for r, j in enumerate((0, 4, 13)):
            la, lo, _ = CITY[j]; dd = G.daily(s.D, la, lo, days); y = 230 + r * 255; x0 = 80 - 1400 * (1 - sm((u - 0.3 - r * 0.25) / 0.6)); ar = ease((u - 0.3 - r * 0.25) / 0.4)
            rrect(c, x0, y, W - 160, 225, 28); c.set_source_rgba(1, 1, 1, ar); c.fill(); c.set_source_rgba(*NAVY, ar); rrect(c, x0, y, 16, 225, 8); c.fill()
            text(c, nm(s.L, j), x0 + 50, y + 125, 50, INK, True, 'l', ar)
            for i, row in enumerate(dd[:3]):
                d, tx, tn, ic, pr, _w = row; xx = x0 + 640 + i * 400
                text(c, f"{s.X['dshort'][d.weekday()]} {d.day}", xx + 60, y + 52, 26, MUTED, True, 'c', ar); symbol(c, ic, xx + 60, y + 130, 110, t, ar)
                text(c, f"{round(tx):+d}°".replace('-', '−').replace('+0', '0'), xx + 230, y + 125, 56, tcol(tx), True, 'c', ar)
                text(c, f"{round(tn):+d}°".replace('-', '−').replace('+0', '0'), xx + 230, y + 178, 34, MUTED, True, 'c', ar)


# ------------------------------------------------------------ music: the pad + a soft beat
def music_with_beat(path, seconds, bells):
    import music
    music.make(str(path), seconds + 1, bells=bells)
    with wave.open(str(path)) as f: sr, ch, n = f.getframerate(), f.getnchannels(), f.getnframes(); x = np.frombuffer(f.readframes(n), np.int16).reshape(-1, ch).astype(np.float32) / 32768
    bpm = 96; beat = 60 / bpm; t = np.arange(int(0.25 * sr)) / sr
    kick = np.sin(2 * np.pi * (52 + 70 * np.exp(-t * 28)) * t) * np.exp(-t * 11) * 0.30
    rng = np.random.default_rng(3); hat = rng.normal(0, 1, int(0.06 * sr)) * np.exp(-np.arange(int(0.06 * sr)) / sr * 70) * 0.05
    hat = np.diff(hat, prepend=0)
    k = 0
    while k * beat < seconds - 1.5:
        tb = k * beat; i = int(tb * sr); fade = min(1, tb / 3, (seconds - tb) / 3)
        if k % 2 == 0: x[i:i + len(kick)] += (kick[:len(x) - i] * fade)[:, None]
        j = int((tb + beat / 2) * sr); x[j:j + len(hat)] += (hat[:len(x) - j] * fade)[:, None]
        k += 1
    x /= max(1.0, np.abs(x).max() / 0.6)
    with wave.open(str(path), 'w') as f: f.setnchannels(ch); f.setsampwidth(2); f.setframerate(sr); f.writeframes((x * 32767).astype(np.int16).tobytes())


_J = {}


def _seg(b):
    F = _J['F']; n0, n1, path = b
    p = subprocess.Popen(['ffmpeg', '-loglevel', 'error', '-y', '-f', 'rawvideo', '-pix_fmt', 'bgr24', '-s', f'{W}x{H}', '-r', str(FPS), '-i', '-', '-c:v', 'libx264', '-preset', 'veryfast', '-crf', '20', '-pix_fmt', 'yuv420p', path], stdin=subprocess.PIPE)
    for i in range(n0, n1): p.stdin.write(np.ascontiguousarray(F.frame(i / FPS)).tobytes())
    p.stdin.close(); p.wait(); return path


def main():
    ap = argparse.ArgumentParser(); ap.add_argument('out'); ap.add_argument('npz', nargs='*'); ap.add_argument('--fixture', action='store_true')
    ap.add_argument('--langs', default='ru,uz'); ap.add_argument('--stills', default=''); ap.add_argument('--procs', type=int, default=2)
    a = ap.parse_args(); out = pathlib.Path(a.out); out.mkdir(parents=True, exist_ok=True)
    D = G.fixture() if a.fixture else G.load(a.npz[0], a.npz[1])
    if getattr(D, 'K', None) is None: D.K = None
    G.warm_flows(D)
    import multiprocessing as mp
    for L in a.langs.split(','):
        F = Dyn(D, L); print(L, f'{F.T:.1f} s', 'main:', F.main[1], flush=True)
        if a.stills:
            for sec in a.stills.split(','): cv2.imwrite(str(out / f'still_dyn_{L}_{sec}.jpg'), F.frame(float(sec)), [cv2.IMWRITE_JPEG_QUALITY, 88])
            continue
        n = int(F.T * FPS); k = max(1, a.procs); bounds = [(n * j // k, n * (j + 1) // k, str(out / f'_s_{L}_{j}.mp4')) for j in range(k)]; _J['F'] = F
        with mp.get_context('fork').Pool(k) as pool: parts = pool.map(_seg, bounds)
        lst = out / f'_l_{L}.txt'; lst.write_text(''.join(f"file '{pathlib.Path(p).name}'\n" for p in parts)); wav = out / f'_m_{L}.wav'
        music_with_beat(wav, F.T, [x[0] for x in F.TL if x[2] in ('over', 'region', 'main', 'outro')])
        dst = out / f'dyn_{L}.mp4'
        subprocess.run(['ffmpeg', '-loglevel', 'error', '-y', '-f', 'concat', '-safe', '0', '-i', str(lst), '-i', str(wav), '-map', '0:v', '-map', '1:a', '-c:v', 'copy', '-c:a', 'aac', '-b:a', '128k',
                        '-af', f'afade=t=out:st={F.T - 1.5:.2f}:d=1.5', '-shortest', '-movflags', '+faststart', str(dst)], check=True)
        for p_ in parts: os.remove(p_)
        lst.unlink(); wav.unlink(); print('done', dst.name, dst.stat().st_size, flush=True)


if __name__ == '__main__':
    main()
