"""One-off 48-hour snow video for Tashkent and its 14 districts (for the admin only): hour-by-hour chart (temperature, snow cm/h, chance %),
wet / dry snow, how much falls, when it is strongest, the temperature after the snow, a district map and advice for shops.
Data: our ECMWF IFS HRES point forecasts (points.json; tk_* = district centres), the chance from the site's hourly probability grid (optional).
Usage: python3 tools/tashkent48.py points.json OUTDIR"""
import json, math, pathlib, subprocess, sys, datetime as dt
import numpy as np
from PIL import Image, ImageDraw, ImageFont
sys_path_fix = __import__('sys').path.insert(0, str(__import__('pathlib').Path(__file__).resolve().parent))
from stamp import stamp, foot
import hd

ROOT = pathlib.Path(__file__).resolve().parents[1]
F = hd.font
W, H = 1280, 720
BG, FG, MUT, LINE = (14, 22, 36), (240, 245, 252), (146, 163, 188), (40, 56, 80)
SNOW, WET, RAIN, WARM, COLD = (150, 205, 255), (120, 170, 235), (95, 140, 215), (255, 150, 90), (120, 200, 255)
DISC = 'Неофициальный прогноз ECMWF: это не Узгидромет и не государственный канал. Официальную погоду смотрите в Узгидромете.'
DN = ['понедельник', 'вторник', 'среда', 'четверг', 'пятница', 'суббота', 'воскресенье']


def ratio(t):  # mm of snow per mm of water: wet snow is heavy, dry snow is fluffy
    return 6 if t > 0 else 8 if t > -1 else 10 if t > -3 else 12 if t > -8 else 15


def kind(t, rain_share=0):
    if rain_share > .4: return 'дождь со снегом'
    return 'мокрый, тяжёлый' if t >= -0.5 else 'влажный, липкий' if t > -4 else 'сухой, рыхлый'


def power(cm):
    return 'нет' if cm < .05 else 'слабый' if cm < .25 else 'умеренный' if cm < .5 else 'сильный' if cm < 1 else 'очень сильный'


def series(pt, i0, n=48):
    T = np.array([pt['temperature_2m'][i] for i in range(i0, i0 + n)], float)
    P = np.array([pt['precipitation'][i] for i in range(i0, i0 + n)], float)
    S = np.array([pt['snowfall'][i] for i in range(i0, i0 + n)], float)
    sw = np.clip(S / 0.7, 0, None)           # water in the snow, mm
    sw = np.minimum(sw, P)
    cm = np.array([sw[k] * ratio(T[k]) / 10 for k in range(n)])
    rain = np.clip(P - sw, 0, None)
    return T, P, sw, cm, rain


def sg(v): return f'{round(v):+d}'.replace('+0','0').replace('-0','0')


def hh(t): return f'{t.hour:02d}:00'


