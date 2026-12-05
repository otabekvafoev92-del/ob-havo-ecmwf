"""One vertical video (1080x1920) for the whole republic and one day, made for a channel story: Tashkent by districts, Tashkent region by districts, all regions.
Every place: the day's weather picture, the daytime and the night temperature. A new Uzbek landscape behind it every day (Wikimedia Commons, darkened).
Usage: python tools/uz_story.py out [--fixture] [--day YYYY-MM-DD]  ->  out/us_uz.mp4, us_ru.mp4, us_en.mp4 (+ .jpg of a middle frame) and out/us.json"""
import time
import sys, os, io, json, math, pathlib, subprocess, shutil, hashlib, datetime as dt
import numpy as np, requests
from PIL import Image, ImageDraw, ImageFont, ImageFilter

ROOT = pathlib.Path(__file__).resolve().parent.parent
FIX = '--fixture' in sys.argv
args = [a for a in sys.argv[1:] if not a.startswith('--')]
OUT = pathlib.Path(args[0]); OUT.mkdir(parents=True, exist_ok=True)
W, H, FPS, SEC = 1080, 1920, 24, 5
FD = '/usr/share/fonts/opentype/inter/'
MUSIC = ROOT / 'tools' / 'music' / 'toccata.mp3'  # the music under the video (the user's own track)
GEO = json.load(open(ROOT / 'prob' / 'geo_admin.json'))['UZ']; A1, A2 = GEO['adm1'], GEO['adm2']

# Tashkent city has 5 districts in the admin file, the story needs all 12: (ru, uz, en, lon, lat)
TCITY = [('Алмазар', 'Olmazor', 'Almazar', 69.22, 41.35), ('Бектемир', 'Bektemir', 'Bektemir', 69.33, 41.21), ('Мирабад', 'Mirobod', 'Mirabad', 69.28, 41.30), ('Мирзо-Улугбек', 'Mirzo Ulug‘bek', 'Mirzo Ulugbek', 69.334, 41.338),
         ('Сергели', 'Sergeli', 'Sergeli', 69.22, 41.225), ('Учтепа', 'Uchtepa', 'Uchtepa', 69.16, 41.30), ('Чиланзар', 'Chilonzor', 'Chilanzar', 69.204, 41.275), ('Шайхантахур', 'Shayxontohur', 'Shaykhantakhur', 69.245, 41.327),
         ('Юнусабад', 'Yunusobod', 'Yunusabad', 69.289, 41.364), ('Яккасарай', 'Yakkasaroy', 'Yakkasaray', 69.26, 41.288), ('Яшнабад', 'Yashnobod', 'Yashnabad', 69.33, 41.30), ('Янгихает', 'Yangihayot', 'Yangihayot', 69.15, 41.33)]


def clean(n, lang):
    for s in ('р-н', 'г.', ' tumani', ' shahri', ' viloyati', ' обл.'):
        n = n.replace(s, '')
    return n.strip()


MAINOBL = ['Чирчик', 'Ангрен', 'Алмалык', 'Нурафшон', 'Янгийул', 'Бекабад', 'Ахангаран', 'Паркент', 'Пскент', 'Чиназ', 'Зангиата', 'Бука', 'Кибрай', 'Бостанлик']


def groups():
    """The slides, six places each: [(kind, page, pages, [(ru, uz, en, lon, lat)])]."""
    reg = [(a['name']['ru'].replace(' обл.', ''), a['name']['uz'].replace(' viloyati', ''), a['name']['en'].replace(' Region', ''), a['c'][0], a['c'][1]) for i, a in enumerate(A1) if i not in (8, 13)]
    reg.sort(key=lambda r: -r[4])
    obl = []
    for nm in MAINOBL:
        c = [d for d in A2 if d['p'] == 8 and d['name']['ru'] in (f'г. {nm}', f'{nm} р-н')]
        c.sort(key=lambda d: not d['name']['ru'].startswith('г.'))
        if c: d = c[0]; obl.append((nm, clean(d['name']['uz'], 'uz'), d['name']['en'].replace(' (city)', ''), d['c'][0], d['c'][1]))
    obl = obl[:12]; out = []
    for kind, L in (('city', TCITY), ('obl', obl), ('rep', reg)):
        pg = math.ceil(len(L) / 6)
        for i in range(pg): out.append((kind, i + 1, pg, L[i * 6:(i + 1) * 6]))
    return out


