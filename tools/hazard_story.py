"""Daily "hazard story" (vertical 1080x1920, like a weather-service story): where ice and where fog are expected tomorrow.
A dark photo behind a big line of text; the photo changes every day (Wikimedia Commons, picked by the date; a drawn backdrop if it cannot be fetched).
Usage: python tools/hazard_story.py out [--fixture]  ->  out/hz_uz.mp4, hz_ru.mp4, hz_en.mp4 + out/hz.json; nothing is written when no hazard is expected."""
import sys, os, io, json, math, pathlib, subprocess, shutil, datetime as dt, hashlib
import numpy as np, requests
from PIL import Image, ImageDraw, ImageFont, ImageFilter

ROOT = pathlib.Path(__file__).resolve().parent.parent
FIX = '--fixture' in sys.argv
OUT = pathlib.Path([a for a in sys.argv[1:] if not a.startswith('--')][0]); OUT.mkdir(parents=True, exist_ok=True)
W, H, FPS, SEC = 1080, 1920, 24, 5
FD = '/usr/share/fonts/opentype/inter/'
MUSIC = ROOT / 'tools' / 'music' / 'toccata.mp3'  # the music under the video (the user's own track)
G = json.load(open(ROOT / 'prob' / 'geo_admin.json'))['UZ']['adm1']


def F(w, s):
    for p in (f'{FD}Inter-{w}.otf', f'/usr/share/fonts/truetype/inter/Inter-{w}.ttf', '/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf'):
        if os.path.exists(p): return ImageFont.truetype(p, s)
    return ImageFont.load_default()


WD = {'ru': ['понедельник', 'вторник', 'среда', 'четверг', 'пятница', 'суббота', 'воскресенье'], 'uz': ['dushanba', 'seshanba', 'chorshanba', 'payshanba', 'juma', 'shanba', 'yakshanba'],
      'en': ['Monday', 'Tuesday', 'Wednesday', 'Thursday', 'Friday', 'Saturday', 'Sunday']}
MO = {'ru': ['января', 'февраля', 'марта', 'апреля', 'мая', 'июня', 'июля', 'августа', 'сентября', 'октября', 'ноября', 'декабря'],
      'uz': ['yanvar', 'fevral', 'mart', 'aprel', 'may', 'iyun', 'iyul', 'avgust', 'sentabr', 'oktabr', 'noyabr', 'dekabr'],
      'en': ['January', 'February', 'March', 'April', 'May', 'June', 'July', 'August', 'September', 'October', 'November', 'December']}
TXT = {  # {d} = the date
    'ice': {'ru': '{d} на отдельных участках дорог ожидается гололедица', 'uz': '{d} ayrim yo‘l uchastkalarida yaxmalak kutilmoqda', 'en': '{d} icy patches are expected on some roads'},
    'fog': {'ru': '{d} ожидается туман с ухудшением видимости', 'uz': '{d} tuman va ko‘rish masofasining yomonlashuvi kutilmoqda', 'en': '{d} fog and reduced visibility are expected'}}
WHERE = {'ru': 'Где и когда:', 'uz': 'Qayerda va qachon:', 'en': 'Where and when:'}
HEAD = {'ice': {'ru': 'ГОЛОЛЕДИЦА', 'uz': 'YAXMALAK', 'en': 'BLACK ICE'}, 'fog': {'ru': 'ТУМАН', 'uz': 'TUMAN', 'en': 'FOG'}}
SRC = {'ru': 'Прогноз ECMWF · Open-Meteo', 'uz': 'Prognoz ECMWF · Open-Meteo', 'en': 'Forecast ECMWF · Open-Meteo'}
QUERY = {'ice': ['icy road winter', 'black ice road', 'frozen road frost', 'icy street winter', 'frost covered asphalt', 'winter road ice snow'],
         'fog': ['fog road', 'foggy morning road', 'fog city street', 'mist landscape road', 'foggy highway', 'fog trees road']}


