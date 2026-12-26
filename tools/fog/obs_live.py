"""Osmon «Qor va tuman · onlayn» — the last 6 hours of OBSERVED snow and fog (the owner, 26.12.2026 11:59; brief: claude/obs-live-tz.md).

Sources (observations only, no model):
  · 11 airports — METAR / SPECI (aviationweather.gov, every 30 min): every weather group of the report (SN, -SN, +SN, SHSN, BLSN, RASN,
    FZRA, FZDZ, FG, FZFG, BR …), the visibility;
  · Uzhydromet stations — SYNOP via OGIMET (3-hourly, some hourly): ww (40–49 fog, 10 mist, 70–79 snow, 85–86 snow showers, 68–69 / 83–84
    rain and snow, 56–57 / 66–67 freezing), the visibility.
The fill: around each reporting point a soft zone (snow ~25 km, fog ~15 km) in the class colour — said on the screen as the zone of that
observation, not a measured area. A point with no report in the frame's window shows nothing.

  python obs_live.py OUT [--hours 6] [--stills]      (fetches the data itself; OUT/obs_live_uz.mp4, OUT/obs_live.json with the captions)
"""
import argparse, datetime as dt, json, math, pathlib, re, subprocess, sys
import numpy as np

HERE = pathlib.Path(__file__).resolve().parent; ROOT = HERE.parents[1]
sys.path[:0] = [str(HERE), str(ROOT / 'tools' / 'radar'), str(ROOT / 'tools' / 'osmon')]
import facts as FA, obs as OB, fog_now as FN
import render as R
import render_arctic as A
import cairocffi as cairo
import requests

W, H, FPS, TZ = R.W, R.H, 30, 5
hexc = FN.hexc
P_ = FN.P_
WX = re.compile(r'^(?:[-+]|VC)?(?:MI|BC|PR|DR|BL|SH|TS|FZ)?(?:DZ|RA|SN|SG|PL|GR|GS|UP|BR|FG|FU|VA|DU|SA|HZ)+$')
# the classes: colour, zone radius (km)
CLS = {'snow1': ('#B596E3', 45), 'snow2': ('#7442B0', 45), 'snow3': ('#3F1673', 45), 'mix': ('#CF4F93', 40), 'frz': ('#D7263D', 30),
       'fog': ('#5E6E80', 30), 'fogd': ('#33404E', 30), 'mist': ('#9DAEBF', 25)}   # the zone radius (km): visible on the whole-country map
GRP = {'snow1': 'snow', 'snow2': 'snow', 'snow3': 'snow', 'mix': 'snow', 'fog': 'fog', 'fogd': 'fog', 'frz': 'frz', 'mist': 'mist'}
NAME = {'uz': {'snow1': 'kuchsiz qor', 'snow2': 'qor', 'snow3': 'kuchli qor', 'mix': 'qor aralash yomg‘ir', 'frz': 'muzli yomg‘ir', 'fog': 'tuman', 'fogd': 'quyuq tuman', 'mist': 'g‘ubor'},
        'ru': {'snow1': 'слабый снег', 'snow2': 'снег', 'snow3': 'сильный снег', 'mix': 'снег с дождём', 'frz': 'ледяной дождь', 'fog': 'туман', 'fogd': 'сильный туман', 'mist': 'дымка'}}


def metar_cls(tokens, vis):
    """the classes of one METAR: snow (by intensity), rain and snow, freezing precipitation, fog (dense under 200 m), mist"""
    out = set()
    for t in tokens:
        if t.startswith('RE') or t.startswith('VC'): continue
        heavy, light = t.startswith('+'), t.startswith('-'); b = t.lstrip('+-')
        if 'FZRA' in b or 'FZDZ' in b: out.add('frz')
        elif 'SN' in b and ('RA' in b or 'DZ' in b): out.add('mix')
        elif 'SN' in b or 'SG' in b: out.add('snow3' if heavy else 'snow1' if light else 'snow2')
        if 'FG' in b and not b.startswith(('MI', 'BC', 'PR')): out.add('fogd' if (vis is not None and vis < 200) else 'fog')
        elif 'BR' in b: out.add('mist')
    return out


