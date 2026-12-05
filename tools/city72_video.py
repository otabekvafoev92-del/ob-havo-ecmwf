"""A vertical (1080×1920) video of the next 72 hours of a chosen place, hour by hour, for Telegram / Stories / Reels.
Every hour shows: the date, the weekday, the local time of the place, its name, the temperature and the «feels like», the weather with its icon,
the chance and the amount of rain or snow, the wind speed and direction, the humidity and the pressure. The numbers glide from one hour to the next,
the start of every new day is marked on a 72-hour timeline and with a banner. About 40 seconds; a silent audio track keeps Telegram from showing it as a GIF.
Data: Open-Meteo (ECMWF IFS 0.25°), the place's own time zone.
Usage: python tools/city72_video.py out.mp4 --lat 41.31 --lon 69.28 --name Toshkent --lang uz [--fixture f.json]"""
import sys, os, json, math, argparse, subprocess, datetime as dt, multiprocessing as mp
import numpy as np
from PIL import Image, ImageDraw, ImageFont, ImageFilter

W, H, FPS = 1080, 1920, 30
HOLD = 15  # frames per hour: 0.5 s → 72 h = 36 s, plus the intro and the end card
FD = '/usr/share/fonts/opentype/inter/'
def F(w, s):
    for p in (f'{FD}Inter-{w}.otf', f'/usr/share/fonts/truetype/inter/Inter-{w}.ttf', '/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf'):
        if os.path.exists(p): return ImageFont.truetype(p, s)
    return ImageFont.load_default()

TX = {
    'ru': dict(title='72 часа по часам', feels='Ощущается', rain='Осадки', wind='Ветер', hum='Влажность', pres='Давление', ms='м/с', mm='мм', hpa='гПа', day='Новый день', now='Старт',
               wd=['понедельник', 'вторник', 'среда', 'четверг', 'пятница', 'суббота', 'воскресенье'], wds=['Пн', 'Вт', 'Ср', 'Чт', 'Пт', 'Сб', 'Вс'],
               mon=['января', 'февраля', 'марта', 'апреля', 'мая', 'июня', 'июля', 'августа', 'сентября', 'октября', 'ноября', 'декабря'], tz='местное время',
               dirs=['С', 'СВ', 'В', 'ЮВ', 'Ю', 'ЮЗ', 'З', 'СЗ'], end1='Прогноз на неделю и месяц', end2='Telegram-бот: @ObHavo_ECMWF_bot', src='ECMWF IFS · Open-Meteo', hour='час', of='из'),
    'uz': dict(title='72 soat, soatma-soat', feels='Seziladi', rain='Yog‘in', wind='Shamol', hum='Namlik', pres='Bosim', ms='m/s', mm='mm', hpa='gPa', day='Yangi kun', now='Boshlanish',
               wd=['dushanba', 'seshanba', 'chorshanba', 'payshanba', 'juma', 'shanba', 'yakshanba'], wds=['Du', 'Se', 'Ch', 'Pa', 'Ju', 'Sh', 'Ya'],
               mon=['yanvar', 'fevral', 'mart', 'aprel', 'may', 'iyun', 'iyul', 'avgust', 'sentabr', 'oktabr', 'noyabr', 'dekabr'], tz='mahalliy vaqt',
               dirs=['Sh', 'ShQ', 'Q', 'JQ', 'J', 'JG‘', 'G‘', 'ShG‘'], end1='Hafta va oy prognozi', end2='Telegram-bot: @ObHavo_ECMWF_bot', src='ECMWF IFS · Open-Meteo', hour='soat', of='/'),
    'en': dict(title='72 hours, hour by hour', feels='Feels like', rain='Precipitation', wind='Wind', hum='Humidity', pres='Pressure', ms='m/s', mm='mm', hpa='hPa', day='New day', now='Start',
               wd=['Monday', 'Tuesday', 'Wednesday', 'Thursday', 'Friday', 'Saturday', 'Sunday'], wds=['Mon', 'Tue', 'Wed', 'Thu', 'Fri', 'Sat', 'Sun'],
               mon=['January', 'February', 'March', 'April', 'May', 'June', 'July', 'August', 'September', 'October', 'November', 'December'], tz='local time',
               dirs=['N', 'NE', 'E', 'SE', 'S', 'SW', 'W', 'NW'], end1='Weekly and monthly outlook', end2='Telegram bot: @ObHavo_ECMWF_bot', src='ECMWF IFS · Open-Meteo', hour='hour', of='of'),
}
WMO = {  # code → (kind, ru, uz, en)
    0: ('clear', 'Ясно', 'Ochiq', 'Clear'), 1: ('clear', 'Преимущественно ясно', 'Asosan ochiq', 'Mostly clear'), 2: ('part', 'Переменная облачность', 'O‘zgaruvchan bulutli', 'Partly cloudy'),
    3: ('cloud', 'Пасмурно', 'Bulutli', 'Overcast'), 45: ('fog', 'Туман', 'Tuman', 'Fog'), 48: ('fog', 'Изморозь, туман', 'Qirov, tuman', 'Rime fog'),
    51: ('rain', 'Морось', 'Mayda yomg‘ir', 'Light drizzle'), 53: ('rain', 'Морось', 'Mayda yomg‘ir', 'Drizzle'), 55: ('rain', 'Сильная морось', 'Kuchli mayda yomg‘ir', 'Heavy drizzle'),
    56: ('rain', 'Ледяная морось', 'Muzlovchi yomg‘ir', 'Freezing drizzle'), 57: ('rain', 'Ледяная морось', 'Muzlovchi yomg‘ir', 'Freezing drizzle'),
    61: ('rain', 'Небольшой дождь', 'Yengil yomg‘ir', 'Light rain'), 63: ('rain', 'Дождь', 'Yomg‘ir', 'Rain'), 65: ('rain', 'Сильный дождь', 'Kuchli yomg‘ir', 'Heavy rain'),
    66: ('rain', 'Ледяной дождь', 'Muzlovchi yomg‘ir', 'Freezing rain'), 67: ('rain', 'Ледяной дождь', 'Muzlovchi yomg‘ir', 'Freezing rain'),
    71: ('snow', 'Небольшой снег', 'Yengil qor', 'Light snow'), 73: ('snow', 'Снег', 'Qor', 'Snow'), 75: ('snow', 'Сильный снег', 'Kuchli qor', 'Heavy snow'), 77: ('snow', 'Снежные зёрна', 'Qor donalari', 'Snow grains'),
    80: ('rain', 'Ливень', 'Jala', 'Rain showers'), 81: ('rain', 'Ливень', 'Jala', 'Rain showers'), 82: ('rain', 'Сильный ливень', 'Kuchli jala', 'Violent showers'),
    85: ('snow', 'Снегопад', 'Qor yog‘ishi', 'Snow showers'), 86: ('snow', 'Сильный снегопад', 'Kuchli qor yog‘ishi', 'Heavy snow showers'),
    95: ('storm', 'Гроза', 'Momaqaldiroq', 'Thunderstorm'), 96: ('storm', 'Гроза с градом', 'Do‘l bilan momaqaldiroq', 'Thunderstorm, hail'), 99: ('storm', 'Гроза с градом', 'Do‘l bilan momaqaldiroq', 'Thunderstorm, hail')}