def main():
    d = json.load(open(sys.argv[1]))
    tkf = pathlib.Path(sys.argv[1]).with_name('points_tk.json')
    if tkf.exists(): d['points'].update(json.load(open(tkf))['points'])
    out = pathlib.Path(sys.argv[2]); out.mkdir(parents=True, exist_ok=True)
    pts = d['points']; city = pts['tashkent']; times = [dt.datetime.fromisoformat(x) for x in city['time']]
    now = dt.datetime.now(dt.UTC).replace(tzinfo=None) + dt.timedelta(hours=5); i0 = max(0, next(i for i, t in enumerate(times) if t >= now.replace(minute=0, second=0, microsecond=0)))
    n = min(48, len(times) - i0); tl = times[i0:i0 + n]
    T, P, sw, cm, rain = series(city, i0, n)
    chance = None
    try:
        import requests
        SITE = 'https://otabekvafoev92-del.github.io/ob-havo-ecmwf'
        J = requests.get(SITE + '/prob/hr/UZ_live.json', timeout=40).json(); b = requests.get(SITE + '/prob/hr/UZ_live.bin', timeout=90).content
        nx, ny, NH = J['nx'], J['ny'], J['hours']; a = np.frombuffer(b, np.uint8)[:NH * 4 * ny * nx].reshape(NH, 4, ny, nx).astype(float)
        sc = J.get('scale', [[2.5, 0], [2, 60], [250, 0], [5, 0]]); lo, la = J['lon'], J['lat']
        x = int(round((69.28 - lo[0]) / (lo[1] - lo[0]) * (nx - 1))); y = int(round((la[0] - 41.31) / (la[0] - la[1]) * (ny - 1)))
        t0 = dt.datetime.fromisoformat(J['start']); chance = []
        for t in tl:
            h = int(round((t - t0).total_seconds() / 3600)); v = a[min(max(h, 0), NH - 1), 0, y, x]; chance.append(None if v == 255 else v / sc[0][0])
        chance = [c if c is not None else 0 for c in chance]
    except Exception as e:
        print('no chance grid:', e, flush=True)
    if chance is None: chance = [min(100, 100 * p / 0.3) if p > 0.02 else 0 for p in P]  # fallback: from the amount only
    chance = np.array(chance, float)
    tot = cm.sum(); snowy = cm >= 0.05
    k_pk = int(np.argmax(cm)); pk = cm[k_pk]
    heavy = [k for k in range(n) if cm[k] >= 0.5]
    first = next((k for k in range(n) if snowy[k]), None); last = max((k for k in range(n) if snowy[k]), default=None)
    tw = (T * sw).sum() / sw.sum() if sw.sum() > 0.01 else float(T.mean())
    rs = rain.sum() / max(P.sum(), 1e-6)
    after = float(T[last + 1:last + 7].mean()) if last is not None and last + 1 < n else None
    # districts
    dist = []
    for k, p in pts.items():
        if not k.startswith('tk_'): continue
        t_, P_, sw_, cm_, r_ = series(p, i0, n); dist.append(dict(id=k, T=t_, cm=cm_, tot=float(cm_.sum()), tmin=float(t_.min()), tmax=float(t_.max()), pk=int(np.argmax(cm_)), pkv=float(cm_.max())))
    geo = {a['c'][1]: a for a in []}
    G = json.load(open(ROOT / 'prob' / 'geo_admin.json'))['UZ']['adm2']
    box = [a for a in G if 41.15 < a['c'][1] < 41.45 and 69.05 < a['c'][0] < 69.45]
    import re
    byid = {'tk_' + re.sub(r'\W+', '', a['name']['en']).lower(): a for a in box}
    summ = dict(total_cm=round(float(tot), 1), peak_cm_h=round(float(pk), 2), peak_at=tl[k_pk].isoformat(), heavy_hours=[tl[k].isoformat() for k in heavy], first=tl[first].isoformat() if first is not None else None,
                last=tl[last].isoformat() if last is not None else None, snow_type=kind(tw, rs), temp_after=after, tmin=float(T.min()), tmax=float(T.max()), chance_max=float(chance.max()))
    json.dump(summ, open(out / 'tk48.json', 'w'), ensure_ascii=False, indent=1)
    print(json.dumps(summ, ensure_ascii=False), flush=True)

    # ------------------------------------------------ frames
    fr = []
    def new(title, sub=None):
        im = hd.canvas(W, H, BG); g = hd.SG(im)
        g.text((48, 32), title, font=F('Bold', 40), fill=FG)
        if sub: g.text((48, 84), sub, font=F('Regular', 22), fill=MUT)
        foot(im, DISC, x=int(48 * hd.K), size=int(13 * hd.K), maxw=int(690 * hd.K), bottom=int(22 * hd.K))
        stamp(im, margin=int(24 * hd.K), size=int(20 * hd.K))
        return im, g
    def chip(g, x, y, w, h, big, small, col):
        g.rounded_rectangle((x, y, x + w, y + h), 18, fill=(24, 36, 56), outline=LINE)
        g.text((x + 22, y + 16), small, font=F('Medium', 20), fill=MUT)
        g.text((x + 22, y + 52), big, font=F('Bold', 40), fill=col)
    span = f'{DN[tl[0].weekday()]} {tl[0]:%d.%m} {hh(tl[0])} – {DN[tl[-1].weekday()]} {tl[-1]:%d.%m} {hh(tl[-1])}'
    # scene 1: the answer
    def s1():
        im, g = new('Ташкент: снег на 48 часов', span)
        if first is None:
            chip(g, 48, 150, 560, 130, 'Снега не будет', 'Снегопад', COLD)
        else:
            chip(g, 48, 150, 560, 130, f'{tot:.1f} см', 'Сколько выпадет за 48 часов (весь город)', SNOW)
            chip(g, 672, 150, 560, 130, f'{power(pk)}', f'Сила: пик до {pk:.1f} см/ч в {hh(tl[k_pk])}', SNOW)
            chip(g, 48, 310, 560, 130, kind(tw, rs), 'Какой снег (по температуре при снегопаде)', WET)
            chip(g, 672, 310, 560, 130, f'{first and hh(tl[first])}–{hh(tl[last]) if last is not None else ""}', f'Когда идёт: с {DN[tl[first].weekday()]} {tl[first]:%d.%m} по {DN[tl[last].weekday()]} {tl[last]:%d.%m}', FG)
            chip(g, 48, 470, 560, 130, f'{sg(after)} °C' if after is not None else '—', 'Температура в первые 6 часов после снега', COLD if (after or 0) <= 0 else WARM)
            chip(g, 672, 470, 560, 130, f'{chance.max():.0f} %', 'Вероятность снега в самый вероятный час', FG)
        return im
    fr += [s1()] * 100
    # scene 2: hour by hour
    x0, x1, y0, y1 = 80, W - 50, 190, 520
    def s2(c):
        im, g = new('По часам: температура, снег и вероятность', span)
        ymax = max(1.0, math.ceil(cm.max() * 2) / 2 + .5); tmin, tmax = math.floor(min(T.min(), -1)) - 1, math.ceil(max(T.max(), 1)) + 1
        X = lambda k: x0 + (x1 - x0) * (k + .5) / n; ty = lambda v: y0 + (y1 - y0) * 0.55 * (1 - (v - tmin) / (tmax - tmin))
        base = y1
        for k in range(0, n, 3):
            g.line((X(k), y0, X(k), y1), fill=LINE); g.text((X(k) - 16, y1 + 6), f'{tl[k].hour:02d}', font=F('Regular', 15), fill=MUT)
        for k in range(n):
            if tl[k].hour == 0: g.text((min(X(k) - 30, W - 215), y1 + 28), f'{DN[tl[k].weekday()]} {tl[k]:%d.%m}', font=F('SemiBold', 18), fill=FG)
        for v in [q for q in range(int(tmin) + 1, int(tmax), 1 if tmax - tmin <= 8 else 2) if q != 0]: g.text((x0 - 40, ty(v) - 10), f'{v}°', font=F('Regular', 14), fill=MUT)
        yz = ty(0); g.line((x0, yz, x1, yz), fill=(90, 120, 170), width=1); g.text((x0 - 40, yz - 10), '0°', font=F('Regular', 16), fill=MUT)
        bw = (x1 - x0) / n * .72
        for k in range(min(n, c + 1)):
            h_ = (y1 - (y0 + (y1 - y0) * .62)) * cm[k] / ymax * 1.0
            col = SNOW if cm[k] < .5 else (255, 255, 255)
            if rain[k] > .05 and cm[k] < .05: col = RAIN; h_ = (y1 - (y0 + (y1 - y0) * .62)) * min(rain[k], ymax) / ymax
            if h_ > 1: g.rectangle((X(k) - bw / 2, y1 - h_, X(k) + bw / 2, y1), fill=col)
            if cm[k] >= .5: g.rectangle((X(k) - bw / 2 - 2, y0, X(k) + bw / 2 + 2, y1), outline=(255, 255, 255))
        pts_ = [(X(k), ty(T[k])) for k in range(min(n, c + 1))]
        if len(pts_) > 1: g.line(pts_, fill=WARM, width=4, joint='curve')
        # chance strip
        for k in range(min(n, c + 1)):
            a = int(chance[k] * 2.2); g.rectangle((X(k) - bw / 2, y1 + 56, X(k) + bw / 2, y1 + 78), fill=(20 + a // 3, 40 + a // 2, 70 + a))
            if tl[k].hour % 6 == 0: g.text((X(k) - 14, y1 + 80), f'{chance[k]:.0f}%', font=F('Regular', 13), fill=MUT)
        g.text((x0 - 70, y1 + 56), 'шанс', font=F('Regular', 14), fill=MUT)
        lx = x0
        for lab, col_, kind_ in (('температура, °C', WARM, 'line'), ('снег, см за час', SNOW, 'box'), ('дождь, мм', RAIN, 'box'), ('рамка — сильный снегопад', (255, 255, 255), 'frame')):
            if kind_ == 'line': g.line((lx, y0 - 15, lx + 22, y0 - 15), fill=col_, width=4)
            elif kind_ == 'box': g.rectangle((lx, y0 - 22, lx + 14, y0 - 8), fill=col_)
            else: g.rectangle((lx, y0 - 22, lx + 14, y0 - 8), outline=col_)
            g.text((lx + 28, y0 - 26), lab, font=F('Regular', 16), fill=MUT); lx += 28 + g.textlength(lab, font=F('Regular', 16)) + 28
        k = min(c, n - 1)
        g.rounded_rectangle((x0, 118, 860, 148), 10, fill=(24, 36, 56))
        txt = f'{DN[tl[k].weekday()]} {hh(tl[k])}:  {sg(T[k])} °C · {power(cm[k]) if cm[k] >= .05 else "без снега"}' + (f' · {cm[k]:.1f} см/ч' if cm[k] >= .05 else '') + f' · шанс {chance[k]:.0f}%'
        g.text((x0 + 12, 120), txt, font=F('SemiBold', 20), fill=FG)
        return im
    for c in range(0, n, 1):
        fr += [s2(c)] * 5
    fr += [s2(n - 1)] * 40
    # scene 3: districts
    def s3():
        im, g = new('По районам Ташкента', 'Снег за 48 часов (см), температура мин / макс, справа — час самого сильного снега')
        a0, a1, b0, b1 = 69.05, 69.45, 41.15, 41.45; k_ = math.cos(math.radians(41.3)); sx = min(560 / ((a1 - a0) * k_), 470 / (b1 - b0))
        PX = lambda lo: 48 + (lo - a0) * k_ * sx; PY = lambda la: 140 + (b1 - la) * sx
        mx = max([x['tot'] for x in dist] + [.1]); cols = lambda v: tuple(int(a_ + (b_ - a_) * min(1, v / mx)) for a_, b_ in zip((38, 52, 78), (190, 225, 255)))
        order = sorted(dist, key=lambda x: -x['tot'])
        for i, x in enumerate(order):
            a = byid.get(x['id'])
            if a is None: continue
            for ring in a['r']:
                pl = [(PX(min(max(p[0], 69.05), 69.45)), PY(min(max(p[1], 41.15), 41.45))) for p in ring]
                if len(pl) > 2: g.polygon(pl, fill=cols(x['tot']), outline=(10, 16, 28))
            g.text((PX(a['c'][0]) - 8, PY(a['c'][1]) - 12), str(i + 1), font=F('Bold', 22), fill=(10, 16, 28) if x['tot'] > mx * .5 else FG)
        yy = 128
        for i, x in enumerate(order):
            a = byid.get(x['id']); nm = a['name']['ru'].replace(' р-н', '') if a else x['id']
            g.text((660, yy), f'{i + 1}', font=F('Bold', 20), fill=MUT); g.text((696, yy), nm, font=F('SemiBold', 20), fill=FG)
            g.text((930, yy), f'{x["tot"]:.1f} см', font=F('Bold', 20), fill=SNOW); g.text((1050, yy), f'{sg(x["tmin"])} / {sg(x["tmax"])} °', font=F('Medium', 20), fill=WARM)
            if x['pkv'] >= .05: g.text((1170, yy), hh(tl[x['pk']])[:2] + ' ч', font=F('Regular', 18), fill=MUT)
            yy += 38
        return im
    fr += [s3()] * 140
    # scene 4: advice
    def s4():
        im, g = new('Что делать магазинам', 'Вывод по прогнозу')
        L = []
        if first is None: L = ['Снегопада не ожидается: обычный режим работы.']
        else:
            L.append(f'Уборка у входа: до {hh(tl[first])} ({DN[tl[first].weekday()]} {tl[first]:%d.%m}) подготовить лопаты, реагент, коврики.')
            L.append(f'Самый сильный снег: {DN[tl[k_pk].weekday()]} {hh(tl[k_pk])}, до {pk:.1f} см/ч ({power(pk)}). Чистить сразу после пика.')
            if kind(tw, rs).startswith('мокр') or kind(tw, rs).startswith('дожд'): L.append('Снег мокрый и тяжёлый: быстро тает и подмерзает. Ночью на крыльце гололёд.')
            elif kind(tw, rs).startswith('влаж'): L.append('Снег влажный и липкий: утаптывается, на крыльце легко становится скользко.')
            else: L.append('Снег сухой и рыхлый: сметается, но ветром наметает у входов.')
            if after is not None and after <= 0: L.append(f'После снега около {sg(after)} °C: снег не растает, возможен гололёд. Посыпать реагентом с вечера.')
            elif after is not None: L.append(f'После снега около {sg(after)} °C: растает, будут лужи и каша на дорогах.')
            L.append('Акции: зимняя обувь, перчатки, горячие напитки, лопаты и реагент, доставка в снегопад.')
        y = 150
        for l in L:
            g.rounded_rectangle((48, y, W - 48, y + 82), 16, fill=(24, 36, 56)); g.text((72, y + 24), l, font=F('Medium', 24), fill=FG); y += 100
        return im
    fr += [s4()] * 140
    import tempfile
    tmp = pathlib.Path(tempfile.mkdtemp())
    for i, im in enumerate(fr): im.save(tmp / f'f{i:05d}.jpg', quality=96, subsampling=0)
    subprocess.run(['ffmpeg', '-y', '-loglevel', 'error', '-framerate', '20', '-i', str(tmp / 'f%05d.jpg'), '-f', 'lavfi', '-i', 'anullsrc=r=44100:cl=stereo', '-c:v', 'libx264', '-preset', 'slow', '-profile:v', 'high', '-pix_fmt', 'yuv420p', '-crf', '17', '-c:a', 'aac', '-b:a', '48k', '-shortest', '-movflags', '+faststart', str(out / 'tk48.mp4')], check=True)
    fr[0].save(out / 'tk48_1.png'); fr[100 + 5 * 20].save(out / 'tk48_2.png'); fr[100 + 5 * n + 40 + 5].save(out / 'tk48_3.png'); fr[-1].save(out / 'tk48_4.png')


main()