def synop_cls(ww, vis):
    if ww is None: return set()
    w = int(ww); out = set()
    if 40 <= w <= 49 or w in (11, 12): out.add('fogd' if (vis is not None and vis < 200) else 'fog')
    elif w == 10: out.add('mist')
    if w in (70, 71, 85): out.add('snow1')
    elif w in (72, 73, 86): out.add('snow2' if w != 86 else 'snow3')
    elif w in (74, 75): out.add('snow3')
    elif w in (68, 69, 83, 84): out.add('mix')
    elif w in (56, 57, 66, 67): out.add('frz')
    return out


NEIGH = {   # the neighbours' airports near Uzbekistan (the owner, 26.12.2026): ICAO: ru, uz, lat, lon
    'UAAA': ('Алматы', 'Olmaota', 43.352, 77.040), 'UADD': ('Тараз', 'Taroz', 42.853, 71.303), 'UAII': ('Шымкент', 'Chimkent', 42.364, 69.479),
    'UAIT': ('Туркестан', 'Turkiston', 43.313, 68.548), 'UAOO': ('Кызылорда', 'Qizilo‘rda', 44.706, 65.592), 'UCFM': ('Бишкек', 'Bishkek', 43.061, 74.478),
    'UCFO': ('Ош', 'O‘sh', 40.609, 72.793), 'UTDD': ('Душанбе', 'Dushanbe', 38.543, 68.825), 'UTDL': ('Худжанд', 'Xo‘jand', 40.215, 69.695),
    'UTDK': ('Куляб', 'Ko‘lob', 37.986, 69.805), 'UTAA': ('Ашхабад', 'Ashxobod', 37.987, 58.361), 'UTAV': ('Туркменабад', 'Turkmanobod', 39.083, 63.613),
    'UTAT': ('Дашогуз', 'Dashoguz', 41.761, 59.826), 'UTAM': ('Мары', 'Mari', 37.620, 61.897), 'OAMS': ('Мазари-Шариф', 'Mozori Sharif', 36.707, 67.210)}


def collect(hours):
    utc = dt.datetime.utcnow()
    r = requests.get('https://aviationweather.gov/api/data/metar', params=dict(ids=','.join(list(FA.AIRPORTS) + list(NEIGH)), hours=hours + 1, format='raw'), headers=FA.UA, timeout=60)
    met = {}
    for l in r.text.splitlines():
        g = l.split()
        if len(g) < 4: continue
        i = 1 if g[0] in ('METAR', 'SPECI') else 0; icao = g[i]
        if icao not in FA.AIRPORTS and icao not in NEIGH: continue
        m = re.fullmatch(r'(\d\d)(\d\d)(\d\d)Z', g[i + 1])
        if not m: continue
        t = utc.replace(day=int(m[1]), hour=int(m[2]), minute=int(m[3]), second=0, microsecond=0)
        if t > utc + dt.timedelta(minutes=5): continue
        body = g[i + 2:]
        if 'RMK' in body: body = body[:body.index('RMK')]
        vis = 10000 if 'CAVOK' in body else next((int(x) for x in body if re.fullmatch(r'\d{4}', x)), None)
        toks = [x for x in body if WX.match(x)]
        tm = next((re.fullmatch(r'(M?\d\d)/(M?\d\d)?', x) for x in body if re.fullmatch(r'M?\d\d/(M?\d\d)?', x)), None)
        temp = (-int(tm[1][1:]) if tm[1].startswith('M') else int(tm[1])) if tm else None
        cov = [x[:3] for x in body if re.fullmatch(r'(FEW|SCT|BKN|OVC)\d{3}(CB|TCU)?', x)] + (['VV'] if any(x.startswith('VV') for x in body) else [])
        n8 = 0 if ('CAVOK' in body or 'NSC' in body or 'SKC' in body or 'CLR' in body or 'NCD' in body) else max([{'FEW': 2, 'SCT': 4, 'BKN': 6, 'OVC': 8, 'VV': 8}[c] for c in cov], default=None)
        met.setdefault(icao, []).append(dict(time=t.strftime('%Y-%m-%dT%H:%MZ'), vis=vis, wx=' '.join(toks), cls=sorted(metar_cls(toks, vis)), raw=l.strip(), temp=temp, n8=n8))
    pts = [dict(id=k, src='METAR', ru=v[0], uz=v[1], lat=v[2], lon=v[3], rep=sorted(met.get(k, []), key=lambda o: o['time'])) for k, v in FA.AIRPORTS.items()]
    pts += [dict(id=k, src='METAR', neigh=True, ru=v[0], uz=v[1], lat=v[2], lon=v[3], rep=sorted(met.get(k, []), key=lambda o: o['time'])) for k, v in NEIGH.items()]
    try:
        for s in OB.latest(utc, hours=hours + 3, series=True):
            pts.append(dict(id=s['id'], src='SYNOP', ru=s['ru'], uz=s['uz'], lat=s['lat'], lon=s['lon'],
                            rep=[dict(time=x['time'], vis=x['vis'], wx=x['ww'] or '', cls=sorted(synop_cls(x['ww'], x['vis'])), temp=x.get('temp'), n8=x.get('n8')) for x in s.get('series', [])]))
    except Exception as e: print('SYNOP unavailable:', e)
    return utc, pts


