"""«Yog‘in xaritasi» — precipitation map of Uzbekistan for the next 6 hours, animated (rain vs snow), with the warning that it is a MODEL forecast, not a radar.
Data: our ECMWF hourly grid of Uzbekistan (site /prob/hr/UZ_live.json + .bin: chance of precipitation P, temperature T, by hour), no radar anywhere.
Colour: green→blue = rain (more chance = deeper), white→violet = snow (air at +0.5° or colder), pink between = sleet. Brightness = the model's chance of precipitation.
Usage: python3 tools/precip_nowcast.py OUTDIR [uz,ru,en] [--fake]  → OUTDIR/nc_<lang>.mp4, nc_<lang>.png, nc.json"""
import json, math, pathlib, subprocess, sys, datetime as dt, tempfile
import numpy as np
from PIL import Image, ImageDraw, ImageFilter
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from stamp import stamp, foot
import hd

ROOT = pathlib.Path(__file__).resolve().parents[1]
SITE = 'https://otabekvafoev92-del.github.io/ob-havo-ecmwf'
F = hd.font
W, H = 1280, 720
BG, FG, MUT, LINE, LAND = (252, 253, 255), (20, 34, 56), (104, 120, 144), (224, 231, 240), (240, 245, 251)  # a white page
HOURS = 6; SUB = 14  # frames per hour
CITIES = [  # uz, ru, en, lat, lon
    ('Toshkent', 'Ташкент', 'Tashkent', 41.311, 69.279), ('Samarqand', 'Самарканд', 'Samarkand', 39.655, 66.976), ('Buxoro', 'Бухара', 'Bukhara', 39.768, 64.421),
    ('Nukus', 'Нукус', 'Nukus', 42.461, 59.611), ('Urganch', 'Ургенч', 'Urgench', 41.55, 60.633), ('Navoiy', 'Навои', 'Navoi', 40.084, 65.379),
    ('Qarshi', 'Карши', 'Karshi', 38.861, 65.79), ('Termiz', 'Термез', 'Termez', 37.224, 67.278),
    ('Namangan', 'Наманган', 'Namangan', 40.998, 71.673), ('Farg‘ona', 'Фергана', 'Fergana', 40.384, 71.784), ('Jizzax', 'Джизак', 'Jizzakh', 40.116, 67.842)]
SIDE = [0, 1, 2, 3, 6, 8]  # cities listed in the side panel
TXT = {
    'uz': dict(title='Yog‘in: yaqin 6 soat', sub='Yomg‘ir va qor · ECMWF modeli prognozi', warn='Ogohlantirish', warn2='Bu radar emas. Bu ECMWF modelining 6 soatlik prognozi: haqiqiy yog‘in boshqacha bo‘lishi mumkin.',
               rain='yomg‘ir', snow='qor', mix='qor aralash yomg‘ir', none='yog‘in yo‘q', lo='kam', hi='ko‘p', chance='yog‘in ehtimoli', now='Hozir', cities='Shaharlarda',
               disc='Norasmiy ECMWF prognozi: bu O‘zgidromet ham, davlat kanali ham emas. Rasmiy ob-havo uchun O‘zgidrometga murojaat qiling.', loc=lambda c: c[0]),
    'ru': dict(title='Осадки: ближайшие 6 часов', sub='Дождь и снег · прогноз модели ECMWF', warn='Огохлантириш · Внимание', warn2='Это не радар. Это модельный прогноз ECMWF на 6 часов: фактические осадки могут отличаться.',
               rain='дождь', snow='снег', mix='дождь со снегом', none='без осадков', lo='меньше', hi='больше', chance='вероятность осадков', now='Сейчас', cities='В городах',
               disc='Неофициальный прогноз ECMWF: это не Узгидромет и не государственный канал. Официальную погоду смотрите в Узгидромете.', loc=lambda c: c[1]),
    'en': dict(title='Precipitation: next 6 hours', sub='Rain and snow · ECMWF model forecast', warn='Ogohlantirish · Warning', warn2='This is not a radar. It is the ECMWF model\'s 6-hour forecast: actual precipitation may differ.',
               rain='rain', snow='snow', mix='sleet', none='dry', lo='less', hi='more', chance='chance of precipitation', now='Now', cities='In cities',
               disc='Unofficial ECMWF forecast: not Uzhydromet and not a state channel. For the official weather, see Uzhydromet.', loc=lambda c: c[2]),
}
MONTH = {'uz': ['yanvar', 'fevral', 'mart', 'aprel', 'may', 'iyun', 'iyul', 'avgust', 'sentabr', 'oktabr', 'noyabr', 'dekabr']}


