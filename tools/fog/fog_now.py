"""Osmon «Tuman · fakt va 6 soatlik prognoz» (the owner, 25.12.2026; the brief: claude/fog-nowcast-tz.md in the project).

The approved Uzbekistan film look (tools/radar/render.py: the map, gold border, 14 centres, the header card, the footer card), two acts:
  FAKT      now−4 … now, every hour — what was OBSERVED: airports (METAR, squares) and Uzhydromet stations (SYNOP, circles) in the
            visibility classes; the satellite's low cloud / fog signature (Meteosat-9 «Fog» RGB) as a white veil. Fog (FG) and mist (BR) named
            apart — mist is never called fog.
  PROGNOZ   now+1 … now+6, every hour — at the SAME points: the fog risk of each model kept apart (ECMWF IFS 0.1°, NOAA GFS 0.25° visibility,
            ECMWF AIFS 0.25° at its 6-hour steps only) and how many of them agree («2/3»); never averaged into one visibility number.
The bottom: only the time line −4 h … now … +6 h (no chart). The end card: where fog was seen and where it is expected.

  python fog_now.py OUT --data DIR      (DIR: now.json + sat_<k>.npy from fog_now_data.py, fog_fields.npz + fog_meta.json from fog_data.py,
                                          gfs.npz / aifs.npz / models.json from models.py — all with --start = now.json «start»)
"""
import argparse, datetime as dt, json, math, pathlib, subprocess, sys
import numpy as np

HERE = pathlib.Path(__file__).resolve().parent; ROOT = HERE.parents[1]
sys.path[:0] = [str(ROOT / 'tools' / 'radar'), str(ROOT / 'tools' / 'osmon')]
import render as R
import render_arctic as A
import cairocffi as cairo

W, H, FPS = R.W, R.H, 30
TZ = 5
LON = np.arange(55.8, 73.31, 0.1); LAT = np.arange(37.0, 45.71, 0.1)   # fog_data / models grid
hexc = lambda h: tuple(int(h[i:i + 2], 16) / 255 for i in (1, 3, 5))
# the observed visibility: the Uzbekistan fog palette (render.py VLEV / VHEX), above 10 km white
VLEV, VHEX = R.VLEV, R.VHEX
# the forecast risk: none · low · moderate · high · very high
RISK = [('#FFFFFF', 'yo‘q', 'нет'), ('#CFE3F0', 'past', 'низкий'), ('#F6D44A', 'o‘rtacha', 'средний'), ('#F28C28', 'yuqori', 'высокий'), ('#D7263D', 'juda yuqori', 'очень высокий')]
KIND = {'uz': {'fog': 'tuman', 'mist': 'g‘ubor', 'haze': 'quruq g‘ubor'}, 'ru': {'fog': 'туман', 'mist': 'дымка', 'haze': 'мгла'}}
P_ = lambda s: dt.datetime.fromisoformat(s.replace('Z', ''))
WD, MON = R.WD, R.MON


def level(v):
    """the fog risk of one model's visibility (m): 0 none ≥ 3 km · 1 low 1–3 km · 2 moderate 500–1000 m · 3 high 200–500 m · 4 very high < 200 m"""
    if v is None or not np.isfinite(v): return None
    return 4 if v < 200 else 3 if v < 500 else 2 if v < 1000 else 1 if v < 3000 else 0


def vclass(v):
    if v is None: return None
    for i in range(len(VLEV) - 1, -1, -1):
        if v >= VLEV[i] * 1000: return i
    return 0


def vtxt(v, L):
    if v is None: return ''
    if v >= 10000: return '>10 km' if L == 'uz' else '>10 км'
    if v < 100: return '<100 m' if L == 'uz' else '<100 м'   # SYNOP VV 00
    if v < 1000: return f'{int(v)} m' if L == 'uz' else f'{int(v)} м'
    return (f'{v / 1000:.1f}'.rstrip('0').rstrip('.').replace('.', ',') + (' km' if L == 'uz' else ' км'))


def at(F, lon, lat):
    """bilinear value of a lat×lon field on the 0.1° grid"""
    i = np.interp(lat, LAT, np.arange(len(LAT))); j = np.interp(lon, LON, np.arange(len(LON))); i0, j0 = min(int(i), len(LAT) - 2), min(int(j), len(LON) - 2)
    di, dj = i - i0, j - j0; q = F[i0:i0 + 2, j0:j0 + 2]
    return float(q[0, 0] * (1 - di) * (1 - dj) + q[0, 1] * (1 - di) * dj + q[1, 0] * di * (1 - dj) + q[1, 1] * di * dj)