def frame_obs(p, t):
    """the report shown at frame time t: METAR within 20 min; SYNOP the last within 3 h before"""
    if p['src'] == 'METAR':
        near = [o for o in p['rep'] if abs((P_(o['time']) - t).total_seconds()) <= 20 * 60]
        return min(near, key=lambda o: abs((P_(o['time']) - t).total_seconds())) if near else None
    back = [o for o in p['rep'] if t - dt.timedelta(hours=3) <= P_(o['time']) <= t + dt.timedelta(minutes=5)]
    return back[-1] if back else None


def surface(draw, h=H): return FN.surface(draw, h)


def header(L, t, sub):
    def d(c):
        text = R._ctx_text(c); R._card(c, 20, 12, W - 40, R.HDR_H - 12); A.logo(c, 96, 18, 0.6)
        text('O‘ZBEKISTON · QOR VA TUMAN · KUZATUV (ONLAYN)' if L == 'uz' else 'УЗБЕКИСТАН · СНЕГ И ТУМАН · НАБЛЮДЕНИЯ (ОНЛАЙН)', 182, 46, 17, A.BLUE_T, True)
        w_ = text(f"{FN.tdate(t, L)} · {t:%H:%M}", 182, 88, 34, A.INK, True); text('UTC+5', 182 + w_ + 12, 88, 20, A.SUB, True)
        text(sub, 182, 112, 16, A.SUB)
        lab = 'FAKT · kuzatuv' if L == 'uz' else 'ФАКТ · наблюдения'
        c.select_font_face('Inter', cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_BOLD); c.set_font_size(22); ww = c.text_extents(lab)[4] + 40
        A.rrect(c, W - 50 - ww, 34, ww, 46, 23); c.set_source_rgb(0.08, 0.14, 0.23); c.fill(); text(lab, W - 50 - ww / 2, 65, 22, (1, 1, 1), True, 'c')
    return surface(d, R.HDR_H + 10)


def footer(L, times):
    FY = R.FOOT_Y; x0, x1, yl = 140, W - 140, R.FOOT_Y + 150; n = len(times) - 1
    xs = lambda i: x0 + i / max(1, n) * (x1 - x0)
    def d(c):
        text = R._ctx_text(c); R._card(c, 20, FY, W - 40, H - FY - 12); y = FY + 34
        text('Kuzatilgan hodisa' if L == 'uz' else 'Наблюдаемое явление', 56, y, 16, A.INK, True); x = 56
        for k in ('snow1', 'snow2', 'snow3', 'mix', 'frz', 'fog', 'fogd', 'mist'):
            c.new_path(); c.arc(x + 11, y + 26, 11, 0, 2 * math.pi); c.set_source_rgb(*hexc(CLS[k][0])); c.fill_preserve(); c.set_source_rgba(0.08, 0.14, 0.23, 0.6); c.set_line_width(1); c.stroke()
            x += 28 + text(NAME[L][k], x + 28, y + 32, 15, A.INK, True) + 22
        text(('Zona — kuzatuv nuqtasi atrofida taxminan 25–45 km; o‘lchangan maydon emas' if L == 'uz' else 'Зона — около 25–45 км вокруг пункта наблюдения; не измеренная площадь'), 56, y + 62, 14, A.SUB, True)
        c.set_source_rgba(0.08, 0.14, 0.23, 0.25); c.set_line_width(6); c.set_line_cap(cairo.LINE_CAP_ROUND); c.move_to(x0, yl); c.line_to(x1, yl); c.stroke()
        for i, t in enumerate(times):
            c.set_source_rgb(0.08, 0.14, 0.23); c.rectangle(xs(i) - 1, yl - (8 if t.minute == 0 else 4), 2, 16 if t.minute == 0 else 8); c.fill()
            if t.minute == 0: text(f'{t:%H:%M}', xs(i), yl + 30, 15, A.SUB, True, 'c')
        text('METAR (aviationweather.gov), O‘zgidromet SYNOP (OGIMET) · faqat kuzatuvlar, model yo‘q · O‘zgidrometning rasmiy ma’lumoti emas' if L == 'uz'
             else 'METAR (aviationweather.gov), SYNOP Узгидромета (OGIMET) · только наблюдения, без моделей · не официальные данные Узгидромета', 56, H - 22, 13, A.SUB)
        text('@osmon_obhavo · @ObHavo_ECMWF_bot', W - 50, H - 22, 13, A.SUB, False, 'r')
    return surface(d), xs, yl