for _l, _d, _n in (('uz', 'Kunduz', 'Tun'), ('ru', 'День', 'Ночь'), ('en', 'Day', 'Night')): TX[_l]['dw'] = _d; TX[_l]['nw'] = _n
PAL = {'clear': ((46, 112, 196), (128, 182, 232)), 'part': ((62, 108, 168), (136, 174, 212)), 'cloud': ((78, 94, 120), (140, 154, 172)), 'fog': ((108, 120, 132), (164, 174, 182)),
       'rain': ((44, 62, 90), (94, 114, 138)), 'snow': ((92, 114, 144), (180, 196, 212)), 'storm': ((34, 40, 64), (84, 86, 112))}
TRI = lambda k: ' · '.join(TX[l][k] for l in ('uz', 'ru', 'en'))
NAVY, INK, ORANGE = (42, 58, 82), (27, 42, 65), (233, 167, 121)


def lerp(a, b, t): return a + (b - a) * t
def smooth(t): return t * t * (3 - 2 * t)
import warnings; warnings.filterwarnings('ignore')
def mix(c1, c2, t): return tuple(int(lerp(a, b, t)) for a, b in zip(c1, c2))


def fetch(lat, lon):
    import requests
    base = dict(latitude=f'{lat:.3f}', longitude=f'{lon:.3f}', timezone='auto', forecast_days=4, wind_speed_unit='ms')
    v = 'temperature_2m,apparent_temperature,relative_humidity_2m,pressure_msl,precipitation,weather_code,wind_speed_10m,wind_direction_10m,is_day,cloud_cover'
    a = requests.get('https://api.open-meteo.com/v1/forecast', params=dict(base, hourly=v, models='ecmwf_ifs025'), timeout=60); a.raise_for_status(); A = a.json()
    try:
        b = requests.get('https://api.open-meteo.com/v1/forecast', params=dict(base, hourly='precipitation_probability'), timeout=60); b.raise_for_status(); A['hourly']['precipitation_probability'] = b.json()['hourly'].get('precipitation_probability')
    except Exception as e: print('no probability', e, flush=True)
    return A