T = {'ru': dict(day='ДЕНЬ', night='НОЧЬ', city='Ташкент · по районам', obl='Ташкентская область · по районам', rep='Республика · по областям', head='ПОГОДА', src='Прогноз ECMWF · Open-Meteo',
                wd=['понедельник', 'вторник', 'среда', 'четверг', 'пятница', 'суббота', 'воскресенье'], mo=['января', 'февраля', 'марта', 'апреля', 'мая', 'июня', 'июля', 'августа', 'сентября', 'октября', 'ноября', 'декабря'], ch='КАНАЛ', bt='БОТ'),
     'uz': dict(day='KUN', night='TUN', city='Toshkent · tumanlar bo‘yicha', obl='Toshkent viloyati · tumanlar bo‘yicha', rep='Respublika · viloyatlar bo‘yicha', head='OB-HAVO', src='Prognoz ECMWF · Open-Meteo',
                wd=['dushanba', 'seshanba', 'chorshanba', 'payshanba', 'juma', 'shanba', 'yakshanba'], mo=['yanvar', 'fevral', 'mart', 'aprel', 'may', 'iyun', 'iyul', 'avgust', 'sentabr', 'oktabr', 'noyabr', 'dekabr'], ch='KANAL', bt='BOT'),
     'en': dict(day='DAY', night='NIGHT', city='Tashkent · by district', obl='Tashkent Region · by district', rep='Republic · by region', head='WEATHER', src='Forecast ECMWF · Open-Meteo',
                wd=['Monday', 'Tuesday', 'Wednesday', 'Thursday', 'Friday', 'Saturday', 'Sunday'], mo=['January', 'February', 'March', 'April', 'May', 'June', 'July', 'August', 'September', 'October', 'November', 'December'], ch='CHANNEL', bt='BOT')}
QUERY = ['Uzbekistan landscape winter', 'Chimgan mountains', 'Tashkent skyline', 'Samarkand Registan', 'Bukhara old town', 'Khiva Itchan Kala', 'Fergana valley', 'Aydar lake Uzbekistan', 'Charvak reservoir', 'Nuratau mountains', 'Shahrisabz', 'Termez']


def F(w, s):
    for p in (f'{FD}Inter-{w}.otf', f'/usr/share/fonts/truetype/inter/Inter-{w}.ttf', '/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf'):
        if os.path.exists(p): return ImageFont.truetype(p, s)
    return ImageFont.load_default()


def kind_of(code):
    if code in (95, 96, 99): return 'storm'
    if code in (71, 73, 75, 77, 85, 86): return 'snow'
    if code in (51, 53, 55, 56, 57, 61, 63, 65, 66, 67, 80, 81, 82): return 'rain'
    if code in (45, 48): return 'fog'
    if code == 3: return 'cloud'
    if code in (1, 2): return 'part'
    return 'sun'