def zones(M, pts, t):
    """the class masks of one frame (max of the soft discs around the reporting points)"""
    masks = {k: np.zeros((H, W), np.float32) for k in CLS}; km = 1000.0 / M.s   # px per km
    seen = []
    for p in pts:
        o = frame_obs(p, t)
        if not o or not o['cls']: continue
        x, y = M.px(p['lon'], p['lat']); x, y = float(x), float(y); seen.append((p, o))
        for k in o['cls']:
            r = CLS[k][1] * km; x0, x1, y0, y1 = int(max(0, x - 1.4 * r)), int(min(W, x + 1.4 * r)), int(max(0, y - 1.4 * r)), int(min(H, y + 1.4 * r))
            if x1 <= x0 or y1 <= y0: continue
            gy, gx = np.mgrid[y0:y1, x0:x1]; d2 = ((gx - x) ** 2 + (gy - y) ** 2) / (r * r)
            a = np.exp(-d2 * 1.6) * (d2 < 1.96); masks[k][y0:y1, x0:x1] = np.maximum(masks[k][y0:y1, x0:x1], a)
    return masks, seen


def paint(im, masks):
    order = ['mist', 'snow1', 'snow2', 'snow3', 'mix', 'frz', 'fog', 'fogd']   # snow under fog: the fog veil on top
    for k in order:
        a = masks[k][..., None] * (0.72 if k.startswith('snow') or k in ('mix', 'frz') else 0.62 if k == 'mist' else 0.78)
        if a.max() <= 0: continue
        col = np.array(hexc(CLS[k][0])) * 255; im[:] = (im.astype(np.float32) * (1 - a) + col * a).clip(0, 255).astype(np.uint8)


def chips(L, M, seen, occ):
    def d(c):
        boxes = []
        pri = lambda po: min(['fogd', 'snow3', 'frz', 'fog', 'snow2', 'mix', 'snow1', 'mist'].index(k) for k in po[1]['cls'])
        for p, o in sorted(seen, key=pri):
            if set(o['cls']) == {'mist'} and (o.get('vis') or 1e9) >= 2000: continue   # light mist: the colour only
            x, y = M.px(p['lon'], p['lat']); x, y = float(x), float(y)
            nm = p[L].replace(' (aeroport)', ' aerop.').replace(' (аэропорт)', ' аэроп.')
            s = f"{nm} · {', '.join(NAME[L][k] for k in sorted(o['cls'], key=lambda k: list(CLS).index(k)))}" + (f" · {FN.vtxt(o['vis'], L)}" if o.get('vis') is not None and o['vis'] < 5000 else '')
            c.new_path(); c.arc(x, y, 6, 0, 2 * math.pi); c.set_source_rgb(1, 1, 1); c.fill_preserve(); c.set_source_rgb(0.08, 0.14, 0.23); c.set_line_width(2); c.stroke()
            c.select_font_face('Inter', cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_BOLD); c.set_font_size(15); w = c.text_extents(s)[4] + 14; h = 25
            cand = [(x + 10, y), (x - 10 - w, y), (x - w / 2, y - 22), (x - w / 2, y + 22)] + [(x + dx * f - (w if dx < 0 else w / 2 if dx == 0 else 0), y + dy * f) for f in (45, 75) for dx, dy in ((1, 0), (-1, 0), (0, -1), (0, 1), (0.8, -0.8), (0.8, 0.8), (-0.8, -0.8), (-0.8, 0.8))]
            for bx, by in cand:
                b = (bx, by - h / 2, bx + w, by + h / 2)
                if b[1] < R.HDR_H + 8 or b[3] > R.FOOT_Y - 6 or b[0] < 8 or b[2] > W - 8: continue
                if any(not (b[2] < q[0] or b[0] > q[2] or b[3] < q[1] or b[1] > q[3]) for q in boxes): continue
                x0_, y0_, x1_, y1_ = int(b[0]), int(b[1]), int(min(W - 1, b[2])), int(min(H - 1, b[3]))
                if occ[y1_, x1_] - occ[y0_, x1_] - occ[y1_, x0_] + occ[y0_, x0_] > 0.10 * (x1_ - x0_) * (y1_ - y0_): continue
                boxes.append(b); FN.chip(c, s, bx, by, (0.08, 0.14, 0.23), (1, 1, 1))
                if abs(bx - x) > 30 or abs(by - y) > 30:
                    ex, ey = min(max(x, b[0]), b[2]), min(max(y, b[1]), b[3]); c.move_to(x, y); c.line_to(ex, ey); c.set_source_rgba(0.08, 0.14, 0.23, 0.8); c.set_line_width(1.2); c.stroke()
                break
    return surface(d)


