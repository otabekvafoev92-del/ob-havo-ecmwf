"""OSMON · Yanvar prognozi — the film v2 (animated): January day by day — the pressure pattern, H / L, the daily precipitation (rain /
snow), the 2 m temperature and the 700 hPa wind as moving particles; the decade cards; Tashkent day by day; the month's accumulation.
  python3 tools/jan/film.py DIR LANG OUT.mp4 [--part i/n | --join PARTDIR | --peek t1,t2,…]
Every value drawn comes from the model arrays (NOAA GEFS 35-day ensemble mean; ECMWF ENS for the first days), jan.json and the 1991–2020
normals. Between two days the instantaneous fields are blended only to make the motion smooth; daily precipitation totals are never
blended: one day leaves, then the next one comes."""
import datetime as dt, json, math, pathlib, subprocess, sys
import numpy as np, cv2
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / 'synoptic')); sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]))
from render import FW, FH, FPS, INK, GREY, GOLD, BLUE, WARM, YEL, WD, CENTRES, Cam, lut_temp
from film import camera, mp3len
from motion_demo import RU
from fx import Globe, Particles, Draw, centres, encoder, sample, grid_xy, ramp, seq, CY
sys.path.insert(0, str(pathlib.Path(__file__).parent))
from jtext import tcat, pcat, CONF

TEAL = (0.05, 0.62, 0.52)
V = dict(globe=(40.0, 30.0, 380), ca=(66.0, 43.0, 1250), ca2=(67.0, 43.0, 1290), uz=(70.6, 41.2, 3300), acc=(66.2, 41.2, 3000))
X_ = {'uz': dict(show='Yanvar prognozi', dec=['1–10-yanvar', '11–20-yanvar', '21–31-yanvar'], date=lambda d: f"{d.day}-yanvar", tk='Toshkent', day='kunduzi', night='kechasi',
                 pr='Yog‘in', temp='Harorat', conf='Ishonchlilik', norm='me’yorning', vs='me’yordan', models='Modellar', rain='Yomg‘ir', snow='Qor',
                 lp='Yog‘ingarchilik, mm/kun (qor — taxminan, 2 m harorat bo‘yicha)', iso='Izobarlar har 4 gPa', moist='Nam havo oqimi', cold='Sovuq havo (Sibir antisikloni)', wind='Boshqa oqimlar', dsum='Dekada davomidagi yog‘in, mm', part='zarrachalar — 700 gPa shamoli',
                 ta='Harorat me’yordan farqi, °C', daily='O‘zbekiston bo‘yicha kunlik yog‘in, mm', chart='Toshkent · kunduzgi va tungi harorat, °C · yog‘in, mm',
                 nhi='me’yor (kunduzi)', nlo='me’yor (kechasi)', ehi='prognoz (kunduzi)', elo='prognoz (kechasi)', epr='yog‘in, mm', acc='Jami yog‘in, mm', upto='1-yanvardan',
                 src='Ma’lumotlar: NOAA GEFS (35 kun), ECMWF ansambli, NOAA CFSv2 · me’yor 1991–2020: NOAA CPC', note='Taxminiy uzoq muddatli prognoz — modellar asosida.',
                 smooth='kunlar orasidagi kadrlar — faqat silliq animatsiya uchun', tab=['Dekada', 'Harorat', 'Toshkent', 'Yog‘in', 'Ishonchlilik']),
      'ru': dict(show='Прогноз на январь', dec=['1–10 января', '11–20 января', '21–31 января'], date=lambda d: f"{d.day} января", tk='Ташкент', day='днём', night='ночью',
                 pr='Осадки', temp='Температура', conf='Надёжность', norm='от нормы', vs='от нормы', models='Модели', rain='Дождь', snow='Снег',
                 lp='Осадки, мм/сут (снег — оценочно, по температуре 2 м)', iso='Изобары через 4 гПа', moist='Влажный поток', cold='Холодный воздух (сибирский антициклон)', wind='Другие потоки', dsum='Осадки за декаду, мм', part='частицы — ветер 700 гПа',
                 ta='Отклонение от нормы, °C', daily='Суточные осадки по Узбекистану, мм', chart='Ташкент · температура днём и ночью, °C · осадки, мм',
                 nhi='норма (днём)', nlo='норма (ночью)', ehi='прогноз (днём)', elo='прогноз (ночью)', epr='осадки, мм', acc='Сумма осадков, мм', upto='с 1 января',
                 src='Данные: NOAA GEFS (35 дней), ансамбль ECMWF, NOAA CFSv2 · норма 1991–2020: NOAA CPC', note='Ориентировочный долгосрочный прогноз на основе моделей.',
                 smooth='кадры между днями — только для плавности', tab=['Декада', 'Температура', 'Ташкент', 'Осадки', 'Надёжность'])}