def prepare(J, midnight=False):
    h = J['hourly']; T = h['time']; n = len(T); loc_now = dt.datetime.utcnow() + dt.timedelta(seconds=J.get('utc_offset_seconds', 0))
    k0 = next((k for k, t in enumerate(T) if dt.datetime.fromisoformat(t) >= loc_now.replace(minute=0, second=0, microsecond=0)), 0); k0 = next((k for k, t in enumerate(T) if t.endswith('T00:00')), 0) if midnight else k0; k0 = min(k0, n - 72)
    sl = lambda key, d=0.0: np.array([d if x is None else x for x in (h.get(key) or [None] * n)[k0:k0 + 72]], float)
    prob = h.get('precipitation_probability'); pr = None if not prob else sl('precipitation_probability', -1.0)
    return dict(t=[dt.datetime.fromisoformat(x) for x in T[k0:k0 + 72]], T=sl('temperature_2m'), A=sl('apparent_temperature'), RH=sl('relative_humidity_2m'), P=sl('pressure_msl', 1013.0),
                R=sl('precipitation'), code=[int(x) for x in sl('weather_code')], WS=sl('wind_speed_10m'), WD=sl('wind_direction_10m'), day=sl('is_day', 1.0), cl=sl('cloud_cover'), prob=pr)