def caption(L, last, seen_now, since, first=None):
    head = (f"<b>🌨 Qor va tuman · kuzatuv</b>\n🕒 {R.dname(last.date(), L)} {last:%H:%M} holatiga" if L == 'uz' else f"<b>🌨 Снег и туман · наблюдения</b>\n🕒 на {last:%H:%M} {R.dname(last.date(), L)}")
    rows = []
    for grp, keys, gk in ((('Qor' if L == 'uz' else 'Снег'), ('snow1', 'snow2', 'snow3', 'mix'), 'snow'), (('Tuman' if L == 'uz' else 'Туман'), ('fog', 'fogd'), 'fog'),
                          (('Muzli yomg‘ir' if L == 'uz' else 'Ледяной дождь'), ('frz',), 'frz'), (('G‘ubor' if L == 'uz' else 'Дымка'), ('mist',), 'mist')):
        it = [(p, o) for p, o in seen_now if set(o['cls']) & set(keys)]
        if it:
            rows.append(f"• <b>{grp}:</b> " + ', '.join(p[L].replace(' (aeroport)', ' aeroporti').replace(' (аэропорт)', ', аэропорт') + (f" {FN.vtxt(o['vis'], L)}" if o.get('vis') is not None and o['vis'] < 5000 else '') +
                                                      ((f" ({since[(p['id'], gk)]:%H:%M} dan beri)" if L == 'uz' else f" (с {since[(p['id'], gk)]:%H:%M})") if since.get((p['id'], gk)) and since[(p['id'], gk)] != first else
                (' (6 soatdan ortiq)' if L == 'uz' else ' (более 6 часов)') if since.get((p['id'], gk)) else '') for p, o in it[:8]) + '.')
    body = '\n'.join(rows) if rows else ('Hozir aeroportlar va stansiyalarda qor ham, tuman ham kuzatilmayapti.' if L == 'uz' else 'Сейчас ни аэропорты, ни станции не сообщают о снеге или тумане.')
    note = ('<blockquote expandable>ℹ️ Faqat kuzatuvlar: aeroportlar (METAR, har 30 daqiqada) va O‘zgidromet stansiyalari (SYNOP). Rang — kuzatuv nuqtasi atrofidagi taxminiy zona. '
            'Osmon ob havo — mustaqil loyiha, O‘zgidrometning rasmiy ma’lumoti emas.</blockquote>' if L == 'uz'
            else '<blockquote expandable>ℹ️ Только наблюдения: аэропорты (METAR, каждые 30 минут) и станции Узгидромета (SYNOP). Цвет — примерная зона вокруг пункта наблюдения. '
            'Osmon ob havo — независимый проект, не официальные данные Узгидромета.</blockquote>')
    return f"{head}\n\n{body}\n\n{note}\n📣 @osmon_obhavo · 🤖 @ObHavo_ECMWF_bot"