def fetch(day, pts):
    """Daytime (08-20) max + dominant kind, night (00-07 and 21-23) min for each point, from ECMWF IFS hourly (local time)."""
    res = []
    for i in range(0, len(pts), 50):
        ch = pts[i:i + 50]; J = None
        for model, wait in (('ecmwf_ifs', 0), ('ecmwf_ifs025', 0), ('ecmwf_ifs', 25), ('ecmwf_ifs025', 60)):  # the free API sometimes answers 429 (too many requests): the same two models again after a pause
            if wait and J is not None: break
            if wait: time.sleep(wait)
            try:
                r = requests.get('https://api.open-meteo.com/v1/forecast', params=dict(latitude=','.join(f'{p[4]:.3f}' for p in ch), longitude=','.join(f'{p[3]:.3f}' for p in ch),
                                                                                     hourly='temperature_2m,weather_code,precipitation', models=model, timezone='Asia/Tashkent', forecast_days=3), timeout=90)
                r.raise_for_status(); J = r.json(); J = J if isinstance(J, list) else [J]; break
            except Exception as e: print('fetch', model, e, flush=True); J = None
        if J is None: raise SystemExit('no forecast')
        res += J
    out = []
    for j in res:
        h = j['hourly']; ix = [k for k, t in enumerate(h['time']) if t.startswith(day)]
        tv = lambda k: h['temperature_2m'][k] if h['temperature_2m'][k] is not None else math.nan
        dk = [k for k in ix if 8 <= int(h['time'][k][11:13]) <= 20]; nk = [k for k in ix if int(h['time'][k][11:13]) <= 7 or int(h['time'][k][11:13]) >= 21]
        ks = [kind_of(h['weather_code'][k] or 0) for k in dk]; pr = [x for x in ks if x in ('storm', 'snow', 'rain')]
        kd = ('storm' if 'storm' in pr else 'snow' if 'snow' in pr and len(pr) >= 2 else 'rain' if len(pr) >= 2 else max(set(ks), key=ks.count) if ks else 'cloud')
        if kd in ('sun', 'part', 'cloud') and ks:  # no precipitation: by the cloudiness
            c = sum(1 for k in dk if (h['weather_code'][k] or 0) == 3) / len(dk); p_ = sum(1 for k in dk if (h['weather_code'][k] or 0) in (1, 2)) / len(dk)
            kd = 'cloud' if c > .5 else 'part' if c + p_ > .5 else 'sun'
        if any(x == 'fog' for x in ks) and len([x for x in ks if x == 'fog']) >= 3 and kd in ('sun', 'part', 'cloud'): kd = 'fog'
        out.append((round(max(tv(k) for k in dk)), round(min(tv(k) for k in nk)), kd))
    return out


def fixture(pts):
    rng = np.random.default_rng(3); ks = ['sun', 'part', 'cloud', 'rain', 'snow', 'fog']
    return [(int(rng.integers(-2, 9)), int(rng.integers(-8, 2)), ks[int(rng.integers(0, 6))]) for _ in pts]


# --- icons (drawn with shapes, 4x supersampled) ---
def icon(kind, size):
    S = size * 4; im = Image.new('RGBA', (S, S), (0, 0, 0, 0)); d = ImageDraw.Draw(im); c = S / 2
    def sun(cx, cy, r):
        for k in range(8):
            a = k * math.pi / 4; d.line((cx + math.cos(a) * r * 1.35, cy + math.sin(a) * r * 1.35, cx + math.cos(a) * r * 1.8, cy + math.sin(a) * r * 1.8), fill=(255, 200, 60, 255), width=int(S * .035))
        d.ellipse((cx - r, cy - r, cx + r, cy + r), fill=(255, 205, 64, 255))
    def cloud(cx, cy, w, col=(240, 245, 252, 255)):
        h = w * .5
        d.ellipse((cx - w * .5, cy - h * .05, cx - w * .05, cy + h * .5), fill=col); d.ellipse((cx - w * .3, cy - h * .5, cx + w * .2, cy + h * .35), fill=col)
        d.ellipse((cx, cy - h * .3, cx + w * .5, cy + h * .5), fill=col); d.rounded_rectangle((cx - w * .38, cy + h * .05, cx + w * .42, cy + h * .5), int(h * .25), fill=col)
    if kind == 'sun': sun(c, c, S * .2)
    elif kind == 'part': sun(S * .38, S * .36, S * .15); cloud(S * .56, S * .56, S * .72)
    elif kind == 'cloud': cloud(c, S * .5, S * .8, (225, 232, 242, 255))
    elif kind == 'fog':
        cloud(c, S * .36, S * .7, (200, 210, 224, 255))
        for k in range(3): d.rounded_rectangle((S * (.16 + .06 * (k % 2)), S * (.62 + k * .09), S * (.84 - .06 * (k % 2)), S * (.655 + k * .09)), 20, fill=(200, 210, 224, 255))
    elif kind in ('rain', 'storm'):
        cloud(c, S * .36, S * .8, (176, 190, 208, 255))
        for k in range(4): d.line((S * (.28 + k * .15), S * .66, S * (.22 + k * .15), S * .86), fill=(90, 170, 255, 255), width=int(S * .045))
        if kind == 'storm': d.polygon([(S * .52, S * .6), (S * .4, S * .8), (S * .5, S * .8), (S * .44, S * .98), (S * .64, S * .74), (S * .54, S * .74)], fill=(255, 215, 70, 255))
    elif kind == 'snow':
        cloud(c, S * .36, S * .8, (200, 212, 228, 255))
        for k in range(4):
            x, y = S * (.26 + k * .16), S * (.7 + (k % 2) * .1); r = S * .03; d.ellipse((x - r, y - r, x + r, y + r), fill=(255, 255, 255, 255))
    return im.resize((size, size), Image.LANCZOS)