# ── the forecast at the points ─────────────────────────────────────────────────────────────────────────────────────────────────────
def forecast(D, J):
    """per point, per hour +1 … +6: {model: (visibility m, level)}, the agreement, the shown level (the median of the models' levels)"""
    N, S = P_(J['now_utc']), P_(J['start_utc']); off = int((N - S).total_seconds() // 3600)
    V = np.load(D / 'fog_fields.npz')['V'] if (D / 'fog_fields.npz').exists() else None
    G = np.load(D / 'gfs.npz')['VIS'] if (D / 'gfs.npz').exists() else None
    Ai = np.load(D / 'aifs.npz')['V'] if (D / 'aifs.npz').exists() else None
    out = {}
    for p in J['points']:
        rows = {}
        for k in range(1, 7):
            o = off + k; m = {}
            if V is not None and o < len(V): v = at(V[o], p['lon'], p['lat']); m['IFS'] = (v, level(v))
            if G is not None and o / 3 <= len(G) - 1:   # GFS every 3 h: the hours between are interpolated in time (said in the legend)
                a, q = int(o // 3), (o % 3) / 3; b = min(a + 1, len(G) - 1)
                v = at(G[a], p['lon'], p['lat']) * (1 - q) + at(G[b], p['lon'], p['lat']) * q; m['GFS'] = (v, level(v))
            if Ai is not None and o % 3 == 0 and o // 3 < len(Ai) and np.isfinite(Ai[o // 3]).any():   # AIFS: only its own 6-hourly steps
                v = at(Ai[o // 3], p['lon'], p['lat']); m['AIFS'] = (v, level(v))
            # the 4th estimate: IFS corrected by what is observed NOW at this point (persistence): the model's error at the current hour
            # (log of observed / model visibility) carried into the next hours and fading (e-folding 3 h) — labelled as such everywhere
            o0 = p['obs'].get('0')
            if V is not None and o0 and o0.get('vis') is not None and off < len(V) and 'IFS' in m:
                m0 = max(30.0, at(V[off], p['lon'], p['lat'])); e = math.log(max(30.0, min(20000.0, o0['vis'])) / m0)
                v = float(np.clip(m['IFS'][0] * math.exp(e * math.exp(-k / 3.0)), 30, 20000)); m['KUZ'] = (v, level(v))
            lv = sorted(x[1] for x in m.values() if x[1] is not None)
            shown = lv[(len(lv) - 1) // 2 + (1 if len(lv) % 2 == 0 else 0)] if lv else None   # the median; with two models the higher
            rows[k] = dict(models={n: (round(x[0]), x[1]) for n, x in m.items()}, fog=sum(1 for x in lv if x >= 2), n=len(lv), level=shown)
        out[p['id']] = rows
    return out


# ── drawing ────────────────────────────────────────────────────────────────────────────────────────────────────────────────────────
def surface(draw, h=H):
    S = cairo.ImageSurface(cairo.FORMAT_ARGB32, W, h); c = cairo.Context(S); draw(c); S.flush()
    a = np.frombuffer(S.get_data(), np.uint8).reshape(h, W, 4); return np.dstack([a[..., 2], a[..., 1], a[..., 0], a[..., 3]]).copy()   # premultiplied RGBA


def over(dst, rgba):
    a = rgba[..., 3:4].astype(np.float32) / 255; dst[:rgba.shape[0]] = (rgba[..., :3].astype(np.float32) + dst[:rgba.shape[0]].astype(np.float32) * (1 - a)).clip(0, 255).astype(np.uint8)


def straight(dst, rgba):
    a = rgba[..., 3:4].astype(np.float32) / 255; dst[:] = (rgba[..., :3].astype(np.float32) * a + dst.astype(np.float32) * (1 - a)).clip(0, 255).astype(np.uint8)


def sat_veil(M, img):
    """the satellite INTERPRETED as in fog v5: only the low cloud / fog signature of the «Fog» RGB, a white veil on the map"""
    from scipy.ndimage import gaussian_filter, map_coordinates
    Rr, Gg, Bb, Aa = [img[..., i].astype(float) for i in range(4)]
    m = gaussian_filter(((Aa > 0) & (Gg > Rr + 10) & (Gg >= Bb - 10) & (Gg > 110)).astype(float), 1.0)
    gx, gy = np.meshgrid(np.arange(W) + 0.5, np.arange(H) + 0.5)
    lo, la = M.tr.transform(M.X0 + gx.ravel() * M.s, M.Y1 - gy.ravel() * M.s, direction='INVERSE')
    la0, lo0, la1, lo1 = 36.0, 55.0, 46.5, 75.0; hh, ww = m.shape
    mm = map_coordinates(m, [(la1 - np.asarray(la)) / (la1 - la0) * (hh - 1), (np.asarray(lo) - lo0) / (lo1 - lo0) * (ww - 1)], order=1, mode='constant').reshape(H, W)
    a = np.clip((mm - 0.25) / 0.5, 0, 1) * 0.62; out = np.zeros((H, W, 4), np.uint8); out[..., :3] = 255; out[..., 3] = (255 * a).astype(np.uint8)
    return out, float((m > 0.5).mean())


def tdate(t, L): return f"{WD[L][t.weekday()]}, {R.dname(t.date(), L)}"


def header(L, t, act, sub):
    def d(c):
        text = R._ctx_text(c); R._card(c, 20, 12, W - 40, R.HDR_H - 12); A.logo(c, 96, 18, 0.6)
        text(('O‘ZBEKISTON · TUMAN · FAKT VA 6 SOATLIK PROGNOZ' if L == 'uz' else 'УЗБЕКИСТАН · ТУМАН · ФАКТ И ПРОГНОЗ НА 6 ЧАСОВ'), 182, 46, 17, A.BLUE_T, True)
        w_ = text(f"{tdate(t, L)} · {t:%H:%M}", 182, 88, 34, A.INK, True); text('UTC+5', 182 + w_ + 12, 88, 20, A.SUB, True)
        text(sub, 182, 112, 16, A.SUB)
        fact = act == 'fact'; lab = ('FAKT · kuzatuv' if L == 'uz' else 'ФАКТ · наблюдения') if fact else ('PROGNOZ · modellar' if L == 'uz' else 'ПРОГНОЗ · модели')
        c.select_font_face('Inter', cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_BOLD); c.set_font_size(22); ww = c.text_extents(lab)[4] + 40
        A.rrect(c, W - 50 - ww, 34, ww, 46, 23); c.set_source_rgb(*((0.08, 0.14, 0.23) if fact else hexc('#1F5FA8'))); c.fill()
        text(lab, W - 50 - ww / 2, 65, 22, (1, 1, 1), True, 'c')
    return surface(d, R.HDR_H + 10)


def footer(L, act, now_loc, hours_fc, sat_time):
    FY = R.FOOT_Y; x0, x1, yl, n = 140, W - 140, R.FOOT_Y + 150, 10
    def d(c):
        text = R._ctx_text(c); R._card(c, 20, FY, W - 40, H - FY - 12)
        y = FY + 34
        if act == 'fact':   # the observed visibility classes; the symbols; the satellite veil
            text('Ko‘rinish (kuzatuv)' if L == 'uz' else 'Видимость (наблюдение)', 56, y, 16, A.INK, True)
            x = 56; labs = ['<50 m', '50–200 m', '200–500 m', '0,5–1 km', '1–5 km', '5–10 km', '>10 km'] if L == 'uz' else ['<50 м', '50–200 м', '200–500 м', '0,5–1 км', '1–5 км', '5–10 км', '>10 км']
            for i, lb in enumerate(labs):
                col = hexc(VHEX[i]) if i < len(VHEX) else (1, 1, 1)
                c.new_path(); c.arc(x + 10, y + 26, 9, 0, 2 * math.pi); c.set_source_rgb(*col); c.fill_preserve(); c.set_source_rgb(0.08, 0.14, 0.23); c.set_line_width(1.4); c.stroke()
                x += 26 + text(lb, x + 26, y + 32, 15, A.INK, True) + 22
            x += 20; c.new_path(); c.rectangle(x, y + 17, 18, 18); c.set_source_rgb(1, 1, 1); c.fill_preserve(); c.set_source_rgb(0.08, 0.14, 0.23); c.stroke()
            x += 26 + text('aeroport (METAR)' if L == 'uz' else 'аэропорт (METAR)', x + 26, y + 32, 15, A.INK, True) + 22
            c.new_path(); c.arc(x + 9, y + 26, 9, 0, 2 * math.pi); c.set_source_rgb(1, 1, 1); c.fill_preserve(); c.set_source_rgb(0.08, 0.14, 0.23); c.stroke()
            x += 24 + text('stansiya (SYNOP)' if L == 'uz' else 'станция (SYNOP)', x + 24, y + 32, 15, A.INK, True) + 22
            if sat_time:
                c.new_path(); c.rectangle(x, y + 17, 34, 18); c.set_source_rgb(0.93, 0.95, 0.97); c.fill_preserve(); c.set_source_rgb(0.6, 0.65, 0.72); c.set_dash([5, 3]); c.stroke(); c.set_dash([])
                text('past bulut yoki tuman — Meteosat-9' if L == 'uz' else 'низкая облачность или туман — Meteosat-9', x + 42, y + 32, 15, A.INK, True)
        else:
            text('Tuman xavfi (modellar)' if L == 'uz' else 'Риск тумана (модели)', 56, y, 16, A.INK, True)
            x = 56
            for i, (hx, uz, ru) in enumerate(RISK):
                c.new_path(); c.arc(x + 10, y + 26, 10, 0, 2 * math.pi); c.set_source_rgb(*hexc(hx)); c.fill_preserve(); c.set_source_rgb(0.08, 0.14, 0.23); c.set_line_width(1.4); c.stroke()
                x += 28 + text(uz if L == 'uz' else ru, x + 28, y + 32, 15, A.INK, True) + 24
            x += 10
            c.new_path(); c.arc(x + 12, y + 26, 13, 0, 2 * math.pi); c.set_source_rgb(0.12, 0.37, 0.66); c.set_line_width(2.2); c.set_dash([4, 3]); c.stroke(); c.set_dash([])
            x += 32 + text('hozir kuzatilmoqda, modellar ko‘rsatmayapti' if L == 'uz' else 'наблюдается сейчас, модели не дают', x + 32, y + 32, 15, A.INK, True) + 28
            text(('«2/4» — tuman ko‘rsatgan baholar: IFS 0,1°, GFS, AIFS, kuzatuv bilan tuzatilgan IFS' if L == 'uz' else '«2/4» — сколько оценок дают туман: IFS 0,1°, GFS, AIFS, IFS с поправкой по наблюдениям'), x, y + 32, 14, A.SUB, True)
        # the time line: −4 h … now … +6 h
        xs = lambda k: x0 + (k + 4) / n * (x1 - x0)
        c.set_source_rgba(0.08, 0.14, 0.23, 0.85); c.set_line_width(6); c.set_line_cap(cairo.LINE_CAP_ROUND); c.move_to(x0, yl); c.line_to(xs(0), yl); c.stroke()
        c.set_source_rgba(0.12, 0.37, 0.66, 0.85); c.set_dash([12, 8]); c.move_to(xs(0), yl); c.line_to(x1, yl); c.stroke(); c.set_dash([])
        for k in range(-4, 7):
            t = now_loc + dt.timedelta(hours=k); xx = xs(k)
            c.set_source_rgb(0.08, 0.14, 0.23); c.rectangle(xx - 1, yl - 9, 2, 18); c.fill()
            text(f'{t:%H:%M}', xx, yl + 32, 15, A.SUB, True, 'c')
        c.set_source_rgb(0.08, 0.14, 0.23); c.rectangle(xs(0) - 2, yl - 22, 4, 44); c.fill()
        text('HOZIR' if L == 'uz' else 'СЕЙЧАС', xs(0), yl - 30, 15, A.INK, True, 'c')
        text('FAKT' if L == 'uz' else 'ФАКТ', (x0 + xs(0)) / 2, yl - 30, 14, A.SUB, True, 'c'); text('PROGNOZ' if L == 'uz' else 'ПРОГНОЗ', (xs(0) + x1) / 2, yl - 30, 14, hexc('#1F5FA8'), True, 'c')
        src = ('Fakt: aeroportlar (METAR, aviationweather.gov), O‘zgidromet stansiyalari (SYNOP, OGIMET), © EUMETSAT · Prognoz: ECMWF, NOAA GFS · ' if L == 'uz'
               else 'Факт: аэропорты (METAR, aviationweather.gov), станции Узгидромета (SYNOP, OGIMET), © EUMETSAT · Прогноз: ECMWF, NOAA GFS · ')
        text(src + ('O‘zgidrometning rasmiy prognozi emas' if L == 'uz' else 'не официальный прогноз Узгидромета'), 56, H - 22, 13, A.SUB)
        text('@osmon_obhavo · @ObHavo_ECMWF_bot', W - 50, H - 22, 13, A.SUB, False, 'r')
    return surface(d), (lambda k: x0 + (k + 4) / n * (x1 - x0)), yl


def chip(c, s, x, y, bg, fg, size=15):
    c.select_font_face('Inter', cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_BOLD); c.set_font_size(size); e = c.text_extents(s)
    w, h = e[4] + 14, size + 10
    A.rrect(c, x, y - h / 2, w, h, h / 2); c.set_source_rgba(*bg, 0.95); c.fill(); c.set_source_rgb(*fg); c.move_to(x + 7, y + size * 0.36); c.show_text(s)
    return w, h


def layout(M, pts):
    """the points' pixels; an airport and a station closer than 16 px are moved apart"""
    xy = {}
    for p in pts:
        x, y = M.px(p['lon'], p['lat']); xy[p['id']] = [float(x), float(y)]
    ids = list(xy)
    for i, a in enumerate(ids):
        for b in ids[i + 1:]:
            dx, dy = xy[b][0] - xy[a][0], xy[b][1] - xy[a][1]; d = math.hypot(dx, dy)
            if d < 16:
                ux, uy = (dx / d, dy / d) if d > 0.1 else (1.0, 0.0); s = (16 - d) / 2 + 1
                xy[a][0] -= ux * s; xy[a][1] -= uy * s; xy[b][0] += ux * s; xy[b][1] += uy * s
    return xy


def markers(L, pts, xy, act, k, FC, occ=None):
    """the point markers of one hour; labels only where there is something to say, placed without overlaps"""
    boxes = []
    def d(c):
        lab = []
        for p in pts:
            x, y = xy[p['id']]; ap = p['src'] == 'METAR'
            if act == 'fact':
                o = p['obs'].get(str(k))
                if not o: c.arc(x, y, 4, 0, 2 * math.pi); c.set_source_rgba(0.45, 0.52, 0.60, 0.7); c.set_line_width(1.2); c.stroke(); continue
                ci = vclass(o['vis']); col = hexc(VHEX[ci]) if ci is not None and o['vis'] < 10000 else (1, 1, 1)
                r = 11 if (o['vis'] or 1e9) < 5000 else 8
                if ap: c.rectangle(x - r, y - r, 2 * r, 2 * r)
                else: c.arc(x, y, r, 0, 2 * math.pi)
                c.set_source_rgb(*col); c.fill_preserve(); c.set_source_rgb(0.05, 0.10, 0.18); c.set_line_width(1.8); c.stroke()
                if o['kind'] in ('fog', 'mist') or (o['vis'] is not None and o['vis'] < 2000):   # the colour tells the rest; labels only where it matters
                    s = vtxt(o['vis'], L) + (f" · {KIND[L][o['kind']]}" if o['kind'] else '')
                    lab.append((x, y, r, s, (0.08, 0.14, 0.23) if o['kind'] == 'fog' or (o['vis'] or 1e9) < 1000 else (1, 1, 1), (1, 1, 1) if o['kind'] == 'fog' or (o['vis'] or 1e9) < 1000 else (0.08, 0.14, 0.23), o['vis'] or 0))
            else:
                f = FC[p['id']][k]
                if f['level'] is None: c.arc(x, y, 4, 0, 2 * math.pi); c.set_source_rgba(0.45, 0.52, 0.60, 0.7); c.set_line_width(1.2); c.stroke(); continue
                lv = f['level']; r = 6 if lv == 0 else 9 if lv == 1 else 12
                if ap: c.rectangle(x - r, y - r, 2 * r, 2 * r)
                else: c.arc(x, y, r, 0, 2 * math.pi)
                c.set_source_rgb(*hexc(RISK[lv][0])); c.fill_preserve(); c.set_source_rgb(0.05, 0.10, 0.18); c.set_line_width(1.6); c.stroke()
                o0 = p['obs'].get('0')
                if o0 and f['models'].get('KUZ', (0, 0))[1] < 2 and lv < 2 and (o0['kind'] in ('fog', 'mist') or (o0['vis'] or 1e9) < 2000):   # seen now, the models give no fog: said, not hidden
                    c.new_path(); c.arc(x, y, r + 7, 0, 2 * math.pi); c.set_source_rgb(0.12, 0.37, 0.66); c.set_line_width(2.2); c.set_dash([4, 3]); c.stroke(); c.set_dash([])
                if f['fog']: lab.append((x, y, r, f"{f['fog']}/{f['n']}", (0.08, 0.14, 0.23), (1, 1, 1), -lv * 10 - f['fog']))
        LAB[:] = lab
    LAB = []
    def e(c):
        lab = LAB
        for x, y, r, s, bg, fg, pri in sorted(lab, key=lambda t: t[6]):   # the most important first
            c.select_font_face('Inter', cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_BOLD); c.set_font_size(15); w = c.text_extents(s)[4] + 14; h = 25
            cand = [(x + r + 4, y), (x - r - 4 - w, y), (x - w / 2, y - r - 16), (x - w / 2, y + r + 16), (x + r + 2, y - 20), (x + r + 2, y + 20), (x - r - 2 - w, y - 20), (x - r - 2 - w, y + 20)]
            cand += [(x + dx * f - (w if dx < 0 else w / 2 if dx == 0 else 0), y + dy * f) for f in (45, 70, 95) for dx, dy in ((1, 0), (-1, 0), (0, -1), (0, 1), (0.8, -0.8), (0.8, 0.8), (-0.8, -0.8), (-0.8, 0.8))]
            for strict, (bx, by) in [(True, q) for q in cand]:   # never over a centre's name: further out with a leader line instead
                b = (bx, by - h / 2, bx + w, by + h / 2)
                if b[1] < R.HDR_H + 8 or b[3] > R.FOOT_Y - 6 or b[0] < 8 or b[2] > W - 8: continue
                if any(not (b[2] < o[0] or b[0] > o[2] or b[3] < o[1] or b[1] > o[3]) for o in boxes): continue
                if occ is not None and strict:
                    x0_, y0_, x1_, y1_ = int(max(0, b[0])), int(max(0, b[1])), int(min(W - 1, b[2])), int(min(H - 1, b[3]))
                    if occ[y1_, x1_] - occ[y0_, x1_] - occ[y1_, x0_] + occ[y0_, x0_] > 0.10 * (x1_ - x0_) * (y1_ - y0_): continue   # a centre's name under it
                if any(math.hypot(xy[q][0] - min(max(xy[q][0], b[0]), b[2]), xy[q][1] - min(max(xy[q][1], b[1]), b[3])) < 9 for q in xy if xy[q] != [x, y]): continue
                boxes.append(b); chip(c, s, bx, by, bg, fg)
                if abs(bx - x) > r + 20 or abs(by - y) > r + 22:   # moved further out: a thin leader to its point
                    ex, ey = min(max(x, b[0]), b[2]), min(max(y, b[1]), b[3]); c.move_to(x, y); c.line_to(ex, ey); c.set_source_rgba(0.08, 0.14, 0.23, 0.8); c.set_line_width(1.2); c.stroke()
                break
    return surface(d), surface(e)


# ── the caption under the post (uz, ru) ────────────────────────────────────────────────────────────────────────────────────────────
def caption(J, FC, L):
    now = P_(J['now']); pts = {p['id']: p for p in J['points']}
    head = (f"<b>🌫 Tuman · fakt va 6 soatlik prognoz</b>\n🕒 {R.dname(now.date(), L)} {now:%H:%M} holatiga" if L == 'uz'
            else f"<b>🌫 Туман · факт и прогноз на 6 часов</b>\n🕒 на {now:%H:%M} {R.dname(now.date(), L)}")
    seen = sorted([(p, p['obs']['0']) for p in J['points'] if '0' in p['obs'] and p['obs']['0']['vis'] is not None and (p['obs']['0']['vis'] < 5000 or p['obs']['0']['kind'] == 'fog')],
                  key=lambda t: t[1]['vis'])
    fact = ('👁 <b>Hozir (kuzatuv):</b> ' if L == 'uz' else '👁 <b>Сейчас (наблюдения):</b> ')
    if seen:
        fact += ', '.join(f"{p[L]} {vtxt(o['vis'], L)}" + (f" ({KIND[L][o['kind']]})" if o['kind'] else '') for p, o in seen[:6]) + ('.' if len(seen) <= 6 else (f' va yana {len(seen) - 6}.' if L == 'uz' else f' и ещё {len(seen) - 6}.'))
    else: fact += ('ko‘rinish hamma joyda 5 km dan yaxshi.' if L == 'uz' else 'видимость везде лучше 5 км.')
    risk = []
    for pid, rows in FC.items():
        hrs = [k for k in range(1, 7) if rows[k]['level'] is not None and rows[k]['level'] >= 2 and rows[k]['fog'] >= 2]
        if hrs: risk.append((pid, hrs, max(rows[k]['level'] for k in hrs), max(rows[k]['fog'] for k in hrs), max(rows[k]['n'] for k in hrs)))
    risk.sort(key=lambda t: (-t[2], -t[3]))
    fc = ('📈 <b>6 soatlik prognoz:</b> ' if L == 'uz' else '📈 <b>Прогноз на 6 часов:</b> ')
    if risk:
        items = []
        for pid, hrs, lv, nf, n in risk[:6]:
            a, b = now + dt.timedelta(hours=hrs[0]), now + dt.timedelta(hours=hrs[-1])
            items.append(f"{pts[pid][L]} — {a:%H}–{b:%H}:00, {RISK[lv][1 if L == 'uz' else 2]} ({nf}/{n})")
        fc += '; '.join(items) + '.'
    else: fc += ('modellar tuman kutmayapti (hech bir nuqtada ikki model birga tuman ko‘rsatmaydi).' if L == 'uz' else 'модели туман не ждут (ни в одной точке его не дают хотя бы две модели).')
    miss = [pts[pid][L] for pid, rows in FC.items() if '0' in pts[pid]['obs'] and (pts[pid]['obs']['0']['kind'] in ('fog', 'mist') or (pts[pid]['obs']['0']['vis'] or 1e9) < 2000)
            and all((rows[k]['level'] or 0) < 2 for k in range(1, 7))]
    if miss:
        fc += ((' Hozir g‘ubor yoki tuman kuzatilayotgan joylarda (' + ', '.join(dict.fromkeys(miss[:5])) + ') modellar tuman ko‘rsatmayapti — kuzatuvlarga e’tibor bering.') if L == 'uz'
               else (' Там, где сейчас наблюдаются дымка или туман (' + ', '.join(dict.fromkeys(miss[:5])) + '), модели туман не дают — ориентируйтесь на наблюдения.'))
    note = ('<blockquote expandable>ℹ️ Fakt — aeroportlar (METAR) va O‘zgidromet stansiyalari (SYNOP) kuzatuvi, Meteosat-9 (© EUMETSAT). Prognoz — ECMWF IFS 0,1°, NOAA GFS, ECMWF AIFS va hozirgi kuzatuv bilan tuzatilgan IFS (xatosi keyingi soatlarda so‘nib boradi); '
            'har biri alohida baholanadi, raqam — tuman ko‘rsatgan baholar soni. G‘ubor tuman emas. Osmon ob havo — mustaqil axborot loyihasi, O‘zgidrometning rasmiy prognozi emas.</blockquote>' if L == 'uz'
            else '<blockquote expandable>ℹ️ Факт — наблюдения аэропортов (METAR) и станций Узгидромета (SYNOP), Meteosat-9 (© EUMETSAT). Прогноз — ECMWF IFS 0,1°, NOAA GFS, ECMWF AIFS и IFS с поправкой по текущим наблюдениям (поправка затухает с часами); '
            'каждая оценка отдельно, цифра — сколько из них дают туман. Дымка — не туман. Osmon ob havo — независимый проект, не официальный прогноз Узгидромета.</blockquote>')
    return f"{head}\n\n{fact}\n{fc}\n\n{note}\n📣 @osmon_obhavo · 🤖 @ObHavo_ECMWF_bot"


def main():
    ap = argparse.ArgumentParser(); ap.add_argument('out'); ap.add_argument('--data', required=True); ap.add_argument('--lang', default='uz'); ap.add_argument('--stills', action='store_true')
    a = ap.parse_args(); D = pathlib.Path(a.data); out = pathlib.Path(a.out); out.mkdir(parents=True, exist_ok=True); L = a.lang
    J = json.load(open(D / 'now.json')); FC = forecast(D, J); now = P_(J['now'])
    MM = json.load(open(D / 'models.json')) if (D / 'models.json').exists() else {}; FM = json.load(open(D / 'fog_meta.json')) if (D / 'fog_meta.json').exists() else {}
    M = R.Map(); base = R.base_layer(M).copy()
    try: rel = R.relief_layer(M); straight(base, rel)
    except Exception as e: print('relief unavailable:', e)
    ov = R.overlay_layer(M, L)
    pts = [p for p in J['points'] if 55.8 <= p['lon'] <= 73.3 and 37.0 <= p['lat'] <= 45.7]
    xy = layout(M, pts)
    txt = (ov[..., 3] > 150).astype(np.int32)   # the names with their white halo (lines are thin)
    occ = txt.cumsum(0).cumsum(1)
    runs = ' · '.join(x for x in [f"IFS {FM['run'][5:13].replace('T', ' ')}z" if FM.get('run') else '', f"GFS {MM['gfs']['run'][5:13].replace('T', ' ')}z" if 'gfs' in MM else '',
                                  f"AIFS {MM['aifs']['run'][5:13].replace('T', ' ')}z" if 'aifs' in MM else ''] if x)
    keys = []
    for k in list(range(-4, 1)) + list(range(1, 7)):
        act = 'fact' if k <= 0 else 'fc'; t = now + dt.timedelta(hours=k)
        im = base.copy(); st = None
        if act == 'fact' and (D / f'sat_{k}.npy').exists():
            v, share = sat_veil(M, np.load(D / f'sat_{k}.npy')); straight(im, v); st = J['sat'].get(str(k))
        ft, xs, yl = footer(L, act, now, 6, st)
        sub = (('Kuzatuv: aeroportlar (METAR), O‘zgidromet stansiyalari (SYNOP)' + (f", Meteosat-9 {(P_(st) + dt.timedelta(hours=TZ)):%H:%M}" if st else '')) if L == 'uz'
               else ('Наблюдения: аэропорты (METAR), станции Узгидромета (SYNOP)' + (f", Meteosat-9 {(P_(st) + dt.timedelta(hours=TZ)):%H:%M}" if st else ''))) if act == 'fact' else \
              ((f'Prognoz: har bir baho alohida — {runs} · IFS + hozirgi kuzatuv' if L == 'uz' else f'Прогноз: каждая оценка отдельно — {runs} · IFS + текущие наблюдения'))
        shp, chp = markers(L, pts, xy, act, k, FC, occ)
        over(im, shp); straight(im, ov); over(im, chp)   # the points, then the borders and names, then the value tags (kept off the names)
        over(im, ft); over(im, header(L, t, act, sub))   # the cards last: nothing of the map over them
        # the marker on the time line
        def mk(c, k=k):
            x = xs(k); c.arc(x, yl, 11, 0, 2 * math.pi); c.set_source_rgb(1, 1, 1); c.fill(); c.arc(x, yl, 8, 0, 2 * math.pi); c.set_source_rgb(*((0.08, 0.14, 0.23) if k <= 0 else hexc('#1F5FA8'))); c.fill()
        over(im, surface(mk))
        keys.append((k, im))
        if a.stills: import cv2; cv2.imwrite(str(out / f'still_{k:+d}.png'), im[..., ::-1])
    # the end card: the summary over the last frame
    cap = {Lc: caption(J, FC, Lc) for Lc in ('uz', 'ru')}
    endim = keys[-1][1].copy()
    def card(c):
        import re
        text = R._ctx_text(c); x, y, w = 360, 250, W - 720
        lines = [re.sub(r'^[^\w«(]+', '', re.sub(r'<[^>]+>', '', l)).strip() for l in cap[L].split('\n')[3:5]]   # the fact and the forecast lines, no emoji (Inter has none)
        R._card(c, x, y, w, 330, 24, 0.97)
        text('XULOSA' if L == 'uz' else 'ВЫВОД', x + 40, y + 56, 26, A.INK, True)
        yy = y + 104
        for l in lines:
            words = l.split(' '); cur = ''
            for wd in words:
                c.select_font_face('Inter', cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_BOLD); c.set_font_size(21)
                if c.text_extents(cur + ' ' + wd)[4] > w - 80: text(cur, x + 40, yy, 21, A.INK, True); yy += 32; cur = wd
                else: cur = (cur + ' ' + wd).strip()
            text(cur, x + 40, yy, 21, A.INK, True); yy += 46
    over(endim, surface(card))
    if a.stills:
        import cv2; cv2.imwrite(str(out / 'still_end.png'), endim[..., ::-1])
    # the film: every hour held, cross-faded; «now → forecast» marked by the header chip; the end card
    hold, fade, endhold = 2.3, 0.5, 4.0
    seq = []
    for i, (k, im) in enumerate(keys):
        nh = int(hold * FPS); nf = int(fade * FPS) if i < len(keys) - 1 else 0
        seq += [(im, None, 0.0)] * nh
        if nf:
            nxt = keys[i + 1][1]; seq += [(im, nxt, (j + 1) / (nf + 1)) for j in range(nf)]
    nf = int(fade * FPS); seq += [(keys[-1][1], endim, (j + 1) / (nf + 1)) for j in range(nf)] + [(endim, None, 0.0)] * int(endhold * FPS)
    mp4 = out / f'fog_now_{L}.mp4'; tmp = out / f'.fog_now_{L}.tmp.mp4'
    p = subprocess.Popen(['ffmpeg', '-y', '-loglevel', 'error', '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-s', f'{W}x{H}', '-r', str(FPS), '-i', '-',
                          '-c:v', 'libx264', '-preset', 'veryfast', '-crf', '22', '-pix_fmt', 'yuv420p', '-movflags', '+faststart', str(tmp)], stdin=subprocess.PIPE)
    for x, y, q in seq:
        fr = x if y is None else (x.astype(np.float32) * (1 - q) + y.astype(np.float32) * q).astype(np.uint8)
        p.stdin.write(np.ascontiguousarray(fr).tobytes())
    p.stdin.close(); p.wait()
    if p.returncode == 0: tmp.rename(mp4)
    json.dump(dict(now=J['now'], made=dt.datetime.utcnow().strftime('%Y-%m-%dT%H:%MZ'), models=MM, ifs=FM.get('run'), sat=J['sat'], caption_one=cap,
                   seconds=round(len(seq) / FPS, 1), forecast={pid: {k: v for k, v in rows.items()} for pid, rows in FC.items()}),
              open(out / 'fog_now.json', 'w'), ensure_ascii=False, indent=1)
    print('film', mp4, round(len(seq) / FPS, 1), 's'); print(cap['uz']); print(cap['ru'])


if __name__ == '__main__':
    main()