def load(fake):
    if not fake:
        import requests
        M = requests.get(f'{SITE}/prob/hr/UZ_live.json', timeout=60).json(); B = np.frombuffer(requests.get(f'{SITE}/prob/hr/UZ_live.bin', timeout=180).content, np.uint8)
        NH, ny, nx = M['hours'], M['ny'], M['nx']; cube = B[:NH * 4 * ny * nx].reshape(NH, 4, ny, nx).astype(float); sc = M['scale']
        P = np.where(cube[:, 0] == 255, np.nan, cube[:, 0] / sc[0][0]); T = np.where(cube[:, 1] == 255, np.nan, cube[:, 1] / sc[1][0] - sc[1][1])
        return M, P, T
    g = json.load(open(ROOT / 'prob' / 'geo_prob.json')); rings = g['countries']['UZ']['rings']; a = np.concatenate([np.array(r) for r in rings])
    lo0, lo1, la0, la1 = a[:, 0].min() - .75, a[:, 0].max() + .75, a[:, 1].min() - .75, a[:, 1].max() + .75
    nx, ny, NH = 90, 52, 48; X, Y = np.meshgrid(np.linspace(lo0, lo1, nx), np.linspace(la1, la0, ny)); P = np.zeros((NH, ny, nx)); T = np.zeros((NH, ny, nx))
    for h in range(NH):
        cx = 58 + h * .5; P[h] = 100 * np.exp(-(((X - cx) / 3) ** 2 + ((Y - 41) / 1.5) ** 2)) + 90 * np.exp(-(((X - 71) / 1.4) ** 2 + ((Y - 40.8) / 1) ** 2))
        T[h] = 12 - 7 * (X - lo0) / (lo1 - lo0) - 3 * (Y - la0) / 3
    P[P < 5] = 0
    t0 = dt.datetime.utcnow() + dt.timedelta(hours=5)
    return dict(lon=[lo0, lo1], lat=[la1, la0], nx=nx, ny=ny, hours=NH, start=t0.strftime('%Y-%m-%dT%H:00'), run='fake', country=[[list(p) for p in r] for r in rings],
                neighbours=[[list(p) for p in r] for c, v in g['countries'].items() if c != 'UZ' for r in v['rings']][:40], admin=[[list(p) for p in r] for r in g['admin1'].get('UZ', [])]), P, T