def fetch(day):
    """ECMWF IFS (hourly) at the 14 region centres for the local day: ice = freezing rain/drizzle, or rain/wet snow at -3..+0.5 C; fog = fog codes or visibility < 1 km."""
    lat = ','.join(f"{a['c'][1]:.3f}" for a in G); lon = ','.join(f"{a['c'][0]:.3f}" for a in G)
    r = requests.get('https://api.open-meteo.com/v1/forecast', params=dict(latitude=lat, longitude=lon, hourly='temperature_2m,precipitation,weather_code,visibility', models='ecmwf_ifs025',
                                                                           timezone='Asia/Tashkent', forecast_days=3), timeout=90)
    r.raise_for_status(); J = r.json(); J = J if isinstance(J, list) else [J]
    ice, fog = [], []
    for a, j in zip(G, J):
        h = j['hourly']; ix = [k for k, t in enumerate(h['time']) if t.startswith(day)]
        g = lambda key, k: h[key][k] if h[key][k] is not None else math.nan
        ih = [k for k in ix if g('weather_code', k) in (56, 57, 66, 67) or (g('precipitation', k) >= 0.1 and -3 <= g('temperature_2m', k) <= 0.5)]
        fh = [k for k in ix if g('weather_code', k) in (45, 48) or g('visibility', k) < 1000]
        if ih: ice.append((a['name'], h['time'][ih[0]][11:16], h['time'][ih[-1]][11:16]))
        if len(fh) >= 2: fog.append((a['name'], h['time'][fh[0]][11:16], h['time'][fh[-1]][11:16]))
    return ice, fog