PB = [1, 2, 5, 10, 20, 40]   # from 1 mm/day: the ensemble mean spreads light amounts thinly
RAIN = [(165, 243, 252), (103, 232, 249), (34, 211, 238), (6, 182, 212), (8, 145, 178), (21, 94, 117)]
SNOW = [(237, 233, 254), (221, 214, 254), (196, 181, 253), (167, 139, 250), (139, 92, 246), (109, 40, 217)]
AB = [1, 5, 10, 20, 30, 50, 75]
ACOL = [(219, 234, 254), (165, 214, 255), (96, 165, 250), (37, 99, 235), (29, 78, 216), (91, 33, 182), (59, 7, 100)]
STEPS = [(-4, (37, 99, 235)), (-3, (59, 130, 246)), (-2, (96, 165, 250)), (-1, (147, 197, 253)), (0, (241, 245, 249)), (1, (254, 215, 170)), (2, (253, 186, 116)), (3, (251, 146, 60)), (4, (234, 88, 12)), (5, (194, 65, 12))]
LABELLED = ('Toshkent', 'Nukus', 'Urganch', 'Buxoro', 'Qarshi', 'Termiz', 'Samarqand', 'Andijon'); LEFT = ('Buxoro', 'Qarshi', 'Toshkent')
def tcol(v): return np.array(STEPS[int(np.clip(math.floor(v + 0.5) + 4, 0, 9))][1], np.float32)
def sg(v): r = round(v); return ('−' if r < 0 else '+' if r > 0 else '') + f"{abs(r)}°"
def sg1(v): return ('−' if v < -0.05 else '+' if v > 0.05 else '±') + f"{abs(v):.1f}".replace('.', ',') + '°'
def mm1(v): return f"{v:.1f}".replace('.', ',')


def plan(d, lang):
    S = json.load(open(d / 'script.json'))['scenes']; J = json.load(open(d / 'jan.json')); DEC = {R['k']: R for R in J['decades']}; sc = []; t0 = 0.0
    for s in S:
        mp3 = d / 'voice' / f"{lang}_{s['id']}.mp3"; dur = mp3len(mp3); k = s['kind']
        secs = max(6.0, dur + (3.0 if k in ('anim', 'intro', 'tk', 'acc') else 2.2))
        if k == 'acc': secs = max(secs, 12.0)
        sc.append(dict(s, title=s['title_' + lang], text=s[lang], dur=dur, secs=secs, t0=t0, t1=t0 + secs, mp3=str(mp3) if mp3.exists() else None)); t0 += secs
    keys = [(0.0, V['globe'])]
    for i, s in enumerate(sc):
        k = s['kind']; v0, v1 = {'intro': (V['ca'], V['ca2']), 'anim': (V['ca'], V['ca2']), 'tk': (V['ca'], V['ca']), 'end': (V['ca'], V['ca']), 'uz': (V['uz'], V['uz']), 'acc': (V['acc'], V['acc'])}[k]
        if k == 'intro': keys += [(s['t0'] + 0.62 * s['secs'], v0), (s['t1'], v1)]; continue
        far = keys[-1][1] != v0; keys += [(s['t0'] + (3.2 if far else 0.4 * s['secs']), v0), (s['t1'] if i < len(sc) - 1 else t0, v1)]
    return dict(sc=sc, total=t0, keys=keys, nf=int(round(t0 * FPS)))