def main():
    ap = argparse.ArgumentParser(); ap.add_argument('out'); ap.add_argument('--hours', type=int, default=6); ap.add_argument('--stills', action='store_true'); ap.add_argument('--lang', default='uz'); ap.add_argument('--style', default='cine')
    a = ap.parse_args(); out = pathlib.Path(a.out); out.mkdir(parents=True, exist_ok=True); L = a.lang
    utc, pts = collect(a.hours)
    lastm = max((P_(o['time']) for p in pts if p['src'] == 'METAR' for o in p['rep']), default=utc)
    end = lastm.replace(minute=0 if lastm.minute < 30 else 30, second=0, microsecond=0)
    times = [end - dt.timedelta(minutes=30 * i) for i in range(2 * a.hours, -1, -1)]
    loc = [t + dt.timedelta(hours=TZ) for t in times]
    M = R.Map(); base = R.base_layer(M).copy()
    try: FN.straight(base, R.relief_layer(M))
    except Exception as e: print('relief unavailable:', e)
    ov = R.overlay_layer(M, L); occ = (ov[..., 3] > 150).astype(np.int32).cumsum(0).cumsum(1)
    ft, xs, yl = footer(L, loc)
    keys = []; since = {}
    for i, t in enumerate(times):
        masks, seen = zones(M, [p for p in pts if 55.8 <= p['lon'] <= 73.3 and 37.0 <= p['lat'] <= 45.7], t)
        now_keys = set()
        for p, o in seen:
            for g in {GRP[k] for k in o['cls']}:
                now_keys.add((p['id'], g)); since.setdefault((p['id'], g), loc[i])   # since when THIS phenomenon is reported here
        for key in list(since):
            if key not in now_keys: since.pop(key)   # the episode ended: «since» starts again
        last_seen = seen
        if a.style == 'cine': continue
        im = base.copy(); paint(im, masks); FN.straight(im, ov); FN.over(im, chips(L, M, seen, occ)); FN.over(im, ft)
        sub = ('Aeroportlar (METAR, har 30 daqiqa) · O‘zgidromet stansiyalari (SYNOP)' if L == 'uz' else 'Аэропорты (METAR, каждые 30 мин) · станции Узгидромета (SYNOP)')
        FN.over(im, header(L, loc[i], sub))
        def mk(c, i=i):
            x = xs(i); c.new_path(); c.arc(x, yl, 11, 0, 2 * math.pi); c.set_source_rgb(1, 1, 1); c.fill(); c.new_path(); c.arc(x, yl, 8, 0, 2 * math.pi); c.set_source_rgb(0.08, 0.14, 0.23); c.fill()
        FN.over(im, surface(mk)); keys.append(im)
        if a.stills and (i % 4 == 0 or i == len(times) - 1):
            import cv2; cv2.imwrite(str(out / f'still_{loc[i]:%H%M}.png'), im[..., ::-1])
        last_seen = seen
    cap = {Lc: caption(Lc, loc[-1], last_seen, since, loc[0]) for Lc in ('uz', 'ru')}
    if a.style == 'cine':
        secs = cine(out, L, times, loc, pts, last_seen, cap)
        json.dump(dict(made=utc.strftime('%Y-%m-%dT%H:%MZ'), last=f'{end:%Y-%m-%dT%H:%MZ}', seconds=secs, caption_one=cap,
                       now=[dict(id=p_['id'], name=p_['uz'], cls=o['cls'], vis=o.get('vis'), wx=o.get('wx')) for p_, o in last_seen], points=pts),
                  open(out / 'obs_live.json', 'w'), ensure_ascii=False, indent=1)
        print('film', secs, 's'); print(cap['uz']); return
    hold, fade, endhold = 1.4, 0.35, 3.0
    mp4 = out / f'obs_live_{L}.mp4'; tmp = out / f'.obs_live_{L}.tmp.mp4'
    p = subprocess.Popen(['ffmpeg', '-y', '-loglevel', 'error', '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-s', f'{W}x{H}', '-r', str(FPS), '-i', '-',
                          '-c:v', 'libx264', '-preset', 'veryfast', '-crf', '22', '-pix_fmt', 'yuv420p', '-movflags', '+faststart', str(tmp)], stdin=subprocess.PIPE)
    nfr = 0
    for i, im in enumerate(keys):
        for _ in range(int((endhold if i == len(keys) - 1 else hold) * FPS)): p.stdin.write(im.tobytes()); nfr += 1
        if i < len(keys) - 1:
            nf = int(fade * FPS)
            for j in range(nf):
                q = (j + 1) / (nf + 1); p.stdin.write((im.astype(np.float32) * (1 - q) + keys[i + 1].astype(np.float32) * q).astype(np.uint8).tobytes()); nfr += 1
    p.stdin.close(); p.wait()
    if p.returncode == 0: tmp.rename(mp4)
    json.dump(dict(made=utc.strftime('%Y-%m-%dT%H:%MZ'), last=f'{end:%Y-%m-%dT%H:%MZ}', seconds=round(nfr / FPS, 1), caption_one=cap,
                   now=[dict(id=p_['id'], name=p_['uz'], cls=o['cls'], vis=o.get('vis'), wx=o.get('wx')) for p_, o in last_seen], points=pts),
              open(out / 'obs_live.json', 'w'), ensure_ascii=False, indent=1)
    print('film', mp4, round(nfr / FPS, 1), 's'); print(cap['uz']); print(cap['ru'])



