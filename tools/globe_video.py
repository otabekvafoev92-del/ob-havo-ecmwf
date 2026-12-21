"""🌍 Globe: a TV-style weather tour on a 3D globe — the whole world → America → Europe → Asia → zoom into Uzbekistan → cards of the
14 Uzbek cities with animated weather icons (5 days). 1920×1080, 25 fps, ~75 s.

Layers (all from the bot's own ECMWF files, nothing else is forecast here):
  wx.npz   — global 0.5°: T (2 m, °C), C (total cloud, %), K (CAPE) every 3/6 h      (prob/fetch.py --wx)
  glob.npz — global 0.5°: amt (ensemble-mean precipitation per window, log-coded)     (prob/fetch.py --glob)
Earth: NASA GIBS «BlueMarble_ShadedRelief_Bathymetry» (public domain), fetched once and cached (--tex DIR); without the network
a plain texture is drawn from the country polygons (previews only).

Usage: python tools/globe_video.py OUT [glob.npz wx.npz] [--fixture] [--langs uz,ru] [--tex texdir] [--fps 25] [--scale 1] [--stills]
→ OUT/globe_<lang>.mp4, OUT/globe.json (run, built, start)
Look rules: docs/map-style.md «Глобус»."""
import sys, os, json, math, pathlib, argparse, subprocess, datetime as dt
import numpy as np, cv2
ROOT = pathlib.Path(__file__).resolve().parents[1]
import cairocffi as cairo
import sys as _sb, pathlib as _pb; _sb.path.insert(0, str(_pb.Path(__file__).resolve().parents[1])); import prob.brand as BR_  # 21.12.2026: the Osmon logo and seal (assets/brand)

TZ = 5  # all times in Tashkent time
PRODUCT = 'wx'  # wx: clouds · precipitation · thunderstorms;  tw: temperature · wind (docs/globe2-prompt.md, 14.12.2026)
W0, H0 = 1920, 1080
# 21.12.2026 (the owner: «сделай так, чтобы можно было смотреть видео и вертикально, и горизонтально»): GLOBE_VERT=1 renders 1080×1920 at the same
# pixels per degree (the zoom ×1.78), the signature moves under the header, the files get the suffix «_v»
VERT = os.environ.get('GLOBE_VERT') == '1'
if VERT: W0, H0 = 1080, 1920
VZ = 1920 / 1080 if VERT else 1.0
NAVY = (0x14 / 255, 0x23 / 255, 0x3a / 255); AMBER = (1.0, 0.69, 0.125)

# ---------------------------------------------------------------- texts
TX = {
    'uz': dict(scene=['Dunyo · 7 kun', 'Amerika · 7 kun', 'Yevropa · 7 kun', 'Osiyo · 7 kun', 'O‘zbekiston · 7 kun'], mm='mm / 3 soat', temp='harorat, °C', cold='sovuq', warm='issiq', wd=['Dushanba', 'Seshanba', 'Chorshanba', 'Payshanba', 'Juma', 'Shanba', 'Yakshanba'],
               wds=['Du', 'Se', 'Ch', 'Pa', 'Ju', 'Sh', 'Ya'], cards='O‘zbekiston shaharlari', cards2='7 kunlik prognoz · ECMWF · eng yuqori / eng past °C', tz='Toshkent vaqti',
               rain='yomg‘ir', snow='qor', cloud='bulut', src='© ECMWF Open Data · IFS HRES 0.25° · NASA Blue Marble', title='Ob-havo: dunyo va O‘zbekiston'),
    'ru': dict(scene=['Мир · 7 дней', 'Америка · 7 дней', 'Европа · 7 дней', 'Азия · 7 дней', 'Узбекистан · 7 дней'], mm='мм / 3 часа', temp='температура, °C', cold='холодно', warm='тепло', wd=['Понедельник', 'Вторник', 'Среда', 'Четверг', 'Пятница', 'Суббота', 'Воскресенье'],
               wds=['Пн', 'Вт', 'Ср', 'Чт', 'Пт', 'Сб', 'Вс'], cards='Города Узбекистана', cards2='прогноз на 7 дней · ECMWF · макс / мин °C', tz='время Ташкента',
               rain='дождь', snow='снег', cloud='облака', src='© ECMWF Open Data · IFS HRES 0.25° · NASA Blue Marble', title='Погода: мир и Узбекистан'),
    'en': dict(scene=['World · 7 days', 'Americas · 7 days', 'Europe · 7 days', 'Asia · 7 days', 'Uzbekistan · 7 days'], mm='mm / 3 h', temp='temperature, °C', cold='cold', warm='warm', wd=['Monday', 'Tuesday', 'Wednesday', 'Thursday', 'Friday', 'Saturday', 'Sunday'],
               wds=['Mon', 'Tue', 'Wed', 'Thu', 'Fri', 'Sat', 'Sun'], cards='Cities of Uzbekistan', cards2='7-day forecast · ECMWF · high / low °C', tz='Tashkent time',
               rain='rain', snow='snow', cloud='cloud', src='© ECMWF Open Data · IFS HRES 0.25° · NASA Blue Marble', title='Weather: the world and Uzbekistan'),
}
# lat, lon, uz, ru, en
AMERICA = [(40.71, -74.01, 'Nyu-York', 'Нью-Йорк', 'New York'), (34.05, -118.24, 'Los-Anjeles', 'Лос-Анджелес', 'Los Angeles'), (41.88, -87.63, 'Chikago', 'Чикаго', 'Chicago'),
           (25.76, -80.19, 'Mayami', 'Майами', 'Miami'), (43.65, -79.38, 'Toronto', 'Торонто', 'Toronto'), (19.43, -99.13, 'Mexiko', 'Мехико', 'Mexico City'),
           (29.76, -95.37, 'Xyuston', 'Хьюстон', 'Houston'), (49.28, -123.12, 'Vankuver', 'Ванкувер', 'Vancouver'), (39.74, -104.99, 'Denver', 'Денвер', 'Denver'),
           (45.50, -73.57, 'Monreal', 'Монреаль', 'Montreal')]
EUROPE = [(51.51, -0.13, 'London', 'Лондон', 'London'), (48.86, 2.35, 'Parij', 'Париж', 'Paris'), (52.52, 13.40, 'Berlin', 'Берлин', 'Berlin'), (40.42, -3.70, 'Madrid', 'Мадрид', 'Madrid'),
          (41.90, 12.50, 'Rim', 'Рим', 'Rome'), (55.76, 37.62, 'Moskva', 'Москва', 'Moscow'), (41.01, 28.98, 'Istanbul', 'Стамбул', 'Istanbul'), (52.23, 21.01, 'Varshava', 'Варшава', 'Warsaw'),
          (59.33, 18.07, 'Stokgolm', 'Стокгольм', 'Stockholm'), (50.45, 30.52, 'Kiyev', 'Киев', 'Kyiv'), (37.98, 23.73, 'Afina', 'Афины', 'Athens'), (59.91, 10.75, 'Oslo', 'Осло', 'Oslo')]
ASIA = [(39.90, 116.40, 'Pekin', 'Пекин', 'Beijing'), (35.68, 139.69, 'Tokio', 'Токио', 'Tokyo'), (28.61, 77.21, 'Dehli', 'Дели', 'Delhi'), (25.20, 55.27, 'Dubay', 'Дубай', 'Dubai'),
        (13.76, 100.50, 'Bangkok', 'Бангкок', 'Bangkok'), (37.57, 126.98, 'Seul', 'Сеул', 'Seoul'), (31.23, 121.47, 'Shanxay', 'Шанхай', 'Shanghai'), (35.69, 51.39, 'Tehron', 'Тегеран', 'Tehran'),
        (43.24, 76.89, 'Olmaota', 'Алматы', 'Almaty'), (19.08, 72.88, 'Mumbay', 'Мумбаи', 'Mumbai'), (55.03, 82.92, 'Novosibirsk', 'Новосибирск', 'Novosibirsk'), (22.32, 114.17, 'Gonkong', 'Гонконг', 'Hong Kong')]
import capitals as CAP
AMERICA, EUROPE, ASIA = CAP.AMERICAS, CAP.EUROPE, CAP.ASIA  # 13.12 17:33: every capital of both Americas, Europe and Asia
UZB = [(41.31, 69.28, 'Toshkent', 'Ташкент', 'Tashkent'), (41.04, 69.36, 'Nurafshon', 'Нурафшан', 'Nurafshon'), (40.49, 68.78, 'Guliston', 'Гулистан', 'Gulistan'),
       (40.12, 67.84, 'Jizzax', 'Джизак', 'Jizzakh'), (39.65, 66.96, 'Samarqand', 'Самарканд', 'Samarkand'), (40.38, 71.79, 'Farg‘ona', 'Фергана', 'Fergana'),
       (41.00, 71.67, 'Namangan', 'Наманган', 'Namangan'), (40.78, 72.34, 'Andijon', 'Андижан', 'Andijan'), (38.86, 65.79, 'Qarshi', 'Карши', 'Karshi'),
       (37.22, 67.28, 'Termiz', 'Термез', 'Termez'), (39.77, 64.42, 'Buxoro', 'Бухара', 'Bukhara'), (40.10, 65.38, 'Navoiy', 'Навои', 'Navoi'),
       (41.55, 60.63, 'Urganch', 'Ургенч', 'Urgench'), (42.46, 59.61, 'Nukus', 'Нукус', 'Nukus')]
UZB_MAP_ = UZB  # all 14 (13.12 17:31: Tashkent region was missing); the layout keeps Nurafshon's tag apart from Tashkent's
# the 14 regions (the cards name the region first, its centre under it — 13.12 17:31: «Karakalpakstan, Khorezm, Tashkent region not seen»)
UZR = {'Toshkent': ('Toshkent shahri', 'г. Ташкент', 'Tashkent city'), 'Nurafshon': ('Toshkent viloyati', 'Ташкентская обл.', 'Tashkent region'),
       'Guliston': ('Sirdaryo', 'Сырдарьинская обл.', 'Syrdarya'), 'Jizzax': ('Jizzax', 'Джизакская обл.', 'Jizzakh'), 'Samarqand': ('Samarqand', 'Самаркандская обл.', 'Samarkand'),
       'Farg‘ona': ('Farg‘ona', 'Ферганская обл.', 'Fergana'), 'Namangan': ('Namangan', 'Наманганская обл.', 'Namangan'), 'Andijon': ('Andijon', 'Андижанская обл.', 'Andijan'),
       'Qarshi': ('Qashqadaryo', 'Кашкадарьинская обл.', 'Kashkadarya'), 'Termiz': ('Surxondaryo', 'Сурхандарьинская обл.', 'Surkhandarya'), 'Buxoro': ('Buxoro', 'Бухарская обл.', 'Bukhara'),
       'Navoiy': ('Navoiy', 'Навоийская обл.', 'Navoi'), 'Urganch': ('Xorazm', 'Хорезмская обл.', 'Khorezm'), 'Nukus': ('Qoraqalpog‘iston', 'Каракалпакстан', 'Karakalpakstan')}
# on the map: the regions' short names at their centres (as on the 72-hour radar)
UZS = {'Toshkent': ('Toshkent sh.', 'Ташкент', 'Tashkent'), 'Nurafshon': ('Toshkent v.', 'Ташкентская обл.', 'Tashkent reg.'), 'Guliston': ('Sirdaryo', 'Сырдарья', 'Syrdarya'),
       'Qarshi': ('Qashqadaryo', 'Кашкадарья', 'Kashkadarya'), 'Termiz': ('Surxondaryo', 'Сурхандарья', 'Surkhandarya'), 'Urganch': ('Xorazm', 'Хорезм', 'Khorezm'),
       'Nukus': ('Qoraqalpog‘iston', 'Каракалпакстан', 'Karakalpakstan')}
UZB_MAP = [(c[0], c[1]) + (UZS[c[2]] if c[2] in UZS else c[2:]) for c in UZB_MAP_]
LI = {'uz': 2, 'ru': 3, 'en': 4}

# ---------------------------------------------------------------- timeline (seconds), the camera and what each part shows
# 13.12.2026 16:47 (the owner): every part — the world, America, Europe, Asia, Uzbekistan — plays all 7 days (every 3 h of ECMWF IFS HRES), in the colours
# of the 72-hour radar; the end: the 14 cities of Uzbekistan for the 7 days. One video, like the first globe.
WEEK = 168
UZC = (64.8, 40.6, 16.0)   # the camera on Uzbekistan (flat map: zoom 1 = the whole world across the frame)
# (name, seconds, title index, city labels, camera u→(lon, lat, zoom))
def ease(x): x = min(1, max(0, x)); return x * x * (3 - 2 * x)


# 14.12.2026 08:08 (the owner): no globe — a real flat world map as on the world radar (Miller), the camera zooms and pans over it
PARTS = [('world', 20.0, 0, None, lambda u: (10, 12, 1.0 + 0.03 * u)),
         ('america', 19.0, 1, AMERICA, lambda u: (-95 + 30 * ease(u), 42 - 60 * ease(u), 2.6)),
         ('europe', 19.0, 2, EUROPE, lambda u: (2 + 20 * ease(u), 53 - 4 * ease(u), 4.6)),
         ('asia', 19.0, 3, ASIA, lambda u: (68 + 37 * ease(u), 34 - 12 * ease(u), 3.0)),
         ('uz', 18.0, 4, UZB_MAP, lambda u: (UZC[0] + 0.3 * u, UZC[1], UZC[2] * (1 + 0.03 * u)))]
FLY = 4.0
# 20.12.2026 (the owner): the world on its own (GLOBE_SET=world: world → America → Europe → Asia → back to the world, no cards);
# Uzbekistan is a video of its own (tools/tv_dyn.py)
WORLD_ONLY = os.environ.get('GLOBE_SET') == 'world'
if WORLD_ONLY: PARTS = PARTS[:4] + ([('uzpr', 24.0, 4, None, lambda u: (55 + 3 * ease(u), 37, 4.0))] if os.environ.get('GLOBE_UZPART') == '1' else []) + [('world2', 14.0, 0, None, lambda u: (60, 15, 1.0 + 0.04 * u))]
# 21.12.2026 (the owner: «комментарии про циклон и антициклон в Узбекистане — как себя будет вести, сколько дней, откуда придёт»): the cyclones film flies to Central Asia
# (GLOBE_UZPART=1) and tells Uzbekistan's story there
# 21.12.2026 17:50 (the owner): «весь мир плавно переходит на Европу, потом на Азию, после — Узбекистан детально»; precipitation, temperature and wind each a film of its own
TOUR = os.environ.get('GLOBE_SET') == 'tour'
if TOUR: PARTS = [PARTS[0], PARTS[2], PARTS[3], ('uz', 26.0, 4, UZB_MAP, lambda u: (UZC[0] + 0.3 * u, UZC[1] - 0.9, UZC[2] * 0.9 * (1 + 0.03 * u)))]; WORLD_ONLY = True   # 18:33: the country above the chart at the bottom
OUT_PREFIX = ('tour' if TOUR else 'world' if WORLD_ONLY else 'globe') + ('_v' if VERT else '')
SEGS, KEYS, t = [], [], 0.0
for i, (nm, dur, ti, lab, cam) in enumerate(PARTS):
    if i:  # the flight from the previous part's last view to this part's first
        a = PARTS[i - 1][4](1.0); b = cam(0.0); KEYS.append(((t, t + FLY), a, b)); SEGS.append((t, t + FLY, 'precip', 0, 0, None, None, None)); t += FLY
    SEGS.append((t, t + dur, 'precip', 0, WEEK, ti, lab, cam)); t += dur
SCENES, LABELS = [], []
T_MAP = t; T_SUM = 0.0 if WORLD_ONLY else 8.0; T_CARDS = 0.0 if WORLD_ONLY else 18.0; T_END = T_MAP + T_SUM + T_CARDS   # v3: «the week's main points» (8 s) before the cards




def seg_at(t):
    for g in SEGS:
        if g[0] <= t < g[1]: return g
    return SEGS[-1]


MAJOR = {'Washington', 'Ottawa', 'Mexico City', 'Havana', 'Panama City', 'Bogotá', 'Caracas', 'Lima', 'Quito', 'La Paz', 'Santiago', 'Buenos Aires', 'Brasília', 'Montevideo', 'Guatemala City',
         'Reykjavík', 'Dublin', 'London', 'Lisbon', 'Madrid', 'Paris', 'Rome', 'Berlin', 'Oslo', 'Stockholm', 'Helsinki', 'Warsaw', 'Vienna', 'Kyiv', 'Minsk', 'Moscow', 'Athens', 'Bucharest',
         'Ankara', 'Riyadh', 'Tehran', 'Baghdad', 'Kabul', 'Islamabad', 'New Delhi', 'Dhaka', 'Bangkok', 'Jakarta', 'Manila', 'Beijing', 'Seoul', 'Tokyo', 'Ulaanbaatar', 'Astana', 'Tashkent', 'Abu Dhabi'}
# v3 (docs/globe3-prompt.md): about 15 capitals per continent with a name, the rest as dots

NOON_PAUSE = 0.8   # seconds held at 12:00 Tashkent time of every day (v3)
_WARP = {}


def warp(g):
    """the week's time curve for a part: even, but slowing to a ~0.8 s stop at every local noon (smooth in and out)"""
    key = (g[0], CTX.get('start'))
    if key in _WARP: return _WARP[key]
    T = g[1] - g[0]; hs = np.linspace(0, g[4], 4001); st = CTX.get('start')
    sh = (st.hour + TZ) if st else 0
    noons = [h for h in range(int(g[4]) + 1) if (sh + h) % 24 == 12]
    b = (T - NOON_PAUSE * len(noons)) / max(g[4], 1); sig = 1.1; A = NOON_PAUSE / (sig * math.sqrt(math.pi) * b)
    w = 1 + sum(A * np.exp(-((hs - n) / sig) ** 2) for n in noons) if noons else np.ones_like(hs)
    tau = np.concatenate([[0], np.cumsum((w[1:] + w[:-1]) / 2 * np.diff(hs) * b)]); tau *= T / tau[-1]
    _WARP[key] = (tau, hs); return _WARP[key]


def hour_of(t):
    g = seg_at(t); u = (t - g[0]) / (g[1] - g[0])
    if g[4] - g[3] > 100: tau, hs = warp(g); return float(np.interp(t - g[0], tau, hs))
    return g[3] + (g[4] - g[3]) * min(1, max(0, u))


def camera(t):
    lo, la, z = _camera(t); return lo, la, z * VZ


def _camera(t):
    g = seg_at(t)
    if g[7] is not None: return g[7](min(1, max(0, (t - g[0]) / (g[1] - g[0]))))
    for (t0, t1), (a0, b0, z0), (a1, b1, z1) in KEYS:
        if t0 <= t <= t1:
            u = ease((t - t0) / max(1e-6, t1 - t0)); da = ((a1 - a0 + 180) % 360) - 180
            lon = a0 + da * u; lat = b0 + (b1 - b0) * u
            ang = math.degrees(math.acos(max(-1, min(1, math.sin(math.radians(b0)) * math.sin(math.radians(b1)) + math.cos(math.radians(b0)) * math.cos(math.radians(b1)) * math.cos(math.radians(da))))))
            lz = math.log(z0) + (math.log(z1) - math.log(z0)) * u
            dip = min(math.log(max(z0, z1)), ang / 60) * math.sin(math.pi * u) if ang > 20 else 0
            return lon, lat, max(1.0, math.exp(lz - dip))   # 20.12.2026 (the owner): never wider than one world — zoomed out further the map repeated («doubled»)
    return PARTS[-1][4](1.0)


# the 72-hour radar palettes (tools/radar_video.py): precipitation in mm per 3 hours, rain and snow apart; temperature continuous (Uzbekistan) / 4 °C classes (world)
P_LEV = [0.1, 0.3, 0.6, 1, 2, 3, 5, 8, 12, 20, 30]
RAIN_C = ['#7fc4ff55', '#4aa3ff99', '#2f7de0cc', '#18b6b0dd', '#3fd06fee', '#c6e03aff', '#ffc02bff', '#ff8a1fff', '#f0452bff', '#d11a6aff']
SNOW_C = ['#e9d8ff66', '#d2b7ff99', '#b895f5cc', '#9a72eadd', '#7d53d9ee', '#6535c0ff', '#4f2398ff', '#3d1777ff', '#2c0f57ff', '#1e0a3dff']
T_RSTOPS = [(-30, '#3b1f7a'), (-20, '#4a3fc0'), (-10, '#2f7fe0'), (-4, '#62c3f0'), (0, '#e8f6ff'), (4, '#bfe8a0'), (10, '#f4e46a'), (18, '#f7a23c'), (26, '#ee5a2a'), (34, '#c4182e'), (42, '#7a0c2b')]


def _hexa(c): c = c.lstrip('#'); c = c + 'ff' if len(c) == 6 else c; return [int(c[i:i + 2], 16) for i in (0, 2, 4, 6)]


RAIN_L = np.array([_hexa(c) for c in RAIN_C], np.float32); SNOW_L = np.array([_hexa(c) for c in SNOW_C], np.float32)


def t_lut():
    """256 colours over −30…42 °C (RGB 0–255)"""
    v = np.linspace(-30, 42, 256); out = np.zeros((256, 3), np.float32)
    for i, x in enumerate(v):
        for (a, ca), (b, cb) in zip(T_RSTOPS, T_RSTOPS[1:]):
            if x <= b:
                u = (x - a) / (b - a); A, B = np.array(_hexa(ca)[:3], float), np.array(_hexa(cb)[:3], float); out[i] = A + (B - A) * u; break
    return out


T_LUT = t_lut()


def t_rgb(T, classes=False):
    if classes: T = np.floor((T + 32) / 4) * 4 - 30
    i = np.clip((T + 30) / 72 * 255, 0, 255).astype(np.int32); return T_LUT[i]


# ---------------------------------------------------------------- data
class Data: pass


def load(glob_npz, wx_npz):
    P = np.load(glob_npz, allow_pickle=True); X = np.load(wx_npz, allow_pickle=True); D = Data()
    D.run = dt.datetime.strptime(str(X['run']), '%Y-%m-%dT%H:00:00Z').replace(tzinfo=dt.timezone.utc)
    gw = X['grid'].item(); D.g = gw; D.ts = np.array([int(s) for s in X['steps']])
    D.T = X['T'].astype(np.float32); D.C = X['C'].astype(np.float32); D.K = X['K'].astype(np.float32) if 'K' in X.files else None; D.Y = X['Y'] if 'Y' in X.files else None
    D.U = X['U'].astype(np.float32) if 'U' in X.files else None; D.P = X['P'].astype(np.float32) if 'P' in X.files else None; D.V = X['V'].astype(np.float32) if 'V' in X.files else None
    for A in (D.T, D.C):
        for i in range(len(A)):
            if np.isnan(A[i]).all(): A[i] = A[i - 1] if i else 0
            else: A[i] = np.where(np.isnan(A[i]), np.nanmean(A[i]), A[i])
    gp = P['grid'].item(); assert abs(gp['d'] - gw['d']) < 1e-6 and gp['W'] == gw['W'], 'glob.npz and wx.npz grids differ'
    amt = P['amt'].astype(np.float32); mm = np.where(amt <= 0, 0, np.expm1(amt / 40.0))
    D.ps = np.array([int(s) for s in P['steps']]); D.pw = np.array([int(w) for w in P['win']]); D.R = (mm / D.pw[:, None, None]).astype(np.float32)  # mm/h in each window
    return D