def colour(P, T):
    """Map pixels → RGBA from chance (0..100) and temperature (°C)."""
    q = np.clip((P - 20) / 70, 0, 1)                                    # 0 at 20 %, full at 90 %
    rain = np.stack([160 - 70 * q, 218 - 62 * q, 196 + 40 * q], -1)     # pastel mint → soft sky blue
    snow = np.stack([214 - 40 * q, 200 - 52 * q, 252 - 6 * q], -1)      # white → soft lilac
    mix = np.stack([248 + 0 * q, 170 + 6 * q, 208 + 0 * q], -1)         # soft pink
    w_rain = np.clip((T - 0.5) / 1.0, 0, 1)[..., None]
    mixw = 1 - np.abs(1 - 2 * np.clip((T - 0.5) / 1.0, 0, 1))
    rgb = snow * (1 - w_rain) + rain * w_rain
    rgb = rgb * (1 - 0.5 * mixw[..., None]) + mix * 0.5 * mixw[..., None]
    a = np.clip(0.34 + q * 0.42, 0, 0.76) * (P >= 20)                  # very translucent: the map shows through
    if a.ndim == 2: a = np.asarray(Image.fromarray((a * 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(7)), float) / 255  # soft, dreamy edges
    return rgb, a


def main():
    out = pathlib.Path(sys.argv[1]); out.mkdir(parents=True, exist_ok=True)
    langs = [a for a in sys.argv[2:] if not a.startswith('--')]; langs = langs[0].split(',') if langs else ['uz', 'ru', 'en']; fake = '--fake' in sys.argv
    M, P, T = load(fake); NH = M['hours']; t0 = dt.datetime.fromisoformat(M['start'])
    now = dt.datetime.utcnow() + dt.timedelta(hours=5); h0 = int(max(0, min(NH - HOURS - 1, math.floor((now - t0).total_seconds() / 3600))))
    tl0 = t0 + dt.timedelta(hours=h0)
    # map box (layout px)
    mx0, my0, mx1, my1 = 40, 118, 880, 640
    lo0, lo1 = M['lon'][0], M['lon'][1]; la_top, la_bot = M['lat'][0], M['lat'][1]
    kx = math.cos(math.radians((la_top + la_bot) / 2)); span_x = (lo1 - lo0) * kx; span_y = la_top - la_bot
    sc = min((mx1 - mx0) / span_x, (my1 - my0) / span_y); mw, mh = span_x * sc, span_y * sc; ox, oy = mx0 + ((mx1 - mx0) - mw) / 2, my0 + ((my1 - my0) - mh) / 2
    K = hd.K; px = lambda lon, lat: ((ox + (lon - lo0) * kx * sc) * K, (oy + (la_top - lat) * sc) * K)
    bx0, by0, bx1, by1 = int(ox * K), int(oy * K), int((ox + mw) * K), int((oy + mh) * K); BW, BH = bx1 - bx0, by1 - by0
    # country mask and base map (drawn once)
    def poly(d, rings, **kw):
        for r in rings: d.polygon([(px(x, y)[0] - bx0, px(x, y)[1] - by0) for x, y in r], **kw)
    mask = Image.new('L', (BW, BH), 0); poly(ImageDraw.Draw(mask), M['country'], fill=255); mask = mask.filter(ImageFilter.GaussianBlur(0.8))
    base = Image.new('RGB', (BW, BH), (226, 236, 246)); bd = ImageDraw.Draw(base)
    poly(bd, M.get('neighbours', []), fill=(244, 247, 251), outline=(205, 215, 228))
    poly(bd, M['country'], fill=LAND)
    maskn = np.asarray(mask, float)[..., None] / 255
    # grids resampled to the map once per hour (bicubic), blended in time
    def up(A): return np.stack([np.asarray(Image.fromarray(np.nan_to_num(a, nan=0).astype(np.float32), 'F').resize((BW, BH), Image.BICUBIC)) for a in A])
    hs = list(range(h0, h0 + HOURS + 1)); UP = up(P[hs]); UT = up(T[hs]); UP = np.clip(UP, 0, 100)
    # borders of regions on top
    border = Image.new('RGBA', (BW, BH), (0, 0, 0, 0)); bdr = ImageDraw.Draw(border)
    for r in M.get('admin', []): bdr.line([(px(x, y)[0] - bx0, px(x, y)[1] - by0) for x, y in r] + [(px(*r[0])[0] - bx0, px(*r[0])[1] - by0)], fill=(120, 140, 170, 90), width=1)
    for r in M['country']: bdr.line([(px(x, y)[0] - bx0, px(x, y)[1] - by0) for x, y in r], fill=(96, 116, 146, 210), width=max(2, int(1.3 * K)))
    ci = lambda la, lo: (int(round((M['lat'][0] - la) / (M['lat'][0] - M['lat'][1]) * (M['ny'] - 1))), int(round((lo - M['lon'][0]) / (M['lon'][1] - M['lon'][0]) * (M['nx'] - 1))))

    def at(f):  # f: fractional hour offset 0..HOURS
        i = min(int(f), HOURS - 1); w = f - i
        return UP[i] * (1 - w) + UP[i + 1] * w, UT[i] * (1 - w) + UT[i + 1] * w

    def cell(la, lo, f):
        i = min(int(f), HOURS - 1); w = f - i; y, x = ci(la, lo); y = min(max(y, 0), M['ny'] - 1); x = min(max(x, 0), M['nx'] - 1)
        p = np.nan_to_num(P[hs[i], y, x]) * (1 - w) + np.nan_to_num(P[hs[i + 1], y, x]) * w; t = np.nan_to_num(T[hs[i], y, x]) * (1 - w) + np.nan_to_num(T[hs[i + 1], y, x]) * w
        return float(p), float(t)

    def frame(f, lang):
        L = TXT[lang]; im = hd.canvas(W, H, BG); g = hd.SG(im)
        g.text((40, 28), L['title'], font=F('Bold', 40), fill=FG); g.text((40, 80), L['sub'], font=F('Regular', 21), fill=MUT)
        p, t = at(f); rgb, a = colour(p, t); a = a[..., None] * maskn
        mp = np.asarray(base, float) * (1 - a) + rgb * a
        mim = Image.fromarray(np.clip(mp, 0, 255).astype(np.uint8)).convert('RGBA'); mim.alpha_composite(border); im.paste(mim.convert('RGB'), (bx0, by0))
        d = ImageDraw.Draw(im)
        for c in CITIES:
            x, y = px(c[4], c[3]); r = 4 * K; d.ellipse((x - r, y - r, x + r, y + r), fill=(30, 48, 78), outline=(255, 255, 255), width=max(1, int(1.5 * K)))
            nm = L['loc'](c); fo = F('SemiBold', 15); tw = d.textlength(nm, font=fo)
            d.text((x + r + 4, y - 11 * K), nm, font=fo, fill=(255, 255, 255), stroke_width=int(3 * K), stroke_fill=(255, 255, 255)); d.text((x + r + 4, y - 11 * K), nm, font=fo, fill=(22, 36, 60))
        # clock
        tm = tl0 + dt.timedelta(minutes=int(round(f * 60))); px_x = 912
        g.text((px_x, 118), L['now'] if f < .5 else '', font=F('Medium', 16), fill=MUT)
        g.text((px_x, 134), f'{tm:%H:%M}', font=F('Bold', 62), fill=FG); g.text((px_x + 190, 168), f'{tm:%d.%m}', font=F('Medium', 24), fill=MUT)
        # progress
        g.rounded_rectangle((px_x, 218, px_x + 328, 224), 3, fill=LINE); g.rounded_rectangle((px_x, 218, px_x + 328 * f / HOURS, 224), 3, fill=(90, 160, 235))
        # cities
        g.text((px_x, 246), L['cities'], font=F('Medium', 16), fill=MUT); y = 272
        for k in SIDE:
            c = CITIES[k]; pc, tc = cell(c[3], c[4], f)
            if pc < 25: st, col = L['none'], (150, 162, 180); val = ''
            else:
                st = L['snow'] if tc <= .5 else L['mix'] if tc < 1.5 else L['rain']; col = (150, 120, 225) if tc <= .5 else (225, 120, 175) if tc < 1.5 else (60, 140, 215); val = f'{int(round(pc / 5) * 5)}%'
            g.ellipse((px_x, y + 8, px_x + 12, y + 20), fill=col); g.text((px_x + 22, y), L['loc'](c), font=F('SemiBold', 19), fill=FG)
            g.text((px_x + 142, y + 3), st, font=F('Regular', 15), fill=col)
            if val: g.text((px_x + 328 - g.textlength(val, font=F('Medium', 17)), y + 2), val, font=F('Medium', 17), fill=FG)
            y += 34
        # legend
        ly = 486; g.text((px_x, ly), L['chance'], font=F('Medium', 15), fill=MUT)
        for j, (lab, T0) in enumerate([(L['rain'], 8.0), (L['snow'], -5.0)]):
            for s in range(60):
                rgb1, _ = colour(np.array(20 + 70 * s / 59.), np.array(T0)); d.rectangle(((px_x + s * 2.4) * K, (ly + 24 + j * 24) * K, (px_x + s * 2.4 + 2.6) * K, (ly + 40 + j * 24) * K), fill=tuple(int(v) for v in rgb1))
            g.text((px_x + 154, ly + 22 + j * 24), lab, font=F('Regular', 15), fill=MUT)
        # warning
        g.rounded_rectangle((px_x, 558, px_x + 328, 646), 12, fill=(255, 245, 224), outline=(232, 160, 40), width=1)
        g.text((px_x + 14, 566), '⚠ ' + L['warn'] if False else L['warn'], font=F('Bold', 17), fill=(170, 100, 0))
        words, cur, yy = L['warn2'].split(), '', 589; fo = F('Regular', 13)
        for w_ in words:
            if g.textlength((cur + ' ' + w_).strip(), font=fo) > 300 and cur: g.text((px_x + 14, yy), cur, font=fo, fill=(86, 66, 38)); yy += 16; cur = w_
            else: cur = (cur + ' ' + w_).strip()
        g.text((px_x + 14, yy), cur, font=fo, fill=(86, 66, 38))
        foot(im, L['disc'], x=int(40 * K), size=int(13 * K), maxw=int(690 * K), bottom=int(22 * K)); stamp(im, margin=int(24 * K), size=int(20 * K))
        return im

    stats = dict(run=M.get('run'), start=tl0.isoformat(), hours=HOURS)
    for lang in langs:
        fr = []; n = HOURS * SUB
        for i in range(n + 1): fr.append(frame(HOURS * i / n, lang))
        fr = [fr[0]] * 14 + fr + [fr[-1]] * 20
        with tempfile.TemporaryDirectory() as td:
            td = pathlib.Path(td)
            for i, im in enumerate(fr): im.save(td / f'f{i:05d}.jpg', quality=95, subsampling=0)
            subprocess.run(['ffmpeg', '-y', '-loglevel', 'error', '-framerate', '14', '-i', str(td / 'f%05d.jpg'), '-f', 'lavfi', '-i', 'anullsrc=r=44100:cl=stereo', '-c:v', 'libx264', '-preset', 'slow', '-profile:v', 'high', '-pix_fmt', 'yuv420p', '-crf', '18', '-c:a', 'aac', '-b:a', '48k', '-shortest', '-movflags', '+faststart', str(out / f'nc_{lang}.mp4')], check=True)
        fr[14 + n // 2].save(out / f'nc_{lang}.png')
        print(lang, len(fr), 'frames', flush=True)
    json.dump(stats, open(out / 'nc.json', 'w'))


main()