def temp(v): return f"{'+' if v > 0 else '−' if v < 0 else ''}{abs(v)}°"
def tcol(v):
    return (255, 120, 70) if v >= 30 else (255, 178, 80) if v >= 15 else (255, 214, 130) if v >= 5 else (235, 240, 250) if v >= 0 else (140, 200, 255) if v >= -8 else (120, 165, 255)


def photo(day):
    seed = int(hashlib.md5(day.encode()).hexdigest(), 16)
    if not FIX:
        try:
            hd = {'User-Agent': 'osmon-obhavo/1.0 (weather channel)'}
            r = requests.get('https://commons.wikimedia.org/w/api.php', params=dict(action='query', format='json', generator='search', gsrsearch=f'{QUERY[seed % len(QUERY)]} filetype:bitmap', gsrnamespace=6, gsrlimit=30,
                                                                                    prop='imageinfo', iiprop='url|size|mime', iiurlwidth=1800), timeout=40, headers=hd)
            P = [v['imageinfo'][0] for v in r.json().get('query', {}).get('pages', {}).values() if v.get('imageinfo') and v['imageinfo'][0].get('mime') == 'image/jpeg'
                 and v['imageinfo'][0]['width'] >= 1600 and v['imageinfo'][0]['height'] >= 1000 and v['imageinfo'][0].get('thumburl')]
            P.sort(key=lambda p: p['thumburl'])
            if P:
                im = Image.open(io.BytesIO(requests.get(P[(seed >> 8) % len(P)]['thumburl'], timeout=60, headers=hd).content)).convert('RGB')
                s = max(W / im.width, H / im.height); im = im.resize((int(im.width * s) + 1, int(im.height * s) + 1), Image.LANCZOS)
                x0 = (im.width - W) // 2; y0 = (im.height - H) // 2
                return im.crop((x0, y0, x0 + W, y0 + H))
        except Exception as e: print('photo', e, flush=True)
    rng = np.random.default_rng(seed % 2**32); yy = np.linspace(0, 1, H)[:, None]; hue = rng.uniform(0, 1)
    base = np.array([28 + 30 * hue, 52, 90 - 30 * hue], float); a = base[None, None, :] * (0.5 + 0.7 * (1 - yy))[:, :, None] * np.ones((1, W, 1))
    n = Image.fromarray(np.uint8(np.clip(rng.normal(128, 40, (H // 8, W // 8)), 0, 255))).resize((W, H), Image.BICUBIC).filter(ImageFilter.GaussianBlur(40))
    return Image.fromarray(np.uint8(np.clip(a + (np.asarray(n, float)[:, :, None] - 128) * 0.35, 0, 255)))


def grade(im):
    im = im.filter(ImageFilter.GaussianBlur(3)); a = np.asarray(im, float) * 0.40
    yy = np.linspace(0, 1, H)[:, None, None]; a *= (0.72 + 0.28 * np.minimum(1, np.minimum(yy, 1 - yy) * 4)); a[:, :, 2] *= 1.08
    return Image.fromarray(np.uint8(np.clip(a, 0, 255)))


def mark(d, cx, cy, r):
    for k, rr in enumerate((r * 0.46, r * 0.73, r)): d.arc((cx - rr, cy - rr, cx + rr, cy + rr), 30 + k * 12, 330 - k * 6, fill=(255, 255, 255, 235), width=max(3, int(r / 9)))
    d.ellipse((cx - r * .13, cy - r * .13, cx + r * .13, cy + r * .13), fill=(240, 138, 36, 255))


def pill(d, x, y, w, h, label, handle, accent):
    d.rounded_rectangle((x, y, x + w, y + h), h // 2, fill=(255, 255, 255, 30), outline=accent + (200,), width=3)
    d.ellipse((x + 24, y + h / 2 - 9, x + 42, y + h / 2 + 9), fill=accent + (255,))
    d.text((x + 64, y + h / 2 - 20), label, font=F('Bold', 20), fill=(190, 205, 225, 255), anchor='lm'); d.text((x + 64, y + h / 2 + 12), handle, font=F('Bold', 32), fill=(255, 255, 255, 255), anchor='lm')


ICONS = {}
def ic(k, s):
    if (k, s) not in ICONS: ICONS[(k, s)] = icon(k, s)
    return ICONS[(k, s)]


def smooth(x): return x * x * (3 - 2 * x)


def backdrop(bg):
    """The photo, tinted from deep blue (top) to violet (bottom), with soft bokeh lights."""
    a = np.asarray(bg, float); yy = np.linspace(0, 1, H)[:, None, None]
    tint = np.array([18, 44, 110], float) * (1 - yy) + np.array([70, 28, 92], float) * yy; a = a * 0.72 + tint * 0.55
    im = Image.fromarray(np.uint8(np.clip(a, 0, 255))).convert('RGBA'); rng = np.random.default_rng(11); lay = Image.new('RGBA', (W, H), (0, 0, 0, 0)); d = ImageDraw.Draw(lay)
    for _ in range(26):
        x, y, r = rng.uniform(0, W), rng.uniform(0, H), rng.uniform(14, 60); c = [(255, 190, 110), (140, 190, 255), (255, 255, 255)][int(rng.integers(0, 3))]
        d.ellipse((x - r, y - r, x + r, y + r), fill=c + (int(rng.integers(14, 34)),))
    return Image.alpha_composite(im, lay.filter(ImageFilter.GaussianBlur(7)))


def card(nm, dv, nv, kd, X, cw, ch):
    c = Image.new('RGBA', (int(cw), int(ch)), (0, 0, 0, 0)); d = ImageDraw.Draw(c)
    d.rounded_rectangle((0, 0, cw - 1, ch - 1), 34, fill=(10, 16, 38, 140), outline=(255, 255, 255, 80), width=2)
    d.rounded_rectangle((0, 0, cw - 1, 84), 34, fill=(255, 255, 255, 18)); d.rectangle((0, 50, cw - 1, 84), fill=(255, 255, 255, 18))
    d.text((cw / 2, 44), nm.upper(), font=F('Bold', 40 if len(nm) < 13 else 31 if len(nm) < 17 else 26), fill=(255, 255, 255, 255), anchor='mm')
    ics = int(ch * .34); c.alpha_composite(ic(kd, ics), (int((cw - ics) / 2), 100))
    y = 100 + ics + 22; d.text((cw * .27, y + 6), X['day'], font=F('Bold', 21), fill=(255, 214, 150, 255), anchor='mm'); d.text((cw * .73, y + 6), X['night'], font=F('Bold', 21), fill=(150, 190, 255, 255), anchor='mm')
    d.text((cw * .27, y + 62), temp(dv), font=F('Bold', 68), fill=tcol(dv) + (255,), anchor='mm'); d.text((cw * .73, y + 62), temp(nv), font=F('SemiBold', 56), fill=tcol(nv) + (235,), anchor='mm')
    d.line((cw / 2, y - 6, cw / 2, y + 100), fill=(255, 255, 255, 50), width=2)
    return c


def static(bgb, lang, gk, rows, pi, pn, date_line):
    X = T[lang]; im = bgb.copy(); ov = Image.new('RGBA', (W, H), (0, 0, 0, 0)); d = ImageDraw.Draw(ov)
    mark(d, 92, 124, 32); d.text((144, 124), 'osmon ob-havo', font=F('Bold', 36), fill=(255, 255, 255, 255), anchor='lm'); d.text((W - 48, 124), '@osmon_obhavo', font=F('Medium', 28), fill=(200, 215, 235, 255), anchor='rm')
    d.text((W / 2, 262), X['head'], font=F('Bold', 104), fill=(255, 255, 255, 255), anchor='mm'); d.text((W / 2, 350), date_line, font=F('SemiBold', 44), fill=(255, 214, 150, 255), anchor='mm')
    d.rounded_rectangle((W / 2 - 70, 396, W / 2 + 70, 404), 4, fill=(240, 138, 36, 255)); d.text((W / 2, 452), X.get(gk, gk) + (f'  ·  {pi}/{pn}' if pn > 1 else ''), font=F('SemiBold', 38), fill=(255, 255, 255, 235), anchor='mm')
    pill(d, 60, H - 250, 440, 92, X['ch'], '@osmon_obhavo', (255, 179, 71)); pill(d, 520, H - 250, 500, 92, X['bt'], '@ObHavo_ECMWF_bot', (127, 184, 255))
    d.text((W / 2, H - 120), X['src'], font=F('Medium', 26), fill=(150, 170, 195, 255), anchor='mm')
    return Image.alpha_composite(im, ov)


def bars(img, idx, n, t):
    d = ImageDraw.Draw(img, 'RGBA'); gap = 12; bw = (W - 80 - gap * (n - 1)) / n
    for k in range(n):
        x = 40 + k * (bw + gap); d.rounded_rectangle((x, 44, x + bw, 52), 4, fill=(255, 255, 255, 70)); f = 1 if k < idx else (t if k == idx else 0)
        if f > 0: d.rounded_rectangle((x, 44, x + max(8, bw * f), 52), 4, fill=(255, 255, 255, 235))


def frames(bgb, lang, gk, rows, pi, pn, date_line, idx, n, first):
    """Yields the slide's frames: the cards rise in one after another, then the picture stays (only the story bar moves)."""
    X = T[lang]; base = static(bgb, lang, gk, rows, pi, pn, date_line); top, bot = 500, H - 290; cw, ch = (W - 100 - 28) / 2, (bot - top - 2 * 24) / 3
    cards = [card(r[0], r[1], r[2], r[3], X, cw, ch) for r in rows]; pos = [(50 + (j % 2) * (cw + 28), top + (j // 2) * (ch + 24)) for j in range(len(rows))]
    full = base.copy()
    for c, (x, y) in zip(cards, pos): full.alpha_composite(c, (int(x), int(y)))
    full = full.convert('RGB'); tot = FPS * SEC; anim = int(FPS * 1.1)
    for f in range(tot):
        if f < anim:
            im = base.copy(); tt = f / FPS
            for j, (c, (x, y)) in enumerate(zip(cards, pos)):
                a = smooth(min(1, max(0, (tt - 0.09 * j) / 0.45)))
                if a <= 0: continue
                cc = c.copy(); cc.putalpha(cc.getchannel('A').point(lambda v: int(v * a))); im.alpha_composite(cc, (int(x), int(y + (1 - a) * 46)))
            im = im.convert('RGB')
            if first and f < 8: im = Image.blend(Image.new('RGB', (W, H), (0, 0, 0)), im, (f / 8) ** 2)
        else: im = full.copy()
        bars(im, idx, n, f / tot); yield im


def main():
    now = dt.datetime.now(dt.timezone.utc).replace(tzinfo=None) + dt.timedelta(hours=5)
    dflag = [a.split('=')[1] for a in sys.argv if a.startswith('--day=')]
    tom = dt.date.fromisoformat(dflag[0]) if dflag else (now + dt.timedelta(days=1)).date(); day = tom.isoformat()
    G3 = groups(); pts = [p for _, _, _, g in G3 for p in g]; vals = fixture(pts) if FIX else fetch(day, pts); k = 0; data = []
    for gk, pi, pn, g in G3: data.append((gk, g, vals[k:k + len(g)], pi, pn)); k += len(g)
    bg = grade(photo(day)); bgb = backdrop(bg); tmp = OUT / 'tmp'
    for lang in ('uz', 'ru', 'en'):
        X = T[lang]; shutil.rmtree(tmp, ignore_errors=True); tmp.mkdir()
        dl = f"{tom.day} {X['mo'][tom.month - 1]}" if lang != 'en' else f"{X['mo'][tom.month - 1]} {tom.day}"; dl = f"{dl}, {X['wd'][tom.weekday()]}" if lang != 'en' else f"{X['wd'][tom.weekday()]}, {dl}"
        n = 0
        for i, (gk, g, v, pi, pn) in enumerate(data):
            rows = [(p[{'ru': 0, 'uz': 1, 'en': 2}[lang]], x[0], x[1], x[2]) for p, x in zip(g, v)]
            for im in frames(bgb, lang, gk, rows, pi, pn, dl, i, len(data), i == 0):
                im.save(tmp / f'f{n:05d}.jpg', quality=92); n += 1
        subprocess.run(['ffmpeg', '-y', '-loglevel', 'error', '-framerate', str(FPS), '-i', str(tmp / 'f%05d.jpg'), '-i', str(MUSIC), '-af', f'afade=t=in:d=1,afade=t=out:st={max(0, n / FPS - 1.5):.2f}:d=1.5', '-t', f'{n / FPS:.2f}', '-c:v', 'libx264', '-preset', 'veryfast', '-crf', '23',
                        '-pix_fmt', 'yuv420p', '-r', str(FPS), '-c:a', 'aac', '-b:a', '128k', '-shortest', '-movflags', '+faststart', str(OUT / f'us_{lang}.mp4')], check=True)
        if FIX:
            for i in range(len(data)): Image.open(tmp / f'f{i * FPS * SEC + FPS * 3:05d}.jpg').save(OUT / f'us_{lang}_{i}.jpg')
    shutil.rmtree(tmp, ignore_errors=True)
    json.dump(dict(day=day, duration=len(data) * SEC, made=dt.datetime.now(dt.timezone.utc).isoformat()), open(OUT / 'us.json', 'w')); print('done', flush=True)


# ---- every region by its districts and towns: one video per region (tools/uz_story.py --regions), the real administrative units from prob/geo_admin.json ----
TCITYD = {'Бектемир', 'Сергели', 'Чиланзар', 'Учтепа', 'Яшнобод', 'Мирабад'}  # the source lists these six under the Tashkent region; they belong to the city
G_STATE = {}


def region_units():
    """{region id: (names {ru,uz,en}, [(ru, uz, en, lon, lat)])}: all districts and towns of the region as the file has them."""
    out = {}
    for a in A1:
        if a['id'] == 13: L = list(TCITY)  # Tashkent city: its 12 districts (the file has five of them with borders)
        else:
            L = []
            for d in A2:
                if d['p'] != a['id']: continue
                ru0 = d['name']['ru']; ru = clean(ru0, 'ru') + (' (г.)' if ru0.startswith('г.') else ''); uz = clean(d['name']['uz'], 'uz') + (' (sh.)' if 'shahri' in d['name']['uz'] else ''); en = d['name']['en'] + (' (city)' if ru0.startswith('г.') else '')
                if a['id'] == 8 and clean(ru0, 'ru') in TCITYD: continue
                L.append((ru, uz, en, d['c'][0], d['c'][1]))
            L.sort(key=lambda x: x[0])
        out[a['id']] = ({k: a['name'].get(k) or a['name']['ru'] for k in ('ru', 'uz', 'en')}, L)
    return out


def render_region(job):
    rid, lang = job; X = T[lang]; names, units, vals, dl, bgb, tmpdir = G_STATE['jobs'][rid]
    tmp = pathlib.Path(tmpdir) / f'{rid}_{lang}'; shutil.rmtree(tmp, ignore_errors=True); tmp.mkdir(parents=True)
    pages = [(units[i:i + 6], vals[i:i + 6]) for i in range(0, len(units), 6)]; title = names[lang].replace(' viloyati', '').replace(' обл.', '').replace(' Region', '')
    sub = {'ru': f'{title} · по районам', 'uz': f'{title} · tumanlar bo‘yicha', 'en': f'{title} · by district'}[lang]; n = 0
    for i, (g, v) in enumerate(pages):
        rows = [(p[{'ru': 0, 'uz': 1, 'en': 2}[lang]], x[0], x[1], x[2]) for p, x in zip(g, v)]
        for im in frames(bgb, lang, sub, rows, i + 1, len(pages), dl[lang], i, len(pages), i == 0):
            im.save(tmp / f'f{n:05d}.jpg', quality=88); n += 1
    out = OUT / f'ur_{rid}_{lang}.mp4'
    subprocess.run(['ffmpeg', '-y', '-loglevel', 'error', '-framerate', str(FPS), '-i', str(tmp / 'f%05d.jpg'), '-i', str(MUSIC), '-af', f'afade=t=in:d=1,afade=t=out:st={max(0, n / FPS - 1.5):.2f}:d=1.5', '-t', f'{n / FPS:.2f}',
                    '-c:v', 'libx264', '-preset', 'veryfast', '-crf', '24', '-pix_fmt', 'yuv420p', '-r', str(FPS), '-c:a', 'aac', '-b:a', '96k', '-shortest', '-movflags', '+faststart', str(out)], check=True)
    shutil.rmtree(tmp, ignore_errors=True)
    return rid, lang, len(pages)


def main_regions():
    import concurrent.futures as cf
    now = dt.datetime.now(dt.timezone.utc).replace(tzinfo=None) + dt.timedelta(hours=5)
    tom = (now + dt.timedelta(days=1)).date(); day = tom.isoformat(); U = region_units(); pts = [p for rid in U for p in U[rid][1]]
    vals = fixture(pts) if FIX else fetch(day, pts); k = 0; jobs = {}
    bgb = backdrop(grade(photo(day))); dl = {}
    for lang in ('uz', 'ru', 'en'):
        X = T[lang]; d_ = f"{tom.day} {X['mo'][tom.month - 1]}" if lang != 'en' else f"{X['mo'][tom.month - 1]} {tom.day}"; dl[lang] = f"{d_}, {X['wd'][tom.weekday()]}" if lang != 'en' else f"{X['wd'][tom.weekday()]}, {d_}"
    for rid, (nm, L) in U.items(): jobs[rid] = (nm, L, vals[k:k + len(L)], dl, bgb, str(OUT / 'tmp')); k += len(L)
    G_STATE['jobs'] = jobs; tasks = [(rid, lang) for rid in U for lang in ('uz', 'ru', 'en')]
    with cf.ProcessPoolExecutor(max_workers=min(4, os.cpu_count() or 2)) as ex: res = list(ex.map(render_region, tasks))
    pg = {}
    for rid, lang, n in res: pg[rid] = n
    shutil.rmtree(OUT / 'tmp', ignore_errors=True)
    json.dump(dict(day=day, regions={str(r): dict(pages=n, duration=n * SEC) for r, n in pg.items()}, made=dt.datetime.now(dt.timezone.utc).isoformat()), open(OUT / 'ur.json', 'w')); print('done regions', len(tasks), flush=True)


main_regions() if '--regions' in sys.argv else main()
