"""The world's mountains: a 7-day video (uz / ru / en) — a world map with the 48 summits (violet = snow expected, blue = rain, grey = dry), then region by region
(Alps, Europe and the Caucasus, Central Asia, the Himalaya, East Asia, Africa, North and South America, Oceania) the name, the country and the height of each
summit and its forecast: temperature at the summit, the fresh snow, a day strip. At the end: where it snows most.
Data: our ECMWF IFS HRES point forecasts at the summits (points_mtn.json, temperature corrected to the summit's height), borders: prob/geo_world.json + geo_prob.json.
Usage: python3 tools/world_mtn.py points_mtn.json OUTDIR [ru,uz,en]  →  OUTDIR/wm_<lang>.mp4, wm_<lang>.png, wm.json"""
import json, math, pathlib, subprocess, sys, tempfile, datetime as dt
import numpy as np
from PIL import Image, ImageDraw, ImageFont
sys_path_fix = __import__('sys').path.insert(0, str(__import__('pathlib').Path(__file__).resolve().parent))
from stamp import stamp, foot
import hd

ROOT = pathlib.Path(__file__).resolve().parents[1]
F = hd.font
W, H = 1280, 720
BG, SEA, LAND, FG, MUT, LINE = (12, 20, 33), (16, 28, 46), (30, 44, 66), (240, 245, 252), (146, 163, 188), (48, 64, 90)
SNOW, RAIN, DRY = (190, 150, 255), (90, 160, 235), (88, 102, 124)
DN = {'ru': ['понедельник', 'вторник', 'среда', 'четверг', 'пятница', 'суббота', 'воскресенье'], 'uz': ['dushanba', 'seshanba', 'chorshanba', 'payshanba', 'juma', 'shanba', 'yakshanba'], 'en': ['Monday', 'Tuesday', 'Wednesday', 'Thursday', 'Friday', 'Saturday', 'Sunday']}
TX = {
    'ru': dict(title='Горы мира: погода на 7 дней', sub='Температура на вершине и свежий снег. Прогноз ECMWF, с поправкой на высоту', legend=('снег', 'дождь', 'сухо'), cm='см', mm='мм', dry='сухо', rain='дождь', top='Где больше всего снега за 7 дней', none='Свежего снега нигде не ожидается',
               sum_='вершина', t='температура на вершине', days='7 дней: ', disc='Неофициальный прогноз ECMWF: это не Узгидромет и не государственный канал. Официальную погоду смотрите в Узгидромете.', cold='Холоднее всего'),
    'uz': dict(title='Dunyo tog‘lari: 7 kunlik ob-havo', sub='Cho‘qqidagi harorat va yangi qor. ECMWF prognozi, balandlikka tuzatma bilan', legend=('qor', 'yomg‘ir', 'quruq'), cm='sm', mm='mm', dry='quruq', rain='yomg‘ir', top='7 kunda eng ko‘p qor yog‘adigan joylar', none='Hech qayerda yangi qor kutilmaydi',
               sum_='cho‘qqi', t='cho‘qqidagi harorat', days='7 kun: ', disc='Norasmiy ECMWF prognozi: bu O‘zgidromet ham, davlat kanali ham emas. Rasmiy ob-havo uchun O‘zgidrometga murojaat qiling.', cold='Eng sovuq'),
    'en': dict(title='Mountains of the world: 7-day weather', sub='Summit temperature and fresh snow. ECMWF forecast, corrected for height', legend=('snow', 'rain', 'dry'), cm='cm', mm='mm', dry='dry', rain='rain', top='Where it snows most in 7 days', none='No fresh snow expected anywhere',
               sum_='summit', t='summit temperature', days='7 days: ', disc='Unofficial ECMWF forecast: not Uzhydromet and not a state channel. For the official weather, see Uzhydromet.', cold='Coldest'),
}
SCENES = [  # id, titles (ru, uz, en), mountains
    ('alps', ('Альпы и юг Европы', 'Alp tog‘lari va Yevropa janubi', 'The Alps and southern Europe'), ['montblanc', 'matterhorn', 'zugspitze', 'marmolada', 'etna', 'mulhacen', 'olympus']),
    ('eu', ('Север Европы, Турция и Кавказ', 'Yevropa shimoli, Turkiya va Kavkaz', 'Northern Europe, Turkey and the Caucasus'), ['musala', 'galdhopiggen', 'bennevis', 'uludag', 'ararat', 'elbrus', 'kazbek', 'gudauri']),
    ('ca', ('Центральная Азия и Алтай', 'Markaziy Osiyo va Oltoy', 'Central Asia and the Altai'), ['chimgan', 'shymbulak', 'khantengri', 'lenin', 'somoni', 'chimtarga', 'belukha']),
    ('him', ('Гималаи, Каракорум и Иран', 'Himolay, Qorakoram va Eron', 'The Himalaya, the Karakoram and Iran'), ['everest', 'k2', 'kangchenjunga', 'annapurna', 'nangaparbat', 'damavand']),
    ('ea', ('Восточная Азия', 'Sharqiy Osiyo', 'East Asia'), ['fuji', 'niseko', 'yushan', 'kinabalu']),
    ('af', ('Африка', 'Afrika', 'Africa'), ['kilimanjaro', 'kenya', 'toubkal']),
    ('nam', ('Северная Америка', 'Shimoliy Amerika', 'North America'), ['denali', 'louise', 'rainier', 'whitney', 'washington']),
    ('sam', ('Южная Америка', 'Janubiy Amerika', 'South America'), ['aconcagua', 'fitzroy', 'huascaran', 'illimani', 'chimborazo']),
    ('oc', ('Океания и Антарктида', 'Okeaniya va Antarktida', 'Oceania and Antarctica'), ['cook', 'kosciuszko', 'vinson']),
]


