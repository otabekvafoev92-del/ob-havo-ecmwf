"""Osmon «Qor va tuman · hozir» — a vertical story (1080×1920) of what is OBSERVED now (the owner, 26.12.2026 12:31: «сблизить карту и
показать, в каких регионах идёт снег — в таком формате, только цвета поменять»).

Scenes: the whole country (tilted relief map, the gold border) → the camera flies to each region where an airport (METAR) or an Uzhydromet
station (SYNOP) reports snow / fog / freezing rain now (the worst first, at most 4): the region lights up in the phenomenon's colour, snow
falls / fog drifts inside it, a card says what is observed and where → back to the country. Our own palette (deep teal night, gold border,
lavender snow, warm silver fog), not anyone else's look. Observations only; the region is lit because a point in it reports the phenomenon
(the card names that point), not because the whole region was measured.

  python story_live.py OUT [--hours 3]      → OUT/story_uz.mp4, OUT/story.json (captions uz / ru), stills
"""
import argparse, datetime as dt, json, math, pathlib, subprocess, sys
import numpy as np

HERE = pathlib.Path(__file__).resolve().parent; ROOT = HERE.parents[1]
sys.path[:0] = [str(HERE), str(ROOT / 'tools' / 'radar'), str(ROOT / 'tools' / 'osmon')]
import obs_live as OL, fog_now as FN
import render as R
import render_arctic as A
import cairocffi as cairo
import cv2
from matplotlib.path import Path as MPath

SW, SH, FPS, TZ = 1080, 1920, 30, 5
K = 2.5                                   # the base map: R.Map pixels × K
BW, BH = int(R.W * K), int(R.H * K)
hexc = FN.hexc
LAND, SEA = hexc('#10232C'), hexc('#071319')
GOLD = hexc('#E8B84B')
COL = {'snow': hexc('#B9A6FF'), 'fog': hexc('#EDE6D8'), 'mist': hexc('#A9B6C3'), 'frz': hexc('#FF6B6B')}
WORD = {'uz': {'snow': 'Qor', 'fog': 'Tuman', 'mist': 'G‘ubor', 'frz': 'Muzli yomg‘ir'}, 'ru': {'snow': 'Снег', 'fog': 'Туман', 'mist': 'Дымка', 'frz': 'Ледяной дождь'}}
RANK = {'frz': 0, 'fog': 1, 'snow': 2, 'mist': 3}


def rgba(draw, w, h):
    S = cairo.ImageSurface(cairo.FORMAT_ARGB32, w, h); c = cairo.Context(S); draw(c); S.flush()
    a = np.frombuffer(S.get_data(), np.uint8).reshape(h, w, 4); return np.dstack([a[..., 2], a[..., 1], a[..., 0], a[..., 3]]).copy()


def over(dst, src):   # premultiplied RGBA over RGB
    a = src[..., 3:4].astype(np.float32) / 255; dst[:] = (src[..., :3] + dst * (1 - a)).clip(0, 255).astype(np.uint8)


def veil(dst, alpha, col):
    a = alpha[..., None].astype(np.float32); dst[:] = (np.array(col, np.float32) * 255 * a + dst * (1 - a)).clip(0, 255).astype(np.uint8)