def fixture():
    """fields of the same shape for previews: travelling fronts, a cold north, cloud bands"""
    D = Data(); D.run = dt.datetime.now(dt.timezone.utc).replace(minute=0, second=0, microsecond=0, hour=0)
    g = dict(lon0=-180.0, lat0=90.0, d=0.5, W=720, H=361); D.g = g
    lon = np.arange(g['W']) * 0.5 - 180; lat = 90 - np.arange(g['H']) * 0.5; LO, LA = np.meshgrid(lon, lat)
    rng = np.random.default_rng(3); base = sum(cv2.resize(rng.random((max(2, 361 // s), max(2, 720 // s))).astype(np.float32), (720, 361), interpolation=cv2.INTER_CUBIC) * w for s, w in ((40, 1), (15, .6), (6, .3)))
    base = (base - base.min()) / (base.max() - base.min())
    D.ts = np.arange(0, 241, 3); D.ps = D.ts[1:]; D.pw = np.full(len(D.ps), 3)
    T, C, R = [], [], []
    for s in D.ts:
        T.append((28 - np.abs(LA) * 0.75 - 10 * np.exp(-((LA - 55) / 12) ** 2) + 6 * np.sin(np.radians(LO + s * 15 - 60)) * np.cos(np.radians(LA)) + 4 * (base - .5)).astype(np.float32))
        fr = np.sin(np.radians(2.2 * (LO - s * 0.9) + 30 * np.sin(np.radians(LA * 3)))) * np.exp(-((np.abs(LA) - 47) / 14) ** 2)
        itcz = np.exp(-((LA - 6) / 6) ** 2) * (0.5 + 0.5 * np.sin(np.radians(LO * 4 + s * 3)))
        cl = np.clip(60 * fr + 70 * itcz + 50 * (base - .45), 0, 100); C.append(cl.astype(np.float32))
        R.append((np.clip(fr - 0.45, 0, None) * 3 + np.clip(itcz - 0.6, 0, None) * 6).astype(np.float32) * (0.4 + base))
    D.T = np.stack(T); D.C = np.stack(C); D.R = np.stack(R[1:]); D.K = None; D.Y = None
    D.P = np.stack([(1013 + 14 * np.sin(np.radians(LO * 2 - s * 4)) * np.cos(np.radians(LA * 2)) - 10 * np.exp(-((LA - 55) / 10) ** 2)).astype(np.float32) for s in D.ts])
    D.U = np.stack([(8 * np.cos(np.radians(LA * 3)) + 4 * np.sin(np.radians(LO * 2 + s * 4))).astype(np.float32) for s in D.ts]); D.V = np.stack([(4 * np.sin(np.radians(LO * 3 - s * 5))).astype(np.float32) for s in D.ts])
    return D


# 18.12.2026 (the owner: «change the animation»): the clouds, the rain and the temperature MOVE between the 3-hour steps instead of fading
# one into the next. The motion between two steps is measured once (optical flow, OpenCV Farneback) on the model grid; an in-between
# frame takes the earlier field pushed forward and the later one pulled back along that motion, and blends them (motion-compensated).
MOTION = True
_FLOW = {}


def _feat(A, kind):
    if kind == 'R': x = np.log1p(np.maximum(A, 0) * 3.0) / math.log(31.0)
    elif kind == 'C': x = A / 100.0
    elif kind == 'P': x = (A - 960.0) / 100.0   # 21.12.2026: the pressure moves too (the cyclones film: smooth isobars and centres)
    else: x = (A + 40.0) / 80.0
    return np.clip(x * 255, 0, 255).astype(np.uint8)


def _flow(A, i, kind):
    key = (kind, id(A), i)
    if key not in _FLOW:
        f0, f1 = _feat(A[i], kind), _feat(A[i + 1], kind); pad = 64   # wrap the map's seam so the motion is continuous across 180°
        f0 = np.concatenate([f0[:, -pad:], f0, f0[:, :pad]], 1); f1 = np.concatenate([f1[:, -pad:], f1, f1[:, :pad]], 1)
        F = cv2.calcOpticalFlowFarneback(f0, f1, None, 0.5, 4, 21, 3, 7, 1.5, cv2.OPTFLOW_FARNEBACK_GAUSSIAN)[:, pad:-pad]
        F = cv2.GaussianBlur(F, (0, 0), 2.0); m = np.hypot(F[..., 0], F[..., 1]); lim = 24.0   # no wild vectors (≤ 24 grid cells per step)
        F *= np.minimum(1, lim / np.maximum(m, 1e-6))[..., None]; _FLOW[key] = F.astype(np.float32)
    return _FLOW[key]


def _mix(A, i, w, kind):
    a, b = A[i], A[i + 1]
    if not MOTION or w <= 0 or w >= 1: return a * (1 - w) + b * w
    F = _flow(A, i, kind); H, W = a.shape; gx, gy = np.meshgrid(np.arange(W, dtype=np.float32), np.arange(H, dtype=np.float32)); w = np.float32(w); v = np.float32(1) - w
    aw = cv2.remap(a.astype(np.float32), gx - w * F[..., 0], gy - w * F[..., 1], cv2.INTER_LINEAR, borderMode=cv2.BORDER_WRAP)
    bw = cv2.remap(b.astype(np.float32), gx + v * F[..., 0], gy + v * F[..., 1], cv2.INTER_LINEAR, borderMode=cv2.BORDER_WRAP)
    return aw * v + bw * w


def at(D, A, steps, h):
    """field at hour h after the run: moved along the measured motion between the two steps (clouds, temperature), linear for the rest"""
    i = int(np.searchsorted(steps, h)); i = min(max(i, 1), len(steps) - 1); a, b = steps[i - 1], steps[i]; w = min(1, max(0, (h - a) / max(1, b - a)))
    kind = 'C' if A is D.C else 'T' if A is D.T else 'P' if (A is getattr(D, 'P', None) and PRODUCT == 'pr') else None
    return _mix(A, i - 1, w, kind) if kind else A[i - 1] * (1 - w) + A[i] * w


def rain_at(D, h):
    """precipitation rate (mm/h) between the centres of the windows (as the 72-hour radar), moved along the rain's own motion"""
    c = D.ps.astype(float) - D.pw.astype(float) / 2; i = int(np.clip(np.searchsorted(c, h, side='right') - 1, 0, len(c) - 2)); w = float(np.clip((h - c[i]) / (c[i + 1] - c[i]), 0, 1))
    return _mix(D.R, i, w, 'R')


def warm_flows(D):
    """measure every step's motion once, before the render forks into workers (they share it)"""
    for i in range(len(D.R) - 1): _flow(D.R, i, 'R')
    for i in range(len(D.C) - 1): _flow(D.C, i, 'C'); _flow(D.T, i, 'T')
    if PRODUCT == 'pr' and getattr(D, 'P', None) is not None:
        for i in range(len(D.P) - 1): _flow(D.P, i, 'P')


def point(D, A, lat, lon):
    g = D.g; x = ((lon - g['lon0']) % 360) / g['d']; y = (g['lat0'] - lat) / g['d']; x0 = int(x); y0 = int(y); fx, fy = x - x0, y - y0; x1 = (x0 + 1) % g['W']; y1 = min(y0 + 1, g['H'] - 1)
    return A[..., y0, x0] * (1 - fx) * (1 - fy) + A[..., y0, x1] * fx * (1 - fy) + A[..., y1, x0] * (1 - fx) * fy + A[..., y1, x1] * fx * fy


def daily(D, lat, lon, days):
    """[(date, tmax, tmin, icon)] for Tashkent-time days"""
    T = point(D, D.T, lat, lon); C = point(D, D.C, lat, lon); R = point(D, D.R, lat, lon) * D.pw; K = point(D, D.K, lat, lon) if D.K is not None else None
    WS = np.hypot(point(D, D.U, lat, lon), point(D, D.V, lat, lon)) if getattr(D, 'U', None) is not None else None
    out = []
    for d in days:
        h0 = (dt.datetime(d.year, d.month, d.day, tzinfo=dt.timezone(dt.timedelta(hours=TZ))) - D.run).total_seconds() / 3600; h1 = h0 + 24
        mt = (D.ts >= h0) & (D.ts <= h1); mp = (D.ps > h0) & (D.ps <= h1); md = (D.ts >= h0 + 8) & (D.ts <= h0 + 18)
        if mt.sum() < 2: continue
        tx, tn = float(T[mt].max()), float(T[mt].min()); p = float(R[mp].sum()) if mp.any() else 0.0; c = float(C[md].mean() if md.any() else C[mt].mean())
        cape = float(K[mt].max()) if K is not None else 0
        snow = (tx + tn) / 2 < 0.8 or tx < 2
        if p >= 1.0: ic = 'thunder' if (cape > 700 and not snow and p >= 4) else ('snow' if snow else ('rain' if c >= 65 else 'shower'))
        elif p >= 0.3: ic = 'snow' if snow and c >= 65 else ('rain' if c >= 75 else 'shower')
        elif c < 25: ic = 'sun'
        elif c < 65: ic = 'partly'
        else: ic = 'cloud'
        out.append((d, tx, tn, ic, p, float(WS[mt].max()) if WS is not None else 0.0))
    return out


# ---------------------------------------------------------------- textures
def tex_from_polygons(W=4096):
    """a plain Earth from the country polygons (no network): sea by depth-from-coast, land by latitude, ice at the poles"""
    H = W // 2; G = json.load(open(ROOT / 'prob' / 'geo_world.json'))['countries']
    land = np.zeros((H, W), np.uint8)
    for c in G.values():
        for r in c['rings']:
            a = np.asarray(r, float); pts = np.c_[(a[:, 0] + 180) / 360 * W, (90 - a[:, 1]) / 180 * H].astype(np.int32); cv2.fillPoly(land, [pts], 255)
    land[int(H * (90 + 66) / 180):] = 255  # Antarctica
    lat = 90 - (np.arange(H) + .5) / H * 180; LA = np.repeat(lat[:, None], W, 1).astype(np.float32)
    rng = np.random.default_rng(1); n = sum(cv2.resize(rng.random((max(2, H // s), max(2, W // s))).astype(np.float32), (W, H), interpolation=cv2.INTER_CUBIC) * w for s, w in ((64, 1), (16, .5), (4, .25)))
    n = (n - n.min()) / (n.max() - n.min())
    dist = cv2.distanceTransform(255 - land, cv2.DIST_L2, 5) / (W / 360)  # degrees from the coast
    sea = np.stack([0.32 + 0.10 * np.exp(-dist / 2), 0.16 + 0.12 * np.exp(-dist / 2), 0.05 + 0.04 * np.exp(-dist / 2)], -1)  # BGR
    desert = np.exp(-((np.abs(LA) - 25) / 10) ** 2); boreal = np.exp(-((np.abs(LA) - 58) / 9) ** 2)
    g = np.stack([0.20 + 0.25 * desert, 0.38 + 0.18 * desert - 0.05 * boreal, 0.30 + 0.38 * desert - 0.1 * boreal], -1) * (0.8 + 0.35 * n[..., None])
    ice = np.clip((np.abs(LA) - 66) / 6, 0, 1)[..., None]; g = g * (1 - ice) + 0.92 * ice
    img = np.where(land[..., None] > 0, g, sea)
    return np.clip(img * 255, 0, 255).astype(np.uint8)


def gibs(bbox, W, H, layer='BlueMarble_ShadedRelief_Bathymetry', tile=2048):
    import requests
    lon0, lon1, lat0, lat1 = bbox; img = np.zeros((H, W, 3), np.uint8)
    for ty in range(0, H, tile):
        for tx in range(0, W, tile):
            w = min(tile, W - tx); h = min(tile, H - ty)
            a0 = lon0 + (lon1 - lon0) * tx / W; a1 = lon0 + (lon1 - lon0) * (tx + w) / W; b1 = lat1 - (lat1 - lat0) * ty / H; b0 = lat1 - (lat1 - lat0) * (ty + h) / H
            for k in range(4):
                try:
                    r = requests.get('https://gibs.earthdata.nasa.gov/wms/epsg4326/best/wms.cgi', params=dict(SERVICE='WMS', REQUEST='GetMap', VERSION='1.3.0', LAYERS=layer, STYLES='', CRS='EPSG:4326',
                                     BBOX=f'{b0},{a0},{b1},{a1}', WIDTH=w, HEIGHT=h, FORMAT='image/jpeg'), timeout=120)
                    t = cv2.imdecode(np.frombuffer(r.content, np.uint8), cv2.IMREAD_COLOR)
                    if t is not None and t.shape[:2] == (h, w): img[ty:ty + h, tx:tx + w] = t; break
                except Exception as e: print('gibs', e, flush=True)
            else: raise RuntimeError('gibs tile failed')
    return img


REG = (50.0, 80.0, 33.0, 47.5)  # the sharp Central Asia texture (for the Uzbekistan zoom)


def textures(texdir):
    d = pathlib.Path(texdir) if texdir else None
    gp, rp = (d / 'earth.jpg', d / 'casia.jpg') if d else (None, None)
    if d and gp.exists() and rp.exists(): return cv2.imread(str(gp)), cv2.imread(str(rp)), 'gibs'
    if d:
        try:
            d.mkdir(parents=True, exist_ok=True)
            g = gibs((-180, 180, -90, 90), 10800, 5400); r = gibs(REG, 3600, int(3600 * (REG[3] - REG[2]) / (REG[1] - REG[0])))
            cv2.imwrite(str(gp), g, [cv2.IMWRITE_JPEG_QUALITY, 92]); cv2.imwrite(str(rp), r, [cv2.IMWRITE_JPEG_QUALITY, 92]); return g, r, 'gibs'
        except Exception as e: print('texture download failed, plain texture:', e, flush=True)
    g = tex_from_polygons(); return g, None, 'plain'


def noise_tex(W=4096, seed=5):
    """fractal cloud detail in lon/lat (wraps in longitude)"""
    H = W // 2; rng = np.random.default_rng(seed); acc = np.zeros((H, W), np.float32)
    for s, w in ((256, 1.0), (96, .7), (40, .45), (16, .3), (6, .15)):
        h, ww = max(2, H // s), max(2, W // s); a = rng.random((h, ww)).astype(np.float32); a = np.concatenate([a, a[:, :1]], 1)
        acc += cv2.resize(a, (W + W // ww, H), interpolation=cv2.INTER_CUBIC)[:, :W] * w
    acc = (acc - acc.min()) / (acc.max() - acc.min()); return acc


# ---------------------------------------------------------------- the schematic Earth (docs/globe2-prompt.md): flat land and sea, borders baked into the texture
LAND_BGR = (220, 231, 236); SEA_BGR = (240, 228, 211); BORDER_BGR = (115, 101, 91)


def _rings(G, keep=None):
    for k, c in G.items():
        if keep is None or k in keep:
            for r in c['rings']: yield np.asarray(r, float)


def schem_tex(W, lw=1, box=None, extra=(), erase=None, erase_px=22):
    """flat land / sea with the country borders drawn in (anti-aliased); box = (lon0, lon1, lat0, lat1) for a regional texture"""
    G = json.load(open(ROOT / 'prob' / 'geo_world.json'))['countries']
    lo0, lo1, la0, la1 = box or (-180.0, 180.0, -90.0, 90.0); H = int(round(W * (la1 - la0) / (lo1 - lo0)))
    P = lambda a: np.c_[(a[:, 0] - lo0) / (lo1 - lo0) * W, (la1 - a[:, 1]) / (la1 - la0) * H]
    img = np.empty((H, W, 3), np.uint8); img[:] = SEA_BGR; land = np.zeros((H, W), np.uint8)
    for a in _rings(G): cv2.fillPoly(land, [np.round(P(a) * 16).astype(np.int32)], 255, cv2.LINE_AA, 4)
    if box is None: land[int(H * (90 + 66) / 180):] = 255
    img[land > 127] = LAND_BGR
    # the lines are kept apart (alpha masks) and laid over the weather layers, so the fills never hide a border
    lines_ = [(np.zeros((H, W), np.uint8), BORDER_BGR)]
    for a in _rings(G): cv2.polylines(lines_[0][0], [np.round(P(a) * 16).astype(np.int32)], True, 255, lw, cv2.LINE_AA, 4)
    for rings, col, w in extra:
        m = np.zeros((H, W), np.uint8)
        for a in rings: cv2.polylines(m, [np.round(P(np.asarray(a, float)) * 16).astype(np.int32)], True, 255, w, cv2.LINE_AA, 4)
        lines_.append((m, col))
    if erase is not None:   # 21.12.2026 18:38 (the owner: «при отрисовке границы идёт удвоение»): the world borders and the regions' outer edges come from other,
        # coarser geometries than Uzbekistan's outline — near the outline they are erased, so one line stays (the outline itself)
        e_ = np.zeros((H, W), np.uint8)
        for a in erase: cv2.polylines(e_, [np.round(P(np.asarray(a, float)) * 16).astype(np.int32)], True, 255, erase_px, cv2.LINE_AA, 4)
        keep_ = (255 - cv2.GaussianBlur(e_, (0, 0), 2)).astype(np.float32) / 255
        for k_ in range(len(lines_) - 1): lines_[k_] = ((lines_[k_][0].astype(np.float32) * keep_).astype(np.uint8), lines_[k_][1])
    return img, lines_


CONT = {'america': ('North America', 'South America'), 'europe': ('Europe',), 'asia': ('Asia',)}


def cont_masks(W=4096):
    """per continent: its land (0/255) and its outline glow, in lon / lat (remapped every frame like the Earth)"""
    G = json.load(open(ROOT / 'prob' / 'geo_world.json'))['countries']; H = W // 2; out = {}
    P = lambda a: np.c_[(a[:, 0] + 180) / 360 * W, (90 - a[:, 1]) / 180 * H]
    for k, conts in CONT.items():
        keep = {i for i, c in G.items() if c.get('cont') in conts} | ({'RU'} if k == 'asia' else set())
        m = np.zeros((H, W), np.uint8)
        for a in _rings(G, keep): cv2.fillPoly(m, [np.round(P(a) * 16).astype(np.int32)], 255, cv2.LINE_AA, 4)
        e = cv2.morphologyEx(m, cv2.MORPH_GRADIENT, np.ones((3, 3), np.uint8)); e = cv2.GaussianBlur(e, (0, 0), 1.2)
        out[k] = (m, e)
    return out


def mil(lat):
    """Miller y in 'degrees'"""
    return np.degrees(1.25 * np.log(np.tan(np.pi / 4 + 0.4 * np.radians(np.clip(lat, -89.5, 89.5)))))


def imil(y):
    return np.degrees((np.arctan(np.exp(np.radians(y) / 1.25)) - np.pi / 4) / 0.4)


# ---------------------------------------------------------------- the globe
class Globe:
    def __init__(s, D, earth, casia, scale=1.0):
        s.D = D; s.W, s.H = int(W0 * scale), int(H0 * scale); s.sc = scale
        s.earth = earth; s.casia = casia; s.noise = None; s.R0 = 0.445 * s.H
        s.earth4 = cv2.resize(earth, (4096, 2048), interpolation=cv2.INTER_AREA) if earth.shape[1] > 4096 else earth  # far views: the borders stay visible
        s.cont = cont_masks()
        yy, xx = np.mgrid[0:s.H, 0:s.W].astype(np.float32); s.xx, s.yy = xx, yy
        # space: the navy radial background
        r = np.hypot(xx - s.W / 2, yy - s.H / 2) / (0.75 * s.W); bg = np.clip(1 - r, 0, 1)[..., None]
        top = np.array([0x3a, 0x23, 0x14], np.float32); deep = np.array([0x14, 0x0b, 0x05], np.float32)
        s.bg = (deep + (top - deep) * bg).astype(np.uint8)
        G = json.load(open(ROOT / 'prob' / 'geo_world.json'))['countries']
        s.borders = [np.radians(np.asarray(rr, float)) for c in G.values() for rr in c['rings']]
        C = json.load(open(ROOT / 'prob' / 'geo_casia.json'))['countries']; s.uz = [np.radians(np.asarray(rr, float)) for rr in C['UZ']['rings']]
        A = json.load(open(ROOT / 'prob' / 'geo_admin.json'))['UZ']; s.adm = [np.radians(np.asarray(rr, float)) for a in A['adm1'] for rr in a['r']]

    def ppd(s, zoom): return zoom * s.W / 360.0  # screen px per degree of longitude

    def inverse(s, lon0, lat0, zoom):
        # the flat Miller map: every pixel is on the Earth (no limb, no glow)
        k = s.ppd(zoom); lon = ((lon0 + (s.xx - s.W / 2) / k) + 180) % 360 - 180
        ym = mil(lat0) + (s.H / 2 - s.yy) / k; lat = imil(ym); r2 = np.zeros_like(s.xx); z = np.ones_like(s.xx)
        return lon.astype(np.float32), lat.astype(np.float32), np.ones(s.xx.shape, bool), z, r2

    def inverse_globe(s, lon0, lat0, zoom):
        R = s.R0 * zoom; u = (s.xx - s.W / 2) / R; v = (s.H / 2 - s.yy) / R; r2 = u * u + v * v; inside = r2 < 1
        z = np.sqrt(np.clip(1 - r2, 0, 1)); p0 = math.radians(lat0)
        lat = np.degrees(np.arcsin(np.clip(z * math.sin(p0) + v * math.cos(p0), -1, 1)))
        lon = (lon0 + np.degrees(np.arctan2(u, z * math.cos(p0) - v * math.sin(p0))) + 180) % 360 - 180
        return lon.astype(np.float32), lat.astype(np.float32), inside, z, r2

    def project(s, lonr, latr, lon0, lat0, zoom):
        """radians arrays → screen x, y and visibility (the flat Miller map)"""
        k = s.ppd(zoom); dl = ((np.degrees(lonr) - lon0 + 180) % 360) - 180
        x = s.W / 2 + dl * k; y = s.H / 2 - (mil(np.degrees(latr)) - mil(lat0)) * k
        return x, y, np.abs(np.degrees(latr)) < 85

    def project_globe(s, lonr, latr, lon0, lat0, zoom):
        """radians arrays → screen x, y and visibility"""
        R = s.R0 * zoom; p0 = math.radians(lat0); l0 = math.radians(lon0); dl = lonr - l0
        cosc = math.sin(p0) * np.sin(latr) + math.cos(p0) * np.cos(latr) * np.cos(dl)
        x = s.W / 2 + R * np.cos(latr) * np.sin(dl); y = s.H / 2 - R * (math.cos(p0) * np.sin(latr) - math.sin(p0) * np.cos(latr) * np.cos(dl))
        return x, y, cosc > 0.0

    def frame(s, t, hour, lang, ctx_draw):
        lon0, lat0, zoom = camera(t); D = s.D
        lon, lat, inside, z, r2 = s.inverse(lon0, lat0, zoom)
        # earth
        def samp(T_, interp=cv2.INTER_LINEAR):
            return cv2.remap(T_, ((lon + 180) / 360 * T_.shape[1] - 0.5).astype(np.float32), ((90 - lat) / 180 * T_.shape[0] - 0.5).astype(np.float32), interp, borderMode=cv2.BORDER_WRAP)
        kz = min(1, max(0, (zoom - 1.3) / 0.6))
        img = samp(s.earth4) if kz <= 0 else samp(s.earth) if kz >= 1 else cv2.addWeighted(samp(s.earth4), 1 - kz, samp(s.earth), kz, 0)
        if s.casia is not None and zoom > 3.5:
            lo0, lo1, la0, la1 = REG; h, w = s.casia.shape[:2]
            cx = ((lon - lo0) / (lo1 - lo0) * w - 0.5).astype(np.float32); cy = ((la1 - lat) / (la1 - la0) * h - 0.5).astype(np.float32)
            reg = cv2.remap(s.casia, cx, cy, cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE)
            m = np.clip(np.minimum.reduce([lon - lo0, lo1 - lon, lat - la0, la1 - lat]) / 1.5, 0, 1) * min(1, (zoom - 3.5) / 2)
            img = (img * (1 - m[..., None]) + reg * m[..., None]).astype(np.uint8)
        img = img.astype(np.float32)
        g_ = seg_at(t); part = next((p[0] for p in PARTS if p[2] == g_[5]), None) if g_[5] is not None else None
        if part in s.cont:  # the part's continent: lighter land and a navy outline (fades in and out with the part)
            u_ = (t - g_[0]) / (g_[1] - g_[0]); k_ = min(1, u_ / 0.08, (1 - u_) / 0.08)
            m_, e_ = s.cont[part]; mm = samp(m_).astype(np.float32)[..., None] / 255 * k_; ee = samp(e_).astype(np.float32)[..., None] / 255 * k_
            img = img * (1 - 0.45 * mm) + 252 * 0.45 * mm
        # clouds: the ECMWF cloud cover
        g = D.g; fx = ((lon - g['lon0']) % 360 / g['d']).astype(np.float32); fy = ((g['lat0'] - lat) / g['d']).astype(np.float32)
        Cf = at(D, D.C, D.ts, hour).astype(np.float32); Tf = at(D, D.T, D.ts, hour).astype(np.float32); Rf = rain_at(D, hour).astype(np.float32)
        sg = 0.5 / D.g['d']; Cf = cv2.GaussianBlur(Cf, (0, 0), 1.6 * sg); Rfd = cv2.GaussianBlur(Rf, (0, 0), 0.9 * sg); Tfd = cv2.GaussianBlur(Tf, (0, 0), 0.8 * sg)  # smooth class edges (a chart, not pixel noise); labels keep the raw values  # no 0.5° squares when close
        cc = cv2.remap(Cf, fx, fy, cv2.INTER_CUBIC, borderMode=cv2.BORDER_WRAP) / 100
        tt = cv2.remap(Tfd, fx, fy, cv2.INTER_CUBIC, borderMode=cv2.BORDER_WRAP)
        inside_ = (r2 < 1)
        def edges(ix):  # the class boundaries (1 px), only on the disc
            e = (ix != np.roll(ix, 1, 0)) | (ix != np.roll(ix, 1, 1)); return e & inside_
        if PRODUCT == 'tw':
            # temperature: flat 4 °C classes of the radar palette (the legend's cells), thin isotherms between them, 0 °C white and thicker
            ci = np.floor((tt + 32) / 4).astype(np.int32); tc = t_rgb(ci * 4.0 - 30.0)[..., ::-1]
            a_ = 0.86; img = img * (1 - a_) + tc * a_
            e = edges(ci); img[e] = img[e] * 0.72
            z0 = (tt >= 0).astype(np.uint8); e0 = cv2.dilate(((z0 != np.roll(z0, 1, 0)) | (z0 != np.roll(z0, 1, 1))).astype(np.uint8), np.ones((2, 2), np.uint8)) > 0
            e0 &= inside_; img[e0] = img[e0] * 0.15 + 255 * 0.85
        elif PRODUCT == 'wd':
            # 21.12.2026 (the owner): the wind film — the radar's wind-speed classes (tools/radar_video W_LEV / W_C), particles over them
            Uq = cv2.remap(cv2.GaussianBlur(at(D, D.U, D.ts, hour).astype(np.float32), (0, 0), 0.8 * sg), fx, fy, cv2.INTER_CUBIC, borderMode=cv2.BORDER_WRAP)
            Vq = cv2.remap(cv2.GaussianBlur(at(D, D.V, D.ts, hour).astype(np.float32), (0, 0), 0.8 * sg), fx, fy, cv2.INTER_CUBIC, borderMode=cv2.BORDER_WRAP)
            ci = np.clip(np.digitize(np.hypot(Uq, Vq), WF_LEV) - 1, 0, len(WF_BGR) - 1); a_ = 0.84; img = img * (1 - a_) + WF_BGR[ci] * a_
            e = edges(ci); img[e] = img[e] * 0.75
        elif PRODUCT == 'pr':
            # 21.12.2026 14:50 (the owner: «нужна заливка циклонов как у температуры»): the cyclones film coloured as the temperature film —
            # the same 4 °C classes over the whole map (a little lighter, so the isobars and the letters read), the 0 °C line white
            # 14:58 (the owner's example — a synoptic chart on TV): a smooth air-mass colour, cold deep blue → cool blue → cyan near 0 → green mild → yellow-orange warm
            a_ = 0.78; img = img * (1 - a_) + syn_bgr(tt) * a_
        else:
            # clouds: a plain grey-blue veil (no texture: a chart, not a photo)
            ca = (np.clip((cc - 0.30) / 0.70, 0, 1) * 0.55)[..., None]
            img = img * (1 - ca) + np.array([168, 151, 138], np.float32) * ca
            # precipitation: the legend's classes, flat inside, a 25 % darker line between classes; rain / snow by the ECMWF type, blended between steps
            r3 = np.clip(cv2.remap(Rfd, fx, fy, cv2.INTER_CUBIC, borderMode=cv2.BORDER_WRAP), 0, None) * 3
            idx = np.digitize(r3, P_LEV) - 1; ok = idx >= 1; ii = np.clip(idx, 0, len(RAIN_L) - 1)  # v3: from 0.3 mm (the 0.1–0.3 drizzle filled half the oceans)
            sn = tt < 0.5
            if D.Y is not None:
                i_ = int(np.clip(np.searchsorted(D.ts, hour, side='right') - 1, 0, len(D.ts) - 2)); w_ = float(np.clip((hour - D.ts[i_]) / (D.ts[i_ + 1] - D.ts[i_]), 0, 1))
                def snowfrac(Yf):
                    yy = cv2.remap(Yf, fx, fy, cv2.INTER_NEAREST, borderMode=cv2.BORDER_WRAP); return np.where(yy > 0, np.isin(yy, (5, 6, 8)), tt < 0.5).astype(np.float32)
                sn = snowfrac(D.Y[i_]) * (1 - w_) + snowfrac(D.Y[i_ + 1]) * w_
            snow = (np.asarray(sn, np.float32) >= 0.5)
            col = np.where(snow[..., None], SNOW_L[ii], RAIN_L[ii]); al = np.where(ok, np.maximum(col[..., 3] / 255, 0.6), 0)[..., None] * 0.95
            img = img * (1 - al) + col[..., 2::-1] * al
            e = edges(np.where(ok, idx + 20 * snow, -1)) & (ok | np.roll(ok, 1, 0) | np.roll(ok, 1, 1)); img[e] = img[e] * 0.72
        # the borders over everything (darker on the temperature fill so they read), the continent's outline, Uzbekistan from the sharp regional texture
        bl = s.elines4 if kz <= 0.5 else s.elines; reg_m = m[..., None] if (s.casia is not None and zoom > 3.5) else 0
        lc = (60, 50, 45) if PRODUCT in ('tw', 'wd') else None
        for m_, col_ in bl:
            a_ = samp(m_).astype(np.float32)[..., None] / 255 * (0.9 if PRODUCT in ('tw', 'wd') else 0.75) * (1 - reg_m); img = img * (1 - a_) + np.array(col_ if PRODUCT in ('wx', 'pr') else (60, 50, 45), np.float32) * a_
        if part in s.cont: img = img * (1 - ee) + np.array([90, 50, 25], np.float32) * ee
        if s.casia is not None and zoom > 3.5:
            for j_, (m_, col_) in enumerate(s.clines):
                a_ = cv2.remap(m_, cx, cy, cv2.INTER_LINEAR, borderMode=cv2.BORDER_CONSTANT).astype(np.float32)[..., None] / 255 * m[..., None] * (0.9 if j_ == 0 else 1)
                img = img * (1 - a_) + np.array(lc if (j_ == 0 and lc) else col_, np.float32) * a_
        # the sphere: limb darkening, the atmosphere glow, space
        shade = (0.80 + 0.20 * np.sqrt(np.clip(z, 0, 1)))[..., None]; img = img * shade
        R = s.R0 * zoom; dd = np.sqrt(r2) * R - R  # pixels outside the limb
        glow = np.exp(-np.clip(dd, 0, None) / (0.035 * s.H))[..., None] * (dd > -1)[..., None]
        out = s.bg.astype(np.float32) * (1 - 0.85 * glow) + np.array([255, 205, 140], np.float32) * 0.85 * glow
        rim = np.clip(1 - np.abs(dd) / (0.012 * s.H), 0, 1)[..., None] * 0.35
        img = img * (1 - rim) + np.array([255, 215, 160], np.float32) * rim
        aa = np.clip(-dd + 0.5, 0, 1)[..., None]
        out = img * aa + out * (1 - aa)
        frame = np.clip(out, 0, 255).astype(np.uint8)
        Uf = at(D, D.U, D.ts, hour).astype(np.float32) if D.U is not None else None; Vf = at(D, D.V, D.ts, hour).astype(np.float32) if D.V is not None else None
        return frame, (lon0, lat0, zoom), (Tf, Rf, Uf, Vf)


# ---------------------------------------------------------------- drawing (cairo)
def rgb(h): h = h.lstrip('#'); return tuple(int(h[i:i + 2], 16) / 255 for i in (0, 2, 4))


T_STOPS = [(-25, '#2b1a6e'), (-15, '#2c3fa8'), (-8, '#2f6fd1'), (-2, '#47a3e6'), (3, '#7cc9e8'), (8, '#9fd7a0'), (13, '#e6dc6a'), (18, '#f5b445'), (24, '#ef7e2e'), (30, '#d9452a'), (38, '#9e1c2c')]


def tcol(v):
    if v <= T_STOPS[0][0]: return rgb(T_STOPS[0][1])
    for (a, ca), (b, cb) in zip(T_STOPS, T_STOPS[1:]):
        if v <= b:
            u = (v - a) / (b - a); A, B = rgb(ca), rgb(cb); return tuple(A[i] + (B[i] - A[i]) * u for i in range(3))
    return rgb(T_STOPS[-1][1])


def rrect(c, x, y, w, h, r):
    c.new_sub_path(); c.arc(x + w - r, y + r, r, -math.pi / 2, 0); c.arc(x + w - r, y + h - r, r, 0, math.pi / 2); c.arc(x + r, y + h - r, r, math.pi / 2, math.pi); c.arc(x + r, y + r, r, math.pi, 1.5 * math.pi); c.close_path()


def font(c, size, bold=True):
    c.select_font_face('Inter', cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_BOLD if bold else cairo.FONT_WEIGHT_NORMAL); c.set_font_size(size)


def tw(c, s): return c.text_extents(s)[4]


def fmt_t(v): v = int(round(v)); return f'{v}' if v >= 0 else f'−{-v}'


def mark(c, cx, cy, size, ink=(1, 1, 1)):
    """the Osmon mark: two open rings and the amber sun"""
    if BR_.cairo_png(c, cairo, 'mark.png', cx, cy, size * 1.08): return   # 21.12.2026: the new mark «Halqa»
    for r, lw in ((0.22, 0.09), (0.40, 0.09)):
        c.set_source_rgb(*ink); c.set_line_width(size * lw); c.set_line_cap(cairo.LINE_CAP_ROUND)
        c.arc(cx, cy, size * r, math.radians(-75 - 300), math.radians(-75)); c.stroke()
    c.set_source_rgb(*AMBER); c.arc(cx, cy, size * 0.10, 0, 2 * math.pi); c.fill()


def city_label(c, x, y, name, temp, sc, a=1.0, side=(1, 0), text=None, col=None):
    """a value square on the point (temperature, or mm / 3 h with its radar colour) and the name in a white tag beside it (the side picked by the layout)"""
    tt = text if text is not None else fmt_t(temp); col = col or tcol(temp); s = max(34 * sc, (len(tt) * 11 + 12) * sc); font(c, 19 * sc)
    c.save(); c.push_group()
    font(c, 16 * sc, False); nw = tw(c, name); pad = 8 * sc; h = 26 * sc
    sd, dy = side; ty = y + dy * sc; bx = x + s / 2 + 3 * sc if sd > 0 else x - s / 2 - 3 * sc - nw - 2 * pad
    c.set_source_rgba(0, 0, 0, 0.25); rrect(c, bx + 1.5 * sc, ty - h / 2 + 2 * sc, nw + 2 * pad, h, 4 * sc); c.fill()
    c.set_source_rgba(1, 1, 1, 0.95); rrect(c, bx, ty - h / 2, nw + 2 * pad, h, 4 * sc); c.fill()
    c.set_source_rgb(0.08, 0.12, 0.2); c.move_to(bx + pad, ty + 6 * sc); c.show_text(name)
    font(c, 19 * sc)
    # shadow
    c.set_source_rgba(0, 0, 0, 0.35); rrect(c, x - s / 2 + 2 * sc, y - 17 * sc + 3 * sc, s, 34 * sc, 6 * sc); c.fill()
    c.set_source_rgb(*col); rrect(c, x - s / 2, y - 17 * sc, s, 34 * sc, 6 * sc); c.fill()
    light = 0.299 * col[0] + 0.587 * col[1] + 0.114 * col[2] > 0.62
    c.set_source_rgb(*((0.08, 0.12, 0.2) if light else (1, 1, 1))); w = tw(c, tt); c.move_to(x - w / 2, y + 7 * sc); c.show_text(tt)
    c.pop_group_to_source(); c.paint_with_alpha(a); c.restore()


def layout(points, W, H, sc, k=1.0):
    """each label's tag position (side ±1, vertical shift) so tags and squares do not cover each other; the squares are placed first, then tags west → east"""
    sc = sc * k; pos = {}; boxes = [(x - 18 * sc, y - 18 * sc, x + 18 * sc, y + 18 * sc) for x, y, nw in points]
    for i in sorted(range(len(points)), key=lambda i: points[i][0]):
        x, y, nw = points[i]; best = None
        for sd, dy in ((1, 0), (-1, 0), (1, -24), (1, 24), (-1, -24), (-1, 24), (1, -46), (1, 46), (-1, -46), (-1, 46), (1, -68), (1, 68)):
            bx0 = x + 20 * sc if sd > 0 else x - 20 * sc - nw - 16 * sc; b = (bx0, y + dy * sc - 14 * sc, bx0 + nw + 16 * sc, y + dy * sc + 14 * sc)
            hit = sum(1 for j, o in enumerate(boxes) if j != i and not (b[2] < o[0] or b[0] > o[2] or b[3] < o[1] or b[1] > o[3])) * 10 + (b[0] < 10 or b[2] > W - 10) * 50 + abs(dy) / 24
            if best is None or hit < best[0]: best = (hit, (sd, dy), b)
        pos[i] = best[1]; boxes.append(best[2])
    return pos


def lines(c, G, rings, lon0, lat0, zoom, rgba, lw):
    c.set_source_rgba(*rgba); c.set_line_width(lw); c.set_line_join(cairo.LINE_JOIN_ROUND)
    for r in rings:
        x, y, vis = G.project(r[:, 0], r[:, 1], lon0, lat0, zoom)
        if not vis.any(): continue
        if (x.max() < -50 or x.min() > G.W + 50 or y.max() < -50 or y.min() > G.H + 50): continue
        pen = False
        for xi, yi, v in zip(x.tolist(), y.tolist(), vis.tolist()):
            if v:
                if pen: c.line_to(xi, yi)
                else: c.move_to(xi, yi); pen = True
            else: pen = False
        c.stroke()


# ---------------------------------------------------------------- animated icons
def cloud_path(c, x, y, s):
    c.new_sub_path(); c.arc(x - 0.32 * s, y + 0.05 * s, 0.22 * s, math.pi * 0.5, math.pi * 1.5); c.arc(x - 0.05 * s, y - 0.12 * s, 0.30 * s, math.pi * 1.05, math.pi * 1.85)
    c.arc(x + 0.28 * s, y + 0.02 * s, 0.24 * s, math.pi * 1.4, math.pi * 0.5); c.close_path()


def sun(c, x, y, s, t, a=1.0):
    c.save(); c.translate(x, y); c.rotate(t * 0.6)
    c.set_source_rgba(1.0, 0.72, 0.12, a); c.set_line_width(0.07 * s); c.set_line_cap(cairo.LINE_CAP_ROUND)
    for k in range(8):
        ang = k * math.pi / 4; r0 = 0.30 * s; r1 = (0.44 + 0.04 * math.sin(t * 3 + k)) * s
        c.move_to(r0 * math.cos(ang), r0 * math.sin(ang)); c.line_to(r1 * math.cos(ang), r1 * math.sin(ang)); c.stroke()
    c.restore()
    gr = cairo.RadialGradient(x - 0.06 * s, y - 0.06 * s, 0.02 * s, x, y, 0.24 * s); gr.add_color_stop_rgba(0, 1, 0.9, 0.45, a); gr.add_color_stop_rgba(1, 1, 0.65, 0.08, a)
    c.set_source(gr); c.arc(x, y, 0.22 * s, 0, 2 * math.pi); c.fill()


def cloud(c, x, y, s, shade=1.0, a=1.0):
    c.set_source_rgba(0, 0, 0, 0.18 * a); cloud_path(c, x + 0.03 * s, y + 0.04 * s, s); c.fill()
    gr = cairo.LinearGradient(x, y - 0.4 * s, x, y + 0.3 * s); gr.add_color_stop_rgba(0, shade, shade, shade, a); gr.add_color_stop_rgba(1, shade * 0.82, shade * 0.86, shade * 0.92, a)
    c.set_source(gr); cloud_path(c, x, y, s); c.fill()


def icon(c, kind, x, y, s, t):
    """animated: the sun turns, clouds drift, drops and flakes fall, the bolt flashes (t in seconds)"""
    bob = math.sin(t * 1.6) * 0.03 * s; dx = math.sin(t * 0.9) * 0.05 * s
    if kind == 'sun': sun(c, x, y, s, t); return
    if kind == 'partly': sun(c, x + 0.16 * s, y - 0.14 * s, s * 0.8, t); cloud(c, x - 0.06 * s + dx, y + 0.10 * s + bob, s * 0.78); return
    if kind == 'cloud': cloud(c, x + 0.14 * s - dx, y - 0.12 * s, s * 0.62, 0.78); cloud(c, x - 0.04 * s + dx, y + 0.06 * s + bob, s * 0.82); return
    if kind == 'shower': sun(c, x + 0.18 * s, y - 0.2 * s, s * 0.7, t)
    cy = y - 0.08 * s + bob
    if kind in ('rain', 'shower', 'thunder'):
        c.set_source_rgba(0.25, 0.6, 0.95, 1); c.set_line_width(0.06 * s); c.set_line_cap(cairo.LINE_CAP_ROUND)
        for k in range(3):
            ph = (t * 1.4 + k * 0.37) % 1.0; xx = x + (k - 1) * 0.2 * s - ph * 0.06 * s; yy = cy + 0.22 * s + ph * 0.36 * s
            c.set_source_rgba(0.25, 0.6, 0.95, 1 - ph ** 2); c.move_to(xx, yy); c.line_to(xx - 0.04 * s, yy + 0.12 * s); c.stroke()
    if kind == 'snow':
        for k in range(3):
            ph = (t * 0.7 + k * 0.33) % 1.0; xx = x + (k - 1) * 0.22 * s + math.sin(t * 2 + k) * 0.04 * s; yy = cy + 0.22 * s + ph * 0.36 * s
            c.save(); c.translate(xx, yy); c.rotate(t * 1.5 + k); c.set_source_rgba(0.55, 0.75, 1.0, 1 - ph ** 2); c.set_line_width(0.035 * s)
            for j in range(3): c.rotate(math.pi / 3); c.move_to(-0.07 * s, 0); c.line_to(0.07 * s, 0)
            c.stroke(); c.restore()
    if kind == 'thunder':
        on = (t * 1.3) % 1.6 < 0.22
        c.set_source_rgba(1, 0.82, 0.1, 1 if on else 0.35); c.move_to(x + 0.02 * s, cy + 0.12 * s); c.line_to(x - 0.10 * s, cy + 0.34 * s); c.line_to(x, cy + 0.32 * s)
        c.line_to(x - 0.08 * s, cy + 0.52 * s); c.line_to(x + 0.12 * s, cy + 0.26 * s); c.line_to(x + 0.02 * s, cy + 0.28 * s); c.close_path(); c.fill()
    cloud(c, x + dx * 0.5, cy, s * 0.85, 0.72 if kind in ('rain', 'thunder') else 0.95)


# ---------------------------------------------------------------- the frames
W_LEV = [0, 5, 10, 15, 20, 25]   # 10 m wind (m/s): the particles' colour classes
WF_LEV = [0, 2, 4, 6, 8, 10, 12, 15, 18, 22, 26]   # the wind film's fill: the radar's classes and colours (tools/radar_video.py)
WF_C = ['#eef3f8', '#cfe8f7', '#9ed3ef', '#63b7e2', '#3fa08f', '#8cc63f', '#f2d23f', '#f5933a', '#e0463b', '#a8235c', '#5e1a6e']
WF_BGR = np.array([[int(h[5:7], 16), int(h[3:5], 16), int(h[1:3], 16)] for h in WF_C], np.float32)
W_RGB = [(1.0, 1.0, 1.0), (0.80, 0.95, 1.0), (1.0, 0.92, 0.45), (1.0, 0.62, 0.25), (0.95, 0.30, 0.30), (0.85, 0.25, 0.75)]
NP, LIFE, TRAIL, FADE = 1800, 75, 14, 12   # 3 s per particle, 0.5 s fade in / out: nothing pops


def _bil(A, g, lon, lat):
    x = ((lon - g['lon0']) % 360) / g['d']; y = np.clip((g['lat0'] - lat) / g['d'], 0, g['H'] - 1.001); x0 = np.floor(x).astype(int); y0 = np.floor(y).astype(int); fx, fy = x - x0, y - y0
    x0 %= g['W']; x1 = (x0 + 1) % g['W']; y1 = y0 + 1
    return A[y0, x0] * (1 - fx) * (1 - fy) + A[y0, x1] * fx * (1 - fy) + A[y1, x0] * (1 - fx) * fy + A[y1, x1] * fx * fy


def screen_to_lonlat(G, sx, sy, cam):
    lon0, lat0, zoom = cam; k = G.ppd(zoom)
    return lon0 + (sx - G.W / 2) / k, imil(mil(lat0) + (G.H / 2 - sy) / k), np.ones(np.shape(sx), bool)


def screen_to_lonlat_globe(G, sx, sy, cam):
    lon0, lat0, zoom = cam; R = G.R0 * zoom; u = (sx - G.W / 2) / R; v = (G.H / 2 - sy) / R; r2 = u * u + v * v; ok = r2 < 0.97
    z = np.sqrt(np.clip(1 - r2, 0, 1)); p0 = math.radians(lat0)
    lat = np.degrees(np.arcsin(np.clip(z * math.sin(p0) + v * math.cos(p0), -1, 1))); lon = lon0 + np.degrees(np.arctan2(u, z * math.cos(p0) - v * math.sin(p0)))
    return lon, lat, ok


def wind(c, G, t, cam, Uf, Vf, fps, sc, mono=False):
    """the 10 m wind as particles with fading tails (no arrows); stateless: each particle is reborn every LIFE frames at a fixed random screen spot,
    so the video can be rendered in parallel pieces without a seam. Colour by speed (W_LEV)."""
    lon0, lat0, zoom = cam; f = int(round(t * fps)); i = np.arange(NP); off = (i * 7919) % LIFE; age = (f + off) % LIFE; cyc = (f + off) // LIFE
    h = (i * 73856093 ^ cyc * 19349663) & 0xffffffff; rx = (h % 10007) / 10007.0; ry = ((h // 10007) % 10009) / 10009.0
    lon, lat, ok = screen_to_lonlat(G, rx * G.W, ry * G.H, cam)
    kk = 0.03 / zoom; Pl = np.empty((LIFE + 1, NP)); Pa = np.empty((LIFE + 1, NP)); Pl[0], Pa[0] = lon, lat; spd = np.zeros(NP)
    for k in range(LIFE):
        u = _bil(Uf, G.D.g, lon, lat); v = _bil(Vf, G.D.g, lon, lat); act = k < age
        lon = np.where(act, lon + u * kk / np.maximum(np.cos(np.radians(lat)), 0.2), lon); lat = np.where(act, np.clip(lat + v * kk, -89, 89), lat); Pl[k + 1], Pa[k + 1] = lon, lat
        spd = np.where(act, np.hypot(u, v), spd)
    c.set_line_cap(cairo.LINE_CAP_ROUND); c.set_line_join(cairo.LINE_JOIN_ROUND); lw = 1.9 * sc
    life_a = np.minimum(1, np.minimum(age / FADE, (LIFE - age) / FADE))
    for j in np.nonzero(ok & (age >= 2))[0]:
        a0 = max(0, age[j] - TRAIL); seg_l = Pl[a0:age[j] + 1, j]; seg_a = Pa[a0:age[j] + 1, j]
        x, y, vis = G.project(np.radians(seg_l), np.radians(seg_a), lon0, lat0, zoom)
        if not vis.all() or (len(x) > 1 and np.abs(np.diff(x)).max() > G.W / 3): continue  # not across the map's seam
        col = (1, 1, 1) if (mono or spd[j] < 15) else (1.0, 0.62, 0.25) if spd[j] < 20 else (0.95, 0.25, 0.25); n_ = len(x); base = life_a[j] * min(1, 0.5 + spd[j] / 12)
        c.set_source_rgba(0.05, 0.08, 0.14, 0.45 * base); c.set_line_width(lw + 2.2 * sc); c.move_to(x[0], y[0])
        for q in range(1, n_): c.line_to(x[q], y[q])
        c.stroke()
        for q in range(1, n_):
            c.set_source_rgba(*col, base * (0.25 + 0.75 * q / (n_ - 1))); c.set_line_width(lw); c.move_to(x[q - 1], y[q - 1]); c.line_to(x[q], y[q]); c.stroke()


def ecmwf_line(start, hour, run):
    v = start + dt.timedelta(hours=hour); E = lambda x: f"{['Mon', 'Tue', 'Wed', 'Thu', 'Fri', 'Sat', 'Sun'][x.weekday()]} {x.day:02d} {['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec'][x.month - 1]} {x.year} {x.hour:02d} UTC"
    return f"Base time: {E(run)}   Valid time: {E(v)}   Step: +{(v - run).total_seconds() / 3600:.0f} h"


LG = {'uz': ('2 m balandlikdagi harorat, °C', '3 soatlik yog‘in, mm', 'yomg‘ir', 'qor', 'Bulutlilik, %', '10 m balandlikdagi shamol, m/s', 'kuchsiz', 'kuchli'),
      'ru': ('Температура на 2 м, °C', 'Осадки за 3 часа, мм', 'дождь', 'снег', 'Облачность, %', 'Ветер на 10 м, м/с', 'слабые', 'сильные'),
      'en': ('2 m temperature, °C', '3-hour precipitation, mm', 'rain', 'snow', 'Total cloud cover, %', '10 m wind speed, m/s', 'light', 'heavy')}


def legend_ecmwf(c, G, lang, sc):
    """the legend of an ECMWF chart: one white card, a stepped scale per parameter, the numbers on the class edges"""
    L = LG[lang]; W, H = G.W, G.H; x0, y0, wC, hC = 24 * sc, H - 214 * sc, 1010 * sc, 196 * sc
    c.set_source_rgba(0, 0, 0, 0.25); rrect(c, x0 + 3 * sc, y0 + 4 * sc, wC, hC, 10 * sc); c.fill()
    c.set_source_rgba(1, 1, 1, 0.96); rrect(c, x0, y0, wC, hC, 10 * sc); c.fill()
    ink = (0.08, 0.12, 0.2); mut = (0.36, 0.42, 0.5)
    def scale(xa, ya, wa, cols, edges, title, ha=16, alpha=None):
        font(c, 13.5 * sc); c.set_source_rgb(*ink); c.move_to(xa, ya - 6 * sc); c.show_text(title)
        n = len(cols); bw = wa / n
        for k_, col in enumerate(cols):
            a_ = 1 if alpha is None else alpha[k_]; c.set_source_rgba(col[0], col[1], col[2], a_); c.rectangle(xa + k_ * bw + 0.6 * sc, ya, bw - 1.2 * sc, ha * sc); c.fill()
        font(c, 11 * sc, False); c.set_source_rgb(*mut)
        for k_, e in enumerate(edges):
            if e is None: continue
            s_ = e if isinstance(e, str) else fmt_t(e) if isinstance(e, int) else f'{e:g}'; c.move_to(xa + (k_ + 1) * bw - tw(c, s_) / 2, ya + ha * sc + 13 * sc); c.show_text(s_)
    # temperature: 4 °C classes as on the map
    te = list(range(-28, 41, 4)); tcols = [tuple(T_LUT[int(np.clip((v + 30) / 72 * 255, 0, 255))] / 255) for v in [te[0] - 2] + [v + 2 for v in te]]
    scale(x0 + 18 * sc, y0 + 34 * sc, 470 * sc, tcols, [v if v % 8 == 0 else None for v in te], L[0])
    # precipitation: rain and snow rows, the radar classes
    xa, wa = x0 + 548 * sc, 440 * sc; n = len(RAIN_C)
    font(c, 13.5 * sc); c.set_source_rgb(*ink); c.move_to(xa, y0 + 28 * sc); c.show_text(L[1])
    font(c, 11 * sc, False); c.set_source_rgb(0.18, 0.49, 0.88); c.move_to(xa + wa - tw(c, L[7]) - tw(c, L[6]) - 10 * sc, y0 + 28 * sc); c.show_text(L[6])
    c.set_source_rgb(0.82, 0.10, 0.42); c.move_to(xa + wa - tw(c, L[7]), y0 + 28 * sc); c.show_text(L[7])
    for r_, (Lc, nm, yy) in enumerate(((RAIN_L, L[2], y0 + 34 * sc), (SNOW_L, L[3], y0 + 54 * sc))):
        for k_ in range(n): col = Lc[k_] / 255; c.set_source_rgba(col[0], col[1], col[2], max(0.55, col[3])); c.rectangle(xa + 46 * sc + k_ * (wa - 46 * sc) / n + 0.6 * sc, yy, (wa - 46 * sc) / n - 1.2 * sc, 16 * sc); c.fill()
        font(c, 11.5 * sc); c.set_source_rgb(*ink); c.move_to(xa, yy + 12.5 * sc); c.show_text(nm)
    font(c, 11 * sc, False); c.set_source_rgb(*mut)
    for k_, v in enumerate(P_LEV[1:]): s_ = f'{v:g}'; c.move_to(xa + 46 * sc + (k_ + 1) * (wa - 46 * sc) / n - tw(c, s_) / 2, y0 + 83 * sc); c.show_text(s_)
    # clouds
    scale(x0 + 18 * sc, y0 + 118 * sc, 300 * sc, [(0.86, 0.88, 0.91), (0.74, 0.77, 0.81), (0.62, 0.66, 0.71), (0.50, 0.55, 0.61)], [50, 70, 90, '100'], L[4])
    c.set_source_rgba(*mut, 0.6); c.set_line_width(0.6 * sc); c.rectangle(x0 + 18 * sc, y0 + 118 * sc, 300 * sc, 16 * sc); c.stroke()
    font(c, 11 * sc, False); c.set_source_rgb(*mut); c.move_to(x0 + 18 * sc - 8 * sc, y0 + 147 * sc); c.show_text('30')
    # wind: the particles' colours
    scale(x0 + 360 * sc, y0 + 118 * sc, 300 * sc, W_RGB, W_LEV[1:] + [None], L[5])
    c.set_source_rgba(*mut, 0.6); c.set_line_width(0.6 * sc); c.rectangle(x0 + 360 * sc, y0 + 118 * sc, 300 * sc, 16 * sc); c.stroke()
    # source
    font(c, 10.5 * sc, False); c.set_source_rgb(*mut); c.move_to(x0 + 700 * sc, y0 + 128 * sc); c.show_text('© ECMWF Open Data (CC-BY-4.0)')
    c.move_to(x0 + 700 * sc, y0 + 146 * sc); c.show_text('IFS HRES 0.25° · 3 h steps'); c.move_to(x0 + 700 * sc, y0 + 164 * sc); c.show_text('Earth: NASA Blue Marble')
    font(c, 10.5 * sc, False); c.set_source_rgb(*mut); c.move_to(x0 + 18 * sc, y0 + 184 * sc); c.show_text({'uz': 'shamol — zarrachalar oqimi, rangi tezlik bo‘yicha', 'ru': 'ветер — поток частиц, цвет по скорости', 'en': 'wind — moving particles, coloured by speed'}[lang])


def thunder(c, G, t, cam, hour, Rf, sc):
    """a yellow bolt with a dark outline where ECMWF has mucape ≥ 1000 J/kg and ≥ 1 mm in 3 h; on a lon/lat lattice (moves with the globe), softly flashing"""
    D = G.D
    if D.K is None: return
    lon0, lat0, zoom = cam; Kf = at(D, D.K, D.ts, hour)
    step = max(0.5, 2 ** round(math.log2(70 * sc / G.ppd(zoom))))  # degrees between bolts: ≈70 px, in powers of two (no creeping)
    la = np.arange(-60, 70, step); lo = np.arange(-180, 180, step); LO, LA = np.meshgrid(lo, la); LO = LO.ravel(); LA = LA.ravel()
    x, y, v = G.project(np.radians(LO), np.radians(LA), lon0, lat0, zoom); m = v & (x > 0) & (x < G.W) & (y > 0) & (y < G.H)
    if not m.any(): return
    LO, LA, x, y = LO[m], LA[m], x[m], y[m]
    k = _bil(Kf, D.g, LO, LA); r = _bil(Rf, D.g, LO, LA) * 3; hit = (k >= 1000) & (r >= 1)
    for xi, yi, lo_, la_ in zip(x[hit], y[hit], LO[hit], LA[hit]):
        ph = (t * 1.1 + (lo_ * 0.37 + la_ * 0.71) % 1.0) % 1.6; a = 1.0 if ph < 0.18 else 0.75
        s_ = 26 * sc; c.save(); c.translate(xi, yi)
        c.move_to(0.10 * s_, -0.50 * s_); c.line_to(-0.22 * s_, 0.06 * s_); c.line_to(0.0, 0.06 * s_); c.line_to(-0.12 * s_, 0.52 * s_); c.line_to(0.26 * s_, -0.08 * s_); c.line_to(0.04 * s_, -0.08 * s_); c.line_to(0.20 * s_, -0.50 * s_); c.close_path()
        c.set_source_rgba(0.1, 0.1, 0.15, 0.85 * a); c.set_line_width(2.4 * sc); c.stroke_preserve(); c.set_source_rgba(1.0, 0.85, 0.1, a); c.fill(); c.restore()


HL = {'uz': ('L', 'H'), 'ru': ('Н', 'В'), 'en': ('L', 'H')}


ISO_LAB = []
TF_NOW = {}


def _tf(D, hour):
    TF_NOW.update(h=hour, T=at(D, D.T, D.ts, hour)); return TF_NOW['T']


def pressure(c, G, t, cam, hour, sc, lang):
    """v3, like BBC: isobars every 4 hPa (white with a dark edge; 1012 and 1028 a little thicker) and the centres L / H of ECMWF mean sea-level pressure.
    Worked on a 1° grid in lon / lat and projected, so they move with the map; a centre's letter fades in and out with its depth (no popping)."""
    D = G.D
    if getattr(D, 'P', None) is None: return
    from skimage import measure
    lon0, lat0, zoom = cam; Pf = at(D, D.P, D.ts, hour).astype(np.float32); g = D.g; f = max(1, int(round(1.0 / g['d'])))
    Pc = cv2.resize(Pf, (Pf.shape[1] // f, Pf.shape[0] // f), interpolation=cv2.INTER_AREA); Pc = cv2.GaussianBlur(Pc, (0, 0), 1.6)
    d1 = 360 / Pc.shape[1]; lat_of = lambda r: 90 - r * (180 / (Pc.shape[0] - 1)) if False else g['lat0'] - (r + 0.5) * d1; lon_of = lambda q: g['lon0'] + (q + 0.5) * d1
    c.set_line_join(cairo.LINE_JOIN_ROUND); c.set_line_cap(cairo.LINE_CAP_ROUND)
    lo_, hi_ = int(np.nanmin(Pc) // 4 * 4), int(np.nanmax(Pc) // 4 * 4 + 4)
    step = 8 if (zoom < 2.0 and PRODUCT != 'pr') or zoom < 1.4 else 4    # 20.12.2026: on the whole world every 8 hPa, so the map stays clean (the cyclones film: 4 hPa from zoom 1.4)
    lo_ = lo_ // step * step; ISO_LAB.clear()
    for lev in range(lo_, hi_ + 1, step):
        for cs in measure.find_contours(Pc, lev):
            if len(cs) < 6: continue
            la = lat_of(cs[:, 0]); lo = lon_of(cs[:, 1]); m = np.abs(la) < 80
            x, y, v = G.project(np.radians(lo), np.radians(la), lon0, lat0, zoom)
            ok = v & m & (x > -50) & (x < G.W + 50) & (y > -50) & (y < G.H + 50)
            if ok.sum() < 3: continue
            brk = np.r_[True, (np.abs(np.diff(x)) > G.W / 3) | ~ok[1:] | ~ok[:-1]]
            if PRODUCT == 'pr':   # the weather-office chart: thin dark isobars, every 20 hPa a little bolder, the value written on the line
                if lev >= 1028 and lev % 8 == 4 or lev <= 996 and lev % 8 == 4:   # the TV chart: the high's (and the deep low's) body outlined with a thick soft line
                    c.set_line_width(7 * sc); c.set_source_rgba(*((0.18, 0.42, 0.95) if lev >= 1028 else (0.9, 0.25, 0.25)), 0.75)
                    for i in range(len(x)):
                        if not ok[i]: continue
                        if brk[i]: c.move_to(x[i], y[i])
                        else: c.line_to(x[i], y[i])
                    c.stroke()
                c.set_line_width((1.9 if lev % 20 == 0 else 1.1) * sc); c.set_source_rgba(0.12, 0.17, 0.27, 0.78 if lev % 20 == 0 else 0.55)
                for i in range(len(x)):
                    if not ok[i]: continue
                    if brk[i]: c.move_to(x[i], y[i])
                    else: c.line_to(x[i], y[i])
                c.stroke()
                if ok.sum() > 40 and lev % 8 == 0:
                    ii = np.nonzero(ok)[0]; j = ii[len(ii) // 2]; xl, yl = float(x[j]), float(y[j])
                    if 40 * sc < xl < G.W - 40 * sc and 130 * sc < yl < G.H - LEG_H * sc and all(math.hypot(xl - a_, yl - b_) > 140 * sc for a_, b_ in ISO_LAB):
                        ISO_LAB.append((xl, yl)); font(c, 12 * sc); s_ = str(lev); w_ = tw(c, s_)
                        c.set_source_rgba(0.98, 0.98, 0.97, 0.95); rrect(c, xl - w_ / 2 - 4 * sc, yl - 9 * sc, w_ + 8 * sc, 18 * sc, 4 * sc); c.fill()
                        c.set_source_rgba(0.12, 0.17, 0.27, 0.95); c.move_to(xl - w_ / 2, yl + 4.5 * sc); c.show_text(s_)
                continue
            for wdt, col in ((2.4, (0.05, 0.08, 0.14, 0.16)), (1.5 if lev in (1012, 1028) else 1.0, (1, 1, 1, 0.55))):
                c.set_line_width(wdt * sc); c.set_source_rgba(*col)
                for i in range(len(x)):
                    if not ok[i]: continue
                    if brk[i]: c.move_to(x[i], y[i])
                    else: c.line_to(x[i], y[i])
                c.stroke()
    # the centres
    k9 = np.ones((9, 9), np.uint8); k15 = np.ones((15, 15), np.uint8)
    mn = cv2.erode(Pc, k9); mx = cv2.dilate(Pc, k9); depL = cv2.dilate(Pc, k15) - Pc; depH = Pc - cv2.erode(Pc, k15)
    cand = [('L', r, q, depL[r, q]) for r, q in zip(*np.nonzero((Pc <= mn + 1e-3) & (depL >= 3)))] + [('H', r, q, depH[r, q]) for r, q in zip(*np.nonzero((Pc >= mx - 1e-3) & (depH >= 3)))]
    cand.sort(key=lambda z: -z[3]); kept = []
    def sub(r, q):   # the centre between the grid points (a parabola through the neighbours): the badges glide instead of jumping by 1°
        if 0 < r < Pc.shape[0] - 1: a_, b_, c_ = Pc[r - 1, q], Pc[r, q], Pc[r + 1, q]; d_ = a_ - 2 * b_ + c_; r = r + (float(np.clip(0.5 * (a_ - c_) / d_, -0.5, 0.5)) if abs(d_) > 1e-6 else 0)
        q0 = int(q); qa, qc = (q0 - 1) % Pc.shape[1], (q0 + 1) % Pc.shape[1]; a_, b_, c_ = Pc[int(round(r)), qa], Pc[int(round(r)), q0], Pc[int(round(r)), qc]; d_ = a_ - 2 * b_ + c_
        return r, q + (float(np.clip(0.5 * (a_ - c_) / d_, -0.5, 0.5)) if abs(d_) > 1e-6 else 0)
    for kd, r, q, dep in cand:
        rf, qf = sub(r, q); la, lo = lat_of(rf), lon_of(qf)
        nms = max(14.0, 38.0 / max(1.0, zoom) ** 0.5)
        if abs(la) > 72 or (kd == 'L' and abs(la) < 18) or dep < (DEPMIN if PRODUCT == 'pr' else 5) or any(abs(la - a) < nms and abs(((lo - b + 180) % 360) - 180) < nms * 1.4 for _, a, b, _ in kept): continue
        if PRODUCT == 'pr':   # 21.12.2026: the limit counts only the centres on screen (a deep low far away must not push the Siberian high out),
            # and a weak «low» inside a high (or a weak «high») is not called a cyclone (anticyclone)
            pv_ = float(Pc[r, q]); xv, yv, vv = G.project(np.radians(np.array([lo])), np.radians(np.array([la])), lon0, lat0, zoom)
            if not vv[0] or not (30 < xv[0] < G.W - 30 and 120 * sc < yv[0] < G.H - 30): continue
            if (kd == 'L' and pv_ > 1008) or (kd == 'H' and pv_ < 1022): continue
        kept.append((kd, la, lo, dep))
        if len(kept) >= (8 if PRODUCT == 'pr' else 9): break   # 21.12.2026: fewer, only the strong ones — easy to read
    for kd, la, lo, dep in kept:
        x, y, v = G.project(np.radians(np.array([lo])), np.radians(np.array([la])), lon0, lat0, zoom); x, y = float(x[0]), float(y[0])
        if not v[0] or not (30 < x < G.W - 30 and 120 * sc < y < G.H - 30) or (x < 1060 * sc and y > G.H - LEG_H * sc): continue
        a = float(np.clip((dep - 5) / 4, 0, 1))
        if a <= 0.02: continue
        cyclone(c, x, y, kd, HL[lang][0 if kd == 'L' else 1], f'{_bil(Pf, g, np.array([lo]), np.array([la]))[0]:.0f}', dep, la, t, sc, a)
        if PRODUCT == 'pr': temp_ring(c, G, cam, TF_NOW.get('T') if TF_NOW.get('h') == hour else _tf(D, hour), la, lo, dep, sc, a)
        if PRODUCT == 'pr':   # the name next to the letter: «Антициклон · Сибирь»
            nm_ = {'ru': ('Циклон', 'Антициклон'), 'uz': ('Siklon', 'Antisiklon'), 'en': ('Low', 'High')}[lang][0 if kd == 'L' else 1] + ' · ' + place(la, lo, lang)
            font(c, 15 * sc); w_ = tw(c, nm_); xx = x + 34 * sc if x + 34 * sc + w_ < G.W - 20 * sc else x - 34 * sc - w_ - 12 * sc
            c.set_source_rgba(1, 1, 1, 0.88 * a); rrect(c, xx, y - 26 * sc, w_ + 12 * sc, 22 * sc, 6 * sc); c.fill()
            c.set_source_rgba(*((0.75, 0.12, 0.15) if kd == 'L' else (0.12, 0.3, 0.75)), a); c.move_to(xx + 6 * sc, y - 10 * sc); c.show_text(nm_)


def cyclone(c, x, y, kd, ch, ptxt, dep, la, t, sc, a):
    """a cyclone (L) as a red badge with spiral arms turning the way the wind turns (anticlockwise in the north), an anticyclone (H) as a calm blue badge;
    the pressure in a small pill below. The deeper the centre, the bigger and the more arms."""
    L = kd == 'L'; col = (0.85, 0.18, 0.2) if L else (0.16, 0.38, 0.86); r = (22 + min(10, dep * 0.6)) * sc
    if PRODUCT == 'pr':   # 21.12.2026: as the weather offices draw it — a big bold letter in its colour with a white edge, the value under it
        c.save(); sz = (40 + min(16, dep * 0.9)) * sc; font(c, sz); w = tw(c, ch)
        c.move_to(x - w / 2, y + sz * 0.36); c.text_path(ch); c.set_line_join(cairo.LINE_JOIN_ROUND); c.set_line_width(7 * sc); c.set_source_rgba(1, 1, 1, 0.92 * a); c.stroke_preserve()
        c.set_source_rgba(*col, a); c.fill()
        font(c, 15 * sc); w2 = tw(c, ptxt); c.move_to(x - w2 / 2, y + sz * 0.36 + 20 * sc); c.text_path(ptxt); c.set_line_width(4 * sc); c.set_source_rgba(1, 1, 1, 0.9 * a); c.stroke_preserve()
        c.set_source_rgba(*col, a); c.fill(); c.restore(); return
    c.save()
    if L:  # the spiral arms: 3 arcs around the centre, turning slowly
        sgn = 1 if la >= 0 else -1; rot = -sgn * t * 0.9
        for k in range(3):
            c.new_path(); a0 = rot + k * 2 * math.pi / 3
            for i in range(26):
                th = a0 + sgn * i * 0.09; rr = r * 1.15 + i * 1.7 * sc; px, py = x + rr * math.cos(th), y - rr * math.sin(th)
                (c.move_to if i == 0 else c.line_to)(px, py)
            c.set_line_cap(cairo.LINE_CAP_ROUND); c.set_line_width(4.5 * sc); c.set_source_rgba(*col, 0.55 * a); c.stroke()
    else:  # a soft halo
        c.new_path(); c.arc(x, y, r * 1.55, 0, 2 * math.pi); c.set_source_rgba(*col, 0.12 * a); c.fill()
    c.new_path(); c.arc(x + 1.5 * sc, y + 2.5 * sc, r, 0, 2 * math.pi); c.set_source_rgba(0, 0, 0, 0.25 * a); c.fill()
    c.new_path(); c.arc(x, y, r, 0, 2 * math.pi); c.set_source_rgba(*col, 0.95 * a); c.fill_preserve(); c.set_source_rgba(1, 1, 1, 0.95 * a); c.set_line_width(2.5 * sc); c.stroke()
    font(c, r * 1.15); w = tw(c, ch); c.move_to(x - w / 2, y + r * 0.42); c.set_source_rgba(1, 1, 1, a); c.show_text(ch)
    font(c, 13 * sc); w = tw(c, ptxt) + 12 * sc; rrect(c, x - w / 2, y + r + 4 * sc, w, 20 * sc, 10 * sc); c.set_source_rgba(1, 1, 1, 0.9 * a); c.fill()
    c.set_source_rgba(0.08, 0.12, 0.2, a); c.move_to(x - w / 2 + 6 * sc, y + r + 19 * sc); c.show_text(ptxt); c.restore()


def wx_kind(D, Tf, Rf, Cf, Kf, la, lo):
    r3 = float(point(D, Rf, la, lo)) * 3; tt = float(point(D, Tf, la, lo)); cc = float(point(D, Cf, la, lo)); k = float(point(D, Kf, la, lo)) if Kf is not None else 0
    if r3 >= 1 and k >= 1000: return 'thunder'
    if r3 >= 0.3: return 'snow' if tt < 0.5 else 'rain'
    return 'cloud' if cc >= 70 else 'partly' if cc >= 30 else 'sun'


def tbox_rgb(v):  # the temperature square as on BBC: blue below 0, green to 10, yellow to 20, orange above (text dark on light)
    if v <= -10: return (0.16, 0.3, 0.72), (1, 1, 1)
    if v <= 0: return (0.3, 0.55, 0.92), (1, 1, 1)
    if v <= 10: return (0.55, 0.8, 0.42), (0.08, 0.12, 0.2)
    if v <= 20: return (0.98, 0.83, 0.25), (0.08, 0.12, 0.2)
    return (0.97, 0.55, 0.18), (0.08, 0.12, 0.2)


DEPMIN = float(os.environ.get('GLOBE_DEPMIN', '8'))   # the depth (hPa) a centre needs to be drawn in the cyclones film
TP_STOPS = [(-30, (110, 30, 60)), (-20, (150, 50, 40)), (-10, (215, 110, 50)), (0, (240, 200, 150)), (8, (120, 205, 120)), (16, (60, 210, 235)), (24, (40, 150, 245)), (32, (40, 70, 220))]   # BGR


SYN = [(-35, (150, 60, 40)), (-22, (200, 95, 45)), (-10, (225, 150, 70)), (0, (230, 205, 95)), (8, (175, 215, 120)), (16, (110, 205, 140)), (24, (80, 200, 225)), (32, (60, 140, 235))]   # BGR


def syn_bgr(tt):
    xs = np.array([a for a, _ in SYN], np.float32); out = np.empty(tt.shape + (3,), np.float32)
    for k in range(3): out[..., k] = np.interp(tt, xs, np.array([c[k] for _, c in SYN], np.float32))
    return out


def temp_bgr(tt):
    """the temperature as a colour (BGR, float), the weather-office ramp: violet-blue frost, light blue near 0, green mild, yellow warm, orange-red hot"""
    xs = np.array([a for a, _ in TP_STOPS], np.float32); out = np.empty(tt.shape + (3,), np.float32)
    for k in range(3): out[..., k] = np.interp(tt, xs, np.array([c[k] for _, c in TP_STOPS], np.float32))
    return out


_CM = {}


def cyc_mask(D, hour):
    """0…1 on the data grid: inside the strong centres at this hour (their radius grows with their depth), soft at the edge; None when there are none"""
    key = round(hour * 4) / 4
    if key in _CM: return _CM[key]
    cs = []
    for tr in TRACKS:
        P_ = tr['pts']
        if not (P_[0][0] <= hour <= P_[-1][0]): continue
        k = max(0, min(len(P_) - 2, int(np.searchsorted([p[0] for p in P_], hour)) - 1)); p0, p1 = P_[k], P_[k + 1]; w = (hour - p0[0]) / max(1e-6, p1[0] - p0[0])
        la = p0[2] + (p1[2] - p0[2]) * w; lo = p0[3] + ((((p1[3] - p0[3]) + 180) % 360) - 180) * w; dep = p0[5] + (p1[5] - p0[5]) * w
        if dep >= DEPMIN: cs.append((la, lo, 8 + min(9, dep * 0.45), min(1.0, (dep - DEPMIN) / 4 + 0.35)))
    if not cs: _CM[key] = None; return None
    g = D.g; H, W = D.T.shape[1:]; f = max(1, int(round(1.0 / g['d']))); h, w_ = H // f, W // f
    la_ = g['lat0'] - (np.arange(h) + 0.5) * g['d'] * f; lo_ = g['lon0'] + (np.arange(w_) + 0.5) * g['d'] * f; LO, LA = np.meshgrid(lo_, la_); M = np.zeros((h, w_), np.float32)
    for la, lo, R, a in cs:
        d = np.hypot(LA - la, ((((LO - lo) + 180) % 360) - 180) * np.cos(np.radians(la))); M = np.maximum(M, a * np.clip(1.25 - d / R, 0, 1) ** 1.5)
    M = cv2.resize(cv2.GaussianBlur(M, (0, 0), 1.2), (W, H), interpolation=cv2.INTER_LINEAR); _CM.clear(); _CM[key] = M; return M


def temp_ring(c, G, cam, Tf, la, lo, dep, sc, a):
    """around a centre: the warmest and the coldest air at its edge, as two temperature squares (where the warmth and the cold come from)"""
    lon0, lat0, zoom = cam; R = 8 + min(9, dep * 0.45); vals = []
    for k in range(16):
        th = k * math.pi / 8; pla = la + R * 0.8 * math.sin(th); plo = lo + R * 0.8 * math.cos(th) / max(0.25, math.cos(math.radians(la)))
        if abs(pla) > 80: continue
        vals.append((float(point(G.D, Tf, pla, plo)), pla, plo))
    if len(vals) < 4: return
    for v, pla, plo in (max(vals), min(vals)):
        x, y, ok = G.project(np.radians(np.array([plo])), np.radians(np.array([pla])), lon0, lat0, zoom); x, y = float(x[0]), float(y[0])
        if not ok[0] or not (30 < x < G.W - 30 and 130 * sc < y < G.H - LEG_H * sc): continue
        bg, fg = tbox_rgb(v); s_ = f"{v:+.0f}°".replace('-', '−').replace('+0°', '0°').replace('−0°', '0°'); font(c, 15 * sc); w = tw(c, s_) + 12 * sc
        c.set_source_rgba(0, 0, 0, 0.25 * a); rrect(c, x - w / 2 + 1.5 * sc, y - 11 * sc + 2 * sc, w, 24 * sc, 5 * sc); c.fill()
        c.set_source_rgba(*bg, a); rrect(c, x - w / 2, y - 11 * sc, w, 24 * sc, 5 * sc); c.fill(); c.set_source_rgba(*fg, a); c.move_to(x - w / 2 + 6 * sc, y + 6 * sc); c.show_text(s_)


def wx_label(c, x, y, name, kind, sc, a, side, t, temp=None):
    """the weather symbol of this hour in a square on the point, the temperature in a coloured square and the name in a tag beside it (BBC style)"""
    s = 34 * sc; c.save(); c.push_group()
    font(c, 16 * sc, False); nw = tw(c, name); pad = 8 * sc; h = 26 * sc
    if temp is not None:
        tv = f"{round(temp):d}".replace('-', '−'); font(c, 17 * sc, True); tw_ = max(h, tw(c, tv) + 10 * sc); font(c, 16 * sc, False)
    else: tw_ = 0
    sd, dy = side; ty = y + dy * sc; bx = x + s / 2 + 3 * sc + tw_ if sd > 0 else x - s / 2 - 3 * sc - nw - 2 * pad - tw_
    c.set_source_rgba(0, 0, 0, 0.25); rrect(c, bx + 1.5 * sc, ty - h / 2 + 2 * sc, nw + 2 * pad, h, 4 * sc); c.fill()
    c.set_source_rgba(1, 1, 1, 0.95); rrect(c, bx, ty - h / 2, nw + 2 * pad, h, 4 * sc); c.fill()
    c.set_source_rgb(0.08, 0.12, 0.2); c.move_to(bx + pad, ty + 6 * sc); c.show_text(name)
    if temp is not None:
        qx = x + s / 2 + 2 * sc if sd > 0 else x - s / 2 - 2 * sc - tw_; bg, fg = tbox_rgb(temp)
        c.set_source_rgba(0, 0, 0, 0.25); rrect(c, qx + 1.5 * sc, ty - h / 2 + 2 * sc, tw_, h, 4 * sc); c.fill()
        c.set_source_rgb(*bg); rrect(c, qx, ty - h / 2, tw_, h, 4 * sc); c.fill()
        font(c, 17 * sc, True); c.set_source_rgb(*fg); c.move_to(qx + (tw_ - tw(c, tv)) / 2, ty + 6 * sc); c.show_text(tv); font(c, 16 * sc, False)
    c.set_source_rgba(0, 0, 0, 0.3); rrect(c, x - s / 2 + 2 * sc, y - s / 2 + 3 * sc, s, s, 7 * sc); c.fill()
    c.set_source_rgb(*NAVY); rrect(c, x - s / 2, y - s / 2, s, s, 7 * sc); c.fill()
    icon(c, kind, x, y + 1 * sc, s * 0.82, t)
    c.pop_group_to_source(); c.paint_with_alpha(a); c.restore()


LEG_H = 240   # the room the legend and the comment keep at the bottom (px at scale 1)
CHART_H = 196   # 21.12.2026 18:33 (the owner: «когда остановится в Узбекистане, внизу нужна динамика»): the tour's Tashkent chart; the legend and the comment rise above it


def lift(t):
    """px (scale 1) the bottom cards rise by: the chart's height while the tour stays over Uzbekistan, eased in and out"""
    if not TOUR: return 0.0
    g = seg_at(t)
    if g[5] != 4: return 0.0
    return CHART_H * ease(min(1, (t - g[0]) / 0.7, (g[1] - t) / 0.5))

# ---------------------------------------------------------------- 21.12.2026: the cyclones and anticyclones film (BBC) — the centres' paths and the comments
PLACES = [  # (lat, lon, uz, ru, en): where a centre or an event is, in words
    (62, 95, 'Sibir', 'Сибирь', 'Siberia'), (48, 103, 'Mo‘g‘uliston', 'Монголия', 'Mongolia'), (48, 68, 'Qozog‘iston', 'Казахстан', 'Kazakhstan'), (41, 64, 'O‘zbekiston', 'Узбекистан', 'Uzbekistan'),
    (58, 60, 'Ural', 'Урал', 'the Urals'), (55, 38, 'Rossiyaning markazi', 'центр России', 'central Russia'), (64, 15, 'Skandinaviya', 'Скандинавия', 'Scandinavia'), (64, -20, 'Islandiya', 'Исландия', 'Iceland'),
    (55, -4, 'Britaniya', 'Британия', 'Britain'), (47, 2, 'Fransiya', 'Франция', 'France'), (50, 15, 'Markaziy Yevropa', 'Центральная Европа', 'central Europe'), (45, -35, 'Atlantika', 'Атлантика', 'the Atlantic'),
    (38, 16, 'O‘rta yer dengizi', 'Средиземноморье', 'the Mediterranean'), (43, 35, 'Qora dengiz', 'Чёрное море', 'the Black Sea'), (42, 51, 'Kaspiy', 'Каспий', 'the Caspian'), (73, 60, 'Kara dengizi', 'Карское море', 'the Kara Sea'),
    (72, -40, 'Grenlandiya', 'Гренландия', 'Greenland'), (62, -150, 'Alyaska', 'Аляска', 'Alaska'), (58, -100, 'Kanada', 'Канада', 'Canada'), (46, -84, 'Buyuk ko‘llar', 'Великие озёра', 'the Great Lakes'),
    (38, -78, 'AQSH sharqi', 'восток США', 'the eastern US'), (40, -112, 'AQSH g‘arbi', 'запад США', 'the western US'), (45, -165, 'Tinch okeanining shimoli', 'север Тихого океана', 'the North Pacific'),
    (45, 165, 'Tinch okeanining shimoli', 'север Тихого океана', 'the North Pacific'), (40, 135, 'Yaponiya', 'Япония', 'Japan'), (35, 108, 'Xitoy', 'Китай', 'China'), (33, 88, 'Tibet', 'Тибет', 'Tibet'),
    (24, 10, 'Sahroi Kabir', 'Сахара', 'the Sahara'), (24, 46, 'Arabiston', 'Аравия', 'Arabia'), (32, 54, 'Eron', 'Иран', 'Iran'), (22, 79, 'Hindiston', 'Индия', 'India'), (23, -102, 'Meksika', 'Мексика', 'Mexico'),
    (-15, -55, 'Braziliya', 'Бразилия', 'Brazil'), (-40, -65, 'Argentina', 'Аргентина', 'Argentina'), (-25, 135, 'Avstraliya', 'Австралия', 'Australia'), (-50, 20, 'Janubiy okean', 'Южный океан', 'the Southern Ocean'),
    (-50, 120, 'Janubiy okean', 'Южный океан', 'the Southern Ocean'), (-50, -100, 'Janubiy okean', 'Южный океан', 'the Southern Ocean'), (5, 20, 'Afrika', 'Африка', 'Africa'), (-25, 25, 'Janubiy Afrika', 'юг Африки', 'southern Africa'),
    (15, -75, 'Karib dengizi', 'Карибское море', 'the Caribbean'), (12, -40, 'tropik Atlantika', 'тропическая Атлантика', 'the tropical Atlantic'), (14, -87, 'Markaziy Amerika', 'Центральная Америка', 'Central America'),
    (6, -66, 'Venesuela', 'Венесуэла', 'Venezuela'), (3, -74, 'Kolumbiya', 'Колумбия', 'Colombia'), (-10, -75, 'Peru', 'Перу', 'Peru'), (-32, -71, 'Chili', 'Чили', 'Chile'), (-3, -60, 'Amazoniya', 'Амазония', 'Amazonia'),
    (0, -120, 'Tinch okeanining tropigi', 'тропики Тихого океана', 'the tropical Pacific'), (5, 160, 'Tinch okeanining tropigi', 'тропики Тихого океана', 'the tropical Pacific'), (20, -155, 'Gavayi', 'Гавайи', 'Hawaii'),
    (-10, 75, 'Hind okeani', 'Индийский океан', 'the Indian Ocean'), (-2, 115, 'Indoneziya', 'Индонезия', 'Indonesia'), (12, 122, 'Filippin', 'Филиппины', 'the Philippines'), (15, 100, 'Hindixitoy', 'Индокитай', 'Indochina'),
    (12, 88, 'Bengal qo‘ltig‘i', 'Бенгальский залив', 'the Bay of Bengal'), (15, 65, 'Arab dengizi', 'Аравийское море', 'the Arabian Sea'), (-20, 47, 'Madagaskar', 'Мадагаскар', 'Madagascar'), (8, -5, 'G‘arbiy Afrika', 'Западная Африка', 'West Africa'),
    (0, 40, 'Sharqiy Afrika', 'Восточная Африка', 'East Africa'), (-40, 172, 'Yangi Zelandiya', 'Новая Зеландия', 'New Zealand'), (55, -135, 'Alyaska ko‘rfazi', 'залив Аляска', 'the Gulf of Alaska'), (35, -45, 'Azor orollari', 'Азорские острова', 'the Azores'),
    (68, 140, 'Yoqutiya', 'Якутия', 'Yakutia'), (66, 175, 'Chukotka', 'Чукотка', 'Chukotka'), (52, 85, 'Oltoy', 'Алтай', 'Altai'), (39, 35, 'Turkiya', 'Турция', 'Turkey')]


def place(la, lo, lang):
    i = LI[lang] - 2; best = min(PLACES, key=lambda p: (p[0] - la) ** 2 + ((((p[1] - lo) + 180) % 360 - 180) * math.cos(math.radians(la))) ** 2)
    return best[2 + i]


def centres(D, hour):
    """the lows (L) and highs (H) of the sea-level pressure at an hour: (kind, lat, lon, hPa, depth), as pressure() finds them"""
    g = D.g; f = max(1, int(round(1.0 / g['d']))); Pf = at(D, D.P, D.ts, hour).astype(np.float32)
    Pc = cv2.GaussianBlur(cv2.resize(Pf, (Pf.shape[1] // f, Pf.shape[0] // f), interpolation=cv2.INTER_AREA), (0, 0), 1.6); d1 = 360 / Pc.shape[1]
    k9 = np.ones((9, 9), np.uint8); k15 = np.ones((15, 15), np.uint8); mn = cv2.erode(Pc, k9); mx = cv2.dilate(Pc, k9); dL = cv2.dilate(Pc, k15) - Pc; dH = Pc - cv2.erode(Pc, k15)
    out = []
    for kd, msk, dep in (('L', (Pc <= mn + 1e-3) & (dL >= 5), dL), ('H', (Pc >= mx - 1e-3) & (dH >= 5), dH)):
        for r, q in zip(*np.nonzero(msk)):
            la = g['lat0'] - (r + 0.5) * d1; lo = g['lon0'] + (q + 0.5) * d1
            if abs(la) > 72 or (kd == 'L' and abs(la) < 18): continue
            out.append((kd, float(la), float(((lo + 180) % 360) - 180), float(Pc[r, q]), float(dep[r, q])))
    return out


TRACKS = []


def build_tracks(D, h0, hours=WEEK):
    """every centre followed through the week, 3 h by 3 h (the nearest centre of the same kind within 7°)"""
    TRACKS.clear()
    for h in np.arange(h0, h0 + hours + 0.1, 3.0):
        cs = centres(D, h); used = set()
        for tr in TRACKS:
            if tr['end'] != h - 3: continue
            _, la0, lo0, _, _ = tr['pts'][-1][1:]; kd0 = tr['pts'][-1][1]
            best = None
            for j, c_ in enumerate(cs):
                if j in used or c_[0] != kd0: continue
                dd = math.hypot(c_[1] - la0, (((c_[2] - lo0) + 180) % 360 - 180) * math.cos(math.radians(la0)))
                if dd <= 7 and (best is None or dd < best[0]): best = (dd, j)
            if best: used.add(best[1]); tr['pts'].append((h,) + cs[best[1]]); tr['end'] = h
        for j, c_ in enumerate(cs):
            if j not in used: TRACKS.append(dict(end=h, pts=[(h,) + c_]))
    TRACKS[:] = [t_ for t_ in TRACKS if len(t_['pts']) >= 5]


def trails(c, G, cam, hour, sc):
    """the path each living centre has walked so far: a soft dotted line in its colour"""
    lon0, lat0, zoom = cam
    for tr in TRACKS:
        P_ = [p for p in tr['pts'] if p[0] <= hour]
        if len(P_) < 2 or tr['end'] < hour - 3 or tr['pts'][0][0] > hour: continue
        col = (0.85, 0.18, 0.2) if P_[-1][1] == 'L' else (0.16, 0.38, 0.86)
        la = np.array([p[2] for p in P_]); lo = np.array([p[3] for p in P_]); x, y, v = G.project(np.radians(lo), np.radians(la), lon0, lat0, zoom)
        c.set_line_cap(cairo.LINE_CAP_ROUND); c.set_dash([2 * sc, 7 * sc])
        for wdt, cc_ in ((4, (1, 1, 1, 0.45)), (2.2, (*col, 0.55))):
            c.set_line_width(wdt * sc); c.set_source_rgba(*cc_); c.new_path(); prev = None
            for i in range(len(x)):
                if not v[i]: prev = None; continue
                if prev is not None and abs(x[i] - prev) < G.W / 3: c.line_to(x[i], y[i])
                else: c.move_to(x[i], y[i])
                prev = x[i]
            c.stroke()
        c.set_dash([])
        F_ = [p for p in tr['pts'] if hour <= p[0] <= hour + 24]   # where it goes in the next 24 h: a solid arrow
        if len(F_) >= 3:
            la2 = np.array([p[2] for p in F_]); lo2 = np.array([p[3] for p in F_]); x2, y2, v2 = G.project(np.radians(lo2), np.radians(la2), lon0, lat0, zoom)
            if v2.all() and np.abs(np.diff(x2)).max() < G.W / 3 and math.hypot(x2[-1] - x2[0], y2[-1] - y2[0]) > 25 * sc:
                c.set_line_width(3.2 * sc); c.set_source_rgba(*col, 0.85); c.move_to(x2[0], y2[0])
                for i in range(1, len(x2)): c.line_to(x2[i], y2[i])
                c.stroke(); ang = math.atan2(y2[-1] - y2[-2], x2[-1] - x2[-2]); hl_ = 13 * sc
                c.move_to(x2[-1] + 3 * sc * math.cos(ang), y2[-1] + 3 * sc * math.sin(ang)); c.line_to(x2[-1] - hl_ * math.cos(ang - 0.45), y2[-1] - hl_ * math.sin(ang - 0.45)); c.line_to(x2[-1] - hl_ * math.cos(ang + 0.45), y2[-1] - hl_ * math.sin(ang + 0.45)); c.close_path(); c.fill()


_UZR = []


def uz_outline(c, G, cam, sc):
    """Uzbekistan's border in bold red, as on the TV chart"""
    if not _UZR: _UZR.extend(np.asarray(r, float) for r in json.load(open(ROOT / 'prob' / 'geo_world.json'))['countries']['UZ']['rings'])
    lon0, lat0, zoom = cam
    for a in _UZR:
        x, y, v = G.project(np.radians(a[:, 0]), np.radians(a[:, 1]), lon0, lat0, zoom)
        if not v.all() or np.abs(np.diff(x)).max() > G.W / 3: continue
        for wdt, col in ((5.5, (1, 1, 1, 0.8)), (3.0, (0.86, 0.12, 0.12, 0.95))):
            c.set_line_width(wdt * sc); c.set_source_rgba(*col); c.move_to(x[0], y[0])
            for i in range(1, len(x)): c.line_to(x[i], y[i])
            c.close_path(); c.stroke()


COMMENTS = {}


def comment_text(G, t, cam, lang, Tf, Rf):
    """two short lines about what this part of the film shows, from the data (BBC: the presenter's words, written)"""
    g = seg_at(t); u = (t - g[0]) / max(1e-6, g[1] - g[0]); half = 0 if u < 0.5 else 1
    key = (g[0], half, lang, PRODUCT)
    if key in COMMENTS: return COMMENTS[key]
    lon0, lat0, zoom = cam; D = G.D; h = CTX['h0'] + (g[3] + (g[4] - g[3]) * (0.25 if half == 0 else 0.75))
    def inview(la, lo):
        x, y, v = G.project(np.radians(np.array([lo])), np.radians(np.array([la])), lon0, lat0, zoom)
        return bool(v[0]) and 40 < x[0] < G.W - 40 and 140 < y[0] < G.H - LEG_H
    R = {'uz': dict(H='Antisiklon', L='Siklon', over='', up='kuchaymoqda', down='susaymoqda', deep='chuqurlashmoqda', fill='to‘lmoqda', go='tomon siljiydi', hpa='gPa',
                    dirs=['shimolga', 'shimoli-sharqqa', 'sharqqa', 'janubi-sharqqa', 'janubga', 'janubi-g‘arbga', 'g‘arbga', 'shimoli-g‘arbga'], rain='Eng kuchli yog‘in', snow='Eng kuchli qor', mm='mm / 3 soat', storm='momaqaldiroq bilan',
                    cold='Eng sovuq', warm='Eng issiq', calm='Bu hududda kuchli bosim markazlari yo‘q — ob-havo barqaror.'),
         'ru': dict(H='Антициклон', L='Циклон', over='', up='усиливается', down='ослабевает', deep='углубляется', fill='заполняется', go='смещается', hpa='гПа',
                    dirs=['на север', 'на северо-восток', 'на восток', 'на юго-восток', 'на юг', 'на юго-запад', 'на запад', 'на северо-запад'], rain='Сильнее всего дождь', snow='Сильнее всего снег', mm='мм за 3 часа', storm='с грозами',
                    cold='Холоднее всего', warm='Теплее всего', calm='Сильных центров давления здесь нет — погода спокойная.'),
         'en': dict(H='High', L='Low', over='', up='builds', down='weakens', deep='deepens', fill='fills', go='moves', hpa='hPa',
                    dirs=['north', 'north-east', 'east', 'south-east', 'south', 'south-west', 'west', 'north-west'], rain='Heaviest rain', snow='Heaviest snow', mm='mm per 3 h', storm='with thunderstorms',
                    cold='Coldest', warm='Warmest', calm='No strong pressure centres here — settled weather.')}[lang]
    lines = []
    if PRODUCT == 'pr':
        best = {}
        for tr in TRACKS:
            P_ = [p for p in tr['pts'] if abs(p[0] - h) <= 1.6]
            if not P_: continue
            p = P_[0]; kd = p[1]
            if not inview(p[2], p[3]): continue
            sc_ = p[5]
            if kd not in best or sc_ > best[kd][0]: best[kd] = (sc_, tr, p)
        for kd in ('H', 'L'):
            if kd not in best: continue
            _, tr, p = best[kd]; fut = [q for q in tr['pts'] if q[0] >= h + 21] or tr['pts'][-1:]; q = fut[0]
            dp = q[4] - p[4]; dla = q[2] - p[2]; dlo = (((q[3] - p[3]) + 180) % 360 - 180) * math.cos(math.radians(p[2]))
            trend = ((R['up'] if dp > 2 else R['down'] if dp < -2 else '') if kd == 'H' else (R['deep'] if dp < -2 else R['fill'] if dp > 2 else ''))
            moved = math.hypot(dla, dlo) >= 3
            dirw = R['dirs'][int(((math.degrees(math.atan2(dlo, dla)) + 360 + 22.5) % 360) // 45)] if moved else ''
            nm = place(p[2], p[3], lang)
            if lang == 'ru':
                s_ = f"{R[kd]} над: {nm} — {p[4]:.0f} {R['hpa']}" + (f", {trend}" if trend else '') + (f", {R['go']} {dirw}" if moved else '')
                s_ = s_.replace(' над: ', ' · ')
            elif lang == 'uz':
                s_ = f"{R[kd]} · {nm} — {p[4]:.0f} {R['hpa']}" + (f", {trend}" if trend else '') + (f", {dirw} {R['go']}" if moved else '')
            else:
                s_ = f"{R[kd]} over {nm} — {p[4]:.0f} {R['hpa']}" + (f", {trend}" if trend else '') + (f", {R['go']} {dirw}" if moved else '')
            lines.append((kd, s_))
        if not lines: lines.append(('', R['calm']))
    else:
        Hh, Ww = D.T.shape[1:]; la_ = D.g['lat0'] - (np.arange(Hh) + 0.5) * D.g['d']; lo_ = D.g['lon0'] + (np.arange(Ww) + 0.5) * D.g['d']
        LO, LA = np.meshgrid(lo_, la_); f = 4
        LOs, LAs = LO[::f, ::f], LA[::f, ::f]; x, y, v = G.project(np.radians(LOs), np.radians(LAs), lon0, lat0, zoom)
        m = v & (x > 40) & (x < G.W - 40) & (y > 140) & (y < G.H - LEG_H) & (np.abs(LAs) < 75)
        Th = at(D, D.T, D.ts, h)[::f, ::f]
        if not m.any(): COMMENTS[key] = []; return []
        if PRODUCT == 'wx':
            Rh = rain_at(D, h)[::f, ::f] * 3; Rm = np.where(m, Rh, -1); i = np.unravel_index(np.argmax(Rm), Rm.shape)
            if Rm[i] >= 1:
                sn = Th[i] < 0.5; st = D.K is not None and at(D, D.K, D.ts, h)[::f, ::f][i] >= 1000
                lines.append(('S' if sn else 'R', f"{R['snow'] if sn else R['rain']}: {place(LAs[i], LOs[i], lang)} — {Rm[i]:.0f} {R['mm']}" + (f" ({R['storm']})" if st and not sn else '')))
            # the strongest pressure centre too (not in the tour: the cyclones have their own film)
            cs = []   # 18:35: no pressure centres in the precipitation films
            if cs:
                c_ = max(cs, key=lambda z: z[4]); lines.append((c_[0], f"{R[c_[0]]} · {place(c_[1], c_[2], lang)} — {c_[3]:.0f} {R['hpa']}"))
        elif PRODUCT == 'wd' and D.U is not None:
            Wh = np.hypot(at(D, D.U, D.ts, h), at(D, D.V, D.ts, h))[::f, ::f]; Wm = np.where(m, Wh, -1); i = np.unravel_index(np.argmax(Wm), Wm.shape)
            lines.append(('L', f"{ {'uz': 'Eng kuchli shamol', 'ru': 'Самый сильный ветер', 'en': 'Strongest wind'}[lang]}: {place(LAs[i], LOs[i], lang)} — {Wm[i]:.0f} {'м/с' if lang == 'ru' else 'm/s'}"))
            Wn = np.where(m & (np.abs(LAs) < 60), Wh, 99); j = np.unravel_index(np.argmin(Wn), Wn.shape)
            lines.append(('H', f"{ {'uz': 'Shamolsiz', 'ru': 'Штиль', 'en': 'Calm'}[lang]}: {place(LAs[j], LOs[j], lang)} — {Wn[j]:.0f} {'м/с' if lang == 'ru' else 'm/s'}"))
        else:
            Tm = np.where(m, Th, 99); i = np.unravel_index(np.argmin(Tm), Tm.shape); Tx = np.where(m, Th, -99); j = np.unravel_index(np.argmax(Tx), Tx.shape)
            fm = lambda v_: f"{v_:+.0f}°".replace('-', '−')
            lines.append(('C', f"{R['cold']}: {place(LAs[i], LOs[i], lang)} — {fm(Tm[i])}")); lines.append(('W', f"{R['warm']}: {place(LAs[j], LOs[j], lang)} — {fm(Tx[j])}"))
    COMMENTS[key] = lines[:2]; return COMMENTS[key]


UZ_STORY = {}


def uz_story(D, lang):
    """Uzbekistan's week of pressure, in words: the anticyclone (when, how many days, where it comes from, how strong, what weather), then what follows"""
    if lang in UZ_STORY: return UZ_STORY[lang]
    h0 = CTX['h0']; ts = D.ts.astype(float); m = (ts >= h0) & (ts <= h0 + WEEK); hs = ts[m]
    P = point(D, D.P, 41.3, 69.25)[m]; T = point(D, D.T, 41.3, 69.25)[m]
    Rp = point(D, D.R, 41.3, 69.25) * D.pw; pc = D.ps.astype(float)
    loc = lambda h: D.run + dt.timedelta(hours=float(h) + TZ)
    MON = {'ru': ['января', 'февраля', 'марта', 'апреля', 'мая', 'июня', 'июля', 'августа', 'сентября', 'октября', 'ноября', 'декабря'],
           'uz': ['yanvar', 'fevral', 'mart', 'aprel', 'may', 'iyun', 'iyul', 'avgust', 'sentabr', 'oktabr', 'noyabr', 'dekabr'], 'en': ['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec']}[lang]
    def dd(h): d_ = loc(h); return f"{d_.day} {MON[d_.month - 1]}" if lang != 'uz' else f"{d_.day}-{MON[d_.month - 1]}"
    def rng(a, b):
        x, y = loc(a), loc(b)
        if x.date() == y.date(): return dd(a)
        if x.month == y.month: return (f"{x.day}–{y.day} {MON[x.month - 1]}" if lang != 'uz' else f"{x.day}–{y.day}-{MON[x.month - 1]}")
        return f"{dd(a)} – {dd(b)}"
    fm = lambda v: f"{v:+.0f}°".replace('-', '−').replace('+0°', '0°').replace('−0°', '0°')
    DIRS = {'ru': ['с севера', 'с северо-востока', 'с востока', 'с юго-востока', 'с юга', 'с юго-запада', 'с запада', 'с северо-запада'],
            'uz': ['shimoldan', 'shimoli-sharqdan', 'sharqdan', 'janubi-sharqdan', 'janubdan', 'janubi-g‘arbdan', 'g‘arbdan', 'shimoli-g‘arbdan'],
            'en': ['from the north', 'from the north-east', 'from the east', 'from the south-east', 'from the south', 'from the south-west', 'from the west', 'from the north-west']}[lang]
    out = []
    def runs(mask):
        r_, i = [], 0
        while i < len(mask):
            if mask[i]:
                j = i
                while j + 1 < len(mask) and mask[j + 1]: j += 1
                r_.append((i, j)); i = j + 1
            else: i += 1
        return r_
    hi = [r for r in runs(P >= 1030) if hs[r[1]] - hs[r[0]] >= 12] or [r for r in runs(P >= 1024) if hs[r[1]] - hs[r[0]] >= 12]
    if hi:
        a, b = max(hi, key=lambda r: P[r[0]:r[1] + 1].max()); ha, hb = hs[a], hs[b]; ndays = max(1, int(round((hb - ha) / 24 + 0.5)))
        pmax = float(P[a:b + 1].max()); tmin = float(T[a:b + 1].min()); tmax = float(T[a:b + 1].max())
        src = None   # the anticyclone's centre that stands nearest to Uzbekistan in those days, and where it was born
        for tr in TRACKS:
            if tr['pts'][0][1] != 'H': continue
            near = [p for p in tr['pts'] if ha - 6 <= p[0] <= hb and math.hypot(p[2] - 42, (p[3] - 65) * 0.75) < 14]
            if near and (src is None or max(q[4] for q in near) > src[0]): src = (max(q[4] for q in near), tr)
        if lang == 'ru': out.append(('H', f"Антициклон над Узбекистаном: {rng(ha, hb)} — около {ndays} дн."))
        elif lang == 'uz': out.append(('H', f"O‘zbekiston ustida antisiklon: {rng(ha, hb)} — taxminan {ndays} kun"))
        else: out.append(('H', f"High pressure over Uzbekistan: {rng(ha, hb)} — about {ndays} days"))
        if src:
            p0 = src[1]['pts'][0]; dla, dlo = 42 - p0[2], (65 - p0[3]) * math.cos(math.radians(42)); far = math.hypot(dla, dlo) > 8
            wh = DIRS[int(((math.degrees(math.atan2(-dlo, -dla)) + 360 + 22.5) % 360) // 45)] if far else ''
            pl = place(p0[2], p0[3], lang); cen = src[0]
            if lang == 'ru': out.append(('H', (f"Приходит {wh} — из района: {pl}; центр до {cen:.0f} гПа, в Ташкенте до {pmax:.0f} гПа" if far else f"Формируется над регионом; центр до {cen:.0f} гПа, в Ташкенте до {pmax:.0f} гПа")))
            elif lang == 'uz': out.append(('H', (f"{wh} keladi — {pl} hududidan; markazda {cen:.0f} gPa gacha, Toshkentda {pmax:.0f} gPa gacha" if far else f"Hudud ustida shakllanadi; markazda {cen:.0f} gPa gacha, Toshkentda {pmax:.0f} gPa gacha")))
            else: out.append(('H', (f"It comes {wh}, from {pl}; the centre up to {cen:.0f} hPa, Tashkent up to {pmax:.0f} hPa" if far else f"It forms over the region; the centre up to {cen:.0f} hPa, Tashkent up to {pmax:.0f} hPa")))
        out.append(('C', {'ru': f"Погода: в основном ясно и сухо, ночью до {fm(tmin)}, днём до {fm(tmax)}", 'uz': f"Ob-havo: asosan ochiq va quruq, kechasi {fm(tmin)} gacha, kunduzi {fm(tmax)} gacha",
                          'en': f"Weather: mostly clear and dry, nights down to {fm(tmin)}, days up to {fm(tmax)}"}[lang]))
        after = (pc > hb) & (pc <= hb + 48); ra = float(Rp[after].sum()) if after.any() else 0.0; tn = float(T[b:].max()) if b < len(T) - 1 else tmax
        if hb < hs[-1] - 6:
            out.append(('W' if ra < 1 else 'R', {'ru': f"С {dd(hb)} ослабевает: " + ("теплее, возможны осадки" if ra >= 1 else "становится теплее"),
                                                'uz': f"{dd(hb)}dan susayadi: " + ("iliqroq, yog‘in bo‘lishi mumkin" if ra >= 1 else "iliqroq bo‘ladi"),
                                                'en': f"From {dd(hb)} it weakens: " + ("milder, rain or snow possible" if ra >= 1 else "turning milder")}[lang]))
        else: out.append(('H', {'ru': 'Сохраняется до конца недели', 'uz': 'Hafta oxirigacha saqlanadi', 'en': 'It holds to the end of the week'}[lang]))
    lo_ = [r for r in runs(P <= 1012) if hs[r[1]] - hs[r[0]] >= 6]
    if lo_ and len(out) < 5:
        a, b = lo_[0]; rr = float(Rp[(pc > hs[a]) & (pc <= hs[b] + 3)].sum())
        out.append(('L', {'ru': f"Циклон: {rng(hs[a], hs[b])}, давление до {P[a:b + 1].min():.0f} гПа" + (f", осадки до {rr:.0f} мм" if rr >= 1 else ''),
                          'uz': f"Siklon: {rng(hs[a], hs[b])}, bosim {P[a:b + 1].min():.0f} gPa gacha" + (f", yog‘in {rr:.0f} mm gacha" if rr >= 1 else ''),
                          'en': f"A low: {rng(hs[a], hs[b])}, pressure down to {P[a:b + 1].min():.0f} hPa" + (f", up to {rr:.0f} mm of rain or snow" if rr >= 1 else '')}[lang]))
    if not out: out.append(('', {'ru': 'Сильных циклонов и антициклонов над Узбекистаном на неделе нет', 'uz': 'Hafta davomida O‘zbekiston ustida kuchli siklon va antisiklonlar yo‘q', 'en': 'No strong lows or highs over Uzbekistan this week'}[lang]))
    UZ_STORY[lang] = out[:5]; print('uz story', lang, out, flush=True); return UZ_STORY[lang]


def explainer(c, G, t, lang, sc):
    """the first seconds of the cyclones film: how to read the map, in four plain lines (21.12.2026, the owner: «сделай понятнее»)"""
    a = max(0.0, min(1.0, (t - 0.6) / 0.5, (7.5 - t) / 0.6))
    if a <= 0.01: return
    T = {'ru': ('Как читать карту', [('L', 'Н — циклон: низкое давление — тучи, дождь или снег, ветер'), ('H', 'В — антициклон: высокое давление — ясно и сухо, зимой мороз и туман'),
                                     ('I', 'Линии — изобары: чем ближе они друг к другу, тем сильнее ветер'), ('A', 'Стрелка — куда центр сместится за сутки')]),
         'uz': ('Xaritani qanday o‘qish kerak', [('L', 'P — siklon: past bosim — bulut, yomg‘ir yoki qor, shamol'), ('H', 'Y — antisiklon: yuqori bosim — ochiq va quruq, qishda sovuq va tuman'),
                                                ('I', 'Chiziqlar — izobaralar: bir-biriga qancha yaqin bo‘lsa, shamol shuncha kuchli'), ('A', 'Strelka — markaz bir kunda qayerga siljiydi')]),
         'en': ('How to read the map', [('L', 'L — a low: clouds, rain or snow, wind'), ('H', 'H — a high: clear and dry, frost and fog in winter'),
                                        ('I', 'Lines — isobars: the closer they are, the stronger the wind'), ('A', 'Arrow — where the centre moves in a day')])}[lang]
    hl = HL[lang]; W, H = G.W, G.H; w = 860 * sc; h = 250 * sc; x0 = (W - w) / 2; y0 = (H - h) / 2
    c.set_source_rgba(*NAVY, 0.9 * a); rrect(c, x0, y0, w, h, 18 * sc); c.fill(); c.set_source_rgba(*AMBER, a); rrect(c, x0, y0, w, 6 * sc, 3 * sc); c.fill()
    font(c, 26 * sc); c.set_source_rgba(1, 1, 1, a); c.move_to(x0 + 30 * sc, y0 + 50 * sc); c.show_text(T[0])
    for k, (kd, txt) in enumerate(T[1]):
        yy = y0 + (92 + 42 * k) * sc; ix = x0 + 46 * sc
        if kd in ('L', 'H'):
            font(c, 30 * sc); ch = hl[0 if kd == 'L' else 1]; c.set_source_rgba(*((0.95, 0.35, 0.35) if kd == 'L' else (0.45, 0.65, 1.0)), a); c.move_to(ix - tw(c, ch) / 2, yy + 11 * sc); c.show_text(ch)
        elif kd == 'I':
            c.set_source_rgba(1, 1, 1, 0.8 * a); c.set_line_width(1.6 * sc)
            for d_ in (-7, 0, 7): c.move_to(ix - 16 * sc, yy + d_ * sc); c.curve_to(ix - 5 * sc, yy + (d_ - 6) * sc, ix + 5 * sc, yy + (d_ + 6) * sc, ix + 16 * sc, yy + d_ * sc); c.stroke()
        else:
            c.set_source_rgba(*AMBER, a); c.set_line_width(3 * sc); c.move_to(ix - 16 * sc, yy); c.line_to(ix + 10 * sc, yy); c.stroke()
            c.move_to(ix + 18 * sc, yy); c.line_to(ix + 6 * sc, yy - 7 * sc); c.line_to(ix + 6 * sc, yy + 7 * sc); c.close_path(); c.fill()
        font(c, 19 * sc, False); c.set_source_rgba(1, 1, 1, a); c.move_to(x0 + 84 * sc, yy + 7 * sc); c.show_text(txt)


def comment(c, G, t, cam, lang, sc, Tf, Rf):
    """the comment card above the legend: two lines with a coloured dot, fading in and out with each half of a part"""
    g = seg_at(t)
    if g[5] is None: return
    u = (t - g[0]) / max(1e-6, g[1] - g[0]); uz_ = PRODUCT == 'pr' and g[5] == 4 and getattr(G.D, 'P', None) is not None
    uh = u if uz_ else (u * 2) % 1; a = max(0.0, min(1.0, uh / (0.04 if uz_ else 0.08), (1 - uh) / (0.04 if uz_ else 0.08)))
    if a <= 0.01: return
    if PRODUCT == 'pr' and t < 8.0: return
    lines = uz_story(G.D, lang) if uz_ else comment_text(G, t, cam, lang, Tf, Rf)
    if not lines: return
    font(c, 21 * sc); w = max(tw(c, s_) for _, s_ in lines) + 70 * sc; h = (24 + 34 * len(lines)) * sc
    w = min(w, G.W - 48 * sc); x0 = 24 * sc; y0 = G.H - (LEG_H - 30 + CTX.get('lift', 0)) * sc - h
    c.set_source_rgba(*NAVY, 0.8 * a); rrect(c, x0, y0, w, h, 14 * sc); c.fill()
    c.set_source_rgba(*AMBER, a); rrect(c, x0, y0, 6 * sc, h, 3 * sc); c.fill()
    COL = {'H': (0.30, 0.52, 0.98), 'L': (0.95, 0.30, 0.30), 'R': (0.30, 0.62, 1.0), 'S': (0.72, 0.58, 1.0), 'C': (0.45, 0.65, 1.0), 'W': (1.0, 0.55, 0.25), '': (0.8, 0.8, 0.8)}
    for k_, (kd, s_) in enumerate(lines):
        s_ = s_[:1].upper() + s_[1:]; yy = y0 + (28 + 34 * k_) * sc
        c.set_source_rgba(*COL.get(kd, (1, 1, 1)), a); c.arc(x0 + 30 * sc, yy + 3 * sc, 7 * sc, 0, 2 * math.pi); c.fill()
        font(c, 21 * sc); c.set_source_rgba(1, 1, 1, a); c.move_to(x0 + 48 * sc, yy + 10 * sc); c.show_text(s_)


def legend_pr(c, G, lang, sc):
    """the cyclones film's legend: the pressure wash, the isobars, the centres and their paths"""
    ink = (0.08, 0.12, 0.2); mut = (0.36, 0.42, 0.5); x0, y0 = legend_card(c, G, sc, 900 * sc, 172 * sc); hl = HL[lang]
    T = {'uz': ('Dengiz sathidagi bosim, gPa', 'past', 'yuqori', 'chiziqlar — izobaralar, har 4 gPa; qanchalik zich bo‘lsa, shamol kuchli', 'siklon', 'antisiklon', 'markazning yo‘li'),
         'ru': ('Давление на уровне моря, гПа', 'низкое', 'высокое', 'линии — изобары через 4 гПа, цифры — давление; чем гуще, тем сильнее ветер', 'циклон', 'антициклон', 'путь центра · стрелка — куда идёт'),
         'en': ('Sea-level pressure, hPa', 'low', 'high', 'lines — isobars every 4 hPa; the closer, the stronger the wind', 'low', 'high', 'the path · arrow: where it goes')}[lang]
    font(c, 14 * sc); c.set_source_rgb(*ink); c.move_to(x0 + 18 * sc, y0 + 26 * sc); c.show_text(T[0])
    xa, wa = x0 + 18 * sc, 420 * sc
    c.set_source_rgba(0.12, 0.17, 0.27, 0.8); c.set_line_width(1.6 * sc)
    for d_ in (0, 12):   # two isobars with a value, as on the map
        c.move_to(xa, y0 + (52 + d_) * sc); c.curve_to(xa + 60 * sc, y0 + (40 + d_) * sc, xa + 120 * sc, y0 + (64 + d_) * sc, xa + 180 * sc, y0 + (52 + d_) * sc); c.stroke()
    font(c, 11 * sc); c.set_source_rgb(0.98, 0.98, 0.97); rrect(c, xa + 70 * sc, y0 + 45 * sc, 34 * sc, 15 * sc, 3 * sc); c.fill(); c.set_source_rgb(0.12, 0.17, 0.27); c.move_to(xa + 74 * sc, y0 + 56 * sc); c.show_text('1024')
    font(c, 11.5 * sc, False); c.set_source_rgb(*mut)
    c.move_to(xa, y0 + 88 * sc); c.show_text(T[3])
    xb = x0 + 480 * sc
    for k_, (ch, col, nm) in enumerate(((hl[0], (0.85, 0.18, 0.2), T[4]), (hl[1], (0.16, 0.38, 0.86), T[5]))):
        yy = y0 + (34 + 30 * k_) * sc; font(c, 24 * sc); c.set_source_rgb(*col); c.move_to(xb + 14 * sc - tw(c, ch) / 2, yy + 8 * sc); c.show_text(ch)   # the letters as on the map
        font(c, 13 * sc, False); c.set_source_rgb(*ink); c.move_to(xb + 34 * sc, yy + 5 * sc); c.show_text(nm)
    yy = y0 + 94 * sc; c.set_dash([2 * sc, 7 * sc]); c.set_line_cap(cairo.LINE_CAP_ROUND); c.set_line_width(3.2 * sc); c.set_source_rgb(0.16, 0.38, 0.86); c.move_to(xb + 2 * sc, yy); c.line_to(xb + 30 * sc, yy); c.stroke(); c.set_dash([])
    font(c, 13 * sc, False); c.set_source_rgb(*ink); c.move_to(xb + 40 * sc, yy + 5 * sc); c.show_text(T[6])
    # 21.12.2026 (the owner: «легенду, чтобы знать, где действует холод и тепло»): the colour inside the centres — the air's temperature
    TT = {'uz': ('Rang — havo massalari harorati, °C', 'sovuq', 'iliq', 'qalin chiziqlar: ko‘k — antisiklon, qizil — siklon'),
          'ru': ('Цвет — температура воздушных масс, °C', 'холод', 'тепло', 'толстые линии: синие — антициклон, красные — циклон'),
          'en': ('Colour — the air masses’ temperature, °C', 'cold', 'warm', 'thick lines: blue — the high, red — the low')}[lang]
    font(c, 13 * sc); c.set_source_rgb(*ink); c.move_to(x0 + 18 * sc, y0 + 120 * sc); c.show_text(TT[0])
    xr, wr = x0 + 18 * sc, 440 * sc; vv = np.linspace(-35, 32, 134); cols = syn_bgr(vv)
    for k_, cc_ in enumerate(cols): c.set_source_rgb(cc_[2] / 255, cc_[1] / 255, cc_[0] / 255); c.rectangle(xr + k_ * wr / len(vv), y0 + 128 * sc, wr / len(vv) + 0.6, 16 * sc); c.fill()
    font(c, 11 * sc, False); c.set_source_rgb(*mut)
    for v in (-30, -20, -10, 0, 10, 20, 30): s_ = (f'+{v}' if v > 0 else str(v).replace('-', '−')); c.move_to(xr + (v + 35) / 67 * wr - tw(c, s_) / 2, y0 + 160 * sc); c.show_text(s_)
    font(c, 12 * sc); c.set_source_rgb(0.16, 0.3, 0.72); c.move_to(xr + wr + 14 * sc, y0 + 141 * sc); c.show_text('◀ ' + TT[1]); c.set_source_rgb(0.85, 0.35, 0.1); c.move_to(xr + wr + 90 * sc, y0 + 141 * sc); c.show_text(TT[2] + ' ▶')
    font(c, 10.5 * sc, False); c.set_source_rgb(*mut); c.move_to(xr + wr + 14 * sc, y0 + 160 * sc); c.show_text(TT[3])
    c.move_to(x0 + 700 * sc, y0 + 104 * sc); c.show_text('© ECMWF Open Data · IFS HRES')


def legend_card(c, G, sc, wC, hC):
    x0, y0 = 24 * sc, G.H - hC - 18 * sc - CTX.get('lift', 0) * sc
    c.set_source_rgba(0, 0, 0, 0.25); rrect(c, x0 + 3 * sc, y0 + 4 * sc, wC, hC, 10 * sc); c.fill()
    c.set_source_rgba(1, 1, 1, 0.96); rrect(c, x0, y0, wC, hC, 10 * sc); c.fill(); return x0, y0


def legend_wx(c, G, lang, sc):
    L = LG[lang]; ink = (0.08, 0.12, 0.2); mut = (0.36, 0.42, 0.5); x0, y0 = legend_card(c, G, sc, 900 * sc, 172 * sc)
    hl = HL[lang]; pl = {'uz': f'{hl[0]} — siklon (past bosim) · {hl[1]} — antisiklon (yuqori bosim) · oq chiziqlar — izobaralar, har 4 gPa',
                         'ru': f'{hl[0]} — циклон (низкое давление) · {hl[1]} — антициклон (высокое) · белые линии — изобары через 4 гПа',
                         'en': f'{hl[0]} — low pressure · {hl[1]} — high pressure · white lines — isobars every 4 hPa'}[lang]
    pass   # 18:35 (the owner): no cyclone isobars in any precipitation film
    xa, wa = x0 + 66 * sc, 520 * sc; n = len(RAIN_C) - 1; bw = wa / n  # v3: from 0.3 mm
    font(c, 14 * sc); c.set_source_rgb(*ink); c.move_to(x0 + 18 * sc, y0 + 26 * sc); c.show_text(L[1])
    font(c, 11.5 * sc, False); c.set_source_rgb(0.18, 0.49, 0.88); s_ = L[6] + ' →'; c.move_to(xa + wa - 200 * sc, y0 + 26 * sc); c.show_text(s_)
    c.set_source_rgb(0.82, 0.10, 0.42); c.move_to(xa + wa - tw(c, L[7]), y0 + 26 * sc); c.show_text(L[7])
    for Lc, nm, yy in ((RAIN_L, L[2], y0 + 36 * sc), (SNOW_L, L[3], y0 + 58 * sc)):
        font(c, 12 * sc); c.set_source_rgb(*ink); c.move_to(x0 + 18 * sc, yy + 13 * sc); c.show_text(nm)
        for k_ in range(n):
            col = Lc[k_ + 1] / 255; a_ = max(col[3], 0.6) * 0.95
            bg = np.array(LAND_BGR[::-1]) / 255; cc_ = col[:3] * a_ + bg * (1 - a_)   # the colour exactly as on the map (over the land)
            c.set_source_rgb(*cc_); c.rectangle(xa + k_ * bw, yy, bw, 18 * sc); c.fill()
            c.set_source_rgba(*(cc_ * 0.72), 1); c.set_line_width(1 * sc); c.rectangle(xa + k_ * bw, yy, bw, 18 * sc); c.stroke()
    font(c, 11.5 * sc, False); c.set_source_rgb(*mut)
    for k_, v in enumerate(P_LEV[1:]): s_ = f'{v:g}'; c.move_to(xa + k_ * bw - tw(c, s_) / 2, y0 + 92 * sc); c.show_text(s_)
    # clouds, thunderstorm
    xb = x0 + 620 * sc; font(c, 14 * sc); c.set_source_rgb(*ink); c.move_to(xb, y0 + 26 * sc); c.show_text(L[4])
    for k_, v in enumerate((30, 50, 70, 90)):
        a_ = ((v + 10 - 30) / 70) * 0.55; bg = np.array(LAND_BGR[::-1]) / 255; cv_ = np.array([138, 151, 168]) / 255; cc_ = cv_ * a_ + bg * (1 - a_)
        c.set_source_rgb(*cc_); c.rectangle(xb + k_ * 62 * sc, y0 + 36 * sc, 62 * sc, 18 * sc); c.fill()
    c.set_source_rgba(*mut, 0.6); c.set_line_width(0.8 * sc); c.rectangle(xb, y0 + 36 * sc, 248 * sc, 18 * sc); c.stroke()
    font(c, 11.5 * sc, False); c.set_source_rgb(*mut)
    for k_, v in enumerate((30, 50, 70, 90, 100)): s_ = str(v); c.move_to(xb + k_ * 62 * sc - tw(c, s_) / 2, y0 + 70 * sc); c.show_text(s_)
    s_ = 26 * sc; c.save(); c.translate(xb + 14 * sc, y0 + 100 * sc)
    c.move_to(0.10 * s_, -0.50 * s_); c.line_to(-0.22 * s_, 0.06 * s_); c.line_to(0.0, 0.06 * s_); c.line_to(-0.12 * s_, 0.52 * s_); c.line_to(0.26 * s_, -0.08 * s_); c.line_to(0.04 * s_, -0.08 * s_); c.line_to(0.20 * s_, -0.50 * s_); c.close_path()
    c.set_source_rgba(0.1, 0.1, 0.15, 0.85); c.set_line_width(2 * sc); c.stroke_preserve(); c.set_source_rgb(1.0, 0.85, 0.1); c.fill(); c.restore()
    font(c, 12.5 * sc); c.set_source_rgb(*ink); c.move_to(xb + 34 * sc, y0 + 99 * sc); c.show_text({'uz': 'Momaqaldiroq', 'ru': 'Гроза', 'en': 'Thunderstorm'}[lang])
    font(c, 10.5 * sc, False); c.set_source_rgb(*mut); c.move_to(xb + 34 * sc, y0 + 115 * sc); c.show_text('MUCAPE ≥ 1000 J/kg · ≥ 1 mm / 3 h')
    font(c, 10.5 * sc, False); c.move_to(x0 + 18 * sc, y0 + 160 * sc); c.show_text('© ECMWF Open Data (CC-BY-4.0) · IFS HRES 0.25° · 3 h steps')


def legend_tw(c, G, lang, sc):
    L = LG[lang]; ink = (0.08, 0.12, 0.2); mut = (0.36, 0.42, 0.5); x0, y0 = legend_card(c, G, sc, 900 * sc, 150 * sc)
    te = list(range(-32, 45, 4)); xa, wa = x0 + 18 * sc, 560 * sc; n = len(te) - 1; bw = wa / n
    font(c, 14 * sc); c.set_source_rgb(*ink); c.move_to(xa, y0 + 26 * sc); c.show_text(L[0])
    for k_ in range(n):
        v = te[k_] + 2; col = T_LUT[int(np.clip((v + 30) / 72 * 255, 0, 255))] / 255; bg = np.array(LAND_BGR[::-1]) / 255; cc_ = col * 0.86 + bg * 0.14
        c.set_source_rgb(*cc_); c.rectangle(xa + k_ * bw, y0 + 36 * sc, bw, 20 * sc); c.fill()
        c.set_source_rgb(*(cc_ * 0.72)); c.set_line_width(1 * sc); c.rectangle(xa + k_ * bw, y0 + 36 * sc, bw, 20 * sc); c.stroke()
    z = xa + (0 - te[0]) / 4 * bw; c.set_source_rgb(1, 1, 1); c.set_line_width(3 * sc); c.move_to(z, y0 + 33 * sc); c.line_to(z, y0 + 59 * sc); c.stroke()
    font(c, 11.5 * sc, False); c.set_source_rgb(*mut)
    for k_, v in enumerate(te):
        if v % 8 == 0: s_ = fmt_t(v); c.move_to(xa + k_ * bw - tw(c, s_) / 2, y0 + 72 * sc); c.show_text(s_)
    font(c, 11 * sc, False); c.move_to(xa, y0 + 92 * sc); c.show_text({'uz': 'oq chiziq — 0 °C', 'ru': 'белая линия — 0 °C', 'en': 'white line — 0 °C'}[lang])
    # wind samples (not in the tour's temperature film: temperature alone there)
    if TOUR: return
    xb = x0 + 620 * sc; font(c, 14 * sc); c.set_source_rgb(*ink); c.move_to(xb, y0 + 26 * sc); c.show_text(L[5])
    for k_, (lab, col, ln) in enumerate((('< 10', (1, 1, 1), 22), ('10–15', (1, 1, 1), 34), ('15–20', (1.0, 0.62, 0.25), 44), ('≥ 20', (0.95, 0.25, 0.25), 54))):
        yy = y0 + 46 * sc + k_ * 22 * sc; c.set_source_rgb(0.42, 0.48, 0.56); c.rectangle(xb, yy - 9 * sc, 70 * sc, 18 * sc); c.fill()
        c.set_line_cap(cairo.LINE_CAP_ROUND); c.set_source_rgba(0.05, 0.08, 0.14, 0.6); c.set_line_width(4 * sc); c.move_to(xb + 8 * sc, yy); c.line_to(xb + 8 * sc + ln * sc, yy); c.stroke()
        c.set_source_rgb(*col); c.set_line_width(2 * sc); c.move_to(xb + 8 * sc, yy); c.line_to(xb + 8 * sc + ln * sc, yy); c.stroke()
        font(c, 12 * sc, False); c.set_source_rgb(*ink); c.move_to(xb + 82 * sc, yy + 4.5 * sc); c.show_text(lab + {'uz': ' m/s', 'ru': ' м/с', 'en': ' m/s'}[lang])
    font(c, 10.5 * sc, False); c.set_source_rgb(*mut); c.move_to(x0 + 18 * sc, y0 + 138 * sc); c.show_text('© ECMWF Open Data (CC-BY-4.0) · IFS HRES 0.25° · 3 h steps')


def legend_wd(c, G, lang, sc):
    L = LG[lang]; ink = (0.08, 0.12, 0.2); mut = (0.36, 0.42, 0.5); x0, y0 = legend_card(c, G, sc, 900 * sc, 150 * sc)
    xa, wa = x0 + 18 * sc, 700 * sc; n = len(WF_C); bw = wa / n
    font(c, 14 * sc); c.set_source_rgb(*ink); c.move_to(xa, y0 + 26 * sc); c.show_text(L[5])
    for k_ in range(n):
        cc_ = WF_BGR[k_][::-1] / 255; c.set_source_rgb(*cc_); c.rectangle(xa + k_ * bw, y0 + 36 * sc, bw, 22 * sc); c.fill()
        c.set_source_rgb(*(cc_ * 0.75)); c.set_line_width(1 * sc); c.rectangle(xa + k_ * bw, y0 + 36 * sc, bw, 22 * sc); c.stroke()
    font(c, 11.5 * sc, False); c.set_source_rgb(*mut)
    for k_, v in enumerate(WF_LEV[:n]):
        s_ = str(v); c.move_to(xa + k_ * bw - tw(c, s_) / 2, y0 + 74 * sc); c.show_text(s_)
    s_ = str(WF_LEV[-1]) + '+'; c.move_to(xa + n * bw - tw(c, s_) / 2, y0 + 74 * sc); c.show_text(s_)
    words = {'uz': ('tinch', 'kuchsiz', 'mo‘tadil', 'kuchli', 'bo‘ron'), 'ru': ('штиль', 'слабый', 'умеренный', 'сильный', 'шторм'), 'en': ('calm', 'light', 'moderate', 'strong', 'gale')}[lang]
    for (a_, b_), w_ in zip(((0, 1), (1, 4), (4, 7), (7, 9), (9, 11)), words):
        xm = xa + (a_ + b_) / 2 * bw; font(c, 11 * sc, False); c.move_to(xm - tw(c, w_) / 2, y0 + 94 * sc); c.show_text(w_)
    font(c, 11 * sc, False); c.set_source_rgb(*mut); c.move_to(xa, y0 + 116 * sc)
    c.show_text({'uz': 'oq izlar — shamol yo‘nalishi', 'ru': 'белые следы — направление ветра', 'en': 'white trails — wind direction'}[lang])
    font(c, 10.5 * sc, False); c.move_to(x0 + 18 * sc, y0 + 138 * sc); c.show_text('© ECMWF Open Data (CC-BY-4.0) · IFS HRES 0.25° · 3 h steps')


TAS_LL = (41.31, 69.24)
_SER = {}
DAYW = {'uz': ['Dushanba', 'Seshanba', 'Chorshanba', 'Payshanba', 'Juma', 'Shanba', 'Yakshanba'], 'ru': ['Понедельник', 'Вторник', 'Среда', 'Четверг', 'Пятница', 'Суббота', 'Воскресенье'],
        'en': ['Monday', 'Tuesday', 'Wednesday', 'Thursday', 'Friday', 'Saturday', 'Sunday']}


def tour_series(D):
    """Tashkent every 3 h over the week: (hours since the run, the value, the colour) — mm / 3 h, °C or m/s by the film"""
    if PRODUCT in _SER: return _SER[PRODUCT]
    h0 = CTX['h0']; hs = [float(h) for h in D.ts if h0 - 0.1 <= h <= h0 + WEEK + 0.1]; out = []
    for h in hs:
        T_ = float(point(D, at(D, D.T, D.ts, h), *TAS_LL))
        if PRODUCT == 'wx':
            v = max(0.0, float(point(D, rain_at(D, h), *TAS_LL)) * 3); k = int(np.digitize(v, P_LEV)) - 1
            col = (0.86, 0.89, 0.93) if k < 0 else tuple((SNOW_L if T_ < 0.5 else RAIN_L)[min(k, 9)][:3] / 255)
        elif PRODUCT == 'wd':
            v = float(np.hypot(point(D, at(D, D.U, D.ts, h), *TAS_LL), point(D, at(D, D.V, D.ts, h), *TAS_LL))); k = int(np.clip(np.digitize(v, WF_LEV) - 1, 0, len(WF_C) - 1)); col = tuple(WF_BGR[k][::-1] / 255)
        else: v = T_; col = tcol(T_)
        out.append((h, v, col))
    _SER[PRODUCT] = out; return out


def tour_chart(c, G, h, h_abs, lang, sc, a):
    """the Tashkent chart at the bottom while the tour stays over Uzbekistan: the week in 3-hour bars, the days named in full, a cursor on the current hour"""
    S = tour_series(G.D)
    if len(S) < 3: return
    W, H = G.W, G.H; x0, w, hh = 24 * sc, W - 48 * sc, (CHART_H - 26) * sc; y0 = H - (CHART_H - 8) * sc + (1 - a) * 40 * sc
    c.save(); c.push_group()
    c.set_source_rgba(0, 0, 0, 0.22); rrect(c, x0 + 3 * sc, y0 + 4 * sc, w, hh, 12 * sc); c.fill()
    c.set_source_rgba(1, 1, 1, 0.96); rrect(c, x0, y0, w, hh, 12 * sc); c.fill()
    ink = (0.08, 0.12, 0.2); mut = (0.36, 0.42, 0.5)
    ttl = {'wx': {'uz': 'Toshkent: 3 soatlik yog‘in, mm', 'ru': 'Ташкент: осадки за 3 часа, мм', 'en': 'Tashkent: 3-hour precipitation, mm'},
           'tw': {'uz': 'Toshkent: havo harorati, °C', 'ru': 'Ташкент: температура воздуха, °C', 'en': 'Tashkent: air temperature, °C'},
           'wd': {'uz': 'Toshkent: shamol tezligi, m/s', 'ru': 'Ташкент: скорость ветра, м/с', 'en': 'Tashkent: wind speed, m/s'}}.get(PRODUCT, {}).get(lang, '')
    font(c, 15 * sc); c.set_source_rgb(*ink); c.move_to(x0 + 18 * sc, y0 + 24 * sc); c.show_text(ttl)
    px0, px1, py0, py1 = x0 + 54 * sc, x0 + w - 22 * sc, y0 + 38 * sc, y0 + hh - 34 * sc
    ha, hb = S[0][0], S[-1][0]; X_ = lambda q: px0 + (q - ha) / max(hb - ha, 1) * (px1 - px0)
    vs = [v for _, v, _ in S]
    if PRODUCT == 'tw': lo, hi = math.floor(min(vs) / 5) * 5 - 2, math.ceil(max(vs) / 5) * 5 + 2
    else: lo, hi = 0.0, max(2.0 if PRODUCT == 'wx' else 8.0, max(vs) * 1.15)
    Y_ = lambda v: py1 - (v - lo) / max(hi - lo, 1e-6) * (py1 - py0)
    # the days: a thin line at midnight, the full weekday under the middle of each day
    run = G.D.run; loc0 = run + dt.timedelta(hours=ha + TZ); d0 = dt.datetime(loc0.year, loc0.month, loc0.day, tzinfo=loc0.tzinfo)
    for k in range(9):
        dd = d0 + dt.timedelta(days=k); hm = (dd - run).total_seconds() / 3600 - TZ
        if ha < hm < hb: c.set_source_rgba(*mut, 0.35); c.set_line_width(1 * sc); c.move_to(X_(hm), py0 - 4 * sc); c.line_to(X_(hm), py1 + 4 * sc); c.stroke()
        mid = hm + 12
        if ha + 3 < mid < hb - 3:
            lab = f"{DAYW[lang][dd.weekday()]} {dd.day:02d}.{dd.month:02d}"; font(c, 12 * sc, False); c.set_source_rgb(*mut); c.move_to(X_(mid) - tw(c, lab) / 2, py1 + 22 * sc); c.show_text(lab)
    # the scale
    font(c, 11 * sc, False)
    for v in ([lo + 2, 0, hi - 2] if PRODUCT == 'tw' else [0, hi / 2, hi]):
        if lo <= v <= hi: s_ = fmt_t(v) if PRODUCT == 'tw' else f'{v:.0f}'; c.set_source_rgb(*mut); c.move_to(px0 - 10 * sc - tw(c, s_), Y_(v) + 4 * sc); c.show_text(s_)
    if PRODUCT == 'tw' and lo < 0 < hi: c.set_source_rgba(*ink, 0.5); c.set_line_width(1.2 * sc); c.move_to(px0, Y_(0)); c.line_to(px1, Y_(0)); c.stroke()
    bw = (px1 - px0) / max(len(S), 1) * 0.78
    base = Y_(0) if PRODUCT == 'tw' and lo < 0 < hi else py1
    for q, v, col in S:
        if PRODUCT != 'tw' and v <= 0.05: continue
        yv = Y_(v); c.set_source_rgba(*col, 0.95 if q <= h_abs + 0.01 else 0.55); c.rectangle(X_(q) - bw / 2, min(yv, base), bw, abs(base - yv)); c.fill()
    if PRODUCT == 'tw':   # the line over the bars
        c.set_source_rgb(0.85, 0.36, 0.12); c.set_line_width(2.4 * sc)
        for i, (q, v, _) in enumerate(S): (c.move_to if i == 0 else c.line_to)(X_(q), Y_(v))
        c.stroke()
    # the cursor and the current value
    hc = min(max(h_abs, ha), hb); vc = float(np.interp(hc, [q for q, _, _ in S], vs)); xc = X_(hc)
    c.set_source_rgba(*AMBER, 0.9); c.set_line_width(2.2 * sc); c.move_to(xc, py0 - 6 * sc); c.line_to(xc, py1 + 4 * sc); c.stroke()
    s_ = (fmt_t(vc) + '°') if PRODUCT == 'tw' else (f'{vc:.1f}' if PRODUCT == 'wx' else f'{vc:.0f}') + (' мм' if lang == 'ru' and PRODUCT == 'wx' else ' mm' if PRODUCT == 'wx' else ' м/с' if lang == 'ru' else ' m/s')
    font(c, 14 * sc); tw_ = tw(c, s_) + 16 * sc; bx = min(max(xc - tw_ / 2, px0), px1 - tw_)
    c.set_source_rgba(*NAVY, 0.92); rrect(c, bx, py0 - 30 * sc, tw_, 24 * sc, 8 * sc); c.fill(); c.set_source_rgb(1, 1, 1); c.move_to(bx + 8 * sc, py0 - 12 * sc); c.show_text(s_)
    c.pop_group_to_source(); c.paint_with_alpha(a); c.restore()


LAYOUT = {}


def overlay_map(c, G, t, hour, cam, Tf, Rf, lang, start, sc, Uf=None, Vf=None):
    X = TX[lang]; lon0, lat0, zoom = cam; W, H = G.W, G.H
    # the borders are in the Earth texture (they turn with the globe, nothing jumps at the limb)
    g = seg_at(t); mode = g[2]
    if ((PRODUCT == 'tw' and not TOUR) or PRODUCT == 'wd') and Uf is not None: wind(c, G, t, cam, Uf, Vf, CTX['fps'], sc, mono=PRODUCT == 'wd')   # the tour's temperature film is temperature alone
    CTX['lift'] = lift(t)
    if PRODUCT == 'wx': thunder(c, G, t, cam, CTX['h0'] + hour, Rf, sc)   # 18:33 (the owner): no cyclones in the tour's precipitation film — they have their own film
    if PRODUCT == 'pr': uz_outline(c, G, cam, sc); trails(c, G, cam, CTX['h0'] + hour, sc); pressure(c, G, t, cam, CTX['h0'] + hour, sc, lang)
    Cf_ = at(G.D, G.D.C, G.D.ts, CTX['h0'] + hour) if PRODUCT == 'wx' else None; Kf_ = at(G.D, G.D.K, G.D.ts, CTX['h0'] + hour) if (PRODUCT == 'wx' and G.D.K is not None) else None
    # city labels: the tour (temperature), Uzbekistan in the weeks (mm / 3 h with the radar colour, or temperature)
    groups = [(g[0] + 0.4, g[1] - 0.1, g[6], 'temp')] if (g[6] and PRODUCT != 'pr') else []
    for t0, t1, L, kind in groups:
        if not (t0 - 0.1 <= t <= t1 + 0.1): continue
        a = min(1, (t - t0) / 0.6, (t1 - t) / 0.5); a = max(0, a)
        ls = 1.0 if L is UZB_MAP else 0.82  # the capitals: smaller tags
        if L is not UZB_MAP:  # v3: the minor capitals as dots (under the named ones)
            for (la, lo, *nm) in L:
                if nm[2] in MAJOR: continue
                x, y, v = G.project(np.radians(np.array([lo])), np.radians(np.array([la])), lon0, lat0, zoom)
                if v[0] and 0 < x[0] < W and 0 < y[0] < H and not (x[0] < 1060 * sc and y[0] > H - 240 * sc):
                    c.set_source_rgba(0.05, 0.08, 0.14, 0.7 * a); c.arc(float(x[0]), float(y[0]), 5 * sc, 0, 2 * math.pi); c.fill()
                    c.set_source_rgba(1, 1, 1, 0.95 * a); c.arc(float(x[0]), float(y[0]), 3.4 * sc, 0, 2 * math.pi); c.fill()
            L = [r for r in L if r[4] in MAJOR]; ls = 0.95
        def proj(cam_):
            out = []
            for (la, lo, *nm) in L:
                x, y, v = G.project(np.radians(np.array([lo])), np.radians(np.array([la])), cam_[0], cam_[1], cam_[2])
                font(c, 16 * sc * ls, False); out.append((float(x[0]), float(y[0]), tw(c, nm[LI[lang] - 2]), bool(v[0]), nm[LI[lang] - 2], la, lo))
            return out
        pts = proj(cam); key = (g[0], lang, len(L))
        if key not in LAYOUT:  # the tags' sides are chosen once per part (at its middle view) and kept: no jumping while the camera pans
            ref = proj(g[7](0.5)); LAYOUT[key] = layout([(p[0], p[1], p[2]) for p in ref], W, H, sc, ls)
        side = LAYOUT[key]
        for i, p in enumerate(pts):
            if not p[3] or not (-40 < p[0] < W + 40 and -40 < p[1] < H + 40): continue
            edge = min(1, max(0, min(p[0] - 20, W - 20 - p[0], p[1] - 60 * sc, H - (70 + CTX.get('lift', 0)) * sc - p[1]) / (60 * sc)))  # fade at the frame's edges
            if p[0] < 1060 * sc and p[1] > H - (240 + CTX.get('lift', 0)) * sc: edge *= max(0, min(1, (H - (240 + CTX.get('lift', 0)) * sc - p[1] + 40 * sc) / (40 * sc)) if p[0] < 1040 * sc else 1)  # under the legend: fade out
            if p[0] > W - 380 * sc and p[1] < 130 * sc: edge = 0
            ai = max(0, min(1, (t - t0 - 0.02 * i) / 0.5)) * a * edge
            if ai <= 0.01: continue
            if kind == 'precip':
                r3 = float(point(G.D, Rf, p[5], p[6])) * 3; sn = float(point(G.D, Tf, p[5], p[6])) < 0.5; k = int(np.digitize(r3, P_LEV)) - 1
                if k < 0: txt, col = '–', (0.86, 0.89, 0.93)
                else: txt = f'{r3:.1f}' if r3 < 10 else f'{r3:.0f}'; cc_ = (SNOW_L if sn else RAIN_L)[min(k, 9)]; col = tuple(cc_[:3] / 255)
                city_label(c, p[0], p[1], p[4], 0, sc, ai, side[i], text=txt, col=col)
            elif PRODUCT == 'wx': wx_label(c, p[0], p[1], p[4], wx_kind(G.D, Tf, Rf, Cf_, Kf_, p[5], p[6]), sc * ls, ai, side[i], t + i * 0.37, float(point(G.D, Tf, p[5], p[6])))
            elif PRODUCT == 'wd' and Uf is not None:
                ws = float(np.hypot(point(G.D, Uf, p[5], p[6]), point(G.D, Vf, p[5], p[6]))); k_ = int(np.clip(np.digitize(ws, WF_LEV) - 1, 0, len(WF_C) - 1))
                city_label(c, p[0], p[1], p[4], 0, sc * ls, ai, side[i], text=f'{ws:.0f}', col=tuple(WF_BGR[k_][::-1] / 255))
            else: city_label(c, p[0], p[1], p[4], float(point(G.D, Tf, p[5], p[6])), sc * ls, ai, side[i])
    # the header: logo, the part's name
    heads = [(g[0] + 0.1, g[1], g[5])] if g[5] is not None else []
    for t0, t1, k in heads:
        if t0 <= t <= t1:
            a = max(0, min(1, (t - t0) / 0.5, (t1 - t) / 0.4)); nm = X['scene'][k]
            font(c, 38 * sc); w = tw(c, nm)
            c.set_source_rgba(*NAVY, 0.78 * a); rrect(c, 30 * sc, 30 * sc, w + 120 * sc, 72 * sc, 14 * sc); c.fill()
            mark(c, 70 * sc, 66 * sc, 46 * sc); c.set_source_rgba(1, 1, 1, a); c.move_to(104 * sc, 80 * sc); c.show_text(nm)
    # the time, top right (as on the radar), the week's progress under it; the ECMWF chart line under the title
    vt = start + dt.timedelta(hours=hour); lt = vt + dt.timedelta(hours=TZ)
    s1 = f"{X['wd'][lt.weekday()]} {lt:%d.%m} · {lt:%H}:00"; font(c, 26 * sc); w1 = tw(c, s1); font(c, 14 * sc, False); s2 = X['tz'] + ' · UTC+5'; w2 = tw(c, s2)
    bw = max(w1, w2, 300 * sc) + 40 * sc; bx = W - bw - 30 * sc; by = 30 * sc
    c.set_source_rgba(1, 1, 1, 0.95); rrect(c, bx, by, bw, 72 * sc, 12 * sc); c.fill()
    nh = max(0.0, 1 - abs((lt.hour + lt.minute / 60) - 12) / 1.2) if g[4] - g[3] > 100 else 0  # around noon: the day glows (the pause)
    if nh > 0: c.set_source_rgba(*AMBER, 0.28 * nh); rrect(c, bx + 6 * sc, by + 6 * sc, bw - 12 * sc, 36 * sc, 8 * sc); c.fill()
    font(c, 26 * sc); c.set_source_rgb(0.85, 0.33, 0.12); c.move_to(bx + bw - 20 * sc - w1, by + 34 * sc); c.show_text(s1)
    font(c, 14 * sc, False); c.set_source_rgb(0.35, 0.41, 0.48); c.move_to(bx + bw - 20 * sc - w2, by + 56 * sc); c.show_text(s2)
    if g[4] - g[3] > 100:
        u = (t - g[0]) / (g[1] - g[0]); px, pw = bx + 20 * sc, bw - 40 * sc; py = by + 64 * sc
        c.set_source_rgba(0.08, 0.12, 0.2, 0.15); rrect(c, px, py, pw, 4 * sc, 2 * sc); c.fill()
        c.set_source_rgb(*AMBER); rrect(c, px, py, max(4 * sc, pw * u), 4 * sc, 2 * sc); c.fill()
    if g[5] is not None:
        font(c, 13 * sc, False); s3 = ecmwf_line(start, hour, G.D.run); w3 = tw(c, s3)
        c.set_source_rgba(*NAVY, 0.78); rrect(c, 30 * sc, 110 * sc, w3 + 24 * sc, 24 * sc, 6 * sc); c.fill()
        c.set_source_rgba(1, 1, 1, 0.9); c.move_to(42 * sc, 126.5 * sc); c.show_text(s3)
    (legend_wd if PRODUCT == 'wd' else legend_tw if PRODUCT == 'tw' else legend_pr if PRODUCT == 'pr' else legend_wx)(c, G, lang, sc)
    comment(c, G, t, cam, lang, sc, Tf, Rf)
    if CTX.get('lift', 0) > 0.5: tour_chart(c, G, t, CTX['h0'] + hour, lang, sc, CTX['lift'] / CHART_H)
    if PRODUCT == 'pr': explainer(c, G, t, lang, sc)
    sig = '@osmon_obhavo · @ObHavo_ECMWF_bot'; font(c, 16 * sc); w = tw(c, sig)
    sx_, sy_ = (30 * sc, 150 * sc) if VERT else (W - w - 70 * sc, H - (70 + CTX.get('lift', 0)) * sc)
    c.set_source_rgba(0.05, 0.08, 0.14, 0.82); rrect(c, sx_, sy_, w + 44 * sc, 40 * sc, 20 * sc); c.fill()
    c.set_source_rgb(1, 1, 1); c.move_to(sx_ + 22 * sc, sy_ + 26 * sc); c.show_text(sig)
    if not VERT: BR_.cairo_png(c, cairo, 'seal.png', W - 110 * sc, H - (165 + CTX.get('lift', 0)) * sc, 130 * sc, 0.95)   # 21.12.2026: the seal above the signature


MON_G = {'ru': ['января', 'февраля', 'марта', 'апреля', 'мая', 'июня', 'июля', 'августа', 'сентября', 'октября', 'ноября', 'декабря'],
         'uz': ['yanvar', 'fevral', 'mart', 'aprel', 'may', 'iyun', 'iyul', 'avgust', 'sentabr', 'oktabr', 'noyabr', 'dekabr'],
         'en': ['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec']}


def dlab(d, lang):
    return f'{d.day}-{MON_G["uz"][d.month - 1]}' if lang == 'uz' else f'{d.day} {MON_G[lang][d.month - 1]}'


def drange(a, b, lang):
    if a == b: return dlab(a, lang)
    if a.month == b.month: return (f'{a.day}–{b.day}-{MON_G["uz"][a.month - 1]}' if lang == 'uz' else f'{a.day}–{b.day} {MON_G[lang][a.month - 1]}')
    return f'{dlab(a, lang)} – {dlab(b, lang)}'


def summary(cards, lang):
    """v3: «the week's main points» for Uzbekistan from the same ECMWF numbers as the cards: precipitation blocks, the coldest night, the warmest day,
    a strong wind, thunder; at most 4 lines → [(icon, text)]"""
    T = {'uz': dict(snow='Qor', rain='Yomg‘ir', upto='{v} mm gacha', cold='Eng sovuq tun', warm='Eng iliq kun', wind='Kuchli shamol', wupto='{v} m/s gacha', storm='Momaqaldiroq', dry='Hafta yog‘insiz o‘tadi', head='Haftaning asosiysi · O‘zbekiston'),
         'ru': dict(snow='Снег', rain='Дождь', upto='до {v} мм', cold='Самая холодная ночь', warm='Самый тёплый день', wind='Сильный ветер', wupto='до {v} м/с', storm='Гроза', dry='Неделя без осадков', head='Главное за неделю · Узбекистан'),
         'en': dict(snow='Snow', rain='Rain', upto='up to {v} mm', cold='Coldest night', warm='Warmest day', wind='Strong wind', wupto='up to {v} m/s', storm='Thunderstorm', dry='A dry week', head='The week ahead · Uzbekistan')}[lang]
    out = []; by_day = {}
    for (reg, city), days in cards:
        for (d, tx, tn, ic, p, wmx) in days: by_day.setdefault(d, []).append((city, p, ic, tx, tn, wmx))
    ev = [d for d in sorted(by_day) if sum(1 for z in by_day[d] if z[1] >= 1) >= 2 or any(z[1] >= 3 for z in by_day[d])]
    blocks = []
    for d in ev:
        if blocks and (d - blocks[-1][-1]).days == 1: blocks[-1].append(d)
        else: blocks.append([d])
    for b in blocks[:2]:
        rows = [z for d in b for z in by_day[d] if z[1] >= 1]; snow = sum(1 for z in rows if z[2] == 'snow') * 2 >= len(rows)
        best = {}
        for z in rows: best[z[0]] = max(best.get(z[0], 0), z[1])
        top = sorted(best, key=lambda k: -best[k])[:3]; v = max(best.values())
        out.append(('snow' if snow else 'rain', f"{T['snow'] if snow else T['rain']} {drange(b[0], b[-1], lang)}: {', '.join(top)} — {T['upto'].format(v=f'{v:.0f}' if v >= 2 else f'{v:.1f}')}"))
    if not blocks: out.append(('sun', T['dry']))
    alls = [(d, z) for d in by_day for z in by_day[d]]
    if alls:
        d, z = min(alls, key=lambda q: q[1][4]); out.append(('cold', f"{T['cold']}: {z[0]}, {dlab(d, lang)} — {fmt_t(z[4])}°"))
        d, z = max(alls, key=lambda q: q[1][3]); out.append(('warm', f"{T['warm']}: {z[0]}, {dlab(d, lang)} — {'+' if round(z[3]) > 0 else ''}{fmt_t(z[3])}°"))
        d, z = max(alls, key=lambda q: q[1][5])
        if z[5] >= 12: out.append(('wind', f"{T['wind']}: {z[0]}, {dlab(d, lang)} — {T['wupto'].format(v=f'{z[5]:.0f}')}"))
        th = [(d, z) for d, z in alls if z[2] == 'thunder']
        if th: d, z = th[0]; out.append(('thunder', f"{T['storm']}: {z[0]}, {dlab(d, lang)}"))
    return T['head'], out[:4] if len(out) <= 4 else (out[:2] + [q for q in out[2:] if q[0] in ('cold', 'warm')])[:4]


def wind_icon(c, x, y, s, t):
    c.set_line_cap(cairo.LINE_CAP_ROUND); c.set_source_rgb(0.55, 0.75, 1.0); c.set_line_width(0.07 * s)
    for k, (yy, ln) in enumerate(((-0.18, 0.62), (0.0, 0.78), (0.18, 0.5))):
        ph = math.sin(t * 2.2 + k) * 0.06 * s; c.move_to(x - 0.4 * s + ph, y + yy * s); c.line_to(x - 0.4 * s + ln * s + ph, y + yy * s); c.stroke()


def overlay_summary(c, G, ts, lang, head, lines, sc):
    """the slide before the cards: the title and up to 4 lines on white cards, each with a moving icon; they slide in one after another"""
    W, H = G.W, G.H; a_in = min(1, ts / 0.5)
    font(c, 40 * sc); w1 = tw(c, head)
    c.set_source_rgba(*NAVY, 0.85 * a_in); rrect(c, W / 2 - w1 / 2 - 80 * sc, 120 * sc, w1 + 160 * sc, 84 * sc, 16 * sc); c.fill(); mark(c, W / 2 - w1 / 2 - 40 * sc, 162 * sc, 50 * sc)
    c.set_source_rgba(1, 1, 1, a_in); c.move_to(W / 2 - w1 / 2 + 6 * sc, 176 * sc); c.show_text(head)
    cw, ch = 1240 * sc, 118 * sc; x0 = W / 2 - cw / 2
    for i, (kind, txt) in enumerate(lines):
        k = ease((ts - 0.5 - i * 0.35) / 0.6)
        if k <= 0: continue
        y = 250 * sc + i * (ch + 22 * sc); c.save(); c.translate((1 - k) * 220 * sc, 0); c.push_group()
        c.set_source_rgba(0, 0, 0, 0.25); rrect(c, x0 + 4 * sc, y + 5 * sc, cw, ch, 16 * sc); c.fill()
        c.set_source_rgba(1, 1, 1, 0.97); rrect(c, x0, y, cw, ch, 16 * sc); c.fill()
        c.set_source_rgb(*NAVY); rrect(c, x0, y, 130 * sc, ch, 16 * sc); c.fill(); c.rectangle(x0 + 110 * sc, y, 20 * sc, ch); c.fill()
        c.set_source_rgb(*AMBER); c.rectangle(x0 + 126 * sc, y + 16 * sc, 4 * sc, ch - 32 * sc); c.fill()
        cx, cy = x0 + 64 * sc, y + ch / 2
        if kind == 'wind': wind_icon(c, cx, cy, 70 * sc, ts)
        elif kind == 'cold': icon(c, 'snow', cx, cy, 70 * sc, ts)
        elif kind == 'warm': icon(c, 'sun', cx, cy, 70 * sc, ts)
        else: icon(c, kind, cx, cy, 70 * sc, ts)
        fs = 32 * sc
        while True:
            font(c, fs)
            if tw(c, txt) <= cw - 190 * sc or fs <= 20 * sc: break
            fs -= 1 * sc
        c.set_source_rgb(0.08, 0.12, 0.2); c.move_to(x0 + 160 * sc, cy + fs * 0.36); c.show_text(txt)
        c.pop_group_to_source(); c.paint_with_alpha(k); c.restore()


def overlay_cards(c, G, tc, lang, cards, sc):
    X = TX[lang]; W, H = G.W, G.H
    a_in = min(1, tc / 0.6)
    font(c, 38 * sc); t1 = X['cards']; w1 = tw(c, t1)
    c.set_source_rgba(*NAVY, 0.85 * a_in); rrect(c, 40 * sc, 28 * sc, w1 + 130 * sc, 74 * sc, 14 * sc); c.fill(); mark(c, 82 * sc, 65 * sc, 46 * sc)
    c.set_source_rgba(1, 1, 1, a_in); c.move_to(116 * sc, 79 * sc); c.show_text(t1)
    font(c, 18 * sc, False); c.set_source_rgba(1, 1, 1, 0.85 * a_in); c.move_to(40 * w1 / w1 * sc + w1 + 150 * sc, 72 * sc); c.show_text(X['cards2'])
    cw, ch, gx, gy, x0, y0 = 900 * sc, 118 * sc, 40 * sc, 10 * sc, 40 * sc, 124 * sc
    for i, (name, days) in enumerate(cards):
        col, row = i // 7, i % 7; x = x0 + col * (cw + gx); y = y0 + row * (ch + gy)
        k = ease((tc - 0.25 - i * 0.07) / 0.55)
        if k <= 0: continue
        c.save(); c.translate((1 - k) * 160 * sc * (1 if col else -1), 0); c.push_group()
        c.set_source_rgba(0, 0, 0, 0.25); rrect(c, x + 3 * sc, y + 4 * sc, cw, ch, 14 * sc); c.fill()
        c.set_source_rgba(1, 1, 1, 0.95); rrect(c, x, y, cw, ch, 14 * sc); c.fill()
        c.set_source_rgb(*NAVY); rrect(c, x, y, 222 * sc, ch, 14 * sc); c.fill(); c.rectangle(x + 202 * sc, y, 20 * sc, ch); c.fill()
        reg, city = name; fs = 21 * sc
        while True:
            font(c, fs); 
            if tw(c, reg) <= 182 * sc or fs <= 14 * sc: break
            fs -= 1 * sc
        c.set_source_rgb(1, 1, 1); c.move_to(x + 18 * sc, y + ch / 2 + 2 * sc); c.show_text(reg)
        if city and city != reg: font(c, 14 * sc, False); c.set_source_rgba(1, 1, 1, 0.75); c.move_to(x + 18 * sc, y + ch / 2 + 24 * sc); c.show_text(city)
        c.set_source_rgb(*AMBER); c.rectangle(x + 218 * sc, y + 14 * sc, 4 * sc, ch - 28 * sc); c.fill()
        dw = (cw - 240 * sc) / 7
        for j, (d, tx_, tn, ic, *_) in enumerate(days[:7]):
            cx = x + 240 * sc + dw * j + dw / 2
            font(c, 14 * sc); c.set_source_rgb(0.35, 0.41, 0.48); s = X['wds'][d.weekday()] + f' {d.day}'; c.move_to(cx - tw(c, s) / 2, y + 22 * sc); c.show_text(s)
            icon(c, ic, cx, y + 56 * sc, 42 * sc, tc + i * 0.31 + j * 0.53)
            font(c, 19 * sc); s3 = fmt_t(tx_) + '°'; font(c, 14 * sc, False); s4 = fmt_t(tn) + '°'; font(c, 19 * sc); w3 = tw(c, s3); font(c, 14 * sc, False); w4 = tw(c, s4); xs = cx - (w3 + 5 * sc + w4) / 2
            font(c, 19 * sc); c.set_source_rgb(*[v * 0.85 for v in tcol(tx_)]); c.move_to(xs, y + 101 * sc); c.show_text(s3)
            font(c, 14 * sc, False); c.set_source_rgb(0.40, 0.46, 0.53); c.move_to(xs + w3 + 5 * sc, y + 101 * sc); c.show_text(s4)
            if j: c.set_source_rgba(0.85, 0.88, 0.92, 1); c.rectangle(cx - dw / 2, y + 16 * sc, 1 * sc, ch - 32 * sc); c.fill()
        c.pop_group_to_source(); c.paint_with_alpha(k); c.restore()
    sig = '@osmon_obhavo · @ObHavo_ECMWF_bot'; font(c, 16 * sc); w = tw(c, sig)
    c.set_source_rgba(0.05, 0.08, 0.14, 0.82); rrect(c, W - w - 70 * sc, 38 * sc, w + 44 * sc, 40 * sc, 20 * sc); c.fill()
    c.set_source_rgb(1, 1, 1); c.move_to(W - w - 48 * sc, 64 * sc); c.show_text(sig)


def to_surface(bgr):
    h, w = bgr.shape[:2]; buf = np.empty((h, w, 4), np.uint8); buf[..., :3] = bgr; buf[..., 3] = 255
    surf = cairo.ImageSurface.create_for_data(memoryview(buf.reshape(-1)), cairo.FORMAT_ARGB32, w, h, w * 4); return surf, buf


CTX = {}


def render(i):
    G, lang, fps, start, h0, cards, card_bg = CTX['G'], CTX['lang'], CTX['fps'], CTX['start'], CTX['h0'], CTX['cards'], CTX['card_bg']
    t = i / fps; sc = G.sc
    if t < T_MAP:
        hour = hour_of(t); fr, cam, (Tf, Rf, Uf, Vf) = G.frame(t, h0 + hour, lang, None)
        surf, buf = to_surface(fr); c = cairo.Context(surf); overlay_map(c, G, t, hour, cam, Tf, Rf, lang, start, sc, Uf, Vf)
        for g in SEGS[1:]:  # a short dip between the parts
            if abs(t - g[0]) < 0.5: c.set_source_rgba(*NAVY, 0.85 * (1 - abs(t - g[0]) / 0.5) ** 1.5); c.paint()
        if t > T_MAP - 0.6:  # the cut into the cards
            k = (t - (T_MAP - 0.6)) / 0.6; c.set_source_rgba(*NAVY, k * 0.6); c.paint()
    elif t < T_MAP + T_SUM:
        ts = t - T_MAP; z = 1 + 0.02 * ts / T_SUM; bg = card_bg
        if z > 1: h, w = bg.shape[:2]; M = cv2.getRotationMatrix2D((w / 2, h / 2), 0, z); bg = cv2.warpAffine(bg, M, (w, h))
        surf, buf = to_surface(bg); c = cairo.Context(surf); overlay_summary(c, G, ts, lang, *CTX['summary'], sc)
        if ts > T_SUM - 0.5: c.set_source_rgba(*NAVY, 0.6 * (ts - (T_SUM - 0.5)) / 0.5); c.paint()
    else:
        tc = t - T_MAP - T_SUM; z = 1 + 0.03 * tc / T_CARDS; bg = card_bg
        if z > 1: h, w = bg.shape[:2]; M = cv2.getRotationMatrix2D((w / 2, h / 2), 0, z); bg = cv2.warpAffine(bg, M, (w, h))
        surf, buf = to_surface(bg); c = cairo.Context(surf); overlay_cards(c, G, tc, lang, cards, sc)
        if tc > T_CARDS - 0.6: c.set_source_rgba(*NAVY, (tc - (T_CARDS - 0.6)) / 0.6); c.paint()
    surf.flush(); return buf[..., :3].copy()


def seg(args):
    a, b, path = args
    p = subprocess.Popen(['ffmpeg', '-loglevel', 'error', '-y', '-f', 'rawvideo', '-pix_fmt', 'bgr24', '-s', f"{CTX['G'].W}x{CTX['G'].H}", '-r', str(CTX['fps']), '-i', '-',
                          '-c:v', 'libx264', '-preset', 'veryfast', '-crf', '21', '-maxrate', '2600k', '-bufsize', '5200k', '-pix_fmt', 'yuv420p', path], stdin=subprocess.PIPE)
    for i in range(a, b): p.stdin.write(render(i).tobytes())
    p.stdin.close(); p.wait(); return path


def main():
    ap = argparse.ArgumentParser(); ap.add_argument('out'); ap.add_argument('npz', nargs='*'); ap.add_argument('--fixture', action='store_true'); ap.add_argument('--langs', default='uz,ru')
    ap.add_argument('--tex', default=''); ap.add_argument('--fps', type=int, default=25); ap.add_argument('--scale', type=float, default=1.0); ap.add_argument('--stills', default='')
    ap.add_argument('--procs', type=int, default=os.cpu_count() or 2)
    ap.add_argument('--products', default='wx,tw')
    ap.add_argument('--no-motion', action='store_true'); ap.add_argument('--clip', default='')   # --clip 30,36: only those seconds (a preview)
    a = ap.parse_args(); out = pathlib.Path(a.out); out.mkdir(parents=True, exist_ok=True)
    D = fixture() if a.fixture else load(a.npz[0], a.npz[1])
    global MOTION; MOTION = not a.no_motion
    if MOTION: import time as _t; t0_ = _t.time(); warm_flows(D); print(f'motion measured in {_t.time() - t0_:.0f} s', flush=True)
    UZR_ = json.load(open(ROOT / 'prob' / 'geo_admin.json'))['UZ']; adm = [r for a_ in UZR_['adm1'] for r in a_['r']]; uzr = json.load(open(ROOT / 'prob' / 'geo_casia.json'))['countries']['UZ']['rings']
    earth, elines = schem_tex(8192); casia, clines = schem_tex(3000, 1, REG, extra=((adm, (118, 108, 98), 1), (uzr, (40, 120, 210), 3)), erase=uzr); src = 'schematic'
    if a.tex:  # 14.12 08:08 «the map must be real»: NASA Blue Marble relief and bathymetry, calmed (less saturation, lighter) so the weather layers read
        try:
            re_, rc_, how = textures(a.tex)
            if how == 'gibs':
                def calm(img, base):
                    hsv = cv2.cvtColor(img, cv2.COLOR_BGR2HSV).astype(np.float32); hsv[..., 1] *= 0.72; hsv[..., 2] = np.clip(hsv[..., 2] * 1.08 + 12, 0, 255)
                    r_ = cv2.cvtColor(hsv.astype(np.uint8), cv2.COLOR_HSV2BGR); r_ = cv2.resize(r_, (base.shape[1], base.shape[0]), interpolation=cv2.INTER_AREA)
                    return cv2.addWeighted(r_, 0.82, base, 0.18, 0)
                earth = calm(re_, earth); casia = calm(rc_, casia); src = 'nasa-blue-marble'
        except Exception as e: print('real texture failed, schematic:', e, flush=True)
    print('texture', src, earth.shape, casia.shape, flush=True)
    G = Globe(D, earth, casia, a.scale); G.elines = elines; G.elines4 = [(cv2.resize(m, (4096, 2048), interpolation=cv2.INTER_AREA), c_) for m, c_ in elines]; G.clines = clines
    now = dt.datetime.now(dt.timezone.utc).replace(minute=0, second=0, microsecond=0); start = max(now, D.run); h0 = (start - D.run).total_seconds() / 3600
    today = (start + dt.timedelta(hours=TZ)).date(); days = [today + dt.timedelta(days=k) for k in range(8)]
    # the cards' background: Uzbekistan from the end of the map part, blurred and darker
    CTX.update(G=G, fps=a.fps, start=start, h0=h0)
    if 'pr' in a.products.split(',') and D.P is not None: build_tracks(D, h0); print('tracks', len(TRACKS), flush=True)
    global PRODUCT
    for PRODUCT, lang in [(p_, l_) for p_ in a.products.split(',') for l_ in a.langs.split(',')]:
        cards = [((UZR[c[2]][LI[lang] - 2], c[LI[lang]]), [d for d in daily(D, c[0], c[1], days) if d[0] >= today][:7]) for c in UZB]
        bgf, _, _ = G.frame(T_MAP - 0.01, h0 + WEEK, lang, None); bgf = cv2.GaussianBlur(bgf, (0, 0), 9 * a.scale); bgf = (bgf * 0.55 + np.array([0x3a, 0x23, 0x14]) * 0.45).astype(np.uint8)
        CTX.update(lang=lang, cards=cards, card_bg=bgf, summary=summary(cards, lang)); print('summary', CTX['summary'], flush=True)
        if a.stills:
            for s in a.stills.split(','):
                cv2.imwrite(str(out / f'still_{PRODUCT}_{lang}_{float(s):05.1f}.jpg'), render(int(min(float(s), T_END - 0.1) * a.fps)), [cv2.IMWRITE_JPEG_QUALITY, 88])
            continue
        n = int(T_END * a.fps); k = max(1, a.procs); bounds = [(n * j // k, n * (j + 1) // k, str(out / f'_seg_{PRODUCT}_{lang}_{j}.mp4')) for j in range(k)]
        if a.clip:  # a short preview: those seconds only, no music
            c0, c1 = (float(x) for x in a.clip.split(',')); f0, f1 = int(c0 * a.fps), int(c1 * a.fps); bounds = [(f0 + (f1 - f0) * j // k, f0 + (f1 - f0) * (j + 1) // k, str(out / f'_seg_{PRODUCT}_{lang}_{j}.mp4')) for j in range(k)]
            import multiprocessing as mp
            with mp.get_context('fork').Pool(k) as pool: parts = pool.map(seg, bounds)
            lst = out / f'_list_{PRODUCT}_{lang}.txt'; lst.write_text(''.join(f"file '{pathlib.Path(p).name}'\n" for p in parts))
            subprocess.run(['ffmpeg', '-loglevel', 'error', '-y', '-f', 'concat', '-safe', '0', '-i', str(lst), '-c', 'copy', '-movflags', '+faststart', str(out / f'clip_{PRODUCT}_{lang}.mp4')], check=True)
            for p in parts: os.remove(p)
            lst.unlink(); continue
        import multiprocessing as mp
        with mp.get_context('fork').Pool(k) as pool: parts = pool.map(seg, bounds)
        lst = out / f'_list_{PRODUCT}_{lang}.txt'; lst.write_text(''.join(f"file '{pathlib.Path(p).name}'\n" for p in parts))
        silent = out / f'_v_{PRODUCT}_{lang}.mp4'
        subprocess.run(['ffmpeg', '-loglevel', 'error', '-y', '-f', 'concat', '-safe', '0', '-i', str(lst), '-c', 'copy', str(silent)], check=True)
        # v3: a calm track made from scratch (tools/music.py), a soft bell where each part starts
        sys.path.insert(0, str(ROOT / 'tools')); import music
        wav = out / f'_m_{PRODUCT}_{lang}.wav'; music.make(str(wav), T_END, bells=[g[0] for g in SEGS if g[5] is not None] + ([] if WORLD_ONLY else [T_MAP, T_MAP + T_SUM]))
        subprocess.run(['ffmpeg', '-loglevel', 'error', '-y', '-i', str(silent), '-i', str(wav), '-c:v', 'copy', '-c:a', 'aac', '-b:a', '96k', '-shortest', '-movflags', '+faststart',
                        str(out / f'{OUT_PREFIX}_{PRODUCT}_{lang}.mp4')], check=True)
        silent.unlink(); wav.unlink()
        for p in parts: os.remove(p)
        lst.unlink(); print('done', PRODUCT, lang, flush=True)
    if 'pr' in a.products.split(',') and getattr(D, 'P', None) is not None:   # 21.12.2026: the short comments for the channel's caption (the Uzbekistan story)
        for L_ in a.langs.split(','):
            try:
                ln = [x_[1][:1].upper() + x_[1][1:] for x_ in uz_story(D, L_)]
                (out / f"{OUT_PREFIX}_pr_cap_{L_}.json").write_text(json.dumps(dict(lines=ln), ensure_ascii=False))
            except Exception as e: print('cap', e)
    (out / f"{OUT_PREFIX}_{a.products.replace(',', '_')}_{a.langs.replace(',', '_')}.json").write_text(json.dumps(dict(run=D.run.strftime('%Y-%m-%dT%H:00:00Z'), built=dt.datetime.now(dt.timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ'), start=start.strftime('%Y-%m-%dT%H:00:00Z'), texture=src, seconds=T_END, products=a.products.split(','))))


if __name__ == '__main__':
    main()