def ratio(t): return 6 if t > 0 else 8 if t > -1 else 10 if t > -3 else 12 if t > -8 else 15


def fit(g, t, font, w):
    if g.textlength(t, font=font) <= w: return t
    while len(t) > 3 and g.textlength(t + '…', font=font) > w: t = t[:-1]
    return t.rstrip() + '…'


def sg(v): return f'{round(v):+d}'.replace('+0', '0').replace('-0', '0')


def load_borders():
    rings = []
    for f in ('geo_world.json', 'geo_prob.json'):
        try:
            for c in json.load(open(ROOT / 'prob' / f))['countries'].values():
                for r in c['rings']: rings.append(np.array(r))
        except Exception as e: print('borders', f, e)
    return rings


UZ_SCENES = [('tk', ('Горы Ташкентской области', 'Toshkent viloyati tog‘lari', 'Mountains of the Tashkent region'), ['chimgan', 'amirsoy', 'beldersay', 'charvak', 'kamchik', 'beshtor']),
             ('south', ('Джизак, Самарканд и Сурхандарья', 'Jizzax, Samarqand va Surxondaryo', 'Jizzakh, Samarkand and Surkhandarya'), ['zomin', 'urgut', 'hazrati', 'alpomish', 'boysun'])]
UZ_TITLE = {'ru': 'Горы Узбекистана: погода на 7 дней', 'uz': 'O‘zbekiston tog‘lari: 7 kunlik ob-havo', 'en': 'Mountains of Uzbekistan: 7-day weather'}
WBOX = (-170, 180, -88, 80); PFX = 'wm'; RANGE = ['']