class Base:
    """the whole map once, K× the film engine's map: land, seas, relief, the region lines, the gold border; the region masks"""
    def __init__(self):
        self.M = R.Map(); B = json.load(open(ROOT / 'tools' / 'geo' / 'osmon_borders.json')); Ly = json.load(open(ROOT / 'tools' / 'radar' / 'layers_uz.json'))
        self.B = B; pxk = lambda lon, lat: tuple(np.asarray(v) * K for v in self.M.px(lon, lat))
        self.pxk = pxk
        im = np.zeros((BH, BW, 3), np.uint8); im[:] = (np.array(LAND) * 255).astype(np.uint8)
        def water(c):
            for g in Ly['water']:
                for poly in (g['coordinates'] if g['type'] == 'MultiPolygon' else [g['coordinates']]):
                    for ring in poly:
                        r = np.asarray(ring); x, y = pxk(r[:, 0], r[:, 1]); c.move_to(x[0], y[0])
                        for p, q in zip(x[1:], y[1:]): c.line_to(p, q)
                        c.close_path()
            c.set_fill_rule(cairo.FILL_RULE_EVEN_ODD); c.set_source_rgb(*SEA); c.fill()
        over(im, rgba(water, BW, BH))
        try:   # the relief (the same DEM as the films), shaded on the K× grid
            import importlib.util as iu
            from matplotlib.colors import LightSource
            from scipy.ndimage import map_coordinates
            sp = iu.spec_from_file_location('tm', ROOT / 'tools' / 'tempmap' / 'make.py'); TM = iu.module_from_spec(sp); sp.loader.exec_module(TM)
            lon, lat, Z = TM.dem(); hs = LightSource(azdeg=315, altdeg=38).hillshade(Z, vert_exag=0.03, dx=1, dy=1)
            gx, gy = np.meshgrid(np.arange(0, BW, 2) + 1, np.arange(0, BH, 2) + 1)
            lo, la = self.M.tr.transform(self.M.X0 + gx.ravel() / K * self.M.s, self.M.Y1 - gy.ravel() / K * self.M.s, direction='INVERSE')
            ii = (np.asarray(la) - lat[0]) / (lat[1] - lat[0]); jj = (np.asarray(lo) - lon[0]) / (lon[1] - lon[0])
            h_ = map_coordinates(hs, [ii, jj], order=1, cval=0.7).reshape(gy.shape); z_ = map_coordinates(Z, [ii, jj], order=1, cval=0).reshape(gy.shape)
            h_ = cv2.resize(h_.astype(np.float32), (BW, BH)); z_ = cv2.resize(z_.astype(np.float32), (BW, BH))
            mt = np.clip((z_ - 300) / 1200, 0, 1)[..., None]; light = (h_[..., None] - 0.7)
            im[:] = np.clip(im + mt * light * np.array([150, 190, 205]) + mt * 10, 0, 255).astype(np.uint8)
        except Exception as e: print('relief unavailable:', e)
        def lines(c):
            def seq(L_, col, lw):
                for l in L_:
                    a = np.asarray(l); x, y = pxk(a[:, 0], a[:, 1]); c.move_to(x[0], y[0])
                    for p, q in zip(x[1:], y[1:]): c.line_to(p, q)
                c.set_source_rgba(*col); c.set_line_width(lw); c.set_line_join(cairo.LINE_JOIN_ROUND); c.stroke()
            seq(B['lines']['neighbours'], (0.55, 0.72, 0.78, 0.45), 2.0); seq(B['lines']['adm1'], (0.55, 0.72, 0.78, 0.40), 1.8)
        over(im, rgba(lines, BW, BH))
        g = rgba(lambda c: self._gold(c, 5.5), BW, BH)
        glow = cv2.resize(cv2.GaussianBlur(cv2.resize(g, (BW // 4, BH // 4), interpolation=cv2.INTER_AREA), (0, 0), 3), (BW, BH))
        im[:] = np.clip(im.astype(np.int32) + glow[..., :3].astype(np.int32), 0, 255).astype(np.uint8); over(im, g)
        self.im = im
        # the regions: pixel masks (half size) and their polygons (lon/lat) for the point-in-region test
        self.reg = []
        for r in B['regions']:
            rings = rings_of(r['r'])
            if not rings:   # Tashkent city: no polygon in the set — a disc of ~14 km around its centre
                lo, la = r['c']; ang = np.linspace(0, 2 * np.pi, 48)
                rings = [np.c_[lo + 0.17 * np.cos(ang), la + 0.125 * np.sin(ang)]]
            m = rgba(lambda c, rings=rings: self._fill(c, rings), BW // 2, BH // 2)[..., 3].astype(np.float32) / 255
            self.reg.append(dict(name=r['name'], c=r['c'], mask=m, paths=[MPath(x) for x in rings]))

    def _gold(self, c, lw):
        for l in self.B['lines']['state']:
            a = np.asarray(l); x, y = self.pxk(a[:, 0], a[:, 1]); c.move_to(x[0], y[0])
            for p, q in zip(x[1:], y[1:]): c.line_to(p, q)
        c.set_source_rgb(*GOLD); c.set_line_width(lw); c.set_line_join(cairo.LINE_JOIN_ROUND); c.stroke()

    def _fill(self, c, rr):
        for a in rings_of(rr):
            x, y = self.pxk(a[:, 0], a[:, 1]); x, y = x / 2, y / 2; c.move_to(x[0], y[0])
            for p, q in zip(x[1:], y[1:]): c.line_to(p, q)
            c.close_path()
        c.set_source_rgb(1, 1, 1); c.fill()

    def region_of(self, lon, lat):
        for i, r in enumerate(self.reg):   # the city first (it lies inside its region)
            if r['name']['en'] == 'Tashkent' and any(p.contains_point((lon, lat)) for p in r['paths']): return i
        for i, r in enumerate(self.reg):
            if any(p.contains_point((lon, lat)) for p in r['paths']): return i
        return None


def homography(cx, cy, z, tilt=0.16):
    """base px → screen: scale z about (cx, cy) to the screen point (540, 1010), then a gentle perspective tilt (the top further away)"""
    Aff = np.array([[z, 0, SW / 2 - cx * z], [0, z, 1010 - cy * z], [0, 0, 1]], np.float64)
    src = np.float32([[0, 0], [SW, 0], [SW, SH], [0, SH]]); i = SW * tilt
    dst = np.float32([[i, SH * 0.06], [SW - i, SH * 0.06], [SW + i * 0.3, SH], [-i * 0.3, SH]])
    return cv2.getPerspectiveTransform(src, dst) @ Aff


def rings_of(rr):
    """every ring (n×2) of a polygon or multipolygon, however nested"""
    out = []
    def walk(x):
        if isinstance(x, np.ndarray):
            if x.ndim == 2: out.append(x.astype(float))
            return
        if not x: return
        if isinstance(x[0], (int, float)): return
        if isinstance(x[0][0], (int, float)): out.append(np.asarray(x, float)); return
        for y in x: walk(y)
    walk(rr); return [r for r in out if len(r) >= 3]


def ease(t): return t * t * (3 - 2 * t)


def card(L, top, big, mid, line, accent):
    def d(c):
        text = R._ctx_text(c)
        text(top, SW / 2, 120, 26, (0.78, 0.86, 0.90), True, 'c')
        text(big, SW / 2, 175, 44, (1, 1, 1), True, 'c')
        c.select_font_face('Inter', cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_BOLD); fs = 112
        while True:
            c.set_font_size(fs)
            if c.text_extents(mid)[4] < SW - 120 or fs < 60: break
            fs -= 6
        text(mid, SW / 2, 330, fs, accent, True, 'c')
        text(line, SW / 2, 395, 30, (0.88, 0.92, 0.95), True, 'c')
    return rgba(d, SW, SH)


def foot(L):
    def d(c):
        text = R._ctx_text(c)
        A.rrect(c, SW / 2 - 140, SH - 250, 280, 90, 18); c.set_source_rgba(1, 1, 1, 0.95); c.fill(); A.logo(c, SW / 2, SH - 246, 0.62)
        text('Manba: aeroportlar (METAR), O‘zgidromet stansiyalari (SYNOP)' if L == 'uz' else 'Источник: аэропорты (METAR), станции Узгидромета (SYNOP)', SW / 2, SH - 120, 24, (0.70, 0.78, 0.84), True, 'c')
        text('@osmon_obhavo · @ObHavo_ECMWF_bot', SW / 2, SH - 80, 24, (0.70, 0.78, 0.84), False, 'c')
    return rgba(d, SW, SH)


def main():
    ap = argparse.ArgumentParser(); ap.add_argument('out'); ap.add_argument('--hours', type=int, default=3); ap.add_argument('--lang', default='uz')
    a = ap.parse_args(); out = pathlib.Path(a.out); out.mkdir(parents=True, exist_ok=True); L = a.lang
    utc, pts = OL.collect(max(3, a.hours))
    lastm = max((FN.P_(o['time']) for p in pts if p['src'] == 'METAR' for o in p['rep']), default=utc)
    now = lastm.replace(minute=0 if lastm.minute < 30 else 30, second=0, microsecond=0); loc = now + dt.timedelta(hours=TZ)
    Bm = Base()
    # what is observed now, per region: the worst phenomenon, its point, the visibility
    regs = {}
    seen = []
    for p in pts:
        o = OL.frame_obs(p, now)
        if not o or not o['cls']: continue
        seen.append((p, o)); g = sorted({OL.GRP[k] for k in o['cls']}, key=RANK.get)[0]
        ri = Bm.region_of(p['lon'], p['lat'])
        if ri is None: continue
        cur = regs.get(ri)
        if cur is None or (RANK[g], o.get('vis') or 1e9) < (RANK[cur['g']], cur['o'].get('vis') or 1e9):
            regs[ri] = dict(g=g, p=p, o=o, all=sorted({OL.GRP[k] for k in o['cls']} | (set(cur['all']) if cur else set()), key=RANK.get))
        else: cur['all'] = sorted(set(cur['all']) | {OL.GRP[k] for k in o['cls']}, key=RANK.get)
    order = sorted([ri for ri in regs if regs[ri]['g'] != 'mist'], key=lambda ri: (RANK[regs[ri]['g']], regs[ri]['o'].get('vis') or 1e9))[:4]
    # the cameras (base px): the country, then each region
    xs_, ys_ = Bm.pxk(np.array([56.0, 73.2]), np.array([37.2, 45.6])); C0 = (float(np.mean(xs_)), float(np.mean(ys_)) + 60, SW / (xs_[1] - xs_[0]) * 1.02)
    cams = [C0]
    for ri in order:
        m = Bm.reg[ri]['mask']; yy, xx = np.nonzero(m > 0.5); x0, x1, y0, y1 = xx.min() * 2, xx.max() * 2, yy.min() * 2, yy.max() * 2
        z = min((SW - 140) / max(60, x1 - x0), 900 / max(60, y1 - y0), 3.2 * C0[2] * 2); cams.append(((x0 + x1) / 2, (y0 + y1) / 2, max(z, C0[2] * 1.6)))
    cams.append(C0)
    # the scenes: (camera from, camera to, seconds, the region index lit or None)
    scenes = [(0, 0, 3.0, None)] + [(i, i + 1, 4.6, order[i]) for i in range(len(order))] + [(len(order), len(order) + 1, 3.4, 'all')]
    rng = np.random.default_rng(3); NP = 9000; px0, py0 = rng.random(NP) * SW, rng.random(NP) * SH; vy = 90 + rng.random(NP) * 140; ph = rng.random(NP) * 6.28; thr = rng.random(NP)
    from fog_cine import noise
    tex = noise(SW * 2, SH, 13).astype(np.float32)
    F = foot(L); MON = R.MON
    dstr = (f"{loc.day}-{MON['uz'][loc.month - 1].upper()}, {FN.WD['uz'][loc.weekday()].upper()} · {loc:%H:%M}" if L == 'uz' else f"{loc.day} {MON['ru'][loc.month - 1].upper()}, {loc:%H:%M}")
    cards = {}
    def card_of(si):
        if si in cards: return cards[si]
        lit = scenes[si][3]
        if lit is None:
            nsnow = sum(1 for ri in regs if 'snow' in regs[ri]['all']); nfog = sum(1 for ri in regs if 'fog' in regs[ri]['all'])
            mid = ('Qor va tuman' if L == 'uz' else 'Снег и туман') if (nsnow and nfog) else WORD[L]['snow'] if nsnow else WORD[L]['fog'] if nfog else ('Qor va tuman yo‘q' if L == 'uz' else 'Снега и тумана нет')
            line = (f"{nsnow + nfog} ta viloyatda kuzatilmoqda" if L == 'uz' else f"наблюдается в {nsnow + nfog} регионах") if (nsnow or nfog) else ''
            cards[si] = card(L, dstr, ('Hozir' if L == 'uz' else 'Сейчас'), mid, line, GOLD)
        elif lit == 'all':
            cards[si] = card(L, dstr, ('Batafsil — postda' if L == 'uz' else 'Подробно — в посте'), 'osmon ob-havo', ('Har 30 daqiqada yangilanadi' if L == 'uz' else 'Обновляется каждые 30 минут'), GOLD)
        else:
            r = regs[lit]; p, o = r['p'], r['o']; t_ = FN.P_(o['time']) + dt.timedelta(hours=TZ)
            vis = FN.vtxt(o.get('vis'), L) if o.get('vis') is not None and o['vis'] < 10000 else ''
            nm = p[L].replace(' (aeroport)', ' aeroporti').replace(' (аэропорт)', ', аэропорт')
            line = (f"{nm}, {t_:%H:%M}" + (f" · ko‘rinish {vis}" if vis and L == 'uz' else f" · видимость {vis}" if vis else ''))
            mid = WORD[L][r['g']] + (' va ' + WORD[L]['fog'].lower() if (r['g'] == 'snow' and 'fog' in r['all'] and L == 'uz') else ' и ' + WORD[L]['fog'].lower() if (r['g'] == 'snow' and 'fog' in r['all']) else '')
            cards[si] = card(L, dstr, Bm.reg[lit]['name'][L], mid, line, COL[r['g']])
        return cards[si]
    mp4 = out / f'story_{L}.mp4'; tmp = out / f'.story_{L}.tmp.mp4'
    pr = subprocess.Popen(['ffmpeg', '-y', '-loglevel', 'error', '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-s', f'{SW}x{SH}', '-r', str(FPS), '-i', '-',
                          '-c:v', 'libx264', '-preset', 'veryfast', '-crf', '21', '-pix_fmt', 'yuv420p', '-movflags', '+faststart', str(tmp)], stdin=subprocess.PIPE)
    f = 0; stills = []
    for si, (ca, cb, secs, lit) in enumerate(scenes):
        n = int(secs * FPS); cardim = card_of(si)
        for j in range(n):
            q = ease(min(1.0, j / (FPS * 1.6)))                    # the flight: the first 1.6 s of the scene
            cx = cams[ca][0] + (cams[cb][0] - cams[ca][0]) * q; cy = cams[ca][1] + (cams[cb][1] - cams[ca][1]) * q
            z = math.exp(math.log(cams[ca][2]) + (math.log(cams[cb][2]) - math.log(cams[ca][2])) * q) * (1 + 0.015 * j / n)
            Hm = homography(cx, cy, z)
            im = cv2.warpPerspective(Bm.im, Hm, (SW, SH), flags=cv2.INTER_LINEAR, borderValue=(int(SEA[2] * 255), int(SEA[1] * 255), int(SEA[0] * 255)))
            im = np.ascontiguousarray(im)
            Hh = Hm @ np.diag([2.0, 2.0, 1.0])                     # the half-size masks
            lits = list(regs) if lit == 'all' else ([lit] if lit is not None else [])
            for ri in lits:
                g = regs[ri]['g']; mk = cv2.warpPerspective(Bm.reg[ri]['mask'], Hh, (SW, SH), flags=cv2.INTER_LINEAR)
                pulse = 0.30 + 0.08 * math.sin(f / FPS * 3.2)
                edge = cv2.GaussianBlur(mk, (0, 0), 6) - cv2.GaussianBlur(mk, (0, 0), 1.5)
                veil(im, np.clip(mk * pulse + np.clip(edge, 0, 1) * 1.4, 0, 0.85), COL[g])
                tt = f / FPS
                if 'fog' in regs[ri]['all'] or g == 'mist':
                    sh = int(tt * 30) % SW; veil(im, np.clip(mk * (0.15 + 0.55 * tex[:, sh:sh + SW]), 0, 0.7), COL['fog'])
                if 'snow' in regs[ri]['all']:
                    yy = ((py0 + vy * tt) % SH).astype(int); xx = ((px0 + 14 * np.sin(ph + tt * 1.4)) % SW).astype(int)
                    on = mk[yy, xx] > 0.5
                    lay = np.zeros((SH, SW), np.float32); lay[yy[on], xx[on]] = 1
                    lay = cv2.GaussianBlur(cv2.dilate(lay, np.ones((3, 3), np.uint8)), (0, 0), 1.0) * 1.8
                    veil(im, np.clip(lay, 0, 0.95), (1.0, 0.98, 1.0))
            # the shades top and bottom (the text sits on them)
            if f == 0:
                gr = np.zeros((SH, SW), np.float32); yv = np.arange(SH)[:, None]
                gr[:] = np.clip((520 - yv) / 520, 0, 1) * 0.85 + np.clip((yv - (SH - 420)) / 420, 0, 1) * 0.85
            veil(im, gr, SEA)
            al = min(1.0, max(0.0, (j - FPS * 1.2) / (FPS * 0.5))) if si > 0 else min(1.0, j / (FPS * 0.6))
            if al > 0:
                ci = cardim.astype(np.float32) * al; over(im, ci.astype(np.uint8))
            over(im, F)
            pr.stdin.write(im.tobytes()); f += 1
            if j == n - 1: cv2.imwrite(str(out / f'story_{si}.png'), im[..., ::-1])
    pr.stdin.close(); pr.wait()
    if pr.returncode == 0: tmp.rename(mp4)
    since = {}
    cap = {Lc: OL.caption(Lc, loc, seen, since, None) for Lc in ('uz', 'ru')}
    json.dump(dict(now=f'{now:%Y-%m-%dT%H:%MZ}', seconds=round(f / FPS, 1), regions={Bm.reg[ri]['name']['uz']: dict(g=r['g'], all=r['all'], point=r['p']['uz'], vis=r['o'].get('vis'), time=r['o']['time'])
                                                                                       for ri, r in regs.items()}, order=[Bm.reg[ri]['name']['uz'] for ri in order], caption_one=cap),
              open(out / 'story.json', 'w'), ensure_ascii=False, indent=1)
    print('story', mp4, round(f / FPS, 1), 's', [Bm.reg[ri]['name']['uz'] for ri in order])


if __name__ == '__main__':
    main()