def render(d, lang, out, frames, P, peek=False):
    X = X_[lang]; J = json.load(open(d / 'jan.json')); DEC = {R['k']: R for R in J['decades']}; sc = P['sc']; MO = {r['day']: r for r in J.get('month', [])}
    Dy = np.load(d / 'daily.npz'); days = [dt.date.fromisoformat(x) for x in Dy['days']]; f = {k: Dy[k].astype(np.float32) for k in ('t2', 'tp', 'msl', 'u700', 'v700', 'r700', 't850')}
    GR = (float(Dy['lat'][0]), -0.5, float(Dy['lon'][0]), 0.5)
    jan_i = [i for i, x in enumerate(days) if x.year == 2027 and x.month == 1]; CUM = np.cumsum(np.stack([f['tp'][i] for i in jan_i]), 0)
    SER = {nm: [float(sample(f['tp'][i], [lo_], [la_], *GR)[0]) for i in jan_i] for nm, lo_, la_ in CENTRES}
    LT, tlo, thi = lut_temp(); G = Globe(d / 'base'); cam_at = camera(P['keys'])
    def at_day(name, p):   # p: days since 1 January 00:00; daily means blended between two days (visual only)
        q = p - 0.5; i0 = int(math.floor(q)); w = q - i0; a = jan_i[0] + max(0, min(len(jan_i) - 1, i0)); b = jan_i[0] + max(0, min(len(jan_i) - 1, i0 + 1))
        return f[name][a] * (1 - w) + f[name][b] * w
    DM = {}
    for k_, R in DEC.items():
        ii = [i for i, x in enumerate(days) if x.year == 2027 and x.month == 1 and int(R['first'][-2:]) <= x.day <= int(R['last'][-2:])]
        DM[k_] = {n: f[n][ii].mean(0) for n in ('msl', 'u700', 'v700', 'r700', 't850')}; DM[k_]['tp'] = f['tp'][ii].sum(0); DM[k_]['cum'] = np.cumsum(f['tp'][ii], 0)
    def grow(sj, tt): return min(1.0, max(0.0, (tt - sj['t0'] - 0.8) / (0.6 * sj['secs'])))   # the decade's precipitation accumulating on the map
    def dayclock(sj, tt):
        R = DEC[sj['k']]; a = int(R['first'][-2:]) - 1; n = R['n_gefs']; u = min(0.99999, max(0.0, (tt - sj['t0']) / sj['secs'])); return a + u * n, a, n
    def accu(sj, tt): return min(1.0, max(0.0, (tt - sj['t0'] - 1.5) / (sj['secs'] * 0.7)))
    PS = {}; ff = None if peek else encoder(out)
    import time as _t; T0 = _t.time()
    for fi in frames:
        t = fi / FPS; si = max(i for i, s in enumerate(sc) if s['t0'] <= t + 1e-9); s = sc[si]
        lo0, la0, R_ = cam_at(t); C = Cam(lo0, la0, R_, cy=CY); ok, base, lon, lat = G.ground(C); img = base.copy()
        gx, gy = grid_xy(lon, lat, *GR); inb = ok & (gx >= 0) & (gx <= f['t2'].shape[2] - 1) & (gy >= 0) & (gy <= f['t2'].shape[1] - 1)
        lay = lambda A: cv2.remap(np.ascontiguousarray(A, np.float32), gx, gy, cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE)
        Wt = {si: 1.0}
        if si + 1 < len(sc) and t > s['t1'] - 0.6: r = ramp(t, s['t1'] - 0.6, s['t1'] + 0.6); Wt = {si: 1 - r, si + 1: r}
        elif si > 0 and t < s['t0'] + 0.6: r = ramp(t, s['t0'] - 0.6, s['t0'] + 0.6); Wt = {si - 1: 1 - r, si: r}
        anim = [(j, a) for j, a in Wt.items() if sc[j]['kind'] == 'anim']
        for j, a in anim:   # the decade's total precipitation, growing day by day within the decade (cumulative: no false intensities)
            Dk = DM[sc[j]['k']]; q = grow(sc[j], t) * (len(Dk['cum']) - 1e-6); i0 = int(q); w = q - i0
            A = lay((Dk['cum'][i0 - 1] if i0 > 0 else 0 * Dk['cum'][0]) + (Dk['cum'][i0] - (Dk['cum'][i0 - 1] if i0 > 0 else 0)) * w)
            ib = np.digitize(A, AB) - 1; m = (ib >= 0) & inb; al = (0.72 * a * m)[..., None]; img = img * (1 - al) + np.array(ACOL, np.float32)[np.clip(ib, 0, 6)] * al
        for j, a in Wt.items():
            if sc[j]['kind'] == 'acc':
                q = accu(sc[j], t) * (len(jan_i) - 1e-6); i0 = int(q); w = q - i0
                A = (CUM[i0 - 1] if i0 > 0 else 0 * CUM[0]) + f['tp'][jan_i[0] + i0] * w; A = lay(A); ib = np.digitize(A, AB) - 1; m = (ib >= 0) & inb
                al = (0.78 * a * m)[..., None]; img = img * (1 - al) + np.array(ACOL, np.float32)[np.clip(ib, 0, 6)] * al
            if sc[j]['kind'] in ('tk', 'end'): img = img * (1 - 0.4 * a) + 255 * 0.4 * a
        img = np.clip(img, 0, 255).astype(np.uint8); bgra = cv2.cvtColor(img, cv2.COLOR_RGB2BGRA)
        for j, a in anim:   # 700 hPa wind particles: moist air teal, cold air blue, other flows white
            sj = sc[j]; f0 = int(round(sj['t0'] * FPS))
            if PS.get('j') != j or PS['f'] > fi: PS.clear(); PS.update(j=j, p=Particles(5200, (25, 105, 22, 62), 31 + j), f=f0 - 30)
            Dk = DM[sj['k']]
            while PS['f'] < fi:
                PS['f'] += 1; tt = PS['f'] / FPS; U_, V_, RH, T8 = Dk['u700'], Dk['v700'], Dk['r700'], Dk['t850']
                def colf(x, y, RH=RH, T8=T8):
                    rh = sample(RH, x, y, *GR); t8 = sample(T8, x, y, *GR)
                    return [(0.04, 0.75, 0.62, 0.95) if r_ >= 70 else (0.35, 0.45, 1.0, 0.9) if t_ <= -12 else (1, 1, 1, 0.75) for r_, t_ in zip(rh, t8)]
                PS['p'].step(Cam(*cam_at(tt), cy=CY), lambda x, y: sample(U_, x, y, *GR), lambda x, y: sample(V_, x, y, *GR), colf, 1500.0, draw=fi - PS['f'] < 36)
            PS['p'].over(bgra, a)
        D = Draw(bgra, C); c = D.c; D.borders(G, min(1.0, max(0.0, (R_ - 700) / 1500)))
        for j, a in anim:
            sj = sc[j]; ts = t - sj['t0']; R = DEC[sj['k']]; M = DM[sj['k']]['msl']; D.isobars(M, *GR, a)
            for n_, (pts, col, lab) in enumerate(((R.get('moist_path', [])[::-1], (0.04, 0.62, 0.52), X['moist']), (R['cold_path'] if R.get('cold_from_high') else [], (0.27, 0.32, 0.86), X['cold']))):
                if len(pts) < 10: continue
                Q = D.arrow(pts, col, a, w=14, grow=ramp(ts, 1.5 + 1.5 * n_, 3.5 + 1.5 * n_))
                if Q and ramp(ts, 3.0 + 1.5 * n_, 3.8 + 1.5 * n_) > 0: q0 = Q[len(Q) // 3]; D.halo(lab, q0[0], q0[1] - 26, 28, col, a * ramp(ts, 3.0 + 1.5 * n_, 3.8 + 1.5 * n_), hw=7)
            for kind, box, col in (('H', (40, 112, 33, 66), (0.10, 0.36, 0.80)), ('L', (22, 105, 25, 56), (0.84, 0.16, 0.16))):
                cc_ = [x for x in centres(M, *GR, box, kind, depth=3.0) if not (70 <= x[0] <= 106 and 26 <= x[1] <= 41) and not (66 <= x[0] <= 80 and 35 <= x[1] <= 41)]   # no centres over Tibet, Tarim, Pamir (sea-level pressure there is extrapolated)
                for lon_, lat_, pv, dep in cc_[:2 if kind == 'H' else 3]:
                    xs, ys, vs = C.fwd([lon_], [lat_]); aa = a * min(1.0, (dep - 3.0) / 2.0 + 0.3)
                    if vs[0] and 60 < xs[0] < FW - 60 and 240 < ys[0] < FH - 200: D.halo(kind, xs[0], ys[0] + 20, 64, col, aa, hw=8); D.halo(f"{pv:.0f}", xs[0], ys[0] + 50, 23, INK, aa, hw=6)
        ca_ = ramp(R_, 2400, 3200)
        for j, a in Wt.items():
            sj = sc[j]; aa = seq(a) * ca_
            if sj['kind'] != 'uz' or aa <= 0.01: continue
            Pl = DEC[sj['k']]['places']; pos = {}
            for nm, lo_, la_ in CENTRES:
                xs, ys, vs = C.fwd([lo_], [la_])
                if not vs[0]: continue
                pos[nm] = (xs[0], ys[0]); c.new_path(); c.arc(xs[0], ys[0], 13, 0, 6.283); c.set_source_rgba(*(tcol(Pl[nm]['d_t']) / 255), aa); c.fill_preserve(); c.set_source_rgba(*INK, 0.55 * aa); c.set_line_width(2); c.stroke()
            for nm in LABELLED:
                if nm not in pos: continue
                x_, y_ = pos[nm]; left = nm in LEFT; y_ += 16 if nm == 'Samarqand' else -14 if nm == 'Toshkent' else 0
                D.halo(sg1(Pl[nm]['d_t']), x_ + (-18 if left else 18), y_ + 2, 24, INK, aa, al='r' if left else 'l'); D.halo(RU[nm] if lang == 'ru' else nm, x_ + (-18 if left else 18), y_ + 22, 17, GREY, aa, al='r' if left else 'l', hw=5)
        for j, a in Wt.items():
            sj = sc[j]
            if sj['kind'] != 'acc' or a <= 0.01: continue
            q = accu(sj, t) * (len(jan_i) - 1e-6); i0 = int(q); w = q - i0
            for nm, lo_, la_ in CENTRES:
                if nm not in LABELLED: continue
                ser = SER[nm]; v = sum(ser[:i0]) + ser[min(i0, len(ser) - 1)] * w; xs, ys, vs = C.fwd([lo_], [la_])
                if vs[0]:
                    c.new_path(); c.arc(xs[0], ys[0], 7, 0, 6.283); c.set_source_rgba(*YEL, a); c.fill_preserve(); c.set_source_rgba(*INK, 0.7 * a); c.set_line_width(1.4); c.stroke()
                    left = nm in LEFT; D.halo(f"{v:.0f} mm", xs[0] + (-14 if left else 14), ys[0] + 8, 26, INK, a, al='r' if left else 'l', hw=7)
        # ---- the fixed graphics ----
        c.rectangle(0, 0, FW, 80); c.set_source_rgba(1, 1, 1, 0.95); c.fill(); c.rectangle(0, 77, FW, 3); c.set_source_rgb(*GOLD); c.fill()
        x = 34 + D.text('OSMON', 34, 52, 30, INK) + 16; c.rectangle(x, 24, 2, 32); c.set_source_rgba(*INK, .2); c.fill(); D.text(X['show'], x + 18, 52, 26, BLUE, False)
        D.text(f"GEFS {J['gefs_run'][:10]} · ECMWF ENS {(J.get('ens_run') or '')[:10]}", FW - 34, 52, 20, GREY, False, 'r')
        for i, s_ in enumerate(sc):
            ta = ramp(t, s_['t0'] + (0.3 if i == 0 else 0.1), s_['t0'] + (1.0 if i == 0 else 0.7)) * (1 - ramp(t, s_['t1'] - 0.7, s_['t1'] - 0.1))
            if ta <= 0.003: continue
            c.push_group(); D.panel(34, 96, 820, 70, 1.0); D.text(s_['title'], 62, 142, 34, INK); c.pop_group_to_source(); c.paint_with_alpha(ta)
        lx, ly = FW - 34 - 660, 96
        for j, a in Wt.items():
            sj = sc[j]; a = seq(a); k = sj['kind']
            if a <= 0.01: continue
            if k == 'anim':
                c.push_group(); D.panel(lx, ly, 660, 170, 1.0, accent=None); D.text(X['dsum'], lx + 22, ly + 30, 18, INK)
                for i, rgb in enumerate(ACOL): c.rectangle(lx + 22 + i * 87, ly + 42, 87, 22); c.set_source_rgb(*(np.array(rgb) / 255)); c.fill(); D.text(f"{AB[i]}", lx + 22 + i * 87, ly + 86, 16, INK, False, 'c')
                for n_, (cc, lab) in enumerate((((0.04, 0.62, 0.52), X['moist']), ((0.27, 0.32, 0.86), X['cold']))):
                    xx = lx + 22 + n_ * 320; c.move_to(xx, ly + 130); c.line_to(xx + 40, ly + 130); c.set_source_rgb(*cc); c.set_line_width(8); c.stroke(); D.text(lab, xx + 50, ly + 136, 17, INK, False)
                D.text(X['iso'] + ' · H / L · ' + X['part'], lx + 640, ly + 162, 13, GREY, False, 'r'); c.pop_group_to_source(); c.paint_with_alpha(a)
            if k == 'uz':
                c.push_group(); D.panel(lx, ly, 660, 106, 1.0, accent=None); D.text(X['ta'], lx + 22, ly + 30, 19, INK)
                for i, (v, rgb) in enumerate(STEPS): c.rectangle(lx + 22 + i * 61, ly + 42, 61, 24); c.set_source_rgb(*(np.array(rgb) / 255)); c.fill(); D.text(f"{v:+d}".replace('+0', '0').replace('-', '−'), lx + 22 + i * 61 + 30, ly + 90, 17, INK, False, 'c')
                c.pop_group_to_source(); c.paint_with_alpha(a)
            if k == 'acc':
                c.push_group(); D.panel(lx, ly, 660, 106, 1.0, accent=None); D.text(X['acc'] + ' · ' + X['upto'], lx + 22, ly + 30, 19, INK)
                for i, rgb in enumerate(ACOL): c.rectangle(lx + 22 + i * 87, ly + 42, 87, 24); c.set_source_rgb(*(np.array(rgb) / 255)); c.fill(); D.text(f"{AB[i]}", lx + 22 + i * 87, ly + 90, 17, INK, False, 'c')
                c.pop_group_to_source(); c.paint_with_alpha(a)
        for j, a in anim:   # the decade badge: its key numbers
            R = DEC[sc[j]['k']]; tk = R['places']['Toshkent']; aa = seq(a); tu, tr, tc_ = tcat(R['uz_d_t']); ccol = BLUE if tc_.startswith('cold') else WARM if tc_.startswith('warm') else GREY
            if aa <= 0.01: continue
            c.push_group(); D.panel(34, FH - 300, 720, 176, 1.0)
            D.text(X['dec'][R['k'] - 1], 62, FH - 246, 42, INK); D.text(f"{X['temp']}: {sg1(R['uz_d_t'])} {X['vs']}", 62, FH - 204, 24, ccol)
            D.text(f"{X['tk']}: {X['day']} {sg(tk['hi'])} · {X['night']} {sg(tk['lo'])}", 62, FH - 168, 22, INK, False); D.text(f"{X['pr']}: {X['norm']} {R['uz_pct']} %", 62, FH - 136, 22, TEAL if R['uz_pct'] >= 120 else INK)
            c.pop_group_to_source(); c.paint_with_alpha(aa)
        for j, a in Wt.items():   # the decade card
            sj = sc[j]; a = seq(a); ts = t - sj['t0']
            if sj['kind'] != 'uz' or a <= 0.01: continue
            R = DEC[sj['k']]; tk = R['places']['Toshkent']; tu, tr, tc_ = tcat(R['uz_d_t']); pu, pr_ = pcat(R['uz_pct'])
            x0, y0, w, hh = FW - 34 - 560, 220, 560, 715; c.push_group(); D.panel(x0, y0, w, hh, 1.0)
            D.text(X['dec'][sj['k'] - 1], x0 + 40, y0 + 60, 40, INK); ccol = BLUE if tc_.startswith('cold') else WARM if tc_.startswith('warm') else GREY
            D.text(X['temp'], x0 + 40, y0 + 112, 21, GREY, False); D.text(f"{sg1(R['uz_d_t'])} {X['vs']}", x0 + 40, y0 + 154, 38, ccol); D.text(tu if lang == 'uz' else tr, x0 + 40, y0 + 188, 23, ccol, False)
            D.text(X['tk'], x0 + 40, y0 + 238, 21, GREY, False); D.text(f"{X['day']} {sg(tk['hi'])}   ·   {X['night']} {sg(tk['lo'])}", x0 + 40, y0 + 276, 29, INK)
            pct = R['uz_pct']; D.text(X['pr'], x0 + 40, y0 + 328, 21, GREY, False)
            D.text(f"{X['norm']} {pct} %" if lang == 'uz' else f"{pct} % {X['norm']}", x0 + 40, y0 + 368, 34, TEAL if pct >= 120 else (0.70, 0.45, 0.15) if pct < 80 else INK); D.text(pu if lang == 'uz' else pr_, x0 + 40, y0 + 400, 22, INK, False)
            D.text(X['daily'], x0 + 40, y0 + 444, 16, GREY, False)
            a_d = int(R['first'][-2:]); ser = [MO[str(dt.date(2027, 1, a_d + q))]['uz_mm'] for q in range(R['n_gefs']) if str(dt.date(2027, 1, a_d + q)) in MO]; mx = max(3.0, max(ser) if ser else 1); bw = (w - 80) / max(1, len(ser))
            for q, v in enumerate(ser):
                g_ = ramp(ts, 1.0 + 0.25 * q, 1.6 + 0.25 * q); hb = 90 * v / mx * g_; c.rectangle(x0 + 40 + q * bw + 4, y0 + 548 - hb, bw - 8, hb); c.set_source_rgb(*TEAL); c.fill()
                D.text(str(a_d + q), x0 + 40 + q * bw + bw / 2, y0 + 570, 14, GREY, False, 'c')
                if g_ > 0.9 and v >= 0.5: D.text(mm1(v), x0 + 40 + q * bw + bw / 2, y0 + 542 - hb, 13, INK, False, 'c')
            D.text(X['conf'], x0 + 40, y0 + 618, 21, GREY, False); cf = R['conf']; n_on = {'high': 3, 'medium': 2, 'low': 1}[cf]
            for i in range(3): c.new_path(); c.arc(x0 + 52 + i * 34, y0 + 648, 11, 0, 6.283); c.set_source_rgba(*(GOLD if i < n_on else (0.85, 0.87, 0.9))); c.fill()
            D.text(CONF[cf][0 if lang == 'uz' else 1], x0 + 160, y0 + 656, 25, INK)
            mods = 'ECMWF ENS + NOAA GEFS' if R.get('ens') else 'NOAA GEFS'
            if R.get('cfs'): mods += ' · CFSv2'
            D.text(f"{X['models']}: {mods}", x0 + 40, y0 + 696, 16, GREY, False); c.pop_group_to_source(); c.paint_with_alpha(a)
        for j, a in Wt.items():   # Tashkent day by day
            sj = sc[j]; a = seq(a); ts = t - sj['t0']
            if sj['kind'] != 'tk' or a <= 0.01: continue
            M_ = J['month']; n = len(M_); x0, y0, w, hh = 100, 196, FW - 200, 690; c.push_group(); D.panel(x0, y0, w, hh, 1.0, accent=None); D.text(X['chart'], x0 + 40, y0 + 48, 24, INK)
            px0, px1, py0, py1, pb = x0 + 90, x0 + w - 330, y0 + 110, y0 + hh - 200, y0 + hh - 70
            lo_, hi_ = math.floor(min(min(r['lo'] for r in M_), min(r['n_lo'] for r in M_)) - 1), math.ceil(max(max(r['hi'] for r in M_), max(r['n_hi'] for r in M_)) + 1)
            Xp = lambda i: px0 + (px1 - px0) * i / (n - 1); Yp = lambda v: py1 - (py1 - py0) * (v - lo_) / (hi_ - lo_)
            for v in range(lo_, hi_ + 1, 2): c.move_to(px0, Yp(v)); c.line_to(px1, Yp(v)); c.set_source_rgba(*GREY, 0.7 if v == 0 else 0.18); c.set_line_width(1); c.stroke(); D.text(f"{v}°", px0 - 12, Yp(v) + 6, 16, GREY, False, 'r')
            for b_ in (10, 20):
                if b_ < n: xb = (Xp(b_ - 1) + Xp(b_)) / 2; c.move_to(xb, py0 - 10); c.line_to(xb, pb); c.set_source_rgba(*GREY, 0.4); c.set_dash([5, 5]); c.stroke(); c.set_dash([])
            for q in range(3): D.text(X['dec'][q], (Xp(q * 10) + Xp(min(n - 1, q * 10 + 9))) / 2, py0 - 20, 16, GREY, False, 'c')
            for i in range(0, n, 2): D.text(str(i + 1), Xp(i), pb + 24, 15, GREY, False, 'c')
            g_ = min(1.0, max(0.0, (ts - 0.8) / (0.6 * sj['secs']))); m_ = g_ * (n - 1)
            for key_, col, dash, wd in (('n_hi', (0.95, 0.6, 0.35), [7, 6], 2.2), ('n_lo', (0.45, 0.6, 0.9), [7, 6], 2.2), ('hi', WARM, None, 4), ('lo', BLUE, None, 4)):
                if dash: c.set_dash(dash)
                pts = [(Xp(i), Yp(M_[i][key_])) for i in range(n) if i <= m_ + 1e-6]
                if len(pts) > 1:
                    c.move_to(*pts[0])
                    for q in pts[1:]: c.line_to(*q)
                    c.set_source_rgb(*col); c.set_line_width(wd); c.stroke()
                c.set_dash([])
            mxp = max(3.0, max(r['mm'] for r in M_)); bw = (px1 - px0) / n
            for i in range(n):
                if i > m_ + 1e-6: break
                hb = 100 * M_[i]['mm'] / mxp; c.rectangle(Xp(i) - bw * 0.35, pb - hb, bw * 0.7, hb); c.set_source_rgba(*TEAL, 0.8); c.fill()
            if g_ >= 0.999:
                wi = max(range(n), key=lambda i: M_[i]['hi']); ci = min(range(n), key=lambda i: M_[i]['lo']); la_ = ramp(ts, 0.8 + 0.6 * sj['secs'], 1.4 + 0.6 * sj['secs'])
                D.halo(sg(M_[wi]['hi']), Xp(wi), Yp(M_[wi]['hi']) - 14, 24, WARM, la_); D.halo(sg(M_[ci]['lo']), Xp(ci), Yp(M_[ci]['lo']) + 30, 24, BLUE, la_)
            yy = py0 + 10
            for col, lab, dash in ((WARM, X['ehi'], False), (BLUE, X['elo'], False), ((0.95, 0.6, 0.35), X['nhi'], True), ((0.45, 0.6, 0.9), X['nlo'], True), (TEAL, X['epr'], False)):
                if dash: c.set_dash([7, 6])
                c.move_to(px1 + 30, yy); c.line_to(px1 + 70, yy); c.set_source_rgb(*col); c.set_line_width(4); c.stroke(); c.set_dash([]); D.text(lab, px1 + 80, yy + 6, 17, INK, False); yy += 36
            c.pop_group_to_source(); c.paint_with_alpha(a)
        if s['kind'] == 'end':
            a2 = ramp(t, s['t0'] + 0.2, s['t0'] + 1.4); x0, y0, w, hh = 160, 210, FW - 320, 620; c.push_group(); D.panel(x0, y0, w, hh, 1.0)
            cols = [x0 + 50, x0 + 400, x0 + 820, x0 + 1150, x0 + 1380]
            for xc, h_ in zip(cols, X['tab']): D.text(h_, xc, y0 + 70, 22, GREY, False)
            c.rectangle(x0 + 40, y0 + 92, w - 80, 2); c.set_source_rgba(*INK, 0.2); c.fill()
            for r_, R in enumerate(J['decades']):
                yy = y0 + 170 + r_ * 130; tk = R['places']['Toshkent']; tu, tr, tc_ = tcat(R['uz_d_t']); ccol = BLUE if tc_.startswith('cold') else WARM if tc_.startswith('warm') else GREY; ra = ramp(t, s['t0'] + 1.0 + 0.8 * r_, s['t0'] + 1.6 + 0.8 * r_)
                D.text(X['dec'][R['k'] - 1], cols[0], yy, 30, INK, a=ra); D.text(sg1(R['uz_d_t']), cols[1], yy, 32, ccol, a=ra); D.text(tu if lang == 'uz' else tr, cols[1], yy + 34, 19, ccol, False, a=ra)
                D.text(f"{sg(tk['hi'])} / {sg(tk['lo'])}", cols[2], yy, 30, INK, a=ra); D.text(f"{X['day']} / {X['night']}", cols[2], yy + 34, 17, GREY, False, a=ra)
                D.text(f"{R['uz_pct']} %", cols[3], yy, 30, TEAL if R['uz_pct'] >= 120 else (0.70, 0.45, 0.15) if R['uz_pct'] < 80 else INK, a=ra); D.text(X['norm'], cols[3], yy + 34, 17, GREY, False, a=ra)
                n_on = {'high': 3, 'medium': 2, 'low': 1}[R['conf']]
                for i in range(3): c.new_path(); c.arc(cols[4] + 12 + i * 30, yy - 10, 10, 0, 6.283); c.set_source_rgba(*(GOLD if i < n_on else (0.85, 0.87, 0.9)), ra); c.fill()
                D.text(CONF[R['conf']][0 if lang == 'uz' else 1], cols[4], yy + 34, 19, INK, False, a=ra)
            D.text(X['note'], x0 + 50, y0 + hh - 36, 19, GREY, False); c.pop_group_to_source(); c.paint_with_alpha(a2)
        ty, th = FH - 100, 58; cw = (FW - 68 - 20) / 3; cdec = s.get('k')   # the three decades; the current one lit
        for i in range(3):
            x0 = 34 + i * (cw + 10); lit = cdec == i + 1; D.rr(x0, ty, cw, th, 12); c.set_source_rgba(*(GOLD if lit else (1, 1, 1)), 0.92); c.fill(); D.text(X['dec'][i], x0 + cw / 2, ty + 39, 26, INK, True, 'c')
        D.text(X['src'], 34, FH - 16, 16, GREY, False); D.text(X['note'] if s['kind'] != 'end' else '', FW - 34, FH - 16, 16, GREY, False, 'r')
        D.done(); im = cv2.cvtColor(bgra, cv2.COLOR_BGRA2RGB)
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