# ---- icons (drawn at 3× and shrunk: smooth edges) ----
def icon(kind, night, size):
    S = size * 3; im = Image.new('RGBA', (S, S), (0, 0, 0, 0)); d = ImageDraw.Draw(im); c = S // 2
    sun = (255, 196, 61, 255); moon = (236, 238, 248, 255); cl = (246, 249, 253, 255); cl2 = (196, 208, 226, 255); rain = (88, 170, 255, 255)
    def cloud(cx, cy, k, col=cl):
        for dx, dy, r in ((-0.22, 0.05, 0.2), (0.0, -0.08, 0.27), (0.24, 0.05, 0.18)): d.ellipse((cx + dx * k - r * k, cy + dy * k - r * k, cx + dx * k + r * k, cy + dy * k + r * k), fill=col)
        d.rounded_rectangle((cx - 0.42 * k, cy + 0.05 * k, cx + 0.42 * k, cy + 0.25 * k), radius=int(0.1 * k), fill=col)
    def sunmoon(cx, cy, r):
        if night:
            d.ellipse((cx - r, cy - r, cx + r, cy + r), fill=moon); d.ellipse((cx - r * 0.35, cy - r * 1.1, cx + r * 1.45, cy + r * 0.7), fill=(0, 0, 0, 0)); return
        for i in range(12):
            a = i * math.pi / 6; d.line((cx + math.cos(a) * r * 1.35, cy + math.sin(a) * r * 1.35, cx + math.cos(a) * r * 1.8, cy + math.sin(a) * r * 1.8), fill=sun, width=int(r * 0.2))
        d.ellipse((cx - r, cy - r, cx + r, cy + r), fill=sun)
    if kind == 'clear': sunmoon(c, c, S * 0.2)
    elif kind == 'part': sunmoon(c - S * 0.14, c - S * 0.12, S * 0.15); cloud(c + S * 0.06, c + S * 0.1, S * 0.62)
    elif kind == 'cloud': cloud(c - S * 0.08, c - S * 0.04, S * 0.55, cl2); cloud(c + S * 0.06, c + S * 0.08, S * 0.66)
    elif kind == 'fog':
        cloud(c, c - S * 0.12, S * 0.55)
        for i in range(3): d.rounded_rectangle((c - S * 0.32 + i * S * 0.04, c + S * 0.14 + i * S * 0.11, c + S * 0.32 - i * S * 0.04, c + S * 0.19 + i * S * 0.11), radius=S // 60, fill=cl2)
    else:
        cloud(c, c - S * 0.12, S * 0.62, cl2 if kind != 'snow' else cl)
        if kind == 'rain':
            for i in range(4): x = c - S * 0.22 + i * S * 0.15; d.line((x + S * 0.04, c + S * 0.2, x - S * 0.02, c + S * 0.34), fill=rain, width=int(S * 0.035))
        elif kind == 'snow':
            for i in range(4):
                x = c - S * 0.21 + i * S * 0.14; y = c + S * 0.28 - (i % 2) * S * 0.05; r = S * 0.03
                d.ellipse((x - r, y - r, x + r, y + r), fill=(255, 255, 255, 255)); d.line((x - r * 1.8, y, x + r * 1.8, y), fill=(255, 255, 255, 255), width=int(S * 0.012)); d.line((x, y - r * 1.8, x, y + r * 1.8), fill=(255, 255, 255, 255), width=int(S * 0.012))
        elif kind == 'storm':
            d.polygon([(c + S * 0.02, c + S * 0.12), (c - S * 0.1, c + S * 0.3), (c - S * 0.01, c + S * 0.3), (c - S * 0.06, c + S * 0.46), (c + S * 0.12, c + S * 0.24), (c + S * 0.03, c + S * 0.24)], fill=sun)
    return im.resize((size, size), Image.LANCZOS)


def arrow(deg, size, col):  # the wind arrow points where the wind blows to
    S = size * 3; im = Image.new('RGBA', (S, S), (0, 0, 0, 0)); d = ImageDraw.Draw(im); c = S / 2; a = math.radians(deg + 180)
    ux, uy = math.sin(a), -math.cos(a); px, py = -uy, ux
    pts = [(c + ux * S * 0.42, c + uy * S * 0.42), (c - ux * S * 0.3 + px * S * 0.26, c - uy * S * 0.3 + py * S * 0.26), (c - ux * S * 0.12, c - uy * S * 0.12), (c - ux * S * 0.3 - px * S * 0.26, c - uy * S * 0.3 - py * S * 0.26)]
    d.polygon(pts, fill=col); return im.resize((size, size), Image.LANCZOS)


class Ctx: pass
C = Ctx()


def txt(d, xy, s, font, fill, anchor='la', shadow=False):
    if shadow: d.text((xy[0] + 2, xy[1] + 3), s, font=font, fill=(0, 0, 0, 70), anchor=anchor)
    d.text(xy, s, font=font, fill=fill, anchor=anchor)


def fit(s, w, size, weight='Bold', min_=28):
    while size > min_ and F(weight, size).getlength(s) > w: size -= 2
    return F(weight, size)


def at(h):  # a smooth value of the hour h (float): stays on the hour for the first part, then glides to the next
    i = min(71, int(h)); a = h - i; s = smooth(min(1.0, max(0.0, (a - 0.35) / 0.65))); j = min(71, i + 1); return i, j, s


RS = np.random.RandomState(7)
RAIN = RS.rand(160, 4); SNOW = RS.rand(110, 5); STAR = RS.rand(70, 3); CLD = RS.rand(7, 4)


def weather_layer(f, k0, k1, s, dayf):  # rain, snow, clouds, fog, stars and the sun's glow, soft and slow: behind everything
    lay = Image.new('RGBA', (W, H), (0, 0, 0, 0)); d = ImageDraw.Draw(lay); t = f / FPS; wts = {}
    for kk, w in ((k0, 1 - s), (k1, s)): wts[kk] = wts.get(kk, 0) + w
    cl = (255, 255, 255) if dayf > 0.5 else (150, 165, 190)
    for kk, w in wts.items():
        if w < 0.03: continue
        if kk in ('cloud', 'part', 'rain', 'snow', 'storm', 'fog'):
            dens = {'part': 0.5, 'cloud': 1.0, 'rain': 1.0, 'snow': 0.9, 'storm': 1.1, 'fog': 0.6}[kk]
            for q in range(7):
                x = (CLD[q, 0] * (W + 900) + t * (14 + 22 * CLD[q, 3])) % (W + 900) - 450; y = 170 + CLD[q, 1] * 420; wd = 380 + CLD[q, 2] * 420
                d.ellipse((x - wd / 2, y - wd * 0.14, x + wd / 2, y + wd * 0.14), fill=cl + (int(46 * w * dens),)); d.ellipse((x - wd * 0.28, y - wd * 0.22, x + wd * 0.2, y + wd * 0.06), fill=cl + (int(40 * w * dens),))
        if kk == 'fog':
            for q in range(5):
                x = (q * 330 + t * 18) % (W + 700) - 350; y = 560 + q * 230; d.ellipse((x - 480, y - 70, x + 480, y + 70), fill=(235, 240, 245, int(38 * w)))
        if kk in ('rain', 'storm'):
            n = 160 if kk == 'storm' else 110
            for q in range(n):
                sp = 1500 + 900 * RAIN[q, 2]; y = (RAIN[q, 1] * (H + 300) + t * sp) % (H + 300) - 150; x = RAIN[q, 0] * (W + 300) - 150 + y * 0.2; ln = 38 + 40 * RAIN[q, 3]
                d.line((x, y, x - ln * 0.2, y - ln), fill=(205, 225, 255, int(120 * w)), width=3)
        if kk == 'snow':
            for q in range(110):
                sp = 90 + 110 * SNOW[q, 2]; y = (SNOW[q, 1] * (H + 100) + t * sp) % (H + 100) - 50; x = SNOW[q, 0] * W + 36 * math.sin(t * (0.6 + SNOW[q, 3]) + SNOW[q, 4] * 6); r = 3 + 6 * SNOW[q, 3]
                d.ellipse((x - r, y - r, x + r, y + r), fill=(255, 255, 255, int(170 * w)))
        if kk in ('clear', 'part'):
            if dayf > 0.5:
                for q in range(9): r = 70 + q * 46; d.ellipse((880 - r, 330 - r, 880 + r, 330 + r), fill=(255, 236, 170, int(11 * w * dayf)))
            else:
                for q in range(70):
                    tw = 0.5 + 0.5 * math.sin(t * (1 + 2 * STAR[q, 2]) + q); r = 1.5 + 2.2 * STAR[q, 2]; x = STAR[q, 0] * W; y = 160 + STAR[q, 1] * 380
                    d.ellipse((x - r, y - r, x + r, y + r), fill=(255, 255, 240, int(200 * w * tw * (1 - dayf))))
        if kk == 'storm' and (int(t * 3.3) % 11 == 0): d.rectangle((0, 0, W, H), fill=(255, 255, 255, int(40 * w)))
    return lay


def frame(f):
    X, D, L = C.X, C.D, C.lang; h = max(0.0, (f - C.intro) / HOLD); h = min(h, 71.999); i, j, s = at(h)
    v = lambda arr: lerp(arr[i], arr[j], s)
    dayf = v(D['day']); K0 = WMO.get(D['code'][i], WMO[3])[0]; K1 = WMO.get(D['code'][j], WMO[3])[0]
    top = mix(PAL[K0][0], PAL[K1][0], s); bot = mix(PAL[K0][1], PAL[K1][1], s); nt = (8, 14, 32)
    top = mix(mix(top, nt, 0.78), top, dayf); bot = mix(mix(bot, (22, 34, 62), 0.74), bot, dayf)
    g = np.linspace(0, 1, H)[:, None, None]; arr = (np.array(top) * (1 - g) + np.array(bot) * g).astype(np.uint8); im = Image.fromarray(np.repeat(arr, W, axis=1))
    im = im.convert('RGBA'); im.alpha_composite(weather_layer(f, K0, K1, s, dayf))
    im = im.convert('RGBA'); d = ImageDraw.Draw(im)
    # header: the place
    d.rectangle((0, 0, W, 150), fill=NAVY + (255,)); d.ellipse((34, 50, 82, 98), outline=(255, 255, 255), width=5); d.ellipse((50, 66, 66, 82), fill=ORANGE)
    txt(d, (100, 74), 'osmon', F('Bold', 40), (255, 255, 255), 'lm')
    nm = C.name; txt(d, (W - 40, 56), nm, fit(nm, 640, 60), (255, 255, 255), 'rm'); txt(d, (W - 40, 112), f"{C.title} · {C.coord}", fit(f"{C.title} · {C.coord}", 760, 30, 'Medium', 20), (169, 189, 214), 'rm')
    # the date, the weekday and the local time
    t0 = D['t'][i]; t1 = D['t'][j]; ts = [t0, t1]
    TRI_ = C.lang == 'tri'
    def datelines(t):  # one line per language: weekday · date
        if not TRI_: return [(X['wd'][t.weekday()].capitalize(), f"{t.day} {X['mon'][t.month - 1]}")]
        return [(TX[l]['wd'][t.weekday()].capitalize(), f"{t.day} {TX[l]['mon'][t.month - 1]}") for l in ('uz', 'ru', 'en')]
    def timeblock(t, alpha, dy):
        layer = Image.new('RGBA', (W, 330), (0, 0, 0, 0)); ld = ImageDraw.Draw(layer)
        if not TRI_:
            wdn, dts = datelines(t)[0]; txt(ld, (56, 50 + dy), wdn, fit(wdn, 440, 76, 'ExtraBold', 40), (255, 255, 255, 255), 'lm', True); txt(ld, (56, 140 + dy), dts, F('SemiBold', 52), (255, 226, 190, 255), 'lm', True)
        else:
            for q, (wdn, dts) in enumerate(datelines(t)):
                ln = f'{wdn}, {dts}'; txt(ld, (56, 52 + q * 56 + dy), ln, fit(ln, 415, 42 if q else 46, 'ExtraBold' if q == 0 else 'SemiBold', 22), (255, 255, 255, 255) if q == 0 else (255, 226, 190, 255), 'lm', True)
        txt(ld, (W - 56, 80 + dy), f'{t:%H}:00', F('Black', 170), (255, 255, 255, 255), 'rm', True)
        txt(ld, (W - 56, 188 + dy), TRI('tz') if TRI_ else X['tz'], fit(TRI('tz') if TRI_ else X['tz'], 520, 30, 'Medium', 18), (225, 235, 248, 255), 'rm')
        layer.putalpha(layer.getchannel('A').point(lambda p: int(p * alpha))); return layer
    if t0.date() == t1.date() and t0.hour == t1.hour: im.alpha_composite(timeblock(t0, 1.0, 0), (0, 165))
    else:
        im.alpha_composite(timeblock(t0, max(0.0, 1 - 2 * s), int(-20 * s)), (0, 165)); im.alpha_composite(timeblock(t1, max(0.0, 2 * s - 1), int(20 * (1 - s))), (0, 165))
    # the hero: the icon, the temperature, the weather
    dkey = [t0.date(), t1.date()]; dm = lambda dd: (max(D['T'][k] for k in range(72) if D['t'][k].date() == dd), min(D['T'][k] for k in range(72) if D['t'][k].date() == dd))
    dmx = lerp(dm(dkey[0])[0], dm(dkey[1])[0], s); dmn = lerp(dm(dkey[0])[1], dm(dkey[1])[1], s); sg0 = lambda x: f'{"+" if round(x) > 0 else "−" if round(x) < 0 else ""}{abs(round(x))}°'
    for q, (icn, lab, val) in enumerate(((icon('clear', False, 76), TRI('dw') if False else ' · '.join(TX[l_]['dw'] for l_ in (('uz', 'ru', 'en') if TRI_ else (L,))), dmx), (icon('clear', True, 76), ' · '.join(TX[l_]['nw'] for l_ in (('uz', 'ru', 'en') if TRI_ else (L,))), dmn))):
        px0 = 40 + q * 516; d.rounded_rectangle((px0, 392, px0 + 484, 500), radius=36, fill=(16, 30, 58, 130)); im.alpha_composite(icn, (px0 + 16, 408)); d = ImageDraw.Draw(im)
        txt(d, (px0 + 108, 430), lab, fit(lab, 360, 30, 'SemiBold', 18), (226, 236, 250), 'lm'); txt(d, (px0 + 108, 472), sg0(val), F('ExtraBold', 52), (255, 255, 255), 'lm')
    code0, code1 = D['code'][i], D['code'][j]; k0 = WMO.get(code0, WMO[3])[0]; k1 = WMO.get(code1, WMO[3])[0]
    n0 = D['day'][i] < 0.5; n1 = D['day'][j] < 0.5; sz = 330
    d.rounded_rectangle((40, 520, W - 40, 1040 if TRI_ else 1010), radius=48, fill=(16, 30, 58, 120))
    a0 = icon(k0, n0, sz); im.alpha_composite(Image.blend(Image.new('RGBA', a0.size, (0, 0, 0, 0)), a0, 1.0 if (k0, n0) == (k1, n1) else 1 - s), (70, 560))
    if (k0, n0) != (k1, n1): a1 = icon(k1, n1, sz); a1.putalpha(a1.getchannel('A').point(lambda p: int(p * s))); a0b = a0.copy(); a0b.putalpha(a0.getchannel('A').point(lambda p: int(p * (1 - s)))); im.alpha_composite(a1, (70, 560))
    d = ImageDraw.Draw(im); T = v(D['T']); Ap = v(D['A']); sg = lambda x: f'{"+" if round(x) > 0 else "−" if round(x) < 0 else ""}{abs(round(x))}°'
    txt(d, (W - 70, 720), sg(T), F('Black', 260), (255, 255, 255), 'rm', True)
    fl = f"{TRI('feels') if TRI_ else X['feels']} {sg(Ap)}"; txt(d, (W - 70, 860 if TRI_ else 880), fl, fit(fl, 620, 54 if not TRI_ else 40, 'SemiBold', 26), (255, 236, 210), 'rm', True)
    def cond(code, alpha):
        layer = Image.new('RGBA', (W, 140), (0, 0, 0, 0)); ld = ImageDraw.Draw(layer)
        if not TRI_: s_ = WMO.get(code, WMO[3])[1 + C.li]; txt(ld, (W // 2, 55), s_, fit(s_, W - 140, 70, 'Bold', 40), (255, 255, 255, int(255 * alpha)), 'mm', True)
        else:
            w_ = WMO.get(code, WMO[3])
            for q, (ix, sz_) in enumerate(((2, 50), (1, 44), (3, 44))):  # uz, ru, en: the order in WMO is ru, uz, en
                s_ = w_[ix]; txt(ld, (W // 2, 24 + q * 46), s_, fit(s_, W - 140, sz_, 'ExtraBold' if q == 0 else 'SemiBold', 28), (255, 255, 255, int(255 * alpha)) if q == 0 else (226, 236, 250, int(255 * alpha)), 'mm', True)
        return layer
    cy_ = 890 if TRI_ else 900
    if code0 == code1: im.alpha_composite(cond(code0, 1.0), (0, cy_))
    else: im.alpha_composite(cond(code0, max(0.0, 1 - 2 * s)), (0, cy_)); im.alpha_composite(cond(code1, max(0.0, 2 * s - 1)), (0, cy_))
    d = ImageDraw.Draw(im)
    # the cards: precipitation, wind, humidity, pressure
    prob = D['prob']; pp = None if prob is None else v(prob); mmv = v(D['R']); ws = v(D['WS']); wdeg = math.degrees(math.atan2(lerp(math.sin(math.radians(D['WD'][i])), math.sin(math.radians(D['WD'][j])), s), lerp(math.cos(math.radians(D['WD'][i])), math.cos(math.radians(D['WD'][j])), s))) % 360
    rh = v(D['RH']); pres = v(D['P'])
    def card(x, y, w, h, label, big, small, col=(255, 255, 255, 235)):
        d.rounded_rectangle((x, y, x + w, y + h), radius=40, fill=col)
        txt(d, (x + 36, y + 40), label, fit(label, w - 72, 34, 'SemiBold', 18), (96, 114, 140), 'lm'); txt(d, (x + 36, y + 118), big, F('ExtraBold', 82), INK, 'lm'); txt(d, (x + 36, y + h - 36), small, fit(small, w - 72, 34, 'Medium', 22), (96, 114, 140), 'lm')
    cw, ch, gx = 484, 220 if TRI_ else 238, 28 if TRI_ else 32; x0, y0 = 40, 1060 if TRI_ else 1040
    LB = (lambda k: TRI(k).replace('Precipitation', 'Precip.')) if TRI_ else (lambda k: X[k])
    pct = '—' if pp is None or pp < 0 else f'{round(pp)}%'
    card(x0, y0, cw, ch, LB('rain'), pct, f"{mmv:.1f} {X['mm']}" if mmv >= 0.05 else f"0 {X['mm']}")
    card(x0 + cw + gx, y0, cw, ch, LB('wind'), f"{ws:.0f} {X['ms']}", ' / '.join(TX[l_]['dirs'][int(((wdeg % 360) + 22.5) // 45) % 8] for l_ in (('uz', 'ru', 'en') if TRI_ else (L,))) + f' · {round(wdeg)}°')
    ar = arrow(wdeg, 96, INK + (255,)); im.alpha_composite(ar, (x0 + cw + gx + cw - 36 - 96, y0 + 66)); d = ImageDraw.Draw(im)
    card(x0, y0 + ch + gx, cw, ch, LB('hum'), f'{round(rh)}%', '')
    card(x0 + cw + gx, y0 + ch + gx, cw, ch, LB('pres'), f"{round(pres)}", f"{X['hpa']} · {round(pres * 0.75006)} {'mm Hg' if TRI_ or L == 'en' else 'мм рт. ст.' if L == 'ru' else 'mm sim. ust.'}")
    # the 72-hour timeline: temperature curve, rain bars, the days, the cursor
    ty0, ty1 = 1600, 1790; d.rounded_rectangle((40, 1560, W - 40, 1880), radius=40, fill=(255, 255, 255, 235))
    Tm, Tx = float(D['T'].min()) - 1, float(D['T'].max()) + 1; px = lambda k: 70 + (W - 140) * k / 71; py = lambda t: ty1 - (ty1 - ty0 - 30) * (t - Tm) / max(1.0, Tx - Tm)
    prev_day = None
    for k in range(72):
        tk = D['t'][k]
        if tk.hour == 0 and k > 0:
            d.line((px(k), 1572, px(k), ty1 + 6), fill=(255, 140, 66, 255), width=5)
            txt(d, (px(k) + 8, 1586), f"{TX['en']['wds'][tk.weekday()] if TRI_ else X['wds'][tk.weekday()]} {tk.day}", F('Bold', 28), (232, 112, 40), 'lm')
    txt(d, (74, 1586), f"{TX['en']['wds'][D['t'][0].weekday()] if TRI_ else X['wds'][D['t'][0].weekday()]} {D['t'][0].day}", F('Bold', 28), (96, 114, 140), 'lm')
    for k in range(72):
        if D['R'][k] >= 0.05: hh = min(60, 8 + D['R'][k] * 14); d.rectangle((px(k) - 4, ty1 - hh + 4, px(k) + 4, ty1 + 4), fill=(88, 170, 255, 170))
    pts = [(px(k), py(D['T'][k])) for k in range(72)]; d.line(pts, fill=NAVY + (255,), width=6, joint='curve')
    cur = h; cx = px(cur); cy = py(lerp(D['T'][i], D['T'][j], s))
    d.line((cx, 1572, cx, ty1 + 6), fill=(233, 100, 60, 255), width=4); d.ellipse((cx - 15, cy - 15, cx + 15, cy + 15), fill=(255, 255, 255, 255), outline=(233, 100, 60, 255), width=7)
    # the progress: the hours passed of 72
    d.rounded_rectangle((70, 1824, W - 70, 1840), radius=8, fill=(214, 222, 234, 255)); d.rounded_rectangle((70, 1824, 70 + max(16, (W - 140) * (cur + 1) / 72), 1840), radius=8, fill=ORANGE + (255,))
    txt(d, (70, 1862), f"{int(cur) + 1} / 72 h", F('SemiBold', 30), (96, 114, 140), 'lm'); txt(d, (W - 70, 1862), X['src'], F('Medium', 26), (130, 146, 168), 'rm')
    # the start of a new day: a banner for the first second
    for k in range(1, 72):
        if D['t'][k].hour == 0:
            e = h - k
            if -0.1 <= e < 1.3:
                al = smooth(min(1, (e + 0.1) / 0.3)) * (1 - smooth(min(1, max(0, (e - 0.9) / 0.4)))); tk = D['t'][k]
                bn = Image.new('RGBA', (W, 120), (0, 0, 0, 0)); bd = ImageDraw.Draw(bn); bd.rounded_rectangle((60, 10, W - 60, 110), radius=50, fill=(233, 100, 60, int(240 * al)))
                bs = (f"{TRI('day')}: {tk.day} {TX['en']['mon'][tk.month - 1]}" if TRI_ else f"{X['day']} · {X['wd'][tk.weekday()].capitalize()}, {tk.day} {X['mon'][tk.month - 1]}"); txt(bd, (W // 2, 60), bs, fit(bs, 900, 44, 'Bold', 22), (255, 255, 255, int(255 * al)), 'mm'); im.alpha_composite(bn, (0, 420)); break
    return im.convert('RGB')


def intro_frame(f, n):  # the first second: the title
    im = Image.new('RGB', (W, H), NAVY); d = ImageDraw.Draw(im); a = min(1, f / 12)
    c = mix(NAVY, (255, 255, 255), a); d.ellipse((W // 2 - 70, 520, W // 2 + 70, 660), outline=c, width=14); d.ellipse((W // 2 - 24, 566, W // 2 + 24, 614), fill=mix(NAVY, ORANGE, a))
    txt(d, (W // 2, 780), 'osmon', F('Bold', 96), c, 'mm'); [txt(d, (W // 2, 940 + q * 100), t_, fit(t_, 960, 76 if q == 0 else 64, 'ExtraBold' if q == 0 else 'SemiBold', 30), c, 'mm') for q, t_ in enumerate([TX[l]['title'] for l in ('uz', 'ru', 'en')] if C.lang == 'tri' else [C.X['title']])]
    txt(d, (W // 2, 1290 if C.lang == 'tri' else 1070), C.name, fit(C.name, 900, 64, 'SemiBold'), mix(NAVY, ORANGE, a), 'mm'); return im


def end_frame(f, n):
    im = Image.new('RGB', (W, H), NAVY); d = ImageDraw.Draw(im); c = (255, 255, 255)
    d.ellipse((W // 2 - 70, 560, W // 2 + 70, 700), outline=c, width=14); d.ellipse((W // 2 - 24, 606, W // 2 + 24, 654), fill=ORANGE)
    [txt(d, (W // 2, 820 + q * 90, ), TX[l]['end1'], fit(TX[l]['end1'], 960, 62, 'ExtraBold', 30), c, 'mm') for q, l in enumerate(('uz', 'ru', 'en') if C.lang == 'tri' else (C.lang,))]; txt(d, (W // 2, 1110), '@osmon_obhavo', F('ExtraBold', 64), ORANGE, 'mm'); txt(d, (W // 2, 1210), '@ObHavo_ECMWF_bot', F('ExtraBold', 64), (169, 205, 255), 'mm'); return im


def render(k):
    n_i, n_h, n_e = C.intro, C.hours, C.end
    return frame(k).tobytes() if n_i <= k < n_i + n_h else (intro_frame(k, n_i) if k < n_i else end_frame(k - n_i - n_h, n_e)).tobytes()


def main():
    ap = argparse.ArgumentParser(); ap.add_argument('out'); ap.add_argument('--lat', type=float, required=True); ap.add_argument('--lon', type=float, required=True)
    ap.add_argument('--name', default=''); ap.add_argument('--lang', default='ru'); ap.add_argument('--fixture'); ap.add_argument('--frames', default=''); ap.add_argument('--midnight', action='store_true'); ap.add_argument('--hold', type=int, default=15)
    a = ap.parse_args(); lang = a.lang if a.lang in TX or a.lang == 'tri' else 'en'; globals()['HOLD'] = a.hold
    J = json.load(open(a.fixture)) if a.fixture else fetch(a.lat, a.lon)
    C.D = prepare(J, a.midnight); C.X = TX['uz' if lang == 'tri' else lang]; C.lang = lang; C.li = {'ru': 0, 'uz': 1, 'en': 2, 'tri': 1}[lang]; C.title = TX['en']['title'] if lang == 'tri' else C.X['title']; C.name = a.name or f'{a.lat:.2f}, {a.lon:.2f}'
    C.coord = f"{abs(a.lat):.2f}°{'N' if a.lat >= 0 else 'S'} {abs(a.lon):.2f}°{'E' if a.lon >= 0 else 'W'}"
    C.intro, C.hours, C.end = 36, 72 * HOLD, 90; total = C.intro + C.hours + C.end
    if a.frames:  # a test: some frames as pictures
        for k in [int(x) for x in a.frames.split(',')]: Image.frombytes('RGB', (W, H), render(k)).save(f'{a.out}_{k}.png')
        return
    cmd = ['ffmpeg', '-loglevel', 'error', '-y', '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-s', f'{W}x{H}', '-r', str(FPS), '-i', '-', '-f', 'lavfi', '-i', 'anullsrc=r=44100:cl=stereo',
           '-c:v', 'libx264', '-preset', 'veryfast', '-crf', '24', '-pix_fmt', 'yuv420p', '-profile:v', 'high', '-c:a', 'aac', '-b:a', '32k', '-shortest', '-movflags', '+faststart', a.out]
    p = subprocess.Popen(cmd, stdin=subprocess.PIPE)
    with mp.get_context('fork').Pool(max(1, os.cpu_count() or 1)) as pool:
        for n_, b in enumerate(pool.imap(render, range(total), chunksize=6)):
            p.stdin.write(b)
            if n_ % 120 == 0: print('frames', n_, '/', total, flush=True)
    p.stdin.close(); p.wait(); print('done', a.out, total / FPS, 's', flush=True)


if __name__ == '__main__': main()