# ── the «live phenomena» look (the owner, 26.12.2026 12:06): no words on the map — falling snow and drifting fog in the observation zones ──
def cine(out, L, times, loc, pts, last_seen, cap):
    import cv2
    import fog_cine as FC
    M = R.Map(); NM = FC.Night(M)
    P = [p for p in pts if 55.8 <= p['lon'] <= 73.3 and 37.0 <= p['lat'] <= 45.7]
    Z = [zones(M, P, t)[0] for t in times]
    # the camera: on the area where snow / fog / mist is reported (the whole country when it is everywhere or nowhere)
    act = [M.px(p['lon'], p['lat']) for p in P if any(frame_obs(p, t) and frame_obs(p, t)['cls'] for t in times)]
    if act:
        ax_ = [float(x) for x, _ in act]; ay_ = [float(y) for _, y in act]
        x0_, x1_, y0_, y1_ = min(ax_) - 120, max(ax_) + 120, min(ay_) - 110, max(ay_) + 110
        z = float(np.clip(min((W - 160) / (x1_ - x0_), (H - 360) / (y1_ - y0_)), 1.0, 2.6)); cam = FC.Cam((x0_ + x1_) / 2, (y0_ + y1_) / 2, z, W / 2, H / 2 - 40)
    else: cam = FC.Cam(W / 2, H / 2, 1.0)
    A_ = cam.affine(); Z = [{k: cv2.warpAffine(v, A_, (W, H), flags=cv2.INTER_LINEAR) for k, v in m.items()} for m in Z]
    base = NM.draw(cam, L); FC.add_white(base, FC.vignette(), (2, 6, 12))
    grp = lambda m: dict(snow=np.maximum.reduce([m['snow1'] * 0.45, m['snow2'] * 0.75, m['snow3'], m['mix'] * 0.75]), fog=np.maximum(m['fog'] * 0.8, m['fogd']),
                         mist=m['mist'] * 0.55, frz=m['frz'])
    G = [grp(m) for m in Z]
    tex = FC.noise(W * 2, H, 21).astype(np.float32)
    rng = np.random.default_rng(5); NP = 26000
    px, py = rng.random(NP) * W, rng.random(NP) * H; vy = 40 + rng.random(NP) * 70; ph = rng.random(NP) * 6.28; thr = rng.random(NP); big = rng.random(NP) < 0.25
    def legend(c):
        text = R._ctx_text(c); x, y = W - 560, H - 190
        FC.A.rrect(c, x, y, 520, 64, 14); c.set_source_rgba(0.04, 0.09, 0.16, 0.72); c.fill()
        for i, (lab, col) in enumerate([(('qor' if L == 'uz' else 'снег'), (0.85, 0.78, 1.0)), (('tuman' if L == 'uz' else 'туман'), (0.93, 0.95, 0.98)),
                                        (('g‘ubor' if L == 'uz' else 'дымка'), (0.70, 0.76, 0.84)), (('muzli yomg‘ir' if L == 'uz' else 'ледяной дождь'), (1.0, 0.45, 0.45))]):
            xx = x + 22 + i * 125; c.new_path(); c.arc(xx + 8, y + 32, 8, 0, 6.283); c.set_source_rgb(*col); c.fill(); text(lab, xx + 24, y + 38, 15, (1, 1, 1), True)
    leg = FC.rgba_of(legend)
    sub = ('Aeroportlar va O‘zgidromet stansiyalari kuzatuvi · har 30 daqiqa' if L == 'uz' else 'Наблюдения аэропортов и станций Узгидромета · каждые 30 минут')
    def tl(k_):   # the time line −6 h … now
        def d(c):
            text = R._ctx_text(c); x0, x1, y = 120, W - 640, H - 70; n = len(times) - 1
            FC.A.rrect(c, x0 - 40, y - 46, x1 - x0 + 80, 82, 16); c.set_source_rgba(0.04, 0.09, 0.16, 0.65); c.fill()
            xs = lambda q: x0 + q / max(1, n) * (x1 - x0)
            c.set_line_cap(cairo.LINE_CAP_ROUND); c.set_line_width(4); c.set_source_rgba(1, 1, 1, 0.25); c.move_to(x0, y); c.line_to(x1, y); c.stroke()
            c.set_source_rgba(0.85, 0.78, 1.0, 0.95); c.move_to(x0, y); c.line_to(xs(k_), y); c.stroke()
            for q, t in enumerate(loc):
                if t.minute == 0: c.set_source_rgba(1, 1, 1, 0.6); c.rectangle(xs(q) - 1, y - 6, 2, 12); c.fill(); text(f'{t:%H:%M}', xs(q), y + 26, 13, (0.75, 0.82, 0.90), True, 'c')
            c.new_path(); c.arc(xs(k_), y, 9, 0, 6.283); c.set_source_rgb(1, 1, 1); c.fill()
        return FC.rgba_of(d)
    hold, fade, endhold = 1.6, 0.5, 3.0
    seq = []
    for i in range(len(times)):
        seq += [(i, i, 0.0)] * int((endhold if i == len(times) - 1 else hold) * FPS)
        if i < len(times) - 1: nf = int(fade * FPS); seq += [(i, i + 1, (j + 1) / (nf + 1)) for j in range(nf)]
    mp4 = out / f'obs_live_{L}.mp4'; tmp = out / f'.obs_live_{L}.tmp.mp4'
    pr = subprocess.Popen(['ffmpeg', '-y', '-loglevel', 'error', '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-s', f'{W}x{H}', '-r', str(FPS), '-i', '-',
                           '-c:v', 'libx264', '-preset', 'veryfast', '-crf', '21', '-pix_fmt', 'yuv420p', '-movflags', '+faststart', str(tmp)], stdin=subprocess.PIPE)
    titles = {}; tls = {}
    for f, (a, b, q) in enumerate(seq):
        tt = f / FPS; g = {k: G[a][k] * (1 - q) + G[b][k] * q for k in G[a]} if q else G[a]
        im = base.copy()
        sh = int(tt * 22) % W; T_ = tex[:, sh:sh + W]                                 # the mist drifts east
        fogA = np.clip(g['fog'] * (0.35 + 0.75 * T_) + g['mist'] * (0.15 + 0.45 * T_), 0, 0.9)
        FC.add_white(im, fogA, (232, 238, 246))
        if g['frz'].max() > 0: FC.add_white(im, g['frz'] * 0.45, (230, 90, 90))
        # the snow: flakes fall where it snows, more where it snows harder
        yy = (py + vy * tt) % H; xx = (px + 12 * np.sin(ph + tt * 1.3)) % W; ix, iy = xx.astype(int), yy.astype(int)
        on = g['snow'][iy, ix] > thr * 0.95 + 0.05
        if on.any():
            lay = np.zeros((H, W), np.float32); lay[iy[on & ~big], ix[on & ~big]] = 1.0; lay[iy[on & big], ix[on & big]] = 1.0
            lay = cv2.dilate(lay, np.ones((2, 2), np.uint8)); lb = np.zeros((H, W), np.float32); lb[iy[on & big], ix[on & big]] = 1.0
            lay = np.maximum(cv2.GaussianBlur(lay, (0, 0), 0.8) * 1.6, cv2.GaussianBlur(cv2.dilate(lb, np.ones((4, 4), np.uint8)), (0, 0), 1.2) * 1.4)
            FC.add_white(im, np.clip(lay, 0, 0.95), (245, 240, 255))
            FC.add_white(im, np.clip(g['snow'] * 0.22, 0, 0.25), (150, 120, 220))   # a faint violet glow of the snow zone
        k_ = a if q < 0.5 else b
        if k_ not in titles: titles[k_] = FC.title_card(L, loc[k_], 'fact', sub, ('QOR VA TUMAN · FAKT' if L == 'uz' else 'СНЕГ И ТУМАН · ФАКТ')); tls[k_] = tl(k_)
        FC.over(im, titles[k_]); FC.over(im, tls[k_]); FC.over(im, leg)
        pr.stdin.write(im.tobytes())
        if f in (0, len(seq) - 1): cv2.imwrite(str(out / f'cine_{f}.png'), im[..., ::-1])
    pr.stdin.close(); pr.wait()
    if pr.returncode == 0: tmp.rename(mp4)
    return round(len(seq) / FPS, 1)


if __name__ == '__main__':
    main()