def photo(kind, day):
    """The day's background: a Commons image picked by the date (so it changes daily); a drawn backdrop when offline."""
    seed = int(hashlib.md5(f'{kind}{day}'.encode()).hexdigest(), 16)
    if not FIX:
        try:
            hd = {'User-Agent': 'osmon-obhavo/1.0 (weather channel)'}
            r = requests.get('https://commons.wikimedia.org/w/api.php', params=dict(action='query', format='json', generator='search', gsrsearch=f'{QUERY[kind][seed % len(QUERY[kind])]} filetype:bitmap',
                                                                                    gsrnamespace=6, gsrlimit=30, prop='imageinfo', iiprop='url|size|mime', iiurlwidth=1600), timeout=40, headers=hd)
            P = [v['imageinfo'][0] for v in r.json().get('query', {}).get('pages', {}).values() if v.get('imageinfo') and v['imageinfo'][0].get('mime') in ('image/jpeg', 'image/png')
                 and v['imageinfo'][0]['width'] >= 1400 and v['imageinfo'][0]['height'] >= 900 and v['imageinfo'][0].get('thumburl')]
            P.sort(key=lambda p: p['thumburl'])
            if P:
                im = Image.open(io.BytesIO(requests.get(P[(seed >> 8) % len(P)]['thumburl'], timeout=60, headers=hd).content)).convert('RGB')
                s = max(W / im.width, H / im.height); im = im.resize((int(im.width * s) + 1, int(im.height * s) + 1), Image.LANCZOS)
                x0 = (im.width - W) // 2; y0 = (im.height - H) // 2
                return im.crop((x0, y0, x0 + W, y0 + H))
        except Exception as e: print('photo', e, flush=True)
    rng = np.random.default_rng(seed % 2**32); yy = np.linspace(0, 1, H)[:, None]
    base = np.array([34, 52, 78] if kind == 'ice' else [92, 104, 116], float)
    a = base[None, None, :] * (0.55 + 0.6 * (1 - yy))[:, :, None] * np.ones((1, W, 1))
    n = Image.fromarray(np.uint8(np.clip(rng.normal(128, 40, (H // 8, W // 8)), 0, 255))).resize((W, H), Image.BICUBIC).filter(ImageFilter.GaussianBlur(40))
    a = a + (np.asarray(n, float)[:, :, None] - 128) * 0.35
    return Image.fromarray(np.uint8(np.clip(a, 0, 255)))


def grade(im):
    """Darken and soften the photo so the text reads; darker at the top and bottom."""
    im = im.filter(ImageFilter.GaussianBlur(2.2)); a = np.asarray(im, float) * 0.42
    yy = np.linspace(0, 1, H)[:, None, None]; a *= (0.75 + 0.25 * np.minimum(1, np.minimum(yy, 1 - yy) * 4)); a[:, :, 2] *= 1.07
    return Image.fromarray(np.uint8(np.clip(a, 0, 255)))


def wrap(d, text, font, w):
    out, cur = [], ''
    for wd in text.split():
        t = (cur + ' ' + wd).strip()
        if d.textlength(t, font=font) <= w: cur = t
        else: out.append(cur); cur = wd
    return out + [cur]


def mark(d, cx, cy, r, col=(255, 255, 255)):
    for k, rr in enumerate((r * 0.46, r * 0.73, r)):
        d.arc((cx - rr, cy - rr, cx + rr, cy + rr), 30 + k * 12, 330 - k * 6, fill=col + (235,), width=max(3, int(r / 9)))
    d.ellipse((cx - r * 0.13, cy - r * 0.13, cx + r * 0.13, cy + r * 0.13), fill=(240, 138, 36, 255))


def pill(d, x, y, w, h, label, handle, accent):
    d.rounded_rectangle((x, y, x + w, y + h), h // 2, fill=(255, 255, 255, 30), outline=accent + (200,), width=3)
    d.ellipse((x + 24, y + h / 2 - 9, x + 42, y + h / 2 + 9), fill=accent + (255,))
    d.text((x + 64, y + h / 2 - 20), label, font=F('Bold', 20), fill=(190, 205, 225, 255), anchor='lm')
    d.text((x + 64, y + h / 2 + 12), handle, font=F('Bold', 32), fill=(255, 255, 255, 255), anchor='lm')


def slide(bg, lang, kind, date_line, places, idx, n, t):
    """One slide: story progress bars, brand, headline + sentence, regions with hours, bot/channel pills."""
    im = bg.copy().convert('RGBA'); ov = Image.new('RGBA', (W, H), (0, 0, 0, 0)); d = ImageDraw.Draw(ov)
    gap = 12; bw = (W - 80 - gap * (n - 1)) / n
    for k in range(n):
        x = 40 + k * (bw + gap); d.rounded_rectangle((x, 44, x + bw, 52), 4, fill=(255, 255, 255, 70))
        f = 1 if k < idx else (t if k == idx else 0)
        if f > 0: d.rounded_rectangle((x, 44, x + max(8, bw * f), 52), 4, fill=(255, 255, 255, 235))
    mark(d, 92, 124, 34); d.text((146, 124), 'osmon ob-havo', font=F('Bold', 38), fill=(255, 255, 255, 255), anchor='lm')
    d.text((W - 48, 124), '@osmon_obhavo', font=F('Medium', 28), fill=(200, 215, 235, 255), anchor='rm')
    col = (255, 196, 120) if kind == 'ice' else (190, 214, 240)
    d.text((W / 2, 600), HEAD[kind][lang], font=F('Bold', 92), fill=col + (255,), anchor='mm')
    d.rounded_rectangle((W / 2 - 70, 666, W / 2 + 70, 674), 4, fill=(240, 138, 36, 255))
    f2 = F('SemiBold', 54); y = 760
    for ln in wrap(d, TXT[kind][lang].format(d=date_line), f2, W - 190):
        d.text((W / 2, y), ln, font=f2, fill=(255, 255, 255, 255), anchor='mm'); y += 76
    y += 40
    d.text((W / 2, y), WHERE[lang], font=F('Bold', 34), fill=col + (255,), anchor='mm'); y += 58
    for nm, a, z in places[:8]:
        d.text((W / 2, y), f'{nm.get(lang) or nm["en"]}  ·  {a}–{z}', font=F('Medium', 36), fill=(235, 242, 250, 255), anchor='mm'); y += 54
    pill(d, 60, H - 250, 440, 92, {'ru': 'КАНАЛ', 'uz': 'KANAL', 'en': 'CHANNEL'}[lang], '@osmon_obhavo', (255, 179, 71))
    pill(d, 520, H - 250, 500, 92, {'ru': 'БОТ', 'uz': 'BOT', 'en': 'BOT'}[lang], '@ObHavo_ECMWF_bot', (127, 184, 255))
    d.text((W / 2, H - 120), SRC[lang], font=F('Medium', 26), fill=(150, 170, 195, 255), anchor='mm')
    return Image.alpha_composite(im, ov).convert('RGB')


def smooth(x): return x * x * (3 - 2 * x)


def main():
    now = dt.datetime.now(dt.timezone.utc).replace(tzinfo=None) + dt.timedelta(hours=5); tom = (now + dt.timedelta(days=1)).date(); day = tom.isoformat()
    if FIX:
        nm = lambda a, b, c: {'ru': a, 'uz': b, 'en': c}
        ice = [(nm('Ташкентская обл.', 'Toshkent viloyati', 'Tashkent Region'), '03:00', '09:00'), (nm('Самаркандская обл.', 'Samarqand viloyati', 'Samarkand Region'), '04:00', '08:00')]
        fog = [(nm('Ферганская обл.', 'Farg‘ona viloyati', 'Fergana Region'), '00:00', '10:00')]
    else:
        ice, fog = fetch(day)
    hz = [(k, v) for k, v in (('ice', ice), ('fog', fog)) if v]
    print('ice', [p[0]['ru'] for p in ice], 'fog', [p[0]['ru'] for p in fog], flush=True)
    if not hz:
        print('no hazards tomorrow'); json.dump(dict(day=day, none=True), open(OUT / 'hz.json', 'w')); return
    tmp = OUT / 'tmp'
    for lang in ('uz', 'ru', 'en'):
        shutil.rmtree(tmp, ignore_errors=True); tmp.mkdir()
        if lang == 'en': dl = f"{WD['en'][tom.weekday()]}, {MO['en'][tom.month - 1]} {tom.day}:"
        elif lang == 'uz': dl = f"{tom.day}-{MO['uz'][tom.month - 1]}, {WD['uz'][tom.weekday()]} kuni"
        else: dl = f"{tom.day} {MO['ru'][tom.month - 1]} ({WD['ru'][tom.weekday()]})"
        n = 0
        for i, (kind, pl) in enumerate(hz):
            bg = grade(photo(kind, day))
            for k in range(FPS * SEC):
                s = slide(bg, lang, kind, dl, pl, i, len(hz), k / (FPS * SEC))
                if k < 8 and i == 0: s = Image.blend(Image.new('RGB', (W, H), (0, 0, 0)), s, smooth(k / 8))
                s.save(tmp / f'f{n:05d}.jpg', quality=92); n += 1
        subprocess.run(['ffmpeg', '-y', '-loglevel', 'error', '-framerate', str(FPS), '-i', str(tmp / 'f%05d.jpg'), '-i', str(MUSIC), '-af', f'afade=t=in:d=1,afade=t=out:st={max(0, n / FPS - 1.5):.2f}:d=1.5', '-t', f'{n / FPS:.2f}', '-c:v', 'libx264', '-preset', 'veryfast',
                        '-crf', '23', '-pix_fmt', 'yuv420p', '-r', str(FPS), '-c:a', 'aac', '-b:a', '128k', '-shortest', '-movflags', '+faststart', str(OUT / f'hz_{lang}.mp4')], check=True)
        if FIX: Image.open(tmp / f'f{n // 4:05d}.jpg').save(OUT / f'hz_{lang}.jpg')
    shutil.rmtree(tmp, ignore_errors=True)
    nms = lambda L: {k: [p[0].get(k) or p[0]['en'] for p in L] for k in ('uz', 'ru', 'en')}
    json.dump(dict(day=day, ice=nms(ice), fog=nms(fog), duration=len(hz) * SEC, made=dt.datetime.now(dt.timezone.utc).replace(tzinfo=None).isoformat()), open(OUT / 'hz.json', 'w'), ensure_ascii=False)
    print('done', flush=True)


main()