def main():
    global SCENES, WBOX, PFX
    UZ = len(sys.argv) > 4 and sys.argv[4] == 'uz'  # the mountains of Uzbekistan instead of the world's
    if UZ:
        SCENES = UZ_SCENES; WBOX = (55.5, 74.0, 36.5, 46.0); PFX = 'um'
        for l in TX: TX[l]['title'] = UZ_TITLE[l]
    d = json.load(open(sys.argv[1])); out = pathlib.Path(sys.argv[2]); out.mkdir(parents=True, exist_ok=True)
    langs = (sys.argv[3] if len(sys.argv) > 3 else 'ru,uz,en').split(',')
    cat = {m['id']: m for m in json.load(open(ROOT / 'prob' / ('uz_mountains.json' if UZ else 'world_mountains.json')))}
    P = d['points']; now = dt.datetime.now(dt.UTC).replace(tzinfo=None) + dt.timedelta(hours=5)
    data = {}
    for mid, m in cat.items():
        pt = P.get(('mt_uz_' if UZ else 'mt_') + mid)
        if not pt: print('no data', mid); continue
        times = [dt.datetime.fromisoformat(x) for x in pt['time']]
        i0 = next((i for i, t in enumerate(times) if t >= now.replace(minute=0, second=0, microsecond=0)), 0)
        T = np.array([np.nan if v is None else v for v in pt['temperature_2m']], float); Pp = np.array([np.nan if v is None else v for v in pt['precipitation']], float); S = np.array([np.nan if v is None else v for v in pt['snowfall']], float)
        days = []
        for k in range(7):
            day = (times[0] + dt.timedelta(days=k)).date(); idx = [i for i, t in enumerate(times) if t.date() == day and i >= i0]
            if not idx: days.append(None); continue
            t_ = T[idx]; p_ = np.nan_to_num(Pp[idx]); s_ = np.minimum(np.nan_to_num(S[idx]) / 0.7, p_)
            cm = float(sum(s_[j] * ratio(t_[j]) / 10 for j in range(len(idx)) if np.isfinite(t_[j]))); rain = float(np.clip(p_ - s_, 0, None).sum())
            days.append(dict(date=str(day), tmin=float(np.nanmin(t_)), tmax=float(np.nanmax(t_)), cm=cm, rain=rain))
        ok = [x for x in days if x]
        data[mid] = dict(days=days, cm=sum(x['cm'] for x in ok), rain=sum(x['rain'] for x in ok), tmin=min(x['tmin'] for x in ok), tmax=max(x['tmax'] for x in ok), wd=[dt.date.fromisoformat(x['date']).weekday() if x else None for x in days])
    json.dump({k: {**{a: b for a, b in v.items() if a != 'days'}, 'days': v['days']} for k, v in data.items()}, open(out / f'{PFX}.json', 'w'), ensure_ascii=False)
    print({k: (round(v['cm'], 1), round(v['rain'], 1), round(v['tmin']), round(v['tmax'])) for k, v in list(data.items())[:60]}, flush=True)
    ds = sorted({x['date'] for v in data.values() for x in v['days'] if x}); RANGE[0] = f'{ds[0][8:10]}.{ds[0][5:7]} – {ds[-1][8:10]}.{ds[-1][5:7]}.{ds[-1][:4]}' if ds else ''
    borders = load_borders()

    def col(v): return SNOW if v['cm'] >= 1 else RAIN if v['rain'] >= 1 else DRY

    def mapview(g, box, rect, show, lang, labels=True, small=False):
        """box = (lon0, lon1, lat0, lat1) → the pixel rect; draws land, markers (the first `show` of them) and labels."""
        x0, y0, x1, y1 = rect; lo0, lo1, la0, la1 = box; k = math.cos(math.radians((la0 + la1) / 2))
        sx = min((x1 - x0) / ((lo1 - lo0) * k), (y1 - y0) / (la1 - la0)); ox = x0 + ((x1 - x0) - (lo1 - lo0) * k * sx) / 2; oy = y0 + ((y1 - y0) - (la1 - la0) * sx) / 2
        X = lambda lo: ox + (lo - lo0) * k * sx; Y = lambda la: oy + (la1 - la) * sx
        wm, hm = (lo1 - lo0) * k * sx, (la1 - la0) * sx; sub = Image.new('RGB', (int(wm * hd.K) + 1, int(hm * hd.K) + 1), SEA); gs = ImageDraw.Draw(sub)  # drawn on its own picture: nothing leaks over the edge
        for r in borders:
            if r[:, 0].max() < lo0 - 2 or r[:, 0].min() > lo1 + 2 or r[:, 1].max() < la0 - 2 or r[:, 1].min() > la1 + 2: continue
            pl = [((a - lo0) * k * sx * hd.K, (la1 - b) * sx * hd.K) for a, b in r]
            if len(pl) > 2: gs.polygon(pl, fill=LAND, outline=(58, 76, 106))
        g._image.paste(sub, (int(ox * hd.K), int(oy * hd.K)))
        return X, Y, (ox, oy, ox + (lo1 - lo0) * k * sx, oy + (la1 - la0) * sx)

    def frame_base(lang, title, sub=None):
        im = hd.canvas(W, H, BG); g = hd.SG(im)
        g.text((40, 26), title, font=F('Bold', 38), fill=FG)
        if sub: g.text((40, 76), sub, font=F('Regular', 20), fill=MUT)
        foot(im, TX[lang]['disc'], size=int(13 * hd.K), x=int(40 * hd.K), maxw=int(690 * hd.K), bottom=int(22 * hd.K))
        stamp(im, margin=int(24 * hd.K), size=int(20 * hd.K))
        return im, g

    def legend(g, lang, x=40, y=108):
        for i, (nm, c) in enumerate(zip(TX[lang]['legend'], (SNOW, RAIN, DRY))):
            g.ellipse((x + i * 130, y + 3, x + i * 130 + 14, y + 17), fill=c); g.text((x + i * 130 + 22, y), nm, font=F('Medium', 17), fill=MUT)

    def label(lang, m): return m[lang]

    def scene_world(lang, n):
        im, g = frame_base(lang, TX[lang]['title'], TX[lang]['sub'] + '  ·  ' + RANGE[0]); legend(g, lang)
        X, Y, rc = mapview(g, WBOX, (40, 140, W - 40, H - 50), 0, lang)
        ids = [i for i in data]
        for j, mid in enumerate(ids[:n]):
            m = cat[mid]; v = data[mid]; c = col(v); r = 6 + min(8, v['cm'] / 4)
            g.ellipse((X(m['lon']) - r, Y(m['lat']) - r, X(m['lon']) + r, Y(m['lat']) + r), fill=c, outline=(10, 16, 28))
        top = sorted(ids, key=lambda i: -data[i]['cm'])[:12]; placed = []
        for mid in top:
            if ids.index(mid) >= n or data[mid]['cm'] < 1 or len(placed) >= 5: continue
            m = cat[mid]; px, py = X(m['lon']), Y(m['lat']); t = f'{label(lang, m)} · {data[mid]["cm"]:.0f} {TX[lang]["cm"]}'; w_ = g.textlength(t, font=F('SemiBold', 15))
            bx = (min(px + 10, W - 50 - w_), py - 28, min(px + 10, W - 50 - w_) + 8 + w_, py - 6)
            if any(not (bx[2] < q[0] or bx[0] > q[2] or bx[3] < q[1] or bx[1] > q[3]) for q in placed): continue
            placed.append(bx); g.rounded_rectangle(bx, 6, fill=(20, 30, 48)); g.text((bx[0] + 4, bx[1] + 2), t, font=F('SemiBold', 15), fill=FG)
        return im

    def scene_region(lang, si, n):
        sid, ttl, ids = SCENES[si]; ids = [i for i in ids if i in data]
        im, g = frame_base(lang, ttl[['ru', 'uz', 'en'].index(lang)], TX[lang]['sub'] + '  ·  ' + RANGE[0]); legend(g, lang)
        mapids = [i for i in ids if cat[i]['lat'] > -70] or ids; la = [cat[i]['lat'] for i in mapids]; lo = [cat[i]['lon'] for i in mapids]; pad_lo = max(6, (max(lo) - min(lo)) * .25); pad_la = max(4, (max(la) - min(la)) * .3)
        box = (min(lo) - pad_lo, max(lo) + pad_lo, max(min(la) - pad_la, -85), min(max(la) + pad_la, 85))
        X, Y, rc = mapview(g, box, (40, 140, 400, H - 50), 0, lang)
        # markers are the same size; those that fall on top of each other are pushed apart (a thin line leads back to the real spot)
        real = {mid: (X(cat[mid]['lon']), Y(cat[mid]['lat'])) for mid in mapids}; pos = dict(real); R_ = 13
        for _ in range(80):
            for a_ in mapids:
                for b_ in mapids:
                    if a_ >= b_: continue
                    dx, dy = pos[b_][0] - pos[a_][0], pos[b_][1] - pos[a_][1]; dd = math.hypot(dx, dy) or .01
                    if dd < 2 * R_ + 2:
                        f_ = (2 * R_ + 2 - dd) / 2 / dd; pos[a_] = (pos[a_][0] - dx * f_, pos[a_][1] - dy * f_); pos[b_] = (pos[b_][0] + dx * f_, pos[b_][1] + dy * f_)
        for j, mid in enumerate(ids):
            if j >= n or mid not in mapids: continue
            v = data[mid]; c = col(v); px, py = pos[mid]; rx, ry = real[mid]
            if math.hypot(px - rx, py - ry) > 3: g.line((rx, ry, px, py), fill=(200, 210, 230), width=1); g.ellipse((rx - 2, ry - 2, rx + 2, ry + 2), fill=(200, 210, 230))
            g.ellipse((px - R_, py - R_, px + R_, py + R_), fill=c, outline=(10, 16, 28)); g.text((px - 5 * len(str(j + 1)), py - 9), str(j + 1), font=F('Bold', 15), fill=(10, 16, 28))
        x0, y = 420, 140
        pass
        rowh = min(70, (H - 190) // max(len(ids), 1))
        for j, mid in enumerate(ids):
            if j >= n: break
            m = cat[mid]; v = data[mid]; c = col(v)
            g.rounded_rectangle((x0, y, W - 40, y + rowh - 6), 12, fill=(22, 34, 54))
            g.ellipse((x0 + 12, y + 10, x0 + 34, y + 32), fill=c); g.text((x0 + 17, y + 11), str(j + 1), font=F('Bold', 15), fill=(10, 16, 28))
            g.text((x0 + 46, y + 6), fit(g, label(lang, m), F('SemiBold', 19), 225), font=F('SemiBold', 19), fill=FG)
            g.text((x0 + 46, y + 32), fit(g, f'{m["c" + lang]} · {m["elev"]} m', F('Regular', 14), 225), font=F('Regular', 14), fill=MUT)
            snow = f'{v["cm"]:.0f} {TX[lang]["cm"]}' if v['cm'] >= 1 else (f'{v["rain"]:.0f} {TX[lang]["mm"]}' if v['rain'] >= 1 else TX[lang]['dry'])
            g.text((x0 + 285, y + 6), snow, font=F('Bold', 18), fill=c if c != DRY else MUT)
            g.text((x0 + 285, y + 32), f'{sg(v["tmin"])} … {sg(v["tmax"])} °C', font=F('Medium', 15), fill=(255, 170, 110))
            for k_, dd in enumerate(v['days']):
                if not dd: continue
                cc = SNOW if dd['cm'] >= 1 else RAIN if dd['rain'] >= 1 else DRY
                g.rectangle((x0 + 410 + k_ * 58, y + 8, x0 + 410 + k_ * 58 + 54, y + 8 + 24), fill=cc)
                g.text((x0 + 410 + k_ * 58 + 1, y + 33), DN[lang][v['wd'][k_]], font=F('Regular', 10), fill=MUT); g.text((x0 + 410 + k_ * 58 + 1, y + 45), f'{dd["date"][8:10]}.{dd["date"][5:7]}', font=F('Medium', 10), fill=FG)
                if dd['cm'] >= 1: g.text((x0 + 410 + k_ * 58 + 5, y + 10), f'{dd["cm"]:.0f}', font=F('Bold', 15), fill=(30, 20, 50))
            y += rowh
        return im

    def scene_top(lang):
        im, g = frame_base(lang, TX[lang]['top'])
        ids = sorted(data, key=lambda i: -data[i]['cm'])[:8]; mx = max([data[i]['cm'] for i in ids] + [1])
        y = 110
        for mid in ids:
            m = cat[mid]; v = data[mid]
            g.text((40, y), label(lang, m), font=F('SemiBold', 22), fill=FG); g.text((40, y + 28), f'{m["c" + lang]} · {m["elev"]} m', font=F('Regular', 14), fill=MUT)
            w_ = 700 * v['cm'] / mx
            if w_ > 2: g.rounded_rectangle((400, y + 4, 400 + w_, y + 40), 8, fill=SNOW)
            g.text((408 + w_, y + 8), (f'{v["cm"]:.0f} {TX[lang]["cm"]}' if v['cm'] >= 1 else TX[lang]['dry']) + f'   {sg(v["tmin"])} … {sg(v["tmax"])} °C', font=F('Bold', 20), fill=FG if v['cm'] >= 1 else MUT)
            y += 62
        return im

    for lang in langs:
        fr = []
        n = len(data)
        for j in range(0, n + 1, 3): fr += [scene_world(lang, j)] * 4
        fr += [scene_world(lang, n)] * 50
        for si in range(len(SCENES)):
            cnt = len([i for i in SCENES[si][2] if i in data])
            for j in range(1, cnt + 1): fr += [scene_region(lang, si, j)] * 8
            fr += [scene_region(lang, si, cnt)] * 60
        fr += [scene_top(lang)] * 120
        tmp = pathlib.Path(tempfile.mkdtemp())
        for i, im in enumerate(fr): im.save(tmp / f'f{i:05d}.jpg', quality=96, subsampling=0)
        subprocess.run(['ffmpeg', '-y', '-loglevel', 'error', '-framerate', '20', '-i', str(tmp / 'f%05d.jpg'), '-f', 'lavfi', '-i', 'anullsrc=r=44100:cl=stereo', '-c:v', 'libx264', '-preset', 'slow', '-profile:v', 'high', '-pix_fmt', 'yuv420p', '-crf', '17', '-c:a', 'aac', '-b:a', '48k', '-shortest', '-movflags', '+faststart', str(out / f'{PFX}_{lang}.mp4')], check=True)
        fr[min(len(fr) - 1, int(n / 3) * 4 + 50)].save(out / f'{PFX}_{lang}.png'); print(lang, len(fr) / 20, 's', flush=True)


main()
